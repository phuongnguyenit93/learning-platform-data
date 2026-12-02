# Resource limit trong Database layer: Giới hạn tài nguyên để giảm thiểu injection và DoS

## 1. Resource limit ở tầng cơ sở dữ liệu là gì?

**Resource limit** là việc áp các **ngân sách có thể kiểm chứng** cho công việc mà một request, transaction, người dùng hoặc tenant được phép tiêu thụ ở tầng cơ sở dữ liệu. Ngân sách có thể tính bằng thời gian thực thi, thời gian đợi khóa, số kết nối đồng thời, số hàng quét/trả về, bộ nhớ cho sort/hash, temporary disk, lượng dữ liệu truyền qua mạng, tần suất truy vấn hoặc tổng chi phí của một tác vụ.

Giới hạn tài nguyên quan trọng vì một request có thể **đúng cú pháp, được parameterize đầy đủ và không có SQL injection** nhưng vẫn khiến database hoạt động quá tải: tìm kiếm không có index, sort một tập dữ liệu rất lớn, JOIN nhiều bảng, aggregation lồng nhau, chờ khóa vô thời hạn hoặc xuất hàng triệu bản ghi. Ngược lại, khi ứng dụng bị SQL/NoSQL injection, những giới hạn này có thể **giảm mức độ gián đoạn** mà một truy vấn bị thao túng gây ra, nhưng không sửa tận gốc lỗ hổng injection.

Bài thuộc chương **Database layer** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ bằng tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh.

> **Mục tiêu:** Mọi đường truy cập dữ liệu phải có **giới hạn lượng công việc phù hợp nghiệp vụ**, được thực thi ở nhiều lớp, xử lý quá ngân sách một cách an toàn và không để dữ liệu từ request tự nâng giới hạn ấy.

### 1.1. Sau bài học, bạn có thể

1. Phân biệt **security correctness** (đúng quyền, đúng tham số) và **resource safety** (công việc nằm trong ngân sách).
2. Xác định các tài nguyên có thể cạn: CPU, RAM, I/O, temporary disk, locks, connections, network và queue slots.
3. Áp **statement timeout, lock timeout, transaction/idle timeout**, hiểu từng giới hạn thực sự đo gì.
4. Giới hạn **page size, rows, query shape, sort fields, aggregation depth** và workload theo tenant.
5. Thiết kế **connection pool, backpressure, admission control, cancellation và deadline** đúng ngữ cảnh.
6. Biết những giới hạn riêng của PostgreSQL, MySQL/MariaDB, SQL Server và MongoDB.
7. Kết hợp **parameterization, query allowlist, least privilege, authorization** và resource limits.
8. Viết test budget, theo dõi telemetry và xử lý sự cố truy vấn tốn tài nguyên.

## 2. Từ input đến database: ranh giới tài nguyên ở đâu?

~~~mermaid
flowchart TD
    A["Client / batch / queue input chưa tin cậy"] --> B["API parse, schema, auth và quotas"]
    B --> C["Query builder / ORM / parameterization"]
    C --> D["Connection-pool admission"]
    D --> E["Database execution: planner, locks, CPU, RAM, I/O"]
    E --> F["Rows/bytes returned + serialization"]
    F --> G["Response / object storage / downstream job"]
    B -. "Page size, filter, sort, tenant" .-> H["Resource budget policy"]
    H --> D
    H --> E
    H --> F
    E -. "Timeout / quota / DB overload" .-> X["Controlled rejection, cancellation, telemetry"]
~~~

Phân tích an ninh phải đặt câu hỏi ở **mỗi bước**:

| Boundary | Điều attacker có thể ảnh hưởng | Giới hạn cần thiết |
| --- | --- | --- |
| HTTP/queue | Số lượng request, kích thước filter/IDs, jobs | Rate, bytes, input schema, queue depth. |
| Query construction | Columns, operators, joins, wildcard, sort | Parameter binding, allowlist query shapes. |
| Application pool | Bao nhiêu công việc tranh giành connection | Pool size, acquire timeout, per-tenant concurrency. |
| DB execution | Scan, sort, hash, lock, aggregation | Statement timeouts, indexes, work memory, workload policy. |
| Transaction | Giữ khóa/connection trong bao lâu | Transaction duration, lock timeout, idle transaction timeout. |
| Result handling | Bao nhiêu hàng/bytes/objects được materialize | LIMIT/pagination, cursor/stream caps, response bytes. |
| Background jobs | Một job xuất bao nhiêu data và chạy bao lâu | Per-job quotas, cancellation, retries, checkpoints. |

### 2.1. Một câu lệnh SQL không phải một đơn vị chi phí đồng nhất

~~~sql
SELECT id FROM orders WHERE id = $1;
~~~

và

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC;
~~~

đều có thể là `SELECT`, nhưng chi phí có thể chênh lệch rất lớn tùy indexes, data volume, cardinality, caching và execution plan. Chỉ đếm **số câu lệnh** không đủ để đặt resource budget.

### 2.2. Workload hợp lệ cũng có thể gây DoS

Một chức năng báo cáo được cấp quyền vẫn có thể làm quá tải hệ thống nếu request yêu cầu quá nhiều tháng dữ liệu hoặc quá nhiều grouping dimensions. Rủi ro phát sinh từ **query cost control**, không bắt buộc phải có injection payload.

### 2.3. Đặt giới hạn ở đâu?

Giới hạn hiệu quả nên được thực thi ở **nơi có thẩm quyền kiểm soát tài nguyên ấy**: DB engine kiểm query/lock timers, pool kiểm connection concurrency, API kiểm page size và quyền, gateway kiểm requests, worker kiểm job deadlines. Không nên dựa duy nhất vào frontend UI để khống chế limit; client có thể gọi API trực tiếp.

## 3. Phân biệt DoS, SQL injection và thiếu phân quyền

Ba loại vấn đề có thể cùng tồn tại nhưng **không thay thế nhau**.

| Loại lỗi | Ví dụ | Phòng vệ chính |
| --- | --- | --- |
| SQL injection | Nối text từ client vào cú pháp `WHERE`/`ORDER BY` | Parameterization, allowlist identifiers/query shapes. |
| NoSQL/operator injection | Cho phép client truyền arbitrary query operators | Typed query construction, operator allowlist. |
| DoS do query tốn tài nguyên | Filter quá rộng, sort lớn, aggregation nặng | Resource budgets, indexes, limits, quotas. |
| Authorization bypass | User đọc tenant khác qua ID đúng định dạng | Actor/tenant/resource checks tại query/service. |
| Data exfiltration quá rộng | API export toàn bảng với quyền không phù hợp | Least privilege, row-level policy, export quotas. |
| Lock starvation | Transaction mở lâu và giữ khóa | Lock/transaction/idle limits, xử lý transaction ngắn. |

### 3.1. Vì sao statement timeout không chặn SQL injection?

Nếu attacker thay đổi được câu lệnh SQL, một truy vấn được thực thi **trong 10 ms** vẫn có thể đọc hoặc sửa dữ liệu trái phép. Giới hạn thời gian có thể giúp availability, nhưng **không bảo vệ confidentiality/integrity** trước truy vấn nhanh.

### 3.2. Vì sao parameterization không chặn mọi DoS?

Một `LIKE` với wildcard ở đầu, một `ORDER BY` trên cột thiếu index hoặc một aggregation hợp lệ có thể tốn CPU/IO dù toàn bộ values đều được bind đúng. Phải kiểm **query shape, dữ liệu được chọn và ngân sách**.

### 3.3. Vì sao chỉ dựa vào database role cũng chưa đủ?

Một role có quyền `SELECT` trên bảng có thể vẫn đọc quá nhiều rows nếu ứng dụng cho truyền filter tùy ý. DB privilege cần đi cùng authorization theo actor/tenant, schema và query policy.

## 4. Các loại tài nguyên cần quản lý

### 4.1. CPU và thời gian thực thi

Các operation tốn CPU thường gặp: sort, hash aggregate, regexp matching, JSON path evaluation, procedural functions, large expression evaluation hoặc query plan được lặp nhiều lần. **Statement execution time limit** giúp ngắt những truy vấn vượt mức, nhưng không phải mọi engine đều có cùng semantics.

### 4.2. I/O và buffer cache

Sequential scans lớn có thể tiêu tốn disk I/O, đẩy dữ liệu khác khỏi cache hoặc làm tăng latency toàn hệ thống. Limit kết quả không nhất thiết tránh scan lớn; **query plan và index** là phần quan trọng của ngân sách.

### 4.3. Memory và temporary disk

Sort/hash/group operations có thể dùng RAM, rồi spill ra temporary files. Một query hợp lệ có thể vượt RAM budget hoặc làm đầy ổ đĩa tạm. Cần cấu hình memory/temp-space chính xác theo DB engine; tránh tăng memory mỗi query quá cao vì **concurrency nhân tổng mức sử dụng**.

### 4.4. Connections và worker slots

Một pool có 100 connections không có nghĩa máy chủ đủ CPU cho 100 truy vấn nặng cùng lúc. Quá nhiều connections còn tiêu thụ memory/server processes và lock resources. Cần **pool quotas, queue/backpressure và request concurrency controls**.

### 4.5. Locks và transaction state

Một câu lệnh nhanh có thể **đợi khóa rất lâu**; một transaction idle có thể giữ locks/snapshot dẫn đến bloat và cản tiến trình khác. Statement timeout, lock timeout và idle transaction timeout giải quyết **những trường hợp khác nhau**, không dùng thay thế lẫn nhau.

### 4.6. Response/network/object materialization

Database có thể hoàn thành query nhanh nhưng ứng dụng lấy quá nhiều rows rồi serialize JSON, giữ RAM hoặc gây network saturation. Giới hạn query execution không tự giới hạn **số bytes response** hoặc thời gian truyền cho client chậm.

## 5. Đặt ngân sách theo workload thay vì một số chung

Một API lấy detail theo ID, một API list có pagination và một job export cần các **mức ngân sách khác nhau**.

