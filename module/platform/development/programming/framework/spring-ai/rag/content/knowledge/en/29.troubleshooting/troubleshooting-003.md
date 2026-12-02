# Chia đoạn làm mất quan hệ giữa tiêu đề và nội dung

Một lỗi thường gặp trong Retrieval-Augmented Generation (RAG) là retriever tìm đúng đoạn văn nhưng câu trả lời vẫn thiếu ngữ cảnh của đoạn đó. Người đọc tài liệu gốc thấy rõ một đoạn thuộc tiêu đề “Thu hồi quyền khi nhân viên nghỉ việc”, nhưng chunk được đưa vào vector store chỉ còn câu “Thực hiện trong vòng 4 giờ làm việc”. Khi truy xuất, hệ thống có thể không biết thời hạn này áp dụng cho thao tác nào, đối tượng nào hoặc ngoại lệ nào.

Nguyên nhân thường nằm ở cách trích xuất và chia đoạn. Pipeline chuyển toàn bộ tài liệu thành một chuỗi phẳng rồi chia theo token hoặc ký tự. Tiêu đề có thể nằm ở chunk trước, trong khi nội dung thuộc tiêu đề nằm ở chunk sau. Một splitter có thể giữ metadata của `Document` gốc, nhưng điều đó không tự động bảo đảm tiêu đề đang nằm trong text của mọi chunk hoặc metadata đã được đưa vào nội dung embedding.

Để khắc phục, cần giữ cấu trúc tài liệu trước khi chia đoạn, gắn đường dẫn heading vào từng chunk, kiểm tra nội dung thực sự được embed và lựa chọn chiến lược truy xuất phù hợp. Bài học này hướng dẫn chẩn đoán từ reader đến prompt, xây dựng section-aware chunking với Spring AI, và kiểm thử để phát hiện quan hệ tiêu đề–nội dung bị mất.

## 1. Dấu hiệu nhận biết lỗi mất quan hệ heading–body

Lỗi thường xuất hiện dưới những dạng sau:

- Câu trả lời lấy đúng một con số hoặc quy định nhưng gắn nhầm đối tượng áp dụng.
- Retriever tìm thấy đoạn có từ khóa đúng, nhưng chunk không cho biết đoạn thuộc mục nào.
- Hai mục có nội dung tương tự bị trộn, ví dụ thời hạn khóa tài khoản và thời hạn lưu audit log.
- Chunk bắt đầu bằng đại từ hoặc câu nối như “trường hợp này”, “nội dung trên” mà tham chiếu nằm ở chunk trước.
- Cùng một câu trong hai chương có ý nghĩa khác nhau nhưng embedding và metadata gần như giống nhau.
- Câu trả lời trích dẫn đúng trang hoặc file nhưng không chỉ ra đúng section/heading.
- Khi thay đổi `chunkSize`, kết quả retrieval thay đổi mạnh vì heading rơi sang chunk khác.

Ví dụ tài liệu nguồn:

```markdown
# Quản lý vòng đời tài khoản

## Thu hồi quyền khi nhân viên nghỉ việc

Quản trị viên phải vô hiệu hóa tài khoản trong vòng 4 giờ làm việc kể từ thời điểm HR xác nhận ngày nghỉ việc.

## Lưu trữ nhật ký kiểm toán

Nhật ký kiểm toán phải được lưu tối thiểu 12 tháng sau khi tài khoản bị vô hiệu hóa.
```

Nếu pipeline làm phẳng rồi chia đoạn, kết quả có thể là:

```text
Chunk 1:
# Quản lý vòng đời tài khoản
## Thu hồi quyền khi nhân viên nghỉ việc

Quản trị viên phải vô hiệu hóa tài khoản trong vòng

Chunk 2:
4 giờ làm việc kể từ thời điểm HR xác nhận ngày nghỉ việc.
## Lưu trữ nhật ký kiểm toán
Nhật ký kiểm toán phải được lưu tối thiểu 12 tháng...
```

Chunk 2 có thể chứa cả nội dung của hai mục hoặc mất tiêu đề của mục đầu. Query “Thời hạn là bao lâu?” có thể retrieve chunk 2 nhưng thiếu thông tin để biết thời hạn 4 giờ thuộc thao tác thu hồi quyền.

## 2. Vì sao chia đoạn làm mất cấu trúc?

### 2.1. Làm phẳng tài liệu quá sớm

Một số reader trích xuất text liên tục từ PDF, DOCX hoặc HTML. Khi heading, paragraph, table và caption bị nối thành một chuỗi, ranh giới cấu trúc có thể không còn rõ. Sau đó `TokenTextSplitter` chỉ nhìn chuỗi token và các dấu phân cách; nó không biết heading cấp 2 đang tạo một phạm vi nội dung mới.

### 2.2. Heading nằm ở chunk trước

Splitter chia theo token count. Nếu heading ở gần cuối chunk, phần mô tả có thể bắt đầu ở chunk kế tiếp. Overlap có thể sao chép một số token cuối, nhưng không bảo đảm heading luôn xuất hiện trong tất cả chunk con của một section dài.

