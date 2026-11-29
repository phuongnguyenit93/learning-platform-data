# Đọc PDF theo trang hoặc đoạn bằng các PDF DocumentReader

Trong pipeline Spring AI, PDF thường là nguồn tri thức đầu vào cho tìm kiếm ngữ nghĩa và RAG. Trước khi tạo embedding, ứng dụng cần trích xuất nội dung PDF thành các `Document` để có thể làm sạch, chia chunk, bổ sung metadata và đưa vào `VectorStore`.

Spring AI cung cấp các PDF reader với cách phân chia nội dung khác nhau. `PagePdfDocumentReader` phù hợp khi cần giữ ranh giới theo trang; `ParagraphPdfDocumentReader` phù hợp khi muốn tổ chức nội dung theo mục hoặc đoạn dựa trên cấu trúc mục lục được cung cấp. Chọn reader ảnh hưởng trực tiếp đến ngữ cảnh của mỗi `Document`, khả năng trích dẫn nguồn và chất lượng truy xuất sau này.

## 1. Vị trí của PDF DocumentReader trong pipeline

Một PDF reader chuyển tài nguyên PDF thành danh sách `Document`. Mỗi document đầu ra là một đơn vị nội dung mà các bước tiếp theo có thể xử lý độc lập.

```mermaid
flowchart LR
    A[PDF nguồn] --> B[PDF DocumentReader]
    B --> C[List Document]
    C --> D[Làm sạch và bổ sung metadata]
    D --> E[Chunking nếu cần]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
    G --> H[Semantic Search]
    H --> I[RAG context và trích dẫn]
```

Vai trò của các thành phần:

| Thành phần | Vai trò |
|---|---|
| `PagePdfDocumentReader` | Trích xuất PDF và nhóm nội dung theo trang hoặc số trang được cấu hình |
| `ParagraphPdfDocumentReader` | Chia nội dung theo các mục/đoạn dựa trên thông tin mục lục của PDF |
| `Document` | Mang nội dung text và metadata của từng đơn vị đã đọc |
| `DocumentTransformer` | Chuẩn hóa, lọc hoặc chia nhỏ document sau khi đọc |
| `EmbeddingModel` | Chuyển nội dung document thành vector |
| `VectorStore` | Lưu vector, nội dung và metadata để tìm kiếm |

PDF reader chịu trách nhiệm trích xuất và tổ chức nội dung. Nó không tự bảo đảm văn bản được trích xuất đã sạch, cấu trúc bảng chính xác hoặc nội dung đã sẵn sàng để embedding.

## 2. Chuẩn bị dependency

PDF reader nằm trong module tích hợp riêng của Spring AI. Khi dùng Spring AI BOM để quản lý phiên bản, có thể khai báo dependency mà không cần đặt version riêng cho từng artifact:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pdf-document-reader</artifactId>
</dependency>
```

Ví dụ Gradle:

```groovy
dependencies {
    implementation("org.springframework.ai:spring-ai-pdf-document-reader")
}
```

Đảm bảo dependency version tương thích với Spring AI BOM đang dùng. PDF reader dựa trên thư viện xử lý PDF ở tầng dưới; thông thường không cần tự gọi PDFBox khi chỉ dùng abstraction của reader. Nếu dự án có cấu hình dependency hoặc phiên bản PDFBox riêng, hãy kiểm tra xung đột dependency trước khi triển khai.

## 3. Đọc PDF theo trang với PagePdfDocumentReader

### 3.1. Khi nào nên dùng page reader?

`PagePdfDocumentReader` đọc nội dung PDF và tạo document theo trang hoặc nhóm trang. Đây là lựa chọn phù hợp khi:

- Cần trích dẫn chính xác số trang nguồn.
- Tài liệu có bố cục theo trang rõ ràng như hướng dẫn sử dụng, báo cáo hoặc tài liệu kỹ thuật.
- Muốn giữ trang làm đơn vị xử lý trước khi quyết định chunk nhỏ hơn.
- Cần kiểm tra chất lượng trích xuất bằng cách đối chiếu từng trang với PDF gốc.

Nếu cấu hình một trang cho mỗi document, một trang PDF thường tương ứng một `Document`. Nếu cấu hình nhiều trang cho mỗi document, reader gom nội dung của số trang đó thành một đơn vị lớn hơn. Cách gom trang ảnh hưởng đến kích thước nội dung và khả năng truy xuất đoạn chi tiết.

### 3.2. Ví dụ đọc PDF theo từng trang

Ví dụ sau dùng `ClassPathResource` để đọc file nằm trong classpath:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;

public class PdfPageReaderExample {

    public List<Document> readPages() {
        Resource pdf = new ClassPathResource("pdf/operations-manual.pdf");

        PagePdfDocumentReader reader = new PagePdfDocumentReader(
                pdf,
                PdfDocumentReaderConfig.builder()
                        .withPageTopMargin(0)
                        .withPageBottomMargin(0)
                        .withPagesPerDocument(1)
                        .build()
        );

        return reader.get();
    }
}
```

