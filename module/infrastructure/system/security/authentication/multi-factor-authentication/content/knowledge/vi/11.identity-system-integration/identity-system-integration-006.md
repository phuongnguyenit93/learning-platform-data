# Chọn nơi thực hiện xác thực tăng cường giữa ứng dụng và IdP

Một nhân viên đã đăng nhập vào cổng nội bộ bằng hệ thống đăng nhập một lần (Single Sign-On – **SSO**). Khi họ chỉ xem lịch làm việc, phiên hiện tại có thể đủ. Nhưng khi họ muốn **thêm người quản trị, thay phương tiện MFA hoặc tải dữ liệu mật**, ứng dụng phải yêu cầu **xác thực tăng cường (step-up authentication)**. Câu hỏi kiến trúc xuất hiện: **ứng dụng nên tự yêu cầu và xác minh yếu tố mạnh, hay chuyển việc đó cho nhà cung cấp danh tính (Identity Provider – IdP)?**

Không có câu trả lời đúng cho mọi hệ thống. Đưa toàn bộ step-up vào IdP giúp thống nhất danh tính, phương thức và chính sách, nhưng IdP có thể **không hiểu từng giao dịch nghiệp vụ**. Đưa step-up vào ứng dụng giúp xác thực ngay tại điểm có dữ liệu và thao tác nhạy cảm, nhưng dễ tạo **nhiều hệ thống đăng ký khóa, khôi phục tài khoản và kiểm toán riêng**. Mô hình kết hợp có thể cân bằng hai bên, miễn là trách nhiệm được phân định rõ.

Bài thuộc chương **Tích hợp hệ thống định danh**, trong kiến thức **bảo mật xác thực đa yếu tố (MFA)** nói chung; không phụ thuộc ngôn ngữ lập trình, framework hoặc nhà cung cấp. Trọng tâm là **quyết định nơi step-up diễn ra**, cách truyền và kiểm tra bằng chứng giữa IdP–ứng dụng–API, giới hạn tin cậy và các ca kiểm thử.

> **Nguyên tắc cốt lõi:** **Ứng dụng sở hữu quyết định nghiệp vụ “hành động này cần bảo đảm gì”; IdP có thể sở hữu việc xác thực người dùng để đạt bảo đảm đó; ứng dụng vẫn phải xác minh bằng chứng và kiểm tra quyền đối với hành động.** Không chuyển trách nhiệm phân quyền cho IdP chỉ vì IdP đã thực hiện MFA.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vai trò **IdP, Relying Party (RP), Service Provider (SP), Authorization Server (AS), Resource Server (RS)** trong bước xác thực tăng cường.
- So sánh ba phương án **IdP-centric**, **application-local** và **hybrid step-up**.
- Chọn phương án dựa trên **độ nhạy của tài nguyên, mức bảo đảm, trải nghiệm, phạm vi SSO, thiết bị, pháp lý và năng lực tích hợp**.
- Hiểu sự khác biệt giữa **yêu cầu thực hiện step-up** và **bằng chứng step-up đã thật sự đạt**.
- Sử dụng đúng ý nghĩa của `max_age`, `auth_time`, `acr`, `amr` trong OpenID Connect và cách RFC 9470 cho API yêu cầu xác thực mạnh hơn.
- Nhận diện trách nhiệm xác minh assertion/token, ánh xạ danh tính, vòng đời phiên và kiểm soát quyền tại ứng dụng.
- Xử lý các trường hợp IdP không hỗ trợ phương thức cần thiết, người dùng có nhiều IdP, ứng dụng chứa giao dịch nhạy cảm, hệ thống cũ hoặc tài khoản đã bị thu hồi.
- Lập **hợp đồng tin cậy**, ma trận chính sách, kế hoạch kiểm thử và checklist vận hành.

## 2. Bản đồ các bên tham gia

Một luồng step-up liên kết định danh thường có các vai trò:

| Vai trò | Công việc chính | Không nên mặc nhiên đảm nhận |
| --- | --- | --- |
| **IdP / Credential Service Provider** | Xác thực danh tính, quản lý authenticator, phát khẳng định về sự kiện xác thực | Phân quyền từng nghiệp vụ bên trong mọi ứng dụng |
| **RP / ứng dụng phụ thuộc** | Tạo phiên ứng dụng, kiểm tra bằng chứng từ IdP, áp chính sách truy cập | Tin mọi khẳng định do client tự gửi |
| **SP trong SAML** | Ứng dụng sử dụng SAML assertion từ IdP | Coi assertion vừa phát nghĩa là người dùng vừa MFA |
| **AS trong OAuth/OIDC** | Phát token thông qua luồng cấp quyền; thường cùng hệ thống IdP nhưng không bắt buộc | Tự biết mức nhạy cảm của mọi endpoint API |
| **RS / API** | Bảo vệ tài nguyên, xác minh access token và yêu cầu bảo đảm cho thao tác | Coi access token hợp lệ là được phép mọi hành động |
| **Người dùng và authenticator** | Cung cấp yếu tố/bằng chứng cho nghi thức xác thực | Tự khai báo cho server rằng đã đạt mức MFA |
| **Bộ phận vận hành/help desk** | Hỗ trợ đăng ký, khôi phục, thu hồi và ứng cứu | Bỏ qua chính sách step-up mà không có kiểm soát |

**NIST SP 800-63C-4** mô tả federation là cơ chế IdP cung cấp khẳng định xác thực cho các RP quản lý riêng. RP chỉ thiết lập phiên khi đã xử lý **assertion hợp lệ từ IdP dự kiến** và liên kết đúng tài khoản người dùng. Điều đó không làm mất vai trò kiểm soát truy cập của RP.

### Chú ý thuật ngữ

Trong OIDC, nhiều triển khai gom **IdP** và **OAuth Authorization Server** thành một nền tảng. Trong hệ thống thực tế, chức năng có thể được tách ra. Khi vẽ kiến trúc, dùng đúng vai trò mà các thành phần đang đảm nhiệm, không dựa hoàn toàn vào tên sản phẩm.

## 3. Step-up có ba quyết định khác nhau

Một hệ thống cần tách ba câu hỏi:

1. **Ai quyết định cần bảo đảm cao hơn?** Thường là thành phần hiểu tài nguyên/hành động: ứng dụng hoặc API.
2. **Ai thực hiện việc xác minh yếu tố bổ sung/mạnh hơn?** IdP, ứng dụng, hoặc một thành phần xác thực riêng được ủy quyền.
3. **Ai kiểm tra kết quả và cấp quyền thực hiện thao tác?** Thành phần kiểm soát tài nguyên: ứng dụng/API, dù xác thực diễn ra ở đâu.

Ví dụ: ứng dụng quản trị quyết định hành động `CHANGE_ADMIN_ROLE` cần **xác thực chống phishing đủ mới**. IdP có thể yêu cầu WebAuthn với User Verification (UV), rồi phát bằng chứng về mức xác thực và thời điểm. Ứng dụng vẫn phải xác minh bằng chứng, kiểm tra người dùng có quyền cấp quản trị hay không, và chỉ thực hiện **đúng thao tác** đã được yêu cầu.

**Step-up không phải authorization.** Người dùng vừa vượt qua MFA mạnh vẫn có thể không có quyền xem dữ liệu, chuyển tiền hoặc thay chính sách.

## 4. Ba mô hình triển khai