### 2.3. Heading chỉ được lưu ở metadata

Một reader có thể trích heading thành metadata. Splitter giữ metadata gốc và sao chép sang các chunk con, nhưng nếu bước embedding chỉ dùng text content thì heading trong metadata chưa chắc được đưa vào vector. Khi truy xuất, metadata có thể giúp lọc hoặc hiển thị, nhưng embedding vẫn chỉ phản ánh phần body.

### 2.4. Metadata bị mất ở transformer kế tiếp

Một custom transformer tạo `new Document(text)` mà không sao chép metadata sẽ làm mất `sourceId`, heading path, page number hoặc section ID. Khi chunk đã được ghi vào vector store, việc khôi phục cấu trúc nguồn trở nên khó khăn.

### 2.5. Heading và body được lưu thành hai Document độc lập

Nếu reader tạo một `Document` chỉ chứa heading và một `Document` khác chỉ chứa body, retrieval có thể chỉ trả body. Quan hệ giữa hai document cần được biểu diễn bằng `parentId`, `sectionId` hoặc `headingPath`, sau đó được dùng trong retrieval/context assembly.

## 3. Kiểm tra pipeline theo từng ranh giới

Không nên bắt đầu bằng cách tăng `chunkSize` hoặc `chunkOverlap` ngay lập tức. Hãy xác định bước nào làm mất quan hệ:

```mermaid
flowchart TD
    A[File gốc] --> B[Reader output]
    B --> C{Heading và body còn cùng section?}
    C -->|Không| D[Sửa parser / reader]
    C -->|Có| E[Splitter output]
    E --> F{Mỗi chunk có heading context?}
    F -->|Không| G[Section-aware split / enrich metadata]
    F -->|Có| H[Embedding input]
    H --> I{Heading được embed hoặc có thể lọc?}
    I -->|Không| J[Thêm heading vào text hoặc content formatter]
    I -->|Có| K[Vector index]
    K --> L[Retrieved Documents]
    L --> M{Context prompt giữ heading path?}
    M -->|Không| N[Context assembly / parent lookup]
    M -->|Có| O[Đánh giá câu trả lời và citation]
```

Thu thập snapshot ở bốn điểm:

1. Reader output: cấu trúc section, heading và body sau khi trích xuất.
2. Splitter output: text, metadata, source locator và thứ tự từng chunk.
3. Embedding/index input: chính xác text nào được embed và metadata nào được lưu.
4. Retrieved context: những chunk nào thực sự đi vào prompt, kèm heading và locator nào.

Nếu reader output đã mất heading, sửa splitter sẽ không khôi phục được cấu trúc ban đầu. Nếu reader giữ heading nhưng splitter làm rơi heading khỏi chunk, sửa chunking. Nếu chunk metadata có heading nhưng prompt không hiển thị nó, sửa context assembly.

## 4. Đơn vị chia đoạn nên là section trước, token sau

Một chiến lược an toàn là chia tài liệu thành các section có ý nghĩa trước, sau đó mới chia section dài thành chunk theo token:

1. Parse heading hierarchy và xác định phạm vi body của từng heading.
2. Gắn `sourceId`, `sourceVersion`, `sectionId`, `headingPath` và locator vào section.
3. Giữ heading context trong nội dung hoặc metadata của section.
4. Chỉ chia body bên trong phạm vi section đó.
5. Sao chép metadata section sang mọi chunk con.
6. Kiểm tra chunk text và embedding input có đủ ngữ cảnh để hiểu độc lập.

Ví dụ, một section:

```text
headingPath = "Quản lý vòng đời tài khoản > Thu hồi quyền khi nhân viên nghỉ việc"
body = "Quản trị viên phải vô hiệu hóa tài khoản trong vòng 4 giờ làm việc..."
```

Khi section được chia thành ba chunk, cả ba chunk đều mang `headingPath` và `sectionId` giống nhau. Nếu mỗi chunk được embed độc lập, nên đưa heading path vào text embedding hoặc dùng content formatter có metadata để embedding nhận được phần ngữ cảnh này.

## 5. Chọn reader giữ cấu trúc nguồn

Không phải loại file nào cũng có cùng cấu trúc:

| Nguồn | Cấu trúc cần giữ | Hướng đọc phù hợp |
|---|---|---|
| Markdown | Heading hierarchy, paragraph, list, code block, table | `MarkdownDocumentReader` hoặc parser Markdown có AST |
| HTML | DOM heading, article section, table, anchor | `JsoupDocumentReader` với selector/grouping phù hợp hoặc parser DOM tùy chỉnh |
| PDF có text layer | Page, heading, paragraph, table, caption | PDF reader; bổ sung layout/heading parser nếu cần |
| DOCX | Heading styles, paragraph, table, list | Tika hoặc parser DOCX có thể giữ style/outline |
| JSON | Record boundary, nested object, field path | `JsonReader` với keys/JSON Pointer và metadata generator |
| Code repository | File, class, method, symbol, line range | Parser theo ngôn ngữ hoặc AST/symbol index |