| Workload | Budget minh họa | Quan sát |
| --- | --- | --- |
| Lookup theo indexed ID | Timeout ngắn, số hàng tối đa 1 | Target latency thấp; vẫn authz theo tenant. |
| Paginated list | Giới hạn page size 1–50, sort allowlist | Query plan/index phù hợp bộ lọc. |
| Search/filter | Số điều kiện, search text length, time budget | Full-text search hoặc index thay `LIKE '%...%'` khi phù hợp. |
| Batch update | Max records/job, transaction chunks | Idempotency và lock duration. |
| Aggregation report | Bounded time range, dimensions, job CPU | Có thể chạy offline/replica/dedicated warehouse. |
| Export | Size/rows/bytes cap, async job quota | Không stream vô hạn trên request thread. |

*Các con số chỉ là ví dụ thiết kế, không phải giới hạn universal.* Phải chọn sau khi đo workload, hardware, tenant distribution và SLA; đồng thời kiểm **worst-case và concurrency**, không chỉ query trung bình.

### 5.1. Định nghĩa ngân sách theo actor/tenant

Giới hạn mỗi request đơn lẻ không ngăn người dùng gửi hàng nghìn requests sát ngưỡng. Cần per-actor/tenant **rate, concurrency, total rows/bytes/jobs** và giới hạn truy vấn tổng thể của service.

### 5.2. Không để client tự tăng ngân sách

Trường JSON như `"timeoutMs": 600000` hoặc `"limit": 1000000` không được tự trở thành DB statement timeout/result limit mới. Client có thể gửi *request preference*, nhưng server phải **clamp hoặc reject** theo policy đã được xác định. Đặc biệt với limit 0, negative hoặc null, tránh ngầm hiểu là “unlimited”.

### 5.3. Ngoại lệ có trách nhiệm

Một admin report có thể cần budget cao hơn, nhưng **role được xác thực và operation được phép** phải quyết định ngân sách, không phải field `isAdmin` trong body. Theo dõi và giới hạn cả privileged tasks vì lỗi hoặc abuse vẫn có thể xảy ra.

## 6. Deadline propagation: toàn chuỗi phải cùng hiểu thời gian

Một request có thể có:

~~~text
Client ──> Gateway ──> API ──> Pool queue ──> Database ──> API encode response
            3 s          2.5 s    0.3 s       1.5 s          0.5 s
~~~

**Minh họa ngân sách**, không phải một công thức cộng chính xác. Nếu gateway ngừng chờ sau 3 giây nhưng DB vẫn thực thi 20 giây, CPU/connection có thể tiếp tục bị chiếm dù client đã nhận timeout.

### 6.1. Các mốc cần xác định

- **Overall request deadline:** tổng thời gian cho workflow.
- **Connection acquisition deadline:** tối đa chờ pool.
- **DB statement timeout:** tối đa phép thực thi câu lệnh theo engine semantics.
- **Lock wait timeout:** tối đa thời gian chờ khóa.
- **Transaction duration:** thời gian giao dịch còn tồn tại/giữ resource.
- **Streaming/response deadline:** giới hạn ghi response, idle clients và bytes trả về.

### 6.2. Bảo đảm deadline bên trong nhỏ hơn deadline ngoài

Nếu API có 2 giây còn lại, không nên bắt đầu query có budget 30 giây. Có thể tính **thời gian còn lại** trước khi lấy connection và DB work, dành một phần nhỏ cho cleanup/response.

### 6.3. Cancellation phải thật sự dừng DB work

Client rời kết nối không đảm bảo DB tự ngắt query. Driver/pool phải dùng **cơ chế hủy được engine hỗ trợ** và giải phóng connection đúng trạng thái. Một `Promise.race` trong ứng dụng chỉ chọn kết quả Promise nào đến trước, **không bắt buộc dừng một query đang chạy**.

### 6.4. Chú ý timeout nhiều lớp

Một query có thể timeout ở DB, một query khác timeout ở driver, và pool acquisition timeout trước cả hai. Log phải phân biệt **nguồn timeout** để tìm nút nghẽn thật. Không tăng tất cả các timeout để che database overload.

## 7. Statement timeout: giới hạn thời gian một câu lệnh

### 7.1. Cần hiểu phạm vi

**Statement timeout** thường kiểm thời gian một câu lệnh hoặc operation trên DB engine, tùy cách engine đo thời gian. Nó không tự giới hạn:

- Tổng số câu lệnh trong một request;
- Thời gian ứng dụng đang chờ pool trước query;
- Thời gian encode/truyền response sau query;
- Tổng số hàng một API có thể đọc qua nhiều queries;
- Một job retry nhiều lần cùng một truy vấn đắt.

### 7.2. Dùng timeout ở mức connection/session/transaction an toàn

Nếu pool dùng lại một connection giữa nhiều tenants, việc một request tự gọi `SET SESSION ...` để tăng timeout có thể **leak sang request tiếp theo** nếu không reset. Ưu tiên scope **per statement hoặc per transaction**, hoặc default do role/pool sở hữu; test cách driver/pool trả connection và transaction state khi lỗi.

### 7.3. Deadline không phải success criterion

Query bị timeout phải trả lỗi có kiểm soát, không biến lỗi thành “không tìm thấy record” hay thành danh sách rỗng rồi thực hiện quyết định quyền sai. Với chức năng tìm kiếm, có thể cho phép partial results nếu protocol định nghĩa rõ và kết quả thiếu không được dùng làm căn cứ phân quyền.

### 7.4. Chi phí cancellation

Một engine có thể cần thời gian để nhận tín hiệu và rollback, đặc biệt với operation hoặc transaction phức tạp. Timeout **không bảo đảm zero CPU ngay thời điểm đồng hồ hết**. Cần tổng quota, concurrency và monitoring.

## 8. Lock timeout và transaction timeout: không đồng nghĩa statement timeout

### 8.1. Lock timeout

**Lock timeout** giới hạn thời gian một statement chờ một lock cụ thể (semantics tùy DB). Nó giúp giảm queue của những transactions đang tranh chấp. Một query có thể dùng nhiều CPU mà không chờ lock: lock timeout sẽ **không chặn được**.

### 8.2. Idle-in-transaction timeout

Một ứng dụng có thể mở transaction, truy vấn hoặc ghi dữ liệu, rồi quên commit/rollback trong khi chờ network call hay logic bất đồng bộ. Transaction idle có thể giữ locks/snapshots và cản hệ thống. DB engine có thể có **idle transaction timeout** để kết thúc session trong trạng thái này.

### 8.3. Transaction deadline và rollback

Một workflow chạy nhiều SQL statements trong một transaction nên có **tổng budget** để tránh giữ resource quá lâu. Nếu bất kỳ bước nào fail, cần rollback đúng và không bỏ connection trong trạng thái transaction failed.

### 8.4. Avoid network calls while holding locks

Không nên giữ DB transaction/row lock trong lúc gọi một HTTP API chậm hoặc chờ người dùng xác nhận. Thiết kế lại thành idempotent states, outbox pattern hoặc bước xử lý riêng khi phù hợp. Giảm lock duration thường hiệu quả hơn chỉ tăng lock timeout.

## 9. Result row limit không đồng nghĩa giới hạn công việc DB

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT 50;
~~~

`LIMIT 50` có thể giảm **số rows trả về**, nhưng không tự đảm bảo DB chỉ **đọc 50 rows**. Nếu không có index phù hợp với `tenant_id` và `created_at`, planner có thể phải đọc/sort nhiều rows để tìm 50 rows đầu.

### 9.1. Giới hạn result set

Áp các quy tắc:

- API list buộc có pagination; `limit` có min/max rõ.
- Chỉ trả các columns cần thiết; tránh `SELECT *` ở public list.
- Định nghĩa maximum response bytes và serialization budget.
- Với large exports, dùng async job, file/object store và quota.
- Không để ORM tải toàn bộ rows vào RAM rồi mới cắt trang.

### 9.2. Offset pagination có thể rất tốn

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT $2 OFFSET $3;
~~~

Một `OFFSET 1000000` có thể buộc DB xử lý/bỏ qua rất nhiều rows dù trang chỉ 20 dòng. **Offset limit** là một resource control cần thiết; với dataset lớn cân nhắc **keyset pagination**.

### 9.3. Keyset pagination

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = $1
  AND (created_at, id) < ($2, $3)
ORDER BY created_at DESC, id DESC
LIMIT $4;
~~~

Ở đây `($2,$3)` là cursor đã được server kiểm soát/validate theo **hai cột sắp giảm**, và `$4` là limit đã clamp. Index phù hợp có thể giúp bỏ qua việc skip số lượng rows rất lớn. Cần tie-breaker nhất quán (ví dụ `id`), kiểm cursor scope và tránh dùng cursor để truy cập tenant khác.

### 9.4. Count queries cũng cần ngân sách

Một endpoint list có thể thực hiện `COUNT(*)` trên cùng filter. Count nhiều rows có thể tốn I/O, nhất là với complex joins/filter. Cân nhắc **estimated counts**, cache có chính sách, hoặc omit totalCount khi không cần, nhưng phải nói rõ ước lượng không phải kết quả chính xác nếu business dựa vào nó.

## 10. Query shape, indexes và planner là một phần của resource limit

### 10.1. Không cho client tự chọn arbitrary SQL structure

Các fields như `sortBy`, `groupBy`, `join` hoặc `filterOperator` không nên được chèn thẳng vào SQL text. Chúng là **các vị trí cú pháp**, không phải SQL values bình thường có thể bind bằng placeholders trong mọi trường hợp.

~~~text
sortBy = "createdAt" -> server-selected created_at column
sortBy = "amount"    -> server-selected total_amount column
anything else        -> reject
~~~

Một allowlist query-shapes giảm **SQL injection** đồng thời giúp reviewer biết query nào có khả năng đắt.

### 10.2. Index phù hợp với workload

Query theo `tenant_id` + `created_at` có thể cần composite index phù hợp, nhưng việc thêm index phải xét write costs, cardinality, selectivity và actual execution plans. Không xây một index theo cảm tính rồi mặc định mọi query đều nhanh.

### 10.3. Planner estimate không phải cost guarantee

`EXPLAIN` giúp hiểu plan và ước lượng số rows/cost. Nhưng planner estimates phụ thuộc statistics và phân phối dữ liệu; **không phải hard execution budget**. `EXPLAIN ANALYZE` thực sự thực thi câu lệnh; phải dùng cẩn trọng trên môi trường test và tránh chạy các DML/queries nguy hiểm chỉ để đo.

