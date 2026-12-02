# Quy tắc khóa tài khoản: chống thử mật khẩu mà không khóa nhầm người dùng

Trong một hệ thống đăng nhập, đối thủ có thể gửi nhiều mật khẩu ứng viên đến cùng một tài khoản nhằm chiếm quyền truy cập. **Quy tắc khóa tài khoản** (*account lockout policy*) giới hạn khả năng tiếp tục thử sau một chuỗi thất bại. Ví dụ, dịch vụ có thể tạm hoãn xác minh mật khẩu cho một tài khoản trong một khoảng thời gian sau nhiều lần nhập sai.

Nhưng khóa tài khoản quá dễ cũng tạo ra **một cơ chế từ chối dịch vụ (denial of service)**: kẻ tấn công chỉ cần biết email của nạn nhân, cố tình nhập sai liên tục rồi khiến chính chủ tài khoản không thể đăng nhập. Nếu phản hồi khóa và phản hồi tài khoản không tồn tại khác nhau, chính sách còn có thể vô tình giúp **dò danh sách tài khoản** (*account enumeration*).

Trong module password hashing, bảo vệ tốt cần kết hợp **mật khẩu khó đoán**, salt ngẫu nhiên riêng, thuật toán chuyên dụng như **Argon2id**, scrypt, bcrypt hoặc PBKDF2 với chi phí được hiệu chỉnh, cùng **giới hạn lượt thử trực tuyến**, MFA và bảo vệ phiên. Khóa tài khoản chỉ xử lý **đường đăng nhập trực tuyến**; nó **không** thể ngăn kẻ tấn công đã lấy bản dump hash thử đoán ngoại tuyến trên thiết bị riêng.

Bài này hướng dẫn thiết kế quy tắc khóa tài khoản có thời hạn, chọn đơn vị và loại thất bại được đếm, chống lạm dụng, xử lý nhiều replica, tích hợp với xác minh mật khẩu, hỗ trợ mở khóa an toàn và đo ảnh hưởng tới người dùng hợp lệ.

## 1. Khóa tài khoản khác rate limiting và khóa quản trị thế nào?

Những cơ chế dưới đây có thể cùng xuất hiện nhưng không được dùng lẫn tên:

| Cơ chế | Đối tượng chính | Ví dụ hành động | Mục đích |
| --- | --- | --- | --- |
| **Rate limiting** | IP, nguồn, định danh, thiết bị, tuyến API hoặc toàn hệ thống | Trả 429 hoặc trì hoãn request vượt ngân sách | Giới hạn tốc độ và chi phí xử lý |
| **Account lockout tạm thời** | Trạng thái thử xác thực của một tài khoản | Không nhận thêm một số lượt thử mật khẩu trong thời gian ngắn | Làm chậm việc đoán mật khẩu theo tài khoản |
| **Progressive backoff** | Luồng xác thực có dấu hiệu bất thường | Tăng thời gian chờ theo số lần thất bại | Tăng chi phí cho thử đoán lặp lại mà không nhất thiết khóa lâu |
| **Step-up authentication** | Một yêu cầu hoặc phiên có rủi ro | Yêu cầu thêm một yếu tố đã đăng ký | Tăng độ tin cậy trước khi cấp quyền |
| **Vô hiệu hóa tài khoản do quản trị/rủi ro** | Quyền truy cập tài khoản | Tạm đình chỉ theo quy trình điều tra | Xử lý sự cố hoặc chính sách tài khoản; không chỉ là đếm sai mật khẩu |
| **Thu hồi phiên đăng nhập** | Session, refresh token, thiết bị | Làm mất hiệu lực token phiên | Chặn việc tiếp tục truy cập bằng phiên cũ |

**Khóa tài khoản không phải là “khóa password hash”.** Password verifier vẫn được lưu với salt và tham số ban đầu, nhưng hệ thống từ chối hoặc tạm hoãn cơ hội dùng verifier đó. Khi hết cooldown hoặc hoàn tất quy trình mở khóa, ứng dụng vẫn phải xác minh mật khẩu đúng cách.

Một chính sách tốt thường kết hợp **rate limit theo nguồn và theo định danh**, hàng đợi KDF có giới hạn, phát hiện abuse và **cooldown ngắn** thay vì chỉ một khóa cứng kéo dài sau vài lỗi.

## 2. Mô hình đe dọa và đánh đổi

Một số tình huống thực tế:

| Tình huống | Lợi ích của lockout | Nguy cơ nếu thiết kế kém |
| --- | --- | --- |
| Đối thủ thử nhiều mật khẩu trên một account | Chặn chuỗi thử liên tiếp | Đối thủ cố tình khóa account của nạn nhân |
| Credential stuffing trên nhiều account | Giới hạn theo account phần nào giúp giảm thử liên tiếp | Mỗi account chỉ bị thử một lần, nên chỉ lockout theo account có thể không đủ |
| Password spraying | Có thể chặn tài khoản bị thử lặp | Mỗi account nhận ít lần thử, khó phát hiện bằng một bộ đếm đơn |
| Người dùng quên mật khẩu | Cooldown giúp giới hạn thử đoán | Người dùng hợp lệ bị chặn và có thể phải tìm hỗ trợ |
| Người dùng dùng VPN hoặc mạng chung | Kết hợp tín hiệu giảm tải tổng | Giới hạn chỉ theo IP gây chặn nhầm nhiều người |
| Bot gửi nhiều tên tài khoản không tồn tại | Chống tải cho lookup và dummy verifier | Tạo trạng thái vô hạn cho mọi tên ngẫu nhiên có thể gây cạn bộ nhớ |
| CSDL hoặc secret manager gặp sự cố | Không phải bằng chứng nhập sai | Nếu ghi như sai mật khẩu, có thể khóa nhầm hàng loạt người |

**Mục tiêu không phải “cứ sai vài lần là khóa thật lâu”.** Mục tiêu là giới hạn cơ hội thử đoán của đối thủ trong khi vẫn giữ **khả năng truy cập hợp lý cho người dùng đúng**, giảm rủi ro khóa do người ngoài gây ra và bảo vệ tài nguyên của dịch vụ xác thực.

### Lockout không bảo vệ trước offline cracking

Khi kẻ tấn công có bảng hash Argon2id/bcrypt/scrypt/PBKDF2 và salt, họ không cần gọi API đăng nhập để thử mật khẩu; các bộ đếm khóa tài khoản không nhìn thấy hoạt động đó. Khả năng chống đoán ngoại tuyến vẫn phụ thuộc vào độ khó đoán của mật khẩu, **thuật toán password hashing có chi phí phù hợp**, salt riêng và bảo vệ cơ sở dữ liệu/backup.

Ngược lại, chỉ dùng hash chậm mà không giới hạn đăng nhập có thể khiến server bị **brute force trực tuyến và DoS do tiêu thụ CPU/RAM**. Hai lớp phòng vệ phải được thiết kế cùng nhau.

## 3. Quy tắc khóa tài khoản cần có những tham số gì?

Một chính sách tối thiểu thường định nghĩa:

