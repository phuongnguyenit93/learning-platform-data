# Ánh xạ mã nguồn về tiêu đề, URL, trang hoặc mục

Trong ứng dụng Retrieval-Augmented Generation (RAG), câu trả lời chỉ hữu ích khi người đọc có thể kiểm tra bằng chứng đã hỗ trợ nó. Một đoạn `Document` được truy xuất thường chứa nội dung chunk và metadata, nhưng mô hình ngôn ngữ không tự biết URL chuẩn, tiêu đề hiển thị, số trang hay mục trong tài liệu gốc. Ứng dụng cần ánh xạ định danh nguồn và định danh chunk về một vị trí nguồn có thể mở được.

Thiết kế tốt tách ba việc: xác định chunk nào đã hỗ trợ câu trả lời, tra cứu thông tin nguồn có thẩm quyền và tạo liên kết tới đúng vị trí. Mã citation do ứng dụng cấp giúp mô hình tham chiếu bằng chứng; source registry hoặc catalog ánh xạ mã đó thành tiêu đề, URL, trang hoặc mục. Ứng dụng kiểm tra quyền và tính hợp lệ trước khi hiển thị liên kết.

Trong Spring AI, `Document` có `id`, `text` và `metadata`. Khi nạp tài liệu, hãy lưu các định danh và locator cần thiết vào metadata. Khi truy xuất, giữ lại metadata qua các bước rerank, join và context augmentation. Sau khi sinh câu trả lời, dùng tập `Document` thực sự được đưa vào context để dựng citations từ phía server. Không để mô hình tự tạo URL, số trang hoặc tên tài liệu.

## 1. Vì sao cần ánh xạ citation về nguồn gốc?

Một vector store có thể trả về đoạn văn như:

```text
Quản trị viên phải vô hiệu hóa quyền đăng nhập trong vòng 4 giờ làm việc
sau khi bộ phận Nhân sự xác nhận ngày nghỉ việc.
```

Đoạn text này chưa đủ để hiển thị một citation đáng tin cậy. Ứng dụng còn cần biết:

- Đoạn này thuộc tài liệu nào và tiêu đề người dùng nên nhìn thấy là gì?
- Tài liệu đang được trích dẫn thuộc phiên bản nào?
- Nguồn là PDF, trang web, tài liệu nội bộ hay một bản ghi khác?
- Đoạn nằm ở trang nào, heading nào, mục nào hoặc dòng nào?
- URL nào là URL chuẩn và người dùng hiện tại có quyền mở nó không?

Nếu chỉ hiển thị tên file, người dùng có thể không tìm được đoạn cần kiểm tra. Nếu dùng URL chung mà không có locator, họ phải tự tìm trong tài liệu dài. Nếu lấy URL từ nội dung do LLM sinh, ứng dụng có thể hiển thị một liên kết không tồn tại hoặc trỏ tới nguồn sai.

Một citation nên giúp người đọc đi từ phát biểu trong câu trả lời tới đúng bằng chứng trong tài liệu gốc. Khi không có locator chính xác, ứng dụng cần nói rõ nguồn ở cấp tài liệu hoặc mục; không được tự suy ra số trang hay anchor.

## 2. Phân biệt source ID, chunk ID và evidence ID

Ba định danh này có vòng đời và mục đích khác nhau:

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| `sourceId` | Tài liệu hoặc nguồn dữ liệu logic | Xác định nguồn gốc, ví dụ `POL-ACCESS` |
| `chunkId` | Một đoạn đã chia nhỏ trong một phiên bản nguồn | Xác định nội dung cụ thể đã được embedding/lập chỉ mục |
| `evidenceId` | Một lần truy xuất hoặc một lần trả lời | Cấp nhãn ngắn để mô hình tham chiếu bằng chứng trong request hiện tại |

Ví dụ:

```text
sourceId: POL-ACCESS
sourceVersion: 2026-04
chunkId: POL-ACCESS-2026-04-p12-c03
evidenceId: E2
```

