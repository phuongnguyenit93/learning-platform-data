# Phân biệt chia tài liệu thành đoạn với gom tài liệu thành lô

Trong pipeline ingestion, **chunking** và **batching** đều có thể tạo ra nhiều phần tử từ một tập dữ liệu, nhưng chúng giải quyết hai vấn đề khác nhau. Chunking chia một tài liệu thành các đoạn nội dung nhỏ có ý nghĩa để embedding và truy xuất chính xác. Batching gom nhiều phần tử đã chuẩn bị thành một lô để xử lý cùng lúc, giảm overhead và tận dụng tài nguyên tốt hơn.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần thiết kế hai thao tác này độc lập rồi phối hợp chúng trong luồng nạp dữ liệu. Kích thước chunk quyết định nội dung nào được biểu diễn trong một vector; kích thước batch quyết định bao nhiêu phần tử được gửi hoặc ghi trong một lượt xử lý. Một chunk có thể nằm trong batch cùng nhiều chunk khác, và batch có thể chứa chunk từ nhiều tài liệu nguồn.

## 1. Chunking là chia nội dung theo ý nghĩa và giới hạn model

Chunking là quá trình tách một tài liệu dài thành nhiều đoạn nhỏ hơn. Mỗi đoạn thường trở thành một `Document` hoặc một đơn vị văn bản được embedding riêng. Mục tiêu là giữ đủ ngữ cảnh để vector đại diện đúng một ý, đồng thời bảo đảm đoạn nằm trong giới hạn token của embedding model.

Ví dụ, một tài liệu hướng dẫn PostgreSQL có 20 mục. Thay vì tạo một embedding cho toàn bộ tài liệu, pipeline có thể tạo các chunk theo từng mục hoặc nhóm đoạn liên quan:

```text
Tài liệu nguồn: database-guide.md
  ├── Chunk 1: Tổng quan PostgreSQL
  ├── Chunk 2: Cài đặt extension PGvector
  ├── Chunk 3: Khai báo cột vector
  ├── Chunk 4: Tạo chỉ mục HNSW
  └── Chunk 5: Truy vấn láng giềng gần nhất
```

Mỗi chunk nên có nội dung đủ độc lập để hiểu khi được truy xuất riêng. Có thể gắn `sourceId`, `headingPath`, `page`, `chunkIndex` và `sourceRevision` để truy ngược nguồn. Nếu chunk quá lớn, model có thể từ chối hoặc truncate đầu vào; nếu quá nhỏ, ngữ cảnh bị vỡ và kết quả tìm kiếm có thể thiếu thông tin cần thiết.

Chunking thường được thực hiện sau khi trích xuất và chuẩn hóa nội dung, trước khi tạo embedding. Nó là quyết định về cấu trúc dữ liệu tìm kiếm và ảnh hưởng trực tiếp đến chất lượng retrieval.

## 2. Batching là gom nhiều phần tử để xử lý cùng lượt

Batching là quá trình gom nhiều phần tử đã sẵn sàng thành một nhóm, sau đó gửi nhóm đó đến một thao tác xử lý. Trong ingestion, có thể batching ở nhiều giai đoạn:

- Đọc hoặc trích xuất nhiều file nguồn trong một lượt.
- Gửi nhiều chuỗi/chunk vào một request embedding.
- Ghi nhiều `Document` vào vector store trong một lần gọi.
- Đọc nhiều event từ outbox hoặc queue để xử lý cùng một worker cycle.

Ví dụ, sau khi chunking 5 tài liệu, pipeline có 50 chunk. Có thể gom 10 chunk vào một batch để gửi đến `VectorStore`:

```text
50 chunks sau chunking
  ├── Batch 1: Chunk  1 - 10
  ├── Batch 2: Chunk 11 - 20
  ├── Batch 3: Chunk 21 - 30
  ├── Batch 4: Chunk 31 - 40
  └── Batch 5: Chunk 41 - 50
```

Batch là nhóm xử lý tạm thời. Việc một chunk thuộc batch số 1 hay batch số 4 không làm thay đổi nội dung, ranh giới ngữ nghĩa hoặc định danh của chunk đó. Batching chủ yếu ảnh hưởng đến throughput, độ trễ, bộ nhớ, giới hạn request và cách phục hồi khi một lượt xử lý thất bại.

## 3. So sánh trực tiếp chunking và batching

