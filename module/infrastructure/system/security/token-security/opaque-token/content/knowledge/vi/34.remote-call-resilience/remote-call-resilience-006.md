# Bulkhead trong lời gọi OAuth 2.0 opaque token introspection

> **Chương:** Remote call resilience  
> **Bài học:** Bulkhead  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu mẫu **Bulkhead** nhằm cô lập và giới hạn tài nguyên tiêu thụ bởi lời gọi **Resource Server → Authorization Server (AS) Token Introspection**. Biết phân biệt **semaphore bulkhead** và **thread-pool bulkhead**, chọn giới hạn đồng thời và hàng chờ có căn cứ, phối hợp timeout, circuit breaker, retry, caching, rate limiting và load shedding; triển khai một **OpaqueTokenIntrospector decorator** có kiểm soát; kiểm thử overload, AS outage, revocation, multi-issuer và cơ chế **fail closed** để bảo đảm sự cố ở AS không trở thành sự cố toàn API hoặc lỗ hổng xác thực.

## 1. Vấn đề: một lời gọi xác thực từ xa có thể làm nghẽn cả API

Trong OAuth 2.0, **opaque access token** là chuỗi token mà Resource Server (RS) thường không thể tự kiểm tra chữ ký/claims theo cách tự xác minh JWT. Để quyết định token có đang hoạt động và có những metadata nào, RS gọi **OAuth 2.0 Token Introspection Endpoint** của AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

Ví dụ:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Một Resource Server Spring Security có thể thực hiện:

~~~text
Client -> orders-api
       -> BearerTokenAuthenticationFilter
       -> OpaqueTokenIntrospector
       -> HTTPS POST /oauth2/introspect đến AS
       -> AS trả active/scope/aud/exp
       -> tạo principal
       -> authorize request
~~~

Khi AS khỏe, mỗi introspection có thể hoàn thành nhanh. Nhưng nếu AS đột ngột chậm do database, DNS, network, connection pool hoặc overload, mỗi request đến RS có thể giữ **Servlet request thread**, HTTP connection, bộ nhớ và hàng chờ trong suốt thời gian chờ.

### 1.1. Tình huống mất sức chứa

Giả sử một instance orders-api có:

- 200 worker threads phục vụ HTTP requests.
- 100 requests/s cần kiểm opaque token bằng introspection.
- AS bình thường phản hồi 50 ms.
- Khi gặp sự cố, AS phản hồi sau 5 giây hoặc timeout.

Ở trạng thái bình thường, mức đồng thời trung bình do introspection khoảng:

~~~text
100 requests/s x 0,05 s = 5 calls đồng thời
~~~

Khi AS chậm 5 giây, nếu tải giữ nguyên:

~~~text
100 requests/s x 5 s = 500 calls có thể đang chờ
~~~

Con số 500 là **nhu cầu đồng thời lý thuyết trong trạng thái chưa bị giới hạn**, lớn hơn khả năng 200 worker threads. Khi ứng dụng bị nghẽn, các request không cần introspection (như health endpoint, luồng nội bộ hoặc APIs khác) cũng có thể bị ảnh hưởng.

**Bulkhead giới hạn số tác vụ introspection được phép đồng thời chiếm tài nguyên**, để dependency gặp sự cố không kéo sập toàn bộ khả năng phục vụ của RS.

### 1.2. Điều Bulkhead không giải quyết

Bulkhead **không làm AS nhanh hơn**, không xác thực token thay AS, không tự phục hồi database của AS, không bảo đảm mọi Client đều được phục vụ, và **không cho phép bỏ qua kiểm tra token** khi hết chỗ.

Nó kiểm soát **mức thiệt hại lan truyền** và áp dụng cơ chế từ chối sớm/bounded waiting thay vì nhận thêm công việc vô hạn.

## 2. Định nghĩa Bulkhead và trực giác “khoang kín”

**Bulkhead** là mẫu resilience chia năng lực xử lý thành các ngăn giới hạn. Khi một nhóm công việc gặp sự cố hoặc dùng quá nhiều tài nguyên, nhóm đó không được chiếm hết năng lực của toàn bộ ứng dụng.

Tương tự tàu thủy có vách ngăn: một khoang bị ngập không làm nước tràn ngay sang mọi khoang khác.

~~~mermaid
flowchart LR
    A["Requests tới Resource Server"] --> B{"Loại công việc"}
    B --> C["API không phụ thuộc introspection"]
    B --> D["Opaque token introspection"]
    D --> E["Bulkhead: 32 concurrent slots"]
    E --> F["AS HTTP connection pool"]
    F --> G["Authorization Server"]
    E -->|"Hết slot"| H["Reject validation attempt / load shed"]
    C --> I["Các tài nguyên được dự trữ"]
    H --> J["Không tạo authenticated principal"]
~~~

**Bất biến quan trọng:** khi bulkhead đầy, request có token **chưa được xác minh** không được tiếp tục như đã authenticated.

### 2.1. Cô lập cái gì?

Bulkhead có thể cô lập:

1. Số **concurrent introspection calls**.
2. Số **request threads** bị giữ bởi lời gọi blocking.
3. Số connections dùng để gọi AS.
4. Hàng chờ chấp nhận request tới dependency.
5. Năng lực theo issuer, endpoint, tenant hoặc loại workload.
6. Năng lực của một thư viện HTTP client hoặc executor chuyên biệt.

Không phải hệ thống nào cũng cần đủ sáu lớp. Chọn **tài nguyên đang có nguy cơ bị cạn** và xác định giới hạn ở boundary đúng.

### 2.2. Mục tiêu đúng

Một mục tiêu hợp lý:

> Khi AS introspection bị chậm hoặc trả lỗi, orders-api chỉ cho phép tối đa N validation calls hoạt động đồng thời, có thể từ chối phần dư nhanh chóng, vẫn giữ tài nguyên cho những hoạt động quan trọng khác và không cấp quyền cho token chưa được xác minh.

### 2.3. Bulkhead không phải authorization policy

Giới hạn “32 calls” không nói token valid hay invalid. Nó chỉ nói có còn sức chứa để kiểm tra token hay không. **Khả năng có permit và khả năng được xác thực là hai trạng thái khác nhau.**

## 3. Vị trí Bulkhead trong opaque-token Resource Server

Một hệ thống Spring Security Servlet thường có luồng:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant B as Bulkhead decorator
    participant I as Standard OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext

    C->>R: Authorization: Bearer opaque-token
    R->>B: introspect(rawToken)
    B->>B: Acquire bounded permit
    alt Có permit
        B->>I: delegate.introspect(rawToken)
        I->>A: HTTPS POST introspection
        A-->>I: active, scope, aud, exp
        I-->>B: Verified principal / exception
        B->>B: Release permit
        B-->>R: Principal / propagated exception
        R->>S: Set Authentication if verified
    else Không có permit
        B-->>R: Capacity unavailable error
        Note over R,S: Không tạo principal
    end
    R-->>C: HTTP outcome theo policy
~~~

### 3.1. Bulkhead thường bọc introspector

Trong Spring Security, một cách tự nhiên là dùng **Decorator Pattern**:

~~~java
public final class BulkheadOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Acquire resource capacity.
        // Call trusted delegate.
        // Release capacity on all paths.
        // Return only a verified principal.
    }
}
~~~

Đây là khung ý tưởng; implementation thực tế ở các mục sau.

### 3.2. Vì sao bọc delegate chuẩn thay vì viết lại AS client?

**SpringOpaqueTokenIntrospector** (hoặc implementation introspection đáng tin tương đương theo version) chịu trách nhiệm HTTP introspection/claim mapping. Bulkhead decorator chỉ quyết định **được phép bắt đầu lời gọi hay không**.

Điều này giảm code security-sensitive và làm unit tests xác định được: có permit thì delegate gọi; hết permit thì delegate không gọi; mọi permit đã lấy đều phải được trả.

### 3.3. Không tạo principal fallback

Một lỗi nghiêm trọng:

~~~java
if (bulkheadIsFull()) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

Nếu AS bị chậm hoặc attacker làm bulkhead đầy, bất kỳ token giả nào cũng có thể được cấp quyền. Đây là **authentication bypass**, không phải resilience.

## 4. Hai kiểu Bulkhead phổ biến

Hai phương án dễ gặp là **semaphore bulkhead** và **thread-pool bulkhead**.

| Tiêu chí | Semaphore bulkhead | Thread-pool bulkhead |
|---|---|---|
| Tài nguyên giới hạn chính | Số đoạn code đang chạy đồng thời | Threads, queue và in-flight tasks trên executor |
| Bản chất | Permit trước lời gọi | Giao tác vụ cho executor riêng |
| Caller thread | Thường vẫn bị block khi delegate blocking | Có thể không block caller nếu async API thật |
| Hàng chờ | Không có hoặc wait rất ngắn | Có thể có bounded queue |
| Độ phức tạp | Thấp, phù hợp synchronous decorator | Cao hơn, cần xác định timeout/cancellation |
| Với Servlet/OpaqueTokenIntrospector đồng bộ | Thường dễ triển khai | Không tự tạo async end-to-end chỉ bằng wrapper |
| Với WebFlux/reactive | Cần reactive operator/adapter phù hợp | Dùng reactive concurrency/scheduler design |
| Rủi ro | Permit leak, caller thread vẫn block | Queue growth, thread exhaustion, context propagation |
| Failure mode khi đầy | Reject/fail fast | Reject khi queue/executor đạt giới hạn |

### 4.1. Semaphore bulkhead

Một **Semaphore(N)** cho tối đa N thực thi đồng thời trong đoạn được bảo vệ:

~~~text
Introspection slots: N=3

request A -> permit -> call AS
request B -> permit -> call AS
request C -> permit -> call AS
request D -> no permit -> reject quickly
~~~

Khi A kết thúc, permit trả lại; request mới có thể tiếp tục.

### 4.2. Thread-pool bulkhead

Một pool riêng, ví dụ 8 worker threads + bounded queue 16, có thể cô lập các blocking tasks khỏi executor khác, **nếu** toàn bộ luồng gọi được thiết kế phù hợp.

~~~text
Calls arriving
  -> dedicated executor (8 workers)
  -> bounded queue (16)
  -> overflow -> reject
~~~

Nếu Servlet handler **vẫn gọi Future.get() để chờ đồng bộ**, request thread vẫn bị giữ; chỉ đặt code lên executor khác không có nghĩa bạn đã giải phóng Servlet threads.

### 4.3. Lựa chọn cho OpaqueTokenIntrospector đồng bộ

Với một Spring MVC Resource Server dùng **OpaqueTokenIntrospector.introspect(String)** đồng bộ, **semaphore bulkhead + HTTP connect/read timeouts + bounded connection pool** là điểm khởi đầu dễ hiểu và dễ test.

