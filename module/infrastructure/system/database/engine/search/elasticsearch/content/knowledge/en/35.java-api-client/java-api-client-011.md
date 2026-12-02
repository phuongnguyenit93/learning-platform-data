# Logging, metric, retry và đóng tài nguyên khi ứng dụng dừng

Elasticsearch Java API Client thường được dùng lâu dài trong backend service, worker và ứng dụng Spring Boot. Khi chạy production, việc gọi API thành công chỉ là một phần của yêu cầu vận hành. Ứng dụng còn cần ghi log đủ để điều tra lỗi, xuất metric để theo dõi latency và tỷ lệ thất bại, retry có giới hạn khi lỗi tạm thời, đồng thời giải phóng connection pool khi process dừng.

Một cấu hình tốt cần phân biệt lỗi ở tầng transport với lỗi HTTP/API, không ghi credential hoặc dữ liệu nhạy cảm vào log, tránh retry các request không an toàn và chỉ có một thành phần chịu trách nhiệm đóng transport. Java API Client thường được xây trên một `ElasticsearchTransport` dùng chung; transport này sở hữu low-level REST client và connection pool.

## 1. Các lớp cần quan sát

Khi request đi từ ứng dụng đến Elasticsearch, có thể quan sát theo ba lớp:

| Lớp | Nội dung cần theo dõi | Ví dụ |
|---|---|---|
| Application/API | Operation, thời gian xử lý, số document, kết quả nghiệp vụ | Search, index, bulk, reindex |
| HTTP transport | Kết nối, node failover, timeout, response status và lỗi I/O | Connection reset, socket timeout, node bị đánh dấu lỗi |
| Elasticsearch cluster | CPU, heap, thread pool, shard, indexing/search/merge và rejection | Search queue tăng, write rejection, shard recovery |

Java client giúp quan sát request ở phía ứng dụng. Các API node/cluster stats và monitoring của Elasticsearch cung cấp góc nhìn phía server. Hai phía cần được đối chiếu theo timestamp và correlation ID để xác định request chậm do client, network, proxy hay cluster.

```mermaid
flowchart TD
    A[Application service] --> B[Logging + Micrometer metrics]
    A --> C[ElasticsearchClient]
    C --> D[ElasticsearchTransport]
    D --> E[Low-level REST client]
    E --> F[HTTP/TLS network]
    F --> G[Elasticsearch cluster]
    G --> H[Node/cluster metrics]
    B --> I[Observability platform]
    H --> I
```

## 2. Logging request ở tầng ứng dụng

Nên ghi log tại service method bao quanh operation, nơi ứng dụng biết mục đích nghiệp vụ và có thể bổ sung correlation ID. Log hữu ích thường gồm:

- Tên operation: `search`, `index`, `bulk`, `delete` hoặc `cluster_health`.
- Index alias hoặc nhóm tài nguyên đã được chuẩn hóa.
- Thời gian xử lý phía client và `took` do Elasticsearch trả về.
- Số hit hoặc số item trong bulk, nếu phù hợp.
- `timed_out`, shard failure hoặc trạng thái partial result.
- HTTP/API error class và correlation ID.