Spring AI ETL sử dụng `DocumentReader`, `DocumentTransformer` và `DocumentWriter`. `MarkdownDocumentReader` có thể tạo `Document` theo paragraph và đưa heading vào metadata; `JsoupDocumentReader` có cấu hình selector và `groupByElement`; `TokenTextSplitter` là transformer chia text theo token. Hãy kiểm tra chính xác metadata mà reader tạo ra trong phiên bản đang dùng, rồi chuẩn hóa nó thành schema nội bộ như `headingPath` thay vì phụ thuộc vào tên key không được ứng dụng kiểm soát.

Ví dụ với Markdown:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.markdown.MarkdownDocumentReader;
import org.springframework.ai.reader.markdown.config.MarkdownDocumentReaderConfig;
import org.springframework.core.io.Resource;

MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
    .withHorizontalRuleCreateDocument(true)
    .withIncludeCodeBlock(true)
    .withIncludeBlockquote(true)
    .withAdditionalMetadata("sourceId", "account-lifecycle-handbook")
    .build();

MarkdownDocumentReader reader = new MarkdownDocumentReader(resource, config);
List<Document> extracted = reader.read();
```

Đoạn code minh họa cấu hình reader; tùy release, các class cấu hình nằm trong package reader Markdown tương ứng. Sau khi đọc, hãy kiểm tra metadata thực tế để ánh xạ heading thành `headingPath`. Nếu reader tạo document theo paragraph, cần gom các paragraph liên tiếp cùng heading vào một section trước khi token splitting.

## 6. Chuẩn hóa heading metadata

Định nghĩa schema metadata ổn định cho mọi chunk:

| Key | Ý nghĩa | Ví dụ |
|---|---|---|
| `sourceId` | Định danh nguồn ổn định | `account-lifecycle-handbook` |
| `sourceVersion` | Phiên bản nội dung nguồn | `2026-10` |
| `documentTitle` | Tiêu đề tài liệu | `Quản lý vòng đời tài khoản` |
| `headingPath` | Đường dẫn heading đầy đủ | `Quản lý vòng đời tài khoản > Thu hồi quyền...` |
| `headingLevel` | Cấp heading cuối | `2` |
| `sectionId` | ID section ổn định trong version | `sec-offboarding-revoke` |
| `parentSectionId` | Section cha nếu có | `sec-account-lifecycle` |
| `chunkIndex` | Thứ tự chunk trong section | `1` |
| `pageStart`, `pageEnd` | Vị trí trang trong nguồn | `12`, `13` |
| `lineStart`, `lineEnd` | Vị trí dòng nếu là text/code | `80`, `117` |

Không dùng `headingPath` làm ID duy nhất. Hai tài liệu có thể có cùng tiêu đề; một tài liệu có thể đổi heading giữa các phiên bản. Dùng `sourceId + sourceVersion + sectionId + chunkIndex` hoặc ID sinh có quy tắc để định danh chunk.

Ví dụ model nội bộ:

```java
import java.util.List;

public record Section(
    String sourceId,
    String sourceVersion,
    String documentTitle,
    String sectionId,
    String parentSectionId,
    List<String> headingPath,
    int headingLevel,
    String body,
    Integer pageStart,
    Integer pageEnd
) {}
```

`Section` là model của ứng dụng, không phải kiểu Spring AI. `headingPath` giữ toàn bộ hierarchy, ví dụ `Chính sách > Tài khoản > Thu hồi quyền`. Chỉ lưu heading cuối có thể không đủ nếu nhiều chương có mục con tên giống nhau như “Ngoại lệ” hoặc “Trách nhiệm”.

## 7. Xây dựng Document theo section trước khi token split

Tạo `Document` cho từng section với heading path trong metadata và có thể thêm một prefix vào text. Prefix giúp embedding nắm quan hệ; metadata giúp filter, citation và context assembly giữ locator.

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

static Document toSectionDocument(Section section) {
    String headingPath = String.join(" > ", section.headingPath());
    String content = "Section: " + headingPath + "\n\n" + section.body();

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("sourceId", section.sourceId());
    metadata.put("sourceVersion", section.sourceVersion());
    metadata.put("documentTitle", section.documentTitle());
    metadata.put("sectionId", section.sectionId());
    if (section.parentSectionId() != null) {
        metadata.put("parentSectionId", section.parentSectionId());
    }
    metadata.put("headingPath", headingPath);
    metadata.put("headingLevel", section.headingLevel());
    if (section.pageStart() != null) {
        metadata.put("pageStart", section.pageStart());
    }
    if (section.pageEnd() != null) {
        metadata.put("pageEnd", section.pageEnd());
    }

    return new Document(content, metadata);
}
```

Sau đó dùng `TokenTextSplitter` trên danh sách section documents:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withChunkOverlap(80)
    .withMinChunkSizeChars(180)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> sectionDocuments = sections.stream()
    .map(MyChunkingPipeline::toSectionDocument)
    .toList();

