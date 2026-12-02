# HTTP-Redirect, HTTP-POST và bindings được hỗ trợ

Trong SAML, việc biết nội dung của AuthnRequest hoặc Assertion chưa đủ để triển khai đăng nhập. Hai bên còn phải thống nhất **binding**: thông điệp được đóng gói, chuyển qua HTTP và ký theo cách nào.

Một tích hợp có thể gửi yêu cầu đăng nhập bằng HTTP-Redirect rồi nhận kết quả bằng HTTP-POST. Đây là cách kết hợp bình thường, không phải cấu hình mâu thuẫn. Ngược lại, nếu bên nhận giải mã một thông điệp theo sai binding, hệ thống có thể lỗi ngay trước khi kiểm tra danh tính.

Bài học giải thích các binding thường gặp, cách đọc chúng trong metadata và thông điệp, cùng cách xác nhận khả năng tương thích khi Keycloak đóng vai IdP hoặc SP. Nội dung áp dụng chung cho các ứng dụng SAML, không phụ thuộc ngôn ngữ hay framework.

## 1. Binding khác với protocol và profile như thế nào?

Có thể tách ba lớp để tránh nhầm lẫn:

| Lớp | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Protocol | Thông điệp nói gì? | AuthnRequest, Response, LogoutRequest |
| Binding | Thông điệp được chuyển bằng cơ chế nào? | HTTP-Redirect, HTTP-POST, HTTP-Artifact |
| Profile | Các thành phần được kết hợp thành một trường hợp sử dụng ra sao? | Web Browser SSO |

Binding không tự quyết định mọi yêu cầu an toàn. Cùng là HTTP-POST nhưng một thông điệp không được xác minh chữ ký, Audience hoặc thời hạn vẫn không trở thành hợp lệ chỉ vì nó được POST đến đúng endpoint.

Tương tự, chuẩn SAML định nghĩa một binding không có nghĩa mọi sản phẩm hỗ trợ binding đó cho mọi thông điệp và mọi vai trò. Khả năng của Keycloak phải được xác nhận theo phiên bản, cấu hình và đối tác thực tế.

## 2. HTTP-Redirect: chuyển thông điệp qua URL

HTTP-Redirect binding thường được dùng cho AuthnRequest và một số thông điệp đăng xuất trong luồng qua trình duyệt.

Ví dụ khái niệm:

```http
HTTP/1.1 302 Found
Location: https://sso.example.org/realms/workforce/protocol/saml?SAMLRequest=ENCODED_MESSAGE&RelayState=OPAQUE_STATE&SigAlg=ENCODED_ALGORITHM&Signature=ENCODED_SIGNATURE
```

Trình duyệt nhận chuyển hướng rồi gửi GET đến endpoint IdP. Thông điệp SAML nằm trong query string, không nằm trong body của request GET.

### 2.1. Chuỗi đóng gói thông điệp

Với cách mã hóa thông dụng được định nghĩa cho HTTP-Redirect binding, một AuthnRequest đi qua chuỗi sau:

```text
XML của thông điệp
  → nén DEFLATE theo định dạng mà binding quy định
  → Base64
  → mã hóa cho tham số URL
  → tham số SAMLRequest
```

Điểm dễ sai là DEFLATE của binding này không đồng nghĩa với việc tùy ý dùng mọi định dạng có tên “zlib” hoặc “gzip”. Thư viện phải sử dụng đúng định dạng mà SAML HTTP-Redirect yêu cầu.

Các tham số thường gặp:

| Tham số | Vai trò |
|---|---|
| `SAMLRequest` | Mang thông điệp yêu cầu đã được mã hóa |
| `SAMLResponse` | Mang thông điệp phản hồi nếu trường hợp sử dụng và binding cho phép |
| `RelayState` | Mang ngữ cảnh cần duy trì giữa các bước |
| `SigAlg` | Nhận diện thuật toán khi dùng chữ ký query theo binding |
| `Signature` | Chữ ký của chuỗi tham số theo quy tắc binding |

Không suy ra rằng vì binding định nghĩa cả `SAMLRequest` và `SAMLResponse` nên mọi loại response trong mọi profile đều nên được gửi bằng Redirect. Phải tuân theo profile và khả năng hai phía; trong Web Browser SSO phổ biến, phản hồi chứa assertion thường được chuyển bằng POST hoặc một cơ chế phù hợp khác như Artifact.

