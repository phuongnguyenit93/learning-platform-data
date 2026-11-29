# Nối reader, transformer và VectorStore thành pipeline ETL

Để xây dựng kho tri thức cho ứng dụng Retrieval-Augmented Generation (RAG), cần biến tài liệu nguồn thành các đoạn văn bản có thể tìm kiếm. Trong Spring AI, quy trình này thường được tổ chức thành ba vai trò: **reader** đọc và trích xuất tài liệu, **transformer** chuẩn hóa/chia nhỏ/enrich nội dung, còn **VectorStore** nhận các Document đã xử lý để lập chỉ mục và phục vụ truy xuất.

Có thể xem đây là pipeline ETL (Extract, Transform, Load):

- **Extract:** lấy dữ liệu từ PDF, HTML, văn bản, hệ thống lưu trữ hoặc nguồn khác và chuyển thành `Document`.
- **Transform:** làm sạch, chuẩn hóa, chia chunk, bổ sung metadata và kiểm tra chất lượng.
- **Load:** đưa các chunk vào `VectorStore`; tùy triển khai, vector store phối hợp với `EmbeddingModel` để tạo embedding và lưu vector cùng nội dung, metadata.

Một pipeline tốt cần làm rõ dữ liệu đi qua từng bước, giữ được nguồn gốc của chunk, xử lý được tài liệu cập nhật và có thể chạy lại an toàn khi xảy ra lỗi. Chỉ gọi liên tiếp ba API chưa đủ để tạo một quy trình nạp tri thức có thể vận hành lâu dài.

## Vai trò của ba thành phần

### Reader: trích xuất tài liệu nguồn

Reader chịu trách nhiệm đọc một nguồn dữ liệu và tạo ra danh sách `Document`. Mỗi Document thường chứa văn bản đã trích xuất cùng metadata ban đầu như tên file, trang, URL hoặc thông tin nguồn.

Spring AI cung cấp các reader cho nhiều loại dữ liệu, ví dụ:

- `PagePdfDocumentReader` đọc PDF theo từng trang.
- `ParagraphPdfDocumentReader` đọc PDF theo cấu trúc đoạn.
- `TikaDocumentReader` tận dụng Apache Tika để trích xuất nội dung từ nhiều định dạng tài liệu.
- `TextReader` đọc nội dung văn bản.
- Các reader khác có thể xử lý JSON, Markdown hoặc nguồn dữ liệu chuyên biệt tùy phiên bản và module tích hợp.

Reader không nên quyết định toàn bộ chính sách chunking, phân quyền hay cách xếp hạng truy xuất. Nó tập trung đưa nội dung nguồn vào một cấu trúc thống nhất. Cần chọn reader phù hợp với định dạng và cấu trúc dữ liệu: tài liệu có bảng, nhiều cột, header/footer hoặc OCR có thể cần bước kiểm tra riêng sau khi parse.

### Transformer: biến đổi Document

Transformer nhận một danh sách `Document` và trả về danh sách Document đã được biến đổi. Các tác vụ thường gặp gồm:

- Chuẩn hóa khoảng trắng, encoding và ký tự điều khiển.
- Loại bỏ header/footer lặp lại hoặc nội dung không liên quan.
- Chia văn bản dài thành các chunk phù hợp với giới hạn token.
- Giữ hoặc bổ sung metadata nguồn, số trang, tiêu đề, phiên bản và quyền truy cập.
- Làm giàu metadata bằng từ khóa, tóm tắt hoặc thông tin phân loại nếu pipeline có nhu cầu.
- Loại bỏ nội dung rỗng, trùng lặp hoặc không đạt điều kiện nạp.

`TokenTextSplitter` là một transformer phổ biến để chia nội dung theo kích thước token. Spring AI còn có các transformer khác tùy phiên bản, chẳng hạn transformer bổ sung metadata. Có thể kết hợp nhiều transformer thành các bước rõ ràng để dễ quan sát và kiểm thử.

Transformer cần bảo toàn ý nghĩa của nội dung. Chia chunk không được làm mất phủ định, điều kiện, đơn vị, ngày hiệu lực hoặc quan hệ giữa tiêu đề và nội dung. Khi chia một tài liệu thành nhiều chunk, metadata nhận diện tài liệu gốc phải được sao chép hoặc chuyển đổi có chủ đích sang từng chunk.

### VectorStore: nạp và lưu trữ để truy xuất

