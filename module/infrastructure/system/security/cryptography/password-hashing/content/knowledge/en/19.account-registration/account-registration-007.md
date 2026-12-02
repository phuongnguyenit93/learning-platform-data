# Chống đăng ký hàng loạt: bảo vệ tài khoản, password hashing và tài nguyên hệ thống

**Chống đăng ký hàng loạt** (*bulk registration abuse prevention*) là tập hợp các biện pháp phát hiện, giới hạn và xử lý việc một tác nhân tự động hoặc một nhóm phối hợp tạo số lượng lớn tài khoản vượt quá mục đích sử dụng hợp lệ. Đối thủ có thể muốn tạo tài khoản giả để gửi spam, tận dụng tài nguyên miễn phí, lạm dụng khuyến mại, vượt hạn mức sản phẩm, hoặc đơn giản là làm cho dịch vụ cạn CPU, RAM, database và năng lực gửi email.

Trong một ứng dụng sử dụng mật khẩu, rủi ro này đặc biệt quan trọng: **mỗi lần tạo password hash phải tốn tài nguyên** để hạn chế dò đoán ngoại tuyến khi cơ sở dữ liệu bị lộ. Nhưng endpoint đăng ký thường được truy cập khi người dùng **chưa xác thực**. Nếu bất kỳ request nào cũng buộc server chạy Argon2id, bcrypt, scrypt hoặc PBKDF2, tính năng bảo mật có thể trở thành công cụ để đối thủ gây từ chối dịch vụ (*denial of service*, DoS).

Bài học thuộc chương **Đăng ký tài khoản** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là thiết kế một luồng đăng ký cân bằng: lưu mật khẩu bằng **password KDF có salt ngẫu nhiên riêng và work factor phù hợp**, không dùng mã hóa có thể giải mã hay hash nhanh trực tiếp; đồng thời ngăn đăng ký tự động, xác minh quyền sở hữu email, giảm rò rỉ thông tin tài khoản và giữ dịch vụ hoạt động khi tải bất thường.

## 1. Đăng ký hàng loạt khác người dùng đăng ký đông bất thường như thế nào?

Một chiến dịch ra mắt sản phẩm hoặc một lớp học cùng đăng ký có thể tạo đột biến lưu lượng **hoàn toàn hợp lệ**. Ngược lại, bot có thể phân tán yêu cầu qua nhiều địa chỉ IP để trông giống nhiều người dùng. Vì vậy, không nên quyết định “lạm dụng” chỉ từ số request lớn hoặc một IP gửi nhiều lần.

| Tình huống | Dấu hiệu quan sát được | Rủi ro cần phân biệt |
|---|---|---|
| Sự kiện mở đăng ký công khai | Nhiều người truy cập trong một khoảng thời gian ngắn | Lưu lượng hợp lệ; không được khóa nhầm hàng loạt |
| Bot tạo tài khoản để spam | Nhiều tài khoản mới có hành vi giống nhau ngay sau kích hoạt | Lạm dụng tính năng sản phẩm, danh tiếng và dữ liệu |
| Đăng ký hàng loạt để hưởng ưu đãi | Nhiều tài khoản có đặc điểm liên kết, dùng cùng nguồn tài nguyên | Gian lận khuyến mại, mất công bằng hạn mức |
| Request không ngừng vào endpoint đăng ký | Số lượng lớn input sai, CAPTCHA sai hoặc từ chối xác minh | CPU/API/database/email có thể bị cạn dù rất ít tài khoản hợp lệ |
| Nhiều request về cùng một email | Người dùng thử lại hoặc đối thủ quấy rối chủ hộp thư | Spam email, liệt kê tài khoản, xung đột trạng thái |
| Nhiều người chung NAT, mạng trường học hoặc văn phòng | Cùng IP nhưng là nhiều cá nhân hợp lệ | False positive nếu chỉ chặn theo IP |
| Botnet qua nhiều IP/IPv6 | Mỗi IP có ít request nhưng tổng rất lớn | Cần giới hạn toàn hệ thống, nhiều tín hiệu và điều phối phân tán |

**Nguyên tắc:** phát hiện hành vi không đồng nghĩa xác định chắc chắn ai là bot. Một hệ thống tốt có **nhiều mức phản ứng** (cho qua, giảm nhịp, thử thách bổ sung, hạn chế tác vụ, kiểm duyệt hoặc từ chối), có khả năng giải thích nội bộ và có đường hỗ trợ người dùng bị chặn nhầm.

## 2. Mô hình đe dọa và mục tiêu bảo vệ

Chống đăng ký hàng loạt phải bảo vệ nhiều tài sản, không chỉ số lượng bản ghi tài khoản.

| Tài sản/điểm nghẽn | Kẻ tấn công có thể gây gì? | Mục tiêu kiểm soát |
|---|---|---|
| **CPU/RAM của password KDF** | Bắt server hash hàng loạt mật khẩu không cần thiết | Lọc sớm, giới hạn số KDF đang chạy và hàng đợi hữu hạn |
| **Cơ sở dữ liệu** | Tạo hàng triệu tài khoản pending, kích hoạt tranh chấp khóa và index | Giới hạn tốc độ tạo, TTL, unique constraint, dọn dữ liệu an toàn |
| **Dịch vụ email/SMS** | Yêu cầu gửi mã xác minh dồn dập, gây spam và chi phí | Hạn mức gửi, cooldown, phân loại rủi ro, quota toàn hệ thống |
| **Danh tiếng email và số điện thoại của nạn nhân** | Dùng địa chỉ bên thứ ba để nhận email lặp lại không mong muốn | Giới hạn resend, phản hồi trung tính, chặn quấy rối |
| **Khuyến mại và tài nguyên miễn phí** | Tạo tài khoản đã xác minh để nhận nhiều quyền lợi | Điều kiện đủ quyền sau xác minh, hạn mức hành vi, kiểm soát gian lận |
| **Dữ liệu tài khoản** | Suy ra email đã đăng ký từ response hoặc timing | Chống account enumeration và lộ trạng thái pending/active |
| **Người dùng hợp lệ** | Bị chặn do dùng chung IP hoặc khó vượt CAPTCHA | Hạn chế false positive, hỗ trợ accessibility và cơ chế khiếu nại |

Đối thủ có thể:

