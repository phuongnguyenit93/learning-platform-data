# Template resource limit: giới hạn tài nguyên khi biên dịch và render template để phòng injection và DoS

> **Chương:** Performance và DoS  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng ngừa dữ liệu không tin cậy bị hiểu thành truy vấn, lệnh hoặc cú pháp thực thi (SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection).  
> **Bài học:** *Template resource limit* — thiết kế và kiểm chứng ngân sách tài nguyên khi template được parse, compile, evaluate, render, lưu cache hoặc xuất HTML/email/PDF; đặc biệt khi có dữ liệu từ người dùng, template extensions hoặc khả năng user-authored template.  
> **Phạm vi:** Các ví dụ là fixtures an toàn phục vụ học tập, không phải proof-of-exploit hay cấu hình phù hợp cho mọi hệ thống. Giới hạn số liệu chỉ mang tính minh họa; phải đo và lựa chọn theo runtime, phiên bản engine, hạ tầng và nhu cầu nghiệp vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Server-Side Template Injection (SSTI)** với **template-driven denial of service** và nhận ra khi hai rủi ro kết hợp.
2. Liệt kê tài nguyên cần giới hạn: độ dài template/input, AST, độ sâu biểu thức/include, iterations, recursion, output bytes, CPU, wall-clock, heap, file descriptors, database/network calls, render concurrency và cache memory.
3. Giải thích vì sao **escaping, template sandbox, regex blacklist và timeout ở HTTP client** không tự giới hạn CPU/memory/output của renderer.
4. Phân tách template **do ứng dụng kiểm soát** với template **do người dùng soạn**, đồng thời thiết kế trust boundary cho data, source, helpers/filters, partials và external adapters.
5. Xây **render budget** per request/tenant/worker, kết hợp từ chối sớm, admission control, execution isolation, cancellation và giới hạn đầu ra.
6. Viết ví dụ giới hạn output và iterations bằng API dạng streaming, template DSL hữu hạn hoặc process worker có time/memory limits.
7. Thiết kế kiểm thử unit, integration, concurrency, property-based và fault-injection để chứng minh renderer không vượt quota, không gây resource leak và không chạy hành động ngoài quyền.
8. Vận hành cache, queue, rate limiting, autoscaling và telemetry mà không vô tình tạo amplification/DoS.
9. Lập kế hoạch ứng phó khi resource exhaustion tại template engine gây chậm dịch vụ, mất khả năng phục vụ hoặc phát lộ thông tin.
10. Tóm tắt nguyên tắc: **giữ template source đáng tin, biến data thành data, dùng bounded evaluation và cô lập phần có thể bị kiểm soát**.

## 1. Template resource limit là gì?

**Template resource limit** là các giới hạn thực thi và kiến trúc ngăn template engine sử dụng quá nhiều tài nguyên khi xử lý một yêu cầu. Chúng bảo đảm rằng một thao tác render có phạm vi **có thể dự đoán được**, hoặc bị dừng/từ chối có kiểm soát nếu vượt ngân sách, thay vì để một template độc hại, cấu trúc quá phức tạp hoặc input hợp lệ nhưng quá lớn chiếm CPU, memory, file I/O hay network của toàn dịch vụ.

Ví dụ công việc bình thường:

```text
POST /notifications/preview
  → validate templateId, recipient, variables
  → load server-owned template
  → bind user variables as data
  → render within budget
  → return bounded HTML preview
```

Một API không nên cho phép người dùng gửi chuỗi bất kỳ vào `compileTemplate(raw)` với quyền truy cập filesystem/DB/tooling, rồi giả định template engine có autoescape sẽ bảo vệ CPU và secrets.

### 1.1. Giới hạn không chỉ là timeout

Một renderer có thể sử dụng:
- **CPU:** lặp/filter/sort/regex/format trong biểu thức.
- **Memory:** xây mảng trung gian, chuỗi lặp, AST, output buffer, cache.
- **Wall-clock:** đợi I/O, database, network, lock và queue.
- **I/O calls:** helper trong template gọi nhiều truy vấn, URL hoặc filesystem access.
- **Output:** HTML/email/CSV/PDF quá lớn, nén/serialize sau render.
- **Concurrency:** nhiều render jobs giữ tài nguyên đồng thời.
- **Persistent resources:** compiled template cache, temporary files, workers, queue backlog.
- **Context size:** input variables/depth/nested object graphs khiến engine traversals quá đắt.

Một timeout 2 giây có thể vẫn cho phép mỗi request sử dụng 2 giây CPU; nếu có nhiều requests, tài nguyên hệ thống vẫn cạn.

### 1.2. Định nghĩa rủi ro theo hai chiều

| Trường hợp | Ví dụ | Điều cần bảo vệ |
|---|---|---|
| Template source đáng tin + data lớn | Server render danh sách 100.000 items | Limit items/output/CPU, pagination |
| Template source đáng tin + helper đắt | Template gọi `lookupCustomer` N lần | Bound I/O, batch lookup, N+1 controls |
| Template source từ user + ít tính năng | Custom email template có loops/partials | DSL/schema/quotas, compilation + runtime limits |
| Template source từ user + engine giàu năng lực | Arbitrary expressions/functions/class access | Không được expose; sandbox/isolate hoặc từ chối |
| Nhiều requests nhỏ | 1.000 preview renders đồng thời | Rate/concurrency/budget per tenant |
| Caching không giới hạn | Mỗi request tạo unique template key | Cache-cardinality/memory DoS |
| Renderer tạo file/PDF | HTML → PDF chứa nội dung lớn/remote assets | Isolation, file/CPU/egress limits |

### 1.3. Mục tiêu an toàn là bounded operation, không phải “nhanh nhất”

Một ứng dụng có thể cần render tài liệu dài hợp lệ. Giới hạn phải **phù hợp contract**, ví dụ report 20 trang khác notification 1 trang. Điều quan trọng là biết tối đa bao nhiêu nội dung, thời gian và hành động một caller có thể kích hoạt, đồng thời có hành vi **deterministic và fail-safe** khi vượt ngưỡng.

## 2. Phân biệt SSTI, XSS, DoS và dữ liệu lớn

### 2.1. SSTI: dữ liệu bị nâng thành template source

Một đoạn text `{{ 2 + 3 }}` trong tên người nhận phải được hiển thị nguyên văn nếu field là plaintext. Nếu app compile giá trị đó như template expression, dữ liệu đã vượt trust boundary.

```python
# KHÔNG NÊN: raw text người dùng biến thành template source.
from jinja2 import Template
html = Template(user_supplied_text).render()
```

Đây là một **mẫu nguy cơ**, không đủ để kết luận arbitrary code execution trong mọi phiên bản/setting. SSTI phụ thuộc engine capabilities, environment, filters/helpers, sandbox và objects được expose.

### 2.2. XSS: output được browser hiểu thành markup

Một template source do server kiểm soát vẫn có thể tạo XSS nếu chèn plaintext không HTML-escaped vào raw HTML context. **Autoescape/context-appropriate output encoding** bảo vệ browser grammar, nhưng không hạn chế loops, sorting hay memory của template engine.

### 2.3. DoS: compute hoặc tài nguyên vượt ngân sách

Một template có thể hoàn toàn hợp lệ về syntax và không cần thực thi lệnh nguy hiểm, nhưng:
- Lặp danh sách rất lớn.
- Recurse/includes nhiều tầng.
- Gọi helper I/O lặp lại.
- Sinh hàng GB output.
- Tạo regex cực đắt.
- Compile vô số unique template.
- Giữ renderer lock hoặc worker slot lâu.

Đây là **availability/performance risk**. Nó có thể đến từ user-authored template hoặc một server-owned template được thiết kế thiếu giới hạn dữ liệu.

### 2.4. Hai rủi ro có thể kết hợp

Nếu user được soạn template source, engine có thể vừa cho quyền truy cập dữ liệu không nên xem (**SSTI**) vừa khiến CPU/memory bị chiếm (**DoS**). Sandbox giúp giảm khả năng truy cập đối tượng/callables nhưng **không tự đóng mọi đường tài nguyên**; ngân sách giúp giới hạn tác hại nhưng **không cấp permission** cho code/template độc hại.

### 2.5. Template và expression grammar khác nhau

Jinja2, Django templates, Twig, Handlebars, Mustache, Liquid, Thymeleaf, FreeMarker, Velocity, Razor và các template engines khác nhau về:
- Có expression evaluator hay không.
- Có loops, recursion, macros, imports, includes, helpers/filters không.
- Templates có thể access arbitrary attributes/methods không.
- Có sandbox/builtin capabilities gì.
- Có streaming, compilation cache, async helpers hay không.

Không áp một cấu hình chung cho mọi engine; phải dựa **đúng engine/version/runtime** và kiểm chứng.

## 3. Threat model: ai điều khiển template và các đối số?

### 3.1. Source-to-sink flow

```mermaid
flowchart TD
    A["User request / queue / CMS / API"] --> B["Parse + schema + size limits"]
    B --> C["Resolve authenticated actor + allowed operation"]
    C --> D{"Template source owner?"}
    D -->|"Application-owned"| E["Trusted template ID and fixed source"]
    D -->|"User-authored allowed"| F["Restricted DSL / validated AST"]
    E --> G["Bounded render coordinator"]
    F --> G
    G --> H["Sandbox / worker + budget"]
    H --> I["Bounded output serializer"]
    I --> J["HTML/email/PDF/export sink"]
    K["CPU/memory/time/IO/concurrency limits"] -.-> H
    L["Output bytes + destination policy"] -.-> I
```

### 3.2. Các điểm chưa tin cậy

Dữ liệu có thể đến từ:
- HTTP body/query/form, user profile text và product descriptions.
- CMS hoặc email template do non-admin contributors soạn.
- Rich HTML/Markdown fields và document attachments.
- Row từ DB vốn do user nhập trước đó.
- Third-party API/webhook và queue events.
- Template ID/partial name/locale/theme do client chọn.
- Collection size, nested relationships và references.
- Helper arguments hoặc external URLs.
- Nội dung RAG/LLM có text trông giống template syntax.

**Internal network/DB không biến data thành trusted template source.**

### 3.3. Quyền điều khiển cần được mô tả tách biệt

| Khả năng | Ai nên sở hữu | Nếu client tự chọn |
|---|---|---|
| Template source | App hoặc privileged reviewed author | SSTI, unsafe code, CPU DoS |
| Template ID | Client có thể chọn từ server allowlist | Truy cập template không được phép |
| Data variables | Client cung cấp trong typed schema | Oversized input/type confusion |
| Helper/filter registry | Server-only | File/DB/network execution, expensive calls |
| Partial/include path | Server-managed IDs | Traversal/recursion/remote includes |
| Loop count | Derived from bounded collections | Unbounded iterations/output |
| Output format | Approved enum | Unexpected renderer/process |
| Destination | Trusted workflow/recipient policy | SSRF/exfiltration |
| Resource budget | Operator policy | User bypass `noLimit=true` |
| Compilation cache key | Server-validated identity + version | Cache flooding/tenant crossover |

### 3.4. Vùng tin cậy và actor rights

Một user có thể được gửi `displayName` nhưng không được định nghĩa `render_template` source. Một tenant admin có quyền chọn custom brand layout chưa chắc có quyền tạo arbitrary Python/JVM/JavaScript expressions. Với custom templates, phải có **role/capability riêng** và giới hạn scope, không coi "user là admin" là đủ để trao engine-level runtime quyền rộng.

## 4. Phân loại tài nguyên và ngân sách

### 4.1. Tài nguyên cần đo

| Resource | Vì sao có thể vượt | Control chủ yếu |
|---|---|---|
| Input bytes | Body/file rất lớn | Ingress/body byte cap trước parser |
| AST nodes | Source có nhiều expression/blocks | AST node/depth/length budget |
| Parse/compile time | Template phức tạp, nhiều includes | Compile timeout/isolation/cache |
| Loop iterations | Collection lớn/nested loops | Loop budget/capped collections |
| Recursion/include depth | Self-referential partials/macros | Include graph acyclicity/depth limit |
| Output bytes/chars | Loop hoặc huge string expansion | Streaming/output byte cap |
| CPU time | Expressions, filters, regex | Process CPU quota, bounded operations |
| Wall-clock | I/O, lock, slow helper | Request/job deadline, interruptible dependencies |
| Memory/RSS | Intermediate objects, output buffering | Worker memory limit, stream/chunk |
| DB queries | Template helper N+1 | Batch/prefetch and query-count cap |
| Network calls | URL/image helpers | Allowlisted destinations, call cap/timeout |
| File handles/temp | PDF/email attachments | OS/container/file quotas + cleanup |
| Concurrency | Many render jobs | Admission control, per-tenant semaphore |
| Cache entries/bytes | Unique templates/partials | Bounded TTL/LRU/cache partition |
| Queue depth/retries | Async preview/export overload | Backpressure, max backlog, idempotency |
| Token usage | LLM-generated template/docs | Prompt/output token ceilings, tool permissions |

### 4.2. Render budget là hợp đồng rõ ràng

Ví dụ *khái niệm* cho email preview:

```yaml
operation: "preview-notification"
template_source: "server-owned"
limits:
  input_bytes: 32768
  variable_count: 24
  max_collection_items: 200
  max_ast_nodes: 300
  max_include_depth: 4
  max_output_bytes: 65536
  wall_deadline_ms: 1200
  max_parallel_per_tenant: 3
  max_db_calls: 0
  max_network_calls: 0
policy:
  on_limit: "reject-with-safe-error"
  on_unknown: "deny"
```

Những con số **không phải khuyến nghị mặc định**; đặt bằng load testing và business requirements. `wall_deadline_ms` không có tác dụng nếu renderer không hỗ trợ hủy an toàn hoặc không được cô lập.

### 4.3. Ngân sách theo phân đoạn

Đặt `B_total` cho toàn request gồm fetch/parse/compile/render/postprocess và export. Không nên cấp mỗi phase toàn bộ `B_total` nếu chúng có thể chạy nối tiếp hoặc song song.

```text
B_total = request envelope
  ├─ parse + structural validation
  ├─ compile/cache lookup
  ├─ evaluate/render
  ├─ output formatting/sanitization
  └─ PDF/email/storage adapter
```

**Elapsed time, CPU, memory và output bytes là các đại lượng khác nhau**, không cộng trực tiếp thành một con số. Cần nhiều giới hạn độc lập và kiểm tổng workload.

### 4.4. Budget tenant/fairness

Một tenant có thể chiếm tất cả render workers bằng nhiều jobs vừa dưới ngưỡng. Ngoài per-render budget cần:
- Max concurrent jobs/tenant.
- Per-tenant queue depth và token bucket/rate.
- Fair scheduling, priority tiers và bulkheads.
- Server-level saturation/circuit breaker.
- Admission rejection trước expensive compilation.
- Measurement để tránh noisy-neighbor starvation.

### 4.5. Không chỉ chặn đầu vào dài

