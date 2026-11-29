# Xử lý tài liệu quét cần OCR, tệp lỗi và nội dung không trích xuất được

Không phải tài liệu nào cũng có sẵn lớp văn bản để đọc. PDF được tạo từ máy quét, ảnh chụp giấy tờ hoặc trang tài liệu bị lỗi có thể không trả về văn bản, trả về rất ít nội dung hoặc tạo ra chuỗi ký tự sai. Nếu đưa thẳng kết quả rỗng hoặc sai vào `VectorStore`, ứng dụng sẽ tạo embedding kém chất lượng và kết quả tìm kiếm khó sử dụng.

Trong pipeline Spring AI, cần xử lý việc đọc và kiểm tra chất lượng nội dung trước bước chunking và embedding. Với tài liệu có lớp văn bản, dùng parser phù hợp để trích xuất. Với trang quét hoặc trang không trích xuất được, chuyển sang OCR. Với tệp hỏng, mã hóa bằng mật khẩu hoặc định dạng không hỗ trợ, ghi nhận trạng thái và đưa vào quy trình xử lý phù hợp. `EmbeddingModel` và `VectorStore` xử lý văn bản đã được chuẩn bị; bản thân vector store không tự khôi phục chữ từ ảnh hay sửa tệp lỗi.

## 1. Phân biệt tài liệu có văn bản và tài liệu quét

Một file PDF nhìn thấy chữ trên màn hình chưa chắc có lớp văn bản. PDF có thể chứa ký tự và font có thể chọn/copy được, hoặc chỉ chứa ảnh chụp từng trang. Cũng có PDF hỗn hợp: một số trang có text, một số trang là ảnh.

| Loại đầu vào | Dấu hiệu | Cách xử lý thường dùng |
|---|---|---|
| PDF có text | Có thể chọn và trích xuất được câu chữ | Dùng PDF parser hoặc reader phù hợp |
| PDF quét | Trang là ảnh, parser trả rỗng hoặc gần rỗng | OCR từng trang hoặc tạo searchable PDF |
| PDF hỗn hợp | Một số trang có text, một số trang không có | Trích xuất native trước, OCR riêng trang thiếu nội dung |
| Ảnh PNG/JPEG/TIFF | Nội dung là pixel | OCR trực tiếp hoặc qua dịch vụ nhận dạng tài liệu |
| DOCX/HTML có cấu trúc | Có text nhưng cấu trúc có thể gồm bảng, heading, header/footer | Dùng parser giữ cấu trúc, chuẩn hóa trước khi chunk |
| Tệp hỏng hoặc không hỗ trợ | Parser lỗi, không nhận dạng được định dạng hoặc không mở được | Phân loại lỗi, cách ly và yêu cầu xử lý lại |

Không nên quyết định dùng OCR chỉ dựa vào phần mở rộng `.pdf` hoặc tên file có chữ `scan`. Hãy kiểm tra nội dung trích xuất thực tế theo từng trang. Ngược lại, parser trả về một chuỗi không rỗng cũng chưa đủ chứng minh nội dung đúng: font mapping lỗi, mã hóa sai hoặc văn bản bị đảo thứ tự có thể tạo ra kết quả không thể tìm kiếm.

## 2. Luồng xử lý tổng thể

```mermaid
flowchart TD
    A[Nhận file] --> B[Kiểm tra an toàn, định dạng và kích thước]
    B --> C{Mở được file?}
    C -- Không --> X[Phân loại lỗi và cách ly]
    C -- Có --> D[Trích xuất text native theo trang]
    D --> E{Nội dung đủ chất lượng?}
    E -- Có --> H[Chuẩn hóa và giữ cấu trúc]
    E -- Không --> F[OCR trang thiếu hoặc toàn bộ trang quét]
    F --> G{OCR có kết quả dùng được?}
    G -- Không --> X
    G -- Có --> H
    H --> I[Tạo Document và metadata nguồn]
    I --> J[Chunking]
    J --> K[VectorStore.add]
    K --> L[(Vector database)]
```