`sourceId` ổn định qua các lần cập nhật tài liệu. `sourceVersion` phân biệt nội dung đã thay đổi. `chunkId` gắn với một phần nội dung cụ thể trong phiên bản đó. `evidenceId` như `E2` thường chỉ có ý nghĩa trong một request và được tạo lại theo tập tài liệu thực sự đưa vào prompt.

Không dùng `sourceId` thay cho `chunkId`: một tài liệu có thể có hàng trăm chunk ở nhiều trang hoặc mục. Cũng không dùng `evidenceId` làm khóa lưu trữ lâu dài: request khác có thể dùng `E2` cho một tài liệu hoàn toàn khác.

## 3. Thiết kế metadata để giữ locator ngay từ ingestion

Thông tin citation nên được ghi nhận khi parser còn biết chính xác vị trí của nội dung. Nếu chỉ giữ text sau khi trích xuất và bỏ số trang, heading hoặc offset, ứng dụng khó khôi phục locator chính xác ở bước trả lời.

Một schema metadata tham khảo:

| Key | Kiểu gợi ý | Ý nghĩa |
|---|---|---|
| `sourceId` | String | ID logic của tài liệu |
| `sourceVersion` | String | Phiên bản hoặc revision bất biến |
| `chunkId` | String | ID ổn định của chunk |
| `contentHash` | String | Hash nội dung gốc/đoạn để đối soát |
| `title` | String | Tiêu đề nguồn tại thời điểm ingest, dùng hỗ trợ hiển thị |
| `sourceType` | String | `PDF`, `HTML`, `DOCX`, `CODE`, `DATABASE`... |
| `pageNumber` | Integer | Trang hiển thị, quy ước bắt đầu từ 1 |
| `pageStart`, `pageEnd` | Integer | Phạm vi trang nếu chunk đi qua nhiều trang |
| `sectionPath` | String | Đường dẫn heading/mục, ví dụ `4 > 4.2 > Access review` |
| `sectionAnchor` | String | Anchor ổn định của heading HTML nếu có |
| `paragraphIndex` | Integer | Vị trí đoạn trong mục nếu parser cung cấp |
| `lineStart`, `lineEnd` | Integer | Phạm vi dòng cho mã nguồn hoặc log |
| `sourceUri` | String | URI chuẩn hoặc khóa tham chiếu do hệ thống quản lý |
| `tenantId` / `accessScope` | String | Phạm vi quyền truy cập |

Không phải mọi loại nguồn đều có đủ trường. Với PDF, `pageNumber` thường hữu ích. Với HTML, `sectionPath` và `sectionAnchor` có thể chính xác hơn số trang. Với code, `lineStart`/`lineEnd` và revision của repository có thể là locator phù hợp. Chỉ ghi trường mà parser hoặc nguồn có thể xác định được.

### Quy ước số trang

Nhiều thư viện PDF đánh số trang từ 0 trong API, trong khi người đọc nhìn thấy trang đầu là trang 1. Hãy chuyển đổi ở ranh giới ingestion và lưu `pageNumber` theo quy ước hiển thị một-based. Nếu cần lưu cả index kỹ thuật, đặt tên trường riêng như `pageIndexZeroBased`; không dùng chung một trường với hai quy ước.

Với PDF có trang bìa hoặc số trang in trên chân trang khác với thứ tự vật lý, cần phân biệt `pdfPageNumber` với `printedPageLabel`. Ví dụ, trang vật lý thứ 8 có thể mang số trang in “iv”. Citation nên dùng loại locator mà trình xem tài liệu có thể mở chính xác, và có thể hiển thị cả hai khi người đọc cần đối chiếu.

## 4. Tạo Document trong Spring AI với metadata citation

Spring AI `Document` có thể mang text và metadata tùy chỉnh. Ví dụ khi tạo chunk từ PDF:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "POL-ACCESS");
metadata.put("sourceVersion", "2026-04");
metadata.put("chunkId", "POL-ACCESS-2026-04-p12-c03");
metadata.put("contentHash", chunk.contentHash());
metadata.put("title", "Chính sách quản lý quyền truy cập");
metadata.put("sourceType", "PDF");
metadata.put("pageNumber", 12);
metadata.put("sectionPath", "4.2 Rà soát quyền truy cập");
metadata.put("sourceUri", "catalog://documents/POL-ACCESS/2026-04");
metadata.put("tenantId", tenantId);

