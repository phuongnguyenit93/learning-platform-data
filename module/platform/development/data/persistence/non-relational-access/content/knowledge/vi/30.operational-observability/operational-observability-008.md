# Thiết kế nhãn đo lường tránh số lượng giá trị tăng không giới hạn

## 1. Bài toán trong ứng dụng Java truy cập NoSQL

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java giao tiếp với MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Ngoài việc thiết kế thao tác đọc/ghi, chỉ mục, nhất quán, giao dịch và xử lý lỗi, nhóm vận hành cần biết: hệ lưu trữ nào chậm, loại thao tác nào thường lỗi, độ trễ p95 thay đổi ra sao khi tăng tải, và việc retry có gây áp lực lên cơ sở dữ liệu hay không.

Metrics là công cụ phù hợp để theo dõi tốc độ, tỷ lệ lỗi và phân phối độ trễ liên tục. Nhưng nếu gắn các giá trị biến thiên theo từng yêu cầu vào nhãn (label/tag), số chuỗi thời gian có thể tăng rất nhanh. Một hệ thống chỉ có vài chục loại thao tác vẫn có thể tạo hàng trăm nghìn chuỗi metrics vì nhãn chứa ID người dùng, khóa Redis hoặc chuỗi truy vấn.

**Mục tiêu học tập:** sau bài này, người học có thể chọn nhãn metrics có tập giá trị hữu hạn, ước lượng ngân sách chuỗi thời gian, cài đặt đo lường trong Java và giám sát sự tăng trưởng cardinality khi triển khai.

## 2. Cardinality là gì và vì sao nó quan trọng?

Một time series trong mô hình Prometheus được xác định bởi **tên metric và toàn bộ tập cặp tên–giá trị label**. Hai mẫu có cùng tên metric nhưng khác một giá trị label sẽ thuộc hai chuỗi khác nhau.

Ví dụ, đây là ba chuỗi khác nhau của cùng một metric:

~~~text
nosql_client_requests_total{db_system="mongodb",operation="read",outcome="success"} 120
nosql_client_requests_total{db_system="mongodb",operation="read",outcome="error"}   3
nosql_client_requests_total{db_system="redis",  operation="read",outcome="success"} 930
~~~

**Cardinality của một label** là số giá trị phân biệt mà label đó có thể nhận. **Cardinality của metric** phụ thuộc vào số tổ hợp giá trị của tất cả nhãn. Nếu các nhãn có lần lượt 4, 5 và 3 giá trị thì giới hạn lý thuyết là:

~~~text
4 hệ cơ sở dữ liệu × 5 loại thao tác × 3 kết quả = 60 tổ hợp label
~~~

Số chuỗi thực tế có thể thấp hơn vì không phải tổ hợp nào cũng xuất hiện. Tuy nhiên, khi thêm một nhãn có 10.000 giá trị như user_id, giới hạn tổ hợp có thể tăng lên **600.000**. Thêm nhãn không chỉ có chi phí cộng dồn: các chiều thường **nhân** với nhau.

Histogram cần lưu nhiều chuỗi cho mỗi tổ hợp nhãn. Với histogram Prometheus kiểu *classic*, giả sử có **B ngưỡng bucket hữu hạn** thì thông thường có B + 1 chuỗi bucket (gồm +Inf), một chuỗi sum và một chuỗi count: tổng **B + 3 chuỗi cho mỗi tổ hợp**. Ngoài ra còn có thể phát sinh chuỗi khác tùy thư viện và cấu hình exporter. Ví dụ, 6 ngưỡng bucket tạo khoảng 9 chuỗi cho mỗi tổ hợp; 600.000 tổ hợp tương ứng khoảng **5,4 triệu chuỗi** chỉ cho một họ histogram nếu mọi tổ hợp đều tồn tại đồng thời.

Hậu quả của cardinality lớn gồm:

- Tốn bộ nhớ của registry, scraper và bộ lưu trữ time series; tăng lượng dữ liệu ghi, chỉ mục và chi phí lưu trữ.
- Tăng khối lượng truyền dữ liệu khi scrape, thời gian truy vấn dashboard và thời gian đánh giá luật cảnh báo.
- Tạo **series churn**: nhiều chuỗi chỉ xuất hiện ngắn hạn rồi biến mất, chẳng hạn một request_id mới ở mỗi yêu cầu. Churn vẫn gây áp lực cấp phát và đánh chỉ mục dù số chuỗi đang hoạt động tại một thời điểm chưa quá lớn.
- Làm lộ dữ liệu không cần thiết khi label mang order_id, tenant_id, khóa Redis, tham số truy vấn hay thông tin người dùng.

Vì vậy cần kiểm soát cả **active series** (số chuỗi đang tồn tại) lẫn **series churn** (tốc độ tạo và thay thế chuỗi).

## 3. Nguyên tắc thiết kế: mỗi label là một tập giá trị có kiểm soát

Trước khi thêm label, hãy trả lời bốn câu hỏi:

1. **Quyết định vận hành nào dùng đến label này?** Nếu không cần phân nhóm trên dashboard, truy vấn SLI hay điều tra sự cố, không nên thêm.
2. **Giá trị được sinh từ đâu?** Ưu tiên enum, cấu hình tĩnh hay một danh mục được duyệt; không nhận nguyên văn từ request, truy vấn, exception hoặc bản ghi dữ liệu.
3. **Giới hạn tối đa là bao nhiêu?** Có thể mô tả và kiểm thử số lượng giá trị cho từng label không?
4. **Label kết hợp với những nhãn nào?** Một nhãn 20 giá trị vẫn có thể quá đắt khi nhân với các chiều khác trên histogram.

Một schema tối thiểu có thể dùng chung giữa các driver NoSQL:

| Label | Tập giá trị có chủ đích | Công dụng |
| --- | --- | --- |
| db_system | mongodb, redis, cassandra, neo4j | So sánh độ trễ và tỷ lệ lỗi giữa các hệ lưu trữ |
| operation | read, write, delete, scan | Phân tích loại hoạt động ở tầng ứng dụng |
| query_class | point, batch, range, traversal | Nhận biết mẫu truy cập có đặc tính hiệu năng khác nhau |
| outcome | success, error | Tách lỗi khỏi thao tác thành công |

**Chú ý:** tập giá trị phải được đảm bảo bằng code hoặc cấu hình. Nếu query_class có nguồn là tên câu truy vấn tùy ý do người dùng gửi, việc ghi tên label là query_class không tự khiến cardinality thấp. Khi cần thêm timeout, canceled hoặc throttled, chỉ bổ sung các trạng thái **hữu hạn và có định nghĩa rõ**.

Không nên sao chép mọi chiều đo vào mọi metric. Ví dụ, dung lượng pool kết nối có thể chỉ cần db_system và pool_role; nhãn operation hay query_class không có ý nghĩa với metric này.

### 3.1. So sánh nhãn nguy hiểm và nhãn thay thế

| Dữ liệu dễ phát sinh giá trị vô hạn | Vì sao không dùng trực tiếp làm label | Cách thay thế |
| --- | --- | --- |
| user_id, tenant_id, session_id, request_id, trace_id | Tăng theo người dùng/yêu cầu và có thể chứa dữ liệu nhạy cảm | Metric tổng hợp theo operation/outcome; ID đặt trong log/trace theo chính sách truy cập và lưu giữ |
| order_id, MongoDB document_id | Mỗi bản ghi tạo giá trị mới | query_class=point; ghi ID trong trace khi được phép |
| Redis key, key prefix lấy từ input | Có thể chứa hàng triệu khóa hoặc tiền tố động | cache_group là enum cấu hình tĩnh như session_cache, product_cache |
| Cassandra partition key, token, khóa hàng | Cardinality tỷ lệ với lượng dữ liệu | query_class=point/range/batch; theo dõi vấn đề hot partition qua công cụ chuyên biệt |
| Neo4j node_id, relationship_id, câu Cypher nguyên văn | ID và tham số Cypher thay đổi theo dữ liệu | query_class=traversal, query_template là mã mẫu truy vấn cố định nếu thực sự cần |
| MongoDB collection/table tạo động theo tenant | Số collection có thể tăng theo tenant | collection_group theo một danh mục nghiệp vụ có giới hạn |
| Exception message, URL có tham số, raw query | Thay đổi liên tục; có thể chứa bí mật | error_category thuộc enum; route template hoặc operation |
| Tên pod/instance làm label ứng dụng tùy ý | Sinh thêm chiều trùng lặp với metadata scrape, biến động khi deploy | Dùng metadata scrape/target chuẩn; cân nhắc tổng hợp theo service, job hoặc cụm |

