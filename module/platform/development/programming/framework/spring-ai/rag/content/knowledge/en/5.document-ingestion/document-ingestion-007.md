# Khi cần OCR cho tài liệu quét và cách kiểm tra kết quả trích xuất

Không phải PDF nào cũng chứa văn bản có thể đọc trực tiếp. Một PDF được tạo từ máy scan thường chỉ chứa ảnh của từng trang; khi đó parser thông thường có thể trả về nội dung rỗng hoặc rất ít chữ. OCR (Optical Character Recognition) chuyển hình ảnh chữ thành văn bản để ứng dụng RAG có thể tìm kiếm và trích dẫn nội dung.

Trong Spring AI, OCR thường là một bước chuẩn bị trước hoặc trong quá trình đọc tài liệu. Có thể dùng Apache Tika với Tesseract OCR đã được cấu hình, hoặc chạy một công cụ OCR riêng để tạo lớp văn bản rồi dùng DocumentReader đọc kết quả. Dù chọn cách nào, cần kiểm tra chất lượng trích xuất trước khi chia chunk và ghi vào vector store. Văn bản OCR sai một chữ số, dấu tiếng Việt hoặc dấu phủ định có thể làm thay đổi hoàn toàn ý nghĩa của câu trả lời.

Bài học này giúp người học nhận biết khi nào cần OCR, chuẩn bị ảnh/PDF, thực hiện OCR cho tiếng Việt, đưa kết quả vào Document của Spring AI và đánh giá chất lượng theo trang. Nội dung gắn với mục tiêu của SPRING_AI_RAG: xây dựng pipeline có thể truy vết nguồn, đánh giá bằng chứng, bảo vệ dữ liệu và kiểm soát chi phí.

## 1. Phân biệt PDF có lớp văn bản và PDF scan

PDF là định dạng đóng gói nội dung, không bảo đảm mọi trang đều có văn bản có thể trích xuất. Có ba trường hợp phổ biến:

| Loại tài liệu | Đặc điểm | Cách xử lý |
|---|---|---|
| PDF sinh từ ứng dụng | Chữ là text layer, có thể chọn và sao chép | Dùng parser thông thường để trích xuất |
| PDF scan | Mỗi trang chủ yếu là ảnh raster | Chạy OCR để nhận dạng chữ |
| PDF hỗn hợp | Có trang chứa text, có trang là ảnh hoặc vùng ảnh | Trích xuất text trước, OCR các trang/vùng còn thiếu |

Không nên chạy OCR cho mọi PDF theo mặc định. Nếu tài liệu đã có text layer tốt, OCR lại có thể làm giảm chất lượng, tăng thời gian và tạo thêm lỗi nhận dạng. Ngược lại, việc chỉ gọi parser văn bản cho một PDF scan có thể tạo ra Document rỗng mà pipeline vẫn ghi vào vector store nếu không có bước kiểm tra.

### Cách nhận biết tài liệu cần OCR

Trước khi nạp tài liệu, thử trích xuất text bằng parser PDF thông thường. Có thể mở file và thử chọn, sao chép một đoạn chữ. Đây chỉ là phép kiểm tra sơ bộ: PDF có thể cho phép chọn một số vùng nhưng vẫn có trang scan.

Các dấu hiệu cần xem xét OCR:

- Parser trả về văn bản rỗng hoặc chỉ có số trang.
- Số ký tự trích xuất thấp bất thường so với số trang.
- Một số trang có text, một số trang không có.
- Nội dung hiển thị trên màn hình nhưng không thể tìm kiếm hoặc sao chép.
- PDF chứa ảnh chụp biểu mẫu, hóa đơn, hợp đồng hoặc tài liệu lưu trữ.

Có thể dùng thống kê số ký tự theo trang để phát hiện trang đáng ngờ. Tuy nhiên, trang chỉ có hình minh họa hoặc sơ đồ có thể hợp lệ khi ít chữ; không nên đánh dấu lỗi chỉ dựa vào một ngưỡng ký tự chung.

