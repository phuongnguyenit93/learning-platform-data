# Query endpoint

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định query endpoint trong API, database, search service, GraphQL và các giao diện truy vấn dữ liệu.
- Mô tả luồng request từ client qua authentication, authorization, query builder tới data store và response.
- Phân biệt endpoint truy vấn ứng dụng với endpoint database trực tiếp và nhận diện rủi ro khi data store bị expose ra mạng.
- Ngăn SQL injection, NoSQL injection và query manipulation bằng parameterized query, schema validation và allowlist.
- Áp dụng authorization theo object, row, tenant và field trước khi trả kết quả.
- Giới hạn filter, sort, pagination, query depth, execution time, concurrency và kích thước response.
- Bảo vệ GraphQL, search DSL, stored procedure, ORM và endpoint quản trị.
- Thiết kế logging, monitoring, cache và kiểm thử query endpoint trong phạm vi được phê duyệt.

## 1. Query endpoint là gì?

**Query endpoint** là giao diện nhận yêu cầu truy vấn để tìm kiếm, đọc, lọc, tổng hợp hoặc lấy dữ liệu từ một data store hay dịch vụ dữ liệu. Endpoint có thể là API HTTP, GraphQL resolver, search API, database listener, RPC method hoặc giao diện quản trị.

Ví dụ:

- API trả danh sách đơn hàng theo trạng thái và khoảng thời gian.
- GraphQL endpoint cho phép client chọn các field và quan hệ cần đọc.
- Search endpoint nhận từ khóa, filter và sort để tìm tài liệu.
- Database endpoint tiếp nhận kết nối SQL hoặc NoSQL trực tiếp.
- Internal query service cung cấp dữ liệu cho dashboard và báo cáo.

Query endpoint là một phần quan trọng của data-store attack surface vì nó quyết định ai có thể truy vấn dữ liệu nào, với cấu trúc và chi phí ra sao. Một endpoint có thể xác thực người gọi nhưng vẫn dễ bị lạm dụng nếu thiếu object-level authorization, cho phép query tùy ý hoặc trả dữ liệu quá rộng.

### 1.1. Hai nhóm endpoint cần phân biệt

**Application query endpoint** nhận request từ client hoặc service, sau đó ứng dụng xác thực, kiểm tra quyền và tạo truy vấn tới database/search engine. Ví dụ: `GET /v1/orders?status=pending`.

**Data-store endpoint** là listener hoặc API của chính database/search engine, ví dụ cổng SQL, MongoDB protocol, Redis, Elasticsearch/OpenSearch hoặc dịch vụ tương đương. Nếu endpoint này có thể truy cập trực tiếp từ mạng không tin cậy, nó cần được bảo vệ như control/data service đặc quyền.

Không nên để client công khai kết nối trực tiếp tới database chỉ vì ứng dụng cần truy vấn dữ liệu. Thông thường, application service là lớp thực thi business authorization và kiểm soát truy cập.

### 1.2. Tác động khi query endpoint không an toàn

- Đọc dữ liệu của user hoặc tenant khác.
- Trích xuất hàng loạt dữ liệu cá nhân hoặc bí mật.
- Thay đổi query logic để vượt điều kiện lọc.
- SQL injection hoặc NoSQL injection.
- Enumeration tài khoản, resource hoặc schema.
- Cạn CPU, memory, connection pool hoặc I/O.
- Lộ metadata, cấu trúc database và thông tin vận hành.
- Tạo cache leak hoặc kết quả không nhất quán giữa các principal.

## 2. Luồng query và trust boundary

Một query endpoint điển hình có luồng:

~~~text
Client / Calling service
          |
          v
   API gateway / ingress
          |
          v
 Authentication + rate limit
          |
          v
 Authorization + tenant context
          |
          v
 Schema validation / query policy
          |
          v
 Parameterized query / ORM / resolver
          |
          v
 Database / Search service
          |
          v
 Result filtering + response DTO
          |
          v
       Client
~~~

Mỗi bước là một ranh giới kiểm soát. Nếu authorization được thực hiện sau khi truy vấn quá rộng, dữ liệu có thể đã đi vào log, cache hoặc bộ nhớ trung gian. Nếu tenant filter chỉ được thêm ở frontend, client có thể bỏ qua.