Thứ tự quan trọng là **kiểm tra → trích xuất native → đánh giá → OCR khi cần → chuẩn hóa → tạo Document → chunking → lưu vector**. OCR không phải bước thay thế parser cho mọi loại file. Nếu tài liệu đã có lớp text tốt, trích xuất native thường nhanh và chính xác hơn OCR.

## 3. Kiểm tra file trước khi đọc

Tệp tải lên phải được xác minh trước khi đưa vào parser hoặc OCR engine. Những kiểm tra cơ bản gồm:

- File không rỗng, kích thước nằm trong giới hạn và số trang không vượt ngưỡng xử lý.
- Định dạng thực tế phù hợp với loại nội dung khai báo. Không chỉ tin vào extension hoặc `Content-Type` do client gửi.
- Tệp có thể mở và đọc cấu trúc; PDF được mã hóa hoặc yêu cầu mật khẩu phải được nhận diện rõ.
- Giới hạn độ phân giải ảnh, tổng số pixel, thời gian xử lý và bộ nhớ để tránh ảnh quá lớn hoặc tài liệu gây cạn tài nguyên.
- Tệp nén hoặc định dạng có container phải được bảo vệ trước zip bomb, đường dẫn giải nén nguy hiểm và nội dung lồng quá sâu.
- Tên file và đường dẫn do người dùng cung cấp không được phép quyết định đường dẫn ghi file trực tiếp.

Nên lưu file gốc trong vùng lưu trữ tạm hoặc object storage với ID do server tạo. Parser và OCR worker chỉ đọc bản sao trong sandbox với quyền tối thiểu. Quét mã độc và áp dụng giới hạn tài nguyên phù hợp với môi trường triển khai; không chạy macro hoặc nội dung nhúng từ tài liệu.

Một số trạng thái cần phân biệt ngay từ bước này:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `EMPTY_FILE` | File có kích thước bằng 0 hoặc không có nội dung | Từ chối hoặc yêu cầu tải lại |
| `UNSUPPORTED_FORMAT` | Không có parser phù hợp | Thông báo định dạng được hỗ trợ hoặc chuyển đổi file |
| `PASSWORD_REQUIRED` | Tài liệu được mã hóa và cần mật khẩu hợp lệ | Yêu cầu cung cấp mật khẩu qua kênh an toàn hoặc xử lý theo chính sách |
| `CORRUPT_FILE` | Cấu trúc file hỏng hoặc parser không thể đọc | Cách ly, ghi nhận lỗi và yêu cầu bản gốc khác |
| `LIMIT_EXCEEDED` | Vượt kích thước, số trang, pixel hoặc thời gian cho phép | Từ chối hoặc chuyển sang luồng xử lý chuyên biệt |
| `READY_FOR_EXTRACTION` | File vượt qua bước kiểm tra ban đầu | Tiếp tục trích xuất |

Không ghi mật khẩu tài liệu hoặc nội dung nhạy cảm vào log. Chỉ ghi ID file, mã lỗi, loại parser, thời gian xử lý và thông tin cần thiết để hỗ trợ vận hành.

## 4. Trích xuất native trước khi OCR

Với PDF có lớp văn bản, parser có thể lấy nội dung mà không cần nhận dạng ảnh. Các thư viện như Apache Tika hoặc PDFBox thường được dùng ở lớp đọc tài liệu; trong Spring AI, ứng dụng có thể tích hợp reader phù hợp hoặc viết adapter riêng để tạo `Document`.

Sau khi trích xuất, kiểm tra chất lượng theo từng trang. Một số dấu hiệu cho thấy trang có thể cần OCR:

- Text rỗng hoặc chỉ có khoảng trắng sau khi chuẩn hóa.
- Số ký tự chữ/số quá ít so với diện tích hoặc kỳ vọng của trang.
- Tỷ lệ ký tự thay thế `\uFFFD`, ký tự điều khiển hoặc chuỗi lỗi cao.
- Nội dung lặp bất thường, ký tự bị tách rời hoặc thứ tự đọc không hợp lý.
- Parser báo lỗi riêng cho một trang hoặc không thể giải mã font.

Các ngưỡng ký tự chỉ là heuristic. Trang bìa, trang chỉ có hình, trang ký tên hoặc trang chứa sơ đồ có thể hợp lệ dù ít chữ. Cần kết hợp metadata parser, số trang, loại tài liệu và quy tắc nghiệp vụ trước khi kết luận trang cần OCR.

Với PDF hỗn hợp, đừng OCR lại toàn bộ tài liệu nếu chỉ một vài trang thiếu text. OCR riêng các trang đó giúp giảm thời gian, chi phí và nguy cơ làm sai nội dung text gốc.

## 5. Dùng OCR cho tài liệu quét

OCR (Optical Character Recognition) nhận dạng ký tự trong ảnh và chuyển chúng thành văn bản. OCR engine có thể chạy cục bộ như Tesseract hoặc được cung cấp bởi dịch vụ nhận dạng tài liệu trên cloud. Lựa chọn phụ thuộc ngôn ngữ, chất lượng ảnh, nhu cầu giữ bố cục, dữ liệu nhạy cảm, chi phí và yêu cầu triển khai.

| Lựa chọn | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|
| Tesseract | Muốn chạy OCR cục bộ, kiểm soát dữ liệu và xử lý ảnh/PDF đã render | Cần cài engine và trained data cho ngôn ngữ; chất lượng phụ thuộc ảnh và tiền xử lý |
| OCRmyPDF kết hợp Tesseract | Muốn thêm lớp text có thể tìm kiếm vào PDF quét | Cần cài các công cụ hệ thống liên quan; giữ bản gốc để đối chiếu |
| Dịch vụ OCR cloud | Cần nhận dạng nhiều ngôn ngữ, bảng, biểu mẫu hoặc bố cục phức tạp | Có chi phí, giới hạn API và yêu cầu kiểm soát việc gửi dữ liệu ra ngoài |

Với tài liệu tiếng Việt, cần cấu hình bộ ngôn ngữ phù hợp. Nếu có cả tiếng Việt và tiếng Anh, OCR engine có thể dùng cả hai bộ trained data. Bộ ngôn ngữ phải được cài sẵn trong môi trường worker; chỉ truyền mã ngôn ngữ vào cấu hình không tự cài dữ liệu nhận dạng.

Ví dụ chạy OCRmyPDF cho một file PDF quét:

```bash
ocrmypdf --skip-text --rotate-pages --deskew -l vie+eng scan.pdf searchable.pdf
```

Trong ví dụ này, `--skip-text` giữ nguyên các trang đã có text và tập trung OCR các trang ảnh; `--rotate-pages` thử sửa hướng trang; `--deskew` hiệu chỉnh độ nghiêng. Kết quả `searchable.pdf` có thêm lớp text để parser có thể đọc. Cú pháp và khả năng phụ thuộc phiên bản OCRmyPDF cùng các công cụ đã cài đặt. Hãy kiểm tra kết quả bằng cách trích xuất lại text và đối chiếu một số trang với ảnh gốc.

Tiền xử lý ảnh có thể cải thiện OCR: xoay đúng chiều, deskew, khử nhiễu, tăng tương phản và render ở độ phân giải phù hợp. Không phải lúc nào tăng DPI cũng tốt; ảnh quá lớn làm tăng bộ nhớ và thời gian xử lý mà không nhất thiết cải thiện nhận dạng. Hãy thử trên một tập tài liệu đại diện.

## 6. Giữ trang, bố cục và chất lượng OCR

