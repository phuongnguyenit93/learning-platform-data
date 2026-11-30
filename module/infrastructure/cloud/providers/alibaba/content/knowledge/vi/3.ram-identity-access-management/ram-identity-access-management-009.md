# Đăng nhập liên kết và tích hợp nhà cung cấp danh tính trên Alibaba Cloud

Trong doanh nghiệp, kỹ sư có thể đã đăng nhập vào hệ thống danh tính chung, nhưng vẫn cần truy cập Alibaba Cloud để quản trị VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ tích hợp sự kiện. Nếu mỗi người phải tự quản lý thêm một mật khẩu hoặc AccessKey riêng trên đám mây, việc cấp quyền, thu hồi khi nghỉ việc và kiểm toán hoạt động sẽ trở nên khó khăn.

**Đăng nhập liên kết** (*identity federation*) cho phép Alibaba Cloud **tin cậy kết quả xác thực** từ một nhà cung cấp danh tính bên ngoài (*Identity Provider — IdP*), sau đó cấp phiên truy cập với quyền do Alibaba Cloud kiểm soát. Khi triển khai đúng, tổ chức có thể quản lý nhân sự tập trung, áp dụng MFA/conditional access tại IdP và sử dụng **quyền tạm thời** thay vì phát AccessKey dài hạn.

Bài thuộc chương **Danh tính và phân quyền RAM**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung tập trung vào tích hợp RAM với IdP doanh nghiệp bằng **SAML 2.0** và **OpenID Connect (OIDC)**, cách lựa chọn mô hình đăng nhập, cấu hình quan hệ tin cậy và xử lý sự cố. Đây là năng lực nền tảng để vận hành hệ thống Alibaba Cloud an toàn, có khả năng mở rộng và kiểm soát hoạt động, chi phí theo tài khoản/dự án.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **IdP**, **Service Provider (SP)**, **RAM user**, **RAM role** và **Security Token Service (STS)** trong đăng nhập liên kết.
2. So sánh **SAML user-based SSO**, **SAML role-based SSO** và **OIDC role-based federation**.
3. Mô tả và thiết lập các bước tích hợp một IdP doanh nghiệp như Microsoft Entra ID, Okta hoặc IdP tương thích SAML vào RAM.
4. Đọc và đối chiếu SAML role claims, SAML metadata, ARN, trust policy và permission policy.
5. Nhận biết khi nào sử dụng **CloudSSO** để quản trị tập trung nhiều tài khoản trong Resource Directory.
6. Kiểm thử truy cập thực tế, đặt giới hạn quyền và chẩn đoán lỗi xác thực mà không để lộ assertion/token.