| Tham số | Ý nghĩa | Câu hỏi cần chốt |
| --- | --- | --- |
| **Failure threshold** | Số lần thất bại cần đạt trước khi cooldown | Đếm bao nhiêu thất bại, ở mức độ nào? |
| **Observation window** | Khoảng thời gian các lần sai được cộng dồn | Đếm trong cửa sổ trượt hay liên tiếp? |
| **Cooldown duration** | Thời gian không cho thử tiếp | Bao lâu để giảm tấn công mà không làm người dùng mắc kẹt? |
| **Counting rule** | Sự kiện nào tính là thất bại | Sai mật khẩu, MFA sai, lỗi nhập liệu và lỗi hệ thống có tách không? |
| **Scope/key** | Bucket gắn với account, nguồn, thiết bị hay kết hợp | Làm sao giảm shared-IP FP và attacker-induced lockout? |
| **Reset/decay** | Khi nào xóa hoặc làm giảm bộ đếm | Thành công ở bước password có xóa lỗi password? |
| **Unlock path** | Cách chủ tài khoản phục hồi hợp lệ | Hết cooldown, MFA, recovery hay bộ phận hỗ trợ? |
| **Concurrency semantics** | Nhiều request đến cùng lúc được đếm và kiểm tra ra sao | Có cho vượt ngưỡng do race condition không? |
| **Response policy** | HTTP, nội dung lỗi và Retry-After | Có làm lộ tài khoản tồn tại hoặc trạng thái khóa không? |
| **Observability** | Log, metric và cảnh báo | Có phân biệt chặn nhầm, abuse và sự cố hạ tầng không? |

Ví dụ **thuần minh họa**: “Nếu có 5 lần sai mật khẩu trong 15 phút đối với cùng account, tạm dừng thêm các lần thử trong 5 phút”. Các số **5/15/5 không phải khuyến nghị bảo mật phổ quát**. Ngưỡng thực tế phải dựa trên mô hình đe dọa, yêu cầu áp dụng, lượng người dùng, chi phí password KDF, khả năng hỗ trợ và kết quả thử nghiệm.

### Thế nào là một lần thất bại được đếm?

Nếu đếm mọi HTTP request có lỗi là “đăng nhập sai”, hệ thống dễ tự khóa người dùng:

- **Nên đếm theo chính sách:** một lần xác minh mật khẩu thực sự không khớp khi request đã đi qua kiểm tra đầu vào và được phép thử.
- **Không coi là sai mật khẩu:** CSDL timeout, secret manager không cấp được pepper, hash bị hỏng, thư viện KDF lỗi hoặc dịch vụ xác minh quá tải.
- **Không trộn:** mã MFA sai vào bộ đếm sai mật khẩu nếu MFA có giới hạn lượt thử riêng.
- **Không nhân đôi:** request bị retry do lỗi mạng, sự kiện lặp của worker hoặc callback ghi lại không được làm tăng bộ đếm nhiều lần ngoài quy tắc đã định.
- **Không đếm mãi:** những lần thất bại quá cũ phải hết hiệu lực hoặc suy giảm theo policy.

Một yêu cầu bị từ chối **trước khi chạy KDF** vì đã trong cooldown không phải một lần thử mật khẩu mới đã được xác minh không khớp. Có thể ghi sự kiện “attempt during lockout” để chống abuse, nhưng không tự kéo dài cooldown vô tận mỗi khi có người gửi thêm request.

## 4. Đếm theo account, IP hay thiết bị?

Không có một khóa bucket duy nhất phù hợp mọi loại tấn công:

| Khóa giới hạn | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Account ID nội bộ** | Đếm được các lần thử hướng vào một tài khoản | Đối thủ biết định danh có thể cố ý khóa account |
| **Định danh đã chuẩn hóa** | Áp dụng được trước khi tra CSDL | Phải tránh tạo trạng thái vô hạn hoặc dò tài khoản tồn tại |
| **IP / dải nguồn** | Dễ chặn nguồn phát lưu lượng lớn | NAT/CGNAT, VPN, proxy dùng chung gây false positive |
| **Device/session signal** | Phân biệt phần nào các phiên của cùng nguồn | Có thể bị giả mạo/thay đổi; thiết bị có thể dùng chung |
| **Account × nguồn** | Hạn chế một nguồn liên tục thử trên một account | Đối thủ phân tán IP có thể tránh giới hạn |
| **Global/service quota** | Bảo vệ tổng RAM/CPU và worker | Có thể làm giảm khả năng phục vụ khi tải đột biến hợp lệ |

**Chính sách đề xuất về mặt kiến trúc:** không dùng **một ngưỡng khóa cứng theo account** làm lớp chống tấn công duy nhất. Kết hợp các tín hiệu rate limiting độc lập, phân tích hành vi và giới hạn công suất KDF. Một tín hiệu “nguồn lạ” không nên đủ để đình chỉ lâu dài account của người khác.

Trước khi có account ID, việc tạo bucket theo chuỗi email do client gửi có thể bị lạm dụng để tạo hàng triệu khóa trạng thái. Hệ thống nên có quota tổng, TTL và giới hạn bộ nhớ. Khi cần pseudonym hóa định danh, cân nhắc HMAC có khóa được bảo vệ và chuẩn hóa đầu vào nhất quán; không lưu email hoặc mật khẩu dưới dạng dễ truy cập chỉ để tiện đếm.

### Một IP không tương đương một người dùng

Trong mạng doanh nghiệp hoặc CGNAT, nhiều người đăng nhập hợp lệ có thể cùng IP. Nếu 5 người khác nhau cùng nhập sai một lần rồi IP bị khóa, đây thường là **false positive theo nguồn**. Phải đo theo nhóm người dùng và thiết kế tránh làm một người gây lỗi ảnh hưởng hàng trăm người khác.

Đừng tin địa chỉ IP do client tự gửi trong `X-Forwarded-For`. Chỉ sử dụng metadata forwarded từ các proxy tin cậy đã cấu hình, nếu không đối thủ có thể tự thay đổi khóa bucket của họ.

## 5. Mô hình trạng thái: bình thường, cooldown và phục hồi

Một mô hình đơn giản:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: Sai mật khẩu nhưng dưới ngưỡng
    ACTIVE --> COOLDOWN: Đạt ngưỡng thất bại trong cửa sổ
    COOLDOWN --> ACTIVE: Hết hạn cooldown
    ACTIVE --> ACTIVE: Password đúng, xóa lỗi password
    COOLDOWN --> RECOVERY: Quy trình khôi phục được ủy quyền
    RECOVERY --> ACTIVE: Xác minh khôi phục thành công
    RECOVERY --> COOLDOWN: Không đủ bằng chứng
