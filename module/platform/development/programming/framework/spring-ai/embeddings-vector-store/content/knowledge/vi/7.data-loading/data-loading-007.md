# Tự xây dựng DocumentReader cho cơ sở dữ liệu hoặc nguồn nghiệp vụ

Trong Spring AI, DocumentReader là điểm nối giữa dữ liệu nguồn và ETL pipeline dùng cho tìm kiếm ngữ nghĩa. Khi dữ liệu nằm trong cơ sở dữ liệu nghiệp vụ, hệ thống CRM, quản lý đơn hàng, wiki nội bộ hoặc một API riêng, ứng dụng có thể tự xây dựng DocumentReader để chuyển bản ghi nguồn thành Document có nội dung, ID và metadata phù hợp.

Một reader tốt giữ ranh giới rõ ràng giữa cách đọc dữ liệu và cách xử lý dữ liệu cho RAG. Nó chịu trách nhiệm truy xuất đúng bản ghi, ánh xạ nội dung và metadata, giữ định danh ổn định, đồng thời kiểm soát phân trang và lỗi nguồn. Các bước chia chunk, tạo embedding và ghi vector được thực hiện ở những thành phần tiếp theo của ETL pipeline.

Sau bài học, bạn có thể:

- Giải thích hợp đồng DocumentReader trong ETL của Spring AI.
- Thiết kế reader cho JDBC hoặc API nghiệp vụ.
- Ánh xạ bản ghi thành Document với ID và metadata có thể truy vết.
- Đọc dữ liệu theo trang hoặc cursor để tránh tải toàn bộ nguồn vào bộ nhớ.
- Thiết kế ingestion ban đầu và đồng bộ tăng dần, gồm cả cập nhật và xóa.
- Xử lý lỗi, checkpoint, retry, phân quyền và kiểm thử reader.

## 1. DocumentReader trong ETL pipeline

Spring AI định nghĩa ba vai trò chính trong ETL:

- **DocumentReader** lấy dữ liệu từ nguồn và trả về danh sách Document.
- **DocumentTransformer** biến đổi danh sách Document, thường để làm sạch hoặc chia thành chunk.
- **DocumentWriter** ghi kết quả cuối cùng, ví dụ vào VectorStore.

Trong API Spring AI hiện hành, DocumentReader mở rộng Supplier<List<Document>> và cung cấp phương thức read() mặc định gọi get(). DocumentTransformer mở rộng Function<List<Document>, List<Document>>; DocumentWriter mở rộng Consumer<List<Document>>. Cách thiết kế này giúp các bước có thể kết hợp theo kiểu hàm.

~~~mermaid
flowchart LR
    A[Cơ sở dữ liệu hoặc API nghiệp vụ] --> B[DocumentReader]
    B --> C[List<Document>]
    C --> D[DocumentTransformer]
    D --> E[Chunks và metadata]
    E --> F[DocumentWriter]
    F --> G[VectorStore]
~~~

Ví dụ luồng ETL cơ bản:

~~~java
List<Document> documents = documentReader.read();
List<Document> chunks = documentTransformer.transform(documents);
documentWriter.write(chunks);
~~~

Nếu writer là VectorStore, ứng dụng có thể ghi trực tiếp các Document đã được biến đổi. Reader không cần biết vector được lưu bằng pgvector, Qdrant hay một backend khác. Tương tự, reader không cần tự gọi EmbeddingModel nếu VectorStore đã được cấu hình để tạo embedding khi ghi.

### Giới hạn quan trọng của hợp đồng

DocumentReader trả về List<Document>. Đây là hợp đồng lấy một tập Document, không phải một cursor streaming bất đồng bộ. Nếu nguồn nhỏ hoặc đã được giới hạn, reader có thể trả toàn bộ danh sách. Với nguồn lớn, nên đọc theo từng trang hoặc batch và gọi reader nhiều lần trong một job có kiểm soát, hoặc dùng một abstraction batch riêng ở tầng ingestion.

