# Bảo toàn tiêu đề, bảng, danh sách và đoạn mã khi chia tài liệu

Khi nạp tài liệu Markdown hoặc tài liệu kỹ thuật vào hệ thống tìm kiếm ngữ nghĩa, việc chia văn bản theo số token có thể tạo ra những đoạn vừa giới hạn kích thước nhưng mất cấu trúc ban đầu. Một chunk có thể chứa các hàng cuối của bảng mà không còn tiêu đề cột, một mục danh sách bị tách khỏi câu dẫn, hoặc phần thân hàm không còn tên lớp và chữ ký phương thức. Khi đó, embedding vẫn được tạo thành công nhưng nội dung trở nên khó hiểu và kết quả truy xuất kém chính xác.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, chunking cần giữ được ngữ cảnh cấu trúc của tài liệu. Tiêu đề cho biết một đoạn thuộc chủ đề nào; bảng cần giữ quan hệ giữa tên cột và giá trị; danh sách cần giữ câu dẫn và quan hệ cha-con; đoạn mã cần giữ ngôn ngữ, tên symbol và ranh giới cú pháp. Spring AI cung cấp `MarkdownDocumentReader` và `TokenTextSplitter` để hỗ trợ pipeline, còn những quy tắc đặc thù cho bảng hoặc mã nguồn cần được thiết kế theo cấu trúc dữ liệu thực tế.

## 1. Vì sao cấu trúc tài liệu quan trọng?

Tài liệu không phải là một chuỗi ký tự đồng nhất. Các khối nội dung có hình thức và ý nghĩa khác nhau:

- **Tiêu đề:** xác định chủ đề, phạm vi và thứ bậc của phần nội dung.
- **Bảng:** biểu diễn quan hệ giữa header, hàng và cột; một giá trị riêng lẻ thường không đủ nghĩa nếu thiếu tên cột.
- **Danh sách:** biểu diễn các bước, lựa chọn hoặc quan hệ phân cấp; câu dẫn thường cung cấp điều kiện áp dụng cho toàn bộ các mục.
- **Đoạn mã:** có cú pháp, phạm vi khối, ngôn ngữ, tên lớp/hàm và quan hệ phụ thuộc giữa các dòng.
- **Đoạn văn và trích dẫn:** cần giữ câu hoàn chỉnh, nguồn và ngữ cảnh của phần đang giải thích.

Ví dụ, nếu chunk chỉ còn dòng `| 30 | 5 |`, người đọc không biết các số này là thời gian chờ, số lần thử hay số lượng bản ghi. Nếu chunk chỉ chứa `return vectorStore.similaritySearch(request);`, người đọc không biết đoạn mã thuộc service nào và `request` được tạo ra với điều kiện gì.

Một chunk hữu ích cần trả lời được ít nhất ba câu hỏi: nó đang nói về chủ đề gì, các thành phần trong chunk liên hệ với nhau ra sao, và nội dung đó xuất phát từ tài liệu hoặc vị trí nào. Những thông tin này có thể nằm trong chính văn bản chunk, metadata hoặc cả hai. Với thông tin cần ảnh hưởng đến embedding, nên đưa ngữ cảnh quan trọng vào phần văn bản được embed thay vì chỉ lưu ở metadata.

## 2. Nguyên tắc chia tài liệu có cấu trúc

Có thể áp dụng các nguyên tắc sau trước khi chọn kích thước chunk:

1. **Nhận diện khối trước khi chia token:** xác định heading, paragraph, table, list, blockquote và fenced code block.
2. **Giữ nguyên khối nhỏ:** nếu một bảng, mục danh sách hoặc đoạn mã đủ ngắn, giữ nó trong một chunk.
3. **Chia theo ranh giới ngữ nghĩa:** khi khối quá lớn, chia theo hàng bảng, mục danh sách, đoạn văn, hàm hoặc lớp thay vì cắt ở vị trí token bất kỳ.
4. **Bổ sung ngữ cảnh cha:** lặp lại đường dẫn tiêu đề, câu dẫn hoặc tên symbol cần thiết trong mỗi chunk con.
5. **Giữ provenance:** lưu nguồn, số trang/dòng, ID tài liệu, loại khối và phiên bản parser trong metadata.
6. **Đo lại chất lượng:** kiểm tra chunk thực tế và đánh giá retrieval sau khi thay đổi quy tắc.

