# SAML endpoint

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của Security Assertion Markup Language (SAML) 2.0 trong đăng nhập liên kết giữa Identity Provider (IdP) và Service Provider (SP).
- Nhận diện các endpoint SAML như Single Sign-On (SSO), Assertion Consumer Service (ACS), Single Logout (SLO) và metadata endpoint.
- Mô tả luồng SP-initiated và IdP-initiated, các binding thường gặp và dữ liệu được truyền qua từng bước.
- Thiết lập trust dựa trên entity ID, metadata, chứng thư ký và cấu hình endpoint.
- Xác minh Response và Assertion theo chữ ký, audience, recipient, destination, request correlation và thời gian.
- Giảm rủi ro XML Signature Wrapping, replay, login CSRF, open redirect, lộ assertion và cấu hình trust sai.
- Quản lý vòng đời chứng thư, session, attribute, provisioning và kiểm thử SAML endpoint có phạm vi.

## 1. SAML endpoint trong identity attack surface

**SAML (Security Assertion Markup Language)** là chuẩn dựa trên XML dùng để trao đổi thông tin xác thực và thuộc tính giữa các miền bảo mật. SAML 2.0 thường được dùng cho Single Sign-On (SSO), cho phép người dùng xác thực tại một Identity Provider (IdP) rồi truy cập ứng dụng đóng vai trò Service Provider (SP) mà không phải đăng nhập lại riêng tại từng ứng dụng.

Một **SAML endpoint** là URL mà IdP hoặc SP sử dụng để gửi, nhận hoặc xử lý thông điệp SAML. Những endpoint thường gặp gồm:

- IdP Single Sign-On Service: nhận AuthnRequest từ SP và thực hiện luồng đăng nhập.
- SP Assertion Consumer Service (ACS): nhận SAML Response từ IdP và xử lý Assertion.
- Single Logout Service (SLO): tiếp nhận hoặc gửi thông điệp đăng xuất liên kết.
- Metadata endpoint: cung cấp thông tin entity, endpoint, binding và chứng thư công khai.
- Artifact Resolution Service: giải quyết SAML artifact qua kênh back-channel trong kiến trúc có sử dụng artifact binding.

Các endpoint này tạo ranh giới tin cậy giữa hệ thống quản lý danh tính và ứng dụng. Nếu ACS chấp nhận assertion sai chữ ký, sai audience hoặc không gắn với request hợp lệ, người gọi có thể bị mạo danh. Nếu metadata hoặc chứng thư bị thay đổi trái phép, hai bên có thể tin nhầm endpoint hoặc khóa ký. Nếu SLO xử lý không đúng, phiên có thể còn hiệu lực sau khi người dùng tưởng đã đăng xuất.

Bề mặt tấn công SAML không chỉ là một URL ACS. Nó bao gồm cấu hình IdP/SP, metadata, chứng thư, XML parser, binding, RelayState, NameID, attribute mapping, session và quy trình cấp/thu hồi quyền.

## 2. Các vai trò và khái niệm chính

### 2.1. Identity Provider và Service Provider

| Thành phần | Vai trò | Trách nhiệm bảo mật |
|---|---|---|
| Identity Provider (IdP) | Xác thực người dùng và phát hành SAML Response/Assertion | Xác minh người dùng, áp dụng MFA/chính sách đăng nhập, ký thông điệp, giới hạn attribute được phát hành |
| Service Provider (SP) | Cung cấp ứng dụng và tiêu thụ SAML Assertion | Gửi AuthnRequest khi cần, xác minh Response/Assertion, tạo phiên và ánh xạ danh tính |
| Browser / User Agent | Chuyển thông điệp giữa IdP và SP trong browser SSO | Không được xem là kênh tin cậy để tự xác minh nội dung SAML |
| Metadata publisher | Công bố cấu hình SAML của entity | Bảo vệ tính xác thực, tính toàn vẹn và quy trình cập nhật metadata |
| Administrator | Cấu hình quan hệ tin cậy và vòng đời tích hợp | Phê duyệt entity, endpoint, certificate, attribute và thay đổi |

Một tổ chức có thể vận hành IdP cho nhiều ứng dụng SP, hoặc một ứng dụng SP tin cậy nhiều IdP. Mỗi quan hệ trust cần được quản lý như một tích hợp riêng với owner, phạm vi, môi trường và thời hạn xem xét.

### 2.2. Entity ID

Entity ID là định danh duy nhất của IdP hoặc SP trong phạm vi triển khai SAML. Entity ID thường có dạng URI, nhưng không nhất thiết là URL có thể truy cập bằng trình duyệt.

Không đồng nhất Entity ID với ACS URL hoặc IdP SSO URL. Chúng có mục đích khác nhau:

- Entity ID xác định entity tham gia giao thức.
- ACS URL xác định nơi SP nhận Response.
- SSO URL xác định nơi IdP tiếp nhận AuthnRequest theo binding được khai báo.

Một cấu hình có thể dùng URL tương tự nhau, nhưng hệ thống phải kiểm tra từng trường theo vai trò giao thức của nó.

### 2.3. SAML Response và Assertion

Response là thông điệp SAML được gửi tới SP. Response có thể chứa một hoặc nhiều Assertion. Assertion mang thông tin về subject, điều kiện sử dụng và statement như authentication statement hoặc attribute statement.

SP cần xác định chính xác phần tử đã được ký và phần tử được sử dụng để tạo phiên. Không được xác minh một node rồi lấy subject hoặc attribute từ node khác chưa được bảo vệ bởi chữ ký hợp lệ.

