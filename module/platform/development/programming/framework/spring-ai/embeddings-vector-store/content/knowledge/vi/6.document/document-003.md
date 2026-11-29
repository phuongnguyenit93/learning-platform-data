# Thiết kế metadata cho nguồn, trang, mục, ngôn ngữ và phiên bản

Trong hệ thống RAG, một vector tìm được chỉ hữu ích khi ứng dụng biết nó đến từ đâu, nằm ở phần nào của tài liệu, được viết bằng ngôn ngữ gì và thuộc phiên bản nội dung nào. Metadata cung cấp các thông tin đó cho từng `Document` hoặc chunk. Nhờ metadata, ứng dụng có thể giới hạn phạm vi tìm kiếm, tránh trộn các phiên bản đã cũ, tạo trích dẫn về trang/mục nguồn và hỗ trợ cập nhật hoặc xóa dữ liệu có kiểm soát.

Spring AI biểu diễn một đơn vị nội dung bằng `Document`, gồm ID, text hoặc media và một map metadata. Spring AI không áp đặt một schema metadata duy nhất cho mọi ứng dụng. Nhóm phát triển cần thiết kế bộ khóa nhất quán với nguồn dữ liệu, vector store và nhu cầu truy xuất. Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, các trường nguồn, trang, mục, ngôn ngữ và phiên bản là nền tảng để quản lý tài liệu sau khi chia chunk và lập chỉ mục.

## 1. Metadata giải quyết vấn đề gì?

Embedding mô tả nội dung theo dạng vector. Vector store tìm những vector gần với câu hỏi theo metric được cấu hình. Nhưng điểm tương đồng không cho biết người dùng cần xem bản chính sách nào, đoạn văn nằm ở trang mấy, tài liệu có thuộc tenant hiện tại hay không hoặc nguồn đã bị thay thế chưa.

Metadata bổ sung ngữ cảnh có cấu trúc cho mỗi bản ghi. Một chunk có thể chứa nội dung về điều kiện nghỉ phép cùng các thuộc tính như:

```json
{
  "source_id": "HR-LEAVE-2026",
  "source_name": "Chinh-sach-nghi-phep.pdf",
  "page_number": 8,
  "end_page_number": 8,
  "section_id": "leave.annual.eligibility",
  "section_path": "Nghỉ phép > Nghỉ phép năm > Điều kiện",
  "language": "vi",
  "document_version": "2026.03",
  "version_number": 3,
  "is_current": true
}
```

Đây là schema ví dụ do ứng dụng định nghĩa. Các khóa `source_id`, `section_id`, `language`, `document_version`, `version_number` và `is_current` là metadata tùy chỉnh. Với PDF, Spring AI `PagePdfDocumentReader` sử dụng các khóa trang `page_number`, `end_page_number` và `file_name`; các reader khác có thể bổ sung metadata riêng. Cần giữ nguyên các thông tin hữu ích do reader cung cấp rồi mới bổ sung metadata nghiệp vụ.

Metadata thường được dùng cho năm mục đích:

1. **Truy vết nguồn:** xác định file, URL hoặc bản ghi gốc của chunk.
2. **Định vị nội dung:** tìm lại trang, tiêu đề, mục hoặc vị trí trong tài liệu.
3. **Lọc phạm vi:** giới hạn theo tenant, ngôn ngữ, loại tài liệu, trạng thái hoặc phiên bản.
4. **Quản lý vòng đời:** cập nhật, thay thế và xóa các chunk thuộc một tài liệu hoặc phiên bản.
5. **Hiển thị bằng chứng:** tạo trích dẫn có tên tài liệu, trang và mục để người dùng kiểm tra.

## 2. Phân biệt nội dung, metadata và ID

Ba phần này có vai trò riêng:

| Thành phần | Chứa gì? | Ví dụ | Dùng để |
|---|---|---|---|
| `Document.text` | Nội dung ngôn ngữ tự nhiên của chunk | “Nhân viên được nghỉ phép năm…” | Tạo embedding, tìm kiếm và làm context cho LLM |
| `Document.metadata` | Thuộc tính có cấu trúc về nguồn và chunk | `language=vi`, `page_number=8`, `document_version=2026.03` | Filter, quản lý dữ liệu, truy vết và hiển thị |
| `Document.id` | Định danh duy nhất của một bản ghi trong vector store | `HR-LEAVE-2026:v2026.03:chunk-0008` | Upsert, xóa, đối chiếu và chống tạo bản ghi trùng |

