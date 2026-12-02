# Kế thừa metadata và gán định danh cho các đoạn sau khi chia

Khi chia một tài liệu thành nhiều chunk để tạo embedding, mỗi chunk phải giữ đủ thông tin để biết nó đến từ tài liệu nào, phiên bản nào và nằm ở vị trí nào. Đồng thời, mỗi chunk cần một ID riêng để vector store lưu, truy xuất, cập nhật và xóa đúng bản ghi.

Trong Spring AI, `Document` mang nội dung văn bản, ID và metadata. `TokenTextSplitter` hoặc splitter khác có thể biến một `Document` thành nhiều `Document` nhỏ hơn. Sau bước chia, ứng dụng cần kiểm tra metadata đầu ra và chủ động bổ sung những trường nguồn, phiên bản, vị trí và quy tắc chia đoạn mà pipeline cần. Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, đây là bước quan trọng để kết quả tìm kiếm có thể truy nguyên, filter đúng phạm vi và quản lý vòng đời dữ liệu.

## 1. Vì sao mỗi chunk cần metadata và ID riêng?

Giả sử một tài liệu hướng dẫn có 30 trang được chia thành 120 chunk. Khi vector store tìm thấy chunk thứ 45, ứng dụng cần biết chunk đó thuộc tài liệu nào, phiên bản nào, trang hoặc mục nào, tenant nào và được tạo bằng quy tắc chunking nào. Nếu metadata chỉ tồn tại ở `Document` ban đầu mà không được truyền tới từng chunk, thông tin này sẽ mất khi lưu và truy xuất.

ID cũng có vai trò riêng. Vector store cần phân biệt từng chunk ngay cả khi nhiều chunk cùng thuộc một tài liệu. Dùng `sourceId` làm ID cho tất cả chunk sẽ gây trùng định danh. Dùng ID ngẫu nhiên mới mỗi lần chạy lại khiến cùng một chunk bị xem là bản ghi mới, gây khó khăn cho retry, đồng bộ và xóa dữ liệu cũ.

Hai yêu cầu cần đáp ứng:

- **Metadata kế thừa:** mọi chunk mang theo thông tin nguồn và quyền truy cập cần thiết từ tài liệu cha, đồng thời có thể bổ sung metadata riêng của chunk.
- **ID xác định:** cùng một đầu vào và cùng một phiên bản quy tắc chia tạo ra cùng ID chunk; chunk khác nhau có ID khác nhau.

## 2. Phân biệt source ID, parent Document ID và chunk ID

Một pipeline có thể có ba cấp định danh:

| Định danh | Phạm vi | Ví dụ | Dùng để |
|---|---|---|---|
| `sourceId` | Tài liệu nghiệp vụ hoặc file gốc trong hệ thống | `handbook-2026` | Gom tất cả phiên bản và chunk về một nguồn |
| `sourceDocumentId` | Document trước khi chia, có thể đại diện một file, trang hoặc section | `handbook-2026-v3-page-17` | Truy nguyên đối tượng được đưa vào splitter |
| `chunkId` / `Document.id` | Một đoạn sau khi chia | `a8f2...` | Định danh duy nhất bản ghi vector |

Một nguồn có thể có nhiều phiên bản; mỗi phiên bản có thể được đọc thành nhiều `Document`; mỗi `Document` có thể sinh nhiều chunk. Vì vậy, không nên dùng một trường ID để đại diện cho cả ba cấp.

```mermaid
flowchart TD
    S[Source ID: handbook-2026] --> V1[Version 2]
    S --> V2[Version 3]
    V2 --> D1[Source Document: page 17]
    V2 --> D2[Source Document: page 18]
    D1 --> C1[Chunk ID: c-001]
    D1 --> C2[Chunk ID: c-002]
    D2 --> C3[Chunk ID: c-003]
```

Nếu reader tạo một `Document` cho mỗi trang, `sourceDocumentId` có thể đại diện cho trang. Nếu reader tạo một `Document` cho toàn bộ file, trường này đại diện cho file/phiên bản trước khi chia. Hãy thống nhất ý nghĩa trong ứng dụng và đặt tên metadata rõ ràng.

