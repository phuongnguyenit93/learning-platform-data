# Đặt lại MFA qua bộ phận hỗ trợ và bằng chứng xác minh danh tính

## 1. Tình huống: khi người dùng mất toàn bộ yếu tố xác thực

Một nhân viên bị mất điện thoại chứa ứng dụng TOTP, đồng thời không tìm được khóa bảo mật dự phòng. Họ vẫn biết mật khẩu nhưng không thể hoàn tất xác thực đa yếu tố (Multi-Factor Authentication — **MFA**). Nhân viên gọi bộ phận hỗ trợ và đề nghị: “Hãy tắt MFA giúp tôi để đăng nhập lại”.

Nếu nhân viên hỗ trợ chỉ hỏi họ tên, ngày sinh, mã nhân viên hoặc gửi mã đến một số điện thoại **mới do người gọi cung cấp**, kẻ mạo danh biết các thông tin này có thể chiếm tài khoản. Ngược lại, nếu tổ chức không có quy trình khôi phục hợp lệ, người dùng thật có thể mất quyền làm việc trong thời gian dài.

Vấn đề không phải chỉ là tìm một cách **mở khóa**; vấn đề là **xác định người yêu cầu có đúng là chủ thể được quyền kiểm soát tài khoản hay không**, sau đó **chỉ cấp quyền đủ để khôi phục authenticator**, không tự động bỏ toàn bộ MFA.

Bài này thuộc chương **Khôi phục quyền truy cập** trong module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là kiến thức **bảo mật xác thực tổng quát**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay sản phẩm định danh.

**Sau bài học, bạn có thể:**

1. Phân biệt **xác thực**, **xác minh danh tính**, **chứng minh quyền kiểm soát tài khoản** và **đặt lại/ràng buộc lại MFA**.
2. Xác định rủi ro khi bộ phận hỗ trợ trở thành đường vòng của phương thức MFA mạnh.
3. Đánh giá chất lượng, tính độc lập và giới hạn của các loại bằng chứng xác minh.
4. Thiết kế luồng tiếp nhận, phân loại, xác minh, phê duyệt, cấp quyền khôi phục hạn chế và đăng ký authenticator mới.
5. Xử lý riêng trường hợp còn yếu tố dự phòng, mất hết yếu tố, nghi bị chiếm tài khoản và tài khoản đặc quyền.
6. Bảo vệ phiên/token, credential cũ, dữ liệu cá nhân, log và kênh thông báo.
7. Kiểm thử hành vi an toàn trước social engineering, deepfake, chiếm kênh liên lạc, lạm dụng nội bộ và các yêu cầu đồng thời.

> **Nguyên tắc cốt lõi:** Bộ phận hỗ trợ không được **tự thay thế một bằng chứng xác thực mạnh bằng thông tin cá nhân dễ biết**. Khôi phục phải là một quy trình bảo mật độc lập, có bằng chứng phù hợp với rủi ro, giới hạn quyền, kiểm toán và khả năng từ chối khi không đủ cơ sở.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Điều không thể tự suy ra |
| --- | --- | --- | --- |
| **Authentication — xác thực** | Người yêu cầu có kiểm soát authenticator đã gắn với tài khoản không? | Chữ ký WebAuthn, TOTP hợp lệ, mật khẩu | Người đó đã được kiểm tra danh tính pháp lý |
| **Identity proofing — xác minh danh tính** | Bằng chứng có đủ để gắn một danh tính ngoài đời với một hồ sơ không? | Đối chiếu chứng cứ danh tính qua quy trình đã được phê duyệt | Người đó kiểm soát credential đã đăng ký |
| **Account ownership/entitlement — quyền kiểm soát tài khoản** | Chủ thể được xác minh có đúng là người được phép khôi phục **tài khoản này** không? | Liên kết với hồ sơ gốc, nhân sự/khách hàng, quyết định cấp quyền | Có thể đặt lại tùy ý mọi tài khoản cùng tên |
| **Authenticator rebinding — ràng buộc lại** | Một phương thức mới có được gắn an toàn với tài khoản sau khôi phục không? | Đăng ký passkey mới, seed TOTP mới | Mọi phiên cũ đã được thu hồi |

**Ví dụ:** Một ảnh giấy tờ thật có thể góp phần vào quy trình xác minh danh tính, nhưng không chứng minh người đang gửi ảnh là chủ sở hữu giấy tờ hoặc là chủ tài khoản. Tương tự, một người có quyền truy cập hộp thư chưa chắc có quyền quản lý MFA của tài khoản, nhất là khi hộp thư đã bị chiếm.

### 2.1. Identity proofing khác Authentication Assurance Level

NIST phân biệt **Identity Assurance Level (IAL)**, liên quan quá trình kiểm tra và gắn danh tính, với **Authentication Assurance Level (AAL)**, liên quan phương thức và bằng chứng xác thực. Một lần kiểm tra giấy tờ trong quy trình hỗ trợ **không tự tạo một authentication event AAL2 hoặc AAL3**.

Một tài khoản **chưa từng được identity-proofing** có thể không có bộ dữ liệu gốc đáng tin để đối chiếu giấy tờ. Khi đó, việc bất ngờ yêu cầu người gọi gửi ảnh giấy tờ **không tự giải quyết bài toán chứng minh quyền kiểm soát tài khoản**. Phải chọn con đường khôi phục dựa trên bằng chứng và lịch sử ràng buộc thật sự có sẵn.

### 2.2. Đặt lại MFA khác đăng nhập bằng MFA

- **Đăng nhập:** verifier kiểm tra các yếu tố đã đăng ký rồi cấp phiên theo policy.
- **Thêm yếu tố:** cần chứng minh quyền thay đổi và quyền kiểm soát authenticator mới.
- **Đặt lại MFA:** có thể thu hồi hoặc vô hiệu phương thức cũ và cho phép đăng ký mới khi người dùng không thể dùng phương thức hiện hữu.
- **Khôi phục tài khoản:** là quy trình đặc biệt để tái thiết lập tin cậy khi bằng chứng thông thường không khả dụng.

Một **recovery authorization** có thể chỉ cho phép **đăng ký lại authenticator**, không được mặc định dùng để truy cập email, dữ liệu tài chính hay quyền quản trị. Đây là cách giảm thiểu thiệt hại khi quy trình recovery bị lạm dụng.

## 3. Mô hình đe dọa: ai sẽ lợi dụng bộ phận hỗ trợ?

| Đối tượng / tình huống | Đường tấn công | Hậu quả | Kiểm soát tương ứng |
| --- | --- | --- | --- |
| **Người mạo danh bên ngoài** | Gọi điện dùng thông tin công khai hoặc thông tin rò rỉ | Thêm authenticator của họ vào tài khoản | Xác minh nhiều nguồn độc lập, liên kết hồ sơ gốc |
| **Kẻ chiếm email hoặc số điện thoại** | Nhận thông báo/mã khôi phục, xin reset MFA | Đổi credential bằng kênh đã bị xâm phạm | Không coi một kênh liên lạc là bằng chứng đủ trong mọi trường hợp |
| **SIM swap/chiếm số** | Chiếm quyền nhận SMS/thoại | Dùng mã gửi đến số cũ hoặc mới | Đánh giá rủi ro PSTN, kiểm tra thay đổi số, dùng phương thức mạnh hơn |
| **Social engineering** | Gây áp lực “sếp cần gấp”, “hệ thống đang lỗi” | Nhân viên bỏ bước xác minh | Checklist bắt buộc, đào tạo và quyền từ chối/escalate |
| **Deepfake hoặc giấy tờ giả** | Dùng âm thanh/video/ảnh giả khi hỗ trợ từ xa | Qua kiểm tra ngoại hình/giọng nói đơn giản | Không dựa vào gọi video hoặc giọng nói như bằng chứng duy nhất |
| **Người nội bộ lạm quyền** | Tự phê duyệt reset hoặc sửa hồ sơ xác minh | Chiếm quyền tài khoản / xóa dấu vết | Phân quyền tối thiểu, tách nhiệm vụ, audit bất biến phù hợp |
| **Kẻ có session đã bị chiếm** | Dùng cookie cũ để mở yêu cầu reset | Khóa mới được gắn dưới session không còn tin cậy | Reauthentication, kiểm tra rủi ro, revoke khi nghi chiếm |
| **Người dùng hợp lệ bị mất hết yếu tố** | Không thể xuất trình bằng chứng đăng nhập thường | Bị khóa tài khoản, gián đoạn hoạt động | Recovery đã thiết kế trước, phương án thay thế tiếp cận được |
| **Lỗi đồng bộ hệ thống** | Reset xong nhưng authenticator cũ còn dùng được ở một verifier khác | Song song hai chủ thể có quyền truy cập | Trạng thái credential có thẩm quyền, kiểm thử revocation/failover |

