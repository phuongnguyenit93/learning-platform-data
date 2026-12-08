# Phân biệt chọn tenant với xác minh quyền truy cập tenant

Trong một nền tảng Jaeger v2 phục vụ nhiều nhóm hoặc nhiều khách hàng, một request thường mang theo thông tin tenant để hệ thống biết cần truy vấn hoặc ghi dữ liệu thuộc phạm vi nào. Tuy nhiên, giá trị tenant do client gửi chỉ giúp chọn ngữ cảnh xử lý. Nó không chứng minh client có quyền truy cập tenant đó.

Chọn tenant (tenant selection) là xác định phạm vi dữ liệu mà request muốn làm việc. Xác minh quyền truy cập tenant (tenant authorization) là kiểm tra danh tính đã được xác thực có được phép thực hiện hành động cụ thể trong phạm vi đó hay không. Hai bước phải được thực hiện độc lập và theo đúng thứ tự. Nếu hệ thống chỉ đọc một header như X-Tenant-ID rồi dùng giá trị đó để lọc dữ liệu, người dùng có thể thay tenant ID và đọc trace của tenant khác.

Trong Jaeger v2, OTLP tiếp nhận trace và Query API phục vụ truy vấn dữ liệu đã lưu. Cách triển khai multi-tenancy có thể nằm ở gateway, authentication proxy, query layer, storage adapter hoặc nền tảng bao quanh Jaeger. Không nên giả định mọi Jaeger v2 distribution đều có cùng cơ chế tenant isolation tích hợp sẵn. Cần xác định điểm thực thi tenant context và authorization trong deployment thực tế.

## 1. Tenant selection và tenant authorization khác nhau

Hai khái niệm có mục đích khác nhau:

| Khái niệm | Câu hỏi | Đầu vào điển hình | Kết quả |
|---|---|---|---|
| Tenant selection | Request muốn thao tác trong tenant nào? | Path, host, request header hoặc lựa chọn trong giao diện | Tenant context được đề xuất cho request |
| Authentication | Ai đang gửi request? | Session, JWT, mTLS certificate hoặc service identity | Principal đã được xác thực |
| Tenant authorization | Principal có quyền vào tenant đã chọn không? | Principal, membership, role, action và resource | Allow hoặc deny |
| Data isolation | Backend bảo đảm dữ liệu chỉ thuộc tenant được phép được đọc/ghi như thế nào? | Tenant context đã được xác thực và policy | Truy vấn/ghi dữ liệu trong đúng phạm vi |

Ví dụ, một người dùng đăng nhập thành công và gửi request với header X-Tenant-ID: team-a. Authentication cho biết người dùng là principal user-42. Tenant selection đề xuất team-a. Authorization cần kiểm tra user-42 có membership hoặc quyền phù hợp với team-a và hành động search-traces hay không.

Nếu user-42 chỉ thuộc team-b, request phải bị từ chối dù header chứa team-a là giá trị hợp lệ. Việc tenant tồn tại trong hệ thống cũng không có nghĩa mọi principal đều được truy cập tenant đó.

## 2. Luồng xử lý đúng cho request có tenant

Một luồng an toàn cần xác thực principal trước, sau đó giải quyết tenant context và kiểm tra quyền trước khi truy cập storage:

~~~text
Client
  |
  | Request + tenant selector
  v
Authentication gateway
  |
  | Verify session/JWT/mTLS
  v
Authenticated principal
  |
  | Resolve requested tenant
  v
Tenant authorization policy
  |
  +---- Deny ---> 403 / audit event
  |
  v
Trusted tenant context
  |
  v
Jaeger Query / ingest gateway
  |
  v
Tenant-aware storage boundary
  |
  v
Trace data for authorized tenant
~~~

Các bước nên có:

1. Xác thực credential và tạo principal đáng tin cậy.
2. Đọc tenant selector từ nguồn được thiết kế, ví dụ path hoặc header.
3. Chuẩn hóa tenant ID và kiểm tra tenant tồn tại, đang hoạt động.
4. Kiểm tra principal có quyền thực hiện action trong tenant đó.
5. Tạo tenant context nội bộ đã được xác minh.
6. Truyền context đến query/storage boundary bằng kênh nội bộ đáng tin cậy.
7. Áp dụng tenant filter hoặc backend authorization trong mọi thao tác đọc/ghi.
8. Ghi audit event phù hợp mà không để lộ trace payload nhạy cảm.

Không cho phép bước 5 xảy ra chỉ vì client gửi một tenant ID. Tenant context chỉ trở thành trusted context sau khi authorization thành công.

## 3. Các cách chọn tenant thường gặp

Một hệ thống có thể chọn tenant từ nhiều nguồn. Mỗi cách có ưu và nhược điểm:

| Nguồn selector | Ví dụ | Lưu ý |
|---|---|---|
| HTTP header | X-Tenant-ID: team-a | Dễ tích hợp nhưng client có thể tự thay đổi |
| URL path | /tenants/team-a/traces | Dễ nhìn thấy trong log và URL; vẫn cần authorization |
| Host/subdomain | team-a.observe.example.com | Cần kiểm soát domain mapping và proxy |
| Token claim | tenant_id trong JWT | Claim có chữ ký nhưng vẫn cần kiểm tra semantics và membership |
| Session selection | Tenant người dùng chọn trong UI | Server phải xác minh selection với membership hiện tại |
| Service configuration | Tenant cố định của workload | Phù hợp workload chuyên biệt, nhưng cần bảo vệ cấu hình và credential |

Không có selector nào tự thay thế authorization. Header có thể bị giả mạo. Path có thể bị sửa. Host có thể bị điều khiển nếu proxy không xác minh routing. Claim trong token có thể chỉ biểu diễn tenant mặc định hoặc danh sách membership, không nhất thiết cho phép mọi action. Session có thể cũ sau khi quyền bị thu hồi.

Một số hệ thống dùng tenant claim trong token làm tenant mặc định. Nếu người dùng có thể chọn nhiều tenant, server vẫn cần xác minh tenant được chọn nằm trong tập tenant mà principal có quyền truy cập tại thời điểm request.

## 4. Vì sao không được tin X-Tenant-ID trực tiếp?

HTTP header là dữ liệu do caller kiểm soát trừ khi nó được một thành phần tin cậy loại bỏ và tạo lại sau khi xác thực. Nếu gateway nhận X-Tenant-ID từ Internet rồi chuyển nguyên header vào Jaeger Query, client có thể thử tenant ID khác.

Một lỗi thiết kế thường gặp:

~~~text
tenant = request.header["X-Tenant-ID"]
query = storage.search(tenant_id = tenant, filters = request.filters)
return query
~~~

Đoạn logic này chỉ chọn tenant theo input. Nó không xác minh principal có quyền vào tenant đó. Kẻ tấn công có thể thay team-a bằng team-b và thử đọc dữ liệu của team-b.

Luồng đúng phải gắn tenant với principal đã xác thực:

~~~text
principal = authenticate(request.credentials)
requested_tenant = normalize(request.header["X-Tenant-ID"])

if not authorization.allows(principal, requested_tenant, "search-traces"):
    deny()

trusted_context = create_trusted_tenant_context(
    principal,
    requested_tenant
)

return query_service.search(trusted_context, request.filters)
~~~

Đây là pseudo-code minh họa, không phải API cụ thể của Jaeger. Điểm quan trọng là authorization được thực hiện trước khi tenant context được tin cậy và trước khi storage query chạy.

Nếu gateway có thể nhận header tenant từ client, cần loại bỏ header đó tại biên và chỉ thêm header nội bộ mới sau khi xác minh. Có thể dùng tên header nội bộ riêng, nhưng tên header không phải ranh giới bảo mật; ranh giới là proxy không cho client giả mạo giá trị và downstream chỉ tin proxy đã xác thực.

## 5. Authentication không đồng nghĩa với tenant authorization

