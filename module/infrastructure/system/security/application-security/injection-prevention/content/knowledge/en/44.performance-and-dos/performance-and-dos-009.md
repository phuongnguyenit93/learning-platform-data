# Circuit breaker: Cắt mạch lỗi phụ thuộc để bảo vệ hiệu năng và giảm tác động DoS do injection

## 1. Circuit breaker là gì và vì sao có mặt trong bảo mật ứng dụng?

**Circuit breaker** (bộ ngắt mạch) là một cơ chế **kiểm soát việc gọi tới một thành phần phụ thuộc** khi thành phần ấy liên tục thất bại, quá chậm hoặc tỏ ra không đáp ứng được yêu cầu. Thay vì để mỗi request tiếp tục gọi downstream đang lỗi rồi chiếm thread, connection, bộ nhớ và timeout, circuit breaker có thể tạm **từ chối các cuộc gọi mới đến dependency ấy**, sau đó cho một số lượng nhỏ yêu cầu kiểm tra phục hồi trước khi mở lại luồng bình thường.

Trong chương **Performance và DoS**, cơ chế này liên quan trực tiếp đến khả năng duy trì availability của một hệ thống xử lý dữ liệu không tin cậy. Với module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, lỗi injection có thể biến input thành cú pháp SQL/NoSQL, OS command, biểu thức template, XPath/LDAP, HTML/JavaScript, hoặc instruction dẫn tới tool call. Một payload không nhất thiết lấy cắp được dữ liệu; đôi khi nó kích hoạt **truy vấn tốn kém, regex backtracking, XML expansion, recursive resolver, external dependency timeout hoặc retry storm**, dẫn tới cạn tài nguyên và từ chối dịch vụ.

Circuit breaker giúp **giới hạn hậu quả lan truyền sang các requests khác và các upstream services** khi một dependency bắt đầu mất ổn định. Tuy nhiên:

> **Circuit breaker không phải cơ chế lọc hay vá injection.** Nó không ngăn dữ liệu thành cú pháp truy vấn, không xác thực quyền truy cập, không loại bỏ XSS, không bảo vệ bí mật và không thay thế resource limits ở chỗ thực thi. Nó là lớp resilience/availability bổ sung khi tác vụ đã đến một dependency.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `CLOSED`, `OPEN`, `HALF_OPEN` và những chuyển trạng thái cần kiểm chứng.
2. Chọn failure/slow-call signals, sliding window, minimum calls, cooldown và probe budget phù hợp dependency.
3. Phân biệt **timeout, circuit breaker, retry, bulkhead, rate limit, queue limits, load shedding** và **admission control**.
4. Nhận biết khi nào một lỗi do **input không hợp lệ** không nên được tính là failure của downstream.
5. Áp circuit breaker cho HTTP/RPC/DB/search/LLM tool adapter mà không nhân tải hoặc phá authorization.
6. Phân tích circuit breaker có thể giảm blast radius của DoS sau SQL/NoSQL injection, GraphQL resolver abuse, SSRF/XXE hoặc OS tool hangs đến đâu.
7. Thiết kế fallback an toàn theo tính chất fail-open/fail-closed, idempotency và data sensitivity.
8. Kiểm thử chuyển trạng thái, concurrency, timeouts và probe recovery bằng synthetic dependencies.
9. Quan sát metrics/alerts mà không lộ payload, secrets hoặc tạo high-cardinality labels.
10. Triển khai policy theo service ownership, SLO, canary, incident runbook và quản lý ngoại lệ.

## 2. Vấn đề gốc: một dependency chậm có thể làm cả hệ thống nghẽn

Giả sử một API nhận 200 requests/giây và mỗi request gọi một search service. Bình thường một call kéo dài 50 ms. Khi search service quá tải do một truy vấn tốn kém, latency có thể tăng lên 15 giây. Nếu ứng dụng tiếp tục giữ hàng trăm requests, các chi phí tích tụ:

- Worker threads/coroutines hoặc connection slots bị chiếm.
- HTTP clients chờ trong pool; new requests xếp hàng.
- Database/search pool cạn; timeout gây retries.
- Queue backlog tăng nhanh.
- Memory và request state được giữ lâu.
- Tracing/logging cho vô số errors cũng tạo tải.
- Một upstream timeout có thể kích hoạt nhiều downstream requests nữa.
- Health checks có thể bị nghẽn, gây restart và thêm tải.

Đây là **cascading failure**. Nếu nguyên nhân ban đầu là input có thể kích hoạt parser/query expression tốn kém, bài toán còn liên quan đến **application-layer DoS**.

### 2.1. Trước và sau khi có circuit breaker

```mermaid
flowchart LR
    A["Nhiều client requests"] --> B["API workers"]
    B --> C{"Breaker của search service"}
    C -->|"CLOSED / cho phép"| D["Search dependency"]
    C -->|"OPEN / từ chối nhanh"| E["Safe error hoặc bounded fallback"]
    D -->|"Healthy result"| F["Response theo contract"]
    D -->|"Failure / slow-call signal"| G["Failure window metrics"]
    G --> C
    H["Input schema + query cost limits"] --- B
    I["Rate limiter + bulkhead + timeout"] --- B
```

Khi breaker `OPEN`, calls mới **không đi tới dependency ấy** trong khoảng được chính sách quy định. Nhờ vậy hệ thống tránh nhân thêm tải lên một dịch vụ đang suy yếu, đồng thời giúp những endpoints không phụ thuộc nó tiếp tục hoạt động khi có isolation đúng.

### 2.2. Fast failure không đồng nghĩa server tự hết quá tải

Một breaker `OPEN` vẫn cần CPU để nhận request, authn/authz, kiểm tra policy và trả lỗi. Nếu có hàng triệu HTTP requests đến gateway, **rate limit, traffic shaping, concurrency admission, autoscaling và network protection** vẫn cần. Circuit breaker không chặn mọi hình thức DDoS từ Internet.

### 2.3. Chính xác điểm “ngắt” ở đâu?

Circuit breaker thường bao một **outbound operation**, ví dụ `orders-api → inventory-rpc` hoặc `report-worker → search-cluster`. Nó không tự giám sát execution time của code chạy local nếu không có một call boundary có thể cắt/mất quyền gọi.

Một unsafe regex chạy trên event loop, XML parser chạy trong cùng process hay lệnh hệ thống không có timeout cần **per-operation budget, cancellation, sandbox và limits** ở chính chỗ xử lý. Chỉ đặt breaker trước database không cứu CPU đã bị regex chiếm ở ứng dụng.

## 3. Ba trạng thái của circuit breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call condition vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ trước khi probe
    HALF_OPEN --> CLOSED: Đủ phép thử thành công
    HALF_OPEN --> OPEN: Probe thất bại hoặc quá chậm
    CLOSED --> CLOSED: Calls thành công/không tính lỗi
    OPEN --> OPEN: Từ chối requests không được phép probe
```

### 3.1. `CLOSED` — mạch đóng, call bình thường

- Outbound requests được phép đi qua nếu những controls khác vẫn cho phép.
- Tập hợp kết quả **success/failure/slow** trong cửa sổ quan sát.
- Khi có đủ samples và tiêu chí quá tải đạt ngưỡng, chuyển `OPEN`.
- Một lỗi không liên quan dependency có thể bị bỏ khỏi failure metrics theo classification policy.

`CLOSED` **không có nghĩa dependency luôn khỏe**, chỉ có nghĩa breaker hiện đang cho calls đi qua.

### 3.2. `OPEN` — ngừng gọi downstream một thời gian

- Calls mới đến dependency được từ chối nhanh, **không mở network connection mới** qua breaker path.
- Ứng dụng trả một failure code ổn định, queue/fallback có giới hạn hoặc dùng cached data khi policy cho phép.
- Ghi metrics/alert để điều tra.
- Sau cooldown, chuyển sang probing, không lập tức thả toàn bộ traffic.
- Đường gọi nào không đi qua breaker sẽ vẫn có thể đánh dependency; cần kiểm kê.

`OPEN` là trạng thái **bảo vệ tài nguyên**, không phải dấu hiệu chắc chắn đang bị tấn công. Dependency có thể hỏng do sự cố vận hành bình thường.

### 3.3. `HALF_OPEN` — cho phép một lượng probe rất nhỏ

- Chỉ cho `N` cuộc gọi thử được kiểm soát, không cho toàn bộ lưu lượng.
- Success/failure/timeout phải được tính theo cấu hình chính xác.
- Nếu đủ điều kiện thành công → `CLOSED` và resume theo policy.
- Nếu probe thất bại/slow theo policy → `OPEN` thêm một cooldown.
- Các requests không được phép làm probe phải bị từ chối hoặc xử lý bằng fallback có giới hạn.

**Bẫy:** Nếu hàng nghìn requests cùng nhìn thấy hết cooldown rồi đồng loạt gọi dependency, breaker có thể gây **thundering herd**. Cần atomic transitions, probe slots/concurrency limits và có thể jitter.

### 3.4. Trạng thái ban đầu và forced states

Tùy thư viện có thể có `DISABLED`, `FORCED_OPEN`, `METRICS_ONLY` hay `CLOSED` với mặc định khác nhau. Đây không phải những trạng thái chuẩn giống nhau ở mọi implementation. Nếu hỗ trợ operator override:
- Ghi reason, owner, expiry.
- Có audit.
- Không tự cho user request điều khiển trạng thái breaker.
- Test startup/redeploy behavior.
- Phân biệt forced-open trong maintenance với incident do metric.

## 4. Circuit breaker bảo vệ một downstream call, không bảo vệ toàn bộ request

Một request thường có nhiều bước:

```text
HTTP ingress
  -> authentication/authorization
  -> parse input + validate schema
  -> build typed query
  -> DB lookup
  -> search enrich
  -> external provider
  -> serialize response
