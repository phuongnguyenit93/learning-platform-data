# Entity ID, metadata và endpoint ACS

Một tích hợp SAML thường thất bại không phải vì người dùng nhập sai mật khẩu, mà vì hai bên đang hiểu khác nhau về danh tính hệ thống hoặc địa chỉ nhận thông điệp. Những lỗi như `invalid issuer`, `invalid audience`, sai destination hoặc response gửi nhầm URL thường bắt nguồn từ ba thành phần: **Entity ID**, **metadata** và **Assertion Consumer Service**, thường gọi là ACS.

Để cấu hình đúng, cần biết bên nào đang đóng vai trò Identity Provider, bên nào là Service Provider và mỗi giá trị được sử dụng ở đâu trong thông điệp SAML. Bài học trình bày các khái niệm này trong bối cảnh Keycloak, với các ví dụ độc lập với ngôn ngữ và framework ứng dụng.

## 1. Xác định vai trò trước khi điền URL

Trong SAML:

- **Identity Provider, viết tắt IdP:** xác thực người dùng và phát hành thông điệp khẳng định danh tính.
- **Service Provider, viết tắt SP:** ứng dụng hoặc hệ thống nhận kết quả xác thực và thiết lập phiên của mình.

Keycloak có thể giữ cả hai vai trò trong những quan hệ khác nhau.

| Quan hệ | Vai trò của Keycloak | Vai trò của bên còn lại | ACS nằm ở đâu? |
|---|---|---|---|
| Ứng dụng đăng nhập qua Keycloak bằng SAML | IdP | Ứng dụng là SP | Tại ứng dụng |
| Keycloak chuyển đăng nhập sang một IdP SAML bên ngoài | SP | Hệ thống bên ngoài là IdP | Tại endpoint broker của Keycloak |

Trong trường hợp đầu, cấu hình ứng dụng SAML thường được thể hiện bằng một client trong Keycloak. Trong trường hợp thứ hai, cấu hình hệ thống bên ngoài nằm ở phần identity provider của Keycloak.

Một hệ thống có thể là SP ở một quan hệ và là IdP ở quan hệ khác. Vì vậy, câu hỏi “Entity ID của Keycloak là gì?” chỉ có nghĩa rõ ràng khi đã xác định quan hệ và vai trò đang xét.

## 2. Entity ID nhận diện hệ thống, không phải địa chỉ đăng nhập

**Entity ID** là định danh của một thực thể SAML. Trong metadata, nó xuất hiện ở thuộc tính `entityID` của `EntityDescriptor`.

Ví dụ:

```text
IdP Entity ID:
https://sso.example.org/realms/workforce

SP Entity ID:
urn:example:applications:expense:prod
```

Entity ID thường có dạng URI. Nó có thể trông giống một URL hoặc dùng dạng URN. Không phải Entity ID nào cũng là một trang web có thể mở trên trình duyệt.

Entity ID phục vụ các việc như:

- Giúp bên nhận xác định thông điệp do thực thể nào phát hành.
- Nhận diện SP mà assertion dành cho.
- Liên hệ cấu hình tin cậy với một đối tác SAML cụ thể.

Entity ID không tự mang theo chứng minh mật mã về người gửi. Bên nhận vẫn phải xác minh thông điệp theo khóa, chữ ký và các ràng buộc đã cấu hình.

### 2.1. Phải sử dụng nhất quán giá trị Entity ID

Các giá trị sau không nên được xem là có thể đổi qua lại tùy ý:

```text
https://sso.example.org/realms/workforce
https://sso.example.org/realms/workforce/
http://sso.example.org/realms/workforce
```

Một thay đổi về dấu gạch chéo cuối, scheme hoặc đường dẫn có thể làm giá trị không khớp với cấu hình đối tác. Hãy dùng chính xác chuỗi Entity ID đã được thống nhất và công bố, thay vì tự chuẩn hóa trong từng hệ thống.

