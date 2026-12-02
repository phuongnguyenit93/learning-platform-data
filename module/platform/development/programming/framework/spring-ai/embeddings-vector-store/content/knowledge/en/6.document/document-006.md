# Bảo toàn liên kết từ đoạn truy xuất về tài liệu nguồn

Trong ứng dụng tìm kiếm ngữ nghĩa, vector store thường trả về các `Document` đã được chia nhỏ để embedding và truy xuất. Người dùng cần biết mỗi đoạn đến từ tài liệu nào, phiên bản nào, trang hoặc mục nào, và có thể mở đúng nguồn để kiểm chứng nội dung. Nếu chỉ lưu văn bản chunk mà không giữ quan hệ với tài liệu gốc, kết quả tìm kiếm sẽ khó trích dẫn, khó kiểm tra và khó cập nhật khi nguồn thay đổi.

Với Spring AI, `Document` chứa nội dung, ID và metadata. Khi nạp dữ liệu, hãy gắn một định danh nguồn ổn định và thông tin vị trí vào metadata của từng chunk. Khi tìm kiếm bằng `VectorStore.similaritySearch(...)`, các metadata này được trả lại cùng `Document`, giúp ứng dụng xây dựng liên kết đến tài liệu gốc.

## 1. Vì sao cần giữ liên kết nguồn?

Giả sử một file hướng dẫn có 40 trang được chia thành nhiều chunk. Người dùng hỏi “Làm thế nào để xoay vòng khóa API?” và vector store tìm thấy một đoạn ở trang 17. Ứng dụng cần hiển thị đoạn trích cùng tiêu đề tài liệu và liên kết mở đúng trang 17. Nếu chỉ giữ nội dung chunk, ứng dụng không thể xác định đáng tin cậy trang hoặc nguồn ban đầu.

Liên kết từ chunk về nguồn hỗ trợ nhiều chức năng:

- **Trích dẫn có thể kiểm chứng:** người đọc mở tài liệu gốc để xác nhận đoạn trả lời.
- **Hiển thị ngữ cảnh:** cung cấp tiêu đề, trang, chương, mục hoặc vị trí của đoạn trích.
- **Quản lý phiên bản:** xác định chunk thuộc phiên bản tài liệu nào khi nội dung nguồn thay đổi.
- **Cập nhật và xóa:** tìm tất cả chunk thuộc một nguồn để thay thế hoặc thu hồi.
- **Phân quyền:** kiểm tra người dùng có quyền đọc tài liệu nguồn trước khi tạo liên kết hoặc hiển thị nội dung.

Liên kết nguồn là một phần của mô hình dữ liệu ingestion. Không nên đợi đến lúc truy vấn mới tìm cách suy đoán tài liệu gốc từ nội dung chunk.

## 2. Mô hình quan hệ giữa nguồn, trang và chunk

Một cách tổ chức phổ biến là quản lý ba cấp:

1. **Source:** tài liệu gốc, có ID ổn định, tên, vị trí lưu trữ, phiên bản và quyền truy cập.
2. **Page hoặc Section:** vị trí bên trong nguồn, chẳng hạn số trang PDF, tiêu đề mục hoặc đường dẫn heading.
3. **Chunk:** đoạn văn bản nhỏ được embedding và lưu trong vector store. Mỗi chunk tham chiếu đến source và vị trí tương ứng.

```mermaid
flowchart TD
    S[Source: handbook.pdf<br/>sourceId=handbook-01<br/>version=3] --> P1[Page 16]
    S --> P2[Page 17]
    S --> P3[Page 18]
    P1 --> C11[Chunk 0]
    P1 --> C12[Chunk 1]
    P2 --> C21[Chunk 0]
    P2 --> C22[Chunk 1]
    P3 --> C31[Chunk 0]
    C21 --> R[VectorStore search result]
    R --> L[Source link: handbook.pdf#page=17]
```

Quan hệ có thể được biểu diễn bằng metadata của `Document`:

| Metadata | Ví dụ | Mục đích |
|---|---|---|
| `sourceId` | `handbook-01` | Định danh tài liệu gốc trong hệ thống |
| `sourceVersion` | `3` | Phiên bản nguồn đã tạo ra chunk |
| `sourceTitle` | `Engineering Handbook` | Tiêu đề hiển thị |
| `pageNumber` | `17` | Trang chứa nội dung chunk |
| `section` | `API Key Rotation` | Mục hoặc heading của nội dung |
| `chunkIndex` | `1` | Vị trí chunk trong trang hoặc section |
| `chunkCount` | `4` | Tổng số chunk thuộc phạm vi chia tương ứng |
| `chunkingVersion` | `token-800-v1` | Quy tắc chia đoạn đã dùng |
| `tenantId` | `tenant-a` | Phạm vi dữ liệu cần áp dụng khi truy xuất |

