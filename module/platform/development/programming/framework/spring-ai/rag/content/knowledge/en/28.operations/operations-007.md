# Phương án khi kho vector, reranker hoặc mô hình sinh mất kết nối

Một hệ thống Retrieval-Augmented Generation (RAG) phụ thuộc vào nhiều dịch vụ có vòng đời và đặc tính lỗi khác nhau. Kho vector có thể ngừng nhận truy vấn, reranker có thể quá tải hoặc mô hình sinh có thể trả timeout, rate limit hay lỗi từ nhà cung cấp. Nếu mọi lỗi đều được xử lý bằng cách retry liên tục, toàn bộ pipeline có thể chậm, cạn connection pool và làm sự cố lan sang các thành phần vốn vẫn khỏe mạnh.

Vận hành SPRING_AI_RAG cần xác định trước hệ thống sẽ phản ứng thế nào khi từng dependency mất kết nối: khi nào retry, khi nào mở circuit breaker, khi nào chuyển sang đường dự phòng, khi nào trả lời thiếu bằng chứng và khi nào từ chối phục vụ tạm thời. Mỗi chế độ suy giảm phải giữ nguyên ACL, nguồn dẫn, quy tắc grounded answer và giới hạn dữ liệu. Một câu trả lời được tạo ra trong lúc dependency lỗi vẫn phải đáp ứng cùng tiêu chuẩn kiểm chứng như câu trả lời bình thường.

Bài học này xây dựng runbook cho ba điểm lỗi chính: vector store, reranker và mô hình sinh. Nội dung bao gồm phân loại lỗi, timeout, retry có giới hạn, exponential backoff, circuit breaker, bulkhead, fallback, health/readiness, theo dõi vận hành, phục hồi và fault-injection testing. Các ví dụ Spring AI, Spring Boot, Spring Cloud CircuitBreaker và Resilience4j là mẫu cấu hình để điều chỉnh theo provider, vector database và phiên bản thư viện đang triển khai.

## 1. Phân biệt ba miền lỗi trong pipeline RAG

Một request RAG thường đi qua ba dependency quan trọng:

```mermaid
flowchart LR
    A[User request] --> B[Query preparation]
    B --> C[Vector store]
    C --> D[Candidate documents]
    D --> E[Reranker]
    E --> F[Selected evidence]
    F --> G[Generation model]
    G --> H[Validated answer and citations]
```

Mỗi dependency có tác động khác nhau đến chất lượng và khả năng phục vụ.

| Dependency | Vai trò | Khi mất kết nối | Rủi ro chính |
|---|---|---|---|
| Vector store | Tìm chunk và metadata theo truy vấn | Không có evidence mới từ kho vector | Model có thể trả lời không có căn cứ nếu pipeline vẫn gọi generation |
| Reranker | Xếp hạng lại candidate theo mức phù hợp | Không xác định được thứ tự tối ưu sau retrieval | Candidate nhiễu có thể lọt vào context hoặc context bị giảm chất lượng |
| Generation model | Tổng hợp evidence thành câu trả lời | Không tạo được câu trả lời mới | Retry quá mức làm tăng độ trễ, chi phí hoặc trùng nội dung stream |

Một dependency bị lỗi không có nghĩa toàn bộ ứng dụng phải dừng. Tuy nhiên, chế độ suy giảm chỉ được bật nếu có đường thay thế vẫn đáp ứng các yêu cầu bắt buộc. Ví dụ, vector store lỗi có thể chuyển sang một lexical index độc lập có cùng ACL; nhưng nếu không còn nguồn evidence đáng tin cậy, hệ thống phải abstain thay vì yêu cầu mô hình trả lời từ kiến thức nội bộ của nó.

### 1.1. Dependency outage khác với dữ liệu rỗng

Phải phân biệt:

- **Empty result:** truy vấn hoàn tất bình thường nhưng không có document phù hợp.
- **Timeout:** dependency không trả lời trong deadline.
- **Connection failure:** DNS, TCP, TLS, connection pool hoặc endpoint không thể kết nối.
- **Rate limit / quota:** provider từ chối vì vượt giới hạn tốc độ hoặc hạn mức.
- **Server error:** dependency trả 5xx hoặc lỗi nội bộ tạm thời.
- **Configuration/authentication error:** credential sai, quyền thiếu, endpoint sai hoặc schema không tương thích.
- **Data/index error:** collection không tồn tại, index chưa sẵn sàng, embedding dimension không khớp hoặc dữ liệu hỏng.

Empty result là outcome nghiệp vụ. Timeout và connection failure là lỗi hạ tầng. Không bắt exception rồi chuyển thành `List.of()` vì dashboard sẽ báo “không có dữ liệu” trong khi vector store thực tế đang mất kết nối.

### 1.2. Phân biệt lỗi tạm thời và lỗi không thể tự hết

| Loại lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Tạm thời | Connection reset, timeout ngắn, 502/503, 429 có `Retry-After` | Retry có giới hạn, backoff, circuit breaker |
| Có thể tự hết nhưng cần chờ | Provider đang quá tải, quota theo cửa sổ thời gian | Tôn trọng `Retry-After`, rate limiter, queue hoặc fallback |
| Lỗi cấu hình | API key sai, endpoint sai, TLS certificate hết hạn | Dừng retry nhanh, cảnh báo và sửa cấu hình |
| Lỗi request | Query không hợp lệ, schema sai, payload quá lớn | Không retry nguyên request; sửa input hoặc contract |
| Lỗi dữ liệu | Vector dimension không khớp, collection sai | Cách ly request/record, điều tra index và mapping |
| Empty result | Không có chunk phù hợp | Xử lý theo policy thiếu bằng chứng, không mở circuit breaker |

Circuit breaker chỉ nên tính các lỗi phản ánh dependency không khỏe. Một truy vấn hợp lệ trả về rỗng không phải failure. Lỗi authorization hoặc validation cũng không nên làm breaker mở nếu chúng không phản ánh sức khỏe của dependency.

## 2. Đặt mục tiêu phục vụ và ngân sách thời gian

Trước khi chọn timeout hay số lần retry, hãy xác định thời gian tối đa mà một request được phép sử dụng. Nếu mỗi dependency tự retry mà không biết deadline toàn request, tổng thời gian có thể vượt xa thời gian người dùng chờ.

Ví dụ ngân sách cho một request đồng bộ:

| Stage | Ngân sách minh họa |
|---|---:|
| Query preparation và policy | 150 ms |
| Vector retrieval | 800 ms |
| Reranking | 500 ms |
| Context assembly và validation | 250 ms |
| Generation | 5.000 ms |
| Response validation và serialize | 300 ms |
| Dự phòng network/queue | 1.000 ms |
| Tổng mục tiêu | 8.000 ms |

Đây là ví dụ để minh họa cách chia budget, không phải giá trị mặc định cho mọi provider. Hãy đo p50, p95, p99 theo workload thực tế rồi đặt deadline phù hợp với SLO sản phẩm.

### 2.1. Timeout phải nằm trong deadline tổng

Một request có deadline 8 giây không thể dành 8 giây cho vector search rồi tiếp tục chờ model. Mỗi stage cần timeout nhỏ hơn phần ngân sách còn lại. Khi retry, phải tính cả thời gian chờ backoff và các lần gọi trước.

Nếu request còn 1 giây mà generation cần tối thiểu 4 giây, không nên bắt đầu generation. Hãy trả fallback đã được định nghĩa hoặc trạng thái tạm thời không thể phục vụ.

### 2.2. Phân biệt connect timeout, read timeout và overall timeout

- **Connect timeout:** giới hạn thời gian thiết lập kết nối TCP/TLS.
- **Read/response timeout:** giới hạn thời gian chờ dữ liệu từ dependency sau khi kết nối.
- **Overall operation timeout:** giới hạn tổng thời gian của một lần gọi, bao gồm các bước bên trong client.
- **Request deadline:** giới hạn tổng thời gian từ lúc nhận request đến khi hoàn tất response.

