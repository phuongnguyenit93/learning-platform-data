# Gửi lại mã, chuyển phương thức và xử lý nhiều giao dịch song song

> **Chương:** Thiết kế luồng xác thực an toàn  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các nhóm yếu tố và mức bảo đảm của quá trình xác thực. Bài này thuộc **an toàn thông tin nói chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp xác thực.

## 1. Tình huống: một người dùng, ba mã OTP và hai cửa sổ trình duyệt

Một khách hàng đang đăng nhập dịch vụ có MFA bằng SMS. Mã đầu tiên đến chậm, khách hàng nhấn **Gửi lại mã** hai lần. Sau đó, họ mở tab thứ hai, chọn **Dùng ứng dụng TOTP thay SMS** rồi nhập mã vừa thấy trên điện thoại. Cùng lúc, hệ thống xử lý hai yêu cầu xác minh ở hai máy chủ khác nhau. Trong một tab khác, khách hàng đang chuẩn bị thay đổi tài khoản nhận tiền, cũng yêu cầu xác thực bổ sung.

Nếu thiết kế chỉ gồm hai bước “so sánh mã → đúng thì cho qua”, nhiều lỗi có thể xuất hiện:

- Mã cũ vẫn hợp lệ dù dịch vụ nói “đã gửi mã mới”.
- Bấm gửi lại làm **xóa bộ đếm nhập sai**, cho phép đoán mã không giới hạn.
- Mã của yêu cầu đăng nhập A được dùng để hoàn tất yêu cầu B.
- Cùng một OTP được hai máy chủ **chấp nhận đồng thời**.
- Đổi sang phương thức yếu hơn làm giảm yêu cầu MFA của thao tác nhạy cảm.
- Xác thực bổ sung cho giao dịch X bị dùng để cho phép giao dịch Y có nội dung khác.
- Một sự kiện “gửi tin thành công” bị nhầm là “người dùng xác thực thành công”.

Những lỗi này chủ yếu phát sinh ở **quản lý trạng thái và ranh giới tin cậy**, không phải ở độ dài của mã OTP.

**Nguyên tắc cốt lõi:** mỗi lần xác thực cần có **ngữ cảnh phía máy chủ**, chính sách về phương thức được phép, ngân sách thử sai, thời hạn, trạng thái đã dùng và quyết định cuối cùng **nguyên tử**. Mã gửi qua SMS, mã TOTP và phản hồi WebAuthn không được xem là những chuỗi có thể hoán đổi tùy ý.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **yêu cầu xác thực**, **thử thách (challenge)**, **mã**, **phiên**, **phương thức**, **giao dịch nghiệp vụ** và **sự kiện xác thực thành công**.
2. Chọn chính sách gửi lại mã sao cho người dùng hiểu mã nào còn hiệu lực mà không tăng rủi ro đoán thử.
3. Xử lý chuyển từ SMS sang TOTP, ứng dụng push hoặc passkey mà **không tạo đường hạ cấp MFA**.
4. Thiết kế chống dùng lại mã trong một hoặc nhiều phiên/tab, kể cả khi nhiều máy chủ xử lý đồng thời.
5. Giải thích tại sao TOTP không có mã riêng cho từng giao dịch và một OTP nhập tay không tự ràng buộc nội dung giao dịch.
6. Đặt quy tắc về TTL, rate limit, xác thực lại, hoàn tất một lần và ghi nhận sự kiện.
7. Viết ma trận kiểm thử cho retry, resend, chuyển phương thức, race condition, tab song song và yêu cầu có giá trị cao.
8. Lựa chọn biện pháp hỗ trợ khả dụng mà không để “trục trặc nhận mã” trở thành “bỏ qua kiểm tra”.

## 2. Mô hình khái niệm: đừng gộp tất cả vào một biến “OTP”

Một quá trình xác thực MFA không chỉ có mã sáu chữ số. Các đối tượng cần tách:

| Đối tượng | Chức năng | Ví dụ |
|---|---|---|
| **Account** | Chủ thể có các authenticator đã liên kết | Tài khoản của khách hàng A |
| **Authentication attempt / flow** | Một lần cố gắng đăng nhập hoặc xác thực lại | `auth_attempt_id = A1` |
| **Challenge** | Thử thách hoặc yêu cầu cụ thể gắn với phương thức | `challenge_id = C1`, loại SMS |
| **Authenticator** | Phương tiện đã được liên kết để tạo bằng chứng | App TOTP, số PSTN, khóa FIDO2 |
| **Response** | Dữ liệu claimant nộp để chứng minh kiểm soát | OTP, phản hồi push, WebAuthn assertion |
| **Session** | Trạng thái truy cập sau khi xác thực thành công | Session web có hạn sử dụng |
| **Business operation** | Hành động cần cho phép, có thể đòi step-up | Đổi người thụ hưởng của giao dịch X |
| **Authorization decision** | Quyết định cho phép hành động theo quyền/chính sách | “Tài khoản A được phép đổi người thụ hưởng X” |

**Authentication** trả lời “có bằng chứng đủ mạnh rằng bên đăng nhập kiểm soát authenticator của tài khoản không?”. **Authorization** trả lời “tài khoản ấy có quyền thực hiện thao tác cụ thể không?”. **Transaction authorization** còn đòi kiểm soát việc người dùng đã phê duyệt **đúng nội dung giao dịch**, chứ không chỉ vừa xác thực.

### 2.1. Những định danh không được dùng thay thế nhau

- `account_id`: xác định chủ tài khoản, dùng khi tổng hợp giới hạn thử và phát hiện lạm dụng.
- `auth_attempt_id`: tách các lần đăng nhập, kể cả hai tab cùng trình duyệt.
- `challenge_id`: tách những thử thách khác nhau trong một lần đăng nhập, ví dụ SMS C1 rồi SMS C2.
- `authenticator_id`: xác định yếu tố cụ thể đã đăng ký, cần cho chống phát lại và thu hồi.
- `session_id`: trạng thái truy cập, được phát hành hoặc nâng mức **sau khi xác thực**, không phải một chứng cứ độc lập.
- `operation_id` cùng phiên bản/bản tóm tắt nội dung: xác định thao tác nghiệp vụ đang chờ được phép.

**Không sử dụng OTP làm định danh giao dịch.** Hai người có thể trùng mã sáu chữ số; TOTP của một authenticator có thể giữ nguyên trong cả bước thời gian. Mã là bí mật ngắn hạn, không phải khóa chính cho bản ghi kinh doanh.

### 2.2. Hai lớp điều khiển phải tồn tại song song

~~~mermaid
flowchart LR
    U["Người dùng"] --> F["Authentication flow"]
    F --> C["Challenge theo phương thức"]
    C --> V["Verifier: bằng chứng, expiry, single-use"]
    V --> S["Xác thực thành công theo AAL thực đạt"]
    S --> P["Chính sách phiên và phân quyền"]
    P --> O["Operation cụ thể, nếu có"]
    O --> T["Kiểm tra phê duyệt giao dịch đúng nội dung"]
~~~

