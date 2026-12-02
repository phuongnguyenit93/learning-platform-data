# Captcha và challenge trong bảo vệ luồng đăng nhập

## 1. Bài toán: có password hashing tốt nhưng API vẫn có thể bị thử đoán

Một ứng dụng có thể lưu mật khẩu bằng **Argon2id**, **bcrypt**, **scrypt** hoặc **PBKDF2** với salt riêng và chi phí tính toán phù hợp, nhưng kẻ tấn công vẫn có thể gửi rất nhiều yêu cầu đăng nhập **trực tuyến**. Nếu người dùng tái sử dụng một mật khẩu bị lộ, kẻ tấn công thậm chí không cần phá hash mà chỉ thử chính mật khẩu đó qua API.

**CAPTCHA** và các loại **challenge** là biện pháp bổ sung để phân biệt, làm chậm hoặc tăng công sức đối với lưu lượng tự động có dấu hiệu lạm dụng. Trong chương **Rate limiting** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng phải được đặt cạnh các lớp kiểm soát khác: giới hạn tốc độ, hạn chế số tác vụ KDF đồng thời, theo dõi rủi ro, xác thực mạnh và bảo vệ phiên.

Giả sử một bot gửi hàng nghìn lần thử đăng nhập từ nhiều địa chỉ mạng. **Rate limiting** giới hạn khối lượng theo các khóa nhận diện; **challenge** có thể đòi thêm một bước trước khi cho thực hiện thao tác tốn CPU hoặc nhạy cảm. Tuy nhiên, một CAPTCHA bị giải hoặc vượt qua **không chứng minh người gửi là người dùng hợp lệ**, cũng không có nghĩa mật khẩu được cung cấp là đúng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt CAPTCHA, challenge theo rủi ro, MFA và rate limiting, nêu đúng mục tiêu của từng lớp.
2. Lập mô hình các mối đe dọa **brute force, password spraying, credential stuffing, account enumeration và DoS** tại login.
3. Thiết kế chính sách **chỉ thách thức khi cần**, tránh gây bất lợi không cần thiết cho người dùng hợp lệ.
4. Xác minh challenge **ở phía server**, kiểm tra thời hạn, mục đích, origin và chống phát lại theo khả năng provider.
5. Tích hợp bước challenge mà không cho client tự quyết định kết quả hoặc bỏ qua nhánh bảo vệ.
6. Đánh giá khả năng tiếp cận, quyền riêng tư, tỷ lệ chặn nhầm, chi phí vận hành và sự cố phụ thuộc nhà cung cấp.
7. Viết kiểm thử end-to-end và theo dõi hiệu quả bằng metrics, audit event an toàn.

> **Nguyên tắc chính:** CAPTCHA không thay thế **password KDF**, **rate limiting**, **MFA**, giới hạn tải hoặc bảo vệ session. Nó là một **tín hiệu/bước giảm lạm dụng**, không phải bằng chứng danh tính.

## 2. Threat model: CAPTCHA/challenge đang chống điều gì?

| Mối đe dọa | Hành vi đối phương | Challenge có thể giúp | Không tự giải quyết được |
| --- | --- | --- | --- |
| **Online brute force** | Liên tục thử mật khẩu cho một tài khoản | Tăng chi phí tương tác của luồng đáng ngờ | Mật khẩu yếu, giới hạn tốc độ và khả năng chịu tải |
| **Password spraying** | Thử một vài mật khẩu phổ biến trên nhiều tài khoản | Cản trở một phần lưu lượng tự động | Phân tán trên nhiều IP/thiết bị và enumeration |
| **Credential stuffing** | Dùng cặp user/password đã lộ | Có thể giảm tốc độ chiến dịch tự động | Kẻ có mật khẩu đúng vẫn có thể vượt CAPTCHA; cần MFA/passkeys |
| **Account enumeration** | Dò identifier có tồn tại hay không | Giới hạn khối lượng tra cứu | Thông báo, mã lỗi và độ trễ khác nhau vẫn có thể làm lộ trạng thái |
| **DoS vào KDF** | Gửi lượng lớn request khiến CPU/RAM cạn | Có thể chặn trước bước tính KDF đối với traffic đáng ngờ | Cần concurrency limit, queue/backpressure và rate limiting |
| **Spam reset/OTP** | Yêu cầu gửi nhiều mã/email đến nạn nhân | Thêm ma sát cho form công khai | Không thay cooldown, quota gửi và chống abuse theo đích |
| **Bot tạo tài khoản** | Tự động đăng ký hàng loạt | Hạn chế phần mềm tự động đơn giản | Không chứng minh danh tính hoặc ngăn tài khoản giả do người thật tạo |

CAPTCHA là biện pháp chống **tự động hóa** ở mức nhất định, không nhất thiết chống được bot tinh vi, người giải thuê, trình duyệt bị điều khiển hoặc nguồn đã bị xâm nhập. Không thiết kế chính sách với giả định “đã vượt CAPTCHA thì request hoàn toàn đáng tin”.

**Phân biệt hai môi trường tấn công:**

- **Đoán ngoại tuyến:** kẻ tấn công đã có password hash, salt và cost từ DB bị lộ; họ thử mật khẩu trên máy riêng. Không có login request để challenge. Cần KDF có cost phù hợp, salt riêng, mật khẩu khó đoán và bảo vệ DB/backup.
- **Đoán trực tuyến:** kẻ tấn công đi qua API của ứng dụng; rate limiter, challenge, MFA và giám sát có cơ hội can thiệp. Nhưng chính API cũng phải tránh bị biến thành công cụ DoS.

## 3. CAPTCHA, challenge, rate limiting và MFA khác nhau như thế nào?