Chỉ cấu hình read timeout mà không giới hạn connect hoặc tổng request có thể khiến thread bị giữ quá lâu. Với streaming, cần thêm idle timeout và quy tắc xử lý khi stream ngừng phát dữ liệu.

### 2.3. SLO cần đo cả khả năng phục vụ và chất lượng

Một request trả HTTP 200 nhưng tạo câu trả lời không có evidence không nên được tính là thành công đầy đủ. Có thể tách các chỉ số:

- Availability: request được xử lý trong deadline.
- Dependency availability: vector store, reranker và model có đáp ứng không.
- Grounded-answer rate: câu trả lời có đủ bằng chứng hỗ trợ.
- Valid citation rate: citation trỏ đúng evidence của request.
- Degraded-response rate: request phải dùng fallback.
- Abstention rate: request trả trạng thái thiếu bằng chứng hoặc tạm thời không thể phục vụ.
- Cost per successful answer: chi phí của request hoàn tất với chất lượng đạt yêu cầu.

Không tăng availability bằng cách biến mọi lỗi thành câu trả lời tự tin. Trạng thái suy giảm phải được ghi nhận rõ để người dùng và vận hành hiểu giới hạn của response.

## 3. Các nguyên tắc chịu lỗi

Một cấu hình vận hành tốt thường kết hợp nhiều cơ chế. Mỗi cơ chế giải quyết một vấn đề riêng:

| Cơ chế | Mục đích | Điều cần tránh |
|---|---|---|
| Timeout | Không để request chờ vô hạn | Timeout lớn hơn deadline tổng |
| Retry | Thử lại lỗi tạm thời | Retry lỗi cấu hình hoặc retry vô hạn |
| Exponential backoff + jitter | Giãn khoảng cách giữa các lần thử | Nhiều instance retry cùng thời điểm |
| Circuit breaker | Ngừng gọi dependency đang lỗi | Mở breaker vì empty result hoặc lỗi người dùng |
| Bulkhead | Giới hạn tài nguyên dành cho từng dependency | Một provider chậm chiếm hết thread/connection |
| Rate limiter | Giữ request trong quota provider | Dồn request bị từ chối vào retry storm |
| Fallback | Dùng đường thay thế đã kiểm chứng | Bỏ ACL hoặc bỏ grounded-answer policy |
| Cache | Giảm phụ thuộc vào dependency khi phù hợp | Dùng evidence cũ mà không kiểm tra quyền/version |
| Queue | Tách công việc không cần trả lời ngay | Đánh dấu công việc hoàn tất trước khi ghi bền vững |

Không nhất thiết mọi dependency đều cần cùng một cấu hình. Vector store có thể cần timeout ngắn và retry một lần; generation model có thể cần timeout dài hơn, quota riêng và failover sang provider thứ hai; reranker có thể cho phép bỏ qua trong chế độ suy giảm.

## 4. Retry có giới hạn và exponential backoff

Retry phù hợp khi lỗi có khả năng tự hết và thao tác có thể thực hiện lại an toàn. Ví dụ, vector similarity search và rerank thường là thao tác đọc không làm thay đổi dữ liệu. Tuy nhiên, gọi model sinh có thể phát sinh chi phí mỗi lần, và một request streaming có thể đã gửi một phần nội dung cho người dùng trước khi lỗi.

### 4.1. Chỉ retry loại lỗi được chọn

| Lỗi | Retry? | Lý do |
|---|---|---|
| Connection reset trước khi nhận response | Có, giới hạn | Lỗi mạng tạm thời |
| Timeout trước khi có kết quả | Có thể, nếu còn deadline | Phải giới hạn tổng attempts và tránh trùng tác vụ |
| HTTP 429 | Theo `Retry-After`/quota policy | Retry ngay có thể làm quá tải thêm |
| HTTP 502/503/504 | Thường có, giới hạn | Có thể là lỗi gateway hoặc dịch vụ tạm thời |
| HTTP 400/401/403 | Không | Input hoặc quyền/cấu hình cần sửa |
| HTTP 404 collection/model | Không retry liên tục | Sai endpoint hoặc tài nguyên chưa được provision |
| Vector result rỗng | Không | Đây là kết quả nghiệp vụ hợp lệ |
| Reranker trả danh sách rỗng hợp lệ | Không | Không phải lỗi kết nối |
| Model refusal/content filter | Không retry để né refusal | Phải tôn trọng policy của provider |

Các status code không phải lúc nào cũng đủ để phân loại. Provider có thể trả lỗi quota bằng 429 hoặc một mã riêng. Hãy đọc error code và header theo tài liệu của provider, sau đó ánh xạ về nhóm lỗi nội bộ.

### 4.2. Exponential backoff

Backoff tăng thời gian chờ sau mỗi lần thất bại. Một công thức đơn giản:

\[
delay_n = \min(delay_{max}, delay_{initial} \times multiplier^{n-1})
\]

Ví dụ `initial=200 ms`, `multiplier=2`, `max=1.5 s`:

| Lần chờ | Khoảng chờ chưa có jitter |
|---|---:|
| Trước attempt 2 | 200 ms |
| Trước attempt 3 | 400 ms |
| Trước attempt 4 | 800 ms |
| Các lần tiếp theo | Tối đa 1.500 ms |

Jitter thêm một độ ngẫu nhiên để các instance không cùng retry đúng một thời điểm. Với HTTP 429, nếu provider trả `Retry-After`, phải xem header đó là tín hiệu điều phối chính, đồng thời vẫn tuân thủ deadline của request.

### 4.3. Tránh retry lồng nhau

Một request có thể bị retry ở nhiều tầng:

- SDK của provider.
- Spring AI model integration.
- Spring Cloud CircuitBreaker hoặc Resilience4j.
- HTTP client.
- Application service.
- API gateway hoặc job runner.

Nếu mỗi tầng cho phép ba attempts, số lần gọi thực tế có thể tăng theo tích của các tầng. Cần lập bảng retry ownership cho từng dependency và chỉ định một tầng chịu trách nhiệm chính. Ghi nhận số attempt thực tế, không chỉ cấu hình ở application layer.

### 4.4. Spring AI retry phụ thuộc model integration

Spring AI 2.1.0 hỗ trợ retry cho một số model integration; mỗi integration có thể dùng `RetryTemplate` của Spring AI hoặc cơ chế retry của provider SDK. Vì vậy, không được giả định `spring.ai.retry.*` điều khiển tất cả provider.

Trước khi đổi cấu hình, hãy kiểm tra trang retry của đúng model integration đang dùng và xác nhận:

- Ai sở hữu retry: Spring AI hay SDK.
- Loại exception nào được retry.
- Số attempts bao gồm lần gọi đầu hay chỉ lần retry.
- Provider có tự xử lý 429 và `Retry-After` không.
- Streaming có cùng chính sách retry với non-streaming không.
- Retry có làm vượt request deadline hoặc nhân đôi chi phí không.

Ví dụ cấu hình ngắn hơn cho những integration thực sự sử dụng `spring.ai.retry`:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 200ms
        multiplier: 2
        max-interval: 1500ms
