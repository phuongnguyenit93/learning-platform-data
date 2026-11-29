# Điều chỉnh lô ghi, kết nối JDBC và tài nguyên PostgreSQL

Trong ứng dụng Spring AI sử dụng PGvector, quá trình nạp dữ liệu phải phối hợp nhiều lớp tài nguyên: ứng dụng tạo Document và embedding, JDBC gửi lệnh ghi, connection pool cấp kết nối, còn PostgreSQL xử lý bảng, vector index, WAL, bộ nhớ và I/O đĩa. Nếu chỉ tăng số Document trong một lần gọi hoặc mở thêm kết nối, throughput có thể không tăng mà còn làm database quá tải.

Cách điều chỉnh hiệu quả là tách rõ kích thước lô ở từng lớp, giới hạn số tác vụ ghi đồng thời, giữ transaction ngắn và đo tải ở cả ứng dụng lẫn PostgreSQL. Spring AI cung cấp cấu hình PGvector như max-document-batch-size; Spring Boot quản lý DataSource và connection pool; PostgreSQL cung cấp các thống kê để xác định bottleneck.

Bài viết tập trung vào cách điều chỉnh batch write, quản lý JDBC connection pool và sử dụng tài nguyên PostgreSQL khi lưu embedding bằng Spring AI PGvector. Mục tiêu là đạt throughput ổn định, kiểm soát bộ nhớ và độ trễ, đồng thời duy trì khả năng truy xuất trong lúc ingestion.

## 1. Luồng ghi dữ liệu từ Spring AI xuống PostgreSQL

Khi ứng dụng gọi VectorStore.add(List<Document>), luồng tổng quát gồm:

~~~text
Nguồn tài liệu
     |
     v
Document / Chunk
     |
     v
EmbeddingModel
Tạo vector theo token batch
     |
     v
PgVectorStore
Chuẩn bị câu lệnh ghi
     |
     v
JdbcTemplate
     |
     v
DataSource / HikariCP
Cấp JDBC Connection
     |
     v
PostgreSQL + pgvector
     |
     +--> Bảng vector_store
     +--> Metadata
     +--> Vector index
     +--> WAL / Checkpoint
~~~

Mỗi thành phần có giới hạn riêng:

- EmbeddingModel chịu giới hạn số token, số input, request rate và concurrency của provider.
- PgVectorStore có giới hạn số Document xử lý trong một batch.
- Ứng dụng quyết định số Document giữ trong buffer và số batch chạy đồng thời.
- HikariCP giới hạn số JDBC connection được mở tới database.
- PostgreSQL bị giới hạn bởi CPU, bộ nhớ, dung lượng đĩa, IOPS, WAL và khả năng cập nhật index.

Một batch lớn có thể giảm overhead gọi hàm và round-trip, nhưng cũng làm tăng bộ nhớ tạm, thời gian xử lý và lượng công việc dồn vào database. Một pool lớn có thể cấp nhiều kết nối hơn, nhưng PostgreSQL phải xử lý nhiều session đồng thời. Vì vậy, cần điều chỉnh cả pipeline thay vì chỉ thay một con số.

## 2. Phân biệt các loại batch

Một lỗi thiết kế phổ biến là coi mọi tham số batch đều có cùng ý nghĩa. Trong pipeline PGvector có ít nhất bốn giới hạn:

| Lớp | Tham số | Đơn vị | Mục đích |
|---|---|---|---|
| Nguồn dữ liệu | Source page size | File hoặc bản ghi | Giới hạn lượng nguồn lấy về mỗi lượt |
| Embedding | BatchingStrategy | Token/input | Không vượt giới hạn đầu vào của embedding model |
| PGvector | max-document-batch-size | Document | Giới hạn số Document xử lý trong một batch của store |
| Ứng dụng | Write batch size | Document hoặc token ước tính | Giới hạn buffer và kích thước mỗi lần gọi add |

Ví dụ, ứng dụng đọc 40 file mỗi lượt. Mỗi file được chia thành các chunk 400 token. EmbeddingModel gom input theo token limit. Ứng dụng gom tối đa 128 Document cho một lần gọi VectorStore, còn PGvector được cấu hình không xử lý quá 256 Document trong một batch nội bộ.

Các giới hạn này bổ sung cho nhau:

- Source page size kiểm soát dữ liệu đầu vào đang chờ.
- BatchingStrategy kiểm soát request tới embedding provider.
- max-document-batch-size kiểm soát số Document trong batch PGvector.
- Write batch size kiểm soát lượng dữ liệu ứng dụng gửi xuống VectorStore.

**max-document-batch-size không phải giới hạn token của embedding model và cũng không phải số JDBC connection.**

## 3. Cấu hình max-document-batch-size của PGvector

Spring AI PGvector có thuộc tính:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        max-document-batch-size: 256
~~~

Thuộc tính này xác định số Document tối đa được xử lý trong một batch. Tài liệu Spring AI hiện hành công bố mặc định là 10.000 Document. Đây là giới hạn mặc định của implementation, không phải khuyến nghị rằng mọi ứng dụng nên ghi 10.000 Document mỗi lần.

