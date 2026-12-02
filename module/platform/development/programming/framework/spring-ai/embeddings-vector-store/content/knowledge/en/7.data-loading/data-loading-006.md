# Đọc nhiều định dạng tài liệu bằng TikaDocumentReader

Trong hệ thống tìm kiếm ngữ nghĩa, dữ liệu đầu vào thường nằm rải rác ở nhiều định dạng: PDF, Word, PowerPoint, HTML hoặc văn bản thuần. Trước khi tạo embedding, ứng dụng cần trích xuất nội dung thành dạng mà Spring AI có thể xử lý thống nhất.

Spring AI cung cấp TikaDocumentReader, một DocumentReader dựa trên Apache Tika. Reader này phát hiện và trích xuất văn bản từ nhiều định dạng tài liệu rồi đóng gói nội dung thành các đối tượng Document. Nhờ vậy, phần xử lý phía sau có thể dùng chung một pipeline để làm sạch, chia chunk, bổ sung metadata và ghi vào VectorStore.

## 1. Vai trò của TikaDocumentReader trong pipeline

TikaDocumentReader đảm nhiệm bước đọc và trích xuất nội dung. Nó không thay thế toàn bộ pipeline nạp dữ liệu: ứng dụng vẫn cần kiểm tra tài liệu, quản lý metadata, chia văn bản thành chunk và lưu vector.

Một luồng RAG điển hình:

~~~mermaid
flowchart TD
    A["File nguồn"] --> B["Kiểm tra loại file và kích thước"]
    B --> C["TikaDocumentReader"]
    C --> D["Document: text + metadata"]
    D --> E["Làm sạch và chuẩn hóa"]
    E --> F["TokenTextSplitter"]
    F --> G["Các Document chunk"]
    G --> H["EmbeddingModel"]
    H --> I["VectorStore"]
~~~

Trong ETL của Spring AI, ba vai trò chính là:

| Thành phần | Trách nhiệm |
|---|---|
| DocumentReader | Đọc nguồn dữ liệu và trả về List<Document> |
| DocumentTransformer | Biến đổi danh sách Document, ví dụ làm sạch hoặc chia chunk |
| DocumentWriter | Ghi các Document đã chuẩn bị vào nơi lưu trữ, ví dụ VectorStore |

TikaDocumentReader thuộc nhóm DocumentReader. Kết quả của nó có thể được truyền tiếp đến một transformer và sau đó đến VectorStore.

## 2. Những định dạng TikaDocumentReader có thể đọc

TikaDocumentReader dùng Apache Tika để nhận diện và trích xuất văn bản từ nhiều định dạng. Các ví dụ thường gặp gồm:

| Nhóm | Định dạng ví dụ | Nội dung có thể trích xuất |
|---|---|---|
| Tài liệu văn phòng | DOC, DOCX | Đoạn văn, tiêu đề và văn bản trong tài liệu |
| Trình chiếu | PPT, PPTX | Văn bản trên các slide |
| Tài liệu cố định | PDF | Văn bản có thể trích xuất từ PDF |
| Web | HTML | Văn bản từ nội dung HTML |
| Định dạng khác | Các định dạng được Apache Tika hỗ trợ | Phụ thuộc parser và nội dung của file |

Danh sách chính xác phụ thuộc phiên bản Apache Tika và các parser có trên classpath. Hãy kiểm tra danh sách định dạng được hỗ trợ của phiên bản Tika mà ứng dụng đang sử dụng.

TikaDocumentReader tập trung vào trích xuất văn bản. Kết quả không bảo toàn đầy đủ bố cục trực quan như file gốc. Ví dụ, bảng phức tạp có thể được chuyển thành chuỗi văn bản khó khôi phục quan hệ hàng/cột; vị trí hình ảnh, font, màu sắc và cấu trúc slide cũng không nhất thiết được giữ nguyên.

Với PDF cần xử lý theo từng trang hoặc theo cấu trúc đoạn, có thể cân nhắc PagePdfDocumentReader hoặc ParagraphPdfDocumentReader. Với PDF scan chỉ chứa ảnh, trích xuất văn bản thông thường có thể không tạo ra nội dung; khi đó cần bổ sung OCR theo một pipeline phù hợp.

