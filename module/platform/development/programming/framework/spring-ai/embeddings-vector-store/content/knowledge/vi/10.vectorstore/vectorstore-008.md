# Khả năng truy vấn, lấy theo định danh và cập nhật ngoài hợp đồng chung

Spring AI cung cấp `VectorStore` như một abstraction để ứng dụng thêm `Document`, tìm kiếm theo độ tương đồng và xóa dữ liệu theo những thao tác mà hợp đồng chung hỗ trợ. Tuy nhiên, một hệ thống vector thực tế thường cần nhiều khả năng hơn: lấy một bản ghi theo ID, liệt kê toàn bộ chunk của một nguồn, phân trang kết quả, tìm kiếm kết hợp từ khóa và vector, hoặc cập nhật một bản ghi theo cách nguyên tử.

Không phải backend nào cũng cung cấp các khả năng này qua cùng một API. Khi cần thao tác ngoài hợp đồng chung, ứng dụng phải xác định rõ phần nào dùng `VectorStore`, phần nào cần adapter hoặc truy vấn native của backend, và cách giữ cho dữ liệu không bị lệch giữa hai đường truy cập. Bài viết tập trung vào cách thiết kế ranh giới đó trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`.

## 1. Hợp đồng chung của VectorStore giải quyết điều gì?

`VectorStore` che giấu khác biệt cơ bản giữa các hệ quản trị vector. Các thao tác thường gặp gồm:

- `add(List<Document>)`: thêm document vào vector store; adapter sử dụng embedding model đã cấu hình để tạo vector khi cần.
- `similaritySearch(SearchRequest)`: tìm các document gần với câu hỏi theo cấu hình top K, ngưỡng tương đồng và metadata filter mà adapter hỗ trợ.
- `delete(List<String>)`: xóa các document theo ID.

Một số phiên bản Spring AI còn cung cấp biến thể xóa theo filter expression. Hãy kiểm tra API của phiên bản đang dùng và khả năng của adapter tương ứng trước khi dựa vào thao tác này.

Ví dụ truy vấn semantic search:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query, String tenantId) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Đây là ví dụ minh họa với tenant cố định. Trong ứng dụng thật, backend phải lấy tenant từ ngữ cảnh xác thực và xây dựng filter an toàn ở phía server; không nhận biểu thức filter tùy ý từ client. Cú pháp filter và cách diễn giải similarity threshold có thể khác giữa các adapter.

Hợp đồng chung giúp ứng dụng thực hiện các thao tác cốt lõi mà không cần biết chi tiết lưu trữ. Nó không có nghĩa mọi truy vấn database hoặc mọi tính năng riêng của backend đều được chuẩn hóa.

## 2. Những khả năng thường nằm ngoài hợp đồng chung

Các nhu cầu sau thường xuất hiện khi ứng dụng chuyển từ demo sang hệ thống vận hành:

| Nhu cầu | Hợp đồng chung có đáp ứng trực tiếp không? | Cách triển khai thường dùng |
|---|---|---|
| Thêm document | Có, qua `add` | `VectorStore.add(...)` |
| Tìm kiếm semantic top K | Có, qua `similaritySearch` | `SearchRequest` |
| Lọc metadata cơ bản | Có ở mức abstraction, cú pháp/khả năng tùy adapter | `filterExpression` được adapter hỗ trợ |
| Xóa theo ID | Có trong API vector store thông dụng | `delete(List<String>)` |
| Lấy chính xác một document theo ID | Không có phương thức `getById` phổ quát trong contract cơ bản | Custom repository hoặc native client |
| Liệt kê tất cả chunk theo `sourceId` | Không phải truy vấn semantic search | Source catalog, filter native hoặc custom repository |
| Phân trang theo thứ tự ổn định | Không được bảo đảm đồng nhất qua mọi adapter | Native query với cursor/keyset hoặc repository riêng |
| Cập nhật/upsert nguyên tử | Không có ngữ nghĩa thống nhất cho mọi adapter | Native upsert hoặc quy trình versioning |
| Hybrid search, full-text, sparse vector, reranking | Phụ thuộc backend và adapter | Native query hoặc dịch vụ truy xuất riêng |
| Truy vấn theo vector đã có | Không được hỗ trợ giống nhau ở mọi abstraction | API native hoặc extension chuyên biệt |

Điểm cần xác định trước khi viết code là ứng dụng cần **tìm nội dung gần nghĩa**, **lấy đúng bản ghi theo khóa**, hay **quản lý tập dữ liệu theo nguồn/phiên bản**. Ba nhu cầu này có tiêu chí và API khác nhau.

## 3. Truy vấn semantic và truy vấn chính xác theo ID

`similaritySearch` trả về các document có vector gần câu hỏi nhất. Đây là truy vấn xếp hạng theo ngữ nghĩa, nên kết quả có thể thay đổi khi model embedding, dữ liệu, index hoặc cấu hình tìm kiếm thay đổi.

Lấy theo ID là thao tác tra cứu chính xác. Nó không cần gọi `EmbeddingModel`, không cần tính khoảng cách vector và không nên phụ thuộc vào độ tương đồng. Ví dụ, sau khi người dùng chọn một citation có `chunkId`, ứng dụng cần mở đúng chunk đó; gọi semantic search với nội dung của chunk không bảo đảm trả lại đúng bản ghi ban đầu.

Phân biệt ba trường hợp:

- Tìm đoạn liên quan đến câu hỏi: dùng `similaritySearch`.
- Lấy lại chunk đã biết ID: dùng API lookup chính xác của repository/adapter.
- Lấy mọi chunk thuộc một tài liệu: dùng source catalog hoặc truy vấn theo metadata/source ID có phân trang.

Không nên dùng `topK` rất lớn để giả lập thao tác liệt kê theo ID hoặc theo nguồn. Semantic search chỉ trả về những kết quả gần nhất trong phạm vi truy vấn; nó không phải API duyệt toàn bộ dữ liệu.

## 4. Bổ sung lookup theo ID bằng một application port

Để tránh phụ thuộc trực tiếp vào native client trong tầng nghiệp vụ, có thể định nghĩa một interface riêng cho thao tác đọc chính xác. Adapter PGvector hoặc backend đang dùng sẽ triển khai interface này.

```java
import java.util.List;
import java.util.Optional;

