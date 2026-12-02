# Kết nối DocumentReader, DocumentTransformer và DocumentWriter thành luồng ETL

Một ứng dụng tìm kiếm ngữ nghĩa thường nhận tài liệu từ nhiều nguồn: file tải lên, thư mục dùng chung, object storage, website, database hoặc hệ thống quản lý nội dung. Trước khi tìm kiếm được, dữ liệu cần được đọc, trích xuất, chuẩn hóa, chia đoạn, gắn metadata, tạo embedding và lưu vào vector store. Nếu mỗi bước được triển khai rời rạc trong nhiều service, luồng ingest dễ thiếu nhất quán, khó kiểm soát lỗi và khó chạy lại khi tài liệu thay đổi.

Spring AI cung cấp ba abstraction giúp tổ chức quy trình này: `DocumentReader`, `DocumentTransformer` và `DocumentWriter`. Chúng tương ứng với các giai đoạn Extract, Transform và Load trong ETL. Reader đọc nguồn và tạo `Document`; transformer biến đổi danh sách document; writer nhận các document đã chuẩn bị để ghi vào đích. `VectorStore` là đích lưu trữ phổ biến: khi nhận document, vector store sử dụng `EmbeddingModel` đã cấu hình để tạo vector và lưu nội dung cùng metadata.

Bài này trình bày cách kết nối ba abstraction thành một pipeline, bổ sung chunking và metadata, sau đó vận hành ingest theo lô có thể theo dõi và chạy lại an toàn.

## 1. ETL trong bài toán embeddings và vector search

ETL là viết tắt của Extract, Transform, Load:

- **Extract:** lấy dữ liệu từ nguồn và chuyển nó thành biểu diễn mà ứng dụng có thể xử lý. Với Spring AI, đầu ra thường là một hoặc nhiều `Document`.
- **Transform:** làm sạch, chuẩn hóa, bổ sung metadata, lọc nội dung không cần thiết và chia document thành các chunk phù hợp.
- **Load:** gửi các chunk tới đích lưu trữ. Khi đích là `VectorStore`, bước ghi thường kích hoạt việc tạo embedding và lưu vector.

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["DocumentReader"]
    B --> C["Document list"]
    C --> D["DocumentTransformer"]
    D --> E["Chuẩn hóa / metadata / chunking"]
    E --> F["DocumentWriter"]
    F --> G["VectorStore"]
    G --> H["EmbeddingModel"]
    H --> G
    G --> I[("Vector database")]
```

Trong sơ đồ, `VectorStore` là implementation hoặc adapter ở phía writer. `EmbeddingModel` tạo vector cho nội dung, còn vector database lưu vector, nội dung và metadata theo khả năng của implementation. Reader và transformer không cần biết chi tiết về database đang dùng.

Ví dụ, với một file Markdown hướng dẫn triển khai:

1. Reader lấy nội dung file và tạo `Document`.
2. Transformer chuẩn hóa khoảng trắng, thêm `sourceId`, `sourceUri` và phiên bản tài liệu.
3. Transformer tiếp theo chia nội dung thành các chunk.
4. Writer chuyển danh sách chunk sang `VectorStore`.
5. Vector store gọi embedding model đã cấu hình và ghi dữ liệu vào PGvector hoặc vector store khác.

Việc tách các bước giúp thay nguồn dữ liệu, quy tắc xử lý hoặc nơi lưu trữ mà không phải viết lại toàn bộ pipeline.

## 2. Vai trò và hợp đồng của ba abstraction

Trong Spring AI, các abstraction ETL được thiết kế để phối hợp với danh sách `Document`:

| Thành phần | Hợp đồng sử dụng | Trách nhiệm |
|---|---|---|
| `DocumentReader` | Cung cấp `List<Document>`; kế thừa vai trò `Supplier<List<Document>>` | Đọc nguồn và tạo document ban đầu |
| `DocumentTransformer` | Nhận `List<Document>` và trả về `List<Document>`; hoạt động như `Function<List<Document>, List<Document>>` | Biến đổi, lọc, làm giàu metadata hoặc chia đoạn |
| `DocumentWriter` | Nhận `List<Document>`; hoạt động như `Consumer<List<Document>>` | Ghi document đã xử lý vào đích |

Các hợp đồng này giúp nối các bước bằng những thao tác quen thuộc:

```java
List<Document> documents = reader.get();
List<Document> transformed = transformer.apply(documents);
writer.accept(transformed);
```

`DocumentReader` không quyết định cách chunking; `DocumentTransformer` không cần biết document sẽ được lưu vào PGvector hay một hệ thống khác; `DocumentWriter` không cần biết file gốc được đọc từ đâu. Mỗi thành phần tập trung vào một trách nhiệm và trao đổi qua `Document`.

Các package, reader cụ thể và builder option có thể thay đổi theo release Spring AI. Hãy đồng bộ dependency bằng BOM và đối chiếu API của đúng phiên bản trong dự án.

## 3. Document là đơn vị dữ liệu trung gian

`Document` thường mang hai phần chính:

- **Text:** nội dung văn bản mà embedding model sẽ xử lý.
- **Metadata:** các thuộc tính mô tả nguồn, vị trí, loại nội dung, phiên bản và điều kiện lọc.

Ví dụ một document có thể biểu diễn một trang trong tài liệu hướng dẫn:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document document = new Document(
        "Cấu hình datasource trong Spring Boot bằng JDBC URL, username và password.",
        Map.of(
                "sourceId", "spring-db-guide",
                "sourceUri", "s3://knowledge/spring-db-guide.md",
                "section", "Datasource configuration",
                "page", 4,
                "language", "vi"));
```