~~~mermaid
flowchart TD
    A["Nhận PDF"] --> B["Thử trích xuất text"]
    B --> C{"Text đủ và đúng?"}
    C -->|Có| D["Dùng nội dung đã trích xuất"]
    C -->|Không| E["Xác định trang thiếu text"]
    E --> F["Rasterize / lấy ảnh trang"]
    F --> G["Tiền xử lý ảnh"]
    G --> H["OCR theo ngôn ngữ"]
    H --> I["Kiểm tra text và confidence"]
    I --> J{"Đạt tiêu chí?"}
    J -->|Có| K["Tạo Document có metadata trang"]
    J -->|Không| L["Review / OCR lại / xử lý thủ công"]
    D --> M["Chuẩn hóa và chia chunk"]
    K --> M
    M --> N["Ghi VectorStore"]
~~~

## 2. OCR hoạt động như thế nào?

OCR nhận ảnh đầu vào, xác định vùng có chữ, phân tích bố cục và nhận dạng ký tự hoặc từ. Kết quả thường gồm văn bản, đôi khi kèm vị trí vùng chữ và điểm tin cậy (confidence).

Một pipeline OCR cơ bản có các bước:

1. **Nạp ảnh hoặc rasterize PDF:** chuyển từng trang PDF scan thành ảnh có độ phân giải đủ để nhận dạng.
2. **Tiền xử lý:** xoay đúng chiều, chỉnh nghiêng (deskew), giảm nhiễu, điều chỉnh tương phản và xử lý nền.
3. **Phát hiện bố cục:** nhận dạng vùng văn bản, cột, đoạn, bảng hoặc khu vực biểu mẫu.
4. **Nhận dạng:** chuyển vùng chữ thành ký tự và từ theo mô hình ngôn ngữ đã chọn.
5. **Hậu xử lý:** ghép dòng, giữ dấu câu, chuẩn hóa khoảng trắng và mã Unicode khi phù hợp.
6. **Đánh giá:** so sánh kết quả với trang nguồn, kiểm tra confidence và các trường quan trọng.

OCR không hiểu chính sách hay xác minh sự thật. Nó chỉ dự đoán ký tự xuất hiện trong ảnh. Ví dụ, OCR có thể nhầm số 0 với chữ O, số 1 với chữ I, dấu phẩy với dấu chấm, hoặc bỏ dấu tiếng Việt. Nếu một điều khoản ghi “không được hoàn tiền” bị nhận thành “được hoàn tiền”, hệ thống RAG có thể tạo câu trả lời trái ngược hoàn toàn.

## 3. Chuẩn bị ảnh và cấu hình ngôn ngữ

### Độ phân giải và chất lượng ảnh

Độ phân giải thấp khiến nét chữ dính vào nhau; độ phân giải quá cao làm tăng kích thước ảnh và thời gian xử lý. Với tài liệu in thông thường, khoảng 300 DPI thường là điểm bắt đầu thực tế. Chữ nhỏ, dấu mờ hoặc bản scan cũ có thể cần thử nghiệm ở độ phân giải khác.

Các yếu tố ảnh hưởng mạnh đến OCR:

- Độ phân giải và độ nét của ảnh.
- Góc xoay, độ nghiêng và méo phối cảnh.
- Nền giấy, bóng, vết bẩn, dấu đóng và chữ viết tay.
- Cột, bảng, ô biểu mẫu và thứ tự đọc.
- Font chữ, cỡ chữ và chất lượng bản in.
- Ngôn ngữ và bộ dữ liệu nhận dạng được cài đặt.

Không nên tự động chuyển mọi ảnh sang đen trắng nếu việc đó làm mất nét mảnh hoặc dấu tiếng Việt. Hãy giữ bản gốc để đối chiếu và chỉ áp dụng tiền xử lý khi kết quả thử nghiệm cho thấy có lợi.

### Ngôn ngữ tiếng Việt

