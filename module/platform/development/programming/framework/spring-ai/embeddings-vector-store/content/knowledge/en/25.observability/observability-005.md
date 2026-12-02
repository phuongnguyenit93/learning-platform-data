# Chọn nhãn đo lường có số lượng giá trị hữu hạn và che dữ liệu nhạy cảm

Metrics giúp trả lời những câu hỏi như hệ thống đang xử lý bao nhiêu truy vấn, tỷ lệ lỗi là bao nhiêu và độ trễ p95 thay đổi thế nào. Nhưng mỗi tổ hợp nhãn (label/tag) của một metric có thể tạo thêm một time series. Nếu gắn user ID, request ID, URL đầy đủ hoặc nội dung câu hỏi vào nhãn, số time series có thể tăng theo số người dùng và số request. Hệ quả là ứng dụng tốn bộ nhớ để giữ meter, hệ thống monitoring tốn tài nguyên lưu trữ và truy vấn, còn dữ liệu nhạy cảm có thể bị sao chép vào nhiều nơi.

Trong ứng dụng Spring AI, vấn đề này cần được xử lý ở cả ba tín hiệu observability: metrics, traces và logs. Spring AI đã phân loại low-cardinality keys để đưa vào metrics và high-cardinality keys để dùng trong traces. Tuy nhiên, một thuộc tính có cardinality cao vẫn có thể chứa prompt, câu hỏi truy xuất, bộ lọc tenant hoặc nội dung tài liệu. Việc nó chỉ nằm trong trace không làm nó trở nên an toàn.

Bài học này trình bày cách chọn nhãn hữu hạn, chuẩn hóa giá trị đầu vào, sử dụng Micrometer MeterFilter, cấu hình Spring AI observability và loại bỏ dữ liệu nhạy cảm trước khi telemetry rời khỏi ứng dụng.

## 1. Cardinality của metric là gì?

Cardinality là số lượng giá trị khác nhau mà một thuộc tính có thể nhận. Với metrics, điều quan trọng là số tổ hợp nhãn duy nhất của một metric.

Ví dụ:

~~~text
vector.search.requests{
  backend="pgvector",
  operation="query",
  outcome="success"
}
~~~

Các giá trị backend, operation và outcome có thể được giới hạn bằng một danh sách nhỏ. Mỗi tổ hợp nhãn tạo ra một time series riêng.

Ngược lại:

~~~text
vector.search.requests{
  user_id="user-928374",
  request_id="f5b2...",
  query="làm sao khôi phục chỉ mục?"
}
~~~

Các giá trị này thay đổi gần như theo từng request. Nếu có một triệu request khác nhau, metric có thể phát sinh số lượng series rất lớn.

### 1.1. Vì sao số nhãn nhân lên?

Số tổ hợp nhãn tối đa gần bằng tích số giá trị của từng nhãn:

\[
N_{\text{series}} \approx \prod_{i=1}^{n} |V_i|
\]

Trong đó V_i là tập giá trị có thể có của nhãn thứ i. Ví dụ một metric có:

- backend: 4 giá trị.
- operation: 4 giá trị.
- outcome: 3 giá trị.
- environment: 3 giá trị.

Tối đa có 4 × 4 × 3 × 3 = 144 tổ hợp cho mỗi instance trước khi tính các chiều khác. Nếu thêm tenant_id với 50.000 giá trị, số tổ hợp lý thuyết thành 7,2 triệu. Histogram còn tạo nhiều series cho từng bucket, cộng thêm series sum và count.

Cardinality thực tế phụ thuộc vào tổ hợp xuất hiện, số instance, số metric và loại metric. Công thức trên giúp nhận diện chiều nào có thể làm số series tăng theo cấp số nhân.

Prometheus khuyến nghị giữ cardinality của phần lớn metric dưới 10; metric có cardinality vượt 100 hoặc có khả năng tăng đến mức đó cần được xem xét lại. Đây là hướng dẫn thực hành, không phải giới hạn cứng cho mọi hệ thống. Hãy tính cả chi phí của toàn bộ hệ thống và số instance.

## 2. Phân biệt low-cardinality và high-cardinality

