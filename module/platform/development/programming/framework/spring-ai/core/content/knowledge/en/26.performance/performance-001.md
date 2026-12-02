# Phân rã độ trễ theo chuẩn bị dữ liệu, kết nối và suy luận

Khi một tính năng Spring AI phản hồi chậm, chỉ đo tổng thời gian từ lúc nhận HTTP request tới lúc trả response thường chưa đủ để tìm nguyên nhân. Độ trễ có thể đến từ việc tải lịch sử hội thoại, truy xuất RAG, tạo prompt, chờ connection pool, thiết lập kết nối mạng, provider xếp hàng request, model xử lý prompt, sinh token hoặc ứng dụng chuyển đổi và phân phối kết quả.

Muốn tối ưu đúng chỗ, cần chia request thành các giai đoạn có thể đo riêng, xác định giai đoạn nào chiếm phần lớn latency và đối chiếu với chất lượng đầu ra. Với streaming, cần đo thêm thời gian tới chunk đầu tiên và khoảng cách giữa các chunk; với workflow song song, thời gian hoàn thành phụ thuộc nhánh chậm nhất trên critical path chứ không phải tổng thời gian của mọi nhánh.

Bài học này trình bày cách phân rã end-to-end latency trong ứng dụng Spring AI theo ba vùng lớn: chuẩn bị dữ liệu, kết nối tới provider và suy luận/generation. Bài cũng hướng dẫn xây latency budget, instrument từng stage, đọc metrics/traces và chọn cách tối ưu dựa trên bottleneck thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả các giai đoạn tạo nên latency của một request Spring AI.
- Tách thời gian chuẩn bị dữ liệu, retrieval, prompt assembly và moderation.
- Phân biệt thời gian chờ connection pool với DNS, TCP, TLS và network round-trip.
- Giải thích giới hạn khi suy ra provider queue time và model inference time từ phía client.
- Đo time to first token/chunk, inter-token latency và generation throughput.
- Thiết kế latency budget theo endpoint và loại tác vụ.
- Dùng Micrometer/Tracing để đo stage và liên kết span theo request.
- Phân tích p50, p95, p99 và tìm bottleneck bằng trace.
- Tối ưu đúng giai đoạn mà không làm giảm chất lượng hoặc vi phạm giới hạn tài nguyên.

## 1. Nhìn tổng thể latency end-to-end

Một request hỏi đáp bằng Spring AI có thể trải qua các giai đoạn sau:

```mermaid
flowchart TD
    A[HTTP request vào ứng dụng] --> B[Queue / admission control]
    B --> C[Authentication và policy]
    C --> D[Chuẩn bị dữ liệu]
    D --> E[Prompt assembly]
    E --> F[Connection pool / DNS / TCP / TLS]
    F --> G[Gửi request tới provider]
    G --> H[Provider queue và prompt prefill]
    H --> I[Model generation]
    I --> J[Nhận và parse response]
    J --> K[Validation / post-processing]
    K --> L[HTTP response tới client]
```

Với một pipeline tuần tự, có thể hình dung:

\[
T_{total} = T_{queue} + T_{prepare} + T_{prompt} + T_{connect}
             + T_{provider} + T_{receive} + T_{post}
\]

Đây là mô hình phân rã khái niệm. Trong thực tế, một số hoạt động có thể chồng lấp, ví dụ streaming nhận chunk trong khi ứng dụng đang ghi log hoặc chuyển dữ liệu cho client. Với workflow song song, không cộng thời gian của mọi nhánh; thời gian hoàn thành bị chi phối bởi critical path và các bước nối tiếp sau khi các nhánh kết thúc.

### Ba vùng lớn cần đo

| Vùng | Thành phần | Câu hỏi chẩn đoán |
|---|---|---|
| Chuẩn bị dữ liệu | Auth/policy, history, RAG, embedding query, retrieval, reranking, prompt assembly, moderation | Ứng dụng mất bao lâu trước khi gửi request model? |
| Kết nối | Queue/pool wait, DNS, TCP, TLS, network transfer, retry ở transport | Request mất bao lâu để được gửi và nhận dữ liệu qua mạng? |
| Suy luận và trả kết quả | Provider queue, prefill, generation, response transfer, parse, validation | Model bắt đầu trả kết quả khi nào và sinh nhanh tới mức nào? |

