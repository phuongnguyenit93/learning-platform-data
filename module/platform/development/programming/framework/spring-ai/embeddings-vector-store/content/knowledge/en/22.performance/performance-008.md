# Đo độ trễ p95, p99 và thông lượng dưới tải thực tế

Một hệ thống Spring AI tìm kiếm vector có thể phản hồi nhanh khi chỉ có vài truy vấn, nhưng chậm rõ rệt khi nhiều người dùng tìm kiếm đồng thời hoặc ingestion đang nạp một lượng lớn chunk. Để đánh giá đúng, cần đo **độ trễ ở phần đuôi phân bố** như p95 và p99, **thông lượng hoàn tất** như request/giây, tỷ lệ lỗi và mức sử dụng tài nguyên trong một workload gần với production.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, thời gian phản hồi không chỉ nằm ở `VectorStore.similaritySearch`. Một request có thể đi qua xác thực, tạo query embedding, kết nối database, lọc metadata, tìm vector, rerank và đọc lại nguồn. Vì vậy, hãy đo cả end-to-end latency lẫn từng stage, đồng thời tạo tải với tốc độ và phân bố dữ liệu phù hợp với cách ứng dụng thực sự được sử dụng.

## 1. Vì sao cần đo p95 và p99?

Độ trễ trung bình có thể che giấu những request rất chậm. Ví dụ, 95 request mất 100 ms nhưng 5 request mất 2 giây sẽ cho average khoảng 195 ms. Average không cho biết trải nghiệm của nhóm request chậm.

Percentile mô tả vị trí của một quan sát trong phân bố độ trễ đã đo:

- **p50 (median):** 50% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- **p95:** 95% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này; 5% chậm hơn.
- **p99:** 99% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này; 1% chậm hơn.
- **max:** request chậm nhất trong cửa sổ đo; rất nhạy với một outlier và số lượng mẫu.

Ví dụ một đợt đo có 10.000 request:

| Chỉ số | Kết quả minh họa | Cách đọc |
|---|---:|---|
| p50 | 120 ms | Một nửa request nhanh hơn hoặc bằng 120 ms. |
| p95 | 420 ms | 95% request không vượt 420 ms. |
| p99 | 1.100 ms | 1% request chậm hơn 1.100 ms. |
| max | 3.800 ms | Có ít nhất một request mất 3,8 giây. |

Trong ví dụ này, phần lớn request khá nhanh nhưng có một nhóm nhỏ chậm hơn nhiều. p95 giúp đánh giá trải nghiệm của đa số người dùng; p99 làm lộ các vấn đề hiếm nhưng có thể ảnh hưởng đến timeout, retry và chuỗi gọi dịch vụ phía trên.

Không có ngưỡng p95/p99 đúng cho mọi ứng dụng. Hãy xác định SLO từ yêu cầu sản phẩm, timeout của các dependency và trải nghiệm cần đạt. Những giá trị trong bài chỉ là ví dụ để minh họa cách đo.

## 2. Phân biệt latency, throughput và error rate

Ba nhóm chỉ số này cần được đọc cùng nhau:

| Chỉ số | Định nghĩa | Câu hỏi trả lời |
|---|---|---|
| Latency | Thời gian từ lúc request bắt đầu đến khi nhận kết quả theo ranh giới đo đã chọn. | Người dùng phải chờ bao lâu? |
| Throughput | Số request hoàn tất trong một đơn vị thời gian. Nên báo cáo riêng throughput thành công và tổng request hoàn tất. | Hệ thống xử lý được bao nhiêu công việc mỗi giây? |
| Error rate | Tỷ lệ request thất bại trên tổng request đã xử lý. | Hệ thống có duy trì được độ tin cậy dưới tải không? |
| Saturation | Mức sử dụng hoặc hàng đợi của tài nguyên đang giới hạn hệ thống. | Tài nguyên nào đang gần hết khả năng phục vụ? |

Throughput cần phân biệt **offered load** và **achieved throughput**:

- Offered load là tốc độ mà công cụ kiểm thử cố gắng gửi request, ví dụ 50 request/giây.
- Achieved throughput là số request thực sự hoàn tất mỗi giây, bao gồm cả response thành công và thất bại; có thể tách riêng successful throughput để đánh giá năng lực xử lý hữu ích.
- Nếu công cụ phát 50 request/giây nhưng hệ thống chỉ hoàn tất 32 request/giây, 18 request/giây còn lại có thể đang chờ, bị bỏ lỡ hoặc chưa hoàn tất trong cửa sổ đo.

Một hệ thống có thể giữ p50 thấp nhưng throughput không tăng khi tải tiếp tục tăng. Đó là dấu hiệu cần xem concurrency, queue, pool kết nối và tài nguyên bão hòa.

## 3. Đọc p95 và p99 bằng ví dụ

Giả sử API `/api/search` trả kết quả tìm kiếm ngữ nghĩa. Một đợt đo có 1.000 request và p95 bằng 600 ms, p99 bằng 1.800 ms.

- Ít nhất 950 request hoàn tất trong 600 ms.
- Khoảng 50 request nằm trên mốc p95.
- Khoảng 10 request nằm trên mốc p99.
- Không thể suy ra request chậm nhất chỉ từ p99; cần xem max hoặc trace của các request chậm.

Nếu p50 gần như không đổi nhưng p95 và p99 tăng nhanh khi tăng tải, thường có hiện tượng xếp hàng ở một thành phần như embedding provider, connection pool hoặc database. Nếu cả p50, p95 và p99 cùng tăng, hệ thống có thể đã thiếu tài nguyên trên diện rộng.

Percentile là thống kê của một tập mẫu trong một khoảng thời gian. Cần đủ mẫu để p99 có ý nghĩa. Nếu chỉ có 100 request, phần 1% cuối tương đương khoảng một quan sát; p99 lúc này rất nhạy với outlier. Hãy tăng số mẫu và thời gian đo trước khi đưa ra kết luận.

## 4. Đo đúng ranh giới latency

Trước khi so sánh kết quả, hãy xác định điểm bắt đầu và kết thúc của phép đo. Client latency và server stage latency không giống nhau.

```mermaid
flowchart LR
    A["Client gửi request"] --> B["Gateway / HTTP server"]
    B --> C["Authentication + validation"]
    C --> D["Query embedding"]
    D --> E["VectorStore query"]
    E --> F["Rerank / source lookup"]
    F --> G["Serialize response"]
    G --> H["Client nhận response"]
```

**End-to-end latency** nên đo từ lúc load generator gửi request đến khi nhận đủ response. Đây là chỉ số gần trải nghiệm người dùng nhất.

**Stage latency** đo riêng từng công đoạn để xác định bottleneck:

- HTTP server: thời gian xử lý request tại ứng dụng.
- Embedding: thời gian gọi `EmbeddingModel` để tạo query vector.
- Vector search: thời gian `VectorStore` truy vấn database.
- Reranking/source lookup: thời gian sắp xếp lại và đọc dữ liệu nguồn nếu có.
- Queue wait: thời gian request/job chờ trước khi worker hoặc executor bắt đầu xử lý.

Không cộng p95 của từng stage để suy ra p95 end-to-end. Percentile của tổng thời gian phụ thuộc phân bố và tương quan giữa các stage. Hãy đo end-to-end trực tiếp, dùng stage metrics và distributed trace để giải thích vì sao request chậm.

## 5. Định luật Little và mối quan hệ giữa tải, thời gian và concurrency

Định luật Little mô tả quan hệ giữa số công việc trung bình đang ở trong hệ thống, throughput và thời gian lưu lại:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang được xử lý hoặc chờ trong hệ thống.
- \(\lambda\): throughput trung bình, tính bằng request/giây.
- \(W\): thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, nếu hệ thống hoàn tất trung bình 40 request/giây và mỗi request mất trung bình 0,5 giây, số request đang in-flight trung bình xấp xỉ 20:

\[
L = 40 \times 0.5 = 20
\]

Khi latency tăng mà throughput không tăng, số request in-flight và queue có thể phình lên. Điều này làm tăng memory, timeout và retry, khiến tình trạng quá tải nặng hơn.