Document document = Document.builder()
    .id("POL-ACCESS-2026-04-p12-c03")
    .text(chunk.text())
    .metadata(metadata)
    .build();
```

`catalog://...` trong ví dụ là định danh nội bộ để tra cứu source registry, không phải URL trình duyệt. Ứng dụng có thể lưu `sourceUri` theo một quy ước nội bộ hoặc chỉ lưu `sourceId` và `sourceVersion`, sau đó tra cứu URL chuẩn trong catalog. Không nên coi metadata `title` hoặc `sourceUri` đến từ file upload là dữ liệu có thẩm quyền để hiển thị trực tiếp.

Khi `VectorStore` lưu và trả lại `Document`, cần kiểm tra adapter có giữ các kiểu metadata như số nguyên, chuỗi và boolean theo đúng cách hay không. Một số backend chuẩn hóa kiểu hoặc hỗ trợ tập kiểu metadata hạn chế. Nếu `pageNumber` bị chuyển thành chuỗi, lớp citation resolver phải xử lý theo schema đã định hoặc ingestion phải chuẩn hóa dữ liệu trước khi ghi.

## 5. Source registry: nơi lưu thông tin nguồn có thẩm quyền

Metadata của chunk nên chứa định danh và locator. Thông tin nguồn chuẩn như tiêu đề được duyệt, URL hiển thị, loại tài liệu và chính sách truy cập nên được quản lý ở một catalog hoặc registry riêng.

Ví dụ mô hình:

```java
public record SourceDescriptor(
    String sourceId,
    String sourceVersion,
    String displayTitle,
    URI canonicalUri,
    String sourceType,
    boolean active
) {}

public interface SourceCatalog {
    Optional<SourceDescriptor> find(String sourceId, String sourceVersion);
}
```

`SourceCatalog` là abstraction do ứng dụng định nghĩa. Nó có thể đọc từ database quản lý tài liệu, content management system hoặc một bảng metadata riêng. Khi citation được tạo, catalog cung cấp tiêu đề và URI chuẩn theo đúng phiên bản, tránh phụ thuộc vào URL tự khai báo trong chunk hoặc do LLM sinh.

Với tài liệu nội bộ có quyền truy cập, `canonicalUri` có thể là route của ứng dụng như `/documents/{id}/versions/{version}`. Endpoint đó xác thực người dùng và kiểm tra quyền khi mở. Với nguồn công khai, catalog có thể lưu URL HTTPS chính thức. Không nên lưu signed URL ngắn hạn như URL chuẩn lâu dài; hãy tạo liên kết tạm thời sau khi xác thực nếu storage yêu cầu.

## 6. Ánh xạ locator theo từng loại nguồn

Không có một cách tạo URL vị trí phù hợp cho mọi định dạng. Hãy lưu locator theo ngữ nghĩa của nguồn và dùng một `CitationLinkFactory` để tạo liên kết.

| Loại nguồn | Locator nên lưu | Cách hiển thị hoặc mở |
|---|---|---|
| PDF | Trang vật lý, trang in, section nếu parser xác định | Mở PDF tại trang tương ứng hoặc hiển thị “trang 12” |
| HTML/web | URL chuẩn, heading path, fragment/anchor | URL kèm `#section-anchor` nếu anchor ổn định |
| DOCX | Heading path, bookmark hoặc paragraph index nếu có | Mở tài liệu và hiển thị mục; không tự tạo anchor nếu viewer không hỗ trợ |
| Mã nguồn | Repository, revision/commit, file path, line range | Link tới đúng commit và dòng trong repository viewer |
| Database | Entity/table và record key được phép hiển thị | Route tra cứu bản ghi hoặc mã record, theo quyền truy cập |
| Email/ticket | Message ID/ticket ID, subject và timestamp | Mở trang chi tiết qua ứng dụng có xác thực |

### 6.1. PDF: liên kết tới trang