Nếu muốn có cách xử lý bất đồng bộ đúng nghĩa, cần đánh giá toàn bộ request/security chain và thư viện reactive/async được hỗ trợ, không chỉ thêm một thread pool rồi block chờ.

## 5. Little’s Law: hiểu concurrency trước khi chọn giới hạn

Một ước lượng hữu ích là:

\[
L \approx \lambda \times W
\]

trong đó:

- **L**: số introspection requests đang xử lý trung bình.
- **λ**: tốc độ yêu cầu introspection **được đưa vào hệ thống** (calls/s), không nhất thiết bằng tổng API RPS.
- **W**: thời gian mỗi lời gọi ở dependency (giây).

### 5.1. Ví dụ tính tải

Giả sử một instance orders-api nhận:

~~~text
API requests/sec:                      300
Tỉ lệ requests thật sự cần AS lookup:  40%
Introspection calls/sec:               120
Average AS latency:                    80 ms = 0,08 s
~~~

Khi ổn định:

~~~text
Expected average concurrent calls:
120 x 0,08 = 9,6 calls
~~~

Nếu AS chậm lên 0,8 giây:

~~~text
120 x 0,8 = 96 concurrent calls (nếu không có giới hạn)
~~~

Một bulkhead với **maxConcurrentCalls=24** giới hạn số call đang chạy, tránh để nhu cầu 96 calls đồng thời tràn vào pool.

### 5.2. Những điểm phải cẩn thận

Little’s Law áp dụng cho trung bình của một hệ ổn định; nó **không dự đoán trực tiếp tail latency, burst hoặc hiệu quả hàng chờ**. Trong overload bị giới hạn, arrivals dư phải chờ/từ chối thay vì tất cả trở thành in-flight calls.

Khi chọn N, cần đo:

- p50/p95/p99 latency introspection.
- Peak calls/s trên **một RS replica**.
- Tỷ lệ token cache hit/miss.
- Concurrency budget AS cấp cho mỗi client/RS.
- HTTP client connection pool.
- Servlet threads/CPU/memory.
- Số retries có thể khuếch đại tải.

### 5.3. Sizing là quyết định kiến trúc, không một hằng số “chuẩn”

**N=24** chỉ là ví dụ. Với RS khác, AS capacity khác hoặc nhiều replicas, 24 có thể quá nhỏ hoặc quá lớn. Cần load test và quản trị ngân sách đồng thời toàn hệ thống.

## 6. Mối quan hệ Bulkhead với các cơ chế resilience khác

| Cơ chế | Câu hỏi giải quyết | Không thay thế điều gì |
|---|---|---|
| **Bulkhead** | Được phép có bao nhiêu calls đồng thời? | Không làm network call nhanh hơn |
| **Timeout** | Chờ tối đa bao lâu trước khi coi call thất bại? | Không tự giới hạn số calls mới |
| **Circuit Breaker** | Có nên ngừng gọi dependency đang hỏng tạm thời? | Không tự cô lập tài nguyên theo concurrency |
| **Retry** | Khi lỗi tạm thời, có nên gọi lại? | Không tăng AS capacity, dễ gây bão |
| **Rate Limiter** | Cho bao nhiêu calls bắt đầu mỗi đơn vị thời gian? | Không giới hạn concurrent calls nếu latency tăng |
| **Cache** | Có thể tái sử dụng verified result còn hạn không? | Không bảo đảm revocation tức thời |
| **Load shedding** | Khi quá tải, request nào phải bị từ chối sớm? | Không xác minh token |
| **Connection pool** | Có bao nhiêu HTTP connections? | Không thay thế authentication policy |

### 6.1. Timeout và Bulkhead phải đi cùng nhau

Nếu có N permits nhưng HTTP client treo vô hạn, N permits có thể bị chiếm mãi. Vì vậy cần **connect timeout, response/read timeout và deadline tổng** phù hợp.

Bulkhead không giết lời gọi bị treo. Timeout không tự bảo đảm thread đã bị hủy hoặc socket được giải phóng; implementation HTTP client cần được kiểm thử.

### 6.2. Circuit Breaker không thay Bulkhead

Breaker có thể mở khi AS liên tục lỗi và từ chối lời gọi mới trong một khoảng thời gian. Nhưng trong giai đoạn AS chậm **trước khi breaker mở**, hàng chục/hàng trăm requests vẫn có thể dồn vào. Bulkhead giới hạn ngay concurrent work.

### 6.3. Retry có thể phá Bulkhead nếu đặt sai

Nếu mỗi token validation tự retry 3 lần, calls/s tới AS có thể tăng mạnh khi AS đang chậm. Chỉ retry có điều kiện khi lỗi transient, số lần nhỏ, có deadline và backoff/jitter; **không retry active=false hoặc token invalid**.

Một request bị bulkhead reject thường không nên ngay lập tức retry trong cùng request nhiều vòng, vì dễ khuếch đại overload.

### 6.4. Cache giảm demand nhưng tăng revocation lag

Một positive cache ngắn làm giảm số calls tới AS, nên có thể giảm áp lực lên bulkhead. Nhưng cache entry phải được tạo từ **verified token + policy-valid metadata**, TTL không vượt exp/revocation budget và không được tự kéo dài do AS outage.

## 7. Bulkhead không được làm thay đổi quy tắc xác thực

Ba kết quả phải tách biệt:

1. **Token invalid:** AS xác nhận inactive/expired hoặc RS policy xác định token không hợp lệ.
2. **Token valid:** delegate/AS xác minh và RS policy chấp nhận.
3. **Validation unavailable:** Không có capacity, AS timeout, network/TLS lỗi hoặc introspection caller không được phép.

**Bulkhead full thuộc nhóm 3**, không thuộc nhóm 1 và không bao giờ thuộc nhóm 2.

### 7.1. Fail closed nghĩa là gì?

Khi một access token chưa được xác minh và bulkhead không có slot:

- Không tạo OAuth2AuthenticatedPrincipal.
- Không tạo Authentication với isAuthenticated=true.
- Không đặt identity/authorities từ HTTP headers.
- Không bỏ qua scope/audience checks.
- Không xử lý nghiệp vụ như request đã authenticated.
- Có thể phản hồi lỗi hạ tầng theo policy và ghi metrics an toàn.

### 7.2. 401, 403 và unavailable

| Nguyên nhân | Ý nghĩa | Hành vi |
|---|---|---|
| Không có Bearer token ở protected route | Chưa xác thực | 401 challenge thường gặp |
| AS active=false | Token invalid | 401 invalid_token thường gặp |
| Token đúng nhưng thiếu scope | Không đủ quyền | 403 insufficient_scope |
| Token đúng nhưng sai tenant | Domain deny | 403 hoặc deny policy |
| Bulkhead full | RS chưa thể xác minh token mới | Fail closed; lỗi capacity/availability |
| AS timeout/5xx | Dependency unavailable | Fail closed, lỗi hạ tầng |
| AS từ chối RS caller | Misconfiguration/identity failure | Không tạo principal |

**HTTP 503** có thể phù hợp với service unavailable, nhưng không khẳng định mọi Spring Security exception mặc định thành 503. Cần thiết kế và integration test **AuthenticationEntryPoint/exception handler** tương ứng. Không vì muốn đúng status mà trả Authentication thành công.

### 7.3. Không bắt lỗi rồi xem như token expired

Nếu AS đang khỏe nhưng Bulkhead full, user có thể sở hữu token hoàn toàn hợp lệ. Ghi lỗi **bulkhead_rejected** hoặc **validation_capacity_exhausted** khác **inactive_token** để không gây hiểu nhầm cho Client và vận hành.

## 8. Đặt Bulkhead ở đâu so với cache và validation policy?

Với một opaque Resource Server, thường có **standard introspector**, **policy decorator** (aud, exp, token class) và **cache**.

### 8.1. Chỉ giới hạn network calls thực sự

~~~text
AudiencePolicy(
    Cache(
        Bulkhead(
            StandardIntrospector
        )
    )
)
~~~

Diễn giải:

1. Nếu cache hit verified metadata còn hạn, không gọi AS và không chiếm permit cho remote call.
2. Nếu cache miss, cố lấy Bulkhead permit trước khi gọi standard introspector.
3. Policy ngoài cùng vẫn chạy sau cache hit, bảo đảm audience/exp policy mới có cơ hội áp trên kết quả cũ.

Đây là **mô hình kiến trúc**, không phải API Spring hoặc Resilience4j mặc định. Cache phải gắn đúng issuer/resource/AS caller và không giữ result đã hết hạn.

### 8.2. Bulkhead ngoài cache

~~~text
Bulkhead(
    Cache(
        StandardIntrospector
    )
)
~~~

Cách này giới hạn **mọi lời gọi introspector**, kể cả cache hit. Nó có thể hữu ích để bảo vệ CPU/cache infrastructure nếu chính chúng là bottleneck, nhưng **làm tốn permits cho request không gọi AS**, có thể giảm throughput không cần thiết.

### 8.3. Nếu có retries

Ví dụ:

~~~text
Retry(
    Bulkhead(
        StandardIntrospector
    )
)
~~~

Mỗi attempt phải lấy permit; nhưng một request có thể xếp thêm attempts khi AS đã nghẽn. Đặt retry có số lần/total deadline và điều kiện cụ thể; cân nhắc **không retry** trong đường authentication ở phần lớn API khi không đủ ngân sách thời gian và capacity.

### 8.4. Cache outermost có thể làm policy cũ tồn tại

~~~text
Cache(
    Policy(
        Bulkhead(
            StandardIntrospector
        )
    )
)
~~~

Nếu cache giữ principal đã qua policy v1, đổi sang policy v2 có thể vẫn dùng principal v1 cho tới invalidation. Cache phải namespace theo policy version hoặc được xóa khi đổi rules.

## 9. Cần cô lập theo dimension nào?

Một semaphore chung cho **toàn bộ AS calls** có thể bảo vệ JVM, nhưng cũng tạo **noisy-neighbor** giữa các issuer hoặc workload.

### 9.1. Per-AS / per-issuer bulkhead

Nếu RS tin **AS-A** và **AS-B**:

~~~text
AS-A: 12 concurrent permits
AS-B: 12 concurrent permits
Reserved shared capacity: theo thiết kế
~~~

AS-A bị timeout sẽ không tiêu hết permits của AS-B. Nhưng vẫn phải tính **tổng giới hạn** để JVM/HTTP client không bị cạn tài nguyên.

### 9.2. Per-tenant/per-client fairness