Little's Law dùng giá trị trung bình trong một hệ thống ổn định; không thay `p95` hoặc `p99` vào công thức để tính concurrency trung bình. Dùng nó để hiểu quan hệ tải và queue, sau đó đo phân bố latency riêng.

## 6. Closed workload và open workload

Cách load generator tạo request ảnh hưởng trực tiếp đến kết quả benchmark.

### 6.1. Closed model: số virtual users cố định

Trong closed model, mỗi virtual user gửi request, chờ response, có thể nghỉ một khoảng think time rồi mới gửi request tiếp theo. Khi hệ thống chậm, chính virtual user đó cũng gửi request chậm hơn. Offered load vì vậy giảm theo tốc độ phản hồi của hệ thống.

Mô hình này phù hợp khi muốn mô phỏng một nhóm người dùng có hành vi chờ response rồi mới thao tác tiếp. Tuy nhiên, nó có thể che giấu việc hệ thống không đáp ứng được một tốc độ request cố định.

### 6.2. Open model: tốc độ request độc lập với response

Trong open model, load generator cố gắng bắt đầu request theo một arrival rate định trước, bất kể request trước hoàn tất nhanh hay chậm. Mô hình này phù hợp để kiểm tra một API cần chịu một mức RPS dự kiến.

Với k6, executor `constant-arrival-rate` tạo iteration theo tốc độ cố định trong `timeUnit`. Nó cần đủ virtual users để duy trì tốc độ đó; nếu không đủ VU, k6 có thể ghi nhận `dropped_iterations`.

| Tiêu chí | Closed model | Open model |
|---|---|---|
| Điều khiển tải | Số VU đồng thời. | Tốc độ bắt đầu iteration/request. |
| Khi server chậm | VU chờ lâu hơn, offered load thường giảm. | Tiếp tục phát theo arrival rate nếu còn VU. |
| Phù hợp | Mô phỏng phiên người dùng tuần tự. | Kiểm tra RPS mục tiêu và khả năng chịu tải ổn định. |
| Cần theo dõi | VU, iteration rate, response time. | Arrival rate, completed throughput, dropped iterations và VU sử dụng. |

Không có model nào đúng cho mọi bài test. Chọn theo hành vi thực tế của workload và ghi rõ trong báo cáo để người đọc hiểu cách tải được tạo.

## 7. Chuẩn bị workload gần với production

Một benchmark có thể cho kết quả đẹp nhưng không đại diện nếu dữ liệu và hành vi quá đơn giản. Với hệ thống embedding/vector store, cần chuẩn bị các yếu tố sau.

| Thành phần | Cần mô phỏng |
|---|---|
| Kích thước corpus | Số tài liệu/chunk gần quy mô hiện tại hoặc quy mô mục tiêu. |
| Phân bố chunk | Chunk ngắn/dài, tài liệu nhiều/ít chunk và nội dung đa dạng. |
| Query | Câu hỏi ngắn/dài, ngôn ngữ, thuật ngữ và độ phổ biến khác nhau. |
| Metadata filter | Tenant, category, trạng thái, quyền truy cập và mức độ chọn lọc. |
| Search parameters | `topK`, threshold, metric và chế độ ANN thực tế. |
| Embedding model | Cùng provider, model, dimension và cấu hình với môi trường mục tiêu. |
| Cache | Phân biệt cache nóng, cache lạnh và phân bố query lặp lại. |
| Concurrency | Số request đồng thời và arrival rate theo giờ cao điểm. |
| Ingestion nền | Có hoặc không có chunking, embedding và ghi vector đồng thời với query. |
| Dependency | Mạng, database, provider quota/rate limit và connection pool. |

Nếu production có ingestion chạy song song với truy vấn, cần có một kịch bản đo query khi ingestion hoạt động. Ingestion có thể cạnh tranh CPU, I/O, connection pool và quota embedding provider. Một bài test chỉ có query sẽ không phát hiện được sự cạnh tranh đó.

Không dùng một query lặp lại liên tục nếu production có nhiều loại câu hỏi. Query lặp có thể làm cache nóng bất thường và khiến kết quả tốt hơn workload thật.

## 8. Các loại bài kiểm thử hiệu năng

Nên tách các mục tiêu kiểm thử để kết quả dễ diễn giải:

| Loại test | Mục tiêu | Cách chạy |
|---|---|---|
| Smoke | Xác nhận hệ thống và script hoạt động. | Tải rất thấp, ít request. |
| Baseline | Đo hành vi khi tải bình thường. | Arrival rate gần tải trung bình dự kiến. |
| Load | Kiểm tra mức tải mục tiêu. | Tăng dần đến peak RPS dự kiến và giữ ổn định. |
| Stress/breakpoint | Tìm giới hạn chịu tải. | Tăng tải từng nấc đến khi SLO hoặc error rate không đạt. |
| Spike | Kiểm tra phản ứng với đợt tải tăng đột ngột. | Tăng nhanh từ tải thấp lên peak. |
| Soak | Phát hiện vấn đề tích lũy. | Giữ tải ổn định trong thời gian dài để quan sát memory, pool và queue. |

Không gộp tất cả mục tiêu vào một bài test duy nhất. Smoke test thất bại cần sửa chức năng trước; stress test có thể chủ động đẩy hệ thống vượt giới hạn và không đại diện cho SLO vận hành bình thường.

## 9. Quy trình thực hiện một bài load test có thể lặp lại

Một quy trình cơ bản:

1. **Chốt câu hỏi:** ví dụ “API tìm kiếm đáp ứng 40 RPS với p95 dưới 700 ms và error rate dưới 1% không?”.
2. **Cố định môi trường:** ghi lại CPU/RAM, số replica, JVM, PostgreSQL/PGvector, index, embedding provider và network.
3. **Chuẩn bị dữ liệu:** nạp corpus đại diện, xác nhận số vector, metadata và index đã sẵn sàng.
4. **Warm-up:** gửi tải thấp để khởi động JVM/JIT, connection pool, model client và cache.
5. **Ramp-up:** tăng dần arrival rate để quan sát điểm bắt đầu tăng latency.
6. **Steady state:** giữ tải mục tiêu đủ lâu để có đủ mẫu p95/p99.
7. **Ramp-down:** giảm tải có kiểm soát và để request đang chạy hoàn tất.
8. **Đối chiếu:** so sánh client metrics, application metrics, database metrics và trace.
9. **Lặp lại:** chạy lại cùng workload sau khi thay đổi cấu hình để kiểm tra kết quả có ổn định không.

Ghi lại version ứng dụng, commit/build, model, index settings, dataset revision và script load test. Nếu thay đổi một trong các yếu tố này, đánh dấu kết quả thành một lần benchmark khác.

## 10. Đo các stage trong Spring AI

Spring AI 2.1 cung cấp observability qua Micrometer cho các thành phần như `EmbeddingModel` và `VectorStore`. Các observation giúp đo thời gian thao tác và truyền trace context. Ở phiên bản tài liệu hiện hành, instrumentation của `EmbeddingModel` mới được hỗ trợ cho các implementation từ Mistral AI, Ollama và OpenAI; provider khác có thể chưa phát ra observation này. Các implementation `VectorStore` đều có instrumentation cho thao tác store.

Một số metric chính:

| Meter/metric | Phạm vi | Dùng để điều tra |
|---|---|---|
| `http.server.requests` | Request HTTP tại Spring Boot. | End-to-end phía server theo route/status. |
| `gen_ai.client.operation` | Các thao tác model được instrument. | Độ trễ gọi embedding/model và số thao tác hoàn tất. |
| `db.vector.client.operation` | `VectorStore` query/add/upsert/delete. | Thời gian truy vấn hoặc ghi vector store. |
| `jvm.memory.*`, `jvm.gc.*` | Heap, non-heap và garbage collection. | Áp lực bộ nhớ, GC pause và allocation. |
| `executor.*`, `tomcat.*` | Executor/thread pool và web server nếu được bật. | Queue, số thread bận và khả năng tiếp nhận request. |

Spring AI dùng metric name dạng Micrometer. Khi export Prometheus, timer được chuyển thành các series như `_seconds_count`, `_seconds_sum`, `_seconds_max` và `_active_count`; histogram buckets xuất hiện khi được cấu hình. Metric vector store có tag operation (`query`, `add`, `upsert`, `delete`) và hệ thống backend (`pg_vector`, `qdrant`, `milvus`, ...).