| Cơ chế | Câu hỏi cần trả lời | Trạng thái có thể kết luận | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Rate limiting** | “Nguồn/đối tượng này còn được phép gửi bao nhiêu request?” | Cho phép, trì hoãn hoặc từ chối theo quota | Một khóa IP không đủ khi bot phân tán hoặc dùng NAT |
| **CAPTCHA** | “Request có tín hiệu giống thao tác của người hơn bot không?” | Challenge được giải hoặc risk signal đạt ngưỡng | Không xác minh danh tính hay bí mật mật khẩu |
| **Adaptive challenge** | “Có cần thêm bước dựa trên rủi ro của flow này?” | Bổ sung thao tác được yêu cầu/hoàn thành | Quy tắc và dữ liệu rủi ro có thể sai, gây false positive |
| **MFA / passkey** | “Người này có kiểm soát yếu tố xác thực được đăng ký không?” | Một hay nhiều yếu tố được xác minh | Phải thực hiện đúng protocol, chống phishing/replay |
| **Password KDF verify** | “Mật khẩu nhập có khớp verifier đã lưu không?” | Mật khẩu khớp/không khớp | Không chứng minh request không phải bot hoặc account chưa bị chiếm |
| **Device attestation** | “Client có đáp ứng một số thuộc tính thiết bị/app không?” | Tín hiệu về môi trường client | Không luôn khả dụng, có thể bị bypass và ảnh hưởng quyền riêng tư |

### 3.1. Các loại challenge phổ biến

1. **Visual CAPTCHA:** nhận diện hình, chọn đối tượng, ghép hình hoặc giải tác vụ trực quan; có chi phí tiếp cận và có thể bị công cụ tự động vượt qua.
2. **Audio/accessible alternatives:** cung cấp cách hoàn thành không phụ thuộc hình ảnh; vẫn cần đánh giá khả năng sử dụng thực tế.
3. **Background risk challenge:** nhà cung cấp đánh giá tín hiệu trình duyệt, mạng hoặc hành vi, có thể không yêu cầu người dùng thao tác. Kết quả là **tín hiệu xác suất**, không phải quyết định xác thực cuối cùng.
4. **Proof-of-work/client computation:** buộc client thực hiện tính toán; có thể làm khó automation đơn giản nhưng bất lợi cho thiết bị yếu, pin và người dùng mạng chậm.
5. **Step-up authentication:** yêu cầu thêm một yếu tố đã đăng ký hoặc phương thức có assurance cao hơn. Đây là **xác thực tăng cường**, không nên gọi đơn giản là CAPTCHA.
6. **Cooldown/interactive retry:** trì hoãn có kiểm soát hoặc yêu cầu người dùng chủ động thử lại. Đây là cơ chế điều tiết, không phải bằng chứng “người thật”.

Một sản phẩm có thể phối hợp nhiều loại, nhưng cần tránh chồng quá nhiều lớp gây vòng lặp challenge vô hạn. Chọn **mức ma sát tối thiểu đáp ứng rủi ro** và có đường hỗ trợ an toàn.

## 4. Dùng challenge theo rủi ro, không bắt mọi người giải liên tục

Đặt CAPTCHA cho mọi lượt đăng nhập có thể làm giảm bot đơn giản nhưng cũng gây phiền, đặc biệt với người dùng có khuyết tật, kết nối yếu, trình duyệt riêng tư hoặc thiết bị cũ. Chính sách tốt thường kết hợp tín hiệu để quyết định **không thách thức / thách thức / chặn hoặc điều tiết**.

### 4.1. Các tín hiệu được cân nhắc

| Nhóm tín hiệu | Ví dụ | Cách diễn giải thận trọng |
| --- | --- | --- |
| Lưu lượng theo nguồn | Tần suất request, lượng identifier khác nhau, tỷ lệ lỗi | NAT/VPN/proxy có thể dùng chung IP |
| Lịch sử theo tài khoản | Số lần thất bại, thay đổi kênh/method bất thường | Không khóa cứng chỉ vì người khác cố ý thử sai |
| Flow/session | Có token flow hợp lệ, cookie mới, request không theo trình tự | Cookie mất không đồng nghĩa người dùng là bot |
| Tốc độ gửi và trình tự | Request bất thường, lặp cùng bước, nhiều form submit | Người dùng dùng autofill, trợ năng hoặc retry mạng |
| Tín hiệu client từ provider | Risk score hoặc kết quả check có ký xác thực | Score có false positive và có thể thay đổi theo vùng/thiết bị |
| Chính sách hạ tầng | KDF queue cao, nguy cơ DoS, cạn CPU | Cần bảo vệ tài nguyên trước khi chạy hàm hash tốn kém |

Không nên coi **IP địa lý, loại trình duyệt hoặc thiết bị hỗ trợ trợ năng** là bằng chứng tội lỗi. Sử dụng tín hiệu phải đáp ứng chính sách quyền riêng tư, giới hạn retention và đánh giá tác động đối với nhóm người dùng.

### 4.2. Ví dụ ma trận quyết định

Các ngưỡng bên dưới **chỉ minh họa cách tổ chức policy**, không phải cấu hình an toàn mặc định cho mọi dịch vụ.

| Rủi ro/điều kiện | Hành động | Giải thích |
| --- | --- | --- |
| Lưu lượng bình thường, chưa có tín hiệu abuse | **Cho kiểm tra mật khẩu** theo quota | Không thêm ma sát không cần thiết |
| Một vài lần sai hoặc tín hiệu lạ mức trung bình | **Yêu cầu challenge** trước verify tiếp | Tăng chi phí tự động hóa mà không khóa tài khoản |
| Lưu lượng dồn dập, vượt quota nghiêm trọng | **Throttle/429 hoặc từ chối tạm** | Đừng cho phép giải CAPTCHA để vô hiệu hóa hard limit |
| User có thiết bị không thể giải CAPTCHA | **Phương án accessible hoặc bước thay thế an toàn** | Không loại trừ người dùng hợp lệ |
| Đăng nhập có mật khẩu đúng nhưng nguy cơ chiếm tài khoản cao | **MFA/passkey step-up** | CAPTCHA không chứng minh quyền sở hữu tài khoản |
| Provider challenge lỗi | **Degraded/fallback policy được phê duyệt** | Không mặc định “mọi request đều được thông qua” |

**Giới hạn cứng về tải phải luôn thắng.** Nếu CPU/pod đang đầy, một request mang CAPTCHA “đã giải” vẫn phải tuân theo quota, queue và năng lực KDF. Nếu không, kẻ tấn công chỉ cần qua challenge một lần rồi gửi lượng lớn công việc xác minh.