### 2.4. NameID và Attribute

NameID xác định subject trong assertion theo format và policy đã thỏa thuận. Attribute có thể chứa email, tên hiển thị, nhóm, vai trò hoặc thông tin tổ chức.

Không mặc định email là định danh bất biến. Email có thể thay đổi, được tái sử dụng hoặc không duy nhất giữa các miền. Nên dùng subject identifier ổn định do IdP phát hành và có quy tắc account linking rõ ràng.

Chỉ yêu cầu những attribute ứng dụng thực sự cần. Attribute dư thừa làm tăng dữ liệu cá nhân được chia sẻ và có thể ảnh hưởng tới quyền nếu SP tự động ánh xạ chúng thành role.

## 3. Các endpoint SAML quan trọng

### 3.1. IdP Single Sign-On Service

IdP SSO Service nhận AuthnRequest từ SP theo binding được hỗ trợ, xác thực người dùng và tạo Response. Endpoint này cần được công bố trong metadata IdP với binding phù hợp.

Các điểm cần kiểm soát:

- Chỉ nhận request theo binding và endpoint được cấu hình.
- Xác minh chữ ký AuthnRequest nếu chính sách yêu cầu hoặc metadata khai báo.
- Kiểm tra SP entity ID và request hợp lệ.
- Không cho phép tham số redirect hoặc RelayState tùy ý quyết định đích chuyển hướng.
- Áp dụng chính sách đăng nhập, MFA và AuthnContext phù hợp.
- Ghi log sự kiện mà không lưu thông tin xác thực hoặc assertion nhạy cảm không cần thiết.

### 3.2. Assertion Consumer Service (ACS)

ACS là endpoint của SP nhận SAML Response từ IdP, thường qua HTTP-POST binding trong browser SSO.

ACS là một ranh giới bảo mật trọng yếu. Nó cần:

- Chỉ chấp nhận Response từ IdP được cấu hình tin cậy.
- Xác minh chữ ký và thuật toán theo policy.
- Kiểm tra Destination, Recipient và AudienceRestriction.
- Kiểm tra thời gian hiệu lực, InResponseTo và trạng thái replay.
- Xác minh subject confirmation và điều kiện của assertion.
- Ánh xạ subject và attribute theo policy đã duyệt.
- Chỉ tạo session sau khi toàn bộ kiểm tra bắt buộc thành công.

Không tạo session chỉ vì request tới ACS có chứa XML hợp lệ hoặc có trường email. Assertion phải được xác minh theo đúng issuer, chữ ký, audience, recipient, thời gian và request context.

### 3.3. Single Logout Service (SLO)

SLO hỗ trợ trao đổi thông điệp đăng xuất giữa IdP và SP. Một bên có thể gửi LogoutRequest để yêu cầu bên kia kết thúc phiên tương ứng; bên nhận trả LogoutResponse theo giao thức.

SLO phức tạp hơn đăng nhập vì người dùng có thể có nhiều session, nhiều SP và nhiều browser. Một ứng dụng không nên giả định việc gửi một LogoutRequest đảm bảo mọi phiên ở mọi hệ thống đã bị kết thúc.

Cần xác định:

- Session hoặc NameID nào được đăng xuất.
- LogoutRequest có chữ ký và issuer hợp lệ không.
- Request có được liên kết với session đang tồn tại không.
- LogoutResponse có đúng InResponseTo và trạng thái không.
- Session cục bộ được vô hiệu hóa ở thời điểm nào.
- Hành vi khi IdP hoặc một SP khác không phản hồi.
- Có thông báo rõ cho người dùng khi đăng xuất liên kết chỉ hoàn tất một phần không.

### 3.4. Metadata endpoint

Metadata XML mô tả entity ID, role, endpoint, binding, chứng thư ký và một số khả năng giao thức. SP và IdP sử dụng metadata để thiết lập hoặc cập nhật trust.

Metadata thường chứa địa chỉ endpoint và chứng thư công khai. Metadata không chứa private key và không nên chứa secret. Tuy nhiên, thay đổi metadata có thể làm thay đổi nơi gửi thông điệp hoặc khóa được tin cậy, nên cần xác minh nguồn và tính toàn vẹn.

### 3.5. Artifact Resolution Service

Trong Artifact Binding, browser chuyển một artifact tham chiếu thay vì mang toàn bộ Response. SP hoặc IdP sử dụng back-channel SOAP để yêu cầu entity bên kia giải quyết artifact thành thông điệp SAML.

Nếu dùng artifact, cần xác thực peer, bảo vệ TLS, xác minh quyền giải quyết artifact, giới hạn thời hạn và chống sử dụng lặp. Không bật endpoint artifact nếu kiến trúc không cần.

## 4. Luồng SP-initiated và IdP-initiated

### 4.1. SP-initiated SSO

Trong SP-initiated SSO, người dùng bắt đầu tại ứng dụng SP. SP tạo AuthnRequest và chuyển trình duyệt tới IdP. Sau khi xác thực, IdP gửi Response về ACS của SP.

~~~text
User / Browser
     |
     | 1. Open protected resource
     v
Service Provider (SP)
     |
     | 2. Create AuthnRequest + request ID
     | 3. Redirect / POST to IdP SSO
     v
Identity Provider (IdP)
     |
     | 4. Authenticate user
     | 5. Create signed SAML Response
     v
Browser
     |
     | 6. POST Response to SP ACS
     v