Lưu ý: timer mặc định cho biết count, sum, max và active count; để truy vấn p95/p99 có thể tổng hợp qua nhiều instance, cần bật histogram phù hợp. Không suy ra p95 từ `seconds_sum / seconds_count`; phép chia đó chỉ cho average. Nếu provider embedding chưa được instrument, thêm một `Timer` quanh lời gọi `EmbeddingModel` hoặc dùng HTTP client metrics/tracing để đo dependency.

## 11. Bật metrics và histogram bằng Spring Boot Actuator

Thêm Actuator và registry Prometheus theo dependency management của Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Cấu hình ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
        gen_ai.client.operation: true
        db.vector.client.operation: true
      slo:
        http.server.requests: 100ms,250ms,500ms,1s,2s
```

`percentiles-histogram` bật histogram có thể tổng hợp để tính percentile ở hệ thống metrics. `slo` định nghĩa các bucket theo ngưỡng dịch vụ cần theo dõi. Chọn bucket quanh SLO thực tế; không cần tạo hàng trăm bucket không có ý nghĩa.

Endpoint Prometheus là `/actuator/prometheus`. Endpoint metrics hỗ trợ kiểm tra meter tại `/actuator/metrics`. Chỉ expose các endpoint cần thiết và bảo vệ chúng bằng network policy hoặc Spring Security; không public metrics endpoint ra Internet nếu không có kiểm soát.

Tên meter, tag và property có thể thay đổi theo phiên bản Spring Boot/Spring AI. Kiểm tra `/actuator/metrics` và nội dung scrape thực tế trước khi viết dashboard hoặc PromQL cố định.

## 12. Tạo timer riêng cho stage nghiệp vụ

Metric có sẵn giúp quan sát embedding model và vector store. Nếu cần tách thời gian chuẩn hóa query, authorization hoặc source lookup, có thể thêm `Timer` bằng `MeterRegistry`.

```java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.stereotype.Service;

@Service
public class MeasuredSearchService {

    private final VectorStoreRetriever retriever;
    private final Timer searchTimer;

    public MeasuredSearchService(
            VectorStoreRetriever retriever,
            MeterRegistry registry) {
        this.retriever = retriever;
        this.searchTimer = Timer.builder("knowledge.search.stage")
            .description("Time spent retrieving relevant documents")
            .publishPercentileHistogram()
            .tag("stage", "vector_retrieval")
            .register(registry);
    }

    public List<Document> search(SearchRequest request) {
        return searchTimer.record(() -> retriever.similaritySearch(request));
    }
}
```

Đây là ví dụ thêm timer ở service. Nếu Spring AI đã đo `VectorStore` operation, timer này bao quanh thêm phần gọi ở tầng service; đừng cộng hai metric như thể chúng là hai khoảng thời gian độc lập. Chọn tên và ranh giới sao cho dashboard phân biệt được stage tổng và operation bên trong.

Chỉ dùng tag có số lượng giá trị giới hạn như `stage`, `operation`, `backend` hoặc `result`. Không gắn query text, user ID, source ID, request ID hoặc tenant ID không giới hạn vào metric tag vì sẽ tạo cardinality lớn và có thể làm lộ thông tin. Dùng trace/span cho dữ liệu cần truy vết từng request.

## 13. Đọc histogram bằng PromQL

Khi histogram đã được bật và Prometheus scrape đúng endpoint, có thể tính percentile bằng `histogram_quantile`.

Ví dụ p95 của HTTP search endpoint:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{uri="/api/search", method="POST"}[5m])
  )
)
```

p99 của thao tác vector store, giữ phân tách theo operation:

```promql
histogram_quantile(
  0.99,
  sum by (le, db_operation_name) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
```

Throughput HTTP request/giây:

```promql
sum(
  rate(http_server_requests_seconds_count{uri="/api/search", method="POST"}[5m])
)
```

Tỷ lệ HTTP 5xx:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

Tên label cụ thể phụ thuộc convention và phiên bản. Hãy kiểm tra series thực tế trong Prometheus trước khi dùng query này. Nếu không có `_bucket`, histogram chưa được export hoặc registry không hỗ trợ cấu hình đó.

