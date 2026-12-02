# Metadata cho phiên bản, ngôn ngữ, thời điểm hiệu lực và trạng thái

Trong module **SPRING_AI_RAG**, mỗi đoạn tài liệu được đưa vào vector store cần mang đủ thông tin để hệ thống xác định nó thuộc tài liệu nào, phiên bản nào, ngôn ngữ gì và có được phép dùng để trả lời ở thời điểm hiện tại hay không. Những thông tin này được lưu trong metadata của `Document` trong Spring AI, sau đó dùng để lọc kết quả truy xuất, quản lý vòng đời tài liệu, kiểm tra nguồn và giải thích câu trả lời.

Metadata có ảnh hưởng trực tiếp đến chất lượng và độ an toàn của RAG. Nếu vector store trả về một đoạn thuộc bản nháp, phiên bản đã hết hiệu lực, ngôn ngữ không phù hợp hoặc tenant khác, mô hình vẫn có thể tạo ra câu trả lời trôi chảy dựa trên đoạn đó. Vì vậy, metadata phải có quy ước rõ ràng, được kiểm tra khi nạp dữ liệu và được áp dụng nhất quán trong truy xuất.

## 1. Metadata nằm ở đâu trong mô hình Document?

Trong Spring AI, `Document` là đối tượng mang nội dung hoặc media, một định danh duy nhất và một map metadata. Với tài liệu văn bản, nội dung nằm trong `text`; các thuộc tính như `document_id`, `version`, `language`, `status` và `valid_from_epoch_ms` nằm trong `metadata`.

Một tài liệu nguồn thường được chia thành nhiều chunk trước khi ghi vào vector store. Vì vậy, mỗi `Document` được lập chỉ mục thường đại diện cho **một chunk**, còn metadata lặp lại một số thông tin cấp tài liệu để từng chunk có thể được lọc độc lập. ID của chunk cần duy nhất trong vector store; `document_id` giữ định danh ổn định của tài liệu logic.

```mermaid
flowchart TB
    S[Tài liệu nguồn] --> V[Thông tin phiên bản và vòng đời]
    S --> C[Chia thành các chunk]
    V --> M[Metadata cấp tài liệu]
    C --> D1[Document chunk 0]
    C --> D2[Document chunk 1]
    C --> D3[Document chunk n]
    M --> D1
    M --> D2
    M --> D3
    D1 --> I[Vector store]
    D2 --> I
    D3 --> I
```

Ví dụ tạo một `Document`:

```java
Document chunk = Document.builder()
        .id("tenant-42:POLICY-ACCESS:v3:c0007")
        .text("Người dùng phải xác thực trước khi truy cập API...")
        .metadata("tenant_id", "tenant-42")
        .metadata("document_id", "POLICY-ACCESS")
        .metadata("document_version", "3.0")
        .metadata("version_seq", 3)
        .metadata("language", "vi-VN")
        .metadata("status", "PUBLISHED")
        .metadata("chunk_index", 7)
        .build();
```

`Document.builder()` yêu cầu có nội dung `text` hoặc `media` trước khi gọi `build()`. Metadata được biểu diễn bằng `Map<String, Object>`; nên dùng các giá trị scalar đơn giản như chuỗi, số và boolean để tăng khả năng tương thích với vector database. Không đưa giá trị `null` vào map metadata. Xem [Spring AI Document API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html).

## 2. Thiết kế schema metadata nhất quán

Nên chuẩn hóa tên field theo `snake_case`, dùng cùng kiểu dữ liệu cho mọi chunk và định nghĩa rõ field nào bắt buộc. Bảng sau là schema tham khảo cho một kho tri thức có nhiều tenant, nhiều ngôn ngữ và có quản lý phiên bản:

| Field | Kiểu | Bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `tenant_id` | String | Có | Phạm vi tổ chức hoặc khách hàng sở hữu dữ liệu; do máy chủ xác định |
| `access_group` | String | Tùy chọn | Nhóm truy cập đơn giản nếu vector store adapter hỗ trợ lọc field này |
| `document_id` | String | Có | Định danh ổn định của tài liệu logic qua các phiên bản |
| `document_version` | String | Có | Nhãn phiên bản để hiển thị, ví dụ `3.0` hoặc `2026-04` |
| `version_seq` | Integer | Có | Số thứ tự tăng đơn điệu để so sánh phiên bản |
| `language` | String | Có | Mã ngôn ngữ BCP 47 của chunk, ví dụ `vi-VN`, `en-US` |
| `status` | String | Có | Trạng thái phát hành và vòng đời của phiên bản |
| `valid_from_epoch_ms` | Number | Có | Thời điểm bắt đầu hiệu lực, tính bằng epoch milliseconds UTC |
| `valid_until_epoch_ms` | Number | Có | Thời điểm kết thúc hiệu lực, theo quy ước không bao gồm mốc kết thúc |
| `published_at_epoch_ms` | Number | Có khi đã phát hành | Thời điểm hệ thống phê duyệt/phát hành phiên bản |
| `ingested_at_epoch_ms` | Number | Có | Thời điểm pipeline nạp dữ liệu vào hệ thống |
| `chunk_index` | Integer | Có | Vị trí chunk trong phiên bản tài liệu |
| `chunk_count` | Integer | Có | Tổng số chunk của phiên bản tại lần lập chỉ mục |
| `document_type` | String | Có | Loại tài liệu, ví dụ `POLICY`, `MANUAL`, `FAQ` |
| `source_ref` | String | Có | Mã tham chiếu để ứng dụng tra cứu tài liệu gốc và vị trí |
| `source_checksum` | String | Khuyến nghị | Hash nội dung nguồn để phát hiện thay đổi |

Các field như `title`, `section`, `page`, `author` hoặc `department` có thể được bổ sung khi có nhu cầu hiển thị, lọc hoặc dẫn nguồn. Hãy giữ schema nhỏ và có mục đích. Metadata được sao chép trên từng chunk làm tăng dung lượng index và có thể được đưa vào các thao tác lọc; không cần sao chép toàn bộ hồ sơ nghiệp vụ vào vector store.

### Tách định danh tài liệu và định danh chunk

`document_id` xác định tài liệu logic, ví dụ `POLICY-ACCESS`. `document_version` xác định phiên bản của tài liệu đó, ví dụ `3.0`. `Document.id` xác định một chunk cụ thể, ví dụ `tenant-42:POLICY-ACCESS:v3:c0007`.

Không dùng cùng một `Document.id` cho mọi chunk của tài liệu. Cũng không chỉ dùng `document_id` làm ID chunk vì nhiều phiên bản và nhiều chunk sẽ ghi đè hoặc xung đột nhau tùy cách vector store xử lý. ID chunk nên ổn định qua các lần nạp lại cùng một phiên bản và cùng một quy tắc chia chunk; điều này giúp xóa hoặc thay thế chính xác khi cần lập chỉ mục lại.

### Chọn kiểu dữ liệu cho metadata

Các vector store có thể ánh xạ metadata sang kiểu dữ liệu và hệ lọc riêng. Để giảm khác biệt giữa adapter, nên ưu tiên:

- Chuỗi cho mã định danh, phiên bản hiển thị, mã ngôn ngữ, trạng thái và loại tài liệu.
- Số nguyên cho thứ tự phiên bản, chỉ số chunk và thời gian epoch.
- Boolean cho cờ đơn giản như `is_public`, nếu nghiệp vụ thật sự cần.

Tránh lưu object lồng nhau, collection tùy ý hoặc chuỗi JSON lớn trong một field metadata. Nếu cần quyền truy cập phức tạp với nhiều nhóm, hãy quản lý quan hệ đó trong hệ thống phân quyền hoặc catalog riêng; chỉ đưa các thuộc tính lọc cần thiết và được hỗ trợ vào vector store.

## 3. Quản lý phiên bản tài liệu

Một tài liệu logic có thể có nhiều phiên bản theo thời gian. Ví dụ, chính sách truy cập `POLICY-ACCESS` có phiên bản `2.0` đang áp dụng, sau đó tổ chức phê duyệt phiên bản `3.0` có hiệu lực từ ngày 01/07/2026. Hệ thống cần lưu được cả hai bản để truy vấn hiện tại chọn đúng bản, còn truy vấn lịch sử có thể giải thích quy định đã áp dụng tại một ngày trước đó.

Hãy xem phiên bản đã phát hành là bất biến. Khi nội dung thay đổi, tạo revision mới với `version_seq` mới, chia chunk và lập chỉ mục lại. Không sửa nội dung của version cũ tại chỗ rồi giữ nguyên version number; cách đó làm mất khả năng tái lập câu trả lời và đối chiếu bằng chứng đã dùng trước đây.

Ví dụ hai phiên bản:

| document_id | document_version | version_seq | valid_from | valid_until |
| --- | --- | ---: | --- | --- |
| `POLICY-ACCESS` | `2.0` | 2 | 2025-01-01T00:00:00Z | 2026-07-01T00:00:00Z |
| `POLICY-ACCESS` | `3.0` | 3 | 2026-07-01T00:00:00Z | 9999-12-31T23:59:59.999Z |