Một reader phân trang có trạng thái cursor cần được tạo cho từng lần chạy ingestion và không nên dùng chung giữa nhiều job đồng thời. Nếu muốn reader không có trạng thái và dễ kiểm thử hơn, có thể tách thành một lớp truy vấn trang nhận cursor rõ ràng, rồi dùng một adapter tạo DocumentReader cho từng trang.

## 2. Xác định ranh giới giữa dữ liệu nguồn và Document

Trước khi viết code, hãy quyết định một bản ghi nguồn sẽ trở thành một hay nhiều Document. Không nên mặc định một hàng trong database luôn tương đương một đoạn được embedding.

Ví dụ một bảng bài viết nội bộ có các cột:

| Cột nguồn | Vai trò trong Document |
|---|---|
| id | Thành phần định danh ổn định |
| title | Có thể ghép vào nội dung để giữ ngữ cảnh |
| body | Nội dung chính được embedding |
| tenant_id | Metadata dùng để phân vùng và filter |
| category | Metadata phân loại |
| updated_at | Metadata truy vết và đồng bộ tăng dần |
| status | Điều kiện chọn dữ liệu hoặc metadata trạng thái |

Có thể ghép title và body thành text, trong khi tenant_id, category, updated_at và source được giữ trong metadata. Không nên đưa tất cả cột vào nội dung embedding: các trường dùng để lọc, phân quyền hoặc truy vết thường phù hợp hơn với metadata.

### Quyết định đơn vị Document

- **Một bản ghi thành một Document:** phù hợp khi mỗi bản ghi có nội dung ngắn và tự chứa.
- **Một bản ghi thành nhiều Document:** phù hợp khi bài viết có nhiều mục, hồ sơ có nhiều phần hoặc bản ghi chứa nhiều đoạn độc lập.
- **Nhiều bản ghi thành một Document:** chỉ phù hợp khi nghiệp vụ xác định chúng là một đơn vị nội dung, ví dụ một chuỗi hội thoại hoặc một nhóm sự kiện đã được tổng hợp.

Hãy giữ metadata nguồn đủ để lần ngược từ kết quả truy xuất về bản ghi gốc. Các trường thường cần gồm source_type, source_id, tenant_id, version, updated_at và URL nội bộ nếu người dùng có quyền mở nguồn đó.

## 3. Xây dựng DocumentReader cho JDBC

Với cơ sở dữ liệu quan hệ, JdbcTemplate là cách đơn giản để thực hiện truy vấn và ánh xạ kết quả. Reader dưới đây minh họa cách đọc từng trang theo khóa tăng dần. Ví dụ sử dụng cú pháp LIMIT của PostgreSQL; với SQL Server, Oracle hoặc hệ quản trị khác, cần thay cú pháp phân trang tương ứng.

~~~java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcArticleDocumentReader implements DocumentReader {

    private static final String PAGE_SQL = """
        SELECT id, title, body, tenant_id, updated_at
        FROM knowledge_article
        WHERE id > ?
          AND id <= ?
          AND (
              COALESCE(BTRIM(title), '') <> ''
              OR COALESCE(BTRIM(body), '') <> ''
          )
        ORDER BY id
        LIMIT ?
        """;

    private final JdbcTemplate jdbcTemplate;
    private final int pageSize;
    private final long upperBoundId;
    private long lastId;

    public JdbcArticleDocumentReader(
            JdbcTemplate jdbcTemplate,
            int pageSize,
            long startAfterId,
            long upperBoundId) {
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        this.jdbcTemplate = jdbcTemplate;
        this.pageSize = pageSize;
        if (startAfterId < 0 || upperBoundId < startAfterId) {
            throw new IllegalArgumentException("Invalid ingestion cursor");
        }
        this.upperBoundId = upperBoundId;
        this.lastId = startAfterId;
    }

    @Override
    public List<Document> get() {
        List<ArticleRow> rows = jdbcTemplate.query(
            PAGE_SQL,
            (rs, rowNum) -> {
                Timestamp timestamp = rs.getTimestamp("updated_at");
                Instant updatedAt = timestamp == null ? null : timestamp.toInstant();
                return new ArticleRow(
                    rs.getLong("id"),
                    rs.getString("title"),
                    rs.getString("body"),
                    rs.getString("tenant_id"),
                    updatedAt
                );
            },
            lastId,
            upperBoundId,
            pageSize
        );

        if (rows.isEmpty()) {
            return List.of();
        }

        lastId = rows.get(rows.size() - 1).id();
        return rows.stream().map(this::toDocument).toList();
    }

    public long lastReadId() {
        return lastId;
    }

    private Document toDocument(ArticleRow row) {
        String content = Stream.of(row.title(), row.body())
            .filter(value -> value != null && !value.isBlank())
            .map(String::trim)
            .collect(Collectors.joining("\n\n"));

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("source_type", "knowledge_article");
        metadata.put("source_id", row.id());
        if (row.tenantId() != null) {
            metadata.put("tenant_id", row.tenantId());
        }
        if (row.updatedAt() != null) {
            metadata.put("updated_at", row.updatedAt().toString());
        }

        String documentId = "knowledge-article:" + row.id();
        return new Document(documentId, content, metadata);
    }

    private record ArticleRow(
        long id,
        String title,
        String body,
        String tenantId,
        Instant updatedAt
    ) {
    }
}
~~~