## 2. Những thành phần tham gia

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Người dùng hoặc workload** | Đối tượng cần truy cập tài nguyên Alibaba Cloud | Kỹ sư vận hành, pipeline CI/CD, dịch vụ nội bộ |
| **IdP (Identity Provider)** | Xác thực danh tính; cấp SAML assertion hoặc OIDC token | Microsoft Entra ID, Okta, Shibboleth, IdP doanh nghiệp |
| **SP / Relying Party** | Dịch vụ tin cậy assertion hoặc token của IdP | Alibaba Cloud là SP trong luồng SAML SSO |
| **Alibaba Cloud RAM** | Quản lý danh tính cloud, IdP được tin cậy, role và chính sách | RAM role `OrdersReadOnly` |
| **RAM role trust policy** | Quy định **ai được phép assume role** và theo điều kiện nào | Tin cậy một SAML IdP ARN, ràng buộc `saml:recipient` |
| **RAM role permission policy** | Quy định **được làm gì** sau khi assume role | Chỉ xem tài nguyên hoặc chỉ đọc object OSS |
| **STS (Security Token Service)** | Phát **temporary credentials** sau khi xác thực liên kết hợp lệ | `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, hạn dùng |
| **CloudSSO** | Quản trị danh tính và cấp quyền tập trung trên nhiều tài khoản trong Resource Directory | Kết nối IdP và quản lý truy cập tổ chức |
| **ActionTrail** | Ghi nhận hoạt động API phục vụ truy vết, kiểm toán | Tìm sự kiện theo role session và thời điểm |

**Xác thực** (*authentication*) chứng minh người hoặc ứng dụng là ai; **ủy quyền** (*authorization*) quyết định hành động nào được phép. IdP có thể xác thực thành công nhưng người dùng vẫn nhận lỗi `AccessDenied` nếu RAM role không có quyền cần thiết. Ngược lại, role có nhiều quyền cũng không thể được sử dụng nếu IdP chưa được tin cậy hoặc assertion sai.

### RAM user và RAM role trong liên kết

- **RAM user** là danh tính tồn tại trong tài khoản Alibaba Cloud; có thể có thông tin đăng nhập tùy cấu hình. Mô hình **user-based SSO** ánh xạ người dùng bên ngoài tới RAM user tương ứng.
- **RAM role** là danh tính được **assume tạm thời**. Người dùng liên kết không cần một RAM user riêng trong mô hình **role-based SSO**; họ nhận quyền của role trong thời hạn phiên.
- **Trust policy** và **permission policy** là hai cửa kiểm soát độc lập. Tin cậy IdP không tự cấp quyền trên ECS/OSS. Gắn permission policy vào role không làm một IdP bất kỳ có thể assume role.

## 3. Lựa chọn mô hình SSO phù hợp

| Mô hình | Giao thức | Danh tính đích | Luồng điển hình | Phù hợp |
| --- | --- | --- | --- | --- |
| **RAM role-based SSO (SAML)** | SAML 2.0 | RAM role | Nhân viên mở ứng dụng Alibaba Cloud từ cổng IdP rồi vào console | Người vận hành, quản trị dự án, truy cập theo vai trò |
| **RAM user-based SSO (SAML)** | SAML 2.0 | RAM user có sẵn | SAML `NameID` khớp user trong tài khoản | Hệ thống đã dùng ánh xạ RAM user, cần duy trì tương thích |
| **RAM role-based federation (OIDC)** | OpenID Connect | RAM role + STS token | Ứng dụng nhận OIDC token rồi gọi `AssumeRoleWithOIDC` | Ứng dụng/web/backend hoặc CI/CD có IdP OIDC |
| **CloudSSO** | Tích hợp IdP doanh nghiệp và tính năng quản lý người dùng | Phân quyền trên các tài khoản trong Resource Directory | Nhân viên vào cổng truy cập tập trung, được phân quyền nhiều account | Tổ chức dùng nhiều tài khoản Alibaba Cloud |

Theo tài liệu RAM, **role-based SSO là lựa chọn linh hoạt được khuyến nghị cho triển khai mới**; user-based SSO cần ánh xạ một-một IdP user với RAM user. Đừng nhầm **OIDC federation cấp STS credentials cho ứng dụng** với một nút đăng nhập OIDC trực tiếp vào Alibaba Cloud console: trong ngữ cảnh RAM, luồng console phổ biến dùng **SAML role-based SSO**.

**Quy tắc chọn nhanh:** nhân viên vào **console** qua IdP → ưu tiên **SAML + RAM role**; ứng dụng cần **gọi API** với danh tính bên ngoài → cân nhắc **OIDC + STS**; quản trị **nhiều tài khoản thuộc Resource Directory** → đánh giá **CloudSSO**. Khi chỉ có một workload ECS cần quyền OSS, có thể dùng **instance RAM role** của ECS mà không cần tích hợp IdP ngoài; lựa chọn phải theo nguồn danh tính thực tế.

## 4. Luồng SAML 2.0: nhân viên đăng nhập console bằng RAM role

SAML 2.0 trao đổi thông tin xác thực giữa **IdP** và **SP** dưới dạng **SAML assertion** được ký. Alibaba Cloud xác minh nguồn phát hành và các điều kiện của assertion, sau đó cho phép người dùng assume một RAM role mà IdP chỉ định.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Nhân viên
    participant IdP as IdP doanh nghiệp
    participant SP as Alibaba Cloud SAML SP
    participant RAM as RAM + STS
    participant Console as Alibaba Cloud Console
    User->>IdP: Truy cập cổng ứng dụng
    IdP->>User: Đăng nhập doanh nghiệp + MFA
    User->>IdP: Chọn ứng dụng Alibaba Cloud
    IdP-->>User: SAML Response đã ký (qua trình duyệt)
    User->>SP: POST SAML Response đến ACS
    SP->>SP: Kiểm chữ ký, issuer, audience, thời hạn
    SP->>RAM: Đối chiếu SAML IdP, role, trust policy
    RAM-->>SP: Phiên assume role tạm thời nếu hợp lệ
    SP-->>User: Chuyển đến console
    User->>Console: Thao tác trong giới hạn quyền RAM role
~~~

**Role-based SSO dùng luồng IdP-initiated**: người dùng bắt đầu từ cổng IdP. Với một role được ủy quyền, người dùng vào console theo quyền role; nếu assertion cho phép nhiều role, giao diện có thể cho chọn role. Đăng nhập thành công không đồng nghĩa truy cập được mọi tài nguyên.

### 4.1 Metadata, Entity ID và ACS là gì?

Hai bên trao đổi metadata để xác lập sự tin cậy:

- **IdP metadata XML:** IdP cung cấp `entityID`, SSO URL và chứng thư công khai dùng xác minh chữ ký SAML.
- **SP metadata XML:** mô tả Alibaba Cloud như một SP, gồm `entityID` và địa chỉ tiếp nhận assertion (*Assertion Consumer Service — ACS*).
- **Audience:** giới hạn assertion dành cho SP nào; không nên dùng một assertion sinh cho ứng dụng khác để đăng nhập Alibaba Cloud.
- **Recipient:** điểm nhận assertion được SP yêu cầu; trong trust policy SAML role-based tại Alibaba Cloud dùng điều kiện `saml:recipient`.

Đối với **RAM role-based SSO trên Alibaba Cloud quốc tế**, SP metadata và các giá trị quan trọng được tài liệu chính thức công bố:

| Trường | Giá trị |
| --- | --- |
| SP metadata URL | `https://signin.alibabacloud.com/saml-role/sp-metadata.xml` |
| Entity ID (audience) | `urn:alibaba:cloudcomputing:international` |
| ACS / SAML role SSO URL | `https://signin.alibabacloud.com/saml-role/sso` |

