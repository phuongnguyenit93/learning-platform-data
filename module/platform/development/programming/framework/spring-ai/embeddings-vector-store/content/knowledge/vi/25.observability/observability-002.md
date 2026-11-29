# Theo dõi lời gọi EmbeddingModel và các thao tác thêm, xóa, truy vấn

Trong một ứng dụng RAG dùng Spring AI, việc biết API đã trả về thành công chưa đủ để vận hành hệ thống. Nhóm phát triển cần biết lời gọi embedding mất bao lâu, batch có bao nhiêu văn bản, thao tác ghi hoặc xóa đã xử lý bao nhiêu đoạn, truy vấn vector trả về bao nhiêu kết quả, lỗi đến từ provider hay database và một yêu cầu của người dùng đã đi qua những thành phần nào.

Spring AI cung cấp các abstraction như `EmbeddingModel` và `VectorStore`; Spring Boot cùng Micrometer cung cấp nền tảng để ghi nhận metrics, traces và logs. Khi kết hợp đúng cách, nhóm có thể theo dõi toàn bộ đường đi từ lúc nạp tài liệu đến lúc tìm kiếm, phát hiện điểm nghẽn, điều tra lỗi và đặt cảnh báo dựa trên hành vi thực tế.

Bài học thuộc chương **Quan sát hệ thống** của module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`. Module này tập trung vào việc tạo embedding, lưu vector, tìm kiếm theo mức tương đồng ngữ nghĩa bằng `EmbeddingModel` và `VectorStore`, xử lý tài liệu, chunking, metadata/filter, tích hợp PGvector, đánh giá chất lượng truy xuất và tối ưu chi phí tìm kiếm. Các ví dụ dưới đây minh họa cách tổ chức observability cho những luồng đó. Tên observation, metric và cấu hình tự động có thể thay đổi theo phiên bản Spring AI, Spring Boot và backend; hãy đối chiếu phiên bản đang dùng trong dự án.

## 1. Quan sát những gì trong pipeline RAG?

Một luồng ingest thường đọc tài liệu, chia thành đoạn, tạo embedding và ghi các đoạn vào `VectorStore`. Luồng truy vấn thường tạo embedding cho câu hỏi, tìm kiếm các vector gần nhất, áp dụng filter và trả các đoạn liên quan cho bước tạo câu trả lời.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Parse và chunk"]
    B --> C["EmbeddingModel.embed"]
    C --> D["VectorStore.add"]
    D --> E[("Vector database")]
    U["Câu hỏi người dùng"] --> Q["Embedding câu hỏi"]
    Q --> S["VectorStore.similaritySearch"]
    E --> S
    S --> R["Các đoạn được truy xuất"]
    R --> G["RAG / LLM"]
```

Ở một số backend, `VectorStore.add` tự gọi `EmbeddingModel` để chuyển nội dung tài liệu thành vector. Tương tự, `similaritySearch` có thể tự embedding câu hỏi trước khi truy vấn database. Vì vậy, một thao tác nghiệp vụ có thể tạo ra nhiều span hoặc metrics ở các lớp bên trong. Cần hiểu cấu trúc triển khai đang dùng để đọc trace chính xác và tránh đếm một lần gọi hai lần.

Nên theo dõi ít nhất bốn nhóm tín hiệu:

| Nhóm | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Embedding | Provider/model có chậm, lỗi hoặc bị giới hạn tốc độ không? | Số lần gọi, latency, lỗi, retry, số input trong batch, token hoặc ký tự đầu vào |
| VectorStore | Ghi, xóa và truy vấn có ổn định không? | Số thao tác, latency, số document, lỗi database, kích thước kết quả |
| Pipeline | Một tài liệu hoặc truy vấn đi qua những bước nào? | Trace ID, thời gian từng bước, trạng thái ingest, thời gian chờ hàng đợi |
| Chất lượng truy xuất | Dữ liệu có được tìm thấy đúng và đủ không? | Tỷ lệ kết quả rỗng, Recall@k, Precision@k, MRR và tỷ lệ metadata hợp lệ |

Metrics cho biết xu hướng tổng thể; traces giúp lần theo một yêu cầu cụ thể; logs cung cấp ngữ cảnh nghiệp vụ để giải thích sự kiện. Ba loại tín hiệu này bổ sung cho nhau.