`DocumentReader` cung cấp danh sách document thông qua `get()`. Với cấu hình trên, reader không cắt bỏ phần lề trên/dưới và đặt một trang cho mỗi document. Tên file và package có thể thay đổi giữa các nhánh phiên bản; hãy dùng API tương ứng với Spring AI BOM của dự án.

### 3.3. Ý nghĩa các tùy chọn cấu hình

| Tùy chọn | Ý nghĩa | Khi điều chỉnh |
|---|---|---|
| `withPageTopMargin(...)` | Số vùng phía trên trang cần bỏ qua khi trích xuất | Dùng khi header lặp lại gây nhiễu |
| `withPageBottomMargin(...)` | Số vùng phía dưới trang cần bỏ qua khi trích xuất | Dùng khi footer, số trang hoặc dòng bản quyền lặp lại gây nhiễu |
| `withPagesPerDocument(...)` | Số trang được gom vào một document | Tăng khi nội dung cần ngữ cảnh liên tục qua nhiều trang |

Giá trị margin là tham số bố cục của reader, không phải phần trăm nội dung cần xóa. Hãy kiểm tra đầu ra trước khi tăng margin: header có thể chứa tên chương, mã tài liệu hoặc thông tin phiên bản quan trọng. Nếu cắt quá nhiều, nội dung đầu/cuối trang có thể bị mất.

### 3.4. Một trang hay nhiều trang cho mỗi Document?

Giả sử PDF có 90 trang:

| Cấu hình | Số document gần đúng | Ưu điểm | Hạn chế |
|---|---:|---|---|
| 1 trang/document | 90 | Dễ trích dẫn trang và kiểm tra lỗi | Trang có thể quá ngắn hoặc thiếu ngữ cảnh |
| 3 trang/document | 30 | Giữ ngữ cảnh giữa các trang liền nhau | Kết quả truy xuất có thể chứa phần không liên quan |
| 5 trang/document | 18 | Giảm số document cần lập chỉ mục | Khó xác định đoạn chính xác và có thể vượt giới hạn token |

Số lượng trên chỉ minh họa cho phép chia đều, không tính trang trống hoặc trang bị reader loại bỏ. Không có một cấu hình tốt cho mọi PDF. Hãy xem độ dài văn bản thực tế, mật độ thông tin và cách người dùng đặt câu hỏi để chọn số trang phù hợp.

## 4. Đọc PDF theo mục hoặc đoạn với ParagraphPdfDocumentReader

### 4.1. Khi nào nên dùng paragraph reader?

Một số tài liệu được tổ chức theo chương, mục và tiểu mục. Nếu chỉ chia theo trang, một mục có thể bị tách giữa hai trang, trong khi một trang lại chứa nhiều mục không liên quan. `ParagraphPdfDocumentReader` hỗ trợ cách tổ chức nội dung theo các đoạn hoặc mục dựa trên thông tin mục lục (table of contents, TOC) được cung cấp cho reader.

Kiểu reader này phù hợp khi:

- PDF có mục lục hoặc cấu trúc mục đủ tin cậy.
- Người dùng thường hỏi theo tên chương, mục hoặc chủ đề.
- Cần giữ nội dung trong một mục cùng nhau để embedding có đủ ngữ cảnh.
- Muốn kết quả retrieval tương ứng với đơn vị nội dung có ý nghĩa thay vì chỉ là một trang vật lý.