```

Đây là cấu hình minh họa. Hãy kiểm tra tên property và semantics trong tài liệu của provider cụ thể; property này không thay thế cấu hình retry của các SDK tự quản lý retry.

Trong tài liệu retry Spring AI 2.1.0, `spring.ai.retry.max-attempts` được mô tả là số lần retry sau lần gọi đầu; giá trị mặc định 10 có thể dẫn đến tối đa 11 lần gọi. Tên property dễ khiến người đọc hiểu nhầm là tổng số attempts. Vì vậy, khi đặt giá trị nhỏ như ví dụ trên, hãy tính tổng số lần gọi theo semantics của integration đang dùng và kiểm tra số attempt thực tế trong trace. Tài liệu cũng nêu OpenAI sử dụng retry của Java SDK với property riêng, còn Anthropic dùng retry của SDK; các provider khác có thể có cơ chế khác.

### 4.5. Cẩn trọng khi retry generation

Generation có thể tiêu thụ token và chi phí ở mỗi attempt. Nếu provider đã xử lý request nhưng response bị mất trên đường về, retry có thể tạo một generation thứ hai. Với stream đã phát một phần nội dung, không tự động khởi động lại rồi nối output mới vào output cũ vì người dùng có thể nhận nội dung lặp hoặc mâu thuẫn.

Quy tắc vận hành:

- Chỉ retry generation khi chưa phát nội dung ra client hoặc protocol có cơ chế resume/idempotency đã được xác minh.
- Giới hạn số lần thử và tổng token/cost budget.
- Giữ nguyên evidence snapshot và prompt version trong một lần retry.
- Không retry refusal hoặc content-filter result để tìm model dễ dãi hơn.
- Nếu failover sang model khác, chạy lại schema validation, citation validation và guardrails.
- Ghi nhận model/provider cuối cùng đã tạo response.

## 5. Circuit breaker để ngăn lỗi lan rộng

Circuit breaker theo dõi kết quả gọi dependency và có ba trạng thái phổ biến:

| Trạng thái | Hành vi |
|---|---|
| `CLOSED` | Cho phép request đi qua; ghi nhận thành công và thất bại. |
| `OPEN` | Tạm chặn request; trả fallback hoặc lỗi có kiểm soát. |
| `HALF_OPEN` | Cho một số probe giới hạn thử lại dependency. |

Khi tỷ lệ lỗi hoặc slow call vượt ngưỡng trên cửa sổ quan sát và đủ số mẫu tối thiểu, breaker chuyển sang OPEN. Sau thời gian chờ, nó chuyển HALF_OPEN để kiểm tra khả năng phục hồi. Nếu probe thành công đủ điều kiện, breaker đóng lại; nếu thất bại, breaker mở lại.

### 5.1. Mỗi dependency có breaker riêng

Không dùng một breaker chung cho cả pipeline. Nên tách ít nhất:

- `vectorStore`: truy vấn vector database.
- `reranker`: gọi dịch vụ hoặc model rerank.
- `generationPrimary`: model sinh chính.
- `generationSecondary`: model dự phòng nếu có.
- `embeddingProvider`: embedding cho ingestion hoặc query nếu nằm ngoài dependency vector store.

Như vậy, reranker lỗi không làm breaker generation mở; vector store lỗi không làm ngừng health của các dịch vụ khác. Mỗi breaker có timeout, failure predicate, sliding window và recovery policy riêng.

### 5.2. Không ghi empty result thành breaker failure

Ví dụ vector store trả danh sách rỗng không phải failure. Nếu coi empty là lỗi, một đợt traffic có nhiều câu hỏi ngoài phạm vi có thể mở breaker dù database khỏe.

Ngược lại, timeout, connection refused hoặc 5xx cần được tính là lỗi dependency theo policy. Lỗi 401/403 do credential hoặc quyền có thể cần cảnh báo cấu hình và mở breaker nhanh hơn, nhưng không nên retry liên tục.

### 5.3. Tránh breaker quá nhạy

Nếu `minimumNumberOfCalls` quá thấp, vài lỗi đầu lúc khởi động có thể mở breaker. Nếu cửa sổ quá lớn, hệ thống tiếp tục gửi nhiều request vào dependency đã hỏng trước khi breaker phản ứng. Cần cân bằng theo lưu lượng và mức độ ảnh hưởng.

Không mở breaker chỉ dựa trên một lần timeout nếu traffic thấp, trừ khi đó là chính sách chủ động cho dependency cực kỳ quan trọng. Dùng slow-call threshold khi latency tăng trước khi tỷ lệ lỗi tăng.

### 5.4. Circuit breaker không thay thế timeout

Breaker không tự ngắt một request đang treo nếu tầng gọi không có timeout phù hợp. Timeout giới hạn một lần gọi; breaker quyết định có cho phép lần gọi tiếp theo hay không. Cần dùng cả hai.

## 6. Bulkhead và giới hạn đồng thời

Một dependency chậm có thể chiếm hết thread, connection hoặc queue. Bulkhead chia tài nguyên thành các vùng độc lập để sự cố ở một dịch vụ không làm nghẽn mọi request.

Ví dụ:

| Pool | Giới hạn minh họa | Lý do |
|---|---:|---|
| Vector store calls | 30 concurrent | Tránh cạn connection pool database |
| Reranker calls | 12 concurrent | Reranker thường tốn CPU/GPU riêng |
| Primary generation | 20 concurrent | Giữ giới hạn quota và connection |
| Secondary generation | 5 concurrent | Không để failover làm quá tải model dự phòng |
| Health probes | 2 concurrent | Không để health check cạnh tranh với traffic chính |

Giới hạn thực tế phải dựa trên capacity của backend, thread pool, connection pool và quota provider. Nếu queue chờ quá dài, request có thể hết deadline trước khi bắt đầu. Một bulkhead có bounded queue hoặc `maxWaitDuration=0` có thể từ chối sớm để bảo vệ hệ thống.

### 6.1. Tách connection pool và executor

Nếu vector store, reranker và generation dùng chung một HTTP connection pool hoặc executor, một dependency chậm có thể giữ hết slot. Dùng pool riêng khi thư viện và topology cho phép. Theo dõi active calls, pending queue, rejected calls và pool saturation.

### 6.2. Bulkhead không phải rate limiter

Bulkhead giới hạn số request đồng thời. Rate limiter giới hạn tốc độ request trong một khoảng thời gian. Provider có thể có quota theo requests/second hoặc tokens/minute; khi đó cần rate limiter và token budget cùng bulkhead.

## 7. Cấu hình resilience với Spring Cloud CircuitBreaker và Resilience4j

Spring Cloud CircuitBreaker cung cấp adapter cho Resilience4j. Với ứng dụng blocking, starter thường dùng là `spring-cloud-starter-circuitbreaker-resilience4j`; với ứng dụng reactive, dùng starter Reactor tương ứng. Chọn release train Spring Cloud tương thích với phiên bản Spring Boot của ứng dụng.

Ví dụ cấu hình minh họa:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      vectorStore:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
      reranker:
        slidingWindowType: TIME_BASED
        slidingWindowSize: 30
        minimumNumberOfCalls: 8
        failureRateThreshold: 50
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 2
      generationPrimary:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 40
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 2
  timelimiter:
    instances:
      vectorStore:
        timeoutDuration: 900ms
        cancelRunningFuture: true
      reranker:
        timeoutDuration: 600ms
        cancelRunningFuture: true
      generationPrimary:
        timeoutDuration: 6s
        cancelRunningFuture: true
  bulkhead:
    instances:
      vectorStore:
        maxConcurrentCalls: 30
        maxWaitDuration: 0
      reranker:
        maxConcurrentCalls: 12
        maxWaitDuration: 0
      generationPrimary:
        maxConcurrentCalls: 20
        maxWaitDuration: 0
```

Các giá trị là điểm khởi đầu minh họa, không phải cấu hình khuyến nghị chung. `TimeLimiter` có semantics phụ thuộc kiểu thực thi bất đồng bộ và việc cancellation có được client/backend hỗ trợ hay không. Với blocking call, cấu hình timeout của HTTP client và deadline ứng dụng vẫn cần được đặt đúng.

### 7.1. Tạo breaker theo dependency

Ví dụ dùng Spring Cloud CircuitBreaker cho một call đồng bộ:

```java
@Service
public class VectorSearchGateway {

    private final CircuitBreakerFactory<?, ?> circuitBreakerFactory;
    private final VectorStore vectorStore;

    public VectorSearchGateway(
            CircuitBreakerFactory<?, ?> circuitBreakerFactory,
            VectorStore vectorStore) {
        this.circuitBreakerFactory = circuitBreakerFactory;
        this.vectorStore = vectorStore;
    }

    public List<Document> search(SearchRequest request) {
        var breaker = circuitBreakerFactory.create("vectorStore");
        return breaker.run(
            () -> vectorStore.similaritySearch(request),
            error -> throwUnavailable(error)
        );
    }

    private List<Document> throwUnavailable(Throwable error) {
        throw new DependencyUnavailableException(
            "VECTOR_STORE_UNAVAILABLE", error
        );
    }
}
```