## 2. Phân biệt metrics, traces và logs

**Metrics** là các phép đo được tổng hợp theo thời gian. Ví dụ: p95 latency của embedding, tỷ lệ lỗi `VectorStore.add`, số document được nạp mỗi phút hoặc tỷ lệ truy vấn không có kết quả. Metrics phù hợp với dashboard, so sánh xu hướng và cảnh báo.

**Traces** mô tả đường đi của một thao tác qua nhiều thành phần. Một trace ingest có thể chứa các span parse, chunk, embedding và ghi vector. Một trace truy vấn có thể chứa embedding câu hỏi, `similaritySearch`, lọc kết quả và gọi mô hình sinh. Trace cho biết thời gian bị tiêu tốn ở bước nào và lỗi bắt đầu ở đâu.

**Logs** ghi lại sự kiện có ngữ cảnh, chẳng hạn batch ingest hoàn tất, một nguồn bị từ chối do định dạng không hỗ trợ hoặc thao tác xóa kết thúc với số bản ghi dự kiến. Log nên có các trường có cấu trúc để có thể lọc theo operation, backend, trạng thái và trace ID.

Ví dụ, nếu p95 của `VectorStore.similaritySearch` tăng, metrics cho thấy vấn đề đang xảy ra trên diện rộng. Trace của một truy vấn chậm có thể chỉ ra thời gian nằm ở embedding câu hỏi hay ở truy vấn database. Log tương ứng có thể cho biết backend, topK, loại filter và kết quả thao tác mà không cần ghi nội dung câu hỏi.

## 3. Thiết lập nền tảng Micrometer trong Spring Boot

Spring Boot Actuator cung cấp các endpoint vận hành; Micrometer là lớp API thống nhất để tạo metrics và observations. Với ứng dụng Spring Boot, dependency thường dùng là Actuator. Nếu muốn Prometheus scrape metrics, bổ sung registry Prometheus tương thích với phiên bản Spring Boot đang dùng.

Ví dụ cấu hình Gradle:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Phiên bản thư viện nên được quản lý bằng Spring Boot dependency management hoặc BOM tương ứng. Không ghim một phiên bản Micrometer tùy ý nếu dự án đã dùng BOM.

Ví dụ cấu hình endpoint trong `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when-authorized
```

Endpoint `prometheus` chỉ khả dụng khi registry Prometheus đã được thêm. Trong môi trường thật, cần giới hạn truy cập Actuator bằng mạng nội bộ, authentication hoặc chính sách bảo vệ endpoint của hệ thống. Không công khai các endpoint metrics và thông tin vận hành ra Internet nếu chưa có kiểm soát phù hợp.

Spring Boot tự cấu hình `MeterRegistry` và `ObservationRegistry` khi các dependency tương ứng có mặt. Có thể inject các registry này vào service cần bổ sung tín hiệu ứng dụng. Với tracing phân tán, chọn Micrometer Tracing bridge và exporter phù hợp với hệ thống quan sát đang dùng, ví dụ OpenTelemetry/OTLP. Cấu hình lấy mẫu trace cần cân bằng giữa khả năng điều tra, chi phí lưu trữ và tải hệ thống.

## 4. Theo dõi lời gọi EmbeddingModel

`EmbeddingModel` chuyển văn bản thành vector. Khi vận hành, cần trả lời được các câu hỏi: provider nào đang được gọi, model nào được cấu hình, batch có bao nhiêu input, thời gian xử lý là bao lâu, có timeout hoặc rate limit không và số lần retry có tăng bất thường không.

Các tín hiệu cơ bản gồm:

- Số lần gọi embedding và số input được xử lý.
- Thời gian gọi, nên xem cả p50, p95 và p99.
- Số lần lỗi theo nhóm nguyên nhân như timeout, rate limit, lỗi xác thực hoặc lỗi provider.
- Số lần retry và tỷ lệ retry thành công.
- Kích thước batch, số ký tự hoặc số token đầu vào nếu provider cung cấp được số liệu đáng tin cậy.
- Model/provider đang hoạt động và phiên bản cấu hình.
- Chi phí ước tính theo model và lượng sử dụng, nếu có bảng giá và dữ liệu usage phù hợp.

