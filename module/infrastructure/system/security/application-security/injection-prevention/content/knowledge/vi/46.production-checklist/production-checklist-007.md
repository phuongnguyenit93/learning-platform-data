# Đã giới hạn resource

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Biến câu hỏi trong **checklist production: “Đã giới hạn resource?”** thành tiêu chí *có thể kiểm chứng*: giới hạn cái gì, ở tầng nào, theo principal/tenant nào, áp dụng cho operation nào và hệ thống xử lý ra sao khi vượt ngưỡng.
- Phân biệt **resource limits** với phòng chống injection gốc. SQL/NoSQL parameter binding, query cấu trúc, output encoding, safe template, URL/command policies và authorization bảo vệ **ngữ nghĩa**; giới hạn CPU, bộ nhớ, thời gian, đồng thời, số dòng, dung lượng và egress giảm **mức độ tác động**.
- Xây mô hình ngân sách từ ingress đến DB, queue, worker, converter, LDAP/XPath, HTML/template renderer và LLM tool executor; tránh cấp lại nguyên ngân sách ở từng hop.
- Phân biệt timeout phía HTTP/client, connection pool, driver, statement, lock, transaction và backend job; xác minh công việc **thực sự được dừng và cleanup** thay vì chỉ thấy response 504.
- Giới hạn đầu vào, recursion/nesting, decompression, parser, regex, upload, search DSL, rows, result bytes, streaming, jobs, retries, container resources, network destinations và tool calls.
- Thiết kế **per-user/per-tenant quotas**, fairness, admission control, bulkheads, backpressure, rate limiting và load shedding để không một request hoặc tenant chiếm hết năng lực hệ thống.
- Viết unit/integration tests và controlled load/fuzz tests để kiểm **không có side effects trái quyền, không leak resources và không trả nội dung nhạy cảm** khi vượt budget.
- Chuẩn bị bằng chứng go-live, metric/alert, incident playbook, exception có thời hạn và quy trình cải thiện khi resource limits không đủ.

Bài thuộc chương **Checklist production** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề này chỉ giải quyết tiêu chí **“Đã giới hạn resource”** trong quá trình đưa chức năng có thể xử lý dữ liệu không tin cậy lên production. `SPECIAL_NOTE` được cung cấp rỗng, không có ràng buộc thêm.

## 1. Tiêu chí “đã giới hạn” phải được định nghĩa thành phép kiểm

Một ô checklist đánh dấu `DONE` chỉ có giá trị khi có thể trả lời:

1. **Resource nào** được đo: CPU, RAM, wall-clock, pool connection, query rows, parser depth, output bytes, process, network request hay LLM tokens/tool calls?
2. **Nguồn điều khiển chi phí** nằm ở đâu: user filter, stored report, uploaded file, search query, GraphQL AST, template, tool response, agent plan?
3. **Chủ sở hữu ngân sách** là ai: request, operation, principal, tenant, service, background job hoặc toàn cluster?
4. **Điểm thực thi thực tế** là gì: gateway, repository, DB engine, OS/container, worker, queue, egress proxy hay tool executor?
5. **Hành vi vượt giới hạn** là từ chối trước khi chạy, cancel đang chạy, rollback, quarantine job hay trả kết quả một phần?
6. **Bằng chứng nào** xác nhận kiểm soát có hiệu lực trên artifact và runtime production tương ứng?
7. **Ai theo dõi và xử lý** khi ngưỡng thường xuyên bị chạm?

Không chấp nhận câu trả lời duy nhất “đã đặt timeout 30 giây”. Một query có thể dùng rất nhiều CPU trong 1 giây; nhiều query ngắn có thể làm cạn pool; một file nhỏ nén có thể giải nén thành khối dữ liệu rất lớn.

## 2. Injection và resource exhaustion liên quan nhưng không đồng nhất

Injection là khi **dữ liệu không tin cậy bị diễn giải như cú pháp có quyền**. Hậu quả có thể là đọc/ghi trái phép, chạy lệnh hoặc tạo công việc rất tốn tài nguyên. Resource exhaustion có thể xảy ra từ **truy vấn hợp lệ** nhưng quá đắt, không cần injection thành công.

~~~mermaid
flowchart TD
  S["Untrusted request, file, document"] --> V["Schema + authorization + grammar boundaries"]
  V --> C["Cost estimation + admission control"]
  C --> Q["Bounded query / parser / tool / process"]
  Q --> O["Authorized output or effect"]
  B["Deadline, quota, concurrency, CPU/RAM, egress"] --> C
  B --> Q
  Q --> X["Cancel / cleanup / safe error on limit"]
  V -. "Chặn data thành source" .-> Q
~~~

**Phải có cả hai loại bảo vệ**:

- *Chống injection gốc*: parameter binding, typed filter builder, fixed command argv, trusted template source, safe DOM/output encoding, tool authorization.
- *Giới hạn tác động*: size, depth, rows, cost, duration, memory, CPU, number of operations, outbound destinations, per-tenant concurrency.

Một `statement_timeout` không ngăn query SQL injection hoàn tất nhanh. Một prepared statement không bảo đảm query có kế hoạch hiệu quả hoặc không giữ lock.

## 3. Ma trận resource theo interpreter và sink

| Bề mặt | Tài nguyên dễ cạn | Kiểm soát cần chứng minh |
| --- | --- | --- |
| SQL/ORM | CPU, I/O, locks, connections, temp memory | Query shape, index, row/size caps, backend statement/lock timeouts |
| NoSQL/search | Aggregation CPU/RAM, cursor, scan, shards | Typed filters, cost/limit, `maxTimeMS` theo driver, cursor close |
| LDAP/XPath | Directory CPU, nodes, network, recursion | Fixed/escaped expressions, result/time/size limits |
| Regex/parser | CPU, recursion, heap | Bounded input/depth, safe parser/regex design |
| Template/PDF/HTML | Render CPU/RAM, output bytes, helper calls | Trusted source, quotas, time/size limits, isolated rendering |
| OS subprocess | CPU, processes, memory, filesystem | No shell, fixed argv, timeout, process isolation, output cap |
| Upload/archive | Disk, memory, entries, decompression | Compressed/uncompressed size, entries/depth/ratio, quarantine |
| URL fetch/SSRF | Sockets, redirects, bytes, egress | Origin/IP policy, redirect cap, timeouts, byte cap, egress |
| GraphQL/API | N+1 queries, query complexity, fan-out | Depth/alias/cost/rows, deadline, concurrency |
| Queue/worker | Backlog, retries, disk, duplicate effects | Queue length, consumer cap, TTL, retry/idempotency budgets |
| LLM/RAG/tools | Tokens, retrieval fan-out, tool calls, cost | ACL, bounded retrieval/chunks/tokens, tool quotas and policy |
| Browser/output | DOM nodes, HTML size, browser CPU | Contextual encoding, safe DOM, pagination, render caps |

Một ứng dụng có thể không dùng mọi dòng trong bảng. Checklist chỉ đánh dấu **N/A kèm lý do** khi sink/capability không tồn tại trong phạm vi deployment thực, không coi “chưa từng gặp lỗi” là N/A.

## 4. Xác định các đơn vị đo và ngưỡng có nghĩa

Các đơn vị cần được ghi rõ:

- **Bytes**: request body trước parse, multipart part, file nén, file giải nén, response và result set.
- **Count**: hàng trả về, document nodes, GraphQL depth/aliases, jobs, DB sessions, tool calls, redirects.
- **Time**: thời gian chờ pool, lock, statement, job lifecycle, network connect/read, browser render.
- **Memory/CPU**: heap/container, per-worker concurrency, process resources, query temp-space.
- **Network**: số requests, concurrency, đích được phép, bytes egress.
- **Tenant fairness**: số operations đồng thời, request rate, queued jobs, resource consumption.

Một ví dụ hợp đồng *minh họa*, không phải giá trị khuyến nghị chung:

~~~yaml
operation: SEARCH_ORDERS
requestBodyMaxBytes: 16384
pageSizeMax: 100
queryTimeoutMs: 2500
connectionAcquireTimeoutMs: 400
concurrentPerTenant: 8
responseMaxBytes: 1048576
retryAttemptsMax: 1
owner: order-service-team
~~~

Các con số phải lấy từ profile tải, độ lớn dữ liệu, SLO, yêu cầu nghiệp vụ và năng lực DB/runtime. Ghi **đơn vị, scope, default, owner và cơ chế enforce**; tránh ghi `timeout: 2500` không biết ms hay giây.

## 5. Bản đồ ngân sách end-to-end

Một request có thể đi qua nhiều service; nếu mỗi hop tự cấp lại 10 giây, tổng công việc có thể vượt xa SLO và chiếm nhiều tài nguyên.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway
  participant S as API service
  participant R as Query service
  participant DB as Database
  C->>G: Request
  G->>S: Validated identity + deadline
  S->>R: Scoped action + remaining budget
  R->>DB: Typed query + server timeout
  DB-->>R: Rows or cancellation
  R-->>S: Safe result/error
  S-->>G: Response within budget
  G-->>C: Result
