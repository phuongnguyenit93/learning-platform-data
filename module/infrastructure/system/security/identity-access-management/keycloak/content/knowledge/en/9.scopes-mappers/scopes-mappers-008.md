# Audience mapper và ràng buộc API nhận token

Một access token có chữ ký hợp lệ chưa chắc được phép sử dụng tại API đang nhận nó. Token có thể được phát hành bởi đúng Keycloak, cho đúng người dùng, nhưng chỉ dành cho một dịch vụ khác.

Claim `aud` biểu diễn audience, tức đối tượng nhận token. Audience mapper trong Keycloak giúp đưa thông tin này vào token theo thiết kế. API phải xác minh audience cùng những điều kiện còn lại để tránh chấp nhận một token ngoài phạm vi sử dụng của nó.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt audience, issuer, client yêu cầu token và role của chủ thể.
- Chọn Audience mapper hoặc Audience Resolve mapper theo cách cấp quyền của hệ thống.
- Cấu hình audience rõ ràng cho người dùng và service account.
- Thiết kế API chỉ chấp nhận những token dành cho nó.
- Kiểm tra token sai audience, token nhiều audience, claim thiếu hoặc sai kiểu.
- Đánh giá audience trong kiến trúc gateway, nhiều API và nhiều tenant.

Bài học tập trung vào access token OIDC/OAuth dạng JWT trong Keycloak, không phụ thuộc ngôn ngữ hay framework. Với introspection hoặc các dạng token khác, nguyên tắc đối tượng nhận vẫn cần được áp dụng qua hợp đồng xác minh tương ứng.

## 2. Bốn câu hỏi mà token phải trả lời riêng

| Câu hỏi | Dữ liệu hoặc điều kiện liên quan |
|---|---|
| Ai phát hành token? | `iss` cùng cấu hình khóa và nguồn tin cậy |
| Token biểu diễn chủ thể nào? | `sub` và ngữ cảnh danh tính đã thỏa thuận |
| Client nào liên quan đến yêu cầu token? | `azp` trong token Keycloak theo ngữ cảnh, hoặc dữ liệu giao thức tương ứng |
| API nào được phép nhận token? | `aud` |
| Chủ thể được làm gì? | Role, scope, permission và chính sách tài nguyên |

Các câu hỏi không thay thế nhau. Đúng issuer không tự có nghĩa đúng API; đúng audience không tự có nghĩa đủ quyền; có role không tự có nghĩa token dành cho API đó.

Ví dụ:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "azp": "employee-portal",
  "aud": ["orders-api"],
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Diễn giải theo hợp đồng ví dụ:

- Keycloak trong realm `company` phát hành token.
- Chủ thể là người dùng được biểu diễn bằng `sub` trong issuer đó.
- `employee-portal` là client liên quan đến việc yêu cầu token.
- `orders-api` là API đích được nêu trong audience.
- `order-reader` là một quyền hành động cần được API diễn giải cùng điều kiện dữ liệu.

Payload trên chỉ minh họa cấu trúc, không phải một token có thể sử dụng.

## 3. Nguy cơ khi chỉ kiểm tra chữ ký

Giả sử tổ chức có `orders-api` và `billing-api`, cùng tin Keycloak của realm `company`.

```text
Token T dành cho orders-api
  -> chữ ký hợp lệ của Keycloak
  -> còn thời hạn
  -> người dùng đã xác thực
```

Nếu `billing-api` chỉ kiểm tra chữ ký và thời hạn, nó có thể chấp nhận T dù token không dành cho mình. Rủi ro tăng khi token mang role không liên quan, mapper quá rộng hoặc API diễn giải một claim chung không đúng phạm vi.

Kiểm tra audience tạo thêm ràng buộc:

```text
billing-api nhận T
  -> aud không có billing-api
  -> từ chối theo hợp đồng xác minh
```

Không nên đợi đến bước kiểm tra nghiệp vụ mới phát hiện token dành cho dịch vụ khác. Audience là một phần của điều kiện chấp nhận token.

### Audience không loại bỏ mọi nguy cơ sử dụng lại token

