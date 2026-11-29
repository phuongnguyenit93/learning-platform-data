# Vai trò của Micrometer, metrics và tracing trong luồng embeddings–vector

Một ứng dụng Spring AI có thể tạo embedding thành công và tìm kiếm được Document, nhưng khi chạy thực tế vẫn cần trả lời được các câu hỏi: vì sao một batch ingestion chậm, embedding provider có bị rate limit không, VectorStore query mất bao lâu, PostgreSQL có đang bão hòa không, request nào làm phát sinh lỗi và độ trễ tăng bắt đầu từ công đoạn nào.

Micrometer, metrics và tracing giúp quan sát những hoạt động đó. Spring Boot dùng Micrometer Observation làm lớp tích hợp cho metrics và traces; Spring AI phát ra observations cho các thành phần như EmbeddingModel và VectorStore; ứng dụng có thể bổ sung observations cho các bước đặc thù như đọc tài liệu, chunking, tạo manifest, hợp nhất kết quả và reranking.

Bài viết tập trung vào luồng embeddings–vector: cách phân biệt logs, metrics và traces; cách Spring AI instrument các thao tác embedding và vector store; cách tạo custom Observation; cách xuất dữ liệu qua Actuator, Prometheus và OpenTelemetry; cách giữ trace context qua thread và HTTP; và cách thiết kế dashboard, alert cùng chính sách bảo vệ dữ liệu.

## 1. Observability giải quyết vấn đề gì?

Observability là khả năng hiểu trạng thái bên trong của một hệ thống từ những tín hiệu mà hệ thống phát ra. Trong ứng dụng Spring AI, ba nhóm tín hiệu thường được dùng cùng nhau:

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Logs | Sự kiện cụ thể nào đã xảy ra? | Batch 42 thất bại vì embedding provider trả HTTP 429 |
| Metrics | Tình trạng hệ thống đang thay đổi ra sao theo thời gian? | Tỷ lệ lỗi embedding tăng, p95 vector query tăng |
| Traces | Một request đã đi qua những thành phần nào và mất thời gian ở đâu? | API nhận câu hỏi → tạo query embedding → PGvector query → rerank |

Ba tín hiệu bổ sung cho nhau:

- Metrics phát hiện xu hướng và bất thường trên toàn hệ thống.
- Traces tìm đường đi của một request hoặc job cụ thể.
- Logs cung cấp chi tiết sự kiện và thông tin lỗi tại một thời điểm.

Chỉ có log thì khó phát hiện một xu hướng tăng latency trên hàng nghìn request. Chỉ có metrics thì khó biết request cụ thể nào bị chậm. Chỉ có traces thì không thuận tiện để theo dõi throughput, tỷ lệ lỗi hoặc mức sử dụng tài nguyên trong nhiều giờ.

## 2. Quan sát toàn bộ luồng embeddings–vector

Một pipeline ingestion có thể đi qua nhiều công đoạn:

~~~text
                Ingestion Job
                     |
                     v
             Source Reader / Parser
                     |
                     v
                  Chunking
                     |
                     v
              Metadata Enrichment
                     |
                     v
               EmbeddingModel
                     |
                     v
              VectorStore.add()
                     |
                     v
              Vector Database

                 Retrieval Request
                     |
                     v
               Query Embedding
                     |
                     v
           VectorStore.similaritySearch()
                     |
                     v
              Filter / Top-k
                     |
                     v
             Reranking / Context
                     |
                     v
                RAG Response
~~~

Mỗi công đoạn cần có tín hiệu phù hợp:

| Công đoạn | Metrics nên theo dõi | Trace span nên có |
|---|---|---|
| Source reader | Số nguồn đọc, lỗi parse, thời gian đọc | source.read |
| Chunking | Số chunk, kích thước chunk, thời gian xử lý | ingestion.chunk |
| Metadata | Số Document thiếu metadata, lỗi chuẩn hóa | ingestion.metadata |
| Embedding | Request count, latency, token usage, lỗi provider | gen_ai.client.operation |
| VectorStore add/upsert | Số thao tác, latency, lỗi ghi, active operations | db.vector.client.operation |
| Vector query | Query count, latency, top-k, lỗi truy vấn | db.vector.client.operation |
| Reranking | Số candidate, latency, lỗi model | retrieval.rerank |
| Context assembly | Số chunk đưa vào context, tổng token ước tính | retrieval.context |

Nếu chỉ đo tổng thời gian của API, ứng dụng biết request chậm nhưng chưa biết nguyên nhân nằm ở embedding provider, vector database hay reranker. Tách các stage giúp khoanh vùng bottleneck.

## 3. Micrometer Observation là gì?

Micrometer cung cấp một abstraction thống nhất để ghi nhận hoạt động của ứng dụng. Observation là đơn vị mô tả một operation; tùy cấu hình handler, một Observation có thể tạo metrics và một span trong trace.