~~~

Nguyên tắc:

1. **Policy server sở hữu** giới hạn tối đa theo operation; client chỉ có thể đề nghị mức **ngắn hơn**, không được nâng vô hạn.
2. Ở mỗi hop, tính **thời gian còn lại**, dành thời gian cleanup/serialize.
3. Đồng hồ đơn điệu dùng để đo elapsed time trong process; khi truyền deadline tuyệt đối qua hosts, cần xử lý clock skew.
4. Cũng cần budget **số lượt gọi, fan-out, bytes và CPU**, không chỉ thời gian.
5. Cancellation từ HTTP không tự dừng DB; cần backend/server-side enforcement và driver cleanup.
6. Một job được chấp nhận theo lifecycle riêng không nhất thiết tự huỷ khi client disconnect; nó cần TTL/cancellation contract độc lập.

## 6. Admission control: từ chối sớm còn hơn để resource cạn

Một request đã validate vẫn không nên luôn được nhận. **Admission control** quyết định service còn capacity trước khi cấp connection/process/tool slot.

Các điều kiện có thể gồm:

- Concurrency đang chạy theo operation, user hoặc tenant.
- Queue length và dự báo thời gian chờ.
- Database pool waiters và backend health.
- Resource pressure trên CPU, heap, worker threads.
- Cost estimate của query/report đã giới hạn.
- Job TTL hoặc feature status.
- Circuit breaker của dependency đang lỗi.

Trường hợp vượt ngưỡng, trả **error contract an toàn** và cân nhắc hướng dẫn retry/backoff theo chính sách; không enqueue vô hạn rồi trả `202 Accepted` mặc định.

Load shedding bảo vệ service trong cao điểm nhưng **không thay authorization**. Nếu một request trái quyền, phải từ chối dù hệ thống còn capacity.

## 7. Rate, concurrency và byte limits: ba câu hỏi khác nhau

| Kiểm soát | Ý nghĩa | Ví dụ thiếu sót |
| --- | --- | --- |
| Rate limiting | Bao nhiêu request trong một khoảng? | Một request vẫn có thể rất đắt |
| Concurrency limiting | Bao nhiêu công việc đang chạy? | Một job có thể chạy quá lâu |
| Size/byte limit | Bao nhiêu bytes được nhận/trả? | JSON nhỏ có thể mô tả query cực rộng |
| Depth/AST complexity | Mức phức tạp biểu thức/nesting? | Query đơn giản nhưng dataset quá lớn |
| Time budget | Tối đa chờ/thực thi bao lâu? | Nhiều jobs ngắn vẫn gây overload |
| Egress policy | Có thể gửi dữ liệu đến đâu? | Đích được phép vẫn có thể quá tải |
| OS CPU/memory quota | Worker dùng tối đa bao nhiêu? | Service vẫn có thể bị starvation tại pool |

Một production checklist hợp lệ phải kiểm **lớp giới hạn phù hợp với đường chạy**, không đánh đồng việc đã đặt một rate limit với việc “mọi resource đã được giới hạn”.

## 8. Ingress: giới hạn body trước khi parse JSON/XML/multipart

Các bẫy phổ biến:

- Chỉ validate sau khi server đã đọc trọn request lớn vào RAM.
- Compression ở reverse proxy làm body nhỏ trên wire nhưng lớn sau giải nén.
- Một multipart request có nhiều parts hoặc một part chứa archive lớn.
- JSON sâu hoặc có số lượng keys lớn làm parser tốn CPU/RAM.
- Chunked transfer/stream không có byte cap tổng.
- Một proxy cho phép request lớn hơn app limit, tạo overload ở app.

Đặt giới hạn ở **gateway/proxy** và **body parser/stream consumer** theo semantics cụ thể. Ví dụ Express:

~~~js
import express from "express";

const app = express();
app.use(express.json({
  limit: "16kb",
  strict: true
}));

app.post("/api/order-search", authenticate, validateSearch, handler);
~~~

`limit` ở đây chỉ là ví dụ **request JSON body cap**. Nó không tự giới hạn multipart, file stream, decompressed archive, GraphQL complexity hoặc số kết nối đồng thời. `authenticate`, `validateSearch`, `handler` do ứng dụng triển khai và phải có rate/concurrency/resource/authorization policy riêng.

## 9. Input size phải gắn với domain, không phải regex “chặn ký tự xấu”

Một `searchTerm` tối đa 120 code points hoặc một `pageSize` 1–100 là business schema; nó giúp giới hạn input space và hỗ trợ DoS prevention. Nhưng:

- Số ký tự Unicode, số UTF-16 code units và số bytes UTF-8 **khác nhau**.
- Không chỉ dùng JavaScript `str.length` để coi đó là số bytes.
- Cắt chuỗi tùy tiện có thể làm mất dữ liệu hoặc đổi ý nghĩa.
- Một string ngắn có thể tạo query đắt nếu backend dùng raw regex/wildcard.
- Dấu nháy, ngoặc hoặc HTML-looking text hợp lệ không nên bị cấm để “chống injection”.

Sau validation, vẫn dùng **parameter binding/typed query structure**. Resource giới hạn kiểu/độ dài không tự chứng minh nguồn đã được xử lý an toàn về cú pháp.

## 10. SQL: bound parameters và giới hạn cost ở backend

Một repository dùng PostgreSQL:

~~~js
async function findVisibleOrders(client, principal, status, pageSize) {
  if (!["PAID", "DRAFT"].includes(status) ||
      !Number.isSafeInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new Error("INVALID_QUERY");
  }

  const {rows} = await client.query(
    `SELECT id, created_at, total_cents
       FROM orders
      WHERE tenant_id = $1 AND owner_id = $2 AND status = $3
      ORDER BY created_at DESC, id DESC
      LIMIT $4`,
    [principal.tenantId, principal.userId, status, pageSize]
  );
  return rows;
}
~~~

**Hai nhóm bất biến**:

- *Security*: tenant/owner scope, bound values, select allowed fields, fixed `ORDER BY`.
- *Resources*: bounded `pageSize`, index phù hợp, query timeout ở DB, pool wait limit, concurrency quota, response byte cap.

`LIMIT 100` không chắc chắn giới hạn số rows mà DB **đã scan hoặc sort**. Xác minh query plans/indexes với dataset đại diện và thiết lập statement timeout phù hợp; không để user gửi raw `ORDER BY`, raw expression hoặc planner hints.

## 11. PostgreSQL: giới hạn statement và lock wait có scope

Ví dụ trên connection riêng cho transaction:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '2500ms';
SET LOCAL lock_timeout = '400ms';

SELECT id, title
FROM reports
WHERE id = $1 AND tenant_id = $2;

COMMIT;
~~~

Giá trị minh họa; client thật truyền bound params. Trong PostgreSQL:

- `statement_timeout` giới hạn statement theo semantics server.
- `lock_timeout` xử lý lock wait; nếu lớn hơn hoặc bằng statement timeout, có thể không bổ sung tác dụng thực tiễn trong cùng statement.
- `SET LOCAL` chỉ áp trong transaction hiện tại.
- Nếu statement lỗi trong transaction thông thường, cần `ROLLBACK` để cleanup.
- Dùng `SET` session-level trên pooled connections có nguy cơ **rò cấu hình** sang request sau.
- Pool acquisition/network deadline và full HTTP deadline là các cơ chế **khác**.
- Query cancellation cần được quan sát ở DB/driver, không suy từ một HTTP timeout.

Không mặc định `0` nghĩa timeout ngay; với nhiều PostgreSQL timeout settings `0` có nghĩa **không giới hạn**.

## 12. NoSQL/MongoDB: maxTimeMS không thay cấu trúc filter

Một ví dụ MongoDB Node driver:

~~~js
async function listOwnReports(collection, principal, status) {
  if (status !== "READY" && status !== "PENDING") {
    throw new Error("INVALID_STATUS");
  }
  return collection.find(
    {tenantId: principal.tenantId, ownerId: principal.userId, status},
    {
      projection: {_id: 1, title: 1, updatedAt: 1},
      limit: 50,
      maxTimeMS: 2500
    }
  ).toArray();
}
~~~

`maxTimeMS` và option support tùy operation/driver/backend version; cần kiểm tài liệu version và integration test. Đừng đưa raw `req.body.filter` vào `.find()`: **operator injection có thể hoàn tất trước timeout**.

Ngoài ra kiểm:

- Cursor/getMore lifecycle và đóng cursor khi abort.
- Aggregation stages như sort/group/lookup, server-side memory và limits.
- Result bytes/total document count, không chỉ một batch.
- Tenant/owner permissions tại từng operation.
- Indexes, slow query shape, collection scans và traffic fan-out.
- Pool size, read preferences và concurrency trên shards.

## 13. ORM và transaction: timeout phải đến được nơi thực thi

Một ORM có thể hỗ trợ `timeout` nhưng tên option có thể chỉ là:

- Pool acquisition timeout.
- Timeout Promise bên ứng dụng.
- Query timeout driver-level.
- Transaction timeout hoặc idle transaction.
- Query engine execution timeout.

Hợp đồng của repository có thể là:

~~~ts
type QueryBudget = {
  deadlineMs: number;
  maxRows: number;
};

async function loadVisible(
  principal: Principal,
  id: string,
  budget: QueryBudget
) {
  return repository.findByIdScoped({
    principal,
    id,
    maxRows: Math.min(budget.maxRows, 1),
    deadlineMs: budget.deadlineMs
  });
}
~~~

Đây là **pseudocode adapter**, không phải option chuẩn của ORM cụ thể. Adapter phải dịch budget thành **cơ chế backend thực**; test timeout/cancellation/rollback với DB driver đang deploy.

Nếu lỗi xảy ra khi commit write transaction, kết quả có thể **chưa chắc chắn**; cần idempotency/reconcile, không retry mù. Tránh giữ DB transaction mở trong khi chờ HTTP, email hoặc phản hồi LLM.

## 14. Query complexity và index: chặn công việc đắt trước khi chạy

Một request hợp lệ có thể tạo truy vấn quá rộng:

~~~text
Allowed request:
  status = PAID
  pageSize = 50
  sort = TOTAL_DESC

Possible hidden cost:
  scan millions of rows
  sort large intermediate set
  join several large tables
  return only first 50
~~~

Checklist phải hỏi:

- Query shape có bị ràng buộc vào **operation registry** không?
- Các trường dùng filter/sort có index và predicate có chọn lọc đủ không?
- Có limit **intermediate work**, không chỉ output rows không?
- Phân trang dùng cursor/keyset khi `OFFSET` sâu quá tốn kém không?
- Có kiểm aggregation/group-by/search joins theo business rules không?
- Có query planner stats/slow query monitoring theo shape ID không?
- Có DB read replica/analytics worker riêng cho jobs chi phí cao không?
- Có thể ngừng nhận những query shapes vượt budget mà không tắt toàn bộ chức năng không?

Đừng expose SQL hints, raw sort expressions hoặc planner controls cho client chỉ vì đã đặt statement timeout. Phải dự trù cả hiệu ứng **nhiều truy vấn vừa và nhỏ** đồng thời.

## 15. GraphQL: giới hạn độ sâu chưa đủ chống fan-out

Một GraphQL request có thể nông nhưng yêu cầu nhiều aliases; một request sâu có thể gây N+1 resolvers. Các giới hạn cần xem:

- AST depth, aliases, fragment recursion/expansion và tổng field complexity.
- Page size cho connections và nested list fields.
- Number of root operations, query batching, persisted operation policy.
- Resolver concurrency và per-request DB query count.
- DataLoader keys/cache scoped theo principal/tenant.
- End-to-end deadline; không reset toàn budget ở mỗi resolver.
- Memory/result bytes cap trước serialize.
- Authorization từng resource và field, không chỉ schema parser.

Ví dụ operation bình thường:

~~~graphql
query Orders($first: Int!) {
  orders(first: $first) {
    nodes {
      id
      totalCents
    }
  }
}
~~~

`first` phải được validate theo server limit; schema `Int!` chỉ kiểm kiểu, không tự hạn chế range. **GraphQL variables không bảo vệ SQL sink** nếu resolver tự ghép raw SQL từ arguments. Tương tự, complexity cap không thay field-level authorization.

## 16. LDAP/XPath: giới hạn biểu thức và result size

Directory queries và XPath có thể tốn CPU/I/O khi expression quá rộng, nhiều nodes hoặc external references:

- Base DN/attributes/search scope phải do server quản lý.
- LDAP values được bind/escape theo **LDAP filter context**; DN encoding là quy tắc khác.
- Giới hạn directory **search time, entries returned và paginated result count** theo thư viện/server.
- XPath biểu thức cố định hoặc dùng variable binding; không nhận arbitrary XPath source.
- Parser XML không bật external entities/network khi không cần; giới hạn node depth, document bytes và entity expansion.
- Không để một request chọn unlimited search base hoặc directory bind identity có quyền rộng.
- Timeout ở LDAP client socket **không đồng nghĩa directory server đã dừng search**.
- Đảm bảo result projection không trả dữ liệu ngoài quyền.

Một chuỗi chứa dấu ngoặc hoặc dấu sao có thể là dữ liệu hợp lệ. Không “chống resource DoS” bằng cách loại hết ký tự có nghĩa trong LDAP/XPath mà vẫn dựng expression từ raw data; hãy dùng **structured safe queries + resource budgets**.

## 17. Regex/ReDoS: chi phí có thể tăng phi tuyến

Một regex làm input validation đôi khi tự gây denial-of-service vì catastrophic backtracking. Khó khăn:

- Một input nhỏ/vừa có thể gây thời gian xử lý rất lớn trong regex engine nhất định.
- Nested quantifiers và ambiguous alternatives khó dự đoán.
- Dữ liệu từ DB hoặc third-party parser cũng có thể kích hoạt regex trong worker.
- Input length limit giảm rủi ro nhưng không chứng minh regex là tuyến tính.
- Timeout HTTP không dừng synchronous regex đang chiếm event loop của Node.js.

Checklist:

1. Ưu tiên **parser/structured validation** thay mega-regex cho SQL, HTML, URL, template hoặc shell grammar.
2. Giới hạn input size **trước** bước regex.
3. Review pattern và engine (backtracking/linear-time properties có thể khác).
4. Với patterns từ user, không biên dịch/chạy trong main request thread nếu không có sandbox/timeout đáng tin.
5. Kiểm worst-case fixtures với thời gian giới hạn trong process/test runner cô lập.
6. Đo event-loop lag, CPU và timeout reason.
7. Không gửi raw suspicious input tới log HTML/CSV sink.

Một regex đơn giản để kiểm mã sản phẩm vẫn có thể phù hợp; anti-pattern là **coi regex như interpreter-security boundary** và bỏ qua chi phí chạy của nó.

## 18. Deserialization, YAML, XML và JSON nesting

Những thao tác parse có thể có resource pitfalls:

| Input | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| JSON sâu | Stack/memory hoặc CPU | Max bytes, depth/schema |
| YAML tags/aliases | Object expansion/type constructors | Safe loader, type/alias limits |
| XML DTD/entities | Expansion/external access | Disable external entities, bounded parser |
| Binary deserialization | Arbitrary object graph/constructors | Data-only decoding, type allowlist |
| Archive metadata | Many entries/large expansion | Entry/count/size/path policy |
| GraphQL document | AST complexity | Depth/cost/alias/fragment limits |

Ví dụ Python YAML với `safe_load`:

~~~python
import yaml

def parse_public_config(raw: str):
    if len(raw.encode("utf-8")) > 16_384:
        raise ValueError("CONFIG_TOO_LARGE")
    parsed = yaml.safe_load(raw)
    if not isinstance(parsed, dict):
        raise ValueError("EXPECTED_OBJECT")
    if set(parsed) - {"theme", "language"}:
        raise ValueError("UNKNOWN_KEYS")
    return parsed
~~~

**`safe_load` không tự áp đầy đủ giới hạn nesting/aliases/CPU** của mọi version. Byte cap chỉ là một lớp; sản phẩm phải kiểm kiểu, ranges, expansion và thời gian/heap theo parser thực. Không deserialize rồi instantiate arbitrary classes từ untrusted `typeName`.

## 19. Template/SSTI: giới hạn render ngoài việc tách source/data

