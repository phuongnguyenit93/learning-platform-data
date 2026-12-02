# Rate limiting: kiểm soát tần suất và chi phí yêu cầu để hạn chế DoS trong phòng chống injection

## 1. Rate limiting là gì?

**Rate limiting** là cơ chế đặt giới hạn về **số lượng yêu cầu hoặc đơn vị công việc** mà một chủ thể được phép thực hiện trong một khoảng thời gian. Chủ thể có thể là người dùng, API key, tenant, IP đã được xác định qua proxy đáng tin, endpoint, loại thao tác hoặc một tài nguyên cụ thể.

Ví dụ, dịch vụ báo cáo có thể cho phép một tài khoản thực hiện tối đa một số lượt xuất PDF theo phút, đồng thời giới hạn số export **đang chạy đồng thời**. Nếu vượt ngân sách, hệ thống có thể trả phản hồi có kiểm soát, trì hoãn có giới hạn, hoặc xếp vào hàng đợi phù hợp với sản phẩm.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, rate limiting có vai trò đặc biệt vì kẻ tấn công có thể lặp lại các đầu vào khai thác SQL/NoSQL, OS command, LDAP, XPath, template, XSS hoặc prompt injection để dò hành vi, gây quá tải hoặc khuếch đại tác động. Tuy nhiên, phải giữ nguyên tắc:

> **Rate limiting là lớp phòng vệ chống lạm dụng và suy giảm tài nguyên; nó không sửa cơ chế injection.** Một yêu cầu độc hại duy nhất vẫn có thể nguy hiểm nếu sink diễn giải input thành lệnh hoặc cú pháp.

Ví dụ code chưa an toàn:

~~~python
# Vẫn có SQL injection dù chỉ cho 1 request/phút.
query = "SELECT * FROM invoices WHERE id = '" + user_id + "'"
cursor.execute(query)
~~~

Bản sửa cốt lõi vẫn là binding giá trị và authorization:

~~~python
cursor.execute(
    "SELECT * FROM invoices WHERE id = %s AND tenant_id = %s",
    (invoice_id, actor.tenant_id),
)
~~~

Rate limiting được triển khai **bên cạnh** cách gọi API an toàn để giảm brute force, scanning, repeated high-cost queries và resource exhaustion.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **rate limit**, quota, concurrency limit, timeout, body-size limit và admission control.
2. Giải thích các thuật toán fixed window, sliding window log/counter, token bucket, leaky bucket và GCRA.
3. Chọn khóa giới hạn theo actor/API key/tenant/IP/endpoint, tránh việc kẻ tấn công chọn khóa.
4. Thiết kế limits theo chi phí thực tế của SQL queries, regex, GraphQL, exports, uploads, LLM và background workers.
5. Hiểu race conditions, atomic counters, clock handling và vấn đề triển khai distributed.
6. Thiết kế HTTP 429/`Retry-After` và client retry/backoff theo contract.
7. Tránh bypass qua proxy headers, multiple instances, caching, retries, batching và credentials thay đổi.
8. Chọn fail-open/fail-closed theo mức rủi ro và khả năng sẵn sàng.
9. Viết unit/integration/load tests cho burst, boundaries, concurrency và no-side-effects.
10. Đo tác động với metrics, tránh vô tình chặn người dùng hợp lệ sau NAT hoặc trong môi trường multi-tenant.

### 1.2. Phạm vi bài

Chương **“Performance và DoS”**, chủ đề **“Rate limiting”**. Nội dung tập trung vào **thiết kế, triển khai, kiểm thử, vận hành và ứng dụng rate limiting tại các injection-prone operations**. Phòng vệ theo sink vẫn cần parameterization, output encoding, typed validators, authorization, least privilege, query complexity guards và sandbox phù hợp.

## 2. Vì sao injection và DoS có liên quan?

Một lỗ hổng injection có thể tạo hậu quả khác nhau tùy interpreter. Không phải lỗi nào cũng dẫn tới thực thi mã từ xa; một số trường hợp dẫn tới **truy vấn nặng, kết quả quá lớn, vòng lặp tốn CPU hoặc hàng đợi bị chiếm dụng**.

| Ngữ cảnh | Đường lạm dụng | Đặc điểm tài nguyên |
| --- | --- | --- |
| SQL/NoSQL search | Gửi nhiều queries hoặc điều kiện đắt | DB CPU, I/O, locks, connection pool |
| Regex/ReDoS | Pattern/input có thời gian xử lý khó lường | CPU, thread/event loop, latency |
| GraphQL | Nested fields, aliases, batching | Resolver calls, downstream DB/N+1 |
| Template/expression | Biểu thức nặng hoặc template compile lặp | CPU, memory, resource access |
| OS command | Gọi converter/process nhiều lần | Process slots, memory, FS, egress |
| Upload/archives | Nhiều file, giải nén hoặc parse quá lớn | Storage, disk, CPU, decompression ratio |
| Login/reset | Brute force, account enumeration, email flooding | Auth store, messages, external send |
| RAG/LLM tools | Long prompts, repeated tool calls | Tokens, GPU/API spend, backend requests |
| Webhook | Retry/flood event ingress | Queue depth, worker slots, DB writes |
| HTML/PDF export | Render tài liệu phức tạp liên tục | Worker CPU, memory, artifact storage |

### 2.1. Giảm tần suất khác với giới hạn công việc

Một limit 10 requests/giây có thể không hiệu quả nếu mỗi request chạy query mất 30 giây và chiếm một connection. Cần thêm **query timeout, complexity budget, concurrency limit và capacity controls**.

### 2.2. Một request duy nhất vẫn có thể gây thiệt hại

Nếu người dùng được phép gọi command không an toàn một lần, rate limiting không giúp ngăn lần gọi đó. Do vậy khi triage một injection report, đừng xem “endpoint đã có limiter” là bằng chứng root cause đã được sửa.

### 2.3. Availability là thuộc tính hệ thống

Ngay cả khi từng request đúng business schema, lưu lượng tổng có thể làm quá tải shared DB hoặc gây starvation cho tenants khác. Rate limiting cần xem **fairness, blast radius và khả năng phục hồi**, không chỉ chặn bad input.

## 3. Phân biệt năm loại giới hạn quan trọng

| Cơ chế | Câu hỏi | Ví dụ | Không bảo vệ điều gì? |
| --- | --- | --- | --- |
| Rate limit | Bao nhiêu request/đơn vị thời gian? | 60 calls/phút | Một request quá đắt |
| Quota | Tổng mức sử dụng trong kỳ? | 1.000 exports/ngày | Burst tức thời nếu thiếu burst limit |
| Concurrency limit | Có bao nhiêu công việc cùng lúc? | 4 exports đang chạy/tenant | Nhiều request nhanh nhưng ngắn |
| Cost/complexity budget | Một request cần bao nhiêu “đơn vị”? | Query cost ≤ 200 | Tổng lưu lượng nếu không có global budget |
| Timeout/resource limit | Một việc được dùng bao lâu/bao nhiêu? | 10s/query, 64MB/body | Fairness giữa nhiều người dùng |

**Thực tế nên kết hợp nhiều giới hạn:** per-tenant rate + per-actor burst + per-operation cost + DB concurrency + timeout + server-wide protection.

### 3.1. Admission control

Admission control quyết định có nhận một công việc **ngay lúc này** hay không dựa trên token/quota/concurrency/load. Quyết định thường xảy ra **trước khi cấp các tài nguyên đắt** như DB connection, file parser hoặc worker process.

### 3.2. Backpressure

Backpressure giúp upstream biết downstream đã bận, ví dụ trả 429/503 theo contract, giảm đọc thêm data, giới hạn queue depth hoặc điều chỉnh consumer concurrency. Một queue không giới hạn chỉ **dời điểm nghẽn**, không xóa overload.

### 3.3. Quota theo kỳ dài

Quota ngày/tháng có ích cho fair use hoặc quản lý chi phí. Nó cần chính sách tính kỳ, múi giờ/billing cycle, reset, retries, refunds khi tác vụ fail và sự nhất quán trong multi-region. Quota không thay burst control.

## 4. Threat model: ai có thể chiếm tài nguyên nào?

Trước khi chọn “100 requests/minute”, hãy trả lời:

1. **Nguồn:** anonymous client, user đã đăng nhập, API key, compromised integration hay webhook sender?
2. **Key:** hệ thống xác định actor nào đáng tin? Client có tự đổi IP/tenant header để đổi limit không?
3. **Operation:** endpoint có thuộc auth, search, export, upload, template render hay LLM tool?
4. **Cost:** CPU, memory, I/O, network, DB connections, billed tokens, provider quotas?
5. **Shared resource:** một tenant có thể làm chậm tenant khác không?
6. **Burst profile:** legitimate clients cần burst bao nhiêu?
7. **SLA:** throughput/latency/error budgets và giới hạn downstream thực tế?
8. **Attack surface:** batching, retries, parallel connections, alternative routes, worker consumers?
9. **Failure mode:** limiter store mất kết nối thì chính sách là gì?
10. **Evidence:** logs/metrics/load tests nào giúp hiệu chỉnh và phát hiện bypass?

### 4.1. Ví dụ threat statement

> Một tài khoản tenant A có thể gửi nhiều requests tạo báo cáo PDF. Nếu mỗi request tạo process render nặng mà không giới hạn concurrency, tenant A có thể chiếm worker pool, làm chậm tenants khác. Bảo vệ cần per-actor burst, per-tenant rate, per-tenant active jobs, global worker capacity, bounded queue và process timeout.

Đây là bài toán **resource isolation**. Song song, report ID vẫn cần resource authorization và process argv cần được tạo bằng safe API.

### 4.2. Không suy mọi lưu lượng cao là tấn công

Mobile reconnect, network outage hồi phục, scheduled batch jobs và hệ thống tích hợp có thể tạo spikes hợp lệ. Đánh giá phải xem pattern, cost, actor và lịch vận hành; không gán nhãn “attacker” cho mọi 429.

## 5. Đặt limiter tại những lớp nào?

~~~mermaid
flowchart TD
    A["Internet / partner clients"] --> B["CDN / edge rate limit"]
    B --> C["API gateway / WAF"]
    C --> D["Authentication + actor context"]
    D --> E["Application limiter: actor/tenant/action"]
    E --> F["Input schema + query cost"]
    F --> G["Operation concurrency/bulkhead"]
    G --> H["Safe sink + authorization"]
    H --> I["DB / queue / file / tool"]
    I --> J["Timeout + capacity controls"]
    K["Distributed state store"] -. "Atomic limits" .-> E
    L["Observability"] -. "Metrics/events" .-> B
    L -. "Metrics/events" .-> E
    L -. "Metrics/events" .-> J
~~~

### 5.1. Edge/CDN

Giúp cắt traffic trước khi đến app; phù hợp giới hạn request volume, sơ bộ IP/network patterns và volumetric abuse. Không phải lúc nào edge cũng biết actor/tenant đã xác thực, SQL cost hay actual active jobs.

### 5.2. API gateway

Có thể giới hạn theo API key/route hoặc claims đã được gateway xác minh, đồng thời quản lý client identity và HTTP semantics. Không tin arbitrary `X-User-ID` hoặc client-supplied `X-Forwarded-For` là căn cứ quyền.

### 5.3. Application/service

Sau auth, app biết actor, tenant, role, operation và cost, nên áp **policy có ngữ nghĩa nghiệp vụ**. Không chờ đến sau khi đã mở DB connection hay tạo job mới kiểm limit.

### 5.4. Worker/database/downstream

Background jobs và downstream services cần concurrency/timeouts/quota riêng, vì internal callers có thể bypass HTTP gateway. Global DB pool và job queue phải có limits để tránh một service/tenant chiếm hết năng lực.

### 5.5. Layered không có nghĩa các counters cộng tự do

Nếu edge cho 100 requests/phút và app cho 60, effective behavior phức tạp khi retry/batching/geo-distribution. Tài liệu policy phải nêu key, unit, layer, burst và thời điểm charge; tránh client không hiểu vì sao bị từ chối.

## 6. Chọn identity và rate-limit key đúng ranh giới

Giới hạn được gắn với **key**; nếu key do attacker kiểm soát tùy ý, họ có thể đổi key để bypass hoặc gây collateral damage.

| Candidate key | Khi dùng | Rủi ro cần xử lý |
| --- | --- | --- |
| Authenticated user ID | Per-user fairness | Multiple accounts, compromised accounts |
| Tenant ID từ trusted claims | Shared budget tenant | One active user có thể chiếm budget |
| API key ID đã xác minh | Partner integration | Rotating keys để bypass, key sharing |
| Trusted client IP | Pre-auth controls | NAT/VPN/proxy, IPv6, botnets |
| IP prefix/range | Chống phân tán address nhỏ | Collateral damage, IPv6 design |
| Operation/route ID | Bảo vệ expensive endpoints | Alternate routes/batch calls |
| Resource ID | Chống spam một resource | Không thay global/actor budget |
| Destination email/phone hash | Auth reset/notification abuse | Privacy, enumeration, distributed attempts |
| Global pool | Bảo vệ shared capacity | Một tenant ảnh hưởng người khác |

### 6.1. Actor/tenant key nên lấy từ server authentication

~~~python
# ANTI-PATTERN: client tự chọn limiter key.
key = request.headers["X-Tenant-ID"]

# Conceptually correct:
key = f"tenant:{trusted_actor.tenant_id}:export"
~~~

`trusted_actor` phải đến từ authentication middleware hoặc service-to-service channel đã xác minh; không lấy role/tenant từ body/header do client tự gửi.

### 6.2. Anonymous clients cần giới hạn trước authentication

Đối với login, password reset hoặc public search, chưa có user identity đáng tin. Có thể kết hợp trusted IP, endpoint, device/credential signals có chính sách, target account hash và global controls. Không chỉ khóa theo username chưa xác minh vì attacker có thể đổi liên tục.

### 6.3. NAT và shared networks

Một IP có thể đại diện hàng nghìn người dùng ở doanh nghiệp/trường học/nhà mạng. Per-IP limit quá thấp sẽ khóa oan. Cần threshold, trusted account identity khi có, adaptive policy và hướng phục hồi có kiểm soát.