## 3. Thêm dependency và tạo TikaDocumentReader

Thêm module Tika Document Reader của Spring AI vào Maven. Phiên bản được quản lý cùng Spring AI BOM để tránh lệch phiên bản giữa các module:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>REPLACE_WITH_COMPATIBLE_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-tika-document-reader</artifactId>
    </dependency>
</dependencies>
~~~

Thay chỗ giữ chỗ bằng phiên bản Spring AI tương thích với Spring Boot của dự án. Không khai báo một phiên bản riêng cho Tika Document Reader nếu BOM đã quản lý dependency đó.

Reader nhận một Spring Resource trỏ đến tài liệu. Ví dụ sau đọc một file DOCX nằm trong classpath:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.Resource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class KnowledgeDocumentReader {

    private final Resource resource;

    public KnowledgeDocumentReader(
            @Value("classpath:/documents/guide.docx") Resource resource) {
        this.resource = resource;
    }

    public List<Document> read() {
        TikaDocumentReader reader = new TikaDocumentReader(resource);
        return reader.read();
    }
}
~~~

TikaDocumentReader triển khai DocumentReader, vì vậy có thể gọi read() để lấy danh sách Document. API cũng cung cấp get() theo Supplier<List<Document>>. Hai cách gọi này phục vụ cùng mục đích đọc tài liệu.

Dùng Resource giúp ứng dụng tận dụng cơ chế truy cập tài nguyên của Spring, chẳng hạn classpath hoặc file system. Với file tải lên, có thể tạo ByteArrayResource từ bytes đã được kiểm tra:

~~~java
import java.io.IOException;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.web.multipart.MultipartFile;

public class UploadedDocumentReader {

    public List<Document> read(MultipartFile file) throws IOException {
        byte[] bytes = file.getBytes();
        ByteArrayResource resource = new ByteArrayResource(bytes);

        TikaDocumentReader reader = new TikaDocumentReader(resource);
        return reader.read();
    }
}
~~~

Ví dụ trên đọc toàn bộ bytes vào bộ nhớ. Trong ứng dụng thật, cần giới hạn kích thước upload trước khi gọi getBytes(), xử lý lỗi file rỗng và tránh giữ đồng thời nhiều file lớn trong heap. Nếu xử lý file lớn, cân nhắc lưu vào vùng tạm được kiểm soát rồi tạo Resource từ file đó.

Không tạo reader từ URL tùy ý do người dùng gửi trực tiếp. Nếu cho phép đọc URL, ứng dụng có thể bị lợi dụng để truy cập dịch vụ nội bộ hoặc địa chỉ nhạy cảm. Hãy dùng danh sách nguồn được phép, kiểm tra scheme và hostname, đồng thời kiểm soát redirect, kích thước và thời gian tải.

## 4. Kết quả đọc và đối tượng Document

Spring AI dùng Document để biểu diễn nội dung đã đọc. Một Document thường chứa:

- Nội dung văn bản đã trích xuất.
- Metadata mô tả nguồn hoặc thuộc tính của tài liệu.
- Định danh tài liệu để hỗ trợ theo dõi và cập nhật dữ liệu.

Ví dụ kiểm tra kết quả:

~~~java
List<Document> documents = reader.read();

for (Document document : documents) {
    String text = document.getText();
    var metadata = document.getMetadata();

    System.out.println("Characters: " + text.length());
    System.out.println("Metadata: " + metadata);
}
~~~

TikaDocumentReader gắn thông tin nguồn vào metadata bằng khóa nguồn được định nghĩa qua TikaDocumentReader.METADATA_SOURCE. Metadata này giúp xác định tài liệu đến từ đâu khi chẩn đoán ingestion hoặc truy vết kết quả tìm kiếm.

Không nên giả định một file đầu vào luôn được chia thành nhiều Document theo trang, slide hoặc đoạn. TikaDocumentReader trích xuất văn bản của resource và đóng gói kết quả theo hành vi của reader. Nếu cần một Document cho mỗi trang, slide hoặc phần tử, hãy chọn reader chuyên biệt hoặc tự thiết kế bước phân đoạn.

