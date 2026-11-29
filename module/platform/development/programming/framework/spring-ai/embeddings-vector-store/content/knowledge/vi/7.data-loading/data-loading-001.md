# Vai trò của DocumentReader và Spring Resource trong bước trích xuất

Trong ứng dụng Spring AI, trước khi tạo embedding và lưu vector, dữ liệu nguồn phải được đọc và chuyển thành cấu trúc mà pipeline có thể xử lý. Một file PDF, Markdown, JSON hay văn bản thuần không thể được đưa trực tiếp vào VectorStore như một vector. Ứng dụng cần truy cập nguồn dữ liệu, trích xuất nội dung, rồi biểu diễn nội dung đó thành các đối tượng **Document**.

Spring AI cung cấp **DocumentReader** để thực hiện bước đọc và trích xuất. Spring Framework cung cấp **Resource** để mô tả vị trí và cách truy cập dữ liệu, chẳng hạn file trong classpath, file trên hệ thống, URL hoặc dữ liệu trong bộ nhớ. Hai abstraction này kết hợp để tách biệt cách lấy nguồn dữ liệu khỏi cách phân tích định dạng của nó.

Bài viết tập trung vào vị trí của DocumentReader và Spring Resource trong bước Extract của pipeline nạp dữ liệu, cách chọn Resource phù hợp, cách chọn reader theo định dạng, quản lý metadata, xử lý lỗi và chuẩn bị kết quả cho bước chunking, embedding và lưu vào VectorStore.

## 1. Bước trích xuất nằm ở đâu trong pipeline?

Một luồng nạp tài liệu cho RAG thường được tổ chức thành ba giai đoạn ETL:

1. **Extract:** lấy dữ liệu từ nguồn và chuyển thành các đối tượng Document.
2. **Transform:** làm sạch, chuẩn hóa, bổ sung metadata và chia tài liệu thành các chunk phù hợp.
3. **Load:** tạo embedding và ghi Document hoặc chunk vào VectorStore.

Có thể hình dung:

~~~text
Nguồn dữ liệu
(PDF, DOCX, HTML, JSON, TXT, ...)
          |
          v
  Spring Resource
  mô tả nơi truy cập
          |
          v
  DocumentReader
  đọc và trích xuất
          |
          v
  List<Document>
          |
          v
  DocumentTransformer
  chuẩn hóa / bổ sung metadata / chunking
          |
          v
  EmbeddingModel
  tạo vector
          |
          v
  VectorStore
  lưu nội dung, vector, metadata
~~~

**DocumentReader chịu trách nhiệm biến nguồn dữ liệu thành Document.** Reader xử lý định dạng đầu vào và quyết định cách nội dung được chia thành các Document ban đầu. Bước này chưa đồng nghĩa với việc chia chunk tối ưu cho embedding.

Ví dụ, một PDF có 20 trang có thể được reader chuyển thành 20 Document theo từng trang. Một TextReader có thể đọc toàn bộ file văn bản thành một Document. Sau đó, DocumentTransformer mới tiếp tục chia các Document thành các chunk nhỏ hơn theo token hoặc cấu trúc nội dung.

Việc tách riêng các giai đoạn giúp thay reader hoặc thay nguồn dữ liệu mà không cần viết lại phần embedding và lưu trữ.

## 2. DocumentReader là gì?

Trong Spring AI, DocumentReader là abstraction đại diện cho nguồn cung cấp danh sách Document. Theo API ETL, interface này mở rộng Supplier<List<Document>> và cung cấp phương thức read() làm tên gọi dễ hiểu hơn cho thao tác lấy dữ liệu:

~~~java
public interface DocumentReader extends Supplier<List<Document>> {

    default List<Document> read() {
        return get();
    }
}
~~~

Điều đó có nghĩa là một reader có thể được sử dụng theo hai cách:

~~~java
List<Document> documents = reader.get();
~~~

hoặc:

~~~java
List<Document> documents = reader.read();
~~~

Hai lời gọi trên thực hiện cùng thao tác đọc. Trong mã nghiệp vụ, read() thường diễn đạt ý nghĩa rõ hơn.

Một DocumentReader cụ thể thường nhận một Resource hoặc một vị trí nguồn, đọc dữ liệu, phân tích định dạng rồi tạo ra một hoặc nhiều Document. Các reader khác nhau có thể tạo ra số lượng Document và metadata khác nhau từ cùng một loại tài liệu.

### 2.1. Document là kết quả trích xuất

Document là cấu trúc dữ liệu trung tâm của pipeline Spring AI. Một Document thường chứa:

