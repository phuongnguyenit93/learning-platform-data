# Batch embedding, giới hạn song song và xử lý giới hạn tốc độ

Khi nạp hàng nghìn hoặc hàng triệu chunk vào hệ thống RAG, gọi embedding tuần tự từng chunk thường làm ingestion chậm và tốn chi phí điều phối. Gửi tất cả chunk trong một request cũng không an toàn: provider có giới hạn số input, token trên request, kích thước payload và tốc độ gọi API. Nếu tạo quá nhiều request đồng thời, ứng dụng có thể nhận lỗi 429, timeout, retry dây chuyền hoặc làm cạn tài nguyên.

Trong SPRING_AI_RAG, cần phối hợp bốn cơ chế riêng biệt: batching để gom input phù hợp cho mỗi lần gọi; concurrency limit để giới hạn số request đang chạy; rate limit để tuân thủ quota theo thời gian; và backpressure để điều tiết lượng công việc chờ xử lý. Các cơ chế này bổ sung cho nhau. Tăng batch size không thay thế rate limiter; giảm concurrency không tự bảo đảm tuân thủ token-per-minute; retry không kiểm soát có thể làm tình trạng quá tải nặng hơn.

Bài học này trình bày cách thiết kế pipeline embedding có thông lượng ổn định, xử lý quota theo request và token, phục hồi lỗi có kiểm soát, lưu checkpoint để chạy lại an toàn và bảo đảm các tenant không chiếm hết năng lực dùng chung.

## 1. Phân biệt batching, concurrency và rate limiting

Ba khái niệm thường bị gộp thành một tham số nhưng giải quyết các vấn đề khác nhau.

- **Batching:** gom nhiều văn bản vào một request embedding. Mục tiêu là giảm overhead mỗi lần gọi và tận dụng khả năng xử lý nhiều input của provider.
- **Concurrency:** giới hạn số request đang được xử lý cùng lúc. Mục tiêu là bảo vệ ứng dụng, provider connection và tài nguyên.
- **Rate limiting:** giới hạn số request hoặc token được gửi trong một khoảng thời gian. Mục tiêu là tuân thủ RPM, TPM hoặc quota của provider.
- **Backpressure:** điều tiết producer khi consumer không xử lý kịp. Mục tiêu là tránh queue tăng vô hạn và cạn bộ nhớ.

Ví dụ, batch size là 64 input, concurrency là 4 và giới hạn là 120 request/phút. Ứng dụng có thể có tối đa bốn request embedding đang chạy, mỗi request mang tối đa 64 input, nhưng vẫn phải bảo đảm tổng số request không vượt 120/phút và tổng token không vượt TPM.

| Cơ chế | Giới hạn chính | Không tự giải quyết |
|---|---|---|
| Batch size | Input/token trong một request | RPM/TPM theo thời gian |
| Concurrency | Request đang chạy | Quota theo phút |
| Rate limiter | Request/token theo thời gian | Queue và bộ nhớ không giới hạn |
| Backpressure | Công việc chờ và tốc độ producer | Quota của provider nếu không có limiter |

Một pipeline ổn định cần phối hợp cả bốn.

## 2. Hiểu các giới hạn của embedding provider

Không có một giới hạn duy nhất áp dụng cho mọi embedding model. Cần đọc hợp đồng của provider và model đang sử dụng.

Các giới hạn thường gặp:

| Giới hạn | Ý nghĩa | Khi vượt ngưỡng |
|---|---|---|
| Max tokens per input | Số token tối đa trong một văn bản | Input bị từ chối hoặc cắt |
| Max inputs per request | Số văn bản tối đa trong một batch | Request không hợp lệ |
| Max tokens per request | Tổng token của tất cả input trong request | Request bị từ chối |
| Requests per minute (RPM) | Số request được gửi mỗi phút | Có thể nhận 429 |
| Tokens per minute (TPM) | Tổng token xử lý mỗi phút | Có thể nhận 429 |
| Concurrent requests | Số request chạy đồng thời | Queue, throttling hoặc lỗi |
| Payload size | Kích thước HTTP request | Request quá lớn |
| Daily/monthly quota | Hạn mức theo kỳ | Request bị chặn đến kỳ reset hoặc khi tăng quota |

Giới hạn có thể được áp dụng theo API key, project, organization, deployment, model hoặc region. Không giả định tất cả key dùng chung một bucket hoặc mọi model có quota giống nhau.

### Phân biệt giới hạn mỗi input và mỗi request

Một chunk có thể nằm dưới max tokens per input nhưng cả batch vẫn vượt max tokens per request. Ngược lại, tổng token batch có thể thấp nhưng một chunk đơn lẻ đã vượt giới hạn của model.

Vì vậy cần kiểm tra cả:

1. Token count của từng chunk.
2. Số chunk trong batch.
3. Tổng token ước tính của batch.
4. Payload size nếu provider có giới hạn byte.

Nếu một chunk vượt giới hạn đơn input, hãy chia nhỏ lại bằng document chunking hoặc áp dụng chính sách xử lý input dài đã được đánh giá. Không dựa vào auto-truncation một cách âm thầm nếu phần cuối tài liệu có thể chứa thông tin quan trọng.

## 3. Batching theo số lượng và theo token

Batch theo số lượng đơn giản: gom tối đa N chunk vào một request. Cách này dễ triển khai nhưng không kiểm soát được tổng token nếu độ dài chunk khác nhau nhiều.

Ví dụ:

| Chunk | Token ước tính |
|---|---:|
| A | 120 |
| B | 180 |
| C | 1.800 |
| D | 2.100 |
| E | 250 |

Nếu batch có 5 chunk, tổng là 4.450 token. Một batch khác có cùng 5 chunk nhưng mỗi chunk dài 2.000 token sẽ có tổng 10.000 token. Cùng batch size nhưng tải provider rất khác nhau.