### 10.4. Parameterization và plan behavior

Prepared statements bảo vệ việc **values không bị diễn giải thành SQL syntax**. Chúng không cam kết một execution plan luôn nhanh với mọi parameter distributions. Cần đo/quan sát **worst-case allowed values**, không chỉ median parameters.

### 10.5. Bounded text filters

Regex, wildcard và full-text search được thực thi bên trong DB có thể gây tốn CPU. Giới hạn filter length, chọn search API/index phù hợp và không cho người dùng nhập **arbitrary regex** nếu không có engine/resource policy. Đối với untrusted patterns, xem xét ReDoS/regex engine semantics trong DB.

## 11. Connection pool là cơ chế tài nguyên, không chỉ hiệu năng

Một pool cấp connection có thể trở thành **bottleneck có chủ đích** để ngăn quá nhiều truy vấn cùng chạy, nhưng chỉ nếu được cấu hình cùng queue/backpressure.

### 11.1. Pool size

Pool quá nhỏ tạo queue chờ và tăng latency; quá lớn khiến DB có quá nhiều sessions/queries/locks/working memory. Kích thước cần dựa vào **khả năng DB và tổng số instances** của service, không chỉ một ứng dụng đơn lẻ.

~~~text
10 app replicas × pool max 40
    = tối đa 400 client DB connections (chưa kể workers khác)
~~~

Con số trên là minh họa phép nhân cấu hình, **không phải yêu cầu nên dùng 400 connections**.

### 11.2. Pool acquisition timeout

Một request không được chờ pool vô hạn. Khi pool bão hòa, cần **timeout/fail-fast**, giới hạn queue và **backpressure**. Nếu DB đang quá tải, thêm requests vào queue vô hạn thường làm sự cố trầm trọng hơn.

### 11.3. Session state leakage giữa các borrowers

Nếu một request thay `search_path`, `role`, timeout, transaction isolation hoặc tenant-specific setting trên session, phải **reset/rollback** trước khi trả về pool. Nếu không, request sau có thể nhận policy và trạng thái ngoài ý định.

### 11.4. Không giữ connection trong lúc chờ network/client

Lấy connection muộn nhất có thể, trả sớm nhất có thể; không stream response cho client chậm trong khi giữ một connection nếu kiến trúc có thể tránh. Với cursor streaming, vẫn cần total bytes/rows/time limits và cleanup khi client hủy.

### 11.5. Per-tenant fairness

Một tenant gửi nhiều queries hợp lệ có thể chiếm hết shared pool. Áp concurrency semaphore/token bucket theo tenant hoặc workload class, kết hợp global capacity limit. Không coi rate limit theo IP là cơ chế duy nhất khi một tenant có nhiều IP/service accounts.

## 12. Truy vấn và giao dịch phải có vòng đời rõ ràng

### 12.1. Một request chỉ nên có bounded DB calls

Một trang GraphQL/REST có thể tạo N+1 query pattern: 1 query list + N queries cho từng row. `LIMIT 50` chỉ giới hạn N một phần; các nested relations có thể làm số SQL calls tăng. Dùng query batching/DataLoader/joins đúng trường hợp và **giới hạn tổng DB calls/request**.

### 12.2. Read vs write pools

Một số hệ thống phân tách read replica/reporting DB cho workloads nặng. Điều này giảm blast radius nhưng cần kiểm **replication lag, consistency, failover, data classification**. Replica không phải “bãi tài nguyên vô hạn”.

### 12.3. Retry có thể nhân chi phí

Nếu một query timeout và ứng dụng retry 5 lần ngay lập tức với cùng tham số, CPU có thể tăng mạnh. Áp **retry budget**, exponential backoff có jitter cho lỗi phù hợp, idempotency cho writes, và không retry vô hạn khi root cause là query quá đắt.

### 12.4. Circuit breaker có phạm vi

Circuit breaker có thể chặn tạm những calls tới dependency đang lỗi, nhưng không tự sửa plan kém hoặc SQL injection. Hãy phân biệt lỗi quá tải với lỗi syntax/authorization để không làm mất tín hiệu security.

## 13. PostgreSQL: statement_timeout, lock_timeout và cấu hình theo transaction

PostgreSQL hỗ trợ nhiều cấu hình giới hạn khác nhau. Khi thiết kế ứng dụng, cần phân biệt phạm vi **cluster, database, role, session và transaction**; ưu tiên hạn chế tại role và sử dụng `SET LOCAL` theo transaction để tránh để lại trạng thái khi connection quay về pool.

### 13.1. Statement timeout và lock timeout

~~~sql
BEGIN;

-- Giới hạn cho các statements trong transaction này.
SET LOCAL statement_timeout = '750ms';

-- Nếu một thao tác chờ lock quá lâu, từ chối sớm hơn.
SET LOCAL lock_timeout = '150ms';

SELECT id, created_at
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT 50;

COMMIT;
~~~

**Đây là ví dụ SQL có placeholder kiểu PostgreSQL**: `$1` cần được cung cấp qua driver/prepared statement, không tự gửi nguyên chuỗi trong SQL client rồi coi là đã bind. `SET LOCAL` được thực thi trong transaction; khi transaction kết thúc, giá trị local được khôi phục theo scope.

### 13.2. Vì sao đặt lock_timeout thấp hơn statement_timeout?

Nếu statement timeout là 750 ms nhưng chờ lock có thể kéo dài đến cùng ngưỡng, truy vấn có thể không còn ngân sách cho việc thực thi sau khi lấy được lock. Đặt lock timeout thấp hơn có thể giúp phân biệt **lock contention** và **expensive execution**.

Tuy nhiên, giá trị phụ thuộc workload và yêu cầu độ trễ. **Không copy con số minh họa vào production mà không đo**.

### 13.3. Role-level defaults

Một quản trị viên có thể cấu hình defaults phù hợp với ứng dụng, ví dụ:

~~~sql
-- Lệnh quản trị cấu hình; cần quyền tương ứng.
ALTER ROLE api_reader SET statement_timeout = '2s';
ALTER ROLE api_reader SET lock_timeout = '250ms';
ALTER ROLE api_reader SET idle_in_transaction_session_timeout = '10s';
~~~

Không áp cùng ngưỡng ngắn cho mọi role: migrations, reports và maintenance có thể cần profile/budget khác. Quyền được cấp để sửa cấu hình role/DB cũng là **security boundary**.

### 13.4. Transaction idle vẫn là vấn đề dù không chạy SQL

`idle_in_transaction_session_timeout` hướng tới sessions **đang idle bên trong transaction**, giúp tránh giữ locks/snapshots quá lâu. Đây **không phải tổng transaction timer**, cũng không thay statement timeout. Khi DB đóng một connection do idle transaction, pool phải phát hiện connection không còn hợp lệ và xử lý cleanup/retry theo policy.

### 13.5. Giới hạn temp space và memory

PostgreSQL có các cấu hình như `work_mem` và `temp_file_limit` tùy session/role:

- `work_mem` có thể được dùng bởi **nhiều operation trong một plan** và nhiều concurrent queries; nếu tăng tùy tiện, tổng memory có thể lớn hơn nhiều mức một operation.
- `temp_file_limit` có thể giới hạn temporary files **cho một process/session trong một số loại hoạt động**, không phải global disk quota tổng quát; cần hiểu phạm vi của nó và các ngoại lệ như explicit temporary tables.
- Indexes, query plan, query design và global storage monitoring vẫn cần thiết.

Không cho client truyền trực tiếp `work_mem`, `temp_file_limit` hoặc số lượng workers để tăng ngân sách theo ý mình.

### 13.6. Kết quả khi statement bị hủy

Một statement timeout thường gây lỗi cancellation trong PostgreSQL; trong transaction, lỗi có thể khiến transaction ở trạng thái aborted cho đến khi **rollback**. Ứng dụng không nên bỏ qua exception rồi tiếp tục dùng connection như không có gì xảy ra.

## 14. Python + psycopg: tài nguyên của một request DB

Ví dụ dùng **psycopg 3** và PostgreSQL; API endpoint giả định đã xác thực actor. `tenant_id` phải đến từ ngữ cảnh đáng tin, không lấy tùy ý từ query string.

~~~python
from datetime import datetime
import psycopg

MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 20

def validate_page_size(value) -> int:
    if type(value) is not int:
        raise ValueError("pageSize must be an integer")
    if not (1 <= value <= MAX_PAGE_SIZE):
        raise ValueError("pageSize out of range")
    return value

def list_orders(conn: psycopg.Connection, actor, page_size: int):
    size = validate_page_size(page_size)

    # actor.tenant_id phải xuất phát từ authentication context
    # và actor phải có quyền đọc orders của tenant đó.
    tenant_id = actor.tenant_id

    with conn.transaction():
        # SET LOCAL không để per-request timeout rò sang
        # một borrower khác của connection pool.
        conn.execute("SET LOCAL statement_timeout = '750ms'")
        conn.execute("SET LOCAL lock_timeout = '150ms'")

        rows = conn.execute(
            """
            SELECT id, created_at, total_cents
            FROM orders
            WHERE tenant_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT %s
            """,
            (tenant_id, size)
        ).fetchall()

    # Không trả fields ngoài contract, ví dụ payment token.
    return [
        {
            "id": row[0],
            "createdAt": row[1],
            "totalCents": row[2],
        }
        for row in rows
    ]
~~~

### 14.1. Những điểm an toàn

- `LIMIT` là **bound value** do server kiểm khoảng.
- `tenant_id` được bind như value, không nối vào SQL syntax.
- `SET LOCAL` nằm bên trong transaction và không phụ thuộc request tự chọn timeout.
- Query chỉ lấy fields cần thiết, không `SELECT *`.
- Khi query lỗi, context manager xử lý transaction theo semantics driver; production phải có **error mapping, retry policy, connection health check**.
- `fetchall()` chỉ nhận nhiều nhất `size` rows từ query này; điều đó **không chứng minh DB chỉ quét `size` rows**.

### 14.2. Những giới hạn còn thiếu trong ví dụ