Một tenant phát hàng nghìn token mới có thể khiến những tenant khác không còn slot. Có thể phân luồng theo tenant hoặc trusted client class, kết hợp:

- Global concurrency cap.
- Per-class/per-tenant cap hoặc weighted fair queue.
- Rate limit ở ingress.
- Bounded queue, không chờ vô hạn.
- Admission control dựa trên **trusted identity/context**.

**Không tạo một semaphore vô hạn theo mỗi tenant_id do Client gửi**. Kẻ tấn công có thể tạo hàng triệu tenants giả làm đầy bộ nhớ hoặc chiếm dụng bộ hạn chế.

### 9.3. Per-endpoint isolation

AS có thể có endpoints introspection, userinfo, discovery, token acquisition. Không nên để introspection overload chiếm hết HTTP pool cho tác vụ phục hồi/health quan trọng nếu sử dụng chung client.

### 9.4. Per-RS replica và ngân sách toàn cluster

Một bulkhead local với N=24 trên 10 replicas có thể tạo tới **240 concurrent calls** tới AS. Nếu AS chỉ chịu 100, tăng replicas có thể làm AS sập nhanh hơn.

Cần quan sát giới hạn **per-instance và cluster-wide**, dùng AS-side admission control và rate limits, không chỉ cấu hình mỗi JVM.

## 10. Hàng chờ: có nên cho request đợi permit?

Một **Semaphore bulkhead** có thể:

- **Fail fast:** tryAcquire() không chờ.
- **Bounded wait:** chờ tối đa vài milliseconds.
- **Unbounded wait:** chờ cho tới khi có permit — **không khuyến nghị** cho đường xác thực bị overload.

### 10.1. Lý do nên hạn chế queue

Mỗi request đang chờ vẫn tiêu tài nguyên: Servlet thread, memory, TCP socket, time budget và có thể cả upstream proxy slot.

Một hàng chờ dài làm p99 latency tệ hơn ngay cả sau khi AS hồi phục; request cũ có thể đã bị Client hủy hoặc hết deadline.

### 10.2. Quy tắc deadline

~~~text
total_authentication_budget
  >= permit_wait_budget
   + HTTP_connect_budget
   + AS_response_budget
   + framework_overhead
~~~

Không cấu hình tổng thời gian của các giai đoạn **vượt client/proxy deadline** mà không có chính sách cancellation.

### 10.3. Khi nào dùng bounded wait?

Với traffic bursts rất ngắn và AS khỏe, chờ 1–10 ms có thể giảm rejection. Nhưng cần đo tail latency, không lấy 10 ms làm mặc định phổ quát. Với requests nhạy cảm và hệ thống đang quá tải, **fail fast** có thể tốt hơn.

### 10.4. Queue không tăng năng lực AS

Một queue lớn chỉ **dời thời điểm lỗi** và tích lũy công việc. Nếu arrival rate liên tục lớn hơn service rate, không có kích thước queue hữu hạn nào giải quyết được overload lâu dài.

## 11. Code Java: Semaphore Bulkhead bọc OpaqueTokenIntrospector

Cách minh họa trực tiếp nhất cho Spring Security **Servlet Resource Server** là một decorator sử dụng **java.util.concurrent.Semaphore**. Nó giới hạn số lần gọi **delegate.introspect(token)** diễn ra đồng thời trong **một JVM instance**.

### 11.1. Implementation fail-fast

~~~java
package example.security;

import java.util.Objects;
import java.util.concurrent.Semaphore;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SemaphoreBulkheadOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Semaphore permits;

    public SemaphoreBulkheadOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException(
                    "maxConcurrentCalls must be positive");
        }
        this.delegate = Objects.requireNonNull(delegate);
        this.permits = new Semaphore(maxConcurrentCalls, true);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (!permits.tryAcquire()) {
            // Khong phai invalid token: RS khong du capacity.
            throw new OAuth2IntrospectionException(
                    "Token introspection capacity unavailable");
        }

        try {
            // Quan trong: delegate xac minh token qua AS.
            return delegate.introspect(token);
        } finally {
            // Du delegate tra principal hay throw, permit deu duoc tra.
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

### 11.2. Vì sao sử dụng try/finally?

Khi AS trả active=false, delegate có thể ném **BadOpaqueTokenException**. Khi AS timeout, delegate có thể ném một loại introspection/network exception. Cả hai trường hợp đều cần **release permit**.

Sai:

~~~java
permits.acquire();
OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
permits.release(); // khong bao gio chay neu delegate throw
return p;
~~~

Permit leak làm số available permits giảm dần về 0; về lâu dài mọi request mới bị chặn dù AS đã khỏe.

### 11.3. Vì sao constructor tạo Semaphore một lần?

Một lỗi không hiệu quả:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    Semaphore newSemaphore = new Semaphore(32);
    // Moi request co 32 permits rieng -> khong co global limit.
}
~~~

Semaphore phải được **chia sẻ giữa các request trong phạm vi muốn cô lập**. Dùng một Spring bean singleton (hoặc một bulkhead registry theo issuer) thay vì tạo mới cho mỗi request.

### 11.4. Tại sao dùng fair=true?

**Semaphore(maxConcurrentCalls, true)** có chính sách fairness khi các threads đang chờ. Tuy nhiên, với **tryAcquire() không chờ**, fairness không bảo đảm thứ tự đến tuyệt đối. Ví dụ chỉ minh họa quản lý đồng thời; nếu cần fairness theo tenant/client, phải thiết kế admission scheduling khác.

### 11.5. Ngoại lệ ở đây có nghĩa gì?

**OAuth2IntrospectionException("... capacity unavailable")** thể hiện không thể thực hiện xác minh mới vì sức chứa cục bộ. Nó **không** khẳng định AS trả active=false. Cần phân loại lỗi ở observability/error mapping, nhất là nếu Spring authentication provider bọc exception thành loại khác.

**Không khẳng định exception này tự sinh HTTP 503.** Kiểm tra behavior trên Spring Security version thực tế và thiết kế AuthenticationEntryPoint/handler phù hợp. Dù trả mã nào, không tạo trusted principal mới.

### 11.6. Một nhược điểm quan trọng

Lời gọi delegate vẫn **blocking** trên request thread. Semaphore chỉ đảm bảo không quá N threads *đồng thời gọi AS*; nó không tự đảm bảo các request còn lại không chiếm Servlet threads trong khi chờ. Vì thế ví dụ chọn **fail fast**, không có permit queue vô hạn.

## 12. Có nên cho chờ permit ngắn?

Với lượng truy cập theo burst, một khoảng đợi hữu hạn nhỏ có thể hữu ích. Cần hiểu sự khác nhau giữa **chờ vào Bulkhead** và **HTTP timeout**.

### 12.1. Biến thể bounded wait

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public OAuth2AuthenticatedPrincipal introspect(String token) {
    boolean acquired;

    try {
        acquired = permits.tryAcquire(
            5, TimeUnit.MILLISECONDS);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new OAuth2IntrospectionException(
                "Introspection admission interrupted");
    }

    if (!acquired) {
        throw new OAuth2IntrospectionException(
                "Introspection concurrency limit reached");
    }

    try {
        return delegate.introspect(token);
    } finally {
        permits.release();
    }
}
~~~

Đây là **biến thể của phương thức** trong class mục 11, không chép nguyên vào class cùng lúc với phương thức cũ. Khoảng chờ **5 ms** chỉ là ví dụ để thấy API tryAcquire(timeout); production cần dựa trên p99 và deadline.

### 12.2. Vì sao khôi phục interrupt flag?

Một interrupted request thread có thể đang bị hủy vì shutdown/cancellation. Nếu bắt InterruptedException mà không gọi Thread.currentThread().interrupt(), tầng trên không biết interrupt đã xảy ra.

### 12.3. Có nên dùng acquire() không giới hạn?

Không. **acquire()** không có deadline có thể khiến hàng trăm Servlet threads chờ permit khi AS chậm. Nó giảm calls tới AS nhưng không cô lập request threads tốt.

### 12.4. Xác định deadline tổng

Một request cần có budget thời gian tổng:

~~~text
Client/ingress deadline
    > admit wait + connect timeout + response timeout + overhead
~~~

Nếu retry, phải tính tất cả attempts trong cùng deadline. Một timeout ở ingress không tự hủy được mọi blocking thread ở RS, nên cần kiểm cancellation/HTTP client behavior.

## 13. Cấu hình Spring Security với Bulkhead decorator

Một Resource Server có thể dùng standard HTTP introspector làm delegate.

### 13.1. Cấu hình application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET

security:
  introspection:
    max-concurrent-calls: 24
    required-audience: orders-api
~~~

**security.introspection** là namespace **ứng dụng tự định nghĩa**, không phải property tự động của Spring Security. Cần bind với @ConfigurationProperties hoặc cơ chế config khác. Không commit secret thật.

### 13.2. Bean tạo delegate và decorator

~~~java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenValidationConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new SemaphoreBulkheadOpaqueTokenIntrospector(
                standard, settings.maxConcurrentCalls());
    }
}
~~~

Ví dụ giả định một **IntrospectionSettings** do ứng dụng định nghĩa:

~~~java
record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret,
    int maxConcurrentCalls) {}
~~~

Đây không phải built-in class của Spring. Production cần binding/validation và secret injection rõ. Builder của SpringOpaqueTokenIntrospector khả dụng ở một số phiên bản Spring Security mới; với phiên bản khác phải đối chiếu Javadoc/BOM.

### 13.3. SecurityFilterChain cho opaque Bearer

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

Đoạn này dùng imports Spring Security/HttpMethod tương ứng. **Health endpoint** cần giới hạn thông tin trả ra; tách readiness/liveness theo hạ tầng, không vô tình public hóa management endpoints khác.

### 13.4. Tránh tạo nhiều beans cùng kiểu

Nếu bạn export cả bean **standard** và **bulkheadWrapper** cùng kiểu OpaqueTokenIntrospector, Spring có thể không biết chọn bean hoặc một chain dùng bean khác. Nên export **một bean cuối cùng** hoặc explicit wiring có test.

### 13.5. Chính sách aud/exp vẫn cần

Semaphore bulkhead **chỉ giới hạn concurrent calls**. Nó không tự kiểm token audience, expiration, tenant, sender proof. Một hệ thống production thường cần kết hợp thêm policy decorator hoặc AS contract đảm bảo các điều kiện này.

Ví dụ composition:

~~~text
AudienceExpiryPolicy(
    SemaphoreBulkhead(
        SpringOpaqueTokenIntrospector
    )
)
~~~

Đây là mô hình, không phải API Spring. Cache, nếu có, cần đặt hợp lý và giữ policy freshness.

## 14. Resilience4j Bulkhead cho introspection

