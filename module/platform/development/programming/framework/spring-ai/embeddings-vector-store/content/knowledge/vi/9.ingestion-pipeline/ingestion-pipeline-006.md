# Cân bằng giới hạn token mỗi tài liệu với tổng token của một lô

Khi nạp nhiều `Document` vào vector store, ứng dụng phải cân bằng hai giới hạn khác nhau: **số token của từng input** và **tổng token của tất cả input trong một request embedding**. Một chunk có thể hợp lệ khi gửi riêng nhưng khiến cả batch vượt giới hạn khi ghép với các chunk khác. Ngược lại, một batch có tổng token thấp vẫn có thể thất bại nếu một input riêng lẻ quá dài hoặc số lượng input vượt giới hạn của nhà cung cấp.

Với Spring AI, `EmbeddingModel` nhận văn bản hoặc danh sách văn bản để tạo vector; `VectorStore.add(List<Document>)` thường phối hợp embedding model và lưu các document vào vector store. Vì vậy, pipeline cần kiểm soát kích thước chunk trước, sau đó đóng gói các chunk thành batch theo ngân sách token và giới hạn request của model/provider. Hai bước này liên quan nhưng giải quyết hai bài toán khác nhau.

## 1. Phân biệt giới hạn mỗi input và giới hạn của batch

Một request embedding có thể chịu nhiều loại giới hạn cùng lúc:

| Giới hạn | Phạm vi | Câu hỏi cần trả lời |
|---|---|---|
| Token tối đa mỗi input | Một văn bản hoặc một chunk | Một `Document` có quá dài để model xử lý không? |
| Tổng token tối đa mỗi request | Tất cả input trong cùng request | Tổng token của các chunk trong batch có vượt giới hạn không? |
| Số input tối đa mỗi request | Số văn bản trong batch | Batch có quá nhiều document dù token còn ít không? |
| Kích thước payload | Toàn bộ HTTP body | JSON/request có vượt giới hạn truyền tải không? |
| Request/token rate limit | Theo khoảng thời gian | Ứng dụng có gửi quá nhiều request hoặc token trong một phút không? |
| Concurrency limit | Số request đang chạy đồng thời | Có quá nhiều worker cùng gọi provider không? |

Các giới hạn trên không thay thế cho nhau. Giảm số input không đảm bảo tổng token hợp lệ; giảm tổng token cũng không đảm bảo từng input hợp lệ. Rate limit theo phút và giới hạn tổng token trong một request là hai cơ chế khác nhau.

Ví dụ, giả sử cấu hình minh họa của một model có:

- Tối đa 4.000 token cho mỗi input.
- Tối đa 6.000 token cho tổng input trong một request.
- Tối đa 16 input trong một request.

Một chunk có 4.500 token vi phạm giới hạn từng input dù nó là input duy nhất. Hai chunk có 3.500 token mỗi chunk đều hợp lệ riêng lẻ nhưng tổng 7.000 token vượt giới hạn request. Mười bảy chunk rất ngắn có thể vượt giới hạn số input dù tổng token thấp.

Các con số này chỉ dùng để minh họa. Giới hạn thực tế phụ thuộc model, provider, phiên bản API, cấu hình adapter và có thể thay đổi theo thời gian. Hãy đọc tài liệu của model đang dùng và đặt giới hạn trong cấu hình ứng dụng.

## 2. Chunk size và batch size giải quyết hai vấn đề khác nhau

**Chunk size** quyết định lượng nội dung nằm trong một `Document` được embedding. Nó ảnh hưởng đến ngữ cảnh, độ tập trung của vector, khả năng truy xuất và giới hạn token mỗi input.

