# AuthnRequest, Response và Assertion

Trong SAML Web Browser SSO, ba cấu trúc thường xuất hiện cùng nhau nhưng có trách nhiệm khác nhau: `AuthnRequest` yêu cầu xác thực, `Response` trả kết quả xử lý giao thức và `Assertion` chứa những khẳng định của bên phát hành về chủ thể. Hiểu đúng ba cấu trúc giúp cấu hình Keycloak, đọc lỗi tích hợp và kiểm tra ranh giới tin cậy mà không nhầm một tài liệu XML hợp lệ về cú pháp với một kết quả đăng nhập đáng tin cậy.

Bài học này dùng mô hình Keycloak là Identity Provider, viết tắt IdP, còn ứng dụng báo cáo là Service Provider, viết tắt SP. Khi Keycloak làm broker tới một IdP SAML bên ngoài, vai trò trên kết nối nguồn đảo lại: Keycloak là SP gửi request và nhận response.

## 1. Một giao dịch đăng nhập nhìn từ ba thông điệp

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Ứng dụng SP
    participant K as Keycloak IdP
    B->>S: Mở trang yêu cầu đăng nhập
    S->>S: Tạo request ID và lưu giao dịch đang chờ
    S-->>B: Chuyển hướng với AuthnRequest
    B->>K: Gửi AuthnRequest
    K->>K: Kiểm tra request và xác định client
    K->>B: Xác thực hoặc dùng phiên SSO phù hợp
    K-->>B: Form chứa SAMLResponse
    B->>S: POST Response đến ACS
    S->>S: Xác minh Response và Assertion
    S->>S: Tiêu thụ giao dịch và tạo phiên ứng dụng
    S-->>B: Mở tài nguyên được cấp quyền
```

Trong luồng điển hình này:

| Cấu trúc | Bên tạo | Bên nhận | Ý nghĩa chính |
|---|---|---|---|
| `AuthnRequest` | SP | IdP | “Hãy xác thực chủ thể theo yêu cầu này và trả kết quả về endpoint đã thỏa thuận” |
| `Response` | IdP | SP | “Đây là kết quả xử lý request, với trạng thái và dữ liệu trả về” |
| `Assertion` | IdP | SP | “Tôi khẳng định các thông tin này về chủ thể, trong các điều kiện được chỉ định” |

`Assertion` thường nằm bên trong `Response`. Nó không phải một lượt gọi HTTP riêng trong sơ đồ. Một response lỗi có thể không chứa assertion dùng để đăng nhập; một response có `Status=Success` vẫn phải vượt qua mọi kiểm tra tin cậy và ngữ cảnh trước khi tạo phiên.

Trình duyệt làm phương tiện chuyển thông điệp. Không coi dữ liệu đáng tin chỉ vì nó xuất hiện trong một form do trình duyệt gửi về.

## 2. Hợp đồng ví dụ giữa SP và Keycloak

Các giá trị sau dùng xuyên suốt bài:

| Thông tin | Giá trị minh họa |
|---|---|
| SP Entity ID | `https://reports.example.org/saml/metadata` |
| SP Assertion Consumer Service, viết tắt ACS | `https://reports.example.org/saml/acs` |
| IdP Entity ID | `https://sso.example.org/realms/workforce` |
| IdP SSO endpoint | `https://sso.example.org/realms/workforce/protocol/saml` |
| Request ID | `_req_8c31` |
| Response ID | `_resp_b192` |
| Assertion ID | `_assert_71e4` |
| SessionIndex | `_session_4a72` |

Entity ID là định danh giao thức. Dù có hình thức URL, nó không nhất thiết là endpoint nhận đăng nhập hoặc một địa chỉ phải được tải tại thời điểm xử lý thông điệp. ACS và SSO endpoint mới là các địa chỉ tiếp nhận thông điệp theo binding được thỏa thuận.

Trong Keycloak, Client ID của SAML client thường tương ứng với SP Entity ID. Endpoint và issuer thực tế cần lấy từ cấu hình/metadata của triển khai, đặc biệt khi có reverse proxy hoặc đường dẫn gốc tùy chỉnh.

## 3. AuthnRequest: yêu cầu xác thực và ràng buộc kết quả

