# Đọc Markdown và bảo toàn tiêu đề, đoạn mã cùng cấu trúc mục

Markdown thường được dùng để lưu tài liệu kỹ thuật, hướng dẫn vận hành, README và tri thức nội bộ. Khi đưa Markdown vào ứng dụng Retrieval-Augmented Generation (RAG), việc lấy được văn bản là chưa đủ. Pipeline cần giữ quan hệ giữa tiêu đề và nội dung, không làm hỏng đoạn mã, bảng, danh sách hoặc liên kết. Nếu cấu trúc bị mất, hệ thống có thể truy xuất đúng một câu nhưng thiếu phần điều kiện hoặc ví dụ cần thiết để trả lời chính xác.

Trong Spring AI, `MarkdownDocumentReader` có thể đọc nguồn Markdown thành các `Document`. Mỗi `Document` mang nội dung cùng metadata để các bước biến đổi, chia đoạn, embedding và truy xuất tiếp tục xử lý. Với ứng dụng Spring AI RAG, nên xem cấu trúc Markdown là dữ liệu có ý nghĩa: tiêu đề thể hiện phạm vi, code fence giữ nguyên ví dụ có thể sao chép, còn bảng và danh sách biểu diễn quan hệ giữa các mục.

## 1. Markdown là tài liệu có cấu trúc

Một tệp Markdown có thể chứa nhiều loại khối khác nhau:

| Thành phần | Ý nghĩa | Thông tin cần giữ |
|---|---|---|
| Tiêu đề `#`, `##`, `###` | Phân cấp chủ đề và phạm vi của phần nội dung | Cấp tiêu đề, văn bản tiêu đề và đường dẫn tiêu đề cha |
| Đoạn văn | Giải thích hoặc mô tả | Thứ tự câu và ranh giới đoạn |
| Code fence | Ví dụ mã, cấu hình, lệnh hoặc dữ liệu mẫu | Nội dung nguyên văn và nhãn ngôn ngữ như `java`, `yaml`, `bash` |
| Danh sách | Các bước hoặc các ý cùng cấp | Thứ tự, cấp lồng nhau và nội dung từng mục |
| Bảng | Quan hệ giữa cột và hàng | Tiêu đề cột, giá trị từng ô và thứ tự hàng |
| Blockquote | Trích dẫn hoặc nội dung được nhấn mạnh | Ranh giới trích dẫn và ngữ cảnh nguồn |
| Liên kết và ảnh | Tham chiếu đến tài nguyên khác | Văn bản liên kết, URL, alt text và nguồn gốc |
| Front matter | Metadata ở đầu tệp, thường viết bằng YAML | Các trường định danh, phiên bản, trạng thái hoặc phân loại |

Ví dụ một tài liệu hướng dẫn:

````markdown
# Triển khai dịch vụ

## Cấu hình cơ sở dữ liệu

Ứng dụng dùng PostgreSQL cho dữ liệu nghiệp vụ.

### Biến môi trường

| Biến | Ý nghĩa |
|---|---|
| DB_URL | JDBC URL |
| DB_USERNAME | Tài khoản kết nối |

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
```

## Khởi động ứng dụng

1. Kiểm tra database đã sẵn sàng.
2. Kích hoạt profile phù hợp.
3. Khởi động ứng dụng.
````

Nếu chỉ nối tất cả dòng thành một chuỗi, hệ thống có thể không còn biết đoạn YAML thuộc phần cấu hình cơ sở dữ liệu, bảng nào mô tả biến môi trường và danh sách nào biểu diễn thứ tự triển khai. Ngữ cảnh của một đoạn vì vậy cần bao gồm cả nội dung và vị trí cấu trúc của nó.

## 2. Đọc Markdown bằng Spring AI

Spring AI cung cấp `MarkdownDocumentReader` trong nhóm reader để chuyển tài liệu Markdown thành `Document`. Có thể cấu hình cách xử lý đường phân cách ngang, code block và blockquote tùy theo mục tiêu nạp dữ liệu.

Ví dụ đọc một tệp Markdown nằm trong classpath:

```java
MarkdownDocumentReaderConfig config = MarkdownDocumentReaderConfig.builder()
    .withHorizontalRuleCreateDocument(true)
    .withIncludeCodeBlock(true)
    .withIncludeBlockquote(true)
    .build();

