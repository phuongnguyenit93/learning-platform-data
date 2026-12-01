# Ghi vết, giới hạn tần suất và chống lạm dụng gây khóa tài khoản

## 1. Vì sao khôi phục tài khoản vừa cần bảo vệ vừa cần duy trì khả năng truy cập?

Một người dùng mất điện thoại chứa ứng dụng MFA, nên mở chức năng **Khôi phục quyền truy cập**. Hệ thống gửi mã xác minh và cho phép người đó đăng ký authenticator mới. Đây là luồng thiết yếu; nếu bảo vệ yếu, kẻ gian có thể dùng nó để **đi vòng qua MFA**. Nếu bảo vệ quá cứng, chỉ cần người khác nhập sai mã hoặc yêu cầu gửi mã liên tục cho tài khoản nạn nhân là nạn nhân bị **khóa ngoài**.

Ba mục tiêu phải được đáp ứng **đồng thời**:

1. **Ghi vết (audit):** đủ bằng chứng để biết ai yêu cầu, chuyện gì xảy ra, các kiểm tra nào được thực hiện và ai phê duyệt thay yếu tố.
2. **Giới hạn tần suất (rate limiting/throttling):** chống đoán recovery code, spam gửi mã, tự động hóa hàng loạt và lạm dụng hỗ trợ.
3. **Chống lạm dụng gây khóa tài khoản (anti-lockout/anti-DoS):** không để hành động **chưa được xác minh của người ngoài** dễ dàng làm chủ tài khoản mất khả năng đăng nhập hoặc phải khôi phục thêm lần nữa.

Bài nằm trong chương **Khôi phục quyền truy cập**, thuộc module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **bảo mật chung**, độc lập với ngôn ngữ lập trình và nhà cung cấp sản phẩm.

> **Nguyên tắc xuyên suốt:** “Chặn kẻ đoán mã” và “tránh kẻ gây khóa nạn nhân” không đối lập. Hạn chế phải được đặt **đúng đối tượng**: request, mã, authenticator, tài khoản, nguồn và quy trình hỗ trợ; không đánh đồng **yêu cầu khôi phục chưa chứng minh danh tính** với **hành động có quyền quản trị tài khoản**.

## 2. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **recovery request**, **identity verification**, **recovery proof**, **authenticator re-binding**, **account lockout** và **session revocation**.
- Nêu những sự kiện phải ghi vết ở từng giai đoạn và thiết kế log **không chứa bí mật**.
- Xây dựng rate limiting nhiều lớp cho **gửi mã, nhập mã, thử recovery code, đổi kênh liên hệ và helpdesk**.
- Phân tích việc đếm sai theo IP đơn lẻ, reset bộ đếm khi gửi mã mới hoặc giới hạn chỉ ở frontend.
- Thiết kế phản ứng giảm bot nhưng không tạo cơ chế khóa vô hạn theo ý kẻ tấn công.
- Giữ thông báo phản hồi trung tính để hạn chế **dò tài khoản tồn tại (account enumeration)**.
- Phân biệt chống **account takeover** với chống **denial of service** trong chức năng recovery.
- Kiểm tra tính nguyên tử, thời hạn và một lần dùng của recovery token/code.
- Thiết kế cảnh báo độc lập, xử lý sự cố, thử nghiệm và tiêu chí nghiệm thu.

## 3. Khái niệm và ranh giới của một luồng recovery

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **Account recovery** | Khôi phục khi người dùng mất quyền kiểm soát authenticator cần thiết để xác thực ở mức mong muốn | Mất cả điện thoại TOTP và khóa bảo mật dự phòng |
| **Recovery request** | Một đề nghị khôi phục được khởi tạo | Nhập email và bấm “Không thể đăng nhập” |
| **Recovery proof** | Bằng chứng theo quy trình đã định | Saved recovery code, issued code, recovery contact hoặc chứng minh lại danh tính |
| **Rate limit** | Giới hạn số thao tác trong cửa sổ thời gian hoặc theo trạng thái | Chỉ gửi một số lượng mã nhất định theo tài khoản/kênh |
| **Throttling/backoff** | Tăng thời gian chờ hoặc giảm tốc độ khi có rủi ro | Chờ lâu hơn sau nhiều lần xác minh thất bại |
| **Lockout** | Tạm hoặc lâu dài không cho một loại truy cập/thao tác | Ngừng chấp nhận một authenticator do vượt ngưỡng |
| **Audit log** | Dấu vết sự kiện phục vụ kiểm tra và điều tra | Sự kiện “recovery code invalid”, không lưu mã đã nhập |
| **Authenticator binding** | Gắn yếu tố mới với đúng tài khoản sau khi phục hồi | Đăng ký passkey mới và xác nhận credential |
| **Session revocation** | Thu hồi quyền sử dụng phiên/token hiện có | Đăng xuất phiên lạ sau nghi chiếm tài khoản |

**Không phải mọi thao tác “quên mật khẩu” là account recovery theo định nghĩa NIST.** Nếu người dùng vẫn có thể xác thực bằng authenticator khác và chỉ thay mật khẩu, đó có thể là **gắn authenticator mới**. Account recovery khi không còn các authenticator cần thiết có yêu cầu riêng về chứng cứ và thông báo.

**Đừng gộp mật khẩu, mã khôi phục, số điện thoại và recovery contact** vào một biến “đã xác minh” không rõ mức độ tin cậy: bằng chứng khác nhau có khả năng bị tấn công và mức bảo đảm khác nhau.

## 4. Mô hình đe dọa theo từng điểm vào

| Đường bị lạm dụng | Mục tiêu của kẻ gian | Tác động có thể xảy ra | Điểm kiểm soát |
|---|---|---|---|
| **Bắt đầu khôi phục** | Thử danh sách email hoặc gây spam thông báo | Lộ tài khoản có tồn tại; quấy rối | Phản hồi trung tính, giới hạn yêu cầu, chống bot |
| **Gửi lại mã** | Làm tràn SMS/email hoặc cấp thêm lượt đoán | Tốn chi phí, nạn nhân bỏ lỡ mã thật | Hạn mức issuance, giữ bộ đếm verify |
| **Nhập mã xác minh** | Đoán OTP ngắn hoặc token | Chiếm quyền đổi yếu tố | Giới hạn theo account + challenge + nguồn; tiêu thụ một lần |
| **Thử saved recovery codes** | Dò mã dự phòng | Bypass MFA | Sinh mã đủ mạnh, lưu được bảo vệ, throttling và invalidation |
| **Đổi địa chỉ nhận mã** | Gắn email/số của kẻ gian | Khôi phục tới kênh không đáng tin | Xác minh quyền đổi địa chỉ, xác minh kênh mới |
| **Liên hệ helpdesk** | Giả mạo người dùng, yêu cầu hỗ trợ bỏ qua MFA | Gắn authenticator trái phép | Identity proofing, quyền nhân viên, phê duyệt, audit |
| **Khai thác giới hạn sai** | Cố ý nhập sai mã để khóa chủ tài khoản | DoS tài khoản mục tiêu | Tách khóa challenge khỏi khóa tài khoản, backoff có giới hạn |
| **Phát lại recovery token** | Dùng mã đã thành công lần nữa | Gắn nhiều thiết bị/phiên trái phép | Một lần dùng, cập nhật trạng thái nguyên tử |
| **Lợi dụng phiên cũ** | Tiếp tục truy cập sau khi recovery | Giữ quyền truy cập dù yếu tố đã thay | Kiểm kê phiên, refresh/API tokens và chính sách thu hồi |

