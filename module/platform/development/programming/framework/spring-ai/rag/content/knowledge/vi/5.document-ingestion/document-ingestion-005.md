# Đọc HTML bằng selector để loại menu và nội dung không liên quan

## Vì sao cần lọc HTML trước khi đưa vào RAG?

Trang HTML thường chứa nhiều nội dung ngoài phần người đọc cần: thanh điều hướng, menu, breadcrumb, sidebar, quảng cáo, lời mời đăng ký, khối bài viết liên quan, nút chia sẻ và footer. Nếu đưa toàn bộ văn bản trang vào pipeline RAG, những phần này có thể chiếm nhiều token, làm loãng embedding và khiến retriever trả về các đoạn không trả lời câu hỏi.

Ví dụ, người dùng hỏi “Quy trình cấp lại API key gồm những bước nào?”. Trang tài liệu có thể chứa phần hướng dẫn chính, menu liệt kê hàng chục chủ đề, khối “bài viết mới nhất” và footer. Nếu các phần đó được nạp cùng nội dung chính, mô hình embedding có thể biểu diễn cả trang bằng nhiều chủ đề không liên quan. Khi chia chunk, menu hoặc footer còn có thể lặp lại ở nhiều đoạn và xuất hiện thường xuyên trong kết quả tìm kiếm.

Trong ứng dụng Retrieval-Augmented Generation (RAG), bước đọc HTML cần xác định đúng vùng nội dung, loại các thành phần giao diện và chuyển phần còn lại thành văn bản có thể truy nguyên. Spring AI sử dụng Document để mang nội dung cùng metadata qua các bước chia nhỏ, embedding và lưu vào vector store. Vì vậy, lọc HTML tốt ngay từ đầu giúp tăng chất lượng dữ liệu cho toàn bộ pipeline.

Bài học này thuộc module **SPRING_AI_RAG**, tập trung xây dựng ứng dụng RAG bằng Spring AI, từ nạp và chia nhỏ tài liệu đến truy xuất, bổ sung ngữ cảnh, đánh giá câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

## Luồng xử lý HTML trong pipeline RAG

Có thể tách việc thu thập và phân tích HTML thành các bước có trách nhiệm rõ ràng:

1. **Thu thập trang:** tải HTML từ nguồn được phép, kiểm tra URL, giới hạn thời gian và kích thước phản hồi.
2. **Phân tích cấu trúc:** dùng HTML parser để tạo cây DOM có thể truy vấn bằng CSS selector.
3. **Chọn vùng nội dung:** xác định phần tử gốc như main article, article hoặc một selector riêng cho website.
4. **Loại nội dung không liên quan:** xóa menu, header toàn cục, footer, sidebar, quảng cáo, nội dung liên quan và các phần tử không cần thiết.
5. **Trích xuất và chuẩn hóa:** chuyển nội dung đã làm sạch thành văn bản; xử lý riêng bảng, liên kết, mã nguồn và cấu trúc heading nếu cần.
6. **Tạo Document:** gắn tiêu đề, URI nguồn, vị trí mục và metadata khác.
7. **Chia nhỏ và lập chỉ mục:** chia Document thành chunk, tạo embedding rồi lưu vào vector store.

~~~mermaid
flowchart TD
    A[URL nguồn được cho phép] --> B[Tải HTML có giới hạn]
    B --> C[Jsoup phân tích DOM]
    C --> D[Chọn content root bằng selector]
    D --> E[Loại menu, sidebar, quảng cáo và boilerplate]
    E --> F[Trích xuất văn bản và cấu trúc]
    F --> G[Tạo Spring AI Document và metadata]
    G --> H[Chia thành chunk]
    H --> I[Embedding]
    I --> J[(VectorStore)]
~~~

HTML parser xử lý cấu trúc tài liệu, không tự quyết định phần nào có giá trị nghiệp vụ. Bộ selector và quy tắc làm sạch phải được thiết kế theo loại nguồn. Một selector đúng cho trang hướng dẫn kỹ thuật có thể không đúng với trang blog hoặc cổng tài liệu khác.

## CSS selector dùng để chọn và loại phần tử

CSS selector cho phép tìm phần tử theo tên thẻ, class, ID, thuộc tính và quan hệ giữa các phần tử. Một số mẫu thường dùng:

| Selector | Ý nghĩa |
|---|---|
| `main` | Phần tử main |
| `article` | Phần tử article |
| `main article` | Article nằm bên trong main |
| `#content` | Phần tử có ID content |
| `.article-body` | Phần tử có class article-body |
| `nav, footer, aside` | Các phần tử khớp một trong các selector |
| `[aria-hidden=true]` | Phần tử có thuộc tính aria-hidden bằng true |
| `a[href]` | Liên kết có thuộc tính href |
| `div.related-posts` | Div có class related-posts |

Nên ưu tiên chọn vùng nội dung chính bằng selector hẹp và có ý nghĩa. Ví dụ, selector main article thường an toàn hơn selector body vì body chứa gần như toàn bộ giao diện. Với website có cấu trúc riêng, có thể dùng ID hoặc class ổn định như #documentation-content hay .manual-article.

Cũng cần phân biệt selector chọn vùng nội dung và selector loại phần tử. Selector thứ nhất xác định phần nào được giữ lại; selector thứ hai xác định phần nào phải xóa bên trong vùng đã chọn.

Ví dụ, cấu trúc trang có thể trông như sau:

~~~html
<body>
  <header class="site-header">
    <nav class="global-nav">...</nav>
  </header>
  <div class="breadcrumb">...</div>
  <main>
    <article class="documentation">
      <h1>Quản lý API key</h1>
      <div class="article-body">
        <p>Nội dung hướng dẫn chính...</p>
      </div>
      <aside class="related-posts">...</aside>
    </article>
  </main>
  <footer class="site-footer">...</footer>
</body>
~~~

Với cấu trúc này, có thể chọn main article.documentation làm vùng gốc, sau đó loại aside.related-posts cùng các phần tử không thuộc nội dung chính. Nếu chọn body rồi chỉ xóa vài thành phần, rất dễ bỏ sót menu hoặc nội dung phụ được website thêm vào sau này.

## Phân tích HTML bằng Jsoup

Jsoup là thư viện Java để phân tích HTML, duyệt DOM và truy vấn phần tử bằng CSS selector. Có thể dùng Jsoup trong một bộ nạp dữ liệu tùy chỉnh, sau đó tạo Document của Spring AI để tiếp tục pipeline.

Ví dụ dưới đây nhận HTML đã được tải và URI nguồn đã được xác minh. Phần thu thập mạng được tách riêng để có thể áp dụng allowlist, timeout, giới hạn kích thước và kiểm soát redirect trước khi parser nhận dữ liệu.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.springframework.ai.document.Document;

public class HtmlDocumentExtractor {

    public Document extract(
            String html,
            String sourceUri,
            String contentSelector,
            String excludeSelector) {

        org.jsoup.nodes.Document page = Jsoup.parse(html, sourceUri);

        Element root = page.selectFirst(contentSelector);
        if (root == null) {
            throw new IllegalArgumentException(
                    "Không tìm thấy vùng nội dung: " + contentSelector);
        }

        Element content = root.clone();

        for (Element unwanted : content.select(excludeSelector)) {
            unwanted.remove();
        }

        String text = content.text().trim();
        if (text.isBlank()) {
            throw new IllegalArgumentException(
                    "Vùng nội dung sau khi làm sạch đang rỗng");
        }

        Element canonical = page.selectFirst(
                "link[rel=canonical][href]");

        String canonicalUri = sourceUri;
        if (canonical != null && !canonical.absUrl("href").isBlank()) {
            canonicalUri = canonical.absUrl("href");
        }

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("title", page.title());
        metadata.put("source_uri", canonicalUri);
        metadata.put("content_selector", contentSelector);
        metadata.put("ingestion_type", "html");

        return new Document(text, metadata);
    }
}
~~~

Cách sử dụng:

~~~java
String contentSelector = "main article.documentation";
String excludeSelector = String.join(", ",
        "script",
        "style",
        "noscript",
        "template",
        "nav",
        "aside",
        ".breadcrumb",
        ".pagination",
        ".cookie-banner",
        ".advertisement",
        ".related-posts",
        ".social-share",
        "[hidden]",
        "[aria-hidden=true]"
);

Document document = extractor.extract(
        html,
        verifiedSourceUri,
        contentSelector,
        excludeSelector
);
~~~

Trong ví dụ, phương thức clone vùng nội dung trước khi xóa phần tử để không làm thay đổi DOM gốc. Sau đó, selector loại bỏ các phần tử không cần thiết trong bản sao. Việc lấy text chỉ diễn ra sau khi làm sạch để nội dung menu hoặc quảng cáo không đi vào Document.