## 5. Thiết kế luồng đăng nhập có challenge

```mermaid
flowchart TD
    A["POST /login: identifier + password qua HTTPS"] --> B["Validate kích thước/kiểu; xác định flow ID"]
    B --> C["Rate limiter phân tán + giới hạn KDF concurrency"]
    C --> D{"Quota còn cho phép?"}
    D -- "Không" --> E["Throttle / 429; audit chung"]
    D -- "Có" --> F["Risk policy quyết định challenge"]
    F --> G{"Cần challenge?"}
    G -- "Không" --> L["Tra tài khoản, verify mật khẩu với KDF"]
    G -- "Có" --> H["Server yêu cầu challenge theo flow/action"]
    H --> I["Client hoàn tất CAPTCHA / phương án thay thế"]
    I --> J["Server gọi provider verify qua kênh bảo mật"]
    J --> K{"Token valid, đúng action/host/flow, chưa hết hạn/phát lại?"}
    K -- "Không" --> M["Từ chối bước challenge, kiểm soát retry"]
    K -- "Có" --> N["Đánh dấu token/flow đã sử dụng"]
    N --> L
    L --> O{"Mật khẩu và chính sách tài khoản hợp lệ?"}
    O -- "Không" --> P["Lỗi chung, cập nhật giới hạn thử"]
    O -- "Có" --> Q["MFA/step-up nếu policy yêu cầu"]
    Q --> R["Tạo session theo chính sách và audit"]
```

Trong sơ đồ, bước thách thức chỉ được xét **sau khi kiểm soát quota/tài nguyên ban đầu**. Tài khoản tồn tại hay không **không được tiết lộ qua văn bản challenge hay lỗi**. Việc yêu cầu challenge theo identifier cần tránh tạo kênh **account enumeration**: cùng một identifier giả có thể bị đối phương thử có chủ ý để xem khác biệt.

### 5.1. Thời điểm tính toán password hash

Khi server đã áp dụng rate limit và đã hoàn tất challenge bắt buộc, mới nên thực hiện KDF verify tốn CPU/RAM. Ví dụ Argon2id có thể cấp hàng chục MiB RAM cho một lượt verify; nếu request tự động vượt qua lớp lọc ban đầu không bị chặn, lượng KDF đồng thời có thể vượt giới hạn.

Nhưng không được dùng challenge làm lý do **bỏ qua xác minh mật khẩu, bỏ qua MFA hoặc giảm cost**. Verifier phải đọc đúng salt/thuật toán/chi phí đã lưu; nâng cost/rehash chỉ sau khi đã verify đúng và có điều kiện giao dịch an toàn.

### 5.2. Account enumeration và thông điệp lỗi

Những phản hồi như “Tài khoản này cần CAPTCHA vì đã có nhiều lần sai”, “Email chưa được đăng ký nên không cần challenge” có thể tiết lộ trạng thái tài khoản. Đối với client chưa xác thực:

- Dùng **thông điệp đăng nhập thất bại trung tính** theo chính sách.
- Không để status code, nhánh MFA, thời gian hoặc sự hiện diện challenge làm lộ trực tiếp thông tin không được phép biết.
- Có thể yêu cầu challenge theo **flow/risk tín hiệu chung** thay vì dựa thuần vào sự tồn tại của account.
- Kiểm thử cả identifier có và không có tài khoản; khác biệt timing có thể tồn tại ngoài text.

Không có lời hứa rằng **mọi request có thời gian phản hồi giống nhau**. Mục tiêu là giảm sự khác biệt có thể khai thác trong threat model thực tế.

## 6. Challenge token là credential tạm thời, không phải “đã xác minh”

Phần lớn CAPTCHA hiện đại trả một **opaque response token** cho client. Token đó được gửi **về server ứng dụng**, sau đó server gọi **endpoint kiểm tra của nhà cung cấp** bằng secret/cơ chế xác thực được cấp cho server. Một kết quả từ JavaScript hoặc tham số `captcha_passed=true` do client tự gửi **không đáng tin**.

### 6.1. Các bước xác minh bắt buộc

1. **Bảo vệ secret:** khóa server-side verify nằm trong secret manager/vault, không đưa vào HTML/JS, app mobile hoặc log.
2. **Chỉ gọi verify endpoint chính thức:** outbound HTTPS, TLS validation, tên host cho phép, timeout hữu hạn, không dùng URL do client cung cấp.
3. **Kiểm tra kết quả xác minh:** không chỉ `HTTP 200`; đọc trường **success/valid** và các dữ liệu đã được provider chứng thực theo contract.
4. **Đúng origin/hostname/site key:** chống token tạo cho một website khác được dùng lại ở dịch vụ này. Tên trường và logic tùy provider.
5. **Đúng action:** nếu dùng action-specific token, giá trị `login` phải được server kỳ vọng; không để token ở trang công khai khác qua được login.
6. **Đúng flow/bối cảnh:** challenge liên quan request/session/action cần được liên kết bằng trạng thái **do server phát hành**, không chỉ so string client tự gắn.
7. **Thời hạn và chống phát lại:** tôn trọng TTL/single-use do provider quy định, bổ sung kiểm soát reuse ở phía server khi cần. Không nhận token đã dùng hoặc quá hạn.
8. **Chính sách score:** với provider trả risk score, phải so ngưỡng **cấu hình server-side** và xử lý các trường hợp không đủ score/thiếu metadata.
9. **Trước khi chấp nhận:** xác nhận request vẫn tuân thủ quota và concurrency limit; challenge thành công không xóa lịch sử vi phạm quota.

Các provider có API/metadata khác nhau: không được giả định mọi dịch vụ đều trả `hostname`, `action`, `score`, `challenge_ts` hoặc định danh một lần dưới cùng tên field. Hãy **đọc tài liệu của provider thực tế** và kiểm thử cả phản hồi thiếu trường. Phần code sau mô tả contract nội bộ của ứng dụng, **không đại diện format response của một hãng cụ thể**.

### 6.2. Kết quả verify hợp lệ nhưng vẫn phải chống reuse