### 6.4. Key cardinality cũng là resource risk

Nếu mỗi path/query value tạo một key mới, attacker có thể làm limiter store tăng bộ nhớ vô hạn. Dùng **route template đã biết**, normalized IDs với bounds, TTL và key namespace; không dùng raw URL/query/header làm key.

### 6.5. Cẩn thận hash dữ liệu nhạy cảm

Nếu rate limit theo email/phone, không log raw values; cân nhắc keyed hash (HMAC) do server quản lý và canonicalization theo contract, cùng privacy/retention controls. Hash đơn giản của email có thể bị dictionary attack; HMAC key rotation cần kế hoạch.

## 7. Tổng quan các thuật toán rate limiting

| Thuật toán | Ý tưởng | Burst | Chi phí bộ nhớ | Điểm cần lưu ý |
| --- | --- | --- | --- | --- |
| Fixed window counter | Đếm trong mỗi khoảng cố định | Có thể burst ở ranh giới | Thấp | Boundary amplification |
| Sliding log | Giữ timestamps trong cửa sổ trượt | Chính xác theo window | Theo số events | Chi phí lớn ở high traffic |
| Sliding-window counter | Kết hợp counters khoảng hiện tại/trước | Mượt tương đối | Thấp | Ước lượng, không tuyệt đối |
| Token bucket | Tokens nạp lại theo thời gian | Burst có kiểm soát | O(1) mỗi key | Đồng bộ refill/atomic consume |
| Leaky bucket/queue | Phục vụ ở tốc độ cố định, queue hữu hạn | Làm mượt | Theo queue/virtual time | Queue latency/overflow |
| GCRA | Duy trì thời điểm đến lý thuyết | Burst có thể cấu hình | O(1) mỗi key | Logic time/atomic state cần chuẩn |
| Concurrency semaphore | Giới hạn active operations | Không trực tiếp | Active state | Lease/cleanup/timeout |

Không có thuật toán nào luôn tốt nhất. Lựa chọn tùy **độ chính xác yêu cầu, latency, memory, số nodes, cost và hành vi người dùng**.

### 7.1. Đơn vị limit phải được ghi rõ

“10 requests/second” khác “10 jobs concurrent” và “10 compute units/second”. Mọi threshold cần cả **đơn vị, key scope, khoảng thời gian và burst allowance**.

### 7.2. Thử giới hạn với clients hợp lệ

Trước khi khóa PR/deploy, đo peak traffic, fan-out và workflow hợp lệ. Một UI có thể tạo 20 requests khi trang mở; mobile SDK có thể retry song song nếu lỗi mạng.

## 8. Fixed window counter

Giả sử policy: tối đa `L=100` requests trong mỗi cửa sổ dài `W=60 giây`.

~~~text
12:00:00 — 12:00:59: window A, count <=100
12:01:00 — 12:01:59: window B, count <=100
~~~

State có thể là `key + window_id → count`. Khi request đến, tăng atomically và cho qua nếu không vượt limit. Dễ thực thi và bộ nhớ nhỏ khi có TTL.

### 8.1. Boundary burst

Một client có thể gửi gần 100 requests vào cuối window A rồi 100 vào đầu window B. Trong vài giây quanh ranh giới, tổng số requests có thể gần `2L` dù mỗi fixed window vẫn hợp policy. Đây là đặc tính **không mượt của fixed windows**, không nhất thiết bug counter.

### 8.2. Cần atomic increment

Nếu hai instances cùng đọc `count=99` rồi mỗi bên ghi `100`, cả hai có thể được phép dù tổng thực là 101. Dùng atomic counter/transaction hoặc script trong shared store, không read-modify-write ở application.

### 8.3. Window alignment

Lựa chọn theo UTC timestamp floor hay per-key start có ảnh hưởng burst và distribution. Cần thống nhất mọi node, quản lý clock skew và TTL phù hợp, không để mỗi node tính khác một policy.

### 8.4. Khi nào phù hợp?

Cho budget thô và chi phí triển khai thấp; không hợp khi một burst đôi sát ranh giới đủ gây quá tải downstream. Có thể kết hợp fixed window daily quota với token bucket per second.

## 9. Sliding window log

Ý tưởng là giữ timestamps của **những requests gần nhất** trong khoảng `[now-W, now]`. Mỗi request:

1. Bỏ các timestamps đã cũ.
2. Đếm số còn lại.
3. Nếu ít hơn limit, thêm timestamp mới và cho qua.
4. Nếu đã đầy, từ chối/ước tính thời điểm slot được giải phóng.

### 9.1. Ví dụ

Giới hạn 3 requests trong 10 giây. Requests đến tại `t=0`, `t=3`, `t=8` được phép; tại `t=9` bị từ chối nếu cửa sổ đang xét vẫn chứa cả ba events.

### 9.2. Ưu điểm

Giới hạn số events trong **mọi cửa sổ trượt**, thay vì hai fixed windows sát nhau. Hữu ích cho operations có burst rất nguy hiểm.

### 9.3. Chi phí

Lưu timestamps theo từng event khiến memory/write amplification tăng khi traffic lớn hoặc có nhiều keys. Cần TTL, pruning, cap và atomic coordination, đặc biệt khi dùng distributed sorted sets.

### 9.4. Race condition

Đọc count rồi append timestamp ở hai commands rời có thể cho nhiều requests cùng vượt limit. Dùng transaction/script atomic hoặc thiết kế store hỗ trợ tương đương.

### 9.5. Biên của cửa sổ

Phải định nghĩa rõ mốc `now-W` được tính trong hay ngoài window, và tests cho event đúng tại ranh giới. Chênh lệch 1ms có thể làm flaky tests nếu không kiểm time source.

## 10. Sliding-window counter (ước lượng)

Một biến thể dùng **counter của window hiện tại và window trước**, rồi tính trọng số theo phần thời gian còn liên quan:

\[
\operatorname{estimatedCount}
\approx C_{\mathrm{current}}
+ C_{\mathrm{previous}}\left(1-\frac{e}{W}\right)
\]

Trong đó `e` là thời gian đã qua của window hiện tại, `W` là độ dài window.

### 10.1. Ví dụ

Current window vừa qua 15 giây trong cửa sổ 60 giây, previous counter = 40, current counter = 12:

\[
12+40(1-15/60)=42
\]

Giá trị ước lượng 42 không đồng nghĩa có **chính xác** 42 events trong 60 giây gần nhất, vì thời điểm phân bố trong window trước không được lưu.

### 10.2. Ưu điểm và giới hạn

Bộ nhớ nhỏ hơn sliding log và đỡ burst sát ranh giới fixed window. Nhưng nó là **approximation**; không dùng khi policy yêu cầu hard exact count cho mọi cửa sổ.

### 10.3. Atomic updates vẫn cần

Nếu current/previous counters được cập nhật hoặc đọc bất nhất giữa nodes, kết quả có thể lệch thêm ngoài sai số vốn có của thuật toán. Cần xác định consistency model và tests dưới concurrency.

### 10.4. Khi kết hợp nhiều tầng

Một sliding counter ở gateway và một fixed per-day quota ở app có thể bổ sung nhau, nhưng nên ghi rõ client-visible semantics tránh tạo Retry-After không tương ứng với giới hạn thực.


## 11. Token bucket: cho phép burst có kiểm soát

**Token bucket** có capacity `B` tokens và tốc độ nạp `r` tokens/giây. Một request có “giá” `w` tokens; được phép nếu bucket còn ít nhất `w` tokens, sau đó trừ `w`.

Khi chưa có request, tokens được nạp đến tối đa `B`. Nhờ vậy, client có thể dùng một burst đã tích lũy nhưng không được duy trì tốc độ vượt `r` mãi.

### 11.1. Công thức

Với `T_old` tokens tại thời điểm `t_old` và request đến tại `t`:

\[
T_{\mathrm{refilled}}=\min\left(B,\ T_{\mathrm{old}}+r\max(0,t-t_{\mathrm{old}})\right)
\]

Nếu `T_refilled >= w` thì allow và lưu `T_new = T_refilled - w`. Nếu không, deny/defer và giữ state phù hợp với policy.

Thời gian tối thiểu để tích đủ tokens cho request có cost `w`, khi `r > 0`:

\[
\operatorname{wait}=\frac{\max(0,w-T_{\mathrm{refilled}})}{r}
\]

### 11.2. Ví dụ

Bucket capacity 10, refill 2 tokens/giây. Một client đang có 10 tokens có thể thực hiện 10 requests cost 1 gần như cùng lúc; sau đó nếu không có requests mới, sau 1 giây có khoảng 2 tokens.

Đây không có nghĩa backend chịu được **10 expensive exports cùng lúc**. Token bucket cần đi cùng concurrency/bulkhead khi mỗi request chạy lâu.

### 11.3. Ưu điểm

- Cấu hình burst capacity trực quan.
- State nhỏ (tokens, last-refill time).
- Có thể tính wait time.
- Hỗ trợ **weighted requests** bằng cost `w`.
- Phù hợp nhiều API có occasional bursts.

### 11.4. Những điều dễ sai

- Refill hai lần do race giữa instances.
- Dùng clock nhảy lùi/tiến không kiểm.
- Khởi tạo bucket đầy cho mọi key mới, tạo bypass bằng nhiều identities.
- Đặt capacity quá lớn so với downstream concurrency.
- Tính cost sau khi công việc đã chạy.
- Giữ key không TTL gây memory exhaustion.
- Cho cost lớn hơn capacity và retry vô hạn (request không thể bao giờ được phép).

### 11.5. Thời điểm charge

Một policy có thể charge khi **admit**; một policy khác reserve cost rồi điều chỉnh theo actual usage khi hoàn tất. Hai cách cần được ghi rõ, vì refunds cho lỗi có thể bị lợi dụng để tạo rất nhiều công việc “không mất quota”.

## 12. Leaky bucket và hàng đợi hữu hạn

**Leaky bucket** thường được diễn đạt bằng một bộ đệm/queue nhận traffic burst nhưng xử lý ra với tốc độ gần cố định. Một số implementation dùng virtual scheduling thay queue vật lý; thuật ngữ có nhiều biến thể, nên cần kiểm **semantics của thư viện đang dùng**.

~~~text
Incoming requests -> bounded queue -> constant/controlled service rate
                        |
                        +-- overflow: reject or backpressure
~~~

### 12.1. Ưu điểm

Làm mượt burst trước downstream cần nhịp xử lý ổn định: gửi email, build exports, queue writer hoặc vendor API có QPS contract.

### 12.2. Giới hạn

Một queue dài có thể làm tăng **latency** hoặc giữ memory. Nếu incoming rate cao hơn service rate lâu dài, queue cuối cùng phải đầy; nó không thể chữa thiếu capacity vô hạn.

### 12.3. Chính sách overflow

Khi queue đầy có thể reject sớm, drop theo priority đã định, hoặc yêu cầu client retry. Không nên âm thầm nhận rồi mất requests, đặc biệt với thao tác có business side effects.

### 12.4. Queued work vẫn cần authorization

Một webhook/message có thể đến khi token còn hiệu lực nhưng được thực thi nhiều giờ sau. Worker cần schema/resource permission checks tại thời điểm chạy, idempotency và thời hạn công việc; không dùng thông tin “đã nhận vào queue” làm quyền vĩnh viễn.

### 12.5. Khi nào nên dùng thay token bucket?

Nếu downstream cần nhịp gần cố định, bounded queue/leaky scheduling hữu ích. Nếu muốn cho phép occasional bursts nhưng giữ average rate, token bucket thường trực quan hơn. Có thể dùng cả hai ở các tầng khác nhau.

## 13. GCRA: giới hạn bằng thời điểm lý thuyết

**Generic Cell Rate Algorithm (GCRA)** mô hình hóa lưu lượng theo một **theoretical arrival time (TAT)**. Nó có thể biểu diễn chính sách rate/burst với state nhỏ mỗi key.

Với khoảng lý tưởng `I` giữa các requests và một dung sai burst `τ`:

- Một request tại thời điểm `t` được xem xét so với `TAT - τ`.
- Nếu quá sớm, request bị từ chối.
- Nếu được nhận, cập nhật thời điểm lý thuyết theo `max(t, TAT) + I` cho request cost 1.

### 13.1. GCRA có ích khi nào?

Khi cần chính sách rate mượt với khả năng nén state thành time value và triển khai atomic operation trong shared store.

### 13.2. Cẩn thận tham số burst

Quan hệ giữa `I`, `τ` và “số requests burst” phụ thuộc quy ước của implementation. Không copy con số threshold từ token bucket sang GCRA mà chưa xác minh mapping bằng tests.

### 13.3. Đồng hồ và consistency

Mỗi node tự dùng clock lệch nhau có thể tạo quyết định khác nhau. Shared store/server-side time source và atomic update thường phù hợp hơn khi nhiều nodes cùng charge một key.

### 13.4. Không cần chọn thuật toán phức tạp khi policy đơn giản

Nếu một API ít lưu lượng chỉ cần limit thô, một fixed window atomic có thể đủ. Sử dụng GCRA/token bucket chỉ vì tên gọi không làm sản phẩm an toàn hơn.

## 14. Concurrency limits: chặn công việc đồng thời

Rate limiting hạn chế **arrival rate**, còn concurrency limiting kiểm **số công việc đang hoạt động**. Hai đại lượng liên quan nhưng không thay nhau.

Nếu request mỗi giây là `λ` và thời gian xử lý trung bình `W`, số công việc đang thực hiện trung bình có xu hướng liên quan theo **Little's Law**:

\[
L=\lambda W
\]

Đây là quan hệ trung bình trong điều kiện hệ thống ổn định; không dùng nó như bảo đảm cứng cho burst hoặc tail latency.

### 14.1. Ví dụ

Một export mất trung bình 10 giây. Ngay cả chỉ 3 requests/giây có thể kéo theo khoảng 30 jobs đang chạy trung bình nếu không có queue/concurrency control phù hợp. Nếu worker pool chỉ có 8 slots, phải giới hạn **active exports** và có backpressure.