OCR trả về text đơn thuần có thể làm mất quan hệ giữa cột, tiêu đề, chú thích, bảng và nội dung chính. Với tài liệu nghiệp vụ, những quan hệ này có thể quyết định ý nghĩa. Ví dụ, khi OCR một bảng giá, nếu giá trị ở cột “đơn giá” bị ghép với tên sản phẩm ở hàng khác, embedding có thể đưa ra kết quả sai.

Khi OCR hỗ trợ layout, nên giữ các thông tin sau nếu cần:

- Số trang và thứ tự đọc.
- Vùng hoặc bounding box của đoạn, dòng hay ô bảng.
- Loại block: heading, paragraph, table, caption, header/footer.
- Cấu trúc hàng/cột và nhãn của bảng.
- Điểm confidence theo block hoặc theo trang, cùng thông tin engine và phiên bản.

Không phải OCR engine nào cũng trả confidence trên cùng một thang đo. Không so sánh trực tiếp điểm confidence giữa các nhà cung cấp nếu chưa hiệu chuẩn. Hãy xác định ngưỡng dựa trên tập tài liệu đã được con người kiểm tra.

Khi chuẩn hóa text, có thể chuẩn hóa Unicode, bỏ ký tự điều khiển không cần thiết, gộp khoảng trắng thừa và sửa ngắt dòng do layout. Cần cẩn thận với dấu tiếng Việt, mã sản phẩm, số tài khoản, ngày tháng và dấu câu. Không xóa dấu hoặc ghép từ một cách máy móc vì có thể thay đổi ý nghĩa.

Đối với bảng, nên chuyển thành cấu trúc dễ hiểu, ví dụ Markdown table hoặc các cặp nhãn-giá trị có tên cột. Đối với biểu mẫu, giữ quan hệ giữa trường và giá trị. Đối với tài liệu nhiều cột, giữ thứ tự đọc theo vùng thay vì nối các dòng theo tọa độ đơn giản.

## 7. Tạo Document sau khi trích xuất hoặc OCR

Nên chuẩn hóa kết quả thành một mô hình nội bộ chung trước khi đưa vào Spring AI. Ví dụ, mỗi trang có nội dung, phương pháp trích xuất và thông tin chất lượng:

```java
public record ExtractedPage(
    int pageNumber,
    String text,
    String extractionMethod,
    Double confidence
) {}
```

`extractionMethod` có thể là `NATIVE_TEXT` hoặc `OCR`. `confidence` có thể để `null` nếu parser native hoặc OCR engine không cung cấp giá trị tương ứng. Không giả định confidence của OCR luôn có sẵn.