Không gán toàn bộ thời gian từ lúc gọi `ChatClient.call()` tới khi trả về cho “model inference”. Khoảng đo đó có thể bao gồm kết nối, queue, truyền dữ liệu và các bước adapter.

## 2. Xác định latency budget

Latency budget là phần thời gian tối đa được phân bổ cho từng giai đoạn để đáp ứng mục tiêu end-to-end. Budget cần được thiết kế theo loại tác vụ, không dùng cùng một con số cho mọi endpoint.

Ví dụ minh họa cho một request hỏi đáp không streaming có SLA 4 giây:

| Giai đoạn | Budget ví dụ |
|---|---:|
| Queue và xác thực | 100 ms |
| History, RAG và prompt preparation | 500 ms |
| Connection/network overhead | 300 ms |
| Provider response/generation | 2.700 ms |
| Parse, validation và response | 200 ms |
| Phần dự phòng | 200 ms |
| **Tổng** | **4.000 ms** |

Các con số trên chỉ minh họa cách phân bổ. Cần đo baseline từ production hoặc load test để chọn budget thực tế. Một request phân tích tài liệu dài có thể cần SLA khác; một request phân loại ngắn có thể đặt budget thấp hơn.

### Phân biệt timeout với latency budget

- **Latency target/SLA** mô tả trải nghiệm hoặc cam kết mong muốn.
- **Budget từng stage** giúp xác định phần thời gian được phép tiêu thụ.
- **Timeout** là giới hạn cưỡng chế khiến thao tác dừng hoặc thất bại.
- **Deadline** là thời điểm cuối cùng mà toàn bộ request còn được phép chạy.

Không đặt timeout từng stage bằng toàn bộ SLA. Nếu RAG đã dùng gần hết thời gian, request model vẫn cần thời gian để hoàn thành. Các stage sau nên nhận phần thời gian còn lại thay vì bắt đầu một timeout mới không liên quan.

### Dùng percentile thay vì chỉ dùng average

Latency có phân phối lệch: phần lớn request có thể nhanh nhưng một số ít request rất chậm. Theo dõi:

- **p50**: latency của request ở trung vị.
- **p90/p95**: latency ở vùng chậm mà nhiều người dùng vẫn có thể gặp.
- **p99**: vùng đuôi chậm, hữu ích để phát hiện pool exhaustion, retry hoặc provider queue bất thường.

Average có thể che khuất tail latency. Đặt SLO theo percentile phù hợp với sản phẩm và theo dõi cả tỷ lệ timeout/cancel.

## 3. Đo thời gian chuẩn bị dữ liệu

Chuẩn bị dữ liệu là mọi việc ứng dụng làm trước khi gửi prompt tới model. Trong ứng dụng Spring AI, vùng này có thể chiếm phần lớn thời gian nếu request cần nhiều nguồn dữ liệu hoặc nhiều bước xử lý.

### Các bước thường gặp

1. Xác thực, phân quyền và xác định tenant.
2. Đọc lịch sử hội thoại hoặc trạng thái phiên.
3. Chuẩn hóa input và kiểm tra kích thước.
4. Chạy moderation đầu vào nếu policy yêu cầu.
5. Viết lại query hoặc mở rộng câu hỏi.
6. Tạo query embedding.
7. Truy vấn `VectorStore` hoặc search backend.
8. Rerank, deduplicate và lọc tài liệu.
9. Đọc thêm metadata hoặc nội dung gốc.
10. Ghép context, lịch sử và system/user prompt.
11. Ước lượng token và kiểm tra context budget.

### Đo RAG theo từng stage

Đừng chỉ ghi một metric `rag.duration`. Nên tách:

| Stage | Nội dung đo |
|---|---|
| `query_transform` | Thời gian viết lại hoặc mở rộng câu hỏi |
| `query_embedding` | Thời gian tạo vector cho câu hỏi |
| `vector_search` | Thời gian truy vấn vector store |
| `keyword_search` | Thời gian truy vấn full-text nếu có |
| `rerank` | Thời gian xếp hạng lại ứng viên |
| `document_load` | Thời gian tải nội dung đầy đủ/metadata |
| `context_build` | Thời gian deduplicate, cắt đoạn và ghép prompt |

Nếu `vector_search` nhanh nhưng `document_load` chậm, đổi vector database có thể không giúp. Nếu `query_embedding` chiếm nhiều thời gian, cần xem model embedding, connection pool và cache. Nếu `context_build` chậm do xử lý file hoặc serialization, tối ưu phần đó ở ứng dụng.

### Prompt preparation và token count

Thời gian tạo prompt thường gồm ghép system instruction, user content, lịch sử, retrieved documents, tool definitions và format instructions. Độ dài prompt ảnh hưởng cả thời gian truyền dữ liệu lẫn thời gian prefill ở provider.

Đếm ký tự không thay thế được token count. Tokenizer khác nhau theo model và provider; cùng một đoạn text có thể tạo số token khác nhau. Nếu cần ước lượng trước request, dùng tokenizer tương thích với model hoặc usage metadata provider trả về sau request.

Theo dõi các trường:

- Số message và số byte prompt.
- Input token estimate và input token thực tế nếu có.
- Số retrieved chunks và tổng token context.
- Số tool definitions và độ dài schema.
- Số lượng ảnh/media và kích thước payload.
- Số lần moderation hoặc query transformation.

Không log raw prompt chỉ để biết kích thước. Có thể log byte/token count, template version và các metadata đã được lọc.

### Các cách giảm latency chuẩn bị dữ liệu

- Cache history hoặc metadata có thể tái sử dụng theo session/tenant và quyền.
- Chạy retrieval độc lập song song nếu không có dependency.
- Giới hạn `topK`, deduplicate và rerank trước khi ghép context.
- Dùng chunk size và metadata filter phù hợp để giảm dữ liệu phải tải.
- Không đọc toàn bộ tài liệu gốc nếu chunk đã có đủ nội dung.
- Chuẩn hóa prompt một lần và tránh serialization lặp.
- Đặt timeout riêng cho search/embedding và deadline tổng.
- Giới hạn concurrency để queue không tăng ngoài kiểm soát.

Cache phải được phân vùng theo tenant, ACL và version dữ liệu. Không dùng kết quả retrieval của người dùng này cho người dùng khác nếu phạm vi quyền khác nhau.

## 4. Đo connection và network overhead

Sau khi prompt sẵn sàng, ứng dụng cần gửi request tới provider. Thời gian trước khi nhận response có thể bao gồm:

- Chờ slot trong connection pool.
- DNS resolution.
- TCP connection establishment.
- TLS handshake.
- Proxy/gateway routing.
- Request upload và network round-trip.
- HTTP response headers và transfer.

Nếu connection được tái sử dụng, DNS/TCP/TLS có thể không diễn ra ở mọi request. Vì vậy, không thể chia đều tổng request duration thành các thành phần kết nối bằng một phép trừ đơn giản nếu client không cung cấp telemetry tương ứng.

### Connection pool wait

Khi số request đồng thời vượt số connection khả dụng hoặc connection đang bị giữ lâu, request có thể phải chờ pool. Đây là latency phía client trước khi request được gửi.

Theo dõi:

- Số connection active/idle.
- Số request đang chờ acquire connection.
- Thời gian acquire pool.
- Connection creation và reuse.
- Pending acquire timeout và pool rejection.

Nếu pool wait cao, tăng số connection không phải lúc nào cũng là giải pháp. Cần kiểm tra provider quota, giới hạn socket, HTTP/2 multiplexing, concurrency và thời gian giữ connection.

### DNS, TCP và TLS