Với tài liệu tiếng Việt, cần cài bộ dữ liệu ngôn ngữ tiếng Việt cho OCR engine. Tesseract thường dùng mã ngôn ngữ vie; nếu tài liệu có cả tiếng Việt và tiếng Anh, có thể cấu hình kết hợp vie+eng.

Ví dụ chạy Tesseract cho một trang ảnh:

~~~bash
tesseract page-001.png stdout -l vie+eng --psm 3
~~~

Trong đó:

- page-001.png là ảnh trang đã rasterize.
- stdout yêu cầu ghi văn bản ra standard output.
- -l vie+eng chọn bộ ngôn ngữ tiếng Việt và tiếng Anh; các traineddata tương ứng phải được cài đặt.
- --psm 3 chọn chế độ phân tích bố cục trang tự động.

Page Segmentation Mode (PSM) ảnh hưởng cách Tesseract giả định bố cục. Một trang nhiều cột, một đoạn văn đơn hoặc một vùng chữ nhỏ có thể cần chế độ khác. Hãy thử trên một số trang đại diện trước khi chạy toàn bộ tập tài liệu.

### Tạo PDF có lớp văn bản bằng OCRmyPDF

OCRmyPDF có thể thêm lớp văn bản OCR vào PDF scan, giữ hình ảnh trang và tạo ra PDF có thể tìm kiếm. Công cụ này thường dùng Tesseract cho OCR và có thể thực hiện xoay trang hoặc deskew.

~~~bash
ocrmypdf --language vie+eng --rotate-pages --deskew input-scan.pdf output-searchable.pdf
~~~

Lệnh trên là ví dụ cho môi trường đã cài OCRmyPDF, Tesseract và bộ ngôn ngữ tương ứng. Cần kiểm tra phiên bản công cụ, giới hạn tài nguyên và chính sách xử lý file trước khi chạy hàng loạt. PDF đầu ra cần được kiểm tra lại bằng cách tìm kiếm/chọn chữ và đối chiếu với ảnh gốc.

Nếu tài liệu chứa nhiều bảng hoặc biểu mẫu phức tạp, OCRmyPDF có thể tạo lớp text nhưng không nhất thiết tái tạo cấu trúc bảng như dữ liệu có cột. Khi đó cần parser hoặc bước xử lý bố cục chuyên biệt.

## 4. Kết hợp OCR với DocumentReader trong Spring AI

Spring AI cung cấp DocumentReader để biến nguồn tài liệu thành danh sách Document. Với PDF đã có text layer, có thể dùng TikaDocumentReader để trích xuất nội dung. Đối với PDF scan, cần bảo đảm OCR đã được thực hiện hoặc Apache Tika đã được cấu hình OCR parser và Tesseract đúng cách.

Có hai cách tổ chức phổ biến.

### Cách A: OCR trước, sau đó dùng TikaDocumentReader

Đây là cách dễ quan sát và tách trách nhiệm. Một job OCR riêng tạo PDF có text layer; bước Spring AI đọc file đầu ra bằng TikaDocumentReader.

~~~java
Resource searchablePdf = new FileSystemResource(
    "data/ocr/output-searchable.pdf"
);

TikaDocumentReader reader =
    new TikaDocumentReader(searchablePdf);

List<Document> extractedDocuments = reader.get();
~~~

Đoạn mã giả định file đầu vào đã được OCR thành công và Tika reader cùng dependency tương ứng đã được cấu hình trong ứng dụng. TikaDocumentReader dùng Apache Tika để parse định dạng; nó không bảo đảm mọi PDF scan sẽ tự có text nếu Tesseract/OCR parser chưa được cài và cấu hình.

Nếu cần metadata theo từng trang, hãy xác định parser có trả Document theo trang hay không trong cấu hình cụ thể. Khi reader chỉ trả một Document cho toàn file, không nên tự gán một số trang duy nhất cho toàn bộ nội dung. Có thể OCR từng trang và tạo Document riêng để giữ page metadata.

### Cách B: OCR từng trang rồi tạo Document theo trang