`CircuitBreakerFactory`, `VectorStore` và `SearchRequest` là API/thành phần tương ứng của Spring Cloud CircuitBreaker và Spring AI; `DependencyUnavailableException` là exception do ứng dụng định nghĩa. Ví dụ fallback cố ý trả trạng thái unavailable để tầng orchestration quyết định dùng lexical fallback hoặc abstain. Không trả `List.of()` ở đây vì như vậy sẽ che mất outage thành empty result.

Với ứng dụng reactive, dùng reactive factory và chuỗi `Mono`/`Flux` tương ứng; không bọc một blocking call trong reactive pipeline rồi giả định timeout có thể hủy tác vụ.

### 7.2. Retry và circuit breaker cần có thứ tự rõ ràng

Thứ tự decorator ảnh hưởng cách breaker đếm lỗi:

- Breaker nằm bên trong retry có thể quan sát từng attempt.
- Breaker nằm bên ngoài retry có thể quan sát kết quả cuối của logical operation.

Không có một thứ tự phù hợp cho mọi dependency. Với retry nhiều lần bên trong breaker, lỗi tạm thời có thể làm breaker mở nhanh hơn. Với breaker ngoài retry, một logical request có thể mất nhiều thời gian trước khi được ghi nhận là failure. Cần kiểm tra aspect order nếu dùng annotation và ưu tiên functional composition khi cần kiểm soát chính xác.

Không retry `CallNotPermittedException` do breaker đang OPEN. Gọi lại trong lúc breaker đã mở không thể giúp dependency khỏe hơn.

## 8. Khi vector store mất kết nối

Vector store thường là nguồn retrieval chính. Nếu nó không khả dụng, generation không còn evidence mới để tổng hợp. Hãy áp dụng runbook theo thứ tự sau.

### 8.1. Nhận diện và khoanh vùng

Kiểm tra:

- Error rate, timeout và latency của thao tác `query`.
- Circuit breaker state của vector store.
- Connection pool, DNS, TLS, credential và network route.
- Sức khỏe cluster, primary/replica, disk, memory và index status.
- Số request lỗi theo backend và operation.
- Ingestion lag, queue depth và lần upsert/delete gần nhất.

Phân biệt outage toàn cluster với một collection, tenant hoặc partition. Nếu chỉ một collection lỗi, không nên chuyển toàn bộ hệ thống sang chế độ degraded.

### 8.2. Chọn đường fallback

| Đường thay thế | Có thể dùng khi | Điều kiện bắt buộc |
|---|---|---|
| Read replica hoặc vector cluster dự phòng | Replica có dữ liệu đủ mới và cùng schema | Kiểm tra lag, embedding version, ACL và collection mapping |
| Keyword/full-text index | Index độc lập vẫn hoạt động | Áp dụng cùng tenant/ACL, version và document status |
| Cache evidence đã xác minh | Có cache theo request/scope hoặc query key đủ chặt | TTL, source version và quyền hiện tại còn hợp lệ |
| Không có fallback | Mọi nguồn evidence đều không khả dụng | Trả trạng thái thiếu bằng chứng hoặc tạm thời unavailable |

Không dùng model knowledge để thay vector retrieval trong một sản phẩm yêu cầu grounded answer. Không truy vấn một kho không phân quyền để “cứu” request. Không dùng cache của tenant khác hoặc cache đã hết hiệu lực.

### 8.3. Cache evidence phải được kiểm tra lại

Cache có thể giúp giảm tác động của outage nhưng cần lưu tối thiểu:

- Tenant/security scope.
- Query key hoặc retrieval request identity.
- Evidence IDs và document versions.
- ACL/policy version hoặc authorization epoch.
- Thời điểm tạo và TTL.
- Embedding/index version nếu ảnh hưởng đến retrieval semantics.

Trước khi dùng cached evidence, kiểm tra quyền hiện tại và trạng thái tài liệu. Nếu document đã bị thu hồi, đổi classification hoặc hết hiệu lực, loại khỏi cache. Cache stale không phải lý do để bỏ qua ACL.

### 8.4. Khi không còn evidence

Nếu không có vector store, replica, lexical index hoặc cache hợp lệ:

1. Không gọi generation model với context rỗng để tạo câu trả lời kiến thức chung.
2. Trả `TEMPORARILY_UNAVAILABLE` nếu retrieval dependency là bắt buộc để phục vụ request.
3. Có thể trả thông báo không thể truy xuất nguồn hiện tại, không khẳng định rằng dữ liệu không tồn tại.
4. Ghi nhận dependency outage và request correlation ID.
5. Cho phép người dùng thử lại sau khi dịch vụ phục hồi theo retry policy phía client.

### 8.5. Nếu vector store hỏng trong lúc ingestion

Không đánh dấu document đã index thành công trước khi vector write được xác nhận. Dùng durable queue hoặc outbox để giữ ingestion event; lưu checkpoint và trạng thái `PENDING_INDEX`. Khi vector store phục hồi, worker xử lý lại theo idempotency key/document version.

Nếu có upsert retry, thao tác cần idempotent theo document/chunk ID và version. Đưa record không thể xử lý vào dead-letter queue sau số lần thử hữu hạn; không bỏ âm thầm. Khi phục hồi, kiểm tra số record nguồn, số record đã embed, số record đã upsert và số lỗi trước khi đánh dấu backlog đã xử lý.

## 9. Khi reranker mất kết nối

Reranker cải thiện thứ tự candidate nhưng thường không phải nguồn evidence duy nhất. Vì vậy, có thể có chế độ suy giảm cho phép dùng thứ tự retrieval ban đầu, nếu pipeline đã được đánh giá rằng chất lượng vẫn chấp nhận được.

### 9.1. Chế độ suy giảm

Khi breaker reranker OPEN:

1. Giữ nguyên candidate đã qua ACL và validation.
2. Dùng thứ tự similarity score hoặc lexical/hybrid rank từ retriever.
3. Áp dụng threshold đã hiệu chỉnh cho chế độ không rerank.
4. Giảm số chunk đưa vào context nếu cần giảm nhiễu.
5. Đánh dấu `retrieval_mode=WITHOUT_RERANKER` trong trace/response metadata nội bộ.
6. Tiếp tục citation validation và grounded-answer checks như bình thường.

Không coi thứ tự vector similarity và điểm reranker là cùng một thang đo. Không dùng threshold của reranker cho similarity score hoặc ngược lại. Cần có cấu hình riêng cho chế độ degraded.

### 9.2. Khi nào không được bỏ qua reranker?

Không bypass reranker nếu:

- Reranker là bước bắt buộc để lọc nội dung nhạy cảm hoặc phân loại trước khi đưa vào model.
- Candidate ban đầu có nhiều chunk nhiễu và chưa có threshold an toàn.
- Reranker thực hiện policy/business ranking không thể thay bằng similarity score.
- Tập đánh giá cho thấy bỏ reranker làm citation support hoặc answer quality giảm dưới SLO.

Trong các trường hợp đó, trả trạng thái tạm thời unavailable hoặc dùng một reranker dự phòng đã được đánh giá.

### 9.3. Fallback sang reranker khác

Nếu có reranker dự phòng, kiểm tra:

- Input schema và output score semantics tương thích.
- Model/version và ngưỡng được hiệu chỉnh riêng.
- Chính sách dữ liệu cho phép gửi nội dung đến endpoint dự phòng.
- Latency budget còn đủ.
- Kết quả vẫn giữ document IDs và metadata provenance.

Không chuyển dữ liệu sang region/provider khác nếu chưa được policy dữ liệu cho phép. Không để fallback model có quyền đọc nhiều dữ liệu hơn reranker chính.

