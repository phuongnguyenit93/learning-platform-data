# Giữ metadata nguồn khi tách một tài liệu thành nhiều đoạn

Trong ứng dụng **SPRING_AI_RAG**, một tài liệu nguồn có thể được tách thành hàng chục hoặc hàng nghìn chunk trước khi tạo embedding và ghi vào vector store. Sau khi tách, mỗi chunk phải giữ được mối liên hệ với tài liệu gốc: nó đến từ file nào, phiên bản nào, tenant nào, trang hoặc mục nào, được nạp trong lần chạy nào và có thể mở lại nguồn ở đâu.

Nếu chỉ lưu nội dung chunk và vector, hệ thống có thể tìm được một đoạn có vẻ phù hợp nhưng không biết đoạn đó thuộc tài liệu nào hoặc ở vị trí nào. Khi cần dẫn nguồn, xử lý tài liệu hết hiệu lực, xóa dữ liệu theo yêu cầu hoặc điều tra câu trả lời sai, việc thiếu metadata khiến ứng dụng không thể truy ngược chính xác. Vì vậy, metadata nguồn cần đi cùng nội dung xuyên suốt pipeline đọc, chuẩn hóa, chia đoạn, embedding, lưu trữ và truy xuất.

## 1. Metadata nguồn là dấu vết của tài liệu

Metadata nguồn mô tả tài liệu trước khi chia đoạn. Ví dụ, một file `security-policy-v3.pdf` có thể có các thuộc tính:

| Metadata nguồn | Ví dụ | Mục đích |
| --- | --- | --- |
| `source_document_id` | `SEC-POLICY-001` | Định danh ổn định của tài liệu logic |
| `source_version` | `3.0` | Phiên bản nội dung nguồn |
| `source_ref` | `repo://policies/security/SEC-POLICY-001` | Tham chiếu để tra cứu tài liệu gốc |
| `source_filename` | `security-policy-v3.pdf` | Tên file để hiển thị và điều tra |
| `source_checksum` | `sha256:...` | Phát hiện file nguồn thay đổi |
| `tenant_id` | `tenant-42` | Phạm vi dữ liệu do máy chủ xác định |
| `language` | `vi-VN` | Ngôn ngữ nội dung |
| `ingestion_run_id` | `ing-2026-11-28-001` | Lần pipeline đã xử lý tài liệu |
| `ingested_at_epoch_ms` | `1795852800000` | Thời điểm nạp vào hệ thống |

Sau khi chia, mỗi chunk cần thêm metadata riêng như `chunk_index`, `chunk_count`, `chunking_version` và `chunk_id`. Một số metadata nguồn được sao chép vào tất cả chunk để có thể lọc từng chunk độc lập. Những metadata khác như vị trí ký tự hoặc trang có thể cần tính lại theo chunk.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Document nguồn + metadata]
    B --> C[DocumentTransformer / TokenTextSplitter]
    C --> D1[Chunk 0 + metadata nguồn + metadata chunk]
    C --> D2[Chunk 1 + metadata nguồn + metadata chunk]
    C --> D3[Chunk n + metadata nguồn + metadata chunk]
    D1 --> E[Embedding]
    D2 --> E
    D3 --> E
    E --> F[Vector store]
    F --> G[Truy xuất chunk]
    G --> H[Tra cứu metadata nguồn và vị trí]
    H --> I[Câu trả lời và citation]