Một template source 100 ký tự vẫn có thể tạo output rất lớn qua loops; một payload JSON nhỏ chứa key tham chiếu tới collection DB lớn. Vì vậy **input byte limit là cần nhưng không đủ**. Phải xét factor mở rộng của operation và limits ở mọi boundary.

## 5. Bảng điều tra: triệu chứng nào gợi ý resource exhaustion?

| Triệu chứng | Khả năng cần kiểm | Không nên suy ngay |
|---|---|---|
| CPU gần 100% trong render | Loops, filters, regex, compilation storm | Chắc chắn có attacker |
| RSS tăng theo mỗi preview | Output buffering, cache growth, leak | Chỉ do template source |
| Latency p99 tăng | Concurrency/I/O/query amplification | Timeout setting tự chữa |
| Cùng template ID compile lặp | Cache miss, invalidation, environment per request | Mọi cache đều nên giữ vô hạn |
| Số DB calls ∝ số rows output | Template N+1 helper | SQL injection đã xảy ra |
| HTML/PDF output cực lớn | Unbounded loop/stream | Input lớn mới gây vấn đề |
| Worker OOM kill | Memory limit hoạt động nhưng workload vượt | Toàn hệ thống đã an toàn |
| Queue backlog và retry storm | Admission/retry/worker saturation | Mọi request đều hợp lệ |
| Nhiều unique cache keys | User-controlled template compilation/cache flood | Cache chỉ cần tăng memory |
| Hết thời gian client nhưng CPU vẫn cao | Non-cancellable render | Đã “kill” server render |

Một case có thể là performance bug thuần túy hoặc abuse có chủ ý; không suy động cơ tấn công từ một biểu đồ. Quan sát **reachability, input provenance, runtime profile và effects**.


## 6. Thiết kế phòng vệ theo ranh giới template source và data

### 6.1. Ưu tiên template do ứng dụng sở hữu

Thay vì:

```python
# Không an toàn khi user_text là template source.
template = engine.from_string(user_text)
return template.render(context)
```

hãy dùng:

```python
# Ý tưởng: template source do ứng dụng kiểm soát.
template = engine.get_template("notification.html")
return template.render(display_name=user_text)
```

Trong ví dụ thứ hai, `user_text` là **giá trị được bind**; nó không được engine compile như template source. Khi render HTML còn cần autoescape đúng context và giới hạn output/time/memory; việc dùng `get_template` không tự chống mọi DoS.

### 6.2. Nhận template ID, không nhận source tùy ý

API contract:

```json
{
  "templateId": "welcome-email-v2",
  "variables": {
    "displayName": "O'Connor & Co."
  }
}
```

Service kiểm:
1. Actor được preview/send loại template đó không?
2. Template ID có trong allowlist của operation/tenant không?
3. Input variables có đúng **schema, count, type, length** không?
4. Template source/partials đã được review và versioned?
5. Ngân sách render/outputs và destination có được enforce?
6. Đã kiểm attachment/recipient/content policy nếu thực hiện send?

Đừng để client gửi `{"templateSource":"...","disableLimits":true}` rồi dùng nguyên cấu trúc đó.

### 6.3. Khi sản phẩm bắt buộc hỗ trợ user-authored templates

Một hệ thống SaaS có thể thật sự cần custom email layouts, invoice templates hoặc document themes. Khi đó cần **separate trust tier**, không dùng cùng environment/capability như server-owned templates:

- Chọn **restricted template language** có tính biểu đạt vừa đủ cho nghiệp vụ.
- Parse source thành AST và validate allowed constructs.
- Không expose host runtime objects, arbitrary properties, class reflection, filesystem hay process APIs.
- Cho phép loops chỉ trên **bounded collections**; hạn chế nested loops.
- Cấm/dùng registry cố định cho includes/partials.
- Chỉ expose helpers/filters thuần (pure) và đã đo chi phí.
- Không cho arbitrary calls/network/DB từ template.
- Compile/render trong isolated worker có CPU/memory/time/output quotas.
- Tách permissions quản trị template khỏi quyền gửi/export thực tế.
- Kiểm HTML output encoding/sanitization độc lập với execution budget.

**Vẫn giữ quyền duyệt/quản lý template theo actor/tenant**: engine sandbox không thay authorization.

### 6.4. Không dựa vào blacklist cho phép toán

Blacklisting những chuỗi như `import`, `eval`, `__class__` hoặc dấu ngoặc không thể đại diện cho toàn bộ expression grammar; còn làm hỏng text hợp lệ. Bảo vệ tốt hơn là **chọn DSL có tập toán tử hữu hạn**, bind values và disable capabilities ngay từ API.

### 6.5. Template source “nội bộ” vẫn cần review

Source do application deploy có thể:
- Lặp nested collections không giới hạn.
- Gọi ORM lazily trong template.
- Recursively include partials.
- Render JSON/HTML từ graph data rất lớn.
- Tham chiếu remote images khiến PDF renderer fetch.
- Tạo output khổng lồ trong batch job.

Do đó data/input cardinality, query budgeting, static template linting và runtime resource limits **vẫn cần** ngay cả khi không có SSTI.

## 7. Hạn chế input và variable graph

### 7.1. Từ chối sớm, trước parse/render

Bảo vệ theo thứ tự:

```text
network bytes
  → body size / compression limits
  → parser type/depth/object quotas
  → typed field schema
  → source ownership/operation authz
  → bounded context collections
  → template compile/evaluate budget
  → bounded output/post-processing
```

Một application dùng JSON body parser không tự quyết định collection trong DB sau đó có bao nhiêu rows. Mỗi boundary cần limit theo loại tài nguyên của mình.

### 7.2. Kiểm type chính xác cho các trường nhạy cảm

Ví dụ `limit` phải là integer trong `[1, 200]`, không chấp nhận list/object hoặc boolean do ngôn ngữ coi `True` là subclass của `int`.

```python
def bounded_page_size(raw: object, *, maximum: int = 200) -> int:
    if type(raw) is not int:
        raise ValueError("PAGE_SIZE_MUST_BE_INTEGER")
    if raw < 1 or raw > maximum:
        raise ValueError("PAGE_SIZE_OUT_OF_RANGE")
    return raw

assert bounded_page_size(25) == 25
```

Giới hạn theo API contract; nếu HTTP query trả string, phải có parser/conversion rõ, không tự dùng truthiness/implicit coercion.

### 7.3. Bounded collections trước vòng lặp

```python
def bounded_items(items: list[dict], maximum: int = 200):
    if type(items) is not list:
        raise ValueError("ITEMS_MUST_BE_LIST")
    if len(items) > maximum:
        raise ValueError("TOO_MANY_ITEMS")
    return items
```

Đây là kiểm **top-level list**, không giới hạn depth/bytes của từng object. Production cần schema validator cho mọi item và tổng số bytes/strings. Với một iterable/generator có thể được lazy-evaluate, **không gọi `list(items)` vô hạn rồi mới đếm**; cap từ data source/iterator trước khi materialize.

### 7.4. Tránh đưa ORM models/lazy relationships trực tiếp vào context

Thay vì truyền một object graph có thể trigger DB queries khi template đọc property:

```text
account.customer.orders.items.product.owner...
```

hãy xây **flattened, immutable, typed view model** chứa đúng các fields/collections được phép, đã được load theo query plan với pagination và quotas. Template không nên tự quyết định truy cập relationships nào.

### 7.5. String growth và canonicalization

Một free-text field có thể chứa Unicode nhiều byte; quota **ký tự** và **UTF-8 bytes** khác nhau:

```python
value = "Xin chào 🌿"
chars = len(value)
bytes_utf8 = len(value.encode("utf-8"))

assert bytes_utf8 >= chars
```

Nếu output cap tính bytes, phải đếm đúng encoding thực tế của sink. Không ASCII-strip tên tiếng Việt/emoji để phòng DoS; dùng giới hạn có hợp đồng rõ và safe serializer.

### 7.6. Tính kích thước của structured input

Một document JSON nhỏ có thể lồng sâu nhiều levels; một list nhỏ có item string dài; một URL tham chiếu image/PDF lớn. Vì thế cần nhiều quotas:
- Raw body bytes.
- JSON object/list depth, field count.
- Individual string bytes/grapheme count nếu UX yêu cầu.
- Number/decimal bounds.
- Number of template variables.
- Collection sizes/tổng items.
- Attachment count/bytes, URL fetch budget.
- Maximum output bytes.

**Một quota đơn không đại diện toàn bộ chi phí.**

## 8. AST và static analysis khi cho custom templates

### 8.1. Giới hạn biểu diễn cú pháp

Khi template source có thể sửa bởi untrusted author, parse thành AST rồi xét:

- Tổng AST nodes.
- Expression depth và nesting depth.
- Số loop nodes, number of nested loops.
- Imports/includes/partials and dependency graph.
- Macros/functions/call expressions.
- Dynamic property/attribute lookup.
- Filters/helpers và argument types.
- Literals lớn hoặc string multiplication/concatenation patterns.
- References có thể là recursive/self-reference.

Tập cho phép phụ thuộc engine và use case. **Không thể khẳng định “AST có dưới 500 nodes thì an toàn”**, vì một node gọi helper đắt vẫn có thể tốn CPU/network lớn.

### 8.2. Chặn recursion/cyclic partial dependencies

Ví dụ dependency graph:

```text
invoice.html
 ├─ header.html
 ├─ line-items.html
 └─ footer.html
```

Hệ thống nên xác minh:
- Partials tồn tại trong registry do server kiểm soát.
- Không có cycle `A→B→A` trừ khi engine có recursion hữu hạn được chính sách cho phép.
- Max include depth và total includes.
- Template versions/tenant scope tương thích.
- Compile cache không lưu vô hạn mỗi combination.
- Dynamic include name từ user chỉ map qua allowlist.

### 8.3. Ước lượng chi phí static chỉ là bước sàng lọc

Với một custom DSL có `for item in items`, static analyzer có thể biết biến `items` bị cap 200; hai vòng nested có upper bound 40.000 iterations trong trường hợp xấu. Tuy nhiên:
- Helpers có thể tạo thêm collections.
- Filtering/sorting có complexity khác nhau.
- Layout engine/PDF conversion có chi phí phi tuyến.
- Output per iteration có thể lớn.
- Data source access có thể bị lazy-load.

Static analysis giúp **reject obvious high-risk structures**, nhưng runtime quotas và isolation vẫn bắt buộc.

### 8.4. Không “làm sạch” source bằng xóa từ khóa

Nếu custom template chỉ được phép placeholders và conditional blocks, nên triển khai parser strict cho DSL đó. Không dùng regex xóa từ `import`, `exec` hoặc `while` khỏi một template engine có grammar phức tạp, vì có bypass và false positives.

### 8.5. Phase separation

```text
trusted author/template source?
  → syntax parse
  → AST structural policy
  → dependency graph check
  → static cost estimate
  → compile under quota
  → render with bounded data under runtime quota
  → output serializer and destination policy
```

Một lỗi ở bất kỳ phase nào phải trả **controlled error**, không tự fallback sang unrestricted interpreter.

## 9. Loop iteration budget, nesting và amplification

### 9.1. Phức tạp tăng theo số vòng

Một template có hai vòng lặp trên collection kích thước \(n\) và \(m\) có thể có số lần xử lý xấp xỉ \(n \times m\). Ba vòng có thể tăng tới \(n\times m \times k\) trước cả khi kể chi phí filters và output.

Nếu user chỉ có quyền chọn biến nhưng collection được load từ DB rất lớn, vẫn có thể kích hoạt khuếch đại computation.

### 9.2. Tính budget theo **số thao tác**, không chỉ output

Một template có thể chạy nhiều vòng nhưng gần như không sinh output. Do đó output size cap **không đủ** để chặn CPU exhaustion.

Một custom evaluator/DSL có thể duy trì `remainingSteps`, giảm mỗi khi:
- Thực thi node.
- Enter loop iteration.
- Call allowed helper/filter.
- Resolve partial/include.
- Lookup bounded field (nếu chi phí lớn).
- Generate output chunk.

**Step counter phải nằm trong engine/evaluator đáng tin**, không phải một field mà template tự khai.

### 9.3. Budget truyền xuống nested partials

Nếu mỗi partial có budget `1000` nhưng parent gọi partial 1000 lần, tổng có thể tới một triệu operations. Vì thế child nên chia sẻ **cùng budget object/cancellation context** với parent; không reset quota ở mỗi include.

### 9.4. Kiểm collection ở nguồn

Một lựa chọn tốt là phân trang/preload:
- Database query có bounded `LIMIT`.
- Repository chỉ trả đúng columns/relationships cần.
- Service enforce per-report item cap.
- Template chỉ iterate model đã được cấp.
- Nếu output cần dài hơn, dùng batch export/chunking với job quotas thay vì render một HTTP response khổng lồ.

### 9.5. Mở rộng ra helper calls

Một vòng 100 items với helper mỗi item gọi 1 HTTP request tương đương 100 outbound calls. **I/O budget** cần riêng, ngay cả khi loop count thấp. Ưu tiên batch prefetch, memoization trong scope hoặc đưa data fetching ra ngoài template.


## 10. Giới hạn output: size, streaming và xử lý trước khi commit response

### 10.1. Vì sao output cap là bắt buộc?

Một renderer có thể nhận input 1 KB nhưng xuất HTML hàng trăm MB. Nếu server:
1. Render toàn bộ vào một string.
2. Chuyển string thành bytes.
3. Kiểm kích thước.
4. Trả lỗi nếu quá lớn.

thì memory đã được cấp phát **trước bước giới hạn**. Cần reject sớm theo budget có thể tính được hoặc **render vào bounded sink** trong runtime có isolation.

### 10.2. Bounded writer

Một custom template evaluator nên ghi vào writer có `remainingOutputBytes`. Writer từ chối **trước khi thêm chunk vượt ngân sách**:

```python
class OutputLimitExceeded(Exception):
    pass

class BoundedBytes:
    def __init__(self, max_bytes: int):
        if type(max_bytes) is not int or max_bytes < 0:
            raise ValueError("INVALID_OUTPUT_BUDGET")
        self.max_bytes = max_bytes
        self.data = bytearray()

    def add(self, chunk: str) -> None:
        # Chỉ nhận chunk đã được engine/encoder tạo ra.
        if not isinstance(chunk, str):
            raise TypeError("EXPECTED_TEXT")
        encoded = chunk.encode("utf-8", errors="strict")
        if len(encoded) > self.max_bytes - len(self.data):
            raise OutputLimitExceeded("OUTPUT_BUDGET_EXCEEDED")
        self.data.extend(encoded)

    def finish(self) -> bytes:
        return bytes(self.data)

def test_writer_rejects_oversize():
    writer = BoundedBytes(8)
    writer.add("Xin")  # 3 UTF-8 bytes
    try:
        writer.add(" chào")  # 6 UTF-8 bytes
    except OutputLimitExceeded:
        pass
    else:
        raise AssertionError("Output budget expected")
    assert writer.finish() == b"Xin"
```