Có thể bắt đầu với một giá trị thấp hơn, chẳng hạn 64, 128 hoặc 256 Document, rồi đo throughput, bộ nhớ và độ trễ trên môi trường thật. Giá trị phù hợp phụ thuộc vào:

- Độ dài trung bình của Document.
- Số chiều embedding.
- Kích thước metadata.
- Tốc độ embedding provider.
- Cấu hình index của PGvector.
- CPU, RAM và I/O của PostgreSQL.
- Số writer đồng thời.
- Ngân sách thời gian của một batch.

Khi cấu hình bằng builder, API PGvector có tùy chọn tương ứng:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .dimensions(1536)
        .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
        .indexType(PgVectorStore.PgIndexType.HNSW)
        .maxDocumentBatchSize(256)
        .initializeSchema(false)
        .build();
}
~~~

Tên enum và builder option cần được đối chiếu với release Spring AI mà dự án đang dùng. Dimension trong ví dụ chỉ minh họa; phải khớp với vector thực tế do EmbeddingModel tạo ra và schema của bảng.

Nếu ứng dụng dùng Spring Boot auto-configuration, nên cấu hình property thay vì tự tạo thêm một PgVectorStore bean không cần thiết. Chỉ chọn một cách cấu hình rõ ràng để tránh nhiều bean VectorStore hoặc nhiều cấu hình schema cạnh tranh nhau.

## 4. Chọn kích thước batch phù hợp

### 4.1. Batch quá nhỏ

Batch nhỏ có một số lợi ích:

- Mỗi lần ghi ít dữ liệu, dễ giới hạn bộ nhớ.
- Transaction thường ngắn hơn.
- Lỗi của một batch ảnh hưởng đến ít Document.
- Có thể điều tiết tốc độ theo khả năng database.

Nhưng batch quá nhỏ làm tăng số lần gọi VectorStore, số lần lấy connection, số round-trip và overhead xử lý. Nếu mỗi lần chỉ ghi một vài Document, database có thể dành nhiều thời gian cho chi phí cố định thay vì ghi dữ liệu hữu ích.

### 4.2. Batch quá lớn

Batch lớn có thể giảm overhead trên mỗi Document và tận dụng tốt hơn một lượt ghi. Tuy nhiên, nó cũng có thể:

- Giữ nhiều Document, metadata và vector tạm trong heap.
- Tạo request embedding lớn hoặc vượt token limit nếu batching không được cấu hình đúng.
- Kéo dài thời gian ghi và thời gian transaction.
- Tạo lượng WAL lớn trong một khoảng ngắn.
- Tăng áp lực lên index và cache.
- Khi lỗi xảy ra, việc xác định phần nào đã ghi thành công phức tạp hơn.

Batch lớn không đảm bảo throughput cao hơn. Nếu PostgreSQL đã bão hòa CPU hoặc I/O, tăng batch có thể chỉ làm queue và latency tăng.

### 4.3. Chọn batch theo cả số Document và token

Số Document không phản ánh đầy đủ kích thước batch. Một batch 100 Document ngắn có thể nhẹ hơn 100 Document chứa các đoạn văn bản dài.

Ứng dụng có thể flush khi đạt một trong hai điều kiện:

- Số Document đạt giới hạn.
- Tổng token ước tính đạt ngân sách.

Ví dụ:

~~~yaml
app:
  ingestion:
    write-batch-max-documents: 128
    write-batch-max-tokens: 48000
    max-concurrent-writers: 2
~~~

Đây là cấu hình minh họa. Token counter nên tương thích với tokenizer của model hoặc dùng ước lượng bảo thủ. Một tài liệu vượt giới hạn đầu vào phải được chia nhỏ trước khi đưa vào batch.

### 4.4. Ước lượng bộ nhớ batch

Có thể ước lượng phần bộ nhớ dành cho batch:

\[
M_{\text{batch}} \approx
B \times (M_{\text{text}} + M_{\text{metadata}} + M_{\text{vector}} + M_{\text{object}})
\]

Trong đó:

- \(B\) là số Document trong batch.
- \(M_{\text{text}}\) là bộ nhớ nội dung văn bản.
- \(M_{\text{metadata}}\) là bộ nhớ metadata.
- \(M_{\text{vector}}\) là bộ nhớ vector nếu ứng dụng giữ vector trong heap.
- \(M_{\text{object}}\) là overhead của object, collection và buffer.

Đây chỉ là mô hình gần đúng. Chuỗi Java, bản sao danh sách, buffer serialization và implementation của VectorStore có thể làm bộ nhớ thực tế cao hơn.

Không nên chỉ dựa trên kích thước file hoặc số Document để đặt batch. Hãy quan sát heap usage, GC pause và thời gian ghi ở các kích thước khác nhau.

## 5. BatchingStrategy của EmbeddingModel là lớp riêng

Spring AI có BatchingStrategy để chia danh sách Document thành các nhóm phù hợp với giới hạn token của embedding model. Cơ chế này giải quyết giới hạn đầu vào của model, trong khi max-document-batch-size của PGvector giới hạn số Document xử lý trong batch lưu trữ.