Một JWT hợp lệ chỉ chứng minh token được phát hành bởi issuer tin cậy và chưa hết hạn theo các điều kiện kiểm tra. Nó không tự chứng minh người giữ token được phép đọc mọi tenant.

Khi xác thực JWT/OIDC, cần kiểm tra ít nhất:

- Chữ ký theo issuer và key hợp lệ.
- Issuer và audience đúng với API.
- Thời hạn exp và các điều kiện thời gian liên quan.
- Subject hoặc principal identity.
- Token type và scope phù hợp với API.
- Claim tenant nếu có, cùng semantics mà issuer cam kết.

Sau authentication, authorization cần kiểm tra quan hệ giữa principal và tenant. Ví dụ, role operator có thể chỉ được truy cập tenant được giao quản lý; role viewer có thể được search trace nhưng không được thay đổi cấu hình; service identity có thể chỉ ingest trace vào một tenant cố định.

Không nên coi claim role hoặc tenant trong token là đủ nếu hệ thống cần hỗ trợ thu hồi quyền nhanh. Token có thể còn hiệu lực sau khi membership bị thu hồi. Tùy yêu cầu, dùng authorization service, membership cache có TTL ngắn hoặc cơ chế revocation phù hợp.

## 6. Xây dựng authorization decision theo principal, tenant và action

Quyết định quyền nên dựa trên ít nhất bốn yếu tố:

- Principal: người dùng hoặc workload đã được xác thực.
- Tenant: phạm vi dữ liệu được chọn.
- Action: thao tác cần thực hiện.
- Resource: loại dữ liệu hoặc tài nguyên cụ thể.

Ví dụ:

| Principal | Tenant | Action | Kết quả minh họa |
|---|---|---|---|
| user-42, role viewer | team-a | search-traces | Allow nếu membership còn hiệu lực |
| user-42, role viewer | team-a | delete-trace | Deny |
| user-42 | team-b | search-traces | Deny nếu không có membership |
| collector-prod-a | team-a | ingest-traces | Allow nếu workload được gán tenant-a |
| collector-prod-a | team-b | ingest-traces | Deny |
| platform-admin | team-b | search-traces | Theo policy quản trị được phê duyệt |

RBAC có thể gán role như viewer, investigator hoặc admin trong một tenant. ABAC có thể bổ sung điều kiện environment, service, incident scope hoặc thời gian. Dù dùng mô hình nào, quyết định phải kiểm tra tenant và action cụ thể.

Quyền đọc và quyền ghi nên được tách. Một người được search trace không nhất thiết được ingest, archive hoặc xóa trace. Một Collector được ghi trace vào tenant không nên tự động được quyền query dữ liệu của tenant đó.

## 7. Tạo tenant context đáng tin cậy

Sau khi authorization thành công, hệ thống cần một biểu diễn tenant context nhất quán để truyền qua các lớp. Context có thể chứa:

- tenant ID chuẩn hóa.
- principal ID hoặc workload identity.
- action đã được cho phép.
- request ID/correlation ID.
- policy version hoặc thời điểm xác minh nếu cần audit.
- scope bổ sung như environment hoặc project.

Không nên đưa credential gốc, access token hoặc dữ liệu nhạy cảm vào context nếu downstream không cần. Tenant context nên có cấu trúc rõ ràng và chỉ được tạo bởi thành phần tin cậy.

Nếu context được truyền qua header nội bộ, cần bảo đảm:

1. Proxy biên xóa header cùng tên do client gửi.
2. Gateway xác thực principal và tenant authorization.
3. Gateway tạo giá trị nội bộ đã xác minh.
4. Network policy chỉ cho gateway được gọi query service nội bộ.
5. Query service chỉ tin header từ gateway hoặc xác minh chữ ký của context.
6. Không expose đường truy cập trực tiếp bỏ qua gateway.

Một lựa chọn khác là truyền context trong gRPC metadata nội bộ hoặc object context trong cùng process. Dù dùng cơ chế nào, downstream phải biết nguồn phát hành và cách xác minh.

