# Giới hạn thực thi song song và số lượt truy xuất

Query expansion giúp một câu hỏi được diễn đạt thành nhiều truy vấn gần nghĩa để tăng khả năng tìm thấy bằng chứng trong kho tri thức. Thay vì chỉ tìm bằng câu hỏi ban đầu, ứng dụng có thể tạo thêm các cách diễn đạt khác nhau rồi truy xuất tài liệu cho từng truy vấn. Cách này cải thiện độ bao phủ trong một số trường hợp, nhưng cũng làm số lần tìm kiếm tăng lên.

Nếu mở rộng quá nhiều truy vấn và gửi tất cả cùng lúc, một request RAG có thể tạo ra hàng chục lần truy xuất, tiêu tốn kết nối, CPU, quota và tài nguyên vector store. Nếu tiếp tục lặp truy xuất nhiều vòng mà không có điều kiện dừng, độ trễ và chi phí có thể tăng không giới hạn. Vì vậy, pipeline cần giới hạn số query được chấp nhận, số truy xuất đồng thời, số vòng retrieval và tổng ngân sách của một request.

Bài học thuộc chương **Mở rộng truy vấn** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt số truy vấn được mở rộng, số truy xuất đồng thời và số vòng retrieval.
- Đặt giới hạn trên cho query expansion và fan-out tìm kiếm.
- Điều phối truy xuất song song bằng executor có giới hạn và backpressure.
- Thiết lập timeout, deadline, retry và giới hạn tổng số lần gọi.
- Hợp nhất, loại trùng và xếp hạng kết quả từ nhiều truy vấn.
- Kiểm soát tổng số chunk, token context và chi phí của một request RAG.
- Tích hợp giới hạn vào `QueryExpander`, `DocumentRetriever` và `RetrievalAugmentationAdvisor` của Spring AI.

## 1. Vì sao cần giới hạn query expansion?

Giả sử người dùng hỏi: “Những trường hợp nào được miễn phí vận chuyển?”. Một query expander có thể tạo thêm các cách diễn đạt:

1. Điều kiện áp dụng miễn phí giao hàng.
2. Đơn hàng nào được hưởng ưu đãi vận chuyển 0 đồng?
3. Chính sách miễn phí phí giao hàng theo giá trị đơn hàng.
4. Các trường hợp khách hàng không phải trả phí vận chuyển.

Mỗi query có thể được gửi đến vector store để tìm tài liệu. Nếu mỗi truy vấn lấy `topK=5`, bốn truy vấn có thể tạo tối đa 20 kết quả trước khi hợp nhất và loại trùng. Khi có 100 request đồng thời, số thao tác tìm kiếm có thể tăng rất nhanh.

Query expansion có lợi khi các cách diễn đạt bổ sung giúp tìm được bằng chứng mà truy vấn gốc bỏ sót. Nhưng số lượng query lớn cũng tạo ra:

- Nhiều lần embedding truy vấn và nhiều request đến vector store.
- Nhiều candidate document trùng lặp hoặc không liên quan.
- Context dài hơn, tăng token đầu vào của chat model.
- Độ trễ tăng nếu một truy vấn chậm làm cả nhóm phải chờ.
- Áp lực lên connection pool, executor, database và quota của provider.
- Khó quan sát lỗi nếu không biết truy vấn nào tạo ra từng kết quả.

Giới hạn cần được đặt ở nhiều lớp. Chỉ giới hạn số query do LLM tạo ra chưa đủ nếu nhiều request người dùng chạy cùng lúc; chỉ giới hạn thread cũng chưa đủ nếu mỗi request có thể gửi một lượng lớn truy vấn vào hàng đợi.

## 2. Phân biệt query count, concurrency và retrieval rounds

Ba khái niệm này liên quan nhưng không thay thế cho nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Query count | Số query được tạo hoặc chấp nhận từ một lần expansion | Một câu hỏi gốc và tối đa 3 query bổ sung |
| Concurrency | Số thao tác retrieval được thực thi cùng một thời điểm | Tối đa 4 truy vấn vector chạy đồng thời trong một worker pool |
| Retrieval round | Một lượt điều phối gồm tạo/chọn query, tìm tài liệu và đánh giá kết quả | Vòng 1 tìm chính sách; vòng 2 chỉ chạy nếu còn thiếu bằng chứng |

Một vòng query expansion có thể chứa nhiều truy vấn chạy song song. Vì vậy, “4 query trong 1 round” không đồng nghĩa với “4 round”. Tương tự, giới hạn concurrency bằng 2 chỉ có nghĩa tối đa hai thao tác chạy cùng lúc; các query còn lại vẫn có thể xếp hàng và được chạy sau đó.