Ví dụ với SLF4J:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class ProductSearchService {
    private static final Logger log =
        LoggerFactory.getLogger(ProductSearchService.class);

    public void logSearchResult(SearchResponse<Product> response,
                                long elapsedMs,
                                String requestId) {
        long hitCount = response.hits().hits().size();
        int failedShards = response.shards() == null
            ? 0
            : response.shards().failed();

        log.info(
            "Elasticsearch search completed requestId={} index={} " +
            "hits={} tookMs={} clientElapsedMs={} timedOut={} failedShards={}",
            requestId,
            "products",
            hitCount,
            response.took(),
            elapsedMs,
            response.timedOut(),
            failedShards
        );
    }
}
```

`requestId` nên được tạo hoặc truyền từ tầng HTTP/message consumer và đưa vào MDC nếu hệ thống đã dùng structured logging. Không ghi toàn bộ query DSL, document `_source`, password, API key, bearer token hoặc header `Authorization` vào log mặc định. Query có thể chứa thông tin cá nhân, dữ liệu khách hàng hoặc điều kiện nghiệp vụ nhạy cảm.

### Log lỗi mà không làm mất stack trace

Lỗi I/O thường biểu hiện qua `IOException`, còn lỗi HTTP/API được Java API Client biểu diễn bằng exception tương ứng, thường là `ElasticsearchException` hoặc lớp runtime liên quan:

```java
try {
    SearchResponse<Product> response = client.search(
        request,
        Product.class
    );
    return response;
} catch (IOException e) {
    log.warn("Elasticsearch transport failure requestId={}", requestId, e);
    throw e;
} catch (RuntimeException e) {
    log.error("Elasticsearch API failure requestId={}", requestId, e);
    throw e;
}
```

Log exception kèm stack trace ở tầng chịu trách nhiệm xử lý lỗi. Tránh log lặp cùng một exception ở mọi tầng rồi làm nhiễu hệ thống. Nếu exception chứa request/response body hoặc URL có tham số nhạy cảm, cần kiểm tra chính sách redact trước khi gửi log đến hệ thống tập trung.

### HTTP wire logging

Low-level HTTP client có thể hỗ trợ trace request/response để điều tra sự cố đặc biệt. Chế độ wire/trace có thể ghi header, payload và thông tin nhạy cảm; chỉ bật trong môi trường kiểm thử hoặc cửa sổ điều tra có kiểm soát, giới hạn thời gian và bảo đảm redact. Không bật verbose HTTP logging thường trực ở production.

## 3. Theo dõi lỗi node ở low-level REST client

Khi dùng `RestClient` cổ điển, có thể cấu hình `FailureListener` để nhận thông báo node bị đánh dấu lỗi sau một request thất bại:

```java
import org.elasticsearch.client.Node;
import org.elasticsearch.client.RestClient;

RestClient restClient = RestClient.builder(
    new HttpHost("es-01.internal", 9200, "https"),
    new HttpHost("es-02.internal", 9200, "https")
).setFailureListener(new RestClient.FailureListener() {
    @Override
    public void onFailure(Node node) {
        log.warn("Elasticsearch node request failed node={}", node);
    }
}).setMaxRetryTimeoutMillis(30_000)
 .build();