### 2.1. Trust boundary cần xác định

- Client hoặc service gọi endpoint.
- API gateway và reverse proxy.
- Authentication provider và token validation.
- Tenant resolver và authorization layer.
- Query builder, ORM hoặc GraphQL resolver.
- Database/search cluster.
- Cache, replica, reporting warehouse và data lake.
- Response serializer, log, trace và analytics.

### 2.2. Câu hỏi threat modeling

- Ai có thể gọi endpoint và từ mạng nào?
- Endpoint đọc hay thay đổi dữ liệu?
- Principal được truy vấn object nào?
- Tenant context được xác định từ token, session hay request field?
- Client có thể chọn field, filter, sort, join hoặc query expression không?
- Query có thể chạy lâu hoặc trả hàng triệu record không?
- Có cache chung giữa nhiều user hoặc tenant không?
- Database credential có quyền vượt nhu cầu không?
- Kết quả có chứa dữ liệu nhạy cảm hoặc metadata nội bộ không?

## 3. Inventory query endpoint và data store

Cần kiểm kê cả endpoint công khai, nội bộ và quản trị. Endpoint ít được dùng hoặc chỉ phục vụ dashboard vẫn có thể truy cập được và trở thành đường trích xuất dữ liệu.

### 3.1. Nhóm endpoint

| Nhóm | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| REST query API | List, detail, search, export | BOLA, mass data exposure, injection |
| GraphQL | Query, resolver, nested relation | Depth/cost abuse, field authorization |
| Search service | Search DSL, filter, aggregation | Query DSL injection, data scope bypass |
| Database listener | SQL/NoSQL protocol | Direct access, weak authentication, excessive privilege |
| Reporting/analytics | Dashboard, query builder | Query tùy ý, dữ liệu tổng hợp nhạy cảm |
| Internal RPC | gRPC query method | Service identity và authorization |
| Admin endpoint | Console, query editor, diagnostics | Quyền quản trị và lộ schema |
| Metadata endpoint | Schema, explain, health, metrics | Lộ cấu trúc và trạng thái data store |

### 3.2. Inventory tối thiểu

Với mỗi endpoint, ghi:

- Method, path, protocol và listener/port.
- Owner, service, environment và data store đích.
- Public/internal/admin exposure.
- Authentication và authorization mechanism.
- Principal, tenant và data classification.
- Query language, ORM, driver và phiên bản.
- Filter, sort, field selection và pagination policy.
- Timeout, quota, concurrency và response size.
- Cache behavior và logging policy.
- Network path, database credential và quyền hiệu lực.

### 3.3. Không bỏ quên endpoint phụ

Các endpoint export, autocomplete, lookup, count, report, debug, explain và schema introspection có thể trả dữ liệu hoặc metadata nhiều hơn endpoint chính. Kiểm kê cả endpoint được bật theo feature flag, plugin hoặc môi trường.

## 4. Authentication và authorization cho query

Authentication xác định caller là ai. Authorization xác định caller được đọc dữ liệu nào và thực hiện hành động nào. Query endpoint cần cả hai.

### 4.1. Object-level authorization

Một user có thể gọi endpoint hợp lệ nhưng thay ID để đọc object thuộc user khác. Kiểm tra quyền trên từng object hoặc truy vấn object trong phạm vi quyền của principal.

Không coi ID khó đoán, UUID hoặc database key là cơ chế authorization. Endpoint detail và endpoint list đều cần policy phù hợp.

### 4.2. Tenant isolation

Trong hệ thống multi-tenant, tenant context nên được lấy từ identity đã xác thực hoặc context server-side đáng tin cậy. Không lấy `tenant_id` trong query parameter làm nguồn có thẩm quyền.

- Ràng buộc query với tenant đã xác minh.
- Kiểm tra relation và join không vượt tenant.
- Áp dụng scope ở cả list, detail, count, export và search.
- Kiểm tra cache key có tenant/principal khi cần.
- Dùng database row-level security nếu phù hợp, nhưng không bỏ authorization ở tầng ứng dụng.

### 4.3. Row-level và field-level authorization

Quyền đọc một bảng hoặc object không đồng nghĩa được xem mọi row và mọi field. Ví dụ support agent có thể xem trạng thái đơn hàng nhưng không được xem thông tin thanh toán hoặc private note.

