# Xử lý lô thất bại một phần và bảo toàn kết quả đã ghi

Trong ingestion pipeline của Spring AI, một lô tài liệu thường đi qua nhiều bước: đọc nguồn, chuẩn hóa nội dung, chia chunk, gọi `EmbeddingModel`, ghi vector cùng metadata vào `VectorStore` và cập nhật trạng thái xử lý. Một lô có thể chứa hàng chục hoặc hàng trăm chunk; chỉ cần một bước gặp timeout, rate limit, lỗi database hoặc worker bị dừng đột ngột là trạng thái của lô có thể không còn rõ ràng.

Điểm khó nhất không phải chỉ là retry. Hệ thống phải biết phần nào đã hoàn tất, phần nào chưa chạy và phần nào có kết quả không chắc chắn. Nếu retry toàn bộ lô mà không có định danh ổn định, dữ liệu đã ghi có thể bị nhân đôi. Nếu đánh dấu cả lô thành công khi chỉ một phần được lưu, tài liệu sẽ bị thiếu. Nếu xóa dữ liệu cũ quá sớm, một lần ingest thất bại có thể làm mất khả năng truy xuất.

Bài này trình bày cách thiết kế ingestion có khả năng phục hồi: theo dõi trạng thái từng chunk, lưu checkpoint bền vững, dùng ID và thao tác idempotent, xác minh các lần ghi không rõ kết quả, giới hạn transaction đúng phạm vi và phục hồi lô mà không làm mất những kết quả đã ghi thành công.

## 1. Thất bại một phần xuất hiện ở đâu?

Một batch không phải lúc nào cũng là một thao tác nguyên tử từ đầu đến cuối. Trong một request `VectorStore.add(...)`, adapter có thể gọi embedding provider rồi ghi dữ liệu vào backend. Nếu pipeline có thêm bước parse, chunking, enrichment hoặc reranking, mỗi bước lại có failure boundary riêng.

Các tình huống thường gặp:

- Một chunk quá dài bị embedding provider từ chối, trong khi các chunk khác hợp lệ.
- Provider trả HTTP 429 hoặc timeout sau khi đã xử lý một phần request.
- Embedding thành công nhưng thao tác ghi vector database thất bại.
- Database đã commit nhưng kết nối bị ngắt trước khi ứng dụng nhận phản hồi.
- Một batch insert gồm nhiều bản ghi bị lỗi do metadata không hợp lệ ở một phần tử.
- Worker bị restart sau khi ghi vector nhưng trước khi cập nhật checkpoint.
- Retry chạy đồng thời trên hai worker và cùng xử lý một chunk.
- Lô mới đã ghi một phần nhưng hệ thống chuyển active version trước khi các chunk còn lại hoàn tất.

Vì vậy, trạng thái `batch=FAILED` không đủ để mô tả điều gì đã xảy ra với từng document. Cần theo dõi tiến độ ở cấp chunk hoặc đơn vị ghi nhỏ nhất có thể phục hồi độc lập.

## 2. Phân biệt trạng thái thành công, thất bại và chưa rõ kết quả

Một lỗi timeout không nhất thiết có nghĩa thao tác ghi thất bại. Ví dụ, PostgreSQL có thể đã commit transaction nhưng kết nối bị đóng trước khi client nhận được kết quả. Nếu ứng dụng coi timeout là chắc chắn chưa ghi rồi gửi lại bằng ID mới, dữ liệu trùng sẽ xuất hiện.

Nên phân biệt ít nhất ba nhóm:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `SUCCEEDED` | Đã xác nhận thao tác hoàn tất | Không chạy lại nếu fingerprint không đổi |
| `FAILED_RETRYABLE` | Biết thao tác chưa hoàn tất và lỗi có thể phục hồi | Retry theo backoff và giới hạn |
| `FAILED_PERMANENT` | Lỗi dữ liệu hoặc cấu hình không tự hết | Đưa vào dead-letter, cần sửa dữ liệu/cấu hình |
| `UNKNOWN` | Không xác định được backend đã commit hay chưa | Đối soát theo ID trước khi retry |
| `PENDING` | Chưa bắt đầu | Có thể đưa vào queue |
| `IN_PROGRESS` | Worker đang xử lý | Kiểm tra lease/heartbeat khi worker mất liên lạc |

`UNKNOWN` là trạng thái quan trọng. Không được tự động chuyển mọi timeout thành `FAILED_RETRYABLE`, vì retry mù có thể tạo duplicate hoặc ghi đè dữ liệu mới hơn.

