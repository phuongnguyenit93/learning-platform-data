# Thiết kế sourceId, chunkId và liên kết ngược về tài liệu gốc

Trong ứng dụng Retrieval-Augmented Generation (RAG), một câu trả lời đáng tin cậy cần truy ngược được tới những đoạn tài liệu đã hỗ trợ nó. Muốn làm được điều đó, mỗi tài liệu nguồn và mỗi đoạn được lập chỉ mục phải có định danh rõ ràng, metadata đủ để xác định vị trí, cùng một quy tắc quản lý phiên bản. Nếu chỉ lưu văn bản và vector, ứng dụng có thể tìm được nội dung gần nghĩa nhưng khó giải thích nội dung đến từ đâu, thuộc phiên bản nào và người dùng có được phép mở tài liệu gốc hay không.

Với Spring AI, `Document` biểu diễn một đơn vị nội dung cùng định danh và metadata. Trong pipeline RAG, có thể dùng `Document.id` làm định danh bản ghi chunk trong chỉ mục, còn metadata lưu `sourceId`, phiên bản tài liệu và vị trí của chunk. Cách thiết kế này giúp liên kết kết quả từ `VectorStore` về kho tài liệu gốc, xây dựng citations và quản lý việc cập nhật hoặc xóa dữ liệu.

## 1. Vì sao cần nhiều định danh?

Một tài liệu nguồn có thể được chia thành hàng chục hoặc hàng nghìn chunk. Mỗi chunk có vector riêng, có thể được truy xuất độc lập và được dùng làm bằng chứng cho một hoặc nhiều câu trả lời. Vì vậy, định danh tài liệu và định danh chunk cần thể hiện hai cấp độ khác nhau.

- **`sourceId`** định danh một tài liệu logic trong hệ thống nguồn. Giá trị này ổn định qua các lần cập nhật nội dung của cùng tài liệu.
- **`sourceVersion`** xác định một phiên bản cụ thể của tài liệu, chẳng hạn version từ hệ thống quản lý tài liệu, ETag hoặc checksum của nội dung chuẩn hóa.
- **`chunkId`** định danh một đoạn cụ thể thuộc một tài liệu và phiên bản. Đây là khóa để cập nhật, xóa, truy vết và đối chiếu kết quả truy xuất.
- **`vectorRecordId`** là định danh bản ghi do vector store quản lý. Trong thiết kế đơn giản, nó có thể trùng với `chunkId`; nếu vector store tự sinh ID hoặc cần nhiều bản ghi cho một chunk, nên lưu quan hệ giữa hai giá trị.

Không nên dùng cùng một ID cho mọi cấp độ. Nếu dùng `sourceId` làm ID cho tất cả chunk, các đoạn trong cùng tài liệu có thể ghi đè nhau. Nếu dùng số thứ tự chunk làm ID toàn cục, nhiều tài liệu đều có chunk số 0, số 1 và gây va chạm.

Ví dụ, tài liệu quy trình `POL-ACCESS` có ba phiên bản. `sourceId` luôn là `POL-ACCESS`; mỗi phiên bản có `sourceVersion` riêng; mỗi chunk trong từng phiên bản có `chunkId` riêng.

| Cấp độ | Ví dụ | Vòng đời |
|---|---|---|
| Tài liệu logic | `POL-ACCESS` | Ổn định khi tài liệu được đổi tên hoặc cập nhật nội dung |
| Phiên bản nguồn | `v3` hoặc `sha256:...` | Thay đổi khi nội dung nguồn thay đổi |
| Chunk | `chk_8f...` | Thuộc một phiên bản và một nội dung đoạn cụ thể |
| Bản ghi vector | `vec_...` | Theo quy tắc định danh của vector store |

## 2. Thiết kế sourceId ổn định

`sourceId` nên xuất phát từ định danh ổn định của hệ thống sở hữu tài liệu. Nếu tài liệu nằm trong hệ thống quản lý nội dung, có thể dùng document key hoặc ID bất biến do hệ thống đó cấp. Nếu dữ liệu đến từ nhiều nguồn, nên có bảng ánh xạ để tránh hai hệ thống cùng phát ra một ID.