### 2.2. Chữ ký của Redirect binding

Chữ ký query của HTTP-Redirect binding khác với chữ ký XML nằm bên trong tài liệu.

Về mặt khái niệm, dữ liệu được ký gồm các tham số có mặt theo thứ tự quy định:

```text
SAMLRequest=<giá trị đã mã hóa>
&RelayState=<giá trị đã mã hóa, nếu có>
&SigAlg=<giá trị đã mã hóa>
```

Nếu thông điệp là response thì thành phần tương ứng dùng `SAMLResponse`. Giá trị `Signature` được tạo từ chuỗi cần ký rồi đưa vào URL theo quy tắc binding.

Điều này dẫn đến những yêu cầu thực tế:

- Không giải mã rồi tự mã hóa lại query theo cách khác trước khi xác minh.
- Không thay đổi thứ tự hoặc biểu diễn những phần tham gia chuỗi ký.
- Không coi một chữ ký XML bất kỳ là vật thay thế tự động cho chữ ký query mà bên nhận yêu cầu.
- Phải xác minh bằng khóa tin cậy của đối tác và thuật toán được chính sách cho phép.

Proxy hoặc công cụ trung gian sửa query có thể làm chữ ký không còn hợp lệ dù nội dung XML sau giải mã nhìn vẫn giống nhau.

### 2.3. Giới hạn và rủi ro vận hành

URL có giới hạn thực tế ở trình duyệt, proxy, WAF và máy chủ. Không có một mức độ dài chung được mọi thành phần bảo đảm.

Thông điệp lớn hoặc RelayState dài có thể gây lỗi URL quá dài, bị cắt tham số hoặc bị chặn. Không giải quyết vấn đề bằng cách bỏ chữ ký hay bỏ các kiểm tra nhận diện đối tác.

Query string cũng có thể xuất hiện trong access log, công cụ giám sát hoặc lịch sử duyệt. Cần tránh ghi toàn bộ tham số SAML và không đặt dữ liệu nhạy cảm không cần thiết vào RelayState.

## 3. HTTP-POST: chuyển thông điệp trong form body

HTTP-POST binding thường được dùng để chuyển SAML Response từ IdP đến ACS của SP. Nó cũng có thể được dùng cho AuthnRequest nếu hai bên hỗ trợ và thống nhất.

IdP thường trả về một trang HTML có form tự gửi:

```html
<form method="post" action="https://expense.example.org/saml/acs">
  <input type="hidden" name="SAMLResponse" value="BASE64_ENCODED_XML">
  <input type="hidden" name="RelayState" value="OPAQUE_STATE">
  <button type="submit">Tiếp tục</button>
</form>
```

Trong triển khai thực tế, form thường được tự động submit. Nút trong ví dụ giúp mô tả cơ chế và có thể phục vụ trường hợp cần tương tác; đây không phải một trang đăng nhập hoàn chỉnh.

### 3.1. Chuỗi đóng gói thông điệp

Đối với HTTP-POST binding thông thường:

```text
XML của thông điệp
  → Base64
  → giá trị trường form SAMLRequest hoặc SAMLResponse
  → gửi POST đến endpoint tương ứng
```

**Không áp dụng bước DEFLATE của Redirect binding cho POST binding thông thường.** Nếu một công cụ luôn thử giải nén mọi SAMLResponse, nó có thể báo lỗi với một thông điệp POST hoàn toàn đúng.

Body thường được gửi dưới dạng form. Ứng dụng phải dùng bộ xử lý phù hợp để đọc form và xác minh thông điệp SAML, không xử lý như một JSON API tùy ý.

### 3.2. Chữ ký XML trong POST binding

Trong các triển khai POST phổ biến, chữ ký SAML được biểu diễn bằng XML Signature trong Response, Assertion hoặc thông điệp tương ứng, theo chính sách tích hợp.

Cần xác định rõ:

- SP yêu cầu ký Response, Assertion hay một tổ hợp cụ thể.
- IdP đang ký thành phần nào.
- SP xác minh đúng thành phần mà nó thực sự sử dụng để xác thực người dùng.
- Khóa, thuật toán và các điều kiện chấp nhận có khớp hai phía không.