Với cùng một `document_id`, tenant và ngôn ngữ, các khoảng hiệu lực của những phiên bản được phát hành không nên chồng lấn nếu nghiệp vụ yêu cầu chỉ có một bản áp dụng tại một thời điểm. Mốc bắt đầu của bản mới nên khớp mốc kết thúc của bản cũ để không có khoảng trống ngoài ý muốn.

### Quy trình phát hành phiên bản mới

```mermaid
flowchart TD
    A[Nhận tài liệu mới] --> B[Tạo revision DRAFT]
    B --> C[Kiểm tra nội dung và metadata]
    C --> D[Chia chunk và tạo embedding]
    D --> E[Kiểm tra index và truy xuất thử]
    E --> F{Được phê duyệt?}
    F -->|Chưa| G[Giữ DRAFT hoặc trả về chỉnh sửa]
    F -->|Rồi| H[Phát hành phiên bản]
    H --> I[Cập nhật khoảng hiệu lực]
    I --> J[Theo dõi kết quả truy xuất]
```

Trình tự thực tế nên được điều phối bởi catalog hoặc cơ sở dữ liệu nghiệp vụ làm nguồn sự thật. Vector store là bản chiếu phục vụ tìm kiếm. Một quy trình phát hành có thể nạp các chunk vào vùng staging, kiểm tra đủ số chunk và embedding, sau đó chuyển trạng thái/đưa vào index truy vấn. Nếu thao tác thay thế nhiều chunk không có transaction nguyên tử ở vector store, cần có cơ chế publish có kiểm soát để truy vấn không nhìn thấy trạng thái nửa cũ nửa mới.

Spring AI `VectorStore` cung cấp các thao tác thêm, tìm kiếm và xóa tài liệu; khả năng cập nhật metadata tại chỗ, upsert và tính nguyên tử của thay đổi phụ thuộc adapter. Không giả định mọi vector store có một API cập nhật metadata đồng nhất. Khi adapter không hỗ trợ cập nhật an toàn, xóa các chunk thuộc revision cũ theo ID hoặc filter có kiểm soát rồi thêm lại tập chunk hoàn chỉnh.

## 4. Phân biệt thời điểm hiệu lực và thời điểm hệ thống ghi nhận

Hai khái niệm thời gian thường bị nhầm lẫn:

- **Thời điểm hiệu lực (valid time)** cho biết nội dung áp dụng trong nghiệp vụ từ khi nào đến khi nào. Ví dụ, chính sách có hiệu lực từ 01/07/2026.
- **Thời điểm hệ thống ghi nhận (transaction/record time)** cho biết hệ thống nhận, nạp hoặc phát hành thông tin vào lúc nào. Ví dụ, phiên bản mới được nhập vào ngày 20/06/2026 nhưng được lên lịch có hiệu lực ngày 01/07/2026.

`published_at_epoch_ms` và `ingested_at_epoch_ms` không thay thế `valid_from_epoch_ms` hoặc `valid_until_epoch_ms`. Một tài liệu có thể đã được phát hành nhưng chưa đến ngày hiệu lực. Tương tự, một bản sửa hồi tố có thể được ghi nhận hôm nay nhưng có hiệu lực từ một ngày trước đó; nếu nghiệp vụ cho phép trường hợp này, cần lưu cả thời điểm ghi nhận và thời điểm hiệu lực để truy vết.

### Quy ước khoảng thời gian

Nên dùng khoảng nửa mở **[valid_from, valid_until)**:

- `valid_from` được tính vào khoảng hiệu lực.
- `valid_until` không được tính vào khoảng hiệu lực.
- Hai phiên bản liền kề có thể dùng cùng một mốc kết thúc/bắt đầu mà không bị trùng ở thời điểm chuyển tiếp.

Lưu thời gian dưới dạng UTC epoch milliseconds trong metadata để truy vấn so sánh số. Đồng thời, catalog nghiệp vụ có thể lưu `Instant` hoặc timestamp có timezone để phục vụ kiểm toán và hiển thị. Nếu cần ngày hiệu lực theo múi giờ tổ chức, hãy chuyển đầu ngày địa phương sang `Instant` bằng `ZoneId` đã được cấu hình rồi mới lưu. Không dùng ngày giờ local không có timezone làm khóa lọc toàn hệ thống.