- **Nội dung văn bản:** phần nội dung được trích xuất và dùng cho các bước tiếp theo.
- **Metadata:** thông tin mô tả nguồn hoặc ngữ cảnh, chẳng hạn tên file, trang, tiêu đề, loại tài liệu hoặc mã nguồn.
- **Định danh:** ID của Document để tham chiếu hoặc quản lý trong pipeline.
- **Dữ liệu đa phương thức tùy trường hợp:** một số luồng có thể mang thêm nội dung media như hình ảnh, âm thanh hoặc video theo khả năng của API và reader đang dùng.

Có thể hình dung một Document:

~~~text
Document
+-- id: "doc-001"
+-- text: "Spring AI cung cấp DocumentReader..."
+-- metadata:
    +-- source: "spring-ai-guide.pdf"
    +-- page: 4
    +-- category: "technical-guide"
    +-- language: "vi"
~~~

Metadata giúp truy vết nội dung về nguồn gốc và hỗ trợ lọc trong bước retrieval. Nếu metadata cần dùng để phân quyền, ứng dụng phải bảo đảm các thuộc tính quyền truy cập được gán từ nguồn đáng tin cậy và được kiểm tra ở tầng truy xuất.

### 2.2. DocumentReader không phải VectorStore

Hai thành phần này có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| Spring Resource | Mô tả và mở nguồn dữ liệu |
| DocumentReader | Đọc, phân tích định dạng và tạo Document |
| DocumentTransformer | Biến đổi Document, chẳng hạn làm sạch hoặc chia chunk |
| EmbeddingModel | Chuyển nội dung thành vector số |
| VectorStore | Lưu trữ và tìm kiếm Document/vector |

Một reader có thể trả về Document mà chưa có embedding. VectorStore thường tham gia ở giai đoạn Load, nơi nội dung đã được chuẩn bị và được chuyển thành vector bằng embedding model phù hợp.

## 3. Spring Resource là gì?

Resource thuộc package org.springframework.core.io của Spring Framework. Đây là abstraction mô tả một nguồn dữ liệu có thể đọc được, giúp mã ứng dụng làm việc với nhiều loại nguồn mà không cần phụ thuộc trực tiếp vào File, URL hoặc một đường dẫn cụ thể.

Một Resource có thể đại diện cho:

- File nằm trong classpath.
- File trên hệ thống tệp.
- Tài nguyên được truy cập qua URL.
- Nội dung nằm trong một mảng byte.
- Một InputStream đã được mở.
- Tài nguyên trong môi trường web hoặc một nguồn được Spring hỗ trợ.

Resource là một đối tượng mô tả cách truy cập dữ liệu. Bản thân việc tạo Resource thường chưa đọc toàn bộ nội dung. Reader sẽ mở stream hoặc sử dụng cơ chế truy cập phù hợp khi cần trích xuất.

### 3.1. Các phương thức quan trọng

Một số phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| exists() | Kiểm tra tài nguyên có tồn tại hay không |
| isReadable() | Kiểm tra tài nguyên có thể đọc hay không |
| isOpen() | Cho biết Resource có đại diện cho stream đã mở hay không |
| getInputStream() | Mở stream để đọc dữ liệu |
| getFilename() | Lấy tên file nếu có |
| getDescription() | Lấy mô tả nguồn để ghi log hoặc thông báo lỗi |
| contentLength() | Lấy kích thước nội dung nếu nguồn hỗ trợ |
| getURL() / getURI() | Lấy địa chỉ URL hoặc URI nếu nguồn hỗ trợ |

Không phải mọi Resource đều hỗ trợ chuyển thành File. Ví dụ, một file nằm bên trong JAR có thể đọc được qua stream nhưng không tồn tại như file độc lập trên filesystem. Vì vậy, code xử lý tài nguyên tổng quát nên ưu tiên getInputStream() hoặc truyền Resource cho reader, thay vì mặc định gọi getFile().

Khi tự mở stream, hãy đóng stream bằng try-with-resources:

~~~java
try (InputStream inputStream = resource.getInputStream()) {
    // Đọc dữ liệu từ inputStream.
}
~~~

Khi dùng DocumentReader, reader thường chịu trách nhiệm mở và quản lý stream nội bộ. Không nên mở trước một stream rồi truyền lại một Resource khác nếu không hiểu rõ vòng đời của nó.

### 3.2. Các kiểu Resource thường gặp

| Kiểu Resource | Nguồn dữ liệu | Trường hợp sử dụng |
|---|---|---|
| ClassPathResource | Classpath của ứng dụng | File mẫu hoặc tài liệu đóng gói cùng ứng dụng |
| FileSystemResource | Hệ thống tệp | Tài liệu được lưu trên máy chủ |
| PathResource | java.nio.file.Path | Làm việc với đường dẫn NIO |
| UrlResource | URL như HTTPS hoặc file URL | Tài nguyên từ endpoint được kiểm soát |
| ByteArrayResource | Mảng byte trong bộ nhớ | Nội dung upload đã được đọc thành byte |
| InputStreamResource | InputStream đã mở hoặc nguồn stream | Nguồn stream đặc thù, chỉ đọc một lần |
| ServletContextResource | Tài nguyên trong web application | Nội dung thuộc ứng dụng web |