import org.springframework.ai.document.Document;

public interface VectorDocumentLookup {

    Optional<Document> findById(String documentId);

    List<Document> findBySourceId(
        String sourceId,
        String sourceVersion,
        int limit,
        String cursor
    );
}
```

Interface này thuộc ứng dụng, không phải API chuẩn của Spring AI. Nó biểu đạt nhu cầu nghiệp vụ mà `VectorStore` không đảm bảo đáp ứng đồng nhất. `cursor` là khóa phân trang do adapter định nghĩa; nếu backend dùng keyset pagination, cursor có thể mã hóa ID cuối cùng hoặc cặp khóa sắp xếp.

Service có thể phối hợp hai abstraction:

```java
import java.util.Optional;

import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
public class CitationService {

    private final VectorDocumentLookup lookup;

    public CitationService(VectorDocumentLookup lookup) {
        this.lookup = lookup;
    }

    public Optional<Document> findChunk(String chunkId) {
        return lookup.findById(chunkId);
    }
}
```

Ở đây `VectorDocumentLookup` chịu trách nhiệm tra cứu chính xác; `VectorStore` tiếp tục phụ trách thêm và semantic search. Tách interface giúp adapter thay đổi mà tầng nghiệp vụ vẫn giữ hợp đồng riêng của ứng dụng.

## 5. Ví dụ lookup native với PGvector

PGvector lưu vector trong PostgreSQL, nên ứng dụng có thể dùng JDBC để thực hiện truy vấn quan hệ chính xác bên cạnh `VectorStore`. Với schema mặc định thường gặp của adapter PGvector, bảng vector có các trường nhận diện, nội dung, metadata và embedding. Tên bảng, tên cột, kiểu metadata và cấu trúc thực tế có thể thay đổi theo phiên bản hoặc cấu hình; hãy xác nhận schema do adapter khởi tạo trước khi viết truy vấn.

Ví dụ SQL minh họa lookup theo ID:

```sql
SELECT id, content, metadata
FROM vector_store
WHERE id = :document_id;
```

Truy vấn này chỉ lấy nội dung và metadata cần cho citation; không cần đọc cột embedding. Khi dùng `JdbcTemplate` hoặc `JdbcClient`, bind ID như tham số thay vì nối chuỗi SQL từ input:

```java
import java.util.Optional;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class PgVectorDocumentLookup implements VectorDocumentLookup {

    private final JdbcTemplate jdbcTemplate;

    public PgVectorDocumentLookup(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public Optional<Document> findById(String documentId) {
        List<Document> rows = jdbcTemplate.query(
            "SELECT id, content, metadata FROM vector_store WHERE id = ?",
            (rs, rowNum) -> {
                String id = rs.getString("id");
                String content = rs.getString("content");
                Map<String, Object> metadata = readMetadata(rs, "metadata");
                return new Document(id, content, metadata);
            },
            documentId
        );

        return rows.stream().findFirst();
    }

    // Việc chuyển JSON/JSONB thành Map phụ thuộc JDBC driver và cách cấu hình.
    private Map<String, Object> readMetadata(ResultSet rs, String column)
            throws SQLException {
        // Cài đặt bằng JSON mapper mà ứng dụng đang sử dụng.
        throw new UnsupportedOperationException("Implement metadata mapping");
    }

    // findBySourceId cần triển khai theo schema, index và cursor đã chọn.
}
```

Phần `readMetadata` được để thành điểm tích hợp vì JDBC driver có thể trả JSON/JSONB dưới dạng object riêng hoặc chuỗi; ứng dụng cần dùng JSON mapper đã cấu hình để chuyển về `Map<String, Object>`. Ví dụ cũng giả định bảng `vector_store` và cột `content`; hãy thay bằng tên thực tế của schema đang chạy. Đây là native adapter minh họa, không phải implementation có thể sao chép nguyên trạng cho mọi cấu hình PGvector.

Không thay đổi trực tiếp schema mà Spring AI adapter quản lý nếu chưa hiểu cách adapter ghi và đọc metadata/vector. Nếu cần custom schema sâu, hãy cân nhắc tự quản lý repository và migration, hoặc dùng adapter extension có kiểm thử tương thích.

## 6. Lấy các chunk theo source ID

Một tài liệu có thể được chia thành nhiều chunk. Khi cần xem toàn bộ nội dung, tái lập thứ tự hoặc xóa tài liệu, ứng dụng cần lấy tập chunk theo `sourceId` và `sourceVersion`.

Với PGvector, truy vấn khái quát có thể là:

```sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'sourceId' = :source_id
  AND metadata ->> 'sourceVersion' = :source_version
ORDER BY (metadata ->> 'chunkIndex')::integer, id
LIMIT :page_size;
```

Nếu cần phân trang ổn định, dùng keyset pagination thay cho `OFFSET` lớn. Ví dụ, lưu cặp khóa cuối cùng `(chunkIndex, id)` rồi truy vấn các bản ghi có cặp khóa lớn hơn. Cần có index phù hợp cho metadata filter; với dữ liệu lớn, việc ép kiểu JSONB ở mỗi truy vấn có thể tốn chi phí. Có thể cân nhắc expression index hoặc tách các trường truy vấn thường xuyên thành cột riêng trong schema do ứng dụng quản lý.

Nếu `chunkIndex` được đánh lại theo từng trang hoặc section, thứ tự toàn tài liệu cần thêm `pageNumber`/section vào khóa sắp xếp. Không giả định `chunkIndex` toàn cục nếu pipeline chỉ đánh index trong phạm vi một `Document` cha.

Đối với backend khác, cách lọc theo metadata, phân trang và thứ tự có thể khác. Giữ logic truy vấn trong implementation của `VectorDocumentLookup`; không đưa cú pháp SQL hoặc filter native vào controller.

## 7. Cập nhật document: add không đồng nghĩa upsert

Một nhầm lẫn phổ biến là cho rằng gọi `vectorStore.add(document)` với ID đã tồn tại luôn cập nhật bản ghi. Hợp đồng `add` không bảo đảm mọi adapter xử lý ID trùng theo cùng một cách. Backend có thể từ chối, ghi đè, tạo bản ghi khác hoặc áp dụng hành vi phụ thuộc cấu hình.

Trước khi xây dựng update, hãy xác định semantics của adapter:

- ID trùng thì insert hay upsert?
- Metadata và nội dung cũ có được thay thế cùng vector không?
- Có bảo đảm atomicity giữa cập nhật nội dung, metadata và embedding không?
- Nếu request timeout sau khi database đã commit, retry có tạo bản ghi trùng không?
- Xóa theo ID có xóa đúng một chunk hay có thể ảnh hưởng đến nhiều bản ghi?

Nếu adapter không có upsert được bảo đảm, cách đơn giản là xóa ID cũ rồi thêm document mới:

```java
public void replaceDocument(Document updatedDocument) {
    vectorStore.delete(List.of(updatedDocument.getId()));
    vectorStore.add(List.of(updatedDocument));
}
```

Đây chỉ là ví dụ đơn giản. Hai lời gọi không mặc nhiên nằm trong cùng transaction; giữa delete và add có thể có khoảng thời gian bản ghi không tồn tại. Nếu `add` thất bại sau khi xóa, dữ liệu cũ đã mất. Không dùng cách này cho cập nhật cần tính nguyên tử hoặc tính sẵn sàng cao nếu chưa có cơ chế phục hồi.

## 8. Cập nhật an toàn bằng versioning hoặc native upsert

Với tài liệu quan trọng, có thể dùng quy trình versioning:

1. Giữ nguyên phiên bản đang được công bố.
2. Tạo chunk và embedding cho `sourceVersion` mới.
3. Nạp các chunk mới vào vector store bằng ID mới.
4. Kiểm tra số chunk, metadata và truy vấn mẫu.
5. Chuyển source catalog sang phiên bản mới trong một thao tác nguyên tử.
6. Xóa phiên bản cũ sau khi không còn truy vấn tham chiếu hoặc sau thời gian lưu giữ.

Trong giai đoạn chuyển đổi, mọi truy vấn phải lọc theo phiên bản được công bố. Có thể lưu trạng thái như `STAGING`, `ACTIVE` và `RETIRED` trong source catalog; filter trạng thái nên được kiểm soát ở backend.

Nếu backend hỗ trợ native upsert, adapter có thể cập nhật theo ID trong một câu lệnh hoặc transaction. Với PostgreSQL, thao tác thường dùng `INSERT ... ON CONFLICT ... DO UPDATE`, nhưng câu lệnh cụ thể phải khớp schema, kiểu vector, metadata và index đang sử dụng. Khi cập nhật nội dung, vector cũng phải được tạo lại từ nội dung mới; chỉ thay cột `content` mà giữ embedding cũ sẽ làm kết quả semantic search sai lệch.

Native upsert có thể giảm khoảng trống giữa delete và add, nhưng vẫn cần kiểm soát lỗi khi gọi embedding provider và database. Embedding là lời gọi từ xa, không nằm trong transaction PostgreSQL; không giả định toàn bộ quá trình tạo embedding và lưu vector có tính nguyên tử phân tán.

## 9. Tìm kiếm nâng cao ngoài similaritySearch

Tùy backend, ứng dụng có thể cần những kiểu truy vấn bổ sung:

| Kiểu truy vấn | Mục đích | Cách triển khai |
|---|---|---|
| Exact ID lookup | Lấy đúng một chunk | Repository/native query |
| Metadata listing | Liệt kê chunk theo source, version, tenant | Source catalog hoặc native filter/query |
| Pagination | Duyệt nhiều kết quả ổn định | Cursor/keyset pagination ở adapter |
| Hybrid search | Kết hợp semantic vector và full-text/keyword | Native query hoặc backend hỗ trợ hybrid |
| Reranking | Sắp xếp lại ứng viên theo model reranker | Retrieval service sau bước lấy candidate |
| Query by vector | Dùng vector đã tạo sẵn thay vì chuỗi query | Native vector API hoặc extension riêng |
| Aggregation | Đếm chunk, nhóm theo source/type/version | Database query hoặc source catalog |

`similaritySearch` phù hợp cho truy vấn semantic cơ bản. Nếu cần hybrid search hoặc reranking, có thể tạo một `RetrievalService` phối hợp nhiều adapter: lấy candidate từ vector search, lấy candidate từ full-text search, hợp nhất theo ID, sau đó rerank. Cần tránh làm lộ cú pháp native ra tầng API và bảo đảm filter phân quyền áp dụng cho mọi nhánh truy xuất.

## 10. Tổ chức kiến trúc để tránh phụ thuộc backend

Một cách tổ chức đơn giản:

```mermaid
flowchart TD
    C[Controller / Application Service] --> R[RetrievalService]
    C --> M[DocumentManagementService]
    R --> V[VectorStore]
    R --> L[VectorDocumentLookup]
    M --> V
    M --> U[VectorDocumentWriter]
    L --> P[PGvector native adapter]
    U --> P
    V --> P
    P --> DB[(PostgreSQL + PGvector)]
```

Trong mô hình này:

- `VectorStore` xử lý các thao tác chuẩn mà Spring AI cung cấp.
- `VectorDocumentLookup` xử lý get-by-ID, list-by-source và pagination.
- `VectorDocumentWriter` có thể bổ sung upsert hoặc thao tác native nếu yêu cầu cập nhật cần được bảo đảm rõ ràng.
- `RetrievalService` phối hợp semantic search, exact lookup, filter và reranking.
- Controller chỉ nhận yêu cầu nghiệp vụ và trả DTO; không gọi SQL hoặc native client trực tiếp.

Không nhất thiết phải tạo tất cả interface ngay từ đầu. Chỉ bổ sung port khi ứng dụng có nhu cầu ngoài contract hoặc cần kiểm soát semantics cụ thể. Nếu chỉ dùng semantic search và delete theo ID, `VectorStore` có thể đã đủ.

## 11. Kiểm soát đồng bộ dữ liệu giữa VectorStore và native repository

Khi có hai đường truy cập vào cùng một bảng vector, cần thống nhất:

- **Schema:** tên bảng, cột ID, content, metadata, embedding, kiểu dữ liệu và migration.
- **ID:** cùng một quy tắc ID cho `VectorStore` và native repository.
- **Metadata:** cùng tên khóa và kiểu dữ liệu; tránh một bên ghi số, bên kia đọc chuỗi.
- **Embedding:** mọi update nội dung phải cập nhật vector tương ứng bằng đúng model và số chiều.
- **Transaction:** xác định bước nào atomic trong database và bước nào là lời gọi provider bên ngoài.
- **Delete:** xóa đúng chunk ID hoặc đúng source/version, tránh xóa nhầm dữ liệu khác tenant.
- **Index:** native query cần index phù hợp với filter, sort và phép tìm kiếm đang dùng.

Không ghi trực tiếp vào bảng vector từ nhiều module nếu không có một owner chịu trách nhiệm schema và quy tắc đồng bộ. Một thao tác native bỏ qua cơ chế chuẩn hóa metadata hoặc quy tắc embedding có thể làm `VectorStore` đọc được bản ghi nhưng không thể truy xuất đúng.

## 12. Bảo mật khi dùng truy vấn native

Truy vấn native mở rộng khả năng nhưng cũng đưa thêm trách nhiệm bảo mật:

- Dùng bind parameter cho giá trị đầu vào; không nối ID, tenant hoặc filter do người dùng gửi vào SQL.
- Tên bảng/cột và câu lệnh động phải đến từ cấu hình đã kiểm soát hoặc allowlist, vì identifier SQL không thể bind như giá trị thông thường.
- Áp dụng điều kiện tenant và ACL ở server cho cả semantic search lẫn exact lookup.
- Không trả vector, metadata nội bộ hoặc source URI nhạy cảm nếu client không cần.
- Dùng database role có quyền tối thiểu; nếu chỉ lookup, không cấp quyền update/delete.
- Ghi audit cho thao tác cập nhật và xóa, gồm actor, source ID, version và số chunk bị tác động.

Khi lấy theo ID, ID khó đoán không thay thế xác thực và phân quyền. Người dùng biết một `chunkId` vẫn phải được kiểm tra quyền đọc nguồn trước khi nhận nội dung.

## 13. Kiểm thử contract và adapter-specific behavior

Vì hành vi native khác nhau theo backend, nên có hai nhóm kiểm thử:

**Contract tests cho thao tác chung:**

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Add một Document | Document được lưu và có thể tìm thấy |
| Similarity search | Trả về nội dung liên quan trong top K |
| Metadata filter | Chỉ trả về dữ liệu khớp điều kiện |
| Delete theo ID | Document không còn xuất hiện trong truy vấn sau đó |
| ID và metadata | Giữ nguyên định danh và metadata cần thiết |

**Adapter-specific tests cho thao tác ngoài contract:**

- Lookup theo ID trả đúng một bản ghi hoặc `Optional.empty()`.
- List theo source/version có phân trang ổn định, không lặp hoặc bỏ sót chunk.
- Upsert thay nội dung, metadata và embedding đồng bộ.
- Retry sau timeout không tạo bản ghi trùng ngoài ý muốn.
- Xóa theo source/version không tác động sang tenant hoặc nguồn khác.
- Hybrid query áp dụng cùng filter ACL cho tất cả nhánh.
- Native schema và index còn tương thích sau migration hoặc nâng phiên bản adapter.

Chạy contract tests trên từng vector store mà ứng dụng hỗ trợ. Không chỉ mock interface vì mock không thể phát hiện khác biệt về filter syntax, upsert semantics, pagination hoặc cách adapter ánh xạ metadata.

## 14. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy `getById` trên VectorStore | Hợp đồng chung không có lookup chính xác phổ quát | Bổ sung repository/adapter riêng |
| Semantic search không trả đúng ID đã biết | Dùng top K để thay cho exact lookup | Tra cứu theo khóa chính bằng repository |
| `add` không cập nhật bản ghi cũ | Adapter không cam kết upsert khi ID trùng | Kiểm tra semantics và dùng native upsert hoặc versioning |
| Nội dung mới nhưng kết quả vẫn theo nội dung cũ | Chỉ cập nhật content, không tạo lại embedding | Cập nhật content và vector cùng một quy trình |
| List theo source bị thiếu hoặc trùng trang | Pagination không có thứ tự ổn định | Dùng keyset/cursor với khóa sắp xếp duy nhất |
| Native query đọc metadata sai kiểu | JSON/JSONB mapping không thống nhất | Chuẩn hóa JSON mapper và kiểu dữ liệu metadata |
| Native SQL làm adapter lỗi sau nâng cấp | Schema nội bộ thay đổi | Quản lý schema/version và contract test khi nâng cấp |
| Lookup theo ID làm lộ dữ liệu tenant khác | Thiếu ACL ở repository | Lấy tenant từ principal và áp dụng filter phía server |

## 15. Ghi nhớ

- `VectorStore` phù hợp với add, semantic search và các thao tác chung mà adapter hỗ trợ.
- Exact lookup theo ID, list theo nguồn, pagination, upsert và hybrid search có thể cần API riêng.
- Không dùng semantic top K để giả lập truy vấn chính xác hoặc duyệt toàn bộ dữ liệu.
- `add` không mặc nhiên có nghĩa upsert; phải xác nhận hành vi của adapter.
- Khi cập nhật nội dung, phải tạo lại embedding tương ứng và giữ đồng bộ metadata.
- Đóng gói native access trong repository/adapter, không để SQL hoặc native client lan vào controller.
- Kiểm thử contract chung và hành vi đặc thù trên backend thật, đặc biệt filter, pagination, update và delete.

Khi tách rõ hợp đồng chung và khả năng riêng của backend, ứng dụng Spring AI có thể giữ được tính linh hoạt của `VectorStore` đồng thời đáp ứng các yêu cầu quản lý dữ liệu, truy vấn chính xác và cập nhật trong môi trường vận hành.