| Tiêu chí | Chunking (chia đoạn) | Batching (gom lô) |
|---|---|---|
| Mục tiêu | Tạo đơn vị nội dung phù hợp để embedding và retrieval. | Tăng hiệu quả xử lý nhiều phần tử trong một lượt. |
| Đầu vào | Một tài liệu hoặc một đơn vị nội dung dài. | Nhiều tài liệu, chunk hoặc event đã sẵn sàng. |
| Đầu ra | Nhiều chunk có ranh giới và metadata. | Một nhóm phần tử được xử lý cùng nhau. |
| Đơn vị điều chỉnh | Token, câu, đoạn, cấu trúc hoặc đơn vị ngữ nghĩa. | Số phần tử, tổng token, kích thước payload, thời gian hoặc tài nguyên. |
| Ảnh hưởng chính | Chất lượng embedding và độ chính xác truy xuất. | Throughput, latency, chi phí request và bộ nhớ. |
| Có làm đổi nội dung? | Có, vì nội dung được phân đoạn và có thể thêm context/metadata. | Không; chỉ gom các phần tử hiện có thành nhóm xử lý. |
| Phụ thuộc model? | Có, vì cần tuân thủ giới hạn token và đặc tính embedding model. | Có thể có, do provider giới hạn số input hoặc tổng token mỗi request. |
| Quan hệ lưu trữ | Chunk thường là đơn vị được lưu vào vector store. | Batch thường không phải đơn vị dữ liệu lâu dài. |

Hai khái niệm này không thay thế nhau. Chunking giải quyết “mỗi vector đại diện cho phần nội dung nào”; batching giải quyết “xử lý bao nhiêu phần tử trong một lượt”.

## 4. Vì sao cần cả hai trong một pipeline?

Giả sử hệ thống nhận 100 tài liệu, mỗi tài liệu trung bình 8.000 token. Embedding model chỉ nhận tối đa 512 token cho một input. Nếu gửi nguyên tài liệu, request có thể thất bại hoặc nội dung bị cắt. Vì vậy, pipeline cần chunking để chia mỗi tài liệu thành các đoạn nhỏ phù hợp.

Sau khi chunking, giả sử tạo được 2.000 chunk, mỗi chunk khoảng 350 token. Gọi provider 2.000 lần riêng lẻ có thể làm tăng overhead mạng và chi phí request. Pipeline có thể gom 16 chunk vào một batch embedding, nếu provider cho phép, rồi tiếp tục gom nhiều `Document` để ghi vector store.

```mermaid
flowchart TD
    A["100 tài liệu nguồn"] --> B["Trích xuất và chuẩn hóa"]
    B --> C["Chunking từng tài liệu"]
    C --> D["2.000 chunk"]
    D --> E["Chia batch theo giới hạn request"]
    E --> F["EmbeddingModel / provider"]
    F --> G["VectorStore ghi theo batch"]
    G --> H["Các chunk có thể truy xuất"]
```

Pipeline thực tế có thể batching ở cả bước embedding và bước ghi database. Nếu dùng `VectorStore.add(List<Document>)`, vector store thường gọi embedding model đã cấu hình và thực hiện việc lưu theo cách triển khai của backend. Khi đó, ứng dụng có thể chia danh sách chunk thành các lô `Document` rồi gọi `add` từng lô.

## 5. Ví dụ: chunking một tài liệu trước khi batching

Giả sử ứng dụng nhận một `Document` đại diện cho một tài liệu nguồn. Thành phần `DocumentChunker` là logic của ứng dụng hoặc splitter được cấu hình để chia nội dung theo cấu trúc và giới hạn token.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class IngestionService {

    private final DocumentChunker documentChunker;
    private final VectorStore vectorStore;

    public IngestionService(
            DocumentChunker documentChunker,
            VectorStore vectorStore) {
        this.documentChunker = documentChunker;
        this.vectorStore = vectorStore;
    }

    public void ingest(Document sourceDocument) {
        // Bước 1: chia một tài liệu thành các chunk có ý nghĩa.
        List<Document> chunks = documentChunker.split(sourceDocument);

        // Bước 2: gom các chunk thành batch để ghi.
        int batchSize = 16;
        for (int start = 0; start < chunks.size(); start += batchSize) {
            int end = Math.min(start + batchSize, chunks.size());
            List<Document> batch = chunks.subList(start, end);

            vectorStore.add(batch);
        }
    }
}
```

`DocumentChunker` trong ví dụ là interface do ứng dụng định nghĩa; `batchSize = 16` chỉ là giá trị minh họa. Trong thực tế, cần đặt giới hạn batch dựa trên số chunk, token count tổng, giới hạn provider, payload và tài nguyên database. `VectorStore.add` thường chịu trách nhiệm tạo embedding và lưu các document theo cấu hình của backend. Không cần gọi `EmbeddingModel.embed` trước nếu ứng dụng không cần giữ vector riêng.

Điểm quan trọng là chunking hoàn tất trước khi gom batch. Batch chứa các chunk đã được xác định ranh giới và metadata; nó không chia lại nội dung của chunk.

## 6. Ví dụ batching nhiều chuỗi cho EmbeddingModel

Nếu ứng dụng gọi `EmbeddingModel` trực tiếp, có thể truyền danh sách chuỗi bằng `embed(List<String>)`:

```java
import java.util.List;