Hai lớp này không thay thế nhau:

~~~text
List<Document>
      |
      v
Embedding BatchingStrategy
Chia theo token limit
      |
      v
EmbeddingModel
Tạo vector
      |
      v
PgVectorStore batch
Giới hạn theo số Document
      |
      v
JDBC / PostgreSQL
~~~

Nếu một Document riêng lẻ vượt giới hạn token của model, chỉ chia danh sách thành batch nhỏ hơn cũng không giải quyết được. Cần chunk nội dung đó trước khi embedding. Không nên dựa vào auto-truncation nếu phần cuối tài liệu có thể chứa thông tin quan trọng.

Khi điều chỉnh batch, hãy ghi nhận cả số Document và tổng token thực tế. Nếu embedding provider là bottleneck, thay đổi kích thước batch PGvector có thể không cải thiện tốc độ tổng thể.

## 6. Ghi theo lô có giới hạn trong ứng dụng

Không nên đọc toàn bộ corpus vào một List rồi mới gọi VectorStore. Hãy dùng nguồn đọc theo trang hoặc iterator, gom một batch hữu hạn và ghi ngay khi đủ điều kiện.

Ví dụ dưới đây dùng Iterable phát Document từng phần. Iterable này phải thực sự đọc lười hoặc lấy dữ liệu theo cursor; nếu nó được tạo từ một danh sách toàn bộ corpus thì bộ nhớ vẫn không được giới hạn.

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class PgvectorBatchWriter {

    private static final int BATCH_SIZE = 128;

    private final VectorStore vectorStore;

    public PgvectorBatchWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void write(Iterable<Document> source) {
        List<Document> batch = new ArrayList<>(BATCH_SIZE);

        for (Document document : source) {
            batch.add(document);

            if (batch.size() >= BATCH_SIZE) {
                flush(batch);
            }
        }

        if (!batch.isEmpty()) {
            flush(batch);
        }
    }

    private void flush(List<Document> batch) {
        vectorStore.add(List.copyOf(batch));
        batch.clear();
    }
}
~~~

Ví dụ chỉ minh họa giới hạn số Document. Trong production, có thể bổ sung giới hạn tổng token, checkpoint, retry và ID ổn định. Nếu một batch ghi lỗi, cần lưu batch ID và trạng thái để xử lý lại an toàn.

Lưu ý rằng DocumentReader.read() thường trả về List<Document>. Nếu reader đã nạp toàn bộ file hoặc toàn bộ nguồn vào bộ nhớ, việc flush từng batch sau đó chỉ giới hạn buffer ghi, không giới hạn bộ nhớ của giai đoạn đọc. Với file lớn, cần reader theo trang, parser streaming hoặc giới hạn kích thước từng nguồn.

## 7. Quản lý JDBC Connection Pool

### 7.1. JDBC connection là tài nguyên hữu hạn

PgVectorStore sử dụng JdbcTemplate để làm việc với PostgreSQL. JdbcTemplate lấy connection thông qua DataSource và trả connection về pool sau khi thao tác kết thúc.

Spring Boot thường tự cấu hình HikariCP khi ứng dụng có dependency JDBC phù hợp. HikariCP tái sử dụng các connection đã mở để tránh chi phí tạo kết nối mới cho từng thao tác.

Các khái niệm chính:

| Thuộc tính | Ý nghĩa |
|---|---|
| maximumPoolSize | Số connection tối đa trong pool, gồm cả idle và đang sử dụng |
| minimumIdle | Số connection idle tối thiểu mà pool cố duy trì |
| connectionTimeout | Thời gian tối đa chờ lấy connection trước khi timeout |
| maxLifetime | Tuổi tối đa của một connection trong pool |
| idleTimeout | Thời gian connection idle có thể tồn tại trước khi bị loại bỏ, khi cấu hình pool cho phép |
| leakDetectionThreshold | Ngưỡng phát hiện connection bị giữ quá lâu để hỗ trợ điều tra |

Một pool lớn hơn không đồng nghĩa database xử lý nhanh hơn. Mỗi connection đang hoạt động tiêu thụ tài nguyên backend và có thể làm tăng cạnh tranh CPU, bộ nhớ, lock và I/O.

### 7.2. Cấu hình HikariCP trong Spring Boot

Ví dụ cấu hình:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app_user
    hikari:
      pool-name: pgvectorPool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
      max-lifetime: 1800000
  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        max-document-batch-size: 256
        initialize-schema: false
~~~

Các con số pool trong ví dụ chỉ là điểm bắt đầu cho môi trường thử nghiệm. Không dùng chúng như giá trị mặc định cho production. Mật khẩu database nên được cấp qua secret manager hoặc cấu hình môi trường an toàn.

connection-timeout là thời gian chờ lấy connection từ pool; nó không phải query timeout. Nếu câu SQL chạy quá lâu, cần quản lý timeout truy vấn riêng.

max-lifetime nên được đặt phù hợp với giới hạn tuổi kết nối của database proxy hoặc hạ tầng mạng, để pool loại connection cũ trước khi chúng bị hạ tầng đóng bất ngờ.

### 7.3. Ước lượng tổng số connection

