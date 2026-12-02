# Phân biệt REST API được hỗ trợ với Groovy scripting bị giới hạn

> **Chương:** API và tự động hóa
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Chọn đúng cơ chế tự động hóa cho Sonatype Nexus Repository: REST API công khai được tài liệu hóa, OpenAPI/Swagger theo instance, endpoint beta được hỗ trợ, và Groovy scripting legacy có giới hạn bảo mật/vòng đời.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt REST API của Nexus với Script API dùng để quản lý/chạy Groovy script.
2. Tìm OpenAPI contract của đúng Nexus instance/version.
3. Xác định endpoint, HTTP method, request/response, quyền cần có và pagination.
4. Viết automation idempotent, có kiểm tra lỗi, retry và audit.
5. Nhận diện API thay đổi theo version, endpoint beta và các giới hạn tương thích.
6. Giải thích vì sao Groovy scripting bị giới hạn và rủi ro của việc gọi internal APIs.
7. Lập kế hoạch thay thế script cũ bằng REST API hoặc chức năng UI/task được hỗ trợ.
8. Kiểm thử, giám sát và vận hành automation an toàn.

**Thông điệp chính:** Ưu tiên public REST APIs được tài liệu hóa trên đúng instance. Groovy scripting là cơ chế legacy có khả năng thực thi mã trong tiến trình Nexus, bị tắt mặc định vì lý do bảo mật và đang đi đến cuối vòng đời. Các REST endpoints quản lý script không biến chính script engine thành API được khuyến nghị.

## 2. Phân biệt ba khái niệm API

Nexus có nhiều bề mặt HTTP dễ bị gọi chung là “API”, nhưng cần tách rõ:

| Khái niệm | Mục đích | Cách dùng | Mức ưu tiên |
| --- | --- | --- | --- |
| **Public Nexus REST API** | Thao tác repository, components, assets, users, roles, status và các chức năng được công bố | Gọi HTTP method/path theo OpenAPI của instance | Ưu tiên cho automation mới |
| **Beta REST endpoints** | Endpoint được gắn nhãn beta trong API docs | Dùng theo contract và compatibility notes của endpoint | Sonatype hiện ghi các beta endpoints của Nexus API là fully supported; vẫn phải kiểm tra thay đổi/version |
| **Groovy Script API** | Upload/quản lý/chạy script trong application server Nexus | Lưu Groovy source rồi execute trong Nexus | Legacy, disabled by default, cần migration |

Script API có thể có các REST endpoints như list/create/read/update/delete/run script. Các endpoints này chỉ điều khiển script engine. Chúng không đồng nghĩa với các REST APIs domain-level đã được tài liệu hóa như repository, component hoặc role APIs.

### 2.1. REST API là contract HTTP

Một REST operation thường gồm:

- Method: GET, POST, PUT, PATCH hoặc DELETE;
- Path: endpoint được công bố;
- Authentication: credential/realm được cấu hình;
- Authorization: privilege/permission cần thiết;
- Request schema: query parameters, headers hoặc body;
- Response schema: status code, JSON và pagination;
- Version behavior: endpoint có mặt từ release nào, có tương thích ngược hay không.

Automation dựa trên contract có thể chạy từ CI runner hoặc hệ thống ngoài mà không nhúng code tùy ý vào process Nexus.

### 2.2. Groovy scripting là execution trong ứng dụng

Groovy script chạy phía server trong runtime Nexus và có thể sử dụng các object/service nội bộ. Điều đó làm nó mạnh nhưng cũng tạo rủi ro:

- Script có thể truy cập hoặc thay đổi nhiều thành phần bên trong process;
- API nội bộ không công bố có thể thay đổi giữa các release;
- Lỗi logic có thể làm hỏng dữ liệu, performance hoặc availability;
- Script source và execution permission trở thành bề mặt tấn công quan trọng;
- Khó kiểm thử, review và version hóa như một client API độc lập.

Sonatype khuyến nghị sử dụng UI và REST APIs cho các tác vụ được hỗ trợ, đồng thời nêu việc scripting sử dụng internal objects chưa được công bố có thể bị thay đổi và làm script hỏng.

## 3. Tìm API contract chính xác trên instance