**Batch size** quyết định có bao nhiêu `Document` được gửi trong một đợt gọi embedding. Nó ảnh hưởng đến tổng token/request, số input/request, overhead mạng, bộ nhớ và throughput.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Chunking]
    B --> C1[Chunk 1: 1.800 tokens]
    B --> C2[Chunk 2: 2.100 tokens]
    B --> C3[Chunk 3: 1.700 tokens]
    B --> C4[Chunk 4: 1.200 tokens]
    C1 --> D[Batch planner]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E[Batch 1: 5.600 tokens]
    D --> F[Batch 2: 1.200 tokens]
    E --> G[EmbeddingModel]
    F --> G
    G --> H[VectorStore]
```

Không ghép nội dung của nhiều chunk thành một chuỗi lớn chỉ để đạt batch size. Mỗi chunk cần giữ là một input riêng để nhận một vector riêng và bảo toàn metadata, ID, nguồn trích dẫn. Batching chỉ gom nhiều input vào cùng một request hoặc một đợt xử lý.

Một tài liệu dài thường được chia thành nhiều chunk trước. Sau đó batch planner đóng gói các chunk theo ngân sách tổng. Không nên tăng chunk size chỉ để giảm số request nếu điều đó làm vector trộn nhiều chủ đề hoặc vượt giới hạn input.

## 3. Xác định ngân sách token an toàn

Trước khi đóng gói batch, cần xác định giới hạn hiệu dụng cho ứng dụng. Gọi:

- `L_i`: giới hạn token của một input.
- `L_b`: giới hạn tổng token của một request.
- `L_n`: số input tối đa trong một request.
- `r`: tỷ lệ dự phòng để tránh chạm sát giới hạn.

Ngân sách sử dụng có thể được đặt như sau:

\[
 B_i = \lfloor L_i \times (1-r) \rfloor
\]

\[
 B_b = \lfloor L_b \times (1-r) \rfloor
\]

Ví dụ dùng dự phòng 10% thì ứng dụng chỉ đóng gói đến 90% giới hạn provider. Tỷ lệ dự phòng cần được điều chỉnh theo độ chính xác của tokenizer, cách provider tính token và các thành phần bổ sung mà adapter có thể gửi. Không có một tỷ lệ cố định đúng cho mọi model.

Nếu provider có giới hạn số input, đặt `B_n = L_n` hoặc thấp hơn để có thêm khoảng trống vận hành. Nếu giới hạn payload cũng quan trọng, cần theo dõi kích thước request theo byte ngoài số token.

Token phải được đếm bằng tokenizer phù hợp với embedding model đang sử dụng. Ước lượng theo số ký tự có thể sai đáng kể, đặc biệt với tiếng Việt có dấu, mã nguồn, URL, bảng, JSON và nội dung đa ngôn ngữ. Nếu chưa có tokenizer tương thích, có thể dùng ước lượng bảo thủ để lập batch rồi theo dõi lỗi từ provider; không xem phép ước lượng đó là số token chính xác.

## 4. Đếm token ở đúng cấp độ

Với mỗi chunk, cần đếm token của chính nội dung sẽ gửi tới embedding model. Nếu ứng dụng chuẩn hóa hoặc thêm prefix vào văn bản trước khi embedding, bộ đếm phải tính cả phần đó. Nếu provider hoặc adapter thêm instruction/prefix nội bộ, hãy kiểm tra cách tính token của integration.

Một abstraction nhỏ giúp tách logic đếm token khỏi thuật toán đóng gói:

```java
@FunctionalInterface
public interface TokenCounter {
    int countTokens(String text);
}
```

Triển khai `TokenCounter` theo tokenizer tương thích với model. Không dùng tokenizer của một model chat khác nếu chưa xác nhận hai model dùng cùng cách mã hóa token.

Các nguyên tắc khi đếm:

- Đếm sau khi nội dung đã được chuẩn hóa và sau khi chunking hoàn tất.
- Không đếm token của toàn bộ tài liệu rồi chia đều cho số chunk; mỗi chunk có độ dài khác nhau.
- Không cộng số ký tự hoặc số từ rồi gọi đó là token count.
- Cache kết quả đếm theo hash nội dung và phiên bản tokenizer nếu cùng một chunk được xử lý nhiều lần.
- Ghi nhận phiên bản tokenizer/model trong cấu hình ingestion để có thể tái lập kết quả.

## 5. Đóng gói batch theo tổng token và số input

Một thuật toán đơn giản, dễ kiểm soát là duyệt chunk theo thứ tự, cộng token vào batch hiện tại và đóng batch trước khi thêm input tiếp theo nếu bất kỳ giới hạn nào bị vượt. Thuật toán cần kiểm tra riêng trường hợp một chunk tự nó đã vượt giới hạn.

Ví dụ cấu hình và kiểu dữ liệu:

```java
public record EmbeddingBatchLimits(
    int maxTokensPerInput,
    int maxTokensPerBatch,
    int maxInputsPerBatch
) {
    public EmbeddingBatchLimits {
        if (maxTokensPerInput <= 0
                || maxTokensPerBatch <= 0
                || maxInputsPerBatch <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }
    }
}