public List<float[]> embedBatch(List<Document> documents) {
    List<String> texts = documents.stream()
        .map(Document::getText)
        .toList();

    return embeddingModel.embed(texts);
}
```

Kết quả là danh sách vector tương ứng với danh sách văn bản đầu vào theo thứ tự. Ứng dụng phải giữ ánh xạ giữa input, vector, ID chunk và metadata. Nếu tự tạo embedding rồi muốn lưu vector, cách lưu cụ thể phụ thuộc API/backend hỗ trợ; đừng gọi `embeddingModel.embed` rồi tiếp tục gọi `vectorStore.add(documents)` nếu `add` lại tạo embedding, vì như vậy cùng nội dung có thể bị embed hai lần.

Batch embedding giúp giảm số lần gọi và tận dụng khả năng xử lý nhiều input của provider. Tuy nhiên, không có nghĩa provider nhận số input không giới hạn. Cần xét cả số input tối đa và tổng token trong một request.

## 7. Kích thước chunk và kích thước batch là hai tham số riêng

Đây là điểm dễ nhầm nhất khi cấu hình ingestion. Kích thước chunk thường được đo bằng token hoặc cấu trúc nội dung. Kích thước batch thường được đo bằng số document/chunk, tổng token, byte payload hoặc giới hạn tài nguyên.

| Tham số | Ví dụ | Câu hỏi cần trả lời |
|---|---:|---|
| `chunkSize` | 400 token | Một chunk có bao nhiêu token để embedding model xử lý? |
| `chunkOverlap` | 40 token | Có bao nhiêu token được lặp giữa hai chunk liên tiếp? |
| `batchSize` | 16 chunk | Một lần gọi embedding hoặc vector store chứa bao nhiêu chunk? |
| `maxBatchTokens` | 6.000 token | Tổng token của các input trong một request có vượt giới hạn không? |
| `maxPayloadBytes` | 1 MB | Payload request có vượt giới hạn mạng/provider không? |
| `maxConcurrency` | 4 batch | Có bao nhiêu batch được xử lý đồng thời? |

Các con số trong bảng là ví dụ để minh họa cách tách tham số. Hãy lấy giới hạn thật từ model/provider/backend đang sử dụng và đo trên dữ liệu thực tế.

Ví dụ: một batch có 16 chunk, mỗi chunk trung bình 400 token, tương đương khoảng 6.400 token đầu vào, chưa tính token đặc biệt hoặc overhead theo cách tính của provider. Nếu provider giới hạn tổng request thấp hơn mức này, batch cần giảm dù từng chunk riêng lẻ vẫn hợp lệ.

Ngược lại, nếu chunk size tăng từ 400 lên 800 token, bạn có thể phải giảm số chunk trong mỗi batch để giữ tổng token dưới giới hạn. Điều chỉnh batch không có nghĩa cần chia nhỏ nội dung hơn; điều chỉnh chunk không có nghĩa bắt buộc phải thay đổi cách ghi database trong mọi trường hợp.

## 8. Các loại giới hạn batch cần kiểm tra

Một batch có thể hợp lệ ở một tầng nhưng thất bại ở tầng khác. Pipeline nên kiểm tra riêng các giới hạn sau:

| Tầng | Giới hạn thường gặp | Cách xử lý |
|---|---|---|
| Embedding model | Token tối đa cho một input. | Chunking và kiểm tra token count từng chunk. |
| Embedding provider | Số input tối đa, tổng token, payload hoặc request rate. | Chia batch theo nhiều điều kiện, retry có backoff. |
| Spring AI abstraction | API nhận danh sách input; implementation có thể áp dụng batching nội bộ. | Đọc giới hạn provider và hành vi implementation đang dùng. |
| VectorStore backend | Số bản ghi mỗi lần insert, kích thước statement hoặc transaction. | Chia lô ghi phù hợp với backend. |
| Database | Giới hạn bind parameter, statement, transaction và connection pool. | Giảm số bản ghi mỗi transaction, điều tiết concurrency. |
| Worker/runtime | Heap, native memory, queue capacity và thời gian xử lý. | Giới hạn batch và số batch đồng thời. |

Không chỉ giới hạn batch theo số lượng phần tử. Mười sáu chunk rất ngắn và mười sáu chunk gần giới hạn token có thể có chi phí hoàn toàn khác nhau. Với provider có giới hạn tổng token, nên theo dõi token count của từng input và tổng token trước khi gửi.

## 9. Chia batch theo nhiều điều kiện

Một chiến lược an toàn là chỉ thêm phần tử vào batch khi thỏa đồng thời giới hạn số phần tử và tổng token. Ví dụ dưới đây minh họa cách gom các `Document` theo token count đã được tính trước.

```java
import java.util.ArrayList;
import java.util.List;

