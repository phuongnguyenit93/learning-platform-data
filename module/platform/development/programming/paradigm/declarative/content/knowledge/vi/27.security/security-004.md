# Giới hạn toán tử, hàm mở rộng và quyền truy cập của bộ thực thi

Một đặc tả khai báo mô tả điều người dùng muốn hệ thống thực hiện, nhưng không có nghĩa người dùng được phép yêu cầu mọi phép tính hoặc mọi tài nguyên mà engine có thể truy cập. Một query có thể hợp lệ về cú pháp nhưng đọc bảng ngoài phạm vi; một DSL expression có thể gọi hàm mở rộng mở file; một rule có thể tạo vòng lặp tốn CPU; một desired-state manifest có thể yêu cầu quyền quản trị cluster.

Vì vậy, bộ thực thi cần một ranh giới bảo mật rõ ràng giữa **đặc tả không đáng tin cậy**, **tập khả năng được cấp**, và **tài nguyên mà execution identity được phép sử dụng**. Ranh giới này phải kiểm soát cả toán tử tích hợp sẵn lẫn hàm mở rộng, plugin, UDF, rule action và backend connector. Kiểm tra lúc compile giúp từ chối sớm; kiểm tra lúc runtime bảo vệ trước thay đổi quyền, dữ liệu và đường thực thi thực tế.

Bài học tập trung vào việc thiết kế allowlist toán tử/hàm, quản lý extension, sandbox, execution budget, quyền dữ liệu và quyền của executor. Các ví dụ là minh họa cho hệ thống nội bộ hoặc môi trường lab; tên API và cơ chế cụ thể phụ thuộc engine.

## 1. Threat model: đặc tả khai báo vẫn là input không đáng tin cậy

Đặc tả thường đến từ API client, người dùng DSL, repository rule, CI pipeline, tenant hoặc controller khác. Ngay cả khi source được viết bởi developer đáng tin cậy, dữ liệu đầu vào và tham số runtime vẫn có thể bị kiểm soát bởi người dùng cuối.

Các tài sản cần bảo vệ:

- Dữ liệu của tenant khác hoặc bảng/cột ngoài phạm vi.
- Credential, signing key và identity của workload.
- CPU, memory, thread, connection, file descriptor và network bandwidth.
- Metadata nội bộ, schema, topology và execution plan.
- Control plane như cluster, deployment, IAM và secret store.
- Tính toàn vẹn của dữ liệu, transaction và side effect.
- Tính sẵn sàng của engine và các tenant dùng chung.

Các mối đe dọa thường gặp:

- Gọi operator hoặc function không được phép.
- Dùng expression lồng sâu, recursion hoặc join nặng để làm cạn tài nguyên.
- Extension chạy code ngoài sandbox hoặc dùng quyền của process host.
- SQL injection, dynamic identifier hoặc query vượt quyền.
- Function đọc file, gọi mạng hoặc khởi tạo process ngoài dự kiến.
- Rule/constraint model tạo vòng lặp hoặc search space quá lớn.
- Reconciler áp dụng manifest có quyền vượt phạm vi tenant.
- Plugin bị thay thế, dependency bị cài cắm hoặc artifact không rõ nguồn gốc.

### 1.1. Phân biệt bug, misuse và malicious input

Một query tốn kém không nhất thiết độc hại; có thể là workload hợp lệ nhưng cần quota. Một extension có bug có thể truy cập nhầm dữ liệu dù không có ý đồ. Chính sách cần xử lý cả ba: validate semantics, giới hạn tài nguyên và cô lập quyền.

### 1.2. Xác định trust boundary

Vẽ đường đi từ author/source tới parser, validator, planner, scheduler, executor, extension runtime và sink. Ghi rõ nơi dữ liệu được tin cậy, nơi identity được xác lập, nơi permission được kiểm tra và nơi side effect xảy ra. Không coi AST đã parse là an toàn chỉ vì cú pháp hợp lệ.

## 2. Operator và function là capability

Một engine có thể cung cấp hàng trăm operator và function, nhưng mỗi workload chỉ cần một tập con. Nên xem khả năng gọi một operator/function là một capability được cấp theo principal, tenant, environment hoặc execution profile.

Ví dụ nhóm capability:

| Nhóm | Ví dụ | Rủi ro cần quản lý |
|---|---|---|
| Pure scalar | `lower`, `abs`, `round` | CPU, input size, overflow |
| Collection | `flatten`, `sort`, `distinct` | Memory và cardinality |
| Relational | `join`, `aggregate`, `window` | Data access và cost |
| File/IO | `readFile`, `writeFile` | Filesystem boundary |
| Network | `httpGet`, `publishMessage` | SSRF, data exfiltration, side effect |
| Reflection/dynamic | `invokeByName`, `loadClass` | Bypass type/policy, arbitrary code |
| Process/system | `exec`, environment access | Host compromise |
| Admin/control plane | `createRole`, `deploy`, `deleteResource` | Privilege escalation |