Không phải provider nào cũng trả usage giống nhau. Nếu không có số token thực tế, có thể ghi nhận số input hoặc số ký tự như một chỉ số xấp xỉ, nhưng phải đặt tên metric đúng bản chất; không gọi số ký tự là token.

### 4.1. Tận dụng instrumentation có sẵn

Các phiên bản Spring AI có thể tích hợp Micrometer Observation cho những thao tác của `EmbeddingModel`. Khi sử dụng implementation và cấu hình được hỗ trợ, quan sát có thể tạo timer/metric và span cho lời gọi embedding. Hãy kiểm tra tài liệu đúng phiên bản, các dependency được nạp và metrics thực tế trên Actuator trước khi viết instrumentation riêng.

Nếu `VectorStore` gọi embedding model nội bộ, instrumentation của `EmbeddingModel` có thể ghi nhận lời gọi đó. Nhờ vậy trace cho thao tác vector store có thể chứa span embedding con. Khi đọc dashboard, phân biệt số lần gọi embedding với số lần gọi API nghiệp vụ `VectorStore.add` hoặc `similaritySearch`.

### 4.2. Bổ sung observation ở ranh giới nghiệp vụ

Khi cần đo một bước riêng của ứng dụng hoặc implementation chưa cung cấp observation phù hợp, có thể bọc lời gọi bằng Micrometer `Observation`. Ví dụ:

```java
@Service
public class ObservedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final ObservationRegistry observationRegistry;

    public ObservedEmbeddingService(
            EmbeddingModel embeddingModel,
            ObservationRegistry observationRegistry) {
        this.embeddingModel = embeddingModel;
        this.observationRegistry = observationRegistry;
    }

    public List<float[]> embed(List<String> texts) {
        return Observation.createNotStarted(
                    "app.rag.embedding",
                    observationRegistry)
                .lowCardinalityKeyValue("operation", "embed")
                .observe(() -> embeddingModel.embed(texts));
    }
}
```

Observation trên ghi nhận ranh giới nghiệp vụ do ứng dụng đặt tên. Tùy cấu hình Micrometer, observation có thể được chuyển thành metrics và/hoặc span. Nếu Spring AI đã tự tạo observation cho cùng lời gọi, hãy đặt tên và mục đích khác nhau cho observation cấp ứng dụng để tránh hiểu nhầm hoặc đếm trùng. Chẳng hạn, observation cấp ứng dụng đo toàn bộ bước xử lý batch, còn instrumentation của provider đo thời gian gọi API thực tế.

Khi dùng API này, import `io.micrometer.observation.Observation` và `io.micrometer.observation.ObservationRegistry`. Chữ ký cụ thể của `EmbeddingModel` và kiểu vector cần đối chiếu phiên bản Spring AI đang sử dụng.

## 5. Theo dõi VectorStore.add

`VectorStore.add` thường là bước quan trọng trong ingest. Chỉ số thời gian của thao tác cần được đặt cạnh số document, kích thước batch và trạng thái embedding để xác định bottleneck nằm ở tạo vector, truyền dữ liệu hay database.

Nên ghi nhận:

- Số lần gọi `add` và số document được gửi trong mỗi batch.
- Thời gian hoàn tất và tỷ lệ lỗi.
- Số lần retry, timeout và lỗi kết nối database.
- Kích thước batch, số đoạn được tạo từ một nguồn và thời gian từ lúc bắt đầu ingest đến khi ghi xong.
- Kết quả xác minh sau ghi nếu pipeline có bước đọc lại hoặc kiểm tra số bản ghi.

Một lần gọi `add` thành công không nhất thiết có nghĩa toàn bộ tài liệu nguồn đã được xử lý đúng. Hãy theo dõi cả số đoạn dự kiến và số đoạn thực tế được ghi hoặc xác minh, cùng trạng thái nghiệp vụ của tài liệu. Nếu backend hỗ trợ ghi theo batch, cần xác định rõ ngữ nghĩa khi một phần batch thất bại.

Ví dụ đặt observation ở tầng repository hoặc service:

```java
public void addDocuments(List<Document> documents) {
    Observation.createNotStarted(
                "app.rag.vectorstore.add",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "add")
            .observe(() -> vectorStore.add(documents));
}
```