public record DocumentBatch(List<Document> documents, int totalTokens) {
    public DocumentBatch {
        documents = List.copyOf(documents);
    }
}
```

Batch planner:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class EmbeddingBatchPlanner {

    private final TokenCounter tokenCounter;
    private final EmbeddingBatchLimits limits;

    public EmbeddingBatchPlanner(
            TokenCounter tokenCounter,
            EmbeddingBatchLimits limits) {
        this.tokenCounter = tokenCounter;
        this.limits = limits;
    }

    public List<DocumentBatch> plan(List<Document> chunks) {
        List<DocumentBatch> batches = new ArrayList<>();
        List<Document> current = new ArrayList<>();
        int currentTokens = 0;

        for (Document chunk : chunks) {
            String text = chunk.getText();
            if (text == null || text.isBlank()) {
                throw new IllegalArgumentException(
                    "Empty chunk: " + chunk.getId()
                );
            }

            int tokens = tokenCounter.countTokens(text);
            if (tokens <= 0) {
                throw new IllegalArgumentException(
                    "Invalid token count for chunk: " + chunk.getId()
                );
            }
            if (tokens > limits.maxTokensPerInput()
                    || tokens > limits.maxTokensPerBatch()) {
                throw new OversizedChunkException(chunk.getId(), tokens);
            }

            boolean inputLimitReached =
                current.size() >= limits.maxInputsPerBatch();
            boolean tokenBudgetExceeded =
                currentTokens + tokens > limits.maxTokensPerBatch();

            if (!current.isEmpty()
                    && (inputLimitReached || tokenBudgetExceeded)) {
                batches.add(new DocumentBatch(current, currentTokens));
                current = new ArrayList<>();
                currentTokens = 0;
            }

            current.add(chunk);
            currentTokens += tokens;
        }

        if (!current.isEmpty()) {
            batches.add(new DocumentBatch(current, currentTokens));
        }

        return List.copyOf(batches);
    }

    public static class OversizedChunkException extends RuntimeException {
        public OversizedChunkException(String chunkId, int tokenCount) {
            super("Chunk " + chunkId + " exceeds embedding limits: " + tokenCount);
        }
    }
}
```

Ví dụ giả định các kiểu `Document`, `TokenCounter`, `EmbeddingBatchLimits` và `DocumentBatch` nằm trong package phù hợp. Code giữ nguyên đối tượng `Document`, vì vậy metadata và ID đi cùng chunk trong suốt quá trình đóng gói. Một chunk vượt giới hạn được báo lỗi riêng để pipeline có thể chia nhỏ hoặc đưa vào hàng chờ xử lý thủ công.

