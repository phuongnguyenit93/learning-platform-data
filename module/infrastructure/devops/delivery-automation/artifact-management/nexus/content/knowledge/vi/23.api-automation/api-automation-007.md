# Tạo hoặc cập nhật repository bằng API có kiểm tra trạng thái hiện tại

## Mục tiêu bài học

Một Nexus Repository thường có nhiều repository phục vụ các team và pipeline khác nhau: Maven hosted cho release nội bộ, Maven proxy cho upstream, npm group cho consumer, Docker hosted cho image đã phê duyệt, Raw hosted cho bundle phát hành. Khi môi trường dev, staging và production cần cấu hình giống nhau, thao tác tạo repository thủ công dễ gây lệch tên, Blob Store, remote URL, member order, deployment policy hoặc cleanup policy.

Nexus Repository cung cấp REST API để đọc và quản lý cấu hình repository. Một automation tốt phải **đọc trạng thái hiện tại trước**, so sánh với cấu hình mong muốn, chỉ tạo/cập nhật khi cần và xác minh lại sau thay đổi. Đây là cách giảm thao tác lặp, tránh tạo repository trùng và giữ thay đổi có thể audit.

Bài thuộc chương **API và tự động hóa** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong build/release. Sau bài học, bạn có thể:

- Tìm OpenAPI/Swagger chính xác từ Nexus instance đang vận hành.
- Phân biệt endpoint liệt kê repository, đọc cấu hình chi tiết, tạo, cập nhật và xóa.
- Viết quy trình GET → compare → POST/PUT → GET verify có tính idempotent.
- Tạo Maven hosted bằng REST API và hiểu khác nhau giữa POST create với PUT update.
- Tránh ghi đè field cấu hình ngoài phạm vi automation quản lý.
- Xử lý race condition, HTTP status, timeout và response không rõ kết quả.
- Upload/download component qua API riêng và phân biệt với repository configuration API.
- Duyệt component/asset nhiều trang bằng continuationToken.
- Dùng health endpoint, audit evidence và least-privilege service account trong CI/CD.
- Kiểm thử drift, rollback và destructive operation có phê duyệt.

> **Phạm vi:** Nexus Repository 3.x Self-Hosted và REST API hiện hành. Endpoint, payload, privilege, response code và tính năng tùy phiên bản/edition. Luôn lấy OpenAPI từ chính instance tại /service/rest/swagger.json hoặc API tab của UI; không copy payload của một format sang format khác. Các hostname, repository và credential trong ví dụ là giả định.

## 1. Tư duy desired state và idempotency

Automation quản lý repository nên mô tả **desired state**: repository nào phải tồn tại, format/type, trạng thái online, Blob Store, remote URL, member list, write policy và các setting cần thiết. Job đọc actual state trước khi quyết định hành động.

Một thao tác idempotent có thể chạy lặp lại mà không tạo thêm side effect ngoài ý muốn. Nếu repository đã tồn tại và cấu hình đã đúng, chạy lại job không tạo repository mới hoặc gửi update vô ích. Nếu repository thiếu, job tạo nó. Nếu repository tồn tại nhưng lệch một field thuộc phạm vi quản lý, job cập nhật có kiểm soát và đọc lại để xác minh.

~~~mermaid
flowchart TD
    Start["CI / Automation starts"] --> Spec["Load desired repository spec"]
    Spec --> Discover["GET current repository"]
    Discover --> Exists{"Repository exists?"}
    Exists -->|No| Create["POST create"]
    Exists -->|Yes| Compare["Normalize and compare managed fields"]
    Compare --> Same{"Desired state matches?"}
    Same -->|Yes| Noop["No change: idempotent success"]
    Same -->|No| Approve{"Update allowed by policy?"}
    Approve -->|No| Drift["Report drift for review"]
    Approve -->|Yes| Update["PUT update"]
    Create --> Verify["GET full configuration"]
    Update --> Verify
    Verify --> Match{"Postcondition matches?"}
    Match -->|Yes| Done["Record audit evidence"]
    Match -->|No| Fail["Fail job and investigate"]
    Noop --> Done
~~~

### 1.1. Tách ba loại trạng thái

| Trạng thái | Ví dụ | Cách xử lý |
|---|---|---|
| **Desired state** | maven-internal phải là hosted, online, Blob Store default, write policy allow_once | Lưu trong Git/IaC đã review |
| **Actual state** | Nexus API trả repository đang có | Đọc bằng identity có quyền |
| **Managed fields** | Các field automation được phép quản lý | So sánh/update đúng phạm vi |

