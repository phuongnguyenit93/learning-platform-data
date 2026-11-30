# Tra cứu OpenAPI và Swagger của đúng phiên bản Nexus đang chạy

## 1. Mục tiêu và phạm vi

Nexus Repository cung cấp REST API để quản trị repository, truy vấn component/asset, điều khiển task, kiểm tra trạng thái và tích hợp CI/CD. API có thể thay đổi theo phiên bản, edition và deployment. Vì vậy, người vận hành phải tra cứu **OpenAPI/Swagger của đúng instance đang chạy** trước khi viết automation.

Bài học thuộc chương **API và tự động hóa**, tập trung **tra cứu OpenAPI và Swagger của đúng phiên bản Nexus đang chạy**. Nội dung hướng dẫn xác định version/build, tải OpenAPI spec từ runtime, dùng Swagger UI, so sánh API Reference online, đọc operation/schema/security, kiểm tra quyền, gọi API an toàn, xử lý pagination/task bất đồng bộ và kiểm thử tương thích.

Sau bài học, bạn có thể xác định đúng version/edition/deployment; mở Swagger UI; tải runtime OpenAPI JSON; đọc paths, methods, parameters, request/response schemas và security; phân biệt endpoint mới/không được cấp phép; xác định quyền trước khi gọi; dùng curl read-only; xử lý pagination, timeout, retry và async tasks.

> **Mốc tài liệu:** 30/11/2026. Sonatype API Reference trực tuyến có thể cập nhật nhanh hơn bản Nexus self-hosted của tổ chức. OpenAPI tải từ chính instance là tài liệu ưu tiên để lập trình cho instance đó.

## 2. Ba nguồn tài liệu API và khi nào dùng