Ví dụ dưới đây chỉ minh họa cấu trúc; không có chữ ký và không dùng như một request sản xuất sẵn gửi:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_req_8c31"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://reports.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>https://reports.example.org/saml/metadata</saml:Issuer>
  <samlp:NameIDPolicy
      Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
      AllowCreate="true"/>
</samlp:AuthnRequest>
```

### 3.1. Các trường quan trọng

| Trường | Vai trò | Điều cần kiểm tra |
|---|---|---|
| `ID` | Định danh request | Duy nhất theo yêu cầu giao thức và gắn với giao dịch đang chờ tại SP |
| `Version` | Phiên bản giao thức | Phù hợp SAML 2.0 |
| `IssueInstant` | Thời điểm tạo request | Không bị nhầm với thời điểm người dùng đã xác thực |
| `Destination` | Endpoint IdP nhận request | Khớp endpoint dự kiến |
| `Issuer` | SP phát yêu cầu | Khớp client/SP đã đăng ký |
| `AssertionConsumerServiceURL` | Nơi nhận response | Phải nằm trong cấu hình tin cậy của SP tại IdP |
| `ProtocolBinding` | Binding SP yêu cầu cho response | Không phải mô tả cách request hiện tại đang được truyền |
| `NameIDPolicy` | Chính sách định dạng chủ thể mà SP yêu cầu | IdP và SP phải cùng hỗ trợ, không tự suy ngữ nghĩa từ tên trường |

Một SP cũng có thể chọn ACS thông qua index đã công bố trong metadata theo cấu hình/profile tương ứng. Không nhận một URL tùy ý do trình duyệt gửi rồi coi đó là nơi an toàn để trả assertion.

### 3.2. Các lựa chọn liên quan đến cách xác thực

Một request có thể có các yêu cầu bổ sung:

- `ForceAuthn` yêu cầu xác thực mới theo ngữ nghĩa SAML thay vì chỉ dựa vào phiên trước đó. Nó không tự có nghĩa bắt buộc MFA.
- `IsPassive` yêu cầu xử lý mà không tương tác trực tiếp với người dùng. Nếu không đáp ứng được, IdP có thể trả lỗi phù hợp thay vì hiển thị một luồng đăng nhập tương tác.
- `RequestedAuthnContext` thể hiện ngữ cảnh xác thực mong muốn và cách so sánh theo thỏa thuận giữa hai bên.

Không giả định rằng chỉ cần đặt một giá trị trong request thì mọi IdP đều thực hiện đúng yêu cầu bảo mật của ứng dụng. Phải kiểm tra khả năng hỗ trợ và kết quả thực tế, nhất là khi Keycloak còn broker qua một nguồn ngoài.

### 3.3. Ký AuthnRequest để làm gì?

Chữ ký request cho phép IdP xác minh request đến từ SP tin cậy và không bị sửa trên phần được bảo vệ. Việc yêu cầu ký, khóa xác minh và binding phải thống nhất giữa SP và Keycloak.

Một request có chữ ký vẫn không được tự chọn ACS ngoài phạm vi đã đăng ký hoặc đòi quyền vượt chính sách. Chữ ký chứng minh nguồn và tính toàn vẹn, không thay thế kiểm tra nội dung và quyền của client.

## 4. Response: phong bì kết quả giao thức

Một response thành công có thể chứa một assertion xác thực. Ví dụ sau không có chữ ký, không mã hóa và chỉ dùng để đọc cấu trúc:

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_resp_b192"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:02Z"
    Destination="https://reports.example.org/saml/acs"
    InResponseTo="_req_8c31">
  <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
  <!-- Chữ ký được lược bỏ trong ví dụ minh họa. -->
  <samlp:Status>
    <samlp:StatusCode
        Value="urn:oasis:names:tc:SAML:2.0:status:Success"/>
  </samlp:Status>

  <saml:Assertion
      ID="_assert_71e4"
      Version="2.0"
      IssueInstant="2026-11-30T03:00:02Z">
    <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>

    <saml:Subject>
      <saml:NameID
          Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">opaque-user-47</saml:NameID>
      <saml:SubjectConfirmation
          Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
        <saml:SubjectConfirmationData
            InResponseTo="_req_8c31"
            Recipient="https://reports.example.org/saml/acs"
            NotOnOrAfter="2026-11-30T03:05:00Z"/>
      </saml:SubjectConfirmation>
    </saml:Subject>

    <saml:Conditions
        NotBefore="2026-11-30T02:59:30Z"
        NotOnOrAfter="2026-11-30T03:05:00Z">
      <saml:AudienceRestriction>
        <saml:Audience>https://reports.example.org/saml/metadata</saml:Audience>
      </saml:AudienceRestriction>
    </saml:Conditions>

    <saml:AuthnStatement
        AuthnInstant="2026-11-30T03:00:01Z"
        SessionIndex="_session_4a72">
      <saml:AuthnContext>
        <saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef>
      </saml:AuthnContext>
    </saml:AuthnStatement>

    <saml:AttributeStatement>
      <saml:Attribute
          Name="email"
          NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:basic">
        <saml:AttributeValue>linh.nguyen@example.org</saml:AttributeValue>
      </saml:Attribute>
      <saml:Attribute
          Name="roles"
          NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:basic">
        <saml:AttributeValue>report-view</saml:AttributeValue>
      </saml:Attribute>
    </saml:AttributeStatement>
  </saml:Assertion>
</samlp:Response>
```

