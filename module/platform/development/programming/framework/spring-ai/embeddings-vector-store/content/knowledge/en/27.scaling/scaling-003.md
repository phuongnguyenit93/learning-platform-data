# Tự triển khai DocumentTransformer hoặc BatchingStrategy cho dữ liệu đặc thù

Trong pipeline ingestion của Spring AI, dữ liệu thường cần được chuẩn hóa trước khi tạo embedding và lưu vào VectorStore. Một số nguồn có cấu trúc riêng, nhiều trường metadata, nội dung không đồng nhất hoặc chứa thông tin không nên đưa vào embedding. Một số embedding provider lại giới hạn đồng thời số Document, tổng token và kích thước payload cho mỗi request. Hai điểm mở rộng phù hợp cho các tình huống này là `DocumentTransformer` và `BatchingStrategy`.

`DocumentTransformer` thay đổi danh sách `Document` trong giai đoạn transform của ETL: chuẩn hóa văn bản, xây dựng embedding text theo nghiệp vụ, thêm metadata, loại bỏ bản ghi không hợp lệ hoặc tách một Document thành nhiều Document nhỏ hơn. `BatchingStrategy` quyết định cách gom các Document thành những request embedding nhỏ hơn để tuân thủ giới hạn của provider hoặc tối ưu payload.

Bài viết trình bày cách chọn đúng extension point, thiết kế transformer cho dữ liệu đặc thù, triển khai batching theo token/số lượng/kích thước byte, đăng ký với Spring Boot hoặc VectorStore builder, kiểm tra thứ tự kết quả, xử lý dữ liệu quá lớn và vận hành pipeline có thể retry. Ví dụ dùng API Spring AI 2.1.0; hãy kiểm tra BOM và tài liệu của đúng phiên bản trong dự án trước khi áp dụng.

## 1. Vị trí của hai extension point trong ETL

Spring AI mô hình hóa ingestion theo ba thành phần:

- `DocumentReader`: đọc nguồn và tạo `List<Document>`.
- `DocumentTransformer`: biến đổi danh sách Document trước khi ghi.
- `DocumentWriter`: ghi danh sách Document vào đích, thường là VectorStore.

Luồng tổng quát:

~~~text
Nguồn dữ liệu đặc thù
        |
        v
   DocumentReader
        |
        v
 List<Document> thô
        |
        v
 DocumentTransformer
        |
        +--> chuẩn hóa nội dung
        +--> lọc / kiểm tra dữ liệu
        +--> bổ sung metadata
        +--> chia thành child documents
        |
        v
 List<Document> sẵn sàng embedding
        |
        v
     VectorStore
        |
        v
 EmbeddingModel + BatchingStrategy
        |
        +--> batch 1
        +--> batch 2
        +--> batch 3
        |
        v
 Vector database
~~~

Hai extension point nằm ở hai giai đoạn khác nhau:

| Extension point | Quyết định | Ví dụ |
|---|---|---|
| DocumentTransformer | Document nào được ghi và nội dung nào sẽ được embed | Chuẩn hóa ticket, loại PII, tạo chunk theo cấu trúc log |
| BatchingStrategy | Các Document được gom vào request embedding như thế nào | Giới hạn 32 item, 6.000 token và 512 KB mỗi request |

Transformer có thể thay đổi số lượng Document và nội dung của chúng. BatchingStrategy phải giữ nguyên từng Document và thứ tự tương đối của chúng; nó chỉ phân chia danh sách thành các nhóm.

## 2. Hợp đồng API trong Spring AI 2.1.0

### 2.1. DocumentTransformer

`DocumentTransformer` nằm trong package `org.springframework.ai.document` và mở rộng `Function<List<Document>, List<Document>>`.

Hợp đồng rút gọn:

~~~java
public interface DocumentTransformer
        extends Function<List<Document>, List<Document>> {

    default List<Document> transform(List<Document> documents) {
        return apply(documents);
    }
}
~~~

Một implementation thường ghi đè `apply()`. Phương thức `transform()` là tên gọi theo ngôn ngữ ETL, còn `apply()` đến từ `Function`.

Transformer có thể:

- Trả lại cùng số Document nhưng nội dung/metadata đã thay đổi.
- Loại Document không hợp lệ theo policy.
- Tạo nhiều child Document từ một parent Document.
- Kết hợp nhiều Document nếu nghiệp vụ cho phép.
- Giữ nguyên Document nếu loại nội dung không thuộc phạm vi xử lý.

Khi transformer tạo Document mới, cần quản lý ID, metadata, source reference và version có chủ đích. Không tạo ID ngẫu nhiên mỗi lần chạy nếu pipeline cần retry idempotent.

### 2.2. BatchingStrategy

`BatchingStrategy` nằm trong package `org.springframework.ai.embedding` và có một phương thức:

~~~java
public interface BatchingStrategy {

    List<List<Document>> batch(List<Document> documents);
}
~~~

Một danh sách đầu vào được chia thành danh sách các batch. Contract của Spring AI yêu cầu **giữ nguyên thứ tự Document** vì embedding trả về được ánh xạ với Document theo vị trí trong danh sách.

Ví dụ đầu vào:

~~~text
[A, B, C, D, E, F]
~~~

Một cách chia hợp lệ:

~~~text
Batch 1: [A, B]
Batch 2: [C, D, E]
Batch 3: [F]
~~~

Một cách chia không hợp lệ nếu thứ tự đầu vào cần được giữ:

~~~text
Batch 1: [A, C]
Batch 2: [B, D]
Batch 3: [E, F]
~~~

Việc gom các Document theo thứ tự khác có thể làm vector được ghép với sai Document, dẫn đến nội dung và embedding không còn tương ứng. Nếu cần phân loại theo model, tenant hoặc vùng dữ liệu, hãy phân tách pipeline trước khi gọi embedding hoặc bảo đảm strategy vẫn giữ thứ tự trong danh sách mà nó nhận.

## 3. Khi nào cần tự triển khai?