Ví dụ chuyển các trang đã được kiểm tra thành `Document`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class PageDocumentMapper {

    public List<Document> toDocuments(
            String sourceId,
            String sourceVersion,
            String fileName,
            List<ExtractedPage> pages) {

        return pages.stream()
            .filter(page -> page.text() != null && !page.text().isBlank())
            .map(page -> {
                Map<String, Object> metadata = Map.of(
                    "sourceId", sourceId,
                    "sourceVersion", sourceVersion,
                    "fileName", fileName,
                    "pageNumber", page.pageNumber(),
                    "extractionMethod", page.extractionMethod()
                );
                return new Document(page.text(), metadata);
            })
            .toList();
    }
}
```

Ví dụ chỉ đưa metadata cơ bản vào `Document`. Trong ứng dụng thực tế, có thể thêm MIME type, checksum, OCR engine/version, language, confidence, section và tenant ID. Nếu cần lưu confidence có thể null, hãy tạo metadata bằng `HashMap` thay vì `Map.of`, vì `Map.of` không chấp nhận giá trị null.

Sau khi tạo `Document`, thực hiện chunking theo cấu trúc nội dung và bảo đảm metadata nguồn được sao chép sang mọi chunk. Sau đó mới gọi `vectorStore.add(chunks)`. Không tạo embedding cho trang rỗng hoặc trang chỉ có ký tự rác; các trang đó cần được đánh dấu để xem xét hoặc xử lý lại.

## 8. Xử lý tệp lỗi và nội dung không trích xuất được

Không phải lỗi nào cũng giải quyết được bằng OCR. OCR chỉ nhận dạng nội dung ảnh có thể đọc được; nó không sửa được container hỏng, giải mã được file mã hóa hoặc phục hồi byte bị mất.

| Trường hợp | Dấu hiệu | Hướng xử lý |
|---|---|---|
| File bị hỏng | Parser báo lỗi cấu trúc, thiếu trailer hoặc không đọc được trang | Cách ly bản gốc, ghi lỗi parser và yêu cầu tải lại hoặc lấy lại từ nguồn |
| File có mật khẩu | Parser yêu cầu password hoặc không giải mã được | Yêu cầu mật khẩu qua luồng bảo mật được phê duyệt; không thử đoán mật khẩu |
| Định dạng không hỗ trợ | Không có parser phù hợp | Chuyển đổi sang định dạng hỗ trợ ở môi trường an toàn hoặc yêu cầu file khác |
| PDF chỉ có ảnh | Native extraction rỗng nhưng trang render được | OCR theo trang |
| Text layer lỗi font | Có ký tự nhưng nội dung không đọc được | Thử parser khác hoặc OCR ảnh trang để tạo text mới |
| Ảnh mờ hoặc độ phân giải thấp | OCR trả text ít, confidence thấp hoặc sai nhiều | Yêu cầu bản scan tốt hơn hoặc tiền xử lý ảnh; đưa vào kiểm tra thủ công nếu cần |
| Trang trắng hoặc chỉ có hình | Không có nội dung chữ phù hợp | Đánh dấu trang không có text; không tạo chunk rỗng |
| Một phần tài liệu đọc được | Một số trang thành công, một số trang lỗi | Lưu trạng thái `PARTIAL`, giữ số trang lỗi và cho phép xử lý lại riêng |

Khi parser lỗi, cần phân biệt lỗi tạm thời với lỗi xác định. Timeout của dịch vụ OCR hoặc lỗi mạng có thể retry với backoff. File hỏng, định dạng không hỗ trợ hoặc mật khẩu sai thường không tự hết khi retry; cần yêu cầu can thiệp hoặc dữ liệu mới.

Không bỏ qua exception rồi đánh dấu tài liệu đã nạp thành công. Ghi nhận trạng thái rõ ràng, lưu thông tin lỗi có thể chẩn đoán và không đưa nội dung lỗi vào vector store.

## 9. Thiết kế trạng thái ingestion và khả năng chạy lại

Với mỗi nguồn, nên lưu trạng thái xử lý và thời điểm chuyển trạng thái. Một vòng đời tham khảo:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> EXTRACTING: File hợp lệ
    VALIDATING --> REJECTED: File không an toàn hoặc vượt giới hạn
    EXTRACTING --> OCR_PENDING: Cần OCR
    EXTRACTING --> NORMALIZING: Text đạt chất lượng
    OCR_PENDING --> NORMALIZING: OCR có kết quả
    OCR_PENDING --> MANUAL_REVIEW: OCR không đạt
    EXTRACTING --> QUARANTINED: File hỏng hoặc không giải mã được
    NORMALIZING --> CHUNKING
    CHUNKING --> INDEXING
    INDEXING --> COMPLETED
    INDEXING --> RETRY_PENDING: Lỗi tạm thời
    RETRY_PENDING --> INDEXING
    MANUAL_REVIEW --> EXTRACTING: Có bản sửa hoặc quyết định xử lý lại
```

Tên trạng thái có thể tùy chỉnh theo hệ thống. Điều quan trọng là phân biệt file đã nhận, file đang xử lý, file đã trích xuất, file cần OCR, file xử lý một phần, file bị cách ly và file đã được index.