**Giới hạn ví dụ:** Chunk string đã được tạo **trước** `add` và được encode thành bytes một lần, nên nếu engine tạo một chunk rất lớn, memory vẫn có thể tăng trước khi writer reject. Bounded writer là **một lớp**, không thay evaluator step budget hoặc process memory cap.

### 10.3. Dùng streaming nhưng vẫn tránh partial response

Streaming giúp giảm peak memory khi engine có output chunks nhỏ. Tuy nhiên:
- Không gửi thẳng chunks tới HTTP client nếu business yêu cầu **all-or-nothing**; nếu quota bị vượt sau khi đã gửi một phần, không thể thu hồi dữ liệu.
- Với output nhỏ/vừa, buffer bằng bounded writer rồi commit response sau khi render thành công.
- Với output lớn có chủ đích, dùng object storage temp artifact, quotas và **atomic publish** sau khi render/scan đạt; discard temp nếu fail.
- Giới hạn tổng bytes từ **mọi partials**, không reset mỗi helper.
- Đếm đúng bytes sau output encoding (UTF-8/HTML/PDF/CSV), và tính thêm format converter overhead.

### 10.4. Chunking không tự ngăn CPU DoS

Một generator có thể treo **trước yield đầu tiên**. Một filter có thể tạo list khổng lồ rồi yield một string. Vì thế streaming cần kết hợp CPU/wall deadline, memory cap và restrictions cho operations.

### 10.5. Output truncation không phải luôn là phản ứng an toàn

Với HTML/PDF/JSON/CSV, cắt byte tùy ý có thể:
- Tạo invalid encoding, unclosed HTML hoặc JSON malformed.
- Bỏ lỡ closing delimiters trong escaping context.
- Khiến user hiểu nhầm báo cáo đầy đủ.
- Tạo file hỏng hoặc artifacts khó phân tích.

Khi vượt budget, thường nên **abort và trả error có kiểm soát**, không gửi partial structured output; nếu API hỗ trợ partial results, phải có explicit `truncated=true` contract và serializer đúng định dạng.

## 11. Jinja2: server-owned templates, typed context và output budget

### 11.1. Một môi trường template giới hạn source

Ví dụ Jinja2 với **template do app sở hữu**, không nhận source tùy ý:

```python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

env = Environment(
    loader=DictLoader({
        "notice.html": (
            "<h1>Xin chào {{ name }}</h1>"
            "<ul>{% for item in items %}"
            "<li>{{ item }}</li>"
            "{% endfor %}</ul>"
        )
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
    cache_size=64,
)
```

Ý nghĩa:
- `DictLoader` là một registry tĩnh **do code định nghĩa**.
- `autoescape` phục vụ HTML output grammar, **không phải** CPU/DoS limit.
- `StrictUndefined` giúp phát hiện missing variables, không ngăn mọi expensive expressions.
- `cache_size` giới hạn một số cache behavior của environment **theo Jinja2 version/config**, không phải quota tổng heap hoặc toàn bộ template cache ở hệ thống.
- Template có loop nhưng collection `items` phải **được cap ở service**.

### 11.2. Kiểm context trước khi render

```python
def validate_notice_context(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("INVALID_CONTEXT")
    if set(payload) != {"name", "items"}:
        raise ValueError("UNEXPECTED_CONTEXT_FIELDS")

    name = payload["name"]
    items = payload["items"]

    if not isinstance(name, str) or not (1 <= len(name) <= 100):
        raise ValueError("INVALID_NAME")

    if type(items) is not list or len(items) > 20:
        raise ValueError("TOO_MANY_ITEMS")

    for item in items:
        if not isinstance(item, str):
            raise ValueError("INVALID_ITEM_TYPE")
        if len(item.encode("utf-8", errors="strict")) > 256:
            raise ValueError("ITEM_TOO_LARGE")

    return {"name": name, "items": list(items)}
```

Nếu nghiệp vụ cho phép một user name có độ dài tính theo graphemes thay vì code points, hãy chọn và thực thi contract tương ứng. Demo chưa xét mọi Unicode scalar/control characters; cần policy field-specific, không xóa tiếng Việt hay dấu câu tùy tiện.

### 11.3. Render qua output sink có giới hạn

```python
def render_notice_bounded(payload: object, max_output_bytes=16_384):
    context = validate_notice_context(payload)
    template = env.get_template("notice.html")
    writer = BoundedBytes(max_output_bytes)

    for chunk in template.generate(**context):
        writer.add(chunk)

    return writer.finish()
```

Đây là **đường render bounded output** sau context validation. Nó **chưa** đặt CPU/wall-clock/memory limit thực, vì Jinja2 có thể mất nhiều thời gian hoặc tạo chunk quá lớn trước `yield`. Để chống DoS với template source không tin cậy, phải chạy trong isolated worker/sandbox với limits và cancellation thực sự. Với source code do app sở hữu, vẫn phải xét helper cost và concurrency.

### 11.4. Tests minh họa

```python
def test_html_escaping_and_unicode():
    html_bytes = render_notice_bounded({
        "name": "O'Connor & <b>Trà</b>",
        "items": ["Cam", "Táo"],
    })
    html = html_bytes.decode("utf-8")
    assert "O&#39;Connor" in html or "O&#x27;Connor" in html
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html

def test_items_budget_before_render():
    try:
        render_notice_bounded({
            "name": "An",
            "items": ["x"] * 21,
        })
    except ValueError as err:
        assert str(err) == "TOO_MANY_ITEMS"
    else:
        raise AssertionError("Expected item budget rejection")

def test_output_budget():
    try:
        render_notice_bounded({
            "name": "An", "items": ["x" * 100] * 20,
        }, max_output_bytes=64)
    except OutputLimitExceeded:
        pass
    else:
        raise AssertionError("Expected output budget exceeded")
```

**Lưu ý:** Cách escape ký tự apostrophe tùy engine/version/context; test quan trọng là text trở thành HTML data, không tạo DOM node hoặc script. Với security regression quan trọng, kết hợp browser DOM test và sink-specific assertions. Unit tests trên đây **chỉ là ví dụ**, chưa được chạy trong Step 4.

### 11.5. Nếu user được phép sửa template source

`Environment.from_string(user_template)` với `SandboxedEnvironment` **không đủ** để hứa không có SSTI/DoS trong mọi cấu hình. Jinja2 sandbox là một cơ chế giảm quyền truy cập attributes/callables tùy phiên bản, nhưng nó không bảo đảm bounded CPU/memory/output và còn chịu ảnh hưởng của exposed helpers. Cần DSL/source validation, isolation, resource budget và runtime tests riêng.

### 11.6. Template source người dùng có thể ảnh hưởng compile cache

Một hệ thống cho phép lưu nhiều custom template versions sẽ cần quota:
- Templates per tenant.
- Compiled entries và tổng bytes.
- Source length/nodes.
- Compilation rate và timeouts.
- Version history/retention.
- Idle eviction.
- No cache poisoning/trust crossover giữa tenants.

Không gộp mọi compiled user template vào một cache vô hạn trong API process.

## 12. Timeouts, CPU limits và cancellation: ba cơ chế khác nhau

### 12.1. Wall deadline không phải CPU quota

Một deadline 1 giây đo **thời gian trôi qua**. Trong một giây, renderer có thể chiếm toàn bộ một CPU core; nếu có 100 renders đồng thời, tổng CPU consumed vẫn lớn.

Ngược lại, một render đợi external API 5 giây có thể dùng ít CPU nhưng giữ worker slot, connection pool và memory. Cần cả:
- Wall-clock deadline.
- CPU budget khi môi trường hỗ trợ.
- Memory/RSS cap.
- Concurrency/rate admission limits.
- External dependency timeouts.

### 12.2. Timeout phía HTTP client không dừng tác vụ phía server

Nếu browser hoặc reverse proxy đóng kết nối sau 5 giây nhưng server vẫn đang render, workload vẫn có thể tiếp tục. Đừng dùng request timeout làm **biện pháp duy nhất** để kill render.

Request cancellation phải đi tới render worker; engine/process không hỗ trợ cooperative cancellation thì cần **process-level termination** trong môi trường có quota.

### 12.3. JavaScript synchronous render và event loop

Một `Promise.race([renderPromise, timeoutPromise])` không thể bảo đảm ngắt CPU-bound synchronous template rendering nếu công việc đang khóa event loop. Timer cũng không chạy đúng hạn trong cùng event loop đang bị chiếm.

Một worker thread có thể giúp tách event loop; tuy nhiên thread termination, heap limits, native add-ons và shared process behavior có khác biệt. Với nguồn không tin cậy/risk cao, **separate process/container** có OS-level resource limits thường cho isolation rõ ràng hơn.

### 12.4. Python async timeout không tự ngắt synchronous render

`asyncio.wait_for` hủy coroutine theo cooperative semantics. Nếu renderer chạy mã synchronous/blocking không nhường control, deadline không tự giải phóng CPU hoặc memory đang dùng. Có thể dùng process worker bị supervised terminate/kill theo deadline, kết hợp timeouts ở các I/O adapters.

### 12.5. Biên thời gian thực thi

```text
request deadline
  ├─ parse/validation ≤ budget A
  ├─ template compile ≤ budget B
  ├─ renderer execution ≤ budget C
  └─ output finalize/persist ≤ budget D
```

Một task có thể có cả deadline toàn request và deadline theo phase. Nếu downstream có retries, total deadline phải bao gồm retries/backoff; không reset budget vô hạn ở mỗi lần thử.

### 12.6. Deadline expiration phải đi kèm cleanup

Khi timeout:
- Dừng hoặc hủy render worker.
- Giải phóng semaphore/concurrency slot.
- Bỏ temp file/partial artifact chưa publish.
- Hủy downstream DB/network calls nếu API hỗ trợ.
- Không retry ngay lập tức vô hạn.
- Trả stable error code; tránh leak stack trace/secret.
- Ghi telemetry phân biệt deadline và application validation rejection.

**Không claim timeout đã stop process** nếu không có evidence worker lifecycle/termination thực tế.

## 13. Process/container isolation cho user-authored templates

### 13.1. Tại sao phải cô lập?

Một template engine có quyền đọc host objects hoặc gọi helpers đắt có thể làm render process:
- Chiếm CPU lâu.
- OOM và khiến API process chết.
- Mở nhiều files/sockets.
- Đọc dữ liệu không được phép nếu sandbox sai.
- Tiếp tục chạy sau client disconnect.

Không nên cho untrusted template source chạy trong cùng **long-lived, privileged web worker** với API phục vụ các tenants khác.

### 13.2. Kiến trúc supervisor → render worker

```mermaid
flowchart LR
    A["Authenticated request"] --> B["Schema + source policy"]
    B --> C["Admission / tenant quota"]
    C --> D["Renderer supervisor"]
    D --> E["Short-lived isolated worker"]
    E --> F["Bounded result channel"]
    F --> G["Atomic publish or HTTP response"]
    H["CPU, RAM, pids, FD, network, FS caps"] -.-> E
    I["Deadline + termination"] -.-> D
```

Supervisor nhận typed job, áp deadline, quan sát worker state, kiểm output bytes và chỉ publish result sau khi đủ contract. Worker không được tự quyết định limit hoặc mở network/FS ngoài policy.

### 13.3. Những controls OS/container thường hữu ích

- **CPU quota/limit:** tránh một tenant chiếm toàn bộ CPUs.
- **Memory limit:** giới hạn heap/RSS và giữ web API khỏi OOM chung.
- **Process count/threads/FD quotas:** hạn chế spawn/descriptor abuse.
- **Filesystem isolation:** read-only root, temp quota, không mount secrets không cần.
- **Network policy:** deny egress khi render không cần; allowlist khi use case thật sự cần.
- **Seccomp/AppArmor/least privilege** trên Linux, hoặc tương đương theo nền tảng.
- **Resource deadline:** supervisor terminate/kill worker khi vượt, thu cleanup.
- **Output channel limit:** bounded IPC/message size, không tin worker tự báo `bytesGenerated`.

Các cơ chế này phụ thuộc OS/container runtime và privileged configurations; không có template engine nào tự thay được security policy ở lớp hạ tầng.

### 13.4. Memory cap có thể tạo OOM nhưng không tự là graceful error

Một OOM kill giới hạn blast radius nếu worker cô lập, nhưng cần:
- Supervisor biết worker kết thúc bất thường.
- Không publish partial output.
- Giải phóng quotas/queue slots.
- Không retry storm với cùng payload.
- Ghi reason code và metrics có giới hạn.
- Triage nếu nhiều OOMs tới cùng source/tenant.

Nếu memory limit đặt lên **cả API process** thay vì worker riêng, OOM có thể làm mất nhiều requests; đánh giá failure domain.

### 13.5. Không truyền secrets vào render worker

Nếu nhiệm vụ chỉ là render notification từ typed context, worker không cần cloud admin credentials, database write access, internal API keys hay private file mounts. **Least privilege** hạn chế tác hại nếu engine có sandbox escape hoặc code-injection bug.

### 13.6. Nên chặn network trong template renderer

Template không nên tự fetch remote URLs. Nếu cần ảnh/asset, service prefetch qua URL policy/asset service với SSRF/size/time limits, rồi truyền **server-owned asset IDs hoặc bounded blobs** tới worker. PDF/HTML-to-PDF converters có thể fetch remote resources/links nếu cấu hình cho phép; phải xác minh và cô lập.

## 14. Helpers, filters và extension points: chi phí ẩn

### 14.1. Helpers là một API thực thi

Nhiều template engines hỗ trợ filters/helpers/custom tags. Một helper có thể gọi database, tính toán regex, định dạng ngày, fetch API hoặc render nested template. Nếu exposure không kiểm soát, template author có thể biến nó thành công cụ tốn tài nguyên hoặc truy cập quá quyền.

Đặt:
- Registry **server-owned**.
- Tập functions hữu hạn/pure nếu có thể.
- Typed arguments/range/size quotas.
- Per-helper wall/CPU budget.
- Max helper invocations per render.
- No implicit network/DB access khi không cần.
- Structured failures và cancellation.

### 14.2. N+1 queries trong template

Anti-pattern:

```text
for each item in invoice.items:
    render {{ lookupPrice(item.id) }}
```

Nếu 1.000 items tạo 1.000 DB queries, endpoint có thể gây database saturation dù template source đáng tin. Thay bằng service prefetch/batch query và truyền price map/flat view model đã được kiểm permission.

### 14.3. Regex performance/complexity

Một helper `matches(pattern, text)` để user chọn arbitrary pattern có thể có regex engine-specific worst-case costs. Biện pháp:
- Không nhận untrusted regex nếu nghiệp vụ chỉ cần prefix/exact/substring.
- Dùng allowlisted operations và bounded input sizes.
- Chọn regex engine có complexity guarantees khi phù hợp.
- Timeouts/isolation nếu cần xử lý regex phức tạp.
- Test các edge cases bằng input ngắn trong sandbox, không thử payload cực lớn trên production.

### 14.4. Sorting, formatting và locale