Batch theo token gom các input đến khi đạt một ngưỡng tổng token hoặc số lượng input. Đây thường là cách phù hợp hơn khi độ dài chunk biến động.

### Greedy token packing

Một thuật toán đơn giản duyệt tuần tự danh sách chunk, thêm chunk vào batch hiện tại nếu không vượt ngưỡng. Nếu thêm vào sẽ vượt ngưỡng, đóng batch hiện tại và mở batch mới.

~~~text
currentBatch = []
currentTokens = 0

for each chunk in inputOrder:
    tokens = estimateTokens(chunk)

    if tokens > maxTokensPerInput:
        sendToRechunkQueue(chunk)
        continue

    if currentBatch is not empty
       and (currentTokens + tokens > maxTokensPerBatch
            or currentBatch.size == maxInputsPerRequest):
        emit(currentBatch)
        currentBatch = []
        currentTokens = 0

    currentBatch.add(chunk)
    currentTokens += tokens

if currentBatch is not empty:
    emit(currentBatch)
~~~

Thuật toán phải giữ mapping giữa chunk ID và vị trí input trong batch. Một số API trả kết quả theo index; một số adapter ánh xạ theo thứ tự. Không dựa vào thứ tự nếu hợp đồng provider không bảo đảm điều đó.

### Chọn ngưỡng có khoảng dự phòng

Không nên đặt maxTokensPerBatch bằng đúng giới hạn công bố. Tokenizer ước tính có thể khác tokenizer provider, metadata có thể được thêm vào nội dung embedding và request có thể có overhead.

Một công thức cấu hình:

\[
BatchTokenBudget = ProviderTokenLimit \times (1 - ReserveRatio)
\]

Ví dụ giới hạn 8.000 token và reserve 10% thì batch budget là 7.200 token. Reserve ratio cần được đo và điều chỉnh theo model, tokenizer và cách format nội dung.

## 4. Batching trong Spring AI

Spring AI cung cấp EmbeddingModel để tạo vector cho một chuỗi, một Document hoặc một danh sách văn bản. API batch cho phép gửi nhiều input trong một lần gọi abstraction.

Ví dụ:

~~~java
List<float[]> vectors = embeddingModel.embed(
    List.of(
        "Nội dung chunk thứ nhất",
        "Nội dung chunk thứ hai",
        "Nội dung chunk thứ ba"
    )
);
~~~

Đây là batch ở tầng EmbeddingModel. Provider adapter vẫn quyết định cách chuyển request xuống API bên dưới và phải tuân theo giới hạn riêng của provider.

Với danh sách Document, Spring AI có overload nhận rõ BatchingStrategy:

~~~java
List<float[]> vectors = embeddingModel.embed(
    documents,
    EmbeddingOptions.EMPTY,
    embeddingBatchingStrategy
);
~~~

Overload này chia Document thành các sub-batch theo strategy được truyền vào và trả vector theo thứ tự tương ứng với danh sách đầu vào. Kiểm tra chữ ký API của đúng phiên bản dependency vì overload và cấu hình có thể thay đổi giữa các release.

Spring AI cũng có BatchingStrategy để chia danh sách Document thành các sub-batch theo token count. TokenCountBatchingStrategy là implementation có sẵn. Strategy nhận danh sách Document và trả về danh sách các batch nhỏ hơn.

Ví dụ cấu hình:

~~~java
@Bean
BatchingStrategy embeddingBatchingStrategy() {
    return new TokenCountBatchingStrategy(
        EncodingType.CL100K_BASE,
        8191,
        0.10
    );
}
~~~

Trong ví dụ này, 8.191 là giới hạn minh họa cho một cấu hình model tương thích tokenizer tương ứng; reserve 10% tạo khoảng an toàn. Không sao chép giới hạn này cho model khác. Chọn EncodingType và maxInputTokenCount theo đúng model/provider thực tế.

Nếu VectorStore implementation hỗ trợ BatchingStrategy, có thể cấu hình strategy trong builder hoặc cung cấp bean theo cơ chế auto-configuration của phiên bản Spring AI đang dùng:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel,
        BatchingStrategy embeddingBatchingStrategy) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .batchingStrategy(embeddingBatchingStrategy)
        .build();
}
~~~

Builder và khả năng cấu hình cụ thể phụ thuộc VectorStore implementation và phiên bản Spring AI. Hãy kiểm tra tài liệu đúng version của dependency.

Khi gọi VectorStore.add(List<Document>), vector store thường điều phối embedding và lưu vector bên trong. Nếu tự gọi EmbeddingModel rồi lại truyền Document chưa có vector vào VectorStore, có thể vô tình embedding hai lần. Chọn một đường đi rõ ràng: để VectorStore quản lý embedding với batching strategy, hoặc tự quản lý embedding rồi dùng một adapter lưu vector phù hợp.

### BatchingStrategy phải giữ thứ tự

Spring AI yêu cầu strategy giữ thứ tự Document đầu vào vì embedding được ánh xạ lại với Document theo thứ tự. Nếu tự sort chunk theo độ dài để tăng hiệu quả đóng gói, phải giữ original index và phục hồi mapping trước khi lưu vector.

Không dùng vị trí trong danh sách làm định danh lâu dài. Mỗi chunk cần ID ổn định và metadata chứa document ID, chunk index, source version cùng tenant scope.

## 5. Đừng nhầm batch size với concurrency

Giả sử có 1.000 chunk, batch size 50 và concurrency 4:

- Số batch dự kiến: 20.
- Số request đồng thời tối đa: 4.
- Một wave có thể xử lý tối đa 4 batch.
- Cần khoảng 5 wave nếu mỗi batch có thời gian xử lý tương tự và không có retry.