DNS lookup chậm có thể đến từ resolver, cache hoặc mạng. TCP connect và TLS handshake thường xuất hiện khi tạo connection mới; connection reuse giúp giảm chi phí thiết lập lặp lại.

Các hướng kiểm tra:

- Dùng HTTP client được tái sử dụng, không tạo client mới cho mỗi request.
- Kiểm tra keep-alive và connection pool.
- Kiểm tra DNS resolver và thời gian lookup.
- Đo thời gian connect/TLS bằng telemetry của HTTP client hoặc tracing phù hợp.
- Xác minh proxy và network route từ đúng môi trường deployment.

Không tắt TLS verification để giảm latency. Bảo mật transport là điều kiện bắt buộc; tối ưu bằng connection reuse và cấu hình đúng.

### Network transfer

Prompt lớn, ảnh hoặc file đính kèm làm tăng request upload. Response dài làm tăng thời gian tải về. Theo dõi request/response byte size cùng latency giúp phân biệt truyền dữ liệu chậm với suy luận chậm.

Với streaming, thời gian truyền chunk và buffering ở proxy/browser có thể ảnh hưởng trải nghiệm. Một provider có thể sinh token đều nhưng gateway buffer response khiến client chỉ nhận dữ liệu theo từng đợt.

## 5. Phân biệt thời gian provider và thời gian model

Từ phía ứng dụng, thời gian đo quanh `ChatClient.call()` thường là thời gian end-to-end của lời gọi qua adapter. Nó không nhất thiết bằng thời gian model thực sự suy luận.

Provider có thể thực hiện:

1. Nhận và xác thực request.
2. Xếp request vào hàng đợi hoặc điều phối capacity.
3. Parse request và chuẩn bị prompt.
4. Prefill prompt/context vào model.
5. Sinh token đầu tiên.
6. Tiếp tục sinh token cho tới khi kết thúc.
7. Đóng gói usage/metadata và trả response.

Một số provider cung cấp timing/usage metadata hoặc server-side trace; một số chỉ trả response và usage token. Nếu không có telemetry server-side, ứng dụng chỉ có thể đo tổng thời gian client và các mốc quan sát được, không thể xác định chính xác provider queue time hay riêng thời gian prefill.

### Prompt prefill và generation

Model thường phải xử lý prompt trước khi sinh token đầu tiên. Prompt dài có thể làm tăng prefill latency. Sau đó, model sinh output token tuần tự hoặc theo cơ chế nội bộ của model/provider.

Điều này tạo ra hai loại tối ưu khác nhau:

- Giảm prompt/context có thể cải thiện time-to-first-token.
- Giảm output length hoặc chọn model có throughput cao có thể cải thiện thời gian hoàn tất.

Không nên rút context một cách mù quáng. Cần giữ đủ bằng chứng, lịch sử và instruction để chất lượng không giảm.

## 6. Đo latency cho request-response và streaming

### Request-response

Với `ChatClient.call()`, ứng dụng thường nhận toàn bộ response sau khi model hoàn tất. Một timer quanh lời gọi đo tổng thời gian của đoạn call đó, gồm những phần adapter/provider mà client quan sát được.

Ví dụ:

```java
Timer.Sample sample = Timer.start(meterRegistry);
try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();
    return response;
} finally {
    sample.stop(chatCallTimer);
}
```

`chatCallTimer` nên được đăng ký trước với tag có cardinality thấp như task type và model profile. Đoạn code đo wall-clock duration của lời gọi đồng bộ, không tách riêng network và provider inference.

### Streaming: time to first token/chunk

Với streaming, người dùng thường cảm nhận độ trễ qua thời gian từ lúc gửi request đến lúc thấy chunk đầu tiên. Gọi là time to first token (TTFT) hoặc time to first chunk tùy API.

Các mốc cần ghi:

- Request accepted.
- Prompt preparation completed.
- Provider request started.
- First chunk received.
- Các chunk tiếp theo.
- Stream completed/error/cancelled.