Ngoài Java Semaphore, hệ sinh thái Java có thư viện **Resilience4j** hỗ trợ Bulkhead với metrics, registry và cấu hình.

### 14.1. Semaphore Bulkhead API

Một ví dụ với Resilience4j 2.x-style API:

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class Resilience4jBulkheadIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Bulkhead bulkhead;

    public Resilience4jBulkheadIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;

        BulkheadConfig config = BulkheadConfig.custom()
            .maxConcurrentCalls(24)
            .maxWaitDuration(Duration.ZERO)
            .build();

        this.bulkhead = Bulkhead.of("oauth-introspection", config);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Supplier<OAuth2AuthenticatedPrincipal> guarded =
            Bulkhead.decorateSupplier(
                bulkhead,
                () -> delegate.introspect(token));

        try {
            return guarded.get();
        } catch (BulkheadFullException capacity) {
            // Do not wrap as BadOpaqueTokenException.
            throw new OAuth2IntrospectionException(
                "Introspection capacity unavailable");
        }
    }
}
~~~

### 14.2. Cơ chế của Resilience4j

- **maxConcurrentCalls**: số lời gọi đồng thời tối đa trong instance Bulkhead.
- **maxWaitDuration**: thời gian tối đa đợi permit; ZERO nghĩa là từ chối ngay.
- **BulkheadFullException**: reject vì không có capacity.
- **DecorateSupplier**: bọc lời gọi synchronous, release permits khi thực thi kết thúc.

### 14.3. Phạm vi ứng dụng

Code minh họa tạo một Bulkhead trong constructor bean singleton, do đó các requests chung instance chia cùng capacity. Nếu tạo một Resilience4j Bulkhead **trong introspect() mỗi lần**, không giới hạn được toàn bộ workload.

### 14.4. Dependency

Sử dụng artifact **resilience4j-bulkhead** hoặc Resilience4j Spring Boot integration phù hợp phiên bản Spring Boot/Java; không chọn version dựa trên một ví dụ không khớp BOM. Để dùng **Actuator/Micrometer/Resilience4j metrics**, tích hợp và cấu hình riêng theo thư viện.

### 14.5. Declarative annotation không tự hoạt động trong mọi trường hợp

Một số dự án dùng **@Bulkhead** với Spring AOP. Nhưng self-invocation, proxying, thứ tự decorators và cách **OpaqueTokenIntrospector bean** được gọi có thể khiến annotation không chạy như tưởng tượng.

Với đường authentication an toàn, hãy **test hành vi overload thực tế**, không chỉ kiểm class có annotation.

### 14.6. Khi nào dùng ThreadPoolBulkhead của Resilience4j?

ThreadPoolBulkhead thích hợp với tác vụ được thiết kế bất đồng bộ (CompletionStage hoặc API thích hợp), có queue và executor riêng. **OpaqueTokenIntrospector synchronous không thành non-blocking** chỉ vì nó được submit vào executor rồi caller chờ get(). Với WebFlux, dùng reactive-specific integration và kiểm backpressure/thread scheduling.

## 15. Cấu hình Resilience4j và phạm vi metrics

Nếu dùng Resilience4j Spring Boot integration hỗ trợ cấu hình bulkhead, một ví dụ mô tả:

~~~yaml
resilience4j:
  bulkhead:
    instances:
      oauthIntrospection:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
~~~

**Điểm quan trọng:** Đoạn cấu hình YAML chỉ có tác dụng khi ứng dụng thực sự tạo hoặc inject **Bulkhead named oauthIntrospection** từ registry/auto-configuration và dùng instance đó để decorate introspection calls. Nếu code mục 14 gọi trực tiếp **Bulkhead.of(...)** bằng config hardcode khác, YAML này **không tự thay đổi instance đó**.

### 15.1. Dùng registry để chia sẻ cấu hình

Một cách quản trị:

~~~java
BulkheadConfig config = BulkheadConfig.custom()
    .maxConcurrentCalls(24)
    .maxWaitDuration(Duration.ZERO)
    .build();

BulkheadRegistry registry = BulkheadRegistry.of(config);
Bulkhead introspectionBulkhead =
        registry.bulkhead("oauthIntrospection");
~~~

Cần import **io.github.resilience4j.bulkhead.BulkheadRegistry** và giữ một registry/instance dùng chung. Khi config từ Spring Boot được bind vào registry thật, hãy kiểm bean wiring và effective values qua tests/metrics.

### 15.2. Đừng lẫn cấu hình per-instance với per-cluster

Resilience4j Bulkhead trên từng JVM không biết toàn bộ cluster có bao nhiêu replicas. 20 replicas x 24 slots có thể tạo 480 concurrent calls. AS nên có quota/rate/concurrency controls riêng hoặc cluster budgeting.

### 15.3. Bulkhead events

Có thể theo dõi permitted/rejected/finished calls và current available permits. Tên metrics cụ thể phụ thuộc Resilience4j/Micrometer integration; tránh phát biểu một metric name là mặc định trên mọi version.

### 15.4. Không đưa token vào bulkhead name

Sai:

~~~text
bulkhead-name = "introspection-" + rawAccessToken
~~~

Tạo cardinality vô hạn và leak credential. Dùng tên tĩnh theo **trusted AS/issuer/service class**, không raw token.

### 15.5. Kiểm soát exception mapping

Khi BulkheadFullException bị catch và chuyển sang OAuth2IntrospectionException, thông tin “capacity exhausted” có thể bị framework bọc thêm. Đừng chỉ dựa vào exception class ở tầng controller để quyết định 503; hãy cấu hình và test toàn bộ HTTP authentication flow.

## 16. Timeouts, HTTP connection pool và thread pool

Một Bulkhead riêng không bảo vệ được mọi tài nguyên nếu các giới hạn bên dưới không khớp.

### 16.1. Connect timeout và response timeout

- **Connect timeout:** giới hạn thời gian thiết lập kết nối.
- **Read/response timeout:** giới hạn thời gian chờ dữ liệu từ AS.
- **Total deadline:** thời gian tối đa toàn bộ validation, gồm permit wait, DNS/TLS, network và retries.

Không dùng timeout “vô hạn” để tránh false reject.

### 16.2. HTTP connection pool

Nếu Bulkhead cho 24 concurrent calls nhưng HTTP client chỉ có 4 connections, 20 calls có thể đang đợi pool bên trong, tiếp tục giữ permit và Servlet thread.

Ngược lại, nếu pool có 200 connections nhưng Bulkhead chỉ cho 24 calls, pool không bị sử dụng hết — đây có thể là mong muốn nếu cần dành connections cho workload khác.

### 16.3. Bảng căn chỉnh tài nguyên

| Tài nguyên | Ví dụ | Cần kiểm gì? |
|---|---|---|
| Servlet worker threads | 200 | Số thread chờ validation |
| Bulkhead permits | 24 | Concurrent calls bị giới hạn |
| HTTP pool per AS | 32 | Không tạo queue ẩn quá lớn |
| Permit wait | 0 ms | Reject quickly on overload |
| Connect timeout | 200 ms | Theo network p99 thực tế |
| Read timeout | 800 ms | Theo AS SLO/deadline |
| Overall auth budget | 1.2 s | Phải khớp Gateway/Client |
| Retries | 0 hoặc giới hạn nhỏ | Không khuếch đại outage |

**Các con số chỉ để minh họa thiết kế**, không phải defaults hay khuyến nghị áp dụng cho mọi hệ thống.

### 16.4. HTTP timeouts không đồng nghĩa task cancellation

Khi một thread bị interrupt/timeout ở tầng cao, HTTP client có thể vẫn đang thực hiện I/O nếu không hỗ trợ cancellation đúng. Permit chỉ trả khi delegate kết thúc hoặc throw. Cần test hành vi với client implementation đang chạy.

### 16.5. Phân biệt throughput với latency

Bulkhead N slots, mỗi call trung bình W giây, có mức xử lý lý tưởng quanh **N/W calls/s** khi AS phục vụ ổn định và không có overhead lớn. Nhưng điều này chỉ là ước lượng; AS capacity, tail latency và connection pool có thể làm throughput thấp hơn.

## 17. Sizing plan cho production

Không chọn giới hạn từ cảm tính. Có thể thực hiện theo trình tự:

1. Đo **introspection calls/s trên mỗi RS replica**, không chỉ API RPS.
2. Đo p50/p95/p99 latency AS khi khỏe và trong giờ cao điểm.
3. Dùng **L≈λW** để ước lượng in-flight bình thường.
4. Xác định AS per-client concurrency quota và total capacity.
5. Chừa capacity cho các tác vụ khác trên RS.
6. Chọn bulkhead N đủ cho tải thường có headroom, nhưng giới hạn blast radius khi AS chậm.
7. Xác định permit wait gần 0 hoặc rất ngắn.
8. Cấu hình HTTP timeouts và bounded pools.
9. Load-test bursts, slow AS, error spikes, cache misses và retries.
10. Giám sát rejection rate, p99 API latency, AS saturation, revocation lag.
11. Điều chỉnh cùng AS team; không chỉ tăng N để che bottleneck.
12. Chạy thử khi scale replicas để kiểm cluster aggregate.

### 17.1. Ví dụ với dữ liệu giả định

~~~text
Introspection rate mỗi replica: 80 calls/s
Average healthy latency: 0,1 s
Average concurrency: 8

Peak p95 latency: 0,25 s
Peak estimated in-flight: ~20

Candidate semaphore cap: 32
AS concurrency quota for this RS: 160
Max RS replicas: 5
Cluster max = 5 x 32 = 160
~~~

Candidate cap 32 là bước khởi đầu thử tải, không phải kết quả tự động từ p95; cần tail/burst tests và đo chính xác network/client overhead.

### 17.2. Scale-out có thể phá quota

Nếu autoscaling từ 5 lên 10 replicas, cùng cap 32 tạo khả năng tối đa 320 concurrent calls. Phải cập nhật quota/cap hoặc dùng admission control tập trung theo AS capacity.

### 17.3. Đừng “tối ưu” bằng cách bỏ authentication

Nếu cache miss rate tăng hoặc Bulkhead bị reject, cách khắc phục phải là tuning AS/caching, chia tải, giảm retries, tăng capacity có kiểm soát hoặc giảm request demand. **Không dùng permissive fallback**.

## 18. Backpressure và load shedding ở ingress

Bulkhead sẽ reject một số attempts khi quá tải. Tốt hơn là chặn spam/overload sớm trước khi đến Servlet threads/AS.

### 18.1. Rate limiting khác Bulkhead

Một rate limiter cho 100 calls/s không bảo đảm chỉ có 10 in-flight calls: nếu AS chậm 5 giây, 500 calls có thể đang mở. Bulkhead giải quyết concurrency; rate limiter giải quyết arrival rate.