```

Đây là **trạng thái chấp nhận thử mật khẩu**, không phải toàn bộ trạng thái account. Một account có thể đồng thời có MFA bắt buộc, bị tạm đình chỉ do phát hiện gian lận hoặc có phiên đã bị thu hồi. Hết cooldown **không tự xóa** những rào cản khác.

### Quy tắc chuyển trạng thái đáng chú ý

1. Khi ở `ACTIVE`, một lần sai mật khẩu được ghi nhận trong cửa sổ đếm.
2. Khi đạt ngưỡng, chuyển sang `COOLDOWN` đến một thời điểm cụ thể.
3. Trong cooldown, không cho thử thêm qua cùng đường xác thực và **không tự gia hạn vô tận** chỉ vì nhận request mới.
4. Khi cooldown kết thúc, cho phép thử lại theo ngân sách mới hoặc chính sách suy giảm đã thiết kế.
5. Khi mật khẩu **được xác minh đúng**, có thể xóa bộ đếm thất bại **của bước password**; tài khoản vẫn phải hoàn thành MFA và các yêu cầu quyền truy cập khác.
6. Với sự cố hệ thống, không tăng bộ đếm sai mật khẩu.
7. Quy trình recovery không được cho phép người ngoài tự “mở khóa hộ” chỉ bằng cách gửi email hay nhấp vào một liên kết thiếu bảo vệ.

**Mọi chuyển trạng thái phải được thiết kế để không có hai request cùng lúc cùng phá vỡ ngưỡng.** Điều này đòi hỏi thao tác nguyên tử ở tầng trạng thái chung, không chỉ một biến trong từng replica.

## 6. Cửa sổ đếm: liên tiếp, cố định, trượt và suy giảm

Một bộ đếm “sai 5 lần thì khóa” cần nói rõ **5 lần nào**.

| Phương án | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Consecutive failures** | Đếm số lần sai liên tiếp, thường xóa khi mật khẩu đúng | Dễ triển khai nhưng không phản ánh thời gian; những lỗi quá cũ có thể tích lũy |
| **Fixed window** | Đếm trong các khoảng thời gian cố định | Đơn giản, nhưng burst qua ranh giới hai cửa sổ có thể vượt ngưỡng |
| **Sliding window** | Đếm các lần sai trong khoảng thời gian lùi từ hiện tại | Khớp chính sách “N lần trong T phút”, chi phí lưu trạng thái cao hơn |
| **Leaky/token bucket** | Ngân sách được bổ sung dần | Phù hợp cho tốc độ thử, không đồng nhất với khóa tài khoản kiểu trạng thái |
| **Progressive cooldown** | Thời gian chờ tăng theo số chu kỳ lạm dụng | Làm chậm tấn công kéo dài nhưng có thể khuếch đại DoS nếu tăng vô hạn |

Ví dụ, một cửa sổ trượt 15 phút cần loại bỏ các thất bại quá 15 phút so với thời điểm đánh giá. Một lần sai từ ngày hôm qua không nên tự động khiến người dùng bị khóa hôm nay nếu chính sách chỉ xem 15 phút gần nhất.

Nếu dùng **progressive backoff**, cần có giới hạn tối đa, thời điểm giảm mức độ sau giai đoạn yên ổn và quy tắc phục hồi rõ ràng. Đừng để đối thủ kéo dài khóa mãi bằng những lần thử sai lẻ tẻ đối với một account họ biết.

### Thành công ở bước password có xóa bộ đếm MFA không?

**Không nên.** Mỗi yếu tố có threat model và ngân sách riêng: password failures, mã OTP sai và số lần dùng recovery code cần được kiểm soát độc lập. Password đúng có thể xóa bộ đếm password nhưng **không cấp phiên hoàn chỉnh nếu MFA chưa hoàn tất** và không tự động xóa các giới hạn MFA đang kích hoạt.

## 7. Chọn khóa mềm hay khóa cứng?

Các lựa chọn từ ít đến nhiều can thiệp:

- **Cảnh báo và quan sát:** khi có vài lần sai, ghi chỉ số/alert an toàn, không thay đổi quyền thử.
- **Delay hoặc backoff ngắn:** giảm tốc độ đoán có kiểm soát; cần tránh giữ thread hoặc worker đồng bộ bằng `sleep()` vô thời hạn.
- **Thử thách bổ sung:** có thể áp dụng khi đủ cơ sở rủi ro, với cơ chế hạn chế abuse và tương thích khả năng tiếp cận.
- **Cooldown tạm thời:** trong một khoảng xác định không chạy tiếp password verify.
- **Khóa hành chính hoặc yêu cầu recovery:** dành cho tình huống có bằng chứng nghiêm trọng, không nên kích hoạt đơn giản chỉ bằng một vài mật khẩu sai từ nguồn bất kỳ.

Một **khóa cứng vô thời hạn** chỉ vì nhiều lần nhập sai thường gây hại cho người dùng hợp lệ và tạo điểm DoS hấp dẫn cho kẻ tấn công. Các dịch vụ nhạy cảm có thể cần bảo vệ bổ sung, nhưng phải đi cùng quy trình phục hồi danh tính và hỗ trợ được kiểm soát.

**Khóa mềm vẫn phải chống abuse.** Nếu cooldown chỉ trả lại sau vài giây, bot có thể tiếp tục thử theo nhịp; đánh giá cần dựa vào tổng ngân sách thử trong ngày, rate limit nhiều tầng và khả năng phát hiện hành vi phân tán.

## 8. Account enumeration: trạng thái khóa không nên lộ ra ngoài

Giả sử cùng một mật khẩu sai:

```text
Email A không tồn tại  ->  "Không tìm thấy tài khoản"
Email B tồn tại        ->  "Mật khẩu sai"
Email C đang khóa      ->  "Tài khoản đang bị khóa 12 phút"
```

Đối thủ có thể kiểm tra danh sách email để biết tài khoản nào tồn tại và tài khoản nào đang bị nhắm đến. **Câu chữ, HTTP status, cấu trúc JSON, header, cookie, CAPTCHA và thời gian** đều là tín hiệu có thể bị quan sát.

Một chiến lược công khai an toàn hơn là **giữ phản hồi thông tin đăng nhập không được chấp nhận ở dạng chung**, chẳng hạn:

> Không thể đăng nhập. Vui lòng kiểm tra thông tin đăng nhập hoặc thử lại sau.

Đối với request bị rate limit theo **nguồn/toàn hệ thống** mà nguyên tắc áp dụng được cho cả định danh có và không có account, `429 Too Many Requests` cùng `Retry-After` có thể phù hợp. Nhưng nếu **chỉ account có thật bị khóa** và trả 429 còn account không tồn tại trả 401, trạng thái HTTP vẫn có thể tiết lộ sự tồn tại.

**Không có một lựa chọn HTTP status duy nhất đúng cho mọi kiến trúc.** Cần thiết kế response matrix theo threat model, bảo đảm các trường hợp cần che giấu được đối xử tương đương và kiểm thử cả những side channel khác.

### Khác biệt thời gian do bỏ KDF khi bị khóa

Một account đang cooldown thường được từ chối **trước khi chạy KDF** để tiết kiệm tài nguyên. Account chưa khóa có thể phải chạy Argon2id và mất nhiều thời gian hơn. Sự khác biệt tạo ra tín hiệu timing về trạng thái.

Có thể giảm thông tin rò rỉ bằng đường xử lý tương đồng, dummy verifier ở một số tình huống và chính sách response được thiết kế, nhưng **không thể đồng thời tuyên bố “mọi request chạy KDF giống nhau” và “cooldown bảo vệ tài nguyên bằng cách không chạy KDF”**. Phải đánh giá đánh đổi, dùng rate limit nhiều lớp và kiểm thử thống kê, thay vì che chênh lệch bằng `sleep()` cố định.

## 9. Password hashing và chống DoS khi áp dụng khóa

Password hashing được thiết kế **chậm có chủ đích**. Khi dùng Argon2id với tham số ví dụ `memory_cost=65536` KiB, một phép KDF sử dụng khoảng **64 MiB** theo chi phí bộ nhớ được cấu hình. Nếu nhiều request chạy đồng thời, nhu cầu bộ nhớ có thể tăng nhanh.

Ví dụ minh họa:

\[
12 \times 64\ \mathrm{MiB} = 768\ \mathrm{MiB}
\]

Đây chưa phải **RSS tối đa** của ứng dụng; còn bộ nhớ runtime, các luồng, request buffer, library và CSDL. Nếu chỉ giới hạn số lần sai theo account, đối thủ có thể thử nhiều account khác nhau để chạy rất nhiều phép KDF đồng thời mà không chạm ngưỡng của một account nào.

Nên kết hợp:

1. **Admission control trước KDF:** kiểm tra kích thước/định dạng request, rate limit theo nguồn và quota tổng.
2. **Account cooldown có thời hạn:** giảm khả năng đoán lặp vào cùng account.
3. **Giới hạn KDF concurrency:** semaphore/bounded worker pool hoặc cơ chế tương đương trong toàn deployment.
4. **Hàng đợi hữu hạn, timeout và phân loại quá tải:** không giữ vô hạn request chờ slot.
5. **Theo dõi p95/p99, peak RSS, CPU throttling, 429/503:** biết khi nào tăng tải hoặc sai chính sách.
6. **Hash chuyên dụng với salt riêng:** dù khóa tài khoản có hiệu quả đến đâu, không bỏ Argon2id/scrypt/bcrypt/PBKDF2 để dùng SHA-256 nhanh trực tiếp.

**Rate limiting và lockout giúp chống thử trực tuyến; password hashing giúp chống thử ngoại tuyến.** Nếu một lớp thất bại, lớp còn lại vẫn cần được giữ vững.

## 10. Nhiều replica: đếm đúng và thay đổi trạng thái nguyên tử

Một bộ đếm đặt trong RAM của từng pod có thể gây lỗi: request đầu tiên tới pod A, request sau tới pod B, mỗi pod tưởng tài khoản chưa sai lần nào. Ngược lại, khi nhiều request sai chạy đồng thời, chúng có thể cùng đọc count=4 rồi đều ghi count=5 mà không ghi nhận đủ số lần thử.

Hệ thống nhiều máy chủ cần một **nguồn trạng thái chung** hoặc cơ chế phân phối bảo đảm nhất quán theo yêu cầu. Có thể dùng CSDL giao dịch, Redis với thao tác nguyên tử/script phù hợp hoặc một dịch vụ limiter chuyên trách. Phải thiết kế rõ:

- **Phạm vi khóa:** theo account ID hay bucket khác đã xác định.
- **Tính nguyên tử:** kiểm tra còn quyền thử, ghi thất bại, chuyển cooldown không tạo race ngoài ý muốn.
- **Đồng hồ và TTL:** dùng nguồn thời gian đáng tin/nhất quán; không giả định monotonic clock của hai tiến trình giống nhau.
- **Request song song:** có thể có nhiều phép verify đang chạy trước khi ngưỡng được chạm; cần ngân sách *in-flight attempts* hoặc reservation theo account.
- **Cơ chế phục hồi khi process chết:** một reservation không được giữ tài khoản bận mãi; cần lease expiry, fencing/version và thao tác dọn đúng thiết kế.
- **Hỏng kho trạng thái:** quyết định fail-open/fail-closed có đánh giá rủi ro rõ, không bỏ qua mọi giới hạn một cách im lặng.

### Hai pha thay vì giữ transaction trong khi chạy Argon2id

Một kiến trúc có thể tách:

**Pha A — Reserve:** thao tác nguyên tử, kiểm tra cooldown và ngân sách số phép thử đang xử lý. Nếu được phép, tạo **attempt ID/lease** có thời hạn để đánh dấu slot.

**Pha B — Verify:** chạy KDF **ngoài transaction giữ khóa CSDL dài**; phân biệt mismatch với lỗi kỹ thuật.

**Pha C — Settle:** thao tác nguyên tử với attempt ID để giải phóng slot và ghi đúng một kết quả. Nếu password không khớp, cập nhật cửa sổ thất bại và lockout; nếu khớp, xóa lỗi password theo policy; nếu KDF lỗi, không tăng count sai mật khẩu.

```mermaid
flowchart TD
    A[Request đăng nhập] --> B[Giới hạn IP/nguồn và kiểm tra đầu vào]
    B --> C[Tra account và chọn policy]
    C --> D{Reserve slot và kiểm tra cooldown nguyên tử}
    D -->|Bị hạn chế| E[Phản hồi chung theo chính sách]
    D -->|Được phép| F[Password verify bằng KDF ngoài transaction]
    F --> G{Kết quả}
    G -->|Mật khẩu sai| H[Atomic settle: tăng lỗi, có thể vào cooldown]
    G -->|Mật khẩu đúng| I[Atomic settle: xóa lỗi password]
    G -->|KDF/DB/KMS lỗi| J[Atomic settle: không tăng lỗi, báo unavailable]
    H --> E
    I --> K[Tiếp tục MFA và quyền phiên]
    J --> L[503 hoặc lỗi dịch vụ chung]