- Thay địa chỉ IP hoặc dùng nhiều thiết bị/người điều khiển.
- Thử lại yêu cầu bằng script hoặc tự động hóa trình duyệt.
- Điều chỉnh nhịp gọi API để nằm dưới một hạn mức đơn lẻ.
- Sử dụng email tạm, địa chỉ có dấu cộng hoặc nhiều tài khoản email hợp lệ.
- Gây tải lên endpoint phụ như resend verification, kiểm tra email trùng, hoặc tải trang đăng ký.

Không nên coi CAPTCHA, xác minh email hay rate limiting là **một rào cản tuyệt đối**. Chúng bổ sung lẫn nhau, và phải có ngân sách tổng thể cho phép server tiếp tục xử lý lưu lượng chính đáng.

## 3. Chống lạm dụng không được làm yếu password hashing

Hai bài toán khác nhau:

1. **Lộ cơ sở dữ liệu và dò đoán ngoại tuyến:** đối thủ có hash và salt, thử mật khẩu trên máy của họ. Cần password KDF chuyên dụng, salt riêng, tham số chi phí được benchmark, mật khẩu khó đoán và có thể thêm pepper được quản lý tách biệt.
2. **Đăng ký tự động/trực tuyến:** đối thủ gửi request để máy chủ tiêu tốn tài nguyên và tạo danh tính giả. Cần rate limit, kiểm tra dữ liệu, quota, xác minh và kiểm soát hành vi.

Salt không ngăn bot đăng ký; rate limiting không làm chậm các phép thử ngoại tuyến trên hash đã bị sao chép. **Không thể giảm work factor tùy theo tải để chữa cháy khi endpoint đăng ký bị đánh**: kẻ tấn công có thể chủ động tạo quá tải nhằm khiến các tài khoản mới được lưu với hash yếu hơn.

Ví dụ một hash Argon2id minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<digest_base64>
~~~

Nó chứa thuật toán, cost, salt và digest; **không phải dữ liệu có thể giải mã** thành mật khẩu gốc. Tham số `m=65536 KiB`, `t=3`, `p=1` chỉ là ví dụ cho bài toán tính tài nguyên, không phải cấu hình mặc định được khuyên dùng ở mọi hệ thống. Nếu dùng bcrypt, cần cân nhắc cost và giới hạn xử lý **72 byte** của nhiều thư viện; nếu dùng scrypt hay PBKDF2 phải cấu hình đúng tham số và salt. Một chính sách được phê duyệt chỉ nên thay đổi qua benchmark và quản lý phiên bản.

## 4. Kiến trúc phòng thủ nhiều tầng

Một luồng đăng ký có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu đăng ký qua HTTPS"] --> B["Edge: giới hạn payload, bot signals, rate limits"]
    B --> C{"Có được tiếp nhận?"}
    C -->|Không| X["Giảm nhịp / từ chối an toàn"]
    C -->|Có| D["Kiểm tra schema, định dạng, chính sách, rủi ro"]
    D --> E{"Hợp lệ và đủ điều kiện?"}
    E -->|Không| Y["Phản hồi phù hợp, không chạy KDF"]
    E -->|Có| F["Kiểm tra quota nghiệp vụ và nguồn"]
    F --> G{"Cần bước chống lạm dụng bổ sung?"}
    G -->|Có| H["Challenge hoặc xác minh kênh sở hữu"]
    G -->|Không| I["Cho phép đi tiếp"]
    H --> I
    I --> J["Xin suất KDF hữu hạn nếu cần hash ở bước này"]
    J --> K{"Có suất trong giới hạn chờ?"}
    K -->|Không| X
    K -->|Có| L["Hash mật khẩu với salt mới, work factor được phê duyệt"]
    L --> M["Giao dịch lưu tài khoản + trạng thái + outbox"]
    M --> N["Gửi xác minh qua queue có hạn mức"]
    N --> O["Tài khoản chờ xác minh/khả năng sử dụng hạn chế"]
~~~

Sơ đồ mô tả **mô hình hash khi thu mật khẩu ở bước đăng ký**. Nếu xác minh email **trước khi hỏi mật khẩu**, các bước `J`–`L` sẽ xảy ra sau khi kênh sở hữu được xác nhận; ứng dụng không được yêu cầu rồi giữ mật khẩu plaintext trong thời gian chờ xác minh.

Các lớp phòng thủ có vai trò khác nhau:

- **Edge/WAF/API gateway:** chặn payload quá lớn, lượng request bất thường và một phần traffic bot trước khi vào các tầng đắt đỏ.
- **Ứng dụng:** kiểm tra input, chính sách mật khẩu, trạng thái bước đăng ký, rủi ro tài khoản, giới hạn số lần hash và số lần gửi mã.
- **Kho dữ liệu:** ràng buộc duy nhất, trạng thái pending/verified, thời hạn dữ liệu, cập nhật có điều kiện và transaction.
- **Email/SMS:** hàng đợi có quota, deduplication và chính sách cooldown; tránh biến endpoint xác minh thành máy gửi spam.
- **Sau kích hoạt:** phân quyền theo trạng thái và kiểm soát quyền lợi; email đã xác minh **không bảo đảm** người dùng là người duy nhất hoặc không phải bot.

## 5. Hai cách bố trí xác minh email và bước tạo hash

### Mô hình A — Thu mật khẩu và hash ngay, tài khoản chờ kích hoạt

1. Người dùng cung cấp email và mật khẩu.
2. Server kiểm tra đầu vào, hạn mức, chính sách mật khẩu và quota.
3. Server **tạo password hash với salt riêng** rồi lưu bản ghi `PENDING_VERIFICATION`.
4. Server xếp hàng email xác minh và trả thông báo trung tính.
5. Người dùng xác minh quyền sở hữu email; tài khoản chuyển sang trạng thái được phép sử dụng theo chính sách.

**Ưu điểm:** người dùng chỉ nhập mật khẩu một lần, dữ liệu credential không tồn tại dưới dạng plaintext trong kho lưu trữ. **Đánh đổi:** bot có thể gây chi phí KDF và tạo nhiều tài khoản pending chưa hoàn tất. Cần quota hash, quota pending và TTL dọn dẹp.

### Mô hình B — Xác minh email trước, sau đó mới nhận mật khẩu

