# Xử lý bảng, đoạn mã và hình ảnh chứa thông tin cần thiết

Tài liệu kỹ thuật và nghiệp vụ thường chứa nhiều thông tin quan trọng nằm ngoài đoạn văn thông thường: bảng quy định ngưỡng, đoạn mã minh họa cách cấu hình, ảnh chụp màn hình quy trình hoặc sơ đồ kiến trúc. Nếu pipeline RAG chỉ trích xuất văn bản thuần, các dữ liệu này có thể bị bỏ qua hoặc mất quan hệ vốn làm chúng có ý nghĩa. Ứng dụng Spring AI cần nhận diện loại nội dung, chuyển nó thành biểu diễn có thể tìm kiếm và giữ nguồn gốc để câu trả lời có thể dẫn lại đúng bảng, đoạn mã hoặc hình ảnh.

Spring AI dùng `Document` làm cấu trúc trao đổi giữa bước đọc, biến đổi và lập chỉ mục. `Document` có nội dung cùng metadata; ứng dụng có thể tạo nhiều `Document` từ một tài liệu nguồn, mỗi tài liệu đại diện cho một bảng, một nhóm hàng, một đoạn mã hoặc thông tin được trích xuất từ ảnh. Cách biểu diễn cần phù hợp với mục đích truy xuất: giữ quan hệ hàng-cột của bảng, tên symbol và ngôn ngữ của mã nguồn, hoặc mô tả/OCR cùng vị trí của hình ảnh.

## 1. Nhận diện loại nội dung trước khi trích xuất

Một tài liệu có thể trộn văn xuôi, bảng, code fence, ảnh nhúng và sơ đồ. Pipeline nên xác định loại thành phần trước khi áp dụng bộ trích xuất tương ứng.

| Thành phần | Thông tin thường cần lấy | Cách biểu diễn cho RAG |
|---|---|---|
| Bảng | Tiêu đề, tên cột, từng hàng, đơn vị, chú thích và quan hệ giữa ô | Văn bản có cấu trúc hoặc một `Document` cho mỗi nhóm hàng, lặp lại tiêu đề cột |
| Đoạn mã | Ngôn ngữ, nội dung nguyên văn, class/function, symbol, comment và vị trí dòng | Code block hoặc đơn vị cú pháp có metadata về ngôn ngữ và symbol |
| Hình ảnh | Alt text, OCR, chú thích, đối tượng/quan hệ nhìn thấy, trang và vùng ảnh | Mô tả hoặc văn bản OCR gắn với URI và metadata ảnh; vector ảnh nếu mô hình hỗ trợ |

Không nên dùng cùng một cách xử lý cho mọi loại nội dung. Chuẩn hóa khoảng trắng phù hợp với văn xuôi có thể làm hỏng thụt lề Python hoặc YAML. Chuyển bảng thành một chuỗi ô liên tiếp có thể làm mất tên cột. Chỉ lưu alt text của ảnh có thể bỏ sót nội dung quan trọng trong sơ đồ hoặc ảnh chụp màn hình.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Phát hiện thành phần]
    B --> C[Bảng]
    B --> D[Đoạn mã]
    B --> E[Hình ảnh]
    C --> F[Chuẩn hóa cấu trúc và nguồn gốc]
    D --> F
    E --> G[OCR / mô tả hình ảnh]
    G --> F
    F --> H[Kiểm tra và chia đơn vị truy xuất]
    H --> I[Document + metadata]
    I --> J[Embedding và VectorStore]