### 14.2. Bulkheads

**Bulkhead** chia nguồn lực theo tenant, operation hoặc priority class. Ví dụ tách pool cho interactive search với PDF export, để những job nặng không chiếm toàn bộ DB connections làm login bị chậm.

### 14.3. Semaphore in-process

Một semaphore nội bộ có thể giới hạn operations trong **một process**; nếu có 10 replicas, tổng concurrency có thể gấp 10. Cần shared coordination hoặc chính sách capacity đã tính replicas.

### 14.4. Distributed leases

Nếu dùng Redis/DB làm semaphore phân tán, phải xử lý token/lease ownership, TTL, renew, crash cleanup và **late worker** sau lease expiry. Một counter tăng khi start mà không bao giờ giảm khi process crash có thể khóa hệ thống; một TTL quá ngắn có thể cho nhiều workers cùng chạy.

### 14.5. Timeout và cancellation

Một job bị client hủy không có nghĩa backend đã dừng query/renderer. Cần propagate cancellation khi có thể và dọn release/lease đúng khi **công việc thực sự ngừng sử dụng tài nguyên**.

## 15. Quota ngày/tháng và hạn mức chi phí

Rate limit ngắn hạn không thay **quota** cho cả kỳ. Ví dụ sản phẩm giới hạn một tenant 5.000 lượt render tài liệu/ngày hoặc 2 triệu tokens LLM/tháng.

### 15.1. Các câu hỏi phải định nghĩa

- Reset theo UTC day, calendar month, rolling 24h hay billing cycle?
- Operation failed có tính quota không?
- Retry cùng idempotency key có bị tính hai lần không?
- Admin/superuser có budget riêng không?
- Quota global pool và tenant quota có cùng thứ tự ưu tiên?
- Có giới hạn vượt quota cho critical workflows không?
- Có grace/rate plan đã được xác minh từ backend billing?
- Nếu quota store/settlement chậm, policy có giữ không âm budget không?

### 15.2. Tránh tính quota chỉ sau khi kết thúc

Với expensive jobs, nếu kiểm quota trước nhưng charge sau mà không reserve atomically, nhiều requests song song có thể vượt quota. Dùng **atomic reservation** hoặc một cơ chế admit/commit/refund theo policy.

### 15.3. Refund phải có điều kiện

Refund chỉ khi công việc chắc chắn **chưa tiêu tài nguyên hoặc chưa có side effect**, và gắn với idempotency. Một client gây timeout liên tục không nên nhận vô hạn “free retries” nếu backend đã thực hiện phần nặng.

### 15.4. Cost estimate khác actual cost

Pre-admission có thể chỉ ước lượng. Kết hợp upper bounds và runtime quotas; với LLM token usage, có thể reserve theo `max_output_tokens`/estimated prompt cost rồi settle theo actual usage trong phạm vi chính sách.

## 16. Giới hạn nhiều chiều để tránh fairness collapse

Một policy per-user có thể chưa đủ: một attacker tạo nhiều tài khoản; một partner nhiều API keys; một tenant nhiều nhân viên; một operation rất nặng.

### 16.1. Mô hình nhiều lớp

~~~text
Global service budget
  ├── Tenant A budget
  │     ├── User A1 budget
  │     └── User A2 budget
  └── Tenant B budget
        ├── User B1 budget
        └── User B2 budget

Per-operation:
  search / report-export / auth / upload / LLM
~~~

Một request phải vượt qua các budget liên quan (ví dụ global, tenant, actor, operation cost) trước khi vào expensive execution path.

### 16.2. Charge nhiều budgets cần atomic semantics

Nếu trừ quota actor rồi mới phát hiện tenant đã hết, có thể bị “mất token” cho request cuối cùng không được chạy. Chọn rõ **refund/rollback**, hoặc transaction/script kiểm đủ các quotas trước khi commit reservations.

### 16.3. Avoid “shadow success”

Một limiter trả allow vì kiểm per-user pass nhưng global DB đã hết capacity; cần admission có thứ tự/đồng bộ và safety tại resource pool. Đừng coi một 200 từ limiter là giấy phép bỏ mọi limits khác.

### 16.4. Quá nhiều keys cũng có thể gây DoS limiter store

Nếu lưu state cho mọi tổ hợp user × route × resource × source IP × header, memory cardinality có thể bùng nổ. Thiết kế namespace giới hạn, TTL, eviction policy và aggregation/metrics sampling.

## 17. Weighted rate limiting theo “cost” của request

Không phải mọi API call sử dụng cùng chi phí. Một `GET /health` khác `POST /reports/export`; một GraphQL query chọn 1 field khác query nested hàng trăm nodes.

Có thể dùng token bucket với cost `w` tính từ **typed request model**:

~~~text
operation = list_reports          -> weight 1
operation = export_pdf            -> weight 10
operation = export_large_archive  -> weight 25
operation = llm_answer_short      -> estimated weight by tokens/tools
~~~

Giá trị minh họa, **không phải khuyến nghị áp chung**. Cần đo capacity, product SLA và cost thực.

### 17.1. Cost phải do server ước lượng

Không tin client header `X-Request-Cost: 1` để giảm charge. Lấy từ route metadata, validated DTO, query plan/complexity analyzer và server-controlled resource characteristics.

### 17.2. Complexity trước execution

Với GraphQL/query builder, phân tích **parse tree/AST theo grammar**, tính depth/fanout/aliases rồi quyết định. Không đợi query nặng chạy xong mới charge.

### 17.3. Runtime cost có thể vượt estimate

Một filter tưởng rẻ nhưng DB query planner chạy expensive full scan; một CSV ít dòng có cell dữ liệu lớn; một LLM tool call sinh nhiều downstream calls. Cần statement timeout, response-size caps, recursion/fanout limits và concurrency quotas.

### 17.4. Chính sách ưu tiên

Nếu mọi requests đều cạnh tranh một budget, expensive background exports có thể làm nghẽn interactive login. Định nghĩa priority classes và reserved capacity cho critical flows thay vì global limit độc nhất.

## 18. Rate limiting quanh SQL/NoSQL queries

### 18.1. Điều phải sửa ở query sink

Prepared statements, validated DSL, strict operator/identifier allowlists và tenant predicates vẫn là **điều kiện căn bản**. Rate limiting không làm câu query concat trở nên an toàn.

### 18.2. Những dimensions cần cân nhắc

- Per-actor/tenant calls đến search endpoint.
- Query complexity/range/date span/page size.
- Maximum rows và response bytes.
- DB statement timeout.
- Connection pool và active query concurrency.
- Expensive aggregate/report endpoints riêng.
- Per-tenant quotas cho exports hoặc bulk operations.
- Cached results đúng ACL/tenant isolation.

### 18.3. API pagination

Client có thể yêu cầu page size cực lớn; dù mỗi request được tính là 1 token, DB có thể bị quá tải. Schema đặt maximum page size, cursor/capabilities đúng, limit response bytes và tối ưu query/index.

### 18.4. N+1 và fanout

Một API gọi 100 SQL queries cho một user request sẽ không được bảo vệ chỉ bằng `100 user requests/minute`. Tối ưu batching ở data layer, cost accounting cho downstream queries và concurrency quotas.

### 18.5. Cảnh báo về cache

Cache có thể giảm DB load nhưng cache-key injection hoặc thiếu actor/tenant partitioning có thể gây data leaks. Không cho người dùng điều khiển raw cache key/quota namespace theo request text.

## 19. Regex/ReDoS: rate limit không thay giới hạn thời gian

ReDoS xảy ra khi regular expression/input khiến engine tốn CPU quá mức, thường do backtracking behavior của pattern và engine.

~~~javascript
// Risk candidate: arbitrary user regex được thực thi trên dữ liệu lớn.
const re = new RegExp(req.body.pattern);
const found = re.test(documentText);
~~~

### 19.1. Nếu chỉ cần literal search

Dùng string search hoặc escape regex theo runtime thay vì cho arbitrary regex syntax. Khi cho user viết regex là feature thực, giới hạn grammar, pattern length, input length, execution time và concurrency theo engine.

### 19.2. Thứ tự bảo vệ

1. Parse/validate input và size bounds.
2. Cost/complexity admission.
3. Per-actor/per-tenant rate limit.
4. Worker isolation/concurrency.
5. Timeout/cancellation phù hợp runtime.
6. Giám sát latency/CPU và deny events.

### 19.3. Một request có thể chiếm thread lâu

Ngay cả limit 1 request/phút cũng có thể không đủ nếu một regex làm block event loop. Cần **per-request execution bounds** hoặc engine có complexity phù hợp.

### 19.4. Đừng tin đo thời gian trong một test duy nhất

Performance phụ thuộc engine, input size, CPU và optimization. Dùng bounded benchmark/test fixtures trong môi trường cô lập; không gửi pathological patterns tới production.

## 20. Upload, archive extraction và parser workload

Đối với upload, limiter theo số requests không phản ánh **bytes và chi phí xử lý**. Một file có thể nhỏ trên wire nhưng sau decompress/OCR/parse tiêu tốn CPU, RAM hoặc storage lớn.

### 20.1. Các giới hạn độc lập

- Request body size tại edge và app.
- Number of files/parts per multipart request.
- Per-file compressed bytes.
- Decompressed bytes/ratio, nesting và archive entry count.
- Parser time/memory và PDF/OCR page count.
- Storage quota per actor/tenant.
- Concurrent upload/parse jobs.
- Background worker queue depth.
- Output size và retention/cleanup.

### 20.2. Đặt giới hạn càng sớm càng tốt

Nếu middleware body parser đã đọc 2GB vào memory trước khi rate limiter chạy, limit “10 uploads/phút” không giúp ngăn memory exhaustion. Dùng ingress body limits, streaming parsers hoặc early admission trước expensive parsing khi phù hợp.

### 20.3. Upload identity và resource authorization

Tên file, MIME header và original path không phải trusted metadata. Kiểm file type/parser policy, tạo server-owned storage keys, giữ tenant ACL; một file cho phép upload không có nghĩa worker có quyền truy xuất host filesystem.

### 20.4. Partial uploads/aborted connections

Nếu client hủy giữa chừng, hệ thống cần cleanup temporary bytes, release semaphore khi workload thật sự dừng và quota charging policy. Không giữ ghost uploads mãi trong active count.


## 21. OS commands, renderers và template compilation

Một API cho phép tạo PDF, chạy converter, compile expression hoặc render template có thể tạo **công việc nặng và có quyền**.

### 21.1. Root-cause injection protection

- Không ghép raw command strings từ request.
- Chọn fixed executable và typed `argv`.
- Chỉ cho phép flags theo enum/allowlist; xử lý argument injection.
- Template source phải trusted hoặc thuộc restricted DSL đã review.
- Backend tự kiểm asset ID, tenant và file permissions.

Rate limiting chỉ được thêm **sau hoặc song song** các ranh giới trên.

### 21.2. Resource policy

| Resource | Kiểm soát |
| --- | --- |
| Spawn count | Per-user/tenant token bucket và global active process cap |
| CPU/memory | Container/process quotas, timeouts |
| Open files | Safe temp paths/handles, per-worker limits |
| Disk usage | Artifact size, tenant storage quota |
| Network | Egress policy/allowlist |
| Queue | Bounded pending jobs, deduplication |
| Output | Bytes/pages/attachments limits |

### 21.3. Không giữ HTTP request mở hàng phút nếu không cần

Một export dài có thể tạo **asynchronous job** và trả job ID. Sau đó cần bounded polling/status fetch hoặc notification. Tuy vậy, chuyển sang queue không tự tạo rate limiting: job creation và worker concurrency phải có policy.

### 21.4. Từ chối trước khi tạo process

Điểm admission nên nằm trước `spawn`, tempfile creation và các thao tác đắt. Khi không có budget, phản hồi controlled denial thay vì tạo process rồi kill nó.

## 22. GraphQL: query complexity, depth, aliases và batching

Một HTTP request GraphQL có thể chứa nhiều field resolvers, aliases và nested selections. Vì vậy limit `100 HTTP requests/minute` chưa phản ánh backend workload.

### 22.1. Ví dụ conceptual

~~~graphql
query LargeQuery {
  properties {
    units {
      leases {
        invoices {
          lineItems {
            description
            amount
          }
        }
      }
    }
  }
}
~~~

Truy vấn được minh họa để thấy **nested fanout**. Chi phí thực tế phụ thuộc schema, cardinality, pagination, DataLoader/caching và resolver design; không thể kết luận query này luôn gây DoS.

### 22.2. Controls theo AST

- Limit query depth và selection count.
- Tính cost cho fields/nested lists và multiplicative fanout.
- Giới hạn `first`/`last`/page size.
- Giới hạn aliases, operations và query batches.
- Giới hạn variable counts/bytes và request body.
- Tách mutation quota và read query quotas.
- Resolver DB query timeouts, N+1 controls, caching.
- Per-actor/per-tenant/global cost budgets.

### 22.3. Đừng dùng query string length làm cost duy nhất

Một query ngắn có thể chọn field nặng; một query dài có thể nhiều fields rẻ hoặc fragments lặp. AST-aware complexity analysis tốt hơn raw bytes count; runtime metrics tiếp tục giúp hiệu chỉnh.

### 22.4. Introspection và schema discovery

Có thể hạn chế introspection theo threat model, nhưng **không thay authorization hoặc complexity controls**. Một query vẫn có thể tốn tài nguyên mà không dùng introspection.

### 22.5. Persisted queries

Persisted/allowlisted operations giảm việc client gửi arbitrary query structure nếu triển khai đúng, nhưng cần policy cho variables, pagination, actor authorization và cost. Không xem hash string từ client là permission.

### 22.6. Gateway bypass

Batching nhiều operations trong một HTTP request có thể lách limiter chỉ đếm request. Cost policy phải tính **mỗi operation và tổng cost**; mutation fan-out cũng cần giới hạn.

## 23. LLM, RAG và agent tool usage budgets

Một ứng dụng AI có các đơn vị chi phí đặc thù: input/output tokens, model tier, retrieved chunks, vector search, tool calls, embeddings, external API calls và context windows.