## 10. Khi mô hình sinh mất kết nối

Generation là bước cuối tạo câu trả lời. Nếu model không phản hồi, pipeline có thể vẫn có evidence hợp lệ nhưng chưa thể tạo câu trả lời hoàn chỉnh.

### 10.1. Failover sang model dự phòng

Có thể cấu hình nhiều `ChatModel` và tạo `ChatClient` riêng cho từng model. Spring AI cung cấp API portable cho nhiều provider, nhưng khả năng structured output, tool calling, context window, safety filter và streaming khác nhau theo model.

Ví dụ tạo hai client:

```java
@Configuration
class ChatClientConfiguration {

    @Bean("primaryChatClient")
    ChatClient primaryChatClient(
            @Qualifier("primaryChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("secondaryChatClient")
    ChatClient secondaryChatClient(
            @Qualifier("secondaryChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

Tên bean `primaryChatModel` và `secondaryChatModel` phụ thuộc cấu hình provider của ứng dụng. Khi failover, giữ cùng câu hỏi, evidence snapshot, system policy và output contract; chỉ thay model theo routing policy đã được kiểm thử.

### 10.2. Điều kiện trước khi dùng model dự phòng

Model dự phòng cần được kiểm tra:

- Có được phép xử lý loại dữ liệu và khu vực dữ liệu này không?
- Có context window đủ cho prompt hiện tại không?
- Có hỗ trợ response format/structured output cần thiết không?
- Có giữ được citation IDs và output schema không?
- Có cùng chính sách tool, guardrail và refusal không?
- Có quota, concurrency và latency budget không?
- Có được đánh giá chất lượng trên gold set của domain không?

Nếu không đáp ứng các điều kiện, không failover tự động. Một model rẻ hơn hoặc nhanh hơn không mặc nhiên là fallback an toàn.

### 10.3. Giữ nguyên validation sau failover

Response từ model dự phòng phải đi qua các bước tương tự model chính:

1. Parse và schema validation.
2. Kiểm tra claim/citation IDs thuộc evidence set của request.
3. Kiểm tra claim có được evidence hỗ trợ.
4. Kiểm tra status, abstention và policy.
5. Kiểm tra nội dung nhạy cảm và tool result nếu có.
6. Ghi model/provider đã sử dụng và degraded mode.

Không bỏ evaluator hoặc citation validation để giảm latency trong lúc failover. Nếu không đủ thời gian hoàn tất validation, trả trạng thái chưa hoàn tất hoặc unavailable theo API contract.

### 10.4. Khi không có model dự phòng

Nếu generation model chính lỗi và không có model dự phòng hợp lệ, có thể:

- Trả `TEMPORARILY_UNAVAILABLE`.
- Nếu sản phẩm hỗ trợ, trả danh sách evidence/citation đã được kiểm tra cùng thông báo chưa tổng hợp được câu trả lời.
- Đưa tác vụ vào queue để xử lý bất đồng bộ nếu người dùng đã đồng ý với kiểu workflow đó.
- Không tạo câu trả lời giả hoặc dùng câu trả lời cũ không cùng evidence snapshot.

### 10.5. Xử lý streaming bị ngắt

Nếu stream chưa phát chunk nào, ứng dụng có thể thử model dự phòng nếu còn deadline và retry policy cho phép. Nếu đã phát một phần:

- Đánh dấu stream là incomplete; không xem phần đã phát là answer hoàn chỉnh.
- Không nối output từ model khác vào giữa câu trả lời cũ nếu không có giao thức continuation rõ ràng.
- Gửi terminal event hoặc trạng thái lỗi để client biết response bị ngắt.
- Nếu tạo lại toàn bộ answer, bắt đầu một response mới có request/attempt ID mới.
- Không phát citation như đã xác minh trước khi validation cuối cùng hoàn tất.

Với API streaming, cần thống nhất semantics của terminal event, cancellation và retry với frontend. Không để client treo vô hạn khi provider ngừng stream.

## 11. Phối hợp fallback giữa các dependency

Một dependency lỗi có thể kéo theo dependency khác. Ví dụ vector store mất kết nối khiến reranker không còn input; không cần gọi reranker với danh sách rỗng. Reranker lỗi nhưng vector store khỏe có thể dùng ranking ban đầu. Generation lỗi không có nghĩa retrieval phải chạy lại.

| Tình huống | Hành động | Không nên làm |
|---|---|---|
| Vector store down, lexical index khỏe | Chuyển sang lexical search cùng ACL | Bỏ ACL hoặc dùng model knowledge |
| Vector store down, replica có lag | Dùng replica chỉ khi lag nằm trong policy freshness | Giả định replica luôn đồng bộ |
| Vector store down, cache hợp lệ | Revalidate ACL/version rồi dùng cache | Dùng cache tenant khác hoặc hết TTL |
| Vector store down, không còn evidence | Trả unavailable/insufficient theo contract | Gọi generation với context rỗng |
| Reranker down, retrieval khỏe | Dùng ranking ban đầu nếu đã đánh giá | Dùng threshold reranker trên score vector |
| Reranker down, reranker thứ hai khỏe | Failover có kiểm tra schema/data policy | Gửi dữ liệu sang provider chưa được phép |
| Generation primary down, secondary khỏe | Failover và chạy toàn bộ validation | Bỏ guardrails hoặc citation checks |
| Generation down, retrieval khỏe | Trả evidence hoặc unavailable | Trình bày candidate như answer hoàn chỉnh |
| Nhiều dependency cùng down | Dùng chế độ an toàn thấp nhất | Retry mọi dependency cùng lúc |

### 11.1. Tránh fallback cascade

Một fallback chain không nên dài vô hạn. Ví dụ:

```text
Primary vector store
  -> replica vector store
  -> lexical index
  -> verified evidence cache
  -> insufficient evidence
```

Đặt giới hạn thời gian và số nhánh. Nếu mỗi fallback tự gọi thêm nhiều dịch vụ, latency và chi phí có thể tăng nhanh. Mỗi nhánh phải có circuit breaker, timeout và telemetry riêng.

### 11.2. Không dùng fallback để vượt qua policy

Mọi đường dự phòng phải áp dụng cùng:

- Tenant isolation và document ACL.
- Classification, retention và source version.
- Evidence provenance và citation mapping.
- Quy tắc không trả lời khi không có bằng chứng.
- Data residency và provider allowlist.
- Guardrail và tool permission.

Fallback chỉ đổi đường thực thi, không đổi quyền hoặc tiêu chuẩn chất lượng.

## 12. Health, readiness và liveness khi dependency lỗi

Spring Boot Actuator cung cấp health endpoint và các health group cho liveness/readiness. Không nên đưa mọi external dependency vào liveness. Nếu vector database hoặc model provider dùng chung bị lỗi, Kubernetes restart mọi pod không thể sửa dependency và có thể tạo cascading restart.

### 12.1. Liveness phản ánh tiến trình ứng dụng

Liveness trả lời: process có còn hoạt động đủ để tiếp tục chạy không? Nó nên kiểm tra trạng thái nội bộ của ứng dụng, không phụ thuộc trực tiếp vào vector store, reranker hoặc model provider.

### 12.2. Readiness phản ánh khả năng nhận traffic

Readiness cần được thiết kế theo chế độ phục vụ:

- Nếu vector store là bắt buộc và không có fallback, instance có thể chuyển unready.
- Nếu lexical fallback hoặc replica còn phục vụ được, instance có thể vẫn ready ở chế độ degraded.
- Nếu generation provider chính lỗi nhưng model dự phòng còn khỏe, readiness có thể vẫn ready.
- Nếu mọi phương án generation đều không khả dụng và API không thể trả bất kỳ response hữu ích nào, có thể đánh dấu unready theo policy.

Không đưa một dependency không thiết yếu vào readiness nếu circuit breaker/fallback cho phép ứng dụng tiếp tục phục vụ. Nếu tất cả instance cùng unready, load balancer có thể ngừng gửi traffic và người dùng không nhận được response HTTP thông thường.

### 12.3. Expose health group có chọn lọc

Ví dụ:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ragServingCapability
```