## 8. Tenant selection trong luồng ingest OTLP

Tenant isolation không chỉ áp dụng cho query. Trace ingest cũng phải được gán vào tenant đúng, nếu không dữ liệu có thể bị ghi vào sai phạm vi ngay từ đầu.

Một Collector có thể được cấu hình cố định cho một tenant, hoặc nhận tenant context từ gateway đã xác thực. Với workload chuyên biệt, tenant ID có thể được gắn từ deployment config thay vì cho ứng dụng tự gửi header.

Không nên tin một span attribute như tenant.id hoặc baggage value do ứng dụng tự đặt làm căn cứ authorization. Những trường này hữu ích cho phân loại và quan sát, nhưng có thể do caller kiểm soát. Nếu tenant ID trong trace payload không khớp tenant context đã xác minh, gateway hoặc processor cần từ chối, ghi đè hoặc xử lý theo policy đã định.

Luồng ingest gợi ý:

~~~text
Workload identity / mTLS
          |
          v
OTLP gateway
          |
    authenticate workload
          |
    resolve assigned tenant
          |
    authorize ingest-traces
          |
    stamp trusted tenant context
          |
          v
Jaeger v2 OTLP receiver
          |
       processors
          |
       storage writer
~~~

Nếu Jaeger v2 không có tenant-aware receiver hoặc storage exporter trong distribution hiện tại, cần đặt một gateway/adapter có trách nhiệm gán và bảo vệ tenant context. Không giả định OTLP protocol tự mang tenant security semantics; OTLP mô tả telemetry data, còn cách xác thực và phân quyền phụ thuộc transport/deployment.

## 9. Tenant authorization trong Query API

Mỗi thao tác query phải được kiểm tra quyền với tenant context đã xác minh. Điều này bao gồm:

- Search traces theo service, operation, time range và attributes.
- Get trace theo trace ID.
- Liệt kê service và operation.
- Đọc dependency information.
- Đọc archive trace nếu archive được bật.
- Các API truy vấn bổ sung theo deployment.

Không chỉ áp dụng tenant filter cho search. Một lỗi thường gặp là search được lọc theo tenant nhưng get-by-trace-ID lại truy vấn storage chỉ bằng trace ID. Nếu trace ID bị lộ hoặc đoán được, caller có thể truy cập trace ngoài tenant.

Tương tự, service list hoặc operation list có thể làm lộ tên service của tenant khác nếu endpoint không có tenant scope. Mọi RPC phải xác định action, tenant context và resource scope trước khi truy cập backend.

Một nguyên tắc hữu ích: không có đường query nào được phép bỏ qua tenant authorization chỉ vì request không chứa tenant selector. Nếu API yêu cầu tenant mà thiếu selector, từ chối hoặc áp dụng tenant mặc định được xác minh từ principal theo policy rõ ràng.

## 10. Enforcement tại storage: filter không phải là authorization duy nhất

Query layer có thể thêm tenant filter vào mọi truy vấn, nhưng cần xem đây là một lớp enforcement chứ không phải bảo đảm duy nhất. Nếu query service có bug và quên filter ở một endpoint, storage backend vẫn có thể trả dữ liệu của tenant khác.

Các mô hình lưu trữ thường gặp:

| Mô hình | Cách phân vùng | Điểm cần bảo vệ |
|---|---|---|
| Shared index, tenant field | Mỗi document có tenant ID | Mọi query phải lọc đúng tenant; kiểm soát update/delete |
| Index/alias theo tenant | Mỗi tenant có index hoặc alias riêng | Authorization mapping tenant-to-index và ngăn truy cập alias khác |
| Backend database/schema riêng | Tách tài nguyên theo tenant | Credential/role phải giới hạn đúng database/schema |
| Cluster riêng cho tenant | Hạ tầng tách biệt | Network, credential và lifecycle từng cluster |