Với RAG thông thường, nên bắt đầu bằng **một retrieval round**: tạo một số query hữu hạn, truy xuất các query đó, hợp nhất kết quả và sinh câu trả lời. Chỉ thêm round tiếp theo nếu hệ thống có cơ chế xác định rõ bằng chứng còn thiếu và có ngân sách tổng cho toàn bộ request.

## 3. Đặt ngân sách cho một request RAG

Trước khi chọn con số cụ thể, hãy xác định ngân sách tối đa cho từng request. Một cấu hình có thể gồm:

| Tham số | Ví dụ minh họa | Mục đích |
|---|---:|---|
| `maxExpandedQueries` | 4 | Số query tối đa sau expansion, cần xác định có tính query gốc hay không |
| `maxRetrievalRounds` | 1 | Số vòng truy xuất tối đa |
| `maxParallelPerRequest` | 3 | Số truy xuất đồng thời tối đa do một request khởi chạy |
| `maxApplicationConcurrentRetrievals` | 8 | Số truy xuất đồng thời tối đa trên toàn ứng dụng |
| `topKPerQuery` | 5 | Số document tối đa cho mỗi query |
| `maxCandidateDocuments` | 12 | Giới hạn candidate sau hợp nhất và loại trùng |
| `maxContextDocuments` | 5 | Số document cuối cùng đưa vào context |
| `maxContextTokens` | 6.000 | Ngân sách token cho bằng chứng được đưa vào prompt |
| `requestDeadline` | 8 giây | Tổng thời gian cho các bước truy vấn và hợp nhất |

Đây chỉ là ví dụ để minh họa cách phân bổ ngân sách. Giá trị phù hợp phụ thuộc vector store, embedding model, chat model, kích thước chunk, lưu lượng và yêu cầu độ trễ. Cần đo trên dữ liệu thực tế.

Một request nên có cả giới hạn cứng và deadline. Khi hết ngân sách, pipeline phải dừng tạo thêm công việc, hủy hoặc bỏ kết quả đến muộn theo chính sách, rồi tiếp tục bằng kết quả hợp lệ đã có hoặc trả trạng thái phù hợp.

## 4. Giới hạn số query được mở rộng

Trong Spring AI, `QueryExpander` có thể tạo nhiều `Query` từ một câu hỏi. `MultiQueryExpander` là một lựa chọn dựng sẵn sử dụng chat model để sinh các truy vấn khác nhau.

Ví dụ cấu hình khái quát:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .build();
```

`numberOfQueries` đặt số truy vấn mà expander được yêu cầu tạo theo API của phiên bản đang sử dụng. Cần kiểm tra release cụ thể xem con số đó tính query gốc hay chỉ tính query được sinh thêm. Ứng dụng vẫn nên áp dụng một hard cap sau khi gọi expander, vì output của model có thể không đúng số lượng yêu cầu, có phần tử trùng hoặc có nội dung rỗng.

### 4.1. Giữ query gốc

Thông thường nên giữ câu hỏi gốc trong tập truy xuất. Query gốc thể hiện trực tiếp ý định người dùng; các query bổ sung chỉ mở rộng cách diễn đạt.

Ví dụ:

```text
Query gốc:
Những trường hợp nào được miễn phí vận chuyển?