Ví dụ không tự triển khai **HTTP byte caps, pool acquire timeout, request deadline, index checks, per-tenant concurrent request quotas hoặc pagination cursor**. Nó cũng không cung cấp implementation của `actor`; identity phải từ auth middleware, không từ body.

Nếu adapter phục vụ nhiều database dialects, placeholders khác nhau; **không copy `%s` sang driver khác rồi tự sửa bằng string concatenation**.

### 14.3. Transaction dài và lazy result consumption

Nếu dùng server-side cursor/streaming, iteration có thể giữ transaction/connection tới khi đọc hết. Cần **max rows, max bytes, max elapsed time và cleanup on cancellation**. Trong API trả JSON, có thể tốt hơn là đọc một trang nhỏ, đóng transaction rồi encode response.

### 14.4. Lỗi timeout khác lỗi không có dữ liệu

Không nên viết:

~~~python
# KHÔNG NÊN:
# try: return query()
# except Exception: return []
~~~

Một timeout hoặc mất kết nối **không có nghĩa** user không có đơn hàng. Phân biệt errors để không tạo quyết định nghiệp vụ sai.

## 15. PostgreSQL: kiểm quyền và resource limits cùng một query

Một query có `tenant_id` đúng kiểu nhưng do client kiểm soát vẫn có thể truy cập tenant không thuộc actor. Đặt authorization ở **server data-access layer**, không dựa vào UI.

### 15.1. Query có giới hạn tenant

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1
  AND tenant_id = $2;
~~~

`$1` là order ID từ request đã kiểm format, `$2` là tenant ID thuộc **authenticated actor context**. Hai values đều cần bind; kiểm resource ownership/role ở logic phù hợp.

### 15.2. Row-Level Security (RLS)

PostgreSQL có **Row-Level Security** cho các tables được cấu hình. RLS có thể bổ sung ranh giới DB-level, nhưng cần kiểm:

- Role dùng để query có bypass RLS hoặc thuộc trường hợp exception nào không?
- Policy có áp cho `SELECT`/`UPDATE`/`DELETE` và `WITH CHECK` đối với writes không?
- Tenant identity được đặt trong session/transaction có thể bị spoof hoặc leak qua pool không?
- Migrations, service accounts, job workers dùng privileges khác ra sao?
- RLS có phù hợp với business roles/hierarchies hay không?

**RLS không tự giới hạn query CPU/I/O** và không thay API authorization cho mọi action. Nếu ứng dụng dùng session GUC cho tenant context, chỉ set qua trusted server code và quản lý scope/reset rất cẩn thận.

### 15.3. Least-privilege DB roles

Tách **read-only API**, **write API**, **reporting** và **migration** khi phù hợp. Một user dùng để lấy một trang danh sách không nên có `CREATE EXTENSION`, `COPY PROGRAM`, superuser privileges hoặc quyền truy cập bảng không cần thiết.

Quyền tối thiểu giảm tác động nếu SQL injection tồn tại, nhưng **không làm query nặng tự nhanh**. Cần song song resource limits.

## 16. MySQL: max_execution_time và giới hạn lock wait

MySQL có những cơ chế giới hạn khác PostgreSQL. Cần kiểm đúng **phiên bản, storage engine và statement class**.

### 16.1. MAX_EXECUTION_TIME cho SELECT

Trong các phiên bản MySQL hỗ trợ, có thể áp optimizer hint:

~~~sql
SELECT /*+ MAX_EXECUTION_TIME(500) */
       id, created_at
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC
LIMIT ?;
~~~

Ở đây 500 là thời gian minh họa tính bằng **mili giây**; values tại dấu `?` phải được bind qua driver. **Không hiểu hint này là một DB-wide timeout cho mọi DML hoặc transaction**. Phạm vi áp dụng theo phiên bản MySQL, loại statement, engine behavior và optimizer support.

### 16.2. Session default

Một số MySQL deployments dùng `max_execution_time` cho SELECTs; khi set session-level value, cần **reset khi trả connection về pool**. Không tự nâng ngưỡng theo input request.

### 16.3. Lock wait khác query runtime

MySQL/InnoDB có `innodb_lock_wait_timeout` liên quan đến **thời gian đợi row locks**. Các loại locks khác như metadata locks có thể có cấu hình riêng. Tương tự PostgreSQL, **lock timeout không bảo đảm CPU time của một SELECT** và không tương đương transaction duration.

### 16.4. MariaDB không phải MySQL với mọi option giống hệt

MariaDB có những cơ chế/hệ biến như `max_statement_time` phụ thuộc phiên bản; không copy nguyên `max_execution_time`/optimizer hints của MySQL sang MariaDB mà chưa kiểm **dialect + version + documented semantics**.

### 16.5. Driver/client timeout vẫn quan trọng

Dù server query có giới hạn, driver còn có socket/read timeout, connection timeout, pool wait. Chúng có thể ném lỗi **trước hoặc sau** DB execution, nên phải có resource cleanup và không tự retry vô hạn.

## 17. Microsoft SQL Server: lock wait, command timeout và workload isolation

### 17.1. SET LOCK_TIMEOUT

Trong T-SQL, `SET LOCK_TIMEOUT` có thể giới hạn thời gian một statement **chờ lock**:

~~~sql
-- 250 milliseconds; chỉ giới hạn chờ lock.
SET LOCK_TIMEOUT 250;

SELECT TOP (50)
       OrderId, CreatedAt
FROM dbo.Orders
WHERE TenantId = @tenantId
ORDER BY CreatedAt DESC, OrderId DESC;
~~~

`@tenantId` phải được truyền bằng parameter của driver. `TOP (50)` giới hạn rows trả về nhưng không tự giới hạn rows scanned/sorted. **`LOCK_TIMEOUT` không phải giới hạn CPU/runtime của câu lệnh**, và session state phải được quản lý khi dùng connection pool.

### 17.2. Client command timeout

Các drivers .NET/SQL Server thường hỗ trợ `CommandTimeout`, ví dụ:

~~~csharp
using Microsoft.Data.SqlClient;
using System.Data;

using var command = new SqlCommand(
    @"SELECT TOP (@maxRows) OrderId, CreatedAt
      FROM dbo.Orders
      WHERE TenantId = @tenantId
      ORDER BY CreatedAt DESC, OrderId DESC",
    connection);

command.CommandTimeout = 2; // seconds; chỉ minh họa budget

command.Parameters.Add("@tenantId", SqlDbType.NVarChar, 80)
                  .Value = trustedTenantId;
command.Parameters.Add("@maxRows", SqlDbType.Int)
                  .Value = validatedPageSize;

// Sử dụng ExecuteReaderAsync với CancellationToken thích hợp;
// không bỏ qua lỗi hoặc giữ reader/connection khi client cancel.
~~~

`CommandTimeout` là **hợp đồng của client driver**, không tương đương một hard server CPU quota cho toàn bộ request. Với asynchronous execution, áp cancellation và bảo đảm result reader/connection được dispose/rollback đúng.

### 17.3. Resource Governor và workload groups

Một số SQL Server deployments có **Resource Governor** hoặc workload isolation features tùy phiên bản/edition. Chúng có thể giúp phân loại workloads và giới hạn CPU/memory/concurrency theo policy triển khai, nhưng **không thay query rewrite, indexes hay actor-based authorization**. Kiểm tính năng có thật trên edition đang dùng trước khi ghi vào architecture.

### 17.4. Plan regression

Plan cache, statistics, parameter distributions và thay đổi schema có thể làm truy vấn từng nhanh trở nên chậm. Cần tracking plan/latency regression và giới hạn resource per workload; đừng coi mọi `CommandTimeout` sau deploy là dấu hiệu tấn công.

## 18. MongoDB: maxTimeMS, limit và NoSQL query-shape allowlist

Một MongoDB query có thể đắt vì collection scan, regex search, sort hoặc aggregation. Phải phân biệt **thời gian thực thi của MongoDB**, **read cursor**, **max returned rows** và network/driver timeout.

### 18.1. PyMongo example

~~~python
from pymongo.collection import Collection

MAX_PAGE_SIZE = 50

def list_orders(coll: Collection, tenant_id: str, page_size: int):
    if type(page_size) is not int or not (1 <= page_size <= MAX_PAGE_SIZE):
        raise ValueError("Invalid page size")

    # tenant_id phải đến từ trusted actor/tenant context.
    query = {"tenantId": tenant_id, "status": "active"}
    projection = {"_id": 1, "createdAt": 1, "totalCents": 1}

    cursor = (
        coll.find(query, projection)
        .sort([("createdAt", -1), ("_id", -1)])
        .limit(page_size)
        .max_time_ms(500)
    )

    try:
        return list(cursor)
    finally:
        cursor.close()
~~~

### 18.2. Giới hạn của maxTimeMS

`maxTimeMS` trong MongoDB giúp đặt ngân sách thực thi cho operation/cursor theo khả năng DB server, nhưng **không nhất thiết chặn tức thời mọi trạng thái**, không phải total HTTP request deadline và không giới hạn số lần ứng dụng gọi tiếp. `limit` giảm kết quả trả về, nhưng một sort/filter thiếu index vẫn có thể quét nhiều documents.

### 18.3. Không đưa raw JSON filter làm MongoDB query

~~~python
# KHÔNG NÊN:
# query = request_body["filter"]
# coll.find(query)  # attacker có thể chọn operators hoặc fields
~~~

Một request gửi arbitrary object vào `find` có thể điều khiển operators ngoài yêu cầu nghiệp vụ. Thay bằng **typed filter DTO**, map `status`/`createdAfter`/sort keys qua allowlist rồi tạo query dict từ server code. Thêm tenant predicate độc lập và kiểm actor.

### 18.4. Aggregation pipeline limits

Với `aggregate`, giới hạn stages, operators, grouped dimensions, scanned time range, output rows và memory/disk-spill behavior. Đừng nhận nguyên arbitrary pipeline từ client trừ khi đây là tính năng query engine được thiết kế với feature policy, authz và resource quotas riêng.

### 18.5. Cluster/shared workloads

Một tenant nặng có thể làm chậm cả cluster dù operations đều nằm dưới 500 ms. Cần **concurrency quotas, rate limits, indexes, read preferences phù hợp, sharding strategy và metrics**. Driver socket timeout hoặc `maxTimeMS` đơn lẻ không bảo đảm fairness.