Không phải mọi cấu trúc đều cần xử lý giống nhau. Bảng thường cần lặp lại header khi chia; danh sách cần giữ câu dẫn và nhóm mục con; code block cần giữ cú pháp và tên symbol. Một splitter token tổng quát không tự hiểu các quy tắc này.

## 3. Giữ tiêu đề và đường dẫn heading

Tiêu đề Markdown biểu diễn cấu trúc phân cấp. Ví dụ:

```markdown
# Triển khai ứng dụng

## Cấu hình cơ sở dữ liệu

### Kết nối PostgreSQL

Ứng dụng dùng datasource để kết nối PostgreSQL.
```

Đoạn văn cuối cùng có ý nghĩa đầy đủ hơn khi được gắn với đường dẫn `Triển khai ứng dụng > Cấu hình cơ sở dữ liệu > Kết nối PostgreSQL`. Nếu chỉ giữ nội dung câu văn, embedding có thể thiếu chủ đề; nếu chỉ giữ heading trong metadata, hiệu quả phụ thuộc vào việc metadata có được đưa vào chuỗi embedding hay không.

Với `MarkdownDocumentReader`, Spring AI chuyển Markdown thành các `Document`; heading được đưa vào metadata, còn paragraph trở thành content. Ứng dụng nên chuẩn hóa thông tin heading mà reader trả về thành một trường như `heading_path`, rồi dùng formatter hoặc bước tiền xử lý để đưa đường dẫn đó vào phần văn bản embedding.

Ví dụ cách thêm ngữ cảnh heading vào một đoạn đã được reader tạo ra:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

String headingPath = "Triển khai ứng dụng > Cấu hình cơ sở dữ liệu > Kết nối PostgreSQL";
String paragraph = "Ứng dụng dùng datasource để kết nối PostgreSQL.";

Document chunk = new Document(
    "Chủ đề: " + headingPath + "\n\n" + paragraph,
    Map.of(
        "heading_path", headingPath,
        "block_type", "paragraph",
        "source", "deployment-guide.md"
    )
);
```

Đây là ví dụ tạo một `Document` sau bước phân tích heading. Trong pipeline thực tế, lấy heading từ metadata do reader trả về thay vì gán chuỗi cố định. Khi một section có nhiều chunk, mỗi chunk nên mang đường dẫn heading phù hợp để có thể được hiểu độc lập sau khi truy xuất.

Không nên đưa toàn bộ cây heading của tài liệu vào mọi chunk. Chỉ lặp lại đường dẫn từ heading cấp cao nhất có ý nghĩa đến section hiện tại; cách này cung cấp ngữ cảnh mà không làm tăng token quá mức.

## 4. Giữ bảng và quan hệ giữa header với hàng

Bảng Markdown thường có dạng:

```markdown
| Thành phần | Vai trò | Cấu hình |
|---|---|---|
| EmbeddingModel | Tạo vector | Model ID |
| VectorStore | Lưu và tìm kiếm | Backend, index |
| Document | Mang nội dung và metadata | Text, ID, metadata |
```

Nếu chia bảng theo một điểm bất kỳ, chunk có thể chỉ còn các hàng dữ liệu mà không có header. Khi đó, các giá trị `EmbeddingModel`, `Tạo vector` hoặc `Model ID` có thể bị tách rời khỏi quan hệ cột.

Để bảo toàn bảng:

- Giữ caption hoặc câu dẫn ngay trước bảng nếu nó giải thích phạm vi của bảng.
- Giữ header cùng các hàng trong một chunk khi bảng đủ ngắn.
- Nếu bảng quá dài, chia theo nhóm hàng và lặp lại header trong mỗi chunk con.
- Giữ nguyên cấu trúc hàng-cột, kể cả ô rỗng hoặc ô có nội dung nhiều dòng.
- Với bảng có nhiều tầng header hoặc ô gộp, chuyển sang biểu diễn có nhãn rõ ràng như `Cột: Giá trị` trước khi embedding.
- Lưu caption, số bảng, nguồn và số trang trong metadata để truy vết.

Ví dụ khi chuyển một hàng thành văn bản có nhãn:

```text
Bảng: Thành phần của pipeline Spring AI
Hàng 2
Thành phần: VectorStore
Vai trò: Lưu và tìm kiếm vector
Cấu hình: Backend, index
```

Biểu diễn này tốn thêm một ít token nhưng giúp mỗi giá trị giữ được tên cột tương ứng. Nếu bảng có vài trăm hàng, có thể tạo một chunk cho mỗi nhóm hàng liên quan, kèm header và caption lặp lại. Không nên chỉ cắt theo số ký tự vì một hàng có thể bị chia giữa hai chunk.

`MarkdownDocumentReader` hỗ trợ chuyển tài liệu Markdown thành `Document`, nhưng tài liệu API mô tả rõ heading, paragraph, code block, blockquote và horizontal rule; không nên giả định nó cung cấp mô hình bảng có cấu trúc cho mọi dạng Markdown. Với bảng quan trọng, hãy dùng parser Markdown/AST hoặc bước tiền xử lý riêng để nhận diện table block và chuyển đổi theo quy tắc của ứng dụng trước khi dùng splitter token.

## 5. Giữ danh sách và quan hệ cha-con

Danh sách thường có câu dẫn và các mục phụ thuộc vào câu dẫn đó:

```markdown
Để kết nối PGvector, cần chuẩn bị:

1. PostgreSQL đang hoạt động.
2. Extension vector đã được cài đặt.
3. Datasource và thông tin xác thực.
4. Cột vector có số chiều phù hợp với EmbeddingModel.
```

Nếu một chunk chỉ chứa `4. Cột vector có số chiều phù hợp...`, ý nghĩa vẫn có thể hiểu được nhưng mất bối cảnh rằng đây là điều kiện chuẩn bị PGvector. Với danh sách lồng nhau, tách một mục con khỏi mục cha còn có thể làm thay đổi ý nghĩa.

Quy tắc xử lý danh sách:

- Gắn câu dẫn vào chunk chứa các mục được câu dẫn giới thiệu.
- Giữ số thứ tự hoặc bullet nếu thứ tự là một phần ý nghĩa, ví dụ quy trình triển khai.
- Giữ mục cha cùng các mục con; nếu cần chia, lặp lại đường dẫn mục cha ở chunk con.
- Không tách một mục có nhiều dòng giải thích hoặc ví dụ thành nhiều chunk rời rạc khi chúng vẫn thuộc cùng một ý.
- Với danh sách quá dài, chia thành các nhóm mục hoàn chỉnh và lặp lại câu dẫn rút gọn.

Ví dụ chunk sau khi chuẩn hóa:

```text
Chủ đề: Chuẩn bị kết nối PGvector
Điều kiện 4: Cột vector phải có số chiều phù hợp với EmbeddingModel.
Lý do: PostgreSQL không thể lưu vector có kích thước khác với khai báo của cột vector.
```

Với danh sách các bước, có thể gắn metadata `list_id`, `list_type` và `step_number`; nhưng vẫn nên giữ câu dẫn và tên quy trình trong text nếu chúng cần giúp mô hình hiểu mục đích của từng bước.

## 6. Giữ đoạn mã và ngữ cảnh kỹ thuật

Đoạn mã có ranh giới cú pháp rõ ràng. Chia giữa khai báo phương thức và phần thân, giữa `if` và `else`, hoặc giữa một annotation và class mà annotation áp dụng có thể làm chunk khó hiểu hoặc gây diễn giải sai.

Ví dụ:

```java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Khi chia code block:

- Giữ fence và nhãn ngôn ngữ khi lưu nội dung Markdown, hoặc lưu `language` trong metadata nếu đã chuyển code sang văn bản thuần.
- Giữ package/import hoặc phần khai báo cần thiết để hiểu đoạn mã.
- Ưu tiên ranh giới class, method, function hoặc region được đánh dấu rõ ràng.
- Lặp lại tên class, tên method và đường dẫn file trong phần ngữ cảnh của mỗi chunk con.
- Không chia giữa một biểu thức, chuỗi, comment hoặc cấu trúc điều khiển nếu có thể chọn ranh giới cú pháp khác.
- Với code block ngắn, giữ nguyên toàn bộ block trong một `Document`.