| Nguồn | Vị trí | Dùng để |
|---|---|---|
| **OpenAPI runtime của instance** | /service/rest/swagger.json trên public Nexus URL | Xem operations/schema thực sự được build instance công bố |
| **Swagger UI tích hợp** | Nexus UI → API (One UI) hoặc Settings → System → API (Classic UI) | Duyệt endpoint, xem schema và thử request tương tác |
| **Sonatype API Reference online** | [help.sonatype.com/en/api-reference.html](https://help.sonatype.com/en/api-reference.html) | Tra cứu tổng quan, mô tả API và endpoint mới |

Sonatype xác nhận REST API chính thức dùng **OpenAPI Specification (OAS)**. File spec có thể tải từ bất kỳ Nexus instance ở đường dẫn /service/rest/swagger.json và không yêu cầu privilege. Swagger UI được đóng gói cùng Nexus; cần privilege nx-settings-read để vào trang API. Tất cả API có thể xuất hiện trong trang, nhưng chỉ operation mà principal có quyền mới thực thi được. [Sonatype Automation](https://help.sonatype.com/en/automation.html)

### 2.1. Vì sao không chỉ dựa vào tài liệu online?

Trang API Reference online thường mô tả phiên bản mới nhất, ví dụ nội dung đang hiển thị cho Nexus Repository 3.96.3-01. Instance doanh nghiệp có thể chạy build cũ hơn, có edition khác hoặc chưa nâng cấp. Khi đó endpoint mới có thể chưa tồn tại, schema thiếu field hoặc tên field khác, request/response model thay đổi, endpoint chỉ khả dụng trong licensed entitlement hoặc quyền truy cập khác theo deployment.

Hãy dùng runtime spec để biết instance công bố gì; dùng API Reference/release notes để hiểu ý nghĩa và migration. Không copy endpoint latest vào automation production mà chưa xác nhận trên target instance.

### 2.2. API Reference, Swagger và OpenAPI

- **OpenAPI** là định dạng mô tả API: paths, operations, parameters, schemas, responses và security.
- **Swagger** là tên bộ công cụ/hệ sinh thái; Swagger UI là giao diện tương tác đọc OpenAPI và gửi request.
- **API Reference** là tài liệu trình bày các operation/schema cho người đọc.

## 3. Xác định đúng Nexus version, edition và deployment

Trước khi tra cứu, ghi version/build đầy đủ từ About/System Information, edition/license hoặc Cloud subscription, deployment model (self-hosted single node, HA hay Cloud), public Base URL/context path/node backend và authentication mechanism được phép dùng cho automation.

Ví dụ inventory:

| Trường | Giá trị mẫu |
|---|---|
| Version/build | Nexus Repository 3.96.x-01 |
| Edition | Pro |
| Deployment | Self-hosted HA |
| Public URL | https://repo.example.com/nexus/ |
| Context path | /nexus |
| Spec URL | https://repo.example.com/nexus/service/rest/swagger.json |
| Auth | Service account + credential/token được cấp |

Không sử dụng bảng mẫu này như version thật của hệ thống. Mỗi môi trường dev/staging/prod cần inventory riêng; cùng hostname nhưng context path hoặc reverse proxy rewrite khác nhau có thể làm Spec URL khác nhau.

## 4. Mở Swagger UI trong Nexus

### 4.1. Nexus One UI

Theo tài liệu Sonatype, Swagger UI được mở tại tab **API** trong main navigation của Nexus One UI.

### 4.2. Classic UI

Đường dẫn:

~~~text
Settings → System → API
~~~

Privilege nx-settings-read được yêu cầu để truy cập trang. Privilege này mở quyền đọc nhiều view trong UI; tài liệu hiện hành ghi chưa có setting riêng chỉ cho phép xem API view mà không mở các view khác tương ứng. Vì vậy, không cấp nx-settings-read tùy tiện cho developer chỉ muốn đọc một endpoint.

### 4.3. Tại sao Swagger UI hiển thị nhưng Try it out bị lỗi?

Swagger UI có thể hiển thị danh sách API và ví dụ request, nhưng request chỉ thực thi khi user hiện tại được phép dùng endpoint đó. Đây là điểm phân biệt **API discovery** với **authorization**:

- Nhìn thấy operation không đồng nghĩa có quyền gọi.
- Spec công khai không mang theo credential.
- Swagger UI gửi request với security context của browser/session.
- 401 thường liên quan authentication; 403 thường liên quan privilege; một số endpoint có thể trả 404 khi path/build không khớp.

## 5. Tải OpenAPI spec từ chính instance

Đường dẫn chuẩn theo tài liệu Automation:

~~~text
https://<nexus-public-host>[:port][/context-path]/service/rest/swagger.json
~~~

Endpoint tải spec không yêu cầu privilege theo tài liệu Sonatype. Nếu reverse proxy đổi context path, dùng public context path mà client thực sự gọi.

### 5.1. Tải bằng curl

~~~bash
curl --fail --silent --show-error --dump-header nexus-openapi.headers --output nexus-openapi.json "https://repo.example.com/service/rest/swagger.json"
~~~

Nếu Nexus nằm dưới /nexus, đổi URL thành:

~~~bash
curl --fail --silent --show-error --output nexus-openapi.json "https://repo.example.com/nexus/service/rest/swagger.json"
~~~

### 5.2. Tải spec có kiểm tra

~~~bash
curl --fail --silent --show-error --retry 2 --connect-timeout 10 --max-time 60 --output nexus-openapi.json "https://repo.example.com/service/rest/swagger.json"
jq -e 'has("openapi") or has("swagger")' nexus-openapi.json
~~~

Lệnh jq chỉ xác nhận file có field nhận diện spec; đây chưa phải schema validation đầy đủ. Nếu command không có jq, dùng OpenAPI validator trong pipeline hoặc viewer phù hợp.

### 5.3. Ghi nhận checksum và provenance

Khi lưu spec làm đầu vào generator/code review, ghi instance URL/context path (không ghi secret), version/build/edition, ngày giờ tải, SHA-256, người/job tải và mục đích.

~~~bash
sha256sum nexus-openapi.json
~~~

Spec không phải dữ liệu nhạy cảm về credential, nhưng vẫn có thể tiết lộ bề mặt API và endpoint nội bộ tùy cấu hình. Lưu theo policy của tổ chức; không tự động công khai file này lên repository public.

## 6. Đọc cấu trúc OpenAPI

Một OpenAPI document thường có những phần chính:

| Thành phần | Ý nghĩa | Cần xem |
|---|---|---|
| openapi | Phiên bản OpenAPI Specification | OAS 3.x hay Swagger 2.0 |
| info | Title/version/description | API document version |
| servers | Base URL được mô tả | Có phản ánh public URL hay placeholder không |
| paths | Các API path và HTTP methods | Endpoint thực tế |
| parameters | Path/query/header/cookie inputs | Tên, type, required, encoding |
| requestBody | Payload gửi lên | Content-Type, schema |
| responses | Status và response body | Success/error contract |
| components.schemas | Data model tái sử dụng | Required fields, enum, nested objects |
| components.securitySchemes | Cơ chế auth được mô tả | Basic/Bearer/khác theo build |
| tags | Nhóm operation | Repository, security, task, status… |

### 6.1. Path và HTTP method

Cùng một path có thể có nhiều methods nhưng tác động khác nhau. Ví dụ:

~~~text
GET    /service/rest/v1/repositories
POST   /service/rest/v1/repositories/maven/hosted
GET    /service/rest/v1/repositories/{repositoryName}
PUT    /service/rest/v1/repositories/{repositoryName}
DELETE /service/rest/v1/repositories/{repositoryName}
~~~

Không suy method chỉ từ tên resource. Đọc mô tả operation và response. DELETE repository có tác động lớn; GET repository là read-only. Một endpoint POST có thể tạo tài nguyên, kích hoạt task hoặc upload file, nên không mặc định POST là an toàn.

### 6.2. Path, query và header parameters

- **Path parameter:** định danh resource trong URL, ví dụ repositoryName.
- **Query parameter:** bộ lọc, sort, continuation token hoặc option.
- **Header parameter:** content negotiation, conditional request hoặc custom behavior.
- **Required:** đánh dấu input bắt buộc; bỏ qua có thể gây 400/404.

Tránh ghép query string thủ công nếu giá trị có khoảng trắng, dấu nháy, slash, dấu cộng hoặc Unicode. Dùng URL encoder của HTTP library để encode đúng một lần.

### 6.3. Request body và Content-Type

Đọc kỹ requestBody.content:

- application/json: payload JSON theo schema.
- multipart/form-data: upload fields và binary file.
- application/octet-stream: raw bytes nếu endpoint khai báo.
- application/x-www-form-urlencoded: form fields nếu được hỗ trợ.

Không copy payload endpoint tương tự rồi đoán field. Dùng schema đúng của operation trên runtime spec và xem ví dụ trong Swagger UI.

### 6.4. Response và error contract

Đọc responses cho ít nhất:

- 2xx: thành công, có thể trả object, page, task ID hoặc empty body.
- 400: request/schema/parameter sai.
- 401: credential thiếu hoặc không hợp lệ.
- 403: principal không đủ quyền.
- 404: path/resource không tồn tại hoặc server không expose endpoint.
- 409: trạng thái resource xung đột nếu operation định nghĩa.
- 5xx: lỗi server/upstream; kiểm tra logs và retry policy.

Không giả định mọi endpoint sử dụng toàn bộ status trên. OpenAPI của instance là hợp đồng cụ thể.

## 7. Duyệt endpoint theo nhóm chức năng

API Reference thường chia endpoint theo tags. Những nhóm thường gặp trong Nexus Repository 3:

| Nhóm | Ví dụ công việc |
|---|---|
| Status | Health check, writable/readiness checks |
| Repositories | List/get/create/update/delete, invalidate cache |
| Components | List/get/upload/delete component |
| Assets | List/get/download/delete asset |
| Search | Search components/assets/versions |
| Tasks | List/get/create/run/stop task |
| Security | Users, roles, privileges, realms, LDAP/SAML/OIDC theo build |
| Blob stores | List/get/create/update/quota |
| Cleanup policies | List/create/update/delete policy |
| Content selectors | List/create/update/delete selector |
| Routing rules | List/create/update/delete rules |
| Configuration | Export/import instance configuration theo API/edition |

Đây là nhóm tham khảo, không phải lời khẳng định mọi endpoint tồn tại ở mọi version/edition. Kiểm tra paths trong swagger.json tải từ target instance.

### 7.1. Status endpoints

API Reference hiện hành liệt kê các endpoint health:

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
GET /service/rest/beta/status/check/cluster
GET /service/rest/beta/status/check/{nodeId}
~~~

Ý nghĩa:

- status: kiểm tra server phản hồi read requests.
- status/writable: kiểm tra server phản hồi read và write requests.
- status/check: trả về kết quả system status checks.
- beta/status/check/cluster: kiểm tra trạng thái cluster trong deployment hỗ trợ.

Sử dụng endpoint phù hợp với mục đích liveness/readiness và build; không cho load balancer gọi endpoint write check liên tục nếu không cần.

## 8. Xác định quyền và authentication cho từng operation

Swagger UI không thay thế Nexus RBAC. Trước khi tạo automation, lập bảng:

| Operation | Principal | Permission tối thiểu | Impact |
|---|---|---|---|
| GET status | Monitoring account | Read status tương ứng | Thấp |
| GET repositories | Auditor/operator | Repository/system read theo endpoint | Thấp |
| GET components/assets | Consumer/auditor | Read/browse repository scope | Thấp |
| POST upload component | CI publisher | Add/write trên Hosted cụ thể | Tạo artifact |
| POST run task | Task operator | Quyền task/action được bảo vệ | Có thể thay đổi nhiều dữ liệu |
| DELETE component | Artifact operator | Delete trên repository/component scope | Destructive |
| PUT security roles | Security administrator | Role/security administration | Rất cao |
| DELETE repository | Nexus administrator | Repository administration/delete | Rất cao |

Đừng cấp nx-admin chỉ để làm cho một API call chạy được. Tạo service account có role tối thiểu; test operation bị từ chối để đảm bảo scope không rộng hơn yêu cầu.

### 8.1. Authentication

Tùy instance/format, REST API có thể dùng Basic authentication, user token hoặc phương thức được cấu hình. Xem securitySchemes trong spec và tài liệu Authentication/User Tokens; không tự đoán header Bearer/Basic.

Ví dụ Basic credential lấy từ environment:

~~~bash
curl --fail --silent --show-error --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" -H "Accept: application/json" "https://repo.example.com/service/rest/v1/repositories"
~~~

Nếu dùng token, áp dụng đúng credential format của Nexus và client. Không đưa secret vào source, URL query, shell script literal hoặc log. Trên CI, mask secret và giới hạn job/environment được truy cập.

### 8.2. Authorization

Một operation xuất hiện trong spec vẫn có thể trả 403. Kiểm tra principal thực tế, authentication realm/token, role trực tiếp và qua group/external mapping, privilege repository/application, content selector và scope resource.

Nếu 401, kiểm tra credential/authentication trước. Nếu 403, kiểm tra quyền hiệu lực. Không đổi role/realm để xử lý lỗi URL hoặc schema.

## 9. Ví dụ gọi API read-only

### 9.1. Liệt kê repositories

~~~bash
curl --fail --silent --show-error --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" -H "Accept: application/json" "https://repo.example.com/service/rest/v1/repositories"
~~~

Kiểm tra name, format, type, online và URL theo response schema runtime. Không giả định mọi field có mặt trong mọi version.

### 9.2. Kiểm tra trạng thái

~~~bash
curl --fail --silent --show-error -H "Accept: application/json" "https://repo.example.com/service/rest/v1/status"
~~~

Nếu endpoint không yêu cầu auth theo deployment, vẫn phải xét WAF/proxy policy. Đừng bật anonymous rộng chỉ để monitor.

### 9.3. Tìm asset/component

Search API có nhiều endpoint và filter. Đọc operation trong spec trước khi ghép query; tên query parameter, pagination và response schema có thể khác giữa endpoint/version.

Ví dụ URL query cần encode đúng:

~~~bash
curl --get --fail --silent --show-error --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" --data-urlencode "repository=maven-releases" --data-urlencode "group=com.acme" --data-urlencode "name=service-api" "https://repo.example.com/service/rest/v1/search"
~~~

Không thêm dấu nháy vào giá trị nếu API không yêu cầu. Dùng data-urlencode để tránh lỗi ký tự đặc biệt.

## 10. Pagination và continuation tokens

Nhiều collection API dùng page/continuation token. Không tải một lần rồi kết luận danh sách đầy đủ.

~~~mermaid
flowchart TD
    A["Gọi API với filter và page size"] --> B["Nhận items + continuationToken"]
    B --> C["Lưu/ghi xử lý trang hiện tại"]
    C --> D{"Token còn tồn tại?"}
    D -->|Có| E["Gọi trang tiếp theo với token"]
    E --> B
    D -->|Không| F["Kết thúc và ghi số lượng"]
~~~

Ví dụ pseudocode:

~~~python
token = None
while True:
    page = get_page(continuation_token=token)
    process(page["items"])
    token = page.get("continuationToken")
    if not token:
        break
~~~

Đây là mẫu khái niệm, không phải tên field áp dụng cho mọi API. Có endpoint dùng continuationToken, endpoint khác có paging model khác. Xem schema response của đúng operation.

Khi lặp page, giữ nguyên filter/sort; không sửa hoặc decode token; lưu checkpoint để resume; chống duplicate theo asset/component ID; giới hạn số page/thời gian và log progress; xử lý token hết hạn theo behavior API mô tả.

## 11. Task API và thao tác bất đồng bộ

Một số operation không hoàn tất ngay trong HTTP response; chúng tạo/schedule task. Ví dụ task management API hiện hành có:

~~~text
GET  /service/rest/v1/tasks
GET  /service/rest/v1/tasks/{id}
POST /service/rest/v1/tasks
POST /service/rest/v1/tasks/{id}/run
POST /service/rest/v1/tasks/{id}/stop
PUT  /service/rest/v1/tasks/{taskId}
DELETE /service/rest/v1/tasks/{id}
GET  /service/rest/v1/tasks/templates
GET  /service/rest/v1/tasks/templates/{typeId}
~~~

Các path là ví dụ từ API Reference; runtime spec quyết định operation nào có sẵn ở instance. Tạo task và chạy task là hai bước khác nhau trong một số workflow.

### 11.1. Polling task

1. Gửi request tạo/chạy task.
2. Lưu task ID từ response.
3. GET task detail theo ID.
4. Kiểm tra trạng thái và lastRun/result.
5. Poll với khoảng chờ có backoff.
6. Timeout có giới hạn; báo lỗi nếu task thất bại hoặc treo.

Không gọi run liên tục mỗi vài millisecond; điều này tạo tải và có thể chạy trùng task. Đọc task status schema trong runtime OpenAPI.

### 11.2. Retry an toàn

- Retry GET thường an toàn hơn mutation, nhưng vẫn cần timeout/rate limit.
- Với POST/PUT/DELETE, xác định idempotency và trạng thái server trước khi retry.
- Nếu client timeout sau POST create, resource có thể đã được tạo; query/list lại trước khi gửi POST lần nữa.
- Với delete, xác minh resource và owner trước khi retry.
- Không retry mù 401/403/400; sửa credential/privilege/request.

## 12. Tương thích URL và thay đổi parser

Từ Nexus Repository **3.81.0**, runtime chuyển sang Jetty 12, áp dụng URL parsing chặt chẽ hơn. Sonatype ghi request malformed có thể nhận 404 dù có thể đã hoạt động ở version cũ.

Theo RFC 3986:

- Dấu nháy kép trong query parameter phải percent-encode thành %22.
- Nếu giá trị là repository=maven-releases, không thêm dấu nháy.
- Nếu cần dấu nháy, gửi %22maven-releases%22.
- Dùng URL encoder của client thay vì nối chuỗi query thủ công.

Ví dụ:

~~~text
?repository=maven-releases
?repository=%22maven-releases%22
~~~

Không double-encode % thành %25 do encode hai lần. Đối chiếu raw request trong client log khi 404 xuất hiện sau upgrade.

## 13. Beta endpoints, staging API và tagging API

### 13.1. Beta endpoints

Sonatype hiện ghi rõ các API dưới đường dẫn beta **được hỗ trợ đầy đủ và an toàn để dùng trong production**. Một số version mới tương thích có alias cho chức năng mới mà không cần thay published endpoint. Tuy vậy, chỉ dùng beta endpoint khi runtime spec có endpoint đó; đọc schema và migration notes; test version compatibility; không suy chữ beta là không hỗ trợ hoặc mọi beta endpoint có ở mọi build.

### 13.2. Staging API

Staging API giúp chuyển artifact giữa repository bằng API calls từ CI/CD sau quality checks. Có thể xây quy trình build → scan → approve → stage/promote để artifact chưa đạt không được consumer sử dụng.

Trước khi sử dụng, xác minh staging feature/edition, endpoint, source/target repository compatibility và quyền operator. Staging operation có thể làm thay đổi vị trí/visibility của artifact; test ở môi trường canary.

### 13.3. Tagging API

Tagging API gắn metadata mô tả component để theo dõi nhóm artifact xuyên development, testing, deployment và cleanup. Tag có thể chứa custom attributes dạng JSON theo API hỗ trợ.

Dùng tag để gắn release ID, build ID, owner hoặc lifecycle state theo convention thống nhất. Tag metadata không thay checksum, signature, provenance hay immutable version.

## 14. Script API và Groovy

Nexus có Script API cho custom tasks viết bằng Groovy khi REST API/UI không đáp ứng use case. Tuy nhiên Sonatype ghi **Groovy scripting engine bị disable mặc định** nhằm tăng bảo mật.

Không bật scripting engine chỉ để tránh đọc OpenAPI hoặc vì muốn thực hiện việc đã có REST endpoint. Trước khi bật, xác định use case; review mã và quyền thực thi; dùng script ngắn có input validation; giới hạn ai được upload/update/run; test trên staging và audit.

Ưu tiên REST API có contract rõ ràng để giảm code tùy biến và bề mặt tấn công.

## 15. Sinh client code từ OpenAPI

OpenAPI có thể làm đầu vào cho client generator, nhưng không phải lúc nào cũng nên sinh client cho toàn bộ Nexus API.

Quy trình:

1. Tải spec từ đúng target instance.
2. Lưu version/build/edition và checksum.
3. Lọc operation cần dùng hoặc sinh client đầy đủ rồi expose wrapper nội bộ.
4. Review naming, nullability, enum và pagination model.
5. Kiểm tra auth support và TLS verification trong generated client.
6. Viết adapter/wrapper để cố định hành vi ứng dụng cần.
7. Test với instance staging cùng version.
8. Khi nâng Nexus, tải spec mới, diff contract và chạy regression.

Generated code không thay authorization; client vẫn dùng principal/role có quyền. Không nhúng credential vào generated source.

### 15.1. Diff spec giữa hai version

Nên lưu snapshot:

~~~text
openapi/
  nexus-3.95.0-pro.json
  nexus-3.96.0-pro.json
  CHANGELOG.md
~~~

Khi nâng cấp, so paths/HTTP methods được thêm hoặc bỏ, parameter required/optional/type/enum/default, request body, response/status codes, security schemes và deprecation notes.

Phân loại thay đổi **breaking**, **additive** hoặc **behavioral**. Thêm field optional thường ít rủi ro hơn đổi required field hoặc semantics. Vẫn kiểm thử thực tế vì OpenAPI không thể mô tả hết runtime behavior/authorization.

## 16. API automation security và operational guardrails

- Dùng HTTPS; giữ certificate verification bật.
- Dùng service account riêng cho từng automation purpose.
- Cấp privilege đúng repository/operation.
- Secret lấy từ CI secret manager; không log Authorization header.
- Set connect/read timeout và response size limit.
- Có retry/backoff cho lỗi transient; không retry mù mutation.
- Ghi correlation ID/request timestamp nếu server/proxy hỗ trợ.
- Phân biệt read-only monitoring với mutation/admin workflows.
- Có dry-run hoặc preflight khi operation destructive.
- Định nghĩa rate limit/concurrency để không làm Nexus quá tải.
- Ghi audit, owner, release/build ID và outcome.

### 16.1. Read-only smoke tests

Trước khi gọi mutation, chạy các GET:

~~~bash
curl --fail --silent --show-error --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_PASSWORD" "https://repo.example.com/service/rest/v1/status"
curl --fail --silent --show-error --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_PASSWORD" "https://repo.example.com/service/rest/v1/repositories"
~~~

Nếu request read-only thất bại, không tiếp tục POST/PUT/DELETE. Xác minh endpoint, network, auth và privilege trước.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Swagger UI không xuất hiện | Sai UI/menu, context path hoặc thiếu nx-settings-read | Dùng đúng menu One/Classic UI; kiểm tra privilege |
| /service/rest/swagger.json trả 404 | Sai host/context path/rewrite hoặc endpoint không tới Nexus | Kiểm tra public Base URL, proxy mapping, runtime URL |
| Swagger JSON tải được nhưng operation không chạy | User không có privilege hoặc auth không được UI dùng | Xác minh session/principal và role/privilege |
| API Reference online có endpoint nhưng instance không có | Docs latest mới hơn runtime build/edition | Dùng runtime spec; đối chiếu upgrade/release notes |
| 401 | Credential/token thiếu, sai hoặc hết hạn | Kiểm tra auth scheme, token lifecycle, realm |
| 403 | Thiếu permission | Kiểm tra role, privilege, content selector |
| 404 sau nâng cấp 3.81+ | URL malformed hoặc query encoding cũ | Tuân RFC 3986, encode dấu nháy đúng một lần |
| 400 | Body/query/header không khớp schema | Đọc operation requestBody/parameters và Content-Type |
| 405 Method Not Allowed | Dùng sai HTTP method | Xem method trên path trong runtime spec |
| 415 Unsupported Media Type | Content-Type không đúng | Gửi đúng media type của requestBody |
| 429 hoặc gateway throttling | Gọi quá nhanh/concurrency quá cao | Backoff, giảm page/concurrency, theo policy proxy |
| 5xx | Nexus/upstream/DB/blob store/internal error | Xem Nexus/proxy logs, health checks và task state |
| Client generator tạo model sai | Spec version khác, schema optionality chưa được xử lý | Tải spec runtime và pin generator/version |
| Task create trả thành công nhưng chưa hoàn tất | Operation chạy bất đồng bộ | Poll task ID theo schema và timeout |
| Script API không khả dụng | Groovy engine disabled | Ưu tiên REST; chỉ xem xét enable theo security approval |

### 17.1. Debug theo trình tự

1. Xác nhận version/build/edition và target environment.
2. Tải lại runtime OpenAPI và kiểm tra path.
3. Kiểm tra URL public/context path và reverse proxy.
4. Kiểm tra method, parameters, Content-Type và schema.
5. Kiểm tra authentication và principal.
6. Kiểm tra effective privileges.
7. Kiểm tra response body, task state và server logs.
8. Đánh giá retry/idempotency trước khi gửi lại request.

## 18. Bài thực hành: viết automation tương thích với đúng Nexus build

**Bối cảnh:** tổ chức có Nexus Staging và Production. Staging đang chạy Nexus Repository 3.95 Pro; Production chạy 3.93 Pro. CI cần liệt kê repositories, kiểm tra status, tìm component và thực hiện workflow release qua task API.

### Nhiệm vụ A — thu thập contract

1. Ghi version/build/edition của hai instance.
2. Tải service/rest/swagger.json từ từng instance.
3. Tính SHA-256 và lưu spec có tên theo version.
4. Mở Swagger UI và so sánh operation liên quan.
5. Lập danh sách endpoint có ở cả hai, chỉ có staging hoặc schema khác nhau.

### Nhiệm vụ B — thiết kế quyền

1. Tạo auditor principal chỉ đọc status/repository/search cần thiết.
2. Tạo publisher principal có quyền upload/promote được giao.
3. Tạo operator principal cho task hoặc destructive action cần approval.
4. Kiểm tra endpoint có xuất hiện trong spec nhưng principal bị 403 hay không.
5. Không sử dụng admin account chung trong CI.

### Nhiệm vụ C — triển khai read-only client

1. GET status endpoint.
2. GET repositories và lưu JSON.
3. Gọi search API với query được URL-encode.
4. Xử lý pagination theo đúng schema endpoint.
5. Log request ID/time, số kết quả và elapsed time; che credential.

### Nhiệm vụ D — workflow task

1. Dùng đúng task template/schema từ spec runtime.
2. Tạo hoặc chọn task theo workflow được phê duyệt.
3. Lưu task ID.
4. Poll task detail có backoff và timeout.
5. Kiểm tra task result và repository state sau khi hoàn tất.
6. Không retry POST create nếu chưa xác định request trước đã tạo resource hay chưa.

### Kết quả mong đợi

| Kiểm tra | Kết quả |
|---|---|
| Tải spec staging/prod | Có hai spec gắn version/build |
| Swagger UI | Đọc được bằng account có nx-settings-read |
| Runtime path comparison | Phát hiện khác biệt endpoint/schema nếu có |
| Read-only API | Status/repositories/search thành công |
| Unauthorized test | User thiếu quyền nhận 403/denied theo endpoint |
| Task workflow | Poll đến trạng thái cuối, không chạy trùng |
| Secret handling | Không có credential trong source/log |
| Upgrade compatibility | Automation chỉ dùng contract chung hoặc adapter theo version |

**Tiêu chí đạt:** người học dùng runtime OpenAPI làm contract; phân biệt Swagger UI với REST endpoint; hiểu quyền principal; xử lý encoding/pagination/task; và chứng minh automation tương thích hai build.

## 19. Checklist tra cứu API trước khi viết automation

- [ ] Đã ghi full Nexus version/build/edition/deployment.
- [ ] Đã mở đúng API tab trong Nexus One UI hoặc Settings → System → API trong Classic UI.
- [ ] Đã biết Swagger UI cần nx-settings-read.
- [ ] Đã tải runtime spec từ /service/rest/swagger.json.
- [ ] Đã xác định đúng public URL/context path qua reverse proxy.
- [ ] Đã phân biệt runtime spec với API Reference latest.
- [ ] Đã kiểm tra HTTP method, parameters, required fields và Content-Type.
- [ ] Đã đọc request/response schemas và error codes.
- [ ] Đã xác định authentication scheme và service principal.
- [ ] Đã kiểm tra effective privileges trước khi gọi.
- [ ] Đã xử lý URL encoding theo RFC 3986.
- [ ] Đã xử lý pagination và continuation tokens theo đúng operation.
- [ ] Đã có timeout, retry/backoff và idempotency policy.
- [ ] Đã có polling cho async task nếu cần.
- [ ] Đã kiểm thử read-only trước mutation.
- [ ] Đã lưu spec checksum/version và diff khi upgrade.
- [ ] Credential không xuất hiện trong source/log/URL.
- [ ] Destructive/admin API có approval, audit và rollback.

## 20. Nguồn tham khảo chính thức

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): OpenAPI runtime URL, Swagger UI, quyền nx-settings-read, beta endpoints, Staging API, Tagging API và Script API.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): API operations, parameters, request/response schemas và endpoint groups.
3. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): user, roles, privileges, realm và security endpoints.
4. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): artifact staging/promotion workflow qua API.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task types và vận hành task.
6. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): cấu trúc OpenAPI và schema semantics.
7. [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): percent-encoding và URI syntax.

**Ghi nhớ:** OpenAPI tải từ **chính Nexus instance** tại /service/rest/swagger.json là nguồn hợp đồng cho build đó. Swagger UI nằm trong API section (One UI) hoặc Settings → System → API (Classic UI) và cần nx-settings-read; thấy endpoint không đồng nghĩa có quyền thực thi. Hãy kiểm tra method/schema/auth/privilege, URL encoding, pagination và async task trước khi tự động hóa. Lưu spec theo version/build, diff khi nâng cấp và dùng service account có quyền tối thiểu.
