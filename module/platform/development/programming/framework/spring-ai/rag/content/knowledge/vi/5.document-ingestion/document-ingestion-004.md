# Đọc PDF theo trang và xử lý header, footer hoặc thứ tự văn bản

PDF là nguồn tài liệu phổ biến trong ứng dụng Retrieval-Augmented Generation (RAG), nhưng nội dung bên trong PDF không phải lúc nào cũng được lưu theo thứ tự người đọc nhìn thấy. Một trang có thể chứa nhiều cột, bảng, chú thích, header, footer, số trang hoặc ảnh scan. Nếu trích xuất văn bản không đúng, các bước chia chunk và embedding sẽ lập chỉ mục cho nội dung bị lặp, thiếu hoặc sai thứ tự; kết quả truy xuất và câu trả lời sau đó cũng bị ảnh hưởng.

Với Spring AI, `PagePdfDocumentReader` có thể đọc PDF và tạo các `Document` theo trang. Đây là điểm bắt đầu phù hợp khi cần giữ ranh giới trang để dẫn nguồn hoặc xử lý từng trang độc lập. Tuy nhiên, đọc theo trang không tự giải quyết mọi vấn đề về bố cục. Nhóm phát triển vẫn cần kiểm tra chất lượng văn bản trích xuất, loại header/footer lặp có kiểm soát, phục hồi thứ tự đọc và chọn OCR hoặc bộ trích xuất hiểu layout khi PDF phức tạp.

## 1. Hiểu cấu trúc PDF trước khi trích xuất

PDF mô tả cách hiển thị nội dung trên trang. Tùy cách tạo file, văn bản có thể được lưu dưới dạng các ký tự và tọa độ, các glyph được vẽ riêng lẻ, hoặc hình ảnh raster. Vì vậy, có thể gặp ba nhóm chính:

- **PDF có lớp văn bản:** có thể chọn và sao chép chữ. Thư viện trích xuất văn bản thường đọc được nội dung, nhưng thứ tự các đoạn vẫn có thể không giống thứ tự đọc.
- **PDF scan:** mỗi trang chủ yếu là ảnh. Cần OCR để nhận dạng ký tự; chất lượng phụ thuộc độ phân giải, độ nghiêng, nền, font và ngôn ngữ.
- **PDF hỗn hợp:** có trang chứa văn bản thật, trang scan, ảnh, bảng hoặc biểu đồ. Pipeline có thể cần kết hợp trích xuất văn bản và OCR.

Ngoài nội dung chính, tài liệu thường có header và footer lặp lại như tên tổ chức, tên báo cáo, mã tài liệu, nhãn bảo mật, ngày phát hành và số trang. Một số file có mục lục, chú thích cuối trang hoặc phần ghi chú bên lề. Các thành phần này có thể hữu ích trong một số trường hợp, nên không thể xóa mọi dòng ở đầu hoặc cuối trang một cách máy móc.

## 2. Đọc PDF theo từng trang bằng Spring AI

Spring AI có module PDF document reader. Trong dòng Spring AI 1.x, dependency thường dùng là `spring-ai-pdf-document-reader`:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pdf-document-reader</artifactId>
</dependency>
```

Phiên bản được quản lý qua Spring AI BOM. Nếu dự án đang dùng một release train khác, hãy kiểm tra artifact và API tương ứng trong tài liệu của đúng phiên bản.

`PagePdfDocumentReader` đọc nội dung PDF thành các `Document`. Có thể cấu hình số trang gộp vào một `Document`; đặt một trang cho mỗi document giúp giữ ranh giới trang rõ ràng:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;

PagePdfDocumentReader reader = new PagePdfDocumentReader(
    "classpath:/docs/employee-handbook.pdf",
    PdfDocumentReaderConfig.builder()
        .withPageTopMargin(0)
        .withPageBottomMargin(0)
        .withPagesPerDocument(1)
        .build()
);

List<Document> pages = reader.get();
```