Dùng response DTO hoặc projection theo role/use case. Không query toàn bộ dữ liệu nhạy cảm rồi dựa vào frontend để ẩn field.

### 4.4. Authorization trên relation

Khi query có nested relation, join hoặc include, kiểm tra quyền với từng tài nguyên liên quan. Quyền đọc customer không tự động cấp quyền đọc mọi invoice, payment method hoặc support note gắn với customer đó.

## 5. Query construction và SQL injection

SQL injection xảy ra khi input không tin cậy bị diễn giải như một phần cú pháp SQL. Nguyên nhân phổ biến là nối chuỗi input vào câu query.

### 5.1. Parameterized query

Dùng parameter binding để tách dữ liệu khỏi cấu trúc SQL:

~~~python
# Ví dụ minh họa: tham số được bind riêng với câu SQL.
cursor.execute(
    "SELECT id, status FROM orders WHERE customer_id = %s AND status = %s",
    (customer_id, status)
)
~~~

Placeholder và cú pháp binding phụ thuộc driver/database. Dùng API parameterized query chính thức của thư viện. Không tự escape chuỗi rồi xem đó là biện pháp tương đương.

### 5.2. Identifier và sort direction

Parameter binding thường dành cho value, không tự động bind table name, column name hoặc keyword. Nếu client có thể chọn sort field, dùng allowlist:

~~~python
allowed_sort = {
    "created": "created_at",
    "total": "total_amount",
    "status": "status"
}
sort_column = allowed_sort.get(requested_sort, "created_at")
direction = "DESC" if requested_direction == "desc" else "ASC"

query = (
    "SELECT id, status FROM orders "
    "WHERE customer_id = %s "
    f"ORDER BY {sort_column} {direction}"
)
cursor.execute(query, (customer_id,))
~~~

Trong ví dụ, phần identifier và direction chỉ được chọn từ giá trị cố định phía server; value vẫn được bind. Không chèn trực tiếp identifier từ request.

### 5.3. ORM không tự động loại bỏ injection

ORM thường giúp parameterize query khi dùng đúng API, nhưng vẫn có thể có raw query, string interpolation, dynamic filter hoặc expression builder nguy hiểm.

Review:

- Raw SQL và native query.
- Query fragment được ghép từ input.
- Dynamic table/column name.
- ORM method nhận expression hoặc string.
- Stored procedure được gọi với tham số an toàn.
- Migration và reporting query có input runtime.

### 5.4. Stored procedure

Stored procedure không mặc nhiên an toàn. Nếu procedure tự ghép dynamic SQL từ input, vẫn có thể có injection. Kiểm tra parameter binding, dynamic SQL, quyền execute và quyền của database principal chạy procedure.

## 6. NoSQL và query operator injection

NoSQL database thường dùng document hoặc query object thay vì SQL string. Rủi ro xuất hiện khi ứng dụng chấp nhận trực tiếp cấu trúc query do client gửi hoặc để client điều khiển operator.

### 6.1. Không truyền nguyên query object từ client

Không nhận một object tùy ý rồi chuyển thẳng cho database driver làm filter. Client có thể gửi operator, nested condition hoặc biểu thức ngoài contract.

Thay vào đó, định nghĩa schema request đơn giản, kiểm tra kiểu và xây dựng query object từ các field được phép.

### 6.2. Allowlist operator và field

- Chỉ cho phép filter field được công bố.
- Kiểm tra kiểu dữ liệu theo schema.
- Không cho client chọn operator tùy ý.
- Giới hạn nested object và array.
- Tách dữ liệu tìm kiếm khỏi query expression.
- Không dùng input để quyết định collection hoặc database name nếu chưa có allowlist.

### 6.3. Regex và biểu thức tốn kém

Filter regex hoặc pattern phức tạp có thể làm query tốn CPU. Giới hạn pattern length, operator, timeout và số record; cân nhắc full-text index thay cho regex tùy ý.

### 6.4. Type confusion

Một field được mong đợi là string nhưng client gửi object hoặc array có thể làm thay đổi semantics của query builder. Validate kiểu nghiêm ngặt ở server và từ chối dữ liệu không đúng schema.

## 7. GraphQL query endpoint

