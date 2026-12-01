# Tạo service account cho giao tiếp máy với máy

Tác vụ đồng bộ dữ liệu, dịch vụ xử lý hàng đợi và công việc chạy theo lịch cần gọi API ngay cả khi không có người dùng đang đăng nhập. Thay vì lưu mật khẩu của một nhân viên hoặc dùng chung tài khoản quản trị, bạn cấp cho tác vụ một danh tính máy có phạm vi quyền riêng và vòng đời credential rõ ràng.

Trong bài thực hành này, bạn tạo service account trong Keycloak, lấy access token bằng **Client Credentials Grant**, gọi API với quyền tối thiểu, rồi kiểm tra các trường hợp sai credential, sai audience, thiếu quyền và xoay bí mật. Bài thuộc chương **Thực hành tổng hợp**, áp dụng độc lập với ngôn ngữ và framework của dịch vụ.

## 1. Mô hình bài thực hành

Một tiến trình `catalog-sync-lab` nhập danh mục khóa học của tenant A vào `catalog-api`. Nó được phép tạo yêu cầu nhập dữ liệu, nhưng không được xóa khóa học, không được quản trị Keycloak và không được thao tác dữ liệu tenant B.

| Thành phần | Định danh của bài | Vai trò |
| --- | --- | --- |
| Realm Keycloak | `m2m-lab` | Phát hành token và quản lý danh tính máy |
| Client gọi | `catalog-sync-lab` | Xác thực tại token endpoint và nhận token |
| Service account | Gắn với `catalog-sync-lab` | Mang role cho tiến trình gọi |
| Resource server | `catalog-api` | Xác minh token và thực thi quyền nghiệp vụ |
| Client role | `catalog-api / catalog-import` | Cho phép thực hiện thao tác nhập danh mục |
| Client scope | `catalog-api.import` | Giới hạn phạm vi được yêu cầu của giao dịch |

Phạm vi API thử nghiệm:

```text
POST   /internal/catalog/imports       được phép theo hợp đồng
DELETE /internal/catalog/courses/{id}  không được phép
```

API cần có cơ chế phân quyền cho endpoint này. Việc tạo role trong Keycloak không tự khiến mã API kiểm tra role đó.

Các địa chỉ dưới đây là ví dụ và cần được thay bằng địa chỉ thử nghiệm có HTTPS hợp lệ:

```text
Issuer:         https://sso.example.test/realms/m2m-lab
Token endpoint: https://sso.example.test/realms/m2m-lab/protocol/openid-connect/token
Catalog API:    https://catalog.example.test
```

Không thực hiện bài trên client đang phục vụ công việc thật. Dữ liệu nhập, tenant và credential đều phải được tạo riêng cho thử nghiệm.

## 2. Hiểu đúng danh tính máy và Client Credentials

### 2.1. Client, service account và access token là ba đối tượng khác nhau

**Client** là ứng dụng được đăng ký trong Keycloak. Nó có client ID, phương thức xác thực và các khả năng giao thức được bật.

**Service account** là danh tính gắn với client, được dùng để xác định quyền của client trong luồng máy với máy. Service account không phải tài khoản người dùng để mở trình duyệt và nhập mật khẩu.

**Access token** là bằng chứng truy cập có thời hạn được cấp sau khi client xác thực thành công. Token mang danh tính và các thông tin quyền theo cấu hình, còn API quyết định thao tác cụ thể có được phép hay không.