TTFT client-side bao gồm thời gian chuẩn bị, kết nối, provider queue, prefill và đường truyền chunk đầu tiên. Nếu provider không cung cấp timing nội bộ, không thể khẳng định TTFT chính là prefill time.

### Inter-token latency và generation throughput

- **Inter-token latency**: khoảng thời gian giữa các token/chunk liên tiếp theo cách adapter phát dữ liệu.
- **Generation throughput**: số output token trên giây trong khoảng model đang sinh, nếu token usage/timing có thể đo đáng tin cậy.
- **End-to-end completion time**: từ lúc nhận request tới khi stream kết thúc.

Chunk do adapter phát không nhất thiết tương ứng đúng một token. Một chunk có thể chứa nhiều token, hoặc một token có thể bị buffer trước khi tới client. Vì vậy, nếu chỉ có chunk timestamps, hãy gọi metric là chunk interval/stream throughput thay vì khẳng định token throughput.

### Ví dụ đo first chunk và thời gian stream

```java
public Flux<String> streamAnswer(String question) {
    return Flux.defer(() -> {
        long startedAt = System.nanoTime();
        AtomicBoolean firstChunk = new AtomicBoolean(true);

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (firstChunk.compareAndSet(true, false)) {
                    long elapsed = System.nanoTime() - startedAt;
                    firstChunkTimer.record(elapsed, TimeUnit.NANOSECONDS);
                }
            })
            .doFinally(signal -> {
                long elapsed = System.nanoTime() - startedAt;
                streamDurationTimer.record(elapsed, TimeUnit.NANOSECONDS);
                recordStreamTermination(signal);
            });
    });
}
```

Ví dụ đo từ lúc subscription bắt đầu tới chunk đầu tiên mà service nhận được, không bao gồm thời gian HTTP request ở controller trước khi subscribe nếu timer được đặt tại đây. Để đo end-to-end từ ingress, tạo trace/timer ở boundary HTTP và liên kết stage spans. Các timer được giả định đã được cấu hình/inject sẵn.

## 7. Đo stage bằng Micrometer và tracing

Spring Boot thường tích hợp Micrometer để ghi metrics và có thể xuất traces qua hệ thống observability đã cấu hình. Spring AI cũng cung cấp observability cho một số hoạt động model/vector store tùy phiên bản và integration. Hãy kiểm tra dependency, observation conventions và mức dữ liệu được phép ghi của phiên bản đang dùng.

### Timer cho một stage

Có thể dùng `Timer.Sample` để đo một đoạn đồng bộ:

```java
public <T> T measureStage(String stage, Supplier<T> action) {
    Timer.Sample sample = Timer.start(meterRegistry);
    try {
        return action.get();
    } finally {
        sample.stop(stageTimers.get(stage));
    }
}
```

`stageTimers` nên là map các `Timer` đã đăng ký từ trước với tên stage cố định. Không tạo tag từ prompt, user ID, conversation ID hoặc URL tùy ý vì sẽ làm tăng metric cardinality.

### Đo reactive stage

Với `Mono`/`Flux`, bắt đầu timer khi có subscription bằng `defer` và dừng timer khi publisher kết thúc bằng `doFinally`:

```java
public <T> Mono<T> measureMono(String stage, Mono<T> source) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);
        return source.doFinally(signal -> {
            sample.stop(stageTimers.get(stage));
            recordStageSignal(stage, signal);
        });
    });
}
```

Nếu `source` được tạo trước đó, cần bảo đảm nó là publisher có semantics phù hợp khi subscribe nhiều lần. Với một model call, thường nên tạo request trong `defer` để mỗi subscription có vòng đời rõ ràng.

### Trace theo stage

Trace giúp liên kết các giai đoạn của một request:

```mermaid
flowchart TD
    A[HTTP server span] --> B[AI use-case span]
    B --> C[History and policy span]
    B --> D[RAG retrieval span]
    B --> E[Prompt preparation span]
    B --> F[Provider client span]
    F --> G[HTTP client span]
    B --> H[Validation and response span]
```