Lớp thứ nhất là **xác thực danh tính/quyền kiểm soát authenticator**. Lớp thứ hai là **quyền và tính toàn vẹn của hành động**. Một yêu cầu đổi số điện thoại có thể đòi xác thực lại và kiểm tra đặc biệt ngay cả khi người dùng đã có phiên web hợp lệ.

## 3. Phân biệt OTP được gửi và OTP được tự tạo

| Tiêu chí | Mã do verifier gửi qua SMS/voice/app OOB | TOTP tự tạo trong ứng dụng | HOTP tự tạo theo bộ đếm |
|---|---|---|---|
| Nguồn mã | Verifier sinh mã ngẫu nhiên, gắn với yêu cầu | Shared secret + bước thời gian | Shared secret + counter |
| “Gửi lại” nghĩa là gì? | Có thể gửi lại/thay mã theo chính sách | Không thể “gửi lại mã” từ verifier theo cùng nghĩa; người dùng xem mã hiện tại trên authenticator | Có thể yêu cầu authenticator tạo mã tiếp theo |
| Cần kênh chuyển phát? | Có | Không để tạo mã | Không để tạo mã |
| Có thể có mã riêng cho challenge? | **Có** nếu thiết kế gắn mã với challenge | **Không mặc định**; cùng code trong bước thời gian | Theo counter, không mặc định gắn transaction |
| Cơ chế chống replay | Theo mã/challenge đã chấp nhận | Theo mã/nonce thời gian đã chấp nhận của authenticator | Theo mã/counter đã chấp nhận |
| Điểm khó khi chạy song song | Nhiều mã gửi và tin đến không đúng thứ tự | Hai flow dùng **cùng TOTP hiện tại** | Đồng bộ counter khi tạo/kiểm tra |
| Chống phishing khi nhập mã tay? | Không | Không | Không |

**Đừng triển khai nút “Resend TOTP” bằng cách tạo một mã ngẫu nhiên phía máy chủ rồi gọi nó là TOTP.** Nếu người dùng mất quyền truy cập ứng dụng tạo TOTP, họ cần phương thức dự phòng đã liên kết hoặc quy trình recovery phù hợp, không phải “gửi TOTP mới qua email”.

Với ứng dụng push, trạng thái có thể là **đang chờ phê duyệt**, **đã từ chối** hoặc **đã hết hạn**; cần quản lý challenge tương tự nhưng bằng chứng và kiểm tra không phải mã ngắn nhập tay.

## 4. Trạng thái của một luồng MFA

Chỉ nhìn trạng thái giao diện “đang chờ nhập mã” không đủ để quản lý nhiều request. Máy chủ cần sở hữu **state machine** rõ ràng.

~~~mermaid
stateDiagram-v2
    [*] --> MFA_REQUIRED: Yêu cầu đủ điều kiện
    MFA_REQUIRED --> CHALLENGE_ACTIVE: Chọn phương thức hợp lệ
    CHALLENGE_ACTIVE --> CHALLENGE_ACTIVE: Retry sai trong ngân sách
    CHALLENGE_ACTIVE --> CHALLENGE_ACTIVE: Resend có kiểm soát
    CHALLENGE_ACTIVE --> METHOD_SWITCH: Đổi phương thức được phép
    METHOD_SWITCH --> CHALLENGE_ACTIVE: Vô hiệu challenge cũ; tạo challenge mới
    CHALLENGE_ACTIVE --> VERIFIED: Bằng chứng hợp lệ, chưa dùng
    CHALLENGE_ACTIVE --> EXPIRED: Quá hạn
    CHALLENGE_ACTIVE --> CANCELLED: Người dùng hủy / flow bị thay thế
    CHALLENGE_ACTIVE --> LOCKED: Vượt giới hạn thử
    VERIFIED --> COMPLETED: Cấp kết quả/phiên một lần
    EXPIRED --> [*]
    CANCELLED --> [*]
    LOCKED --> [*]
    COMPLETED --> [*]
~~~

Đây là mô hình **minh họa**, không phải cú pháp bắt buộc cho hệ thống. Một triển khai có thể lưu trạng thái riêng cho **flow** và **challenge** thay vì một trạng thái chung; đó thường là cách rõ hơn nếu hỗ trợ nhiều challenge.

### 4.1. Các bất biến quan trọng

1. **Một flow không được hoàn tất nếu chưa có bằng chứng MFA đủ chính sách.**
2. **Challenge hết hạn, bị hủy, đã thay thế hoặc đã dùng không thể hồi sinh** chỉ vì tin nhắn giao đến muộn.
3. **Gửi lại hoặc chuyển phương thức không xóa tổng số lần nhập sai** theo chính sách xác thực.
4. **Một response chỉ có thể được chấp nhận trong ngữ cảnh được phép**: tài khoản, authenticator, flow/challenge và mục đích.
5. **Mỗi flow chỉ được công nhận hoàn tất một lần**; cùng một request retry không được sinh nhiều phiên/đặc quyền/trạng thái nghiệp vụ.
6. **Đạt MFA không tự tạo authorization** cho giao dịch hoặc vai trò không được cấp.
7. **Sự cố mạng, timeout hoặc không nhận được callback** không được diễn giải thành bằng chứng xác thực thành công.
8. **Chuyển phương thức không thay đổi yêu cầu AAL/phishing resistance** đã đặt ra từ hành động ban đầu.

### 4.2. Một bản ghi thử thách ở mức thiết kế

~~~text
AuthenticationFlow:
  flow_id; account_id; purpose; required_assurance
  created_at; expires_at; state; risk_context
  bound_session_or_client_context
  linked_operation_id_and_version (nếu có)

Challenge:
  challenge_id; flow_id; authenticator_id; method
  created_at; expires_at; state; generation
  delivery_status (nếu có, không phải auth status)
  single_use_accepted_at
  response_verification_metadata (không chứa OTP thô)

Budgets:
  failed_verify_count_per_account/authenticator
  resend_count_per_flow/account
  active_flow_count
  risk_throttle_until
~~~

Đây là **mô hình dữ liệu khái niệm**, không phải yêu cầu lưu tất cả trường ở một bảng duy nhất. Những định danh ngẫu nhiên phải khó đoán, token/challenge cần được bảo vệ, và log chỉ nên giữ metadata cần thiết theo quyền truy cập.

## 5. Nút “Gửi lại mã”: lợi ích giao diện và rủi ro bảo mật

Tin nhắn có thể đến chậm hoặc mất. Chức năng resend hỗ trợ người dùng, nhưng nếu thiếu giới hạn, nó có thể tạo **vô hạn mã hợp lệ**, tốn chi phí và giúp dò đoán.

### 5.1. Hai chính sách resend phổ biến

**Phương án A — Gửi lại cùng mã còn hiệu lực.**

- Có thể giảm nhầm lẫn nếu dịch vụ chuyển phát trễ.
- Không thay đổi nội dung secret nhưng **có thể** tạo nhiều bản sao đang tồn tại trên các kênh/log.
- Cần giới hạn tần suất gửi và không gia hạn thời hạn vô hạn.
- Mã đã được xác minh trước đó **không** được gửi lại để sử dụng tiếp.

**Phương án B — Phát hành mã mới và vô hiệu mã cũ.**