Ví dụ: một challenge được hoàn tất khi người dùng mở form. Nếu app cho phép gửi cùng một token trên vô số request đăng nhập, kết quả challenge có thể biến thành “vé đi qua” để thử hàng nghìn mật khẩu.

Để giảm rủi ro:

- Token do provider có TTL ngắn, **one-time** hoặc cơ chế chống replay theo contract cần được kích hoạt đúng.
- Liên kết challenge với **flow ID/action** hoặc ngữ cảnh rủi ro được server quản lý, không cho người dùng đổi action/tài khoản tùy ý sau khi có token.
- Nếu provider không thực thi one-time theo ngữ cảnh của ứng dụng, dùng **atomic claim** một dấu vết token an toàn trong kho có TTL, tránh race giữa nhiều node.
- Sau khi check thành công, quota vẫn áp dụng; không đổi trạng thái `rate_limited` thành `unlimited`.
- Không ghi token nguyên văn vào DB audit hoặc logs; nếu cần tạo khóa replay, dùng digest/HMAC chỉ lưu ở kho TTL bảo vệ chặt.

### 6.3. Ba loại kết quả quan trọng

| Kết quả | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **Verified** | Nhà cung cấp xác nhận token hợp lệ theo bối cảnh và policy | Đi tiếp tới bước KDF nếu quota và risk policy vẫn cho phép |
| **Rejected** | Token thiếu, sai, hết hạn, đã dùng hoặc không hợp lệ | Từ chối hoặc yêu cầu challenge mới có kiểm soát |
| **Unavailable** | Timeout, lỗi mạng, provider outage, response không đáng tin | Áp dụng **fallback policy được phê duyệt**, không coi là Verified |

Không đánh đồng `unavailable` với `rejected` trong metric điều tra, và **không tự động bỏ qua challenge khi provider lỗi**. Với người dùng thật, lỗi provider cần có trải nghiệm thử lại hoặc đường thay thế được bảo vệ, không làm kẹt trong vòng CAPTCHA.

## 7. Thiết kế trải nghiệm: an toàn nhưng không loại trừ người dùng

### 7.1. CAPTCHA phải có phương án tiếp cận

CAPTCHA chọn hình ảnh hoặc đọc ký tự méo có thể gây khó cho người khiếm thị, khiếm thính, người có hạn chế vận động, nhận thức hoặc sử dụng thiết bị hỗ trợ. Một hệ thống chỉ cung cấp thử thách bằng hình ảnh có thể **chặn người dùng hợp lệ**, trái với mục tiêu dịch vụ.

Những điều nên chuẩn bị:

- Đánh giá theo **WCAG** và yêu cầu accessibility đang áp dụng; cung cấp phương án tương đương không phụ thuộc một giác quan.
- Cho phép thao tác bằng bàn phím, trình đọc màn hình, hiển thị thông báo lỗi có thể tiếp cận và có timeout phù hợp.
- Nếu cung cấp audio challenge, phải kiểm tra chất lượng thực tế, không xem “có nút âm thanh” là đã đủ hỗ trợ mọi người.
- Có đường thay thế an toàn khi người dùng không thể hoàn tất challenge, ví dụ step-up đã đăng ký, hỗ trợ đã xác minh hoặc một cơ chế chống bot khác được phê duyệt.
- Kiểm tra trường hợp kết nối chậm, trình duyệt chặn script/third-party cookie, app mobile và mạng có độ trễ cao.
- Không yêu cầu vô số lần challenge khi người dùng nhập sai một ký tự hoặc làm mới trang.

### 7.2. Quyền riêng tư và bên thứ ba

Một nhà cung cấp CAPTCHA có thể xử lý IP, thiết bị, tín hiệu trình duyệt, cookie, hành vi tương tác hoặc telemetry khác để phát hiện bot. Đây là một **quyết định xử lý dữ liệu**, không chỉ là chọn widget UI.

Trước khi tích hợp, cần đánh giá:

1. Loại dữ liệu thực sự được gửi, nơi xử lý/lưu, thời hạn và điều kiện của provider.
2. Yêu cầu pháp lý/hợp đồng, chính sách cookie/consent nếu áp dụng.
3. Khả năng người dùng không chấp nhận theo dõi mà vẫn có đường đăng nhập hợp lệ.
4. Khả năng chạy trên môi trường hạn chế mạng hoặc khu vực provider không hoạt động.
5. Chính sách giữ/truy cập log sự kiện challenge, không ghi token hoặc fingerprint thiết bị quá mức.

Không hiển thị nội dung “Xác minh bạn là con người” như một lời khẳng định đã định danh người dùng. Kết quả CAPTCHA tốt nhất vẫn chỉ là **tín hiệu về khả năng tự động hóa**.

### 7.3. UX mẫu khi cần challenge

```text
Chúng tôi cần thực hiện thêm một bước xác minh để bảo vệ
luồng đăng nhập của bạn.

Hoàn thành thử thách bên dưới hoặc chọn phương án hỗ trợ
tiếp cận được cung cấp.

Nếu bước xác minh không hoạt động, bạn có thể thử lại sau
hoặc dùng kênh hỗ trợ chính thức.
```

Không nêu “Bạn bị nghi là bot”, không công khai điểm rủi ro chi tiết hoặc lý do từ khóa tài khoản. Nếu challenge thất bại do server/provider, không quy lỗi cho người dùng và không làm họ mất cơ hội đăng nhập chỉ vì lỗi hạ tầng.

## 8. Code Python: ra quyết định challenge tách biệt với xác minh mật khẩu

Ví dụ đầu tiên là một **policy engine thuần** dùng dữ liệu tổng hợp do hệ thống tạo ra. Nó **không triển khai một rate limiter phân tán** và không lấy chỉ số từ client. Các ngưỡng là **giả định để học logic**, không phải cấu hình production.