## 19. ORM/query builder: data binding và limit có ý nghĩa

ORM giảm việc viết SQL thủ công nhưng không tự ngăn unbounded queries.

### 19.1. SQLAlchemy 2.x minh họa

~~~python
from sqlalchemy import select

ALLOWED_SORTS = {
    "newest": ("created_at", "desc"),
    "oldest": ("created_at", "asc"),
}

def order_list(session, actor, sort_key, requested_limit):
    if sort_key not in ALLOWED_SORTS:
        raise ValueError("Unsupported sort")
    if type(requested_limit) is not int or not (1 <= requested_limit <= 50):
        raise ValueError("Invalid limit")

    # Ví dụ dùng mapped class Order đã được khai báo trong ứng dụng.
    stmt = select(Order.id, Order.created_at).where(
        Order.tenant_id == actor.tenant_id
    )

    if sort_key == "newest":
        stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    else:
        stmt = stmt.order_by(Order.created_at.asc(), Order.id.asc())

    stmt = stmt.limit(requested_limit)
    return session.execute(stmt).all()
~~~

**Đây là pseudocode sử dụng SQLAlchemy 2.x**, yêu cầu `Order` model, `session` và actor context từ code thực. ORM đã build query structure từ các **lựa chọn cố định**, values được xử lý qua expression API. Không dùng `text(sort_key)` hoặc string concatenation với user input để tạo SQL fragment.

### 19.2. Những ORM pitfalls

- Lazy-loading N+1 có thể tạo nhiều queries hơn dự đoán.
- `.all()` trên query không có `limit` có thể tải một collection lớn vào RAM.
- Eager loads/joins có thể tạo fan-out lớn và nhiều duplicate rows.
- Raw SQL escape hatches trong ORM vẫn có thể bị injection.
- Transaction/session lifetime dài dễ giữ locks và connections.
- Filtering/sorting theo thuộc tính không index có thể gây latency cao dù ORM code trông gọn.

### 19.3. Bảo vệ ở repository/service API

Một repository như `getOrdersForActor(actor, filters, limit)` có thể giữ invariant **tenant scope + query shape + result cap**. Tránh cho controller gọi một method `findAll(filtersFromClient)` với arbitrary filter dictionary.

## 20. Memory, temp tables, sort và aggregation budgets

### 20.1. Vì sao query trả 10 hàng vẫn có thể nặng?

~~~sql
SELECT category, COUNT(*) AS n
FROM events
WHERE tenant_id = $1
GROUP BY category
ORDER BY n DESC
LIMIT 10;
~~~

Database có thể phải đọc và aggregate **rất nhiều rows** để xác định 10 categories đứng đầu. `LIMIT 10` không bảo đảm chỉ làm 10 đơn vị công việc.

### 20.2. Giới hạn theo business shape

Với analytics endpoint, server có thể yêu cầu:

- Date range tối đa 7/30/90 ngày theo workload class;
- Danh sách dimensions từ allowlist;
- Tối đa N metrics/aggregations;
- Pagination hoặc async export với quota;
- Chỉ cho scan theo tenant hoặc một scope đã cấp quyền;
- Cấu hình index/materialized view/pre-aggregation theo traffic;
- Số concurrent analytics jobs thấp hơn simple lookups.

### 20.3. Các giới hạn DB-specific

Một số engines có memory grants, sort/hash memory settings, temporary-file limits, query workload groups hoặc spill monitoring. **Không dùng một tham số “memory per query” chung cho mọi DB** vì scope khác nhau. Ví dụ PostgreSQL `work_mem` có thể áp cho nhiều plan nodes; tăng quá cao trong nhiều sessions có thể gây RAM exhaustion.

### 20.4. Tổng ngân sách phải xét fan-out

Nếu một request tạo 20 SQL statements, mỗi statement dùng 32 MB work memory ở 4 operations, tổng resource potential có thể lớn hơn điều developer tưởng. Đây là **mô hình để tính risk**, không phải công thức chính xác cho mọi plan. Quan sát actual allocations và concurrency.

## 21. Least privilege, RLS và resource limit: phòng vệ bổ sung

Một role chỉ đọc dữ liệu cần thiết và không thể thực thi thủ tục nguy hiểm giúp giảm **blast radius** của injection. Tuy nhiên:

- Read-only queries có thể gây DoS qua scan, sort hoặc lock.
- Role có `SELECT` trên dữ liệu nhạy cảm vẫn có thể gây data leakage nếu application authorization sai.
- Một role restricted ở DB vẫn có thể gọi privileged backend service qua input được truyền tiếp.
- RLS có thể hạn chế rows thuộc tenant, nhưng không tự giới hạn CPU hoặc network.
- Parameterized SQL ngăn dữ liệu trở thành câu lệnh, nhưng user vẫn có thể gửi một search filter tốn tài nguyên.

**Resource limits là một lớp defense in depth** bên cạnh **parameterization, authorization, role permissions và data classification**. Không dùng chúng làm lý do chấp nhận raw SQL text từ client.

## 22. Chống abuse trên nhiều API calls: quotas và admission control

Một query tối đa 500 ms vẫn có thể gây quá tải nếu 1.000 clients cùng gọi. **Resource limits theo statement** phải được ghép với một chính sách tổng.

### 22.1. Kiểm soát song song

~~~text
Global DB concurrency budget
            |
    +-------+-------+
    |               |
Tenant A quota   Tenant B quota
    |               |
Search queue     Detail lookup queue
    |               |
Pool acquire with deadline
    |               |
DB statements with timeout/limits
~~~

Một tenant có thể có nhiều access tokens/IPs; quota nên dựa vào **actor/tenant identity được xác thực** theo thiết kế, không chỉ source IP.

### 22.2. Token bucket và per-job budget

Token bucket thường giúp giới hạn tốc độ request trung bình/burst. Với những jobs khác nhau về chi phí, có thể tính **cost units** theo query type/page size/estimated workload, rồi trừ budget. Nếu estimator sai, cần **hard caps tại database và worker** làm lưới bảo vệ.

### 22.3. Fail-fast và overload responses

Khi queue đầy hoặc thiếu quota, từ chối có kiểm soát thay vì nhận vô hạn. Định nghĩa HTTP status/error code và `Retry-After` khi phù hợp; **không khuyến khích client retry ngay lập tức** trong overload.

### 22.4. Fairness và ưu tiên workloads

Lookup dành cho checkout/login có thể cần ưu tiên hơn ad hoc reports. Tách pools/queues hoặc workload classes khi hợp lý, nhưng tránh để higher-priority class được user tự chọn bằng một trường `priority` không xác thực.

## 23. Case study: API search hợp lệ nhưng làm chậm toàn bộ database

Giả sử một SaaS cung cấp endpoint:

~~~http
GET /api/orders?search=abc&sort=createdAt&pageSize=100
~~~

Backend dùng parameterized SQL, nên **không có SQL injection** ở giá trị `search`. Nhưng implementation có thể vẫn:

1. Cho phép `pageSize` rất lớn hoặc 0 nghĩa là “không giới hạn”.
2. Dùng `ILIKE '%text%'` trên cột không có index hỗ trợ.
3. Cho user chọn sort trên bất kỳ column nào.
4. Chạy thêm `COUNT(*)` cho một filter rất rộng.
5. Sử dụng OFFSET lớn.
6. Lấy connection trước khi gọi identity service khác.
7. Retry ngay khi driver timeout.

### 23.1. Nhận diện rủi ro

~~~text
Search text hợp lệ
   |
   v
Parameterized query nhưng plan scan lớn
   |
   v
CPU + I/O tăng, pool connections bị giữ
   |
   v
Các request lookup bình thường chờ connection
   |
   v
Cascading timeouts + retry => khuếch đại sự cố
~~~

### 23.2. Phương án phòng vệ

- `pageSize` từ 1 đến 50; không có value “unlimited”.
- `sort` chỉ cho những lựa chọn được phép, có index/plan phù hợp.
- Nếu cần tìm substring tùy ý, cân nhắc full-text/trigram index theo database và use case; không xem wildcard search là “miễn phí”.
- Bounded date range, search text length và complexity nếu có nhiều filters.
- `COUNT(*)` được đặt budget hoặc thay bằng phương án phù hợp yêu cầu.
- Keyset pagination thay offset lớn, khi thứ tự/snapshot semantics cho phép.
- DB statement/lock budgets, pool acquire timeout và per-tenant concurrency.
- Theo dõi query fingerprints, latency, rows examined/returned và total DB calls.
- Retry có budget, không retry vô hạn với query đã bị timeout vì quá đắt.

### 23.3. Chỉ số thành công

Một bản sửa tốt không chỉ đạt “truy vấn trả 200 khi test đơn lẻ”, mà còn chứng minh **P95/P99 latency, DB concurrency, temp disk, CPU và timeout rates** nằm trong mục tiêu khi nhiều clients sử dụng các giá trị đầu vào hợp lệ nhưng sát giới hạn.

### 23.4. Vì sao vẫn cần authorization?

Nếu `search` hoặc `cursor` khiến backend truy vấn orders của tenant khác, việc query nhanh không khiến nó hợp lệ. Server phải giữ **tenant predicate/authorization** cùng resource policy.

## 24. Case study: transaction chờ khóa và lock contention

Một API cập nhật trạng thái đơn hàng trong transaction:

~~~text
BEGIN
  SELECT/UPDATE order status
  call external payment API
  UPDATE invoice
COMMIT
~~~

Nếu external call chậm, transaction có thể giữ row locks quá lâu; các requests khác chờ, queue tăng rồi pool cạn.

### 24.1. Vấn đề không phải chỉ statement_timeout

Mỗi SQL statement có thể rất nhanh, nhưng **khoảng thời gian giữa chúng** trong transaction lại lớn vì external call. Một statement timeout không tự giới hạn thời gian ứng dụng đang chờ payment API khi transaction mở.

### 24.2. Thiết kế tốt hơn