Cần tính tổng connection của tất cả instance, không chỉ một JVM:

\[
C_{\text{total}} =
R \times P +
C_{\text{jobs}} +
C_{\text{other}} +
C_{\text{admin}}
\]

Trong đó:

- \(R\) là số replica ứng dụng.
- \(P\) là maximumPoolSize mỗi replica.
- \(C_{\text{jobs}}\) là connection dành cho worker hoặc batch job khác.
- \(C_{\text{other}}\) là connection từ dịch vụ khác.
- \(C_{\text{admin}}\) là phần dự phòng cho quản trị, migration và giám sát.

Ví dụ, 3 replica với pool tối đa 8 có thể mở tổng cộng 24 connection, chưa tính job worker và dịch vụ khác. Tổng này phải nằm trong ngân sách connection của PostgreSQL và không chiếm hết chỗ dành cho quản trị hoặc failover.

### 7.4. Không đặt pool size bằng số thread

Nếu có 40 thread xử lý ingestion, không có nghĩa cần 40 JDBC connection. Nhiều thread có thể đang đọc file, gọi embedding API hoặc chờ queue mà không cần giữ connection database.

Nên xác định:

- Bao nhiêu writer có thể ghi đồng thời?
- Một writer giữ connection trong bao lâu?
- PostgreSQL có thể xử lý bao nhiêu transaction ghi đồng thời?
- Query retrieval cần bao nhiêu connection để giữ latency?
- Có job khác dùng chung DataSource không?

Nếu pool có nhiều thread chờ connection và PostgreSQL đã bão hòa CPU hoặc I/O, tăng maximumPoolSize có thể làm tình hình xấu hơn. Hãy giảm concurrency hoặc điều tiết batch trước khi tăng pool.

### 7.5. Tách tải ingestion và retrieval khi cần

Ingestion là workload ghi theo đợt; retrieval thường cần latency ổn định cho request người dùng. Nếu hai loại tải dùng chung một pool, một đợt ingest lớn có thể chiếm hết connection và làm truy vấn tìm kiếm phải chờ.

Có thể cân nhắc:

- Giới hạn số writer ingestion.
- Dùng queue có giới hạn để điều tiết batch.
- Dành đủ năng lực cho retrieval.
- Dùng pool hoặc DataSource riêng khi có lý do vận hành rõ ràng.
- Dùng database hoặc replica đọc riêng nếu kiến trúc và consistency cho phép.

Không nên tạo nhiều pool lớn mà không tính tổng connection. Hai pool trong cùng ứng dụng vẫn tiêu thụ cùng ngân sách PostgreSQL.

## 8. Transaction và thời gian giữ connection

Một job ingest lớn không nên chạy trong một transaction duy nhất kéo dài hàng phút hoặc hàng giờ. Transaction dài có thể:

- Giữ connection lâu.
- Giữ lock lâu hơn cần thiết.
- Làm tăng chi phí rollback khi lỗi.
- Kéo dài thời gian tồn tại của snapshot.
- Làm khó checkpoint và phục hồi theo từng đợt.

Nên chia công việc thành các batch có ranh giới hoàn tất rõ ràng. Mỗi batch cần có trạng thái, số Document, thời gian bắt đầu/kết thúc và cách retry.

### 8.1. Không giữ transaction khi chờ embedding provider

Embedding API là thao tác mạng có độ trễ và có thể retry. Nếu một transaction JDBC được mở trước khi gọi provider rồi giữ trong suốt thời gian chờ, connection có thể bị chiếm dụng dù PostgreSQL không thực hiện công việc.

Với pipeline tự điều phối, nên tách bước tạo embedding khỏi phần ghi database khi API và kiến trúc cho phép. Khi đã có vector, thực hiện thao tác ghi trong một transaction ngắn phù hợp.

Khi dùng VectorStore.add(), implementation có thể quản lý việc gọi EmbeddingModel và JDBC nội bộ. Không nên bọc toàn bộ job hoặc một quy trình nhiều phút bằng @Transactional nếu chưa hiểu rõ transaction boundary của implementation và thời điểm connection được lấy.

### 8.2. Chọn commit boundary

Một batch quá lớn làm transaction dài; batch quá nhỏ tạo nhiều lần commit. Hãy thử các kích thước khác nhau và đo:

- Thời gian ghi mỗi batch.
- Thời gian chờ connection.
- Số row ghi thành công.
- WAL được tạo ra.
- Lock wait và deadlock.
- Khả năng retry sau lỗi.

Nếu một lần gọi ghi nhiều nhóm con, cần biết implementation có thể ghi một phần trước khi lỗi hay không. Không giả định mọi VectorStore adapter đều có cùng semantics transaction.

### 8.3. Idempotency khi retry

Một tình huống có thể xảy ra là PostgreSQL đã ghi vector nhưng ứng dụng mất kết nối trước khi nhận xác nhận. Ứng dụng không biết batch đã commit hay chưa và có thể gửi lại.