```python
from dataclasses import dataclass
from enum import Enum


class GateAction(str, Enum):
    ALLOW = "allow"
    CHALLENGE = "challenge"
    THROTTLE = "throttle"


@dataclass(frozen=True)
class AbuseSignals:
    # Các chỉ số do hệ thống thu thập/kiểm tra, không do client tự khai.
    hard_quota_exceeded: bool
    recent_failures: int
    many_identifiers_from_source: bool
    provider_risk_high: bool
    kdf_pool_saturated: bool


def choose_gate(signals: AbuseSignals) -> GateAction:
    # Throttle là giới hạn cứng. Challenge không bao giờ vượt qua nó.
    if signals.hard_quota_exceeded or signals.kdf_pool_saturated:
        return GateAction.THROTTLE

    if (
        signals.recent_failures >= 4
        or signals.many_identifiers_from_source
        or signals.provider_risk_high
    ):
        return GateAction.CHALLENGE

    return GateAction.ALLOW


# Ví dụ sử dụng:
normal = AbuseSignals(False, 0, False, False, False)
suspicious = AbuseSignals(False, 5, False, False, False)
overloaded = AbuseSignals(True, 5, True, True, True)

assert choose_gate(normal) == GateAction.ALLOW
assert choose_gate(suspicious) == GateAction.CHALLENGE
assert choose_gate(overloaded) == GateAction.THROTTLE
```

**Điều cần giữ khi chuyển từ ví dụ sang production:**

- Bộ đếm phải dùng **state chia sẻ** giữa các node hoặc cơ chế có tính nhất quán phù hợp. Nếu mỗi pod dùng bộ đếm in-memory riêng, có thể bị vượt quota khi traffic được phân tán.
- **Không khóa tài khoản chỉ vì các lần thất bại do người khác tạo ra**. Giảm nguy cơ bị lạm dụng để chặn nạn nhân; cân nhắc tín hiệu rủi ro thay vì một ngưỡng cố định theo account.
- Ngưỡng `recent_failures >= 4` chỉ minh họa nhánh code; phải hiệu chỉnh bằng dữ liệu vận hành, threat model, false positive và yêu cầu sẵn sàng.
- `kdf_pool_saturated` được kiểm tra **trước** công việc KDF; cần semaphore/queue thực, không chỉ đọc cờ metric quá hạn.
- Kết quả `ALLOW` **không có nghĩa login thành công**, mà chỉ nghĩa request có thể tiếp tục bước xác minh mật khẩu theo quota.

## 9. Code giả lập tích hợp server-side challenge verification

Ví dụ sau trình bày **hợp đồng giữa ứng dụng, provider verifier và kho replay**. Đây là *pseudocode gần Python*: các đối tượng `rate_limiter`, `challenge_provider`, `replay_store`, `flow_store` và `password_verifier` là các adapter cần tự triển khai theo framework/provider được chọn, **không phải đoạn code production chạy nguyên văn**.

```python
def post_login(req, services):
    flow = services.flow_store.load_verified_flow(req.flow_id)
    if flow is None or flow.is_expired():
        return deny_generic()  # Không tiết lộ tài khoản tồn tại.

    if not valid_identifier_and_password_size(req):
        return deny_generic()

    quota = services.rate_limiter.check_and_charge(
        source=services.trusted_source(req),
        subject_key=services.subject_pseudonym(req.identifier),
        action="login",
    )
    if not quota.allowed or services.kdf_pool.at_capacity():
        services.audit.emit("auth.login.throttled", flow.id)
        return throttled_response()

    gate = services.risk_policy.choose(flow, quota, req)
    if gate == "challenge":
        token = req.challenge_response_token
        if not token:
            return challenge_required(flow.public_ref)

        # secret, endpoint, timeout và TLS do server cấu hình.
        result = services.challenge_provider.verify(
            response_token=token,
            expected_hostname=services.config.login_hostname,
            expected_action="login",
            expected_site_key=services.config.login_site_key,
        )

        if result.state == "unavailable":
            return services.challenge_outage_policy.respond_safely(flow)
        if result.state != "verified":
            services.audit.emit("auth.challenge.rejected", flow.id)
            return challenge_required(flow.public_ref)

        # Kiểm tra ngữ cảnh đã được server phát hành, không tin giá trị
        # flow_id/action/hostname do client tự khai là bằng chứng.
        if not services.flow_store.matches_verified_result(flow, result):
            return challenge_required(flow.public_ref)

        # claim_once phải nguyên tử trên các node và có TTL.
        # Chỉ dùng token fingerprint an toàn, không log token rõ.
        if not services.replay_store.claim_once(
            token_fingerprint=services.token_hmac(token),
            flow_id=flow.id,
            ttl_seconds=services.config.challenge_replay_ttl,
        ):
            return challenge_required(flow.public_ref)

    # Sau challenge, vẫn có quota, KDF concurrency và chống abuse.
    with services.kdf_pool.acquire_or_reject():
        user = services.accounts.find_for_login(req.identifier)
        stored = user.password_hash if user else services.dummy_verifier
        password_ok = services.password_verifier.verify(
            stored, req.password
        )

    if not user or not password_ok or not services.policy.account_allowed(user):
        services.audit.emit("auth.login.failed", flow.id)
        return deny_generic()

    # MFA / step-up vẫn phải được xử lý trước khi cấp phiên.
    return services.auth_flow.continue_after_password(user, flow)
```

### 9.1. Các bất biến bảo mật trong mã giả

1. **Challenge response từ client không phải chứng cứ tự thân**; server phải tự gọi provider hoặc verifier tin cậy.
2. Không chấp nhận `captcha_passed`, `risk_score`, `hostname` hay `action` do client tự gửi như kết luận đã được xác minh.
3. **Nguồn mạng** cần lấy từ reverse proxy/chains tin cậy; header `X-Forwarded-For` do client tự tạo có thể bị giả mạo.
4. **Fingerprint token** chỉ dùng trong replay store có TTL và quyền truy cập chặt; không lưu token hoặc HMAC key trong audit.
5. `claim_once` phải thực hiện **atomic compare-and-set**, không phải `GET` rồi `SET` rời nhau có thể bị race giữa các node.
6. Khi provider thiếu kết quả chắc chắn, state là `unavailable`, **không** `verified`; chính sách phản hồi phải rõ ràng.
7. Nếu flow hoặc token hết hạn, client cần **phát challenge mới**, không tái dùng token cũ vô thời hạn.
8. Password KDF dùng salt/thuật toán/cost **đã lưu**. Không tạo hash mới với salt mới rồi so chuỗi; không dùng SHA-256 trực tiếp làm password hash.
9. Lịch sử thất bại, rate limit và limit KDF **không bị reset** chỉ vì challenge thành công.
10. Đăng nhập thành công chỉ sau khi MFA/policy và việc tạo session **thực sự hoàn tất**, không ghi success khi mới qua CAPTCHA.