Spring Boot dùng ObservationRegistry để quản lý các Observation. Các thư viện Spring và Spring AI có thể đăng ký instrumentation vào registry này. Ứng dụng cũng có thể inject ObservationRegistry để ghi nhận hoạt động riêng.

Một Observation thường có:

- Tên operation, ví dụ rag.ingestion.chunk.
- Low-cardinality key-values để phân nhóm metrics và traces.
- High-cardinality key-values chỉ dùng trong trace.
- Thời điểm bắt đầu, kết thúc và trạng thái lỗi.
- Parent-child relationship với Observation đang hoạt động.

Luồng khái quát:

~~~text
ObservationRegistry
       |
       +--> Observation handlers
                 |
                 +--> MeterRegistry
                 |      |
                 |      +--> Timer / Counter / Gauge
                 |               |
                 |               v
                 |           Prometheus
                 |
                 +--> Tracing handler
                        |
                        +--> Span
                               |
                               v
                         OTLP Collector
                               |
                               v
                         Trace backend
~~~

Điểm quan trọng là Observation tạo một lớp instrumentation chung. Ứng dụng không cần tự viết riêng một Timer và một span cho mọi operation nếu ObservationRegistry đã được cấu hình đúng.

## 4. Spring AI đã instrument những thành phần nào?

Spring AI cung cấp observations cho các thành phần AI cốt lõi, trong đó có EmbeddingModel và VectorStore. Phạm vi cụ thể phụ thuộc provider và phiên bản.

### 4.1. EmbeddingModel

Khi được hỗ trợ, các lời gọi EmbeddingModel phát ra observation tên theo nhóm gen_ai.client.operation. Observation đo thời gian thực thi và truyền trace context.

Các dữ liệu có thể quan sát gồm:

- Tên operation.
- Provider/model.
- Thời gian gọi.
- Số token đầu vào và mức sử dụng token nếu provider instrumentation cung cấp.
- Dimension của vector trong trace.
- Lỗi provider hoặc lỗi xử lý.

Theo tài liệu Spring AI 2.1.0 hiện hành, instrumentation observability cho EmbeddingModel được hỗ trợ ở các implementation provider Mistral AI, Ollama và OpenAI. Provider khác có thể chưa có cùng mức hỗ trợ ở release này. Cần kiểm tra tài liệu của đúng BOM đang dùng; nếu provider chưa instrument, ứng dụng có thể bổ sung Observation ở tầng adapter.

### 4.2. VectorStore

Tài liệu Spring AI hiện hành mô tả tất cả implementation VectorStore được instrument để cung cấp metrics và distributed tracing qua Micrometer.

Nhóm observation db.vector.client.operation được ghi khi thực hiện:

- add
- upsert
- delete
- query

Các low-cardinality keys chính:

| Key | Ý nghĩa |
|---|---|
| db.operation.name | Loại thao tác add, upsert, delete hoặc query |
| db.system | Hệ quản trị hoặc provider vector store |
| spring.ai.kind | Loại API, thường là vector_store |

Các high-cardinality keys có thể xuất hiện trong trace:

- Tên collection hoặc bảng.
- Namespace/database.
- Similarity metric.
- Vector dimension.
- Top-k và similarity threshold.
- Metadata filter.
- Query content hoặc response documents khi được bật.

Không phải tất cả key đều phù hợp để đưa vào metrics. Nội dung truy vấn và tài liệu có thể nhạy cảm; Spring AI không xuất response content mặc định.

### 4.3. Metrics Prometheus thường gặp

Micrometer dùng tên metric dạng dotted name. Khi export sang Prometheus, tên được đổi sang dạng underscore và Timer có các hậu tố chuẩn.

| Base metric | Prometheus series | Ý nghĩa |
|---|---|---|
| gen_ai.client.operation | gen_ai_client_operation_seconds_count | Số operation hoàn tất |
| gen_ai.client.operation | gen_ai_client_operation_seconds_sum | Tổng thời gian operation |
| gen_ai.client.operation | gen_ai_client_operation_seconds_max | Thời gian lớn nhất theo registry |
| gen_ai.client.operation | gen_ai_client_operation_active_count | Số operation đang chạy, nếu được hỗ trợ |
| db.vector.client.operation | db_vector_client_operation_seconds_count | Số thao tác VectorStore hoàn tất |
| db.vector.client.operation | db_vector_client_operation_seconds_sum | Tổng thời gian thao tác VectorStore |
| db.vector.client.operation | db_vector_client_operation_seconds_max | Thời gian lớn nhất theo registry |
| db.vector.client.operation | db_vector_client_operation_active_count | Số thao tác VectorStore đang chạy |
| gen_ai.client.token.usage | gen_ai_client_token_usage_total | Token usage theo loại token, khi provider hỗ trợ |

Không nên giả định mọi provider phát ra đầy đủ mọi series. Hãy kiểm tra endpoint metrics của ứng dụng và tài liệu phiên bản Spring AI đang sử dụng.

## 5. Phân biệt Counter, Timer, Gauge và Distribution Summary

