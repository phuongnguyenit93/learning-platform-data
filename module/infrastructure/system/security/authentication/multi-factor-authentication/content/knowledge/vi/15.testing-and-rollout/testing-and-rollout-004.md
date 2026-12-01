# Kiểm thử đăng ký, thay đổi yếu tố và khôi phục quyền truy cập

> **Mô-đun:** SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION  
> **Chương:** Kiểm thử và triển khai

Một hệ thống xác thực đa yếu tố (MFA) không thể được đánh giá chỉ bằng việc người dùng nhập đúng mã hoặc hoàn tất một lần đăng nhập. MFA còn có các luồng nhạy cảm khác: đăng ký yếu tố mới, thay thiết bị, gỡ yếu tố cũ, mất thiết bị, dùng mã dự phòng, khôi phục tài khoản và hỗ trợ bởi helpdesk. Nếu chỉ kiểm thử luồng đăng nhập thành công, tổ chức có thể bỏ sót đường vòng cho phép kẻ tấn công chiếm tài khoản bằng cách thêm yếu tố của họ, lạm dụng quy trình khôi phục hoặc vô hiệu hóa MFA qua hỗ trợ khách hàng.

Bài học này tập trung vào việc kiểm thử toàn bộ vòng đời yếu tố xác thực và triển khai MFA an toàn. Phạm vi là các nguyên tắc bảo mật chung, có thể áp dụng cho nhiều nền tảng và môi trường; không giả định một ngôn ngữ, quốc gia hay quy định địa phương cụ thể. Khi áp dụng thực tế, tổ chức cần đối chiếu chính sách bảo mật, yêu cầu pháp lý và tiêu chuẩn nội bộ đang có hiệu lực.

Nguyên tắc cốt lõi là: **mỗi thay đổi làm tăng, giảm hoặc thay thế khả năng xác thực phải chứng minh được danh tính và quyền của người thực hiện; quy trình khôi phục phải an toàn tương đương với quy trình đăng nhập; và rollout phải có telemetry, giới hạn tác động cùng phương án quay lui**.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Lập kế hoạch kiểm thử MFA theo vòng đời: đăng ký, xác minh, sử dụng, thay đổi, thu hồi và khôi phục.
2. Xây dựng test case cho các loại yếu tố như TOTP, push, security key và passkey.
3. Kiểm tra các rủi ro khi thêm hoặc thay yếu tố, đặc biệt là chiếm quyền thông qua session đã đăng nhập.
4. Thiết kế kiểm thử recovery code, mất thiết bị, đổi số điện thoại và hỗ trợ helpdesk.
5. Xác minh session, token và yếu tố cũ được xử lý đúng sau thay đổi hoặc khôi phục.
6. Kiểm thử rate limit, replay protection, phishing resistance và các điều kiện lỗi.
7. Định nghĩa tiêu chí chấp nhận, telemetry và điều kiện dừng rollout.
8. Triển khai theo từng nhóm người dùng với phương án hỗ trợ và rollback đã chuẩn bị.
9. Đánh giá hiệu quả rollout bằng chỉ số bảo mật, độ tin cậy và trải nghiệm người dùng.

## 2. Mô hình vòng đời yếu tố MFA cần kiểm thử

MFA là một phần của hệ thống xác thực và quản lý tài khoản. Một yếu tố có thể được tạo, liên kết với tài khoản, sử dụng trong phiên đăng nhập, thay thế, thu hồi hoặc dùng trong quy trình recovery.

| Giai đoạn | Câu hỏi kiểm thử chính | Rủi ro nếu thiết kế sai |
|---|---|---|
| **Enrollment** | Người dùng có đúng là chủ tài khoản và yếu tố mới được xác minh không? | Kẻ tấn công thêm yếu tố của mình |
| **Activation** | Yếu tố có được kích hoạt sau proof of possession không? | Yếu tố chưa kiểm soát được vẫn được tin cậy |
| **Authentication** | Yếu tố có được yêu cầu đúng policy và xác minh đúng không? | MFA bị bỏ qua hoặc chấp nhận bằng chứng giả |
| **Change / replacement** | Thay yếu tố có yêu cầu xác thực đủ mạnh không? | Chiếm tài khoản qua thay thiết bị |
| **Removal / revocation** | Yếu tố bị gỡ có mất hiệu lực ngay theo policy không? | Thiết bị cũ tiếp tục truy cập |
| **Recovery** | Người dùng có thể khôi phục an toàn khi mất yếu tố không? | Recovery trở thành đường vòng yếu hơn MFA |
| **Re-enrollment** | Người dùng có thể thiết lập yếu tố mới sau recovery không? | Tài khoản ở trạng thái yếu hoặc bị khóa vĩnh viễn |
| **Audit / notification** | Thay đổi có được ghi nhận và thông báo đúng không? | Người dùng không biết tài khoản bị thay đổi |

Một test plan phải kiểm tra cả luồng bình thường và luồng bị gián đoạn. Ví dụ, người dùng bắt đầu enrollment nhưng đóng trình duyệt giữa chừng; mã TOTP hết hạn; push bị từ chối; security key không được nhận diện; hoặc recovery bị gián đoạn sau khi một yếu tố đã bị thu hồi.

## 3. Xác định phạm vi và threat model trước khi kiểm thử

Trước khi viết test case, xác định hệ thống đang bảo vệ điều gì và kẻ tấn công có thể lợi dụng luồng nào.

### Tài sản cần bảo vệ

- Tài khoản người dùng và quyền truy cập.
- Yếu tố MFA đã đăng ký và khóa bí mật liên quan.
- Session, refresh token và thiết bị được tin cậy.
- Recovery code và bằng chứng khôi phục.
- Quyền admin, helpdesk và khả năng thay đổi yếu tố.
- Audit log và thông tin phục vụ điều tra.

### Các tình huống đe dọa cần xem xét