| Mô hình | Vị trí xác thực yếu tố | Ai quyết định mức cần đạt? | Ưu điểm | Hạn chế chính |
| --- | --- | --- | --- | --- |
| **A. Tập trung tại IdP** | IdP xác thực lại bằng authenticator do IdP quản lý | RP/API yêu cầu, IdP thực hiện theo hợp đồng | Một nơi quản lý yếu tố, recovery, audit và phương thức mạnh | RP phải tin và hiểu đúng claim; IdP có thể thiếu ngữ cảnh giao dịch |
| **B. Tại ứng dụng** | Ứng dụng xác thực một yếu tố/credential do chính ứng dụng quản lý | Ứng dụng | Hiểu sâu nghiệp vụ và có thể gắn step-up sát thao tác | Trùng hệ thống khóa, enrollment, recovery; khó quản trị nhất quán |
| **C. Kết hợp** | IdP xác thực danh tính/mức bảo đảm; ứng dụng xác nhận giao dịch hoặc thêm kiểm soát địa phương | Ứng dụng/API và IdP theo trách nhiệm đã phân định | Giữ MFA tập trung, bổ sung ràng buộc theo nghiệp vụ | Phức tạp hơn, dễ nhầm giữa “xác thực” và “đã phê duyệt giao dịch” |

**Lựa chọn mặc định hợp lý cho nhiều tổ chức:** để **IdP thực hiện xác thực người dùng** khi nó đáp ứng được mức bảo đảm, còn ứng dụng quản lý **quyết định khi nào cần step-up, kiểm tra kết quả và phân quyền**. Chỉ dùng step-up riêng tại ứng dụng khi có nhu cầu cụ thể và có khả năng bảo vệ vòng đời credential.

Đây là **nguyên tắc kiến trúc**, không phải yêu cầu bắt buộc cho mọi sản phẩm hoặc môi trường.

## 5. Sơ đồ ranh giới tin cậy

```mermaid
flowchart LR
    U["Người dùng"] --> APP["Ứng dụng / RP"]
    APP --> API["API / Resource Server"]
    APP <-->|"OIDC / SAML"| IDP["IdP / Authorization Server"]
    IDP <-->|"WebAuthn, OTP, push..."| AUTH["Authenticator IdP"]
    APP <-->|"Nếu chọn local step-up"| LOCAL["Authenticator riêng của ứng dụng"]
    API -->|"Decision: cần step-up"| APP
    APP -->|"Action policy + transaction"| RULE["Quyền, giao dịch, nhật ký"]
    API --> RULE
```

**Ranh giới 1 – RP ↔ IdP:** RP phải xác minh issuer, chữ ký, đối tượng nhận, thời hạn và ngữ cảnh xác thực; không tin phản hồi chưa được kiểm chứng.

**Ranh giới 2 – RP ↔ API:** API phải xác minh token/phiên được phép đối với chính tài nguyên của mình; nếu API có chính sách assurance riêng, giao diện không được đơn phương tuyên bố đã đạt.

**Ranh giới 3 – RP ↔ authenticator riêng:** nếu chọn local step-up, ứng dụng trở thành bên quản lý khóa/seed, đăng ký, khôi phục, thu hồi và kiểm toán tương ứng.

**Ranh giới 4 – IdP ↔ authenticator:** IdP chịu trách nhiệm kiểm tra phương thức, chính sách yếu tố và tạo khẳng định đúng về kết quả.

**Ranh giới 5 – người dùng ↔ nội dung giao dịch:** việc người dùng xác thực danh tính không tự chứng minh họ đã nhìn thấy và đồng ý với từng trường dữ liệu nghiệp vụ.

## 6. Tiêu chí chọn nơi thực hiện step-up

Đặt câu hỏi theo **tài sản, yêu cầu bảo đảm và khả năng kỹ thuật**, không chỉ theo mức tiện khi tích hợp.

| Tiêu chí | Thường nghiêng về IdP | Thường cần ứng dụng/hybrid |
| --- | --- | --- |
| Nhiều ứng dụng dùng chung nhân viên và chính sách | IdP thống nhất credential, MFA, khôi phục | Ứng dụng vẫn kiểm tra quyền theo nghiệp vụ |
| Tài khoản quản trị cần FIDO2/WebAuthn | IdP nếu hỗ trợ đúng yêu cầu, UV và chính sách | Local chỉ khi không thể đáp ứng tập trung và có lý do rõ |
| Bảo đảm về **thời điểm MFA** | IdP phát được bằng chứng xác thực lại đáng tin | Ứng dụng phải kiểm tra độ mới theo từng hành động |
| Thao tác cần ký/duyệt **nội dung giao dịch** | IdP giúp xác thực người dùng | Ứng dụng/hệ thống giao dịch sở hữu snapshot và phê duyệt nội dung |
| API có nhiều client, gồm không có giao diện | AS/IdP cung cấp step-up qua luồng có user khi phù hợp | RS vẫn phải yêu cầu mức bảo đảm và chặn token yếu |
| Nhân viên dùng nhiều IdP khác nhau | IdP nếu có hợp đồng assurance chung | RP cần mapping và cách xử lý IdP không đạt |
| Vòng đời credential và recovery | IdP quản lý tập trung thường đơn giản hơn | Local tăng rủi ro quản trị và phải có quy trình riêng |
| Hệ thống legacy chưa hỗ trợ federation | Có thể dùng access gateway thực thi MFA | Phải chứng minh không có đường vào trực tiếp bypass |
| Yêu cầu pháp lý về khóa không xuất, dữ liệu sinh trắc | IdP nếu có bằng chứng thiết bị và policy cần thiết | Có thể cần thành phần chuyên biệt + kiểm tra pháp lý |
| Tính sẵn sàng khi IdP gặp sự cố | Tập trung làm tăng phụ thuộc chung | Hybrid/break-glass có thể giúp, nhưng không được trở thành bypass thường trực |

**Đừng chọn local step-up chỉ vì “ứng dụng đã có nút nhập OTP”.** Một hệ thống xác thực cục bộ là **một vòng đời bảo mật mới**, không chỉ một biểu mẫu.

## 7. Mô hình A – Step-up tập trung tại IdP

### Luồng điển hình

1. Người dùng đăng nhập ứng dụng qua IdP và nhận phiên RP.
2. Họ yêu cầu thao tác nhạy cảm; **RP/API đánh giá chính sách** và thấy phiên hiện tại chưa đủ mức bảo đảm hoặc đã quá cũ.
3. RP tạo **step-up request riêng** gắn tài khoản, phiên, mục đích và yêu cầu bảo đảm.
4. RP chuyển người dùng tới **IdP đã được tin cậy**, yêu cầu mức/phương thức và độ mới thích hợp.
5. IdP thực hiện xác thực lại, ví dụ passkey với UV.
6. IdP phát token/assertion theo giao thức.
7. RP xác minh token/assertion, **mức bảo đảm thực tế và thời điểm xác thực**, đối chiếu đúng yêu cầu đang chờ.
8. RP/API kiểm tra quyền, trạng thái phiên và giao dịch; chỉ sau đó mới cho phép thao tác.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Ứng dụng / RP
    participant IDP as IdP
    participant API as API / RS
    U->>RP: Xin đổi quyền quản trị
    RP->>API: Yêu cầu hành động
    API-->>RP: Chưa đủ mức xác thực / độ mới
    RP->>IDP: Yêu cầu step-up theo chính sách
    IDP->>U: Xác thực lại bằng phương thức phù hợp
    U-->>IDP: Hoàn thành
    IDP-->>RP: Token / assertion
    RP->>RP: Kiểm tra danh tính, mức, thời gian, request
    RP->>API: Thử lại hành động với bằng chứng đạt yêu cầu
    API->>API: Kiểm tra token, policy và quyền
    API-->>RP: Thành công / từ chối