Đổi Entity ID là thay đổi danh tính của đối tác trong quan hệ SAML. Nó có thể ảnh hưởng nhiều SP hoặc IdP, không chỉ một trang đăng nhập.

### 2.2. Entity ID của client SAML trong Keycloak

Khi Keycloak là IdP, giá trị nhận diện SP thường được cấu hình ở **Client ID** của client SAML. Giá trị đó cần khớp Entity ID của SP mà ứng dụng công bố và sử dụng trong `Issuer` của AuthnRequest.

Ví dụ, nếu ứng dụng công bố:

```text
SP Entity ID = urn:example:applications:expense:prod
```

thì không nên điền ACS URL vào Client ID chỉ vì cả hai đều liên quan đến cùng ứng dụng.

Tên trường có thể thay đổi theo phiên bản hoặc giao diện. Luôn đối chiếu ý nghĩa của trường với metadata và thông điệp thực tế.

## 3. Phân biệt những địa chỉ và định danh thường bị nhầm

| Thành phần | Công dụng | Ví dụ |
|---|---|---|
| IdP Entity ID | Nhận diện IdP | `https://sso.example.org/realms/workforce` |
| SP Entity ID | Nhận diện SP | `urn:example:applications:expense:prod` |
| Metadata URL | Địa chỉ lấy tài liệu mô tả đối tác | `https://expense.example.org/saml/metadata` |
| IdP SSO endpoint | Nhận AuthnRequest hoặc bắt đầu xử lý đăng nhập theo binding hỗ trợ | `https://sso.example.org/realms/workforce/protocol/saml` |
| SP ACS endpoint | Nhận và xử lý SAML Response tại SP | `https://expense.example.org/saml/acs` |
| SLO endpoint | Phục vụ thông điệp đăng xuất SAML nếu có cấu hình | Do metadata của từng bên công bố |
| Trang chủ ứng dụng | Điểm người dùng sử dụng ứng dụng | `https://expense.example.org/` |

Ba giá trị có thể giống một phần đường dẫn, nhưng có vai trò riêng:

```text
Entity ID:   urn:example:applications:expense:prod
Metadata:    https://expense.example.org/saml/metadata
ACS:         https://expense.example.org/saml/acs
```

Không dùng metadata URL làm ACS. Metadata là tài liệu cấu hình; ACS là một endpoint xử lý thông điệp đăng nhập.

Cũng không mặc định trang chủ ứng dụng là ACS. Chỉ dùng một URL làm ACS nếu ứng dụng thật sự triển khai bộ xử lý SAML ở đó.

## 4. ACS nhận gì và phải kiểm tra gì?

**Assertion Consumer Service** là dịch vụ phía SP tiếp nhận thông điệp SAML chứa kết quả xác thực. Với HTTP-POST binding phổ biến, trình duyệt gửi một form có trường `SAMLResponse` tới ACS.

Một luồng do SP khởi tạo có thể được mô tả như sau:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Ứng dụng SP
    participant K as Keycloak IdP
    B->>S: Truy cập tài nguyên cần đăng nhập
    S-->>B: Chuyển AuthnRequest tới SSO endpoint
    B->>K: Gửi AuthnRequest
    K->>K: Xác định SP và xác thực người dùng
    K-->>B: Form chứa SAMLResponse
    B->>S: POST SAMLResponse tới ACS
    S->>S: Kiểm tra thông điệp và liên hệ yêu cầu
    S-->>B: Thiết lập phiên ứng dụng