Với workflow song song, retrieval và moderation có thể là child spans chạy đồng thời. Trace cho thấy stage nào nằm trên critical path và stage nào hoàn tất sớm hơn nhưng phải chờ nhánh khác.

### Không ghi dữ liệu nhạy cảm vào telemetry

Prompt, completion, tài liệu RAG và tool arguments có thể chứa dữ liệu cá nhân hoặc bí mật. Metrics/traces nên ưu tiên thời lượng, token count, byte size, provider/model profile, task type và outcome. Chỉ bật capture nội dung khi có cơ sở rõ ràng, quyền truy cập và chính sách retention phù hợp.

## 8. Đọc token usage và model metadata

Sau response, provider adapter có thể cung cấp usage metadata như input/prompt tokens, output/generation tokens và total tokens. Tên field/API phụ thuộc phiên bản và provider.

Usage giúp giải thích latency:

- Input token tăng thường liên quan prompt/context lớn và có thể làm prefill lâu hơn.
- Output token tăng thường kéo dài generation time.
- Cùng token count nhưng model/provider khác nhau có thể có throughput khác nhau.
- Usage không có không đồng nghĩa request không dùng token; có thể adapter/provider không trả metadata.

Khi có thể, lưu usage theo logical request và provider attempt. Phân biệt token estimate trước request với usage do provider báo sau response. Không dùng số ký tự để giả định token count chính xác.

## 9. Phân tích bottleneck bằng triệu chứng

| Triệu chứng | Giai đoạn nên kiểm tra trước | Hướng điều tra |
|---|---|---|
| Chậm trước khi gọi provider | Chuẩn bị dữ liệu | RAG, database, moderation, prompt build, queue |
| Chậm không ổn định khi mở kết nối mới | Connection | DNS, TCP, TLS, proxy, connection reuse |
| Chậm khi concurrency tăng | Pool/admission/provider queue | Pending pool acquire, bulkhead, rate limit, provider capacity |
| TTFT cao nhưng sinh phần còn lại nhanh | Prompt prefill/queue | Input tokens, RAG context, provider queue, model profile |
| TTFT thấp nhưng hoàn tất lâu | Generation/output | Output tokens, model throughput, max output, network streaming |
| Model nhanh nhưng client nhận chunk theo đợt | Response path | Proxy buffering, server flush, client processing |
| p50 tốt nhưng p99 cao | Tail latency | Retry, queue, pool exhaustion, provider overload, GC |
| Chỉ request có ảnh chậm | Media preparation/transfer | Kích thước ảnh, encode, upload, vision processing |
| RAG request chậm hơn chat thường | Retrieval path | Query embedding, vector search, rerank, document fetch |

Đây là giả thuyết điều tra, không phải kết luận tự động. Dùng trace và metrics của request cụ thể để xác nhận.

## 10. Tối ưu theo từng vùng

### Tối ưu chuẩn bị dữ liệu

- Đo riêng query embedding, retrieval, reranking và context build.
- Giảm số chunk không liên quan bằng filter, topK và reranking có đánh giá.
- Giới hạn lịch sử hội thoại theo token budget.
- Cache dữ liệu có thể tái sử dụng, có phân vùng theo quyền và version.
- Chạy song song các bước độc lập, nhưng giới hạn concurrency.
- Dùng async/batch ingestion thay vì parse tài liệu trong request hỏi đáp.

### Tối ưu kết nối

- Tái sử dụng HTTP client và connection pool.
- Theo dõi pending acquire và pool saturation.
- Cấu hình connect/read/response timeout phù hợp.
- Dùng keep-alive và HTTP protocol phù hợp với provider.
- Tránh tạo TLS connection mới cho từng request nếu có thể reuse an toàn.
- Kiểm tra proxy/gateway có buffering hoặc retry ẩn không.

### Tối ưu suy luận

- Chọn model phù hợp với task, không dùng model lớn nhất cho mọi request.
- Giảm input tokens không cần thiết nhưng giữ đủ context.
- Đặt output token limit theo hợp đồng tính năng.
- Dùng streaming nếu trải nghiệm cần phản hồi sớm.
- Theo dõi TTFT và generation throughput riêng.
- Tránh gọi model nhiều vòng không cần thiết; cache hoặc tái sử dụng kết quả hợp lệ khi policy cho phép.