```

**Chống replay sự kiện:** mỗi attempt ID chỉ được settle một lần. Nếu worker retry và ghi hai lần cùng một thất bại, nó không được vô tình cộng hai failure. Với hệ thống phân tán, cần bảo vệ cả đường ghi DB và đường gửi event bất đồng bộ.

**Không giữ transaction `SELECT ... FOR UPDATE` mở suốt thời gian chạy Argon2id**, vì thao tác KDF có thể mất nhiều thời gian và tăng lock contention. Reservation/lease giúp xử lý yêu cầu đồng thời mà không giữ khóa bản ghi quá lâu, nhưng phải có test cạnh tranh và chiến lược phục hồi khi process crash.

## 11. Python: mô hình cooldown có cửa sổ trượt

Ví dụ dưới đây dùng **Python thư viện chuẩn**, mô phỏng quy tắc: 5 lần sai trong 15 phút dẫn đến cooldown 5 phút. Các giá trị là **dữ liệu minh họa**, không phải ngưỡng an toàn khuyến nghị. Mã chỉ dùng để học và thử nghiệm **trong một tiến trình**, chưa có lưu trạng thái phân tán.

Để giảm race trong demo, mỗi account chỉ có **một attempt đang xử lý**. Khóa `threading.Lock` chỉ bảo vệ thao tác cập nhật trạng thái ngắn; nó **không được giữ trong lúc gọi Argon2id**.

```python
from collections import deque
from dataclasses import dataclass, field
from threading import Lock

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
COOLDOWN_SECONDS = 5 * 60


@dataclass
class LockState:
    failed_at: deque[float] = field(default_factory=deque)
    locked_until: float = 0.0
    in_flight: bool = False