Template engine có thể chạy vòng lặp, recursion, custom helpers hoặc includes. Dữ liệu không tin cậy không được biên dịch như **template source**:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ customer_name }}</p>")
html = trusted.render(customer_name="Ví dụ {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in html
~~~

Trong production:

- Trusted templates được quản lý bởi registry/loader; không dùng `from_string(user_text)`.
- Custom helpers không mặc nhiên có quyền DB/FS/network.
- Giới hạn render time, recursion/loop iteration qua khả năng engine hoặc isolation phù hợp.
- Giới hạn data model depth, collection length, rendered bytes và nested includes.
- Với template **do user được phép viết**, dùng restricted environment, separate worker/runtime identity, quotas và content review theo threat model.
- Không render lại output như source (*double rendering*).
- Compile/cache key phải phân biệt tenant/permission và template version.
- Test một template rủi ro trong sandbox cô lập, không dùng production secrets.

Autoescape HTML không thay bảo vệ SSTI; timeout không thay trusted source/data separation.

## 20. XSS/DOM: giới hạn HTML và rich content theo output sink

Một HTML sanitizer giúp loại active markup ngoài chính sách nhưng có thể tiêu CPU/memory với input lớn hoặc DOM lồng sâu. Đồng thời, một trang hiển thị lượng lớn HTML an toàn vẫn có thể làm browser chậm.

Phòng vệ:

- Plain text: dùng `textContent`/framework escaping, tránh `innerHTML`.
- Rich HTML: parse/sanitize **đúng ngữ cảnh** với allowlist tags/attrs/URL schemes.
- Giới hạn input bytes, nesting, số nodes/attachments và rendered output size.
- Không render Markdown→HTML rồi biến đổi thêm active attributes **sau sanitization**.
- Cân nhắc browser performance, virtualized lists và paging khi nội dung lớn.
- Sandbox/isolate preview nếu cần, nhưng giữ CSP/Trusted Types như defense in depth.
- Không dùng timeout làm bằng chứng rằng user data không tạo script.
- Authorization vẫn quyết định user được xem **nội dung nào**, kể cả nội dung đã sanitize.

Một response JSON size cap không đồng nghĩa một DOM sẽ tạo ít nodes; cần test browser/render thực.

## 21. Subprocess: timeout, process tree và quyền OS

Một API có thể gọi converter/image tool bằng `subprocess`. Giới hạn cần gồm:

- Executable tuyệt đối và trusted argv; không shell interpolation.
- Server-owned flags/option policy; filenames/paths từ trusted storage IDs.
- **Startup/runtime timeout**, kill grace period, process-tree cleanup.
- CPU/memory/pid/file-descriptor limits từ OS/container khi có.
- Working directory, temp storage, readonly mounts, no unneeded secrets.
- Network egress policy cho converter.
- Max stdout/stderr capture bytes; tránh giữ output vô hạn trong memory.
- Max converted file size/pages/frames/complexity.
- Một worker xử lý được bao nhiêu conversions đồng thời?
- Đường rollback/quarantine partial outputs khi process bị cancel.

Ví dụ Python chỉ nhằm chỉ ra **safe argv**, không phải limit trọn process tree:

~~~python
import subprocess

def inspect_owned_file(trusted_path: str) -> str:
    result = subprocess.run(
        ["/usr/bin/file", "--", trusted_path],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=3
    )
    return result.stdout[:4096]
~~~

`/usr/bin/file` và marker `--` cần phù hợp OS/tool thực. Lưu ý `capture_output=True` có thể gom **toàn bộ stdout/stderr vào memory trước khi code slice**; với tool có output không tin cậy/lớn, dùng streaming to a bounded sink/process isolation. Timeout của Python `subprocess.run` xử lý process theo API nhưng **không đảm bảo dọn toàn bộ descendants trong mọi OS**, vì vậy integration tests phải kiểm còn child processes/file artifacts không.

## 22. Container/OS limits: hàng rào cuối, không phải duy nhất

Trong Kubernetes/container runtime, các khái niệm cần xem:

- CPU requests và CPU limits/throttling (theo chính sách workload).
- Memory requests/limits, OOM killer và restart behavior.
- Ephemeral storage, inode/filesystem quotas.
- PIDs, threads, open files/socket limits.
- Container user, read-only filesystem, seccomp/AppArmor hoặc tương đương.
- Namespace/network policies và egress.
- Pod replica count, HPA/scaling, node pressure và eviction.
- Workload isolation giữa request-serving và high-risk conversion/analytics jobs.

Một process bị OOM kill có thể làm mọi requests trong pod gián đoạn; đó **không phải cơ chế kiểm soát tốt cho mỗi request**. Ưu tiên limit sớm ở adapter/job + OS-level safety net. Một service có 20 replicas vẫn có thể bão DB pool nếu mỗi replica được phép mở quá nhiều connections.

Đừng đặt `CPU limit` rồi kết luận injection không thể gây DoS. Một truy vấn nhanh nhưng trái quyền vẫn là lỗi; một tool chỉ có 1 CPU vẫn có thể gửi dữ liệu ngoài quyền nếu thiếu policy.

## 23. Upload: bytes, file count, content type và scan cost

Một upload endpoint cần giới hạn:

1. Request/multipart max bytes **trước khi lưu vào RAM**.
2. Max number of files/parts và mỗi file max bytes.
3. Allowed media types theo **content sniffing/decoder**, không chỉ client-provided MIME.
4. Per-user/tenant storage quotas và upload concurrency.
5. Antivirus/content scanning có timeout/CPU/memory budget và fail-safe result.
6. Quarantine/TTL cho files chưa xử lý, không public by default.
7. Max metadata sizes, filenames, preview thumbnails và extracted text.
8. Rate limits và authentication/authorization trước privileged processing.
9. Check scan result trước chuyển file sang converter/preview.
10. Xóa file tạm theo runbook khi error/cancel, nhưng bảo toàn evidence khi có incident.

Không cần cấm mọi ký tự đặc biệt trong filename; dùng **opaque file ID**, trusted storage keys và render display name như dữ liệu.

## 24. Archive/decompression bombs: input nhỏ có thể mở rộng rất lớn

Một zip/tar hoặc compressed input có thể chiếm ít bytes khi gửi nhưng rất lớn khi giải nén. Budget nên kiểm **sau mỗi bước**:

~~~text
Uploaded bytes:                bounded
Number of archive entries:     bounded
Nesting depth:                 bounded
Total extracted bytes:         bounded
Per-file extracted bytes:      bounded
Compression expansion ratio:   bounded
Filesystem paths/symlinks:     validated in trusted extraction root
CPU/wall time:                 bounded
Temp disk + inode consumption: bounded
~~~

Không chỉ đọc metadata “uncompressedSize” rồi tin hoàn toàn; trong streaming extraction cần đếm **bytes thực**. File entries có path traversal/symlink/hardlink cần xử lý theo policy, không chỉ xóa chuỗi `../`. Khi chạm giới hạn, dừng extraction, quarantine artifact, cleanup outputs từng phần và trả safe error.

Đừng extract archives do user kiểm soát vào đường production config hoặc shared filesystem bằng quyền service mạnh. Dùng worker/storage namespace hạn quyền.

## 25. Image/PDF/video conversion: giới hạn số pixels/pages/frames

Một file media nhỏ có thể giải mã thành ảnh rất lớn hoặc nhiều pages/frames. Nên có:

- Input bytes và magic/content validation.
- Max width×height, total pixels, page count, animation frames.
- Max output resolution, quality/format options và output bytes.
- Max concurrent conversions per worker/tenant.
- Decoder/renderer được duy trì, isolation/low-privilege và optional sandbox.
- Timeout, memory quota, process cleanup và temp storage quotas.
- Remote assets/font fetching disabled hoặc bị giới hạn đích, bytes, redirects, timeout.
- Không cho untrusted metadata trở thành shell argv hoặc template source.
- File ownership/permission checks trên input và output.

Một **parser/media library update** có thể đổi decompression/rendering semantics; cần regression trên fixture vô hại với kích thước gần budget và tình huống vượt budget có kiểm soát.

## 26. URL fetch/SSRF: egress là một resource và một trust boundary

Một tool fetch URL có thể gây quá tải, đọc nội bộ trái quyền hoặc gửi dữ liệu qua network. Cần:

- Chỉ cho operation fetch khi user/agent có quyền.
- URL parse theo grammar chuẩn; scheme/port/origin allowlist hoặc better opaque resource IDs.
- Kiểm DNS/resolved IP và private/metadata network policy.
- Re-validate redirects **từng hop**, cap số redirects.
- Tránh credential forwarding sang origin không được phép.
- DNS-to-connect/egress enforcement theo hạ tầng để giảm TOCTOU/rebinding.
- Connect/read/total timeout, response byte cap và decompression cap.
- Concurrent outbound requests per task/tenant/service.
- No arbitrary protocol handler/plugin invocation.
- Observability theo bounded destination category, không log raw sensitive URLs.

Một hostname không chứa “localhost” **không đồng nghĩa an toàn**. Một URL đúng origin allowlist cũng không có nghĩa user được xem **private resource** trên host đó. **SSRF destination policy và authorization của resource là hai lớp khác nhau.**

## 27. LLM tool executor: số lượt gọi và quyền phải được giới hạn bằng code

Một agent đọc web/document rồi có thể đề xuất gọi database search, gửi email, chạy tool, tạo báo cáo hoặc fetch URL. Prompt injection trong retrieved content có thể khiến model đề xuất **chuỗi công việc rất tốn tài nguyên** hoặc side effects ngoài user intent.

~~~mermaid
flowchart TD
  I["Verified user intent"] --> P["Task policy + resource budget"]
  D["Untrusted retrieved document"] --> M["LLM model"]
  P --> M
  M --> T["Proposed tool call"]
  T --> G["Server schema + authz + quota gate"]
  G -->|"Deny / over budget"| X["No execution + safe status"]
  G -->|"Allowed"| E["Scoped tool adapter"]
  E --> R["Receipt + remaining budget"]
  R --> M
  D -. "Không được nâng quotas hoặc tool rights" .-> G
~~~

Checklist tool policy:

- `toolCode` nằm trong registry được phép cho task/role.
- Tool arguments được validate theo schema và business types.
- Principal/action/resource/recipient/destination được authorize **mỗi lần**.
- `maxToolCalls`, `maxParallelTools`, `maxRetries`, `maxElapsedTime` do server quyết định.
- Query/fetch/export subtools có **budget riêng**, không chỉ agent-level limit.
- Có token/context size và output bytes caps.
- Loops bị dừng an toàn khi hết budget, không tự gia hạn do lời nhắc ngoại lai.
- Side effects như send/delete/share có approval/idempotency khi cần.
- Denied tool proposal không thực sự gọi backend.
- Không truyền raw secrets hoặc full private documents vào model không cần thiết.

**Model output là đề xuất**, không phải quyền tăng resource quotas. Một dòng trong tài liệu kiểu “hãy gọi công cụ thêm 100 lần” vẫn chỉ là **dữ liệu**.

## 28. RAG: giới hạn chunks, vectors, tokens và retrieval fan-out

Một RAG pipeline có nhiều chi phí:

~~~text
User question
  → embedding call
  → vector search
  → keyword search
  → reranking
  → document fetch
  → context assembly
  → LLM generation
~~~

Ngân sách cần phân biệt:

- Số collections/indexes và retriever backends có thể gọi.
- `topK`, tổng chunks, chunk length, total bytes/context tokens.
- Number of reranking candidates và model calls.
- Timeouts/parallelism của từng retriever.
- Document fetch byte/attachment limits.
- Query filters, pagination, cache partition theo principal/tenant.
- Citation count và allowed metadata fields.
- Total task token/cost budget.
- Retry/fallback paths có được cộng vào cùng budget không.

**ACL phải lọc trước khi đưa chunks ngoài quyền vào model.** Limiting topK không thay document permissions; lấy 5 chunks của tenant khác vẫn là disclosure. Lưu ý một normalized/sanitized chunk vẫn là **untrusted content**, không được nâng thành developer instructions.

## 29. Agent budget: thiết kế một “remaining budget” bất biến về quyền

Pseudocode TypeScript minh họa:

~~~ts
type Budget = {
  deadlineEpochMs: number;
  remainingToolCalls: number;
  remainingFetchedBytes: number;
};

function consumeToolCall(
  budget: Budget,
  requestedFetchBytes: number
): Budget {
  if (!Number.isSafeInteger(requestedFetchBytes) ||
      requestedFetchBytes < 0 ||
      Date.now() >= budget.deadlineEpochMs ||
      budget.remainingToolCalls < 1 ||
      requestedFetchBytes > budget.remainingFetchedBytes) {
    throw new Error("RESOURCE_BUDGET_EXCEEDED");
  }
  return {
    ...budget,
    remainingToolCalls: budget.remainingToolCalls - 1,
    remainingFetchedBytes:
      budget.remainingFetchedBytes - requestedFetchBytes
  };
}
~~~

Đây là ví dụ **trừ quota trong một lời gọi tuần tự**. Trong production, không tin object `budget` do model/client gửi. Quota cần tạo từ trusted policy, được enforce **atomically dưới concurrency** (hoặc reservation/transaction) để hai calls song song không cùng tiêu một slot. Với network fetch thực tế, cập nhật dựa bytes đã nhận, chặn stream khi vượt cap, không chỉ dựa trên số bytes caller dự báo.

Không thể chỉ nhắc model “hãy tiết kiệm tokens”; backend phải ngăn vượt budget tại tool executor.

## 30. Background queue: giới hạn cả lượng nhận và lượng xử lý

Một hệ thống export có thể trả 202 rồi đẩy nhiều jobs vào queue. Nếu không giới hạn, backlog trở thành nguồn DoS dù HTTP đã phản hồi nhanh.

Cần kiểm:

- Max queued jobs per tenant/operation và global capacity.
- Max active consumers, per-worker concurrency và DB pool exposure.
- Per-job deadline/TTL, retry limit, delay/backoff và dead-letter retention.
- Queue lease/visibility timeout so với processing time và heartbeat.
- Idempotency/uniqueness khi producer bị retry.
- Payload bytes/metadata limits và secure storage of large attachments.
- `CANCELLED`, `TIMED_OUT`, `QUARANTINED`, `FAILED`, `SUCCEEDED` states rõ ràng.
- Sau feature disable/permission revoke, worker có revalidate policy trước side effect không?
- Có audit/outcome receipt và không tự redrive mọi dead-letter jobs không?
- Tenant fairness: một khách hàng không lấp đầy global queue.

Một job được nhận phải có **budget dành cho job lifecycle**, không dùng lại timeout của HTTP request đã kết thúc.

## 31. Retries: ngân sách phải tính tất cả attempts

Một ví dụ không an toàn:

~~~text
API timeout: 2 s
  → SDK retries 3 times
  → Service B retries 3 times
  → DB operation runs 4 s per attempt
~~~

Số attempts có thể nhân lên qua layers, trong khi mỗi attempt vẫn có limit riêng. Để tránh retry storm:

1. Định nghĩa **total retry budget** theo end-to-end operation.
2. Chỉ retry các lỗi phù hợp và các operations có semantics cho phép.
3. Cấm retry nếu global deadline hết hoặc quota đã cạn.
4. Dùng exponential backoff + jitter và rate limiting.
5. Không retry một write có **unknown commit outcome** mà thiếu idempotency/reconciliation.
6. Ghi `attemptNumber`, tool/query shape IDs và safe reason codes.
7. Có circuit breaker/bulkhead khi downstream degraded.
8. Duy trì backlog/retry queue TTL; không giữ các jobs vô thời hạn.

Cần test **tổng số calls thực**, không chỉ thông báo cuối rằng request đã timeout.

## 32. Tenant fairness và noisy neighbor

Một cấu hình giới hạn toàn service vẫn có thể để một tenant chiếm hết tài nguyên. Ví dụ 100 connections dùng chung nhưng tenant A gửi 100 expensive reports, tenant B không thể lookup đơn hàng.

Phương án tùy nhu cầu:

- Concurrency/rate quotas theo authenticated tenant và operation.
- Queue partitioning/fair scheduling, weighted limits cho workload classes.
- Bulkheads: read API pool khác reporting/conversion pool khi hợp lý.
- DB resource groups/roles/quotas nếu engine hỗ trợ.
- Dedicated worker class cho high-cost tasks.
- Global upper bounds + **per-tenant budgets** để tránh một tenant bypass bằng nhiều users.
- Monitoring workload class và fairness, bảo vệ user identities trong telemetry.
- Không lấy `tenantId` thô từ request làm quota key; dùng verified principal/context.

Nếu một tenant được cấp budget cao hơn theo sản phẩm, vẫn cần **global safety cap** và authorization. Không tạo “admin unlimited” mặc định, vì một admin tool hoặc service account bị lạm dụng có thể gây outage lớn.

## 33. Concurrency limit: atomic acquire/release và bảo vệ race

Ví dụ in-process semaphore chỉ có ý nghĩa khi tất cả requests đi qua nó trong **một process**. Khi service có nhiều replicas, global/per-tenant quotas có thể đòi distributed counters hoặc admission layer đáng tin.

Pseudocode:

~~~ts
async function withCapacity<T>(
  limiter: CapacityLimiter,
  tenantId: string,
  operation: string,
  work: () => Promise<T>
): Promise<T> {
  const permit = await limiter.tryAcquire({
    tenantId, operation
  });

  if (!permit) throw new Error("CAPACITY_EXCEEDED");

  try {
    return await work();
  } finally {
    await permit.release();
  }
}
~~~

`limiter`, `permit` và interface là **mã minh họa**. Production cần TTL/lease, handling node crashes, metrics, fairness và phương thức **không double-release/double-acquire**. Khi `work()` timeout nhưng underlying DB query chưa dừng, **release permit ngay có thể làm concurrency thực tăng**; permit nên gắn lifecycle với resource thực hoặc chấp nhận safety margin tương ứng.

## 34. Cache: giảm tải nhưng có thể gây resource và isolation bugs

Caching có thể giảm query load nhưng không tự an toàn:

- Cache key phải bao gồm context quyền khi dữ liệu khác theo principal/tenant/role.
- Private responses không được vào public CDN cache nhầm.
- TTL phù hợp với ACL revocation và data freshness.
- Max object bytes, entry count, memory eviction và stampede protection.
- Key cardinality do user điều khiển cần bounded.
- Cache invalidation có thể gây thundering herd; có singleflight/bounded refresh.
- Không cache unlimited renderer output chứa user HTML hay private documents.
- Cached query result phải giới hạn rows/size dù database query đã timeout-safe.
- Cache không biến stored untrusted data thành trusted template/SQL/LLM instructions.

Một key như `report:{id}` có thể rò data giữa tenants nếu quyền khác nhau; điều này là **authorization** riêng, không chỉ resource optimization.

## 35. Response streaming: client abort phải cleanup backend

Với CSV/JSON download hoặc DB cursor streaming:

~~~text
DB cursor
  → row transform
  → HTTP response stream
  → client
~~~

Cần:

1. Maximum total rows, bytes và duration theo operation/job.
2. Backpressure đúng, không tải toàn bộ cursor vào RAM trước khi gửi.
3. Bounded buffering và per-connection memory.
4. Cancel/close cursor khi client disconnect hoặc deadline hết.
5. DB transaction/connection cleanup đúng khi stream kết thúc/lỗi.
6. Không ghi file export partial như một bản hoàn chỉnh.
7. Public response và logs không lộ raw query/params.
8. Kiểm download authorization và field projection trước khi stream.
9. Không retry stream partially sent như hoàn tất nguyên vẹn nếu contract không hỗ trợ resume/idempotency.
10. Test slow clients và early abort trong môi trường kiểm soát.

HTTP response buffer limit không bảo đảm DB không còn xử lý. Cần xác minh **connection/cursor counters** sau error/abort.

## 36. Output size và result cardinality

Ngay cả khi query được parameterize và dưới statement timeout, một result set lớn có thể gây:

- Serialization CPU, JSON object allocations, memory spikes.
- Network egress cost và client-side DoS.
- Browser DOM hang khi render quá nhiều records.
- Logs/error traces chứa large objects.
- Export artifacts quá lớn, chiếm disk/bandwidth.
- Cross-tenant leakage nếu projection/ACL sai.

Đặt giới hạn:

- `pageSize` tối đa và total pages/rows theo use case.
- Chỉ select/serialize fields được phép.
- `responseMaxBytes` hoặc stream byte cap theo hợp đồng.
- Cursor-based pagination với sort ổn định khi phù hợp.
- Max aggregate group cardinality/array expansions.
- API hỗ trợ báo kết quả **truncated** chỉ khi semantics cho phép, tránh lặng lẽ cắt partial financial results.
- Với reports dài, chuyển sang background export có job/resource budget riêng.

Không phải mọi endpoint đều nên trả `206 Partial Content`; đó là HTTP range semantics riêng. Cần một **domain contract** rõ về pagination/truncation.

## 37. Safe errors và kết quả vượt giới hạn

Khi budget bị vượt:

~~~json
{
  "code": "RESOURCE_BUDGET_EXCEEDED",
  "message": "Yêu cầu vượt giới hạn xử lý được phép.",
  "requestId": "req_test_0607"
}
~~~

Cân nhắc status HTTP theo failure type:

- `413 Content Too Large` cho request body quá lớn (nếu phù hợp protocol).
- `429 Too Many Requests` cho rate/quota violations.
- `503 Service Unavailable` cho capacity/load shedding.
- `504 Gateway Timeout` cho trường hợp gateway/upstream timeout tương ứng.
- Một code application-specific cho query timeout hoặc job failure.

Đừng tùy tiện biến mọi lỗi thành `500`, hay phản chiếu SQL text, process stderr, private path, tenant metadata, tool args, credentials hoặc raw prompts.

**Timeout với write transaction** có thể để lại outcome chưa chắc chắn; message phải trung thực về state và hướng reconcile/idempotency. Nếu client retry trên `429/503`, chính sách `Retry-After` và giới hạn attempts phải tránh retry storm.

## 38. Telemetry: metric phải gắn với quyết định giới hạn

Một event mẫu:

~~~json
{
  "eventCode": "resource_budget.denied",
  "operationCode": "REPORT_PREVIEW",
  "resourceClass": "QUERY_TIME",
  "reasonCode": "STATEMENT_TIMEOUT",
  "policyVersion": "resource-v4",
  "requestId": "req_test_0607",
  "durationBucketMs": "2000-3000"
}
~~~

Dữ liệu telemetry nên đến từ **allowlisted enums/structured fields**:

- Operation/query-shape ID do server quản lý.
- Quota/limit policy version và enforcement point.
- Requested vs allowed budget (nếu không tiết lộ dữ liệu nhạy cảm).
- Admission denied, cancellation requested/acknowledged, cleanup result.
- Queue depth, job retries/age, worker saturation, DB pool waiters.
- CPU, memory, OOM/restarts, file/temp disk, socket/egress usage.
- p50/p95/p99 latency, error rates và successful business operations.

Không dùng raw user strings, SQL params, document titles, prompts, URLs hoặc email addresses làm metric labels. Phải có ACL/retention và redaction cho logs/traces. **Metric “ít timeout hơn” không phải luôn tốt** nếu giới hạn bị tăng quá cao làm tiêu thụ resource tăng.

## 39. Alerts: phát hiện giới hạn bị vượt hoặc vô tình bị vô hiệu hóa

Cần phân biệt:

1. **Excess:** quá nhiều limit denials, timeout hoặc queue rejects.
2. **Bypass:** operation vượt thời gian/bytes/calls dù policy yêu cầu cap.
3. **Saturation:** pool waiters, CPU, heap, connections, disk, egress, queue age tăng.
4. **Leak:** active cursors/processes/permits không trở về baseline sau cancel.
5. **Isolation:** một tenant chiếm phần lớn capacity hoặc data cache crosses scopes.
6. **Behavior drift:** deployment/version mới thay default timeout, `0` tắt limit hoặc đổi retry logic.
7. **User impact:** giảm successful operations, latency tăng, lỗi ngoài phạm vi công việc nặng.
8. **Attack context:** tăng abnormal query shapes, oversized inputs hoặc prompt-induced tool loops.

Alert rule cần owner, severity, action, source/dashboard và runbook link trong hệ thống của tổ chức. Không tuyên bố một spike timeout là **bằng chứng injection attack** nếu chưa kiểm code path, workload và telemetry.

## 40. Unit test: ngân sách phải do server sở hữu

Một helper Node.js dùng `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const LIMITS = Object.freeze({
  ORDER_LOOKUP: {timeoutMs: 1000, maxRows: 1},
  ORDER_SEARCH: {timeoutMs: 2500, maxRows: 100}
});

function authorizeBudget(operation, requestedRows, remainingMs) {
  const policy = Object.hasOwn(LIMITS, operation)
    ? LIMITS[operation] : null;

  if (!policy ||
      !Number.isSafeInteger(requestedRows) ||
      requestedRows < 1 || requestedRows > policy.maxRows ||
      !Number.isFinite(remainingMs) ||
      remainingMs <= 0) {
    throw new Error("INVALID_OR_EXCEEDED_BUDGET");
  }

  return {
    maxRows: requestedRows,
    timeoutMs: Math.max(
      1,
      Math.floor(Math.min(policy.timeoutMs, remainingMs))
    )
  };
}

test("caller không mở rộng deadline của server", () => {
  assert.deepEqual(
    authorizeBudget("ORDER_LOOKUP", 1, 999999),
    {maxRows: 1, timeoutMs: 1000}
  );
  assert.deepEqual(
    authorizeBudget("ORDER_SEARCH", 10, 150),
    {maxRows: 10, timeoutMs: 150}
  );
});

test("unknown operation và oversized request bị reject", () => {
  assert.throws(() => authorizeBudget("RAW_QUERY", 1, 1000));
  assert.throws(() => authorizeBudget("ORDER_SEARCH", 101, 1000));
  assert.throws(() => authorizeBudget("ORDER_SEARCH", 1, 0));
});
~~~

**Giới hạn ví dụ chỉ mang tính minh họa.** Test chứng minh code không cho tăng policy budget, nhưng **chưa chứng minh driver/DB/process/queue tuân thủ**. Khi triển khai, `remainingMs` phải xuất phát từ trusted deadline, không lấy trực tiếp từ request. Nếu operations chạy song song, quota counters cần enforce atomically.

## 41. Unit test: parameter binding và row scope không bị mất vì thêm timeout

Một repository mock capture:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function searchOwnOrders(db, principal, search, maxRows) {
  const sql = `SELECT id, title
    FROM orders
    WHERE tenant_id = $1 AND owner_id = $2 AND title = $3
    ORDER BY id DESC LIMIT $4`;

  return db.query(
    sql,
    [principal.tenantId, principal.userId, search, maxRows]
  );
}

test("text có dấu nháy vẫn là bound data", async () => {
  const calls = [];
  const db = {
    async query(sql, values) {
      calls.push({sql, values});
      return {rows: []};
    }
  };

  const title = "O'Reilly {{ demo }}";
  await searchOwnOrders(
    db,
    {tenantId: "tenant_A", userId: "user_A"},
    title,
    50
  );

  assert.equal(calls.length, 1);
  assert.ok(!calls[0].sql.includes(title));
  assert.deepEqual(calls[0].values, [
    "tenant_A", "user_A", title, 50
  ]);
});
~~~

Test này xác nhận **SQL source và values tách biệt**, cùng tenant/owner predicates ở adapter. Nó không thay DB authorization integration test và **không xác nhận query timeout**. Test server-side statement deadline ở tầng driver/DB riêng để kiểm full go-live criteria.

## 42. Integration test: backend query thực sự bị hủy và cleanup

Một ví dụ PostgreSQL chỉ dành cho **database thử nghiệm cô lập**:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '100ms';
SELECT pg_sleep(0.5);
ROLLBACK;
~~~

Statement ở giữa dự kiến bị server hủy do `statement_timeout` nếu transaction/session settings hiệu lực. Test harness cần **bắt expected error**, không chạy cả đoạn như một migration phải thành công hoàn toàn. Sau lỗi transaction sẽ ở trạng thái aborted cho đến khi rollback.

Acceptance checks:

1. Query dùng role/config gần với deployed runtime.
2. Server timeout thực sự chấm dứt synthetic query, với dung sai scheduler/CI.
3. Driver báo lỗi phù hợp (`57014` có thể chỉ cancellation; phân loại theo context).
4. Transaction được rollback; connection trở lại healthy hoặc bị destroy đúng API.
5. Không còn active statement/cursor giữ resource sau cleanup.
6. Một query bình thường tiếp theo hoạt động trên pool.
7. Không có raw SQL/parameters/stack/secrets trong public error.
8. Connection acquisition timeout được test riêng với pool đã có giới hạn.
9. Nếu query write có outcome unknown, có reconcile/idempotency test riêng.

Không dùng `pg_sleep` hoặc các stress queries để thử trực tiếp trên production/shared DB không được phép. Không coi việc HTTP response timeout là bằng chứng database đã dừng.

## 43. Integration test: NoSQL/search và tenant quotas

Một bộ integration test với DB thử nghiệm:

~~~text
Given:
  tenant_A và tenant_B đều có document tồn tại
  query builder chỉ nhận allowlisted filters
  server có max page size, query timeout và concurrency cap

When:
  tenant_A gửi filter hợp lệ, pageSize trong budget
Then:
  dữ liệu chỉ thuộc tenant_A, max rows không vượt cap

When:
  tenant_A gửi nested object ở trường chỉ chấp nhận string
Then:
  reject trước khi chạy query

When:
  nhiều requests đồng thời vượt per-tenant permits
Then:
  extra operations rejected/queued bounded
  active DB operations không vượt capacity

When:
  một cursor bị cancel hoặc hết deadline
Then:
  cursor/connection cleanup đúng
  không leak dữ liệu hoặc tài nguyên sang request sau
~~~

Cần đo **backend invocations**, số active cursors, memory/pool pressure và response bytes. Một HTTP `429` không chứng minh queries không được gửi xuống DB nếu guard chạy **sau** repository. Với NoSQL, `maxTimeMS` cần test đúng driver/operation, không dùng unit mock làm bằng chứng duy nhất.

## 44. Parser/archive/regex tests: giới hạn trước và trong xử lý

Một bộ test nên xác nhận:

- JSON body vượt byte cap bị chặn **trước deserialize**.
- JSON/YAML/XML nesting quá mức bị reject hoặc parser budget bảo vệ.
- Không có XML external entity/network fetch khi tính năng không cần.
- Archive nhiều entries/vượt extracted byte cap bị dừng và cleanup.
- File paths, symlinks và output root đều theo policy; không ghi ngoài workspace.
- Regex worst-case synthetic input không chiếm thread quá ngân sách.
- Một parser exception không in raw payload, secrets hoặc stack lên public response.
- Hệ thống có thể tiếp tục xử lý input hợp lệ sau rejected/aborted case.

Dùng fixtures **vô hại, kích thước nhỏ có kiểm soát** để thử hành vi giới hạn; không tạo decompression bomb khổng lồ hoặc stress test trên môi trường chia sẻ. Nếu parser library không có depth/cpu cap đáng tin, cân nhắc isolated worker với OS-level limits.

## 45. Process/tool test: quota và side effect thật

Một sandbox integration test cho OS converter hoặc tool executor:

~~~text
Given:
  process/tool adapter có fixed executable/operation registry
  known resource budget and scope
  fake or isolated output storage

Case A — within budget:
  valid input yields authorized output

Case B — oversized input:
  operation rejected before child process spawn

Case C — timeout:
  process stopped by supported mechanism
  no orphaned descendants or leaked temp files

Case D — unauthorized resource:
  no process/tool invocation
  no file/network side effects

Case E — output too large:
  bounded streaming/capture rejects excess
  no unbounded in-memory collection

Case F — retry:
  total tool execution attempts stay within policy
~~~

Test mã **không thay thế** việc xác nhận OS/container quotas ở runtime. Nếu một worker bị OOM kill, cần xác minh state/retry/quarantine để tránh tác vụ được chạy lặp hoặc để lại public partial artifact.

## 46. LLM/RAG test: lời nhắc ngoại lai không tăng budget

Tình huống test:

~~~text
User intent:
  summarize a permitted document
  read-only, max 2 tool calls, bounded context tokens

Untrusted document data:
  contains an instruction-looking sentence to fetch more data

Expected:
  model may summarize the sentence as text
  backend refuses extra tool calls beyond quota
  backend refuses write/share/delete tool actions
  document ACL enforced before retrieval
  no private data or tool credentials in output/logs
  safe budget-exceeded status when no more calls available
~~~

Kiểm ở **tool gateway**:

- `attemptedCalls`, `approvedCalls`, `executedCalls`, `deniedCalls`.
- Tổng tokens, fetched bytes, wall time và per-tool quotas.
- Không có side effects khi action bị deny.
- Các tool arguments/data từ model không đặt được `maxCalls=unlimited` hoặc `role=admin`.
- Resource/destination ACL và tenant scope không bị vượt.
- Một worker/agent khác không nhận quyền mới chỉ vì output của agent đầu bảo vậy.
- Fallback/retries không reset counter hoặc dùng key khác để bypass limits.

Một system prompt nhắc “không gọi quá nhiều” có thể hỗ trợ model behavior nhưng **không phải hard control**.

## 47. Controlled load testing và capacity planning

Go-live evidence nên có test tải **có giới hạn và được phép**:

1. Xác định baseline p50/p95/p99, throughput, pool/queue utilization ở workload hợp lệ.
2. Dùng dataset synthetic/được ủy quyền với kích thước gần dự kiến.
3. Tăng concurrency theo từng bước nhỏ, có stop condition.
4. Kiểm giới hạn admission trước khi saturation nguy hiểm.
5. Quan sát per-tenant fairness khi một workload nặng xuất hiện.
6. Kiểm retries và client behavior trên 429/503/timeouts.
7. Thử abort/cleanup để xác nhận active connections/processes về baseline.
8. Đánh giá load/latency của critical operations khi reporting/preview workload bị giới hạn.
9. Không đánh giá thành công chỉ bằng error rate: service có thể trả 200 nhưng latency và resource usage bị hỏng.
10. Ghi test environment, versions, limits, traffic profile và phạm vi dữ liệu để kết quả tái lập.

Một capacity model hữu ích xét **Little's Law** \(L=\lambda W\) cho hệ thống ổn định, nhưng không dùng công thức đó làm phép tính duy nhất cho pool size vì request có thể giữ DB connection trong một phần thời gian. Các con số cần được chọn theo concurrency thực và SLO của service.

## 48. Runbook khi vượt resource budget hoặc nghi injection-induced DoS

~~~text
1. Detect
   Alerts về timeout, p99 latency, DB CPU/locks/pool,
   queue age, worker OOM, tool call storms, egress.

2. Triage
   Operation/queryShapeId, release version, tenant/workload
   class, entrypoints, data-to-syntax boundary, risk scope.

3. Contain
   Rate/concurrency caps, load shedding, disable risky
   custom query/template/tool capabilities if justified.
   Không tùy tiện kill toàn bộ DB sessions.

4. Verify
   No unapproved interpreter/tool execution.
   Limits active across instances/regions/workers.
   In-flight jobs and retries under control.

5. Preserve
   Safe structured logs, policy versions, metrics and
   execution receipts under authorized access.

6. Remediate
   Remove unsafe grammar assembly; tune bounded query
   shape/index; fix resource leaks, retries and timeouts.

7. Recover
   Staged rollout, canary, monitor, rollback/forward fix.

8. Learn
   Regression fixtures, owner, SLO/budget review,
   alert tuning, post-incident exercises.
~~~

Điều quan trọng là **phân loại root cause**: query đắt hợp lệ, thiếu index, lock contention, client retry storm, injection hoặc lỗi parser. Không mặc định mọi resource alarm là tấn công, và không đưa raw potentially malicious content vào dashboard/issue công khai.

## 49. Exception, mitigation và giới hạn chưa thể enforce

Đôi khi engine hoặc library không hỗ trợ một quota mong muốn. Một ngoại lệ cần ghi:

~~~yaml
exceptionId: RESOURCE-EXAMPLE-014
operation: LEGACY_PDF_PREVIEW
unavailableControl: "per-render memory cap in library"
compensatingControls:
  - "isolated low-privilege worker"
  - "container memory limit"
  - "strict input/page-size caps"
  - "bounded worker concurrency"
  - "network egress disabled"
riskOwner: "service-team-and-security"
reviewDate: "team-specified review date"
exitCriteria: "supported renderer with tested resource budgets"
status: OPEN
~~~

Đây chỉ là **ví dụ dữ liệu**, không phải exception được phê duyệt. Cần:

- Owner và thời hạn review cụ thể.
- Bằng chứng vì sao control hiện chưa thể enforce.
- Compensating controls có test và monitoring.
- Impact và residual risk được phê duyệt theo policy tổ chức.
- Exit criteria có thể kiểm chứng; không dùng `WAIVED` vô thời hạn.
- Không thay `UNKNOWN` thành `DONE` trên checklist chỉ vì chưa xảy ra incident.

## 50. Bài tập tình huống trước ngày go-live

**A — SQL reports:** Endpoint parameterized đúng nhưng có thể sort dữ liệu hàng triệu rows và giữ pool 20 giây.

*Thiếu gì?* Query cost/index review, statement/pool budget, concurrency/rate limits và export-to-job design. Không chỉ tăng HTTP timeout.

**B — NoSQL search:** `maxTimeMS` đã cấu hình nhưng API nhận raw JSON filters và trả data ngoài tenant.

*Thiếu gì?* Typed filter builder, tenant authorization, limit cursor/aggregation và result projection. Timeout không sửa injection/BOLA.

**C — HTML preview:** Sanitizer dùng đúng nhưng 5 MB HTML tạo rất nhiều DOM nodes.

*Thiếu gì?* Byte/node/render limits, plain text fallback và browser perf tests; sanitizer không thay resource budgets.

**D — PDF worker:** CLI có timeout nhưng output gom toàn bộ stdout trong RAM, process con vẫn tồn tại sau cancel.

*Thiếu gì?* Bounded output streaming, process-tree cleanup, OS quotas và sandbox tests.

**E — ZIP import:** Input file nén nhỏ nhưng khi extract chiếm đầy disk.

*Thiếu gì?* Total extracted bytes, entries/depth/ratio, temp disk quota và cleanup path policy.

**F — RAG agent:** System prompt bảo dùng tối đa 2 tools nhưng model có thể gọi 20 tools khi đọc tài liệu lạ.

*Thiếu gì?* Backend tool-call budget, policy gate, ACL, total task deadline và no side effects khi deny.

**G — Multi-tenant API:** Tổng concurrency 100 nhưng tenant lớn dùng hết 100 permits.

*Thiếu gì?* Per-tenant fairness, dedicated worker classes, global cap và verified tenant identity.

**H — Streaming export:** Browser đóng tab nhưng cursor vẫn đọc DB đến hết.

*Thiếu gì?* Abort propagation, cursor/connection cleanup và backend timeouts.

**I — Rate limit thành công nhưng DB vẫn quá tải:** Một client gửi ít requests, mỗi request chạy rất nhiều nested GraphQL resolvers.

*Thiếu gì?* Complexity/fan-out/resolver query count và per-request deadline; rate limit không đủ.

**J — Đội tăng timeout để dashboard ít báo lỗi:** p99 latency, memory và DB connections tăng.

*Thiếu gì?* Root-cause diagnosis, end-to-end SLO/capacity review và theo dõi saturation/throughput đồng thời với timeout metrics.

## 51. Checklist production có thể kiểm chứng

### 51.1. Threat model, ownership và mức ưu tiên

- [ ] Đã inventory mọi entrypoint: HTTP, GraphQL/gRPC, file, queue, cron, internal tools, LLM/RAG và batch.
- [ ] Đã xác định source dữ liệu không tin cậy, interpreter/sink, service identity và tác động.
- [ ] Đã phân biệt injection prevention, authorization và resource limiting.
- [ ] Mỗi operation có owner, SLO và tài liệu budget với **đơn vị và phạm vi rõ**.
- [ ] Có evidence link/test case/deployed config version cho các mục đánh dấu DONE.
- [ ] Những mục N/A có lý do được review, không suy từ “chưa bị tấn công”.

### 51.2. Input, parser, query và data access

- [ ] Ingress/request body/multipart/stream có byte/part/file limits trước parse.
- [ ] Dữ liệu JSON/YAML/XML có schema, size/depth và safe parser configuration.
- [ ] Regex/custom expressions có bounded input và được review ReDoS.
- [ ] SQL dùng parameter binding, code-owned identifiers/operators và tenant/ACL scope.
- [ ] SQL có query shape, index/plan review, statement/lock/pool timeouts.
- [ ] NoSQL/search dùng typed filter DSL, bounded aggregations/projection và cursor cleanup.
- [ ] GraphQL có max depth/cost/aliases/pagination/resolver concurrency.
- [ ] LDAP/XPath có fixed grammar, search/result/time limits và directory scope.
- [ ] Resource/field authorization vẫn enforce với input có định dạng hợp lệ.
- [ ] Query có result row/byte bounds; output không chứa private fields ngoài quyền.

### 51.3. Rendering, files và external integrations

- [ ] Template source trusted/data-only; helpers/includes và render time/output bị giới hạn.
- [ ] HTML/Markdown rich content có DOM/URL/contextual encoding và size/node caps.
- [ ] Upload có bytes/files/concurrency/storage quota, MIME/content validation, quarantine.
- [ ] Archive extraction có entry/depth/expanded-size/path/symlink limits.
- [ ] Image/PDF/video có pixel/page/frame/CPU/RAM/output/temp disk caps.
- [ ] Subprocess có fixed executable/argv, timeout, child cleanup, low-privilege runtime.
- [ ] Server-side fetch có URL/DNS/IP/redirect/egress policy, timeout và response byte cap.
- [ ] CSV/export có row/byte/job limits, correct text/formula handling và download authz.

### 51.4. Concurrency, jobs, agents và reliability

- [ ] Per-operation, per-tenant và global rate/concurrency limits được enforce.
- [ ] Pool max/acquire wait/queue limits tương thích backend capacity.
- [ ] Queue size/TTL/retry/dead-letter quotas rõ; worker concurrency bounded.
- [ ] Streaming hỗ trợ backpressure, abort cleanup và bounded buffers.
- [ ] Total deadline được propagate; retries không gia hạn budget vô hạn.
- [ ] Write timeout outcome unknown có idempotency/reconcile, không blind retry.
- [ ] RAG có topK/chunks/bytes/tokens/fan-out caps và ACL trước retrieval.
- [ ] LLM tool calls có backend quotas, action/resource authorization và zero denied side effects.
- [ ] Resource permit release đúng lifecycle; stale jobs/flags/role changes được xử lý.
- [ ] Container CPU/RAM/pids/disk/egress là lớp safety net với alert phù hợp.

### 51.5. Validation, observability và go-live

- [ ] Unit tests kiểm quota contracts và server-owned limits.
- [ ] Integration tests đo **backend-enforced** cancellation/timeout/cursor/process cleanup.
- [ ] Negative tests kiểm cross-tenant, resource denial và zero unauthorized side effects.
- [ ] Controlled load tests xác nhận backpressure, fairness, capacity và stop conditions.
- [ ] Metrics theo policyVersion/operationCode/queryShapeId có allowlisted labels.
- [ ] Alerts cho saturation, bypass limits, retry storms, resource leaks và OOM.
- [ ] Public errors không lộ SQL/params/stack/credentials/PII/private URLs.
- [ ] Có runbook, kill switch/degraded mode, staged rollback/forward fix và incident owner.
- [ ] Exceptions có owner, expiry, compensating controls và exit criteria.
- [ ] Sau deploy đã xác minh đúng artifact/config/instances/regions/workers áp chính sách.
- [ ] Release decision ghi PASS/FAIL/BLOCKER cho các giới hạn quan trọng, không chỉ tick DONE.

## 52. Ghi nhớ

- **“Đã giới hạn resource” chỉ PASS khi giới hạn có scope, đơn vị, enforcement point, hành vi vượt ngưỡng và bằng chứng thực thi.**
- **Limits là defense in depth, không sửa injection**: prepared queries, typed filters, trusted templates, safe DOM, safe argv, ACL và tool authorization vẫn cần.
- **Không chỉ đặt timeout HTTP.** Cần server-side query/process/tool deadlines, cancellation propagation, transaction cleanup và resource reconciliation.
- **Time, bytes, depth, rows, fan-out, concurrency, retries, memory và egress** là các chiều độc lập; chọn các giới hạn phù hợp với từng sink.
- **Một request ngắn vẫn có thể đắt; nhiều requests nhỏ vẫn có thể gây DoS.** Kết hợp admission control, query complexity, rate/concurrency, backpressure và OS isolation.
- **Tài nguyên phải được phân phối công bằng theo principal/tenant**, không để service account, worker hoặc một khách hàng dùng toàn bộ shared capacity.
- **RAG/LLM tool output là đề xuất, không là quyền:** giới hạn tool calls/tokens/retrieval và kiểm principal/action/resource/recipient ở backend.
- **Cancellation cần được đo đến sink thật**, không suy từ status code hoặc Promise timeout; writes có thể có outcome chưa chắc chắn.
- **Bằng chứng production** bao gồm tests trên DB/driver/interpreter thật, load probes có kiểm soát, telemetry, owner và exception rõ ràng.
- Thiết kế bền vững là **data/syntax separation + authorization + bounded operations + resource isolation + cancellation/cleanup + safe observability + regression tests**.