## 3. Thiết kế metadata kế thừa

Metadata nên chứa thông tin cần thiết để truy nguyên, lọc, phân quyền và vận hành. Không cần sao chép toàn bộ thông tin của source catalog vào từng chunk; chỉ lưu những trường mà pipeline truy xuất cần thường xuyên.

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Nguồn | `sourceId`, `sourceDocumentId`, `sourceTitle`, `sourceUri` | Nhận diện và hiển thị nguồn |
| Phiên bản | `sourceVersion`, `contentChecksum` | Phân biệt nội dung cũ/mới và phát hiện thay đổi |
| Vị trí | `pageNumber`, `section`, `startOffset`, `endOffset` | Dẫn về đúng vị trí trong tài liệu |
| Chunk | `chunkIndex`, `chunkCount`, `chunkingVersion` | Nhận diện thứ tự và cách chia |
| Embedding | `embeddingModel`, `embeddingDimensions` | Theo dõi không gian vector được dùng |
| Phân quyền | `tenantId`, `visibility`, `classification` | Giới hạn phạm vi truy xuất |
| Vận hành | `ingestionId`, `createdAt`, `parserVersion` | Điều tra và tái xử lý |

Metadata cần nhất quán về tên khóa và kiểu dữ liệu. Ví dụ, `pageNumber` nên luôn là số nguyên bắt đầu từ 1; `sourceVersion` có thể là chuỗi version hoặc số version nhưng phải thống nhất; `tenantId` nên là chuỗi ID ổn định, không phải tên hiển thị có thể thay đổi.

Với PGvector, metadata thường được lưu dưới dạng JSON/JSONB. Chỉ đưa vào các giá trị có thể serialize và được adapter hỗ trợ. Tránh nhét object Java tùy ý, dữ liệu nhị phân lớn hoặc nội dung không cần dùng để lọc vào metadata. File gốc và thông tin chi tiết có thể được quản lý trong source catalog hoặc object storage.

Không đặt thông tin bí mật như API key, mật khẩu, access token hoặc signed URL ngắn hạn trong metadata. Mọi chunk cần giữ `tenantId` và thuộc tính phân quyền cần thiết để filter được áp dụng nhất quán; tuy nhiên metadata filter không thay thế kiểm tra quyền ở tầng nghiệp vụ.

## 4. Metadata có tự được kế thừa sau khi split không?

Hành vi phụ thuộc splitter và phiên bản thư viện. Một số transformer giữ metadata của `Document` đầu vào, nhưng ứng dụng không nên dựa vào giả định đó mà không kiểm tra. Splitter tùy chỉnh, bước chuẩn hóa hoặc mapper trung gian có thể tạo `Document` mới và làm rơi trường metadata.

Quy trình an toàn:

1. Đọc metadata của `Document` trước khi chia.
2. Chạy splitter để nhận các chunk thô.
3. Kiểm tra metadata của từng chunk.
4. Sao chép metadata nguồn sang metadata chunk.
5. Ghi đè hoặc bổ sung các trường dành riêng cho chunk như `chunkIndex`, `chunkCount` và `chunkingVersion`.
6. Tạo ID chunk từ các thành phần định danh đã thống nhất.
7. Kiểm tra kết quả trước khi gọi `VectorStore.add(...)`.

Khi kết hợp metadata, có thể bắt đầu từ metadata của tài liệu nguồn, sau đó thêm metadata do splitter tạo ra. Cuối cùng, các khóa do ứng dụng quản lý như `sourceId`, `sourceVersion`, `tenantId` và `chunkIndex` cần được đặt lại theo giá trị đã xác thực để tránh bị ghi đè ngoài ý muốn.

## 5. Ví dụ kế thừa metadata sau TokenTextSplitter