Tên `pgvector` ở đây là giá trị cấu hình có số lượng hữu hạn. Nếu ứng dụng hỗ trợ nhiều backend, lấy tên backend từ cấu hình đã chuẩn hóa, không lấy một giá trị tùy ý do người dùng gửi lên.

## 6. Theo dõi VectorStore.delete

Xóa vector thường xảy ra khi người dùng xóa tài liệu, thay thế phiên bản nguồn hoặc chạy quy trình dọn dữ liệu cũ. Một thao tác xóa thành công cần được liên kết với lý do nghiệp vụ và phạm vi nguồn dữ liệu.

Các tín hiệu nên có:

- Số thao tác xóa và số ID được yêu cầu xóa.
- Thời gian thực hiện, tỷ lệ lỗi và số lần retry.
- Loại thao tác: xóa theo ID, theo nguồn hoặc theo phiên bản, nếu ứng dụng có các quy trình riêng.
- Kết quả xác minh sau xóa khi có thể kiểm tra số bản ghi còn lại.
- Thời gian từ lúc nhận yêu cầu xóa đến lúc dữ liệu không còn được truy xuất.

Đặc biệt, theo dõi việc dọn đoạn cũ khi tài liệu được cập nhật. Nếu phiên bản mới có ít đoạn hơn phiên bản cũ, những đoạn dư phải được xóa hoặc bị loại khỏi phạm vi truy vấn. Chỉ đo số lần gọi delete mà không đo kết quả dọn dữ liệu sẽ bỏ sót lỗi dữ liệu cũ.

Ví dụ:

```java
public void deleteChunks(List<String> chunkIds) {
    Observation.createNotStarted(
                "app.rag.vectorstore.delete",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "delete")
            .observe(() -> vectorStore.delete(chunkIds));
}
```

API xóa có thể hỗ trợ các overload hoặc filter expression khác nhau tùy phiên bản. Với thao tác xóa theo filter, cần kiểm thử và quan sát số lượng bản ghi bị ảnh hưởng, tránh xóa rộng hơn phạm vi `tenant_id` hoặc `source_id` dự kiến.

## 7. Theo dõi VectorStore.similaritySearch

`similaritySearch` là đường đi trực tiếp ảnh hưởng đến độ trễ truy vấn RAG và mức độ liên quan của ngữ cảnh được trả về. Cần quan sát cả thời gian, số kết quả, filter và hành vi truy xuất rỗng.

Các tín hiệu hữu ích:

- Số truy vấn và thời gian thực hiện, bao gồm p50, p95 và p99.
- `topK` được yêu cầu và số document thực tế trả về.
- Tỷ lệ truy vấn trả về danh sách rỗng.
- Loại filter đã áp dụng, ví dụ lọc theo tenant hoặc loại tài liệu.
- Lỗi truy vấn, timeout, lỗi kết nối và retry.
- Phân bố điểm tương đồng nếu backend trả score và ý nghĩa của score đã được hiểu rõ.
- Kết quả đánh giá chất lượng trên tập truy vấn có nhãn.

Ví dụ:

```java
public List<Document> search(SearchRequest request) {
    return Observation.createNotStarted(
                "app.rag.vectorstore.search",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "search")
            .observe(() -> vectorStore.similaritySearch(request));
}
```

Sau khi nhận kết quả, ứng dụng có thể ghi nhận số lượng document trả về bằng một metric riêng. Không nên đưa nguyên văn câu hỏi, biểu thức filter hoặc danh sách ID tài liệu vào metric tags. Những dữ liệu này có thể nhạy cảm và tạo cardinality rất lớn.

Điểm similarity không phải lúc nào cũng so sánh được giữa các embedding model, loại distance hoặc cấu hình vector store khác nhau. Khi thay model hoặc distance metric, hãy ghi nhận phiên bản cấu hình và chạy lại tập đánh giá retrieval. Đừng đặt cảnh báo chất lượng chỉ dựa vào một ngưỡng score chung cho mọi cấu hình.

## 8. Xây dựng metrics có ích

Micrometer hỗ trợ các loại metric thường dùng như `Counter`, `Timer`, `Gauge` và `DistributionSummary`. Nên chọn metric theo câu hỏi vận hành cụ thể và dùng tên thể hiện đơn vị hoặc ý nghĩa.