Ví dụ:

| Nguồn | `sourceId` gợi ý |
|---|---|
| Hệ thống quản lý chính sách | `policy:POL-ACCESS` |
| Kho tài liệu kỹ thuật | `kb:article-10482` |
| Hồ sơ khách hàng | `crm:customer-doc-7781` |
| Tài liệu lấy từ một URL công khai | ID nội bộ được đăng ký cho URL đó |

URL không phải lúc nào cũng là định danh tốt. URL có thể đổi do di chuyển, chuẩn hóa đường dẫn, ký tự query hoặc redirect. Nếu dùng URL làm khóa trực tiếp, cùng một tài liệu có thể bị xem như hai nguồn sau khi đổi địa chỉ. Hãy giữ ID nội bộ ổn định và lưu URL hiện tại trong metadata nguồn.

Không nên tạo `sourceId` bằng checksum toàn bộ nội dung nếu muốn giữ định danh tài liệu qua các lần sửa đổi. Khi nội dung thay đổi, checksum phải đổi; điều đó phù hợp với `sourceVersion`, còn `sourceId` nên giữ nguyên để thể hiện đây vẫn là cùng một tài liệu logic.

Nếu nguồn không có ID ổn định, có thể tạo ID khi đăng ký tài liệu lần đầu và lưu ánh xạ giữa ID nội bộ với thông tin nhận diện nguồn. Không nên tạo lại ID ngẫu nhiên ở mỗi lần đồng bộ, vì khi đó ứng dụng không thể nhận ra tài liệu cũ để cập nhật hoặc xóa đúng các chunk liên quan.

## 3. Thiết kế sourceVersion và chunkId

### 3.1. Phiên bản nguồn

Một `sourceId` có thể có nhiều phiên bản. `sourceVersion` giúp phân biệt các snapshot và tránh trả lời bằng nội dung cũ sau khi tài liệu đã được cập nhật. Có thể dùng:

- Version number hoặc revision ID từ hệ thống nguồn.
- ETag hoặc mã revision được cung cấp bởi API.
- SHA-256 của nội dung đã chuẩn hóa, khi nguồn không có version rõ ràng.

Nên xác định rõ checksum được tính trên dữ liệu nào. Nếu tính trước khi chuẩn hóa, chỉ một thay đổi định dạng có thể tạo version mới dù nội dung logic không đổi. Nếu tính sau khi chuẩn hóa, cần ghi nhận phiên bản bộ trích xuất/chuẩn hóa để giải thích sự khác nhau khi pipeline thay đổi.

### 3.2. Định danh chunk

`chunkId` phải duy nhất trong phạm vi chỉ mục và ổn định khi cùng một phiên bản được xử lý lặp lại. Một cách tạo ID xác định (deterministic) là băm tổ hợp `sourceId`, `sourceVersion`, phiên bản thuật toán chunking, vị trí chunk và checksum nội dung:

```text
chunkId = SHA256(
    sourceId + sourceVersion + chunkerVersion + ordinal + contentHash
)
```

Đưa `sourceVersion` vào khóa giúp chunk thuộc hai phiên bản khác nhau không bị nhầm là cùng một bản ghi. Đưa `chunkerVersion` vào khóa giúp phân biệt kết quả khi thay đổi quy tắc chia đoạn. `ordinal` giúp phân biệt những đoạn trùng nội dung nhưng xuất hiện ở hai vị trí khác nhau; `contentHash` giúp nhận biết nội dung đã thay đổi.

Chỉ dùng `sourceId + ordinal` có thể không đủ. Khi chèn một đoạn ở đầu tài liệu, toàn bộ số thứ tự phía sau có thể thay đổi. Nếu cần giữ ID ổn định xuyên qua các lần tái chia chunk, phải có chiến lược đối sánh nội dung/vị trí phức tạp hơn. Trong nhiều ứng dụng RAG, cách đơn giản và an toàn là tạo một tập chunk mới theo `sourceVersion` mới, rồi chuyển phiên bản chỉ mục đang hoạt động sau khi nạp thành công.