GraphQL cho client chọn field và quan hệ trong query. Tính linh hoạt này cần policy về schema, authorization và chi phí.

### 7.1. Field-level authorization

Mỗi resolver hoặc data access layer cần kiểm tra quyền phù hợp. Ẩn field trong UI hoặc không hiển thị trong một client không phải authorization.

### 7.2. Query depth và complexity

Nested query sâu hoặc nhiều nhánh có thể tạo lượng truy vấn lớn. Dùng:

- Depth limit.
- Complexity/cost analysis.
- Field resolver budget.
- Maximum aliases và operation count.
- Timeout và concurrency limit.
- DataLoader/batching có cache scope đúng principal và tenant.

### 7.3. Batching và alias abuse

Một request có thể chứa nhiều operation hoặc alias để thực hiện nhiều truy vấn trong một lần gọi. Rate limit chỉ theo HTTP request có thể không phản ánh chi phí thực tế. Giới hạn số operation, alias và tổng query cost.

### 7.4. Introspection và schema exposure

Introspection có thể hữu ích cho development và tooling. Với production, quyết định bật/tắt theo threat model và nhu cầu. Dù introspection bị tắt, authorization vẫn phải bảo vệ field và resolver; che schema không phải cơ chế bảo vệ dữ liệu.

### 7.5. Persisted query

Persisted/allowlisted query có thể giới hạn tập operation client được phép gửi. Cần kiểm soát ai được đăng ký query, versioning và cache. Không xem persisted query là thay thế authorization hoặc rate limit.

## 8. Search endpoint và query DSL

Search engine thường cung cấp DSL mạnh với filter, aggregation, script, sort và nested query. Nếu client được gửi DSL tùy ý, endpoint có thể trở thành giao diện truy vấn quá rộng.

### 8.1. Search request model

Thiết kế API tìm kiếm với field cụ thể:

- Query text có giới hạn độ dài.
- Filter theo field được phép.
- Sort theo allowlist.
- Page size và cursor có giới hạn.
- Aggregation được định nghĩa trước.
- Tenant/user scope được thêm phía server.

Không nhận toàn bộ DSL từ client trừ khi đây là sản phẩm query chuyên dụng có sandbox, authorization và quota riêng.

### 8.2. Document-level security

Search index có thể chứa document từ nhiều tenant hoặc nhiều mức phân loại. Lọc tenant ở frontend là không đủ. Áp dụng document-level/field-level security hoặc filter server-side và kiểm tra mọi aggregation.

Aggregation có thể tiết lộ số lượng hoặc thuộc tính của nhóm dữ liệu ngay cả khi document chi tiết bị ẩn.

### 8.3. Script và plugin

Tắt hoặc giới hạn scripting, runtime field và plugin không cần thiết. Nếu hỗ trợ script, cần allowlist, sandbox và resource budget. Không cho input tùy ý trở thành script hoặc expression.

## 9. Filter, sort, field selection và pagination

Các tham số truy vấn tưởng như đơn giản cũng có thể tạo rủi ro nếu không có contract và giới hạn.

### 9.1. Filter

- Công bố field và operator được phép.
- Validate kiểu, format, range và số lượng filter.
- Giới hạn độ phức tạp của điều kiện AND/OR.
- Không để filter bỏ qua tenant/ownership scope.
- Xử lý null và empty value nhất quán.

### 9.2. Sort

Dùng allowlist cho field và direction. Không ghép tên cột hoặc biểu thức trực tiếp từ request. Giới hạn số sort key và bảo đảm index phù hợp để tránh query tốn kém.

### 9.3. Field selection

Nếu API cho client chọn field, dùng allowlist theo role và use case. Không cho phép truy cập property nội bộ hoặc field nhạy cảm chỉ bằng cách đoán tên.

### 9.4. Offset pagination

Offset lớn có thể tốn tài nguyên vì database phải bỏ qua nhiều record. Đặt page size tối đa và giới hạn offset. Với tập dữ liệu lớn, cân nhắc cursor pagination.

### 9.5. Cursor pagination

Cursor nên được tạo phía server và ràng buộc với sort/filter, tenant và principal nếu phù hợp. Dùng token opaque hoặc chữ ký để phát hiện sửa đổi. Cursor không thay thế authorization; mỗi request vẫn phải kiểm tra quyền hiện tại.