Access token dạng bearer có thể được bên đang giữ nó sử dụng tại audience hợp lệ trong thời gian và điều kiện còn hiệu lực. Audience hạn chế đối tượng nhận, không tự ràng buộc token với một thiết bị hoặc một kết nối.

Bảo vệ token khỏi bị lộ, quản lý thời hạn và những cơ chế ràng buộc bên gửi nếu kiến trúc sử dụng vẫn là các vấn đề riêng.

## 4. Đặt tên audience như một hợp đồng

Trong Keycloak, audience có thể là client ID đại diện cho API hoặc một giá trị tùy chỉnh được thỏa thuận.

Ví dụ:

```text
orders-api
```

hoặc:

```text
urn:company:api:orders
```

Không bắt buộc audience phải là URL truy cập API. Điều quan trọng là issuer, client yêu cầu token và API cùng thống nhất ý nghĩa cùng cách so sánh.

### Quy tắc thực tế

- Audience cần nhận diện một đối tượng nhận có phạm vi tin cậy rõ ràng.
- API cấu hình giá trị mong đợi ở phía máy chủ.
- Không lấy expected audience trực tiếp từ tham số yêu cầu do người gọi tùy ý gửi.
- Không dùng so khớp chuỗi con hoặc wildcard tên miền cho audience.
- Nếu có nhiều tên tương đương trong thời gian chuyển đổi, liệt kê tập chấp nhận có chủ ý và có thời hạn.

Một URI trong `aud` là một định danh cần được so sánh theo hợp đồng, không phải lời yêu cầu API tự tải nội dung từ URI đó.

## 5. Audience mapper: thêm đối tượng nhận một cách rõ ràng

Audience mapper cho phép cấu hình audience cụ thể để đưa vào token khi mapper có hiệu lực. Cấu hình có thể chọn client audience hoặc custom audience theo khả năng của phiên bản.

Ví dụ một client scope dành cho truy cập đơn hàng:

```text
Client scope: orders-access
  mapper audience:
    orders-api
  role scope mappings:
    những role đơn hàng được cho phép theo thiết kế
  mapper role:
    cấu trúc quyền mà API cần
```

Khi scope được áp dụng đúng và mapper đưa audience vào access token, mục tiêu là:

```json
{
  "aud": ["orders-api"]
}
```

### Trích đoạn cấu hình minh họa

```json
{
  "name": "orders-api-audience",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-audience-mapper",
  "config": {
    "included.client.audience": "orders-api",
    "access.token.claim": "true",
    "id.token.claim": "false"
  }
}
```

Đây là một mapper minh họa, không phải toàn bộ representation của client hoặc client scope. Cần kiểm tra các trường được phiên bản hỗ trợ và đọc lại cấu hình hiệu lực sau áp dụng.

Nếu sử dụng custom audience, cấu hình trường dành cho giá trị tùy chỉnh theo mapper tương ứng thay vì giả định phải tạo một client có tên giống một URI audience.

### Mapper audience không tự cấp role

Thêm `orders-api` vào audience không cấp `order-reader` cho chủ thể. API vẫn phải kiểm tra quyền và phạm vi tài nguyên.

Với một hardcoded audience mapper, chủ thể có thể nhận audience đó khi mapper áp dụng mà không cần có client role tương ứng. Đây không nhất thiết là lỗi; nó đòi hỏi API giữ rõ kiểm tra quyền hành động sau kiểm tra audience.

## 6. Audience Resolve mapper: suy ra audience từ client role

Audience Resolve mapper hỗ trợ xác định audience dựa trên những client role được giải quyết trong ngữ cảnh cấp token theo cấu hình Keycloak.

Ý tưởng:

```text
Chủ thể có quyền phù hợp của orders-api
    -> client orders-api có thể được xác định là audience
```

Nếu chủ thể có role ở nhiều client và phạm vi đang cho phép chúng, kết quả có thể có nhiều audience. Role scope mappings, Full Scope Allowed và cấu hình mapper liên quan cần được kiểm tra cùng nhau.

### Ví dụ

```text
Role có hiệu lực:
  orders-api: order-reader
  reporting-api: report-reader

Phạm vi token:
  cho phép role orders-api
  không cho phép role reporting-api theo thiết kế

Mục tiêu audience được giải quyết:
  orders-api
```