Ví dụ hàm băm trong Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String value) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(value.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }
}

static String createChunkId(
    String sourceId,
    String sourceVersion,
    String chunkerVersion,
    int ordinal,
    String contentHash
) {
    String identity = String.join("\n",
        sourceId,
        sourceVersion,
        chunkerVersion,
        Integer.toString(ordinal),
        contentHash
    );
    return "chk_" + sha256(identity);
}
```

Hàm trên minh họa cách tạo ID xác định, không phải API của Spring AI. Nếu ID được dùng trong hệ thống khác, cần chuẩn hóa cách mã hóa từng trường để tránh nhập nhằng khi nối chuỗi. Không đưa nội dung nhạy cảm trực tiếp vào ID; chỉ dùng checksum và các định danh không bí mật.

## 4. Metadata để liên kết chunk về tài liệu gốc

Mỗi chunk cần có đủ thông tin để ứng dụng trả lời ba câu hỏi: chunk thuộc tài liệu nào, thuộc phiên bản nào và nằm ở đâu trong tài liệu đó. Một schema metadata gợi ý:

| Metadata | Kiểu dữ liệu gợi ý | Mục đích |
|---|---|---|
| `sourceId` | string | Định danh tài liệu logic |
| `sourceVersion` | string | Phiên bản nguồn đã được lập chỉ mục |
| `chunkId` | string | Định danh đoạn nội dung |
| `chunkIndex` | integer | Vị trí tương đối trong phiên bản |
| `chunkerVersion` | string | Phiên bản quy tắc chia đoạn |
| `sourceUri` | string | Địa chỉ hoặc khóa tra cứu tài liệu nguồn |
| `title` | string | Tiêu đề tài liệu |
| `sectionPath` | string | Đường dẫn tiêu đề, ví dụ `4.2/Access policy` |
| `pageNumber` | integer | Số trang nếu nguồn có phân trang |
| `startOffset`, `endOffset` | integer | Khoảng ký tự trong văn bản chuẩn hóa |
| `contentHash` | string | Checksum nội dung chunk |
| `tenantId`, `accessScope` | string | Thuộc tính dùng để lọc quyền truy cập |
| `ingestedAt` | timestamp hoặc string | Thời điểm lập chỉ mục |

Không phải loại tài liệu nào cũng có số trang. Với HTML, có thể dùng heading anchor hoặc DOM identifier; với bản ghi cơ sở dữ liệu, dùng khóa bản ghi và trường; với mã nguồn, dùng đường dẫn file cùng số dòng. `startOffset` và `endOffset` chỉ có ý nghĩa khi được tính trên cùng một biểu diễn văn bản chuẩn hóa; nếu thay extractor hoặc chuẩn hóa, cần ghi phiên bản xử lý.

Nên dùng metadata scalar đơn giản, có kiểu nhất quán và tương thích với vector store. Một số store giới hạn kiểu hoặc độ dài metadata và chỉ hỗ trợ lọc trên một tập trường nhất định. Hãy kiểm tra khả năng lọc thực tế của adapter trước khi quyết định schema. Nội dung tài liệu dài nên được lưu trong trường text hoặc kho nội dung riêng; metadata nên tập trung vào định danh, vị trí và thuộc tính lọc.

## 5. Biểu diễn trong Spring AI Document

Spring AI `Document` chứa nội dung văn bản, ID và metadata. Có thể ánh xạ `chunkId` vào `Document.id`, còn `sourceId`, `sourceVersion`, vị trí và các thuộc tính truy xuất được lưu trong metadata.

Ví dụ mô hình dữ liệu phía ứng dụng:

```java
public record SourceRef(
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String title
) {}