- Kẻ tấn công có mật khẩu nhưng chưa có yếu tố thứ hai.
- Kẻ tấn công chiếm được session đã xác thực một phần hoặc session cũ.
- Người dùng bị lừa phê duyệt push fatigue.
- Mã TOTP hoặc recovery code bị lộ, dùng lại hoặc brute force.
- Kẻ tấn công thay số điện thoại/email khôi phục.
- Helpdesk bị social engineering để reset MFA.
- Người dùng mất thiết bị và quy trình recovery xác minh danh tính không đủ mạnh.
- Thiết bị cũ hoặc yếu tố bị thu hồi vẫn còn session/token hợp lệ.
- Đồng hồ hệ thống lệch hoặc dịch vụ xác thực phụ thuộc bị gián đoạn.
- Rollout tạo lỗi hàng loạt khiến người dùng tìm cách tắt MFA.

### Ranh giới kiểm thử

Xác định rõ:

- Environment được phép thử.
- Tài khoản test và dữ liệu giả lập.
- Yếu tố nào có thể dùng trong test.
- Hành động nào không được thực hiện trên tài khoản thật.
- Ai phê duyệt test có tác động.
- Cách dừng và khôi phục khi test gây khóa tài khoản.
- Cách lưu evidence mà không ghi secret hoặc mã xác thực.

Không dùng tài khoản thật của người khác, recovery code thật hoặc thiết bị cá nhân ngoài phạm vi được phê duyệt để kiểm thử.

## 4. Kiểm thử đăng ký yếu tố (Enrollment)

Enrollment là thời điểm một authenticator được liên kết với tài khoản. Đây là điểm có rủi ro cao vì nếu attacker đã có một session nhưng chưa kiểm soát yếu tố, họ có thể cố đăng ký yếu tố của mình.

### Luồng enrollment an toàn cần xác minh

1. Người dùng đã xác thực bằng phương thức phù hợp với mức rủi ro.
2. Policy yêu cầu re-authentication hoặc step-up khi thêm yếu tố.
3. Hệ thống tạo thông tin đăng ký duy nhất và gắn với đúng tài khoản/session.
4. Người dùng chứng minh quyền kiểm soát authenticator mới.
5. Hệ thống chỉ kích hoạt yếu tố sau khi xác minh thành công.
6. Yếu tố được lưu với trạng thái, loại, thời điểm và metadata tối thiểu cần thiết.
7. Người dùng nhận thông báo về việc thêm yếu tố.
8. Audit log ghi nhận ai, khi nào, qua kênh nào và kết quả ra sao.

### Các test case cơ bản

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| ENR-01 | Người dùng hợp lệ đăng ký yếu tố mới | Enrollment thành công sau proof of possession |
| ENR-02 | Mã xác minh sai | Không kích hoạt yếu tố |
| ENR-03 | Mã xác minh hết hạn | Từ chối và yêu cầu tạo challenge mới |
| ENR-04 | Challenge đã dùng được gửi lại | Từ chối replay |
| ENR-05 | Challenge của tài khoản A dùng cho tài khoản B | Từ chối do ràng buộc account/session |
| ENR-06 | Người dùng hủy giữa chừng | Yếu tố không ở trạng thái active |
| ENR-07 | Session hết hạn trong lúc enrollment | Yêu cầu xác thực lại |
| ENR-08 | Thêm yếu tố từ session có dấu hiệu rủi ro | Step-up hoặc chặn theo policy |
| ENR-09 | Đăng ký trùng một authenticator đã liên kết | Xử lý theo policy, không tạo record không nhất quán |
| ENR-10 | Thông báo sau enrollment | Gửi qua kênh đã xác minh, không chứa secret |

### Kiểm thử TOTP

Với ứng dụng tạo mã TOTP, kiểm tra:

- Secret chỉ hiển thị trong giai đoạn enrollment được bảo vệ.
- Secret được truyền và lưu trữ an toàn; không xuất hiện trong log, analytics hoặc URL.
- QR code chỉ gắn với đúng tài khoản và challenge.
- Yếu tố chỉ active sau khi người dùng nhập mã hợp lệ.
- Mã sai, mã hết hạn hoặc mã ngoài cửa sổ chấp nhận bị từ chối.
- Mã đã dùng không thể replay trong cùng cửa sổ nếu policy yêu cầu chống dùng lại.
- Đồng hồ client lệch trong giới hạn được thiết kế xử lý nhất quán.
- Có giới hạn thử mã và cơ chế chống brute force.
- Việc tạo lại secret làm secret cũ mất hiệu lực theo policy.

Không ghi seed/secret hoặc mã OTP vào test report. Dùng dữ liệu test chuyên dụng và che giá trị nhạy cảm trong evidence.

### Kiểm thử WebAuthn / security key / passkey

Với authenticator dựa trên public-key:

- Registration challenge có tính ngẫu nhiên, dùng một lần và hết hạn.
- RP ID và origin được kiểm tra chính xác.
- Credential public key được gắn với đúng tài khoản.
- Hệ thống xử lý đúng authenticator data và kết quả xác minh chữ ký.
- Credential từ origin không được phép bị từ chối.
- Challenge cũ hoặc response bị sửa đổi bị từ chối.
- User verification được yêu cầu theo policy.
- Credential ID trùng hoặc đăng ký lại được xử lý nhất quán.
- Trạng thái backup/sync của passkey được xử lý theo policy và risk model.
- Người dùng được thông báo khi thêm credential mới.

Không coi một response có cấu trúc đúng là bằng chứng hợp lệ nếu challenge, origin, RP ID hoặc chữ ký không được xác minh.

## 5. Kiểm thử xác thực sau khi đăng ký

Sau enrollment, xác minh yếu tố hoạt động trong các luồng đăng nhập và step-up mà policy yêu cầu.

### Các trường hợp cần thử