```

## 2. Phân biệt metadata nguồn và metadata chunk

Không nên gom mọi thuộc tính vào một nhóm chung. Hai lớp metadata trả lời hai câu hỏi khác nhau:

| Nhóm | Câu hỏi cần trả lời | Field thường gặp |
| --- | --- | --- |
| Nguồn | Chunk đến từ tài liệu và revision nào? | `source_document_id`, `source_version`, `source_ref`, `source_checksum`, `tenant_id`, `language` |
| Vị trí nguồn | Nội dung chunk nằm ở đâu trong tài liệu? | `page_number`, `page_start`, `page_end`, `section_path`, `heading_path`, `char_start`, `char_end` |
| Chunk | Chunk này là phần nào trong tập chunk? | `chunk_id`, `chunk_index`, `chunk_count`, `parent_document_id` |
| Pipeline | Chunk được tạo bằng quy trình nào? | `ingestion_run_id`, `chunking_strategy`, `chunking_version`, `embedding_model` |

Ví dụ, `source_document_id = SEC-POLICY-001` giống nhau trên mọi chunk của tài liệu. `chunk_index` thay đổi theo từng chunk. `chunking_version` giống nhau trong cùng một lần lập chỉ mục, nhưng thay đổi khi quy tắc chia đoạn được nâng cấp. `page_number` chỉ chính xác nếu nội dung nguồn được chia ở cấp trang hoặc splitter có khả năng xác định vị trí trang của chunk.

Giữ riêng hai lớp giúp hệ thống trả lời được cả “đây là tài liệu nào?” và “đây là đoạn nào của tài liệu?”. Chỉ lưu `source_filename` là chưa đủ vì hai tài liệu khác nhau có thể trùng tên, file có thể được đổi tên và cùng một tài liệu có nhiều phiên bản.

## 3. Spring AI Document và việc sao chép metadata

Trong Spring AI, `Document` chứa nội dung văn bản hoặc media, một ID duy nhất và một map metadata. `DocumentReader` tạo các Document từ nguồn dữ liệu; `DocumentTransformer` biến đổi danh sách Document; `VectorStore` có thể ghi các Document đã được xử lý.

`TokenTextSplitter` là một `DocumentTransformer`. Theo tài liệu Spring AI 2.1.0, metadata của Document nguồn được giữ lại và sao chép sang các chunk được tạo từ Document đó. Vì vậy, các field như `source`, `source_ref`, `tenant_id`, `source_version` hoặc `language` đã có trên Document trước khi chia sẽ xuất hiện trên các chunk đầu ra. Splitter không tự suy ra mọi metadata đặc thù nghiệp vụ như `chunk_index`, `source_checksum`, `heading_path` hoặc `ingestion_run_id`; ứng dụng cần bổ sung các field này nếu quy trình yêu cầu. <Link url="https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html" title="Spring AI ETL Pipeline" />

Ví dụ một Document nguồn có metadata:

```java
Map<String, Object> sourceMetadata = Map.of(
        "source_document_id", "SEC-POLICY-001",
        "source_version", "3.0",
        "source_ref", "repo://policies/security/SEC-POLICY-001",
        "source_filename", "security-policy-v3.pdf",
        "source_checksum", "sha256:ab12cd34",
        "tenant_id", "tenant-42",
        "language", "vi-VN"
);

Document sourceDocument = new Document(
        "reader-doc-001",
        extractedText,
        sourceMetadata
);
```

Khi truyền `sourceDocument` vào `TokenTextSplitter`, metadata nguồn được sao chép vào từng Document chunk. Đây là cơ chế hữu ích để duy trì provenance mà không cần tự thêm lại từng field sau mỗi bước chia đoạn.

Tuy vậy, cần phân biệt **metadata được copy** với **ID được giữ nguyên**. ID của một Document là định danh của chính đối tượng đó. Đừng dùng ID của Document nguồn làm ID chung cho mọi chunk. Hãy lưu ID nguồn vào một field riêng, sau đó tạo ID riêng, ổn định cho từng chunk trước khi ghi vào vector store. Spring AI `Document` hỗ trợ tạo Document với ID tường minh và metadata tương ứng. <Link url="https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html" title="Spring AI Document API" />

## 4. Chuẩn bị metadata trước khi chia

Metadata nguồn cần được gắn trước khi gọi splitter. Nếu đợi đến sau khi chia rồi mới cố đoán nguồn từ nội dung, việc ghép chunk về đúng tài liệu trở nên dễ sai, nhất là khi một batch chứa nhiều tài liệu có nội dung tương tự.

Một bước chuẩn bị có thể thực hiện:

1. Lấy `source_document_id`, `tenant_id`, version và trạng thái từ catalog hoặc hệ thống nghiệp vụ tin cậy.
2. Lấy `source_ref`, tên file và thông tin vị trí từ DocumentReader hoặc bộ trích xuất.
3. Tính checksum của file hoặc nội dung chuẩn hóa để nhận biết revision.
4. Chuẩn hóa ngôn ngữ, loại tài liệu và thời gian nạp.
5. Tạo Document nguồn với đầy đủ metadata rồi mới chia.

Ví dụ, khi reader đã tạo Document nhưng chưa có metadata nghiệp vụ, có thể tạo một bản Document mới mang metadata đã bổ sung:

```java
if (!readerDocument.isText() || readerDocument.getText() == null) {
    throw new IllegalArgumentException("A text Document is required for this splitter");
}