public record ChunkRef(
    String chunkId,
    String sourceId,
    String sourceVersion,
    int chunkIndex,
    String chunkerVersion,
    String sectionPath,
    Integer pageNumber,
    Integer startOffset,
    Integer endOffset,
    String contentHash
) {}
```

Khi tạo `Document`, ứng dụng đưa `chunkId` làm ID và gắn metadata tương ứng:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", source.sourceId());
metadata.put("sourceVersion", source.sourceVersion());
metadata.put("sourceUri", source.sourceUri());
metadata.put("title", source.title());
metadata.put("chunkId", chunk.chunkId());
metadata.put("chunkIndex", chunk.chunkIndex());
metadata.put("chunkerVersion", chunk.chunkerVersion());
metadata.put("sectionPath", chunk.sectionPath());
metadata.put("contentHash", chunk.contentHash());

if (chunk.pageNumber() != null) {
    metadata.put("pageNumber", chunk.pageNumber());
}
if (chunk.startOffset() != null) {
    metadata.put("startOffset", chunk.startOffset());
}
if (chunk.endOffset() != null) {
    metadata.put("endOffset", chunk.endOffset());
}

Document document = Document.builder()
    .id(chunk.chunkId())
    .text(chunkText)
    .metadata(metadata)
    .build();
```

Đoạn mã dùng builder API của `Document` trong dòng Spring AI hiện đại. Nếu phiên bản dự án có constructor hoặc builder khác, điều chỉnh theo Javadoc của đúng phiên bản. Điều quan trọng về mặt mô hình là ID của bản ghi phải truy xuất được và metadata phải mang đủ khóa nguồn cùng locator.

Sau khi tạo danh sách `Document`, ứng dụng có thể gửi chúng tới `VectorStore` để lập chỉ mục. Nếu vector store tự sinh ID hoặc adapter không bảo toàn ID đầu vào theo cách mong đợi, hãy lưu `vectorRecordId` trả về cùng quan hệ với `chunkId`. Cần kiểm tra hành vi add, update và delete của adapter thay vì giả định mọi vector store quản lý ID giống nhau.

## 6. Liên kết ngược từ kết quả truy xuất

Khi truy xuất, `VectorStore` trả về các `Document` liên quan. Ứng dụng đọc metadata của mỗi document để xác định nguồn và vị trí, sau đó dựng một đối tượng bằng chứng (evidence) dùng chung cho prompt, citations và log kỹ thuật.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Đăng ký sourceId và sourceVersion]
    B --> C[Trích xuất và chia chunk]
    C --> D[Gắn chunkId và locator]
    D --> E[Spring AI Document]
    E --> F[(VectorStore)]
    G[Câu hỏi] --> H[Truy xuất]
    F --> H
    H --> I[Document và metadata]
    I --> J[Evidence map]
    J --> K[Prompt có mã nguồn]
    K --> L[LLM]
    L --> M[Kiểm tra citations]
    M --> N[Phản hồi có liên kết nguồn]
```

Một evidence map có thể chứa:

```java
public record CitationTarget(
    String citationId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    String title,
    String sectionPath,
    Integer pageNumber,
    String sourceUri
) {}
```

Trong lúc tạo prompt, ứng dụng gán mã tạm như `[S1]`, `[S2]` cho các đoạn được chọn. Mã này chỉ có ý nghĩa trong một câu trả lời cụ thể; nó không thay thế `sourceId` hay `chunkId` bền vững. Server giữ ánh xạ từ mã tạm tới `CitationTarget` để khi mô hình trả về `[S1]`, ứng dụng có thể xác minh mã đó thuộc tập bằng chứng đã cung cấp.

Ví dụ xử lý kết quả truy xuất ở mức khái niệm:

```java
List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);

Map<String, CitationTarget> citationMap = new LinkedHashMap<>();
StringBuilder context = new StringBuilder();