`sort` trên collection lớn, số precision rất cao, complex formatting/currency/timezone conversions có thể đắt. Giới hạn collection, numeric ranges và output lengths; tách expensive aggregation ra service/repository có query budget. Không biến template thành nơi thực hiện ad-hoc analytics không giới hạn.

### 14.5. Include/import/helper chaining

Một helper gọi renderer thứ hai, renderer thứ hai gọi partial khác rồi helper thứ ba. Nếu mỗi tầng **reset budget**, tổng có thể vượt xa limit. Truyền cùng `RenderBudget` và cancellation token trong toàn call graph; audit mọi plugin/extension point có đường thực thi.

## 15. Template caching: giới hạn cả thời gian lẫn bộ nhớ

### 15.1. Compile cache giúp hiệu năng nhưng có thể bị lạm dụng

Không có cache: user gửi nhiều template IDs/versions gây CPU compilation storm.

Cache không giới hạn: user tạo nhiều unique keys, giữ compiled templates/AST objects trong heap, dẫn đến OOM hoặc GC pauses.

Cần:
- Maximum entries/bytes.
- TTL hoặc LRU/LFU phù hợp.
- Per-tenant partitions/quotas.
- Canonical cache keys server-owned.
- Version/digest + engine/parser options trong key.
- Cache eviction telemetry.
- Revalidation nếu template source/permissions thay đổi.

### 15.2. Tránh cache key do user tùy ý đặt

`cacheKey = req.body.templateText` làm tăng cardinality và có thể leak thông tin qua cache/log. Tốt hơn dùng key derivation từ `tenant_id + approved_template_id + reviewed_version + engine_config_version`, đảm bảo không cross-tenant. Không đưa bí mật vào keys có thể bị log.

### 15.3. Cache “safe” không thay authorization

Một compiled template đã review ở tenant A không tự được dùng ở tenant B. Mỗi lần render phải kiểm actor/template permissions; cache entry chỉ là artifact compile, không phải một authorization ticket vô hạn.

### 15.4. Cache poisoning và stale source

Nếu user sửa template source nhưng cache vẫn dùng phiên bản cũ hoặc permissions đổi, output có thể không khớp kỳ vọng. Use immutable version IDs, content hash, invalidation policy và canary tests. Không để source text tự khai `trusted=true` để chọn cache entry privileged.

### 15.5. Output caching có thể leak tenant data

Một HTML/PDF result chứa dữ liệu tenant, nếu cache key thiếu tenant/resource/actor scope có thể khiến người khác nhận nội dung. Đây là **authorization/data isolation** risk, không chỉ memory DoS. Cache entries chứa PII phải có access/TTL/redaction policy phù hợp.


## 16. Admission control, concurrency và rate limiting

### 16.1. Per-render limit không thay quota đồng thời

Giả sử mỗi render có giới hạn 1 giây và dùng khoảng 200 MB memory tại peak. Mười renders đồng thời có thể dùng khoảng 2 GB memory trước khi tính server overhead. Nếu requests đến liên tục, queue và retries tăng thêm tải.

Phải kết hợp:

1. **Admission control:** chỉ nhận job khi còn capacity.
2. **Per-render budget:** CPU, wall, memory, steps, output.
3. **Concurrency limit:** tối đa active renders trong pool/tenant.
4. **Queue limit:** max pending jobs và max waiting time.
5. **Rate limit:** requests/tokens/jobs mỗi actor/tenant.
6. **Backpressure:** từ chối/defer trước khi queue phình quá mức.
7. **Cancellation/cleanup:** giải phóng slots ngay khi job thất bại.
8. **Fairness:** một tenant không chiếm tất cả workers.

### 16.2. Semaphore trong cùng process chỉ là một phần

Một in-memory semaphore giới hạn số renders trong **một process**. Nếu có 10 pods, mỗi pod cap 10, tổng có thể lên tới 100 concurrent renders. Cần giới hạn cấp service/tenant thích hợp và phối hợp với queue/worker pool/hạ tầng.

### 16.3. Bounded queue và từ chối có kiểm soát

Khi tất cả slots đang dùng, có thể:
- Trả `429 Too Many Requests` nếu client vượt rate quota.
- Trả `503 Service Unavailable` nếu server hết capacity.
- Đẩy vào background queue nếu nghiệp vụ hỗ trợ, nhưng queue phải có **max depth/TTL**.
- Trả một job ID và trạng thái `QUEUED` có hạn mức polling.
- Dùng admission policy theo priority/tenant SLO.

Không đẩy vô hạn vào Redis/broker và tự coi “HTTP route nhanh” là hệ thống không DoS.

### 16.4. Retry/backoff không tạo storm

Client/server retry có thể làm 1 request lỗi thành 10 jobs. Với template rendering:
- Phân biệt transient dependency error và deterministic invalid template.
- **Không retry** một budget violation (AST/output/iteration) với cùng input/limits mà không có thay đổi hợp lệ.
- Với worker crash/OOM, retry bounded và quarantine khi lặp lại.
- Dùng idempotency keys cho export/send jobs.
- Circuit breaker khi downstream renderer không khỏe.
- Honor `Retry-After` nếu API contract áp dụng, tránh đồng loạt retry.

### 16.5. SLO và capacity planning

Thời gian render trung bình không đủ: p95/p99 và peak memory/CPU rất quan trọng. Đo theo template class/operation, input cardinality và tenant class, không lưu raw secrets trong metric labels.

Một capacity plan nên nêu:
- Worker resource quotas.
- Expected arrival/peak rates.
- Per-render size/complexity limits.
- Queue max/TTL.
- Allowed concurrency per tenant.
- SLO cho previews vs background exports.
- Headroom khi một worker bị OOM/terminate.
- Conditions để circuit-breaker/degraded mode.

### 16.6. Autoscaling có giới hạn

Autoscaling có thể tăng capacity cho legitimate spikes, nhưng một attacker có thể làm tăng chi phí nếu workload không được bound. Giới hạn max replicas/cost budget, rate controls và scale theo metrics phù hợp. **Không coi autoscaling là biện pháp injection/DoS prevention**.

## 17. Background rendering, jobs và idempotency

### 17.1. Render lớn nên là workflow riêng

Một email preview 16 KB có thể trả đồng bộ. Một report PDF dài nhiều trang nên:
- Submit typed export command.
- Authenticated actor và object permissions.
- Estimate/validate complexity.
- Enqueue với per-tenant quotas.
- Worker isolated with deadline/memory/output/file limits.
- Publish completed artifact atomically.
- Download authorization và retention.
- Retry/cancellation/idempotency policy.

Chỉ vì một request chuyển sang background **không có nghĩa tài nguyên đã được giới hạn**. Nó chỉ dời CPU/heap consumption sang worker.

### 17.2. State machine mẫu

```text
NEW
  → VALIDATED
  → AUTHORIZED
  → QUEUED
  → RUNNING
  → FINALIZING
  → COMPLETED

Any state → REJECTED / FAILED / CANCELLED
Repeated deterministic budget failure → QUARANTINED
```

Transitions cần atomic/safe, ghi `job_id` và policy version. Khi worker timeout hoặc OOM, message acknowledgment/requeue không được tạo duplicate exports/emails.

### 17.3. Partial output không được tự publish

Nếu worker tạo `report.tmp` rồi OOM, không phát download URL cho file partial. Dùng temp storage với limited bytes, checksum/schema validation, atomic rename/commit hoặc object-store finalization theo API; cleanup temp artifacts khi fail.

### 17.4. Permissions có thể đổi trong lúc job chờ

Actor được quyền export lúc enqueue chưa chắc vẫn còn quyền lúc worker chạy. Xác định policy:
- Recheck at execution time khi confidentiality yêu cầu.
- Hoặc use approved time-bounded snapshot theo business contract.
- Không lấy `authorized=true` do untrusted queue message gửi làm bằng chứng.

Job payload cũng phải có schema/version/tenant provenance và không chứa arbitrary template/source/helper options từ client.

### 17.5. Hủy tác vụ dài

Một cancel request cần:
- Actor authorized trên job.
- State machine update và idempotent handling.
- Supervisor gửi cancellation/termination tới worker.
- Cleanup temp files/IPC/DB connections.
- Không publish partial artifact.
- Telemetry canceled vs failed vs timeout.
- Không tăng concurrency slot ảo do race.

Nếu một external side effect đã gửi (email, HTTP, storage), không thể đơn giản “undo” bằng cancel flag. Cần compensation/audit theo nghiệp vụ.

## 18. Output format khác nhau, resource profile khác nhau

### 18.1. HTML preview

Nguy cơ:
- Large HTML string.
- Expensive escaping/sanitization.
- DOM size và browser freeze.
- Stored/reflected XSS nếu raw HTML escape hatch.
- Remote images/scripts nếu viewer cho phép.
- SSR hydration state quá lớn.

Cần output byte cap, HTML-safe rendering, CSP/Trusted Types khi thích hợp, safe viewer và browser performance tests. Browser-side rendering cũng có **client resource budget**, không chỉ server CPU.

### 18.2. Email templates

Email có thể có HTML + plaintext alternatives, attachments và inline images. Resource limits phải tính:
- Tổng HTML/text bytes.
- Số recipients/callouts/images.
- Attachment count/bytes.
- External asset fetch.
- Downstream email API time/rate.
- Per-tenant sending budget.
- No send before successful render/approval.

Không gọi email provider khi template render fail giữa chừng. Nếu provider đã nhận email, retry phải idempotent hoặc được deduplicate theo nghiệp vụ.

### 18.3. PDF generation

HTML-to-PDF có thể gọi headless browser hoặc converter: CSS/layout, fonts, images, pagination và JavaScript (nếu bật) tốn CPU/memory khác hẳn HTML rendering. Nguy cơ SSRF qua remote assets, path/file access hoặc font/resource downloads.

Controls:
- Separate worker/container.
- Limit pages/images/bytes/time.
- Disable unnecessary scripts and network.
- Approved local assets, safe URL resolution.
- Memory/CPU/file quotas.
- Temp file cleanup.
- Output file size cap và completion validation.
- Không đưa raw untrusted HTML vào privileged PDF renderer.

### 18.4. CSV/spreadsheet exports

Một template export có thể sinh hàng triệu rows. Cần row/cell/byte caps, streaming với backpressure, concurrency budgets và download authorization. CSV quoting bảo vệ record structure; **spreadsheet formula injection** cần chính sách riêng nếu cell bắt đầu bằng formula-significant prefix theo client. Tránh biến user data thành spreadsheet expression, không chỉ giới hạn file size.

### 18.5. XML/Markdown và các formats có parser thứ hai

Template có thể sinh XML chứa entities/links, Markdown có HTML, YAML/JSON bị parse lại ở downstream. Phải áp serializer/context restrictions và parser security ở sink tiếp theo. Một output đã ở dưới 64 KB vẫn có thể tạo injection khi được interpret lại trong ngôn ngữ khác.

### 18.6. Multimodal và LLM-driven templates

AI có thể sinh template source hoặc nội dung HTML/PDF rồi giao cho renderer. LLM output **không trở thành trusted template source** chỉ vì model có system instruction. Dùng schema/approved template IDs, restrict tools, source-labeled data, AST/size budgets và human review khi cần. Context/token quota riêng với render CPU/heap budgets.

## 19. Đối chiếu engine và điểm đặt giới hạn

Những nguyên tắc sau là **định hướng kiến trúc**, không phải danh sách features/defaults đã xác minh ở mọi phiên bản. Khi triển khai thực tế, xem config/documentation và chạy tests trên phiên bản đang dùng.

| Engine/họ | Rủi ro/resource surface cần review | Control trọng tâm |
|---|---|---|
| Jinja2 | Loops, macros, filters, includes, Python-facing objects | Trusted loader, sandbox khi phù hợp, bounded context, output, process isolation |
| Django template | Loop/filter/custom tags, query lazy-loading | Query prefetch, caps, custom tag review, worker limits |
| Twig | Includes/macros/filters, sandbox extension | Approved loader, safe filters, budgets và isolated render |
| Handlebars | Helpers/partials, block helpers, compilation frequency | Only safe helpers, bounded inputs, precompile/cache limits |
| Mustache | Section expansion, lambdas (nếu implementation có) | Cap collections/partials, review callbacks, output quotas |
| Liquid variants | User templates, for loops, includes/filters | Check version-specific iteration/usage limits, restrict tags |
| FreeMarker | Expression features, loops, includes, object-wrapper exposure | Safe model/wrapper, restricted builtin features, runtime quotas |
| Velocity | Directives, macros, method/property access | Restricted context/events, engine config, isolation |
| Thymeleaf | Expressions, fragment processing, view data | Trusted templates, restricted expressions, bounded model |
| Razor | Compiled views/C# code depending on platform/use | Do not treat arbitrary user code as template; isolate render service |
| Email/PDF custom engine | Remote assets, layout, partials, file output | Network sandbox, output and page/memory quotas |

### 19.1. Jinja2 sandbox không phải resource sandbox

Một sandbox có thể chặn nhiều attribute/callable access pathways, nhưng vẫn có:
- Expensive evaluation từ allowed features.
- Loops trên large collections.
- Output growth.
- Costly allowed filters.
- Cache or memory pressures.

Use process quotas và constrained DSL khi template source không đáng tin. **Không dùng `SandboxedEnvironment` như một dòng code đảm bảo không DoS.**

### 19.2. Handlebars/logic-less không đồng nghĩa không DoS

Dù template syntax hạn chế expression/logic, helpers/partials có thể có tùy biến mạnh, và `each` trên huge input vẫn khuếch đại output. Review custom helpers, prototype/property access behavior theo package/version và limits trên collections/output.

### 19.3. FreeMarker/Thymeleaf/Velocity và object exposure

Các Java template engines có thể truy cập methods/properties tùy configuration/wrappers. Đừng truyền nguyên domain/service/ORM object graph hoặc một object exposing file/network/DB operations. Dùng safe view model và wrapper/engine settings phù hợp phiên bản. Khi nguồn template từ user, cần xem xét **capability restriction cùng OS process isolation**.

### 19.4. Razor và code-compilation boundaries

Một hệ thống cho phép user nhập Razor/C# hoặc arbitrary template code có threat model khác hẳn hệ thống dùng compiled server-owned views. Không gọi untrusted code “chỉ là template”; nó cần policy giống code execution, isolation và permissions thích hợp, hoặc thiết kế một DSL thay thế.

### 19.5. Kiểm định theo phiên bản thực

Các framework có thể đổi defaults về autoescape, include loader, cache, strict variables hoặc sandbox. Không copy configuration online rồi mặc định đúng. Ghi engine/runtime versions, regression corpus và quét mọi extension/helper đã cài.

## 20. Các lỗi trả về và ranh giới dữ liệu

### 20.1. Lỗi resource limit nên có mã ổn định