Ví dụ đặt top/bottom margin bằng 0 để bắt đầu với toàn bộ vùng trang. Nếu muốn cắt vùng đầu hoặc cuối trang ngay trong reader, có thể điều chỉnh margin sau khi kiểm tra một số trang mẫu. Giá trị margin và đơn vị của chúng cần đối chiếu API phiên bản đang dùng; không đặt margin lớn chỉ dựa trên một trang vì có thể cắt mất tiêu đề hoặc nội dung hợp lệ.

Với cấu hình một trang trên mỗi document, ứng dụng có thể bổ sung `sourceId`, số trang và metadata nguồn trước khi đưa tài liệu vào bước làm sạch hoặc chunking. Nên kiểm tra metadata do reader tạo ra ở phiên bản cụ thể, rồi giữ lại các trường có ích thay vì giả định tên khóa hoặc cách đánh số trang giống nhau ở mọi adapter.

```java
List<Document> pageDocuments = reader.get();
List<Document> enrichedPages = new ArrayList<>();

for (int index = 0; index < pageDocuments.size(); index++) {
    Document page = pageDocuments.get(index);
    Map<String, Object> metadata = new HashMap<>(page.getMetadata());
    metadata.put("sourceId", sourceId);
    metadata.put("pageNumber", index + 1);
    metadata.put("contentType", "application/pdf");

    Document enriched = Document.builder()
        .id(page.getId())
        .text(page.getText())
        .metadata(metadata)
        .build();

    enrichedPages.add(enriched);
}
```

Đoạn mã giả định reader trả một document cho mỗi trang và giữ đúng thứ tự trang. Nếu cấu hình gộp nhiều trang vào một document, không thể gán `pageNumber = index + 1` như trên; cần lấy dải trang từ metadata hoặc tự quản lý ánh xạ trong bước đọc. Cũng cần bảo đảm `sourceId` được lấy từ hệ thống nguồn đáng tin cậy.

### Vì sao nên giữ từng trang ở giai đoạn đầu?

Giữ từng trang giúp nhóm phát triển:

- Xác định trang nào có lỗi trích xuất hoặc OCR.
- Loại header/footer theo tần suất trên nhiều trang.
- Giữ metadata trang để tạo citations.
- Tránh chunk vượt qua ranh giới trang khi cần dẫn nguồn chính xác.
- Tái xử lý riêng trang bị lỗi mà không cần đọc lại toàn bộ tài liệu.

Sau khi làm sạch, có thể gộp các trang liền kề hoặc chia nhỏ hơn theo tiêu đề và kích thước token. Metadata của chunk cuối cùng nên giữ trang bắt đầu và trang kết thúc, hoặc danh sách trang nguồn nếu chunk trải qua nhiều trang.

## 3. Header và footer ảnh hưởng đến RAG như thế nào?

Giả sử một báo cáo 80 trang có header “Công ty ABC — Báo cáo vận hành 2026” ở mọi trang và footer “Tài liệu nội bộ — Trang n”. Nếu các dòng này được đưa vào mọi chunk, chúng sẽ xuất hiện trong vector index với tần suất cao. Truy vấn về “báo cáo vận hành” có thể trả về nhiều chunk chỉ vì header giống nhau, dù nội dung chính không liên quan.

Header/footer lặp có thể gây ra:

- **Nhiễu embedding:** vector phản ánh cụm từ lặp nhiều hơn nội dung phân biệt của trang.
- **Kết quả trùng lặp:** nhiều chunk từ các trang khác nhau có phần văn bản giống nhau.
- **Sai ngữ cảnh:** mô hình nhận nhiều dòng hành chính nhưng thiếu nội dung giải thích.
- **Tốn token và chi phí:** prompt chứa phần lặp lại không giúp trả lời câu hỏi.
- **Mất khả năng truy vết nếu xóa sai:** một dòng giống nhau ở đầu trang có thể là tiêu đề mục thật, không phải header.

