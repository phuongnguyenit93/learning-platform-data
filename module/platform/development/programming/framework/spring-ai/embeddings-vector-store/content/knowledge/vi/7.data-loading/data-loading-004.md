# Đọc Markdown và giữ cấu trúc tiêu đề, danh sách, đoạn mã

Markdown thường được dùng để viết tài liệu kỹ thuật, hướng dẫn cài đặt, README, quy trình vận hành và ghi chú API. Những tài liệu này không chỉ chứa các câu văn liên tiếp. Tiêu đề tạo nên phân cấp chủ đề; danh sách thể hiện các bước hoặc nhóm ý; bảng liên kết giá trị với thuộc tính; đoạn mã giữ nguyên cú pháp và ngôn ngữ lập trình. Nếu pipeline nạp dữ liệu xóa hết dấu Markdown hoặc ghép mọi dòng thành một đoạn văn, hệ thống có thể làm mất những quan hệ quan trọng trước khi tạo embedding.

Trong Spring AI, **Document** chứa nội dung văn bản và metadata. **EmbeddingModel** tạo vector từ phần văn bản được đưa vào, còn **VectorStore** lưu vector cùng tài liệu để truy xuất. Vì vậy, pipeline cần đọc Markdown đúng mã hóa, nhận biết các khối cấu trúc, giữ ngữ cảnh của từng khối khi chia chunk và lưu metadata đủ để truy vết. Mục tiêu là để mỗi chunk vẫn thể hiện được nó thuộc tiêu đề nào, là danh sách hay đoạn mã, và đoạn mã được viết bằng ngôn ngữ gì.

## 1. Markdown là văn bản có cấu trúc

Markdown là định dạng văn bản thuần có các ký hiệu quy ước để biểu diễn cấu trúc. Những ký hiệu này mang thông tin về cách tổ chức nội dung, không đơn thuần là ký tự trang trí.

| Thành phần | Cú pháp thường gặp | Ý nghĩa cần giữ |
|---|---|---|
| Tiêu đề | dấu #, ##, ### | Cấp bậc và phạm vi của chủ đề |
| Đoạn văn | Các dòng văn bản liên tiếp | Nội dung giải thích |
| Danh sách không thứ tự | dấu -, * hoặc + | Các mục cùng cấp hoặc mục con |
| Danh sách có thứ tự | 1., 2. | Thứ tự thực hiện hoặc ưu tiên |
| Đoạn mã có rào | Ba dấu backtick hoặc dấu ngã | Ranh giới mã và ngôn ngữ được khai báo |
| Mã nội tuyến | Dấu backtick đơn | Tên lớp, hàm, biến hoặc lệnh trong câu |
| Bảng | Dòng tiêu đề và dấu phân cách | Quan hệ giữa cột và từng hàng |
| Trích dẫn | dấu > | Nội dung được trích dẫn hoặc nhấn mạnh |
| Liên kết | Nhãn liên kết và địa chỉ đích | Văn bản hiển thị và đích liên kết |

Ví dụ một tài liệu ngắn:

~~~~markdown
# Cấu hình ứng dụng

## 1. Khai báo dependency

Thêm starter vào dự án:

- Spring AI model starter
- PostgreSQL JDBC driver

## 2. Cấu hình kết nối

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
~~~

Chạy lệnh kiểm tra:

~~~bash
./mvnw spring-boot:run
~~~
~~~~

Trong ví dụ, tiêu đề cấp một xác định chủ đề lớn, tiêu đề cấp hai chia chủ đề thành hai phần, danh sách thể hiện các dependency, còn các khối YAML và Bash giữ cú pháp của từng ngôn ngữ. Nếu chỉ lấy các từ rồi nối thành một chuỗi, mối quan hệ giữa tiêu đề, bước thực hiện và ví dụ cấu hình sẽ khó nhận biết.

## 2. Đọc nguyên văn Markdown trước khi chuyển đổi

Bước đầu tiên nên đọc nội dung Markdown dưới dạng UTF-8 và giữ nguyên các ký hiệu cấu trúc. Không nên chuyển ngay sang HTML rồi loại bỏ toàn bộ thẻ, vì cách đó có thể làm mất ranh giới giữa tiêu đề, danh sách, bảng và đoạn mã.