### 18.2. Rate limit tokens giả

Attacker có thể gửi rất nhiều opaque strings ngẫu nhiên, mỗi string tạo cache miss và introspection call. Kết hợp:

- IP/Client/account rate limits ở trusted boundary.
- Header size limits.
- Token format/syntax validation ở mức không tiết lộ bí mật.
- Per-class admission budget.
- AS-side caller quotas.
- Safe negative-cache policy chống memory amplification.

### 18.3. Không dựa vào untrusted Client ID

Trước khi xác minh access token, một trường X-Client-ID từ HTTP request có thể bị giả. Không tạo unlimited per-client bucket/bulkhead từ field đó để attacker mở rộng quota.

### 18.4. Healthy requests không cần introspection

Nếu có public/health routes, chúng có thể không cần AS calls. Bảo đảm route matching và filter chain không khiến chúng phụ thuộc không cần thiết vào Bulkhead, nhưng **không công khai dữ liệu bảo vệ chỉ để tăng availability**.

### 18.5. Overload response

RS có thể chọn một response hạ tầng như 503 (hoặc 429 cho rate limiting đúng ý nghĩa); cần thiết kế HTTP semantics nhất quán và test. Nếu Client hiểu 401 invalid_token và liên tục refresh token do lỗi capacity, có thể tạo thêm tải lên AS token endpoint.

## 19. Resilience stack: kết hợp mà không khuếch đại sự cố

Một kiến trúc thường hợp lý:

~~~mermaid
flowchart TD
    A["Bearer token request"] --> B["Token/policy context"]
    B --> C{"Verified cache entry còn hạn?"}
    C -->|"Có"| D["Re-check RS policy: aud/exp"]
    C -->|"Không"| E["Bulkhead admission"]
    E -->|"Đầy"| F["Validation unavailable; fail closed"]
    E -->|"Có slot"| G["Bounded HTTP client + timeout"]
    G --> H["AS introspection"]
    H -->|"active=true"| I["Store bounded verified metadata"]
    H -->|"inactive/error"| J["Reject / classify failure"]
    I --> D
    D --> K["Scope + tenant + ownership authorization"]
~~~

### 19.1. Circuit Breaker và Bulkhead

- Khi AS liên tục lỗi, **circuit breaker** có thể ngừng gọi AS tạm thời.
- Khi AS chậm hoặc các requests đột ngột tăng, **bulkhead** giới hạn in-flight calls.
- Khi breaker mở, **không có verified new token state**; không tạo principal chỉ vì muốn tiếp tục availability.

### 19.2. Thứ tự wrapper không phải chỉ vấn đề hiệu năng

~~~text
Policy(
  Cache(
    CircuitBreaker(
      Bulkhead(
        StandardIntrospector
      )
    )
  )
)
~~~

Đây là **một sơ đồ có thể cân nhắc**, không phải công thức universal. Tùy đặt Retry/CB/Cache và exception predicates, AS timeout, full bulkhead và token inactive có thể ảnh hưởng breaker khác nhau.

### 19.3. Không tính invalid token là AS failure

Nếu AS trả **HTTP 200 active=false**, đó thường là phản hồi hợp lệ về token không active, không phải AS đang hỏng. Circuit breaker không nên mở chỉ vì attacker gửi nhiều token giả. Cần cấu hình predicate phân biệt invalid credential và transport/AS availability errors.

### 19.4. Retry chỉ với lỗi transient và budget

Không retry mọi lỗi **BadOpaqueTokenException**, sai audience hoặc insufficient scope. Với AS timeout, retry đôi khi có lợi nếu idempotent và có đủ thời gian/capacity, nhưng authentication path nhạy cảm với tail latency; nên rất thận trọng.

### 19.5. Retry storm và bulkhead saturation

Nếu mỗi RS request retry 3 lần, 10 replicas có thể cùng gửi hàng nghìn attempts vào AS đang chết. Bulkhead có thể giới hạn per-instance concurrency nhưng **không chặn tổng retry amplification** nếu cấu hình attempts và queue thiếu chặt.

## 20. Caching và revocation: bảo mật vẫn quan trọng hơn availability

### 20.1. Positive cache entry phải được xác minh

Chỉ cache kết quả sau:

- AS/standard introspector xác nhận active.
- Token class đúng.
- Audience phù hợp.
- exp/nbf policy hợp lệ.
- Scopes/principal metadata có schema được phép.
- Sender constraint được xử lý theo profile khi cần.

Không cache kết quả của request bị Bulkhead reject như **active=true**.

### 20.2. Reuse khi AS outage

Có thể tái sử dụng **verified positive cache entry còn TTL** nếu risk model cho phép. Khi entry hết hạn, không gia hạn mù vì AS đang lỗi.

### 20.3. Revocation lag

~~~text
t0: AS active=true; RS cache.
t1: AS revoke token.
t2: RS còn cache trong TTL -> có thể vẫn chấp nhận.
t3: TTL hết -> AS trả active=false -> reject.
~~~

Khoảng t1→t3 là revocation-lag window. Với API nhạy cảm, giảm TTL hoặc có invalidation/recheck trước transaction quan trọng.

### 20.4. Negative cache và attack traffic

Cache inactive token ngắn có thể giảm AS load, nhưng attacker có thể tạo rất nhiều chuỗi giả khiến cache lớn. Dùng capacity limits và token HMAC fingerprint/context key; **không negative-cache AS timeout như inactive token**, vì không có bằng chứng token invalid.

### 20.5. Policy version và cache

Khi audience, role mapping hoặc scope policy đổi, cached principal có thể mang quyền cũ. Namespace cache theo policy version hoặc invalidate; đặt policy wrapper ngoài cache để recheck những điều kiện cần hiện tại.

### 20.6. Cache key an toàn bằng HMAC-SHA256

Không dùng raw Bearer token làm Redis key, metric label hoặc log correlation ID. Một cấu trúc cache key minh họa:

~~~text
token_fingerprint = HMAC-SHA256(cache_secret, raw_access_token)
cache_key = encode_unambiguously(
    trusted_issuer_id,
    resource_audience,
    introspection_caller_identity,
    policy_version,
    token_fingerprint
)
~~~

**encode_unambiguously** là hàm mô tả ý tưởng, không phải Java/Spring API có sẵn. Secret dùng cho HMAC phải độc lập và được quản lý an toàn; cache key cần chống nhầm lẫn giữa issuer, audience, policy và introspection caller. Không để raw token hoặc HMAC secret xuất hiện trong cache diagnostics. Tập cache entries phải có capacity/TTL giới hạn để chống attacker gửi vô số token ngẫu nhiên.

## 21. Multi-issuer, multi-tenant và noisy neighbor

Một Resource Server có thể gọi nhiều Authorization Servers (AS) hoặc phục vụ nhiều loại Client/tenant. **Một bulkhead global** bảo vệ tài nguyên chung, nhưng không tự bảo đảm công bằng giữa các nhóm.

### 21.1. Kịch bản hai Authorization Servers

~~~text
orders-api
  AS-enterprise: internal employees
  AS-partner: partner integrations
~~~

Nếu AS-partner chậm 5 giây, một bulkhead chung 32 permits có thể bị partner requests chiếm. Enterprise requests bị reject dù AS-enterprise vẫn khỏe.

### 21.2. Partition theo trusted AS

~~~mermaid
flowchart LR
    A["Incoming token validation requests"] --> B["Trusted issuer routing"]
    B --> C["AS enterprise bulkhead 16"]
    B --> D["AS partner bulkhead 8"]
    C --> E["Enterprise AS"]
    D --> F["Partner AS"]
    C --> G["Global JVM resource cap"]
    D --> G
~~~

Cần có cả **per-AS bulkhead** để cô lập một AS chậm và **global cap/connection budget** để tổng công việc không vượt sức chứa JVM.

### 21.3. Không tin issuer do Client tự gửi

Opaque token có thể không có claims mà RS tự đọc. Không chọn introspection URI từ:

~~~text
X-Issuer: https://attacker.example
?introspection_url=...
~~~

Nếu multi-AS, thiết kế routing theo registry/namespace hoặc phương án được AS thống nhất, qua trusted config. Không dùng arbitrary URL để tránh SSRF và metadata từ AS giả.

### 21.4. Per-tenant buckets phải bounded

Một Map<String, Semaphore> với key là tenant ID chưa xác minh có thể tăng vô hạn nếu attacker gửi tenant giả khác nhau. Nên có **global limit**, registry eviction/size limit và admission policy theo trusted identity.

### 21.5. Health/recovery capacity

Có thể giữ tài nguyên cho liveness, diagnostics và control-plane hoạt động ngay cả khi AS gặp sự cố. Nhưng không miễn authentication cho protected business endpoints để “cải thiện availability”.

### 21.6. Semaphore không tự bảo đảm fairness theo tenant

Semaphore giới hạn concurrency; fairness per-tenant/per-Client cần scheduling/quota riêng. Các claims dùng phân luồng phải được trusted, và cách tạo partition không được làm tăng memory cardinality vô hạn.

## 22. Bulkhead full: phân loại và phản hồi

Bulkhead rejection nghĩa là **RS không đủ năng lực xác minh token mới**, không phải AS xác nhận token active=false.

### 22.1. Luồng quyết định

~~~mermaid
flowchart TD
    A["Bearer token request"] --> B{"Verified cache entry còn hạn?"}
    B -->|"Có"| C["Re-check RS policy"]
    B -->|"Không"| D{"Bulkhead có permit?"}
    D -->|"Không"| E["Validation unavailable; fail closed"]
    D -->|"Có"| F["Bounded HTTPS introspection"]
    F --> G{"AS result"}
    G -->|"active=true"| H["Validate aud, exp, token class"]
    G -->|"active=false"| I["Invalid token"]
    G -->|"timeout/error"| E
    H -->|"Pass"| C
    H -->|"Fail"| I
    C --> J{"Scope and domain authz"}
    J -->|"Pass"| K["Allow"]
    J -->|"Fail"| L["Deny"]
~~~

### 22.2. Không tùy tiện trả 401 invalid_token

Nếu token thật vẫn active mà RS đang đầy, Client có thể hiểu 401 invalid_token là phải refresh/login lại. Nhiều Client lấy token mới liên tục có thể làm AS càng quá tải.

Một API có thể thiết kế **503 Service Unavailable** cho validation capacity exhausted. Tuy nhiên, Spring Security authentication exception handling cần được cấu hình/test riêng; không khẳng định ném OAuth2IntrospectionException tự sinh 503.

### 22.3. Retry-After