Một query profile dành cho reporting có thể cho phép scalar, relational read và aggregate; nó không cần file write, network egress tùy ý hay process execution.

```mermaid
flowchart LR
    A[Untrusted specification] --> B[Parse and validate AST]
    B --> C[Capability and type policy]
    C --> D[Plan with effect metadata]
    D --> E[Runtime identity and authorization]
    E --> F[Budgeted isolated executor]
    F --> G[Authorized data and effect boundaries]
    C --> H[Reject]
    E --> H
```

## 3. Allowlist theo policy thay vì chỉ blacklist

Blacklist chỉ từ chối những tên đã biết. Khi engine thêm function mới, function đó có thể vô tình được mở cho mọi caller. Allowlist mô tả chính xác tập capability được phép và mặc định từ chối phần còn lại.

Một policy đơn giản:

```yaml
executionProfile: reporting-readonly
operators:
  allow:
    - scan
    - filter
    - project
    - join
    - groupBy
    - aggregate
    - sort
    - limit
functions:
  allow:
    - text.lower
    - text.trim
    - math.abs
    - math.round
    - date.extractYear
effects:
  allow:
    - data.read
  deny:
    - filesystem.write
    - network.egress
    - process.spawn
    - secret.read
```

Đây là cấu hình minh họa. Policy thực tế phải được parse bằng schema có version, validate tên capability và được gắn với principal đã xác thực.

### 3.1. Fail closed

Nếu policy không khai báo function, function không tồn tại hoặc capability không rõ, engine nên từ chối execution. Không tự động mở quyền khi gặp node lạ hoặc lỗi đọc policy.

### 3.2. Tách allowlist theo workload

Không dùng một allowlist toàn cục cho mọi loại execution. Reporting, ETL, user-defined workflow và administrative controller có nhu cầu khác nhau. Tạo profile theo workload và chỉ cấp capability cần thiết.

### 3.3. Policy cần có version và owner

Ghi policy revision, người phê duyệt, thời điểm hiệu lực và phạm vi áp dụng. Thay đổi allowlist là thay đổi bảo mật, cần review và audit như thay đổi quyền truy cập.

## 4. Validate operator ở compile time và runtime

Compile-time validation kiểm tra AST trước khi planner tạo plan. Nó có thể từ chối node không được phép, kiểu không hợp lệ hoặc function không có trong registry.

Runtime enforcement kiểm tra lại quyền trong execution context thực tế. Việc này quan trọng vì:

- User/tenant context có thể khác lúc compile.
- Credential có thể hết hạn hoặc bị revoke.
- Policy có thể thay đổi giữa lúc tạo plan và lúc chạy.
- Plan cache có thể được chia sẻ giữa principal khác nhau.
- Một function có thể gọi thêm capability bên trong.

Không coi compile-time authorization là thay thế cho runtime authorization. Plan được compile bởi administrator không nên tự động được mọi user execute với quyền administrator.

### 4.1. Gắn principal vào execution context

Execution context cần chứa identity đã xác thực, tenant, role, policy revision và correlation ID. Không lấy principal từ field do query author tự khai báo rồi tin nó. Identity phải đến từ authentication boundary đáng tin cậy.

### 4.2. Kiểm tra trước mỗi effect boundary

Khi function chuẩn bị đọc file, gọi network, truy cập table hoặc ghi dữ liệu, permission phải được kiểm tra tại boundary đó. Một lần validate AST ở đầu pipeline không đủ nếu function mở rộng có thể gọi capability khác.

## 5. Function registry có metadata bảo mật

Function registry không chỉ lưu tên và implementation. Mỗi function cần metadata mô tả kiểu, effect, cost và yêu cầu quyền.

```java
enum Effect {
    PURE,
    DATA_READ,
    DATA_WRITE,
    NETWORK,
    FILESYSTEM,
    PROCESS,
    ADMIN
}

record FunctionDescriptor(
    String name,
    int version,
    Effect effect,
    String requiredCapability,
    boolean deterministic,
    long maxInputItems
) {}
```

Metadata này cho phép validator từ chối function có effect không được phép, planner tránh rewrite sai và audit ghi nhận capability đã sử dụng.

### 5.1. Không suy luận purity từ tên hàm

Tên `lookup`, `resolve` hoặc `calculate` không chứng minh function thuần. Một function có thể đọc database hoặc ghi audit dù tên nghe như phép tính. Metadata cần được khai báo bởi extension owner và kiểm chứng trong review/test.