List<Document> chunks = splitter.apply(sectionDocuments);
```

Spring AI `TokenTextSplitter` giữ metadata từ `Document` gốc và sao chép sang các chunk được tạo ra. Vì vậy, khi input đã là một section, mọi chunk con giữ `headingPath` và `sectionId`. `chunkOverlap` giúp giữ câu gần ranh giới, nhưng không thay thế metadata section.

Nếu một section dài tới mức chunk thứ hai không còn phần prefix heading trong text, metadata vẫn giữ quan hệ. Nếu embedding model chỉ nhận `Document` text, hãy cân nhắc bước enrichment sau split để thêm heading prefix vào text của từng chunk hoặc cấu hình content formatter để đưa metadata cần thiết vào embedding input.

`TokenTextSplitter` không tự sinh `chunkIndex` theo schema ứng dụng. Có thể đánh số chunk sau khi split, theo từng section, bằng `Document.mutate()` để giữ ID và các thuộc tính còn lại:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Integer> nextIndexBySection = new HashMap<>();
List<Document> indexedChunks = new ArrayList<>(chunks.size());

for (Document chunk : chunks) {
    Map<String, Object> sourceMetadata = chunk.getMetadata();
    String sourceId = (String) sourceMetadata.get("sourceId");
    String sourceVersion = (String) sourceMetadata.get("sourceVersion");
    String sectionId = (String) sourceMetadata.get("sectionId");
    if (sourceId == null || sourceVersion == null || sectionId == null) {
        throw new IllegalStateException("Chunk has incomplete source identity");
    }

    String sectionKey = sourceId + "|" + sourceVersion + "|" + sectionId;
    int chunkIndex = nextIndexBySection.merge(sectionKey, 1, Integer::sum) - 1;
    Map<String, Object> metadata = new HashMap<>(sourceMetadata);
    metadata.put("chunkIndex", chunkIndex);

    indexedChunks.add(chunk.mutate().metadata(metadata).build());
}
```

Đoạn code dùng khóa tổng hợp để không trộn thứ tự giữa các section trùng ID ở những nguồn hoặc version khác nhau.

Nếu cần heading xuất hiện trong text của mọi chunk embedding, có thể bổ sung prefix sau khi split. Hãy dành trước token budget cho prefix và kiểm tra lại giới hạn chunk bằng cùng tokenizer:

```java
import java.util.function.ToIntFunction;

import org.springframework.ai.document.Document;

static Document ensureHeadingPrefix(
        Document chunk,
        int maxChunkTokens,
        ToIntFunction<String> tokenCounter) {

    String headingPath = (String) chunk.getMetadata().get("headingPath");
    if (headingPath == null || headingPath.isBlank()) {
        throw new IllegalStateException("Missing headingPath");
    }

    String prefix = "Section: " + headingPath + "\n\n";
    String text = chunk.getText();
    if (text == null) {
        throw new IllegalArgumentException("Chunk has no text content");
    }
    String enriched = text.startsWith(prefix) ? text : prefix + text;
    if (tokenCounter.applyAsInt(enriched) > maxChunkTokens) {
        throw new IllegalArgumentException("Heading prefix exceeds chunk token budget");
    }

    return chunk.mutate().text(enriched).build();
}
```

`ToIntFunction<String>` là interface của JDK; `tokenCounter` cần dùng đúng encoding/tokenizer đã chọn cho `TokenTextSplitter`. Có thể bỏ prefix khỏi `toSectionDocument` nếu luôn dùng bước enrichment sau split. Không dùng hai bước cùng nối prefix mà không kiểm tra trùng lặp.

## 8. Phân biệt metadata giữ được với nội dung thực sự được embed

Đây là điểm cần kiểm tra kỹ. `Document` có text và metadata. Một splitter có thể sao chép metadata sang chunk, nhưng embedding model thường nhận phần content đã được định dạng theo cách pipeline cấu hình. Không nên suy luận rằng metadata luôn tự động được nối vào text embedding.

Ví dụ chunk sau có metadata tốt:

```json
{
  "text": "Quản trị viên phải vô hiệu hóa tài khoản trong vòng 4 giờ làm việc.",
  "metadata": {
    "headingPath": "Quản lý vòng đời tài khoản > Thu hồi quyền khi nhân viên nghỉ việc",
    "sourceId": "account-lifecycle-handbook",
    "sectionId": "sec-offboarding-revoke"
  }
}
```

Nếu embedding chỉ dùng `text`, vector không nhất thiết phản ánh heading path. Có hai lựa chọn:

1. **Heading trong text:** đưa heading prefix vào content trước khi embed. Cách này làm heading tham gia semantic representation và dễ debug.
2. **Heading trong metadata:** giữ metadata để filter, display và context assembly; nếu cần embedding dùng metadata, cấu hình content formatter hoặc tạo text embedding riêng.

Trong nhiều hệ thống, kết hợp cả hai phù hợp hơn: text chứa heading ngắn, metadata chứa hierarchy và locator đầy đủ. Tránh lặp toàn bộ tài liệu hoặc nhiều tầng heading dài vào mỗi chunk vì sẽ tăng token, chi phí embedding và nhiễu.

## 9. Không chia cắt qua ranh giới section