| Loại | Ví dụ | Dùng ở đâu |
|---|---|---|
| Low cardinality | HTTP method, status family, operation, backend, environment | Metrics và traces |
| High cardinality | user ID, request ID, trace ID, conversation ID, document ID, URL có ID | Traces hoặc logs có kiểm soát |
| Nội dung nhạy cảm | API key, email, prompt, completion, câu hỏi RAG, tài liệu truy xuất | Không thu thập mặc định; chỉ thu thập sau khi có mục đích, lọc và kiểm soát phù hợp |

Low-cardinality không đồng nghĩa với dữ liệu không nhạy cảm. Ví dụ, customer_tier=enterprise có cardinality thấp nhưng vẫn có thể là dữ liệu kinh doanh cần bảo vệ. Ngược lại, một trace_id có cardinality cao nhưng không nhất thiết là PII. Cần đánh giá cả hai trục: số lượng giá trị và mức độ nhạy cảm.

### 2.1. Nhãn phù hợp cho vector search

| Thuộc tính | Giá trị nên dùng | Không nên dùng làm metric label |
|---|---|---|
| Backend | pg_vector, qdrant, milvus | Endpoint URL chứa hostname/tenant động |
| Operation | query, add, upsert, delete | Tên method được tạo từ input |
| Outcome | success, empty, timeout, error | Exception message nguyên văn |
| HTTP route | /api/knowledge/{id} | /api/knowledge/839201 |
| Status | 2xx, 4xx, 5xx hoặc status code có giới hạn | Nội dung response |
| Model | Alias được quản trị như embedding-default | Model name do request tự chọn không kiểm soát |
| Kích thước Top K | 1-5, 6-10, 11-20, >20 | Giá trị tự do nếu API cho phép mọi số nguyên |
| Similarity threshold | 0.0-0.4, 0.4-0.7, 0.7-0.9, 0.9-1.0 | Giá trị float tùy ý |
| Tenant | Không gắn tenant ID; có thể dùng tier hoặc region hữu hạn nếu có mục đích | Tenant ID, organization ID |
| Tài liệu | Loại nguồn hữu hạn như pdf, html, markdown | Document ID, file path, title |

Các nhãn cần có vocabulary được quản trị. Nếu model, backend hoặc region có thể được cấu hình tùy ý từ API, hãy ánh xạ chúng sang alias đã cho phép trước khi đưa vào metric.

### 2.2. Chuẩn hóa dữ liệu đầu vào

Không đưa giá trị do người dùng cung cấp trực tiếp vào tag. Hãy chuẩn hóa trước:

~~~java
enum SearchOutcome {
    SUCCESS,
    EMPTY,
    TIMEOUT,
    ERROR
}

static String normalizeOutcome(Throwable error, boolean hasResults) {
    if (error instanceof java.util.concurrent.TimeoutException) {
        return SearchOutcome.TIMEOUT.name().toLowerCase();
    }
    if (error != null) {
        return SearchOutcome.ERROR.name().toLowerCase();
    }
    return hasResults
        ? SearchOutcome.SUCCESS.name().toLowerCase()
        : SearchOutcome.EMPTY.name().toLowerCase();
}
~~~

Ví dụ này ánh xạ nhiều exception khác nhau vào một nhóm lỗi hữu hạn. Không dùng error.getMessage() làm tag vì message có thể chứa URL, query, tên tài liệu, ID hoặc nội dung từ upstream.

## 3. Metrics, traces và logs có vai trò khác nhau

~~~mermaid
flowchart TD
    A["Spring AI application"] --> B["Micrometer Observation"]
    B --> C["Metrics: bounded labels"]
    B --> D["Traces: request-level context"]
    A --> E["Structured application logs"]
    C --> F["Prometheus / metrics backend"]
    D --> G["OpenTelemetry Collector"]
    E --> G
    G --> H["Attribute allowlist + redaction"]
    H --> I["Trace / log backend"]
~~~

**Metrics** dùng để tổng hợp xu hướng và cảnh báo. Chúng cần nhãn ít giá trị, ổn định và có thể nhóm/tính toán. Không dùng metric để lưu từng request hoặc từng người dùng.

**Traces** theo dõi một request qua nhiều thành phần. Trace/span ID có cardinality cao và phù hợp để liên kết các bước xử lý. Nhưng trace cũng có thể bị lưu lâu, gửi tới vendor bên ngoài hoặc được nhiều người truy cập. Không gắn prompt, token, email, query content hay tài liệu vào span chỉ vì traces chịu được cardinality cao.