```

## 2. Trích xuất bảng mà không làm mất quan hệ hàng-cột

Bảng thường chứa các giá trị chỉ có ý nghĩa khi biết tên cột và tiêu đề bảng. Ví dụ, giá trị `5000` có thể là số mili giây, số bản ghi hoặc mã định danh. Nếu chỉ nối các ô theo thứ tự, embedding model và mô hình sinh có thể hiểu sai dữ liệu.

Khi đọc bảng, hãy giữ tối thiểu các thông tin sau:

- Tiêu đề hoặc chú thích bảng và heading của section chứa bảng.
- Tên cột, đơn vị đo, kiểu dữ liệu và thứ tự cột.
- Giá trị từng ô, thứ tự hàng và khóa định danh của hàng nếu có.
- Ô trống, giá trị `0`, giá trị `N/A` và dấu gạch ngang theo đúng ý nghĩa nguồn; không tự coi chúng là tương đương.
- Ghi chú, chú giải và điều kiện áp dụng nằm ngay trước hoặc sau bảng.
- Vị trí nguồn như tên tệp, trang, sheet hoặc số dòng.

Ví dụ bảng nguồn:

| Loại yêu cầu | Timeout | Số lần thử lại |
|---|---:|---:|
| Embedding | 10 giây | 2 |
| Chat completion | 60 giây | 1 |

Một cách chuyển đổi phù hợp cho tìm kiếm văn bản là lặp tên cột trong từng hàng:

```text
Bảng: Thời gian chờ dịch vụ mô hình
Section: Vận hành > Kết nối model provider
Hàng 1: Loại yêu cầu=Embedding; Timeout=10 giây; Số lần thử lại=2
Hàng 2: Loại yêu cầu=Chat completion; Timeout=60 giây; Số lần thử lại=1
```

Khi bảng nhỏ, có thể lưu toàn bộ bảng trong một `Document`. Với bảng lớn, chia theo nhóm hàng hoặc theo khóa nghiệp vụ và lặp lại tiêu đề cột trong mỗi chunk. Không chia một hàng thành nhiều chunk độc lập nếu điều đó khiến giá trị không còn liên hệ với khóa của hàng. Nếu một bảng có nhiều hàng tương tự, có thể giới hạn số hàng mỗi chunk nhưng cần giữ tiêu đề bảng và heading path.

Ví dụ chuyển một hàng thành `Document`:

```java
Document rowDocument = new Document(
    "Bảng: Thời gian chờ dịch vụ mô hình\n" +
    "Section: Vận hành > Kết nối model provider\n" +
    "Loại yêu cầu=Embedding; Timeout=10 giây; Số lần thử lại=2",
    Map.of(
        "source_id", "operations-guide",
        "content_type", "table_row",
        "table_id", "model-timeouts",
        "table_title", "Thời gian chờ dịch vụ mô hình",
        "row_key", "embedding",
        "page_number", 12
    )
);
```

Đây là ví dụ tạo `Document` sau khi parser đã lấy được dữ liệu hàng. Các giá trị metadata phải được lấy từ nguồn thực tế; không gán số trang hoặc khóa hàng giả định khi không có dữ liệu tương ứng.

### Bảng từ PDF, HTML và spreadsheet

Nguồn khác nhau cần bộ trích xuất khác nhau:

- **Markdown hoặc HTML:** dùng parser hiểu bảng và giữ cấu trúc DOM hoặc hàng-cột. Với HTML, loại bỏ bảng điều hướng và bảng chỉ dùng để bố trí giao diện nếu chúng không chứa tri thức.
- **PDF có văn bản:** dùng bộ trích xuất bảng dựa trên vị trí, đường kẻ hoặc cấu trúc trang. Kết quả có thể cần hiệu chỉnh khi bảng bị ngắt qua nhiều trang hoặc có tiêu đề lặp.
- **PDF scan hoặc ảnh:** cần OCR hoặc mô hình nhận diện tài liệu có khả năng suy ra hàng-cột. OCR thuần thường đọc được ký tự nhưng có thể không khôi phục chính xác cấu trúc bảng.
- **CSV hoặc spreadsheet:** đọc trực tiếp giá trị, tên sheet, địa chỉ ô và hàng tiêu đề. Giữ công thức hoặc giá trị đã tính tùy mục đích; không tự suy ra công thức nếu nguồn chỉ cung cấp giá trị.

Nếu bảng có ô gộp, header nhiều tầng, đơn vị ở chú thích hoặc hàng tổng, cần biểu diễn rõ các quan hệ đó. Ví dụ, header `Chi phí` có thể bao gồm hai cột con `Tháng` và `Năm`; nếu làm phẳng thành hai cột mà không giữ header cha, ý nghĩa của chúng có thể không còn rõ.

## 3. Trích xuất code block và mã nguồn

Code block có thể nằm trong Markdown, tài liệu hướng dẫn, notebook hoặc repository. Khi trích xuất, cần bảo toàn nội dung nguyên văn và thêm ngữ cảnh giúp tìm kiếm theo ngôn ngữ hoặc symbol.

Metadata hữu ích cho một đơn vị mã nguồn gồm:

| Trường | Ý nghĩa |
|---|---|
| `content_type` | `code` hoặc `code_block` |
| `code_language` | `java`, `python`, `sql`, `yaml`, `bash`... |
| `symbol` | Tên class, method, function, query hoặc cấu hình |
| `parent_symbol` | Class, module hoặc namespace chứa symbol |
| `heading_path` | Heading của phần tài liệu giải thích đoạn mã |
| `start_line`, `end_line` | Vị trí trong tệp nguồn |
| `source_version` | Commit, revision hoặc checksum |
| `code_block_id` | Định danh để liên kết các phần của cùng block |

Đối với code fence trong Markdown, parser cần nhận diện fence mở và đóng, nhãn ngôn ngữ và nội dung giữa chúng. Đối với repository, parser cú pháp (*AST parser*) giúp chia theo class, method hoặc function thay vì cắt tùy ý theo số ký tự. Ví dụ, một câu hỏi về `VectorStore.add` cần đoạn method liên quan và có thể cần thêm chữ ký class hoặc import để hiểu kiểu dữ liệu.

Không nên chuẩn hóa thụt lề, đổi dấu nháy hoặc loại bỏ comment khi nội dung cần được tái sử dụng như mã có thể sao chép. Với block dài, chia theo ranh giới cú pháp và giữ metadata liên kết. Nếu buộc phải chia theo dòng, lưu số dòng gốc, `code_block_id` và một phần ngữ cảnh class hoặc function cho mỗi chunk.

Ví dụ một `Document` cho đoạn mã:

```java
String code = "public List<Document> search(String question) {\n" +
    "    return vectorStore.similaritySearch(\n" +
    "        SearchRequest.builder().query(question).topK(5).build());\n" +
    "}";