Với PDF viewer hỗ trợ fragment `#page=`, có thể tạo URL dạng:

```text
https://docs.example.org/policies/access-control.pdf#page=12
```

Đây là quy ước được một số trình xem PDF phổ biến hỗ trợ, không phải bảo đảm của mọi viewer. Nếu hệ thống có viewer riêng, hãy dùng route/parameter mà viewer đó công bố. Không cộng hoặc trừ một trang ở thời điểm hiển thị nếu ingestion đã chuẩn hóa `pageNumber` một-based.

### 6.2. HTML: liên kết tới heading

Nếu trang có anchor ổn định, link có thể có dạng:

```text
https://docs.example.org/security/access-control#access-review
```

Không tạo fragment từ `sectionPath` bằng cách tự slug hóa nếu HTML nguồn không dùng quy tắc đó. Hãy lấy `id` thực tế từ parser hoặc source catalog. Nếu không có anchor, hiển thị đường dẫn mục bên cạnh URL trang chính.

### 6.3. Mã nguồn: liên kết tới revision và dòng

Với code, một đường dẫn tới nhánh `main` có thể thay đổi theo thời gian. Nên lưu commit SHA hoặc revision bất biến cùng `filePath`, `lineStart` và `lineEnd`. Link được tạo theo cấu trúc của repository viewer mà hệ thống sử dụng. Nếu không có viewer hỗ trợ line anchor, hiển thị đường dẫn file và phạm vi dòng dưới dạng text.

## 7. CitationLinkFactory và CitationResolver

Tách việc phân giải metadata khỏi việc tạo URL giúp mỗi loại nguồn có quy tắc riêng và dễ kiểm thử.

```java
public record SourceLocator(
    Integer pageNumber,
    Integer pageStart,
    Integer pageEnd,
    String sectionPath,
    String sectionAnchor,
    String filePath,
    Integer lineStart,
    Integer lineEnd
) {}

public record CitationTarget(
    String evidenceId,
    String sourceId,
    String sourceVersion,
    String title,
    URI uri,
    SourceLocator locator
) {}

public interface CitationLinkFactory {
    URI createLink(SourceDescriptor source, SourceLocator locator);
}
```

Resolver đọc metadata từ những `Document` thực sự đã được chọn làm context, tra cứu catalog và tạo `CitationTarget`:

```java
public final class CitationResolver {

    private final SourceCatalog sourceCatalog;
    private final CitationLinkFactory linkFactory;
    private final SourceAccessPolicy accessPolicy;

    public CitationResolver(
        SourceCatalog sourceCatalog,
        CitationLinkFactory linkFactory,
        SourceAccessPolicy accessPolicy
    ) {
        this.sourceCatalog = sourceCatalog;
        this.linkFactory = linkFactory;
        this.accessPolicy = accessPolicy;
    }

    public Optional<CitationTarget> resolve(
        String evidenceId,
        Document document,
        UserPrincipal user
    ) {
        Map<String, Object> metadata = document.getMetadata();
        String sourceId = requiredString(metadata, "sourceId");
        String version = requiredString(metadata, "sourceVersion");

        SourceDescriptor source = sourceCatalog.find(sourceId, version)
            .orElseThrow(() -> new IllegalStateException("Unknown source version"));

        accessPolicy.assertCanRead(user, source);

        SourceLocator locator = locatorFrom(metadata);
        URI uri = linkFactory.createLink(source, locator);

        return Optional.of(new CitationTarget(
            evidenceId,
            source.sourceId(),
            source.sourceVersion(),
            source.displayTitle(),
            uri,
            locator
        ));
    }

    private String requiredString(Map<String, Object> metadata, String key) {
        Object value = metadata.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Missing citation metadata: " + key);
        }
        return text;
    }

    private SourceLocator locatorFrom(Map<String, Object> metadata) {
        return new SourceLocator(
            integerValue(metadata.get("pageNumber")),
            integerValue(metadata.get("pageStart")),
            integerValue(metadata.get("pageEnd")),
            stringValue(metadata.get("sectionPath")),
            stringValue(metadata.get("sectionAnchor")),
            stringValue(metadata.get("filePath")),
            integerValue(metadata.get("lineStart")),
            integerValue(metadata.get("lineEnd"))
        );
    }

    // Các hàm chuyển kiểu cần kiểm tra range và kiểu dữ liệu theo schema.
}
```