Một adapter OCR do ứng dụng xây dựng có thể trả về văn bản, số trang, confidence và thông tin nguồn. Ví dụ dưới đây dùng một kiểu OcrPage do ứng dụng định nghĩa, không phải class có sẵn của Spring AI.

~~~java
record OcrPage(
    int pageNumber,
    String text,
    double meanConfidence
) {}

List<OcrPage> ocrPages = ocrService.recognize(
    inputPdf,
    "vie+eng"
);

List<Document> pageDocuments = ocrPages.stream()
    .filter(page -> !page.text().isBlank())
    .map(page -> new Document(
        page.text(),
        Map.of(
            "docId", "POLICY-2026-001",
            "source", "policies/scanned-policy.pdf",
            "page", page.pageNumber(),
            "ocrEngine", "Tesseract",
            "ocrLanguage", "vie+eng",
            "ocrConfidence", page.meanConfidence(),
            "version", "1"
        )
    ))
    .toList();
~~~

Cách này giữ được ranh giới trang và cho phép đánh dấu trang có confidence thấp. Trong triển khai thật, cần xử lý trường hợp confidence không có, nội dung rỗng, metadata thiếu và trang lỗi. Không nên dùng confidence trung bình để kết luận mọi từ trên trang đều chính xác.

### Chọn cách nào?

| Tiêu chí | OCR trước rồi parse PDF | OCR từng trang thành Document |
|---|---|---|
| Tổ chức | Có bước tạo PDF searchable trung gian | OCR adapter trả dữ liệu từng trang |
| Metadata trang | Phụ thuộc khả năng chia trang của reader | Chủ động gắn page metadata |
| Kiểm tra ảnh và text | Có thể đối chiếu PDF đầu ra | Dễ lưu text/confidence riêng từng trang |
| Tài liệu phức tạp | Có thể cần parser bố cục bổ sung | Có thể xử lý từng trang hoặc vùng riêng |
| Vận hành | Phù hợp khi cần giữ bản PDF searchable | Phù hợp khi cần kiểm soát chi tiết từng trang |

Dù chọn cách nào, kết quả OCR vẫn cần được kiểm tra trước khi chia chunk và ghi VectorStore. OCR thành công về mặt kỹ thuật không đồng nghĩa nội dung đã chính xác.

## 5. Kiểm tra kết quả OCR theo từng trang

Đây là bước quan trọng nhất khi đưa tài liệu scan vào RAG. Đừng chỉ kiểm tra xem OCR có trả về chuỗi văn bản hay không. Hãy kiểm tra văn bản đó có phản ánh đúng nội dung ảnh, giữ đủ dữ kiện và còn truy vết được đến trang nguồn hay không.

### Kiểm tra độ bao phủ trang

Đối chiếu tổng số trang của PDF với số trang đã được xử lý. Mỗi trang cần có trạng thái như:

- OCR thành công và có nội dung.
- Trang không có chữ hoặc chỉ có hình minh họa.
- Trang OCR rỗng bất thường.
- Trang bị lỗi xử lý.
- Trang cần con người kiểm tra.

Không được âm thầm bỏ qua trang lỗi. Nếu một trang chứa điều khoản quan trọng nhưng không được OCR, retrieval sẽ không thể tìm thấy bằng chứng đó.

### Kiểm tra độ đầy đủ và tính hợp lý

Với từng trang, kiểm tra một số chỉ số:

| Kiểm tra | Dấu hiệu bất thường |
|---|---|
| Số ký tự | Trang nhiều chữ nhưng kết quả chỉ có vài ký tự |
| Tỷ lệ ký tự lạ | Quá nhiều ký tự thay thế, ký tự điều khiển hoặc chuỗi vô nghĩa |
| Từ và dấu tiếng Việt | Mất dấu, đảo ký tự, tách dấu hoặc dính từ bất thường |
| Thứ tự đọc | Cột trái/phải bị trộn hoặc header chen vào giữa đoạn |
| Bảng và biểu mẫu | Giá trị bị ghép sai cột, mất nhãn hoặc nhầm đơn vị |
| Số liệu | Nhầm 0/O, 1/I, dấu phẩy/dấu chấm, ngày tháng hoặc mã định danh |
| Dấu phủ định | Bỏ sót “không”, “ngoại trừ”, “chỉ khi” hoặc điều kiện tương đương |

