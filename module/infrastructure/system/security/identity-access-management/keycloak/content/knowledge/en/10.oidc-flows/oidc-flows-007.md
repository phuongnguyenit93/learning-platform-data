# Client Credentials Flow cho giao tiếp máy với máy

Một tác vụ đồng bộ hóa đơn, worker xử lý hàng đợi hoặc dịch vụ backend cần gọi API thường không có người dùng đang ngồi trước trình duyệt. Client Credentials Flow cho phép workload xác thực bằng danh tính của chính nó và nhận access token theo quyền đã được quản trị.

Trong Keycloak, luồng này thường gắn với một confidential client và service account của client. **Token đại diện cho danh tính máy, không phải một người dùng đã đăng nhập và không mặc nhiên là quyền làm thay người dùng.**

Bài này trình bày cách cấu hình, yêu cầu token, giới hạn role/audience và vận hành credential/token trong một hệ thống có nhiều ứng dụng, tenant và replica.

## 1. Khi nào dùng Client Credentials Flow?

Luồng phù hợp khi một ứng dụng có thể bảo vệ thông tin xác thực và được phép thực hiện công việc bằng danh tính của chính ứng dụng.

| Tình huống | Hướng lựa chọn |
|---|---|
| Worker trên hạ tầng quản lý cần đọc hóa đơn để đồng bộ | Có thể dùng client credentials với quyền máy phù hợp |
| Tác vụ định kỳ cập nhật chỉ mục tìm kiếm | Có thể dùng client credentials |
| Backend thực hiện công việc nền được cấp riêng | Có thể dùng client credentials |
| Người dùng đăng nhập web để xem dữ liệu cá nhân | Dùng luồng đăng nhập người dùng phù hợp |
| SPA cần gọi API dưới danh tính người dùng | Không đưa secret máy vào SPA để dùng client credentials |
| CLI tương tác cần hành động theo quyền người dùng | Xem xét luồng người dùng phù hợp với thiết bị/trải nghiệm |
| Dịch vụ cần giữ ngữ cảnh ủy quyền của người dùng qua nhiều chặng | Cần thiết kế ủy quyền riêng, không tự thay bằng danh tính máy rộng quyền |

Một backend nhận request từ người dùng rồi gọi downstream bằng service account sẽ làm downstream thấy danh tính máy. Nếu nghiệp vụ cần biết người khởi xướng, hệ thống phải có cách truyền và xác minh ngữ cảnh đó riêng.

Không thêm header tự khai báo `X-User-Id` rồi coi machine token đã trở thành token của người đó. Downstream cần phân biệt danh tính được xác thực và dữ liệu ngữ cảnh chưa được chứng minh.

## 2. Luồng có những thành phần nào?

Ví dụ:

```text
billing-sync-worker
    -> xin token từ Keycloak
    -> gọi billing-api để đọc hóa đơn
```

Các đối tượng có trách nhiệm khác nhau:

| Thành phần | Vai trò |
|---|---|
| Client `billing-sync-worker` | Danh tính ứng dụng xin token |
| Service account của client | Chủ thể được gán quyền cho luồng máy–máy |
| Client/resource `billing-api` | Namespace role và bên nhận API theo thiết kế |
| Keycloak | Xác thực client và phát hành token theo cấu hình |
| Billing API | Xác minh token, quyền và phạm vi dữ liệu |

```mermaid
sequenceDiagram
    participant W as billing-sync-worker
    participant K as Keycloak
    participant A as billing-api
    W->>K: POST token endpoint với client_credentials và bằng chứng client
    K->>K: Kiểm tra client, service account, grant, scope và policy
    K-->>W: Access token và thông tin thời hạn
    W->>A: Request với Bearer access token
    A->>A: Xác minh issuer, audience, thời hạn, quyền và tenant
    A-->>W: Kết quả hoặc từ chối
```

Không có bước chuyển người dùng sang trang đăng nhập trong luồng này. Nếu cần MFA hoặc consent của người dùng cho một giao dịch, đó là yêu cầu của một thiết kế khác; không giả lập bằng cách gán tên người dùng vào service account.