`UserPrincipal`, `SourceAccessPolicy`, `integerValue` và `stringValue` là thành phần do ứng dụng định nghĩa. Ví dụ tập trung vào luồng ánh xạ; implementation thực tế cần xử lý metadata thiếu, số trang không hợp lệ, range dòng sai và lỗi catalog. Nếu nguồn không có locator, resolver có thể trả citation ở cấp tài liệu với locator rỗng, thay vì tự tạo trang hoặc mục.

`SourceAccessPolicy` phải kiểm tra quyền tại thời điểm dựng hoặc mở citation. Citation không phải một quyền truy cập. Việc người dùng nhìn thấy tiêu đề trong câu trả lời không có nghĩa họ được phép mở tài liệu gốc.

## 8. Gắn evidence ID vào context để LLM tham chiếu

Mô hình nên tham chiếu một mã bằng chứng do ứng dụng tạo, thay vì tự viết tên file hoặc URL. Có thể tạo evidence ID theo request:

```text
[E1]
Quản trị viên phải vô hiệu hóa quyền đăng nhập trong vòng 4 giờ làm việc...

[E2]
Nếu tài khoản thuộc diện legal hold, chỉ khóa khả năng đăng nhập...
```

Prompt có thể yêu cầu model:

```text
Trả lời câu hỏi bằng các bằng chứng được cung cấp.
Sau mỗi phát biểu có tính dữ kiện, liệt kê mã evidence hỗ trợ, ví dụ [E1].
Chỉ dùng mã evidence xuất hiện trong context. Nếu không có bằng chứng,
nói rõ thông tin chưa thể xác minh. Không tạo URL, tiêu đề hoặc số trang.
```

Ở phía server, giữ một map request-scoped:

```java
Map<String, Document> evidenceById = new LinkedHashMap<>();

for (int i = 0; i < selectedDocuments.size(); i++) {
    String evidenceId = "E" + (i + 1);
    evidenceById.put(evidenceId, selectedDocuments.get(i));
}
```

Formatter thêm nhãn evidence tương ứng vào context. Sau khi model trả lời, parser lấy các mã như `E1`, `E2`, kiểm tra từng mã có trong `evidenceById` rồi mới gọi `CitationResolver`. Mã không tồn tại phải bị loại hoặc đánh dấu là citation không hợp lệ; không được tra cứu một nguồn chỉ vì model tự nêu tên.

`evidenceId` là nhãn theo request. Nếu lưu câu trả lời vào lịch sử hoặc cache, hãy lưu cả snapshot mapping hoặc các `sourceId`, `sourceVersion`, `chunkId` đã xác minh. Không tái sử dụng nhãn `E1` ở một request mới mà không tạo mapping mới.

## 9. Dựng citation ở cấp phát biểu

Một câu trả lời có thể có nhiều phát biểu và mỗi phát biểu cần bằng chứng khác nhau. Citation ở cuối toàn bộ câu trả lời có thể không cho biết nguồn nào hỗ trợ ý nào.

Ví dụ cấu trúc đầu ra:

```json
{
  "claims": [
    {
      "text": "Quản trị viên phải khóa quyền đăng nhập trong vòng 4 giờ làm việc sau khi HR xác nhận ngày nghỉ việc.",
      "evidenceIds": ["E1"]
    },
    {
      "text": "Với tài khoản legal hold, dữ liệu phải được giữ nguyên.",
      "evidenceIds": ["E2"]
    }
  ],
  "unanswered": []
}
```

Đây là schema minh họa cho structured output. Ứng dụng cần xác thực JSON, giới hạn số lượng evidence ID và kiểm tra chúng thuộc tập bằng chứng của request. Một claim không có evidence ID hoặc chỉ tham chiếu ID không tồn tại cần được đánh dấu chưa xác minh, yêu cầu sinh lại hoặc không hiển thị như một kết luận có nguồn.