### 3.1. OpenAPI JSON theo từng Nexus instance

Nexus cung cấp OpenAPI specification trực tiếp tại:

```text
https://<nexus-host>/service/rest/swagger.json
```

Endpoint này không yêu cầu privilege để tải tài liệu theo phần Automation của Sonatype. Dùng URL từ đúng instance vì API có thể khác theo version, edition, plugins và deployed capabilities.

Ví dụ:

```bash
curl --fail --silent --show-error \
  https://nexus.example.internal/service/rest/swagger.json \
  -o nexus-openapi.json
```

Không tải spec từ một instance khác rồi giả định endpoint tồn tại trên production. Lưu bản spec cùng ngày/version đã lấy vào nơi quản lý kỹ thuật nội bộ nếu policy cho phép; không xem file cũ là contract cập nhật mãi mãi.

### 3.2. Swagger UI trong Nexus

Trong Classic UI, API view thường ở **Settings → System → API**; với Nexus One UI vị trí điều hướng có thể khác. Trang API cho phép:

- Xem endpoint và ví dụ request;
- Đọc schema, query/path parameters và response;
- Tìm hiểu permission cần thiết;
- Thử request trực tiếp nếu identity có quyền;
- Xác nhận endpoint/operation được expose trong instance.

Sonatype ghi nhận privilege `nx-settings-read` được yêu cầu để truy cập API view trong UI. Quyền này mở nhiều view trong giao diện và hiện không có setting chỉ cho xem riêng API view; không cấp quyền này nếu user không cần và policy không cho phép.

### 3.3. Đọc spec trước khi code

Với mỗi operation, ghi:

1. Operation ID và summary;
2. Method/path;
3. API version hoặc beta marker;
4. Required permissions;
5. Query/path parameters;
6. Request body schema và content type;
7. Response schema/status;
8. Pagination/continuation token;
9. Idempotency và side effects;
10. Version/deprecation notes.

Đừng dựa trên tên endpoint hoặc ví dụ blog để đoán request body. API contract của instance là nguồn đối chiếu trước khi viết automation.

## 4. Public API, beta API và experimental API

### 4.1. Public REST endpoints

Đây là lựa chọn mặc định khi endpoint được document và đáp ứng use case. Ví dụ các nhóm API thường thấy trong Nexus:

| Nhóm | Ví dụ mục đích |
| --- | --- |
| Status | Health/readiness/writability checks |
| Repositories | Liệt kê, đọc hoặc quản lý repository theo quyền |
| Components/assets | Tìm, liệt kê, tải hoặc xóa theo policy |
| Search | Tìm component/version/asset |
| Security | User, role và privilege management |
| Tasks | Quản lý task được sản phẩm hỗ trợ |
| Webhooks | Nhận sự kiện nếu feature được cấu hình |

Không phải mọi operation đều dành cho mọi edition hoặc mọi user. Authorization được kiểm tra ở operation cụ thể.

### 4.2. Beta endpoints

Trang Automation của Sonatype hiện nêu các API nằm dưới beta endpoints của Nexus Repository là **fully supported** và an toàn để dùng trong production. Tuy vậy, cần:

- Đọc mô tả/compatibility note của endpoint;
- Kiểm tra availability trên bản Nexus thực tế;
- Pin client behavior theo API contract;
- Theo dõi release notes khi nâng cấp;
- Giữ regression tests cho request/response quan trọng.

“Fully supported” không có nghĩa endpoint sẽ không thay đổi hoặc có mặt ở mọi phiên bản cũ.

### 4.3. Đừng nhầm với Experimental APIs của IQ Server

Sonatype có nhiều sản phẩm và API references. Tài liệu REST APIs của **IQ Server** phân biệt Public và Experimental APIs; hướng dẫn đó áp dụng cho IQ Server. Không chuyển nhãn Public/Experimental của IQ API sang Nexus Repository API nếu trang docs của Nexus không nói như vậy.

Luôn chọn đúng API reference: Nexus Repository, IQ Server/Lifecycle hoặc sản phẩm khác.

## 5. Thiết kế REST automation an toàn

### 5.1. Bắt đầu bằng tác vụ native