Ví dụ dùng Spring Resource để đọc một file Markdown:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.core.io.Resource;
import org.springframework.util.StreamUtils;

public class MarkdownLoader {

    public Document load(Resource resource) throws IOException {
        String markdown = StreamUtils.copyToString(
            resource.getInputStream(),
            StandardCharsets.UTF_8
        );

        return new Document(
            markdown,
            Map.of(
                "source", resource.getFilename(),
                "format", "markdown"
            )
        );
    }
}
~~~

Đoạn mã tạo một **Document** chứa nguyên văn Markdown và metadata nhận diện nguồn. Đây là bước nạp ban đầu; với tài liệu dài, không nên mặc định tạo một embedding cho toàn bộ file. Hãy phân tích cấu trúc và chia thành các chunk phù hợp trước khi gọi **VectorStore.add**.

Khi đọc file từ filesystem hoặc classpath, cần xử lý lỗi I/O, file rỗng, tên nguồn không có và nội dung không hợp lệ. Nếu tài liệu có thể chứa dữ liệu không phải UTF-8, xác định encoding ở bước ingest thay vì đoán dựa trên nội dung hiển thị.

## 3. Nhận biết cấu trúc bằng Markdown parser

Markdown có nhiều quy tắc cú pháp mà một vài biểu thức chính quy đơn giản không thể xử lý đầy đủ. Ví dụ, một dòng bắt đầu bằng dấu thăng bên trong fenced code block chỉ là mã, không phải tiêu đề. Danh sách có thể lồng nhiều cấp; đoạn mã có thể dùng dấu backtick hoặc dấu ngã; tiêu đề cũng có thể dùng cú pháp Setext.

Với pipeline cần xử lý tài liệu đa dạng, nên dùng parser Markdown tuân theo CommonMark hoặc một parser hỗ trợ tập cú pháp mà nguồn tài liệu sử dụng. Parser tạo cây cú pháp (AST), trong đó mỗi node thể hiện một khối hoặc thành phần nội tuyến:

- Heading: tiêu đề và cấp độ.
- Paragraph: đoạn văn.
- BulletList và OrderedList: danh sách không thứ tự và có thứ tự.
- ListItem: từng mục trong danh sách.
- FencedCodeBlock và IndentedCodeBlock: khối mã.
- Table: bảng, nếu parser có extension tương ứng.
- BlockQuote: khối trích dẫn.
- Link và Image: liên kết và hình ảnh.

Ví dụ khởi tạo parser với thư viện CommonMark Java:

~~~java
import org.commonmark.node.Node;
import org.commonmark.parser.Parser;

Parser parser = Parser.builder().build();
Node markdownAst = parser.parse(markdown);
~~~

Đây là điểm bắt đầu để duyệt AST và tạo các khối nội dung. Nếu tài liệu dùng bảng theo GitHub Flavored Markdown, cần bật extension bảng tương ứng trong parser. Hãy chọn parser và extension theo cú pháp thực tế của kho tài liệu.

Khi cần giữ đúng văn bản gốc, nên tận dụng source span hoặc vị trí dòng mà parser cung cấp để lấy lại đoạn nguồn tương ứng với từng node. Nếu chuẩn hóa lại Markdown, phải bảo đảm nội dung mã, thứ tự mục, liên kết và bảng không bị thay đổi ngoài ý muốn. Không coi HTML render là nội dung embedding mặc định; HTML có thể thêm nhiều thẻ không hữu ích cho tìm kiếm.

## 4. Giữ phân cấp tiêu đề và đường dẫn chủ đề

Tiêu đề cho biết một đoạn văn đang nói về vấn đề nào. Khi chia tài liệu thành chunk, tiêu đề cha thường không nằm trong phần văn bản của chunk con. Nếu chỉ nhúng nội dung đoạn con, một câu như “Đặt giá trị này thành true” có thể mất đối tượng mà nó đang nói đến.

Ví dụ:

~~~markdown
# Kết nối PostgreSQL

## Cấu hình datasource

Đặt URL kết nối trong thuộc tính spring.datasource.url.

### Tài khoản ứng dụng

Tạo tài khoản riêng với quyền tối thiểu cần thiết.
~~~

Khi xử lý, duy trì đường dẫn tiêu đề:

~~~text
Kết nối PostgreSQL > Cấu hình datasource
Kết nối PostgreSQL > Cấu hình datasource > Tài khoản ứng dụng
~~~

Mỗi chunk có thể được tạo với tiêu đề cha làm phần mở đầu:

~~~text
Chủ đề: Kết nối PostgreSQL > Cấu hình datasource

Đặt URL kết nối trong thuộc tính spring.datasource.url.
~~~

Có thể lưu đồng thời metadata như **headingPath**, **headingLevel** và **sectionId**. Metadata hỗ trợ lọc và hiển thị; phần tiêu đề được ghép vào nội dung giúp embedding hiểu chủ đề của chunk. Chỉ ghép những tiêu đề thực sự cần thiết, tránh lặp toàn bộ mục lục hoặc tiêu đề quá dài vào mọi đoạn.

Khi gặp tiêu đề cùng cấp hoặc cấp cao hơn, bộ chia section kết thúc section hiện tại và bắt đầu section mới. Khi gặp tiêu đề cấp thấp hơn, section mới trở thành phần con trong cây chủ đề. Cần giữ nguyên thứ tự xuất hiện của các section để có thể tái dựng luồng đọc của tài liệu.

## 5. Giữ danh sách và quan hệ giữa các mục

Danh sách có thứ tự thường biểu diễn quy trình, các bước hoặc mức ưu tiên. Danh sách không thứ tự thường biểu diễn các lựa chọn, đặc điểm hoặc tập hợp thông tin. Danh sách lồng nhau thể hiện quan hệ cha-con.

Ví dụ:

~~~markdown
## Triển khai ứng dụng

1. Chuẩn bị database.
2. Cấu hình ứng dụng.
   - Đặt URL kết nối.
   - Đặt thông tin xác thực qua biến môi trường.
3. Khởi động và kiểm tra.
~~~

Không nên tách các dòng danh sách thành các **Document** rời mà không giữ tiêu đề và quan hệ cha-con. Nếu mỗi mục con được nhúng riêng, nội dung “Đặt URL kết nối” có thể không còn biết nó thuộc bước cấu hình ứng dụng.

Có thể giữ cả danh sách trong một chunk nếu tổng số token còn phù hợp. Nếu danh sách dài, chia theo nhóm mục hoặc từng mục cha; khi tách mục con, lặp lại tiêu đề và nội dung mục cha cần thiết. Giữ số thứ tự nếu thứ tự có ý nghĩa nghiệp vụ.

Một cách biểu diễn chunk:

~~~text
Chủ đề: Triển khai ứng dụng

Bước 2. Cấu hình ứng dụng:
- Đặt URL kết nối.
- Đặt thông tin xác thực qua biến môi trường.
~~~

Với danh sách có thứ tự, không tự đánh lại số nếu số gốc biểu thị vị trí trong quy trình lớn hơn. Metadata có thể lưu **listType**, **listDepth**, **itemIndex** hoặc **parentItemIndex** nếu ứng dụng cần truy vấn theo cấu trúc.

## 6. Giữ nguyên đoạn mã và ngôn ngữ lập trình

Đoạn mã cần được xử lý như một khối riêng. Dấu ngoặc, dấu chấm, dấu phẩy, dấu gạch dưới, chữ hoa/thường và thụt lề có thể quyết định ý nghĩa của mã. Làm sạch văn bản theo quy tắc dành cho câu văn có thể phá hỏng ví dụ.

Ví dụ:

~~~~markdown
### Cấu hình bean

~~~java
@Bean
EmbeddingModel embeddingModel(OpenAiApi api) {
    return new OpenAiEmbeddingModel(api);
}
~~~
~~~~

Khi tạo chunk, nên giữ:

- Nội dung mã nguyên vẹn, gồm thụt lề và thứ tự dòng.
- Nhãn ngôn ngữ sau dấu mở fence, chẳng hạn **java**, **yaml**, **sql** hoặc **bash**.
- Tiêu đề và đoạn giải thích ngay trước hoặc sau mã nếu chúng giúp hiểu mục đích.
- Ranh giới mở và đóng của code fence trong văn bản chunk nếu cần biểu diễn rõ đây là mã.

Có thể tạo phần văn bản embedding như sau:

~~~text
Chủ đề: Cấu hình bean
Loại khối: Code
Ngôn ngữ: Java

@Bean
EmbeddingModel embeddingModel(OpenAiApi api) {
    return new OpenAiEmbeddingModel(api);
}
~~~

Lưu **blockType=code** và **codeLanguage=java** trong metadata. Không bỏ dấu câu hay đổi tên biến để “làm sạch” mã. Nếu mã có thông tin bí mật như token, mật khẩu hoặc private key, phải loại bỏ hoặc thay bằng placeholder trước khi lưu và nhúng.

Đoạn mã dài có thể vượt giới hạn token. Ưu tiên chia theo ranh giới có ý nghĩa như class, method, hàm, câu lệnh SQL hoặc nhóm cấu hình. Khi buộc phải chia nhỏ, giữ tên class hoặc method và nhãn ngôn ngữ trong từng phần; không cắt tùy tiện giữa một biểu thức hoặc chuỗi ký tự. Với code search, nên cân nhắc kết hợp tìm kiếm vector với tìm kiếm từ khóa để hỗ trợ tên symbol và chuỗi chính xác.

## 7. Xử lý bảng, trích dẫn và liên kết

### 7.1. Bảng

Bảng biểu diễn quan hệ giữa tiêu đề cột và giá trị từng hàng. Nếu chỉ nối các ô thành một chuỗi, hệ thống có thể không biết số liệu hoặc giá trị thuộc cột nào.

Ví dụ:

~~~markdown
| Thành phần | Vai trò |
|---|---|
| EmbeddingModel | Tạo vector |
| VectorStore | Lưu và tìm vector |
~~~

Có thể giữ bảng Markdown nguyên dạng trong một chunk nhỏ. Với bảng lớn, chuyển mỗi hàng thành câu có nhãn cột:

~~~text
Thành phần: EmbeddingModel.
Vai trò: Tạo vector.

Thành phần: VectorStore.
Vai trò: Lưu và tìm vector.
~~~

Luôn lặp lại tiêu đề bảng hoặc tên nhóm dữ liệu cần thiết khi chia bảng thành nhiều chunk. Nếu parser không hỗ trợ bảng, dùng extension phù hợp hoặc một bộ chuyển đổi bảng có kiểm tra; không để các hàng bị ghép sai cột.

### 7.2. Trích dẫn

Khối trích dẫn có thể chứa định nghĩa, lưu ý hoặc nội dung từ nguồn khác. Giữ dấu hiệu rằng đây là trích dẫn và duy trì nguồn nếu có. Không biến lời trích dẫn thành khẳng định của tài liệu hiện tại khi bỏ mất ngữ cảnh.

### 7.3. Liên kết và hình ảnh

Với liên kết, giữ văn bản hiển thị và cân nhắc lưu URL trong metadata. URL đầy đủ có thể hữu ích khi truy vết hoặc mở nguồn, nhưng các tham số tracking không cần thiết nên được loại bỏ theo chính sách. Với hình ảnh, Markdown thường chỉ chứa alt text và đường dẫn; nếu nội dung ảnh quan trọng, cần một bước OCR hoặc xử lý hình ảnh riêng. Không giả định rằng chỉ nhúng alt text là đã hiểu toàn bộ ảnh.

## 8. Chia Markdown thành Document trong Spring AI

Sau khi phân tích cấu trúc, tạo một **Document** cho mỗi đơn vị nội dung phù hợp. Một chunk tốt thường có:

1. Đường dẫn tiêu đề đủ để hiểu phạm vi.
2. Một hoặc một nhóm khối có quan hệ chặt chẽ.
3. Danh sách giữ được quan hệ giữa các mục.
4. Đoạn mã giữ nguyên nội dung và nhãn ngôn ngữ.
5. Metadata truy vết về file nguồn và vị trí.
6. Số token nằm dưới giới hạn của embedding model.

Ví dụ tạo Document cho một section:

~~~java
String chunkText = """
    Chủ đề: Kết nối PostgreSQL > Cấu hình datasource

    Đặt URL kết nối trong thuộc tính spring.datasource.url.
    """;

Map<String, Object> metadata = Map.of(
    "source", "database-setup.md",
    "format", "markdown",
    "headingPath", "Kết nối PostgreSQL > Cấu hình datasource",
    "headingLevel", 2,
    "blockType", "paragraph",
    "chunkIndex", 4
);