class TemporaryLockout:
    def __init__(self):
        self._mutex = Lock()
        self._states: dict[str, LockState] = {}

    @staticmethod
    def _prune(state: LockState, now: float) -> None:
        while (
            state.failed_at
            and now - state.failed_at[0] >= WINDOW_SECONDS
        ):
            state.failed_at.popleft()

    def begin(self, account_id: str, now: float) -> bool:
        # Gọi cho account ID đã được tra cứu; không lấy email chưa xác
        # thực làm key trực tiếp rồi tạo trạng thái không giới hạn.
        with self._mutex:
            state = self._states.setdefault(account_id, LockState())
            self._prune(state, now)
            if state.in_flight or now < state.locked_until:
                return False
            state.in_flight = True
            return True

    def finish(
        self,
        account_id: str,
        password_matches: bool | None,
        now: float,
    ) -> None:
        # None = lỗi backend/hủy attempt; không tính là sai password.
        with self._mutex:
            state = self._states[account_id]
            if not state.in_flight:
                raise ValueError("Attempt was not reserved")
            state.in_flight = False

            if password_matches is None:
                return
            if password_matches:
                state.failed_at.clear()
                state.locked_until = 0.0
                return

            self._prune(state, now)
            state.failed_at.append(now)
            if len(state.failed_at) >= MAX_FAILURES:
                state.locked_until = now + COOLDOWN_SECONDS
                state.failed_at.clear()


# Test logic với đồng hồ mô phỏng; không cần đợi thời gian thật.
policy = TemporaryLockout()
for second in (0.0, 1.0, 2.0, 3.0, 4.0):
    assert policy.begin("test-account-1", second)
    policy.finish("test-account-1", False, second)

assert not policy.begin("test-account-1", 5.0)
assert policy.begin("test-account-1", 305.0)
policy.finish("test-account-1", True, 305.0)
assert policy.begin("test-account-1", 306.0)
policy.finish("test-account-1", None, 306.0)

# Lỗi hệ thống không làm phát sinh failed password attempt.
assert policy.begin("test-account-2", 0.0)
policy.finish("test-account-2", None, 0.0)
assert policy.begin("test-account-2", 1.0)
policy.finish("test-account-2", True, 1.0)
```

### Cần hiểu giới hạn của ví dụ

- Tham số `now` dùng chung một trục thời gian **cho cùng tiến trình thử nghiệm**. Trong chương trình thật, có thể dùng `time.monotonic()` cho trạng thái cục bộ. Khi triển khai phân tán hoặc lưu bền, phải dùng cách quản lý thời gian/TTL nhất quán phù hợp với kho trạng thái; không chép trực tiếp monotonic timestamp từ máy này sang máy khác.
- Bộ nhớ `_states` **không có TTL hay cleanup**, vì vậy chỉ thích hợp cho demo với số account hữu hạn. Production cần giới hạn dung lượng, eviction theo chính sách và theo dõi.
- Nếu worker chết sau `begin()`, `in_flight` sẽ không được giải phóng; trong production cần **lease expiry** và quy tắc xử lý request trễ có fencing token.
- Chỉ cho một attempt/account tại một thời điểm có thể khiến người dùng thật phải chờ khi có đối thủ cố tình chiếm slot. Cần kết hợp admission/rate limit và quyết định ưu tiên theo threat model.
- `finish()` chỉ ghi nhận kết quả **password verification**. MFA, cấp session, disabled account và recovery là các state khác.
- Demo không có giao thức chống account enumeration, API/DB/KMS, xác thực HTTP, account recovery hoặc password hash thực; đó là trách nhiệm của tầng tích hợp.

## 12. Python: tích hợp với xác minh Argon2id

Ví dụ kế tiếp **sử dụng `TemporaryLockout` ở mục 11**. Nó minh họa phân biệt **mật khẩu không khớp** với **lỗi xác minh không thực hiện được** và giữ phản hồi công khai chung khi chưa chấp nhận đăng nhập.

```python
import secrets
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class Account:
    account_id: str
    stored_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ví dụ 64 MiB; cần benchmark thực tế
    time_cost=3,
    parallelism=1,
)

DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
MAX_PASSWORD_BYTES = 1024


def verify_password_step(
    account: Account | None,
    candidate: str,
    lockout: TemporaryLockout,
    now: float,
) -> str:
    # Tầng API phải thực thi rate limit theo nguồn và giới hạn
    # tổng KDF concurrency trước khi gọi hàm này.
    if not isinstance(candidate, str):
        return "INVALID_REQUEST"
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return "INVALID_REQUEST"

    if account is None:
        # Dùng verifier giả hợp lệ để tránh nhánh vắng account
        # trả ngay; không bao giờ cấp quyền từ dummy.
        try:
            hasher.verify(DUMMY_HASH, candidate)
        except VerifyMismatchError:
            pass
        except (InvalidHashError, VerificationError):
            return "AUTH_UNAVAILABLE"
        return "AUTH_FAILED"

    if not lockout.begin(account.account_id, now):
        # Phản hồi công khai không xác nhận account tồn tại/đang khóa.
        return "AUTH_FAILED"

    matched: bool | None = None
    try:
        try:
            matched = hasher.verify(account.stored_hash, candidate)
        except VerifyMismatchError:
            matched = False
        except (InvalidHashError, VerificationError):
            return "AUTH_UNAVAILABLE"

        # Password khớp chỉ được đi tiếp; chưa cấp session nếu
        # policy còn yêu cầu MFA hoặc account không được đăng nhập.
        if matched and account.login_allowed:
            return "PASSWORD_OK"
        return "AUTH_FAILED"
    finally:
        # None = lỗi thư viện bất thường; không khóa nhầm tài khoản.
        lockout.finish(account.account_id, matched, now)


test_guard = TemporaryLockout()
test_account = Account(
    account_id="acct-test",
    stored_hash=hasher.hash("Passphrase kiểm thử có dấu"),
    login_allowed=True,
)