| Metric gợi ý | Loại | Mục đích |
|---|---|---|
| `rag.embedding.calls` | Counter | Đếm số lần gọi embedding |
| `rag.embedding.inputs` | DistributionSummary | Phân bố số input trong mỗi batch |
| `rag.embedding.duration` | Timer | Đo thời gian gọi embedding |
| `rag.embedding.errors` | Counter | Đếm lỗi theo nhóm nguyên nhân |
| `rag.vectorstore.operations` | Counter | Đếm add, delete và search |
| `rag.vectorstore.duration` | Timer | Đo thời gian từng thao tác vector store |
| `rag.vectorstore.documents` | DistributionSummary | Đo số document trong batch add hoặc delete |
| `rag.retrieval.results` | DistributionSummary | Đo số kết quả trả về mỗi truy vấn |
| `rag.ingestion.duration` | Timer | Đo thời gian xử lý một tài liệu hoặc batch ingest |
| `rag.ingestion.failures` | Counter | Đếm ingest thất bại theo nhóm lỗi |

Tên metric ở bảng là quy ước do ứng dụng đề xuất, không phải cam kết rằng Spring AI tự tạo tất cả các metric đó. Nếu Spring AI hoặc backend đã cung cấp metric tương đương, ưu tiên dùng metric có sẵn và bổ sung phần ứng dụng còn thiếu.

Ví dụ đo thời gian embedding bằng Micrometer `Timer`:

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "success";

try {
    List<float[]> vectors = embeddingModel.embed(texts);
    return vectors;
} catch (RuntimeException exception) {
    outcome = "error";
    throw exception;
} finally {
    sample.stop(Timer.builder("rag.embedding.duration")
        .tag("provider", providerName)
        .tag("model", modelName)
        .tag("outcome", outcome)
        .register(meterRegistry));
}
```

Đây là ví dụ cho lớp tự quản lý metrics. Nếu instrumentation tự động đã ghi timer cùng phạm vi, không nên thêm timer thứ hai chỉ để lặp lại cùng số liệu. Có thể dùng timer cấp ứng dụng cho toàn bộ batch và timer cấp provider cho thời gian gọi từ xa, với tên metric khác nhau.

## 9. Thiết kế tag và kiểm soát cardinality

Tag giúp phân tách metric theo một số thuộc tính. Tuy nhiên, mỗi tổ hợp tag tạo ra một chuỗi time series riêng. Nếu đưa giá trị thay đổi liên tục vào tag, số lượng time series có thể tăng rất nhanh, làm tốn bộ nhớ, tăng chi phí lưu trữ và khiến hệ thống metrics quá tải.

Các tag thường phù hợp vì có tập giá trị hữu hạn:

- `operation`: `embed`, `add`, `delete`, `search`.
- `provider`: tên một số provider được cấu hình.
- `model`: tên model trong danh sách cấu hình có kiểm soát.
- `backend`: `pgvector` hoặc một backend được hỗ trợ.
- `outcome`: `success`, `error`, `timeout`.
- `error_type`: nhóm lỗi đã chuẩn hóa như `rate_limit`, `connection`, `validation`.
- `content_type`: nhóm định dạng như `pdf`, `html`, `text`, nếu danh sách này hữu hạn.

Không dùng các giá trị sau làm metric tag:

- `tenant_id`, `user_id`, `document_id`, `chunk_id`.
- URL đầy đủ, tên file, đường dẫn tài liệu.
- Nội dung câu hỏi, prompt, văn bản nguồn hoặc filter expression tùy ý.
- Trace ID, request ID hoặc timestamp chính xác.

Các giá trị có cardinality cao có thể được cân nhắc trong log hoặc span attribute khi thật sự cần điều tra, nhưng vẫn phải xem xét quyền truy cập, thời hạn lưu và nguy cơ lộ dữ liệu. Trace attribute không phải nơi mặc định để ghi nội dung tài liệu hoặc thông tin nhận diện cá nhân.

Nếu cần phân tích theo tenant, có thể dùng log analytics hoặc hệ thống báo cáo có kiểm soát quyền truy cập thay vì tạo một time series cho từng tenant. Chỉ dùng metric phân tách theo tenant khi số tenant nhỏ, ổn định và đã đánh giá tác động cardinality.

## 10. Kết hợp tracing qua các bước

Trace nên phản ánh cấu trúc nghiệp vụ. Ví dụ một trace ingest:

```text
ingestion.process
  ├─ document.parse
  ├─ document.chunk
  ├─ embedding.embed
  └─ vectorstore.add
       └─ database.write
