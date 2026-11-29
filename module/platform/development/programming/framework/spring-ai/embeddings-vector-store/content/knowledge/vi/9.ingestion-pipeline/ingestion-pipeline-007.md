# Nhập liệu theo lô có giới hạn bộ nhớ và ghi nhận tiến độ từng đợt

Khi đưa hàng nghìn hoặc hàng triệu tài liệu vào Spring AI `VectorStore`, việc đọc toàn bộ nguồn vào một `List<Document>` rồi tạo embedding và lưu trong một lần có thể làm bộ nhớ tăng đột biến, kéo dài thời gian xử lý và khiến một lỗi nhỏ buộc ứng dụng chạy lại từ đầu. Cách làm phù hợp hơn là chia ingestion thành các đợt có giới hạn, ghi nhận tiến độ sau mỗi đợt và có thể tiếp tục từ checkpoint khi tiến trình bị gián đoạn.

Một pipeline batch tốt cần kiểm soát đồng thời số document, lượng token hoặc byte, số tác vụ chạy song song và dung lượng hàng đợi. Nó cũng cần có quy tắc rõ ràng cho retry, dữ liệu lỗi, cập nhật trùng và thời điểm xác nhận tiến độ. Trong Spring AI, `DocumentReader`, `DocumentTransformer`, `DocumentWriter` và `VectorStore` cung cấp các abstraction hữu ích; việc phân trang nguồn, checkpoint và điều phối batch thường do ứng dụng đảm nhiệm.

## 1. Vì sao cần ingestion theo lô?

Giả sử một hệ thống phải ingest 500.000 chunk tài liệu. Nếu ứng dụng đọc toàn bộ dữ liệu vào RAM, sau đó mới gọi `VectorStore.add()`, bộ nhớ có thể phải giữ cùng lúc:

- Nội dung gốc và metadata của tất cả document.
- Các document sau khi làm sạch hoặc chia chunk.
- Chuỗi được chuẩn bị để gửi đến embedding provider.
- Vector đầu ra và các đối tượng trung gian.
- Kết quả ghi, log và trạng thái xử lý.

Khi số lượng tài liệu lớn, ứng dụng có thể gặp `OutOfMemoryError`, GC hoạt động liên tục, độ trễ tăng hoặc container bị hệ điều hành dừng. Một lần gọi quá lớn cũng có thể vượt giới hạn số input, token, request size hoặc rate limit của embedding provider và vector database.

Batch ingestion chia dữ liệu thành các nhóm nhỏ. Mỗi nhóm đi qua các bước đọc, biến đổi, tạo embedding, ghi dữ liệu và cập nhật tiến độ. Sau khi một nhóm hoàn thành, bộ nhớ của nhóm đó có thể được giải phóng trước khi xử lý nhóm tiếp theo.

```mermaid
flowchart TD
    A[Nguồn dữ liệu lớn] --> B[Đọc một batch có giới hạn]
    B --> C[Chuẩn hóa và chia chunk]
    C --> D[Kiểm tra dữ liệu và kích thước]
    D --> E[Tạo embedding / ghi VectorStore]
    E --> F{Batch ghi thành công?}
    F -- Có --> G[Lưu checkpoint và tiến độ]
    G --> H{Còn dữ liệu?}
    H -- Có --> B
    H -- Không --> I[Đánh dấu ingestion hoàn tất]
    F -- Không --> J[Retry / cách ly lỗi / dừng]
    J --> K[Giữ checkpoint ở batch chưa hoàn tất]
```

## 2. Batch không chỉ là giới hạn số document

Giới hạn `batchSize = 100` có thể đủ với các document ngắn, nhưng không bảo đảm an toàn khi một document chứa hàng trăm trang PDF hoặc một đoạn văn bản rất dài. Hai batch có cùng số document có thể khác nhau rất nhiều về số token và dung lượng bộ nhớ.

Nên kiểm soát ít nhất ba giới hạn:

| Giới hạn | Mục đích | Ví dụ |
|---|---|---:|
| Số document | Giới hạn số đối tượng trong một đợt | 100 document |
| Tổng token | Giới hạn chi phí và kích thước request embedding | 40.000 token |
| Tổng byte ước lượng | Giới hạn bộ nhớ và payload truyền tải | 8 MB |