Thuật toán trên đóng batch theo thứ tự đầu vào. Nó không cố sắp xếp lại chunk để lấp đầy mọi khoảng token còn trống; cách giữ thứ tự giúp log, retry và đối chiếu batch dễ hơn. Với pipeline cần tối ưu packing nâng cao, có thể dùng chiến lược khác nhưng phải giữ mapping chunk ID và không thay đổi quan hệ metadata.

## 6. Ví dụ tính batch bằng số token

Giả sử giới hạn hiệu dụng đã được cấu hình như sau:

| Tham số | Giá trị |
|---|---:|
| Token tối đa mỗi input | 4.000 |
| Tổng token tối đa mỗi batch | 6.000 |
| Số input tối đa mỗi batch | 16 |

Với danh sách chunk theo thứ tự có số token lần lượt là 1.800, 2.100, 1.700 và 1.200:

| Chunk | Token | Tổng nếu thêm vào batch hiện tại | Quyết định |
|---|---:|---:|---|
| A | 1.800 | 1.800 | Thêm vào batch 1 |
| B | 2.100 | 3.900 | Thêm vào batch 1 |
| C | 1.700 | 5.600 | Thêm vào batch 1 |
| D | 1.200 | 6.800 | Vượt 6.000; đóng batch 1 và đưa D vào batch 2 |

Kết quả:

- Batch 1 chứa A, B, C với 5.600 token.
- Batch 2 chứa D với 1.200 token.

Nếu chunk D có 4.500 token, planner phải từ chối chunk đó dù batch hiện tại đang rỗng, vì giới hạn từng input chỉ là 4.000. Ứng dụng cần chia nhỏ chunk D rồi chạy planner lại.

Ví dụ cho thấy không thể chỉ đặt `batchSize = 16` rồi coi mọi batch đều hợp lệ. Cùng một số lượng input, tổng token có thể chênh lệch rất lớn do độ dài các chunk khác nhau.

## 7. Xử lý chunk vượt giới hạn từng input

Khi một chunk vượt giới hạn token mỗi input, cần xử lý ở bước chunking. Không nên đưa nguyên chunk đó vào batch rồi chờ provider trả lỗi. Cũng không nên cắt chuỗi theo số ký tự tùy ý vì có thể cắt giữa câu, bảng hoặc cấu trúc nội dung.

Quy trình xử lý:

1. Xác định chunk ID và token count vượt giới hạn.
2. Kiểm tra splitter hiện tại và cấu hình chunk size.
3. Chia nhỏ chunk theo ranh giới tự nhiên như heading, đoạn văn, câu hoặc bảng.
4. Bảo toàn `sourceId`, `sourceVersion`, `tenantId` và metadata vị trí.
5. Sinh ID mới cho các chunk con dựa trên parent chunk, vị trí, phiên bản chunking và content hash.
6. Đếm lại token từng chunk con trước khi đưa vào batch planner.

Nếu nội dung là một khối không thể chia mà không mất ý nghĩa, có thể đưa vào trạng thái `OVERSIZED_INPUT` để xử lý riêng, tóm tắt có kiểm soát hoặc yêu cầu nguồn khác. Không âm thầm cắt bỏ phần cuối vì có thể làm mất điều kiện hoặc bằng chứng quan trọng.

Overlap giữa chunk con có thể giúp giữ ngữ cảnh ở ranh giới nhưng cũng làm tăng tổng token cần embedding. Khi điều chỉnh overlap, phải tính lại cả token từng chunk lẫn tổng token của batch; không chỉ nhìn vào số lượng chunk.

## 8. Gọi EmbeddingModel hoặc VectorStore theo batch đã lập kế hoạch

Nếu ứng dụng tự quản lý bước embedding, có thể chuyển nội dung của từng batch thành danh sách văn bản rồi gọi `EmbeddingModel`:

```java
for (DocumentBatch batch : planner.plan(chunks)) {
    List<String> texts = batch.documents().stream()
        .map(Document::getText)
        .toList();

    List<float[]> vectors = embeddingModel.embed(texts);

    // Lưu từng vector cùng Document ID và metadata tương ứng
    vectorRepository.save(batch.documents(), vectors);
}
```