## 10. Query cost và denial of service

Query endpoint có thể bị lạm dụng để tiêu tốn CPU, memory, connection, disk I/O hoặc capacity của database.

### 10.1. Nguồn gây tải

- Full table scan hoặc thiếu index.
- Join nhiều bảng và nested relation lớn.
- Regex/pattern phức tạp.
- Aggregation trên tập dữ liệu rộng.
- Query depth hoặc alias quá lớn.
- Sort trên field không có index.
- Page size và export không giới hạn.
- Concurrent request và retry storm.
- Query timeout quá dài hoặc không có timeout.

### 10.2. Giới hạn ở nhiều lớp

- Rate limit theo principal, tenant, endpoint và cost.
- Query timeout/statement timeout.
- Connection pool và concurrency limit.
- Maximum page size, row count và response bytes.
- GraphQL depth/complexity.
- Search timeout và aggregation budget.
- Export job quota và thời gian chạy.
- Circuit breaker và retry budget.

Rate limit theo request đơn thuần có thể chưa đủ nếu một query có chi phí rất khác query khác. Cân nhắc cost-based quota và giới hạn theo operation.

### 10.3. Database-side controls

Dùng statement timeout, resource group, workload management hoặc cơ chế tương đương của database. Tách workload giao dịch khỏi báo cáo nặng; dùng read replica hoặc analytics store khi phù hợp.

### 10.4. Explain plan và query governance

Query plan giúp phát hiện full scan, join tốn kém và index thiếu. Không expose explain endpoint cho người dùng công khai nếu nó tiết lộ schema hoặc tạo tải. Dùng môi trường và quyền quản trị phù hợp để phân tích query plan.

## 11. Database endpoint và network exposure

Một query API có thể an toàn ở tầng ứng dụng nhưng database listener vẫn bị mở trực tiếp ra mạng không tin cậy. Cần kiểm tra cả endpoint ứng dụng và data store.

### 11.1. Private-by-default

- Database, cache và search cluster không nên có public listener nếu không có nhu cầu được phê duyệt.
- Dùng private subnet, private endpoint hoặc network peering có kiểm soát.
- Giới hạn source theo security group, firewall, workload identity hoặc private network.
- Không mở port database cho `0.0.0.0/0` hoặc `::/0`.
- Bảo vệ management port, admin console và metrics endpoint.

### 11.2. Database authentication

Dùng credential riêng theo workload, TLS và least privilege. Không dùng account quản trị chung cho ứng dụng. Ưu tiên short-lived credential hoặc identity integration khi database/provider hỗ trợ.

### 11.3. Direct access và bypass

Kiểm tra developer tool, BI connector, debug endpoint, bastion, VPN, public IP và alternate port. Endpoint có thể private theo thiết kế nhưng vẫn bị mở qua một đường phụ.

### 11.4. Database authorization

Application authorization và database authorization cần phối hợp. Database principal chỉ nên có quyền trên schema/table/operation cần thiết. Row-level security có thể thêm một lớp bảo vệ nhưng cần kiểm tra context không thể bị giả mạo và connection pool không làm rò tenant context giữa request.

## 12. ORM, view, stored procedure và row-level security

### 12.1. ORM

ORM giúp trừu tượng hóa truy vấn nhưng không thay thế hiểu biết về SQL, quyền và chi phí. Review raw query, lazy loading, N+1 query, dynamic filter và serialization relation.

### 12.2. Database view

View có thể giới hạn field hoặc cung cấp abstraction cho reporting. Tuy nhiên, quyền trên underlying table, definer/invoker semantics và view security cần được kiểm tra theo database cụ thể.

### 12.3. Stored procedure

Stored procedure có thể đóng gói business logic và giới hạn thao tác, nhưng dynamic SQL bên trong vẫn có thể bị injection. Quyền execute không nên đi kèm quyền quản trị rộng nếu không cần.

### 12.4. Row-level security

RLS có thể áp dụng điều kiện theo row ở database. Xác định context được thiết lập như thế nào, ai có thể thay đổi context, owner/bypass privilege và hành vi với connection pool. Test trường hợp context bị thiếu, stale hoặc dùng lại từ request trước.

## 13. Cache, replica và consistency