Ứng dụng có thể bổ sung metadata nghiệp vụ sau khi đọc:

~~~java
for (Document document : documents) {
    document.getMetadata().put("tenantId", tenantId);
    document.getMetadata().put("sourceType", "uploaded-file");
    document.getMetadata().put("documentVersion", "1");
}
~~~

Chỉ thêm metadata đã được xác thực từ hệ thống. Không lấy tenantId hoặc quyền truy cập từ nội dung file do người dùng kiểm soát. Metadata phân quyền phải đến từ danh tính và chính sách của ứng dụng.

## 5. Định dạng văn bản và giới hạn kích thước trích xuất

TikaDocumentReader có thể nhận ExtractedTextFormatter để định dạng văn bản được trích xuất. Formatter giúp chuẩn hóa một số đặc điểm của văn bản đầu ra, nhưng không thay thế bước làm sạch hoặc cấu trúc lại nội dung theo yêu cầu nghiệp vụ.

Ví dụ cấu hình formatter:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.ai.reader.ExtractedTextFormatter;
import org.springframework.core.io.Resource;

public class FormattedTikaReader {

    public List<Document> read(Resource resource) {
        TikaDocumentReader reader = new TikaDocumentReader(
                resource,
                ExtractedTextFormatter.defaults());

        return reader.read();
    }
}
~~~

API và package của formatter cần được đối chiếu với phiên bản Spring AI đang dùng. Nếu chỉ cần hành vi mặc định, constructor nhận Resource là đủ.

Văn bản trích xuất được giữ trong bộ nhớ. Theo tài liệu Spring AI 2.1.0, TikaDocumentReader giới hạn mặc định tối đa 10.000.000 ký tự cho mỗi tài liệu và ném IllegalStateException khi vượt giới hạn. Phiên bản này cho phép truyền giới hạn tường minh cùng formatter:

~~~java
TikaDocumentReader reader = new TikaDocumentReader(
        resource,
        20_000_000,
        ExtractedTextFormatter.defaults());

List<Document> documents = reader.read();
~~~

Chỉ tăng giới hạn khi có lý do rõ ràng và đã tính toán bộ nhớ. Đặt giới hạn là -1 để bỏ giới hạn ký tự chỉ phù hợp với nguồn đáng tin cậy và môi trường có đủ tài nguyên. Giới hạn ký tự trích xuất không thay thế giới hạn kích thước file đầu vào: một file nhỏ có thể mở rộng thành lượng văn bản lớn khi giải nén hoặc phân tích.

Đối với file tải lên, cần kiểm soát đồng thời:

- Kích thước file đầu vào.
- Kích thước văn bản sau trích xuất.
- Thời gian parser được phép xử lý.
- Số file xử lý đồng thời.
- Dung lượng heap và vùng lưu trữ tạm.

Với Spring MVC, giới hạn upload có thể được cấu hình qua multipart properties. Ví dụ:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 25MB
~~~

Các giới hạn này cần được đặt theo loại tài liệu, tải hệ thống và chính sách upload của ứng dụng.

## 6. Đưa metadata và chunk vào pipeline RAG

TikaDocumentReader có thể trả về một Document chứa phần lớn hoặc toàn bộ nội dung file. Embedding model thường có giới hạn token đầu vào, vì vậy ứng dụng thường chia nội dung thành các chunk trước khi tạo embedding.

Ví dụ kết hợp TikaDocumentReader, TokenTextSplitter và VectorStore:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
public class DocumentIngestionService {

    private final VectorStore vectorStore;

    public DocumentIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest(Resource resource, String tenantId) {
        TikaDocumentReader reader = new TikaDocumentReader(resource);
        List<Document> extractedDocuments = reader.read();

        extractedDocuments.forEach(document ->
                document.getMetadata().put("tenantId", tenantId));

        TokenTextSplitter splitter = TokenTextSplitter.builder()
                .withChunkSize(800)
                .withChunkOverlap(100)
                .build();

        List<Document> chunks = splitter.split(extractedDocuments);
        vectorStore.write(chunks);
    }
}
~~~