### 5.2. Effect propagation qua call graph

Nếu function A gọi function B có `NETWORK` effect, A cũng phải được xem là có network effect. Tính effect closure trên dependency graph để wrapper function không che capability bên dưới.

### 5.3. Version function

Function name và version cần được ghi trong AST/plan. Khi implementation thay đổi semantics, plan cũ không nên âm thầm gọi implementation mới nếu contract yêu cầu reproducibility. Có thể pin function version hoặc yêu cầu recompile.

## 6. Hàm mở rộng, UDF và plugin là code có quyền

UDF/plugin có thể chạy trong cùng process với engine hoặc trong process riêng. Nếu chạy cùng process, extension có thể kế thừa quyền filesystem, environment, network và memory của host. Một interface Java nhỏ không tự tạo sandbox.

Trước khi cài extension, cần biết:

- Ai là publisher và owner?
- Artifact được ký và xác minh thế nào?
- Source/dependency có được review và scan không?
- Function cần capability nào?
- Có giới hạn CPU, memory, thread và thời gian không?
- Có thể revoke hoặc disable extension khi có sự cố không?
- Extension có thể truy cập classloader, reflection hoặc native code không?
- Có audit invocation và version đang chạy không?

### 6.1. Tách extension khỏi core engine

Extension không nên tự sửa global policy, registry hoặc classpath đang chạy. Dùng API/plugin contract versioned, immutable descriptor và lifecycle rõ. Plugin không tương thích phải bị từ chối khi load.

### 6.2. Không tin plugin chỉ vì nó được ký

Chữ ký giúp xác minh nguồn và tính toàn vẹn artifact, không chứng minh code an toàn. Vẫn cần review, dependency scan, permission declaration, test và isolation.

### 6.3. Extension dependency và supply chain

Pin dependency, lưu checksum, kiểm tra provenance, tránh tải dependency động khi execution đang chạy và theo dõi CVE. Một plugin đáng tin cậy có thể kéo theo dependency bị xâm nhập.

## 7. Sandbox và process isolation

Sandbox giới hạn những gì extension có thể làm. Mức bảo vệ phụ thuộc công nghệ và cấu hình.

Các lớp có thể kết hợp:

- Process/container riêng với user không đặc quyền.
- Filesystem read-only và mount allowlist.
- Network egress deny-by-default.
- CPU/memory/process/thread quota.
- Syscall policy và capability dropping trên nền tảng hỗ trợ.
- Runtime riêng có giới hạn class/module/API.
- RPC interface hẹp thay vì chia sẻ object nội bộ.
- Timeout và kill/restart worker khi vượt budget.

Không dựa vào `SecurityManager` của Java như giải pháp sandbox hiện đại. Cơ chế này bị deprecated for removal từ JDK 17 và bị vô hiệu hóa vĩnh viễn từ JDK 24; cần chọn isolation ở cấp process/container/runtime phù hợp nền tảng.

### 7.1. In-process sandbox có giới hạn

Classloader riêng hoặc API wrapper có thể giúp cô lập dependency và giảm truy cập nhầm, nhưng không phải ranh giới bảo mật đủ mạnh trước code độc hại chạy cùng process. Nếu extension không đáng tin cậy, ưu tiên process isolation.

### 7.2. Worker process và RPC

Chạy plugin trong worker riêng giúp giới hạn quyền OS và restart độc lập. RPC contract phải giới hạn payload, method, timeout, concurrency và identity; không gửi credential hoặc toàn bộ execution context nếu worker không cần.

### 7.3. Container không tự động là sandbox hoàn chỉnh

Container vẫn chia sẻ kernel host. Cần non-root user, namespace/cgroup, seccomp hoặc policy tương ứng, read-only filesystem, dropped capabilities, network policy và runtime patching. Không mount Docker socket hoặc host path rộng vào extension worker.

## 8. Giới hạn tài nguyên: CPU, memory và thời gian

Đặc tả hợp lệ vẫn có thể gây cạn tài nguyên. Mỗi execution nên có budget rõ:

| Tài nguyên | Giới hạn ví dụ | Mục tiêu |
|---|---|---|
| Wall-clock time | Deadline theo request | Ngăn execution treo vô hạn |
| CPU time | Quota hoặc instruction budget | Chống phép tính quá nặng |
| Memory | Heap/off-heap limit | Chống allocation không giới hạn |
| Rows/items | Max output/intermediate rows | Chống bùng nổ cardinality |
| Recursion/depth | Max AST depth/call depth | Chống stack overflow và nested expression |
| Concurrency | Max task/worker count | Bảo vệ scheduler và thread pool |
| Network | Egress allowlist, byte/rate limit | Ngăn exfiltration và tải quá mức |
| I/O | Max bytes/file handles/connections | Bảo vệ hệ thống ngoài |