Reader này nhận cursor bắt đầu và upperBoundId do job ingestion quản lý. Khi bắt đầu một đợt nạp mới, job đọc MAX(id) làm upper bound rồi lưu mốc đó cùng checkpoint. Mỗi lần get() lấy tối đa pageSize hàng có id lớn hơn cursor và không vượt mốc. Khi khởi động lại, job dùng lại upper bound cũ và cursor đã commit để tiếp tục. Document có ID ổn định dựa trên ID bản ghi nguồn và metadata lưu loại nguồn, ID nguồn, tenant cùng thời điểm cập nhật.

Ví dụ giả định bảng có khóa id tăng dần, các cột được chọn tồn tại và nguồn dùng PostgreSQL. Trong hệ thống thật, cần điều chỉnh tên bảng/cột, điều kiện status, quyền đọc và kiểu thời gian theo schema thực tế. Nếu id là UUID hoặc không tăng theo thứ tự, hãy dùng cursor phù hợp như cặp updated_at và id, hoặc khóa tuần tự trong change log.

### Vì sao cần ID ổn định?

ID ổn định giúp nhận diện lại cùng một nội dung nguồn khi chạy ingestion nhiều lần. Nếu mỗi lần tạo Document đều sinh ID ngẫu nhiên, dữ liệu cũ có thể không được cập nhật hoặc xóa đúng cách và VectorStore có thể chứa nhiều bản sao.

Nếu một bản ghi nguồn được chia thành nhiều chunk, cần có quy tắc định danh chunk, ví dụ source_id + version + chunk_index hoặc hash nội dung đã chuẩn hóa. Khi nội dung thay đổi và số chunk thay đổi, pipeline phải xóa hoặc thay thế các chunk cũ theo khả năng của backend. Không giả định mọi VectorStore đều có cùng semantics upsert/delete.

## 4. Điều phối reader theo từng batch

Do reader ở ví dụ trên có cursor nội bộ, mỗi instance đại diện cho một lần chạy ingestion. Job đọc đến khi nhận danh sách rỗng, sau đó dừng:

~~~java
while (true) {
    List<Document> page = reader.read();
    if (page.isEmpty()) {
        break;
    }

    List<Document> chunks = documentTransformer.transform(page);
    documentWriter.write(chunks);

    // Chỉ lưu checkpoint sau khi writer hoàn tất thành công.
    checkpointStore.save(reader.lastReadId());
}
~~~

Đoạn mã mô tả thứ tự xử lý; checkpointStore là thành phần của ứng dụng, không phải API Spring AI. Job lấy startAfterId và upperBoundId từ checkpoint khi khởi tạo reader. Reader cập nhật cursor trong bộ nhớ ngay khi đọc trang, nhưng checkpoint bền vững chỉ tiến sau khi writer hoàn tất. Nếu writer lỗi, job phải retry chính batch đang giữ hoặc dừng và khởi tạo lại reader từ checkpoint đã commit; không được gọi get() tiếp rồi bỏ qua batch lỗi. Nếu writer ghi một phần rồi phát sinh lỗi, ID Document ổn định và thao tác upsert phù hợp giúp batch có thể được ghi lại an toàn.