Paragraph reader phụ thuộc chất lượng TOC và cách TOC ánh xạ tới trang trong PDF. Nếu mục lục sai số trang, thiếu mục hoặc không khớp với phiên bản tài liệu, ranh giới document đầu ra có thể không chính xác.

### 4.2. Chuẩn bị mục lục

Với PDF có cấu trúc, cần xác định tiêu đề mục và trang bắt đầu tương ứng. Tùy cách triển khai và phiên bản reader, TOC có thể được cung cấp dưới dạng tài nguyên riêng theo định dạng mà reader hỗ trợ.

Trước khi dùng TOC, cần kiểm tra:

1. Tiêu đề trong TOC khớp với tiêu đề hiển thị trong PDF.
2. Số trang bắt đầu dùng cùng quy ước với reader (ví dụ trang PDF vật lý hay số trang in trên tài liệu).
3. Mục con được sắp xếp đúng thứ tự.
4. Các mục không bị chồng lấn hoặc bỏ sót trang.
5. TOC thuộc đúng phiên bản PDF đang ingest.

Không nên tự tạo TOC bằng cách đoán số trang từ tên chương. Nếu PDF không có cấu trúc rõ ràng, có thể bắt đầu với page reader rồi thực hiện chunking dựa trên nội dung đã trích xuất.

### 4.3. Khởi tạo ParagraphPdfDocumentReader

Reader paragraph sử dụng PDF cùng thông tin TOC theo hợp đồng của phiên bản Spring AI đang dùng. Mẫu khởi tạo thường có dạng:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.ParagraphPdfDocumentReader;

// pdfLocation và tocLocation là các resource location của ứng dụng.
ParagraphPdfDocumentReader reader = new ParagraphPdfDocumentReader(
        pdfLocation,
        tocLocation
);

List<Document> sections = reader.get();
```

`pdfLocation` trỏ đến PDF; `tocLocation` trỏ đến tài nguyên mục lục có định dạng được reader hỗ trợ. Đoạn mã minh họa ranh giới khởi tạo, không định nghĩa cấu trúc JSON TOC dùng chung cho mọi phiên bản. Hãy kiểm tra constructor và schema TOC của đúng artifact Spring AI đã khai báo.

Nếu reader tạo một document cho mỗi mục, document có thể chứa nhiều trang. Do đó, metadata trang đầu/cuối hoặc tên mục cần được giữ lại để trích dẫn. Hãy đọc `getMetadata()` của kết quả thực tế để xác định metadata do reader cung cấp và bổ sung trường chuẩn hóa của ứng dụng nếu cần.

## 5. So sánh PagePdfDocumentReader và ParagraphPdfDocumentReader

| Tiêu chí | PagePdfDocumentReader | ParagraphPdfDocumentReader |
|---|---|---|
| Đơn vị phân chia | Trang hoặc nhóm trang | Mục/đoạn theo TOC |
| Đầu vào bổ sung | Cấu hình trang và margin | Thông tin mục lục phù hợp |
| Phụ thuộc cấu trúc PDF | Thấp hơn; chủ yếu cần trích xuất được text | Cao hơn; TOC phải khớp PDF |
| Khả năng trích dẫn | Thuận tiện theo số trang | Thuận tiện theo mục; cần giữ phạm vi trang |
| Tình huống phù hợp | Báo cáo, tài liệu ngắn, PDF không có TOC tin cậy | Sách, handbook, quy trình có chương/mục rõ |
| Rủi ro chính | Một trang có thể cắt ngang ý hoặc chứa nhiều chủ đề | TOC sai có thể tạo ranh giới mục sai |

Không nhất thiết phải chọn duy nhất một cách chia. Một pipeline có thể đọc PDF theo trang, sau đó dùng bước phân đoạn dựa trên heading để tạo chunk theo mục. Cách này hữu ích khi PDF không có TOC chuẩn nhưng vẫn có tiêu đề được trích xuất tương đối tốt.

## 6. Đọc và kiểm tra kết quả Document

Sau khi gọi `get()`, nên kiểm tra số lượng document, nội dung và metadata trước khi chuyển sang bước embedding.

```java
List<Document> pages = reader.get();