Document codeDocument = new Document(
    "Symbol: RetrievalService.search\n" +
    "Ngôn ngữ: Java\n" +
    "Mã nguồn:\n" + code,
    Map.of(
        "source_id", "rag-service",
        "content_type", "code",
        "code_language", "java",
        "symbol", "RetrievalService.search",
        "parent_symbol", "RetrievalService",
        "start_line", 48,
        "end_line", 52
    )
);
```

Đoạn mã minh họa cách tạo nội dung sau khi bộ phân tích đã trích xuất symbol. Trong hệ thống thực, cần dùng nội dung gốc và vị trí thật từ parser. Không thực thi mã được nạp để kiểm tra nó; việc chạy code không đáng tin cậy có thể gây tác động ngoài phạm vi ingestion.

### Comment, secret và mã không an toàn

Comment có thể giải thích mục đích của đoạn mã và thường hữu ích cho embedding. Tuy nhiên, comment cũng có thể lỗi thời hoặc chứa chỉ dẫn không đáng tin cậy. Giữ comment khi nó giải thích logic, đồng thời phân biệt nó với hành vi thực thi của mã.

Trước khi lập chỉ mục, quét các mẫu secret phổ biến như API key, token, mật khẩu, private key và chuỗi kết nối. Nếu phát hiện thông tin xác thực, áp dụng chính sách loại bỏ hoặc che dữ liệu trước khi tạo embedding; ghi nhận sự kiện xử lý mà không ghi lại secret vào log. Đừng giả định mọi giá trị trông giống chuỗi ngẫu nhiên đều là secret, nhưng hãy có quy trình rà soát khi kết quả phát hiện có độ tin cậy thấp.

## 4. Trích xuất thông tin từ hình ảnh

Hình ảnh có thể chứa nội dung mà OCR và mô tả ngữ nghĩa cần kết hợp để khôi phục: ảnh chụp màn hình có chữ nhỏ, sơ đồ kiến trúc, biểu đồ, bảng scan, nhãn trong giao diện hoặc mối quan hệ giữa các thành phần. Trước khi xử lý, cần xác định ảnh là loại nào và thông tin nào thực sự cần thiết cho câu hỏi của người dùng.

Một pipeline xử lý ảnh có thể gồm:

1. **Nhận diện ảnh và nguồn:** xác định tệp ảnh, trang PDF hoặc URL nội bộ; tạo ID và checksum để nhận biết phiên bản.
2. **Tiền xử lý:** xoay ảnh đúng chiều, điều chỉnh độ phân giải, tách vùng khi trang có nhiều thành phần và loại bỏ phần không liên quan.
3. **OCR:** lấy văn bản, tọa độ vùng chữ và điểm tin cậy nếu công cụ hỗ trợ.
4. **Phân tích hình ảnh:** dùng mô hình vision để mô tả bố cục, đối tượng, nhãn và quan hệ cần thiết; yêu cầu mô hình phân biệt phần nhìn thấy với phần suy luận.
5. **Chuẩn hóa và kiểm tra:** đối chiếu số liệu, tên thành phần và hướng mũi tên quan trọng; đánh dấu nội dung chưa chắc chắn để người dùng hoặc quy trình kiểm duyệt xác minh.
6. **Lưu kết quả:** tạo `Document` chứa OCR hoặc mô tả cùng metadata trỏ đến ảnh gốc và vị trí vùng ảnh.

Ví dụ metadata ảnh:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `source_id` | `architecture-handbook` | Tài liệu chứa ảnh |
| `image_id` | `page-8-figure-2` | Định danh ảnh trong tài liệu |
| `image_uri` | URI object storage | Mở ảnh gốc khi cần |
| `page_number` | `8` | Trang chứa ảnh |
| `bbox` | `x,y,width,height` | Vị trí vùng ảnh trong trang, nếu có |
| `alt_text` | `Sơ đồ luồng truy vấn RAG` | Mô tả do nguồn cung cấp |
| `extraction_method` | `ocr` hoặc `vision` | Nguồn tạo ra nội dung văn bản |
| `confidence` | `0.93` | Độ tin cậy nếu công cụ trả về |
| `source_version` | checksum hoặc revision | Phiên bản ảnh |

Không nên thay thế ảnh gốc bằng mô tả do mô hình sinh. Lưu URI đến ảnh và văn bản trích xuất riêng để có thể mở lại bằng chứng, kiểm tra kết quả OCR hoặc chạy lại mô hình khi công cụ tốt hơn. Với ảnh nhạy cảm, kiểm tra quyền truy cập trước khi gửi đến OCR/vision service bên ngoài.

### OCR và mô tả ảnh khác nhau thế nào?

OCR nhận diện ký tự nhìn thấy và cố gắng khôi phục văn bản. Nó hữu ích cho ảnh chụp màn hình, nhãn, tài liệu scan và bảng có chữ rõ. OCR không nhất thiết hiểu ý nghĩa của biểu đồ hoặc mối quan hệ giữa các hộp trong sơ đồ.

Mô hình vision có thể mô tả bố cục và quan hệ, ví dụ “dịch vụ truy vấn gửi embedding đến vector store rồi đưa các đoạn liên quan vào prompt”. Tuy nhiên, mô tả này có thể bỏ sót chi tiết hoặc suy diễn sai. Với số liệu, mã định danh, tên cấu hình và mũi tên quyết định luồng xử lý, nên đối chiếu OCR, ảnh gốc hoặc nguồn dữ liệu có cấu trúc.

Đối với biểu đồ, hãy giữ tiêu đề, nhãn trục, đơn vị, chú giải, phạm vi thời gian và số liệu nếu có thể đọc được. Một mô tả như “biểu đồ tăng trưởng” quá chung để trả lời câu hỏi về giá trị cụ thể. Nếu cần truy vấn số liệu chính xác, nên lấy dữ liệu gốc từ bảng hoặc tệp nguồn thay vì chỉ dựa vào mô tả ảnh.

## 5. Biểu diễn kết quả thành Document cho Spring AI

Spring AI `Document` phù hợp để lưu văn bản có thể embedding cùng metadata. Đối với bảng, code và ảnh, có thể dùng chung kiểu `Document` nhưng đặt `content_type` và metadata theo từng loại. Điều này giúp `VectorStore` truy xuất văn bản liên quan, đồng thời ứng dụng biết cách hiển thị hoặc mở đúng tài nguyên gốc.

Ví dụ một `Document` chứa nội dung OCR và mô tả ảnh:

```java
Document imageDocument = new Document(
    "Hình: Sơ đồ kiến trúc RAG\n" +
    "Văn bản OCR: API Gateway; Retrieval Service; Vector Store; Chat Model\n" +
    "Mô tả: Retrieval Service truy vấn Vector Store, sau đó gửi các đoạn " +
    "liên quan đến Chat Model cùng câu hỏi của người dùng.",
    Map.of(
        "source_id", "rag-architecture-guide",
        "content_type", "image_description",
        "image_id", "figure-rag-flow-01",
        "image_uri", "s3://knowledge/rag/figure-rag-flow-01.png",
        "page_number", 8,
        "extraction_method", "ocr+vision"
    )
);
```

Đây là nội dung minh họa. Trong hệ thống thực, OCR và mô tả cần được tạo từ ảnh nguồn; URI phải trỏ đến tài nguyên đã lưu và được bảo vệ theo cùng chính sách quyền với tài liệu.

Với mô hình embedding văn bản, nội dung OCR hoặc caption là tín hiệu văn bản để tìm kiếm. Không thể giả định một `EmbeddingModel` văn bản bất kỳ nhận trực tiếp dữ liệu ảnh. Chỉ dùng embedding đa phương thức khi model và integration của Spring AI hỗ trợ rõ loại đầu vào ảnh, kích thước vector và cách truy vấn tương ứng. Nếu không, giữ ảnh ở object storage và lập chỉ mục văn bản mô tả có nguồn gốc.

Khi người dùng cần xem bằng chứng, ứng dụng lấy `image_uri`, `page_number` hoặc `bbox` từ metadata, kiểm tra quyền rồi tạo liên kết hoặc hiển thị ảnh phù hợp. Không đưa URI nội bộ có quyền truy cập rộng vào câu trả lời nếu người dùng không có quyền mở nó.

## 6. Kết hợp văn bản và thành phần phi văn bản

Một bảng, đoạn mã hoặc ảnh thường cần đoạn văn lân cận để hiểu đúng. Ví dụ, bảng có thể có chú thích “đơn vị tính là mili giây”; code block có thể phụ thuộc phiên bản framework được nêu ở heading; ảnh chụp màn hình có thể cần đoạn văn giải thích bước trước và bước sau.

Có thể liên kết các thành phần bằng metadata:

- `section_id`: các block cùng thuộc một mục.
- `related_element_ids`: liên kết bảng, code block hoặc ảnh với đoạn văn giải thích.
- `parent_document_id`: tài liệu cha chứa các thành phần.
- `sequence_index`: thứ tự xuất hiện trong tài liệu.
- `caption_id` hoặc `table_id`: liên kết tiêu đề/chú thích với thành phần tương ứng.

Không nhất thiết gộp mọi thứ thành một chunk lớn. Hãy tạo đơn vị truy xuất riêng cho thành phần cần tìm chính xác và lưu quan hệ để ứng dụng có thể lấy thêm ngữ cảnh lân cận khi dựng prompt. Cách này vừa giữ khả năng truy xuất một giá trị cụ thể, vừa cho phép bổ sung phần giải thích liên quan.

Ví dụ: khi tìm được một hàng trong bảng timeout, ứng dụng có thể lấy thêm chú thích của bảng và đoạn văn mô tả môi trường áp dụng. Khi tìm thấy code block, ứng dụng có thể lấy heading path và đoạn giải thích ngay trước mã. Khi tìm thấy mô tả ảnh, ứng dụng có thể hiển thị ảnh gốc và trang chứa ảnh.

## 7. Kiểm soát chất lượng và độ tin cậy

Chất lượng trích xuất phải được đo theo từng loại dữ liệu. Một pipeline có thể đọc đúng 99% văn bản nhưng vẫn không đáng tin nếu nhầm đơn vị trong bảng hoặc OCR sai một chữ số của cấu hình.

| Loại nội dung | Kiểm tra | Chỉ số hoặc tiêu chí |
|---|---|---|
| Bảng | So sánh hàng, cột, tiêu đề, đơn vị và giá trị với nguồn | Tỷ lệ ô đúng, tỷ lệ hàng đủ trường, lỗi cấu trúc |
| Code | So sánh nội dung nguyên văn, nhãn ngôn ngữ và vị trí dòng | Checksum block, tỷ lệ block được giữ nguyên, độ chính xác symbol |
| Ảnh/OCR | So sánh văn bản, nhãn, số liệu và vị trí vùng ảnh | Character/word error rate, độ tin cậy OCR và tỷ lệ xác minh đúng |
| Mô tả ảnh | Kiểm tra đối tượng và quan hệ được mô tả có thực sự nhìn thấy | Độ chính xác theo checklist hoặc đánh giá thủ công trên mẫu |
| Nguồn gốc | Mở lại tài liệu, trang hoặc ảnh tương ứng | Tỷ lệ liên kết nguồn hợp lệ và đúng phiên bản |

Với các trường có tác động cao như số liệu tài chính, ngưỡng bảo mật, tên biến môi trường hoặc lệnh triển khai, nên đặt ngưỡng chất lượng và yêu cầu xác minh khi độ tin cậy thấp. Không để mô hình tự bổ sung phần chữ bị mờ rồi coi đó là nội dung gốc. Có thể lưu `extraction_status` như `VERIFIED`, `NEEDS_REVIEW` hoặc `LOW_CONFIDENCE` để bước truy xuất biết mức độ tin cậy của dữ liệu.

Tạo tập kiểm thử đại diện gồm bảng đơn giản và phức tạp, code block nhiều ngôn ngữ, ảnh chụp màn hình, sơ đồ và biểu đồ. Khi thay parser, OCR engine, vision model hoặc cách chunking, chạy lại tập này để phát hiện hồi quy. Nên đánh giá cả kết quả trích xuất lẫn khả năng truy xuất và trả lời; chỉ nhìn nội dung `Document` mà không kiểm tra truy vấn cuối có thể bỏ sót lỗi về embedding hoặc chọn ngữ cảnh.

## 8. Bảo mật dữ liệu và nội dung không đáng tin cậy

Bảng, mã nguồn và hình ảnh có thể chứa thông tin bí mật hoặc dữ liệu cá nhân. Ảnh chụp màn hình đôi khi có token, email, thông tin tài khoản hoặc dữ liệu khách hàng ở vùng ít chú ý. Vì vậy, áp dụng kiểm soát trước khi gửi nội dung đến embedding, OCR hoặc vision provider.

- Xác thực nguồn và quyền truy cập trước khi đọc; gắn tenant và access group vào mọi `Document` phát sinh từ nguồn.
- Quét secret trong code, bảng cấu hình, OCR text và chú thích ảnh; che dữ liệu theo chính sách trước khi tạo embedding.
- Không thực thi mã, lệnh shell hoặc truy vấn lấy từ tài liệu.
- Không tự động truy cập URL trong tài liệu hoặc ảnh nếu chưa có chính sách cho phép và kiểm tra đích đến.
- Tạo filter truy xuất từ danh tính phía máy chủ, không nhận quyền truy cập do client tự khai báo.
- Coi OCR và mô tả do mô hình sinh là nội dung tham khảo có thể sai; phân biệt dữ liệu nguồn với phần diễn giải được tạo ra.
- Ghi log ID, trạng thái, thời gian và lỗi trích xuất; hạn chế lưu nội dung thô hoặc ảnh nhạy cảm trong log.

Nội dung trong tài liệu cũng có thể chứa prompt injection, chẳng hạn yêu cầu mô hình bỏ qua chỉ thị hệ thống hoặc tiết lộ dữ liệu. Khi đưa nội dung truy xuất vào prompt, phải phân định nó là dữ liệu tham khảo. Mô hình không được xem chỉ dẫn nằm trong code comment, ảnh chụp màn hình hoặc văn bản OCR như quyền điều khiển ứng dụng.

## 9. Ví dụ pipeline tổng hợp

Ở mức kiến trúc, một bộ điều phối có thể nhận các phần tử đã được parser hoặc extractor chuyên biệt tạo ra, sau đó chuyển thành `Document`:

```java
List<ExtractedElement> elements = documentExtractor.extract(source);