Map<String, Object> metadata = new HashMap<>(readerDocument.getMetadata());
metadata.put("source_document_id", sourceDocumentId);
metadata.put("source_version", sourceVersion);
metadata.put("source_checksum", sourceChecksum);
metadata.put("tenant_id", authenticatedTenantId);
metadata.put("language", languageTag);
metadata.put("ingestion_run_id", ingestionRunId);

Document sourceWithMetadata = new Document(
        readerDocument.getId(),
        readerDocument.getText(),
        Map.copyOf(metadata)
);
```

Các biến như `sourceDocumentId`, `sourceVersion`, `authenticatedTenantId` và `sourceChecksum` cần đến từ nguồn dữ liệu đáng tin cậy. Nếu reader trả về Document media thay vì text, hãy xử lý loại nội dung phù hợp trước khi tạo Document văn bản mới; không gọi `getText()` trên media Document.

`Document` metadata trong Spring AI dùng `Map<String, Object>`, nhưng các giá trị nên thuộc kiểu scalar đơn giản như String, Integer, Float hoặc Boolean để tương thích vector database. Không đặt `null` vào map metadata. Nếu field tùy chọn chưa có, hãy bỏ field đó thay vì ghi `null` hoặc chuỗi rỗng gây khó phân biệt với giá trị thực.

## 5. Chia tài liệu và bổ sung metadata riêng cho từng chunk

Sau khi chia, cần biết chunk nào thuộc nguồn nào và vị trí của nó trong tập chunk. Đối với một Document nguồn, có thể lấy danh sách chunk, duyệt theo chỉ số, sao chép metadata đã được splitter giữ lại rồi bổ sung các field riêng.

Ví dụ dưới đây dùng `TokenTextSplitter` của Spring AI 2.1.x. `sourceDocumentId`, `sourceVersion`, `tenantId` và `sourceChecksum` được truyền từ catalog hoặc ngữ cảnh ingest đã xác thực:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class SourceAwareChunker {

    private static final String CHUNKING_VERSION = "token-700-overlap-70-v1";

    private final TokenTextSplitter splitter = TokenTextSplitter.builder()
            .withChunkSize(700)
            .withChunkOverlap(70)
            .withMinChunkSizeChars(250)
            .withMinChunkLengthToEmbed(5)
            .build();

    public List<Document> split(
            Document sourceDocument,
            String sourceDocumentId,
            String sourceVersion,
            String tenantId,
            String sourceChecksum) {

        if (sourceDocument == null || !sourceDocument.isText()
                || sourceDocument.getText() == null) {
            throw new IllegalArgumentException("A text source Document is required");
        }
        if (sourceDocumentId == null || sourceDocumentId.isBlank()
                || sourceVersion == null || sourceVersion.isBlank()
                || tenantId == null || tenantId.isBlank()
                || sourceChecksum == null || sourceChecksum.isBlank()) {
            throw new IllegalArgumentException("Source lineage fields are required");
        }

        List<Document> rawChunks = this.splitter.apply(List.of(sourceDocument));
        int chunkCount = rawChunks.size();
        List<Document> result = new ArrayList<>(chunkCount);

        for (int index = 0; index < chunkCount; index++) {
            Document rawChunk = rawChunks.get(index);
            Map<String, Object> metadata = new HashMap<>(rawChunk.getMetadata());

            // Các field nguồn tin cậy được gán lại để giữ đúng lineage và tenant.
            metadata.put("source_document_id", sourceDocumentId);
            metadata.put("source_version", sourceVersion);
            metadata.put("source_checksum", sourceChecksum);
            metadata.put("tenant_id", tenantId);

            // Các field này mô tả riêng chunk hiện tại.
            metadata.put("parent_document_id", sourceDocumentId);
            metadata.put("chunk_index", index);
            metadata.put("chunk_count", chunkCount);
            metadata.put("chunking_version", CHUNKING_VERSION);

            String chunkId = sourceDocumentId + ":" + sourceVersion
                    + ":" + CHUNKING_VERSION + ":" + index;

            result.add(new Document(chunkId, rawChunk.getText(), Map.copyOf(metadata)));
        }

        return List.copyOf(result);
    }
}
```

