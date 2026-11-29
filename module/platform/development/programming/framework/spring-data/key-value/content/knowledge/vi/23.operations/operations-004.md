# Theo dõi số lượng phần tử, độ trễ và lỗi ở tầng ứng dụng

Với Spring Data KeyValue, việc gọi repository thành công chưa đủ để biết ứng dụng đang vận hành ra sao. Tầng ứng dụng nên theo dõi ít nhất ba nhóm tín hiệu: **số lượng entity đang lưu**, **số lần gọi và độ trễ thao tác**, và **lỗi phát sinh khi truy cập dữ liệu**.

Có thể thu thập các tín hiệu này bằng Micrometer tại ranh giới service/repository. Dùng Gauge để quan sát số phần tử, Counter để đếm thao tác và lỗi, Timer để đo thời gian thực thi. Với MapKeyValueAdapter, số liệu phản ánh Map trong bộ nhớ của tiến trình hiện tại; chúng không đại diện cho dữ liệu bền vững hoặc trạng thái của nhiều instance ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn Gauge, Counter và Timer cho từng loại số liệu.
- Theo dõi số entity theo keyspace bằng repository hoặc KeyValueOperations.
- Đo số lần gọi và độ trễ của thao tác đọc/ghi.
- Ghi nhận lỗi persistence và phân biệt chúng với kết quả nghiệp vụ như không tìm thấy.
- Thiết kế metric tags có cardinality thấp.
- Công bố metrics qua Spring Boot Actuator.
- Hiểu chi phí của thao tác count và giới hạn của số liệu khi dùng MapKeyValueAdapter.

## 1. Ba nhóm tín hiệu vận hành

| Tín hiệu | Câu hỏi cần trả lời | Micrometer instrument |
|---|---|---|
| Số lượng phần tử | Hiện có bao nhiêu entity trong keyspace? | Gauge |
| Số lần gọi | Repository được gọi bao nhiêu lần, theo thao tác và kết quả? | Counter |
| Độ trễ | Mỗi thao tác mất bao lâu và phân bố thời gian ra sao? | Timer |
| Lỗi | Có bao nhiêu thao tác thất bại khi truy cập storage? | Counter |

Một dashboard hữu ích thường kết hợp các tín hiệu này. Ví dụ, số lượng phần tử tăng nhanh nhưng latency cũng tăng có thể gợi ý chi phí quét hoặc sắp xếp tăng. Error counter tăng đột ngột có thể cho thấy storage hoặc mapping gặp vấn đề.

~~~mermaid
flowchart TD
    A["Service gọi repository"] --> B["Đo thời gian bằng Timer"]
    B --> C["Thực thi KeyValue operation"]
    C --> D{"Kết quả"}
    D -->|"Thành công"| E["Counter operation / outcome"]
    D -->|"Không tìm thấy"| F["Counter outcome=not_found"]
    D -->|"Persistence exception"| G["Counter operation error"]
    E --> H["MeterRegistry"]
    F --> H
    G --> H
    I["Repository count()"] --> J["Gauge số entity"]
    J --> H
    H --> K["Actuator / Prometheus"]
~~~

## 2. Chuẩn bị Micrometer và Actuator

Nếu ứng dụng dùng Spring Boot, có thể thêm Actuator starter để cung cấp endpoint quan sát và Micrometer registry:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Nếu xuất metrics sang Prometheus, thêm registry tương ứng:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Nên để Spring Boot dependency management chọn phiên bản tương thích thay vì tự ghép các phiên bản Micrometer khác nhau.

Cấu hình endpoint trong môi trường phát triển:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
management.metrics.distribution.percentiles-histogram.keyvalue.operation.duration=true
~~~

Endpoint metrics cho phép xem một metric cụ thể, ví dụ:

~~~text
GET /actuator/metrics/keyvalue.operations
GET /actuator/metrics/keyvalue.operation.duration
GET /actuator/metrics/keyvalue.entries
~~~

Endpoint Prometheus được cung cấp khi registry Prometheus có mặt và endpoint được expose. Trong môi trường triển khai, chỉ công bố endpoint quản trị qua mạng và cơ chế xác thực phù hợp; không mở metrics endpoint công khai tùy tiện.

Nếu ứng dụng không dùng Spring Boot, có thể cấu hình MeterRegistry và registry exporter bằng Micrometer trực tiếp. Các ví dụ sau tập trung vào API Micrometer nên không phụ thuộc endpoint cụ thể.

## 3. Đếm số entity bằng Gauge