1. Người dùng nhập email; server kiểm tra hạn mức và điều kiện tạo thử thách.
2. Server tạo token xác minh an toàn và gửi theo quota, chưa thu mật khẩu.
3. Người dùng hoàn tất xác minh email.
4. Server cho phép bước đặt mật khẩu với một **session đăng ký tạm thời có phạm vi hẹp**.
5. Server mới thực hiện password KDF với salt mới và tạo tài khoản.

**Ưu điểm:** giảm lượng KDF phải thực hiện cho các email chưa chứng minh được quyền sở hữu. **Đánh đổi:** luồng phức tạp hơn, phải bảo vệ trạng thái tạm, chống tái sử dụng thử thách và đảm bảo không có quyền lợi tài khoản trước khi hoàn tất.

| Câu hỏi thiết kế | Mô hình A | Mô hình B |
|---|---|---|
| Password KDF được chạy lúc nào? | Trước xác minh email | Sau khi quyền sở hữu email được xác minh |
| Bot dùng email không kiểm soát được có ép KDF không? | Có thể, nếu lọt các lớp hạn mức | Khó hơn nếu bước email thực sự bắt buộc trước password |
| Có thể lưu mật khẩu plaintext trong thời gian chờ? | **Không** | **Không**, vì chưa nên thu mật khẩu |
| Có cần quản lý trạng thái chờ xác minh? | Có | Có, cho thử thách và phiên đăng ký |
| Khi email đã xác minh thì tài khoản chắc chắn là người thật? | Không | Không |

**Tuyệt đối tránh mô hình sai:** nhận mật khẩu, lưu plaintext vào bảng `pending_registrations` hoặc message queue để “hash sau khi người dùng bấm link”. Mật khẩu có thể bị lộ qua database, backup, queue, log và sự cố hạ tầng. Nếu muốn trì hoãn KDF cho đến sau xác minh, **hãy trì hoãn cả việc thu mật khẩu**.

## 6. Rate limiting cần nhiều khóa giới hạn, không chỉ IP

Một cơ chế giới hạn đơn nhất như “mỗi IP tối đa N lần mỗi phút” thường không đủ:

- Người dùng trên cùng mạng trường học/doanh nghiệp chia sẻ IP, có thể bị chặn nhầm.
- Bot có thể phân tán qua nhiều IP hoặc thay địa chỉ IPv6.
- Một người có thể quấy rối một địa chỉ email bằng cách liên tục yêu cầu tạo/xác minh tài khoản từ nhiều nguồn.
- Dịch vụ vẫn có thể quá tải khi rất nhiều nguồn đều nằm dưới hạn mức riêng.

Thiết kế nên có **nhiều tầng khóa giới hạn**, cân nhắc quyền riêng tư và khả năng bị né tránh:

| Phạm vi giới hạn | Ví dụ tác vụ kiểm soát | Rủi ro/đánh đổi |
|---|---|---|
| IP hoặc dải mạng đã chuẩn hóa | Request đăng ký ở gateway | False positive với NAT; cần cẩn trọng IPv6/proxy |
| Định danh tạm có chữ ký/chống sửa | Tốc độ hoàn tất một luồng đăng ký | Có thể bị xóa cookie hoặc đổi trình duyệt |
| Email chuẩn hóa / mục tiêu nhận email | Gửi lại mã, số lần bắt đầu luồng | Cần tránh lộ tồn tại tài khoản và không khóa vĩnh viễn một nạn nhân |
| Thiết bị/tín hiệu rủi ro được phép xử lý | Chặn bot phát tán qua nhiều IP | Có rủi ro tracking, accessibility và false positive |
| Domain hoặc đặc điểm mạng theo chính sách | Quan sát cụm đăng ký bất thường | Không chặn cả domain phổ biến hoặc email dùng chung vì định kiến máy móc |
| **Toàn dịch vụ/region** | Tổng request, KDF/giây, email/giây, pending accounts | Tránh nhiều nguồn nhỏ cộng lại gây DoS |
| **Theo quyền lợi nghiệp vụ** | Tài khoản hưởng trial, gửi nội dung, nhận ưu đãi | Giới hạn đăng ký chưa chắc ngăn lạm dụng sau kích hoạt |

Những khóa này không cần kết hợp theo “mỗi yêu cầu phải qua một điểm số không minh bạch”. Nên có chính sách rõ cho trường hợp quá hạn, cơ chế giảm nhịp phù hợp và khả năng xem xét false positive.

### Token bucket minh họa

**Token bucket** cho phép một lượng burst có kiểm soát và tái cấp hạn mức theo thời gian. Giả sử bucket có sức chứa `B`, tốc độ nạp `r` token/giây và tác vụ tốn 1 token:

\[
\operatorname{tokens}_{new}=\min(B,\operatorname{tokens}_{old}+r\cdot\Delta t).
\]

Nếu đủ token, giảm 1 và chấp nhận; nếu không đủ thì giảm nhịp/từ chối hoặc yêu cầu bước bảo vệ bổ sung. Ví dụ **chỉ để mô phỏng**:

~~~text
per-source burst capacity = 5 registrations
refill rate               = 1 registration / 60 seconds

global KDF pool           = separately bounded
global email send quota   = separately bounded
~~~

Không dùng các con số này làm chính sách mặc định; phải điều chỉnh theo lưu lượng hợp lệ, sự kiện cao điểm, mức gian lận và khả năng hỗ trợ người dùng. Trong hệ thống nhiều instance, bộ đếm phải có cơ chế **atomic** và phạm vi nhất quán (ví dụ bộ lưu trữ phân tán phù hợp), nếu không bot có thể tận dụng các instance độc lập.

**Ranh giới tin cậy của IP:** nếu hệ thống nằm sau reverse proxy/CDN, chỉ lấy IP client từ header do **proxy tin cậy đã xác thực và chuẩn hóa** cung cấp. Không tin trực tiếp `X-Forwarded-For` do một client tùy ý gửi; điều đó khiến khóa hạn mức bị giả mạo. Với IPv6, cần cách chuẩn hóa mạng hợp lý nhưng không khóa toàn bộ người dùng hợp lệ do gom dải quá rộng.

## 7. Giữ công bằng với người dùng hợp lệ