Để hỗ trợ chạy lại an toàn:

1. Tạo `sourceId` và checksum từ file gốc để nhận diện cùng một nội dung đầu vào.
2. Lưu phiên bản parser/OCR và cấu hình đã dùng.
3. Lưu kết quả theo trang để chỉ xử lý lại các trang thất bại khi có thể.
4. Dùng ID ổn định cho chunk và quy trình upsert/xóa phiên bản cũ để tránh bản ghi trùng.
5. Chỉ đánh dấu `COMPLETED` sau khi kiểm tra số chunk và kết quả lưu thành công.

Nếu file được xử lý một phần, hãy lưu danh sách trang thành công và trang thất bại. Không tuyên bố toàn bộ tài liệu đã sẵn sàng khi còn trang quan trọng chưa đọc được.

## 10. Đưa nội dung đã xử lý vào VectorStore

Khi đã có các `Document` hợp lệ, luồng lưu vector vẫn giống pipeline thông thường:

```java
List<Document> pageDocuments = pageDocumentMapper.toDocuments(
    sourceId,
    sourceVersion,
    fileName,
    extractedPages
);

List<Document> chunks = tokenTextSplitter.apply(pageDocuments);
vectorStore.add(chunks);
```

Trong ví dụ, `tokenTextSplitter` là splitter đã được cấu hình và `extractedPages` chỉ chứa các trang đã qua bước kiểm tra. Với tài liệu có bảng hoặc bố cục phức tạp, nên dùng splitter hiểu cấu trúc hoặc chia theo section thay vì cắt chuỗi tùy ý. Cần xác nhận metadata của từng chunk vẫn giữ `sourceId`, `sourceVersion`, `pageNumber` và `extractionMethod`.

OCR và embedding là hai bước có chi phí riêng. OCR tạo văn bản từ ảnh; embedding tạo vector từ văn bản đó. Có thể cache kết quả OCR theo checksum file và phiên bản engine để tránh OCR lại khi chỉ thay đổi cấu hình truy xuất. Khi thay đổi OCR engine hoặc tiền xử lý, hãy đánh giá lại text và cân nhắc tái tạo embedding vì nội dung đầu vào có thể đã thay đổi.

## 11. Đánh giá chất lượng OCR trước khi index

Không nên chỉ kiểm tra OCR có trả về chuỗi hay không. Cần đánh giá chất lượng theo tài liệu và theo trang, đặc biệt với dữ liệu tiếng Việt có dấu, bảng, số liệu và mã định danh.

Các kiểm tra tự động có thể gồm:

- Tỷ lệ trang có text sau trích xuất.
- Số ký tự chữ/số và tỷ lệ ký tự không mong muốn.
- Tỷ lệ trang cần OCR so với tổng số trang.
- Confidence theo engine nếu có và đã hiểu rõ thang đo.
- Phát hiện trang trống bất thường, nội dung lặp hoặc thứ tự trang sai.
- Đối chiếu số trang đã xử lý với số trang của file gốc.

Với tập tài liệu quan trọng, tạo bộ mẫu đã được con người chép/kiểm tra để tính Character Error Rate (CER) hoặc Word Error Rate (WER). Có thể kiểm tra riêng trường nghiệp vụ như số hợp đồng, mã sản phẩm, số tiền và ngày tháng vì một lỗi OCR nhỏ trong các trường này có thể làm thay đổi ý nghĩa đáng kể.

Nên đưa tài liệu có confidence thấp, trang thiếu text hoặc trường quan trọng không hợp lệ vào `MANUAL_REVIEW`. Khi có người sửa, lưu bản text đã hiệu chỉnh và thông tin người/phiên bản xử lý để truy nguyên. Không âm thầm thay nội dung OCR bằng suy đoán của mô hình ngôn ngữ.