Tên trường metadata là quy ước của ứng dụng. Reader hoặc vector store có thể có metadata mặc định riêng; hãy chuẩn hóa chúng thành một bộ khóa nhất quán trước khi lưu.

## 3. Phân biệt ID của chunk và ID của tài liệu nguồn

`Document.getId()` định danh một `Document` được lưu hoặc trả về trong pipeline. Khi đã chia tài liệu thành nhiều đoạn, mỗi chunk cần một ID riêng để vector store phân biệt các bản ghi. `sourceId` là metadata do ứng dụng quản lý, dùng để liên kết nhiều chunk về cùng tài liệu gốc.

Ví dụ:

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| `Document.id` | `chunk-7f...` | ID duy nhất của một chunk |
| `metadata.sourceId` | `handbook-01` | ID của tài liệu nguồn |
| `metadata.sourceVersion` | `3` | Phiên bản tài liệu nguồn |
| `metadata.pageNumber` | `17` | Trang của chunk |
| `metadata.chunkIndex` | `1` | Thứ tự chunk trong trang |

Không dùng chung một ID cho tất cả chunk của một tài liệu. Ngược lại, cũng không dùng ID chunk làm ID tài liệu nguồn vì một nguồn có thể có hàng trăm chunk. Quan hệ này cho phép truy vấn nhiều chunk nhưng vẫn gom chúng về đúng nguồn.

## 4. Gắn metadata nguồn ngay khi tạo Document

Khi đọc một trang hoặc một section, hãy tạo `Document` có metadata mô tả nguồn và vị trí. Ví dụ sau minh họa một trang đã được trích xuất từ PDF:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document pageDocument = new Document(
    "Quản trị viên cần luân chuyển API key định kỳ và thu hồi khóa cũ sau khi xác nhận khóa mới hoạt động.",
    Map.of(
        "sourceId", "handbook-01",
        "sourceVersion", "3",
        "sourceTitle", "Engineering Handbook",
        "pageNumber", 17,
        "section", "API Key Rotation",
        "tenantId", "tenant-a"
    )
);
```

Nếu reader tạo `Document` từ PDF, metadata có thể đã chứa số trang hoặc tên file. Không giả định mọi reader dùng cùng tên khóa, cùng kiểu dữ liệu hoặc cùng cách đánh số trang. Hãy kiểm tra metadata reader trả về rồi ánh xạ về quy ước nội bộ, chẳng hạn thống nhất `pageNumber` là số nguyên bắt đầu từ 1.

Đối với nguồn không có số trang như HTML hoặc bản ghi cơ sở dữ liệu, dùng thông tin vị trí phù hợp: URL chuẩn, heading, JSON path, record key hoặc ID của mục nội dung. Mục tiêu là mở được đúng nội dung gốc, không phải ép mọi nguồn vào mô hình trang PDF.

## 5. Giữ metadata khi chia chunk

Khi chia một tài liệu thành nhiều chunk, từng chunk phải giữ lại metadata nguồn. Có thể bổ sung thêm `chunkIndex`, `chunkCount` và phiên bản quy tắc chia đoạn. Ví dụ sau dùng `TokenTextSplitter`, sau đó tạo lại `Document` cho từng chunk với metadata được sao chép tường minh:

```java
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class SourceAwareChunker {

    private final TokenTextSplitter splitter = new TokenTextSplitter();

    public List<Document> splitPage(Document pageDocument) {
        List<Document> splitDocuments = splitter.apply(List.of(pageDocument));
        int chunkCount = splitDocuments.size();

        return IntStream.range(0, chunkCount)
            .mapToObj(index -> {
                Map<String, Object> metadata = new HashMap<>(
                    pageDocument.getMetadata()
                );
                metadata.put("chunkIndex", index);
                metadata.put("chunkCount", chunkCount);
                metadata.put("chunkingVersion", "token-default-v1");

                String identity = metadata.get("sourceId") + ":"
                    + metadata.get("sourceVersion") + ":"
                    + metadata.get("pageNumber") + ":"
                    + metadata.get("chunkingVersion") + ":" + index;
                String chunkId = UUID.nameUUIDFromBytes(
                    identity.getBytes(StandardCharsets.UTF_8)
                ).toString();

                return new Document(
                    chunkId,
                    splitDocuments.get(index).getText(),
                    metadata
                );
            })
            .toList();
    }
}
```

Đoạn code minh họa một trang được chia riêng, vì vậy mọi chunk sinh ra từ trang đó kế thừa `pageNumber` chính xác. Với tài liệu gồm nhiều trang, hãy tạo `pageDocument` cho từng trang rồi gọi `splitPage` cho từng trang. Nếu chia toàn bộ văn bản PDF thành một chuỗi duy nhất, không thể tự gán số trang chính xác cho chunk nếu reader hoặc splitter không cung cấp thông tin vị trí.

ID trong ví dụ được tạo ổn định từ source, version, page, quy tắc chia và index. Nếu nội dung nguồn thay đổi, tăng `sourceVersion`; nếu thay đổi quy tắc chunking, đổi `chunkingVersion`. Khi đó ID chunk mới không đè lên dữ liệu thuộc phiên bản hoặc cách chia cũ. Trong hệ thống thực tế, có thể dùng hash nội dung kết hợp các thành phần định danh thay cho UUID tên.

Không phải splitter nào cũng bảo toàn metadata tùy chỉnh theo cùng một cách. Vì vậy, hãy xác nhận metadata đầu ra hoặc sao chép từ `pageDocument` như ví dụ. Nếu cần trích dẫn chính xác theo đoạn ký tự, cần lưu thêm `startOffset` và `endOffset` do bước chia đoạn cung cấp; không tự suy ra offset từ `chunkIndex`.

## 6. Lưu chunk và truy xuất metadata cùng kết quả

Sau khi tạo chunk, thêm chúng vào vector store:

```java
List<Document> chunks = sourceAwareChunker.splitPage(pageDocument);
vectorStore.add(chunks);
```

Khi tìm kiếm, mỗi `Document` được trả về có nội dung và metadata đã lưu:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("Làm thế nào để luân chuyển API key?")
    .topK(5)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);

for (Document match : matches) {
    String sourceId = (String) match.getMetadata().get("sourceId");
    Object pageNumber = match.getMetadata().get("pageNumber");

    System.out.println("Chunk ID: " + match.getId());
    System.out.println("Source ID: " + sourceId);
    System.out.println("Page: " + pageNumber);
    System.out.println("Excerpt: " + match.getText());
}
```