```

### Điều kiện để mô hình an toàn

- **IdP hỗ trợ** phương thức và mức bảo đảm cần thiết, không chỉ một nhãn “MFA enabled”.
- RP và IdP có **hợp đồng ngữ nghĩa** về thời điểm xác thực, lớp bảo đảm và phương thức.
- RP không tin việc **vừa quay về từ IdP** là đủ; phải kiểm tra nội dung assertion.
- API không dựa riêng vào UI; nó xác minh token và chính sách tại chính endpoint.
- Có cơ chế xử lý **step-up không thành công** và người dùng hủy.
- Có quản lý vòng đời session/token, logout, recovery, thay yếu tố và giám sát.

### Khi nên ưu tiên

Phù hợp hệ thống có **nhiều ứng dụng dùng chung danh tính**, cần MFA đồng nhất và có IdP đủ năng lực phát bằng chứng xác thực đáng tin. Lợi ích rõ nhất là giảm việc mỗi ứng dụng phải tự phát hành, lưu trữ và khôi phục nhiều bộ credential khác nhau.

## 8. Mô hình B – Step-up thực hiện tại ứng dụng

Một ứng dụng có thể sử dụng SSO cho **đăng nhập ban đầu**, nhưng giữ cơ chế riêng cho một thao tác cực kỳ nhạy cảm, chẳng hạn **WebAuthn credential gắn với chính RP của ứng dụng**.

### Luồng điển hình

1. Người dùng vào ứng dụng bằng phiên SSO đã xác minh.
2. Ứng dụng xác định cần bảo đảm bổ sung.
3. Ứng dụng tạo challenge riêng cho **credential đã đăng ký trực tiếp với RP**, gắn account/session/purpose.
4. Authenticator tạo bằng chứng, ví dụ WebAuthn assertion cho **RP ID của ứng dụng**.
5. Ứng dụng kiểm tra chữ ký, challenge, origin/RP ID, UP/UV, credential thuộc account và còn hiệu lực.
6. Ứng dụng ghi **step-up grant cục bộ** có thời hạn/phạm vi thích hợp, rồi kiểm tra quyền và thao tác.

### Ưu điểm

- Chủ động chọn mức bảo đảm cho những hành động rất đặc thù.
- Có thể triển khai xác minh gần **điểm quyết định nghiệp vụ**, không phụ thuộc việc IdP có biết hành động đó.
- Có thể hỗ trợ các luồng cần **xác nhận nội dung** bằng cơ chế đáng tin riêng, nếu được thiết kế phù hợp.

### Chi phí bảo mật phải chấp nhận

- **Đăng ký credential**: ai được thêm khóa, có reauthentication trước khi thêm không?
- **Khôi phục**: khi người dùng mất khóa cục bộ, ai có quyền reset? Có đường fallback yếu không?
- **Thu hồi**: RP xóa credential, xử lý session/grant và cảnh báo thế nào?
- **Phân biệt danh tính**: account local phải ánh xạ đúng subject liên kết của IdP.
- **Giám sát**: IdP có thể không biết ứng dụng đã xác thực lại cục bộ; các ứng dụng khác **không nên tự thừa hưởng** sự kiện này.
- **Tuân thủ và khả năng tiếp cận**: phương thức local có đáp ứng yêu cầu thiết bị, quyền riêng tư và dự phòng không?

**Không sử dụng lại mật khẩu/OTP của một hệ thống khác theo cách không được ủy quyền.** Nếu ứng dụng tự giữ seed TOTP hoặc khóa WebAuthn, nó phải được xem là **bên xác minh có trách nhiệm đầy đủ** đối với credential đó.

## 9. Mô hình C – Kết hợp: IdP xác thực, ứng dụng ràng buộc nghiệp vụ

Mô hình hybrid thường phù hợp khi:

- IdP có thể cung cấp **MFA mạnh** và xác thực lại đủ mới.
- Ứng dụng cần **phê duyệt đúng một giao dịch** hoặc áp hạn mức/quyền đặc thù.
- Không muốn ứng dụng phải tạo một kho passkey/MFA riêng chỉ để chứng minh lại danh tính.

**Luồng khuyến nghị:**

1. Ứng dụng tạo giao dịch ở trạng thái **PENDING**, với ID và phiên bản/snapshot dữ liệu quan trọng.
2. Ứng dụng xác định mức MFA và độ mới cần có; nếu chưa đạt, yêu cầu step-up tại IdP.
3. IdP thực hiện xác thực và trả bằng chứng đạt chính sách.
4. Ứng dụng kiểm tra bằng chứng đúng account/phiên/yêu cầu và độ mới.
5. Ứng dụng hiển thị **nội dung giao dịch đáng tin cậy** để người dùng xác nhận.
6. Khi nghiệp vụ đòi bảo đảm người dùng phê duyệt chính nội dung, ứng dụng áp dụng **cơ chế xác nhận/ký phù hợp** thay vì coi một sự kiện MFA là chữ ký trên nội dung.
7. Trước thực thi, ứng dụng đối chiếu **transaction ID/version/snapshot**, phân quyền và trạng thái; chỉ thực hiện một lần.

**Ranh giới phải nhớ:** WebAuthn tại IdP thường tạo bằng chứng cho **RP ID của IdP**, không phải chữ ký mà authenticator đã ký trực tiếp toàn bộ giao dịch của ứng dụng. Đưa một mã giao dịch vào ghi chú ở RP **không tự tạo transaction signing**. Cần thiết kế riêng nếu cần bảo đảm nội dung đã được phê duyệt trên kênh đáng tin.

## 10. Hợp đồng tin cậy giữa IdP và ứng dụng

Muốn ủy quyền step-up cho IdP, hai phía cần thống nhất **mức bảo đảm có ý nghĩa chính xác**.

| Nội dung hợp đồng | Cần làm rõ |
| --- | --- |
| **Nguồn danh tính** | Issuer nào được tin và cách liên kết subject với account RP |
| **Mức xác thực** | `acr`/lớp bảo đảm nào tương ứng với yêu cầu MFA, chống phishing, UV, thiết bị quản lý |
| **Phương thức** | Ý nghĩa của các giá trị `amr`, trường hợp mật khẩu/TOTP/passkey/push |
| **Thời điểm** | Khi nào IdP ghi `auth_time` hoặc thời điểm step-up; có làm mới khi silent SSO không? |
| **Yêu cầu lại** | IdP xử lý `max_age`/`prompt` hoặc yêu cầu SAML như thế nào |
| **Không đạt** | Trả lỗi hay phát bằng chứng mức thấp; RP phải xử lý ra sao |
| **Khóa/ký và xác minh** | Quản lý JWKS/chứng thư, thời hạn, issuer, audience, replay |
| **Vòng đời** | Logout, revoke, đổi yếu tố, khôi phục và thông báo sự cố |
| **Nhiều ứng dụng/IdP** | Mức bảo đảm và ánh xạ có nhất quán giữa các IdP không |
| **Giám sát và audit** | Ai lưu log event, ai điều tra nếu bị bypass hoặc có sự cố |

### Vì sao một claim `acr=high` chưa đủ?

Giá trị `high` do một IdP phát có thể có nghĩa “đã dùng OTP”, trong khi IdP khác dùng nó cho “khóa FIDO2 có UV”. **Tên claim không tự xác định bảo đảm**. RP phải tin vào **định nghĩa và thực thi** của IdP theo hợp đồng, không so sánh chuỗi một cách tùy tiện.

**AAL và FAL khác nhau:** **AAL** liên quan mức bảo đảm xác thực; **FAL** liên quan bảo đảm của giao thức liên kết danh tính và assertion. Một giao thức federation mạnh không làm yếu tố xác thực ban đầu trở thành MFA mạnh, và một MFA mạnh không sửa được lỗi xử lý assertion tại RP.

## 11. OpenID Connect: ứng dụng yêu cầu mức và độ mới ra sao?

OpenID Connect (OIDC) cung cấp các tham số/claim để RP trao đổi yêu cầu xác thực với IdP:

| Thành phần | Ý nghĩa | Lưu ý khi dùng step-up |
| --- | --- | --- |
| `acr_values` | Danh sách giá trị Authentication Context Class Reference muốn IdP đáp ứng | Phải có thỏa thuận về nghĩa và khả năng enforce |
| `max_age` | Tuổi tối đa cho sự kiện xác thực được IdP chấp nhận, tính bằng giây | Nếu dùng, ID Token phải có `auth_time` theo OIDC Core |
| `prompt=login` | Yêu cầu IdP nhắc người dùng đăng nhập lại | **Không tự áp mức MFA cụ thể** |
| `auth_time` | Thời điểm IdP xác thực người dùng | **Không phải** thời điểm token được phát |
| `acr` | Lớp/ngữ cảnh xác thực mà IdP báo đã đạt | RP phải so với mapping đã thống nhất |
| `amr` | Các phương thức được sử dụng, nếu được phát | Không tự đủ chứng minh UV/phishing resistance |
| `iat` | Thời điểm phát ID Token | **Không dùng thay `auth_time`** |
| `nonce` và `state` | Liên kết request/response và chống một số kiểu giả mạo/replay theo luồng | Không tự diễn đạt policy mức bảo đảm |

**Ví dụ:** RP muốn người dùng vừa xác thực lại trong ngưỡng do chính sách đặt ra bằng phương thức mạnh. RP gửi `max_age` cùng giá trị `acr_values` đã thống nhất với IdP. Khi người dùng quay lại, RP **không được chỉ thấy việc redirect thành công** rồi cấp quyền. Phải kiểm tra ID Token/phiên và các thông tin bảo đảm tương ứng.

### Phân biệt yêu cầu với kết quả

**RP yêu cầu** `acr_values=urn:example:phishing-resistant` là một **đề nghị** trong giao thức. Nó **không chứng minh** IdP đã đạt mức đó. RP phải kiểm tra `acr` thực nhận và chính sách của mình. IdP có thể không đáp ứng được mức yêu cầu; hệ thống phải xử lý thất bại hoặc mức thấp một cách an toàn.

**Dùng `max_age=0`** có thể yêu cầu xác thực ngay theo ngữ nghĩa OIDC; nhưng nếu chính sách đòi MFA chống phishing, vẫn cần yêu cầu/kiểm tra mức bảo đảm tương ứng chứ không chỉ ép nhập lại mật khẩu.

Tài liệu: [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

## 12. OAuth API: RFC 9470 cho RS yêu cầu step-up

Một ứng dụng giao diện có thể không biết trước mọi chính sách của từng API. **Resource Server (RS)** mới là nơi biết endpoint đang yêu cầu mức xác thực cao hơn. RFC 9470 cung cấp một cách chuẩn để RS phản hồi rằng **access token hiện tại chưa có đủ độ mạnh hoặc độ mới của xác thực người dùng**.

### Luồng khái niệm

1. Client gửi access token tới API.
2. API xác minh token và nhận thấy **mức xác thực gắn với token chưa đủ**.
3. API trả về **HTTP 401** cùng thử thách `WWW-Authenticate` báo `insufficient_user_authentication`, kèm `acr_values` và/hoặc `max_age`.
4. Client khởi tạo authorization request mới đến Authorization Server/IdP theo yêu cầu.
5. IdP thực hiện xác thực người dùng thích hợp và phát access token mới có hoặc tham chiếu tới **ngữ cảnh xác thực** tương ứng.
6. Client thử lại API; **API tự kiểm tra** access token mới và chính sách hiện tại trước khi trả tài nguyên.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:assurance:phishing-resistant",
  max_age="300"
```