Tên selector trong ví dụ chỉ phù hợp với website có cấu trúc tương ứng. Không nên áp dụng một danh sách loại bỏ cố định cho mọi nguồn. Ví dụ, thẻ nav có thể là menu toàn cục ở website này nhưng lại chứa mục lục hữu ích ở website khác. Hãy cấu hình quy tắc theo nguồn và kiểm tra kết quả trích xuất thực tế.

## Chọn content root đúng cách

Chọn sai content root là lỗi có tác động lớn nhất. Nếu selector quá rộng, nội dung phụ lọt vào. Nếu selector quá hẹp, bài viết bị mất tiêu đề, bảng, ví dụ hoặc các phần giải thích quan trọng.

Một số chiến lược:

- **Trang tài liệu có cấu trúc rõ:** ưu tiên selector như main article, .documentation-content hoặc #article-content.
- **Trang blog:** có thể chọn article .post-content và giữ tiêu đề, ngày xuất bản, tác giả ở metadata.
- **Trang sản phẩm:** chọn vùng mô tả và thông số kỹ thuật, đồng thời loại khối đánh giá hoặc gợi ý nếu không thuộc phạm vi dữ liệu.
- **Trang wiki:** chọn phần nội dung dưới vùng tiêu đề, giữ cấu trúc heading và liên kết nội bộ cần thiết.
- **Nguồn nhiều mẫu trang:** định nghĩa cấu hình selector riêng theo host hoặc loại tài liệu.

Nếu selector không tìm thấy vùng nội dung, nên đánh dấu tài liệu thất bại để xử lý lại hoặc cập nhật cấu hình. Không nên âm thầm fallback sang toàn bộ body vì có thể nạp cả menu và nội dung giao diện vào vector store.

Một số website có nhiều phần tử khớp selector. Nếu dùng selectFirst, ứng dụng chỉ lấy phần tử đầu tiên. Nếu trang có nhiều bài viết hoặc nhiều vùng nội dung, hãy xác định rõ có cần lấy tất cả hay chỉ một vùng chính. Khi lấy nhiều vùng, cần tạo Document riêng hoặc ghép theo quy tắc có thể truy nguyên.

## Xây dựng quy tắc loại nội dung không liên quan

Có thể chia các phần tử cần loại thành một số nhóm:

| Nhóm | Ví dụ selector | Lý do loại |
|---|---|---|
| Điều hướng | nav, .global-nav, .sidebar, .breadcrumb | Lặp lại giữa nhiều trang và không thuộc nội dung bài |
| Khung trang | .site-header, .site-footer | Chứa logo, liên kết chung và thông tin bản quyền |
| Quảng cáo | .advertisement, .sponsored, .ad-slot | Nội dung không thuộc tài liệu nghiệp vụ |
| Nội dung phụ | .related-posts, .recommended, .social-share | Có thể làm nhiễu chủ đề của chunk |
| Thành phần tương tác | script, style, noscript, template | Không phải văn bản hướng dẫn cần embedding |
| Nội dung ẩn | [hidden], [aria-hidden=true] | Thường không hiển thị trong nội dung chính |

Không nên loại mọi phần tử có tên class chung chung như .content, .header hoặc .footer mà không kiểm tra cấu trúc thực tế. Một số bài viết có header bên trong article chứa tiêu đề và thông tin tác giả có giá trị. Nếu loại tất cả thẻ header, phần này có thể bị mất. Hãy ưu tiên class dành riêng cho khung trang như .site-header.

Các selector loại bỏ có thể được quản lý trong cấu hình theo nguồn:

~~~yaml
app:
  ingestion:
    html:
      sources:
        - host: docs.example.org
          content-selector: "main article.documentation"
          exclude-selector:
            - "nav"
            - "aside"
            - ".breadcrumb"
            - ".related-posts"
            - ".cookie-banner"
            - ".advertisement"
~~~

Đây là cấu hình riêng của ứng dụng, không phải thuộc tính Spring AI mặc định. Lớp cấu hình cần ánh xạ danh sách nguồn, kiểm tra host và selector hợp lệ, rồi truyền quy tắc đã được phê duyệt cho extractor.

## Giữ lại cấu trúc hữu ích của nội dung

Làm sạch HTML không có nghĩa là xóa mọi thứ ngoài đoạn văn thuần. Một trang tài liệu kỹ thuật có thể chứa tiêu đề, danh sách, bảng, đoạn mã và liên kết tham khảo. Các cấu trúc này có thể mang thông tin quan trọng cho RAG.