Không phải mọi câu đều cần citation, ví dụ lời chào hoặc câu nối. Nhưng các phát biểu có số liệu, điều khoản, yêu cầu, thời hạn, kết luận kỹ thuật hoặc khuyến nghị dựa trên tài liệu cần có bằng chứng phù hợp.

Một evidence ID hợp lệ cũng chưa chứng minh claim đúng. Citation resolver chỉ xác nhận nguồn và locator; bước đánh giá groundedness hoặc kiểm tra claim-evidence cần xác định nội dung thực sự hỗ trợ phát biểu đó.

## 10. Khử trùng lặp và nhóm citation

Nhiều chunk có thể đến từ cùng một tài liệu. Có thể nhóm chúng dưới một tiêu đề nguồn để giao diện gọn hơn, nhưng không được làm mất locator riêng của từng bằng chứng.

Ví dụ:

```text
Chính sách quản lý quyền truy cập (phiên bản 2026-04)
- Trang 12, mục 4.2 — hỗ trợ yêu cầu khóa đăng nhập trong 4 giờ. [E1]
- Trang 13, mục 4.3 — quy định ngoại lệ legal hold. [E2]
```

Chỉ gộp citation khi chúng cùng `sourceId`, `sourceVersion` và locator tương đương. Hai chunk ở hai trang khác nhau cần giữ hai vị trí. Hai phiên bản tài liệu khác nhau không được gộp như một nguồn duy nhất nếu nội dung có thể khác nhau.

Khi `DocumentPostProcessor` nén hoặc tạo `Document` mới, cần bảo toàn ID và metadata locator, hoặc cung cấp mapping từ document đầu ra về các chunk nguồn. Nếu một bản nén kết hợp bằng chứng từ nhiều chunk, metadata một `pageNumber` đơn lẻ là không đủ; cần danh sách evidence span và locator tương ứng.

## 11. Quản lý URL và an toàn liên kết

URL hiển thị trong citation phải đến từ catalog hoặc link factory do server kiểm soát. Không dùng URL do LLM trả về và không ghép tùy ý chuỗi từ metadata không đáng tin cậy thành liên kết.

Các kiểm tra nên có:

- Chỉ cho phép scheme được phê duyệt, thường là `https` hoặc route nội bộ tương đối.
- Với domain ngoài, kiểm tra hostname nằm trong allowlist hoặc registry nguồn được quản trị.
- Không cho phép `javascript:`, `data:`, `file:` hoặc scheme không dự kiến.
- Không tạo open redirect từ tham số `sourceId` hoặc `url` do client gửi.
- Không đưa API key, bearer token hoặc signed URL có thời hạn vào metadata lâu dài.
- Kiểm tra quyền tại endpoint mở tài liệu; URL citation không được xem là cơ chế phân quyền.
- Với tài liệu đã bị thu hồi, áp dụng chính sách lịch sử: ẩn citation, hiển thị bản lưu trữ có quyền hoặc báo nguồn không còn khả dụng.

Nếu cần tạo link PDF `#page=12` hoặc HTML `#section-id`, hãy encode fragment theo quy tắc URL và kiểm thử với viewer thật. Không tự thêm query string hoặc fragment vào URL đã có cấu trúc phức tạp bằng phép nối chuỗi đơn giản; dùng URI builder phù hợp.

## 12. Phiên bản nguồn và tính ổn định của citation

Citation cần trỏ tới đúng phiên bản đã hỗ trợ câu trả lời. Nếu tài liệu `POL-ACCESS` được cập nhật từ `2026-04` sang `2026-10`, một claim tạo từ bản cũ không nên tự động mở URL “latest” mà không cho người đọc biết phiên bản.

Nên lưu:

- `sourceId` ổn định.
- `sourceVersion` hoặc revision bất biến.
- `contentHash` để nhận diện nội dung đã ingest.
- `chunkId` và locator trong phiên bản đó.
- Thời điểm ingest và trạng thái hiệu lực nếu nghiệp vụ cần.