Service Provider (SP)
     |
     | 7. Validate Response / Assertion
     | 8. Create local session
     v
Protected resource
~~~

SP-initiated flow cho phép SP liên kết Response với AuthnRequest đã gửi. SP lưu request ID, thời hạn và thông tin giao dịch; khi nhận Response, kiểm tra InResponseTo khớp với request đang chờ.

Nếu không có correlation, một Response cũ hoặc Response được tạo cho request khác có thể bị sử dụng sai ngữ cảnh.

### 4.2. IdP-initiated SSO

Trong IdP-initiated SSO, người dùng bắt đầu từ portal của IdP. IdP gửi Response tới ACS của SP mà không có AuthnRequest tương ứng do SP khởi tạo.

Vì không có request ID từ SP, một số kiểm tra correlation như InResponseTo không thể áp dụng theo cách của SP-initiated flow. Điều này làm tăng yêu cầu bảo vệ khỏi unsolicited response và login CSRF.

Nếu không cần IdP-initiated SSO, cân nhắc tắt. Nếu cần hỗ trợ:

- Chỉ chấp nhận IdP đã được cấu hình và tin cậy.
- Xác minh đầy đủ chữ ký, issuer, audience, recipient, destination và thời gian.
- Kiểm tra replay bằng ID của Response và Assertion.
- Ràng buộc account linking với tenant và quy tắc đã được phê duyệt.
- Không tự động đăng nhập vào account chỉ dựa trên email chưa xác minh.
- Kiểm tra RelayState hoặc đích đến theo allowlist.
- Đánh giá rủi ro login CSRF và có biện pháp phù hợp cho luồng sản phẩm.

### 4.3. So sánh hai luồng

| Khía cạnh | SP-initiated | IdP-initiated |
|---|---|---|
| Điểm bắt đầu | Ứng dụng SP | Portal hoặc IdP |
| AuthnRequest | Có | Không có request tương ứng từ SP |
| InResponseTo | Có thể kiểm tra với request ID đã lưu | Thường không có giá trị để đối chiếu |
| Correlation | SP quản lý request ID và thời hạn | Phụ thuộc các kiểm tra khác |
| Rủi ro đáng chú ý | Request/Response mismatch, replay, RelayState | Unsolicited response, login CSRF, account linking |
| Kiểm soát | Correlation chặt, xác minh Response và Assertion | Trust chặt, replay protection, account binding và policy rõ |

## 5. SAML bindings và cách truyền thông điệp

Binding quy định cách SAML protocol message được chuyển qua giao thức nền.

| Binding | Cách hoạt động khái quát | Điểm cần lưu ý |
|---|---|---|
| HTTP-Redirect | Thông điệp thường được DEFLATE, Base64 và đưa vào query parameter | URL có giới hạn độ dài; dữ liệu có thể xuất hiện trong log nếu cấu hình không cẩn thận |
| HTTP-POST | Thông điệp Base64 được gửi trong form POST của browser | Phù hợp với Response lớn; cần bảo vệ ACS và xử lý XML an toàn |
| HTTP-Artifact | Browser mang artifact tham chiếu; nội dung được giải quyết qua back-channel | Cần xác thực peer và chống replay ở artifact resolution |
| SOAP | Thông điệp trao đổi qua SOAP/back-channel | Cần bảo vệ endpoint, TLS và xác thực phía gọi |

Binding không thay thế chữ ký SAML hoặc TLS. TLS bảo vệ kênh truyền; chữ ký SAML bảo vệ tính toàn vẹn và nguồn gốc thông điệp theo trust đã cấu hình.

Không nên đưa assertion hoặc dữ liệu nhạy cảm vào URL. Với Redirect binding, cần tuân thủ cách ký và canonicalization của binding; không áp dụng tùy tiện quy tắc chữ ký XML của POST binding cho chuỗi query.

## 6. Metadata và thiết lập trust

### 6.1. Thông tin quan trọng trong metadata

Metadata có thể chứa:

- Entity ID.
- Role descriptor cho IdP hoặc SP.
- SingleSignOnService, AssertionConsumerService và SingleLogoutService.
- Binding được hỗ trợ.
- KeyDescriptor và chứng thư công khai dùng cho signing hoặc encryption.
- NameIDFormat.
- AttributeConsumingService và thông tin attribute được yêu cầu.
- Organization và ContactPerson.

SP cần công bố ACS và SLO chính xác. IdP cần công bố SSO và SLO endpoint cùng chứng thư ký phù hợp. Mỗi môi trường dev, staging và production nên có entity ID, endpoint và trust riêng khi cần tách biệt.

### 6.2. Xác minh nguồn metadata

Không tự động tin metadata chỉ vì tải được qua HTTPS hoặc URL có tên miền quen thuộc. HTTPS bảo vệ kênh tới máy chủ hiện tại, nhưng quy trình vẫn cần xác định nguồn được phép và kiểm soát thay đổi.

Có thể dùng:

- Metadata ký số và xác minh chữ ký bằng trust anchor đã cấu hình.
- Kênh phân phối được xác thực và phê duyệt.
- Hash hoặc fingerprint được trao đổi qua kênh quản trị độc lập.
- Quy trình review thay đổi endpoint, entity ID và certificate.
- Lưu phiên bản metadata và audit trail.

Không cập nhật trust tự động từ nguồn không được xác minh. Một metadata bị thay có thể chuyển ACS, SSO URL hoặc signing certificate sang giá trị do kẻ khác kiểm soát.

### 6.3. Entity ID và endpoint matching