Token splitter chỉ nên nhận từng section riêng biệt. Nếu đưa toàn bộ tài liệu phẳng vào một `Document`, chunk có thể đi qua ranh giới giữa hai heading. Một chunk như vậy có thể trộn nội dung của hai chính sách.

Hãy áp dụng các quy tắc:

- Không ghép body của hai section khác nhau chỉ để lấp đủ `chunkSize`.
- Một section ngắn có thể tạo một chunk nhỏ; không cần ghép với section khác nếu làm thay đổi nghĩa.
- Nếu section quá dài, chia thành chunk con nhưng giữ cùng `sectionId` và `headingPath`.
- Nếu một bảng thuộc section, gắn heading path của section vào metadata và nội dung bảng.
- Nếu code block hoặc bảng vượt giới hạn, chia theo hàng/khối logic và giữ lại caption/heading liên quan.
- Nếu heading không có body, giữ nó như cấu trúc hoặc bỏ theo policy; không tạo chunk rỗng để embedding.

Ví dụ grouping section trước khi split:

```text
Section A: Chính sách cấp quyền
  - paragraph 1
  - paragraph 2
  - table 1

Section B: Chính sách thu hồi quyền
  - paragraph 1
  - paragraph 2

Section C: Lưu trữ audit log
  - paragraph 1
```

Mỗi section được split độc lập. Điều này giữ ranh giới logic và giúp `sectionId` trở thành khóa liên kết từ chunk về parent section.

## 10. Dùng parent-child chunking khi cần giữ ngữ cảnh rộng

Với tài liệu có cấu trúc sâu hoặc section dài, có thể lưu hai cấp:

- **Parent:** toàn bộ section hoặc một nhóm paragraph đủ ngữ cảnh.
- **Child:** chunk nhỏ được embed và truy xuất chính xác.

Khi query retrieve một child, application lấy parent hoặc một cửa sổ lân cận để bổ sung ngữ cảnh trước khi gọi LLM.

```mermaid
flowchart TD
    A[Source document] --> B[Parse heading hierarchy]
    B --> C[Parent sections]
    C --> D[Child chunks]
    D --> E[Embedding và vector index]
    F[User query] --> E
    E --> G[Top child chunks]
    G --> H[Resolve parentSectionId]
    H --> I[Load parent / sibling context]
    I --> J[Deduplicate và giới hạn token]
    J --> K[LLM context]
```

Ví dụ metadata child:

```json
{
  "chunkId": "sec-offboarding-revoke-c02",
  "parentSectionId": "sec-offboarding-revoke",
  "headingPath": "Quản lý vòng đời tài khoản > Thu hồi quyền khi nhân viên nghỉ việc",
  "chunkIndex": 2,
  "sourceId": "account-lifecycle-handbook",
  "sourceVersion": "2026-10"
}
```

Parent-child retrieval giúp tìm chính xác bằng child rồi mở rộng ngữ cảnh từ parent. Không nên luôn đưa toàn bộ parent vào prompt nếu section dài hàng chục trang. Có thể lấy parent summary, các child lân cận hoặc một cửa sổ paragraph quanh chunk match, rồi giới hạn theo token budget.

## 11. Overlap không sửa được mọi lỗi heading

Overlap sao chép một số token từ cuối chunk trước vào đầu chunk sau. Nó hữu ích khi câu hoặc ý bị cắt ngang ranh giới. Tuy nhiên:

- Nếu heading nằm xa phần body trong section dài, overlap có thể không đủ để mang heading tới các chunk sau.
- Overlap không biết đâu là heading cấp 1, 2 hay 3.
- Overlap có thể sao chép heading không liên quan khi chunk đã vượt qua ranh giới section.
- Overlap làm tăng số token được lưu và embed lặp lại.

Hãy dùng overlap như kỹ thuật xử lý boundary, còn heading path cần được giữ bằng cấu trúc và metadata. Tăng overlap lớn để chữa mất heading thường làm tăng chi phí mà không bảo đảm đúng ngữ nghĩa.

## 12. Metadata và content formatter khi tạo embedding

Nếu muốn metadata tham gia vào text embedding, hãy xác định rõ content formatter của `Document`. Spring AI hỗ trợ metadata/content formatting để chọn metadata được đưa vào nội dung theo mode. Không nên đưa toàn bộ metadata vào embedding một cách mặc định: `sourceId`, ACL, tenant ID, timestamp hoặc locator kỹ thuật thường không giúp semantic similarity và có thể gây nhiễu.

Một template embedding có thể là:

```text
Tài liệu: {documentTitle}
Mục: {headingPath}
Nội dung:
{body}
```

Trong đó:

- `documentTitle` và `headingPath` có thể đưa vào embedding.
- `body` là nội dung section/chunk.
- `tenantId`, `ownerId`, `aclGroupId` phải được dùng cho authorization/filter, không nhất thiết đưa vào embedding.
- `sourceId`, `sourceVersion`, `pageStart` và `sectionId` chủ yếu phục vụ locator, dedup và citation.

Giữ tách biệt semantic content và security metadata. Không để việc đưa metadata vào embedding làm lộ tenant identifier hoặc thông tin nội bộ không cần thiết.