public List<List<Document>> createBatches(
        List<Document> chunks,
        int maxItems,
        int maxTokens,
        TokenCounter tokenCounter) {

    if (maxItems <= 0 || maxTokens <= 0) {
        throw new IllegalArgumentException("Batch limits must be positive");
    }

    List<List<Document>> batches = new ArrayList<>();
    List<Document> current = new ArrayList<>();
    int currentTokens = 0;

    for (Document chunk : chunks) {
        int chunkTokens = tokenCounter.count(chunk.getText());

        if (chunkTokens > maxTokens) {
            throw new IllegalArgumentException(
                "A chunk exceeds the maximum batch token budget"
            );
        }

        boolean itemLimitReached = current.size() >= maxItems;
        boolean tokenLimitReached = currentTokens + chunkTokens > maxTokens;

        if (!current.isEmpty() && (itemLimitReached || tokenLimitReached)) {
            batches.add(List.copyOf(current));
            current.clear();
            currentTokens = 0;
        }

        current.add(chunk);
        currentTokens += chunkTokens;
    }

    if (!current.isEmpty()) {
        batches.add(List.copyOf(current));
    }

    return batches;
}
```

`TokenCounter` là abstraction minh họa; implementation phải dùng tokenizer tương ứng với embedding model hoặc quy tắc token counting được provider công bố. Nếu provider tính tổng token theo cách khác, cần tính thêm khoảng dự phòng. Ví dụ trên không xử lý giới hạn byte payload hoặc concurrency; các giới hạn đó cần được áp dụng ở tầng điều phối request.

Với nội dung rất dài, chunker vẫn phải bảo đảm mỗi chunk không vượt giới hạn input riêng của model. `maxTokens` trong hàm là ngân sách tổng của batch, không thay thế giới hạn cho từng input.

## 10. Metadata và thứ tự khi gom batch

Batch có thể chứa chunk từ nhiều tài liệu nguồn. Điều này giúp tận dụng request và worker tốt hơn, nhưng yêu cầu mỗi chunk tự mang metadata đủ để xác định nguồn.

Ví dụ một batch:

```text
Batch 12
  ├── article-42:v7:chunk-001
  │     sourceId=article-42, chunkIndex=1
  ├── article-42:v7:chunk-002
  │     sourceId=article-42, chunkIndex=2
  ├── handbook-08:v3:chunk-001
  │     sourceId=handbook-08, chunkIndex=1
  └── faq-19:v2:chunk-004
        sourceId=faq-19, chunkIndex=4