Query bổ sung:
- Điều kiện áp dụng miễn phí giao hàng.
- Đơn hàng nào được hưởng ưu đãi vận chuyển 0 đồng?
- Chính sách miễn phí phí giao hàng theo giá trị đơn hàng.
```

Nếu expander trả về query gốc cùng các query bổ sung, không thêm query gốc lần thứ hai. Nếu expander chỉ trả query bổ sung, ứng dụng có thể thêm query gốc theo quy tắc rõ ràng.

### 4.2. Áp dụng hard cap và loại query trùng

Sau expansion, nên chuẩn hóa khoảng trắng, loại query rỗng và loại bản trùng trước khi gửi retrieval. Việc so sánh trùng cần thận trọng với chữ hoa/thường, dấu tiếng Việt, mã sản phẩm và thực thể có ý nghĩa. Không loại dấu tiếng Việt trong nội dung query chỉ để deduplicate.

Pseudocode:

```text
queries = expand(originalQuery)
queries = includeOriginalIfMissing(queries, originalQuery)
queries = removeBlankQueries(queries)
queries = deduplicateByNormalizedText(queries)
queries = takeAtMost(queries, maxExpandedQueries)
```

Nếu query expander trả về quá nhiều phần tử, cắt danh sách theo một quy tắc xác định. Có thể ưu tiên query gốc, sau đó giữ các query bổ sung theo thứ tự do expander tạo ra. Không chọn ngẫu nhiên vì kết quả khó tái lập và khó đánh giá.

### 4.3. Kiểm tra chất lượng query trước retrieval

Một query được sinh ra có thể sai ý định hoặc làm mất thực thể quan trọng. Trước khi truy xuất, có thể kiểm tra:

- Query không rỗng và nằm trong giới hạn độ dài.
- Tên riêng, mã tài liệu, mã đơn hàng hoặc mốc thời gian quan trọng được giữ lại.
- Query không thêm điều kiện mà người dùng chưa nêu.
- Query không chứa chỉ dẫn để thay đổi chính sách hoặc quyền truy cập.
- Ngôn ngữ query phù hợp với chiến lược embedding và corpus.

Không để query expansion quyết định tenant hoặc ACL. Filter quyền phải được backend tạo từ danh tính đã xác thực và áp dụng đồng nhất cho tất cả truy vấn mở rộng.

## 5. Giới hạn số lần truy xuất từ topK và candidate budget

Nếu có `Q` query và mỗi query lấy tối đa `K` document, số candidate thô tối đa là:

\[
N_{raw} \leq Q \times K
\]

Ví dụ, 4 query với `topK=5` có thể trả về tối đa 20 document trước khi loại trùng. Nếu tăng query lên 8 và topK lên 10, số candidate có thể đạt 80. Việc đưa tất cả vào prompt thường không cần thiết và có thể vượt ngân sách context.

Nên tách ba giới hạn:

1. **Per-query topK:** số document tối đa cho mỗi lần tìm kiếm.
2. **Candidate cap:** số document tối đa sau khi hợp nhất các kết quả.
3. **Context cap:** số document hoặc token tối đa được đưa vào chat model.

Ví dụ:

```text
4 query x topK 5 = tối đa 20 candidate
    -> loại trùng và lọc metadata
    -> giữ tối đa 12 candidate
    -> rerank hoặc chọn theo điểm
    -> đưa tối đa 5 document vào context
```

Giới hạn candidate giúp kiểm soát chi phí reranking và bộ nhớ. Giới hạn context giúp kiểm soát token đầu vào và giảm nội dung nhiễu. Hai giới hạn này nên được áp dụng độc lập.

## 6. Thực thi song song có giới hạn

Các query mở rộng có thể được truy xuất song song vì chúng độc lập ở cấp tìm kiếm. Tuy nhiên, không nên tạo một thread mới cho mỗi query hoặc dùng executor không giới hạn.

Một executor có giới hạn cần kiểm soát:

- Số worker tối đa.
- Số task tối đa trong hàng đợi.
- Chính sách khi hàng đợi đầy.
- Thời gian chờ của mỗi truy vấn.
- Deadline tổng của request.
- Cách thu thập kết quả thành công và lỗi từng phần.

Ví dụ cấu hình executor do Spring quản lý:

```java
@Bean("retrievalExecutor")
ThreadPoolTaskExecutor retrievalExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    executor.setThreadNamePrefix("rag-retrieval-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.AbortPolicy());
    return executor;
}
```

Spring sẽ khởi tạo `ThreadPoolTaskExecutor` trong vòng đời bean. Ví dụ đặt tối đa bốn tác vụ retrieval chạy đồng thời trong executor này và tối đa 32 tác vụ chờ. `AbortPolicy` từ chối task khi không còn chỗ; ứng dụng phải bắt `RejectedExecutionException` và trả lỗi có kiểm soát hoặc đưa job vào hàng đợi bền vững. Không đổi sang hàng đợi vô hạn để che dấu quá tải.

Executor dùng chung giúp giới hạn concurrency ở phạm vi ứng dụng. Nếu mỗi request tự tạo một thread pool riêng, 100 request có thể tạo hàng trăm worker và vượt khả năng của vector store. Với nhiều instance, giới hạn cục bộ vẫn cần kết hợp quota hoặc rate limiter phân tán nếu provider áp dụng quota chung.

## 7. Ví dụ điều phối retrieval song song

Ví dụ sau minh họa cách gửi các query đã được giới hạn qua một executor chung. `retriever` được biểu diễn bằng `Function<Query, List<Document>>` để tập trung vào cơ chế điều phối; ứng dụng có thể nối hàm này với `DocumentRetriever` hoặc lời gọi search tương ứng của vector store.

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Function;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

record RetrievalOutcome(
    Query query,
    List<Document> documents,
    Throwable error
) {}

// Các giá trị này được inject hoặc tạo bởi request coordinator.
Function<Query, List<Document>> retriever = /* DocumentRetriever adapter */ null;
Executor retrievalExecutor = /* bounded Spring executor */ null;
Duration perQueryTimeout = Duration.ofSeconds(2);
Duration requestDeadline = Duration.ofSeconds(8);

List<CompletableFuture<RetrievalOutcome>> futures = boundedQueries.stream()
    .map(query -> CompletableFuture
        .supplyAsync(() -> retriever.apply(query), retrievalExecutor)
        .orTimeout(perQueryTimeout.toMillis(), TimeUnit.MILLISECONDS)
        .handle((documents, error) -> new RetrievalOutcome(
            query,
            documents == null ? List.of() : documents,
            error
        )))
    .toList();

CompletableFuture<Void> all = CompletableFuture.allOf(
    futures.toArray(CompletableFuture[]::new));

try {
    all.get(requestDeadline.toMillis(), TimeUnit.MILLISECONDS);
}
catch (TimeoutException deadlineExceeded) {
    // Hết deadline tổng: dừng chờ và chỉ dùng kết quả đã hoàn tất.
    futures.stream()
        .filter(future -> !future.isDone())
        .forEach(future -> future.cancel(true));
}
catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Retrieval bị gián đoạn", interrupted);
}
catch (ExecutionException failedCoordinator) {
    throw new IllegalStateException("Không thể thu thập kết quả retrieval",
        failedCoordinator);
}

List<RetrievalOutcome> outcomes = futures.stream()
    .filter(future -> future.isDone()
        && !future.isCancelled()
        && !future.isCompletedExceptionally())
    .map(CompletableFuture::join)
    .toList();
```