`ragServingCapability` là custom health contributor do ứng dụng định nghĩa. Nó có thể phản ánh khả năng phục vụ theo policy tổng hợp, không nhất thiết fail chỉ vì một breaker đang OPEN nếu fallback vẫn hoạt động. Bảo vệ Actuator endpoint bằng network policy và authentication; không expose chi tiết endpoint, provider hoặc cấu hình nội bộ cho người dùng không có quyền.

### 12.4. Health check không được tạo tải lớn

Không gọi một generation prompt đầy đủ mỗi vài giây từ mọi pod để kiểm tra model. Health probe nên nhẹ, có timeout ngắn và tần suất giới hạn. Dùng provider status endpoint hoặc synthetic probe riêng theo lịch, có rate limit và circuit breaker.

## 13. Observability cho outage và chế độ suy giảm

Spring AI 2.1.0 cung cấp metrics/tracing cho `ChatClient`, `ChatModel`, `EmbeddingModel`, `VectorStore` và advisor. Ứng dụng cần bổ sung metric cho breaker, fallback và degraded mode để biết người dùng đang được phục vụ bằng đường nào.

### 13.1. Metric cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Dependency call count | Số lần gọi vector store, reranker và từng model |
| Dependency latency | p50/p95/p99 theo operation |
| Error rate | Timeout, connection failure, 429, 5xx và lỗi cấu hình |
| Retry count | Số attempt bổ sung và tổng attempts/request |
| Circuit state | OPEN/CLOSED/HALF_OPEN theo dependency |
| Bulkhead rejection | Request bị từ chối vì hết concurrency/queue |
| Fallback count | Số request chuyển sang replica, lexical, cache hoặc model thứ hai |
| Degraded response rate | Tỷ lệ request trả trong chế độ suy giảm |
| Empty evidence rate | Request không có evidence sau retrieval/selection |
| Generation token/cost | Input/output token và chi phí theo provider/model |
| Queue depth/age | Backlog ingestion hoặc tác vụ async đang chờ |

Giữ metric labels có cardinality thấp: `dependency`, `operation`, `error_class`, `fallback_mode`, `outcome` và `model_tier` trong tập giá trị hữu hạn. Không gắn raw query, user ID, tenant ID, document ID hoặc exception message vào metric label.

### 13.2. Trace theo một request

Trace nên cho biết:

- Vector search attempt và latency.
- Breaker state và timeout outcome.
- Fallback strategy đã chọn.
- Candidate/selected counts.
- Reranker call hoặc skip reason.
- Generation provider/model đã sử dụng.
- Retry count và tổng thời gian.
- Citation/evaluation result.

Không ghi prompt hoặc document content mặc định. Spring AI mặc định không export prompt/completion và vector response content vì có thể chứa dữ liệu riêng tư; bật logging nội dung chỉ trong môi trường điều tra được kiểm soát và có thời hạn.

### 13.3. Alert theo tác động người dùng

Alert nên tập trung vào:

- Circuit breaker mở liên tục hoặc số dependency call thất bại tăng.
- Fallback rate vượt baseline.
- Request timeout hoặc 5xx vượt SLO.
- Secondary model gần chạm quota.
- Degraded mode kéo dài quá thời gian cho phép.
- Queue age hoặc ingestion lag vượt ngưỡng freshness.
- Citation validation failure hoặc grounded-answer rate giảm.
- Bulkhead rejection tăng do dependency chậm.

Không alert chỉ vì một request empty hợp lệ. Alert cần dựa trên tỷ lệ, thời gian kéo dài và mức độ ảnh hưởng.

## 14. Runbook khi vector store mất kết nối

Runbook dưới đây giúp đội vận hành xử lý theo thứ tự, tránh hành động làm sự cố lan rộng.

### Bước 1: Xác nhận sự cố

- Kiểm tra vector operation error rate và latency.
- Xác định collection/cluster/region bị ảnh hưởng.
- Kiểm tra DNS, TLS, credential, connection pool và network route.
- Xem breaker state và số request bị bulkhead từ chối.
- Phân biệt query outage với ingestion/upsert outage.

### Bước 2: Giữ ổn định ứng dụng

- Để breaker chặn các call mới nếu dependency đang lỗi.
- Dừng retry vượt quá ngân sách.
- Không restart toàn bộ application instance chỉ vì database ngoài ứng dụng bị down.
- Giữ các dependency độc lập hoạt động nếu chúng vẫn khỏe.
- Nếu có fallback, bật đúng chế độ đã được kiểm thử và ghi nhận degraded mode.

### Bước 3: Chọn đường phục vụ

- Ưu tiên replica đã xác nhận freshness và ACL.
- Nếu không có replica, dùng lexical index hoặc cache hợp lệ theo policy.
- Nếu không có evidence hợp lệ, trả trạng thái tạm thời unavailable/insufficient.
- Không gọi generation model với context rỗng để tạo câu trả lời.

### Bước 4: Điều tra và khắc phục

- Kiểm tra health cluster, disk, memory, index, connection limits và server logs.
- Kiểm tra schema metadata, vector dimension và embedding version.
- Khôi phục network/credential/config hoặc chuyển traffic theo quy trình DBA/platform.
- Với lỗi dữ liệu, cách ly collection/record hỏng và lên kế hoạch reindex.

### Bước 5: Phục hồi có kiểm soát

- Chờ breaker chuyển HALF_OPEN hoặc dùng probe nội bộ có giới hạn.
- Chạy synthetic query với dữ liệu test không nhạy cảm.
- Xác nhận query, metadata filter và ACL hoạt động.
- Kiểm tra ingestion backlog và index freshness.
- Tăng traffic dần, theo dõi latency/error rate.
- Tắt fallback sau khi primary ổn định qua cửa sổ quan sát.

### Bước 6: Đóng incident

- Ghi thời điểm bắt đầu/kết thúc, nguyên nhân và phạm vi ảnh hưởng.
- Ghi số request degraded, unavailable và bị timeout.
- Kiểm tra cache/replica có tạo answer stale không.
- Đối soát ingestion events chưa hoàn tất.
- Tạo action item cho timeout, capacity, alert hoặc runbook còn thiếu.

## 15. Runbook khi reranker mất kết nối

### Bước 1: Xác nhận lỗi

- Theo dõi reranker latency, timeout, 429/5xx và breaker state.
- Xác định lỗi ở model server, network, GPU capacity hay input schema.
- Kiểm tra candidate count và kích thước batch.
- Kiểm tra liệu lỗi chỉ xảy ra với một model/version hay toàn dịch vụ.

### Bước 2: Chọn degraded mode

- Nếu đã được đánh giá, chuyển sang ranking ban đầu từ retriever.
- Dùng threshold dành riêng cho chế độ không rerank.
- Có thể giảm `topK`/context size để hạn chế nhiễu, nhưng không thay đổi ACL.
- Nếu reranker là lớp policy bắt buộc, không bypass; chuyển unavailable hoặc failover sang reranker đã được phê duyệt.

### Bước 3: Khôi phục

- Kiểm tra model endpoint, GPU memory, queue và concurrency.
- Warm up model nếu cold start là nguyên nhân.
- Chạy test input/output schema và ranking sanity cases.
- Đóng breaker sau các probe thành công.
- Bật lại reranker theo tỷ lệ traffic tăng dần.
- So sánh citation support và answer quality trước/sau phục hồi.

## 16. Runbook khi generation model mất kết nối

### Bước 1: Phân loại lỗi provider

- 429/quota: xem `Retry-After`, requests/minute, tokens/minute và quota theo model.
- 5xx: kiểm tra status page, region và provider gateway.
- Timeout: xem thời gian queue, prompt size, output limit và network.
- 401/403: kiểm tra credential, scope, billing hoặc access policy; không retry liên tục.
- Content filter/refusal: giữ nguyên kết quả refusal; không xem là outage.
- Streaming disconnect: xác định đã gửi bao nhiêu chunk cho client.