Shared index tiết kiệm tài nguyên nhưng phụ thuộc filter enforcement rất chặt. Index riêng giúp phân vùng rõ hơn nhưng tăng số lượng index, mapping và chi phí vận hành. Backend/schema riêng có thể tăng isolation nhưng cần provisioning, backup và migration riêng.

Nếu dùng shared index, tenant field phải được ghi từ trusted context, không lấy trực tiếp từ attribute không tin cậy. Nên có test đảm bảo mọi query path đều thêm tenant filter và backend role không cho query service truy cập ngoài phạm vi nếu có thể cấu hình.

## 11. Tránh IDOR và truy cập chéo tenant qua trace ID

Insecure Direct Object Reference (IDOR) xảy ra khi API cho phép caller truy cập object bằng ID mà không kiểm tra quyền trên object đó. Trace ID là định danh, không phải credential. Biết một trace ID không chứng minh người dùng được phép xem trace.

Ví dụ lỗi:

- Search endpoint lọc theo tenant.
- Người dùng lấy trace ID từ log hoặc một URL chia sẻ.
- Get-by-ID endpoint chỉ gọi storage.get(traceID).
- Storage trả trace mà không kiểm tra tenant.
- Người dùng xem được dữ liệu tenant khác.

Để ngăn lỗi:

1. Xác minh principal và tenant authorization cho request.
2. Lấy tenant scope từ trusted context.
3. Get trace theo cả trace ID và tenant scope.
4. Kiểm tra kết quả thuộc đúng tenant trước khi serialize response.
5. Trả cùng một kiểu lỗi phù hợp cho trace không tồn tại và trace ngoài quyền nếu cần tránh tiết lộ sự tồn tại.
6. Audit các truy cập bị từ chối theo policy.

Không dùng trace ID khó đoán làm biện pháp bảo vệ. Trace ID có thể xuất hiện trong log, URL, ticket hoặc exemplar.

## 12. Cache, pagination và streaming cũng phải có tenant scope

Một query đã được authorization vẫn có thể làm lộ dữ liệu nếu cache key không bao gồm tenant. Ví dụ cache lưu kết quả theo query string nhưng bỏ tenant ID; request từ tenant-b có thể nhận response đã cache cho tenant-a.

Cache key cần bao gồm tenant context đã xác minh, principal scope nếu policy phụ thuộc user và mọi filter ảnh hưởng kết quả. Khi membership hoặc role bị thu hồi, cần cân nhắc invalidation hoặc TTL để quyền cũ không tiếp tục được dùng.

Pagination token cũng có thể mang query state. Token cần được ràng buộc với tenant, filter, caller hoặc được ký để không thể chỉnh sửa. Không chấp nhận page token do client sửa để chuyển sang tenant khác.

Với streaming gRPC hoặc export lớn, authorization cần được kiểm tra ở thời điểm mở stream và có thể cần kiểm tra lại theo thời gian nếu quyền có thể bị thu hồi trong khi stream còn mở. Giới hạn response size và thời lượng stream để giảm rủi ro lạm dụng.

## 13. Tenant context không đồng nghĩa với trace context

OpenTelemetry trace context và tenant security context có mục đích khác nhau:

| Context | Mục đích | Có thể dùng để cấp quyền tenant? |
|---|---|---|
| Trace ID / Span ID | Liên kết span trong một trace | Không |
| W3C traceparent | Truyền trace identity và flags | Không |
| tracestate | Truyền vendor-specific trace state | Không |
| Baggage | Truyền key/value context qua service | Không nên dùng trực tiếp làm bằng chứng quyền |
| Trusted tenant context | Xác định tenant sau authorization | Có, trong phạm vi policy đã xác minh |

Baggage và span attributes có thể đến từ ứng dụng hoặc upstream không tin cậy. Nếu một hệ thống copy tenant ID từ baggage sang storage partition mà không xác minh, caller có thể gán trace vào tenant tùy ý.