So sánh Entity ID chính xác theo metadata đã duyệt. Không tự chuẩn hóa hoặc biến đổi URI theo cách làm hai entity khác nhau bị coi là một.

Endpoint phải được kiểm tra theo binding, location và index/role phù hợp. Không nhận Response từ một ACS bất kỳ chỉ vì URL có cùng domain. Nếu hỗ trợ nhiều ACS, xác định rõ ACS nào được phép cho từng môi trường và loại giao dịch.

### 6.4. Metadata refresh

Metadata có thể thay đổi khi endpoint hoặc chứng thư được rotation. Thiết lập lịch refresh và quy trình phê duyệt; theo dõi:

- Entity ID thay đổi.
- Endpoint hoặc binding mới.
- Certificate mới, hết hạn hoặc bị loại bỏ.
- Thêm hoặc xóa role descriptor.
- Attribute hoặc NameID format thay đổi.

Cần có giai đoạn chuyển tiếp hợp lý khi rotation certificate để tránh gián đoạn nhưng không duy trì khóa cũ vô thời hạn. Nếu metadata refresh thất bại, hành vi cần được định nghĩa rõ và không tự chuyển sang trust nguồn khác.

## 7. Chữ ký, mã hóa và xác minh XML

### 7.1. Chữ ký Response và Assertion

SAML có thể ký Response, Assertion hoặc cả hai tùy profile và chính sách triển khai. SP cần quy định rõ chữ ký nào là bắt buộc và xác minh đúng phần tử được sử dụng.

Nếu policy yêu cầu Assertion phải được ký, không chấp nhận Response có chữ ký hợp lệ nhưng Assertion được sử dụng lại không nằm trong phạm vi bảo vệ đó. Nếu chấp nhận chữ ký ở Response, phải bảo đảm toàn bộ Assertion được tiêu thụ nằm bên trong Response đã ký và cấu trúc được kiểm tra chặt chẽ.

### 7.2. XML Signature Wrapping

XML Signature Wrapping (XSW) là nhóm lỗi xảy ra khi ứng dụng xác minh một phần tử XML đã ký nhưng sau đó sử dụng một phần tử khác do parser hoặc logic chọn node không chính xác. Kẻ tấn công có thể lợi dụng cấu trúc XML lồng nhau, ID trùng hoặc vị trí node bất thường để làm ứng dụng đọc Assertion không được ký.

Biện pháp phòng vệ:

- Dùng thư viện SAML/XML đã được duy trì và có cấu hình an toàn.
- Từ chối XML có cấu trúc bất thường, ID trùng hoặc nhiều Assertion ngoài policy.
- Tắt external entity và truy cập tài nguyên ngoài không cần thiết trong XML parser.
- Chỉ cho phép thuật toán chữ ký và canonicalization đã được phê duyệt.
- Xác minh chữ ký trên đúng node và dùng chính node đã xác minh để lấy subject/attribute.
- Không tự viết logic XML signature hoặc tự chọn node bằng XPath lỏng lẻo.
- Cập nhật thư viện khi có advisory bảo mật.

### 7.3. Xác minh chứng thư ký

Chữ ký SAML cần được xác minh bằng certificate/public key gắn với IdP đã tin cậy. Không tin certificate được nhúng trong chính thông điệp Response như một trust anchor độc lập.

Kiểm tra:

- Certificate thuộc metadata hoặc trust store đã được xác minh.
- Key usage và thuật toán phù hợp policy.
- Certificate còn hiệu lực theo quy định triển khai.
- Key rollover có giai đoạn chuyển tiếp được kiểm soát.
- Certificate bị thu hồi hoặc nghi ngờ lộ được xử lý theo quy trình.
- Không chấp nhận thuật toán yếu hoặc cấu hình signature downgrade.

### 7.4. Encryption

SAML Assertion có thể được mã hóa cho SP để bảo vệ nội dung khi đi qua browser hoặc hệ thống trung gian. Mã hóa giúp bảo mật nội dung, nhưng không thay thế chữ ký và xác minh nguồn gốc.

Private key giải mã phải được bảo vệ chặt, có rotation và phân quyền. SP cần xử lý trường hợp decrypt thất bại an toàn và không ghi assertion plaintext vào log. Nếu dữ liệu nhạy cảm không cần truyền trong assertion, giảm attribute ngay từ IdP.

### 7.5. TLS

Dùng HTTPS cho endpoint SAML và bảo vệ TLS certificate theo quy trình của tổ chức. TLS không thay thế chữ ký SAML: Response có thể đi qua browser hoặc nhiều thành phần trung gian, nên SP vẫn cần xác minh chữ ký và điều kiện giao thức.

## 8. Kiểm tra các điều kiện của Assertion

Một Response có chữ ký hợp lệ vẫn có thể không dành cho SP, không dành cho request hiện tại hoặc đã hết hạn. SP cần kiểm tra đầy đủ các điều kiện.