```

Listener này hữu ích để phát hiện node endpoint gặp lỗi kết nối hoặc request failure theo cơ chế low-level client. Nó không thay thế log ở tầng operation và không phải một hệ thống health check toàn diện. Cần tránh ghi thông tin nhạy cảm trong object/node description nếu môi trường có hostname nội bộ cần bảo vệ.

REST client có cơ chế chọn node và xử lý một số lỗi kết nối bằng cách thử node khác khi có nhiều endpoint. `setMaxRetryTimeoutMillis` giới hạn tổng thời gian client dành cho các lần thử ở tầng low-level. Cơ chế này không đồng nghĩa mọi HTTP status hoặc mọi thao tác nghiệp vụ đều được retry an toàn. Ứng dụng vẫn cần xử lý lỗi trả về và quyết định retry ở tầng nghiệp vụ.

## 4. Metrics phía ứng dụng với Micrometer

Metrics giúp theo dõi xu hướng và đặt cảnh báo. Các metric cơ bản cho Java client gồm:

| Metric | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| Request count | Số request theo operation và outcome | Tăng/giảm tải bất thường |
| Request duration | Thời gian client chờ operation hoàn tất | Latency tăng, timeout |
| Error count | Số lỗi theo nhóm lỗi | Lỗi mạng, API, timeout hoặc rejection |
| Retry count | Số lần retry ở tầng ứng dụng | Endpoint/cluster không ổn định hoặc tải quá cao |
| Bulk item failure | Số item thất bại trong bulk response | Partial write failure |
| In-flight requests | Số request đang chạy đồng thời | Concurrency cao, pool hoặc server quá tải |

Với Spring Boot, Micrometer thường đã được tích hợp qua Actuator và registry tương ứng. Có thể dùng `MeterRegistry` để đo thời gian một search:

```java
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public SearchResponse<Product> search(SearchRequest request)
        throws IOException {
    Timer.Sample sample = Timer.start(meterRegistry);
    String outcome = "success";

    try {
        SearchResponse<Product> response = client.search(
            request,
            Product.class
        );

        if (response.timedOut() ||
            (response.shards() != null && response.shards().failed() > 0)) {
            outcome = "partial";
        }
        return response;
    } catch (IOException e) {
        outcome = "io_error";
        throw e;
    } catch (ElasticsearchException e) {
        outcome = "api_error";
        throw e;
    } finally {
        sample.stop(Timer.builder("elasticsearch.client.request")
            .description("Time spent waiting for Elasticsearch requests")
            .tag("operation", "search")
            .tag("outcome", outcome)
            .register(meterRegistry));
    }
}
```

`SearchRequest` và `Product` là kiểu của ứng dụng. Ví dụ đo thời gian bao gồm thời gian gọi client và chờ response ở phía ứng dụng; nó không giống hoàn toàn `response.took()`, vốn là thời gian Elasticsearch xử lý request phía server. Theo dõi cả hai giúp phân biệt server execution với network/serialization/client overhead.

### Chọn metric tag có cardinality thấp

Tag metric cần có số lượng giá trị hữu hạn. Ví dụ phù hợp:

- `operation`: `search`, `index`, `bulk`, `delete`.
- `outcome`: `success`, `partial`, `io_error`, `api_error`.
- `cluster`: một tên môi trường/cluster ổn định đã được cấu hình.

Không dùng các giá trị thay đổi theo từng request làm tag như `requestId`, user ID, document ID, query text, URL đầy đủ hoặc tên index được tạo động. Những tag cardinality cao có thể làm tăng số time series, bộ nhớ và chi phí của monitoring backend. Nếu cần truy vết một request cụ thể, dùng trace/log thay vì metric label.

### Histogram và percentile

Timer có thể được cấu hình để xuất histogram hoặc percentile theo khả năng của registry. Trong Spring Boot, cấu hình metric distribution qua `MeterFilter` hoặc property tương ứng của Micrometer. Nên theo dõi p50, p95, p99 cùng throughput và error rate; giá trị trung bình có thể che giấu một nhóm request rất chậm.

Không bật percentile histogram cho mọi tag kết hợp nếu cardinality lớn. Chọn operation quan trọng và bucket phù hợp với SLO của ứng dụng.

## 5. Kết hợp với metrics phía Elasticsearch

Metrics ở phía client không cho biết đầy đủ nguyên nhân trong cluster. Khi latency tăng, cần đối chiếu với node stats:

```http
GET _nodes/stats/jvm,process,fs,thread_pool,indices
GET _cluster/health
GET _cat/thread_pool?v
```

Một số tín hiệu thường dùng:

| Phía ứng dụng | Phía Elasticsearch cần đối chiếu |
|---|---|
| Search latency p95/p99 tăng | Search thread pool queue/rejected, CPU, heap, shard count |
| Bulk latency và item failures tăng | Write/bulk thread pool, indexing pressure, ingest pipeline, disk I/O |
| Timeout hoặc I/O error tăng | Node availability, network, GC pause, transport/HTTP logs và proxy |
| Retry count tăng | Node failures, cluster health, shard relocation và server rejection |
| In-flight requests tăng liên tục | Request concurrency, pool wait, search/write queue và giới hạn ứng dụng |

Không gom metric client và server thành một con số duy nhất. Ghi rõ nguồn đo và đơn vị thời gian để biết latency là thời gian client quan sát hay thời gian server xử lý.

## 6. Retry: phân biệt lỗi tạm thời và lỗi không thể tự hết

Retry có thể giúp request vượt qua sự cố ngắn hạn, nhưng retry sai cách sẽ khuếch đại tải và tạo dữ liệu trùng. Cần phân loại lỗi trước khi quyết định:

| Lỗi | Hành động thường phù hợp |
|---|---|
| `400` / request validation hoặc mapping error | Không retry; sửa request hoặc mapping |
| `401` authentication | Không retry liên tục; kiểm tra credential, token và rotation |
| `403` authorization | Không retry; sửa role/privilege |
| `404` index/document không tồn tại | Xử lý theo nghiệp vụ; không retry mù quáng |
| `409` version/conflict | Đọc trạng thái và xử lý conflict theo logic ứng dụng |
| `429` rejected/too many requests | Có thể retry có giới hạn với backoff, đồng thời giảm concurrency |
| `502`, `503`, `504` | Có thể là lỗi upstream tạm thời; retry bounded nếu operation an toàn |
| `IOException`, connection reset hoặc timeout | Có thể retry nếu còn deadline và operation có tính idempotent |

Danh sách trên là hướng dẫn phân loại, không phải quy tắc tuyệt đối cho mọi endpoint. Ví dụ, một `404` có thể là lỗi cấu hình hoặc là kết quả hợp lệ của thao tác kiểm tra tồn tại. Hãy dựa vào API và nghiệp vụ cụ thể.

### Exponential backoff và jitter

Không retry liên tiếp với khoảng nghỉ cố định ngắn vì nhiều client có thể đồng loạt gửi lại cùng lúc. Exponential backoff tăng thời gian chờ theo số lần thử; jitter thêm độ ngẫu nhiên để phân tán các lần retry.

Ví dụ chiến lược:

```text
delay = min(maxDelay, baseDelay * 2^(attempt - 1))
wait  = random(0, delay)
```

Một cấu hình minh họa có thể dùng `baseDelay = 100 ms`, `maxDelay = 2 s`, tối đa 3–5 lần thử và một overall deadline theo SLO của request. Giá trị thật phải được benchmark và phối hợp với timeout ở HTTP client, gateway và upstream.

Retry phải có giới hạn số lần thử và tổng thời gian. Khi hết deadline, trả lỗi cho caller hoặc đưa message vào retry queue/dead-letter flow theo kiến trúc ứng dụng.

### Idempotency trước khi retry thao tác ghi

Timeout không chứng minh server chưa thực hiện thao tác. Client có thể mất response sau khi Elasticsearch đã ghi thành công. Nếu gửi lại một request tạo document mới với ID ngẫu nhiên, có thể sinh bản ghi trùng.

Một số cách giảm rủi ro:

- Dùng document ID ổn định theo khóa nghiệp vụ khi phù hợp.
- Dùng `create` khi cần phát hiện document ID đã tồn tại.
- Với update, thiết kế operation có thể chạy lặp mà không làm sai trạng thái.
- Ghi nhận idempotency key ở tầng ứng dụng hoặc message consumer.
- Với bulk, chỉ retry các item thất bại có thể retry; không gửi lại toàn bộ batch thành công.

Không phải mọi thao tác ghi đều idempotent. Ví dụ tăng một bộ đếm bằng script có thể chạy hai lần và tạo giá trị sai nếu retry sau timeout mà không xác minh trạng thái.

## 7. Xử lý Bulk API và partial failure

Bulk API có thể trả HTTP thành công cho toàn bộ request nhưng một hoặc nhiều item bên trong thất bại. Vì vậy, cần kiểm tra `errors()` và từng item:

```java
BulkResponse response = client.bulk(bulkRequest);