Budget phải được kiểm tra trong runtime. Chỉ validate một con số `limit` trong AST không đủ nếu function mở rộng tự cấp phát memory hoặc spawn thread.

### 8.1. Deadline propagation

Truyền deadline còn lại qua operator và remote call. Khi hết deadline, cancel công việc con, đóng resource và không tạo thêm retry vô hạn. Timeout của client không đảm bảo server/worker tự dừng nếu cancellation không được truyền.

### 8.2. Cancellation cooperative và forced termination

Code đáng tin cậy có thể kiểm tra cancellation token. Code không đáng tin cậy hoặc bị treo cần worker process riêng để có thể terminate. Không cố dừng thread tùy ý trong cùng JVM bằng cơ chế unsafe.

### 8.3. Budget phải chia sẻ giữa các node

Nếu mỗi node có budget 5 giây nhưng query có 100 node, tổng thời gian có thể vượt xa giới hạn request. Dùng execution-wide budget và phân bổ phần còn lại theo policy; ghi nhận tiêu thụ tổng.

## 9. Giới hạn độ phức tạp của AST và DSL

Parser/validator cần từ chối cấu trúc gây quá tải trước khi execution:

- AST quá sâu hoặc có quá nhiều node.
- Expression lồng nhiều function.
- Regex có nguy cơ catastrophic backtracking.
- Pattern hoặc glob quá rộng.
- Recursive rule không có termination bound.
- Join không có điều kiện trên tập dữ liệu lớn.
- Cartesian product ngoài ý muốn.
- Constraint model có quá nhiều biến/constraint.
- Dynamic dispatch hoặc reflection không được phép.

Đặt giới hạn node count, depth, literal size, function argument count, regex complexity, recursion depth và compile time. Những giới hạn này phải tính trên representation sau macro/template expansion để tránh bypass qua expansion.

### 9.1. Validate trước optimize và sau rewrite

Validator cần kiểm tra AST nguồn và plan sau rewrite. Optimizer không được tạo operator vượt allowlist hoặc xóa security predicate. Mỗi rewrite phải bảo toàn policy annotation và effect metadata.

### 9.2. Không dùng cost estimate làm security boundary duy nhất

Cardinality estimate có thể sai do statistics stale hoặc data skew. Cost model giúp chọn plan, nhưng quota runtime vẫn cần chặn actual rows, memory, time và I/O.

## 10. Quyền truy cập dữ liệu: executor identity và data policy

Executor thường truy cập database, object store, message broker hoặc API thay mặt caller. Cần quyết định nó chạy dưới identity nào:

- **User passthrough:** dùng identity của người gọi để kiểm tra quyền ở nguồn.
- **Workload identity:** dùng identity của service/job với quyền được giới hạn.
- **Delegated identity:** token ủy quyền có audience, scope và TTL cụ thể.

Không dùng một admin credential chung cho mọi query. Nếu dùng service identity, engine phải áp dụng tenant/row/column policy để caller không thể đọc dữ liệu vượt quyền.

### 10.1. Row-level và column-level security

Policy có thể giới hạn hàng theo tenant hoặc người dùng và ẩn cột nhạy cảm. Predicate bảo mật nên được áp dụng tại nguồn tin cậy hoặc backend có enforcement, không chỉ thêm filter do query author tự viết.

### 10.2. Không để query author tự chọn tenant identity

Tenant ID trong query có thể là filter nghiệp vụ, nhưng quyền tenant phải được lấy từ authenticated context. Nếu caller sửa `tenantId` trong DSL, executor vẫn phải áp dụng tenant scope được xác thực.

### 10.3. Check permission sau plan cache lookup

Plan cache có thể dùng chung giữa nhiều principal. Cache chỉ lưu cấu trúc plan; quyền truy cập phải được kiểm tra theo principal hiện tại ở execution. Không cache kết quả authorization gắn với user khác nếu cache key/policy không phản ánh identity và policy revision.

## 11. Quyền operator theo data classification

Một operator có thể hợp lệ với dữ liệu public nhưng không hợp lệ với dữ liệu restricted. Ví dụ `export`, `join`, `groupBy` hoặc `debugSample` có thể làm lộ thông tin khi áp dụng lên cột nhạy cảm.

Data catalog/schema nên gắn classification cho table, column và derived value. Planner/validator có thể dùng label propagation để biết output có chứa dữ liệu nhạy cảm hay không.

### 11.1. Taint propagation

Nếu expression kết hợp một cột `Sensitive` với giá trị public, output có thể vẫn nhạy cảm. Không tự động hạ classification chỉ vì expression đã hash hoặc concatenate; cần policy xác định phép biến đổi nào được phép declassify.