Không nên tạo custom extension chỉ vì muốn thay một vài con số đã có sẵn trong Spring AI. Hãy bắt đầu từ implementation mặc định và chỉ mở rộng khi có yêu cầu mà cấu hình sẵn không đáp ứng.

### 3.1. Nên dùng DocumentTransformer khi

- Nguồn dữ liệu có schema riêng, cần map thành văn bản có ngữ nghĩa.
- Nội dung chứa boilerplate, header/footer hoặc trường kỹ thuật không hữu ích cho semantic search.
- Cần chuẩn hóa Unicode, đơn vị đo, timestamp hoặc thuật ngữ.
- Cần redaction dữ liệu nhạy cảm trước khi gửi sang embedding provider.
- Cần thêm metadata chuẩn hóa như sourceType, product, locale, documentVersion.
- Một record cần tách thành nhiều Document theo event, section hoặc entity.
- Cần tạo nội dung embedding khác với nội dung hiển thị/citation.
- Cần loại record không đủ dữ liệu hoặc đưa record lỗi vào quy trình quarantine.

### 3.2. Nên dùng BatchingStrategy khi

- Provider giới hạn số input item trong một request.
- Provider giới hạn tổng token của một request.
- Provider giới hạn kích thước payload theo byte.
- Dữ liệu có độ dài rất khác nhau và cần tránh một batch quá lớn.
- Một endpoint có quota theo request hoặc chi phí vận hành khác nhau theo payload.
- Cần giữ các request trong ngưỡng phù hợp với network gateway hoặc proxy.
- Token estimator mặc định không phù hợp với cách nội dung được format trong ứng dụng.

### 3.3. Không dùng sai extension point

| Nhu cầu | Nơi xử lý phù hợp |
|---|---|
| Chia PDF thành đoạn theo token/heading | DocumentTransformer |
| Thêm metadata category hoặc tenant | DocumentTransformer |
| Redact email/secret trước embedding | DocumentTransformer hoặc bước security preprocessing |
| Giới hạn tối đa 50 Document/request embedding | BatchingStrategy |
| Giới hạn tổng token/request | BatchingStrategy |
| Giới hạn byte payload/request | BatchingStrategy |
| Retry HTTP 429 và exponential backoff | Retry/resilience layer của provider/client |
| Giới hạn số request đồng thời | Job scheduler, executor hoặc rate limiter |
| Giới hạn số row trong một transaction database | VectorStore/database write configuration |
| Chọn model hoặc endpoint khác theo tenant | Router/pipeline/model selection trước EmbeddingModel |

BatchingStrategy chỉ chia danh sách cho embedding path. Nó không tự điều phối retry, rate limit, concurrency hoặc batch insert của database. DocumentTransformer cũng không nên trở thành nơi quản lý mọi chính sách vận hành của pipeline.

## 4. Thiết kế transformer cho dữ liệu đặc thù

Một transformer tốt cần có hợp đồng dữ liệu rõ ràng trước khi viết code.

### 4.1. Xác định nội dung sẽ được embed

Không nên ghép toàn bộ metadata vào text. Hãy chọn các trường có ý nghĩa với truy vấn.

Ví dụ một ticket hỗ trợ có dữ liệu:

~~~json
{
  "ticketId": "T-1042",
  "customerId": "C-889",
  "product": "vector-search",
  "category": "latency",
  "locale": "vi",
  "priority": "high",
  "traceId": "8f12...",
  "description": "Truy vấn tăng độ trễ sau khi tăng số lượng chunk."
}
~~~

Embedding text có thể là:

~~~text
Sản phẩm: vector-search
Danh mục: latency
Ngôn ngữ: vi
Mức ưu tiên: high
Mô tả:
Truy vấn tăng độ trễ sau khi tăng số lượng chunk.
~~~

Các trường `ticketId`, `customerId` và `traceId` thường nên ở metadata hoặc hệ thống quản trị. Chúng không giúp semantic matching và có thể làm embedding nhiễu. ID truy vết có thể có cardinality rất cao; không đưa chúng vào embedding text chỉ để tiện debug.

### 4.2. Tách embedding text khỏi metadata

Một số trường dùng để tìm kiếm theo ngữ nghĩa; một số trường dùng để lọc chính xác.

| Loại trường | Ví dụ | Cách lưu |
|---|---|---|
| Nội dung ngữ nghĩa | Description, symptom, resolution | Embedding text |
| Phân loại | Product, category, locale | Metadata filter; có thể đưa vào text nếu cần ngữ nghĩa |
| Định danh | Ticket ID, source ID | Metadata |
| Truy vết | Trace ID, request ID | Metadata/log riêng |
| Thông tin nhạy cảm | Email, phone, access token | Redact hoặc loại trước khi embed |
| Phiên bản | Source version, transformer version | Metadata |

Không dùng metadata thay cho authorization. Filter theo tenant hoặc ACL phải được xây dựng từ security context đáng tin cậy và kiểm tra ở tầng truy cập dữ liệu.

### 4.3. Chuẩn hóa có tính xác định

Với cùng một Document và cùng một transformer version, kết quả nên giống nhau. Các bước thường dùng:

1. Chuẩn hóa Unicode về NFC nếu nguồn có thể dùng nhiều dạng mã hóa.
2. Chuẩn hóa newline và khoảng trắng.
3. Loại boilerplate đã được xác định.
4. Chuẩn hóa alias hoặc thuật ngữ theo dictionary có version.
5. Chuẩn hóa đơn vị theo quy ước nghiệp vụ.
6. Redact trường nhạy cảm theo policy.
7. Tạo nội dung theo template ổn định.
8. Thêm metadata version của transformer.

Không tùy tiện viết thường toàn bộ nội dung, bỏ dấu tiếng Việt hoặc xóa dấu câu. Các thao tác này có thể làm mất ý nghĩa, mã định danh hoặc cú pháp kỹ thuật.

### 4.4. Giữ lại nguồn gốc