1. Xác thực request, actor và quyền trước transaction khi có thể, rồi kiểm lại các invariants cần thiết trong transaction.
2. Không thực hiện external network call trong khi giữ database lock nếu có thể tránh.
3. Dùng trạng thái công việc, outbox/event và idempotency để phối hợp bên ngoài transaction.
4. Giữ transaction ngắn, giới hạn lock wait.
5. Đặt idle transaction deadline/monitoring phù hợp.
6. Nếu transaction fail, rollback; không gửi email/notification “thành công” trước commit một cách không thể thu hồi.
7. Kiểm tra race conditions và consistency yêu cầu của nghiệp vụ.

### 24.3. Trade-off cần nêu rõ

Tách một transaction lớn thành nhiều bước có thể đổi **atomicity/consistency**. Phải thiết kế compensating actions hoặc state machine phù hợp, không chỉ tách query vì muốn giảm locks.

## 25. Case study: báo cáo aggregation vượt ngân sách

Một dashboard cho phép người dùng chọn:

~~~json
{
  "from": "2020-01-01",
  "to": "2026-11-30",
  "dimensions": ["tenant", "user", "product", "day", "region"],
  "export": true
}
~~~

Body có thể hoàn toàn hợp lệ, nhưng nếu mọi dimensions được dùng cho `GROUP BY` trên tập events nhiều năm thì **số nhóm/rows trung gian** có thể khổng lồ.

### 25.1. Thực thi bằng policy thay vì chỉ timeout

- Giới hạn date range theo workload class/actor authorization.
- Giới hạn số và tập dimensions, kết hợp dimension cardinalities.
- Dùng pre-aggregation/materialized views khi phù hợp.
- Giới hạn rows/bytes và tổng số jobs/tenant.
- Chạy reports nặng qua worker riêng/warehouse hoặc read replica theo consistency contract.
- Đặt CPU/RAM/temp disk limits ở DB/worker layer nếu engine hỗ trợ.
- Định nghĩa timeout/cancellation và backpressure.
- Log structured reason codes để phân biệt “permission denied”, “too expensive” và “DB error”.

### 25.2. Vì sao LIMIT cuối query chưa đủ?

Nếu DB phải group/sort hàng chục triệu events trước khi chọn 100 nhóm, **LIMIT 100 không giảm công việc đã thực hiện ở phía trước**. Cần query design/index/pre-aggregation và giới hạn **phạm vi input**.

### 25.3. Tính quyền theo data scope

Ngay cả report có dimension `tenant` hợp lệ, actor vẫn chỉ được xem tenants được cấp quyền. **Không cho user tự tăng phạm vi bằng cách thêm một field tùy chọn** mà service tin là administrative scope.

## 26. Failure behavior khi chạm giới hạn

Một hệ thống phòng vệ tốt cần xử lý timeout/quota như **tình huống bình thường có thể xảy ra**, không phải exception bất ngờ dẫn đến fallback nguy hiểm.

| Tình huống | Hành vi mong muốn | Tránh |
| --- | --- | --- |
| Page size quá lớn | Từ chối hoặc clamp theo API contract rõ. | Im lặng hiểu 0 thành unlimited. |
| Pool đầy | Fail fast hoặc bounded wait, metric. | Queue không giới hạn, giữ requests mãi. |
| Statement timeout | Cancel/rollback, trả lỗi có kiểm soát. | Catch-all trả "không có dữ liệu". |
| Lock timeout | Rollback hoặc retry có ngân sách nếu an toàn. | Retry liên tục ngay lập tức. |
| Client disconnect | Best-effort cancel DB/worker, cleanup. | DB tiếp tục chạy vô hạn sau 499/timeout. |
| Export vượt quota | Dừng job, báo partial/failure theo contract. | Tự tăng hạn mức do job yêu cầu. |
| Temp disk/memory exhausted | Contain, alert, backpressure. | Tăng global RAM setting vô tội vạ. |
| Transaction failed | Rollback, release connection healthy. | Trả connection failed state về pool. |
| Authorization denied | Không chạy expensive query và không có side effects. | Phụ thuộc DB timeout để giấu lỗi quyền. |
| Bad query plan | Alert/plan review/index work. | Chỉ tăng timeout cho mọi requests. |

### 26.1. Mapping lỗi đúng nghĩa

Một DB timeout khác “record không tồn tại” và khác “actor không có quyền”. API có thể dùng những HTTP statuses phù hợp hợp đồng (ví dụ request timeout, server unavailable hoặc rate-limited), nhưng tránh tiết lộ thông tin DB nội bộ qua response.

### 26.2. Không leak SQL hoặc PII trong error

Không trả stack trace chứa raw SQL, connection string, literal values, secrets, table names nhạy cảm. Dùng **stable error codes** và correlation IDs. Log nội bộ cần redaction và quyền truy cập phù hợp.

### 26.3. Write operations và idempotency

Nếu client timeout trong lúc write đã commit, retry có thể tạo double action. Dùng **idempotency keys** theo scope/expiry và transactional logic phù hợp. Không coi timeout là bằng chứng DB đã rollback nếu chưa xác minh outcome.

### 26.4. Không tự tăng hạn mức sau thất bại

Một anti-pattern là “nếu query timeout ở 1 giây, chạy lại với 10 giây”. Khi nguồn dữ liệu chưa tin và query shape không đổi, cách này **khuếch đại DoS**. Retry chỉ khi có lý do hợp lệ, backoff, budget và operation idempotent/được kiểm soát.

## 27. Observability: đo truy vấn đã tiêu thụ gì

Giới hạn đặt ra mà không đo được thì rất khó xác minh hiệu quả. Chỉ số nên quan sát ở nhiều tầng:

### 27.1. API/worker metrics

- Request rate/tenant, accepted/rejected quotas, queue depth.
- Page sizes, filter complexity, export job count.
- Total DB calls/request và số rows/bytes output.
- Deadline exceeded, client disconnect và cancellation results.
- Per-tenant concurrency và worker utilization.

### 27.2. Pool/driver metrics

- Active/idle connections, wait queue length, acquire duration.
- Connections timed out hoặc bị đóng do state lỗi.
- Statements đang chạy sau khi request deadline hết.
- Connection reset/rollback failures và retry counts.

### 27.3. Database metrics

- Query latency distribution và fingerprint/query digest.
- Rows examined/returned, plan changes, index usage.
- CPU, storage I/O, buffer/cache hit và temporary files.
- Lock waits, deadlocks, long-running/idle transactions.
- Memory/temp-spill events và slow-query counts.
- Number of aborted queries vì statement/lock/resource limits.

### 27.4. Structured logging không chứa dữ liệu nhạy cảm

~~~json
{
  "requestId": "req-db-009",
  "operation": "orders.list",
  "tenantScope": "authenticated",
  "decision": "reject",
  "reasonCode": "DB_STATEMENT_DEADLINE",
  "dbCalls": 1,
  "pageSize": 50,
  "elapsedMs": 762
}
~~~

Đây là log minh họa; không đưa raw customer IDs, credentials hoặc SQL literals vào log theo mặc định. Với multi-tenant metrics, tránh tạo labels có cardinality vô hạn hoặc làm lộ tenant identifiers ra hệ giám sát không có phân quyền.

### 27.5. Query fingerprints không thay authorization

Một query fingerprint giống nhau có thể chạy nhanh cho tenant nhỏ và rất chậm cho tenant lớn. Cần xem **distribution, index/plan, cardinality**, không chỉ một mức trung bình chung.

## 28. Kiểm thử resource limits: ma trận

Các kiểm thử áp dụng trong **môi trường staging/lab được phép**, với fixtures có kích thước hữu hạn. Không cố tạo DoS trên DB production để chứng minh timeout có hiệu lực.

| Nhóm | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| Valid lookup | Đọc theo indexed ID đúng tenant | Query thành công trong budget. |
| Wrong tenant | ID tồn tại ở tenant khác | Deny/không lộ row, không có side effects. |
| SQL injection input | Special chars trong bind value | Không đổi SQL structure. |
| User-chosen sort | `sortBy` không có trong allowlist | Từ chối trước query. |
| Limit negative/zero | `limit=-1` hoặc `0` | Reject, không hiểu là unlimited. |
| Oversized page | Requested limit > policy | Reject/clamp theo contract rõ. |
| Large OFFSET | Offset vượt max | Từ chối hoặc chuyển keyset workflow. |
| Missing pagination | List request không có size | Dùng server default nhỏ, không unlimited. |
| Bad search shape | Regex/wildcard vượt policy | Từ chối hoặc route qua engine đã duyệt. |
| Query planner change | Index bị thiếu hoặc stats đổi | Latency/cost regression được phát hiện. |
| Statement exceeds time | Test query bounded cố tình chậm trong lab | DB/driver trả timeout, connection cleanup đúng. |
| Lock wait | Worker khác giữ lock trong lab với deadline | Chờ vượt lock limit bị cancel/rollback. |
| Idle transaction | Transaction mở rồi idle quá budget | Timeout hoặc application cleanup theo policy. |
| Pool exhaustion | Concurrent requests vượt slots | Bounded queue/acquire timeout, không memory blowup. |
| Tenant fairness | Tenant A gửi nhiều valid requests | Tenant B vẫn có capacity theo policy. |
| N+1 queries | Page có nhiều nested relations | Tổng DB calls/request nằm trong budget. |
| Row explosion | JOIN/eager load fan-out lớn | Response rows/bytes/work bounded. |
| Aggregation | Dimensions/range vượt policy | Từ chối hoặc async job có quota. |
| Export | Output bytes vượt limit | Job dừng/partial policy rõ, cleanup. |
| Client cancellation | Disconnect giữa query/stream | Best-effort cancel và release resources. |
| Timeout transaction | Statement error bên trong transaction | Rollback, không session leak. |
| Session leakage | Một request set timeout/role khác | Request sau không thừa hưởng trái policy. |
| Driver vs DB timeout | Driver hủy trước server deadline | Phân biệt error source và cancel behavior. |
| Retry behavior | DB overload/lock timeout | Bounded retries + backoff, không thundering herd. |
| Write uncertainty | Timeout gần commit | Idempotency/prevent double action. |
| RLS/least privilege | Query dưới role của API | Chỉ những rows/actions được phép. |
| Stored job | Input từ queue/DB được xử lý lại | Worker revalidate resource budget và authz. |
| Monitoring | Timeout/quota xảy ra | Reason code, metrics, tracing không lộ secrets. |
| Resource cap update | Deploy config/driver new version | Tests xác nhận semantics không lệch. |