Với 503 tạm thời, **Retry-After** có thể hữu ích nếu RS có khả năng ước lượng recovery; Client cần backoff/jitter và total retry budget. Không đưa giá trị Retry-After ngẫu nhiên hoặc kích thích retry storm.

### 22.4. Không trả 403 cho token chưa xác thực

403 thường liên quan authorization của principal đã được xác minh; Bulkhead full nghĩa là chưa kiểm được token. Đừng đánh đồng capacity failure với thiếu scope hay sai tenant.

### 22.5. Hành vi Client đúng

- Không tự coi 503 là token expired.
- Không xin token mới liên tục chỉ vì AS introspection chậm.
- Retry toàn request có giới hạn khi business operation và idempotency cho phép.
- Không tắt bảo vệ authorization để tiếp tục một tác vụ đang timeout.

## 23. Observability: đo saturation, không log token

Mục tiêu Bulkhead là giới hạn ảnh hưởng của dependency, nên cần nhìn thấy mức độ bão hòa **trước khi cạn tài nguyên**.

### 23.1. Các metrics quan trọng

| Signal | Diễn giải |
|---|---|
| In-flight introspection calls | Có bao nhiêu calls đang giữ permits? |
| Available permits | Còn bao nhiêu capacity? |
| Bulkhead rejection rate | Bao nhiêu attempts bị từ chối do đầy? |
| Permit wait latency | Requests chờ trước khi vào bulkhead bao lâu? |
| AS p50/p95/p99 latency | AS có đang chậm? |
| HTTP pool utilization | Pool có bị queue ẩn không? |
| Active Servlet threads | Worker threads có bị nghẽn? |
| AS 5xx, 429, timeout, TLS errors | Dependency có lỗi gì? |
| Verified cache hit/miss | Có bao nhiêu requests cần network introspection? |
| Circuit-breaker state | Có đang ngừng gọi AS lỗi? |
| Invalid-token vs unavailable | Error taxonomy có chính xác? |
| Revocation lag | Cache có vượt freshness budget? |

### 23.2. Safe structured log

~~~json
{
  "event": "introspection_bulkhead_rejected",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "bulkhead": "orders-primary-as",
  "request_id": "req-42ff",
  "capacity": 24,
  "available_permits": 0,
  "auth_outcome": "validation_unavailable"
}
~~~

**Không log** raw Bearer token, Client secret, Authorization header, DPoP proof, nguyên introspection request/response hoặc token suffix/prefix.

### 23.3. Tránh high-cardinality metrics

Bulkhead name, AS ID, route template và error category nên là enums/tập nhỏ. Không dùng token, subject, full introspection URI do Client nhập hoặc arbitrary tenant ID làm labels.

### 23.4. Tương quan giúp chẩn đoán

~~~text
Bulkhead rejects tăng + AS p99 tăng:
  Nghi AS slow hoặc network bottleneck.

Bulkhead rejects tăng + AS p99 bình thường + cache miss tăng:
  Nghi burst traffic, attack hoặc cache regression.
~~~

Đây là giả thuyết, không phải kết luận. Còn phải kiểm pool queue, retries và scaling.

### 23.5. Health checks không tạo thêm bão introspection

Không dùng liveness mỗi giây để gửi token giả tới AS. Tách lightweight liveness khỏi deep dependency readiness; deep checks phải có tần suất và timeout giới hạn, không làm tăng áp lực lên AS đang gặp sự cố.

## 24. Unit tests: chứng minh giới hạn đồng thời thực tế

Unit test nên kiểm **chỉ N delegates chạy cùng lúc**, request kế tiếp bị reject ngay, và permit được trả ở cả đường success/error.

### 24.1. JUnit 5 với CountDownLatch

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class SemaphoreBulkheadOpaqueTokenIntrospectorTest {

    private static OAuth2AuthenticatedPrincipal testPrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "test-actor", Map.of("sub", "test-actor"), List.of());
    }

    @Test
    void capsInFlightCallsAtTwo() throws Exception {
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger inFlight = new AtomicInteger();
        AtomicInteger maximum = new AtomicInteger();

        OpaqueTokenIntrospector slowDelegate = token -> {
            int current = inFlight.incrementAndGet();
            maximum.accumulateAndGet(current, Math::max);
            started.countDown();
            try {
                if (!release.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test timeout");
                }
                return testPrincipal();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            } finally {
                inFlight.decrementAndGet();
            }
        };

        var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
            slowDelegate, 2);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = executor.submit(
                () -> guarded.introspect("TEST_A"));
            Future<?> b = executor.submit(
                () -> guarded.introspect("TEST_B"));

            assertTrue(started.await(2, TimeUnit.SECONDS));

            assertThrows(OAuth2IntrospectionException.class,
                () -> guarded.introspect("TEST_C"));

            assertEquals(2, maximum.get());

            release.countDown();
            a.get(2, TimeUnit.SECONDS);
            b.get(2, TimeUnit.SECONDS);

            assertEquals(2, guarded.availablePermits());
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

**Test chỉ bảo đảm concurrency của decorator trong một JVM.** Nó không xác minh AS real HTTP, Gateway, cluster-level capacity hoặc token policy.

### 24.2. Permit được trả khi delegate lỗi

~~~java
@Test
void releasesPermitAfterFailure() {
    OpaqueTokenIntrospector failingDelegate = token -> {
        throw new OAuth2IntrospectionException("AS unavailable");
    };

    var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
        failingDelegate, 1);

    assertThrows(OAuth2IntrospectionException.class,
        () -> guarded.introspect("TEST_ONLY"));

    assertEquals(1, guarded.availablePermits());
}
~~~

### 24.3. Token inactive không bị biến thành capacity error

~~~java
@Test
void propagatesInactiveTokenExceptionAndReleases() {
    OpaqueTokenIntrospector invalidDelegate = token -> {
        throw new BadOpaqueTokenException("inactive");
    };

    var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
        invalidDelegate, 1);

    assertThrows(BadOpaqueTokenException.class,
        () -> guarded.introspect("TEST_UNKNOWN"));

    assertEquals(1, guarded.availablePermits());
}
~~~

Thêm import **BadOpaqueTokenException** từ package introspection. Fake delegate ở đây chỉ dùng để kiểm error propagation; cần AS stub để test cách Spring chuyển **active=false** thật.

### 24.4. Không permit thì không gọi delegate

Dùng latch giữ permit trong một thread, tăng counter trong delegate; gọi request thứ hai và assert counter không tăng khi bị reject. Đừng dựa vào Thread.sleep không đồng bộ vì dễ test flakiness.

### 24.5. Validate cấu hình

~~~java
assertThrows(IllegalArgumentException.class,
    () -> new SemaphoreBulkheadOpaqueTokenIntrospector(
        token -> testPrincipal(), 0));
~~~

Nếu maxConcurrentCalls bằng 0/âm, fail startup thay vì deploy một RS không bao giờ xác minh được token.

## 25. Spring Integration: cần đi qua HTTP filter chain thật

### 25.1. Opaque token test helper không kiểm Bulkhead

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

Spring Security Test helper **opaqueToken()** tạo Authentication/principal giả; không tự gọi OpaqueTokenIntrospector và không kiểm semaphore behavior.

### 25.2. Gửi raw Authorization để test đúng pipeline

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_OPAQUE_TOKEN"));
~~~

Dùng Spring Security FilterChain thật trong test context và bean test wrapper/delegate phù hợp để chứng minh:

- Resolver nhận Bearer token đúng.
- Filter gọi bulkhead-wrapped introspector.
- Có permit thì delegate được gọi.
- Hết permit thì không có delegate call mới.
- Không có authenticated principal khi không xác minh được.
- HTTP output/status theo mapping thực tế của Spring version.

### 25.3. Đừng chỉ test ControllerAdvice cho lỗi

Một exception từ **BearerTokenAuthenticationFilter** có thể được AuthenticationEntryPoint hoặc provider xử lý trước khi vào controller. **@ControllerAdvice** riêng không đủ chứng minh capacity rejection trở thành 503; cần assert response end-to-end.

### 25.4. Test AS stub

AS HTTP stub nên trả lần lượt active=true, active=false, timeout, HTTP 401/403 caller credential và 5xx. Cùng lúc assert **permits được release** và không có principal được tạo khi AS inaccessible.

### 25.5. Test health routes và phân quyền

Khi AS chậm, các routes không cần introspection nên còn được phục vụ trong tài nguyên dự trữ; protected routes vẫn không vượt qua authorization. Không public hóa business routes chỉ vì muốn chúng “sống” trong incident.

## 26. Load test và chaos engineering

Bulkhead phải được kiểm chứng khi dependency **chậm**, không chỉ khi AS trả lỗi ngay. Nhiều vấn đề chỉ xuất hiện ở p99 latency, connection pool và concurrency spikes.

### 26.1. Kịch bản AS trả lời rất chậm

Giả định:

~~~text
AS healthy p50 latency:      50 ms
Chaos AS response latency:   2 s
RS semaphore cap:           24 calls / instance
Incoming cache misses:      200 calls/s / instance
~~~

Kỳ vọng:

- Số lời gọi delegate đồng thời không vượt **24** trên instance đó.
- Requests ngoài capacity bị từ chối hoặc đợi hữu hạn theo cấu hình.
- Không có queue permit vô hạn.
- Không tạo principal khi Bulkhead full.
- Tỷ lệ reject và in-flight metrics chính xác.
- Thread/connection budgets của RS không vượt ngưỡng được thiết kế.
- Các endpoint không cần introspection còn hoạt động trong khả năng dự trữ.

### 26.2. Test khi AS không phản hồi

Giả lập các trường hợp:

1. TCP connection timeout.
2. TLS handshake hoặc certificate validation error.
3. HTTP 500.
4. HTTP 429 từ AS.
5. Kết nối reset giữa chừng.
6. Read timeout.
7. AS trả malformed JSON.
8. AS từ chối credential của RS introspection caller (401/403).

Trong mọi nhánh, permit phải được trả khi delegate kết thúc/throw; không có principal giả và không tự kéo dài cache hết hạn.

### 26.3. Burst cache misses

Gửi nhiều tokens khác nhau đến RS khiến verified cache không có entry. Đo:

- AS calls/s và active calls.
- Ingress RPS, rejected attempts.
- CPU, heap, Servlet active threads.
- HTTP pool queue wait.
- Tail latency của protected và non-introspection routes.
- Recovery time sau burst.

### 26.4. Attack traffic bằng token giả

Kẻ tấn công có thể gửi hàng nghìn opaque strings ngẫu nhiên để buộc RS gọi AS. Bulkhead giới hạn concurrent calls, nhưng **không giới hạn toàn bộ request rate**, vì vậy cần rate limiting/header size limits và caller quotas.