**Logs** lưu sự kiện có cấu trúc để điều tra. Logs có thể chứa nhiều chi tiết hơn metrics, nhưng cần allowlist field, redact trước khi xuất, giới hạn quyền truy cập và retention. Không log toàn bộ object request/response một cách mặc định.

Trace ID nên được dùng để nối log và trace qua context propagation hoặc logging correlation. Không thêm trace ID thành metric label.

## 4. Quy tắc cardinality trong Micrometer Observation

Micrometer Observation phân biệt hai loại key-value:

- lowCardinalityKeyValue: được dùng cho metrics và traces.
- highCardinalityKeyValue: dành cho handler có thể xử lý cardinality cao, điển hình là distributed tracing; không dùng các key này làm metric dimensions.

Ví dụ:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class VectorIngestionTelemetry {

    private final ObservationRegistry observationRegistry;

    public VectorIngestionTelemetry(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void record(
            String backend,
            String operation,
            String outcome,
            String ingestionId,
            Runnable writeOperation) {

        Observation.createNotStarted("vector.ingestion", observationRegistry)
            .lowCardinalityKeyValue("vector.backend", backend)
            .lowCardinalityKeyValue("vector.operation", operation)
            .lowCardinalityKeyValue("result", outcome)
            .highCardinalityKeyValue("ingestion.id", ingestionId)
            .observe(writeOperation::run);
    }
}
~~~

Trong ví dụ, backend, operation và outcome phải được kiểm soát bằng enum/allowlist. ingestionId chỉ là mã tương quan của một lần ingest và được đưa vào high-cardinality key để tra cứu trace. Không thay ingestionId bằng email, tenant ID, tên file hoặc raw document ID nếu không có mục đích hợp lệ.

High-cardinality key không tự động được bảo vệ khỏi rò rỉ dữ liệu. Nếu ingestionId được tạo từ email hoặc số tài khoản, nó vẫn có thể tiết lộ thông tin. Hãy dùng identifier ngẫu nhiên không mang ý nghĩa nghiệp vụ hoặc một mã pseudonymous được quản lý.

## 5. Spring AI đã phân loại các observation như thế nào?

Spring AI 2.1 sử dụng Micrometer để tạo metrics và distributed tracing cho ChatClient, ChatModel, EmbeddingModel, VectorStore và các thành phần được hỗ trợ. Low-cardinality keys được đưa vào metrics và traces; high-cardinality keys chỉ được đưa vào traces.

### 5.1. VectorStore observations

Spring AI tạo observation db.vector.client.operation cho các thao tác query, add, upsert và delete.

| Nhóm | Key | Giá trị/ý nghĩa |
|---|---|---|
| Low cardinality | db.operation.name | add, upsert, delete, query |
| Low cardinality | db.system | pg_vector, qdrant, milvus, elasticsearch, opensearch, ... |
| Low cardinality | spring.ai.kind | vector_store |
| High cardinality | db.collection.name | Tên collection/table |
| High cardinality | db.namespace | Namespace/database đầy đủ |
| High cardinality | db.search.similarity_metric | Metric tìm kiếm |
| High cardinality | db.vector.dimension_count | Dimension của vector |
| High cardinality | db.vector.field_name | Tên field vector |
| High cardinality | db.vector.query.content | Nội dung query |
| High cardinality | db.vector.query.filter | Metadata filter |
| High cardinality | db.vector.query.response.documents | Document được trả về, tùy chọn |
| High cardinality | db.vector.query.similarity_threshold | Ngưỡng similarity |
| High cardinality | db.vector.query.top_k | Số kết quả tối đa |

Các key được Spring AI phân loại high-cardinality không nhất thiết đều có số lượng giá trị vô hạn. Ví dụ dimension hoặc similarity metric có thể có tập giá trị nhỏ. Tuy nhiên, chúng không được mặc định đưa vào metrics theo convention này; nếu cần phân tích theo các chiều đó, hãy xác định rõ vocabulary và tạo metric riêng với nhãn được chuẩn hóa.

Đặc biệt, db.vector.query.content, db.vector.query.filter và db.vector.query.response.documents có thể chứa câu hỏi, thông tin tenant hoặc nội dung tài liệu. Chúng cần được xem là dữ liệu nhạy cảm tiềm tàng.

### 5.2. Chat và tool observations

| Component | Low cardinality | High cardinality hoặc dữ liệu cần kiểm soát |
|---|---|---|
| ChatClient | operation, system, stream flag, kind | conversation ID, advisor list, tool names |
| ChatModel | provider, request model, response model, operation | response ID, request settings, token counts, tool names |
| Tool calling | tool name, tool type, operation | tool call ID, arguments, result, schema, description |
| EmbeddingModel | provider, model, operation | dimension và các thuộc tính request chi tiết |

Tên model có thể phù hợp làm metric dimension nếu tổ chức chỉ cho phép một danh sách model nhỏ. Nếu API nhận model name tùy ý, cần ánh xạ sang alias hoặc loại bỏ giá trị lạ.

## 6. Metric Spring AI và Prometheus

Spring AI vector store observation được xuất thành các series như:

| Metric | Ý nghĩa |
|---|---|
| db_vector_client_operation_seconds_count | Số thao tác vector store đã hoàn tất |
| db_vector_client_operation_seconds_sum | Tổng thời gian thao tác |
| db_vector_client_operation_seconds_max | Thời gian lớn nhất trong cửa sổ thống kê của registry |
| db_vector_client_operation_active_count | Số thao tác đang chạy |

Các tag chính gồm db_operation_name, db_system, spring_ai_kind và tag error do Spring Boot thêm vào timer. Tag error thường mang tên exception class hoặc none khi thành công; hãy giữ tập exception được đưa ra ở mức hữu hạn và tránh đưa exception message vào tag. Các tag này cho phép theo dõi latency theo loại backend và operation mà không phải gắn ID từng request.

Ví dụ PromQL tính số truy vấn vector mỗi giây theo backend:

~~~promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
~~~

Tỷ lệ lỗi theo backend và operation:

~~~promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count{error!="none"}[5m])
)
/
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
~~~