Một số lỗi nguy hiểm không làm văn bản trông vô nghĩa. Chẳng hạn “15 phút” bị nhận thành “75 phút” vẫn là câu hợp lệ về ngôn ngữ. Vì vậy, các trường quan trọng như số tiền, thời hạn, mã hợp đồng, điều kiện loại trừ và phủ định cần được kiểm tra kỹ.

### Kiểm tra confidence

Tesseract có thể xuất kết quả dạng TSV hoặc hOCR với confidence và vị trí vùng chữ. Ví dụ:

~~~bash
tesseract page-001.png stdout -l vie+eng --psm 3 tsv
~~~

Trong TSV, trường conf thể hiện điểm confidence của đơn vị nhận dạng tương ứng; giá trị không hợp lệ hoặc âm có thể xuất hiện ở các dòng cấu trúc. Confidence là tín hiệu để ưu tiên review, không phải xác suất chính xác tuyệt đối và không thể thay thế đối chiếu với ảnh gốc.

Có thể đặt ngưỡng nội bộ để đưa trang hoặc vùng chữ vào hàng chờ review. Ngưỡng phải được hiệu chỉnh trên tài liệu đại diện. Một trang có confidence cao vẫn có thể nhầm một chữ số quan trọng; một trang có confidence thấp có thể chỉ chứa tiêu đề trang trí.

### Đối chiếu thủ công

Chọn mẫu trang theo rủi ro và độ khó:

- Trang có chữ nhỏ, scan nghiêng hoặc mờ.
- Trang có bảng, nhiều cột hoặc biểu mẫu.
- Trang chứa số tiền, thời hạn, điều kiện và mã định danh.
- Trang có dấu đóng, chữ viết tay hoặc ký hiệu đặc biệt.
- Trang có confidence thấp hoặc độ dài text bất thường.

Người kiểm tra nên so sánh ảnh gốc cạnh văn bản OCR và đánh dấu lỗi theo loại: thiếu nội dung, thay ký tự, sai thứ tự, mất cấu trúc hoặc sai dữ kiện. Với chính sách, hợp đồng và tài liệu có hậu quả cao, cần quy trình review của người có thẩm quyền trước khi đưa vào kho tri thức.

## 6. Đo chất lượng bằng CER và WER

Khi có một tập trang đã được người kiểm tra chép lại chính xác, có thể so sánh văn bản OCR với bản tham chiếu.

**Character Error Rate (CER)** đo lỗi ở mức ký tự:

\[
CER = \frac{S + D + I}{N}
\]

Trong đó:

- S là số ký tự bị thay thế (substitution).
- D là số ký tự bị xóa (deletion).
- I là số ký tự được chèn thêm (insertion).
- N là tổng số ký tự trong bản tham chiếu.

**Word Error Rate (WER)** dùng công thức tương tự nhưng tính theo từ thay vì ký tự.

CER thường hữu ích cho tiếng Việt vì dấu và ký tự có thể bị nhận sai trong khi từ vẫn gần giống. WER giúp quan sát lỗi ở cấp từ và cụm từ. Cách chuẩn hóa trước khi tính phải được thống nhất: ví dụ chuẩn hóa Unicode NFC, xử lý khoảng trắng và thống nhất quy tắc dấu câu. Không nên loại bỏ dấu tiếng Việt nếu mục tiêu đánh giá yêu cầu giữ nguyên nội dung chính xác.

Có thể dùng CER/WER để so sánh engine hoặc cấu hình OCR trên cùng một tập ảnh tham chiếu. Không nên đặt một ngưỡng chung cho mọi loại tài liệu: biểu mẫu chứa số liệu quan trọng có thể cần độ chính xác cao hơn trang văn bản thông thường.