Micrometer có nhiều loại meter. Chọn đúng loại giúp dashboard phản ánh đúng hành vi.

### 5.1. Counter

Counter tăng đơn điệu theo số sự kiện.

Ví dụ:

- Số batch ingestion thành công.
- Số batch thất bại.
- Số Document được xử lý.
- Số lần retry embedding.
- Số query bị timeout.

Counter phù hợp để tính rate theo thời gian bằng PromQL.

### 5.2. Timer

Timer đo thời gian và số lần operation được thực hiện.

Ví dụ:

- Thời gian parse tài liệu.
- Thời gian chunking.
- Thời gian embedding request.
- Thời gian VectorStore query.
- Thời gian reranking.

Timer thường cung cấp count, total time và max; histogram có thể được bật để tính percentile ở backend metrics.

### 5.3. Gauge

Gauge biểu diễn giá trị tức thời có thể tăng hoặc giảm.

Ví dụ:

- Số batch đang chờ trong queue.
- Số writer đang hoạt động.
- Số embedding request đang in-flight.
- Số connection đang active.
- Dung lượng buffer đang sử dụng.

Gauge giúp nhận diện saturation và backlog.

### 5.4. Distribution Summary

Distribution Summary đo phân phối của một đại lượng không nhất thiết là thời gian.

Ví dụ:

- Số Document trong mỗi batch.
- Số chunk được tạo từ một file.
- Số candidate trước reranking.
- Kích thước payload.
- Số token ước tính trong context.

Không nên dùng một Counter để thay cho mọi loại thông tin. Nếu cần percentile của batch size hoặc payload size, Distribution Summary hoặc histogram phù hợp hơn.

## 6. Thiết kế metrics cho ingestion

Một job ingestion nên có các metrics để biết dữ liệu đang đi qua pipeline với tốc độ nào và lỗi xảy ra ở đâu.

### 6.1. Throughput

Theo dõi:

- Số source đã đọc.
- Số Document/chunk được tạo.
- Số embedding request.
- Số vector được ghi.
- Số batch hoàn tất mỗi phút.

Tách số lượng source, chunk và vector vì một file có thể tạo nhiều chunk, và không phải chunk nào cũng được ghi thành công.

### 6.2. Latency theo stage

Dùng Timer riêng cho:

- Source read.
- Parsing.
- Chunking.
- Embedding.
- VectorStore add/upsert.
- Index maintenance nếu ứng dụng điều phối được.

Nếu embedding latency cao nhưng VectorStore add latency thấp, bottleneck có thể nằm ở provider. Nếu embedding nhanh nhưng VectorStore ghi chậm, cần kiểm tra database, connection pool, index và batch size.

### 6.3. Error và retry

Theo dõi lỗi theo nhóm có số lượng hữu hạn:

- parse_error
- embedding_rate_limited
- embedding_timeout
- vector_store_timeout
- vector_store_rejected
- metadata_validation_error
- source_unavailable

Không đưa exception message nguyên văn vào metric tag. Nội dung exception có thể chứa URL, ID, câu truy vấn hoặc dữ liệu không giới hạn, gây tăng cardinality.

### 6.4. Queue và backpressure

Nếu pipeline dùng bounded queue, theo dõi:

- Queue depth.
- Queue capacity.
- Số worker active.
- Thời gian chờ trong queue.
- Số lần từ chối hoặc tạm dừng nhận batch.

Queue tăng liên tục là dấu hiệu tốc độ producer cao hơn consumer. Tăng thread không phải lúc nào cũng giải quyết được vấn đề; cần xác định provider hay database đang là bottleneck.

## 7. Thiết kế metrics cho retrieval

Đối với retrieval, cần quan sát cả chất lượng tìm kiếm và chi phí xử lý.

Các chỉ số hữu ích:

| Nhóm | Metrics |
|---|---|
| Request | Query count, error rate, timeout |
| Embedding | Query embedding latency, provider, token usage |
| Vector search | Query latency, active operation, top-k |
| Filter | Số kết quả sau filter, filter rejection |
| Reranking | Candidate count, rerank latency |
| Context | Số chunk, tổng token ước tính, context truncation |
| End-to-end | p50/p95/p99 của retrieval request |

Không nên chỉ theo dõi số lượng kết quả trả về. Một query có thể trả đủ top-k nhưng tất cả đều không liên quan. Chất lượng retrieval cần được đo riêng bằng tập query có relevance labels, chẳng hạn Recall@k, Precision@k, MRR và nDCG.

Metrics vận hành cho biết hệ thống có chậm hoặc lỗi không; evaluation metrics cho biết hệ thống tìm đúng nội dung không.

## 8. Tracing: theo dõi đường đi của một request

Trace là tập hợp các span liên kết với nhau, mô tả các bước một request đi qua. Mỗi span có thời gian bắt đầu/kết thúc, trạng thái, thuộc tính và quan hệ parent-child.

Ví dụ một request RAG:

~~~text
HTTP POST /ask
  |
  +-- rag.retrieval.request
        |
        +-- gen_ai.client.operation
        |      +-- embedding provider HTTP
        |
        +-- db.vector.client.operation
        |      +-- PGvector query
        |
        +-- retrieval.rerank
        |
        +-- retrieval.context
  |
  +-- ChatModel call
  |
  +-- HTTP response
~~~

Trace giúp trả lời:

- Request mất bao lâu ở từng stage?
- Embedding provider có chiếm phần lớn latency không?
- VectorStore query có chậm hơn bình thường không?
- Reranker có xử lý quá nhiều candidate không?
- Có bước nào bị retry nhiều lần?
- Trace context có bị mất khi chuyển thread hoặc gọi service khác không?

### 8.1. Parent-child relationship

Nếu API request tạo một Observation tổng và bên trong gọi EmbeddingModel cùng VectorStore, các observations con có thể trở thành child spans trong cùng trace khi context được truyền đúng.

Không tạo một span tổng không có ích cho mọi method nhỏ. Hãy chọn ranh giới theo operation mà đội vận hành cần chẩn đoán.

### 8.2. Trace ID và Span ID

- Trace ID nhận diện toàn bộ request xuyên qua nhiều service.
- Span ID nhận diện một operation cụ thể trong trace.
- Parent Span ID thể hiện operation nào gọi operation hiện tại.

Spring Boot với Micrometer Tracing có thể đưa traceId và spanId vào MDC để log tự động chứa correlation ID. Nhờ đó có thể tìm log theo trace từ giao diện tracing.

## 9. Tạo custom Observation cho bước chunking

Spring AI đã instrument một số operation embedding và VectorStore. Ứng dụng nên bổ sung observations cho bước nghiệp vụ riêng chưa được framework bao phủ, ví dụ parsing, chunking, metadata enrichment và orchestration.

Ví dụ một component đo thời gian chunking:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.stereotype.Component;

@Component
public class ObservedChunker {

    private final ObservationRegistry observationRegistry;
    private final DocumentChunker delegate;

    public ObservedChunker(
            ObservationRegistry observationRegistry,
            DocumentChunker delegate) {
        this.observationRegistry = observationRegistry;
        this.delegate = delegate;
    }

    public List<Document> split(
            String sourceType,
            Document source) {

        return Observation.createNotStarted(
                "rag.ingestion.chunk",
                observationRegistry)
            .lowCardinalityKeyValue(
                "source.type",
                normalizeSourceType(sourceType))
            .observe(() -> delegate.split(source));
    }

    private String normalizeSourceType(String sourceType) {
        return switch (sourceType.toLowerCase()) {
            case "pdf" -> "pdf";
            case "markdown", "md" -> "markdown";
            case "html" -> "html";
            default -> "other";
        };
    }
}
~~~

Ví dụ giả định ứng dụng có interface DocumentChunker với phương thức split. Các giá trị source.type được giới hạn trong một tập nhỏ để tránh tạo quá nhiều time series.

Không thêm file path, document ID, chunk ID hoặc nội dung nguồn vào low-cardinality tag. Nếu cần định danh một job để điều tra, có thể cân nhắc thuộc tính trace đã được kiểm soát và không chứa dữ liệu nhạy cảm.

## 10. Tạo Observation cho toàn bộ ingestion batch

Có thể tạo một Observation cấp nghiệp vụ để bao quanh batch ingestion. Bên trong, các operation EmbeddingModel và VectorStore có thể phát ra observations riêng nếu provider hỗ trợ.

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ObservedIngestionService {

    private final ObservationRegistry observationRegistry;
    private final VectorStore vectorStore;

    public ObservedIngestionService(
            ObservationRegistry observationRegistry,
            VectorStore vectorStore) {
        this.observationRegistry = observationRegistry;
        this.vectorStore = vectorStore;
    }

    public void writeBatch(List<Document> documents) {
        Observation.createNotStarted(
                "rag.ingestion.batch",
                observationRegistry)
            .lowCardinalityKeyValue(
                "ingestion.mode",
                "batch")
            .observe(() -> vectorStore.add(documents));
    }
}
~~~

Observation rag.ingestion.batch đo thời gian tổng của thao tác ghi ở tầng ứng dụng. VectorStore có thể tiếp tục phát ra observation db.vector.client.operation cho thao tác add.

Cần tránh tạo một custom Timer khác trùng hoàn toàn với metric do framework đã cung cấp mà không có mục đích phân biệt. Observation cấp nghiệp vụ nên trả lời câu hỏi khác, ví dụ thời gian toàn bộ batch bao gồm bước chuẩn bị hoặc điều phối.

## 11. Tạo Observation cho retrieval request