Các con số chỉ là ví dụ cấu hình, không phải giới hạn mặc định của Spring AI hoặc provider. Cần xác định theo model embedding, vector store, cấu hình JVM và kích thước dữ liệu thực tế.

### 2.1. Kích thước batch theo token

Embedding provider thường đặt giới hạn token cho mỗi input và/hoặc tổng token trong một request. Vì vậy, ngoài số document, ứng dụng nên đếm token theo tokenizer tương thích với model. Nếu không có tokenizer tương thích, có thể dùng ước lượng thận trọng nhưng phải xác minh lại bằng giới hạn provider.

Ví dụ, một batch có 50 document, mỗi document khoảng 100 token, chỉ có khoảng 5.000 token. Một batch khác cũng có 50 document nhưng mỗi document khoảng 4.000 token sẽ có khoảng 200.000 token. Hai batch có cùng số lượng document nhưng tải embedding hoàn toàn khác nhau.

### 2.2. Kích thước batch theo byte

Token count giúp kiểm soát request embedding, còn byte count giúp kiểm soát bộ nhớ và truyền tải. Văn bản tiếng Việt, JSON metadata, code và chuỗi Unicode có thể chiếm số byte khác nhau dù số ký tự tương tự.

Nên tính cả metadata quan trọng và phần nội dung đã biến đổi. Không cần coi ước lượng byte trong ứng dụng là số byte chính xác của object trên heap; nó là một ngưỡng vận hành để tránh batch tăng không kiểm soát.

### 2.3. Kiểm soát kích thước sau chunking

Một document nguồn có thể được chia thành nhiều chunk. Vì vậy, giới hạn số document đầu vào không bảo đảm giới hạn số chunk đầu ra. Ví dụ, 20 file PDF có thể tạo ra hàng nghìn chunk.

Pipeline cần kiểm soát cả batch nguồn và batch chunk đầu ra. Với tài liệu rất lớn, transformer nên phát từng chunk hoặc từng nhóm chunk có giới hạn thay vì tạo một danh sách khổng lồ trong bộ nhớ. Một document đơn lẻ vượt giới hạn cần được chia nhỏ hơn, xử lý riêng hoặc đưa vào vùng cách ly lỗi.

## 3. Đọc nguồn theo phân trang hoặc luồng

### 3.1. Hạn chế của việc đọc tất cả bằng DocumentReader

Trong Spring AI, `DocumentReader` thường được sử dụng để lấy danh sách document qua `get()`. Cách này thuận tiện cho nguồn nhỏ hoặc tài liệu đã được giới hạn kích thước. Tuy nhiên, nếu reader tạo toàn bộ danh sách trước khi trả về, gọi `get()` trên nguồn rất lớn vẫn có thể tải toàn bộ nội dung vào RAM.

Không nên giả định rằng cứ dùng `DocumentReader` là pipeline đã streaming. Hãy kiểm tra cách reader cụ thể đọc dữ liệu. Với nguồn lớn, có thể dùng reader theo trang, truy vấn phân trang, API có continuation token hoặc một abstraction đọc theo batch do ứng dụng quản lý.

### 3.2. Phân trang theo cursor

Với cơ sở dữ liệu, keyset pagination thường ổn định hơn offset pagination khi dữ liệu có thể được thêm hoặc xóa trong lúc ingestion. Ví dụ:

```sql
SELECT id, content, updated_at
FROM knowledge_documents
WHERE id > :last_seen_id
  AND id <= :high_water_mark
ORDER BY id
LIMIT :page_size;
```

`last_seen_id` là khóa cuối cùng đã đọc thành công; `high_water_mark` là mốc trên được chốt khi bắt đầu một lần ingestion. Cách này tránh việc bản ghi mới liên tục được thêm vào làm một lần chạy không bao giờ kết thúc. Nếu nguồn cần đồng bộ theo thời gian cập nhật, có thể dùng cursor ghép như `(updated_at, id)` để xử lý các bản ghi có cùng timestamp.

Cursor phải có thứ tự ổn định và duy nhất. Offset pagination có thể phù hợp với nguồn tĩnh, nhưng khi dữ liệu thay đổi giữa các trang, một bản ghi có thể bị bỏ qua hoặc đọc lặp do vị trí dịch chuyển.