Nên **nhập SP metadata** vào cấu hình ứng dụng SAML của IdP để hệ thống tự điền các trường; nếu phải nhập tay, đối chiếu lại với metadata và tài liệu đang áp dụng. URL/Entity ID của **user-based SSO** có thể khác theo account, không sao chép trực tiếp cấu hình role-based vào user-based.

### 4.2 Các trường SAML claim bắt buộc

Đối với role-based SSO, assertion cần có hai attribute Alibaba Cloud quan trọng:

| Attribute Name | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `https://www.aliyun.com/SAML-Role/Attributes/Role` | Danh sách role có thể assume | Mỗi giá trị có dạng `<role-arn>,<idp-arn>`, **role ARN đứng trước** |
| `https://www.aliyun.com/SAML-Role/Attributes/RoleSessionName` | Tên phiên để xác định người thao tác | Một giá trị, 2–64 ký tự; nên ánh xạ tới định danh nhân sự duy nhất |
| `https://www.aliyun.com/SAML-Role/Attributes/SessionDuration` | Thời lượng đăng nhập được yêu cầu | Tùy chọn, tính bằng giây; chịu ràng buộc bởi thời lượng tối đa của role |

Ví dụ **đoạn attribute minh họa**, chưa phải một SAML Response hoàn chỉnh hay được ký:

~~~xml
<saml:Attribute Name="https://www.aliyun.com/SAML-Role/Attributes/Role">
  <saml:AttributeValue>
    acs:ram::1234567890123456:role/OrdersReadOnly,acs:ram::1234567890123456:saml-provider/CorpIdP
  </saml:AttributeValue>
</saml:Attribute>
<saml:Attribute Name="https://www.aliyun.com/SAML-Role/Attributes/RoleSessionName">
  <saml:AttributeValue>employee-042</saml:AttributeValue>
</saml:Attribute>
~~~

Hai ARN dùng account ID giả định `1234567890123456`; khi thiết lập thật, **sao chép chính xác ARN của role và SAML IdP từ RAM console**, không tự ghép theo tên. `RoleSessionName` nên đủ ổn định để phục vụ điều tra ActionTrail nhưng không chứa thông tin nhạy cảm quá mức. Ngoài các attribute, assertion còn phải đáp ứng cấu trúc, chữ ký, `AudienceRestriction`, xác thực và thời gian hiệu lực theo đặc tả.

## 5. Thực hành cấu hình SAML role-based SSO với IdP doanh nghiệp

**Tình huống:** bộ phận Platform dùng Microsoft Entra ID làm IdP, muốn người thuộc nhóm `cloud-orders-readers` vào Alibaba Cloud console để xem thông tin hạ tầng của hệ thống đơn hàng. Các bước cũng áp dụng về nguyên lý cho Okta, Shibboleth hoặc IdP hỗ trợ SAML 2.0.

### Bước 1 — Chuẩn bị quyền quản trị và mô hình truy cập

1. Có tài khoản thực hành Alibaba Cloud và quyền RAM phù hợp để tạo **SAML IdP**, **RAM role**, gắn access policy và xem ActionTrail (nếu được cấp).
2. Có quyền quản trị ứng dụng SAML trong IdP doanh nghiệp và một **người dùng thử nghiệm** được cấp ứng dụng.
3. Chọn **account đích** và **role** trong account đó: ví dụ `OrdersReadOnly`; làm rõ quyền cần trên ECS, OSS, VPC hoặc RDS trước khi gắn policy.
4. Xác định cách duy trì quyền truy cập dự phòng cho quản trị viên được ủy quyền và lịch thay đổi cấu hình SSO, đặc biệt nếu tổ chức đang có đăng nhập khác.