Text là phần được dùng để tạo embedding. Metadata hỗ trợ lọc kết quả, truy ngược nguồn, hiển thị vị trí và quản lý vòng đời tài liệu. Không nên nhét mọi thuộc tính kỹ thuật vào text nếu chúng không giúp mô tả ý nghĩa nội dung. Ví dụ, `tenantId`, `sourceUri` và `ingestedAt` thường phù hợp hơn ở metadata.

Với tài liệu có cấu trúc, metadata cần được xác định ngay từ lúc đọc hoặc ngay sau bước parse. Nếu chờ đến sau khi lưu vector mới tìm cách khôi phục nguồn và vị trí, ứng dụng có thể không còn đủ thông tin để xác định chunk thuộc trang, heading hay bản ghi nào.

## 4. Extract: đọc dữ liệu bằng DocumentReader

Reader chịu trách nhiệm lấy dữ liệu từ một nguồn và chuyển nó thành `Document`. Spring AI và các module tích hợp cung cấp reader cho một số định dạng phổ biến; ứng dụng cũng có thể viết reader riêng cho database, object storage hoặc API nội bộ.

Ví dụ với `TextReader` đọc một Spring `Resource`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;

Resource resource = new ClassPathResource("knowledge/database-guide.md");
DocumentReader reader = new TextReader(resource);

List<Document> documents = reader.get();
```

Reader tạo document từ nội dung nguồn. Với tài liệu PDF, DOCX, HTML hoặc định dạng khác, chọn reader/parser phù hợp và bổ sung dependency cần thiết. Với PDF scan hoặc ảnh, cần OCR trước khi đưa văn bản vào text embedding. Reader không tự động bảo đảm mọi file được trích xuất hoàn chỉnh; cần kiểm tra số trang, text rỗng, lỗi encoding, bảng và thứ tự đọc.

### Viết reader cho nguồn dữ liệu riêng

Nếu dữ liệu nằm trong hệ thống nội bộ, có thể triển khai `DocumentReader` bằng cách cung cấp danh sách document. Ví dụ dưới đây minh họa đọc các bản ghi từ một service nguồn:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;

class ProductCatalogReader implements DocumentReader {

    private final ProductCatalogClient catalogClient;

    ProductCatalogReader(ProductCatalogClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    @Override
    public List<Document> get() {
        return catalogClient.findPublishedProducts().stream()
                .map(product -> new Document(
                        "Tên: " + product.name()
                                + ". Mô tả: " + product.description(),
                        Map.of(
                                "sourceId", product.id(),
                                "category", product.category(),
                                "status", product.status())))
                .toList();
    }
}
```

`ProductCatalogClient` và `Product` là kiểu do ứng dụng định nghĩa. Reader chuyển bản ghi có cấu trúc thành text có nhãn và giữ các thuộc tính có ích trong metadata. Trong hệ thống lớn, không nên tải toàn bộ catalog vào một danh sách nếu dữ liệu vượt quá bộ nhớ; hãy dùng phân trang hoặc một reader chuyên xử lý từng batch.