### 26.5. Retry storm

Cấu hình thử một số retries nhỏ khi AS timeout, đo tổng attempts tới AS. Nếu retries khiến AS tiếp tục quá tải, giảm hoặc tắt retries trong authentication path. Không retry active=false, sai audience, exp hoặc thiếu scope.

### 26.6. Kiểm khả năng phục hồi

Sau khi bỏ fault injection, kiểm permits có tăng trở lại và AS request latency trở về baseline. Nếu available permits vẫn 0 dù không có work, nghi **permit leak** hoặc blocking I/O không được giới hạn timeout.

### 26.7. Kiểm khi autoscale

Tăng số RS replicas trong stress test. Nếu mỗi instance cap 24 nhưng 20 replicas cùng gọi AS, AS có thể thấy tối đa 480 concurrent calls. Phải kiểm **cluster aggregate** và AS-side limits.

## 27. Case study 1: một Authorization Server chậm, một AS khỏe

### 27.1. Kiến trúc

~~~text
Resource Server: orders-api

Enterprise users -> AS-enterprise
Partners          -> AS-partner
~~~

AS-partner gặp lỗi DB và introspection latency tăng lên 5 giây. AS-enterprise vẫn trả trong 80 ms.

### 27.2. Nếu dùng một bulkhead global

Một semaphore global với 32 permits có thể bị requests của AS-partner chiếm hết. Enterprise requests không có permit nên bị reject dù dependency của chúng hoàn toàn khỏe.

### 27.3. Nếu partition hợp lý

Ví dụ thiết kế:

~~~text
Global JVM cap:       32 concurrent calls
Enterprise AS cap:    20 concurrent calls
Partner AS cap:        8 concurrent calls
Remaining global headroom: 4 permits
~~~

Đây là ví dụ minh họa budget, **không** phải chỉ cần tạo ba semaphores độc lập rồi cộng các con số. Một AS call có thể phải acquire cả **global** và **per-AS** permit. Nếu acquire per-AS thất bại sau khi lấy global permit, phải release global permit; mọi đường lỗi/cancellation đều phải release.

### 27.4. Lợi ích

AS-partner bị chậm chỉ làm saturate partition partner. Enterprise requests có thể tiếp tục sử dụng capacity được dự trữ; tổng tài nguyên RS vẫn được giới hạn.

### 27.5. Rủi ro cần kiểm

- Trusted issuer routing không được do Client tự chọn tùy ý.
- Có giới hạn số partition trong registry.
- HTTP connection pools không bị partner chiếm tất cả slots.
- AS caller credentials được cô lập.
- Cache namespaced theo AS/audience.
- Roles/scopes của AS-partner không tự có ý nghĩa như AS-enterprise.

## 28. Case study 2: token hợp lệ nhưng Bulkhead đầy

### 28.1. Bối cảnh

AS bị tải cao; user-42 có access token còn active, nhưng mọi permit của orders-api đang bị giữ.

~~~text
Client -> orders-api -> Bulkhead saturated -> No AS call
~~~

### 28.2. Những điều không thể kết luận

- Không thể nói token hết hạn.
- Không thể nói AS đã revoke token.
- Không thể cấp quyền cho token mới này.
- Không thể gọi đây là thiếu scope.
- Không thể mặc định Client nên refresh token.

### 28.3. Đường xử lý đúng

Nếu **không có verified cache entry còn hạn**, RS phải fail closed và phản hồi theo contract validation unavailable/capacity exhausted. Khi dùng Spring Security, cần test exception-to-HTTP mapping để không vô tình trả **invalid_token** dù nguyên nhân chỉ là thiếu permit.

### 28.4. Nếu có verified cache entry còn hạn

Một thiết kế đặt cache **ngoài bulkhead** và policy **ngoài cache** có thể dùng entry hợp lệ mà không gọi AS. Vẫn phải kiểm audience/exp/scope/domain permission và DPoP/mTLS proof nếu được yêu cầu.

### 28.5. Sau khi AS hồi phục

Khi có permit, RS introspect lại. Nếu token đã revoke trong thời gian outage, AS sẽ báo active=false; không được gia hạn stale cached positive result chỉ để giữ phiên truy cập.

## 29. Case study 3: hàng chờ làm sập request threads

### 29.1. Vấn đề

Một developer thêm **Semaphore(20)** nhưng dùng **acquire()** blocking không timeout. Khi 20 calls đang chờ AS 10 giây, hàng trăm requests mới tiếp tục chờ permit, chiếm Servlet worker threads.

Kết quả: AS calls giới hạn 20, nhưng cả API vẫn bị nghẽn vì request threads bị tiêu thụ trong hàng chờ.

### 29.2. Sửa đúng

- Sử dụng tryAcquire() fail fast hoặc bounded wait rất nhỏ.
- Cấu hình HTTP connect/read/total deadlines.
- Không có unbounded executor queue.
- Tách public/health/control-plane capacity phù hợp.
- Dùng admission/rate limiting sớm tại Gateway.
- Với async/reactive stack, dùng tương ứng reactive backpressure, không block event loop.

### 29.3. Bài học

**Giới hạn số lời gọi AS chưa đủ nếu hàng chờ chờ permit không giới hạn.** Bulkhead phải giới hạn cả work được nhận và **tài nguyên bị giữ lúc chờ**.

## 30. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Cho mọi request vào AS không giới hạn | AS outage làm cạn RS threads | Concurrent-call bulkhead |
| Tạo Semaphore mới cho từng request | Không có giới hạn chung | Shared singleton/registry |
| Dùng acquire() chờ vô hạn | Servlet threads bị kẹt | Fail fast/bounded wait |
| Không release trong finally | Permit leak | Luôn release sau acquire |
| Không cấu hình HTTP timeout | Permit bị giữ lâu vô hạn | Connect/read/total deadlines |
| Connection pool nhỏ nhưng queue nội bộ lớn | Chờ ẩn và giữ permit | Align pool với budget |
| ThreadPoolBulkhead nhưng caller gọi Future.get | Request thread vẫn block | Thiết kế async thật nếu cần |
| BulkheadFullException thành BadOpaqueTokenException | Client tưởng token expired | Phân loại unavailable |
| Bulkhead full thì trả principal fallback | Authentication bypass | Fail closed |
| AS timeout thì dùng active=true mặc định | Accept token giả | No positive inference |
| Retry mọi BadOpaqueTokenException | Tăng tải vô ích | Không retry invalid token |
| Retry không có total budget | Retry storm | Bounded attempts/deadline |
| Chỉ dùng Circuit Breaker | Chưa cô lập concurrency trước khi breaker mở | Kết hợp Bulkhead |
| Chỉ dùng Rate Limiter | Latency tăng dẫn đến nhiều in-flight calls | Concurrency cap |
| Cache positive vô hạn | Revoked/expired token còn dùng | TTL và invalidation |
| Dùng cache stale khi AS outage vô hạn | Fail-open qua cache | Không gia hạn entry hết TTL |
| Cache theo subject thay token | Mượn quyền token khác | HMAC token key + context |
| Cache trước policy rồi không recheck | Old audience/roles sau deploy | Versioned policy/invalidation |
| Per-tenant semaphore từ untrusted header | Registry DoS | Trusted bounded registry |
| Multi-AS dùng một pool chung không reservation | Noisy-neighbor cross-AS | Partition, global cap |
| N local nhưng không tính số replicas | Quá tải AS khi autoscale | Cluster AS quota/budget |
| Đếm active=false là AS failure | Circuit breaker mở vì token giả | Phân loại credential errors |
| DPoP token bỏ qua proof khi cache hit | Sender constraint bypass | Per-request proof |
| Log raw token để debug rejection | Credential leakage | Safe metrics/logs |
| Chỉ test config YAML | Không chứng minh giới hạn runtime | Concurrency tests |
| Chỉ dùng MockMvc opaqueToken() | Không gọi real introspector | Raw Authorization integration |
| Giả định exception tự thành HTTP 503 | Sai contract và client behavior | HTTP filter-chain tests |
| Tăng N mỗi khi AS chậm | Làm AS overload nặng hơn | Capacity planning + backpressure |

## 31. Ma trận kiểm thử Bulkhead và token security

| Kịch bản | Kết quả mong đợi |
|---|---|
| Dưới N concurrent calls | Delegate chạy bình thường |
| Đúng N in-flight calls | Không vượt concurrency cap |
| N+1 request | Reject hoặc bounded wait theo policy |
| Permit được trả sau success | Available permits tăng |
| Permit được trả sau token invalid | Không leak |
| Permit được trả sau AS timeout | Không leak |
| Permit được trả sau exception runtime | Không leak |
| maxConcurrentCalls=0 | Config bị từ chối |
| New semaphore mỗi request | Test nhận ra không có global cap |
| Wait queue vô hạn | Load test cảnh báo |
| AS latency tăng 10x | In-flight calls vẫn ≤ cap |
| AS hoàn toàn không phản hồi | Timeout/deadline và fail closed |
| HTTP connection pool hết | Không queue vô hạn |
| Bulkhead full, không có cache | Không tạo principal |
| Bulkhead full, valid cached entry | Chỉ dùng theo TTL/policy |
| Cache expired, AS unavailable | Không gia hạn |
| AS active=false | Token invalid, không tạo principal |
| AS trả 401 cho caller introspection | Cảnh báo RS credential/config |
| AS trả 429/500 | Infrastructure failure, không active=true |
| AS TLS certificate lỗi | Không trust introspection |
| Client gửi token rác hàng loạt | AS calls bị giới hạn |
| Header Authorization quá dài | Edge reject/size policy |
| Retry active=false | Không retry |
| Retry AS timeout | Bounded attempts/deadline |
| Circuit breaker mở | Không tự bypass authentication |
| Token sai audience | Reject dù AS active |
| Token thiếu scope | 403/deny theo policy |
| Token thuộc refresh/ID class | Không dùng như access token |
| DPoP proof thiếu/sai | Reject |
| DPoP jti replay | Reject |
| mTLS cert không match cnf | Reject |
| Positive cache sau revoke | Stale window nằm trong budget |
| Cache key khác audience/issuer | Không reuse sai context |
| Policy version thay đổi | Cache invalidation/recheck |
| AS-A bị chậm | AS-B partition vẫn có capacity |
| Per-AS caps tổng vượt JVM cap | Global cap chặn |
| Tenant giả hàng triệu giá trị | Registry không tăng vô hạn |
| Tăng RS replicas | AS quota aggregate vẫn được kiểm |
| Health route khi AS outage | Vẫn hoạt động theo security design |
| Protected route không có token | Không dùng cached principal của caller khác |
| Spring introspector bean không phải wrapper | Integration test phát hiện |
| MockMvc opaqueToken() helper | Không được coi là bulkhead test |
| MockMvc raw Authorization | Filter gọi đúng decorator |
| Log khi bulkhead full | Không chứa raw token |
| Metric bulkhead name | Không chứa token/subject |
| AS hồi phục | Available permits và throughput phục hồi |