| Lỗi | Ý nghĩa | Hành động |
|---|---|---|
| `TEMPLATE_TOO_LARGE` | Source vượt byte/node budget | Reject before compile |
| `CONTEXT_TOO_LARGE` | Variables/list/depth vượt quota | Reject before render |
| `TEMPLATE_NOT_ALLOWED` | Không được chọn template source/ID | Permission denial |
| `INCLUDE_DEPTH_EXCEEDED` | Dependency graph vượt limit | Reject/quarantine template |
| `RENDER_STEP_LIMIT` | Evaluation vượt allowed steps | Abort isolated render |
| `RENDER_OUTPUT_LIMIT` | Bytes vượt quota | Abort, do not publish |
| `RENDER_CPU_LIMIT` | CPU quota exceeded | Terminate worker, audit |
| `RENDER_TIMEOUT` | Wall deadline reached | Cancel/kill, cleanup |
| `RENDER_MEMORY_LIMIT` | Worker OOM/limit reached | Fail job, no partial output |
| `RENDER_CAPACITY_EXCEEDED` | Worker/queue slots đầy | 429/503/defer |
| `DEPENDENCY_CALL_LIMIT` | Quá nhiều DB/network/helper calls | Abort, no retry storm |
| `RENDER_FAILED` | Unexpected engine/adapter error | Safe generic error; internal trace redacted |

Mã cụ thể tùy API và hệ thống; không phải chuẩn chung của template engines. Tránh echo raw template source, expression stack, filesystem path, DB query hoặc secrets trong response.

### 20.2. HTTP statuses theo contract

- `400`/`422` cho template/input không hợp contract.
- `403`/`404` nếu actor không có quyền dùng template/resource (theo disclosure policy).
- `413` cho payload quá lớn.
- `429` nếu actor vượt rate/tenant quota.
- `503` nếu service hết capacity hoặc renderer bị tạm ngừng.
- `500` cho lỗi nội bộ không dự đoán; không lộ stack.
- `504` có thể ở gateway khi downstream timeout, nhưng status này không chứng minh job đã bị hủy.

**Không có status code nào một mình bảo đảm no side effect**; cần audit process/job/output.

### 20.3. Fail closed nhưng có degraded behavior hữu ích

Nếu renderer hết quota, có thể cho user:
- Preview metadata/plaintext thay vì full PDF nếu business cho phép.
- Background export với giới hạn/approval riêng.
- Pagination/chunked rendering đúng contract.
- Thông báo giảm số items/templates.
- Re-run khi sửa input với các limits vẫn giữ nguyên.

Không tự chuyển sang unrestricted renderer/legacy endpoint để “cứu UX”. Fallback phải an toàn hơn, không nới quyền.

### 20.4. Logging không làm tăng rủi ro

Một user template có thể chứa secrets, tokens, control characters hoặc HTML. Log:
- Operation/template ID **do server xác định**.
- Tenant class/hashed ID theo privacy policy.
- Limit type/metric, actual vs max.
- Parse/render durations, worker exit reason.
- Source hash/policy version.
- Correlation/tracing IDs được kiểm soát.

Không log raw templates/user variables vào stdout hoặc monitoring SaaS nếu không có data governance approval. Structured logging giúp tránh log injection.

## 21. Monitoring tài nguyên và tình trạng giới hạn

### 21.1. Metrics đề xuất

| Metric minh họa | Mục đích |
|---|---|
| `template_render_total` | Số renders theo operation/engine |
| `template_render_failures_total` | Errors theo reason code |
| `template_render_wall_seconds` | p50/p95/p99 latency |
| `template_render_cpu_seconds` | CPU dùng trong worker |
| `template_render_peak_rss_bytes` | Bộ nhớ peak |
| `template_render_output_bytes` | Kích thước output |
| `template_render_input_bytes` | Kích thước source/context |
| `template_render_iterations_total` | Bước/vòng nếu DSL hỗ trợ instrumentation |
| `template_render_include_depth` | Include nesting observed |
| `template_render_helper_calls_total` | Calls tới helpers theo class |
| `template_render_db_queries_total` | Query amplification |
| `template_render_network_calls_total` | Network helper usage |
| `template_render_concurrent_jobs` | Active render slots |
| `template_render_queue_depth` | Pending jobs |
| `template_render_queue_wait_seconds` | Queue latency |
| `template_compile_cache_entries` | Cache cardinality |
| `template_compile_cache_bytes` | Cache memory |
| `template_compile_cache_evictions_total` | Eviction rate |
| `template_render_oom_total` | Worker OOM/termination |
| `template_render_timeout_total` | Render deadlines exceeded |
| `template_render_worker_health` | Isolation pool health |

Tên là ví dụ, không tự có trong mọi framework. Dùng **labels hữu hạn** như operation/template class/tenant tier/engine version; không đưa template text, raw variable, document ID hoặc user email làm metric label.

### 21.2. Các tương quan cần xem

- CPU p99 tăng cùng với template compile misses?
- Output bytes tăng nhanh trong một template version?
- Queue depth tăng trong khi worker số lượng không đổi?
- Một tenant có nhiều render jobs gần chạm deadline?
- Worker OOM làm web/API process cũng restart?
- Mỗi item hiển thị tạo thêm query?
- Cache memory tăng liên tục theo unique user templates?
- Errors 429/503 tăng nhưng SDK retry gây amplification?
- Sensor/metrics exporter còn hoạt động không, hay dữ liệu bị mất?

### 21.3. Observability phân biệt attempt và effect

Một request bị từ chối vì `TEMPLATE_TOO_LARGE` không chứng minh renderer đã compile. Một `RENDER_TIMEOUT` không tự chứng minh worker đã bị terminate. Một OOM event không tự chỉ ra attacker. Sử dụng lifecycle events:

```text
render_requested
render_validated
render_admitted
render_started
render_limit_exceeded
render_cancel_requested
render_worker_terminated
render_artifact_published
```

Không báo “render finished” nếu artifact chưa commit hoặc user chưa nhận được kết quả theo contract.

### 21.4. Alert và ownership

Alert có thể dựa:
- Render worker OOM hoặc process crash spike.
- API p99 breaches đồng thời queue growth.
- Repeated limit denials theo bounded tenant class.
- Compile cache eviction/miss anomaly.
- Network calls từ renderer đáng lẽ offline.
- Unexpected helper/DB call count.
- Một output artifact vượt size/page limit.
- Worker termination không giải phóng concurrency slot.
- Sensor metrics ngừng cập nhật.

Các thresholds phải được đo/căn chỉnh theo SLO và traffic thực, không áp một số “chuẩn” cho mọi sản phẩm. Gắn owner/runbook, phân biệt security abuse và regression phiên bản.

## 22. Kiểm thử: phải đo cả correctness, security và performance

### 22.1. Test pyramid

| Cấp | Kiểm gì | Oracle |
|---|---|---|
| Schema unit | Input bytes/types/list depth | Reject before compile |
| AST analyzer unit | Nodes/includes/helpers/depth | Reject unsupported grammar |
| Renderer unit | Loop/output quotas | Bounded bytes, deterministic error |
| Isolation integration | Timeout/OOM/worker crash | Worker terminated, no API crash |
| Concurrency integration | Multiple tenants/jobs | Fairness, bounded slots and queue |
| DB adapter integration | N+1 and query count | Bounded queries, tenant authz |
| PDF/email integration | External links/files/sending | No unapproved egress, no partial publish |
| Browser E2E | HTML escaped/data display | No unexpected DOM/script, bounded page |
| Cache/upgrade regression | Source/version/cache keys | No stale cross-tenant results |
| Resilience test | Cancel/retry/provider failure | No leaks/retry storm |
| Observability test | Event semantics | Attempt vs executed/published accurate |

### 22.2. Positive controls và negative assertions

Một test chỉ assert “renderer không trả file” có thể PASS vì test chưa gọi renderer. Cần:
- Valid small template/context produces expected text.
- Valid output reaches bounded sink.
- Too-large context is rejected before template engine.
- Output limit test actually generates chunks up to limit.
- Timeout tests actually start the render worker in isolated staging.
- No partial artifact is published on limit/failure.
- Resources/concurrency slots are released after errors.
- Cross-tenant cache/authz tests have resources that exist in other tenant.

### 22.3. Performance tests phải có môi trường kiểm soát

Không chạy stress tests với large/cyclic/CPU-expensive templates trên production hoặc tenant của người khác. Dùng:
- Sandbox/test tenant và synthetic data.
- CPU/memory/time caps.
- Gradual concurrency ramp.
- Cancel switch/monitoring.
- Reproducible fixture/seed/engine version.
- Small upper bounds khi test logic, chỉ kiểm áp quota lớn hơn trong performance lab được cấp phép.
- No real emails/network/filesystem writes outside test sandbox.

### 22.4. Metrics test không được gộp nhầm

- `INPUT_REJECTED`: parser/schema cap hoạt động, nhưng runtime renderer chưa exercise.
- `RENDER_REJECTED`: renderer budget bị chạm.
- `WORKER_TERMINATED`: isolation supervisor đã dừng worker.
- `OUTPUT_NOT_PUBLISHED`: artifact commit path không xảy ra.
- `VALID_RENDER_PASSED`: allowed path hoạt động, data fidelity/encoding đúng.

Mỗi claim cần đúng evidence. Một test 413 trước controller **không** chứng minh process CPU quota đang hoạt động.


## 23. Ma trận kiểm thử template resource budgets

Bảng sau là **kế hoạch kiểm thử**, không phải kết quả đã chạy.

| Nhóm | Input/tình huống | Expected boundary/oracle |
|---|---|---|
| Source trust | User gửi raw template source vào preview-only API | Không compile nguồn không được phép |
| Source trust | Template ID ngoài allowlist | Rejected before loader |
| Source trust | Template trong tenant khác | Object-level authorization deny |
| Source trust | LLM đề nghị source expression mới | Typed template ID policy deny |
| Parser | Source lớn vượt quota | `TEMPLATE_TOO_LARGE`, no compile |
| Parser | Unsupported syntax/tag | Compile reject, no fallback engine |
| AST | Quá nhiều nodes | Static budget reject |
| AST | Deep nested blocks | Nesting budget reject |
| AST | Recursive include cycle | Reject pre-execution |
| AST | Dynamic include tên không duyệt | No arbitrary file/template load |
| Variables | Empty required context | Controlled schema error |
| Variables | Unknown privileged fields | No authority escalation |
| Variables | String thay cho list | Reject type confusion |
| Variables | 201 items với max 200 | Reject before render |
| Variables | Lazy generator unbounded | Cap before materialization |
| Variables | Nested input object quá sâu | Parser/schema depth reject |
| Variables | UTF-8 Vietnamese/emoji | Data preserved, bytes counted correctly |
| Variables | Quote, ampersand, brackets | Stay data; autoescape correct |
| Execution | Single small valid template | Render success; positive control |
| Execution | Nested loops exceeding step budget | Abort within quota, no side effect |
| Execution | Allowed filter called repeatedly | Helper call cap enforced |
| Execution | Include depth at limit | Supported boundary behavior |
| Execution | Include beyond limit | Controlled error |
| Execution | Slow synchronous helper | Worker deadline/termination |
| Execution | Slow async I/O | Timeout/cancellation, no orphan call |
| Execution | CPU-bound render | CPU cap, isolated failure domain |
| Memory | Intermediate big object | Worker memory cap, parent survives |
| Output | Exactly max UTF-8 bytes | Accept per policy |
| Output | One byte above max | Reject; no partial publish |
| Output | One huge emitted chunk | Process memory cap catches spike |
| Output | Unicode multi-byte boundary | No cut in middle of character |
| Output | Invalid HTML/JSON after abrupt cut | Abort, do not return corrupted partial |
| Output | Huge HTML DOM | Browser-safe degradation, node count budget |
| Output | PDF with many pages | Page/file/CPU caps |
| Output | Email with attachments | Attachment/recipient/byte caps before send |
| I/O | Lazy ORM property per iteration | Query-count cap/batch prefetch |
| I/O | Template-embedded URL | No unrestricted fetch/SSRF |
| I/O | SVG/XML external resource | Deny if not needed, parser isolation |
| Queue | Full render worker pool | Reject/defer before unbounded backlog |
| Queue | One tenant floods short jobs | Per-tenant quota/fairness |
| Queue | Retry of deterministic budget fail | No repeated job storm |
| Queue | Job canceled mid-render | Worker stop + cleanup |
| Queue | Job timed out after temp output | Artifact not published |
| Queue | Permission revoked during wait | Recheck according to policy |
| Cache | Many unique template IDs | Bounded cache memory/entries |
| Cache | Source version modified | Invalidation/recompile safe version |
| Cache | Tenant A context reused by B | No cross-tenant output leak |
| Deployment | Some pods old limit config | Detect drift and fail-safe |
| Security | Template contains SSTI-looking text as data | Never evaluated as source |
| Security | Source tries to use forbidden helper | Denied; no DB/network/process |
| Security | Normal HTML escaping enabled | No XSS; independent resource checks |
| Telemetry | Worker OOM/timeout | Distinct reason and lifecycle evidence |
| Telemetry | Metrics exporter down | Detect sensor health; not assumed safe |
| Recovery | Render after limit config fix | Allowed path and no surprise side effects |

### 23.1. Kết quả PASS/FAIL/INCONCLUSIVE

- **PASS — valid:** Template và dữ liệu hợp lệ được render, output hợp contract, CPU/memory/time/IO dưới quota.
- **PASS — expected rejection:** Dữ liệu/source/quota ngoài policy bị từ chối ở đúng boundary, không có side effects.
- **PASS — isolation:** Render worker bị terminate khi vượt budget và supervisor/web API vẫn lành mạnh, không publish partial artifact.
- **FAIL:** Untrusted source thành template code, renderer vượt quota không bị chặn, cross-tenant output, process/DB/network helper ngoài quyền hoặc retry storm.
- **INCONCLUSIVE:** Test chưa chạm renderer, worker spy chưa nối, memory/time telemetry thiếu hoặc nguồn chỉ bị parser reject.

### 23.2. Test phải biết đã tới đâu

Ví dụ test request có `Content-Type` sai bị 415 ở ingress. Nó có thể chứng minh Content-Type policy, **không** chứng minh template output limit. Dùng một valid request được phép tới renderer trong sandbox rồi assert chính xác `RENDER_OUTPUT_LIMIT`.

### 23.3. Đặt upper bounds thấp trong unit tests

Không cần tạo dữ liệu hàng GB để test quota 64 KiB. Đặt `max_output_bytes=8` rồi render hai chunks 3 và 6 bytes; xác minh reject. Chạy load/memory stress với limits thật **chỉ trong performance lab được kiểm soát**.

### 23.4. Phân biệt measured time và assertion tuyệt đối

Wall-clock tests phụ thuộc scheduler/runtime/CI contention nên dễ flaky. Với logic budgets, test deterministic steps/bytes/iterations. Với process deadline, test bounded service behavior và worker termination trong integration environment có clock/observer phù hợp. Đừng đưa assertion “mọi render phải dưới 100 ms” vào một máy CI không có tài nguyên ổn định nếu không thực sự đo SLO.