Việc **hash** user_id hoặc request_id không giải quyết cardinality: phần lớn ID vẫn ánh xạ thành một giá trị hash khác nhau. Cắt ngắn chuỗi cũng không tạo giới hạn đủ chặt, đồng thời có thể gây va chạm khó giải thích. Chỉ chia nhóm bằng hàm bucket nếu **số bucket được cố định, nhỏ, có mục đích phân tích rõ ràng**.

### 3.2. Phân loại ở ranh giới đo lường

Một operation biểu diễn **ý định thao tác của ứng dụng**, ví dụ read, write, delete, scan. Các API MongoDB findById, Redis GET, Cassandra SELECT theo khóa và Neo4j tìm node theo ID có thể quy về read/point để so sánh. Khi phân tích chuyên sâu từng driver, có thể thêm metric riêng dùng danh sách command cố định.

Không đưa giá trị truy vấn thô vào label để phân biệt câu lệnh. Thay vào đó, gán **mã mẫu** được quản lý trong code, ví dụ find_order_by_id hoặc graph_shortest_path. Mã mẫu chỉ phù hợp khi tổng số mẫu có giới hạn đã biết; nếu số mẫu quá nhiều, gộp về query_class. Khi giá trị không nhận diện được, dùng nhãn cố định unknown/other và phát hiện bất thường bằng log/trace hoặc bộ đếm cảnh báo riêng có cardinality thấp.

## 4. Thiết kế một ngân sách time series trước khi cài đặt

Giả sử ứng dụng thống nhất:

- db_system: 4 giá trị;
- operation: 4 giá trị;
- query_class: 4 giá trị;
- outcome: 2 giá trị.

Số tổ hợp tối đa theo schema:

~~~text
C = 4 × 4 × 4 × 2 = 128 tổ hợp

Histogram có 6 ngưỡng bucket hữu hạn:
H = 6 + 3 = 9 chuỗi/tổ hợp

Giới hạn ước lượng cho một instance:
S ≈ C × H = 128 × 9 = 1.152 chuỗi

Nếu 10 instance cùng xuất mỗi tổ hợp và target thêm nhãn instance:
S_toàn_dịch_vụ ≈ 1.152 × 10 = 11.520 chuỗi
~~~

Đây là **ước lượng trần để lập ngân sách**, không phải số đo thực tế hay ngưỡng khuyến nghị chung cho mọi hệ thống. Một số tổ hợp không xảy ra, trong khi target labels, metric phụ và phiên bản exporter có thể làm tổng số chuỗi khác ước tính. Nhóm cần tính trên **toàn bộ tập metric của ứng dụng** và giới hạn thực tế của hệ thống lưu trữ.

Nếu thêm tenant_id với 5.000 giá trị vào cùng histogram, riêng chiều đó có thể đẩy trần lên **57.600.000 chuỗi** trên 10 instance. Việc thêm tenant_id vì muốn lọc một dashboard đơn lẻ không tương xứng với chi phí này.

Một quy trình lập ngân sách hiệu quả:

1. Liệt kê từng metric, loại metric (counter/gauge/timer/histogram), các label và tập giá trị tối đa.
2. Tính tích số giá trị của nhãn, hệ số bucket và số instance/target.
3. Dành chỗ cho tăng trưởng triển khai, instance tạm thời trong rolling deployment và các metric thư viện sinh tự động.
4. So sánh với mức series/samples/scrape được đo tại môi trường thử và hạn mức backend; đặt ngưỡng cảnh báo riêng của dịch vụ.
5. Xem lại schema khi thêm database, query class, command hoặc bucket mới.

## 5. Triển khai trong Java với Micrometer

Đo ở tầng adapter/repository giúp giữ một định nghĩa chung dù ứng dụng dùng MongoDB Java Driver, Spring Data, Redis client, Cassandra driver hay Neo4j driver. Đo **một lần cho mỗi lời gọi logic** tại ranh giới đã chọn. Nếu cần quan sát từng lần retry, tạo metric khác mô tả attempt để tránh đếm lặp hoặc đánh đồng yêu cầu logic và yêu cầu vật lý.