### 23.1. Không chỉ đếm số chat messages

Một user gửi một message rất dài có thể tốn hơn nhiều so với 100 messages ngắn. Một agent có thể tự gọi search/tool nhiều lần trong **một user turn**. Cần budgets cho:

- Requests/user/tenant.
- Input tokens và max context.
- Output tokens và stop conditions.
- Tool calls per turn và tool-call depth.
- Parallel agents/tool fanout.
- Retrieval chunks/bytes.
- External API requests và spend.
- Long-running job count.
- Memory writes/artifact creation.

### 23.2. Server-owned cost estimate

Model/client không được tự khai `cost=1`. Sử dụng tokenizer/API estimates theo model và route, đặt **max_output_tokens**, reserve capacity trước khi gọi; settle actual usage theo provider result và policy.

### 23.3. Rate limit không ngăn prompt injection

Untrusted RAG text có thể đề xuất unauthorized tool call dù mỗi user chỉ có 1 message/phút. Tool executor phải kiểm strict schema, actor/tenant/resource authorization, approval và egress; budgets là lớp bổ sung chống runaway loops.

### 23.4. Bảo vệ agent vòng lặp

Một agent có thể liên tục “suy luận → gọi tool → đọc kết quả → gọi tool”. Đặt maximum steps, tool call budgets, deadline, cost cap và circuit breaker. Khi đạt giới hạn, dừng theo policy và báo trạng thái công việc; không tự lặp vô hạn để “thử lại”.

### 23.5. Fairness giữa tenants

Trong SaaS, một tenant dùng model đắt không nên chiếm toàn bộ provider quota của những tenants khác. Có thể dùng reserved capacities/weighted budgets theo plan, nhưng phải tránh để client tự sửa subscription claims.

### 23.6. Không log raw prompt/output vô điều kiện

Tín hiệu cost nên là token counts, operations, model IDs và denial reasons, không cần lưu toàn bộ dữ liệu nhạy cảm. Tracing có privacy/access/retention controls.

## 24. Authentication, password reset và enumeration

Login, OTP, password reset và invite endpoints thường bị brute force, account enumeration và notification flooding.

### 24.1. Một limit duy nhất theo IP là không đủ

Đối tượng tấn công có thể dùng nhiều IP; người dùng hợp lệ có thể dùng cùng NAT. Thiết kế nhiều tín hiệu:

- Trusted client IP/network budgets trước auth.
- Account/credential-target budgets theo identifier đã chuẩn hóa **theo đúng contract**.
- Global login/auth service capacity.
- Per-user session/token budgets sau auth.
- CAPTCHA/challenge hoặc risk controls khi phù hợp.
- OTP send limits và resend cooldown.
- Provider limits cho SMS/email.
- Monitoring enumeration/failed attempts không lộ account existence.

### 24.2. Tránh tạo account-existence oracle

Nếu một email tồn tại trả 429 còn email không tồn tại luôn 200 ngay, attacker có thể phân biệt. Chính sách response, timing và target-based limit nên được thiết kế để giảm lộ thông tin; đồng thời không làm impossible recovery cho user hợp lệ.

### 24.3. Counter reset khi success?

Không có quy tắc đơn giản cho mọi service. Nếu reset toàn bộ failed-attempt counter khi một success xảy ra, attacker có thể tận dụng account/session patterns. Phân biệt per-credential, per-device, per-IP và rolling windows; policy phải dựa vào threat model.

### 24.4. Lockout là con dao hai lưỡi

Hard account lockout có thể bị tấn công để **từ chối dịch vụ nhắm vào người khác**. Ưu tiên adaptive friction, challenge, cooldown, alerting và trusted recovery flow khi phù hợp. Đừng cho attacker khóa tenant/account tùy tiện chỉ bằng repeated failed logins.

### 24.5. Rate limit không thay mật khẩu an toàn

Cần authentication controls đúng, credential hashing, MFA khi phù hợp, secure sessions, CSRF protections và authorization. Throttle chỉ giảm tốc độ dò; không khắc phục password leak hoặc bypass logic.

## 25. Webhooks: rate limit, authentication và idempotency

Webhook receiver có thể chịu traffic đột biến từ partner hoặc retries sau outage. Dữ liệu có thể chứa nội dung chưa tin cậy dẫn tới SQL/NoSQL/template/OS sinks ở worker.

### 25.1. Trình tự xử lý khuyến nghị

1. Giới hạn body size/connection tại ingress.
2. Xác thực sender/signature theo protocol, kiểm replay/timestamp khi áp dụng.
3. Xác định trusted partner/tenant identity.
4. Admission/rate quota theo partner/tenant/operation.
5. Parse/validate typed event schema.
6. Dedupe bằng event ID/idempotency key đã kiểm.
7. Bounded queue, worker concurrency và downstream quota.
8. Safe sink APIs + authorization/resource checks khi xử lý.

Một số bước có thể đổi thứ tự hoặc pre-auth throttling bổ sung để tránh tốn CPU cho signature verification, nhưng **không dùng raw sender header làm trusted limiter identity**.

### 25.2. Tính retry hợp lệ

Partner có thể retry một event khi mất response; nếu mỗi retry tạo job mới, rate limiter không sửa data integrity. Dùng idempotency và trạng thái xử lý atomically để tránh duplicated side effects.

### 25.3. Tránh hồi đáp gây retry storm

Nếu provider retry nhanh khi nhận 429/500, response/status và `Retry-After` behavior phải theo **contract của provider**, không giả định mọi partner đều tôn trọng header. Có thể nhận và queue có giới hạn khi hợp lý, nhưng không chấp nhận vô hạn.

### 25.4. Khi bị quá tải

Backpressure tới sender, bounded queue/dead-letter policy, per-tenant fairness, worker autoscaling trong giới hạn và overload protection. Worker phải xử lý cancellation/timeouts/poison messages một cách có kiểm soát.

## 26. Background jobs và queue fairness

HTTP admission có thể trả 202 cho job export; nếu 100.000 jobs được queue trong 1 phút, hệ thống vẫn có thể bị DoS qua storage/worker backlog.

### 26.1. Bốn giới hạn riêng

- Job submissions per tenant/time.
- Number of queued jobs per tenant/global.
- Active jobs per tenant/worker class.
- Per-job CPU/memory/time/output size.

### 26.2. Dedupe và idempotency

Không tạo job mới nếu request là retry cùng operation đã có kết quả/đang chạy, theo policy. Idempotency keys phải scoped theo actor/tenant/action và được xác minh, không cho client chọn arbitrary shared key để chiếm quyền các jobs khác.

### 26.3. Priority classes

Sự kiện urgent/security không nên bị bulk export queue làm trì hoãn vô hạn. Dùng queue partitioning hoặc weighted fair scheduling, nhưng tránh một tenant tự đánh dấu tất cả jobs là “high priority”.

### 26.4. Poison messages

Một message gây exception ở worker không nên bị retry vô hạn rồi chiếm slot. Có bounded attempts, backoff, dead-letter, alert và safe schema/version migration. **Không biến “thử lại với parser không an toàn” thành fallback**.

### 26.5. Worker-side enforcement

Ngay cả khi HTTP limiter pass, worker phải giữ process/concurrency/time quotas. Các jobs có thể được tạo qua internal scheduler/admin tasks mà không qua public gateway.

## 27. Client retry, exponential backoff và jitter

Một server trả 429 nhưng mọi clients retry cùng thời điểm có thể gây **thundering herd**. Client cần tôn trọng server guidance và dùng backoff có jitter.

### 27.1. Exponential backoff cơ bản

~~~text
attempt 0: backoff base
attempt 1: backoff 2 * base
attempt 2: backoff 4 * base
...
cap at maximum delay
add randomized jitter
stop after retry budget/deadline
~~~

Đây là mô tả thuật toán, không phải quy tắc áp cho mọi status. Retry phải phù hợp idempotency của operation.

### 27.2. Retry-After và backoff

Nếu server trả `Retry-After` hợp lệ, client có thể chờ ít nhất thời điểm được gợi ý theo contract, kết hợp backoff/jitter khi cần. Không coi header là lệnh tuyệt đối phải gửi request mới nếu user đã hủy hoặc deadline qua.

### 27.3. Những requests không được retry mù

Non-idempotent mutations như tạo hợp đồng/thanh toán/email send có thể đã có side effect trước khi timeout. Dùng idempotency keys, operation status query và reconciliation; không tự phát lại liên tục chỉ vì thấy lỗi 429/503/timeout.

### 27.4. Deadline toàn workflow

Nếu một client có deadline 30 giây, retry nhiều lần mỗi lần timeout 30 giây là sai. Dùng **overall deadline + per-attempt timeout + retry budget** để bảo toàn latency/cost.

## 28. Reverse proxy, Forwarded headers và IP spoofing

Một phổ biến bypass rate limiter là chọn limiter key từ `X-Forwarded-For` hoặc `Forwarded` mà không xác minh proxy chain.

~~~javascript
// ANTI-PATTERN: client có thể tự gắn header này.
const ip = req.headers["x-forwarded-for"]?.split(",")[0];
const key = "ip:" + ip;
~~~

Nếu edge không strip/normalize, attacker có thể đổi header để tạo limiter key mới; ngược lại một backend chọn sai IP của CDN có thể gộp mọi người dùng vào một budget.

### 28.1. Trusted proxy chain

- Ghi rõ đường client → CDN → load balancer → app.
- Chỉ tin forwarded metadata từ proxy/cidr được kiểm.
- Edge xử lý client-supplied forwarded fields theo policy.
- Không cho direct-to-backend bypass trusted ingress.
- Dùng framework/server trusted proxy configuration đúng hops.
- Test IPv4/IPv6, ports, duplicate/malformed headers và CDN changes.

### 28.2. Đừng tự chọn “IP đầu tiên” cho mọi topology

Cách chọn client IP phụ thuộc trusted chain và cách proxy append/replace fields. Dùng parser/algorithm của stack hỗ trợ, không tự `split(",")[0]` như một công thức bảo mật chung.

### 28.3. IPv6 và key normalization

Client có thể có nhiều địa chỉ IPv6 hoặc thay đổi địa chỉ thường xuyên. Nếu dùng prefix grouping, phải cân nhắc fairness/privacy/collateral impact; không tùy tiện gom mọi IPv6 vào một key rất rộng.

### 28.4. IP không thay identity

Một IP đúng vẫn không chứng minh actor/admin/tenant. Post-auth limits nên theo trusted user/tenant/API key, với IP controls như lớp pre-auth/abuse bổ sung.

## 29. Distributed rate limiting: shared state và consistency

Khi API có nhiều replicas, **in-memory counter mỗi replica** không bảo đảm giới hạn toàn dịch vụ. Nếu 10 pods mỗi pod cho 100 req/phút, attacker có thể đạt tổng cao hơn policy nếu traffic phân tán đều.

### 29.1. State store chung

Redis hoặc một store hỗ trợ atomic transactions/scripts thường được dùng cho counters/buckets. Một số gateways cũng có native distributed rate limit services. Điều quan trọng không phải tên sản phẩm, mà là:

- Atomic check-and-update cho một key.
- TTL và bounded memory.
- Consistent time calculation.
- Cross-replica routing.
- Behavior khi store lag/outage.
- Per-region vs global policy.
- Bảo vệ store khỏi hot keys/DoS.

### 29.2. Strong vs eventual consistency

Một counter được replicate eventually có thể tạm vượt limit khi các regions cùng chấp nhận requests. Nếu policy cần **hard upper bound** cho tài nguyên nguy hiểm, phải chọn coordination mạnh hơn hoặc local budgets đã phân vùng, chấp nhận tradeoff latency/availability.

### 29.3. Sharding

Sharding state theo keys giúp scale nhưng một global limiter key có thể thành hotspot. Có thể tách global capacity theo region/service partitions và dùng concurrency/resource protection ở downstream; cần phân tích fairness và overshoot.

### 29.4. Cross-region

Một tenant dùng cùng API ở nhiều regions có thể tiêu global quota nhanh hơn dự kiến nếu mỗi region tự có bucket đầy. Chọn **quota allocation** per region hoặc coordinator phù hợp; ghi rõ consistency guarantee thay vì hứa limit toàn cầu mà không đạt.

### 29.5. Các vấn đề của distributed clocks

Nếu app nodes tính timestamps khác nhau, refill hoặc expiry có thể sai. Sử dụng server-side time từ shared store khi triển khai cần high consistency, xử lý backward clock jumps, monotonic time trong local process và deterministic tests.

## 30. Atomic Redis counter: tránh check-then-set race

Một anti-pattern:

~~~text
GET counter
if counter < limit:
    SET counter = counter + 1
    allow
~~~

Hai requests song song có thể cùng thấy counter còn slot. Cần **atomic check-and-increment** hoặc một primitive đã được kiểm.

### 30.1. Một thiết kế fixed window cơ bản

Chọn key theo `policy_id + trusted identity + window_id`. Trong atomic script:

1. Đọc counter.
2. Nếu đã đạt limit, deny (không tăng nếu policy như vậy).
3. Nếu còn slot, tăng counter.
4. Đặt TTL khi key được tạo.
5. Trả trạng thái allowed/remaining/reset theo contract.

### 30.2. TTL không phải business authorization

TTL giúp dọn state; nó không xác định actor có quyền gọi operation. Auth, tenant ACL và schema checks cần riêng.

### 30.3. Hot key và collisions

Một key dùng chung cho mọi clients có thể gây contention, còn key do client tự chọn có thể gây memory blow-up. Dùng namespace có version, route template và identity IDs đáng tin.

### 30.4. Không reset toàn bộ counters chỉ vì deploy

Nếu rate state ở memory và bị reset mỗi lần rollout, traffic có thể được phép burst lại. Với distributed state, versioning/migration policy phải tránh vừa mất quota vừa gây khóa nhầm.

### 30.5. Tài khoản đã bị xóa hoặc rotate API key

Giữ state TTL có giới hạn; policy xử lý reissued identities và key rotation để không vô tình bypass quota global. Một key ID mới có thể nên chia tenant/global budgets với key cũ.