Chọn đúng kiểu Resource giúp ứng dụng tránh giả định sai về nơi lưu file, cách mở stream và khả năng đọc lặp lại.

### 3.3. ClassPathResource

ClassPathResource đại diện cho tài nguyên nằm trên classpath, thường là file được đóng gói trong src/main/resources.

Ví dụ cấu trúc:

~~~text
src/
  main/
    resources/
      documents/
        spring-ai-guide.txt
~~~

Có thể tạo Resource:

~~~java
Resource resource =
    new ClassPathResource("documents/spring-ai-guide.txt");
~~~

Hoặc inject bằng @Value:

~~~java
@Component
public class KnowledgeSource {

    private final Resource resource;

    public KnowledgeSource(
            @Value("classpath:/documents/spring-ai-guide.txt")
            Resource resource) {
        this.resource = resource;
    }
}
~~~

Cách này phù hợp với tài liệu tĩnh được đóng gói cùng ứng dụng. Khi chạy từ JAR, tài nguyên có thể nằm bên trong archive. Hãy đọc qua stream hoặc dùng reader nhận Resource thay vì yêu cầu một đường dẫn file vật lý.

### 3.4. FileSystemResource và PathResource

Khi tài liệu được lưu ở thư mục do ứng dụng quản lý, có thể dùng:

~~~java
Resource resource =
    new FileSystemResource("/data/knowledge/spring-ai-guide.pdf");
~~~

Hoặc với NIO:

~~~java
Path path = Paths.get("/data/knowledge/spring-ai-guide.pdf");
Resource resource = new PathResource(path);
~~~

Đường dẫn nên lấy từ cấu hình đáng tin cậy của ứng dụng. Nếu người dùng có thể chọn file, hãy kiểm tra quyền truy cập, thư mục gốc được phép, kích thước file và loại file trước khi đọc.

Không nên ghép trực tiếp chuỗi đường dẫn do người dùng gửi vào một FileSystemResource mà không kiểm tra. Cần phòng tránh path traversal như ../ khiến ứng dụng đọc được file ngoài vùng dữ liệu dự kiến.

### 3.5. ByteArrayResource và InputStreamResource

Với nội dung upload đã được lưu thành byte array, ByteArrayResource là lựa chọn phù hợp:

~~~java
Resource resource = new ByteArrayResource(uploadedBytes);
~~~

Resource này có thể tạo InputStream mới từ mảng byte khi được đọc.

InputStreamResource thường đại diện cho stream đã mở. Nó có thể chỉ đọc được một lần; không nên dùng nếu reader hoặc pipeline có thể cần mở lại cùng tài nguyên. Nếu có thể, ưu tiên ByteArrayResource hoặc Resource dựa trên file/path khi cần đọc lặp lại.

Điều này đặc biệt quan trọng khi một luồng ingest có retry. Nếu stream đã bị tiêu thụ ở lần đầu, lần retry có thể đọc được dữ liệu rỗng hoặc gặp lỗi.

## 4. ResourceLoader và cách tìm tài nguyên

ResourceLoader là abstraction giúp lấy một Resource từ chuỗi vị trí. Spring ApplicationContext cũng triển khai ResourceLoader, nên các bean có thể nhận ResourceLoader qua dependency injection.

Một số prefix phổ biến:

| Prefix | Ví dụ | Cách hiểu |
|---|---|---|
| classpath: | classpath:/documents/guide.txt | Tìm tài nguyên trên classpath |
| file: | file:///data/guide.txt | Truy cập tài nguyên trên filesystem |
| https: | https://example.org/guide.txt | Truy cập URL HTTPS |
| Không có prefix | documents/guide.txt | Cách diễn giải phụ thuộc ResourceLoader/ApplicationContext |

Ví dụ:

~~~java
@Component
public class ConfiguredDocumentSource {

    private final ResourceLoader resourceLoader;

    public ConfiguredDocumentSource(ResourceLoader resourceLoader) {
        this.resourceLoader = resourceLoader;
    }

    public Resource getConfiguredResource() {
        Resource resource = resourceLoader.getResource(
            "classpath:/documents/spring-ai-guide.txt"
        );

        if (!resource.exists() || !resource.isReadable()) {
            throw new IllegalStateException(
                "Document source is missing or unreadable: "
                    + resource.getDescription()
            );
        }

        return resource;
    }
}
~~~

