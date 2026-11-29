# Liên kết dấu vết từ yêu cầu tìm kiếm đến mô hình và kho vector

Một request tìm kiếm ngữ nghĩa trong ứng dụng Spring AI thường đi qua nhiều thành phần: HTTP controller, service điều phối retrieval, `EmbeddingModel`, `VectorStore`, database hoặc dịch vụ vector bên ngoài, rồi có thể tiếp tục sang bước contextual compression và mô hình sinh câu trả lời. Khi request chậm hoặc thất bại, chỉ xem log của controller thường không đủ để biết thời gian nằm ở bước embedding, truy vấn vector database, filter hay gọi LLM.

Observability giúp nối các bước này thành một dấu vết có thể theo dõi. Distributed tracing cho biết request đã đi qua những thành phần nào và mất bao lâu ở mỗi bước; metrics cho biết xu hướng và tỷ lệ lỗi theo thời gian; logs cung cấp chi tiết sự kiện để điều tra. Spring AI sử dụng Micrometer Observation để instrument các thành phần như `EmbeddingModel` và `VectorStore`, còn Spring Boot có thể kết hợp Micrometer Tracing và OpenTelemetry để xuất trace tới hệ thống quan sát tập trung.

Mục tiêu của bài là thiết kế một trace xuyên suốt từ yêu cầu tìm kiếm đến embedding model và vector store, bổ sung observation cho logic nghiệp vụ, liên kết trace với log/metric, truyền context qua tác vụ bất đồng bộ và bảo vệ nội dung tài liệu khỏi bị ghi vào telemetry ngoài ý muốn.

## 1. Vì sao cần trace xuyên suốt retrieval?

Giả sử người dùng gửi câu hỏi: “Làm thế nào khôi phục kết nối PostgreSQL sau khi đổi mật khẩu?”. Ứng dụng có thể thực hiện các bước:

1. Nhận HTTP request và xác thực người dùng.
2. Xây dựng `SearchRequest`, bao gồm query, `topK` và metadata filter.
3. Gọi `VectorStore.similaritySearch(...)`.
4. Vector store gọi `EmbeddingModel` để tạo query embedding.
5. Vector store truy vấn PGvector hoặc vector database khác.
6. Lọc và chuyển các kết quả thành `Document`.
7. Có thể rerank hoặc contextual-compress kết quả.
8. Gửi context tới mô hình sinh câu trả lời.
9. Trả response về client.

Nếu tổng thời gian là 2,4 giây, con số tổng không cho biết bước nào gây chậm. Một trace tốt có thể cho thấy embedding mất 1,1 giây, vector query mất 0,7 giây và phần orchestration còn lại mất 0,6 giây. Khi đó nhóm phát triển có thể xác định đúng tầng cần tối ưu.

Trace còn giúp điều tra các lỗi xuyên thành phần, ví dụ:

- Provider embedding timeout trước khi database được truy vấn.
- Vector store trả lỗi dimension do model và schema không khớp.
- Metadata filter khiến kết quả rỗng dù corpus có dữ liệu.
- Một downstream LLM chậm dù retrieval đã hoàn thành nhanh.
- Context bị mất khi service chuyển công việc sang executor hoặc message queue.

## 2. Phân biệt trace, span, observation, metric và log

Các khái niệm này liên quan nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ trong retrieval |
|---|---|---|
| Trace | Toàn bộ hành trình của một request qua nhiều thành phần | Từ HTTP search tới embedding, vector database và LLM |
| Span | Một đơn vị công việc có thời điểm bắt đầu/kết thúc nằm trong trace | `VectorStore.similaritySearch` hoặc gọi embedding provider |
| Observation | Abstraction của Micrometer để instrument một thao tác và phát ra telemetry phù hợp | Observation của `EmbeddingModel` hoặc custom retrieval service |
| Metric | Số liệu tổng hợp theo thời gian | p95 retrieval latency, số lỗi embedding, số kết quả trả về |
| Log | Sự kiện có ngữ cảnh và nội dung chẩn đoán | “Vector query failed”, kèm trace ID và error category |