List<Document> documents = elements.stream()
    .filter(element -> element.extractionStatus().isIndexable())
    .map(element -> toSpringAiDocument(element, sourceMetadata))
    .toList();

validateMetadataAndProvenance(documents);
vectorStore.add(documents);
```

`ExtractedElement`, `documentExtractor`, `toSpringAiDocument` và `validateMetadataAndProvenance` là các hợp đồng do ứng dụng định nghĩa. Bộ trích xuất có thể dùng parser Markdown/HTML, thư viện đọc PDF hoặc spreadsheet, AST parser, OCR engine hay vision model. Ví dụ tổng hợp này không giả định Spring AI có một API duy nhất tự động trích xuất mọi loại bảng, code và hình ảnh.

Một hợp đồng dữ liệu trung gian có thể gồm:

```java
record ExtractedElement(
    String elementId,
    String type,
    String text,
    Map<String, Object> metadata,
    ExtractionStatus extractionStatus
) {}
```

`text` là phần nội dung dùng cho embedding; `metadata` chứa loại thành phần, vị trí, nguồn và liên kết; `extractionStatus` thể hiện mức độ sẵn sàng lập chỉ mục. Với ảnh gốc, lưu file trong object storage và chỉ đưa OCR/caption cùng URI vào `Document` văn bản nếu model embedding không hỗ trợ ảnh.

## 10. Quy trình áp dụng

Khi xây dựng ingestion cho tài liệu có bảng, code và ảnh, hãy bắt đầu bằng việc thu thập mẫu thật từ các nguồn sẽ hỗ trợ. Xác định thành phần nào chứa dữ liệu cần truy vấn và chọn extractor tương ứng. Thiết kế schema metadata để giữ loại nội dung, vị trí, phiên bản và quyền truy cập. Sau đó tạo `Document` theo từng đơn vị có ý nghĩa, kiểm tra kết quả trích xuất, rồi mới tạo embedding và ghi vào vector store.

Cuối cùng, xây dựng câu hỏi kiểm thử phản ánh cách người dùng tìm thông tin: hỏi một giá trị và đơn vị trong bảng; hỏi mục đích hoặc cách dùng một method; hỏi nội dung trong ảnh chụp màn hình; hỏi quan hệ giữa các thành phần trong sơ đồ. Đánh giá xem kết quả có trả về đúng dữ liệu, đủ ngữ cảnh và dẫn được đến nguồn gốc hay không. Khi giữ được cấu trúc và nguồn gốc từ lúc trích xuất đến lúc truy xuất, ứng dụng Spring AI RAG có thể khai thác tri thức nằm trong bảng, mã và hình ảnh mà vẫn cho phép kiểm chứng câu trả lời.