for (int i = 0; i < matches.size(); i++) {
    Document document = matches.get(i);
    Map<String, Object> metadata = document.getMetadata();
    String citationId = "S" + (i + 1);

    CitationTarget target = new CitationTarget(
        citationId,
        String.valueOf(metadata.get("sourceId")),
        String.valueOf(metadata.get("sourceVersion")),
        document.getId(),
        String.valueOf(metadata.get("title")),
        String.valueOf(metadata.get("sectionPath")),
        (Integer) metadata.get("pageNumber"),
        String.valueOf(metadata.get("sourceUri"))
    );
    citationMap.put(citationId, target);

    context.append("[S").append(i + 1).append("] ")
        .append(target.title()).append(" — ")
        .append(target.sectionPath()).append("\n")
        .append(document.getText()).append("\n\n");
}
```

Đây là minh họa cách tạo ánh xạ, cần bổ sung kiểm tra null và kiểu dữ liệu metadata trong mã production. Không nên dùng `String.valueOf(null)` như giá trị hợp lệ cho ID; nếu thiếu `sourceId`, `sourceVersion` hoặc `chunkId`, hãy đánh dấu kết quả không đủ điều kiện dẫn nguồn và ghi nhận lỗi dữ liệu.

Sau khi LLM sinh câu trả lời, ứng dụng chỉ chấp nhận những citation ID có trong `citationMap`. Ứng dụng tự dựng URL hoặc liên kết nội bộ từ `sourceId` và locator đã xác minh. Không để mô hình tự tạo đường dẫn hoặc quyền truy cập. Khi người dùng bấm mở nguồn, endpoint phải xác thực lại danh tính và kiểm tra quyền đọc tài liệu tại thời điểm mở.

## 7. Thiết kế locator theo loại tài liệu

`sourceId` cho biết tài liệu nào; locator cho biết phần nào trong tài liệu. Cần chọn locator phù hợp với định dạng nguồn:

| Loại nguồn | Locator nên lưu | Ví dụ hiển thị |
|---|---|---|
| PDF | Số trang, tiêu đề mục, offset nếu có | Trang 12, mục 3.1 |
| DOCX | Heading path, số trang nếu xác định ổn định, đoạn hoặc bookmark | Chương 2 / Quy trình phê duyệt |
| HTML | Canonical URL, fragment/anchor, heading path | `/policy/access#approval` |
| Markdown | Đường dẫn file, heading slug, offset | `guide.md#token-expiry` |
| Mã nguồn | Repository, commit, file path, start/end line | `src/AuthService.java:40-58` |
| Cơ sở dữ liệu | Tên nguồn logic, primary key, tên trường | `orders / order-812 / status` |
| Email hoặc ticket | ID bản ghi, message ID, phần nội dung | `ticket-1042 / comment-3` |

Với tài liệu phân trang, số trang hiển thị có thể khác chỉ số trang vật lý trong PDF. Nên xác định rõ quy ước, ví dụ trang hiển thị bắt đầu từ 1. Với HTML hoặc Markdown, anchor có thể thay đổi khi tiêu đề được sửa; cần có fallback như heading path hoặc offset trong snapshot.

Offset phải tham chiếu tới văn bản chuẩn hóa có version. Nếu một extractor mới loại bỏ header hoặc chuẩn hóa Unicode khác đi, offset cũ có thể trỏ sai vị trí. Khi cần mở chính xác bằng chứng, có thể lưu snapshot văn bản đã trích xuất hoặc một bản tham chiếu bất biến cùng phiên bản tài liệu.

## 8. Quản lý cập nhật, xóa và tính lặp an toàn

Định danh tốt giúp quy trình nạp dữ liệu có thể chạy lặp lại và cập nhật đúng phạm vi. Một quy trình thay thế phiên bản có thể gồm:

1. Nhận sự kiện tài liệu thay đổi và xác định `sourceId` ổn định.
2. Đọc phiên bản mới, chuẩn hóa và tính `sourceVersion`.
3. Chia chunk theo `chunkerVersion`, tạo `chunkId` xác định và metadata locator.
4. Tạo embedding và ghi các chunk mới vào một vùng/version chưa được công bố.
5. Xác minh số chunk, metadata và trạng thái ghi thành công.
6. Chuyển con trỏ phiên bản đang hoạt động sang phiên bản mới.
7. Xóa hoặc đánh dấu hết hiệu lực các chunk của phiên bản cũ theo chính sách lưu giữ.
8. Vô hiệu hóa cache và chỉ mục phụ có liên quan.