### 3.3. Abstraction đọc batch do ứng dụng định nghĩa

Có thể tạo một contract riêng để đọc một nhóm document và trả về cursor tiếp theo:

```java
import java.util.List;

public interface DocumentBatchSource {
    SourceBatch readBatch(String cursor, BatchLimits limits);
}

public record BatchLimits(
        int maxDocuments,
        long maxTokens,
        long maxEstimatedBytes) {
}

public record SourceBatch(
        List<Document> documents,
        String nextCursor,
        boolean endOfSource,
        long estimatedTokens,
        long estimatedBytes) {
}
```

Đây là abstraction của ứng dụng, không phải API có sẵn của Spring AI. Implementation có thể đọc từ JDBC theo keyset, object storage theo continuation token, message broker theo offset hoặc PDF extractor theo trang. Contract cần bảo đảm batch trả về không vượt các giới hạn đã thỏa thuận, trừ trường hợp một bản ghi đơn lẻ vượt giới hạn và được đánh dấu để xử lý riêng.

Không nên chỉ lưu số trang hiện tại nếu nguồn có thể thay đổi. Cursor nên gắn với định danh nguồn và phiên bản/snapshot để có thể tiếp tục đúng tập dữ liệu đã bắt đầu.

## 4. Chọn kích thước batch và giới hạn bộ nhớ

Batch size là một tham số vận hành. Batch quá nhỏ làm tăng số lần gọi, overhead mạng và số checkpoint; batch quá lớn tăng bộ nhớ, thời gian retry và nguy cơ vượt giới hạn provider.

Một cách ước lượng sơ bộ bộ nhớ đỉnh khi xử lý song song:

\[
M_{peak} \approx M_{base} + W \times B \times M_{item} + Q \times M_{queued}
\]

Trong đó:

- `M_base`: bộ nhớ nền của JVM và ứng dụng.
- `W`: số worker đang xử lý đồng thời.
- `B`: số document hoặc chunk mỗi worker giữ trong một batch.
- `M_item`: bộ nhớ trung bình cho một item cùng các bản sao trung gian.
- `Q`: số batch đang chờ trong hàng đợi.
- `M_queued`: bộ nhớ trung bình của một batch đang chờ.

Đây là mô hình ước lượng, không phải công thức đo chính xác heap. Nếu tăng đồng thời worker, batch size và queue capacity, bộ nhớ có thể tăng rất nhanh.

### 4.1. Bắt đầu với xử lý tuần tự

Với pipeline mới, xử lý tuần tự từng batch thường dễ kiểm soát nhất:

1. Đọc batch có giới hạn.
2. Chuẩn hóa và biến đổi batch.
3. Ghi vào vector store.
4. Chỉ sau khi ghi thành công mới cập nhật checkpoint.
5. Giải phóng tham chiếu đến batch rồi đọc batch tiếp theo.

Sau khi đo được thời gian đọc, embedding, ghi và checkpoint, mới cân nhắc tăng batch size hoặc mức song song. Đừng thêm concurrency trước khi biết bottleneck nằm ở bước nào.

### 4.2. Backpressure khi xử lý song song

Nếu đọc nguồn nhanh hơn tốc độ embedding hoặc ghi vector, các batch sẽ tích tụ trong hàng đợi và tiếp tục tiêu thụ RAM. Backpressure giới hạn lượng công việc được phép chờ để producer phải chậm lại khi consumer chưa xử lý kịp.

Một thiết kế thường gặp:

```text
Source reader
    -> bounded queue (capacity = Q)
    -> W embedding/writer workers
    -> VectorStore
    -> checkpoint/progress recorder
```

Queue phải có capacity hữu hạn. Với Java, có thể dùng `BlockingQueue` có giới hạn hoặc một cơ chế reactive có backpressure. Tránh queue không giới hạn khi tải tăng đột biến.

Khi dùng nhiều worker, cần bảo đảm checkpoint không nhảy qua một batch chưa hoàn tất. Nếu batch 12 hoàn thành trước batch 11, không được lưu cursor của batch 12 làm mốc duy nhất rồi bỏ qua batch 11 sau khi khởi động lại. Có thể xử lý tuần tự, giữ trạng thái hoàn tất theo từng batch hoặc chỉ commit cursor cao nhất khi mọi batch trước đó đã hoàn tất.