Không nên nhồi toàn bộ metadata vào `text` chỉ để phục vụ filter. Vector store cần lưu metadata có cấu trúc để truy vấn có điều kiện; nội dung text nên tập trung vào thông tin cần biểu diễn ngữ nghĩa. Nếu muốn đưa một phần metadata vào embedding, phải cấu hình có chủ đích và đánh giá ảnh hưởng đến token cũng như chất lượng tìm kiếm.

`Document.id` không phải `source_id`. Một tài liệu gốc có thể được chia thành hàng trăm chunk, mỗi chunk có ID riêng nhưng cùng `source_id`. Một tài liệu được phát hành nhiều phiên bản vẫn có cùng định danh logic của nguồn, nhưng mỗi phiên bản có tập chunk riêng.

## 3. Thiết kế bộ khóa metadata nhất quán

Nên thống nhất quy ước khóa trước khi viết ingestion pipeline. Dùng tên khóa chữ thường theo `snake_case`, giữ kiểu dữ liệu ổn định và tránh nhiều tên khác nhau cho cùng một ý nghĩa.

### 3.1. Metadata về nguồn tài liệu

| Khóa đề xuất | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `source_id` | String | ID ổn định của tài liệu logic trong hệ thống nguồn |
| `source_name` | String | Tên hiển thị của tài liệu |
| `source_uri` | String | URI hoặc mã tham chiếu để ứng dụng tìm lại nguồn |
| `source_type` | String | Loại nguồn như `pdf`, `html`, `docx`, `markdown`, `database` |
| `source_checksum` | String | Hash của nội dung nguồn tại thời điểm ingest |
| `source_owner` | String | Đơn vị hoặc hệ thống sở hữu nguồn, nếu cần |

`source_id` nên ổn định qua các lần cập nhật tên file hoặc vị trí lưu trữ. Không dùng tên file làm định danh duy nhất vì hai thư mục có thể chứa file trùng tên và tên file có thể thay đổi. `source_uri` nên là đường dẫn chuẩn hoặc mã tham chiếu do ứng dụng quản lý; tránh lưu URL ký số có thời hạn, token truy cập hoặc thông tin xác thực.

Một số reader có khóa riêng, chẳng hạn `TextReader` thêm `source` và `charset`, còn PDF reader có `file_name`. Nên giữ lại metadata gốc có ích và ánh xạ sang schema chuẩn của ứng dụng khi cần; tránh ghi đè cùng một khóa nhưng thay đổi ý nghĩa giữa các loại reader.

Hash giúp phát hiện nguồn có thay đổi. Có thể dùng SHA-256 trên byte gốc của file để nhận diện phiên bản nguồn, hoặc hash nội dung đã chuẩn hóa để phát hiện thay đổi về text. Cần ghi rõ cách tính hash vì hai loại checksum không có cùng ý nghĩa.

### 3.2. Metadata về trang và vị trí

| Khóa đề xuất | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `page_number` | Integer | Trang bắt đầu của chunk |
| `end_page_number` | Integer | Trang kết thúc của chunk |
| `printed_page_label` | String | Số trang in trên tài liệu, nếu khác số trang vật lý |
| `section_id` | String | ID ổn định của mục hoặc heading |
| `section_title` | String | Tiêu đề mục hiện tại |
| `section_path` | String | Đường dẫn phân cấp từ chương đến mục |
| `paragraph_index` | Integer | Vị trí đoạn văn trong phạm vi đã quy ước |
| `char_start` / `char_end` | Integer | Offset ký tự trong nội dung chuẩn hóa, nếu có thể duy trì chính xác |

Spring AI `PagePdfDocumentReader` có thể tạo một `Document` cho một hoặc nhiều trang tùy `pagesPerDocument`. Reader cung cấp `page_number` và `end_page_number` để biểu diễn khoảng trang của document. Nếu tài liệu có số trang in khác với chỉ số trang vật lý trong PDF, hãy lưu riêng `printed_page_label`; không ghi đè `page_number` do reader tạo.