- Đăng nhập mới trên thiết bị chưa tin cậy.
- Đăng nhập từ thiết bị đã có session hợp lệ.
- Truy cập tài nguyên nhạy cảm cần step-up authentication.
- Đăng nhập khi yếu tố không khả dụng.
- Người dùng nhập mã sai nhiều lần.
- Người dùng từ chối push.
- Push challenge hết hạn hoặc được approve sau khi hết hạn.
- Một challenge được approve hai lần.
- Challenge được tạo cho một giao dịch nhưng dùng cho giao dịch khác.
- Session bị thu hồi trong lúc challenge đang chờ.

### Push MFA

Kiểm thử đặc biệt các rủi ro:

- Push fatigue: nhiều yêu cầu liên tục khiến người dùng bấm approve theo thói quen.
- Number matching hoặc context matching theo policy.
- Thông tin ứng dụng, thiết bị, vị trí hoặc request context được hiển thị ở mức cần thiết.
- Rate limit và cooldown cho push request.
- Từ chối request không làm hệ thống tự động chuyển sang một phương thức yếu hơn mà không có policy.
- Approve từ thiết bị khác hoặc challenge không gắn với phiên đăng nhập bị từ chối.

Không gửi push lặp không giới hạn trong test. Dùng tài khoản test và giới hạn số lần theo test plan.

## 6. Kiểm thử thay đổi, thêm và gỡ yếu tố

Thay đổi yếu tố thường có rủi ro cao hơn đăng nhập thường, vì nó có thể thay đổi cách tài khoản được bảo vệ trong tương lai.

### Thêm yếu tố thứ hai hoặc yếu tố dự phòng

- Yêu cầu re-authentication phù hợp.
- Có thể yêu cầu xác minh bằng yếu tố đang hoạt động.
- Thông báo cho chủ tài khoản khi thêm thành công.
- Giới hạn số yếu tố theo policy.
- Ghi rõ yếu tố nào là primary, backup hoặc recovery method nếu hệ thống có phân loại.
- Kiểm tra không thể thêm yếu tố chỉ bằng cách biết mật khẩu nếu policy yêu cầu MFA hiện hữu.

### Thay thế yếu tố

Ví dụ người dùng đổi điện thoại và muốn chuyển TOTP:

1. Xác minh danh tính bằng phương thức được policy cho phép.
2. Đăng ký yếu tố mới và xác minh proof of possession.
3. Xác nhận người dùng vẫn có phương án truy cập dự phòng.
4. Thu hồi yếu tố cũ theo quy trình đã định.
5. Kiểm tra session/token cũ có cần thu hồi không.
6. Gửi thông báo về việc thay đổi.
7. Ghi audit event và kết quả.

Thứ tự cụ thể phải tránh cả hai tình huống: thu hồi yếu tố cũ quá sớm khiến chủ tài khoản mất quyền truy cập, hoặc giữ yếu tố cũ hoạt động vô thời hạn sau khi thay thế.

### Gỡ yếu tố

Kiểm thử:

- Người dùng phải xác thực đủ mạnh trước khi gỡ.
- Gỡ yếu tố cuối cùng có bị chặn nếu policy yêu cầu MFA bắt buộc không.
- Có quy trình thay thế hoặc recovery trước khi gỡ.
- Yếu tố đã gỡ không thể dùng để xác thực mới.
- Session và token được xử lý theo policy.
- Thông báo được gửi tới chủ tài khoản.
- Helpdesk/admin không thể gỡ yếu tố ngoài quyền hạn.
- Audit log ghi actor, target, reason, approval và timestamp.

### Bảng test thay đổi yếu tố

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| CHG-01 | Thêm yếu tố khi đã xác thực mạnh | Thành công sau proof of possession |
| CHG-02 | Thêm yếu tố chỉ với session yếu | Yêu cầu step-up hoặc từ chối |
| CHG-03 | Thay yếu tố khi yếu tố cũ còn hoạt động | Theo đúng quy trình xác minh và chuyển đổi |
| CHG-04 | Gỡ yếu tố cuối cùng khi MFA bắt buộc | Chặn hoặc yêu cầu phương án thay thế được duyệt |
| CHG-05 | Gỡ yếu tố từ session hết hạn | Yêu cầu xác thực lại |
| CHG-06 | Admin gỡ yếu tố không thuộc phạm vi | Từ chối và ghi audit |
| CHG-07 | Yếu tố cũ được dùng sau khi thu hồi | Từ chối |
| CHG-08 | Thông báo sau thay đổi | Chủ tài khoản nhận được cảnh báo an toàn |

## 7. Kiểm thử khôi phục quyền truy cập (Account Recovery)

Recovery là một đường xác thực thay thế. Nếu nó yếu hơn MFA thông thường, attacker có thể bỏ qua toàn bộ bảo vệ bằng cách tấn công quy trình hỗ trợ hoặc kênh khôi phục.

### Các nguyên tắc

- Recovery phải có mức đảm bảo phù hợp với giá trị tài khoản và rủi ro.
- Không chỉ dựa vào thông tin dễ đoán hoặc thông tin công khai.
- Không để một kênh yếu tự động thay thế yếu tố mạnh mà không có kiểm soát bổ sung.
- Tách quy trình tự phục vụ với quy trình helpdesk/admin.
- Ghi lại bằng chứng, quyết định và người phê duyệt.
- Thông báo cho chủ tài khoản qua kênh đã xác minh.
- Có thể áp dụng thời gian trì hoãn hoặc giám sát tăng cường với thay đổi rủi ro cao.
- Sau recovery, yêu cầu người dùng đăng ký yếu tố mới và kiểm tra trạng thái bảo vệ.