Tăng batch size từ 50 lên 100 giảm số request còn khoảng 10, nhưng mỗi request lớn hơn và có thể vượt token limit hoặc kéo dài thời gian hoàn tất. Tăng concurrency từ 4 lên 20 có thể tăng throughput đến một mức, nhưng cũng có thể vượt RPM/TPM hoặc làm provider throttling.

| Thay đổi | Tác động tích cực | Rủi ro |
|---|---|---|
| Tăng batch size | Ít request hơn, overhead/request thấp hơn | Batch quá lớn, timeout, token cap |
| Tăng concurrency | Nhiều request xử lý song song | 429, queue, connection pressure |
| Giảm batch size | Giảm kích thước mỗi request | Nhiều request hơn, RPM tăng |
| Giảm concurrency | Giảm áp lực đồng thời | Throughput có thể giảm |
| Tăng retry | Có thể phục hồi lỗi tạm thời | Retry storm, chi phí và latency tăng |

Cần benchmark các biến này độc lập, sau đó kiểm tra tương tác giữa chúng.

## 6. Tính throughput trước khi đặt concurrency

Một ước lượng đơn giản dùng Little's Law:

\[
Concurrency \approx Throughput \times AverageLatency
\]

Nếu mục tiêu là 2 request/giây và latency trung bình 0,8 giây, concurrency cần khoảng 1,6 request; cấu hình ban đầu có thể là 2 hoặc 3 để có khoảng dự phòng.

Nếu mỗi request mang 40.000 token và mục tiêu là 2 request/giây, tốc độ token là 80.000 token/giây, tương đương 4,8 triệu token/phút. Nếu TPM quota thấp hơn nhiều, concurrency đó không thể đạt được.

Cần tính đồng thời:

\[
RequestsPerSecond \leq \frac{RPM}{60}
\]

\[
TokensPerSecond \leq \frac{TPM}{60}
\]

Nếu batch có trung bình B token:

\[
RequestRate \leq
\min\left(
\frac{RPM}{60},
\frac{TPM}{60 \times B}
\right)
\]

Đây là giới hạn lý thuyết. Thực tế cần reserve cho traffic khác, dao động độ dài input, retry và quota dùng chung trong cùng project.

## 7. Dùng rate limiter cho cả request và token

Provider thường giới hạn RPM và TPM độc lập. Chỉ dùng một semaphore giới hạn concurrency không bảo đảm request tuân thủ quota theo phút.

Một scheduler trước khi gửi batch cần kiểm tra:

- Còn request permit trong cửa sổ thời gian không?
- Còn token budget cho số token dự kiến không?
- Còn concurrency slot không?
- Deadline của job có đủ để chờ không?
- Tenant hiện tại có vượt quota nội bộ không?

Token bucket là một mô hình hữu ích. Bucket có capacity và refill rate. Mỗi request tiêu thụ một permit; mỗi batch tiêu thụ số token ước tính tương ứng. Khi không đủ token, scheduler chờ đến khi bucket được refill.

Có thể dùng hai bucket:

1. Request bucket: giới hạn số request trong thời gian.
2. Token bucket: giới hạn tổng token gửi đi.

Cần lưu ý provider có thể dùng fixed window, sliding window hoặc cơ chế quota riêng. Token bucket ở ứng dụng là cách điều tiết gần đúng; không thay thế phản hồi quota thực tế của provider.

### Ước lượng token

Token count trước khi gửi chỉ là estimate. Ghi nhận actual usage từ response nếu provider trả về. So sánh estimate với actual để hiệu chỉnh hệ số dự phòng.

Nếu provider không trả token usage cho embedding, có thể dựa vào tokenizer phù hợp và telemetry của ứng dụng, nhưng phải đánh dấu đó là estimated usage.

## 8. Giới hạn concurrency bằng bounded executor

Không tạo một CompletableFuture cho mọi chunk của một ingestion job rồi gọi allOf trên hàng triệu task. Cách đó có thể giữ quá nhiều object, chiếm heap và làm queue phình to.

Dùng worker pool có kích thước giới hạn và queue có capacity rõ ràng. Khi queue đầy, producer phải chờ, giảm tốc hoặc lưu job vào durable queue.

Ví dụ cấu hình executor:

~~~java
@Bean
ThreadPoolTaskExecutor embeddingExecutor() {
    ThreadPoolTaskExecutor executor =
        new ThreadPoolTaskExecutor();

    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("embedding-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.CallerRunsPolicy()
    );
    return executor;
}
~~~

Các giá trị 4 worker và queue 100 chỉ là ví dụ. Spring quản lý lifecycle của ThreadPoolTaskExecutor khi bean được tạo nên không cần gọi initialize() thủ công trong @Bean method. CallerRunsPolicy tạo backpressure bằng cách buộc thread submit chạy công việc khi queue đầy; với web request, cần cân nhắc vì thread request có thể bị giữ lâu. Ingestion lớn thường nên dùng worker riêng và durable queue.

Không để executor tạo thread vô hạn. Cũng không dùng queue vô hạn vì nó biến quá tải tức thời thành độ trễ và bộ nhớ tăng dần.

## 9. Bounded queue và backpressure

Backpressure điều chỉnh producer theo tốc độ consumer. Khi embedding provider chậm hoặc rate limiter phải chờ, ingestion không nên tiếp tục nạp dữ liệu vào heap.

Các chiến lược:

- Producer chờ khi queue đạt capacity.
- Tạm dừng đọc từ source.
- Ghi batch vào durable queue hoặc staging table.
- Giảm tốc độ chunk generation.
- Ưu tiên request interactive hơn backfill.
- Từ chối hoặc trì hoãn job mới khi hệ thống quá tải.