Các mốc thời gian là dữ liệu ví dụ cố định. Không dùng response này để thử đăng nhập; một response có thể sử dụng thật cần đáp ứng chữ ký, thời gian, giao dịch và các chính sách đã cấu hình.

### 4.1. Response nói gì ngoài Assertion?

`Response` có định danh riêng, issuer, địa chỉ đích, thông tin tương quan request và trạng thái xử lý. Đây là lớp giao thức bao quanh dữ liệu trả về.

`InResponseTo="_req_8c31"` giúp SP nhận biết response đang trả lời request nào. SP phải kiểm tra request đó thực sự tồn tại trong giao dịch đang chờ và thuộc ngữ cảnh đăng nhập thích hợp; chỉ so sánh với một chuỗi do chính response đưa ra là không đủ.

`Destination` là endpoint nhận response. Nó không thay thế `Audience`: một trường ràng buộc nơi nhận thông điệp, trường kia ràng buộc bên được phép sử dụng assertion.

### 4.2. Trạng thái lỗi không phải Assertion thất bại

IdP có thể trả response với mã trạng thái lỗi mà không phát hành assertion xác thực. Các mã cấp trên như `Requester` hoặc `Responder` và mã chi tiết giúp hai bên phân biệt lỗi yêu cầu với lỗi xử lý.

Ví dụ, một yêu cầu passive không thực hiện được có thể dẫn đến trạng thái `NoPassive` theo cấu trúc mã tương ứng. SP phải xử lý lỗi và không tạo phiên chỉ vì đã nhận được một tài liệu XML đúng cú pháp.

Thông điệp lỗi hiển thị cho người dùng nên vừa đủ để tiếp tục xử lý; chi tiết chẩn đoán có thể nằm trong log được kiểm soát, tránh lộ dữ liệu người dùng hoặc cấu hình nhạy cảm.

## 5. Assertion: ai khẳng định điều gì, trong điều kiện nào?

Một assertion không đơn giản là “user đã đăng nhập”. Nó có issuer, chủ thể, điều kiện sử dụng và các statement. Trong Web Browser SSO, các thành phần thường gặp là:

| Thành phần | Nội dung |
|---|---|
| `Issuer` | Bên đưa ra khẳng định |
| `Subject` | Chủ thể và cách xác nhận chủ thể |
| `Conditions` | Điều kiện thời gian và phạm vi sử dụng |
| `AuthnStatement` | Thông tin về lần xác thực |
| `AttributeStatement` | Thuộc tính về chủ thể, như email hoặc role đã thỏa thuận |

SAML còn có những loại statement và profile khác. Bài học này không coi mọi assertion trong mọi ngữ cảnh đều là kết quả đăng nhập trình duyệt.

### 5.1. Subject và NameID

`NameID` là định danh của chủ thể theo format được thỏa thuận. Nó không mặc nhiên là username, email hay ID nội bộ của Keycloak.

- Persistent NameID có mục đích hỗ trợ liên kết ổn định theo phạm vi và chính sách giữa các bên.
- Transient NameID không nên được dùng như khóa hồ sơ lâu dài nếu giá trị thay đổi theo ngữ cảnh/phiên.
- Email-format NameID cần được đánh giá về tính duy nhất, khả năng đổi và tái sử dụng email.