Không đủ để chỉ thấy một phần tử `Signature` trong XML rồi kết luận an toàn. Nên sử dụng thư viện SAML được duy trì và cấu hình xác minh đúng, thay vì tự viết bộ xác minh XML hoặc tự chọn một Assertion chưa được ràng buộc với chữ ký đã kiểm tra.

`SigAlg` và `Signature` của query Redirect không phải các trường mà POST binding thông thường mặc định sử dụng theo cùng cách. Các cơ chế khác có tên tương tự hoặc các biến thể như SimpleSign không được xem là tương đương nếu chưa có thỏa thuận và hỗ trợ rõ ràng.

### 3.3. POST không làm thông điệp trở thành bí mật với trình duyệt

SAML Response đi qua trình duyệt vẫn có thể được người đang vận hành trình duyệt hoặc công cụ phát triển quan sát. Trường HTML `hidden` chỉ ẩn khỏi giao diện thông thường, không phải mã hóa.

HTTPS bảo vệ đường truyền. Chữ ký bảo vệ tính toàn vẹn và nguồn gốc theo mô hình tin cậy. Mã hóa assertion, nếu được sử dụng, phục vụ một mục tiêu khác. Không dùng các khái niệm đó thay thế cho nhau.

POST cũng có giới hạn body, giới hạn form và kiểm soát WAF. Base64 làm tăng kích thước so với dữ liệu nhị phân ban đầu, nên việc chuyển khỏi URL không có nghĩa kích thước không còn cần quan tâm.

## 4. So sánh Redirect và POST

| Khía cạnh | HTTP-Redirect | HTTP-POST thông thường |
|---|---|---|
| Nơi mang thông điệp | Query string của URL | Trường form trong body |
| Cách trình duyệt chuyển | Theo chuyển hướng và gửi GET | Gửi form POST |
| Đóng gói phổ biến | DEFLATE, Base64, URL encoding | Base64 XML trong form |
| Chữ ký thường cần đọc | Chữ ký query theo binding | XML Signature theo chính sách SAML |
| Cách dùng phổ biến | AuthnRequest, một số thông điệp logout | SAML Response đến ACS; có thể dùng cho request |
| Giới hạn nổi bật | Chiều dài URL và biến đổi query | Kích thước body, form và chính sách endpoint |
| Nguy cơ dữ liệu xuất hiện trong log | Query dễ bị access log ghi lại | Body vẫn có thể bị hệ thống ghi lại nếu cấu hình như vậy |
| Khả năng giữ bí mật với trình duyệt | Không tự có | Không tự có |

Lựa chọn binding phải dựa trên profile, metadata, khả năng đối tác và chính sách an ninh. Không chọn chỉ dựa trên cảm giác rằng GET “nhẹ hơn” hoặc POST “tự an toàn hơn”.

## 5. Request và response có thể dùng binding khác nhau

Một cấu hình rất thường gặp:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Ứng dụng SP
    participant K as Keycloak IdP
    B->>S: Yêu cầu đăng nhập
    S-->>B: Redirect chứa SAMLRequest
    B->>K: GET tới SSO endpoint
    K->>K: Xử lý AuthnRequest và xác thực
    K-->>B: HTML form chứa SAMLResponse
    B->>S: POST tới ACS
    S->>S: Xác minh response/assertion
    S-->>B: Phiên ứng dụng
```

AuthnRequest có thể yêu cầu response binding bằng thuộc tính `ProtocolBinding`:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_binding-example-001"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://expense.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>urn:example:expense:prod</saml:Issuer>
</samlp:AuthnRequest>
```

Ví dụ đã lược bỏ chữ ký. Nếu chính sách yêu cầu ký request, phải thực hiện theo đúng binding thực sự dùng để gửi.

`ProtocolBinding` trong ví dụ chỉ binding mong muốn cho response. Nó không có nghĩa chính AuthnRequest này phải được gửi bằng POST.

IdP vẫn cần kiểm tra ACS và lựa chọn binding dựa trên cấu hình tin cậy. Không chấp nhận một đích gửi tùy ý chỉ vì nó xuất hiện trong AuthnRequest.

## 6. Đọc binding trong metadata

Metadata công bố endpoint cùng binding tương ứng. Ví dụ một IdP công bố hai cách nhận yêu cầu tại cùng URL:

```xml
<md:SingleSignOnService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
    Location="https://sso.example.org/realms/workforce/protocol/saml" />

<md:SingleSignOnService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
    Location="https://sso.example.org/realms/workforce/protocol/saml" />
```

Cùng URL không có nghĩa cùng phương thức HTTP hoặc cùng chuỗi giải mã. Bộ xử lý phải phân biệt theo request và binding.

SP có thể công bố ACS nhận POST:

```xml
<md:AssertionConsumerService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
    Location="https://expense.example.org/saml/acs"
    index="0"
    isDefault="true" />
```

Khi metadata chứa nhiều endpoint:

- Không chỉ sao chép endpoint đầu tiên mà bỏ qua thuộc tính `Binding`.
- Kiểm tra lựa chọn theo `index`, mặc định và cấu hình sản phẩm.
- Phân biệt `SingleSignOnService`, `AssertionConsumerService` và `SingleLogoutService`.
- Không lấy binding logout làm bằng chứng rằng login hỗ trợ cùng tổ hợp.

Các đoạn trên chỉ là phần tử minh họa, không phải tài liệu metadata đầy đủ để import.

## 7. Xác nhận binding được hỗ trợ trong Keycloak

HTTP-Redirect và HTTP-POST là các binding nền tảng thường gặp trong tích hợp SAML của Keycloak. Tuy nhiên, vẫn phải xác nhận từng chiều thông điệp và từng vai trò.

Một ma trận tương thích nên có dạng:

| Trường hợp sử dụng | Vai trò Keycloak | Nội dung phải xác nhận |
|---|---|---|
| Ứng dụng gửi AuthnRequest | IdP | Binding nhận được công bố, yêu cầu chữ ký và endpoint |
| Keycloak trả kết quả cho ứng dụng | IdP | Binding response, ACS hợp lệ, chính sách ký hoặc mã hóa |
| Keycloak gửi request đến IdP ngoài | SP trong broker | Binding mà IdP ngoài nhận và cấu hình request của broker |
| IdP ngoài trả kết quả cho Keycloak | SP trong broker | Binding response được broker nhận và ACS đã đăng ký |
| Single Logout | IdP hoặc SP tùy quan hệ | Binding và endpoint logout được hỗ trợ riêng |
| Artifact hoặc profile đặc biệt | Tùy quan hệ | Hỗ trợ đúng phiên bản, vai trò, endpoint và đối tác |

Khi chưa biết phiên bản triển khai, không thể coi đây là danh mục tính năng đã được chứng nhận cho một máy chủ cụ thể. Cần dùng metadata được hệ thống thực tế công bố, tài liệu đúng phiên bản và phép thử tương thích.

### 7.1. Cấu hình client khi Keycloak là IdP

Trong client SAML, các tùy chọn có thể liên quan đến binding, processing URL, ACS theo binding và chính sách chữ ký.

Nếu giao diện có tùy chọn như **Force POST Binding**, cần đọc đúng tác động của nó trong phiên bản đang sử dụng. Không suy ra rằng một tùy chọn ép POST sẽ biến mọi request, response và thông điệp logout của cả hai bên thành POST.

Sau thay đổi cấu hình, kiểm tra request và response thực tế. Giá trị được hiển thị trên giao diện chưa đủ chứng minh phía ứng dụng đã sử dụng cùng lựa chọn.

### 7.2. Cấu hình broker khi Keycloak là SP

Keycloak cần gửi request theo binding mà IdP bên ngoài hỗ trợ, đồng thời cung cấp ACS và response binding mà nó có thể tiếp nhận trong quan hệ đó.

Các tùy chọn về request binding và response binding có thể là những cấu hình khác nhau. Không sao chép máy móc một tùy chọn từ client SAML sang identity provider SAML vì vai trò đã đổi.

Đổi binding cần phối hợp hai phía, nhất là khi chính sách chữ ký hoặc endpoint nhận cũng thay đổi.

## 8. HTTP-Artifact và các cơ chế khác

### 8.1. Artifact chuyển tham chiếu thay vì toàn bộ assertion qua trình duyệt

Với HTTP-Artifact, trình duyệt mang một giá trị tham chiếu, thường ở tham số `SAMLart`, thay vì mang toàn bộ nội dung assertion như trong POST thông thường.

Một mô hình đơn giản:

```text
IdP tạo kết quả xác thực và artifact
  → trình duyệt chuyển artifact đến SP
  → SP gọi dịch vụ phân giải artifact qua kênh phía máy chủ
  → SP nhận và xác minh thông điệp SAML tương ứng
```

Cơ chế này tạo thêm một đường giao tiếp phía máy chủ. Việc trình duyệt mở được trang đăng nhập không chứng minh SP có thể kết nối đến Artifact Resolution Service.

Những yếu tố cần đánh giá gồm:

- Endpoint phân giải được công bố trong metadata.
- Xác thực và bảo vệ thông điệp phân giải theo chính sách.
- HTTPS, DNS và firewall giữa các máy chủ.
- Thời hạn, chống sử dụng lại và liên kết artifact đúng đối tác.
- Timeout, retry và tác động khi dịch vụ phân giải không sẵn sàng.

Artifact vẫn là dữ liệu nhạy cảm có thể tham gia luồng xác thực; không coi nó vô hại chỉ vì nó ngắn và không chứa XML dễ đọc.

Khả năng dùng Artifact trong Keycloak phải được xác nhận theo phiên bản và vai trò cụ thể, cùng hỗ trợ của SP hoặc IdP đối tác. Không bật một chế độ chỉ vì giao diện có tên tương tự mà chưa kiểm tra toàn bộ luồng.

### 8.2. SOAP và PAOS không phải lựa chọn thay thế tùy ý cho trình duyệt

SAML có các binding hoặc profile dùng SOAP, PAOS và những cơ chế khác. SOAP có thể xuất hiện trong một đường trao đổi phía máy chủ như phân giải artifact; PAOS gắn với những trường hợp client đặc biệt.

Sự xuất hiện của một thành phần SOAP trong hệ thống không chứng minh Keycloak hỗ trợ mọi thao tác SAML qua SOAP. Tương tự, một ứng dụng web thông thường không tự trở thành client cho một profile đặc biệt chỉ bằng cách đổi URL.

Cần kiểm tra riêng:

- Profile định dùng.
- Vai trò của từng bên.
- Loại thông điệp.
- Binding và endpoint được sản phẩm hỗ trợ.
- Cơ chế xác thực, chữ ký và xử lý lỗi của đường trao đổi đó.

Đối với tích hợp Web Browser SSO thông thường, hãy bắt đầu từ tổ hợp được hai bên công bố và kiểm thử rõ ràng. Không suy rộng một danh sách binding của chuẩn thành một danh sách khả năng của phiên bản Keycloak đang vận hành.

## 9. RelayState phải được quản lý như trạng thái của luồng

`RelayState` thường giúp SP nhớ người dùng đang muốn quay lại tài nguyên nào hoặc liên hệ response với ngữ cảnh ứng dụng.

Một cách thiết kế phù hợp là dùng một mã tham chiếu ngắn, khó đoán, gắn với trạng thái được lưu an toàn phía ứng dụng và có thời hạn. Không đưa toàn bộ hồ sơ người dùng hoặc một URL dài tùy ý vào giá trị này.

Chuẩn binding đặt giới hạn cho RelayState; giới hạn 80 byte cần được xem xét trong thiết kế tương thích, kể cả khi một số sản phẩm thực tế chấp nhận giá trị dài hơn.

Các lưu ý quan trọng:

- Với chữ ký query Redirect, RelayState có mặt phải được đưa vào chuỗi ký theo quy tắc binding.
- Trong POST thông thường, chữ ký XML không tự bảo vệ một trường RelayState nằm ngoài XML.
- Ứng dụng phải bảo vệ và kiểm tra trạng thái theo thiết kế, không tin mọi giá trị được trả về.
- Nếu RelayState ảnh hưởng URL sau đăng nhập, chỉ cho phép những đích phù hợp chính sách.
- Không dùng RelayState thay thế các kiểm tra request correlation, Audience hoặc Destination.

Phản hồi có RelayState đúng không có nghĩa assertion hợp lệ; ngược lại, assertion hợp lệ không cho phép ứng dụng chuyển hướng đến mọi đích mà RelayState đề xuất.

## 10. Mạng, proxy và trình duyệt có thể làm khác biệt binding

### 10.1. Với Redirect

Cần kiểm tra proxy và WAF có:

- Cho phép chiều dài query cần thiết.
- Giữ nguyên những thành phần tham gia xác minh chữ ký.
- Không làm mất tham số khi chuyển hướng.
- Không ghi dữ liệu SAML vào log ngoài chủ đích.

Các lỗi double encoding, đổi biểu diễn khoảng trắng hoặc tự dựng lại query thường khó nhận ra nếu chỉ xem XML sau giải mã.

### 10.2. Với POST

Cần kiểm tra:

- ACS nhận đúng method và kiểu form.
- Giới hạn body đủ cho thông điệp đã đo.
- WAF không chặn nội dung SAML hợp lệ vì cấu hình chưa phù hợp.
- Proxy không chuyển POST sang một đường dẫn khác làm mất body.
- Cơ chế bảo vệ ứng dụng cho phép bộ xử lý SAML tiếp nhận đúng thông điệp đã được xác minh.

Không tắt toàn bộ CSRF hoặc WAF để sửa một endpoint. Cần áp dụng cấu hình được thư viện và sản phẩm hỗ trợ cho đúng luồng SAML, với phạm vi phù hợp.

### 10.3. Cross-site POST không đồng nghĩa một lời gọi JavaScript CORS

Trình duyệt có thể gửi một form SAML đến website khác trong luồng điều hướng. Đây không tự đồng nghĩa một đoạn JavaScript cần đọc response cross-origin.

Vì vậy, thêm CORS tùy tiện thường không giải quyết đúng nguyên nhân SAML form bị lỗi. Cần xem request thật, trạng thái HTTP, cookie phiên và cấu hình bộ xử lý.

Chính sách cookie, bao gồm SameSite, có thể ảnh hưởng việc duy trì trạng thái qua luồng cross-site. Cách xử lý phải phù hợp thư viện và kiến trúc phiên; không mặc định hạ toàn bộ chính sách cookie như một giải pháp chung.

## 11. Giải mã để chẩn đoán không phải xác minh để đăng nhập

Trong môi trường thử, có thể đọc thông điệp để đối chiếu Issuer, Destination, ACS và binding. Cần phân biệt hai thao tác:

- **Giải mã vận chuyển:** chuyển query hoặc form về XML có thể đọc.
- **Xác minh an toàn:** kiểm tra chữ ký, khóa, thời hạn, định danh đối tác, liên hệ request và chống phát lại.

Một công cụ hiển thị XML đẹp không chứng minh thông điệp hợp lệ.

Mô hình giải mã khái niệm:

```text
Redirect:
  lấy đúng giá trị query
  → xử lý URL encoding ở lớp phù hợp, không lặp tùy ý
  → Base64 decode
  → giải nén đúng định dạng Redirect
  → đọc XML với công cụ an toàn

POST:
  đọc form đúng cách
  → Base64 decode trường SAMLRequest hoặc SAMLResponse
  → đọc XML với công cụ an toàn
```

Nếu thư viện HTTP đã giải mã form hoặc query, không tự động giải mã URL thêm một lần mà chưa hiểu dữ liệu đang ở lớp nào.

Công cụ đọc XML và giải nén cũng cần giới hạn kích thước và cấu hình xử lý dữ liệu an toàn. Không đưa dữ liệu SAML thật lên website giải mã công khai không được phê duyệt; response có thể chứa thông tin cá nhân và dữ liệu xác thực còn hiệu lực.

## 12. Quy trình kiểm thử tương thích binding

### Bước 1: Ghi nhận môi trường và phiên bản

Xác định Keycloak đang là IdP hay SP, sản phẩm đối tác, phiên bản và profile sử dụng. Không chỉ ghi “SAML 2.0” vì thông tin đó chưa chỉ ra tổ hợp binding được hỗ trợ.

### Bước 2: Đối chiếu metadata

Đọc binding của SSO endpoint, ACS và logout endpoint theo tính năng cần dùng. Xác nhận metadata đến từ đúng môi trường và đúng nguồn tin cậy.

### Bước 3: Chốt một tổ hợp rõ ràng

Ví dụ:

```text
Request:
  SP → Keycloak IdP
  HTTP-Redirect
  AuthnRequest phải được ký theo chính sách

Response:
  Keycloak IdP → SP ACS
  HTTP-POST
  Ký Response/Assertion theo thỏa thuận cụ thể
```

Việc ký thành phần nào phải được mô tả rõ, không chỉ ghi chung “bật SAML signature”.