`vectorRepository` là lớp lưu trữ do ứng dụng triển khai để minh họa việc ghép từng vector với đúng document. Khi tự quản lý embedding, phải bảo đảm thứ tự vector trả về tương ứng với thứ tự input hoặc dùng một cơ chế mapping ID rõ ràng trước khi lưu.

Nếu để `VectorStore` quản lý embedding và lưu trữ, có thể gọi theo từng batch:

```java
for (DocumentBatch batch : planner.plan(chunks)) {
    vectorStore.add(batch.documents());
}
```

Adapter vector store có thể có batching strategy nội bộ. Việc chia batch ở tầng ứng dụng giúp giới hạn khối lượng công việc và theo dõi tiến độ; nó không thay thế việc kiểm tra giới hạn của adapter/provider. Hãy xác nhận adapter có chia nhỏ request, giới hạn số input hoặc áp dụng token batching riêng hay không để tránh hai tầng batching cấu hình mâu thuẫn.

Không gọi `embeddingModel.embed(texts)` trước rồi tiếp tục `vectorStore.add(documents)` cho cùng nội dung nếu vector store tự tạo embedding. Làm như vậy sẽ tạo embedding lặp, tăng token sử dụng và chi phí.

## 9. Batching, concurrency và rate limit

Batch size kiểm soát lượng input trong một request; concurrency kiểm soát số request chạy đồng thời. Một batch hợp lệ vẫn có thể làm provider từ chối nếu ứng dụng gửi quá nhiều batch trong cùng thời điểm hoặc vượt quota token theo phút.

Ví dụ, nếu mỗi batch có 5.500 token và có 8 worker chạy cùng lúc, hệ thống có thể gửi một lượng token lớn trong một khoảng ngắn. Khi đó cần điều tiết cả số worker và tốc độ gửi.

Các nguyên tắc vận hành:

- Bắt đầu với concurrency thấp và batch vừa phải, đo latency, throughput và tỷ lệ lỗi trước khi tăng tải.
- Dùng executor có số worker và queue hữu hạn; không tạo một thread cho mỗi batch.
- Áp dụng rate limiter theo request/minute hoặc token/minute nếu provider có quota tương ứng.
- Theo dõi queue wait time để nhận biết batch đang chờ lâu hơn khả năng xử lý.
- Dừng nhận thêm công việc hoặc tạo backpressure khi queue đầy.
- Không tăng batch size và concurrency cùng lúc nếu chưa có số liệu để xác định tác động.

Batch nhỏ hơn thường giảm tác động khi một request thất bại và dễ retry hơn, nhưng có thể tăng overhead mạng. Batch lớn có thể tăng throughput đến một điểm nhất định, nhưng dễ chạm giới hạn tổng token, tăng thời gian xử lý và tăng lượng dữ liệu cần gửi lại khi lỗi. Cần chọn bằng đo lường thực tế.

## 10. Retry và xử lý lỗi theo nguyên nhân

Không phải mọi lỗi đều cần giảm batch. Cần phân biệt lỗi vượt giới hạn input, vượt giới hạn request, rate limit và lỗi dịch vụ:

| Loại lỗi | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Một input quá dài | Provider báo input vượt token limit | Chia nhỏ chunk đó và đếm lại |
| Tổng batch quá lớn | Request bị từ chối do tổng token hoặc payload | Giảm `maxTokensPerBatch`, chia batch nhỏ hơn và gửi lại |
| Quá nhiều input | Provider báo số input vượt mức | Giảm `maxInputsPerBatch` |
| Rate limit | HTTP 429 hoặc thông báo quota | Backoff có jitter, giảm tốc độ hoặc concurrency; không nhất thiết phải chia nhỏ chunk |
| Timeout hoặc lỗi mạng | Không nhận được response đúng hạn | Retry có giới hạn; xác định khả năng request đã được xử lý trước khi gửi lại |
| Lỗi xác thực/model | API key, quyền hoặc tên model không hợp lệ | Sửa cấu hình; không retry liên tục |
| Lỗi vector database | Embedding thành công nhưng lưu thất bại | Retry phần lưu nếu có thể, tránh tạo embedding lại khi đã giữ vector an toàn |