**Không dùng tài khoản gốc của Alibaba Cloud như danh tính hằng ngày**. Dành tài khoản gốc cho các trường hợp quản trị thiết yếu theo chính sách doanh nghiệp.

### Bước 2 — Đăng ký Alibaba Cloud là SP trong IdP

Trong IdP, tạo ứng dụng **Alibaba Cloud Service (Role-based SSO)** hoặc ứng dụng SAML tương thích. Import:

~~~text
https://signin.alibabacloud.com/saml-role/sp-metadata.xml
~~~

Đối chiếu Entity ID, ACS URL với bảng ở mục 4.1. Tạo nhóm thử nghiệm và dự kiến ánh xạ nhóm sang `OrdersReadOnly`. Sau đó tải **Federation Metadata XML** của **IdP**; tài liệu này được dùng ở phía Alibaba Cloud để xác thực assertion do IdP ký.

### Bước 3 — Tạo SAML IdP trong RAM

Vào **RAM console → Integrations → SSO → Role-based SSO → SAML → Create IdP**. Đặt tên, ví dụ `CorpIdP`, rồi upload metadata XML tải ở Bước 2. Sau khi lưu, lấy **SAML IdP ARN**:

~~~text
acs:ram::<account-id>:saml-provider/<provider-name>
~~~

Ví dụ:

~~~text
acs:ram::1234567890123456:saml-provider/CorpIdP
~~~

Đây là ARN nhận diện **IdP mà RAM tin cậy**, chưa phải quyền truy cập OSS/ECS. Không đưa private key của IdP vào RAM; RAM sử dụng chứng thư công khai trong metadata để xác minh chữ ký.

### Bước 4 — Tạo RAM role tin cậy SAML IdP

Tại **RAM → Identities → Roles → Create Role**, chọn principal là **Identity Provider** và IdP vừa tạo. Trong phần trust policy, cấu trúc tương đương ví dụ sau:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:saml-provider/CorpIdP"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "saml:recipient": "https://signin.alibabacloud.com/saml-role/sso"
        }
      }
    }
  ]
}
~~~

**Đây là trust policy của role**, không phải permission policy cho tài nguyên. Role vẫn **không có quyền thao tác dữ liệu theo mặc định** cho đến khi được gắn quyền. Với người dùng cần xem cấu hình hạ tầng, áp dụng permission policy chỉ đọc, giới hạn đến các service/resource cần thiết; tránh gán `AdministratorAccess` hoặc quyền rộng cho toàn bộ người dùng chỉ để vượt lỗi thử nghiệm.

Lấy **RAM role ARN**:

~~~text
acs:ram::1234567890123456:role/OrdersReadOnly
~~~

### Bước 5 — Ánh xạ người dùng/nhóm IdP sang role ARN

Quay lại IdP, khai báo SAML attribute `Role` với giá trị:

~~~text
acs:ram::1234567890123456:role/OrdersReadOnly,acs:ram::1234567890123456:saml-provider/CorpIdP
~~~

Ánh xạ `RoleSessionName` vào một thuộc tính luôn có giá trị và đủ phân biệt, ví dụ mã nhân viên hoặc UPN hợp lệ. Cấp quyền sử dụng ứng dụng Alibaba Cloud cho **nhóm thử nghiệm**. Một số IdP hỗ trợ ánh xạ app role/claim từ nhóm, một số cần rule hoặc transform; thao tác chi tiết phụ thuộc nhà cung cấp.

### Bước 6 — Kiểm thử bằng tài khoản không phải quản trị

1. Đăng nhập portal của IdP bằng người dùng thử nghiệm, hoàn tất MFA, mở ứng dụng Alibaba Cloud.
2. Xác minh vào đúng account và role `OrdersReadOnly`; nếu có nhiều role, xác minh người dùng chỉ thấy các role được gán.
3. Thực hiện thao tác **được phép**, ví dụ xem danh sách ECS hoặc đối tượng OSS theo phạm vi policy.
4. Thử một thao tác **không được phép** trong môi trường lab, ví dụ truy cập tài nguyên ngoài phạm vi hoặc yêu cầu quyền ghi; hệ thống phải từ chối.
5. Xem log đăng nhập tại IdP và bản ghi hoạt động tương ứng trong ActionTrail, đối chiếu role và `RoleSessionName` mà không xuất raw assertion ra log.

Với Microsoft Entra ID, tài liệu Alibaba Cloud có quy trình mẫu từ tạo *Enterprise application*, cấu hình SAML, tạo SAML IdP và RAM role, định nghĩa app role, gán người dùng đến kiểm thử đăng nhập. Ưu tiên đối chiếu các bước giao diện với tài liệu chính thức vì nhãn điều hướng của IdP có thể thay đổi.