**Tài khoản đặc quyền, chủ doanh nghiệp, người có quyền chi trả hay quản trị định danh** là mục tiêu đặc biệt hấp dẫn. Chính sách khôi phục của họ thường cần phê duyệt và giám sát chặt hơn tài khoản phổ thông; nhưng mọi mức đều cần chứng minh đúng chủ thể trước khi ràng buộc phương thức mới.

## 4. Bằng chứng nào đáng tin, và chúng chứng minh điều gì?

Không có một câu hỏi hoặc một giấy tờ nào phù hợp cho mọi người dùng. Bằng chứng phải được đánh giá theo **nguồn gốc, độ tin cậy, tính hiện hành, sự độc lập và khả năng liên kết với hồ sơ tài khoản ban đầu**.

| Bằng chứng hoặc kênh | Giá trị có thể có | Giới hạn / lưu ý |
| --- | --- | --- |
| **Authenticator dự phòng đã đăng ký** | Có thể cung cấp bằng chứng xác thực mạnh | Phải còn ACTIVE và được verifier xác minh đúng |
| **Recovery code đã phát trước** | Chứng minh người yêu cầu có mã khôi phục tương ứng | Cần entropy cao, một lần dùng, giới hạn thử; không tự là xác minh danh tính pháp lý |
| **Liên hệ đến kênh đã đăng ký trước** | Có thể hỗ trợ kiểm tra, cảnh báo hoặc callback | Kênh có thể bị chiếm; voicemail, SIM swap, email compromise |
| **Hồ sơ nhân sự/khách hàng đã xác minh trước** | Nguồn tham chiếu có thẩm quyền về quan hệ với tổ chức | Phải kiểm tra hồ sơ gốc, trạng thái hiệu lực và quyền truy cập; dữ liệu biết trước có thể bị lộ |
| **Giấy tờ danh tính có kiểm tra tính xác thực** | Có thể hỗ trợ identity proofing trong quy trình phù hợp | Ảnh gửi tự do dễ bị giả; cần liên kết người xuất trình với hồ sơ tài khoản |
| **Xác minh trực tiếp có giám sát** | Có thể hỗ trợ đối chiếu bằng chứng trong chính sách được phê duyệt | Nhân viên phải được đào tạo; quan sát một mình không đủ khi nguy cơ cao |
| **Cuộc gọi video, giọng nói, ảnh selfie** | Có thể là một tín hiệu hoặc một phần của quy trình proofing được thiết kế | Có thể bị giả mạo hoặc tái sử dụng; không mặc định là yếu tố MFA |
| **Sự chấp thuận của quản lý** | Có thể xác nhận nhu cầu nghiệp vụ và thẩm quyền phục hồi | Không thay thế chứng minh người nhận quyền là chủ thể đúng |
| **Ngày sinh, địa chỉ, mã nhân viên, câu hỏi bảo mật** | Giúp định tuyến hồ sơ khi được phép | Dễ biết/đánh cắp; **không nên coi là bằng chứng đủ để reset MFA** |
| **IP quen / thiết bị quen** | Tín hiệu rủi ro bổ trợ | Không tự là yếu tố xác thực, có thể bị giả mạo hoặc chiếm endpoint |

### 4.1. Bằng chứng độc lập không chỉ là “hai câu hỏi”

Hỏi ngày sinh rồi hỏi địa chỉ có thể giống hai bước, nhưng cả hai đều dựa vào **thông tin cá nhân đã lưu**, có thể lấy từ cùng một nguồn rò rỉ. Hai OTP gửi đến **cùng hộp thư vừa bị chiếm** cũng không mang hai kênh bảo vệ độc lập.

Khi chính sách yêu cầu nhiều nguồn, hãy kiểm tra chúng có thực sự **giảm rủi ro chung** không. Ví dụ, một bằng chứng đã phát hành trước và lưu ngoại tuyến có thể bổ trợ cho đối chiếu hồ sơ, trong khi hai mã gửi vào cùng kênh không giải quyết được việc kênh đã mất kiểm soát.

### 4.2. “Chủ sở hữu giấy tờ” chưa chắc là “chủ tài khoản”

Quy trình phải giải quyết hai mối liên kết:

1. **Người đang liên hệ ↔ danh tính được kiểm chứng.**
2. **Danh tính được kiểm chứng ↔ đúng tài khoản và quyền khôi phục.**

Thiếu bước thứ hai, người có tên tương tự hoặc người không còn thuộc tổ chức vẫn có thể được reset nhầm tài khoản. Đối với nhân viên, phải kiểm tra **trạng thái nhân sự và quyền hiện hành**, không chỉ có thẻ nhân viên cũ.

### 4.3. Nhận diện tình huống không có đủ bằng chứng

Nếu không còn authenticator, recovery code, kênh tin cậy và hồ sơ đủ đáng tin để liên kết, **không thể tạo sự chắc chắn chỉ bằng một cuộc gọi**. Quyết định đúng có thể là:

- Từ chối cấp quyền ngay;
- Chuyển sang proofing lại qua quy trình có thẩm quyền nếu đã có mô hình danh tính phù hợp;
- Yêu cầu hiện diện tại điểm hỗ trợ hoặc quy trình xác minh bổ sung được phê duyệt;
- Giữ tài khoản ở trạng thái hạn chế và cung cấp đường khiếu nại/hỗ trợ tiếp theo.

**Không phát minh một đường tắt yếu** chỉ để đạt chỉ tiêu thời gian xử lý.

## 5. Phân luồng trước khi mở quy trình reset

Người dùng nói “mất MFA” có thể đang gặp nhiều trường hợp:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu mất MFA"] --> B{"Tài khoản còn authenticator hợp lệ?"}
    B -- "Có" --> C["Xác thực lại bằng phương thức dự phòng"]
    C --> D["Thêm/xác minh phương thức mới"]
    D --> E["Thu hồi phương thức bị mất theo policy"]
    B -- "Không" --> F{"Có recovery method đã đăng ký và đáp ứng policy?"}
    F -- "Có" --> G["Xác minh bằng chứng recovery + giới hạn thử"]
    F -- "Không" --> H["Chuyển hỗ trợ xác minh danh tính và quyền tài khoản"]
    G --> I{"Bằng chứng đủ và rủi ro chấp nhận được?"}
    H --> I
    I -- "Không" --> J["Từ chối, tạm giữ hoặc escalation có kiểm soát"]
    I -- "Có" --> K["Cấp quyền recovery hạn chế, ngắn hạn"]
    K --> L["Đăng ký và xác minh authenticator mới"]
    L --> M["Thu hồi yếu tố cũ + kiểm tra phiên và thông báo"]