Micrometer Observation là lớp instrument ở ứng dụng. Khi có handler phù hợp, một observation có thể tạo timer/metric và span tracing. Vì vậy, không cần tự tạo một hệ thống tracing độc lập cho từng thư viện; nên dùng chung `ObservationRegistry` và tracing bridge trong Spring Boot.

## 3. Kiến trúc trace cho Spring AI Embeddings và VectorStore

Một trace retrieval có thể có cấu trúc như sau:

```mermaid
flowchart TD
    A["HTTP server span"] --> B["SearchController"]
    B --> C["Retrieval service observation"]
    C --> D["VectorStore similaritySearch observation"]
    D --> E["EmbeddingModel observation"]
    E --> F["Embedding provider HTTP call"]
    D --> G["Vector database query"]
    C --> H["Reranking / compression observation"]
    H --> I["ChatModel observation"]
    I --> J["HTTP response"]
```

Các span con phải giữ quan hệ parent-child với span của request. Khi mở trace trên giao diện quan sát, người vận hành có thể thấy các bước nằm trong cùng một trace và xác định bước nào chiếm nhiều thời gian.

Không phải mọi backend hoặc phiên bản adapter đều tạo đúng cùng một cây span. Spring AI cung cấp các observation ở tầng abstraction, còn việc instrument lời gọi HTTP/JDBC bên dưới phụ thuộc starter, client và tracing integration đang dùng. Hãy xác minh trace thực tế bằng một request thử nghiệm thay vì giả định tất cả thao tác database tự động tạo span chi tiết.

## 4. Spring AI instrument EmbeddingModel và VectorStore như thế nào?

Spring AI tích hợp Micrometer Observation cho nhiều abstraction chính, trong đó có `EmbeddingModel` và `VectorStore`. Khi implementation được cấu hình với `ObservationRegistry` phù hợp, các thao tác như tạo embedding, thêm/xóa document và similarity search có thể phát ra observation.

Các điểm cần quan sát:

- **EmbeddingModel:** thời gian tạo embedding, model/provider, loại thao tác và lỗi từ provider.
- **VectorStore:** thao tác add/delete/search, loại vector store và thông tin truy vấn được phép ghi nhận.
- **ChatModel/ChatClient:** nếu retrieval tiếp tục thành RAG, có thể quan sát phần sinh câu trả lời trong cùng trace.
- **HTTP client/database instrumentation:** cung cấp chi tiết thấp hơn khi thư viện và driver có hỗ trợ Micrometer/OpenTelemetry instrumentation.

Các tên observation, key và thuộc tính có thể thay đổi theo phiên bản Spring AI. Không nên hard-code dashboard dựa trên tên span của một release mà chưa kiểm tra telemetry được xuất ra ở release đang chạy.

Điểm quan trọng là dùng cùng hệ sinh thái Micrometer trong ứng dụng. Nếu một thành phần dùng registry khác hoặc `ObservationRegistry.NOOP`, trace có thể bị đứt dù request vẫn hoạt động bình thường.

## 5. Thêm dependency cho tracing và metrics

Trong ứng dụng Spring Boot, thường cần Actuator, tracing bridge và exporter tương ứng. Ví dụ dùng OpenTelemetry với OTLP:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Phiên bản các dependency được quản lý bởi Spring Boot dependency management. Không tự thêm phiên bản độc lập nếu BOM đã quản lý. Tùy stack triển khai, có thể dùng bridge Brave hoặc exporter khác; ví dụ trên chọn OpenTelemetry để minh họa.

Nếu muốn xuất metrics qua Prometheus, thêm registry tương ứng:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Các dependency này bổ sung đường xuất telemetry; chúng không thay thế việc cấu hình `EmbeddingModel`, `VectorStore` hoặc backend lưu trữ.

## 6. Cấu hình sampling và endpoint xuất trace

Một cấu hình tối thiểu trong `application.yml` có thể như sau:

```yaml
spring:
  application:
    name: spring-ai-embeddings-vector-store

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
```