Với tài liệu HTML hoặc Markdown, khái niệm trang có thể không tồn tại. Không nên tự tạo `page_number` giả. Khi đó, dùng `section_path`, `heading_id`, URL fragment hoặc offset để định vị nội dung. Metadata không có giá trị nên được bỏ qua thay vì lưu `null` hoặc chuỗi rỗng.

Ví dụ đọc PDF theo từng trang để giữ thông tin vị trí:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

public class PdfPageReaderExample {

    public List<Document> readPages() {
        PagePdfDocumentReader reader = new PagePdfDocumentReader(
            new ClassPathResource("knowledge/refund-policy.pdf"),
            PdfDocumentReaderConfig.builder()
                .withPagesPerDocument(1)
                .build()
        );

        return reader.read();
    }
}
```

Với `pagesPerDocument(1)`, mỗi `Document` đầu ra tương ứng một trang. Nếu cấu hình gom nhiều trang, `page_number` và `end_page_number` biểu diễn khoảng trang của document đó. Sau khi đọc, có thể lấy metadata từ `document.getMetadata()` để kế thừa khi tạo các chunk nhỏ hơn.

### 3.3. Metadata về ngôn ngữ

| Khóa đề xuất | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `language` | String | Mã ngôn ngữ của chunk theo BCP 47 |
| `language_source` | String | Cách xác định ngôn ngữ, ví dụ `declared`, `detected`, `inherited` |

Nên dùng language tag chuẩn như `vi`, `en`, `en-US`, `zh-Hans` thay vì tự đặt các giá trị như `Vietnamese`, `VN` hoặc `tieng_viet`. Quy ước chuẩn giúp filter và thống kê không bị chia thành nhiều giá trị tương đương.

Ngôn ngữ cần được gán ở mức chunk khi một tài liệu có nhiều ngôn ngữ. Nếu toàn bộ tài liệu cùng một ngôn ngữ, có thể kế thừa giá trị từ metadata nguồn. Nếu một chunk chứa hai ngôn ngữ, cần có quy tắc rõ ràng: gán ngôn ngữ chính, tách chunk theo ngôn ngữ hoặc đánh dấu `mul` theo chính sách ứng dụng. Không nên gán ngôn ngữ của toàn file cho mọi chunk khi tài liệu có phần song ngữ đáng kể.

### 3.4. Metadata về phiên bản và hiệu lực

| Khóa đề xuất | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `document_version` | String | Nhãn phiên bản hiển thị, ví dụ `2026.03` hoặc `v3.2` |
| `version_number` | Integer | Số phiên bản dùng cho so sánh số học nếu quy trình có thứ tự tăng |
| `is_current` | Boolean | Chunk thuộc phiên bản hiện hành hay không |
| `published_at` | String | Thời điểm phát hành theo ISO 8601 |
| `valid_from` / `valid_to` | Long (epoch milliseconds) | Khoảng thời gian nội dung có hiệu lực, thuận tiện cho phép so sánh số |
| `ingested_at` | String | Thời điểm chunk được đưa vào vector store |

`document_version` là nhãn nghiệp vụ; không nên dùng phép so sánh chuỗi để suy ra phiên bản mới nhất. Ví dụ, so sánh từ điển giữa `v10` và `v9` có thể không cho thứ tự mong muốn. Nếu cần so sánh hoặc filter theo thứ tự, lưu thêm `version_number` dạng số hoặc dùng timestamp có quy ước rõ ràng.

Với `valid_from` và `valid_to`, nên thống nhất một kiểu cho toàn index. Epoch milliseconds dạng `Long` phù hợp khi cần filter theo khoảng thời gian số. Với các mốc dùng để hiển thị như `published_at` và `ingested_at`, có thể lưu chuỗi ISO 8601 theo UTC, ví dụ `2026-11-28T08:00:00Z`; không trộn timezone hoặc định dạng ngày khác nhau trong cùng một khóa.

`is_current` giúp filter chỉ lấy phiên bản hiện hành. Nếu cần truy vấn lịch sử, ứng dụng có thể bỏ filter này hoặc chỉ định `document_version` cụ thể. Với tài liệu có hiệu lực theo ngày, cần phân biệt ngày phát hành với khoảng thời gian hiệu lực: một chính sách được phát hành hôm nay có thể chỉ có hiệu lực từ tháng sau.

Không nên chỉ đổi metadata của một vài chunk khi phát hành phiên bản mới. Toàn bộ chunk của phiên bản cũ và mới cần được chuyển trạng thái nhất quán. Với index lớn, có thể tạo tập dữ liệu phiên bản mới, kiểm tra đủ số chunk rồi chuyển một con trỏ phát hành ở hệ thống quản lý nguồn để truy vấn không nhìn thấy trạng thái nửa cũ nửa mới.

### 3.5. Metadata về chunk và phạm vi truy cập

| Khóa đề xuất | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `chunk_index` | Integer | Thứ tự chunk trong tài liệu/phiên bản |
| `chunk_count` | Integer | Tổng số chunk trong tài liệu/phiên bản sau khi ingest hoàn tất |
| `chunking_version` | String | Phiên bản quy tắc chia chunk |
| `chunk_checksum` | String | Hash của nội dung chunk đã chuẩn hóa |
| `tenant_id` | String | Tenant sở hữu dữ liệu trong hệ thống nhiều tenant |
| `collection_id` | String | Kho tri thức hoặc tập dữ liệu logic |
| `access_scope` | String | Phạm vi truy cập do ứng dụng định nghĩa, nếu mô hình quyền đơn giản |

Mỗi chunk cần giữ `source_id`, phiên bản, vị trí và phạm vi truy cập của nguồn cha. Nếu metadata nguồn bị mất trong bước chunking, ứng dụng sẽ không thể tạo trích dẫn hoặc lọc đúng sau khi vector đã được lưu.

`tenant_id` và các thuộc tính quyền truy cập phải được tạo từ dữ liệu đã xác thực ở server. Không tin metadata do client tự gửi lên để quyết định phạm vi được phép tìm kiếm. Với ACL phức tạp, lưu quan hệ người dùng/nhóm/quyền trong hệ thống phân quyền chuyên biệt và áp dụng bộ lọc tương ứng trong retrieval. Metadata filter là một lớp giới hạn kết quả, không tự thay thế cơ chế xác thực và phân quyền.

## 4. Chọn kiểu dữ liệu để filter hoạt động ổn định

Spring AI lưu metadata của `Document` dưới dạng `Map<String, Object>`. Về mặt thiết kế, nên ưu tiên các giá trị đơn giản và nhất quán:

- String cho ID, tên nguồn, language tag, loại tài liệu và nhãn phiên bản.
- Integer hoặc Long cho số trang, số thứ tự, số phiên bản và timestamp số.
- Boolean cho các cờ như `is_current` hoặc `is_public`.
- Decimal cho giá trị số cần so sánh, nếu backend hỗ trợ đúng kiểu.

Không nên trộn kiểu dữ liệu của cùng một khóa giữa các document. Ví dụ, `version_number` không được lúc là chuỗi `"3"`, lúc là số `3`; `page_number` không nên có lúc là số nguyên, lúc là `"page 8"`. Metadata filter dùng toán tử so sánh sẽ khó dự đoán khi kiểu dữ liệu không thống nhất.

Một số vector store có thể lưu metadata JSON lồng nhau hoặc danh sách, nhưng khả năng filter portable của các adapter không giống nhau. Nếu một trường cần được lọc thường xuyên, hãy ưu tiên scalar field. Dữ liệu mô tả phong phú hoặc cấu trúc ACL phức tạp có thể lưu trong cơ sở dữ liệu nghiệp vụ, chỉ giữ ID tham chiếu trong metadata.

Không lưu giá trị `null` vào metadata. `Document.Builder` yêu cầu metadata key và value không null; `Map.of(...)` của Java cũng không cho phép key/value null. Khi một thuộc tính không có, hãy bỏ qua khóa đó. Nếu cần phân biệt “không có giá trị” với “không áp dụng”, dùng trạng thái có quy ước rõ ràng như `language_status=unknown` thay vì chuỗi rỗng.

## 5. Xây dựng Document với metadata nguồn và vị trí

Ví dụ sau tạo một chunk từ nội dung trang PDF. Metadata trang đã được reader cung cấp; ứng dụng bổ sung định danh nguồn, mục, ngôn ngữ, phiên bản và tenant.

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class KnowledgeDocumentFactory {

    public Document createChunk(
        String chunkText,
        String chunkId,
        Map<String, Object> readerMetadata,
        String tenantId
    ) {
        if (chunkText == null || chunkText.isBlank()) {
            throw new IllegalArgumentException("chunkText không được rỗng");
        }
        if (chunkId == null || chunkId.isBlank()) {
            throw new IllegalArgumentException("chunkId không được rỗng");
        }
        if (readerMetadata == null) {
            throw new IllegalArgumentException("readerMetadata không được null");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId phải lấy từ ngữ cảnh đã xác thực");
        }

        Map<String, Object> metadata = new HashMap<>(readerMetadata);

        metadata.put("source_id", "HR-LEAVE-2026");
        metadata.put("source_name", "Chinh-sach-nghi-phep.pdf");
        metadata.put("source_type", "pdf");
        metadata.put("section_id", "leave.annual.eligibility");
        metadata.put("section_title", "Điều kiện nghỉ phép năm");
        metadata.put("section_path", "Nghỉ phép > Nghỉ phép năm > Điều kiện");
        metadata.put("language", "vi");
        metadata.put("document_version", "2026.03");
        metadata.put("version_number", 3);
        metadata.put("is_current", true);
        metadata.put("tenant_id", tenantId);

        return Document.builder()
            .id(chunkId)
            .text(chunkText)
            .metadata(metadata)
            .build();
    }
}
```