Với heading, có thể giữ tiêu đề và thứ tự phân cấp để chunk có ngữ cảnh. Ví dụ, đoạn “Thiết lập token” nên giữ tên mục cha “Xác thực API” nếu không thì người đọc có thể không hiểu đoạn trích đang nói đến loại token nào.

Với bảng, gọi text() có thể nối nội dung các ô thành một chuỗi, làm mất quan hệ giữa tiêu đề cột và giá trị. Nên duyệt table, tr, th và td để chuyển bảng sang dạng Markdown hoặc văn bản có nhãn cột trước khi đưa vào Document. Với mã nguồn, giữ nguyên khoảng trắng và dấu xuống dòng; không dùng một bước chuẩn hóa làm hỏng cấu trúc code.

Liên kết cũng cần cân nhắc. Nếu anchor chứa nội dung có ích, giữ phần text. Nếu URL đích là nguồn cần dẫn, lưu URL đã chuẩn hóa vào metadata hoặc tạo một bản ghi liên kết riêng. Không đưa query string chứa token hoặc thông tin xác thực vào văn bản trích xuất.

Jsoup phân tích HTML tĩnh và không chạy JavaScript như trình duyệt. Với trang ứng dụng đơn trang (SPA) mà nội dung chỉ được tải sau khi thực thi JavaScript, HTML ban đầu có thể chỉ chứa một shell rỗng. Khi đó cần dùng API dữ liệu chính thức của website, một nguồn export được phép hoặc cơ chế render có kiểm soát để lấy DOM đã hiển thị. Không nên giả định Jsoup sẽ tự tải dữ liệu được tạo bởi JavaScript.

## Thu thập HTML an toàn trước khi parse

Parser chỉ xử lý chuỗi HTML được cung cấp. Nếu ứng dụng tự tải URL do người dùng gửi, bước thu thập phải kiểm soát độc lập để tránh SSRF và tải nội dung ngoài dự kiến.

Một quy trình thu thập an toàn nên:

- Chỉ chấp nhận host hoặc domain nằm trong allowlist do ứng dụng quản lý.
- Chỉ cho phép scheme phù hợp, thường là HTTPS; từ chối scheme không cần thiết.
- Kiểm tra DNS và địa chỉ IP đích, chặn loopback, link-local, private network hoặc địa chỉ metadata của nền tảng khi không được phép.
- Kiểm tra lại đích sau redirect và giới hạn số lần redirect.
- Đặt connect timeout, read timeout và giới hạn kích thước response.
- Chỉ chấp nhận content type phù hợp như text/html và xử lý charset rõ ràng.
- Giới hạn tốc độ tải, số trang và độ sâu crawl để tránh gây tải cho nguồn.
- Không chuyển cookie, Authorization header hoặc thông tin xác thực nội bộ sang domain khác khi redirect.

Nếu nguồn tài liệu được cấu hình sẵn bởi quản trị viên, vẫn cần kiểm tra URL và quyền truy cập trước khi tải. Không lấy selector, host hoặc URL đích từ nội dung HTML vừa tải rồi dùng chúng để mở kết nối tùy ý.

## Tạo nhiều Document và chia chunk

Một trang có thể chứa nhiều phần nội dung độc lập. Ví dụ, một trang hướng dẫn có thể có mục “Cấu hình”, “Xử lý lỗi” và “Giới hạn”. Tùy mục tiêu truy xuất, ứng dụng có thể tạo một Document cho toàn bài rồi chia nhỏ, hoặc tạo Document riêng cho từng mục để metadata section rõ ràng hơn.

Khi tạo Document, nên gắn metadata như title, source URI, section path và document version. Sau khi chia nhỏ, mỗi chunk phải giữ các trường nguồn để có thể dẫn citation. Nếu một chunk thuộc nhiều mục hoặc trải qua nhiều trang, metadata cần phản ánh phạm vi thực tế.

~~~mermaid
flowchart LR
    A[HTML đã lọc] --> B[Document theo bài hoặc mục]
    B --> C[Metadata nguồn và vị trí]
    C --> D[TextSplitter]
    D --> E[Chunk có metadata]
    E --> F[Embedding]
    F --> G[(VectorStore)]
~~~

Việc chia chunk nên diễn ra sau khi loại boilerplate. Nếu chia trước rồi mới lọc, menu hoặc footer có thể đã bị nhân bản trong nhiều chunk và làm tốn công xử lý. Sau khi ingest, nên kiểm tra một số chunk đại diện để xác nhận chúng có nội dung đầy đủ, không còn menu lặp lại và metadata nguồn không bị mất.