| Trường / điều kiện | Ý nghĩa | Kiểm tra tại SP |
|---|---|---|
| Issuer | Entity phát hành | Khớp IdP đã được cấu hình tin cậy |
| Destination | Nơi Response được gửi tới | Khớp endpoint mong đợi theo giao dịch |
| AudienceRestriction | Entity được phép sử dụng Assertion | Chứa đúng SP Entity ID |
| Recipient | Nơi subject confirmation được gửi tới | Khớp ACS được chọn |
| InResponseTo | Request ID mà Response trả lời | Khớp AuthnRequest đang chờ nếu SP-initiated |
| NotBefore | Thời điểm Assertion bắt đầu có hiệu lực | Không được sử dụng trước thời điểm này, có clock skew giới hạn |
| NotOnOrAfter | Thời điểm hết hiệu lực | Từ chối khi đã hết hạn |
| SubjectConfirmationData | Điều kiện xác nhận subject | Kiểm tra method, recipient, thời gian và request correlation |
| Response ID / Assertion ID | Định danh thông điệp | Dùng để phát hiện replay trong thời gian liên quan |
| Status | Kết quả xử lý tại IdP | Chỉ chấp nhận trạng thái thành công theo policy |

### 8.1. Audience và recipient

Audience xác định SP hoặc entity được phép sử dụng Assertion. Recipient xác định endpoint nhận subject confirmation. Hai trường này không thay thế nhau.

SP cần so sánh với giá trị đã cấu hình, không dựa vào domain gần giống hoặc chuỗi con. Assertion dành cho một SP không được dùng để tạo phiên tại SP khác.

### 8.2. Destination

Destination của Response cần khớp endpoint nhận dự kiến. Cần xác định URL canonical mà SP công bố và cách xử lý khi có reverse proxy hoặc load balancer. Không tạo giá trị so sánh từ Host header không tin cậy.

### 8.3. InResponseTo và correlation

Trong SP-initiated flow, lưu request ID đã gửi cùng thời hạn và trạng thái sử dụng. Khi nhận Response, kiểm tra InResponseTo khớp request đang chờ và request chưa được sử dụng trước đó.

Không chỉ kiểm tra request ID có tồn tại; cần ràng buộc với session hoặc browser transaction đã bắt đầu flow. Xóa hoặc đánh dấu request đã tiêu thụ sau khi hoàn tất để tránh xử lý lặp.

### 8.4. Thời gian và clock skew

NotBefore và NotOnOrAfter cần được kiểm tra với đồng hồ hệ thống đã đồng bộ. Clock skew có thể được chấp nhận trong giới hạn nhỏ, có cấu hình và theo dõi. Không nới rộng cửa sổ thời gian tùy tiện để khắc phục lỗi đồng hồ.

### 8.5. Replay protection

Duy trì cache hoặc kho trạng thái có thời hạn cho Response ID và Assertion ID đã xử lý. Một thông điệp đã được sử dụng không được chấp nhận lại trong cùng phạm vi hiệu lực.

Replay protection cần hoạt động xuyên nhiều instance SP. Nếu mỗi node chỉ có cache cục bộ, cùng một Response có thể được gửi tới node khác và được chấp nhận lần nữa. Dùng cơ chế chia sẻ trạng thái hoặc thiết kế bảo đảm chống replay ở cấp hệ thống.

## 9. RelayState và điều hướng sau đăng nhập

RelayState thường được dùng để giữ trạng thái hoặc thông tin điều hướng qua luồng SAML. Nó có thể là giá trị opaque do SP tạo, hoặc dữ liệu theo quy ước của tích hợp.

Nếu SP đưa URL tùy ý vào RelayState rồi redirect người dùng tới đó sau đăng nhập, có thể tạo open redirect hoặc phishing. Không dùng RelayState như một URL đáng tin chỉ vì nó quay lại từ IdP.

Khuyến nghị:

- Dùng giá trị ngẫu nhiên hoặc tham chiếu server-side gắn với transaction.
- Ràng buộc RelayState với session hoặc AuthnRequest.
- Nếu cần đích redirect, chỉ cho phép route nội bộ hoặc allowlist chính xác.
- Không chứa token, session secret hoặc dữ liệu cá nhân nhạy cảm.
- Kiểm tra kích thước và định dạng theo binding.
- Không tin giá trị RelayState do client tự sửa.

Với SP-initiated flow, RelayState nên được liên kết với request đang chờ. Với IdP-initiated flow, cần chính sách riêng để tránh biến RelayState thành cơ chế redirect tùy ý.

## 10. NameID, attribute mapping và account linking

### 10.1. Chọn subject ổn định

SP cần xác định cách ánh xạ NameID sang account nội bộ. Ưu tiên định danh ổn định theo thỏa thuận với IdP. Email có thể thay đổi, trùng hoặc được tái sử dụng; không nên tự động coi email là khóa chính của danh tính.

Ghi rõ NameID format và semantics: persistent, transient, email hoặc format khác. Không giả định IdP luôn phát hành cùng một format nếu metadata hoặc hợp đồng không bảo đảm.

### 10.2. Attribute minimization

Chỉ yêu cầu attribute cần thiết. Nếu ứng dụng chỉ cần subject ID và nhóm quyền, không nên nhận thêm thông tin cá nhân không liên quan.

Attribute cần được xác thực về nguồn, kiểu, số lượng và cách diễn giải. Không biến giá trị tùy ý như `isAdmin=true` thành quyền đặc biệt nếu chưa có hợp đồng và policy tin cậy.

### 10.3. Account linking

Khi người dùng SAML đăng nhập lần đầu, SP có thể tạo account hoặc liên kết với account hiện có. Quy trình cần xác định:

- IdP nào được phép tạo account.
- Entity ID và subject nào tạo thành định danh duy nhất.
- Có yêu cầu xác minh bổ sung khi liên kết account đã tồn tại không.
- Cách xử lý email trùng hoặc email thay đổi.
- Cách tách account khi người dùng rời tổ chức.
- Cách thu hồi quyền và session khi IdP disable user.