assert verify_password_step(
    test_account, "Passphrase kiểm thử có dấu", test_guard, 10.0
) == "PASSWORD_OK"
assert verify_password_step(
    test_account, "Sai mật khẩu", test_guard, 11.0
) == "AUTH_FAILED"
assert verify_password_step(
    None, "Sai mật khẩu", test_guard, 12.0
) == "AUTH_FAILED"
```

**Giới hạn tích hợp:** đây là mô hình giáo dục, không phải endpoint production. PasswordHasher tự quản lý salt trong chuỗi verifier; cấu hình Argon2id chỉ là ví dụ. Trên sản phẩm thật, cần chuẩn hóa Unicode nhất quán với chính sách của bản ghi, phân quyền tài khoản, bảo vệ trạng thái chung và hồi phục worker. Sau `PASSWORD_OK`, vẫn phải xử lý MFA/rủi ro và phát hành phiên theo policy.

**Nhánh account vắng mặt dùng dummy verifier không bảo đảm chống timing side channel tuyệt đối.** Nhánh tài khoản đang cooldown trong ví dụ bỏ qua KDF, vì vậy có thể phản hồi nhanh hơn. Các bản ghi legacy còn có tham số KDF khác. Cần đánh giá toàn bộ đường response, thử nghiệm trên nhiều mẫu và cân nhắc đánh đổi giữa timing và bảo vệ tài nguyên.

Trong production, không được dùng `now` do client cung cấp, không chấp nhận account ID do client tự chọn để quyết định quyền, và không dùng `DUMMY_HASH` làm khóa tài khoản. Các state KDF lỗi/pepper unavailable phải được ghi nhận an toàn để đội vận hành xử lý, thay vì tăng bộ đếm sai mật khẩu.

## 13. Phục hồi khi người dùng bị khóa nhầm

Chính sách không thể chỉ có đường **khóa**; phải có đường **phục hồi** đáng tin cậy:

| Cách phục hồi | Thời điểm phù hợp | Điều phải kiểm soát |
| --- | --- | --- |
| **Chờ cooldown hết** | Khóa tạm thời do sai password | Không kéo dài vô hạn chỉ vì request mới; hiển thị hướng dẫn chung |
| **Đổi/đặt lại mật khẩu** | Người dùng đã quên mật khẩu hoặc có dấu hiệu lộ | Token khôi phục CSPRNG ngắn hạn, dùng một lần, chống account enumeration |
| **Xác minh bổ sung đã đăng ký** | Tài khoản có mức đảm bảo phù hợp | Không cho người ngoài dùng một yếu tố dễ chiếm để vượt các yếu tố mạnh |
| **Hỗ trợ thủ công** | Không thể dùng kênh tự phục hồi | Xác minh danh tính và quyền theo quy trình có audit, tránh social engineering |
| **Quy trình ứng phó sự cố** | Phát hiện bị chiếm account hoặc gian lận | Thu hồi phiên/token theo policy, kiểm soát quyền và thông báo chủ account |

**Một yêu cầu “quên mật khẩu” không được tự xóa lockout chỉ vì người gửi biết email.** Nếu không, đối thủ có thể liên tục reset bộ đếm mà không chứng minh quyền sở hữu account. Ngược lại, việc bắt nạn nhân liên hệ hỗ trợ sau mỗi lần bị người ngoài nhập sai có thể khiến chính sách trở thành công cụ DoS.

### Đặt lại password có mở khóa tài khoản không?

Sau **quy trình đặt lại hoàn tất và được xác minh đầy đủ**, hệ thống có thể đặt lại bộ đếm password failures theo chính sách; đồng thời thu hồi phiên cũ khi cần và thông báo sự kiện bảo mật. Nhưng **không tự loại bỏ MFA, khóa quản trị hoặc trạng thái nghi ngờ gian lận** chỉ vì mật khẩu đã đổi.

Recovery token phải độc lập với password hash: token ngẫu nhiên entropy cao có thể được lưu dưới dạng digest an toàn, còn password mới vẫn cần Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor phù hợp. Hai bí mật có cách xử lý khác nhau.

## 14. Phản hồi API và trải nghiệm người dùng

Khi một lượt đăng nhập chưa được chấp nhận, phản hồi bên ngoài cần **đủ hữu ích mà không tiết lộ trạng thái riêng của account**.

| Lý do nội bộ | Phản hồi công khai thường phù hợp | Ghi nhận vận hành |
| --- | --- | --- |
| Account không tồn tại | Lỗi đăng nhập chung | Có thể dùng dummy verifier theo threat model |
| Password không khớp | **Cùng** lỗi đăng nhập chung | Ghi failed password attempt |
| Account đang cooldown | Thông báo chung/giới hạn theo hợp đồng API không tiết lộ tồn tại | Ghi lockout-hit, không tự kéo dài cooldown |
| Giới hạn theo nguồn/toàn dịch vụ | 429 và hướng dẫn thử lại theo thiết kế | Ghi rule/version, thống kê theo nguồn |
| Password KDF hoặc CSDL không sẵn sàng | Lỗi dịch vụ tạm thời, ví dụ 503 | **Không đếm** như sai password |
| Pepper trong secret manager không truy cập được | Lỗi dịch vụ tạm thời, fail-closed | Không bỏ pepper để “cho đăng nhập tạm” |
| Password đúng nhưng còn MFA | Chuyển sang bước MFA giới hạn quyền | Không cấp session/token đầy đủ |

Ví dụ JSON phản hồi chung:

```json
{
  "code": "AUTH_FAILED",
  "message": "Không thể đăng nhập. Vui lòng kiểm tra thông tin đăng nhập hoặc thử lại sau.",
  "request_id": "req_demo_78"
}
```

Ví dụ khi có giới hạn theo nguồn không tiết lộ account:

```json
{
  "code": "TRY_LATER",
  "message": "Có quá nhiều yêu cầu trong thời gian ngắn. Vui lòng thử lại sau.",
  "request_id": "req_demo_79"
}
```

Thông báo `TRY_LATER` có thể được gắn với HTTP `429` và `Retry-After` nếu policy được áp dụng nhất quán; **không được chỉ trả 429 cho account tồn tại còn account vắng mặt trả 401**, nếu đó là kênh tiết lộ danh tính. Cấu trúc JSON, HTTP status, header, cookie và thời gian cần được thử nghiệm như một hợp đồng thống nhất.

Không trả nguyên `locked_until`, user ID nội bộ, tên thuật toán password hash, stack trace, salt hoặc reason kỹ thuật cho người chưa xác thực. Khi một account đã vượt qua xác thực thích hợp, giao diện hỗ trợ có thể cung cấp thêm hướng dẫn theo policy.

## 15. Logging và đo false positive của lockout

Một chính sách chặn được nhiều request chưa chắc tốt nếu **người dùng hợp lệ bị khóa nhầm**. Cần đo cả hiệu quả chống abuse và chi phí trải nghiệm.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `password_mismatch_count` | Số lượt KDF xác minh không khớp |
| `lockout_activated_count` | Số lần account chuyển vào cooldown theo policy |
| `lockout_hit_count` | Request tới account đang cooldown, không đồng nghĩa thêm password failure |
| `unique_legitimate_users_affected` | Số người dùng hợp lệ bị ảnh hưởng trong tập có nhãn |
| `lockout_false_positive_rate` | Tỷ lệ chặn nhầm trên tập **benign** đã gán nhãn |
| `time_to_recover` | Người dùng hợp lệ phải chờ bao lâu để hoàn tất xác thực |
| `account_unlock_support_tickets` | Chi phí hỗ trợ và khó khăn thực tế |
| `online_abuse_detection_rate` | Mức độ giới hạn được hoạt động thử đoán đáng ngờ |
| `auth_429_rate`, `auth_503_rate` | Phân biệt rate limit với lỗi hạ tầng |
| `active_kdf_operations`, `kdf_queue_wait_ms` | Phát hiện quá tải do hashing |

**Không lấy số request 429 chia tổng số request rồi gọi là false-positive rate.** Để tính FP cần biết yêu cầu nào **thật sự hợp lệ**, điều không thể suy ra chỉ từ chính quyết định chặn. Người dùng bị khóa trước khi thử mật khẩu cũng không thể có “login success” để tự chứng minh là benign; nếu chỉ gán nhãn các login thành công, kết quả bị **selection bias**.

Có thể kết hợp tài khoản thử nghiệm có nhãn trước, phản hồi hỗ trợ đã xác minh, traffic tổng hợp, đánh giá an ninh và sampling có kiểm soát. Báo rõ phần **UNKNOWN** chưa đủ bằng chứng; theo dõi tác động theo **người dùng** và **thời gian chờ**, không chỉ request.

### Không tạo kho bí mật trong observability

Không log mật khẩu nhập (kể cả sai), pepper, password verifier đầy đủ, session/refresh token, reset token hoặc request body đăng nhập. Email/IP và dấu vết thiết bị cần giới hạn quyền truy cập, lưu giữ theo mục đích và cơ chế pseudonym hóa phù hợp; không dùng hàm hash nhanh trực tiếp trên email dễ đoán rồi cho rằng đó là ẩn danh hoàn toàn.

Một event kỹ thuật có thể lưu `policy_version`, `rule_id`, `outcome`, `request_id`, trạng thái cooldown và nhóm thuật toán/cost tổng hợp với quyền hạn phù hợp. Không kèm chuỗi hash của từng account trong log.

## 16. Kiểm thử bảo mật và cạnh tranh

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Dưới ngưỡng sai mật khẩu trong cửa sổ | Cho phép thử tiếp; đếm đúng failure thực |
| Chạm ngưỡng trong cửa sổ trượt | Kích hoạt cooldown một lần theo quy tắc |
| Có lỗi rất cũ ngoài cửa sổ | Bị loại khỏi bộ đếm hiện hành |
| Có request trong lúc cooldown | Không chạy KDF theo thiết kế, không gia hạn khóa vô hạn |
| Hết cooldown | Được thử lại theo ngân sách đã định |
| Password đúng nhưng cần MFA | Xóa count password nếu policy cho phép, **chưa** cấp session đầy đủ |
| MFA sai | Đếm trong ngân sách MFA, không trộn thành sai password |
| CSDL/pepper/KDF lỗi | Không cộng false failure, không fail-open |
| Account vắng mặt | Phản hồi không tiết lộ tài khoản, kiểm soát dummy verifier/timing |
| Account đang khóa và account vắng mặt | Test HTTP status/body/header/cookie/timing để tìm enumeration |
| Nhiều request sai song song tới một account | Không tạo race vượt quota không kiểm soát; trạng thái cuối đúng |
| Worker chết sau khi reserve attempt | Lease hết hạn, account không bận mãi |
| Retry ghi sự kiện failure | Một attempt không cộng hai lần |
| Hai replica dùng chung state | Thấy cùng count, TTL và trạng thái cooldown |
| Kết nối Redis/DB lưu trạng thái lỗi | Hành vi fail-safe theo chính sách, có cảnh báo vận hành |
| IP dùng chung NAT/CGNAT/VPN | Đo chặn nhầm theo nhóm, không giả định một IP = một user |
| Bot cố ý nhập sai để khóa nạn nhân | Kiểm tra giới hạn lockout-induced DoS và đường phục hồi |
| Password reset đã xác minh đầy đủ | Cập nhật verifier mới, reset count theo policy; MFA khác vẫn có hiệu lực |
| Load với Argon2id memory cost cao | RAM và CPU trong hạn mức; hàng đợi, 429/503 được phân loại |
| Xem log khi 401/429/503 | Không xuất password, salt, pepper, token hoặc hash đầy đủ |

### Hai nhóm kiểm thử phải chạy riêng

**Kiểm thử logic:** với đồng hồ giả và nhiều luồng, xác minh ngưỡng, cửa sổ, cooldown, idempotency và trạng thái sau lỗi.

**Kiểm thử tích hợp/tải:** với CSDL/Redis, nhiều replica và KDF thật, kiểm tra concurrency, lease, TTL, timing, lỗi và RAM/CPU thực tế. Không chỉ dựa vào unit test `TemporaryLockout` trong một tiến trình rồi suy ra an toàn ở production.

Nếu cần thử timing của account có/không tồn tại, dùng nhiều mẫu trên môi trường được phép, kiểm soát tài khoản thử nghiệm và tải. Tránh công bố thông tin cá nhân hoặc dùng tài khoản thật của khách hàng làm dữ liệu thí nghiệm khi không có cơ sở phù hợp.

## 17. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Khóa cứng vĩnh viễn chỉ sau vài mật khẩu sai | Kẻ tấn công có thể khóa account nạn nhân | Cooldown có thời hạn, phục hồi an toàn và đánh giá rủi ro |
| Cứ nhận request trong cooldown là gia hạn thêm | Bị khóa mãi do bot gửi liên tục | Tách lockout-hit với password mismatch, quy tắc gia hạn rõ |
| Coi mọi 401/503 là “sai mật khẩu” | Backend lỗi dẫn tới khóa nhầm account | Chỉ đếm verify mismatch thực, phân loại unavailable |
| Gộp bộ đếm password và OTP | Sai OTP có thể khóa password hoặc ngược lại | Giới hạn từng yếu tố riêng |
| Chỉ giới hạn theo IP | Chặn nhầm NAT/VPN/CGNAT; bot phân tán IP vượt qua | Dùng nhiều lớp và đo FP theo cohort |
| Chỉ giới hạn theo account | Password spraying nhiều account dễ bỏ qua, DoS khóa nạn nhân | Kết hợp theo nguồn/tổng và giám sát abuse |
| Tin `X-Forwarded-For` do client gửi | Giả mạo IP bucket, sai chính sách | Chỉ tin proxy cấu hình hợp lệ |
| Dùng RAM cục bộ cho counter trên nhiều pod | Mỗi pod có bộ đếm khác, vượt ngưỡng | Kho trạng thái chung/thao tác nguyên tử |
| Giữ transaction khóa hàng suốt KDF | Lock contention, hàng đợi và khả năng DoS | Reserve/settle, KDF ngoài transaction dài |
| Không xử lý worker crash khi có `in_flight` | Account bận vô hạn | Lease TTL/fencing và cleanup an toàn |
| Phản hồi “Account đang bị khóa” chỉ với account tồn tại | Account enumeration | Mã lỗi/response không tiết lộ sự tồn tại |
| Thêm `sleep()` cố định để che timing | Không chắc chống phân tích thống kê, giữ kết nối lâu | Giảm khác biệt đường xử lý và đo nhiều mẫu |
| Giảm Argon2id cost để đỡ nghẽn do khóa | Giảm chống đoán ngoại tuyến | Capacity planning, giới hạn KDF concurrency |
| Reset token email tự mở khóa khi chưa chứng thực | Đối thủ chỉ cần biết email để bỏ lockout | Chỉ thay đổi trạng thái sau recovery được xác minh |
| Mở khóa đồng thời bỏ MFA | Mất yếu tố bảo vệ bổ sung | MFA recovery riêng, không tự bypass |
| Chỉ đếm số lần khóa, không đo người bị ảnh hưởng | Che false positive và khó khăn hỗ trợ | Đo benign-user impact, recovery time và abuse recall |

## 18. Bài tập tình huống

### Tình huống A — Khóa tài khoản do người ngoài

Một người có email công khai bị bot nhập sai liên tục, khiến account bị khóa 24 giờ. Ngày hôm sau bot tiếp tục làm như vậy.

**Câu hỏi:** Rủi ro nào được tạo ra bởi chính chính sách?

**Gợi ý trả lời:** Đây là **attacker-induced lockout DoS**. Cần giới hạn theo nguồn, cooldown có thời hạn/giới hạn, chống việc gia hạn vô tận, hướng phục hồi an toàn và chính sách rủi ro không dễ bị thao túng bởi người ngoài.

### Tình huống B — Lỗi pepper làm khóa hàng loạt

Secret manager không cấp được pepper. Dịch vụ trả “mật khẩu sai” và tăng failed-login counter cho mọi request.

**Câu hỏi:** Điều gì phải sửa?

**Gợi ý trả lời:** Không có đủ bằng chứng mật khẩu không khớp; lỗi này phải được phân loại **AUTH_UNAVAILABLE**, không tăng password failures, không bỏ pepper và không cho đăng nhập thành công.

### Tình huống C — Bộ đếm không nhất quán

Ba replica giữ count sai mật khẩu riêng trong RAM; bot luân phiên gửi request đến cả ba máy và nhiều lần không chạm ngưỡng.

**Câu hỏi:** Giải pháp kiến trúc?

**Gợi ý trả lời:** Dùng trạng thái chung hoặc dịch vụ limiter có thao tác nguyên tử; kiểm tra concurrency và TTL, không dựa vào bộ đếm cục bộ không đồng bộ.

### Tình huống D — Thành công mật khẩu nhưng chưa MFA

Người dùng nhập đúng mật khẩu sau bốn lần sai, hệ thống xóa count password và lập tức cấp access token đầy đủ dù tài khoản có MFA bắt buộc.

**Câu hỏi:** Lỗi ở đâu?

**Gợi ý trả lời:** Xóa count password có thể đúng theo chính sách yếu tố password, nhưng **cấp phiên trước khi hoàn tất MFA là lỗi**. Các yếu tố và giới hạn lượt thử phải được xử lý riêng.

### Tình huống E — Response lộ tài khoản

Email không tồn tại trả `401`; email có account đang cooldown trả `429` và thời gian khóa cụ thể. Cả hai cùng báo “Đăng nhập thất bại”.

**Câu hỏi:** Chỉ thống nhất câu chữ có đủ không?

**Gợi ý trả lời:** Không. HTTP status, `Retry-After` và timing tiết lộ trạng thái account. Cần ma trận phản hồi không phân biệt các trường hợp nhạy cảm và kiểm thử toàn bộ side channel.

### Tình huống F — Mạng dùng chung gây khóa nhầm

Hàng trăm nhân viên của một doanh nghiệp dùng cùng IP public. Bộ giới hạn theo IP khóa tất cả sau một số request sai của vài người.

**Câu hỏi:** Làm sao giảm FP mà không bỏ lớp phòng thủ?

**Gợi ý trả lời:** Kết hợp tín hiệu theo account, nguồn, thiết bị và quota dịch vụ; đo theo người dùng và cohort NAT, giữ guardrail chống spraying/brute force và kiểm soát tài nguyên KDF.

### Tình huống G — Retry làm tăng count hai lần

Worker đã xác minh một mật khẩu sai và ghi event thất bại, nhưng không nhận acknowledgment. Nó gửi lại event và counter tăng thêm một lần.

**Câu hỏi:** Cần thay đổi gì?

**Gợi ý trả lời:** Dùng **attempt ID và settle idempotent**, bảo đảm mỗi lượt verify chỉ cộng một lần. Kiểm thử lỗi mạng, retry và xử lý song song trên nhiều replica.

### Tình huống H — Lockout không giúp chống hash dump

CSDL password verifier bị lộ. Nhóm vận hành tăng thời gian khóa tài khoản từ vài phút lên vài ngày và tuyên bố đã ngăn brute force ngoại tuyến.

**Câu hỏi:** Vì sao kết luận sai?

**Gợi ý trả lời:** Đối thủ có hash có thể thử trên thiết bị riêng mà không qua API; lockout không can thiệp. Cần bảo vệ backup/DB, password KDF chuyên dụng, salt, work factor, mật khẩu khó đoán và kế hoạch ứng phó sự cố.

## 19. Checklist triển khai quy tắc khóa tài khoản

1. **Xác định threat model:** ngăn online brute force, password spraying và DoS từ yêu cầu KDF, không nhầm với bảo vệ hash offline.
2. **Định nghĩa sự kiện đếm:** chỉ các lỗi password verify thích hợp; không gộp 503, backend timeout hoặc lỗi pepper.
3. **Chốt ngưỡng, cửa sổ, cooldown:** ghi rõ đơn vị, ranh giới và cách decay/reset; benchmark, không chọn một con số tùy ý rồi coi là chuẩn.
4. **Giảm attacker-induced lockout:** không khóa vô hạn vì nguồn lạ có thể tự gửi mật khẩu sai; có đường phục hồi đáng tin.
5. **Giới hạn nhiều lớp:** kết hợp account/source/global quota; không đồng nhất IP với người dùng.
6. **Đảm bảo trạng thái nguyên tử:** reserve/settle, attempt ID, idempotency, lease/fencing và đồng bộ nhiều replica.
7. **Không giữ DB lock trong KDF:** giới hạn concurrent Argon2id/scrypt/bcrypt/PBKDF2, queue wait và RAM.
8. **Không lộ danh tính:** phản hồi status/body/header/timing không xác nhận tài khoản có thật hoặc đang khóa khi chưa xác thực.
9. **Phân tách yếu tố:** password failures không xóa MFA failures; password đúng chưa đồng nghĩa hoàn tất đăng nhập.
10. **Recovery có kiểm chứng:** token ngẫu nhiên an toàn, quy trình hỗ trợ có audit, không tự tắt MFA hoặc khóa quản trị.
11. **Không hạ password hashing:** tiếp tục salt ngẫu nhiên riêng, work factor hợp lý và verifier có phiên bản.
12. **Giữ bí mật ngoài log:** không log password, salt, pepper, toàn verifier, OTP hoặc token phiên/reset.
13. **Đo FP và hiệu quả chặn:** request-level, user-level, time-to-recover, lạm dụng bị ngăn và nhóm NAT/VPN/CGNAT.
14. **Kiểm thử race và failure:** pod crash, bộ đếm mất kết nối, event replay, request song song và clock skew.
15. **Triển khai theo giai đoạn:** shadow mode nếu thích hợp, canary, quan sát p95/p99, 401/429/503 và rollback.
16. **Rà soát định kỳ:** điều chỉnh theo công suất KDF, hành vi người dùng, yêu cầu bảo mật và kiểu tấn công mới.

**Một quy tắc khóa tài khoản tốt không chỉ đếm sai mật khẩu, mà còn biết khi nào nên ngừng đếm, bao lâu được thử lại và làm thế nào để người dùng hợp lệ phục hồi.** Hãy ưu tiên cooldown có thời hạn, rate limiting nhiều lớp, trạng thái nguyên tử, response không tiết lộ danh tính và quan sát false positive. Những biện pháp này phải đi cùng **Argon2id hoặc password hashing chuyên dụng có salt riêng, chi phí phù hợp, MFA và bảo vệ phiên**, để dịch vụ vừa chống thử đoán trực tuyến vừa không tự biến mình thành công cụ khóa tài khoản của người dùng.