**Đây là ví dụ cú pháp theo ý tưởng RFC 9470**, trong đó `urn:example:...` là giá trị giả định, còn `300` giây là giá trị minh họa theo chính sách ứng dụng, **không phải thời hạn chuẩn bắt buộc**.

### Bốn điểm quan trọng

- **401 yêu cầu xác thực tăng cường** khác với **403 từ chối do thiếu quyền**: hoàn tất step-up không cấp thêm quyền mà tài khoản vốn không có.
- **RS phải enforce lại** mức bảo đảm, độ mới và quyền sau khi nhận token mới, không tin rằng client “đã làm step-up”.
- **Access token** cần chứa hoặc tham chiếu thông tin xác thực mà RS có thể đánh giá một cách đáng tin; không dựa vào ID Token dành cho RP như thể đó là access token của API.
- Với client **không có người dùng tương tác** (service-to-service), đòi OIDC user step-up thường không phù hợp. Cần chính sách xác thực workload/authorization riêng.

RFC: [OAuth 2.0 Step Up Authentication Challenge Protocol – RFC 9470](https://www.rfc-editor.org/rfc/rfc9470.html).

## 13. SAML: yêu cầu xác thực lại và mức bảo đảm

Ở ứng dụng sử dụng SAML 2.0, SP có thể gửi **AuthnRequest** để yêu cầu IdP xác thực lại:

- `ForceAuthn="true"`: yêu cầu IdP thực hiện xác thực lại theo ngữ nghĩa SAML, thay vì chỉ tận dụng phiên trước.
- `RequestedAuthnContext`: trình bày lớp/ngữ cảnh xác thực SP muốn IdP thực hiện, nếu IdP hỗ trợ.
- `AuthnInstant` trong AuthnStatement: thời điểm IdP khẳng định sự kiện xác thực.
- `AuthnContextClassRef`: lớp/ngữ cảnh xác thực được báo đã sử dụng.
- `InResponseTo`: liên kết assertion với yêu cầu mà SP đã phát theo profile áp dụng.

**Không nhầm `ForceAuthn=true` với “chắc chắn đã dùng MFA”.** IdP có thể xác thực lại ở mức yếu nếu không có chính sách/ngữ cảnh phù hợp. SP phải kiểm tra **thời gian, AuthnContext và các điều kiện tin cậy** của assertion.

SP còn phải kiểm tra chữ ký, issuer, audience, recipient/destination, điều kiện thời gian, subject và request correlation. **Một assertion mới không mặc nhiên là một sự kiện MFA mới**.

Tài liệu: [OASIS SAML 2.0](https://www.oasis-open.org/standard/saml/).

## 14. Mức bảo đảm và độ mới đều phải đạt

Có hai trục độc lập cần kiểm tra:

1. **Strength / assurance:** phương thức và quá trình đã đạt mức được quy định chưa?
2. **Freshness / recency:** lần đạt mức đó có đủ gần thời điểm thao tác không?

| Tình huống | Mức bảo đảm | Độ mới | Quyết định |
| --- | --- | --- | --- |
| Passkey UV/phishing-resistant vừa dùng | Đạt | Đạt | Có thể tiếp tục nếu đúng quyền, phiên, mục đích |
| Passkey UV từ sáng nay, hành động yêu cầu xác thực vừa thực hiện | Đạt | **Không đạt** | Yêu cầu xác thực lại |
| Mật khẩu vừa nhập trong khi policy yêu cầu FIDO2 | **Không đạt** | Đạt | Step-up bằng phương thức phù hợp |
| Token mới phát từ phiên IdP cũ | Chưa chứng minh thay đổi | Không thể suy từ `iat` | Kiểm tra `auth_time`/ngữ cảnh |
| OIDC `acr` không được IdP cam kết ý nghĩa | Chưa đủ bằng chứng | Có thể có thời gian | Không cấp quyền mức cao |
| Passkey mạnh tại IdP nhưng local credential đã bị revoke | IdP có thể đạt | Có thể đạt | Vẫn kiểm tra trạng thái local/hành động |

**Thời hạn 5 phút hoặc 15 phút trong một ví dụ không phải tiêu chuẩn chung.** Ứng dụng quyết định ngưỡng theo phân loại rủi ro, yêu cầu bảo đảm và các chuẩn có hiệu lực. Cần tránh “dùng lại một sự kiện step-up vô hạn” chỉ vì token tiếp tục được làm mới.

## 15. Phiên IdP, phiên ứng dụng và phiên API không phải một

Sau khi đăng nhập SSO:

- **IdP** có phiên riêng để hỗ trợ những lần chuyển hướng sau.
- **RP** có session cookie hoặc token phiên riêng.
- **API** có thể chấp nhận access token với hạn và phạm vi riêng.
- **Local step-up grant** (nếu có) là bằng chứng khác, có thể chỉ hợp lệ trong một khoảng và mục đích hẹp.

### Những lỗi phải tránh

**Lỗi A – Silent SSO được coi là xác thực lại.** IdP phát assertion mới dựa vào phiên cũ; RP nhìn thời điểm phát token thay vì `auth_time`.

**Lỗi B – Logout IdP mà RP vẫn mở.** Nếu không có phối hợp logout/revocation, phiên ứng dụng vẫn có thể sống. RP phải có timeout và thu hồi phù hợp.

**Lỗi C – Local step-up tại ứng dụng A được coi là mức bảo đảm của ứng dụng B.** Không có cơ chế ủy quyền/tin cậy phù hợp, B không nên thừa hưởng bằng chứng do A tự xác minh.

**Lỗi D – Access token còn hiệu lực sau khi quyền đã bị thu hồi.** API phải có chính sách đánh giá quyền/trạng thái và cơ chế giảm cửa sổ thu hồi.

**Lỗi E – Grant step-up còn sống sau đổi mật khẩu, mất khóa hoặc recovery.** Phải xác định sự kiện nào khiến grant cũ bị hủy.

**Nguyên tắc:** mỗi thành phần quản lý phiên/token phải hiểu rõ nguồn xác thực mà nó tin và **khi nào sự tin cậy đó chấm dứt**.

## 16. Tính nhất quán khi có nhiều IdP

Một ứng dụng có thể chấp nhận người dùng từ **IdP doanh nghiệp, IdP đối tác và một nền tảng bên ngoài**. Cùng một tên `acr` không nhất thiết có nghĩa tương đương.

Ví dụ:

- IdP A dùng `strong` cho passkey có UV.
- IdP B dùng `strong` cho mật khẩu + SMS.
- IdP C không phát `acr` nhưng ghi `amr` theo cách riêng.

Nếu ứng dụng chấp nhận tất cả chỉ vì chuỗi `strong`, chính sách chống phishing có thể bị **downgrade**.

### Cách thiết kế

- Xây dựng **assurance mapping theo từng issuer**.
- Chỉ tin issuer đã được đăng ký và key/signature hợp lệ.
- Ánh xạ `issuer + subject` tới tài khoản nội bộ theo cơ chế ổn định; không dựa duy nhất vào email có thể đổi.
- Xác định trường hợp IdP **không cung cấp bằng chứng đủ mức**: chuyển sang một luồng được chấp nhận, local step-up đã phê duyệt, hoặc từ chối.
- Không cho người dùng **đổi IdP trong lúc step-up** để né chính sách mà không có kiểm tra account-linking.
- Rà soát thay đổi khi IdP nâng cấp, đổi cơ chế MFA hoặc thay ý nghĩa claim.

**Không phải mọi IdP đều hỗ trợ step-up theo cùng giao thức/claim.** Đó là dữ liệu cần kiểm tra qua hợp đồng và thử nghiệm, không suy từ việc IdP có tính năng “MFA”.

## 17. Identity linking: step-up đúng người nào?

Trong federation, **đã xác thực tại IdP** chưa đủ nếu RP liên kết sai tài khoản.

Cần kiểm tra:

1. **Issuer dự kiến** và subject định danh từ assertion hợp lệ.
2. Liên kết giữa federated identifier và **RP account** được tạo/xác minh theo chính sách.
3. Account còn hoạt động, chưa bị khóa và có quyền sử dụng tài nguyên.
4. Step-up request gắn đúng **RP account/session**, không để client đổi account ở bước callback.
5. Nếu người dùng có nhiều danh tính/tenant, mức bảo đảm và quyền áp dụng đúng **tenant/ngữ cảnh**.
6. Khi tài khoản bị liên kết lại, sự kiện đó phải được coi là **thay đổi bảo mật nhạy cảm** có kiểm toán.

**Ví dụ lỗi:** người dùng B xác thực thành công tại IdP nhưng ứng dụng nhận email trùng/alias rồi gắn kết quả B vào tài khoản quản trị A. Dù IdP đã làm MFA mạnh, RP vẫn cấp sai quyền.

**Giải pháp:** dùng mapping đáng tin dựa trên định danh liên kết được quản lý, không chỉ một thuộc tính hồ sơ tự khai báo hoặc địa chỉ email chưa được xác minh đúng ngữ cảnh.

## 18. Tài nguyên quyết định, ứng dụng phối hợp, IdP xác thực

Trong kiến trúc nhiều tầng, **API/Resource Server là nơi thường biết mức rủi ro thực**. Một trang giao diện “Xem hồ sơ” có thể gọi API chứa dữ liệu nhạy cảm hơn dự kiến.

### Ma trận trách nhiệm minh họa

| Việc cần làm | IdP / AS | Ứng dụng / RP | API / RS |
| --- | --- | --- | --- |
| Định nghĩa mức bảo đảm được hỗ trợ | **Chịu trách nhiệm mô tả/thực thi** | Đối chiếu với rủi ro nghiệp vụ | Biết mức cần cho endpoint |
| Đánh giá yêu cầu bước tăng cường | Thực hiện mức được yêu cầu | Khởi tạo/điều phối UX | **Quyết định bắt buộc tại tài nguyên** |
| Xác minh authenticator | **Có**, nếu IdP-centric | **Có**, nếu local | Thường tin bằng chứng đã xác minh qua token/hợp đồng |
| Phát assertion/access token | **Có** | Nhận và kiểm tra | Nhận và kiểm tra token |
| Kiểm tra `acr/auth_time` hoặc bằng chứng tương đương | Phát nội dung chính xác | **Có** | **Có**, nếu policy dựa vào nó |
| Phân quyền tài nguyên | Không biết hết chính sách ứng dụng | Có ở cấp hành động | **Có ở endpoint** |
| Phê duyệt nội dung giao dịch | Không mặc nhiên | **Có**, nếu nghiệp vụ yêu cầu | Kiểm tra giao dịch trước thực thi |
| Thu hồi local grant/phiên | Thu hồi phiên IdP | Thu hồi phiên RP | Giảm hiệu lực token/grant theo policy |

**Không được bỏ kiểm tra tại API chỉ vì ứng dụng đã khóa nút trong giao diện.** Client có thể bị thay đổi hoặc gọi API trực tiếp. Chính API phải bảo vệ tài nguyên.

## 19. Trường hợp IdP không đáp ứng mức step-up yêu cầu

Điều này thường xảy ra khi:

- IdP chỉ hỗ trợ SMS/TOTP, trong khi thao tác yêu cầu **phishing-resistant MFA**.
- IdP không cung cấp `auth_time` đáng tin, không phân biệt được phiên cũ với xác thực lại.
- IdP không phát `acr`/assurance theo hợp đồng hoặc không bảo đảm UV.
- Người dùng không có authenticator phù hợp.
- Một IdP đối tác không hỗ trợ tham số `max_age` hoặc không cho RP yêu cầu mức cao hơn.

### Các phương án theo thứ tự ưu tiên

1. **Nâng năng lực IdP** hoặc cấu hình chính sách phương thức mạnh phù hợp.
2. Cung cấp **phương thức thay thế tương đương** mà IdP hỗ trợ.
3. Nếu có lý do rõ, dùng **local step-up** được bảo vệ đầy đủ, gắn đúng account/session và có quy trình enrollment/recovery.
4. **Giảm phạm vi tài nguyên/hành động** cho đến khi người dùng đạt mức bảo đảm cần thiết.
5. **Từ chối thao tác** khi không có cách đáp ứng mà rủi ro vẫn vượt ngưỡng.

**Không thay thế âm thầm bằng yếu tố yếu hơn** rồi giữ nguyên nhãn “MFA mạnh”. Nếu tổ chức có chính sách ngoại lệ, mỗi ngoại lệ phải có chủ sở hữu, thời hạn, biện pháp bù đắp và thẩm quyền hợp lệ; ngoại lệ **không làm biến một luồng yếu thành đạt AAL bắt buộc**.

## 20. Giao dịch nghiệp vụ: IdP không sở hữu nội dung cần duyệt

Một IdP có thể biết rằng “người dùng vừa hoàn tất xác thực bằng phương thức mạnh”, nhưng không nhất thiết biết:

- Đối tượng nhận chuyển tiền.
- Số tiền, đồng tiền, tài khoản nguồn.
- Quyền quản trị nào sẽ được cấp cho ai.
- Tệp dữ liệu nào sẽ được xuất.
- Phiên bản nội dung nào đã hiển thị trên màn hình.

Vì thế, bước **phê duyệt nội dung giao dịch** thường phải được bảo vệ tại **ứng dụng hoặc hệ thống nghiệp vụ**, nơi dữ liệu được quản lý.

### Quy trình an toàn

1. Ứng dụng chốt **transaction ID/version/snapshot** của dữ liệu quan trọng.
2. Yêu cầu mức step-up phù hợp tại IdP nếu hiện tại chưa đủ.
3. Khi quay về, RP kiểm tra **assurance, freshness, account/session**.
4. Người dùng xác nhận nội dung giao dịch trên một đường/giao diện phù hợp rủi ro.
5. Nếu yêu cầu **chữ ký trên nội dung**, thiết kế cơ chế ký/xác nhận riêng có độ tin cậy tương ứng.
6. Ngay trước thực thi, API kiểm tra giao dịch **chưa đổi**, quyền còn đủ và phê duyệt chưa hết hạn/đã dùng.
7. Thực hiện một lần, ghi audit an toàn.

**Không đồng nhất “WebAuthn tại IdP đạt UV” với “người dùng đã ký nội dung giao dịch tại RP”.** Cần đánh giá riêng **authentication**, **transaction authorization** và **data integrity**.

## 21. Rủi ro khi step-up tại ứng dụng nhưng SSO không biết

Nếu ứng dụng tự kiểm tra khóa local, SSO tại IdP có thể vẫn chỉ có một phiên xác thực mức thấp.

Hệ quả:

- Những ứng dụng khác **không được tự tin** rằng người dùng đã đạt mức cao.
- IdP **không nên phát lại `acr` mức cao** dựa trên một thông tin local chưa được trao đổi/ủy quyền đúng.
- Đăng xuất hoặc revoke credential local phải ảnh hưởng tới **grant local**; IdP có thể cần nhận tín hiệu riêng nếu chính sách tích hợp quy định.
- Trung tâm an ninh cần kết hợp log **IdP và RP** để điều tra tình huống.
- Khi hỗ trợ khách hàng reset yếu tố local, **hợp đồng quản trị phải nêu rõ** ai kiểm tra danh tính và thu hồi.

**Cách giảm phức tạp:** chỉ để local step-up phục vụ một tập hành động hẹp, có owner rõ và policy riêng. Không biến nó thành hệ thống danh tính thứ hai thay thế toàn bộ IdP mà không có kế hoạch quản trị.

## 22. Threat model: điểm nào có thể làm step-up thất bại?

| ID | Nguy cơ | Lỗ hổng thiết kế thường gặp | Kiểm soát |
| --- | --- | --- | --- |
| T01 | **Assurance downgrade** | RP yêu cầu FIDO nhưng chấp nhận OTP yếu từ IdP | So khớp `acr/method` với policy, fail closed |
| T02 | **Stale authentication** | Token mới có `iat` mới, nhưng `auth_time` cũ | Kiểm tra thời điểm xác thực đáng tin |
| T03 | **Cross-account binding** | Assertion đúng người B được liên kết nhầm vào account A | Mapping issuer+subject, session correlation |
| T04 | **Cross-client/tenant** | Token của client/tenant khác được chấp nhận | Kiểm tra audience, issuer, tenant, recipient |
| T05 | **UI-only enforcement** | Frontend ẩn nút, API không yêu cầu step-up | Kiểm tra tại RS/endpoint |
| T06 | **Replay/callback injection** | Phản hồi cũ hoặc không khớp request được dùng lại | State/nonce/InResponseTo/challenge kiểm tra đúng |
| T07 | **Local authenticator takeover** | Session cũ cho thêm khóa local không step-up | Bảo vệ enrollment, reauthentication, cảnh báo |
| T08 | **Fallback/recovery bypass** | Help desk bỏ MFA dễ hơn chính sách | Xác minh phục hồi, phân quyền, approval/audit |
| T09 | **Session confusion** | Grant ứng dụng A được dùng cho B | Scope theo RP, session, purpose, thời hạn |
| T10 | **IdP unavailable** | Mở bypass toàn hệ thống khi SSO lỗi | Kế hoạch khẩn cấp có owner, scope, hạn và giám sát |
| T11 | **Transaction tampering** | IdP MFA đúng nhưng giao dịch bị đổi sau đó | Snapshot/version, xác nhận nội dung, chống TOCTOU |
| T12 | **Revocation gap** | Thu hồi quyền/khóa nhưng session/token còn sống | TTL, revocation, event propagation và kiểm tra quyền |

**Bảo mật không dừng ở khâu “IdP đăng nhập thành công”.** Cần kiểm tra **bằng chứng, vị trí quyết định và đường vòng** ở tất cả thành phần.

## 23. Ba kịch bản lựa chọn kiến trúc

### Kịch bản A – Bộ ứng dụng nội bộ nhân viên

**Bối cảnh:** nhiều ứng dụng văn phòng dùng chung IdP. Quản trị viên cần phishing-resistant MFA, nhân viên thường dùng MFA theo mức rủi ro.

**Chọn:** **IdP-centric** cho xác thực; RP/API quyết định step-up theo thao tác.

**Vì sao:** credential, thiết bị, khôi phục và phương thức được quản lý tập trung; không nhân bản kho khóa cho mỗi ứng dụng.

**Kiểm thử quan trọng:** ứng dụng phải từ chối khi IdP chỉ trả phiên cũ hoặc mức MFA thấp; API không có đường gọi trực tiếp bypass chính sách.

### Kịch bản B – Hệ thống phê duyệt giao dịch có giá trị cao

**Bối cảnh:** người dùng đã đăng nhập IdP nhưng cần duyệt giao dịch với đối tượng, số tiền và điều kiện cụ thể.

**Chọn:** **Hybrid**. IdP thực hiện step-up để chứng minh danh tính; ứng dụng sở hữu transaction authorization và xác nhận nội dung.

**Vì sao:** IdP không biết bản ghi giao dịch đầy đủ; ứng dụng phải kiểm soát việc thay đổi dữ liệu giữa xác thực và thực thi.

**Kiểm thử quan trọng:** sau step-up, đổi số tiền/người nhận phải hủy phê duyệt; response từ giao dịch A không được dùng cho giao dịch B.

### Kịch bản C – Ứng dụng chuyên biệt với yêu cầu riêng

**Bối cảnh:** ứng dụng thực hiện nghiệp vụ nhạy cảm, IdP hiện tại chưa hỗ trợ một yêu cầu thiết bị/khóa cụ thể; tổ chức chấp thuận ứng dụng quản lý credential bổ sung.

**Chọn:** **Local step-up có phạm vi hẹp**, chỉ khi có khả năng quản lý enrollment/recovery, audit và vòng đời khóa đúng tiêu chuẩn.

**Vì sao:** đáp ứng yêu cầu mà IdP chưa hỗ trợ nhưng tránh hạ mức bảo đảm của hành động.

**Kiểm thử quan trọng:** credential local bị thu hồi không còn được dùng; account mapping từ IdP đúng; step-up local không bị dùng ở RP khác ngoài phạm vi.

**Nếu không thể bảo vệ local authenticator đầy đủ,** phương án đúng có thể là **chặn hành động** và nâng cấp IdP thay vì triển khai một luồng OTP tự xây yếu.

## 24. Mẫu chính sách lựa chọn nơi step-up

Để tránh quyết định tùy từng lập trình viên hay từng ứng dụng, nên có **policy matrix** được chủ sở hữu hệ thống và an ninh cùng phê duyệt.

| Action | Required assurance | Freshness | Where to step up | Owner / Enforcement |
| --- | --- | --- | --- | --- |
| `VIEW_STANDARD` | Phiên cơ sở hợp lệ | Theo session policy | Không cần thêm nếu phiên đạt | RP/API |
| `EXPORT_SENSITIVE` | MFA được phê duyệt | Trong ngưỡng policy | IdP | RP yêu cầu; API enforce |
| `ADD_ADMIN` | Phishing-resistant, UV nếu quy định | Mới theo policy | IdP | IdP verify; API kiểm quyền; audit |
| `APPROVE_TRANSFER` | MFA mạnh + xác nhận giao dịch | Theo từng giao dịch | Hybrid | IdP authenticate; RP/API authorize transaction |
| `SPECIAL_DEVICE_ACTION` | Credential/thiết bị đặc thù đã duyệt | Theo yêu cầu | Local trong phạm vi hẹp | Ứng dụng quản lý credential, API enforce |
| `RESET_MFA` | Quy trình phục hồi đã phê duyệt | Theo recovery policy | IdP/help desk có kiểm soát | IAM/Security + logging |

*Đây là dữ liệu minh họa; không phải thời hạn hoặc danh mục bắt buộc theo NIST.*

### Mỗi dòng policy phải có

- **Bằng chứng thế nào là đạt?** Claim/credential nào, issuer nào được tin?
- **Ai ra quyết định?** UI, backend, IdP, API?
- **Khi không đạt?** Điều hướng step-up, từ chối hay quy trình recovery?
- **Độ mới và phạm vi?** Theo session, hành động hay transaction?
- **Có đường vòng?** API, mobile, tài khoản local, legacy, help desk?
- **Ai kiểm thử và bảo trì?** Người chịu trách nhiệm, alert và thời điểm rà soát.

**Thiết kế policy một nơi không đủ nếu endpoint không enforce.** Kết quả cuối cùng phải được kiểm tra trên đường truy cập thật.

## 25. Kiểm thử tích hợp theo từng mô hình

Chỉ thử với tài khoản, thiết bị và hệ thống **được ủy quyền**, không tắt bảo vệ của môi trường thật ngoài quy trình đã phê duyệt.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| RP yêu cầu IdP mức mạnh, IdP chỉ trả mật khẩu | **Từ chối step-up** hoặc yêu cầu phương thức đạt chuẩn |
| RP yêu cầu độ mới, IdP phát token mới từ phiên cũ | Không coi `iat` mới là MFA mới; kiểm tra `auth_time` |
| Token/assertion sai issuer hoặc audience | Từ chối |
| OIDC phản hồi không khớp state/nonce/request | Từ chối |
| SAML assertion không khớp request hoặc sai AuthnContext | Từ chối |
| IdP A/B đều trả `acr=strong` nhưng định nghĩa khác nhau | Áp mapping theo issuer, không suy từ chuỗi |
| Step-up account B đưa vào phiên account A | Từ chối |
| User đủ MFA nhưng không có quyền cấp admin | **403/deny theo policy**; không nâng quyền |
| UI thực hiện step-up, client gọi API bằng token cũ | API từ chối yêu cầu không đủ assurance |
| RFC 9470 RS trả 401 `insufficient_user_authentication` | Client có khả năng yêu cầu token mới; RS kiểm lại |
| Token mới không có bằng chứng mức/thời gian cần thiết | API vẫn từ chối; không loop vô hạn |
| Đăng nhập từ client không có người dùng tương tác | Không yêu cầu user MFA không thể thực hiện; áp chính sách workload |
| Local passkey chưa đăng ký đúng RP account | Từ chối |
| Local authenticator bị thu hồi | Từ chối assertion mới |
| Session cũ cho phép thêm local credential không step-up | Bị chặn theo policy |
| IdP session logout nhưng RP session còn sống | Kiểm tra timeout/revoke của RP theo thiết kế |
| Local step-up ở app A được dùng như bằng chứng của app B | Từ chối nếu không có hợp đồng tin cậy |
| Transaction được sửa sau step-up | Hủy phê duyệt/đòi xác nhận lại |
| Callback step-up bị replay hoặc qua sai tab | Không hoàn tất yêu cầu khác |
| Recovery/help desk reset yếu tố làm hạ bảo đảm | Áp quy trình kiểm chứng, không bypass im lặng |
| IdP ngừng dịch vụ | Kích hoạt BCP được duyệt, không mở bỏ MFA diện rộng |
| Khi yêu cầu thiết bị hỗ trợ truy cập đặc biệt | Có phương thức thay thế đạt assurance nếu khả thi |
| Mọi sự kiện step-up thất bại/thành công | Có audit đủ ngữ cảnh, không log OTP/private key/token |

### Kết quả phải có bằng chứng

Mỗi ca kiểm thử nên ghi **mức yêu cầu, mức thực nhận, issuer/account, thời điểm xác thực, phiên/request, kết quả của RP/API và audit event**. Không đánh giá chỉ bằng việc giao diện đã hiển thị màn hình MFA hay IdP đã gửi người dùng quay lại.

## 26. Bài tập tự đánh giá

**Bài 1 – Ứng dụng nên chọn mô hình nào?**

Một doanh nghiệp có 20 ứng dụng nội bộ cùng tin một IdP đã hỗ trợ passkey với UV. Các ứng dụng chỉ cần cấp quyền theo vai trò và không có giao dịch phải ký nội dung.

**Đáp án:** Thường ưu tiên **IdP-centric** để dùng chung quản trị authenticator và chính sách; ứng dụng/API vẫn quyết định khi nào cần step-up và kiểm tra quyền từng tài nguyên.

**Bài 2 – Tại sao dùng `acr=high` không đủ?**

Ứng dụng dùng nhiều IdP, một IdP gán `high` cho mật khẩu + SMS, IdP khác gán `high` cho khóa FIDO2.

**Đáp án:** Vì **giá trị assurance phụ thuộc định nghĩa của từng issuer**. Cần mapping, hợp đồng tin cậy và kiểm tra cách thực thi; không dùng một chuỗi chung để suy ra phishing-resistant MFA.

**Bài 3 – Một token mới nhưng xác thực cũ**

API đòi step-up gần đây. Client vừa lấy access token bằng refresh token, không có tương tác người dùng.

**Đáp án:** **Chưa có bằng chứng reauthentication mới.** API phải kiểm tra authentication context/age gắn token, và nếu chưa đủ có thể yêu cầu step-up theo RFC 9470.

**Bài 4 – Vì sao IdP không quyết định số tiền?**

IdP hoàn tất WebAuthn UV khi người dùng duyệt giao dịch, nhưng sau đó số tiền bị sửa trước khi API thực thi.

**Đáp án:** IdP xác thực **người dùng**, không mặc nhiên xác minh **nội dung giao dịch**. RP/API phải giữ snapshot/phiên bản, kiểm tra khi thực thi và yêu cầu phê duyệt mới nếu dữ liệu đổi.

**Bài 5 – Local step-up có dùng được cho toàn bộ SSO?**

Ứng dụng A kiểm tra WebAuthn trực tiếp, sau đó ghi local flag `mfa_strong=true`. Ứng dụng B nhìn thấy IdP session cũ.

**Đáp án:** **Không tự động.** B không nên tin sự kiện local của A khi chưa có giao thức và hợp đồng tin cậy phù hợp; IdP cũng không được tự phát khẳng định mới dựa trên một cờ của A không được kiểm chứng.

**Bài 6 – Lỗi chọn nơi thực thi**

Frontend bắt người dùng làm MFA trước khi hiện nút tải dữ liệu, nhưng endpoint API tải dữ liệu không kiểm tra assurance.

**Đáp án:** Đây là **UI-only enforcement**. API/RS phải kiểm tra token/bằng chứng và mức xác thực tại điểm truy cập thực.

**Bài 7 – IdP không hỗ trợ đúng mức**

Một tài khoản quản trị chỉ có TOTP ở IdP, trong khi chính sách yêu cầu phishing-resistant MFA.

**Đáp án:** Không coi TOTP là đạt bảo đảm đó. Nâng IdP, cấp phương thức tương đương hoặc local step-up được quản lý an toàn; nếu vẫn không đáp ứng và rủi ro không chấp nhận được, **từ chối hành động**.

## 27. Checklist chọn và vận hành nơi thực hiện step-up

- [ ] Đã xác định **hành động/tài nguyên** nào thật sự yêu cầu tăng bảo đảm.
- [ ] Phân biệt **ai yêu cầu**, **ai xác thực yếu tố** và **ai cấp quyền**.
- [ ] Có lựa chọn rõ: **IdP-centric, application-local hoặc hybrid** và lý do.
- [ ] Nếu IdP-centric, IdP có thể **enforce phương thức/mức bảo đảm thực sự**, không chỉ quảng cáo “MFA”.
- [ ] Có hợp đồng về ý nghĩa `acr/amr`, `auth_time` và các yêu cầu tương ứng.
- [ ] RP kiểm tra **assertion/token, issuer, audience, signature, expiry và request correlation**.
- [ ] RP không dùng token `iat` hay silent SSO làm bằng chứng xác thực mới.
- [ ] Nếu dùng OAuth API, RS enforce assurance tại endpoint; có thể dùng RFC 9470 khi phù hợp.
- [ ] Đã tách **mức bảo đảm** khỏi **độ mới xác thực**, kiểm tra cả hai.
- [ ] Mỗi RP có chính sách session, logout và revoke phù hợp, không chỉ phụ thuộc phiên IdP.
- [ ] Account mapping dựa vào định danh liên kết đáng tin, không chỉ email/nhãn client.
- [ ] Với nhiều IdP, có **assurance mapping theo issuer** và chính sách khi thiếu claim.
- [ ] Nếu local step-up, ứng dụng bảo vệ **enrollment, credential storage, recovery, revocation và audit**.
- [ ] Bằng chứng local không tự bị dùng cho RP khác ngoài phạm vi/hợp đồng.
- [ ] Khi IdP không đáp ứng mức cần, hệ thống **không downgrade im lặng**.
- [ ] Có phương thức thay thế/khôi phục an toàn và hỗ trợ khả năng tiếp cận.
- [ ] Giao dịch nhạy cảm có **authorization và xác nhận nội dung** riêng, không nhầm với IdP MFA.
- [ ] Mọi đường truy cập — web, mobile, API, legacy và help desk — áp kiểm soát nhất quán.
- [ ] Có giám sát thất bại step-up, vòng lặp yêu cầu, thay đổi MFA và hoạt động bất thường.
- [ ] Đã kiểm thử **claim sai, thiếu độ mới, sai tenant/account, revoke, replay, API bypass và transaction tampering**.
- [ ] Tổ chức định kỳ rà soát năng lực IdP, hợp đồng claim, loại authenticator và chính sách theo rủi ro.

## Ghi nhớ

- **Ứng dụng/API biết hành động cần bảo vệ; IdP thường biết cách xác thực người dùng.** Hai trách nhiệm cần hợp tác, không thay thế nhau.
- **IdP-centric** phù hợp khi có nhiều ứng dụng và một hệ thống MFA mạnh được quản lý tập trung.
- **Application-local** phù hợp cho nhu cầu đặc thù có lý do rõ nhưng đòi ứng dụng quản lý thêm một vòng đời credential an toàn.
- **Hybrid** hữu ích khi cần IdP xác thực danh tính còn ứng dụng **phê duyệt nội dung giao dịch**.
- **Yêu cầu step-up không phải bằng chứng đã step-up**: RP/API phải xác minh mức và thời điểm thực nhận.
- **`acr/amr` chỉ có ý nghĩa theo hợp đồng tin cậy; `auth_time` khác `iat`.**
- **API phải enforce tại tài nguyên**; MFA chỉ ở giao diện không đủ.
- **Không tự truyền trạng thái step-up giữa nhiều phiên, RP hoặc IdP** khi chưa có cơ chế tin cậy.
- **MFA mạnh không thay authorization, session management, bảo vệ giao dịch và recovery.**

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mức bảo đảm, xác thực lại, authenticator và quản lý phiên.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): vai trò IdP/RP, bảo vệ assertion, giao thức federation và quan hệ tin cậy.
- [NIST SP 800-63C-4 – Common Federation Requirements](https://pages.nist.gov/800-63-4/sp800-63c/Federation/): kiểm tra assertion và thiết lập phiên RP.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `max_age`, `auth_time`, `acr`, `amr`, `nonce` và xác minh ID Token.
- [IETF RFC 9470 – OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470.html): `insufficient_user_authentication`, `acr_values`, `max_age` và step-up tại Resource Server.
- [OASIS – SAML 2.0](https://www.oasis-open.org/standard/saml/): AuthnRequest, `ForceAuthn`, `RequestedAuthnContext` và thời điểm xác thực.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): RP ID, origin, UV/UP, challenge và kiểm tra bằng chứng mật mã.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, step-up và các điều kiện đăng nhập.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phương thức MFA, đăng ký, recovery và giảm rủi ro downgrade.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc và phê duyệt nội dung giao dịch.

**Phạm vi sử dụng:** Các mô hình, ma trận và giá trị assurance trong bài là ví dụ để học và đánh giá kiến trúc trong phạm vi được ủy quyền. Khi áp dụng thực tế phải đối chiếu **mức bảo đảm, chuẩn giao thức, hợp đồng IdP–RP, yêu cầu pháp lý và chính sách vận hành** đang có hiệu lực.