ResourceLoader giúp tách vị trí nguồn khỏi cách đọc nội dung. Có thể đổi từ classpath: sang file: qua cấu hình môi trường mà không phải viết lại logic DocumentReader.

### 4.1. Đọc nhiều tài nguyên với ResourcePatternResolver

Nếu cần tìm nhiều tài liệu theo pattern, Spring cung cấp ResourcePatternResolver, mở rộng ResourceLoader. Prefix classpath*: có thể tìm tất cả tài nguyên khớp trên classpath, kể cả trong nhiều JAR:

~~~java
Resource[] resources =
    resourcePatternResolver.getResources(
        "classpath*:/knowledge/**/*.md"
    );
~~~

Cần lưu ý classpath: và classpath*: có ý nghĩa khác nhau:

- classpath: xác định một tài nguyên theo classpath.
- classpath*: tìm tất cả tài nguyên phù hợp trên classpath.

Khi ingest nhiều tài nguyên, hãy xử lý từng Resource độc lập để có thể ghi nhận nguồn gây lỗi, tiếp tục với file hợp lệ và tránh một file hỏng làm dừng toàn bộ batch nếu chính sách ứng dụng cho phép.

## 5. Chọn DocumentReader theo định dạng

DocumentReader cần hiểu cấu trúc của dữ liệu đầu vào. Không có một reader duy nhất tối ưu cho mọi định dạng.

Một số reader thường gặp trong Spring AI:

| Reader | Định dạng hoặc nguồn | Đặc điểm trích xuất |
|---|---|---|
| TextReader | Văn bản thuần | Đọc nội dung file thành Document |
| JsonReader | JSON | Chọn trường JSON để làm nội dung và tạo metadata |
| MarkdownDocumentReader | Markdown | Nhận diện heading, paragraph, code block và blockquote |
| JsoupDocumentReader | HTML | Dùng CSS selector để lấy phần nội dung cần thiết |
| PagePdfDocumentReader | PDF | Trích xuất theo trang hoặc nhóm trang |
| ParagraphPdfDocumentReader | PDF có cấu trúc mục lục phù hợp | Có thể phân đoạn theo cấu trúc paragraph |
| TikaDocumentReader | Nhiều định dạng như PDF, DOCX, PPTX, HTML | Dùng Apache Tika để trích xuất văn bản |

Các reader chuyên biệt có thể nằm trong artifact riêng. Khi thêm dependency, hãy đối chiếu tên artifact và API với phiên bản Spring AI mà dự án đang sử dụng.

### 5.1. TextReader

TextReader phù hợp với file văn bản thuần. Reader thường đưa toàn bộ nội dung file vào một Document. Có thể thêm metadata tùy chỉnh:

~~~java
Resource resource =
    new ClassPathResource("documents/operations-guide.txt");

TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("category", "operations");
reader.getCustomMetadata().put("language", "vi");

List<Document> documents = reader.read();
~~~

Với cách đọc này, một file dài có thể tạo thành một Document rất lớn. Điều đó không có nghĩa là nên đưa toàn bộ nội dung vào một embedding request. Bước transform cần chia nội dung thành các chunk phù hợp trước khi tạo embedding.

### 5.2. JsonReader

JSON thường chứa cả trường nội dung lẫn trường dữ liệu có cấu trúc. Không phải mọi trường đều cần đưa vào embedding.

Ví dụ dữ liệu:

~~~json
[
  {
    "id": "kb-001",
    "title": "Cấu hình PGvector",
    "description": "Hướng dẫn tạo vector store với PostgreSQL",
    "category": "database",
    "language": "vi"
  },
  {
    "id": "kb-002",
    "title": "EmbeddingModel",
    "description": "Cách tạo embedding từ văn bản",
    "category": "spring-ai",
    "language": "vi"
  }
]
~~~

Có thể chọn những trường có ý nghĩa ngữ nghĩa làm nội dung Document, đồng thời giữ ID hoặc category trong metadata. Ví dụ, cấu hình JsonReader với các trường title và description sẽ giúp nội dung dễ tìm kiếm hơn so với việc embedding toàn bộ JSON gồm nhiều trường kỹ thuật không cần thiết.

Khi dữ liệu JSON lồng nhau, hãy xác định rõ trường nào là nội dung, trường nào là metadata. Không nên đưa token, secret, thông tin cá nhân hoặc trường nội bộ không cần thiết vào embedding.

### 5.3. MarkdownDocumentReader

Markdown thường được dùng cho tài liệu kỹ thuật vì có heading, danh sách, bảng và code block. MarkdownDocumentReader có thể nhận diện cấu trúc Markdown và tạo Document theo các phần nội dung.