## 3. Theo dõi trạng thái ở cấp document và chunk

Một tài liệu nguồn có thể tạo ra nhiều chunk. Nếu chỉ lưu trạng thái của tài liệu cha, hệ thống không biết chunk nào đã ghi thành công. Nên có một ingestion job và các item con.

Ví dụ các trường của job:

| Field | Mục đích |
|---|---|
| `jobId` | Định danh một lần ingest |
| `sourceId` | Định danh tài liệu nguồn |
| `sourceVersion` | Phiên bản nguồn đang xử lý |
| `corpusGeneration` | Generation/index đích |
| `status` | Trạng thái tổng hợp của job |
| `createdAt`, `updatedAt` | Theo dõi vòng đời job |
| `lastErrorCode` | Nhóm lỗi gần nhất, không chứa secret |

Ví dụ các trường của từng chunk:

| Field | Mục đích |
|---|---|
| `chunkId` | ID ổn định của chunk trong generation |
| `contentHash` | Phát hiện nội dung chunk thay đổi |
| `embeddingConfigHash` | Model và cấu hình tạo vector |
| `status` | Trạng thái xử lý của chunk |
| `attemptCount` | Số lần thử |
| `nextAttemptAt` | Thời điểm được retry tiếp |
| `leaseOwner`, `leaseUntil` | Worker đang giữ quyền xử lý |
| `lastErrorCode` | Mã lỗi có thể phân loại |
| `storedAt` | Thời điểm xác nhận đã lưu |

Trạng thái job được tổng hợp từ các item. Ví dụ, job chỉ được coi là `SUCCEEDED` khi mọi chunk bắt buộc đã ở trạng thái `STORED` hoặc một trạng thái kết thúc được chính sách cho phép. Không đánh dấu job thành công chỉ vì một batch request đã trả về mà chưa xác minh các phần tử cần thiết.

## 4. Thiết kế state machine cho từng chunk

Một state machine đơn giản có thể như sau:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> EMBEDDING
    EMBEDDING --> READY_TO_WRITE: embedding thành công
    EMBEDDING --> FAILED_RETRYABLE: lỗi tạm thời
    EMBEDDING --> FAILED_PERMANENT: input/model không hợp lệ
    READY_TO_WRITE --> WRITE_IN_PROGRESS
    WRITE_IN_PROGRESS --> STORED: xác nhận đã ghi
    WRITE_IN_PROGRESS --> UNKNOWN: timeout / mất kết nối
    WRITE_IN_PROGRESS --> FAILED_RETRYABLE: biết chắc chưa commit
    UNKNOWN --> STORED: đối soát tìm thấy bản ghi đúng
    UNKNOWN --> READY_TO_WRITE: xác nhận chưa có bản ghi
    FAILED_RETRYABLE --> PENDING: đến thời điểm retry
    FAILED_PERMANENT --> DEAD_LETTER
    STORED --> [*]
    DEAD_LETTER --> [*]