- Giới hạn một mã mới nhất được chấp nhận trong mỗi flow nếu làm đúng.
- Tin cũ đến muộn sẽ không còn dùng được, nên giao diện phải giải thích điều đó.
- Phải bảo đảm cập nhật “vô hiệu C1 → kích hoạt C2” thống nhất, không để hai mã cùng được phép ngoài thiết kế.
- Tạo mã mới **không reset bộ đếm thất bại**.

Không có quy tắc chung rằng mọi hệ thống phải chọn A hoặc B. Điều bắt buộc với OOB theo **NIST SP 800-63B-4** là **chỉ chấp nhận một lần, hạn xác thực không quá 10 phút và phát hành mã mới không reset bộ đếm lần thử sai**. Nếu cho nhiều mã cùng còn hiệu lực, phải đánh giá vì xác suất đoán và độ phức tạp tăng.

### 5.2. Chọn một chính sách có thể giải thích cho người dùng

Ví dụ phương án B:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as Dịch vụ xác thực
    participant D as Dịch vụ SMS
    U->>R: Bắt đầu SMS MFA
    R->>R: Tạo C1, mã M1 và hạn dùng
    R->>D: Gửi M1
    U->>R: Nhấn Gửi lại mã
    R->>R: Kiểm tra cooldown + ngân sách gửi
    R->>R: Vô hiệu C1, tạo C2/M2
    R->>D: Gửi M2
    D-->>U: M1 đến muộn, sau đó M2
    U->>R: Nhập M1
    R-->>U: Từ chối mã cũ (không tiết lộ chi tiết nhạy cảm)
    U->>R: Nhập M2
    R->>R: Kiểm tra C2, expiry, thử sai, single-use
    R-->>U: Hoàn tất nếu bằng chứng hợp lệ
~~~

**Tin nhắn đã gửi không thể “thu hồi khỏi mạng điện thoại”**. Vô hiệu ở đây nghĩa là verifier **từ chối mã cũ**, không phải xóa được SMS đã đến.

### 5.3. Cooldown, resend limit và lifetime khác nhau

| Tham số | Nó giới hạn điều gì? | Nếu đặt sai |
|---|---|---|
| **Cooldown** | Khoảng cách tối thiểu giữa các lần gửi | Mã bị gửi dồn dập; người dùng bị quấy rối |
| **Resend count** | Tổng số lần gửi theo flow/account/khoảng thời gian | SMS bombing, tăng chi phí hoặc chiếm hạn mức |
| **Verify attempt budget** | Số lần nhập mã sai | Brute force, nhất là mã ngắn |
| **Challenge expiry** | Thời gian mã có thể được chấp nhận | Mã cũ còn hiệu lực quá lâu |
| **Flow expiry** | Thời gian toàn bộ lượt xác thực được phép tiếp tục | Người dùng để màn hình chờ hàng giờ rồi xác thực |
| **Account-level throttling** | Lạm dụng xuyên tab, thiết bị, IP và challenge | Kẻ gian xin mã mới để reset số lần đoán |

**Không dùng cooldown như biện pháp duy nhất chống brute force.** Hạn chế *gửi* mã và hạn chế *nhập* mã là hai lớp kiểm soát khác nhau.

### 5.4. Request lặp do mất kết nối phải idempotent

Giả sử người dùng bấm resend, trình duyệt mất kết nối trước khi nhận phản hồi nên tự gửi lại request. Nếu server tạo hai mã M2/M3 cho **cùng một ý định**, người dùng nhận hai SMS và không biết mã nào đúng.

Thiết kế nên có **idempotency key** cho request tương đương trong một ngữ cảnh, đi kèm cooldown và state version. Hai request thực chất cùng ý định chỉ dẫn đến **một quyết định phát hành**. Nếu một lần resend mới thật sự được người dùng yêu cầu sau đó, hệ thống xử lý như một lần khác trong giới hạn.

Idempotency key **không phải** chứng cứ xác thực; nó chỉ giúp xử lý retry an toàn, phải được ràng buộc phía server với tài khoản/flow và có vòng đời ngắn phù hợp.

## 6. NIST yêu cầu gì với OTP và xác thực ngoài băng?

NIST SP 800-63B-4 (bản cuối tháng 7/2025) phân biệt **OTP do authenticator tạo** và **mã ngẫu nhiên do verifier gửi qua kênh ngoài băng**.

### 6.1. Mã OOB qua SMS/voice/app

Với OOB authentication theo điều kiện tương ứng:

- Mã do verifier sinh ngẫu nhiên phải có ít nhất **sáu chữ số thập phân hoặc tương đương**, bằng nguồn ngẫu nhiên mật mã được phê duyệt.
- Lượt xác thực OOB phải hoàn thành **không quá 10 phút**.
- Một mã chỉ được chấp nhận **một lần trong thời hạn**.
- Nếu bí mật có ít hơn **64 bit**, verifier phải giới hạn các lần thử sai theo tài khoản.
- **Sinh một mã mới không được reset số lần xác thực thất bại** đã ghi nhận.
- Với thông báo đẩy, cần hạn chế số/tần suất yêu cầu để giảm lạm dụng.
- PSTN (SMS/voice) là phương thức **bị hạn chế**; đổi số cần xử lý như liên kết authenticator mới.

**Mốc 10 phút là giới hạn trên của OOB theo NIST, không phải khuyến nghị cho mọi TOTP.** Hệ thống có thể chọn hạn ngắn hơn theo rủi ro và khả năng chuyển phát.

### 6.2. Mã TOTP/HOTP

- Verifier có secret và trạng thái cần thiết để **tính/kiểm OTP** được tạo tại authenticator.
- TOTP có **cửa sổ hiệu lực** xác định theo độ lệch đồng hồ, thời gian nhập và truyền.
- Mỗi OTP chỉ được **chấp nhận một lần khi còn hiệu lực**, kể cả qua nhiều phiên.
- Mã ngắn dưới 64 bit cần **giới hạn thử sai** phù hợp.
- Dịch vụ phải bảo vệ shared secret; không ghi seed/QR/OTP vào log.
- Không có thao tác “resend mã TOTP” như mã do server gửi. Nếu thiết bị TOTP mất, dùng authenticator đã đăng ký khác hoặc recovery.

Những yêu cầu này nhằm chống đoán mã và replay, **không tự biến OTP thành phishing-resistant**. Theo NIST, kết quả OTP/OOB nhập tay không được ràng buộc mật mã với verifier/session theo cách của giao thức chống phishing như WebAuthn.

## 7. Chuyển phương thức trong cùng một lượt xác thực

Cho phép người dùng chuyển **SMS → TOTP**, **push → passkey** hoặc **SMS → khóa bảo mật** là một tính năng tốt, miễn là hệ thống không dùng việc chuyển để giảm chính sách đã đặt.

### 7.1. Điều kiện trước khi hiển thị phương thức thay thế

1. Phương thức đã **liên kết hợp lệ với tài khoản từ trước** hoặc thuộc luồng enrollment/recovery riêng đã được xác minh.
2. Verifier và hạ tầng cần thiết vẫn **hoạt động và đáng tin**.
3. Phương thức **đáp ứng mức AAL**, yêu cầu phishing resistance và ngữ cảnh của hành động.
4. Lần chuyển không được cấp lại ngân sách brute force hoặc thay đổi account target.
5. Có giới hạn số lần chuyển qua lại để chống lạm dụng và tránh gây rối giao diện.
6. Trạng thái challenge cũ và các callback đến muộn được xử lý nhất quán.