### Tối ưu post-processing

- Tránh parse/serialize lặp lại.
- Dùng DTO gọn và validate đúng trường cần thiết.
- Không thực hiện I/O blocking trên event loop.
- Đẩy tác vụ hậu xử lý nặng sang worker có giới hạn.
- Đặt rõ response compression và cache policy nếu phù hợp.

## 11. Latency trong workflow nhiều lời gọi

Một workflow có thể gọi moderation, embedding, retrieval và nhiều chat model. Tổng latency không đơn giản là số lần gọi nhân với latency trung bình.

Với các bước tuần tự:

\[
T_{workflow} \approx T_1 + T_2 + \cdots + T_n
\]

Với các nhánh song song độc lập rồi join:

\[
T_{join} \approx \max(T_1, T_2, \ldots, T_n)
\]

Sau đó cộng các bước tuần tự phía sau join. Các công thức này giả định thời gian đo không chồng lấp ngoài cấu trúc pipeline và không tính queue contention do các nhánh cùng tranh tài nguyên.

### Ví dụ

Giả sử một workflow chạy sentiment analysis mất 800 ms và entity extraction mất 1.200 ms. Nếu chạy tuần tự, phần hai nhánh mất khoảng 2.000 ms. Nếu chạy song song, thời gian join gần 1.200 ms, chưa tính overhead và contention. Nếu cả hai gọi cùng một provider có rate limit hoặc cùng connection pool nhỏ, thời gian thực tế có thể cao hơn dự đoán.

### Đo critical path

Trace cần ghi thời gian bắt đầu/kết thúc của từng nhánh. Khi một nhánh hoàn tất sớm, nó có thể phải chờ nhánh khác. Tối ưu nhánh không nằm trên critical path có thể không cải thiện end-to-end latency.

## 12. Retry làm thay đổi latency distribution

Retry thêm thời gian backoff và attempt bổ sung. Một request thành công cuối cùng vẫn có thể có latency cao do lần thử đầu thất bại.

Hãy ghi:

- Latency của từng attempt.
- Backoff duration.
- Tổng logical request duration.
- Số lần retry và loại lỗi.
- Provider/model của từng attempt nếu fallback.

Không chỉ đo thời gian attempt thành công cuối cùng; điều đó làm p95/p99 trông tốt hơn thực tế. Retry nên được giới hạn bởi deadline tổng và không được tạo request bão khi provider đang quá tải.

## 13. Kiểm thử và benchmark latency

### Microbenchmark và integration benchmark khác nhau

- Microbenchmark phù hợp đo code cục bộ như serialization, chunking hoặc token counting.
- Integration benchmark đo cả HTTP client, provider adapter, network và model.
- Load test đo hành vi khi concurrency, queue và quota thay đổi.
- Production telemetry cho biết phân phối latency trong điều kiện sử dụng thực tế.

Không dùng một benchmark local để kết luận provider inference nhanh hay chậm.

### Thiết kế benchmark có kiểm soát

1. Chọn tập input đại diện cho độ dài và loại tác vụ thực tế.
2. Cố định model/provider, options và prompt version trong một lượt so sánh.
3. Ghi rõ concurrency, warm-up, connection reuse và cache state.
4. Đo p50/p95/p99, TTFT, completion time và error rate.
5. Ghi input/output token usage và kích thước payload.
6. Tách cold connection khỏi warm connection khi cần.
7. Lặp đủ số lượng request để giảm nhiễu.
8. Kiểm tra chất lượng output song song với latency.

### Không so sánh khi điều kiện khác nhau

So sánh hai model với prompt khác nhau, output token khác nhau hoặc concurrency khác nhau sẽ không cho kết luận công bằng. Nếu provider thay model version hoặc region trong quá trình benchmark, cần ghi nhận thay đổi đó.

## 14. Dashboard và cảnh báo