SP nên lưu cả ngữ cảnh issuer và định danh phù hợp, thay vì gộp mọi người có cùng chuỗi NameID từ các IdP khác nhau thành một tài khoản.

### 5.2. SubjectConfirmation và bearer assertion

Với bearer subject confirmation, người cầm assertion không chứng minh sở hữu một khóa riêng gắn với assertion theo cách của một cơ chế proof-of-possession. Vì vậy, ràng buộc recipient, request, thời gian, chống replay và đường truyền đều quan trọng.

`Recipient` trong ví dụ là ACS của SP, còn `InResponseTo` liên hệ với request ban đầu. Các kiểm tra này thuộc phần xác nhận chủ thể theo profile, không nên bị bỏ chỉ vì `Conditions` đã có audience.

### 5.3. Conditions và thời gian

`NotBefore` xác định thời điểm sớm nhất assertion có hiệu lực. `NotOnOrAfter` là giới hạn trên theo nghĩa không còn hợp lệ tại hoặc sau thời điểm đó.

Trong ví dụ:

```text
NotBefore:      02:59:30 UTC
IssueInstant:   03:00:02 UTC
NotOnOrAfter:   03:05:00 UTC
```

Không dùng `IssueInstant` thay cho điều kiện hiệu lực. Đồng hồ các bên cần được đồng bộ và chỉ cho phép clock skew có giới hạn phù hợp. Tăng độ lệch cho phép lên rất lớn để che lỗi thời gian làm mở rộng cửa sổ sử dụng assertion.

Nếu có nhiều điều kiện hoặc nhiều giới hạn, bên nhận phải áp dụng đầy đủ ngữ nghĩa liên quan; không chọn một điều kiện dễ vượt qua rồi bỏ phần còn lại.

### 5.4. AudienceRestriction

Audience trong ví dụ là SP Entity ID:

```text
https://reports.example.org/saml/metadata
```

Nó không phải URL ACS và cũng không phải tên người dùng. Một assertion được ký hợp lệ nhưng dành cho SP khác không được dùng để tạo phiên cho ứng dụng báo cáo.

### 5.5. AuthnStatement

`AuthnInstant` mô tả thời điểm xác thực theo ngữ cảnh được phát hành. Nó có thể khác thời điểm tạo response, đặc biệt khi IdP tái sử dụng một phiên SSO.

`SessionIndex` liên quan đến phiên được IdP mô tả và có thể được dùng trong luồng logout tương ứng. Nó không phải request ID, không phải assertion ID và không nên được coi như một access token để gọi API.

`AuthnContext` mô tả ngữ cảnh xác thực theo thỏa thuận. Giá trị `PasswordProtectedTransport` trong ví dụ không tự chứng minh đã dùng MFA. Một ứng dụng đòi MFA phải có hợp đồng và kiểm chứng tương ứng về ngữ cảnh xác thực.

### 5.6. AttributeStatement

Tên thuộc tính, NameFormat, số lượng giá trị và ngữ nghĩa là hợp đồng giữa hai bên. `email` và `roles` trong ví dụ là lựa chọn minh họa, không phải hai tên bắt buộc mà mọi SP đều hiểu.

Keycloak dùng mapper của SAML client để phát hành thuộc tính phù hợp. Phía SP vẫn quyết định cách dùng chúng theo chính sách ứng dụng. Nhận một chuỗi `report-view` không đồng nghĩa mọi tài nguyên đều được phép truy cập.

Chỉ phát hành dữ liệu cần cho ứng dụng. Assertion có thể chứa dữ liệu cá nhân và không nên được ghi nguyên văn vào log thông thường.

## 6. Bốn loại ID không được dùng lẫn nhau

| Giá trị | Đại diện cho | Cách dùng chính |
|---|---|---|
| Request ID | Yêu cầu xác thực | Tương quan phản hồi với giao dịch đang chờ |
| Response ID | Thông điệp kết quả | Nhận diện và xử lý thông điệp theo triển khai |
| Assertion ID | Khẳng định do IdP phát hành | Nhận diện assertion và hỗ trợ chống sử dụng lại theo profile/chính sách |
| SessionIndex | Phiên xác thực phía IdP được mô tả | Liên hệ với quản lý phiên/logout phù hợp |