```

Nếu breaker bảo vệ `search enrich`, nó **không tự**:
- Chặn DB query tốn kém trước đó.
- Thêm tenant authorization vào query.
- Chặn HTML injection ở response serializer.
- Giới hạn memory của XML parser.
- Giới hạn command execution trong worker.
- Ngăn data exfiltration qua approved HTTP provider.

Tốt hơn là thiết kế **defense layers**:

| Boundary | Primary control | Circuit breaker đóng vai trò gì? |
| --- | --- | --- |
| HTTP ingress | Authn, rate limit, per-client quota | Không thay ingress admission |
| Input/schema | Type/depth/size/semantic validation | Không phân tích grammar |
| SQL/NoSQL | Parameterization/typed query builder | Hạn call khi DB/search unhealthy |
| GraphQL resolver | Field authz, depth/cost budgets | Hạn downstream dependency failure |
| Regex/template/XML | Safe parser, bounded complexity/time | Không chặn CPU local đã bị chiếm |
| OS process | Safe argv, sandbox, kill timeout | Hạn gọi tool service nếu tách riêng |
| External HTTP | URL policy, egress restriction, timeouts | Hạn repeated calls tới provider đang lỗi |
| LLM tools | Tool schema, approvals, authz, quotas | Hạn retries khi tool backend unavailable |
| Output | Context encoding, safe DOM API | Không chống data disclosure |

## 5. Circuit breaker khác timeout, retry, bulkhead và rate limit

| Cơ chế | Quyết định chính | Vị trí điển hình | Giới hạn |
| --- | --- | --- | --- |
| **Timeout/deadline** | Một call được chờ bao lâu? | Client/DB/query/process | Không tự tránh calls lặp lại khi dependency hỏng |
| **Circuit breaker** | Có nên thử gọi dependency hiện tại? | Client/gateway adapter | Không buộc call in-flight dừng |
| **Retry** | Có thử lại một failure không? | Client/queue processor | Có thể nhân tải, duplicate side effects |
| **Bulkhead** | Tối đa bao nhiêu calls cùng chiếm tài nguyên? | Pool/semaphore/worker tier | Không tự đánh giá dependency đang hồi phục |
| **Rate limit** | Cho bao nhiêu requests mỗi đơn vị thời gian? | Gateway/service/tenant | Không tự biết dependency health |
| **Queue/backpressure** | Có tiếp nhận thêm jobs hay bắt producer chậm lại? | Workers/brokers | Queue vô hạn cũng dẫn tới DoS |
| **Load shedding** | Bỏ bớt workload ưu tiên thấp khi quá tải? | Ingress/service | Có thể làm giảm availability theo policy |
| **Input budget** | Query/parse/tool có tối đa bao nhiêu cost? | Parser/DB/GraphQL | Không tự xử lý sự cố mạng downstream |
| **Resource isolation** | Failure của một tenant/dependency lan tới ai? | Separate pools/processes | Cần capacity planning |
| **Cache** | Có thể phục vụ dữ liệu đã biết không? | App/CDN | Stale/tenant-mixing và sensitivity risks |

### 5.1. Timeout là giới hạn của một cuộc gọi

Nếu DB command timeout sau 2 giây, request đó có thể được trả về lỗi, nhưng **nếu mỗi client tiếp tục gửi 100 requests**, DB vẫn bị gọi nhiều lần. Circuit breaker có thể mở khi dependency liên tục timeout, tránh thêm calls.

**Timeout của client không luôn dừng thực thi server-side.** Phải kiểm chứng driver/DB support cancellation, transaction cleanup và resource quotas; nếu không, breaker chỉ ngăn calls mới còn queries cũ vẫn chạy.

### 5.2. Bulkhead ngăn một đường lỗi chiếm toàn bộ pool

Ngay khi breaker đang `CLOSED` hoặc chưa đủ mẫu để mở, concurrency limit giúp một dependency không chiếm toàn bộ worker resources. Đặc biệt hữu ích với long-tail latency và retries.

### 5.3. Rate limiting là chống floods từ nguồn

Circuit breaker có thể giữ DB nhưng application còn phải parse/authenticate request trước breaker; rate limiter và admission ở ingress vẫn cần để chặn client gây quá tải lên chính application.

### 5.4. Retries có thể khiến breaker hoạt động tệ hơn

Nếu 4 tầng microservice đều retry 3 lần, một request có thể tạo tối đa \(3^4 = 81\) attempts ở tầng cuối trong trường hợp mỗi tầng retry lồng nhau theo chính sách ấy. Đây chỉ là minh họa giới hạn trên, không phản ánh mọi topology. Nên có **retry budget tổng**, backoff+jitter, idempotency, ownership rõ ở một tầng, và không retry validation/authz failures.

## 6. Tín hiệu để mở mạch: lỗi nào thực sự đại diện dependency?

Một breaker hợp lý phải phân biệt **dependency failure** với **request-level lỗi dự kiến**.

| Kết quả | Thường tính failure? | Ghi chú |
| --- | --- | --- |
| Network connect timeout | Có | Downstream unavailable hoặc network issue |
| Read timeout | Có | Chậm hoặc mất response |
| Connection refused/reset | Có | Retry policy cần giới hạn |
| HTTP 5xx từ provider | Thường có theo API contract | Một số 5xx do gateway riêng; cần phân loại |
| HTTP 429 từ provider | Tùy provider và policy | Nên respect Retry-After; không mù quáng |
| HTTP 400 do input invalid | Thường không | Lỗi người gọi; không làm circuit mở |
| HTTP 401/403 | Thường không | Auth/config incident cần alert riêng |
| HTTP 404 domain-not-found | Thường không | Kết quả business có thể hợp lệ |
| User cancellation | Thường không | Không mặc định blame dependency |
| Application schema validation error | Không | Reject trước call |
| Missing tenant authorization | Không | Không nên gọi dependency |
| Invalid XML/JSON parse | Tùy vị trí | Input lỗi khác server bug/timeout |
| Slow successful response | Tùy slow-call policy | Có thể trigger trước timeout |
| DB statement timeout | Tùy root cause | Query DoS vs DB incident cần phân biệt |
| DB syntax error do unsafe query | Không nên dùng làm chính sách bảo vệ | Phải sửa injection; monitor riêng |

### 6.1. Vì sao không nên mở breaker bằng mọi `4xx`?

Một actor có thể gửi hàng nghìn invalid requests; nếu app tính mỗi `400` như dependency failure, actor có thể **cố ý làm breaker OPEN** và từ chối dịch vụ của người dùng hợp lệ. Những lỗi bị validator từ chối thường nên được đếm ở **abuse/validation metrics** chứ không phải health của dependency.

### 6.2. 401/403 và configuration drift

Một integration trả `401` vì token hết hạn có thể là incident nghiêm trọng, nhưng không cần đánh đồng với transient network health. Circuit breaker có thể fast-fail theo operator policy trong một số hệ thống, song phải có alert/credential rotation/runbook rõ; không retry auth failures vô hạn.

### 6.3. 429 có semantics tùy contract

Provider `429 Too Many Requests` có thể là rate-limit window có `Retry-After`. Dù có tính failure hay không, **không dùng breaker cooldown để bỏ qua server-provided throttling**. Cần per-provider rate budget, queue throttling và backoff. Một policy “429 mở breaker” có thể hợp lý ở adapter cụ thể, nhưng phải giải thích tính chất shared quotas/tenants và fallback.

### 6.4. Dependency trả 200 nhưng nội dung sai

Một upstream có thể phản hồi HTTP 200 nhưng JSON schema sai, signature invalid, hoặc dữ liệu không thỏa contract. Một client có thể phân loại đây là **dependency failure** nếu đó là lỗi hệ thống, nhưng không được dùng parsing side effects hoặc secret data như oracle thiếu kiểm soát.

## 7. Ngưỡng mở mạch: failure rate, slow-call rate và minimum calls

Một số thuật toán thường dùng:

- **Consecutive failures:** Mở mạch sau \(N\) failures liên tiếp (dễ hiểu nhưng dễ nhạy với noise).
- **Count-based sliding window:** Theo dõi kết quả \(W\) calls gần nhất.
- **Time-based sliding window:** Theo dõi calls trong khoảng \(T\) giây gần nhất.
- **Failure rate threshold:** Tỷ lệ failures vượt ngưỡng nếu số samples đủ.
- **Slow-call rate threshold:** Tỷ lệ calls có duration vượt \(L\) kể cả khi trả success.
- **Combined condition:** Mở nếu failure rate **hoặc** slow-call rate đạt ngưỡng theo policy.

### 7.1. Ví dụ bằng số

Giả sử một breaker có:
- Cửa sổ 20 completed calls gần nhất.
- `minimumNumberOfCalls = 10`.
- Failure-rate threshold = 50%.
- Chỉ tính network/timeouts/5xx, không tính 400/403.
- Cooldown 10 giây.
- Half-open 2 probes.

Nếu mới chỉ có 4 calls và cả 4 fail, **chưa đủ 10 samples** theo cấu hình; breaker chưa tự mở. Nếu có 12 calls trong window, 7 calls thuộc failure → \(7/12 \approx 58,3\%\), có thể mở. Đây là ví dụ minh họa thuật toán, không phải khuyến nghị universal thresholds.

### 7.2. Low-traffic service có thể không đạt minimum calls

Nếu adapter chỉ được gọi 2 lần/giờ, min calls 100 có thể không bao giờ mở breaker dù provider thường xuyên timeout. Dùng threshold phù hợp traffic và kết hợp individual timeouts; có thể cần alternative health checks hoặc min calls thấp hơn với sự đánh đổi false opens.

### 7.3. Cửa sổ theo thời gian và theo số lần có đánh đổi khác

Count-based window với 100 calls có thể chỉ chứa 1 giây ở peak traffic hoặc nhiều ngày ở low traffic nếu implementation không có time expiry. Time-based window 60 giây phụ thuộc traffic volume; có thể không đủ mẫu. Định nghĩa và kiểm tra semantics thực của thư viện đang dùng, kể cả reset behavior sau OPEN/HALF_OPEN.

### 7.4. Một tỉ lệ không có denominator là thông tin thiếu

Báo “failure rate 100%” với 1/1 calls khác 1000/1000 calls. Metrics nên có **count và rate**; policy cần minimum sample, window/volume và observed latency. Đừng áp một threshold toàn hệ thống không xét request mix.

## 8. Slow calls, tail latency và nguồn DoS dưới threshold timeout

Giả sử timeout của dependency là 3 giây, nhưng bình thường p99 chỉ 100 ms. Nếu nhiều calls kéo dài 2,5 giây rồi trả success, failure rate có thể 0%, nhưng pool vẫn bị chiếm và tail latency nặng.

**Slow-call rate** phát hiện suy thoái trước full timeout, với một ngưỡng duration được xác định từ SLO và workload. Tuy nhiên:
- Một truy vấn export/report hợp lệ có thể cố ý chạy lâu.
- Cold start/cache miss có pattern khác.
- Một field GraphQL có chi phí cao hơn field khác.
- Batch vs interactive workloads không nên dùng chung breaker.
- Một slow-call event không tự là injection.
- Query complexity/plan drift cần điều tra riêng.

### 8.1. Tách operation classes

Cùng search backend có:
- `catalog.searchInteractive` kỳ vọng nhanh.
- `catalog.exportBatch` được chấp thuận dài hơn.
- `catalog.reindex` chạy maintenance.

Dùng policy/bulkhead/breaker riêng theo **business operation và dependency capacity** khi cần. Nếu gộp tất cả, một batch job nặng có thể làm các truy vấn tương tác bị OPEN dù backend vẫn phục vụ chúng tốt.

### 8.2. Percentile và threshold

Một số libraries dùng **mỗi call có duration vượt \(L\)** để xác định slow calls, rồi tính tỷ lệ. Metrics p95/p99 dùng cho SLO/monitoring, không nhất thiết trùng trigger. Không nhầm “breaker mở khi p95 > X” với “slow call rate > Y%”.

## 9. Chọn cooldown và cơ chế recovery

**Cooldown** là thời gian breaker giữ `OPEN` trước khi cho probe; không phải thời gian đảm bảo dependency đã khỏe.

- Quá ngắn: probes/reopens liên tục, gây thêm tải.
- Quá dài: kéo dài outage dù dependency đã phục hồi.
- Độ dài hợp lý phụ thuộc recovery characteristics, health signals và service SLO.
- Có thể dùng exponential backoff/jitter trong chiến lược phù hợp.
- Tránh để tất cả instances cùng probe đúng một thời điểm.

### 9.1. Probe nên kiểm tra cái gì?

Một probe là một **call được phép trong HALF_OPEN**. Nếu operation bình thường có mutation/payment side effects, không nên tạo một probe nhân tạo làm thay đổi dữ liệu thật. Có thể:
- Chỉ để một số calls hợp lệ, idempotent đi qua.
- Dùng health/read-only endpoint nếu phản ánh dependency cần thiết.
- Tách provider health probe khỏi business operation nếu phù hợp.
- Giới hạn số probes/concurrency.
- Không gọi “health check OK” là chứng cứ mọi business actions ổn.

### 9.2. Một probe thành công chưa đủ trong nhiều hệ thống

Một dependency vừa hồi phục có thể trả 1 health request nhưng chưa sẵn sàng chịu peak load. Chính sách HALF_OPEN có thể yêu cầu nhiều successes; kết hợp adaptive ramp-up, concurrency limits và monitoring để tránh thundering herd.

### 9.3. Trạng thái local hoặc distributed

Mỗi app replica có breaker local riêng thì một provider outage có thể tạo nhiều probes tổng cộng. Một distributed breaker có thể giảm probes nhưng phụ thuộc state store/gateway riêng, và failure của store cần policy. Không có lựa chọn nào tự đúng cho mọi hệ thống; phải model tổng số clients, instances và provider capacity.

## 10. Fallback phải đúng semantics bảo mật

Khi `OPEN`, app phải quyết định trả gì:

| Operation | Fallback có thể chấp nhận | Fallback nên tránh |
| --- | --- | --- |
| Public recommendations | Trả empty/recent cached, dán nhãn stale | Trả cache của tenant khác |
| Public catalog | Cache có TTL/bounds theo policy | Bỏ price/security checks |
| Personal account balance | Safe `503` hoặc error | Đoán số dư hoặc cache không đủ quyền |
| Payment/transfer | Fail closed, status “pending/unknown” theo contract | Báo thành công dù chưa gọi provider |
| Permission/entitlement check | Fail closed nếu không thể xác minh | Allow mặc định khi auth service down |
| Security scan | Mark scan incomplete | Báo “no vulnerabilities” |
| Audit logging | Durable local queue theo policy hoặc fail safe | Bỏ logs bắt buộc âm thầm |
| External search | Safe degraded result nếu đúng business | Ghép raw SQL để query trực tiếp khác |
| LLM external tool | Tool error/approval needed | Dùng tool khác có quyền rộng hơn |
| Bulk export | Bounded retry/defer với owner | Copy private data vào public fallback store |

**Availability không hợp thức hóa bỏ kiểm soát authorization, tenant isolation hoặc dữ liệu nhạy cảm**. Một fallback “cho phép mọi request” khi dependency authz hỏng thường là security regression.

### 10.1. Fail open vs fail closed phải định nghĩa cụ thể

“Fail closed” ở authorization nghĩa là **không cấp quyền** nếu thiếu bằng chứng cho phép. Ở một gợi ý sản phẩm public, degradation có thể trả cached result vẫn an toàn. Cần quyết định **theo operation và data sensitivity**, không dùng một cờ `fallback=ALLOW` cho toàn bộ app.

### 10.2. Cache fallback và tenant isolation

Nếu dùng cache:
- Keys bao gồm tenant/principal/context theo policy.
- TTL/age rõ.
- Không reuse authenticated response vào public context.
- PII masking và field permissions giữ nguyên.
- Có monitoring stale serving.
- Có invalidation và consistency strategy.

Một cache miss hoặc cache stale không nên mở đường bypass đi thẳng tới dependency đang OPEN.

## 11. Retry storms: cách circuit breaker làm việc cùng retry budget

Giả sử một client gọi downstream 3 attempts cho mỗi user request. Khi dependency chậm, attempts làm nó càng quá tải; breaker có thể OPEN nhưng những requests đã in-flight và những layers không đi qua breaker vẫn tiếp tục.

**Thiết kế đúng:**
1. Xác định retry owner (thường một tầng gần downstream).
2. Chỉ retry **transient, retryable failures**.
3. Không retry invalid inputs, authz failure, không phù hợp schema.
4. Giới hạn max attempts, tổng deadline và backoff+jitter.
5. Có **retry budget** theo provider/service.
6. Tính breaker trên outcomes có semantics rõ (per-attempt hay final logical call; thư viện tùy design).
7. Tôn trọng provider throttling/Retry-After khi có.
8. Chỉ retry non-idempotent operations nếu có idempotency/cancellation guarantees phù hợp.
9. Thực thi breaker **trước** khi tạo retry storm hoặc đảm bảo retries được breaker bao phủ.

### 11.1. Thứ tự wrappers quan trọng

Hai mô hình:

```text
CircuitBreaker( Retry( HTTP call ) )
    -> Breaker nhìn outcome sau các retry attempts.
    -> Một logical request có thể phát nhiều network calls trước khi breaker ghi 1 failure.

Retry( CircuitBreaker( HTTP call ) )
    -> Mỗi retry attempt có thể bị breaker đánh giá.
    -> Nếu OPEN, retry tiếp vào OPEN có thể tạo busy-loop nếu cấu hình sai.
```

Không có một thứ tự luôn đúng: chọn theo **failure accounting, latency budget, cancellation, rate policy và side effects**. Test actual library composition, không suy chỉ từ tên decorator.

### 11.2. Timeout tổng phải bao cả retries

Nếu mỗi attempt có timeout 5 giây và có 4 attempts, request có thể vượt 20 giây cộng backoff. Cần **end-to-end deadline** và cancellation, không chỉ per-attempt socket timeout.

### 11.3. “Call failed” không có nghĩa side effect chưa xảy ra

Một payment API có thể xử lý giao dịch thành công nhưng response timeout. Retry hoặc HALF_OPEN probe lặp lại mutation có thể làm double-charge nếu thiếu idempotency key và reconciliation. Circuit breaker phải phối hợp contract của downstream.

## 12. Bulkhead, bounded queue và backpressure

Một breaker có thể cần nhiều samples trước khi mở; trong giai đoạn đó, request storm vẫn chiếm tài nguyên. **Bulkhead** hạn số calls cùng lúc tới dependency.

Ví dụ:
- Tối đa 20 concurrent calls tới search service.
- Queue tối đa 40 pending calls.
- Vượt mức → trả error/429/503 theo contract hoặc fallback.
- Per-request timeout.
- Circuit breaker đánh giá failures/slow calls.
- Retry budget ngăn workload nhân lên.

```mermaid
flowchart TD
    A["Ingress with auth and rate limit"] --> B["Bounded queue / concurrency gate"]
    B -->|"Accepted"| C{"Circuit breaker"}
    B -->|"Over capacity"| D["Load shed / bounded error"]
    C -->|"Allowed"| E["Timeout-bounded dependency call"]
    C -->|"OPEN"| F["Fail fast / safe fallback"]
    E --> G["Classified outcome"]
    G --> C
    H["Query size / cost and tenant policy"] --- A