Chống đăng ký hàng loạt tốt không đồng nghĩa bắt mọi người vượt cùng một CAPTCHA khó hoặc từ chối mọi IP có nhiều request. Một số tình huống cần phương án thay thế:

1. **Lưu lượng sự kiện:** điều chỉnh công suất/hạn mức theo kế hoạch dựa trên nhu cầu thật, không bỏ hoàn toàn bảo vệ.
2. **Mạng dùng chung:** kết hợp nhiều tín hiệu thay vì khóa vĩnh viễn IP của trường học, công ty, hộ gia đình.
3. **Người dùng cần trợ năng:** challenge phải hỗ trợ trình đọc màn hình, bàn phím, phương thức thay thế; không phụ thuộc hoàn toàn vào hình ảnh khó đọc.
4. **Đường khôi phục hợp lệ:** nếu một email liên tục bị người khác gửi request, chủ hộp thư vẫn cần cách liên hệ hỗ trợ hoặc thực hiện xác minh an toàn.
5. **Quyền riêng tư:** chỉ thu thập tín hiệu chống bot cần thiết, giới hạn thời gian lưu và quyền truy cập; không xây hệ thống theo dõi thiết bị quá mức chỉ để chống đăng ký.

Một quyết định rủi ro nên có thể giải thích ở nội bộ bằng lý do chính sách, không cần tiết lộ chi tiết giúp bot né luật cho client. Với người dùng hợp lệ, phản hồi cần hữu ích như đề nghị thử lại sau hoặc dùng một cách xác minh khác, nhưng không vô tình cho biết email mục tiêu đã có tài khoản.

## 8. Xác minh email an toàn và tránh biến hệ thống thành công cụ spam

Xác minh quyền sở hữu email giúp hạn chế tạo tài khoản bằng địa chỉ mà đối thủ **không kiểm soát**, nhưng không chứng minh người đăng ký là con người hay mỗi email tương ứng một người. Các điểm cốt lõi:

**Token xác minh**

- Sinh token từ CSPRNG với entropy đủ mạnh; đối với link ngẫu nhiên, thường sử dụng ít nhất 128 bit khi thiết kế cho phép.
- Ràng buộc token với đúng **mục đích, luồng/tài khoản pending và thời hạn**; không dùng token reset mật khẩu làm token đăng ký nếu không thiết kế quyền riêng rõ ràng.
- Lưu digest/HMAC của token khi phù hợp để không giữ token thô trong database; token nhận qua link được đối chiếu với bản ghi tương ứng.
- Token nên có thời gian sống giới hạn, **chỉ dùng một lần** bằng cập nhật nguyên tử; token cũ phải bị vô hiệu theo chính sách khi phát lại/chuyển trạng thái.
- Không ghi token đầy đủ vào log, analytics, URL lịch sử nội bộ hoặc `Referer` đến bên thứ ba; trang có token cần có chính sách referrer và tài nguyên ngoài phù hợp.
- Với mã ngắn/OTP, yêu cầu giới hạn số lần thử nghiêm ngặt và cơ chế chống thử đoán; **không xem mã 6 chữ số như token ngẫu nhiên 128 bit**.

**Gửi và gửi lại**

- Áp dụng hạn mức riêng cho khởi tạo và **resend** theo mục tiêu email, nguồn, luồng pending và quota toàn dịch vụ.
- Có khoảng thời gian chờ và cơ chế hợp nhất yêu cầu lặp lại, để một request thất bại/retry không gửi nhiều email giống nhau.
- Không gửi thông báo vô tận đến một địa chỉ nạn nhân theo lệnh của bot.
- Theo dõi bounce, complaint và tốc độ gửi, tránh suy ra người dùng “đã xác minh” chỉ vì email được gửi thành công.
- Nếu xử lý link có nguy cơ bị email scanner truy cập tự động, **không tự kích hoạt tài khoản chỉ qua một GET không cần chủ ý**; có thể dùng trang xác nhận và thao tác POST/đồng ý có ràng buộc phiên/chính sách.

### Luồng trạng thái đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> INITIATED: Bắt đầu hợp lệ
    INITIATED --> PENDING_EMAIL: Đã phát thử thách
    PENDING_EMAIL --> VERIFIED_CHANNEL: Token hợp lệ, còn hạn
    PENDING_EMAIL --> EXPIRED: Hết hạn
    PENDING_EMAIL --> CANCELLED: Hủy hoặc vượt chính sách
    VERIFIED_CHANNEL --> ACTIVE: Hoàn tất các bước đăng ký cần thiết
    VERIFIED_CHANNEL --> EXPIRED: Hết hạn bước đăng ký
    ACTIVE --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

Trạng thái cụ thể phụ thuộc mô hình A/B. Nếu hash mật khẩu ngay (mô hình A), `PENDING_EMAIL` có thể đã chứa **hash an toàn** chứ không phải plaintext. Nếu mô hình B, chỉ nên thu mật khẩu sau `VERIFIED_CHANNEL`. Trước `ACTIVE`, tài khoản không nên được hưởng quyền hoặc quota không dành cho tài khoản chưa xác minh.

## 9. Tránh account enumeration và quấy rối email

Endpoint có thể vô tình tiết lộ một email đã đăng ký:

~~~text
POST /register {"email":"a@example.test"}

Response A: "Email đã tồn tại" (khi có tài khoản)
Response B: "Đã gửi xác minh" (khi chưa có)
~~~

Hoặc hai nhánh trả cùng nội dung nhưng thời gian, mã HTTP, redirect, số lần gửi email hoặc thông tin trong trang lại khác nhau rõ rệt. Kẻ tấn công có thể dùng những khác biệt đó để **liệt kê tài khoản**.

Một thiết kế giảm rủi ro có thể trả phản hồi trung tính:

> Nếu địa chỉ này đủ điều kiện thực hiện đăng ký, chúng tôi sẽ gửi hướng dẫn tương ứng.

Phản hồi chung **không có nghĩa phải gửi email trong mọi trường hợp**. Cần chính sách tránh spam cho tài khoản đã tồn tại, pending hoặc đang cooldown. Các trạng thái bên trong có thể khác nhau, nhưng client không nên nhận thông tin quá chi tiết giúp xác định account. Đồng thời, gửi email thông báo cho tài khoản hiện hữu cũng phải có quota và cơ chế chống quấy rối.