Trước khi loại bỏ, cần phân biệt header/footer mang tính trang trí với thông tin có ý nghĩa. Tên tài liệu, mã chính sách, nhãn bảo mật hoặc ngày hiệu lực có thể cần được giữ trong metadata, ngay cả khi loại chúng khỏi phần text của chunk.

## 4. Phát hiện và loại header/footer lặp

### 4.1. Dùng vùng lề và tần suất xuất hiện

Một cách tiếp cận thực tế là xác định các dòng xuất hiện ở vùng đầu/cuối của nhiều trang. Có thể chuẩn hóa dòng trước khi so sánh: trim khoảng trắng, gom nhiều khoảng trắng thành một, chuẩn hóa chữ hoa/thường và thay số trang biến đổi bằng mẫu. Sau đó đếm tần suất xuất hiện trong một tập trang.

Ví dụ footer `Trang 1 / 80`, `Trang 2 / 80` có nội dung thay đổi ở số trang. Có thể nhận diện mẫu `Trang {n} / 80` hoặc dùng biểu thức chính quy thay chuỗi số bằng placeholder trước khi thống kê. Không nên chỉ so sánh chuỗi nguyên văn vì số trang khác nhau khiến footer không được nhận diện là lặp.

Một thuật toán heuristic có thể thực hiện như sau:

1. Tách nội dung mỗi trang thành các dòng không rỗng.
2. Chỉ xem xét một số dòng đầu và cuối trang, chẳng hạn ba dòng mỗi vùng.
3. Chuẩn hóa từng dòng, bao gồm số trang hoặc ngày nếu mẫu đó đã được xác nhận.
4. Đếm số trang có chứa dòng/mẫu đó trong vùng lề.
5. Đánh dấu là header/footer ứng viên nếu xuất hiện trên một tỷ lệ trang đủ cao, ví dụ 60–80%.
6. Kiểm tra các ứng viên trên trang đầu, trang cuối và các trang có bố cục khác biệt trước khi xóa.
7. Lưu lại quy tắc và số dòng đã loại để có thể giải thích hoặc tái xử lý.

Ngưỡng 60–80% chỉ là điểm bắt đầu để thử nghiệm, không phải quy tắc chung. Với báo cáo có nhiều chương, header có thể đổi theo chương. Có thể thống kê theo nhóm trang hoặc theo mẫu bố cục thay vì toàn bộ tài liệu.

### 4.2. Ví dụ lọc dòng lặp trong vùng lề

Đoạn Java sau minh họa ý tưởng thống kê các dòng ở ba vị trí đầu và cuối trang. Đây là logic hậu xử lý do ứng dụng tự triển khai, không phải API có sẵn của Spring AI:

```java
static String normalizeMarginLine(String line) {
    return line.trim()
        .replaceAll("\\s+", " ")
        .replaceAll("(?i)trang\\s+\\d+", "trang #")
        .toLowerCase(Locale.ROOT);
}

static Set<String> findRepeatedMarginLines(
    List<List<String>> pages,
    double minimumPageRatio
) {
    Map<String, Integer> pageCounts = new HashMap<>();

    for (List<String> page : pages) {
        List<String> nonBlank = page.stream()
            .map(String::trim)
            .filter(line -> !line.isEmpty())
            .toList();

        Set<String> candidates = new HashSet<>();
        int marginSize = Math.min(3, nonBlank.size());

        for (int i = 0; i < marginSize; i++) {
            candidates.add(normalizeMarginLine(nonBlank.get(i)));
            candidates.add(normalizeMarginLine(
                nonBlank.get(nonBlank.size() - 1 - i)
            ));
        }

        candidates.forEach(key ->
            pageCounts.merge(key, 1, Integer::sum)
        );
    }

    return pageCounts.entrySet().stream()
        .filter(entry ->
            entry.getValue() >= Math.ceil(pages.size() * minimumPageRatio)
        )
        .map(Map.Entry::getKey)
        .collect(Collectors.toSet());
}
```

