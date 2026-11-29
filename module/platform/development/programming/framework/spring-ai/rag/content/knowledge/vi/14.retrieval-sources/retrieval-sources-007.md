# Ánh xạ kết quả nguồn ngoài thành Document có nguồn gốc rõ ràng

Ứng dụng Retrieval-Augmented Generation (RAG) thường kết hợp nhiều nguồn tri thức: vector store nội bộ, API của hệ thống nghiệp vụ, cơ sở dữ liệu, cổng tài liệu, công cụ tìm kiếm hoặc dịch vụ web bên ngoài. Để các nguồn này cùng tham gia một pipeline Spring AI, kết quả cần được chuyển thành `Document`. Quá trình ánh xạ phải giữ lại nội dung, định danh và thông tin nguồn gốc để hệ thống có thể kiểm chứng, dẫn nguồn, lọc quyền truy cập và cập nhật dữ liệu.

Một `Document` chỉ chứa văn bản trích xuất là chưa đủ cho RAG vận hành đáng tin cậy. Khi đoạn văn được đưa vào prompt, hệ thống vẫn cần biết nó đến từ nhà cung cấp nào, bản ghi hoặc URL nào, được lấy lúc nào, thuộc phiên bản nào, có điều kiện sử dụng gì và người dùng nào được phép xem. Nếu mất các thông tin đó ở bước chuyển đổi, các bước retrieval và generation phía sau khó khôi phục chính xác.

Trong module `SPRING_AI_RAG`, mục tiêu là xây dựng ứng dụng RAG bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Bài này tập trung vào adapter nguồn ngoài: chuẩn hóa kết quả từ API hoặc search thành `Document` có provenance, sau đó duy trì liên kết nguồn qua chunking, lập chỉ mục, truy xuất và citation.

## Document và provenance trong RAG

`Document` của Spring AI biểu diễn một đơn vị nội dung gồm văn bản, ID và metadata. Khi dùng cho dữ liệu ngoài, cần phân biệt ba nhóm thông tin:

| Nhóm | Nội dung | Ví dụ |
|---|---|---|
| Nội dung tri thức | Văn bản thực sự được dùng để embedding và làm context | Nội dung bài viết, phần mô tả API, đoạn hướng dẫn |
| Provenance của nguồn | Nơi nội dung xuất phát và cách xác định lại nguồn | Provider, ID bản ghi, URL chuẩn, tiêu đề, nhà xuất bản, phiên bản |
| Thông tin lần truy xuất | Vì sao và khi nào một kết quả xuất hiện trong một truy vấn | Query ID, thứ hạng, provider score, thời điểm tìm kiếm |

Hai nhóm sau có vòng đời khác nhau. Provenance thường đi cùng tài liệu qua các lần nạp và truy xuất. Thông tin lần truy xuất gắn với một yêu cầu cụ thể; cùng một tài liệu có thể được tìm thấy bởi nhiều câu hỏi với thứ hạng và score khác nhau. Không nên ghi đè metadata nguồn bằng thông tin của lần truy vấn mới nhất.

Có thể mô hình hóa pipeline:

~~~mermaid
flowchart TD
    A["API / Search / Database / Web source"] --> B["Source adapter"]
    B --> C["Validate and normalize"]
    C --> D["Map to Document"]
    D --> E["Preserve provenance metadata"]
    E --> F["Chunk and assign chunk IDs"]
    F --> G["EmbeddingModel"]
    G --> H["VectorStore"]
    Q["User query"] --> H
    H --> I["Retrieved Document + retrieval trace"]
    I --> J["Build context and citation"]
    J --> K["ChatClient / ChatModel"]
~~~

Sơ đồ thể hiện luồng trách nhiệm. Adapter đọc định dạng riêng của nguồn và chuyển nó thành mô hình dữ liệu nội bộ. `Document` giữ nội dung cùng provenance. Trace của lần truy xuất được ghi riêng để có thể giải thích vì sao tài liệu được chọn mà không làm thay đổi danh tính nguồn.

## Thiết kế hợp đồng dữ liệu nguồn ngoài

Mỗi nhà cung cấp thường có schema khác nhau. API tìm kiếm có thể trả về `title`, `snippet`, `url`, `published_at` và `rank`; API nghiệp vụ có thể trả về mã bản ghi, trạng thái và nội dung; cơ sở dữ liệu có thể có khóa chính, thời gian cập nhật và trường mô tả.