Một retrieval service có thể tạo span tổng bao quanh vector search và các bước hậu xử lý.

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ObservedRetrievalService {

    private final ObservationRegistry observationRegistry;
    private final VectorStore vectorStore;

    public ObservedRetrievalService(
            ObservationRegistry observationRegistry,
            VectorStore vectorStore) {
        this.observationRegistry = observationRegistry;
        this.vectorStore = vectorStore;
    }

    public List<Document> search(SearchRequest request) {
        return Observation.createNotStarted(
                "rag.retrieval.request",
                observationRegistry)
            .lowCardinalityKeyValue(
                "retrieval.mode",
                "vector")
            .observe(() -> vectorStore.similaritySearch(request));
    }
}
~~~

Khi mở rộng thành hybrid retrieval, có thể tạo observation cấp cao rag.retrieval.request, rồi thêm stage cho lexical search, vector search, fusion và reranking. Giữ operation name và tag có số lượng hữu hạn như vector, lexical hoặc hybrid.

## 12. Cấu hình Spring Boot Actuator và Prometheus

Spring Boot Actuator cung cấp endpoint và auto-configuration cho observability. Để export metrics sang Prometheus, ứng dụng thường cần Actuator cùng registry Prometheus phù hợp với phiên bản dependency đang dùng.

Ví dụ Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Cấu hình endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus

  endpoint:
    health:
      probes:
        enabled: true

  metrics:
    tags:
      application: spring-ai-embeddings
~~~

Sau khi chạy ứng dụng, có thể kiểm tra:

- /actuator/health
- /actuator/metrics
- /actuator/prometheus

Không expose endpoint quản trị ra Internet công khai. Hãy giới hạn bằng network policy, authentication và cấu hình exposure theo môi trường.

### 12.1. Kiểm tra metric của VectorStore

Sau khi chạy một số thao tác add và query, tìm các series có tiền tố:

~~~text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
db_vector_client_operation_active_count
~~~

Tên series và label cụ thể phụ thuộc registry, convention và phiên bản. Kiểm tra trực tiếp endpoint Prometheus thay vì giả định mọi metric luôn có mặt.

### 12.2. Bật histogram để tính percentile

Timer count/sum có thể tính average latency nhưng không đủ để tính p95/p99 chính xác. Nếu cần histogram buckets, cấu hình distribution phù hợp:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        db.vector.client.operation: true
        gen_ai.client.operation: true
~~~

Sau đó Prometheus có thể tính histogram quantile nếu registry xuất bucket series. Hãy kiểm tra tên metric và bucket thực tế trước khi tạo dashboard.

## 13. Cấu hình tracing với OpenTelemetry và OTLP

Spring Boot hỗ trợ Micrometer Tracing với các tracer phổ biến, trong đó có OpenTelemetry qua OTLP và Brave với Zipkin.

Với Spring Boot 4.2, starter OpenTelemetry được tài liệu Spring Boot sử dụng là:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-opentelemetry")
}
~~~

Tên starter và cấu hình có thể khác giữa các major version. Hãy dùng dependency management/BOM của dự án và tài liệu đúng phiên bản Spring Boot.

Ví dụ cấu hình gửi trace tới OpenTelemetry Collector:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1

  opentelemetry:
    otlp:
      endpoint: http://otel-collector:4318
      compression: gzip

    resource-attributes:
      service.name: spring-ai-embeddings
      deployment.environment: production
~~~

Collector có thể nhận OTLP rồi chuyển trace tới Jaeger, Tempo hoặc nền tảng observability khác.

Sampling probability 0.1 có nghĩa lấy mẫu khoảng 10% trace theo cấu hình sampler tương ứng. Đây là giá trị minh họa. Môi trường development có thể dùng tỷ lệ cao hơn; production cần cân bằng khả năng điều tra với chi phí và lượng dữ liệu xuất.

## 14. Truyền trace context qua HTTP, thread và reactive pipeline

Trace chỉ hữu ích nếu các span vẫn thuộc cùng một trace. Khi ứng dụng gọi service khác hoặc chuyển công việc sang thread khác, context phải được truyền đúng.

### 14.1. HTTP client

Với Spring Boot, nên dùng RestClient.Builder hoặc WebClient.Builder đã được auto-configure để tự động truyền trace context qua network.

Nếu tự tạo client độc lập mà không dùng builder được cấu hình, trace propagation có thể không hoạt động.

### 14.2. @Async và executor

ThreadLocal không tự động được khôi phục trên mọi thread mới. Với AsyncTaskExecutor auto-configured, có thể bật context propagation theo cấu hình Spring Boot phù hợp.

Nếu tự cấu hình executor, có thể đăng ký ContextPropagatingTaskDecorator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
public class ObservabilityTaskConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
~~~

Decorator giúp truyền observation context qua task execution. Cần kiểm tra executor thực tế có sử dụng decorator hay không.

### 14.3. Reactor

Trong reactive pipeline, ThreadLocal không tự động được khôi phục trong mọi operator. Spring Boot có cấu hình context propagation cho Reactor; có thể bật automatic mode bằng:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

Không nên chỉ thấy một trace ID trong HTTP request rồi mặc định mọi span trong asynchronous pipeline đều được nối đúng. Hãy kiểm tra trace trên backend bằng một request thực tế.