Gauge biểu diễn giá trị tại thời điểm được đọc. Với repository, có thể lấy số phần tử qua `count()`:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductMetricsConfiguration {

    @Bean
    MeterBinder productEntryGauge(ProductRepository products) {
        return registry -> Gauge.builder(
                "keyvalue.entries",
                products,
                repository -> repository.count()
            )
            .description("Current number of Product entities")
            .tag("entity", "product")
            .tag("keyspace", "products")
            .register(registry);
    }
}
~~~

Gauge nhận repository bean và đọc `count()` khi registry lấy giá trị. Đối với MapKeyValueAdapter, count của keyspace Map thường có thể lấy từ kích thước Map. Với adapter khác, count có thể yêu cầu truy vấn hoặc quét dữ liệu.

### Vì sao dùng Gauge thay Counter?

Số lượng entity hiện có là giá trị trạng thái. Nó có thể tăng khi tạo mới, giảm khi xóa và thay đổi do thao tác từ nhiều nơi. Counter chỉ tăng, nên không thể biểu diễn trực tiếp số phần tử đang tồn tại.

Gauge phù hợp với câu hỏi “hiện tại có bao nhiêu”. Counter phù hợp với câu hỏi “đã có bao nhiêu lần thao tác xảy ra”.

### Cân nhắc chi phí count

Không phải backend nào cũng có thao tác count rẻ. Nếu Gauge gọi một truy vấn count nặng mỗi lần scrape, việc thu thập metrics có thể tạo thêm tải cho storage.

Có thể cân nhắc:

- Dùng count trực tiếp khi adapter cung cấp phép đếm rẻ và ổn định.
- Lấy snapshot định kỳ nếu count tốn kém, đồng thời ghi rõ độ trễ cập nhật.
- Duy trì số đếm theo sự kiện bằng AtomicLong khi mọi thay đổi đều đi qua cùng một nơi ghi.

Bộ đếm theo sự kiện có thể lệch nếu có writer khác, tiến trình khác hoặc lỗi giữa thao tác lưu và cập nhật counter. Với nhiều writer, Gauge lấy từ storage thường chính xác hơn nhưng có thể tốn chi phí hơn.

### Gauge không giữ mạnh object được đo

Micrometer Gauge thường giữ tham chiếu yếu tới object nguồn. Trong ví dụ trên, ProductRepository là Spring bean nên được ApplicationContext giữ tham chiếu trong suốt vòng đời ứng dụng. Nếu tạo Gauge từ một object cục bộ rồi để object đó bị thu gom, Gauge có thể trả về giá trị không còn hữu ích.

## 4. Đếm số thao tác bằng Counter

Counter phù hợp để đếm số lần gọi theo thao tác và kết quả. Có thể dùng các tag có tập giá trị giới hạn:

~~~java
registry.counter(
    "keyvalue.operations",
    "operation", "find_by_id",
    "outcome", "found"
).increment();
~~~

Một số giá trị outcome thường dùng:

- `success`: thao tác hoàn thành.
- `found`: tìm thấy entity.
- `not_found`: truy vấn hợp lệ nhưng không có entity.
- `error`: thao tác thất bại do lỗi.

Không nên coi `not_found` là lỗi persistence. Với API tìm kiếm, không có kết quả có thể là tình huống nghiệp vụ bình thường.

Ví dụ tên metric:

| Metric | Loại | Tags |
|---|---|---|
| `keyvalue.operations` | Counter | operation, outcome |
| `keyvalue.operation.errors` | Counter | operation, error_type |
| `keyvalue.entries` | Gauge | entity, keyspace |

Counter trong Micrometer có thể được truy vấn qua registry; khi xuất Prometheus, tên metric có thể được chuẩn hóa và thêm hậu tố theo quy ước của exporter.

## 5. Đo độ trễ bằng Timer

Timer đo thời gian thực thi và số lần ghi nhận. Nên dùng Timer cho thao tác repository thay vì tự tạo một Gauge thời gian hoặc chỉ ghi log duration.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public Optional<Product> findById(String id) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";

    try {
        Optional<Product> result = products.findById(id);
        outcome = result.isPresent() ? "found" : "not_found";
        return result;
    } finally {
        sample.stop(registry.timer(
            "keyvalue.operation.duration",
            "operation", "find_by_id",
            "outcome", outcome
        ));
    }
}
~~~

Ví dụ giả định service đã có hai field `MeterRegistry registry` và `ProductRepository products`. Timer được dừng trong `finally`, vì vậy cả kết quả tìm thấy, không tìm thấy và exception đều được ghi nhận với outcome tương ứng.