Queue cần có giới hạn theo số job, số batch, số token ước tính hoặc byte. Giới hạn chỉ theo số item có thể không đủ vì mỗi batch có độ lớn khác nhau.

Theo dõi queue age, không chỉ queue depth. Queue 20 batch nhưng batch cũ nhất đã chờ 30 phút có thể là dấu hiệu SLA ingestion bị vi phạm.

## 10. Xử lý HTTP 429 và Retry-After

HTTP 429 thường biểu thị rate limit hoặc quota tạm thời. Response có thể chứa Retry-After hoặc header quota/reset tùy provider.

Khi nhận 429:

1. Đọc Retry-After nếu có.
2. Tạm dừng request thuộc đúng quota scope.
3. Không lập tức gửi lại toàn bộ batch.
4. Dùng exponential backoff với jitter nếu không có thời gian retry cụ thể.
5. Giới hạn số lần retry và tổng thời gian chờ.
6. Ghi metric và log reason code.
7. Nếu quota đã hết theo kỳ dài, đưa job vào trạng thái delayed thay vì retry liên tục.

Exponential backoff:

\[
Delay_n = \min(Delay_{max}, Delay_{base} \times 2^n)
\]

Full jitter:

\[
Wait_n = Random(0, Delay_n)
\]

Jitter giúp nhiều worker không đồng loạt retry ở cùng một thời điểm.

Nếu Retry-After được provider trả về, tôn trọng giá trị đó; có thể thêm jitter nhỏ sau mốc chờ để tránh herd effect. Không retry sớm hơn thời điểm provider yêu cầu.

Theo HTTP, Retry-After có thể biểu diễn số giây chờ hoặc một HTTP-date. Client cần parse đúng định dạng, xử lý clock skew hợp lý và đặt giới hạn deadline của job. Nếu header sai định dạng, ghi nhận response bất thường rồi dùng backoff có jitter theo policy.

## 11. Phân loại lỗi trước khi retry

Không phải mọi lỗi đều có thể phục hồi bằng retry.

| Lỗi | Hành động gợi ý |
|---|---|
| 429 rate limit | Chờ Retry-After hoặc backoff |
| 5xx tạm thời | Retry giới hạn với backoff |
| Network timeout | Retry nếu operation an toàn và còn deadline |
| Connection reset | Retry giới hạn |
| 400 input invalid | Không retry nguyên trạng; kiểm tra input |
| Input quá dài | Rechunk hoặc xử lý theo policy |
| 401/403 | Dừng và sửa credential/permission |
| Quota hết theo tháng | Tạm dừng job, cảnh báo hoặc đổi quota theo quy trình |
| Model không khả dụng | Fallback chỉ khi model tương thích và đã được cho phép |
| Vector store lỗi khi upsert | Retry theo idempotency và checkpoint |

Retry cùng một request sai định dạng sẽ chỉ tạo thêm tải và chi phí. Cần phân loại lỗi ở adapter/provider layer và chuyển lỗi nghiệp vụ sang dead-letter hoặc trạng thái cần xử lý.

## 12. Tránh retry storm và nhân tải

Giả sử 20 worker cùng nhận 429 và tất cả retry sau đúng 1 giây. Provider tiếp tục bị dồn request và trả thêm 429. Đây là retry storm.

Các biện pháp:

- Centralized rate limiter theo quota scope.
- Shared cooldown khi một worker nhận tín hiệu throttling.
- Exponential backoff và jitter.
- Giới hạn max attempts.
- Circuit breaker khi lỗi liên tục.
- Bulkhead để embedding không chiếm hết thread của request interactive.
- Deadline tổng của job.
- Retry budget để retry không chiếm phần lớn traffic.

Không lồng nhiều tầng retry mà không tính tổng số lần gọi. Ví dụ HTTP client retry 3 lần, service retry 3 lần và job runner retry 3 lần có thể tạo đến 27 lần gọi cho một batch.

Ghi lại retry attempt và nguyên nhân để tính chi phí thật.

## 13. Chia nhỏ batch khi lỗi do kích thước hoặc input

Một batch có thể thất bại vì tổng token vượt giới hạn, số input vượt giới hạn hoặc một input đơn lẻ không hợp lệ.

Cách xử lý phụ thuộc loại lỗi:

- Nếu tổng batch quá lớn: chia batch thành hai phần nhỏ hơn.
- Nếu một input quá dài: đưa riêng input đó sang rechunk.
- Nếu một input lỗi định dạng: cách ly chunk, không làm thất bại vô hạn toàn tài liệu.
- Nếu provider trả lỗi cho cả batch: không giả định các input khác đã được xử lý thành công.
- Nếu provider hỗ trợ partial result: dùng index/result metadata để xác định input nào thành công.

Có thể áp dụng recursive split cho lỗi kích thước:

~~~text
embedBatch(batch):
    result = callProvider(batch)
    if result succeeds:
        persistAll(result)
        return

    if error is payload_or_batch_too_large and batch.size > 1:
        left, right = split(batch)
        embedBatch(left)
        embedBatch(right)
        return

    if error is one_invalid_input:
        isolateOrRechunk(batch)
        return

    classifyAndRetryOrFail(batch, error)
~~~

Không split batch cho mọi lỗi 429. Chia nhỏ batch làm tăng số request và có thể khiến RPM bị vượt nhanh hơn. Với 429, trước tiên giảm tốc và chờ quota hồi phục; chỉ giảm batch nếu evidence cho thấy giới hạn theo request/token hoặc batch quá lớn là nguyên nhân.

## 14. Bảo đảm ánh xạ chunk và vector chính xác

Kết quả embedding phải gắn với đúng chunk. Sai lệch thứ tự có thể làm vector của tài liệu A được lưu dưới ID tài liệu B, gây lỗi retrieval khó phát hiện.