```

Trace truy vấn có thể có cấu trúc:

```text
rag.query
  ├─ embedding.embed-query
  ├─ vectorstore.similarity-search
  │    └─ database.query
  ├─ retrieval.filter
  └─ llm.generate
```

Tên span nên mô tả hành động, không chứa nội dung người dùng. Dùng trace context để liên kết các span qua những service hoặc worker khác nhau. Nếu pipeline chạy bất đồng bộ qua message broker, cần truyền trace context cùng message theo cơ chế được framework hỗ trợ để trace không bị đứt tại ranh giới queue.

Khi phân tích trace, chú ý:

- Span con nào chiếm phần lớn thời gian?
- Có nhiều lần gọi embedding cho một batch ngoài dự kiến không?
- Retry có làm tăng tổng thời gian hoặc tạo nhiều thao tác ghi không?
- Database query có chậm khi filter hoặc topK tăng không?
- Trace có bị đứt khi xử lý chuyển sang worker bất đồng bộ không?
- Một lần `similaritySearch` có gọi embedding nội bộ hay không?

Không bật sampling 100% trong mọi môi trường chỉ để giữ tất cả trace. Với lưu lượng lớn, có thể lấy mẫu theo tỷ lệ, ưu tiên trace lỗi hoặc dùng tail sampling ở hệ thống thu thập nếu kiến trúc hỗ trợ. Cần kiểm tra cách lấy mẫu không loại bỏ toàn bộ trace của một loại lỗi hiếm nhưng nghiêm trọng.

## 11. Ghi log có cấu trúc

Logs nên ghi lại sự kiện có ích cho vận hành. Một log hoàn tất ingest có thể chứa operation, backend, số đoạn, thời gian và kết quả:

```text
event=vectorstore.add.completed
operation=add
backend=pgvector
document_count=48
duration_ms=327
outcome=success
trace_id=...
```

Một log lỗi nên chứa nhóm lỗi, trạng thái retry và trace ID để nhóm vận hành tìm được trace tương ứng. Ví dụ:

```text
event=embedding.call.failed
provider=provider-a
model=embedding-model-x
error_type=rate_limit
retry_attempt=2
outcome=error
trace_id=...
```

Trong ứng dụng Java, có thể dùng SLF4J với các field riêng hoặc structured logging do Spring Boot hỗ trợ ở phiên bản đang sử dụng. Hãy giữ tên field nhất quán giữa các service để hệ thống log có thể lọc và tổng hợp.

Không ghi raw document, câu hỏi, embedding vector, API key, access token hoặc chuỗi kết nối database vào log. Nếu cần liên kết log với tài liệu, dùng mã tham chiếu đã được kiểm soát hoặc giá trị giả danh hóa theo chính sách dữ liệu. Log lỗi nên giữ thông tin đủ để phân loại vấn đề nhưng tránh in toàn bộ request của provider nếu request có chứa nội dung nhạy cảm.

## 12. Dashboard và cảnh báo

Một dashboard cho pipeline embedding/vector store có thể chia thành các khu vực:

| Khu vực | Biểu đồ nên có | Mục đích |
|---|---|---|
| Embedding | Calls/min, error rate, p95 latency, batch size, retry rate | Phát hiện provider chậm, giới hạn tốc độ hoặc batch bất thường |
| VectorStore | Add/delete/search rate, p95 latency, lỗi database, document count | Theo dõi khả năng ghi và truy vấn |
| Ingestion | Số nguồn đang chờ, thời gian ingest, số nguồn lỗi, độ trễ hàng đợi | Phát hiện pipeline bị tắc hoặc dữ liệu không được cập nhật |
| Retrieval | Tỷ lệ kết quả rỗng, số kết quả trung bình, latency, Recall@k | Phát hiện suy giảm khả năng tìm kiếm |
| Cost | Input/token usage, số lần gọi theo model, chi phí ước tính | Kiểm soát ngân sách và phát hiện tăng trưởng bất thường |

Nên đặt cảnh báo dựa trên SLO hoặc baseline của hệ thống, chẳng hạn p95 latency vượt ngưỡng trong một khoảng thời gian đủ dài, tỷ lệ lỗi tăng liên tục, hàng đợi ingest tăng mà không giảm hoặc số nguồn lỗi vượt mức cho phép. Một lỗi đơn lẻ hoặc một đợt tăng ngắn không nhất thiết cần page đội trực.

Một số tình huống cảnh báo có ý nghĩa:

- Tỷ lệ timeout/rate limit của embedding vượt ngưỡng.
- p95 của `similaritySearch` tăng liên tục trong khi lưu lượng ổn định.
- Số lần retry tăng mạnh, dù tỷ lệ thao tác thành công cuối cùng vẫn cao.
- Hàng đợi ingest tồn đọng hoặc thời gian từ cập nhật nguồn đến khi truy xuất được vượt SLO.
- Tỷ lệ truy vấn rỗng tăng bất thường so với baseline của cùng loại truy vấn.
- Chi phí embedding theo ngày tăng nhanh hơn tốc độ tăng số tài liệu hoặc lưu lượng.

Không đặt cảnh báo chất lượng retrieval chỉ dựa trên số kết quả rỗng. Một số câu hỏi vốn không có dữ liệu phù hợp. Hãy so sánh với tập truy vấn đánh giá có nhãn hoặc phân nhóm truy vấn để phân biệt hành vi mong đợi và sự cố.

## 13. Đọc tín hiệu để tìm nguyên nhân

Khi p95 embedding tăng, kiểm tra provider latency, batch size, số retry, rate limit và thời gian chờ kết nối. Nếu thời gian provider bình thường nhưng bước embedding cấp ứng dụng chậm, có thể thời gian bị tiêu tốn ở chuẩn hóa, gom batch, hàng đợi hoặc serialize dữ liệu.

Khi `VectorStore.add` chậm, đối chiếu số document trong batch, kích thước vector, thời gian embedding, tốc độ ghi database và tình trạng connection pool. Nếu span embedding chiếm phần lớn thời gian, tối ưu batch hoặc provider có thể hiệu quả hơn thay đổi chỉ mục database.

Khi `similaritySearch` chậm, kiểm tra riêng embedding câu hỏi và truy vấn database. Sau đó xem filter expression, topK, chỉ mục vector, số lượng bản ghi và tải database. Đừng kết luận database chậm chỉ từ thời gian tổng của `similaritySearch` nếu backend thực hiện embedding bên trong lời gọi.

Khi tỷ lệ kết quả rỗng tăng, kiểm tra ingest có hoàn tất không, dữ liệu có đúng tenant và phiên bản không, filter có thay đổi không, model embedding có bị thay thế không và tài liệu mới có được nạp vào index hay chưa. Một thay đổi embedding model có thể khiến vector truy vấn và vector tài liệu không còn cùng không gian biểu diễn; cần đánh giá và có kế hoạch tái tạo embedding phù hợp.

Khi thao tác delete thành công nhưng tài liệu vẫn xuất hiện, kiểm tra ID đã dùng để xóa, phạm vi filter, namespace/collection và các đoạn của phiên bản cũ. Có thể thao tác xóa chỉ loại bỏ một số ID trong khi pipeline đã tạo ID mới hoặc lưu bản ghi trùng.

## 14. Kiểm thử instrumentation

Observability cũng cần được kiểm thử để tránh trường hợp dashboard im lặng dù nghiệp vụ đang lỗi. Không cần gọi provider thật trong mọi test; có thể dùng model giả, `SimpleMeterRegistry` và observation handler dành cho test.

Các nhóm kiểm thử nên có:

1. Lời gọi embedding thành công làm tăng counter và ghi nhận timer.
2. Lời gọi embedding lỗi được ghi nhận là error, đồng thời exception vẫn được truyền đến tầng xử lý.
3. `VectorStore.add`, `delete` và `similaritySearch` tạo đúng observation hoặc metric theo operation.
4. Số document trong batch và số kết quả truy vấn được ghi nhận đúng.
5. Tags chỉ chứa các giá trị cardinality thấp đã cho phép.
6. Trace liên kết được các span qua những bước đồng bộ và bất đồng bộ cần quan sát.
7. Log lỗi có trace ID và error type, nhưng không chứa raw text, secret hoặc vector.

Ví dụ kiểm tra metric với `SimpleMeterRegistry`:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Timer timer = Timer.builder("rag.embedding.duration")
    .tag("provider", "provider-a")
    .tag("outcome", "success")
    .register(registry);

timer.record(Duration.ofMillis(120));

assertThat(registry.get("rag.embedding.duration")
    .tag("provider", "provider-a")
    .timer()
    .count()).isEqualTo(1);
```