`VectorStore` là đích nạp của pipeline. API phổ biến là `add(List<Document>)`, nhận các Document đã chuẩn bị. Với nhiều triển khai Spring AI, vector store phối hợp với embedding model được cấu hình để mã hóa nội dung, sau đó lưu vector, văn bản và metadata vào hệ thống lưu trữ. Cách thực hiện cụ thể phụ thuộc adapter và backend.

VectorStore cung cấp abstraction thống nhất cho ứng dụng, trong khi backend có thể là một vector database hoặc dịch vụ tìm kiếm có hỗ trợ vector. Nó cũng cung cấp các thao tác tìm kiếm tương đồng và xóa dữ liệu theo khả năng của triển khai.

VectorStore không thể tự sửa nội dung đã parse sai, không thể khôi phục metadata đã bị loại bỏ và không tự biết phiên bản tài liệu nào có hiệu lực. Các quyết định đó thuộc pipeline nạp và logic quản lý tri thức.

## Sơ đồ ETL từ nguồn đến vector index

```mermaid
flowchart TD
    S["Nguồn tài liệu"] --> R["Reader"]
    R --> D["Document nguồn"]
    D --> T1["Chuẩn hóa và làm sạch"]
    T1 --> T2["Chia chunk"]
    T2 --> T3["Gắn metadata và ID"]
    T3 --> V["Kiểm tra trước khi nạp"]
    V --> L["VectorStore.add"]
    L --> E["EmbeddingModel"]
    E --> I["Vector index + nội dung + metadata"]
    V -. "Không đạt" .-> X["Ghi nhận lỗi / cách ly"]
```

Sơ đồ thể hiện luồng logic. Ở một số adapter, bước embedding diễn ra bên trong `VectorStore.add`; ở một số kiến trúc, ứng dụng quản lý việc tạo vector riêng. Dù cách triển khai nào, cần bảo đảm vector của tài liệu được tạo bằng đúng không gian embedding mà truy vấn sẽ sử dụng.

## Kết nối reader, transformer và VectorStore trong Spring AI

Các abstraction của Spring AI giúp viết pipeline mà không phụ thuộc chặt vào một định dạng file hoặc vector database. Ví dụ sau minh họa một reader đọc PDF, transformer chia văn bản và vector store nhận kết quả.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.io.FileSystemResource;

public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingestPdf(String filePath) {
        DocumentReader reader =
                new PagePdfDocumentReader(new FileSystemResource(filePath));

        List<Document> sourceDocuments = reader.get();

        DocumentTransformer splitter = new TokenTextSplitter();
        List<Document> chunks = splitter.apply(sourceDocuments);

        vectorStore.add(chunks);
    }
}
```

Đây là ví dụ tối giản để thể hiện cách nối ba vai trò. Cần bổ sung import/configuration, xử lý ngoại lệ, metadata, ID ổn định và kiểm tra kết quả theo nhu cầu ứng dụng. API constructor và tùy chọn của reader/transformer có thể thay đổi theo phiên bản Spring AI; hãy dùng đúng dependency đang được quản lý trong dự án.

Trong ứng dụng Spring Boot, reader và transformer thường được tạo thành bean để cấu hình riêng và dễ thay thế. Với nhiều loại nguồn, có thể định nghĩa các reader theo từng loại tài liệu rồi đưa kết quả về cùng một pipeline xử lý.

Ví dụ cách tách cấu hình:

```java
@Configuration
public class IngestionConfiguration {

    @Bean
    DocumentReader policyPdfReader() {
        return new PagePdfDocumentReader(
                new FileSystemResource("data/security-policy.pdf"));
    }