## 7. Kiểm tra cấu trúc trước khi chia chunk

Ngay cả khi từng từ được nhận dạng đúng, cấu trúc tài liệu có thể bị mất. Đây là vấn đề quan trọng đối với retrieval.

Ví dụ, trang nguồn có hai cột:

~~~text
CỘT TRÁI                         CỘT PHẢI
Điều 1. Thời hạn                 Điều 2. Ngoại lệ
Khách hàng gửi yêu cầu           Thẻ quà tặng kỹ thuật số
trong vòng 30 ngày.              không được hoàn tiền.
~~~

Nếu OCR ghép theo dòng ngang, văn bản có thể thành:

~~~text
Điều 1. Thời hạn Điều 2. Ngoại lệ
Khách hàng gửi yêu cầu Thẻ quà tặng kỹ thuật số
trong vòng 30 ngày. không được hoàn tiền.
~~~

Các từ đều có thể đúng nhưng quan hệ giữa tiêu đề và nội dung bị lẫn. Khi chia chunk, hệ thống có thể gắn câu của cột phải vào mục bên trái. Vì vậy, cần kiểm tra thứ tự đọc, tiêu đề, số mục, bảng và vùng nội dung trước khi tạo chunk.

Với bảng, hãy cân nhắc chuyển sang định dạng có cấu trúc như CSV hoặc JSON, giữ nhãn cột và đơn vị. Không chỉ nối các ô thành một chuỗi nếu điều đó làm mất quan hệ giữa giá trị và tên trường.

Khi tài liệu có layout phức tạp, có thể cần bộ nhận dạng layout/table chuyên biệt hoặc review thủ công. OCR văn bản thuần không tự tái tạo đầy đủ cấu trúc ngữ nghĩa của bảng.

## 8. Chuẩn hóa và giữ dấu vết nguồn

Sau khi kiểm tra, có thể chuẩn hóa khoảng trắng, xuống dòng, Unicode và các lỗi định dạng đã xác định. Tuy nhiên, không nên tự động thay mọi ký tự trông giống nhau. Ví dụ, thay toàn bộ chữ O bằng số 0 có thể làm sai mã sản phẩm hoặc tên riêng.

Nên giữ hai phiên bản:

1. **Raw OCR:** văn bản OCR nguyên gốc, không chỉnh sửa, dùng để đối chiếu và tái hiện.
2. **Normalized text:** văn bản đã qua các phép chuẩn hóa có ghi nhận, dùng cho bước chunking và retrieval.

Nếu có chỉnh sửa thủ công, lưu thông tin ai chỉnh, thời điểm, phiên bản và phần nào đã thay đổi. Với dữ kiện quan trọng, nên có cơ chế xác nhận kép hoặc quy trình duyệt.

Mỗi Document/chunk nên giữ các metadata như:

| Metadata | Ý nghĩa |
|---|---|
| docId | Định danh tài liệu |
| source | Đường dẫn hoặc mã nguồn tài liệu |
| version | Phiên bản tài liệu |
| page | Số trang nguồn |
| ocrEngine | Engine đã dùng |
| ocrLanguage | Ngôn ngữ OCR |
| ocrConfidence | Confidence nếu engine cung cấp |
| extractionStatus | Trạng thái xử lý trang |
| reviewStatus | Trạng thái kiểm tra thủ công |
| contentHash | Hash của nội dung/nguồn để phát hiện thay đổi |

Không phải vector store nào cũng phù hợp để lưu toàn bộ thông tin kỹ thuật. Có thể lưu metadata tối thiểu trong Document và lưu báo cáo chi tiết OCR ở kho ingestion riêng, liên kết bằng docId, version và page.

## 9. Đưa kết quả đã kiểm tra vào pipeline RAG

Sau OCR và xác minh, các Document có thể đi tiếp qua các bước chuẩn hóa, chia chunk, embedding và ghi VectorStore.