Nếu một class quá dài, có thể tạo chunk theo từng method, thêm chữ ký method, tên class và các import/field liên quan. Nếu cần truy xuất quan hệ giữa các method, lưu thêm metadata như `symbol`, `class_name`, `file_path` và `parent_symbol`. Một chunk code chỉ chứa vài dòng lệnh mà thiếu tên symbol thường khó tìm bằng câu hỏi mô tả chức năng.

## 7. Đọc Markdown bằng MarkdownDocumentReader

Spring AI có `MarkdownDocumentReader` trong dependency `spring-ai-markdown-document-reader`. Reader này chuyển Markdown thành danh sách `Document`. Cấu hình cho phép quyết định code block và blockquote được ghép vào nội dung xung quanh hay tạo `Document` riêng, và có thể dùng horizontal rule để tạo ranh giới tài liệu.

Ví dụ cấu hình reader để tách code block thành `Document` riêng, giữ blockquote riêng và chia tại horizontal rule:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.markdown.MarkdownDocumentReader;
import org.springframework.ai.reader.markdown.config.MarkdownDocumentReaderConfig;
import org.springframework.core.io.Resource;

public class MarkdownIngestionService {

    private final Resource resource;

    public MarkdownIngestionService(Resource resource) {
        this.resource = resource;
    }

    public List<Document> read() {
        MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
            .withHorizontalRuleCreateDocument(true)
            .withIncludeCodeBlock(false)
            .withIncludeBlockquote(false)
            .withAdditionalMetadata("source", "developer-guide.md")
            .build();

        MarkdownDocumentReader reader = new MarkdownDocumentReader(resource, config);
        return reader.get();
    }
}
```

Theo cấu hình này, code block và blockquote được tạo thành các document riêng. Reader đưa heading vào metadata, paragraph thành content và giữ định dạng như inline code, list và text styling trong nội dung `Document`. Sau bước đọc, ứng dụng cần kiểm tra metadata heading thực tế, chuẩn hóa thành `heading_path` và bổ sung context vào content nếu cần trước khi embedding.

Lưu ý: tách code block thành document riêng không đồng nghĩa reader phân tích cú pháp Java thành class hoặc method. Nếu code block quá dài, vẫn cần một bước parser hoặc chunker hiểu cấu trúc ngôn ngữ để chia theo symbol.

## 8. Dùng TokenTextSplitter sau bước nhận diện cấu trúc

`TokenTextSplitter` là `DocumentTransformer` chia nội dung theo số token. Nó phù hợp để giới hạn kích thước chunk sau khi ứng dụng đã tạo các khối văn bản hợp lý. Nó có thể tìm điểm ngắt theo dấu câu, giữ separator, cấu hình encoding và overlap. Metadata của document gốc được sao chép sang các chunk tạo ra.

Ví dụ với cấu hình phù hợp văn bản tiếng Việt và tiếng Anh:

```java
import java.util.List;

import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.document.Document;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10000)
    .withKeepSeparator(true)
    .withPunctuationMarks(List.of('.', '?', '!', '\n', ';', ':', '。', '！', '？'))
    .build();