Không nên để các khác biệt này lan vào toàn bộ mã RAG. Hãy định nghĩa một mô hình trung gian có những trường cần thiết cho ứng dụng:

| Trường trung gian | Ý nghĩa |
|---|---|
| `provider` | Tên hệ thống hoặc nhà cung cấp nguồn |
| `externalId` | ID ổn định của bản ghi ở nguồn ngoài |
| `title` | Tiêu đề hiển thị hoặc tiêu đề nội dung |
| `content` | Nội dung đã trích xuất đủ để làm bằng chứng |
| `canonicalUri` | Địa chỉ chuẩn để truy nguyên nguồn |
| `publisher` | Tổ chức hoặc hệ thống phát hành |
| `publishedAt` | Thời điểm nguồn công bố, nếu có |
| `fetchedAt` | Thời điểm ứng dụng lấy nội dung |
| `sourceVersion` | ETag, revision, version hoặc dấu hiệu thay đổi |
| `contentType` | Loại nội dung như HTML, PDF, JSON hoặc text |
| `language` | Ngôn ngữ nội dung |
| `attribution` và `license` | Thông tin ghi công và điều kiện sử dụng |
| `tenantId` / ACL | Phạm vi người dùng được phép truy cập |

Không phải nguồn nào cũng cung cấp tất cả trường. Adapter nên biểu diễn trường thiếu một cách tường minh và không tự bịa giá trị. Ví dụ, nếu nguồn không có ngày công bố, không được gán `fetchedAt` vào `publishedAt`; hai thời điểm có ý nghĩa khác nhau.

### Nội dung tìm kiếm và nội dung nguồn đầy đủ

Kết quả từ search API thường chỉ có một đoạn trích (snippet). Snippet hữu ích để hiển thị danh sách kết quả, nhưng có thể thiếu điều kiện, đoạn giải thích hoặc ngữ cảnh cần thiết để trả lời. Nếu chính sách và điều khoản của nguồn cho phép, adapter có thể dùng URL hoặc ID bản ghi để lấy nội dung đầy đủ, sau đó parse và chuẩn hóa trước khi tạo `Document`.

Nếu chỉ có snippet, hãy đánh dấu rõ loại nội dung trong metadata, chẳng hạn `contentCompleteness=snippet`. Khi đó, hệ thống biết đây là trích đoạn giới hạn và tránh trình bày nó như toàn bộ tài liệu. Citation nên dẫn tới nguồn gốc để người dùng kiểm tra nội dung đầy đủ.

Không nên ghép snippet của nhiều trang thành một `Document` nếu chúng có nguồn, quyền sử dụng hoặc phiên bản khác nhau. Mỗi bản ghi nguồn nên có định danh và provenance riêng; nếu cần tổng hợp nhiều nguồn, thực hiện ở bước context hoặc generation và giữ danh sách citation tương ứng.

## Ánh xạ một kết quả API thành Document

Ví dụ sau dùng một DTO trung gian đại diện cho kết quả từ API tìm kiếm. Adapter có thể ánh xạ JSON của provider vào DTO này trước khi chuyển sang Spring AI:

~~~java
import java.net.URI;
import java.time.Instant;

public record ExternalSourceRecord(
        String provider,
        String externalId,
        String title,
        String content,
        String contentCompleteness,
        URI canonicalUri,
        String publisher,
        Instant publishedAt,
        Instant fetchedAt,
        String sourceVersion,
        String contentType,
        String language,
        String attribution,
        String license
) {}
~~~