## 6. Khi nào dùng user-based SSO?

RAM còn hỗ trợ **SAML user-based SSO**. Thay vì nhận quyền qua RAM role, IdP gửi SAML `NameID` tương ứng với **User Principal Name (UPN)** của một RAM user đã có trong Alibaba Cloud. RAM tìm user theo `NameID`, sau đó áp dụng quyền của user ấy.

~~~mermaid
flowchart LR
  A[Người dùng] --> B[IdP xác thực]
  B --> C[SAML NameID]
  C --> D[Alibaba Cloud user-based SSO]
  D --> E[RAM user tương ứng]
  E --> F[Quyền RAM user]
~~~

Mô hình này đòi hỏi duy trì tài khoản **RAM user tương ứng** với nhân sự tại IdP. `NameID` phải đúng định dạng `<username>@<logon-suffix>`, xét theo default/custom logon suffix hoặc auxiliary domain của tài khoản. Đừng giả định email công ty luôn trùng với UPN mà RAM mong đợi.

**Lưu ý có ảnh hưởng lớn đến vận hành:** khi **bật user-based SSO** trong một Alibaba Cloud account, thiết lập có phạm vi **toàn cục đối với RAM user của account**. Theo tài liệu RAM, tất cả RAM user phải đăng nhập bằng SSO và đăng nhập bằng mật khẩu RAM user bị vô hiệu hóa; điều này **không thay đổi** cách đăng nhập tài khoản gốc hay các API call đang dùng AccessKey. Phải lên phương án kiểm thử và khôi phục trước khi kích hoạt cho tài khoản có người dùng đang vận hành.

Với hệ thống mới, nên cân nhắc **SAML role-based SSO** trước vì không phải duy trì ánh xạ người dùng một-một; chỉ chọn user-based khi có lý do nghiệp vụ và kế hoạch vận hành rõ ràng.

## 7. OIDC federation: nhận STS token cho ứng dụng hoặc CI/CD

**OpenID Connect (OIDC)** là lớp xác thực danh tính trên OAuth 2.0. Một IdP tương thích OIDC phát hành token chứa các claim như:

| Claim | Mục đích khi liên kết |
| --- | --- |
| `iss` (issuer) | Xác định nơi phát hành token; phải khớp IdP được tin cậy |
| `aud` (audience) | Xác định ứng dụng/client ID được cấp token |
| `sub` (subject) | Danh tính người hoặc workload được IdP xác nhận |
| `exp`, `iat` | Kiểm soát thời điểm token hết hạn và phát hành |

Trong OIDC role-based federation của RAM, ứng dụng nhận **OIDC token hợp lệ** rồi gọi **STS `AssumeRoleWithOIDC`** để lấy temporary credentials. Đây là cách tránh lưu AccessKey dài hạn của tài khoản Alibaba Cloud trong ứng dụng.

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng / CI
    participant IdP as OIDC IdP
    participant STS as Alibaba Cloud STS
    participant OSS as Alibaba Cloud OSS
    App->>IdP: Xác thực / xin OIDC token
    IdP-->>App: OIDC token (iss, aud, sub, exp)
    App->>STS: AssumeRoleWithOIDC + RoleArn + OIDCToken
    STS->>STS: Kiểm issuer, audience, chữ ký, trust policy
    STS-->>App: Temporary AccessKey ID/secret + SecurityToken
    App->>OSS: Gọi API đã ký với temporary credentials
    OSS-->>App: Chỉ dữ liệu trong phạm vi role policy
~~~

### 7.1 Đăng ký OIDC IdP

Tại **RAM console → Integrations → SSO → Role-based SSO → OIDC → Create IdP**, cấu hình:

- **Issuer URL:** HTTPS endpoint do IdP cung cấp, trùng với claim `iss`; không có query/fragment.
- **Client ID:** nhận từ ứng dụng đã đăng ký ở IdP và trùng với `aud` của token.
- **Fingerprint/thumbprint:** dấu vân tay chứng thư CA dùng xác minh HTTPS khi truy xuất khóa công khai của IdP. Nên so khớp với giá trị tự xác minh qua nguồn tin cậy.
- **IdP Name:** tên duy nhất trong tài khoản; sau tạo lấy ARN `acs:ram::<account-id>:oidc-provider/<provider-name>`.
- **Earliest issuance time allowed:** giới hạn token được phát hành quá lâu; cấu hình theo yêu cầu an ninh.

### 7.2 Tạo role tin cậy OIDC IdP