Ví dụ dưới đây dùng enum để chặn các giá trị động ngay từ kiểu dữ liệu. Tên metric theo cách đặt tên Micrometer; khi xuất qua Prometheus, timer được biểu diễn bằng đơn vị giây và có thể có các chuỗi count/sum/bucket tương ứng.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class NoSqlOperationMetrics {
    public enum Store {
        MONGODB, REDIS, CASSANDRA, NEO4J
    }

    public enum Operation {
        READ, WRITE, DELETE, SCAN
    }

    public enum QueryClass {
        POINT, BATCH, RANGE, TRAVERSAL
    }

    private final MeterRegistry registry;

    public NoSqlOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            Store store,
            Operation operation,
            QueryClass queryClass,
            Supplier<T> call) {

        long started = System.nanoTime();
        String outcome = "success";
        try {
            return call.get();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            long elapsed = System.nanoTime() - started;
            Timer.builder("nosql.client.request.duration")
                    .description("Latency of a logical NoSQL client call")
                    .tags(
                            "db_system", tag(store),
                            "operation", tag(operation),
                            "query_class", tag(queryClass),
                            "outcome", outcome)
                    .serviceLevelObjectives(
                            Duration.ofMillis(5),
                            Duration.ofMillis(20),
                            Duration.ofMillis(50),
                            Duration.ofMillis(100),
                            Duration.ofMillis(250),
                            Duration.ofSeconds(1))
                    .register(registry)
                    .record(elapsed, TimeUnit.NANOSECONDS);
        }
    }

    private static String tag(Enum<?> value) {
        return value.name().toLowerCase(Locale.ROOT);
    }
}
~~~

Ví dụ sử dụng tại repository MongoDB, trong đó orderId chỉ đi vào driver chứ không được đưa vào tags:

~~~java
Order order = metrics.measure(
        NoSqlOperationMetrics.Store.MONGODB,
        NoSqlOperationMetrics.Operation.READ,
        NoSqlOperationMetrics.QueryClass.POINT,
        () -> mongoTemplate.findById(orderId, Order.class));
~~~

**Giới hạn của ví dụ:** Supplier xử lý các lời gọi đồng bộ phát sinh RuntimeException; với CompletableFuture, reactive stream hoặc driver bất đồng bộ, phải đo tại thời điểm tác vụ thực sự hoàn thành, thay vì thời điểm trả về future/publisher. Việc phân loại timeout và canceled cần dựa vào exception/response được chuẩn hóa theo driver; các giá trị phân loại vẫn phải hữu hạn. Với code sản xuất có lưu lượng lớn, có thể cache các Timer đã đăng ký cho từng tổ hợp enum để giảm chi phí tạo builder trên đường nóng, đồng thời bảo đảm lỗi ở lớp quan sát không làm thay đổi kết quả nghiệp vụ.

### 5.1. Bổ sung chốt an toàn tại MeterRegistry

Enum là hàng rào chính. Micrometer còn hỗ trợ MeterFilter để ngăn một label xuất hiện quá nhiều giá trị ngoài dự kiến. Cần cấu hình filter **trước khi meter đầu tiên được đăng ký**.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class NoSqlMetricsConfig {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> protectNoSqlCardinality() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "db_system", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "operation", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "query_class", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "outcome", 2, MeterFilter.deny()));
    }
}
~~~

Filter chỉ là biện pháp dự phòng: khi đạt giới hạn, nó có thể **từ chối ghi thêm series**, khiến thiếu dữ liệu đo. Nó không đảm bảo tên giá trị là hợp lệ; giá trị lạ chiếm chỗ trước cũng có thể khiến giá trị đúng xuất hiện sau bị từ chối. Filter trên bốn nhãn này cũng không tự ngăn một developer thêm label mới tên user_id. Vì vậy vẫn phải kiểm soát schema ở code review, thử nghiệm và kiểm tra dữ liệu xuất thực tế.

## 6. Áp dụng theo đặc điểm từng hệ NoSQL