## 5. Ghi nhận tiến độ theo từng batch

Một tiến độ hữu ích phải trả lời được:

- Đang ingest nguồn nào và phiên bản nào?
- Đã đọc đến cursor hoặc batch nào?
- Có bao nhiêu document/chunk được đọc, ghi, bỏ qua hoặc lỗi?
- Batch cuối cùng nào đã ghi thành công?
- Lần chạy có thể tiếp tục từ đâu?
- Tiến trình đang chạy, hoàn tất hay thất bại?

Không nên chỉ ghi một con số phần trăm trong bộ nhớ. Khi process restart hoặc container bị thay thế, trạng thái đó sẽ mất.

### 5.1. Mô hình checkpoint

Một checkpoint có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `sourceId` | Định danh nguồn dữ liệu |
| `sourceVersion` | Phiên bản, snapshot hoặc high-water mark của nguồn |
| `runId` | Định danh một lần ingestion |
| `cursor` | Vị trí tiếp tục đọc sau batch đã commit |
| `lastCompletedBatch` | Số batch cuối đã hoàn tất |
| `documentsRead` | Tổng document đã đọc |
| `chunksWritten` | Tổng chunk đã ghi thành công |
| `documentsSkipped` | Số document được bỏ qua có lý do |
| `failedItems` | Số item lỗi hoặc đang cách ly |
| `status` | `RUNNING`, `COMPLETED` hoặc `FAILED` |
| `updatedAt` | Thời điểm cập nhật checkpoint |

Ví dụ record trong Java:

```java
import java.time.Instant;

public record IngestionCheckpoint(
        String sourceId,
        String sourceVersion,
        String runId,
        String cursor,
        long lastCompletedBatch,
        long documentsRead,
        long chunksWritten,
        long documentsSkipped,
        long failedItems,
        String status,
        Instant updatedAt) {
}
```

Đây là mô hình dữ liệu do ứng dụng định nghĩa. Có thể lưu trong PostgreSQL, một bảng quản lý job hoặc hệ thống điều phối tác vụ. Nếu nhiều worker cùng cập nhật một checkpoint, cần optimistic locking, version column hoặc cơ chế khóa phù hợp để tránh ghi đè tiến độ của nhau.

### 5.2. Quy tắc quan trọng: ghi xong mới tiến checkpoint

Thứ tự xử lý an toàn ở mức ứng dụng là:

1. Đọc batch tại cursor hiện tại.
2. Biến đổi và xác thực dữ liệu.
3. Ghi tất cả document/chunk của batch vào vector store.
4. Xác nhận bước ghi đã thành công theo hợp đồng backend.
5. Lưu checkpoint với cursor tiếp theo và bộ đếm mới.

Nếu lưu checkpoint trước khi ghi vector, process có thể dừng sau khi checkpoint đã tiến nhưng dữ liệu chưa được ghi; khi chạy lại, batch đó sẽ bị bỏ qua. Nếu ghi vector thành công rồi process dừng trước khi checkpoint được lưu, batch có thể được xử lý lại. Trường hợp thứ hai an toàn hơn khi thao tác ghi có tính idempotent.

Spring AI `VectorStore` không cam kết mọi backend có cùng semantics transaction hoặc upsert. Nếu checkpoint và vector store nằm ở hai hệ thống khác nhau, không nên giả định hai thao tác được commit nguyên tử. Hãy thiết kế theo hướng at-least-once với ghi idempotent, hoặc dùng transaction/outbox phù hợp khi backend cho phép.

## 6. Ví dụ điều phối batch trong Java

Ví dụ dưới đây thể hiện vòng lặp tuần tự. `DocumentBatchSource`, `CheckpointStore`, `BatchWriter` và `DocumentBatchTransformer` là abstraction của ứng dụng; `VectorStore` có thể được bọc phía sau `BatchWriter`.