Trust policy OIDC thường dùng `oidc:iss` và `oidc:aud`; có thể ràng buộc thêm `oidc:sub` khi chỉ một chủ thể/workload cụ thể được cấp quyền.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:oidc-provider/OrdersOidc"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "oidc:iss": "https://idp.example.org",
          "oidc:aud": "orders-ci-client"
        }
      }
    }
  ]
}
~~~

`https://idp.example.org` và `orders-ci-client` là **giá trị giả định**; khi triển khai thật phải lấy chính xác issuer và client ID của IdP, không dùng nguyên ví dụ. Nếu cần khóa quyền cho một workload, bổ sung điều kiện `oidc:sub` với subject thực tế đã kiểm chứng.

### 7.3 Đổi token và sử dụng credentials

Lời gọi STS có các tham số chính:

~~~text
API: AssumeRoleWithOIDC
OIDCProviderArn = <OIDC IdP ARN>
RoleArn         = <RAM role ARN>
OIDCToken       = <OIDC token thực tế từ IdP>
RoleSessionName = orders-ci-run-042
DurationSeconds = 3600
~~~

Phản hồi hợp lệ chứa thông tin tài khoản tạm thời:

~~~json
{
  "Credentials": {
    "AccessKeyId": "<temporary-id>",
    "AccessKeySecret": "<temporary-secret>",
    "SecurityToken": "<sts-security-token>",
    "Expiration": "<expiration-in-utc>"
  }
}
~~~