```

Không nên phụ thuộc vào vị trí phần tử trong batch để suy ra tài liệu nguồn. Batch có thể được retry, chia nhỏ, ghép lại hoặc xử lý song song. Hãy lưu `sourceId`, `sourceRevision`, `chunkId`, `chunkIndex` và các metadata cần thiết trong từng `Document`.

Một batch không nhất thiết giữ các chunk liền kề của cùng tài liệu. Nếu một nghiệp vụ yêu cầu xử lý tất cả chunk của một tài liệu cùng nhau, có thể gom theo `sourceId`; nếu ưu tiên throughput embedding, có thể gom chunk từ nhiều tài liệu. Dù chọn cách nào, không được để metadata bị tách khỏi chunk.

## 11. Xử lý lỗi và retry theo batch

Batching làm giảm số request, nhưng cũng thay đổi phạm vi ảnh hưởng khi một request thất bại. Nếu batch gồm 20 chunk và provider trả lỗi cho toàn request, cả 20 chunk có thể chưa được xử lý. Một số API có thể trả kết quả từng input hoặc chỉ báo lỗi ở cấp request; hành vi phụ thuộc provider.

Pipeline cần xác định:

- Lỗi nào có thể retry: timeout, lỗi mạng tạm thời, rate limit hoặc lỗi dịch vụ.
- Lỗi nào cần đưa vào dead-letter hoặc đánh dấu dữ liệu không hợp lệ: input vượt giới hạn, nội dung rỗng hoặc định dạng không hỗ trợ.
- Retry toàn batch hay chỉ các phần tử thất bại, dựa trên semantics của API.
- Cách tránh ghi trùng nếu batch đã được xử lý nhưng worker mất phản hồi.
- Cách ghi nhận trạng thái theo `chunkId` hoặc `batchId` để tiếp tục sau khi worker khởi động lại.

Với vector store, không giả định `add(List<Document>)` luôn có tính nguyên tử cho cả danh sách. Backend có thể ghi theo batch nội bộ, transaction hoặc cơ chế riêng. Nếu request thất bại giữa chừng, cần dựa vào ID ổn định, upsert semantics nếu được hỗ trợ và bước reconciliation để xác định phần nào đã tồn tại.

Ví dụ chiến lược retry:

1. Tạo batch từ các chunk chưa được đánh dấu hoàn tất.
2. Gửi request và ghi nhận kết quả theo từng chunk nếu API cung cấp.
3. Đánh dấu thành công các chunk đã xác nhận.
4. Với lỗi tạm thời, retry theo exponential backoff và jitter, có giới hạn số lần.
5. Với lỗi vĩnh viễn, lưu nguyên nhân và đưa chunk vào luồng xử lý lỗi.
6. Khi worker chạy lại, chỉ lấy chunk chưa hoàn tất hoặc cần đối soát.

Chunk ID ổn định theo `sourceId`, revision và vị trí hoặc content hash giúp thao tác ghi có thể lặp lại an toàn hơn. Tránh sinh UUID mới mỗi lần retry nếu backend sẽ coi đó là một bản ghi mới.

## 12. Concurrency và backpressure

Tăng số batch xử lý đồng thời có thể cải thiện throughput cho đến khi một tài nguyên trở thành nút thắt. Nếu vượt quá giới hạn provider, connection pool hoặc bộ nhớ, độ trễ và số lần retry có thể tăng mạnh.

Phân biệt hai tham số:

- `batchSize`: số phần tử hoặc lượng token trong một batch.
- `maxConcurrency`: số batch được xử lý đồng thời.

Ví dụ, batch size 16 và concurrency 4 có thể tạo tối đa 64 chunk đang được xử lý ở cùng thời điểm, chưa tính buffer và request đang chờ. Tăng cả hai cùng lúc làm lượng bộ nhớ và tải tăng nhanh.

Hãy áp dụng backpressure khi queue tăng hoặc provider trả rate limit. Worker nên giới hạn số batch đang chạy, dùng timeout hợp lý và không tải toàn bộ tài liệu vào heap nếu nguồn dữ liệu lớn. Có thể dùng phân trang, streaming hoặc queue để nạp theo từng phần.

## 13. Đo hiệu năng và chọn cấu hình

Không có batch size hoặc chunk size tối ưu chung. Cần đo riêng tác động của từng tham số và sau đó đo tổ hợp.

| Chỉ số | Đo ở đâu? | Mục đích |
|---|---|---|
| Chunk count per source | Sau chunking | Biết số vector cần tạo cho mỗi tài liệu. |
| Token count p50/p95/max | Trước embedding | Phát hiện chunk quá dài hoặc phân bố bất thường. |
| Embedding latency per batch | Provider/model | Đánh giá overhead và thời gian xử lý batch. |
| Tokens per second | Embedding stage | Đo throughput xử lý token. |
| Insert latency per batch | Vector store/database | Đánh giá chi phí ghi. |
| Retry/rate-limit rate | Provider và worker | Phát hiện batch hoặc concurrency vượt khả năng. |
| Queue lag | Ingestion worker | Đo thời gian từ lúc nhận tài liệu đến khi index xong. |
| Memory/RSS | Worker/JVM | Phát hiện batch và concurrency gây áp lực bộ nhớ. |
| Retrieval quality | Sau indexing | Kiểm tra chunking có giữ chất lượng tìm kiếm. |

Quy trình thử nghiệm:

1. Cố định tập tài liệu, model, tokenizer và cấu hình vector store.
2. Chọn một cấu hình chunk size/overlap để làm baseline.
3. Thử một số batch size khác nhau trong giới hạn provider.
4. Đo throughput, latency p50/p95, token count, retry, RSS và chi phí.
5. Giữ batch size tốt nhất tạm thời, rồi thử thay chunk size và overlap.
6. Đánh giá Recall@K hoặc Precision@K để bảo đảm thay đổi chunk không làm retrieval kém đi.
7. Tăng concurrency từ từ và theo dõi rate limit, queue lag cùng bộ nhớ.

Đừng tối ưu throughput bằng cách tăng chunk size nếu việc đó làm mất khả năng truy xuất chính xác từng đoạn. Cũng đừng tăng batch vô hạn chỉ để giảm số request; batch lớn có thể làm retry tốn kém hơn và tăng thời gian chờ của phần tử đầu tiên trong batch.

## 14. Các lỗi thường gặp

- **Dùng batching thay cho chunking:** gửi một tài liệu dài vào batch không làm nó ngắn hơn. Phải chia tài liệu trước khi gom lô.
- **Dùng chunk size làm batch size:** một tham số kiểm soát nội dung, tham số kia kiểm soát lượng công việc. Đặt và đo riêng.
- **Chỉ giới hạn số phần tử:** batch có thể vượt tổng token hoặc payload dù số chunk nhỏ. Kiểm tra số input, token tổng và byte request.
- **Chunk quá nhỏ để vừa batch:** làm mất ngữ cảnh và tăng số vector. Chọn chunk theo nội dung và giới hạn model trước.
- **Gom batch nhưng mất metadata:** không biết chunk thuộc tài liệu nào sau khi xử lý song song. Mỗi chunk phải mang ID và metadata nguồn.
- **Giả định batch luôn atomic:** một số backend có thể xử lý một phần trước khi lỗi. Dùng ID ổn định, trạng thái xử lý và reconciliation.
- **Retry cả batch không kiểm soát:** có thể embed hoặc ghi lại những phần đã thành công. Theo dõi kết quả theo chunk nếu API hỗ trợ.
- **Tăng concurrency quá nhanh:** vượt rate limit, connection pool hoặc RAM. Dùng giới hạn đồng thời và backpressure.
- **Đo throughput mà bỏ qua retrieval quality:** batch nhanh không bảo đảm chunking tốt. Đánh giá retrieval trên bộ truy vấn có nhãn.
- **Không phân biệt batch ở từng tầng:** embedding provider và database có giới hạn khác nhau. Thiết kế batch size riêng cho từng stage.

## 15. Checklist thiết kế ingestion

- [ ] Giải thích được chunking và batching giải quyết hai vấn đề khác nhau.
- [ ] Chia tài liệu theo cấu trúc/ngữ nghĩa và giới hạn token trước khi tạo batch.
- [ ] Giữ metadata nguồn trên từng chunk, không phụ thuộc vị trí trong batch.
- [ ] Đặt chunk size và overlap theo embedding model và chất lượng retrieval.
- [ ] Đặt batch size theo số input, tổng token và payload của provider.
- [ ] Đặt batch ghi vector store theo giới hạn backend/database.
- [ ] Kiểm soát concurrency, timeout, retry và backpressure.
- [ ] Xử lý được batch thất bại một phần hoặc kết quả không rõ sau timeout.
- [ ] Dùng chunk ID ổn định để hỗ trợ retry và indexing idempotent.
- [ ] Đo throughput, latency, RSS, retry, queue lag và chi phí.
- [ ] Đánh giá Recall@K/Precision@K sau khi thay đổi chunking.

Chunking quyết định chất lượng và ranh giới của dữ liệu được embedding; batching quyết định hiệu quả đưa các phần tử đó qua từng công đoạn. Khi cấu hình riêng từng bước và đo bằng workload thật, pipeline có thể giữ ngữ cảnh tốt, tuân thủ giới hạn provider và xử lý ingestion với throughput ổn định.