Không so sánh raw JSON trực tiếp nếu response chứa field read-only, metadata, default hoặc field vắng mặt tùy version. Chuẩn hóa JSON, chỉ chọn managed fields, chuẩn hóa kiểu/case theo schema và phân biệt null, empty list với field bị bỏ qua.

### 1.2. POST và PUT có ý nghĩa khác nhau

- POST /repositories/{format}/{type} tạo repository mới. Đây không phải thao tác idempotent; chạy lại có thể báo conflict vì tên đã tồn tại.
- PUT /repositories/{format}/{type}/{repositoryName} cập nhật cấu hình repository đã tồn tại. Dùng GET trước khi PUT để lấy full configuration theo schema và giữ các field ngoài phạm vi thay đổi.
- GET đọc trạng thái không tạo side effect.
- DELETE xóa repository; đây là thao tác phá hủy, cần kiểm tra phụ thuộc và phê duyệt riêng.

Sonatype cung cấp generic endpoints và format/type-specific endpoints cho create/get/update; chi tiết field khác nhau theo format và loại repository. (https://help.sonatype.com/en/repositories-api.html)

## 2. Khám phá API của đúng Nexus instance

### 2.1. OpenAPI là nguồn schema chuẩn

Nexus công bố OpenAPI document tại:

~~~text
https://nexus.example.org/service/rest/swagger.json
~~~

Swagger UI có thể mở từ API tab của Nexus One UI hoặc Settings → System → API trong Classic UI. Tài liệu chính thức cho biết API sử dụng OpenAPI Specification (OAS). Một số API chỉ hoạt động khi identity có privilege tương ứng. (Sonatype: https://help.sonatype.com/en/automation.html; https://help.sonatype.com/en/api-reference.html)

Trước khi viết automation:

1. Ghi nhận Nexus version/build và edition.
2. Mở Swagger/OpenAPI của chính instance.
3. Tìm endpoint theo format và type.
4. Đọc request schema, required fields, enums, response code và privilege.
5. Thử request đọc bằng service account phù hợp.
6. Lưu schema/version làm reference cho pipeline.
7. Không giả định endpoint ở tài liệu mới nhất tồn tại trên Nexus cũ.

### 2.2. Quy ước URL

Các endpoint API thường có prefix:

~~~text
https://nexus.example.org/service/rest/v1/
~~~

| Mục đích | Endpoint |
|---|---|
| Liệt kê repository user được browse | GET /service/rest/v1/repositories |
| Lấy thông tin giới hạn theo name | GET /service/rest/v1/repositories/{repositoryName} |
| Lấy cấu hình đầy đủ theo format/type/name | GET /service/rest/v1/repositories/{format}/{type}/{repositoryName} |
| Tạo Maven hosted | POST /service/rest/v1/repositories/maven/hosted |
| Đọc Maven hosted đầy đủ | GET /service/rest/v1/repositories/maven/hosted/{repositoryName} |
| Cập nhật Maven hosted | PUT /service/rest/v1/repositories/maven/hosted/{repositoryName} |
| Xóa repository | DELETE /service/rest/v1/repositories/{repositoryName} |

Các format/type khác có endpoint riêng. Ví dụ Maven API dùng path family maven; response list có thể trả format label maven2. Dùng đúng path trong Swagger, không tự suy ra endpoint bằng cách ghép chuỗi từ format label. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

### 2.3. Liệt kê repository không giống đọc full configuration

GET /service/rest/v1/repositories chỉ trả danh sách repository mà authenticated user có browse permission; kết quả không phân trang và các trường format-specific bị giới hạn. GET /service/rest/v1/repositorySettings trả settings chi tiết cho nhiều repository; endpoint format/type-specific trả cấu hình đầy đủ cho một repository. API scripts phải kiểm tra field có tồn tại trước khi truy cập, vì proxy có remoteUrl, group có memberlist và field tùy format có thể vắng mặt. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

Điểm này ảnh hưởng đến idempotency: nếu danh sách tổng quát không thấy repository, có thể identity không có browse permission hoặc repository name không đúng. Không tự động POST create ngay khi GET list không trả kết quả; dùng endpoint chi tiết với đúng identity/permission hoặc xử lý lỗi truy cập trước.

## 3. Xác thực và quyền cho automation

### 3.1. Dùng service account riêng

Tạo service identity cho job quản lý repository, ví dụ ci-nexus-configurator. Chỉ cấp quyền cần cho nhiệm vụ:

- Đọc danh sách/cấu hình repository cần quản lý.
- Tạo repository theo format/type được phép.
- Cập nhật repository cụ thể theo policy.
- Không cấp quyền upload/delete content nếu job chỉ quản lý cấu hình.
- Không cấp nx-all hoặc quyền Security Admin cho automation thông thường.

Tách identity quản lý cấu hình khỏi identity publish artifact. Nếu token cấu hình bị lộ, phạm vi ảnh hưởng sẽ nhỏ hơn khi nó không có quyền xóa dữ liệu hoặc publish package.

### 3.2. Basic authentication và token

REST API được bảo vệ bằng cơ chế authentication của Nexus instance. Nhiều ví dụ Sonatype minh họa HTTP Basic; deployment có thể dùng user token/service credential hoặc cơ chế auth đã cấu hình. Lấy thông tin từ administrator/security policy của instance.

Ví dụ curl với credential lấy từ secret store:

~~~bash
export NEXUS_URL="https://nexus.example.org"
export NEXUS_API_USER="ci-nexus-configurator"
export NEXUS_API_TOKEN="INJECT_FROM_CI_SECRET_STORE"

curl --fail --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/repositories"
~~~

Ví dụ dùng biến môi trường để minh họa; production cần bảo đảm credential không bị ghi vào shell history, process inspection, trace log hoặc debug output. Dùng secret store của CI, masking và runner ephemeral; không commit token vào Git hoặc đặt token trong URL/query string.

### 3.3. HTTP status cần diễn giải đúng

| Status | Ý nghĩa thường gặp | Hành động |
|---|---|---|
| 200 OK | GET hoặc PUT thành công và có response body | Parse body, xác minh schema |
| 201 Created | POST tạo resource thành công (tùy endpoint) | GET lại resource |
| 204 No Content | Operation thành công, không có body; thường thấy ở upload/delete một số API | Xác minh hậu điều kiện bằng GET |
| 400 Bad Request | JSON, enum hoặc field không hợp lệ | So request schema với Swagger |
| 401 Unauthorized | Credential thiếu/sai/hết hạn | Kiểm tra auth/secret |
| 403 Forbidden | Identity không đủ privilege | Kiểm tra role và action |
| 404 Not Found | Resource/route không tồn tại hoặc URL sai | Kiểm tra endpoint/version/name/encoding |
| 409 Conflict | Resource đã tồn tại hoặc trạng thái xung đột | GET lại và so desired state |
| 5xx | Nexus/proxy/server gặp lỗi | Lưu request ID/log, retry có kiểm soát |

Response code chính xác tùy endpoint và phiên bản; dùng OpenAPI instance để xác định. Không coi mọi 409 là lỗi nghiêm trọng: có thể job khác đã tạo repository cùng lúc. Chỉ bỏ qua conflict sau khi GET lại và xác nhận cấu hình đúng.

## 4. Quy trình idempotent: GET → compare → POST/PUT → verify

### 4.1. Preflight trước khi tạo

Ví dụ desired state của Maven hosted:

~~~text
format:       maven
type:         hosted
repository:   maven-internal
blob store:   default
online:       true
write policy: ALLOW_ONCE
layout:       STRICT
version:      MIXED
~~~

Đây chỉ là desired state mẫu. Blob Store, policy và format settings phải phù hợp với instance và môi trường.

Kiểm tra Nexus reachable, API version hỗ trợ endpoint, service account có quyền đọc cấu hình, Blob Store/policy đã tồn tại, repository name theo quy ước, cấu hình đã review và request body hợp lệ theo Swagger.

### 4.2. GET theo format/type/name

Với Maven hosted tên maven-internal:

~~~bash
curl --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-internal"
~~~

Kết quả trả full config theo schema Maven hosted. Nếu repository không tồn tại, endpoint có thể trả 404. Tuy nhiên 404 cũng có thể do path sai, version không hỗ trợ route hoặc reverse proxy rewrite sai; kiểm tra route trong Swagger và quyền truy cập trước khi coi đó là trạng thái absent.

### 4.3. Không tồn tại: POST create

Ví dụ Maven hosted request body theo schema tài liệu Sonatype:

~~~json
{
  "name": "maven-internal",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "allow_once"
  },
  "cleanup": {
    "policyNames": []
  },
  "component": {
    "proprietaryComponents": true
  },
  "maven": {
    "versionPolicy": "MIXED",
    "layoutPolicy": "STRICT",
    "contentDisposition": "ATTACHMENT"
  }
}
~~~

Gọi endpoint:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -X POST \
  --data-binary @maven-hosted.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted"
~~~

Ví dụ payload Maven hosted dùng để minh họa. Mỗi format/type có required fields, enum và nested settings riêng; tạo npm/Docker/Raw repository phải dùng schema tương ứng. writePolicy chấp nhận cách viết hoa/thường theo tài liệu ví dụ, nhưng các enum khác phải dùng đúng giá trị API trả về. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

### 4.4. Đã tồn tại và khớp: NO-OP

Nếu repository hiện tại có toàn bộ managed fields bằng desired state, job ghi nhận NO-OP và kết thúc thành công. Không cần gửi PUT mỗi lần chạy.

Điều này giúp giảm side effect, tránh reset field server-managed/default khác phiên bản, làm change log thể hiện thay đổi có ý nghĩa và cho phép chạy pipeline thường xuyên để phát hiện drift.

### 4.5. Đã tồn tại nhưng lệch: PUT update

Endpoint Maven hosted:

~~~text
PUT /service/rest/v1/repositories/maven/hosted/maven-internal
~~~

Trước khi PUT:

1. GET full config hiện tại.
2. Giữ mọi field cần thiết theo schema.
3. Thay đúng managed fields trong object.
4. Không đưa response metadata/read-only fields vào nếu schema không nhận.
5. Xem diff JSON đã chuẩn hóa.
6. Nếu thay đổi ảnh hưởng storage, write policy, online status hoặc client compatibility, yêu cầu review/approval.
7. PUT, rồi GET lại để xác minh.

Ví dụ curl:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -X PUT \
  --data-binary @maven-hosted-updated.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-internal"
~~~

Không giả định PUT chỉ patch các field xuất hiện trong body. Kiểm tra contract endpoint. Nếu PUT cần full configuration, gửi object đầy đủ đã merge với current state; nếu schema có semantics riêng, tuân theo OpenAPI đúng version.

### 4.6. Race condition khi nhiều job chạy cùng lúc

Hai pipeline có thể cùng GET và thấy repository chưa tồn tại. Pipeline A POST thành công; pipeline B POST sau đó nhận conflict. Cách xử lý:

1. B nhận conflict.
2. B GET lại repository chi tiết.
3. B normalize và so managed fields với desired state.
4. Nếu khớp, B coi như success/no-op.
5. Nếu khác, B báo drift/conflict và dừng để review; không tự ghi đè thay đổi của A.

Có thể dùng pipeline concurrency lock theo repository name để giảm race, nhưng lock không thay thế bước GET lại sau conflict.

## 5. Không ghi đè cấu hình ngoài phạm vi automation quản lý

Repository config có nhiều field: storage, component, format-specific, proxy, group member list, cleanup và policy. Automation chỉ sở hữu online và remoteUrl không được tự ý reset các setting khác.

### 5.1. Managed-fields allowlist

~~~yaml
repository: maven-central-proxy
format: maven
type: proxy
managedFields:
  - online
  - proxy.remoteUrl
  - proxy.contentMaxAge
  - proxy.metadataMaxAge
owner: platform-artifact-team
~~~

Đây là desired-state file nội bộ minh họa; không phải payload API Nexus. Allowlist phải do owner duyệt. Nếu field nested vắng mặt trong response, script cần phân biệt chưa cấu hình và API không trả field trong version/format này.

### 5.2. JSON merge trong code

~~~text
current = GET repository configuration
desired = load reviewed desired state

for each path in managedFields:
    currentValue = readPath(current, path)
    desiredValue = readPath(desired, path)
    compare using schema-aware normalization

if no managed field differs:
    return NO_OP

updated = deepCopy(current)
for each path in managedFields:
    setPath(updated, path, desired[path])

validate updated against instance OpenAPI schema
show/review diff
PUT updated
verify = GET repository configuration
assert all managed fields == desired
~~~

Không serialize response rồi gửi lại toàn bộ nếu response chứa password redaction, read-only fields hoặc cấu trúc không được PUT chấp nhận. Xây normalize/merge theo endpoint/schema đã pin và test trên staging.

### 5.3. Drift: sửa tự động hay chỉ báo?

| Field drift | Hành vi gợi ý |
|---|---|
| online bị tắt ngoài change | Báo owner; auto-restore chỉ khi policy cho phép |
| remoteUrl proxy thay đổi | Yêu cầu review vì thay nguồn artifact |
| memberNames group khác | Review thứ tự và quyền trước khi cập nhật |
| blobStoreName khác | Dừng và yêu cầu operator; có thể ảnh hưởng dữ liệu |
| writePolicy mở từ immutable sang redeploy | Block hoặc cần approval |
| cleanup.policyNames khác | Review vì có thể xóa artifact |
| Field UI default mới sau upgrade | So schema/version; không reset mù quáng |

## 6. Tạo proxy và group repository

### 6.1. Proxy repository

Proxy repository cần remote URL và field tùy format. Ví dụ Maven proxy:

~~~text
POST /service/rest/v1/repositories/maven/proxy
GET  /service/rest/v1/repositories/maven/proxy/maven-central-proxy
PUT  /service/rest/v1/repositories/maven/proxy/maven-central-proxy
~~~

Payload proxy Maven có phần storage, proxy, negative cache, HTTP client và Maven format settings theo schema. Không dùng payload Maven hosted ở phần trên để tạo proxy.

Sau create/update, GET lại và xác minh name, online, format/type, remoteUrl, Blob Store, cache settings, authentication/TLS và trạng thái proxy nếu được hỗ trợ.

### 6.2. Group repository

Group chứa danh sách member theo thứ tự. Ví dụ:

~~~text
POST /service/rest/v1/repositories/maven/group
GET  /service/rest/v1/repositories/maven/group/maven-public
PUT  /service/rest/v1/repositories/maven/group/maven-public
~~~

Khi cập nhật memberNames, thứ tự có thể ảnh hưởng resolve nội dung trùng coordinate. Trước PUT, đọc cấu hình hiện tại, xác định member cần thêm/bỏ và giữ thứ tự có chủ đích. Không tự sort alphabet nếu thứ tự đã phản ánh ưu tiên.

Group phải tham chiếu member đã tồn tại. Automation nên tạo theo dependency order:

~~~text
1. Create hosted/proxy members
2. GET and verify each member
3. Create/update group
4. GET group and verify member order
5. Run consumer smoke test through group URL
~~~

### 6.3. Docker repository

Docker hosted/proxy/group có thêm connector/HTTP port, repository connector hoặc routing-specific settings phụ thuộc deployment mode và version. Dùng Swagger schema của instance; không áp payload Maven. Tài liệu API ghi tên Docker repository cần lowercase khi dùng path-based routing. Sau create, kiểm tra connector/port, reverse proxy routing, TLS và Docker client login/pull/push. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

## 7. Upload component là API khác quản lý repository

Repository API tạo/cập nhật cấu hình. Component API upload package content. Không nhầm hai nhiệm vụ.

### 7.1. Upload component

Endpoint chung:

~~~text
POST /service/rest/v1/components?repository=<repositoryName>
~~~

Request thường là multipart/form-data; field phụ thuộc repository format. Ví dụ Maven upload nhiều asset:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_PUBLISH_USER:$NEXUS_PUBLISH_TOKEN" \
  -X POST \
  -F "maven2.groupId=com.example" \
  -F "maven2.artifactId=sample-lib" \
  -F "maven2.version=1.4.0" \
  -F "maven2.asset1=@./target/sample-lib-1.4.0.jar" \
  -F "maven2.asset1.extension=jar" \
  -F "maven2.asset2=@./target/sample-lib-1.4.0.pom" \
  -F "maven2.asset2.extension=pom" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases"
~~~

Tài liệu Sonatype mô tả endpoint có thể trả 204 No Content khi upload thành công; field cần thiết khác nhau theo format. Một số format không hỗ trợ component upload theo cách này hoặc có CLI/protocol riêng. Kiểm tra Components API và schema của instance. (https://help.sonatype.com/en/components-api.html)

### 7.2. Upload Raw và package format riêng

Raw file upload có thể dùng HTTP PUT tới repository path, không phải multipart Maven component form. Từng format có upload flow riêng; ví dụ PyPI dùng Twine và Cargo dùng cargo publish. Chọn client/API theo format triển khai.

### 7.3. Idempotency cho artifact upload

Component upload thường tạo nội dung và không nên gọi lại mù quáng sau timeout. Trước retry:

1. Tìm component theo repository/coordinates/version.
2. Đọc asset path/checksum.
3. So với artifact local.
4. Nếu tồn tại và checksum đúng, ghi nhận upload thành công.
5. Nếu tồn tại nhưng checksum khác, block và điều tra; không overwrite release.
6. Nếu không tồn tại, retry theo giới hạn và backoff.

Không suy ra component upload idempotent chỉ vì repository create automation đã idempotent.

## 8. Liệt kê components/assets và pagination

### 8.1. List components

Ví dụ endpoint:

~~~text
GET /service/rest/v1/components?repository=maven-central
~~~

Response có items và có thể có continuationToken. Tài liệu Sonatype nêu từ Nexus 3.74.0, assets/components API có page size mặc định 50 và không configurable. Khi token khác null, gửi tiếp đúng query ban đầu cộng continuationToken; lặp đến khi token null. (https://help.sonatype.com/en/pagination.html)

~~~mermaid
flowchart TD
    First["GET list endpoint + original filters"] --> Parse["Parse items and continuationToken"]
    Parse --> Save["Process/store current page"]
    Save --> More{"continuationToken non-null?"}
    More -->|Yes| Next["GET same filters + token"]
    Next --> Parse
    More -->|No| Complete["Pagination complete"]
~~~

### 8.2. Ví dụ shell pagination

Pseudocode minh họa, dùng jq để parse JSON:

~~~bash
next=""
while :; do
  if [ -n "$next" ]; then
    response="$(curl --fail --silent --show-error \
      --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
      --get \
      --data-urlencode "repository=maven-central" \
      --data-urlencode "continuationToken=$next" \
      "$NEXUS_URL/service/rest/v1/components")"
  else
    response="$(curl --fail --silent --show-error \
      --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
      --get \
      --data-urlencode "repository=maven-central" \
      "$NEXUS_URL/service/rest/v1/components")"
  fi

  printf '%s' "$response" | jq -c '.items[]'
  next="$(printf '%s' "$response" | jq -r '.continuationToken // empty')"
  [ -n "$next" ] || break
done
~~~

Đây là ví dụ shell. Trong job thực tế, ghi item vào file/database thay vì chỉ stdout; bảo vệ token và xử lý lỗi curl/jq; giữ nguyên mọi filter trong các trang tiếp theo. Token là opaque cursor, không tự tạo hoặc sửa.

### 8.3. Phân biệt endpoint có và không có pagination

Không phải endpoint nào cũng dùng continuationToken. Generic repository list endpoint được Sonatype mô tả là không paginated; assets/components/search APIs có pagination tùy API. Đọc schema response của endpoint cụ thể thay vì giả định mọi array cần token.

## 9. Kiểm tra trạng thái sau thay đổi

### 9.1. GET lại cấu hình repository

Sau POST/PUT, đọc lại full config theo đúng format/type/name. So sánh managed fields với desired state; kiểm tra cả field quan trọng không bị đổi ngoài ý muốn.

Postcondition tối thiểu:

- Repository name/format/type đúng.
- online đúng trạng thái mong muốn.
- Blob Store đúng.
- Hosted write policy đúng.
- Proxy remote URL và cache settings đúng.
- Group member order đúng.
- Format-specific settings đúng.
- Không có field ngoài scope bị mất/đổi.

### 9.2. Health endpoints

Nexus API Reference hiện liệt kê:

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
~~~

- /status: kiểm tra server phản hồi read request.
- /status/writable: kiểm tra server phản hồi read và write request.
- /status/check: trả kết quả system status checks.

Dùng endpoint phù hợp với mục đích; writable check không thay thế thử repository endpoint. Health check chung pass không chứng minh proxy upstream hoặc publisher role hoạt động. (Sonatype: https://help.sonatype.com/en/api-reference.html)

### 9.3. Consumer smoke test

Cuối cùng, dùng identity consumer riêng:

- Maven: resolve một coordinate từ group.
- npm: npm view hoặc cài package test qua registry URL.
- PyPI: pip index versions hoặc cài package thử.
- Docker: pull image theo tag/digest.
- Raw: GET file path và kiểm checksum.

Dùng publisher/admin identity để đọc lại không chứng minh consumer role có quyền. Dùng test artifact/coordinate an toàn, tránh upload/xóa release production chỉ để kiểm thử.

## 10. Xử lý URL, encoding và thay đổi version

Nexus Repository 3.81.0 chuyển sang Jetty 12 với quy tắc parse URL nghiêm hơn; request không đúng chuẩn có thể nhận 404 dù một số phiên bản trước từng chấp nhận. Sonatype nhắc RFC 3986: dấu ngoặc kép trong query parameter phải percent-encode %22; thông thường nên gửi giá trị không có dấu quote, ví dụ repository=maven-releases. (https://help.sonatype.com/en/automation.html)

Quy tắc:

- Dùng URL encode cho query/path segment theo RFC 3986.
- Không thêm dấu quote không cần thiết quanh parameter.
- Dùng --data-urlencode trong curl cho query data.
- Không nối raw user input vào URL.
- Xác định base URL và context path nếu Nexus sau reverse proxy.
- Không giả định API path có dấu slash thừa hoặc rewrite giống mọi ingress.

Một 404 sau upgrade có thể đến từ URL encoding/route, không nhất thiết repository bị xóa. Kiểm tra Swagger, access log và request URL thực.

## 11. Delete và các thao tác phá hủy

Repository management API có endpoint DELETE repository name; Component API có DELETE component ID; repository browse có endpoint delete folder tree trong API reference. Đây là thao tác có tác động dữ liệu, không phải cách đồng bộ drift thông thường.

Chỉ cho phép delete automation khi resource được khai báo rõ dưới dạng retirement/decommission, owner xác nhận không còn consumer/dependency, có change ticket/approval, backup/recovery plan, script xác nhận target environment và repository name, dry-run diff và audit record.

Không dùng quy tắc “repository không có trong file desired thì xóa ngay”. File cấu hình có thể thiếu do nhầm branch, lỗi merge hoặc scope không đầy đủ.

## 12. Thiết kế pipeline IaC và change control

### 12.1. Workflow khuyến nghị

~~~mermaid
flowchart TD
    Git["Reviewed desired state in Git"] --> Validate["Schema and naming validation"]
    Validate --> Plan["Read Nexus current state"]
    Plan --> Diff["Generate normalized diff"]
    Diff --> Review{"Approval required?"}
    Review -->|Yes| Approve["Approved change"]
    Review -->|No| Apply["Apply POST/PUT"]
    Approve --> Apply
    Apply --> Verify["GET and postcondition checks"]
    Verify --> Smoke["Consumer smoke test"]
    Smoke --> Audit["Store plan, diff, API status and evidence"]
    Verify -->|Fail| Stop["Stop and rollback/reconcile"]
    Smoke -->|Fail| Stop
~~~

### 12.2. Plan trước Apply

Automation nên có hai pha:

- **Plan:** GET actual state, normalize, so managed fields, hiển thị create/update/no-op/drift/destructive changes. Không mutate.
- **Apply:** chỉ thực hiện change đã được review/approved, GET lại sau đó và lưu evidence.

Plan output nêu repository name, format/type, field before/after, API endpoint/method, owner, environment và ảnh hưởng consumer.

### 12.3. Retry có kiểm soát

- Retry GET với exponential backoff cho lỗi mạng tạm thời.
- POST create timeout: GET resource trước khi quyết định POST lại.
- PUT timeout: GET full config và so desired state trước retry.
- 401/403/400: không retry vô hạn; xử lý credential/schema/permission.
- 409: GET lại để phân biệt concurrent create với conflict thật.
- 5xx: lưu request/time/correlation ID, retry có giới hạn sau khi kiểm tra trạng thái.

Không retry POST/PUT mù quáng khi chưa biết server đã commit thay đổi hay chưa.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| GET list không thấy repository | User không có browse permission hoặc endpoint chỉ trả repository user được browse | Kiểm identity/privilege; GET format/type/name |
| GET full config 404 | Sai format/type/name, endpoint không hỗ trợ hoặc URL encode sai | Xem Swagger của instance và actual URL |
| POST create 400 | Payload thiếu field/enum sai/schema khác version | Dùng Swagger và schema hiện hành |
| POST create 409 | Repository cùng tên đã tồn tại hoặc job khác vừa tạo | GET lại, so desired state |
| PUT update 400 | Thiếu required fields hoặc gửi read-only/field không hợp lệ | GET config, merge managed fields, validate schema |
| PUT thành công nhưng setting bị reset | PUT body không giữ field ngoài scope | Khôi phục config snapshot, sửa merge logic |
| 401 | Credential thiếu/sai/hết hạn hoặc scheme không đúng | Kiểm secret và auth mechanism |
| 403 | Thiếu privilege create/read/update/content upload | Cấp đúng role; tách config admin và publisher |
| Upload component trả 400 | Multipart field sai format hoặc asset metadata thiếu | Components API schema của format |
| Upload timeout, không rõ kết quả | Server có thể đã nhận component | Search/list component và so checksum trước retry |
| GET components chỉ có 50 items | Pagination continuationToken chưa xử lý | Lặp tới token null |
| Query API trả 404 sau upgrade | URL không tuân RFC 3986/quote encoding | Dùng data-urlencode, bỏ quote hoặc encode đúng |
| Proxy online nhưng smoke test fail | Route/remote auth/egress hoặc consumer permission | Kiểm repository status, outbound logs, consumer identity |
| Delete nhầm repository | Thiếu allowlist/approval | Dừng delete, recovery; bổ sung dry-run/approval |

### 13.1. Debug theo thứ tự

1. Kiểm tra exact method, URL và query.
2. Kiểm tra HTTP status và response body.
3. Kiểm tra Nexus version và Swagger.
4. Kiểm tra authentication và privilege.
5. Kiểm tra request JSON/multipart.
6. GET actual state để biết mutation đã commit chưa.
7. Kiểm tra Nexus logs và audit.
8. Retry chỉ sau khi xác định operation an toàn.

## 14. Bài tập thực hành

### Bài 1 — Tạo Maven hosted idempotent

Dùng Nexus staging:

1. GET maven/hosted/maven-internal.
2. Nếu 404 theo route hợp lệ, POST payload đã review.
3. Nếu đã tồn tại, so name, online, Blob Store, write policy và Maven format settings.
4. Nếu khớp, trả NO-OP.
5. Nếu lệch managed fields, merge và PUT.
6. GET lại xác minh.

Chạy pipeline lần thứ hai. Kết quả mong đợi là NO-OP, không gửi POST và không đổi field ngoài scope.

### Bài 2 — Race condition create

Mô phỏng hai job đồng thời tạo cùng maven-internal. Job nhận conflict phải GET lại; nếu actual state khớp thì coi thành công, nếu khác thì dừng và báo drift.

### Bài 3 — Group member order

Tạo Maven group gồm hosted nội bộ và proxy. Thêm member mới bằng PUT nhưng giữ thứ tự đã phê duyệt. Kiểm tra consumer resolve dependency qua group và job không tự sort member list.

### Bài 4 — Pagination components

Liệt kê tất cả components của repository có hơn 50 kết quả. Dùng continuationToken theo từng page, lưu component ID/path/checksum và xác nhận không bỏ sót hoặc lặp trang.

### Bài 5 — Component upload timeout

Upload component Maven test qua Components API rồi giả lập mất kết nối sau request. Trước retry, tìm lại coordinates/version và so asset checksum. Phân loại upload đã thành công, chưa có component hoặc conflict cần review.

### Bài 6 — Plan/Apply và delete guard

Viết desired state có repository create/update/no-op. Thêm repository được đánh dấu retire nhưng mặc định chỉ plan. Yêu cầu approval riêng trước DELETE; chứng minh file desired state thiếu repository không tự kích hoạt xóa.

## 15. Checklist nghiệm thu

- [ ] Đã ghi Nexus version/edition và dùng Swagger/OpenAPI của đúng instance.
- [ ] API URL, context path và reverse proxy rewrite đã xác minh.
- [ ] Service account riêng, privilege tối thiểu; không dùng nx-all/admin cho pipeline thường.
- [ ] Secret lấy từ vault/CI secret store, không lưu Git/log/URL.
- [ ] Desired state, managed fields, owner và environment được review.
- [ ] GET full config trước POST/PUT; không chỉ dựa generic list.
- [ ] Generic repository list chỉ hiển thị repository user có browse permission và không paginated.
- [ ] POST chỉ chạy khi resource absent đã xác nhận; 409 phải GET lại.
- [ ] PUT merge đủ schema/current fields; không làm mất field ngoài scope.
- [ ] Read-back xác minh postconditions sau mọi mutation.
- [ ] Proxy/group/hosted dùng đúng endpoint và request schema riêng.
- [ ] Component upload dùng Components API/client phù hợp format, khác Repository API.
- [ ] Upload timeout được kiểm actual component/checksum trước retry.
- [ ] Pagination dùng continuationToken tới khi null; giữ nguyên filters.
- [ ] URL query/path được encode RFC 3986; lưu ý Nexus 3.81.0/Jetty 12.
- [ ] Health endpoint dùng đúng mục đích và có consumer smoke test.
- [ ] DELETE có dry-run, owner, approval và recovery plan.
- [ ] CI lưu desired-state commit, normalized diff, API status, read-back và audit evidence.
- [ ] Có negative test cho 401/403/400/409/timeout/drift và pagination.

## Tài liệu tham khảo chính thức

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API/OpenAPI, Swagger UI và URL parsing sau Nexus 3.81.0.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): API endpoint, schema và chức năng hiện có.
3. [Sonatype — Repositories API](https://help.sonatype.com/en/repositories-api.html): generic list, full format/type config, create/get/update repository.
4. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): list/get/upload/delete components và multipart fields theo format.
5. [Sonatype — Pagination](https://help.sonatype.com/en/pagination.html): continuationToken và page size assets/components từ Nexus 3.74.0.