Trong ví dụ, cả `Response.InResponseTo` và `SubjectConfirmationData.InResponseTo` tham chiếu `_req_8c31`. Chúng không tham chiếu `_resp_b192` hay `_session_4a72`.

Trạng thái chờ request cần có thời hạn và phải được tiêu thụ theo quy trình đăng nhập. Với SP triển khai nhiều nút, cơ chế lưu giao dịch và chống replay phải hoạt động nhất quán khi response quay về một nút khác hoặc có request lặp lại.

## 7. Chữ ký Response và chữ ký Assertion có phạm vi khác nhau

Một triển khai có thể ký response, ký assertion hoặc ký cả hai theo hợp đồng giữa IdP và SP. Không nên suy ra “luôn phải có cả hai” hoặc “chỉ cần thấy bất kỳ chữ ký nào là đủ”.

Điều quan trọng là:

1. Chính sách của hai bên thống nhất về phần phải được ký.
2. Chữ ký được xác minh bằng khóa tin cậy của đúng issuer.
3. Phần dữ liệu dùng để tạo danh tính và quyền chính là phần đã được bảo vệ và xác minh.
4. Các điều kiện giao thức còn lại vẫn được kiểm tra.

Nếu chỉ assertion được ký, không được mặc nhiên xem mọi trường của response bao ngoài là đã có tính toàn vẹn nhờ chữ ký đó. Nếu response được ký, bên nhận vẫn phải xử lý assertion nằm trong response đúng cách và theo profile được chấp nhận.

Dùng thư viện hoặc sản phẩm SAML đã được duy trì để xử lý chữ ký, XML canonicalization, lựa chọn phần tử theo ID và kiểm tra profile. Không tự viết logic theo kiểu “tìm thẻ Signature đầu tiên rồi lấy Assertion đầu tiên”. Cách đó có thể dẫn đến sử dụng dữ liệu khác với dữ liệu đã được xác minh.

Khóa xác minh phải đến từ cấu hình tin cậy hoặc metadata đã được xác nhận. Một chứng thư do thông điệp tự mang theo không tự làm issuer trở nên đáng tin.

## 8. Mã hóa và Base64 không thay thế chữ ký

Response có thể chứa `EncryptedAssertion` thay cho assertion đọc được trực tiếp. Bên nhận cần khóa giải mã phù hợp rồi tiếp tục xác minh chữ ký và ngữ cảnh theo chính sách.

Cần phân biệt:

| Cơ chế | Bảo vệ gì? |
|---|---|
| Chữ ký XML hoặc chữ ký theo binding | Tính toàn vẹn và nguồn phát hành theo phạm vi ký |
| Mã hóa assertion | Tính bí mật của nội dung đối với bên không có khóa giải mã |
| TLS | Đường truyền giữa các đầu kết nối |
| Base64 | Biểu diễn dữ liệu, không phải cơ chế bí mật hay xác thực |

Một response Base64 có thể giải mã dễ dàng. Không đưa assertion, thông tin phiên hoặc dữ liệu nhạy cảm vào hệ thống log công khai chỉ vì chúng đang ở dạng Base64.

## 9. Binding quyết định cách vận chuyển thông điệp

SAML message là nội dung giao thức; binding là cách nó được đưa lên một cơ chế truyền cụ thể.

### HTTP-Redirect

AuthnRequest thường được nén theo cơ chế mà binding quy định, mã hóa Base64 rồi URL-encode trong query parameter `SAMLRequest`. Khi dùng chữ ký của Redirect binding, chữ ký liên quan đến các tham số đã mã hóa theo quy tắc binding, không phải chỉ lấy XML đã giải nén rồi kiểm tra như một chữ ký XML thông thường.

Các tham số như `RelayState`, `SigAlg` và `Signature` cần được thư viện xử lý đúng quy tắc. Tự nối lại query string hoặc đổi encoding qua proxy có thể phá chữ ký.

### HTTP-POST

Thông điệp được Base64-encode trong form, thường với trường `SAMLResponse` khi IdP trả kết quả đến ACS. Request cũng có thể được truyền bằng POST khi hai bên hỗ trợ cấu hình tương ứng.

Một form trình duyệt tự gửi không có nghĩa response đã được SP xác minh. SP phải kiểm tra toàn bộ sau khi nhận.

### RelayState