### Các kịch bản recovery cần thử

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| REC-01 | Mất thiết bị MFA nhưng còn yếu tố dự phòng | Dùng recovery path đã định, không bỏ qua policy |
| REC-02 | Mất toàn bộ yếu tố | Dùng quy trình identity proofing được phê duyệt |
| REC-03 | Recovery code hợp lệ chưa dùng | Chấp nhận một lần và đánh dấu đã dùng |
| REC-04 | Recovery code đã dùng | Từ chối replay |
| REC-05 | Recovery code sai hoặc hết hạn | Từ chối, rate limit và audit |
| REC-06 | Kẻ tấn công yêu cầu helpdesk reset MFA | Helpdesk thực hiện xác minh nhiều bước theo policy |
| REC-07 | Đổi email/số điện thoại recovery | Yêu cầu xác minh và thông báo theo policy |
| REC-08 | Recovery bị bỏ dở | Trạng thái tài khoản không bị mở yếu ngoài ý muốn |
| REC-09 | Recovery thành công | Yếu tố cũ được xử lý và re-enrollment được yêu cầu nếu cần |
| REC-10 | Recovery từ vị trí/thiết bị bất thường | Tăng xác minh, trì hoãn hoặc escalates theo risk policy |

### Recovery code

Recovery code thường là bí mật có khả năng thay thế một yếu tố trong tình huống khẩn cấp. Cần kiểm tra:

- Code được sinh bằng nguồn ngẫu nhiên an toàn.
- Code đủ entropy theo thiết kế.
- Chỉ hiển thị một lần hoặc theo cơ chế được kiểm soát.
- Không lưu dạng plaintext nếu thiết kế yêu cầu hash.
- Mỗi code chỉ dùng một lần.
- Code đã dùng bị đánh dấu atomically để tránh hai request đồng thời cùng thành công.
- Có rate limit và alert cho nhiều lần thử sai.
- Có cách tạo bộ code mới và thu hồi bộ cũ.
- Người dùng được nhắc lưu ở nơi an toàn, không gửi qua email/chat không an toàn.

### Helpdesk-assisted recovery

Helpdesk là một phần của trust boundary. Kiểm thử cần bao gồm:

- Nhân viên có thể xác định đúng người yêu cầu theo quy trình đã duyệt.
- Không chấp nhận chỉ dựa vào caller ID, thông tin cá nhân công khai hoặc áp lực khẩn cấp.
- Có bước xác minh độc lập hoặc phê duyệt kép khi mức rủi ro yêu cầu.
- Quyền reset MFA được giới hạn theo role và phạm vi.
- Nhân viên không thể xem secret hoặc recovery code của người dùng.
- Mọi reset có ticket, rationale, approver và audit trail.
- Có cảnh báo cho người dùng sau khi reset.
- Có escalation khi yêu cầu bất thường hoặc có dấu hiệu social engineering.

Không dùng câu hỏi bảo mật dựa trên thông tin công khai như bằng chứng duy nhất để khôi phục tài khoản có giá trị cao.

## 8. Kiểm thử session, token và thiết bị tin cậy sau thay đổi

Thay đổi MFA có thể không đủ nếu session cũ vẫn tồn tại. Cần kiểm tra quan hệ giữa yếu tố, session và token.

### Các câu hỏi cần xác minh

- Khi yếu tố bị thu hồi, session hiện tại có bị giữ hay thu hồi theo policy?
- Refresh token cũ còn có thể tạo access token mới không?
- Thiết bị đã đánh dấu trusted có còn bypass MFA sau thay đổi rủi ro không?
- Session đăng ký yếu tố có thể được dùng để gỡ yếu tố khác không?
- Reset MFA có buộc xác thực lại ở các phiên quan trọng không?
- Thay đổi recovery email/phone có làm thay đổi trust state không?
- Có thời gian trễ nhất quán giữa việc thu hồi yếu tố và các hệ thống phụ thuộc không?

### Ma trận kiểm thử session

| Sự kiện | Kiểm tra | Kết quả mong đợi theo policy |
|---|---|---|
| Thêm yếu tố mới | Session hiện tại và thông báo | Không tự tạo quyền vượt policy |
| Gỡ yếu tố | Login mới và session hiện tại | Yếu tố gỡ không dùng được; session xử lý đúng policy |
| Reset MFA bởi helpdesk | Access/refresh token | Token/session rủi ro được thu hồi hoặc step-up |
| Đổi recovery channel | Session trên thiết bị khác | Có kiểm soát bổ sung nếu cần |
| Báo mất thiết bị | Credential và trusted device | Yếu tố/thiết bị mất bị vô hiệu hóa trong phạm vi |
| Recovery hoàn tất | Re-enrollment và session | Tài khoản trở lại trạng thái bảo vệ cần thiết |

Không mặc định mọi thay đổi phải logout toàn bộ phiên hoặc giữ nguyên tất cả phiên. Quyết định phải dựa trên threat model, mức rủi ro, loại yếu tố và policy; điều quan trọng là hành vi phải nhất quán và được kiểm thử.

## 9. Kiểm thử bảo mật xuyên suốt vòng đời

Bên cạnh test chức năng, cần kiểm tra các thuộc tính bảo mật.

### Replay và freshness

- Challenge có tính ngẫu nhiên, thời hạn và chỉ dùng một lần.
- OTP hoặc response cũ không thể được phát lại.
- Challenge được gắn với đúng tài khoản, session, origin và mục đích.
- Đồng thời gửi hai request không làm một code dùng một lần được chấp nhận hai lần.

### Rate limiting và brute force resistance

- Giới hạn số lần thử theo tài khoản, yếu tố, IP/device và policy.
- Thời gian chờ không tạo điều kiện khóa tài khoản hàng loạt dễ bị lạm dụng.
- Thông báo lỗi không tiết lộ quá nhiều thông tin về sự tồn tại của tài khoản hoặc yếu tố.
- Có detection cho pattern thử mã bất thường.
- Recovery flow có giới hạn riêng, không chỉ dựa vào login rate limit.

### Phishing và push abuse

- Đánh giá mức phishing resistance của từng loại yếu tố.
- Với WebAuthn/FIDO, xác minh origin/RP binding.
- Với push, kiểm tra number matching/context và giới hạn request.
- Không coi SMS hoặc email OTP là tương đương với authenticator chống phishing.
- Fallback phải được đánh giá theo risk, không tự động hạ mức bảo vệ.