Khi provider trả lỗi do request quá lớn, có thể chia batch thành hai phần và thử lại. Nếu lỗi chỉ ra một input cụ thể quá dài, cần rechunk input đó thay vì chia toàn bộ batch nhiều lần. Với 429, nên dùng exponential backoff và jitter, đồng thời điều chỉnh rate limit. Retry vô hạn có thể làm tình trạng quá tải nặng hơn.

Lưu trạng thái theo batch và theo chunk ID để có thể biết phần nào đã thành công. Nếu timeout xảy ra sau khi provider đã xử lý request nhưng client không nhận được response, lần gửi lại có thể phát sinh chi phí lần nữa. Nếu bước embedding và lưu vector được tách rời, có thể lưu vector tạm theo ID trước khi ghi database để tránh gọi model lại khi chỉ thao tác lưu thất bại.

## 11. Theo dõi chi phí và hiệu năng

Token count là cơ sở để ước lượng chi phí embedding, nhưng số token tính phí và cách tính giá phụ thuộc nhà cung cấp. Theo dõi các chỉ số ở cả cấp batch và cấp document:

| Chỉ số | Mục đích |
|---|---|
| `inputTokenCount` | Token của từng chunk để phát hiện input bất thường |
| `batchTokenCount` | Tổng token gửi trong một request |
| `batchInputCount` | Số document trong một batch |
| `batchUtilization` | Tỷ lệ ngân sách batch đã sử dụng |
| `oversizedChunkCount` | Số chunk phải chia lại hoặc đưa vào xử lý riêng |
| `provider429Count` | Số lần bị rate limit |
| `embeddingLatency` | Thời gian gọi embedding |
| `queueWaitTime` | Thời gian batch chờ worker |
| `embeddingCost` | Chi phí theo model và lượng token đã xử lý |

Có thể tính mức sử dụng token của batch:

\[
 U_b = \frac{\text{batchTokenCount}}{B_b} \times 100\%
\]

Nếu mức sử dụng quá thấp kéo dài, có thể batch đang bị chia quá nhỏ. Nếu thường xuyên sát 100% và có lỗi giới hạn, cần tăng khoảng dự phòng hoặc giảm ngân sách batch. Tuy nhiên, không nên tối ưu utilization bằng cách gộp các chunk làm mất ranh giới ngữ nghĩa.

Không ghi nội dung tài liệu hoặc vector đầy đủ vào log chỉ để đo token. Ghi chunk ID, source ID, token count, batch ID, model, thời gian và trạng thái là đủ cho phần lớn nhu cầu vận hành.

## 12. Kiểm thử giới hạn token và batch planner

Batch planner nên được kiểm thử độc lập bằng `TokenCounter` giả lập để xác nhận các trường hợp biên:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Một input đúng bằng giới hạn mỗi input | Được chấp nhận nếu không vượt ngân sách hiệu dụng |
| Một input lớn hơn giới hạn mỗi input | Báo oversized và không tạo batch chứa input đó |
| Tổng token vừa đúng giới hạn batch | Được chấp nhận |
| Thêm một input làm tổng token vượt giới hạn | Đóng batch hiện tại và mở batch mới |
| Số input vừa đúng giới hạn | Được chấp nhận |
| Thêm input vượt giới hạn số lượng | Đóng batch hiện tại và mở batch mới |
| Một chunk rỗng | Bị chặn trước khi gọi embedding |
| Danh sách đầu vào rỗng | Trả danh sách batch rỗng |
| Chạy lại cùng dữ liệu | Thứ tự chunk và mapping ID được bảo toàn |