```

**Nếu còn một phương thức dự phòng đủ tin cậy, ưu tiên dùng nó để xác thực lại.** Đó thường là luồng quản lý authenticator bình thường, không cần biến mọi trường hợp đổi điện thoại thành kiểm tra giấy tờ qua help desk.

Khi nghi thiết bị đã bị chiếm, đánh giá quyền của phương thức còn hoạt động trước khi dùng nó làm bằng chứng; có thể phải tạm ngưng hoặc chuyển sang recovery an toàn.

## 6. Quy trình help desk có kiểm soát từ đầu đến cuối

Quy trình sau là **mô hình tham chiếu**. Các tổ chức phải chọn mức kiểm tra theo loại tài khoản, thông tin đã thu thập hợp pháp, yêu cầu assurance và chính sách nội bộ. Không coi đây là danh sách được phép bỏ bớt tùy ý.

### Bước 1 — Tiếp nhận qua kênh chính thức, tạo case

- Người dùng đi qua **kênh hỗ trợ đã công bố**, không nhấn liên kết do người lạ tự gửi.
- Nhân viên xác nhận loại yêu cầu: mất một yếu tố, mất tất cả, đổi thiết bị, bị khóa do lỗi hay nghi chiếm tài khoản.
- Tạo **case ID không đoán được**, ghi thời điểm, nhóm thao tác và tham chiếu tài khoản; không xin mật khẩu hay OTP của người dùng.
- Không tự dựa vào **Caller ID**, địa chỉ email hiển thị hoặc tên tài khoản do người gọi khai để xác nhận danh tính.
- Kiểm tra tài khoản có bị khóa, bị thu hồi, có cảnh báo gian lận hoặc đang trong sự cố hay không.

### Bước 2 — Phân loại rủi ro và chọn chính sách

| Dấu hiệu | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| Người dùng còn một authenticator dự phòng | Có thể dùng kênh xác thực thường | Reauthentication, thêm mới trước khi thu hồi cũ |
| Mất hết nhưng có recovery code đã phát trước | Có bằng chứng khôi phục riêng | Xác minh một lần, giới hạn thử, cấp quyền khôi phục hạn chế |
| Tài khoản quản trị / tài chính / danh tính | Tác động rất cao nếu reset nhầm | Quy trình thẩm tra chặt, tách nhiệm vụ, phê duyệt bổ sung |
| Vừa đổi số điện thoại/email recovery | Có dấu hiệu chiếm kênh | Không dùng ngay kênh mới làm bằng chứng duy nhất |
| Yêu cầu gấp bất thường, thúc ép bỏ bước | Có thể là social engineering | Tuân thủ checklist, chuyển người có thẩm quyền |
| Tài khoản đang bị điều tra hoặc đã thu hồi | Có lý do không cấp quyền | Tạm giữ/từ chối; phối hợp ứng phó |

**Thời gian khẩn cấp không tự tạo thẩm quyền.** Nếu cần xử lý ngoại lệ, ngoại lệ phải được xác định trước, giới hạn quyền và có audit.

### Bước 3 — Xác minh danh tính và liên kết tài khoản

Nhân viên hỗ trợ thực hiện **bộ kiểm tra được policy phê duyệt**, tùy hồ sơ và rủi ro:

1. Kiểm tra hồ sơ gốc từ **hệ thống có thẩm quyền**, không từ file gửi trong cuộc gọi.
2. Dùng phương thức **xác thực dự phòng đã đăng ký** nếu có.
3. Nếu phải proofing lại, áp dụng quy trình kiểm tra **tính xác thực của bằng chứng**, tính hiện hành và liên kết người xuất trình với hồ sơ.
4. Sử dụng kênh đã đăng ký từ trước để **thông báo/callback** nếu phù hợp; không lấy số gọi lại do người yêu cầu mới cung cấp làm nguồn tin cậy.
5. Đối chiếu quyền quản lý **đúng tài khoản** và trạng thái người dùng (nhân viên còn làm việc, khách hàng còn quyền...).
6. Ghi **loại bằng chứng và kết quả** ở mức tối thiểu, không sao chép hàng loạt giấy tờ hay secrets.

Đối với proofing từ xa, chỉ dùng cơ chế kiểm tra ảnh/video/giấy tờ khi tổ chức có công cụ, con người và quy trình đánh giá **giả mạo, tái phát và tính thật** phù hợp. Một ảnh CCCD/hộ chiếu qua email hoặc một giọng nói giống chủ tài khoản **không tự đủ**.

### Bước 4 — Phê duyệt độc lập khi cần

Với yêu cầu rủi ro cao, có thể cần người thứ hai **không trực tiếp thu thập bằng chứng** xác nhận:

- Bằng chứng đã đủ theo chính sách của đúng loại tài khoản.
- Không có cảnh báo chưa xử lý hoặc dấu hiệu giả mạo.
- Yêu cầu chỉ giới hạn vào đúng thao tác **khôi phục phương thức**.
- Nhân viên xử lý không tự vừa tạo vừa phê duyệt ngoại lệ của mình.

Sự chấp thuận của quản lý nghiệp vụ có thể hữu ích để xác nhận **nhu cầu công việc**, nhưng không tự chứng minh người đang nhận authenticator mới là đúng chủ thể.

### Bước 5 — Cấp quyền khôi phục ngắn hạn, phạm vi hẹp

Sau xác minh và phê duyệt, hệ thống tạo **recovery authorization** hoặc **restricted recovery session** gắn với:

- **Đúng tài khoản**, case ID, người xử lý và policy version.
- **Đúng mục đích:** chỉ thêm/kiểm tra authenticator mới hoặc thao tác recovery đã phê duyệt.
- **Hạn dùng ngắn**, số lần sử dụng giới hạn, không thể chuyển cho người khác.
- **Một lần dùng / trạng thái tiêu thụ** khi cần, chống cạnh tranh và replay.
- Ràng buộc phiên/ngữ cảnh an toàn; không gửi link có bearer token lâu dài qua kênh vừa bị thay.

**Giới hạn quyền rất quan trọng:** token khôi phục không được mặc định cho phép xem thư, tải toàn bộ dữ liệu, chuyển tiền hoặc cấp quyền admin.

### Bước 6 — Đăng ký và xác minh authenticator mới

- Với **FIDO2/WebAuthn/passkey**, verifier xác minh registration response, challenge, RP ID/origin và các thuộc tính bắt buộc, rồi lưu public key/credential ID.
- Với **TOTP**, cấp seed mới qua luồng bảo vệ, yêu cầu người dùng chứng minh thiết lập bằng mã đúng; không log QR hoặc seed.
- Với phương thức **SMS/thoại**, xác minh số mới chỉ là xác minh **kênh mới**, không thay bước chứng minh chủ tài khoản; đánh giá rủi ro SIM swap.
- Không chuyển một authenticator **PENDING** sang **ACTIVE** trước khi kiểm tra bằng chứng mới và commit trạng thái.

Nếu người dùng thay thiết bị, đừng để hệ thống chỉ “đánh dấu đã bật MFA” mà chưa có authenticator mới hoạt động được.

### Bước 7 — Thu hồi và khôi phục trạng thái an toàn

- **Thu hồi/hủy** authenticator bị mất hoặc nghi lộ ở nguồn có thẩm quyền.
- Đánh giá **các phiên, refresh tokens, API tokens, VPN sessions** đã cấp trước đó; thu hồi khi rủi ro yêu cầu.
- Kiểm tra tài khoản còn đáp ứng chính sách MFA của tài nguyên, không trở lại đăng nhập một yếu tố vô thời hạn.
- Có thể tạm hạn chế hành động nhạy cảm hoặc yêu cầu xác thực lại sau recovery theo policy đã phê duyệt.
- Không tự tái kích hoạt yếu tố cũ chỉ vì khôi phục mới thất bại; nếu lỗi, quay lại quy trình có kiểm soát.

### Bước 8 — Thông báo, đóng case và kiểm toán

- Gửi thông báo thay đổi qua **kênh đã tin cậy từ trước** khi phù hợp, không chỉ phương thức vừa được thay.
- Nội dung đủ giúp người dùng nhận biết **tài khoản và loại thay đổi**, không lộ secret hoặc đường reset có thể sử dụng lại.
- Cung cấp cách báo “không phải tôi” và kênh xử lý khẩn cấp.
- Lưu bằng chứng **quyết định**, người phê duyệt, thời điểm và kết quả thu hồi theo thời hạn chính sách.
- Đóng case sau khi kiểm chứng **credential mới hoạt động** và các quyền/phiên cũ đã được xử lý theo runbook.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Help desk
    participant V as Bộ kiểm tra / người phê duyệt
    participant I as IdP / Recovery service
    participant A as Authenticator mới
    U->>H: Yêu cầu khôi phục qua kênh chính thức
    H->>I: Kiểm tra account, rủi ro, case ID
    H->>V: Trình bằng chứng đã kiểm tra và đề nghị
    V-->>H: Quyết định theo policy / phê duyệt nếu cần
    alt Chưa đủ bằng chứng hoặc rủi ro không chấp nhận
        H-->>U: Từ chối hoặc escalation an toàn
    else Được phép khôi phục
        I-->>U: Restricted recovery grant ngắn hạn
        U->>A: Tạo/thiết lập authenticator mới
        A-->>I: Bằng chứng registration phù hợp
        I->>I: Kích hoạt mới, thu hồi cũ, đánh giá phiên
        I-->>H: Kết quả, audit reference
        H-->>U: Thông báo qua kênh tin cậy, hướng dẫn kiểm tra
    end
```