**Không tự động chuyển sang email OTP hoặc chỉ mật khẩu** khi điện thoại không nhận được mã. Email có thể phục vụ xác minh liên hệ/khôi phục nhưng không được NIST coi là phương thức OOB đăng nhập; thay authenticator cần quy trình được bảo vệ.

### 7.2. Mô hình chuyển phương thức an toàn

~~~text
Flow A yêu cầu AAL2, cho phép SMS OTP hoặc TOTP:
  - Challenge C1: SMS đang hoạt động.
  - Người dùng chọn "Dùng ứng dụng TOTP".
  - Server kiểm tra phương thức TOTP đã đăng ký và còn được phép.
  - Server vô hiệu C1 hoặc tách nó khỏi flow A theo policy.
  - Server xác minh TOTP trong flow A với authenticator đã liên kết.
  - Một response SMS của C1 tới muộn không còn hoàn tất A.
  - TOTP hợp lệ, chưa dùng và đủ bảo đảm mới hoàn tất A.
  - Số lần thử sai ở cấp tài khoản không về 0.
~~~

Với WebAuthn, chuyển phương thức nghĩa là phát hành **challenge mật mã riêng** cùng RP ID/origin và yêu cầu user verification phù hợp. Không nên coi một assertion WebAuthn như một OTP mang theo để xác minh ở mọi flow khác.

### 7.3. Chuyển phương thức khác thêm phương thức mới

- **Switch method:** chọn **authenticator đã đăng ký** để hoàn tất một lần xác thực đang chờ.
- **Enroll method:** liên kết một authenticator **mới** với tài khoản.
- **Recover account:** khôi phục khi không còn authenticator đủ mức.

Nếu kẻ tấn công chỉ biết password mà có thể nhấn “Không dùng SMS nữa” rồi **đăng ký số của mình**, đó là đường chiếm tài khoản. Luồng enrollment/recovery phải giữ yêu cầu xác thực riêng, không được lẫn vào nút switch trong login.

### 7.4. Không chuyển từ phishing-resistant sang OTP nhập tay khi policy cấm

Một hành động quản trị có thể yêu cầu **phishing-resistant authentication**. Nếu khóa FIDO2 hỏng, không nên cho tự chuyển sang TOTP/SMS chỉ vì chúng là “MFA thứ hai”. TOTP/SMS có thể phù hợp ở một số mức bảo đảm, nhưng **không chống phishing** trước tấn công chuyển tiếp thời gian thực.

Phương thức thay thế phải đáp ứng **chính sách của hành động**, không chỉ có nhãn “MFA enabled”.

## 8. Nhiều tab, nhiều thiết bị và nhiều lần đăng nhập đồng thời

Không thể giả định một tài khoản chỉ có **một** yêu cầu xác thực tại một thời điểm. Người dùng có thể:

- Mở đăng nhập trên laptop và điện thoại.
- Nhấn Back/Refresh ở trang OTP.
- Dùng hai tab chia sẻ cookie trước đăng nhập.
- Bị một bên khác cố đăng nhập trái phép trong lúc mình đang thao tác.
- Nhận SMS từ các flow khác nhau của chính tài khoản đó.

### 8.1. Phương án quản lý flow song song

Có hai hướng phổ biến:

| Chính sách | Lợi ích | Rủi ro và điều kiện |
|---|---|---|
| **Chỉ một flow đang hoạt động cho mỗi tài khoản** | Đơn giản hơn; lần mới hủy lần cũ | Kẻ tấn công có thể làm gián đoạn đăng nhập hợp lệ bằng cách mở flow mới; trải nghiệm đa thiết bị kém |
| **Cho phép nhiều flow nhưng tách ngữ cảnh** | Hỗ trợ nhiều thiết bị/tab; tránh flow này ghi đè flow kia | Phải ràng buộc đúng challenge/flow, duy trì ngân sách thử sai **chung**, giới hạn active flows, chống replay toàn tài khoản |

Không có giải pháp duy nhất cho mọi dịch vụ. Với hệ thống lớn, cho nhiều flow **có giới hạn** cùng trạng thái và thử sai độc lập về định danh, nhưng **chung ngân sách theo tài khoản/authenticator**, thường cân bằng hơn. Cần xem rủi ro gây từ chối dịch vụ nếu một người có thể chủ động hủy flow của người khác.

### 8.2. Cùng tài khoản, hai SMS khác nhau

Ví dụ:

~~~text
10:00 Flow A (laptop) -> Challenge A1 -> mã 245801
10:01 Flow B (điện thoại) -> Challenge B1 -> mã 739164

Người dùng nhập 245801 vào giao diện Flow B.
Kết quả bắt buộc: không hoàn tất Flow B.

Người dùng nhập 245801 vào Flow A trước hạn, chưa sử dụng.
Kết quả: có thể thành công nếu mọi điều kiện còn hợp lệ.
~~~

Các mã trên là **dữ liệu giả minh họa**.

Verifier phải xác minh mã đối với **đúng challenge và flow**, không chỉ tra xem có bất kỳ OTP chưa hết hạn nào của tài khoản khớp không. Điều này đặc biệt quan trọng khi có nhiều mã OOB cùng lúc.

### 8.3. Cùng tài khoản, một mã TOTP hiện tại

Khác với SMS, hai flow A và B có thể hỏi **cùng một ứng dụng TOTP trong cùng 30 giây**, và người dùng nhìn thấy **một mã giống nhau**. TOTP không tự có riêng mã A và mã B.

Để đáp ứng yêu cầu chỉ chấp nhận OTP một lần khi còn hiệu lực:

- Verifier quản lý trạng thái **mã/nonce TOTP đã chấp nhận** ở phạm vi authenticator/tài khoản, không chỉ ở từng flow.
- Nếu flow A chấp nhận mã trước, flow B **không thể chấp nhận lại cùng OTP** trong thời hạn.
- Người dùng ở B cần mã TOTP mới khi bước thời gian thay đổi, hoặc dùng phương thức khác; phải hiển thị thông điệp không làm lộ tài khoản/chi tiết nhạy cảm.
- Việc chuyển tab, bấm resend hay thay flow không được xóa lịch sử sử dụng OTP.

**Không nên “sửa” sự bất tiện này bằng cách cho một mã TOTP hoàn tất vô hạn các flow**, vì đó là lỗi replay. Hệ thống cũng không thể ngụ ý TOTP có tính ràng buộc giao dịch mà thuật toán vốn không cung cấp.

### 8.4. Hai máy chủ nhận cùng một mã đúng cùng lúc

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant V as Verifier
    participant DB as State store
    A->>V: Verify cùng challenge, mã M
    B->>V: Verify cùng challenge, mã M
    V->>DB: A: Kiểm tra + claim atomically
    V->>DB: B: Kiểm tra + claim atomically
    DB-->>V: Một request claim thành công
    DB-->>V: Request kia thấy already consumed
    V-->>A: Thành công hoặc từ chối theo kết quả claim
    V-->>B: Kết quả bổ sung không tạo lần thành công thứ hai