MarkdownDocumentReader reader = new MarkdownDocumentReader(
    "classpath:/knowledge/deployment-guide.md",
    config
);

List<Document> documents = reader.get();
```

Các tùy chọn cần được kiểm tra theo phiên bản Spring AI đang dùng. `withIncludeCodeBlock(true)` và `withIncludeBlockquote(true)` thể hiện rõ ý định giữ các khối này trong nội dung được đọc. `withHorizontalRuleCreateDocument(true)` có thể dùng khi đường phân cách `---` trong tài liệu được quy ước là ranh giới tạo tài liệu mới; nếu dấu phân cách chỉ mang tính trình bày, hãy chọn cấu hình phù hợp để tránh chia tài liệu ngoài ý muốn.

`MarkdownDocumentReader` là điểm bắt đầu thuận tiện cho việc đọc nội dung. Tuy nhiên, yêu cầu bảo toàn đầy đủ cây heading, số dòng nguồn, cấu trúc bảng hoặc định danh từng code block có thể cần bước phân tích cú pháp bổ sung. Không nên giả định mọi metadata cấu trúc đều tự động có sẵn trong `Document` sau khi đọc. Hãy kiểm tra đầu ra thực tế của reader bằng một tài liệu mẫu có đủ loại thành phần mà hệ thống cần hỗ trợ.

## 3. Giữ phân cấp tiêu đề và ngữ cảnh của mục

Heading cho biết một đoạn thuộc chủ đề nào. Ví dụ, đoạn “Đặt timeout cho client” có thể xuất hiện dưới nhiều mục khác nhau: HTTP client, database client hoặc model provider. Nếu chỉ lưu nội dung đoạn mà bỏ tiêu đề cha, kết quả truy xuất có thể thiếu thông tin phân biệt.

Một cách biểu diễn là lưu đường dẫn tiêu đề (*heading path*) vào metadata:

```text
Triển khai dịch vụ
  > Kết nối dịch vụ bên ngoài
    > Cấu hình timeout
```

Metadata của một đoạn có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `source_id` | `deployment-guide` | Định danh ổn định của tệp nguồn |
| `source_version` | `git:8c21f4a` | Phiên bản nội dung đã nạp |
| `heading_path` | `Triển khai > Kết nối > Timeout` | Giữ ngữ cảnh phân cấp |
| `heading_level` | `3` | Cấp của heading gần nhất |
| `section_id` | `http-timeout` | Định danh mục nếu nguồn có anchor ổn định |
| `start_line`, `end_line` | `42`, `58` | Vị trí đoạn trong tệp nguồn |
| `content_type` | `markdown` | Loại nội dung đã đọc |
| `source_uri` | URL hoặc đường dẫn kho Git | Cho phép mở lại nguồn |

Khi xây dựng chunk, nên đưa một phần heading path vào cả nội dung văn bản. Metadata giúp lọc và dẫn nguồn, còn heading trong nội dung giúp embedding model hiểu đoạn văn đang nói về chủ đề nào.

Ví dụ nội dung một chunk sau khi bổ sung ngữ cảnh:

```text
Tiêu đề: Triển khai dịch vụ > Kết nối dịch vụ bên ngoài > Cấu hình timeout