Query result có thể được cache tại application, API gateway, CDN, search cache hoặc database cache.

### 13.1. Cache key

Cache key cần phản ánh các yếu tố ảnh hưởng tới kết quả như tenant, principal, role, filter, sort, locale và schema version khi cần. Không dùng cache chung cho response riêng tư nếu không thể chứng minh isolation.

### 13.2. Authorization trước cache

Kiểm tra quyền trước khi trả cached result. Không để cache hit bỏ qua authorization hoặc trả dữ liệu của principal khác. Khi quyền bị thu hồi, có cơ chế invalidate phù hợp.

### 13.3. Read replica và stale data

Replica có thể chậm đồng bộ. Không dùng dữ liệu stale để quyết định authorization hoặc quyền hiện tại nếu điều đó tạo cửa sổ truy cập sai. Với truy vấn nhạy cảm, xác định consistency requirement và nguồn dữ liệu có thẩm quyền.

### 13.4. Cache poisoning và query variation

Nếu cache không phân biệt query parameter hoặc header ảnh hưởng kết quả, attacker có thể khiến response sai được lưu và trả cho người khác. Xác định rõ cache variation, canonicalization và các header `Vary` liên quan.

## 14. Error handling và metadata exposure

Lỗi query có thể tiết lộ cấu trúc database, query fragment, index, table, collection, driver và phiên bản.

### 14.1. Thông tin không nên trả cho client

- SQL statement hoặc raw query DSL.
- Stack trace và exception class.
- Database hostname, IP và port.
- Schema, table, collection hoặc index nội bộ.
- Connection string và credential.
- Query plan và internal path.
- Dữ liệu của row mà caller không được xem.

### 14.2. Error contract

Trả mã lỗi ổn định và thông điệp phù hợp với client. Có thể cung cấp correlation ID để support tra cứu log. Không phản chiếu raw input trong error message nếu frontend có thể render sai ngữ cảnh.

Phân biệt lỗi validation, authentication, authorization, rate limit và server failure nhưng không tiết lộ resource tồn tại nếu policy yêu cầu che giấu.

### 14.3. Enumeration

Khác biệt response body, status hoặc timing có thể giúp suy đoán user, order, email hoặc record có tồn tại. Đánh giá endpoint lookup và search nhạy cảm; dùng response policy nhất quán khi phù hợp.

## 15. Logging, monitoring và audit

### 15.1. Sự kiện cần ghi

- Endpoint, method, operation name và correlation ID.
- Principal, tenant và authorization outcome.
- Query template/operation ID thay vì raw query có dữ liệu nhạy cảm.
- Filter/sort metadata đã được redacted.
- Row count, response size và execution duration.
- Timeout, cancellation, error category và rate limit event.
- Database role, target service và query cost bucket.
- Thay đổi schema, policy, index hoặc endpoint exposure.

Không log password, token, full query parameter có PII hoặc toàn bộ kết quả truy vấn. Nếu cần lưu query phục vụ điều tra, redaction và access control phải được thiết kế trước.

### 15.2. Dấu hiệu cần cảnh báo

- Một principal đọc lượng record vượt baseline.
- Nhiều ID tuần tự hoặc tenant khác nhau bị truy vấn.
- Query duration, timeout hoặc database CPU tăng đột biến.
- Tăng số lượng filter, alias, aggregation hoặc query depth.
- Tỷ lệ authorization deny tăng bất thường.
- Query endpoint bị gọi từ mạng hoặc service không dự kiến.
- Database listener hoặc admin endpoint trở nên public.
- Cache hit trả dữ liệu không đúng tenant.
- Query có lỗi syntax hoặc operator bất thường liên tục.

### 15.3. Ứng phó sự cố

1. Xác định endpoint, principal, tenant, data store và khoảng thời gian.
2. Giữ audit event, query template/operation ID, timing và row count đã redacted.
3. Giới hạn hoặc tắt endpoint/query operation bị lạm dụng.
4. Thu hồi credential hoặc session nếu có dấu hiệu compromise.
5. Xác định record/field/tenant có thể đã bị truy cập.
6. Kiểm tra cache, replica, export và downstream consumer.
7. Sửa authorization, query builder, network exposure hoặc resource limit.
8. Xoay database credential nếu có khả năng bị lộ.
9. Kiểm thử lại và xác minh không còn đường bypass.
10. Cập nhật inventory và rule phát hiện.