Transformer có thể thay đổi nội dung dùng để embedding. Nếu ứng dụng cần hiển thị nội dung gốc hoặc tạo citation chính xác, hãy giữ source reference, source version và offsets trong metadata hoặc kho nội dung riêng.

Một chiến lược an toàn là:

- VectorStore lưu embedding text đã chuẩn hóa và metadata.
- Source repository lưu nội dung gốc bất biến theo version.
- Metadata giữ sourceId, sourceVersion và transformerVersion.
- Khi hiển thị kết quả, ứng dụng fetch source theo ID/version và kiểm tra quyền.

Nếu chỉ ghi đè text gốc bằng text đã redaction/normalization mà không lưu source, ứng dụng có thể mất khả năng tái dựng nội dung ban đầu.

## 5. Ví dụ DocumentTransformer: chuẩn hóa ticket hỗ trợ

Ví dụ dưới đây chuyển một ticket thành embedding text có cấu trúc. Transformer giữ ID và metadata ban đầu, thêm version của quy tắc chuyển đổi, và dùng một redactor được inject để xử lý thông tin nhạy cảm.

Interface redaction:

~~~java
public interface SensitiveTextRedactor {

    String redact(String text);
}
~~~

Transformer:

~~~java
import java.text.Normalizer;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.stereotype.Component;

@Component
public class SupportTicketTransformer implements DocumentTransformer {

    private static final String TRANSFORMER_VERSION = "support-ticket-v2";

    private final SensitiveTextRedactor redactor;

    public SupportTicketTransformer(SensitiveTextRedactor redactor) {
        this.redactor = redactor;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        Objects.requireNonNull(documents, "documents must not be null");

        return documents.stream()
            .map(this::transformOne)
            .collect(Collectors.toList());
    }

    private Document transformOne(Document source) {
        if (!source.isText()) {
            throw new IllegalArgumentException(
                "SupportTicketTransformer only accepts text documents: "
                    + source.getId()
            );
        }

        String originalText = source.getText();
        if (originalText == null || originalText.isBlank()) {
            throw new IllegalArgumentException(
                "Ticket document has empty text: " + source.getId()
            );
        }

        String normalized = normalize(originalText);
        String safeDescription = redactor.redact(normalized);

        String product = metadataString(source, "product");
        String category = metadataString(source, "category");
        String locale = metadataString(source, "locale");
        String priority = metadataString(source, "priority");

        StringBuilder embeddingText = new StringBuilder();

        appendField(embeddingText, "Sản phẩm", product);
        appendField(embeddingText, "Danh mục", category);
        appendField(embeddingText, "Ngôn ngữ", locale);
        appendField(embeddingText, "Mức ưu tiên", priority);

        embeddingText.append("Mô tả sự cố:\n")
            .append(safeDescription.strip());

        return source.mutate()
            .text(embeddingText.toString())
            .metadata("transformerVersion", TRANSFORMER_VERSION)
            .build();
    }

    private String normalize(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFC)
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .replaceAll("[\\t ]+", " ")
            .strip();
    }

    private String metadataString(Document document, String key) {
        Object value = document.getMetadata().get(key);
        return value instanceof String text ? text.strip() : null;
    }

    private void appendField(
            StringBuilder target,
            String label,
            String value) {

        if (value != null && !value.isBlank()) {
            target.append(label)
                .append(": ")
                .append(value)
                .append('\n');
        }
    }
}
~~~

Điểm đáng chú ý:

- `DocumentTransformer` xử lý cả danh sách Document, không chỉ một record.
- `Document.mutate()` tạo builder từ Document hiện tại, giúp giữ ID, metadata, score và content formatter khi chỉ thay text.
- Transformer chỉ đưa các metadata field đã allowlist vào embedding text.
- `SensitiveTextRedactor` là dependency riêng để policy redaction có thể được kiểm thử và thay đổi.
- `transformerVersion` giúp truy vết dữ liệu đã được tạo bằng quy tắc nào.
- Ví dụ fail-fast khi gặp Document không phải text hoặc nội dung rỗng. Pipeline thực tế có thể validate và đưa record lỗi vào quarantine trước transformer để một record xấu không làm dừng toàn bộ batch.

Không đưa customer ID, email, phone, token hoặc trace ID vào text embedding. Nếu các giá trị này cần filter hoặc audit, giữ chúng trong metadata/kho quản trị theo chính sách dữ liệu.

## 6. Kết hợp transformer với ETL pipeline

Spring AI cho phép nối reader, transformer và writer:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SupportTicketIngestionService {

    private final DocumentReader ticketReader;
    private final DocumentTransformer ticketTransformer;
    private final VectorStore vectorStore;

    public SupportTicketIngestionService(
            DocumentReader ticketReader,
            SupportTicketTransformer ticketTransformer,
            VectorStore vectorStore) {
        this.ticketReader = ticketReader;
        this.ticketTransformer = ticketTransformer;
        this.vectorStore = vectorStore;
    }

    public void ingest() {
        List<Document> sourceDocuments = ticketReader.read();

        List<Document> embeddingDocuments =
            ticketTransformer.transform(sourceDocuments);

        if (!embeddingDocuments.isEmpty()) {
            vectorStore.write(embeddingDocuments);
        }
    }
}
~~~

Trong ví dụ này, `DocumentReader` và `DocumentTransformer` được inject theo interface. Nếu ứng dụng có nhiều bean cùng loại, dùng `@Qualifier` hoặc inject bean theo tên để chọn đúng pipeline.

Có thể tách các transformer thành nhiều bước:

~~~text
Reader
  |
  v
Schema validation
  |
  v
PII redaction
  |
  v
Domain normalization
  |
  v
Chunking / splitting
  |
  v
Metadata enrichment
  |
  v
VectorStore
~~~

Mỗi bước nên có một trách nhiệm dễ kiểm tra. Khi pipeline có nhiều bước, có thể tạo một `CompositeDocumentTransformer` do ứng dụng định nghĩa để gọi tuần tự từng transformer. Không nhầm composite này với một class có sẵn trong Spring AI.