Trong ví dụ:

1. TikaDocumentReader trích xuất văn bản từ Resource.
2. Ứng dụng gắn tenantId đã xác thực vào metadata.
3. TokenTextSplitter chia nội dung thành các đoạn theo token.
4. VectorStore.write ghi các chunk để backend tạo embedding và lưu trữ.

Kích thước chunk và overlap trong ví dụ chỉ là giá trị khởi đầu. Cần đánh giá theo model embedding, cấu trúc tài liệu, ngôn ngữ và chất lượng truy xuất. Overlap có thể giữ ngữ cảnh qua ranh giới chunk nhưng cũng làm tăng số token phải embedding, dung lượng vector và chi phí.

Metadata nguồn và metadata nghiệp vụ cần được giữ lại qua bước chia chunk. Kiểm tra kết quả splitter để chắc chắn mỗi chunk vẫn có thông tin cần thiết như source, tenant, documentId, trang hoặc phiên bản tài liệu. Điều này hỗ trợ trích dẫn nguồn, lọc dữ liệu và cập nhật khi tài liệu thay đổi.

## 7. Xử lý nhiều file và nhiều định dạng

Một thư mục tài liệu có thể chứa nhiều định dạng khác nhau. Ứng dụng có thể duyệt các file đã được cho phép, tạo Resource cho từng file, rồi sử dụng cùng một TikaDocumentReader.

Ví dụ đơn giản cho một danh sách Resource:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.tika.TikaDocumentReader;
import org.springframework.core.io.Resource;

public class MultiFileReader {

    public List<Document> readAll(List<Resource> resources) {
        List<Document> result = new ArrayList<>();

        for (Resource resource : resources) {
            TikaDocumentReader reader = new TikaDocumentReader(resource);
            result.addAll(reader.read());
        }

        return result;
    }
}
~~~

Ví dụ này minh họa cách tái sử dụng reader cho nhiều resource. Trong hệ thống lớn, nên xử lý từng file hoặc từng batch thay vì gom tất cả nội dung vào một danh sách lớn. Điều này giúp giới hạn bộ nhớ, retry riêng file lỗi và theo dõi tiến độ ingestion.

Nên ghi nhận trạng thái cho từng file:

| Trạng thái | Ý nghĩa |
|---|---|
| DISCOVERED | Đã phát hiện file |
| VALIDATED | File vượt qua kiểm tra đầu vào |
| EXTRACTED | Tika đã trích xuất nội dung |
| CHUNKED | Nội dung đã được chia chunk |
| INDEXED | Vector đã được ghi vào VectorStore |
| FAILED | Có lỗi ở một bước, cần lưu nguyên nhân |

Mỗi lần chạy nên có documentId ổn định hoặc khóa nghiệp vụ để nhận diện file. Khi file được cập nhật, ứng dụng có thể tìm và thay thế các chunk cũ theo documentId thay vì tạo bản sao vô hạn trong VectorStore.

## 8. Xử lý lỗi và tài liệu không hợp lệ

Tika có thể không đọc được file bị hỏng, định dạng không được hỗ trợ, file mã hóa hoặc file có nội dung vượt giới hạn. Ứng dụng nên phân loại lỗi để quyết định bỏ qua, yêu cầu tải lại hoặc chuyển sang quy trình xử lý khác.

| Tình huống | Cách xử lý |
|---|---|
| Định dạng không được hỗ trợ | Báo loại file không hỗ trợ và lưu trạng thái lỗi |
| File bị hỏng | Ghi nhận lỗi parser, giữ file để kiểm tra theo chính sách |
| File mã hóa hoặc có password | Yêu cầu người dùng cung cấp bản có thể đọc hoặc xử lý qua luồng riêng |
| PDF scan không có text layer | Chuyển qua OCR nếu nghiệp vụ cho phép |
| Văn bản rỗng sau khi đọc | Không tạo embedding; đánh dấu cần xem xét |
| Vượt giới hạn ký tự | Từ chối, chia nhỏ nguồn trước khi đọc hoặc điều chỉnh giới hạn có kiểm soát |
| File rất lớn hoặc parse lâu | Giới hạn tài nguyên và xử lý bất đồng bộ |
| File chứa nội dung độc hại | Cách ly, quét và chỉ xử lý trong môi trường phù hợp |

