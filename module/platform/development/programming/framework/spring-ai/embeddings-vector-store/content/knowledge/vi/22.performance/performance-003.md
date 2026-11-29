# Điều chỉnh kích thước lô theo token, số tài liệu và dung lượng yêu cầu

Khi ingest tài liệu vào Spring AI `VectorStore`, mỗi document hoặc chunk cần được chuyển thành embedding trước khi lưu. Gửi từng document một làm tăng overhead của ứng dụng và provider; gom quá nhiều document vào một lần gọi lại có thể vượt giới hạn token, số input, kích thước payload hoặc thời gian xử lý. Vì vậy, batch size cần được quyết định dựa trên nhiều giới hạn cùng lúc: số document, tổng token, kích thước request và khả năng xử lý của embedding provider cùng vector database.

Một batch tốt giúp tăng throughput và giảm overhead mà vẫn giữ được latency, mức dùng bộ nhớ và khả năng retry trong giới hạn. Không có một con số batch size phù hợp cho mọi model hoặc mọi loại tài liệu. Cần đo trên dữ liệu thật, tôn trọng giới hạn provider, đồng thời tính đến việc `VectorStore` có thể tự chia batch bên trong.

## 1. Batch nằm ở đâu trong ingestion pipeline?

Trong luồng Spring AI thông thường, ứng dụng chuẩn bị các `Document`, chia tài liệu thành chunk rồi gọi `VectorStore.add(...)`. Vector store sử dụng `EmbeddingModel` để tạo vector và ghi document cùng metadata vào backend.

```mermaid
flowchart TD
    A["Nguồn tài liệu"] --> B["Parse và chuẩn hóa"]
    B --> C["Chunking"]
    C --> D["Document list"]
    D --> E["Batch planner"]
    E --> F["Batch theo token + số document + payload"]
    F --> G["VectorStore.add(batch)"]
    G --> H["EmbeddingModel"]
    H --> I["Embedding provider"]
    G --> J["Vector database"]
    I --> G
```

Batch ở tầng ứng dụng có thể gom nhiều `Document` trong một lần gọi `VectorStore.add`. Tuy nhiên, một lần gọi `add` không nhất thiết tương ứng với đúng một HTTP request tới embedding provider. Adapter có thể chia nhỏ danh sách, gọi embedding model theo batch riêng hoặc ghi dữ liệu theo nhiều lệnh database. Cần phân biệt batch của ingestion service với batch thực tế mà provider và database nhận được.

## 2. Vì sao không nên chỉ dựa vào số document?

Hai batch có cùng số document có thể có khối lượng rất khác nhau. Ví dụ, 32 chunk ngắn, mỗi chunk 100 token, chỉ chứa khoảng 3.200 token; 32 chunk dài, mỗi chunk 2.000 token, chứa khoảng 64.000 token. Nếu chỉ giới hạn `maxDocuments=32`, batch thứ hai có thể vượt giới hạn token của provider.

Ngược lại, chỉ giới hạn tổng token cũng chưa đủ. Provider có thể giới hạn số input trong một request; HTTP client hoặc gateway có thể giới hạn payload bytes; vector database có thể giới hạn số bản ghi trong một lần insert.

Do đó, batch planner nên áp dụng đồng thời nhiều ngưỡng:

- Số document tối đa trong một batch.
- Tổng token ước lượng tối đa của batch.
- Token tối đa của từng document/input.
- Kích thước payload tối đa theo bytes nếu có giới hạn.
- Thời gian xử lý mục tiêu hoặc deadline của worker.
- Giới hạn riêng của vector store/database khi ghi.

Batch phải thỏa tất cả giới hạn áp dụng. Nếu một document riêng lẻ đã vượt giới hạn input, cần xử lý document đó riêng, chia chunk nhỏ hơn hoặc đưa vào dead-letter/error queue; không thể giải quyết bằng cách giảm số document trong batch.

## 3. Ba giới hạn cốt lõi

### 3.1. Giới hạn số document

`maxDocumentsPerBatch` giới hạn số `Document` được gửi trong một lần xử lý. Giới hạn này giúp kiểm soát overhead, số bản ghi database và lượng object nằm trong bộ nhớ.