### Storage và transport

- Secret TOTP được bảo vệ khi lưu và truyền.
- Recovery code không bị ghi vào log hoặc analytics.
- Public key, credential metadata và trạng thái được quản lý đúng.
- Không để secret trong URL, browser history, crash dump hoặc error report.
- Phân quyền truy cập database và admin console theo least privilege.

### Error handling

- Lỗi dịch vụ phụ thuộc không tự động chuyển sang bypass MFA.
- Timeout không được hiểu là xác thực thành công.
- Retry không làm challenge dùng một lần được chấp nhận nhiều lần.
- Thông báo lỗi hữu ích nhưng không tiết lộ dữ liệu nhạy cảm.
- Hệ thống có hành vi an toàn khi clock, network hoặc identity provider không khả dụng.

## 10. Kiểm thử khả năng truy cập và trải nghiệm người dùng

MFA phải an toàn nhưng cũng cần dùng được trong các tình huống hợp lệ. Nếu enrollment hoặc recovery quá khó, người dùng và helpdesk có thể tìm cách bỏ qua kiểm soát.

Kiểm tra:

- Hướng dẫn enrollment rõ ràng, có bước xác minh hoàn tất.
- Người dùng hiểu cách thêm yếu tố dự phòng.
- Có phương án phù hợp cho người dùng không thể dùng một loại authenticator nhất định.
- Quy trình hỗ trợ thiết bị trợ năng và phương thức nhập liệu phổ biến.
- Người dùng biết cách xử lý khi mất thiết bị.
- Lỗi không làm mất dữ liệu đã nhập hoặc tạo trạng thái đăng ký mơ hồ.
- Thông báo thành công/thất bại rõ và không tiết lộ secret.
- Hướng dẫn không khuyến khích chia sẻ OTP hoặc recovery code với người khác.

Không tạo fallback yếu chỉ để giải quyết vấn đề usability. Nếu cần phương án thay thế, đánh giá assurance, threat model và cách xác minh tương đương trước khi đưa vào policy.

## 11. Bộ test plan mẫu

Một test plan nên có mục tiêu, phạm vi, điều kiện, dữ liệu, người thực hiện, expected result và evidence.

| Trường | Nội dung |
|---|---|
| Test ID | Định danh duy nhất |
| Objective | Thuộc tính hoặc rủi ro cần xác minh |
| Preconditions | Trạng thái tài khoản, session, yếu tố và policy |
| Test data | Tài khoản/credential giả lập |
| Steps | Các thao tác theo trình tự |
| Expected result | Kết quả bắt buộc |
| Evidence | Audit event, response code, state transition, screenshot đã che dữ liệu |
| Severity | Mức độ ảnh hưởng nếu test thất bại |
| Owner | Người thực hiện |
| Status | Pass / Fail / Blocked / Not tested |

### Ví dụ test case chi tiết: thay điện thoại TOTP

**ID:** CHG-TOTP-REPLACE-01

**Mục tiêu:** Xác minh người dùng thay thiết bị TOTP mà không tạo khoảng trống xác thực hoặc giữ yếu tố cũ hoạt động ngoài policy.

**Preconditions:**

- Tài khoản test có MFA đang bật.
- Thiết bị cũ được liên kết.
- Có session hợp lệ và policy yêu cầu re-authentication khi thay yếu tố.
- Test environment có audit log.
- Có phương án recovery đã được duyệt.

**Steps:**

1. Đăng nhập tài khoản test bằng yếu tố hiện tại.
2. Mở trang quản lý yếu tố.
3. Bắt đầu quy trình thay TOTP.
4. Xác minh hệ thống yêu cầu re-authentication/step-up theo policy.
5. Đăng ký secret mới trên authenticator test.
6. Gửi mã xác minh hợp lệ để chứng minh quyền kiểm soát.
7. Hoàn tất thay thế.
8. Thử đăng nhập bằng yếu tố mới.
9. Thử dùng yếu tố cũ.
10. Kiểm tra session/token hiện có theo policy.
11. Kiểm tra notification và audit event.

**Expected result:**

- Yếu tố mới chỉ active sau proof of possession.
- Yếu tố cũ bị thu hồi theo thời điểm/policy đã định.
- Không có secret hoặc OTP trong log.
- Session/token được xử lý đúng policy.
- Người dùng nhận thông báo về thay đổi.
- Audit log ghi actor, account, action, result và timestamp.

**Evidence:** State transition, audit reference, kết quả login mới/cũ và notification delivery. Không đính kèm secret hoặc OTP thật vào test report.

## 12. Kiểm thử tải, độ tin cậy và phụ thuộc

MFA là một phần của đường đăng nhập. Khi dịch vụ MFA hoặc dependency chậm, người dùng có thể không truy cập được hệ thống.

Kiểm thử:

- Độ trễ enrollment và authentication dưới tải đại diện.
- Tỷ lệ timeout của SMS/push/email provider nếu được sử dụng.
- Khả năng xử lý burst khi nhiều người đăng nhập đầu giờ.
- Queue, retry và backoff của notification provider.
- Hành vi khi identity provider hoặc database tạm thời không khả dụng.
- Khả năng phục hồi sau outage mà không tạo replay hoặc bypass.
- Đồng bộ thời gian cho TOTP và hệ thống xác minh.
- Cơ chế dự phòng đã được phê duyệt và tác động của nó tới assurance.

Không tạo tải hoặc gửi SMS/push thật quy mô lớn nếu chưa có môi trường và giới hạn test được phê duyệt. Dùng sandbox/mock provider khi phù hợp.

### Failure mode cần mô phỏng

