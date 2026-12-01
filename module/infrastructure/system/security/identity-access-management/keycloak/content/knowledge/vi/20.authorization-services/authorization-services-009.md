# Protection API cùng quyền quản lý tài nguyên

Keycloak Authorization Services cần biết tài nguyên nào được bảo vệ, tài nguyên có những scope gì và các yêu cầu quyền liên quan đến đối tượng nào. Khi số lượng tài nguyên thay đổi theo dữ liệu nghiệp vụ, việc đăng ký thủ công từng đối tượng trên Admin Console trở nên khó vận hành.

**Protection API** cho phép resource server quản lý thông tin bảo vệ tài nguyên từ xa và tham gia luồng UMA. Đây là quyền quản lý một phần mô hình phân quyền, cần được kiểm soát chặt như những thao tác quản trị khác. Nó khác với quyền đọc tài liệu, sửa hóa đơn hoặc sử dụng chức năng nghiệp vụ của người dùng cuối.

Bài học dùng ví dụ `document-api`, dịch vụ quản lý tài liệu trong realm `platform-prod`. Cách thiết kế áp dụng cho dịch vụ thuộc nhiều ngôn ngữ và nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Protection API đứng ở đâu trong kiến trúc?

Trong ví dụ, hệ thống có bốn thành phần chính:

| Thành phần | Trách nhiệm |
|---|---|
| `document-api` | Lưu và phục vụ tài liệu, kiểm tra người dùng, thực thi quyết định quyền |
| Keycloak Authorization Services | Quản lý mô hình tài nguyên và đánh giá các yêu cầu quyền |
| Protection API | Giao diện để resource server quản lý các thông tin bảo vệ và yêu cầu quyền phù hợp |
| Client của người dùng | Gọi chức năng xem, sửa hoặc chia sẻ tài liệu theo quyền được cấp |

Protection API không lưu nội dung tài liệu thay cho kho dữ liệu nghiệp vụ. Một resource trong Keycloak là mô tả dùng để phân quyền: tên, loại, URI, scope, owner và những thuộc tính cần thiết theo mô hình. Nội dung tệp, phiên bản tài liệu và giao dịch nghiệp vụ vẫn thuộc hệ thống quản lý tài liệu.

```mermaid
flowchart LR
    U[Người dùng / client] -->|Yêu cầu nghiệp vụ| A[document-api]
    A -->|Lưu hoặc đọc nội dung| D[Kho dữ liệu tài liệu]
    A -->|PAT: quản lý resource / ticket| P[Protection API]
    P --> K[Mô hình Authorization Services]
    A -->|Yêu cầu quyết định hoặc kiểm tra quyền| Z[Luồng phân quyền]
    Z --> K
```

Ba khả năng cần phân biệt trong nhóm API này là quản lý resource, quản lý permission ticket và các khả năng quản lý permission theo UMA. Tài liệu [Protection API của Keycloak](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_service_protection_api) trình bày phạm vi này.

## 2. PAT: token dành cho quyền bảo vệ tài nguyên

### 2.1. PAT là gì?

**Protection API Token — PAT** là access token được resource server sử dụng cho các thao tác Protection API tương ứng. Trong UMA, quyền này được mô tả bằng scope `uma_protection`.

Theo tài liệu Keycloak 26.2.5, khi tạo resource server, Keycloak tạo client role `uma_protection` cho client tương ứng và gán nó cho service account của client. Resource server có thể lấy PAT qua token endpoint, chẳng hạn bằng `client_credentials` và phương thức xác thực client được cấu hình. [Tài liệu PAT](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-whatis-obtain-pat.adoc) mô tả cơ chế này.

Trong triển khai thực tế, phải kiểm tra cấu hình hiện hành: client authentication, service account, role mapping và phạm vi role được đưa vào token. Không suy ra rằng một token bất kỳ được phép gọi Protection API chỉ vì có thể đọc thấy chuỗi `uma_protection` ở đâu đó trong payload.

Một yêu cầu cấp token có thể được hình dung như sau:

```http
POST /realms/platform-prod/protocol/openid-connect/token HTTP/1.1
Host: identity.example.org
Authorization: Basic <thông-tin-xác-thực-client-theo-cấu-hình>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Ví dụ chỉ minh họa giao thức. Kết nối phải dùng HTTPS và client authentication phải phù hợp với cấu hình triển khai. Secret hoặc khóa riêng của resource server được lấy từ hệ thống quản lý bí mật, không đưa vào mã nguồn frontend.

### 2.2. Phân biệt PAT với token và ticket khác

| Giá trị | Dùng để làm gì? | Không nên hiểu thành |
|---|---|---|
| PAT | Resource server gọi các thao tác bảo vệ tài nguyên được phép | Quyền mặc định cho người dùng xem mọi tài liệu |
| Access token thông thường của người dùng | Đại diện danh tính và phạm vi được phát hành theo cấu hình | Quyền quản lý resource registration chỉ vì token hợp lệ |
| RPT — Requesting Party Token | Mang các quyền được cấp trong luồng Authorization Services | Credential quản trị tài nguyên của resource server |
| Permission ticket | Đại diện yêu cầu quyền để tiếp tục luồng UMA | Kết quả cho phép truy cập hoặc PAT |
| Token dùng với Admin REST API | Thực hiện các thao tác quản trị theo quyền quản trị được cấp | Token có thể thay thế mọi loại token khác mà không kiểm tra phạm vi |

Một access token là PAT theo mục đích và quyền mà máy chủ chấp nhận; không nhất thiết là một định dạng token hoàn toàn khác. Tuy vậy, không trộn lẫn các vai trò này trong thiết kế ứng dụng.

PAT của `document-api` thuộc ngữ cảnh resource server này. Không thiết kế hệ thống với giả định token đó có quyền quản lý resource của mọi client khác trong realm. Cũng không cấp thêm quyền quản trị realm chỉ để khắc phục một lỗi tích hợp Protection API chưa được chẩn đoán.

### 2.3. PAT phải ở phía thành phần đáng tin

PAT và credential có thể tạo ra PAT phải được giữ trong backend hoặc workload được phép. Client trình duyệt, ứng dụng di động hoặc người dùng cuối không cần nhận PAT chỉ để xem tài liệu.

Nếu một frontend giữ PAT có quyền quản lý resource, việc lộ token có thể cho phép sửa metadata bảo vệ, thay đổi scope hoặc xóa đăng ký tài nguyên trong phạm vi token được phép. Ảnh hưởng vượt xa một lần đọc tài liệu.

## 3. Remote Resource Management là một lựa chọn có chủ đích

Cấu hình resource server có tùy chọn **Remote Resource Management** để kiểm soát việc quản lý resource từ xa. Nếu tắt tùy chọn này, việc quản lý resource bị giới hạn theo cấu hình thay vì để ứng dụng tự ghi thông qua Protection API. Xem [cấu hình resource server của Keycloak](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/resource-server-enable-authorization.adoc).

Cần chọn một mô hình sở hữu cấu hình rõ ràng:

- **Resource tĩnh:** ít thay đổi, được quản lý qua quy trình cấu hình hoặc quản trị tập trung.
- **Resource động:** sinh và thay đổi theo đối tượng nghiệp vụ, có tiến trình được phép đồng bộ bằng Protection API.

Không để ứng dụng và người quản trị cùng thay đổi một trường mà không có quy tắc nguồn dữ liệu chuẩn. Ví dụ, nếu backend luôn ghi lại danh sách scope theo cấu hình cũ, một lần chỉnh scope có chủ đích trên Admin Console có thể bị backend ghi đè ở lần đồng bộ sau.

Tắt quản lý từ xa cũng không tự ngăn API nghiệp vụ cho phép truy cập khi thiếu resource. Điểm thực thi tại ứng dụng vẫn phải xử lý rõ các trường hợp resource chưa được đăng ký hoặc không thể tra cứu.

## 4. Các thao tác quản lý resource

Endpoint cơ bản trong ví dụ là:

```text
https://identity.example.org/realms/platform-prod/authz/protection/resource_set
```

| Thao tác | HTTP và đường dẫn tương đối |
|---|---|
| Tạo resource | `POST /resource_set` |
| Đọc một resource | `GET /resource_set/{resource_id}` |
| Cập nhật mô tả resource | `PUT /resource_set/{resource_id}` |
| Xóa resource | `DELETE /resource_set/{resource_id}` |
| Tìm các resource | `GET /resource_set` với bộ lọc phù hợp |

`resource_id` là định danh resource do Keycloak quản lý, không mặc định là ID của bản ghi tài liệu trong cơ sở dữ liệu. Hợp đồng endpoint được mô tả trong [quản lý resource qua Protection API](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-resources-api-papi.adoc).

Để tránh nhầm, hệ thống nên lưu một bản đồ có ít nhất:

```text
environment + realm + resource-server-client
    + business-object-id
    -> keycloak-resource-id