Một số tùy chọn cấu hình có thể kiểm soát:

- Dùng horizontal rule để tạo ranh giới Document.
- Giữ code block trong nội dung xung quanh hoặc tách thành Document riêng.
- Giữ blockquote cùng nội dung hoặc tách riêng.
- Bổ sung metadata chung cho các Document.

Ví dụ cấu hình theo API của reader:

~~~java
MarkdownDocumentReaderConfig config =
    MarkdownDocumentReaderConfig.builder()
        .withHorizontalRuleCreateDocument(true)
        .withIncludeCodeBlock(true)
        .withIncludeBlockquote(true)
        .withAdditionalMetadata("source", "spring-ai-guide.md")
        .build();

MarkdownDocumentReader reader =
    new MarkdownDocumentReader(resource, config);

List<Document> documents = reader.read();
~~~

Tài liệu kỹ thuật thường có code block quan trọng. Nếu tách code thành Document riêng, nên giữ metadata liên kết với heading hoặc section chứa đoạn code để kết quả retrieval không mất ngữ cảnh.

### 5.4. JsoupDocumentReader

Với HTML, lấy toàn bộ nội dung trang có thể đưa cả menu, footer, quảng cáo và phần điều hướng vào corpus. JsoupDocumentReader dùng CSS selector để chỉ lấy phần nội dung cần thiết.

Ví dụ, có thể chọn các đoạn trong thẻ article, lấy title và metadata từ thẻ meta. Cấu hình cũng có thể điều khiển việc đưa URL của liên kết vào metadata hoặc gom nhiều phần tử thành một Document.

Cần kiểm tra HTML thực tế vì cấu trúc trang web có thể thay đổi. Một selector quá rộng có thể lấy cả phần điều hướng; selector quá hẹp có thể bỏ sót nội dung chính.

### 5.5. PagePdfDocumentReader và ParagraphPdfDocumentReader

PDF có thể chứa văn bản theo trang, bảng, header, footer hoặc cấu trúc mục lục. Hai reader PDF có cách phân đoạn khác nhau:

- PagePdfDocumentReader thường tạo Document theo trang hoặc số trang được cấu hình.
- ParagraphPdfDocumentReader có thể dựa vào catalog hoặc mục lục PDF để xác định ranh giới paragraph/section; không phải mọi PDF đều có cấu trúc này.

PDF scan chỉ chứa hình ảnh có thể không có text layer để trích xuất trực tiếp. Khi đó cần OCR hoặc một giải pháp xử lý hình ảnh phù hợp trước khi tạo embedding văn bản.

Khi trích xuất PDF, cần kiểm tra thứ tự đọc, bảng, ký tự tiếng Việt, header/footer và số trang. Metadata page giúp người dùng truy lại đúng vị trí trong tài liệu nguồn.

### 5.6. TikaDocumentReader

Apache Tika hỗ trợ nhận diện và trích xuất văn bản từ nhiều định dạng, chẳng hạn PDF, DOC/DOCX, PPT/PPTX và HTML. TikaDocumentReader hữu ích khi ứng dụng cần xử lý nhiều định dạng file khác nhau.

Tuy nhiên, một reader tổng quát không đảm bảo nội dung được trích xuất tối ưu cho mọi file. Với PDF có bố cục đặc biệt, HTML có cấu trúc rõ hoặc Markdown nhiều code block, reader chuyên biệt có thể cho kết quả phù hợp hơn.

Nội dung trích xuất thường được giữ trong bộ nhớ. Phiên bản reader có thể đặt giới hạn số ký tự tối đa để tránh tài liệu làm cạn heap. Cần kiểm tra giới hạn và cấu hình theo tài liệu đúng phiên bản đang dùng; không nên tắt giới hạn với nguồn không tin cậy nếu chưa có kiểm soát kích thước đầu vào.

## 6. Ví dụ kết hợp Spring Resource và DocumentReader

Một component có thể nhận Resource từ cấu hình, kiểm tra khả năng đọc rồi chuyển giao cho reader:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeTextExtractor {

    private final Resource source;

    public KnowledgeTextExtractor(
            @Value("classpath:/documents/knowledge.txt")
            Resource source) {
        this.source = source;
    }

    public List<Document> extract() {
        if (!source.exists() || !source.isReadable()) {
            throw new IllegalStateException(
                "Cannot read source: " + source.getDescription()
            );
        }

        TextReader reader = new TextReader(source);
        reader.getCustomMetadata().put("source", source.getDescription());
        reader.getCustomMetadata().put("format", "text");

        return reader.read();
    }
}
~~~

Trong ví dụ:

1. Spring inject Resource trỏ đến tài liệu trên classpath.
2. Component kiểm tra nguồn tồn tại và có thể đọc.
3. TextReader đọc nội dung và tạo danh sách Document.
4. Metadata source và format được gắn vào Document.
5. Kết quả được trả về cho bước transform tiếp theo.

Đoạn code dùng TextReader để minh họa luồng cơ bản. Nếu nguồn là PDF, JSON, HTML hoặc Markdown, cần thay bằng reader tương ứng và khai báo module phụ thuộc cần thiết.

## 7. Metadata cần được giữ ngay từ bước trích xuất

Metadata được gắn trong giai đoạn đọc dữ liệu có thể giúp các bước sau giữ được nguồn gốc và ngữ cảnh. Những trường thường hữu ích:

| Metadata | Mục đích |
|---|---|
| source | Tên file, URL nội bộ hoặc mã nguồn |
| documentId | Định danh tài liệu gốc |
| page | Trang PDF |
| section | Heading hoặc tên mục |
| language | Ngôn ngữ nội dung |
| category | Nhóm tài liệu |
| version | Phiên bản tài liệu |
| tenantId | Phạm vi khách hàng hoặc tổ chức nếu ứng dụng đa tenant |
| accessLevel | Nhãn quyền truy cập do hệ thống xác định |

Metadata phải được thiết kế có chủ đích. Nếu một thuộc tính sẽ được dùng để lọc retrieval, cần kiểm tra kiểu dữ liệu, cách chuẩn hóa và khả năng hỗ trợ filter của VectorStore.

Không nên tin metadata do người dùng tự khai báo nếu nó ảnh hưởng đến phân quyền. Ví dụ, accessLevel=public không thể được chấp nhận chỉ vì người upload đặt giá trị đó. Quyền phải đến từ hệ thống xác thực và chính sách truy cập có thẩm quyền.

### 7.1. Bảo toàn quan hệ giữa Document và nguồn gốc

Khi một tài liệu được chia thành nhiều Document hoặc chunk, metadata nguồn cần được sao chép hoặc biến đổi phù hợp để mỗi chunk vẫn có thể truy ngược về tài liệu gốc.

Ví dụ:

~~~text
Tài liệu gốc: spring-ai-guide.pdf
       |
       +-- Trang 1 -> Document A
       +-- Trang 2 -> Document B
       +-- Trang 3 -> Document C
                    |
                    v
              Chunking
                    |
          +---------+---------+
          |         |         |
        Chunk 1   Chunk 2   Chunk 3
          |         |         |
          +---------+---------+
                    |
            Mỗi chunk giữ:
            documentId, source,
            page, section
~~~

Nếu metadata nguồn bị mất khi transform, ứng dụng có thể tìm thấy đoạn nội dung nhưng không biết tài liệu hoặc trang nào chứa đoạn đó. Điều này làm giảm khả năng trích dẫn và kiểm chứng kết quả RAG.

## 8. Ranh giới giữa trích xuất và chunking

DocumentReader tạo ra Document theo cấu trúc phù hợp với định dạng nguồn. Chunking là bước transform tiếp theo, nhằm tạo những đơn vị nội dung phù hợp với giới hạn embedding model và mục tiêu retrieval.

Không nên mặc định mỗi Document từ reader chính là một chunk.

Ví dụ:

- TextReader có thể tạo một Document chứa toàn bộ file.
- PagePdfDocumentReader có thể tạo một Document cho mỗi trang.
- MarkdownDocumentReader có thể tạo Document theo section hoặc block.
- JsonReader có thể tạo Document cho từng object hoặc phần nội dung được chọn.

Sau đó, TokenTextSplitter hoặc một DocumentTransformer khác có thể chia nội dung thành chunk theo token, kích thước, overlap và ranh giới phù hợp.

Luồng Spring AI có thể được diễn đạt:

~~~java
List<Document> extractedDocuments = documentReader.read();

List<Document> chunks =
    tokenTextSplitter.split(extractedDocuments);

vectorStore.write(chunks);
~~~

Trong đó, VectorStore được cấu hình với EmbeddingModel tương thích để tạo vector và lưu dữ liệu. Cách gọi cụ thể có thể khác theo phiên bản Spring AI và loại VectorStore.

Khi thiết kế ranh giới chunk, cần xem xét cấu trúc tài liệu. Một đoạn code nên giữ heading giải thích liên quan; một bảng nên giữ tiêu đề cột; một đoạn PDF nên giữ số trang. Chia theo số token đơn thuần có thể cắt mất ngữ cảnh.

## 9. Xử lý lỗi trong bước trích xuất

Lỗi ở bước đọc dữ liệu có thể xuất phát từ nguồn, quyền truy cập, định dạng hoặc parser.