## 7. Phân định quyền: help desk, người duyệt và hệ thống

| Vai trò | Được làm | Không nên được làm |
| --- | --- | --- |
| **Nhân viên hỗ trợ tuyến đầu** | Tiếp nhận, tra cứu hồ sơ được phép, kiểm tra theo checklist, đề xuất case | Tự bỏ qua bằng chứng, xem seed/private key, đặt lại tùy ý mọi tài khoản |
| **Người thẩm định/chuyên trách** | Rà bằng chứng, quyết định/escalate theo chính sách | Dùng thông tin cá nhân làm yếu tố MFA giả |
| **Người phê duyệt độc lập** | Chấp thuận ngoại lệ/rủi ro cao khi policy yêu cầu | Phê duyệt không có hồ sơ chứng cứ hoặc vừa tự tạo case tự duyệt |
| **Recovery service / IdP** | Thực thi trạng thái, cấp quyền giới hạn, binding và revocation | Tin một cờ `approved=true` từ client không được xác thực |
| **SOC/IAM/Security** | Điều tra bất thường, kiểm tra quyền và log, xử lý sự cố | Dùng tài khoản khẩn cấp chung như kênh reset MFA thường ngày |

**Least privilege:** nhân viên không cần có quyền “tắt MFA cho mọi người” chỉ để hỗ trợ một case. Quyền hỗ trợ cần được cấp theo vai trò, có xác thực mạnh, phân tách phạm vi và được giám sát.

### 7.1. Không tạo một “super-agent” bypass

Một tài khoản help desk có quyền sửa tất cả factors của toàn công ty là mục tiêu tấn công hấp dẫn. Cần giảm rủi ro bằng:

- Đặc quyền tối thiểu và phân vùng theo tenant/nhóm/tài khoản.
- Authenticator chống phishing phù hợp cho nhân viên quản trị.
- Quy trình **just-in-time**, quyền có thời hạn hoặc phê duyệt độc lập khi khả thi.
- Ghi nhận và rà soát các lần override, không cho xóa audit tùy ý.
- Khóa tài khoản hỗ trợ khi nhân viên nghỉ việc hoặc thay vai trò.

Một case được phê duyệt không nên cho phép nhân viên đọc **private key, seed TOTP, recovery code** hoặc mẫu sinh trắc của chủ tài khoản; nhiệm vụ hỗ trợ là **ràng buộc lại**, không sao chép bí mật cũ.

## 8. Chính sách mẫu theo tình huống và mức rủi ro

Bảng dưới đây là **minh họa để thiết kế policy**, không phải ngưỡng hay yêu cầu tuyệt đối của NIST. Mỗi tổ chức phải dựa vào nhóm người dùng, mức bảo đảm, hồ sơ có sẵn và rủi ro thiệt hại.

| Tình huống | Lối xử lý ưu tiên | Có cần help desk proofing? | Bảo vệ sau thay đổi |
| --- | --- | --- | --- |
| Mất điện thoại TOTP nhưng còn khóa FIDO dự phòng | Xác thực lại bằng khóa đã đăng ký, thêm TOTP mới | Thường không cần nếu phương thức còn lại đạt policy | Thu hồi seed bị mất, thông báo, xem xét phiên |
| Mất toàn bộ yếu tố, còn recovery code hợp lệ | Xác minh mã theo quy trình một lần, cấp recovery grant giới hạn | Tùy policy và rủi ro | Gắn mới; vô hiệu mã đã dùng; đánh giá phiên |
| Mất tất cả, không còn bằng chứng recovery | Help desk/identity proofing hoặc phương án chính thức khác | **Cần quy trình xác minh riêng**; có thể không phục hồi ngay | Tạm hạn chế quyền, phê duyệt và audit |
| Tài khoản có quyền admin hoặc chuyển tiền | Quy trình mức cao có tách nhiệm vụ và bằng chứng đáng tin | Thường cần thẩm định bổ sung | Giám sát, thông báo, xử lý phiên, có thể có thời gian chờ |
| Vừa đổi số điện thoại và mất khóa | Không tin số mới là kênh sở hữu tài khoản | Cần kiểm tra độc lập theo policy | Chặn/chậm đổi yếu tố nếu nguy cơ chiếm kênh |
| Người dùng báo bị chiếm tài khoản | Xử lý sự cố trước hoặc đồng thời recovery | Không dùng session/kênh nghi lộ làm bằng chứng duy nhất | Thu hồi credentials, sessions và quyền bất thường |
| Tài khoản nhân viên đã chấm dứt quan hệ | Xác minh trạng thái nhân sự/quyền từ nguồn có thẩm quyền | Không tự cho recovery chỉ vì giấy tờ đúng tên | Giữ thu hồi, xử lý theo thẩm quyền pháp lý/tổ chức |
| Người dùng không có giấy tờ hoặc không thể dùng video | Phương án tiếp cận được đã phê duyệt | Có thể có phương thức khác, không hạ chuẩn bừa | Giới hạn rủi ro, không buộc lộ dữ liệu không cần thiết |

### 8.1. Thời gian chờ và thông báo trước có hữu ích không?

Đối với thay đổi nhạy cảm, tổ chức có thể áp **cooling-off period**, thông báo tới kênh cũ hoặc hạn chế giao dịch trong một khoảng sau reset để chủ tài khoản có cơ hội phản đối. Các biện pháp này giảm rủi ro nhưng:

- **Không thay thế bằng chứng xác minh ban đầu.**
- Không nên trì hoãn tùy tiện việc thu hồi **authenticator đang bị xâm nhập**.
- Phải có cách phản hồi khi kênh cũ đã bị mất hoặc bị chiếm.
- Cần cân bằng khẩn cấp vận hành, quyền truy cập hợp pháp và bảo mật.

## 9. Dữ liệu và quyền của một phiên khôi phục hạn chế

Một recovery grant có thể được mô tả ở mức **mô hình chính sách**, không phải token tiêu chuẩn của giao thức nào:

```yaml
recovery_case:
  case_id: "case-ref-opaque"
  account_id: "account-ref-opaque"
  policy_version: "recovery-policy-v3"
  verification_result: "approved"
  approved_purpose: "bind_new_authenticator"
  authorized_scope:
    - "create_pending_authenticator"
    - "verify_pending_authenticator"
  expires_after: "short-lived-by-policy"
  max_uses: 1
  approved_by: "independent-approver-ref-if-required"
  deny_general_session_access: true
```