Timing leak cần được xem xét, song không nên ép mọi request chạy password KDF đắt đỏ chỉ để làm latency giống nhau: điều đó mở thêm bề mặt DoS. Thiết kế nên ưu tiên **giảm dữ liệu nhạy cảm trong phản hồi, giới hạn thử, xử lý bất đồng bộ và kiểm thử đo thực tế**.

## 10. Ngân sách CPU/RAM cho password KDF

Với Argon2id, mỗi lần hash có thể sử dụng hàng chục đến hàng trăm MiB RAM tùy cấu hình. Nếu không giới hạn số tác vụ, một đợt đăng ký hàng loạt có thể làm nhiều instance hết bộ nhớ.

Giả sử một cấu hình **minh họa, không phải chuẩn bắt buộc**:

~~~text
Argon2id:
  memory cost m      = 65536 KiB = 64 MiB
  time cost t        = 3
  parallelism p      = 1

Per-instance limits:
  max running KDF    = 6
  max waiting KDF    = 10
  KDF execution mean = 0.2 seconds (giả định từ benchmark)
~~~

Vùng bộ nhớ cấu hình cho sáu tác vụ đồng thời khoảng:

\[
RAM_{\mathrm{KDF}} = 6\times64 = 384\ \mathrm{MiB}.
\]

**384 MiB không phải tổng RAM của instance**: còn bộ nhớ ứng dụng, thư viện, worker, overhead cấp phát, cache và dự phòng. CPU có thể thành nút thắt trước giới hạn RAM. Một pool sáu suất với mỗi tác vụ mất 0,2 giây có trần thông lượng lý tưởng khoảng \(6/0{,}2=30\) tác vụ/giây **trong giả định thời gian không thay đổi khi song song**; đo thực tế có thể thấp hơn đáng kể do cạnh tranh CPU/băng thông bộ nhớ.

### Ví dụ tác dụng của lọc sớm

Giả sử có **120 request đăng ký/giây** ở một đợt lạm dụng. Sau rate limit, kiểm tra dữ liệu và các bước xác minh, chỉ **10%** thực sự được cấp phép chạy password KDF:

~~~text
incoming requests      = 120 / second
admitted to KDF         = 12 / second
assumed KDF time       = 0.2 second
mean running KDF tasks ~= 12 * 0.2 = 2.4
configured memory      ~= 2.4 * 64 = 153.6 MiB (giá trị trung bình)
~~~

Ước lượng dùng **Little's Law** trong trạng thái ổn định và thời gian trung bình **ở giai đoạn KDF**. `2.4` là số tác vụ đang chạy **trung bình**, không phải số nguyên giới hạn hoặc đỉnh. Burst có thể tạo nhiều request đồng thời, làm thời gian KDF tăng và dẫn tới queue dài. Vì vậy, luôn cần **hạn mức KDF chạy đồng thời**, **hàng đợi hữu hạn** và **cách từ chối khi không còn suất**.

Không bao giờ dựa vào việc “một phép hash có thời gian khoảng 200 ms” để suy ra chắc chắn hệ thống chịu được tải. Phải benchmark theo loại instance, CPU quota, RAM limit, tải đăng nhập/đổi mật khẩu chạy chung và tình huống KMS/pepper chậm hoặc lỗi (nếu dùng).

## 11. Cấu trúc dữ liệu: pending, idempotency, unique constraint và outbox

Một dạng schema khái niệm:

~~~text
registration_attempt
  attempt_id
  normalized_email_key
  state                     # INITIATED / PENDING_EMAIL / VERIFIED / ...
  expires_at
  last_challenge_sent_at
  resend_count
  version

verification_challenge
  challenge_id
  attempt_id
  purpose
  token_digest
  expires_at
  consumed_at

account
  account_id
  normalized_email_key       # unique theo chính sách định danh
  account_state
  password_hash              # nếu đã thu mật khẩu, chỉ lưu KDF hash
  credential_version

outbox_email_event
  event_id
  attempt_id
  template_type
  delivery_state
  dedupe_key
~~~

**Không lưu mật khẩu plaintext** trong `registration_attempt`, event, cache bền vững hoặc outbox. Với mô hình xác minh email trước, bản ghi pending không cần chứa password hash; với mô hình hash trước, tài khoản pending có thể giữ hash an toàn nhưng phải có TTL/quota. Các trường chỉ là sơ đồ, không phải DDL có thể dùng nguyên xi.

Một số yêu cầu giao dịch:

- **Ràng buộc duy nhất ở database** là nguồn sự thật cuối cùng cho email/định danh tài khoản, vì hai request có thể cùng vượt qua kiểm tra “chưa tồn tại”.
- **Cập nhật có điều kiện hoặc khóa giao dịch** khi tiêu thụ token xác minh, chuyển trạng thái hoặc đặt credential, để token chỉ được dùng một lần và không có tài khoản nhân đôi.
- **Idempotency** của thao tác đăng ký/gửi lại giúp retry mạng không tạo thêm tài khoản hoặc nhiều email; idempotency key phải có phạm vi, thời hạn và không tự trở thành khóa dùng để bỏ qua quota.
- **Transactional outbox** có thể giúp đồng bộ việc commit trạng thái đăng ký với sự kiện gửi mail. Worker gửi email có thể retry, vì vậy `dedupe_key` và kiểm soát gửi lặp cũng quan trọng.
- **TTL và cleanup** loại bỏ bản ghi pending hết hạn, token đã dùng và dữ liệu không còn cần; phải tôn trọng chính sách lưu trữ, kiểm toán và an toàn khôi phục.

Không dùng việc `INSERT` thành công làm bằng chứng quyền sở hữu email đã được xác minh hoặc một người dùng là “người thật”.

## 12. Mã giả: xử lý đăng ký với giới hạn tải

Mã sau minh họa **mô hình A** (hash ngay nhưng tài khoản pending). Đây là mã giả, không thể copy nguyên vào framework; giả định các primitive rate limit, KDF, transaction và email queue đã được triển khai và bảo vệ đúng.