### 9.1. Resource không tồn tại hoặc không đọc được

Nguyên nhân thường gặp:

- Sai prefix classpath:.
- File không được đóng gói vào JAR.
- Sai đường dẫn hoặc file đã bị di chuyển.
- Tài khoản chạy ứng dụng không có quyền đọc.
- URL không truy cập được.

Nên kiểm tra exists(), isReadable() và log getDescription() để xác định nguồn gây lỗi.

### 9.2. Không thể chuyển Resource thành File

Một Resource có thể nằm trong JAR hoặc được cung cấp qua URL. Nếu code gọi getFile() trong khi nguồn không phải file vật lý, thao tác có thể thất bại.

Hãy dùng getInputStream() hoặc truyền Resource trực tiếp cho reader hỗ trợ Resource.

### 9.3. Định dạng không đúng hoặc file bị hỏng

Phần mở rộng không đảm bảo nội dung thực sự thuộc định dạng đó. File có thể bị hỏng, bị mã hóa sai hoặc có cấu trúc không được parser hỗ trợ.

Nên kiểm tra loại nội dung, kích thước, chữ ký định dạng khi phù hợp và xử lý exception theo từng file. Không nên dựa duy nhất vào tên file do người dùng gửi.

### 9.4. Sai charset hoặc lỗi tiếng Việt

Văn bản có thể bị lỗi dấu nếu đọc bằng charset không phù hợp. Với reader cho phép cấu hình charset, hãy dùng encoding đúng với nguồn. UTF-8 thường là lựa chọn mặc định phổ biến, nhưng không phải mọi file cũ đều dùng UTF-8.

Cần kiểm tra nội dung sau extraction bằng các mẫu có dấu tiếng Việt, ký tự đặc biệt và code identifier.

### 9.5. Tài liệu quá lớn

Reader có thể đưa nội dung vào bộ nhớ trước khi tạo Document. Một file rất lớn hoặc file nén có tỷ lệ giải nén bất thường có thể gây áp lực lên heap.

Nên áp dụng giới hạn:

- Kích thước file đầu vào.
- Số trang hoặc số bản ghi.
- Số ký tự trích xuất.
- Thời gian xử lý.
- Số file xử lý đồng thời.
- Kích thước batch và queue.

Với dữ liệu lớn, nên xử lý theo batch hoặc streaming nếu reader và định dạng hỗ trợ. Tránh tải toàn bộ corpus vào bộ nhớ cùng lúc.

### 9.6. URL và rủi ro SSRF

Không nên tạo DocumentReader trực tiếp từ URL tùy ý do người dùng cung cấp. Nếu ứng dụng cho phép đọc tài liệu qua URL, cần kiểm soát:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Allowlist hostname hoặc domain đáng tin cậy.
- Chặn truy cập loopback, link-local và địa chỉ IP nội bộ ngoài phạm vi cho phép.
- Kiểm soát redirect để tránh chuyển hướng đến địa chỉ bị cấm.
- Giới hạn kích thước response và thời gian tải.
- Kiểm tra loại nội dung và xác thực nguồn.
- Ghi log có kiểm soát, không để lộ URL chứa credential hoặc token.

Đặc biệt, ResourceLoader có thể diễn giải prefix file: hoặc URL theo cơ chế tương ứng. Vì vậy, không nên xem một chuỗi location là đường dẫn vô hại nếu nó đến trực tiếp từ request của người dùng.

## 10. Thiết kế bước Extract có khả năng vận hành

Một bước trích xuất tốt cần có khả năng quan sát, xử lý lỗi theo từng tài liệu và truy vết nguồn.

### 10.1. Ghi nhận trạng thái theo tài liệu

Với mỗi file, có thể ghi nhận:

- ID hoặc source key.
- Loại định dạng.
- Kích thước đầu vào.
- Reader được chọn.
- Số Document tạo ra.
- Thời gian trích xuất.
- Số ký tự hoặc token ước tính.
- Trạng thái thành công/thất bại.
- Mã lỗi đã chuẩn hóa.

Không nên ghi toàn bộ nội dung tài liệu vào log nếu nó có thể chứa dữ liệu nội bộ hoặc thông tin cá nhân.

### 10.2. Xử lý lỗi theo từng file

Trong batch ingest, một tài liệu hỏng không nhất thiết phải làm thất bại tất cả tài liệu còn lại. Có thể phân loại:

- Lỗi tạm thời: timeout, lỗi mạng hoặc dịch vụ lưu trữ tạm thời không khả dụng.
- Lỗi vĩnh viễn: định dạng không hỗ trợ, file hỏng hoặc quyền truy cập bị từ chối.
- Lỗi cấu hình: sai Resource location, thiếu dependency hoặc thiếu cấu hình reader.