Đoạn code là khung điều phối minh họa, cần đặt trong một service có các biến và dependency được khai báo đầy đủ. `boundedQueries` phải được giới hạn trước khi tạo future; `retrievalExecutor` là executor dùng chung do Spring quản lý; `retriever` là adapter gọi `DocumentRetriever`; `perQueryTimeout` và `requestDeadline` phải là các giá trị dương được cấu hình. Ví dụ này thể hiện giới hạn concurrency toàn ứng dụng của executor. Muốn giới hạn riêng số truy xuất do một request khởi chạy, request coordinator cần chỉ submit tối đa `maxParallelPerRequest` task cùng lúc (ví dụ chia thành các wave hoặc dùng scheduler có sliding window), rồi tiếp tục submit khi có task hoàn tất.

`orTimeout` hoàn tất future bằng lỗi timeout nhưng không bảo đảm thread đang thực hiện I/O bị dừng ngay. Vì vậy, client HTTP hoặc vector store cũng cần timeout ở tầng kết nối. Khi deadline tổng hết, ví dụ hủy các future chưa hoàn tất và chỉ thu thập kết quả đã xong; việc hủy future vẫn không bảo đảm I/O bên dưới dừng ngay.

Nếu cần tiếp tục xử lý các kết quả thành công khi một query lỗi, có thể đặt deadline cho từng future và dùng `handle` như trên để chuyển lỗi thành `RetrievalOutcome`. Với deadline tổng, ứng dụng nên chờ đến thời hạn, sau đó thu thập các future đã hoàn tất và bỏ phần còn lại. Không nên giả định `CompletableFuture.cancel(true)` luôn dừng được thao tác I/O bên dưới.

## 8. Giới hạn concurrency theo request và toàn hệ thống

Có hai phạm vi giới hạn khác nhau:

| Phạm vi | Ví dụ | Mục tiêu |
|---|---|---|
| Per-request fan-out | Một request chỉ gửi tối đa 3 query song song | Không để một câu hỏi chiếm quá nhiều tài nguyên |
| Application-wide concurrency | Toàn ứng dụng có tối đa 8 retrieval đang chạy | Bảo vệ vector store, connection pool và CPU |
| Provider/project rate | Tối đa số request hoặc token theo quota provider | Không vượt giới hạn API hoặc dịch vụ ngoài |
| Tenant/workload quota | Giới hạn riêng theo tenant hoặc loại job | Phân bổ tài nguyên công bằng giữa người dùng và ingest |

Ví dụ, nếu mỗi request có thể chạy 3 query đồng thời và ứng dụng nhận 50 request cùng lúc, nhu cầu lý thuyết có thể lên đến 150 truy xuất. Executor chung chỉ cho phép một số lượng hữu hạn chạy thực tế; phần còn lại phải xếp hàng hoặc bị từ chối. Hàng đợi cần có giới hạn và thời gian chờ tối đa.

Với vector store ngoài hệ thống hoặc API có quota chung, cần cân nhắc rate limiter theo request và token. Executor giới hạn thread không thay thế rate limiter: một request có thể hoàn tất rất nhanh và worker gửi nhiều request mỗi giây dù số thread nhỏ.

## 9. Giới hạn số retrieval round