| Hệ dữ liệu | Nhu cầu quan sát phù hợp | Label nên giới hạn | Dữ liệu không đưa vào label |
| --- | --- | --- | --- |
| MongoDB | Thời gian read/write, lỗi timeout, tác động query pattern và index | db_system, operation, query_class; có thể thêm collection_group cố định nếu cần | document_id, filter JSON, tên collection theo tenant, toàn bộ pipeline aggregation |
| Redis | Độ trễ cache hit/miss, read/write, lỗi kết nối, hoạt động scan | operation, outcome, cache_group thuộc enum | Redis key, token phiên, giá trị key prefix tùy ý |
| Cassandra | Độ trễ truy vấn theo loại truy cập, timeout, retry, consistency | query_class; consistency_level chỉ khi có danh sách hữu hạn và yêu cầu rõ | partition key, clustering key, token, query đầy đủ |
| Neo4j | Độ trễ lookup/traversal, lỗi transaction, mức độ tốn kém theo loại truy vấn | query_class, operation; traversal_class hữu hạn nếu có căn cứ | node_id, relationship_id, tham số và câu Cypher nguyên văn |

Các driver và framework có thể tự sinh metric/attribute. Cần kiểm kê cả nhãn do thư viện, OpenTelemetry instrumentation, bộ xuất Prometheus và môi trường Kubernetes thêm vào. Ngay cả khi nhóm chỉ viết bốn label, metric từ driver hoặc auto-instrumentation vẫn có thể thêm database, collection, query, server address hoặc pool name với tập giá trị lớn. Một metric ứng dụng và một metric driver chỉ nên được giữ đồng thời khi mỗi metric phục vụ một câu hỏi vận hành cụ thể.

**Trường hợp Redis cache:** thay vì gắn key=cart:customer-123 vào thời gian GET, gắn cache_group=cart nếu cart là một nhóm cố định trong cấu hình. Tỷ lệ cache hit/miss có thể đo bằng outcome phân loại thành hit/miss ở một metric cache riêng, vì hit/miss không cùng ngữ nghĩa với success/error của lời gọi driver.

**Trường hợp Cassandra hot partition:** partition key có thể là dữ liệu cần điều tra khi một nhóm request gây nghẽn, nhưng không nên đưa partition key vào metric. Dùng aggregate latency và tracing có điều kiện, log giới hạn/sampling, kết hợp công cụ truy vấn/phân tích của cơ sở dữ liệu để xác định partition nóng.

## 7. Dùng logs, traces và exemplars cho ngữ cảnh chi tiết

Metrics trả lời câu hỏi **bao nhiêu, nhanh/chậm thế nào, xu hướng ra sao**. Logs và traces phù hợp để nối sự kiện với một request hoặc tài liệu dữ liệu cụ thể. Ví dụ:

~~~text
Metric: nosql_client_request_duration_seconds_count
Labels: db_system=mongodb, operation=read, query_class=point, outcome=error

Trace: trace_id, span của repository, thao tác MongoDB, thời gian, mã lỗi
Log: event="nosql_read_failed", error_category="timeout", trace_id="..."
~~~

trace_id giúp tìm một lần thực thi cụ thể nhưng **không được thêm làm metric label**. Nếu hệ quan sát hỗ trợ Prometheus exemplars, có thể liên kết một mẫu histogram với trace tham chiếu mà không tạo một chuỗi time series mới cho từng trace. Đối với ID và tham số truy vấn có khả năng chứa dữ liệu cá nhân, phải áp dụng quy tắc che/mã hóa, lấy mẫu, phân quyền và thời gian lưu giữ phù hợp trong logs/traces.

Nếu vận hành cần phân tích một tenant cụ thể, nên dùng trace có điều kiện, nhật ký/audit hoặc một truy vấn từ hệ phân tích phù hợp. Chỉ xuất metric riêng cho một nhóm khách hàng cố định khi có yêu cầu rõ, giới hạn được số nhóm, được đánh giá chi phí và không tiết lộ thông tin nhạy cảm.

## 8. Truy vấn kiểm tra và giám sát cardinality trong Prometheus

Với metric timer ở ví dụ Micrometer, tên Prometheus thường có dạng nosql_client_request_duration_seconds_count, nosql_client_request_duration_seconds_sum và nosql_client_request_duration_seconds_bucket (khi exporter hỗ trợ histogram tương ứng). Cần kiểm tra tên thực tế tại endpoint metrics vì cách chuyển tên phụ thuộc cấu hình và phiên bản thư viện.