## 31. Ví dụ Redis Lua: kiểm tra và tăng counter atomically

Một Redis script có thể thực hiện **check-and-increment trong một thao tác atomic** trên một Redis primary. Mẫu sau minh họa fixed window cho **một key**, không phải cấu hình production đầy đủ.

### 31.1. Hợp đồng script

- `KEYS[1]` là key do server tạo từ policy ID, trusted actor identity và window ID.
- `ARGV[1]` là số nguyên limit dương.
- `ARGV[2]` là TTL milliseconds tính đến sau window boundary.
- Kết quả trả `{allowed, remaining, ttl_ms}`.

~~~lua
-- Atomic fixed-window admission, with trusted arguments.
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local ttl_ms = tonumber(ARGV[2])

if not limit or not ttl_ms or
   limit < 1 or ttl_ms < 1 then
  return redis.error_reply("INVALID_POLICY")
end

local current = tonumber(redis.call("GET", key) or "0")

if current >= limit then
  return {0, 0, redis.call("PTTL", key)}
end

local next_count = redis.call("INCR", key)

if next_count == 1 or redis.call("PTTL", key) == -1 then
  redis.call("PEXPIRE", key, ttl_ms)
end

return {
  1,
  math.max(0, limit - next_count),
  redis.call("PTTL", key)
}
~~~

### 31.2. Vì sao không có check-then-set race?

Redis xử lý các commands trong một script như một thao tác atomic theo semantics script execution của nó. Hai requests đồng thời không cùng đọc `count=limit-1` rồi đều được phép khi dùng cùng key/primary. **Failover, replication consistency, timeouts và distributed regions** vẫn cần review riêng.

### 31.3. Tạo key theo fixed window

~~~text
window_id = floor(server_now_ms / window_ms)
key = "rl:v1:tenant:<opaque-trusted-id>:export:<window_id>"
ttl_ms = remaining_window_ms + bounded_cleanup_grace_ms
~~~

Đây là pseudocode; tránh đưa raw client user agent, query string hoặc email vào key. TTL phải đủ để giữ count đến hết window. Đồng hồ app nodes không đồng bộ có thể tạo khác window ID; với hard caps cân nhắc cùng time source và distributed design.

### 31.4. Các giới hạn cần ghi trong production review

- Validation `limit`/`ttl_ms` cũng cần kiểm là integers hữu hạn và trong range được phép, không chỉ lớn hơn 0.
- Namespace, key length, TTL và cardinality bounded.
- Key không được bị app khác ghi sai kiểu; Redis errors fail theo policy.
- `PTTL=-1` (không expire) cần xử lý, `PTTL=-2` (key missing) cho thấy trạng thái khác.
- Redis Cluster multi-key scripts phải xét hash slots.
- Failover có thể mất recent writes tùy replication/durability.
- Counter này đếm **requests**, chưa có weighted cost, quota settlement hay concurrency.
- Denied events không tăng counter; ghi audit/metrics riêng nếu cần.
- Phải test overload và store outage, không coi Lua script là full resilience design.

## 32. Token bucket JavaScript: lớp tính toán thử nghiệm

Một token bucket in-memory hữu ích cho unit tests hoặc một process đơn. Nó **không tạo giới hạn toàn hệ thống khi scale replicas**.

~~~javascript
export class TokenBucket {
  constructor({ capacity, refillPerSecond, clockMs }) {
    if (!Number.isFinite(capacity) || capacity <= 0 ||
        !Number.isFinite(refillPerSecond) ||
        refillPerSecond <= 0 ||
        typeof clockMs !== "function") {
      throw new TypeError("INVALID_BUCKET_CONFIG");
    }

    const firstTime = clockMs();
    if (!Number.isFinite(firstTime)) {
      throw new TypeError("INVALID_CLOCK");
    }

    this.capacity = capacity;
    this.refillPerMs = refillPerSecond / 1000;
    this.clockMs = clockMs;
    this.tokens = capacity;
    this.lastMs = firstTime;
  }

  take(cost = 1) {
    if (!Number.isFinite(cost) || cost <= 0 ||
        cost > this.capacity) {
      throw new TypeError("INVALID_COST");
    }

    const now = this.clockMs();
    if (!Number.isFinite(now)) {
      throw new Error("INVALID_CLOCK");
    }

    const elapsed = Math.max(0, now - this.lastMs);
    this.tokens = Math.min(
      this.capacity,
      this.tokens + elapsed * this.refillPerMs,
    );
    this.lastMs = Math.max(now, this.lastMs);

    if (this.tokens >= cost) {
      this.tokens -= cost;
      return {
        allowed: true,
        remaining: this.tokens,
        retryAfterSeconds: 0,
      };
    }

    const missing = cost - this.tokens;
    return {
      allowed: false,
      remaining: this.tokens,
      retryAfterSeconds:
        Math.ceil(missing / this.refillPerMs / 1000),
    };
  }
}
~~~

### 32.1. Vì sao inject `clockMs`?

Test không phụ thuộc wall-clock/timers. Trong runtime thật, nên dùng monotonic time source thích hợp cho process. Với distributed limiter cần time/atomic state ở shared store hoặc một policy có overshoot được ghi rõ.

### 32.2. Cost lớn hơn capacity

Mẫu này reject cost vượt capacity thay vì trả retry không bao giờ kết thúc. Production có thể dùng riêng queue/quota cho công việc rất đắt; không để client cung cấp `cost` tùy ý.

### 32.3. Hạn chế của ví dụ

- Không có key registry, TTL hoặc cleanup.
- Không có cross-thread/process synchronization.
- Float precision có thể cần handling ở boundary.
- Không có quota refund/settlement, metrics hoặc store failover.
- Không thay concurrency/semaphore limit.
- Capacity/refill phải do server policy sở hữu.

## 33. Unit tests cho token bucket với fake clock

~~~javascript
import assert from "node:assert/strict";
import test from "node:test";
import { TokenBucket } from "./token-bucket.js";

test("allow a burst then reject", () => {
  let now = 0;
  const bucket = new TokenBucket({
    capacity: 3,
    refillPerSecond: 1,
    clockMs: () => now,
  });

  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, true);

  const result = bucket.take();
  assert.equal(result.allowed, false);
  assert.equal(result.retryAfterSeconds, 1);
});

test("refill according to elapsed time", () => {
  let now = 0;
  const bucket = new TokenBucket({
    capacity: 2,
    refillPerSecond: 2,
    clockMs: () => now,
  });

  assert.equal(bucket.take(2).allowed, true);
  assert.equal(bucket.take().allowed, false);

  now = 500;
  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, false);
});

test("invalid costs are rejected", () => {
  const bucket = new TokenBucket({
    capacity: 2,
    refillPerSecond: 1,
    clockMs: () => 0,
  });

  assert.throws(() => bucket.take(3), /INVALID_COST/);
  assert.throws(() => bucket.take(0), /INVALID_COST/);
});

test("clock moving backwards grants no refill", () => {
  let now = 1000;
  const bucket = new TokenBucket({
    capacity: 1,
    refillPerSecond: 1,
    clockMs: () => now,
  });

  assert.equal(bucket.take().allowed, true);
  now = 900;
  assert.equal(bucket.take().allowed, false);
  now = 1000;
  assert.equal(bucket.take().allowed, false);
  now = 2000;
  assert.equal(bucket.take().allowed, true);
});
~~~

### 33.1. Những tests khác cần có

Cost nhiều units, token cap sau idle lâu, boundary chính xác, invalid clock, key TTL và saturation. Với distributed store, test concurrent calls qua nhiều instances, restart/failover và clock variation; unit math chưa đủ.

### 33.2. Không tự cho benchmark bằng chứng an toàn

Một microbenchmark của class này không chứng minh app thật chịu được load của SQL/GraphQL/LLM. Cần integration/load tests quan sát downstream resource consumption.

## 34. Express middleware: actor key và reject trước handler

Giả sử service có `getActor(req)` từ trusted auth middleware và `limiter.take` là một **atomic/shared limiter**:

~~~javascript
function limitExports({ getActor, limiter }) {
  return async (req, res, next) => {
    try {
      const actor = getActor(req);
      if (!actor || !actor.userId || !actor.tenantId) {
        return res.status(401).json({
          error: { code: "AUTH_REQUIRED" },
        });
      }

      const key = [
        "export",
        actor.tenantId,
        actor.userId,
      ].join(":");

      const decision = await limiter.take({
        key,
        cost: 1,
      });

      if (!decision.allowed) {
        const retry = Math.max(
          1,
          Math.ceil(decision.retryAfterSeconds || 1),
        );
        res.setHeader("Retry-After", String(retry));
        res.setHeader("Cache-Control", "no-store");
        return res.status(429).json({
          error: {
            code: "RATE_LIMITED",
            message: "Yêu cầu quá thường xuyên.",
          },
        });
      }

      return next();
    } catch (error) {
      return next(error);
    }
  };
}
~~~

### 34.1. Nêu rõ những gì code chưa xử lý

- Auth context và trusted actor ID phải do server xác minh, không từ client header.
- `cost=1` chỉ hợp khi policy đã xem request tương đối đồng đều.
- Missing limiter/store response được chuyển đến error handler, không âm thầm allow.
- Per-tenant/global budgets và concurrency chưa có trong snippet.
- Strict schema, resource authorization, idempotency, safe query/process API phải ở downstream.
- Identity key cần bounded length/namespace; key ở ví dụ chỉ minh họa.
- Body-size limit tại ingress phải chạy trước expensive body parsing.
- Nếu nhiều replicas, per-process object limiter không đảm bảo global limit.

### 34.2. Giữ middleware ordering

Pre-auth coarse limiting/size protection ở edge; auth rồi per-actor/per-tenant limiting; cost validation trước khi vào expensive sink. Từng tầng có thể có goals riêng và 429 có thể được tạo bởi gateway.

### 34.3. Không trả 429 thay cho authorization deny

Limiter cho phép không cấp quyền resource; quyền user/tenant vẫn phải được kiểm tại repository/service. Một user hết quota không nên được hệ thống cấp quyền tăng sau khi retry.

## 35. HTTP 429 và `Retry-After`

HTTP `429 Too Many Requests` là lựa chọn phổ biến khi request vượt budget theo client/actor/policy. Có thể thêm `Retry-After` biểu diễn **delta-seconds** hoặc một HTTP-date.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":{"code":"RATE_LIMITED","message":"Yêu cầu quá thường xuyên."}}
~~~

### 35.1. Phân biệt các status

| Status | Ý nghĩa thường gặp |
| --- | --- |
| `429` | Một client/actor vượt rate policy |
| `503` | Service tạm không thể đáp ứng/overload |
| `413` | Request content vượt size được hỗ trợ |
| `401/403` | Chưa xác thực/không được phép |
| `400/422` | Input không hợp contract |

Không gộp mọi lỗi thành 429. HTTP parser/proxy có thể tạo errors trước app, cần public error contract cho từng layer.

### 35.2. `Retry-After` không phải reservation

Dù server gợi ý 5 giây, requests khác có thể tiêu quota trước client quay lại. Đây là **hint theo state hiện tại**, không bảo đảm request tiếp theo được chấp nhận.

### 35.3. Client backoff và jitter

Clients nên phối hợp `Retry-After` với bounded retry budget, exponential backoff/jitter và overall deadline. Không retry non-idempotent mutations vô hạn, đặc biệt khi một timeout xảy ra sau commit.

### 35.4. Cache và privacy

Rate-limit response theo actor có thể cần `Cache-Control: no-store` để tránh shared cache phục vụ 429 của user này cho người khác. Không leak internal limiter key, email/tenant identity, raw counters hoặc account-existence signals ngoài cần thiết.

### 35.5. Đồng hồ

`Retry-After` dưới dạng HTTP-date có thể bị ảnh hưởng bởi clock skew; `delta-seconds` thường đơn giản cho short delays. Giá trị phải dựa theo thuật toán/server policy, không tùy tiện lấy từ client input.

## 36. Metadata rate limit cho client

Một số hệ thống công bố thông tin limit/remaining/reset qua response fields hoặc SDK metadata. Cú pháp các fields có thể phụ thuộc standard/provider/version; khi dùng một chuẩn HTTP hiện hành, cần xác minh contract với client stack.

### 36.1. Tối thiểu cần rõ

- Budget nào áp dụng (per-user, tenant, operation, global).
- Đơn vị cost (request, job, tokens, complexity units).
- Window/refill/burst semantics.
- Retry/reset hint có ý nghĩa gì.
- Client có được batch hay queue không.
- Phản hồi khi nhiều policies cùng từ chối.

### 36.2. Tránh hiển thị sai khi nhiều limits

Nếu actor còn 20 tokens nhưng tenant hết quota, một field “remaining 20” có thể làm client hiểu sai. Nếu công bố, chọn governing budget hoặc ghi metadata đúng semantics mà không lộ nội bộ quá mức.

### 36.3. Không làm lộ chiến lược chống abuse

Không cần công bố toàn bộ anti-fraud heuristics, tenant quota allocation, IP reputation hoặc service capacity. Public contract đủ để client hành xử đúng; internal analytics/tracing có thể chi tiết hơn với access controls.

### 36.4. SDK parser phải chịu thiếu fields

Một response từ gateway có thể không có cùng headers như application. SDK không nên giả định mọi 429 đều chứa một số giây hợp lệ; fallback bounded exponential backoff theo contract.


## 37. Khi limiter store lỗi: fail-open, fail-closed và degraded mode

Nếu limiter Redis hoặc gateway rate-limit service timeout, ứng dụng cần có **failure policy được quyết định trước**, không để một `catch` tùy tiện mở toàn bộ traffic.

### 37.1. Các lựa chọn

| Chính sách | Hành vi | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| Fail closed | Từ chối khi không kiểm được budget | Ngăn uncontrolled expensive work | Availability giảm |
| Fail open | Cho tiếp tục | Giữ availability | Dễ bypass protection khi store lỗi |
| Bounded degraded mode | Dùng emergency local budgets/capacity | Cân bằng availability/risk | Global overshoot, phải định nghĩa mức |
| Queue pause | Tạm ngừng công việc đắt | Giữ backend ổn định | Backlog/user delay |
| Disable route | Tạm dừng feature rủi ro | Dễ containment | Gián đoạn nghiệp vụ |