Ví dụ sau chia một `Document` nguồn, sao chép metadata sang từng chunk và bổ sung các trường nhận diện. Để đơn giản, mỗi lần gọi xử lý một source document; nếu tài liệu có nhiều trang, có thể truyền `pageNumber` trong metadata của từng source document.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.HexFormat;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class MetadataAwareChunker {

    private final TokenTextSplitter splitter = new TokenTextSplitter();

    public List<Document> split(
            Document source,
            String sourceId,
            String sourceDocumentId,
            String sourceVersion,
            String chunkingVersion) {

        List<Document> rawChunks = splitter.apply(List.of(source));
        List<Document> chunks = new ArrayList<>(rawChunks.size());

        for (int index = 0; index < rawChunks.size(); index++) {
            Document rawChunk = rawChunks.get(index);

            Map<String, Object> metadata = new HashMap<>(source.getMetadata());
            metadata.putAll(rawChunk.getMetadata());

            // Các trường nguồn do ứng dụng quản lý được đặt lại sau khi merge.
            metadata.put("sourceId", sourceId);
            metadata.put("sourceDocumentId", sourceDocumentId);
            metadata.put("sourceVersion", sourceVersion);
            metadata.put("chunkIndex", index);
            metadata.put("chunkCount", rawChunks.size());
            metadata.put("chunkingVersion", chunkingVersion);

            Object pageNumber = metadata.getOrDefault("pageNumber", "none");
            String contentHash = sha256(rawChunk.getText());
            metadata.put("contentHash", contentHash);
            String identity = canonicalIdentity(
                sourceId,
                sourceVersion,
                String.valueOf(pageNumber),
                chunkingVersion,
                Integer.toString(index),
                contentHash
            );

            String chunkId = sha256(identity);
            chunks.add(new Document(chunkId, rawChunk.getText(), metadata));
        }

        return List.copyOf(chunks);
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private static String canonicalIdentity(String... parts) {
        StringBuilder identity = new StringBuilder();
        for (String part : parts) {
            identity.append(part.length()).append(':').append(part);
        }
        return identity.toString();
    }
}
```

Ví dụ dùng `HashMap` để tạo bản sao có thể chỉnh sửa, không thay đổi trực tiếp map metadata của tài liệu nguồn. Metadata từ chunk thô được merge vào trước; sau đó các trường nguồn và chunk do ứng dụng quản lý được đặt lại. `sourceDocumentId` được truyền vào như một định danh ổn định do source catalog hoặc ingestion job quản lý; không dùng ID ngẫu nhiên được sinh lại mỗi lần tạo `Document`. Hàm `canonicalIdentity` thêm độ dài từng thành phần trước giá trị để tránh hai tổ hợp trường khác nhau tạo cùng chuỗi do chứa ký tự phân cách. `contentHash` cũng được lưu vào metadata để hỗ trợ kiểm tra và đối chiếu.

`HexFormat` có từ Java 17. Nếu dự án dùng Java thấp hơn, có thể chuyển byte array thành chuỗi hex bằng helper tương ứng. Constructor `Document(id, text, metadata)` và API splitter cần đối chiếu với phiên bản Spring AI mà dự án sử dụng.

## 6. Thiết kế ID chunk ổn định

ID ổn định giúp cùng một đầu vào có thể được nhận diện qua các lần chạy lại. Một công thức định danh có thể kết hợp:

```text
chunkId = SHA-256(
  sourceId
  + sourceVersion
  + pageNumber/section
  + chunkingVersion
  + chunkIndex
  + contentHash
)
```

Các thành phần có vai trò khác nhau:

- `sourceId`: tách dữ liệu của hai tài liệu khác nhau dù nội dung giống nhau.
- `sourceVersion`: phân biệt các lần cập nhật nội dung nguồn.
- `pageNumber` hoặc `section`: tránh trùng khi index chunk được đánh lại trong từng trang/mục.
- `chunkingVersion`: phân biệt các cấu hình hoặc thuật toán chia đoạn.
- `chunkIndex`: phân biệt hai chunk có nội dung giống nhau trong cùng phạm vi.
- `contentHash`: làm ID thay đổi khi nội dung chunk thay đổi dù các thành phần vị trí còn lại giống nhau.

Đoạn code trên tạo ID xác định cho cùng source, version, vị trí, cấu hình chunking, index và nội dung. Nếu thay đổi văn bản nguồn hoặc cách chia, ID có thể thay đổi. Đây là hành vi phù hợp khi cần lập chỉ mục lại một phiên bản mới.

Không nên dùng `UUID.randomUUID()` nếu muốn retry có tính idempotent: mỗi lần chạy sẽ sinh ID khác nhau và có thể tạo bản ghi trùng. UUID ngẫu nhiên vẫn có thể phù hợp nếu hệ thống có một registry lưu ánh xạ ID và kiểm soát việc retry riêng.

### ID dựa trên index hay content?

ID có `chunkIndex` dễ triển khai và phân biệt các chunk trùng nội dung. Tuy nhiên, nếu chèn một đoạn ở đầu tài liệu, index của các chunk sau có thể thay đổi, kéo theo nhiều ID mới. ID chỉ dựa trên hash nội dung có thể giữ ID khi di chuyển chunk, nhưng hai chunk giống hệt nhau trong cùng tài liệu sẽ bị trùng.

Có thể chọn theo yêu cầu:

| Chiến lược | Ưu điểm | Đánh đổi |
|---|---|---|
| `sourceId + version + index` | Đơn giản, xác định và phân biệt vị trí | ID thay đổi khi thứ tự chunk thay đổi |
| `sourceId + version + contentHash` | Giữ ID khi chunk di chuyển nhưng nội dung không đổi | Chunk trùng nội dung cần thêm occurrence/position |
| `sourceId + version + section + offset + contentHash` | Có thêm thông tin vị trí để truy nguyên | Offset có thể thay đổi khi nội dung trước đó được chỉnh sửa |
| ID ngẫu nhiên + registry | Linh hoạt với quy trình quản lý ID riêng | Phải lưu mapping và xử lý idempotency ngoài splitter |

Với tài liệu được nạp lại theo phiên bản, chiến lược `sourceId + sourceVersion + chunkingVersion + chunkIndex + contentHash` là điểm khởi đầu dễ kiểm soát. Với hệ thống cần giữ ID qua các thay đổi nhỏ, hãy cân nhắc anchor theo heading/section, offset hoặc fingerprint nội dung và kiểm tra va chạm.

## 7. Phiên bản chunking là một phần của định danh

Khi thay đổi chunk size, overlap, tokenizer, quy tắc giữ heading hoặc thuật toán chia theo cấu trúc, kết quả chunk có thể thay đổi dù file nguồn không đổi. Vì vậy, cần ghi nhận `chunkingVersion` hoặc một fingerprint cấu hình.

Ví dụ metadata:

```java
metadata.put("chunkingVersion", "token-800-overlap-100-v2");
metadata.put("chunkSize", 800);
metadata.put("chunkOverlap", 100);
metadata.put("splitter", "TokenTextSplitter");
```

Các con số trên chỉ minh họa một cấu hình. Cần dùng đúng giá trị thực tế mà splitter đang chạy. Nếu thay đổi cấu hình nhưng giữ nguyên `chunkingVersion`, ID có thể không phản ánh lần chia mới và dữ liệu cũ khó phân biệt. Có thể lưu cả version dễ đọc và hash cấu hình để kiểm tra chính xác.

Tương tự, khi thay embedding model hoặc số chiều vector, nên ghi nhận `embeddingModel` và `embeddingDimensions` ở metadata hoặc source catalog. Thay đổi embedding model thường yêu cầu tái tạo vector; không trộn các vector không tương thích trong cùng một không gian tìm kiếm.

## 8. Kiểm tra metadata trước khi lưu VectorStore

Trước khi gọi `vectorStore.add(chunks)`, hãy kiểm tra các bất biến của dữ liệu:

- Mỗi chunk có `Document.id` khác rỗng và duy nhất trong batch.
- Mọi chunk có `sourceId`, `sourceVersion` và `chunkingVersion`.
- `chunkIndex` nằm trong khoảng hợp lệ và `chunkCount` phù hợp với batch/phạm vi chia.
- Metadata vị trí như `pageNumber`, `section`, `startOffset` được giữ đúng khi có trong nguồn.
- Metadata phân quyền như `tenantId` không bị mất trong bước split.
- Nội dung chunk không rỗng và nằm trong giới hạn model embedding.
- Metadata có thể serialize theo yêu cầu của vector store.

Ví dụ kiểm tra tối thiểu:

```java
public void validateChunks(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalArgumentException("Chunk ID is required");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalArgumentException("Duplicate chunk ID: " + chunk.getId());
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalArgumentException("Chunk text is empty: " + chunk.getId());
        }

        Map<String, Object> metadata = chunk.getMetadata();
        for (String required : List.of(
                "sourceId", "sourceVersion", "chunkIndex", "chunkingVersion")) {
            if (!metadata.containsKey(required) || metadata.get(required) == null) {
                throw new IllegalArgumentException(
                    "Missing metadata " + required + " in " + chunk.getId()
                );
            }
        }
    }
}
```

Đoạn kiểm tra cần import `Set` và `HashSet` cùng các kiểu dữ liệu được dùng. Tùy loại nguồn, có thể yêu cầu thêm `pageNumber`, `tenantId` hoặc `sourceDocumentId`. Nên định nghĩa schema metadata theo loại tài liệu để tránh áp dụng một trường bắt buộc không phù hợp cho mọi nguồn.

Sau khi kiểm tra đạt, mới gọi:

```java
validateChunks(chunks);
vectorStore.add(chunks);
```

Không nên chỉ kiểm tra chunk đầu tiên hoặc giả định metadata của mọi chunk giống nhau. Một lỗi ở một chunk có thể làm sai filter, citation hoặc phân quyền cho một phần dữ liệu.

## 9. Metadata kế thừa phục vụ filter và phân quyền

Metadata không chỉ phục vụ hiển thị nguồn. Các trường như `tenantId`, `documentType`, `visibility` hoặc `classification` có thể được dùng trong `SearchRequest` để giới hạn tập kết quả.

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình triển khai dịch vụ")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'guide'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Điều kiện filter phải được tạo từ ngữ cảnh đã xác thực ở server. Nếu `tenantId` bị mất khi split, chunk có thể không khớp filter; nếu tenant bị gán sai, dữ liệu có thể lộ sang phạm vi khác. Vì vậy, kiểm tra metadata phân quyền là một phần bắt buộc của bước chuẩn bị chunk.

Metadata filter không tự thay thế ACL. Backend vẫn cần xác minh quyền đọc tài liệu nguồn trước khi trả excerpt hoặc tạo link. Với hệ thống nhiều tenant, không để client tự gửi biểu thức filter tùy ý.

## 10. Cập nhật, retry và xóa chunk theo ID

ID xác định giúp retry cùng một phiên bản tạo ra các ID tương tự, nhưng không tự bảo đảm thao tác `add` là upsert. Hành vi khi một ID đã tồn tại phụ thuộc vector store và adapter cụ thể. Cần đọc tài liệu adapter đang dùng và thiết kế quy trình cập nhật rõ ràng.

Một quy trình thay phiên bản có thể là:

1. Tạo `sourceVersion` mới và sinh lại chunk với `chunkingVersion` tương ứng.
2. Validate metadata và ID của toàn bộ chunk.
3. Nạp chunk mới vào vector store.
4. Kiểm tra số lượng bản ghi và thử truy vấn một số nội dung đại diện.
5. Chuyển source catalog sang phiên bản mới được công bố.
6. Xóa ID chunk của phiên bản cũ theo API mà adapter hỗ trợ.

Nếu cần tránh khoảng trống truy xuất, có thể nạp và xác minh phiên bản mới trước khi chuyển trạng thái công bố. Trong giai đoạn chuyển đổi, filter cần giới hạn kết quả vào phiên bản được phép dùng.

Khi retry, ID ổn định giúp nhận diện cùng chunk. Tuy nhiên, cần xử lý các trường hợp một batch chỉ lưu thành công một phần, một số request timeout sau khi database đã commit, hoặc adapter không hỗ trợ upsert. Hãy ghi lại danh sách ID đã xử lý và dùng thao tác xóa/thay thế phù hợp để tránh dữ liệu trùng.

## 11. Kiểm thử metadata inheritance và chunk identity

Nên kiểm thử các thuộc tính của chunk thay vì chỉ kiểm tra số lượng kết quả:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Split một source document có metadata | Mọi chunk giữ `sourceId`, `sourceVersion` và `tenantId` |
| Một source document tạo nhiều chunk | Mỗi chunk có ID khác nhau và `chunkIndex` riêng |
| Chạy lại cùng đầu vào và cấu hình | Các chunk có cùng ID và metadata tương ứng |
| Thay đổi nội dung chunk | `contentHash` thay đổi và ID mới được tạo |
| Tăng source version | ID chunk thuộc phiên bản mới khác phiên bản cũ |
| Thay đổi chunking version | ID phản ánh cấu hình chia mới |
| Chunk có nội dung trùng | ID vẫn khác nhau nhờ index hoặc occurrence |
| Metadata thiếu trường bắt buộc | Validation chặn trước khi gọi `VectorStore.add` |
| Tìm kiếm có filter tenant | Chỉ trả về chunk có metadata tenant phù hợp |

Với dữ liệu đã lưu, có thể chạy kiểm tra đối chiếu số chunk theo `sourceId` và `sourceVersion`, tìm ID trùng, phát hiện metadata thiếu và so sánh số lượng chunk mong đợi với số lượng thực tế. Những kiểm tra này hữu ích sau khi thay splitter hoặc chạy lại ingestion.

## 12. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chunk không có `sourceId` | Splitter hoặc mapper tạo `Document` mới mà không sao chép metadata | Merge metadata nguồn vào từng chunk sau split |
| Nhiều chunk dùng chung ID | Dùng source ID làm ID chunk | Sinh ID riêng từ source/version/vị trí/nội dung |
| Retry tạo bản ghi trùng | Dùng UUID ngẫu nhiên mỗi lần chạy | Dùng ID xác định hoặc registry ID và kiểm soát upsert |
| ID thay đổi hàng loạt sau khi sửa một đoạn đầu tài liệu | ID phụ thuộc `chunkIndex` | Cân nhắc anchor theo section, offset hoặc fingerprint nội dung |
| Filter trả thiếu kết quả | Metadata filter không được kế thừa hoặc sai kiểu dữ liệu | Kiểm tra metadata từng chunk và schema metadata |
| Chunk của tenant khác xuất hiện | Metadata tenant bị gán sai hoặc filter không được áp dụng phía server | Xác thực tenant, validate metadata và kiểm tra ACL |
| Không xóa được chunk cũ | Không lưu danh sách chunk ID hoặc hiểu nhầm `add` là upsert | Lưu mapping source-version-chunk và dùng API delete phù hợp adapter |
| Chunk cũ và mới cùng xuất hiện | Chưa chuyển version công bố hoặc chưa lọc version | Quản lý trạng thái phiên bản và filter theo version |

## 13. Ghi nhớ

- `sourceId`, `sourceDocumentId` và `chunkId` đại diện cho ba cấp định danh khác nhau.
- Kiểm tra metadata thực tế sau splitter; chủ động sao chép metadata nguồn sang từng chunk.
- Mỗi chunk cần ID riêng và ID nên xác định theo nguồn, version, vị trí, cấu hình chunking và nội dung.
- Ghi nhận `chunkingVersion` để phân biệt các lần chia bằng cấu hình khác nhau.
- Validate ID, metadata nguồn, metadata tenant và nội dung trước khi gọi `VectorStore.add(...)`.
- ID ổn định hỗ trợ retry nhưng không tự bảo đảm adapter thực hiện upsert.
- Khi cập nhật hoặc xóa, quản lý đầy đủ các chunk ID theo source và version.

Khi metadata được kế thừa đầy đủ và ID chunk được thiết kế nhất quán, Spring AI có thể lưu, tìm kiếm, trích dẫn, cập nhật và xóa từng đoạn mà vẫn giữ được quan hệ với tài liệu nguồn.