Không suy từ danh sách role trực tiếp trong Admin Console rằng audience chắc chắn phải giống danh sách client đó. Role có thể được nhận qua group hoặc composite, và việc giải quyết trong ngữ cảnh token còn phụ thuộc phạm vi áp dụng.

### Điểm thuận tiện và điểm cần kiểm soát

Audience Resolve giảm việc khai báo audience cố định khi mô hình role đã phản ánh API cần truy cập. Nhưng nó cũng tạo phụ thuộc giữa thay đổi role và audience được phát.

Ví dụ thêm client role của `billing-api` vào một composite rộng có thể ảnh hưởng những audience được giải quyết ở các client đang dùng mapper này. Cần đánh giá cả quyền lẫn token đầu ra khi sửa đồ thị role.

Không coi Audience Resolve là cơ chế tự phát hiện tất cả API mà một ứng dụng sẽ gọi. Nó dựa vào mô hình cấu hình, không quan sát kiến trúc nghiệp vụ của ứng dụng.

## 7. Chọn mapper nào?

| Tình huống | Hướng phù hợp để xem xét |
|---|---|
| Client có một API đích đã xác định, không muốn audience phụ thuộc role | Audience mapper cụ thể |
| API có audience tùy chỉnh không dùng client ID | Audience mapper với custom audience |
| Hệ thống chủ động dùng client role để xác định các resource server liên quan | Audience Resolve mapper, kèm scope được giới hạn |
| Một token chỉ nên dành cho một ngữ cảnh nghiệp vụ nhỏ | Client scope và mapper audience riêng cho ngữ cảnh đó |
| Cần gọi nhiều API từ một token | Đánh giá rõ danh sách audience, quyền từng API và phạm vi ảnh hưởng |

Không có quy tắc bắt buộc chỉ được dùng một mapper trong mọi realm. Tuy nhiên, nhiều mapper cùng thêm audience có thể tạo tập đối tượng nhận rộng hơn dự kiến.

Khi rà soát, kiểm tra mapper ở client, cấu hình riêng tương ứng, default client scopes và optional client scopes đang áp dụng. Đừng chỉ xem mapper vừa tạo mà bỏ qua một scope dùng chung đã thêm audience khác.

## 8. Audience, default scope và optional scope

Một audience mapper trong default client scope có thể được áp dụng mà client không cần gửi riêng tên scope đó trong yêu cầu.

Một mapper trong optional client scope thường cần scope được yêu cầu và chấp nhận theo cấu hình OIDC tương ứng.

Ví dụ:

```text
employee-portal
  default scopes:
    profile-lite
  optional scopes:
    orders-access
    reports-access
```

Mục tiêu:

```text
scope=openid orders-access
  -> audience orders-api theo cấu hình

scope=openid reports-access
  -> audience reporting-api theo cấu hình
```

Kết quả thực tế còn phụ thuộc điều kiện áp dụng scope, role scope và những mapper khác. Không coi tên scope tự có ý nghĩa audience nếu chưa cấu hình mapper.

### Optional không phải bí mật

Client được phép yêu cầu một scope có thể biết và gửi tên scope đó. Không liên kết một scope có audience nhạy cảm chỉ vì giao diện thông thường không yêu cầu.

Quyền yêu cầu audience, quyền hành động và dữ liệu được phát cần được giới hạn bằng chính sách thực sự, không bằng việc giấu tên scope trong mã giao diện.

## 9. Cấu hình API kiểm tra audience

API phải có cấu hình tin cậy của chính nó, chẳng hạn:

```text
Issuer được tin:
  https://sso.example.internal/realms/company

Audience được chấp nhận:
  orders-api

Quyền đọc đơn hàng:
  resource_access.orders-api.roles chứa order-reader
```

Một trình tự khái quát:

```text
1. Nhận access token từ vị trí được hợp đồng API cho phép.
2. Xác minh token bằng khóa và thuật toán tin cậy.
3. Kiểm tra issuer, thời gian và loại token theo hồ sơ xác minh đã chọn.
4. Kiểm tra audience có chứa đúng đối tượng nhận của API.
5. Kiểm tra role/scope/permission cần thiết.
6. Kiểm tra tenant, quyền sở hữu và điều kiện của tài nguyên.
```