Document chunk = new Document(chunkText, metadata);
vectorStore.add(List.of(chunk));
~~~

Đây là ví dụ minh họa một chunk đã được parser và bộ chia cấu trúc tạo ra. Trong pipeline thực tế, hãy kiểm tra token count trước khi gọi **vectorStore.add**; đồng thời giữ định danh ổn định cho chunk để có thể cập nhật hoặc xóa khi file Markdown thay đổi.

Metadata gợi ý:

| Trường | Mục đích |
|---|---|
| **source** | Định danh file Markdown |
| **format** | Nhận biết loại nguồn |
| **headingPath** | Đường dẫn chủ đề của chunk |
| **headingLevel** | Cấp tiêu đề hiện tại |
| **blockType** | paragraph, list, code, table hoặc quote |
| **codeLanguage** | Ngôn ngữ của code block nếu có |
| **chunkIndex** | Thứ tự chunk trong nguồn |
| **startLine**, **endLine** | Vị trí trong file nếu parser cung cấp |
| **contentHash** | Phát hiện nội dung thay đổi |
| **documentVersion** | Phiên bản tài liệu nguồn |

Metadata không tự động được đưa vào embedding. Nếu **headingPath** cần ảnh hưởng tới ý nghĩa vector, ghép nó vào **chunkText** như ví dụ. Nếu chỉ cần lọc hoặc truy vết, có thể giữ trong metadata.

## 9. Quy trình chunking có nhận biết cấu trúc

Một bộ chia Markdown nên xử lý theo thứ tự ưu tiên sau:

1. Phân tích file thành cây cấu trúc bằng parser.
2. Xây dựng đường dẫn tiêu đề từ tiêu đề cha tới tiêu đề hiện tại.
3. Gom các khối nội dung theo section.
4. Giữ danh sách như một nhóm; chỉ tách khi vượt giới hạn token và vẫn giữ mục cha.
5. Giữ code block nguyên vẹn nếu có thể; nếu quá dài, chia theo ranh giới cú pháp.
6. Giữ bảng theo nhóm hàng có tiêu đề cột.
7. Ghép heading path và ngữ cảnh cần thiết vào mỗi chunk.
8. Đếm token bằng tokenizer tương thích với model.
9. Nếu vượt giới hạn, tiếp tục chia theo ranh giới cấu trúc; không cắt giữa khối chỉ bằng số ký tự.
10. Ghi metadata nguồn, loại khối, vị trí và chỉ số chunk.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A["File Markdown UTF-8"] --> B["Đọc nguyên văn"]
    B --> C["Markdown parser và AST"]
    C --> D["Xác định heading path"]
    D --> E["Nhóm paragraph, list, table, code"]
    E --> F["Tạo chunk có ngữ cảnh"]
    F --> G["Đếm token"]
    G --> H{"Trong giới hạn?"}
    H -->|Không| I["Chia theo ranh giới cấu trúc"]
    I --> F
    H -->|Có| J["Gắn metadata và định danh"]
    J --> K["EmbeddingModel"]
    K --> L["VectorStore"]
~~~

Nếu một khối mã hoặc bảng riêng lẻ quá dài, bộ chia cần có chiến lược chuyên biệt. Có thể chia code theo class hoặc method, bảng theo nhóm hàng; mỗi phần phải lặp lại tên chủ đề và nhãn cột hoặc ngôn ngữ. Ghi nhận rằng khối đã được chia để hệ thống có thể tái dựng nguồn khi cần.

## 10. Những cách xử lý làm hỏng cấu trúc