Để tránh tạo bản ghi trùng, hãy dùng ID ổn định cho Document/chunk. PgVectorStore ở các phiên bản hỗ trợ upsert có thể thay thế row có cùng ID bằng thao tác upsert. API này nhận các Document đã có embedding, vì vậy ứng dụng cần tạo vector trước và xác minh đúng API của release đang sử dụng.

Không nên mặc định gọi add() nhiều lần với cùng nội dung sẽ tự ghi đè bản ghi cũ. Hành vi phụ thuộc ID và implementation.

## 9. Tài nguyên PostgreSQL cần theo dõi

### 9.1. CPU

CPU được dùng cho:

- Xử lý câu lệnh INSERT/UPDATE.
- Chuyển đổi và lưu vector.
- Kiểm tra ràng buộc và index.
- Cập nhật HNSW hoặc IVFFlat index.
- Truy vấn similarity và metadata filter.
- Vacuum, analyze và các tác vụ nền.

Nếu CPU PostgreSQL đã ở mức cao trong lúc ingestion, tăng writer concurrency có thể làm throughput không tăng. Hãy kiểm tra liệu embedding provider, ứng dụng hay database mới là bottleneck.

### 9.2. Bộ nhớ

Một số vùng bộ nhớ quan trọng:

- shared_buffers: cache dữ liệu dùng chung của PostgreSQL.
- work_mem: ngân sách cho từng thao tác sort/hash của query.
- maintenance_work_mem: ngân sách cho một số tác vụ bảo trì như tạo index và vacuum.
- Bộ nhớ của từng backend và extension.
- Cache của hệ điều hành.

work_mem không phải giới hạn tổng bộ nhớ của một session. Một query có thể có nhiều sort/hash operation, và nhiều session có thể chạy đồng thời. Vì vậy, tăng work_mem quá cao có thể làm tổng bộ nhớ vượt RAM khi nhiều truy vấn chạy cùng lúc.

maintenance_work_mem có thể ảnh hưởng đến tốc độ tạo index và vacuum, nhưng phải tính cả số tác vụ bảo trì đồng thời và tài nguyên còn lại của máy chủ.

Đối với HNSW, quá trình xây dựng và cập nhật graph index có thể sử dụng nhiều bộ nhớ. Theo dõi memory, CPU và thời gian tạo index khi corpus tăng.

### 9.3. Dung lượng đĩa và I/O

Một vector store không chỉ lưu vector. PostgreSQL còn lưu:

- Nội dung Document.
- Metadata.
- Primary key và các index khác.
- Vector index.
- WAL.
- Temporary files.
- Backup và dữ liệu replication.

Số chiều vector càng lớn thì dung lượng vector thô càng lớn. Mỗi lần cập nhật hoặc xóa có thể tạo thêm phiên bản row theo cơ chế MVCC, sau đó cần vacuum để thu hồi hoặc tái sử dụng không gian.

Theo dõi disk usage, IOPS, read/write latency, WAL growth và dung lượng còn trống. Một batch ghi nhanh có thể tạo áp lực I/O kéo dài sau khi ứng dụng đã gửi xong.

## 10. WAL, checkpoint và tác động của bulk write

PostgreSQL dùng Write-Ahead Logging (WAL) để ghi lại thay đổi trước khi dữ liệu được ghi xuống file dữ liệu. Việc thêm nhiều Document và cập nhật index tạo ra WAL.

Khi ingestion tăng tốc:

- WAL volume tăng.
- Checkpoint có thể xảy ra thường xuyên hơn nếu WAL đạt ngưỡng.
- Checkpoint cần flush dirty pages và tạo tải I/O.
- Replication có thể bị trễ nếu standby không theo kịp WAL.
- WAL archive hoặc disk có thể tăng nhanh.

Không nên tắt WAL hoặc giảm bảo đảm durability chỉ để tăng tốc ingestion production. Hãy đo WAL rate, checkpoint frequency, replication lag và dung lượng lưu trữ.

PostgreSQL có các tham số như max_wal_size, checkpoint_timeout và checkpoint_completion_target để điều tiết checkpoint. Đây là cấu hình cấp database cần được DBA điều chỉnh theo tải, thiết bị lưu trữ và yêu cầu durability. Không nên thay đổi chỉ vì một batch đang chậm mà chưa xác định nguyên nhân.

## 11. Vector index và chi phí cập nhật

PGvector hỗ trợ các kiểu index khác nhau. Hai lựa chọn thường gặp:

| Index | Đặc điểm | Tác động đến ingestion |
|---|---|---|
| HNSW | Thường cho chất lượng/hiệu năng truy vấn tốt; xây dựng chậm hơn và dùng nhiều bộ nhớ hơn IVFFlat | Mỗi lần ghi cần duy trì graph index; tạo index ban đầu có thể tốn tài nguyên |
| IVFFlat | Thường xây dựng nhanh hơn và dùng ít bộ nhớ hơn HNSW, nhưng trade-off tốc độ/recall khác | Cần đánh giá huấn luyện/index và chất lượng truy vấn theo dữ liệu |
| NONE | Không dùng ANN index; tìm kiếm exact scan | Ghi đơn giản hơn nhưng tìm kiếm có thể tốn kém khi dữ liệu lớn |