Ví dụ, nếu đặt tối đa 64 document, batch sẽ được đóng khi đạt 64 document dù tổng token còn thấp. Giới hạn số lượng đặc biệt hữu ích khi document có độ dài rất khác nhau hoặc backend có giới hạn số record trong một thao tác ghi.

### 3.2. Giới hạn token

`maxTokensPerBatch` giới hạn tổng token của các nội dung được gửi tới embedding model trong một batch. Đây thường là giới hạn quan trọng nhất khi provider tính quota hoặc chi phí theo token.

Phải sử dụng tokenizer phù hợp với model/provider nếu cần đếm chính xác. Đếm theo số ký tự, số từ hoặc chia đều theo độ dài chuỗi chỉ là ước lượng thô, đặc biệt với tiếng Việt, code, URL, bảng và văn bản đa ngôn ngữ.

Ngoài tổng token batch, cần có `maxTokensPerInput` để bảo đảm từng document không vượt giới hạn input riêng của model.

### 3.3. Giới hạn payload và thời gian

Payload HTTP bao gồm JSON, metadata, ID và phần text; số byte không tỷ lệ hoàn toàn với token. Văn bản Unicode, metadata dài hoặc nhiều field có thể làm request lớn dù token count không cao.

Thời gian xử lý cũng cần được giới hạn. Batch quá lớn có thể mất nhiều thời gian để embedding và ghi database; nếu một thao tác thất bại, toàn batch phải retry hoặc phân tích lại. Batch nhỏ hơn giúp giảm phạm vi lỗi nhưng tăng số request và overhead.

## 4. Tính token budget thực tế

Giả sử provider giới hạn tổng token mỗi request ở mức `T`, ứng dụng nên dành một phần headroom thay vì luôn dùng sát giới hạn. Có thể định nghĩa:

\[
T_{usable} = T_{provider} \times safetyFactor
\]

Trong đó `safetyFactor` nhỏ hơn 1, ví dụ 0,8 hoặc 0,9 tùy độ chính xác của bộ đếm token và mức biến động payload. Phần dự phòng giúp tránh trường hợp tokenizer phía ứng dụng khác tokenizer phía provider hoặc có thêm nội dung được adapter thêm vào request.

Ví dụ minh họa: nếu giới hạn được xác nhận là 100.000 token và safety factor là 0,85 thì budget ứng dụng là 85.000 token. Con số này chỉ có ý nghĩa khi giới hạn provider đã được xác minh cho đúng model và endpoint.

Không cộng token của metadata vào embedding input nếu metadata không được gửi tới model. Ngược lại, nếu pipeline ghép tiêu đề, section path hoặc prefix vào text trước khi embed, phải tính cả phần đó.

## 5. Chọn batch size theo nhiều ngưỡng

Một batch planner có thể áp dụng điều kiện đóng batch như sau:

```text
close batch when any condition is true:
  documentCount >= maxDocumentsPerBatch
  totalTokens + nextDocumentTokens > maxTokensPerBatch
  estimatedPayloadBytes + nextPayloadBytes > maxPayloadBytes
```

Khi thêm một document mới làm vượt budget, đóng batch hiện tại và bắt đầu batch tiếp theo bằng document đó. Nếu chính document mới vượt `maxTokensPerInput` hoặc `maxPayloadBytes`, đưa nó sang nhánh xử lý riêng.

Ví dụ cấu hình ban đầu:

| Tham số | Giá trị thử nghiệm | Mục đích |
|---|---:|---|
| `maxDocumentsPerBatch` | 32 | Giới hạn số document |
| `maxTokensPerBatch` | 40.000 | Giới hạn tổng token |
| `maxTokensPerInput` | Theo model đã chọn | Giới hạn từng document |
| `maxPayloadBytes` | Theo provider/gateway | Giới hạn kích thước request |
| `safetyFactor` | 0,85 | Dự phòng sai số bộ đếm |

Các giá trị trong bảng chỉ là điểm bắt đầu để benchmark, không phải mặc định Spring AI hay giới hạn chung của provider.

## 6. Token estimator phải phù hợp với embedding model

Không nên tạo một hàm `text.length() / 4` rồi coi đó là số token chính xác. Tỷ lệ ký tự/token thay đổi theo ngôn ngữ, ký tự Unicode, code, số, URL và tokenizer của model.