```

Thông thường, response đi qua trình duyệt. Điều đó không có nghĩa trình duyệt được quyền chọn tùy ý đích nhận hoặc nội dung danh tính.

ACS phải xử lý và kiểm tra theo thư viện, giao thức và chính sách của SP, bao gồm những yếu tố phù hợp như:

- Chữ ký và khóa tin cậy.
- Issuer đúng IdP đã cấu hình.
- Audience đúng SP.
- Destination và Recipient phù hợp endpoint nhận.
- Thời hạn hiệu lực.
- Liên hệ với AuthnRequest bằng `InResponseTo` khi luồng yêu cầu điều đó.
- Chống phát lại và xử lý assertion theo chính sách.

Đường dẫn ACS chỉ là nơi nhận. Việc request đến đúng URL không chứng minh SAML Response hợp lệ.

### 4.1. ACS gắn với binding

Metadata có thể công bố nhiều ACS, mỗi endpoint gắn với một binding và một chỉ số `index`. Ví dụ, một ACS nhận response qua HTTP-POST khác với một endpoint sử dụng cơ chế khác.

Cần thống nhất cả URL lẫn binding. Không cấu hình HTTP-Redirect chỉ vì SSO request đang dùng Redirect; request và response có thể sử dụng binding khác nhau theo thỏa thuận.

Với nhiều ACS, không giả định hai bên chọn cùng một endpoint mặc định. Cần kiểm tra `index`, `isDefault`, thông tin trong AuthnRequest và quy tắc lựa chọn của sản phẩm thực tế.

### 4.2. Mở ACS trên trình duyệt chưa phải phép kiểm tra đăng nhập

Truy cập ACS bằng GET có thể nhận lỗi phương thức, thiếu tham số hoặc một trang báo lỗi vì chưa có SAML Response. Điều đó chưa đủ để kết luận endpoint hỏng.

Phép kiểm tra đầy đủ cần một luồng SAML thật, đúng binding và thông điệp hợp lệ. Đồng thời cần xác minh reverse proxy, WAF và middleware cho phép request đến đúng bộ xử lý.

Nếu ACS bị một lớp đăng nhập khác chặn trước khi nó xử lý SAML Response, hệ thống có thể rơi vào vòng lặp đăng nhập.

## 5. Metadata là bản mô tả quan hệ tích hợp

Metadata SAML là tài liệu XML mô tả một thực thể và các dịch vụ của nó. Nội dung thường bao gồm:

- Entity ID.
- Vai trò IdP hoặc SP.
- Các endpoint cùng binding tương ứng.
- Chứng chỉ công khai dùng cho các mục đích như xác minh chữ ký hoặc mã hóa.
- Một số yêu cầu và khả năng về chữ ký.
- Các thông tin khác như định dạng NameID được hỗ trợ.

Metadata giúp giảm lỗi sao chép thủ công và cung cấp một nơi để đối chiếu cấu hình. Tuy vậy, metadata không phải là một bí mật và không nên chứa private key.

### 5.1. Metadata phía IdP

Ví dụ rút gọn sau mô tả Keycloak đóng vai IdP. Các giá trị là minh họa; chứng chỉ là chỗ trống cần thay bằng dữ liệu thật.

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="https://sso.example.org/realms/workforce">
  <md:IDPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"
      WantAuthnRequestsSigned="true">
    <md:KeyDescriptor use="signing">
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>PUBLIC_CERTIFICATE_BASE64</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </md:KeyDescriptor>
    <md:SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
        Location="https://sso.example.org/realms/workforce/protocol/saml" />
    <md:SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://sso.example.org/realms/workforce/protocol/saml" />
  </md:IDPSSODescriptor>
</md:EntityDescriptor>
```

Cần đọc đúng các điểm:

- `entityID` nhận diện IdP.
- `IDPSSODescriptor` cho biết vai trò IdP.
- `SingleSignOnService` là nơi SP gửi yêu cầu đăng nhập theo binding tương ứng.
- Khóa công khai trong `KeyDescriptor` phục vụ mục đích được công bố.
- `WantAuthnRequestsSigned` thể hiện yêu cầu về việc ký AuthnRequest trong ví dụ này.

Đây không phải file dùng trực tiếp cho triển khai vì chứng chỉ là giá trị thay thế và tài liệu đã được rút gọn.

### 5.2. Metadata phía SP

Một ứng dụng SP có thể công bố metadata rút gọn như sau:

```xml
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    entityID="urn:example:applications:expense:prod">
  <md:SPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"
      AuthnRequestsSigned="true"
      WantAssertionsSigned="true">
    <md:KeyDescriptor use="signing">
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>SP_PUBLIC_CERTIFICATE_BASE64</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </md:KeyDescriptor>
    <md:AssertionConsumerService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://expense.example.org/saml/acs"
        index="0"
        isDefault="true" />
  </md:SPSSODescriptor>
</md:EntityDescriptor>
```

Trong ví dụ này:

- SP được nhận diện bằng một URN.
- SP tuyên bố ký AuthnRequest và muốn assertion được ký.
- ACS nhận SAML Response qua HTTP-POST.
- Chứng chỉ ký của SP là khóa công khai để đối tác xác minh thông điệp SP ký; nó không phải private key.

Nhập metadata không thay thế việc kiểm tra cấu hình chữ ký hai phía. Sau import, phải xác minh các yêu cầu thực sự được lưu và được thực thi theo chính sách đã thống nhất.

## 6. Entity ID và ACS xuất hiện ở đâu trong thông điệp?

Một AuthnRequest minh họa, đã lược bỏ chữ ký và các chi tiết không cần cho việc đọc địa chỉ:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_request-example-001"
    Version="2.0"
    IssueInstant="2026-11-30T02:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://expense.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>urn:example:applications:expense:prod</saml:Issuer>
</samlp:AuthnRequest>
```

Nếu chính sách yêu cầu ký AuthnRequest, thông điệp triển khai phải được ký đúng cơ chế của binding; ví dụ trên chỉ phục vụ giải thích.

Bảng đối chiếu giúp đọc cả chiều yêu cầu và chiều phản hồi:

| Vị trí trong thông điệp | Giá trị dự kiến trong ví dụ |
|---|---|
| AuthnRequest `Issuer` | SP Entity ID: `urn:example:applications:expense:prod` |
| AuthnRequest `Destination` | SSO endpoint của Keycloak |
| AuthnRequest `AssertionConsumerServiceURL`, nếu được gửi | ACS đã được cho phép của SP |
| Response hoặc Assertion `Issuer` | IdP Entity ID của Keycloak theo thông điệp tương ứng |
| Response `Destination` | Địa chỉ ACS nhận response |
| SubjectConfirmationData `Recipient`, khi áp dụng | Địa chỉ nhận assertion phù hợp, thường là ACS của luồng |
| Assertion `Audience` | SP Entity ID được assertion dành cho |
| Response `InResponseTo`, khi luồng áp dụng | ID của AuthnRequest cần được liên hệ |

**Audience thường là Entity ID của SP, không phải ACS URL**, trừ khi SP chủ động sử dụng cùng một chuỗi cho hai vai trò đó. Hai giá trị có thể trùng nhưng không đồng nghĩa về khái niệm.

Tương tự, Issuer của IdP không phải metadata URL chỉ vì SP đã tải cấu hình từ URL đó.

## 7. Cấu hình khi Keycloak là IdP

Giả sử ứng dụng quản lý chi phí là SP và Keycloak là IdP. Cần trao đổi thông tin theo hai chiều.

### 7.1. SP cung cấp cho Keycloak

Tối thiểu cần xác nhận:

- SP Entity ID.
- ACS URL và binding.
- Các endpoint khác nếu tính năng tương ứng được sử dụng.
- Khóa công khai và chính sách ký yêu cầu nếu có.
- Yêu cầu ký hoặc mã hóa phản hồi, assertion theo tích hợp thực tế.

Có thể import metadata SP nếu phiên bản và giao diện hỗ trợ, sau đó rà soát các giá trị đã nhập.

Trong cấu hình client SAML:

- Client ID cần phù hợp SP Entity ID.
- Các trường ACS, processing URL và URI hợp lệ cần đúng địa chỉ nhận của SP theo cách phiên bản đó sử dụng.
- Binding được chọn phải phù hợp khả năng tiếp nhận của SP.
- Các yêu cầu chữ ký cần khớp chính sách thống nhất.

Một trường mang tên “processing URL” hoặc một giá trị URL mặc định không có nghĩa mọi đường dẫn của ứng dụng đều được phép nhận response. Cần xác định endpoint thực sự được chọn trong luồng.

### 7.2. Keycloak cung cấp cho SP

SP cần nhận metadata IdP đáng tin cậy hoặc các giá trị được đối chiếu từ metadata đó:

- IdP Entity ID.
- SSO endpoint và binding.
- Chứng chỉ công khai xác minh chữ ký.
- Các endpoint và khả năng khác mà tích hợp sử dụng.

Với đường dẫn công khai thông dụng của Keycloak, metadata IdP của một realm có dạng:

```text
https://sso.example.org/realms/workforce/protocol/saml/descriptor
```

SSO endpoint thường có dạng:

```text
https://sso.example.org/realms/workforce/protocol/saml
```

Đây là ví dụ theo bố cục endpoint thông dụng. Nếu triển khai có context path hoặc cấu hình hostname khác, sử dụng URL được hệ thống thực tế công bố và kiểm tra từ mạng mà đối tác truy cập.

Không suy ra IdP Entity ID chỉ bằng cách tự cắt phần cuối metadata URL. Hãy đọc thuộc tính `entityID` trong metadata và đối chiếu cấu hình.

## 8. Cấu hình khi Keycloak là SP của IdP bên ngoài

Khi Keycloak làm identity broker SAML, luồng tin cậy đảo chiều:

1. Keycloak là SP gửi yêu cầu tới IdP bên ngoài.
2. IdP bên ngoài xác thực người dùng.
3. Response được gửi đến ACS của Keycloak.
4. Keycloak xác minh rồi xử lý liên kết người dùng và luồng đăng nhập tiếp theo.

Trong trường hợp này, IdP bên ngoài cần biết SP Entity ID và ACS của Keycloak. Đồng thời Keycloak cần biết Entity ID, SSO endpoint và khóa tin cậy của IdP đó.

Một dạng endpoint broker thường gặp:

```text
ACS của Keycloak cho một identity provider alias:
https://sso.example.org/realms/workforce/broker/partner-saml/endpoint