List<Document> chunks = splitter.apply(sectionDocuments);
```

Ví dụ trên dùng API builder của Spring AI 2.x. `chunkSize` là kích thước mục tiêu theo token; `chunkOverlap` là số token lặp lại từ cuối chunk trước ở đầu chunk sau. Overlap giúp giữ ngữ cảnh quanh ranh giới, nhưng làm tăng lượng token phải embedding và dung lượng lưu. Overlap phải không âm và nhỏ hơn chunk size.

`TokenTextSplitter` không phải parser cấu trúc. Nó không tự hiểu header của bảng, cấp cha của list hoặc cú pháp Java. Vì vậy, hãy chỉ áp dụng nó cho các khối văn bản đã được phân đoạn an toàn, hoặc dùng splitter tổng quát sau bước tiền xử lý mà ứng dụng đã bảo toàn cấu trúc. Với bảng/code block cần giữ nguyên, có thể bỏ qua splitter token nếu khối nằm trong giới hạn; nếu vượt giới hạn thì dùng splitter riêng theo hàng bảng hoặc symbol code.

Với tiếng Việt, cần cân nhắc cấu hình dấu câu vì bộ dấu mặc định của `TokenTextSplitter` chủ yếu gồm `.`, `?`, `!` và newline. Có thể bổ sung `;`, `:` và dấu câu tiếng Việt phù hợp với tài liệu. Dấu câu chỉ là gợi ý tìm điểm ngắt; nó không thay thế phân tích ngữ nghĩa hoặc cấu trúc.

## 9. Tổ chức metadata cho từng chunk

Metadata giúp tìm lại nguồn và hiểu loại chunk sau khi truy xuất. Một schema cơ bản có thể gồm:

| Metadata | Ý nghĩa |
|---|---|
| `source_id` | Định danh tài liệu nguồn |
| `source_revision` | Phiên bản hoặc hash nội dung nguồn |
| `chunk_id` | Định danh ổn định của chunk |
| `heading_path` | Đường dẫn heading từ phần cấp cao tới section hiện tại |
| `block_type` | `paragraph`, `table`, `list`, `code`, `blockquote`... |
| `page_number` / `start_line` / `end_line` | Vị trí chunk trong tài liệu nguồn |
| `language` | Ngôn ngữ tự nhiên hoặc ngôn ngữ lập trình |
| `symbol` / `class_name` | Tên symbol đối với code chunk |
| `chunking_version` | Phiên bản thuật toán và quy tắc chia |

Ví dụ tạo chunk bảng có metadata:

```java
Document tableChunk = new Document(
    "Bảng: Cấu hình thành phần\n" +
    "Thành phần: VectorStore\n" +
    "Vai trò: Lưu và tìm kiếm vector\n" +
    "Cấu hình: Backend, index",
    Map.of(
        "source_id", "spring-ai-guide",
        "chunk_id", "spring-ai-guide-table-02-row-01",
        "heading_path", "Spring AI > VectorStore",
        "block_type", "table",
        "table_id", "table-02",
        "row_start", 1,
        "row_end", 1
    )
);
```

`chunk_id` nên ổn định trong phạm vi một phiên bản nguồn và thuật toán chunking. Khi tài liệu hoặc quy tắc chia thay đổi, có thể tạo revision mới để tránh ghi đè nhầm chunk cũ. Không đưa thông tin nhạy cảm hoặc dữ liệu phân quyền vào text embedding nếu không cần thiết; vẫn phải áp dụng metadata filter ở tầng truy vấn.

## 10. Luồng xử lý đề xuất

Một pipeline cho tài liệu Markdown và tài liệu kỹ thuật có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Markdown hoặc tài liệu kỹ thuật] --> B[MarkdownDocumentReader / parser]
    B --> C[Nhận diện heading và block type]
    C --> D[Chuẩn hóa heading path và provenance]
    D --> E{Loại khối}
    E -->|Paragraph| F[TokenTextSplitter]
    E -->|List| G[Chia theo nhóm mục hoàn chỉnh]
    E -->|Table| H[Chia theo hàng, lặp header]
    E -->|Code| I[Giữ block hoặc chia theo symbol]
    F --> J[Bổ sung metadata chunk]
    G --> J
    H --> J
    I --> J
    J --> K[Kiểm tra kích thước và cấu trúc]
    K --> L[EmbeddingModel]
    L --> M[VectorStore]
```

Các bước cần giữ thông tin xuyên suốt:

1. **Đọc tài liệu:** giữ định dạng nguồn, tên file, revision và vị trí nếu reader cung cấp.
2. **Phân tích cấu trúc:** nhận diện heading, paragraph, list, table, code và blockquote.
3. **Chuẩn hóa context:** tạo `heading_path`, caption/câu dẫn và thông tin symbol.
4. **Chia theo loại khối:** dùng token splitter cho prose; dùng quy tắc riêng cho table, list và code.
5. **Kiểm tra chunk:** xác nhận không thiếu header, câu dẫn, tên symbol hoặc dấu đóng cấu trúc.
6. **Gắn metadata:** thêm source, chunk ID, block type và vị trí nguồn.
7. **Tạo embedding và lưu:** gọi `EmbeddingModel` hoặc `VectorStore` với cấu hình tương thích.

## 11. Kiểm thử khả năng bảo toàn cấu trúc