Nên tách bộ đếm token thành một abstraction:

```java
public interface TokenEstimator {
    int countTokens(String text);
}
```

Implementation có thể sử dụng tokenizer tương ứng với model, thư viện do provider cung cấp hoặc một bộ ước lượng đã được hiệu chuẩn bằng dữ liệu thực tế. Nếu provider không công bố tokenizer, cần dùng safety factor đủ lớn và theo dõi lỗi input-too-large để điều chỉnh.

Khi nội dung embedding có prefix hoặc template, hãy đếm token trên chính chuỗi cuối cùng được gửi cho model:

```java
String embeddingInput = title + "\n" + sectionPath + "\n" + chunkText;
int tokenCount = tokenEstimator.countTokens(embeddingInput);
```

Nếu `EmbeddingModel` hoặc adapter tự thêm prefix, cần hiểu rõ hành vi đó để tránh đếm thiếu hoặc đếm trùng. Đừng giả định text mà ứng dụng thấy luôn giống hệt payload cuối cùng của provider.

## 7. Ví dụ batch planner theo token và số document

Ví dụ dưới đây minh họa cách chia danh sách `Document` theo hai giới hạn cơ bản. `TokenEstimator` là abstraction do ứng dụng cung cấp; batch planner không phụ thuộc tokenizer cụ thể.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class DocumentBatchPlanner {

    private final TokenEstimator tokenEstimator;
    private final int maxDocuments;
    private final int maxTokens;
    private final int maxTokensPerDocument;

    public DocumentBatchPlanner(
            TokenEstimator tokenEstimator,
            int maxDocuments,
            int maxTokens,
            int maxTokensPerDocument) {
        this.tokenEstimator = tokenEstimator;
        this.maxDocuments = maxDocuments;
        this.maxTokens = maxTokens;
        this.maxTokensPerDocument = maxTokensPerDocument;
    }

    public List<List<Document>> plan(List<Document> documents) {
        List<List<Document>> batches = new ArrayList<>();
        List<Document> current = new ArrayList<>();
        int currentTokens = 0;

        for (Document document : documents) {
            int tokens = tokenEstimator.countTokens(document.getText());

            if (tokens > maxTokensPerDocument) {
                throw new IllegalArgumentException(
                        "A document exceeds the per-input token limit");
            }

            boolean countLimitReached = current.size() >= maxDocuments;
            boolean tokenLimitReached = !current.isEmpty()
                    && currentTokens + tokens > maxTokens;

            if (countLimitReached || tokenLimitReached) {
                batches.add(List.copyOf(current));
                current.clear();
                currentTokens = 0;
            }

            current.add(document);
            currentTokens += tokens;
        }

        if (!current.isEmpty()) {
            batches.add(List.copyOf(current));
        }

        return batches;
    }
}
```

Đây là implementation tối giản cho giới hạn số document và token. Code production cần thêm kiểm tra cấu hình dương, giới hạn payload bytes, xử lý document rỗng, logging, metric và chiến lược đưa input quá lớn sang dead-letter queue thay vì dừng toàn bộ batch.

## 8. Gửi batch qua VectorStore trong Spring AI

Sau khi chia batch, ingestion service có thể gọi `VectorStore.add(...)` cho từng batch:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class BatchedIngestionService {

    private final VectorStore vectorStore;
    private final DocumentBatchPlanner batchPlanner;

    public BatchedIngestionService(
            VectorStore vectorStore,
            DocumentBatchPlanner batchPlanner) {
        this.vectorStore = vectorStore;
        this.batchPlanner = batchPlanner;
    }

    public void ingest(List<Document> documents) {
        for (List<Document> batch : batchPlanner.plan(documents)) {
            vectorStore.add(batch);
        }
    }
}
```

Trong luồng này, ứng dụng giới hạn lượng dữ liệu truyền vào mỗi lần `add`. Vector store vẫn chịu trách nhiệm gọi `EmbeddingModel` và ghi backend. Hãy kiểm tra tài liệu implementation để biết nó có giới hạn batch riêng hay không; ví dụ `PgVectorStore` có tùy chọn batch size trong các phiên bản hỗ trợ.