```

Nếu ứng dụng phục vụ nhiều tenant, thêm tenant vào khóa nghiệp vụ hoặc ràng buộc tương đương. Không giả định cùng ID `271` ở hai tenant là cùng tài liệu.

## 5. Đăng ký một resource bằng PAT

Giả sử một backend đã xác thực yêu cầu tạo tài liệu và đã kiểm tra người dùng được tạo tài liệu trong tenant tương ứng. Backend cần đăng ký metadata phân quyền cho tài liệu `271`.

Trong ví dụ Bash dưới đây, `PAT` là token đã lấy bằng quy trình phù hợp. Giá trị này không được in ra log hoặc chia sẻ với caller.

```bash
curl --silent --show-error --fail-with-body \
  --request POST \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set' \
  --header "Authorization: Bearer ${PAT}" \
  --header 'Content-Type: application/json' \
  --data '{
    "name": "document:tenant-a:271",
    "type": "urn:document-api:resource:document",
    "uris": ["/documents/271"],
    "resource_scopes": ["view", "download"]
  }'
```

Đây là một resource description minh họa. Ứng dụng ghi nhận ID resource trả về theo hợp đồng API và lưu cùng đối tượng nghiệp vụ. Một phản hồi tạo thành công không có nghĩa nội dung tài liệu đã được lưu thành công hoặc mọi người đã được cấp quyền xem.

Trong ví dụ, backend quyết định danh sách scope. Không chuyển nguyên `type`, `uris`, `resource_scopes` hoặc `owner` do caller gửi sang Protection API mà không kiểm tra. Những trường này tác động đến mô hình phân quyền, không chỉ là metadata hiển thị.

Không coi URI đã đăng ký là một route được Keycloak tự bảo vệ. Ứng dụng hoặc điểm thực thi vẫn phải ánh xạ request thật vào đúng resource và scope, rồi áp dụng quyết định quyền.

### 5.1. Đọc lại và đối chiếu đúng resource

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set/<KEYCLOAK_RESOURCE_ID>' \
  --header "Authorization: Bearer ${PAT}"
```

Thay placeholder bằng ID đã nhận và được backend lưu. Trước khi trả metadata cho người dùng, `document-api` vẫn phải kiểm tra người dùng được xem thông tin của đối tượng tương ứng. Quyền đọc metadata bằng PAT của backend không thay thế quyền nghiệp vụ của caller.

### 5.2. Tìm theo tên chính xác

Khi cần đối chiếu hoặc phục hồi mapping, có thể tìm theo tên chính xác:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/realms/platform-prod/authz/protection/resource_set' \
  --header "Authorization: Bearer ${PAT}" \
  --data-urlencode 'name=document:tenant-a:271' \
  --data-urlencode 'exactName=true' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=50'