Ví dụ cho thấy cách đọc metadata của kết quả. Ở ứng dụng thật, không nên chỉ in ID và trang ra log; hãy chuyển chúng thành một đối tượng trích dẫn có cấu trúc để frontend hiển thị tiêu đề, đoạn trích và liên kết mở nguồn.

## 7. Xây dựng liên kết mở đúng tài liệu và vị trí

Có hai cách phổ biến để tạo liên kết:

- **Nguồn có URL ổn định và được phép công khai:** lưu URL chuẩn trong metadata hoặc catalog, sau đó thêm fragment hoặc tham số vị trí theo khả năng của hệ thống nguồn. Với PDF viewer hỗ trợ fragment, liên kết có thể có dạng `https://docs.example.org/handbook.pdf#page=17`.
- **Nguồn nằm trong hệ thống nội bộ:** lưu `sourceId` trong metadata, sau đó dùng service/catalog để tìm vị trí lưu trữ và tạo route nội bộ. Route phải kiểm tra quyền của người dùng trước khi trả file hoặc redirect.

Với dữ liệu riêng tư, nên lưu `sourceId` và thông tin vị trí trong vector store, còn URL nội bộ, object key hoặc quyền truy cập được quản lý trong source catalog. Không lưu signed URL ngắn hạn như định danh lâu dài vì nó sẽ hết hạn. Khi trả kết quả, backend xác thực người dùng rồi mới tạo URL tải xuống hoặc liên kết có thời hạn.

Ví dụ DTO cho kết quả tìm kiếm:

```java
public record SearchCitation(
    String chunkId,
    String sourceId,
    String title,
    Integer pageNumber,
    String excerpt,
    String sourceLink
) {}
```

Service có thể chuyển kết quả vector thành citation bằng cách tra source catalog:

```java
List<SearchCitation> citations = matches.stream()
    .map(document -> {
        Map<String, Object> metadata = document.getMetadata();
        String sourceId = (String) metadata.get("sourceId");
        Number pageValue = (Number) metadata.get("pageNumber");
        Integer pageNumber = pageValue == null ? null : pageValue.intValue();

        SourceRecord source = sourceCatalog.findReadableSource(
            sourceId, currentUser
        );
        String link = sourceLinkService.createLink(source, pageNumber);

        return new SearchCitation(
            document.getId(),
            sourceId,
            source.title(),
            pageNumber,
            document.getText(),
            link
        );
    })
    .toList();
```

`SourceRecord`, `sourceCatalog` và `sourceLinkService` là các thành phần nghiệp vụ minh họa cần được triển khai trong ứng dụng. `findReadableSource` phải xác thực quyền đọc trước khi trả thông tin nguồn. Không tạo liên kết chỉ dựa trên `sourceId` do client gửi lên và không cho phép metadata tùy ý trở thành URL redirect để tránh lỗi truy cập trái phép hoặc open redirect.

Với nguồn công khai, có thể dùng `sourceUri` trong metadata nếu URL là địa chỉ chuẩn, bền vững và đã được kiểm soát. Với nguồn nội bộ hoặc nhiều tenant, tra catalog ở backend thường dễ quản lý quyền, phiên bản, URL hết hạn và thay đổi nơi lưu trữ hơn.

## 8. Hiển thị nhiều chunk cùng một tài liệu

Một truy vấn có thể trả về nhiều chunk từ cùng một tài liệu. Nếu hiển thị mỗi chunk như một kết quả độc lập, giao diện có thể lặp lại tiêu đề và liên kết nguồn. Có thể nhóm kết quả theo `sourceId`, đồng thời vẫn giữ từng chunk làm citation riêng.

Ví dụ kết quả tìm kiếm:

| Chunk | Nguồn | Trang | Nội dung |
|---|---|---:|---|
| `c-101` | `handbook-01` | 17 | Quy trình tạo API key mới |
| `c-102` | `handbook-01` | 17 | Cách kiểm tra key mới hoạt động |
| `c-203` | `security-policy-02` | 6 | Yêu cầu thu hồi key cũ |

Giao diện có thể hiển thị hai tài liệu nguồn, mỗi tài liệu có một hoặc nhiều đoạn trích. Khi gom, đừng xóa thông tin `chunkId`, trang và nội dung của từng đoạn; mô hình ngôn ngữ hoặc người đọc cần biết bằng chứng cụ thể nào hỗ trợ câu trả lời. Nếu dùng RAG, hãy truyền citation ID cùng từng đoạn vào ngữ cảnh để có thể đối chiếu câu trả lời với nguồn.

## 9. Filter và phân quyền trên nguồn

Metadata như `tenantId`, `classification`, `ownerId` hoặc `visibility` có thể được dùng để giới hạn phạm vi tìm kiếm:

```java
SearchRequest request = SearchRequest.builder()
    .query("Quy trình luân chuyển API key")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a'")
    .build();
```

Điều kiện filter phải được tạo từ ngữ cảnh đã xác thực ở phía server. Không nhận `tenantId` hoặc quyền truy cập tùy ý từ query string rồi dùng trực tiếp. Metadata filter giúp thu hẹp dữ liệu, nhưng không tự thay thế kiểm tra ACL ở source catalog hoặc tầng nghiệp vụ. Trước khi tạo link, backend vẫn phải xác nhận người dùng được đọc tài liệu nguồn và phiên bản được trích dẫn.

Nếu quyền của một tài liệu thay đổi, cần cập nhật quyền tương ứng cho tất cả chunk của nguồn đó hoặc áp dụng cơ chế kiểm tra quyền động ở tầng truy xuất. Không để chunk cũ tiếp tục hiển thị chỉ vì metadata quyền chưa được đồng bộ.

## 10. Cập nhật phiên bản và xóa chunk cũ

Khi tài liệu gốc thay đổi, các chunk cũ có thể không còn phản ánh nội dung hiện tại. Một quy trình cập nhật có kiểm soát nên:

1. Tạo phiên bản mới của nguồn và ghi trạng thái đang xử lý.
2. Đọc lại nguồn, chuẩn hóa metadata và tạo chunk mới.
3. Thêm chunk mới vào vector store với ID gắn với phiên bản mới.
4. Kiểm tra số lượng chunk và khả năng truy xuất của phiên bản mới.
5. Chuyển source catalog sang phiên bản mới được phép truy cập.
6. Xóa chunk thuộc phiên bản cũ theo ID hoặc filter được adapter hỗ trợ.