## 5. Transform: chuẩn hóa, lọc và làm giàu metadata

Sau khi đọc, dữ liệu có thể chưa phù hợp để embedding. Một số nội dung cần chuẩn hóa khoảng trắng, bỏ header/footer lặp lại, loại bỏ bản ghi rỗng, gắn định danh nguồn hoặc chuyển dữ liệu có cấu trúc thành văn bản dễ hiểu.

`DocumentTransformer` nhận một danh sách document và trả về danh sách đã biến đổi. Ví dụ, transformer dưới đây bổ sung loại nguồn và thời điểm ingest:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;

class SourceMetadataTransformer implements DocumentTransformer {

    @Override
    public List<Document> apply(List<Document> documents) {
        return documents.stream()
                .filter(document -> document.getText() != null)
                .map(document -> {
                    String normalized = document.getText()
                            .replaceAll("\\s+", " ")
                            .trim();

                    if (normalized.isBlank()) {
                        return null;
                    }

                    Map<String, Object> metadata =
                            new java.util.HashMap<>(document.getMetadata());
                    metadata.put("ingestedAt", Instant.now().toString());
                    metadata.put("contentType", "knowledge-text");

                    return new Document(normalized, metadata);
                })
                .filter(java.util.Objects::nonNull)
                .toList();
    }
}
```

Ví dụ minh họa cách làm giàu document; cần điều chỉnh quy tắc chuẩn hóa theo loại nội dung. Không nên thay mọi chuỗi whitespace bằng một dấu cách nếu text chứa code, bảng hoặc định dạng mà khoảng trắng có ý nghĩa. Có thể tách transformer chuyên cho Markdown, code, log hoặc bảng để bảo toàn cấu trúc phù hợp.

Một transformer có thể thực hiện các nhiệm vụ sau:

- Chuẩn hóa Unicode, encoding và khoảng trắng theo chính sách của nguồn.
- Loại bỏ document rỗng hoặc nội dung không thuộc phạm vi index.
- Thêm `sourceId`, `sourceUri`, `tenantId`, `documentVersion` và `contentHash`.
- Chuẩn hóa ngày tháng, đơn vị đo và cách biểu diễn trường có cấu trúc.
- Loại bỏ dữ liệu trùng hoặc đánh dấu bản ghi cần kiểm tra.
- Tách nội dung thành chunk và sao chép metadata cần thiết xuống từng chunk.

Nên giữ bản gốc hoặc khả năng tải lại nguồn để có thể tái xử lý khi thay đổi parser, transformer hay embedding model.

## 6. Transform: chia document thành chunks

Một tài liệu có thể chứa nhiều chủ đề. Trước khi tạo embedding, thường cần chia thành những đoạn đủ tập trung nhưng vẫn giữ ngữ cảnh. Spring AI cung cấp `TokenTextSplitter` như một transformer dùng để chia document thành các đoạn nhỏ.

Ví dụ kết hợp splitter với danh sách document:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

DocumentTransformer splitter = TokenTextSplitter.builder()
        .withChunkSize(800)
        .withMinChunkSizeChars(350)
        .withMinChunkLengthToEmbed(5)
        .withMaxNumChunks(10000)
        .withKeepSeparator(true)
        .build();

List<Document> chunks = splitter.apply(documents);
```

Các giá trị chỉ là ví dụ. Builder API và đơn vị của tham số phải được kiểm tra theo phiên bản Spring AI. Không nên giả định `chunkSize` luôn là số token nếu release đang dùng định nghĩa khác. Với Markdown hoặc tài liệu có cấu trúc, có thể parse theo heading trước rồi mới dùng splitter cho mục quá dài.

Sau khi chia, kiểm tra số chunk, độ dài, metadata và khả năng truy nguồn. Nếu splitter không giữ metadata như mong muốn, hãy bổ sung metadata sau khi split hoặc dùng transformer tùy chỉnh.

## 7. Load: ghi document qua DocumentWriter

`DocumentWriter` nhận danh sách document đã chuẩn bị và ghi vào đích. Với bài toán embedding, đích phổ biến là `VectorStore`. Vector store nhận document, dùng embedding model được cấu hình để tạo vector, sau đó lưu vector cùng text và metadata theo implementation.