Mỗi input cần mang metadata:

| Trường | Mục đích |
|---|---|
| chunkId | ID ổn định của chunk |
| documentId | Tài liệu nguồn |
| tenantId | Phạm vi tenant đã xác minh |
| chunkIndex | Vị trí trong tài liệu |
| sourceVersion | Phiên bản nội dung |
| embeddingModel | Model đã tạo vector |
| embeddingVersion | Phiên bản pipeline/model |
| contentHash | Phát hiện nội dung thay đổi |
| batchId | Theo dõi lần xử lý |

Không dùng index trong batch làm ID. Nếu provider trả index, kiểm tra nó nằm trong phạm vi, không trùng và ánh xạ về input đúng.

Trước khi upsert, xác nhận số vector bằng số input thành công và dimensions khớp index schema. Nếu số lượng không khớp, cách ly batch thay vì lưu một phần theo thứ tự phỏng đoán.

## 15. Idempotency và checkpoint cho ingestion có thể chạy lại

Job ingestion có thể bị dừng giữa lúc gọi embedding và lưu vector. Khi chạy lại, ứng dụng cần biết chunk nào đã hoàn thành.

Một cách làm:

1. Tạo stable chunk ID từ document ID, source version và chunk position hoặc content hash.
2. Lưu trạng thái chunk: PENDING, EMBEDDING, EMBEDDED, INDEXED, FAILED.
3. Lưu batch ID và attempt count.
4. Chỉ đánh dấu INDEXED sau khi vector store xác nhận upsert thành công.
5. Khi restart, chỉ lấy chunk chưa INDEXED hoặc cần reprocess theo version.
6. Upsert dùng ID ổn định để lần chạy lại không tạo duplicate.

Không đánh dấu hoàn thành ngay sau khi provider trả vector nếu vector chưa được lưu. Ngược lại, nếu upsert thành công nhưng ứng dụng crash trước khi checkpoint, upsert idempotent giúp chạy lại an toàn.

### Tách trạng thái embedding và indexing

Embedding thành công không đồng nghĩa vector đã có trong index. Nên phân biệt:

- EMBEDDED: vector đã được tạo và có thể được lưu ở staging.
- INDEXED: vector đã được upsert vào vector store.
- VERIFIED: truy vấn kiểm tra xác nhận vector có thể được đọc theo đúng metadata/version.

Tách trạng thái giúp điều tra lỗi giữa provider và vector database.

## 16. Partial failure và dead-letter queue

Một job lớn có thể có hàng nghìn batch; một vài batch lỗi không nên bắt buộc chạy lại toàn bộ corpus.

Dùng trạng thái theo batch và chunk. Khi retry hết giới hạn:

- Đưa batch vào dead-letter queue.
- Ghi error category và provider request ID nếu có.
- Lưu chunk IDs bị ảnh hưởng.
- Lưu số lần thử và thời điểm cuối.
- Cho phép reprocess có chọn lọc sau khi khắc phục.
- Cảnh báo nếu tỷ lệ lỗi vượt ngưỡng.

Không ghi raw document content hoặc access token vào dead-letter payload nếu không cần. Payload nên chứa reference đến nguồn dữ liệu có ACL.

Nếu một batch chứa nhiều tenant, cần đặc biệt thận trọng: không để lỗi hoặc retry của một tenant làm lộ payload tenant khác trong log hoặc queue không có phân quyền. Với workload đa tenant, thường nên tạo batch theo tenant scope hoặc theo policy tương đương.

## 17. Fairness và quota theo tenant

Trong hệ thống dùng chung provider key, một tenant có thể gửi backfill rất lớn và chiếm toàn bộ quota, làm request của tenant khác bị chậm.

Các cơ chế fairness:

- Per-tenant queue.
- Per-tenant rate cap.
- Weighted fair scheduling.
- Reserved capacity cho interactive query.
- Giới hạn số job backfill đang chạy.
- Global provider limiter đặt phía trên tenant limiter.

Một mô hình:

~~~mermaid
flowchart TD
    A["Tenant A queue"] --> D["Fair scheduler"]
    B["Tenant B queue"] --> D
    C["Tenant C queue"] --> D
    D --> E["Global RPM + TPM limiter"]
    E --> F["Concurrency bulkhead"]
    F --> G["Embedding provider"]
    G --> H["VectorStore upsert"]
~~~

Per-tenant limiter không thay thế global limiter. Nếu mỗi tenant được phép 100 RPM và có 10 tenant, tổng có thể thành 1.000 RPM dù project quota chỉ là 300 RPM.

Đối với tenant có gói dịch vụ khác nhau, có thể dùng weight nhưng vẫn đặt global cap và reserved capacity. Không để tenant nhỏ bị starvation khi tenant lớn liên tục có việc.

## 18. Tách ingestion backfill khỏi request tương tác

Embedding trong ingestion thường có thể chạy nền; embedding query phục vụ request tương tác cần latency thấp.

Nếu hai workload dùng chung executor và limiter, một đợt re-index có thể chiếm hết tài nguyên và làm search chậm.

Nên tách:

- Interactive query embedding pool.
- Document ingestion/backfill pool.
- Re-index/migration pool.
- Retry/dead-letter recovery pool.

Các pool có thể dùng cùng provider quota nhưng cần scheduler chung để phân phối budget. Có thể reserve một phần RPM/TPM cho interactive traffic, còn backfill sử dụng phần còn lại.

Khi quota gần chạm ngưỡng, giảm hoặc pause backfill trước khi làm suy giảm request đang phục vụ người dùng.

## 19. Adaptive concurrency và batch tuning

Một giá trị concurrency cố định có thể không phù hợp khi provider latency, quota và độ dài chunk thay đổi.

Có thể tăng concurrency từ từ khi:

- Tỷ lệ 429 thấp.
- p95 latency ổn định.
- Queue age nằm trong SLA.
- Token budget còn dư.
- Error rate thấp.

Giảm concurrency nhanh hơn khi:

- 429 tăng đột biến.
- p95 latency vượt ngưỡng.
- Provider trả Retry-After dài.
- Timeout hoặc 5xx tăng.
- Queue age tăng liên tục.

Một chiến lược đơn giản là additive increase / multiplicative decrease: tăng một lượng nhỏ sau một khoảng ổn định, giảm theo tỷ lệ khi có dấu hiệu quá tải. Đây là cơ chế điều khiển, không phải thay thế provider rate limiter.

Batch size cũng nên được điều chỉnh theo token distribution. Nếu chunk dài hơn sau khi thay đổi splitter, batch size theo count cần giảm hoặc token packing phải được cập nhật.

Không tự động tăng concurrency chỉ vì CPU ứng dụng còn rảnh; bottleneck có thể nằm ở quota provider.

## 20. Cấu trúc pipeline ingestion có kiểm soát

Một pipeline tổng quát:

~~~mermaid
flowchart TD
    A["Read source"] --> B["Parse and chunk"]
    B --> C["Validate content and metadata"]
    C --> D["Estimate token count"]
    D --> E["Token-aware batch builder"]
    E --> F["Bounded queue"]
    F --> G["Request + token rate limiter"]
    G --> H["Concurrency bulkhead"]
    H --> I["EmbeddingModel"]
    I --> J{"Vector count and dimensions valid?"}
    J -->|No| K["Quarantine batch"]
    J -->|Yes| L["Idempotent vector upsert"]
    L --> M["Checkpoint INDEXED"]
    K --> N["Retry / rechunk / dead-letter"]
~~~

Mỗi stage nên có trạng thái và metric riêng. Khi lỗi xảy ra, có thể xác định lỗi đến từ parser, tokenizer, scheduler, provider hay vector store.

### Quy tắc vận hành

- Validate tenant và metadata trước khi enqueue.
- Loại chunk rỗng hoặc không hợp lệ.
- Ước lượng token theo tokenizer phù hợp.
- Không xếp chunk quá dài vào batch thường.
- Dùng queue có giới hạn.
- Chờ đủ cả request và token permit.
- Gọi provider với timeout.
- Retry theo loại lỗi.
- Kiểm tra vector count/dimensions.
- Upsert bằng ID ổn định.
- Checkpoint sau khi lưu thành công.

## 21. Ví dụ service điều phối batch ở tầng ứng dụng

Ví dụ dưới đây minh họa cách ghép các abstraction do ứng dụng định nghĩa. Nó không phải một service có sẵn trong Spring AI.

~~~java
public record EmbeddingWorkItem(
    String chunkId,
    String tenantId,
    String text,
    int estimatedTokens
) {}

public interface EmbeddingQuota {
    void acquire(int estimatedTokens, Duration deadline);
}

public interface EmbeddingGateway {
    List<float[]> embed(List<String> texts);
}

public interface VectorWriter {
    void upsert(
        String tenantId,
        List<EmbeddingWorkItem> items,
        List<float[]> vectors
    );
}
~~~

Một worker xử lý batch:

~~~java
public void processBatch(
        List<EmbeddingWorkItem> batch,
        int expectedDimensions) {
    if (batch.isEmpty()) {
        return;
    }

    String tenantId = batch.get(0).tenantId();
    if (batch.stream().anyMatch(item ->
            !tenantId.equals(item.tenantId()))) {
        throw new IllegalArgumentException(
            "A batch must contain one tenant scope"
        );
    }

    int estimatedTokens = batch.stream()
        .mapToInt(EmbeddingWorkItem::estimatedTokens)
        .sum();

    quota.acquire(estimatedTokens, Duration.ofSeconds(30));

    List<String> texts = batch.stream()
        .map(EmbeddingWorkItem::text)
        .toList();

    List<float[]> vectors = embeddingGateway.embed(texts);

    if (vectors.size() != batch.size()) {
        throw new IllegalStateException(
            "Embedding result count does not match input count"
        );
    }

    if (vectors.stream().anyMatch(vector ->
            vector.length != expectedDimensions)) {
        throw new IllegalStateException(
            "Embedding dimensions do not match index schema"
        );
    }

    vectorWriter.upsert(
        tenantId,
        batch,
        vectors
    );
}
~~~

Ví dụ dùng biến expectedDimensions được lấy từ cấu hình schema/index đã xác minh. Batch được giới hạn theo cùng tenant để không trộn scope. Trong triển khai thực tế cần kiểm tra thứ tự vector theo input, deadline, retry và checkpoint.

### Đừng giữ quota permit trong lúc chờ không cần thiết

Nếu quota acquire chờ lâu, không nên chiếm concurrency worker trong thời gian dài nếu scheduler có thể trì hoãn batch trước khi lấy worker. Tốt hơn là scheduler chỉ dispatch batch khi đồng thời có token permit và concurrency slot. Điều này tránh thread pool bị lấp đầy bởi các task chỉ đang ngủ để chờ quota.

## 22. Timeout, deadline và cancellation

Timeout cho một HTTP request khác với deadline toàn job.

- Connect timeout: thời gian tối đa thiết lập kết nối.
- Read/response timeout: thời gian chờ provider trả kết quả.
- Per-attempt timeout: giới hạn cho mỗi lần gọi.
- Job deadline: tổng thời gian cho batch hoặc ingestion task.
- Cancellation: dừng công việc không còn cần thiết.

Nếu mỗi attempt timeout 30 giây và retry 5 lần, job có thể kéo dài nhiều phút cộng thêm backoff. Cần tính tổng thời gian và không retry khi deadline đã hết.