if (response.errors()) {
    for (var item : response.items()) {
        if (item.error() != null) {
            log.warn(
                "Bulk item failed index={} id={} status={} type={}",
                item.index(),
                item.id(),
                item.status(),
                item.error().type()
            );
        }
    }
}
```

Không log document source hoặc nội dung lỗi chứa dữ liệu nhạy cảm nếu chưa redact. Với từng item lỗi:

- Lỗi mapping/validation: đưa vào dead-letter hoặc sửa dữ liệu; không retry nguyên trạng.
- `429` hoặc lỗi tạm thời: retry item đó với backoff và giới hạn số lần.
- `409` conflict: xử lý theo semantics của create/update và version.
- Lỗi index không tồn tại hoặc quyền truy cập: sửa cấu hình hoặc phân quyền trước khi gửi lại.

Giữ lại document ID, operation type và trạng thái lỗi đã được redact để có thể điều tra. Không chỉ kiểm tra HTTP status của Bulk API rồi coi toàn bộ batch thành công.

## 8. Kết hợp retry với circuit breaker và backpressure

Khi Elasticsearch quá tải, retry có thể khiến tải tăng nhanh hơn năng lực xử lý. Circuit breaker tạm ngừng gọi downstream sau khi tỷ lệ lỗi hoặc latency vượt ngưỡng, cho hệ thống thời gian hồi phục. Backpressure giới hạn số request đang chờ hoặc tốc độ producer gửi bulk.

Một luồng xử lý thường dùng:

1. Giới hạn concurrency ở application worker hoặc request layer.
2. Khi gặp lỗi tạm thời, retry với backoff và jitter trong deadline.
3. Khi lỗi vượt ngưỡng, mở circuit breaker và trả lỗi nhanh hoặc đưa công việc vào queue.
4. Sau thời gian cool-down, cho phép một số request probe để xác định dịch vụ đã hồi phục.
5. Khi cluster ổn định, tăng tải dần thay vì phát lại toàn bộ backlog cùng lúc.

Circuit breaker không thay thế timeout và retry; cả ba cần được cấu hình thống nhất. Nếu gateway timeout sau 5 giây nhưng client retry trong 30 giây, request có thể tiếp tục chạy sau khi caller đã bỏ cuộc và làm tăng tải nền.

## 9. Đóng transport và quản lý vòng đời client

`ElasticsearchClient` sử dụng `ElasticsearchTransport`; với `RestClientTransport`, low-level `RestClient` quản lý connection pool và HTTP resources. Tạo một client dùng chung trong vòng đời ứng dụng, không tạo/đóng client cho từng request.

Ví dụ chương trình độc lập:

```java
RestClient restClient = RestClient.builder(
    new HttpHost("es-prod.internal", 9200, "https")
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper()
);