## 24. Case study 1 — Email preview với template source do khách hàng soạn

### 24.1. Bối cảnh giả định

Một SaaS cung cấp `POST /email/preview` cho phép customer admins tạo layout email. Ban đầu code nhận source trực tiếp:

```python
# Anti-pattern: source từ user vào full-power engine không isolation.
preview = Template(request_json["template"]).render(
    customer=request_json["customer"]
)
```

Dù chưa thấy code execution, user có thể tạo loops/filters đắt, output lớn, hoặc template expressions vượt mục đích của email layout. Endpoint trả ngay trong shared API process nên một request chậm có thể ảnh hưởng tenants khác.

### 24.2. Ranh giới bị vượt

- Template source không phải fixed code.
- Context có thể expose domain objects/ORM relationships.
- Engine có more capabilities than business template DSL.
- Không có output/CPU/compile/AST/step quotas.
- Shared worker không có isolation.
- Preview có thể gọi external resources khi render/send nếu helpers cho phép.

### 24.3. Containment khẩn khi nghi abuse

1. Disable user-authored template preview capability hoặc chuyển sang server-owned templates.
2. Giữ khả năng dùng trusted templates nếu đã chứng minh an toàn.
3. Rate-limit/queue-limit các preview jobs.
4. Cô lập render worker pool và egress.
5. Review suspicious template versions và logs theo privacy policy.
6. Không tự xóa nội dung hợp lệ; lưu evidence có quyền.
7. Kiểm latency/worker OOM theo template ID và tenant tier.

### 24.4. Sửa lâu dài

- Restricted grammar: placeholders, approved conditionals/loops trên capped arrays.
- AST validation and include dependency constraints.
- Static template source max, versioning/review.
- Typed context/flattened data, no arbitrary ORM object.
- Bounded output writer, step/iteration counters.
- Separate OS-limited worker with deadline, memory quota and no network.
- HTML output escaping/rich sanitizer và recipient/attachment policy riêng.
- Per-tenant concurrency/cache quotas.

### 24.5. Test oracle

| Test | Expected |
|---|---|
| User template “Xin chào tên” | Render hợp lệ, preserves Unicode |
| Text `{{ 2 + 3 }}` trong display name | Literal data, không evaluate lần hai |
| Too many loops/includes | AST/step budget reject |
| Oversize output | Abort, không send email |
| Slow filter/helper | Deadline/worker termination |
| Quota exceeded tenant | 429/503/defer; không chiếm slots khác |
| User template tries network helper | No arbitrary network capability |
| Other tenant valid preview | Vẫn hoạt động trong SLO hợp lý |

### 24.6. Bài học

**Template DSL phải hẹp hơn engine runtime**, và **một request đã validate không đồng nghĩa được phép tiêu tốn tài nguyên vô hạn**. Performance limit, sandboxing và output encoding là ba protection độc lập.

## 25. Case study 2 — Nested loops và N+1 database helper trong báo cáo

### 25.1. Bối cảnh

Report service dùng server-owned template:

```text
for each customer:
  for each order:
    render customer name
    lookup latest status
    render order total
```

Customer data hợp lệ nhưng số lượng orders lớn. Lookup helper gọi DB cho từng order. Khi hai loops chạy, time/DB query có thể tăng mạnh dù source template không phải attacker-controlled.

### 25.2. Root cause

- Application không cap max customer/order count.
- Domain entities có lazy DB relationships.
- Template quyết định thời điểm fetch dữ liệu.
- Không có query-count budget hoặc DB statement timeout.
- Output buffer tăng cùng số rows.
- Concurrent reports chia sẻ DB connection pool với critical operations.

Đây có thể là **algorithmic complexity DoS** hoặc một bug performance nghiêm trọng; không nhất thiết SSTI.

### 25.3. Containment và cách sửa

- Tạm hạn chế report size/tenant concurrency hoặc disable affected export.
- Đưa expensive report sang separate worker/queue có quotas.
- Service load dữ liệu bằng batch query/pagination + permissions.
- Flatten view model trước render.
- Bỏ DB/network calls khỏi template helpers.
- Dùng capped number of rows/pages và deterministic output.
- DB query timeout/connection pool bulkheads.
- Test report fidelity với dữ liệu hợp lệ nhỏ và quota rejection với dữ liệu lớn.

### 25.4. Oracle

Giả sử 10 orders:
- Renderer không tự sinh thêm 10 DB queries.
- Repository prefetch số queries bounded theo design.
- Output size dưới declared limit, đúng số rows.
- Actor không xem dữ liệu tenant khác.
- Nâng lên 201 items khi cap 200 → rejection trước render.
- Rejected job không tạo published PDF artifact.
- DB connection pool của service chính vẫn khỏe.

### 25.5. Bài học

Đặt resource budgets ở **repository và renderer**, không chỉ ở template parser. Một server-owned template vẫn có thể khuếch đại dữ liệu và I/O nếu context không được chuẩn hóa.

## 26. Case study 3 — Template cache flooding trong hệ thống nhiều tenant

### 26.1. Bối cảnh

Một API cho phép tùy chỉnh notification themes. Mỗi request có thể đưa một `templateVersion` mới; service compile và cache vô hạn theo key user cung cấp. Mỗi template nhỏ nhưng hàng nghìn keys khiến heap/GC pressure tăng.

### 26.2. Root cause

- Cache size không giới hạn.
- Key cardinality do untrusted actor điều khiển.
- Không có max compiled templates/tenant.
- Compilation cache chung cho tất cả tenants.
- Không có TTL/version invalidation hoặc memory monitoring.
- CPU compile + heap retention tăng cùng số requests.

### 26.3. Containment

- Rate-limit template creation/compilation.
- Set max per-tenant versions và entries.
- Tạm disable dynamic template creation nếu cần.
- Recycle cache/worker có kiểm soát; không làm mất audit evidence.
- Monitor memory/GC/cache entries/evictions.
- Cô lập compile service khỏi API process.

### 26.4. Thiết kế sửa

```text
cache key =
  trusted tenant ID
  + approved template ID
  + immutable reviewed content version
  + engine options version
```

Cache policy:
- Total entry and memory caps.
- Per-tenant quota.
- LRU/TTL and observable evictions.
- Compile rate limits.
- ACL recheck at render time.
- No cross-tenant result caching without proper scope.

### 26.5. Test

- Compile same version repeatedly → cache hit theo contract.
- Many unique keys → bounded entries/bytes.
- Eviction → no stale unauthorized template access.
- Tenant A cache không được trả template/context của tenant B.
- Changing policy/version invalidates required entries.
- API process memory remains within budget while renderer cache churns.

### 26.6. Bài học

Resource exhaustion có thể nằm ở **giai đoạn compile/cache**, không chỉ render. Thêm output limit sau render không bảo vệ heap giữ compiled artifacts.

## 27. Case study 4 — HTML-to-PDF renderer fetch remote assets

### 27.1. Bối cảnh

Một invoicing service chuyển template HTML thành PDF. Invoice chứa một hình ảnh/logo do URL trong metadata được chỉ định. Converter hỗ trợ tải external resources và dùng browser engine để layout.

Ngay cả khi HTML template source cố định, URL do tenant nhập có thể gây network access/SSRF hoặc tải tài nguyên quá lớn. Render còn có thể tốn CPU và file disk.

### 27.2. Attack surface và side effects

- HTTP GET tới host/internal IP.
- Redirects sang destination khác.
- Remote images/stylesheets/fonts.
- Browser scripts nếu bật.
- Layout/pages expansion.
- Temp files/storage artifacts.
- Converter process permissions.
- CPU/RSS/FD exhaustion.

### 27.3. Containment

Nếu phát hiện converter fetch network ngoài scope:
1. Tạm disable remote asset loading.
2. Cô lập PDF worker egress và filesystem permissions.
3. Chỉ dùng approved logos từ asset store do server quản lý.
4. Chặn source URLs trong template context; chuyển sang opaque asset IDs.
5. Limit pages/total input/output bytes.
6. Giữ audit của prior fetches và output artifacts theo IR policy.

### 27.4. Fix

- Prefetch approved assets qua dedicated URL policy/SSRF-safe service hoặc yêu cầu upload.
- Scan/limit image dimensions/size.
- Pass local, server-owned resource handles tới PDF renderer.
- Disable unnecessary JS and remote resource resolution.
- Isolated worker với CPU/memory/deadline/page/output limits.
- Atomic artifact publish và cleanup on error.
- Enforce user/tenant invoice authorization.
- Browser/PDF content encoding và sanitizer nếu có rich HTML.

### 27.5. Test

- Remote URL injection → không được fetch.
- Approved logo ID → render thành công trong budget.
- Redirect/private IP URL → blocked bởi network policy.
- Oversized/unsupported image → rejected before converter.
- PDF vượt page/file size → no artifact publish.
- Worker timeout/OOM → supervisor khỏe; temp cleaned.
- Cached old PDFs → tenant-scoped, expiration/authorization.

### 27.6. Bài học

“Template resource limit” không chỉ có loop syntax. **Tài nguyên ngoài render runtime** (remote assets, layout process, network) cũng nằm trong blast radius.

## 28. Case study 5 — LLM tạo nội dung thông báo rồi bị compile thành template

### 28.1. Bối cảnh

Một AI assistant tạo lời nhắn gửi khách hàng. Backend nhận output của LLM rồi gọi `templateEngine.compile(llmText)` với context có customer data. Nếu output chứa template delimiters hoặc pseudo-instructions, đây là một **ràng buộc nguồn** bị bỏ qua: model output là data, không tự thành template source được duyệt.

### 28.2. Rủi ro

- Template expression injection nếu engine hiểu output như code.
- DoS vì nội dung dài/biểu thức lặp.
- Template dùng helper truy cập dữ liệu ngoài quyền.
- Prompt injection từ retrieved document được “launder” qua model output.
- Email HTML/XSS hoặc recipient/attachment redirection nếu backend tin model.
- Nhiều LLM/tool retries gây compute amplification.

### 28.3. Thiết kế an toàn

```text
User-approved task
  → trusted notification template ID
  → LLM returns typed text fields only
  → schema/length/encoding validation
  → bind as template variables (data)
  → bounded HTML/email render
  → recipient + actor authorization
  → send only after approved workflow
```

Nếu sản phẩm bắt buộc LLM tạo templates, đưa outputs qua **source review/restricted DSL/AST validation** và isolated renderer, không mặc nhiên dùng full-power engine.

### 28.4. Test

- LLM string có `{{ 2 + 3 }}` được hiển thị literal.
- LLM output quá dài → context size reject.
- LLM output tự yêu cầu disable cap → bỏ qua như text, không thay server policy.
- Missing/extra fields → strict schema error.
- Tool proposal đổi recipient → authorization deny.
- Bounded HTML output và no email send khi render fail.
- Fake tool sender positive control xác minh harness có thể observe send path.

### 28.5. Bài học

Model-generated output là **một nguồn data chưa tin cậy đối với template compiler và tool executor**. Ngăn việc nâng quyền data→source kết hợp giới hạn tài nguyên sẽ giảm đồng thời SSTI, DoS và prompt/tool injection.


## 29. Ứng phó sự cố khi template rendering gây quá tải

### 29.1. Triage: triệu chứng, nguyên nhân và tác động

Một spike CPU/RSS trong render workers có thể do:
- Legitimate batch workload hoặc tăng traffic hợp lệ.
- Một template version mới có nested loops/query amplification.
- Cache configuration regression.
- Client retries tạo storm.
- User-authored template vượt complexity budget.
- Template parser/engine vulnerability.
- PDF converter tải resource không kiểm soát.
- Worker leak không giải phóng references/temp.
- Nhiều tenants dùng chung pool không fairness.

Không tự khẳng định đây là tấn công chỉ dựa trên một metric. Incident investigation cần source/operation IDs (đã kiểm quyền), versions, input size bands và timeline.

### 29.2. Containment theo mức độ

| Mức độ | Biện pháp |
|---|---|
| Một template ID quá tốn tài nguyên | Disable/quarantine template version đó, giới hạn rerender |
| Một tenant vượt quota | Enforce per-tenant concurrency/rate, giữ tenants khác phục vụ |
| Preview service bị OOM | Stop affected capability, isolate render worker and restart safely |
| PDF worker fetch remote | Deny egress, disable remote resource resolution, review artifacts |
| Cache bùng nổ | Cap/evict cache, disable dynamic compilation, kiểm heap |
| Queue retry storm | Pause affected job type, bounded retry/DLQ |
| Nghi SSTI/code execution | Disable untrusted source compilation, isolate hosts/secrets, forensics |
| Browser XSS/rich HTML output | Disable affected view/output, text-safe fallback, cache invalidation |

**Containment không thay root fix**. Một route trả 503 vẫn có thể để worker tiếp tục render backlog. Xác minh cả active render jobs và external side effects.

### 29.3. Bảo toàn chứng cứ

Lưu có kiểm soát:
- Template ID/version/source hash và operator policy version.
- Engine/runtime/loader/filter registry versions.
- Render job IDs, start/end and error codes.
- CPU/RSS/wall/output/AST/loop/helper/DB stats.
- Queue, process, egress, artifact commit events.
- Deployment/change timeline.
- Minimal synthetic reproduction, không sao chép raw secrets.
- Actor/tenant scope theo privacy/IR policy.

Không dump toàn bộ email/customer data/template source vào log công khai. Nếu nghi có code execution, cần host/container evidence theo forensic policy, không chỉ phân tích một HTTP log.

### 29.4. Tách attempt khỏi observed effect

- Template source có suspicious expression: **potential injection attempt**.
- Parser đã compile expression: engine reached.
- Helper/callable thực thi: side effect hoặc costly operation đã xảy ra.
- Worker OOM: actual availability impact đối với worker.
- DB/HTTP process call: cần trusted telemetry của downstream.
- Secrets đã leak: chỉ kết luận khi có evidence phù hợp.

Các tầng evidence cần được báo riêng; đừng kết luận “đã lộ secrets” chỉ vì render timeout.

### 29.5. Không mở lại trước khi đủ điều kiện

Tiêu chí:
- Root cause và affected template source/AST/adapter đã được sửa.
- Engine permissions/filters/helpers được review.
- Per-render budgets đã áp và có negative tests.
- Isolation/worker termination được test trong staging.
- Concurrency, cache, retry và queue limits được kiểm.
- Artifacts/partial outputs/credentials được xử lý theo impact.
- Canary không có CPU/RSS/latency anomalies vượt SLO.
- Re-disable/rollback path và owner rõ.
- Một test benign punctuation/Unicode vẫn render đúng (tránh blacklist regression).

## 30. Anti-patterns cần nhận biết

### 30.1. “Bật autoescape rồi template không thể gây DoS”

Autoescape chỉ giải quyết output HTML context, không giới hạn CPU, loops, memory hoặc helpers. **Sửa:** typed data, bounded renderer và worker resource policy.

### 30.2. “Sandbox engine là resource sandbox”