Muốn tính percentile, cần bật histogram bucket cho timer. Ví dụ:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        db.vector.client.operation: true
~~~

Sau đó tính p95 theo backend:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
~~~

Histogram tạo nhiều series hơn timer cơ bản do mỗi tổ hợp nhãn có nhiều bucket. Chỉ bật histogram cho các metric cần percentile và chọn số bucket phù hợp với SLO.

## 7. Đặt giới hạn phòng vệ bằng MeterFilter

Thiết kế nhãn đúng từ đầu là biện pháp chính. MeterFilter là lớp phòng vệ để giới hạn meter hoặc loại bỏ các tag không nên xuất hiện.

Ví dụ cấu hình trong Spring Boot:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> vectorMetricLimits() {
        return registry -> registry.config()
            .meterFilter(MeterFilter.ignoreTags(
                "user_id",
                "request_id",
                "trace_id",
                "email",
                "query",
                "document_id"
            ))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "db.vector.client.operation",
                "db.operation.name",
                4,
                MeterFilter.deny()
            ))
            .meterFilter(MeterFilter.maximumAllowableTags(
                "vector.search",
                "outcome",
                5,
                MeterFilter.deny()
            ));
    }
}
~~~

maximumAllowableTags giới hạn số giá trị khác nhau của một tag cho các meter khớp prefix. Khi vượt ngưỡng, filter được truyền vào (ở đây là MeterFilter.deny()) sẽ quyết định meter mới bị từ chối. Hãy điều chỉnh prefix, tag key và ngưỡng theo tên metric thật của ứng dụng.

Một số lưu ý:

- ignoreTags loại tag khỏi meter ID; nó không xóa dữ liệu đã ghi vào logs hoặc traces.
- maximumAllowableTags là giới hạn bảo vệ, không thay thế việc chuẩn hóa tag ở nơi tạo metric.
- maximumAllowableMetrics có thể giới hạn tổng số meter trong registry nhưng có thể làm mất metric hữu ích nếu cấu hình quá thấp.
- MeterFilter hoạt động theo thứ tự được đăng ký; cần kiểm tra các filter khác trong ứng dụng.
- Không dùng filter để âm thầm bỏ qua sự cố cardinality trong thời gian dài. Hãy phát hiện và sửa nguồn tạo tag động.