Không tự động liên kết tài khoản chỉ vì email trong assertion trùng với email của account nội bộ, trừ khi có quy trình xác minh và policy rõ ràng.

### 10.4. Role và group mapping

Ánh xạ group hoặc role từ IdP sang quyền ứng dụng cần allowlist và owner. Tránh nhận mọi group rồi tự động cấp quyền. Khi group bị xóa hoặc không còn xuất hiện trong assertion, SP cần có quy tắc cập nhật quyền rõ ràng thay vì giữ role cũ vô thời hạn.

## 11. Provisioning và vòng đời danh tính

SAML SSO chủ yếu truyền thông tin xác thực và attribute tại thời điểm đăng nhập. Nó không tự giải quyết đầy đủ vòng đời tạo, cập nhật và xóa account.

Có thể kết hợp với provisioning theo chuẩn hoặc quy trình riêng:

- Just-in-Time (JIT) provisioning tạo account khi người dùng đăng nhập lần đầu.
- SCIM hoặc cơ chế provisioning khác đồng bộ user/group.
- Quy trình quản trị thủ công cho ứng dụng có quyền nhạy cảm.

Khi kết hợp SAML với provisioning:

- Xác định nguồn dữ liệu chính thức cho account và group.
- Chỉ cấp quyền theo attribute/group đã được phê duyệt.
- Xử lý disable, suspend và terminate theo thời hạn rõ.
- Thu hồi session hoặc refresh credential khi danh tính bị vô hiệu hóa.
- Theo dõi lỗi đồng bộ và tài khoản mồ côi.
- Không để JIT tự cấp quyền quản trị chỉ vì attribute không được xác minh.

Nếu IdP ngừng phát hành assertion cho một người dùng, điều đó không tự động đóng các session SP đã tồn tại. SP cần session lifetime, SLO hoặc provisioning event để xử lý vòng đời.

## 12. Single Logout và quản lý phiên

SLO có thể giúp phối hợp đăng xuất giữa IdP và SP, nhưng độ tin cậy phụ thuộc vào việc các bên hỗ trợ và thực thi đúng giao thức.

Một SP nên:

- Liên kết SAML session với NameID, SessionIndex và IdP tương ứng khi có.
- Xác minh LogoutRequest và LogoutResponse theo chữ ký, issuer, destination và correlation.
- Vô hiệu hóa session cục bộ theo policy.
- Chống replay logout message.
- Ghi nhận kết quả thành công, thất bại hoặc không đầy đủ.
- Không coi browser đã đóng tab là bằng chứng session đã bị thu hồi.

Nếu SLO thất bại, cần có thời hạn session và cơ chế thu hồi cục bộ phù hợp. Người dùng và bộ phận hỗ trợ cần hiểu rằng logout tại một SP có thể không kết thúc mọi phiên ở các ứng dụng khác.

## 13. Vòng đời chứng thư và khóa

SAML dùng certificate/public key để xác minh chữ ký và có thể dùng public key của SP để mã hóa Assertion. Private key phải được bảo vệ như credential đặc quyền.

### 13.1. Certificate rollover

Một quy trình rollover an toàn thường gồm:

1. Tạo cặp khóa mới trong môi trường được kiểm soát.
2. Công bố certificate mới trong metadata theo quy trình được hai bên hỗ trợ.
3. Cập nhật trust ở peer và xác minh metadata.
4. Có giai đoạn chuyển tiếp khi cả khóa cũ và mới được chấp nhận nếu cần.
5. Chuyển sang ký hoặc mã hóa bằng khóa mới.
6. Xác minh hoạt động với certificate mới.
7. Loại bỏ certificate cũ sau khi hết nhu cầu và thời hạn chuyển tiếp.

Không thay certificate ở một bên mà không phối hợp bên còn lại. Tránh duy trì nhiều certificate cũ không rõ mục đích.

### 13.2. Bảo vệ private key

- Lưu private key trong secret manager, HSM hoặc cơ chế bảo vệ phù hợp.
- Giới hạn người và workload có thể sử dụng khóa.
- Ghi log thao tác truy cập và rotation.
- Không đưa private key vào repository, image hoặc ticket.
- Có quy trình khẩn cấp khi khóa bị lộ.
- Tách khóa ký và khóa giải mã khi kiến trúc yêu cầu.

### 13.3. Theo dõi thời hạn

Monitor certificate expiry và metadata freshness. Cảnh báo trước thời hạn đủ để phối hợp IdP/SP. Nếu certificate hết hạn hoặc bị nghi ngờ lộ, cần biết endpoint nào chịu ảnh hưởng và cách chuyển trust an toàn.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần ghi nhận

- Entity ID của IdP và SP.
- Endpoint và binding được sử dụng.
- Thời điểm nhận AuthnRequest, Response, LogoutRequest và LogoutResponse.
- Request ID, Response ID và Assertion ID ở dạng có thể truy vết.
- Kết quả xác minh chữ ký, issuer, audience, recipient, destination và thời gian.
- Kết quả account mapping và provisioning.
- Certificate fingerprint hoặc key ID theo policy.
- Kết quả đăng nhập, logout, từ chối và lỗi parser.
- Correlation ID và phiên ứng dụng liên quan.

Không ghi raw SAML Response, Assertion plaintext, private key, session cookie hoặc dữ liệu cá nhân không cần thiết vào log. Nếu cần giữ bằng chứng XML cho điều tra, dùng kho lưu trữ được kiểm soát truy cập, mã hóa và retention rõ ràng.

