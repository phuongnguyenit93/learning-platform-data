# Tích hợp Tika hoặc reader chuyên biệt theo loại tài liệu

Trong ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, bước đọc tài liệu quyết định nội dung nào thực sự đi vào kho tri thức. Một file có thể mở được nhưng phần văn bản trích xuất vẫn thiếu tiêu đề, đảo thứ tự cột, mất bảng hoặc không có nội dung nếu đó là PDF scan. Khi các lỗi này đi vào bước chunking và embedding, hệ thống có thể lập chỉ mục sai mà không phát hiện được nguyên nhân ở giai đoạn truy vấn.

Apache Tika phù hợp làm bộ đọc tổng quát cho nhiều định dạng tài liệu. Các reader chuyên biệt phù hợp khi cấu trúc của một loại nguồn cần được giữ chính xác hơn, chẳng hạn ranh giới trang của PDF, nội dung HTML sau khi loại bỏ phần điều hướng, hoặc dữ liệu bảng trong CSV và spreadsheet. Spring AI cung cấp mô hình `Document` cùng các reader và transformer để nối bước trích xuất với pipeline ingestion.

Bài học này tập trung vào cách chọn reader, tích hợp Tika và reader chuyên biệt, chuẩn hóa kết quả thành tài liệu nội bộ, rồi chuyển tiếp an toàn sang chunking và lập chỉ mục. Mục tiêu là giữ được nội dung và nguồn gốc đủ tin cậy để các bước retrieval, dẫn nguồn và đánh giá chất lượng hoạt động đúng.

## 1. Reader nằm ở đâu trong pipeline ingestion?

Reader nhận một nguồn dữ liệu và chuyển nội dung của nó thành dữ liệu có thể xử lý. Reader không chịu trách nhiệm quyết định tài liệu có được công bố hay người dùng nào được xem. Những quyết định đó thuộc use case quản lý tri thức và chính sách truy cập. Reader cũng không nên tự thực hiện chunking, embedding hoặc ghi vector store nếu mục tiêu là giữ từng bước có thể kiểm tra độc lập.

Một luồng ingestion thường có các bước:

1. Tiếp nhận tham chiếu đến tài liệu và xác minh quyền, nguồn, loại file.
2. Kiểm tra dung lượng, định dạng, checksum và các giới hạn an toàn.
3. Chọn reader theo MIME type, loại nguồn và yêu cầu giữ cấu trúc.
4. Trích xuất văn bản cùng metadata gốc.
5. Chuẩn hóa nội dung và kiểm tra chất lượng trích xuất.
6. Bổ sung metadata nghiệp vụ như `documentId`, tenant, phiên bản và trạng thái.
7. Chia nội dung thành chunk, tạo embedding và ghi vào vector store.

```mermaid
flowchart LR
    A[Nguồn tài liệu] --> B[Kiểm tra và nhận diện định dạng]
    B --> C{Chọn reader}
    C -->|Nhiều định dạng| D[Apache Tika]
    C -->|PDF có cấu trúc| E[PDF reader chuyên biệt]
    C -->|HTML hoặc dữ liệu có cấu trúc| F[Reader theo nguồn]
    D --> G[Document và metadata]
    E --> G
    F --> G
    G --> H[Chuẩn hóa và kiểm tra]
    H --> I[Chunking]
    I --> J[Embedding]
    J --> K[(Vector store)]
```

Tách reader khỏi các bước sau giúp nhóm phát triển biết lỗi nằm ở nhận diện định dạng, trích xuất, chuẩn hóa, chunking hay lập chỉ mục. Nếu một tài liệu không có văn bản sau khi đọc, hệ thống có thể đưa nó vào trạng thái cần OCR hoặc kiểm tra thủ công thay vì âm thầm tạo vector rỗng.

## 2. Apache Tika và reader chuyên biệt giải quyết vấn đề gì?

### 2.1. Apache Tika: lựa chọn tổng quát cho nhiều định dạng

Apache Tika là bộ công cụ nhận diện định dạng và trích xuất nội dung, metadata từ nhiều loại file. Tùy cấu hình parser và các module được cung cấp, Tika có thể xử lý những định dạng phổ biến như PDF, Microsoft Office, HTML, XML, văn bản thuần và nhiều định dạng khác.

Tika hữu ích khi:

- Ứng dụng nhận nhiều loại file do người dùng tải lên và không thể yêu cầu họ chuyển tất cả về một định dạng.
- Cần một điểm tích hợp chung để phát hiện loại file và trích xuất nội dung cơ bản.
- Nội dung văn bản là chính, không cần tái tạo chính xác bố cục hoặc cấu trúc nghiệp vụ phức tạp.
- Muốn có một phương án đọc mặc định trước khi bổ sung reader tối ưu cho từng nhóm tài liệu.

Tika không bảo đảm giữ nguyên ý nghĩa của bố cục. Việc trích xuất thành công không đồng nghĩa thứ tự đọc, bảng, cột, chú thích hoặc cấu trúc slide đã được tái tạo đúng. Một file PDF có hai cột có thể được đọc thành văn bản xen kẽ; bảng trong tài liệu có thể bị nối thành chuỗi khó hiểu. Với PDF scan chỉ chứa ảnh, cần một bước OCR phù hợp; parser PDF thông thường không thể tự tạo văn bản từ ảnh nếu không có OCR được cấu hình.

### 2.2. Reader chuyên biệt: giữ cấu trúc quan trọng của nguồn

Reader chuyên biệt được chọn khi cách tổ chức nội dung của một loại tài liệu có ý nghĩa với truy xuất hoặc dẫn nguồn. Ví dụ:

- PDF hướng dẫn kỹ thuật cần giữ số trang, tiêu đề mục hoặc thứ tự nội dung theo trang.
- PDF biểu mẫu có bảng và trường dữ liệu cần một bộ trích xuất hiểu bố cục.
- HTML từ website cần loại bỏ menu, quảng cáo, footer và chỉ giữ phần bài viết.
- CSV cần giữ tên cột và quan hệ giữa giá trị với từng dòng.
- Spreadsheet cần giữ tên sheet, địa chỉ ô, tiêu đề cột và kiểu dữ liệu.
- Email cần giữ người gửi, người nhận, thời điểm, tiêu đề và phần nội dung chính.

Reader chuyên biệt thường cho phép khai thác cấu trúc nguồn tốt hơn, nhưng phải được chọn và bảo trì theo định dạng thực tế. Một reader PDF tối ưu cho văn bản theo trang không nhất thiết xử lý tốt PDF scan hoặc biểu mẫu có bố cục phức tạp.

### 2.3. So sánh cách lựa chọn

| Tiêu chí | Apache Tika | Reader chuyên biệt |
|---|---|---|
| Phạm vi định dạng | Rộng, phù hợp làm mặc định | Thường tập trung vào một loại nguồn |
| Tốc độ tích hợp ban đầu | Thuận tiện khi có nhiều định dạng | Cần cấu hình hoặc phát triển theo loại nguồn |
| Kiểm soát cấu trúc | Phụ thuộc parser và định dạng | Có thể giữ trang, sheet, selector hoặc trường cụ thể |
| Bảng và bố cục phức tạp | Có thể mất quan hệ hoặc thứ tự | Có thể xử lý theo cấu trúc nguồn tốt hơn |
| Bảo trì | Quản lý phiên bản parser và module hỗ trợ | Quản lý từng reader và quy tắc theo định dạng |
| Cách dùng phù hợp | Fallback hoặc đọc văn bản tổng quát | Đường xử lý chính cho nguồn có yêu cầu cấu trúc rõ |

Không cần buộc mọi tài liệu đi qua cùng một reader. Có thể dùng Tika làm lựa chọn mặc định, sau đó định tuyến những loại tài liệu quan trọng sang reader chuyên biệt. Quyết định cần dựa trên chất lượng trích xuất đo được từ tài liệu thực tế.

## 3. Kết quả reader trong Spring AI: Document và metadata

Spring AI dùng `Document` để biểu diễn nội dung văn bản cùng metadata. Reader thường trả về một hoặc nhiều `Document`; một tài liệu nguồn có thể tạo ra một document lớn, nhiều document theo trang hoặc nhiều phần theo cấu trúc mà reader hỗ trợ.

Metadata là phần quan trọng của kết quả trích xuất. Nó cho phép ứng dụng xác định nội dung đến từ đâu, thuộc phiên bản nào và cần hiển thị nguồn ra sao. Những trường thường cần lưu gồm:

| Nhóm metadata | Ví dụ | Mục đích |
|---|---|---|
| Nhận diện nguồn | `documentId`, `sourceUri`, `fileName` | Liên kết chunk với tài liệu gốc |
| Định dạng | `mimeType`, `readerName`, `parserVersion` | Theo dõi cách tài liệu được đọc |
| Vị trí | `pageNumber`, `section`, `sheetName`, `rowRange` | Dẫn người dùng đến vị trí bằng chứng |
| Phiên bản | `documentVersion`, `checksum`, `modifiedAt` | Nhận biết tài liệu mới, cũ hoặc trùng lặp |
| Phân quyền | `tenantId`, `accessGroups`, `classification` | Áp dụng filter khi truy xuất |
| Vận hành | `ingestedAt`, `ingestionId` | Theo dõi lần nạp và xử lý sự cố |

Không phải reader nào cũng trả đủ các trường trên. Adapter cần ánh xạ metadata mà nguồn thực sự cung cấp, còn metadata nghiệp vụ phải được bổ sung từ hệ thống quản lý tài liệu đã xác thực. Không tự suy đoán `tenantId`, nhóm quyền hoặc phiên bản từ tên file do người dùng đặt.

Nếu reader trả về nhiều `Document`, cần giữ quan hệ giữa từng phần và tài liệu gốc. Ví dụ, mỗi trang PDF có thể là một document con với `documentId` giống nhau và `pageNumber` khác nhau. Khi chunking, metadata nguồn phải được sao chép hoặc hợp nhất có kiểm soát để từng chunk vẫn có thể dẫn về đúng trang.

## 4. Tích hợp Tika với Spring AI

Spring AI có reader tích hợp Tika trong nhóm document reader tương ứng của phiên bản framework. Khi sử dụng, cần thêm dependency Tika reader tương thích với Spring AI BOM đang dùng, đồng thời kiểm tra parser/module cần thiết cho các định dạng thực tế. Không nên lấy một phiên bản thư viện tùy ý từ ví dụ trên mạng rồi trộn với các module Spring AI khác phiên bản.

Một ví dụ tối giản về cách đọc tài liệu bằng Tika reader:

```java
Resource resource = new FileSystemResource(filePath);

TikaDocumentReader reader = new TikaDocumentReader(resource);
List<Document> documents = reader.get();

if (documents.isEmpty()) {
    throw new DocumentExtractionException("Không trích xuất được nội dung");
}
```

Đoạn mã minh họa cách khởi tạo reader với một `Resource` và lấy danh sách `Document`. Package, constructor, dependency và cấu hình parser cụ thể cần đối chiếu với phiên bản Spring AI được chọn. Ứng dụng thực tế nên gọi reader qua adapter nội bộ để mã nghiệp vụ không phải biết `TikaDocumentReader`.

Ví dụ adapter nội bộ:

```java
public interface SourceDocumentReader {
    boolean supports(DocumentSource source);

    List<ExtractedDocument> read(DocumentSource source);
}
```

Một adapter Tika có thể thực hiện các việc sau:

1. Mở `Resource` từ kho lưu trữ đã được ứng dụng kiểm soát.
2. Gọi Tika reader để nhận `Document`.
3. Kiểm tra kết quả rỗng, nội dung bất thường và metadata.
4. Chuyển `Document` sang kiểu `ExtractedDocument` nội bộ.
5. Bổ sung MIME type, tên reader và thông tin nguồn đã xác minh.
6. Trả kết quả cho ingestion pipeline.

Không nên để reader tự mở URL bất kỳ do người dùng gửi. Nếu nguồn là URL, tầng tiếp nhận cần kiểm tra scheme, hostname, địa chỉ mạng được phép và giới hạn tải xuống trước khi tạo `Resource`. Điều này giúp tránh việc tính năng nhập tài liệu trở thành đường truy cập các dịch vụ nội bộ ngoài ý muốn.

### 4.1. Cấu hình dependency và parser

Khi thêm Tika, cần kiểm tra ba lớp phụ thuộc:

- Module tích hợp Spring AI Tika reader đúng với phiên bản Spring AI của dự án.
- Apache Tika core và parser cần thiết cho các loại file được hỗ trợ.
- Các thư viện hệ thống hoặc công cụ ngoài nếu một parser cần chúng, ví dụ OCR engine cho tài liệu scan.