Có thể tạo adapter từ `VectorStore` sang `DocumentWriter` bằng lambda:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.writer.DocumentWriter;

DocumentWriter writer = documents -> vectorStore.add(documents);
```

Sau đó ghi danh sách chunk:

```java
writer.accept(chunks);
```

Adapter giúp pipeline phụ thuộc vào abstraction `DocumentWriter`. Khi cần đổi đích, có thể thay adapter bằng writer khác mà không phải sửa phần đọc và transform. Với `VectorStore` đã được cấu hình cùng `EmbeddingModel`, writer không cần tự gọi `EmbeddingModel.embed()` trước khi ghi; làm như vậy có thể tạo embedding hai lần hoặc khiến vector không khớp model được store sử dụng.

### Ví dụ writer riêng cho một đích khác

Không phải pipeline nào cũng ghi trực tiếp vào vector database. Có thể cần ghi bản sao document đã chuẩn hóa vào kho lưu trữ hoặc hệ thống audit. Khi đó, writer riêng có thể triển khai `DocumentWriter`:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.writer.DocumentWriter;

class ArchiveDocumentWriter implements DocumentWriter {

    private final ArchiveRepository repository;

    ArchiveDocumentWriter(ArchiveRepository repository) {
        this.repository = repository;
    }

    @Override
    public void accept(List<Document> documents) {
        repository.saveAll(documents);
    }
}
```

`ArchiveRepository` là thành phần do ứng dụng định nghĩa. Nếu vừa ghi archive vừa ghi vector store, cần thiết kế cách xử lý trường hợp một đích thành công còn đích kia thất bại; không nên giả định hai thao tác độc lập tạo thành một transaction nguyên tử.

## 8. Kết nối ba bước thành pipeline hoàn chỉnh

Một pipeline đơn giản có thể thực hiện tuần tự: đọc, làm giàu metadata, chia chunk và ghi. Các bước được truyền vào service qua constructor để có thể thay reader, transformer hoặc writer theo nguồn dữ liệu và môi trường.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.writer.DocumentWriter;
import org.springframework.stereotype.Service;

@Service
class IngestionPipeline {

    private final DocumentReader reader;
    private final List<DocumentTransformer> transformers;
    private final DocumentWriter writer;

    IngestionPipeline(
            DocumentReader reader,
            List<DocumentTransformer> transformers,
            DocumentWriter writer) {
        this.reader = reader;
        this.transformers = transformers;
        this.writer = writer;
    }

    void run() {
        List<Document> documents = reader.get();

        for (DocumentTransformer transformer : transformers) {
            documents = transformer.apply(documents);
        }

        if (!documents.isEmpty()) {
            writer.accept(documents);
        }
    }
}
```

Đây là cấu trúc minh họa cho một pipeline có một reader và một writer được chọn sẵn. Trong ứng dụng Spring thực tế, không nên inject một bean `DocumentReader` hoặc `DocumentWriter` duy nhất nếu có nhiều nguồn/đích mà không xác định qualifier. Có thể tạo cấu hình riêng cho từng pipeline, đặt tên bean theo nghiệp vụ hoặc truyền reader/writer vào phương thức chạy.

Thứ tự transformer có ý nghĩa. Thông thường:

1. Làm sạch và chuẩn hóa nội dung.
2. Loại bỏ document rỗng hoặc ngoài phạm vi.
3. Bổ sung metadata nguồn và phiên bản.
4. Chia chunk.
5. Kiểm tra chunk và metadata trước khi ghi.

Không nên chia chunk trước khi loại bỏ header/footer lặp lại nếu các thành phần đó sẽ tạo ra nhiều chunk nhiễu. Cũng không nên loại bỏ metadata nguồn sau khi chunking vì writer cần metadata để lưu và truy xuất.

## 9. Cấu hình pipeline bằng Spring beans

Có thể đăng ký reader, transformer và writer thành bean để Spring quản lý vòng đời và inject dependency. Ví dụ cấu hình một pipeline text đơn giản:

```java
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.reader.TextReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.writer.DocumentWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;

@Configuration
class KnowledgeIngestionConfiguration {