for (int i = 0; i < pages.size(); i++) {
    Document page = pages.get(i);

    System.out.println("Document ID: " + page.getId());
    System.out.println("Metadata: " + page.getMetadata());
    System.out.println("Text length: "
            + (page.getText() == null ? 0 : page.getText().length()));
}
```

Không nên mặc định key metadata trang có cùng tên giữa mọi reader hoặc phiên bản. Hãy inspect metadata đầu ra, rồi ánh xạ thông tin nguồn sang một schema thống nhất trong ứng dụng, ví dụ:

| Trường chuẩn hóa | Ví dụ | Mục đích |
|---|---|---|
| `source` | `operations-manual.pdf` | Tên nguồn |
| `documentId` | `operations-manual-v4` | Định danh tài liệu gốc |
| `pageStart` | `12` | Trang bắt đầu |
| `pageEnd` | `14` | Trang kết thúc |
| `section` | `4.2 Restart procedure` | Mục nguồn nếu xác định được |
| `version` | `4.0` | Phiên bản tài liệu |
| `ingestedAt` | thời điểm ingest | Theo dõi lần xử lý |

Nếu reader chỉ trả về trang bắt đầu, đừng tự suy ra `pageEnd` khi document có thể đã gom nhiều trang. Lưu phạm vi trang từ cấu hình hoặc từ TOC đáng tin cậy.

## 7. Xử lý PDF scan và PDF có bố cục phức tạp

### 7.1. PDF có text layer và PDF scan

PDF có thể chứa văn bản có thể chọn/copy, hoặc chỉ chứa hình ảnh của từng trang.

- **PDF có text layer:** PDF reader có thể trích xuất ký tự trực tiếp.
- **PDF scan:** mỗi trang chủ yếu là ảnh; reader trích xuất text thông thường có thể trả về nội dung rỗng hoặc rất ít.

Với PDF scan, cần OCR trước hoặc dùng một pipeline OCR phù hợp. Sau OCR, tạo text cùng metadata trang và nguồn rồi mới đưa vào các bước chunking, embedding và lưu vector. OCR có thể nhầm ký tự, dấu tiếng Việt, số liệu hoặc bảng; nội dung quan trọng phải được kiểm tra bằng đối chiếu với ảnh gốc.

### 7.2. Bảng, nhiều cột, header và footer

PDF được thiết kế để hiển thị, không nhất thiết lưu cấu trúc đọc tuyến tính. Các vấn đề thường gặp:

- Văn bản hai cột bị nối sai thứ tự.
- Bảng mất quan hệ giữa tiêu đề cột và giá trị.
- Header/footer lặp lại xuất hiện trong mọi document.
- Chú thích cuối trang bị chèn vào giữa đoạn.
- Tiêu đề chương nằm cuối trang nhưng nội dung bắt đầu ở trang sau.
- Ký tự đặc biệt, dấu gạch nối cuối dòng hoặc dấu tiếng Việt bị trích xuất sai.

Hãy lấy mẫu ở các trang đại diện: trang thường, trang có bảng, trang có hình, trang hai cột và trang mở đầu chương. Nếu reader không giữ được cấu trúc cần thiết, cân nhắc tiền xử lý riêng cho loại trang đó thay vì áp dụng một quy tắc làm sạch chung cho toàn bộ PDF.

### 7.3. Không loại bỏ nội dung chỉ vì trông giống nhiễu

Header/footer có thể là nhiễu nếu chỉ lặp tên đơn vị phát hành, nhưng cũng có thể chứa phân loại bảo mật, mã tài liệu hoặc phiên bản. Trước khi cắt margin hay xóa chuỗi lặp, hãy xác định ý nghĩa nghiệp vụ của chúng.

Với tài liệu có bảng, cần giữ đơn vị và tiêu đề cột. Ví dụ `95` không có ngữ nghĩa đầy đủ nếu mất nhãn `p95 latency (ms)`. Với quy trình bảo mật, không loại các từ phủ định, điều kiện hoặc ngoại lệ vì chúng có thể thay đổi hoàn toàn nội dung chính sách.

## 8. Làm sạch và chia chunk sau khi đọc PDF

Một page document chưa chắc là chunk tối ưu cho embedding. Trang có thể chứa nhiều chủ đề hoặc dài hơn giới hạn token của model. Ngược lại, trang chỉ có vài dòng có thể cần ghép với trang kế tiếp để đủ ngữ cảnh.

Quy trình xử lý thường gồm:

1. Chuẩn hóa khoảng trắng và ký tự xuống dòng do PDF extraction tạo ra.
2. Loại bỏ header/footer lặp lại đã xác định là không cần thiết.
3. Khôi phục tiêu đề, mục, bảng và danh sách theo cấu trúc hợp lý.
4. Chia theo heading, đoạn hoặc token tùy loại nội dung.
5. Giữ overlap vừa đủ khi đoạn bị cắt ở ranh giới nội dung.
6. Bổ sung ID cha, số trang và tên mục vào metadata.
7. Kiểm tra kích thước chunk so với giới hạn embedding model.

Ví dụ metadata cho chunk được tạo từ trang PDF:

```java
Document chunk = Document.builder()
        .id("operations-manual-v4:section-4-2:chunk-001")
        .text("Trước khi restart dịch vụ, cần kiểm tra trạng thái health check...")
        .metadata("source", "operations-manual.pdf")
        .metadata("documentId", "operations-manual-v4")
        .metadata("section", "4.2 Restart procedure")
        .metadata("pageStart", 12)
        .metadata("pageEnd", 13)
        .build();