## 7. Transformer có thể tạo nhiều Document

Một trường hợp phổ biến là một record chứa nhiều sự kiện. Thay vì embedding toàn bộ payload như một khối, transformer có thể tạo một Document cho từng event.

Ví dụ:

~~~text
Một thiết bị gửi 3 sự kiện:
  - nhiệt độ vượt ngưỡng
  - kết nối bị gián đoạn
  - thiết bị tự khởi động lại

Transformer tạo:
  - device-17-event-001
  - device-17-event-002
  - device-17-event-003
~~~

Khi tách một Document thành nhiều Document:

- ID của child phải ổn định theo source ID, version và event index.
- Metadata cần giữ parent ID và source version.
- Không dùng cùng ID cho nhiều child.
- Mỗi child phải đủ ngữ cảnh để có thể hiểu độc lập.
- Nếu child quá ngắn, ghép thêm loại thiết bị, loại sự kiện hoặc tên field có ý nghĩa.
- Ghi nhận số child được tạo để đối chiếu với số vector thực tế.

Một transformer có thể trả về nhiều Document cho một đầu vào, nhưng phải bảo đảm ID và metadata không làm lẫn nguồn. Nếu tài liệu dài cần chunking, có thể dùng `TokenTextSplitter` hoặc custom splitter trước/sau transformer tùy thứ tự nghiệp vụ.

## 8. Khi nào nên dùng TokenTextSplitter trước custom transformer?

`TokenTextSplitter` đã là một `DocumentTransformer` có sẵn. Nó chia văn bản theo token và cho phép cấu hình chunk size, overlap, punctuation, min chunk length và max chunks.

Ví dụ:

~~~java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withChunkOverlap(100)
    .withMinChunkSizeChars(350)
    .withMaxNumChunks(5000)
    .build();

List<Document> chunks = splitter.apply(documents);
~~~

Chọn thứ tự theo nội dung:

- Chuẩn hóa trước rồi split nếu cần loại boilerplate hoặc chuẩn hóa newline.
- Split trước rồi enrich nếu metadata enrichment áp dụng riêng cho từng chunk.
- Redact trước khi split nếu thông tin nhạy cảm có thể bị sao chép vào nhiều chunk.
- Với dữ liệu có cấu trúc, split theo record/section trước rồi dùng TokenTextSplitter như lớp giới hạn token cuối cùng.

Overlap làm tăng số token được embed vì nội dung ở ranh giới xuất hiện trong nhiều chunk. Cần đo lợi ích retrieval so với chi phí embedding và storage.

## 9. Batching mặc định của Spring AI

Spring AI cung cấp `BatchingStrategy` để chia danh sách Document thành các request embedding nhỏ hơn. Implementation mặc định là `TokenCountBatchingStrategy`.

Đặc điểm của strategy mặc định:

- Ước lượng token count cho nội dung Document.
- Gom Document thành batch không vượt ngưỡng token được cấu hình.
- Có reserve percentage để tạo khoảng đệm.
- Từ chối một Document đơn lẻ vượt ngưỡng thay vì tự cắt nội dung.
- Giữ nguyên thứ tự Document qua các batch.

Ví dụ cấu hình `TokenCountBatchingStrategy`:

~~~java
import com.knuddels.jtokkit.api.EncodingType;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingConfiguration {

    @Bean
    BatchingStrategy batchingStrategy() {
        return new TokenCountBatchingStrategy(
            EncodingType.CL100K_BASE,
            8000,
            0.10
        );
    }
}
~~~

`8000` là giới hạn đầu vào ban đầu trong ví dụ; reserve 10% làm ngưỡng sử dụng thực tế thấp hơn. Giá trị đúng phải dựa trên giới hạn model/provider đang dùng, không lấy mặc định của một model áp dụng cho mọi provider.

Nếu tokenizer của model khác với encoding được chọn, token estimate có thể sai. Dùng estimator phù hợp hoặc chọn ngưỡng bảo thủ, sau đó kiểm tra bằng request thực tế.

## 10. TokenCountBatchingStrategy có thể tùy chỉnh đến đâu?

`TokenCountBatchingStrategy` hỗ trợ:

- Encoding type.
- Maximum input token count.
- Reserve percentage.
- ContentFormatter.
- MetadataMode.
- Custom `TokenCountEstimator`.

Nếu dữ liệu đặc thù chỉ cần thay token limit hoặc tokenizer, hãy cấu hình strategy sẵn có trước khi viết implementation mới.

Ví dụ dùng estimator tùy chỉnh:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.TokenCountBatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

TokenCountEstimator estimator = new YourDomainTokenCountEstimator();

TokenCountBatchingStrategy strategy = new TokenCountBatchingStrategy(
    estimator,
    6000,
    0.12,
    Document.DEFAULT_CONTENT_FORMATTER,
    MetadataMode.NONE
);
~~~

`YourDomainTokenCountEstimator` là implementation do ứng dụng cung cấp. Estimator phải ước lượng chính nội dung mà EmbeddingModel gửi đi. Nếu model đưa metadata vào embedding text nhưng estimator chỉ đếm `getText()`, giới hạn thực tế có thể bị vượt.

Không nên tăng token limit lên rất cao chỉ để tránh exception. Với model không hỗ trợ auto-truncation, request vẫn có thể thất bại. Với model có auto-truncation, nội dung cuối có thể bị cắt âm thầm và embedding mất thông tin quan trọng.

## 11. Khi nào cần BatchingStrategy riêng?

Giả sử một embedding endpoint có các giới hạn:

- Tối đa 32 input item mỗi request.
- Tổng token không quá 6.000.
- Payload UTF-8 không quá 512 KB.

`TokenCountBatchingStrategy` giải quyết giới hạn token, nhưng không trực tiếp biểu diễn đồng thời giới hạn số item và byte payload. Một custom strategy có thể áp dụng cả ba điều kiện.