~~~

Trong triển khai thật, mỗi request có thể được xử lý bởi **hai instance verifier khác nhau**. Nếu mỗi instance lưu cờ `used = false` ở bộ nhớ riêng, chúng có thể cùng nhận mã. Cần một cơ chế **so sánh và cập nhật nguyên tử** (compare-and-set/transaction/conditional write với bảo đảm nhất quán phù hợp) trên trạng thái dùng chung.

**Không đủ** nếu quy trình là “đọc used=false → so OTP → cập nhật used=true” mà không có bảo vệ đồng thời. Cả hai request có thể đọc cùng giá trị cũ trước khi bất kỳ request nào ghi mới.

## 9. “Một lần” ở hai cấp: xác thực và thực thi giao dịch

### 9.1. Chống dùng lại bằng chứng xác thực

Một OTP đã chấp nhận không được dùng lại khi còn hợp lệ. Verifier phải xác định trạng thái của **mã và authenticator**, kể cả trường hợp hai flow hợp lệ cùng lúc.

### 9.2. Chống thực thi cùng hành động hai lần

Giả sử người dùng xác thực thành công để phê duyệt **một** yêu cầu đổi thông tin. Ngay sau đó, trình duyệt gửi cùng yêu cầu hoàn tất hai lần do mạng chập chờn.

Nếu dịch vụ thực hiện hành động **hai lần**, đó là lỗi ở **lớp nghiệp vụ**, dù OTP chỉ được xác minh một lần. Cần:

- **Operation ID** và trạng thái phía server.
- **Idempotency key** được ràng buộc với user/operation và payload hợp lệ.
- Chỉ chấp nhận **một lần chuyển trạng thái được phê duyệt → thực thi**.
- Nếu gọi hệ thống bên ngoài, cần idempotency hoặc đối soát **kết quả đã thực hiện**; không hứa “exactly once” tuyệt đối khi mạng ngoài có thể retry.
- Không sử dụng lại bằng chứng của operation X để cấp phép operation Y.

### 9.3. Phân biệt ba loại “một lần”

| Một lần ở đâu? | Ví dụ | Nếu thiếu kiểm soát |
|---|---|---|
| **OTP/challenge** | Mã SMS M được chấp nhận đúng một lần | Replay xác thực |
| **Authentication flow** | Flow A phát hành một quyết định thành công | Hai phiên hoặc hai lần step-up do retry |
| **Business operation** | Giao dịch X được thực hiện tối đa một lần | Chuyển tiền/đổi quyền/tạo tài nguyên trùng |

**Không dùng một cờ `otp_verified=true` toàn cục cho cả ba lớp.** Cần xác định nó chứng minh điều gì, áp dụng cho flow nào, AAL nào và có cho phép hành động đang chờ hay không.

## 10. Step-up và xác nhận nhiều giao dịch nhạy cảm song song

Một ứng dụng có thể yêu cầu xác thực bổ sung khi người dùng:

- Đổi số điện thoại dùng làm MFA.
- Thêm khóa bảo mật mới.
- Duyệt giao dịch giá trị cao.
- Chuyển quyền quản trị.
- Đổi người nhận tiền hoặc thay điều khoản hợp đồng.

**Xác thực lại người dùng** và **phê duyệt đúng nội dung giao dịch** là hai khái niệm khác nhau. Không tự coi mã TOTP chung của tài khoản là chữ ký cho một số tiền/người nhận cụ thể.

### 10.1. Chặn nhầm ngữ cảnh giữa hai thao tác

~~~text
Operation X: Chuyển 2.000.000 VND tới người nhận A.
Operation Y: Chuyển 20.000.000 VND tới người nhận B.

Sai:
  - User hoàn tất MFA ở X.
  - Server ghi "mfa_ok" trong session.
  - Y lập tức dùng cờ ấy để thực hiện mà không xét chính sách của Y.

Đúng:
  - Từng operation có ID, nội dung/phiên bản và chính sách riêng.
  - Step-up có scope và thời hạn được xác định.
  - Giao dịch Y được đánh giá riêng; nếu cần phê duyệt đúng nội dung,
    bằng chứng Y phải được gắn với chính nội dung Y.
  - Server tái kiểm tra authorization và dữ liệu Y ở thời điểm thực thi.
~~~

Nếu chính sách cho phép dùng một sự kiện xác thực gần đây để truy cập một **nhóm hành động** cùng mức rủi ro, cần ghi rõ phạm vi, thời hạn và mức AAL; đó vẫn **không** phải bằng chứng người dùng đã phê duyệt mọi giao dịch riêng lẻ.

### 10.2. Ràng buộc phê duyệt với nội dung thực sự

Với giao dịch cần **transaction authorization**:

1. Server tạo bản dữ liệu giao dịch **không thể bị âm thầm thay đổi**: người nhận, số tiền, mục đích, phiên bản, tài khoản.
2. Người dùng xem và xác nhận **chính những trường có ý nghĩa**.
3. Server chọn phương thức phê duyệt theo chính sách rủi ro.
4. Chứng cứ phê duyệt được **ràng buộc mật mã hoặc ràng buộc mạnh theo thiết kế** với operation ID và chi tiết giao dịch, tùy mức bảo đảm mục tiêu.
5. Tại thời điểm thực thi, server đối chiếu **đúng phiên bản giao dịch đã phê duyệt**, quyền và hạn sử dụng.
6. Giao dịch chuyển sang trạng thái thực thi theo cơ chế không cho hoàn tất trùng.

**Một SMS có câu “Bạn đang chuyển 2.000.000 VND” nhưng người dùng chỉ nhập một OTP chung không tự tạo ràng buộc mật mã với số tiền.** Nó có thể giúp người dùng nhận biết sai khác, nhưng muốn chống tráo nội dung đáng tin hơn cần giao thức/thiết kế phê duyệt giao dịch phù hợp.

### 10.3. Không dùng kết quả phê duyệt một request cho request khác

Nếu hai operation cùng lúc đang chờ phê duyệt:

| Trường hợp | Xử lý đúng |
|---|---|
| OTP/challenge của X được gửi trong luồng Y | Không chấp nhận như phê duyệt Y |
| X đã phê duyệt, Y chưa | Chỉ X được tiếp tục, nếu đủ mọi điều kiện |
| X đổi số tiền sau khi phê duyệt | Hủy/đánh giá lại phê duyệt theo phiên bản mới |
| X bị submit hai lần | Không thực thi hai lần do retry |
| Phê duyệt đến sau khi X bị hủy | Không tái kích hoạt X |
| Trình duyệt hiện màn hình X nhưng server trả dữ liệu Y | Coi là mismatch; không gắn approval sai operation |
| Người dùng đăng nhập trên điện thoại nhưng duyệt giao dịch trên laptop | Ràng buộc đúng danh tính, operation và bằng chứng hợp lệ giữa hai thiết bị |

## 11. An toàn khi chuyển phương thức giữa các giao dịch

Đổi từ SMS sang passkey trong một luồng đăng nhập có thể là **nâng sức mạnh xác thực**. Nhưng với một giao dịch đang chờ, nếu người dùng đổi phương thức thì:

- **Operation ID và payload/version phải giữ nguyên** nếu vẫn muốn tiếp tục cùng giao dịch.
- Nếu payload đã đổi, hệ thống phải yêu cầu phê duyệt lại theo chính sách.
- Thử thách cũ cần được hủy/khóa hợp lý; callback push đến muộn **không** hoàn tất giao dịch đã chuyển sang cơ chế khác.
- Phương thức mới phải đạt **chính sách của thao tác**, không chỉ chính sách đăng nhập chung.
- Không cấp thêm quyền khi chuyển; authorization vẫn là kiểm tra độc lập.
- Người dùng cần thấy rõ phương thức đang dùng và **hành động** đang được phê duyệt.

### 11.1. Ví dụ chuyển từ push sang WebAuthn

~~~text
Flow S yêu cầu xác thực chống phishing cho thao tác quản trị:
  - Push thông thường P1 đang chờ phê duyệt.
  - Người dùng chọn khóa bảo mật WebAuthn đã đăng ký.
  - Server kiểm tra policy và vô hiệu/chấm dứt P1 cho flow S.
  - Server phát hành challenge WebAuthn W1, ràng buộc RP ID/origin.
  - Server chỉ chấp nhận assertion hợp lệ, đủ UP/UV và AAL mục tiêu.
  - Nếu P1 được duyệt muộn: trạng thái cũ không thể cấp quyền cho S.
~~~

**Không phải mọi push notification đều chống phishing.** Sự có mặt của number matching hoặc hộp thoại “Approve” có thể giảm lừa người dùng, nhưng không tự đạt yêu cầu ràng buộc verifier của các giao thức mật mã chống phishing.

## 12. Tổ chức kiểm soát thử sai và ngăn lạm dụng

Một lỗi phổ biến là ghi bộ đếm **chỉ trên challenge hiện tại**, rồi xóa khi resend/switch. Kẻ tấn công có thể yêu cầu mã mới liên tục để thử lại từ đầu.

### 12.1. Giới hạn theo nhiều lớp

| Lớp kiểm soát | Mục tiêu | Lưu ý |
|---|---|---|
| **Theo tài khoản** | Hạn chế tổng số lần đoán mã xuyên flow/method/device | Trọng tâm yêu cầu NIST với mã ngắn |
| **Theo authenticator** | Phát hiện một phương thức bị lạm dụng liên tục | Quan trọng khi một tài khoản có nhiều yếu tố |
| **Theo flow/challenge** | Chặn thử dồn vào một yêu cầu | Không thay thế lớp theo tài khoản |
| **Theo số/địa chỉ đích gửi tin** | Giảm SMS bombing/voice abuse | Không tiết lộ số/định danh đầy đủ |
| **Theo IP/thiết bị/rủi ro** | Giảm bot phân tán, phát hiện hành vi lạ | Không dùng IP là khóa duy nhất vì NAT và mạng di động |
| **Số active flows** | Chống mở vô hạn challenge | Cần tránh kẻ tấn công làm khóa flow hợp lệ quá dễ |
| **Chi phí/provider quota** | Giới hạn thiệt hại vận hành | Không được đánh đổi bằng việc bỏ MFA |

Throttling có thể gồm cooldown, backoff, tạm hoãn, giới hạn theo cửa sổ hoặc bước xác minh bổ sung đã được phê duyệt. Chính sách phải cân bằng để tránh kẻ xấu cố tình khóa tài khoản của người dùng thật.

### 12.2. Quy tắc “không reset” trong ba hành động

~~~text
Đã nhập sai 4 lần vào các mã OOB cho tài khoản A.

- Resend C1 -> C2: failed_attempt_count vẫn phản ánh 4 lần.
- Switch SMS -> push: không xóa lịch sử thử sai tài khoản.
- Mở tab khác tạo Flow B: không có ngân sách đoán mã mới vô hạn.

Chỉ quá trình reset/giải khóa theo chính sách được phép mới làm thay đổi
trạng thái giới hạn; không phải nút điều hướng trong giao diện.
~~~

Không cố công bố “còn đúng 2 lần thử” cho mọi hệ thống; việc hiển thị chi tiết giới hạn cũng có thể giúp kẻ tấn công điều chỉnh chiến thuật. Có thể dùng thông báo dễ hiểu mà không tiết lộ cấu hình phòng thủ chính xác.

## 13. Xử lý sự kiện bất đồng bộ và nhất quán dữ liệu

SMS gateway, voice provider, push gateway, IdP và các verifier có thể phản hồi trễ hoặc không theo thứ tự. **Sự kiện giao hàng** và **sự kiện xác thực** phải có danh tính riêng.

### 13.1. Tin đến trễ không được kích hoạt mã cũ

Ví dụ:

~~~text
10:00:00  Tạo challenge C1, gửi mã M1
10:00:05  Người dùng nhấn resend, tạo C2, vô hiệu C1
10:00:08  SMS M2 tới người dùng
10:00:25  SMS M1 tới người dùng vì nhà mạng trễ
10:00:30  Delivery callback "M1 delivered" đến server

Đúng:
  - Callback M1 cập nhật telemetry của lần gửi tương ứng (nếu cần).
  - Không thay C1 từ invalidated -> active.
  - Không cấp quyền xác thực vì trạng thái "delivered".
~~~

### 13.2. Retry từ trình duyệt và webhook từ provider

- **Browser retry:** dùng khóa idempotency và trạng thái flow để tránh sinh thêm mã hoặc hoàn tất hai lần.
- **SMS callback:** xác thực webhook/provider nếu nhận, xem đó là trạng thái gửi chứ không phải chứng minh nhận mã.
- **Push approval callback:** xác minh nguồn, chữ ký/credential hoặc kênh theo giao thức; kiểm tra challenge còn đang hoạt động, đúng account/flow, chưa dùng và còn hạn.
- **Provider gửi sự kiện trùng:** xử lý idempotent, không cho nâng trạng thái đã đóng.
- **Hàng đợi xử lý trễ:** task hậu trường không tự gia hạn mã hay mở lại giao dịch đã hết hạn.
- **Lỗi giữa tiêu thụ OTP và cấp phiên:** cần cơ chế xác định kết quả nhất quán khi retry; không được bỏ yêu cầu OTP hoặc sinh thêm phiên tùy ý.

### 13.3. Quy tắc update phiên bản

Một chiến lược thiết kế là gắn **generation/version** với flow/challenge. Mỗi lần resend, switch hoặc cancel tăng phiên bản, và mọi callback/verify phải khớp phiên bản **hiện tại và hợp lệ**. Các sự kiện cũ có thể được lưu phục vụ audit nhưng không được đảo ngược trạng thái.

**Version không thay thế bảo vệ mật mã và xác thực caller.** Nó là biện pháp điều phối để tránh các request cập nhật sai thứ tự.

## 14. Trải nghiệm người dùng: thông báo rõ nhưng không mở đường vòng

Giao diện tốt giúp người dùng không gửi mã liên tục và không nhập nhầm mã từ một phiên khác.

### 14.1. Nội dung nên hiển thị