**Hai dạng rủi ro khác nhau:** *account takeover* là kẻ gian chiếm quyền; *account lockout DoS* là kẻ gian ngăn người hợp lệ truy cập. Một biện pháp chống takeover có thể tạo DoS nếu áp dụng không đúng đối tượng.

## 5. Luồng recovery đáng tin cậy và chỗ cần ghi vết

~~~mermaid
flowchart TD
    A["Nhận yêu cầu khôi phục"] --> B["Tạo request ID + ghi sự kiện"]
    B --> C["Giới hạn yêu cầu và kênh gửi mã"]
    C --> D{"Có được tiếp tục?"}
    D -- Không --> E["Thông báo trung tính / backoff<br/>ghi reason và trạng thái"]
    D -- Có --> F["Yêu cầu bằng chứng recovery<br/>theo mức bảo đảm"]
    F --> G{"Bằng chứng đúng, còn hạn,<br/>chưa dùng, đủ điều kiện?"}
    G -- Không --> H["Ghi sai/throttled<br/>giới hạn đúng phạm vi"]
    G -- Có --> I["Xác minh chủ tài khoản<br/>và quyền gắn factor mới"]
    I --> J["Tạo authenticator mới pending"]
    J --> K{"Chứng minh kiểm soát<br/>factor mới?"}
    K -- Không --> L["Không kích hoạt; ghi thất bại"]
    K -- Có --> M["Kích hoạt nguyên tử<br/>thu hồi yếu tố bị ảnh hưởng"]
    M --> N["Kiểm tra phiên/token<br/>thông báo độc lập và audit"]
~~~

Trong trường hợp nghi tài khoản đã bị chiếm, **cô lập/thu hồi phiên đáng ngờ có thể thực hiện ngay**, không nhất thiết phải chờ hoàn tất các bước trong sơ đồ.

**Ranh giới tin cậy:** trình duyệt có thể gửi yêu cầu nhưng **không tự xác nhận danh tính**; nhà cung cấp email/SMS chỉ giao thông điệp; helpdesk có thể thực hiện bước được phân quyền nhưng **không tự tuyên bố kết quả đã đạt mức cao**; verifier/IdP quyết định kết quả sau khi kiểm tra bằng chứng và trạng thái tin cậy.

## 6. Ghi vết ở đâu: danh mục sự kiện tối thiểu

Một cuộc điều tra cần dựng lại được **diễn tiến**, kể cả khi có thất bại hoặc bị giới hạn, chứ không chỉ ghi “reset thành công”.

| Sự kiện | Khi nào ghi? | Mục tiêu điều tra |
|---|---|---|
| `recovery.requested` | Nhận yêu cầu hợp lệ về cú pháp | Ai/nguồn nào khởi tạo, có dấu spam không? |
| `recovery.delivery_scheduled` | Quyết định gửi mã/thông báo | Có vượt hạn mức hoặc chuyển kênh bất thường? |
| `recovery.delivery_failed` | Kênh gửi gặp lỗi | Phân biệt lỗi hạ tầng với kẻ gian phá kênh |
| `recovery.proof_failed` | Mã/bằng chứng không đạt | Đếm sai và phát hiện thử mã |
| `recovery.throttled` | Một hạn mức bị kích hoạt | Phạm vi nào chặn, tới khi nào? |
| `recovery.proof_verified` | Bằng chứng được kiểm tra thành công | Loại bằng chứng nào đã được chấp nhận? |
| `recovery.manual_review` | Chuyển sang hỗ trợ/kiểm tra bổ sung | Ai tiếp nhận, kiểm tra gì, quyết định nào? |
| `recovery.factor_pending` | Bắt đầu gắn yếu tố mới | Credential nào đang chờ, có đúng tài khoản? |
| `recovery.completed` | Khôi phục hoàn tất | Yếu tố mới nào hoạt động, yếu tố cũ nào đã thu hồi? |
| `recovery.cancelled_or_expired` | Yêu cầu không còn hợp lệ | Có callback/OTP đến sau không? |
| `recovery.notification_sent` | Phát cảnh báo cho chủ tài khoản | Đã cảnh báo qua những kênh nào? |
| `recovery.reported_fraud` | Chủ tài khoản phủ nhận thao tác | Có mở điều tra, cô lập và chặn thay đổi không? |
| `recovery.session_review` | Kiểm tra thu hồi phiên/token | Các phiên nào còn rủi ro sau recovery? |

**Phân biệt các mức sự kiện:** “yêu cầu đã gửi”, “mã đã gửi”, “bằng chứng đã xác minh”, “khôi phục đã hoàn tất” là **những sự kiện khác nhau**. Không báo recovery thành công vì SMS provider trả về trạng thái `delivered`.

### Trường log hữu ích

Một bản ghi tối thiểu có thể gồm:

~~~text
event_type: recovery.throttled
event_time: 2026-12-01T08:42:00Z   # chỉ là ví dụ
event_id: evt-...
correlation_id: rec-...
account_ref: pseudonymous-account-reference
actor_type: anonymous_claimant
source_ref: privacy-protected-source-reference
method: issued_code
action: verify
decision: delayed
limit_scope: account_and_recovery_method
retry_after_seconds: 120
policy_version: recovery-policy-v3
~~~

Các tham chiếu **không phải** token phục hồi hoặc bằng chứng cấp quyền. Thời gian minh họa không phản ánh một sự cố thật.

**Ưu tiên log có cấu trúc**, mốc thời gian đồng bộ, mã sự kiện nhất quán và `correlation_id` để nối các bước trên IdP, ứng dụng, nhà cung cấp thông báo và hệ thống hỗ trợ. Mọi thành phần phải đồng thuận **định danh yêu cầu nào** đang được điều tra.

## 7. Log cái gì không được ghi: tránh biến audit thành kho bí mật

Ghi vết quá mức có thể tạo một điểm rò rỉ nghiêm trọng hơn chính chức năng recovery.