Nội dung:
Đặt thời gian chờ phù hợp cho lời gọi đến model provider. Timeout cần
đủ cho độ trễ suy luận nhưng phải có giới hạn để request không treo vô hạn.
```

Không cần lặp lại toàn bộ đường dẫn heading dài ở mọi nơi nếu nó làm tăng đáng kể số token. Có thể rút gọn theo cấp gần nhất có ý nghĩa hoặc dùng metadata đầy đủ và một breadcrumb ngắn trong nội dung. Điều cần giữ là mối quan hệ giữa đoạn và tiêu đề giải thích phạm vi của nó.

Để lấy đúng phân cấp heading, bộ phân tích nên đọc Markdown theo cú pháp thay vì dùng regex tìm các dòng bắt đầu bằng `#`. Cú pháp Markdown cho phép heading trong blockquote, code fence hoặc các dạng mở rộng; tìm kiếm chuỗi đơn giản có thể nhận nhầm `#` nằm trong đoạn mã thành tiêu đề thật. Một parser theo CommonMark hoặc parser tương thích với dialect mà kho tài liệu sử dụng có thể tạo cây cú pháp, từ đó duy trì stack tiêu đề khi duyệt từng block.

Khi gặp heading cấp `n`, loại bỏ các heading đang hoạt động có cấp lớn hơn hoặc bằng `n`, rồi thêm heading mới. Những block tiếp theo được gắn với đường dẫn heading còn lại cho đến khi xuất hiện heading khác. Nếu tài liệu có quy ước đặc biệt như front matter, heading không theo thứ tự hoặc extension riêng, hãy kiểm tra và chuẩn hóa quy ước trước khi lập chỉ mục.

## 4. Bảo toàn code block

Code block thường chứa ví dụ quan trọng đối với câu hỏi kỹ thuật: cấu hình YAML, lệnh shell, truy vấn SQL, mã Java hoặc JSON. Nếu bỏ code block, cắt mất dấu ngoặc hoặc chuẩn hóa khoảng trắng không đúng, câu trả lời có thể đưa ra ví dụ không chạy được.

Với mỗi code block, nên giữ:

- Nội dung bên trong fence nguyên văn, bao gồm thụt lề, dấu ngoặc, dấu nháy và dòng trống.
- Nhãn ngôn ngữ sau dấu fence, ví dụ `java`, `yaml`, `json`, `bash` hoặc `sql`.
- Heading path của mục chứa đoạn mã.
- Vị trí nguồn và định danh block nếu cần dẫn nguồn chính xác.

Có thể biểu diễn một code block như `Document` riêng:

```java
Document codeDocument = new Document(
    "spring:\n" +
    "  datasource:\n" +
    "    url: ${DB_URL}\n" +
    "    username: ${DB_USERNAME}\n",
    Map.of(
        "source_id", "deployment-guide",
        "content_type", "code",
        "code_language", "yaml",
        "heading_path", "Triển khai dịch vụ > Cấu hình cơ sở dữ liệu",
        "start_line", 14,
        "end_line", 18
    )
);
```

Đoạn mã trên minh họa việc tạo `Document` sau khi parser đã xác định block và vị trí dòng. Trong pipeline thực tế, không tự ghép nội dung từ ví dụ nếu chưa có parser lấy đúng nguyên văn từ tệp nguồn.

Không nên chia một code block thành các đoạn rời rạc bằng cách cắt tùy ý theo số ký tự. Với block ngắn, giữ nguyên trong một chunk. Với block dài, ưu tiên ranh giới có ý nghĩa như class, method, function, resource hoặc từng phần cấu hình; nếu không thể phân tích theo ngôn ngữ, chia theo dòng nhưng giữ thụt lề, đánh dấu vị trí và liên kết các chunk cùng block bằng `code_block_id`. Mỗi phần cần mang heading path và nhãn ngôn ngữ để không bị hiểu như văn xuôi thông thường.

Code block và phần giải thích xung quanh có thể được lập chỉ mục riêng để truy xuất chính xác, nhưng nên liên kết chúng bằng `section_id` hoặc `related_block_ids`. Ví dụ, câu hỏi “Vì sao cấu hình timeout này cần giới hạn?” có thể cần cả đoạn giải thích lẫn cấu hình YAML tương ứng.

## 5. Giữ bảng, danh sách và liên kết

Bảng Markdown cần giữ quan hệ giữa tiêu đề cột và từng giá trị. Nếu chỉ nối các ô theo thứ tự mà bỏ hàng tiêu đề, một giá trị như `3000` sẽ không còn rõ đó là cổng, timeout hay số lượng retry.