Metadata SP của quan hệ broker:
https://sso.example.org/realms/workforce/broker/partner-saml/endpoint/descriptor
```

`partner-saml` là alias minh họa, không phải một hằng số bắt buộc. Context path và cấu hình triển khai có thể làm URL công khai khác.

Cần lấy metadata hoặc giá trị được giao diện của identity provider tương ứng công bố thay vì tự đoán SP Entity ID. Không mặc định Entity ID dùng khi Keycloak là IdP cũng chính là giá trị phải dùng khi nó làm SP.

Đổi alias hoặc đường dẫn công khai có thể làm ACS thay đổi. Trước khi sửa, phải phối hợp cập nhật phía IdP bên ngoài để tránh response tiếp tục gửi về endpoint cũ.

## 9. Metadata phải đến từ một nguồn được tin cậy

Metadata có thể cung cấp khóa dùng để xác minh thông điệp. Vì thế, việc tin metadata sai có thể dẫn đến tin một bên phát hành không được phép.

### 9.1. Tin cậy khi trao đổi lần đầu

Cần xác minh đối tác qua một kênh đã được xác thực, chẳng hạn URL HTTPS chính thức do người phụ trách tích hợp xác nhận hoặc file được trao đổi qua quy trình được kiểm soát.

Các điểm phải đối chiếu gồm:

- Entity ID thuộc đúng tổ chức và môi trường.
- Endpoint nằm trên tên miền và đường dẫn được chấp thuận.
- Fingerprint hoặc chứng chỉ công khai khớp thông tin đã xác nhận khi quy trình yêu cầu.
- Tài liệu không bị thay đổi hoặc nhập nhầm từ môi trường thử.

Một chữ ký metadata chỉ có ý nghĩa khi khóa xác minh chữ ký đó đã có nền tảng tin cậy. Không thể tin một khóa chỉ vì chính tài liệu chưa được tin cậy có chứa khóa ấy.

### 9.2. Phân biệt ba loại chứng chỉ hoặc chữ ký

| Thành phần | Mục đích |
|---|---|
| Chứng chỉ TLS của máy chủ | Bảo vệ kênh HTTPS và xác minh máy chủ theo cấu hình tin cậy TLS |
| Khóa hoặc chứng chỉ ký SAML | Xác minh thông điệp SAML do đối tác ký |
| Chữ ký trên tài liệu metadata | Bảo vệ tính toàn vẹn và nguồn gốc metadata trong mô hình tin cậy phù hợp |

Ba vai trò có thể liên quan cùng tổ chức nhưng không tự thay thế cho nhau. Trình duyệt mở được HTTPS không chứng minh assertion được ký bằng khóa SAML đã tin cậy. Ngược lại, tin khóa ký SAML không cho phép bỏ xác minh TLS khi tải metadata.

### 9.3. Metadata có thể thay đổi

Đối tác có thể luân chuyển khóa hoặc đổi endpoint. Cần biết tích hợp đang:

- Import một bản metadata cố định.
- Tải lại theo cơ chế được sản phẩm hỗ trợ.
- Hay cập nhật bằng quy trình vận hành thủ công.

Không mặc định việc từng nhập một metadata URL đồng nghĩa khóa sẽ tự cập nhật an toàn mãi về sau. Hãy kiểm tra khả năng của phiên bản, chu kỳ làm mới và cách kiểm soát thay đổi.

Khi luân chuyển khóa, có thể cần giai đoạn cả khóa cũ và mới được chấp nhận theo kế hoạch. Việc metadata công bố nhiều khóa không bảo đảm mọi SP xử lý giống nhau; phải kiểm thử với đối tác thực tế.

## 10. Giới hạn ACS để tránh gửi thông điệp sai nơi

AuthnRequest có thể cung cấp ACS URL hoặc thông tin để chọn ACS. IdP phải kiểm tra lựa chọn đó theo chính sách và cấu hình tin cậy của SP.

Một cấu hình an toàn cần:

- Chỉ cho phép những ACS thật sự thuộc SP đã đăng ký.
- Dùng HTTPS trong môi trường vận hành phù hợp yêu cầu bảo vệ dữ liệu.
- Hạn chế mẫu quá rộng và tránh wildcard không cần thiết.
- Tách endpoint giữa production, thử nghiệm và phát triển.
- Kiểm tra endpoint khi hostname, tenant hoặc đường dẫn thay đổi.

Ví dụ, việc cho phép mọi đường dẫn dưới mọi tên miền con có thể bao gồm một dịch vụ không còn do cùng nhóm kiểm soát. SAML Response chứa dữ liệu danh tính không nên được gửi đến đó chỉ vì chuỗi URL khớp một mẫu rộng.

Nếu nhiều tenant cần endpoint riêng, đăng ký có chủ đích từng phạm vi và xác minh quyền sở hữu. Không dùng một trường hợp đa tenant làm lý do bỏ kiểm tra đích nhận.

`RelayState` cũng không nên bị biến thành một URL chuyển hướng tùy ý. Nó có thể giúp ứng dụng giữ ngữ cảnh sau đăng nhập, nhưng không thay thế ACS và không được tự mở rộng phạm vi tin cậy.

## 11. Reverse proxy, hostname và đường dẫn công khai

Keycloak hoặc SP thường chạy sau load balancer, ingress hoặc reverse proxy. Khi đó có thể tồn tại hai địa chỉ:

```text
Địa chỉ nội bộ:
http://identity-node.internal:8080