Nên quản lý phiên bản bằng BOM hoặc dependency management mà dự án đã chọn. Không cần thêm mọi parser của Tika nếu ứng dụng chỉ nhận một nhóm định dạng nhỏ; giảm dependency giúp thu hẹp bề mặt tấn công và tránh tải những thành phần không dùng.

Định dạng nhận diện từ nội dung file đáng tin cậy hơn phần mở rộng tên file. Nên kiểm tra MIME type và chữ ký file, đồng thời đặt giới hạn dung lượng, số trang hoặc thời gian xử lý. Tên file `.pdf` tự nó không chứng minh nội dung thực sự là PDF.

### 4.2. Chuẩn hóa nội dung sau Tika

Kết quả trích xuất thường cần một bước chuẩn hóa có kiểm soát:

- Chuẩn hóa xuống dòng và khoảng trắng nhưng giữ ranh giới đoạn văn.
- Loại header/footer lặp lại nếu chúng gây nhiễu cho retrieval.
- Giữ tiêu đề, danh sách và nhãn trường khi chúng giúp hiểu ngữ cảnh.
- Không xóa ký hiệu, mã lỗi, số hiệu điều khoản hoặc đơn vị đo lường.
- Gắn thông tin trang hoặc vị trí nếu parser cung cấp được.
- Ghi nhận cảnh báo khi văn bản có ký tự lỗi, bị cắt hoặc không có nội dung.

Tránh chuẩn hóa quá mạnh. Chẳng hạn, thay mọi chuỗi khoảng trắng bằng một dấu cách có thể làm mất cấu trúc cột; loại toàn bộ dấu câu có thể làm thay đổi mã định danh hoặc biểu thức kỹ thuật. Hãy giữ một bản nội dung trích xuất gốc ở vùng lưu trữ phù hợp để có thể đối chiếu khi kết quả retrieval bất thường.

## 5. Định tuyến sang reader chuyên biệt theo loại tài liệu

Trong hệ thống nhận nhiều định dạng, nên có một thành phần định tuyến reader. Thành phần này dùng thông tin nguồn, MIME type đã xác minh và yêu cầu trích xuất để chọn implementation phù hợp.

```mermaid
flowchart TD
    S[DocumentSource] --> V[Validate file và MIME]
    V --> R{Reader router}
    R -->|PDF văn bản theo trang| P[PDF page reader]
    R -->|PDF scan| O[OCR pipeline]
    R -->|HTML| H[HTML content reader]
    R -->|CSV hoặc spreadsheet| T[Tabular reader]
    R -->|DOCX/PPTX hoặc định dạng phổ biến| K[Tika reader]
    R -->|Không hỗ trợ| X[Quarantine hoặc từ chối]
    P --> N[Chuẩn hóa ExtractedDocument]
    O --> N
    H --> N
    T --> N
    K --> N
```

Router không nên chỉ dựa vào phần mở rộng file. Nó có thể kết hợp MIME type, nguồn gửi, cấu hình tenant và yêu cầu nghiệp vụ. Ví dụ, cùng là PDF nhưng tài liệu hướng dẫn có văn bản theo trang, hóa đơn scan và bản vẽ kỹ thuật cần chiến lược khác nhau.

Một hợp đồng reader nội bộ có thể được định nghĩa như sau:

```java
public interface SourceDocumentReader {
    boolean supports(DocumentDescriptor descriptor);

    ReaderResult read(DocumentDescriptor descriptor, Resource resource);
}

public record ReaderResult(
    List<ExtractedDocument> documents,
    String readerName,
    List<String> warnings
) {}
```

Một registry giữ danh sách reader và chọn implementation đầu tiên đáp ứng điều kiện. Nếu không có reader phù hợp, hệ thống trả lỗi `UNSUPPORTED_DOCUMENT_TYPE` hoặc đưa tài liệu vào hàng chờ xử lý thủ công. Không nên âm thầm dùng một reader không tương thích rồi coi kết quả là hợp lệ.

### 5.1. PDF: văn bản theo trang, bố cục và OCR

PDF có thể chứa văn bản thật, ảnh scan hoặc kết hợp cả hai. Reader PDF chuyên biệt thường hữu ích khi cần giữ ranh giới trang, vị trí hoặc cấu trúc đoạn. Trong Spring AI, các reader PDF theo trang hoặc theo đoạn có thể phù hợp hơn reader tổng quát cho một số nguồn; lựa chọn cụ thể phụ thuộc định dạng và phiên bản thư viện.