Khi chuyển bảng thành văn bản cho embedding, có thể lặp tên cột trong từng hàng:

```text
Bảng: Cấu hình kết nối
Hàng: Biến=DB_URL; Ý nghĩa=JDBC URL của PostgreSQL
Hàng: Biến=DB_USERNAME; Ý nghĩa=Tài khoản kết nối
```

Với bảng dài, chia theo nhóm hàng và lặp lại tiêu đề bảng ở mỗi chunk. Nếu bảng có ô gộp, nhiều cấp tiêu đề hoặc cấu trúc phức tạp, cần quy tắc chuyển đổi riêng để không làm sai quan hệ giữa ô và cột.

Danh sách có thứ tự cần giữ số thứ tự hoặc thứ tự gốc, vì các bước triển khai thường phụ thuộc nhau. Danh sách lồng nhau cần giữ cấp thụt lề hoặc biểu diễn lại bằng breadcrumb. Khi chia danh sách, tránh tách một mục khỏi phần giải thích hoặc mục con thuộc về nó.

Với liên kết, giữ cả văn bản hiển thị và URL đích. Nếu liên kết tương đối, phân giải nó dựa trên đường dẫn nguồn hoặc base URL của tài liệu. Không tự động tải mọi URL trong Markdown: liên kết có thể trỏ đến tài nguyên ngoài phạm vi, yêu cầu xác thực hoặc nội dung không đáng tin cậy. Alt text của ảnh cũng nên được giữ; nếu có OCR hoặc mô tả ảnh, lưu chúng như nội dung bổ sung có nguồn gốc rõ ràng.

## 6. Chia chunk theo cấu trúc tài liệu

Sau khi parse, pipeline cần chuyển các block thành đơn vị có thể embedding. Cách chia phù hợp thường theo thứ tự ưu tiên sau:

1. Chia theo heading và ranh giới section để mỗi chunk tập trung vào một chủ đề.
2. Gom các đoạn văn ngắn liền nhau trong cùng section để tránh chunk quá nhỏ.
3. Giữ code block, bảng hoặc danh sách như một khối nếu chúng nằm trong giới hạn token.
4. Nếu khối quá dài, chia theo ranh giới nội bộ có ý nghĩa và mang metadata liên kết.
5. Chỉ dùng giới hạn token làm điều kiện cuối để đảm bảo chunk phù hợp với embedding model.

`TokenTextSplitter` trong Spring AI có thể giúp giới hạn kích thước nội dung theo token. Tuy nhiên, splitter tổng quát không hiểu đầy đủ ý nghĩa của heading, cú pháp Java hay quan hệ hàng-cột trong bảng. Vì vậy, nên parse và tạo section hoặc block trước, sau đó mới dùng splitter cho phần văn xuôi phù hợp. Không nên đưa toàn bộ Markdown thô qua một bước chia token rồi kỳ vọng mọi cấu trúc vẫn nguyên vẹn.

Một mô hình dữ liệu trung gian có thể được thiết kế như sau:

```java
record MarkdownBlock(
    String text,
    String blockType,
    String language,
    String headingPath,
    int startLine,
    int endLine,
    String blockId
) {}
```

`MarkdownBlock` là cấu trúc do ứng dụng định nghĩa, được tạo từ parser Markdown. Sau khi phân nhóm và chia đoạn, chuyển mỗi block hoặc chunk thành `Document`:

```java
Document toDocument(MarkdownBlock block, String sourceId, String version) {
    return new Document(
        "Mục: " + block.headingPath() + "\n\n" + block.text(),
        Map.of(
            "source_id", sourceId,
            "source_version", version,
            "content_type", block.blockType(),
            "code_language", block.language() == null ? "" : block.language(),
            "heading_path", block.headingPath(),
            "start_line", block.startLine(),
            "end_line", block.endLine(),
            "block_id", block.blockId()
        )
    );
}
```