Khi job bị cancel, không enqueue thêm batch. Request đang chạy có thể không dừng ngay ở provider; cần đánh dấu trạng thái và bảo đảm kết quả đến muộn không ghi đè phiên bản mới hơn.

## 23. Kiểm soát dimensions và model version

Vector store thường yêu cầu mọi vector trong một collection có cùng dimensions. Khi đổi embedding model hoặc dimensions, không thể trộn vector mới và cũ tùy tiện.

Ghi metadata hoặc index configuration:

- Embedding model ID và revision.
- Dimensions.
- Normalization policy.
- Tokenizer/encoding.
- Chunker version.
- Source version.
- Index schema version.

Nếu thay model, lập kế hoạch re-embedding và migration. Có thể tạo collection/index mới, nạp dữ liệu, kiểm tra recall, sau đó chuyển alias hoặc routing. Không ghi vector dimensions khác vào cùng index nếu backend không hỗ trợ.

Batch embedding phải nhất quán theo model version. Nếu một batch retry sau khi cấu hình model đã đổi, không được lưu vector của model mới vào index đang chứa vector cũ mà không đánh dấu version.

## 24. Observability cho batching và rate limiting

Không thể tuning nếu chỉ biết ingestion job mất bao lâu. Cần metric cho từng stage.

| Metric | Ý nghĩa |
|---|---|
| embedding_batch_size | Số input mỗi batch |
| embedding_batch_tokens | Token ước tính mỗi batch |
| embedding_requests_total | Tổng request embedding |
| embedding_tokens_total | Tổng token đã gửi/ước tính |
| embedding_success_total | Batch thành công |
| embedding_failures_total | Batch thất bại theo error category |
| embedding_retries_total | Số lần retry |
| embedding_rate_limit_total | Số response 429 |
| embedding_concurrency | Request đang chạy |
| embedding_queue_depth | Batch đang chờ |
| embedding_queue_age | Tuổi batch chờ lâu nhất hoặc percentile |
| embedding_latency | Latency mỗi request |
| embedding_throughput | Chunk hoặc token xử lý mỗi giây |
| vector_upsert_latency | Thời gian lưu vector |
| ingestion_checkpoint_lag | Khoảng cách giữa source và trạng thái indexed |

Theo dõi p50, p95 và p99 latency. Ghi token estimate và actual nếu provider trả usage. Quan sát 429 theo provider/model/quota scope nhưng tránh dùng tenant ID làm metric label có cardinality cao.

### Log và trace

Mỗi batch nên có batch ID, job ID, provider request ID, model version, số input, token estimate, attempt number và outcome. Dùng trace span cho tokenization, queue wait, rate limiter wait, provider call và vector upsert.

Không ghi toàn bộ text chunk vào metric hoặc log mặc định. Nếu cần debug nội dung, dùng quy trình truy cập có kiểm soát và redaction.

## 25. Tối ưu cost và thông lượng

Batching thường giảm overhead cố định trên mỗi request và tận dụng khả năng batch của provider. Tuy nhiên, không mặc định giá token rẻ hơn khi gửi nhiều input trong một request. Giá tính theo token phụ thuộc hợp đồng provider.

Một công thức ước lượng:

\[
TotalCost =
EmbeddingInputTokens \times UnitPrice
+ RetryCost
+ ComputeCost
+ VectorStoreWriteCost
\]

Batching có thể giảm request overhead, nhưng nếu retry cả batch lớn khi chỉ một input lỗi, chi phí lặp lại có thể tăng. Nếu chia batch quá nhỏ, RPM tăng và overhead request tăng.

Cần theo dõi:

- Cost trên một triệu token.
- Cost trên một nghìn chunk được index.
- Retry token ratio.
- Batch utilization: số token thực tế / batch budget.
- Embedding throughput.
- Cost do re-embedding sau đổi model/chunker.
- Cost do chunk trùng hoặc ingestion lặp.

Batch utilization quá thấp có thể cho thấy batch size nhỏ hoặc chunk length biến động mạnh. Utilization quá cao có thể tăng lỗi do estimate sai hoặc provider overhead.

## 26. Ví dụ tính batch và quota

Giả sử cấu hình provider giả định:

- RPM: 120 request/phút.
- TPM: 600.000 token/phút.
- Max inputs/request: 128.
- Max tokens/request: 8.000.
- Max tokens/input: 2.000.
- Batch reserve: 10%.

Budget batch token:

\[
8.000 \times (1 - 0.10) = 7.200
\]

Giả sử chunk trung bình 300 token và max inputs là 128. Giới hạn token cho phép khoảng 24 chunk (7.200 / 300), nhỏ hơn giới hạn 128 input. Batch builder nên đóng batch gần 7.200 token hoặc khi đạt 24 input trong trường hợp này.

Nếu mỗi batch trung bình 7.000 token, TPM lý thuyết cho phép:

\[
600.000 / 7.000 \approx 85,7
\]

Tức khoảng 85 batch/phút theo token budget, thấp hơn RPM 120. Token quota là bottleneck. Nếu chunk trung bình chỉ 100 token và batch có 72 input, token vẫn gần 7.200; số request tối đa theo TPM vẫn khoảng 83/phút.

Con số này chỉ minh họa. Provider có thể áp thêm quota đồng thời, burst, model-specific cap hoặc shared quota từ các service khác. Luôn reserve phần quota cho traffic không thuộc ingestion.

## 27. Bài thực hành: ingestion ổn định dưới rate limit

Tạo một bộ dữ liệu gồm tối thiểu 10.000 chunk có độ dài khác nhau. Sử dụng embedding model và VectorStore phù hợp trong môi trường thử nghiệm.