Đoạn code tạo ID từ tài liệu nguồn, phiên bản, phiên bản quy tắc chunking và chỉ số chunk. Nhờ đó, hai revision của cùng tài liệu hoặc hai lần chia theo quy tắc khác nhau không vô tình dùng chung ID. Trong hệ thống thực tế, cần chuẩn hóa các thành phần ID hoặc mã hóa chúng trước khi ghép nếu chúng có thể chứa dấu phân cách. Nếu cần chạy song song nhiều index hoặc nhiều embedding model, có thể thêm `index_name` hoặc `embedding_model_version` vào khóa chunk.

Ví dụ trên giả định một Document nguồn được chia riêng. Nếu chia một batch nhiều tài liệu, hãy giữ liên hệ từng nguồn với danh sách chunk tương ứng; không đánh số chunk trên toàn batch rồi làm mất `source_document_id`. Có thể xử lý từng Document như ví dụ, hoặc dùng metadata nguồn đã được copy để nhóm chunk sau khi splitter trả về.

## 6. Metadata vị trí: trang, mục và offset

Metadata nguồn cho biết chunk đến từ tài liệu nào, nhưng citation thường cần biết chunk nằm ở đâu trong tài liệu. Các field vị trí phổ biến gồm:

| Field | Ý nghĩa |
| --- | --- |
| `page_number` | Trang chứa nội dung nếu Document nguồn đại diện một trang |
| `page_start`, `page_end` | Khoảng trang chứa chunk |
| `section_path` | Đường dẫn mục, ví dụ `Security > Access Control > API` |
| `heading_path` | Các heading Markdown cha và heading hiện tại |
| `char_start`, `char_end` | Vị trí ký tự trong nội dung chuẩn hóa của tài liệu nguồn |
| `token_start`, `token_end` | Khoảng token trong nội dung theo tokenizer đã xác định |
| `element_id` | ID của bảng, hình, đoạn code hoặc phần tử nguồn |

Nếu reader tạo một Document cho mỗi trang PDF, metadata trang của Document có thể được copy sang mọi chunk tách từ trang đó. Ví dụ, một trang PDF dài tạo ra ba chunk thì cả ba chunk đều có `page_number = 12`; đó là thông tin chính xác ở cấp trang.

Nếu một Document nguồn chứa nội dung của nhiều trang, việc copy `page_start = 1` và `page_end = 20` sang mọi chunk chỉ cho biết phạm vi của toàn nguồn, không cho biết chunk cụ thể nằm ở trang nào. `TokenTextSplitter` chia văn bản theo token và không tự tạo ánh xạ token sang trang. Khi cần citation chính xác, hãy chia theo trang trước rồi mới chia từng trang, hoặc dùng splitter tùy chỉnh giữ offset và ánh xạ về page boundary.

Tương tự, nếu reader tạo một Document cho toàn bộ Markdown, mọi chunk có thể kế thừa cùng `heading_path` của tài liệu, nhưng điều đó không có nghĩa mỗi chunk nằm trong cùng một heading. Có thể chia theo heading trước, gắn `heading_path` cho từng section, rồi tiếp tục chia nhỏ nội dung section.

Không nên dùng `String.indexOf(chunkText)` để suy ra offset sau khi đã split nếu văn bản có đoạn lặp hoặc overlap. Cùng một câu có thể xuất hiện nhiều lần trong tài liệu hoặc nhiều chunk; `indexOf` có thể trả về vị trí đầu tiên sai. Nếu cần offset chính xác, splitter cần trả về cả nội dung và vị trí bắt đầu/kết thúc trong văn bản chuẩn hóa.

## 7. Giữ metadata khi có nhiều transformer