```

Đây là document sau bước biến đổi, không phải output nguyên trạng bắt buộc của PDF reader. ID chunk nên ổn định theo tài liệu, phiên bản và vị trí logic để hỗ trợ cập nhật hoặc re-index.

## 9. Đưa PDF Document vào VectorStore

Sau khi đọc, làm sạch và bổ sung metadata, ứng dụng có thể thêm document vào `VectorStore`. Vector store thường gọi `EmbeddingModel` đã cấu hình để tạo vector và lưu cùng nội dung/metadata.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;

public class PdfIngestionService {

    private final VectorStore vectorStore;

    public PdfIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexPdf(PagePdfDocumentReader reader) {
        List<Document> pages = reader.get();

        List<Document> prepared = pages.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .toList();

        vectorStore.add(prepared);
    }
}
```

Ví dụ này minh họa bước chuyển document đã đọc vào vector store. Trong ứng dụng thực tế, nên bổ sung bước chuẩn hóa, metadata nguồn, chunking, kiểm tra chất lượng và xử lý phiên bản trước khi gọi `add`. Nếu reader được tạo bên trong service, có thể inject `Resource` hoặc một factory để quản lý đường dẫn PDF rõ ràng.

Không nên gọi `vectorStore.add()` trực tiếp trên kết quả thô nếu PDF có text rỗng, nội dung lặp hoặc metadata thiếu nguồn. Khi tài liệu thay đổi, cần xóa hoặc cập nhật các chunk cũ theo ID và version để retrieval không trộn hai phiên bản.

## 10. Truy xuất và trích dẫn về trang PDF

Khi retrieval trả về một chunk, metadata nguồn giúp ứng dụng hiển thị tài liệu và trang liên quan. Ví dụ, câu trả lời có thể dẫn “Operations Manual, trang 12–13, mục 4.2”.

Để trích dẫn đáng tin cậy:

- Giữ tên file hoặc URL nguồn.
- Lưu số trang vật lý hoặc phạm vi trang rõ ràng.
- Nếu dùng paragraph reader, giữ tên mục và phạm vi trang tương ứng.
- Giữ version hoặc thời điểm hiệu lực của PDF.
- Không suy ra số trang từ thứ tự document nếu reader đã gom hoặc loại trang.
- Khi chunk được ghép từ nhiều trang, lưu toàn bộ phạm vi nguồn cần thiết.