### 11.2. Declassification có kiểm soát

Một aggregate có thể được phép công bố nếu group size đủ lớn và policy cho phép. Declassification cần rule rõ, threshold và audit; không để function UDF tự gắn nhãn output là public.

### 11.3. Export boundary

Ghi dữ liệu ra file, object store hoặc API là một capability riêng. Kiểm tra destination, data classification, tenant ownership và encryption trước khi write.

## 12. SQL engine: quyền database vẫn là lớp thực thi cuối

Query validator trong ứng dụng không thay thế permission của database. Áp dụng nguyên tắc **least privilege (quyền tối thiểu)**: tạo database role riêng cho workload và chỉ cấp đúng quyền cần thiết.

Ví dụ PostgreSQL minh họa read-only role:

```sql
CREATE ROLE reporting_reader LOGIN;
GRANT CONNECT ON DATABASE analytics TO reporting_reader;
GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON TABLE reporting.orders TO reporting_reader;
REVOKE CREATE ON SCHEMA reporting FROM reporting_reader;
```

Tên role/schema/table chỉ là ví dụ. Cần xác minh quyền inherited từ role membership, default privileges, view/function security mode và quyền ở schema khác. Không cấp `SUPERUSER` hoặc quyền DDL cho query executor thông thường.

### 12.1. Prepared statement không thay thế authorization

Parameter binding giảm SQL injection nhưng không giới hạn bảng/cột mà user được phép đọc. Cần kết hợp allowlisted schema/identifier, database grants, row-level security và query policy.

```java
String sql = "SELECT order_id, total FROM reporting.orders WHERE tenant_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, authenticatedTenantId);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            consume(rows.getLong("order_id"), rows.getBigDecimal("total"));
        }
    }
}
```

`authenticatedTenantId` phải đến từ identity context đã xác thực, không phải từ một field tự do trong DSL. Database role và row-level policy vẫn phải giới hạn tenant ở nguồn dữ liệu; bind parameter chỉ xử lý cách truyền giá trị an toàn vào SQL.

### 12.2. Function và stored procedure

Stored function có thể chạy với quyền owner tùy security mode. Một query chỉ `SELECT` vẫn có thể gọi function có side effect hoặc quyền cao. Registry phải phân loại function; database role cần hạn chế quyền execute các routine không cần thiết.

### 12.3. Query timeout và resource group

Đặt statement timeout, memory/workload group, connection pool limit và read replica policy. Hủy statement khi caller cancel nếu driver/backend hỗ trợ, rồi xác minh server đã dừng công việc.

## 13. Java Stream và function purity

Java Stream pipeline có thể gọi lambda do ứng dụng cung cấp. Lambda có thể đọc file, sửa state, gọi network hoặc truy cập global singleton. Việc dùng API Stream không tự biến lambda thành pure function.

Trong DSL cho người dùng, tránh nhận arbitrary Java lambda hoặc `Class` name từ input. Thay vào đó, ánh xạ function name đã allowlist tới implementation được đăng ký và có metadata effect.

### 13.1. Pure function dễ tối ưu và dễ kiểm soát

Function thuần có cùng input thì cùng output, không đọc/ghi external state. Engine có thể cache hoặc reorder theo contract phù hợp. Function effectful cần giữ sequencing và permission; không áp dụng rewrite như thể nó thuần.

### 13.2. Parallel Stream và shared mutable state

Không cho user expression ghi vào shared collection hoặc global state trong parallel pipeline. Dùng collector được thiết kế đúng hoặc chạy trong worker isolation. Giới hạn common pool usage nếu workload nhiều tenant có thể gây starvation.

### 13.3. Reflection và class loading

Không cho DSL tùy ý gọi `Class.forName`, reflection hoặc native method. Nếu cần extension, chỉ load artifact đã được phê duyệt theo registry và chạy với isolation/capability riêng.

## 14. Logic/rule engine: giới hạn recursion và rule firing

Rule engine có thể tạo fact mới làm kích hoạt rule khác. Một tập rule không được kiểm soát có thể tạo chu trình, bùng nổ số fact hoặc lặp firing.

Policy nên giới hạn:

- Số lần rule firing trên một execution.
- Số fact và kích thước fact store.
- Recursion/agenda depth hoặc cycle detection.
- Thời gian và memory.
- Rule action có side effect.
- Quyền đọc/write fact namespace.
- Quyền gọi external function.

### 14.1. Tách rule evaluation khỏi effectful action

Tính fact/decision thuần trước; chỉ thực hiện action ở boundary có authorization, idempotency và audit. Retry rule evaluation không nên gửi lại payment hoặc notification ngoài ý muốn.