**Đếm số series đang có mẫu của bộ đếm duration:**

~~~promql
count(nosql_client_request_duration_seconds_count)
~~~

**Đếm số giá trị phân biệt của query_class đang xuất hiện:**

~~~promql
count(
  count by (query_class) (
    nosql_client_request_duration_seconds_count
  )
)
~~~

**Tỷ lệ lỗi theo hệ lưu trữ (trong cửa sổ 5 phút):**

~~~promql
sum by (db_system) (
  rate(nosql_client_request_duration_seconds_count{outcome="error"}[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(nosql_client_request_duration_seconds_count[5m])
  ),
  1e-9
)
~~~

**p95 độ trễ theo hệ lưu trữ và thao tác (classic histogram):**

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system, operation) (
    rate(nosql_client_request_duration_seconds_bucket[5m])
  )
)
~~~

Trong Prometheus, có thể quan sát thêm các metric vận hành như prometheus_tsdb_head_series và các metric scrape để đánh giá tổng số chuỗi đang có, tốc độ phát sinh và số sample mỗi lần thu thập. Các backend remote-write/OTel có thể cung cấp tên chỉ số tương đương khác; cần dùng tên chính thức của hệ đang vận hành.

Đặt cảnh báo khi số chuỗi, số sample được scrape, tốc độ tạo chuỗi hoặc mức tiêu thụ tài nguyên tăng đột ngột so với ngân sách đã tính. Khi thấy cardinality tăng, so sánh các nhãn mới và thay đổi instrumentation/deploy gần nhất, trước khi tăng tài nguyên cho hệ lưu trữ.

## 9. Kiểm thử tính hữu hạn và xử lý sự cố

### 9.1. Kiểm thử trước khi triển khai

1. **Kiểm kê:** liệt kê metric tự viết và metric tự sinh từ driver, framework và exporter; xác nhận schema label và số bucket.
2. **Kiểm thử đầu vào động:** chạy các lời gọi với nhiều user_id, order_id, Redis key, partition key, node_id và truy vấn tham số khác nhau; xác nhận số giá trị label không đổi khi ID thay đổi.
3. **Kiểm thử enum:** đo đủ các giá trị operation/query_class/outcome được hỗ trợ, sau đó kiểm tra registry/exporter không có label ngoài danh mục cho phép.
4. **Kiểm thử tải và churn:** lặp nhiều lần truy cập với dữ liệu khác nhau; đo tổng active series, series mới tạo và dung lượng scrape theo thời gian.
5. **Kiểm tra dashboard:** bảo đảm vẫn trả lời được các câu hỏi chính về tỷ lệ lỗi, p95, throughput và tình trạng driver; nếu mất khả năng điều tra từng request, bổ sung trace/log phù hợp.

Ví dụ kiểm tra trong môi trường thử: gửi 100.000 request Redis GET với 100.000 key khác nhau nhưng cùng cache_group=cart. Nếu các nhãn khác giữ nguyên, số chuỗi của metric GET tương ứng **không tăng tuyến tính theo số key**. Đây là tiêu chí quan sát được, không chỉ là quy ước code review.

### 9.2. Khi phát hiện metric đã vượt ngân sách

**Bước 1:** xác định metric có nhiều series nhất, liệt kê label và số giá trị phân biệt; tìm label có nguồn từ ID, tham số truy vấn hay tên tài nguyên động. Đối chiếu thời điểm bắt đầu tăng với đợt deploy hoặc thay đổi dữ liệu.

**Bước 2:** sửa tại nơi gắn label trong Java hoặc cấu hình instrumentation, thay giá trị thô bằng enum/group đã xác định. Nếu label không phục vụ nhu cầu vận hành, xóa hẳn. Sau đó triển khai và quan sát cả active series lẫn churn qua các chu kỳ lưu giữ.

**Bước 3:** khi cần giảm áp lực khẩn cấp, có thể áp dụng lọc metrics ở agent/scraper/backend theo khả năng của từng hệ. Biện pháp này giảm dữ liệu đi tiếp nhưng **không nhất thiết giảm chi phí tạo metric tại ứng dụng**. Việc xóa một label động ở tầng scrape có thể khiến nhiều mẫu vốn khác nhau trùng bộ nhãn, nên cần kiểm tra kỹ trước khi dùng.