Micrometer cũng có HighCardinalityTagsDetector để phát hiện nhiều meter cùng tên, là dấu hiệu có thể tồn tại tag cardinality cao. Công cụ này hữu ích trong test hoặc môi trường vận hành; nó không phát hiện trường hợp tên metric bị tạo động theo giá trị.

## 8. Chuẩn hóa route, model, lỗi và filter

### 8.1. Dùng route template thay cho URL đầy đủ

Không gắn URL sau khi thay path variable:

~~~text
/api/documents/9f5d2a/search
/api/documents/2c8a10/search
~~~

Hãy dùng route template:

~~~text
/api/documents/{documentId}/search
~~~

Nếu framework đã cung cấp route pattern, dùng giá trị đó. Với request không khớp route đã biết, ánh xạ thành OTHER thay vì giữ nguyên URI.

### 8.2. Dùng model alias

Thay vì nhận bất kỳ chuỗi model nào để làm metric tag:

~~~java
static String modelMetricLabel(String requestedModel) {
    return switch (requestedModel) {
        case "embedding-prod-v1" -> "embedding-default";
        case "embedding-prod-v2" -> "embedding-next";
        default -> "other";
    };
}
~~~

Alias giúp thay model vật lý mà dashboard vẫn ổn định. Giá trị other cũng giúp phát hiện request dùng model ngoài allowlist.

### 8.3. Phân loại lỗi thay cho message

| Lỗi thực tế | Metric label |
|---|---|
| Connect timeout | timeout |
| Rate limit từ provider | rate_limited |
| Authentication failure | auth |
| Invalid request | invalid_request |
| Backend unavailable | unavailable |
| Lỗi chưa phân loại | other |

Không đưa stack trace, exception message, URL upstream hoặc response body vào label. Chi tiết lỗi có thể được ghi trong log đã redact và gắn với trace ID ngẫu nhiên.

### 8.4. Gom nhóm giá trị số

Nếu cần phân tích theo top_k, không nhất thiết phải dùng mọi số nguyên. Có thể gom thành các bucket:

~~~java
static String topKBucket(int topK) {
    if (topK <= 5) return "1-5";
    if (topK <= 10) return "6-10";
    if (topK <= 20) return "11-20";
    return "gt-20";
}
~~~

Với similarity threshold, có thể dùng bucket cố định hoặc histogram thay vì tạo một label cho từng số thực.

Metadata filter có thể chứa tenant ID, email, quyền truy cập hoặc nội dung nghiệp vụ. Metric chỉ nên ghi loại filter hoặc số lượng điều kiện:

~~~text
filter_kind = "tenant_and_status"
filter_complexity = "3-5"
~~~

Không ghi nguyên chuỗi filter hoặc giá trị của từng điều kiện vào metric.

## 9. Che dữ liệu nhạy cảm trong Spring AI

Spring AI tắt mặc định nhiều tùy chọn xuất nội dung vì prompt, completion, tool arguments, tool result và vector search response có thể chứa dữ liệu riêng tư.

Ví dụ cấu hình rõ ràng:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

Các property trên tương ứng với ChatClient, ChatModel, tool calling và VectorStore. Giá trị mặc định của các cờ nội dung này là false; khai báo rõ trong cấu hình giúp reviewer nhận ra chủ đích bảo vệ dữ liệu.

Spring AI có các property riêng cho image prompt, text-to-speech text và transcription transcript. Khi bật chúng để debug, cần đánh giá dữ liệu đầu vào/đầu ra có thể chứa PII hoặc thông tin bí mật hay không. Không nên bật logging toàn bộ payload trong production chỉ để xử lý một lỗi khó tái hiện.

### 9.1. Phân loại dữ liệu trước khi ghi telemetry