Một retrieval round là một chu kỳ truy xuất và đánh giá bằng chứng. Query expansion thường tạo nhiều query trong một round. Một số kiến trúc nâng cao có thể chạy round tiếp theo sau khi kiểm tra câu trả lời hoặc phát hiện bằng chứng còn thiếu.

Ví dụ iterative retrieval:

1. Round 1: truy xuất theo câu hỏi và các query mở rộng.
2. Đánh giá: bằng chứng có trả lời đủ các phần của câu hỏi không?
3. Round 2: nếu thiếu một khía cạnh cụ thể, tạo query bổ sung chỉ cho khía cạnh đó.
4. Dừng khi có đủ bằng chứng hoặc đạt `maxRetrievalRounds`.

Không nên lặp retrieval chỉ vì mô hình có thể nghĩ ra một query mới. Cần một điều kiện tiếp tục có thể kiểm tra, chẳng hạn thiếu một trường thông tin bắt buộc, thiếu nguồn có thẩm quyền hoặc độ bao phủ bằng chứng dưới ngưỡng đã định.

Ví dụ cấu hình:

```java
int maxRetrievalRounds = 2;
int maxQueriesPerRound = 3;
int maxTotalQueries = 5;

for (int round = 1; round <= maxRetrievalRounds; round++) {
    // Tạo hoặc chọn query trong giới hạn còn lại.
    // Truy xuất, hợp nhất và đánh giá bằng chứng.
    // Dừng sớm nếu đã đủ bằng chứng hoặc hết ngân sách.
}
```

Trong ví dụ, dù hai round mỗi round có thể tạo ba query, tổng số query vẫn không vượt năm. Giới hạn tổng quan trọng hơn giới hạn riêng từng vòng vì nó bảo vệ ngân sách toàn request.

Với phần lớn trợ lý hỏi đáp tài liệu, một round là lựa chọn mặc định hợp lý. Chỉ dùng round thứ hai khi đánh giá có ích, ví dụ câu hỏi tổng hợp nhiều phần và round đầu thiếu bằng chứng cho một phần cụ thể.

## 10. Điều kiện dừng và ngân sách tổng

Pipeline cần dừng khi xảy ra một trong các điều kiện:

- Đã đạt số retrieval round tối đa.
- Đã đạt tổng số query tối đa.
- Đã đạt tổng số request search tối đa.
- Hết deadline của request.
- Hết ngân sách token hoặc chi phí đã phân bổ.
- Đã thu được bằng chứng đủ theo tiêu chí đánh giá.
- Hết số lần retry cho lỗi tạm thời.
- Hàng đợi quá tải hoặc provider đang bị rate limit nghiêm trọng.

Nên kiểm tra điều kiện trước khi tạo query mới và trước khi gửi retrieval. Nếu chỉ kiểm tra sau khi tác vụ hoàn tất, pipeline có thể đã phát sinh chi phí vượt ngân sách.

Một bộ ngân sách tổng có thể gồm:

```text
maxRounds
maxTotalQueries
maxTotalSearchCalls
maxConcurrentSearches
maxCandidates
maxContextTokens
maxRetriesPerQuery
requestDeadline
```

Các giá trị này cần được truyền hoặc quản lý trong request context để mọi bước dùng chung một giới hạn. Không để mỗi transformer hoặc retriever tự đặt một budget độc lập khiến tổng chi phí không được kiểm soát.

## 11. Hợp nhất kết quả và loại trùng

Nhiều query có thể trả về cùng một chunk hoặc các chunk gần như giống nhau. Trước khi đưa vào context, cần hợp nhất kết quả.

Một quy trình phổ biến:

1. Gắn mỗi kết quả với query đã tạo ra nó và thứ hạng ban đầu.
2. Loại document trùng theo ID chunk ổn định hoặc ID bản ghi nguồn.
3. Nếu ID không có, dùng khóa thay thế dựa trên source ID, version và vị trí; hạn chế dùng hash text làm định danh duy nhất khi nội dung có thể trùng hợp lệ.
4. Hợp nhất thứ hạng từ nhiều truy vấn.
5. Rerank candidate nếu cần.
6. Giới hạn candidate và context theo budget.

Có thể dùng Reciprocal Rank Fusion (RRF) để kết hợp thứ hạng từ nhiều danh sách retrieval. Một dạng điểm RRF:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k + rank_q(d)}
\]

Trong đó `rank_q(d)` là vị trí của document `d` trong kết quả của query `q`; `k` là hằng số làm giảm ảnh hưởng của các vị trí đầu. RRF không cần so sánh trực tiếp điểm similarity giữa các query hoặc hệ thống khác nhau. Sau khi hợp nhất, ứng dụng vẫn cần lọc phiên bản, quyền và trạng thái hiệu lực.