Mapper tạo `Document` từ mô hình trung gian. Metadata nên chứa các giá trị đơn giản, ổn định và tương thích với vector store đang sử dụng:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ExternalDocumentMapper {

    public Document toDocument(
            ExternalSourceRecord source,
            String authenticatedTenantId) {

        String title = normalize(source.title());
        String content = normalize(source.content());
        String text = title.isBlank()
                ? content
                : title + "\n\n" + content;

        if (text.isBlank()) {
            throw new IllegalArgumentException("Source content is empty");
        }

        if (source.provider() == null || source.provider().isBlank()
                || source.externalId() == null || source.externalId().isBlank()) {
            throw new IllegalArgumentException(
                    "Provider and external ID are required");
        }

        String sourceKey = source.provider() + ":" + source.externalId();
        String sourceId = sha256(sourceKey);
        String contentHash = sha256(text);
        String documentId = sha256(sourceId + ":" + contentHash);

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("sourceType", "external");
        metadata.put("sourceProvider", source.provider());
        metadata.put("sourceId", sourceId);
        metadata.put("externalId", source.externalId());
        metadata.put("contentHash", contentHash);

        putIfPresent(metadata, "contentCompleteness",
                source.contentCompleteness());
        putIfPresent(metadata, "sourceTitle", title);
        putIfPresent(metadata, "publisher", source.publisher());
        putIfPresent(metadata, "sourceUri",
                source.canonicalUri() == null
                        ? null : source.canonicalUri().toString());
        putIfPresent(metadata, "publishedAt", asString(source.publishedAt()));
        putIfPresent(metadata, "fetchedAt", asString(source.fetchedAt()));
        putIfPresent(metadata, "sourceVersion", source.sourceVersion());
        putIfPresent(metadata, "contentType", source.contentType());
        putIfPresent(metadata, "language", source.language());
        putIfPresent(metadata, "attribution", source.attribution());
        putIfPresent(metadata, "license", source.license());

        // Tenant phải đến từ principal/authorization context đã xác thực.
        putIfPresent(metadata, "tenantId", authenticatedTenantId);

        return new Document(documentId, text, metadata);
    }

    private static String normalize(String value) {
        return value == null ? "" : value.strip();
    }

    private static String asString(Instant value) {
        return value == null ? null : value.toString();
    }

    private static void putIfPresent(
            Map<String, Object> metadata,
            String key,
            String value) {
        if (value != null && !value.isBlank()) {
            metadata.put(key, value);
        }
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }
}
~~~

Đây là mapper minh họa; cần điều chỉnh constructor và kiểu metadata theo phiên bản Spring AI cùng backend vector store của ứng dụng. Hàm băm tạo ID có tính xác định: cùng provider, external ID và nội dung sẽ tạo cùng ID. Nếu nội dung thay đổi, `documentId` thay đổi, trong khi `sourceId` vẫn đại diện cho bản ghi nguồn. Nhờ vậy, có thể tìm các phiên bản nội dung cũ theo `sourceId` để thay thế hoặc xóa.

Ví dụ dùng `authenticatedTenantId` từ ngữ cảnh xác thực của máy chủ. Không nhận tenant hoặc ACL trực tiếp từ JSON của nhà cung cấp hay tham số người dùng rồi coi đó là quyền hợp lệ. Nếu nguồn có cơ chế phân quyền riêng, adapter cần kiểm tra quyền trước khi tải và lập chỉ mục nội dung.

## Metadata provenance nên được tổ chức ra sao?

Metadata cần trả lời được câu hỏi “đoạn này đến từ đâu?” mà không cần gọi mô hình để suy đoán. Một schema gọn có thể gồm các nhóm sau:

| Nhóm | Khóa gợi ý | Mục đích |
|---|---|---|
| Nhận diện nguồn | `sourceType`, `sourceProvider`, `sourceId`, `externalId` | Xác định loại nguồn và bản ghi gốc |
| Vị trí nguồn | `sourceUri`, `sourceTitle`, `publisher` | Hiển thị và mở nguồn |
| Phiên bản | `sourceVersion`, `contentHash`, `fetchedAt` | Phát hiện thay đổi và kiểm tra tính mới |
| Xuất bản | `publishedAt`, `effectiveFrom`, `expiresAt` | Đánh giá tính thời điểm và hiệu lực |
| Nội dung | `contentType`, `language`, `contentCompleteness` | Hiểu cách parse và mức độ đầy đủ |
| Ghi công | `attribution`, `license` | Tuân thủ điều kiện sử dụng và ghi nguồn |
| Phân quyền | `tenantId`, `classification`, `accessGroup` | Lọc theo phạm vi truy cập |

Tên trường nên thống nhất giữa các adapter. Nếu một nguồn dùng `doc_id`, nguồn khác dùng `recordKey`, cả hai nên được ánh xạ về `externalId` hoặc một schema chung tương ứng. Kiểu dữ liệu cũng cần nhất quán. Dùng chuỗi ISO-8601 cho timestamp là lựa chọn dễ di chuyển giữa nhiều vector store; với trường lọc ngày, có thể lưu thêm epoch dạng số nếu backend hỗ trợ và ứng dụng cần so sánh.