## 15. Correlate logs với trace

Khi Micrometer Tracing được cấu hình, Spring Boot có thể đưa traceId và spanId vào MDC. Log có correlation ID giúp chuyển từ một lỗi trong log sang trace tương ứng.

Ví dụ log:

~~~text
INFO  [spring-ai-embeddings, traceId=8a1..., spanId=12b...] batch ingestion completed
ERROR [spring-ai-embeddings, traceId=8a1..., spanId=98c...] vector store query timed out
~~~

Không cần ghi toàn bộ nội dung Document hoặc query để debug. Thường chỉ cần:

- Trace ID và span ID.
- Job ID hoặc batch ID đã được kiểm soát.
- Operation name.
- Provider và model alias.
- Số Document/chunk.
- Thời gian xử lý.
- Error category.
- Retry count.

Khi tra cứu, tìm trace ID từ log rồi mở trace để xem các span con. Nếu trace không tồn tại, kiểm tra sampling, exporter, context propagation và thời điểm log được phát ra.

## 16. Cardinality: tránh tạo quá nhiều time series

Cardinality là số lượng tổ hợp tag khác nhau của một metric. Mỗi tổ hợp có thể tạo một time series riêng, tiêu thụ bộ nhớ và tài nguyên của metrics backend.

### 16.1. Low-cardinality tags

Các giá trị thường có số lượng hữu hạn:

- operation: add, upsert, delete, query.
- provider: openai, ollama, mistral.
- source.type: pdf, markdown, html, other.
- outcome: success, error.
- retrieval.mode: vector, lexical, hybrid.
- environment: dev, staging, production.

Những giá trị này phù hợp để phân nhóm metrics nếu số lượng được kiểm soát.

### 16.2. High-cardinality values

Tránh đưa các giá trị sau vào metric tags:

- userId.
- tenantId nếu số tenant lớn.
- requestId.
- traceId.
- documentId.
- chunkId.
- source URL hoặc file path.
- query text.
- raw exception message.

Nếu cần những giá trị này để điều tra một request, hãy cân nhắc trace attributes hoặc structured logs theo chính sách dữ liệu. High-cardinality trong trace vẫn làm tăng chi phí lưu trữ và có thể chứa thông tin nhạy cảm; không phải cứ chuyển khỏi metrics là an toàn tuyệt đối.

### 16.3. Phân biệt low/high cardinality trong Observation

Micrometer Observation có hai loại key-value:

- lowCardinalityKeyValue: có thể được đưa vào metrics và traces.
- highCardinalityKeyValue: chỉ được đưa vào traces.

Chọn sai loại có thể làm bùng nổ số time series. Trước khi thêm tag mới, hãy ước lượng số giá trị khác nhau và xem nó có thực sự giúp chẩn đoán hay không.

## 17. Bảo vệ nội dung truy vấn, Document và metadata

Trong hệ thống RAG, nội dung query và Document có thể chứa dữ liệu khách hàng, thông tin nội bộ, hợp đồng hoặc dữ liệu cá nhân.

Spring AI không xuất prompt/completion hoặc vector query response content mặc định trong các cấu hình quan sát được tài liệu hóa. Một số property cho phép bật log hoặc đưa response content vào observation; chỉ bật khi có mục đích rõ ràng và chính sách lưu trữ phù hợp.

Ví dụ:

- spring.ai.vectorstore.observations.log-query-response mặc định false.
- spring.ai.chat.observations.log-prompt mặc định false.
- spring.ai.chat.observations.log-completion mặc định false.

Các property cụ thể thay đổi theo component và phiên bản. Trước khi bật, cần xác định ai có quyền xem trace/log, dữ liệu được lưu ở đâu, retention bao lâu và có được gửi ra ngoài tổ chức hay không.

Không đưa raw query, full document text, embedding payload hoặc secret vào metric labels. Nếu cần debug nội dung, dùng dữ liệu giả lập hoặc môi trường kiểm thử có kiểm soát.

## 18. Sampling và chi phí tracing

Nếu trace mọi request ở tải lớn, lượng span có thể tăng nhanh. Sampling giúp giới hạn lượng trace gửi về backend.

Một số cách tiếp cận:

- Development: sampling cao để dễ debug.
- Staging: sampling cao trong thời gian kiểm thử, giảm khi tải lớn.
- Production: sampling theo tỷ lệ phù hợp với QPS và ngân sách.
- Error-focused sampling: giữ lại trace lỗi hoặc trace chậm nếu hạ tầng hỗ trợ tail sampling.
- Diagnostic window: tăng sampling tạm thời khi điều tra incident, sau đó đưa về mức bình thường.

Spring Boot hiện đặt mặc định sampling probability 10% trong tài liệu tracing. Cấu hình thực tế có thể bị thay đổi bởi sampler hoặc parent-based sampling. Nếu dùng collector tail sampling, phải bảo đảm tất cả span của một trace được định tuyến tới cùng collector pipeline để quyết định lấy mẫu nhất quán.