```java
import java.time.Instant;
import java.util.List;

public class BatchIngestionService {

    private final DocumentBatchSource source;
    private final DocumentBatchTransformer transformer;
    private final BatchWriter writer;
    private final CheckpointStore checkpointStore;
    private final BatchLimits limits;

    public BatchIngestionService(
            DocumentBatchSource source,
            DocumentBatchTransformer transformer,
            BatchWriter writer,
            CheckpointStore checkpointStore,
            BatchLimits limits) {
        this.source = source;
        this.transformer = transformer;
        this.writer = writer;
        this.checkpointStore = checkpointStore;
        this.limits = limits;
    }

    public void ingest(String sourceId, String sourceVersion, String runId) {
        IngestionCheckpoint checkpoint = checkpointStore.loadOrStart(
                sourceId, sourceVersion, runId);

        String cursor = checkpoint.cursor();
        long batchNumber = checkpoint.lastCompletedBatch();
        long documentsRead = checkpoint.documentsRead();
        long chunksWritten = checkpoint.chunksWritten();
        long documentsSkipped = checkpoint.documentsSkipped();

        while (true) {
            SourceBatch batch = source.readBatch(cursor, limits);

            if (batch.documents().isEmpty()) {
                if (batch.endOfSource()) {
                    checkpointStore.markCompleted(sourceId, runId, Instant.now());
                    return;
                }
                throw new IllegalStateException("Source returned an empty non-terminal batch");
            }

            List<Document> prepared = transformer.transform(batch.documents());
            writer.write(prepared);

            // Chỉ cập nhật cursor sau khi toàn bộ batch được writer xác nhận thành công.
            batchNumber++;
            documentsRead += batch.documents().size();
            chunksWritten += prepared.size();
            cursor = batch.nextCursor();

            checkpointStore.save(new IngestionCheckpoint(
                    sourceId,
                    sourceVersion,
                    runId,
                    cursor,
                    batchNumber,
                    documentsRead,
                    chunksWritten,
                    documentsSkipped,
                    0,
                    "RUNNING",
                    Instant.now()
            ));

            if (batch.endOfSource()) {
                checkpointStore.markCompleted(sourceId, runId, Instant.now());
                return;
            }
        }
    }
}
```

Đây là ví dụ điều phối, cần bổ sung constructor, import và implementation cụ thể theo ứng dụng. `transformer.transform()` phải bảo đảm đầu ra có giới hạn; nếu một batch nguồn có thể mở rộng thành quá nhiều chunk, nên dùng transformer phát từng nhóm nhỏ và writer theo từng nhóm thay vì giữ toàn bộ đầu ra trong RAM. `writer.write()` chỉ được trả về thành công sau khi backend xác nhận thao tác theo hợp đồng mà ứng dụng chọn.

Ví dụ cố ý chỉ dùng một luồng để thể hiện rõ ranh giới commit. Khi chuyển sang xử lý song song, cần có trạng thái cho từng batch và cơ chế commit cursor theo thứ tự, không thể đơn giản lấy cursor của tác vụ hoàn thành gần nhất.