Đây là ví dụ kiểm tra Micrometer registry độc lập. Trong test service thực tế, gọi phương thức nghiệp vụ rồi xác minh registry nhận đúng số liệu. Với observation, dùng test observation registry/handler tương thích với phiên bản Micrometer trong dự án để xác minh observation được bắt đầu, kết thúc và mang các key-value dự kiến.

## 15. Những lỗi triển khai observability thường gặp

**Chỉ đo thời gian tổng.** Thời gian tổng không cho biết embedding, database hay queue là điểm nghẽn. Hãy tạo span hoặc timer theo từng ranh giới có ý nghĩa.

**Đếm trùng thao tác.** Một lần `VectorStore.add` có thể gọi embedding model bên trong. Cần phân biệt metric của thao tác cấp ứng dụng và metric của lời gọi model.

**Đưa ID hoặc nội dung vào metric tag.** Điều này gây cardinality cao và có thể làm lộ dữ liệu. Dùng tag hữu hạn, log hoặc trace có kiểm soát khi cần.

**Chỉ theo dõi lỗi từ exception.** Một thao tác không ném exception vẫn có thể ghi thiếu dữ liệu, trả về danh sách rỗng hoặc để sót chunk cũ. Bổ sung kiểm tra số lượng, trạng thái ingest và đánh giá retrieval.