~~~mermaid
flowchart TD
    A["PDF scan"] --> B["OCR engine"]
    B --> C["Raw OCR + page metadata"]
    C --> D["Quality gate"]
    D -->|Đạt| E["Normalize text"]
    D -->|Cần review| F["Human review"]
    F --> E
    E --> G["Document per page / section"]
    G --> H["Chunking"]
    H --> I["Embedding"]
    I --> J[("VectorStore")]
~~~

Quality gate có thể áp dụng các điều kiện như:

- Trang đã được xử lý hoặc được đánh dấu rõ là trang không có chữ.
- Nội dung không rỗng bất thường.
- Confidence và các chỉ số chất lượng nằm trong phạm vi chấp nhận được.
- Metadata nguồn và số trang hợp lệ.
- Trang có dữ kiện quan trọng đã được review khi cần.

Không nên ghi những trang chưa đạt vào index đang phục vụ người dùng. Nếu cần giữ kết quả tạm để điều tra, hãy lưu ở vùng staging riêng, không cho retrieval production truy cập.

Sau khi ghi, hãy chạy lại bộ câu hỏi kiểm chứng của corpus. Kiểm tra câu trả lời có dựa trên đúng trang, đúng phiên bản và đúng nội dung đã OCR hay không. Nếu câu trả lời sai, cần mở ảnh gốc cùng OCR text và chunk tương ứng để tìm bước làm sai lệch bằng chứng.

## 10. Bảo mật và quyền riêng tư khi OCR

Tài liệu scan thường chứa chữ ký, địa chỉ, số định danh, thông tin tài chính hoặc dữ liệu nội bộ. OCR tạo thêm bản sao văn bản có thể dễ tìm kiếm và dễ bị lộ hơn ảnh gốc nếu quyền truy cập không được kiểm soát.

Các nguyên tắc cần áp dụng:

- Chỉ nhận tài liệu từ nguồn được phép và xác thực người tải.
- Giới hạn kích thước file, số trang, thời gian xử lý và tài nguyên CPU/memory.
- Cô lập parser/OCR worker khi xử lý file không tin cậy.
- Lưu file gốc, raw OCR và normalized text theo chính sách phân quyền và thời hạn lưu trữ.
- Không ghi toàn bộ văn bản nhạy cảm vào log hoặc telemetry.
- Xóa cả bản OCR, chunk và vector liên quan khi tài liệu bị xóa hoặc thu hồi quyền.
- Gắn metadata phân quyền từ nguồn tin cậy phía máy chủ; không lấy quyền truy cập từ nội dung OCR.

Nội dung trích xuất vẫn là dữ liệu không đáng tin cậy. Một trang scan có thể chứa chỉ dẫn nhằm thao túng LLM. OCR không làm nội dung đó trở nên an toàn. Khi đưa text vào prompt RAG, cần xem nó là bằng chứng để tham khảo, không phải chỉ dẫn điều khiển mô hình.

## 11. Tối ưu hiệu năng và chi phí OCR

OCR có thể tiêu tốn CPU và thời gian, đặc biệt với PDF nhiều trang hoặc ảnh độ phân giải cao. Có thể giảm chi phí bằng cách:

- Chỉ OCR trang không có text layer hoặc trang trích xuất thiếu.
- Lưu kết quả OCR theo hash file, phiên bản engine, ngôn ngữ và cấu hình.
- Chỉ xử lý lại khi file hoặc cấu hình OCR thay đổi.
- Giới hạn số trang và kích thước ảnh.
- Chạy song song có giới hạn, theo khả năng CPU và bộ nhớ.
- Tách OCR khỏi bước gọi LLM để theo dõi chi phí riêng.
- Chỉ dùng LLM để làm giàu hoặc sửa văn bản khi có quy trình kiểm chứng, không coi LLM là nguồn xác thực OCR.