Đoạn mã chỉ minh họa cách tìm ứng viên; nó chưa thực hiện bước xóa và chưa xử lý mọi trường hợp như dòng header/footer bị ngắt thành nhiều dòng, số trang có định dạng khác nhau hoặc tiêu đề mục lặp. Trong production, cần giữ vị trí dòng để chỉ xóa ứng viên khi nó xuất hiện đúng vùng lề, áp dụng danh sách ngoại lệ và kiểm tra trước/sau trên tài liệu mẫu. Không xóa một dòng ở giữa trang chỉ vì nội dung của nó giống header.

### 4.3. Không xóa thông tin có ý nghĩa

Một số dòng lặp vẫn cần cho RAG. Ví dụ, nhãn “Mật” có thể là thông tin phân loại; mã tài liệu có thể giúp người dùng xác định nguồn; ngày hiệu lực có thể phân biệt các phiên bản. Thay vì đưa chúng vào text mọi chunk, có thể lưu trong metadata cấp tài liệu hoặc chunk.

Nên giữ bản trích xuất gốc hoặc bản snapshot bất biến trước khi làm sạch. Khi có tranh chấp về citations hoặc cần cải thiện thuật toán, nhóm có thể tái xử lý từ bản gốc thay vì phải tải lại tài liệu nguồn.

## 5. Khôi phục thứ tự đọc của văn bản

### 5.1. Vì sao thứ tự trích xuất có thể sai?

Một trang PDF có thể được vẽ theo thứ tự khác thứ tự đọc. Ví dụ, phần mềm xuất PDF có thể ghi toàn bộ dòng ở cột trái rồi mới đến cột phải, hoặc lưu tiêu đề, số trang và nội dung theo thứ tự đối tượng đồ họa. Bộ trích xuất văn bản đơn giản có thể tạo ra kết quả xen kẽ hai cột hoặc đặt chú thích vào giữa đoạn văn.

Các trường hợp thường gặp:

- **Bố cục hai hoặc nhiều cột:** câu cuối cột trái bị nối với câu đầu cột phải sai vị trí.
- **Bảng:** các ô được đọc theo tọa độ hoặc thứ tự nội bộ, làm dữ liệu hàng/cột bị trộn.
- **Header và footnote:** tiêu đề trang hoặc chú thích chen vào giữa đoạn văn.
- **Text box và sidebar:** ghi chú bên lề bị nối vào nội dung chính.
- **Chữ có thứ tự glyph bất thường:** ký tự bị đảo, mất dấu hoặc tách rời.
- **PDF scan:** OCR đọc sai thứ tự vùng hoặc nhầm cột.

Đọc từng trang giúp cô lập lỗi theo trang nhưng không đảm bảo thứ tự đọc đúng. Cần đánh giá kết quả trích xuất bằng cách so sánh với cách bố trí trực quan của trang.

### 5.2. Chiến lược phục hồi thứ tự

Với tài liệu đơn giản, thứ tự văn bản do PDF reader trả về có thể đủ dùng. Với trang nhiều cột hoặc có bảng, cần bộ trích xuất hiểu layout và xác định các khối văn bản theo tọa độ. Quy trình tổng quát:

1. Nhận diện vùng nội dung chính, vùng header/footer, bảng, ảnh và sidebar.
2. Phân nhóm khối theo cột hoặc vùng bố cục.
3. Sắp xếp khối từ trên xuống dưới trong từng vùng.
4. Với nhiều cột, đọc hết cột theo quy tắc của tài liệu rồi chuyển sang cột tiếp theo.
5. Xử lý tiêu đề, chú thích, bảng và footnote theo quan hệ với nội dung liên quan.
6. Ghép dòng bị ngắt ở cuối trang với trang kế tiếp khi câu hoặc đoạn văn còn tiếp tục.
7. Lưu locator để có thể mở lại trang và vùng gốc.