### 14.2. Dấu hiệu cần cảnh báo

- Assertion từ issuer không được tin cậy.
- Audience, Recipient hoặc Destination không khớp.
- InResponseTo không tồn tại hoặc đã được sử dụng.
- Response ID hoặc Assertion ID bị replay.
- Chữ ký sai, thuật toán không được phép hoặc certificate không nằm trong trust.
- Thay đổi metadata, endpoint hoặc certificate không có phê duyệt.
- Số lượng đăng nhập thất bại hoặc XML parse error tăng đột biến.
- Attribute hoặc group mới làm thay đổi quyền đặc biệt.
- Logout thất bại hoặc session còn tồn tại ngoài dự kiến.
- Assertion chứa attribute vượt quá hợp đồng dữ liệu.

### 14.3. Ứng phó sự cố SAML

1. Xác định IdP, SP, entity ID, endpoint và môi trường bị ảnh hưởng.
2. Giữ log, metadata version, certificate fingerprint, request/response ID và thời điểm.
3. Xác định loại lỗi: trust, signature, assertion condition, replay, account mapping hay session.
4. Nếu nghi ngờ khóa ký bị lộ, phối hợp IdP/SP thay certificate và cập nhật trust qua kênh đã xác minh.
5. Thu hồi hoặc kết thúc session bị ảnh hưởng theo khả năng hệ thống.
6. Rà soát account, group, role và dữ liệu đã truy cập.
7. Sửa metadata, parser, validation hoặc policy; kiểm tra lại bằng giao dịch thử nghiệm.
8. Xác minh assertion cũ, endpoint cũ và certificate cũ không còn được chấp nhận theo kế hoạch.

Không chia sẻ assertion hoặc metadata chứa thông tin nhạy cảm trong kênh hỗ trợ không được bảo vệ.

## 15. Kiểm thử SAML endpoint có phạm vi

Kiểm thử cần xác định rõ IdP, SP, entity ID, endpoint, môi trường, account thử nghiệm và loại thông điệp được phép. Chỉ dùng assertion và credential thử nghiệm. Không gửi thông điệp giả tới IdP/SP của bên thứ ba ngoài phạm vi phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Metadata trust | Metadata không được xác minh hoặc thay đổi endpoint/certificate | Không tự động được tin |
| Issuer | Assertion từ IdP khác | Bị từ chối |
| Signature | Chữ ký thiếu, sai hoặc dùng thuật toán không được phép | Bị từ chối |
| Signature coverage | Assertion được dùng không nằm trong phần tử đã xác minh | Bị từ chối |
| Audience | Assertion dành cho SP khác | Bị từ chối |
| Recipient / Destination | URL không khớp ACS hoặc endpoint mong đợi | Bị từ chối |
| InResponseTo | Request ID sai, không tồn tại hoặc đã hết hạn | Bị từ chối trong SP-initiated flow |
| Time conditions | NotBefore ở tương lai hoặc NotOnOrAfter đã qua | Bị từ chối theo clock skew policy |
| Replay | Response hoặc Assertion ID đã được sử dụng | Bị từ chối |
| XML parser | XML có cấu trúc bất thường, ID trùng hoặc external entity | Bị từ chối an toàn |
| RelayState | Giá trị điều hướng ngoài allowlist hoặc không gắn với transaction | Không redirect tới đích ngoài ý muốn |
| Account mapping | Email trùng nhưng subject/IdP khác | Không tự động liên kết trái policy |
| Attribute mapping | Group hoặc role không được phép | Không cấp quyền ngoài allowlist |
| SLO | LogoutRequest sai chữ ký hoặc correlation | Bị từ chối; session xử lý theo policy |
| Certificate rollover | Khóa mới/cũ trong giai đoạn chuyển tiếp | Chấp nhận đúng trust window |
| Logging | Thành công, thất bại, replay và metadata change | Có audit mà không lưu assertion/secret thô |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm IdP hoặc SP mới.
- Thay Entity ID, ACS, SSO hoặc SLO endpoint.
- Thay binding hoặc bật IdP-initiated SSO.
- Thay metadata, certificate hoặc signing algorithm.
- Thay NameID format, attribute hoặc group mapping.
- Bật JIT provisioning hoặc thay SCIM integration.
- Thay parser, thư viện SAML hoặc XML security configuration.
- Thay reverse proxy, load balancer hoặc canonical URL.
- Thay chính sách session, replay cache hoặc SLO.

Mỗi phát hiện cần liên kết endpoint, entity, certificate, request/response ID, cấu hình, owner và kết quả xác minh lại.

## 16. Ví dụ: tích hợp SAML SSO cho ứng dụng nhân sự

Giả sử một công ty dùng IdP trung tâm để cho nhân viên truy cập ứng dụng nhân sự đóng vai trò SP.

### 16.1. Cấu hình trust

- IdP có Entity ID và SSO endpoint riêng cho môi trường production.
- SP có Entity ID riêng và công bố ACS qua HTTPS.
- Hai bên trao đổi metadata qua kênh được xác thực và phê duyệt.
- SP tin certificate ký của IdP theo metadata đã xác minh.
- Attribute release chỉ gồm subject ổn định, email công việc và nhóm cần cho ứng dụng.

### 16.2. Luồng đăng nhập

