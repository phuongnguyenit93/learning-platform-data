# Phân rã độ trễ thành embedding, truy xuất, rerank và sinh

Một request RAG có thể mất vài giây dù từng thành phần riêng lẻ có vẻ nhanh. Người dùng gửi câu hỏi, ứng dụng có thể biến đổi query, tạo embedding, tìm vector, lọc và xếp hạng lại tài liệu, dựng context rồi gọi chat model để sinh câu trả lời. Nếu chỉ đo thời gian của toàn endpoint, nhóm phát triển biết request chậm nhưng không biết giai đoạn nào đang chiếm phần lớn thời gian và cần tối ưu ở đâu.

Phân rã độ trễ giúp đo từng giai đoạn trên cùng một request, xác định thời gian chờ và thời gian xử lý, rồi liên hệ chúng với chất lượng retrieval, độ dài context, số token và chi phí. Bốn giai đoạn trọng tâm của bài là embedding, retrieval, reranking và generation. Trong đó cần phân biệt embedding tài liệu lúc ingest với embedding câu hỏi trên đường xử lý online: embedding tài liệu thường nằm ngoài thời gian phản hồi của một câu hỏi, còn query embedding thường nằm trên critical path của request.

Bài học thuộc chương **Hiệu năng và chi phí** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Mô tả các giai đoạn tạo nên độ trễ end-to-end của một request RAG.
- Phân biệt document embedding trong ingestion với query embedding trong truy vấn online.
- Đo riêng thời gian embedding, vector search, reranking, context assembly và generation.
- Dùng Micrometer metrics, tracing và log có cấu trúc để tìm bottleneck.
- Đọc p50, p95, p99, time-to-first-token và throughput đúng ngữ cảnh.
- Nhận diện ảnh hưởng của batch size, topK, filter, candidate count và output token.
- Chọn tối ưu dựa trên dữ liệu đo được mà vẫn bảo toàn recall, citation và chất lượng câu trả lời.
- Xây dựng baseline và kiểm tra hiệu quả tối ưu sau khi thay đổi cấu hình.

## 1. Đường đi của một request RAG

Một pipeline RAG điển hình có thể được phân rã như sau:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authentication và validation]
    B --> C[Query transformation nếu cần]
    C --> D[Query embedding]
    D --> E[Vector search / metadata filter]
    E --> F[Deduplicate và rerank]
    F --> G[Context selection và prompt assembly]
    G --> H[Chat model generation]
    H --> I[Citation validation / response mapping]
    I --> J[HTTP response]