Nếu vector store không hỗ trợ transaction xuyên suốt, có thể dùng trạng thái như `PENDING`, `ACTIVE`, `RETIRED` trong metadata hoặc bảng quản lý riêng. Truy vấn chỉ lấy phiên bản `ACTIVE`. Nhờ đó, người dùng không nhìn thấy tập chunk mới chưa nạp đủ hoặc đồng thời nhận nội dung của hai phiên bản không tương thích.

Khi xử lý sự kiện lặp, cùng một source version và cùng một cấu hình chunking phải tạo ra cùng các chunk ID. Thao tác ghi nên là upsert hoặc có bước kiểm tra tồn tại để tránh nhân bản. Khi thay đổi thuật toán chunking, tăng `chunkerVersion` để pipeline nhận biết cần lập chỉ mục lại.

Yêu cầu xóa tài liệu cần xử lý theo `sourceId` và các phiên bản liên quan. Chỉ xóa file nguồn chưa đủ nếu vector, cache, bản sao trích xuất hoặc chỉ mục tìm kiếm vẫn còn. Nếu có yêu cầu giữ bằng chứng kiểm toán, cần áp dụng chính sách lưu giữ và ẩn danh phù hợp, đồng thời bảo đảm nội dung không còn được truy xuất cho người dùng thông thường.

## 9. Phân quyền và an toàn khi tạo liên kết nguồn

Metadata hỗ trợ truy xuất không phải là cơ chế cấp quyền. `tenantId`, `accessScope` hoặc `classification` phải được xác định từ nguồn đáng tin cậy và áp dụng ở tầng truy vấn phía máy chủ. Không nhận `tenantId` từ request rồi dùng trực tiếp làm filter nếu chưa xác minh nó thuộc danh tính đã đăng nhập.

Một số nguyên tắc quan trọng:

- Áp dụng bộ lọc quyền trong truy vấn vector store hoặc tại lớp truy xuất đáng tin cậy trước khi nội dung được đưa vào prompt.
- Kiểm tra quyền lại khi người dùng mở citation, vì quyền có thể thay đổi sau lúc câu trả lời được tạo.
- Dùng source URI nội bộ hoặc mã nguồn opaque nếu URL trực tiếp có thể tiết lộ đường dẫn, bucket, tên khách hàng hoặc cấu trúc hạ tầng.
- Không đưa token truy cập, thông tin đăng nhập hoặc dữ liệu nhạy cảm vào `sourceId`, `chunkId` hay metadata không được bảo vệ.
- Không ghi toàn bộ metadata và nội dung chunk vào log mặc định; giới hạn quyền xem trace và thời gian lưu.
- Xem nội dung nguồn là dữ liệu không đáng tin cậy, kể cả khi nó được trích dẫn trong câu trả lời.

Nếu ứng dụng cache citation map hoặc câu trả lời, khóa cache cần gắn với phạm vi quyền, phiên bản nguồn và phiên bản chính sách. Không phục vụ lại kết quả của một người dùng cho người khác khi quyền truy cập khác nhau.

## 10. Kiểm thử khả năng truy ngược nguồn

Kiểm thử RAG cần xác minh cả chất lượng truy xuất và khả năng mở lại bằng chứng. Có thể tạo một bộ tài liệu nhỏ với ID và locator biết trước, sau đó kiểm tra các trường hợp:

| Tình huống | Kết quả mong đợi |
|---|---|
| Nạp cùng một phiên bản hai lần | Không tạo chunk trùng ngoài dự kiến; ID xác định không đổi |
| Cập nhật tài liệu | `sourceId` giữ nguyên, `sourceVersion` đổi và chunk thuộc phiên bản mới |
| Chèn nội dung ở đầu tài liệu | Locator mới trỏ đúng nội dung; phiên bản/chunk cũ không bị nhầm |
| Truy xuất một chunk | Có thể tìm được `sourceId`, version và locator từ metadata |
| Mô hình trả citation ID không tồn tại | Citation bị từ chối hoặc loại bỏ; không tạo liên kết suy đoán |
| Người dùng mất quyền sau khi câu trả lời được tạo | Endpoint mở nguồn từ chối truy cập theo quyền hiện tại |
| Xóa tài liệu | Chunk, cache và chỉ mục liên quan không còn được truy xuất |
| Vector store tự sinh record ID | Có ánh xạ từ record ID về `chunkId` và `sourceId` |