| Failure mode | Hành vi mong đợi |
|---|---|
| Push provider chậm | Challenge giữ trạng thái pending có TTL; không tự approve |
| SMS/email provider lỗi | Thông báo lỗi rõ; chỉ dùng fallback theo policy |
| Database MFA tạm mất | Fail theo chế độ đã định; không bỏ qua MFA |
| Clock drift | TOTP xử lý theo cửa sổ được thiết kế, có giám sát |
| Audit pipeline chậm | Không làm mất event; có queue/retry an toàn |
| Session store lỗi | Không coi session không xác minh được là trusted |
| Recovery service unavailable | Không reset yếu tố bằng đường vòng |

## 13. Kiểm thử trước rollout

Trước khi bật cho người dùng thật, cần xác nhận cả chức năng, bảo mật, vận hành và hỗ trợ.

### Readiness checklist

- [ ] Threat model và scope đã được review.
- [ ] Enrollment, authentication, change, removal và recovery có test case.
- [ ] Các yếu tố hỗ trợ được kiểm tra riêng theo loại.
- [ ] Replay, brute force, rate limit và challenge expiry đã được thử.
- [ ] Session/token revocation behavior đã được xác minh.
- [ ] Helpdesk/admin workflow đã được kiểm tra quyền và audit.
- [ ] Recovery path có phương án dự phòng an toàn.
- [ ] Accessibility và usability được đánh giá.
- [ ] Notification và audit log hoạt động.
- [ ] Dashboard và alert cho lỗi enrollment/authentication có sẵn.
- [ ] Support runbook và escalation roster đã được cập nhật.
- [ ] Rollback/kill switch đã được kiểm thử.
- [ ] Có pilot cohort và tiêu chí dừng.
- [ ] Có người chịu trách nhiệm rollout và quyết định tiếp tục.

### Gate trước production

Không triển khai rộng nếu còn lỗi critical như:

- Người chưa chứng minh quyền kiểm soát có thể thêm yếu tố.
- Recovery có thể bypass xác minh danh tính.
- Yếu tố đã thu hồi vẫn được chấp nhận.
- Challenge hoặc recovery code có thể replay.
- Có thể vô hiệu hóa MFA bằng quyền helpdesk quá rộng.
- Session/token không được xử lý theo policy sau compromise.
- Hệ thống fail-open khi dependency MFA gặp lỗi mà không có quyết định risk được phê duyệt.

## 14. Chiến lược rollout theo giai đoạn

MFA rollout cần giảm rủi ro khóa nhầm người dùng và hạn chế khả năng attacker lợi dụng giai đoạn chuyển tiếp.

### Các giai đoạn gợi ý

| Giai đoạn | Phạm vi | Mục tiêu |
|---|---|---|
| **Lab / test** | Tài khoản và môi trường test | Kiểm tra chức năng, security và failure mode |
| **Internal pilot** | Nhân viên/nhóm được chọn | Xác minh hướng dẫn, support và telemetry |
| **Opt-in cohort** | Nhóm người dùng tự nguyện hoặc nhóm có readiness | Thu thập feedback và đo tỷ lệ hoàn tất |
| **Risk-based rollout** | Nhóm tài khoản hoặc hành động rủi ro cao | Ưu tiên bảo vệ tài khoản quan trọng |
| **Progressive enforcement** | Mở rộng theo cohort và điều kiện | Tăng coverage có kiểm soát |
| **Steady state** | Phạm vi mục tiêu | Theo dõi, xử lý exception và cải tiến |

Thứ tự và quy mô cohort cần dựa trên risk model, readiness và khả năng hỗ trợ. Không chọn phần trăm rollout tùy ý nếu chưa biết lưu lượng, năng lực support và tác động khi người dùng gặp lỗi.

### Rollout theo cohort

Có thể phân cohort theo:

- Nhóm nhân viên hoặc người dùng nội bộ.
- Nhóm admin/privileged accounts.
- Service hoặc tenant.
- Loại authenticator.
- Nhóm người dùng có thiết bị tương thích.
- Mức rủi ro và khả năng hỗ trợ.

Privileged account thường cần mức bảo vệ cao và rollout có kiểm soát riêng. Không dùng pilot của người dùng thông thường để suy ra rằng quy trình bảo vệ admin đã đạt yêu cầu.

## 15. Telemetry và chỉ số theo dõi rollout

Theo dõi cả mức adoption, chất lượng xác thực, lỗi và dấu hiệu tấn công.

| Chỉ số | Ý nghĩa | Cần phân đoạn theo |
|---|---|---|
| Enrollment start/completion rate | Tỷ lệ bắt đầu và hoàn tất đăng ký | Cohort, authenticator, platform |
| Enrollment failure rate | Lỗi trong quá trình liên kết yếu tố | Step, error category |
| MFA challenge success rate | Tỷ lệ challenge được hoàn tất | Method, risk group |
| Challenge abandonment | Người dùng bỏ dở challenge | Method, device, step |
| Recovery request rate | Tần suất yêu cầu khôi phục | Cohort, reason |
| Recovery success/failure | Kết quả recovery | Path, approval type |
| Helpdesk reset rate | Số lần cần hỗ trợ reset | Team, reason, trend |
| Factor replacement rate | Tần suất thay yếu tố | Method, device lifecycle |
| Replay/rate-limit events | Dấu hiệu thử lại hoặc lạm dụng | Account, source, time window |
| Lockout rate | Tài khoản bị khóa do MFA | Cohort, reason |
| Notification delivery | Push/SMS/email được gửi/nhận | Provider, latency, failure |
| Support contact rate | Yêu cầu hỗ trợ liên quan MFA | Cohort, issue type |

### Nguyên tắc telemetry

- Định nghĩa mẫu số và cửa sổ đo cho từng metric.
- Không coi enrollment thấp tự động là người dùng chống đối; có thể do thiết bị, hướng dẫn hoặc lỗi hệ thống.
- Phân biệt lỗi người dùng, lỗi provider, lỗi cấu hình và dấu hiệu tấn công.
- Không ghi OTP, secret, recovery code hoặc dữ liệu nhạy cảm vào analytics.
- Giới hạn quyền truy cập dashboard và thời gian lưu theo policy.
- Đối chiếu metric với support feedback và test evidence.