Đối với phiên bản không có ngày kết thúc, metadata vector store vẫn cần giá trị có thể lọc được. Có thể dùng một mốc kết thúc quy ước ở tương lai rất xa, ví dụ `253402300799999` milliseconds tương ứng `9999-12-31T23:59:59.999Z`, và ghi rõ quy ước này trong schema. Ở catalog nghiệp vụ, trường kết thúc vẫn có thể biểu diễn là không giới hạn. Không đưa `null` vào map metadata của `Document`.

## 5. Chuẩn hóa metadata ngôn ngữ

Lưu ngôn ngữ dưới dạng language tag theo BCP 47, ví dụ:

| Tag | Ý nghĩa |
| --- | --- |
| `vi` | Tiếng Việt, không chỉ rõ vùng |
| `vi-VN` | Tiếng Việt tại Việt Nam |
| `en` | Tiếng Anh, không chỉ rõ vùng |
| `en-US` | Tiếng Anh tại Hoa Kỳ |
| `en-GB` | Tiếng Anh tại Vương quốc Anh |

Không tự đặt các mã tùy ý như `vn`, `eng` hoặc `Vietnamese` nếu hệ thống đã thống nhất BCP 47. Chuẩn hóa tag khi ingest để `vi-vn`, `vi_VN` và `vi-VN` không trở thành các giá trị rời rạc. Có thể dùng `Locale.forLanguageTag(...).toLanguageTag()` sau khi kiểm tra đầu vào hợp lệ.

Nếu một tài liệu có nhiều ngôn ngữ, cần xác định ngôn ngữ ở cấp chunk. Ví dụ, tài liệu song ngữ có phần tiếng Việt và phần tiếng Anh thì mỗi chunk nên mang `language` tương ứng. Nếu chỉ lưu ngôn ngữ cấp tài liệu, bộ lọc `language == 'vi-VN'` có thể loại nhầm chunk tiếng Việt hoặc trả về chunk tiếng Anh trong khi người dùng cần tiếng Việt.

Lọc chính xác theo locale có thể giảm kết quả khi tài liệu chỉ lưu `vi` còn truy vấn dùng `vi-VN`. Ứng dụng có thể xây dựng chiến lược fallback có chủ đích: tìm `vi-VN` trước, sau đó tìm `vi` nếu thiếu bằng chứng. Với model embedding đa ngôn ngữ, cũng có thể tìm xuyên ngôn ngữ rồi xếp hạng theo mức phù hợp; cách này cần được đánh giá bằng tập câu hỏi thực tế. Không nên bỏ filter ngôn ngữ một cách ngẫu nhiên vì kết quả có thể trộn các bản dịch khác nhau.

## 6. Quản lý trạng thái tài liệu

Trạng thái thể hiện tài liệu có được phép tham gia truy xuất thông thường hay không. Một bộ enum tham khảo:

| Status | Ý nghĩa | Có đưa vào truy xuất thông thường? |
| --- | --- | --- |
| `DRAFT` | Đang soạn hoặc chờ phê duyệt | Không |
| `PUBLISHED` | Đã được phê duyệt và có thể áp dụng trong khoảng hiệu lực | Có, nếu thỏa điều kiện thời gian và quyền |
| `WITHDRAWN` | Bị rút lại do sai sót, thay đổi chính sách hoặc lý do pháp lý | Không |
| `ARCHIVED` | Được lưu để tra cứu/audit lịch sử | Không; chỉ qua luồng lịch sử có quyền |

`PUBLISHED` không có nghĩa là luôn hiệu lực ở hiện tại. Một phiên bản đã phát hành nhưng có `valid_from` trong tương lai phải chờ đến ngày áp dụng; một phiên bản đã hết `valid_until` cũng không được dùng cho câu hỏi hiện tại. Trạng thái và khoảng hiệu lực phải được kiểm tra đồng thời.

`DELETED` thường là thao tác vòng đời ở catalog hoặc tombstone audit. Khi yêu cầu xóa đã được chấp thuận, ứng dụng cần xóa các vector tương ứng và các bản sao theo chính sách lưu trữ. Không giữ một chunk `DELETED` trong index rồi hy vọng prompt sẽ bỏ qua nó. Nếu cần giữ bằng chứng về việc xóa, lưu sự kiện audit ở hệ thống phù hợp.

Luồng trạng thái điển hình:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PUBLISHED: Phê duyệt
    DRAFT --> WITHDRAWN: Hủy bản nháp
    PUBLISHED --> WITHDRAWN: Rút lại
    PUBLISHED --> ARCHIVED: Kết thúc lưu hành
    WITHDRAWN --> ARCHIVED: Lưu hồ sơ
    ARCHIVED --> [*]