Nếu corpus đang được nạp lần đầu với khối lượng lớn, có thể benchmark hai phương án: tạo index trước khi ingest và tạo index sau khi bulk load. PostgreSQL thường có thể tạo index trên bảng đã có dữ liệu hiệu quả hơn cập nhật index theo từng row trong một số workload. Tuy nhiên, Spring AI schema initialization có thể tạo index khi khởi tạo; nếu muốn kiểm soát vòng đời index, cần quản lý schema bằng migration và quy trình DBA rõ ràng.

Không nên drop index trên bảng đang phục vụ production chỉ để tăng tốc ingestion. Trong thời gian index bị thiếu, retrieval có thể chậm hoặc không đạt yêu cầu. Hãy thử trên staging hoặc collection mới, đo thời gian tạo index và có kế hoạch chuyển đổi.

## 12. VACUUM, ANALYZE và bảo trì bảng vector

PostgreSQL dùng MVCC. UPDATE và DELETE tạo phiên bản row cũ; các phiên bản không còn cần thiết sẽ được vacuum thu hồi hoặc đánh dấu không gian có thể tái sử dụng.

Trong vector store:

- Ingest mới chủ yếu làm tăng row và index.
- Cập nhật Document có thể tạo phiên bản row cũ.
- Xóa nhiều chunk có thể tạo dead tuples.
- Metadata và index cũng cần được bảo trì.
- Planner cần statistics đủ mới để chọn kế hoạch truy vấn phù hợp.

Giữ autovacuum hoạt động và theo dõi hiệu quả của nó. Sau một đợt nạp lớn hoặc thay đổi dữ liệu đáng kể, có thể cân nhắc ANALYZE bảng vector để cập nhật statistics, theo quy trình DBA.

Không dùng VACUUM FULL như thao tác bảo trì thường xuyên. Lệnh này có thể cần lock mạnh và viết lại bảng, ảnh hưởng truy cập trong thời gian chạy.

Ví dụ kiểm tra tình trạng bảng:

~~~sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE relname = 'vector_store';
~~~

Tên bảng cần thay theo cấu hình schema/table của ứng dụng. Các cột thống kê và quyền truy cập có thể khác theo phiên bản PostgreSQL.

## 13. Backpressure và số writer đồng thời

Nếu ingestion tạo batch nhanh hơn tốc độ PostgreSQL ghi, queue sẽ tăng và bộ nhớ ứng dụng có thể tăng theo. Cần giới hạn số batch đang chờ và số writer chạy đồng thời.

Một luồng có backpressure:

~~~text
Source Reader
     |
     v
Bounded Queue
     |
     v
Embedding Workers
     |
     v
Bounded Write Queue
     |
     v
PGvector Writers
     |
     v
PostgreSQL
~~~

Các nguyên tắc:

- Queue có capacity hữu hạn.
- Số writer không vượt quá ngân sách connection dành cho ingestion.
- Không mở một connection mới cho mỗi Document.
- Không giữ connection trong lúc chờ file hoặc embedding API.
- Giảm tốc độ khi pool pending tăng hoặc PostgreSQL latency tăng.
- Tách giới hạn concurrency embedding và concurrency JDBC.
- Dừng nhận thêm nguồn khi queue đạt ngưỡng.

Một worker đơn luồng có thể đạt throughput đủ tốt khi database nhỏ hoặc provider là bottleneck. Chỉ tăng concurrency sau khi đo và xác nhận PostgreSQL còn CPU, memory và I/O dự phòng.

## 14. Quan sát connection pool và PostgreSQL

### 14.1. Metric phía ứng dụng

Theo dõi các số liệu của HikariCP:

| Metric | Dấu hiệu cần chú ý |
|---|---|
| Active connections | Số connection đang được sử dụng |
| Idle connections | Số connection sẵn sàng |
| Pending threads | Số thread đang chờ connection |
| Connection acquisition time | Thời gian lấy connection |
| Connection timeout count | Số lần chờ connection vượt giới hạn |
| Connection usage time | Thời gian connection được giữ |
| Leak detection | Connection có vẻ bị giữ lâu hơn dự kiến |

Nếu active connections thường xuyên chạm maximumPoolSize và pending tăng, pool đang chịu áp lực. Nhưng trước khi tăng pool, cần xem CPU, I/O, query latency và lock wait của PostgreSQL. Nếu database đã bão hòa, tăng pool có thể khiến tình trạng tệ hơn.

### 14.2. Metric phía PostgreSQL

Một số nguồn quan sát:

- pg_stat_activity: session, trạng thái, query đang chạy và thời gian chờ.
- pg_stat_database: transaction, block read/hit và số liệu theo database.
- pg_stat_user_tables: row count ước lượng, dead tuples, vacuum và analyze.
- pg_stat_user_indexes: số lần index được sử dụng.
- pg_stat_wal và các thống kê checkpoint phù hợp phiên bản: lượng WAL và hoạt động ghi.
- pg_stat_statements nếu extension được bật: thời gian và số lần thực thi câu lệnh.

Ví dụ đếm session theo trạng thái:

~~~sql
SELECT
    state,
    count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;
~~~