Nếu cần tính sẵn sàng cao, có thể giữ phiên bản cũ trong thời gian chuyển đổi nhưng phải bảo đảm truy vấn chỉ chọn phiên bản được công bố. Không để cả hai phiên bản cùng xuất hiện vô tình trong kết quả.

Khi xóa nguồn, cần xóa các chunk tương ứng trong vector store và xử lý bản gốc trong hệ thống lưu trữ theo chính sách dữ liệu. API xóa cụ thể và cách filter theo metadata khác nhau giữa các adapter; kiểm tra khả năng của vector store đang dùng, đồng thời lưu danh sách ID chunk ở source catalog nếu cần xóa chính xác.

## 11. Kiểm thử khả năng truy nguyên

Không chỉ kiểm tra việc tìm được nội dung phù hợp. Hãy xác nhận mỗi kết quả có thể dẫn về đúng nguồn và vị trí.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Tìm một đoạn trong PDF nhiều trang | Citation có đúng `sourceId` và số trang |
| Một trang tạo ra nhiều chunk | Mọi chunk giữ cùng source/version/page và có `chunkIndex` khác nhau |
| Hai tài liệu có nội dung giống nhau | Mỗi chunk vẫn trỏ về ID nguồn riêng |
| Tài liệu có phiên bản mới | Kết quả công bố trỏ tới phiên bản mới; chunk cũ được ẩn hoặc xóa theo quy trình |
| Người dùng không có quyền đọc nguồn | Không trả nội dung nhạy cảm hoặc liên kết tải nguồn |
| Metadata thiếu `sourceId` | Bản ghi bị phát hiện trong kiểm tra ingestion hoặc không được công bố |
| URL nguồn hết hạn hoặc thay đổi | Backend tạo link mới từ source catalog, không phụ thuộc signed URL cũ |

Nên có bước kiểm tra sau ingestion để phát hiện chunk thiếu `sourceId`, `sourceVersion` hoặc thông tin vị trí bắt buộc theo loại nguồn. Có thể lưu số lượng chunk theo nguồn và đối chiếu với số bản ghi thực tế sau khi nạp.

## 12. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Kết quả có nội dung nhưng không có link | Chunk thiếu `sourceId` hoặc catalog không có nguồn | Bổ sung metadata lúc ingestion và kiểm tra source catalog |
| Link mở sai trang | Reader đánh số trang từ 0 nhưng ứng dụng hiểu từ 1, hoặc metadata không được chuẩn hóa | Chuẩn hóa page number tại ranh giới reader và kiểm thử bằng tài liệu mẫu |
| Nhiều chunk dùng chung một ID | ID được gán theo source thay vì từng chunk | Tạo chunk ID duy nhất, đồng thời giữ `sourceId` trong metadata |
| Chunk không giữ metadata nguồn | Splitter hoặc bước biến đổi làm rơi metadata | Sao chép metadata nguồn vào từng chunk và readback trước khi add |
| Kết quả trỏ tới nội dung cũ | Chunk của phiên bản cũ chưa được thu hồi hoặc filter phiên bản thiếu | Quản lý `sourceVersion`, trạng thái công bố và xóa chunk cũ |
| Người dùng thấy nguồn không có quyền truy cập | Chỉ dựa vào metadata filter hoặc link được tạo trực tiếp | Kiểm tra ACL ở backend trước khi trả excerpt và source link |
| URL tải xuống không còn hiệu lực | Lưu signed URL hết hạn trong metadata | Lưu source ID/object key và tạo link mới sau khi xác thực |

## 13. Ghi nhớ

- Mỗi chunk có ID riêng; `sourceId` liên kết chunk về tài liệu gốc.
- Giữ phiên bản nguồn và vị trí như trang, section hoặc offset để citation có thể kiểm chứng.
- Sao chép metadata nguồn khi chia đoạn; kiểm tra metadata thực tế sau splitter và trước khi lưu.
- Tạo link từ nguồn đã được xác thực. Với dữ liệu nội bộ, ưu tiên tra source catalog bằng `sourceId`.
- Nhóm các chunk theo nguồn khi hiển thị nhưng vẫn giữ citation cho từng chunk.
- Khi cập nhật hoặc xóa tài liệu, xử lý toàn bộ chunk liên quan để tránh kết quả lỗi thời.

Khi bảo toàn được quan hệ giữa chunk và tài liệu nguồn, kết quả tìm kiếm của Spring AI có thể trở thành bằng chứng có thể truy nguyên, trích dẫn và quản lý xuyên suốt vòng đời tài liệu.