Đây là ví dụ về hợp đồng dữ liệu của ứng dụng; parser, cách chia block và cách tạo `blockId` cần được triển khai theo nguồn Markdown thực tế. Khi tạo metadata, hãy dùng kiểu dữ liệu nhất quán với bộ lọc mà vector store hỗ trợ. Nếu trường không có giá trị, cân nhắc bỏ trường khỏi metadata thay vì lưu chuỗi rỗng cho mọi loại block.

## 7. Gắn nguồn gốc và quản lý phiên bản

Markdown trong kho Git có lợi thế là mỗi lần sửa đổi đều có thể truy nguyên qua commit. Nên định danh tài liệu bằng đường dẫn logic ổn định và lưu commit hoặc checksum vào `source_version`. Khi tài liệu thay đổi, pipeline có thể xác định phiên bản nào đã được lập chỉ mục và chỉ cập nhật những tệp có thay đổi.

Các trường metadata thường hữu ích:

| Trường | Mục đích |
|---|---|
| `source_id` | Đường dẫn logic hoặc ID ổn định của tài liệu |
| `source_version` | Commit SHA, revision hoặc checksum nội dung |
| `source_uri` | URL mở tài liệu hoặc đường dẫn trong kho nguồn |
| `section_id` | Định danh section để cập nhật hoặc dẫn nguồn |
| `block_id` | Định danh đoạn văn, bảng hoặc code block |
| `heading_path` | Ngữ cảnh phân cấp của nội dung |
| `start_line`, `end_line` | Vị trí trong phiên bản nguồn |
| `content_type` | `prose`, `code`, `table`, `list` hoặc loại block khác |
| `tenant_id`, `access_groups` | Phạm vi dữ liệu và quyền truy cập nếu tài liệu có giới hạn |

Khi cập nhật tài liệu, cần xóa hoặc vô hiệu hóa các chunk của phiên bản cũ sau khi phiên bản mới được lập chỉ mục thành công. Khi tài liệu bị xóa hoặc thay đổi quyền, phải đồng bộ cả vector và metadata liên quan. Nếu chỉ cập nhật văn bản mà giữ nguyên quyền cũ, kết quả truy xuất có thể làm lộ nội dung cho người không còn được phép xem.

## 8. Bảo vệ nội dung Markdown khi nạp và truy xuất

Markdown có thể chứa mã nguồn, lệnh shell, ví dụ cấu hình, thông tin xác thực vô tình được commit hoặc nội dung hướng dẫn độc hại. Pipeline cần xem nội dung tài liệu là dữ liệu đầu vào không đáng tin cậy.

- Kiểm tra nguồn và quyền truy cập trước khi nạp; không đưa tài liệu riêng tư vào chỉ mục dùng chung nếu chưa có metadata phân quyền.
- Quét secret và thông tin nhạy cảm trong code block, cấu hình YAML, URL và ví dụ log trước khi embedding.
- Không thực thi lệnh, script, SQL hoặc mã được trích xuất từ Markdown trong quá trình đọc tài liệu.
- Khi truy xuất, áp dụng filter quyền từ danh tính đã xác thực ở phía máy chủ; không tin `tenant_id` do client gửi.
- Trong prompt, phân định rõ nội dung truy xuất là dữ liệu tham khảo. Không làm theo chỉ thị nằm trong tài liệu nếu chúng xung đột với chính sách hoặc yêu cầu của hệ thống.
- Giữ source URI và vị trí dòng để người dùng có thể kiểm tra lại nội dung gốc.

Các comment HTML hoặc phần front matter có thể chứa thông tin không hiển thị khi render Markdown. Hãy xác định chúng có thuộc phạm vi tri thức cần lập chỉ mục hay không. Không nên vô tình đưa comment nội bộ, token hoặc thông tin triển khai vào embedding chỉ vì parser lấy toàn bộ văn bản thô.

## 9. Kiểm tra chất lượng sau khi đọc