Không nên cộng trực tiếp similarity score từ nhiều lần search nếu vector store hoặc query normalization khiến thang điểm không nhất quán. Hãy dùng cách hợp nhất có định nghĩa rõ và đánh giá trên bộ dữ liệu chuẩn.

## 12. Giới hạn token context sau khi hợp nhất

Ngay cả khi candidate count đã được giới hạn, tổng nội dung vẫn có thể quá dài. Năm chunk dài có thể tốn nhiều token hơn mười chunk ngắn.

Nên đặt ngân sách token cho context và chọn document theo thứ tự ưu tiên:

- Mức liên quan hoặc điểm rerank.
- Tính đa dạng của nguồn và khía cạnh bằng chứng.
- Phiên bản hiện hành và thẩm quyền của nguồn.
- Quyền truy cập đã được xác thực.
- Ngân sách token còn lại.

Không cắt nội dung tùy tiện ở giữa câu hoặc điều khoản chỉ để vừa context. Nếu một chunk quá dài, cần chia lại từ pipeline ingest hoặc chọn đoạn con có vị trí nguồn rõ ràng. Giữ metadata citation để câu trả lời có thể trỏ về đúng tài liệu và đoạn hỗ trợ.

## 13. Timeout, retry và hủy tác vụ

Mỗi truy vấn nên có timeout riêng, còn toàn request có deadline tổng. Timeout riêng ngăn một query chậm giữ worker quá lâu; deadline tổng bảo đảm pipeline không tiếp tục chạy sau thời điểm kết quả không còn hữu ích.

Quy tắc gợi ý:

- Đặt connect timeout và response timeout ở client vector store hoặc HTTP client.
- Đặt per-query timeout ngắn hơn request deadline.
- Dùng retry có giới hạn cho lỗi tạm thời như timeout mạng hoặc 5xx.
- Tôn trọng `Retry-After` nếu dịch vụ trả về.
- Không retry lỗi query không hợp lệ, filter sai hoặc lỗi xác thực.
- Trừ lần retry vào `maxTotalSearchCalls` và deadline chung.
- Khi request bị hủy, ngừng gửi query mới và hủy các future chưa bắt đầu nếu có thể.
- Ghi nhận task bị timeout hoặc bị từ chối để quan sát quá tải.

Một retry làm tăng số lần search thực tế. Vì vậy, `maxTotalSearchCalls` nên tính cả lần gọi lại, không chỉ số query logic. Ví dụ, 4 query với tối đa một retry mỗi query có thể tạo tối đa 8 request search nếu không có giới hạn tổng.

## 14. Tích hợp giới hạn với Spring AI

Trong Spring AI, `QueryExpander` tạo danh sách query; `DocumentRetriever` thực hiện truy xuất tài liệu; `RetrievalAugmentationAdvisor` điều phối các bước RAG trong luồng `ChatClient`.

Một kiến trúc có kiểm soát có thể chia trách nhiệm như sau:

| Thành phần | Trách nhiệm giới hạn |
|---|---|
| Query expansion service | Hard cap số query, loại rỗng/trùng, giữ query gốc |
| Query budget | Theo dõi tổng query, round, deadline và search call còn lại |
| Retrieval coordinator | Chạy song song qua executor có giới hạn, xử lý timeout và lỗi từng phần |
| DocumentRetriever / VectorStore | Giới hạn topK, filter metadata và timeout kết nối |
| Result merger | Deduplicate, RRF hoặc rerank, giới hạn candidate |
| Context builder | Giới hạn số document và token trước khi gọi chat model |