1. Nhân viên mở ứng dụng nhân sự.
2. SP tạo AuthnRequest, lưu request ID và chuyển browser tới IdP.
3. IdP xác thực nhân viên theo policy, có MFA khi cần.
4. IdP gửi Response tới ACS.
5. ACS xác minh chữ ký, issuer, destination, audience, recipient, InResponseTo, thời gian và replay.
6. SP ánh xạ NameID tới account nội bộ và kiểm tra group theo allowlist.
7. SP tạo session ứng dụng và ghi audit event.

### 16.3. Khi nhân viên rời công ty

IdP disable account và ngừng cấp assertion mới. Provisioning integration gửi sự kiện disable tới ứng dụng; SP thu hồi session và quyền theo policy. Nếu SLO được hỗ trợ, nó bổ sung cho quy trình này. Ứng dụng không chỉ dựa vào lần đăng nhập tiếp theo để nhận ra tài khoản đã bị vô hiệu hóa.

### 16.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Entity trust | Entity ID và metadata được xác minh |
| Endpoint | ACS/SSO/SLO HTTPS, binding và location rõ |
| Message | Signature, issuer, audience, recipient, destination |
| Transaction | InResponseTo, RelayState và replay cache |
| Identity | NameID ổn định, attribute minimization, group allowlist |
| Session | Local session expiry, revoke và SLO |
| Key | Certificate rollover, private key protection |
| Operations | Audit, alert, incident response và scoped testing |

## 17. Sai lầm thường gặp

- **Chỉ kiểm tra XML parse thành công:** XML hợp lệ về cú pháp không có nghĩa thông điệp đáng tin.
- **Tin certificate nhúng trong Response:** trust anchor phải đến từ metadata hoặc cấu hình đã xác minh.
- **Xác minh một node nhưng dùng node khác:** tạo điều kiện cho XML Signature Wrapping.
- **Không kiểm tra Audience:** Assertion dành cho SP khác được chấp nhận.
- **Bỏ qua Recipient hoặc Destination:** Response có thể bị gửi tới endpoint không đúng.
- **Không kiểm tra InResponseTo:** Response không liên quan tới request hiện tại được sử dụng.
- **Không chống replay:** cùng Response hoặc Assertion có thể tạo nhiều phiên.
- **Chấp nhận RelayState tùy ý:** tạo open redirect hoặc login CSRF.
- **Dùng email làm khóa danh tính bất biến:** account có thể bị liên kết sai khi email thay đổi hoặc được tái sử dụng.
- **Coi SLO bảo đảm đăng xuất toàn hệ thống:** một SP có thể không phản hồi hoặc giữ session cục bộ.
- **Cập nhật metadata tự động từ nguồn không xác minh:** endpoint hoặc certificate tin cậy có thể bị thay đổi.
- **Không có quy trình rollover:** certificate hết hạn gây gián đoạn hoặc khóa cũ tiếp tục được tin.
- **Ghi raw assertion vào log:** làm lộ PII, subject và dữ liệu xác thực.
- **Không kiểm tra quyền từ attribute/group:** dữ liệu từ IdP có thể cấp quyền vượt nhu cầu.

## 18. Checklist rà soát SAML endpoint

- [ ] Mỗi IdP/SP có owner, Entity ID, môi trường và phạm vi tích hợp rõ.
- [ ] Metadata được lấy từ nguồn xác thực và có quy trình review thay đổi.
- [ ] ACS, SSO, SLO và Artifact endpoint khớp metadata và binding được hỗ trợ.
- [ ] Chỉ IdP được cấu hình mới được tin cậy.
- [ ] Response/Assertion được xác minh chữ ký bằng certificate thuộc trust đã duyệt.
- [ ] XML parser tắt external entity và xử lý an toàn cấu trúc XML.
- [ ] Node được xác minh chính là node được dùng để lấy subject và attribute.
- [ ] Issuer, AudienceRestriction, Recipient và Destination được kiểm tra chính xác.
- [ ] InResponseTo được kiểm tra trong SP-initiated flow.
- [ ] NotBefore, NotOnOrAfter và clock skew có policy rõ.
- [ ] Response ID và Assertion ID có replay protection dùng chung giữa các instance.
- [ ] RelayState được ràng buộc với transaction và không tạo open redirect.
- [ ] IdP-initiated SSO được tắt hoặc có biện pháp bảo vệ riêng.
- [ ] NameID ổn định; email không tự động được coi là định danh bất biến.
- [ ] Attribute và group được giới hạn, kiểm tra và ánh xạ theo allowlist.
- [ ] JIT/SCIM provisioning và quy trình disable account được xác định.
- [ ] SLO và local session revocation có hành vi rõ khi một bên không phản hồi.
- [ ] Certificate và private key có owner, bảo vệ, rotation và quy trình thu hồi.
- [ ] Log có thể truy vết nhưng không chứa assertion plaintext hoặc secret không cần thiết.
- [ ] Có cảnh báo cho signature failure, replay, metadata drift và certificate expiry.
- [ ] Kiểm thử SAML được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

SAML endpoint là ranh giới trao đổi danh tính giữa IdP và SP. Bảo vệ nó đòi hỏi quản lý trust và metadata chính xác, xác minh chữ ký XML trên đúng nội dung được sử dụng, kiểm tra audience/recipient/destination/thời gian/correlation, chống replay và kiểm soát RelayState. NameID, attribute, session, SLO và certificate cũng cần vòng đời rõ ràng. Khi các endpoint được kiểm kê, giám sát và kiểm thử trong phạm vi được phê duyệt, tổ chức có thể giảm nguy cơ mạo danh, account linking sai và truy cập trái phép qua hệ thống SSO.