Địa chỉ công khai:
https://sso.example.org
```

Thông điệp mà đối tác và trình duyệt sử dụng phải phản ánh địa chỉ đúng với thiết kế công khai, thay vì vô tình công bố hostname nội bộ hoặc scheme sai.

Những lỗi điển hình gồm:

- Metadata chứa `http` trong khi đối tác cấu hình `https`.
- ACS chứa hostname nội bộ mà trình duyệt không truy cập được.
- Proxy thêm hoặc bỏ context path.
- Có hoặc thiếu dấu gạch chéo cuối ở một endpoint nhạy với đường dẫn.
- Redirect từ ACS này sang ACS khác làm mất form POST hoặc không còn khớp kiểm tra destination.

Cần cấu hình hostname và cơ chế tin proxy theo tài liệu phiên bản đang dùng, đồng thời chỉ tin header từ proxy được phép. Không sửa lỗi bằng cách tắt kiểm tra Issuer, Audience hoặc Destination.

Việc kiểm tra nên thực hiện từ vị trí mạng của cả đối tác và trình duyệt người dùng khi hai môi trường có đường đi khác nhau.

## 12. Quy trình đối chiếu trước khi chạy thử

Có thể lập một phiếu cấu hình như sau:

| Mục | Giá trị minh họa |
|---|---|
| Quan hệ | Keycloak là IdP, Expense là SP |
| Môi trường | Production |
| IdP Entity ID | `https://sso.example.org/realms/workforce` |
| IdP metadata | `https://sso.example.org/realms/workforce/protocol/saml/descriptor` |
| IdP SSO binding | HTTP-Redirect cho yêu cầu trong tích hợp này |
| SP Entity ID | `urn:example:applications:expense:prod` |
| SP ACS | `https://expense.example.org/saml/acs` |
| Response binding | HTTP-POST |
| Chính sách chữ ký | Ghi rõ thông điệp nào được ký và phía nào xác minh |
| Chủ sở hữu cấu hình | Nhóm danh tính và nhóm ứng dụng |