```

### 12.1. Không đặt queue vô hạn trước breaker

Một queue vô hạn có thể giữ hàng triệu requests trong RAM dù breaker OPEN; khi phục hồi tạo bão calls và stale work. Cần queue capacity, expiry/deadline, backpressure và dead-letter policy khi thích hợp.

### 12.2. Bulkhead theo tenant hoặc class

Nếu một tenant gửi rất nhiều expensive queries:
- Per-tenant quota và query cost budget chặn actor gây nhiễu.
- Dedicated pool cho interactive vs batch.
- Breaker theo downstream health.
- Global capacity guard bảo vệ tổng hệ thống.

Đừng tạo breaker cho từng arbitrary query string hoặc tenant ID không giới hạn nếu state/metrics có thể nổ về cardinality; dùng bounded cardinality và carefully scoped keys.

### 12.3. Một circuit OPEN không giải quyết đã-in-flight requests

Đối với tasks đang chạy:
- Per-call cancellation.
- DB query timeout/statement timeout.
- Process kill timeout.
- HTTP deadline.
- Worker lease/job timeout.
- Resource limits.

**Không dùng OPEN transition như cơ chế “dừng mọi query đã khởi động”.** Đó là một quyết định về admission cho các calls mới, không phải rollback những side effects đang chạy.


## 13. Circuit breaker và injection-induced DoS: xác định giới hạn thực

Injection có thể làm mất availability theo những cơ chế khác nhau:

| Loại rủi ro | Ví dụ cơ chế | Breaker có giúp? | Biện pháp gốc |
| --- | --- | --- | --- |
| SQL injection | Query structure bị mở rộng, join/sort cực tốn kém | Có thể hạn calls mới tới DB | Bind values, allowlist identifiers, query timeout/cost |
| NoSQL operator injection | Regex/aggregation ngoài policy | Có thể hạn search requests | Typed queries, indexed filters, query limits |
| GraphQL resolver abuse | Nested fields tạo fan-out | Có thể hạn calls tới từng backend | Depth/complexity, field authz, batching |
| ReDoS | Regex backtracking CPU-bound trong process | **Không cứu CPU call đang chạy** | Safe regex, input bounds, process isolation |
| XML entity/expansion | Parser dùng nhiều CPU/RAM hoặc external fetch | Chỉ có thể hạn service boundary | Disable DTD/XXE, entity/size/depth limits |
| Template/expression injection | Evaluation/recursion hoặc gọi service | Hạn external dependency calls | Không compile user template, sandbox/limits |
| OS command/argument injection | Process treo, spawn many subprocesses | Hạn calls tới isolated tool service | Fixed argv, sandbox, process timeout |
| SSRF | Many outbound requests tới internal/external API | Hạn repeated calls tới target adapter | Destination allowlist, egress deny, redirects |
| Prompt injection | Agent gọi tools lặp vô hạn hoặc fan-out | Có thể hạn backend tool adapter | Tool authz/schema, max steps/calls/tokens |
| General HTTP flood | Rất nhiều requests ở ingress | Không đủ | Gateway rate limits, WAF/traffic control |
| Database outage bình thường | Network/DB timeout | Thường có | Timeouts, breaker, bulkhead, recovery |

**Định lý thực hành:** Circuit breaker chỉ có thể giảm tác động ở một **call boundary được kiểm soát**; nó không thay parser/query semantics và không phải một nút “kill” cho mọi hoạt động đã bắt đầu.

### 13.1. Không để attacker biến breaker thành công cụ DoS

Nếu API tính user-input validation failures hoặc mọi query errors là “dependency failure”, actor có thể gửi malformed inputs khiến **global breaker** mở, làm gián đoạn khách hàng hợp lệ.

Các phòng vệ:
- Không count expected `4xx`/schema rejects.
- Dùng rate limit và validation trước downstream.
- Xác định errors là **dependency health** hay **malicious/invalid request**.
- Cân nhắc breakers riêng cho operation classes/tenants/capability domains khi có khả năng cô lập.
- Alert về tỷ lệ rejected input thay vì đánh đồng với backend outage.
- Không dựa hoàn toàn vào breaker để giới hạn expensive but successful calls.

### 13.2. “Breaker opened” là symptoms, không root cause

Khi mạch mở do DB timeouts:
- Có thể là SQL injection/expensive query.
- Có thể là thiếu index, DB migration, storage IO stall.
- Có thể là worker pool hoặc network outage.
- Có thể là provider rate limit.
- Có thể là thói quen retry sai.

Không tự gắn nhãn security incident chỉ từ breaker OPEN. Cần correlate with request classes, query fingerprints, input validation rejects, DB plans và verified traces trong quyền được phép.

## 14. SQL injection, query cost và circuit breaker của database

Một DB bị query nặng có thể giữ transactions và connections lâu. Nếu đầu vào không tin cậy bị ghép vào `WHERE`, `ORDER BY`, `LIMIT` hoặc dynamic SQL, attacker có thể ảnh hưởng cấu trúc và chi phí truy vấn.

Ví dụ minh họa **không an toàn**:

```python
# Raw sort_expression từ user không được nối vào SQL.
query = (
    "SELECT id, total_amount FROM orders "
    "WHERE tenant_id = ? ORDER BY " + sort_expression
)
cursor.execute(query, (trusted_tenant_id,))
```

Ngay cả khi `tenant_id` đã bind đúng, `sort_expression` vẫn là SQL syntax ngoài kiểm soát.

### 14.1. Fix injection ở query builder, không phải breaker

Dùng mapping trusted literals:

```python
SORT_FIELDS = {
    "created": "created_at",
    "total": "total_amount",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_query(sort_key, direction):
    if sort_key not in SORT_FIELDS:
        raise ValueError("Unsupported sort field")
    if direction not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    return (
        "SELECT id, total_amount FROM orders "
        "WHERE tenant_id = ? ORDER BY "
        + SORT_FIELDS[sort_key] + " "
        + SORT_DIRECTIONS[direction] + " LIMIT ?"
    )
```

Bound parameters vẫn truyền `tenant_id` và numeric limit theo driver; quyền truy cập `total_amount` còn phải kiểm tra theo principal. Các tên field/SQL syntax là server-owned constants.

### 14.2. Thêm các resource controls của DB

- Query/statement timeout ở DB server hoặc driver.
- Connection pool maximum size và acquisition timeout.
- Transaction timeout; tránh giữ locks ngoài ý định.
- Index/query plan analysis trong test environment.
- Row/result count/page size limits.
- Memory/work_mem/resource group limits tùy engine.
- Read replica hoặc workload isolation cho reports.
- Per-tenant query budgets khi phù hợp.
- Least-privilege DB role; chặn unsafe extensions/functions.
- Cancel queries khi client deadline đạt, xác nhận DB server thật sự dừng.

Circuit breaker giúp **ngừng gửi thêm calls tới DB đang suy yếu**, nhưng SQLi fix vẫn là typed binding/structure allowlist.

### 14.3. DB timeouts: counted hay không?

Một DB `statement_timeout` có thể do:
- Service-wide database saturation → dependency failure.
- Một user query không có index hoặc complexity cao → abuse/resource event.
- Explicit cancellation do client đóng request → caller cancellation.

Tùy classification policy, không phải mọi statement timeout đều nên làm mở global breaker. Cân nhắc **per-operation performance policy**, query complexity guard và visibility để tránh malicious input gây outage cho benign traffic.

### 14.4. Transaction safety khi breaker OPEN

Nếu breaker từ chối một DB call **sau khi transaction đã thực hiện các writes khác**, ứng dụng phải rollback/compensate đúng cách. Không trả “success” khi một bước critical DB write bị bỏ qua. Dùng transaction boundary và idempotent state machine có thể recovery.

## 15. NoSQL/search DSL: resource amplification và operator abuse

NoSQL databases và search engines nhận JSON objects/query DSL có semantics riêng. Một API cho user đưa arbitrary aggregation pipeline hoặc regex có thể bị khai thác để tiêu tốn CPU, RAM hoặc truy vấn ngoài phạm vi.

Ví dụ không nên:

```javascript
// Không truyền raw filter object để client chọn toán tử tùy ý.
const filters = req.body.filters;
const rows = await database.collection("orders")
  .find(filters)
  .toArray();
```

Typed filter:

```javascript
const STATUSES = new Set(["NEW", "PAID", "CANCELLED"]);

function buildOrderFilter(input, principal) {
  if (
    !input ||
    typeof input.status !== "string" ||
    !STATUSES.has(input.status)
  ) {
    throw new TypeError("Invalid status");
  }
  return {
    tenantId: principal.verifiedTenantId,
    status: { $eq: input.status },
  };
}
```

### 15.1. Rủi ro availability

- Regex operator không giới hạn độ dài/complexity.
- Wildcard/full-text queries quét khối lượng lớn.
- Aggregation pipeline/grouping tốn memory.
- Deep nested filters và combinatorial conditions.
- Unbounded `toArray()` materializes toàn bộ results.
- Scans cross-shards/clusters.
- Retries khi search backend đã saturated.

### 15.2. Breaker nên bao đúng adapter

Một `searchClient.execute` breaker có thể cắt calls mới khi backend trễ hoặc lỗi, nhưng **sẽ không ngăn một query chấp nhận hợp lệ có cost vượt budget**. Thêm:
- Typed builder với approved operators/fields.
- Max regex/query length và complexity.
- Query/request timeout ở backend.
- Sort/filter/index policy.
- Pagination/result size.
- Per-tenant quota và bulkhead.
- Circuit breaker và fallback không rò kết quả tenant khác.

### 15.3. Search API trả 200 nhưng chi phí đang tăng

Nếu queries lâu nhưng thành công, slow-call rate có thể phát hiện một dạng saturation. Song song cần query-cost metrics, query class và indexing improvements để không phải giữ breaker OPEN triền miên.

## 16. GraphQL: N+1/fan-out và circuit breakers tại resolver

Một GraphQL request có thể chứa nhiều fields/resolvers và gọi:
- SQL database.
- Search index.
- Inventory service.
- Pricing provider.
- Recommendation service.
- User profile service.

Nếu chỉ bảo vệ toàn bộ `POST /graphql` bằng một breaker chung, một resolver không quan trọng gặp lỗi có thể làm **toàn bộ GraphQL API** fail fast. Tốt hơn, khi phù hợp:
- Breaker **per downstream dependency/operation class**.
- Field-level authorization.
- Query depth, breadth/alias và complexity limits.
- DataLoader/batching để tránh N+1.
- Per-request cost và execution deadline.
- Bounded concurrency khi dispatch resolvers.
- Partial response/error policy không lộ dữ liệu.

### 16.1. Variables không đồng nghĩa downstream query an toàn

GraphQL variable `term` có thể được bind đúng vào document, nhưng resolver vẫn có thể ghép vào raw SQL hoặc search DSL. Breaker không thay binding/typed query builder.

### 16.2. Batch/fan-out và breaker accounting

Một GraphQL request có thể tạo 100 calls tới inventory. Breaker nhìn **100 dependent calls** hay chỉ một aggregated logical operation? Cần hiểu metrics và concurrency. Dù breaker OPEN sau một số failures, 90 calls đã khởi tạo có thể còn in-flight. Dùng batching, semaphore và complexity/cost budgets để giảm fan-out ngay từ đầu.

### 16.3. Field fallback có thể là data integrity risk

Nếu pricing resolver lỗi, không được tự thay price bằng 0 hoặc một giá trị chưa xác minh rồi cho phép checkout. Có thể trả field error/partial result cho màn hình xem catalogue nếu contract cho phép, nhưng **critical authorization/payment decisions phải fail safe**.

## 17. ReDoS: breaker không dừng regex CPU-bound ở cùng process

**Regular Expression Denial of Service (ReDoS)** xảy ra khi một pattern/engine/input combination gây quá nhiều bước xử lý, ví dụ catastrophic backtracking. Nếu regex chạy trên application event loop/thread, circuit breaker của HTTP client tới DB **không chặn được phép tính regex đang chạy**.

### 17.1. Chuỗi rủi ro

```text
Untrusted search pattern / field
   -> insufficient length/grammar validation
   -> vulnerable regex engine
   -> long CPU task
   -> app event-loop/worker starvation
   -> unrelated requests time out
```

### 17.2. Biện pháp gốc

- Không cho user tùy ý định nghĩa regex nếu nghiệp vụ không cần.
- Cố định pattern hoặc dùng literal escaping.
- Chọn linear-time/safe regex engine nếu phù hợp.
- Giới hạn input/pattern length và complexity.
- Timeout/cancellation có khả năng **thực sự preempt** workload (đòi hiểu runtime).
- Chạy risky parser trong isolated process/container có CPU/RAM budgets.
- Rate limit và per-tenant concurrency.
- Instrument regex execution time.

### 17.3. Breaker trước một regex worker service

Nếu ứng dụng gọi dedicated `regex-match-service` qua RPC, breaker có thể ngăn thêm remote calls khi worker pool saturated. Nhưng worker service vẫn phải có **per-task limits** và health/readiness; không dùng breaker làm lý do cho phép unbounded regex trong process ấy.

## 18. XML expansion, XPath, template evaluation: tách parser khỏi dependency

Một XML parser có thể tiêu tốn CPU/RAM qua DTD/entity expansion hoặc deep nesting; XPath/XQuery có thể chạy selector tốn kém; template engine có thể đánh giá biểu thức hoặc đệ quy ngoài policy.

### 18.1. Nếu parser chạy cùng process

Circuit breaker bao HTTP/DB downstream không ngắt được phần code parser đang bận:
- Disable DTD/external entities/XInclude nếu không cần.
- Limit bytes/nodes/depth/entities.
- Không nhận arbitrary XPath expressions.
- Dùng XPath variable binding.
- Compile templates từ trusted source, không từ user text.
- Limit render depth/output/time.
- Isolate untrusted document conversion trong sandbox.
- Không mount secrets hoặc mở arbitrary network.

### 18.2. Nếu parser là remote microservice

Có thể đặt breaker ở caller-to-parser-service boundary:
- Breaker per parser service/operation.
- Timeout bao gồm network + service processing budget.
- Bounded queue và concurrency.
- Reject input vượt size/depth trước RPC.
- Circuit OPEN trả safe processing-failed/pending status, không silently accept incorrect output.
- Health probes không được tự tạo tài nguyên tốn kém.

### 18.3. XXE outbound fetch khác parser CPU expansion

Nếu XML parser cố gọi external URL:
- URL/destination allowlist và network egress deny là controls chính.
- Breaker có thể hạn repeated calls tới **approved fetch adapter** đang timeout.
- Breaker không ngăn parser đọc local files nếu chúng nằm trong quyền process.

Đừng xem một mạch đã mở là bằng chứng đã phòng được XXE hoặc XPath injection.

## 19. OS commands, native tools và hung subprocesses

Một file-processing service có thể gọi image converter, PDF renderer hoặc archive utility. Nếu attacker kiểm soát argv/flags hoặc input file, một tool có thể:
- Chạy lâu.
- Tạo subprocesses.
- Mở nhiều file/network connections.
- Ghi output vô hạn.
- Chiếm CPU/memory/disk.
- Kích hoạt câu lệnh ngoài ý định khi ghép shell.

### 19.1. Trước hết sửa command/argument injection

Không ghép untrusted data vào shell string. Sử dụng fixed executable và **argument array**, whitelist options, validate paths và format. Tuy nhiên `shell:false` **không tự chống argument injection** nếu user input được CLI parse như option.

### 19.2. Resource bounds của subprocess

- Process wall-clock timeout và kill/cancel đúng process group/tree.
- CPU/memory/file descriptor limits.
- Maximum stdout/stderr bytes; không buffer vô hạn.
- Working-directory và filesystem sandbox.
- Non-root/least privilege identity.
- Network egress restrictions.
- Queue/concurrency limit.
- Cleanup temporary files.
- Error messages không xuất raw stderr có secrets.

Một breaker bao remote conversion service giúp hạn calls mới khi conversion backend đang lỗi, nhưng không đảm bảo kill một native process đã treo.

### 19.3. Fail-safe khi convert lỗi

Không trả file “thành công” nếu file chưa được tạo/kiểm tra. Có thể trả job status `FAILED`/`RETRY_LATER` theo workflow; retry phải có idempotency key và attempt cap để không phát sinh file/export trùng vô hạn.

## 20. SSRF và HTTP integrations: breaker không là destination policy

Một endpoint như `fetchPreview(url)` có thể bị lạm dụng thành arbitrary URL fetcher. Circuit breaker theo host hoặc provider có thể giảm số calls tới một địa chỉ đang lỗi, nhưng **không xác minh URL hợp pháp**.

Một thiết kế đúng:
1. Chỉ định approved URL schemes và business destinations.
2. Parse/canonicalize hostname, port, IPs theo đúng transport.
3. Chặn private/link-local/metadata/unapproved networks theo policy.
4. Revalidate redirects và DNS/connection destination.
5. Network egress default deny hoặc trusted proxy.
6. Authz và data minimization trước outbound.
7. Timeouts/bytes/redirect/count limits.
8. Circuit breaker **sau** khi đã xác định approved integration.
9. Per-integration rate/connection/queue quotas.

### 20.1. Breaker key không nên do attacker tự tạo

Nếu lấy raw user URL làm breaker key, mỗi arbitrary hostname tạo một breaker state mới, gây:
- Memory/cardinality explosion.
- Metrics labels không giới hạn.
- State eviction làm mất policy hiệu quả.
- Mỗi host mới được thả calls khi previous host đã OPEN.
- Khó correlation và ownership.

Ưu tiên **fixed adapter ID/provider ID** từ business registry. Với tính năng custom webhook nhiều tenants, dùng **dedicated delivery tier** với bounded, tenant-scoped budgets và bounded state cache; không cho public request tạo unbounded breaker instances.

### 20.2. HTTP 429 và per-provider rate limit

Nếu approved provider trả `429`, thường cần tôn trọng `Retry-After` và queue throttling. Một circuit breaker global có thể ngăn mọi tenants dù chỉ tenant A vượt quota; cần phân biệt account-specific quota, provider-wide outage và tenant isolation.

### 20.3. Latency của TLS/DNS và errors

Timeout do DNS resolution, TCP connect, TLS handshake, proxy CONNECT hoặc response read có nguyên nhân khác nhau. Phân loại metrics chi tiết nhưng label hữu hạn, không ghi raw customer URL. Breaker chỉ nhìn outcomes đã được transport/client chuyển thành error categories có nghĩa.

## 21. LLM/agent tool calls: giới hạn vòng lặp và downstream overload

Một agent tiêu thụ untrusted prompt/document có thể được chỉ dẫn gọi search, report, email hoặc external APIs nhiều lần. Một **prompt injection** có thể gây tool-use amplification hoặc cost/availability degradation.

Circuit breaker bảo vệ **tool backend dependencies** (search API, model API, document converter), nhưng không phải cơ chế quyết định tool call có được phép hay không.

### 21.1. Thứ tự kiểm soát nên rõ

```mermaid
flowchart TD
    A["Untrusted prompt / retrieved content"] --> B["Agent proposes tool intent"]
    B --> C["Tool schema + principal authorization"]
    C -->|"Denied"| D["Safe rejection and audit"]
    C -->|"Allowed"| E["Call/step/token quota + budget"]
    E --> F{"Breaker for approved tool adapter"}
    F -->|"CLOSED/HALF_OPEN"| G["Timeout-bounded tool call"]
    F -->|"OPEN"| H["Safe tool-unavailable result"]
    G --> I["Classified result + side effect audit"]
    J["No arbitrary network/tool permissions"] --- C
```

### 21.2. Controls không được bỏ

- Per-user/tenant tool authorization.
- Fixed schema/approved destinations.
- Maximum agent steps/tool calls/tokens.
- Overall wall-clock and cost budget.
- Per-tool concurrency.
- Sensitive-action human approval.
- Secret minimization và context retention policy.
- Idempotency và retries cho side-effect tools.
- Breaker khi backend unhealthy.
- Egress restriction, tool-result isolation.

### 21.3. Fallback sang tool khác là thay đổi quyền

Nếu primary search tool OPEN, không tự fallback sang generic SQL shell, arbitrary HTTP fetch hoặc provider có quyền rộng hơn. **Degraded mode phải giữ cùng hoặc chặt hơn authorization/data policy**.

### 21.4. Giới hạn token/chi phí khác giới hạn network calls

Một request model có thể sinh chi phí lớn trước khi gọi external tool. Breaker ở tool backend không thay model token/cost quotas, input length limits hoặc cancellation.

## 22. Multi-tenant fairness: circuit breaker, quotas và blast radius

Một shared dependency phục vụ nhiều tenants. Nếu một tenant A gây truy vấn đắt hoặc lỗi dự kiến, một global breaker mở có thể làm tenant B mất dịch vụ.

### 22.1. Mẫu phân quyền tài nguyên

| Layer | Mục đích | Gợi ý |
| --- | --- | --- |
| Per-tenant input quota | Ngăn A gửi vô hạn | Requests/queries/cost/bytes |
| Per-operation complexity | Ngăn một call quá đắt | Query depth/regex cost/rows |
| Per-tenant concurrency | Ngăn monopolize pool | Bounded permits |
| Dependency bulkhead | Hạn tổng in-flight | Small isolated pool |
| Circuit breaker | Cắt calls khi downstream thực sự unhealthy | Failure classifier + min samples |
| Shared global capacity guard | Bảo vệ instance/cluster | Admission/load shed |
| Authorization | Không vượt tenant/data rights | Resource-level checks |
| Observability | Phân biệt caller abuse vs outage | Aggregated categories |

### 22.2. Không tạo unbounded per-tenant breakers

Một hệ thống có hàng triệu tenant IDs không nên mặc nhiên tạo mỗi tenant một object breaker/metrics series:
- Phải có bounded state/LRU/TTL có chính sách.
- Chỉ tạo keys từ authenticated/trusted context.
- Group tenants theo backend partition/capacity pool khi phù hợp.
- Giới hạn metric label cardinality.
- Đánh giá memory/lock contention của breaker implementation.

### 22.3. Khi shared dependency thực sự outage

Global breaker theo **shared backend** có thể hợp lý: tất cả tenants đều chịu ảnh hưởng của một cluster mất khả dụng. Nếu chỉ một tenant quota bị từ chối, đó là **per-tenant rate policy**, không nên làm global breaker mở.

## 23. Chọn granularity và vị trí breaker theo topology

Có thể đặt breaker:
- Trong SDK/client adapter của service.
- Tại service mesh/gateway egress.
- Ở API gateway cho downstream route.
- Trong queue consumer trước external provider.
- Theo DB/search cluster connection adapter.
- Theo logical operation, resource pool hoặc provider account.

### 23.1. Quy tắc chọn breaker key

Một breaker key tốt thường là:
- **Stable**, không do raw user input.
- **Có owner** và health semantics rõ.
- **Có khả năng cô lập** khỏi dependencies khác.
- **Có traffic** để thống kê.
- **Bounded cardinality**.
- **Không dùng làm kênh truy cập vượt quyền**.

Ví dụ: `inventory-read-east`, `payment-provider-v2`, `search-interactive`. Không dùng full URL/request ID/arbitrary search string làm key.

### 23.2. Một breaker toàn bộ monolith có thể quá rộng

Một lỗi của optional recommendation provider không nên làm checkout, login, DB writes đều bị từ chối. Tách breaker theo dependency/capability và phụ thuộc mức độ critical của từng operation.

### 23.3. Một breaker quá mịn có thể thiếu dữ liệu

Nếu tạo breaker per unique query, mỗi mạch chỉ có một sample và không đạt minimum calls; còn memory metrics tăng vô hạn. Chọn grouping phản ánh **shared failure domain**, không phải mỗi request.

### 23.4. Service mesh/gateway breaker vs SDK breaker

Gateway có thể giúp centralize outbound health/policies, nhưng SDK biết:
- Business error code vs transient error.
- Operation idempotency.
- User cancellation.
- Response schema validity.
- Tenant-specific fallback.

Trong khi đó SDK có thể không biết tổng load toàn cluster. Khi dùng nhiều tầng, phải test **chồng chéo thresholds/timeouts/retries** để tránh hai breaker tự tạo vòng storm/recovery khó dự báo.


## 24. Thiết kế threshold từ workload, SLO và failure domain

Một breaker production cần kết nối ngưỡng mở mạch với **traffic, độ trễ và business impact**, không lấy một default áp cho mọi dependency.

| Cấu hình | Câu hỏi thiết kế |
| --- | --- |
| Count-based/time-based window | Sample được tính thế nào? |
| Minimum calls | Có đủ request để tạo kết luận đáng tin? |
| Failure rate | Bao nhiêu % transient failures trước OPEN? |
| Slow-call duration | Thế nào là chậm đối với operation này? |
| Slow-call ratio | Bao nhiêu calls chậm khiến downstream unhealthy? |
| OPEN wait duration | Dependency cần bao lâu để phục hồi? |
| HALF_OPEN probes | Bao nhiêu calls và concurrency được phép thử? |
| Timeout/deadline | Một call và toàn request có giới hạn bao nhiêu? |
| Retry budget | Có nhân tải hoặc lặp side effects không? |
| Bulkhead | Bao nhiêu in-flight calls và pending queue? |
| Fallback | Operation có thể degraded mà vẫn giữ data/authz correctness? |
| Ownership | Ai có quyền sửa policy và dùng evidence nào? |

### 24.1. Thời gian giữ request tác động tới khả năng chịu tải

Theo định luật Little trong hệ thống ổn định:

\[
L = \lambda W
\]

\(L\): số requests trung bình trong hệ thống, \(\lambda\): tốc độ arrival trung bình và \(W\): thời gian lưu lại trung bình. Khi downstream latency tăng, in-flight resources thường tăng nếu arrival không được hạn chế. Công thức giải thích **cascading saturation** chứ không tạo ra một threshold breaker tự động.

### 24.2. Đừng gộp tất cả operation classes

Interactive search, PDF render, batch export, payment authorization và LLM generation khác nhau về latency budget, criticality, retry safety và capacity. Một `slowCallDurationThreshold` dùng chung dễ làm operations hợp lệ bị OPEN hoặc bỏ sót overload của operation nhanh.

### 24.3. Bắt đầu bằng observe-only nếu chưa có baseline

Có thể ghi latency/errors/traffic volumes trước, thử threshold với synthetic failures trong staging, rồi bật enforcement canary. Nhưng **observe-only không chặn calls**; nó là bước hiệu chỉnh, không thay các timeouts/concurrency limits đã bắt buộc.

## 25. State machine phải đúng dưới concurrency

Một breaker không chỉ có biến `open = true`. Những race conditions thường gặp:

1. Nhiều requests cùng hết cooldown và đồng loạt vào HALF_OPEN.
2. CLOSED call hoàn thành muộn sau khi mạch đã OPEN.
3. HALF_OPEN success từ một probe ghi đè trạng thái OPEN do probe khác fail.
4. Exception trong callback khiến probe slot bị giữ mãi.
5. Process restart reset CLOSED trong lúc backend vẫn outage.
6. Wall clock/NTP nhảy làm cooldown sai.
7. Retry layer bắt `CircuitOpen` nhưng vẫn retry loop.
8. State reset không xóa/không phân định samples từ generation cũ.

**Các bất biến cần giữ:** atomic state transitions, bounded HALF_OPEN permits, không giữ lock suốt network call, monotonic clock, generation token cho completed calls cũ, guaranteed cleanup và không cho caller tự thay state.

## 26. Python: reference circuit breaker đồng bộ có thể kiểm thử bằng fake clock

Đây là ví dụ **giáo dục, không phải thư viện production**. Nó dùng standard library, một concurrent HALF_OPEN probe, count-based sliding window, failure ratio, cooldown và thread-safe state. Một adapter phải chuyển **lỗi dependency thực sự** thành `DependencyFailure`; application validation errors không được tính là failures.

```python
from collections import deque
from threading import Lock
from time import monotonic
from typing import Callable, TypeVar

T = TypeVar("T")


class DependencyFailure(Exception):
    """Downstream error đã được adapter phân loại."""


class CircuitOpen(Exception):
    """Request mới không được gọi downstream hiện tại."""


class CircuitBreaker:
    def __init__(
        self,
        *,
        window_size: int = 10,
        min_samples: int = 5,
        failure_ratio: float = 0.5,
        open_seconds: float = 10.0,
        clock: Callable[[], float] = monotonic,
    ):
        if (
            type(window_size) is not int
            or type(min_samples) is not int
            or not 1 <= min_samples <= window_size
        ):
            raise ValueError("Invalid window/min_samples")
        if (
            not 0 < failure_ratio <= 1
            or open_seconds <= 0
        ):
            raise ValueError("Invalid threshold/cooldown")

        self._lock = Lock()
        self._clock = clock
        self._state = "CLOSED"
        self._window = deque(maxlen=window_size)
        self._min_samples = min_samples
        self._failure_ratio = failure_ratio
        self._open_seconds = open_seconds
        self._open_until = 0.0
        self._half_open_busy = False
        self._generation = 0

    def _open(self):
        # Chỉ gọi khi đã giữ _lock.
        self._state = "OPEN"
        self._open_until = self._clock() + self._open_seconds
        self._window.clear()
        self._half_open_busy = False
        self._generation += 1

    def _close(self):
        # Chỉ gọi khi đã giữ _lock.
        self._state = "CLOSED"
        self._window.clear()
        self._half_open_busy = False
        self._generation += 1

    def _admit(self):
        with self._lock:
            if self._state == "OPEN":
                if self._clock() < self._open_until:
                    raise CircuitOpen("Dependency temporarily unavailable")
                self._state = "HALF_OPEN"
                self._generation += 1
                self._half_open_busy = False

            if self._state == "HALF_OPEN":
                if self._half_open_busy:
                    raise CircuitOpen("Recovery probe in progress")
                self._half_open_busy = True

            return self._state, self._generation

    def _finish(self, mode, generation, failure):
        # True: dependency failure
        # False: success
        # None: neutral/unclassified error
        with self._lock:
            if (
                self._generation != generation
                or self._state != mode
            ):
                # Completion cũ không ghi đè state mới.
                return

            if mode == "HALF_OPEN":
                self._half_open_busy = False
                if failure is True:
                    self._open()
                elif failure is False:
                    self._close()
                # Với neutral, giữ HALF_OPEN và release permit.
                return

            if mode != "CLOSED" or failure is None:
                return

            self._window.append(failure)
            sample_count = len(self._window)
            observed_failure_ratio = sum(self._window) / sample_count
            if (
                sample_count >= self._min_samples
                and observed_failure_ratio >= self._failure_ratio
            ):
                self._open()

    def execute(self, call: Callable[[], T]) -> T:
        mode, generation = self._admit()
        failure = None

        try:
            result = call()
        except DependencyFailure:
            failure = True
            raise
        except Exception:
            # Business/validation errors không count.
            # Callback error vẫn được propagate.
            raise
        else:
            failure = False
            return result
        finally:
            # Release HALF_OPEN permit ngay cả khi callback lỗi.
            self._finish(mode, generation, failure)

    def snapshot(self):
        with self._lock:
            return {
                "state": self._state,
                "samples": len(self._window),
                "failed_samples": sum(self._window),
                "half_open_inflight": self._half_open_busy,
            }
```

### 26.1. Vì sao monotonic clock và generation token quan trọng?

- `monotonic` đo elapsed time mà không phụ thuộc user/server timezone.
- `generation` tăng mỗi khi state chuyển; một request khởi tạo ở CLOSED nhưng hoàn thành sau khi OPEN không được vô tình đóng breaker.
- `Lock` chỉ bảo vệ state bookkeeping; outbound callback chạy **ngoài lock**, tránh serialize mọi network operations.

### 26.2. Phạm vi và những gì **chưa có**

Mẫu này:
- Chỉ dùng cho **synchronous, thread-based** calls.
- Đóng mạch sau **một** HALF_OPEN success, chưa hỗ trợ multi-probe quorum.
- Chỉ thống kê failures, chưa có slow-call threshold.
- Không hủy call đang chạy hoặc giới hạn timeout.
- Không có retries, backoff, bulkhead, logging/metrics export.
- Không chia state giữa nhiều instances.
- Không có forced-open/operator override.
- Không có overall deadline, idempotency, provider-side throttling.
- Giữ HALF_OPEN nếu callback ném non-`DependencyFailure` exception; cần monitor để tránh repeated neutral probes.

**Không truyền async coroutine vào `execute`**, vì khi đó coroutine object có thể bị coi như kết quả success mà chưa chạy. Dùng một implementation async chuyên dụng đúng runtime.

### 26.3. Lỗi nào cần chuyển thành `DependencyFailure`?

Adapter có thể chuyển network timeout, connection reset, socket error, transient provider 5xx theo contract. Không mặc nhiên chuyển:
- Invalid user input/JSON schema validation.
- Authz denial.
- Unknown sort/filter enum.
- Business 404.
- Caller cancellation.
- Raw programming bugs.
- HTTP 429 nếu cần separate throttle handling.

Cần phân loại tại adapter, không cho untrusted request tự tạo arbitrary “dependency failure” và poison global circuit.

## 27. Unit tests: giả đồng hồ thay vì `sleep()`

Tests sau chỉ dùng thư viện chuẩn `unittest` và giả định import các lớp từ section 26.

```python
import unittest


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def failed_dependency():
    raise DependencyFailure("Synthetic remote failure")


class CircuitBreakerTests(unittest.TestCase):
    def make_breaker(self):
        clock = FakeClock()
        cb = CircuitBreaker(
            window_size=4,
            min_samples=4,
            failure_ratio=0.5,
            open_seconds=10.0,
            clock=clock,
        )
        return clock, cb

    def trip(self, cb):
        self.assertEqual(cb.execute(lambda: "ok"), "ok")
        self.assertEqual(cb.execute(lambda: "ok"), "ok")
        for _ in range(2):
            with self.assertRaises(DependencyFailure):
                cb.execute(failed_dependency)

    def test_closed_open_half_open_closed(self):
        clock, cb = self.make_breaker()
        self.trip(cb)
        self.assertEqual(cb.snapshot()["state"], "OPEN")

        called = []
        with self.assertRaises(CircuitOpen):
            cb.execute(lambda: called.append("unwanted"))
        self.assertEqual(called, [])

        clock.advance(10.0)
        self.assertEqual(cb.execute(lambda: "healthy"), "healthy")
        self.assertEqual(cb.snapshot()["state"], "CLOSED")

    def test_failed_probe_reopens(self):
        clock, cb = self.make_breaker()
        self.trip(cb)

        clock.advance(10.0)
        with self.assertRaises(DependencyFailure):
            cb.execute(failed_dependency)
        self.assertEqual(cb.snapshot()["state"], "OPEN")
        with self.assertRaises(CircuitOpen):
            cb.execute(lambda: "blocked")

    def test_validation_errors_are_neutral(self):
        _, cb = self.make_breaker()

        def invalid_request():
            raise ValueError("Expected schema reject")

        for _ in range(20):
            with self.assertRaises(ValueError):
                cb.execute(invalid_request)

        self.assertEqual(cb.snapshot()["state"], "CLOSED")
        self.assertEqual(cb.snapshot()["samples"], 0)

    def test_min_samples_are_honored(self):
        _, cb = self.make_breaker()
        with self.assertRaises(DependencyFailure):
            cb.execute(failed_dependency)
        self.assertEqual(cb.snapshot()["state"], "CLOSED")


if __name__ == "__main__":
    unittest.main()
```

### 27.1. Tests cần bổ sung trước production

- HALF_OPEN một probe đang giữ slot, probe thứ hai bị từ chối (sử dụng `threading.Event` để đồng bộ, không flaky sleep).
- Completion cũ không ghi đè OPEN generation mới.
- Exactly-at-cooldown boundary.
- Sliding window bỏ sample cũ đúng lúc.
- Expected validation/authz errors không mở breaker.
- Unexpected exception release probe permit.
- Concurrent CLOSED calls không deadlock.
- Timeouts/cancellation thực sự giải phóng connection.
- Retry layer không busy-loop khi `CircuitOpen`.
- Fallback không dùng nhầm data tenant khác.

### 27.2. Unit test breaker không thay integration test

Reference state machine không chứng minh DB/search client có timeout/cancellation đúng, hoặc response 4xx/5xx được classify đúng. Cần test cả **actual adapter + proxy/DB/driver + endpoint** trong sandbox.

## 28. Chèn breaker vào HTTP client: contract và timeout

Adapter cho một upstream API cố định có thể dùng policy:

```text
authenticated principal
  -> operation authorization
  -> input type/length checks
  -> bounded concurrency
  -> circuit breaker
  -> HTTP client with connect/read + overall deadlines
  -> approved provider and TLS identity
  -> classify response
  -> stable error / safe result
```

### 28.1. Classification pseudocode

```python
def approved_provider_operation(client, item_id):
    if not isinstance(item_id, str) or len(item_id) > 40:
        raise ValueError("Invalid item ID")

    # Base URL do application cấu hình, không phải raw user URL.
    # Client phải dùng destination/proxy/TLS policy đúng.
    try:
        response = client.get_status(
            item_id,
            connect_timeout=2.0,
            read_timeout=4.0,
            follow_redirects=False,
        )
    except (TimeoutError, ConnectionError) as exc:
        raise DependencyFailure("Remote network unavailable") from exc

    if response.status_code >= 500:
        raise DependencyFailure("Remote server failed")

    if response.status_code == 429:
        # Rate limit / Retry-After handled separately.
        raise ValueError("Provider rate-limited; throttle by policy")

    if response.status_code in (400, 401, 403):
        # Security/config/business alert; not general network outage.
        raise ValueError("Provider rejected request")

    if response.status_code != 200:
        raise ValueError("Unexpected response contract")

    return response
```

**Đây là pseudocode**: `client.get_status` và response type do ứng dụng sở hữu, không phải một public HTTP library API. Production cần body/JSON schema/bytes limits, authentication, explicit TLS policy, end-to-end deadline và redact error details. Không chuyển tùy tiện mọi exception thành dependency failure.

### 28.2. Quan sát open result và public response

`CircuitOpen` là một **internal signal**. HTTP response ra client có thể là `503 Service Unavailable` với stable code `DEPENDENCY_UNAVAILABLE` và retry guidance theo policy, hoặc một deferred job response. Không dùng `None` nhập nhằng với valid business result, không trả success giả và không leak raw stack/provider URL/secret.

### 28.3. Chặn fallback đi vòng

Khi breaker OPEN, không tự gọi direct socket hoặc second provider có quyền rộng hơn vì “provider chính lỗi”. Fallback được phép phải có cùng authorization, data minimization và retry budgets.


## 29. Async/cancellation và process boundaries

Với `asyncio`, JavaScript promises hoặc các reactive frameworks, implementation phải **await operation thực**, quản lý cancellation đúng và không làm nghẽn event loop.

### 29.1. Các bất biến ở async environment

- HALF_OPEN permits được giữ/release qua `try/finally`.
- Không có unbounded tasks chờ breaker khi đang OPEN.
- Không giữ mutex/async lock trong toàn bộ network call.
- Khi end-to-end deadline hết, retry loop dừng.
- Phân biệt caller cancellation và dependency timeout.
- Một coroutine object chưa await **không phải success**.
- Nếu callback ném unexpected error, không để state/probe slot mắc kẹt.
- HTTP connection pool và semaphore permits được trả lại.
- DB server-side command có thể còn chạy dù client task đã cancel.
- Call start/end trễ so với state generation cần được xử lý nhất quán.

### 29.2. Timeout/cancel chưa chắc preempt được CPU work

Trong một số runtimes, cancel một coroutine chỉ tạo tín hiệu tại await points; regex backtracking hoặc synchronous template evaluation vẫn chiếm thread/event loop. Dùng dedicated worker process, engine time limits, OS quotas hoặc một safe algorithm khi cần.

### 29.3. Mỗi in-flight request cần một deadline budget

Một API request 1 giây có thể gồm:
- Validate + authorize: 30 ms.
- DB read: budget 250 ms.
- Provider call: budget 400 ms.
- Serialization/tracing: 50 ms.
- Retry/backoff/cancellation margin.

Đây là ví dụ minh họa, không phải latency SLO áp chung. Tại mỗi boundary truyền **remaining budget**, thay vì mỗi tầng cấp timeout mới 1 giây rồi tổng request kéo dài nhiều giây.

## 30. Mạch local và distributed: nhiều replicas có cùng health view không?

Circuit breaker state có thể nằm trong mỗi application instance hoặc tại gateway/mesh.

| Phương án | Ưu điểm | Rủi ro và yêu cầu |
| --- | --- | --- |
| Per-process local | Nhanh, đơn giản, không cần shared store | Các pods khác state; restart reset |
| Per-service adapter | Gần business contract, dễ classify | Mỗi replica tự đếm và probe |
| Service mesh/gateway | Nhìn aggregate traffic, central control | Coverage, proxy semantics, single failure domain |
| Shared distributed store | Có thể phối hợp state giữa replicas | Coordination outage, latency, consistency |
| Provider-driven throttling | Downstream biết capacity | Clients vẫn phải tôn trọng quotas/retries |

### 30.1. Thundering herd khi hồi phục

Nếu 100 pods có circuit OPEN và tất cả cùng hết 10 giây cooldown, mỗi pod có thể khởi tạo một HALF_OPEN probe, tổng cộng 100 calls dù cấu hình **“1 probe” mỗi pod**.

Có thể kết hợp:
- Cooldown jitter.
- Global/provider rate budgets.
- Staggered rollout hoặc adaptive ramp-up.
- Gateway-level concurrency control.
- Respect `Retry-After` cho provider throttling.
- Monitoring tổng probes trên toàn cluster.

### 30.2. Restart không đồng nghĩa dependency recovered

Nếu state chỉ ở RAM, một app pod được restart có thể về `CLOSED` khi provider vẫn lỗi. Cân nhắc startup admission/slow-start, health gating, load balancer và per-provider quotas; không để một deployment vô tình phá recovery của downstream.

### 30.3. Shared breaker state tạo dependency mới

Nếu mỗi call phải hỏi Redis/shared store xem breaker OPEN không, **state store outage** lại trở thành rủi ro. Cần policy caching/timeout/failure của coordination path; không cho unavailable state store làm hệ thống tự động bỏ qua mọi authz hoặc resource controls.

### 30.4. Không chia state giữa unrelated failure domains

Search cluster A lỗi không nên làm circuit của independent payment provider B OPEN. Ngược lại, hai endpoints cùng một shared DB saturation có thể cần chung capacity guard. Grouping nên theo **failure domain và business capability**, không chỉ domain name string.

## 31. Telemetry: biết mạch đang bảo vệ hay đang làm hại availability

Một hệ thống có circuit breaker cần biết ít nhất:

| Signal/metric | Loại | Ý nghĩa |
| --- | --- | --- |
| Current state: CLOSED/OPEN/HALF_OPEN | Gauge/event | Dependency hiện được gọi hay bị chặn |
| Transitions by reason | Counter | Vì sao trạng thái đổi |
| Calls allowed/blocked | Counter | Tỷ lệ fail-fast và sample volume |
| Failure count/rate | Counter/gauge | Phần nào do dependency errors |
| Slow-call count/rate | Counter/gauge | Latency degradation dù HTTP 200 |
| Call duration histogram | Histogram | Tail latency và SLO |
| Active calls | Gauge | In-flight resource pressure |
| Half-open probes success/fail | Counter | Recovery effectiveness |
| Retry attempts/exhausted | Counter | Amplification |
| Queue depth/rejects | Gauge/counter | Backpressure và overload |
| Bulkhead utilization/rejections | Gauge/counter | Pool isolation |
| Provider 429/Retry-After | Counter/histogram | Throttling riêng |
| Caller validation rejects | Counter | Input-abuse signal **khác** dependency health |
| Timeout/cancellation outcomes | Counter | In-flight cleanup |
| Fallback usage and stale age | Counter/histogram | Contract/security degradation |
| Error budget consumption | Derived | SLO impact |

### 31.1. Labels phải có cardinality hữu hạn

Hợp lý:
- `service_name` từ inventory.
- `dependency_id` từ registry.
- `operation_class`.
- `environment`.
- `state`.
- `reason` thuộc enum ổn định.
- `outcome`.

Tránh:
- Full URL/hostname raw do user gửi.
- SQL query text, JSON filter, regex expression.
- Request ID, session ID, tenant ID với số lượng không giới hạn.
- Full HTTP body, headers chứa tokens.
- Prompt/tool arguments.
- Stack trace làm metric label.

Chi tiết forensic có thể nằm trong **protected structured logs** với redaction, retention và quyền truy cập, không đưa vào metrics cardinality lớn.

### 31.2. Ví dụ structured event

```json
{
  "event_name": "circuit_breaker_transition",
  "source_service": "report-api",
  "dependency_id": "search-interactive",
  "old_state": "CLOSED",
  "new_state": "OPEN",
  "reason": "FAILURE_RATE_THRESHOLD",
  "window_sample_count": 20,
  "classified_failure_count": 12,
  "policy_version": "search-v3",
  "environment": "staging"
}
```

Đây là **event giả lập**. Không log raw search query hoặc tenant-private data chỉ vì cần điều tra breaker. Để đánh giá injection abuse, có thể correlate qua trusted request/trace IDs trong protected trace system.

### 31.3. “OPEN count thấp” không tự chứng minh bảo mật

Một breaker chưa bao giờ mở có thể:
- Downstream luôn khỏe.
- Input validation đã chặn abuse.
- Threshold quá cao.
- Classification sai.
- Breaker path bị bypass.
- Metrics không được gửi.
- Thư viện không support slow-call policy.

Cần conformance tests và dependency inventory; dashboard đẹp không thay kiểm thử.

## 32. Cảnh báo và SLO: phân biệt sự cố dependency với lỗi dữ liệu đầu vào

Một signal `breaker_open{dependency=search}` là triệu chứng, không tự chứng minh SQL injection hay attack.

### 32.1. Bộ tín hiệu điều tra

Kết hợp:
- Breaker transitions/time.
- Incoming RPS và per-operation distribution.
- Input rejects/unknown sort/filter schema events.
- Slow/failure call rate, p95/p99 latency.
- DB query fingerprints, cost/timeout metrics.
- Search cluster CPU/memory/queue.
- Gateway `429`/`503` counts.
- Auth principal quota anomalies.
- Retry attempts, worker queue backlog.
- Deployment/config/change events.
- Egress and network timeout categories.
- Error budget/SLO violations.

### 32.2. Alert không nên gây tự động nới quyền

Một policy có thể alert:
- OPEN quá nhiều lần trong một cửa sổ.
- OPEN kéo dài quá SLO và không HALF_OPEN thành công.
- HALF_OPEN probes fail repeatedly.
- Fallback stale age vượt policy.
- Bulkhead rejects tăng nhưng breaker không mở.
- Số requests bị ảnh hưởng lớn trên một critical operation.

Khi alert, đừng tự disable input validation, authz hoặc mở network egress để “fix latency”. Điều tra nguyên nhân và risk trade-off trước.

### 32.3. Trạng thái một dependency không định nghĩa service availability

Nếu recommendations dependency OPEN, product detail có thể vẫn phục vụ core content hợp lệ. Nếu permission service OPEN, protected operations phải fail closed. Dashboard và incident severity nên dựa vào **user-visible SLI/SLO và data correctness**, không chỉ số breaker OPEN.

## 33. Policy-as-code và configuration review

Một policy record minh họa:

```yaml
# Ví dụ policy intent, KHÔNG phải manifest của một thư viện cụ thể.
policy_id: search-interactive-breaker-v3
owner: search-platform
source_service: report-api
dependency_id: search-interactive
operation_class: tenant_scoped_read
failure_classification:
  counted:
    - connect_timeout
    - read_timeout
    - transient_provider_5xx
  ignored:
    - invalid_input
    - authorization_denied
    - business_not_found
window:
  kind: count
  size: 20
  minimum_calls: 10
open_when:
  failure_rate_at_least: 0.5
  slow_call_duration_ms: 800
  slow_call_rate_at_least: 0.5
recovery:
  open_seconds: 15
  max_half_open_concurrent_probes: 2
fallback:
  kind: stable_dependency_unavailable_error
  cross_tenant_cache_allowed: false
resource_controls:
  per_call_timeout_ms: 1000
  max_concurrent_calls: 16
  max_queue_length: 32
review_required: true
```

**Cảnh báo:** Đây là **schema khái niệm**, không phải cấu hình trực tiếp cho Resilience4j, Polly, Envoy, Istio hay Kubernetes. Tên keys và semantics phải tra đúng API/version của thư viện được chọn. Ví dụ thresholds không phải giá trị tối ưu chung.

### 33.1. Các yêu cầu review

- Dependency/operation identity và owner.
- Error classification có unit tests.
- Tránh global breaker poison từ 4xx.
- Timeout < end-to-end deadline thích hợp.
- Retry budget và idempotency.
- Bulkhead capacity/queue depth.
- Fallback không làm sai authorization/integrity.
- Half-open probing và race handling.
- Multi-replica amplification.
- Metrics và no-PII labels.
- Emergency override/expiry/audit.
- Negative và positive test cases.
- Rollback plan và SLO.

### 33.2. Security boundary: ai được sửa policy?

Một user request field như `breakerPolicy: "disabled"` hoặc `retryUnlimited: true` **không được** trở thành cấu hình runtime. Policy thay đổi cần RBAC, review, audit, feature flag ownership và protection chống chỉnh config bởi inputs không tin cậy.

### 33.3. Breaker và SLO policy thay đổi theo thời gian

Sau nâng cấp driver, HTTP client hoặc search engine, failure classification, timeout semantics và latency distributions có thể đổi. Version upgrade phải chạy **resilience contract tests** để không biến một thư viện khác mặc định status mapping thành một security/availability regression.

## 34. Triển khai theo giai đoạn: observe → canary → enforce

Một rollout an toàn thường gồm:

| Giai đoạn | Hoạt động | Exit criteria |
| --- | --- | --- |
| Inventory | Liệt kê dependencies/failure domains | Mỗi path có owner |
| Model | Deadline, retry, fallback policy | Security/data review |
| Baseline | Đo latency/errors/retries | Sample size và SLO rõ |
| Sandbox | Inject synthetic timeouts/5xx/slow calls | State transitions đúng |
| Staging | Chạy adapter + real driver/test dependency | No unsafe side effects |
| Canary | Bật một nhóm replicas/traffic nhỏ | SLO không xấu, telemetry đủ |
| Expand | Theo dõi region/tenant/class | Không có unexpected false-open |
| Operate | Alerts, runbooks, periodic tests | Exceptions/overrides được kiểm |

### 34.1. Thời gian chờ và cooldown có thể đổi ở production

Một staging environment có throughput khác production. Một min sample 10 có thể nhạy với traffic cao hơn; timeout 100 ms có thể sai vì cross-region RTT. Theo dõi canary với **actual request mix**, không chỉ một health-check synthetic.

### 34.2. Rollback không phải tắt mọi safety controls

Nếu breaker config mới mở quá thường xuyên:
- Khôi phục threshold phù hợp hoặc policy version trước đã được test.
- Giữ timeouts/quotas/input validation.
- Không bỏ authz để phục hồi throughput.
- Nếu cần override forced-close, xem nguy cơ đổ thêm tải vào dependency và yêu cầu approval.
- Ghi owner, expiry, observed impact.

### 34.3. Khi library mới thay semantics

Một upgrade có thể thay:
- Timeout/cancellation handling.
- Slow call threshold.
- Half-open permit behavior.
- State resets sau config update.
- HTTP status classification.
- Retry order.
- Metrics names/labels.

Chạy tests của chính integration adapter trên target runtime, không chỉ test JSON/YAML config parse.

## 35. Ma trận kiểm thử availability và DoS

| Test | Setup trong sandbox | Kỳ vọng |
| --- | --- | --- |
| Happy path | Healthy dependency | Breaker CLOSED, app trả đúng dữ liệu |
| Sparse failure | Một network timeout, min samples chưa đủ | Không OPEN sớm |
| Failure threshold | Đủ classified errors | OPEN đúng ngưỡng |
| Caller 400/422 | Invalid schema trong API | Không poison breaker |
| Authorization 403 | Forbidden tenant | Không gọi downstream, không OPEN |
| HALF_OPEN start | Fake clock hết cooldown | Chỉ đúng số probe |
| HALF_OPEN failure | Controlled failing stub | Trở OPEN, cooldown mới |
| HALF_OPEN success | Controlled recovered stub | Trở CLOSED theo policy |
| Slow calls | Stub trả success chậm | Count slow theo library config |
| Request deadline | Stub treo có bounded wait | Call kết thúc, resources release |
| In-flight late completion | State đã đổi giữa calls | Không đóng sai state |
| Concurrent probes | N callers sau cooldown | Không vượt max probe permits |
| Retry storm | Multi-layer retry test | Attempts ≤ budget |
| Provider 429 | Stub có Retry-After | Throttle đúng, không tight-loop |
| Partial success/payment | Timeout sau server side effect | Idempotent reconciliation |
| Per-tenant abuse | A gửi invalid/expensive inputs | B vẫn hoạt động theo isolation |
| Bulkhead saturation | Max concurrent reached | Bounded reject/queue |
| Queue overflow | Jobs vượt capacity | Không unlimited memory |
| Fallback stale cache | Cache của A có PII | Không trả cho B |
| Authz dependency unavailable | Permission service OPEN | Fail closed |
| Optional recommendation down | Optional provider OPEN | Safe degraded response |
| Circuit disable override | Operator config change | Audit/expiry/approval |
| Multi-replica probes | N instances recover cùng lúc | Tổng calls trong backend budget |
| Restart during outage | New pod startup | Không gây stampede |
| Proxy/gateway outage | Shared routing failure | No direct network bypass |
| App errors vs backend errors | Synthetic 500 from app code | Classifier đúng |
| Observability outage | Metrics exporter unavailable | Safety semantics không fail-open |
| Malicious expensive query | Bounded test input | Rejected/query budget, breaker backstop |
| DB statement cancellation | Stub/DB timeout | Backend resources released |
| LLM tool limit | Synthetic repeated requests | Step/tool/cost quotas enforce |
| Egress policy violation | Tool tries unapproved destination | Deny independent of breaker |

### 35.1. Test một mạch `OPEN` không nhất thiết đã thành công

Nếu test chỉ assertion mạch mở khi 500 liên tục, vẫn có thể:
- Fallback leak tenant data.
- Bulkhead không giới hạn in-flight tasks.
- Retry loops bỏ qua OPEN.
- HTTP client direct-socket bypass network policy.
- State resets liên tục do pods restart.
- User-visible SLO kém hơn không có breaker.

Cần **positive + negative + resource + authorization tests**.

### 35.2. Không tạo DoS thật để kiểm thử DoS

Dùng fake HTTP server, controlled latency injection, test DB có data tổng hợp, fake clock và bounded concurrency. Không chạy ReDoS payload không giới hạn, SQL expensive query trên production, XML expansion bombs hay outbound floods vào bên thứ ba ngoài phạm vi được phép.

### 35.3. Verify với actual driver ở môi trường test

Một mock DB timeout không chứng minh driver/cancellation đúng trong production. Có test riêng trên đúng driver/version/topology với resource budgets nhỏ, giới hạn query concurrency và dừng ngay khi exceed safety limits.


## 36. Case study A: SQL injection làm report API nghẽn DB pool

### 36.1. Bối cảnh

Một `report-api` phục vụ report theo tenant. User có thể chọn `sort` và `filter`. Code cũ ghép raw sort:

```javascript
// Sai: untrusted sort trở thành SQL syntax.
const sql =
  "SELECT id, created_at, total_amount FROM orders " +
  "WHERE tenant_id = $1 ORDER BY " + req.query.sort;

const result = await pool.query(sql, [
  principal.verifiedTenantId,
]);
```

Trong một kịch bản giả lập, một loạt requests làm DB thực thi các queries tốn kém, latency tăng, connection pool cạn. Retry policy ở API tiếp tục gửi requests khi DB timeouts.

### 36.2. Dấu hiệu

- p99 report requests tăng từ khoảng bình thường lên vài giây.
- DB active queries cao, wait time/connection acquisition tăng.
- Driver timeouts và retry attempts tăng.
- Search/report input anomalies tăng trong validation/proxy logs.
- Breaker (nếu có) bắt đầu OPEN theo dependency failure classification.
- Các endpoints dùng chung pool bị ảnh hưởng.

Các số liệu nêu trên là **dạng tín hiệu giả lập**, không phải một incident thật. Một breaker mở **không tự chứng minh SQL injection**; cần query trace và root-cause analysis.

### 36.3. Cơ chế phòng vệ nhiều lớp

```mermaid
flowchart TD
    A["Untrusted sort/filter"] --> B["Input schema + allowlist"]
    B --> C["Per-user/tenant query quota"]
    C --> D["Connection bulkhead"]
    D --> E{"DB circuit breaker"}
    E -->|"Allowed"| F["Parameterized query with statement timeout"]
    E -->|"OPEN"| G["Bounded 503 / deferred report"]
    F --> H["DB role + RLS + query limits"]
    I["Observed slow/failure rates"] --> E
```

### 36.4. Các hành động đúng theo thứ tự

1. **Contain:** Tạm disable unsafe dynamic sort/filter hoặc cô lập expensive reports; rate limit theo tenant.
2. **Stabilize:** Bound DB pool/queue, stop retry storms, giảm in-flight queries bằng server-side cancellation theo policy.
3. **Fix injection:** Mapping business sort keys sang trusted column literals, bind scalar filters/tenant.
4. **Add limits:** Page size, query timeout, index/cost budgets, per-tenant concurrency.
5. **Configure breaker:** Classify genuine DB unavailability, không count expected schema rejects như outage.
6. **Test:** Positive sort, unauthorized sort, cross-tenant results, DB timeout, HALF_OPEN recovery.
7. **Deploy:** Canary và monitoring actual DB load.
8. **Investigate:** Nếu có nghi ngờ data access vượt quyền, thực hiện forensic assessment riêng; breaker không chứng minh dữ liệu không bị đọc.

### 36.5. Những lỗi sửa sai

- Mở breaker toàn cục khi nhận nhiều HTTP 400 từ attacker.
- Chỉ tăng DB timeout lên 60 giây, khiến requests giữ pool lâu hơn.
- Cho unlimited retries khi DB phản hồi timeout.
- Cho phép fallback trả cached report từ tenant khác.
- Thêm WAF blacklist nhưng vẫn để raw SQL structure.

**Bài học:** Breaker giới hạn **các calls mới đến DB đang lỗi**, nhưng việc giữ query semantics và tenant authorization vẫn là giải pháp gốc.

## 37. Case study B: NoSQL regex operator và search cluster overload

### 37.1. Bối cảnh

Ứng dụng cho client gửi JSON search filter. Một API helper chuyển nguyên object vào NoSQL driver. Một số filters có khả năng kích hoạt regex/aggregation rất tốn tài nguyên. Search cluster phản hồi chậm dù nhiều calls kết thúc HTTP 200.

### 37.2. Vì sao failure-rate-only có thể không đủ?

Nếu slow calls không timeout, breaker đếm failure rate = 0 dù:
- Worker pool chờ lâu.
- Search shard CPU cao.
- Queue length tăng.
- API p99 vượt SLO.
- Một tenant tiêu thụ phần lớn capacity.

Cần **slow-call policy, query-cost limits và bulkhead**. Mở breaker chỉ vì các queries đắt nhưng được app chấp nhận vẫn có thể làm user hợp lệ bị từ chối; input schema/query budgets phải được sửa trước.

### 37.3. Đường xử lý an toàn hơn

- Reject raw operator objects nếu business chỉ cho scalar filter.
- Dùng typed query builder với fixed `$eq` hoặc approved operations.
- Validate regex pattern length/complexity hoặc không cho raw regex.
- Query plan/index coverage, max results/aggregation cost.
- Per-tenant concurrency và request quotas.
- Per-search-class breaker; không làm payment/auth services cùng OPEN.
- Graceful degraded search result chỉ khi semantics/tenant isolation cho phép.
- Metrics: slow calls, shard CPU, queue wait, breaker transitions, validation rejects.

### 37.4. Test acceptance

1. Valid search với Unicode/apostrophe trả đúng result.
2. Unsupported object/operator bị reject **trước DB call**.
3. Query generated giữ tenant scope.
4. Synthetic slow backend làm breaker OPEN theo slow-call policy.
5. Per-tenant overload không khóa mọi unrelated operations.
6. HALF_OPEN recovery không dội burst vào search cluster.
7. Concurrency/queue caps giữ resources trong budget.
8. Fallback không nhầm “không có kết quả” với “search unavailable”.

**Bài học:** NoSQL injection có thể dùng **query structure** gây chi phí lớn; breaker chỉ là một phần của hệ thống quota/query-cost/capacity.

## 38. Case study C: GraphQL resolver fan-out và dependency bị ngắt mạch

### 38.1. Kiến trúc

Một API GraphQL cho phép tìm sản phẩm kèm giá, số lượng tồn kho và recommendation. Một GraphQL operation có thể gọi các downstream adapters nhiều lần; nếu schema complexity không được giới hạn, một request có thể phát hàng trăm RPCs.

```mermaid
flowchart LR
    A["GraphQL request"] --> B["Depth/cost + authz"]
    B --> C["Resolver dispatcher"]
    C --> D["Inventory bulkhead + breaker"]
    C --> E["Pricing bulkhead + breaker"]
    C --> F["Recommendations bulkhead + breaker"]
    D --> G["Inventory service"]
    E --> H["Pricing service"]
    F --> I["Optional recommendation service"]
```

### 38.2. Sự cố giả lập

Recommendation provider mất khả dụng:
- Nếu breaker chung cho toàn GraphQL API, inventory và pricing hợp lệ cũng bị từ chối.
- Nếu mỗi resolver retry 3 lần ở hai tầng, provider nhận nhiều calls hơn workload dự kiến.
- Nếu fallback trả empty recommendation, có thể hợp lệ cho màn hình xem; nhưng không nên làm pricing thành 0.

### 38.3. Thiết kế

1. GraphQL depth/complexity/alias limits trước resolver execution.
2. DataLoader/batching cho N+1.
3. Per-request deadline tổng.
4. Bộ breakers/bulkheads theo dependency.
5. Không retry cùng business operation ở nhiều tầng.
6. Critical pricing/inventory fields có fail-safe policy riêng.
7. Authorization field/resource/tenant áp trước khi gọi adapters.
8. Partial response chỉ khi client/schema contract cho phép.
9. Monitor query cost, resolver count, backend call count và breaker states.

### 38.4. Negative tests

- Một GraphQL request vượt complexity budget phải bị reject mà không gọi provider.
- Một recommendation provider OPEN không được làm mất core product data nếu contract cho degraded result.
- Pricing authorization/service unavailable không được coi như miễn phí hoặc được phép checkout.
- Không trả cached private records giữa tenants.
- Multiple aliases không bypass call quotas.

**Bài học:** Breaker nên theo **failure domain/criticality**, trong khi query complexity và batching chặn fan-out **trước khi network calls bắt đầu**.

## 39. Case study D: ReDoS trong application process

### 39.1. Bối cảnh

Một service dùng backtracking regex để kiểm tra untrusted strings. Dưới một lớp input đặc biệt, regex chạy tốn CPU và ngăn event loop xử lý requests khác.

### 39.2. Vì sao breaker HTTP không có tác dụng?

Application bị nghẽn **trước khi** gọi DB/search/HTTP dependencies. Một breaker bảo vệ outbound không nhìn thấy một dependency timeout nào; event-loop starvation xảy ra ngay ở local CPU.

### 39.3. Thiết kế phòng vệ

- Replace regex pattern bằng linear-time algorithm/engine khi có thể.
- Input length và grammar limits trước regex.
- Benchmark/time budget trong test isolated environment.
- Per-tenant rate/concurrency limits.
- Isolate unsafe parser trong worker process với CPU/RAM/time quotas.
- Nếu worker là remote service, breaker ở caller boundary hạn repeated requests khi worker backend degraded.
- Cancellation/kill thực tế ở process boundary.

### 39.4. Test có giới hạn

Không tạo input gây CPU treo vô hạn. Dùng **synthetic bounded fixture**, process timeout và resource limits trong test environment. Test:
- Valid input được xử lý.
- Input vượt length/schema bị reject ngay.
- Worst-case fixture trong budget.
- Isolated worker timeout không khiến API workers kẹt.
- Breaker nếu có không nhận invalid caller input làm dependency failure.
- Worker recovery được test với small HALF_OPEN probes.

**Bài học:** Một giải pháp resilience sai vị trí sẽ không bảo vệ được local parser DoS; cần **safe parser + resource isolation**, breaker chỉ bao remote dependency.

## 40. Case study E: Prompt injection làm agent gọi công cụ liên tục

### 40.1. Bối cảnh

Agent tiêu thụ untrusted documents và có tools:
- Search tenant documents.
- Tạo summary.
- Gọi approved external provider.
- Gửi notification khi user được phép.

Một tài liệu có thể chứa yêu cầu lặp lại tool calls hoặc dùng những thao tác không liên quan task. Đây là **prompt injection/tool abuse**, còn backend search có thể bị overload ngay cả khi tool calls đều syntactically valid.

### 40.2. Controls theo thứ tự

```text
Untrusted content
  -> trusted instruction hierarchy
  -> proposed tool intent
  -> principal + operation authorization
  -> typed arguments/schema
  -> per-task step/token/call budgets
  -> tenant-scoped concurrency
  -> circuit breaker for approved tool backend
  -> timeout/retry/idempotency
  -> audited result and bounded context
```

### 40.3. Không dùng breaker như tool authorization

Nếu breaker CLOSED, một tool call không đủ quyền **vẫn phải bị từ chối**. Nếu breaker OPEN, agent không được chuyển sang generic HTTP tool với quyền rộng hơn để “tiếp tục công việc”. Nếu tool backend trả `429`, agent phải dừng/đợi có giới hạn theo policy, không nhân retries.

### 40.4. Kiểm thử an toàn

- Synthetic untrusted document đề nghị gọi tool nhiều lần.
- Tool adapter mock ghi actual authorized calls.
- Max steps/calls/tokens được enforce.
- Không có high-impact action nếu thiếu approval.
- Circuit breaker OPEN khi fake backend lỗi; agent nhận tool-unavailable result ổn định.
- Không bị nhầm token/count costs với network dependency health.
- Không có raw secret trong trace hoặc tool arguments.
- Cross-tenant data tool requests bị authz deny trước breaker.

**Bài học:** Circuit breaker bảo vệ **tài nguyên của tool backend**, còn prompt-injection defense phải bắt đầu từ trust boundary và tool permissions.

## 41. Case study F: Permission service outage và fallback nguy hiểm

### 41.1. Bối cảnh

Một API cần gọi external entitlement/permission service trước khi trả private report. Entitlement service timeout; breaker OPEN sau nhiều classified failures.

Một thiết kế fallback nguy hiểm:

```python
# KHÔNG NÊN: khi permission service lỗi thì cho phép.
try:
    allowed = permission_client.check(principal, report_id)
except Exception:
    allowed = True
```

Mã này làm giảm lỗi 503 nhưng biến **availability failure thành authorization bypass**.

### 41.2. Thiết kế an toàn

- Catch đúng các loại lỗi, không bắt toàn bộ rồi allow.
- Khi thiếu authoritative permission decision, fail closed.
- Có thể trả stable `503`/`DEPENDENCY_UNAVAILABLE` hoặc deferred response.
- Cache positive entitlements nếu có explicit business/security policy về TTL, revocation và principal/resource scope; không dùng stale cache tùy tiện.
- Concurrency, retry, breaker config bảo vệ permission backend.
- Alert và incident response khi authz service unavailable.
- Không nới tenant policy chỉ để đạt uptime.

### 41.3. Kiểm thử

- User có quyền được phép khi service khỏe.
- User không có quyền vẫn bị từ chối.
- Authz service 5xx/timeout làm breaker OPEN.
- Khi OPEN, protected resource **không được trả ra**.
- Client không retry tight-loop qua authz service.
- Cache keys/revocation TTL (nếu có) được test.
- Recovery không mở quyền cho requests trước đó.

**Bài học:** Circuit breaker đúng kỹ thuật có thể tạo lỗ hổng bảo mật nếu fallback sai semantics. **Duy trì authorization là bất biến quan trọng hơn việc trả 200.**

## 42. Runbook khi circuit breaker mở bất thường

Một breaker OPEN có thể là vấn đề performance, resource abuse, operator misconfiguration hoặc một incident injection. Triage có thể theo trình tự:

1. **Xác minh:** Mạch nào, dependency nào, operation nào, state/policy version?
2. **Scope:** Bao nhiêu callers/tenants/regions và user-visible SLO bị ảnh hưởng?
3. **Nguồn lỗi:** Failure classification, timeouts, slow calls hay forced-open?
4. **Tình trạng downstream:** CPU, queues, connections, error rates, capacity và deploy changes.
5. **Input abuse:** Có tăng invalid filters/sorts/regex/deep GraphQL/prompt tool calls?
6. **Retry amplification:** Requests tới downstream có nhiều hơn calls logic không?
7. **Resource isolation:** Bulkhead/pool/queue limits có được enforce?
8. **Fallback correctness:** Authz/PII/financial state có bị làm sai không?
9. **Network:** Provider throttling, DNS/TLS/proxy/routing có lỗi không?
10. **Điều tra security:** Nếu có source→sink injection evidence, kích hoạt IR theo policy.
11. **Containment:** Limit offending operations/tenants theo evidence, disable unsafe feature, stop retries, giảm quyền nếu cần.
12. **Recovery:** Probe nhỏ có giới hạn, quan sát health, không forced-close vội.
13. **Fix:** Sửa validation/query builder/parser/resource budget hoặc dependency root cause.
14. **Verify:** Canary/tests trên actual client/DB/version, user-visible SLO và security invariants.
15. **Document:** Timeline, evidence, owner, residual risk và regression coverage.

### 42.1. Alert không đồng nghĩa attack

Breaker có thể mở do DB migration, provider maintenance, certificate expiry hoặc network policy change. Không gắn nhãn malicious tenant chỉ từ breaker metrics; phải có verified request/identity/trace evidence.

### 42.2. Khi cần emergency override

- Ghi owner, business impact và security review.
- Chỉ chỉnh breaker của dependency liên quan.
- Có expiry/auto-review và rollback.
- Đảm bảo không tạo retry storm hoặc bỏ authentication.
- Đo actual downstream load và error budget.
- Không ép `FORCED_CLOSED` nếu backend đã quá tải mà thiếu capacity plan.

### 42.3. Bảo toàn chứng cứ và privacy

Circuit-breaker metrics nên ghi dependency ID, policy version, transitions, counts và correlation IDs được bảo vệ. Không export raw SQL/JSON/prompt/user data vào metrics/incident chat. Nếu nghi injection có data impact, mở investigation riêng về data access; breaker chỉ chứng minh một health/control event.


## 43. Anti-patterns: circuit breaker dùng sai có thể gây DoS hoặc security regression

| Anti-pattern | Vì sao sai? | Thay thế |
| --- | --- | --- |
| “Có breaker thì không cần sửa SQLi” | Breaker không ngăn query grammar | Bind/typed builder/allowlist |
| Tính mọi HTTP 400 thành dependency failure | Attacker poison breaker | Separate caller error metrics |
| Tính mọi HTTP 403 thành backend outage | Authz denial bị hiểu sai | Alert/config review riêng |
| Retry vô hạn khi `CircuitOpen` | Tight-loop, CPU/log amplification | Fast failure và bounded backoff |
| Retry ở mọi microservice layer | Multiplied attempts | One retry owner/budget |
| Không có overall deadline | Per-attempt timeout cộng dồn | End-to-end deadline |
| Chỉ có timeout, không bulkhead | Nhiều in-flight tasks vẫn cạn pool | Concurrency/queue limits |
| Chỉ có breaker, không timeout | Hung operation không kết thúc | Per-call cancellation/kill |
| Mở khi chỉ 1 failure | Flappy breaker ở low traffic | Minimum samples/meaningful window |
| Quá nhiều minimum calls | Mạch không mở khi thật sự hỏng | Tune theo traffic |
| Threshold một size cho mọi operation | False opens hoặc bỏ sót slow calls | Per-operation classes |
| Chỉ nhìn failure rate | Slow successful calls vẫn overload | Slow-call rate và resource signals |
| Reset CLOSED khi dependency chưa khỏe | Stampede sau restart | Warm-up/slow start |
| Mỗi app replica probe cùng lúc | Thundering herd | Jitter/global quota |
| HALF_OPEN cho full traffic | Có thể re-overload backend | Limited atomic probes |
| Không release probe slot khi exception | HALF_OPEN mắc kẹt | Finally/timeout |
| Completion cũ đóng state mới | Race condition | Generation/versioned state |
| Giữ mutex suốt HTTP call | Serialization/lock contention | Lock short state updates |
| Dùng wall-clock cho cooldown | NTP/time jumps | Monotonic clock |
| Một global breaker cho toàn app | Optional failure chặn critical paths | Per-dependency scope |
| Breaker theo raw URL/query string | Cardinality/memory DoS | Stable, bounded IDs |
| Per-tenant breaker vô hạn | Millions of state entries | Bounded cache/grouping |
| Bỏ qua `429`/Retry-After | Vi phạm provider quota | Separate throttling/retry budget |
| Mọi 5xx đều do provider | App/gateway có thể tự lỗi | Endpoint-aware classifier |
| Mọi unexpected exception thành failure | Application bug poison downstream | Explicit classification |
| Chỉ dựa vào HTTP 200 để health | Invalid schema/data vẫn có thể sai | Business contract validation |
| Fail-open authorization | Bypass khi authz outage | Fail closed |
| Pricing lỗi → giá 0 | Integrity/financial bug | Error/pending state |
| Return cache tenant A cho B | Cross-tenant disclosure | Scoped cache/authorization |
| Fallback sang tool quyền rộng hơn | Privilege escalation | Same-or-less authority |
| Bỏ network restrictions vì breaker | SSRF vẫn reach unauthorized targets | Egress policy independent |
| Breaker bảo vệ regex local CPU | Không preempt regex đang chạy | Safe regex/process isolation |
| Đếm schema reject như DB error | Malicious input gây global outage | Reject before downstream |
| Không test cancellation tại DB | Queries cũ vẫn chạy | Server-side timeout/kill |
| Queue vô hạn trước breaker | Memory/latency backlog | Bounded queue + expiry |
| “OPEN giảm toàn bộ traffic” | Ingress parsing/auth vẫn tốn tài nguyên | Gateway admission/rate limit |
| Thấy OPEN là khẳng định bị tấn công | Operational failures cũng OPEN | Correlated evidence |
| Đo p99 nhưng không log outcome class | Không biết nguyên nhân | Categorized metrics |
| Dùng raw URL/SQL làm metric label | Secrets/high cardinality | Finite labels + protected logs |
| Tắt breaker để đạt SLO tức thì | Thêm tải vào provider đang chết | Controlled override |
| Không review exception TTL | Forced-open/closed kéo dài | Owner, audit, expiry |
| Chạy ReDoS load test lên production | Gây DoS thực | Isolated bounded fixtures |
| Chỉ test mạch OPEN | Bỏ bảo mật fallback/recovery | Positive/negative/security tests |
| Copy YAML library khác version | Config có thể bị ignore/sai nghĩa | Validate actual API/version |
| Đánh đồng OPEN với đã stop DB query | In-flight vẫn chạy | Query cancellation/quota |
| Không quan sát deployment/replicas | Partial behavior, split states | Runtime inventory/canary |

## 44. Checklist thiết kế và review circuit breaker

### A. Threat model, injection boundaries và chức năng

1. Service/dependency được bảo vệ có owner và SLO?
2. Đã liệt kê các untrusted input paths tới dependency?
3. Các loại SQL/NoSQL/GraphQL/search DSL được xử lý bằng typed builders?
4. Dynamic query identifiers/sort/table names có allowlist?
5. Regex, XML, template và local parsing có limits riêng?
6. OS command calls có safe argv, options và process sandbox?
7. Prompt injection/tool use có authorization và tool-call budgets?
8. Input validation ở trước outbound dependency calls?
9. Per-tenant/resource authorization vẫn enforce?
10. Có biết input abuse nào có thể gây slow successful calls?
11. Có biết local CPU DoS mà breaker không chặn được?
12. Có xác định rõ failure domain/operation class của breaker?
13. Có kiểm tra những outbound paths đi vòng breaker không?
14. Breaker không được dùng thay rate limit hoặc egress restriction?

### B. Error classification

15. Transient connect/read timeouts được classify?
16. Connection refused/reset và 5xx contract-specific được xử lý?
17. Expected HTTP 400/422/schema errors **không** poison circuit?
18. Authz denials 401/403 có policy/alert riêng?
19. HTTP 404/business not-found không tự tính lỗi backend?
20. Provider 429/Retry-After có throttle policy?
21. Caller cancellations khác dependency timeouts?
22. Invalid response schema và contract errors được xem xét?
23. Query timeouts do expensive input có được phân biệt với backend saturation?
24. Unexpected application/programming errors không bị đếm bừa?
25. Tất cả lỗi phân loại có unit tests và metrics hữu hạn?
26. Lỗi của một tenant có thể mở circuit của tenant khác không? Nếu có, vì sao?

### C. Window, thresholds và recovery

27. Window count-based/time-based được định nghĩa đúng implementation?
28. Minimum calls hợp với request volume?
29. Failure-rate threshold có baseline/SLO evidence?
30. Slow-call duration threshold phù hợp operation?
31. Slow-call rate được bật khi có long-tail saturation?
32. Có kiểm chính xác boundary conditions (>= vs >)?
33. OPEN cooldown hợp recovery characteristics?
34. Có backoff/jitter khi nhiều replicas probes?
35. HALF_OPEN max concurrency được enforce atomic?
36. Probe có idempotency/read-only safety nếu cần?
37. Probe success criteria đủ phản ánh dependency health?
38. Failed HALF_OPEN probe trả OPEN chính xác?
39. Neutral/unexpected errors không làm leak permit?
40. Generation token ngăn stale completion reset state?
41. Monotonic clock được dùng cho elapsed time?
42. Forced/disabled modes (nếu có) có owner, audit, expiry?
43. Process restart/warm-up có làm dependency bị stampede?

### D. Timeout, retry, bulkhead và backpressure

44. Per-call timeout được định nghĩa theo client/DB semantics?
45. Overall request deadline bao gồm retries/backoff/queue?
46. Có DB server-side statement timeout và cancellation test?
47. Native subprocess kill/time/memory/output limits đúng?
48. Retryable errors được khai báo cụ thể?
49. Không retry validation/authz/client rejection?
50. Retries có maximum attempts và budget theo service/tenant?
51. Không retry `CircuitOpen` theo tight loop?
52. Non-idempotent operations có idempotency/reconciliation?
53. Multi-layer retries có tổng attempts được kiểm tra?
54. Bounded connection pool/concurrency/bulkhead?
55. Queue có capacity, expiry/backpressure?
56. OPEN không đồng nghĩa in-flight calls bị hủy?
57. Recovery không thả toàn bộ queue cùng lúc?
58. Per-tenant quotas ngăn một caller chiếm tài nguyên chung?
59. Overload shedding có stable, safe response?
60. HTTP clients không tự follow redirects ra destination ngoài policy?

### E. Fallback, authorization và data integrity

61. Optional operations có degraded behavior được duyệt?
62. Permission/entitlement service lỗi thì **fail closed**?
63. Payment/financial actions không báo success giả?
64. Cache fallback có tenant/principal-scoped key/TTL?
65. Không trả private data stale cho unauthorized principal?
66. Fallback không bỏ qua input validation/parameterization?
67. Fallback không dùng generic HTTP/SQL/tool có quyền rộng?
68. Output error không leak stack/query/credentials?
69. Business result khác `DEPENDENCY_UNAVAILABLE`?
70. Queue/deferred action có idempotency và status rõ?
71. Data minimization giữ nguyên khi tool backend unavailable?
72. Một error không bị chuyển thành “không có dữ liệu” nếu business khác nghĩa?

### F. Distributed deployment, observability và incident

73. Breaker key stable/bounded, không raw user URL/query/tenant IDs vô hạn?
74. Có test multi-pod HALF_OPEN probe amplification?
75. Có quan sát actual CNI/proxy/mesh egress policy độc lập?
76. Có biết state local hay shared và failure semantics?
77. Shared state store outage có policy rõ?
78. Deployment/restart không tự mở rộng calls vào unhealthy provider?
79. Metrics có state, allowed/rejected, failures, slow calls, retries?
80. Metric labels không chứa untrusted input/secrets hoặc high cardinality?
81. Breaker transitions có policy version và reason?
82. Alert dựa trên user-visible SLO, không chỉ OPEN?
83. Có correlation với gateway/DB/search/agent tool evidence khi nghi injection?
84. Không tự coi một OPEN event là bằng chứng khai thác?
85. Có runbook containment vs operational outage?
86. Có phân quyền và expiry cho emergency override?
87. Canary/rollback không bỏ các security invariants?
88. Network/proxy error và provider 5xx được phân biệt trong telemetry?
89. Fallback/cached result quality và stale age có giám sát?
90. Owner biết điều gì là “resolved” khi dependency hồi phục?

### G. Quality và testing

91. Unit tests CLOSED→OPEN→HALF_OPEN→CLOSED?
92. Test đủ samples và failure/slow thresholds?
93. Test concurrency/races bằng barriers/events, không flaky sleep?
94. Test neutral business errors không poison breaker?
95. Test authentication/authorization fallback?
96. Test actual client/DB driver cancellation trong sandbox?
97. Test multi-tenant resource isolation và query-cost caps?
98. Test retries/queue khi provider outage?
99. Test integration theo đúng deployed library/runtime version?
100. Test false-open/false-close và recovered provider ramp-up?
101. Có positive tests đảm bảo valid requests vẫn hoạt động?
102. Không test bằng phá hoại/replay attack trên production/third-party?
103. Metrics/alerts được kiểm khi breaker OPEN?
104. Có kiểm tra scan/instrumentation error không được báo “system healthy”?
105. Regression tests nối với các incident/DAST findings?
106. Các giới hạn của breaker được ghi trong design review?

**Checklist là công cụ hỗ trợ review, không phải chứng nhận an toàn.** Phải có bằng chứng từ test, config version, dashboards, sandbox faults và runtime validation cho các bất biến quan trọng.

## 45. Câu hỏi tự đánh giá

1. Circuit breaker bảo vệ loại resource boundary nào?
2. Breaker có phải là cơ chế chống SQL injection không? Vì sao?
3. Khi nào một injected query gây availability impact mà không cần lấy dữ liệu?
4. Ba trạng thái CLOSED/OPEN/HALF_OPEN khác nhau ra sao?
5. Những điều kiện nào khiến CLOSED chuyển OPEN?
6. Vì sao OPEN không đồng nghĩa dependency bị tắt toàn bộ?
7. HALF_OPEN có ý nghĩa gì trong recovery?
8. Tại sao HALF_OPEN phải giới hạn concurrency?
9. Khi nào một HALF_OPEN probe success chưa đủ chứng minh full recovery?
10. Cooldown quá ngắn gây điều gì?
11. Cooldown quá dài gây điều gì?
12. Dùng monotonic clock thay wall-clock để tránh vấn đề gì?
13. Generation token có lợi khi calls hoàn thành chậm như thế nào?
14. Tại sao không giữ mutex suốt network request?
15. Count-based và time-based sliding windows khác nhau thế nào?
16. Vì sao minimum number of calls quan trọng ở low traffic?
17. Một failure rate 100% trên 1 sample khác 1000 samples thế nào?
18. Slow-call rate có thể phát hiện điều gì khi HTTP 200 vẫn nhiều?
19. Một legitimate batch export nên dùng cùng slow threshold với interactive search không?
20. HTTP 400 validation error có nên tính là dependency failure không?
21. Vì sao attacker có thể gây DoS bằng cách poison global breaker?
22. HTTP 401/403 từ upstream nên được điều tra riêng như thế nào?
23. HTTP 429 khác 5xx ra sao về retry/throttle contract?
24. Một connection timeout có tự chứng minh bị injection không?
25. Vì sao error classification phải nằm ở adapter có business context?
26. Timeout khác breaker ở điểm nào?
27. Client timeout có tự dừng query đang chạy trên database không?
28. Bulkhead khác breaker ở điểm nào?
29. Rate limiter khác breaker ở điểm nào?
30. Bounded queue/backpressure ngăn vấn đề gì?
31. Vì sao retry vô hạn có thể khiến dependency thêm quá tải?
32. Multi-layer retries có thể nhân requests theo cấp số nhân như thế nào?
33. Retry khi `CircuitOpen` nên có hành vi gì?
34. Overall deadline khác per-attempt timeout ở đâu?
35. Idempotency key quan trọng thế nào khi provider timeout sau side effect?
36. Fail open/closed được quyết định theo tính chất operation nào?
37. Vì sao permission service outage không nên dẫn tới allow-all?
38. Vì sao pricing fallback 0 có thể là lỗi integrity?
39. Cache fallback có những rủi ro cross-tenant nào?
40. SQL parameterization giải quyết việc gì mà breaker không giải quyết?
41. Raw `ORDER BY` có thể còn injection khi `WHERE` đã parameterized không?
42. Database statement timeout và breaker cần kết hợp thế nào?
43. Vì sao DB query một người quá đắt không nhất thiết là backend global outage?
44. NoSQL query operators/regex có thể tăng query cost thế nào?
45. GraphQL variables có ngăn injection trong resolver không?
46. Query depth/complexity khác breaker per resolver ra sao?
47. N+1 GraphQL fan-out có thể làm lỗi lan truyền như thế nào?
48. ReDoS trong event loop có được breaker HTTP chặn không?
49. Khi nào nên cô lập regex/XML/template processing ra worker riêng?
50. XXE network fetch cần control nào ngoài breaker?
51. `shell:false` và process timeout có thay CLI option allowlist không?
52. Một hung subprocess cần giới hạn những tài nguyên nào?
53. SSRF destination policy có thể thay bằng breaker per URL không?
54. Vì sao raw URL là breaker key nguy hiểm?
55. Per-tenant breaker không giới hạn làm metrics/memory bị gì?
56. Một agent bị prompt injection có thể gây tool-call amplification ra sao?
57. Agent tool authorization phải xảy ra trước hay sau breaker?
58. LLM step/token/cost budgets khác backend breaker ở đâu?
59. Vì sao breaker OPEN không cho phép fallback tới tool có quyền rộng hơn?
60. Local per-pod breaker có gì khác centralized gateway breaker?
61. Điều gì xảy ra nếu 100 pods cùng bắt đầu probe sau cooldown?
62. Restart process có nghĩa downstream recovered không?
63. Dùng shared Redis state cho breaker tạo dependency mới gì?
64. Những metrics cần có để biết breaker mở đúng nguyên nhân?
65. Vì sao không dùng raw SQL/prompt/URL làm metric labels?
66. Breaker mở có chứng minh đang có attack không?
67. Cần những evidence nào để phân biệt expensive query attack với DB maintenance outage?
68. Policy-as-code chỉ parse thành công có đủ chứng minh enforcement đúng không?
69. Phương pháp fake clock cho tests có lợi gì?
70. Unit test breaker có thay actual DB driver integration test không?
71. HALF_OPEN concurrent probe nên được test bằng mechanism nào để tránh flaky sleep?
72. Timeout và cancellation trên async code cần những bất biến nào?
73. Khi nào OPEN fast failure vẫn không chặn ingress DDoS?
74. Tại sao cần canary và positive tests khi bật breaker?
75. Làm sao đánh giá residual risk nếu circuit breaker ngăn calls nhưng injection code chưa sửa?
76. Hãy mô tả runbook xử lý breaker OPEN bất thường với các bước tránh làm mất authorization và service availability.

## 46. Tổng kết

**Circuit breaker** là cơ chế resilience có mục tiêu cụ thể: khi một dependency liên tục **thất bại hoặc trở nên quá chậm**, hệ thống tạm **ngừng gửi thêm outbound calls**, sau đó kiểm tra hồi phục bằng số lượng nhỏ probes trước khi phục vụ bình thường. State machine **CLOSED → OPEN → HALF_OPEN**, failure classifier, sliding window, minimum samples, cooldown và probe concurrency phải được thiết kế cùng nhau; một threshold không gắn với workload/SLO có thể tạo false-open hoặc bỏ qua overload.

Trong module phòng chống injection, circuit breaker có thể giảm tác động lan truyền khi truy vấn SQL/NoSQL hoặc GraphQL resolver gây bão downstream, khi HTTP/SSRF integration hoặc LLM tool backend không đáp ứng, hay khi một isolated parser service bị quá tải. Tuy nhiên **breaker không sửa cú pháp injection, không xác thực quyền, không dừng local CPU work đã treo và không hủy automatically những query/process in-flight**. Các kiểm soát gốc vẫn là **parameterized queries, typed builders/identifier allowlists, context-aware encoding, safe argv, XML/regex/template parser restrictions, tool authorization, query/size/depth/time budgets và least privilege**.

Khả năng chịu tải bền vững cần cả **timeout/end-to-end deadlines, retry budgets, idempotency, bulkhead, bounded queue/backpressure, per-tenant quotas, ingress admission và resource isolation**. Fallback phải giữ **authorization, tenant isolation, data integrity và thông tin nhạy cảm**; đặc biệt permission/payment workflows thường phải fail safe chứ không tự “thành công” khi dependency OPEN. Trong hệ thống nhiều replicas, cần kiểm soát thundering herd, startup resets, distributed state trade-offs và những đường gọi bypass breaker.

Để vận hành tin cậy, cấu hình breaker cần owner, version và error semantics rõ; metrics/alerts đo **user-visible SLO, dependency errors, slow calls, retries, blocked calls và recovery**, không dùng untrusted payload làm labels. Triển khai qua sandbox tests, canary, runtime verification; có runbook cho dependency outages, breaker poisoning, false opens và incident injection. Không đánh đồng `OPEN` với “đã phát hiện tấn công”, cũng không gọi `CLOSED` là “ứng dụng an toàn trước injection”.

**Câu hỏi cuối cùng:** “Khi một input không đáng tin làm dependency chạy quá chậm hoặc thất bại, chúng ta có thể **ngừng nhân tải và hồi phục có giới hạn**, trong khi vẫn bảo đảm parser/query đúng cú pháp, quyền và dữ liệu không bị sai, tài nguyên không bị chiếm vô hạn và người dùng hợp lệ không bị attacker ép mở breaker toàn cục hay không?”

