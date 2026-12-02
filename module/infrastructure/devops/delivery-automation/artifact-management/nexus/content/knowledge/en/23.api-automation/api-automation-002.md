# Xác thực và phân quyền cho công cụ gọi REST API

> **Chương:** API và tự động hóa  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Thiết kế xác thực và authorization cho REST API của Sonatype Nexus Repository; chọn credential theo client, cấp least privilege cho từng endpoint, quản lý service account/token, kiểm thử lỗi HTTP và vận hành credential trong CI/CD. Hostname, account, repository và token trong ví dụ đều là giả định.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:
1. Tìm và sử dụng API Reference/OpenAPI của đúng Nexus instance.
2. Phân biệt authentication (AuthN) và authorization (AuthZ) trong REST request.
3. Chọn Basic authentication, user token hoặc service account token theo version, edition và khả năng client.
4. Hiểu role/privilege mà endpoint REST yêu cầu, kể cả khi endpoint không phải repository view.
5. Tạo account automation riêng và cấp role có scope tối thiểu.
6. Gọi REST API bằng curl, script và CI secret injection mà không làm lộ credential.
7. Phân biệt 401, 403, 404, 409, 400 và 5xx khi điều tra API.
8. Quản lý vòng đời token: tạo, lưu, rotate, revoke và audit.
9. Kiểm tra quyền dương tính/âm tính trước khi đưa automation vào production.
10. Xử lý pagination, rate limit, retry và thay đổi API theo phiên bản.

**Nguyên tắc:** xác thực chứng minh request dùng danh tính nào; phân quyền quyết định danh tính đó được gọi endpoint nào và thực hiện hành động gì. Biết URL API không đồng nghĩa có quyền sử dụng API.

## 2. REST API trong Nexus Repository

Nexus cung cấp REST API để automation tìm kiếm asset/component, đọc trạng thái repository, quản lý repository, upload/download theo format, quản lý security và phối hợp quy trình phát hành.

API reference là hợp đồng kỹ thuật cho từng instance/version. Đường dẫn OpenAPI thường có dạng:

```text
https://nexus.example.com/service/rest/swagger.json
```