## 16. Kiểm thử query endpoint có phạm vi

Kiểm thử cần xác định rõ endpoint, data store, role, tenant, môi trường, dữ liệu thử nghiệm và giới hạn tải. Không chạy query nặng, extraction lớn hoặc fuzzing trên production ngoài kế hoạch được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Authentication | Request thiếu/sai credential | Bị từ chối |
| Object authorization | Thay ID sang object ngoài quyền | Không đọc được object |
| Tenant isolation | Thay tenant/filter hoặc nested relation | Không truy cập chéo tenant |
| Field authorization | Yêu cầu field nhạy cảm | Field bị loại hoặc từ chối |
| SQL construction | Input chứa ký tự đặc biệt | Được bind như value, không đổi query structure |
| Dynamic identifier | Sort/table/column ngoài allowlist | Bị từ chối hoặc fallback an toàn |
| NoSQL query | Object/operator ngoài schema | Bị từ chối |
| GraphQL | Depth, alias, batching vượt giới hạn | Bị giới hạn theo cost policy |
| Search DSL | Script/aggregation/filter không được phép | Bị chặn |
| Pagination | Page size/offset/cursor bất thường | Bị giới hạn và kiểm tra |
| Resource limits | Query chậm hoặc response lớn | Timeout/quota hoạt động |
| Database network | Truy cập listener từ mạng ngoài scope | Bị chặn |
| Cache | Dùng chung query giữa tenant/principal | Không rò dữ liệu |
| Error handling | Query lỗi hoặc object không tồn tại | Không lộ schema/stack trace |
| Logging | Query có PII/token | Được redacted |
| Rate limit | Request lặp hoặc concurrency cao | Bị throttling |
| Replica | Dữ liệu stale ảnh hưởng authorization | Quyền được xác minh từ context phù hợp |

### 16.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm endpoint, field, filter hoặc operation.
- Thay ORM, driver, query builder hoặc database version.
- Thêm GraphQL resolver, search DSL hoặc aggregation.
- Thay tenant/role/row-level policy.
- Thay pagination, cache hoặc replica routing.
- Thay database network exposure, credential hoặc TLS.
- Thay timeout, quota, connection pool hoặc concurrency.
- Thêm export, report hoặc admin query interface.

Mỗi phát hiện cần gắn endpoint, operation, principal, tenant, data store, policy, bằng chứng và kết quả xác minh lại.

## 17. Ví dụ: query danh sách đơn hàng đa tenant

Một ứng dụng SaaS cung cấp endpoint tìm kiếm đơn hàng theo trạng thái, ngày tạo và thứ tự sắp xếp. Mỗi tenant chỉ được xem đơn hàng của mình.

### 17.1. Thiết kế có rủi ro

- Client gửi `tenant_id`, filter và sort expression.
- Server nối các giá trị vào SQL string.
- Endpoint trả toàn bộ field của ORM entity.
- Page size không giới hạn.
- Cache key chỉ dựa trên URL mà không có tenant/principal.
- Database credential có quyền đọc mọi schema.
- Error response trả raw SQL và stack trace.

Các lỗi này có thể kết hợp thành SQL injection, cross-tenant data exposure và query denial of service.

### 17.2. Thiết kế an toàn hơn

- Xác thực principal và lấy tenant từ identity context.
- Kiểm tra role và quyền đọc order.
- Chỉ nhận status/date filter theo schema đã công bố.
- Dùng parameterized query cho mọi value.
- Chọn sort field từ allowlist phía server.
- Áp dụng tenant predicate ở server hoặc RLS đã kiểm thử.
- Project đúng field vào response DTO.
- Giới hạn page size, query timeout và response bytes.
- Cache key bao gồm tenant/principal hoặc không cache dữ liệu riêng tư.
- Database role chỉ có quyền đọc các bảng/schema cần thiết.
- Error trả mã ổn định, log nội bộ có redaction.

### 17.3. Query flow

~~~text
Authenticated request
        |
        v
Resolve principal + tenant
        |
        v
Authorize order access
        |
        v
Validate filters and sort allowlist
        |
        v
Build parameterized query
        |
        v