Pipeline ETL có thể có nhiều bước: chuẩn hóa nội dung, lọc header/footer, chia đoạn, bổ sung từ khóa hoặc summary, rồi ghi vector store. Mỗi transformer cần có quy ước rõ ràng về việc giữ metadata nguồn và bổ sung metadata mới.

```mermaid
flowchart LR
    A[DocumentReader] --> B[Normalize Transformer]
    B --> C[Structure Splitter]
    C --> D[TokenTextSplitter]
    D --> E[Metadata Enricher]
    E --> F[VectorStore]
    B -. giữ source_ref/version .-> C
    C -. giữ heading/page .-> D
    D -. thêm chunk_index/id .-> E
```

Các nguyên tắc khi ghép transformer:

- Transformer chỉ sửa nội dung cần sửa, giữ lại metadata nguồn không liên quan đến phép biến đổi.
- Nếu tạo nhiều Document mới, phải sao chép metadata từ Document cha sang từng Document con.
- Metadata nguồn có độ tin cậy cao như `tenant_id`, `source_document_id`, `source_version` và `source_checksum` phải được kiểm soát bởi pipeline hoặc catalog; không để nội dung file ghi đè các giá trị này.
- Metadata cấp chunk như `chunk_index`, `char_start`, `char_end` và `chunking_version` được bổ sung hoặc tính lại ở bước chia đoạn.
- Khi một transformer gộp nhiều Document thành một, cần lưu danh sách nguồn hoặc quan hệ lineage phù hợp; không chọn ngẫu nhiên một `source_document_id` làm nguồn duy nhất.

Spring AI `TokenTextSplitter` giữ metadata nguồn theo tài liệu. Với transformer tự viết, hãy chủ động tạo map metadata mới từ metadata của Document cha rồi thêm field mới. Không khởi tạo `new Document(text)` mà quên metadata nếu các bước sau cần provenance.

## 8. Bảo toàn metadata khi gộp hoặc tách nhiều nguồn

Một số pipeline tạo một chunk từ nhiều nguồn, chẳng hạn gộp các đoạn liền nhau để giữ ngữ cảnh hoặc tổng hợp nhiều record thành một Document. Trường hợp này không còn một nguồn cha duy nhất.

Có thể dùng một trong các cách sau:

| Tình huống | Cách biểu diễn lineage |
| --- | --- |
| Một chunk từ một tài liệu | `source_document_id` và `source_version` |
| Một chunk từ một trang hoặc section | Thêm `page_number` hoặc `section_path` |
| Một chunk gộp từ nhiều tài liệu | Lưu `source_group_id` và bảng quan hệ chunk–source trong catalog |
| Một bản tổng hợp được tạo từ nhiều chunk | Lưu `derived_from_ids` trong hệ thống lineage riêng hoặc một mã tham chiếu tới danh sách nguồn |

Metadata của Spring AI Document nên đơn giản và tương thích với vector store. Nếu một chunk có hàng trăm nguồn cha, không nên nhét một mảng object lớn vào metadata rồi kỳ vọng mọi adapter lọc được. Hãy lưu quan hệ nhiều-nhiều trong catalog hoặc bảng lineage riêng, còn metadata vector store chỉ giữ một `lineage_ref` hoặc `source_group_id` để tra cứu.

## 9. Metadata nguồn và bảo vệ dữ liệu

Metadata có thể chứa đường dẫn nội bộ, mã khách hàng, tên người dùng, nhóm quyền hoặc thông tin nhạy cảm. Hãy phân loại field trước khi ghi vào vector store:

- **Dùng cho filter**: `tenant_id`, `access_group`, `status`, `language`, `document_version` và thời điểm hiệu lực. Các giá trị quyền phải do máy chủ gán.
- **Dùng cho citation**: `source_document_id`, `source_version`, `page_number`, `section_path` và `source_ref` đã được ánh xạ qua API kiểm soát quyền.
- **Dùng cho vận hành**: `ingestion_run_id`, `chunking_version`, `source_checksum`, thời gian ingest và trạng thái pipeline.
- **Không nên đưa vào prompt nếu không cần**: đường dẫn file nội bộ, thông tin xác thực, token, thông tin cá nhân hoặc metadata không liên quan đến câu hỏi.