Các thư viện có thể thực hiện những kiểm tra này theo thứ tự và API khác nhau. Điều quan trọng là mọi điều kiện cần thiết được áp dụng trước khi cho phép thao tác nhạy cảm.

### Dạng chuỗi và dạng mảng

Claim `aud` có thể là một chuỗi hoặc một mảng chuỗi theo cấu trúc JWT được chấp nhận trong hợp đồng.

```json
{ "aud": "orders-api" }
```

```json
{ "aud": ["orders-api", "reporting-api"] }
```

Ứng dụng cần xử lý đúng những dạng được hỗ trợ. Không kiểm tra bằng cách tìm chuỗi con trong JSON hoặc nối mảng thành một chuỗi rồi dùng phép tìm kiếm.

Ví dụ `orders-api-test` không tự khớp `orders-api`. Thiếu `aud`, sai kiểu hoặc không có giá trị mong đợi phải được xử lý theo chính sách từ chối của API.

## 10. Giả mã xác minh đối tượng nhận

```text
function authorizeReadOrder(request, order):
    token = verifyAccessToken(
        request.bearerToken,
        trustedIssuer = COMPANY_ISSUER,
        expectedAudience = "orders-api"
    )

    if token is invalid:
        return DENY

    roles = token.resource_access["orders-api"].roles or emptySet
    if "order-reader" not in roles:
        return DENY

    if not membershipService.mayRead(token.subject, order.tenantId, order.id):
        return DENY

    return ALLOW
```

Hàm `verifyAccessToken` đại diện cho việc xác minh đầy đủ theo thư viện và hồ sơ token của hệ thống. Nó không chỉ giải mã base64 hoặc đọc payload.

Không sử dụng một khóa hoặc URL khóa được người gọi tùy ý chọn từ token để bỏ qua cấu hình issuer tin cậy. Cơ chế lấy khóa, chọn thuật toán và luân chuyển khóa phải nằm trong ranh giới tin cậy đã thiết kế.

Nếu API chấp nhận nhiều issuer hoặc audience, cấu hình thành các quan hệ tin cậy cụ thể. Không mở wildcard toàn bộ realm hoặc toàn bộ tên API để giảm số dòng cấu hình.

## 11. Vì sao azp không thay thế aud?

Trong token Keycloak thường gặp:

```json
{
  "azp": "employee-portal",
  "aud": ["orders-api"]
}
```

Hai giá trị trả lời hai câu hỏi khác nhau:

```text
azp: client nào liên quan đến việc yêu cầu token?
aud: đối tượng nào được phép nhận token?
```

Nếu `orders-api` chỉ kiểm tra `azp=employee-portal`, nó chưa xác nhận token đó được phát cho chính API. Cùng client có thể nhận token cho những ngữ cảnh hoặc API khác nhau.

Một API có thể bổ sung chính sách chỉ chấp nhận một tập client gọi nhất định khi có nhu cầu. Đó là điều kiện thêm, không phải lý do bỏ audience hoặc kiểm tra quyền.

Không coi `azp` là một role quản trị hoặc bằng chứng người dùng đã hoàn thành một mức MFA cụ thể.

## 12. ID token và access token có hợp đồng audience khác nhau

ID token phục vụ client OIDC nhận kết quả xác thực. Audience của nó thường gắn với client đó theo giao thức.

Access token phục vụ resource server/API theo kiến trúc ủy quyền. API cần xác minh theo hợp đồng access token, không chấp nhận ID token chỉ vì có chữ ký và một số claim giống nhau.

### Một thiết kế dễ gây nhầm

Nếu một thành phần vừa có client ID đăng nhập vừa dùng cùng chuỗi làm audience API, một phép kiểm tra `aud` đơn lẻ có thể chưa đủ phân biệt loại token mà API phải nhận.

Cần hồ sơ xác minh rõ ràng về loại token, issuer, audience và các điều kiện phù hợp với Keycloak cùng thư viện đang dùng. Không dựa vào một giá trị `typ` được phỏng đoán từ sản phẩm khác mà chưa kiểm tra token thực tế.

Mapper ví dụ trong bài đưa audience vào access token và không đưa vào ID token bằng các cờ minh họa. Thiết lập đó hỗ trợ hợp đồng rõ ràng nhưng không thay thế cấu hình xác minh ở ứng dụng.