Một batch hợp lệ phải thỏa:

~~~text
documentCount <= maxDocuments
sum(tokenCount(document)) <= maxTokens
sum(utf8Bytes(document)) <= maxPayloadBytes
~~~

Nếu thêm một Document khiến bất kỳ điều kiện nào vượt ngưỡng, đóng batch hiện tại và bắt đầu batch tiếp theo.

Giới hạn trên là ví dụ cho một endpoint cụ thể. Hãy đọc tài liệu provider và đo payload thực tế; không coi 32, 6.000 hoặc 512 KB là mặc định chung.

## 12. Triển khai PayloadBoundBatchingStrategy

Implementation sau giới hạn đồng thời token, số Document và tổng kích thước UTF-8. Nó giữ nguyên thứ tự input và từ chối Document đơn lẻ vượt giới hạn.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class PayloadBoundBatchingStrategy
        implements BatchingStrategy {

    private final TokenCountEstimator tokenEstimator;
    private final int maxTokens;
    private final int maxDocuments;
    private final int maxPayloadBytes;

    public PayloadBoundBatchingStrategy(
            TokenCountEstimator tokenEstimator,
            int maxTokens,
            int maxDocuments,
            int maxPayloadBytes) {

        this.tokenEstimator = Objects.requireNonNull(tokenEstimator);
        if (maxTokens <= 0 || maxDocuments <= 0 || maxPayloadBytes <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }

        this.maxTokens = maxTokens;
        this.maxDocuments = maxDocuments;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    public List<List<Document>> batch(List<Document> documents) {
        Objects.requireNonNull(documents, "documents must not be null");

        if (documents.isEmpty()) {
            return List.of();
        }

        List<List<Document>> batches = new ArrayList<>();
        List<Document> currentBatch = new ArrayList<>();

        int currentTokens = 0;
        int currentBytes = 0;

        for (Document document : documents) {
            if (document == null || !document.isText()) {
                throw new IllegalArgumentException(
                    "This batching strategy accepts text documents only"
                );
            }

            String embeddingContent =
                document.getFormattedContent(MetadataMode.NONE);

            int documentTokens = tokenEstimator.estimate(embeddingContent);
            int documentBytes = embeddingContent.getBytes(
                StandardCharsets.UTF_8
            ).length;

            if (documentTokens > maxTokens
                    || documentBytes > maxPayloadBytes) {
                throw new IllegalArgumentException(
                    "Document exceeds a single-request limit: "
                        + document.getId()
                );
            }

            boolean exceedsLimits =
                !currentBatch.isEmpty()
                && (
                    currentBatch.size() >= maxDocuments
                    || currentTokens + documentTokens > maxTokens
                    || currentBytes + documentBytes > maxPayloadBytes
                );

            if (exceedsLimits) {
                batches.add(List.copyOf(currentBatch));
                currentBatch.clear();
                currentTokens = 0;
                currentBytes = 0;
            }

            currentBatch.add(document);
            currentTokens += documentTokens;
            currentBytes += documentBytes;
        }

        if (!currentBatch.isEmpty()) {
            batches.add(List.copyOf(currentBatch));
        }

        return List.copyOf(batches);
    }
}
~~~

Implementation này có một số đặc điểm quan trọng:

1. Không sắp xếp lại Document theo token count hoặc byte size.
2. Chỉ đóng batch khi thêm Document tiếp theo làm vượt một giới hạn.
3. Không trả inner batch rỗng.
4. Trả `List.copyOf()` để caller không vô tình sửa cấu trúc batch.
5. Document đơn lẻ quá lớn sẽ phát sinh exception.
6. Strategy không tự cắt, bỏ hoặc ghi đè nội dung.

Ví dụ dùng `MetadataMode.NONE` giả định embedding path cũng chỉ dùng text. Nếu EmbeddingModel format metadata vào input, hãy dùng cùng ContentFormatter và MetadataMode khi ước lượng; nếu không, token count và payload byte count sẽ không phản ánh request thực.

Ví dụ này chỉ xử lý text Document. Nếu ứng dụng embed media, cần strategy ước lượng payload media theo quy tắc provider hoặc tách media sang pipeline riêng.

## 13. Đăng ký custom BatchingStrategy với Spring Boot

Có thể đăng ký một bean để auto-configuration của VectorStore sử dụng:

~~~java
import com.knuddels.jtokkit.api.EncodingType;

import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.tokenizer.JTokkitTokenCountEstimator;
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DomainEmbeddingBatchConfiguration {

    @Bean
    TokenCountEstimator tokenCountEstimator() {
        return new JTokkitTokenCountEstimator(EncodingType.CL100K_BASE);
    }

    @Bean
    BatchingStrategy domainBatchingStrategy(
            TokenCountEstimator tokenCountEstimator) {

        return new PayloadBoundBatchingStrategy(
            tokenCountEstimator,
            6000,
            32,
            512 * 1024
        );
    }
}
~~~

Khi có custom `BatchingStrategy` bean, các VectorStore auto-configured dùng strategy này thay cho strategy mặc định. Điều đó có nghĩa một bean global có thể ảnh hưởng nhiều VectorStore trong cùng application context.

Nếu ứng dụng có nhiều provider với giới hạn khác nhau, không nên dùng một global strategy quá chặt hoặc quá lỏng cho tất cả. Hãy xây từng VectorStore bằng builder và truyền strategy riêng nếu builder/provider hỗ trợ.

## 14. Truyền strategy trực tiếp vào VectorStore builder

Khi tự tạo VectorStore, có thể truyền strategy vào builder:

~~~java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy) {

    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .batchingStrategy(batchingStrategy)
        // Các tùy chọn table, schema và index khác
        .build();
}
~~~

Cách này giúp cấu hình rõ ràng ở cấp store. Nếu có nhiều VectorStore, có thể tạo nhiều strategy bean với qualifier hoặc đặt tên bean riêng.