```

Không cho phép mọi người dùng tự đặt `status` thành `PUBLISHED`. Chỉ quy trình phê duyệt phía máy chủ hoặc người có quyền mới được phát hành. Nếu nội dung bị rút lại khẩn cấp, phải có cơ chế chặn truy xuất ngay và đồng bộ việc xóa/đánh dấu với vector store.

## 7. Tạo Document với metadata đầy đủ trong Spring AI

Ví dụ sau tạo chunk đã được phê duyệt để ghi vào vector store. Giả định `revision` là đối tượng miền nghiệp vụ đã được kiểm tra, `tenantId` được lấy từ máy chủ, và `chunkText` là nội dung đã được chia nhỏ. Mốc kết thúc quy ước được dùng khi phiên bản không có thời hạn kết thúc.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.IllformedLocaleException;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentIndexer {

    private static final long OPEN_ENDED_VALID_UNTIL =
            Instant.parse("9999-12-31T23:59:59.999Z").toEpochMilli();

    private final VectorStore vectorStore;
    private final Clock clock;

    public DocumentIndexer(VectorStore vectorStore, Clock clock) {
        this.vectorStore = vectorStore;
        this.clock = clock;
    }

    public void indexPublishedChunk(
            DocumentRevision revision,
            String tenantId,
            String chunkText,
            int chunkIndex,
            int chunkCount,
            Instant publishedAt) {

        Locale locale;
        try {
            locale = new Locale.Builder()
                    .setLanguageTag(revision.language())
                    .build();
        }
        catch (IllformedLocaleException ex) {
            throw new IllegalArgumentException("Invalid BCP 47 language tag", ex);
        }
        if (locale.getLanguage().isBlank()) {
            throw new IllegalArgumentException("Invalid BCP 47 language tag");
        }

        if (tenantId == null || tenantId.isBlank()
                || chunkText == null || chunkText.isBlank()
                || chunkCount <= 0 || chunkIndex < 0 || chunkIndex >= chunkCount) {
            throw new IllegalArgumentException("Invalid tenant or chunk input");
        }

        long validUntil = revision.validUntil() == null
                ? OPEN_ENDED_VALID_UNTIL
                : revision.validUntil().toEpochMilli();

        if (!revision.validFrom().isBefore(Instant.ofEpochMilli(validUntil))) {
            throw new IllegalArgumentException("valid_from must be before valid_until");
        }

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", tenantId);
        metadata.put("document_id", revision.documentId());
        metadata.put("document_version", revision.version());
        metadata.put("version_seq", revision.versionSeq());
        metadata.put("language", locale.toLanguageTag());
        metadata.put("status", "PUBLISHED");
        metadata.put("valid_from_epoch_ms", revision.validFrom().toEpochMilli());
        metadata.put("valid_until_epoch_ms", validUntil);
        metadata.put("published_at_epoch_ms", publishedAt.toEpochMilli());
        metadata.put("ingested_at_epoch_ms", this.clock.instant().toEpochMilli());
        metadata.put("chunk_index", chunkIndex);
        metadata.put("chunk_count", chunkCount);
        metadata.put("document_type", revision.documentType());
        metadata.put("source_ref", revision.sourceRef());
        if (revision.sourceChecksum() != null && !revision.sourceChecksum().isBlank()) {
            metadata.put("source_checksum", revision.sourceChecksum());
        }

        String chunkId = tenantId + ":" + revision.documentId()
                + ":v" + revision.versionSeq() + ":c" + chunkIndex;

        Document document = new Document(chunkId, chunkText, Map.copyOf(metadata));
        this.vectorStore.add(List.of(document));
    }
}
```

`DocumentRevision` ở đây là kiểu dữ liệu nghiệp vụ của ứng dụng, không phải lớp có sẵn của Spring AI. Có thể biểu diễn nó bằng Java record:

```java
import java.time.Instant;

public record DocumentRevision(
        String documentId,
        String version,
        int versionSeq,
        String language,
        Instant validFrom,
        Instant validUntil,
        String documentType,
        String sourceRef,
        String sourceChecksum) {
}
```

Trong code production, hãy kiểm tra thêm `tenantId`, `documentId`, `versionSeq`, `chunkIndex`, `chunkCount` và `sourceRef`; kiểm tra `chunkIndex` nằm trong khoảng hợp lệ; và xác nhận `validUntil` lớn hơn `validFrom`. Ví dụ inject `Clock` để thời điểm nạp có thể được cố định trong test. Nếu metadata cần thay đổi sau khi ghi, hãy thực hiện qua quy trình cập nhật/reindex có kiểm soát.