Client Credentials phù hợp khi ứng dụng hành động bằng quyền của chính nó. Grant này không có bước người dùng đăng nhập hay chấp thuận trong giao dịch; quy tắc giao thức được mô tả trong [RFC 6749, mục 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Không dùng grant này để giả danh một người học hoặc nhân viên. Nếu nghiệp vụ yêu cầu biết người dùng nào đã ủy quyền cho dịch vụ, cần mô hình ủy quyền phù hợp; một trường `user_id` trong request body không biến token máy thành token của người đó.

### 2.2. Xác thực client không phải phân quyền API

Hai câu hỏi phải được trả lời riêng:

1. Keycloak có xác minh đây là `catalog-sync-lab` hợp lệ không?
2. API có cho danh tính này nhập danh mục vào tenant đang yêu cầu không?

Client có secret đúng vẫn có thể nhận một token không đủ quyền để gọi API. Ngược lại, API không được chấp nhận token chỉ vì nó có chữ ký Keycloak hợp lệ nhưng sai audience hoặc sai phạm vi.

```mermaid
sequenceDiagram
    participant W as Catalog sync worker
    participant K as Keycloak
    participant A as Catalog API
    W->>K: POST token endpoint, client_credentials
    K->>K: Xác thực client và tính quyền hiệu lực
    K-->>W: Access token có thời hạn
    W->>A: Authorization Bearer access_token
    A->>A: Kiểm tra token, audience, scope, role và tenant
    A-->>W: Kết quả hoặc quyết định từ chối
```

## 3. Xác định hợp đồng truy cập trước khi tạo client

Bài sử dụng hợp đồng sau:

| Thuộc tính | Yêu cầu |
| --- | --- |
| Bên phát hành | Chính xác issuer của realm `m2m-lab` |
| Client gọi được phép | `catalog-sync-lab` trong môi trường thử nghiệm |
| Audience của API | `catalog-api` |
| Scope nhập dữ liệu | `catalog-api.import` |
| Client role | `resource_access.catalog-api.roles` chứa `catalog-import` |
| Tenant | `tenant-a`, do cấu hình được quản trị xác định |
| Thao tác được phép | Tạo yêu cầu nhập dữ liệu cho tenant A |
| Thao tác không được cấp | Xóa khóa học, truy cập tenant B, quản trị danh tính |

API của bài kiểm tra cả scope và role. Scope thể hiện phạm vi được cấp cho giao dịch, role thể hiện quyền của danh tính trong phạm vi đó. Đây là lựa chọn hợp đồng của bài; không phải mọi hệ thống đều bắt buộc dùng cả hai, nhưng các bên phải thống nhất cách diễn giải.

Nếu service chỉ làm việc cho một tenant, ánh xạ cố định tenant theo client được quản trị có thể phù hợp. Khi một service hoạt động cho nhiều tenant, phải có mô hình cho tập tenant được phép và kiểm tra từng yêu cầu; không cho service tự chọn tenant bất kỳ chỉ vì đã được xác thực.

Mỗi môi trường và mỗi nhóm workload có ranh giới quyền khác nhau nên có client riêng. Không dùng secret thử nghiệm cho môi trường thật hoặc một client chung cho mọi tác vụ để giảm số lượng cấu hình.

## 4. Tạo resource server và quyền nghiệp vụ

Trong realm `m2m-lab`, tạo client OIDC `catalog-api`. Client này đại diện cho API nhận token; nó không cần bật luồng đăng nhập tương tác hoặc service account chỉ để giữ role và làm audience.

Trong tab Roles của `catalog-api`, tạo client role:

```text
catalog-import
```

Không thêm role quản trị realm, quản lý người dùng hoặc role xóa dữ liệu vào composite role của quyền nhập danh mục. Nếu chọn dùng composite role, kiểm tra toàn bộ quyền hiệu lực sau khi mở rộng.

Tại API, chuẩn bị dữ liệu tổng hợp cho hai tenant và endpoint nhập dữ liệu. Ghi rõ tiêu chí thành công, chẳng hạn tạo được một import job thuộc tenant A. Tạo thêm thao tác cấm hoặc dùng endpoint xóa sẵn có để kiểm tra service account không được hưởng quyền ngoài thiết kế.

Với endpoint bất đồng bộ, quyết định cả quyền tạo job, xem trạng thái và tải kết quả. Một job được tạo đúng tenant không đủ bảo vệ nếu đường đọc kết quả lại bỏ qua kiểm tra chủ thể hoặc tenant.

## 5. Tạo client cho tiến trình máy

Trong Clients, tạo client OIDC `catalog-sync-lab`. Ở phần cấu hình khả năng, đặt theo mục tiêu sau:

| Khả năng | Trạng thái của bài |
| --- | --- |
| Client authentication | On |
| Service account roles | On |
| Standard flow | Off |
| Direct access grants | Off |
| Implicit flow | Off |
| Các grant hoặc khả năng khác không sử dụng | Off |

Tên và vị trí tùy chọn có thể khác giữa các phiên bản. Client này phải có khả năng xác thực của confidential client; không đưa credential của nó vào ứng dụng trình duyệt, gói mobile hoặc phần mềm phân phối cho người dùng không đáng tin cậy.

Ở Credentials, chọn phương thức client secret cho lộ trình cơ bản của bài. Đọc secret qua kênh quản trị được bảo vệ rồi đưa ngay vào nơi giữ bí mật của môi trường thử nghiệm. Không chép secret vào bài làm.

Trong Service Account Roles của `catalog-sync-lab`, gán đúng client role `catalog-api / catalog-import`.

Đồng thời kiểm tra role scope mappings: Keycloak tính role trong token từ giao giữa role của service account và phạm vi role mà client được phép sử dụng. Hướng dẫn bật service account và cơ chế này có trong [tài liệu service account của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/proc-using-a-service-account.adoc).

Không gán `realm-admin` hoặc `manage-users` để giải quyết một lỗi 403 ở API nghiệp vụ. Nếu tiến trình thật cần Admin REST API, thiết kế một danh tính riêng có quyền quản trị hẹp và bộ kiểm thử tương ứng.

## 6. Giới hạn role, scope và audience

### 6.1. Không cho toàn bộ role vào token

Mở Client scopes của `catalog-sync-lab`, chọn dedicated scope và phần Scope. Nếu phiên bản hiển thị Full Scope Allowed, đặt Off. Không bật quyền bao quát này để làm token xuất hiện role nhanh hơn.

Trong bài, quyền nhập được giới hạn qua client scope tùy chọn ở bước sau. Không thêm các role khác vào dedicated scope hoặc default scopes chỉ để thuận tiện. Rà các role mặc định và composite role có thể ảnh hưởng tới token thực tế.

Role được gán cho service account là một tập; role scope mapping là tập được phép phát hành. Có thể biểu diễn ý tưởng như sau:

```text
Role trong token = role của service account
                   giao với role được phép trong phạm vi áp dụng
                   rồi được mapper biểu diễn thành claim
```

Một role scope mapping không cấp role cho service account. Một role được gán cho service account cũng chưa chắc xuất hiện trong token khi phạm vi bị giới hạn.

### 6.2. Tạo client scope cho thao tác nhập

Tạo scope OIDC `catalog-api.import` và cấu hình:

1. Bật Include in token scope để API thấy tên scope trong claim `scope`.
2. Trong phần Scope, thêm role scope mapping `catalog-api / catalog-import`.
3. Trong Mappers, thêm mapper Audience với Included Client Audience là `catalog-api`.
4. Bật đưa audience vào access token; không cần đưa vào ID token.
5. Liên kết `catalog-api.import` với `catalog-sync-lab` dưới dạng Optional.

Client phải gửi `scope=catalog-api.import` khi xin token. Việc tạo scope trong realm chưa làm nó khả dụng cho mọi client.

Đối chiếu role mapper đang được kế thừa: trong cấu hình chuẩn, client scope `roles` đưa client roles vào `resource_access`. Có thể giữ mapper chuẩn nếu nó tạo đúng hợp đồng và không mang theo role ngoài ý muốn. Không chỉnh scope dùng chung của realm để chữa riêng bài thử nghiệm.

### 6.3. Cấu hình tenant được quản trị

Tại dedicated scope của `catalog-sync-lab`, thêm mapper Hardcoded claim:

| Tùy chọn | Giá trị |
| --- | --- |
| Token Claim Name | `tenant_id` |
| Claim Value | `tenant-a` |
| Claim JSON Type | String |
| Add to access token | On |
| Add to ID token | Off |

Đây là quyết định của bài cho một client chỉ được làm việc với một tenant. Người vận hành workload không được tùy ý sửa mapper hoặc cấu hình client để đổi tenant. API vẫn phải đối chiếu tenant của dữ liệu hoặc thao tác được yêu cầu; claim không tự cách ly cơ sở dữ liệu.

### 6.4. Audience phải là API nhận token

`catalog-sync-lab` là client gọi, `catalog-api` là API nhận. `azp` thể hiện client đã được cấp token trong luồng Keycloak này; không dùng nó thay thế `aud`.

Keycloak có Audience mapper tường minh và Audience Resolve dựa trên client role. Bài dùng audience tường minh để dễ đọc hợp đồng; nếu mapper tự suy ra audience vẫn được kế thừa, xác nhận nó không thêm API khác ngoài dự kiến. Hướng dẫn hạn chế audience và kiểm tra phía dịch vụ có trong [tài liệu audience của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/clients/oidc/con-audience.adoc).

Không chữa lỗi sai audience bằng cách bỏ kiểm tra audience tại API hoặc thêm mọi API vào một token.

## 7. Xin access token từ token endpoint

### 7.1. Yêu cầu giao thức

Gửi POST qua HTTPS tới token endpoint của realm. Với phương thức client secret dùng HTTP Basic, yêu cầu có dạng:

```http
POST /realms/m2m-lab/protocol/openid-connect/token HTTP/1.1
Host: sso.example.test
Authorization: Basic {GIA_TRI_DO_THU_VIEN_CLIENT_TAO}
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=catalog-api.import
```

Phần trong dấu ngoặc là chỗ giữ giá trị, không phải dữ liệu có thể dùng trực tiếp. Dùng thư viện OAuth hoặc HTTP hỗ trợ xác thực client đúng quy tắc mã hóa; không tự nối credential vào URL.

HTTP Basic dùng biểu diễn Base64, không mã hóa để che giấu secret. TLS bảo vệ thông tin trên đường truyền. Không tắt kiểm tra chứng thư để xử lý lỗi kết nối.

Không gửi đồng thời nhiều cách xác thực client trong cùng một yêu cầu. Nếu triển khai dùng client secret trong request body theo cấu hình hỗ trợ, vẫn phải bảo vệ body khỏi access log, tracing và debug; thay vị trí không làm secret hết nhạy cảm.

### 7.2. Phản hồi mẫu

```json
{
  "access_token": "{ACCESS_TOKEN_DA_LUOC_BO}",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "catalog-api.import"
}
```

`300` là thời hạn minh họa của bài, không phải mặc định bắt buộc của Keycloak. Kiểm tra giá trị thực tế và giới hạn được cấu hình cho client/realm.

Trong cấu hình Client Credentials mặc định được mô tả bởi Keycloak, không tạo user session và không trả refresh token. Tiến trình xin access token mới bằng client authentication khi cần; đừng xây logic bắt buộc phải có refresh token hoặc dựa vào màn hình phiên người dùng để theo dõi toàn bộ hoạt động M2M.

Grant này không cần `openid` để lấy ID token phục vụ đăng nhập người dùng. Bài chỉ cần access token để gọi API.

### 7.3. Kiểm tra payload theo hợp đồng

Phần payload tổng hợp sau minh họa nội dung cần quan sát, không phải token đầy đủ:

```json
{
  "iss": "https://sso.example.test/realms/m2m-lab",
  "sub": "opaque-service-account-identifier",
  "aud": "catalog-api",
  "azp": "catalog-sync-lab",
  "scope": "catalog-api.import",
  "tenant_id": "tenant-a",
  "resource_access": {
    "catalog-api": {
      "roles": ["catalog-import"]
    }
  }
}
```

`sub` là định danh chủ thể service account do hệ thống phát hành, không mặc định bằng client ID. Không lấy chuỗi username bắt đầu bằng `service-account-` làm cơ chế nhận diện đáng tin cậy cho mọi phiên bản và mọi loại token.

Giải mã payload chỉ phục vụ quan sát. API phải xác minh chữ ký, issuer, audience và thời gian hiệu lực trước khi sử dụng claim. Không đưa token thật vào công cụ giải mã trực tuyến hoặc lưu nó vào log của bài thực hành.

## 8. Gọi API bằng access token

Yêu cầu tạo import job:

```http
POST /internal/catalog/imports HTTP/1.1
Host: catalog.example.test
Authorization: Bearer {ACCESS_TOKEN}
Content-Type: application/json
Idempotency-Key: lab-import-run-001

{
  "tenant_id": "tenant-a",
  "source_batch": "synthetic-batch-001",
  "courses": [
    {
      "external_id": "course-lab-001",
      "title": "Khóa học thử nghiệm"
    }
  ]
}
```

Bearer token được truyền trong Authorization header; không đặt nó vào query string hoặc URL được chia sẻ. Nguyên tắc sử dụng và bảo vệ bearer token được nêu trong [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1).

`Idempotency-Key` là hợp đồng minh họa của API bài thực hành. API phải thực sự triển khai cơ chế tương ứng nếu muốn thử retry an toàn; chỉ gửi thêm header không tự ngăn tạo dữ liệu trùng.

Ở phía API, thứ tự kiểm tra có thể diễn đạt bằng mã giả:

```text
claims = accessTokenVerifier.verify(
    bearerToken,
    expectedIssuer,
    trustedKeySource,
    allowedAlgorithms,
    expectedAudience = "catalog-api"
)

require claims.azp in allowedMachineClients
require "catalog-api.import" in parseScopeSet(claims.scope)
require "catalog-import" in claims.resource_access["catalog-api"].roles
require claims.tenant_id == "tenant-a"
require request.tenant_id == claims.tenant_id

checkImportPayload(request)
createOrReturnIdempotentImportJob(claims, request)
```

Danh sách client được phép là chính sách riêng của endpoint M2M trong bài. Nó bổ sung cho audience và role, giúp endpoint không tự chấp nhận mọi token người dùng có claim tương tự. Nếu sản phẩm cho phép nhiều máy gọi, quản lý danh sách hoặc chính sách theo danh tính được cấp, không hardcode tùy tiện trong nhiều nơi.

API vẫn cần kiểm tra dữ liệu đầu vào, giới hạn kích thước, quyền với nguồn dữ liệu và tài nguyên được tác động. Token máy không làm mọi dữ liệu do máy gửi trở nên đáng tin cậy.

## 9. Quản lý credential và token trong tiến trình

### 9.1. Hai bí mật có vòng đời khác nhau

| Đối tượng | Vai trò | Cách bảo vệ |
| --- | --- | --- |
| Client secret hoặc khóa riêng | Chứng minh danh tính tại token endpoint | Kho bí mật, quyền đọc hẹp, xoay định kỳ và theo sự cố |
| Access token | Cho phép truy cập API trong thời hạn | Giữ trong bộ nhớ, giới hạn audience/quyền và tránh log |

Không lưu client secret trong kho mã, container image, file cấu hình được chia sẻ hoặc ví dụ tài liệu. Biến môi trường có thể là một cơ chế cấp bí mật ở runtime, nhưng vẫn phải xét quyền đọc môi trường, crash dump và công cụ quan sát của hệ thống.

Đặt quyền đọc secret chỉ cho workload cần nó. Nếu nhiều tiến trình độc lập dùng chung secret, một sự cố ở một nơi buộc phải thay đổi tất cả và làm khó quy trách nhiệm. Chọn ranh giới client theo quyền và phạm vi vận hành thực tế.

### 9.2. Cache token có giới hạn

Không xin token mới trước mọi request nếu có thể dùng lại token còn hạn trong cùng phạm vi. Cũng không lưu token vô thời hạn hoặc dùng một token cho mọi tenant và API.

Mã giả của token provider:

```text
getToken(clientIdentity, requestedScopeSet, targetApi):
    key = normalize(clientIdentity, requestedScopeSet, targetApi)

    if cachedToken[key] còn đủ thời gian sử dụng:
        return cachedToken[key]

    thực hiện single-flight cho key:
        kiểm tra cache lại sau khi nhận quyền thực hiện
        xác thực client và xin token mới
        kiểm tra token_type, expires_in và dữ liệu phản hồi cần thiết
        tính thời điểm làm mới sớm hơn hết hạn một khoảng an toàn
        lưu token trong bộ nhớ theo key
        return token
```

Khoảng làm mới sớm phải phù hợp với thời hạn token, độ trễ và sai lệch đồng hồ; không chọn một giá trị lớn hơn cả vòng đời token. Với nhiều replica, thêm jitter để tránh cùng xin token tại một thời điểm.

Single-flight hạn chế nhiều request đồng thời cùng tạo một cơn bão xin token. Bộ cache phải phân biệt client, phạm vi và API; không trả token quyền rộng từ một giao dịch khác chỉ vì nó còn hạn.

### 9.3. Xử lý lỗi và retry

| Lỗi hoặc quan sát | Cách xử lý |
| --- | --- |
| Token endpoint báo client không hợp lệ | Kiểm tra client ID, secret, phương thức xác thực, trạng thái client và realm; dừng retry vô hạn |
| Scope không được cấp như dự kiến | Kiểm tra scope được liên kết và role hiệu lực; không tự mở rộng quyền |
| Lỗi mạng hoặc lỗi tạm thời | Retry có giới hạn, backoff và jitter theo chính sách |
| API trả lỗi token hết hạn hoặc không còn hợp lệ | Bỏ token cache và thử lấy mới có giới hạn nếu hợp đồng cho phép |
| API từ chối vì thiếu quyền | Không lặp lại liên tục cùng yêu cầu; báo lỗi cấu hình hoặc nghiệp vụ |
| Token endpoint không khả dụng | Token cache còn hợp lệ chỉ dùng trong phạm vi hợp đồng; khi hết hạn phải dừng truy cập được bảo vệ |

Không chuyển sang một tài khoản quản trị dự phòng khi service account bị lỗi. Không bỏ xác thực API để giữ job tiếp tục chạy.

Nếu thao tác ghi có thể đã thành công trước khi kết nối bị ngắt, việc lấy token mới rồi gửi lại có thể tạo tác động trùng. Retry token và retry nghiệp vụ là hai vấn đề khác nhau; API cần cơ chế idempotency hoặc quy trình đối soát phù hợp.

## 10. Kiểm thử quyền tối thiểu và từ chối

Mỗi ca thay đổi cấu hình cần lấy token mới. JWT đã phát hành không tự thay đổi claim khi bạn gỡ role hoặc sửa mapper.

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| M01 | Credential đúng, scope nhập được yêu cầu | Nhận access token đúng hợp đồng |
| M02 | Secret sai | Không nhận token sử dụng được |
| M03 | Không xác thực client | Không nhận token của service account |
| M04 | Token hợp lệ và dữ liệu tenant A | Tạo được import job đúng tenant |
| M05 | Dùng token đó để xóa khóa học | Bị từ chối và dữ liệu không bị xóa |
| M06 | Thay tenant trong body thành tenant B | Bị từ chối, không tạo job cho B |
| M07 | Token ký hợp lệ nhưng audience khác | API từ chối |
| M08 | Gỡ role khỏi service account rồi lấy token mới | Không thực hiện được thao tác nhập |
| M09 | Khôi phục role nhưng bỏ role scope mapping, lấy token mới | Role không được phát hành như trước; API từ chối thao tác |
| M10 | Không yêu cầu optional scope nhập | Không được hưởng quyền nhập của hợp đồng bài |
| M11 | Token hết hạn hoặc chữ ký bị sửa | API từ chối |
| M12 | Client bị tắt | Không lấy được token mới bằng client đó |
| M13 | Token người dùng ngoài danh sách client M2M | Endpoint nội bộ từ chối theo chính sách |
| M14 | Xoay credential | Credential mới hoạt động; credential cũ bị từ chối sau mốc đã công bố |
| M15 | Nhiều request cùng lúc gần hết hạn token | Không tạo số yêu cầu token bất thường ngoài thiết kế |
| M16 | Retry cùng import idempotency key | Không tạo hai tác động nhập ngoài hợp đồng |

M08 và M09 kiểm chứng hai tập quyền khác nhau. Nếu chỉ kiểm tra một trong hai, bạn chưa chứng minh đã hiểu role được cấp và role được phép phát hành.

Với M07, tạo token ký hợp lệ cho một audience thử nghiệm khác. Chỉ sửa chuỗi `aud` trong payload của token đang có sẽ làm chữ ký sai và chưa chứng minh API thực sự kiểm tra audience.

M10 không đòi hỏi token endpoint phải trả một mã lỗi cụ thể. Điều cần chứng minh là quyền nhập không có hiệu lực khi thiếu phạm vi yêu cầu của hợp đồng.

M12 kiểm tra khả năng lấy token mới. Token đã phát hành trước khi client bị tắt có thể còn được API xác minh cục bộ chấp nhận tới khi hết hạn nếu không có cơ chế bổ sung; phải kiểm tra riêng và ghi rõ giới hạn đó.

## 11. Xoay credential theo kế hoạch

Một kế hoạch xoay secret cần có mốc cắt chuyển rõ ràng:

1. Kiểm kê nơi đang dùng credential và cơ chế cập nhật runtime.
2. Xác định phiên bản Keycloak cùng khả năng xoay và thời gian chồng lấn thực tế.
3. Tạo credential mới theo quy trình đã chọn.
4. Đưa credential mới vào kho bí mật và cập nhật các workload.
5. Xác nhận từng workload xin token bằng credential mới.
6. Vô hiệu hoặc để hết hiệu lực credential cũ đúng mốc đã định.
7. Chứng minh credential cũ không tiếp tục lấy token mới.
8. Dọn bản sao cũ ở hệ thống triển khai và ghi kết quả đã che.

Không mặc định nhấn Regenerate luôn tạo hai secret có thời gian chồng lấn phù hợp. Hành vi phụ thuộc cấu hình xoay và phiên bản. Nếu không có cơ chế chồng lấn đã kiểm chứng, lên lịch cắt chuyển hoặc dùng một phương án thay client được lập kế hoạch; không hứa không gián đoạn khi chưa diễn tập.

Nếu dùng client mới để chuyển đổi, cập nhật chính sách API nhận client, role, scope và tenant tương ứng trước khi cắt chuyển. Sau đó thu hồi client cũ để không duy trì hai đường truy cập vô thời hạn.

Đổi client secret ngăn người giữ secret cũ xin token mới sau khi secret đó hết được chấp nhận. Nó không tự làm mọi access token đã cấp biến mất ở API. Khi nghi bị lộ, xử lý thêm các token còn hiệu lực theo thiết kế thu hồi và khả năng của hệ thống nhận token.

## 12. Nâng cao: xác thực client bằng khóa bất đối xứng

Client secret phù hợp cho bài cơ bản nhưng tạo ra bí mật chung giữa client và bên xác minh. Với một số hệ thống, có thể chọn xác thực client bằng JWT được ký bằng khóa riêng theo khả năng triển khai.

Trong mô hình đó, workload giữ khóa riêng, Keycloak dùng khóa công khai được đăng ký hoặc nguồn khóa đã kiểm soát để xác minh client assertion. Assertion là bằng chứng xác thực client tại token endpoint, còn access token là thứ gửi tới API. Hai loại token có mục đích và quy tắc khác nhau.

JWT client authentication được mô tả trong [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523.html#section-2.2). Việc dùng assertion không thay đổi nhu cầu chọn grant: giao dịch của bài vẫn là `grant_type=client_credentials`, không tự chuyển thành một grant ủy quyền người dùng.

Nếu chọn phương án này, kiểm thử chữ ký, client ID, audience của assertion theo cấu hình token endpoint, thời hạn ngắn, chống dùng lại theo khả năng nền tảng và xoay khóa. Không đưa khóa riêng vào image hoặc sao chép vào kho mã chỉ vì nó không còn được gọi là client secret.

Tương tự, việc xác thực client mạnh hơn không tự ràng buộc bearer access token vào máy giữ khóa. Nếu cần chống dùng lại access token tại bên nhận, thiết kế cơ chế ràng buộc token phù hợp và xác minh khả năng hỗ trợ của cả Keycloak lẫn API; đó là một lớp bảo vệ riêng.

## 13. Quan sát và xử lý sự cố M2M

### 13.1. Các tín hiệu cần có

Thu thập tối thiểu:

- Tỷ lệ thành công và thời gian đáp ứng của yêu cầu token theo client, không log credential.
- Lỗi xác thực client, thay đổi cấu hình quyền và thay đổi credential được phép thu thập.
- Tỷ lệ từ chối của API theo nhóm nguyên nhân: token, audience, scope, role và tenant.
- Tỷ lệ cache hit, số lần xin token và số lần retry của workload.
- Kết quả import job cùng mã tương quan, chủ thể máy và tenant đã xác minh.

Không dùng token, secret hoặc payload nghiệp vụ nhạy cảm làm nhãn metric. Với danh tính máy, sự kiện thường có ý nghĩa theo client, workload và đợt triển khai; không trông chờ MFA hoặc phiên đăng nhập trình duyệt của con người để giải thích mọi truy cập.

### 13.2. Bảng chẩn đoán nhanh

| Quan sát | Điểm kiểm tra |
| --- | --- |
| Client không lấy được token | Đúng realm, client authentication, service account enabled, credential và phương thức xác thực |
| Lấy token được nhưng thiếu role | Service Account Roles, role scope mappings, scope thật sự được áp dụng và role mapper |
| Thiếu audience | Audience mapper, optional scope có được yêu cầu không và các mapper kế thừa |
| API báo 401 | Chữ ký, issuer, audience, thời gian, nguồn khóa và loại token |
| API báo 403 | Scope, client role, danh tính máy được phép và điều kiện tài nguyên |
| Chỉ một replica lỗi sau xoay | Phiên bản secret ở replica đó, cơ chế reload và token cache |
| Số request token tăng đột biến | Cache key, token expiry, single-flight, jitter và retry |
| Job trùng sau sự cố mạng | Hợp đồng idempotency và trạng thái yêu cầu trước khi retry |

Đây là nhóm nguyên nhân để điều tra, không phải quy tắc mã HTTP tuyệt đối cho mọi API. Ghi hợp đồng lỗi của hệ thống cụ thể để vận hành không nhầm lỗi quyền với lỗi khả dụng.

Khi nghi credential bị lộ, xác định client và nơi giữ secret, ngăn cấp token mới theo phạm vi cần thiết, thay credential, kiểm tra truy cập đã xảy ra và đánh giá token còn sống. Không chỉ xoay secret rồi kết luận toàn bộ quyền truy cập cũ đã chấm dứt.

## 14. Sản phẩm bàn giao và tiêu chí hoàn tất

Bài làm cần có bảng quyền, danh sách client và role, liên kết scope, cấu hình audience, phương thức giữ credential và kết quả ma trận kiểm thử. Lưu payload tổng hợp hoặc đã che cùng phiên bản cấu hình; không lưu secret hay bearer token thật trong tài liệu chung.

Nêu rõ điều gì đã chạy thật: chỉ lấy token, đã gọi API, đã kiểm tra tenant, đã xoay credential hay đã kiểm tra retry. Một token có role đúng chưa chứng minh API thực thi quyền đó.

Bài hoàn tất khi `catalog-sync-lab` có thể nhập dữ liệu đúng tenant bằng danh tính của chính nó, mọi thao tác ngoài phạm vi bị từ chối, credential có thể được thay theo kế hoạch và workload xử lý vòng đời token mà không cần mật khẩu người dùng hay tài khoản quản trị dùng chung.