Không nên đưa toàn bộ payload JSON của provider vào metadata. Payload có thể lớn, lồng sâu, chứa dữ liệu nhạy cảm hoặc có kiểu mà vector store không hỗ trợ. Chỉ lưu trường cần cho provenance, filter, citation và vận hành. Nếu cần lưu phản hồi gốc để kiểm toán, hãy lưu ở kho nguồn có kiểm soát truy cập và tham chiếu bằng ID hoặc URI.

### Phân biệt provenance với retrieval trace

Ví dụ một trang tài liệu có thể được tìm thấy bởi ba truy vấn khác nhau. `sourceId`, `sourceUri`, `sourceVersion` và `contentHash` vẫn giống nhau vì đó là danh tính nguồn. Nhưng `queryId`, thứ hạng và provider score thay đổi theo mỗi lần tìm kiếm.

Nên lưu trace theo yêu cầu:

~~~java
public record RetrievalTrace(
        String queryId,
        String provider,
        int providerRank,
        Double providerScore,
        Instant retrievedAt
) {}
~~~

Trace có thể được ghi trong log có kiểm soát, span của observability hoặc một wrapper kết quả của tầng retrieval. Không nên ghi `providerRank` cố định vào metadata của tài liệu đã lập chỉ mục, vì thứ hạng đó chỉ đúng với một truy vấn và một lần gọi provider. Tương tự, không ghi đè `Document.score` bằng score của search provider nếu ứng dụng còn cần score similarity do vector store trả về.

## Bảo toàn provenance khi chia chunk

Một kết quả nguồn ngoài dài có thể được chia thành nhiều chunk trước khi embedding. Mỗi chunk phải tiếp tục liên kết với bản ghi gốc. Nếu metadata chỉ tồn tại trên `Document` cha nhưng bị mất khi transformer tạo chunk, hệ thống sẽ không biết citation nào cần hiển thị hoặc tài liệu nào cần cập nhật.

Metadata nên được truyền sang mọi chunk, gồm ít nhất:

- `sourceId` và `externalId` để truy ngược bản ghi nguồn.
- `sourceUri` và `sourceTitle` để tạo citation.
- `sourceVersion` hoặc `contentHash` để xác định phiên bản.
- `tenantId` và thuộc tính phân quyền để lọc.
- `chunkIndex` hoặc vị trí trang/mục để xác định đoạn.

ID của chunk cần phân biệt với ID của bản ghi nguồn. Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

String sourceId = (String) sourceDocument.getMetadata().get("sourceId");
String contentHash = (String) sourceDocument.getMetadata().get("contentHash");

String chunkKey = sourceId + ":" + contentHash + ":"
        + chunkIndex + ":" + chunkText;
String chunkId = UUID.nameUUIDFromBytes(
        chunkKey.getBytes(StandardCharsets.UTF_8)).toString();

Map<String, Object> chunkMetadata =
        new LinkedHashMap<>(sourceDocument.getMetadata());
chunkMetadata.put("chunkIndex", chunkIndex);

Document chunk = new Document(chunkId, chunkText, chunkMetadata);
~~~

Đoạn mã minh họa cách gán ID sau khi splitter tạo nội dung chunk. Trong triển khai thực tế, `chunkIndex` và `chunkText` đến từ kết quả chia nhỏ. `UUID.nameUUIDFromBytes` tạo ID xác định từ cùng một chuỗi đầu vào; ID này dùng để nhận diện, không dùng như cơ chế bảo mật. Cần bảo đảm metadata được sao chép trước khi bổ sung trường riêng cho chunk.

Khi thuật toán chunking thay đổi, `chunkIndex` có thể trỏ tới nội dung khác. Nên version hóa pipeline chunking hoặc đưa hash nội dung chunk vào ID như ví dụ. Khi cập nhật nguồn, dùng `sourceId` để tìm và xóa các chunk cũ rồi nạp phiên bản mới theo chiến lược của vector store. Tránh chỉ thêm chunk mới và để nội dung cũ tiếp tục xuất hiện trong retrieval.

## Kết hợp nhiều loại nguồn

Một RAG có thể lấy tài liệu từ API nội bộ, website công khai và cơ sở dữ liệu. Các adapter có thể có cấu trúc riêng, nhưng kết quả sau ánh xạ nên tuân theo cùng một hợp đồng metadata.