Có thể ghi tenant ID đã được xác minh thành resource attribute để hỗ trợ tìm kiếm và phân tích, nhưng giá trị phải được gateway/collector tin cậy gắn hoặc kiểm tra. Dù được lưu thành attribute, authorization vẫn cần được thực thi riêng cho query và storage.

## 14. Tenant lifecycle và thay đổi membership

Tenant có thể được tạo, tạm ngưng, đổi chủ sở hữu hoặc xóa. User/workload membership cũng có thể thay đổi theo thời gian. Authorization cần tính đến lifecycle thay vì chỉ kiểm tra tenant ID có tồn tại.

Các trường hợp cần xử lý:

- Tenant bị suspended: từ chối ingest/query theo policy, kể cả token cũ còn hạn.
- User bị remove khỏi tenant: quyền truy cập phải bị thu hồi trong thời gian xác định.
- Workload đổi tenant: cập nhật deployment identity và credential; không chỉ đổi header.
- Tenant bị xóa: xử lý retention, backup, archive và dữ liệu liên quan theo quy trình.
- Tenant được chuyển giao: cập nhật membership và audit lịch sử quyền.
- Token có nhiều tenant claims: chỉ cho phép tenant đã được chọn và còn quyền.

Không nên cache membership vô thời hạn. Đặt TTL phù hợp, hỗ trợ invalidation hoặc kiểm tra policy online cho thao tác nhạy cảm. Với workload ingest có lưu lượng lớn, có thể dùng credential gắn tenant cố định và rotation để giảm chi phí kiểm tra nhưng cần quy trình thu hồi rõ ràng.

## 15. Audit và logging cho tenant access

Audit log nên trả lời được ai đã truy cập tenant nào, làm hành động gì và quyết định ra sao. Các trường có thể ghi:

- Principal hoặc workload identity.
- Tenant ID đã chuẩn hóa.
- Action như search-traces, get-trace hoặc ingest-traces.
- Kết quả allow/deny và policy reason code.
- Request/correlation ID.
- Timestamp và source service.
- Policy version hoặc authorization decision ID nếu có.

Không ghi access token, private key hoặc toàn bộ trace payload vào audit log. Với request bị từ chối do tenant không tồn tại hoặc caller không có quyền, cân nhắc response không tiết lộ tenant có tồn tại hay không, nhưng audit nội bộ vẫn cần đủ thông tin cho điều tra.

Theo dõi các mẫu bất thường như một principal liên tục thử nhiều tenant ID, truy vấn trace ID không thuộc tenant hiện tại hoặc thay đổi selector thường xuyên. Đây có thể là dấu hiệu enumeration hoặc thử truy cập chéo tenant.

## 16. Kiểm thử tenant isolation

Kiểm thử phải xác minh cả tenant selection và authorization. Một bộ test tối thiểu có thể gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| User thuộc tenant-a chọn tenant-a | Cho phép theo role/action |
| User thuộc tenant-a chọn tenant-b | Deny |
| Không gửi tenant selector khi API bắt buộc | Deny hoặc dùng default tenant đã xác minh |
| Gửi tenant ID không tồn tại | Deny với response không làm lộ thông tin nhạy cảm |
| Sửa X-Tenant-ID sau khi đăng nhập | Không thể đổi tenant ngoài membership |
| JWT có claim tenant-a nhưng selector yêu cầu tenant-b | Deny nếu token/policy không cấp tenant-b |
| Get trace ID của tenant khác | Không trả dữ liệu |
| Service list hoặc dependency query | Chỉ trả dữ liệu trong tenant được phép |
| Pagination token bị sửa tenant | Từ chối token |
| Cache response của tenant-a được gọi từ tenant-b | Không trả response tenant-a |
| Workload collector-a gửi trace gán tenant-b | Từ chối hoặc ghi đè theo policy |
| Membership bị thu hồi | Request tiếp theo bị deny trong SLA thu hồi |