Trước khi gọi API, kiểm tra Nexus UI/task có chức năng native đáp ứng use case không. Sonatype khuyến nghị không dùng REST API khi chức năng có sẵn làm việc tốt hơn. Ví dụ cleanup policies thường phù hợp hơn việc tự tìm component rồi gọi delete API hàng loạt.

Ưu tiên theo thứ tự:

1. Native repository feature/policy/task trong UI;
2. Public REST API được tài liệu hóa;
3. Integration/CLI chính thức hoặc webhook;
4. Beta endpoint được support, sau khi review contract;
5. Feature request nếu chức năng chưa có API/UI được hỗ trợ.

Tránh Groovy chỉ để thay thế một thao tác native đã có.

### 5.2. Authentication và permission

Automation nên dùng service identity riêng, không dùng admin account chung. Cấp đúng privilege cần thiết cho operation.

| Automation | Quyền gợi ý |
| --- | --- |
| Health monitor | Status/read phù hợp |
| Inventory/report | Read/search/browse |
| Repository provisioning | Repository management được phê duyệt |
| User/role provisioning | Security administration scope giới hạn |
| Component cleanup | Cleanup policy/task hoặc delete privilege được kiểm soát |
| Webhook receiver | Không cần Nexus admin; bảo vệ endpoint nhận sự kiện riêng |

Không suy từ HTTP method rằng operation an toàn. GET cũng có thể trả metadata nhạy cảm; POST/PUT/DELETE thường có side effects cần approval và audit.

### 5.3. Idempotency

Automation cần an toàn khi retry hoặc chạy lại:

- Kiểm tra object đã tồn tại trước khi create;
- Nếu tồn tại, so cấu hình thực tế với desired state;
- Chỉ update field có chủ ý;
- Không xóa/recreate repository chỉ để ép state khớp;
- Dùng tên/ID ổn định;
- Ghi before/after diff và kết quả.

Ví dụ logic provisioning:

```text
desired = load_repository_definition()
current = GET repository by name

if current does not exist:
    POST create using version-specific schema
else if current matches desired:
    report no change
else:
    review diff
    PUT/PATCH only supported fields after approval

GET again and verify the resulting configuration
```

Đây là pseudocode, không phải API schema. Đọc OpenAPI của instance để chọn exact path, body và method.

### 5.4. Retry và error handling

Phân nhóm lỗi:

| HTTP/response | Hướng xử lý |
| --- | --- |
| 400 | Request schema/parameter sai; sửa request, không retry mù |
| 401 | Credential/authentication; kiểm tra secret, realm, expiry |
| 403 | Identity thiếu privilege; review permission, không cấp admin ngay |
| 404 | Path/ID/resource hoặc endpoint không có trên version; đối chiếu spec |
| 409 | Conflict/state hiện tại; đọc lại resource trước retry |
| 429 | Rate limit nếu được áp dụng; backoff và giảm concurrency |
| 5xx | Server/proxy lỗi; retry có giới hạn và kiểm tra side effects trước retry write |

Với request ghi, timeout không có nghĩa server chưa thực hiện. Sau timeout, GET lại resource để xác định side effect trước khi gửi lại POST/DELETE.

### 5.5. Pagination

List endpoints có thể dùng continuation token hoặc cursor. Client cần:

1. Gửi page size trong giới hạn API cho phép;
2. Đọc token tiếp theo từ response;
3. Dừng khi token vắng mặt;
4. Không tự tính offset nếu API dùng opaque cursor;
5. Chịu được item trùng/biến động khi repository thay đổi trong lúc paging;
6. Tránh tải toàn bộ inventory vào memory nếu repository lớn.

Không đoán tên field pagination. Xem response schema của operation.

## 6. Ví dụ REST API thực tế

Các ví dụ dưới đây minh họa kỹ thuật HTTP phổ biến. Kiểm tra đúng method/path, authentication và schema trên instance trước khi chạy.

### 6.1. Health check

Nexus công bố status endpoints trong API reference, ví dụ:

```bash
export NEXUS_URL='https://nexus.example.internal'

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status/writable"
```