```

Không chọn phần tử đầu tiên của một kết quả tìm gần đúng rồi cập nhật ngay. Quy trình đối chiếu phải xác nhận môi trường, resource server, tên, loại và thông tin mapping cần thiết trước khi quyết định đối tượng nào cần sửa.

### 5.3. Cập nhật và xóa là thay đổi cấu hình bảo vệ

Khi cập nhật bằng `PUT`, chuẩn bị representation theo hợp đồng phiên bản đang dùng. Không xem nó như một thao tác PATCH mặc định: bỏ qua các trường đang có có thể gây thay đổi ngoài ý định tùy cách endpoint xử lý. Nên đọc trạng thái, tạo representation mong muốn bằng các trường được phép rồi đối chiếu sau khi ghi.

Xóa một resource khỏi Keycloak chỉ xóa hoặc tác động mô hình authorization tương ứng; nó không thay thao tác xóa tài liệu trong cơ sở dữ liệu nghiệp vụ. Ngược lại, xóa tài liệu nghiệp vụ cũng không bảo đảm đăng ký resource được dọn ngay nếu ứng dụng chưa triển khai đồng bộ.

Không mặc định xóa resource sẽ làm mọi RPT hoặc kết quả cache đã cấp lập tức không còn sử dụng được tại resource server. Kiến trúc kiểm tra token, thời hạn token và cache phải được xem xét riêng.

## 6. Owner, resource server và quyền quản lý là ba khía cạnh khác nhau

### 6.1. Owner của resource

Theo hợp đồng Keycloak 26.2.5, resource được tạo mặc định có owner là resource server. Khi cần gắn với một người dùng, có thể chỉ định `owner` bằng username hoặc định danh người dùng. Định danh ổn định của người dùng thường giúp tránh nhầm khi tên thay đổi.

Ví dụ phần metadata bổ sung:

```json
{
  "name": "document:tenant-a:271",
  "owner": "<KEYCLOAK_USER_ID>",
  "ownerManagedAccess": true
}
```

Đây là đoạn minh họa những trường liên quan, không phải payload thay thế đầy đủ cho mọi mô hình tạo tài liệu.

Việc gán owner không có nghĩa mọi policy đều tự áp dụng quy tắc “chỉ owner được truy cập”. Mô hình permission, policy và UMA thực tế phải thể hiện quyền mong muốn.

### 6.2. User-managed access

Theo tài liệu, resource tạo qua Protection API mặc định không được owner quản lý qua Account Console. `ownerManagedAccess=true` là một cấu hình cần thiết để mở khả năng user-managed resource tương ứng; các điều kiện về UMA và Account Console của realm cũng phải phù hợp. Các trường này được mô tả trong [quản lý resource và owner](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-resources-api-papi.adoc).

Không bật khả năng tự chia sẻ cho mọi tài liệu chỉ vì chúng có owner. Ví dụ tài liệu của tổ chức có thể cần quy trình phê duyệt chia sẻ, ngay cả khi người dùng là người tạo nội dung.

### 6.3. Kiểm tra trước khi nhận owner từ caller

Một endpoint như `POST /documents` không nên nhận một `ownerId` bất kỳ và dùng PAT để đăng ký tài nguyên cho người đó. Backend cần xác minh caller có quyền chỉ định owner, owner thuộc phạm vi tenant được phép và thao tác phù hợp quy trình nghiệp vụ.

Nếu chức năng chỉ cho phép tạo tài liệu cho chính người gọi, backend có thể lấy định danh từ ngữ cảnh xác thực đã xác minh. Nếu cho phép quản trị viên tạo thay, quyền thực hiện thay phải là một yêu cầu riêng và được audit.

Quyền mạnh của backend không chứng minh quyền của từng caller. Đây là ranh giới cần giữ khi một dịch vụ hành động thay mặt nhiều người dùng.

## 7. Tránh biến backend thành đường chuyển tiếp đặc quyền

Một thiết kế nguy hiểm là endpoint công khai dạng:

```text
POST /proxy/keycloak-resource-update
body = resource ID + metadata tùy ý
```

Nếu backend chỉ thêm PAT rồi chuyển tiếp, caller có thể dùng quyền của resource server để tác động tài nguyên khác hoặc sửa trường ảnh hưởng đến quyền.

Thiết kế nên bắt đầu từ chức năng nghiệp vụ, ví dụ “đổi tên tài liệu tôi được quản lý”, rồi thực hiện các bước:

1. Xác minh caller và quyền quản lý đối tượng.
2. Tải đối tượng từ dữ liệu nghiệp vụ trong tenant đúng.
3. Lấy Keycloak resource ID từ mapping do máy chủ quản lý.
4. Chỉ nhận những trường được chức năng cho phép thay đổi.
5. Tạo representation bảo vệ theo quy tắc của backend.
6. Gọi Protection API bằng PAT phù hợp và ghi kết quả.

Những trường như type, owner, URI bảo vệ hoặc scope không nên được cập nhật theo một cơ chế metadata chung nếu chưa có quy tắc quyền riêng.

Tương tự, caller không được tự chọn issuer, realm hoặc resource server đích cho lời gọi chứa PAT. Các giá trị này đến từ cấu hình đáng tin và ngữ cảnh tenant được xác thực, tránh gửi token quản lý đến một endpoint do bên ngoài lựa chọn.

## 8. Permission ticket: đăng ký yêu cầu quyền, chưa cấp quyền

Ngoài resource registration, Protection API hỗ trợ resource server tạo permission ticket trong luồng UMA.

Ví dụ resource server cần đăng ký yêu cầu `view` trên một tài liệu:

```http
POST /realms/platform-prod/authz/protection/permission HTTP/1.1
Host: identity.example.org
Authorization: Bearer <PAT>
Content-Type: application/json