Với PDF scan, cần OCR để chuyển ảnh thành văn bản. Pipeline OCR nên giữ số trang và có thể giữ tọa độ vùng nhận diện nếu cần trích dẫn hoặc kiểm tra. Chất lượng OCR phụ thuộc độ phân giải, độ nghiêng, font, ngôn ngữ và chất lượng bản scan. Không nên đưa kết quả OCR có độ tin cậy thấp vào kho tri thức mà không đánh dấu.

Với PDF nhiều cột, bảng hoặc công thức, hãy kiểm tra thứ tự đọc và tính toàn vẹn của dữ liệu. Nếu nội dung là biểu mẫu hoặc hóa đơn, một bộ trích xuất trường chuyên biệt có thể phù hợp hơn việc coi toàn bộ trang là một đoạn văn. Những trường có cấu trúc nên được lưu thành dữ liệu có kiểu và liên kết đến trang/vùng nguồn.

### 5.2. HTML: trích xuất phần nội dung chính

HTML từ một website thường chứa menu, breadcrumb, quảng cáo, nút chia sẻ, footer và các thành phần không thuộc nội dung bài viết. Đưa toàn bộ DOM vào embedding có thể làm retrieval ưu tiên những cụm từ lặp lại trên mọi trang.

HTML reader nên:

- Giới hạn nguồn và kiểm tra URL trước khi tải.
- Phân tích DOM và chọn phần nội dung chính theo selector hoặc quy tắc của website.
- Giữ tiêu đề, heading, liên kết và cấu trúc danh sách cần thiết.
- Loại script, style, menu và nội dung điều hướng không liên quan.
- Lưu URL chuẩn, tiêu đề trang, thời điểm thu thập và trạng thái phiên bản.

Không thực thi JavaScript trong tài liệu chỉ để trích xuất nội dung nếu chưa có nhu cầu rõ ràng. Nếu cần render trang động, hãy dùng dịch vụ thu thập được kiểm soát, giới hạn domain và tài nguyên mạng.

### 5.3. CSV và spreadsheet: giữ quan hệ hàng/cột

CSV và spreadsheet là dữ liệu có cấu trúc. Nếu nối mọi ô thành một chuỗi văn bản, ý nghĩa của giá trị có thể mất đi vì không còn tên cột, sheet hoặc dòng tương ứng.

Reader dạng bảng nên giữ:

- Tên sheet hoặc tên bảng.
- Header và kiểu dữ liệu của cột.
- Số dòng hoặc phạm vi ô.
- Đơn vị đo lường và định dạng ngày tháng.
- Quan hệ giữa từng giá trị và tiêu đề cột.

Ví dụ, thay vì chỉ trích xuất `"Q3, 125000, 8.4%"`, nội dung nên giữ được ý nghĩa như `"Quý: Q3; Doanh thu: 125000 VND; Tỷ lệ hoàn thành: 8.4%"`. Khi bảng lớn, có thể tạo document theo nhóm dòng hoặc từng bản ghi, đồng thời lưu `sheetName`, `rowStart`, `rowEnd` và `sourceId` để dẫn nguồn.

Với bảng có công thức, cần xác định ứng dụng sử dụng giá trị đã tính, biểu thức hay cả hai. Không phải parser nào cũng tính lại công thức. Nếu giá trị hiển thị trong file phụ thuộc vào cache hoặc phần mềm bảng tính, cần ghi rõ giới hạn này.

### 5.4. DOCX, PPTX và các định dạng văn phòng

Tika là điểm khởi đầu thuận tiện cho việc trích xuất văn bản từ nhiều định dạng Office. Khi cấu trúc có ý nghĩa, reader chuyên biệt có thể giữ thêm tiêu đề, thứ tự slide, ghi chú, bảng hoặc metadata. Ví dụ, với slide thuyết trình, mỗi slide có thể là một đơn vị nội dung riêng kèm số slide và tiêu đề. Với tài liệu DOCX, cần giữ quan hệ giữa heading và đoạn văn để chunk không tách phần nội dung khỏi tiêu đề của nó.

Hãy kiểm tra các trường hợp có textbox, header/footer, ghi chú, bảng lồng nhau và nội dung được nhúng. Không giả định một file Office chỉ có một luồng văn bản đơn giản.