Ví dụ kiểm tra logic bằng dữ liệu giả định:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

TokenCounter counter = text -> Integer.parseInt(text);
EmbeddingBatchLimits limits = new EmbeddingBatchLimits(4_000, 6_000, 3);
EmbeddingBatchPlanner planner = new EmbeddingBatchPlanner(counter, limits);

List<Document> chunks = List.of(
    new Document("1800", Map.of("sourceId", "source-a")),
    new Document("2100", Map.of("sourceId", "source-a")),
    new Document("1700", Map.of("sourceId", "source-a")),
    new Document("1200", Map.of("sourceId", "source-a"))
);

List<DocumentBatch> batches = planner.plan(chunks);
// Kỳ vọng: batch 1 có 3 input / 5.600 tokens; batch 2 có 1 input / 1.200 tokens.
```

`TokenCounter` trong ví dụ kiểm thử đọc số token giả từ nội dung để kiểm tra thuật toán đóng gói. Không dùng cách đếm này trong production. Test thực tế nên bổ sung tokenizer tương thích model và một số văn bản tiếng Việt, tiếng Anh, mã nguồn, bảng và JSON đại diện.

## 13. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chunk gửi riêng thành công nhưng batch thất bại | Tổng token của batch vượt giới hạn | Đóng gói theo tổng token, không chỉ số input |
| Batch có ít token nhưng bị từ chối | Một input quá dài hoặc số input quá nhiều | Kiểm tra từng input và số lượng input riêng biệt |
| Lỗi xuất hiện thất thường | Token count ước lượng sai hoặc nội dung được biến đổi sau khi đếm | Đếm sau bước chuẩn hóa và dùng tokenizer tương thích |
| Chi phí tăng khi retry | Gửi lại batch đã được provider xử lý nhưng client timeout | Theo dõi batch ID, trạng thái và kết quả embedding đã nhận |
| Nhiều lỗi 429 | Concurrency hoặc tốc độ gửi vượt quota | Rate limit, backoff và giới hạn worker |
| Throughput thấp | Batch quá nhỏ hoặc worker không đủ | Đo latency và tăng từng tham số có kiểm soát |
| Một tài liệu lớn liên tục thất bại | Chunk size vượt giới hạn từng input | Chia nhỏ theo cấu trúc và đếm lại từng chunk |
| Metadata bị lệch sau batching | Tách riêng danh sách text và danh sách Document không giữ mapping | Giữ nguyên thứ tự hoặc ghép vector bằng chunk ID rõ ràng |

## 14. Ghi nhớ

- Giới hạn token mỗi input khác với tổng token của cả batch và số input mỗi request.
- Chunk size quyết định độ dài một `Document`; batch size quyết định số input được gửi cùng đợt.
- Đếm token bằng tokenizer phù hợp với embedding model và sau khi nội dung đã chuẩn hóa.
- Đóng gói batch theo cả tổng token lẫn số input, có khoảng dự phòng cho sai số và thay đổi provider.
- Nếu một chunk quá dài, chia nhỏ chunk đó và bảo toàn metadata nguồn; không cắt bỏ nội dung tùy tiện.
- Concurrency và rate limit cần được kiểm soát riêng với batch size.
- Retry theo nguyên nhân lỗi, lưu trạng thái theo batch/chunk ID và tránh tạo embedding lặp không cần thiết.
- Theo dõi token từng input, tổng token batch, latency, lỗi provider và chi phí để điều chỉnh cấu hình.

Khi cân bằng được giới hạn từng tài liệu với ngân sách token của cả lô, pipeline Spring AI có thể nạp dữ liệu ổn định hơn, tận dụng tốt request embedding và kiểm soát chi phí mà vẫn giữ nguyên ranh giới cũng như metadata của từng chunk.