Endpoint OTLP phải trỏ tới OpenTelemetry Collector hoặc backend nhận OTLP phù hợp với giao thức đang cấu hình. Ví dụ dùng HTTP/protobuf ở cổng 4318. Nếu dùng gRPC, endpoint và exporter configuration sẽ khác.

`probability: 0.10` minh họa sampling 10% cho trace mới. Trong local development có thể tăng lên 1.0 để quan sát mọi request. Trong production, chọn sampling theo lưu lượng, chi phí và yêu cầu điều tra. Cần có chính sách giữ lại trace lỗi hoặc trace chậm nếu nền tảng hỗ trợ tail-based sampling; head-based sampling đơn giản có thể bỏ qua một request lỗi ngay từ đầu.

Không nên công khai endpoint Actuator hoặc Prometheus ra Internet nếu không có lớp bảo vệ phù hợp. Chỉ expose những endpoint cần thiết trong mạng vận hành và áp dụng authentication/network policy theo môi trường.

## 7. Đảm bảo các thành phần dùng chung ObservationRegistry

Trong Spring Boot, Micrometer thường tự cấu hình `ObservationRegistry` và tracing integration khi các dependency phù hợp có mặt. Spring AI auto-configuration có thể sử dụng registry do ứng dụng cung cấp.

Với custom component, inject cùng registry:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class RetrievalCoordinator {

    private final ObservationRegistry observationRegistry;

    RetrievalCoordinator(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }
}
```

Không tạo một `ObservationRegistry` mới cho mỗi service nếu mục tiêu là nối các observation vào cùng trace context. Cũng không thay registry đang được auto-configure bằng `ObservationRegistry.NOOP` trong một bean tùy chỉnh mà không có lý do rõ ràng.

Nếu tự tạo `EmbeddingModel` hoặc `VectorStore` bằng constructor/builder thủ công, hãy kiểm tra API của phiên bản đang dùng để truyền registry nếu implementation yêu cầu. Khi dùng starter, ưu tiên auto-configuration để các thành phần được wiring với registry chung.

## 8. Tạo observation cho bước điều phối retrieval

Các observation tự động của Spring AI mô tả thao tác bên trong model hoặc vector store. Ứng dụng vẫn nên tạo observation nghiệp vụ bao quanh quy trình retrieval, ví dụ `knowledge.search`, để ghi nhận mục tiêu và kết quả tổng thể.

Ví dụ:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final ObservationRegistry observationRegistry;

    KnowledgeSearchService(
            VectorStore vectorStore,
            ObservationRegistry observationRegistry) {
        this.vectorStore = vectorStore;
        this.observationRegistry = observationRegistry;
    }

    List<Document> search(SearchRequest request) {
        return Observation.createNotStarted(
                        "knowledge.search", observationRegistry)
                .lowCardinalityKeyValue("retrieval.backend", "pgvector")
                .lowCardinalityKeyValue("retrieval.mode", "vector")
                .observe(() -> vectorStore.similaritySearch(request));
    }
}
```

Tên observation và tag ở ví dụ là do ứng dụng định nghĩa. Các tag có số lượng giá trị hữu hạn như `pgvector` và `vector` phù hợp với low-cardinality dimensions. Không đưa query text, document ID duy nhất hoặc tenant ID tùy ý vào low-cardinality metric tags.

Không cần tạo custom span có cùng tên và cùng phạm vi với observation do Spring AI đã cung cấp nếu điều đó chỉ làm trace bị lặp. Hãy dùng observation nghiệp vụ cho phần điều phối, để các observation framework mô tả chi tiết thao tác bên trong.

## 9. Tạo observation cho từng giai đoạn nghiệp vụ

Với pipeline phức tạp, có thể quan sát riêng các bước trước và sau vector search:

```java
List<Document> retrieve(SearchRequest request) {
    List<Document> candidates = Observation.createNotStarted(
                    "knowledge.vector-search", observationRegistry)
            .lowCardinalityKeyValue("retrieval.backend", "pgvector")
            .observe(() -> vectorStore.similaritySearch(request));

    return Observation.createNotStarted(
                    "knowledge.post-process", observationRegistry)
            .lowCardinalityKeyValue("retrieval.stage", "deduplicate")
            .observe(() -> deduplicate(candidates));
}
```

Ví dụ này tách vector search khỏi bước hậu xử lý. Nếu có reranker hoặc contextual compression, có thể thêm observation riêng để đo latency và lỗi của từng bước. Nếu reranker gọi model bên ngoài, tracing instrumentation của client/model nên tạo span con khi context được truyền đúng.

Không chia thành quá nhiều span cho các thao tác rất nhỏ. Mục tiêu là làm trace dễ đọc và chỉ ra điểm nghẽn, không phải ghi lại từng dòng code.

## 10. Liên kết trace với log

Khi một request thất bại, người vận hành thường bắt đầu từ log. Nếu log có `traceId` và `spanId`, có thể mở đúng trace trong hệ thống tracing để xem các bước liên quan.

Với Spring Boot và Micrometer Tracing, trace context có thể được đưa vào MDC để logging pattern hiển thị trace/span ID. Ví dụ cấu hình Logback có thể dùng các trường MDC do tracing integration cung cấp:

```xml
<pattern>
    %d{yyyy-MM-dd HH:mm:ss.SSS} %-5level
    [%thread] traceId=%X{traceId} spanId=%X{spanId}
    %logger{36} - %msg%n
</pattern>
```

Tên MDC key và cách format có thể khác theo bridge hoặc logging setup. Hãy kiểm tra log thực tế khi dùng OpenTelemetry hoặc Brave. Không tự tạo trace ID mới cho từng log line; ID phải đến từ tracing context của request hiện tại.

Log nên ghi các thông tin vận hành hữu ích như:

- `traceId`, `spanId`.
- Tên thao tác: `vector_search`, `embedding`, `rerank`.
- Backend và model alias đã được chuẩn hóa.
- Số lượng document trả về.
- Thời gian xử lý và error category.
- Index generation hoặc schema version khi cần điều tra.

Tránh ghi raw query, nội dung chunk, API key, access token hoặc metadata chứa dữ liệu cá nhân vào log mặc định.

## 11. Thiết kế metrics cho retrieval

Trace hữu ích để điều tra một request. Metrics giúp theo dõi xu hướng trên nhiều request và thiết lập cảnh báo.

Các metrics nên cân nhắc:

| Metric | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| `knowledge.search.duration` | Thời gian retrieval tổng thể | p50/p95/p99 tăng |
| `knowledge.search.requests` | Số request theo kết quả | Lưu lượng và tỷ lệ lỗi |
| `knowledge.search.results` | Số document trả về | Kết quả rỗng bất thường hoặc số lượng giảm |
| `embedding.operation.duration` | Thời gian embedding | Provider chậm hoặc timeout |
| `vectorstore.operation.duration` | Thời gian thao tác vector store | Database/index chậm |
| `retrieval.errors` | Số lỗi theo loại | Tăng lỗi provider, dimension hoặc database |
| `retrieval.empty_results` | Số lần không có kết quả | Filter, threshold hoặc ingest có vấn đề |

Tên metric cụ thể của Spring AI/Micrometer có thể thay đổi theo phiên bản và convention. Hãy khám phá registry tại `/actuator/metrics` trong môi trường được bảo vệ hoặc kiểm tra metrics được scrape thay vì giả định tên từ ví dụ.

### Cardinality của metric

Metric tag nên có số lượng giá trị giới hạn. Các tag như `backend=pgvector`, `operation=similarity_search`, `outcome=success|error` thường dễ kiểm soát. Tránh tag bằng query text, `traceId`, `documentId`, `userId` hoặc `tenantId` có số lượng lớn. Các giá trị riêng của request nên nằm trong span/log có kiểm soát, không dùng làm nhãn metric.

## 12. Đo latency từng giai đoạn bằng Timer