Dashboard hiệu năng nên hiển thị theo task type, provider/model profile và stage:

- End-to-end latency p50/p95/p99.
- Preparation latency và từng substage của RAG.
- Connection pool pending/active và timeout.
- Connect/TLS timing nếu HTTP client expose.
- Provider call duration.
- TTFT, chunk interval và stream completion duration.
- Input/output tokens và byte size.
- Retry count, timeout, cancellation và error rate.
- Queue depth, concurrency và bulkhead rejection.

Đặt cảnh báo khi p95/p99 vượt SLO liên tục, connection pool pending tăng, timeout hoặc retry tăng, hay latency chuẩn bị dữ liệu vượt budget. Dùng metric labels có cardinality thấp; không đưa prompt, user ID, session ID hoặc request ID vào labels.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Chỉ đo tổng `ChatClient.call()` | Không biết chậm ở preparation, network hay provider | Đo stage và trace riêng |
| Gọi toàn bộ call duration là model inference | Kết luận sai bottleneck | Tách client wall time và provider timing nếu có |
| Chỉ xem average latency | Bỏ sót tail latency | Theo dõi p50/p95/p99 và timeout rate |
| Đếm ký tự thay cho token | Ước lượng prefill/cost sai | Dùng tokenizer phù hợp hoặc provider usage |
| Tạo HTTP client cho mỗi request | Mất connection reuse, tăng TLS overhead | Reuse client và pool |
| Tăng connection pool khi provider đã rate limit | Tăng tải và lỗi 429 | Điều chỉnh concurrency/rate theo quota |
| Giảm context quá mức để tăng tốc | Mất bằng chứng và giảm chất lượng | Đánh giá retrieval/context trước khi cắt |
| Gọi chunk interval là token latency | Diễn giải sai do adapter/proxy buffering | Đặt tên metric theo dữ liệu thực sự đo |
| Tối ưu nhánh không nằm trên critical path | Không cải thiện end-to-end time | Dùng trace xác định critical path |
| Benchmark ở concurrency khác nhau | So sánh không công bằng | Cố định điều kiện benchmark |

## 16. Quy trình phân rã latency cho một tính năng Spring AI

Khi một endpoint AI chậm, có thể điều tra theo thứ tự:

1. Đo end-to-end latency tại HTTP boundary và lấy p50/p95/p99.
2. Tạo trace cho từng request với stage spans.
3. Đo riêng queue, auth/policy, history, moderation và RAG.
4. Đo prompt size/token estimate trước khi gọi model.
5. Kiểm tra pool wait, connection reuse, DNS/TCP/TLS và network nếu có telemetry.
6. Đo provider call wall time; lấy server timing/usage metadata nếu provider cung cấp.
7. Với streaming, đo TTFT, chunk intervals và completion time.
8. Đo parse, validation và post-processing.
9. Xác định stage nằm trên critical path hoặc chiếm phần lớn latency.
10. Thay đổi một yếu tố, benchmark lại dưới cùng điều kiện và kiểm tra chất lượng output.
11. Theo dõi production sau khi triển khai để xác nhận cải thiện ở p95/p99.

## Kết luận

Độ trễ của ứng dụng Spring AI là tổng hợp của nhiều giai đoạn: chuẩn bị dữ liệu, kết nối tới provider, xử lý ở provider/model và hậu xử lý. Đo một con số tổng quanh `ChatClient` chỉ cho biết wall-clock duration của lời gọi, không tách được chính xác provider queue, prefill hay network nếu thiếu telemetry tương ứng.

Hãy xây latency budget, instrument từng stage bằng metrics/tracing, theo dõi percentile và token usage, rồi tối ưu bottleneck nằm trên critical path. Với streaming, đo TTFT và chunk interval riêng; với RAG, tách embedding/search/rerank/context build; với kết nối, quan sát pool wait và connection reuse. Mỗi tối ưu cần được kiểm tra cùng chất lượng đầu ra, concurrency và chi phí để bảo đảm tốc độ cải thiện thực sự có ích cho sản phẩm.