**Bước 4:** cập nhật tài liệu schema, ngân sách và bài kiểm thử để cùng lỗi không lặp lại. Khi đổi tên metric hoặc sửa nhãn mà dashboard/alert đang dùng, triển khai cập nhật truy vấn cùng lúc để tránh khoảng trống quan sát.

## 10. Tình huống thực hành

Một dịch vụ Java gọi MongoDB và Redis với các nhãn hiện tại:

~~~text
nosql_client_request_duration_seconds_count{
  db_system="redis",
  operation="GET",
  redis_key="cart:user:284371",
  trace_id="fae5...",
  outcome="success"
}
~~~

Trong một ngày, có 80.000 Redis key khác nhau và rất nhiều trace_id. Team muốn xem p95 GET, tỷ lệ lỗi Redis và số lỗi khi đọc giỏ hàng.

**Yêu cầu:** đề xuất schema mới, cách kiểm tra và nơi lưu chi tiết để điều tra một yêu cầu lỗi.

**Phương án tham khảo:**

~~~text
nosql_client_request_duration_seconds_count{
  db_system="redis",
  operation="read",
  query_class="point",
  outcome="success"
}
~~~

Nếu cần phân tích riêng nhóm giỏ hàng, thêm cache_group=cart theo enum cố định và chỉ áp dụng cho metric cache có nhu cầu. Không thêm redis_key hay trace_id. Dùng cùng schema duration histogram để tính p95 và count/rate để tính tỷ lệ lỗi; trace_id nằm trong log/trace (được kiểm soát truy cập) để truy vết sự cố. Chạy lại tập tải với nhiều Redis key và kiểm tra số giá trị label cùng tổng series tại registry/exporter.

**Câu hỏi tự kiểm tra:**

1. Vì sao thay user_id bằng SHA-256(user_id) vẫn có thể làm bùng nổ cardinality?
2. Với 3 label có 4, 5, 2 giá trị và histogram classic có 7 ngưỡng bucket hữu hạn, trần chuỗi cơ bản cho một instance là bao nhiêu? *(Đáp án: 4 × 5 × 2 × (7 + 3) = 400.)*
3. Điều gì xảy ra nếu một MeterFilter chỉ cho phép 4 query_class mà giá trị lạ đăng ký trước giá trị hợp lệ?
4. Vì sao cần đo series churn ngay cả khi biểu đồ active series hiện tại ổn định?
5. Một truy vấn Cypher có tham số động nên được nhận diện trong metrics và traces theo hai cách khác nhau như thế nào?

## 11. Checklist sử dụng trong code review

- [ ] Mỗi label đều phục vụ một câu hỏi vận hành cụ thể và có tập giá trị hữu hạn.
- [ ] Không có ID, khóa tài nguyên động, raw query, exception message hoặc thông tin nhạy cảm trong metrics labels.
- [ ] Giá trị được chuẩn hóa bằng enum/allowlist tại ranh giới instrumentation; trường hợp unknown có nhãn cố định.
- [ ] Đã tính tổ hợp nhãn, số bucket histogram, số instance và các metric tự sinh.
- [ ] Đã xác minh schema tại endpoint thực tế, kiểm thử thay đổi dữ liệu không làm tăng số chuỗi tương ứng.
- [ ] Logs/traces chứa ngữ cảnh chi tiết cần thiết với quy tắc bảo mật phù hợp.
- [ ] Dashboard, alert và theo dõi active series/series churn đều được kiểm chứng trên môi trường thử.

**Điểm ghi nhớ:** nhãn metrics phải biểu diễn **nhóm hành vi ổn định**, còn định danh riêng của yêu cầu và bản ghi thuộc về logs/traces hoặc công cụ điều tra chuyên dụng. Với ứng dụng Java truy cập nhiều mô hình NoSQL, schema hữu hạn giúp vừa so sánh hiệu năng giữa MongoDB, Redis, Cassandra và Neo4j, vừa giữ chi phí và độ tin cậy của hệ quan sát trong tầm kiểm soát.