    @Bean
    DocumentReader knowledgeReader() {
        return new TextReader(
                new ClassPathResource("knowledge/guide.md"));
    }

    @Bean
    DocumentTransformer knowledgeSplitter() {
        return TokenTextSplitter.builder()
                .withChunkSize(800)
                .build();
    }

    @Bean
    DocumentWriter knowledgeWriter(VectorStore vectorStore) {
        return vectorStore::add;
    }
}
```

Ví dụ giả định chỉ có một bean cho từng abstraction. Nếu ứng dụng có nhiều reader, splitter hoặc writer, hãy dùng `@Qualifier` để gắn đúng bean vào pipeline. API của `TextReader` và `TokenTextSplitter` cần được xác nhận theo Spring AI release đã chọn.

Trong dự án thật, có thể tách bean `DocumentTransformer` cho từng công đoạn, hoặc gói các transformer vào một orchestrator để thứ tự xử lý được thể hiện rõ. Tránh đăng ký nhiều transformer cùng kiểu rồi dựa vào thứ tự component scan không được bảo đảm.

## 10. Xử lý batch và tài liệu lớn

Hợp đồng `DocumentReader` phổ biến trả về `List<Document>`. Cách này tiện cho file nhỏ và các nguồn có thể tải trọn vẹn vào bộ nhớ. Với kho dữ liệu lớn, việc đọc toàn bộ tài liệu rồi mới transform có thể tiêu tốn nhiều RAM và làm pipeline khó phục hồi khi một bước thất bại.

Với nguồn lớn, nên chia công việc thành batch:

1. Reader lấy một trang hoặc một nhóm bản ghi từ nguồn.
2. Transformer chuẩn hóa và chia chunk trong batch đó.
3. Writer ghi batch vào vector store.
4. Pipeline lưu checkpoint của nguồn hoặc batch đã xử lý.
5. Tiếp tục batch tiếp theo.

Ví dụ orchestration theo trang dữ liệu có thể dùng một reader factory hoặc service nguồn:

```java
for (int page = 0; ; page++) {
    List<Document> batch = sourceReader.readPage(page, 200);
    if (batch.isEmpty()) {
        break;
    }

    List<Document> transformed = normalize.apply(batch);
    List<Document> chunks = splitter.apply(transformed);
    writer.accept(chunks);

    checkpointStore.markCompleted(page);
}
```

`sourceReader`, `normalize`, `splitter`, `writer` và `checkpointStore` là các thành phần minh họa do ứng dụng định nghĩa. Đoạn mã cho thấy cách chia batch và checkpoint; không phải một API phân trang có sẵn của `DocumentReader`.

Batch size cần cân bằng giữa bộ nhớ, throughput, giới hạn request của embedding provider và khả năng retry. Batch quá lớn dễ timeout hoặc chiếm nhiều bộ nhớ; batch quá nhỏ tăng overhead và số lần gọi writer.

## 11. Idempotency, retry và xử lý lỗi

Trong môi trường thực tế, ingest có thể bị gián đoạn bởi lỗi mạng, provider timeout, database unavailable hoặc file nguồn bị hỏng. Pipeline cần được thiết kế để có thể chạy lại mà không tạo dữ liệu trùng hoặc làm mất phiên bản hợp lệ.

Một số nguyên tắc:

- **Định danh ổn định:** tạo ID chunk từ `sourceId`, document version và chunk identity; tránh tạo ID ngẫu nhiên mới cho mỗi lần retry nếu muốn ghi đè cùng bản ghi.
- **Checkpoint:** lưu batch hoặc source đã xử lý tới đâu để tiếp tục từ vị trí phù hợp.
- **Retry có giới hạn:** chỉ retry lỗi tạm thời như timeout hoặc rate limit; dùng backoff và jitter, tránh retry vô hạn.
- **Dead-letter/quarantine:** đưa file lỗi parse hoặc document không hợp lệ vào khu vực cần kiểm tra thay vì dừng toàn bộ batch.
- **Phân loại lỗi:** tách lỗi nguồn, lỗi transform, lỗi embedding provider và lỗi lưu trữ để biết bước nào cần chạy lại.
- **Ghi nhận số liệu:** theo dõi số file đọc được, số document tạo ra, số chunk, số chunk bị bỏ, số vector ghi thành công và số lỗi.

Ghi vector có thể bao gồm gọi embedding provider bên ngoài rồi mới ghi database. Hai thao tác này không nhất thiết nằm trong cùng một transaction. Nếu embedding thành công nhưng ghi database thất bại, lần chạy lại có thể tạo embedding lần nữa. Cần chấp nhận khả năng này, dùng batch phù hợp và idempotency ở tầng lưu trữ.

Khi cập nhật tài liệu, phải xử lý cả chunk cũ. Có thể ghi index generation mới, kiểm tra kết quả rồi chuyển truy vấn sang generation mới; sau đó mới xóa generation cũ. Nếu chỉ thêm chunk mới mà không xóa hoặc vô hiệu hóa chunk cũ, tìm kiếm có thể trả cả nội dung đã lỗi thời.

## 12. Bảo toàn metadata và quyền truy cập

Metadata cần được duy trì từ reader qua mọi transformer tới writer. Khi tạo chunk mới, mỗi chunk cần giữ `sourceId`, `tenantId`, `documentVersion` và thông tin vị trí tương ứng. Nếu transformer tạo `Document` mới mà quên sao chép metadata cũ, các bộ lọc truy vấn có thể không còn hoạt động.

Ví dụ các trường nên được quản lý nhất quán:

| Trường | Mục đích |
|---|---|
| `sourceId` | Nhóm chunk thuộc cùng tài liệu nguồn |
| `sourceUri` | Mở lại tài liệu gốc |
| `documentVersion` | Phân biệt các phiên bản tài liệu |
| `chunkIndex` | Định vị chunk trong tài liệu |
| `tenantId` | Phân tách dữ liệu giữa tenant |
| `visibility` hoặc `accessScope` | Áp dụng chính sách truy cập |
| `contentHash` | Phát hiện nội dung thay đổi |
| `ingestionRunId` | Theo dõi một lần chạy pipeline |

Không dựa riêng vào metadata do client gửi lên để quyết định quyền truy cập. Ứng dụng cần xác thực nguồn và thiết lập tenant/visibility từ ngữ cảnh tin cậy. Trước khi trả kết quả tìm kiếm, phải áp dụng bộ lọc và kiểm tra quyền truy cập phù hợp.

## 13. Theo dõi và vận hành pipeline

Pipeline cần có trạng thái rõ ràng để người vận hành biết một tài liệu đang ở bước nào. Có thể theo dõi các trạng thái như `RECEIVED`, `EXTRACTED`, `TRANSFORMED`, `INDEXED`, `FAILED` và `RETRY_PENDING` ở tầng orchestration của ứng dụng.

Các chỉ số vận hành hữu ích:

- Số lượng nguồn/tài liệu nhận được và xử lý thành công.
- Tỷ lệ file không trích xuất được hoặc tạo document rỗng.
- Số document đầu vào, số chunk đầu ra và phân bố độ dài chunk.
- Thời gian trung bình ở reader, transformer, embedding và writer.
- Tỷ lệ timeout, rate limit, retry và dead-letter.
- Số vector được thêm, cập nhật hoặc xóa.
- Chi phí embedding, dung lượng vector và độ trễ ingest.

Gắn `ingestionRunId` hoặc trace ID vào log để nối các bước của cùng một lần ingest. Tránh ghi toàn bộ nội dung tài liệu vào log nếu tài liệu có thể chứa dữ liệu nhạy cảm; log metadata kỹ thuật và định danh đủ để điều tra thường an toàn hơn.

## 14. Kiểm thử từng bước và kiểm thử tích hợp

Không nên chỉ kiểm tra pipeline bằng cách nhìn thấy một vài vector trong database. Cần xác minh từng giai đoạn và khả năng khôi phục khi lỗi.

**Kiểm thử reader:** với file mẫu, xác nhận số document, text trích xuất, encoding và metadata nguồn. Thêm trường hợp file rỗng, định dạng sai hoặc thiếu quyền đọc.

**Kiểm thử transformer:** xác nhận nội dung được chuẩn hóa đúng, metadata được giữ, document rỗng bị loại và chunk nằm trong giới hạn cấu hình. Kiểm tra các ranh giới heading, bảng, code và ngôn ngữ thực tế.

**Kiểm thử writer:** dùng test double hoặc vector store test để xác nhận danh sách document được gửi đúng một lần, lỗi được truyền lên và retry không tạo bản ghi trùng ngoài ý muốn.

**Kiểm thử end-to-end:** đọc một nguồn mẫu, transform, ghi vào vector store test hoặc PGvector test, sau đó truy vấn bằng câu hỏi tương ứng và xác nhận kết quả có nội dung cùng metadata nguồn mong đợi.

Ví dụ kiểm thử thứ tự transformer bằng test đơn giản:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.writer.DocumentWriter;

List<String> calls = new ArrayList<>();

DocumentReader reader = () -> {
    calls.add("read");
    return List.of(new Document("Nội dung mẫu"));
};

DocumentTransformer first = documents -> {
    calls.add("transform");
    return documents;
};

DocumentWriter writer = documents -> calls.add("write");

List<Document> documents = reader.get();
documents = first.apply(documents);
writer.accept(documents);

assertEquals(List.of("read", "transform", "write"), calls);
```