Nếu vector store tự chia batch theo số document nhưng không theo token, batch planner phía ứng dụng vẫn hữu ích để giới hạn tổng token. Hai lớp giới hạn cần phối hợp, tránh cấu hình bên ngoài cho phép batch lớn hơn mức provider có thể nhận.

## 9. Giới hạn payload bytes

Khi provider hoặc gateway giới hạn request size, cần ước lượng kích thước payload. Cách đơn giản là tính số byte UTF-8 của text và metadata đã serialize, cộng thêm overhead dự phòng cho JSON và request envelope.

```java
import java.nio.charset.StandardCharsets;

int textBytes = text.getBytes(StandardCharsets.UTF_8).length;
```

Đây chỉ là số byte của text, chưa phải kích thước HTTP request. Với metadata lớn, cần tính cả serialized metadata và field names. Một cách an toàn là serialize request mẫu bằng cùng cấu trúc mà adapter sử dụng rồi đo bytes, nếu ứng dụng có quyền kiểm soát payload. Nếu không, dùng giới hạn thấp hơn và quan sát lỗi payload-too-large.

Không nên chỉ dùng số ký tự Java vì `String.length()` đếm UTF-16 code units, không phải số byte gửi qua mạng. Tiếng Việt có dấu và emoji có thể chiếm nhiều byte UTF-8 hơn một ký tự ASCII.

## 10. Chunk size ảnh hưởng batch size như thế nào?

Chunking và batching là hai quyết định khác nhau:

- Chunking quyết định một đơn vị nội dung được embedding có kích thước và ngữ cảnh như thế nào.
- Batching quyết định có bao nhiêu đơn vị nội dung được gửi cùng một đợt.

Nếu chunk quá lớn, một document có thể vượt giới hạn token/input. Nếu chunk quá nhỏ, số document tăng mạnh, làm batch phải xử lý nhiều item hơn và tăng overhead database/index. Vì vậy, cần tối ưu chunking trước hoặc đồng thời với batch size.

Ví dụ, cùng một tài liệu 100.000 token:

| Chunk size | Số chunk xấp xỉ | Hệ quả với batch |
|---:|---:|---|
| 500 token | 200 | Nhiều document nhỏ, dễ đóng batch theo số lượng |
| 1.000 token | 100 | Cân bằng số item và ngữ cảnh |
| 2.000 token | 50 | Ít item hơn nhưng mỗi input nặng hơn |

Số liệu chỉ minh họa phép chia, chưa tính overlap và phần token của heading/prefix. Chunk size nên được chọn theo cấu trúc tài liệu và chất lượng retrieval; batch size được điều chỉnh sau đó theo năng lực provider/backend.

## 11. Batch size và giới hạn của embedding provider

Provider có thể áp dụng nhiều giới hạn độc lập:

- Số input tối đa trong một request.
- Số token tối đa trên mỗi input.
- Tổng token tối đa trong một request.
- Request-per-minute và token-per-minute quota.
- Payload bytes, timeout và concurrency.

Không dùng một giá trị duy nhất từ tài liệu model để đại diện cho tất cả giới hạn. Hãy xác minh theo đúng model ID, endpoint, region và loại tài khoản. Giới hạn có thể thay đổi theo provider hoặc phiên bản API.

Nếu batch vượt giới hạn, provider có thể trả lỗi toàn request. Ứng dụng nên ghi nhận loại giới hạn bị vi phạm và không retry cùng payload nguyên vẹn vô hạn. Với lỗi input quá dài, cần chia chunk hoặc đưa input vào nhánh xử lý đặc biệt; với lỗi quá nhiều input, chia batch; với rate limit, điều chỉnh tốc độ và concurrency.

## 12. Batch size và khả năng ghi của vector database

Sau khi embedding được tạo, vector store còn phải ghi vector, text và metadata. Batch lớn có thể tăng throughput insert nhưng làm transaction dài, giữ nhiều dữ liệu trung gian và tăng áp lực WAL/connection pool.

Các yếu tố cần đo:

- Thời gian embedding provider xử lý batch.
- Thời gian insert/upsert vào vector database.
- Số row ghi mỗi giây.
- Kích thước vector và metadata trung bình.
- Connection pool saturation và lock contention.
- WAL volume, index maintenance và replication lag nếu dùng PostgreSQL.