### 37.2. Chọn theo operation, không theo cảm tính

Login/OTP send, PDF export, expensive LLM tools và payment-like mutations có rủi ro lớn khi bỏ qua limits. Một health endpoint rẻ có thể cần tiếp tục để monitoring. Định nghĩa theo **rủi ro, năng lực downstream và SLA**, không áp một lựa chọn cho toàn bộ hệ thống.

### 37.3. Anti-pattern

~~~javascript
// Nguy hiểm: khi Redis lỗi, mọi request đều được nhận.
try {
  return await limiter.take(request);
} catch (error) {
  return { allowed: true };
}
~~~

Nếu attacker có thể góp phần gây quá tải shared limiter store, kiểu fallback này vô hiệu hóa protection đúng lúc traffic nguy hiểm.

### 37.4. Degraded policy cần giới hạn riêng

Một local token bucket có thể dùng khi shared store down nhưng mỗi replica sẽ có budget riêng. Nếu có 20 pods, tổng được phép có thể vượt limit toàn cụm; cần tính **upper bound của degraded capacity** và ưu tiên hard concurrency controls ở downstream.

### 37.5. Không cho timeout làm giữ resources mãi

Mọi call tới limiter service cần timeout/connection limits. Circuit breaker có thể giảm cascading failure, nhưng khi mở breaker phải thực thi **operation-specific fallback policy**. Ghi alert, metrics và incident owner để không vô tình hoạt động fail-open nhiều ngày.

## 38. Distributed fairness: atomicity, reservations và leases

Một bộ limiter phân tán phải xử lý nhiều vấn đề ngoài increment:

- Requests cùng lúc tới nhiều pods/regions.
- Clock skew và consistent window calculation.
- Redis failover/replication lag.
- Counter eviction hoặc key expiration giữa operations.
- Actor/API key rotation hoặc tenant plan change.
- Charge nhiều budgets theo actor + tenant + global.
- Retry/timeout sau khi tokens đã bị trừ.
- Worker chết sau khi chiếm concurrency slot.
- Lease hết hạn trong khi worker vẫn chạy.

### 38.1. Reserve trước, settle sau

Với công việc có chi phí thật không biết chính xác trước khi chạy, có thể:

~~~text
1. AuthN + validate typed request
2. Estimate bounded maximum cost
3. Atomically reserve budget
4. AuthZ + execute authorized operation
5. Observe actual usage
6. Commit/settle or restricted refund
7. Audit outcome by idempotency key
~~~

Trong flow thật, authorization nên được thực hiện đủ sớm **trước bất kỳ side effect**; nếu resource status có thể thay đổi, kiểm lại at time-of-use. Reservation không tự cấp quyền.

### 38.2. Refund phải hạn chế abuse

Nếu mọi request timeout đều được hoàn trả tokens, attacker có thể liên tục khởi động công việc nặng rồi hủy kết nối để tiêu CPU mà không bị tính quota. Định nghĩa rõ when-to-charge/cancel/settle; dùng backend evidence thay client claims.

### 38.3. Leases và fencing

Nếu worker A giữ lease, lease hết hạn nhưng A chưa dừng, worker B có thể được cho phép cùng chạy. Với stateful writes, có thể cần **fencing token hoặc version checks ở downstream**. Distributed semaphore không tự bảo đảm “chỉ một worker thực thi”.

### 38.4. Overshoot budget

Một kiến trúc eventual-consistent regional counters có thể tạm cho nhiều hơn global limit. Hãy công bố tolerance và giữ safety ở DB/worker pools. Nếu cần hard cap, thiết kế coordinator/partitions có consistency phù hợp và chấp nhận latency/availability tradeoffs.

### 38.5. Hot keys và cardinality

Một key global bị gọi ở mỗi request có thể thành hotspot. Ngược lại key quá chi tiết tạo bộ nhớ khổng lồ. Dùng early coarse throttling, route normalization, bounded key TTL, sharding/partitioning hợp lý và monitoring limiter store.

## 39. Observability: phải đo cả denied và downstream cost

Mục tiêu không phải đơn giản làm số 429 tăng. Một limiter tốt **bảo vệ tài nguyên và fairness** trong khi giảm false positives.

| Metric | Câu hỏi được trả lời | Lưu ý |
| --- | --- | --- |
| Allowed/denied decisions | Bao nhiêu requests được admit? | Phân theo policy/operation, không raw user |
| Denial reason | Do tenant, actor, global hay cost budget? | Không lộ anti-abuse internals cho client |
| Retry-After distribution | Clients nhận thông tin chờ thế nào? | Là hint, không guarantee |
| Limiter store error/latency | Control có đang hoạt động? | Alert fail-mode |
| Active workers/processes | Concurrency cap có hiệu quả? | Kiểm leaked leases |
| Queue depth/oldest age | Có backlog starvation? | Đo theo class/tenant tier |
| DB QPS/latency/timeouts | Heavy queries có bị giảm? | Có query shape/class |
| GraphQL complexity | Cost estimator có hợp lý? | Version policy |
| LLM token/tool spend | Chi phí và runaway agents? | Privacy tối thiểu |
| HTTP 4xx/5xx | UX regression hay overload? | Tách 429 với auth errors |
| Rate-limit key count | State cardinality có bùng nổ? | TTL/eviction |
| Idempotency retries | Duplicate attempts/side effects? | Theo trusted event |
| Per-tenant fairness | Tenant A có ảnh hưởng tenant B? | Avoid high-cardinality public metrics |

### 39.1. Bảo vệ logs/metrics khỏi DoS

Nếu dùng raw URL path, email, API key hoặc `User-Agent` làm metric label, attacker có thể tạo vô hạn giá trị. Dùng **route template**, policy ID, response class, bounded tenant tier; lưu per-actor details trong audit store có access controls khi cần.

### 39.2. Structured logs và privacy

Ghi trusted request ID, operation, policy version, normalized decision, estimated/actual cost và latency. Không lưu raw secrets, Cookies, Authorization, chat prompts hoặc full file content chỉ để xem rate-limit metrics.

### 39.3. Không có 429 không chứng minh không bị tấn công

Một injection có thể hoàn thành trong một request duy nhất. Linter/SAST, authorization tests, DB/OS audit, input validation và injection-safe APIs vẫn cần thiết ngay cả khi limiter không phát hiện traffic bất thường.

### 39.4. SLO và error budgets

Nếu chính sách giới hạn quá thấp khiến legitimate traffic thường xuyên nhận 429, đó là UX/availability vấn đề. Theo dõi denied rate và tail latency ở các service tiers, so với mục tiêu SLO và capacity, không chỉ tổng throughput.

## 40. Adaptive rate limiting và policy tuning

Có thể thay threshold theo observed load, risk signals hoặc subscription plan, nhưng policy phải có **bounds và governance**.

### 40.1. Tín hiệu phù hợp

- Trusted plan/role/tenant classification từ backend.
- Downstream saturation, CPU, queue depth và latency.
- Measured query/job/token costs.
- Known scheduled batch windows.
- Incident state/operator override có audit.
- Traffic patterns đã kiểm để giảm false positive.

Không tin header `X-Priority: high` hoặc `X-Plan: enterprise` do client tự gửi như quyền tăng quota.

### 40.2. Adaptive threshold không được bỏ bảo vệ cứng

Nếu load thấp, một policy có thể cho burst cao hơn nhưng vẫn phải giữ hard max input size, query complexity, active job limit và sink-safe API. Không để adaptive controller nâng budget vô hạn vì một spike metrics ngắn.

### 40.3. Feedback loop với clients

Nếu 429 làm clients retry ngay, traffic tăng và limiter siết hơn, hình thành retry storm. Cần Retry-After/backoff/jitter guidance, SDK budgets và test cùng traffic generator mô phỏng hành vi thật.

### 40.4. Shadow mode trước enforcement

Chạy policy mới ở **observe-only mode** có thể giúp ước lượng sẽ chặn bao nhiêu legitimate traffic. Nhưng shadow mode không giảm workload thật; không xem nó là containment cho incident đang diễn ra.

### 40.5. Version/rollback policy

Thay đổi threshold/identity key/algorithm cần versioning, rollout quan sát và safe rollback. Nếu policy cũ có bypass, rollback phải tránh tái mở vấn đề; có thể giữ emergency cap thay vì trở về config không an toàn.

## 41. Test matrix cho rate limiting

Một bộ test phải bao phủ math, identity, concurrency, distributed behavior, resource effects và trải nghiệm client.

| Scenario | Expected |
| --- | --- |
| Requests dưới budget | Accepted, đúng count |
| Request đúng limit | Theo rule boundary đã định nghĩa |
| Request vượt budget | Denied trước expensive sink |
| Burst trong token bucket | Tối đa capacity ban đầu |
| Refill sau thời gian | Không vượt capacity |
| Fixed-window boundary | Có/không boundary burst theo documented semantics |
| Sliding-window cutoff | Event hết hạn được prune đúng |
| Weighted cost lớn | Trừ đúng weight |
| Cost vượt capacity | Reject/route theo policy, không retry vô hạn |
| Invalid cost/NaN/negative | Policy validation fail |
| Nhiều requests đồng thời cùng key | Không vượt atomic limit ngoài tolerance |
| Nhiều replicas | Shared policy được áp tổng |
| API key/user/tenant key switching | Global/tenant budget vẫn có hiệu lực |
| Spoof X-Forwarded-For | Không tạo trusted limiter identity mới |
| Anonymous NAT | Collateral rejection trong ngưỡng chấp nhận |
| Large body trước limiter | Edge size limit bảo vệ memory |
| GraphQL aliases/batching | Charge theo total complexity |
| LLM agent tool loop | Max tool calls/steps enforced |
| Expensive regex | Timeout/concurrency bound |
| Export jobs | Bounded queue/active jobs |
| DB slow query | Statement timeout, no pool starvation |
| Actor không có quyền | AuthZ deny, no operation |
| Limiter datastore timeout | Defined fail-policy |
| Redis failover/restart | Recovery/overshoot policy observed |
| Clock backward/forward | Không refill sai ngoài policy |
| Invalid queue message | No unbounded retry storm |
| Client retries 429 | Bounded backoff and jitter |
| Concurrent idempotent mutation | One intended effect |
| No-side-effect on deny | Zero DB jobs/files/emails |
| Metrics cardinality | Bounded labels and keys |
| Tenant A heavy load | Tenant B protected within objective |

### 41.1. Dùng fake time cho deterministic algorithm tests

Không nên dùng `sleep(1000)` trong từng unit test. Inject clock, chọn time values chính xác và kiểm boundary. Với distributed tests, fake time cần phù hợp shared store/server clock; nếu script dùng Redis `TIME` thì test qua store thật hoặc test-specific time abstraction.

### 41.2. Không chỉ assert HTTP 429

Nếu rate middleware đã chạy **sau** việc tạo report job, HTTP status 429 không chứng minh no-side-effects. Spy DB, queue, process runner, file storage và outbound HTTP calls ở layer phù hợp.

### 41.3. Positive test ngăn policy quá chặt

Test legitimate traffic burst, mobile reconnect, batch partner và tenant quotas theo sản phẩm. Một implementation trả 429 cho mọi request technically chặn DoS nhưng không hoàn thành feature.

### 41.4. Đừng dùng malicious load ở production

Load/concurrency/fuzz tests trên isolated staging hoặc hệ thống do mình quản trị có quota traffic, fake tenants và observers. Đừng gửi pathological regex, massive uploads hoặc requests làm sập dịch vụ thật.

## 42. Integration tests và chaos scenarios

### 42.1. Nhiều clients một key

Chạy N concurrent synthetic requests cùng actor/tenant qua nhiều replicas; kiểm actual admitted count không vượt hard policy ngoài tolerance, và **số jobs/processes tạo ra** tương ứng.

### 42.2. Nhiều keys cùng tenant

Tạo nhiều user/API key hợp lệ cùng tenant và bảo đảm per-tenant cap vẫn hoạt động. Nếu key rotation làm mỗi key có burst riêng, global tenant budget phải giữ.

### 42.3. Proxy bypass

Gửi `X-Forwarded-For` giả và request trực tiếp tới backend trong lab; kiểm app chỉ tin ingress có xác thực, proxy strip/rewrite header và direct origin được chặn theo policy.

### 42.4. Store outage

Mô phỏng shared Redis timeout/partition hoặc failover trong staging; đo latency, error response, emergency budget, denied/allowed decisions và downstream overload. Đừng chỉ test code `catch`, cần thử behavior dưới requests đồng thời.

### 42.5. Restart, autoscale và blue/green

Đưa thêm replicas vào khi traffic cao; kiểm in-memory state reset không tạo budget mới ngoài documented policy. Với blue/green, version cũ/mới phải dùng thống nhất namespace/algorithm hoặc có migration an toàn.

### 42.6. Clock skew

Kiểm requests tại ranh giới fixed windows, server clock lệch và time source thay đổi. Nếu dùng distributed Redis `TIME`, tests cần xác minh time handling trong backend scripts, không chỉ local fake clock.

### 42.7. Queue crash/retry

Worker chết sau khi job bắt đầu: concurrency slot/lease sẽ được cleanup như thế nào? Retry có duplicate artifact hoặc double-charge không? Test idempotency và orphaned job recovery.

### 42.8. Client retry storm

Một nhóm SDKs nhận 429 và cùng retry. So sánh traffic có/không jitter, nhưng dùng bounded synthetic load. Acceptance criterion nên bao gồm peak load, latency và eventual success theo deadline.

### 42.9. Authorization bất biến

Không hạ authN/authZ khi limiter lỗi; limit bypass không được cấp quyền. Từng request admitted vẫn đi qua resource policy và query-safe API.

## 43. Case study: bảo vệ hệ thống xuất báo cáo SaaS nhiều tenant