Metadata phục vụ trích dẫn cần được kiểm tra cùng nội dung gốc. Một chunk có thể chứa text trích xuất từ nhiều vùng trang; nếu cần audit, nên giữ thêm định danh tài liệu và khả năng mở lại PDF gốc.

## 11. Các lỗi thường gặp khi đọc PDF

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Document có text rỗng | PDF scan hoặc font encoding không chuẩn | OCR hoặc dùng extractor phù hợp; kiểm tra trang gốc |
| Header/footer lặp trong mọi chunk | Margin chưa cấu hình hoặc chưa làm sạch | Kiểm tra nội dung lặp và điều chỉnh có chọn lọc |
| Mất dòng đầu/cuối trang | Margin cắt quá lớn | Giảm margin và kiểm tra trang mẫu |
| Bảng bị đảo cột | PDF không lưu cấu trúc bảng rõ ràng | Dùng bộ trích xuất bảng hoặc tiền xử lý chuyên biệt |
| Đoạn bị chia giữa hai trang | Page reader tạo document theo trang | Ghép trang hoặc chunk lại theo heading/paragraph |
| Mục lục trỏ sai nội dung | TOC không khớp phiên bản hoặc quy ước số trang | Đồng bộ TOC và PDF, kiểm tra mapping trang |
| Kết quả retrieval thiếu nguồn | Không giữ metadata nguồn/trang | Bổ sung metadata trước khi index |
| Trộn nội dung phiên bản cũ và mới | Không cập nhật/xóa chunk cũ | Dùng ID ổn định, version và quy trình re-index |
| Chunk quá dài | Gom quá nhiều trang hoặc mục | Chia nhỏ theo heading/token trước embedding |
| Chunk quá ngắn | Một trang ít nội dung hoặc mục lục quá chi tiết | Ghép đoạn liên quan và giữ metadata phạm vi |

## 12. Checklist triển khai

Trước khi ingest PDF vào hệ thống Spring AI, hãy kiểm tra:

- [ ] Đã khai báo PDF reader dependency tương thích với Spring AI BOM.
- [ ] Đã xác định PDF có text layer hay cần OCR.
- [ ] Đã chọn page reader hoặc paragraph reader theo cấu trúc tài liệu.
- [ ] Nếu dùng paragraph reader, TOC khớp đúng PDF và số trang.
- [ ] Đã kiểm tra trang có bảng, nhiều cột, hình, header/footer và dấu tiếng Việt.
- [ ] Margin và số trang mỗi document không làm mất nội dung quan trọng.
- [ ] Document đầu ra có text hợp lệ và metadata nguồn.
- [ ] Chunk giữ tiêu đề, điều kiện, đơn vị và ngữ cảnh cần thiết.
- [ ] ID chunk ổn định theo tài liệu và phiên bản.
- [ ] Metadata có trang bắt đầu/kết thúc hoặc tên mục để trích dẫn.
- [ ] Đã kiểm tra kích thước chunk so với giới hạn model embedding.
- [ ] Có chiến lược cập nhật và xóa chunk khi PDF thay đổi.

## 13. Ghi nhớ

- PDF reader chuyển nội dung PDF thành danh sách `Document` để pipeline Spring AI xử lý.
- `PagePdfDocumentReader` phù hợp khi cần giữ nội dung theo trang hoặc nhóm trang.
- `ParagraphPdfDocumentReader` phù hợp khi PDF có TOC đáng tin cậy và cần phân chia theo mục/đoạn.
- Page reader đơn giản hơn khi PDF không có cấu trúc mục lục; có thể chunk lại sau khi đọc.
- PDF scan cần OCR trước khi tạo embedding từ text; OCR và trích xuất bảng cần được kiểm tra.
- Metadata nguồn, trang, mục và phiên bản là điều kiện quan trọng để truy vết và trích dẫn.
- Chất lượng embedding phụ thuộc chất lượng text extraction, chunking và metadata ngay từ bước đọc dữ liệu.

Khi chọn đúng cách đọc PDF và giữ được nguồn của từng đoạn, ứng dụng Spring AI có thể tạo embedding từ nội dung có cấu trúc hơn, truy xuất chính xác hơn và trích dẫn được về trang hoặc mục trong tài liệu gốc.