Đoạn mã minh họa hợp đồng và thứ tự gọi; test thực tế cần dùng framework kiểm thử của dự án và kiểm tra dữ liệu đầu ra, không chỉ kiểm tra chuỗi tên bước.

## 15. Những lỗi thường gặp khi ghép ETL

- **Đọc được file nhưng không kiểm tra nội dung:** reader trả document rỗng hoặc thiếu trang mà pipeline vẫn đánh dấu thành công.
- **Transformer làm mất metadata:** chunk không còn `sourceId`, tenant hoặc vị trí nguồn.
- **Chia đoạn sai thứ tự:** chunking trước khi loại bỏ header/footer hoặc chuẩn hóa khiến index chứa nhiều nội dung nhiễu.
- **Embedding hai lần:** ứng dụng tự gọi `EmbeddingModel` rồi lại ghi vào `VectorStore` vốn tự tạo embedding.
- **Ghi toàn bộ dữ liệu trong một batch:** dễ vượt giới hạn bộ nhớ hoặc request của provider.
- **Không có checkpoint:** một lỗi ở cuối pipeline buộc phải đọc và xử lý lại toàn bộ nguồn.
- **Retry không idempotent:** cùng một tài liệu tạo nhiều bộ chunk trùng nhau sau mỗi lần chạy lại.
- **Không xử lý chunk cũ:** cập nhật tài liệu nhưng không xóa hoặc vô hiệu hóa vector phiên bản trước.
- **Giả định nhiều writer cùng transaction:** archive thành công nhưng vector store thất bại, hoặc ngược lại.
- **Không kiểm tra quyền truy cập:** vector search trả về nội dung đúng ngữ nghĩa nhưng sai tenant hoặc vượt quyền người dùng.