    @Bean
    DocumentTransformer documentSplitter() {
        return new TokenTextSplitter();
    }
}
```

Khi có nhiều bean cùng kiểu `DocumentReader` hoặc `DocumentTransformer`, cần dùng qualifier hoặc một registry theo loại nguồn để tránh inject nhầm bean. Đường dẫn file trong ví dụ chỉ mang tính minh họa; môi trường triển khai nên lấy nguồn từ cấu hình được quản lý và kiểm soát quyền đọc.

## Thiết kế các bước Transform

Một bước transform thường có thể chia thành các thao tác nhỏ. Việc tách chúng giúp xác định chính xác bước nào làm mất thông tin khi retrieval kém.

### 1. Chuẩn hóa nội dung

Chuẩn hóa có thể gồm loại bỏ khoảng trắng dư, ký tự điều khiển không hợp lệ, chuẩn hóa newline và xử lý encoding. Cần thận trọng với các ký hiệu kỹ thuật, mã nguồn, bảng, số liệu và văn bản đa ngôn ngữ. Không xóa dấu câu hoặc ký hiệu chỉ vì chúng trông không giống văn xuôi; chúng có thể mang ý nghĩa trong công thức, mã lỗi hoặc cú pháp.

Nên giữ hai khái niệm riêng:

- Nội dung nguồn đã trích xuất để có thể đối chiếu khi cần.
- Nội dung chuẩn hóa được dùng cho chunking và embedding.

Nếu cần lưu bản gốc, hãy lưu ở nơi có kiểm soát truy cập và chính sách lưu trữ phù hợp. Không nhất thiết sao chép toàn bộ nội dung nhạy cảm vào log.

### 2. Chia tài liệu thành chunk

Một tài liệu dài thường cần chia thành nhiều Document nhỏ hơn để embedding và truy xuất hiệu quả. Kích thước chunk nên dựa trên cấu trúc tài liệu, giới hạn token của model và loại câu hỏi mà hệ thống cần trả lời.

Các tham số thường cần cân nhắc:

| Tham số | Tác động |
|---|---|
| Kích thước chunk | Chunk lớn có nhiều ngữ cảnh nhưng có thể chứa nhiều chủ đề; chunk nhỏ tập trung hơn nhưng dễ mất liên hệ |
| Overlap | Giữ một phần nội dung giữa hai chunk liền kề để hạn chế mất ngữ cảnh ở ranh giới |
| Ranh giới đoạn | Ưu tiên tách theo tiêu đề, đoạn, câu hoặc cấu trúc tài liệu khi phù hợp |
| Giới hạn token | Phải tương thích với embedding model và ngân sách context ở bước sinh |
| Tiền tố tiêu đề | Có thể giúp chunk giữ được chủ đề khi được truy xuất độc lập |

`TokenTextSplitter` cung cấp cách chia theo token với cấu hình có thể điều chỉnh. Không nên chọn kích thước chỉ dựa trên số ký tự vì số token phụ thuộc tokenizer và ngôn ngữ. Cần đánh giá trên bộ câu hỏi thực tế: chunk có giữ đủ bằng chứng, có bị trùng lặp quá nhiều và có làm tăng chi phí không.

### 3. Bảo toàn và làm giàu metadata

Mỗi chunk cần giữ đường dẫn về tài liệu nguồn. Ví dụ metadata có thể gồm:

| Trường | Mục đích |
|---|---|
| `sourceId` | Định danh tài liệu nguồn |
| `sourceName` | Tên file hoặc tên tài liệu để hiển thị citation |
| `page` | Trang hoặc vị trí trong nguồn |
| `section` | Tiêu đề hoặc mã mục |
| `version` | Phiên bản nội dung |
| `effectiveFrom` | Thời điểm bắt đầu hiệu lực |
| `tenantId` | Phạm vi dữ liệu của tenant |
| `classification` | Nhãn phân loại dữ liệu |
| `chunkIndex` | Thứ tự chunk trong tài liệu |

Metadata phải được lấy từ nguồn đáng tin cậy hoặc tính toán trong pipeline. Không lấy `tenantId`, quyền truy cập hoặc phân loại bảo mật từ nội dung do người dùng tự nhập mà không xác thực. Nếu dùng metadata filter để giới hạn retrieval, thiếu hoặc gán sai metadata có thể dẫn đến rò rỉ dữ liệu.

### 4. Tạo ID ổn định cho chunk

Mỗi chunk nên có ID riêng. Một chiến lược thường dùng là kết hợp ID nguồn, phiên bản và số thứ tự chunk hoặc hash nội dung. ID cần ổn định trong một phiên bản pipeline để lần nạp lại có thể nhận diện cùng bản ghi.

Ví dụ:

```java
String chunkId = sourceId + "-" + version + "-" + chunkIndex;
```

Nếu thuật toán chunking thay đổi, chunkIndex có thể trỏ tới nội dung khác. Khi đó, cần tăng phiên bản pipeline hoặc đưa hash nội dung/cấu hình chunking vào chiến lược ID. Đừng tái sử dụng ID cũ cho nội dung mới nếu backend coi thao tác add là upsert, vì có thể ghi đè không đúng hoặc để sót chunk cũ.

## Kiểm tra trước khi Load

Trước khi gọi `VectorStore.add`, pipeline nên xác nhận các điều kiện tối thiểu:

- Document có nội dung không rỗng và không chỉ chứa header/footer.
- Chunk không vượt giới hạn token đã chọn.
- Metadata nguồn, phiên bản và phạm vi quyền đã có đủ.
- ID chunk duy nhất trong batch và phù hợp với chiến lược đồng bộ.
- Nội dung không bị cắt mất điều kiện hoặc cấu trúc cần thiết.
- Chunk không trùng lặp ngoài chủ đích.
- Model embedding và cấu hình index tương thích.

Các chunk không đạt điều kiện nên được ghi nhận vào vùng cách ly hoặc danh sách lỗi để xử lý lại. Không âm thầm bỏ qua vì như vậy số lượng tài liệu được nạp sẽ không khớp với kỳ vọng và khó điều tra sự cố thiếu tri thức.

## Load theo batch và xử lý dữ liệu lớn

Đọc toàn bộ tài liệu và đưa tất cả chunk vào một lần có thể phù hợp với tập dữ liệu nhỏ. Với kho lớn, nên xử lý theo batch để giới hạn bộ nhớ, kiểm soát tốc độ gọi embedding và giảm tác động khi một batch thất bại.

Một vòng lặp minh họa:

```java
int batchSize = 100;