Lưu ý: batching strategy điều khiển cách EmbeddingModel nhận Document để tạo vector. Các giới hạn batch ghi row vào PostgreSQL, Chroma, Qdrant hoặc provider khác có thể có cấu hình riêng.

## 15. Ví dụ tính batch

Giả sử giới hạn:

- Tối đa 4 Document.
- Tối đa 1.000 token.
- Tối đa 20 KB payload.

Danh sách đầu vào có:

| Document | Token ước lượng | Payload |
|---|---:|---:|
| A | 250 | 4 KB |
| B | 300 | 5 KB |
| C | 180 | 3 KB |
| D | 400 | 7 KB |
| E | 150 | 2 KB |
| F | 200 | 4 KB |

Batching theo thứ tự:

- A + B + C = 730 token, 12 KB, 3 Document.
- Thêm D sẽ thành 1.130 token và 19 KB, vượt token limit; đóng batch 1.
- D + E + F = 750 token, 13 KB, 3 Document.

Kết quả:

~~~text
Input:  A, B, C, D, E, F

Batch 1: A, B, C
Batch 2: D, E, F

Flatten(Batch 1..n) == Input
~~~

Ví dụ này cho thấy batch không nhất thiết có cùng số Document. Batch size cần thích nghi với độ dài nội dung. Nếu chỉ giới hạn số item, một batch có 32 tài liệu ngắn có thể an toàn nhưng 32 tài liệu rất dài có thể vượt token/payload limit.

## 16. Xử lý Document vượt ngưỡng

Nếu một Document đơn lẻ vượt `maxTokens` hoặc `maxPayloadBytes`, batching strategy không thể chia nội dung đó thành các Document con một cách an toàn vì nhiệm vụ của nó là gom batch, không phải transform nội dung.

Có ba hướng xử lý:

1. **Chunk upstream:** dùng TokenTextSplitter hoặc custom DocumentTransformer để chia Document lớn thành các phần nhỏ hơn.
2. **Quarantine/DLQ:** đưa record không thể xử lý vào hàng đợi lỗi để kiểm tra.
3. **Overflow pipeline:** xử lý loại dữ liệu đặc biệt bằng model/provider hoặc endpoint có giới hạn khác.

Không âm thầm bỏ Document hoặc tự cắt text trong BatchingStrategy. Cắt nội dung làm mất bằng chứng ở cuối tài liệu và khiến kết quả embedding khó giải thích.

Nếu dùng auto-truncation của provider, phải hiểu rõ phần nội dung bị cắt và đo ảnh hưởng retrieval. Auto-truncation là quyết định của model/provider, không phải một cách thay thế tổng quát cho chunking.

## 17. Batching và retry

BatchingStrategy không chịu trách nhiệm retry. Retry phải được đặt ở tầng gọi provider hoặc job orchestration.

Một luồng vận hành có thể là:

~~~text
Document batch
     |
     v
Embedding request
     |
     +--> Success
     |      |
     |      v
     |   Map vectors to Documents
     |      |
     |      v
     |   VectorStore write
     |
     +--> Rate limit / transient error
            |
            v
       Backoff + retry
            |
            +--> Success
            |
            +--> Retry exhausted
                   |
                   v
                 DLQ
~~~

Các nguyên tắc:

- Retry chỉ lỗi tạm thời như timeout, 429 hoặc 5xx theo policy của provider.
- Dùng exponential backoff và jitter.
- Tôn trọng Retry-After nếu provider gửi header.
- Không retry vô hạn lỗi input vượt token limit hoặc payload sai schema.
- Ghi lại batch ID, source IDs và số lần retry.
- Đảm bảo write vào VectorStore có chiến lược idempotent.
- Nếu batch retry, giữ nguyên thứ tự Document và ánh xạ vector.

Nếu provider trả vector theo index, hãy kiểm tra response count và index mapping trước khi ghi. Không ghép theo vị trí nếu response thiếu hoặc thứ tự không được đảm bảo bởi API provider.

## 18. Batching không đồng nghĩa với concurrency

Một chiến lược chia 1.000 Document thành 20 batch không có nghĩa nên gửi 20 request đồng thời.

| Khái niệm | Điều khiển |
|---|---|
| BatchingStrategy | Số Document và kích thước mỗi request |
| Concurrency limit | Số request đang chạy đồng thời |
| Rate limiter | Số request/token trong một khoảng thời gian |
| Retry policy | Cách xử lý request thất bại |
| VectorStore write batch | Số row được ghi trong một lần thao tác/transaction |
| Queue capacity | Số công việc chờ xử lý |

Nếu mỗi batch 6.000 token và chạy 20 batch song song, ứng dụng có thể tạo ra 120.000 token in-flight cùng lúc. Điều này có thể vượt quota hoặc làm cạn connection pool.

Concurrency cần được điều chỉnh theo quota provider, latency, số worker, database capacity và memory. BatchingStrategy chỉ là một phần của kiểm soát tải.

## 19. Quan sát transformer và batching

Nên đo riêng các giai đoạn:

### Transformer metrics

- Số Document đầu vào.
- Số Document đầu ra.
- Số record bị reject/quarantine.
- Số child chunk được tạo.
- Thời gian transform.
- Số nội dung được redaction.
- Tỷ lệ nội dung rỗng.
- Số Document theo source type.

### Batching metrics

- Số batch tạo ra.
- Số Document mỗi batch.
- Token count mỗi batch.
- Payload bytes mỗi batch.
- Batch bị từ chối do một Document quá lớn.
- Số request embedding thành công/thất bại.
- Thời gian embedding.
- Retry count và retry delay.

Không đưa raw Document ID, customer ID hoặc query text vào metric label. Dùng các nhãn có cardinality thấp như provider, sourceType, operation và outcome. ID chi tiết nên nằm trong structured log hoặc trace có kiểm soát.

## 20. Kiểm thử DocumentTransformer

Transformer nên được kiểm thử độc lập với model và vector database. Các trường hợp cần có:

- Văn bản bình thường được chuẩn hóa đúng.
- Unicode tiếng Việt giữ nguyên dấu.
- Newline và khoảng trắng được chuẩn hóa theo policy.
- Metadata allowlist được đưa vào embedding text đúng cách.
- PII được redaction trước khi tạo output.
- ID gốc được giữ nguyên khi chỉ thay nội dung.
- Metadata gốc không bị mất.
- Transformer version được thêm đúng.
- Document rỗng hoặc media được xử lý theo policy.
- Một record lỗi không bị âm thầm bỏ qua.

Ví dụ test đơn giản:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class SupportTicketTransformerTest {

    @Test
    void keepsIdAndMetadataWhileNormalizingText() {
        Document input = new Document(
            "ticket-42",
            "  Lỗi   tìm kiếm\r\nkhông ổn định. ",
            Map.of(
                "product", "vector-search",
                "category", "retrieval"
            )
        );

        SupportTicketTransformer transformer =
            new SupportTicketTransformer(text -> text);

        Document output = transformer.apply(List.of(input)).get(0);

        assertThat(output.getId()).isEqualTo("ticket-42");
        assertThat(output.getMetadata())
            .containsEntry("product", "vector-search")
            .containsEntry("category", "retrieval")
            .containsEntry("transformerVersion", "support-ticket-v2");

        assertThat(output.getText())
            .contains("Sản phẩm: vector-search")
            .contains("Lỗi tìm kiếm không ổn định.");
    }
}
~~~

## 21. Kiểm thử BatchingStrategy

BatchingStrategy cần được kiểm tra bằng các invariant:

1. Flatten các batch phải bằng danh sách input theo đúng thứ tự.
2. Không batch nào rỗng.
3. Mỗi batch không vượt maxDocuments.
4. Tổng token mỗi batch không vượt maxTokens.
5. Tổng byte mỗi batch không vượt maxPayloadBytes.
6. Document đơn lẻ vượt giới hạn phải bị từ chối.
7. Danh sách rỗng trả về danh sách batch rỗng.
8. Không có Document bị nhân đôi hoặc mất.
9. Không có thứ tự thay đổi khi hai Document có cùng token count.
10. Một batch cuối chưa đầy vẫn được trả về.

Ví dụ kiểm tra thứ tự:

~~~java
List<Document> input = List.of(
    document("A", "text A"),
    document("B", "text B"),
    document("C", "text C"),
    document("D", "text D")
);

List<List<Document>> batches = strategy.batch(input);

List<Document> flattened = batches.stream()
    .flatMap(List::stream)
    .toList();

assertThat(flattened)
    .extracting(Document::getId)
    .containsExactly("A", "B", "C", "D");
~~~

Ngoài unit test, nên chạy integration test với embedding provider mock hoặc test server để xác nhận strategy thực sự được dùng trong đường gọi `VectorStore.add()`. Kiểm tra số request, kích thước payload và thứ tự embedding output.

## 22. Thay đổi transformer có thể yêu cầu re-index

Nếu transformer thay đổi embedding text, vector cũ có thể không còn đại diện cho cùng nội dung.

Ví dụ:

- Version 1 embed description.
- Version 2 thêm product/category/title vào embedding text.
- Cùng source nhưng embedding vector đã thay đổi.

Cần có chiến lược version:

- Ghi transformerVersion vào metadata hoặc ingestion manifest.
- Tạo ID có version nếu muốn giữ dữ liệu cũ trong giai đoạn chuyển đổi.
- Re-transform và re-embed từ nguồn gốc.
- So sánh retrieval quality trước/sau.
- Chuyển read path sang version mới sau khi backfill thành công.
- Retire dữ liệu cũ theo retention policy.

Không chỉ đổi code rồi kỳ vọng VectorStore tự cập nhật mọi vector hiện có. Transformer chạy ở ingestion path; nó không tự chạy lại trên dữ liệu đã lưu.

Thay đổi BatchingStrategy thường không làm thay đổi embedding text, nên không cần re-embed chỉ vì cách chia batch thay đổi. Tuy nhiên, cần xác nhận strategy mới không làm mất hoặc đảo thứ tự Document.

## 23. Những lỗi thường gặp

### 23.1. Transformer tạo Document mới nhưng quên ID

Spring AI có thể tạo ID mới theo generator. Nếu mỗi lần ingestion tạo ID khác nhau, dữ liệu trùng có thể tích lũy. Giữ ID ổn định hoặc tạo ID child theo source/version/index.

### 23.2. Transformer thay text nhưng làm mất metadata

Dùng `Document.mutate()` để tạo builder từ Document hiện tại, hoặc copy metadata có chủ đích. Kiểm tra cả ID, score và content formatter nếu pipeline cần giữ chúng.

### 23.3. Đưa toàn bộ metadata vào embedding text

ID, trace ID và thông tin kỹ thuật có thể làm nhiễu semantic similarity. Chỉ đưa trường có ý nghĩa ngữ nghĩa vào text.

### 23.4. Dùng token estimate không khớp model

Encoding khác nhau hoặc metadata formatting khác nhau có thể khiến request vượt giới hạn. Dùng tokenizer gần với provider và giữ reserve percentage.

### 23.5. Custom batching làm đảo thứ tự

Sắp xếp Document theo kích thước để tối ưu batch có thể phá mapping giữa vector và Document. Giữ thứ tự input hoặc thực hiện re-map bằng ID/index trong một adapter có kiểm chứng.

### 23.6. Một Document vượt ngưỡng làm hỏng cả job

Xử lý oversized Document ở bước validation/chunking hoặc quarantine. Không bỏ qua exception và không tự cắt nội dung mà không ghi nhận.

### 23.7. Một bean BatchingStrategy ảnh hưởng tất cả VectorStore

Custom bean trong Spring context có thể thay default strategy của các store auto-configured. Dùng builder strategy riêng nếu provider có giới hạn khác nhau.

### 23.8. Nghĩ batching giải quyết rate limit