### Bước 2: Quyết định failover

- Nếu secondary model đã được phê duyệt và còn quota, dùng cùng evidence snapshot.
- Kiểm tra data residency, provider policy, schema và context window.
- Tắt hoặc giới hạn tool calling nếu secondary model chưa hỗ trợ cùng capability.
- Chạy structured output, citation validation và evaluator như bình thường.
- Nếu không có secondary model hợp lệ, trả unavailable hoặc queue theo workflow đã công bố.

### Bước 3: Kiểm soát chi phí và retry

- Xác nhận retry ở SDK, Spring AI và application layer.
- Tắt retry chồng lặp nếu provider đã tự retry.
- Không retry request streaming sau khi đã phát output một phần.
- Đặt token/cost budget theo request.
- Theo dõi secondary provider quota để tránh chuyển toàn bộ tải sang một dependency dự phòng đang gần quá tải.

### Bước 4: Phục hồi

- Kiểm tra provider status và quota.
- Chạy một số request synthetic với prompt không chứa dữ liệu thật.
- Xác nhận response schema, finish reason và citation validation.
- Chuyển traffic về primary theo canary hoặc tỷ lệ tăng dần.
- Giữ secondary sẵn sàng nhưng tránh gửi traffic vượt capacity.

## 17. Xử lý ingestion và dữ liệu trong thời gian outage

Outage vector store có thể ảnh hưởng cả query lẫn ingestion. Hai luồng cần có trạng thái riêng.

### 17.1. Không đánh dấu ingestion hoàn tất sớm

Quy trình an toàn:

```mermaid
flowchart TD
    A[Source changed] --> B[Persist ingestion event]
    B --> C[Parse and chunk]
    C --> D[Generate embeddings]
    D --> E[Vector upsert]
    E -->|Acknowledged| F[Mark indexed version]
    E -->|Unavailable| G[Retry queue with bounded backoff]
    G --> H{Attempts exhausted?}
    H -->|No| E
    H -->|Yes| I[Dead-letter and alert]
```

Không xóa event trước khi vector store xác nhận upsert. Dùng idempotency key theo source/document/version/chunk để replay không tạo bản ghi trùng. Khi source đã đổi phiên bản mới trong lúc queue backlog, worker cần xử lý theo version policy để tránh ghi bản cũ đè bản mới.

### 17.2. Kiểm tra freshness khi phục hồi

Sau outage, đối chiếu:

- Số event đã nhận.
- Số event đang pending.
- Số event trong dead-letter queue.
- Số document/chunk đã embed.
- Số document/chunk đã upsert thành công.
- Version mới nhất của source so với version trong index.
- Các delete/revoke event đã được áp dụng chưa.

Không tuyên bố kho tri thức đã đồng bộ chỉ vì health endpoint trả UP. Cần kiểm tra dữ liệu thực và freshness lag.

### 17.3. Embedding provider cũng có thể tạo backlog

Nếu embedding provider lỗi trong ingestion, giữ source event ở trạng thái pending và retry theo policy riêng. Không upsert vector với embedding rỗng hoặc dimension không khớp. Query embedding failure cũng cần được phân loại riêng với vector database outage; database khỏe không có nghĩa retrieval hoàn tất nếu query embedding không tạo được.

## 18. Phục hồi circuit breaker và đưa traffic trở lại

Khi dependency báo khỏe trở lại, không nên đóng mọi breaker và chuyển toàn bộ traffic ngay lập tức.

Quy trình:

1. Kiểm tra health/status của dependency bằng probe nhẹ.
2. Để breaker chuyển HALF_OPEN hoặc cho phép một số probe được kiểm soát.
3. Gửi synthetic request có dữ liệu test và không chứa thông tin nhạy cảm.
4. Xác nhận latency, error rate và response schema.
5. Với vector store, xác nhận filter, collection, vector dimension và freshness.
6. Với reranker, xác nhận ranking sanity và score semantics.
7. Với generation, xác nhận token usage, structured output, refusal handling và citation validation.
8. Mở rộng concurrency/traffic dần.
9. Theo dõi fallback rate giảm và primary success rate tăng.
10. Chỉ tắt degraded mode sau khi qua cửa sổ ổn định.

Nếu dependency phục hồi rồi lại lỗi, breaker nên mở lại. Không ép đóng breaker bằng thao tác thủ công nếu chưa hiểu nguyên nhân. Việc reset thủ công chỉ dành cho người có quyền vận hành và phải được audit.

## 19. Kiểm thử fault injection và chaos scenarios

Không thể xác nhận runbook chỉ bằng cách đọc cấu hình. Cần chủ động tạo lỗi trong môi trường test/staging và xác nhận pipeline phản ứng đúng.

| Dependency | Fault injection | Kết quả mong đợi |
|---|---|---|
| Vector store | Connection refused | Retry giới hạn, breaker mở, fallback hoặc unavailable |
| Vector store | Response chậm vượt timeout | Request kết thúc trong deadline; không giữ thread vô hạn |
| Vector store | Trả empty list | Empty outcome, không mở breaker |
| Vector store | 401/403 | Không retry storm; cảnh báo credential/permission |
| Vector store | Replica lag | Fallback bị từ chối nếu vượt freshness policy |
| Reranker | Timeout/503 | Bypass chỉ khi degraded mode được phê duyệt |
| Reranker | Output sai schema | Fail validation; không âm thầm dùng score hỏng |
| Generation | 429 với Retry-After | Chờ đúng policy hoặc failover trong deadline |
| Generation | 5xx/connection reset | Retry giới hạn hoặc secondary model |
| Generation | Streaming disconnect sau chunk đầu | Không nối output mới vào response cũ |
| Generation | Refusal/content filter | Giữ refusal, không retry để né policy |
| Nhiều dependency | Vector và model cùng lỗi | Không tạo fallback cascade hoặc retry storm |
| Bulkhead | Vượt concurrency | Từ chối sớm, không làm cạn tài nguyên chung |

### 19.1. Test timeout và retry budget

Với fake server hoặc mock, cấu hình dependency phản hồi chậm. Xác nhận:

- Số attempts không vượt cấu hình.
- Tổng thời gian không vượt request deadline cộng sai số cho phép.
- Backoff có hoạt động.
- Không retry lỗi 4xx không được phép.
- Không retry khi breaker OPEN.
- Request cancellation giải phóng tài nguyên nếu client hỗ trợ.

### 19.2. Test breaker state

Gửi đủ số failure để breaker chuyển OPEN, xác nhận call tiếp theo bị chặn và fallback chạy. Sau thời gian chờ, xác nhận chỉ số probe giới hạn được gửi ở HALF_OPEN. Kiểm tra success đóng breaker và failure mở lại.

Không dựa vào sleep dài trong unit test. Dùng clock/time abstraction hoặc cấu hình thời gian ngắn cho test nếu thư viện hỗ trợ.

### 19.3. Test fallback không làm rò rỉ dữ liệu

Tạo hai tenant với evidence riêng. Khi vector store primary down và lexical fallback hoạt động, xác nhận:

- Filter tenant được truyền sang fallback.
- Citation ID thuộc evidence set của request.
- Cache key bao gồm scope.
- Model dự phòng không nhận dữ liệu ngoài quyền.
- Log không chứa document body hoặc token.

### 19.4. Test chất lượng trong degraded mode

Chạy gold set ở hai chế độ: normal và degraded. So sánh:

- Recall/precision của retrieval.
- Citation coverage và citation support.
- Grounded-answer rate.
- Abstention rate.
- Latency và cost.
- Tỷ lệ response bị validation từ chối.

Nếu degraded mode làm chất lượng thấp hơn ngưỡng chấp nhận, không bật tự động cho traffic thật. Hãy giảm phạm vi tính năng hoặc trả unavailable.