Các chỉ số vận hành hữu ích gồm tỷ lệ chunk thiếu metadata nguồn, tỷ lệ citation ID hợp lệ, tỷ lệ mở nguồn thành công, tỷ lệ nguồn thực sự hỗ trợ nhận định, độ trễ truy xuất và thời gian từ lúc nguồn cập nhật tới khi phiên bản mới được công bố.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng URL làm `sourceId` duy nhất | Đổi URL tạo tài liệu logic mới và để sót chunk cũ | Dùng ID nội bộ ổn định, lưu URL như thuộc tính nguồn |
| Dùng `chunkIndex` làm ID toàn cục | Va chạm giữa các tài liệu hoặc phiên bản | Tạo `chunkId` từ định danh nguồn, version và nội dung/vị trí |
| Chỉ lưu `sourceId`, không lưu version | Citation có thể trỏ tới nội dung hiện tại khác với bằng chứng đã truy xuất | Lưu `sourceVersion` cùng chunk và citation |
| Chỉ lưu tiêu đề, không lưu locator | Người đọc khó tìm đoạn bằng chứng trong tài liệu dài | Lưu page, heading, offset, line hoặc anchor phù hợp |
| Để LLM tự tạo URL | Liên kết sai hoặc trỏ tới tài nguyên không được phép | Server dựng liên kết từ citation map đã xác minh |
| Thay chunking nhưng giữ ID cũ | Upsert có thể ghi nhầm hoặc bỏ sót chunk | Version hóa chunker và tái lập chỉ mục có kiểm soát |
| Xóa tài liệu gốc nhưng giữ vector/cache | Nội dung đã thu hồi vẫn có thể xuất hiện trong câu trả lời | Xóa hoặc vô hiệu hóa mọi bản sao và chỉ mục liên quan |

## 12. Quy trình triển khai đề xuất

Khi xây dựng mô hình tài liệu cho ứng dụng RAG bằng Spring AI, hãy thực hiện theo trình tự sau:

1. Xác định hệ thống sở hữu từng nguồn và chọn `sourceId` ổn định.
2. Quy định cách tạo `sourceVersion` và lưu dấu vết phiên bản extractor/chunker.
3. Chọn schema `chunkId` xác định, bảo đảm không va chạm giữa nguồn và phiên bản.
4. Thiết kế metadata chứa định danh, locator, checksum, phiên bản và thuộc tính lọc quyền.
5. Ánh xạ `chunkId` vào `Document.id` và kiểm tra adapter `VectorStore` bảo toàn hoặc trả về ID như thế nào.
6. Tạo evidence map phía máy chủ để ánh xạ citation tạm thời về nguồn và vị trí.
7. Xây dựng endpoint mở citation có xác thực và kiểm tra quyền hiện tại.
8. Kiểm thử cập nhật, xóa, nạp lặp, citation không hợp lệ và truy cập chéo tenant.
9. Theo dõi metadata thiếu, citation sai, nguồn lỗi thời và độ trễ cập nhật chỉ mục.

Một mô hình định danh tốt nối được ba cấp độ: tài liệu logic, phiên bản nguồn và đoạn nội dung. Khi mỗi chunk mang đủ metadata định vị, Spring AI có thể trả kết quả truy xuất mà ứng dụng chuyển thành bằng chứng có thể kiểm tra. Liên kết ngược này làm cho câu trả lời RAG dễ giải thích, hỗ trợ kiểm toán và an toàn hơn khi tài liệu thay đổi hoặc quyền truy cập được cập nhật.