```

Các trạng thái `EMBEDDING`, `READY_TO_WRITE`, `WRITE_IN_PROGRESS`, `UNKNOWN`, `STORED` và `DEAD_LETTER` giúp xác định điểm phục hồi. Có thể đơn giản hóa nếu implementation không tách riêng embedding và persistence, nhưng vẫn cần giữ khả năng phân biệt `UNKNOWN` với thất bại chắc chắn.

Chuyển trạng thái phải được kiểm soát bằng điều kiện. Ví dụ, worker chỉ được cập nhật chunk từ `PENDING` sang `EMBEDDING` nếu nó giành được lease; worker cũ không được ghi đè trạng thái của worker mới sau khi lease hết hạn.

## 5. Ghi checkpoint trước và sau thao tác bên ngoài

Checkpoint phải được lưu ở nơi bền vững, chẳng hạn database quản lý ingestion. Biến trong bộ nhớ hoặc log không đủ để phục hồi sau khi process restart.

Một trình tự an toàn:

1. Lưu item ở trạng thái `PENDING`.
2. Worker nhận lease và đổi trạng thái sang `EMBEDDING`.
3. Gọi embedding provider.
4. Nếu embedding thành công, lưu trạng thái `READY_TO_WRITE` cùng fingerprint hoặc vị trí artifact cần thiết.
5. Trước khi ghi vector, lưu `WRITE_IN_PROGRESS`.
6. Thực hiện ghi vào vector store.
7. Khi đã xác nhận kết quả, lưu `STORED` và `storedAt`.
8. Tổng hợp trạng thái job từ các item.

Nếu worker chết sau bước 6 nhưng trước bước 7, item sẽ ở `WRITE_IN_PROGRESS` hoặc được coi là `UNKNOWN` khi lease hết hạn. Worker phục hồi phải đối soát backend theo ID ổn định trước khi gửi lại thao tác ghi.

Checkpoint không nên chỉ được ghi ở cuối cả batch. Nếu batch gồm 100 chunk và worker dừng sau khi 70 chunk đã được lưu, checkpoint theo từng chunk hoặc nhóm nhỏ cho phép tiếp tục từ phần chưa hoàn tất.

## 6. Tách embedding và persistence thành hai failure boundary

`VectorStore.add(List<Document>)` là API thuận tiện: ứng dụng đưa document vào và vector store thực hiện embedding cùng lưu trữ theo implementation. Tuy nhiên, một lần gọi API không bảo đảm mọi adapter đều có semantics atomic hoặc trả kết quả thành công riêng cho từng document.

Với pipeline cần kiểm soát phục hồi chi tiết, có thể tách hai bước:

1. Dùng `EmbeddingModel` tạo vector cho các input đã chuẩn bị.
2. Ghi vector và metadata qua persistence adapter của ứng dụng, trong transaction phù hợp với backend.

Ví dụ abstraction:

```java
public interface VectorRecordRepository {
    void upsertBatch(List<EmbeddedChunk> chunks);
    Set<String> findStoredIds(Set<String> chunkIds);
}

public record EmbeddedChunk(
        String chunkId,
        String content,
        Map<String, Object> metadata,
        float[] embedding) {}
```

`VectorRecordRepository` là interface do ứng dụng định nghĩa, không phải API chuẩn của Spring AI. Với PGvector, implementation có thể dùng JDBC/JdbcTemplate để ghi nhiều vector trong một transaction. Với backend khác, repository sẽ dùng API tương ứng.

Nếu tiếp tục dùng `VectorStore.add`, hãy kiểm tra implementation cụ thể: cách nó chia batch, cách xử lý ID trùng, transaction boundary và hành vi khi một phần tử lỗi. Không suy ra guarantee từ tên method `add`.

## 7. Transaction chỉ bảo vệ phần nằm trong cùng database

Embedding provider thường là dịch vụ HTTP bên ngoài, còn vector store có thể là PostgreSQL hoặc một dịch vụ độc lập. Không có transaction ACID chung bao trùm HTTP embedding call và database write.

Một cách tổ chức hợp lý là:

- Gọi embedding provider ngoài transaction database.
- Sau khi có vector, bắt đầu transaction ngắn để ghi vector cùng trạng thái persistence cần thiết.
- Commit transaction.
- Cập nhật checkpoint job theo một thiết kế có thể đối soát nếu checkpoint và vector record ở hai nơi khác nhau.

Ví dụ với transaction manager của Spring cho phần persistence do ứng dụng quản lý:

```java
import org.springframework.transaction.support.TransactionTemplate;

public class TransactionalVectorWriter {

    private final TransactionTemplate transactionTemplate;
    private final VectorRecordRepository repository;