**Không đưa vào log hoặc hệ thống phân tích:**

- OTP, saved/issued recovery code, link khôi phục chứa token, QR provisioning hay bí mật TOTP/HOTP.
- Mật khẩu, PIN, khóa riêng FIDO2, khóa API, access/refresh token hoặc giá trị cookie phiên.
- Ảnh giấy tờ định danh/sinh trắc thô không cần thiết, bản ghi cuộc gọi có dữ liệu nhạy cảm ngoài mục đích cho phép.
- Toàn bộ nội dung email/SMS, URL có tham số token, header `Authorization`.
- Bí mật xuất hiện trong exception trace, log URL, reverse proxy, APM, chatbot hỗ trợ hoặc ảnh chụp màn hình.

**Cách làm đúng:** lưu **tham chiếu và kết quả** (`recovery_request_id`, loại phương thức, event type, reason code, số lần thất bại, thời điểm), không lưu **giá trị chứng cứ** đã gửi hoặc đã nhập.

IP, địa chỉ email, số điện thoại và fingerprint thiết bị vẫn có thể là **dữ liệu cá nhân**. Cần đánh giá mục đích sử dụng, mức chi tiết, mã hóa/ẩn danh hóa thích hợp, quyền truy cập, thời gian lưu và quy định pháp lý sở tại.

### Chống sửa log và chèn dữ liệu độc hại

Một thông tin do người yêu cầu nhập, chẳng hạn tên tài khoản, có thể chứa ký tự xuống dòng hoặc dấu phân cách nhằm **chèn sự kiện giả vào log**. Hệ thống nên chuẩn hóa và encode dữ liệu, không nối trực tiếp chuỗi người dùng vào log không cấu trúc.

Hệ thống ghi vết cần giới hạn quyền đọc/sửa/xóa, bảo vệ đường truyền, có khả năng phát hiện can thiệp, kiểm soát lưu giữ và cảnh báo khi mất nguồn log. Với **thao tác recovery nhạy cảm**, nếu không bảo đảm ghi vết tối thiểu và phê duyệt theo chính sách, có thể cần **tạm dừng hoàn tất** thay vì cho phép thay yếu tố không có bằng chứng kiểm toán.