## 6. Chuẩn hóa các reader về một mô hình nội bộ

Mỗi reader có API và metadata khác nhau. Pipeline nên nhận một mô hình trung lập để tránh phụ thuộc vào chi tiết Tika, PDF parser hoặc HTML library.

Ví dụ mô hình nội bộ:

```java
public record ExtractedDocument(
    String text,
    Map<String, Object> sourceMetadata,
    String sourceId,
    String mimeType,
    String location
) {}

public record DocumentDescriptor(
    String sourceId,
    String fileName,
    String verifiedMimeType,
    long sizeInBytes
) {}
```

`sourceMetadata` chỉ nên chứa giá trị đã được xác minh và có thể tuần tự hóa. Không đưa object parser, stream, `Resource` hoặc thông tin xác thực vào metadata. Các trường quyền như tenant và access group cần được bổ sung từ hệ thống quản lý tài liệu sau khi kiểm tra quyền, không lấy trực tiếp từ nội dung do người dùng tải lên.

Khi chuyển sang Spring AI `Document`, có thể ánh xạ nội dung và metadata nội bộ sang `Document` ở một bước rõ ràng. Khi đó `Document` là dạng trao đổi của pipeline Spring AI, còn mô hình nội bộ giữ hợp đồng ổn định cho use case và các reader khác. Cách làm này giúp thay một thư viện đọc file mà không phải sửa logic nghiệp vụ.

Một tài liệu nguồn có thể tạo ra nhiều phần. Hãy duy trì một `sourceId` chung và một `location` riêng cho từng phần. Khi chunker tạo thêm chunk con, nó cần giữ cả hai cấp định danh: tài liệu gốc và vị trí cục bộ. Điều này giúp câu trả lời có thể dẫn đến trang PDF, slide, sheet hoặc nhóm dòng cụ thể.

## 7. Xử lý lỗi và chất lượng trích xuất

Đọc file không nên chỉ có hai trạng thái thành công/thất bại. Một số tình huống cần phân biệt:

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `UNSUPPORTED_DOCUMENT_TYPE` | Không có reader phù hợp | Từ chối hoặc đưa vào hàng chờ xử lý thủ công |
| `CORRUPTED_DOCUMENT` | File không đọc được hoặc cấu trúc lỗi | Ghi nhận lỗi và yêu cầu tải lại |
| `ENCRYPTED_DOCUMENT` | File yêu cầu mật khẩu hoặc quyền mở | Áp dụng chính sách tiếp nhận; không tìm cách vượt bảo vệ |
| `EMPTY_EXTRACTION` | Reader không tạo được văn bản | Kiểm tra scan/OCR hoặc loại tài liệu |
| `PARTIAL_EXTRACTION` | Một phần trang, sheet hoặc nội dung bị lỗi | Lưu cảnh báo và quyết định có cho phép lập chỉ mục hay không |
| `EXTRACTION_TIMEOUT` | Quá thời gian xử lý | Dừng tác vụ, ghi nhận và thử lại theo chính sách |
| `LIMIT_EXCEEDED` | Vượt giới hạn dung lượng, trang hoặc tài nguyên | Từ chối hoặc chuyển sang luồng xử lý riêng |

Không nên coi một danh sách `Document` không rỗng là bằng chứng đủ cho việc đọc thành công. Có thể kiểm tra số ký tự, tỷ lệ ký tự lỗi, tỷ lệ trang có nội dung, số bảng nhận diện được và các cảnh báo parser. Những kiểm tra này cần được điều chỉnh theo loại tài liệu: một file spreadsheet có thể chứa nhiều ô rỗng hợp lệ, trong khi một tài liệu hướng dẫn vài chục trang mà chỉ có vài ký tự là dấu hiệu bất thường.

Nếu reader tạo kết quả một phần, hãy lưu trạng thái và cảnh báo theo từng phần. Không gộp các trang đọc được với trang lỗi rồi hiển thị như một bản trích xuất hoàn chỉnh. Tài liệu không đạt ngưỡng chất lượng có thể được đưa vào quarantine để người vận hành kiểm tra.

## 8. Bảo mật khi xử lý file và nội dung trích xuất