### 28.1. Assertions phải quan sát cả DB-side effects

Một HTTP response `504` không chứng minh DB đã ngừng chạy. Test phải quan sát **active query/session, transaction state, rollback và DB writes**, không chỉ status code.

### 28.2. Positive tests cũng quan trọng

Một timeout quá chặt có thể làm hợp lệ clients thất bại, retry rồi **tạo tải lớn hơn**. Test cần đủ representative dataset, hot/cold cache và expected peaks; đặc biệt với queries có cardinality khác nhau theo tenant.

### 28.3. Kiểm phép đo khi có concurrency

Thời gian một query đơn lẻ không đại diện cho database dưới tải. Test có bounded concurrency và hard-stop, quan sát pool wait/DB CPU/lock waits. Dừng ngay khi tài nguyên tiến gần mức không an toàn trong lab.

## 29. Ví dụ unit test cho budget policy ở application

Trong Python, tách **chính sách ngân sách** thành hàm thuần để có thể test mà không cần DB thật.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class QueryBudget:
    limit: int
    statement_timeout_ms: int
    pool_wait_ms: int

READ_MAX_LIMIT = 50
READ_TIMEOUT_MS = 750
POOL_WAIT_MS = 250

def read_budget(requested_limit: int, actor) -> QueryBudget:
    # Actor phải đến từ trusted authentication middleware.
    if not actor.can_read_orders:
        raise PermissionError("Not allowed")

    if type(requested_limit) is not int or not (
        1 <= requested_limit <= READ_MAX_LIMIT
    ):
        raise ValueError("Invalid page size")

    return QueryBudget(
        limit=requested_limit,
        statement_timeout_ms=READ_TIMEOUT_MS,
        pool_wait_ms=POOL_WAIT_MS,
    )
~~~

Test:

~~~python
from types import SimpleNamespace

authorized = SimpleNamespace(can_read_orders=True)
unauthorized = SimpleNamespace(can_read_orders=False)

def test_budget_for_allowed_request():
    b = read_budget(20, authorized)
    assert b.limit == 20
    assert b.statement_timeout_ms == 750

def test_reject_unlimited_or_negative():
    for value in (0, -1, 100000, None, True, "50"):
        try:
            read_budget(value, authorized)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected page-size rejection")

def test_reject_actor_without_permission():
    try:
        read_budget(20, unauthorized)
    except PermissionError:
        pass
    else:
        raise AssertionError("Expected permission denial")
~~~

### 29.1. Test policy khác test DB enforcement

Hàm thuần xác minh **server chọn budget từ policy**, nhưng không chứng minh driver/DB thực sự áp timeouts. Integration tests phải kiểm `SET LOCAL`/per-statement hint, pool settings, SQL parameter binding, lock wait behavior và connection cleanup.

### 29.2. Đừng gọi DB query đắt để test unit policy

Unit tests chỉ cần xác nhận validation và configuration values. Kiểm cancellation/timeouts bằng **controlled fixtures, test-specific locks và sandbox limits** trong integration environment. Không chạy scans vô hạn để “chứng minh” mức giới hạn.

### 29.3. Test zero side effects on rejected input

Dùng repository spy/mock: với actor không được phép, page size quá lớn hoặc invalid sort field, số lần query/DB write phải bằng **0**. Một request bị chặn trước DB tốn ít tài nguyên hơn để nó chạy rồi timeout.

## 30. Quy trình triển khai resource limits vào hệ thống đang chạy

### Bước 1 — Kiểm kê mọi đường vào database

Đánh dấu:

- Public REST/GraphQL endpoints, batch import/export, cron và queue workers.
- SQL/NoSQL/ORM calls trực tiếp và các thư viện data-access trung gian.
- Database roles, pool configuration và số replicas của mỗi service.
- Những chỗ ứng dụng cho client chọn filter, sort, range, page size, groupings hoặc raw query text.
- Những tasks chỉ chạy bởi admin nhưng có tác động tới cluster shared.

### Bước 2 — Phân loại workload và mức độ ưu tiên

Chia thành các nhóm như:

~~~text
Class A: lookup by ID, interactive, short deadline
Class B: paginated list/search, bounded data
Class C: report/aggregation, async if expensive
Class D: export/migration/maintenance, separate quota
~~~

Mỗi nhóm có **statement/lock/overall budget, concurrency, result row/byte caps** và quyền riêng. Không dùng một timeout cực ngắn chung khiến migrations hoặc jobs hợp lệ liên tục thất bại.

### Bước 3 — Định nghĩa security invariant cho mỗi API

Ví dụ một endpoint list:

~~~text
- caller authenticated
- actor may read resource scope
- tenant ID obtained from trusted auth context
- only approved filters and sort fields
- pageSize in [1, 50]
- no unbounded offset
- query uses bound parameters
- pool acquire bounded
- statement/lock deadlines set in safe scope
- returned columns/rows/bytes bounded
- any rejected request has zero privileged side effects
~~~

### Bước 4 — Enforce giới hạn ở những lớp khác nhau

- API/DTO: types, ranges, allowed query shapes, actor authorization.
- HTTP gateway: rate, body size, request deadline.
- Pool/worker: connection acquisition, concurrency, queue/backpressure.
- DB role/session/statement: work limits theo khả năng engine.
- Result/serialization: max rows/bytes, pagination và response timeout.
- Background jobs: retry budget, idempotency và cancellation.

### Bước 5 — Thiết kế lỗi và cleanup

Phân loại timeout/error theo lớp. Bất kỳ transaction failed phải rollback. Connection không được quay về pool với session state hoặc transaction state sai. Retry có giới hạn và chỉ với trường hợp an toàn/idempotent.

### Bước 6 — Kiểm thử representative và near-limit workloads

Dùng datasets đại diện, tenants lớn/nhỏ, các queries có selectivity khác nhau, lock test fixture và bounded concurrency. Quan sát **DB-side behavior** ngoài HTTP response.

### Bước 7 — Canary và theo dõi

Bật limits theo cohort/workload class khi phù hợp. Theo dõi timeout/error rates, P95/P99 latency, pool waits, lock waits, temp files, CPU và client retry rate. Nếu bảo vệ quá chặt, **sửa query/index hoặc policy có kiểm chứng**, không mở unlimited ở production.

### Bước 8 — Tài liệu hóa owners và budgets

Mỗi resource policy nên có **owner, lý do giới hạn, feature scope, cách đổi, tài liệu test và cảnh báo**. Những hạn mức quan trọng không nên bị thay đổi bởi tùy chọn cấu hình do public client gửi.

## 31. Ứng phó sự cố khi database bị quá tải do một truy vấn

### 31.1. Nhận diện và khoanh vùng

Nếu query latency/CPU/lock waits tăng bất thường:

1. Xác định **operation class, query fingerprint, request IDs và tenant scope** nếu telemetry cho phép.
2. So sánh pool wait với DB execution time để tìm bottleneck.
3. Kiểm active queries/locks/transactions bằng công cụ của DB mà tổ chức cho phép.
4. Xác định có client gửi filter/page size không nằm trong policy hay có bug/missing index.
5. Bật hoặc thắt chặt **rate/concurrency/resource caps** trong phạm vi được phê duyệt.
6. Ưu tiên chặn abusive query shape và dừng jobs gây hại thay vì chặn mọi database traffic.

### 31.2. Hủy truy vấn có kiểm soát

Một số DB cung cấp administrative cancellation/termination APIs, nhưng cần phân biệt:

- **Cancel statement**: yêu cầu dừng statement, session có thể tồn tại.
- **Terminate session**: đóng connection; transaction/cleanup có thể tốn thời gian.
- **Kill query/job**: semantics tùy DB và trạng thái commit/rollback.

Không dùng một lệnh generic “kill all active sessions” vì có thể cắt operations hợp lệ hoặc tạo cascading failures. Trong vận hành thật, tuân quyền/phê duyệt và xem xét write transaction states.

### 31.3. Đánh giá tác động

- Có data leakage/unauthorized writes hay không?
- Có transactions bị hủy nhưng side effects ngoài DB đã xảy ra không?
- Có locks/idle transactions còn giữ resource sau lỗi không?
- Có retry storms hoặc queue poison messages tiếp diễn?
- Có worker/client đang bị timeout lặp mà vẫn tiếp tục gửi requests?
- Có query planner regression sau deploy hoặc thay đổi dữ liệu không?

### 31.4. Khắc phục bền vững

Sửa query shape/index/validation, tách workload nặng, thêm quotas và fallback policy; viết regression test. **Không chỉ tăng timeout hoặc max connections** vì có thể dịch sự cố sang CPU/RAM/disk và làm ảnh hưởng các tenants khác.

### 31.5. Hậu kiểm

Ghi root cause theo **trust boundary**, DB engine semantics, điều kiện kích hoạt, kiểm soát có/không hoạt động, thời gian phát hiện và hành động ngăn tái diễn. Nếu SQL injection góp phần gây sự cố, điều tra **confidentiality/integrity** chứ không chỉ availability.

## 32. Những ngộ nhận cần tránh

**“Prepared statement có nghĩa query luôn nhanh.”** Sai. Parameterization bảo vệ syntax boundary, không bảo đảm index, plan hoặc cardinality.

**“Statement timeout chữa SQL injection.”** Không. Một truy vấn độc hại chạy nhanh vẫn có thể gây mất dữ liệu.

**“LIMIT 50 nghĩa là DB chỉ đọc 50 rows.”** Không. Sort, scan và aggregate có thể xử lý nhiều rows trước khi trả 50.

**“Có pagination ở frontend là đủ.”** Không. API phải enforce max page size và offset/cursor policy.

**“Statement timeout là tổng request timeout.”** Không. Pool waiting, retries, transaction overhead và response serialization nằm ngoài phạm vi đó.

**“HTTP 504 chứng minh DB query đã dừng.”** Không. Gateway có thể dừng chờ trong khi DB vẫn thực thi.

**“Promise.race sẽ hủy DB query.”** Không mặc định. Cần driver/DB cancellation thực sự và cleanup.

**“Lock timeout cũng chặn query ăn CPU.”** Không. Nó hướng tới thời gian chờ lock, không phải mọi execution time.