| Dữ liệu | Xử lý mặc định đề xuất |
|---|---|
| API key, access token, password, cookie | Không ghi; xóa khỏi header/body nếu instrumentation thu thập |
| Email, số điện thoại, địa chỉ, user name | Không ghi; nếu thật sự cần liên kết thì dùng mã pseudonymous được quản lý |
| Prompt, completion, câu hỏi RAG | Không ghi nội dung; lưu độ dài/token count hoặc nhóm loại request |
| Nội dung tài liệu và chunk | Không ghi; dùng document type, chunk count hoặc content hash có kiểm soát |
| Tool arguments và result | Không ghi nội dung; chỉ ghi tool name, type, outcome và duration |
| Tenant ID, conversation ID, request ID | Không đưa vào metric labels; chỉ giữ trace correlation ID ngẫu nhiên khi cần |
| Exception message | Phân loại thành error category; chi tiết log phải được sanitize |
| Model/provider/operation | Cho phép nếu thuộc allowlist và không chứa dữ liệu tenant |

Hash một ID không luôn làm nó vô danh. ID số hoặc email có không gian giá trị dễ đoán có thể bị dò ngược bằng dictionary. Nếu cần tương quan ổn định, cân nhắc HMAC với secret được quản lý, giới hạn nơi truy cập và thời hạn lưu. Nếu không cần tương quan, xóa hẳn giá trị là lựa chọn an toàn hơn.

## 10. Redact telemetry tại OpenTelemetry Collector

Lọc ngay tại ứng dụng là lớp đầu tiên. Collector có thể bổ sung lớp bảo vệ thứ hai trước khi gửi telemetry tới backend.

Ví dụ dùng attributes processor để xóa các thuộc tính nhạy cảm và redaction processor để chỉ cho phép các key đã duyệt:

~~~yaml
processors:
  attributes/scrub:
    actions:
      - key: authorization
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: user.id
        action: delete
      - key: db.vector.query.content
        action: delete
      - key: db.vector.query.filter
        action: delete
      - key: db.vector.query.response.documents
        action: delete
      - key: spring.ai.tool.call.arguments
        action: delete
      - key: spring.ai.tool.call.result
        action: delete

  redaction/safe:
    allow_all_keys: false
    allowed_keys:
      - db.system
      - db.operation.name
      - spring.ai.kind
      - gen_ai.system
      - gen_ai.operation.name
      - http.request.method
      - http.response.status_code
    blocked_key_patterns:
      - ".*(password|secret|token|authorization|email|prompt|completion|content|query).*"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/scrub, redaction/safe, batch]
      exporters: [otlp]
~~~

Đây là cấu hình minh họa cho pipeline traces. allowed_keys cần được điều chỉnh để giữ các resource/span attributes hợp lệ mà hệ thống thực sự cần; với allowlist rỗng, redaction processor sẽ loại tất cả span attributes. Trong OpenTelemetry Collector Contrib hiện tại, mức ổn định của redaction processor khác nhau theo signal (traces beta, logs/metrics alpha); xác nhận Collector distribution đang dùng có các processor này và đọc tài liệu đúng phiên bản trước khi triển khai.

attributes processor hỗ trợ xóa hoặc hash thuộc tính cụ thể. redaction processor có allowlist và pattern để che thuộc tính; mức ổn định của processor có thể khác nhau theo signal và phiên bản Collector. Hãy kiểm tra compatibility cho traces, logs và metrics riêng biệt.

Collector chỉ có thể xử lý telemetry mà nó nhận được. Nếu ứng dụng đã ghi prompt vào file log cục bộ hoặc gửi sang một exporter khác trước khi Collector lọc, dữ liệu vẫn có thể rò rỉ. Hãy sanitize trước khi tạo log/span và áp dụng collector như defense-in-depth.

## 11. Ghi log có cấu trúc và tương quan an toàn

Ví dụ log phù hợp:

~~~json
{
  "event": "vector_search_completed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "backend": "pg_vector",
  "operation": "query",
  "outcome": "success",
  "duration_ms": 42,
  "result_count": 5,
  "top_k_bucket": "1-5"
}
~~~

Log này hỗ trợ điều tra theo trace và backend mà không lưu query text hoặc tài liệu được trả về. Trace ID cần được sinh bởi tracing context, không phải email hay ID nghiệp vụ.

Không nên ghi:

~~~json
{
  "user_email": "person@example.com",
  "authorization": "Bearer eyJ...",
  "query": "Hồ sơ lương của nhân viên A là bao nhiêu?",
  "retrieved_document": "Nội dung hồ sơ nhân sự..."
}
~~~