```

Các bước có thể khác nhau tùy kiến trúc. Ví dụ, một `VectorStore` adapter có thể gọi `EmbeddingModel` bên trong `similaritySearch`, khiến query embedding và vector search xuất hiện như một thao tác tổng hợp nếu chỉ đo ở lớp service. Một pipeline khác có thể chạy nhiều truy vấn song song, hoặc bỏ qua reranking khi candidate ít.

Để phân tích chính xác, cần xác định:

- Điểm bắt đầu và kết thúc của mỗi span.
- Thành phần nào gọi thành phần nào.
- Những bước nào chạy tuần tự, song song hoặc lồng nhau.
- Thời gian nào nằm trên critical path và thời gian nào chỉ là công việc nền.
- Có bao nhiêu lần gọi model, embedding, vector store và reranker trong một request.

Không nên cộng tất cả span duration một cách máy móc. Nếu span generation nằm bên trong span ChatClient hoặc span advisor, phép cộng có thể đếm cùng một khoảng thời gian hai lần. Cần phân biệt thời gian bao trùm (inclusive) và thời gian riêng của một bước (exclusive).

## 2. Công thức độ trễ end-to-end

Với pipeline chạy tuần tự, độ trễ có thể được mô tả gần đúng:

\[
T_{E2E} = T_{queue} + T_{auth} + T_{transform} + T_{embed}
          + T_{retrieve} + T_{rerank} + T_{context}
          + T_{generate} + T_{post} + T_{network}
\]

Trong đó:

- `T_queue`: thời gian request chờ tài nguyên hoặc connection.
- `T_transform`: viết lại hoặc làm rõ query nếu pipeline có bước này.
- `T_embed`: tạo vector cho query trong đường online.
- `T_retrieve`: tìm candidate, áp dụng filter và lấy kết quả từ vector store/search backend.
- `T_rerank`: xếp hạng lại candidate bằng model hoặc thuật toán khác.
- `T_context`: chọn tài liệu, đếm token và dựng prompt.
- `T_generate`: thời gian chat model tạo câu trả lời.
- `T_post`: kiểm tra citation, parse output và ánh xạ response.
- `T_network`: truyền dữ liệu giữa client, application và provider.

Nếu các bước A và B chạy song song, thời gian của nhánh đó gần với `max(T_A, T_B)` cộng overhead điều phối, không phải luôn là `T_A + T_B`. Ví dụ hai truy vấn retrieval độc lập có thể chạy đồng thời; request vẫn phải chờ nhánh chậm hơn trước khi hợp nhất kết quả.

### 2.1. Critical path quan trọng hơn tổng CPU time

Một request có thể thực hiện nhiều việc đồng thời. CPU time tổng của các task có thể lớn hơn wall-clock latency vì các task chồng lấn. Để biết người dùng phải chờ bao lâu, hãy đo wall-clock trên critical path. Để tối ưu chi phí tài nguyên, hãy theo dõi thêm CPU, số lần gọi và tổng thời gian xử lý của từng task.

Ví dụ hai nhánh retrieval chạy song song:

| Nhánh | Thời gian |
|---|---:|
| Search theo query gốc | 180 ms |
| Search theo query mở rộng | 260 ms |
| Hợp nhất và deduplicate | 35 ms |

Nếu hai search thật sự chạy đồng thời, phần retrieval mất khoảng 260 ms cộng overhead hợp nhất, không phải 440 ms. Nếu chúng dùng chung một executor bận hoặc bị giới hạn concurrency, thời gian chờ queue có thể làm lợi ích song song biến mất.

## 3. Phân biệt embedding ingestion và query embedding

Embedding xuất hiện ở hai thời điểm khác nhau:

| Loại | Thời điểm | Nhiệm vụ | Có nằm trên request hỏi đáp? |
|---|---|---|---|
| Document embedding | Ingestion hoặc re-index | Chuyển từng chunk tài liệu thành vector để lưu vào vector store | Thường không |
| Query embedding | Mỗi lần truy vấn vector | Chuyển câu hỏi thành vector để tìm các chunk gần nhất | Có, nếu vector retrieval cần embedding |

Document embedding thường là workload nền hoặc batch. Nó ảnh hưởng thời gian nạp dữ liệu, độ mới của index, chi phí embedding và khả năng bắt kịp thay đổi nguồn. Không cộng toàn bộ thời gian embedding tài liệu vào latency của từng câu hỏi. Tuy nhiên, nếu ứng dụng nạp tài liệu ngay trong request rồi lập tức hỏi đáp, phần đó có thể nằm trên critical path và cần được đo riêng.

Query embedding thường xử lý một câu hỏi hoặc một nhóm query đã biến đổi. Thời gian phụ thuộc model, provider, kích thước input, network, queue và cách batching. Với embedding provider từ xa, thời gian chờ mạng có thể lớn hơn thời gian tính toán bản thân vector.

## 4. Đo thời gian query embedding

Nếu ứng dụng gọi `EmbeddingModel` trực tiếp, có thể bọc lời gọi bằng timer. Ví dụ dưới đây dùng Micrometer `MeterRegistry` và một timer riêng cho stage:

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class RagStageMetrics {

    private final MeterRegistry registry;

    public RagStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String stage, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        }
        catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        }
        finally {
            sample.stop(Timer.builder("rag.stage.duration")
                .description("Duration of a RAG processing stage")
                .tag("stage", stage)
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

Có thể dùng helper này quanh adapter embedding:

```java
float[] queryVector = stageMetrics.record(
    "query_embedding",
    () -> queryEmbeddingService.embed(transformedQuery.text())
);
```

`queryEmbeddingService` là abstraction của ứng dụng bao quanh embedding model. Đoạn code minh họa cách instrument một lời gọi đồng bộ; nếu API trả `Flux`, `Mono` hoặc `CompletableFuture`, cần giữ timer cho đến khi publisher/future kết thúc, thay vì dừng ngay khi tạo đối tượng bất đồng bộ.

### 4.1. Khi VectorStore tự gọi EmbeddingModel

Nhiều integration của Spring AI nhận query dạng text và tự gọi embedding model bên trong `VectorStore.similaritySearch(SearchRequest)`. Nếu chỉ bọc `similaritySearch`, timer sẽ bao gồm cả query embedding và backend search. Khi cần tách hai phần:

- Instrument `EmbeddingModel` tại bean hoặc adapter mà vector store sử dụng.
- Instrument thao tác truy vấn backend ở lớp vector store hoặc repository nếu integration cho phép.
- Dùng tracing/observations của Spring AI và Micrometer để xem span lồng nhau.
- Tránh gọi embedding lần thứ hai chỉ để đo, vì việc đó vừa làm tăng latency vừa làm tăng chi phí.

Nếu backend adapter không cung cấp điểm instrument riêng cho vector search, hãy ghi metric `retrieval_total` và nêu rõ nó bao gồm query embedding. Không báo cáo con số đó như thời gian vector search thuần.

### 4.2. Những yếu tố làm embedding chậm

- Query dài hoặc có nhiều nội dung dán kèm.
- Provider ở xa ứng dụng hoặc có network latency cao.
- Rate limit khiến request phải chờ hoặc retry.
- Batch không phù hợp với kích thước workload.
- Connection pool hoặc executor bị bão hòa.
- Model embedding lớn hơn mức cần thiết.
- Gọi embedding lặp lại cho cùng query mà không có cache hợp lý.

Đo p50/p95 theo độ dài query và theo model/provider. Không chỉ xem trung bình vì một số request bị retry hoặc queue có thể làm p95 tăng mạnh.

## 5. Đo document embedding trong ingestion

Document embedding cần metric riêng vì workload của nó khác online query. Nên đo:

- Số chunk trong mỗi batch.
- Số input token hoặc ký tự được gửi đi.
- Thời gian chuẩn bị batch và gọi embedding provider.
- Throughput, ví dụ chunk/giây hoặc token/giây.
- Retry, rate limit và lỗi theo batch.
- Thời gian ghi vector vào store sau khi có embedding.
- Độ trễ từ khi nguồn thay đổi đến khi version mới có thể truy xuất.

Không gộp `embedding_duration` của ingestion với `query_embedding_duration` thành một biểu đồ duy nhất. Hai workload có tần suất, batch size và mục tiêu khác nhau. Ingestion có thể ưu tiên throughput và chi phí; query embedding ưu tiên latency của từng request.

Batch lớn có thể giảm overhead network nhưng làm tăng thời gian chờ gom batch, bộ nhớ và tác động khi một batch lỗi. Chọn batch size bằng thử nghiệm trên giới hạn provider và kích thước chunk thực tế.

## 6. Đo retrieval và vector search

Retrieval có thể bao gồm nhiều hoạt động: tạo query vector, áp dụng tenant/ACL filter, tìm nearest neighbors, lọc theo threshold, đọc metadata và chuyển kết quả thành `Document`.

Các yếu tố ảnh hưởng:

- Số lượng vector và dimension.
- Loại index và cấu hình index.
- Metric distance như cosine, dot product hoặc Euclidean.
- `topK` và score threshold.
- Metadata filter và độ chọn lọc của filter.
- Kích thước payload, metadata và nội dung được trả về.
- Connection pool, network và tải đồng thời.
- Warm/cold cache và trạng thái index.

Nên ghi các thuộc tính có cardinality thấp:

| Metric/attribute | Ý nghĩa |
|---|---|
| `rag.retrieval.duration` | Thời gian retrieval tổng |
| `rag.retrieval.result_count` | Số candidate trả về |
| `rag.retrieval.top_k` | Giá trị topK được yêu cầu |
| `rag.retrieval.filter_used` | Có áp dụng filter hay không |
| `rag.retrieval.empty_result` | Truy vấn có kết quả rỗng không |
| `rag.retrieval.backend` | Loại backend, ví dụ pgvector hoặc Qdrant |

Không gắn query text, user ID, tenant ID hoặc document ID làm tag metric. Các giá trị đó có thể có cardinality rất cao và chứa thông tin nhạy cảm. Nếu cần liên kết một request cụ thể, dùng trace ID trong tracing thay vì metric label.

## 7. Đo retrieval qua Spring AI

Với `DocumentRetriever`, có thể đo thời gian của thao tác retrieve:

```java
List<Document> candidates = stageMetrics.record(
    "retrieval_total",
    () -> documentRetriever.retrieve(query)
);
```

Đây là metric của toàn thao tác retriever. Nếu `VectorStoreDocumentRetriever` tự gọi embedding bên trong, `retrieval_total` sẽ chứa cả query embedding và vector search. Hãy dùng metric này như một tổng thời gian cho tới khi có instrument sâu hơn.

Nếu cần đo chính xác hơn, có thể instrument các component bên dưới bằng Micrometer Observation hoặc wrapper riêng. Spring AI có hỗ trợ observability cho một số thành phần model và vector store; mức chi tiết phụ thuộc module, integration và phiên bản. Kiểm tra span thực tế được xuất ra thay vì giả định mọi backend đều phát một span riêng cho embedding và search.

### 7.1. Kiểm tra thời gian ở backend

Nếu retrieval chậm, đo thêm ở chính vector database:

- Thời gian query server-side.
- Thời gian chờ connection hoặc worker.
- Thời gian thực thi filter và nearest-neighbor search.
- Index scan so với sequential scan nếu backend cung cấp.
- Kích thước payload và thời gian serialize.
- Tải CPU, memory, disk và cache hit.

Nếu client span dài nhưng server query nhanh, phần chậm có thể nằm ở network, pool, serialization hoặc embedding. Nếu server query cũng chậm, xem lại index, dimension, filter và tải backend.

## 8. Đo reranking

Reranker thường nhận query cùng danh sách candidate rồi chấm điểm hoặc sắp xếp lại. Thời gian có thể tăng theo số candidate, độ dài nội dung và loại model.

Một số cách triển khai:

- Cross-encoder từ provider bên ngoài.
- Reranker model chạy nội bộ.
- LLM-based reranking hoặc relevance grading.
- Thuật toán cục bộ như MMR hoặc rule-based score.

Nên đo riêng:

- `candidate_count` trước rerank.
- `rerank_input_tokens` hoặc tổng độ dài văn bản gửi đi.
- `rerank_duration`.
- Số kết quả còn lại sau threshold.
- Số candidate bị lỗi hoặc không có score.
- `rerank_provider` và model version ở dạng tag giới hạn.

Ví dụ instrument adapter reranker:

```java
List<ScoredDocument> ranked = stageMetrics.record(
    "rerank",
    () -> reranker.rerank(query.text(), candidates)
);
```

Nếu reranker gọi model từ xa, thời gian có thể gồm network, queue và model inference. Nếu chạy local, CPU/GPU contention và batch size có thể chi phối. Không so sánh trực tiếp score của vector similarity với score reranker nếu hai hệ thống dùng thang đo khác nhau.

### 8.1. Candidate count là biến hiệu năng quan trọng

Rerank top 100 thường tốn hơn rerank top 10. Tuy nhiên, giảm candidate quá mạnh có thể loại mất bằng chứng cần thiết trước khi reranker có cơ hội đưa nó lên đầu.

Hãy đánh giá theo nhiều mức candidate, ví dụ 10, 20, 40, trên cùng bộ câu hỏi có nhãn. Với mỗi mức, đo:

- p50/p95 rerank latency.
- Recall@candidate trước rerank.
- MRR/nDCG sau rerank.
- Citation coverage và answer faithfulness.
- Token và chi phí reranker.

Chọn candidate count thấp nhất vẫn đạt mục tiêu chất lượng. Không chọn chỉ dựa vào thời gian.

## 9. Đo context assembly

Sau rerank, ứng dụng có thể deduplicate, chọn document, cắt đoạn, dựng citation và render prompt. Bước này đôi khi bị bỏ qua khi đo, nhưng có thể tốn thời gian đáng kể nếu xử lý nhiều metadata hoặc tài liệu lớn.

Đo:

- Số document đầu vào và số document được giữ.
- Số token context sau render.
- Thời gian deduplicate và context selection.
- Thời gian tạo citation group.
- Số byte của prompt cuối.
- Số lần cắt hoặc loại document do token budget.

Ví dụ:

```java
List<Document> selected = stageMetrics.record(
    "context_selection",
    () -> contextSelector.select(ranked, maxContextTokens)
);