for (int start = 0; start < chunks.size(); start += batchSize) {
    int end = Math.min(start + batchSize, chunks.size());
    List<Document> batch = chunks.subList(start, end);

    vectorStore.add(batch);
}
```

Con số 100 chỉ là ví dụ, không phải cấu hình mặc định phù hợp cho mọi hệ thống. Batch size nên được chọn theo giới hạn API của provider, kích thước token, thông lượng vector database, bộ nhớ và cơ chế retry. Có thể cần chia nhỏ hơn khi gặp request quá lớn hoặc giới hạn payload.

Với nguồn rất lớn hoặc nhiều nguồn cập nhật liên tục, có thể tổ chức pipeline bất đồng bộ hoặc dùng Spring Batch để quản lý job, checkpoint, retry và trạng thái từng bước. Việc lựa chọn công cụ orchestration phụ thuộc yêu cầu vận hành; abstraction Reader/Transformer/VectorStore vẫn giữ vai trò xử lý dữ liệu bên trong từng bước.

## Idempotency, cập nhật và xóa index

Pipeline nạp thường phải chạy lại sau lỗi, sau khi tài liệu thay đổi hoặc khi thay embedding model. Nếu chạy lại tạo ra bản ghi trùng hoặc giữ chunk cũ, kho tri thức sẽ dần sai lệch.

Một pipeline có tính idempotent cần xác định cùng một đầu vào và cùng phiên bản xử lý sẽ tạo ra cùng tập ID chunk và cùng metadata. Khi chạy lại, hệ thống có thể upsert hoặc thay thế dữ liệu theo hợp đồng của vector store.

Quy trình cập nhật tài liệu nên:

1. Xác định ID nguồn và phiên bản mới.
2. Tạo chunk mới với ID và metadata rõ ràng.
3. Nạp chunk mới vào index đích hoặc index phiên bản mới.
4. Kiểm tra số lượng, metadata và khả năng truy xuất.
5. Xóa hoặc vô hiệu hóa các chunk cũ theo chiến lược đã chọn.
6. Ghi nhận phiên bản index hiện hành và thời điểm hoàn tất.

Không nên chỉ thêm chunk mới rồi giữ vô thời hạn tất cả chunk cũ. Nếu hai phiên bản tài liệu mâu thuẫn cùng xuất hiện trong kết quả retrieval, mô hình có thể kết hợp chúng thành câu trả lời sai. Cần có chính sách giữ lịch sử, ngày hiệu lực và quy tắc chọn phiên bản có thẩm quyền.

Việc xóa dữ liệu cần chú ý đến yêu cầu bảo vệ dữ liệu và thời hạn lưu. Nếu một tài liệu bị thu hồi hoặc người dùng yêu cầu xóa theo chính sách, pipeline phải có cách tìm mọi chunk liên quan bằng `sourceId` hoặc metadata đáng tin cậy và xác nhận chúng đã được xóa khỏi các index liên quan.

## Xử lý lỗi và khả năng chạy lại

Một lỗi trong pipeline có thể xảy ra ở reader, transformer, embedding provider hoặc vector database. Cần phân biệt lỗi toàn job với lỗi của một tài liệu hoặc một batch.

| Vị trí lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Reader | File hỏng, định dạng không hỗ trợ, lỗi OCR | Đánh dấu tài liệu lỗi, lưu mã lỗi và đưa vào hàng chờ xử lý |
| Transform | Nội dung rỗng, chunk vượt giới hạn, metadata thiếu | Không nạp chunk lỗi; ghi rõ quy tắc kiểm tra thất bại |
| Embedding | Timeout, rate limit, model unavailable | Retry có giới hạn, backoff và theo dõi số lần thử |
| VectorStore | Kết nối lỗi, batch bị từ chối, schema không khớp | Retry nếu lỗi tạm thời; cách ly batch nếu lỗi dữ liệu/cấu hình |
| Đồng bộ | Một phần batch đã ghi nhưng job báo lỗi | Dùng ID ổn định, checkpoint và cơ chế đối soát trước khi chạy lại |

Retry chỉ phù hợp với lỗi có khả năng tạm thời như timeout hoặc rate limit. Không retry vô hạn với lỗi định dạng, sai dimension hoặc metadata không hợp lệ. Khi một batch có thể đã ghi thành công một phần, cần xác định hành vi của backend và đối soát bằng ID trước khi gửi lại.

Mỗi lần nạp nên có `ingestionJobId`, ID nguồn, phiên bản nguồn, phiên bản pipeline và trạng thái từng chặng. Điều này giúp trả lời: tài liệu nào đã được đọc, bao nhiêu chunk đã tạo, batch nào đã ghi, batch nào cần chạy lại và index nào đang chứa phiên bản nào.

## Quan sát, bảo mật và chi phí

Một pipeline có thể hoạt động mà chất lượng vẫn kém. Cần theo dõi cả số liệu vận hành và chất lượng dữ liệu:

- Số tài liệu đọc thành công/thất bại.
- Số Document trước và sau transform; số chunk trung bình trên mỗi tài liệu.
- Tỷ lệ chunk rỗng, trùng lặp hoặc bị loại.
- Thời gian parse, transform, embedding và load.
- Số batch, số lần retry, lỗi provider và số bản ghi đã ghi.
- Phiên bản reader, transformer, embedding model và index.
- Chi phí embedding, tốc độ nạp và dung lượng vector store.

Không nên ghi log toàn bộ văn bản nguồn hoặc prompt nếu chúng có thể chứa dữ liệu cá nhân, bí mật hoặc nội dung nội bộ. Ưu tiên log ID, số lượng, thời gian, trạng thái và metadata đã được phép quan sát. Giới hạn quyền truy cập log, đặt thời hạn lưu và che dữ liệu nhạy cảm.

Đối với dữ liệu nhiều tenant, cần gắn metadata phân quyền từ nguồn đáng tin cậy và kiểm tra filter trước khi nạp. Không đợi đến lúc truy vấn mới cố suy ra quyền từ nội dung. Tài liệu đã bị đưa nhầm vào index chung có thể bị lộ nếu một truy vấn khác lấy được chunk đó.

Để kiểm soát chi phí, có thể loại bỏ tài liệu trùng, cache kết quả parse, chỉ tái embedding khi nội dung hoặc cấu hình embedding thay đổi, chọn batch phù hợp và tránh tạo chunk quá nhỏ. Tuy nhiên, tối ưu phải được kiểm chứng bằng bộ câu hỏi đánh giá: giảm số chunk hoặc bỏ metadata có thể làm mất bằng chứng và giảm chất lượng citation.

## Kiểm thử pipeline ETL

Nên kiểm tra từng chặng độc lập và một số luồng tích hợp tiêu biểu:

1. **Reader:** với tài liệu mẫu, xác nhận nội dung trích xuất và metadata nguồn.
2. **Transformer:** xác nhận chunking, overlap, ID và metadata được giữ đúng.
3. **Validation:** xác nhận Document lỗi bị cách ly và có lý do cụ thể.
4. **Load:** xác nhận vector store nhận đúng số chunk và có thể truy xuất lại.
5. **Idempotency:** chạy lại cùng một nguồn và kiểm tra không phát sinh bản ghi trùng ngoài chủ đích.
6. **Update/delete:** thay đổi hoặc thu hồi tài liệu và xác nhận index phản ánh đúng phiên bản.
7. **Security:** xác nhận metadata filter không trả về chunk ngoài tenant hoặc ACL.

Một kiểm thử tích hợp có thể dùng vector store giả lập để xác nhận pipeline gọi `add` với đúng tập Document; một kiểm thử khác dùng vector store thật trong môi trường thử nghiệm để đánh giá embedding và truy xuất. Kiểm tra số lượng chunk không đủ để chứng minh nội dung đã được nạp đúng: cần đối chiếu một số chunk đại diện và truy vấn thử bằng câu hỏi có đáp án biết trước.

## Ví dụ luồng vận hành hoàn chỉnh

Giả sử ứng dụng cần nạp một bộ chính sách nội bộ. Một job có thể thực hiện:

```mermaid
flowchart TD
    A["Nhận tài liệu và tạo ingestionJobId"] --> B["Kiểm tra nguồn và quyền đọc"]
    B --> C["Reader trích xuất Document"]
    C --> D["Chuẩn hóa và chia chunk"]
    D --> E["Gắn sourceId, version, page, tenantId"]
    E --> F["Validate nội dung, ID và metadata"]
    F --> G{"Đạt điều kiện?"}
    G -- "Không" --> H["Cách ly và ghi lý do"]
    G -- "Có" --> I["Load theo batch vào VectorStore"]
    I --> J["Đối soát số lượng và truy vấn mẫu"]
    J --> K["Đánh dấu phiên bản index sẵn sàng"]