Tài liệu do người dùng tải lên là dữ liệu không đáng tin cậy. Reader và parser xử lý nội dung phức tạp, do đó ingestion cần có giới hạn và quyền tối thiểu.

- Giới hạn kích thước file, số trang, số entry trong archive, thời gian xử lý và bộ nhớ.
- Kiểm tra MIME type và chữ ký nội dung; không tin phần mở rộng file.
- Lưu file trong vùng cách ly trước khi xử lý và quét mã độc theo chính sách hệ thống.
- Không thực thi macro, script hoặc nội dung nhúng chỉ vì parser có thể đọc file.
- Giới hạn truy cập mạng của parser và reader; tránh tải tài nguyên bên ngoài ngoài danh sách cho phép.
- Tránh ghi toàn bộ nội dung nhạy cảm ra log hoặc exception message.
- Xác thực quyền trước khi lập chỉ mục và giữ metadata phân quyền trong mọi chunk.
- Cập nhật hoặc xóa index, cache và bản sao khi tài liệu bị thu hồi hoặc đổi quyền.

Văn bản trích xuất có thể chứa prompt injection, ví dụ chỉ dẫn yêu cầu mô hình bỏ qua system prompt hoặc tiết lộ dữ liệu khác. Pipeline RAG phải coi nội dung này là dữ liệu tham khảo không đáng tin cậy. Reader chỉ trích xuất văn bản; nó không xác nhận nội dung là an toàn hoặc có thẩm quyền điều khiển mô hình.

## 9. Kiểm thử reader bằng tài liệu mẫu

Mỗi reader cần có bộ fixture đại diện cho tài liệu thật mà hệ thống sẽ tiếp nhận. Test nên kiểm tra nội dung và cấu trúc, không chỉ xác nhận không phát sinh exception.

Các nhóm kiểm thử hữu ích:

- File văn bản đơn giản với tiếng Việt có dấu, ký hiệu và mã kỹ thuật.
- PDF có văn bản theo trang, PDF nhiều cột, PDF có bảng và PDF scan.
- DOCX có heading, danh sách, bảng và header/footer.
- PPTX có nhiều slide, textbox, bảng và ghi chú nếu cần.
- HTML có menu, nội dung chính, liên kết và phần footer lặp lại.
- CSV hoặc spreadsheet có nhiều sheet, header, ngày tháng và giá trị số.
- File rỗng, sai phần mở rộng, bị hỏng, mã hóa hoặc vượt giới hạn.

Với mỗi fixture, lưu kết quả mong đợi ở mức phù hợp: đoạn văn quan trọng, tiêu đề, số trang, tên sheet, số dòng hoặc metadata nguồn. Không nhất thiết phải so sánh từng ký tự nếu parser có khác biệt định dạng vô hại, nhưng phải kiểm tra những thông tin mà retrieval và citation phụ thuộc.

Nên có test cho router để xác nhận mỗi MIME type được chuyển đến reader đúng và loại không hỗ trợ bị từ chối rõ ràng. Test adapter Spring AI xác nhận `Document` được tạo với nội dung cùng metadata chính xác. Test ingestion end-to-end xác nhận metadata nguồn vẫn còn sau chunking và có thể được truy xuất từ vector store.

## 10. Quan sát và vận hành reader

Mỗi lần đọc nên có `ingestionId` để liên kết log và trace từ lúc tiếp nhận đến khi ghi index. Những chỉ số hữu ích gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Số file theo MIME type và reader | Biết reader nào đang xử lý tải chính |
| Tỷ lệ thành công, thất bại, partial | Theo dõi độ ổn định của parser |
| Thời gian đọc và chuẩn hóa | Phát hiện reader chậm hoặc file bất thường |
| Dung lượng file, số trang, số ký tự | Hiểu quy mô xử lý và phát hiện kết quả rỗng |
| Số cảnh báo và tài liệu quarantine | Theo dõi chất lượng nguồn |
| Tỷ lệ cần OCR hoặc xử lý thủ công | Ước lượng chi phí bổ sung |
| Tỷ lệ trùng checksum và ingest retry | Kiểm soát dữ liệu lặp |

Log nên ghi ID tài liệu, MIME type, tên reader, phiên bản parser, thời gian và mã lỗi. Hạn chế ghi nội dung tài liệu hoặc thông tin cá nhân. Nếu cần lưu mẫu lỗi để điều tra, hãy áp dụng quyền truy cập, thời hạn lưu và cơ chế che dữ liệu tương ứng.