~~~text
function beginRegistration(request, context):
    requireTLS(context)
    rejectOversizedBody(request)
    enforceEdgeAndGlobalRegistrationLimits(context)
    validateRequestSchema(request)

    emailKey = normalizeEmailWithDocumentedPolicy(request.email)
    validateEmailSyntax(emailKey)
    validatePasswordPolicyAndByteLimits(request.password)

    risk = evaluateMinimalNecessaryRiskSignals(context, emailKey)
    if risk.requiresChallenge:
        requireApprovedChallengeCompletion(context)

    # Quota đa chiều, chống lạm dụng và email harassment.
    enforceLimitsBySourceAndEmailAndGlobalCapacity(context, emailKey)

    # Không dùng kết quả tìm account để trả thông báo lộ tồn tại.
    result = lookupRegistrationEligibilitySafely(emailKey)
    if not result.canCreate:
        maybeSendPermittedNeutralNoticeWithinQuota(emailKey)
        return neutralRegistrationResponse()

    # Giữ mật khẩu chỉ trong ngữ cảnh xử lý hiện tại.
    withBoundedKdfPermit(maxRunning, maxWaiting, shortTimeout):
        encodedHash = approvedPasswordHasher.hash(
            request.password,
            currentPasswordHashPolicy
        )  # Thư viện sinh salt mới.

    begin transaction
        createPendingAccountUnderUniqueConstraint(emailKey, encodedHash)
        createVerificationChallengeWithExpiry()
        enqueueEmailEventInTransactionalOutboxIfAllowed()
    commit

    return neutralRegistrationResponse()

function completeVerification(challengeToken, requestContext):
    enforceChallengeRateLimits(requestContext)
    validateChallengeTokenSyntaxAndBounds(challengeToken)
    begin transaction
        matchUnexpiredChallengeDigest(challengeToken)
        requireCorrectPurposeAndPendingState()
        consumeChallengeAtomically()
        activateOrAdvanceRegistrationWithoutGrantingExtraRights()
    commit
    return safeVerificationResult()
~~~

Ví dụ cố ý không log email thô, mật khẩu, hash, token hay pepper. Hệ thống thật có thể cần xử lý account đã tồn tại với luồng thông báo riêng nhưng vẫn trả phản hồi không tiết lộ thông tin. Khi KDF hoặc database lỗi, không được ghi trạng thái credential rỗng hoặc **chuyển sang SHA-256 trực tiếp để giảm tải**.

### Biến thể: email-first

Nếu chọn mô hình B, `beginRegistration` chỉ khởi tạo thử thách email sau các lớp hạn mức. Sau khi xác minh, endpoint `setPassword` nhận mật khẩu **lần đầu**, kiểm tra session đăng ký tạm, xin một suất KDF, tạo salt/hash rồi commit tài khoản. Không truyền mật khẩu qua email hoặc để client nhận một token vô thời hạn có thể dùng để tạo tài khoản hàng loạt.

### Vì sao kiểm tra uniqueness trước KDF chưa đủ?

Hai request có thể đồng thời thấy email “chưa tồn tại”, cả hai chạy KDF rồi cùng cố tạo account. Chỉ **unique constraint + transaction** mới đảm bảo không có bản ghi trùng. Kiểm tra trước giúp giảm một phần chi phí, nhưng không phải cơ chế đảm bảo tính nhất quán và có thể lộ trạng thái tài khoản nếu phản hồi quá khác nhau.

## 13. Progressive friction: khi nào cần challenge?

**Progressive friction** là cách tăng yêu cầu xác minh dựa trên rủi ro, thay vì đặt một rào cản khó cho tất cả người dùng. Ví dụ có thể:

| Mức rủi ro ước lượng | Phản ứng | Điều kiện tránh gây hại |
|---|---|---|
| Thấp | Tiếp tục đăng ký theo quota cơ bản | Vẫn áp dụng giới hạn tài nguyên toàn dịch vụ |
| Trung bình | Yêu cầu thêm bước xác nhận hoặc giảm nhịp | Không lộ tiêu chí nhạy cảm cho đối thủ, có đường hỗ trợ |
| Cao | Challenge phù hợp, kiểm tra bổ sung hoặc chờ | Đánh giá false positive, hỗ trợ accessibility |
| Nghiêm trọng/tấn công rõ | Từ chối có kiểm soát và cảnh báo vận hành | Không khóa vĩnh viễn nạn nhân hoặc cả mạng chung nếu chưa đủ bằng chứng |

CAPTCHA có thể nâng chi phí tự động hóa nhưng không chứng minh con người là duy nhất; dịch vụ giải CAPTCHA, bot tương tác và kịch bản dùng trình duyệt thật vẫn có thể vượt qua. Xác minh email có thể giảm việc dùng địa chỉ không kiểm soát nhưng **không ngăn tạo hàng loạt hộp thư**. Vì vậy cần bảo vệ cả **trước và sau khi tài khoản active**.

Các tín hiệu rủi ro phải được sử dụng phù hợp pháp luật, quyền riêng tư và chính sách lưu trữ dữ liệu. Không dùng thuộc tính nhạy cảm hoặc một đặc điểm đơn lẻ để tự động kết luận người dùng xấu; nên kiểm thử mức ảnh hưởng tới người dùng hợp lệ.

## 14. Hạn chế quyền tài khoản mới tạo

Ngay cả khi bot xác minh email thành công, tài khoản vẫn có thể bị dùng để spam hoặc lạm dụng tài nguyên. Một số sản phẩm cần áp dụng **hạn mức theo độ tin cậy/trạng thái**:

- Tài khoản chờ email không được gửi tin nhắn hàng loạt, nhận ưu đãi hoặc gọi API đắt đỏ nếu nghiệp vụ không yêu cầu.
- Tài khoản vừa active có hạn mức ban đầu cho hành vi có rủi ro, ví dụ gửi nội dung hoặc mời người khác; hạn mức có thể tăng theo tín hiệu sử dụng hợp lệ.
- Trial/khuyến mại có điều kiện chống tạo nhiều account để nhận lặp quyền lợi, nhưng không làm khóa oan người dùng chung hộ gia đình hoặc tổ chức.
- Hành vi sau đăng ký được giám sát bằng số liệu tổng hợp và tín hiệu phù hợp, không ghi lại mật khẩu hoặc token.
- Nếu cần xác thực mạnh hơn, có thể bổ sung MFA hoặc phương thức xác thực chống phishing cho hành động nhạy cảm.