String promptContext = stageMetrics.record(
    "context_render",
    () -> contextRenderer.render(selected)
);
```

Nếu context assembly chiếm tỷ lệ đáng kể, xem lại cách parse metadata, số lượng candidate và việc lặp render. Không cache context nếu cache có thể vượt tenant boundary hoặc dùng tài liệu đã hết hiệu lực.

## 10. Đo generation

Generation thường là một trong các thành phần chiếm nhiều thời gian nhất, đặc biệt khi output dài hoặc model ở xa. Cần phân biệt:

- **Time to first token (TTFT):** thời gian từ khi request generation bắt đầu đến chunk nội dung đầu tiên.
- **Inter-token/chunk latency:** khoảng thời gian giữa các phần được stream.
- **Generation duration:** thời gian từ lúc gọi model đến khi response hoàn tất.
- **Output tokens:** số token model sinh ra.
- **Tokens per second:** tốc độ sinh token, theo cách tính phù hợp với provider.

Với call đồng bộ, chỉ đo tổng thời gian generation sẽ không cho biết người dùng phải chờ bao lâu trước khi thấy nội dung. Với stream, TTFT và tốc độ phát chunk phản ánh trải nghiệm tốt hơn.

Ví dụ đo call:

```java
String answer = stageMetrics.record(
    "generation",
    () -> chatClient.prompt()
        .system(systemPrompt)
        .user(renderedQuestionAndContext)
        .call()
        .content()
);
```

Timer này đo thời gian của lời gọi `ChatClient` trong đoạn code. Nếu advisor thực hiện retrieval bên trong chính lời gọi đó, metric sẽ bao gồm các bước advisor; muốn đo generation thuần cần instrument span chat model bên dưới hoặc tách retrieval khỏi call.

### 10.1. Đo TTFT và thời gian stream hoàn tất

Với Reactor `Flux`, timer phải sống đến khi stream kết thúc hoặc bị hủy. Ví dụ dưới đây minh họa hai timer; timer chỉ được tạo khi có subscription:

```java
Flux<String> streamAnswer() {
    return Flux.defer(() -> {
        Timer.Sample total = Timer.start(meterRegistry);
        Timer.Sample firstChunk = Timer.start(meterRegistry);
        AtomicBoolean seenFirstChunk = new AtomicBoolean(false);

        return chatClient.prompt()
            .user(promptText)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (seenFirstChunk.compareAndSet(false, true)) {
                    firstChunk.stop(ttftTimer);
                }
            })
            .doFinally(signal -> {
                total.stop(streamDurationTimer);
                if (!seenFirstChunk.get()) {
                    noFirstChunkCounter.increment();
                }
            });
    });
}
```

Đây là ví dụ cấu trúc; `meterRegistry`, `ttftTimer`, `streamDurationTimer`, `noFirstChunkCounter` và `promptText` là dependency của service. Nếu stream bị hủy hoặc lỗi trước chunk đầu tiên, không ghi TTFT như một lần thành công; ghi outcome riêng. Với `Flux<ChatResponse>`, có thể trích metadata/usage từ response cuối nếu provider cung cấp.

Không gọi `.block()` trong controller reactive chỉ để đo tổng thời gian. Hãy trả publisher để framework quản lý subscription, cancellation và backpressure.

## 11. Phân rã bằng tracing và span

Metrics cho biết phân phối latency qua nhiều request; tracing cho biết một request cụ thể đã đi qua các thành phần nào. Một trace RAG có thể gồm:

```text
HTTP POST /ask                         2,450 ms
  query.transform                        95 ms
  query.embedding                       120 ms
  vector.search                         180 ms
  document.rerank                       260 ms
  context.assemble                       35 ms
  chat.generation                     1,650 ms
  citation.validate                      22 ms
  response.serialize                     18 ms