    public void persist(List<EmbeddedChunk> chunks) {
        transactionTemplate.executeWithoutResult(status ->
                repository.upsertBatch(chunks));
    }
}
```

Đoạn code giả định repository và transaction manager cùng tham gia một transaction database. Không đặt lời gọi embedding provider bên trong transaction dài; điều đó giữ connection và lock trong lúc chờ mạng, làm giảm khả năng phục vụ tải đồng thời.

Nếu checkpoint nằm ở database khác với vector store, hai thao tác commit vẫn không nguyên tử. Khi đó cần outbox, reconciliation hoặc trạng thái `UNKNOWN` để khôi phục khi một bên thành công còn bên kia chưa cập nhật.

## 8. Dùng ID ổn định và idempotency key

Retry an toàn cần một cách nhận diện cùng một đơn vị công việc qua nhiều lần chạy. ID chunk nên được xác định từ nguồn, version, generation và vị trí logic; không tạo UUID ngẫu nhiên mới ở mỗi lần retry.

Một idempotency key có thể được tạo từ:

```text
idempotencyKey = hash(
    sourceId + sourceVersion + generationId + chunkIdentity
)
```

Nếu embedding configuration thay đổi, có thể thêm `embeddingConfigHash` vào key hoặc tạo generation mới. Cách chọn phụ thuộc chính sách lưu phiên bản vector.

Các nguyên tắc:

- Cùng một source version và generation phải tạo ra cùng chunk ID.
- Retry không được tạo một bản ghi logic mới chỉ vì worker chạy lại.
- Upsert phải thay thế đúng bản ghi cùng ID nếu backend hỗ trợ semantics đó.
- Nếu backend không hỗ trợ upsert, cần dùng cơ chế kiểm tra và ghi có kiểm soát.
- Không dùng hash nội dung đơn lẻ làm ID nếu hai vị trí khác nhau có thể chứa cùng đoạn text nhưng cần được quản lý độc lập.

`VectorStore` hỗ trợ thêm và xóa document qua abstraction chung, nhưng cách adapter xử lý ID đã tồn tại phụ thuộc implementation. Phải xác minh semantics của backend trước khi dựa vào upsert để bảo đảm idempotency.

## 9. Phục hồi khi kết quả ghi ở trạng thái UNKNOWN

Trường hợp khó nhất là client timeout trong lúc ghi. Có thể database đã commit, hoặc chưa commit. Không nên retry ngay bằng ID mới.

Quy trình đối soát:

1. Đánh dấu item là `UNKNOWN` và giữ lại ID, content hash, embedding config hash cùng batch/run ID.
2. Truy vấn vector store theo ID ổn định hoặc qua repository quản lý để kiểm tra bản ghi.
3. Nếu bản ghi tồn tại và fingerprint khớp, chuyển item thành `STORED`.
4. Nếu bản ghi tồn tại nhưng fingerprint khác, không ghi đè mù; kiểm tra version/generation và xử lý conflict.
5. Nếu xác nhận bản ghi chưa tồn tại, đưa item về `READY_TO_WRITE` để thử lại.
6. Nếu backend không thể xác định chắc chắn, giữ trạng thái `UNKNOWN`, retry đối soát sau hoặc yêu cầu xử lý vận hành.

Không phải mọi `VectorStore` đều có API đọc theo ID. Có thể cần repository riêng hoặc API của vector database để xác minh. Nếu không có cách kiểm tra, thiết kế ID và upsert idempotent trở nên quan trọng hơn.

## 10. Xử lý batch có một phần tử lỗi

Giả sử batch có 20 chunk. Provider hoặc vector store báo lỗi nhưng không cho biết chính xác phần tử gây lỗi. Một chiến lược là giảm kích thước batch để cô lập lỗi.

Các cách xử lý:

- **Retry nguyên batch:** chỉ phù hợp khi lỗi chắc chắn tạm thời và thao tác idempotent.
- **Chia đôi batch (binary split):** nếu batch lỗi do một phần tử không hợp lệ, chia batch làm hai để tìm nhóm lỗi.
- **Fallback từng item:** khi batch nhỏ đến mức không thể chia tiếp, thử từng chunk và đánh dấu item lỗi riêng.
- **Bỏ qua có kiểm soát:** chỉ áp dụng nếu nghiệp vụ cho phép một số tài liệu không bắt buộc; phải ghi nhận item bị bỏ qua.
- **Dead-letter:** chuyển item lỗi vĩnh viễn sang hàng chờ điều tra, không chặn các item độc lập.

Ví dụ thuật toán chia batch:

```text
process(batch):
  try:
    write(batch)
    mark all items STORED
  catch retryable error:
    retry batch with backoff if idempotent
  catch item-specific or unknown error:
    if size(batch) > 1:
      split batch into left and right
      process(left)
      process(right)
    else:
      classify single item
      retry, verify, or send to dead-letter