Mục đích là tách **“đã tạo bản ghi”**, **“đã chứng minh quyền sở hữu kênh”** và **“được cấp một quyền lợi cụ thể”** thành ba quyết định độc lập.

## 15. Giám sát và ứng phó với chiến dịch đăng ký hàng loạt

Đội vận hành cần xem chỉ số không chỉ là tổng số tài khoản mới:

| Chỉ số | Ý nghĩa |
|---|---|
| Request bắt đầu đăng ký / phút | Quan sát lưu lượng vào theo nguồn và tổng dịch vụ |
| Tỷ lệ bị rate limit/challenge/từ chối | Phát hiện đột biến; cũng cần theo dõi false positive |
| Tỷ lệ xác minh email thành công | Giúp phân biệt chiến dịch spam với lưu lượng hợp lệ ở mức tổng hợp |
| Số bản ghi pending và tuổi tồn đọng | Phát hiện việc chiếm database và rủi ro không được dọn |
| Email gửi, resend, bounce, complaint | Bảo vệ hạ tầng và danh tiếng gửi mail |
| Số tác vụ password KDF/giây và đồng thời | Chỉ số trực tiếp cho nguy cơ bão hòa CPU/RAM |
| KDF latency p50/p95/p99, RSS đỉnh, queue wait | Quan sát điểm nghẽn khi nhiều request đến |
| Tỷ lệ lỗi tạo account, xung đột uniqueness, timeout | Phát hiện race condition, tải và lỗi hệ thống |
| Số tài khoản active có hành vi vi phạm quota | Phát hiện lạm dụng vượt qua bước xác minh |
| Tỷ lệ khiếu nại và chặn nhầm | Đảm bảo biện pháp bảo mật không làm hại người dùng hợp lệ |

Log phải **không** chứa password plaintext, pepper, token xác minh đầy đủ hoặc hash credential không cần thiết. Với email/IP, chọn cách quan sát và thời hạn lưu theo chính sách quyền riêng tư; những định danh băm cho thống kê cũng cần đánh giá khả năng suy ngược hoặc liên kết theo thời gian, không mặc nhiên coi là ẩn danh.

Trong sự cố, có thể áp dụng hạn mức tổng tạm thời, giới hạn email, giảm tốc độ nhận yêu cầu trước KDF, tăng sức chứa hạ tầng trong ngân sách và kiểm tra các cụm hoạt động đáng ngờ. Không đổi password hashing sang thuật toán yếu và không tắt xác minh email chỉ để vượt qua cơn tải.

## 16. Tình huống thực hành

### Tình huống A — Bot khiến Argon2id cạn RAM

Endpoint đăng ký gọi Argon2id ngay khi nhận JSON, không kiểm tra kích thước, số request hoặc suất KDF. Bot gửi hàng trăm yêu cầu đồng thời.

**Phân tích:** Argon2id tốn bộ nhớ là đặc tính bảo vệ hash trước dò đoán ngoại tuyến, nhưng có thể gây DoS nếu không điều phối. Cần kiểm tra đầu vào giá rẻ trước, rate limit và **semaphore KDF** có hàng đợi hữu hạn. Khi quá tải, từ chối an toàn; không giảm m/t cho các hash mới.

### Tình huống B — Một email nhận hàng nghìn thư xác minh

Mỗi lần gọi `resendVerification` hệ thống gửi ngay email mới, không cooldown và không giới hạn theo địa chỉ nhận.

**Phân tích:** Đây là lỗi chống quấy rối chứ không chỉ lỗi khối lượng đăng ký. Cần quota theo email, nguồn và toàn dịch vụ; gộp retry/idempotency, cooldown và quan sát complaint. Phản hồi công khai không nên tiết lộ email đó có tài khoản hay không.

### Tình huống C — Trường học tổ chức đăng ký cho 500 sinh viên

Hàng trăm người dùng hợp lệ kết nối qua một IP NAT. Hệ thống chỉ cho mỗi IP tạo ba tài khoản/ngày.

**Phân tích:** Một luật IP đơn lẻ có false positive nghiêm trọng. Cần xem tải tổng, sử dụng quota đa chiều, có cơ chế xác minh bổ sung và điều chỉnh công suất cho sự kiện hợp lệ. Không mặc nhiên cho phép mọi yêu cầu, nhưng cũng không suy nhiều account cùng IP là bot.

### Tình huống D — Email-first nhưng lưu password trong queue

Ứng dụng thu mật khẩu cùng email, đưa plaintext vào queue chờ user bấm xác minh để tránh trả chi phí hash ngay.

**Phân tích:** Thiết kế này **không đạt** vì plaintext tồn tại trong hệ thống bền vững và backup. Nếu muốn tránh hash email chưa xác minh, chỉ thu email trước; **nhận mật khẩu sau khi đã hoàn tất bước sở hữu kênh**. Hoặc hash ngay theo mô hình A, sau khi đã qua kiểm soát abuse.

### Tình huống E — Bot vượt CAPTCHA và xác minh email

Đối thủ dùng nhiều hộp thư thuộc quyền kiểm soát và vượt qua challenge, tạo tài khoản active để lấy nhiều lần ưu đãi.

**Phân tích:** Email verification/CAPTCHA không chứng minh một người chỉ có một account. Cần chính sách hạn mức **theo quyền lợi** và đánh giá hành vi sau đăng ký, kết hợp tín hiệu hợp pháp nhưng tránh suy đoán quyền sở hữu từ IP hoặc thiết bị đơn lẻ.

### Tình huống F — Cùng email đăng ký đồng thời

Hai request cùng vượt qua bước “email chưa có”, hash mật khẩu rồi ghi dữ liệu.

**Phân tích:** Kiểm tra trước không bảo đảm uniqueness trong điều kiện race. Dùng unique constraint tại database, transaction và xử lý xung đột trả phản hồi phù hợp. Tối ưu lọc sớm để giảm KDF lãng phí nhưng vẫn đặt tính nhất quán ở kho dữ liệu.

### Tình huống G — Lộ database sau chiến dịch bot

Tổ chức từng giảm Argon2id xuống SHA-256 trực tiếp vì tải đăng ký cao. Sau đó database hash bị sao chép.