Metrics thường được thu liên tục với chi phí thấp hơn trace chi tiết. Không nên giảm metrics chỉ để tiết kiệm trace storage; hãy chọn sampling cho traces và retention cho từng loại tín hiệu.

## 19. Dashboard cho pipeline embeddings–vector

Một dashboard vận hành có thể chia thành các hàng:

### 19.1. Tổng quan

- API request rate.
- Retrieval request rate.
- Ingestion jobs active.
- Error rate.
- End-to-end p95/p99.
- Số batch đang chờ.

### 19.2. Embedding provider

- Request count theo provider/model.
- Latency p50/p95/p99.
- Token usage.
- Active request count.
- Rate limit và timeout count.
- Retry rate.

### 19.3. VectorStore

- Add/upsert/delete/query count.
- Query latency.
- Write latency.
- Active operation count.
- Error rate theo operation và provider.
- Connection pool active/idle/pending nếu backend JDBC.

### 19.4. Ingestion

- Source read throughput.
- Chunk count.
- Batch size distribution.
- Queue depth.
- Writer concurrency.
- Batch failure và retry.
- Thời gian từ source read đến vector persisted.

### 19.5. Retrieval quality

- Recall@k và Precision@k từ evaluation job.
- Query không có kết quả.
- Duplicate rate.
- Filter violation count.
- Reranker latency.
- Context token estimate.

Không nên đặt tất cả metrics lên một dashboard duy nhất. Tách dashboard theo vai trò người vận hành và câu hỏi cần trả lời.

## 20. Alert và SLO

Alert nên phản ánh tác động tới người dùng hoặc tiến trình ingestion.

Ví dụ các điều kiện cần cảnh báo:

- Retrieval p95 vượt SLO liên tục.
- VectorStore query error rate tăng.
- Embedding provider rate limit tăng đột biến.
- Ingestion queue tăng liên tục và không giảm.
- Batch failure rate vượt ngưỡng.
- Active vector operations tăng cao nhưng completed operations không tăng.
- JDBC pool pending threads tăng kéo dài.
- Database connection timeout xuất hiện.
- Trace exporter bị lỗi hoặc collector không nhận dữ liệu.
- Metrics endpoint mất dữ liệu trong khi ứng dụng vẫn phục vụ request.

SLO nên được xác định từ yêu cầu sản phẩm. Ví dụ retrieval p95 dưới 800 ms là một mục tiêu minh họa, không phải ngưỡng mặc định cho mọi hệ thống.

Dùng cửa sổ thời gian và burn-rate alert để tránh cảnh báo do một spike ngắn. Với ingestion batch, có thể đặt SLO theo thời gian hoàn tất job hoặc tỷ lệ batch hoàn thành.

## 21. PromQL mẫu

Các truy vấn dưới đây minh họa cách phân tích metric khi Prometheus đã scrape endpoint và metric series tương ứng tồn tại.

### 21.1. Số vector operation mỗi giây

~~~promql
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

### 21.2. Average latency của VectorStore

~~~promql
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_operation_name, db_system) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

### 21.3. p95 latency khi histogram được bật

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_operation_name, db_system) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
~~~

Nếu registry không xuất bucket series, truy vấn histogram_quantile sẽ không có dữ liệu. Hãy xác minh histogram configuration và tên series thực tế.

### 21.4. Embedding operation rate

~~~promql
sum by (gen_ai_system, gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count[5m])
)
~~~

Tên label thực tế phụ thuộc convention và registry. Kiểm tra endpoint Prometheus để điều chỉnh selector.

## 22. Quy trình điều tra một request chậm

Khi người dùng báo truy vấn chậm:

1. Tìm request trong log bằng trace ID hoặc correlation ID.
2. Mở trace và xem span nào chiếm phần lớn thời gian.
3. Nếu embedding span chậm, kiểm tra provider latency, rate limit, token count và retry.
4. Nếu vector query chậm, kiểm tra DB metrics, connection pool, index, filter selectivity và query plan.
5. Nếu reranking chậm, kiểm tra số candidate, model latency và concurrency.
6. Nếu tổng thời gian cao nhưng từng span ngắn, kiểm tra queue wait, context propagation và thời gian chờ giữa các stage.
7. So sánh với metrics cùng thời điểm để biết đây là lỗi riêng lẻ hay xu hướng toàn hệ thống.
8. Ghi nhận nguyên nhân và điều chỉnh alert/dashboard nếu thiếu tín hiệu cần thiết.

Với ingestion chậm, kiểm tra theo thứ tự source read, parse, chunk, embedding, VectorStore write, queue depth và database resource. Đừng tăng concurrency trước khi xác định stage đang bão hòa.

## 23. Những lỗi observability thường gặp

### 23.1. Có Actuator nhưng không có metrics backend

Actuator cung cấp endpoint và tích hợp; cần registry/exporter phù hợp để gửi metrics đến Prometheus hoặc backend khác.