```

Không dùng binary split vô hạn cho mọi loại lỗi. Lỗi credential, schema, dimension hoặc database unavailable là lỗi hệ thống; chia nhỏ batch không giải quyết được nguyên nhân và chỉ làm tăng tải.

## 11. Retry theo loại lỗi và backoff

Retry policy nên phân loại lỗi trước khi quyết định thử lại.

| Lỗi | Phân loại | Hành động |
|---|---|---|
| HTTP 429 / quota tạm thời | Retryable | Tôn trọng `Retry-After`, backoff và giảm concurrency |
| HTTP 5xx từ provider | Thường retryable | Exponential backoff có jitter, giới hạn số lần |
| Timeout, mất kết nối | Có thể `UNKNOWN` | Đối soát trước khi ghi lại |
| Input vượt token limit | Permanent với input hiện tại | Chia chunk hoặc đưa dead-letter |
| Credential invalid | Configuration failure | Dừng retry nhanh, cảnh báo vận hành |
| Dimension mismatch | Configuration/schema failure | Dừng job và sửa model/schema |
| Metadata không hợp lệ | Data failure | Cách ly item lỗi và ghi lý do |
| Database deadlock | Thường retryable | Retry transaction nhỏ với backoff |
| Schema/table missing | Configuration/migration failure | Dừng ghi và sửa migration |

Một retry policy cần có:

- Số lần thử tối đa.
- Exponential backoff và jitter.
- Deadline tổng của job.
- Tôn trọng hướng dẫn retry từ provider nếu có.
- Giới hạn concurrency để retry không tạo cơn bão request.
- Phân biệt lỗi item và lỗi toàn hệ thống.

Không retry vô hạn. Khi vượt giới hạn, ghi trạng thái và chuyển item sang dead-letter hoặc trạng thái chờ vận hành.

## 12. Dead-letter queue cho lỗi không thể tự phục hồi

Dead-letter queue (DLQ) giữ các item đã vượt retry policy hoặc gặp lỗi cần can thiệp. Một record DLQ nên lưu:

- `sourceId`, `sourceVersion`, `chunkId`, `generationId`.
- `jobId`, `batchId`, `attemptCount`.
- `errorCode`, `errorCategory`, thời điểm lỗi gần nhất.
- Fingerprint của text/config để đối chiếu.
- Tham chiếu tới nguồn dữ liệu hoặc artifact đã được bảo vệ.
- Trạng thái xử lý và người/worker tiếp nhận.

Không cần sao chép raw document text vào DLQ nếu nội dung có thể nhạy cảm; lưu ID hoặc tham chiếu an toàn thường đủ để tái tạo. Khi sửa lỗi, operator có thể đưa item trở lại queue với cùng idempotency key hoặc tạo version/generation mới tùy nguyên nhân.

DLQ không phải nơi bỏ quên dữ liệu. Cần có dashboard về số item, tuổi item, loại lỗi và tỷ lệ phục hồi; đặt SLA xử lý cho lỗi ảnh hưởng tài liệu quan trọng.

## 13. Giữ kết quả đã ghi khi một phần lô thất bại

Một quy tắc quan trọng: không xóa các chunk đã lưu thành công chỉ vì một chunk khác trong cùng job thất bại.

Ví dụ, tài liệu có 50 chunk; 47 chunk đã được ghi, 2 chunk đang retry và 1 chunk lỗi dữ liệu. Có thể giữ 47 chunk đã ghi trong vùng staging/generation chưa active, tiếp tục retry 2 chunk và xử lý DLQ cho chunk còn lại. Chỉ khi chính sách cho phép partial availability mới chuyển generation thành active với danh sách chunk đủ điều kiện.

Nếu đang cập nhật một tài liệu đã có phiên bản active, nên giữ generation cũ cho tới khi generation mới hoàn tất hoặc đạt điều kiện chấp nhận. Tránh xóa generation cũ trước khi dữ liệu mới đã được xác minh.

Với tài liệu mà mọi chunk đều bắt buộc để bảo đảm ngữ nghĩa, chỉ chuyển active khi toàn bộ chunk bắt buộc đã `STORED`. Với tài liệu có thể chấp nhận thiếu một số phần, cần định nghĩa rõ điều kiện completeness, ví dụ tỷ lệ chunk bắt buộc hoặc danh sách section trọng yếu.

## 14. Dùng generation để tránh trạng thái trộn lẫn

Khi ingest một phiên bản mới của tài liệu, có thể ghi vào generation mới thay vì sửa trực tiếp generation đang phục vụ.

Quy trình:

1. Giữ generation A ở trạng thái `ACTIVE`.
2. Tạo generation B ở trạng thái `BUILDING`.
3. Ghi từng chunk vào B và cập nhật checkpoint độc lập.
4. Retry item lỗi và xác minh item `UNKNOWN`.
5. Đánh giá completeness và chạy smoke search.
6. Chuyển B thành `ACTIVE` bằng một thao tác cutover có kiểm soát.
7. Giữ A trong thời gian rollback.
8. Xóa A sau khi hết thời gian lưu giữ.

```mermaid
flowchart TD
    A["Generation A ACTIVE"] --> B["Tạo Generation B BUILDING"]
    B --> C["Ghi batch và checkpoint từng chunk"]
    C --> D{"Còn item chưa hoàn tất?"}
    D -- "Có" --> E["Retry / verify UNKNOWN / DLQ"]
    E --> C
    D -- "Không" --> F["Kiểm tra completeness và smoke search"]
    F --> G{"Đạt chính sách?"}
    G -- "Không" --> H["Giữ A, sửa hoặc hủy B"]
    G -- "Có" --> I["Cutover B thành ACTIVE"]
    I --> J["Giữ A để rollback"]
    J --> K["Dọn A theo retention"]