| Tình huống | Cách diễn đạt phù hợp |
|---|---|
| Đang gửi SMS | “Chúng tôi đang gửi mã tới số đã đăng ký. Có thể mất ít phút.” |
| Cooldown chưa hết | “Bạn có thể yêu cầu gửi lại sau khoảng thời gian hiển thị.” |
| Đã resend theo chính sách mã mới | “Chỉ mã mới nhất còn hiệu lực cho lượt này.” |
| Mã sai/hết hạn | “Mã không hợp lệ hoặc đã hết hạn. Kiểm tra lượt xác thực đang mở.” |
| Mã đã dùng hoặc flow cũ | “Lượt xác thực này không còn hiệu lực. Hãy bắt đầu lại nếu cần.” |
| Chuyển phương thức | “Bạn đang dùng [tên phương thức] đã đăng ký. Yêu cầu trước đó đã được hủy.” |
| Hai tab đang chờ | “Bạn có nhiều yêu cầu đang mở; hãy xác nhận đúng yêu cầu trên thiết bị hiện tại.” |
| Phê duyệt giao dịch | “Hãy kiểm tra người nhận, số tiền và nội dung trước khi xác nhận.” |
| Không còn authenticator | “Sử dụng phương thức dự phòng đã đăng ký hoặc quy trình khôi phục tài khoản.” |

Thông báo cần ngăn lộ **tài khoản có tồn tại hay không, số điện thoại đầy đủ, OTP và cấu hình kiểm soát**, nhất là với người chưa chứng minh quyền truy cập. Các bản ghi hỗ trợ chỉ giữ thông tin cần thiết, không ghi nguyên mã.

### 14.2. Thiết kế cho khả năng tiếp cận

Người dùng có thể nhận SMS chậm, không có sóng, không thể nghe voice OTP, không sử dụng smartphone hoặc cần thời gian nhập mã lâu hơn. Giải pháp nên bao gồm **authenticator thay thế đủ chính sách**, hiển thị thời gian rõ, hỗ trợ công cụ trợ năng và recovery phù hợp.

**Không giải quyết accessibility bằng cách mặc định bỏ qua MFA** hoặc kéo dài mã vô hạn. Thiết kế an toàn cần tính toán cả khả năng sử dụng và giới hạn rủi ro.

## 15. Ma trận kiểm thử: gửi lại, chuyển phương thức, nhiều flow

Tất cả trường hợp dưới đây cần thực hiện với **tài khoản/thiết bị/thông điệp giả trong môi trường được cho phép**. Không thử brute force hay flood SMS lên số thật.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Mã OOB hợp lệ, đúng flow/challenge và chưa dùng | Chấp nhận một lần, cập nhật trạng thái |
| T02 | Gửi lại mã đã được chấp nhận | Không được sử dụng mã cũ thêm lần nữa |
| T03 | Resend theo chính sách tạo mã mới | Mã cũ bị vô hiệu, mã mới có hạn độc lập theo policy |
| T04 | SMS cũ đến sau SMS mới | Mã cũ không được xác minh thành công |
| T05 | Nhấn resend liên tục nhanh hơn cooldown | Không phát hành vô hạn mã/SMS |
| T06 | Đã nhập sai nhiều lần rồi resend | **Không reset** failed attempts |
| T07 | Retry cùng resend request do mạng lỗi | Không tạo hàng loạt challenge mới |
| T08 | Resend callback bị giao lại hai lần | Không tái kích hoạt mã cũ hoặc phát hành hai phiên |
| T09 | Switch SMS → TOTP đã đăng ký | Chỉ flow được phép chuyển, vẫn giữ chính sách/AAL |
| T10 | Switch rồi nộp mã SMS của challenge cũ | Không thể hoàn tất flow đã chuyển |
| T11 | Switch qua lại nhiều lần | Giới hạn abuse; ngân sách thử sai tài khoản không reset |
| T12 | Chuyển sang phương thức chưa đăng ký | Không cho tự thêm nó trong luồng login chưa xác thực |
| T13 | Policy yêu cầu phishing-resistant, switch sang SMS/TOTP | Từ chối nếu không đáp ứng policy |
| T14 | Hai flow A/B có mã OOB khác nhau, nhập mã A ở B | **Không** hoàn tất B |
| T15 | Hai flow A/B dùng cùng TOTP trong một bước | OTP đã chấp nhận ở A không được dùng lại ở B |
| T16 | Hai verify request cùng mã đến hai verifier instances | Tối đa một phép tiêu thụ OTP thành công |
| T17 | Một flow bị hủy, callback push đến muộn | Callback không thể mở lại flow |
| T18 | Challenge hết hạn nhưng message delivered | Không cấp phép do delivery status |
| T19 | Flow đã hoàn tất, trình duyệt retry verify | Không tạo thêm một quyết định MFA/phiên trái ý |
| T20 | Hai tab cùng cookie nhưng hai auth attempts | Dữ liệu/challenge không bị ghi đè hoặc lẫn nhau |
| T21 | Flow A xác thực thành công, flow B thất bại | B không tự được công nhận thành công |
| T22 | AAL1 thành công, giao dịch đòi AAL2 | Vẫn phải step-up phù hợp |
| T23 | OTP cho operation X được thử cho operation Y | Không được dùng làm phê duyệt của Y |
| T24 | Operation X bị sửa nội dung sau khi phê duyệt | Yêu cầu đánh giá/phê duyệt lại |
| T25 | Request hoàn tất một giao dịch được gửi hai lần | Không thực thi hai lần do retry |
| T26 | Session hết hạn trong lúc challenge còn chờ | Không phát quyền ngoài thời hạn chính sách |
| T27 | Cùng tài khoản thử sai qua nhiều IP/thiết bị | Giới hạn cấp tài khoản vẫn có hiệu lực |
| T28 | Kênh gửi mã bị lỗi hoặc verifier timeout | Không tự đánh dấu xác thực thành công |
| T29 | Token/assertion không hợp lệ sau MFA | RP vẫn từ chối, không bỏ kiểm tra chữ ký/hạn |
| T30 | Log và ticket thử nghiệm | Không chứa OTP, seed, recovery code hoặc thông tin liên hệ thô |

### 15.1. Kiểm thử bất biến và race condition

Đặc biệt nên tạo **các lịch xử lý xen kẽ** trong test tích hợp:

~~~text
Race R1 — Duplicate verify:
  A đọc trạng thái C=active
  B đọc trạng thái C=active
  A yêu cầu tiêu thụ C
  B yêu cầu tiêu thụ C
  Mong đợi: chỉ một yêu cầu giành được quyền tiêu thụ.

Race R2 — Resend vs Verify:
  A yêu cầu phát mã mới C2
  B đồng thời xác minh mã cũ C1
  Mong đợi: quyết định được tuần tự hóa theo quy tắc đã định;
             không có trạng thái "cả hai đã thành công" trái policy.

Race R3 — Switch vs Push approval:
  A đổi push sang WebAuthn
  B nhận push approval của challenge cũ
  Mong đợi: callback cũ không hoàn tất flow đã chuyển.

Race R4 — Transaction approval vs Edit:
  A xác thực để cho phép operation X version 1
  B sửa X thành version 2 trước thực thi
  Mong đợi: version 1 approval không cấp quyền cho version 2.