Không nên sắp xếp toàn bộ text block chỉ theo tọa độ Y rồi X nếu tài liệu có nhiều cột. Cách đó có thể xen kẽ dòng của cột trái và cột phải. Cần nhận diện cột trước, sau đó mới sắp xếp nội bộ từng cột. Với bảng, nên giữ cấu trúc hàng/cột hoặc chuyển thành dạng văn bản có tên cột rõ ràng.

### 5.3. Nối từ bị ngắt dòng và ngắt trang

PDF có thể ngắt một từ bằng dấu gạch nối ở cuối dòng, ví dụ `xác thực` bị hiển thị thành `xác` ở cuối dòng và `thực` ở dòng tiếp theo; hoặc từ tiếng Anh `authenti-` rồi `cation`. Không phải mọi dấu gạch nối cuối dòng đều là dấu ngắt từ: có thể đó là dấu gạch nối hợp lệ trong thuật ngữ hoặc tên riêng.

Chỉ nối từ khi có đủ căn cứ, chẳng hạn dấu gạch nối nằm ở cuối dòng, từ tiếp theo bắt đầu bằng chữ thường, và quy tắc ngôn ngữ cho phép. Giữ lại bản gốc để kiểm tra. Khi nối đoạn qua trang, không ghép hai nội dung khác mục chỉ vì trang sau bắt đầu bằng chữ thường; có thể cần kiểm tra tiêu đề, footer và cấu trúc đoạn.

## 6. PDF scan và OCR

Nếu trang không có lớp văn bản, `PagePdfDocumentReader` dựa trên trích xuất text thông thường sẽ không tạo ra nội dung hữu ích. Cần thêm bước OCR hoặc một dịch vụ/document parser có khả năng nhận dạng ảnh.

Pipeline OCR nên thực hiện:

- Render trang ở độ phân giải đủ cho font và kích thước chữ thực tế.
- Phát hiện hướng trang, xoay và hiệu chỉnh độ nghiêng.
- Chọn ngôn ngữ OCR phù hợp, ví dụ tiếng Việt và tiếng Anh nếu tài liệu có cả hai.
- Nhận diện vùng văn bản, bảng, ảnh và thứ tự đọc nếu công cụ hỗ trợ layout.
- Lưu confidence hoặc trạng thái nhận dạng để phát hiện trang chất lượng thấp.
- Giữ số trang và thông tin vị trí của vùng OCR để dẫn nguồn.

Không nên coi OCR thành công về mặt kỹ thuật là văn bản đã chính xác. Các ký tự như `0/O`, `1/l`, dấu tiếng Việt, dấu thập phân, mã sản phẩm và mã lỗi dễ bị nhận nhầm. Với tài liệu pháp lý, tài chính, quy trình hoặc thông tin có ảnh hưởng cao, cần kiểm tra thủ công mẫu hoặc đặt ngưỡng chất lượng trước khi lập chỉ mục.

Một cách triển khai là dùng Spring AI PDF reader cho PDF có text layer và chuyển các trang scan sang pipeline OCR riêng. Sau OCR, kết quả vẫn có thể được biểu diễn thành `Document` với metadata `sourceId`, `pageNumber`, `ocrEngine`, `ocrConfidence` và locator vùng nếu công cụ cung cấp. Như vậy, các bước chunking, embedding và indexing phía sau có thể dùng chung một mô hình dữ liệu.

## 7. Giữ cấu trúc trang và metadata khi làm sạch

Không nên chỉ nối toàn bộ text của mọi trang thành một chuỗi rồi bỏ metadata. Sau khi làm sạch, mỗi `Document` nên giữ các trường tối thiểu:

| Metadata | Ý nghĩa |
|---|---|
| `sourceId` | Định danh tài liệu logic |
| `sourceVersion` | Phiên bản PDF hoặc checksum nội dung |
| `pageNumber` hoặc `pageStart`, `pageEnd` | Trang nguồn của nội dung |
| `extractor` và `extractorVersion` | Công cụ và phiên bản trích xuất |
| `cleanerVersion` | Phiên bản quy tắc loại header/footer và chuẩn hóa |
| `layoutType` | Bố cục như `single-column`, `two-column`, `table-heavy`, `scan` |
| `ocrConfidence` | Độ tin cậy OCR nếu áp dụng |
| `sectionPath` | Tiêu đề/mục chứa đoạn nếu nhận diện được |

Khi chia chunk từ nội dung một trang, metadata có thể giữ một `pageNumber`. Khi chunk trải qua nhiều trang, nên lưu `pageStart` và `pageEnd` hoặc một danh sách trang. Không gán trang bắt đầu cho toàn bộ chunk nếu nội dung có bằng chứng từ nhiều trang.

Các bước làm sạch nên có thể lặp lại: cùng một bản PDF và cùng phiên bản quy tắc phải tạo ra kết quả ổn định. Hãy lưu checksum văn bản đầu vào và phiên bản extractor/cleaner để biết khi nào cần tái lập chỉ mục.

## 8. Ví dụ pipeline xử lý PDF theo trang

Luồng xử lý có thể tổ chức thành các bước sau:

```mermaid
flowchart TD
    A[PDF nguồn] --> B[Kiểm tra file và số trang]
    B --> C{Có text layer?}
    C -->|Có| D[PagePdfDocumentReader]
    C -->|Không hoặc kém chất lượng| E[Render và OCR]
    D --> F[Document theo trang]
    E --> F
    F --> G[Thống kê header/footer lặp]
    G --> H[Loại ứng viên đã xác minh]
    H --> I[Kiểm tra thứ tự đọc và layout]
    I --> J[Chuẩn hóa và giữ page metadata]
    J --> K[Chunking]
    K --> L[Embedding và VectorStore]
```

Một quy trình hậu xử lý có thể chia thành các service riêng:

```java
public interface PdfPageExtractor {
    List<Document> extract(Resource pdfResource);
}

public interface PageTextCleaner {
    List<Document> removeRepeatedMarginText(List<Document> pages);
}

public interface ReadingOrderResolver {
    List<Document> resolve(List<Document> pages);
}

public interface PdfQualityInspector {
    List<PageQualityIssue> inspect(List<Document> pages);
}
```

Các interface trên là ví dụ tổ chức code của ứng dụng, không phải API Spring AI. `PdfQualityInspector` có thể phát hiện trang rỗng, tỷ lệ ký tự bất thường, ký tự thay thế, text quá ngắn, hoặc dòng lặp quá nhiều. Với lỗi bố cục phức tạp, `ReadingOrderResolver` nên nhận dữ liệu block/tọa độ từ một parser hiểu layout; chỉ truyền chuỗi text thuần sẽ không đủ thông tin để khôi phục thứ tự chính xác.

## 9. Kiểm tra chất lượng trước khi lập chỉ mục

Trước khi tạo embedding, cần có bước kiểm tra đầu ra trích xuất. Một số phép kiểm tra hữu ích:

- So sánh số trang trong PDF với số page document được tạo.
- Tìm trang rỗng hoặc có lượng text bất thường so với các trang lân cận.
- Đo tỷ lệ ký tự không hợp lệ, ký tự thay thế `�`, ký tự điều khiển và chuỗi lặp.
- Kiểm tra header/footer đã bị loại đúng vùng và không làm mất tiêu đề hoặc nội dung chính.
- Kiểm tra thứ tự đọc của trang nhiều cột, bảng và footnote bằng cách đối chiếu trực quan một tập mẫu.
- Kiểm tra tiếng Việt có dấu, số liệu, đơn vị, mã định danh và dấu câu.
- Kiểm tra metadata trang, nguồn, version và locator được giữ qua các bước chunking.