### 9.2. Ví dụ pattern atomic replay claim

Trong hệ thống dùng một kho hỗ trợ lệnh ghi có điều kiện theo TTL, ý tưởng là:

```text
key = "challenge-used:" + HMAC(server_key, opaque_response_token)
created = atomic_SET_if_absent(key, flow_id, TTL)

if created:
    # Tiếp tục sau khi provider đã chứng nhận token hợp lệ.
else:
    # Token đã được dùng cho một flow; không cho reuse.
```

Đừng dùng cùng một khóa **pepper mật khẩu** hoặc khóa ký session cho purpose audit/replay; nên tách domain và vòng đời khóa. Token fingerprint của một challenge cũng là metadata nhạy cảm nếu có thể liên kết với người dùng; chỉ lưu trong replay store thời gian cần thiết. TTL ở đây phải được thiết kế tương thích với vòng đời token của provider và deadline của flow, **không được tự kéo dài thời hạn token**.

## 10. Provider outage, fail-open/fail-closed và khả năng sẵn sàng

Một provider CAPTCHA có thể chậm, bị chặn theo mạng/khu vực, hết hạn quota hoặc lỗi DNS/TLS. Nếu ứng dụng **không bao giờ cho đăng nhập khi provider hỏng**, dịch vụ có thể mất khả dụng. Ngược lại, nếu **tự động bỏ challenge khi provider hỏng**, đối phương có thể lợi dụng tình trạng này để tăng thử đoán.

### 10.1. Ba chính sách cần phân biệt

| Chính sách | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| **Fail closed** với luồng rủi ro cao | Không bỏ qua bước kiểm soát bắt buộc | Người dùng hợp lệ có thể không đăng nhập khi provider lỗi |
| **Fallback sang challenge khác** đã duyệt | Giữ khả năng đăng nhập khi một provider lỗi | Phải có độ tin cậy phù hợp, không biến thành “đường yếu” |
| **Cho tiếp tục có điều kiện** theo mức rủi ro thấp | Duy trì sẵn sàng cho lưu lượng ít rủi ro | Phải giữ quota, MFA, giới hạn KDF và ghi nhận quyết định giảm bảo vệ |

**Không có lựa chọn duy nhất phù hợp mọi hệ thống.** Threat model, đối tượng người dùng, nghĩa vụ tuân thủ và mức độ nhạy cảm của tài khoản quyết định. Mọi fallback phải có điều kiện server-side, thời hạn, theo dõi và đường phục hồi; không phải cờ client `skip_captcha=1`.

### 10.2. Tránh biến xác minh provider thành DoS

- Giới hạn chiều dài token/response trước khi gọi verify endpoint.
- Timeout và giới hạn concurrency cho các request outbound; kết nối lỗi nhanh không được retry vô hạn trong login request.
- Sử dụng circuit breaker/backoff và metric để phát hiện outage.
- Tách worker pool/circuit breaker của challenge API khỏi pool xử lý KDF nếu cần.
- Không gửi mật khẩu hoặc password hash trong request verify provider.
- Không cho client chỉ định URL verify hoặc site secret.
- Giám sát **p95/p99** của cả challenge verify và password KDF; tránh đo duy nhất thời gian tương tác phía client.

Nếu lưu lượng bị chặn trước KDF nhưng dồn toàn bộ sang provider verification không kiểm soát, bạn chỉ **chuyển điểm nghẽn sang một dependency khác**, không giải quyết bài toán chịu tải.

## 11. Quyền riêng tư và audit sự kiện challenge

Một hệ thống cần biết *vì sao challenge được yêu cầu, nó có hoạt động không và ảnh hưởng người dùng ra sao*; nhưng không cần ghi mọi fingerprint thiết bị hoặc token.

### 11.1. Event taxonomy gợi ý

| Event | Ý nghĩa | Dữ liệu gợi ý |
| --- | --- | --- |
| `auth.challenge.required` | Policy yêu cầu challenge | `flow_id`, loại challenge, policy version, risk bucket |
| `auth.challenge.verified` | Provider xác minh thành công theo action/host | `flow_id`, verifier category, latency bucket |
| `auth.challenge.rejected` | Token sai, hết hạn, không đúng action hoặc replay | Reason enum, `flow_id`, không có raw token |
| `auth.challenge.unavailable` | Provider timeout/không trả kết quả hợp lệ | Error category, provider ID, circuit state |
| `auth.challenge.accessibility_fallback` | Người dùng chọn đường tiếp cận khác | Phương án được chọn, không cần lưu tình trạng sức khỏe/khuyết tật |
| `auth.login.throttled` | Hard limit được kích hoạt | Rule ID, risk bucket, nguồn đã được giảm thiểu |
| `auth.login.failed` | Đã qua các bước nhưng credential/policy không đạt | Outcome chung; không tiết lộ user tồn tại |

**Không ghi:** mật khẩu nhập, password hash, salt/pepper, CAPTCHA response token, API secret, cookie, access/refresh token, toàn bộ raw response của provider, danh sách fingerprint không cần thiết hoặc chi tiết sức khỏe người dùng.

Đối với IP, device signal và hành vi duyệt web, cần kiểm soát theo **mục đích, chính sách quyền riêng tư, retention và quyền truy cập**. Nếu cần giả danh identifier trước khi tập hợp thống kê, dùng keyed HMAC có khóa được quản lý; băm trực tiếp email bằng SHA-256 **không tự bảo đảm ẩn danh**.

### 11.2. Metrics để biết challenge có hữu ích hay không

Theo dõi kết hợp:

- Tỷ lệ request yêu cầu challenge trên tổng login attempts và theo **risk bucket**.
- Tỷ lệ challenge được hoàn tất, bị từ chối, hết hạn, bị dùng lại, provider không sẵn sàng.
- **Thời gian hoàn thành** challenge p50/p95/p99 và tỷ lệ người dùng bỏ cuộc.
- Số lượng login đã qua challenge nhưng thất bại mật khẩu, cùng số lần hard throttle.
- Tỷ lệ đăng nhập hợp lệ hoàn tất trước/sau khi bật challenge; false positives dựa trên mẫu được kiểm chứng.
- CPU/RAM KDF, số lần KDF bị chặn trước khi chạy, queue depth và tỷ lệ DoS.
- Chênh lệch theo browser, thiết bị, vùng mạng và **trải nghiệm tiếp cận**, với dữ liệu đã giảm thiểu và không dùng để suy đoán nhạy cảm.
- Provider latency, lỗi TLS, rate/quota provider và chi phí vận hành.

**CAPTCHA completion rate cao không tự động là an toàn.** Nó có thể cho thấy người dùng thật dễ hoàn thành, nhưng cũng có thể có bot vượt challenge; cần so với các tín hiệu hậu xác thực và chống abuse khác.

## 12. Những lỗi thiết kế thường gặp

| Sai lầm | Cách xử lý đúng |
| --- | --- |
| “Cứ có CAPTCHA là không cần rate limiting.” | Giữ quota và giới hạn KDF concurrency **trước và sau** challenge. |
| “Client gửi `captcha_passed=true` thì tin.” | Server phải tự verify với provider/primitive tin cậy. |
| “Provider trả HTTP 200 là hợp lệ.” | Kiểm tra **success/valid**, hostname, action, TTL, policy và lỗi theo contract. |
| “Token đã giải có thể dùng vô hạn lần.” | Kiểm soát single-use/replay, binding với flow/action, TTL. |
| “CAPTCHA đúng thì bỏ MFA.” | CAPTCHA không xác thực quyền sở hữu tài khoản. |
| “Sau CAPTCHA, thử password miễn phí.” | Challenge không reset hard quota hoặc bỏ giới hạn tài nguyên. |
| “Tài khoản không có thì không hiện CAPTCHA.” | Nhánh khác có thể lộ **account enumeration**. |
| “Bị thử sai 5 lần thì khóa cứng tài khoản.” | Dễ bị lạm dụng gây khóa nạn nhân; dùng policy theo rủi ro và giới hạn hợp lý. |
| “Dùng IP client từ `X-Forwarded-For` bất kỳ.” | Chỉ tin thông tin từ proxy/chains đã cấu hình. |
| “Chỉ dùng bài chọn hình ảnh là đủ accessibility.” | Cần phương án tương đương và kiểm thử với công cụ trợ năng. |
| “Score provider là bằng chứng người dùng thật.” | Score là **tín hiệu xác suất** có false positives/negatives. |
| “Provider lỗi thì mặc định bỏ CAPTCHA.” | Áp dụng fallback/fail-open/fail-closed **đã được phê duyệt**. |
| “Chụp raw CAPTCHA token vào SIEM để debug.” | Token có thể được lạm dụng; chỉ lưu event/result an toàn. |
| “CAPTCHA giải được là account không bị chiếm.” | Credential stuffing vẫn có thể dùng mật khẩu đúng; cần MFA/passkeys. |
| “Có CAPTCHA thì password KDF có thể chạy nhanh hơn.” | Bảo vệ offline phụ thuộc KDF có cost, salt và DB protection riêng. |
| “Một lần đo tỷ lệ hoàn thành là đủ.” | Cần theo dõi UX, false positives, abuse, provider outage và tác động theo thời gian. |

## 13. Bài tập tình huống có lời giải

### Bài 1 — CAPTCHA thay rate limit?

**Đề:** Một nhóm bỏ mọi giới hạn số request đăng nhập vì đã bật CAPTCHA ở UI. Điều gì có thể xảy ra?

**Lời giải:** Bot có thể vượt/thuê giải CAPTCHA hoặc gửi request tới API không qua UI; không có quota vẫn có nguy cơ brute force, credential stuffing và làm cạn CPU/RAM khi KDF chạy. Cần rate limiting ở server, giới hạn KDF concurrency, challenge theo rủi ro và MFA.

### Bài 2 — Tin kết quả client

**Đề:** Frontend gửi `{"captcha_ok": true}`, backend đọc cờ này để bỏ qua challenge. Vì sao không an toàn?

**Lời giải:** Client là môi trường do đối phương kiểm soát. Họ có thể tự gửi cờ. Backend phải nhận opaque token và **tự xác minh qua provider**, kiểm tra kết quả, action/hostname, TTL và chống replay theo contract.

### Bài 3 — Provider trả HTTP 200

**Đề:** Endpoint verify của provider trả HTTP 200 với JSON ghi `success=false`, nhưng app vẫn cho login tiếp. Sai ở đâu?

**Lời giải:** HTTP 200 chỉ nói request HTTP được xử lý, **không chứng minh CAPTCHA hợp lệ**. Cần đọc kết quả xác thực, metadata phù hợp, trạng thái lỗi và policy nội bộ trước khi đi tới password KDF.

### Bài 4 — Một token dùng để thử nhiều mật khẩu

**Đề:** Một CAPTCHA được giải lúc đầu, sau đó API chấp nhận cùng token cho 100 lần thử khác nhau. Cần cải thiện gì?

**Lời giải:** Thực thi token **TTL/single-use**, gắn với flow/action, dùng atomic replay claim khi cần, giới hạn số lần thử độc lập với challenge và không cho token làm vé miễn quota.

### Bài 5 — Phân biệt tài khoản qua CAPTCHA

**Đề:** Trang login chỉ hiện CAPTCHA sau ba lần sai khi email có tài khoản, nhưng luôn bỏ qua nếu email không tồn tại. Rủi ro nào xuất hiện?

**Lời giải:** Đối phương có thể dùng **sự hiện diện CAPTCHA** để suy đoán tồn tại account. Cần thiết kế risk signal và thông điệp chung cho identifier chưa xác thực, đánh giá timing/status và giới hạn tốc độ tra cứu.

### Bài 6 — Người dùng không giải được hình