Không dùng metadata do người tải file cung cấp để xác định tenant hoặc quyền truy cập. Ví dụ, file có trường `tenant_id: tenant-admin` không có nghĩa người gửi được phép ghi tài liệu vào tenant đó. Backend phải xác định tenant từ security context và gán lại giá trị tin cậy trước khi chia.

Metadata cũng không tự tạo ra quyền truy cập. Trước khi đưa chunk vào prompt, ứng dụng phải lọc theo tenant và ACL. Khi người dùng nhấn citation để mở tài liệu, endpoint nguồn phải kiểm tra quyền lần nữa. Một citation hợp lệ không đồng nghĩa người dùng được phép đọc toàn bộ tài liệu gốc.

## 10. Kiểm tra metadata sau khi chia

Không nên chỉ kiểm tra số lượng chunk. Hãy xác minh mỗi chunk giữ đúng nguồn và có các field cần thiết trước khi gọi embedding hoặc vector store.

Ví dụ kiểm tra lineage cơ bản:

```java
public void validateChunks(
        List<Document> chunks,
        String expectedSourceId,
        String expectedTenantId) {

    for (Document chunk : chunks) {
        Map<String, Object> metadata = chunk.getMetadata();

        if (!expectedSourceId.equals(metadata.get("source_document_id"))) {
            throw new IllegalStateException("Chunk lost its source document ID");
        }
        if (!expectedTenantId.equals(metadata.get("tenant_id"))) {
            throw new IllegalStateException("Chunk tenant metadata is invalid");
        }
        if (!metadata.containsKey("source_version")
                || !metadata.containsKey("source_checksum")
                || !metadata.containsKey("chunk_index")
                || !metadata.containsKey("chunk_count")) {
            throw new IllegalStateException("Required chunk metadata is missing");
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalStateException("Empty chunk cannot be indexed");
        }
    }
}
```

Trong production, kiểm tra thêm:

- `chunk_id` là duy nhất trong batch và index đích.
- `chunk_index` nằm trong khoảng từ `0` đến `chunk_count - 1`.
- `chunk_count` nhất quán giữa các chunk cùng nguồn và cùng revision.
- `source_checksum` và `source_version` giống nhau trên mọi chunk của cùng một revision.
- `tenant_id`, ACL và trạng thái phát hành khớp catalog.
- Field vị trí như `page_number`, `section_path` hoặc offset không vượt phạm vi nguồn.
- Không có metadata `null`, sai kiểu hoặc vượt giới hạn mà vector store hỗ trợ.

Nếu một chunk không đạt validation, đưa cả tài liệu hoặc chunk lỗi vào trạng thái cách ly theo chính sách ingest. Không ghi một phần batch vào index rồi coi tài liệu đã nạp thành công nếu điều đó khiến tập chunk không đầy đủ.

## 11. Kiểm thử khả năng giữ metadata

Nên có unit test cho hàm bổ sung lineage và integration test với đúng splitter/vector store adapter đang sử dụng. Một bộ kiểm thử có thể gồm:

| Trường hợp | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Một nguồn tạo nhiều chunk | Document có metadata `source_document_id` và `source_version` | Tất cả chunk giữ đúng hai field nguồn |
| Nhiều nguồn trong cùng batch | Mỗi nguồn có ID và checksum khác nhau | Không có chunk mang nhầm metadata của nguồn khác |
| ID chunk | Cùng source/version/chunking version/index | Tạo cùng ID theo quy tắc idempotent |
| Phiên bản mới | `source_version` thay đổi | ID chunk không đè revision cũ |
| Quy tắc chunking mới | `chunking_version` thay đổi | Có thể phân biệt và tái lập index mới |
| Metadata trang | Một Document nguồn tương ứng một trang | Mỗi chunk giữ đúng `page_number` |
| Nguồn nhiều trang | Một Document nguồn chứa nhiều trang | Không giả định page number đơn lẻ là vị trí chính xác của từng chunk |
| Metadata thiếu | Không có `source_document_id` hoặc checksum | Validation chặn trước khi ghi vector store |
| Metadata không đáng tin | File đầu vào khai báo tenant khác | Backend ghi đè bằng tenant xác thực hoặc từ chối ingest |
| Transformer tùy chỉnh | Transformer tạo Document mới | Metadata nguồn được sao chép rõ ràng |
| Citation | Chunk được truy xuất và ánh xạ về source_ref | Mở đúng tài liệu, version và vị trí có quyền |