Chỉ retry lỗi có khả năng phục hồi. Với lỗi dữ liệu, nên đưa file vào danh sách cần xử lý lại sau khi nguồn được sửa. Retry phải có giới hạn và backoff để tránh tạo tải lớn.

### 10.3. Tính lặp lại và cập nhật tài liệu

Nếu một tài liệu được ingest nhiều lần, ứng dụng cần nhận diện được bản cập nhật. Có thể lưu source ID, checksum, version hoặc thời điểm sửa đổi trong metadata hoặc hệ thống quản lý ingestion.

Khi nguồn không đổi, ứng dụng có thể bỏ qua việc trích xuất và embedding lại. Khi nguồn thay đổi, cần xác định các Document/chunk cũ liên quan để cập nhật hoặc xóa khỏi VectorStore theo chính sách đồng bộ.

### 10.4. Tách reader theo loại nguồn

Trong ứng dụng có nhiều loại tài liệu, nên có một thành phần điều phối chọn reader dựa trên loại file đã được xác thực. Ví dụ:

~~~text
              Resource
                 |
                 v
          Kiểm tra nguồn
                 |
                 v
          Nhận diện định dạng
                 |
       +---------+---------+
       |         |         |
       v         v         v
   TextReader  PDFReader  TikaReader
       |         |         |
       +---------+---------+
                 |
                 v
           List<Document>
~~~

Việc chọn reader nên dựa trên định dạng thực tế và cấu hình được kiểm soát. Không nên cho phép người dùng truyền tên class hoặc reader implementation để ứng dụng khởi tạo tùy ý.

## 11. Checklist cho DocumentReader và Spring Resource

Trước khi đưa bước trích xuất vào vận hành, hãy kiểm tra:

- [ ] Resource trỏ đến đúng nguồn và có thể đọc.
- [ ] Đã chọn kiểu Resource phù hợp: classpath, filesystem, URL, byte array hoặc stream.
- [ ] Không giả định mọi Resource đều chuyển được thành File.
- [ ] Đã chọn DocumentReader phù hợp với định dạng và cấu trúc nội dung.
- [ ] Đã khai báo module phụ thuộc của reader nếu reader nằm trong artifact riêng.
- [ ] Charset được xác định đúng và tiếng Việt hiển thị chính xác.
- [ ] Metadata source, document ID, page/section và ngữ cảnh cần thiết được giữ lại.
- [ ] Nội dung nhạy cảm không bị đưa vào metadata hoặc log ngoài chính sách.
- [ ] Có giới hạn kích thước, thời gian và số tài liệu xử lý.
- [ ] Không dùng URL tùy ý do người dùng cung cấp làm nguồn đọc.
- [ ] Có xử lý lỗi và retry phù hợp cho từng file.
- [ ] Đã kiểm tra nội dung trích xuất trước khi chuyển sang chunking.
- [ ] Đã xác định cách cập nhật hoặc loại bỏ Document cũ khi nguồn thay đổi.

## 12. Ghi nhớ

- DocumentReader là abstraction của Spring AI để đọc nguồn dữ liệu và tạo List<Document>. API ETL hỗ trợ get() và phương thức tên miền read().
- Resource của Spring Framework mô tả nơi và cách truy cập dữ liệu, giúp reader làm việc với classpath, filesystem, URL và nguồn trong bộ nhớ.
- ResourceLoader tạo Resource từ location; ResourcePatternResolver hỗ trợ tìm nhiều Resource theo pattern.
- Chọn reader theo định dạng và cấu trúc: TextReader, JsonReader, MarkdownDocumentReader, JsoupDocumentReader, PDF readers hoặc TikaDocumentReader.
- DocumentReader thực hiện extraction. Chunking thuộc bước transform tiếp theo; một Document từ reader chưa chắc là một chunk tối ưu.
- Metadata cần giữ nguồn gốc và ngữ cảnh để hỗ trợ truy vết, trích dẫn và filter trong retrieval.
- Không mặc định Resource là File; ưu tiên stream hoặc reader nhận Resource.
- Kiểm soát kích thước, charset, quyền truy cập và URL đầu vào để bước trích xuất an toàn và ổn định.
- Sau khi kiểm tra nội dung và metadata, chuyển Document sang bước chuẩn hóa, chunking, embedding và lưu vào VectorStore.

## Tài liệu tham khảo

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring Framework Reference – Resources](https://docs.spring.io/spring-framework/reference/core/resources.html)

API, tên artifact và cấu hình reader có thể thay đổi theo phiên bản Spring AI. Khi triển khai, hãy đối chiếu tài liệu đúng phiên bản được quản lý trong dự án.