Apply tenant/row scope
        |
        v
Execute with timeout + page limit
        |
        v
Project allowed response fields
        |
        v
Return JSON with safe cache policy
~~~

### 17.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Identity | Principal và tenant được xác minh |
| API | Schema, filter và sort allowlist |
| Authorization | Object/tenant/field-level policy |
| Query | Parameter binding và query template |
| Database | Least privilege, RLS và statement timeout |
| Performance | Pagination, quota và concurrency |
| Cache | Isolation theo tenant/principal |
| Operations | Redacted log, alert và audit |

## 18. Sai lầm thường gặp

- **Tin rằng đăng nhập là đủ:** caller đã xác thực vẫn có thể truy cập object ngoài quyền.
- **Lấy tenant ID từ request:** client có thể sửa context nếu server không xác minh.
- **Nối chuỗi SQL:** input có thể trở thành cú pháp.
- **Cho ORM xử lý mọi thứ:** raw query và dynamic expression vẫn có thể nguy hiểm.
- **Nhận nguyên NoSQL filter object:** client có thể điều khiển operator.
- **Chỉ rate limit theo HTTP request:** một GraphQL/search query có thể tốn chi phí lớn.
- **Cho phép sort/filter tùy ý:** identifier và expression có thể tạo injection hoặc query nặng.
- **Không giới hạn pagination:** endpoint có thể trở thành công cụ trích xuất dữ liệu.
- **Ẩn field ở frontend:** dữ liệu đã được gửi qua network.
- **Chỉ lọc tenant ở list endpoint:** detail, count, export và nested relation có thể bỏ sót.
- **Dùng cache chung:** kết quả của tenant này có thể được trả cho tenant khác.
- **Expose database listener:** bỏ qua lớp authorization của ứng dụng.
- **Trả raw database error:** tiết lộ schema, query và hạ tầng.
- **Không giám sát query cost:** abuse có thể làm cạn connection pool và database.
- **Coi RLS thay mọi lớp:** context sai hoặc quyền bypass có thể làm policy mất hiệu lực.

## 19. Checklist rà soát Query endpoint

- [ ] Application query endpoint và data-store listener được inventory riêng.
- [ ] Endpoint có owner, purpose, data classification và network scope.
- [ ] Authentication và authorization được kiểm tra ở server.
- [ ] Object, row, tenant và field-level authorization được áp dụng.
- [ ] Tenant context lấy từ nguồn đã xác minh, không tin request field.
- [ ] SQL value dùng parameterized query.
- [ ] Dynamic identifier, sort và query operator dùng allowlist.
- [ ] ORM raw query và stored procedure được review.
- [ ] NoSQL filter không nhận query object tùy ý từ client.
- [ ] GraphQL có depth, complexity, alias, batching và timeout limit.
- [ ] Search DSL giới hạn field, aggregation, script và tenant scope.
- [ ] Filter, sort, field selection và pagination có schema/limit rõ.
- [ ] Cursor được tạo/kiểm tra phía server và ràng buộc với context cần thiết.
- [ ] Query timeout, rate, concurrency, row count và response size được giới hạn.
- [ ] Database listener/admin endpoint không public ngoài phê duyệt.
- [ ] Database credential riêng, TLS và least privilege.
- [ ] RLS/view/procedure được kiểm thử cùng connection pool và role semantics.
- [ ] Cache key và authorization không gây rò dữ liệu chéo principal/tenant.
- [ ] Error response không lộ raw query, schema, stack trace hoặc credential.
- [ ] Log/trace redacts PII, token và query parameter nhạy cảm.
- [ ] Có alert cho query spike, enumeration, timeout và authorization deny.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Query endpoint là ranh giới giữa caller và dữ liệu được lưu trong database hoặc search service. Bảo vệ endpoint cần xác thực caller, authorization theo object/row/tenant/field, query construction an toàn và giới hạn chi phí thực thi. Parameterized query không thay thế allowlist cho identifier; ORM không tự loại bỏ mọi injection; GraphQL và search API cần cost control; database listener cần network isolation và least privilege. Khi inventory endpoint, query policy, cache, logging và kiểm thử được quản lý cùng nhau, tổ chức có thể giảm injection, data exposure và denial of service trên data-store surface.