## 16. Điều kiện dừng, rollback và exception

Rollback MFA cần thận trọng: tắt một kiểm soát bảo mật diện rộng có thể tạo rủi ro lớn hơn sự cố rollout. Vì vậy, chuẩn bị phương án trước và ưu tiên khắc phục có phạm vi hẹp.

### Stop conditions

- Tỷ lệ người dùng hợp lệ không thể xác thực vượt ngưỡng được phê duyệt.
- Recovery flow có dấu hiệu bypass identity proofing.
- Yếu tố bị thu hồi vẫn được chấp nhận.
- Phát hiện replay, enrollment trái phép hoặc reset bất thường.
- Notification provider lỗi trên diện rộng khiến challenge không thể hoàn tất.
- Helpdesk queue vượt khả năng xử lý an toàn.
- Audit hoặc telemetry không đủ để theo dõi thay đổi rủi ro.
- Có ảnh hưởng ngoài dự kiến tới tài khoản đặc quyền hoặc hệ thống quan trọng.

Ngưỡng phải được xác định trước rollout theo baseline, service criticality và khả năng support; không dùng một con số chung cho mọi tổ chức.

### Phương án phản ứng

1. Tạm dừng mở rộng cohort mới.
2. Giữ nguyên các kiểm soát đang hoạt động an toàn.
3. Xác định lỗi thuộc cohort, authenticator, provider hay policy.
4. Dùng phương án fallback đã được phê duyệt và có assurance phù hợp.
5. Chỉ tắt hoặc nới policy khi có risk owner và approval đúng thẩm quyền.
6. Thông báo người dùng và support theo audience.
7. Thu thập evidence và xác minh trạng thái tài khoản.
8. Chỉ tiếp tục rollout khi stop condition được giải quyết và gate được đánh giá lại.

### Exception management

Một số người dùng có thể không thể sử dụng phương thức MFA tiêu chuẩn trong thời gian nhất định. Exception cần:

- Lý do cụ thể và phạm vi tài khoản.
- Người phê duyệt có thẩm quyền.
- Biện pháp bù trừ tương xứng.
- Thời hạn hết hiệu lực.
- Owner theo dõi và ngày review.
- Audit trail và thông báo liên quan.

Không tạo exception vĩnh viễn hoặc cho phép helpdesk tự bỏ MFA mà không có review.

## 17. Mẫu test plan và rollout record

### Test plan YAML

~~~yaml
test_plan:
  id: MFA-LIFECYCLE-TEST-004
  scope: "General MFA lifecycle"
  environment: "approved-test-environment"
  owner: "Identity security team"
  objectives:
    - "Verify enrollment proof of possession"
    - "Verify factor replacement and revocation"
    - "Verify recovery identity proofing"
    - "Verify session and token handling"
  methods:
    - "TOTP"
    - "WebAuthn"
    - "Push"
  test_groups:
    - enrollment
    - authentication
    - factor_change
    - factor_removal
    - recovery
    - session_revocation
    - abuse_resistance
  exit_criteria:
    - "No critical bypass"
    - "All factor changes have audit evidence"
    - "Recovery meets approved assurance policy"
    - "Session behavior matches policy"
  evidence_location: "approved-test-evidence-store"
  secrets_in_evidence: false
~~~

### Rollout record YAML

~~~yaml
rollout:
  id: MFA-ROLLOUT-004
  owner: "Identity platform owner"
  policy_version: "approved-policy-version"
  cohorts:
    - name: "internal-pilot"
      entry_gate: "Readiness and support coverage approved"
      status: planned
    - name: "privileged-accounts"
      entry_gate: "Strong authenticator and recovery controls verified"
      status: planned
    - name: "general-users"
      entry_gate: "Pilot metrics and stop conditions reviewed"
      status: planned
  monitoring:
    metrics:
      - enrollment_completion
      - authentication_failure
      - recovery_request_rate
      - helpdesk_reset_rate
      - suspicious_factor_change
    review_owner: "Security operations"
  stop_conditions:
    - "Unauthorized factor enrollment"
    - "Recovery bypass"
    - "Revoked factor accepted"
    - "Material authentication outage"
  rollback:
    mode: "Pause cohort expansion; use approved recovery/fallback"
    approver: "Risk owner"
  communications:
    owner: "Identity communications lead"
    support_runbook: "approved-runbook-reference"
~~~

Các giá trị trong mẫu là placeholder. Không đưa secret, mã OTP hoặc recovery code vào test plan hay rollout record.

## 18. Ví dụ thực hành tổng hợp

### Tình huống

Một tổ chức chuẩn bị bật MFA cho nhóm người dùng nội bộ. Pilot cho thấy enrollment TOTP thành công, nhưng một số người dùng đổi điện thoại không thể truy cập tài khoản. Helpdesk đề nghị reset MFA sau khi xác minh qua email công ty.

### Câu hỏi cần giải quyết

1. Enrollment đã kiểm tra proof of possession và challenge expiry chưa?
2. Quy trình thay điện thoại có xác minh bằng yếu tố hiện tại hoặc recovery path được duyệt không?
3. Email công ty có phải bằng chứng đủ mạnh theo threat model không?
4. Helpdesk có quyền reset MFA tới đâu?
5. Reset có thu hồi session/token hoặc yếu tố cũ theo policy không?
6. Người dùng có được thông báo và yêu cầu đăng ký yếu tố mới không?
7. Có thể mở rộng pilot khi recovery path chưa được kiểm chứng không?

### Cách xử lý