Nên tạo bộ PDF mẫu đại diện cho các dạng tài liệu thực tế: PDF xuất từ Word, báo cáo nhiều cột, tài liệu scan, biểu mẫu có bảng, tài liệu có header/footer thay đổi theo chương và tài liệu chứa tiếng Việt. Lưu kết quả mong đợi cho một số trang quan trọng để phát hiện regression khi đổi phiên bản parser hoặc OCR engine.

Đánh giá chất lượng RAG sau đó cần đo riêng retrieval và generation. Nếu câu trả lời sai do văn bản bị đọc nhầm, việc thay prompt hoặc model chat không giải quyết được nguyên nhân. Ngược lại, nếu văn bản đúng nhưng không tìm thấy, cần xem lại chunking, embedding và chiến lược truy xuất.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Document` rỗng dù PDF có chữ nhìn thấy | Trang là ảnh scan hoặc font/text layer không trích xuất được | Kiểm tra text layer và đưa trang qua OCR |
| Mọi chunk đều chứa tên báo cáo hoặc mã đơn vị | Header/footer lặp chưa được loại | Thống kê dòng ở vùng lề, chuẩn hóa số trang và xác minh ứng viên |
| Văn bản hai cột bị xen kẽ | Extractor đọc theo thứ tự object hoặc tọa độ không phù hợp | Dùng layout-aware parser, nhận diện cột trước khi sắp xếp |
| Bảng bị biến thành chuỗi khó hiểu | Thứ tự ô và cấu trúc hàng/cột bị mất | Dùng table extraction hoặc chuyển bảng thành text có nhãn cột |
| Mất tiêu đề hoặc dòng đầu trang | Margin crop quá lớn hoặc heuristic loại nhầm | Giảm margin, thêm ngoại lệ và so sánh trang mẫu |
| Chú thích chen vào đoạn chính | Footnote chưa được phân vùng | Giữ chú thích thành block riêng hoặc gắn với đoạn tham chiếu |
| Dẫn nguồn sai trang | Gộp nhiều trang nhưng chỉ lưu một page number | Lưu dải trang hoặc metadata trang cho từng chunk |
| OCR nhận sai mã lỗi hoặc số liệu | Ảnh mờ, độ phân giải thấp hoặc model/ngôn ngữ OCR không phù hợp | Tiền xử lý ảnh, đổi cấu hình OCR và kiểm tra mẫu thủ công |

## 11. Checklist triển khai

1. Phân loại PDF thành có text layer, scan hoặc hỗn hợp.
2. Chọn `PagePdfDocumentReader` và cấu hình một trang trên mỗi document khi cần giữ page boundary.
3. Kiểm tra metadata reader tạo ra và bổ sung `sourceId`, `sourceVersion`, `pageNumber`.
4. Lấy mẫu trang đầu, giữa, cuối và trang có bảng/cột để kiểm tra kết quả trích xuất.
5. Phát hiện header/footer trong vùng lề bằng tần suất và mẫu đã chuẩn hóa.
6. Giữ các dòng có ý nghĩa như mã tài liệu, ngày hiệu lực và nhãn phân loại trong metadata.
7. Dùng layout-aware extraction hoặc OCR khi thứ tự đọc hay text layer không đạt yêu cầu.
8. Kiểm tra nối từ, nối đoạn qua trang, bảng, footnote và dấu tiếng Việt.
9. Giữ metadata trang qua chunking và tạo citations.
10. Ghi phiên bản extractor/cleaner, checksum và kết quả kiểm tra để có thể tái xử lý.

Đọc PDF theo trang tạo ra ranh giới rõ ràng để kiểm soát chất lượng và dẫn nguồn. Header/footer nên được phát hiện dựa trên vị trí và tần suất, còn thứ tự đọc phải được kiểm tra theo bố cục thực tế của trang. Khi pipeline giữ lại metadata trang, nguồn và phiên bản xử lý xuyên suốt các bước, ứng dụng Spring AI có thể tạo chunk chính xác hơn và cung cấp câu trả lời RAG với bằng chứng có thể truy ngược về tài liệu gốc.