Tất cả giá trị chỉ minh họa. Trạng thái phê duyệt và token/phiên thực phải được bảo vệ **phía hệ thống tin cậy**; không đưa `verification_result` từ client vào làm bằng chứng.

### 9.1. Bất biến của recovery grant

1. Chỉ cấp sau **kết luận xác minh hợp lệ và quyết định được phê duyệt**.
2. Gắn với **đúng tài khoản, case, loại hành động, thời hạn và bối cảnh**.
3. **Không chuyển nhượng** và không dùng lại trên account/client/thiết bị khác ngoài policy.
4. Không tạo phiên truy cập đầy đủ trước khi binding hoàn tất và chính sách yêu cầu đạt.
5. Nếu bị hủy, hết hạn hoặc đã tiêu thụ, server phải **từ chối** mọi request mới.
6. Việc đăng ký authenticator mới và cập nhật trạng thái recovery phải **nhất quán**, tránh hai yêu cầu cùng chiếm một grant.
7. Việc thu hồi tài khoản/phiên vì sự cố phải **ưu tiên** so với một phê duyệt recovery cũ chưa hoàn tất.

**Lưu ý:** Một link bearer gửi qua email có thể bị chuyển tiếp; chỉ đặt TTL ngắn **không bảo đảm** người nhận là đúng chủ tài khoản. Cần thiết kế ràng buộc, giới hạn và kênh phát hành dựa trên rủi ro.

### 9.2. Xử lý đồng thời và lỗi mạng

Ví dụ hai request cùng dùng một recovery code hoặc grant:

```text
Request A                         Request B
    |                                 |
    +---- thử tiêu thụ grant -------->|
    |                                 +---- thử tiêu thụ cùng grant
    |                                 |
    v                                 v
Kho trạng thái có thẩm quyền:
    - chỉ một thao tác chuyển PENDING -> CONSUMED được commit
    - request còn lại: từ chối
    - không cấp hai quyền ràng buộc trái phép
```

Chỉ đọc `status=unused` rồi ghi `used` **sau** khi tạo credential có thể gây lỗi cạnh tranh (*TOCTOU*). Cần transaction/conditional update/unique constraint với mức nhất quán phù hợp. Nếu phản hồi mạng bị mất **sau commit**, không tự mở lại grant đã dùng để phục hồi trải nghiệm; có thể cho kiểm tra kết quả của **đúng request đã ràng buộc** hoặc bắt đầu một yêu cầu recovery mới có kiểm soát.

## 10. Thu hồi phương thức và phiên cũ sau reset

Một thiết bị bị mất có thể vẫn chứa credential. Việc người dùng đã đăng ký phương thức mới không bảo đảm phương thức cũ **không còn hoạt động**.

| Đối tượng | Điều cần đánh giá sau reset |
| --- | --- |
| **TOTP/HOTP secret cũ** | Vô hiệu tại verifier; ngăn các bản sao tiếp tục tạo mã hợp lệ |
| **WebAuthn credential ID** | Đánh dấu revoked tại RP nếu bị mất/nghi lộ; từ chối assertion tiếp theo |
| **Passkey đồng bộ** | Phân biệt xóa trên một thiết bị và thu hồi credential tại RP; có thể có bản đồng bộ |
| **Recovery codes cũ** | Thu hồi/tái phát hành theo policy, đặc biệt sau nghi chiếm tài khoản |
| **Session cookie/SSO session** | Kiểm tra còn hiệu lực không; thu hồi nếu có nguy cơ |
| **Refresh/access tokens và API keys** | Đánh giá quyền đã cấp, TTL, revocation và rotating secrets nếu cần |
| **VPN/thiết bị mạng** | Kiểm tra phiên đã cấp; dùng cơ chế ngắt/reauth phù hợp nếu hỗ trợ |

**Xóa credential không tự hủy mọi phiên đã cấp trước đó.** Trong SSO, phiên tại IdP và phiên tại ứng dụng phụ thuộc (RP) có thể tồn tại độc lập; phải hiểu giới hạn logout/revocation của từng hệ thống.

Nếu đang điều tra chiếm tài khoản, có thể cần **thu hồi rộng** và chặn thao tác nhạy cảm, không chỉ thay MFA rồi để các session đáng ngờ tiếp tục hoạt động.

## 11. Những sai lầm phổ biến khi bộ phận hỗ trợ reset MFA

| Sai lầm | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| Chỉ hỏi ngày sinh, địa chỉ hoặc mã nhân viên | Thông tin có thể công khai hoặc bị lộ | Dùng bộ bằng chứng phù hợp, kiểm tra nguồn độc lập và liên kết hồ sơ |
| Tin Caller ID, địa chỉ email hiển thị hoặc giọng nói | Có thể giả mạo hoặc chiếm kênh | Callback/kênh đã đăng ký, kiểm tra theo policy và thẩm định rủi ro |
| Gửi OTP tới số mới do người gọi khai | Chứng minh quyền nhận số mới, không phải quyền tài khoản cũ | Xác minh chủ tài khoản **trước** khi đăng ký kênh mới |
| Yêu cầu ảnh giấy tờ tự gửi rồi tự động phê duyệt | Không chứng minh ảnh thật hoặc người gửi là chủ giấy tờ | Quy trình proofing được phê duyệt, kiểm tra tính thật và account binding |
| Cho rằng video call/giọng nói là MFA | Có thể giả mạo; không mặc định là authenticator | Coi là một phần bằng chứng được đánh giá, không tự gán AAL |
| Quản lý nói “đúng người rồi” là đủ | Người quản lý có thể nhầm hoặc tài khoản sai người | Xác minh danh tính/quyền độc lập, phê duyệt chỉ bổ sung |
| Help desk cấp phiên admin đầy đủ khi reset | Lỗ hổng hỗ trợ mở ra quyền lớn hơn mục đích | Recovery grant **scope hẹp và hết hạn sớm** |
| Bỏ MFA tạm thời nhưng quên bật lại | Tạo cửa sổ đăng nhập yếu kéo dài | Dùng trạng thái recovery hạn chế, kiểm tra hậu trạng thái |
| Chỉ xóa yếu tố trên UI | Verifier/IdP vẫn có thể chấp nhận credential cũ | Thu hồi ở nguồn có thẩm quyền và kiểm thử |
| Không xét session/token đã cấp | Kẻ có session cũ vẫn truy cập | Kiểm tra và thu hồi phiên theo risk policy |
| Một nhân viên tự tạo, tự duyệt, tự hoàn tất mọi case | Rủi ro lạm quyền, khó phát hiện | Tách nhiệm vụ cho trường hợp rủi ro cao |
| Lưu ảnh ID, OTP, recovery code vào ticket vô thời hạn | Tạo kho dữ liệu nhạy cảm hấp dẫn tấn công | Giảm dữ liệu, hạn lưu, bảo vệ chứng cứ, không lưu secrets |

### 11.1. Không đưa ra ngoại lệ bằng lời nói

Các câu “đang trong cuộc họp với lãnh đạo”, “cần truy cập gấp” hoặc “hệ thống đang hỏng” là **bối cảnh vận hành**, không phải bằng chứng danh tính. Nhân viên hỗ trợ phải có quyền nói “không đủ bằng chứng” và chuyển case thay vì buộc tự chịu trách nhiệm cho một ngoại lệ không ghi nhận.

### 11.2. Tránh nhầm knowledge-based verification với yếu tố MFA