### Tách kích thước trang và kích thước chunk

Page size quyết định số bản ghi đọc từ database hoặc API trong một lượt. Chunk size quyết định độ dài nội dung của từng Document sau bước chia đoạn. Hai tham số này phục vụ mục đích khác nhau:

- Page size ảnh hưởng tải lên nguồn, bộ nhớ và số lần round-trip tới database.
- Chunk size ảnh hưởng số vector, chất lượng truy xuất, giới hạn token và chi phí embedding.

Một trang gồm 200 bản ghi có thể tạo ra vài trăm hoặc vài nghìn chunk tùy độ dài nội dung. Vì vậy, hãy theo dõi cả số bản ghi đọc và số chunk sinh ra.

## 5. Xây dựng reader cho API hoặc nguồn nghiệp vụ

Nguồn nghiệp vụ thường không trả về dữ liệu theo dạng SQL. API có thể trả danh sách bản ghi kèm continuation token, page number hoặc link trang kế tiếp. Reader cần chuyển từng DTO thành Document và giữ cursor để tiếp tục đọc.

Quy trình ánh xạ:

1. Gọi API bằng client đã được cấu hình endpoint và xác thực.
2. Kiểm tra status code, response schema và continuation token.
3. Chọn các trường tạo nội dung, ví dụ title, summary và description.
4. Chuyển các trường lọc thành metadata có kiểu dữ liệu ổn định.
5. Tạo Document với ID nguồn ổn định.
6. Lưu cursor tiếp theo sau khi batch đã được xử lý thành công.

Ví dụ DTO của hệ thống quản lý yêu cầu hỗ trợ:

~~~java
public record SupportCase(
    String id,
    String subject,
    String description,
    String tenantId,
    String status,
    Instant updatedAt
) {
}
~~~

Một mapper có thể chuyển DTO thành Document:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public final class SupportCaseDocumentMapper {

    public Document toDocument(SupportCase item) {
        String content = item.subject() + "\n\n" + item.description();

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("source_type", "support_case");
        metadata.put("source_id", item.id());
        metadata.put("tenant_id", item.tenantId());
        metadata.put("status", item.status());
        metadata.put("updated_at", item.updatedAt().toString());

        return new Document(
            "support-case:" + item.id(),
            content,
            metadata
        );
    }
}
~~~

Đây là ví dụ cho DTO có các trường bắt buộc. Nếu subject, description, tenantId hoặc updatedAt có thể null, mapper phải kiểm tra và chuẩn hóa trước khi tạo Document. Không đưa giá trị null vào metadata nếu implementation Document hoặc backend không chấp nhận; hãy bỏ field tùy chọn hoặc dùng một trạng thái nghiệp vụ đã định nghĩa.

### Cursor của API

Nếu API trả continuation token, reader cần giữ token của trang tiếp theo. Token thường là opaque value do server cấp; không tự tạo hoặc diễn giải nó. Khi một trang được ghi thành công vào VectorStore, lưu continuation token tương ứng làm checkpoint.

Nếu API chỉ hỗ trợ page number, hãy xác minh dữ liệu có thể thay đổi trong lúc phân trang hay không. Khi bản ghi mới được thêm hoặc bản ghi cũ bị xóa, offset pagination có thể khiến bỏ sót hoặc đọc trùng. Cursor pagination theo khóa ổn định thường phù hợp hơn cho đồng bộ dữ liệu lớn.

## 6. Ingestion ban đầu và đồng bộ tăng dần

Đọc toàn bộ nguồn là bước khởi tạo. Hệ thống vận hành lâu dài cần phát hiện bản ghi mới, bản ghi đã cập nhật và bản ghi đã bị xóa.

### 6.1. Ingestion ban đầu