Nếu cần metric riêng cho logic nghiệp vụ, có thể dùng `MeterRegistry` và `Timer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

class RetrievalMetrics {

    private final MeterRegistry meterRegistry;

    RetrievalMetrics(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    <T> T recordSearch(String backend, Supplier<T> operation) {
        return Timer.builder("knowledge.search.duration")
                .description("Duration of knowledge retrieval")
                .tag("backend", backend)
                .register(meterRegistry)
                .record(operation);
    }
}
```

`Supplier` cần được import từ `java.util.function.Supplier`. Backend tag phải lấy từ danh sách giá trị hữu hạn đã cấu hình, không lấy trực tiếp chuỗi tùy ý từ request. Nếu đã có observation tạo timer tự động, tránh ghi thêm timer trùng phạm vi khiến dashboard đếm hai lần cùng một thao tác.

## 13. Theo dõi lỗi từ EmbeddingModel và VectorStore

Trace và metric nên phân biệt lỗi theo tầng thay vì gom tất cả thành `search_failed`.

| Tầng | Lỗi thường gặp | Thông tin cần ghi |
|---|---|---|
| Embedding provider | Timeout, rate limit, credential invalid, input quá dài | Provider/model alias, loại lỗi, retry count |
| VectorStore adapter | Lỗi serialize, filter không hỗ trợ, mapping document lỗi | Operation, backend, error category |
| Vector database | Connection refused, query timeout, dimension mismatch, index unavailable | Database role, schema/index version, SQL state đã lọc |
| Retrieval policy | Filter loại hết kết quả, threshold quá cao | Filter category, threshold profile, result count |
| Post-processing | Reranker/compressor timeout hoặc lỗi | Stage, model alias, candidate count |

Không ghi secret hoặc nội dung nhạy cảm trong exception message nếu thư viện có thể đưa chúng vào. Khi cần debug chi tiết, dùng log mức phù hợp trong môi trường giới hạn quyền và thời gian lưu ngắn.

## 14. Truyền trace context qua async và background jobs

Trace context thường được truyền tự động qua các lời gọi đồng bộ trong cùng execution context. Khi ứng dụng chuyển công việc sang thread pool, `CompletableFuture`, scheduler hoặc message queue, context có thể bị mất nếu executor không hỗ trợ propagation.

Hệ quả là trace bị chia thành hai phần: request ban đầu kết thúc, còn embedding/search chạy trong một trace mới hoặc không có trace.

Các nguyên tắc:

- Dùng executor được cấu hình để propagate context theo Micrometer Context Propagation khi framework hỗ trợ.
- Với message queue, truyền trace context qua header theo chuẩn W3C Trace Context hoặc instrumentation của messaging client.
- Không tự nối trace bằng cách đưa `traceId` vào business payload rồi tạo span thủ công nếu tracing library đã hỗ trợ propagation.
- Với tác vụ chạy lâu sau khi HTTP response đã kết thúc, có thể tạo trace mới và liên kết bằng span link hoặc correlation ID nghiệp vụ thay vì giữ parent span mở quá lâu.
- Kiểm tra context propagation bằng integration test qua đúng executor/messaging stack đang dùng.

Spring Boot cung cấp các cơ chế tích hợp Micrometer Context Propagation cho một số executor. Cấu hình cụ thể phụ thuộc phiên bản và cách tạo executor; đừng giả định mọi `ExecutorService` tự động truyền MDC và observation context.

## 15. Sampling và chi phí lưu trace

Ghi 100% trace giúp điều tra dễ hơn nhưng có thể tăng chi phí ingest, lưu trữ và truy vấn telemetry. Với hệ thống có lưu lượng lớn, nên thiết kế sampling theo môi trường và mục tiêu vận hành.

Một chính sách thường gặp:

- Local/dev: sampling 100% để phát triển và debug.
- Staging: sampling cao hơn production để kiểm tra trace path.
- Production: sampling theo tỷ lệ phù hợp; ưu tiên giữ trace lỗi/chậm nếu dùng tail sampling ở collector.
- Incident: có thể tạm tăng sampling theo quy trình vận hành, với giới hạn thời gian rõ ràng.