### 23.2. Không có trace của EmbeddingModel

Có thể provider implementation chưa được instrument ở phiên bản Spring AI đang dùng. Kiểm tra coverage; nếu cần, thêm custom Observation quanh provider adapter.

### 23.3. Trace bị đứt khi chạy async

Context có thể bị mất khi chuyển thread hoặc reactive operator. Kiểm tra ContextPropagatingTaskDecorator và cấu hình context propagation.

### 23.4. Metric không xuất hiện

Kiểm tra operation đã chạy chưa, registry đã được cấu hình chưa, endpoint đã expose chưa và tên metric đã được chuyển đổi theo Prometheus convention chưa.

### 23.5. p95 không có dữ liệu

Timer count/sum không tự cung cấp histogram buckets. Cần bật histogram hoặc percentile phù hợp và xác nhận backend đã scrape bucket series.

### 23.6. Duplicate observations

Nếu một method đã được Spring MVC, repository hoặc provider instrument mà ứng dụng lại thêm @Observed/@Timed, có thể xuất hiện hai observations cho cùng operation. Hãy chọn một instrumentation boundary rõ ràng.

### 23.7. Cardinality tăng nhanh

Tag bằng request ID, document ID, tenant ID hoặc raw query sẽ tạo nhiều time series. Chuyển những thuộc tính cần điều tra sang trace/log phù hợp và giữ metric tags ở tập hữu hạn.

### 23.8. Trace backend quá tải

Sampling quá cao, span chứa quá nhiều attributes hoặc export batch không phù hợp có thể làm tăng chi phí và mất trace. Theo dõi exporter queue, collector health và dropped spans.

## 24. Checklist triển khai production

- [ ] Có Actuator và registry/exporter metrics phù hợp.
- [ ] Endpoint metrics chỉ được expose trong phạm vi được bảo vệ.
- [ ] Đã xác minh Spring AI observations cho EmbeddingModel provider đang dùng.
- [ ] Đã kiểm tra VectorStore observations cho add/upsert/delete/query.
- [ ] Có custom observations cho parsing, chunking và orchestration.
- [ ] Không instrument trùng cùng một operation nếu framework đã tự instrument.
- [ ] Có metrics throughput, latency, error, retry và queue depth.
- [ ] Có dashboard riêng cho embedding provider, VectorStore, ingestion và retrieval.
- [ ] Có trace từ HTTP request qua embedding và vector query.
- [ ] Trace context được truyền qua HTTP, async executor và reactive pipeline.
- [ ] Log có traceId/spanId hoặc correlation ID.
- [ ] Low-cardinality tags có tập giá trị hữu hạn.
- [ ] Không dùng userId, documentId, requestId hoặc raw query làm metric labels.
- [ ] Nội dung prompt, query và response không được export ngoài ý muốn.
- [ ] Đã cấu hình sampling và retention phù hợp với tải.
- [ ] Có alert cho latency, error rate, queue backlog, pool saturation và exporter failure.
- [ ] Đã kiểm tra metrics endpoint và trace backend bằng một request thật.
- [ ] Đã kiểm thử lỗi provider, timeout database và mất context qua async.
- [ ] Có quy trình điều tra incident dựa trên trace, metrics và logs.

## 25. Ghi nhớ

- Observability gồm logs, metrics và traces; mỗi tín hiệu trả lời một nhóm câu hỏi khác nhau.
- Spring Boot dùng Micrometer Observation và ObservationRegistry để tạo metrics cùng traces.
- Spring AI instrument các operation của VectorStore như add, upsert, delete và query.
- EmbeddingModel observations phụ thuộc provider và phiên bản; tài liệu Spring AI 2.1.0 hiện hành nêu Mistral AI, Ollama và OpenAI.
- Dùng Counter cho số sự kiện, Timer cho thời gian, Gauge cho trạng thái tức thời và Distribution Summary cho phân phối kích thước.
- Low-cardinality tags có thể đi vào metrics; high-cardinality values chỉ nên dùng có kiểm soát trong traces/logs.
- Không đưa raw query, document content, user ID hoặc chunk ID vào metric labels.
- Custom Observation phù hợp cho parsing, chunking, ingestion orchestration, hybrid fusion và reranking.
- Trace context cần được truyền qua HTTP client, async executor và reactive pipeline.
- Prometheus histogram cần được cấu hình nếu muốn tính p95/p99 bằng histogram_quantile.
- Sampling, retention và span attributes cần được điều chỉnh theo tải và chính sách dữ liệu.
- Kết hợp dashboard, alert và trace để tìm bottleneck từ embedding provider đến vector database.

## Tài liệu tham khảo

- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot Reference – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Framework – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Micrometer Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing Documentation](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/)
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/)

Tên metric, observation key, provider coverage và cấu hình exporter thay đổi theo phiên bản Spring AI/Spring Boot. Hãy kiểm tra đúng BOM của dự án và xác minh các series thực tế trước khi xây dashboard production.