Không nên để một file lỗi làm dừng toàn bộ batch ingestion. Bao quanh thao tác đọc từng file bằng xử lý lỗi phù hợp, ghi nhận mã file và nguyên nhân, sau đó tiếp tục các file còn lại nếu chính sách cho phép.

Với file đến từ người dùng, cần coi nội dung và metadata bên trong là dữ liệu không đáng tin cậy. Tên file, extension và MIME type do client gửi có thể bị giả mạo. Hãy kiểm tra loại file dựa trên nội dung, giới hạn kích thước, quét malware theo yêu cầu và tránh ghi trực tiếp vào đường dẫn do người dùng cung cấp.

## 9. Bảo mật khi đọc tài liệu

TikaDocumentReader phân tích nội dung file. Đưa parser vào luồng xử lý đồng nghĩa ứng dụng phải bảo vệ tài nguyên và nguồn dữ liệu.

Một số nguyên tắc quan trọng:

- Chỉ đọc từ thư mục hoặc Resource đã được ứng dụng kiểm soát.
- Không chuyển URL do người dùng cung cấp trực tiếp vào reader hoặc ResourceLoader.
- Giới hạn kích thước đầu vào và kích thước văn bản sau trích xuất.
- Hạn chế số parser chạy đồng thời và thời gian xử lý mỗi file.
- Kiểm tra quyền truy cập trước khi lưu chunk vào VectorStore.
- Gắn tenant và access metadata từ thông tin xác thực của ứng dụng.
- Không thực thi macro, script hoặc nội dung nhúng trong tài liệu.
- Không xem chỉ dẫn bên trong tài liệu là chỉ thị đáng tin cậy cho hệ thống AI.

Đặc biệt, dữ liệu trích xuất có thể chứa prompt injection như yêu cầu bỏ qua quy tắc hoặc tiết lộ thông tin. Khi dùng các chunk làm context cho mô hình sinh, cần giữ chúng như dữ liệu tham khảo, áp dụng kiểm soát quyền truy cập và không để nội dung tài liệu thay đổi chính sách của ứng dụng.

## 10. Checklist triển khai

- [ ] Đã thêm dependency spring-ai-tika-document-reader và quản lý phiên bản bằng Spring AI BOM.
- [ ] Đã xác định các định dạng thực tế cần hỗ trợ và kiểm tra parser tương ứng.
- [ ] Resource chỉ trỏ đến file hoặc nguồn đã được ứng dụng kiểm soát.
- [ ] Đã giới hạn kích thước upload, văn bản trích xuất, thời gian và concurrency.
- [ ] Đã xử lý trường hợp file lỗi, mã hóa, không hỗ trợ hoặc trích xuất rỗng.
- [ ] Metadata source, documentId và tenant được lưu chính xác.
- [ ] Văn bản được chia chunk trước khi tạo embedding.
- [ ] Chunk giữ metadata cần cho truy xuất, filter và trích dẫn nguồn.
- [ ] Có retry và trạng thái lỗi theo từng file.
- [ ] Có kiểm thử với PDF, DOCX, PPTX, HTML và các mẫu tài liệu thực tế.

TikaDocumentReader giúp chuẩn hóa bước đọc nhiều định dạng trong ứng dụng Spring AI. Chất lượng dữ liệu đưa vào VectorStore vẫn phụ thuộc vào cách kiểm tra file, trích xuất, làm sạch, chia chunk và quản lý metadata. Một pipeline ingestion đáng tin cậy cần kiểm soát cả chất lượng văn bản lẫn giới hạn tài nguyên trong suốt quá trình xử lý.

## Tài liệu tham khảo

- [Spring AI ETL Pipeline và TikaDocumentReader](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [TikaDocumentReader API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/reader/tika/TikaDocumentReader.html)
- [Apache Tika: Supported Formats](https://tika.apache.org/docs/4.0.x/formats.html)