RelayState giúp duy trì trạng thái ngoài XML SAML theo binding và hợp đồng triển khai. Nó không phải định danh chủ thể hoặc bằng chứng xác thực.

Nếu dùng để nhớ đích điều hướng, cần ràng buộc với giao dịch và kiểm tra đích được phép. Không nhận một URL bất kỳ trong RelayState rồi chuyển người dùng đến đó sau đăng nhập.

## 10. Một trình tự kiểm tra ở phía nhận

Trình tự thực thi chi tiết do thư viện/profile quyết định. Về mặt trách nhiệm, bên nhận cần bao phủ các nhóm kiểm tra sau:

1. **Tiếp nhận đúng endpoint và binding.** Giới hạn kích thước, xử lý encoding và XML an toàn; không cho việc phân tích XML tạo truy cập tài nguyên ngoài ngoài ý muốn.
2. **Xác định issuer/cấu hình tin cậy.** Chỉ chấp nhận những IdP hoặc SP đã được đăng ký cho kết nối đang xét.
3. **Xác minh mật mã theo chính sách.** Kiểm tra đúng chữ ký, khóa và phần tử được bảo vệ; giải mã khi cần.
4. **Kiểm tra trạng thái và cấu trúc được phép.** Không tự chọn một assertion tùy ý trong một response có cấu trúc bất thường.
5. **Kiểm tra ngữ cảnh giao dịch.** Request đang chờ, InResponseTo, Destination, Recipient và audience.
6. **Kiểm tra thời gian và chống replay.** Áp dụng điều kiện hiệu lực và tiêu thụ thông điệp theo quy tắc.
7. **Diễn giải chủ thể và thuộc tính.** Dùng NameID/issuer đúng hợp đồng, kiểm tra các trường bắt buộc.
8. **Tạo phiên và quyết định quyền.** Chỉ thực hiện sau khi kết quả được chấp nhận; quyền vẫn theo chính sách ứng dụng.

Không triển khai bảng này thành một parser SAML tự viết. Nó là mô hình để đánh giá cấu hình và kết quả của một triển khai SAML phù hợp.

## 11. Khi Keycloak làm broker: có hai giao dịch độc lập

Giả sử ứng dụng SAML dùng Keycloak, còn Keycloak chuyển người dùng đến IdP doanh nghiệp:

```text
Giao dịch 1:
  Ứng dụng SP → AuthnRequest A → Keycloak IdP
  Ứng dụng SP ← Response A    ← Keycloak IdP

Giao dịch 2:
  Keycloak SP → AuthnRequest B → IdP doanh nghiệp
  Keycloak SP ← Response B    ← IdP doanh nghiệp
```

Request A và Request B có ID riêng. Audience, issuer, recipient và khóa tin cậy cũng thuộc hai kết nối khác nhau.

Keycloak không lấy Response B rồi gửi nguyên vẹn cho ứng dụng. Nó kiểm tra kết quả nguồn ngoài, xử lý người dùng trong realm và phát hành Response A theo cấu hình client.

Nếu ứng dụng dùng OIDC, giao dịch 1 sẽ là luồng OIDC tương ứng. Nội dung SAML nguồn ngoài vẫn không phải access token OIDC của ứng dụng.

## 12. Assertion hết hạn không đồng nghĩa phiên ứng dụng hết hạn

Assertion được dùng để hoàn tất giao dịch đăng nhập trong một cửa sổ thời gian. Sau khi SP chấp nhận nó, SP thường tạo phiên riêng với chính sách vòng đời của ứng dụng.

Vì vậy:

```text
Assertion không còn được phép dùng để đăng nhập lại sau 03:05 UTC
≠
Phiên ứng dụng chắc chắn tự kết thúc lúc 03:05 UTC
```

Các thuộc tính liên quan đến phiên, chính sách của SP, phiên Keycloak và tích hợp logout cần được xem riêng. Đổi mật khẩu hoặc khóa tài khoản tại IdP cũng không tự sửa mọi phiên ứng dụng đã tồn tại.

Nếu có yêu cầu thu hồi truy cập nhanh, phải kiểm chứng toàn bộ chuỗi phiên và cơ chế logout/kiểm tra trạng thái thay vì chỉ rút ngắn thời gian hiệu lực assertion.

## 13. Đọc lỗi theo trường thay vì thay cấu hình ngẫu nhiên