## 3. Client credentials là grant OAuth, không phải đăng nhập OIDC của người dùng

Keycloak sử dụng token endpoint trong khu vực OIDC để xử lý nhiều grant, bao gồm client credentials. Điều đó không làm mọi grant trở thành một lần đăng nhập người dùng theo OIDC.

Không kỳ vọng:

- Có một người dùng tương tác vừa hoàn thành authentication flow.
- Có nonce hoặc ID token mang ý nghĩa đăng nhập của người đó.
- Có consent của người dùng cuối.
- Có các thuộc tính MFA của người dùng chỉ vì token có chữ ký.

Tham số `scope=openid` không phải cách biến danh tính máy thành danh tính người dùng. Ứng dụng cần access token phù hợp với API, không cần một ID token để chứng minh có người đang đăng nhập.

Luồng thông thường xin access token mới khi cần. Không thiết kế mặc định phụ thuộc refresh token; nếu deployment hỗ trợ và bật lựa chọn refresh riêng cho client credentials, phải quản lý vòng đời theo cấu hình đó. Không suy từ trải nghiệm authorization code của người dùng sang luồng máy–máy.

## 4. Cấu hình client và service account trong Keycloak

Tên mục có thể thay đổi theo phiên bản, nhưng trạng thái cần đạt gồm:

1. Client dùng protocol OIDC phù hợp.
2. Client authentication được bật với phương thức đã chọn.
3. Service accounts được bật cho client để sử dụng luồng tương ứng.
4. Service account nhận đúng role cần thiết.
5. Role scope mappings/client scopes cho phép phát hành đúng tập quyền.
6. Audience của API được cấu hình và kiểm chứng.
7. Những grant hoặc tính năng không cần không được bật chỉ để thuận tiện.

Ví dụ client `billing-sync-worker` không cần Standard Flow đăng nhập trình duyệt nếu chỉ thực hiện client credentials. Không dùng tài khoản quản trị người dùng và mật khẩu của nó làm credential thay cho danh tính máy.

### Service account là chủ thể có quyền riêng

Trong Keycloak, service account có liên kết với client và có thể có định danh/tên thể hiện quan hệ đó. Không nên dùng tên hiển thị hoặc giả định về tiền tố tên làm định danh kiểm toán duy nhất.

Cần biết role của service account được cấp trực tiếp hoặc thông qua cấu trúc nào, ai có quyền sửa và những composite nào mở rộng quyền.

Không gán `realm-admin` hoặc một nhóm quản trị rộng chỉ để worker đọc dữ liệu ứng dụng. Nếu workload thực hiện quản trị Keycloak, quyền quản trị cũng phải được thu hẹp theo tác vụ và khả năng cấu hình hỗ trợ.

## 5. Hai phía của quyền: service account và phạm vi client

Một lỗi phổ biến là chỉ làm một trong hai việc:

```text
Phía chủ thể:
  service account được gán billing-api:invoice.read

Phía phát hành:
  scope của billing-sync-worker cho phép role đó vào token
```

Với mapper role chuẩn và phạm vi được giới hạn, có thể dùng mô hình:

```text
role ứng viên ≈ role hiệu lực của service account
               ∩ role được phép bởi scope của client
```

Tập quyền có thể mở rộng qua composite. Khi Full Scope Allowed bật, phạm vi phát hành có thể rộng hơn tập role mapping hẹp mà đội vận hành mong muốn.

Role scope mapping không cấp role còn thiếu cho service account. Ngược lại, role đã gán không bảo đảm xuất hiện nếu scope hoặc mapper không cho phép.

Protocol mapper gán cứng hoặc extension riêng là những đường phát hành claim cần được kiểm kê độc lập. Không dựa hoàn toàn vào phép giao nếu cấu hình có các cơ chế đó.

### Ví dụ quyền tối thiểu

```text
Service account billing-sync-worker:
  billing-api:invoice.read

Không có:
  invoice.approve
  invoice.export
  quyền quản trị Keycloak
```