Một nền tảng quản lý cho thuê có ba nhóm người dùng: khách hàng gọi API, nhân viên quản lý báo cáo và hệ thống đối tác gửi webhooks. Dịch vụ có:

~~~text
Client/API key
   -> CDN/edge
   -> Gateway/auth
   -> App report service
   -> SQL/NoSQL read queries
   -> Export queue
   -> PDF/CSV workers
   -> Object storage / download link
~~~

Các thao tác gồm danh sách hóa đơn, lọc báo cáo, xuất PDF và tra cứu tình trạng job.

### 43.1. Hai vấn đề riêng biệt

**Injection risk:** endpoint cho user chọn raw `sort` rồi nối SQL `ORDER BY`. Cần đổi sang **enum-to-identifier mapping** và bound scalar values.

**DoS risk:** nhiều users thuộc cùng tenant có thể gửi hàng nghìn export jobs, chiếm worker pool; mỗi user đều chỉ gửi vài requests/giây nên một per-user limiter không đủ.

### 43.2. Threat model

Attacker control: request body/query, nhiều session/API keys trong một tenant, khả năng gửi song song, retry khi thấy 429. Attacker **không được tự chọn** trusted actor ID/tenant ID hoặc backend worker priority.

Tài nguyên cần bảo vệ: SQL connection pool, report renderer CPU/memory, queue depth, temporary storage, notification quota và trải nghiệm tenants khác.

### 43.3. Policy minh họa

| Tầng | Key/operation | Limit ví dụ | Mục đích |
| --- | --- | --- | --- |
| Edge | Trusted client IP, public requests | Coarse burst budget | Cắt flood trước auth |
| API | Actor + `list_reports` | Token bucket | Fairness interactive |
| API | Tenant + `export_report` | Weighted rate budget | Nhiều users vẫn cùng quota |
| Service | Global active export admissions | Concurrency cap | Chống worker overload |
| Queue | Pending jobs per tenant | Finite capacity | Không backlog vô hạn |
| Worker | Active jobs per tenant | Semaphore/lease | Fairness |
| SQL | Query timeout/row limit | Hard execution bound | Bảo vệ DB |
| Storage | Artifact bytes per tenant | Quota | Tránh disk exhaustion |
| Client | Retry/backoff/deadline | SDK policy | Tránh retry storm |

Các con số cụ thể phải rút ra từ **đo tải của sản phẩm**. Bảng này cố ý không đưa ra con số “chuẩn” áp cho mọi ứng dụng.

### 43.4. Luồng request xuất PDF

~~~mermaid
flowchart TD
    A["Actor đã xác thực"] --> B["Strict DTO: report ID/format"]
    B --> C["Authorize actor + tenant + report"]
    C --> D["Server computes job cost"]
    D --> E["Atomic actor/tenant admission"]
    E -->|deny| X["429 / no job"]
    E -->|allow| F["Deduplicate by idempotency"]
    F --> G["Bounded pending queue"]
    G --> H["Worker per-tenant/global semaphore"]
    H --> I["Prepared SQL + safe argv"]
    I --> J["Authorized artifact storage"]
    J --> K["Job completion + usage settlement"]
~~~

Order của idempotency/admission có thể khác theo product semantics: một retry cho **cùng job đã nhận** có thể trả trạng thái cũ mà không tiêu thêm toàn bộ budget, nhưng phải kiểm idempotency key, actor, operation và resource trước khi trả. Đừng cho duplicate key từ tenant khác truy cập job.

### 43.5. Anti-pattern thường gặp

~~~javascript
// ANTI-PATTERN: per-user limiter không đủ cho tenant overload.
const key = req.user.id;
await userLimiter.take(key);

// Tạo job ngay, không global queue/concurrency bound.
await exportQueue.add({
  reportId: req.body.reportId,
  tenantId: req.body.tenantId, // Dữ liệu client tự khai!
});
~~~

Ở đây ngoài thiếu tenant admission còn có **lỗi identity trust**: worker không được tin `tenantId` raw.

### 43.6. Hướng cải thiện

1. Authenticated actor xác định trusted tenant.
2. Schema chỉ nhận `report_id`, `format`, `sort` thuộc enum.
3. Resource authorization trước tạo job.
4. Per-actor + per-tenant + global admission phù hợp.
5. Queue bounded, workers giới hạn active jobs, deadlines.
6. Worker xác minh tenant/resource tại time-of-use.
7. Query parameter binding, trusted SQL sort map, fixed executable/argv.
8. Storage artifact gắn owner, expiry, max bytes và safe download.
9. Retries có idempotency, cancellation/refund policy.
10. Metrics latency/error/429/job duration/cross-tenant fairness.

### 43.7. Acceptance criteria

- Tenant A gửi nhiều users nhưng không vượt per-tenant budget ngoài documented tolerance.
- Tenant B tiếp tục sử dụng chức năng interactive trong SLO.
- Unknown sort không tới SQL sink.
- Invalid format không tạo process/job.
- Report tenant B không thể xuất bởi actor tenant A.
- Requests bị 429 không tạo artifacts/emails/DB writes trái phép.
- Queue/worker count giữ trong bounded capacity.
- Redis outage theo fail-policy, không unchecked flood.
- Retry không tạo duplicate job ngoài idempotency semantics.
- Không log secrets/PII vào limiter keys/metrics.
- Rollout/rollback không reset quotas ngoài documented policy.


## 44. Thiết kế và rollout policy trong production

Một limiter có thể đúng thuật toán nhưng cấu hình quá chặt, đặt sai lớp hoặc khó vận hành. Quá trình rollout cần kiểm **tác động đến cả tài nguyên và người dùng hợp lệ**.

### 44.1. Giai đoạn 1 — Inventory và đo tải

1. Liệt kê routes, operations, background tasks và shared resources.
2. Xác định identities: anonymous IP, trusted user, tenant, API key, operation.
3. Đo QPS, burst distributions, concurrency, tail latency, query cost và queue depth.
4. Ghi nhận downstream hard limits và tenant fairness requirements.
5. Phân loại operations theo impact khi bị abuse.
6. Chọn policy owner, runbook cho false positives và denial handling.
7. Tìm bypass paths: internal workers, GraphQL batches, alternate endpoints, long polling.

### 44.2. Giai đoạn 2 — Policy design

Một policy mô tả nội bộ có thể trông như sau:

~~~yaml
# Ví dụ minh họa, KHÔNG phải config mà mọi gateway đều hiểu.
rate_limit_policies:
  - id: export-per-tenant-v1
    identity: authenticated_tenant_id
    operation: export_report
    algorithm: token_bucket
    capacity: 20
    refill_tokens_per_minute: 5
    cost_source: server_estimated_export_cost
    on_limit: reject_with_429
    on_store_error: fail_closed
    owner: reporting-platform

  - id: interactive-search-per-user-v1
    identity: authenticated_user_id
    operation: list_reports
    algorithm: token_bucket
    capacity: 30
    refill_tokens_per_minute: 30
    cost_source: fixed_one
    on_limit: reject_with_429
    on_store_error: bounded_degraded_mode
    owner: api-platform

  - id: report-global-active-v1
    scope: global_worker_pool
    operation: render_report
    mechanism: concurrency_semaphore
    max_active: 12
    on_limit: bounded_queue
    owner: infrastructure
~~~

Các giá trị là **minh họa, không phải khuyến nghị dùng ngay**. Capacity/refill phải dựa trên capacity/SLO/traffic của ứng dụng. Một policy mô tả như trên cần code adapter/compiler, validation, versioning và tests để thực sự có hiệu lực.

### 44.3. Giai đoạn 3 — Shadow mode

Một policy mới có thể **tính quyết định nhưng chưa chặn traffic** để đánh giá:

- Bao nhiêu legitimate requests sẽ bị deny?
- Mobile reconnect/batch partner có burst đặc biệt nào?
- Shared-IP NAT có collateral effects?
- Cost estimate có tương quan downstream CPU/latency không?
- Limiter store có chịu key cardinality/hot keys không?
- Có đường bypass từ queue/GraphQL/internal API không?

Shadow mode **không phải containment** khi có overload đang xảy ra; nó không bảo vệ tài nguyên thật.

### 44.4. Giai đoạn 4 — Canary enforcement

Bật policy cho nhóm tenant/regions hợp lệ với metrics có version. Theo dõi 429, 5xx, fairness, retry storm, DB/worker saturation, queue age và limiter-store errors. Khi cần rollback threshold, giữ hard safety caps cho operations đã xác định nguy hiểm.

### 44.5. Giai đoạn 5 — Full rollout và hướng dẫn client

Xác minh mọi replicas/ingress paths/worker routes áp policy tương ứng. Tài liệu hóa HTTP errors, Retry-After, SDK backoff, quotas và cách xem trạng thái operations. Thiết lập monitoring cho key cardinality, denied rate, active jobs và datastore failure policy.

### 44.6. Giai đoạn 6 — Bảo trì định kỳ

Review khi thêm routes, đổi model LLM, thay DB/cloud instance, mở plan tiers, thay CDN/proxy hoặc thêm workers. Những thay đổi về topology hoặc cost có thể làm thresholds lỗi thời dù code limiter không đổi.

## 45. Những ngộ nhận thường gặp

**“Đã có limiter nên injection được sửa.”** Sai. Một request SQL/shell/template injection có thể đủ gây sự cố; safe API mới sửa root cause.

**“Cứ giới hạn 100 requests/phút là đủ.”** Không. Cost/concurrency của operations rất khác nhau.

**“Quota và rate limiting là một.”** Không. Quota theo kỳ dài và rate/burst kiểm những dimensions khác.

**“Giới hạn requests cũng giới hạn active jobs.”** Không. Requests dài có thể tích lũy concurrency.

**“Token bucket không cho phép burst.”** Sai. Burst capacity là một tính chất của token bucket.

**“Token bucket luôn tốt hơn fixed window/GCRA.”** Không. Mỗi thuật toán có tradeoffs.

**“Fixed window cho tối đa L requests trong mọi khoảng W giây.”** Không. Boundary bursts có thể làm vượt sliding-window count.

**“Sliding-window counter weighted chính xác tuyệt đối.”** Không. Đây thường là ước lượng; sliding log lưu events chi tiết hơn.

**“Một GraphQL HTTP request luôn rẻ.”** Không. Nested resolvers, aliases và batching có thể tăng cost.

**“Một input regex tốn CPU sẽ bị rate limit ngăn tuyệt đối.”** Không. Một request có thể block worker/event loop; cần execution bounds.

**“Upload nhỏ trên wire chắc chắn nhẹ.”** Không. Decompression/OCR/parsing có thể khuếch đại công việc.

**“LLM max tokens cũng tự giới hạn tool loops.”** Không. Cần budgets cho steps, tool calls, cost và deadlines.

**“Per-IP limiter xác định được user.”** Không. NAT/VPN/proxy và dynamic IPv6 addresses làm IP không tương đương user identity.

**“X-Forwarded-For luôn đáng tin.”** Không. Chỉ dùng với trusted proxy chain.

**“IP đầu tiên trong X-Forwarded-For luôn là client.”** Không. Phụ thuộc topology và cách gateway normalize.

**“Đổi API key sẽ luôn có quota mới.”** Không nếu policy có tenant/global budget để chống key rotation bypass.

**“Client được phép gửi X-Tenant-ID để tự chọn quota.”** Không. Key phải dựa vào authenticated claims.

**“Lưu limiter keys theo raw URL sẽ chính xác hơn.”** Có thể gây unbounded key cardinality/memory DoS.

**“Một Redis INCR đủ bảo vệ read-then-write admission.”** Không nếu logic GET/conditional increment tách commands; cần atomic check-and-update.

**“Script Lua bảo đảm global limit xuyên mọi regions.”** Không. Replication, failover và region coordination còn lại.

**“TTL của limiter key thay authorization.”** Không. TTL chỉ quản lý state lifetime.

**“Per-user bucket bảo vệ fairness mọi tenants.”** Không. Một tenant có nhiều user vẫn có thể chiếm shared pool.

**“Limiter in memory trên mỗi pod là giới hạn toàn cụm.”** Không. Replicas có state riêng.

**“Queue nhận vô hạn jobs là cách giải quyết overload.”** Không. Queue sẽ đầy memory/storage hoặc kéo dài latency.

**“Concurrency semaphore một process áp toàn cluster.”** Không, trừ khi distributed coordination hoặc partitioned budget đã được thiết kế.

**“Lease hết hạn nghĩa worker cũ đã dừng.”** Không. Có thể cần fencing/cancellation.

**“HTTP timeout tự kết thúc công việc backend.”** Không. Work có thể tiếp tục nếu chưa cancel downstream.

**“Deny bằng 429 bảo đảm không có side effects.”** Không nếu jobs/DB calls diễn ra trước admission.

**“Retry-After là slot được giữ cho client.”** Không. Đây chỉ là timing hint.

**“SDK sẽ tự retry hợp lý.”** Không. Retry storm và non-idempotent duplicates cần policy.

**“Account lockout cứng luôn ngăn brute force tốt nhất.”** Có thể bị dùng để khóa tài khoản nạn nhân.

**“Rate limit email đích có thể lộ thông tin account tồn tại.”** Có. Cần anti-enumeration response policy.

**“Một tenant có thể tự chọn high priority flag.”** Không. Priority/plan phải đến từ server state đáng tin.

**“Redis lỗi thì luôn cho qua để đảm bảo availability.”** Có thể tạo bypass ở thời điểm bị abuse.

**“Fail closed tất cả routes luôn tốt nhất.”** Không. Nó có thể biến limiter outage thành outage toàn dịch vụ.

**“Một limiter pass có nghĩa user được phép truy cập report.”** Không. AuthZ/resource checks vẫn cần.

**“Không có 429 thì không thể có DoS.”** Không. Một request nặng có thể gây quá tải.

**“Metrics gắn raw email/API key sẽ không sao.”** Có privacy/cardinality risk.

**“Adaptive budget tăng khi latency tăng sẽ luôn giúp.”** Có thể làm quá tải nặng hơn nếu không có guards.

**“Unit tests fake clock chứng minh distributed limiter đúng.”** Không. Cần multi-node/store failure/load tests.