```

Nếu dùng một bảng chung, mọi query phải lọc đúng generation active. Nếu dùng bảng/collection riêng, routing service phải chuyển đồng nhất giữa các instance. Không để một phần instance đọc generation mới còn phần khác đọc generation cũ ngoài kế hoạch.

## 15. Lease và tránh hai worker xử lý cùng một item

Trong hệ thống nhiều worker, việc hai worker cùng lấy một chunk có thể gây ghi trùng hoặc cập nhật trạng thái sai. Có thể dùng lease có thời hạn:

- Worker claim item bằng thao tác atomic trong database.
- Lưu `leaseOwner` và `leaseUntil`.
- Worker gia hạn lease khi còn xử lý.
- Nếu worker chết, lease hết hạn và item được worker khác nhận.
- Trước khi ghi kết quả, worker xác nhận lease vẫn thuộc mình hoặc dùng version/fencing token.

Chỉ dùng lock trong bộ nhớ không đủ khi có nhiều instance. Database claim có thể dùng optimistic locking, `SELECT ... FOR UPDATE SKIP LOCKED` hoặc cơ chế queue tương ứng. Câu SQL và semantics phụ thuộc schema quản lý job.

Fencing token hoặc version counter giúp ngăn worker cũ ghi trạng thái sau khi lease đã được worker mới nhận. Nếu chỉ kiểm tra thời gian lease mà không có điều kiện version, worker cũ có thể hoàn tất muộn và ghi đè trạng thái mới.

## 16. Cập nhật checkpoint và vector record có thể lệch nhau

Nếu checkpoint và vector record nằm ở cùng PostgreSQL database, có thể thiết kế transaction bao trùm hai thay đổi khi dùng cùng transaction manager và cùng connection context. Nhưng nếu vector store là dịch vụ bên ngoài hoặc checkpoint ở database khác, không có transaction chung.

Khi không thể commit nguyên tử:

- Ghi ý định xử lý vào durable job/outbox trước khi gọi backend.
- Ghi vector bằng ID idempotent.
- Xác minh vector record.
- Cập nhật checkpoint thành `STORED`.
- Chạy reconciliation định kỳ để tìm các record có vector nhưng checkpoint chưa thành công và ngược lại.

Reconciliation nên là một tác vụ có giới hạn, có metric và có log. Không quét toàn bộ vector store quá thường xuyên nếu chi phí lớn; có thể giới hạn theo generation, run ID hoặc khoảng thời gian.

## 17. Ví dụ orchestration với trạng thái từng chunk

Ví dụ sau minh họa cách tách xử lý chunk và checkpoint. Các repository là abstraction của ứng dụng; chúng không phải API chuẩn Spring AI.

```java
enum ChunkStatus {
    PENDING,
    EMBEDDING,
    READY_TO_WRITE,
    WRITE_IN_PROGRESS,
    STORED,
    UNKNOWN,
    FAILED_RETRYABLE,
    DEAD_LETTER
}

record ChunkWork(
        String chunkId,
        String text,
        Map<String, Object> metadata,
        String contentHash,
        String embeddingConfigHash) {}