Nếu tác vụ cần xuất dữ liệu hàng loạt, phải đánh giá đó là một quyền riêng theo nghiệp vụ, không mặc định mọi quyền read đã bao gồm export.

## 6. Gửi token request

Token endpoint được lấy từ discovery của issuer đã tin cậy. Với realm minh họa:

```text
https://identity.example.test/realms/workforce/protocol/openid-connect/token
```

Ví dụ client xác thực bằng shared secret qua HTTP Basic:

```http
POST /realms/workforce/protocol/openid-connect/token
Authorization: Basic <giá trị do thư viện OAuth tạo từ credential client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Thư viện phải xử lý mã hóa credential theo phương thức OAuth. HTTPS vẫn cần thiết; Basic không mã hóa bảo mật secret bằng chính nó.

Nếu yêu cầu một optional client scope đã được liên kết và được phép sử dụng, body có thể có thêm scope theo hợp đồng, chẳng hạn:

```text
grant_type=client_credentials&scope=billing-read
```

`billing-read` ở đây là tên scope được cấu hình, không phải một chuỗi tự tạo làm server cấp quyền đọc. Nó không thay role assignment và điều kiện áp dụng scope.

### Những phương thức xác thực khác

| Phương thức | Client cần bảo vệ |
|---|---|
| Shared secret | Bí mật chia sẻ và đường phân phối |
| private_key_jwt | Private key cùng quá trình tạo assertion đúng hồ sơ |
| X.509/mTLS theo cấu hình | Private key, chứng thư và chuỗi tin cậy/ánh xạ |

Không tự hạ cấp phương thức nếu request bị từ chối. Nếu client đăng ký private_key_jwt, một secret còn sót lại trong cấu hình ứng dụng không nên trở thành đường dự phòng ngoài chính sách.

Xác thực mTLS tại token endpoint không tự chứng minh access token đã bị ràng buộc chứng thư. Nếu yêu cầu sender-constrained token, cần cả phát hành và thực thi ràng buộc tại API theo cơ chế hỗ trợ.

## 7. Đọc token response và định danh máy

Response có thể có dạng:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "billing-read"
}
```

Thời hạn 300 giây chỉ là ví dụ. Không dựa vào một thời hạn mặc định suy đoán; consumer cần đọc hợp đồng response và cấu hình thực tế.

Một access token JWT có thể có payload rút gọn:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "service-account-user-id-42",
  "azp": "billing-sync-worker",
  "aud": "billing-api",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

Cấu trúc phụ thuộc mapper và thiết kế; claim tenant không tự xuất hiện chỉ vì service account có một tên liên quan tenant A.

Phân biệt:

- `sub` là định danh chủ thể service account theo ngữ cảnh issuer.
- `azp` có thể thể hiện client trong ngữ cảnh phát hành.
- `aud` xác định API/bên nhận được cấu hình.
- Role nằm trong namespace của client sở hữu quyền.

Không coi `sub` mặc nhiên bằng Client ID. Không suy ra có người dùng cuối đang thao tác từ một tên `preferred_username` hoặc thông tin hiển thị của service account.

## 8. Audience và quyền tại API

Token do worker xin không tự hợp lệ với mọi API. Phía Billing phải kiểm tra token dành cho Billing theo hợp đồng audience.

Một cấu hình role/audience mapper có thể giúp phát hành audience, nhưng cần quan sát token thật. Không giả định role scope mapping luôn tự thêm đúng `aud` trong mọi deployment.

Mã giả tại API:

```text
identity = verifyAccessToken(request.token)
require issuer thuộc tập được phép
require audience dành cho billing-api
require identity có role invoice.read trong namespace billing-api
require request.tenantId thuộc phạm vi được cấp cho identity
require tài nguyên thuộc tenant và điều kiện nghiệp vụ cho phép
```

Chữ ký đúng nhưng audience sai phải bị từ chối theo chính sách. Role cùng tên ở client khác cũng không phải quyền Billing.

Không dùng riêng Client ID hoặc một header nguồn để cho phép truy cập. Một người biết `billing-sync-worker` không có nghĩa họ chứng minh được danh tính máy đó.

## 9. Thiết kế danh tính theo workload và môi trường