**“Deploy reset counters là chuyện nhỏ.”** Có thể tạo burst hoặc bypass quota trái ý định.

**“Rate limiting chỉ thuộc về SRE/network.”** Không. Application nắm actor, tenant, operation cost và business side effects.

## 46. Checklist thiết kế và review rate limiting

### 46.1. Threat model và placement

1. Có định nghĩa operation và tài nguyên cần bảo vệ?
2. Có tách DoS mitigation khỏi injection root-cause fix?
3. Có inventory anonymous/authenticated/webhook/worker sources?
4. Có biết legitimate burst distribution và SLA?
5. Có đo DB/CPU/memory/storage/network/LLM cost?
6. Có nhận diện expensive single-request workloads?
7. Có max input size, complexity và execution time riêng?
8. Có admission trước expensive body parsing/process/DB?
9. Có phân vai edge/gateway/app/worker policy?
10. Có bảo vệ critical paths khỏi bulk-job starvation?
11. Có xét alternative routes, batching, queue bypass?
12. Có per-actor, per-tenant và global capacity budgets?
13. Có phân biệt per-region và global limits?
14. Có policy ID/version/owner?
15. Có incident runbook cho quá tải?

### 46.2. Identity và fairness

16. Actor key lấy từ trusted authentication?
17. Tenant/API key ID đã được xác minh?
18. Anonymous requests có pre-auth protection?
19. Có trusted proxy chain và header normalization?
20. Có chống direct backend bypass?
21. Có test IPv4/IPv6, NAT và shared IP effects?
22. Có giảm false positives cho users hợp lệ?
23. Có tenant budget ngoài personal budget?
24. Có global budget cho DB/worker pool?
25. Client không thể tự khai cost/priority/plan?
26. Keys dùng route templates/opaque IDs?
27. Key length/cardinality/TTL được bounded?
28. Không log raw API keys/PII trong limiter state?
29. Có handling API key rotation/multi-account usage?
30. Có tránh lấy header hoặc query tùy ý làm key?

### 46.3. Thuật toán, storage và consistency

31. Thuật toán chọn đúng goals: burst/window/precision?
32. Có ghi unit, capacity/refill và reset semantics?
33. Có kiểm cost input nằm trong range hợp lệ?
34. Có xử lý cost vượt bucket capacity?
35. Có test sliding/fixed boundary?
36. Có xử lý clock skew/backwards time?
37. Shared state có atomic admission?
38. Có multi-replica concurrent requests test?
39. Có xác định overshoot tolerance?
40. Có shared/global coordinator hoặc regional allocation?
41. Có kiểm failover/replication behavior?
42. Có TTL/memory cleanup, hot-key controls?
43. Có xử lý state migration khi đổi policy?
44. Có quota reservation/settlement/refund?
45. Có idempotency và duplicate detection?
46. Multi-budget charge có atomic/refund policy?
47. Concurrency lease crash cleanup có hoạt động?
48. Có fencing nếu late worker có thể write?
49. Queue bounded theo tenant/global?
50. Có worker/job timeouts, bytes và CPU limits?

### 46.4. HTTP, clients và failure modes

51. 429/503/413/auth errors phân biệt đúng?
52. Có `Retry-After`/client guidance khi phù hợp?
53. Retry-After tính theo policy state, không raw input?
54. SDK có bounded backoff, jitter và deadline?
55. Có ngăn retry storm sau outage?
56. Non-idempotent operations có replay policy rõ?
57. Rate-limit responses có cache/privacy controls?
58. Không leak raw keys/counters/account existence?
59. Có operation-specific fail-open/closed/degraded policy?
60. Limiter store có timeouts/circuit breaker?
61. Có bounded emergency capacity nếu degraded?
62. Có alerts/metrics khi fallback kích hoạt?
63. Có positive tests cho legitimate traffic?
64. Có no-side-effect assertions cho denied requests?
65. AuthN/AuthZ không bị thay bằng limiter decision?

### 46.5. Injection-prone workloads

66. SQL vẫn parameterized và dynamic identifiers allowlisted?
67. NoSQL filters có typed schema/operator controls?
68. GraphQL có depth/fanout/alias/batch budgets?
69. DB statement timeout/pool/row limits?
70. Regex có literal/complexity/time safeguards?
71. Template/expression code/data boundary an toàn?
72. Shell/process có fixed executable/argv?
73. CLI có option/path authorization policy?
74. Upload có compressed/decompressed/parser limits?
75. RAG/LLM có tokens/tools/steps/spend budgets?
76. LLM tool executor có auth/approval/egress policy?
77. Background workers kiểm stored input at time-of-use?
78. Resource owner/tenant scope trước job creation?
79. Có safe output encoding và errors?
80. Cache/artifact storage có tenant isolation?

### 46.6. Test, rollout và monitoring

81. Có fake-clock unit tests và edge cases?
82. Có weighted cost/invalid policy tests?
83. Có distributed race/atomicity tests?
84. Có Redis/store outage/failover tests ở staging?
85. Có IP/proxy key spoof tests?
86. Có bounded load tests trên môi trường được phép?
87. Có queue crash/backlog/retry/idempotency tests?
88. Có metrics admitted/denied/store latency/errors?
89. Có downstream CPU/DB/queue/active-job metrics?
90. Metric labels/cardinality và retention được kiểm?
91. Có shadow/canary/full rollout plan?
92. Có rollback guard tránh reset/bypass?
93. Có review thresholds sau scale/model/route changes?
94. Có incident-to-policy feedback?
95. Có chứng cứ riêng cho “limiter pass” và “injection fixed”?

**Nghiệm thu:** mỗi mục quan trọng cần policy, code path, runtime configuration, test assertion, metrics hoặc runbook. Chỉ nhìn một dòng cấu hình `100/min` không đủ để biết key được xác thực, state atomic hay backend đã an toàn.

## 47. Bài tập thực hành

### Bài 1 — Rate limit khác quota

Một tenant được xuất 1.000 reports/ngày nhưng có thể tạo 100 jobs trong cùng giây.

**Yêu cầu:** thiết kế daily quota, burst limit, active jobs cap và bounded queue.

### Bài 2 — Fixed-window boundary

Limit 10 req/60 giây; client gửi 10 requests cuối phút và 10 đầu phút sau.

**Yêu cầu:** giải thích burst và khi nào cần sliding/token bucket.

### Bài 3 — Token bucket

Capacity 6, refill 2 tokens/giây, ban đầu đầy; ba calls cost 2 xảy ra tại t=0.

**Yêu cầu:** tính tokens tại t=0 và quyết định request cost 2 tại t=0.5 giây.

### Bài 4 — Weighted cost

`list_reports` cost 1, `export_pdf` cost 8, bucket capacity 12.

**Yêu cầu:** thử một sequence requests và tính admission; không cho client tự khai cost.

### Bài 5 — Sliding log

Limit 3 requests/10 giây, sự kiện t=0,3,8.

**Yêu cầu:** xét request t=9, t=11 theo cutoff convention.

### Bài 6 — Sliding counter

Previous count=40, current count=12, elapsed=15/60 giây.

**Yêu cầu:** tính estimate và giải thích sai số.

### Bài 7 — GCRA

Team muốn chuyển từ token bucket sang GCRA.

**Yêu cầu:** xác định arrival interval/tolerance và viết boundary/burst tests trước khi rollout.

### Bài 8 — Little's Law

Export trung bình 8 giây, arrival 4 request/giây.

**Yêu cầu:** tính average in-flight khi ổn định và thiết kế concurrency/bulkhead policy.

### Bài 9 — Multi-replica limiter

12 pods, mỗi pod limit 100 requests/phút cho cùng user.

**Yêu cầu:** thiết kế atomic shared-store limit và test tải qua nhiều pods.

### Bài 10 — Redis race

Code dùng `GET`, kiểm count rồi `INCR` rời.

**Yêu cầu:** phân tích race, thay bằng atomic script và kiểm TTL/window.

### Bài 11 — Redis failover

Một số acknowledged updates bị mất khi failover.

**Yêu cầu:** mô tả possible overshoot và các lớp downstream safeguards.

### Bài 12 — Forwarded header spoof

Client tự đổi `X-Forwarded-For` mỗi request.

**Yêu cầu:** thiết kế trusted proxy chain, direct-origin restriction và NAT fairness test.

### Bài 13 — Tenant fairness

Một tenant tạo 100 users và không user nào vượt personal limit.

**Yêu cầu:** thêm per-tenant/global budgets và metrics bảo vệ tenant khác.

### Bài 14 — GraphQL cost

Một request dùng aliases và deeply nested lists.

**Yêu cầu:** thiết kế AST complexity/depth/page/alias/batch controls và test N+1 resolvers.

### Bài 15 — SQL performance

API đã parameterize SQL nhưng cho page size rất lớn.

**Yêu cầu:** bổ sung row/byte/time/query-cost limits và performance regression.

### Bài 16 — ReDoS

Một request regex rất đắt được phép mỗi phút.

**Yêu cầu:** giải thích single-request DoS và đưa ra safe literal/regex engine + timeout/cost policy.

### Bài 17 — Decompression bomb

File zip nhỏ mở thành rất nhiều entries.

**Yêu cầu:** thiết kế compressed/decompressed/entry/depth/time/storage/concurrency bounds.

### Bài 18 — Agent runaway

Một LLM assistant gọi search và export tool liên tục.

**Yêu cầu:** thiết kế step/tool/token/spend limits cùng strict tool auth/approval.

### Bài 19 — Login enumeration

Password reset nhận nhiều attempts cho cùng target email.

**Yêu cầu:** thiết kế layered throttling, tránh account-existence oracle/hard lockout DoS.

### Bài 20 — Webhook retry storm

Partner retry hàng loạt events sau outage.

**Yêu cầu:** signature validation, idempotency, queue cap, partner limit và retry contract.

### Bài 21 — Store outage

Redis mất kết nối khi export requests tiếp tục tới.

**Yêu cầu:** chọn fail-policy, tính emergency budget trên nhiều pods và downstream guards.

### Bài 22 — HTTP 429

Server trả `Retry-After: 5` cho API mutation.

**Yêu cầu:** thiết kế SDK backoff/jitter/deadline và xử lý case mutation đã commit.

### Bài 23 — No-side-effect admission

Controller gọi `queue.add` trước khi kiểm rate limit.

**Yêu cầu:** sửa ordering và viết spy test xác nhận denied requests tạo zero jobs.

### Bài 24 — Concurrent reservations

Hai requests thấy còn 1 token và đều chạy.

**Yêu cầu:** atomic check-and-consume, idempotency/refund/settlement rules.

### Bài 25 — Adaptive limiter

Threshold tăng khi CPU thấp và giảm khi CPU cao.

**Yêu cầu:** thiết kế min/max, stability controls, canary và chống feedback loop từ client retries.

### Bài 26 — Metrics cardinality

Team muốn dùng full URL, raw email, API key làm metric labels.

**Yêu cầu:** thiết kế route template/bounded labels và private audit lookup.

### Bài 27 — Canary rollout

Shadow policy cho thấy 12% mobile users sẽ bị 429 khi mở app.

**Yêu cầu:** đánh giá legitimate burst, lựa chọn capacity/refill và SDK guidance.

### Bài 28 — Multi-tenant SaaS

Thiết kế limits cho search, PDF export, GraphQL và webhook cùng dùng shared DB.

**Yêu cầu:** liệt kê edge/app/tenant/global/cost/concurrency/idempotency/queue và authZ controls.

### Bài 29 — Injection incident

Một public endpoint có SQL injection và bị gọi hàng nghìn lần/phút.

**Yêu cầu:** phân biệt containment bằng limiter với root-cause patch dùng parameter binding và điều kiện đóng sự cố.

### Bài 30 — Review toàn diện

Hệ thống có token bucket Redis trả 429 đúng, nhưng report worker không timeout, queue vô hạn và API dùng raw SQL sort.

**Yêu cầu:** chỉ ra ba ranh giới còn thiếu và xây test plan xác minh.

## 48. Tổng kết

**Rate limiting** hạn chế lượng requests hoặc đơn vị công việc mà actor, tenant, API key hoặc endpoint có thể tạo trong một khoảng thời gian. Nó giúp giảm brute force, scraping, lặp lại những queries đắt, notification flooding và resource exhaustion. Tuy nhiên, **không có thuật toán giới hạn tần suất nào tự sửa SQL/NoSQL, shell, template, XSS hoặc prompt injection** nếu input chưa tin cậy vẫn trở thành cú pháp hoặc quyền.

Một thiết kế thực tế kết hợp **nhiều lớp, nhiều đơn vị**: edge protection trước auth, budgets theo trusted user/tenant/operation, weighted cost cho SQL/GraphQL/LLM, concurrency/bounded queues cho workers, input-size/time/complexity limits tại interpreters. Fixed window dễ triển khai nhưng có boundary burst; sliding log chính xác hơn theo window nhưng tốn memory; token bucket kiểm burst/refill; leaky bucket và GCRA hữu ích với nhịp phục vụ và policy mượt. Ở quy mô phân tán, atomic counters, consistency, time/TTL, failover và key-cardinality controls là những rủi ro vận hành cần chứng minh.

Rate limiting phải dựa trên **identity và cost do server xác minh**, không dùng client-supplied `X-Forwarded-For`, tenant, plan hay cost làm authority. Admission phải xảy ra trước expensive work; denied requests không được tạo side effects trái phép; clients cần bounded retry/backoff; datastore outage phải có fail-open/closed/degraded policy được review. Các test phải đi từ fake clock đến concurrency, proxy, queue và backend resource measurements.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, bài học quan trọng là phân biệt **giới hạn khả năng tiêu thụ tài nguyên** với **kiểm soát cách dữ liệu được diễn giải**. Parameter binding, typed schemas, contextual encoding, authorized tool execution và least privilege bảo vệ injection boundary; rate limiting, quota, timeout, concurrency và backpressure bảo vệ availability/fairness. Kết hợp cả hai nhóm mới giúp chống tấn công lặp lại mà vẫn duy trì trải nghiệm cho người dùng hợp lệ.