~~~

**Mong đợi không phải mọi thứ diễn ra theo một thứ tự duy nhất**, mà là mọi thứ tự hợp lệ đều giữ bất biến bảo mật, có kết quả rõ và được ghi nhận.

## 16. Tình huống thực hành và câu hỏi tự đánh giá

### Tình huống A — Mã cũ đến trễ

Hệ thống gửi M1 lúc 09:00, người dùng bấm resend lúc 09:01 nhận M2. M2 đến trước, M1 đến sau. Giao diện nói “chỉ dùng mã mới nhất” nhưng verifier vẫn chấp nhận cả M1 và M2.

**Phân tích:** đây là lỗi **giao diện khác trạng thái phía server**. Chính sách cần xác định mã được phép, vô hiệu mã cũ khi phù hợp và bảo đảm callback giao hàng không tái kích hoạt M1.

### Tình huống B — Mỗi resend mở ra sáu cơ hội đoán mới

Một mã có sáu chữ số. Sau ba lần nhập sai, hệ thống cho phép gửi lại để có một mã mới và xóa bộ đếm thử sai.

**Phân tích:** kẻ tấn công có thể lặp lại resend để mở rộng tổng số lần đoán. Theo NIST, mã OOB mới **không reset bộ đếm xác thực thất bại**. Cần tổng hợp ngân sách theo tài khoản, ngoài các giới hạn theo flow.

### Tình huống C — Hai tab dùng cùng mã TOTP

Hai tab tạo hai flow khác nhau nhưng dùng cùng authenticator TOTP. Một mã đang hiển thị được nhập vào tab đầu tiên và thành công; tab thứ hai thử cùng mã rồi bị từ chối.

**Phân tích:** đó có thể là **hành vi đúng của single-use OTP**. Người dùng cần mã mới ở bước thời gian sau hoặc phương thức khác được phép. Không sửa bằng cách cho dùng lại mã trên từng flow độc lập.

### Tình huống D — Chuyển phương thức giữa chừng

Người dùng mở đăng nhập bằng SMS, đổi sang passkey rồi đóng trình duyệt. Một push notification cũ được phê duyệt sau đó và backend tạo phiên đăng nhập dù flow đã hủy.

**Phân tích:** callback không được kiểm tra **flow/challenge state và generation**, hoặc không thực hiện kiểm tra nguyên tử khi hoàn tất. Phải từ chối các sự kiện cũ; không đủ chỉ đổi nút đang hiển thị.

### Tình huống E — Đã MFA, nhưng phê duyệt nhầm giao dịch

Người dùng thực hiện MFA cho giao dịch X với số tiền nhỏ. Một lỗi đồng thời thay đổi người nhận trước lúc thực thi; server thấy session có `mfa_verified` và thực hiện nội dung mới.

**Phân tích:** xác thực danh tính không chứng minh phê duyệt nội dung giao dịch. Cần kiểm tra **version/chi tiết giao dịch**, xác nhận lại khi đổi payload và ràng buộc phê duyệt với operation theo mức rủi ro.

### Bài tập thiết kế

Một dịch vụ thương mại có SMS OTP, TOTP và WebAuthn. Hãy lập thiết kế cho các tình huống đăng nhập trên hai thiết bị, resend liên tiếp, chuyển sang passkey, và step-up khi thay tài khoản thanh toán.

1. Nêu rõ đối tượng `flow_id`, `challenge_id`, `authenticator_id`, `operation_id` và trạng thái tương ứng.
2. Chọn chính sách resend OOB (cùng mã hoặc mã mới), lý giải expiry và xử lý SMS đến trễ.
3. Vẽ state machine có resend/switch/cancel/verified/expired/locked.
4. Thiết kế giới hạn gửi mã và giới hạn thử mã **không reset qua resend/switch**.
5. Giải thích vì sao TOTP không tự tạo secret/challenge riêng theo mỗi tab.
6. Đề xuất cách bảo vệ tính nguyên tử khi hai verifier cùng thấy một mã đúng.
7. Mô tả cách xử lý push callback sau khi người dùng đổi phương thức.
8. Thiết kế quy tắc không hạ từ WebAuthn xuống OTP nhập tay nếu hành động bắt buộc chống phishing.
9. Tách bằng chứng xác thực, kết quả authorization và bằng chứng phê duyệt **đúng nội dung giao dịch**.
10. Viết test cho hai lần submit giao dịch X nhưng kết quả nghiệp vụ chỉ thực hiện một lần.
11. Kiểm tra khả năng tiếp cận và thông báo đủ rõ khi mã mới đến sau mã cũ.
12. Đưa ra kế hoạch audit và ứng phó khi thấy mã OTP bị sử dụng lại hoặc có dấu hiệu bị chuyển tiếp.

**Tiêu chí đạt:** thiết kế không có đường “resend = reset attempts”, “switch = bỏ chính sách”, “TOTP = dùng lại theo tab” hoặc “MFA của X = phê duyệt Y”. Người học phải chứng minh được cả **single-use**, **đúng ngữ cảnh**, **tính nguyên tử**, **mức bảo đảm thực tế** và **quyền thực thi giao dịch**.

## 17. Tổng kết và tài liệu tham khảo

**Gửi lại mã, chuyển phương thức và xử lý nhiều yêu cầu đồng thời là bài toán quản lý trạng thái tin cậy.** Mã có thể đúng về mặt thuật toán nhưng vẫn tạo lỗ hổng nếu verifier chấp nhận nó ở sai flow, dùng lại nhiều lần, reset giới hạn đoán thử hoặc cho callback cũ hoàn tất một giao dịch mới.

Bốn quy tắc thực dụng:

1. **Resend có giới hạn và có nghĩa rõ:** mã nào còn hiệu lực được quyết định ở server; gửi lại không reset failed attempts.
2. **Chuyển phương thức không hạ yêu cầu:** chỉ dùng authenticator đã liên kết, đúng AAL/chính sách; hủy hoặc vô hiệu yêu cầu cũ.
3. **Chống race ở đúng phạm vi:** mỗi mã OTP chỉ được chấp nhận một lần; mỗi flow hoàn tất một lần; mỗi operation được thực thi đúng một lần về mặt nghiệp vụ khi đã phê duyệt.
4. **Không nhầm xác thực với phê duyệt giao dịch:** giao dịch nhạy cảm phải giữ đúng người nhận, số tiền, phiên bản, thời hạn và quyền truy cập ở thời điểm thực thi.

**Tài liệu chính thức và nguồn chuyên môn:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB, single-use, giới hạn thử, quy tắc phát mã mới, phishing resistance.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL, yêu cầu MFA và các lựa chọn chống phishing.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): reauthentication và giới hạn phiên.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): throttling, reauthentication, quản lý trạng thái xác thực.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn và đổi yếu tố, recovery, chính sách MFA.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc thông tin giao dịch, bảo vệ thứ tự thao tác, chống TOCTOU và thực thi trái phép.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): công thức TOTP, khoảng thời gian và bù sai lệch đồng hồ.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): cơ chế HOTP theo bộ đếm và đồng bộ trạng thái.