### 6.1. Bọc VectorStore thành BatchWriter

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class VectorStoreBatchWriter implements BatchWriter {

    private final VectorStore vectorStore;

    public VectorStoreBatchWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public void write(List<Document> documents) {
        if (documents.isEmpty()) {
            return;
        }
        vectorStore.add(documents);
    }
}
```

`VectorStore.add()` nhận danh sách document để lưu theo adapter đã cấu hình. Phương thức này không trả về một kết quả chi tiết cho từng document; nếu ứng dụng cần báo cáo lỗi từng item, hãy dùng adapter hoặc writer ở tầng ứng dụng có thể trả về trạng thái theo ID. Cần kiểm tra hành vi khi một batch ghi lỗi giữa chừng của backend cụ thể.

## 7. Idempotency và tiếp tục sau lỗi

Một batch có thể được chạy lại khi timeout, process restart hoặc checkpoint chưa kịp lưu. Nếu lần ghi trước đã thành công nhưng client không nhận được xác nhận, lần retry có thể ghi trùng.

### 7.1. ID ổn định cho document và chunk

ID nên được tạo từ định danh nguồn, phiên bản nội dung và vị trí logic của chunk. Ví dụ:

```text
source:employee-handbook
revision:2026-11
chunk:000042
```

Hoặc một khóa hash từ các thành phần ổn định:

```text
employee-handbook:2026-11:chunk-000042
```

Khi retry cùng một batch, cùng document/chunk phải có cùng ID. Nếu nội dung thay đổi, revision hoặc content hash cần thay đổi theo chính sách re-index.

### 7.2. ID ổn định chưa đủ để bảo đảm idempotency

Backend có thể xử lý ID trùng theo cách khác nhau: cập nhật, bỏ qua, báo lỗi hoặc tạo bản ghi mới tùy adapter và cấu hình. Cần xác minh semantics của `VectorStore.add()` ở backend đang dùng. Nếu không có bảo đảm upsert, hãy dùng thao tác upsert chuyên biệt, kiểm tra/xóa bản ghi cũ hoặc một cơ chế ghi có idempotency key.

### 7.3. Retry có backoff

Chỉ retry các lỗi có khả năng tạm thời, ví dụ timeout, rate limit hoặc lỗi mạng. Lỗi dữ liệu như văn bản vượt giới hạn, metadata không hợp lệ hoặc vector sai số chiều cần được sửa hoặc cách ly, không nên retry vô hạn.

Một chính sách retry nên có:

- Số lần thử tối đa.
- Exponential backoff và jitter.
- Tôn trọng `Retry-After` nếu provider trả về.
- Giới hạn tổng thời gian retry.
- Log mã lỗi, batch ID và số lần thử.
- Không tiến checkpoint khi batch chưa được xác nhận ghi thành công.

Nếu một batch thất bại do một document lỗi, có thể chia nhỏ batch để tìm item gây lỗi. Tuy nhiên, việc chia nhỏ và ghi lại phải giữ ID ổn định để không tạo bản ghi trùng.

## 8. Xử lý lỗi từng phần và Dead Letter Queue

Không phải lỗi nào cũng nên làm dừng toàn bộ ingestion. Có thể phân loại:

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Lỗi tạm thời | Timeout, rate limit, mất kết nối | Retry có giới hạn |
| Lỗi dữ liệu | Document rỗng, encoding lỗi, quá dài | Cách ly, sửa hoặc bỏ qua theo chính sách |
| Lỗi cấu hình | Sai số chiều, sai model, filter/schema không tương thích | Dừng pipeline và sửa cấu hình |
| Lỗi quyền | Không được phép đọc nguồn hoặc ghi vector | Dừng phạm vi liên quan và xử lý quyền |
| Lỗi backend | Vector database unavailable hoặc schema lỗi | Retry có giới hạn hoặc dừng batch |

### 8.1. Dead Letter Queue

Document không thể xử lý sau số lần thử cho phép có thể được ghi vào một vùng cách ly (dead letter queue, DLQ). Mỗi bản ghi lỗi nên lưu:

- ID nguồn và ID document/chunk.
- Source version và batch ID.
- Loại lỗi, mã lỗi và thông điệp đã làm sạch.
- Số lần thử và thời điểm thử cuối.
- Trạng thái xử lý tiếp theo.

Không nên lưu toàn bộ nội dung nhạy cảm vào log lỗi nếu không cần thiết. Có thể lưu khóa tham chiếu tới nguồn gốc và thông tin đủ để tái xử lý.

### 8.2. Khi nào được tiến checkpoint nếu có item lỗi?

Điều này phụ thuộc chính sách chất lượng dữ liệu:

- **Strict batch:** chỉ tiến checkpoint khi tất cả item đã ghi thành công. Một item lỗi khiến batch phải retry hoặc dừng.
- **Quarantine-and-continue:** item lỗi được ghi bền vững vào DLQ, các item hợp lệ được ghi thành công, sau đó checkpoint lưu cả cursor và trạng thái item bị cách ly.

Không được âm thầm bỏ qua document lỗi rồi tăng cursor như thể toàn bộ dữ liệu đã được ingest. Báo cáo tiến độ phải phân biệt `written`, `skipped` và `failed/quarantined`.

## 9. Theo dõi tiến độ và khả năng quan sát

Tiến độ không chỉ là phần trăm hoàn thành. Nên ghi nhận các chỉ số giúp xác định bottleneck và dự báo thời gian còn lại:

| Metric | Ý nghĩa |
|---|---|
| `ingestion_batches_total` | Số batch đã xử lý |
| `ingestion_documents_read_total` | Số document đã đọc |
| `ingestion_chunks_written_total` | Số chunk ghi thành công |
| `ingestion_documents_skipped_total` | Số document được bỏ qua |
| `ingestion_items_failed_total` | Số item lỗi hoặc cách ly |
| `ingestion_tokens_total` | Tổng token đã gửi đến embedding model |
| `ingestion_batch_duration` | Thời gian xử lý một batch |
| `ingestion_queue_depth` | Số batch đang chờ |
| `ingestion_retry_total` | Số lần retry |
| `ingestion_checkpoint_age` | Thời gian từ lần checkpoint gần nhất |

Nên gắn log với `runId`, `sourceId`, `batchNumber` và `cursor` để có thể lần theo một lần ingestion. Tránh đưa nội dung tài liệu, token truy cập hoặc metadata nhạy cảm vào log metrics có cardinality cao.

Một giao diện tiến độ có thể hiển thị:

```text
Run: handbook-2026-11
Status: RUNNING
Source: employee-handbook.pdf
Batches completed: 42 / 80 (ước tính)
Documents read: 4,200
Chunks written: 8,760
Skipped: 3
Quarantined: 1
Embedding tokens: 2,450,000
Last checkpoint: 2026-11-28T10:30:00Z
```

Tổng số batch chỉ là ước tính nếu nguồn có thể thay đổi hoặc số chunk sau transform chưa biết trước. Hãy ghi rõ khi phần trăm tiến độ là ước tính.

## 10. Cập nhật nguồn và chạy lại ingestion

Một pipeline cần xử lý không chỉ lần ingest đầu mà cả tài liệu mới, tài liệu thay đổi và tài liệu bị xóa.

### 10.1. Đồng bộ tăng dần

Có thể truy vấn nguồn theo `updatedAt` hoặc change sequence, nhưng cần xử lý các bản ghi có timestamp trùng nhau và độ trễ cập nhật. Một cursor ghép `(updatedAt, id)` hoặc change data capture (CDC) có thể giúp không bỏ sót sự kiện.

### 10.2. Re-index theo revision

Khi nội dung thay đổi, tạo revision mới và chunk ID mới theo chiến lược đã chọn. Sau khi revision mới được ghi và kiểm tra thành công, có thể chuyển trạng thái active sang revision mới rồi xóa revision cũ. Cách triển khai blue-green giúp tránh khoảng thời gian kho vector không có tài liệu hoặc trộn hai phiên bản.

### 10.3. Xử lý xóa

Nếu tài liệu nguồn bị xóa, cần phát hiện sự kiện xóa và xóa các chunk liên quan theo `parentId` hoặc khóa nguồn. Nếu không xử lý tombstone, vector cũ vẫn có thể được retrieval dù tài liệu gốc đã không còn hiệu lực.

## 11. Những lỗi thường gặp khi batch ingestion

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đọc toàn bộ nguồn vào RAM | OOM và GC tăng | Phân trang hoặc đọc theo luồng |
| Chỉ giới hạn số document | Batch chứa vài document rất lớn vẫn vượt RAM/token | Giới hạn thêm token và byte |
| Transformer tạo quá nhiều chunk | Đầu ra phình sau khi đọc | Giới hạn chunk đầu ra và phát từng nhóm nhỏ |
| Queue không giới hạn | Producer làm đầy heap khi consumer chậm | Dùng bounded queue và backpressure |
| Checkpoint lưu trước khi ghi | Có thể bỏ qua batch chưa được lưu | Ghi thành công rồi mới tiến checkpoint |
| Cursor không ổn định | Bỏ sót hoặc đọc trùng khi nguồn thay đổi | Keyset cursor, snapshot hoặc high-water mark |
| Retry không idempotent | Bản ghi trùng hoặc nội dung bị ghi đè sai | ID ổn định và upsert theo backend |
| Worker hoàn thành không theo thứ tự | Checkpoint nhảy qua batch chưa xong | Commit cursor theo thứ tự hoặc lưu trạng thái từng batch |
| Bỏ qua lỗi mà không ghi nhận | Báo cáo hoàn tất sai | DLQ và bộ đếm skipped/failed riêng |
| Chỉ log phần trăm | Không thể tiếp tục sau restart | Lưu checkpoint bền vững và cursor |
| Không theo dõi token usage | Chi phí tăng khó giải thích | Ghi token, batch duration và provider errors |

## 12. Quy trình triển khai đề xuất

1. **Xác định nguồn và snapshot:** chọn source ID, version, high-water mark và quy tắc cursor.
2. **Đặt giới hạn batch:** số document, token, byte và kích thước chunk đầu ra.
3. **Đọc có giới hạn:** dùng keyset pagination, continuation token hoặc streaming reader.
4. **Biến đổi và xác thực:** làm sạch, chunk, kiểm tra metadata và giới hạn token.
5. **Ghi idempotent:** dùng ID ổn định và semantics upsert đã xác minh.
6. **Lưu checkpoint:** chỉ sau khi batch được ghi thành công hoặc mọi lỗi đã được cách ly bền vững theo chính sách.
7. **Retry có kiểm soát:** phân biệt lỗi tạm thời với lỗi dữ liệu/cấu hình.
8. **Theo dõi tiến độ:** batch, document, chunk, token, retry, queue depth và checkpoint age.
9. **Tiếp tục sau gián đoạn:** khôi phục source version và cursor đã commit.
10. **Đối soát sau khi hoàn tất:** so sánh số lượng đọc, ghi, bỏ qua, lỗi và số chunk thực tế trong vector store.

## 13. Checklist trước khi đưa vào production

- [ ] Nguồn dữ liệu không bị đọc toàn bộ vào RAM khi dung lượng lớn.
- [ ] Batch có giới hạn số document, token và byte.
- [ ] Kích thước sau chunking cũng được kiểm soát.
- [ ] Có xử lý riêng cho document đơn lẻ quá lớn.
- [ ] Queue và số worker có giới hạn rõ ràng.
- [ ] Cursor ổn định và gắn với source version/snapshot.
- [ ] Checkpoint được lưu bền vững sau khi ghi batch.
- [ ] Retry có backoff, giới hạn số lần và phân loại lỗi.
- [ ] Ghi dữ liệu có tính idempotent theo semantics backend đã xác minh.
- [ ] Có DLQ hoặc quy trình cách ly item lỗi.
- [ ] Báo cáo riêng số đọc, ghi, bỏ qua và lỗi.
- [ ] Có thể khôi phục sau process restart mà không bỏ sót dữ liệu.
- [ ] Đo bộ nhớ, token usage, queue depth, batch duration và độ trễ.
- [ ] Có bước đối soát số lượng sau ingestion.

## 14. Ghi nhớ

- Batch ingestion giới hạn lượng dữ liệu được giữ và xử lý tại một thời điểm.
- Chỉ giới hạn số document là chưa đủ; cần thêm token, byte và giới hạn chunk sau transform.
- `DocumentReader.get()` có thể trả về toàn bộ danh sách; với nguồn lớn cần phân trang hoặc streaming reader phù hợp.
- Backpressure và bounded queue ngăn producer tạo backlog vượt bộ nhớ.
- Checkpoint cần lưu cursor, source version, batch number và bộ đếm tiến độ.
- Chỉ tiến checkpoint sau khi dữ liệu batch được ghi thành công hoặc lỗi đã được cách ly bền vững theo chính sách.
- Retry có thể khiến batch được chạy lại; cần ID ổn định và thao tác ghi idempotent.
- Spring AI `VectorStore` là abstraction lưu/tìm kiếm; transaction, upsert và xử lý lỗi từng phần phụ thuộc adapter/backend.
- Theo dõi token, số chunk, thời gian batch và lỗi giúp tối ưu chi phí cũng như khả năng vận hành.

Một pipeline ingestion đáng tin cậy không chỉ đưa được dữ liệu vào vector store mà còn phải kiểm soát bộ nhớ, ghi nhận chính xác phần đã hoàn thành và tiếp tục an toàn sau lỗi. Thiết kế batch, checkpoint và idempotency cùng nhau giúp ứng dụng Spring AI xử lý nguồn dữ liệu lớn theo cách có thể quan sát, phục hồi và mở rộng.