Ví dụ phản hồi trên đã **lược bỏ các trường khác** và chỉ minh họa cấu trúc; không phải credentials thật. Khi gọi OSS/ECS qua SDK, phải cung cấp **đủ ba thành phần** `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, xử lý hết hạn và xin token mới. **Không ghi token, assertion, AccessKeySecret hoặc SecurityToken vào log, commit, artifact CI hoặc hệ thống phân tích**. Theo tài liệu STS, thời lượng mặc định thường là 3.600 giây và tối thiểu 900 giây, song luôn bị giới hạn bởi thiết lập role và điều kiện token.

## 8. CloudSSO, SCIM và bài toán đa tài khoản

Nếu tổ chức dùng **Alibaba Cloud Resource Directory** với nhiều account tách biệt cho sản phẩm, môi trường hoặc bộ phận, duy trì IdP, role và mapping riêng trong từng account có thể phức tạp. **CloudSSO** cung cấp khả năng quản lý tập trung người dùng, nhóm và quyền truy cập nhiều tài khoản trong Resource Directory.

Phân biệt hai khái niệm hay bị trộn:

- **SSO/federation**: xác thực và chuyển quyền đăng nhập giữa IdP với Alibaba Cloud.
- **SCIM provisioning**: đồng bộ vòng đời tài khoản và nhóm từ IdP vào thư mục CloudSSO; SCIM **không tự thay thế** cơ chế xác thực SSO.

Ví dụ: bộ phận IT thêm kỹ sư vào nhóm `platform-oncall` ở IdP, hệ thống đồng bộ nhóm sang CloudSSO bằng SCIM, rồi chính sách cấp quyền liên kết nhóm ấy với tài khoản `prod` thông qua cấu hình của CloudSSO. Khi nhân viên rời nhóm hoặc nghỉ việc, quy trình thu hồi quyền cần kiểm tra cả **IdP**, **đồng bộ thư mục**, **phân quyền cloud** và **phiên tạm thời chưa hết hạn**.

RAM role-based SSO vẫn phù hợp với một số tình huống liên kết trực tiếp hoặc cần phân quyền hẹp; CloudSSO phù hợp hơn khi doanh nghiệp muốn vận hành mô hình truy cập **tập trung theo Resource Directory**. Chọn một mô hình quản trị có chủ đích để tránh nhóm quyền bị nhân đôi, không rõ nguồn sự thật.

## 9. Bảo mật và vận hành lâu dài

1. **Thực thi MFA và điều kiện truy cập ở IdP.** Có thể bổ sung chính sách theo thiết bị, vị trí hoặc rủi ro nếu IdP hỗ trợ. Đây là nơi xác thực người dùng trước khi Alibaba Cloud chấp nhận assertion/token.
2. **Phân quyền tối thiểu.** Tách role xem trạng thái, vận hành và quản trị. Kiểm tra cả trust policy và permission policy; cân nhắc session policy để giảm thêm quyền khi lấy STS token.
3. **Dùng phiên ngắn, có chủ sở hữu.** Đặt thời lượng hợp lý cho role/session. Đảm bảo `RoleSessionName` truy vết được nhân sự hoặc workload, tránh tên chung như `admin`.
4. **Quản lý thay đổi metadata/chứng thư.** Khi IdP thay chứng thư ký SAML, cập nhật metadata bên RAM phù hợp với lịch chuyển đổi. Với OIDC, quản lý issuer/JWKS/fingerprint và thử đổi token trước khi bỏ fingerprint cũ.
5. **Không ghi hoặc phát tán token.** Assertion SAML và OIDC token đều là bằng chứng xác thực nhạy cảm, thường có thời hạn ngắn nhưng vẫn có thể bị lạm dụng trong cửa sổ hiệu lực.
6. **Ghi nhận kiểm toán hai phía.** Theo dõi đăng nhập/MFA từ IdP và hoạt động Alibaba Cloud bằng ActionTrail; đối chiếu account, role, `RoleSessionName`, request ID và thời gian UTC.
7. **Quản lý vòng đời nhân sự.** Khi chuyển nhóm, nghỉ việc hoặc thu hồi quyền, cập nhật mapping/role, đồng bộ group (nếu dùng CloudSSO), vô hiệu hóa khả năng tạo phiên mới và xem xét các phiên đang còn hiệu lực.
8. **Tài liệu hóa phương án khôi phục.** Giữ quy trình truy cập quản trị khẩn cấp được kiểm soát để xử lý sự cố IdP, lỗi metadata, thay đổi tên miền hoặc mất khóa ký; định kỳ kiểm thử trong phạm vi được cho phép.

**Mối đe dọa cần nhớ:** kẻ tấn công có thể khai thác quyền role quá rộng, token bị lộ, mapping nhầm nhóm, audience không ràng buộc đúng, hoặc metadata cũ sau khi IdP xoay vòng chứng thư. MFA chỉ giảm một phần rủi ro; quyền tối thiểu, token ngắn hạn và khả năng truy vết vẫn cần thiết.

## 10. Lỗi thường gặp và trình tự chẩn đoán

| Biểu hiện | Kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Không xuất hiện ứng dụng Alibaba Cloud trong portal IdP | Người dùng/nhóm đã được gán ứng dụng hay chưa | Sửa assignment tại IdP; thử lại bằng tài khoản test |
| SAML báo chữ ký không hợp lệ | Chứng thư ký trong IdP metadata, lịch rotation | Tải metadata IdP mới, cập nhật trong RAM theo quy trình |
| SAML báo audience hoặc recipient sai | SP Entity ID, ACS URL, `saml:recipient` | Import SP metadata đúng, đối chiếu đúng SSO mode |
| `Role attribute error` | Attribute `Role` thiếu, ARN sai, đảo thứ tự role/IdP ARN | Sửa claim `<role-arn>,<idp-arn>`; kiểm tra tên và account |
| `InvalidParameter.RoleSessionName` | Claim bị trống hoặc không hợp lệ | Ánh xạ giá trị có 2–64 ký tự hợp lệ, luôn tồn tại |
| SAML login thành công nhưng không thấy tài nguyên | Role policy thiếu quyền, khác account/region | Kiểm tra role thực tế, access policy, scope và region |
| User-based SSO không tìm thấy RAM user | `NameID`/UPN hoặc logon suffix khác | Kiểm tra mapping chính xác, RAM user tồn tại và suffix |
| `AssumeRoleWithOIDC` thất bại | `iss`, `aud`, `sub`, fingerprint, thời hạn token, role trust | Kiểm từng trường và điều kiện bằng token thử nghiệm; không chia sẻ token thô |
| API nhận 403 sau khi lấy STS | Role thiếu quyền hoặc policy cấp cho resource khác | Kiểm tra action/resource trong permission policy và session policy |
| Sau khi đổi chứng thư, một số người không đăng nhập được | IdP đã xoay khóa nhưng RAM còn metadata/fingerprint cũ | Đồng bộ cấu hình hai phía và kiểm thử trong giai đoạn chuyển đổi |

Trình tự chẩn đoán hiệu quả:

~~~text
1. Người hoặc workload đã xác thực thành công ở IdP chưa?
2. IdP đã phát hành SAML assertion / OIDC token đúng ứng dụng chưa?
3. Issuer, chữ ký, audience, recipient, thời hạn có hợp lệ không?
4. ARN IdP và RAM role có tồn tại trong đúng Alibaba Cloud account không?
5. Trust policy cho phép IdP/token đó assume role không?
6. STS hoặc SSO đã tạo phiên thành công chưa?
7. Role permission policy và session policy có cho phép API cụ thể không?
8. Account, region, resource ID, endpoint và network path có đúng không?
~~~

Nếu lỗi xảy ra ở bước 3–5 thì chưa nên tăng quyền trên ECS/OSS: vấn đề vẫn nằm ở **xác thực/quan hệ tin cậy**. Nếu SSO/STS đã thành công nhưng API bị từ chối thì mới điều tra **ủy quyền** và ngữ cảnh tài nguyên.

## 11. Bài thực hành tổng hợp

**Yêu cầu:** nhóm `platform-oncall` cần đăng nhập Alibaba Cloud console để xem trạng thái ECS của hệ thống đơn hàng. Pipeline triển khai của dự án cần **chỉ đọc một nhóm object OSS** bằng STS và không chứa AccessKey dài hạn.

1. **Thiết kế SAML:** vẽ sơ đồ IdP → Alibaba Cloud SAML SP → RAM role → ECS; nêu cách ràng buộc nhóm nhân viên, tên phiên và kiểm thử người dùng ngoài nhóm bị từ chối.
2. **Thiết kế trust policy:** tạo mẫu RAM role chỉ tin cậy SAML IdP của doanh nghiệp, có điều kiện `saml:recipient` đúng; tách riêng permission policy đọc ECS.
3. **Thiết kế OIDC:** xác định issuer, client ID, subject của workload CI, OIDC provider ARN và role ARN; giải thích cách gọi `AssumeRoleWithOIDC` và sử dụng temporary credentials để gọi OSS.
4. **Kiểm thử từ chối:** chuẩn bị hai yêu cầu không hợp lệ: token OIDC sai `aud` và người dùng SAML không được cấp role. Giải thích lớp bảo vệ nào sẽ từ chối và log cần kiểm tra.
5. **Vòng đời quyền:** mô tả cách thu hồi quyền khi kỹ sư rời nhóm, cách xử lý session chưa hết hạn và cách quản trị viên ứng phó khi IdP xoay khóa ký.
6. **Quản trị nhiều tài khoản:** giả sử có `dev`, `staging`, `prod` trong Resource Directory, đề xuất khi nào nên chuyển sang CloudSSO và nhóm nào được quyền vào từng tài khoản.

**Tiêu chí đạt:** người học phân biệt được danh tính gốc với quyền được cấp trên cloud, dùng đúng SAML/OIDC cho tình huống, cấu hình IdP trust có kiểm soát, không sử dụng credentials dài hạn và biết chứng minh cả kết quả **được phép** lẫn **bị từ chối**.

## 12. Tài liệu tham khảo chính thức

- [RAM — What is SSO?](https://www.alibabacloud.com/help/en/ram/sso-overview) — các phương thức user-based và role-based SSO.
- [RAM — Overview of role-based SAML SSO](https://www.alibabacloud.com/help/en/ram/overview-of-role-based-sso) — luồng truy cập console/API.
- [RAM — Configure SAML on Alibaba Cloud (as SP)](https://www.alibabacloud.com/help/en/ram/configure-the-saml-settings-of-alibaba-cloud-for-role-based-sso) — đăng ký SAML IdP.
- [RAM — Configure Alibaba Cloud as a trusted SP](https://www.alibabacloud.com/help/en/ram/configure-alibaba-cloud-as-a-trusted-sp-for-role-based-sso) — SP metadata, Entity ID, ACS.
- [RAM — SAML assertion elements for role-based SSO](https://www.alibabacloud.com/help/en/ram/saml-response-for-role-based-sso) — claim `Role`, `RoleSessionName`, `SessionDuration`.
- [RAM — Create a RAM role for a trusted identity provider](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp) — trust policy SAML/OIDC.
- [RAM — Quick start: Configure SSO with an enterprise IdP](https://www.alibabacloud.com/help/en/ram/product-overview/quick-start-configure-sso-for-enterprise-idp) — ví dụ Microsoft Entra ID.
- [RAM — Overview of user-based SSO](https://www.alibabacloud.com/help/en/ram/overview-of-user-based-sso) và [Configure SAML for user-based SSO](https://www.alibabacloud.com/help/en/ram/configure-alibaba-cloud-saml-settings-for-role-based-sso) — ánh xạ RAM user và phạm vi cấu hình.
- [RAM — Overview of role-based OIDC SSO](https://www.alibabacloud.com/help/en/ram/overview-of-oidc-based-sso), [Manage OIDC IdPs](https://www.alibabacloud.com/help/en/ram/manage-an-oidc-idp) và [AssumeRoleWithOIDC](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc).
- [RAM — Single sign-on FAQ](https://www.alibabacloud.com/help/en/ram/support/faq-about-sso) — lỗi phổ biến và kiểm tra cấu hình.
- [CloudSSO — What is CloudSSO?](https://www.alibabacloud.com/help/en/cloudsso/product-overview/what-is-cloudsso) — quản lý tập trung và đồng bộ SCIM.