Với PGvector, batch ghi lớn có thể tăng throughput nhưng cũng làm tăng tải lên database. Nên benchmark trên schema, index và số lượng dữ liệu gần production. Nếu ingest đồng thời với truy vấn online, phải đo cả latency truy vấn để tránh batch job chiếm hết connection hoặc I/O.

## 13. Concurrency và rate limiting

Tăng số batch chạy song song có thể tăng throughput cho tới khi provider hoặc database đạt giới hạn. Sau ngưỡng đó, concurrency cao hơn chỉ làm tăng timeout, retry và queue depth.

Nên giới hạn concurrency theo cả provider lẫn database:

- Một semaphore hoặc bounded executor cho embedding requests.
- Rate limiter theo request-per-minute hoặc token-per-minute nếu provider yêu cầu.
- Giới hạn connection pool và số batch ghi song song.
- Bounded queue để tránh tích lũy vô hạn document trong RAM.
- Backpressure khi provider hoặc database chậm.

Không nên tạo một thread cho mỗi document. Hãy xử lý theo batch và dùng executor có giới hạn. Khi provider rate limit, giảm tốc độ phát request thay vì tăng số lần retry đồng thời.

## 14. Retry và xử lý batch lỗi

Batch lớn làm giảm overhead nhưng tăng phạm vi dữ liệu phải xử lý lại khi lỗi. Một số lỗi có thể retry nguyên batch; số khác cần chia nhỏ hoặc loại input gây lỗi.

| Loại lỗi | Cách xử lý gợi ý |
|---|---|
| HTTP 429 / rate limit | Backoff có jitter, giảm concurrency hoặc token rate |
| Timeout tạm thời | Retry có giới hạn; cân nhắc batch nhỏ hơn nếu timeout lặp lại |
| Input vượt token limit | Không retry nguyên payload; chia chunk hoặc đưa vào dead-letter |
| Quá số input | Chia batch theo số document |
| Payload quá lớn | Chia batch theo bytes hoặc giảm metadata/payload |
| Lỗi database tạm thời | Retry theo transaction/batch với ID ổn định |
| Lỗi dimension/schema | Dừng và sửa cấu hình; không retry vô hạn |

Nên lưu checkpoint theo batch hoặc theo chunk. Nếu provider đã tạo embedding nhưng database insert thất bại, retry có thể gọi embedding lại; idempotent ID và checkpoint giúp hạn chế duplicate và kiểm soát chi phí.

## 15. Idempotency khi chia batch

Batch planner không nên làm thay đổi ID document mỗi lần chạy. Nếu ID được sinh ngẫu nhiên ở mỗi lần ingest, retry có thể tạo bản ghi trùng. Dùng ID ổn định từ source ID, document version và chunk identity; lưu run ID để truy vết.

Một batch có thể được định danh bằng:

```text
batchId = hash(sourceVersion + chunkingConfig + orderedChunkIds)
```

Định danh này giúp nhận diện batch đã xử lý, nhưng không thay thế kiểm tra từng chunk. Nếu batch một phần thành công, trạng thái từng document/chunk cần được lưu để lần chạy tiếp theo chỉ xử lý phần còn thiếu.

Với `VectorStore`, semantics của `add` và upsert phụ thuộc implementation. Cần kiểm tra cách backend xử lý ID đã tồn tại. Không giả định gọi `add` hai lần luôn ghi đè hoặc luôn tạo bản ghi mới giống nhau ở mọi adapter.

## 16. Đo và hiệu chỉnh batch size

Không nên chọn batch size chỉ dựa trên throughput trong một lần chạy ngắn. Cần thử nhiều cấu hình với cùng corpus snapshot, model, chunking và database.

Ví dụ ma trận benchmark:

| Cấu hình | Documents/batch | Token/batch | Concurrency |
|---|---:|---:|---:|
| A | 8 | 8.000 | 1 |
| B | 16 | 16.000 | 2 |
| C | 32 | 32.000 | 2 |
| D | 64 | 48.000 | 4 |

Các giá trị là ví dụ thử nghiệm; cần điều chỉnh theo giới hạn model/provider và kích thước dữ liệu thực tế.