Một lần nạp ban đầu thường gồm:

1. Chụp mốc dữ liệu hoặc snapshot phù hợp.
2. Đọc theo trang/cursor.
3. Ánh xạ bản ghi thành Document.
4. Làm sạch và chia chunk.
5. Ghi vector cùng metadata.
6. Lưu checkpoint và thống kê số lượng.
7. Đối chiếu số bản ghi nguồn với số Document/chunk đã xử lý.

Trong ví dụ JDBC, upperBoundId giới hạn các ID được thêm sau khi reader khởi tạo. Nó không tạo ra một snapshot giao dịch hoàn chỉnh: bản ghi hiện có vẫn có thể bị sửa hoặc xóa trong lúc job chạy. Nếu cần tính nhất quán snapshot, hãy chọn chiến lược snapshot của database hoặc nguồn dữ liệu, đồng thời cân nhắc chi phí giữ transaction dài.

### 6.2. Đồng bộ tăng dần theo updated_at

Với nguồn có trường updated_at đáng tin cậy, job có thể đọc các bản ghi thay đổi sau watermark đã lưu. Nếu nhiều bản ghi có cùng timestamp, dùng cursor kết hợp timestamp và ID để không bỏ sót:

~~~sql
SELECT id, title, body, tenant_id, updated_at
FROM knowledge_article
WHERE (updated_at, id) > (?, ?)
ORDER BY updated_at, id
LIMIT ?;
~~~

Cú pháp so sánh tuple ở ví dụ phù hợp với PostgreSQL. Hệ quản trị khác có thể cần điều kiện tương đương:

~~~sql
WHERE updated_at > ?
   OR (updated_at = ? AND id > ?)
~~~

Watermark chỉ nên được cập nhật sau khi toàn bộ batch đã được ghi thành công. Nên dùng một khoảng trễ an toàn nếu nguồn có độ trễ commit hoặc timestamp không phản ánh chính xác thời điểm dữ liệu trở nên nhìn thấy.

### 6.3. Change Data Capture và outbox

Với hệ thống cần đồng bộ gần thời gian thực hoặc phải theo dõi cả xóa, chỉ dựa vào updated_at có thể chưa đủ. Có thể dùng:

- Change Data Capture (CDC) từ transaction log.
- Bảng change log ghi lại insert, update và delete.
- Transactional outbox để phát sự kiện thay đổi cùng giao dịch nghiệp vụ.
- API webhook hoặc event stream có offset/checkpoint.

Khi nhận sự kiện xóa, pipeline cần xóa các vector/chunk gắn với source ID hoặc đánh dấu chúng không còn được truy xuất. Không nên chỉ bỏ qua bản ghi đã bị xóa ở nguồn vì vector cũ vẫn có thể xuất hiện trong kết quả tìm kiếm.

## 7. Metadata, phân quyền và nội dung nhạy cảm

Reader là ranh giới đưa dữ liệu nghiệp vụ vào hệ thống tìm kiếm. Hãy chỉ đọc những trường cần thiết và xác định rõ trường nào được đưa vào nội dung embedding, trường nào chỉ nằm trong metadata.

Một số nguyên tắc:

- Lọc dữ liệu theo tenant và quyền của service account ngay tại nguồn khi có thể.
- Gắn tenant_id, source_id và access scope vào metadata theo schema thống nhất.
- Không đưa password, token, secret hoặc thông tin xác thực vào Document.
- Giảm thiểu dữ liệu cá nhân trong nội dung embedding và metadata.
- Chuẩn hóa HTML, nội dung trùng lặp và ký tự điều khiển trước khi tạo Document.
- Giữ nguồn và phiên bản để có thể truy vết, cập nhật hoặc xóa.
- Áp dụng filter quyền truy cập ở server trong mọi truy vấn VectorStore.

Metadata filter là một phần của kiểm soát truy cập, nhưng không nên là lớp bảo vệ duy nhất nếu backend hoặc một đường truy vấn có thể bỏ qua filter. Hãy kiểm thử cách ly tenant và quyền truy cập ở cấp ứng dụng.