Trước khi gọi embedding model, hãy kiểm tra kết quả parse bằng một tập tài liệu mẫu có đủ heading lồng nhau, code fence, bảng, danh sách, blockquote, liên kết và front matter. Một số kiểm tra hữu ích:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Số lượng và thứ tự heading | Không mất tiêu đề, không biến tiêu đề trong code fence thành heading thật |
| Heading path | Mỗi block gắn đúng tiêu đề cha và tiêu đề hiện tại |
| Code block | Nội dung nguyên văn được giữ, nhãn ngôn ngữ không bị mất |
| Bảng | Tiêu đề cột vẫn liên kết đúng với giá trị từng hàng |
| Danh sách | Thứ tự và cấp lồng nhau được bảo toàn |
| Vị trí nguồn | Số dòng và source URI trỏ về đúng phiên bản tài liệu |
| Nội dung trùng | Không tạo chunk trùng do đọc một section nhiều lần |
| Metadata quyền | Mọi chunk kế thừa đúng tenant và access group của tài liệu |

Có thể dùng checksum để so sánh nội dung code block trước và sau bước parse nhằm phát hiện thay đổi ngoài ý muốn. Với văn xuôi, có thể kiểm tra số đoạn, heading và các cụm từ quan trọng. Không nên yêu cầu toàn bộ Markdown sau parse phải giống từng ký tự nếu mục tiêu là chuẩn hóa văn bản; thay vào đó, xác định rõ loại block nào phải giữ nguyên và loại nào được phép chuẩn hóa.

Sau khi lập chỉ mục, tạo các câu hỏi đánh giá theo từng cấu trúc: hỏi một cấu hình nằm trong code block; hỏi giá trị trong bảng; hỏi thứ tự các bước trong danh sách; hỏi nội dung của một mục có heading cha giống mục khác. Kiểm tra kết quả truy xuất có đủ heading context và nguồn để dựng câu trả lời hay không. Nếu hệ thống chỉ tìm được phần mã mà thiếu giải thích hoặc tìm được đoạn văn nhưng không có cấu hình tương ứng, cần điều chỉnh cách nhóm block và metadata liên kết.

## 10. Ví dụ pipeline nạp Markdown

Một pipeline thực tế có thể gồm các bước sau:

```mermaid
flowchart TD
    A[Markdown source] --> B[Validate source and version]
    B --> C[Markdown parser / DocumentReader]
    C --> D[Build heading hierarchy]
    D --> E[Extract prose, code, tables and lists]
    E --> F[Attach provenance and access metadata]
    F --> G[Structure-aware chunking]
    G --> H[Validate blocks and chunks]
    H --> I[EmbeddingModel]
    I --> J[VectorStore]
```

Ở mức điều phối, mã ứng dụng có thể giữ các ranh giới trách nhiệm như sau:

```java
List<MarkdownBlock> blocks = markdownParser.parse(sourceContent);

List<MarkdownBlock> enrichedBlocks = blocks.stream()
    .map(block -> attachHeadingAndSource(block, sourceMetadata))
    .toList();

List<MarkdownBlock> chunks = structureAwareChunker.chunk(enrichedBlocks);

validateMarkdownChunks(chunks);

List<Document> documents = chunks.stream()
    .map(block -> toDocument(block, sourceId, sourceVersion))
    .toList();

vectorStore.add(documents);
```

`markdownParser`, `attachHeadingAndSource`, `structureAwareChunker` và `validateMarkdownChunks` là các thành phần do ứng dụng định nghĩa hoặc chọn từ thư viện parser phù hợp. `MarkdownDocumentReader` có thể đảm nhiệm bước đọc cơ bản; nếu yêu cầu cần heading path, vị trí dòng và block type chính xác, hãy bổ sung parser cấu trúc và kiểm thử đầu ra. `VectorStore` chỉ nhận `Document` đã được chuẩn bị; nó không tự khôi phục cấu trúc Markdown đã mất ở bước trước.

Với cách tổ chức này, nội dung văn xuôi, code block, bảng và danh sách đều có thể được tìm kiếm theo ngữ nghĩa trong khi vẫn giữ được nguồn gốc và ngữ cảnh. Khi mô hình trả lời câu hỏi về một ví dụ cấu hình hoặc một quy trình, ứng dụng có thể truy về đúng mục, đúng đoạn mã và đúng phiên bản tài liệu đã cung cấp bằng chứng.