Timer cung cấp các số liệu như số lần ghi nhận và tổng thời gian. Khi bật histogram hoặc percentile phù hợp, hệ thống metrics có thể hỗ trợ phân tích phân bố latency thay vì chỉ nhìn thời gian trung bình.

### Không chỉ nhìn giá trị trung bình

Một số request rất chậm có thể bị che khuất bởi nhiều request nhanh. Khi vận hành, cần quan sát thêm percentile như p95 hoặc p99 nếu registry được cấu hình histogram/percentile phù hợp.

Ví dụ:

- p50 gần với độ trễ điển hình.
- p95 cho biết 95% lần gọi hoàn thành không vượt quá ngưỡng đó.
- p99 giúp phát hiện nhóm request chậm ở đuôi phân bố.

Percentile phía client và histogram phía server có cách tính, chi phí và khả năng tổng hợp khác nhau. Với dashboard phân tán nhiều instance, histogram thường hữu ích hơn percentile được tính riêng ở từng instance.

## 6. Ghi nhận lỗi persistence

Các lỗi truy cập storage thường được biểu diễn bằng Spring DAO exception hierarchy, chẳng hạn `DataAccessException`. Có thể tăng error counter rồi ném lại ngoại lệ để cơ chế xử lý lỗi chung tiếp tục hoạt động.

~~~java
import io.micrometer.core.instrument.MeterRegistry;

private void recordPersistenceError(
        MeterRegistry registry,
        String operation) {

    registry.counter(
        "keyvalue.operation.errors",
        "operation", operation,
        "error_type", "data_access"
    ).increment();
}
~~~

Phân loại lỗi theo nhóm ổn định giúp dashboard không tạo quá nhiều time series. Có thể bổ sung nhóm timeout hoặc unavailable nếu adapter và exception translator của ứng dụng phân biệt được các trường hợp đó.

### Không biến mọi kết quả rỗng thành lỗi

Ví dụ `findById(id)` trả `Optional.empty()` là kết quả hợp lệ của thao tác đọc. Có thể ghi outcome `not_found`, nhưng không tăng error counter persistence.

Tương tự, lỗi xác thực request như tên sản phẩm trống là lỗi đầu vào nghiệp vụ, không phải lỗi storage. Hãy đặt metric ở đúng ranh giới để không làm sai tỷ lệ lỗi của adapter.

## 7. Kết hợp Gauge, Counter và Timer trong service

Ví dụ service sau đo một thao tác tìm theo ID. Service nhận repository và MeterRegistry qua constructor:

~~~java
import java.util.Optional;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class ObservedProductService {

    private final ProductRepository products;
    private final MeterRegistry registry;

    public ObservedProductService(
            ProductRepository products,
            MeterRegistry registry) {
        this.products = products;
        this.registry = registry;
    }

    public Optional<Product> findById(String id) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            Optional<Product> result = products.findById(id);
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } catch (DataAccessException exception) {
            recordPersistenceError("find_by_id");
            throw exception;
        } finally {
            registry.counter(
                "keyvalue.operations",
                "operation", "find_by_id",
                "outcome", outcome
            ).increment();

            sample.stop(registry.timer(
                "keyvalue.operation.duration",
                "operation", "find_by_id",
                "outcome", outcome
            ));
        }
    }

    private void recordPersistenceError(
            String operation) {

        registry.counter(
            "keyvalue.operation.errors",
            "operation", operation,
            "error_type", "data_access"
        ).increment();
    }
}
~~~

Luồng xử lý:

1. Bắt đầu Timer trước khi gọi repository.
2. Gọi `findById`.
3. Ghi outcome là found hoặc not_found theo Optional.
4. Nếu có DataAccessException, tăng error counter và ném lại lỗi.
5. Trong finally, tăng operation counter và dừng Timer với outcome tương ứng.

Nếu có RuntimeException không thuộc DataAccessException, Timer vẫn ghi outcome error trong finally; error counter ví dụ này chỉ đếm lỗi persistence đã được chuyển thành DataAccessException. Có thể bổ sung phân loại lỗi ứng dụng khác ở một metric riêng nếu cần.

Để theo dõi các thao tác khác, áp dụng cùng mẫu cho `save`, `deleteById`, derived query hoặc lời gọi KeyValueOperations. Đặt tên operation cố định, ví dụ `save`, `delete_by_id`, `find_by_status`.

## 8. Thiết kế metric tags có cardinality thấp