```

Job chỉ nên đánh dấu phiên bản dữ liệu sẵn sàng sau khi các batch cần thiết đã được ghi và kiểm tra. Nếu hệ thống dùng index mới để thay index cũ, có thể nạp và đánh giá xong trước rồi mới chuyển hướng truy vấn. Cách này giảm nguy cơ người dùng truy vấn một index đang được cập nhật dở.

## Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Đưa thẳng kết quả reader vào vector store mà không kiểm tra | Nội dung rỗng, parse sai hoặc header/footer bị lập chỉ mục | Có bước transform và validation |
| Chia chunk trước khi chuẩn hóa | Chunk chứa rác hoặc bị tách sai cấu trúc | Xác định thứ tự transform phù hợp với loại tài liệu |
| Không giữ metadata nguồn | Không thể dẫn nguồn hoặc xóa theo tài liệu gốc | Truyền metadata tới mọi chunk |
| Tạo ID ngẫu nhiên mỗi lần nạp | Khó chạy lại và dễ phát sinh trùng | Dùng ID ổn định theo nguồn/phiên bản/chunk |
| Nạp mọi dữ liệu trong một batch lớn | Tốn bộ nhớ, dễ vượt giới hạn và khó retry | Chia batch và checkpoint |
| Retry cả lỗi dữ liệu | Tạo vòng lặp lỗi và tốn chi phí | Phân loại lỗi tạm thời và lỗi cố định |
| Chỉ thêm phiên bản mới, không xử lý chunk cũ | Retrieval trả về nội dung lỗi thời | Có chiến lược cập nhật, xóa và versioning |
| Gắn tenant từ request không xác thực | Có thể tạo metadata phân quyền sai | Lấy quyền từ danh tính và nguồn tin cậy phía máy chủ |
| Đánh dấu job hoàn tất ngay sau khi gọi add | Không phát hiện ghi một phần hoặc lỗi backend | Đối soát, truy vấn mẫu và ghi trạng thái hoàn tất sau kiểm tra |

## Checklist thiết kế pipeline ETL

Trước khi đưa pipeline nạp tài liệu vào vận hành, hãy xác nhận:

- Reader phù hợp với định dạng và cấu trúc nguồn.
- Nội dung sau parse có thể đối chiếu với tài liệu gốc.
- Transformer chuẩn hóa và chia chunk theo giới hạn thực tế.
- Mỗi chunk giữ metadata nguồn, phiên bản và quyền truy cập.
- ID chunk ổn định, duy nhất và hỗ trợ cập nhật/xóa.
- Có validation và vùng cách ly cho dữ liệu không đạt.
- Batch size, retry, checkpoint và đối soát phù hợp với backend.
- Embedding model và index dùng cùng hợp đồng không gian biểu diễn.
- Có theo dõi số lượng, thời gian, lỗi, chi phí và chất lượng truy xuất.
- Có quy trình cập nhật, xóa, chạy lại và rollback.

Nối reader, transformer và `VectorStore` thành ETL giúp việc nạp tri thức trở thành một quy trình có thể kiểm soát. Reader đưa nguồn về `Document`, transformer tạo các chunk có ý nghĩa và giữ metadata, còn vector store lập chỉ mục để truy xuất. Khi bổ sung ID ổn định, validation, batch, quan sát và quản lý vòng đời, pipeline có thể chạy lại an toàn, hỗ trợ dẫn nguồn và cung cấp dữ liệu đáng tin cậy cho các bước RAG tiếp theo.