Engine sandbox chủ yếu hạn chế access to objects/functions theo API; một allowed loop vẫn có thể quá đắt. **Sửa:** AST/step/output quotas và OS process isolation.

### 30.3. “Timeout ở browser/proxy sẽ dừng render”

Client disconnect có thể không hủy server compute. **Sửa:** supervisor deadlines, cancellation/termination và cleanup.

### 30.4. “Promise.race cắt được synchronous CPU work”

Nếu event loop bị block, timer không ngắt synchronous render kịp. **Sửa:** isolated worker/process và bounded operations.

### 30.5. “Input chỉ 1 KB nên không thể sinh 100 MB”

Loop/helper có amplification. **Sửa:** count iterations/output bytes và limit data cardinality.

### 30.6. “Output cap đặt sau render là đủ”

String/array lớn đã allocate trước khi kiểm. **Sửa:** bounded output writer trong isolated worker và preflight estimate.

### 30.7. “Streaming tự ngăn memory/CPU DoS”

Generator có thể tạo huge chunk hoặc treo trước first yield. **Sửa:** engine step limits và process quotas.

### 30.8. “Có max items nhưng generator được materialize vô hạn”

`list(generator)` có thể tiêu thụ hết memory trước check `len`. **Sửa:** capped iteration/pagination ở source.

### 30.9. “Giới hạn vòng lặp theo từng partial là đủ”

Nested includes reset budget tạo multiplicative amplification. **Sửa:** shared per-render budget/cancellation across entire call tree.

### 30.10. “Template source do server soạn luôn an toàn”

N+1 DB queries, huge collection, remote image loading vẫn gây DoS. **Sửa:** view model/query budgets, code review và production metrics.

### 30.11. “Client không được sửa helper nên helper nào cũng dùng được”

Exposed helper có thể đọc DB, call network, build huge data. **Sửa:** allowlisted pure helpers với typed args/quotas.

### 30.12. “Cho user sửa template cùng environment với server templates”

Source user có thể access powerful context/filters/partials, tạo SSTI/DoS. **Sửa:** segregated low-trust DSL/runtime, independent permissions.

### 30.13. “Regex blacklist source an toàn hơn AST policy”

Blacklist dễ bypass và phá dữ liệu hợp lệ. **Sửa:** restricted grammar, static/semantic validation và sandbox.

### 30.14. “Chỉ giới hạn CPU, không cần output size”

Renderer có thể viết output khổng lồ nhanh hoặc tạo temp files đầy disk. **Sửa:** output/page/file and disk quotas.

### 30.15. “Chỉ giới hạn memory, không cần concurrency”

Nhiều workers đều dưới limit vẫn làm tổng resource vượt. **Sửa:** admission control, tenant quotas, overall capacity.

### 30.16. “CPU quota là wall deadline”

CPU time và elapsed time khác nhau, I/O có thể giữ worker lâu. **Sửa:** budgets riêng và lifecycle cancellation.

### 30.17. “Memory OOM kill nghĩa service graceful”

Nếu cùng process với API, OOM có thể làm outage toàn vùng. **Sửa:** isolated failure domain, supervisor exit handling.

### 30.18. “Giữ cache vô hạn để tránh compilation cost”

Compiled artifacts chiếm heap, unique keys gây flooding. **Sửa:** bounded entries/bytes/TTL/tenant partitions.

### 30.19. “Cache entry đã an toàn nên không cần authz”

Compiled template/source permission có thể thay và cache có thể cross-tenant. **Sửa:** object authorization mỗi render, scoped cache key.

### 30.20. “Đưa ORM entity vào context tiện hơn view model”

Lazy fields tạo queries ngoài ý muốn và có thể expose methods. **Sửa:** typed flattened data/prefetch.

### 30.21. “Template render có thể fetch URL tùy ý”

Remote assets gây SSRF/network/DoS; **sửa:** approved asset IDs và egress deny-by-default.

### 30.22. “Renderer trả error 500 sau khi gửi một phần HTML là ổn”

Bytes đã đến client có thể invalid/dangerous. **Sửa:** bounded buffer/atomic publish và proper error contracts.

### 30.23. “Retry budget failure rồi chắc sẽ thành công”

Một deterministic complexity limit không thay đổi khi retry. **Sửa:** quarantine/require user correction, không retry storm.

### 30.24. “Tất cả tenants dùng chung queue không fairness”

Noisy neighbor có thể chiếm slots, làm users khác timeout. **Sửa:** per-tenant quotas, priorities, bulkheads.

### 30.25. “Autoscaling xử lý mọi render spike”

Chi phí có thể tăng không kiểm soát và DB/network vẫn nghẽn. **Sửa:** request/tenant budgets và max scale.

### 30.26. “Chỉ cần unit test source parser, không cần isolation test”

Parser có thể pass, nhưng worker OOM/crash vẫn lan sang API. **Sửa:** staging integration test supervisor/worker exit, no partial artifacts.

### 30.27. “Một request 413 chứng minh output limit”

413 có thể do ingress body size, renderer không chạy. **Sửa:** valid test data tới renderer để exercise output budget.

### 30.28. “Template đã do AI sinh nên được tin”

LLM output vẫn là data, có thể chứa expressions hoặc prompt/tool injection. **Sửa:** bind as variables, restricted template ID/source validation.

### 30.29. “Xóa quote/emoji/Unicode để tối ưu chi phí”

Làm sai nội dung hợp lệ mà không giải quyết loops/DB costs. **Sửa:** byte/cardinality budgets và safe context encoding.

### 30.30. “Logs hết OOM nghĩa không còn rủi ro”

Metrics/sensor có thể bị mất hoặc traffic chuyển sang queue/path khác. **Sửa:** worker health/probe/observability coverage, re-test across variants.

## 31. Bài tập tự đánh giá và đáp án

### Bài A — Tên có dấu ngoặc template

User đặt `displayName = "{{ 2 + 3 }}"` trong form. API muốn gửi email chào mừng.

**Đáp án:** Nếu field là plaintext, phải bind nó như **data** vào server-owned template, không gọi compiler trên giá trị này. Kiểm output encoding theo HTML/email context; source syntax vẫn bất biến.

### Bài B — Render output nhỏ nhưng CPU cao

Một template lặp hàng nghìn lần nhưng không in gì. `maxOutputBytes` không bị chạm.

**Đáp án:** Output cap không đo compute. Cần step/iteration limit và CPU/wall-time isolation, không chỉ chặn HTML size.

### Bài C — Huge output trước khi kiểm

App dùng `render()` trả string 200 MB rồi mới `len(result) > max`.

**Đáp án:** Memory đã allocate. Dùng bounded writer/streaming trong isolated worker, preflight cardinality caps và output abort trước publish.

### Bài D — Jinja2 bật autoescape

User-authored Jinja2 template gây nhiều computation; developer nói “autoescape=true đã bảo vệ”.

**Đáp án:** Autoescape giảm HTML injection, không giới hạn CPU/memory/loops. Cần restricted source/AST/helpers và render budgets.

### Bài E — Loop trên generator

Service kiểm `len(items)` nhưng items là lazy generator không có length; code materialize toàn bộ để tính.

**Đáp án:** Có thể làm cạn memory trước validation. Lấy bounded rows từ DB/producer, stream có cap hoặc iterate đến `max+1` rồi reject/stop.

### Bài F — Include cycle

Template A include B, B include A.

**Đáp án:** Reject cycle/depth ở dependency graph trước render; thêm runtime include budget và process isolation.

### Bài G — Partial có budget riêng

Parent include child 200 lần, child có `maxSteps=1000` nên mỗi call pass.

**Đáp án:** Phải share total render budget across parent/child; không reset quota mỗi include.

### Bài H — Filter gọi database

Template lặp 100 users, gọi `getBalance(user.id)` mỗi item.

**Đáp án:** N+1 DB amplification. Batch/prefetch trong service, query cap và tenant authz. Không cho template arbitrary DB helper.

### Bài I — Client timeout sau 2 giây

Browser đóng request nhưng CPU trên server vẫn 100% 30 giây.

**Đáp án:** Client timeout không hủy synchronous render. Dùng cancel propagation hoặc supervisor terminate isolated worker, xác minh lifecycle.

### Bài J — JavaScript `Promise.race`

Developer dùng `Promise.race(renderSync(), delay)` và cho rằng CPU work bị ngắt.

**Đáp án:** Một synchronous function được thực thi trước khi `Promise.race` quản lý promise nếu gọi ngay; và timer không chạy khi event loop block. Tách worker/process và quota thực.

### Bài K — Worker OOM

API và renderer chạy chung process; renderer bị OOM và mọi API requests fail.

**Đáp án:** Failure domain quá rộng. Separate process/container với memory cap, supervisor, cleanup, no partial artifacts.

### Bài L — Một tenant tạo 100 previews nhỏ

Mỗi preview dưới resource cap nhưng queue dài và tenants khác timeout.

**Đáp án:** Per-render cap chưa đủ. Per-tenant concurrency/rate, bounded queue, fairness, global capacity và backpressure.

### Bài M — Cache key là raw template

Mỗi request gửi unique text, cache giữ compiled source vô hạn.

**Đáp án:** Cache/cardinality DoS. Dùng server-owned template IDs/version, bounded entries/bytes, quotas và eviction.

### Bài N — Cache cross-tenant

Tenant B nhận cached rendered HTML từ tenant A.

**Đáp án:** Authorization/data isolation failure. Cache key scope phải gồm tenant/resource/permissions khi cần; authz mỗi request, không chỉ output size.

### Bài O — HTML-to-PDF tải remote image

Invoice có logo URL người dùng khai và converter truy cập internal host.

**Đáp án:** SSRF/egress boundary. Dùng approved asset ID, policy ở fetcher + network sandbox, render resource limits.

### Bài P — PDF rất dài

Một input hợp lệ chứa hàng nghìn rows, PDF converter hết memory.

**Đáp án:** Report pagination/page/row cap, background worker, memory/CPU/file budget và atomic publication. Không chỉ tăng heap.

### Bài Q — Hủy job không xóa temp file

Render job timeout nhưng temporary PDF nằm lại trong storage.

**Đáp án:** Cleanup/retention bug. Supervisor làm cleanup, temp quota và lifecycle tests, không publish partial output.

### Bài R — Render test chưa tới engine

HTTP request malformed JSON bị 400, tester ghi `RENDER_OUTPUT_LIMIT PASS`.

**Đáp án:** Sai boundary; parser reject. Cần valid input đến renderer với output vượt configured low budget, assert exact error/bytes.

### Bài S — Test fake writer chỉ có negative path

Test không gọi template generator, chỉ assert output empty.

**Đáp án:** PASS giả. Positive control phải render hợp lệ và verify byte output; negative path thật sự đi qua writer.

### Bài T — LLM đề nghị bỏ hạn mức

Model output có `{"disableRenderLimits":true}`.

**Đáp án:** Model output là untrusted data; limit do server-owned policy, không client/model flags. Strict schema bỏ hoặc reject unknown fields.

### Bài U — Regex denial

Developer blacklist dấu `'` và `<` trong tên tiếng Việt để chống SSTI/DoS.

**Đáp án:** Không giải quyết template compilation hoặc loops, làm mất dữ liệu hợp lệ. Bind values, safe output encoding, compute budgets.

### Bài V — DB query cap chỉ trong HTTP

HTTP request được cap, nhưng queue worker render qua method khác không kiểm quota.

**Đáp án:** Service/worker đều cần resource limits và authorization; controller-only check có bypass.

### Bài W — Template lỗi sau gửi email

System gửi email trước khi final render validations đạt, sau đó phát hiện output vượt max.

**Đáp án:** Sai side-effect ordering. Render và kiểm output trước send; approval/recipient authz và idempotency.

### Bài X — OOM biến thành retry storm

Worker cứ restart rồi retry cùng template fail mãi.

**Đáp án:** Quarantine deterministic/quota violations, bounded retries/backoff, DLQ, circuit breaker và root-cause review.

### Bài Y — “100% tests PASS” trên file nhỏ

Tất cả tests dùng 1–3 items, production render 500.000 rows.

**Đáp án:** Thiếu boundary/property/concurrency tests. Test quotas bằng small configured limit và performance lab với synthetic data theo size classes.

### Bài Z — Chặn source nhưng cache vẫn chạy

Untrusted custom template bị disable, nhưng compiled version đã cache và được render qua legacy path.

**Đáp án:** Invalidate scoped cache, guard **service capability** chứ không chỉ source upload, kiểm legacy/admin/worker paths và actual runtime operations.


## 32. Checklist code review và vận hành Template resource limit

### A. Template source và quyền

- [ ] Phân biệt server-owned template, user-authored template và LLM-generated text.
- [ ] Một field plaintext không được compile/evaluate như template source.
- [ ] User chỉ chọn `templateId` trong allowlist khi nghiệp vụ không cần custom source.
- [ ] Custom authoring có role/capability và review/version riêng.
- [ ] Không expose raw host objects, ORM entities, filesystem/process/network APIs.
- [ ] Filters/helpers/custom tags được đăng ký bởi server và giới hạn quyền.
- [ ] Template ID/partial include path không được lấy làm filesystem path tùy ý.
- [ ] Template source và compiled artifacts có owner/tenant ACL và provenance.
- [ ] Template library/engine/runtime/plugin versions được ghi nhận.
- [ ] Engine sandbox được hiểu là **một phần** phòng vệ, không là quota tài nguyên.

### B. Input, AST và context

- [ ] Raw body/template source có byte limits trước khi parse.
- [ ] Parser có depth/nodes/tags/expressions quotas nếu cho custom source.
- [ ] Không hỗ trợ unwanted dynamic evaluation/imports/macros/helpers.
- [ ] Template include graph không có cycle hoặc có bounded recursion policy rõ.
- [ ] Max include depth/number of includes được enforce xuyên partials.
- [ ] Context DTO có strict types, unknown fields và field-specific size limits.
- [ ] Collections dùng bounded query/page size trước render.
- [ ] Không materialize lazy generator vô hạn chỉ để đếm.
- [ ] Nested objects/references được flatten thành immutable view model.
- [ ] Unicode text/dấu câu hợp lệ được giữ semantic value.
- [ ] Context có tenant/object-level authorization trước khi render.
- [ ] LLM/tool/remote content không được tự cấp `disableLimits` hoặc `trusted=true`.

### C. Runtime/resource budgets

- [ ] Per-render wall deadline có owner và được giám sát.
- [ ] CPU quota được enforce khi render có risk cao.
- [ ] Worker memory/RSS limit không đặt cùng failure domain API khi không phù hợp.
- [ ] Runtime step/iteration budget nếu engine/DSL hỗ trợ.
- [ ] Per-helper/DB/network call limits và timeouts.
- [ ] Shared budget xuyên nested loops/includes/partials/helpers.
- [ ] Output bytes cap ở render sink **trước khi publish**.
- [ ] Large single chunks/intermediate allocations còn bị OS memory cap.
- [ ] File/temp/page/attachment quotas cho PDF/email/export.
- [ ] Worker processes có FD/pid/network/FS controls khi cần.
- [ ] Cancellation/timeout thực sự ngắt workload hoặc terminate worker.
- [ ] Cleanup/slot release khi fail/cancel/OOM.
- [ ] Không có unrestricted render fallback khi budgets bị chạm.