Để đánh giá truy vấn similarity, dùng EXPLAIN (ANALYZE, BUFFERS) trên câu SQL tương ứng trong môi trường kiểm thử hoặc khi đã hiểu tác động của việc chạy truy vấn thực tế. Xem query plan, buffer hit/read và thời gian thực thi.

### 14.3. Ghi metric ingestion

Mỗi job nên ghi nhận:

- Số Document và chunk đã đọc.
- Số Document trong từng batch.
- Tổng token ước tính.
- Thời gian embedding.
- Thời gian chờ connection.
- Thời gian ghi database.
- Số lần retry và lỗi.
- Throughput Document/giây và token/giây.
- Heap usage, GC pause và queue depth.
- WAL growth và replication lag nếu có.

Dùng jobId, batchId và sourceId trong log có cấu trúc để đối chiếu lỗi mà không cần ghi toàn bộ nội dung tài liệu.

## 15. Quy trình benchmark và điều chỉnh

Không nên thay batch size, pool size, writer concurrency và index cùng lúc. Hãy tạo baseline và thay đổi từng yếu tố.

### Bước 1: Ghi nhận baseline

Dùng một corpus đại diện và cố định:

- EmbeddingModel, model version và dimension.
- Chunking, metadata và số lượng Document.
- Cấu hình PGvector index.
- Cấu hình PostgreSQL và HikariCP.
- Tải retrieval đồng thời nếu production có cả đọc và ghi.

Ghi throughput, p50/p95 batch latency, heap, connection metrics, CPU, I/O và WAL.

### Bước 2: Thử write batch size

Thử một dải vừa phải, ví dụ 32, 64, 128 và 256 Document. Đây là các điểm thử, không phải khuyến nghị phổ quát.

Giữ nguyên writer concurrency và pool size. So sánh thời gian ghi, memory, lỗi và throughput.

### Bước 3: Thử writer concurrency

Chọn batch size phù hợp rồi thử một, hai hoặc vài writer. Theo dõi active/pending connections, database CPU, lock wait và I/O.

Nếu throughput không tăng nhưng latency và queue tăng, hãy giảm concurrency.

### Bước 4: Thử connection pool

Chọn số writer tối đa thực sự cần kết nối đồng thời, rồi điều chỉnh maximumPoolSize quanh mức đó. Cộng thêm nhu cầu retrieval và các dịch vụ khác trong tổng connection budget.

Không tăng pool chỉ để loại bỏ pending thread nếu database đã bão hòa.

### Bước 5: Đánh giá index và maintenance

So sánh chi phí ghi với HNSW, IVFFlat hoặc không có index trên môi trường thử nghiệm. Đo cả thời gian build index, dung lượng, latency truy vấn và Recall/quality retrieval.

Kiểm tra WAL, checkpoint, autovacuum và statistics sau các đợt nạp lớn.

### Bước 6: Chọn cấu hình theo mục tiêu

Một cấu hình tốt cần cân bằng:

- Throughput ingestion.
- Latency của batch.
- Latency retrieval khi đang ingest.
- Bộ nhớ JVM và PostgreSQL.
- Số connection.
- WAL và dung lượng đĩa.
- Chất lượng retrieval.
- Khả năng retry và phục hồi.

Không chọn cấu hình chỉ dựa trên số Document/giây nếu nó làm truy vấn người dùng chậm hoặc khiến database thiếu tài nguyên cho workload khác.

## 16. Ví dụ cấu hình tham khảo

Ví dụ sau minh họa một workload ingestion có giới hạn cho ứng dụng Spring Boot:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/knowledge
    username: knowledge_app
    hikari:
      pool-name: pgvectorPool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
      max-lifetime: 1800000

  ai:
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        max-document-batch-size: 256
        initialize-schema: false

app:
  ingestion:
    source-page-size: 40
    write-batch-max-documents: 128
    max-concurrent-writers: 2
~~~

Cách đọc cấu hình:

- Ứng dụng lấy tối đa 40 nguồn trong một lượt.
- Writer gom tối đa 128 Document cho một lần gọi.
- PGvector có giới hạn tối đa 256 Document mỗi batch theo cấu hình.
- Ingestion chỉ chạy tối đa hai writer đồng thời.
- HikariCP có tối đa tám connection cho DataSource, để dành năng lực cho các hoạt động khác của ứng dụng.
- Schema được quản lý riêng, không tự khởi tạo trong mỗi lần chạy production.

Các con số chỉ là ví dụ. Cần tính cả số replica, retrieval traffic, migration và connection từ hệ thống khác trước khi chốt pool size. Dimension phải khớp với model và bảng vector.

## 17. Các lỗi thường gặp khi tối ưu

### 17.1. Đặt max-document-batch-size quá lớn

Giới hạn 10.000 Document mặc định không có nghĩa database có thể xử lý hiệu quả một lần ghi lớn như vậy. Hãy chọn theo bộ nhớ, kích thước chunk và khả năng ghi thực tế.

### 17.2. Nhầm document batch với token batch

Một batch ít Document vẫn có thể vượt token limit nếu từng Document quá dài. Hãy chunk nội dung và cấu hình BatchingStrategy phù hợp.