Trước khi thử đăng nhập:

1. Xác nhận đúng môi trường và vai trò.
2. Lấy metadata mới từ nguồn được tin cậy.
3. Đối chiếu Entity ID, ACS, SSO endpoint và binding ở cả hai phía.
4. Kiểm tra chứng chỉ công khai cùng chính sách chữ ký.
5. Kiểm tra DNS, HTTPS và đường dẫn qua proxy.
6. Xác nhận ACS chỉ chấp nhận đích được phép.
7. Chuẩn bị tài khoản thử có quyền tối thiểu và cách xem lỗi phù hợp.

Sau import metadata, cần kiểm tra lại giá trị đã lưu. Một sản phẩm có thể không import mọi phần tử hoặc có thể giữ một số cấu hình cũ theo cách khác với kỳ vọng.

## 13. Đọc lỗi theo từng giá trị

| Biểu hiện | Những giá trị cần đối chiếu |
|---|---|
| Không nhận diện được client hoặc SP | AuthnRequest Issuer, SP Entity ID, Client ID của client SAML |
| SP báo IdP hoặc Issuer không hợp lệ | Issuer trong response/assertion và IdP Entity ID tin cậy |
| Audience không hợp lệ | Audience trong assertion và Entity ID của SP |
| Destination hoặc Recipient không hợp lệ | Endpoint trong thông điệp, ACS cấu hình và URL thực tế qua proxy |
| Response gửi nhầm endpoint | ACS trong metadata, AuthnRequest, cấu hình mặc định và binding |
| ACS trả lỗi phương thức | HTTP method, binding, đường dẫn và bộ xử lý SAML thực tế |
| Vòng lặp đăng nhập | ACS bị lớp bảo vệ khác chặn, phiên không thiết lập hoặc thông điệp bị từ chối |
| Sai chữ ký sau đổi khóa | Khóa tin cậy, metadata mới, chính sách luân chuyển và cache |
| Chỉ lỗi ở production | Entity ID, tên miền, chứng chỉ và metadata có bị lấy nhầm từ môi trường thử không |