Nên tạo hai tenant test với trace ID và service name riêng. Chạy truy vấn search, get-by-ID, service list, dependency và archive nếu có. Sau đó thử thay selector, sửa token, gọi trực tiếp query service bỏ qua gateway và kiểm tra backend filter. Test cả luồng allow lẫn deny.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Thay header tenant là xem được dữ liệu khác | Header selector được tin trực tiếp | Xác thực principal và authorize membership trước khi tạo context |
| Search được lọc nhưng get-by-ID lộ trace | Endpoint get không áp dụng tenant scope | Enforce tenant ở mọi RPC, kể cả lookup theo ID |
| Query service list lộ tên service | Metadata endpoint thiếu tenant authorization | Bảo vệ service/operation/dependency APIs như trace APIs |
| Tenant A nhận cache của tenant B | Cache key thiếu tenant context | Đưa trusted tenant và authorization scope vào cache key |
| Collector ghi trace sai tenant | Lấy tenant từ span attribute/baggage không tin cậy | Gắn tenant từ workload identity hoặc gateway đã xác minh |
| User vẫn truy cập sau khi bị remove | Token hoặc membership cache còn hiệu lực | TTL/invalidation/revocation phù hợp |
| Query trả dữ liệu chéo khi dùng pagination | Page token không ràng buộc tenant/filter | Ký token và bind với tenant/query context |
| Header nội bộ bị giả mạo | Gateway không xóa header client hoặc backend expose trực tiếp | Strip header tại edge, private network và xác minh nguồn |
| Tenant filter có ở query nhưng storage role quá rộng | Chỉ dựa vào filter ở application layer | Thêm storage isolation/role và test mọi query path |
| Tenant tồn tại nhưng caller không được truy cập | Nhầm existence với authorization | Kiểm tra principal, membership, action và resource |

## 18. Thực hành tốt

- Xem tenant selector là input định tuyến, không phải credential.
- Xác thực principal trước khi giải quyết tenant context.
- Kiểm tra membership và action cụ thể cho mỗi request.
- Tạo trusted tenant context chỉ sau authorization thành công.
- Mặc định deny khi thiếu selector, claim mâu thuẫn hoặc policy không xác định.
- Xóa tenant header do client gửi và chỉ nhận context từ gateway đáng tin cậy.
- Áp dụng tenant scope cho mọi query API, kể cả get-by-ID, service list, dependency và archive.
- Gán tenant cho trace ingest từ workload identity hoặc gateway; không tin baggage/attribute tùy ý.
- Bảo vệ storage bằng tenant field/index/role phù hợp và kiểm thử filter ở mọi đường truy cập.
- Đưa tenant và authorization scope vào cache key, page token và streaming context.
- Quản lý membership revocation, token TTL và tenant lifecycle.
- Audit allow/deny mà không ghi credential hoặc trace payload nhạy cảm.
- Kiểm thử IDOR và cross-tenant access bằng hai tenant riêng biệt.
- Xác minh Jaeger v2 distribution, gateway và storage adapter thực tế có hỗ trợ tenant isolation ở lớp nào; không giả định một header chuẩn được Jaeger tự động authorize.

## 19. Tóm tắt

Tenant selection xác định request muốn làm việc trong phạm vi tenant nào; tenant authorization xác minh principal đã được xác thực có quyền thực hiện action đó trong tenant hay không. Header, URL path, hostname, token claim hoặc lựa chọn trong UI đều có thể cung cấp tenant selector, nhưng không nguồn nào tự chứng minh quyền truy cập.

Với Jaeger v2, tenant context cần được xác minh trước khi ingest hoặc query chạm đến storage. Mọi API đọc, kể cả get-by-trace-ID, service list, dependency và archive, phải áp dụng cùng tenant scope. Cần bảo vệ cache, pagination, streaming và backend để tránh rò rỉ chéo tenant. Hãy coi trace ID, baggage và span attributes là dữ liệu quan sát, không phải credential; chỉ dùng tenant context do thành phần tin cậy tạo sau authorization. Cách tiếp cận này ngăn việc thay một tenant selector đơn giản để truy cập dữ liệu của tenant khác.