Tham khảo [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 8. Giới hạn tần suất phải chia theo thao tác

**Rate limiting** không phải một biến đếm `attempts` áp cho tất cả các bước.

| Điểm giới hạn | Đếm gì? | Vì sao cần lớp riêng? |
|---|---|---|
| **Khởi tạo recovery** | Số yêu cầu trên account identifier và nguồn | Chống quấy rối, enumeration, tự động tạo hồ sơ |
| **Gửi mã/email/SMS** | Số lần phát thông điệp trên account, đích nhận, kênh | Chống spam, tốn chi phí và quá tải |
| **Nhập mã một thử thách** | Số mã sai trên `challenge_id` | Ngăn đoán một mã cụ thể |
| **Account + recovery method** | Tổng thất bại trên nhiều thử thách, phiên, IP | Chống làm mới mã để có thêm lượt đoán |
| **Nguồn/IP/thiết bị/ASN** | Tốc độ yêu cầu và dấu hiệu bot | Bổ sung phát hiện lạm dụng phân tán |
| **Tenant/hệ thống** | Tổng lưu lượng và chi phí kênh gửi | Bảo vệ năng lực phục vụ, chống chiến dịch lớn |
| **Helpdesk và manual recovery** | Số hồ sơ/cấp lại cho một account hoặc nhân viên | Chặn social engineering và lạm dụng quyền hỗ trợ |
| **Thay thông tin recovery** | Thay email/số/contact mới trong thời gian ngắn | Ngăn chuyển kênh và chiếm đường khôi phục |

**Giới hạn theo IP chỉ là lớp phụ.** Một nạn nhân có thể bị thử mã từ hàng trăm IP; ngược lại nhiều người hợp lệ dùng chung mạng công ty hoặc NAT. Chỉ đếm theo IP vừa dễ né, vừa tạo từ chối dịch vụ cho người dùng hợp lệ.

### Trạng thái phải được chia sẻ giữa các máy chủ

Nếu mỗi node ứng dụng có bộ đếm riêng, kẻ tấn công phân phối các lần thử qua nhiều node có thể vượt tổng ngân sách. Bộ đếm quan trọng cần được lưu trong **kho trạng thái nhất quán** hoặc cơ chế tương đương; thao tác tăng bộ đếm/kiểm tra giới hạn phải xử lý được các yêu cầu đồng thời.

Không dựa vào JavaScript giao diện, cookie phía client hoặc header `X-Forwarded-For` chưa xác minh để quyết định hạn mức chính.

## 9. Phân biệt giới hạn gửi mã và giới hạn kiểm tra mã

Một kiểu lỗi phổ biến là giới hạn **5 lần nhập mã sai trên mỗi mã được phát**, nhưng **mỗi lần gửi mã mới lại đặt lại mọi bộ đếm**. Kẻ gian có thể yêu cầu mã mới để có nhiều vòng đoán không giới hạn.

Cần có **hai ngân sách độc lập**:

1. **Issuance/resend budget:** giới hạn số thông điệp gửi ra, có thời gian chờ giữa các lần; bảo vệ người nhận và chi phí vận hành.
2. **Verification budget:** giới hạn thử mã sai theo challenge **và** tổng thất bại liên quan tới tài khoản/phương thức trong khoảng thời gian phù hợp.

~~~text
Tình huống:
  R1: gửi mã M1 -> 4 lần nhập sai
  Người yêu cầu bấm "Gửi lại"
  R2: gửi mã M2, M1 bị thu hồi theo policy

Đúng:
  - ngân sách thử trên R2 được quản lý riêng;
  - tổng thất bại account/method vẫn ghi nhận 4 lần sai từ R1;
  - ngân sách gửi mã cũng được tính;
  - không thể dùng M1 đã bị thu hồi.
Sai:
  - phát M2 xóa hết lịch sử thất bại và cho thử vô hạn theo vòng.
~~~

Với mã gửi qua kênh như SMS/email, hãy bảo đảm **ngẫu nhiên mật mã**, **thời hạn**, **ràng buộc với mục đích/yêu cầu** và **dùng một lần**. Mã khôi phục đã tiêu thụ không được sống lại chỉ vì yêu cầu mới được tạo.

## 10. Chính sách mẫu nhiều lớp và cách chọn ngưỡng

Các giá trị sau chỉ là **ví dụ thảo luận kỹ thuật**, không phải một tiêu chuẩn bắt buộc:

| Lớp | Ví dụ cấu hình thử nghiệm | Phản ứng |
|---|---|---|
| Gửi lại mã | Không quá 1 lần/phút/đích và 5 lần/giờ/tài khoản | Trả thông điệp trung tính, trì hoãn gửi |
| Nhập mã bằng tay | 10 lần sai trên một thử thách | Hủy thử thách, yêu cầu luồng được kiểm soát |
| Tổng verify sai | 20 lần sai/giờ/account + phương thức | Backoff, đánh giá bot/nguồn, hạn chế riêng phương thức |
| Nguồn bất thường | Tốc độ cao từ IP/thiết bị/ASN | Hạn chế nguồn, phát hiện phân tán |
| Trường hợp rủi ro cao | Đổi MFA của quản trị viên, nhiều yếu tố cùng mất | Manual review có kiểm toán/phê duyệt |
| Lạm dụng nhiều ngày | Tài khoản liên tục bị gây nhiễu | Điều tra, chặn nguồn, bảo vệ kênh và đường phục hồi |

**Không sao chép các con số thành chính sách thật** nếu chưa thử hiệu quả chống đoán mã, độ trễ giao thông điệp, người dùng khuyết tật, lượng khách hợp lệ, chi phí kênh và khả năng bị cố tình gây khóa. Cần phân biệt **ngưỡng backoff mềm** với **ngưỡng vô hiệu authenticator** theo tiêu chuẩn áp dụng.

### NIST SP 800-63B-4 nói gì về thất bại liên tiếp?

Khi cơ chế throttling của loại authenticator yêu cầu, NIST quy định **không quá 100 lần xác thực thất bại liên tiếp bằng một authenticator cụ thể trên một tài khoản** trước khi vô hiệu authenticator đó, trừ trường hợp có quy định chuyên biệt. **100 là mức trần, không phải chỉ tiêu nên cho phép người dùng thử 100 lần trước khi hệ thống phản ứng.** Các kỹ thuật như tăng thời gian chờ, phát hiện bot và đánh giá rủi ro được đưa ra để giảm cả xác suất đoán đúng lẫn rủi ro kẻ gian cố tình gây khóa.

Các mã khôi phục saved/issued cũng chịu **throttling** theo hướng dẫn NIST. Xem [NIST SP 800-63B-4, mục Rate Limiting và Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 11. Chống lạm dụng gây khóa tài khoản: đừng cho kẻ gian quyền “khóa hộ”

Đây là trọng tâm khác biệt so với chống brute force thông thường.

**Thiết kế nguy hiểm:** chỉ cần nhập email của nạn nhân và gửi 3 mã sai, tài khoản lập tức bị khóa hoàn toàn 24 giờ; mỗi lần sai mới **kéo dài thời hạn khóa**. Kẻ gian không cần biết bất kỳ bí mật nào để giữ nạn nhân bị khóa mãi.

**Thiết kế tốt hơn:**

- **Không thay đổi trạng thái tài khoản chỉ vì một yêu cầu reset chưa được xác minh**. OWASP nhấn mạnh không khóa tài khoản hoặc thay thông tin đăng nhập trước khi người yêu cầu xuất trình token hợp lệ trong luồng quên mật khẩu.
- **Phân biệt hạn chế request với hạn chế đăng nhập:** có thể tạm chặn một recovery challenge hoặc nguồn lạm dụng mà không vô hiệu toàn bộ các authenticator còn tin cậy.
- **Backoff có giới hạn và có đường phục hồi:** dùng thời gian chờ tăng dần có trần; có cách cho chủ tài khoản chứng minh quyền kiểm soát bằng factor khác.
- **Tránh “gia hạn khóa vô hạn”:** không để mỗi yêu cầu sai ẩn danh tự đặt lại thời điểm mở khóa về xa hơn vô hạn.
- **Giữ chỗ cho người dùng hợp lệ:** ưu tiên xử lý khi có bằng chứng mạnh (ví dụ khóa bảo mật còn hoạt động hoặc kênh hỗ trợ đã xác minh).
- **Chặn đầu nguồn khi có thể:** bảo vệ hạ tầng, kênh gửi, IP/bot bất thường thay vì chỉ phạt tài khoản đích.
- **Phân biệt gian lận và lỗi hạ tầng:** SMS đến chậm không đồng nghĩa người dùng cố đoán mã.

**Giới hạn phải thực sự ngăn đoán mã**; không thể vì chống DoS mà bỏ toàn bộ rate limiting ở verifier. Hãy dùng **đánh giá nhiều lớp** và thiết kế quy trình khôi phục rõ ràng khi đã chạm ngưỡng cứng.

## 12. Chống dò tài khoản: thông điệp công khai và hành vi tương đương

Một form recovery có thể vô tình tiết lộ tài khoản tồn tại:

- `Email này chưa được đăng ký`, trong khi email có thật nhận `Đã gửi mã`.
- Tài khoản có thật mất 2 giây do gửi email, tài khoản không tồn tại phản hồi tức thì.
- Chỉ tài khoản có thật bị CAPTCHA hoặc thay mã trạng thái HTTP đặc thù.
- Một endpoint “check recovery status” trả chi tiết danh sách authenticator khi chưa xác minh.

**Mẫu thông điệp phù hợp:**

> “Nếu thông tin khớp với tài khoản và đủ điều kiện, chúng tôi sẽ gửi hướng dẫn qua kênh đã đăng ký. Vui lòng kiểm tra kênh liên hệ của bạn.”

Trả thông điệp tương đương cho account tồn tại/không tồn tại và **giảm chênh lệch thời gian phản hồi có thể đo được**, chẳng hạn xử lý gửi mã bất đồng bộ. Không vì cố làm đồng nhất mà bắt hệ thống gửi email tới mọi địa chỉ tùy ý hoặc tiết lộ kết quả trong endpoint phụ.

**Lưu ý:** chống enumeration không đồng nghĩa không ghi log. Backend vẫn cần biết có yêu cầu bất thường để rate limit và điều tra, nhưng phản hồi cho người chưa xác minh **không được tiết lộ trạng thái bí mật**.

## 13. Recovery code và kênh khôi phục: điểm cần nhớ từ NIST

NIST SP 800-63B-4 phân biệt một số phương pháp khôi phục: **saved recovery code**, **issued recovery code**, **recovery contact** và **chứng minh lại danh tính** trong những điều kiện áp dụng.

| Phương pháp | Nguy cơ lạm dụng | Điểm kiểm soát liên quan bài học |
|---|---|---|
| **Saved recovery code** | Mã in/lưu bị sao chép hoặc bị đoán trực tuyến | Tạo đủ ngẫu nhiên, lưu bản băm được bảo vệ, throttling, dùng một lần, thu hồi sau sử dụng |
| **Issued recovery code** | Spam gửi mã, đánh cắp kênh SMS/email, dò OTP ngắn | Rate limit gửi **và** nhập, hạn dùng theo kênh, tiêu thụ một lần |
| **Recovery contact** | Giả mạo người quen, lộ mã ở bên thứ ba | Xác minh người liên hệ, quản lý danh sách, ghi các bước cấp mã |
| **Repeated identity proofing** | Giấy tờ/nhân dạng bị giả mạo hoặc lạm dụng thủ tục | Phân quyền xét duyệt, audit, đối chiếu với danh tính đã xác lập |

Theo NIST SP 800-63B-4, **saved recovery codes** có tối thiểu **64 bit ngẫu nhiên**, lưu ở dạng băm phù hợp, phải được **vô hiệu sau khi dùng** và phát mã saved thay thế. **Issued recovery codes** có tối thiểu **6 chữ số hoặc tương đương**; thời hạn tối đa ví dụ là **10 phút cho SMS/thoại** và **24 giờ cho email** trong trường hợp tiêu chuẩn quy định. Các loại này đều yêu cầu throttling; quy định cụ thể còn tùy mức IAL/AAL và phương pháp.

**Không suy luận** “nhập một mã email đúng là đủ khôi phục mọi tài khoản AAL2”. Ở mức bảo đảm cao hơn, NIST đưa ra tổ hợp nhiều bằng chứng hoặc chứng minh lại danh tính theo các điều kiện. **Email code cho recovery không phải mặc nhiên là OOB MFA**.

Tham khảo [NIST SP 800-63B-4 – Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

## 14. Trạng thái, hết hạn và tiêu thụ recovery token phải nguyên tử

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Tạo yêu cầu
    Requested --> Pending: Phát thử thách
    Pending --> Verified: Bằng chứng hợp lệ
    Pending --> Throttled: Vượt ngân sách thử
    Pending --> Expired: Hết hạn
    Pending --> Cancelled: Bị hủy hoặc thay thế
    Verified --> Completed: Gắn yếu tố mới có kiểm chứng
    Completed --> [*]
    Throttled --> Pending: Chỉ khi chính sách cho phép
    Expired --> [*]
    Cancelled --> [*]
~~~

Máy trạng thái trên là **minh họa**; không phải mọi hệ thống đều có đúng các tên trạng thái.

**Những bất biến bảo mật cần được thực thi:**

1. Một recovery token/code đã dùng thành công **không có lần thành công thứ hai**.
2. Bằng chứng thuộc **đúng tài khoản, request, mục đích và kênh** đã được phát.
3. Không chấp nhận request đã hết hạn, đã hủy hoặc chưa qua bước kiểm chứng bắt buộc.
4. Với nhiều request đồng thời, thao tác **pending → verified/completed** phải có điều kiện **nguyên tử** để tránh hai worker cùng cấp quyền.
5. Việc **gửi lại mã** hoặc tải lại giao diện không được làm sống lại mã đã thu hồi hay xóa ngân sách thử sai liên quan.
6. Yếu tố mới ở trạng thái `pending` không được dùng đăng nhập cho đến khi hoàn tất chứng minh quyền kiểm soát và binding.
7. Nếu quy trình bị lỗi sau khi token đã tiêu thụ nhưng trước khi tạo factor, cần **khôi phục trạng thái nhất quán**, không cho phép một recovery proof mở vô hạn các lần đăng ký.

### Giao dịch khái niệm

~~~text
Khi người dùng gửi bằng chứng khôi phục:
  - Xác minh account/request còn hợp lệ và không bị hạn chế.
  - Kiểm tra bằng chứng, hạn dùng, ngữ cảnh và số lần thử.
  - Ghi lỗi/throttle bằng thao tác nhất quán nếu không đạt.
  - Nếu đạt, tiêu thụ proof một lần trong kho trạng thái tin cậy.
  - Kiểm tra quyền và thiết lập authenticator mới qua enrollment riêng.
  - Không cấp quyền trước khi thao tác binding hoàn tất.
  - Ghi sự kiện kết quả, thông báo và xử lý phiên/token theo rủi ro.
~~~

Không sử dụng tham số `recovered=true` do trình duyệt tự gửi hoặc chỉ kiểm tra một URL bí mật mà không quản lý trạng thái phía máy chủ.

## 15. Helpdesk và quy trình ngoại lệ: nguồn rủi ro khó thấy

Một hệ thống có thể giới hạn thử mã rất tốt, nhưng nhân viên hỗ trợ có quyền **bỏ kiểm tra** rồi cấp MFA mới chỉ bằng vài thông tin cá nhân dễ tìm. Khi đó attacker chuyển sang **social engineering** thay vì đoán mã.

Kiểm soát cần có:

- **Phân quyền tối thiểu:** nhân viên tiếp nhận không mặc nhiên có quyền gắn authenticator quyền cao.
- **Kiểm chứng danh tính:** dựa trên quy trình đã phê duyệt, không chỉ hỏi ngày sinh, số nhân viên hoặc email mới do người gọi cung cấp.
- **Phê duyệt nâng cao:** tài khoản quản trị hoặc recovery bất thường có thể cần kiểm tra độc lập/đồng thuận của người phê duyệt khác.
- **Giới hạn tần suất hồ sơ hỗ trợ:** phát hiện nhiều lần yêu cầu phục hồi cùng tài khoản, nhiều tài khoản từ một nguồn hoặc một nhân viên xử lý bất thường.
- **Audit rõ người thực hiện:** ai xem, ai phê duyệt, bằng chứng loại gì, factor nào được thu hồi/thêm, thời điểm và mã hồ sơ.
- **Không yêu cầu người dùng đọc OTP/secret cho nhân viên** qua kênh hỗ trợ không phù hợp.
- **Giảm quyền của phiên tạm:** tài khoản ở chế độ phục hồi có thể bị hạn chế thao tác nhạy cảm theo chính sách cho đến khi hoàn tất đủ kiểm tra.

Một nhân viên được ủy quyền có thể **hỗ trợ thao tác**, nhưng không nên có khả năng **xóa dấu vết hoặc tự phê duyệt ngoại lệ của chính mình** khi chính sách yêu cầu người phê duyệt độc lập.

## 16. Thông báo, session và hậu kiểm sau recovery

**Khôi phục thành công** không đồng nghĩa sự cố chấm dứt.

- Gửi **thông báo độc lập** về sự kiện recovery và thay yếu tố tới kênh liên hệ đã xác minh từ trước theo chính sách; không chỉ gửi tới email/số vừa được thêm.
- Thông báo cần cho biết cách **báo “Tôi không thực hiện”** qua nguồn hỗ trợ chính thức; không chứa mã khôi phục, token hoặc liên kết đăng nhập nguy hiểm.
- Kiểm tra những **authenticator mới** có được thêm trong thời gian nghi có chiếm tài khoản hay không.
- **Thu hồi các recovery code** đã dùng hoặc nghi lộ; đảm bảo yếu tố cũ bị thu hồi nếu mất/không còn tin cậy.
- Rà soát **phiên IdP, phiên RP, refresh token, API token, trusted devices**; thay yếu tố MFA không tự đăng xuất mọi ứng dụng.
- Với tài khoản tài chính hoặc quyền cao, rà soát **giao dịch/hoạt động và phân quyền** trong khoảng thời gian trước/sau recovery.
- Duy trì audit trail liên kết từ request ban đầu đến hoàn tất và phản hồi sự cố.

NIST yêu cầu sự kiện account recovery phải tạo **thông báo cho subscriber hoặc người được chỉ định** và quy định cụ thể về các địa chỉ thông báo. Khi triển khai theo NIST cần xem trực tiếp yêu cầu ở [mục Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications) theo loại tài khoản và mức bảo đảm. Không dùng một dòng “đã gửi email” để thay thế toàn bộ quy trình phát hiện gian lận.

## 17. Ba tình huống thực tế

### Tình huống A — Kẻ xấu cố tình gây khóa tài khoản

**Bối cảnh:** một người biết email của A, liên tục gửi mã sai ở chức năng khôi phục. Mỗi lần sai khiến A bị khóa đăng nhập thêm một giờ.

**Lỗi thiết kế:** hệ thống dùng **thất bại từ người chưa xác minh** để khóa toàn bộ tài khoản và liên tục gia hạn thời hạn khóa.

**Cách sửa:** giới hạn riêng challenge và nguồn, bổ sung tổng ngân sách account/method, áp dụng backoff có trần, tránh khóa mọi factor hợp lệ nếu không cần; cho phép chủ tài khoản dùng authenticator mạnh khác hoặc kênh recovery đã phê duyệt. Ghi log `recovery.throttled` nhưng thông báo công khai trung tính.

### Tình huống B — Gửi mã mới liên tục để có thêm lượt đoán

**Bối cảnh:** ứng dụng cho nhập mã SMS sáu chữ số. Sau mỗi năm lần sai, kẻ gian yêu cầu gửi lại và thử tiếp. Bộ đếm của tài khoản luôn quay về 0.

**Lỗi thiết kế:** ngân sách xác minh chỉ nằm trên từng mã, không có giới hạn **xuyên các lần gửi lại**.

**Cách sửa:** giữ tổng thất bại trên account/recovery method, throttle đường phát mã, thu hồi mã cũ theo chính sách, tiêu thụ một lần. Nếu ngưỡng bị vượt, không cho gọi endpoint resend như một cách “reset hạn mức”.

### Tình huống C — Helpdesk phục hồi tài khoản đặc quyền

**Bối cảnh:** quản trị viên C mất khóa bảo mật FIDO2. Một người lạ gọi hỗ trợ, biết nhiều thông tin cá nhân và đề nghị gửi mã tới số điện thoại mới. Nhân viên muốn giải quyết nhanh nên cấp một passkey thay thế.

**Rủi ro:** người gọi có thể kiểm soát **số mới** nhưng chưa chứng minh là C; nhân viên có thể bị lừa **gắn factor của kẻ gian**.

**Cách sửa:** chuyển tới quy trình chứng minh danh tính đã phê duyệt cho tài khoản đặc quyền, có phê duyệt và nhật ký. Mã gửi tới số tự khai **không phải bằng chứng duy nhất**. Sau khi cấp passkey mới, xác nhận quyền kiểm soát, thu hồi yếu tố mất, xử lý session/token và thông báo qua kênh độc lập.

## 18. Phát hiện và phản ứng khi bị abuse kéo dài

Bảng tín hiệu dưới đây **không tự chứng minh tấn công**, nhưng hữu ích để điều chỉnh biện pháp.

| Tín hiệu | Giả thuyết | Phản ứng cần cân nhắc |
|---|---|---|
| Nhiều yêu cầu recovery cho một tài khoản | Quấy rối hoặc chiếm tài khoản có chủ đích | Giới hạn gửi, cảnh báo, kiểm tra nguồn |
| Nhiều tài khoản từ một IP/nhóm thiết bị | Bot hoặc thử danh sách tài khoản | Chống tự động hóa tại nguồn, kiểm tra false positive |
| Một tài khoản bị nhập mã sai từ nhiều IP | Distributed guessing | Giữ bộ đếm account/method xuyên nguồn |
| Nhiều lỗi “mã hết hạn” sau khi SMS đến muộn | Lỗi kênh truyền hoặc UX | Xem độ trễ, thời hạn hợp lý, không nới vô hạn |
| Nhiều yêu cầu đổi email/số liên lạc | Chuẩn bị chuyển hướng recovery | Step-up, xác minh độc lập, audit |
| Tăng số ca helpdesk override | Quy trình kiểm tra bị né hoặc mất khả năng dùng factor | Kiểm toán người phê duyệt, phân tích nguyên nhân |
| Recovery thành công rồi ngay lập tức thêm factor và đổi quyền | Có thể là account takeover | Giám sát, xác thực lại/giới hạn thao tác nhạy cảm |
| Hàng loạt người hợp lệ cùng bị chặn | Cấu hình rate limit/hạ tầng sai | Điều tra, giảm false positive mà không mở brute force |

### Playbook xử lý sự cố

1. **Triage:** phân biệt spam, brute-force, account lockout DoS, takeover hoặc lỗi nhà cung cấp.
2. **Containment:** chặn nguồn/lưu lượng, bảo vệ kênh gửi, giới hạn phương thức/luồng bị lạm dụng; không vô hiệu mọi tài khoản theo mặc định.
3. **Xác minh ảnh hưởng:** có tài khoản nào thực sự đổi authenticator, sinh phiên mới hoặc giao dịch trái phép không?
4. **Khôi phục quyền hợp lệ:** cho người dùng đi qua yếu tố dự phòng hoặc quy trình chứng minh danh tính đủ tin cậy.
5. **Thu hồi:** vô hiệu code/credential lộ và các phiên/token rủi ro; không chỉ thay trạng thái hiển thị.
6. **Lưu bằng chứng:** correlation IDs, event timeline, quyết định throttle, actor/approver và kết quả hậu kiểm; không sao chép secret vào biên bản.
7. **Cải tiến:** cập nhật hạn mức, phân quyền, thông báo, chống enumeration và đo tỉ lệ khóa nhầm.

## 19. Những thước đo cần theo dõi

| Chỉ số | Mục tiêu |
|---|---|
| Tỷ lệ recovery thành công sau xác minh đúng | Khả năng sử dụng hợp pháp |
| Số yêu cầu recovery bị throttle theo account/source | Theo dõi bot và ảnh hưởng chính sách |
| Tỷ lệ người dùng hợp lệ bị khóa nhầm | Đánh giá rủi ro anti-DoS |
| Số lần gửi SMS/email trên tài khoản và trên kênh | Chi phí và quấy rối |
| Phần trăm mã hết hạn trước khi người dùng có thể nhập | Độ trễ kênh và UX |
| Số saved recovery code bị thử sai/đã dùng | Nguy cơ đoán hoặc lộ bộ mã |
| Số hồ sơ helpdesk override, phê duyệt ngoại lệ | Kiểm toán rủi ro nhân sự và quy trình |
| Thời gian từ báo nghi lộ tới cô lập | Mức độ đáp ứng sự cố |
| Số recovery hoàn tất **không có audit trail** | Nên bằng **0** |
| Số mã đã dùng được chấp nhận lại | Phải bằng **0** |
| Số lần yếu tố mới được gắn mà không có bằng chứng quyền thao tác | Phải bằng **0** |
| Số phản hồi công khai tiết lộ tài khoản tồn tại | Phải được kiểm soát theo thiết kế |

Đừng tối ưu chỉ một chỉ số như **“giảm số yêu cầu bị chặn”**: có thể làm tăng thành công của kẻ đoán mã. Cũng không tối ưu chỉ **“không có takeover”** bằng cách khóa tất cả người dùng hợp lệ. Cần **đo song song an toàn và khả năng tiếp cận**.

## 20. Bộ kiểm thử nghiệm thu

Chỉ kiểm thử trên **tài khoản và môi trường được cấp quyền**. Không chủ động gửi hàng loạt mã hoặc thử recovery trên tài khoản của người khác.

| Ca thử | Kết quả phải đạt |
|---|---|
| Yêu cầu recovery cho tài khoản tồn tại/không tồn tại | Thông báo công khai và hành vi đủ tương đương để hạn chế enumeration |
| Gửi yêu cầu mà chưa xuất trình proof | Không tự thay mật khẩu/MFA hoặc khóa toàn bộ tài khoản |
| Gửi mã liên tục trong một khoảng ngắn | Rate limit issuance có hiệu lực |
| Nhập mã sai nhiều lần trên cùng challenge | Rate limit verification có hiệu lực |
| Sai trên R1, gửi lại R2 rồi tiếp tục sai | **Không xóa** bộ đếm account/method còn liên quan |
| Thử sai từ nhiều IP/phiên vào một account | Vẫn chịu tổng giới hạn phù hợp |
| Nhiều người hợp lệ cùng IP công ty | Không bị khóa hàng loạt chỉ vì IP chung |
| Request đã expired/cancelled | Không cho sử dụng proof |
| Recovery token đã được tiêu thụ | Không có lần thành công thứ hai |
| Hai worker cùng tiêu thụ một token | Tối đa một hoàn tất |
| Recovery proof của account A dùng cho account B | Từ chối |
| Saved recovery code đã dùng | Từ chối và thay mã theo chính sách |
| Issued code quá hạn theo kênh | Từ chối |
| Recovery pending nhưng factor chưa kiểm chứng | Không cấp quyền đăng nhập bằng factor mới |
| Request lạm dụng gây backoff | Không thể gia hạn khóa vô hạn bằng yêu cầu ẩn danh |
| Tài khoản bị giới hạn recovery vẫn còn authenticator mạnh khác | Có đường sử dụng hợp lệ theo chính sách |
| Helpdesk cấp factor mới không có phê duyệt bắt buộc | Từ chối và ghi audit |
| Thông báo phục hồi chỉ gửi tới địa chỉ mới tự khai | Không được coi là thông báo độc lập đầy đủ |
| Recovery thành công nhưng còn session RP lạ | Có biện pháp xem xét/thu hồi riêng |
| Log chứa OTP, token, cookie hoặc recovery code | **Không đạt**, phải loại bỏ |
| Cố chèn xuống dòng vào trường tên tài khoản | Log không bị tạo sự kiện giả |
| Hệ thống không lưu được audit quan trọng lúc thao tác quyền cao | Không hoàn tất mà không có kiểm soát và xử lý sự cố phù hợp |
| Đổi cấu hình hạn mức | Có version, phê duyệt và theo dõi ảnh hưởng |
| Người dùng báo “Không phải tôi” | Có quy trình hạn chế truy cập và truy vết |

**Tiêu chí nghiệm thu tổng hợp:** kẻ lạ không có bằng chứng không được tự khóa vô hạn tài khoản hoặc đổi factor; mã không bị đoán vô hạn; người dùng hợp lệ có đường phục hồi được bảo vệ; các sự kiện quan trọng điều tra được **mà không lộ bí mật trong log**.

## 21. Bài tập tình huống

### Bài 1 — Giới hạn đúng phạm vi

Đội phát triển chỉ đặt 10 yêu cầu mỗi phút theo IP cho endpoint nhập recovery code. Hãy mô tả hai tình huống: (a) kẻ gian dùng nhiều IP để đoán cùng một tài khoản, (b) nhiều nhân viên dùng chung NAT. Thiết kế thêm các phạm vi giới hạn cần thiết.

### Bài 2 — Kẻ gian làm khóa hộ

Một người gửi mã sai liên tục và mỗi lần sai gia hạn khóa toàn bộ tài khoản thêm 24 giờ. Bạn thay đổi cơ chế backoff/lockout và đường hỗ trợ thế nào để vẫn ngăn đoán mã nhưng không tạo DoS vô hạn?

### Bài 3 — Gửi lại mã thành đường vòng

Mỗi lần gửi OTP mới, bộ đếm sai trở về 0. Hãy xác định ngân sách nào có thể reset theo challenge và ngân sách nào phải giữ theo account/method xuyên request.

### Bài 4 — Log ghi quá nhiều

Hệ thống đang lưu `recovery_code_entered` và toàn bộ URL chứa token reset trong log truy cập. Thiết kế lại sự kiện, trường dữ liệu, quyền truy cập và cách xử lý log cũ có bí mật.

### Bài 5 — Helpdesk cho đổi yếu tố

Một tài khoản có khóa FIDO2 bị mất. Người gọi biết số nhân viên và ngày sinh, rồi đưa số điện thoại mới nhận OTP. Hãy thiết kế kiểm tra danh tính, phê duyệt, audit và thông báo độc lập.

### Bài 6 — Kết quả recovery đúng nhưng phiên lạ còn sống

Người dùng đã khôi phục account và thêm passkey mới. Hôm sau vẫn có hoạt động từ session RP trước sự cố. Hãy giải thích nguyên nhân và kế hoạch xử lý session/token.

### Bài 7 — Báo động giả từ SMS chậm

SMS OTP đến trễ, người dùng nhấn gửi lại vài lần và bị throttle. Phân tích cách phân biệt lạm dụng với lỗi kênh; điều chỉnh UX và hạn mức thế nào mà không cho đoán mã vô hạn?

## 22. Câu hỏi tự kiểm tra và đáp án

1. **Tại sao recovery là đường tấn công quan trọng của MFA?** Vì có thể thay authenticator khi người dùng không còn yếu tố cũ.
2. **Hai mục tiêu của throttling trong recovery?** Ngăn đoán mã và chống spam/lạm dụng kênh, đồng thời tránh gây khóa người hợp lệ.
3. **Chỉ giới hạn theo IP có đủ không?** Không; cần xét account, method, challenge, nguồn và quy mô hệ thống.
4. **Gửi mã mới có xóa tất cả thất bại trước đó không?** Không; tổng thất bại còn liên quan phải được giữ.
5. **Khi nào nên ghi recovery event?** Khi yêu cầu, gửi, thất bại, throttle, xác minh, phê duyệt, hoàn tất, hủy và cảnh báo.
6. **Có nên log recovery code nguyên văn không?** Không.
7. **Mã recovery đúng nhưng đã dùng có chấp nhận lại được không?** Không.
8. **Một yêu cầu khôi phục chưa xác minh có được tự khóa toàn bộ tài khoản không?** Không nên tạo tác động tài khoản kiểu đó; áp dụng giới hạn đúng phạm vi.
9. **CAPTCHA có thay được rate limiting phía backend không?** Không.
10. **Thông điệp “email không tồn tại” có nguy cơ gì?** Dò tài khoản tồn tại.
11. **Saved recovery code theo NIST có yêu cầu bảo vệ gì?** Ít nhất 64 bit ngẫu nhiên, lưu băm, throttling, một lần dùng và thay mã sau sử dụng.
12. **Mã SMS/email recovery có cùng thời hạn không?** Không; NIST quy định giới hạn theo kênh và bối cảnh.
13. **Kẻ gian có thể gây khóa tài khoản bằng cách nào?** Liên tục nhập sai khiến hệ thống khóa/gia hạn khóa không có trần.
14. **Vì sao helpdesk cần audit riêng?** Vì có thể bỏ qua đường tự động và gắn factor mới.
15. **Bằng chứng kiểm soát số điện thoại mới có đủ khôi phục mọi tài khoản không?** Không; còn cần chứng minh quyền tài khoản theo mức rủi ro.
16. **Recovery thành công có tự thu hồi phiên RP không?** Không.
17. **Tại sao cần thông báo độc lập?** Để người thật phát hiện recovery trái phép.
18. **Hai yêu cầu dùng cùng recovery token đồng thời phải xử lý ra sao?** Chỉ một được tiêu thụ thành công.
19. **Log có thể chứa dữ liệu cá nhân không?** Có; cần giới hạn thu thập/quyền truy cập/lưu giữ.
20. **Làm sao đánh giá chính sách recovery tốt?** Đo cả tỷ lệ tấn công bị chặn, khóa nhầm, khả năng phục hồi và độ đầy đủ của audit.

## 23. Checklist ngắn trước khi triển khai

- [ ] Đã phân biệt account recovery, đổi mật khẩu có yếu tố cũ và gắn authenticator mới.
- [ ] Endpoint recovery không tiết lộ tài khoản tồn tại qua nội dung hoặc thời gian phản hồi.
- [ ] Không khóa/đổi tài khoản chỉ vì một yêu cầu chưa được xác minh.
- [ ] Có ngân sách riêng cho **gửi mã** và **kiểm tra mã**.
- [ ] Có giới hạn theo challenge **và** account/method xuyên nhiều request/IP.
- [ ] Cơ chế backoff/lockout không bị kẻ lạ gia hạn vô hạn.
- [ ] Recovery proof ngẫu nhiên đủ mạnh, còn hạn, đúng ngữ cảnh, chỉ dùng một lần.
- [ ] Cập nhật trạng thái proof/binding có tính nguyên tử trên các node.
- [ ] Các đường helpdesk, recovery contact và đổi kênh được kiểm soát như thao tác nhạy cảm.
- [ ] Mọi thay yếu tố đều xác minh đúng chủ tài khoản, kiểm chứng yếu tố mới và audit.
- [ ] Có thông báo độc lập và cách báo recovery không do mình yêu cầu.
- [ ] Có đánh giá phiên/token sau recovery, không mặc định reset MFA đã thu hồi mọi quyền.
- [ ] Log sự kiện đủ tương quan, **không chứa secret, OTP, recovery code hoặc token**.
- [ ] Có dashboard theo dõi brute force, spam, account lockout DoS, false positive và thiếu audit.
- [ ] Đã chạy negative tests, kiểm thử đồng thời, tình huống mạng chậm và ngoại lệ hỗ trợ.

## 24. Kết luận

Một thiết kế **khôi phục quyền truy cập** chỉ đáng tin khi xử lý đồng thời ba bài toán:

- **Ghi vết đúng:** nhận diện được yêu cầu, chứng cứ, người phê duyệt, kết quả và phiên liên quan; bảo vệ log khỏi sửa/xóa và không biến log thành nguồn lộ bí mật.
- **Giới hạn đúng:** ngăn spam gửi mã và đoán mã tại verifier bằng kiểm soát nhiều lớp; không cho phát mã mới, đổi IP hoặc tạo phiên khác xóa toàn bộ ngân sách thất bại.
- **Chống khóa nhầm:** một người không có bằng chứng không được dễ dàng khóa vô hạn tài khoản nạn nhân; phải có backoff và quy trình phục hồi cho người hợp lệ, trong khi vẫn giữ ngưỡng cứng theo tiêu chuẩn và chính sách.

Khôi phục thành công **không kết thúc ở nút “Reset MFA”**. Hãy xác minh authenticator mới thuộc đúng chủ tài khoản, thu hồi yếu tố và phiên rủi ro, gửi thông báo độc lập, rồi kiểm tra cả **khả năng sử dụng hợp lệ** lẫn **khả năng chống lạm dụng**.

## Tài liệu tham khảo

1. [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mục **Rate Limiting**, **Account Recovery** và **Account Notifications**; yêu cầu bảo vệ mã, throttling, phương pháp recovery, thông báo độc lập.
2. [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): chống account enumeration, giới hạn yêu cầu, token một lần/hết hạn và không thay đổi tài khoản trước khi có proof hợp lệ.
3. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): xử lý mất factor, reset MFA, cảnh báo và bảo vệ đường dự phòng.
4. [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sự kiện bảo mật, bảo vệ log, dữ liệu cần loại khỏi log và quản lý lưu giữ.
5. [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout và nguy cơ từ chối dịch vụ.
6. [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý vòng đời phiên và thu hồi session/token sau thay đổi tài khoản.