Khi xem thông điệp, cần bảo vệ SAML Response như dữ liệu xác thực nhạy cảm. Nó có thể chứa thông tin cá nhân và dữ liệu đủ để tham gia một luồng đăng nhập trong thời gian hiệu lực.

Không tải thông điệp thật lên một công cụ giải mã công khai không được phê duyệt. Có thể dùng công cụ nội bộ phù hợp, dữ liệu thử và cách che dữ liệu để chia sẻ chẩn đoán.

Đối với HTTP-Redirect binding, cách mã hóa yêu cầu khác với việc chỉ giải mã Base64 thông thường. Nên dùng công cụ hoặc thư viện hiểu đúng binding, tránh kết luận sai vì đọc thông điệp bằng quy trình không phù hợp.

## 14. Kiểm thử cả thành công và từ chối

Một tích hợp tốt phải chứng minh không chỉ đăng nhập được mà còn từ chối những sai lệch quan trọng.

| Trường hợp thử | Kỳ vọng |
|---|---|
| Đúng Entity ID, ACS, binding và thông điệp hợp lệ | Đăng nhập thành công, phiên thuộc đúng người dùng |
| SP Entity ID không được đăng ký | Không được xử lý như SP hợp lệ |
| ACS ngoài phạm vi cho phép | Không phát hành response tới đích đó |
| Audience không dành cho SP | SP từ chối assertion |
| Issuer khác IdP đã tin cậy | Bên nhận từ chối |
| Destination hoặc Recipient sai theo ràng buộc của luồng | Bên nhận từ chối |
| Chữ ký sai hoặc khóa không tin cậy | Bên nhận từ chối theo chính sách |
| Trộn metadata production và thử nghiệm | Bị phát hiện trong đối chiếu và kiểm thử |
| Đổi hostname qua proxy | Thông điệp và metadata vẫn dùng đúng địa chỉ được duyệt |

Các thử nghiệm chỉnh sửa thông điệp và endpoint phải được thực hiện trong môi trường, dữ liệu và phạm vi cho phép. Nếu sửa một thông điệp đã ký mà không ký lại theo kịch bản thử, lỗi có thể chỉ cho thấy chữ ký bị hỏng; điều đó chưa chứng minh một kiểm tra khác như Audience đã được kiểm thử độc lập.

## 15. Bài tập lập bản đồ tin cậy

Một ứng dụng có các giá trị sau:

```text
Trang ứng dụng:
https://reports.example.org/

SP Entity ID:
urn:example:reports:prod

Metadata SP:
https://reports.example.org/federation/metadata

ACS:
https://reports.example.org/federation/consume

Keycloak metadata IdP:
https://login.example.org/realms/staff/protocol/saml/descriptor
```

Một quản trị viên điền metadata URL của SP vào Client ID và dùng trang chủ ứng dụng làm ACS. Sau đó SP báo Audience không hợp lệ hoặc response không được xử lý.

Hãy thực hiện:

1. Chỉ ra giá trị đúng cho Client ID của client SAML trong quan hệ này.
2. Chỉ ra nơi response phải được gửi đến và binding cần xác nhận.
3. Nêu giá trị dự kiến của Audience.
4. Giải thích phải đọc IdP Entity ID từ đâu thay vì tự suy ra từ metadata URL.
5. Liệt kê những kiểm tra chữ ký và endpoint còn cần thực hiện sau khi sửa ba giá trị trên.
6. Mô tả thay đổi cần phối hợp nếu hostname `login.example.org` được thay bằng một hostname khác.

Kết quả cần đạt là một bản đồ rõ ràng giữa danh tính của hai hệ thống, tài liệu mô tả chúng và endpoint tiếp nhận từng thông điệp. Khi bản đồ đó nhất quán, việc chẩn đoán và vận hành tích hợp SAML trở nên có căn cứ hơn nhiều so với việc thử thay các URL cho đến khi đăng nhập thành công.