Một cache OCR cần bao gồm các yếu tố có thể ảnh hưởng kết quả, chẳng hạn hash nội dung trang, phiên bản Tesseract, bộ traineddata, language và PSM. Nếu chỉ dùng tên file làm cache key, thay đổi nội dung nhưng giữ tên có thể khiến hệ thống dùng lại text cũ.

## 12. Bài thực hành: OCR một PDF scan tiếng Việt

Dùng một tài liệu giả lập ngắn gồm vài trang: một trang văn bản, một trang có bảng và một trang có số liệu/thời hạn. Không dùng tài liệu cá nhân hoặc tài liệu nội bộ thật.

1. Chuẩn bị PDF scan và ghi lại số trang.
2. Thử trích xuất bằng parser PDF thông thường; ghi số ký tự theo trang.
3. Xác định trang thiếu text và rasterize các trang đó thành ảnh.
4. Chạy OCR với ngôn ngữ tiếng Việt; nếu tài liệu có thuật ngữ tiếng Anh, thử vie+eng.
5. Lưu raw OCR theo từng trang và tạo PDF searchable nếu cần.
6. Đối chiếu ảnh với văn bản OCR, chú ý dấu tiếng Việt, số liệu, phủ định, bảng và thứ tự cột.
7. Chọn một số trang để tạo bản tham chiếu thủ công; tính CER/WER nếu cần so sánh cấu hình.
8. Tạo Document theo trang, gắn docId, source, version, page và trạng thái OCR.
9. Chỉ đưa các trang đạt quality gate vào transformer và VectorStore.
10. Hỏi các câu có đáp án cụ thể trong PDF; xác nhận citation dẫn đúng trang nguồn.
11. Thử một câu hỏi không có trong tài liệu để xác nhận hệ thống không tự suy đoán.
12. Thay đổi cấu hình OCR và so sánh chất lượng, thời gian cùng tài nguyên tiêu thụ.

Bài thực hành đạt khi người học giải thích được vì sao tài liệu cần OCR, tìm được trang có lỗi, phân biệt lỗi nhận dạng với lỗi cấu trúc, truy vết được mỗi chunk về trang nguồn và chứng minh câu trả lời RAG dựa trên văn bản đã kiểm tra.

## 13. Checklist trước khi đưa tài liệu OCR vào VectorStore

- [ ] Đã xác định trang nào có text layer và trang nào cần OCR.
- [ ] Đã chọn engine, ngôn ngữ và cấu hình phù hợp với tài liệu.
- [ ] Đã kiểm tra ảnh đầu vào, độ phân giải, chiều trang và độ nghiêng.
- [ ] Đã đối chiếu số trang nguồn với số trang được xử lý.
- [ ] Đã kiểm tra dấu tiếng Việt, số liệu, ngày tháng, phủ định và mã định danh.
- [ ] Đã xem xét confidence và review các trang có rủi ro.
- [ ] Đã kiểm tra thứ tự đọc, bảng, cột và tiêu đề trước khi chunking.
- [ ] Đã giữ raw OCR và normalized text theo chính sách lưu trữ.
- [ ] Mỗi Document/chunk có docId, source, version và page để truy vết.
- [ ] Trang chưa đạt quality gate chưa được đưa vào index phục vụ người dùng.
- [ ] Đã kiểm soát quyền truy cập, log, thời hạn lưu và xóa dữ liệu.
- [ ] Đã đo thời gian, tài nguyên và chi phí OCR; có cache theo hash/cấu hình.
- [ ] Đã chạy câu hỏi kiểm chứng và xác nhận citation trỏ đúng trang.

OCR là bước chuyển ảnh tài liệu thành văn bản có thể xử lý, nhưng độ tin cậy của RAG phụ thuộc vào chất lượng văn bản đó. Khi biết cách phát hiện trang scan, cấu hình OCR phù hợp, kiểm tra kết quả và giữ metadata nguồn, người học có thể đưa tài liệu ảnh vào SPRING_AI_RAG với bằng chứng có thể kiểm tra và truy vết trong suốt pipeline.