1. Ghi nhận giới hạn token/input, input/request, RPM và TPM của model.
2. Tạo token estimator phù hợp tokenizer.
3. Cấu hình TokenCountBatchingStrategy hoặc batch builder riêng.
4. Giữ mapping chunk ID và input index.
5. Tạo bounded executor và queue có capacity.
6. Thêm request bucket và token bucket.
7. Thêm concurrency bulkhead.
8. Giả lập response 429 có Retry-After.
9. Kiểm tra exponential backoff và jitter.
10. Giả lập 5xx, timeout, input quá dài và 400 invalid input.
11. Chia batch khi gặp lỗi kích thước; rechunk input quá dài.
12. Ghi checkpoint theo chunk và batch.
13. Dừng job giữa chừng rồi chạy lại; xác nhận không tạo duplicate vector.
14. Thử hai tenant chạy ingestion đồng thời; xác nhận fairness.
15. Đo throughput, queue age, p95 latency, retry ratio và cost.
16. Tăng/giảm concurrency có kiểm soát để tìm điểm bão hòa.
17. So sánh batch theo count với batch theo token.
18. Xác nhận vector count, dimensions và metadata đúng trước khi đánh dấu INDEXED.

Bài thực hành đạt khi ingestion tiếp tục tiến triển dưới quota, không tạo retry storm, không mất mapping chunk-vector, không tăng queue vô hạn và có thể tiếp tục an toàn sau khi worker hoặc ứng dụng khởi động lại.

## 28. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| 429 dù concurrency thấp | RPM/TPM vẫn vượt | Rate limit theo request và token |
| 400 do input quá dài | Không kiểm tra max token từng chunk | Rechunk và validate |
| Batch cùng số lượng nhưng lúc thành công lúc thất bại | Chunk length biến động | Batch theo token |
| Retry liên tục | Không đọc Retry-After hoặc không có jitter | Shared cooldown và backoff |
| Heap tăng khi ingestion lớn | Tạo task cho toàn bộ corpus | Bounded queue và producer backpressure |
| Vector gắn sai chunk | Mất thứ tự hoặc mapping | Stable chunk ID và index mapping |
| Chạy lại tạo duplicate | Upsert không idempotent/checkpoint thiếu | Stable ID và checkpoint sau upsert |
| Một tenant làm tenant khác chờ lâu | Không có fairness | Per-tenant queue/weight và global cap |
| Search chậm trong lúc re-index | Backfill dùng hết quota | Tách interactive/backfill capacity |
| Retry tốn nhiều token | Retry cả batch lớn | Phân loại lỗi và retry sub-batch cần thiết |
| Vector dimension không đồng nhất | Đổi embedding model không migration | Version index và re-embed |
| Queue nhỏ nhưng batch chờ lâu | Worker thiếu hoặc limiter quá chặt | Theo dõi queue age và throughput |

## 29. Checklist trước khi phát hành

- [ ] Đã xác định giới hạn input token, tokens/request, inputs/request, RPM và TPM.
- [ ] Batch builder kiểm tra cả token mỗi input và tổng token batch.
- [ ] Token estimator phù hợp model và có reserve ratio.
- [ ] Batch giữ đúng mapping Document/chunk/vector.
- [ ] Đã kiểm tra VectorStore implementation có dùng BatchingStrategy không.
- [ ] Không vô tình embedding hai lần khi gọi VectorStore.add.
- [ ] Concurrency được giới hạn rõ.
- [ ] Executor và queue có capacity hữu hạn.
- [ ] Có backpressure khi consumer chậm.
- [ ] Có request rate limiter và token rate limiter.
- [ ] Quota scope được xác định theo provider/project/model/credential.
- [ ] 429 tôn trọng Retry-After và dùng jitter.
- [ ] 5xx/timeout retry có giới hạn và deadline.
- [ ] 400/401/403 được phân loại, không retry nguyên trạng.
- [ ] Có circuit breaker hoặc shared cooldown khi provider quá tải.
- [ ] Không có nhiều tầng retry nhân số lần gọi ngoài kiểm soát.
- [ ] Partial failure được cách ly theo batch/chunk.
- [ ] Có dead-letter và cơ chế reprocess.
- [ ] Stable chunk ID và idempotent upsert được sử dụng.
- [ ] Checkpoint chỉ hoàn tất sau khi vector được lưu.
- [ ] Tenant scope được giữ xuyên suốt queue và data path.
- [ ] Có fairness giữa tenant và reserve capacity cho interactive traffic.
- [ ] Đã kiểm thử cancellation, restart và retry.
- [ ] Có metric batch size, tokens, 429, retry, concurrency, queue age và latency.
- [ ] Cost được tính cả retry, re-embedding và vector write.
- [ ] Dimensions và model version được kiểm soát.

Batching quyết định mỗi request mang bao nhiêu nội dung; concurrency quyết định bao nhiêu request chạy cùng lúc; rate limiter quyết định tốc độ gửi theo quota; backpressure quyết định producer phải chậm lại khi consumer không theo kịp. Trong SPRING_AI_RAG, hãy dùng token-aware batching, giới hạn queue và concurrency, điều tiết cả RPM lẫn TPM, retry có jitter và lưu checkpoint idempotent. Cách phối hợp này giúp ingestion tận dụng provider hiệu quả mà vẫn ổn định khi dữ liệu lớn, quota thay đổi hoặc provider tạm thời quá tải.

## 30. Tài liệu tham khảo

- Spring AI Reference — Embeddings Model API: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Reference — Vector Databases, Batching Strategy: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API — TokenCountBatchingStrategy: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html
- Spring AI API — BatchingStrategy: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html
- Resilience4j Documentation — RateLimiter: https://resilience4j.readme.io/docs/ratelimiter
- Resilience4j Documentation — Bulkhead: https://resilience4j.readme.io/docs/bulkhead