| Cách xử lý sai | Hậu quả | Cách xử lý phù hợp |
|---|---|---|
| Xóa tất cả ký hiệu tiêu đề, gạch đầu dòng, dấu phân cách bảng và dấu backtick | Mất tiêu đề, danh sách, bảng và ranh giới code | Phân tích cú pháp trước khi chuẩn hóa |
| Ghép toàn bộ file thành một đoạn | Mất phân cấp và tạo chunk khó truy xuất | Chia theo heading và block |
| Tách mỗi dòng thành một Document | Mất ngữ cảnh, danh sách và quan hệ giữa các dòng | Gom theo paragraph, list item group, table hoặc code block |
| Cắt code theo số ký tự | Có thể làm hỏng cú pháp và mất tên hàm hoặc class | Chia theo ranh giới cấu trúc code |
| Bỏ heading cha khi chia section | Chunk con thiếu chủ đề | Ghép heading path vào nội dung |
| Chuyển Markdown sang HTML rồi xóa tag không chọn lọc | Có thể mất thứ tự danh sách, bảng hoặc nội dung code | Dùng AST và quy tắc chuyển đổi có kiểm tra |
| Không lưu vị trí nguồn | Khó trích dẫn và cập nhật tài liệu | Lưu source, line range, chunk index và version |

Một lỗi khác là nhúng cả phần điều hướng, mục lục hoặc footer lặp lại trong mọi chunk. Các nội dung này có thể làm vector tập trung vào từ khóa lặp thay vì thông tin chính. Chỉ loại bỏ khi đã xác định chúng không mang ý nghĩa cần tìm; giữ tiêu đề section có ích cho ngữ cảnh.

## 11. Kiểm tra chất lượng sau khi nạp

Sau khi chia chunk, hãy kiểm tra cả cấu trúc lẫn nội dung:

- Mọi heading cần thiết có xuất hiện trong heading path của các chunk con không?
- Danh sách có giữ thứ tự và quan hệ lồng nhau không?
- Code block có đủ nội dung, ngôn ngữ và ranh giới không?
- Bảng có giữ đúng quan hệ cột-hàng không?
- Chunk có vượt giới hạn token không?
- Mỗi chunk có source ID và vị trí nguồn để truy vết không?
- Có đoạn trống, lặp hoặc bị mất giữa các chunk không?

Nên chọn một số file Markdown đại diện có cấu trúc khác nhau: hướng dẫn ngắn, README dài, file nhiều code, file nhiều bảng và danh sách lồng nhau. Kiểm tra kết quả chunk bằng mắt trước khi đánh giá tìm kiếm.

Sau đó tạo các câu hỏi kiểm thử. Ví dụ, với tài liệu hướng dẫn cài đặt, thử tìm “cấu hình URL database ở đâu?”, “lệnh chạy ứng dụng là gì?” hoặc “tham số nào xác định số chiều vector?”. Kết quả nên đưa về đúng section hoặc code block liên quan, kèm nguồn có thể truy vết.

Đo tỷ lệ chunk liên quan trong top-k, thứ hạng, khả năng tìm theo tên symbol và độ trễ. Nếu câu hỏi về tên class không tìm được qua vector, cân nhắc kết hợp tìm kiếm từ khóa. Nếu nội dung có đủ trong chunk nhưng không được truy xuất, xem lại heading context, kích thước chunk, model và filter.

## 12. Nguyên tắc áp dụng

Khi đọc Markdown cho ứng dụng Spring AI, hãy giữ các nguyên tắc sau:

1. Đọc nguyên văn bằng encoding đã xác định, thường là UTF-8.
2. Dùng Markdown parser để nhận biết heading, paragraph, list, code block, table và blockquote.
3. Duy trì heading path để mỗi chunk hiểu được phạm vi chủ đề.
4. Giữ danh sách cùng thứ tự và quan hệ cha-con.
5. Bảo toàn nội dung code, nhãn ngôn ngữ, dấu câu và thụt lề.
6. Chia section và block theo ranh giới ngữ nghĩa, sau đó kiểm tra token.
7. Ghép ngữ cảnh cần thiết vào text; lưu nguồn, loại khối và vị trí trong metadata.
8. Kiểm tra nội dung chunk trước khi thêm vào **VectorStore**.
9. Đánh giá khả năng truy xuất bằng câu hỏi thực tế, bao gồm câu hỏi về tiêu đề, danh sách và code.

Markdown mang theo cấu trúc của tri thức. Khi pipeline giữ được tiêu đề, quan hệ giữa các mục và nguyên vẹn đoạn mã, embedding có thêm ngữ cảnh để biểu diễn đúng nội dung. Kết hợp **Document**, **EmbeddingModel** và **VectorStore** theo cách này giúp tìm kiếm tài liệu kỹ thuật chính xác hơn và vẫn truy vết được kết quả về file nguồn.