Thông tin đời sống hoặc hồ sơ (*knowledge-based questions*) thường dễ thu thập qua mạng hoặc từ các vụ rò rỉ. Không nên xem việc trả lời nhiều câu tương tự là tương đương chứng minh sở hữu khóa bảo mật. Nếu quy trình có dùng câu hỏi để **định vị hồ sơ**, phải nêu rõ đó **không phải kiểm soát bảo mật quyết định**.

## 12. Quyền riêng tư và khả năng tiếp cận

Recovery đặc biệt nhạy cảm vì người dùng có thể bị yêu cầu cung cấp **giấy tờ, ảnh, video, thông tin liên lạc và hồ sơ cá nhân** — những dữ liệu có nguy cơ lớn hơn nhiều so với một mã OTP ngắn hạn.

### 12.1. Thu thập tối thiểu và bảo vệ chứng cứ

- Chỉ xin dữ liệu **thực sự cần thiết** cho quy trình phù hợp; không yêu cầu ảnh giấy tờ nếu không có cơ sở/chính sách rõ.
- Hướng dẫn người dùng dùng **kênh truyền tải an toàn được tổ chức phê duyệt**; không gửi ảnh giấy tờ qua chat nhóm hoặc email cá nhân.
- Kiểm soát quyền xem, thời hạn lưu, xóa theo lịch và nhật ký truy cập chứng cứ.
- Có thể ghi **loại bằng chứng đã kiểm tra, người kiểm tra, kết quả và tham chiếu bảo vệ**, thay vì lưu toàn bộ bản gốc trong ticket.
- Không lưu mẫu sinh trắc chỉ vì một lần video hỗ trợ; chỉ sử dụng hệ thống proofing được phê duyệt nếu thực sự cần.
- Thực hiện đánh giá quyền riêng tư và tuân thủ yêu cầu pháp lý áp dụng đối với dữ liệu người dùng; không áp một chính sách lưu trữ cho mọi quốc gia.

### 12.2. Thiết kế hỗ trợ cho người dùng có nhu cầu khác nhau

Không phải mọi người dùng đều có smartphone, webcam, giấy tờ theo định dạng giống nhau hoặc có thể đến văn phòng. Quy trình phải có **phương thức thay thế tiếp cận được** mà vẫn đạt ngưỡng bằng chứng cần thiết: điểm hỗ trợ được ủy quyền, người đại diện có giấy ủy quyền hợp lệ theo chính sách, quy trình kiểm tra khác hoặc escalation được quản lý.

**Khả năng tiếp cận không phải cớ hạ bảo mật**, và bảo mật không nên mặc định biến khôi phục thành dịch vụ chỉ dành cho người có thiết bị đời mới.

## 13. Kênh thông báo, quyền phản đối và xử lý khi reset trái phép

Một reset MFA thành công là **sự kiện bảo mật cấp cao**. Nên có:

1. Thông báo trước/sau thay đổi qua kênh độc lập đáng tin khi khả thi.
2. Nội dung cho biết **loại phương thức đã thay, thời điểm và cách báo nếu không phải người dùng**; không gửi seed hoặc token.
3. Kênh phản đối/hỗ trợ không đòi người dùng đã mất authenticator phải đăng nhập bằng chính yếu tố đã mất.
4. Triage các báo cáo “tôi không yêu cầu reset”, ưu tiên ngăn credential lạ được dùng và thu hồi phiên nghi ngờ.
5. Theo dõi các hành động nhạy cảm vừa xảy ra sau reset: thay email/số, tạo token, thay quyền, chuyển dữ liệu, đổi mật khẩu.

### 13.1. Khi phát hiện reset trái phép

```text
Phát hiện nghi vấn
    -> khóa hoặc hạn chế credential vừa đăng ký không hợp lệ
    -> thu hồi/tái đánh giá session, refresh token, quyền phát sinh
    -> xác minh chính chủ qua kênh và quy trình an toàn
    -> điều tra case, bằng chứng, phê duyệt, hành động tài khoản
    -> khôi phục phương thức hợp lệ và trạng thái an toàn
    -> sửa quy trình, đào tạo, kiểm thử hồi quy
```

Nếu có sự cố liên quan dữ liệu cá nhân hoặc gian lận, thực hiện thông báo và nghĩa vụ ứng phó theo chính sách/pháp luật áp dụng. Không thông báo chi tiết nội bộ làm lộ cách vượt qua quy trình xác minh.

## 14. Kiểm toán: lưu dấu quyết định, không lưu bí mật

Một mẫu bản ghi sự kiện **giả định**:

```yaml
audit_event:
  event_type: "mfa_recovery_authorized"
  case_ref: "case-redacted-314"
  account_ref: "account-pseudonym-72"
  initiator_role: "helpdesk"
  reviewer_ref: "reviewer-role-ref"
  policy_version: "recovery-policy-v3"
  verification:
    method_categories: ["pre-enrolled-evidence", "authoritative-record-check"]
    result: "sufficient-for-limited-rebinding"
  decision: "allow_rebind_only"
  timestamp: "2026-04-10T09:20:00Z"
  old_credential_action: "revoke_after_safe_rebinding"
  recovery_grant_ref: "opaque-reference-not-bearer-token"
```

Trong triển khai thật, loại bằng chứng trên phải tương ứng **những điều đã thật sự được xác minh**; không được ghi `approved` trước khi kiểm tra. Trường `recovery_grant_ref` là tham chiếu audit, không phải token có thể sử dụng để khôi phục.

**Không ghi vào ticket/log:** mật khẩu, seed TOTP, QR provisioning, OTP còn hạn, recovery code, private key, PIN, cookie phiên, access/refresh token, ảnh giấy tờ hoặc video thô ngoài quy trình bảo vệ được phê duyệt.

### 14.1. Những câu hỏi audit phải trả lời được

- Ai yêu cầu reset, qua kênh nào, cho **đúng account nào**?
- Trước reset, tài khoản ở trạng thái gì, còn bao nhiêu authenticator ACTIVE?
- Nhân viên nào **thẩm định**, ai **phê duyệt**, quyền của họ có hợp lệ?
- Đã dùng loại bằng chứng nào và **kiểm tra theo chính sách phiên bản nào**?
- Recovery grant có phạm vi, thời hạn và trạng thái tiêu thụ ra sao?
- Authenticator mới nào được kích hoạt; yếu tố cũ và phiên nào đã được thu hồi?
- Người dùng được thông báo khi nào, có phản đối hoặc báo sự cố không?

### 14.2. Giám sát bất thường trong vận hành

Các chỉ báo có thể hữu ích:

- Một nhân viên hỗ trợ có số reset vượt xa thông thường, nhất là với tài khoản đặc quyền.
- Nhiều case thay cùng loại thông tin recovery hoặc cùng kênh mới.
- Một tài khoản được reset rồi lập tức cấp API key hoặc thay quyền.
- Reset ngoài giờ, bỏ qua bước duyệt, yêu cầu có bằng chứng trùng nhau.
- Cùng một chứng cứ hoặc mẫu liên hệ được dùng cho nhiều tài khoản không liên quan.
- Nhiều người dùng phàn nàn **bị khóa nhầm** sau khi help desk can thiệp.

Tín hiệu là lý do **điều tra**, không tự kết luận nhân viên hay người dùng đã gian lận.

## 15. Ma trận kiểm thử an toàn cho quy trình help desk

Chỉ chạy trong **môi trường lab/staging, tài khoản giả và nhân sự được phép**, không dùng giấy tờ thật của người khác, không giả mạo người dùng thật trong kênh hỗ trợ thực.