interface ChunkCheckpointRepository {
    boolean claim(String chunkId, String workerId);
    void markReadyToWrite(String chunkId, String contentHash);
    void markWriteInProgress(String chunkId);
    void markStored(String chunkId);
    void markUnknown(String chunkId, String errorCode);
    void markRetryable(String chunkId, String errorCode, Instant nextAttemptAt);
    void markDeadLetter(String chunkId, String errorCode);
}
```

Một worker có thể xử lý từng chunk như sau:

```java
void process(ChunkWork work) {
    if (!checkpointRepository.claim(work.chunkId(), workerId)) {
        return;
    }

    try {
        checkpointRepository.markReadyToWrite(
                work.chunkId(), work.contentHash());
        checkpointRepository.markWriteInProgress(work.chunkId());

        vectorStore.add(List.of(toDocument(work)));

        checkpointRepository.markStored(work.chunkId());
    }
    catch (TimeoutException ex) {
        checkpointRepository.markUnknown(
                work.chunkId(), "VECTOR_WRITE_TIMEOUT");
    }
    catch (RetryableIngestionException ex) {
        checkpointRepository.markRetryable(
                work.chunkId(), "TEMPORARY_FAILURE", nextAttempt());
    }
    catch (Exception ex) {
        checkpointRepository.markDeadLetter(
                work.chunkId(), classify(ex));
    }
}
```

Đây là pseudocode định hướng; `TimeoutException`, `RetryableIngestionException`, `Instant`, `List`, `VectorStore`, `toDocument`, `nextAttempt` và `classify` cần được định nghĩa/import theo ứng dụng. Quan trọng là timeout của `vectorStore.add` được đánh dấu `UNKNOWN`, không khẳng định chắc chắn chưa ghi. Trước khi retry, worker phục hồi phải xác minh record theo `chunkId` và fingerprint.

Trong triển khai thật, chỉ đánh dấu `STORED` sau khi thao tác ghi được xác nhận hoặc đã đối soát. Nếu `VectorStore.add` trả về bình thường nhưng adapter có xử lý bất đồng bộ, cần xác minh điều kiện hoàn tất của adapter đó.

## 18. Đo lường và cảnh báo khả năng phục hồi

Các metric hữu ích cho ingestion reliability:

| Metric | Ý nghĩa |
|---|---|
| `ingestion.jobs.succeeded` | Số job hoàn tất |
| `ingestion.jobs.partial` | Số job còn item chưa hoàn tất |
| `ingestion.chunks.stored` | Số chunk đã xác nhận lưu |
| `ingestion.chunks.unknown` | Số chunk có kết quả ghi chưa rõ |
| `ingestion.chunks.retry` | Số chunk đang chờ retry |
| `ingestion.chunks.dead_letter` | Số chunk chuyển DLQ |
| `ingestion.retry.attempts` | Số lần retry theo loại lỗi |
| `ingestion.reconciliation.mismatch` | Số sai lệch giữa checkpoint và backend |
| `ingestion.recovery.duration` | Thời gian phục hồi job |

Dashboard nên hiển thị tuổi của item `UNKNOWN`, số item retry quá lâu, tỷ lệ batch thất bại và số chunk đã lưu so với tổng chunk dự kiến. Cảnh báo nên ưu tiên các item ảnh hưởng tới generation đang active hoặc tài liệu có mức độ quan trọng cao.

Không dùng `chunkId`, `sourceId`, `jobId` hoặc `traceId` làm metric tag có cardinality cao. Các định danh này phù hợp hơn trong log hoặc trace có kiểm soát. Không ghi raw document text, secret hoặc metadata nhạy cảm vào log lỗi.

## 19. Kiểm thử phục hồi và partial failure

Không chỉ kiểm thử trường hợp mọi thứ thành công. Cần chủ động mô phỏng lỗi ở từng failure boundary:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Provider từ chối một input quá dài | Item được cách ly; chunk khác tiếp tục |
| Provider trả 429 | Backoff, giảm tốc độ và retry có giới hạn |
| Embedding xong nhưng database lỗi | Item giữ trạng thái chờ ghi; không tạo duplicate khi retry |
| Database commit nhưng client timeout | Item chuyển `UNKNOWN`, đối soát theo ID trước retry |
| Worker chết sau khi ghi nhưng trước checkpoint | Worker mới xác minh record rồi cập nhật `STORED` |
| Một item trong batch không hợp lệ | Chia batch hoặc xử lý item riêng; giữ kết quả đã ghi |
| Hai worker claim cùng chunk | Chỉ một worker có lease/fencing token hợp lệ |
| Checkpoint database tạm thời unavailable | Không tuyên bố job thành công; reconciliation xử lý lệch trạng thái |
| Generation mới thiếu chunk bắt buộc | Không cutover generation mới |
| DLQ item được sửa và phát lại | Cùng ID/version được xử lý idempotent hoặc tạo generation mới có chủ đích |

Integration test nên dùng vector store/backend test thực tế để xác minh semantics ID, upsert, delete và transaction. Mock chỉ phù hợp để kiểm tra quyết định retry và state transition; mock không chứng minh database đã commit hay adapter có atomicity.

## 20. Những lỗi thiết kế thường gặp

- **Đánh dấu cả batch thành công sau một lần gọi:** bỏ sót item lỗi hoặc kết quả ghi chưa xác định.
- **Retry toàn batch bằng ID mới:** tạo duplicate cho các chunk đã ghi.
- **Coi timeout là chắc chắn thất bại:** có thể ghi trùng khi backend đã commit.
- **Chỉ lưu checkpoint trong RAM:** mất trạng thái khi worker restart.
- **Đặt transaction bao quanh HTTP embedding call:** giữ connection/lock quá lâu và không tạo transaction phân tán thực sự.
- **Xóa dữ liệu cũ trước khi generation mới hoàn tất:** có thể làm mất kết quả tìm kiếm đang hoạt động.
- **Không có dead-letter queue:** item lỗi vĩnh viễn bị retry mãi hoặc biến mất khỏi theo dõi.
- **Không giới hạn retry/concurrency:** tạo retry storm và làm backend quá tải.
- **Giả định mọi VectorStore có cùng upsert/transaction semantics:** adapter khác nhau có thể xử lý ID và batch khác nhau.
- **Không đối soát checkpoint với vector store:** trạng thái quản lý và dữ liệu thực tế dần lệch nhau.

## 21. Checklist triển khai

- [ ] Có job ID và chunk ID ổn định theo source/version/generation.
- [ ] Có trạng thái bền vững cho từng chunk, không chỉ trạng thái batch.
- [ ] Phân biệt `FAILED_RETRYABLE`, `FAILED_PERMANENT` và `UNKNOWN`.
- [ ] Checkpoint được lưu trước/sau các failure boundary quan trọng.
- [ ] Worker claim item bằng lease hoặc cơ chế concurrency an toàn.
- [ ] Retry có backoff, jitter, giới hạn số lần và deadline.
- [ ] Thao tác ghi có semantics idempotent đã được xác minh.
- [ ] Kết quả `UNKNOWN` được đối soát theo ID/fingerprint trước retry.
- [ ] Transaction chỉ bao trùm các thao tác cùng resource manager.
- [ ] Có DLQ và quy trình phát lại item sau khi sửa lỗi.
- [ ] Giữ lại kết quả đã ghi; không xóa generation active trước cutover.
- [ ] Có reconciliation giữa checkpoint và vector backend.
- [ ] Có metrics, logs và cảnh báo cho retry, unknown, DLQ và recovery time.
- [ ] Có test mô phỏng worker crash, timeout sau commit và lỗi một phần.

## 22. Quy trình xử lý một batch thất bại một phần

1. Chia batch thành các chunk có ID ổn định và lưu trạng thái `PENDING`.
2. Worker claim từng chunk bằng lease, ghi nhận `IN_PROGRESS`.
3. Tạo embedding và lưu trạng thái `READY_TO_WRITE` khi thành công.
4. Ghi vector bằng ID idempotent, đánh dấu `WRITE_IN_PROGRESS` trước thao tác.
5. Khi ghi thành công, xác nhận record và chuyển chunk thành `STORED`.
6. Khi timeout hoặc mất kết nối, chuyển chunk thành `UNKNOWN` và đối soát trước retry.
7. Khi lỗi tạm thời, retry theo backoff; khi lỗi dữ liệu/cấu hình, đưa vào DLQ.
8. Giữ nguyên các chunk đã `STORED`; chỉ xử lý lại item chưa hoàn tất.
9. Chỉ đánh dấu job/generation hoàn tất khi đạt điều kiện completeness đã định nghĩa.
10. Chuyển generation mới thành active sau smoke test; giữ generation cũ để rollback.
11. Chạy reconciliation định kỳ để phát hiện sai lệch giữa checkpoint và vector store.

Độ tin cậy của ingestion không đến từ việc retry mọi lỗi, mà từ khả năng biết chính xác phần nào đã hoàn tất và phục hồi phần còn lại. Với Spring AI, `EmbeddingModel` và `VectorStore` cung cấp các thao tác cốt lõi, còn ứng dụng cần bổ sung checkpoint, ID ổn định, retry policy và reconciliation phù hợp với semantics của backend. Khi phân biệt rõ thất bại chắc chắn với kết quả chưa rõ, bảo toàn các chunk đã ghi và chỉ cutover generation khi đạt điều kiện, pipeline có thể phục hồi sau lỗi một phần mà không làm mất dữ liệu hoặc tạo duplicate.

## Tài liệu tham khảo

- [Spring AI – VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – EmbeddingModel API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL – Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html)
- [AWS Builders' Library – Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