**Đề:** Một người dùng dùng trình đọc màn hình không thể hoàn tất CAPTCHA chọn hình ảnh. Nhóm đề xuất “người dùng cứ nhờ người khác giải hộ”. Phản biện?

**Lời giải:** Đây là vấn đề accessibility và có thể gây chia sẻ thông tin đăng nhập không an toàn. Cần phương án tương đương theo yêu cầu accessibility, thử nghiệm với trợ năng và đường hỗ trợ/step-up phù hợp, không bắt người dùng tiết lộ mật khẩu.

### Bài 7 — Outage provider

**Đề:** CAPTCHA provider timeout trong 15 phút; ứng dụng muốn tự bật `skip_challenge` cho mọi request. Nên quyết định thế nào?

**Lời giải:** Không tự động bypass mọi luồng. Áp dụng **degraded policy được phê duyệt**: hard limit và bảo vệ KDF vẫn còn, có thể fallback challenge khác; với rủi ro cao, fail closed hoặc yêu cầu thử lại. Ghi event outage và cảnh báo.

### Bài 8 — KDF DoS khi challenge thành công

**Đề:** Một hệ thống có giới hạn 10 worker Argon2id nhưng cho phép 300 request đã giải CAPTCHA cùng lúc vào verifier. Tại sao vẫn rủi ro?

**Lời giải:** CAPTCHA không giới hạn tài nguyên. Nếu 300 request cùng chạy KDF, RAM/CPU có thể cạn; cần **semaphore/queue có backpressure**, hard quota và xử lý overcapacity trước khi verify.

### Bài 9 — Bot dùng mật khẩu bị lộ

**Đề:** Một bot vượt CAPTCHA và nhập đúng mật khẩu người dùng đã tái sử dụng từ một vụ rò rỉ. CAPTCHA đã “thất bại” như thế nào?

**Lời giải:** CAPTCHA chỉ giảm khả năng tự động hóa, **không xác minh quyền sở hữu mật khẩu hay yếu tố khác**. Cần MFA/passkeys, theo dõi credential stuffing, kiểm tra mật khẩu lộ khi đặt/đổi mật khẩu, bảo vệ session và risk-based step-up.

### Bài 10 — Đánh giá hiệu quả rollout

**Đề:** Sau khi bật CAPTCHA, tỷ lệ hoàn thành challenge đạt 98%. Có đủ kết luận hệ thống chống bot tốt mà không ảnh hưởng người dùng?

**Lời giải:** Chưa đủ. Đo false positives/abandonment, độ trễ, tác động tới người dùng dùng trợ năng, lượng thử sai sau challenge, hard throttle, KDF resource, provider outage và tỷ lệ login hợp lệ; không chỉ nhìn completion rate.

## 14. Checklist triển khai thực tế

- [ ] Đã mô tả threat model: brute force, password spraying, credential stuffing, enumeration và DoS.
- [ ] Có **rate limiter server-side** phân tán và giới hạn KDF concurrency; CAPTCHA không thể override hard limits.
- [ ] Challenge theo policy/risk, không bắt tất cả người dùng giải vô lý hoặc tạo lockout bị lạm dụng.
- [ ] Có phương án **accessibility** và cách xử lý khi script/provider không khả dụng.
- [ ] Backend **xác minh token với provider**, không tin cờ client `captcha_ok`.
- [ ] Kiểm tra success, action, hostname/origin/site key, hạn dùng và score theo **contract provider**.
- [ ] Có biện pháp chống **replay** và binding với flow/action; atomic claim/TTL nếu cần.
- [ ] Secret verify ở server/secret manager, không nhúng vào JS, mobile app hoặc log.
- [ ] Gọi provider qua HTTPS/TLS có xác minh, URL đã allowlist, timeout và giới hạn concurrency.
- [ ] Không ghi token challenge, mật khẩu, password hash, OTP, cookie, API secret hoặc provider raw payload vào audit/traces.
- [ ] Không làm lộ sự tồn tại tài khoản qua việc có/không challenge, lỗi hoặc timing rõ rệt.
- [ ] Sau challenge vẫn verify mật khẩu bằng **KDF với salt/cost đã lưu**, thực thi MFA và chính sách session.
- [ ] Provider outage có chính sách fallback/fail-open/fail-closed được phê duyệt, được ghi audit và đo metrics.
- [ ] Theo dõi p95/p99 thời gian challenge, tỷ lệ hoàn tất/bị từ chối, false positive và tác động tới trải nghiệm.
- [ ] Kiểm thử phân tán nhiều node, dùng lại token, expired token, action khác, provider error, quota cạn và KDF overload.
- [ ] Rà soát quyền riêng tư, điều khoản xử lý dữ liệu bên thứ ba và khả năng truy cập của người dùng.

**Tiêu chí hoàn thành:** Bạn thiết kế được luồng **CAPTCHA/challenge theo rủi ro** để giảm tự động hóa không mong muốn mà **không bỏ rate limiting**, xác minh token ở phía server, chống dùng lại và lộ thông tin tài khoản, xử lý provider lỗi, hỗ trợ accessibility và kiểm soát tài nguyên của password KDF; đồng thời nhận biết CAPTCHA **không chứng minh danh tính, không thay MFA và không chống được dò đoán hash ngoại tuyến**.

### Tài liệu tham khảo

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ login, chống thử đoán, kiểm soát tài khoản và nhiều yếu tố.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): phòng chống credential stuffing và đánh đổi của CAPTCHA/challenge.
- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/): mô hình đe dọa từ hoạt động tự động.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDF, salt, cost và phòng vệ khi password hash bị lộ.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): nguyên tắc hỗ trợ khả năng tiếp cận cho cơ chế đăng nhập và thử thách tương tác.
- [Cloudflare Turnstile — server-side validation](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/): ví dụ hướng dẫn một provider về kiểm chứng token tại server, TTL và tính dùng một lần; tham số cụ thể phụ thuộc provider.
- [Google reCAPTCHA — Verify the user's response](https://developers.google.com/recaptcha/docs/verify): minh họa cơ chế xác minh response token ở server và lý do không tin kết quả client.