### Bước 4: Quan sát luồng thật

Kiểm tra method, endpoint, tham số, binding và thông điệp bằng dữ liệu thử. Xác nhận `ProtocolBinding`, metadata và response thực tế không mâu thuẫn.

### Bước 5: Kiểm tra lỗi có chủ đích

Thử những trường hợp được phép trong môi trường thử:

- Request đi đến endpoint không hỗ trợ method tương ứng.
- Thông điệp sai chuỗi mã hóa.
- Chữ ký sai hoặc thiếu theo chính sách.
- ACS ngoài danh sách cho phép.
- Thông điệp vượt giới hạn kích thước đã định.
- Request bị proxy thay đổi query.

Nếu sửa một thông điệp đã ký, cần biết lỗi là do chữ ký hay do điều kiện khác. Không coi một lần từ chối chung là bằng chứng mọi kiểm tra đều đã được thực hiện độc lập.

### Bước 6: Kiểm tra vận hành

Xác minh timeout, giới hạn body hoặc URL, log đã che dữ liệu và hành vi khi node hoặc proxy thay đổi. Nếu sử dụng Artifact, thêm kiểm tra kết nối phía máy chủ và chống sử dụng lại theo thiết kế.

## 13. Đọc lỗi theo binding

| Hiện tượng | Hướng kiểm tra |
|---|---|
| `SAMLRequest` không giải mã được sau Redirect | URL encoding, Base64 và định dạng DEFLATE |
| Giải nén SAMLResponse POST thất bại | Có đang áp dụng nhầm bước giải nén của Redirect không? |
| Chữ ký Redirect sai nhưng XML đọc được | Chuỗi query được ký, encoding, thứ tự thành phần và thay đổi qua proxy |
| Chữ ký POST sai | Thành phần XML được ký, khóa tin cậy, thuật toán và xử lý XML |
| Lỗi URL quá dài | Kích thước request, RelayState và giới hạn các thành phần trung gian |
| ACS báo 405 hoặc không có form field | Method, binding, endpoint và middleware |
| SSO request thành công nhưng response không đến đúng nơi | ProtocolBinding, ACS và lựa chọn endpoint phía IdP |
| Lỗi chỉ ở bước logout | Binding và endpoint logout, tách khỏi cấu hình login |
| Artifact đến được nhưng không đăng nhập | Kênh phân giải phía máy chủ, endpoint, xác thực và thời hạn |
| Thêm CORS nhưng vẫn vòng lặp | Kiểm tra form navigation, cookie, trạng thái và lỗi SAML thực tế |

Khi xử lý sự cố, sửa đúng lớp có lỗi. Không bỏ kiểm tra chữ ký, Audience hoặc Destination để bù cho một lỗi vận chuyển hoặc cấu hình proxy.

## 14. Bài tập thiết kế

Một SP gửi AuthnRequest bằng HTTP-Redirect đến Keycloak. Trong request, `ProtocolBinding` yêu cầu HTTP-POST. ACS chỉ nhận form POST. Proxy của SP đang chuyển mọi request từ `/saml/acs` sang `/saml/acs/`, còn một công cụ chẩn đoán tự động giải nén mọi trường SAMLResponse. Hệ thống báo lỗi sau khi người dùng xác thực thành công tại Keycloak.

Hãy thực hiện:

1. Giải thích vì sao request dùng Redirect và response dùng POST là một cấu hình hợp lệ.
2. Nêu chuỗi giải mã đúng cho từng chiều.
3. Phân biệt chữ ký query của request với chữ ký XML của response/assertion.
4. Chỉ ra hai vấn đề trong proxy và công cụ chẩn đoán cần kiểm tra.
5. Liệt kê giá trị phải đối chiếu trong metadata và AuthnRequest.
6. Thiết kế một kiểm thử xác nhận ACS chỉ nhận response đúng đích, đúng binding và đúng chính sách.
7. Nêu những điều phải xác minh thêm nếu chuyển sang Artifact.

Một thiết kế đạt yêu cầu phải thống nhất được cách vận chuyển, đích nhận và cơ chế xác minh ở từng chiều. Việc trình duyệt đã đi qua trang đăng nhập mới chỉ chứng minh một phần của luồng; SP chỉ được tạo phiên sau khi thông điệp cuối cùng được xử lý và xác minh đúng.