## 13. Bảo toàn quan hệ với bảng, hình và code block

Heading thường mô tả phạm vi của nhiều loại block, không chỉ paragraph. Các lỗi phổ biến:

### Bảng bị tách khỏi caption hoặc heading

Nếu bảng có các cột “Role”, “Permission”, “Approval” nhưng caption nằm ở chunk trước, kết quả có thể không biết bảng nói về quyền production hay quyền staging. Hãy gắn heading path và caption vào metadata/text của mỗi chunk bảng. Nếu chia bảng, lặp lại header row trong từng chunk con.

### Hình bị tách khỏi chú thích

Giữ `figureId`, caption, section ID và locator trang. Nếu image caption chứa ý nghĩa chính, đưa caption vào text chunk được embed. Nếu dùng multimodal embedding, giữ reference tới image asset và policy truy cập tương ứng.

### Code block bị tách khỏi mô tả

Đoạn code có thể không có ý nghĩa nếu thiếu tiêu đề “Cấu hình timeout cho Redis”. Gắn heading path, caption và ngôn ngữ code vào metadata; có thể thêm prefix như `Section: ... | Language: Java` vào embedding text. Không chia giữa token/line theo cách làm hỏng cú pháp nếu có thể chia theo method, class hoặc block logic.

## 14. Kiểm tra chunk trước khi ghi vector store

Thêm validation sau split, trước embedding/indexing. Một validator có thể kiểm tra:

- Mỗi chunk có `sourceId`, `sourceVersion`, `sectionId` và `headingPath` nếu nguồn có heading.
- `headingPath` không rỗng và không phải giá trị placeholder như `null` hoặc `unknown`.
- `chunkIndex` duy nhất trong một section version.
- `pageStart/pageEnd` hoặc `lineStart/lineEnd` hợp lệ nếu nguồn hỗ trợ locator.
- Chunk không chứa nội dung của section kế tiếp ngoài policy cho phép.
- Chunk text có prefix heading hoặc formatter sẽ bổ sung heading trước embedding.
- Metadata bảo mật được sao chép sang mọi child chunk.
- Không có chunk rỗng hoặc quá ngắn sau trimming.

Ví dụ validator đơn giản:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

static void validateSectionChunk(Document chunk) {
    Map<String, Object> metadata = chunk.getMetadata();

    requireText(metadata, "sourceId");
    requireText(metadata, "sourceVersion");
    requireText(metadata, "sectionId");
    requireText(metadata, "headingPath");

    Object index = metadata.get("chunkIndex");
    if (!(index instanceof Number number) || number.intValue() < 0) {
        throw new IllegalArgumentException("Invalid chunkIndex");
    }

    if (chunk.getText() == null || chunk.getText().isBlank()) {
        throw new IllegalArgumentException("Chunk text is empty");
    }
}

private static void requireText(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException("Missing metadata: " + key);
    }
}
```

Đây là validator ứng dụng minh họa. Với tài liệu không có heading như email hoặc log, hãy dùng schema khác hoặc đánh dấu `structureType=FLAT_TEXT`; không tự gán heading giả để vượt validator.

## 15. Kiểm thử heading context bằng fixture

Tạo fixture nhỏ có các heading dễ phân biệt và body chứa marker riêng:

```markdown
# Quản lý vòng đời tài khoản

## Thu hồi quyền khi nhân viên nghỉ việc

OFFBOARDING_MARKER: Vô hiệu hóa tài khoản trong vòng 4 giờ.

## Lưu trữ nhật ký kiểm toán

AUDIT_MARKER: Lưu nhật ký tối thiểu 12 tháng.

## Khôi phục tài khoản

RESTORE_MARKER: Chỉ khôi phục sau khi có phê duyệt của quản lý.
```

Sau khi parse và split, kiểm tra mọi chunk có marker tương ứng đều giữ đúng `headingPath`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

@Test
void everyChunkRetainsItsSectionHeading() {
    List<Document> chunks = chunkingPipeline.ingestFixture("heading-boundaries.md");

    Document offboarding = chunks.stream()
        .filter(doc -> doc.getText().contains("OFFBOARDING_MARKER"))
        .findFirst()
        .orElseThrow();

    assertThat(offboarding.getMetadata().get("headingPath"))
        .isEqualTo("Quản lý vòng đời tài khoản > Thu hồi quyền khi nhân viên nghỉ việc");
    assertThat(offboarding.getText()).contains("4 giờ");

    Document audit = chunks.stream()
        .filter(doc -> doc.getText().contains("AUDIT_MARKER"))
        .findFirst()
        .orElseThrow();

    assertThat(audit.getMetadata().get("headingPath"))
        .isEqualTo("Quản lý vòng đời tài khoản > Lưu trữ nhật ký kiểm toán");
}
```

Test cần mở rộng cho section dài tạo nhiều chunk. Không chỉ kiểm tra chunk đầu tiên; hãy xác nhận chunk thứ hai, thứ ba vẫn giữ cùng `sectionId` và `headingPath`, kể cả khi heading prefix không còn xuất hiện trong text sau khi token split.