Tags giúp phân nhóm số liệu, nhưng mỗi tổ hợp tag tạo một time series riêng. Nếu tag nhận giá trị không giới hạn, số time series có thể tăng rất nhanh.

### Tags nên dùng

- `operation`: find_by_id, save, delete_by_id, count.
- `outcome`: success, found, not_found, error.
- `entity`: product, customer, order.
- `error_type`: duplicate_key, data_access, timeout nếu phân loại được.

### Tránh dùng làm tags

- ID entity hoặc key cụ thể.
- Tên người dùng, email hoặc session ID.
- Nội dung truy vấn hoặc từ khóa tìm kiếm.
- Exception message đầy đủ.
- URL có path variable hoặc request ID.
- Giá trị filter tùy ý do client gửi lên.

Ví dụ không nên làm:

~~~java
registry.counter(
    "keyvalue.operations",
    "product_id", id,
    "search_text", searchText
).increment();
~~~

Nếu mỗi ID hoặc search text tạo một tag value mới, số series có thể bùng nổ. Những giá trị chi tiết cần điều tra nên nằm trong log có kiểm soát, không nằm trong metric labels.

## 9. Đưa metrics ra Actuator và Prometheus

Khi ứng dụng dùng Spring Boot Actuator, có thể truy vấn một metric bằng endpoint metrics:

~~~text
GET /actuator/metrics/keyvalue.entries
GET /actuator/metrics/keyvalue.operations
GET /actuator/metrics/keyvalue.operation.duration
~~~

Endpoint metrics thường cho phép lọc theo tag, ví dụ operation hoặc outcome, tùy phiên bản Actuator và registry.

Nếu có Prometheus registry và expose endpoint, Prometheus có thể scrape:

~~~text
GET /actuator/prometheus
~~~

Một cấu hình minh họa:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
management.endpoint.health.show-details=when_authorized
management.metrics.distribution.percentiles-histogram.keyvalue.operation.duration=true
~~~

Đường dẫn endpoint, cơ chế xác thực và cấu hình exposure cần phù hợp với môi trường triển khai. Metrics endpoint có thể tiết lộ tên entity, lưu lượng hoặc lỗi nội bộ; hãy đặt nó trong mạng quản trị hoặc bảo vệ bằng security policy.

### Những biểu đồ nên có

| Biểu đồ | Metric | Mục đích |
|---|---|---|
| Entity hiện tại | `keyvalue.entries` | Theo dõi quy mô keyspace |
| Lưu lượng thao tác | `keyvalue.operations` | Nhận biết traffic tăng/giảm |
| Latency p50/p95/p99 | `keyvalue.operation.duration` | Theo dõi trải nghiệm và tail latency |
| Persistence errors | `keyvalue.operation.errors` | Phát hiện lỗi storage |
| Error ratio | Errors / operations | So sánh tỷ lệ lỗi giữa các giai đoạn |

Một dashboard nên cho phép lọc theo operation và entity, nhưng tránh tạo dashboard phụ thuộc vào ID hoặc giá trị request cụ thể.

## 10. Theo dõi ở service layer hay adapter layer?

Đặt metric tại service layer giúp đo thời gian mà ứng dụng thực sự trải qua khi thực hiện một use case. Số đo có thể bao gồm validation, orchestration và lời gọi repository nếu Timer bao quanh toàn bộ phương thức.

Ưu điểm:

- Gắn số liệu với thao tác nghiệp vụ.
- Có thể phân biệt outcome found/not_found.
- Dễ bổ sung tag operation và entity có cardinality thấp.
- Không cần thay đổi adapter.

Giới hạn:

- Chỉ các đường gọi đi qua service được instrument mới được đếm.
- Một job hoặc service khác gọi repository trực tiếp có thể nằm ngoài metric.
- Timer ở service bao gồm thời gian xử lý của service, không chỉ thời gian backend.

Nếu cần đo mọi thao tác ở tầng storage, có thể instrument adapter bằng decorator hoặc wrapper quanh KeyValueAdapter. Khi đó, metric phản ánh lời gọi adapter, nhưng không tự biết ngữ nghĩa nghiệp vụ như “sản phẩm không tồn tại”. Hai tầng có thể bổ sung cho nhau:

| Vị trí | Đo tốt nhất |
|---|---|
| Service | Latency use case, outcome nghiệp vụ, thao tác mà người dùng yêu cầu |
| Repository/adapter wrapper | Lưu lượng và lỗi ở tầng truy cập KeyValue |
| Backend exporter | Chỉ số nội bộ của storage như connection, memory hoặc server latency |