## 20. Bảng quyết định vận hành

| Dependency | Primary state | Fallback được phép | Response cuối |
|---|---|---|---|
| Vector store | Healthy | Vector retrieval bình thường | Answer theo evidence đã chọn |
| Vector store | Unavailable, replica fresh | Replica cùng ACL/version | Answer, đánh dấu degraded nội bộ |
| Vector store | Unavailable, lexical index fresh | Keyword/hybrid fallback cùng ACL | Answer theo evidence fallback |
| Vector store | Unavailable, cache hợp lệ | Cache đã revalidate | Answer theo evidence cache, ghi rõ freshness |
| Vector store | Unavailable, không evidence | Không có | `TEMPORARILY_UNAVAILABLE` hoặc `INSUFFICIENT_EVIDENCE` theo API contract |
| Reranker | Unavailable, vector candidates tốt | Ranking ban đầu đã được đánh giá | Answer degraded, vẫn validate citation |
| Reranker | Unavailable, ranking ban đầu không an toàn | Không có | Unavailable hoặc reranker dự phòng |
| Generation | Primary unavailable, secondary approved | Secondary model cùng policy | Answer sau validation đầy đủ |
| Generation | Tất cả model unavailable | Evidence-only response hoặc queue | Unavailable; không bịa câu trả lời |

`INSUFFICIENT_EVIDENCE` có nghĩa retrieval hoàn tất nhưng không có đủ bằng chứng. `TEMPORARILY_UNAVAILABLE` có nghĩa dependency không cho phép hoàn tất tác vụ hiện tại. Hai trạng thái không nên bị gộp vì cách người dùng xử lý khác nhau.

## 21. Lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Outage nhỏ làm request chờ rất lâu | Timeout lớn hoặc retry không giới hạn | Đặt timeout theo stage và deadline tổng |
| Provider quá tải nặng hơn sau khi retry | Retry đồng loạt, không jitter | Backoff, jitter, tôn trọng Retry-After và rate limiter |
| Breaker mở dù vector store vẫn khỏe | Empty result hoặc lỗi input bị tính là failure | Tách business outcome khỏi dependency failure |
| Breaker không mở khi dependency treo | Thiếu timeout hoặc failure predicate sai | Cấu hình timeout và record slow call/failure đúng |
| Reranker down làm toàn pipeline dừng | Không có degraded mode | Dùng ranking ban đầu nếu đã được đánh giá |
| Fallback model trả output không hợp lệ | Khác schema/capability | Chạy schema, citation và evaluator giống primary |
| Secondary provider quá tải sau failover | Không có quota/bulkhead riêng | Giới hạn concurrency và failover rate |
| Stream lặp câu hoặc citation | Retry sau khi đã phát partial output | Không nối stream mới; dùng terminal event hoặc response mới |
| Lỗi auth bị retry liên tục | Retry predicate quá rộng | Loại 4xx không transient và phát cảnh báo cấu hình |
| App bị restart khi vector store down | Liveness phụ thuộc external health | Giữ liveness nội bộ, readiness theo khả năng degraded |
| Cache trả evidence cũ | Không revalidate ACL/version/TTL | Kiểm tra policy hiện tại và freshness trước khi dùng |
| Ingestion mất document sau outage | Xóa event trước khi upsert xác nhận | Durable queue, checkpoint, idempotency và DLQ |
| Dashboard báo empty khi backend timeout | Exception bị chuyển thành list rỗng | Tách `EMPTY` và `DEPENDENCY_ERROR` |
| Hết thread khi reranker chậm | Không có bulkhead/pool riêng | Giới hạn concurrency và queue bounded |

## 22. Quy trình chuẩn bị trước sự cố

Trước khi triển khai production, đội vận hành cần có:

1. Danh sách dependency, endpoint, owner, quota và data classification.
2. Timeout và retry budget cho từng dependency.
3. Circuit breaker và bulkhead riêng cho vector store, reranker và từng model.
4. Fallback decision table đã được phê duyệt.
5. Health/readiness policy không gây restart cascade.
6. Dashboard, alert và trace cho dependency state/fallback mode.
7. Runbook khôi phục credential, network, cluster, index và provider quota.
8. Cơ chế ingestion queue/checkpoint/DLQ nếu vector write bị gián đoạn.
9. Gold set đánh giá degraded mode.
10. Fault-injection test và lịch diễn tập outage.

Không chờ đến khi provider mất kết nối mới quyết định có thể dùng model thứ hai hay không. Fallback cần được kiểm thử, phê duyệt về dữ liệu, capacity và chất lượng trước khi bật tự động.

## 23. Bài tập thực hành

Giả sử SPRING_AI_RAG dùng vector store chính, một reranker service và một chat model chính. Hệ thống có một lexical index độc lập và một chat model dự phòng đã được phê duyệt. Trong giờ cao điểm, vector store trả timeout, reranker bắt đầu 503 và chat model chính trả 429.

Hãy thực hiện:

1. Vẽ dependency graph và xác định failure domain của ba dịch vụ.
2. Đặt request deadline và timeout riêng cho vector, reranker và generation.
3. Xác định lỗi nào được retry, số attempts và backoff/jitter.
4. Tạo breaker và bulkhead riêng cho từng dependency.
5. Thiết kế fallback vector sang lexical index với cùng tenant/ACL và freshness policy.
6. Thiết kế degraded mode bỏ reranker chỉ khi ranking ban đầu đã được đánh giá.
7. Thiết kế failover model chính sang model dự phòng, giữ nguyên evidence snapshot và output validation.
8. Xác định response khi cả vector và lexical index đều không có evidence.
9. Xác định cách xử lý nếu stream generation đã phát một phần rồi bị ngắt.
10. Viết test breaker OPEN/HALF_OPEN và retry không vượt deadline.
11. Viết fault-injection test cho timeout, 429, 503, connection reset và auth failure.
12. Kiểm tra liveness/readiness không tạo restart cascade khi dependency dùng chung bị down.
13. Tạo dashboard fallback rate, degraded response rate, dependency latency và circuit state.
14. Diễn tập phục hồi, kiểm tra ingestion backlog, cache freshness và citation validity.

Bài tập đạt yêu cầu khi hệ thống không retry vô hạn, không gửi context rỗng cho generation, không bypass ACL/citation checks, không dùng model dự phòng chưa được phê duyệt và có thể quay về primary theo quy trình có kiểm soát.

## Kết luận

Khi kho vector, reranker hoặc mô hình sinh mất kết nối, SPRING_AI_RAG cần phản ứng theo từng failure domain. Timeout giới hạn thời gian của một lần gọi; retry có giới hạn và backoff xử lý lỗi tạm thời; circuit breaker ngăn tiếp tục gọi dependency đang lỗi; bulkhead bảo vệ tài nguyên của các nhánh khác. Vector store có thể chuyển sang replica, lexical index hoặc cache đã revalidate; reranker có thể được bỏ qua nếu chế độ đó đã được đánh giá; generation có thể failover sang model được phê duyệt và phải chạy lại toàn bộ validation. Khi không còn evidence hoặc model hợp lệ, hệ thống cần trả trạng thái thiếu bằng chứng hoặc tạm thời unavailable. Liveness không phụ thuộc dịch vụ ngoài ứng dụng, readiness phản ánh khả năng phục vụ thực tế, còn runbook phải bao gồm cả phục hồi index, backlog và chất lượng câu trả lời sau outage.

## Tài liệu tham khảo

- [Spring AI 2.1.0 Reference: Retry](https://docs.spring.io/spring-ai/reference/resilience/retry.html)
- [Spring AI 2.1.0 Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Cloud CircuitBreaker: Resilience4j](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j.html)
- [Spring Cloud CircuitBreaker: Bulkhead Support](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-pattern-supporting.html)
- [Resilience4j: CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j: Retry](https://resilience4j.readme.io/docs/retry)
- [Spring Boot 4.2 Reference: Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