## 16. Quy trình triển khai đề xuất

1. Xác định nguồn dữ liệu, định dạng, tần suất cập nhật và quyền truy cập.
2. Chọn hoặc viết `DocumentReader` để tạo document cùng metadata nguồn.
3. Xây dựng các `DocumentTransformer` theo thứ tự: chuẩn hóa, lọc, làm giàu metadata, chunking và validation.
4. Chọn `DocumentWriter`; với semantic search, adapter thường ghi vào `VectorStore` đã gắn với `EmbeddingModel`.
5. Chạy pipeline trên dữ liệu nhỏ và xác nhận text, metadata, số chunk cùng kết quả truy vấn.
6. Bổ sung batch, checkpoint, retry, idempotency và xử lý tài liệu lỗi.
7. Theo dõi số liệu ingest, chi phí embedding, latency và tỷ lệ lỗi.
8. Thiết kế quy trình cập nhật/xóa tài liệu và tái lập chỉ mục có kiểm soát.

Kết nối `DocumentReader`, `DocumentTransformer` và `DocumentWriter` tạo ra một luồng ETL rõ ràng cho ứng dụng Spring AI. Reader biến nguồn thành `Document`, transformer chuẩn hóa và chia đoạn, còn writer đưa kết quả tới `VectorStore` để tạo embedding và lưu trữ. Khi pipeline giữ được metadata, có batch/checkpoint, xử lý lỗi và idempotency, hệ thống có thể ingest tài liệu ổn định, truy xuất đúng nguồn và cập nhật kho vector một cách có kiểm soát.