### 14.2. Conflict resolution không phải security policy

Priority hoặc salience quyết định rule nào chạy trước, không quyết định rule đó có quyền chạy. Mọi action vẫn cần authorization độc lập.

## 15. Constraint solver: giới hạn search và quyền gọi solver

Solver có thể tiêu thụ CPU/memory lớn ngay cả khi model hợp lệ. Cần giới hạn:

- Số biến, domain size và constraint count.
- Search nodes/branches và propagation iterations.
- Wall-clock/CPU deadline.
- Memory và native memory nếu solver dùng thư viện native.
- Số nghiệm được trả và kích thước output.
- Quyền truy cập model/data source và external callback.

### 15.1. Timeout phải có trạng thái riêng

Không biến timeout thành `UNSAT`. Trả trạng thái như `UNKNOWN`, `TIME_LIMIT` hoặc status tương ứng của solver. Caller phải biết chưa chứng minh được có hay không có nghiệm.

### 15.2. Callback của solver cũng là extension

Heuristic, objective callback hoặc constraint callback có thể chạy trong vòng lặp search rất nhiều lần. Chúng phải thuần, rẻ và có giới hạn. Không gọi network hoặc ghi dữ liệu từ callback nếu solver không cung cấp effect contract phù hợp.

## 16. Desired-state controller: giới hạn quyền ghi control plane

Controller có thể tạo, sửa hoặc xóa resource. Một manifest khai báo không được tự cấp quyền cho chính nó. API server hoặc policy engine cần xác thực workload identity và authorize từng resource/action.

Các biện pháp:

- RBAC theo namespace/resource/verb.
- Admission policy kiểm tra field, image source, privilege và network policy.
- Allowlist API group/kind mà controller được quản lý.
- Tách controller identity theo chức năng.
- Giới hạn số resource, replica và quota.
- Chỉ cho phép image/artifact từ registry được tin cậy.
- Audit thay đổi và giữ owner reference rõ.

### 16.1. Desired state không phải quyền thực thi

Manifest yêu cầu `privileged: true` hoặc mount host path không có nghĩa controller nên chấp nhận. Admission policy phải kiểm tra yêu cầu so với security baseline và quyền caller.

### 16.2. Reconciliation loop và API rate limit

Một controller lỗi có thể lặp update liên tục. Giới hạn retry, exponential backoff, queue depth, API QPS/burst và số reconcile đồng thời. Phát hiện loop không hội tụ hoặc update no-op liên tục.

### 16.3. Finalizer và deletion permission

Finalizer có thể giữ resource ở trạng thái terminating; controller cần quyền và timeout để cleanup. Không cấp quyền xóa rộng hơn phạm vi resource owner. Audit cả delete và orphan behavior.

## 17. Network egress và SSRF qua function mở rộng

Function như `httpGet(url)` hoặc connector có thể bị dùng để gọi metadata endpoint, control plane hoặc dịch vụ nội bộ nếu URL do caller kiểm soát.

Kiểm soát nên gồm:

- Egress allowlist theo hostname/service identity.
- Chặn loopback, link-local, private control-plane range nếu không cần.
- Resolve DNS và kiểm tra IP đích sau redirect/re-resolution.
- Giới hạn redirect, response size, timeout và concurrency.
- Không chuyển tiếp ambient credential hoặc header từ caller.
- TLS verification và hostname validation.
- Proxy/egress gateway có policy và audit.

Chỉ kiểm tra URL string trước khi DNS resolve có thể bị bypass bởi DNS rebinding hoặc redirect. Policy cần thực thi ở network boundary, không chỉ trong parser.

## 18. Filesystem, process và environment capability

Nếu extension cần file access, cấp một thư mục cụ thể và quyền read/write tách biệt. Không cho path tùy ý đi qua `../`, symlink hoặc mount ngoài phạm vi. Resolve canonical path và thực thi check ở filesystem boundary để tránh time-of-check/time-of-use race.

Không cung cấp process spawn hoặc shell execution cho user-defined DSL nếu không có nhu cầu được phê duyệt. Nếu cần, dùng job runner riêng với command allowlist, argument model có cấu trúc, user không đặc quyền, timeout và output limit. Không ghép input vào shell string.

Environment variable có thể chứa credential hoặc runtime metadata. Extension chỉ nên nhận allowlist env cần thiết, không kế thừa toàn bộ environment host.

## 19. Secret và credential delegation trong executor

Executor không nên đưa secret vào AST, plan hoặc function argument hiển thị được. Connector lấy credential bằng workload identity ở boundary cần dùng. Function chỉ nhận handle hoặc client đã được cấp quyền, không nhận root credential dùng chung.

Nếu extension cần delegated credential, token cần:

- Audience đúng dependency.
- Scope nhỏ nhất.
- TTL ngắn.
- Tenant/workload binding.
- Không được log hoặc serialize vào plan.
- Có thể revoke và audit.

Đừng truyền ambient authority: một function không nên có quyền đọc mọi secret chỉ vì process host có quyền đó.

## 20. Multi-tenant isolation và fairness

Trong engine dùng chung, một tenant không được tiêu thụ toàn bộ tài nguyên hoặc đọc dữ liệu tenant khác.

Các lớp cần thiết:

- Tenant identity lấy từ authenticated context.
- Data partition và row/column policy.
- Per-tenant CPU/memory/concurrency quota.
- Queue fairness và admission control.
- Cache namespace/authorization boundary.
- Per-tenant audit và rate limit.
- Giới hạn output và export destination.

### 20.1. Fair scheduling

Một tenant gửi nhiều query lớn không nên chiếm toàn bộ worker. Có thể dùng queue theo tenant, weighted fair scheduling hoặc concurrency cap. Quota cần tính cả job đang chạy và job chờ.

### 20.2. Cache isolation

Cache key phải bao gồm những dimension ảnh hưởng quyền và semantics như tenant, principal scope, schema/policy revision. Không chia sẻ cached result giữa tenant chỉ vì query text giống nhau.

### 20.3. Noisy neighbor và quota exhaustion

Theo dõi quota rejection, queue wait, resource consumption và skew. Cấp quota quá cao có thể làm tenant khác bị ảnh hưởng; cấp quá thấp có thể làm workload hợp lệ thất bại. Quota cần được review theo SLO và usage.

## 21. Audit và observability của capability

Audit event nên ghi:

- Principal, tenant và execution ID.
- Specification/plan revision.
- Operator/function name và version.
- Capability được yêu cầu và quyết định allow/deny.
- Resource alias hoặc data object đã truy cập.
- Budget tiêu thụ và quota rejection.
- Extension artifact digest/signature identity.
- Error code, duration và outcome.

Không ghi secret hoặc raw payload nhạy cảm vào audit. Dùng stable identifiers và metadata đã phân loại.

### 21.1. Phân biệt denied, failed và exhausted

`ACCESS_DENIED` khác `FUNCTION_NOT_FOUND`, `BUDGET_EXCEEDED` và `DEPENDENCY_UNAVAILABLE`. Error code rõ giúp vận hành mà không phải tiết lộ policy nội bộ quá chi tiết cho caller không được phép.

### 21.2. Theo dõi capability drift

Khi policy hoặc extension registry đổi, ghi revision và quan sát execution nào bị từ chối do capability mới. Không tự động nới policy để làm query cũ chạy lại; cần owner phê duyệt thay đổi quyền.

## 22. Kiểm thử bảo mật cho operator và extension

Test cần chứng minh cả đường được phép và đường bị từ chối.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Function nằm trong allowlist | Execute thành công trong budget |
| Function không biết | Từ chối trước execution |
| Function biết nhưng không được cấp | `ACCESS_DENIED` |
| AST có node lạ | Fail closed |
| Extension yêu cầu capability cao hơn manifest | Không load hoặc không execute |
| Plugin signature/checksum sai | Từ chối artifact |
| Plugin gọi filesystem ngoài mount | OS/sandbox chặn |
| Plugin gọi network ngoài allowlist | Egress policy chặn |
| AST quá sâu/nhiều node | Validator từ chối |
| Execution vượt CPU/time/memory budget | Cancel/terminate theo policy |
| Query truy cập tenant khác | Data policy từ chối |
| Plan cache dùng bởi principal khác | Authorization được kiểm tra lại |
| Function timeout | Worker dừng, resource cleanup |
| Rule recursion không giới hạn | Execution budget/cycle guard chặn |
| Solver search vượt deadline | Trả timeout/unknown, không báo UNSAT |
| Controller yêu cầu quyền admin | Admission/RBAC từ chối |
| Retry sau partial failure | Side effect được deduplicate hoặc ghi nhận rõ |

### 22.1. Test negative authorization

Không chỉ test user có quyền. Tạo principal thiếu từng capability và xác minh mọi entry point đều từ chối, kể cả khi gọi qua cached plan, nested function hoặc extension wrapper.

### 22.2. Fuzz parser và AST validator

Sinh AST sâu, node lặp, identifier lạ, type mismatch, literal lớn và nested function. Mục tiêu là không crash process, không bypass policy và không tạo resource ngoài budget.

### 22.3. Test isolation thực tế

Chạy extension trong đúng sandbox/container profile và thử truy cập file/network/process ngoài phạm vi bằng test harness được kiểm soát. Unit test policy object không chứng minh OS boundary hoạt động.