## 16. Kiểm thử nội dung embedding thực tế

Một lỗi tinh vi là metadata đúng nhưng embedding input thiếu heading. Có thể bọc `EmbeddingModel` trong test bằng spy/fake để ghi nhận text được gửi đi:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void embeddingInputContainsHeadingContext() {
    RecordingEmbeddingModel recordingModel = new RecordingEmbeddingModel();
    embeddingPipeline.embed(chunks, recordingModel);

    assertThat(recordingModel.inputs())
        .anySatisfy(text -> {
            assertThat(text).contains("Thu hồi quyền khi nhân viên nghỉ việc");
            assertThat(text).contains("OFFBOARDING_MARKER");
        });
}
```

`RecordingEmbeddingModel` là fake do test tạo. Test này cần quan sát đúng formatter/embedding path mà production sử dụng. Nếu metadata được chuyển thành prefix ở một bước riêng, hãy test output sau formatter thay vì chỉ kiểm tra `Document.getMetadata()`.

## 17. Đánh giá retrieval theo heading và section

Sau khi sửa chunking, chạy lại query set có câu hỏi phụ thuộc heading:

| Query | Section mong đợi | Lỗi cần phát hiện |
|---|---|---|
| “Thời hạn vô hiệu hóa tài khoản sau khi nghỉ việc?” | Thu hồi quyền khi nhân viên nghỉ việc | Lấy nhầm thời hạn lưu audit log |
| “Nhật ký cần được giữ trong bao lâu?” | Lưu trữ nhật ký kiểm toán | Lấy nhầm thời hạn xử lý offboarding |
| “Ai được phép khôi phục tài khoản?” | Khôi phục tài khoản | Lấy đoạn thu hồi quyền do có từ khóa tài khoản |
| “Ngoại lệ cho quyền production nằm ở mục nào?” | Mục ngoại lệ của quyền production | Lấy section “Ngoại lệ” thuộc một hệ thống khác |

Đo các chỉ số:

- Heading/section metadata coverage: tỷ lệ chunk có heading path đúng.
- Heading-context coverage in embedding input: tỷ lệ chunk embedding có heading context theo policy.
- Cross-section contamination rate: tỷ lệ chunk chứa nội dung từ nhiều section không liên quan.
- Section retrieval accuracy: tỷ lệ query retrieve đúng section trong top K.
- Parent resolution success: tỷ lệ child chunk tìm được parent hợp lệ.
- Citation locator accuracy: citations trỏ về đúng section/trang/đoạn.

So sánh P@K/Recall@K trước và sau thay đổi chunking trên cùng query set và qrels. Nếu chunk IDs thay đổi do tái chia đoạn, hãy ánh xạ qrels sang section/document ổn định hoặc gán nhãn lại chunk mới; không so sánh trực tiếp ID cũ với ID mới.

## 18. Khi nào nên dùng heading path, parent summary hoặc sibling context?

| Cách bổ sung | Khi phù hợp | Chi phí/đánh đổi |
|---|---|---|
| Heading path trong text | Section ngắn hoặc cần semantic embedding nhận biết chủ đề | Tăng một ít token ở mỗi chunk |
| Heading path trong metadata | Cần filter, hiển thị, grouping và citations | Không tự tham gia embedding nếu formatter không dùng |
| Parent summary | Section dài, nội dung có quan hệ xuyên nhiều chunk | Cần tạo và cập nhật summary; có thể mất chi tiết |
| Parent section retrieval | Câu hỏi cần nhiều đoạn trong cùng mục | Có thể tăng context token đáng kể |
| Sibling chunk expansion | Câu trả lời cần câu trước/sau hoặc bảng bị chia | Cần dedup, giới hạn cửa sổ và tránh kéo nội dung không liên quan |

Có thể kết hợp: retrieve child chunk chính xác, lấy heading path và một hoặc hai sibling chunk, rồi thêm parent summary. Chọn số lượng theo token budget và loại query. Không mặc định đưa toàn bộ parent document vào prompt.

## 19. Cập nhật tài liệu và đồng bộ chunk hierarchy

Khi tài liệu thay đổi, heading path, section ID và chunk boundaries có thể thay đổi. Cần quản lý version:

1. Mỗi nguồn có `sourceVersion` hoặc content hash.
2. Chunk ID gắn với source version và section identity.
3. Khi section đổi nội dung, tái tạo child chunks và embedding của section đó.
4. Khi heading đổi nhưng body giữ nguyên, cập nhật heading metadata và embedding prefix nếu heading tham gia embedding.
5. Xóa hoặc đánh dấu inactive chunk/parent của version cũ theo quy trình index update.
6. Không để child chunk của version mới trỏ về parent version cũ.
7. Giữ mapping source locator để citations không trỏ sai heading sau khi tài liệu được sửa.

Nếu dùng stable section ID từ parser/authoring system, có thể giữ identity qua thay đổi nhỏ. Nếu không, dùng ID theo content/heading fingerprint và chấp nhận tạo section mới khi cấu trúc thay đổi đáng kể. Không chỉ dùng heading text làm ID vì tiêu đề có thể trùng.

## 20. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Chunk body không có tiêu đề | Làm phẳng rồi token split | Parse heading hierarchy trước khi split |
| Metadata có heading nhưng search vẫn nhầm | Heading không nằm trong embedding input | Thêm heading prefix hoặc formatter có chọn lọc |
| Chunk thứ hai trở đi mất heading trong text | Prefix chỉ nằm ở đầu section, overlap không đủ | Giữ headingPath metadata cho mọi chunk và bổ sung prefix sau split nếu cần |
| Metadata biến mất sau transformer | Tạo Document mới không copy metadata | Sao chép metadata hoặc dùng `mutate()`/adapter đúng API |
| Chunk trộn hai mục | Split toàn tài liệu thay vì từng section | Không split qua section boundary |
| Bảng không rõ ý nghĩa | Caption/header row tách khỏi bảng | Gắn caption/heading, lặp header row khi chia bảng |
| Retrieval đúng từ khóa nhưng sai mục | Hai section có từ ngữ giống nhau | Heading-aware embedding, section filter và reranker |
| Citation trỏ sai heading | Chỉ giữ source file, mất section locator | Lưu sectionId, headingPath, page/line locator |
| Parent-child lookup lấy sai phiên bản | Parent ID không gắn sourceVersion | Version hóa parent và child cùng nhau |
| Chunk quá dài khi thêm heading | Prefix được nối sau khi split mà không kiểm tra token | Tính token budget cho heading và body, revalidate chunk size |
| Overlap lớn làm index phình | Dùng overlap để bù thiếu cấu trúc | Giữ cấu trúc; chọn overlap nhỏ theo boundary và đo chi phí |

## 21. Quy trình xử lý sự cố

1. Chọn một query gây nhầm lẫn và xác định section đúng trong file gốc.
2. Đọc output của reader; kiểm tra heading, paragraph, table và locator còn đúng không.
3. Kiểm tra section grouping trước khi token splitting.
4. In ra text và metadata của mọi chunk trong section liên quan, theo thứ tự.
5. Kiểm tra chunk nào mang heading path và chunk nào chỉ có body.
6. Ghi nhận chính xác text gửi vào `EmbeddingModel` hoặc formatter tương ứng.
7. Kiểm tra vector store có lưu đủ `headingPath`, `sectionId`, `sourceVersion` và ACL metadata không.
8. Chạy query trực tiếp trên retriever, xem top K và group kết quả theo section.
9. Kiểm tra context cuối cùng gửi LLM; xác nhận heading/parent/sibling context còn nguyên.
10. Sửa đúng bước gây mất cấu trúc, rồi re-index các section bị ảnh hưởng.
11. Chạy regression tests và retrieval evaluation trên cùng query set.
12. Theo dõi heading coverage, section accuracy, locator accuracy và token cost sau triển khai.

## 22. Checklist phòng ngừa

- [ ] Reader giữ heading hierarchy hoặc có bước parser tạo section rõ ràng.
- [ ] Không làm phẳng cấu trúc trước khi xác định section boundary.
- [ ] Mỗi section có `sectionId` và `headingPath` ổn định trong source version.
- [ ] Token splitting diễn ra độc lập bên trong từng section.
- [ ] Mọi chunk con giữ `sourceId`, `sourceVersion`, `sectionId` và heading metadata.
- [ ] Heading path được đưa vào embedding text hoặc formatter nếu semantic search cần nó.
- [ ] Metadata bảo mật và source locator được sao chép qua mọi transformer.
- [ ] Bảng, hình, caption và code block giữ quan hệ với heading.
- [ ] Parent-child mapping dùng cùng source version và có test lookup.
- [ ] Chunk validation phát hiện thiếu heading/section metadata.
- [ ] Test xác nhận embedding input thực sự có heading context.
- [ ] Query set có câu hỏi dễ nhầm giữa các section tương tự.
- [ ] Qrels được cập nhật khi chunk IDs thay đổi.
- [ ] Re-index và invalidation xử lý cả parent lẫn child của version cũ.

Chia đoạn làm mất quan hệ giữa tiêu đề và nội dung thường do cấu trúc tài liệu bị làm phẳng trước khi splitter hoạt động. `TokenTextSplitter` tối ưu kích thước chunk theo token và có thể giữ metadata của `Document` đầu vào, nhưng nó không thay thế parser hiểu heading hierarchy. Hãy tạo section trước, gắn `headingPath`/`sectionId` vào từng section, chia token trong phạm vi section và xác minh heading có mặt trong embedding input hoặc metadata dùng khi dựng context. Khi cần ngữ cảnh rộng, parent-child retrieval và sibling expansion có thể bổ sung thông tin mà vẫn giữ giới hạn token. Kiểm thử reader, splitter, embedding input, retrieval và citations theo cùng một fixture sẽ giúp phát hiện lỗi ngay tại bước làm mất quan hệ.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — ETL Pipeline and Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1.0 — Markdown Document Reader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_markdown)
- [Spring AI 2.1.0 — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_tokentextsplitter)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