**Không theo dõi retry.** Retry có thể che giấu lỗi tạm thời nhưng làm tăng độ trễ và chi phí. Ghi số lần retry và kết quả cuối cùng.

**Bật log nội dung để điều tra.** Raw text, prompt và vector có thể chứa dữ liệu nhạy cảm. Ưu tiên metadata kỹ thuật, trace ID và mã tham chiếu đã được kiểm soát.

**Không kiểm tra instrumentation sau nâng cấp.** Nâng phiên bản Spring AI hoặc đổi backend có thể thay đổi observation, metric hoặc cách thực thi nội bộ. Cần kiểm tra lại dashboard và test instrumentation trong quy trình nâng cấp.

## 16. Checklist vận hành

- [ ] Xác định các ranh giới cần quan sát: embedding, add, delete, search và toàn bộ pipeline.
- [ ] Kiểm tra instrumentation có sẵn của Spring AI trước khi thêm custom observation.
- [ ] Metrics có số lần gọi, latency, lỗi, retry và kích thước batch.
- [ ] VectorStore có metrics riêng cho add, delete và similarity search.
- [ ] Traces nối được các bước trong ingest và retrieval, kể cả worker bất đồng bộ.
- [ ] Logs có cấu trúc, trace ID và nhóm lỗi nhất quán.
- [ ] Metric tags chỉ dùng thuộc tính có cardinality thấp.
- [ ] Không ghi raw text, vector, secret hoặc thông tin nhạy cảm vào metrics/logs/traces.
- [ ] Dashboard có latency, error rate, throughput, queue lag, retrieval quality và chi phí.
- [ ] Cảnh báo dựa trên SLO hoặc baseline và có hướng điều tra rõ ràng.
- [ ] Test xác minh metrics, observations, traces và log trong cả trường hợp thành công lẫn thất bại.
- [ ] Kiểm tra lại tín hiệu sau khi nâng Spring AI, đổi embedding model hoặc thay vector store.

Theo dõi tốt `EmbeddingModel` và `VectorStore` giúp nhóm phát triển nhìn thấy chất lượng vận hành của toàn bộ luồng RAG. Khi metrics cho biết xu hướng, traces chỉ ra bước gây chậm và logs giải thích sự kiện, nhóm có thể xử lý sự cố dựa trên bằng chứng, kiểm soát chi phí embedding và duy trì khả năng truy xuất ổn định khi dữ liệu, model hoặc backend thay đổi.