| Triệu chứng | Vùng cần kiểm tra |
|---|---|
| Không nhận diện được client/SP | Issuer của AuthnRequest và SP Entity ID/Client ID |
| Bị từ chối ACS | ACS URL/index, binding và URL đã đăng ký |
| Invalid audience | Audience trong assertion so với Entity ID của SP |
| Invalid destination/recipient | URL công khai, proxy, ACS và endpoint thực tế |
| Không tìm thấy request tương ứng | InResponseTo, trạng thái đăng nhập, phiên trình duyệt, nhiều nút SP hoặc request hết hạn |
| Assertion hết hạn/chưa có hiệu lực | Đồng hồ, NotBefore, NotOnOrAfter, clock skew và độ trễ |
| Invalid signature | Khóa tin cậy, vị trí chữ ký, binding, thuật toán và thay đổi dữ liệu khi truyền |
| Đăng nhập thành công nhưng thiếu quyền | Attribute mapper, tên thuộc tính, số giá trị và chính sách SP |
| Đăng nhập lại không hỏi mật khẩu | Phiên SSO, ForceAuthn và hành vi của các nguồn tham gia |

Nếu response được POST qua trình duyệt nhưng SP không tìm thấy giao dịch, cũng cần xem cơ chế phiên/cookie và hành vi trình duyệt. Không giải quyết bằng cách bỏ kiểm tra InResponseTo hoặc mở nhận mọi response.

## 14. Ma trận kiểm chứng cho tích hợp

Bảng dưới mô tả các trường hợp nên thử trong môi trường kiểm thử; chưa phải kết quả đã chạy:

| Trường hợp | Kỳ vọng |
|---|---|
| Request và response hợp lệ | Tạo đúng phiên cho đúng người dùng |
| Response có Success nhưng chữ ký sai | Bị từ chối |
| Assertion ký hợp lệ nhưng audience là SP khác | Bị từ chối |
| Recipient hoặc Destination khác endpoint đã thỏa thuận | Bị từ chối theo profile/chính sách |
| InResponseTo không thuộc giao dịch đang chờ | Không được chấp nhận như một phản hồi SP-initiated hợp lệ |
| Assertion đã hết hạn | Bị từ chối |
| Dùng lại kết quả đã tiêu thụ ngoài chính sách | Không tạo thêm phiên trái phép |
| NameID/thuộc tính có ký tự Unicode | Giữ đúng ý nghĩa và giá trị |
| Thiếu thuộc tính mà SP bắt buộc | Lỗi rõ ràng, không cấp quyền mặc định rộng hơn |
| Xoay khóa ký theo kế hoạch | Các bên xác minh bằng đúng khóa trong thời gian chuyển tiếp |
| Response quay về nút SP khác | Trạng thái request và chống replay vẫn nhất quán |
| Logout sau đăng nhập | Hành vi phiên đúng hợp đồng, không suy từ việc assertion đã hết hạn |

IdP-initiated login không có cùng ngữ cảnh request đang chờ như SP-initiated login. Nếu cần hỗ trợ, phải cấu hình và kiểm thử riêng thay vì tắt kiểm tra tương quan cho mọi client.

## 15. Cách đọc một giao dịch SAML có hệ thống

Khi xem một bản ghi chẩn đoán, hãy trả lời lần lượt:

1. Ai là SP, ai là IdP trên kết nối này?
2. Request ID là gì và nó còn trong trạng thái chờ không?
3. Response phát hành bởi ai, gửi tới đâu và trả lời request nào?
4. Assertion được phát hành cho chủ thể nào, audience nào và cửa sổ thời gian nào?
5. Phần dữ liệu nào được ký và khóa nào được tin cậy?
6. Subject confirmation có khớp recipient và giao dịch không?
7. Thuộc tính nào được dùng để tạo tài khoản hoặc cấp quyền?
8. Sau khi chấp nhận assertion, hệ thống tạo phiên nào và thu hồi nó bằng cách nào?

Ba cấu trúc có trách nhiệm nối tiếp nhau: AuthnRequest mô tả yêu cầu, Response báo kết quả xử lý, Assertion đưa ra khẳng định có điều kiện. Một phiên đăng nhập chỉ nên hình thành khi các phần đó cùng khớp với hợp đồng tin cậy và ngữ cảnh giao dịch đã được thiết lập.