`/status` kiểm tra khả năng phục vụ read request; `/status/writable` kiểm tra read/write theo API mô tả. Không nên gọi writable health check từ mọi client thường xuyên nếu nó tạo tải hoặc cần quyền cao; dùng health endpoint phù hợp monitoring design.

### 6.2. Liệt kê repository

Endpoint thường gặp trong Nexus REST API:

```bash
curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/repositories"
```

Response và permission phụ thuộc instance. Nếu identity không có quyền list, không giải quyết bằng admin token trong pipeline thông thường; yêu cầu đúng read permission.

### 6.3. Lấy OpenAPI và kiểm tra operation

```bash
curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/swagger.json" \
  -o nexus-openapi.json
```

Dùng Swagger UI hoặc OpenAPI tooling để tìm operation cần dùng. Khi generate client, kiểm tra quality của generated models, nullable fields, pagination và các schema đặc thù trước khi tích hợp production.

### 6.4. Authentication

Nexus có thể được cấu hình với nhiều cơ chế authentication. Một số endpoint dùng HTTP Basic theo user credential; cấu hình khác có thể cung cấp token hoặc integration-specific mechanism. Không mặc định tất cả instance chấp nhận Bearer token.

Ví dụ minh họa Basic auth trong môi trường lab:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories"
```

Trong CI, inject secret từ credential store, mask variable và không bật shell tracing. Một số shell/process monitor có thể quan sát command arguments; với workload nhạy cảm hãy dùng credential helper/secret file có permission giới hạn hoặc auth mechanism mà tổ chức hỗ trợ. Không hard-code secret trong script.

### 6.5. Delete component — operation có side effect

API reference có thể công bố endpoint xóa component theo ID. Dùng delete chỉ sau khi xác định policy, retention và impact. Sonatype khuyến nghị cleanup policies cho cleanup định kỳ quy mô lớn; đừng tự viết script quét rồi delete toàn repository nếu native cleanup đáp ứng.

Trước delete:

1. Xác định repository và component ID từ API response.
2. Kiểm tra version/asset references và release policy.
3. Chạy dry-run/report.
4. Yêu cầu approval nếu tác động release/production.
5. Ghi audit/change record.
6. Xóa qua endpoint được document và verify trạng thái sau đó.

Không đưa một DELETE request copy/paste vào pipeline chạy không kiểm soát.

## 7. OpenAPI và client generation

OpenAPI giúp client sử dụng đúng schema hơn khi gọi HTTP trực tiếp. Tuy nhiên spec không bảo đảm mọi generated client hoàn hảo.

### 7.1. Quy trình

1. Tải swagger.json từ đúng Nexus instance.
2. Xác định Nexus version/build và thời điểm export.
3. Review operation IDs, tags, schema, required fields và response types.
4. Generate client bằng toolchain được tổ chức phê duyệt.
5. Viết adapter mỏng cho auth, retries, pagination và error mapping.
6. Test contract với Nexus test instance cùng version.
7. Chạy regression trước khi nâng cấp Nexus/client.

### 7.2. Không pin duy nhất vào tài liệu latest

API reference online có thể phản ánh release mới hơn server đang chạy. Với production, lưu spec snapshot từ instance và kiểm tra diff khi upgrade. Nếu operation chỉ xuất hiện ở version mới hơn, client cần feature detection hoặc minimum version check.

### 7.3. URL encoding và request parsing

Sonatype nêu Nexus Repository 3.81.0 chuyển sang Jetty 12 với URL parsing nghiêm ngặt hơn. Request malformed có thể trả 404 dù trước đó từng được chấp nhận. Theo hướng dẫn:

- Tuân thủ RFC 3986;
- Encode ký tự đặc biệt trong query parameters, ví dụ dấu nháy kép thành `%22` khi thực sự là dữ liệu;
- Tránh gửi quote thừa trong repository parameter;
- Không tự nối chuỗi URL có ký tự đặc biệt mà bỏ qua encoding.

Ví dụ giá trị repository đúng thường là `repository=maven-releases`, không cần nhúng dấu quote. Nếu parameter thực sự có quote, encode theo contract.

## 8. Groovy scripting: vì sao bị giới hạn?

### 8.1. Disabled by default

Sonatype thông báo từ Nexus Repository 3.21.2, Groovy scripting engine bị disabled by default như một biện pháp bảo mật. Điều này ảnh hưởng Groovy scripts được gọi qua REST API và scheduled tasks.

Script execution trong process Nexus có thể thực hiện hành động rộng hơn một API operation cụ thể. Nếu attacker có quyền tạo/chỉnh/chạy script, tác động có thể vượt xa quyền consumer thông thường.

### 8.2. Script API không giống public repository API

Các endpoint script thường dùng để:

- Liệt kê scripts đã lưu;
- Tạo/upload Groovy source;
- Đọc hoặc cập nhật script;
- Xóa script;
- Chạy script.

Chúng là control surface cho code execution. Không nên chọn Script API chỉ vì endpoint thuận tiện hơn REST endpoint domain-level đã được công bố.

### 8.3. Internal APIs không ổn định

Groovy scripts thường sử dụng object/service nội bộ của Nexus. Sonatype cảnh báo các API này không được công bố đầy đủ và có thể thay đổi, làm script lỗi sau upgrade. Script có thể gây performance issue hoặc làm hư hại server/data nếu thao tác sai.

Do đó:

- Không dùng internal object để thay thế endpoint public;
- Không copy Groovy script từ blog/forum mà không review;
- Không chạy thử script chưa hiểu trên production;
- Không cho phép developer hoặc CI consumer có quyền execute script;
- Không giữ script chạy định kỳ nếu có cleanup/task native thay thế.

### 8.4. Trạng thái vòng đời Groovy scripting

Tài liệu Sonatype hiện có mốc thời gian cần đọc cẩn thận:

- Trang **Script API** và **Managing and Running Scripts** ghi Groovy scripting support được lên kế hoạch đạt end of life vào **tháng 12/2026**.
- Trang **Nexus Repository 3 Feature Status** hiện ghi Groovy scripting ở trạng thái **Sunset**, scheduled for **March 2027**.

Hai trang chính thức đang dùng cách diễn đạt/mốc khác nhau. Tại thời điểm biên soạn (30/11/2026), cần xem đây là tính năng ở giai đoạn kết thúc hỗ trợ và ưu tiên migration ngay; xác nhận mốc áp dụng cho subscription/release cụ thể với Sonatype. Không thiết kế automation mới dựa trên Groovy.

## 9. Thay đổi bảo mật trong Nexus 3.98

Release notes của Nexus Repository 3.98.0–3.98.3 nêu các kiểm soát riêng cho việc tạo và chạy Groovy scripts:

| Property | Kiểm soát | Default được công bố |
| --- | --- | --- |
| `nexus.scripts.allowCreation` | Tạo/cập nhật script source | Disabled by default |
| `nexus.scripts.allowExecution` | Thực thi script | `false` |

Đối với 3.98, việc execution được kiểm soát riêng. Nếu instance phụ thuộc script cũ hoặc scheduled `Admin - Execute script`, cần đọc hướng dẫn release và đánh giá property trước upgrade. Việc đặt `allowExecution=true` chỉ để duy trì script không làm giảm rủi ro hoặc kéo dài lifecycle support.

Không bật script execution trên production chỉ vì task cũ ngừng chạy. Trước tiên tìm chức năng UI/REST API thay thế và lập migration plan.

## 10. Chiến lược thay thế Groovy bằng REST API/UI

### 10.1. Lập inventory script hiện có

Với từng script/task, ghi:

| Trường | Nội dung |
| --- | --- |
| Script/task name | Tên hiện tại |
| Trigger | Manual/scheduled/REST invocation |
| Purpose | Tác vụ nghiệp vụ |
| Internal API used | Object/service hoặc JAR phụ thuộc |
| Side effects | Repository, blob, user, role, database |
| Frequency/runtime | Tần suất và thời gian chạy |
| Owner | Team chịu trách nhiệm |
| Failure impact | Ảnh hưởng khi lỗi |
| Replacement | UI task/REST endpoint/webhook/native feature |

Không chỉ chuyển source Groovy sang client khác theo kiểu một-một. Hãy tách tác vụ nghiệp vụ và xác định API public hỗ trợ từng phần.

### 10.2. Mapping mẫu

| Công việc Groovy cũ | Ưu tiên thay thế |
| --- | --- |
| List repository | Repository REST API GET |
| Read component/assets | Search/components/assets REST API |
| Health checks | Status endpoints/monitoring |
| Create/update repository | UI hoặc repository REST operation được hỗ trợ trên version |
| Create/update user/role | Security REST API và approval workflow |
| Cleanup artifact hàng loạt | Cleanup policy và scheduled cleanup task native |
| Trigger native maintenance | Task API/UI được công bố nếu có; nếu không dùng vận hành được hỗ trợ |
| Thao tác nội bộ không có API | Feature request hoặc quy trình hỗ trợ khác; không dựa vào internal API chưa công bố |

Mapping phải xác nhận với API spec của instance. Không phải mọi thao tác từng làm được bằng Groovy đều có REST endpoint tương đương.

### 10.3. Kế hoạch migration

1. Inventory script và task đang chạy.
2. Phân loại theo business outcome, side effect và criticality.
3. Tìm native UI/task/API được support.
4. Xác minh endpoint/schema/permissions trong swagger.json.
5. Viết REST client có idempotency và dry-run.
6. Test trên clone/QA instance cùng version.
7. Chạy shadow mode để so sánh output với script hiện tại.
8. Cut over từng tác vụ, tắt lịch chạy script cũ.
9. Theo dõi error, duration và audit.
10. Xóa script legacy sau khi xác nhận không còn caller và tuân thủ retention.

### 10.4. Khi không có API thay thế

Sonatype khuyến nghị gửi feature request qua Ideas Portal nếu use case chưa được UI hoặc REST APIs hỗ trợ. Với tác vụ vận hành thiết yếu, đánh giá lựa chọn chính thức cùng Sonatype Support; không lén gọi Java/Groovy internals hoặc sửa database trực tiếp.

## 11. Kiểm thử REST automation

### 11.1. Test matrix

| Test | Mục tiêu | Kết quả mong muốn |
| --- | --- | --- |
| Connectivity/TLS | Đúng host và certificate | Handshake hợp lệ |
| Authentication | Credential hợp lệ/không hợp lệ | Được xác thực hoặc 401 |
| Authorization | Read identity gọi read/write operation | Read allow; write deny |
| Schema validation | Body/parameter hợp lệ | Response đúng contract |
| Pagination | Danh sách nhiều trang | Đọc đủ item, không loop vô hạn |
| Idempotency | Chạy automation hai lần | Lần hai không tạo side effect thừa |
| Retry | Timeout/5xx | Retry có giới hạn và kiểm tra trạng thái |
| Version compatibility | Spec/client trên phiên bản mục tiêu | Operation tồn tại và behavior đúng |
| Audit | Thay đổi repository/security | Ghi nhận actor và thời điểm |

### 11.2. Test trên instance không phải production

Sonatype khuyến nghị test scripts trên môi trường kiểm thử/backup thay vì production. Nguyên tắc này càng quan trọng với API write/delete:

- Dùng Nexus QA/staging có cấu hình tương đương;
- Dùng artifact/repository test riêng;
- Backup trước thử nghiệm có side effect;
- Không test delete bằng production component;
- Giữ audit log và request ID;
- Có rollback plan.

### 11.3. Quan sát và vận hành

Log automation nên ghi:

- Run ID và correlation/request ID;
- Nexus base URL/version;
- Operation ID, method và path đã mask dữ liệu nhạy cảm;
- Identity/service account name;
- HTTP status, duration, retry count;
- Resource ID và before/after summary;
- Final verdict và incident/change reference.

Không log Authorization header, password, token, cookie, private key hoặc nội dung component nhạy cảm.

## 12. Ví dụ khung client có kiểm tra lỗi

Ví dụ Python dưới đây là mẫu client HTTP tổng quát, không phụ thuộc SDK riêng. Cần cài `requests`, dùng secret injection của runner và thay path/query theo API spec thực tế. Với task trong worker module, đây chỉ là ví dụ học tập; không chạy script trên production.

```python
import os
import sys
import requests
from requests.auth import HTTPBasicAuth