### Tránh một client dùng chung cho mọi tiến trình

Nếu nhiều workload không liên quan dùng cùng client và credential:

- Tất cả nhận cùng phạm vi quyền.
- Rotation phải phối hợp nhiều consumer.
- Khó xác định workload nào tạo request.
- Một sự cố credential có thể ảnh hưởng nhiều chức năng.

Nên tách danh tính theo trách nhiệm và môi trường khi có ý nghĩa quản trị. Ví dụ worker đọc hóa đơn và worker quản lý tài khoản không cần cùng client.

Không bắt buộc mỗi replica có một client riêng nếu không có yêu cầu đó. Nhưng nếu nhiều replica dùng cùng danh tính, audit cần biết giới hạn phân biệt của token và bổ sung thông tin workload từ nguồn hạ tầng tin cậy khi cần.

### Nhiều tenant

Có thể chọn client riêng cho tenant, workload riêng hoặc một mô hình cấp phạm vi tenant được quản trị. Lựa chọn phụ thuộc cách ly và quy mô vận hành.

Một client có role `invoice.read` không tự bị giới hạn vào tenant nào. Claim/registry tenant và kiểm tra tài nguyên phải được thiết kế riêng.

Không nhận tenant từ request body rồi coi đó là quyền của service account. Nếu worker được phép nhiều tenant, request chọn tenant vẫn cần được so với tập đã cấp.

### Giữ nguyên trách nhiệm người khởi xướng nếu nghiệp vụ cần

Một công việc có thể do người dùng yêu cầu nhưng được xử lý nền bằng máy. Audit nên phân biệt:

```text
actor được xác thực: service account của worker
người khởi xướng: chỉ ghi khi có nguồn và liên kết đáng tin cậy
job/task reference: định danh công việc
```

Không tự ghi người dùng là actor chỉ vì job có field `requested_by`. Nguồn và khả năng sửa field đó phải được quản trị.

## 10. Cache access token thay vì xin cho mọi request

Workload thường có thể dùng lại access token còn hiệu lực cho nhiều request phù hợp. Xin token cho từng lần gọi API làm tăng tải, độ trễ và phụ thuộc không cần thiết vào Keycloak.

Một cache hợp lý cần có khóa phản ánh ngữ cảnh:

```text
issuer
client
phạm vi/scope yêu cầu
ngữ cảnh audience/tài nguyên theo cơ chế sử dụng
```

Không dùng một token lấy cho API A như token chung cho API B chỉ vì cùng client xin token.

### Quản lý thời hạn

Dùng thông tin thời hạn response và chính sách consumer để quyết định thời điểm nạp token mới. Có khoảng an toàn phù hợp với độ trễ, clock skew và thời gian request, thay vì đợi đến đúng giây hết hạn.

Không cần giải mã rồi tin một claim chưa xác minh như một cách thay thế hợp đồng response. Với token opaque, consumer càng không nên tự đoán cấu trúc.

### Tránh thundering herd

Khi nhiều request cùng thấy token gần hết hạn, chỉ một tác vụ nên xin token mới trong phạm vi cache đã thiết kế; các request khác chờ hoặc dùng token vẫn còn đủ hiệu lực theo chính sách.

Trong nhiều replica, có thể dùng cache riêng với cơ chế điều phối phù hợp thay vì bắt buộc một cache toàn cục. Nếu dùng kho token dùng chung, phải bảo vệ nó như kho credential, vì access token là bằng chứng truy cập.

Thêm jitter vào lịch nạp lại khi phù hợp để các replica không đồng loạt gọi Keycloak tại cùng thời điểm.

## 11. Retry, giới hạn tải và gián đoạn

Client credentials không có authorization code dùng một lần như code flow, nhưng retry không kiểm soát vẫn có thể tạo tải lớn và phát hành nhiều token không cần thiết.

Phân biệt lỗi:

| Nhóm lỗi | Hướng xử lý |
|---|---|
| Credential/method sai | Không retry liên tục; kiểm tra cấu hình và rotation |
| Service account hoặc grant chưa được phép | Sửa cấu hình/quyền theo quy trình |
| Scope không được phép | Kiểm tra liên kết, điều kiện và quyền, không tự mở rộng |
| Lỗi mạng/5xx tạm thời | Retry có giới hạn, backoff và jitter theo chính sách |
| Bị giới hạn tần suất | Tôn trọng tín hiệu như Retry-After khi có và giảm tải |
| API trả thiếu quyền | Kiểm tra role/audience/tenant, không xin token liên tục như cách chữa |

Nếu Keycloak tạm không sẵn sàng, workload có thể tiếp tục dùng token còn hiệu lực trong giới hạn thiết kế. Không kéo dài token cũ vô hạn hoặc bỏ Authorization khi không xin được token mới.

Khi token hết hiệu lực và không có bằng chứng hợp lệ, hệ thống cần hành vi thất bại hoặc tạm dừng công việc rõ ràng. Với hàng đợi, cần thiết kế retry job và khả năng xử lý lặp ở nghiệp vụ; cơ chế token không thay tính đúng của job.

## 12. Quản lý và rotation credential

Credential phải được phân phối bằng cơ chế phù hợp với workload:

- Shared secret qua kho bí mật và quyền đọc tối thiểu.
- Private key qua kho khóa hoặc thành phần ký được quản lý khi phù hợp.
- Chứng thư và private key theo vòng đời PKI.

Không hardcode secret trong mã nguồn, image, command line hoặc log. Không dùng credential production tại môi trường phát triển để tiết kiệm thao tác.

### Quy trình rotation

1. Kiểm kê mọi consumer và replica sử dụng credential.
2. Xác định phương thức có hỗ trợ chồng lấn bản cũ/mới trong cấu hình hiện tại không.
3. Chuẩn bị credential mới và cập nhật nguồn phân phối.
4. Chuyển consumer, xử lý cache/nạp lại cấu hình.
5. Kiểm tra xin token mới thành công trên các consumer đại diện.
6. Loại bỏ credential cũ đúng chính sách.
7. Ghi kết quả theo phiên bản credential mà không lưu giá trị bí mật.

Không mặc định Keycloak luôn chấp nhận hai secret sau regenerate. Với JWKS, cần tính cache và `kid`; với chứng thư, cần tính trust, ánh xạ, hết hạn và TLS termination.

Một replica giữ secret cũ có thể tạo lỗi chập chờn sau rotation. Chỉ kiểm một instance là chưa đủ để kết luận toàn bộ workload đã chuyển đổi.

## 13. Thu hồi credential không tự thu hồi access token

Đây là ranh giới vận hành quan trọng:

```text
thu hồi/đổi credential
    -> ảnh hưởng khả năng tiếp tục xác thực để xin token

vô hiệu hóa access token đã phát hành
    -> phụ thuộc cơ chế token, Keycloak và bên nhận
```

API xác minh JWT cục bộ có thể tiếp tục chấp nhận token cũ còn hạn nếu không có cơ chế thu hồi bổ sung phù hợp. Tắt client hoặc bỏ role cũng không tự sửa payload token đã ký.

Chính sách cần xác định:

- Thời gian tối đa chấp nhận quyền cũ.
- Thời hạn access token phù hợp.
- Cơ chế thu hồi/trạng thái mà bên nhận thực sự hỗ trợ.
- Cache introspection hoặc cache quyền nếu có.
- Cách xử lý token ràng buộc bên gửi khi dùng.

Introspection có thể là một thành phần của thiết kế nhưng không tự bảo đảm mọi loại thay đổi đều có hiệu lực tức thời. Phải kiểm chứng loại thu hồi cụ thể và độ trễ thực tế.

Không giả định service account có một phiên trình duyệt để có thể logout giống người dùng tương tác. Vòng đời phiên/token của grant cần được kiểm tra theo cấu hình triển khai.

## 14. Quan sát và audit danh tính máy

Các chỉ số hữu ích gồm tỷ lệ xin token thành công/thất bại, độ trễ, lỗi theo nhóm, mức tải token endpoint và tình trạng nạp credential mới.