- Tạm dừng mở rộng nếu recovery là critical gap.
- Dùng test account để tái hiện luồng thay thiết bị.
- Review identity proofing và helpdesk authorization.
- Thiết kế recovery path có mức đảm bảo phù hợp.
- Kiểm thử revocation, session/token và notification.
- Đào tạo helpdesk theo quy trình đã phê duyệt.
- Chạy lại test và review evidence trước khi mở cohort tiếp theo.

Không nên bỏ MFA toàn bộ chỉ vì một nhóm người dùng gặp lỗi nếu có thể giới hạn phạm vi và sửa recovery flow an toàn. Ngược lại, không tiếp tục rollout chỉ vì tỷ lệ enrollment tốt trong khi recovery chưa được bảo vệ.

## 19. Những lỗi thường gặp khi kiểm thử và triển khai MFA

| Lỗi | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ test login thành công | Bỏ sót enrollment, change và recovery bypass | Test toàn bộ lifecycle |
| Yếu tố active trước proof of possession | Attacker có thể liên kết yếu tố không kiểm soát | Chỉ activate sau xác minh |
| Recovery yếu hơn MFA | Recovery trở thành đường vòng chiếm tài khoản | Đánh giá assurance và identity proofing |
| Helpdesk reset không có audit | Không truy nguyên được thay đổi trái phép | Least privilege, approval và audit |
| Không thu hồi yếu tố cũ | Thiết bị mất vẫn xác thực được | Kiểm tra revocation và session |
| Không test replay/rate limit | OTP/recovery code có thể bị lạm dụng | Test freshness, one-time use và abuse controls |
| Rollout toàn bộ cùng lúc | Lỗi cấu hình ảnh hưởng diện rộng | Cohort, gate và stop conditions |
| Dùng SMS/email làm fallback mặc định | Hạ mức bảo vệ ngoài risk policy | Đánh giá từng phương thức và assurance |
| Không có support readiness | Người dùng bị khóa và helpdesk quá tải | Runbook, roster và pilot |
| Tắt MFA khi provider lỗi | Tạo fail-open trên diện rộng | Fallback đã phê duyệt và risk owner |
| Không đo recovery/reset | Bỏ qua tín hiệu lạm dụng | Telemetry và review định kỳ |
| Chỉ đo enrollment completion | Không thấy yếu tố có an toàn và dùng được không | Kết hợp security, reliability và usability |

## 20. Bài tập tự kiểm tra

**Câu 1.** Người dùng có session đăng nhập hợp lệ nhưng không có yếu tố MFA hiện tại. Họ có thể thêm một authenticator mới chỉ bằng session đó không?

**Gợi ý:** Phải theo policy và risk model. Với thay đổi nhạy cảm, cần re-authentication hoặc step-up đủ mạnh; không mặc định session hiện tại là bằng chứng đủ để thay đổi yếu tố.

**Câu 2.** Người dùng đã dùng recovery code thành công. Có thể dùng lại code đó không?

**Gợi ý:** Không. Recovery code phải là one-time use; hệ thống cần đánh dấu đã dùng một cách nguyên tử để chống request đồng thời.

**Câu 3.** Helpdesk xác minh người gọi bằng một thông tin cá nhân dễ tìm thấy trên mạng. Có đủ để reset MFA không?

**Gợi ý:** Không. Cần identity proofing theo policy, quyền giới hạn, approval phù hợp và audit trail; thông tin công khai không nên là bằng chứng duy nhất.

**Câu 4.** Đã gỡ authenticator cũ nhưng refresh token của session cũ vẫn hoạt động. Điều gì cần kiểm tra?

**Gợi ý:** Kiểm tra policy về session/token revocation sau thay đổi yếu tố, mức rủi ro và thời gian đồng bộ giữa các hệ thống. Không kết luận chỉ từ việc yếu tố cũ đã bị gỡ.

**Câu 5.** Enrollment completion rate cao nhưng recovery request và helpdesk reset tăng mạnh. Có nên tiếp tục rollout không?

**Gợi ý:** Chưa nên mở rộng tự động. Phân tích cohort, loại lỗi, nguyên nhân recovery và khả năng helpdesk. Đánh giá stop condition và readiness trước khi tiếp tục.

## 21. Checklist hoàn tất kiểm thử và rollout MFA

- [ ] Scope, threat model và ranh giới kiểm thử được xác định.
- [ ] Enrollment chỉ active sau proof of possession.
- [ ] TOTP, push và public-key authenticator được test theo đặc tính riêng.
- [ ] Challenge expiry, replay và rate limiting được kiểm tra.
- [ ] Thêm, thay thế và gỡ yếu tố có step-up phù hợp.
- [ ] Yếu tố cũ bị thu hồi theo policy và không còn được chấp nhận.
- [ ] Recovery code one-time use, có bảo vệ và không lộ trong log.
- [ ] Helpdesk/admin reset có identity proofing, least privilege và audit.
- [ ] Session, refresh token và trusted device được xử lý đúng sau thay đổi.
- [ ] Có kiểm thử mất thiết bị, đổi recovery channel và recovery bị gián đoạn.
- [ ] Accessibility và usability được đánh giá.
- [ ] Dependency failure không tự động làm MFA fail-open.
- [ ] Có telemetry, dashboard, alert và support runbook.
- [ ] Pilot cohort có readiness gate và owner.
- [ ] Stop conditions, fallback và rollback được phê duyệt, kiểm thử.
- [ ] Exception có scope, approver, expiry và review.
- [ ] Evidence không chứa OTP, secret hoặc recovery code.
- [ ] Chỉ mở rộng khi critical security gaps đã được xử lý.

**Đầu ra của một đợt kiểm thử và triển khai MFA tốt** là bằng chứng rằng người dùng hợp lệ có thể đăng ký, sử dụng, thay đổi và khôi phục yếu tố một cách an toàn; yếu tố bị thu hồi không còn quyền xác thực; quy trình helpdesk không trở thành đường vòng; và tổ chức có thể mở rộng theo cohort với telemetry, support, điều kiện dừng và phương án dự phòng rõ ràng.