## 12. Bảo mật và quyền riêng tư khi dùng OCR

Tài liệu quét có thể chứa thông tin cá nhân, hợp đồng, dữ liệu tài chính hoặc bí mật nội bộ. Trước khi gửi ảnh hoặc PDF tới dịch vụ OCR cloud, cần xác định dữ liệu có được phép chuyển ra ngoài hay không, khu vực lưu trữ, thời gian lưu, điều khoản xử lý và quyền truy cập của nhà cung cấp.

Với OCR cục bộ, giới hạn quyền đọc/ghi của worker, cập nhật engine và trained data, chạy parser trong sandbox và xóa file tạm theo chính sách. Với dịch vụ cloud, dùng xác thực bằng secret manager, mã hóa truyền tải, kiểm soát vùng xử lý và không log nội dung tài liệu. Áp dụng cùng metadata tenant/ACL khi lưu vector để nội dung trích xuất không bị truy vấn bởi người dùng không có quyền.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| PDF hiển thị chữ nhưng parser trả rỗng | PDF thực chất là ảnh quét | Render trang và chạy OCR; giữ số trang trong metadata |
| OCR trả ký tự tiếng Việt sai dấu | Thiếu trained data hoặc ảnh kém chất lượng | Cài đúng ngôn ngữ, deskew/khử nhiễu và đánh giá trên mẫu tiếng Việt |
| Nội dung bị lặp | OCR cả trang đã có text hoặc parser ghép nhiều lớp text | Dùng chiến lược native-first và OCR fallback theo trang; kiểm tra duplicate |
| Bảng bị đảo cột | OCR chỉ trả text tuyến tính, mất layout | Dùng layout/table extraction và giữ nhãn cột/hàng |
| Một vài trang không có kết quả | Trang trắng, ảnh mờ, trang lỗi hoặc OCR timeout | Ghi trạng thái theo trang, retry lỗi tạm thời và đưa lỗi chất lượng vào manual review |
| Tệp lỗi bị retry liên tục | Không phân biệt lỗi xác định với lỗi tạm thời | Phân loại mã lỗi; quarantine file hỏng và chỉ retry lỗi có khả năng phục hồi |
| Vector store chứa chunk rỗng hoặc rác | Không có quality gate trước chunking | Lọc nội dung không hợp lệ, kiểm tra trang và chỉ index dữ liệu đạt chuẩn |
| Tài liệu mới vẫn trả kết quả từ bản cũ | Chunk cũ chưa được thay thế hoặc xóa | Quản lý source version và dọn toàn bộ chunk của phiên bản cũ |

## 14. Ghi nhớ

- Trích xuất text native trước; OCR chỉ chạy cho trang quét hoặc trang không đạt chất lượng trích xuất.
- Đánh giá theo từng trang để xử lý PDF hỗn hợp và tránh OCR lại nội dung đã đọc tốt.
- Giữ số trang, section, cấu trúc bảng, phương pháp trích xuất và confidence nếu có.
- Phân biệt file hỏng, file mã hóa, định dạng không hỗ trợ và lỗi OCR tạm thời; mỗi loại cần cách xử lý khác nhau.
- Không tạo embedding từ trang rỗng hoặc text rác; cách ly và yêu cầu xử lý lại khi không thể khôi phục.
- Lưu trạng thái ingestion, checksum, phiên bản engine và ID ổn định để hỗ trợ retry, audit và cập nhật.
- Chỉ gọi `VectorStore.add(...)` sau khi nội dung đã được chuẩn hóa, kiểm tra chất lượng và gắn metadata nguồn.

Khi OCR và xử lý lỗi được đặt đúng vị trí trong pipeline, ứng dụng Spring AI có thể tiếp nhận cả tài liệu số lẫn tài liệu quét, đồng thời giữ được chất lượng dữ liệu và khả năng truy nguyên trước khi tạo embedding và tìm kiếm ngữ nghĩa.