Không nên chỉ kiểm tra số lượng chunk hoặc việc API embedding trả về vector. Hãy tạo bộ tài liệu mẫu có đủ trường hợp khó:

- Heading nhiều cấp và section có tên gần giống nhau.
- Bảng dài, bảng có ô rỗng, bảng nhiều dòng và header nhiều tầng.
- Danh sách đánh số, danh sách bullet và danh sách lồng nhau.
- Code block ngắn, class dài, method dài và code có comment nhiều dòng.
- Tài liệu song ngữ hoặc có dấu câu tiếng Việt.
- Khối văn bản nằm sát ranh giới chunk và đoạn có overlap.

Các tiêu chí có thể kiểm tra:

1. Mỗi chunk có nguồn và `heading_path` phù hợp.
2. Chunk bảng có header tương ứng với các hàng dữ liệu.
3. Chunk danh sách giữ câu dẫn hoặc đường dẫn mục cha.
4. Chunk code có ngôn ngữ, tên file và symbol đủ để hiểu chức năng.
5. Không có chunk rỗng, chỉ chứa dấu phân cách hoặc metadata vô nghĩa.
6. Kích thước token nằm trong giới hạn cấu hình, trừ ngoại lệ được xử lý riêng có chủ đích.
7. Không mất, lặp hoặc đảo thứ tự nội dung khi chia và ghép lại.
8. Truy vấn kiểm thử có thể tìm đúng bảng, bước danh sách hoặc method được hỏi.

Nên lưu một số truy vấn mẫu như “VectorStore lưu những trường nào?”, “Bước nào phải cài extension vector?” hoặc “Phương thức nào thực hiện similarity search?”. Sau khi thay chunker, so sánh Recall@k, Precision@k, MRR/nDCG, độ trễ và chi phí embedding. Nếu số chunk tăng mạnh do lặp header hoặc overlap, cần xem lại cách tổ chức context.

## 12. Lỗi thường gặp và cách xử lý

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Cắt bảng mà không lặp header | Giá trị không còn tên cột | Chia theo nhóm hàng và lặp header/caption |
| Tách list khỏi câu dẫn | Mục con thiếu điều kiện hoặc mục tiêu | Gắn câu dẫn và đường dẫn mục cha vào chunk |
| Cắt code theo token bất kỳ | Mất cú pháp hoặc quan hệ giữa khai báo và thân hàm | Tách theo class/method/symbol; giữ ngữ cảnh cần thiết |
| Chỉ lưu heading trong metadata | Heading không tham gia embedding nếu formatter loại metadata | Đưa heading path vào content embedding hoặc cấu hình formatter rõ ràng |
| Overlap quá lớn | Tăng chi phí và nhiều kết quả trùng lặp | Đo chất lượng và điều chỉnh overlap theo loại tài liệu |
| Dùng punctuation splitter cho mọi loại block | Dấu câu có thể nằm trong cú pháp, bảng hoặc code | Phân loại block trước khi áp dụng splitter tổng quát |
| Không lưu vị trí nguồn | Khó trích dẫn và cập nhật chunk | Lưu source ID, page/line và chunk ID |

## 13. Kết luận

Bảo toàn cấu trúc khi chia tài liệu giúp mỗi embedding giữ đủ ngữ cảnh để tìm kiếm chính xác. Hãy giữ heading path, chia bảng theo hàng và lặp header, giữ câu dẫn cùng nhóm mục danh sách, và chia code theo ranh giới cú pháp như class hoặc method. `MarkdownDocumentReader` hỗ trợ chuyển cấu trúc Markdown thành `Document`; `TokenTextSplitter` giúp giới hạn kích thước theo token sau khi đã xử lý ranh giới ngữ nghĩa. Kết hợp parser phù hợp, metadata provenance và bộ kiểm thử retrieval sẽ giúp pipeline Spring AI tạo chunk dễ hiểu, truy vết được và hữu ích cho tìm kiếm ngữ nghĩa.

## Tài liệu tham khảo chính thức

- [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Document Transformers — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/rag/etl/transformers.html)
- [Spring AI Markdown Document Reader](https://docs.spring.io/spring-ai/reference/integrations/document-readers/markdown.html)
- [Spring AI MarkdownDocumentReader API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/markdown/MarkdownDocumentReader.html)