Theo dõi ít nhất:

- Documents và tokens xử lý mỗi giây.
- p50/p95 batch duration.
- Số request embedding và số token tính phí.
- Tỷ lệ lỗi theo loại, retry count và batch split count.
- Database insert throughput và connection pool utilization.
- RAM, queue depth và thời gian chờ của worker.
- Tỷ lệ document/chunk hoàn tất và số item trong dead-letter queue.

Chọn cấu hình có throughput tốt trong khi latency, lỗi, RAM và database load vẫn trong SLO. Nếu tăng batch size làm throughput chỉ tăng ít nhưng p95 và retry tăng mạnh, cấu hình đó không có lợi cho toàn pipeline.

## 17. Observability cho batch processing

Mỗi batch nên có `ingestionRunId` và `batchId` để liên kết log, metric và trace. Các field hữu ích gồm số document, token ước lượng, payload bytes, thời gian embedding, thời gian ghi database và kết quả batch.

Metric có thể gồm:

- `ingestion.batch.documents`.
- `ingestion.batch.tokens`.
- `ingestion.batch.payload.bytes`.
- `ingestion.batch.duration`.
- `ingestion.batch.retries`.
- `ingestion.batch.failures`.
- `ingestion.queue.depth`.

Không gắn `batchId`, `sourceId` hoặc document ID có cardinality cao thành metric tag. Dùng log/trace có kiểm soát để truy vết từng batch; metric chỉ nên có tag hữu hạn như provider, backend, outcome hoặc loại tài liệu.

Không ghi raw text hoặc API key trong log batch. Chỉ ghi các số liệu và định danh đã được phê duyệt.

## 18. Checklist chọn batch size

- [ ] Đã xác định đúng embedding model, endpoint và quota.
- [ ] Đã biết giới hạn số input mỗi request.
- [ ] Đã biết giới hạn token mỗi input và tổng token mỗi request.
- [ ] Token estimator phù hợp hoặc có safety factor đủ lớn.
- [ ] Batch planner giới hạn cả số document và tổng token.
- [ ] Đã tính payload bytes nếu provider/gateway có giới hạn.
- [ ] Chunk size và overlap đã được đánh giá riêng.
- [ ] VectorStore adapter không tạo batch nội bộ vượt giới hạn provider.
- [ ] Concurrency, rate limiter và queue đều có giới hạn.
- [ ] Retry phân biệt rate limit, timeout, input quá dài và lỗi cấu hình.
- [ ] ID ổn định và checkpoint hỗ trợ retry idempotent.
- [ ] Đã benchmark với corpus, model và database gần production.
- [ ] Có metric cho throughput, latency, retry, token và database load.
- [ ] Có xử lý riêng cho document vượt giới hạn và dead-letter queue.

## 19. Quy trình triển khai đề xuất

1. Chọn embedding model và xác minh giới hạn input, request, token, payload và quota.
2. Xác định chunk size để mỗi document không vượt giới hạn input.
3. Triển khai token estimator phù hợp với model hoặc dùng ước lượng có safety factor.
4. Xây batch planner giới hạn đồng thời số document, tổng token và payload bytes.
5. Gọi `VectorStore.add(batch)` với batch đã được kiểm soát.
6. Giới hạn concurrency, rate và queue để bảo vệ provider/database.
7. Dùng ID ổn định, checkpoint và retry có backoff để tránh duplicate.
8. Đo throughput, latency, lỗi, token, RAM và database load.
9. Thử nhiều cấu hình trên cùng corpus snapshot và chọn cấu hình đáp ứng SLO.
10. Theo dõi lại sau khi thay model, chunking, provider quota hoặc vector store.

Batch size trong Spring AI cần được điều chỉnh theo tổng token, số document và dung lượng request. Hãy giới hạn từng input trước, sau đó giới hạn tổng batch và concurrency; đồng thời kiểm tra giới hạn batch nội bộ của provider adapter và vector database. Kết hợp token estimator, safety factor, checkpoint, retry có kiểm soát và benchmark trên workload thật sẽ giúp tăng throughput mà vẫn kiểm soát chi phí, độ trễ và độ ổn định của ingestion pipeline.