Source catalog nên phân giải cặp `(sourceId, sourceVersion)` về tiêu đề và URI của đúng revision. Nếu nguồn không hỗ trợ URL phiên bản, giao diện cần hiển thị phiên bản và thời điểm truy xuất; không khẳng định liên kết hiện tại chứa chính xác nội dung cũ.

Khi tài liệu bị xóa hoặc quyền truy cập bị thu hồi, citations đã lưu trong lịch sử có thể không còn mở được. Ứng dụng nên có trạng thái như `SOURCE_UNAVAILABLE`, `VERSION_ARCHIVED` hoặc `ACCESS_REVOKED` và xử lý theo chính sách lưu trữ, xóa và kiểm toán.

## 13. Bảo mật và multi-tenant

Citation là một đường dẫn tới dữ liệu, nên mọi nguyên tắc phân quyền của retrieval cũng áp dụng ở bước dựng và mở citation.

- Tạo tập `Document` được phép truy xuất bằng filter tenant/access ở phía server.
- Chỉ cấp evidence ID cho các tài liệu đã qua kiểm tra quyền.
- Không đưa `sourceUri` nội bộ hoặc tên tài liệu nhạy cảm vào prompt nếu model không cần.
- Không chấp nhận citation ID do client tự thêm vào response.
- Resolver xác minh evidence ID thuộc request hiện tại và document thuộc tenant hiện tại.
- Kiểm tra quyền lần nữa khi người dùng mở URL hoặc route nội bộ.
- Tránh ghi URL có token, nội dung tài liệu hoặc thông tin cá nhân vào log.

Không nên trả về “tài liệu X tồn tại nhưng bạn không được quyền xem” nếu điều đó làm lộ thông tin. Trong trường hợp nguồn bị chặn, câu trả lời có thể nói rằng không có tài liệu phù hợp trong phạm vi truy cập hiện tại.

## 14. Kiểm thử ánh xạ citation

Kiểm thử nên đi từ metadata ingest tới URL cuối cùng. Một bộ fixture có thể gồm PDF, HTML và code:

| Evidence | Source | Locator kỳ vọng | Kết quả citation |
|---|---|---|---|
| `E1` | `POL-ACCESS@2026-04` | PDF trang 12, mục 4.2 | Title + URL trang 12 + mục 4.2 |
| `E2` | `RUNBOOK@v3` | HTML heading `restart-service` | Title + URL có fragment |
| `E3` | `APP-SOURCE@commit-a1b2` | `src/AuthService.java`, dòng 80–96 | Repository link đúng commit và dòng |

Các trường hợp cần kiểm tra:

1. `sourceId` hoặc `sourceVersion` thiếu thì resolver không tạo citation giả.
2. Catalog không có phiên bản nguồn thì trả trạng thái không khả dụng.
3. `pageNumber` bằng 0, âm hoặc sai kiểu bị từ chối/đánh dấu lỗi.
4. `lineStart` lớn hơn `lineEnd` bị từ chối.
5. HTML anchor không tồn tại không được tự tạo fragment.
6. URL có scheme hoặc hostname ngoài chính sách bị chặn.
7. Evidence ID do LLM tạo nhưng không có trong map request bị loại.
8. Evidence ID hợp lệ nhưng source thuộc tenant khác không được resolve.
9. Hai chunk cùng source nhưng khác trang vẫn giữ locator riêng.
10. Citation của phiên bản cũ không bị ánh xạ sang nội dung mới nhất một cách âm thầm.
11. Nén context vẫn giữ mapping về chunk và locator gốc.
12. Người dùng bị thu hồi quyền không mở được citation cũ nếu policy yêu cầu kiểm tra quyền hiện tại.

## 15. Quan sát và vận hành

Theo dõi chất lượng citation giúp phát hiện lỗi ingestion, metadata và generation:

| Metric | Ý nghĩa |
|---|---|
| `rag_citation_rate` | Tỷ lệ claim cần nguồn có ít nhất một citation |
| `rag_valid_evidence_id_rate` | Tỷ lệ evidence ID trong output tồn tại trong map request |
| `rag_citation_resolution_success` | Tỷ lệ source/version được catalog phân giải thành công |
| `rag_locator_coverage` | Tỷ lệ citation có locator trang/mục/dòng khi nguồn hỗ trợ |
| `rag_broken_link_rate` | Tỷ lệ link không mở được hoặc viewer không định vị đúng |
| `rag_access_denied_citation` | Số lần citation bị từ chối do quyền |
| `rag_stale_source_rate` | Tỷ lệ citation trỏ tới version hết hiệu lực |
| `rag_citation_groundedness` | Tỷ lệ claim thực sự được bằng chứng hỗ trợ theo đánh giá |

Log nên chứa correlation ID, evidence ID, source ID/version, chunk ID và mã lỗi resolver. Tránh ghi toàn bộ nội dung, signed URL hoặc token. Khi điều tra citation sai, có thể dùng content hash và locator để đối chiếu với bản tài liệu đã ingest.

## 16. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Citation chỉ có tên file | Ingestion không lưu source registry hoặc locator | Bổ sung source ID/version và page/section metadata |
| Link mở đúng tài liệu nhưng sai trang | Quy ước page index 0/1 không thống nhất | Chuẩn hóa trang hiển thị từ ingestion và test viewer |
| Citation trỏ tới bản mới thay vì bản đã truy xuất | Chỉ lưu source ID, không lưu version | Phân giải theo `(sourceId, sourceVersion)` |
| LLM tạo URL không tồn tại | Dùng URL từ output model | Chỉ render URL từ catalog/link factory |
| Citation không khớp claim | Model tham chiếu evidence ID sai hoặc evidence không hỗ trợ claim | Validate ID và đánh giá claim-evidence |
| Citation sau nén không còn locator | Post-processor bỏ metadata hoặc gộp nhiều chunk | Bảo toàn evidence map và locator gốc |
| Một nguồn bị liệt kê nhiều lần | Nhiều chunk cùng source | Nhóm theo source/version nhưng giữ từng locator |
| Người dùng mở được link của tenant khác | Endpoint citation không kiểm tra quyền | Kiểm tra authorization khi resolve và khi mở |
| Link PDF/HTML không nhảy tới vị trí | Viewer không hỗ trợ fragment hoặc anchor không ổn định | Dùng viewer route được hỗ trợ, hoặc hiển thị locator dạng text |

## 17. Quy trình triển khai đề xuất

1. Xác định loại nguồn và locator có thể trích xuất ngay từ ingestion.
2. Chuẩn hóa metadata `sourceId`, `sourceVersion`, `chunkId`, locator và access scope.
3. Duy trì source catalog có tiêu đề và URI chuẩn theo từng phiên bản.
4. Giữ metadata khi lưu `Document`, truy xuất, rerank, join và nén context.
5. Tạo evidence ID theo request cho đúng tập chunk được đưa vào prompt.
6. Yêu cầu LLM tham chiếu evidence ID; không yêu cầu tự tạo URL hoặc số trang.
7. Parse và xác minh evidence ID trước khi dựng citation.
8. Dùng citation resolver và link factory để ánh xạ nguồn sang title, URL, page, section hoặc line range.
9. Kiểm tra URL, version, tenant và quyền truy cập ở thời điểm hiển thị/mở.
10. Giữ mapping claim-to-evidence để đánh giá groundedness và xử lý khiếu nại.
11. Theo dõi locator coverage, link health, stale source và citation correctness.

Ánh xạ mã nguồn về tiêu đề, URL, trang hoặc mục là một phần của thiết kế dữ liệu RAG, không phải thao tác trang trí ở giao diện. Khi ingestion lưu locator chính xác, source catalog quản lý URL và phiên bản, còn server xác minh evidence ID trước khi render, người dùng có thể kiểm tra từng phát biểu trong câu trả lời tới đúng tài liệu và vị trí. Cách làm này tăng khả năng kiểm chứng, hỗ trợ kiểm toán và giảm nguy cơ citation bịa hoặc dẫn sai nguồn.

## Tài liệu tham khảo

- [Spring AI Reference — Document and Metadata](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