`readerMetadata` cần được lấy từ `Document` nguồn do reader tạo, chẳng hạn `page_number`, `end_page_number` và `file_name` của `PagePdfDocumentReader`. Ví dụ giả định `chunkText` đã được tách từ đúng trang hoặc khoảng trang tương ứng. Khi một chunk ghép nội dung từ nhiều trang, phải đặt `page_number` là trang bắt đầu và `end_page_number` là trang kết thúc; không gán một trang đơn lẻ nếu chunk trải qua nhiều trang.

ID `chunkId` phải duy nhất trong vector store. Có thể tạo theo cấu trúc `source_id:document_version:chunking_version:chunk_index`, hoặc dùng UUID/deterministic hash. Nếu quy tắc chunking thay đổi, đưa phiên bản chunking vào ID giúp tránh ghi đè nhầm chunk cũ khi số thứ tự vẫn giống nhau nhưng nội dung đã khác.

### Giữ metadata khi chia chunk

Pipeline có thể bắt đầu bằng một `Document` đại diện cho trang hoặc tài liệu, rồi chia thành nhiều `Document` nhỏ. Hãy xác minh metadata được transformer giữ lại trong phiên bản Spring AI đang dùng. Nếu splitter hoặc transformer không giữ đầy đủ metadata, cần merge metadata nguồn vào từng chunk sau khi chia.