Nếu reader lấy dữ liệu từ URL hoặc endpoint do người dùng cung cấp, cần kiểm soát host allowlist, giao thức, DNS/IP nội bộ, redirect và kích thước response để tránh SSRF hoặc tải dữ liệu ngoài phạm vi. Với reader dùng Spring Resource, không tạo resource trực tiếp từ URL tùy ý của người dùng nếu chưa kiểm tra an toàn.

## 8. Xử lý lỗi và bảo đảm có thể chạy lại

Lỗi có thể phát sinh ở nguồn dữ liệu, bước mapping, bước transformer hoặc writer. Nên phân loại theo giai đoạn để có thể tiếp tục đúng vị trí:

| Giai đoạn | Ví dụ lỗi | Cách xử lý |
|---|---|---|
| Đọc nguồn | Timeout, mất kết nối, API 429 | Retry có giới hạn, backoff và giữ cursor |
| Ánh xạ | Thiếu ID, dữ liệu sai định dạng | Ghi nhận bản ghi lỗi và đưa vào quarantine |
| Làm sạch/chunk | Nội dung rỗng hoặc quá lớn | Áp dụng quy tắc chuẩn hóa và giới hạn |
| Embedding | Rate limit, input vượt token | Retry phù hợp hoặc chia nhỏ input |
| Ghi VectorStore | Lỗi kết nối, lỗi schema | Retry idempotent và không tiến checkpoint sớm |
| Đồng bộ | Bỏ sót delete hoặc update | Dùng change log/CDC và đối soát định kỳ |

### Idempotency

Một job có thể phải chạy lại sau timeout hoặc lỗi giữa chừng. Để tránh nhân bản dữ liệu:

- Dùng ID Document ổn định.
- Gắn version hoặc content hash để phát hiện thay đổi.
- Xác định rõ thao tác writer là insert, upsert hay ghi đè theo backend.
- Có chiến lược xóa chunk cũ khi nội dung nguồn đổi.
- Lưu checkpoint sau khi batch đã được ghi thành công.
- Có thể chạy đối soát định kỳ giữa nguồn và VectorStore.

Nếu một batch được ghi một phần rồi lỗi, chạy lại batch có thể ghi trùng nếu ID không ổn định hoặc backend không upsert. Hãy kiểm tra semantics của VectorStore đang dùng và thiết kế thao tác thay thế/xóa phù hợp.

## 9. Kiểm thử DocumentReader

Reader cần được kiểm thử cả phần ánh xạ lẫn hành vi đọc theo trang. Một số trường hợp quan trọng:

### Unit test cho mapper

- Nội dung kết hợp title và body đúng thứ tự.
- Metadata có source ID, tenant và thời điểm cập nhật.
- Dữ liệu null hoặc rỗng được xử lý theo quy tắc.
- Document ID ổn định giữa các lần ánh xạ cùng bản ghi.
- Không đưa trường nhạy cảm vào nội dung hoặc metadata.

### Integration test cho nguồn dữ liệu

- Đọc được trang đầu, trang giữa và trang cuối.
- Không bỏ sót bản ghi ở ranh giới page size.
- Cursor tăng đơn điệu và không đọc lặp khi nguồn ổn định.
- Nguồn rỗng trả danh sách rỗng.
- Bản ghi không hợp lệ được ghi nhận đúng cách.
- Tham số truy vấn được bind, không ghép dữ liệu đầu vào vào SQL.
- Quyền của service account chỉ cho phép đọc các bảng/trường cần thiết.

### Kiểm thử đồng bộ

- Bản ghi mới được thêm vào index.
- Bản ghi cập nhật làm thay thế nội dung/chunk cũ.
- Bản ghi bị xóa không còn xuất hiện trong retrieval.
- Job chạy lại sau lỗi không tạo bản sao.
- Checkpoint chỉ tiến sau khi ghi thành công.
- Hai job đồng thời không dùng chung cursor mutable.

## 10. Vận hành và tối ưu hiệu năng

Theo dõi pipeline theo từng batch thay vì chỉ ghi một log tổng kết. Các chỉ số hữu ích:

- Số hàng đọc từ nguồn.
- Số Document tạo được và số bản ghi bị loại.
- Số chunk sau transformer.
- Số vector ghi thành công.
- Cursor/watermark hiện tại và thời gian batch gần nhất.
- Thời gian đọc, mapping, embedding và ghi.
- Số lần retry, lỗi theo giai đoạn và số bản ghi quarantine.
- Chi phí embedding và dung lượng index tăng thêm.

Page size cần cân bằng giữa số lần gọi database và bộ nhớ. Batch quá nhỏ tạo nhiều round-trip; batch quá lớn làm tăng bộ nhớ, thời gian transaction và kích thước request embedding. Hãy đo với dữ liệu gần giống production.

Với nguồn lớn, ưu tiên keyset pagination theo khóa ổn định thay vì OFFSET lớn. OFFSET có thể chậm khi phải bỏ qua nhiều hàng và dễ lệch khi dữ liệu thay đổi. Với API, dùng continuation token do server cấp nếu có.

Không giữ transaction đọc mở trong toàn bộ một job kéo dài nếu không cần snapshot nhất quán tuyệt đối. Có thể đọc từng batch trong transaction ngắn, ghi vector, rồi lưu checkpoint. Nếu yêu cầu nhất quán cao, chọn chiến lược snapshot hoặc CDC rõ ràng thay vì vô tình giữ transaction lâu.

## 11. Kết hợp reader với pipeline Spring AI

Sau khi reader trả về Document, có thể đưa danh sách qua transformer rồi writer. Trong Spring AI, TokenTextSplitter là một DocumentTransformer và VectorStore có thể đóng vai trò DocumentWriter:

~~~java
List<Document> page = reader.read();

if (!page.isEmpty()) {
    List<Document> chunks = tokenTextSplitter.apply(page);
    vectorStore.write(chunks);
}
~~~

Đối với nguồn lớn, đặt đoạn xử lý này trong vòng lặp theo trang, đồng thời lưu checkpoint sau khi writer hoàn tất. Với dữ liệu nhỏ, có thể kết hợp trực tiếp:

~~~java
vectorStore.write(tokenTextSplitter.apply(documentReader.read()));
~~~

Reader không cần biết cách chia chunk hoặc model embedding nào được sử dụng. Transformer không cần biết dữ liệu đến từ JDBC hay API. Writer không cần biết cấu trúc bảng nguồn. Các ranh giới này giúp thay nguồn dữ liệu, thay chiến lược chunking hoặc thay VectorStore mà không phải viết lại toàn bộ pipeline.

## Ghi nhớ

- DocumentReader của Spring AI mở rộng Supplier<List<Document>>; phương thức read() gọi get().
- DocumentReader chuyển dữ liệu nguồn thành Document; transformer chia hoặc biến đổi nội dung; writer ghi kết quả vào VectorStore.
- Với database hoặc API lớn, cần phân trang/cursor và xử lý theo batch thay vì tải toàn bộ dữ liệu vào bộ nhớ.
- Document cần ID ổn định, nội dung được chọn lọc và metadata có thể truy vết.
- Ingestion ban đầu, đồng bộ tăng dần và xử lý delete cần chiến lược riêng.
- Chỉ cập nhật checkpoint sau khi batch được ghi thành công; thiết kế writer và ID để có thể chạy lại an toàn.
- Reader phải kiểm soát tenant, dữ liệu nhạy cảm, quyền truy cập và nguồn URL.
- Kiểm thử cần bao gồm mapping, phân trang, cập nhật, xóa, lỗi và idempotency.
- Theo dõi số bản ghi, số chunk, latency, retry, checkpoint và chi phí để vận hành pipeline ổn định.

## Tài liệu tham khảo

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): hợp đồng DocumentReader, DocumentTransformer, DocumentWriter và cách kết hợp reader, splitter, VectorStore.
- [Spring AI API – Document](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html): ID, nội dung và metadata của Document. Kiểm tra Javadoc khớp với phiên bản Spring AI của dự án.