### 31.1. Ba cấp kiểm thử

~~~text
Unit:
  Semaphore/Reilience4j concurrency, permit release,
  no delegate call on rejection, error propagation.

Spring integration:
  Raw Authorization, correct SecurityFilterChain,
  wrapped OpaqueTokenIntrospector bean, actual HTTP status.

AS/infrastructure:
  Slow AS, timeout, TLS/caller failures, multi-AS partition,
  cache/revocation, retries, rate limits, replica scaling.
~~~

Tên **Resilience4j** trong dòng trên là thư viện; hành vi cần kiểm chứng ở runtime. Không dùng token thật hoặc Client secret production làm test fixtures.

## 32. Checklist thiết kế và triển khai

### 32.1. Ranh giới authentication

- [ ] Tách token extraction, token validation, authorization và domain permissions.
- [ ] Delegate OpaqueTokenIntrospector thực sự xác minh với AS đáng tin.
- [ ] Chỉ trả principal khi token đã được xác minh.
- [ ] Bulkhead full không được tạo principal giả.
- [ ] Phân biệt invalid token với validation unavailable.
- [ ] Aud/exp/token class/scope được kiểm theo contract.
- [ ] DPoP/mTLS sender proof vẫn được kiểm nếu token bị ràng buộc.

### 32.2. Concurrency và tài nguyên

- [ ] Bulkhead instance được chia sẻ đúng scope, không tạo mỗi request.
- [ ] maxConcurrentCalls dương, có căn cứ từ đo tải.
- [ ] Hàng chờ không vô hạn; permit wait bounded.
- [ ] Permits được trả trong finally ở mọi đường lỗi.
- [ ] HTTP connect/read/total deadline được cấu hình.
- [ ] HTTP connection pool tương thích concurrency budget.
- [ ] Servlet worker threads không bị chiếm hết bởi permit wait.
- [ ] Thread-pool/Reactive model không block caller không cần thiết.
- [ ] Per-AS/tenant partitions có global cap và bounded registry.
- [ ] Aggregate limit trên tất cả RS replicas phù hợp AS capacity.

### 32.3. Resilience phối hợp

- [ ] Circuit breaker không tính invalid tokens là AS failures.
- [ ] Retry chỉ dùng cho lỗi transient được duyệt và có total deadline.
- [ ] Rate limiter chống cache-miss/token-random flooding.
- [ ] Cache chỉ chứa verified results, có TTL nhỏ hơn exp và revocation budget.
- [ ] Không kéo dài cache khi AS unavailable.
- [ ] Cache key không chứa raw token, có issuer/audience/policy context.
- [ ] Policy changes có invalidation/versioning.
- [ ] Token revocation lag được đo và phê duyệt.

### 32.4. Kiểm thử và vận hành

- [ ] Unit test N và N+1 concurrent requests.
- [ ] Unit test permit release sau success/invalid/timeout.
- [ ] Test wrapper bean thực sự được Spring Security gọi.
- [ ] Test raw Authorization header thay vì chỉ dùng opaqueToken() helper.
- [ ] Test HTTP status mapping của overload trên đúng Spring version.
- [ ] Chaos test AS chậm/timeout/500/429/TLS errors.
- [ ] Load test cache miss burst, random tokens, retries và autoscaling.
- [ ] Test multi-AS isolation và global cap.
- [ ] Có alert trên reject rate, AS latency và thread/pool saturation.
- [ ] Không ghi raw Bearer token, Client secret hoặc DPoP proof vào logs.
- [ ] Có runbook tăng/giảm quota và incident response AS outage.
- [ ] Đối chiếu Spring/Resilience4j API đúng versions/BOM đang chạy.

## 33. Câu hỏi ôn tập và bài tập

1. Bulkhead giải quyết vấn đề gì khi opaque introspection là lời gọi từ xa?
2. Nếu AS chậm 10 lần, số concurrent calls có thể tăng ra sao?
3. Little’s Law có công thức gì và giới hạn của phép ước lượng là gì?
4. Semaphore bulkhead khác ThreadPoolBulkhead như thế nào?
5. Tại sao một semaphore mới trong từng request không tạo giới hạn toàn hệ?
6. Vì sao phải release permit trong finally?
7. tryAcquire() khác acquire() ở chỗ nào?
8. Tại sao queue permit vô hạn có thể làm hết Servlet worker threads?
9. Timeout có thay Bulkhead được không?
10. Circuit Breaker có thay Bulkhead được không?
11. Rate Limiter có giới hạn concurrent calls khi AS chậm không?
12. Retry khi AS đang quá tải có thể gây hậu quả gì?
13. active=false có nên tính là AS outage để mở Circuit Breaker không?
14. Bulkhead full có chứng minh user token expired không?
15. Vì sao không được tạo default OAuth2AuthenticatedPrincipal khi hết permit?
16. Error mapping 503 cần test ở tầng nào trong Spring Security?
17. Cache hit nên có cần chiếm permit để gọi AS không?
18. Cache outermost khác cache inside policy thế nào?
19. Vì sao cache không được kéo dài quá exp khi AS down?
20. Vì sao AS revoke token nhưng RS có thể chưa từ chối ngay?
21. Multi-AS partition có lợi gì khi AS-partner chậm?
22. Vì sao cần global cap ngoài per-AS semaphores?
23. Vì sao không tạo partition theo arbitrary X-Tenant-ID?
24. Khi tăng số replicas từ 5 lên 10, AS concurrency quota thay đổi ra sao?
25. HTTP connection pool nhỏ hơn Bulkhead cap gây hiện tượng gì?
26. Vì sao ThreadPoolBulkhead với Future.get vẫn có thể block caller?
27. DPoP-bound token có thể bỏ proof khi cached token active không?
28. Unit test với CountDownLatch chứng minh điều gì?
29. MockMvc opaqueToken() có kiểm Bulkhead decorator thật không?
30. AS HTTP stub cần có những negative cases nào?
31. Làm sao tránh ghi raw token vào metrics khi BulkheadFullException xảy ra?
32. Khi AS hồi phục nhưng permits không tăng, nghi lỗi gì?
33. Khi rejection tăng nhưng AS latency vẫn bình thường, cần kiểm những nguyên nhân nào?
34. Những điều kiện nào cho phép dùng verified cache entry khi AS không khả dụng?
35. Kịch bản chaos nào cần chạy trước khi triển khai production?

### 33.1. Bài tập sizing

Giả sử mỗi RS replica có **120 introspection calls/s**, average latency khỏe **0,075 giây**, p95 tăng lên **0,4 giây** khi tải cao, và AS chỉ cấp tối đa **240 concurrent calls** cho toàn cluster có **6 RS replicas**.

Hãy:

1. Tính **L≈λW** khi khỏe.
2. Ước lượng concurrency tương ứng 0,4 giây, nêu rõ vì sao dùng p95 như trung bình chỉ mang tính minh họa.
3. Đề xuất một cap mỗi instance sao cho 6 replicas không vượt aggregate AS budget trong trường hợp tất cả saturate.
4. Chọn chính sách permit wait và HTTP timeout có căn cứ.
5. Thiết kế load tests xác nhận p99 latency và reject rate.

**Gợi ý:** Healthy L≈9 calls/replica. Một cap 32 trên 6 replicas là 192 concurrent calls, nằm dưới 240, nhưng chưa chứng minh AS/RS đáp ứng SLO; cần test theo phân phối latency thật.

### 33.2. Bài tập tìm bug

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    if (bulkheadIsFull()) {
        return getCachedPrincipalBySubject("last-user");
    }
    return delegate.introspect(token);
}
~~~

Hãy tìm lỗi: không có proof token mới gắn với principal được cache, cache theo subject không xác minh token, và request không được kiểm audience/expiration/scope/sender. **Đây là authentication bypass**. Cách sửa là fail closed hoặc chỉ dùng **verified cache entry của chính token và đúng context còn TTL**.

### 33.3. Bài tập phối hợp patterns

Vẽ pipeline với **verified cache, audience policy, bulkhead, timeout, circuit breaker**. Cho biết ở vị trí nào bạn muốn đặt cache và vì sao, invalid token có nên mở breaker không, cùng tác động nếu policy audience đổi trong khi cache còn hạn.

**Ghi nhớ:** **Bulkhead là giới hạn tài nguyên, không phải một cơ chế xác thực.** Trong Spring Security Resource Server dùng opaque access token, Bulkhead giúp giới hạn số lời gọi **RS → AS introspection** đang hoạt động, giảm khả năng AS chậm kéo cạn threads/connections của API. Hãy bọc **OpaqueTokenIntrospector chuẩn** bằng semaphore/Resilience4j Bulkhead dùng chung, chọn N và queue/deadlines từ tải đo được, luôn trả permits khi thành công hoặc lỗi, phối hợp timeout, cache, retry và Circuit Breaker một cách có kiểm soát. **Khi không có capacity và không có verified cache hợp lệ, fail closed — không tự tạo principal hoặc coi token active.** Cache vẫn phải tôn trọng audience, expiration, revocation và sender proof; multi-AS cần isolation lẫn global budget; kiểm thử phải bao gồm concurrency, AS outage và thực tế FilterChain, không chỉ mock authenticated principal.

## Tài liệu và tiêu chuẩn tham khảo

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token flow, Spring introspection và principal.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): hợp đồng introspect(String token).
- [Spring Security — SpringOpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): Semaphore Bulkhead, ThreadPoolBulkhead và cấu hình.
- [Resilience4j — Getting Started](https://resilience4j.readme.io/docs/getting-started): dependency and integration model.
- [Martin Fowler — Bulkhead](https://martinfowler.com/bliki/Bulkhead.html): mẫu cô lập tài nguyên.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp và AS caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token và OAuth roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential và HTTP authentication errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke token trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint, jti/replay và DPoP proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): access-control and API security risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không ghi secrets trong logs.

**Lưu ý phiên bản:** Các ví dụ dùng Java và Spring Security hiện đại; constructor/builder, exception mapping, Resilience4j API và Spring Boot configuration binding có thể khác theo versions. Cần đối chiếu Javadoc/BOM chính xác, cấu hình timeout ở HTTP client thật và kiểm thử đường filter/AS trước production. Đây là bài viết knowledge của STEP 4; kiểm duyệt Content QA chuyên môn thuộc STEP 6.