Nếu cần xem nội dung để tái hiện lỗi, hãy tạo quy trình debug riêng với dữ liệu synthetic hoặc đã được phê duyệt, giới hạn người truy cập và thời hạn lưu. Không biến telemetry production thành kho lưu prompt và tài liệu.

## 12. Kiểm soát cardinality theo ngân sách

Hãy lập ngân sách cardinality cho mỗi metric quan trọng trước khi thêm tag mới.

Ví dụ metric vector.search.duration:

| Label | Số giá trị dự kiến |
|---|---:|
| backend | 4 |
| operation | 1 |
| outcome | 4 |
| environment | 3 |
| Tổng tổ hợp tối đa | 48 |

Nếu histogram có 12 bucket cộng sum và count, số series sẽ cao hơn nhiều so với 48. Nếu metric có thêm instance label do Prometheus scrape, mỗi instance tiếp tục nhân số series. Khi đánh giá, tính cả labels được thêm bởi framework, exporter và target discovery.

Quy trình đề xuất:

1. Liệt kê metric cần có và câu hỏi vận hành mà metric phải trả lời.
2. Với mỗi tag, ghi rõ vocabulary, nguồn tạo giá trị và cardinality tối đa dự kiến.
3. Loại tag trùng thông tin hoặc không hỗ trợ một truy vấn/dashboard/alert cụ thể.
4. Dùng histogram cho latency và counter cho số lần xảy ra; không tạo một metric name cho từng trạng thái.
5. Kiểm tra số series trong môi trường staging khi chạy dữ liệu có nhiều tenant/request.
6. Đặt cảnh báo cho meter count tăng bất thường và kiểm tra dashboard cardinality của backend.
7. Đánh giá lại ngân sách khi thêm provider, model, region hoặc tenant tier.

Không cần ép tất cả metric có đúng một nhãn. Nhiều metric không cần label nào; một số metric có thể có vài nhãn hữu ích. Mục tiêu là mỗi chiều phải có giá trị vận hành rõ ràng và giới hạn được.

## 13. Kiểm thử để phát hiện nhãn động và dữ liệu nhạy cảm

Nên có test instrumentation để phát hiện regression khi thêm tag mới.

### 13.1. Kiểm tra tag có vocabulary hữu hạn

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import org.junit.jupiter.api.Test;

class MetricLabelPolicyTest {

    @Test
    void backendLabelMustBeAllowlisted() {
        Set<String> allowed = Set.of(
            "pg_vector", "qdrant", "milvus", "elasticsearch", "other"
        );

        assertThat(metricBackendLabel("pg_vector")).isIn(allowed);
        assertThat(metricBackendLabel("tenant-9823")).isEqualTo("other");
    }

    private String metricBackendLabel(String rawValue) {
        return switch (rawValue) {
            case "pg_vector", "qdrant", "milvus", "elasticsearch" -> rawValue;
            default -> "other";
        };
    }
}
~~~

### 13.2. Kiểm tra meter count không tăng theo request ID

Với SimpleMeterRegistry, tạo nhiều request giả lập khác nhau và xác minh số meter vẫn nằm trong ngân sách. Test này cần gọi cùng code instrumentation của ứng dụng, không chỉ test một hàm normalize riêng.

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

for (int i = 0; i < 1_000; i++) {
    String outcome = "success";
    registry.counter(
        "vector.search.requests",
        "backend", "pg_vector",
        "operation", "query",
        "outcome", outcome
    ).increment();
}

assertThat(registry.getMeters()).hasSize(1);
~~~

### 13.3. Kiểm tra không có secret hoặc nội dung trong telemetry

- Gửi request thử có token, email và chuỗi canary trong prompt.
- Thu trace/log/metric xuất ra trong test.
- Xác nhận metric chỉ có các label đã cho phép.
- Xác nhận span và log không chứa canary hoặc credential.
- Xác nhận redaction hoạt động trước exporter tới backend.
- Kiểm tra lỗi và exception path, vì payload nhạy cảm có thể xuất hiện trong error message.

Không chỉ kiểm tra happy path. Các lỗi HTTP, retry, timeout, tool calling và query filter thường là nơi dữ liệu đầu vào bị đưa vào message hoặc span attributes.

## 14. Các sai lầm thường gặp