```

Các số liệu chỉ minh họa. Trong trace thật, một span có thể lồng trong span khác; ví dụ embedding và vector search có thể là child span của retrieval. Không cộng duration của parent với child để tính tổng request.

Mỗi span nên có:

- Tên stage ổn định.
- Start/end timestamp.
- Outcome: success, error, timeout hoặc cancelled.
- Model/provider/backend ở dạng định danh giới hạn.
- Kích thước input/output hoặc candidate count.
- Request/trace correlation ID.

Không gắn raw query, document text, email, tenant ID hoặc user ID vào metric tag. Với tracing, chỉ thêm attribute có chủ đích và tuân theo chính sách dữ liệu; trace có thể được export sang hệ thống bên ngoài.

### 11.1. Micrometer Observation và Spring AI

Spring AI tích hợp với hệ sinh thái Micrometer để quan sát một số hoạt động như chat model, embedding model, vector store và tool execution tùy module và phiên bản. Spring Boot Actuator cùng Micrometer Tracing có thể xuất metrics và trace đến hệ thống quan sát.

Thực hành:

1. Bật các dependency Actuator/Micrometer phù hợp.
2. Kiểm tra observation nào được tạo bởi model/vector store integration.
3. Bổ sung custom observation cho query transformation, context assembly và logic nghiệp vụ chưa được instrument.
4. Kiểm tra span parent-child để tránh đo trùng.
5. Giới hạn dữ liệu nhạy cảm trong observation và trace.

Tên observation, property bật/tắt và mức độ chi tiết có thể thay đổi theo release Spring AI. Hãy xem trace thực tế từ đúng BOM của ứng dụng thay vì giả định mọi integration cung cấp cùng span.

## 12. Tách thời gian xử lý khỏi thời gian chờ

Latency cao không phải lúc nào cũng do model hoặc database xử lý chậm. Một request có thể chờ ở:

- HTTP server thread hoặc reactive scheduler.
- Connection pool đến database hoặc provider.
- Executor queue cho reranker hoặc tác vụ blocking.
- Rate limit và retry backoff.
- Semaphore giới hạn concurrency.
- DNS, TLS handshake hoặc network connection.
- Batch window chờ đủ số item.

Nên đo queue wait và execution duration riêng nếu hệ thống có executor hoặc pool. Ví dụ một vector query mất 80 ms trên database nhưng request chờ 400 ms để lấy connection; chỉ nhìn server query time sẽ bỏ sót nguyên nhân.

Với workload blocking trong WebFlux, không chạy trực tiếp trên event loop. Chuyển sang scheduler phù hợp hoặc dùng client reactive. Tuy nhiên, chuyển scheduler không làm giảm thời gian backend; nó chỉ tránh chặn event loop và cải thiện khả năng phục vụ request khác.

## 13. Đọc p50, p95 và p99

Average latency dễ bị che khuất bởi các request chậm bất thường. Nên theo dõi phân vị:

| Chỉ số | Ý nghĩa | Dùng để xem |
|---|---|---|
| p50 | 50% request hoàn tất không quá thời gian này | Trải nghiệm điển hình |
| p95 | 95% request hoàn tất không quá thời gian này | Trải nghiệm của nhóm chậm hơn và SLO phổ biến |
| p99 | 99% request hoàn tất không quá thời gian này | Tail latency và các trường hợp hiếm nhưng rất chậm |
| max | Request chậm nhất trong cửa sổ | Điều tra sự cố, không dùng làm chỉ số ổn định duy nhất |

Đo các phân vị theo stage và end-to-end. Một hệ thống có p50 generation thấp nhưng p95 vector search cao vẫn có thể gây trải nghiệm không ổn định.

Phân đoạn theo loại request, model, backend, độ dài query hoặc số candidate với số lượng nhóm có kiểm soát. Tránh tạo label từ nội dung tùy ý vì sẽ làm tăng cardinality và chi phí metrics.

## 14. Tạo baseline trước khi tối ưu

Không nên thay topK, model hoặc index trước khi có baseline. Một baseline tối thiểu cần:

- Cùng tập câu hỏi đại diện cho workload thật.
- Cùng corpus snapshot và embedding model.
- Cùng cấu hình topK, filter, reranker và context budget.
- Số lần chạy đủ để quan sát phân phối latency.
- Warm-up tách khỏi phép đo chính nếu backend có cache/index warm-up.
- Ghi p50/p95/p99, throughput, error rate, token và chi phí.
- Ghi Recall@k, MRR/nDCG, citation coverage và answer faithfulness.

Ví dụ baseline minh họa:

| Stage | p50 | p95 | Ghi chú |
|---|---:|---:|---|
| Query embedding | 90 ms | 180 ms | Provider từ xa |
| Vector retrieval | 130 ms | 310 ms | topK=20 |
| Reranking | 240 ms | 520 ms | 20 candidate |
| Context assembly | 25 ms | 70 ms | 6 document cuối |
| Generation | 1.200 ms | 2.800 ms | Streaming, 350 output token |
| End-to-end | 1.850 ms | 3.900 ms | Có queue và post-processing |

Các giá trị chỉ minh họa cách đọc bảng; không phải benchmark hoặc mục tiêu hiệu năng của Spring AI.

## 15. Tối ưu embedding latency

Sau khi đo, có thể cân nhắc:

- Chọn embedding model nhỏ hơn nếu chất lượng retrieval vẫn đạt mục tiêu.
- Dùng batch cho ingestion; không gom query online thành batch lớn nếu làm tăng thời gian chờ.
- Cache query embedding cho query lặp lại khi chính sách dữ liệu cho phép.
- Tránh gọi embedding hai lần trong cùng request.
- Giảm nội dung thừa trong query nhưng giữ thực thể và điều kiện quan trọng.
- Dùng region/provider gần ứng dụng nếu đáp ứng yêu cầu dữ liệu.
- Tối ưu connection reuse và timeout.

Cache key cần bao gồm model/version, chuẩn hóa query và mọi yếu tố ảnh hưởng embedding. Không dùng một cache chung cho dữ liệu tenant nếu nội dung query có thể nhạy cảm hoặc policy yêu cầu cách ly. Cache embedding không thay thế filter quyền ở retrieval.

Đo cả cache hit rate và retrieval quality. Một cache stale hoặc key chuẩn hóa quá mạnh có thể dùng vector của query khác và làm giảm recall.

## 16. Tối ưu vector retrieval latency

Các hướng thường cần thử nghiệm:

- Chọn index phù hợp quy mô và yêu cầu recall.
- Điều chỉnh tham số index theo tài liệu backend.
- Giữ `topK` đủ để recall tốt nhưng không lấy quá nhiều candidate.
- Tối ưu metadata filter và index cho các trường filter.
- Giảm payload trả về nếu không cần toàn bộ metadata/content.
- Đặt connection pool, timeout và concurrency phù hợp.
- Dùng hybrid retrieval chỉ khi cải thiện chất lượng đủ bù chi phí.
- Cache kết quả retrieval với key chứa filter, version và quyền phù hợp.

Không tối ưu bằng cách bỏ ACL filter hoặc bỏ điều kiện version. Một query nhanh nhưng trả dữ liệu ngoài quyền là lỗi bảo mật, không phải cải thiện hiệu năng.

## 17. Tối ưu reranking latency

Reranking có thể là bottleneck nếu gọi model từ xa hoặc xử lý quá nhiều candidate. Có thể:

- Giảm candidate count sau khi xác minh recall của retrieval.
- Dùng reranker nhỏ hơn hoặc chạy gần ứng dụng.
- Batch candidate nếu provider hỗ trợ và batch không tăng thời gian chờ quá mức.
- Cắt excerpt theo ranh giới nội dung có nghĩa, giữ source ID và offset.
- Bỏ reranking với loại query mà baseline cho thấy không cải thiện.
- Cache score theo query/document/model version trong phạm vi an toàn.
- Chạy các tác vụ rerank độc lập song song khi backend chịu được tải.

Đánh giá MRR/nDCG và citation coverage sau mỗi thay đổi. Giảm thời gian rerank bằng cách chỉ giữ 3 candidate có thể làm mất bằng chứng ở vị trí thứ 8; thời gian tốt hơn nhưng answer quality giảm.

## 18. Tối ưu generation latency

Generation thường phụ thuộc model, prompt size, input tokens, output tokens, provider load và network. Các hướng tối ưu:

- Chọn model nhanh hơn nếu chất lượng đạt yêu cầu.
- Giảm prompt token trùng lặp và context không liên quan.
- Giữ output ngắn theo loại câu hỏi.
- Dùng streaming để giảm time-to-first-token cảm nhận.
- Tránh thêm model call không cần thiết trong query rewrite hoặc evaluator.
- Chọn provider/region phù hợp với yêu cầu latency và dữ liệu.
- Dùng prompt cache nếu provider hỗ trợ và nội dung cache ổn định.

Streaming thường cải thiện thời điểm người dùng nhìn thấy nội dung đầu tiên, không nhất thiết giảm tổng thời gian model hoàn tất. Đo riêng TTFT, inter-token latency và total generation duration.

Không giảm context chỉ để giảm generation time nếu bằng chứng quan trọng bị mất. Hãy đo faithfulness, correctness và citation coverage cùng với latency.

## 19. Tối ưu các bước trước và sau model

Query transformation, history loading, deduplication, citation building và response validation cũng tiêu thụ thời gian. Nếu các bước này chiếm tỷ lệ lớn:

- Bỏ query rewrite cho câu hỏi độc lập.
- Chỉ tải history cần thiết theo conversation và token budget.
- Dùng ID ổn định để deduplicate trong một lượt thay vì so sánh text toàn bộ.
- Tạo citation metadata từ evidence registry đã có, tránh truy vấn nguồn lặp lại.
- Validate các điều kiện xác định trước; chỉ dùng LLM judge khi cần đánh giá ngữ nghĩa.
- Chạy các bước độc lập song song nếu không làm thay đổi thứ tự hoặc ranh giới bảo mật.

Không chạy citation validation sau khi đã trả response nếu sản phẩm yêu cầu citation hợp lệ trước khi công bố. Nếu cần streaming, phải thiết kế event và trạng thái hoàn tất rõ ràng.

## 20. Độ trễ, throughput và concurrency

Giảm latency của một request không đảm bảo hệ thống phục vụ được nhiều request hơn. Khi tăng concurrency, provider có thể rate limit, database connection pool có thể cạn và executor queue có thể dài.

Theo dõi đồng thời:

- Request throughput (request/giây).
- In-flight requests.
- Queue wait và active workers.
- Connection pool usage.
- Provider rate limit/retry.
- Error, timeout và cancellation rate.
- p50/p95/p99 ở từng stage.

Nếu một stage có latency cao và concurrency cao, cần kiểm tra giới hạn downstream. Không tăng thread pool vô hạn; điều đó có thể làm nhiều request cùng chờ một backend vốn đã quá tải.

## 21. Độ trễ và chi phí cần được xem cùng nhau

Latency và cost có liên hệ nhưng không đồng nhất. Một model call có thể nhanh nhưng giá cao; một batch embedding có thể tăng throughput nhưng làm tăng thời gian chờ. Nên ghi chi phí theo stage:

| Stage | Thành phần chi phí |
|---|---|
| Document embedding | Input token/record của corpus, số lần re-embed |
| Query embedding | Số query, token và cache hit/miss |
| Retrieval | Tài nguyên vector database, compute, storage và network |
| Reranking | Candidate count, input token và số lần gọi model |
| Generation | Input token, output token, model pricing và retry |
| Evaluation | Số lần LLM judge và lượng evidence gửi đến evaluator |

Một công thức ước lượng đơn giản:

\[
C_{request} = C_{query\_embedding} + C_{retrieval}
             + C_{rerank} + C_{generation} + C_{evaluation}
\]

Chi phí vector database có thể được tính theo thời gian/tài nguyên hoặc phân bổ theo request tùy mô hình billing. Không cộng một mức giá giả định nếu provider không công bố cách tính; dùng usage và pricing thực tế của môi trường triển khai.

## 22. Xây dựng dashboard theo stage

Một dashboard vận hành nên có các nhóm:

**Latency:** end-to-end p50/p95/p99; embedding p95; retrieval p95; rerank p95; generation TTFT và total duration.

**Volume:** request rate, query count, candidate count, document count, output token count và concurrent requests.

**Quality:** Recall@k, MRR/nDCG, citation coverage, faithfulness, abstention rate và error rate.

**Cost:** embedding token, rerank token, generation input/output token, provider calls và cost per successful answer.

**Reliability:** timeout, retry, rate limit, empty retrieval, cancellation và lỗi theo backend/provider.

Dashboard nên hỗ trợ lọc theo model version, vector backend, release ứng dụng và loại request. Giới hạn số label để metrics không tăng cardinality ngoài kiểm soát.

## 23. Quy trình tìm bottleneck

Khi p95 end-to-end tăng, có thể điều tra theo thứ tự:

1. So sánh end-to-end trace với baseline để tìm span tăng nhiều nhất.
2. Xác định thời gian tăng nằm ở execution hay queue/network.
3. Kiểm tra số lần gọi, candidate count, input/output token và retry có thay đổi không.
4. Đối chiếu metric backend với client span.
5. Kiểm tra chất lượng retrieval và answer để biết có thể giảm công việc nào an toàn.
6. Thử một thay đổi đơn lẻ trên cùng tập workload.
7. So sánh latency, throughput, cost và quality trước/sau.
8. Giữ thay đổi chỉ khi đạt mục tiêu mà không làm giảm chất lượng hoặc độ tin cậy ngoài ngưỡng.

Ví dụ cách diễn giải:

| Quan sát | Hướng điều tra |
|---|---|
| Query embedding p95 tăng, vector search ổn định | Provider, network, rate limit, connection và batch |
| Retrieval p95 tăng, query embedding ổn định | Index, filter, database load, connection pool |
| Rerank p95 tăng theo candidate count | Candidate budget, provider, batch và model size |
| TTFT tăng nhưng retrieval ổn định | Chat model queue, prompt size, provider/network |
| Total generation tăng cùng output token | Output length, model throughput và giới hạn token |
| End-to-end tăng nhưng các stage ổn định | Queue ở ingress, scheduler, serialization hoặc network |

## 24. Ví dụ phân tích một request

Giả sử trace của một request có các thời gian:

| Giai đoạn | Thời gian |
|---|---:|
| Queue và validation | 70 ms |
| Query embedding | 140 ms |
| Vector retrieval | 210 ms |
| Reranking 30 candidate | 480 ms |
| Context assembly | 45 ms |
| Generation | 1.650 ms |
| Citation validation và serialize | 55 ms |
| **End-to-end** | **2.650 ms** |

Trong ví dụ này, generation chiếm phần lớn thời gian, reranking là giai đoạn lớn thứ hai. Có thể thử giảm candidate từ 30 xuống 15, nhưng phải kiểm tra Recall@candidate và MRR sau rerank. Nếu chất lượng không giảm, thay đổi đó có thể tiết kiệm gần nửa thời gian rerank. Nếu generation là bottleneck, cần đo TTFT, prompt token và output token trước khi đổi model.

Không nên cộng số liệu của các span lồng nhau vào bảng như thể chúng độc lập. Bảng chỉ hợp lệ khi các stage được đo trên các khoảng không chồng lấn hoặc đã tính exclusive duration.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Embedding latency chỉ có một loại | Document embedding thường thuộc ingestion; query embedding thuộc đường online |
| `similaritySearch` duration là vector search thuần | Adapter có thể embed query bên trong nên timer bao gồm cả embedding |
| Tổng span duration bằng end-to-end latency | Span lồng nhau hoặc chạy song song làm tổng duration khác wall-clock |
| Average latency đủ để đánh giá | p95/p99 cho thấy tail latency và request chậm |
| Streaming làm generation nhanh hơn | Streaming chủ yếu cải thiện TTFT cảm nhận; total duration có thể không đổi |
| Giảm topK luôn là tối ưu | Có thể làm giảm recall và bỏ mất bằng chứng |
| Reranker càng nhiều candidate càng tốt | Candidate nhiều tăng latency/cost; cần cân bằng với chất lượng |
| Thread pool lớn luôn tăng throughput | Có thể làm downstream quá tải và queue dài hơn |
| Cache query có thể bỏ qua ACL | Quyền vẫn phải được kiểm tra ở retrieval và khi mở citation |
| Tối ưu latency đồng nghĩa tối ưu cost | Giá model, token, database và tài nguyên có mô hình tính phí khác nhau |
| Test trên một request đủ chứng minh hiệu năng | Cần workload đại diện, phân phối latency và kiểm tra chất lượng |

## 26. Checklist triển khai

- [ ] Đã vẽ critical path từ request đến response.
- [ ] Đã phân biệt document embedding với query embedding.
- [ ] Đã đo query transformation, embedding, retrieval, rerank, context và generation riêng.
- [ ] Đã xác định retrieval timer có bao gồm embedding nội bộ hay không.
- [ ] Đã dùng Micrometer metrics/tracing hoặc instrumentation tương đương.
- [ ] Đã phân biệt inclusive và exclusive span duration.
- [ ] Đã đo queue wait, execution time, network và retry khi cần.
- [ ] Đã theo dõi p50, p95, p99 và end-to-end latency.
- [ ] Với streaming, đã đo TTFT, chunk latency và total duration.
- [ ] Đã ghi candidate count, topK, context token và output token.
- [ ] Metric tags không chứa query, user, tenant hoặc document ID có cardinality cao.
- [ ] Đã lập baseline trên workload và corpus đại diện.
- [ ] Mỗi thay đổi hiệu năng đều được đánh giá lại recall, citation và answer quality.
- [ ] Đã theo dõi cost theo embedding, retrieval, reranking, generation và evaluation.
- [ ] Đã kiểm tra concurrency, queue, connection pool và downstream rate limit.
- [ ] Đã phân biệt thời gian ingestion với latency của request hỏi đáp.

Muốn tối ưu RAG đúng chỗ, trước hết phải phân rã latency theo critical path. Đo riêng query embedding, vector retrieval, reranking, context assembly và generation; đồng thời tách document embedding của ingestion khỏi request online. Dùng metrics để theo dõi phân phối qua nhiều request và tracing để tìm nguyên nhân của một request cụ thể. Mọi thay đổi như giảm topK, candidate count, prompt token hoặc đổi model đều cần được đánh giá cùng recall, citation, faithfulness, throughput và cost để bảo đảm hệ thống nhanh hơn mà vẫn trả lời dựa trên bằng chứng.