**“Idle-in-transaction timeout giới hạn mọi transaction.”** Không. Nó xử lý trạng thái idle trong transaction theo semantics của engine.

**“Một pool lớn luôn cải thiện throughput.”** Không. Nhiều sessions có thể làm DB cạn RAM/CPU và tăng contention.

**“Pool max 20 nghĩa tổng service chỉ có 20 connections.”** Không nếu có nhiều replicas và workers dùng các pools khác nhau.

**“Một role read-only không thể gây DoS.”** Sai. Read-only scan/sort/aggregation vẫn có thể đắt.

**“RLS tự giới hạn số hàng/CPU.”** Không. RLS giới hạn data visibility theo policy; cost budgets là chuyện riêng.

**“MySQL MAX_EXECUTION_TIME áp cho mọi INSERT/UPDATE.”** Không. Phạm vi và hỗ trợ khác nhau; thường hướng tới SELECT theo engine/version.

**“SET LOCK_TIMEOUT trên SQL Server là command timeout.”** Không. Chờ lock khác với thời gian thực thi của client command.

**“MongoDB limit bảo đảm truy vấn không scan nhiều documents.”** Không. Server có thể scan/sort nhiều dữ liệu trước khi trả limit.

**“maxTimeMS là overall job deadline cho toàn bộ API.”** Không mặc định. Nó không bao gồm mọi bước application hoặc mọi query trong request.

**“Nếu cần report lớn thì chỉ tăng work_mem.”** Không. Memory setting có thể nhân theo operators và concurrent statements.

**“EXPLAIN cost là hard execution budget.”** Không. Đây là estimate của planner, không phải quota cứng; plan và stats có thể đổi.

**“Retry lỗi timeout nhiều lần tăng tỉ lệ thành công vô hại.”** Không. Retry storm có thể nhân tải và gây double actions với writes.

**“Timeout luôn nghĩa write chưa commit.”** Không. Client có thể timeout khi DB đã commit; cần idempotency/outcome handling.

**“Kiểm `isAdmin` trong body cho phép tăng deadline.”** Không. Role/privileges phải đến từ authenticated context, không từ untrusted JSON.

**“Một tenant chỉ gửi valid queries nên không cần quota.”** Sai. Volume/concurrency của những queries hợp lệ vẫn có thể chiếm shared resources.

**“Tăng timeout sau mỗi lỗi là cách sửa một query chậm.”** Không. Cần xác định plan, filters, locks và resource pressure trước.

**“WAF/rate limit ở gateway có thể thay tenant authorization.”** Không. Gateway không tự biết record ownership trong DB.

## 33. Checklist trước khi merge

1. **Nguồn input:** Ai có thể quyết định filters, limits, date ranges, sort, aggregation và concurrency?
2. **Query construction:** Values đã được parameterize, identifiers/operators dùng allowlist?
3. **Authorization:** Tenant/resource scope đến từ trusted actor context?
4. **DB privileges:** Role chỉ có quyền cần thiết, không superuser/unneeded functions?
5. **Page size:** API enforce range có min/max; 0/negative không nghĩa unlimited?
6. **Pagination:** Offset bounded hoặc keyset được thiết kế đúng?
7. **Columns:** Không trả `SELECT *` với dữ liệu nhạy cảm/không cần thiết?
8. **Indexes:** Allowed filters/sorts có execution plan phù hợp?
9. **Work estimates:** Query plan/statistics/row cardinality được đo trên data đại diện?
10. **Statement budget:** Có server-side timeout khi engine hỗ trợ?
11. **Lock budget:** Có lock-wait policy riêng cho writes/contended reads?
12. **Transaction duration:** Không giữ giao dịch trong khi chờ network/user?
13. **Idle transaction:** Có bảo vệ sessions idle trong transaction?
14. **Pool size:** Tổng capacity của tất cả replicas/workers được tính?
15. **Pool wait:** Có acquire timeout và bounded queue?
16. **Cancellation:** Request deadline có truyền đến driver/DB khi phù hợp?
17. **Cleanup:** Timeout/error có rollback, dispose và reset session state?
18. **Result cap:** Rows/bytes và response serialization được giới hạn?
19. **Memory:** Hash/sort/temp spill và per-query/per-operator limits được xem xét?
20. **Temp disk:** Có monitoring/quotas nếu engine hỗ trợ?
21. **Search:** Wildcards/regex/full-text filters có giới hạn và indexes?
22. **Aggregations:** Date range/dimensions/cardinality bounded?
23. **N+1:** Tổng DB calls/request được quan sát và có ngân sách?
24. **Tenant fairness:** Rate, concurrent jobs và query quotas theo identity?
25. **Client params:** Không cho client set timeout, isolation/role, work memory tùy ý?
26. **Retries:** Budget/backoff/idempotency cho failures và overload?
27. **Writes:** Timeout/partial commit không gây double side effects?
28. **DB-specific:** Cấu hình phù hợp PostgreSQL/MySQL/SQL Server/Mongo version/dialect?
29. **Monitoring:** Statement/lock/pool timeouts có reason codes khác nhau?
30. **Confidentiality:** Logs không chứa raw SQL literals, tokens hoặc PII?
31. **Testing:** Có negative input, pool/lock/cancellation, index regression tests?
32. **Production:** Canary, backpressure và rollback policy không mở unlimited?
33. **Operations:** Có owner của từng workload/budget và escalation path?
34. **Defense in depth:** Resource limits không bị dùng thay parameterization/authz?

## 34. Câu hỏi ôn tập

**Câu 1.** Giới hạn thời gian một truy vấn có giải quyết SQL injection không?

**Trả lời:** Không. Nó có thể giảm tác động DoS nhưng một SQL injection chạy nhanh vẫn có thể đọc/sửa dữ liệu. Phải dùng prepared statements và phân quyền.

**Câu 2.** Vì sao `SELECT ... LIMIT 20` vẫn có thể tốn tài nguyên?

**Trả lời:** DB có thể phải scan/sort/aggregate rất nhiều rows trước khi xác định 20 kết quả. Index và query shape cùng workload limits mới quyết định chi phí.

**Câu 3.** `statement_timeout` và `lock_timeout` trong PostgreSQL khác gì?

**Trả lời:** Statement timeout áp ngưỡng thời gian statement theo server semantics; lock timeout áp thời gian chờ lock. Một query CPU-heavy không cần chờ lock có thể bỏ qua lock timeout nhưng bị statement timeout.

**Câu 4.** Tại sao cần `SET LOCAL` trong PostgreSQL khi dùng connection pool?

**Trả lời:** Giới hạn theo transaction giúp tránh để một request thay session timeout rồi làm request khác kế thừa ngoài policy; vẫn cần quản lý rollback/pool cleanup.

**Câu 5.** Pool giới hạn 20 connections có bảo đảm hệ thống toàn cục chỉ tạo 20 DB sessions không?

**Trả lời:** Không. Mỗi replica/worker có thể có pool riêng. Phải tính tổng sessions theo topology.

**Câu 6.** Một HTTP timeout có dừng query đang chạy trên DB không?

**Trả lời:** Không chắc. Driver/DB cần cơ chế cancellation và session cleanup thực sự; HTTP gateway ngừng chờ không đồng nghĩa DB dừng CPU work.

**Câu 7.** Tại sao READ-only role vẫn cần resource limits?

**Trả lời:** SELECT, sorting, aggregations và index-missing scans có thể làm cạn CPU/IO/RAM hoặc giữ locks/snapshots, dù không ghi dữ liệu.

**Câu 8.** Nếu một API chấp nhận `timeoutMs` từ client, điều gì cần kiểm?

**Trả lời:** Client không được tự nâng ngưỡng. Server chọn timeout theo workload/role đã xác thực và clamp/reject mọi value ngoài policy.

**Câu 9.** MySQL `MAX_EXECUTION_TIME` có thay general transaction deadline không?

**Trả lời:** Không. Hỗ trợ/phạm vi theo phiên bản và thường liên quan SELECT; vẫn cần lock/transaction/driver budgets và test.

**Câu 10.** Khi DB báo timeout lúc thực hiện một write, có thể khẳng định write đã rollback không?

**Trả lời:** Không chỉ từ client timeout. Phải xử lý outcome/transaction semantics, dùng idempotency và kiểm trạng thái khi cần để không tạo hành động trùng.

**Câu 11.** Vì sao MongoDB `limit(50)` chưa bảo đảm query nhẹ?

**Trả lời:** Một sort/filter thiếu index có thể phải scan nhiều documents trước khi trả 50. Cần index/query shape policy và maxTimeMS/concurrency quotas.

**Câu 12.** Vì sao query-cost budgets phải xét nhiều requests cùng lúc?

**Trả lời:** Mỗi query dưới timeout vẫn có thể cộng dồn CPU/IO/locks/pool usage khi nhiều clients gửi đồng thời. Cần per-tenant/global concurrency và rate budgets.

## 35. Ghi nhớ

**Resource limit ở database layer là cơ chế đặt và thực thi ngân sách cho truy vấn, kết nối, giao dịch, locks, bộ nhớ, temporary I/O và dữ liệu trả về.** Nó có thể hạn chế một dạng Denial of Service từ những truy vấn phức tạp, bộ lọc quá rộng, batch jobs và cả những câu lệnh bị thao túng qua injection. Nhưng **nó không tự ngăn SQL/NoSQL injection, lộ dữ liệu hoặc authorization bypass**.

**Thứ tự thiết kế nên là:** xác thực actor → validate query shape và giới hạn input → parameterized query/typed builder → admission control và pool deadline → statement/lock/transaction budgets → row/byte caps → cleanup/cancellation → monitoring và bounded retry. Các workload nặng cần chính sách riêng, không cho client nâng hạn mức và không dùng những timeout quá dài để che query plan kém.

Điều này nhất quán với nguyên tắc của **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu chưa tin cậy không được quyết định cú pháp, quyền hoặc ngân sách tài nguyên của interpreter**. Resource limits là lớp **defense in depth** quan trọng, nhưng việc bảo vệ đúng trust boundary—giữa input, query engine, data authorization và hệ thống vận hành—mới tạo ra dịch vụ an toàn và ổn định.