## 13. Service account và audience API

Giả sử `stock-sync-service` dùng client credentials để gọi `orders-api`.

```text
Client xác thực:
  stock-sync-service

Chủ thể:
  service account tương ứng

Audience mục tiêu:
  orders-api

Quyền cần:
  orders-api: order-reader
```

Token minh họa có thể có:

```json
{
  "azp": "stock-sync-service",
  "aud": ["orders-api"],
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Client ID của dịch vụ gọi không tự là audience cần thiết cho API nhận. Cần cấu hình audience mapper hoặc cơ chế resolve phù hợp.

Cũng không nên thêm `orders-api` vào audience rồi bỏ qua service account roles. Token có đối tượng nhận đúng nhưng không có quyền đọc vẫn phải bị API từ chối.

Một lỗi thiếu audience không nên được sửa bằng cách tắt xác minh audience ở API. Hãy đối chiếu mapper, client scope, role scope và luồng cấp token của dịch vụ.

## 14. Một token cho nhiều API

Một token có thể có nhiều audience:

```json
{
  "aud": ["orders-api", "reporting-api"]
}
```

Điều đó làm cả hai API nằm trong tập đối tượng nhận được khai báo. Nó không tự cho mọi API trong hệ thống quyền nhận token và không làm các role của hai API có cùng ý nghĩa.

Cần đánh giá:

- Vì sao cùng một token phải dùng ở cả hai API.
- Token có mang dữ liệu hoặc quyền của API khác không cần thiết không.
- Nếu một bên giữ token bị xâm phạm, phạm vi sử dụng lại tại những audience còn lại là gì.
- Hai API có cùng thời hạn và nhu cầu thu hồi không.
- Có nên dùng token theo từng ngữ cảnh hoặc cơ chế ủy quyền khác được hỗ trợ không.

Không thêm tất cả API vào một audience mapper dùng chung chỉ để mọi lời gọi đều chạy. Cách đó làm mất phần lớn lợi ích của ràng buộc đối tượng nhận.

## 15. Gateway, API nội bộ và chuyển tiếp token

Một kiến trúc có thể có:

```text
Client -> API Gateway -> orders-api -> shipping-api
```

Cần xác định bên nào là đối tượng nhận token và tại đâu token được xác minh.

### Gateway không làm audience tự đổi

Nếu gateway chuyển nguyên token có `aud=orders-api` tới `shipping-api`, token không tự trở thành dành cho `shipping-api` chỉ vì được chuyển từ một thành phần nội bộ.

Các lựa chọn kiến trúc có thể gồm:

- Thiết kế một resource server logic với ranh giới tin cậy được định nghĩa rõ ràng.
- Phát token có tập audience được chủ động đánh giá.
- Sử dụng một cơ chế chuyển đổi hoặc ủy quyền token được hỗ trợ để nhận token cho API tiếp theo.
- Dùng danh tính dịch vụ riêng cho lời gọi nội bộ khi đúng với yêu cầu nghiệp vụ.

Mỗi lựa chọn có hệ quả về chủ thể, quyền và truy vết. Không tự sửa claim `aud` trong payload rồi coi token còn hợp lệ; nội dung đã ký không thể được thay đổi như một header định tuyến.

### Header do gateway thêm

Nếu API nội bộ tin header danh tính do gateway thêm, cần một thiết kế bảo vệ kênh và nguồn header, cùng cách chặn người gọi bên ngoài giả mạo. Audience mapper không tự xác thực mọi header chuyển tiếp.

Đừng bỏ kiểm tra token ở các API chỉ vì mạng được gọi là nội bộ mà chưa có hợp đồng tin cậy thay thế rõ ràng.

## 16. Audience trong hệ thống đa tenant

Audience xác định API nhận, không nhất thiết xác định tenant mà chủ thể được truy cập.

```json
{
  "aud": ["orders-api"],
  "tenant_ids": ["tenant-a"]
}
```

Token này có thể dành cho `orders-api`, nhưng không vì thế được đọc đơn hàng của tenant B. API còn phải kiểm tra membership có thẩm quyền và tenant của tài nguyên.

Nếu dùng realm riêng theo tenant, kiểm tra issuer đúng realm và quan hệ issuer-audience được phép. Hai realm có thể cùng phát audience `orders-api`, nhưng API không được tự tin mọi realm chỉ vì audience giống nhau.

Nếu chủ động dùng audience riêng theo tenant, cần quản lý số lượng, nguồn cấp và cách so sánh. Không để người gọi chọn audience mong đợi từ tenant parameter rồi vô tình hợp thức hóa token ngoài phạm vi.

## 17. Ma trận kiểm tra audience

Chuẩn bị hai API thử nghiệm và những token được cấp theo cấu hình có kiểm soát.

| Token hoặc tình huống | Kết quả tại orders-api |
|---|---|
| Đúng issuer, đúng audience, đủ quyền và phạm vi dữ liệu | Được phép theo nghiệp vụ |
| Đúng issuer, `aud=billing-api` | Từ chối |
| Có `order-reader` nhưng không có audience orders-api | Từ chối |
| Có audience orders-api nhưng không có `order-reader` | Từ chối thao tác yêu cầu role đó |
| Có audience orders-api nhưng issuer không tin cậy | Từ chối |
| Thiếu claim audience | Từ chối theo hợp đồng API |
| Audience là chuỗi đúng | Xử lý đúng nếu đây là dạng được hợp đồng chấp nhận |
| Audience là mảng có giá trị đúng | Xử lý đúng theo chính sách nhiều audience |
| Audience chứa tên gần giống `orders-api-test` | Không coi là khớp |
| Token sai loại, chẳng hạn ID token | Không chấp nhận như access token chỉ từ chữ ký/audience |
| Token đúng audience nhưng khác tenant tài nguyên | Từ chối tài nguyên ngoài phạm vi |
| Token cũ trước khi sửa mapper | Phân biệt payload cũ với cấu hình hiện tại |

Với Audience Resolve, thêm trường hợp thay đổi role qua group, composite và role scope. Với Audience mapper cụ thể, kiểm tra một người không có role nghiệp vụ để xác nhận API không coi audience là quyền hành động.

Không thử các biến thể bằng cách tự chỉnh payload JWT rồi bỏ qua xác minh chữ ký. Trong bộ kiểm tra, mỗi token dùng để đánh giá audience cần có trạng thái chữ ký và nguồn phát hành phù hợp với mục tiêu kiểm tra.

## 18. Chẩn đoán khi audience bị thiếu hoặc quá rộng

### Audience bị thiếu

Kiểm tra lần lượt:

1. Đang xem access token mới của đúng client và realm không?
2. Audience mapper có nằm trong cấu hình có hiệu lực không?
3. Nếu qua optional client scope, scope đó có được yêu cầu và chấp nhận không?
4. Mapper có đưa audience vào đúng loại đầu ra không?
5. Nếu dùng Audience Resolve, client role có được giải quyết đúng trong phạm vi token không?
6. Client ID hoặc custom audience đã cấu hình có khớp hợp đồng API không?
7. Có chế độ hoặc cơ chế phát token đặc thù cần cấu hình bổ sung không?

### Audience quá rộng

Tìm:

- Mapper audience trong default scopes ngoài dự kiến.
- Nhiều mapper cùng thêm đối tượng nhận.
- Audience Resolve đi cùng Full Scope Allowed hoặc composite role rộng.
- Optional scopes được ứng dụng yêu cầu nhiều hơn nhu cầu.
- Một client scope dùng chung vừa bị sửa.
- Token cũ được quan sát sau khi cấu hình đã thu hẹp.

Không sửa lỗi bằng cách cho API chấp nhận một tập audience rộng không có lý do. Hãy xác định mapper hoặc phạm vi đang tạo giá trị ngoài hợp đồng.

## 19. Thay đổi mapper và token đã phát hành

Sửa audience mapper không thay đổi nội dung JWT cũ. Token đã có `aud` rộng vẫn giữ payload đó trong thời gian còn hiệu lực hoặc trước khi cơ chế thu hồi phù hợp có tác dụng.

Một kế hoạch thu hẹp audience cần kiểm tra:

- Token mới có đúng tập đối tượng nhận không.
- API đã cấu hình audience mục tiêu chưa.
- Những client hoặc dịch vụ nào còn phụ thuộc giá trị cũ.
- Refresh và phiên cấp token theo cấu hình hiện tại.
- Token cũ còn được chấp nhận đến khi nào.
- Có cần xử lý khẩn cấp credential hoặc phiên nếu từng phát hành token sai phạm vi không.

Không duy trì mãi nhiều audience cũ chỉ vì chưa rõ ứng dụng nào đang dùng. Hãy lập danh mục phụ thuộc và kết thúc giai đoạn chuyển tiếp khi đã xác nhận.

## 20. Quản trị hợp đồng audience

Một cấu hình nên ghi nhận:

```text
API: orders-api
Issuer được tin: realm company theo URL công khai chuẩn
Audience chuẩn: orders-api
Client được cấp token cho API: theo danh mục đã phê duyệt
Cơ chế phát audience: mapper cụ thể hoặc resolve đã được review
Scope chứa mapper: tên và kiểu liên kết với từng client
Quyền hành động: role/scope theo hợp đồng API
Điều kiện dữ liệu: tenant và quyền sở hữu tài nguyên
Kiểm tra: sai audience, thiếu audience, sai issuer, thiếu quyền
```

Client scope dùng chung có thể làm một thay đổi audience ảnh hưởng nhiều ứng dụng. Review mọi client liên kết và cập nhật nguồn cấu hình tự động, không chỉ sửa một màn hình rồi để template cũ tồn tại.

Bằng chứng kiểm tra nên che token và dữ liệu cá nhân. Không ghi bearer token vào log hay gửi token thật tới công cụ giải mã công khai để chứng minh trường `aud` có mặt.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Chữ ký Keycloak hợp lệ là API nào cũng nhận được | Kiểm tra issuer và audience cụ thể |
| `azp` đúng thay thế `aud` | Phân biệt client yêu cầu với API nhận |
| Audience đúng là đã có quyền | Kiểm tra role, scope và tài nguyên riêng |
| Có client role thì audience chắc chắn đúng | Kiểm tra mapper và token thực tế |
| Audience mapper cấp role cho người dùng | Mapper chỉ tạo ràng buộc đối tượng nhận theo cấu hình |
| Thêm mọi API vào audience cho tiện | Giới hạn theo ngữ cảnh và nhu cầu thực sự |
| Gateway chuyển tiếp thì API sau tự được nhận token | Thiết kế rõ cơ chế ủy quyền và trust giữa các thành phần |
| So khớp audience bằng chuỗi con | Dùng so sánh giá trị chính xác trong tập được chấp nhận |
| Audience giải quyết phân tách tenant | Kiểm tra membership và tenant tài nguyên |
| Sửa mapper là token cũ đổi theo | Xử lý token và phiên đã phát hành riêng |

## 22. Câu hỏi tự đánh giá

1. Token đúng issuer nhưng sai audience khác token thiếu role như thế nào?
2. Khi nào nên dùng Audience mapper cụ thể thay vì Audience Resolve?
3. Thêm client role vào composite có thể ảnh hưởng audience được giải quyết ra sao?
4. Vì sao API không nên lấy expected audience từ tham số do người gọi tùy ý gửi?
5. `aud` dạng chuỗi và mảng cần được xử lý thế nào để tránh so khớp nhầm?
6. Một service account có audience đúng nhưng không có quyền đọc có được gọi endpoint đọc không?
7. Vì sao ID token không nên được chấp nhận như access token chỉ dựa vào chữ ký?
8. Khi orders-api gọi shipping-api, những điều kiện nào cần được thiết kế cho token chuyển tiếp?
9. Audience có chứng minh người dùng được truy cập mọi tenant không?
10. Khi thu hẹp mapper, còn những token hoặc phiên nào cần được xem xét?

Audience mapper xác định một phần quan trọng của nơi token được phép sử dụng. Hãy phát audience theo hợp đồng rõ ràng, kiểm tra nó tại API và giữ riêng các quyết định về chủ thể, quyền hành động cùng tài nguyên. Nhờ đó, một token được cấp cho một ngữ cảnh không dễ bị chấp nhận ngoài phạm vi đã thiết kế.