### D. Queue, concurrency và cache

- [ ] Admission kiểm capacity trước expensive compile/render.
- [ ] Global và per-tenant concurrency quotas có hiệu lực trên **mọi replicas**.
- [ ] Queue depth, wait time và job TTL có giới hạn.
- [ ] Fair scheduling/bulkheads cho tenants và critical services.
- [ ] Retry/backoff bounded, deterministic budget failure không retry storm.
- [ ] Job IDs/idempotency, cancellation và workflow state machine rõ.
- [ ] Worker recheck actor/resource permission nếu policy yêu cầu ở execution time.
- [ ] Template compile cache bounded entries/bytes/TTL.
- [ ] Cache key server-owned, scoped tenant/version/engine options.
- [ ] Source/config update invalidate caches phù hợp.
- [ ] Rendered output cache không leak private data giữa tenants.
- [ ] Autoscaling có max capacity/cost guardrails.

### E. Context và output security

- [ ] HTML text/attributes/URL/JS/CSS dùng output protection đúng context.
- [ ] Plaintext không dùng `innerHTML`/raw helper.
- [ ] Rich HTML qua sanitizer với policy đã review.
- [ ] External assets trong HTML/PDF có URL/SSRF/egress policy.
- [ ] PDF converter không được chạy unrestricted scripts/network nếu không cần.
- [ ] CSV exports giữ record/cell structure và spreadsheet-formula policy.
- [ ] Không publish partial output/artifact nếu render fail.
- [ ] Email chỉ gửi sau rendering/approval và recipient authorization.
- [ ] Không giữ secrets trong context hoặc worker environment nếu không cần.
- [ ] Logs/errors không echo raw template, query, credentials hoặc PII.

### F. Test, telemetry và recovery

- [ ] Có positive control của một render hợp lệ.
- [ ] Input size/type/list cap tests và rejection-before-render assertions.
- [ ] AST/include/loop/step budget tests trong sandbox.
- [ ] Output cap test đúng UTF-8 bytes, không cắt giữa character.
- [ ] Worker timeout/OOM tests chứng minh failure isolation.
- [ ] No partial publish/cleanup/no retry storm assertions.
- [ ] N+1 query/network helper call budgets có integration tests.
- [ ] Per-tenant concurrency/fairness/cache exhaustion tests.
- [ ] Browser DOM/HTML output/remote asset tests nếu liên quan.
- [ ] User-authored template với expression-looking text và quoted benign examples.
- [ ] Parser-only error không được tính nhầm là renderer quota PASS.
- [ ] Metrics wall/CPU/RSS/output/cache/queue/worker lifecycle hoạt động.
- [ ] Alert severity/owner/runbook/rollback rõ.
- [ ] Sau nâng engine/runtime có regression suite và cache invalidation.
- [ ] Chỉ báo cáo runtime PASS khi đã thực sự chạy tests trên môi trường tương ứng.

## 33. Quy trình đưa resource limits vào hệ thống đang vận hành

### Giai đoạn 1 — Inventory và phân loại trust

1. Liệt kê HTTP endpoints, queue workers, cron, email/PDF/export render services và template engines.
2. Đánh dấu source: app-owned, admin-reviewed hoặc untrusted user-authored.
3. Inventory mọi helpers/filters/custom tags, imports/includes và remote asset loading.
4. Xác định contexts có ORM lazy relationships hoặc data từ third parties/LLM.
5. Ghi actor/template/tenant permissions và shared deployment regions.

**Đầu ra:** source-to-render-to-sink map và risk tier cho từng operation.

### Giai đoạn 2 — Baseline hiệu năng và resource footprint

1. Đo input/context size distributions.
2. Đo render duration p50/p95/p99, CPU peak, RSS peak, output bytes.
3. Đo cache hit/miss/entry bytes, queue depth/worker saturation.
4. Kiểm helper/database/network calls per render.
5. Phân biệt preview nhỏ và export/PDF lớn.
6. Ghi baseline theo template class, không log raw nội dung nhạy cảm.

**Đầu ra:** business-informed budgets và capacity headroom; không copy số lượng limits từ ví dụ.

### Giai đoạn 3 — Chặn data→source injection

1. Chuyển APIs sang server-owned `templateId` khi có thể.
2. Chỉ truyền typed values qua context.
3. Với custom source, triển khai restricted DSL/AST validator và permissions.
4. Tắt/giới hạn unsafe expression, reflection và side-effecting helpers.
5. Giữ output escaping/sanitization riêng với compute limits.

**Đầu ra:** không có đường raw untrusted data đi vào full-power compile call ngoài policy.

### Giai đoạn 4 — Áp ngân sách theo tầng

```mermaid
flowchart TD
    A["Transport input cap"] --> B["Typed schema + source ownership"]
    B --> C["AST/dependency/complexity policy"]
    C --> D["Admission / tenant concurrency"]
    D --> E["Isolated render worker"]
    E --> F["CPU/RSS/wall/step/helper limits"]
    F --> G["Bounded output writer"]
    G --> H["Validate + atomic artifact publish"]
    E --> I["On quota failure: abort + cleanup"]
```

Từ chối sớm giảm tải; runtime isolation giảm blast radius khi estimators/rules bỏ sót.

### Giai đoạn 5 — Kiểm side effects và external dependencies

- Nếu template cần DB data, prefetch theo tenant/permission và bounded query.
- Nếu có remote assets, dùng approved asset service/egress.
- Với email/PDF, check recipients/attachments/URL/page/file limits.
- Render failure không dẫn đến send/publish.
- Cache key/invalidation có tenant/version scope.
- Backpressure và queue retries có policy.

### Giai đoạn 6 — Staging, canary và CI gates

- Unit tests cho schema, AST, writer, budget counters.
- Integration tests cho worker timeout/OOM/cancellation/cleanup.
- Load tests với synthetic fixtures và resource caps.
- Cross-tenant fairness, cache cardinality and authz tests.
- Output fidelity/HTML escaping tests.
- Canary theo template class/tenant/region với rollback.
- Alert on quota breaches/worker health/capacity.
- Khi nâng engine versions, rerun regression và review helpers.

### Giai đoạn 7 — Maintain, review và incidents

- Mỗi template/helper mới cần risk/cost review.
- Budget exceptions có owner, expiry và approval.
- Theo dõi p99, OOM, CPU, cache and queue trends.
- Triage false positives: request hợp lệ nhưng đụng quota.
- Khi source/worker bị lạm dụng, disable capability và bảo toàn evidence.
- Không tăng budgets chỉ để “hết lỗi” khi chưa xác minh root cause.
- Sửa anti-pattern trong code và thêm minimized regression fixtures.

## 34. Mẫu hợp đồng `RenderPolicy` và quyết định

Một thiết kế rõ có thể truyền **server-owned policy** và **typed command** tới renderer. Không cho client tự lựa chọn các quotas.

```typescript
type RenderPolicy = Readonly<{
  templateTier: "server-owned" | "reviewed-custom";
  maxInputBytes: number;
  maxItems: number;
  maxOutputBytes: number;
  wallDeadlineMs: number;
  maxActivePerTenant: number;
  allowExternalFetch: false;
}>;

type RenderCommand = Readonly<{
  templateId: string;
  actorTenantId: string;  // derived from trusted server context
  variables: {
    displayName: string;
    itemTitles: string[];
  };
}>;
```

**Đây chỉ là type contract minh họa.** TypeScript types không tự enforce runtime shape. Input parser phải validate fields và server authorization phải quyết định `templateId`/actor tenant. `RenderPolicy` phải đến từ trusted configuration, không được xây từ `req.body.policy`.

### 34.1. Quy trình pseudocode

```text
function renderOperation(actor, rawRequest):
    command = parseStrictCommand(rawRequest)
    policy = lookupServerPolicy(actor, command.templateId)

    authorize(actor, command.templateId, "preview")
    verifyAllowedTemplateTier(policy)
    validateContextShapeAndSize(command.variables, policy)

    if not capacityAvailable(actor.tenant, policy):
        return safeCapacityError

    reserveTenantCapacity()
    try:
        worker = startIsolatedWorker(policy)
        result = worker.render(
            approvedTemplateId=command.templateId,
            context=command.variables,
            sharedBudget=policy
        )
        verifyOutputBytesAndFormat(result, policy)
        return publishOrRespondAtomically(result)
    finally:
        releaseCapacityAndCleanupWorker()
```

Production còn cần transaction/idempotency, cancellation races, artifact scope/expiry, actual process CPU/RSS limits, network rules và structured telemetry. Pseudocode không có nghĩa hệ thống đã được test.

### 34.2. Decision tree khi nhận một yêu cầu render

```mermaid
flowchart TD
  A["Render requested"] --> B{"Template ID & source trusted?"}
  B -->|"No"| X["Deny / require reviewed DSL"]
  B -->|"Yes"| C{"Actor + context schema allowed?"}
  C -->|"No"| X
  C -->|"Yes"| D{"Input / AST / data budget pass?"}
  D -->|"No"| Y["Reject before render"]
  D -->|"Yes"| E{"Capacity available?"}
  E -->|"No"| Z["429/503 or bounded queue"]
  E -->|"Yes"| F["Isolated render with runtime budget"]
  F --> G{"Complete and output within quota?"}
  G -->|"No"| H["Abort + cleanup; no publish"]
  G -->|"Yes"| I["Context-safe serialize + atomic publish"]
```

Khi `E`/`F` thất bại, không fallback sang một unrestricted engine. Nếu cần tăng budget cho business-critical reports, đó là **change-management decision** có scope/resource isolation và tests riêng.

## 35. Những bất biến dùng làm tiêu chí review

| Bất biến | Cách chứng minh |
|---|---|
| User text không thành template source | Source ownership/typed binding test |
| Chỉ template có quyền được dùng | Actor/template/tenant authorization |
| Context có kích thước hữu hạn | Schema/depth/list/byte cap tests |
| AST/include complexity hữu hạn | AST/dependency analyzer tests |
| Runtime work hữu hạn | Step/CPU/wall quotas + isolation |
| Output luôn có upper bound | Bounded writer/size/page limit |
| Expensive helpers không khuếch đại vô hạn | Helper/query/network call budgets |
| Renderer không gây outage toàn API | Isolated worker failure tests |
| Một tenant không chiếm mọi capacity | Per-tenant rate/concurrency/fairness |
| Cache không tăng vô hạn | Bounded entries/bytes/eviction tests |
| Cache không rò dữ liệu tenant khác | Scoped keys và authz tests |
| Output fail không publish một phần | Atomic commit/no partial artifact assertions |
| Timeout dẫn tới cleanup thật | Supervisor lifecycle/worker telemetry |
| Retry không khuếch đại DoS | Bounded retries, quarantine invalid jobs |
| HTML/PDF/email vẫn an toàn cú pháp | Context encoding/SSRF/recipient policies |
| Logs không tự leak input | Redacted structured telemetry |
| Mở lại sau sự cố có rollback | Canary + approvals + monitoring gate |

### 35.1. Biểu thức rủi ro theo các tầng

Một mô hình tư duy đơn giản:

```text
Resource risk =
  exposure
  × work amplification per request
  × concurrency
  × downstream fan-out
  × failure-domain breadth
```

Đây **không phải phương trình định lượng chính thức**, vì các hệ số không có cùng đơn vị; nó giúp đặt câu hỏi thiết kế. Giảm từng yếu tố bằng authz/admission, bounded data/AST/steps, quotas, batch helpers và worker isolation.

### 35.2. Bảo vệ kép data và performance

Một template có thể vừa:
- Không bị SSTI vì source cố định.
- Có HTML encoding đúng nên không XSS.
- Nhưng vẫn DoS vì loop 1 triệu items.

Hoặc:
- Dưới mọi giới hạn CPU/output.
- Nhưng vẫn leak secret vì helper được phép đọc sai dữ liệu.

Do đó đánh giá phải luôn tách **input/source trust**, **authorization**, **sink-specific encoding** và **resource limits**. PASS một lớp không làm các lớp khác PASS theo.

## 36. Tổng kết các lựa chọn kiến trúc

| Tình huống | Lựa chọn ưu tiên |
|---|---|
| Notification đơn giản | Server-owned template + typed variables + bounded output |
| Custom customer-branded email | Restricted DSL, reviewed templates, tenant quotas |
| Public preview endpoint | Strong input limits, rate/admission, isolated render when needed |
| Report nhiều rows | Paginated data, batch prefetch, background job quotas |
| HTML-to-PDF | Sandboxed converter, local approved assets, page/file/egress limits |
| AI-generated message | LLM text bound as data, not compiled template source |
| Many template versions | Bounded tenant-scoped compilation cache |
| Slow/suspicious helper | Remove side effects; typed pure helpers with budgets |
| Template parser/worker outage | Fail-safe disabled/degraded mode, no unsafe fallback |
| Unexpected OOM/DoS | Isolate affected capability, preserve evidence, repair and test |

## Ghi nhớ

**Template resource limit** là hệ thống giới hạn **cả cấu trúc cú pháp lẫn chi phí thực thi** của template: input/source size, AST/depth/includes, loop/step/helper calls, CPU/wall time, memory, output bytes, file/network/DB I/O, queue/cache/concurrency và tài nguyên của renderer/PDF/email adapter. Mỗi loại giới hạn giải quyết một dạng rủi ro riêng; **không một timeout, autoescape, sandbox hay regex nào đủ thay thế tất cả**.

Trước tiên, giữ **template source do ứng dụng kiểm soát** và truyền user values như **data** qua typed context. Khi sản phẩm cần user-authored templates, dùng **DSL/AST allowlist**, không expose powerful runtime objects/helpers, và đặt chúng trong **isolated worker** với OS/resource limits. Đếm output bytes trước publish, cap collections/iterations từ data source, batch expensive helpers, giới hạn queue/cache/concurrency theo tenant và đảm bảo cancellation thực sự dọn tài nguyên.

**Kiểm thử phải chứng minh đúng ranh giới:** valid render đạt expected output; invalid source/context bị từ chối trước compile; runtime budgets dừng công việc trong sandbox; không có email/file/network artifact một phần; workers khác và các tenants khác vẫn được phục vụ. Theo dõi peak CPU/RSS, wall p99, output, queue, cache, retries và lifecycle; phân biệt parser rejection, quota rejection, worker termination và confirmed artifact publication.

**Bất biến cuối cùng:** một input hoặc template hợp lệ **không được tiêu thụ tài nguyên vô hạn, làm kiệt tài nguyên của tenant khác, diễn giải dữ liệu thành code/template ngoài quyền, hoặc để lại side effect không kiểm soát** — kể cả khi nó đi qua loops, includes, filters, DB helpers, background workers, PDF converters, caches hoặc nội dung do AI tạo.