Có thể mở Swagger UI từ mục **API** trong Nexus One UI hoặc **Settings → System → API** trong Classic UI. Theo Sonatype, file swagger.json có thể tải từ instance mà không cần privilege; để mở API view trong UI cần nx-settings-read. API view liệt kê API và ví dụ; người dùng chỉ thực thi được endpoint mà họ có quyền. [Sonatype — Automation](https://help.sonatype.com/en/automation.html)

### 2.1. Luôn dùng API reference của instance đang chạy

Trước khi viết script:
1. Xác nhận Nexus version, edition và deployment type.
2. Mở API Reference của instance.
3. Tìm endpoint theo chức năng: search assets, repositories, components hoặc security.
4. Ghi HTTP method, path, query/path parameters, body schema và response.
5. Đọc phần permissions/required privileges nếu endpoint công bố.
6. Gửi request thử bằng account test.
7. Kiểm tra API có trong release đang cài và phù hợp license/edition.

Không copy endpoint hoặc JSON body từ phiên bản khác rồi giả định tương thích. Endpoint mới có thể không tồn tại trên Nexus cũ; API theo license có thể có phạm vi khác.

### 2.2. Đường dẫn API và URL repository là hai loại endpoint

| Loại endpoint | Ví dụ | Mục đích |
|---|---|---|
| REST management API | /service/rest/v1/repositories | Đọc hoặc quản lý cấu hình repository |
| REST search API | /service/rest/v1/search | Tìm component/asset theo điều kiện |
| REST asset API | /service/rest/v1/assets | Liệt kê hoặc thao tác asset theo API hỗ trợ |
| Repository protocol URL | /repository/maven-public/ | Maven client resolve artifact |
| Docker/OCI registry endpoint | Registry host và repository path | Docker/OCI client pull/push |
| Raw content URL | /repository/raw-releases/path/file.zip | GET/PUT file theo Raw format |

Một số thao tác upload/download dùng repository protocol endpoint, không phải REST management endpoint. Xác định đúng loại endpoint trước khi thiết kế role.

## 3. AuthN và AuthZ trong một REST request

```mermaid
sequenceDiagram
  participant Client as Script / CI job
  participant N as Nexus Repository
  participant I as Identity / Realm
  participant P as Privilege evaluator
  Client->>N: HTTPS request + credential
  N->>I: Authenticate identity
  I-->>N: Principal / token identity
  N->>P: Check endpoint and action privileges
  P-->>N: Allow or deny
  alt Allowed
    N-->>Client: 2xx + response body
  else Denied
    N-->>Client: 401 or 403
  end
```

- **Authentication (AuthN):** Nexus xác định principal từ credential và realm.
- **Authorization (AuthZ):** Nexus kiểm tra role/privilege đối với API operation, repository, format hoặc resource.
- **Transport security:** HTTPS/TLS bảo vệ credential và dữ liệu trong lúc truyền.

Một token hợp lệ không tự có quyền admin. Một role có privilege đúng cũng không tác dụng nếu credential sai, token hết hạn hoặc authentication realm chưa được bật.

| Thành phần | Trách nhiệm |
|---|---|
| User | Danh tính con người hoặc account được quản lý trong Nexus/identity provider |
| Service account | Danh tính automation, tách khỏi thao tác cá nhân |
| Realm | Cơ chế xác thực Nexus chấp nhận |
| Role | Tập privilege được gán cho user/service account |
| Privilege | Cho phép hành động trên API hoặc repository resource |
| Token | Bí mật đại diện credential theo cơ chế cụ thể |
| Audit event | Dấu vết hành động bảo mật/quản trị được ghi nhận |

## 4. Chọn phương thức xác thực

| Phương thức | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Basic với user/password | API client hỗ trợ HTTP Basic | Dễ cấu hình nhưng phải bảo vệ password |
| User token | Instance bật chức năng user token | Là token pair của user, không phải service account token |
| Service account token | Nexus hỗ trợ feature, automation cần identity/role riêng | Có tên, role, expiration; token value chỉ hiện một lần |
| Bearer token | Client gửi Authorization header và token/API hỗ trợ | Xác minh đúng token type và endpoint |
| Anonymous | Chỉ endpoint public đã duyệt | Không dùng cho API ghi hoặc quản trị |

### 4.1. Basic authentication

HTTP Basic gửi username/password trong Authorization header dưới dạng Base64. Base64 không phải mã hóa; chỉ dùng qua HTTPS.

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "https://nexus.example.com/service/rest/v1/search?repository=maven-public"
```

Không truyền credential literal vào script, source control hoặc command history. Trong CI, đọc từ secret manager/environment được bảo vệ. Hạn chế log verbose có thể in request header hoặc thông tin nhạy cảm.

### 4.2. User token

User token là credential gắn với user, nếu tính năng đó có trong cấu hình/version đang chạy. Dùng theo hướng dẫn đúng instance/client; không mặc định mọi Nexus deployment đều bật user token hoặc dùng cùng cách cấu hình.

Nếu user rời tổ chức hoặc đổi vai trò, review role assignment và token lifecycle. Token của user không phải danh tính automation độc lập nếu policy yêu cầu ownership riêng cho pipeline.

### 4.3. Service Account Tokens

Sonatype ghi nhận **Service Account Tokens là tính năng mới từ Nexus Repository 3.97.0** cho deployment/edition được hỗ trợ. Token là bearer credential có tên, gắn một role và có thể đặt expiration. Self-hosted cần bật **ServiceAccountRealm** trong **Security → Realms**; Nexus Cloud theo tài liệu đã bật realm. Xác nhận license/edition trên instance. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

Các điểm quan trọng:
- Token có dạng sat.<value>.
- Quyền hiệu lực đến từ role gán cho service account token.
- Có thể dùng Basic: service account name là username, token là password.
- Có thể dùng Bearer nếu API/client hỗ trợ Authorization header.
- Token value chỉ hiển thị một lần khi tạo; lưu ngay vào secret manager.
- Ưu tiên token có thời hạn; hạn chế Never expire.
- Thu hồi token khi job/owner không còn nhu cầu hoặc khi nghi bị lộ.

Ví dụ Bearer:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $NEXUS_SERVICE_TOKEN" \
  "https://nexus.example.com/service/rest/v1/repositories"
```

Ví dụ Basic:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_SERVICE_TOKEN" \
  "https://nexus.example.com/service/rest/v1/repositories"
```

Dùng Bearer chỉ khi endpoint và client hỗ trợ. Với format mà standard client không gửi Bearer, cấu hình token như password trong Basic auth theo bảng hỗ trợ của Sonatype.

### 4.4. Phân biệt token authentication và API key

Không tự đặt token vào query string hoặc field API key chỉ vì client có chỗ nhập credential. Ví dụ với NuGet, Sonatype hướng dẫn dùng service account token làm password trong credential flow; không đưa vào --api-key hoặc X-NuGet-ApiKey. Endpoint/client phải theo cách xác thực được tài liệu format quy định. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

## 5. Authorization: quyền API đến từ đâu?

Một endpoint REST có thể yêu cầu privilege riêng, không chỉ repository view privilege. Ví dụ:
- Đọc/tìm kiếm component hoặc asset.
- Đọc repository configuration.
- Tạo/cập nhật/xóa repository.
- Quản lý user, role, realm hoặc token.
- Upload component vào hosted repository.
- Xóa asset/component cụ thể.
- Quản lý task hoặc system settings.

Không suy ra quyền endpoint chỉ từ HTTP method. GET có thể đọc thông tin nhạy cảm; POST có thể tìm kiếm hoặc tạo tài nguyên; DELETE có thể ảnh hưởng artifact đã phát hành.

### 5.1. Repository view và API administration privilege

| Nhóm | Ví dụ dạng privilege | Mục đích |
|---|---|---|
| Repository view | nx-repository-view-<format>-<repo>-read | Đọc artifact/repository content |
| Repository write | ...-add, ...-edit, ...-delete | Publish, cập nhật hoặc xóa theo endpoint/format |
| Repository administration | nx-repository-admin-... | Tạo/sửa cấu hình repository |
| Settings/system | nx-settings và privilege system liên quan | Cấu hình hoặc đọc setting được bảo vệ |
| Service account token management | nx-sa-viewer, nx-sa-admin | Xem/quản lý token theo feature |
| Endpoint-specific | ID hiển thị trong API Reference | Quyền chuyên biệt theo API |

Consumer tìm và tải artifact thường cần read/browse trên repository/group. Script tạo repository cần repository administration privilege tương ứng; repository view add không tự biến thành quyền tạo repository.

### 5.2. Đọc permission trước khi triển khai

Trong API Reference/Swagger:
1. Mở endpoint.
2. Xem method/path và mô tả operation.
3. Tìm mục Permissions/Required privileges nếu có.
4. Đối chiếu privilege ID với Security → Privileges/Roles trên instance.
5. Kiểm tra account có role cung cấp privilege đó hay không.
6. Test endpoint bằng account giới hạn.
7. Lưu endpoint + required privilege trong tài liệu automation.

Nếu API reference không nêu permission rõ, kiểm thử bằng role lab và log Nexus; không cấp admin toàn cục để thử.

## 6. Tìm endpoint và thử API bằng Swagger

Swagger UI giúp khám phá schema và permission: xem method/path/parameter/body, response schema, thực thi bằng account lab nếu được phép, tải OpenAPI để sinh client và đối chiếu endpoint theo version.

OpenAPI có thể lấy tại /service/rest/swagger.json; API UI nằm ở mục API của Nexus One UI hoặc Settings → System → API của Classic UI. API view trong UI yêu cầu nx-settings-read, nhưng file Swagger có thể tải mà không cần privilege đó. [Sonatype — Automation](https://help.sonatype.com/en/automation.html) [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html)

### 6.1. Tải API contract

```bash
NEXUS_URL="https://nexus.example.com"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/swagger.json" \
  -o nexus-openapi.json
```

File OpenAPI có thể chứa endpoint theo version/edition. Dùng làm đầu vào contract review, không tự động coi mọi operation đều khả dụng trên mọi instance.

### 6.2. Search API mẫu

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/search?repository=maven-public"
```

Tìm theo coordinates hoặc query parameters phải căn cứ API Reference của instance. Không đoán tên query parameter/body. Response có thể có continuation token; xử lý trang kế tiếp theo schema thay vì giả định mọi kết quả nằm trong một response.

## 7. Cấp role riêng cho từng automation

Mỗi integration nên có identity và role phản ánh đúng nhiệm vụ.

| Automation | Nhiệm vụ | Quyền ví dụ |
|---|---|---|
| Inventory reader | Liệt kê repository/asset | Read/search privileges cần thiết |
| Maven consumer | Resolve dependency | Read/browse trên Maven group |
| Docker pull job | Pull image | Read trên Docker group |
| Release publisher | Deploy package | Add vào hosted được chỉ định |
| Repository provisioner | Tạo/sửa repository | Repository administration privileges cần thiết |
| Security token manager | Tạo/revoke service token | Service account token management |
| Cleanup automation | Xóa artifact theo policy | Delete/task privileges được duyệt |

Không dùng một super-user cho mọi automation. Inventory reader không nên có quyền xóa asset; publisher không nên có quyền tạo user hoặc sửa realm.

**ROLE_NEXUS_INVENTORY_READER**
- Đọc repository metadata mà inventory job cần.
- Search/list assets theo scope.
- Không add/edit/delete.
- Không đọc security secrets hoặc quản lý user/token.

**ROLE_NEXUS_MAVEN_PUBLISHER**
- Add vào maven-releases được chỉ định.
- Read nếu pipeline cần verify/readback.
- Không delete hoặc quản trị repository nếu không có use case.

**ROLE_NEXUS_REPOSITORY_PROVISIONER**
- Chỉ cấp repository administration privileges cần để tạo/cập nhật loại repository được phép.
- Không mặc định cấp security admin/system admin.
- Dùng change approval trước khi script thay đổi production.

Tên role và privilege chính xác phụ thuộc Nexus instance. Tạo role trong Security → Roles, gắn privilege rồi gán role cho service account theo hướng dẫn phiên bản.

## 8. REST API quản lý Service Account Token

Trong Nexus hỗ trợ feature Service Account Tokens, token management có REST endpoint riêng dưới:

```text
/service/rest/v1/security/service-account-tokens
```

Tài liệu Sonatype nêu thao tác và privilege tương ứng:

| Method | Endpoint | Privilege |
|---|---|---|
| GET | /v1/security/service-account-tokens | nexus:service-accounts:read |
| POST | /v1/security/service-account-tokens | nexus:service-accounts:create |
| DELETE | /v1/security/service-account-tokens/{id} | nexus:service-accounts:delete |

Đây là endpoint quản lý token, không phải endpoint đọc artifact. Chỉ token administrator/automation được duyệt mới nên có các privilege này. Đối chiếu API Reference của version hỗ trợ. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

Token service account có role riêng. Tách quyền:
- Người tạo/quản lý token cần quyền quản lý token.
- Token được tạo cần role chứa quyền nghiệp vụ automation thực hiện.
- Không cấp nx-sa-admin cho token chỉ dùng tải Maven dependency.
- Token quản lý token không mặc nhiên cần quyền publish artifact.

Sonatype mô tả privilege UI nx-sa-viewer và nx-sa-admin cho thao tác xem/quản lý token. Phân biệt privilege UI/role và permission REST endpoint theo API Reference.

## 9. Gọi API an toàn từ script và CI/CD

### 9.1. Không hardcode secret

Không đưa password/token vào source control, Dockerfile/image layer, command literal/history, URL query string, log debug hoặc artifact build.

Dùng secret store của CI, inject environment variable hoặc file tạm có quyền hạn chế. Mask secret trong log; không bật trace shell ở đoạn xử lý credential.

### 9.2. Mẫu shell có kiểm tra lỗi

```bash
set -euo pipefail

test -n "$NEXUS_URL"
test -n "$NEXUS_API_USER"
test -n "$NEXUS_API_PASSWORD"

curl --fail-with-body \
  --silent \
  --show-error \
  --retry 2 \
  --retry-delay 2 \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories"
```

Skeleton này cần HTTPS và hostname được client trust; endpoint phải có trong version đang chạy; retry chỉ dành cho lỗi tạm thời phù hợp; không retry vô hạn 401/403/400. Redact response/log có thể chứa dữ liệu nhạy cảm. Phân biệt lỗi transport, HTTP và JSON parse.

### 9.3. Mẫu Python

```python
import os
import requests
from requests.auth import HTTPBasicAuth

base_url = os.environ["NEXUS_URL"].rstrip("/")
username = os.environ["NEXUS_API_USER"]
password = os.environ["NEXUS_API_PASSWORD"]

session = requests.Session()
session.auth = HTTPBasicAuth(username, password)
session.headers.update({"Accept": "application/json"})
session.verify = True  # Use OS trust or a verified CA bundle.

url = f"{base_url}/service/rest/v1/repositories"
response = session.get(url, timeout=(5, 30))

if response.status_code in (401, 403):
    raise RuntimeError(
        f"Nexus denied the request: HTTP {response.status_code}"
    )

response.raise_for_status()
repositories = response.json()

for repository in repositories:
    print(repository.get("name"), repository.get("format"), repository.get("type"))
```

Không đặt verify=False để bỏ qua certificate validation. Nếu dùng private CA, cấu hình CA bundle đã xác minh. Với service account token, thay Basic/Bearer theo đúng hướng dẫn token và client.

## 10. Pagination, retry và idempotency

### 10.1. Pagination

Một số list/search endpoint dùng continuation token hoặc page parameter. Kiểm tra response schema:
- Nếu response trả continuationToken, gửi token trong request kế tiếp theo API Reference.
- Dừng khi token rỗng/null hoặc API chỉ định không còn trang.
- Không giả định page size cố định.
- Tránh chạy song song nhiều trang nếu token phụ thuộc cursor tuần tự.
- Ghi tổng số item, số trang và thời điểm inventory.

```text
GET page 1 → items + continuationToken
GET page 2 with continuationToken → items + next token
...
Stop when continuationToken is absent
```

### 10.2. Retry

- Có thể retry 429/502/503/504 theo backoff và Retry-After nếu có.
- Timeout/connection reset có thể retry có giới hạn.
- Không retry mãi 400, 401, 403 hoặc lỗi schema.
- 409 cần đọc nội dung để biết xung đột có thể giải quyết hay không.

Với POST tạo tài nguyên, timeout sau khi server đã xử lý có thể khiến client không biết tài nguyên đã được tạo chưa. Trước khi retry, tìm tài nguyên theo tên/ID để tránh tạo trùng. Không tự giả định POST idempotent.

### 10.3. URL encoding và Nexus 3.81+

Nexus Repository chuyển sang Jetty 12 từ phiên bản 3.81.0; URL parsing chặt hơn, request malformed có thể trả 404 dù có thể được chấp nhận ở bản cũ. Theo Sonatype, dấu ngoặc kép trong query parameter cần percent-encode thành %22; tốt hơn là gửi giá trị không có dấu quote nếu schema cho phép.

```text
repository=maven-releases
```

Nếu API yêu cầu value có quote literal:

```text
repository=%22maven-releases%22
```

URL encode query parameters theo RFC 3986 và dùng URL builder thay vì ghép chuỗi thủ công. [Sonatype — Automation](https://help.sonatype.com/en/automation.html)

## 11. Kiểm thử authorization bằng positive và negative test

Không chỉ kiểm tra request được phép. Phải xác nhận request ngoài scope bị từ chối.

| Principal | API đọc cần thiết | API ghi được chỉ định | API xóa/quản trị |
|---|---|---|---|
| Inventory reader | Allow | Deny | Deny |
| CI consumer | Allow trong repository scope | Deny | Deny |
| CI publisher | Readback cần thiết | Allow trên hosted được chỉ định | Deny mặc định |
| Repository provisioner | Read cấu hình cần thiết | Allow thao tác repo được duyệt | Theo change scope |
| Token administrator | Quản lý token | Tạo/revoke theo quyền | Không mặc định publish artifact |

**Positive test**
1. Đăng nhập bằng account automation.
2. Gọi endpoint mà workflow yêu cầu.
3. Kiểm tra status 2xx và response schema.
4. Kiểm tra dữ liệu trả về nằm trong scope mong đợi.
5. Ghi principal, endpoint, method và timestamp.

**Negative test**
1. Gọi endpoint ngoài repository scope.
2. Thử POST/PUT/DELETE ngoài nhiệm vụ.
3. Thử đọc security/system data không được cấp.
4. Thử dùng token đã revoke trong lab.
5. Thử credential sai/hết hạn.
6. Xác nhận request bị từ chối và không tạo side effect.

Không test delete trên production artifact thật. Dùng repository lab hoặc tài nguyên có thể loại bỏ an toàn.

| Status | Ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| 400 Bad Request | Body/query/header không hợp lệ | Schema, encoding, required field |
| 401 Unauthorized | Thiếu/sai credential, token hết hạn/revoke hoặc realm | Auth header, realm, credential |
| 403 Forbidden | Identity hợp lệ nhưng thiếu privilege hoặc policy chặn | Role, privilege, scope, endpoint |
| 404 Not Found | Sai path/ID hoặc resource không tồn tại; có thể hạn chế tiết lộ | API version, URL, repository/path |
| 409 Conflict | Trạng thái xung đột hoặc redeploy policy | Response body, component state |
| 429 Too Many Requests | Rate limit | Backoff, Retry-After, token/client |
| 5xx | Server/upstream failure | Nexus logs, task, database, remote health |

Status code không tự chỉ ra nguyên nhân. Đọc response body, request/log correlation và endpoint permission trước khi sửa role.

## 12. Audit và vòng đời credential

Mỗi automation credential cần owner, mục đích, role/privilege, repository scope, token ID/name (không lưu secret value), ngày tạo/expiration/last used nếu có, nơi lưu secret, quy trình rotate/revoke, người phê duyệt và ngày review tiếp theo.

Với Service Account Tokens, Sonatype mô tả audit event khi token được tạo, revoke hoặc dọn do hết hạn; cleanup task mặc định chạy hằng ngày theo tài liệu. Token value là secret và chỉ hiển thị khi tạo. Không phụ thuộc audit log để khôi phục token value sau khi mất. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html)

### 12.1. Rotation

1. Tạo token mới với role tương đương hoặc hẹp hơn.
2. Cập nhật secret store của job.
3. Chạy smoke test endpoint read-only/operation an toàn.
4. Chuyển job sang token mới.
5. Xác minh last-used/audit hoặc job success.
6. Revoke token cũ.
7. Xác nhận token cũ không còn authenticate.
8. Cập nhật inventory và ngày review.

Không revoke token cũ trước khi biết mọi consumer đã chuyển, trừ khi đang xử lý compromise.

### 12.2. Khi token bị lộ

1. Revoke token ngay theo incident authority.
2. Tạm dừng workflow publish nếu credential có quyền ghi.
3. Xác định token owner, role, endpoint, thời gian và repository ảnh hưởng.
4. Review audit/request logs và artifact xuất bản trong khoảng thời gian đó.
5. So digest với release evidence.
6. Tạo token mới có scope hẹp sau khi xử lý nguyên nhân.
7. Kiểm tra source/log/runner để loại bỏ secret bị lộ.
8. Ghi incident timeline và remediation.

Không chỉ xóa secret khỏi commit mới: token đã lộ phải được revoke/rotate vì history, cache và log có thể còn bản cũ.

## 13. Lỗi automation thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Swagger mở được nhưng endpoint 403 | API view không đồng nghĩa quyền operation | Đọc required privileges và gán role tối thiểu |
| REST API trả 401 trong CI | Secret không inject, token sai/expired hoặc realm chưa active | Kiểm tra secret mapping, auth method, realm |
| GET hoạt động nhưng POST bị 403 | Role chỉ có read; endpoint cần add/admin | Kiểm tra privilege của operation |
| Có repository view add nhưng tạo repo 403 | Endpoint cần repository administration privilege | Dùng quyền admin đúng scope |
| Service token không authenticate | Feature/version/edition không hỗ trợ hoặc realm chưa active | Xác minh 3.97+, entitlement và realm |
| Bearer 401 nhưng Basic chạy | Client/format không hỗ trợ Bearer hoặc header sai | Dùng Basic theo format support matrix |
| Search chỉ trả một phần | Không theo continuation token | Pagination theo response schema |
| Query trả 404 sau upgrade | URL encoding không đúng Jetty 12 | Encode theo RFC 3986 |
| POST retry tạo tài nguyên trùng | Request đầu đã xử lý trước timeout | Search/GET kiểm tra trước retry |
| 429 khi inventory lớn | Rate limit hoặc concurrency quá cao | Giới hạn concurrency, backoff |
| Script in token ra log | Debug/trace hoặc command echo | Mask secret và tắt trace |
| Token vẫn có quyền sau khi bỏ role user | Token/service account có role assignment riêng | Review role token và revoke/rotate |

## 14. Lab: REST automation với least privilege

**Bối cảnh:** cần một job inventory đọc repository và một job publisher upload vào hosted. Hai job dùng credential riêng.

### A — Khám phá API

1. Ghi Nexus version/edition của lab.
2. Mở API Reference hoặc tải /service/rest/swagger.json.
3. Tìm endpoint list repositories và search assets.
4. Ghi method, path, query, response schema và required privileges.
5. Không gọi endpoint create/delete trong bước khám phá.

### B — Reader role

1. Tạo role chỉ có privilege đọc cần cho inventory.
2. Gán cho user/service account test.
3. Gọi list/search API.
4. Thử create/update/delete repository và xác nhận bị từ chối.
5. Lưu status và response.

### C — Publisher role

1. Tạo hosted repository lab.
2. Tạo role publisher chỉ có quyền add vào repository đó và readback nếu cần.
3. Gọi upload flow đúng format.
4. Thử publish vào repository khác và xác nhận bị từ chối.
5. Thử API quản trị user/role và xác nhận bị từ chối.

### D — Token

Nếu Nexus edition/version hỗ trợ Service Account Tokens:
1. Bật realm theo hướng dẫn.
2. Tạo token lab với role reader hoặc publisher phù hợp.
3. Lưu token vào secret store lab.
4. Thử Basic và Bearer khi client/format hỗ trợ.
5. Revoke token, kiểm tra request mới bị 401.
6. Ghi audit event.

Nếu instance không hỗ trợ feature này, dùng credential mechanism được tổ chức phê duyệt và ghi rõ giới hạn; không tự bật feature trên production chỉ để hoàn thành lab.

Bảng kết quả:

```text
Nexus version / edition: _________________________________
API Reference version: ____________________________________
Automation name / owner: _________________________________
Principal / service account: ______________________________
Authentication method: ___________________________________
Token type / expiry (không ghi token value): ______________
Endpoint + HTTP method: ___________________________________
Required privileges: ______________________________________
Assigned role: ____________________________________________
Positive test status: _____________________________________
Negative test status: _____________________________________
Pagination / retry behavior: ______________________________
Secret store reference: ___________________________________
Rotation / revoke owner: __________________________________
Audit evidence / review date: _____________________________
```

## 15. Câu hỏi tự kiểm tra

1. AuthN và AuthZ khác nhau thế nào trong một REST request?
2. Vì sao API Reference của đúng Nexus instance quan trọng?
3. swagger.json và Swagger UI khác nhau ở quyền truy cập nào?
4. Repository protocol URL khác REST management endpoint thế nào?
5. Khi nào dùng Basic và khi nào có thể dùng Bearer?
6. Vì sao Base64 trong Basic không thay thế TLS?
7. Service Account Tokens được giới thiệu từ Nexus version nào theo tài liệu hiện hành?
8. ServiceAccountRealm cần cấu hình thế nào trên self-hosted instance?
9. Service account token nhận quyền từ đâu?
10. Vì sao token value phải được lưu ngay khi tạo?
11. Endpoint REST nào dùng để quản lý service account token?
12. Vì sao quyền đọc repository không đủ để tạo repository mới?
13. Required privileges nên tìm ở đâu trước khi code?
14. Vì sao POST cần chú ý idempotency sau timeout?
15. Pagination token cần xử lý thế nào?
16. 401, 403, 404, 409 và 429 khác nhau ra sao?
17. Vì sao phải có negative test cho publisher?
18. Token rotation an toàn nên theo thứ tự nào?

## 16. Tài liệu tham khảo chính thức

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html) — OpenAPI endpoint, Swagger UI, URL parsing và Jetty 12.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — operation, schema, parameter và API permissions theo version.
3. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — feature từ Nexus 3.97.0, realm, Basic/Bearer, privilege, lifecycle và format support.
4. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html) — authentication realms, anonymous, local/external authentication và user token.
5. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — quyền repository và system.
6. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — tạo role và gắn privilege.
7. [Sonatype — Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html) — least privilege và bảo vệ Nexus.
8. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods và status codes.
9. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — mô tả API contract.

> **Tiêu chí hoàn thành:** automation khám phá được API contract của đúng instance; xác thực qua HTTPS bằng credential/token được hỗ trợ; role chỉ có privilege cho endpoint và repository cần thiết; positive/negative tests đạt; pagination/retry đúng; token được lưu, rotate, revoke và audit mà không xuất hiện trong source hoặc log.