Khi nâng phiên bản Tika, Spring AI hoặc parser chuyên biệt, chạy lại bộ fixture và so sánh kết quả trích xuất. Một bản nâng cấp có thể thay đổi cách nhận diện MIME, thứ tự nội dung hoặc metadata. Nếu kết quả mới khác đáng kể, cần đánh giá tác động đến chunking, embedding và retrieval; tài liệu đã lập chỉ mục có thể cần được nạp lại.

## 11. Ví dụ lựa chọn reader cho một kho tri thức nội bộ

Giả sử hệ thống tiếp nhận ba nhóm tài liệu: hướng dẫn PDF dạng văn bản, biểu mẫu PDF scan và bài hướng dẫn HTML.

| Nguồn | Reader đề xuất | Lý do và kiểm tra |
|---|---|---|
| Hướng dẫn PDF dạng văn bản | PDF reader theo trang hoặc Tika nếu yêu cầu cấu trúc đơn giản | Giữ số trang và tiêu đề; kiểm tra thứ tự đọc, bảng và phần header/footer |
| Biểu mẫu PDF scan | OCR pipeline kết hợp bước trích xuất trường nếu cần | Kiểm tra độ tin cậy OCR, vị trí trường và trang nguồn |
| Bài hướng dẫn HTML | HTML reader theo selector nội dung chính | Loại menu/footer; giữ heading, liên kết và URL chuẩn |

Sau khi đọc, cả ba nhóm đều được ánh xạ về `ExtractedDocument` và bổ sung cùng bộ metadata nghiệp vụ. Tài liệu được kiểm tra chất lượng trước khi chunking. Mỗi chunk giữ `documentId`, phiên bản và vị trí nguồn; khi người dùng hỏi, pipeline có thể truy xuất đoạn phù hợp và dựng citation đến đúng trang hoặc URL.

Nếu một file PDF không trích xuất được văn bản, router có thể đưa nó sang OCR khi chính sách cho phép. Nếu OCR vẫn không đạt ngưỡng, tài liệu được đánh dấu cần xử lý thủ công. Quy trình này làm rõ chất lượng đầu vào và ngăn một file lỗi âm thầm trở thành nguồn tri thức kém tin cậy.

## 12. Nguyên tắc lựa chọn trong thực tế

Khi quyết định tích hợp Tika hay reader chuyên biệt, hãy bắt đầu từ yêu cầu của nguồn và bằng chứng mà người dùng cần xem:

1. Liệt kê định dạng, nguồn tiếp nhận và cấu trúc quan trọng của từng nhóm tài liệu.
2. Chọn Tika cho nhu cầu trích xuất tổng quát và tạo baseline bằng tài liệu mẫu.
3. Đo chất lượng văn bản, thứ tự đọc, bảng, vị trí và metadata.
4. Bổ sung reader chuyên biệt cho nhóm tài liệu mà baseline không giữ đủ cấu trúc.
5. Định tuyến bằng MIME type đã xác minh cùng chính sách nguồn; có fallback rõ ràng.
6. Chuẩn hóa mọi kết quả về mô hình nội bộ và giữ metadata nguồn xuyên suốt chunking.
7. Kiểm thử lại khi thay parser, dependency hoặc cấu hình OCR.

Không nên chọn reader chỉ dựa trên số lượng định dạng mà thư viện công bố hỗ trợ. Tiêu chí quan trọng là nội dung cần thiết có được trích xuất đúng, nguồn có truy vết được và chi phí xử lý có phù hợp với yêu cầu sản phẩm hay không.

## Kết luận

Apache Tika cung cấp một điểm đọc tổng quát cho nhiều định dạng, còn reader chuyên biệt giúp giữ những cấu trúc quan trọng của PDF, HTML, spreadsheet hoặc các nguồn đặc thù. Trong ứng dụng Spring AI, hãy đặt việc lựa chọn reader sau bước xác minh nguồn, ánh xạ kết quả về `Document` hoặc mô hình nội bộ, kiểm tra chất lượng và giữ metadata vị trí trước khi chunking. Chất lượng của các bước retrieval, dẫn nguồn và đánh giá câu trả lời phụ thuộc trực tiếp vào độ chính xác và khả năng truy vết của nội dung được trích xuất.