base_url = os.environ["NEXUS_URL"].rstrip("/")
username = os.environ["NEXUS_USER"]
password = os.environ["NEXUS_PASSWORD"]

session = requests.Session()
session.auth = HTTPBasicAuth(username, password)
session.headers.update({"Accept": "application/json"})

def get_json(path: str) -> object:
    url = f"{base_url}{path}"
    response = session.get(url, timeout=(5, 30))
    if response.status_code == 401:
        raise RuntimeError("Nexus authentication failed")
    if response.status_code == 403:
        raise RuntimeError("Nexus identity lacks permission")
    response.raise_for_status()
    return response.json()

try:
    status = get_json("/service/rest/v1/status")
    print({"nexus_status": status})
except (requests.RequestException, RuntimeError, KeyError) as exc:
    print(f"Nexus API check failed: {exc}", file=sys.stderr)
    raise SystemExit(1)
finally:
    session.close()
```

Ví dụ chỉ minh họa GET health status. Khi mở rộng thành write client, cần schema validation, pagination, retry policy, idempotency và audit. Không hiển thị response body nếu có khả năng chứa thông tin nhạy cảm.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| API docs không mở trong UI | Thiếu `nx-settings-read` hoặc UI khác version | Xác minh privilege và vị trí API view |
| `/service/rest/swagger.json` trả 404 | Sai context path/host, reverse proxy rewrite hoặc version | Kiểm tra base URL, path và request log |
| Request trả 404 sau upgrade | URL encoding nghiêm ngặt hơn từ Jetty 12/Nexus 3.81+ | Kiểm tra RFC 3986 và percent-encoding |
| 401 | Credential sai/expired/realm khác | Xác minh auth method, secret và realm |
| 403 | Thiếu operation privilege | Đọc required permissions trong OpenAPI |
| 400 | Body/schema/parameter không đúng | So request với OpenAPI schema |
| 409 | Conflict với state hiện tại | GET resource và xử lý idempotently |
| 5xx/timeout sau POST | Server có thể đã thực hiện side effect | GET lại resource trước retry |
| Script list được nhưng run fail | Execution disabled hoặc version property | Kiểm tra 3.98 script properties và lifecycle status |
| Scheduled script dừng sau upgrade 3.98 | `nexus.scripts.allowExecution` mặc định false | Migration sang UI/REST, không tự bật lại |
| Script hoạt động ở bản cũ nhưng lỗi sau upgrade | Internal APIs/JAR thay đổi | Thay thế bằng public REST endpoint |
| Automation lấy thiếu components | Bỏ qua continuation token | Theo pagination schema của endpoint |

## 14. Bài thực hành: thay một thao tác Groovy bằng REST API

### Điều kiện

- Nexus Repository lab hoặc staging;
- Có quyền đọc API spec và một service identity read-only;
- Có thể truy cập `/service/rest/swagger.json`;
- Có Python/HTTP client trên máy lab;
- Không cần bật Groovy script execution.

### Bước A — Lấy API spec

1. Truy cập OpenAPI JSON của instance.
2. Ghi Nexus version và thời điểm tải.
3. Mở Swagger UI hoặc công cụ OpenAPI.
4. Tìm operation health/status hoặc list repository.

### Bước B — Thiết kế API client

1. Chọn GET operation chỉ đọc.
2. Xác định permission và auth method.
3. Viết client với timeout và xử lý 401/403.
4. Gọi từ runner lab bằng service identity.
5. Lưu status, duration và response đã lọc dữ liệu nhạy cảm.

### Bước C — Review một script legacy

Chọn một Groovy script lab đã có và ghi purpose, trigger, internal APIs, side effects và owner. Không cần bật execution để đọc/review source nếu policy cho phép.

### Bước D — Mapping sang REST/UI

Tìm UI/task/API được hỗ trợ để thực hiện cùng business outcome. Nếu không có endpoint, đánh dấu gap và chuẩn bị feature request; không tự gọi internal service.

### Bước E — So sánh kết quả

| Tiêu chí | Groovy legacy | REST/UI replacement |
| --- | --- | --- |
| Business outcome | Ghi | Ghi |
| Permission cần | Script creation/execution | Endpoint-level privileges |
| API stability | Internal objects có thể đổi | Contract được công bố theo version |
| Failure handling | Phụ thuộc script author | HTTP status/schema/retry rõ ràng |
| Audit | Script/task execution evidence | API actor/request/change evidence |
| Security exposure | Code chạy trong server process | Client gọi operation được cấp |
| Migration status | Retire theo plan | Owner và version support rõ |

### Tiêu chí đạt

- Lấy được OpenAPI spec từ đúng instance;
- Xác định đúng endpoint, method, body và permission;
- REST client chạy được với read-only/service identity phù hợp;
- Có xử lý 401/403/timeout và không log secret;
- Tác vụ legacy có mapping thay thế hoặc gap được ghi nhận;
- Không phải bật Groovy execution để hoàn thành bài lab.

## 15. Checklist production

- [ ] Đã kiểm tra UI/task native trước khi dùng API.
- [ ] API contract lấy từ đúng Nexus instance/version.
- [ ] Operation, method, request/response schema được review.
- [ ] Beta endpoint được kiểm tra trong API docs/release notes.
- [ ] Không nhầm Nexus API với IQ Server API.
- [ ] Service identity có quyền tối thiểu.
- [ ] Credential lấy từ secret manager và được mask.
- [ ] Client có timeout, error mapping và bounded retry.
- [ ] Write operations có idempotency, dry-run/approval khi cần.
- [ ] Pagination dùng continuation token/cursor đúng schema.
- [ ] Version compatibility được kiểm tra trong upgrade pipeline.
- [ ] API response và generated models được validate.
- [ ] Không gọi internal Nexus objects qua Groovy trong automation mới.
- [ ] Groovy scripts/tasks hiện hữu có inventory và migration owner.
- [ ] Không bật `nexus.scripts.allowExecution` nếu chưa có exception được duyệt.
- [ ] Cleanup dùng native cleanup policy/task khi phù hợp.
- [ ] Audit log ghi actor, operation, resource và request ID.
- [ ] Test write/delete trên staging/backup, không khám phá trên production.
- [ ] Có rollback, monitoring và runbook cho automation.

## 16. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype theo Nexus release đang triển khai:

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API, OpenAPI JSON endpoint, Swagger UI và beta endpoint support.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): endpoint, method, request/response và permissions.
3. [Sonatype — Script API](https://help.sonatype.com/en/script-api.html): Groovy script API, disabled-by-default và lifecycle notice.
4. [Sonatype — Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html): lưu, chạy script qua UI/task/API và EOL notice.
5. [Sonatype — Writing Scripts](https://help.sonatype.com/en/writing-scripts.html): Groovy scripting environment và cảnh báo lifecycle.
6. [Sonatype — Nexus Repository 3 Feature Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-feature-status.html): trạng thái/sunset của scripting.
7. [Sonatype — Nexus Repository 3.94.0–3.94.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html): thông báo lifecycle Groovy scripting.
8. [Sonatype — Nexus Repository 3.98.0–3.98.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-98-0-release-notes.html): property tách quyền tạo và thực thi script.
9. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): sử dụng Swagger, tránh Groovy internals và test ngoài production.

## 17. Tổng kết

REST API công khai và Groovy Script API giải quyết hai nhu cầu khác nhau. REST API cung cấp contract HTTP/OpenAPI có thể kiểm tra theo đúng Nexus instance, permission và version. Groovy script chạy code trong process Nexus, thường dựa vào internal APIs chưa được công bố đầy đủ, bị disabled by default và có rủi ro về bảo mật, hiệu năng, dữ liệu cùng khả năng tương thích.

Với automation mới, hãy tìm native UI/task hoặc public REST endpoint trước; tải OpenAPI từ `/service/rest/swagger.json`, kiểm tra permission, schema, pagination và version behavior, rồi xây client idempotent có secret management, retry và audit. Groovy scripting đang ở giai đoạn cuối vòng đời; các trang Sonatype hiện nêu mốc EOL December 2026 và sunset March 2027, vì vậy cần kiểm kê và chuyển đổi ngay, đồng thời xác nhận lịch áp dụng cụ thể với Sonatype.