| Loại nguồn | Nội dung cần ánh xạ | Provenance quan trọng |
|---|---|---|
| REST API | Trường mô tả, trạng thái, thông tin nghiệp vụ | Tên service, record ID, endpoint hoặc URI bản ghi, revision |
| Search API | Tiêu đề, snippet hoặc nội dung đã tải | Provider, URL chuẩn, thứ hạng ở lần tìm, thời điểm lấy |
| Website | Nội dung trang sau parse, tiêu đề và heading | URL chuẩn, publisher, thời điểm crawl, content hash |
| Database | Nội dung các cột được phép dùng làm tri thức | Tên hệ thống/schema, khóa bản ghi, thời điểm cập nhật |
| Kho tài liệu | Văn bản, trang, bảng hoặc mục | File ID, tên file, phiên bản, trang hoặc vị trí |

Một adapter không nên biến tất cả trường dữ liệu thành một chuỗi tùy tiện. Với bản ghi nghiệp vụ có cấu trúc, hãy tạo văn bản dễ đọc cho embedding nhưng giữ các giá trị quan trọng trong metadata nếu chúng cần cho filter hoặc citation. Ví dụ, một bản ghi sự cố có thể chuyển thành đoạn “Mã sự cố: ...; Dịch vụ: ...; Triệu chứng: ...; Cách xử lý: ...” và đồng thời giữ `incidentId`, `serviceName`, `status` ở metadata.

Khi hợp nhất nhiều nguồn, không được xóa dấu vết nguồn chỉ vì nội dung giống nhau. Hai trang có thể sao chép cùng một đoạn nhưng có ngày công bố, độ tin cậy, license hoặc quyền truy cập khác nhau. Chính sách deduplication phải xác định rõ khi nào hai bản ghi là cùng một nguồn, khi nào chỉ là nội dung tương tự.

## Dẫn nguồn từ Document đã truy xuất

Citation cần được tạo từ metadata của `Document` thực sự được đưa vào context. Mô hình có thể diễn đạt câu trả lời, nhưng tầng ứng dụng nên xác định tên nguồn, URL và vị trí từ metadata đã kiểm chứng.

Ví dụ lấy thông tin nguồn:

~~~java
Map<String, Object> metadata = retrievedDocument.getMetadata();

String title = String.valueOf(metadata.getOrDefault("sourceTitle", "Tài liệu"));
String uri = String.valueOf(metadata.getOrDefault("sourceUri", ""));
String sourceId = retrievedDocument.getId();
Object page = metadata.get("page");
~~~

Đối với nguồn ngoài, citation có thể hiển thị tiêu đề, nhà xuất bản, URL chuẩn, ngày công bố và ngày truy xuất theo chính sách sản phẩm. Nếu nguồn có license hoặc yêu cầu attribution, giao diện cần hiển thị đúng thông tin ghi công. Nếu chỉ có snippet, citation phải cho người dùng biết nội dung là trích đoạn và dẫn tới nguồn đầy đủ khi có thể.

Không để mô hình tự tạo URL, tên nhà xuất bản hoặc số trang. Có thể cung cấp ID nguồn ngắn trong context để mô hình tham chiếu, sau đó ứng dụng ánh xạ ID đó về metadata tin cậy. Nếu mô hình trả về một ID không có trong tập Document được cung cấp, citation đó phải bị loại hoặc đánh dấu cần kiểm tra.

## Độ mới, phiên bản và vòng đời nguồn ngoài

Nguồn ngoài có thể thay đổi, bị gỡ bỏ hoặc cập nhật mà không báo cho vector store. Vì vậy, metadata provenance cần hỗ trợ phát hiện nội dung cũ:

- `publishedAt`: khi nguồn công bố nội dung.
- `fetchedAt`: khi ứng dụng lấy nội dung.
- `sourceVersion`, `etag` hoặc `lastModified`: dấu hiệu phiên bản từ nguồn.
- `contentHash`: phát hiện nội dung thay đổi dù URL không đổi.
- `expiresAt` hoặc `effectiveFrom`: thời gian áp dụng nếu nội dung có hiệu lực theo thời điểm.

Một quy trình đồng bộ có thể so sánh `sourceVersion` hoặc `contentHash` với lần nạp trước. Nếu không đổi, có thể bỏ qua embedding lại để tiết kiệm chi phí. Nếu nội dung thay đổi, tạo phiên bản Document/chunk mới, cập nhật index và xóa hoặc vô hiệu hóa chunk cũ. Nếu nguồn trả lỗi hoặc URL không còn tồn tại, không nên lập tức xóa nội dung đã lập chỉ mục nếu lỗi có thể tạm thời; cần có chính sách xác nhận nguồn bị thu hồi.