### 22.4. Test quota dưới concurrency

Gửi nhiều execution đồng thời từ nhiều tenant. Xác minh tổng CPU/memory/concurrency được giới hạn, tenant vượt quota không làm scheduler treo và tenant khác vẫn có tiến triển.

## 23. Incident response khi extension hoặc executor vượt quyền

Khi phát hiện extension gọi capability trái phép hoặc executor truy cập dữ liệu ngoài scope:

1. Disable/revoke extension hoặc execution profile liên quan.
2. Dừng execution đang chạy và cô lập worker nếu cần.
3. Revoke delegated credential/token có thể bị lộ hoặc lạm dụng.
4. Xác định execution ID, tenant, function version và resource đã truy cập.
5. Kiểm tra audit, network egress, database access và artifact.
6. Đánh giá dữ liệu bị đọc/sửa/xuất ra và side effect đã commit.
7. Khôi phục state bằng backup hoặc compensation theo quy trình nghiệp vụ.
8. Vá policy/extension, thêm regression test và rollout có kiểm soát.
9. Ghi nhận incident theo quy trình tổ chức.

Không chỉ xóa plugin khỏi registry nếu worker process vẫn đang chạy code hoặc giữ credential. Cần terminate/rotate/revoke theo lifecycle thực tế.

## 24. Anti-patterns thường gặp

- Cho phép mọi function vì engine chạy trong backend nội bộ.
- Dùng blacklist và quên function mới được thêm ở version sau.
- Tin rằng parse/compile thành công nghĩa là caller có quyền.
- Cache authorization trong plan dùng chung giữa principal.
- Chạy plugin không tin cậy trong cùng process với quyền host.
- Coi chữ ký plugin là bằng chứng code an toàn.
- Cho UDF gọi reflection, class loading hoặc native code tùy ý.
- Chỉ dựa vào estimated cost mà không có runtime budget.
- Dùng một admin database credential cho mọi query.
- Cho query tự khai tenant ID và dùng nó làm authorization.
- Chỉ filter tenant ở application layer, bỏ qua source policy.
- Cho network function nhận URL tùy ý mà không có egress control.
- Dùng timeout client nhưng không cancel worker/remote call.
- Cho rule/solver chạy không giới hạn iteration/search.
- Cho controller apply mọi resource kind và verb.
- Log raw extension input, function argument hoặc exception payload.

## 25. Checklist thiết kế quyền cho execution engine

1. Đặc tả đến từ principal nào và trust boundary nằm ở đâu?
2. Operator/function được allowlist theo execution profile chưa?
3. Function registry có type, version, effect, cost và capability metadata chưa?
4. Effect được lan truyền qua call graph và wrapper chưa?
5. AST được validate cả trước và sau optimizer rewrite chưa?
6. Authorization được kiểm tra lại theo principal ở runtime chưa?
7. Plan cache có tách tenant/policy revision và không cache quyền sai scope không?
8. Extension artifact có provenance, signature, dependency review và revoke path không?
9. Extension không tin cậy có process/container isolation đủ mạnh không?
10. Filesystem, network, process và environment có deny-by-default không?
11. CPU, memory, rows, recursion, concurrency, I/O và wall-clock có budget không?
12. Budget có được chia sẻ toàn execution và enforce tại runtime không?
13. Database role có quyền tối thiểu; RLS/CLS có enforcement tại nguồn không?
14. Tenant identity có lấy từ authenticated context không?
15. Data classification có được truyền qua operator và export boundary không?
16. Rule engine và solver có giới hạn iteration/search và trạng thái timeout riêng không?
17. Desired-state controller có RBAC, admission policy và quota đúng scope không?
18. Audit có ghi principal, capability, extension version và resource mà không chứa secret không?
19. Test có bao phủ deny path, nested function, cached plan, concurrency và sandbox thật không?
20. Có quy trình revoke extension, stop execution, rotate credential và điều tra side effect không?

Giới hạn toán tử, hàm mở rộng và quyền truy cập của bộ thực thi là phần cốt lõi của bảo mật trong lập trình khai báo. Đặc tả chỉ mô tả ý định; engine phải quyết định ý định nào được phép thực hiện trong execution context cụ thể. Allowlist theo capability, function metadata, runtime authorization, sandbox và execution budget tạo nhiều lớp bảo vệ. Quyền dữ liệu cần được enforce tại nguồn, tenant identity phải đến từ context đã xác thực và extension không đáng tin cậy cần isolation ở cấp process hoặc nền tảng. Kết hợp audit, negative testing, quota testing và quy trình revoke giúp engine vừa thực thi được đặc tả hợp lệ vừa chống truy cập vượt quyền và cạn tài nguyên.