## Đánh giá chất lượng bộ lọc HTML

Không nên đánh giá extractor chỉ bằng việc nó chạy không lỗi. Cần kiểm tra nội dung đầu ra so với trang nguồn và đo tác động lên chất lượng truy xuất.

Có thể xây dựng bộ kiểm tra cho từng mẫu website:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Content root | Tìm thấy đúng một vùng nội dung hoặc đúng số vùng được cấu hình |
| Tiêu đề | Giữ lại tiêu đề bài viết và metadata title |
| Boilerplate | Không còn menu, sidebar, footer hoặc quảng cáo không liên quan |
| Nội dung chính | Không mất đoạn văn, danh sách, heading và ví dụ cần thiết |
| Bảng và code | Giữ quan hệ hàng/cột và định dạng có ý nghĩa |
| URI nguồn | Trỏ đến nguồn chuẩn, không chứa credential |
| Nội dung rỗng | Được phát hiện và ghi nhận là lỗi ingest |
| Metadata | Được bảo toàn sau khi tạo Document và chia chunk |

Nên lưu một số trang HTML mẫu đã được phép sử dụng cùng kết quả trích xuất mong đợi để phát hiện khi website thay đổi DOM. Khi selector không còn khớp, hệ thống nên đưa tài liệu vào hàng đợi lỗi hoặc cảnh báo, thay vì lặng lẽ nạp toàn bộ trang.

Ở cấp RAG, so sánh chất lượng truy xuất trước và sau khi làm sạch: tỷ lệ chunk có liên quan trong top K, độ chính xác của nguồn được dẫn và tỷ lệ câu trả lời bị nhiễu bởi nội dung giao diện. Theo dõi số ký tự hoặc token giảm sau khi loại boilerplate cũng giúp nhận ra selector quá rộng hoặc quá hẹp, nhưng chỉ số nhỏ hơn không tự chứng minh chất lượng tốt hơn.

## Quan sát và xử lý lỗi ingest

Nên ghi nhận trạng thái theo từng URL hoặc tài liệu: thời điểm tải, HTTP status, content type, content length, selector được dùng, số phần tử bị loại, độ dài văn bản sau lọc, số chunk tạo ra và lỗi nếu có. Những chỉ số này giúp phát hiện website thay đổi cấu trúc, selector sai hoặc nội dung trả về bất thường.

Không ghi toàn bộ HTML hay nội dung nhạy cảm vào log mặc định. Có thể ghi source ID, host đã chuẩn hóa, selector ID, số lượng phần tử và mã lỗi. Nếu cần lưu HTML để điều tra, hãy áp dụng giới hạn lưu trữ, quyền truy cập và chính sách xóa.

Các lỗi thường gặp:

- **Không tìm thấy content root:** selector đã lỗi thời hoặc website thay đổi DOM. Đưa URL vào trạng thái lỗi để cập nhật quy tắc.
- **Văn bản sau lọc rỗng:** selector loại bỏ quá nhiều phần tử hoặc vùng nội dung không có trong HTML ban đầu.
- **Menu vẫn xuất hiện:** selector loại bỏ chưa bao phủ class mới hoặc menu nằm bên trong content root.
- **Mất tiêu đề bài:** chọn vùng quá hẹp hoặc selector loại bỏ trùng với header nội dung.
- **Bảng bị dính chữ:** cần chuyển đổi cấu trúc bảng trước khi gọi text().
- **Thiếu nội dung của SPA:** HTML ban đầu không chứa nội dung được render bằng JavaScript.
- **Trang bị tải quá lớn hoặc quá lâu:** cần giới hạn kích thước, timeout, redirect và tốc độ thu thập.

## Ghi nhớ

Đọc HTML cho RAG cần chọn đúng vùng nội dung bằng CSS selector, loại các thành phần giao diện không liên quan rồi mới chuyển phần văn bản còn lại thành Spring AI Document. Hãy cấu hình selector theo từng nguồn, giữ lại heading, bảng, code và metadata có giá trị, đồng thời kiểm soát an toàn ở bước tải trang. Chất lượng ingest cần được xác minh bằng mẫu HTML và kết quả chunk thực tế; nếu bộ lọc sai, embedding và truy xuất phía sau sẽ kế thừa nhiễu hoặc phần nội dung bị mất.