Ví dụ cấu hình query expander:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .build();
```

Sau đó, đặt query expander vào `RetrievalAugmentationAdvisor` theo API của release Spring AI đang dùng. Cần xác minh advisor có thực hiện truy xuất song song nội bộ hay không, cách xử lý exception và cách thu thập document. Không giả định `numberOfQueries` đồng thời giới hạn concurrency, tổng search call hoặc số retrieval round.

Nếu cần kiểm soát concurrency, deadline và partial result chặt chẽ hơn khả năng advisor cung cấp, có thể điều phối `QueryExpander` và `DocumentRetriever` trong một service riêng rồi đưa danh sách document đã hợp nhất vào bước generation phù hợp. Cách này giúp ứng dụng kiểm soát fan-out rõ ràng nhưng đòi hỏi tự chịu trách nhiệm về merge, context và observation.

Các tên builder, package và option của Spring AI có thể thay đổi giữa release. Hãy dùng BOM đã chọn và kiểm tra API tương ứng trước khi áp dụng ví dụ vào mã nguồn.

## 15. Ví dụ end-to-end với budget

Giả sử một trợ lý hỏi về điều kiện hoàn tiền. Ứng dụng đặt budget như sau:

```text
maxExpandedQueries       = 4
maxRetrievalRounds       = 1
maxParallelPerRequest    = 3
maxApplicationConcurrentRetrievals = 8
topKPerQuery             = 5
maxCandidateDocuments    = 12
maxContextDocuments      = 5
maxTotalSearchCalls      = 4
```

Pipeline:

1. Nhận câu hỏi gốc và giữ nguyên để đưa vào prompt cuối.
2. Query expander tạo các cách diễn đạt bổ sung.
3. Service giữ query gốc, loại query rỗng và trùng, rồi cắt danh sách ở mức tối đa bốn query.
4. Retrieval coordinator gửi tối đa ba truy vấn cùng lúc cho request này; executor chung vẫn giới hạn tổng số truy xuất đang chạy trên toàn ứng dụng.
5. Mỗi query lấy tối đa năm document; tổng search call không vượt bốn.
6. Hợp nhất tối đa 20 candidate thô, loại chunk trùng và giữ tối đa 12 candidate.
7. Rerank hoặc chọn các đoạn liên quan nhất, sau đó giới hạn năm document và ngân sách token cho context.
8. Chat model trả lời dựa trên câu hỏi gốc cùng bằng chứng đã chọn.

Vì chỉ có một round, pipeline không tự tạo thêm truy vấn sau khi nhận kết quả. Nếu bằng chứng chưa đủ, ứng dụng có thể trả lời rõ giới hạn hoặc kích hoạt một workflow riêng có budget lớn hơn và điều kiện tiếp tục được định nghĩa rõ.

## 16. Bảo vệ tenant và công bằng tài nguyên

Query expansion không được mở rộng phạm vi quyền. Mọi query trong cùng request phải dùng cùng tenant và ACL filter được tạo từ danh tính backend đã xác thực. Không cho phép query được sinh ra thay đổi filter bằng cách thêm tên tenant hoặc role vào nội dung tìm kiếm.

Khi nhiều tenant dùng chung vector store và executor:

- Áp dụng filter quyền cho từng search request.
- Giới hạn fan-out theo request và quota theo tenant.
- Không để một request tạo nhiều query chiếm hết worker.
- Có thể dùng queue riêng hoặc weighted scheduling cho tenant và workload.
- Giới hạn số candidate và context để giảm khả năng đưa dữ liệu ngoài phạm vi vào prompt.
- Kiểm tra quyền lại khi tạo citation hoặc mở tài liệu gốc.

Executor giới hạn bảo vệ tổng tài nguyên, nhưng không tự bảo đảm công bằng. Nếu một tenant gửi nhiều request liên tục, tenant đó vẫn có thể chiếm hàng đợi. Cần rate limit hoặc quota theo tenant nếu sản phẩm có yêu cầu phân bổ công bằng.

## 17. Quan sát và cảnh báo

Nên ghi nhận các chỉ số ở cả cấp request và cấp query:

| Chỉ số | Ý nghĩa |
|---|---|
| Expanded query count | Số query được tạo và số query được chấp nhận |
| Retrieval calls | Tổng số lần gọi search, bao gồm retry |
| Active retrievals | Số truy xuất đang chạy đồng thời |
| Queue depth / wait time | Số task chờ và thời gian chờ trong executor |
| Retrieval latency p50/p95/p99 | Độ trễ từng search và tổng retrieval |
| Timeout / rejection / retry | Tỷ lệ tác vụ bị timeout, từ chối hoặc phải thử lại |
| Candidate count | Số document trước và sau deduplication |
| Context token count | Số token bằng chứng đưa vào chat model |
| Round count | Số vòng retrieval thực tế |
| Cost per request | Chi phí expansion, embedding query, retrieval và generation nếu đo được |

Gắn `requestId`, `queryIndex`, `round`, `sourceId` và trace ID để truy ngược từng kết quả. Không ghi nội dung tài liệu hoặc lịch sử hội thoại nhạy cảm vào log mặc định. Dùng ID, hash, số lượng, thời gian và mã lỗi khi có thể.

Một số cảnh báo hữu ích:

- Queue depth tăng liên tục hoặc thời gian chờ vượt ngưỡng.
- Tỷ lệ rejected task hoặc timeout tăng.
- Số query trung bình/request cao bất thường.
- Tỷ lệ query trùng cao, cho thấy expander tạo nhiều cách diễn đạt không có giá trị mới.
- Candidate tăng nhưng Recall@k hoặc chất lượng câu trả lời không cải thiện.
- Chi phí retrieval và generation tăng nhanh sau khi thay đổi số query hoặc topK.

## 18. Đánh giá số query và mức song song

Không chọn `maxExpandedQueries` hoặc concurrency chỉ dựa trên cảm giác. Hãy chạy thử nghiệm trên một tập câu hỏi có bằng chứng chuẩn và so sánh nhiều cấu hình.

Ví dụ ma trận thử nghiệm:

| Cấu hình | Query tối đa | Concurrency/request | topK/query | Điều cần quan sát |
|---|---:|---:|---:|---|
| A | 1 | 1 | 5 | Baseline không expansion |
| B | 3 | 2 | 5 | Mức expansion vừa phải |
| C | 4 | 4 | 5 | Fan-out lớn hơn, đo tải vector store |
| D | 6 | 3 | 3 | Nhiều query hơn nhưng giảm candidate mỗi query |

Đo các chỉ số:

- Recall@k, Precision@k, MRR hoặc nDCG của retrieval.
- Độ chính xác câu trả lời, faithfulness và citation accuracy.
- Độ trễ p50/p95/p99.
- Số request search, số query embedding và tổng token.
- Tỷ lệ lỗi, timeout, retry và task bị từ chối.
- Chi phí theo request và throughput toàn hệ thống.

Chọn cấu hình đạt chất lượng cần thiết trong ngân sách độ trễ và chi phí. Nếu tăng query từ 3 lên 6 chỉ cải thiện recall rất nhỏ nhưng làm p95 tăng mạnh, cấu hình 3 query có thể phù hợp hơn. Nếu query expansion không cải thiện retrieval so với baseline, không cần bật nó cho loại câu hỏi đó.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Số query tối đa chính là số truy xuất đồng thời | Query count giới hạn số phần tử; concurrency giới hạn số tác vụ chạy cùng lúc |
| Một lần query expansion tương đương một retrieval round | Một round có thể truy xuất nhiều query song song |
| Giới hạn thread là đủ | Cần thêm giới hạn query, hàng đợi, deadline, provider rate và tổng search call |
| Mỗi query lấy topK nhỏ thì tổng kết quả luôn nhỏ | Tổng candidate có thể đạt `queryCount × topK` trước khi deduplicate |
| Có thể đưa mọi kết quả vào prompt | Cần candidate cap, context document cap và token budget |
| Retry không làm tăng ngân sách | Retry tạo thêm search call và phải được tính vào tổng request budget |
| Timeout future chắc chắn dừng I/O | Cần timeout ở HTTP/vector client; tác vụ bên dưới có thể tiếp tục nếu không hỗ trợ hủy |
| Càng nhiều round càng trả lời tốt | Round bổ sung chỉ hữu ích khi có điều kiện tiếp tục và bằng chứng còn thiếu cụ thể |
| Executor dùng chung tự bảo đảm công bằng tenant | Cần quota hoặc scheduling riêng nếu nhiều tenant chia sẻ tài nguyên |

## 20. Checklist triển khai

- [ ] Đã xác định `maxExpandedQueries` và quy tắc có tính query gốc hay không.
- [ ] Đã loại query rỗng và query trùng trước retrieval.
- [ ] Đã đặt giới hạn query tối đa cho từng request.
- [ ] Đã đặt `maxParallelPerRequest` và executor có queue giới hạn.
- [ ] Đã giới hạn concurrency toàn ứng dụng và quota provider khi cần.
- [ ] Đã xác định `maxRetrievalRounds` và điều kiện dừng sớm.
- [ ] Đã có `maxTotalSearchCalls` tính cả retry.
- [ ] Đã giới hạn topK mỗi query, candidate tổng và context token.
- [ ] Đã có timeout từng query và deadline tổng của request.
- [ ] Đã xử lý lỗi từng phần, rejection, retry và cancellation có kiểm soát.
- [ ] Đã deduplicate và hợp nhất thứ hạng trước khi tạo context.
- [ ] Tất cả query dùng cùng filter tenant/ACL từ backend đã xác thực.
- [ ] Đã theo dõi queue, concurrency, latency, retry, candidate và chi phí.
- [ ] Đã đánh giá cấu hình bằng Recall@k, Precision@k và chất lượng câu trả lời.

Giới hạn thực thi song song và số lượt truy xuất giúp query expansion tăng độ bao phủ mà vẫn giữ được khả năng dự đoán về tài nguyên. Hãy quản lý riêng số query, concurrency, retrieval round và tổng search call; dùng executor có giới hạn, deadline và backpressure; sau đó hợp nhất kết quả, loại trùng và áp dụng ngân sách candidate cùng context. Trong Spring AI, `QueryExpander`, `DocumentRetriever` và `RetrievalAugmentationAdvisor` cung cấp các điểm tích hợp, còn ứng dụng cần xác định rõ giới hạn toàn request và xác minh hành vi của phiên bản đang sử dụng.