## 14. Load test API bằng k6

Ví dụ sau dùng open model với `constant-arrival-rate`: bắt đầu 30 iteration mỗi giây trong 5 phút, kiểm tra p95/p99, error rate và iteration bị bỏ lỡ.

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    semantic_search: {
      executor: 'constant-arrival-rate',
      rate: 30,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<800', 'p(99)<1500'],
    http_req_failed: ['rate<0.01'],
    dropped_iterations: ['count==0'],
  },
};

const queries = [
  'Làm thế nào để tạo embedding cho tài liệu?',
  'Cách lọc kết quả vector theo tenant và trạng thái?',
  'Khi nào nên dùng HNSW thay cho exact search?',
];

export default function () {
  const query = queries[__ITER % queries.length];
  const payload = JSON.stringify({
    query,
    topK: 8,
    filters: { status: 'PUBLISHED' },
  });

  const response = http.post(
    `${__ENV.BASE_URL}/api/search`,
    payload,
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${__ENV.ACCESS_TOKEN}`,
      },
    }
  );

  check(response, {
    'search returns HTTP 200': (res) => res.status === 200,
  });
}
```

Chạy ví dụ:

```bash
k6 run -e BASE_URL=https://test.example.internal -e ACCESS_TOKEN=YOUR_TEST_TOKEN search-load-test.js
```

Các ngưỡng 800 ms, 1.500 ms và 1% lỗi chỉ là ví dụ. Thay bằng SLO đã thống nhất. `preAllocatedVUs` và `maxVUs` cần đủ để duy trì arrival rate; nếu không, `dropped_iterations` tăng và bài test không còn tạo được offered load mong muốn. Không thêm `sleep()` vào iteration của `constant-arrival-rate` vì executor đã điều tiết tốc độ bắt đầu.

Script cần dùng tài khoản test và dữ liệu không nhạy cảm. Hãy thay endpoint, payload, filter và token theo API thực tế. Nếu muốn đo API có nhiều tenant, cần tạo danh tính test tương ứng và không để load generator bỏ qua authorization.

## 15. Thiết kế kịch bản tải theo hành vi ứng dụng

Một kịch bản tìm kiếm vector có thể gồm nhiều loại request:

| Nhóm request | Tỷ trọng ví dụ | Đặc điểm cần giữ |
|---|---:|---|
| Query phổ biến | 50% | Query lặp có kiểm soát để phản ánh cache thực tế. |
| Query mới/ít gặp | 25% | Giảm lợi thế cache và kiểm tra nhiều vùng dữ liệu. |
| Query có metadata filter | 15% | Filter tenant/category/status với selectivity khác nhau. |
| Query Top K lớn | 10% | Đánh giá chi phí khi cần nhiều candidate. |

Tỷ trọng trên chỉ là ví dụ. Lấy tỷ lệ từ log/telemetry đã ẩn danh hoặc giả lập theo hành vi sản phẩm. Nếu production có cả ingestion và search, chạy thêm kịch bản có worker nạp dữ liệu nền ở tốc độ thực tế.

Nên có các kịch bản riêng:

1. Search-only để đo baseline của query path.
2. Search với embedding provider thực để thấy latency và rate limit từ xa.
3. Search với database warm cache và cold cache.
4. Search đồng thời với ingestion batch để quan sát cạnh tranh tài nguyên.
5. Search theo nhiều filter selectivity và Top K khác nhau.

## 16. Đọc kết quả và tìm bottleneck

Không nhìn riêng p95 rồi tăng tài nguyên ngay. Hãy đối chiếu latency, throughput, error rate, active calls, queue và resource metrics.

| Quan sát | Nguyên nhân có thể | Bước điều tra |
|---|---|---|
| p50 ổn định, p95/p99 tăng mạnh | Queueing, một nhóm query nặng, provider throttling hoặc pool chạm giới hạn. | Xem trace chậm, active calls, queue và phân bố query. |
| Embedding latency tăng, vector query ổn định | Provider chậm, rate limit, network hoặc embedding concurrency. | Xem `gen_ai.client.operation`, HTTP client metrics và provider response. |
| Vector store latency tăng | DB CPU/I/O, index, connection pool hoặc filter/query plan. | Xem `db.vector.client.operation`, PostgreSQL metrics và `EXPLAIN`. |
| Throughput đứng yên dù tăng VU | Bottleneck đã bão hòa hoặc load generator không đủ năng lực. | Kiểm tra CPU, pool, DB connections, VU và dropped iterations. |
| Error rate tăng cùng p99 | Timeout, rate limit, pool exhaustion hoặc retry storm. | Phân nhóm lỗi theo status/exception và trace. |
| Heap tăng dần trong soak test | Retained objects, cache không giới hạn hoặc buffer/queue tăng. | Theo dõi heap, GC, queue size và heap dump khi cần. |
| Query chậm khi ingestion chạy | Hai luồng tranh CPU, I/O, DB connections hoặc provider quota. | Đo riêng concurrency, batch size và resource budget của từng luồng. |
| Client latency cao nhưng server timer thấp | Network, gateway, TLS, client queue hoặc thời gian nhận response. | So sánh client timing, server timing và distributed trace. |

Một trace chậm giúp xác định request cụ thể đã tiêu tốn thời gian ở stage nào. Metric cho biết xu hướng tổng thể; trace giải thích đường đi của một request. Dùng cả hai để khoanh vùng nguyên nhân.

## 17. Histogram, percentile và giới hạn khi tổng hợp

Khi đo nhiều instance, histogram buckets có thể được cộng gộp rồi tính percentile ở hệ thống giám sát. Percentile tính riêng trong từng instance rồi lấy trung bình không tạo ra percentile toàn hệ thống.

Ví dụ, không tính p95 cluster bằng cách lấy trung bình p95 của Pod A và p95 của Pod B. Hãy tổng hợp bucket counts theo `le` rồi dùng `histogram_quantile`.

Histogram có chi phí lưu trữ và cardinality. Chỉ bật histogram cho các meter cần SLO hoặc phân tích latency; chọn bucket range và SLO boundaries có ích. Nếu dùng application-side percentile không có histogram, hiểu rằng percentile có thể không tổng hợp được qua nhiều instance.

Đối với p99, cần đủ số mẫu trong cửa sổ đo. Cửa sổ quá ngắn, scrape interval quá dài hoặc traffic quá thấp có thể làm percentile dao động. Có thể mở rộng cửa sổ PromQL hoặc thu thập mẫu trong một đợt load test dài hơn.

## 18. Đặt SLO và ngưỡng pass/fail

SLO nên mô tả cả độ trễ và khả năng xử lý tải. Ví dụ cho một API tìm kiếm nội bộ:

| SLI | SLO minh họa |
|---|---|
| End-to-end latency | p95 dưới 800 ms ở 30 RPS. |
| Tail latency | p99 dưới 1.500 ms ở 30 RPS. |
| Availability | Tỷ lệ request lỗi dưới 1%. |
| Throughput | Hoàn tất ít nhất 30 request/giây trong steady state. |
| Correctness | Tất cả response thành công có schema hợp lệ và kết quả tuân thủ quyền truy cập. |

Một hệ thống chỉ đạt latency khi tải thấp chưa chứng minh đạt SLO ở tải mục tiêu. Ghi rõ SLO gắn với arrival rate, thời lượng, dataset và môi trường nào.

Trong k6, `thresholds` có thể biến SLO thành điều kiện pass/fail. Ví dụ:

```javascript
thresholds: {
  http_req_duration: ['p(95)<800', 'p(99)<1500'],
  http_req_failed: ['rate<0.01'],
  dropped_iterations: ['count==0'],
}
```

Đây là ngưỡng mẫu; một test pass chỉ có nghĩa các metric được cấu hình đã đạt trong lần chạy đó. Nó không chứng minh hệ thống sẽ giữ kết quả dưới mọi loại tải hoặc sau mọi thay đổi dữ liệu.

## 19. Những sai lầm thường gặp

- **Chỉ báo cáo average:** average che giấu request chậm. Báo cáo p50, p95, p99, max và số mẫu.
- **Nhầm p99 là request chậm nhất:** p99 là ngưỡng của 99% mẫu, vẫn có thể có request chậm hơn. Theo dõi max và trace.
- **Không xác định ranh giới latency:** so sánh client latency với vector-store latency như cùng một chỉ số. Ghi rõ điểm bắt đầu/kết thúc.
- **Dùng closed model cho mục tiêu RPS cố định:** tải giảm khi hệ thống chậm và có thể che giấu overload. Chọn open model khi cần giữ arrival rate.
- **Không kiểm tra dropped iterations:** load generator không tạo đủ tải nhưng báo cáo latency có vẻ tốt. Đặt threshold cho dropped iterations.
- **Test với corpus quá nhỏ:** cache và index nóng bất thường. Dùng kích thước và phân bố dữ liệu gần production.
- **Chỉ dùng một query lặp:** cache làm kết quả đẹp hơn thực tế. Dùng phân bố query và filter đa dạng.
- **Không warm-up hoặc trộn warm-up vào kết quả:** JIT, connection pool và cache làm số đo dao động. Tách giai đoạn warm-up.
- **Không đo khi ingestion hoạt động:** bỏ qua cạnh tranh tài nguyên giữa indexing và query. Chạy thêm workload kết hợp.
- **Lấy average của p95 nhiều Pod:** percentile không thể tổng hợp bằng phép trung bình đơn giản. Dùng histogram buckets.
- **Cộng p95 từng stage:** percentile của tổng không bằng tổng percentile stage. Đo end-to-end riêng.
- **Bật quá nhiều metric tag:** query/user/source ID làm cardinality và nguy cơ lộ dữ liệu tăng. Chỉ dùng low-cardinality tags.
- **Không kiểm tra sức tải của load generator:** CPU/network phía generator có thể trở thành bottleneck. Theo dõi tài nguyên máy chạy k6.
- **Tăng VU nhưng không tăng throughput:** có thể đã bão hòa hoặc đang tạo queue. Tìm tài nguyên giới hạn trước khi scale thêm.
- **Không ghi lại cấu hình:** kết quả không thể tái lập. Lưu version, dataset, model, index settings và load profile.

## 20. Checklist đo hiệu năng

- [ ] Xác định SLO cho p95, p99, error rate và throughput.
- [ ] Phân biệt offered load với achieved throughput.
- [ ] Chọn open/closed workload phù hợp hành vi người dùng.
- [ ] Đo end-to-end latency từ client và stage latency trong ứng dụng.
- [ ] Chuẩn bị corpus, query, filter, Top K và tỷ lệ ingestion gần thực tế.
- [ ] Tách warm-up, ramp-up, steady state và ramp-down.
- [ ] Thu thập đủ mẫu và ghi rõ cửa sổ đo.
- [ ] Bật Micrometer/Actuator và histogram cho các meter cần percentile.
- [ ] Theo dõi Spring AI `EmbeddingModel` và `VectorStore` observations.
- [ ] Theo dõi HTTP, JVM, GC, executor, connection pool, PostgreSQL và provider quota.
- [ ] Kiểm tra `dropped_iterations` và tài nguyên load generator.
- [ ] Dùng trace để điều tra request có tail latency cao.
- [ ] Đo search-only và search khi ingestion đang chạy.
- [ ] So sánh p50/p95/p99, throughput, errors và resource saturation sau mỗi thay đổi.
- [ ] Lưu cấu hình benchmark để có thể chạy lại và so sánh.

Đo hiệu năng có giá trị khi kết quả trả lời được câu hỏi vận hành cụ thể: hệ thống chịu được bao nhiêu request mỗi giây, bao nhiêu phần trăm request nằm dưới SLO, phần đuôi chậm xuất hiện ở stage nào và tài nguyên nào đang giới hạn throughput. Kết hợp p95/p99, throughput, error rate, histogram và trace sẽ giúp bạn tối ưu `EmbeddingModel`, `VectorStore` và PostgreSQL dựa trên workload thực tế.

## Tài liệu tham khảo

- [Spring AI Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot Reference: Metrics and Micrometer](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Grafana k6: Constant arrival rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [Grafana k6: Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [Grafana k6: API load testing](https://grafana.com/docs/k6/latest/testing-guides/api-load-testing/)