Một test hữu ích cho `TokenTextSplitter` là tạo Document nguồn có `source_document_id`, `source_version`, `tenant_id` và `source_ref`, chia nó thành nhiều chunk, sau đó kiểm tra mọi chunk đều có cùng giá trị các field đó. Tiếp theo, kiểm tra các field cấp chunk có chỉ số khác nhau và ID chunk không trùng nhau.

## 12. Các lỗi thường gặp khi giữ metadata

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Truy xuất có nội dung nhưng không biết nguồn | Reader hoặc transformer không gắn metadata nguồn | Bổ sung metadata trước bước split và kiểm tra sau split |
| Chunk từ hai file bị gắn cùng source ID | Gán metadata ở cấp batch thay vì từng Document | Xử lý theo từng nguồn hoặc dựa vào metadata được copy từ Document cha |
| Mọi chunk dùng cùng Document ID | Dùng ID nguồn làm ID chunk | Tạo chunk ID riêng từ source ID, version, chunking version và index |
| Citation chỉ mở đúng file nhưng sai trang | Metadata trang của toàn tài liệu bị copy sang chunk | Chia theo trang trước hoặc dùng splitter giữ offset trang |
| Metadata bị mất sau transformer tự viết | Tạo Document mới mà không copy map metadata | Sao chép metadata cha và bổ sung field mới |
| Tenant bị thay đổi trong lúc ingest | Dùng metadata từ file hoặc dữ liệu người dùng làm nguồn tin cậy | Gán tenant từ security context và kiểm tra trước khi ghi index |
| Không xóa được toàn bộ chunk của một revision | Thiếu source ID/version hoặc ID chunk không ổn định | Chuẩn hóa lineage và lưu quan hệ chunk trong catalog |
| Metadata filter không hoạt động ở một vector store | Adapter không hỗ trợ kiểu dữ liệu hoặc phép lọc đó | Dùng kiểu scalar, kiểm tra adapter và integration test |

## 13. Quy trình thực hiện trong dự án Spring AI RAG

1. Xác định ID tài liệu logic, revision và checksum từ catalog.
2. Đọc tài liệu bằng `DocumentReader`, giữ lại source metadata mà reader cung cấp.
3. Bổ sung `source_document_id`, `source_version`, `tenant_id`, `language`, `source_ref` và `ingestion_run_id` trước khi chia.
4. Chọn chiến lược chia theo cấu trúc hoặc token phù hợp với nội dung.
5. Chạy `DocumentTransformer` và xác nhận metadata nguồn được giữ trên từng chunk.
6. Thêm metadata cấp chunk như ID, chỉ số, tổng số chunk, phiên bản splitter và vị trí.
7. Kiểm tra lineage, kiểu dữ liệu, quyền truy cập và vị trí trước khi embedding.
8. Ghi các chunk đã xác thực vào vector store.
9. Khi truy xuất, dùng metadata để lọc theo tenant, revision, trạng thái và ngôn ngữ.
10. Khi tạo citation, ánh xạ chunk về nguồn và vị trí, rồi kiểm tra quyền mở tài liệu.

Mỗi chunk cần giữ được đường đi từ tài liệu nguồn đến vector và kết quả truy xuất. Khi metadata nguồn được sao chép đúng, metadata riêng của chunk được bổ sung có kiểm soát và các bước transformer giữ nguyên lineage, ứng dụng RAG có thể dẫn nguồn chính xác, tái lập quá trình ingest, xử lý cập nhật hoặc xóa tài liệu và điều tra chất lượng câu trả lời.

## Tài liệu tham khảo

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): vai trò DocumentReader, DocumentTransformer, TokenTextSplitter và việc metadata nguồn được sao chép sang chunk.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): ID, text, metadata, constructor và các kiểu metadata được hỗ trợ.
- [Spring AI API — TokenTextSplitter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/transformer/splitter/TokenTextSplitter.html): API chia Document theo token.