Head-based sampling quyết định ngay khi trace bắt đầu, nên các span con kế thừa quyết định đó. Tail-based sampling cần collector giữ trace đủ lâu để quyết định sau khi thấy kết quả; nó có thể giữ lại lỗi hoặc trace chậm hiệu quả hơn nhưng cần tài nguyên và cấu hình collector phù hợp.

Không tăng sampling vô thời hạn chỉ để quan sát một vấn đề. Đặt thời gian kết thúc và theo dõi chi phí telemetry.

## 16. Bảo vệ query, document và metadata trong telemetry

Trong hệ thống RAG, query và chunk có thể chứa dữ liệu cá nhân, bí mật nội bộ, mã khách hàng hoặc thông tin vận hành. Telemetry cần được thiết kế theo nguyên tắc thu thập tối thiểu.

Không nên mặc định ghi các nội dung sau vào span attribute hoặc log:

- Query text đầy đủ.
- Nội dung document/chunk.
- Prompt và response của LLM.
- API key, access token, connection string.
- Email, số điện thoại, ID người dùng hoặc tenant nếu không có lý do được phê duyệt.
- Metadata phân quyền hoặc thông tin nghiệp vụ nhạy cảm.

Thay vào đó, ghi các thuộc tính tổng hợp:

- `query.length_bucket` hoặc loại truy vấn đã phân loại.
- `retrieval.backend` và model alias không chứa credential.
- `retrieval.top_k` và threshold profile.
- Số lượng candidate/result.
- Hash hoặc ID đã giả danh hóa nếu cần đối chiếu, với chính sách quản lý key phù hợp.
- Error category và latency.

Nếu bật tính năng capture input/output của một integration, cần hiểu rõ property, phạm vi dữ liệu, retention và quyền truy cập. Tắt payload capture trong production trừ khi có mục đích, phê duyệt và biện pháp bảo vệ rõ ràng. Hash không thay thế việc ẩn danh nếu dữ liệu đầu vào có thể bị dò ngược.

## 17. Kiểm tra trace end-to-end

Sau khi cấu hình dependency và exporter, gửi một request tìm kiếm thử nghiệm rồi kiểm tra:

1. HTTP server span xuất hiện ở backend tracing.
2. Span/observation nghiệp vụ của retrieval nằm dưới request span.
3. Observation `VectorStore` và `EmbeddingModel` xuất hiện nếu implementation hỗ trợ instrumentation.
4. Các lời gọi HTTP tới embedding provider có cùng trace context nếu client đã instrument.
5. Database span xuất hiện nếu JDBC/driver instrumentation đã được cấu hình.
6. Trace ID trong log khớp trace hiển thị ở backend.
7. Metrics tăng đúng số request và ghi nhận latency/error.
8. Query text và document content không bị xuất ra telemetry ngoài chính sách.

Nếu trace chỉ có HTTP span, kiểm tra `ObservationRegistry`, auto-configuration và registry được truyền vào model/store. Nếu embedding span có nhưng database span không có, kiểm tra JDBC instrumentation và driver; `VectorStore` observation có thể chỉ bao trùm thao tác adapter mà không tạo span riêng cho SQL.

## 18. Ví dụ kiểm thử observation ở tầng service

Có thể kiểm thử logic nghiệp vụ bằng cách inject một registry dùng trong test và mock `VectorStore`. Mục tiêu là xác nhận thao tác được thực hiện và lỗi được truyền đúng; kiểm thử tên span/handler cụ thể cần dựa vào phiên bản Micrometer/Spring AI của dự án.