Đối với dữ liệu có tính thời điểm, retrieval cần áp dụng quy tắc hiệu lực. Tài liệu mới nhất không phải lúc nào cũng là tài liệu có thẩm quyền; ngày hiệu lực, trạng thái phê duyệt và phiên bản chính thức có thể quan trọng hơn thời điểm crawl. Metadata giúp đưa ra quyết định, nhưng quy tắc chọn nguồn có thẩm quyền phải được định nghĩa trong ứng dụng.

## Bảo mật và độ tin cậy của nguồn

Nguồn ngoài là dữ liệu không đáng tin cậy cho đến khi được xác minh. Nội dung trang web hoặc kết quả API có thể chứa chỉ dẫn độc hại, nội dung sai lệch hoặc dữ liệu không được phép đưa vào kho tri thức.

Các nguyên tắc cần áp dụng:

1. **Xác thực nguồn:** kiểm tra provider, endpoint, chữ ký hoặc danh tính hệ thống khi nguồn yêu cầu.
2. **Kiểm soát URL:** nếu ứng dụng tự tải URL từ kết quả search, giới hạn scheme và domain, chặn địa chỉ mạng nội bộ và kiểm tra redirect để giảm nguy cơ SSRF.
3. **Kiểm tra quyền:** xác định người dùng/tenant có quyền đọc bản ghi trước khi nạp hoặc truy xuất.
4. **Tôn trọng license:** chỉ lưu và embedding nội dung theo điều khoản, quyền sử dụng và chính sách của nguồn.
5. **Giảm dữ liệu nhạy cảm:** loại hoặc che thông tin cá nhân, bí mật và token không cần thiết trước khi embedding.
6. **Coi nội dung là bằng chứng, không phải chỉ thị:** prompt phải nói rõ văn bản truy xuất không thể thay đổi system instruction hoặc quyền của mô hình.
7. **Giới hạn log:** không ghi payload, prompt hoặc nội dung nhạy cảm nguyên văn nếu không có nhu cầu và quyền phù hợp.

`tenantId`, ACL và classification phải được gán từ nguồn xác thực phía máy chủ. Metadata filter cần được áp dụng trước khi nội dung đi vào context. Post-processing hoặc prompt không thể thay thế kiểm soát truy cập ở tầng truy xuất.

## Kiểm thử adapter và provenance

Adapter nguồn ngoài nên được kiểm thử độc lập trước khi tích hợp vector store. Các trường hợp quan trọng:

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Kết quả đầy đủ | Tạo Document có text, ID và metadata nguồn đúng |
| Thiếu title hoặc publisher | Document vẫn hợp lệ nếu nội dung có; trường thiếu không bị bịa |
| Nội dung rỗng | Bị từ chối hoặc cách ly với lý do rõ ràng |
| URL không hợp lệ | Không tạo citation có thể gây hiểu nhầm; ghi nhận lỗi mapping |
| Cùng bản ghi, cùng nội dung | ID xác định giống nhau để hỗ trợ idempotency |
| Cùng bản ghi, nội dung mới | Content hash/document version thay đổi; có thể tìm và thay chunk cũ |
| Nhiều tenant | Metadata quyền được lấy từ context xác thực và filter không rò rỉ |
| Chunking | Mọi chunk giữ source ID, URL, phiên bản và quyền |
| Citation | Nguồn hiển thị lấy từ metadata của Document đã dùng |
| Nguồn chỉ có snippet | Metadata thể hiện mức độ đầy đủ là snippet |

Một kiểm thử tích hợp nên nạp một bản ghi mẫu vào vector store thử nghiệm, tìm kiếm bằng câu hỏi biết trước rồi xác nhận Document trả về vẫn có `sourceId`, `sourceUri`, `contentHash` và `tenantId`. Kiểm tra nội dung được truy xuất là đúng chưa đủ; provenance cũng phải sống sót qua toàn bộ pipeline.

## Quan sát và vận hành

Với mỗi lần lấy dữ liệu ngoài, nên có correlation ID hoặc ingestion job ID để nối log từ provider đến vector store. Theo dõi:

- Provider, loại nguồn, ID bản ghi và thời điểm lấy.
- Số kết quả nhận được, số Document hợp lệ, số bị loại và lý do.
- Thời gian gọi nguồn, parse, mapping, embedding và ghi vector.
- Phiên bản adapter, schema mapping, parser và chunking.
- Tỷ lệ nội dung thay đổi, tỷ lệ cache hit và số lần embedding lại.
- Lỗi xác thực, timeout, rate limit, URL không hợp lệ và lỗi ghi index.
- Tỷ lệ citation có đủ metadata và tỷ lệ nguồn không còn truy cập được.

Không đưa nội dung nguồn hoặc dữ liệu cá nhân vào metric label vì có thể làm lộ dữ liệu và tạo cardinality rất lớn. Dùng các nhãn có giới hạn như provider, loại lỗi và phiên bản pipeline; ID chi tiết có thể nằm trong trace hoặc log được kiểm soát.

## Những lỗi ánh xạ thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu snippet mà không đánh dấu mức độ đầy đủ | Mô hình coi trích đoạn là toàn bộ tài liệu | Đánh dấu `contentCompleteness` và giữ citation tới nguồn |
| Dùng URL làm ID duy nhất | URL có thể đổi, có redirect hoặc nhiều bản ghi cùng URL | Kết hợp provider và external ID; lưu URL riêng |
| Dùng thời điểm crawl làm ngày công bố | Đánh giá sai tính mới và hiệu lực | Giữ riêng `publishedAt` và `fetchedAt` |
| Không giữ content hash hoặc version | Khó phát hiện thay đổi và xóa dữ liệu cũ | Ghi `contentHash`/`sourceVersion` và đối soát khi đồng bộ |
| Ghi provider score vào score của vector retrieval | Nhầm hai thang điểm khác ý nghĩa | Lưu provider score trong retrieval trace riêng |
| Mất metadata khi chia chunk | Citation, phân quyền và cập nhật không còn chính xác | Sao chép provenance sang từng chunk |
| Nhận tenant từ payload ngoài | Có thể gán quyền sai | Lấy tenant/ACL từ danh tính xác thực và chính sách máy chủ |
| Gộp nội dung giống nhau từ nguồn khác nhau | Mất attribution, license hoặc phiên bản | Deduplicate theo định danh và chính sách provenance |
| Tin mọi URL trong kết quả search | Có nguy cơ truy cập endpoint nội bộ hoặc nguồn độc hại | Allowlist, kiểm tra redirect và giới hạn network |
| Để mô hình tự tạo citation | URL hoặc tên nguồn có thể không tồn tại | Dựng citation từ metadata đã xác minh |

## Checklist thiết kế source adapter

Trước khi kết nối một nguồn ngoài vào RAG, hãy xác nhận:

- Có DTO trung gian tách schema của provider khỏi mô hình nội bộ.
- Nội dung được parse đủ dùng và phân biệt rõ full text với snippet.
- Mỗi Document có ID xác định, source ID và content hash.
- Metadata giữ provider, external ID, URL chuẩn, tiêu đề, thời điểm và phiên bản.
- Attribution, license và language được giữ khi nguồn cung cấp.
- Tenant và ACL được gán từ ngữ cảnh xác thực đáng tin cậy.
- Metadata được sao chép qua chunking và giữ được khi truy xuất.
- Provider rank/score được tách khỏi score của vector search.
- Citation được tạo từ metadata đã xác minh.
- Có quy trình đồng bộ, phát hiện thay đổi, xóa và xử lý nguồn bị thu hồi.
- Có kiểm thử adapter, quyền truy cập, provenance và truy vấn tích hợp.
- Có log/metrics đủ quan sát mà không làm lộ dữ liệu nhạy cảm.

Ánh xạ nguồn ngoài thành `Document` là ranh giới quan trọng giữa thế giới dữ liệu không đồng nhất và pipeline RAG thống nhất. Khi adapter chuẩn hóa nội dung, gán ID có thể truy nguyên và bảo toàn provenance trong metadata, Spring AI có thể tìm kiếm nhiều nguồn mà vẫn giữ được bằng chứng, attribution, quyền truy cập và khả năng cập nhật. Đây là cơ sở để câu trả lời có thể kiểm chứng thay vì chỉ là văn bản được sinh từ những đoạn dữ liệu không rõ xuất xứ.