Audit tại API cần phân biệt:

```text
issuer
subject/service account
client trong ngữ cảnh token khi có
workload/job reference từ nguồn tin cậy
hành động và tài nguyên
kết quả
thời điểm và correlation reference
```

Không ghi người dùng cuối không tồn tại hoặc suy ra danh tính từ tên hiển thị của service account.

Không ghi raw access token, client secret, private key hoặc JWT client assertion vào log. Body token request và response cần được lọc khỏi tracing tự động nếu chứa bằng chứng nhạy cảm.

Quyền xem/sửa client, service account roles, scope và nguồn credential cần được rà soát. Người có thể gán role rộng cho service account có thể mở rộng quyền máy mà không cần đổi mã worker.

## 15. Tình huống áp dụng

Một worker đồng bộ hóa đơn tenant A được cấu hình client credentials. Đội triển khai gán cho service account cả quyền đọc, xuất và duyệt để tránh lỗi thiếu quyền. Worker chỉ dùng endpoint đọc, nhưng token mang toàn bộ tập quyền.

Thiết kế cần được điều chỉnh theo trách nhiệm:

1. Tách rõ `billing-sync-worker` và API `billing-api`.
2. Chỉ cấp role cần cho nhiệm vụ đồng bộ đã được duyệt.
3. Giới hạn role scope mappings/client scopes và kiểm tra Full Scope Allowed.
4. Cấu hình audience Billing và nguồn phạm vi tenant A.
5. Chặn tenant khác tại API dù token có đúng role đọc.
6. Cache token phù hợp và quản lý credential trong kho bí mật.
7. Rà soát token cũ và vòng đời thu hồi khi thu hẹp quyền.

Nếu tác vụ đồng bộ thật sự cần export hàng loạt, yêu cầu đó phải được mô tả và phê duyệt riêng. Không dùng việc request trước đây bị từ chối làm bằng chứng mọi quyền rộng hơn đều cần thiết.

Kết quả cần chứng minh là worker làm được công việc được cấp, không duyệt hóa đơn, không truy cập sai tenant và không tiếp tục xin token bằng credential đã bị loại bỏ.

## 16. Ma trận kiểm chứng luồng máy–máy

| Trường hợp | Kết quả mong đợi |
|---|---|
| Client đúng, credential đúng, grant được bật | Nhận access token theo quyền |
| Public client không có cơ chế xác thực phù hợp | Không được dùng như confidential machine client |
| Service account chưa được bật hoặc thiếu điều kiện | Grant bị từ chối theo cấu hình |
| Credential đúng nhưng role chưa cấp | Không tự có quyền API |
| Role đã cấp nhưng scope/mapper không cho phát hành | Phát hiện thiếu quyền trong token và sửa đúng lớp |
| Có role cùng tên ở API khác | Không bị API Billing hiểu nhầm |
| Token sai audience | API từ chối |
| Token đúng role nhưng sai tenant | API từ chối tài nguyên ngoài phạm vi |
| Optional scope không được phép | Không tự mở rộng quyền nhờ chuỗi request |
| Token gần hết hạn, nhiều request đồng thời | Không tạo bão xin token ngoài thiết kế |
| Keycloak lỗi tạm thời | Retry có giới hạn; không dùng token hết hạn hoặc bỏ xác thực |
| Credential cũ sau rotation | Không tiếp tục xin token ngoài thời hạn cho phép |
| Access token cũ sau rotation | Hiệu lực được đánh giá riêng, không giả định đã bị thu hồi |
| Nhiều replica | Cấu hình và credential được chuyển nhất quán |
| Log và tracing | Không chứa token/secret/assertion nguyên vẹn |
| Job có người khởi xướng | Audit phân biệt máy thực hiện và ngữ cảnh người yêu cầu có thể xác minh |

Client Credentials Flow giúp workload có danh tính và quyền rõ ràng. Giá trị của luồng đến từ việc cấp đúng quyền cho service account, phát hành token đúng bên nhận và vận hành credential/token có kiểm soát, thay vì dùng một bí mật máy chủ như chìa khóa chung cho toàn hệ thống.