Batch nhỏ không bảo đảm request rate thấp nếu ứng dụng gửi nhiều batch đồng thời. Cần rate limiter và concurrency control riêng.

### 23.9. Nhầm embedding batch với database write batch

Embedding API và database có giới hạn khác nhau. Tối ưu một loại batch không tự tối ưu loại còn lại.

### 23.10. Dùng auto-truncation thay cho chunking

Auto-truncation có thể bỏ phần cuối văn bản. Với tài liệu cần đầy đủ nội dung, chia chunk upstream và kiểm tra số token trước khi embed.

## 24. Quy trình triển khai theo từng bước

1. Thu thập giới hạn của embedding provider: token, item count, payload byte và rate limit.
2. Xác định cấu trúc dữ liệu nguồn và các field cần semantic search.
3. Thiết kế embedding text, metadata và source reference.
4. Viết DocumentTransformer nhỏ, xác định rõ hành vi với text, media và dữ liệu lỗi.
5. Kiểm thử transformer bằng dữ liệu đại diện, bao gồm tiếng Việt và ký tự đặc biệt.
6. Đo token và payload distribution trên corpus pilot.
7. Thử TokenCountBatchingStrategy mặc định hoặc cấu hình lại nếu đủ đáp ứng.
8. Chỉ viết BatchingStrategy riêng khi cần thêm ràng buộc như max item hoặc max bytes.
9. Kiểm thử flatten order và tất cả batch limits.
10. Đăng ký strategy đúng phạm vi: global bean hoặc builder riêng cho từng store.
11. Chạy ingestion pilot và đo request count, latency, error, retry và write throughput.
12. Kiểm tra số Document đầu vào/đầu ra, số embedding thành công và số row được ghi.
13. Đánh giá retrieval quality trước khi mở rộng tải.
14. Version hóa transformer và chuẩn bị re-index nếu embedding text thay đổi.

## 25. Checklist production

- [ ] Đã xác định rõ dữ liệu đặc thù và mục tiêu của transformer.
- [ ] Embedding text chỉ chứa field có giá trị ngữ nghĩa.
- [ ] Metadata định danh và trace không bị đưa vào embedding text không cần thiết.
- [ ] Có redaction policy trước khi gọi embedding provider.
- [ ] Transformer giữ ID và metadata hoặc tạo child ID ổn định.
- [ ] Có transformerVersion để truy vết cách tạo embedding text.
- [ ] Document media và text được xử lý theo policy riêng.
- [ ] Record rỗng/sai schema có quy trình reject hoặc quarantine.
- [ ] Đã kiểm tra Unicode, newline, đơn vị và locale.
- [ ] Đã xác định token estimator phù hợp với embedding model.
- [ ] Có reserve percentage cho sai số ước lượng.
- [ ] BatchingStrategy giữ nguyên thứ tự input.
- [ ] Flatten các batch cho kết quả đúng bằng input list.
- [ ] Mỗi batch tuân thủ token, item và byte limits.
- [ ] Document đơn lẻ quá lớn được xử lý upstream hoặc quarantine.
- [ ] Không silent truncate hoặc silent drop Document.
- [ ] Đã xác định custom bean ảnh hưởng những VectorStore nào.
- [ ] Đã tách batching khỏi rate limit, concurrency và database write batch.
- [ ] Retry chỉ áp dụng cho lỗi transient và có backoff/jitter.
- [ ] Có metrics cho transformer, batch size, payload, latency và lỗi.
- [ ] Có integration test xác nhận batching strategy được sử dụng thực tế.
- [ ] Có kế hoạch re-index khi transformer làm thay đổi embedding text.
- [ ] Đã benchmark retrieval quality và chi phí trước khi mở rộng toàn corpus.

## 26. Ghi nhớ

- `DocumentTransformer` triển khai `Function<List<Document>, List<Document>>` và xử lý danh sách Document trong ETL.
- `BatchingStrategy` triển khai `List<List<Document>> batch(List<Document>)` để chia input embedding thành các request nhỏ hơn.
- Transformer có thể thay đổi nội dung, metadata và số lượng Document; batching chỉ phân nhóm Document.
- Dùng `Document.mutate()` khi cần thay text mà vẫn giữ ID, metadata và các thuộc tính liên quan.
- Chỉ đưa field có giá trị ngữ nghĩa vào embedding text; giữ ID, trace và thông tin nhạy cảm trong metadata hoặc kho quản trị phù hợp.
- BatchingStrategy phải giữ nguyên thứ tự Document vì vector output được ánh xạ theo thứ tự input.
- TokenCountBatchingStrategy là lựa chọn mặc định; custom strategy phù hợp khi cần thêm max item hoặc payload byte.
- Một Document vượt ngưỡng cần được chunk hoặc quarantine; không silent drop hay truncate.
- Batching không thay thế retry, rate limiter, concurrency limit hoặc database write batch.
- Custom BatchingStrategy bean có thể thay default strategy cho nhiều auto-configured VectorStore; dùng builder riêng khi cần cấu hình riêng từng store.
- Thay đổi transformer làm thay embedding text có thể yêu cầu re-embedding và re-index.
- Kiểm thử transformer, batch limits, thứ tự và retrieval quality trước khi ingest quy mô lớn.

## Tài liệu tham khảo

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference – Batching and Schema Initialization](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html)
- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI API – Document](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.html)
- [Spring AI API – Document.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/document/Document.Builder.html)
- [Spring AI API – BatchingStrategy](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html)
- [Spring AI API – TokenCountBatchingStrategy](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/TokenCountBatchingStrategy.html)
- [Spring AI API – TokenCountEstimator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html)
- [Spring AI 2.1.0 GA Release](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)

Spring AI 2.1.0 được xây dựng trên Spring Boot 4.2. Các API và cách auto-configuration có thể thay đổi giữa major/minor release; hãy dùng BOM đồng bộ, kiểm tra giới hạn thực tế của embedding provider và xác minh builder/bean strategy trên đúng phiên bản của dự án.