[
  {
    "resource_id": "<KEYCLOAK_RESOURCE_ID>",
    "resource_scopes": ["view"]
  }
]
```

Ticket là giá trị đại diện cho yêu cầu quyền để client tiếp tục làm việc với authorization server. Có ticket không đồng nghĩa đã được phép xem tài liệu. Client cần hoàn tất luồng xin quyền; resource server cuối cùng vẫn phải thực thi quyền được cấp trong RPT hoặc theo cách tích hợp được thiết kế. [Tài liệu permission ticket](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-permission-api-papi.adoc) mô tả vai trò này.

Nếu resource server gắn thêm claims vào ticket, các claims đó phải đến từ dữ liệu được kiểm soát. Sao chép nguyên một thuộc tính như `isTenantAdmin=true` do caller khai vào ngữ cảnh đánh giá có thể khiến policy dựa trên dữ liệu không đáng tin.

Tên `permission` dễ gây nhầm: tạo permission ticket, tạo permission trong cấu hình resource server và cấp quyền cuối cùng cho một chủ thể là những thao tác khác nhau.

## 9. Policy API và quyền quản lý thay mặt người dùng

Keycloak còn có các endpoint UMA để quản lý quyền trên resource thay mặt người dùng, chẳng hạn nhóm đường dẫn `authz/protection/uma-policy`. Luồng này có yêu cầu về token đại diện cho sự cho phép của người dùng để resource server quản lý quyền thay họ. Không mặc định PAT lấy bằng service account có thể thay thế mọi ngữ cảnh owner hoặc consent cho mọi endpoint. [Tài liệu Policy API](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-protection-policy-api.adoc) nêu rõ yêu cầu này.

Khi thiết kế tính năng chia sẻ tài liệu, cần xác định:

- Ai được yêu cầu chia sẻ hoặc thu hồi chia sẻ.
- Chủ thể đó có quyền quản lý tài liệu nào.
- Quyền được chia sẻ gồm những scope nào.
- Token nào đại diện cho sự ủy quyền đúng trong từng endpoint.
- Những giới hạn tenant, tổ chức hoặc quy trình phê duyệt nào vẫn bắt buộc.

Không dùng một token quản lý rộng để bỏ qua các điều kiện owner của luồng chia sẻ. Cũng không đưa quyền quản trị realm cho người dùng chỉ để họ tự quản lý một tài liệu.

Protection API không phải bản sao đầy đủ của Admin REST API. Hai API có mục đích và ranh giới quyền khác nhau; cần chọn API theo thao tác cần thực hiện và mô hình ủy quyền thực tế.

## 10. Đồng bộ vòng đời tài nguyên với dữ liệu nghiệp vụ

Cơ sở dữ liệu tài liệu và Keycloak là hai hệ thống khác nhau. Một thao tác tạo tài liệu không tự tạo transaction nguyên tử bao trùm cả việc đăng ký resource từ xa.

Các tình huống phải có cách xử lý:

| Tình huống | Rủi ro | Cách thiết kế cần có |
|---|---|---|
| Tài liệu đã tạo nhưng đăng ký resource thất bại | Đối tượng tồn tại nhưng thiếu mô hình bảo vệ | Trạng thái chờ đăng ký; chưa cho thao tác được bảo vệ đi qua |
| Resource đã tạo nhưng ghi mapping thất bại | Resource mồ côi hoặc lần retry tạo trùng | Khóa nghiệp vụ ổn định, cơ chế đối chiếu và phục hồi |
| Cập nhật owner hoặc scope chỉ thành công ở một phía | Quyền sai với trạng thái nghiệp vụ | Nguồn dữ liệu chuẩn, retry có kiểm soát, đối soát |
| Tài liệu đã xóa nhưng resource còn lại | Metadata và chia sẻ cũ tiếp tục tồn tại | Hàng đợi dọn dẹp, đối soát và xử lý tài nguyên mồ côi |
| Resource bị xóa trước khi nghiệp vụ hoàn tất | Request không tra được quyền theo dự kiến | Chặn an toàn khi thiếu mapping; phục hồi trạng thái theo quy trình |

Có thể dùng outbox hoặc một cơ chế điều phối tương đương để ghi nhận ý định đồng bộ bền vững. Đây là thiết kế của ứng dụng, không phải tính năng tự động có được chỉ bằng cách gọi Protection API.

Cần phân biệt retry với tính idempotent. Gửi lại `POST` sau timeout có thể tạo tác động khác với cập nhật đúng resource đã tồn tại. Sau một kết quả không rõ ràng, phải đối chiếu trạng thái bằng khóa và mapping đáng tin trước khi lặp lại thao tác tạo.

Trong hệ thống nhiều replica, hai tiến trình có thể cùng cố đăng ký một đối tượng. Ràng buộc duy nhất ở dữ liệu nghiệp vụ hoặc cơ chế phối hợp phải ngăn việc tạo và lưu nhiều mapping mâu thuẫn. Không dùng kết quả tìm gần đúng như một cơ chế khóa.

## 11. Bảo vệ và vận hành PAT

### 11.1. Giảm phạm vi và thời gian phơi lộ

Chỉ những workload cần đăng ký hoặc quản lý tài nguyên mới có credential thích hợp. Không phân phối credential của resource server cho mọi dịch vụ phụ trợ nếu chúng không cần quyền đó.

Nếu nhiều tenant chia sẻ một resource server và PAT có khả năng quản lý rộng trong không gian đó, Keycloak không tự tạo ra ranh giới tenant theo cơ sở dữ liệu của ứng dụng. Backend phải thực thi ràng buộc tenant; khi yêu cầu cô lập cao hơn, cần cân nhắc ranh giới client, realm hoặc kiến trúc phù hợp.

PAT có thời hạn. Quản lý theo `expires_in` hoặc thời hạn token thực tế, có khoảng đệm hợp lý cho đồng hồ và độ trễ. Không giả định luôn có refresh token trong phản hồi `client_credentials`; lấy token mới theo cơ chế client authentication đã chọn.

Rotation credential không tự bảo đảm PAT đã cấp mất hiệu lực ngay ở mọi tình huống sử dụng. Khi nghi ngờ lộ token hoặc khóa, phải đánh giá cả việc ngăn cấp token mới lẫn cửa sổ token cũ còn có thể dùng.

### 11.2. Không ghi token vào hệ thống quan sát

Loại PAT, client secret, private key, client assertion và header `Authorization` khỏi log. Không dùng chế độ HTTP debug có thể in header nhạy cảm trong quá trình chẩn đoán production.

Nhật ký quản lý tài nguyên nên ghi những thông tin phục vụ điều tra: actor nghiệp vụ nếu có, client quản lý, tenant, ID tài liệu, resource ID, loại thao tác, trường thay đổi phù hợp, kết quả, request ID và thời gian.

Không mặc định mọi thao tác Protection API đều xuất hiện với cùng loại và mức chi tiết trong Admin events như thao tác Admin Console. Phải kiểm chứng event thực tế của phiên bản và endpoint đang dùng; bổ sung audit ở dịch vụ quản lý để đáp ứng yêu cầu truy vết.

### 11.3. Chẩn đoán lỗi theo lớp

| Dấu hiệu | Những lớp cần kiểm tra |
|---|---|
| Không lấy được token | Endpoint/realm, client authentication, credential, service account và grant được phép |
| Token được cấp nhưng Protection API từ chối | Token hết hạn, role/phạm vi đúng resource server, cấu hình quản lý từ xa, loại endpoint và ngữ cảnh cần thiết |
| Không tìm thấy resource | Sai môi trường hoặc realm, sai resource server, mapping cũ, ID nghiệp vụ bị dùng nhầm thành resource ID |
| Metadata đúng nhưng truy cập nghiệp vụ sai | Permission, policy, scope được yêu cầu, mapping tại PEP và kết quả cache/token cũ |
| Lỗi chập chờn khi tạo/cập nhật | Timeout, retry, cạnh tranh giữa replica, đồng bộ hai hệ thống |

Mã HTTP là một dấu hiệu, không thay thế việc kiểm tra ngữ nghĩa endpoint. `401`, `403` hoặc `404` có thể phản ánh các lớp khác nhau theo tình huống; tránh mở rộng quyền một cách dò thử chỉ để làm lỗi biến mất.

## 12. Kết quả cần đạt khi tích hợp

Một tích hợp Protection API được thiết kế đầy đủ cần có resource server được xác định rõ, PAT được giữ ở phía backend, mapping tài nguyên ổn định và quyền quản lý nghiệp vụ được kiểm tra trước khi dùng quyền mạnh của dịch vụ.

Người vận hành phải phân biệt được ba sự kiện: resource đã được đăng ký, yêu cầu quyền đã được tạo và quyền truy cập cuối cùng đã được cấp rồi thực thi. Khi ba lớp này được tách rõ, hệ thống có thể tự động quản lý vòng đời tài nguyên mà vẫn giữ được ranh giới giữa quản lý mô hình bảo vệ và sử dụng dữ liệu nghiệp vụ.