Ví dụ dùng `HashMap` để thêm field tùy chọn theo điều kiện, sau đó gọi `Map.copyOf` để tạo map metadata không thể sửa và không chứa `null`. Nếu một thuộc tính là tùy chọn, hãy bỏ field đó khi không có giá trị thay vì truyền `null`.

## 8. Lọc truy xuất theo tenant, ngôn ngữ, trạng thái và hiệu lực

Metadata chỉ có giá trị khi được dùng nhất quán trong truy xuất. Với câu hỏi hiện tại, điều kiện thường gồm:

1. `tenant_id` bằng tenant được xác định từ security context.
2. `status` bằng `PUBLISHED`.
3. `language` khớp locale được chọn theo chính sách ngôn ngữ.
4. `valid_from_epoch_ms` nhỏ hơn hoặc bằng thời điểm truy vấn.
5. `valid_until_epoch_ms` lớn hơn thời điểm truy vấn.

Spring AI cung cấp `SearchRequest` và `FilterExpressionBuilder` để tạo metadata filter. Ví dụ:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchCurrentKnowledge(
            String question,
            String authenticatedTenantId,
            String language,
            Instant asOf) {

        long timestamp = asOf.toEpochMilli();
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var filter = b.and(
                b.eq("tenant_id", authenticatedTenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("language", language),
                                b.and(
                                        b.lte("valid_from_epoch_ms", timestamp),
                                        b.gt("valid_until_epoch_ms", timestamp)
                                )
                        )
                )
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .filterExpression(filter)
                .build();

        return this.vectorStore.similaritySearch(request);
    }
}
```

`authenticatedTenantId` phải đến từ danh tính đã xác thực ở phía máy chủ. Không nhận `tenant_id`, `status`, ngày hiệu lực hoặc nhóm quyền từ câu hỏi của người dùng rồi dùng trực tiếp làm điều kiện lọc. `FilterExpressionBuilder` giúp biểu diễn điều kiện có kiểu dữ liệu; các phép toán và khả năng filter thực tế vẫn phụ thuộc vector store adapter. Hãy kiểm tra tài liệu adapter và chạy integration test với đúng vector database đang dùng. Xem [Spring AI Vector Store metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html).

### Truy vấn theo thời điểm lịch sử

Một số nghiệp vụ cần trả lời “Tại ngày 15/03/2025, quy định nào có hiệu lực?”. Khi đó, `asOf` là thời điểm được yêu cầu, không phải lúc hệ thống nhận câu hỏi. Vẫn phải giữ filter tenant và quyền truy cập, đồng thời lọc theo khoảng hiệu lực tại `asOf`.

Truy vấn lịch sử có thể cần xem cả phiên bản `ARCHIVED`, nhưng chỉ qua một API hoặc policy riêng có kiểm soát quyền. Không bỏ filter `status` cho mọi request chỉ để hỗ trợ lịch sử. Có thể định nghĩa filter cho chế độ lịch sử cho phép `PUBLISHED` và `ARCHIVED`, rồi xác thực quyền audit trước khi gọi vector store.

## 9. Ngôn ngữ, metadata và dẫn nguồn

Khi truy xuất trả về một `Document`, ứng dụng có thể đọc metadata để xác định tài liệu, phiên bản, ngôn ngữ và vị trí chunk. Ví dụ:

```java
for (Document result : results) {
    Map<String, Object> metadata = result.getMetadata();

    String documentId = (String) metadata.get("document_id");
    String version = (String) metadata.get("document_version");
    String language = (String) metadata.get("language");
    Number chunkIndexValue = (Number) metadata.get("chunk_index");
    int chunkIndex = chunkIndexValue.intValue();
    String sourceRef = (String) metadata.get("source_ref");

    // Dùng sourceRef và các trường đã kiểm tra để tra cứu nguồn hiển thị.
}
```

Ứng dụng nên ánh xạ `source_ref` sang tiêu đề, mục, trang và URL mà người dùng được phép mở. Không nên gửi đường dẫn nội bộ hoặc metadata nhạy cảm cho mô hình chỉ để tạo citation. Mô hình có thể nhận một nhãn nguồn ngắn như `[S1]`; sau khi sinh câu trả lời, ứng dụng xác thực nhãn đó và ánh xạ sang nguồn thật. Cần kiểm tra citation trỏ đúng tài liệu và đúng phiên bản đã được truy xuất.

Nếu câu trả lời kết hợp nhiều ngôn ngữ, nên ghi nhận ngôn ngữ từng chunk và ngôn ngữ đầu ra yêu cầu. Một chunk tiếng Anh được truy xuất cho câu hỏi tiếng Việt có thể vẫn hữu ích nếu embedding model đa ngôn ngữ tốt, nhưng giao diện cần hiển thị rõ ngôn ngữ nguồn và không tự gắn nhãn bản dịch là nội dung nguyên bản.

## 10. Bảo vệ dữ liệu và tính toàn vẹn metadata

Metadata có thể chứa định danh tenant, đường dẫn nguồn, mã nhóm quyền hoặc thông tin nghiệp vụ. Những field này phải được bảo vệ như dữ liệu ứng dụng:

- **Gán từ nguồn tin cậy**: `tenant_id`, `status`, `published_at` và nhóm quyền do backend hoặc quy trình phê duyệt tạo ra. Không cho phép file tải lên hoặc người dùng tự gán các field kiểm soát truy cập.
- **Áp dụng filter trước khi mô hình thấy dữ liệu**: chỉ đưa các chunk đã qua kiểm tra tenant, quyền, trạng thái và thời gian vào prompt. Không dùng system prompt để yêu cầu mô hình tự loại dữ liệu sai tenant.
- **Kiểm tra lại quyền khi mở nguồn**: có citation hợp lệ không có nghĩa người dùng được phép truy cập URL nguồn. Endpoint xem tài liệu phải kiểm tra quyền độc lập.
- **Giới hạn metadata được log**: không ghi nội dung nhạy cảm, token, thông tin cá nhân hoặc URL chứa credential vào log. Dùng ID tham chiếu và request ID để điều tra.
- **Bảo toàn lịch sử thay đổi**: lưu ai phê duyệt, thời điểm phát hành, checksum và sự kiện rút lại trong audit log hoặc catalog; vector metadata chỉ là bản chiếu phục vụ tìm kiếm.

Đặc biệt, không lấy `status == 'PUBLISHED'` làm cơ chế phân quyền. Trạng thái phát hành chỉ nói tài liệu đã được duyệt sử dụng; `tenant_id` và ACL mới xác định ai được phép truy cập. Một tài liệu đã phát hành vẫn có thể chỉ dành cho một nhóm người dùng.

## 11. Cập nhật, rút lại và đồng bộ index

Metadata thay đổi khi tài liệu được sửa, dịch, phát hành, hết hiệu lực hoặc rút lại. Hãy xác định rõ hệ thống nào là nguồn sự thật:

1. Catalog nghiệp vụ giữ tài liệu logic, phiên bản, trạng thái, ngôn ngữ, khoảng hiệu lực, quyền và checksum.
2. Pipeline tạo chunk và embedding từ một revision cụ thể.
3. Vector store lưu nội dung chunk cùng metadata đã chuẩn hóa để tìm kiếm.
4. Khi revision được phát hành, cập nhật catalog và index theo một quy trình có thể khôi phục nếu một bước thất bại.
5. Khi rút lại hoặc xóa, chặn truy xuất ngay theo policy và xóa/đánh dấu các chunk tương ứng; xác minh bằng truy vấn sau thao tác.

Không chỉ cập nhật metadata trong catalog rồi giả định vector store đã nhận thay đổi. Nếu adapter không hỗ trợ cập nhật field metadata, cần reindex chunk. Cũng không chỉ xóa bản ghi catalog mà để embedding cũ tồn tại trong index; dữ liệu đó có thể tiếp tục xuất hiện trong kết quả truy xuất.

Với kho dữ liệu lớn, nên có job đối soát định kỳ: so sánh revision đang được phép truy xuất trong catalog với ID và checksum trong vector store; tìm chunk thiếu, chunk mồ côi, phiên bản hết hiệu lực chưa được xử lý và metadata không hợp lệ. Các thao tác xóa hàng loạt cần có filter giới hạn tenant và revision, log kết quả, cùng cơ chế xác minh sau xóa.

## 12. Kiểm thử schema metadata

Nên kiểm tra metadata ở hai lớp: unit test cho logic chuẩn hóa/validation và integration test cho hành vi filter thực tế của vector store.

| Trường hợp | Dữ liệu kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Đúng phiên bản hiện hành | `PUBLISHED`, thời điểm nằm trong `[valid_from, valid_until)` | Được phép truy xuất |
| Chưa đến ngày hiệu lực | `valid_from` lớn hơn thời điểm truy vấn | Không được truy xuất |
| Đã hết hiệu lực | `valid_until` nhỏ hơn hoặc bằng thời điểm truy vấn | Không được truy xuất |
| Bản nháp | `status = DRAFT` | Không xuất hiện trong truy vấn thông thường |
| Đã rút lại | `status = WITHDRAWN` | Không xuất hiện trong truy vấn thông thường |
| Sai tenant | `tenant_id` khác security context | Không được trả về |
| Sai ngôn ngữ | `language` không thuộc locale/fallback được phép | Bị loại hoặc chỉ xuất hiện theo chiến lược đa ngôn ngữ đã định nghĩa |
| Hai phiên bản liền kề | `valid_until` bản cũ bằng `valid_from` bản mới | Chỉ một bản phù hợp ở đúng thời điểm biên |
| Phiên bản chồng lấn | Hai bản cùng hiệu lực cho một tài liệu và locale | Validation phát hiện xung đột trước publish |
| Metadata thiếu hoặc sai kiểu | Thiếu `document_id`, `status`, hoặc thời gian là chuỗi không chuẩn | Ingestion bị từ chối hoặc đưa vào vùng cách ly |
| Chunk trùng ID | Cùng tenant, tài liệu, version và chunk index | Phát hiện xung đột hoặc xử lý idempotent theo chính sách |

Một test biên thời gian quan trọng là kiểm tra đúng tại `valid_from` và `valid_until`: tại `valid_from`, phiên bản được xem là có hiệu lực; tại `valid_until`, phiên bản đã hết hiệu lực. Hãy cố định `Clock` trong unit test thay vì phụ thuộc `Instant.now()`.

## 13. Quan sát metadata trong pipeline RAG

Khi một câu trả lời sai, cần xác định chunk được chọn thuộc phiên bản, ngôn ngữ và trạng thái nào. Nên ghi log cấu trúc với request ID, số lượng kết quả, ID chunk, `document_id`, `document_version`, `language`, `status`, khoảng hiệu lực và lý do filter. Có thể ghi điểm retrieval để phân tích thứ hạng nhưng không xem điểm đó là độ tin cậy của nội dung.

Các metric hữu ích gồm:

- Tỷ lệ chunk bị loại vì trạng thái hoặc thời gian hiệu lực.
- Tỷ lệ truy vấn không tìm thấy tài liệu ở locale chính và tỷ lệ phải dùng fallback.
- Số lần phát hiện phiên bản chồng lấn, metadata thiếu hoặc chunk mồ côi.
- Độ trễ filter/retrieval, số chunk được chọn và số token ngữ cảnh.
- Tỷ lệ citation ánh xạ được về nguồn và phiên bản đúng.

Tránh ghi toàn bộ metadata vào log nếu chứa đường dẫn nội bộ, tên người dùng hoặc thông tin nhạy cảm. Chỉ log các trường cần cho vận hành, áp dụng quyền truy cập log và thời hạn lưu phù hợp.

## 14. Quy trình triển khai đề xuất

Khi xây dựng metadata cho kho tri thức Spring AI, có thể đi theo trình tự sau:

1. Xác định định danh tài liệu logic, quy tắc version và ID chunk ổn định.
2. Thống nhất schema metadata, kiểu dữ liệu, language tag và từ điển status.
3. Định nghĩa rõ valid time, transaction time, timezone và quy ước khoảng `[from, until)`.
4. Xác định nguồn tin cậy cho tenant, quyền truy cập và trạng thái phát hành.
5. Xây dựng validator để từ chối metadata thiếu, sai kiểu, khoảng thời gian không hợp lệ hoặc revision chồng lấn.
6. Gắn metadata vào từng chunk trước khi ghi vào vector store.
7. Tạo filter theo tenant, status, language và thời điểm hiệu lực trong mọi truy vấn RAG.
8. Kiểm thử các trường hợp ranh giới thời gian, version, ngôn ngữ, tenant và vòng đời bằng vector store thực tế.
9. Xây dựng quy trình publish, withdraw, archive, delete và đối soát index có audit.
10. Theo dõi metadata của các chunk được truy xuất để giải thích và cải thiện câu trả lời.

Metadata tốt giúp mỗi câu trả lời RAG có thể truy ngược đến đúng tài liệu, đúng phiên bản, đúng ngôn ngữ và đúng thời điểm áp dụng. Khi schema được chuẩn hóa và filter được thực thi ở tầng truy xuất, ứng dụng Spring AI có cơ sở để tạo câu trả lời phù hợp với ngữ cảnh nghiệp vụ và bảo vệ ranh giới dữ liệu.

## Tài liệu tham khảo

- [Spring AI — Document API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): định danh, nội dung và metadata của `Document`.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, metadata filter và các phép toán lọc.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL tạo biểu thức metadata filter có kiểu dữ liệu.