Không nên cộng số liệu service và adapter như hai lần gọi độc lập nếu chúng đang đo cùng một request. Đặt tên metric và dashboard rõ tầng đo.

## 11. Giới hạn khi dùng MapKeyValueAdapter

MapKeyValueAdapter giữ dữ liệu trong bộ nhớ tiến trình. Điều này ảnh hưởng cách diễn giải metrics:

- Gauge count chỉ phản ánh dữ liệu của adapter instance đang được đo.
- Khi JVM dừng, Map mất dữ liệu; metric không phải bằng chứng về dữ liệu bền vững.
- Nhiều application instance có Map riêng, không tự chia sẻ một số đếm toàn cụm.
- Restart context có thể tạo Map mới với số phần tử bằng 0.
- Count, query và sort có chi phí tùy adapter; không nên giả định mọi thao tác đều có chi phí hằng số.

Nếu chạy nhiều instance, Prometheus có thể scrape từng instance riêng. Muốn biết tổng số entity toàn hệ thống, cần xác định rõ liệu dữ liệu được phân vùng, sao chép hay độc lập theo instance. Cộng các Gauge của Map cục bộ có thể đếm trùng hoặc không có ý nghĩa nếu các instance không chia sẻ cùng một tập dữ liệu.

## 12. Những lỗi thường gặp

**Dùng Counter để biểu diễn số entity hiện tại.** Counter chỉ tăng; dùng Gauge cho số lượng đang tồn tại.

**Gọi count quá thường xuyên trên backend đắt đỏ.** Gauge được scrape định kỳ; count có thể tạo tải. Đo chi phí và cân nhắc snapshot/caching.

**Chỉ đo thời gian trung bình.** Tail latency có thể bị che khuất. Cấu hình histogram và theo dõi p95/p99 nếu cần.

**Coi not_found là persistence error.** Optional rỗng là kết quả nghiệp vụ hợp lệ; tách outcome khỏi error counter.

**Gắn entity ID vào metric tag.** Cardinality tăng không giới hạn. Đưa chi tiết vào log thay vì labels.

**Bắt exception rồi nuốt lỗi.** Metrics nên ghi nhận lỗi và ném lại để cơ chế xử lý lỗi tiếp tục hoạt động.

**Chỉ instrument một service nhưng nghĩ đã đo toàn bộ repository.** Các đường gọi bỏ qua service sẽ không được đo. Xác định rõ ranh giới instrument.

**Coi Map count là số liệu toàn cụm.** Mỗi instance có thể có Map riêng. Xác định phạm vi của gauge trước khi tổng hợp.

**Dùng metric như log.** Metrics phù hợp cho xu hướng và thống kê; stack trace và ngữ cảnh chi tiết thuộc log/tracing.

## 13. Tự kiểm tra

1. Vì sao số entity hiện tại nên được biểu diễn bằng Gauge?
2. Counter khác Gauge ở điểm nào?
3. Timer cung cấp những thông tin nào ngoài thời gian trung bình?
4. Vì sao `Optional.empty()` không nên tự động tăng persistence error counter?
5. Những tag nào có cardinality cao cần tránh?
6. Vì sao count() trong Gauge có thể làm tăng tải storage?
7. Service-level metric và adapter-level metric đo hai phạm vi nào?
8. Vì sao Gauge của MapKeyValueAdapter không đại diện cho số entity bền vững toàn cụm?

**Gợi ý trả lời:** Gauge phản ánh giá trị trạng thái có thể tăng/giảm; Counter chỉ tăng theo sự kiện; Timer ghi số lần và tổng thời gian, có thể hỗ trợ histogram/percentile; not_found là outcome hợp lệ; tránh ID, email, query text và exception message; count có thể quét hoặc gọi backend; service đo use case còn adapter đo truy cập storage; Map là cục bộ theo instance và mất khi tiến trình dừng.

## Kết luận

Theo dõi vận hành Spring Data KeyValue ở tầng ứng dụng nên kết hợp Gauge cho số entity, Counter cho lưu lượng và lỗi, Timer cho độ trễ. Đặt metric quanh ranh giới service giúp hiểu kết quả nghiệp vụ, đồng thời phân loại not_found riêng với lỗi persistence. Hãy giữ tags có cardinality thấp, đánh giá chi phí count trên adapter thật và diễn giải số liệu MapKeyValueAdapter trong phạm vi bộ nhớ của từng tiến trình.

