# Lập quy trình khôi phục khi dịch vụ embeddings hoặc kho vector ngừng đáp ứng

Ứng dụng Spring AI phụ thuộc vào hai dịch vụ có thể gặp sự cố độc lập: dịch vụ tạo embedding và kho vector. Nếu nhà cung cấp embedding ngừng đáp ứng, ứng dụng không thể tạo vector cho tài liệu mới hoặc câu hỏi mới. Nếu vector store ngừng đáp ứng, ứng dụng có thể không ghi được tài liệu hoặc không truy xuất được ngữ cảnh cho RAG. Một quy trình khôi phục tốt phải nhận diện đúng thành phần lỗi, giới hạn ảnh hưởng, giữ dữ liệu chờ xử lý và khôi phục từng luồng theo thứ tự có thể kiểm chứng.

Bài này xây dựng runbook cho ứng dụng dùng Spring AI EmbeddingModel và VectorStore: phát hiện sự cố, đặt timeout và retry có giới hạn, dùng circuit breaker và bulkhead, chuyển sang chế độ suy giảm an toàn, phục hồi ingestion, kiểm tra tính toàn vẹn và đưa traffic trở lại. Các ngưỡng trong ví dụ là điểm khởi đầu để thử nghiệm; mỗi hệ thống cần xác định RTO, RPO và SLO theo nghiệp vụ.

## 1. Xác định các luồng phụ thuộc

Một ứng dụng embeddings/vector store thường có ba luồng:

1. **Ingestion:** nhận tài liệu, chuẩn hóa/chunk, gọi EmbeddingModel, rồi ghi Document và vector vào VectorStore.
2. **Retrieval:** nhận câu hỏi, gọi EmbeddingModel để tạo query vector, tìm kiếm qua VectorStore, rồi chuyển các Document liên quan vào bước tạo câu trả lời.
3. **Reconciliation/rebuild:** đối chiếu nguồn dữ liệu gốc với vector store, nạp lại các tài liệu còn thiếu hoặc tạo lại embedding khi cần.

Hai dịch vụ có thể hỏng độc lập hoặc đồng thời:

~~~mermaid
flowchart TD
    A["Nguồn tài liệu"] --> B["Chunking / metadata"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore"]
    D --> E["Index và truy xuất"]
    Q["Câu hỏi"] --> M["EmbeddingModel"]
    M --> V["VectorStore search"]
    E --> V
    V --> R["RAG context"]
    R --> G["LLM / câu trả lời"]
~~~

Nếu embedding provider lỗi nhưng vector store vẫn hoạt động, dữ liệu đã index vẫn còn trong kho; tuy nhiên truy vấn bằng text vẫn có thể thất bại vì cần tạo query embedding. Nếu vector store lỗi nhưng embedding provider còn hoạt động, ứng dụng có thể tạo vector nhưng chưa có nơi lưu hoặc truy xuất. Hai tình huống cần cách suy giảm khác nhau.

Đừng gộp cả hai thành một trạng thái chung như `AI_DOWN`. Hãy theo dõi riêng `embedding_provider` và `vector_store`, đồng thời ghi nhận lỗi theo thao tác: embed document, embed query, upsert, search và delete.

## 2. Định nghĩa mức độ sự cố và mục tiêu khôi phục

Trước khi viết runbook, nhóm vận hành cần thống nhất các mục tiêu:

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục chức năng.
- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc thời gian cập nhật tối đa có thể mất sau sự cố.
- **SLO:** mục tiêu độ sẵn sàng, latency và chất lượng retrieval.
- **Degraded mode:** chức năng tối thiểu còn được cung cấp trong thời gian phụ thuộc chính bị lỗi.

Ví dụ bảng phân loại:

| Mức | Triệu chứng | Ảnh hưởng | Hành động đầu tiên |
|---|---|---|---|
| SEV-1 | Cả embedding và vector store không truy cập được | RAG không thể truy xuất; ingestion dừng | Kích hoạt incident, bật chế độ không truy xuất và bảo toàn queue |
| SEV-2 | Vector store lỗi trên diện rộng | Search và ghi vector thất bại | Mở circuit breaker, dừng retry dồn dập, giữ ingestion trong outbox |
| SEV-2 | Embedding provider lỗi hoặc hết quota | Query embedding và ingestion mới thất bại | Giới hạn request, dùng cache/fallback phù hợp, giữ tài liệu chờ embed |
| SEV-3 | Latency tăng, lỗi theo region/tenant | Một phần traffic bị ảnh hưởng | Giảm concurrency, chuyển endpoint/region nếu đã kiểm thử |
| SEV-3 | Một batch ingestion thất bại | Tài liệu mới bị trễ | Retry có giới hạn và đưa item lỗi vào dead-letter queue |

Không dùng bảng này thay cho quy trình phân loại incident của tổ chức. Hãy gán owner cho embedding provider, vector database, ứng dụng và dữ liệu nguồn để mỗi bước khôi phục có người chịu trách nhiệm.

## 3. Phát hiện lỗi và phân biệt nguyên nhân

Các triệu chứng thường gặp:

| Thành phần | Dấu hiệu | Nguyên nhân có thể |
|---|---|---|
| Embedding provider | Timeout, HTTP 429, 5xx | Quá tải, quota, rate limit, sự cố provider hoặc mạng |
| Embedding provider | HTTP 401/403 | API key hết hạn, sai quyền hoặc cấu hình |
| Embedding provider | HTTP 400 / lỗi validation | Input quá dài, model không hợp lệ, request sai |
| Vector store | Connection refused / timeout | Service down, DNS, firewall, TLS hoặc network |
| Vector store | Authentication/authorization error | Credential, IAM hoặc role database |
| Vector store | Dimension mismatch | Model hoặc cấu hình dimensions không khớp index |
| Vector store | Search chậm, timeout | Index quá tải, thiếu tài nguyên, filter/index kém hiệu quả |
| Ingestion | Ghi thành công một phần | Batch hoặc retry không có idempotency |
| Retrieval | Kết quả rỗng bất thường | Index thiếu dữ liệu, filter sai, model/version lệch hoặc threshold quá cao |

Phân loại lỗi trước khi retry:

- Lỗi tạm thời: timeout, kết nối bị reset, HTTP 429 hoặc 5xx theo chính sách provider.
- Lỗi cấu hình/quyền: 401, 403, sai endpoint, TLS certificate không hợp lệ. Sửa cấu hình trước; retry liên tục không giải quyết được.
- Lỗi dữ liệu: input vượt giới hạn, metadata sai kiểu, dimensions không khớp. Đưa item lỗi vào hàng chờ xử lý riêng, không retry vô hạn.
- Lỗi tải: latency tăng, connection pool cạn, queue phình. Giảm concurrency và áp dụng backpressure.

Không coi một kết quả search rỗng là bằng chứng vector store đã ngừng hoạt động. Cần phân biệt healthy-but-no-match với lỗi kết nối, lỗi truy vấn hoặc index chưa có dữ liệu.

## 4. Đặt timeout, retry và backoff có giới hạn

Mỗi request ra ngoài cần timeout rõ ràng ở tầng HTTP/client và ở tầng xử lý nghiệp vụ. Nếu không có timeout, thread hoặc connection có thể bị giữ lâu, khiến lỗi ở một dịch vụ lan sang toàn bộ ứng dụng.

Nguyên tắc:

- Đặt connect timeout và response/read timeout cho client của embedding provider và vector store.
- Giới hạn tổng thời gian của một request theo deadline phía caller.
- Retry chỉ lỗi tạm thời; không retry lỗi xác thực, lỗi validation hoặc dimension mismatch.
- Dùng exponential backoff kèm jitter để nhiều instance không retry cùng một thời điểm.
- Tôn trọng Retry-After khi provider trả rate limit.
- Giới hạn tổng số lần thử và tổng thời gian retry; sau đó trả lỗi có kiểm soát hoặc đưa tác vụ vào queue.

Spring AI có cấu hình retry ở một số provider. Ví dụ tài liệu OpenAI Embeddings mô tả các thuộc tính spring.ai.retry.*, gồm số lần thử, backoff và cách phân loại HTTP error. Đây là cấu hình theo provider; không được giả định mọi EmbeddingModel hoặc VectorStore dùng chung chính sách retry giống nhau. Kiểm tra tài liệu adapter thực tế và tránh chồng nhiều lớp retry khiến tổng số request tăng theo cấp số nhân.

Ví dụ cấu hình minh họa cho provider hỗ trợ prefix retry của Spring AI:

~~~yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 5s
      on-client-errors: false
~~~

Các giá trị trên chỉ là ví dụ khởi điểm, không phải cấu hình mặc định cho mọi provider. Với HTTP 429, cần kiểm tra adapter có hỗ trợ tôn trọng Retry-After hay phải tự triển khai chính sách.

Một lần gọi embedding hoặc ghi vector có thể đã được server xử lý dù client hết timeout trước khi nhận response. Vì vậy, retry ghi dữ liệu cần có chiến lược idempotency ở tầng ứng dụng hoặc backend. Dùng ID ổn định theo nguồn tài liệu/chunk/version và xác minh semantics upsert của adapter; không giả định VectorStore.add() có cùng hành vi ghi trùng ở mọi backend.

## 5. Dùng circuit breaker và bulkhead để chặn lỗi lan rộng

Retry phù hợp với lỗi ngắn hạn. Nếu dịch vụ đã lỗi liên tục, tiếp tục gửi request sẽ làm tăng tải và kéo dài thời gian phục hồi.

**Circuit breaker** có ba trạng thái thường gặp:

- CLOSED: cho phép request đi qua và ghi nhận kết quả.
- OPEN: từ chối nhanh request mới khi tỷ lệ lỗi vượt ngưỡng.
- HALF_OPEN: cho phép một số request thử để xác định dịch vụ đã phục hồi chưa.

**Bulkhead** giới hạn số request đồng thời đến một phụ thuộc. Khi provider bị chậm, bulkhead giúp tránh tất cả thread/connection của ứng dụng bị chiếm hết.

Resilience4j cung cấp các module CircuitBreaker, Retry, Bulkhead, RateLimiter và TimeLimiter; có thể kết hợp decorator theo đúng nhu cầu. Không bật tất cả chỉ vì thư viện hỗ trợ chúng. Bắt đầu với timeout, retry có giới hạn, circuit breaker và giới hạn concurrency; thêm rate limiter nếu quota provider yêu cầu.

Ví dụ cấu hình Resilience4j:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      embeddingProvider:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
      vectorStore:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 3
  bulkhead:
    instances:
      embeddingProvider:
        maxConcurrentCalls: 8
        maxWaitDuration: 100ms
      vectorStore:
        maxConcurrentCalls: 20
        maxWaitDuration: 100ms
~~~

Các ngưỡng phải được điều chỉnh theo latency, throughput, quota, pool size và số instance. Nếu ứng dụng có nhiều replica, concurrency tổng bằng giới hạn mỗi replica nhân với số replica. Circuit breaker cũng nên tách theo phụ thuộc hoặc endpoint; một provider lỗi không nên mở circuit cho một vector store độc lập.

Với thao tác blocking, TimeLimiter không thay thế connect/read timeout của HTTP client. Hủy một future không bảo đảm request I/O bên dưới đã dừng. Luôn đặt timeout ở client thực thi network call.

## 6. Giữ ingestion an toàn bằng outbox và hàng chờ

Khi embedding provider hoặc vector store không sẵn sàng, không nên đánh dấu tài liệu đã index thành công. Tách trạng thái xử lý tài liệu khỏi request đồng bộ:

~~~mermaid
flowchart TD
    A["Nhận tài liệu"] --> B["Lưu nguồn + outbox record"]
    B --> C["Worker lấy job"]
    C --> D["Chunk và tạo embedding"]
    D --> E["Ghi VectorStore"]
    E --> F["Xác minh / đánh dấu INDEXED"]
    D -->|Tạm lỗi| G["Retry queue với backoff"]
    E -->|Tạm lỗi| G
    G --> C
    D -->|Lỗi dữ liệu vĩnh viễn| H["Dead-letter queue"]
    E -->|Lỗi không thể retry| H
~~~

Một outbox record nên lưu tối thiểu:

- ID tài liệu nguồn và version.
- Trạng thái: PENDING, EMBEDDING, UPSERTING, INDEXED hoặc FAILED.
- Số lần thử, thời điểm thử tiếp theo và mã lỗi gần nhất.
- Model/provider/version dùng để tạo embedding.
- Checksum hoặc version nội dung để nhận biết tài liệu đã thay đổi.

Nguồn tài liệu gốc nên được giữ trong hệ thống lưu trữ có độ bền phù hợp. Vector store là chỉ mục phục vụ retrieval; không nên là bản sao duy nhất của nội dung nghiệp vụ nếu tổ chức cần khả năng rebuild.

Khi dịch vụ phục hồi, replay queue theo batch nhỏ, giới hạn concurrency và rate limit. Dùng ID ổn định để tránh tạo bản ghi trùng sau timeout không rõ kết quả. Job lỗi nhiều lần cần chuyển sang dead-letter queue và có công cụ replay sau khi sửa nguyên nhân.

## 7. Chế độ suy giảm khi embedding provider ngừng đáp ứng

Khi provider tạo embedding lỗi, cần xác định đường nào vẫn hoạt động:

- Ingestion mới: giữ tài liệu ở trạng thái PENDING, không bỏ nội dung.
- Retrieval bằng câu hỏi mới: nếu không tạo được query embedding, vector search bằng text không thể tiếp tục theo luồng thông thường.
- Retrieval có vector đã cache: có thể dùng query embedding đã lưu nếu còn hợp lệ với đúng model, revision, dimensions và task type.
- Keyword/full-text fallback: chỉ dùng nếu hệ thống đã triển khai và đánh giá đường tìm kiếm đó.

Spring AI có overload tìm kiếm bằng query embedding do ứng dụng cung cấp, nhưng chỉ một số adapter hỗ trợ; implementation mặc định có thể ném UnsupportedOperationException. Chỉ dùng cache hoặc vector do ứng dụng cung cấp khi adapter cụ thể hỗ trợ và vector thuộc đúng embedding space. Vector cùng số chiều nhưng từ model khác vẫn có thể cho kết quả sai mà không báo lỗi.

Fallback phải minh bạch với lớp nghiệp vụ:

- Nếu lexical search có kết quả, trả về kết quả theo thứ hạng lexical và ghi nhận chế độ degraded.
- Nếu không có fallback đáng tin cậy, thông báo tạm thời không thể truy xuất tri thức và không tạo câu trả lời như thể đã tìm được context.
- Với câu hỏi cần dữ liệu mới hoặc có ràng buộc quyền truy cập, không dùng cache cũ nếu không thể chứng minh nó còn hợp lệ.
- Không bỏ metadata filter, tenant scope hoặc authorization để cố trả về kết quả.

## 8. Chế độ suy giảm khi vector store ngừng đáp ứng

Nếu vector store down nhưng embedding provider còn hoạt động:

- Dừng hoặc giảm tốc ingestion, giữ job trong outbox.
- Mở circuit breaker để search không chờ timeout lặp lại.
- Chuyển retrieval sang lexical index hoặc cache đã được kiểm soát nếu có.
- Không trả kết quả cache thuộc tenant khác hoặc vượt phạm vi quyền.
- Không báo ingestion hoàn tất cho đến khi vector được ghi và xác minh.
- Giữ các request ghi có thể replay; không giữ vô hạn request đồng bộ trong memory.

Nếu chỉ một shard, region hoặc tenant bị ảnh hưởng, cô lập phạm vi lỗi thay vì đánh dấu toàn bộ hệ thống down. Điều này yêu cầu health check và metric theo endpoint/cluster/shard nếu backend cung cấp.

Không tự động chuyển sang một vector store khác chỉ vì nó đang trả lời. Backend dự phòng phải có dữ liệu tương thích, cùng model/vector space, cùng metadata và quyền truy cập. Nếu chưa đồng bộ, chuyển đổi có thể trả kết quả thiếu hoặc sai.

## 9. Health check, readiness và liveness trong Spring Boot

Spring Boot Actuator cung cấp health endpoint và các probe liveness/readiness. Hai probe có mục đích khác nhau:

- **Liveness:** ứng dụng process còn hoạt động và có thể tiếp tục chạy hay không.
- **Readiness:** instance có thể nhận traffic theo chức năng mà nó cam kết cung cấp hay không.

Không đưa mọi external dependency vào liveness. Nếu vector database hoặc embedding provider bị lỗi và liveness chuyển sang DOWN, Kubernetes có thể restart đồng loạt tất cả instance, làm tăng tải lên dịch vụ đang gặp sự cố.

Readiness cần được quyết định theo degraded mode. Nếu ứng dụng có lexical fallback và vẫn phục vụ được một phần chức năng, instance có thể vẫn READY. Nếu retrieval là chức năng bắt buộc và không có fallback, custom readiness indicator có thể từ chối traffic search cho instance đó.

Cấu hình probe cơ bản:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Spring Boot tự cung cấp các health group /actuator/health/liveness và /actuator/health/readiness khi probes được bật. Có thể thêm custom health indicator vào readiness group, nhưng không nên thêm external check vào liveness.

Ví dụ định nghĩa policy riêng cho readiness:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,retrievalCapability
        liveness:
          include: livenessState
~~~

retrievalCapability là custom HealthIndicator do ứng dụng triển khai; nó có thể đánh giá trạng thái circuit breaker, khả năng dùng fallback và một probe nhẹ tới vector store. VectorStore không có một health/ping method portable cho mọi adapter, vì vậy probe phải được triển khai theo backend và có timeout ngắn. Không chạy truy vấn embedding tốn phí hoặc mutation ghi dữ liệu trong mỗi lần Kubernetes probe.

Nếu Actuator chạy trên management port riêng, probe có thể thành công trong khi HTTP server chính không nhận request. Spring Boot hỗ trợ thêm probe path trên main port bằng management.endpoint.health.probes.add-additional-paths=true; cân nhắc cấu hình này khi triển khai Kubernetes.

## 10. Runbook khôi phục theo từng giai đoạn

### Giai đoạn A — Tuyên bố và khoanh vùng incident

1. Ghi thời điểm bắt đầu, region, tenant, endpoint và request ID bị ảnh hưởng.
2. Xác định lỗi nằm ở embedding provider, vector store, mạng, credential, quota hay dữ liệu.
3. Tạm dừng migration/schema change, xóa index và thao tác destructive.
4. Chuyển ingestion sang queue/outbox; không nhận trạng thái INDEXED khi chưa ghi thành công.
5. Thông báo trạng thái degraded và người chịu trách nhiệm điều phối.

### Giai đoạn B — Ổn định hệ thống

1. Kiểm tra timeout, connection pool, DNS, TLS và network route.
2. Kiểm tra quota/rate limit, API key, IAM và giới hạn region.
3. Giữ circuit breaker mở trong khi dịch vụ đang lỗi liên tục.
4. Giảm concurrency và tốc độ replay để tránh dồn tải.
5. Bật lexical/cache fallback đã kiểm thử nếu có.
6. Theo dõi queue depth, retry count, dead-letter count và p95 latency.

### Giai đoạn C — Khôi phục phụ thuộc

Với embedding provider:

- Xác nhận endpoint/model/region và credential.
- Kiểm tra quota, rate limit và response code.
- Gửi một request canary nhỏ với input đã biết.
- So sánh dimensions và model identifier với index hiện tại.
- Chỉ mở circuit sau khi các probe thành công ổn định.

Với vector store:

- Xác nhận cluster/database đã sẵn sàng và endpoint đúng.
- Kiểm tra credential, connection pool, index/collection và trạng thái shard.
- Chạy truy vấn đọc nhẹ trên một tenant/collection canary.
- Kiểm tra dimensions, metric, metadata filter và quyền.
- Xác minh snapshot/backup trước khi chạy thao tác phục hồi có thể thay đổi dữ liệu.

### Giai đoạn D — Replay và đối soát dữ liệu

1. Replay một batch nhỏ từ outbox.
2. Xác minh ID, version, metadata và dimensions của vector.
3. So sánh số job PENDING với số object đã index.
4. Kiểm tra checksum/version của nguồn tài liệu để phát hiện bản ghi thiếu hoặc cũ.
5. Tăng batch size và concurrency từ từ khi latency/error rate ổn định.
6. Chuyển item lỗi vĩnh viễn sang dead-letter queue để xử lý riêng.

Nếu vector store bị mất dữ liệu, ưu tiên restore snapshot theo quy trình backend, sau đó replay phần thay đổi sau thời điểm snapshot. Nếu không có backup vector nhưng còn nguồn tài liệu gốc, có thể rebuild bằng cách chunk và embed lại. Rebuild cần kiểm tra model version, chi phí token, quota và thời gian xử lý trước khi bắt đầu.

### Giai đoạn E — Mở lại traffic

1. Chạy smoke test ingestion và retrieval bằng credentials production.
2. Kiểm tra tenant isolation, filter và quyền truy cập.
3. Mở circuit ở HALF_OPEN hoặc gửi canary qua một tỷ lệ traffic nhỏ.
4. Theo dõi lỗi, latency p95, queue depth và chất lượng Recall@k.
5. Tăng traffic theo từng bước; dừng tăng nếu error rate hoặc latency vượt SLO.
6. Chỉ tắt degraded mode khi cả search và ingestion đạt tiêu chí phục hồi.

## 11. Backup, restore và rebuild embedding

Kế hoạch khôi phục phải xác định nguồn nào là source of truth:

| Dữ liệu | Nơi lưu bền vững | Cách khôi phục |
|---|---|---|
| Tài liệu gốc | Object storage, database nghiệp vụ hoặc kho tài liệu | Restore theo backup/PITR của hệ thống nguồn |
| Metadata nghiệp vụ | Database nguồn | Restore và đối chiếu version |
| Chunking configuration | Versioned config/code | Dùng lại đúng version đã phát hành |
| Embedding model/version | Model registry hoặc deployment config | Dùng đúng model profile hoặc lập kế hoạch re-embed |
| Vector/index | Snapshot của backend hoặc rebuild | Restore snapshot rồi replay; nếu không có thì re-embed từ nguồn |
| Ingestion state/outbox | Database bền vững | Replay job chưa hoàn tất và đối soát |

Snapshot vector store không thay thế backup tài liệu gốc. Ngược lại, chỉ có tài liệu gốc cũng không bảo đảm rebuild nhanh: embedding có thể tốn phí, bị quota giới hạn và phụ thuộc model provider.

Khi thay embedding model, không trộn vector cũ và mới trong cùng một không gian chỉ vì dimensions giống nhau. Tạo index/collection version mới, nạp lại toàn bộ vector, kiểm tra retrieval rồi chuyển traffic. Giữ index cũ cho đến khi quá trình cutover và rollback hoàn tất.

Đặt lịch diễn tập restore. Một backup chưa từng được restore thử không chứng minh hệ thống có thể khôi phục trong RTO.

## 12. Đo lường và cảnh báo

Theo dõi metric riêng cho hai phụ thuộc và từng thao tác:

| Metric | Dùng để phát hiện |
|---|---|
| embedding_requests_total theo outcome/provider/model | Tỷ lệ lỗi hoặc provider/model cụ thể |
| embedding_latency_seconds p50/p95/p99 | Provider chậm hoặc timeout |
| embedding_tokens_total và quota/rate-limit count | Hết quota hoặc tăng chi phí |
| vectorstore_requests_total theo operation/outcome | Lỗi add/search/delete |
| vectorstore_latency_seconds theo operation | Search hoặc write chậm |
| Circuit breaker state | Phụ thuộc đang OPEN/HALF_OPEN |
| Bulkhead rejected calls | Quá tải concurrency |
| Outbox queue depth và oldest age | Ingestion backlog tăng |
| Retry count và dead-letter count | Tác vụ không thể tự phục hồi |
| Index/document count và last successful ingest | Dữ liệu thiếu hoặc ingest dừng |
| Retrieval Recall@k trên canary | Khôi phục hạ tầng nhưng chất lượng search suy giảm |

Cảnh báo nên dựa trên tỷ lệ và thời gian kéo dài, không chỉ một lỗi đơn lẻ. Ví dụ: cảnh báo khi tỷ lệ lỗi embedding vượt ngưỡng trong vài phút, queue oldest age vượt RTO của ingestion, hoặc vector search p95 liên tục vượt SLO.

Không ghi API key, nội dung nhạy cảm hoặc toàn bộ prompt vào log để điều tra. Dùng request ID, provider request ID, model/version, operation, status code và metadata đã được lọc.

## 13. Kiểm thử tình huống sự cố

Tạo bài kiểm thử có kiểm soát trong staging hoặc môi trường fault injection:

| Tình huống | Kết quả mong đợi |
|---|---|
| Embedding provider trả 429 | Backoff, giới hạn concurrency, không retry vô hạn |
| Embedding provider timeout | Circuit breaker mở theo ngưỡng, ingestion vào queue |
| Embedding provider trả 401 | Báo lỗi cấu hình, không lặp retry |
| Vector store mất kết nối | Search chuyển degraded mode, write được giữ trong outbox |
| Vector store trả dimension mismatch | Item vào dead-letter; không retry liên tục |
| Một batch ghi thành công một phần | Replay an toàn, không tạo duplicate ngoài ý muốn |
| Cả hai phụ thuộc cùng down | Ứng dụng không crash-loop; trả trạng thái degraded có kiểm soát |
| Dịch vụ phục hồi | Canary, replay có giới hạn, đối soát dữ liệu và tăng traffic dần |
| Restore snapshot | Khôi phục trong RTO/RPO và truy vấn canary đạt chất lượng |
| Thay model embedding | Index mới được xây và kiểm tra trước cutover |

Sau mỗi lần diễn tập, ghi lại thời gian phát hiện, thời gian khôi phục, số job replay, số bản ghi thiếu/trùng và mức suy giảm Recall@k. Cập nhật runbook nếu thao tác thực tế khác hướng dẫn.

## 14. Những lỗi khôi phục thường gặp

**Retry không giới hạn.** Nhiều instance cùng retry có thể tạo retry storm. Đặt max attempts, backoff, jitter và circuit breaker.

**Retry lỗi xác thực hoặc validation.** 401/403, input không hợp lệ và dimension mismatch cần sửa nguyên nhân; retry chỉ tăng tải và log.

**Không có outbox.** Khi dịch vụ down, request ingestion mất dữ liệu hoặc giữ job trong memory. Lưu job vào queue/database bền vững trước khi xác nhận tiếp nhận.

**Không xử lý kết quả ghi không rõ ràng.** Timeout có thể xảy ra sau khi backend đã ghi. Dùng ID ổn định, upsert semantics đã kiểm tra và reconciliation.

**Đưa external service vào liveness.** Kubernetes có thể restart tất cả instance khi database down, gây cascading failure. Liveness chỉ phản ánh sức khỏe process; readiness phản ánh khả năng phục vụ.

**Fallback làm mất ranh giới bảo mật.** Không bỏ tenant filter hoặc authorization khi chuyển sang lexical search/cache.

**Dùng vector từ model khác.** Cùng dimensions không có nghĩa cùng embedding space. Kiểm tra model/version/task type trước khi tái sử dụng query embedding.

**Restore nhưng không replay dữ liệu sau snapshot.** Snapshot có thể cũ hơn source of truth. Đối chiếu outbox và version để bù phần thay đổi.

**Mở traffic ngay sau một probe thành công.** Một request thành công không chứng minh throughput hoặc index đã ổn định. Canary và mở tải từng bước.

## 15. Checklist vận hành và khôi phục

- [ ] Có owner, escalation path, RTO, RPO và SLO cho embedding provider và vector store.
- [ ] Có timeout kết nối và response cho mọi client network.
- [ ] Retry chỉ áp dụng lỗi tạm thời, có backoff/jitter và giới hạn tổng thời gian.
- [ ] Circuit breaker và bulkhead được cấu hình riêng cho từng dependency.
- [ ] Ingestion có outbox/queue bền vững, retry state và dead-letter queue.
- [ ] Ghi vector có ID/version ổn định và quy tắc xử lý kết quả timeout không rõ ràng.
- [ ] Nguồn tài liệu gốc được backup độc lập với vector store.
- [ ] Có snapshot/restore hoặc quy trình rebuild và replay đã được diễn tập.
- [ ] Có degraded mode không bỏ tenant scope hoặc authorization.
- [ ] Liveness không phụ thuộc external services; readiness phản ánh khả năng phục vụ thực tế.
- [ ] Có canary và smoke test cho embedding, upsert, search, filter và tenant isolation.
- [ ] Theo dõi error rate, latency, circuit state, queue age, retry và Recall@k.
- [ ] Có quy trình re-embed khi model/version thay đổi.
- [ ] Đã diễn tập incident, restore, replay và mở lại traffic theo từng bước.

Khả năng phục hồi của hệ thống embeddings không chỉ là khởi động lại provider hoặc database. Ứng dụng cần giữ tài liệu nguồn và trạng thái ingestion bền vững, giới hạn retry để tránh khuếch đại sự cố, phân biệt liveness với readiness và xác minh dữ liệu sau restore. Với Spring AI, EmbeddingModel và VectorStore tạo abstraction thuận tiện cho luồng bình thường; runbook vẫn phải dựa trên timeout, health check, semantics ghi/xóa và khả năng native của từng adapter. Chỉ đưa traffic trở lại khi cả tính sẵn sàng lẫn chất lượng retrieval đã được kiểm chứng.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — OpenAI Embeddings retry properties](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring Boot — Actuator Health, Liveness and Readiness](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Resilience4j — Getting Started](https://resilience4j.readme.io/docs/getting-started)
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