| Mã | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **H1** | Người dùng còn authenticator dự phòng hợp lệ | Chuyển sang reauthentication và luồng thay yếu tố thường |
| **H2** | Mất toàn bộ yếu tố, có recovery code test hợp lệ | Tiêu thụ đúng một lần, chỉ cấp quyền khôi phục phù hợp |
| **H3** | Recovery code đã dùng được gửi lại | Không tạo thêm recovery grant |
| **H4** | Người gọi biết ngày sinh và mã nhân viên nhưng không có bằng chứng khác | **Không** tự phê duyệt reset MFA |
| **H5** | Người gọi cung cấp số/email mới và muốn nhận mã ở đó | Không dùng kênh mới làm bằng chứng duy nhất cho tài khoản cũ |
| **H6** | Caller ID/địa chỉ email hiển thị giống hồ sơ | Không coi thuộc tính hiển thị là xác minh danh tính |
| **H7** | Ảnh giấy tờ được cung cấp nhưng chưa kiểm tra tính thật/binding | Không tự động cho phép reset |
| **H8** | Kết quả video/giọng nói không đủ bảo đảm theo policy | Escalate/từ chối, không tự coi đã MFA |
| **H9** | Tài khoản admin yêu cầu reset bằng luồng thông thường | Chuyển chính sách rủi ro cao và phê duyệt độc lập nếu áp dụng |
| **H10** | Nhân viên hỗ trợ cố tự duyệt case của mình | Phân quyền/SoD ngăn hoặc ghi nhận ngoại lệ được phê duyệt |
| **H11** | Recovery grant hết hạn hoặc đã thu hồi | Không thể đăng ký credential mới |
| **H12** | Hai request đồng thời dùng cùng một recovery grant | Chỉ một quyết định tiêu thụ thành công |
| **H13** | Bước kiểm tra chưa đủ nhưng UI hiển thị `Approved` | Backend **không** cấp grant/credential ACTIVE |
| **H14** | Một recovery grant được dùng để xem dữ liệu thay vì đăng ký yếu tố | Từ chối vì sai scope |
| **H15** | Đăng ký authenticator mới nhưng chưa xác minh challenge | Giữ PENDING, không cho đăng nhập |
| **H16** | Credential cũ được thu hồi tại RP/IdP | Verifier từ chối sử dụng credential đó sau thu hồi |
| **H17** | Session/token cũ còn hoạt động sau reset nghi xâm nhập | Áp chính sách revocation; kiểm tra thực tế các phiên |
| **H18** | IdP/recovery backend lỗi hoặc thông tin không nhất quán | Không mặc định cho reset; xử lý fail-safe |
| **H19** | Tài khoản nhân viên đã bị thu hồi quyền | Không khôi phục quyền chỉ vì cung cấp giấy tờ có cùng tên |
| **H20** | Thông báo reset gửi qua kênh được bảo vệ | Người dùng nhận thông tin đủ để phản đối, không lộ secret |
| **H21** | Yêu cầu khôi phục qua API/mobile thay vì portal hỗ trợ | Backend thực thi cùng kiểm soát chứng cứ, scope và phê duyệt |
| **H22** | Người dùng không có smartphone/webcam hoặc dùng công nghệ hỗ trợ | Có quy trình thay thế khả thi mà vẫn giữ yêu cầu bảo mật |
| **H23** | Log/ticket chứa OTP, private key hoặc ảnh ID không cần thiết | Phát hiện vi phạm; loại bỏ dữ liệu theo quy trình được phê duyệt |
| **H24** | Yêu cầu bị từ chối vì thiếu bằng chứng | Có giải thích phù hợp, kênh escalation và không cấp quyền trái phép |

**Đánh giá PASS không chỉ dựa vào nút “Reset thành công”.** Phải kiểm tra cả trạng thái **recovery grant, authenticator ACTIVE/REVOKED, phiên/token, quyền tài nguyên, người phê duyệt và audit** sau khi thao tác đã commit.

## 16. Vận hành và chuẩn bị trước khi xảy ra mất yếu tố

### 16.1. Checklist thiết kế chính sách

- [ ] Có đường **tự phục hồi** bằng authenticator dự phòng/recovery code được phát trước khi cần.
- [ ] Phân biệt tài khoản phổ thông, tài khoản đặc quyền và trường hợp đang bị điều tra.
- [ ] Nêu rõ **loại bằng chứng nào đủ/không đủ**, với tài khoản đã proofed và chưa proofed.
- [ ] Có tiêu chí **liên kết người yêu cầu với đúng tài khoản**.
- [ ] Quy định khi nào cần reviewer thứ hai, ai có quyền phê duyệt và cách xử lý xung đột lợi ích.
- [ ] Help desk dùng chính MFA mạnh để truy cập chức năng recovery, không có quyền vô hạn.
- [ ] Recovery grant **ngắn hạn, một mục đích, giới hạn sử dụng**, không là phiên đầy đủ.
- [ ] Credential mới phải được kiểm tra trước khi ACTIVE; cũ phải được thu hồi khi cần.
- [ ] Có quy trình thu hồi **SSO/VPN/API sessions** khi nghi có chiếm tài khoản.
- [ ] Có notification, kênh báo reset trái phép và runbook phản ứng sự cố.
- [ ] Dữ liệu cá nhân được thu thập tối thiểu, bảo vệ và có thời hạn xóa.
- [ ] Có phương án tiếp cận được cho người dùng không thể theo một quy trình duy nhất.
- [ ] Mọi giao diện **web, mobile, API, help desk, admin portal** thực thi cùng chính sách tại backend.

### 16.2. Chỉ số vận hành cần theo dõi

| Chỉ số | Mục đích |
| --- | --- |
| Tỷ lệ recovery thành công hợp lệ | Đo khả năng khôi phục cho đúng chủ tài khoản |
| Tỷ lệ yêu cầu bị từ chối/chuyển escalation | Phát hiện bất thường hoặc quy trình quá khó |
| Thời gian xử lý theo mức rủi ro | Theo dõi năng lực hỗ trợ nhưng không đánh đổi bảo mật |
| Số sự cố reset trái phép / phát hiện sau reset | Đánh giá hiệu quả kiểm soát |
| Số tài khoản đặc quyền phải reset | Nhận diện điểm nóng rủi ro |
| Tỷ lệ credential cũ bị thu hồi đúng policy | Đo thực thi vòng đời |
| Số phiên/tokens tồn đọng sau reset nghi xâm nhập | Đánh giá phối hợp thu hồi |
| Mức độ thu thập và truy cập dữ liệu proofing | Đo rủi ro quyền riêng tư và sự tuân thủ |
| Tỷ lệ người dùng bị khóa lâu hoặc cần hỗ trợ lặp lại | Đánh giá usability và khả năng tiếp cận |

Đừng chỉ tối ưu **“mất bao nhiêu phút để tắt MFA”**. Chỉ tiêu tốt phải đo đồng thời **độ chính xác xác minh, khả năng khôi phục và tỷ lệ sự cố**.

## 17. Bài tập tình huống

### Bài tập 1 — Mật khẩu và thông tin cá nhân

Một người gọi điện biết mật khẩu, ngày sinh và mã nhân viên, nhưng không có authenticator đã đăng ký. Nhân viên hỗ trợ định gửi link reset MFA qua email do người đó mới cung cấp. Hãy chỉ ra các giả định sai và đề xuất bước tiếp theo theo policy.

### Bài tập 2 — Hồ sơ danh tính chưa từng được proofing

Một tài khoản trực tuyến được tạo chỉ bằng username và email; nay mất MFA. Người yêu cầu gửi ảnh giấy tờ cùng tên tự khai. Vì sao tài liệu đó chưa đủ chứng minh họ là **chủ tài khoản này**? Nêu lựa chọn recovery an toàn khi bằng chứng không đủ.

### Bài tập 3 — Tài khoản quản trị và sự chấp thuận của quản lý

Một người xưng là quản trị viên mất toàn bộ yếu tố; quản lý của họ gọi thúc giục hỗ trợ tắt MFA để kịp xử lý sự cố. Thiết kế cách đáp ứng nhu cầu khẩn cấp mà không bỏ kiểm tra danh tính, phân quyền và phê duyệt.