**Phân tích:** Những tài khoản được tạo trong giai đoạn dùng hash nhanh có thể bị dò đoán ngoại tuyến rất nhanh. Chống bot không được thay đổi tính an toàn của password hashing. Cần khôi phục chính sách KDF, đánh giá sự cố các bản sao hash đã lộ và kế hoạch nâng cấp/đặt lại mật khẩu.

## 17. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả cần đạt |
|---|---|
| Đăng ký hợp lệ số lượng thấp | Tạo tài khoản/pending đúng chính sách, không có chướng ngại không cần thiết |
| Hai yêu cầu đăng ký đồng thời cho một email | Unique constraint ngăn tài khoản trùng, xử lý giao dịch/response nhất quán |
| Burst cùng IP, nhiều user hợp lệ | Không chặn nhầm toàn bộ; có cơ chế quota và challenge bổ sung |
| Burst phân tán nhiều IP | Hạn mức tổng dịch vụ, quota email và suất KDF vẫn bảo vệ công suất |
| IPv6 đổi địa chỉ hoặc header proxy bị giả mạo | Không dựa vào `X-Forwarded-For` không tin cậy; chuẩn hóa nguồn đúng |
| Payload và mật khẩu rất dài, dữ liệu sai kiểu | Bị từ chối trước KDF theo chính sách, không cấp phát tài nguyên vô hạn |
| Email đã tồn tại, pending, chưa có account | API không dễ tiết lộ tình trạng qua body, status, redirect và timing |
| Resend cùng email nhiều lần | Cooldown/quota và dedupe hoạt động; không gửi hàng loạt thư quấy rối |
| Token xác minh hết hạn/sai mục đích/dùng lại | Không kích hoạt account; số lần đoán/kiểm tra được giới hạn |
| Hai request dùng cùng token đồng thời | Tối đa một thao tác chuyển trạng thái thành công nhờ transaction/atomic update |
| Email scanner truy cập link GET | Không tự động kích hoạt nếu thiết kế yêu cầu thao tác có chủ ý |
| Gửi email queue lỗi sau khi commit | Có outbox/retry theo chính sách, không tạo email vô hạn hoặc tài khoản nửa vời |
| Pool KDF đạt số suất tối đa | Hàng đợi hữu hạn, từ chối quá tải; không giảm work factor hoặc lưu plaintext |
| Đăng ký và đăng nhập cùng chịu tải | Đăng ký không chiếm hết CPU/RAM của xác minh đăng nhập hợp lệ |
| Tài khoản pending hết hạn | Dọn dữ liệu/token theo TTL và chính sách, không cấp quyền tài khoản active |
| Tài khoản vừa active lạm dụng quyền lợi | Quota nghiệp vụ và giám sát sau đăng ký vẫn phát hiện/giới hạn được |
| Bản ghi hash được tạo ở từng luồng | Salt ngẫu nhiên mới, thuật toán/cost được phê duyệt, verify đúng khi cần |
| Kiểm tra logs, event, backup, analytics | Không có mật khẩu plaintext, token xác minh đầy đủ hoặc pepper |
| Người dùng trợ năng/chặn nhầm | Có phương án xác minh thay thế và hỗ trợ phù hợp |

Ngoài unit test cho limiter, nên thực hiện **load test theo tải hợp lệ và tải lạm dụng**, kiểm thử race condition thực sự trên database, diễn tập lỗi email/KMS và đánh giá false positive. Một bài test “bot không tạo được tài khoản” chưa đủ nếu cùng lúc hệ thống khóa người dùng thật hoặc làm đăng nhập bị đình trệ.

## 18. Checklist thiết kế trước production

- [ ] Đã có mô hình đe dọa về bot đăng ký, spam email, lạm dụng quyền lợi, account enumeration và làm cạn KDF/database.
- [ ] Có rate limiting đa chiều theo nguồn, email/luồng và toàn dịch vụ; proxy/IP được chuẩn hóa đúng ranh giới tin cậy.
- [ ] Có admission control và giới hạn số tác vụ hash đồng thời/hàng đợi; khi quá tải **không hạ work factor**.
- [ ] Password hash dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt, salt CSPRNG riêng và tham số benchmark theo hạ tầng.
- [ ] Đã chọn rõ mô hình hash trước email hoặc email-first; **không lưu plaintext password ở trạng thái pending**.
- [ ] Token xác minh đủ entropy hoặc có chống đoán phù hợp, giới hạn thời hạn, đúng purpose và tiêu thụ nguyên tử.
- [ ] Có hạn mức gửi/resend email, cooldown, dedupe/outbox và giám sát bounce/complaint.
- [ ] Các phản hồi đăng ký không dễ làm lộ email có tài khoản; đã kiểm tra HTTP/timing và tránh cơ chế gây DoS để che timing.
- [ ] Database có unique constraint, transaction, idempotency phù hợp và TTL cleanup dữ liệu chưa xác minh.
- [ ] Chưa xác minh email không đồng nghĩa active; tài khoản mới còn chịu hạn mức theo hành vi/quyền lợi nếu nghiệp vụ cần.
- [ ] Có chính sách chống false positive, accessibility, hỗ trợ khách hàng và bảo vệ dữ liệu thu thập cho chống bot.
- [ ] Có metric lưu lượng, tỷ lệ chặn, KDF latency/RAM, queue, pending age, email và tỷ lệ xác minh; không log bí mật.
- [ ] Đã kiểm thử bot phân tán, NAT, concurrency, lỗi hạ tầng, replay token, spam resend và tải pha trộn đăng ký/đăng nhập.

**Kết luận:** Chống đăng ký hàng loạt không phải là một CAPTCHA hoặc một con số giới hạn IP, mà là **kiến trúc nhiều tầng** bảo vệ từ request, hạn mức, xác minh kênh sở hữu, password KDF, giao dịch dữ liệu đến quyền lợi sau kích hoạt. Hệ thống phải **lọc lạm dụng trước khi tiêu tốn tài nguyên đắt đỏ**, giới hạn số phép hash đồng thời và số email được gửi, nhưng vẫn tạo password hash với salt riêng và work factor được phê duyệt. Chọn đúng mô hình pending/email-first, không lưu plaintext trong hàng đợi, tránh liệt kê tài khoản và kiểm thử cả khả năng chịu tải lẫn chặn nhầm sẽ giúp đăng ký vừa an toàn vừa phục vụ được người dùng hợp lệ.