Ví dụ đơn giản kiểm tra kết quả và lỗi:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import io.micrometer.observation.ObservationRegistry;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchServiceTest {

    @Test
    void shouldDelegateSearchToVectorStore() {
        VectorStore vectorStore = mock(VectorStore.class);
        ObservationRegistry registry = ObservationRegistry.create();
        SearchRequest request = SearchRequest.builder()
                .query("cách cấu hình PGvector")
                .topK(3)
                .build();
        List<Document> expected = List.of(new Document("PGvector guide"));

        when(vectorStore.similaritySearch(request)).thenReturn(expected);

        KnowledgeSearchService service =
                new KnowledgeSearchService(vectorStore, registry);

        assertThat(service.search(request)).isEqualTo(expected);
        verify(vectorStore).similaritySearch(request);
    }
}
```

Đoạn mã là ví dụ minh họa; cần cấu hình constructor đúng với service của dự án. `ObservationRegistry.create()` tạo registry cho test nhưng không tự xuất span tới backend. Để xác nhận telemetry thực sự, cần thêm integration test với observation handler/tracing exporter hoặc kiểm tra trace nhận được trong môi trường test.

## 19. Những lỗi thường gặp khi instrument retrieval

- **Mỗi service tạo registry riêng:** các observation không nối vào trace context chung.
- **Dùng `ObservationRegistry.NOOP`:** code chạy nhưng không có telemetry.
- **Chỉ đo tổng request:** không xác định được embedding hay vector database gây chậm.
- **Tạo span trùng lặp:** custom instrumentation bao quanh đúng thao tác đã được framework instrument mà không thêm ngữ cảnh mới.
- **Tag metric bằng query hoặc document ID:** cardinality tăng mạnh và có thể làm lộ dữ liệu.
- **Không truyền context qua executor:** trace bị đứt ở bước bất đồng bộ.
- **Giả định JDBC luôn có span:** cần kiểm tra instrumentation thực tế của driver và datasource.
- **Sampling quá thấp trong staging:** khó xác nhận toàn bộ trace path.
- **Ghi payload mặc định:** query/chunk/prompt có thể chứa dữ liệu nhạy cảm.
- **Không phân biệt lỗi provider và database:** mọi lỗi bị gộp thành một metric khó chẩn đoán.
- **Không kiểm tra trace sau nâng cấp:** tên observation hoặc convention có thể thay đổi giữa release.

## 20. Quy trình triển khai đề xuất

1. Xác định các giai đoạn cần quan sát từ HTTP request tới embedding, vector store và LLM.
2. Thêm Actuator, Micrometer Tracing bridge và exporter phù hợp.
3. Cấu hình một `ObservationRegistry` dùng chung cho Spring AI và custom services.
4. Xác nhận observation tự động của `EmbeddingModel` và `VectorStore` trong đúng phiên bản.
5. Thêm custom observation cho bước orchestration, reranking hoặc compression khi cần.
6. Cấu hình trace sampling, OTLP endpoint và nơi lưu trace.
7. Liên kết trace ID với log và thiết kế metric có cardinality thấp.
8. Bảo đảm context propagation qua async executor và messaging.
9. Thiết lập chính sách không ghi raw query/document/prompt nếu chưa được phê duyệt.
10. Gửi request thử nghiệm và xác nhận trace, log, metric xuyên suốt.
11. Đặt dashboard/cảnh báo cho latency, lỗi embedding, lỗi vector store và tỷ lệ kết quả rỗng.
12. Kiểm tra lại instrumentation và convention sau mỗi lần nâng cấp Spring AI/Spring Boot.

Khi các observation được liên kết bằng cùng trace context, nhóm phát triển có thể đi từ một request tìm kiếm tới đúng thao tác `EmbeddingModel` và `VectorStore`, xem latency và lỗi ở từng tầng, rồi đối chiếu với log và metrics. Hãy dùng instrumentation có sẵn của Spring AI, bổ sung observation nghiệp vụ ở những ranh giới cần thiết, truyền context qua tác vụ bất đồng bộ và chỉ thu thập telemetry đủ phục vụ vận hành. Cách làm này giúp điều tra retrieval có căn cứ mà vẫn kiểm soát chi phí và bảo vệ nội dung dữ liệu.

## Tài liệu tham khảo

- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry – Trace Context](https://opentelemetry.io/docs/concepts/signals/traces/)