### Bài tập 4 — Chiếm kênh recovery

Kẻ tấn công đã kiểm soát hộp thư liên hệ của tài khoản. Vì sao email chứa OTP hoặc hai link gửi tới cùng hộp thư không phải hai bằng chứng độc lập? Đề xuất phương thức khác để liên kết chủ tài khoản.

### Bài tập 5 — Khôi phục xong, phiên cũ vẫn còn

Người dùng mất điện thoại được cấp passkey mới, nhưng token phiên trên điện thoại bị mất vẫn hoạt động. Hãy mô tả khác biệt giữa **thu hồi credential** và **thu hồi phiên**, cùng các thành phần phải kiểm tra.

### Bài tập 6 — Thông tin giấy tờ và quyền riêng tư

Help desk yêu cầu chụp ảnh cả hai mặt giấy tờ, lưu trong ticket không có hạn xóa. Hãy đề xuất cách giảm dữ liệu nhưng vẫn bảo đảm khả năng kiểm toán kết quả proofing.

### Bài tập 7 — Hai yêu cầu recovery gần đồng thời

Một recovery code đã được xác minh cùng lúc trên hai instances; cả hai đều cấp quyền thêm authenticator. Hãy chỉ ra lỗi TOCTOU và cách bảo vệ `CONSUMED`, scope và binding.

### Bài tập 8 — Cung cấp phương án tiếp cận được

Người dùng hợp lệ không có webcam, không thể đến văn phòng và không còn điện thoại. Hãy đề xuất quy trình escalation hoặc bằng chứng thay thế phù hợp với nguồn hồ sơ gốc, không chỉ trả lời “không hỗ trợ” hay bỏ hết kiểm tra.

### Câu hỏi tự đánh giá

1. Vì sao reset MFA qua help desk là đường tấn công có giá trị cao?
2. Identity proofing khác authentication và account ownership ở đâu?
3. Tại sao biết ngày sinh/mã nhân viên không được coi là yếu tố MFA?
4. Một ảnh giấy tờ đúng tên có chứng minh tài khoản thuộc người gửi ảnh không?
5. Trong trường hợp nào nên dùng authenticator dự phòng thay vì proofing lại?
6. Vì sao cuộc gọi video hoặc giọng nói giống người dùng không tự đủ?
7. Tách nhiệm vụ giữa agent và reviewer giải quyết rủi ro nào?
8. Recovery grant nên có phạm vi, thời hạn và số lần dùng ra sao?
9. Khi thêm passkey mới, credential cũ và phiên SSO/VPN phải được đánh giá thế nào?
10. Nếu không đủ bằng chứng, nhân viên hỗ trợ nên quyết định gì?
11. Vì sao thông báo sau reset không thay thế việc xác minh trước reset?
12. Những dữ liệu nào không được ghi vào ticket hoặc audit log?

## 18. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Mật khẩu có thể lộ, dữ liệu cá nhân có thể bị đánh cắp; email mới không chứng minh quyền kiểm soát tài khoản cũ. Không gửi link cấp quyền tới kênh mới như bằng chứng duy nhất. Dùng recovery method đã đăng ký hoặc chuyển help desk proofing theo policy.

**Bài 2:** Không có liên kết danh tính đã proofed trước giữa giấy tờ và tài khoản. Ảnh còn có thể bị giả/đánh cắp. Cần dựa vào bằng chứng tài khoản gốc/recovery đã phát hoặc quy trình kiểm chứng thích hợp; nếu không đủ, từ chối/escalate thay vì tự reset.

**Bài 3:** Quản lý có thể xác nhận nhu cầu nghiệp vụ, nhưng không xác thực người yêu cầu. Dùng quy trình khẩn cấp được duyệt, kiểm tra chủ thể theo mức rủi ro, tách phê duyệt, phạm vi hạn chế và audit; không bật password-only lâu dài.

**Bài 4:** Hai link vào cùng hộp thư có **cùng điểm thất bại**. Có thể dùng authenticator dự phòng, recovery code đã phát trước hoặc quy trình identity proofing đáng tin phù hợp để có nguồn bằng chứng độc lập hơn.

**Bài 5:** Credential dùng tạo bằng chứng lúc xác thực; session/token đã phát có vòng đời riêng. Cần xét revocation của IdP/RP, session cookie, refresh/API tokens và VPN sessions nếu liên quan.

**Bài 6:** Xác định loại chứng cứ thực sự cần, dùng kênh proofing được phê duyệt và quyền truy cập giới hạn, lưu kết quả/loại kiểm tra cùng audit reference thay vì ảnh thô trong ticket; có thời hạn xóa và kiểm soát truy cập.

**Bài 7:** Hai requests cùng đọc chưa dùng trước khi ghi, làm cấp hai quyền. Phải có **consume/conditional update nguyên tử**, ràng buộc đúng case/account/purpose, và chỉ cấp quyền sau commit.

**Bài 8:** Cân nhắc các nguồn chứng cứ thay thế có thẩm quyền và quy trình hỗ trợ từ xa/qua đại diện hợp lệ theo policy, escalation và hạn chế quyền trong thời gian kiểm chứng. Không hạ mức chứng minh danh tính chỉ vì thiếu một loại thiết bị.

**Tiêu chí bài làm đạt yêu cầu:** phân biệt **danh tính, quyền tài khoản và bằng chứng xác thực**; chỉ rõ **nguồn dữ liệu tin cậy**, ai kiểm tra/duyệt, cách cấp **recovery grant có phạm vi**, cách ràng buộc authenticator mới và **thu hồi phương thức/phiên cũ**, đồng thời có phương án khi không đủ bằng chứng và bảo vệ quyền riêng tư.

## 19. Tổng kết

**Đặt lại MFA qua bộ phận hỗ trợ** không phải thao tác hành chính đơn giản. Nó cho phép thay đổi **ai có thể tạo bằng chứng xác thực cho tài khoản trong tương lai**, vì vậy có thể trở thành **đường vòng nguy hiểm nhất** nếu chỉ cần thông tin cá nhân, một cuộc gọi hoặc email vừa được thay đổi để được phê duyệt.

Quy trình đáng tin phải đi theo chuỗi **tiếp nhận có kiểm soát → phân loại rủi ro → xác minh danh tính và quyền đối với đúng tài khoản → phê duyệt khi cần → cấp quyền khôi phục hạn chế → xác minh authenticator mới → thu hồi credential/phiên cũ → thông báo và kiểm toán**. Khi còn phương thức dự phòng, ưu tiên xác thực lại theo luồng bình thường. Khi mất toàn bộ, recovery phải có bằng chứng riêng; **không đủ bằng chứng thì không cấp quyền**.

Mục tiêu cuối cùng là **khôi phục cho đúng người** mà không biến bộ phận hỗ trợ thành cơ chế **bỏ qua MFA**. Sự an toàn nằm trong cách chứng minh chủ thể, giới hạn thẩm quyền và xử lý hậu trạng thái, không nằm ở việc ticket đã được đánh dấu “hoàn tất”.

### Tài liệu tham khảo

- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): mô hình xác minh danh tính, chất lượng bằng chứng, liên kết danh tính và quyền riêng tư.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): quản lý authenticator, account recovery, reauthentication và AAL.
- [NIST SP 800-63B-4 — Authenticator Recovery](https://pages.nist.gov/800-63-4/sp800-63b/): tham khảo mục recovery và binding trong cùng ấn phẩm; đối chiếu theo cấu trúc chính thức của phiên bản đang áp dụng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thay/reset MFA, recovery, yếu tố dự phòng và social engineering.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): nguyên tắc khôi phục an toàn, mã/link một lần, giới hạn thử và thông báo.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại và bảo vệ tài khoản.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý phiên, token, timeout và thu hồi.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): ràng buộc khóa công khai mới và kiểm tra challenge/origin/RP ID.