Quy trình khái quát:

```mermaid
flowchart TD
    A[DocumentReader đọc nguồn] --> B[Document nguồn + metadata]
    B --> C[Trích xuất trang và heading]
    C --> D[Chia nội dung thành chunk]
    D --> E[Gắn source, page, section, language, version]
    E --> F[Tạo chunk ID ổn định]
    F --> G[Kiểm tra schema metadata]
    G --> H[Embedding và ghi VectorStore]
```

Không lấy metadata của chunk trước rồi gắn nguyên vẹn cho mọi chunk sau nếu giá trị có tính định vị. `source_id`, `language` và `document_version` thường được kế thừa; `page_number`, `section_id`, `section_path`, `chunk_index`, `char_start` và `char_end` cần được xác định lại theo nội dung từng chunk.

## 6. Dùng metadata để lọc tìm kiếm

Khi truy vấn, metadata filter giới hạn tập vector được phép tham gia tìm kiếm tương đồng. Ví dụ, một hệ thống tri thức nội bộ chỉ muốn tìm tài liệu tiếng Việt, thuộc tenant hiện tại và đang là phiên bản hiện hành.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
        String question,
        String authenticatedTenantId
    ) {
        FilterExpressionBuilder filter = new FilterExpressionBuilder();
        var scope = filter.and(
            filter.eq("tenant_id", authenticatedTenantId),
            filter.eq("language", "vi")
        );
        var currentVersion = filter.eq("is_current", true);

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(filter.and(scope, currentVersion).build())
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong ví dụ, `authenticatedTenantId` phải được lấy từ principal hoặc security context ở server. Không nhận trực tiếp tenant ID từ query parameter rồi dùng làm ranh giới dữ liệu. Filter được xây dựng bằng `FilterExpressionBuilder`, tránh ghép chuỗi tùy ý và giúp biểu diễn điều kiện theo kiểu có cấu trúc.

Có thể dùng thêm điều kiện về nguồn hoặc phiên bản:

```java
var filter = new FilterExpressionBuilder();
var expression = filter.and(
    filter.eq("source_id", "HR-LEAVE-2026"),
    filter.eq("document_version", "2026.03"),
    filter.gte("page_number", 5)
).build();

SearchRequest request = SearchRequest.builder()
    .query("Điều kiện được nghỉ phép năm là gì?")
    .topK(10)
    .filterExpression(expression)
    .build();
```

Toán tử và kiểu dữ liệu được hỗ trợ có thể khác giữa các vector store. Spring AI cung cấp filter abstraction portable, nhưng adapter/backend vẫn cần hỗ trợ biểu thức cụ thể. Hãy kiểm tra tài liệu của vector store đang dùng và kiểm thử filter trên dữ liệu thật, nhất là các phép so sánh ngày, số và trạng thái null.

Metadata được ghi vào lúc ingest phải hiện diện trên mọi chunk. Nếu chỉ gắn `tenant_id` cho một số chunk, các chunk còn lại không thể được lọc theo cùng quy tắc. Tương tự, nếu muốn xóa toàn bộ phiên bản tài liệu bằng filter, mọi chunk phải mang đủ `source_id` và `document_version`.

## 7. Quản lý phiên bản tài liệu và cập nhật index

Giả sử chính sách nghỉ phép có phiên bản `2026.03` và sau đó được thay bằng `2026.07`. Có thể quản lý theo quy trình sau:

1. Giữ nguyên `source_id` để biểu thị cùng một tài liệu logic.
2. Gán `document_version=2026.07` cho toàn bộ chunk mới.
3. Đặt `version_number` tương ứng và `is_current=true` cho phiên bản mới.
4. Xác nhận số chunk, metadata và embedding của phiên bản mới đã được ghi đầy đủ.
5. Chuyển phiên bản cũ thành `is_current=false` hoặc xóa các chunk cũ theo chính sách lưu trữ.
6. Chỉ chuyển trạng thái phát hành sau khi index mới đã sẵn sàng để truy vấn.

Không nên ghi đè nội dung phiên bản cũ mà vẫn giữ cùng chunk ID nếu cần khả năng audit hoặc truy xuất lịch sử. ID nên phân biệt phiên bản để hai bản không đè lên nhau. Nếu chỉ lưu bản hiện hành, có thể xóa phiên bản cũ sau khi xác nhận phiên bản mới đã được lập chỉ mục thành công.

Ví dụ xóa một phiên bản cụ thể bằng metadata filter:

```java
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentVersionCleaner {

    private final VectorStore vectorStore;

    public DocumentVersionCleaner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteVersion(String sourceId, String version) {
        var filter = new org.springframework.ai.vectorstore.filter.FilterExpressionBuilder();
        var expression = filter.and(
            filter.eq("source_id", sourceId),
            filter.eq("document_version", version)
        ).build();

        vectorStore.delete(expression);
    }
}
```

Đối với index lớn hoặc có yêu cầu sẵn sàng cao, cân nhắc index versioning hoặc blue-green ingestion. Tạo dữ liệu mới trong một collection/index riêng, kiểm tra chất lượng và số lượng chunk, rồi chuyển cấu hình truy vấn sang phiên bản index mới. Cách này tránh trạng thái trong đó một phần chunk mới đã được ghi nhưng phần còn lại vẫn là phiên bản cũ.

## 8. Dùng metadata để tạo trích dẫn nguồn

Sau khi vector store trả về `Document`, ứng dụng có thể đọc metadata để hiển thị nguồn cho người dùng:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public record SourceCitation(
    String sourceId,
    String sourceName,
    String sectionPath,
    Integer pageNumber,
    Integer endPageNumber,
    String documentVersion
) {

    public static SourceCitation from(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        return new SourceCitation(
            (String) metadata.get("source_id"),
            (String) metadata.get("source_name"),
            (String) metadata.get("section_path"),
            asInteger(metadata.get("page_number")),
            asInteger(metadata.get("end_page_number")),
            (String) metadata.get("document_version")
        );
    }

    private static Integer asInteger(Object value) {
        return value instanceof Number number ? number.intValue() : null;
    }
}
```

Lớp citation chỉ trích xuất thông tin để hiển thị. Khi người dùng nhấn vào nguồn, backend nên dùng `source_id` và vị trí trang/mục để tìm tài liệu gốc qua dịch vụ đã kiểm tra quyền. Không nên trả trực tiếp đường dẫn nội bộ, bucket URI, file path hoặc URL có chữ ký truy cập trong metadata cho client.

Với PDF, citation có thể hiển thị `source_name`, `page_number` hoặc khoảng `page_number–end_page_number` và `section_path`. Với HTML, dùng tiêu đề và URL fragment. Với tài liệu trong cơ sở dữ liệu, dùng mã bản ghi và tên trường nghiệp vụ. Metadata nguồn cần đủ chính xác để người dùng mở đúng phiên bản đã được truy xuất.

## 9. Lưu metadata trong PGvector và các vector store khác

Spring AI `PgVectorStore` lưu metadata trong cột JSONB mặc định có tên `metadata`. Các filter metadata portable được chuyển thành biểu thức JSON path của PostgreSQL để lọc. Điều này cho phép ứng dụng lưu nhiều khóa tùy chỉnh mà không cần tạo một cột SQL riêng cho từng thuộc tính.

Tuy vậy, JSONB không làm cho mọi schema đều tự động hiệu quả. Cần:

- Giữ tên khóa và kiểu dữ liệu nhất quán.
- Chỉ lưu metadata cần cho truy xuất, quản lý và hiển thị.
- Đánh giá hiệu năng của các filter thường dùng với dữ liệu có quy mô thật.
- Cân nhắc index hoặc bảng quan hệ riêng cho các truy vấn nghiệp vụ phức tạp.
- Kiểm tra khả năng filter của adapter khi chuyển từ PGvector sang backend khác.

Các abstraction của Spring AI giúp viết filter dùng chung, nhưng không bảo đảm mọi vector store hỗ trợ mọi toán tử hoặc có cùng hiệu năng. Nếu ứng dụng phụ thuộc vào lọc phiên bản, ngôn ngữ hoặc tenant, cần đưa các điều kiện này vào bộ kiểm thử tích hợp khi đổi backend.

## 10. Những lỗi thiết kế metadata thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng tên file làm `source_id` | Trùng ID giữa thư mục hoặc nguồn khác nhau | Tạo ID ổn định từ hệ thống nguồn |
| Chỉ lưu `source_id` trên document cha | Chunk sau chia không truy vết được nguồn | Kế thừa metadata nguồn vào mọi chunk |
| Ghi đè `page_number` bằng số trang in | Citation mở sai trang PDF | Lưu số trang vật lý và nhãn trang in ở hai khóa riêng |
| Dùng tên ngôn ngữ tự do | Filter bị phân mảnh giữa `Vietnamese`, `vi`, `VN` | Chuẩn hóa language tag BCP 47 |
| Dùng chuỗi để so sánh phiên bản số | `v10` có thể bị sắp trước/sau `v9` sai mong muốn | Tách nhãn hiển thị và `version_number` dạng số |
| Không có cờ phiên bản hiện hành | Kết quả trả cả chính sách cũ và mới | Lưu trạng thái hiệu lực và filter rõ ràng |
| Metadata có kiểu dữ liệu không đồng nhất | Filter số hoặc boolean cho kết quả không dự đoán | Quy định kiểu dữ liệu cho từng khóa |
| Tin tenant do client gửi | Có nguy cơ truy xuất chéo dữ liệu | Lấy tenant từ security context và áp dụng filter ở server |
| Lưu URL ký số hoặc token trong metadata | Lộ thông tin truy cập, dữ liệu nhạy cảm | Lưu ID tham chiếu và resolve nguồn qua backend |
| Đổi schema metadata mà không re-index | Một phần index thiếu khóa hoặc dùng tên khóa cũ | Có schema version và kế hoạch backfill/re-index |

## 11. Kiểm thử chất lượng metadata

Metadata cần được kiểm tra ngay trong ingestion pipeline và trong truy vấn. Có thể xây dựng bộ kiểm thử theo các nhóm sau:

1. **Schema completeness:** mọi chunk có `source_id`, `language`, `document_version` và các trường định vị phù hợp với loại nguồn.
2. **Type consistency:** `page_number`, `version_number`, `chunk_index` là số; `is_current` là boolean; các ID và language tag là chuỗi.
3. **Page correctness:** trang bắt đầu không lớn hơn trang kết thúc; số trang nằm trong phạm vi nguồn; chunk nhiều trang có khoảng trang chính xác.
4. **Section correctness:** `section_path` phản ánh đúng heading cha/con; chunk không vô tình kế thừa section của phần trước.
5. **Language correctness:** ngôn ngữ của chunk phù hợp nội dung, đặc biệt với tài liệu song ngữ.
6. **Version isolation:** truy vấn `is_current=true` không trả chunk từ phiên bản cũ; truy vấn lịch sử có thể chọn đúng `document_version`.
7. **Tenant isolation:** truy vấn của tenant A không trả tài liệu của tenant B.
8. **Lifecycle correctness:** cập nhật hoặc xóa một `source_id` và version không ảnh hưởng đến tài liệu khác.
9. **Citation resolution:** metadata của kết quả tìm kiếm mở được đúng nguồn và đúng vị trí thông qua backend có kiểm tra quyền.

Nên dùng một tập tài liệu mẫu có PDF nhiều trang, HTML có heading lồng nhau, tài liệu đa ngôn ngữ và tài liệu có ít nhất hai phiên bản. Kiểm thử cả metadata lưu thực tế trong vector store và metadata được trả về sau `similaritySearch`, vì một số adapter có thể chuyển đổi kiểu dữ liệu hoặc giới hạn trường lưu trữ.

## 12. Checklist thiết kế metadata trước khi ingest

- [ ] Có `source_id` ổn định, không phụ thuộc tên file hoặc URL tạm thời.
- [ ] Mọi chunk giữ `source_id`, `document_version` và metadata phạm vi truy cập.
- [ ] `source_uri` là tham chiếu an toàn, không chứa credential hoặc signed token.
- [ ] Metadata trang dùng `page_number` và `end_page_number` nhất quán; phân biệt số trang vật lý với nhãn in.
- [ ] Metadata mục có `section_id`, `section_title` và/hoặc `section_path`.
- [ ] `language` dùng language tag chuẩn và được xác định ở mức chunk khi cần.
- [ ] Phiên bản có nhãn hiển thị, số thứ tự hoặc timestamp rõ ràng và trạng thái hiện hành.
- [ ] `Document.id` duy nhất cho từng chunk và phân biệt phiên bản/chunking version.
- [ ] Kiểu dữ liệu của từng metadata key được thống nhất; không lưu null hoặc chuỗi rỗng tùy tiện.
- [ ] Filter được kiểm thử trên vector store thật, gồm tenant, language, version và source.
- [ ] Citation mở đúng tài liệu, trang và mục qua backend kiểm tra quyền.
- [ ] Có chiến lược backfill, re-index, thay thế và xóa metadata khi schema thay đổi.

Thiết kế metadata tốt giúp mỗi vector có thể truy ngược về tài liệu gốc, vị trí và phiên bản cụ thể. Khi metadata được gắn nhất quán ở cấp chunk, Spring AI `VectorStore` có thể lọc kết quả theo phạm vi dữ liệu, còn ứng dụng có thể trình bày bằng chứng rõ ràng và quản lý vòng đời tài liệu một cách có kiểm soát.

## 13. Tài liệu tham khảo

- [Spring AI — Document API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html): cấu trúc ID, text/media và metadata của `Document`.
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter` và metadata từ reader.
- [Spring AI — PagePdfDocumentReader API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/pdf/PagePdfDocumentReader.html): cách reader nhóm trang và các khóa metadata trang.
- [Spring AI — Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): filter string, `FilterExpressionBuilder` và cách phân vùng index dùng metadata.
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): lưu metadata và thực thi filter trên PostgreSQL JSONB.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL tạo điều kiện metadata có cấu trúc.