### 17.3. Tăng Hikari maximumPoolSize để tăng tốc

Nhiều connection đồng thời có thể làm PostgreSQL tốn CPU và bộ nhớ hơn. Đo database saturation trước khi tăng pool.

### 17.4. Dùng một transaction cho toàn bộ ingestion

Transaction dài làm tăng thời gian giữ connection và khiến rollback khó khăn. Chia công việc thành batch có checkpoint và retry.

### 17.5. Tạo quá nhiều writer

Writer concurrency cao có thể làm tăng lock contention, WAL, I/O và pool pending. Tăng từng bước và đo.

### 17.6. Bỏ qua WAL và dung lượng đĩa

Một đợt ghi lớn có thể làm WAL tăng nhanh, kéo theo checkpoint và replication lag. Cần theo dõi disk, archive và standby.

### 17.7. Bỏ qua autovacuum và statistics

Sau nhiều lần cập nhật/xóa, bảng và index có thể phát sinh dead tuples. Giữ autovacuum và theo dõi analyze/vacuum.

### 17.8. Đo ingestion mà không đo retrieval

Tối ưu batch có thể cải thiện tốc độ ghi nhưng làm truy vấn người dùng chậm trong lúc ingest. Cần chạy benchmark hỗn hợp nếu production có cả read và write.

## 18. Checklist production

- [ ] Đã phân biệt source page size, embedding token batch, PGvector document batch và application write batch.
- [ ] Đã đặt max-document-batch-size theo benchmark, không dùng mặc định như mục tiêu.
- [ ] Đã giới hạn buffer theo số Document và token ước tính.
- [ ] Nguồn lớn được đọc theo trang hoặc streaming phù hợp.
- [ ] Đã xác minh EmbeddingModel và dimension tương thích với schema.
- [ ] HikariCP maximumPoolSize nằm trong tổng connection budget của tất cả replica và job.
- [ ] Writer concurrency được giới hạn và điều chỉnh theo khả năng PostgreSQL.
- [ ] Không giữ JDBC connection trong lúc chờ nguồn hoặc embedding API.
- [ ] Transaction được chia theo batch và không bao trùm toàn bộ job dài.
- [ ] Có ID ổn định và chiến lược upsert/retry phù hợp với phiên bản PGvector.
- [ ] Có checkpoint và đối soát batch sau timeout hoặc lỗi kết nối.
- [ ] Đã theo dõi active/idle/pending connection và connection timeout.
- [ ] Đã theo dõi CPU, memory, I/O, WAL, checkpoint và replication lag.
- [ ] Autovacuum và statistics được giám sát.
- [ ] Index type được chọn theo cả tốc độ ghi và chất lượng truy vấn.
- [ ] Đã benchmark ingestion đồng thời với retrieval traffic.
- [ ] Có cảnh báo cho disk usage, pool exhaustion, batch failure và queue growth.
- [ ] Schema/index migration được quản lý theo quy trình riêng trong production.

## 19. Ghi nhớ

- PGvector có cấu hình max-document-batch-size để giới hạn số Document trong một batch; mặc định hiện hành là 10.000, nhưng batch phù hợp phải được benchmark.
- BatchingStrategy của EmbeddingModel xử lý giới hạn token; nó khác với giới hạn số Document của PGvector.
- Application write batch size, writer concurrency và Hikari maximumPoolSize là ba tham số khác nhau.
- HikariCP tái sử dụng JDBC connection; tăng pool không đảm bảo PostgreSQL tăng throughput.
- Tổng connection phải tính trên tất cả replica, worker, dịch vụ khác và phần dự phòng quản trị.
- Giữ transaction ngắn, tránh giữ connection trong lúc chờ embedding provider và không bọc toàn bộ ingestion trong một transaction.
- Dùng ID ổn định và upsert khi implementation hỗ trợ để retry không tạo bản ghi trùng.
- Theo dõi CPU, memory, I/O, WAL, checkpoint, index và autovacuum khi nạp dữ liệu lớn.
- HNSW thường có chi phí xây dựng/cập nhật và bộ nhớ cao hơn IVFFlat; lựa chọn index cần cân bằng tốc độ ghi với chất lượng truy vấn.
- Benchmark cả ingestion và retrieval trong cùng điều kiện tải trước khi áp dụng cấu hình production.

## Tài liệu tham khảo

- [Spring AI Reference – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI Reference – Vector Databases and Batching Strategy](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Boot Reference – SQL Databases and DataSource](https://docs.spring.io/spring-boot/reference/data/sql.html)
- [HikariCP – About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
- [PostgreSQL – Resource Consumption](https://www.postgresql.org/docs/current/runtime-config-resource.html)
- [PostgreSQL – WAL Configuration](https://www.postgresql.org/docs/current/wal-configuration.html)
- [PostgreSQL – Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [PostgreSQL – Populating a Database](https://www.postgresql.org/docs/current/populate.html)

Tên property, builder option và artifact có thể thay đổi theo release Spring AI. Hãy đối chiếu tài liệu của đúng BOM đang dùng trước khi triển khai.