- **Đưa user ID vào metric tag:** mỗi người dùng có thể tạo series riêng. Dùng nhóm plan/region hữu hạn nếu thực sự cần.
- **Đưa request ID hoặc trace ID vào metric:** dùng tracing context để liên kết; không tạo metric series theo request.
- **Dùng URL đầy đủ:** route chứa path variable và query string tạo giá trị động. Dùng route template.
- **Đưa query/prompt vào trace để tiện debug:** trace vẫn có thể lộ dữ liệu nhạy cảm. Mặc định không thu thập nội dung.
- **Cho rằng high-cardinality key là an toàn:** phân loại cardinality không phải phân loại privacy. Cần đánh giá cả hai.
- **Hash email rồi coi là vô danh:** hash không khóa có thể bị dò bằng dictionary. Dùng HMAC hoặc xóa nếu không cần liên kết.
- **Chỉ redaction tại Collector:** dữ liệu có thể đã xuất hiện trong application log hoặc exporter khác. Lọc tại nguồn và kiểm tra mọi đường xuất.
- **Dùng MeterFilter làm biện pháp chính:** filter chỉ giới hạn/biến đổi meter, không sửa thiết kế tag và không xóa nội dung khỏi traces/logs.
- **Thêm collection name tùy ý vào metrics:** số collection có thể tăng theo tenant. Dùng backend/operation hoặc alias hữu hạn.
- **Gắn exception message vào tag:** message thường có request data. Ánh xạ lỗi sang nhóm cố định.
- **Bật prompt/completion/tool content logging trên production:** nội dung có thể chứa PII, secrets hoặc dữ liệu nội bộ.
- **Bật histogram cho mọi timer:** mỗi bucket tăng số series. Chỉ bật histogram cho metric cần percentile.
- **Không kiểm tra error path:** dữ liệu nhạy cảm thường lọt qua exception, retry log hoặc tool result.

## 15. Checklist trước khi đưa telemetry lên production

- [ ] Mỗi metric có mục đích vận hành rõ ràng.
- [ ] Tất cả metric labels dùng vocabulary hữu hạn và có allowlist.
- [ ] Không dùng user ID, tenant ID, request ID, trace ID, document ID hoặc raw URL làm metric label.
- [ ] Route dùng template; error dùng category; model dùng alias được quản trị.
- [ ] Tính cardinality bằng tích các chiều và tính cả histogram buckets/instances.
- [ ] Chỉ bật histogram cho timer cần percentile/SLO.
- [ ] Dùng low-cardinality keys cho metrics và high-cardinality keys cho traces khi thực sự cần.
- [ ] Không xem high-cardinality traces là vùng an toàn để chứa PII hoặc secrets.
- [ ] Tắt mặc định prompt, completion, tool content và vector response logging.
- [ ] Xóa authorization header, token, password, email và raw query khỏi telemetry.
- [ ] Nếu cần pseudonymous ID, đánh giá nguy cơ liên kết và quản lý HMAC secret.
- [ ] Áp dụng Collector attributes/redaction processor như lớp bảo vệ bổ sung.
- [ ] Kiểm soát log access, retention, exporter và nơi lưu telemetry.
- [ ] Có test xác minh meter count và không rò rỉ canary trong metrics/traces/logs.
- [ ] Theo dõi số meter, số series và xu hướng cardinality sau mỗi lần release.

Chọn nhãn đo lường có số lượng giá trị hữu hạn giúp metrics duy trì khả năng tổng hợp và truy vấn khi tải tăng. Tách dữ liệu theo đúng vai trò metrics, traces và logs giúp điều tra sự cố mà không biến monitoring thành kho lưu thông tin người dùng. Với Spring AI, hãy tận dụng low/high-cardinality conventions có sẵn, giữ các cờ xuất nội dung ở trạng thái tắt theo mặc định và áp dụng allowlist/redaction trước khi telemetry rời khỏi ứng dụng.

## Tài liệu tham khảo

- [Spring AI 2.1 Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1 Reference: Metrics](https://docs.spring.io/spring-ai/reference/observability/metrics.html)
- [Spring Framework: Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer: High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
- [Prometheus: Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus: Metric and Label Naming](https://prometheus.io/docs/practices/naming/)
- [OpenTelemetry: Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry Collector Contrib: Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Collector Contrib: Redaction Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/redactionprocessor)
- [OpenTelemetry Collector Contrib: Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)