try {
    ElasticsearchClient client = new ElasticsearchClient(transport);
    var info = client.info();
    System.out.println(info.clusterName());
} finally {
    transport.close();
}
```

Trong cách sở hữu này, transport chịu trách nhiệm đóng low-level client bên dưới. Không đóng cùng tài nguyên từ nhiều nơi hoặc gọi `close()` sau mỗi request.

### Spring Boot singleton bean

Trong Spring Boot, đăng ký transport như singleton bean và để Spring đóng khi application context dừng:

```java
@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    ElasticsearchTransport elasticsearchTransport() {
        RestClient restClient = RestClient.builder(
            new HttpHost("es-prod.internal", 9200, "https")
        ).build();

        return new RestClientTransport(
            restClient,
            new JacksonJsonpMapper()
        );
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
            ElasticsearchTransport transport) {
        return new ElasticsearchClient(transport);
    }
}
```

Trong production, bổ sung CA, API key, timeout và metrics vào cấu hình tạo `RestClient`. Chỉ transport bean sở hữu trách nhiệm đóng tài nguyên; `ElasticsearchClient` bean sử dụng transport nhưng không tự đóng nó.

### Đóng client khi ứng dụng dừng

Một quy trình shutdown an toàn nên:

1. Đưa ứng dụng ra khỏi load balancer/readiness để không nhận request mới.
2. Dừng consumer, scheduler và producer tạo thêm request Elasticsearch.
3. Chờ các request đang chạy hoàn tất trong thời gian grace period.
4. Hoàn tất hoặc hủy tác vụ async theo chính sách; đóng các PIT đang mở nếu ứng dụng sở hữu chúng.
5. Đóng `ElasticsearchTransport` đúng một lần.
6. Ghi log kết quả shutdown và để process kết thúc.

Không đóng transport khi `CompletableFuture` hoặc request đồng bộ vẫn đang dùng connection pool. Nếu thời gian chờ shutdown hết hạn, cần có chính sách rõ ràng cho request còn lại thay vì để tài nguyên tiếp tục sống ngoài vòng đời process.

## 10. Async operation và shutdown

`ElasticsearchAsyncClient` dùng chung transport. Khi gửi request bất đồng bộ, cần theo dõi cả thời gian hoàn tất và lỗi trong callback:

```java
CompletableFuture<SearchResponse<Product>> future =
    asyncClient.search(s -> s
        .index("products")
        .query(q -> q.matchAll(m -> m)),
        Product.class
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        log.warn("Async Elasticsearch request failed", error);
        requestFailureCounter.increment();
        return;
    }

    log.debug("Async Elasticsearch request completed tookMs={}",
        response.took());
});
```

Ví dụ giả định `asyncClient` và `requestFailureCounter` đã được cấu hình. Trong thực tế, ghi nhận metric duration từ lúc gửi đến lúc future hoàn tất, phân loại exception và bảo đảm callback không log dữ liệu nhạy cảm.

Khi shutdown, ngừng tạo future mới và chờ các future đang chạy trong giới hạn thời gian. Không gọi `transport.close()` ngay sau khi submit request vì thao tác async có thể chưa hoàn tất.

## 11. Cảnh báo và SLO gợi ý

Không nên cảnh báo chỉ dựa vào một request lỗi đơn lẻ. Nên kết hợp error rate, latency percentile và throughput trong một cửa sổ thời gian:

| Tín hiệu | Cảnh báo gợi ý | Điều tra tiếp |
|---|---|---|
| Search p95/p99 vượt SLO liên tục | Latency degradation | Query, shard fan-out, search queue, CPU/heap |
| Tỷ lệ `429` tăng | Rejection/backpressure | Bulk concurrency, write/search pool và indexing pressure |
| I/O error hoặc timeout tăng | Transport instability | Node failure, network, proxy và server logs |
| Retry rate tăng liên tục | Downstream không ổn định hoặc tải quá cao | Failure listener, cluster health, node stats |
| Bulk item failure tăng | Partial write failure | Phân loại item error, mapping và quyền |
| In-flight request không giảm | Request bị treo hoặc concurrency vượt năng lực | Client timeout, socket timeout, server task và pool |
| Shutdown không hoàn tất trong grace period | Request/future còn sống hoặc consumer chưa dừng | In-flight tracking, PIT cleanup và thứ tự shutdown |

Ngưỡng cụ thể phải dựa trên baseline và SLO của service. Tách cảnh báo cho lỗi authentication/authorization khỏi lỗi transport để tránh retry tự động khi credential hoặc quyền sai.

## 12. Các lỗi vận hành thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Log toàn bộ request/response | Lộ API key, dữ liệu cá nhân hoặc payload lớn | Log metadata, request ID và error class đã redact |
| Dùng query/user ID làm metric tag | Cardinality tăng mạnh | Chỉ dùng tag có tập giá trị nhỏ; dùng trace/log cho chi tiết |
| Retry mọi exception | Lặp request sai và khuếch đại tải | Phân loại lỗi, bounded retry và deadline |
| Retry write sau timeout mà không có idempotency | Document trùng hoặc update lặp | ID ổn định và xác minh trạng thái trước khi retry |
| Chỉ kiểm tra HTTP status của Bulk API | Bỏ sót item lỗi trong response | Kiểm tra `errors()` và từng item |
| Tạo client trong mỗi request | Tốn handshake, socket và thread; dễ rò rỉ pool | Dùng singleton client/transport |
| Đóng cả RestClient và transport từ nhiều nơi | Double-close và quản lý vòng đời khó hiểu | Chỉ định một owner đóng transport |
| Đóng transport ngay khi nhận SIGTERM | Request/future đang chạy bị lỗi | Drain in-flight rồi mới đóng |
| Bật wire logging thường trực | Lộ dữ liệu và tăng log volume | Chỉ bật có thời hạn trong môi trường kiểm soát |

## 13. Checklist production

- [ ] Log operation, request ID, elapsed time và outcome; redact credential/payload nhạy cảm.
- [ ] Theo dõi request count, latency p95/p99, error rate, retry và in-flight requests.
- [ ] Dùng metric tag cardinality thấp; không tag request ID hoặc document ID.
- [ ] Đối chiếu client metrics với Elasticsearch node/cluster stats.
- [ ] Ghi nhận node failure bằng listener nếu dùng low-level REST client.
- [ ] Phân loại 4xx, 429, 5xx, IOException và timeout trước khi retry.
- [ ] Dùng exponential backoff, jitter, max attempts và overall deadline.
- [ ] Thiết kế idempotency cho thao tác ghi có thể được retry.
- [ ] Kiểm tra từng item trong Bulk response.
- [ ] Giới hạn concurrency và có backpressure/circuit breaker khi cần.
- [ ] Dùng một transport/client dùng chung trong application lifetime.
- [ ] Chỉ định một owner đóng transport và không double-close.
- [ ] Dừng nhận request mới, drain in-flight và hoàn tất async trước shutdown.
- [ ] Đóng PIT và các tài nguyên phụ thuộc trước khi đóng transport.

Logging, metrics, retry và shutdown là các phần của cùng một vòng đời kết nối. Log cần đủ ngữ cảnh nhưng không làm lộ dữ liệu; metrics cần đo latency và lỗi với cardinality thấp; retry phải có giới hạn và chỉ áp dụng khi operation an toàn; transport cần được tái sử dụng và đóng sau khi ứng dụng đã drain request. Khi các quy tắc này được thực hiện nhất quán, Java API Client dễ vận hành và điều tra sự cố hơn trong production.
