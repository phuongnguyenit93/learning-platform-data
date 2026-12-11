# Tích hợp circuit breaker, fallback và giới hạn của fallback

## 1. Bối cảnh: một upstream lỗi có thể kéo chậm toàn bộ ứng dụng

Hệ thống Đặt hàng dùng Spring Cloud OpenFeign để gọi Catalog lấy tên sản phẩm, Inventory kiểm tra tồn kho và Reservation giữ hàng. Một ngày cao điểm, Catalog bắt đầu trả `503 Service Unavailable` hoặc phản hồi rất chậm. Nếu mọi request người dùng tiếp tục gọi thẳng Catalog, các thread chờ I/O có thể tích tụ, pool bị nghẽn, retry tăng tải và cuối cùng một lỗi của dịch vụ phụ trợ lây sang chức năng cốt lõi.

Hai cơ chế thường xuất hiện trong bài toán này:

1. **Circuit breaker** (*cầu dao ngắt mạch*): giám sát kết quả các lời gọi và, khi điều kiện lỗi đạt ngưỡng, **ngừng cho phép nhiều request mới tới dependency đang gặp sự cố** trong một khoảng thời gian.
2. **Fallback**: phương án khi không lấy được kết quả gốc, có thể là placeholder được đánh dấu, cache còn hạn hoặc **ném lỗi có ý nghĩa để nghiệp vụ không quyết định sai**.

Chúng có mục tiêu khác nhau. Circuit breaker bảo vệ hệ thống khỏi một nguồn lỗi lặp lại; fallback mô tả **quyết định ứng dụng** khi nguồn dữ liệu không sẵn sàng. Fallback không làm server hồi phục, không chứng minh dữ liệu thay thế đúng và không thể hoàn tác giao dịch HTTP đã được thực hiện.

Trong chương **Spring Cloud OpenFeign** thuộc module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, bài này tập trung vào **tích hợp circuit breaker, fallback và giới hạn của fallback**, gắn với thiết kế HTTP client tin cậy: URI, header, method và response, xác thực, timeout/retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường.

Mục tiêu học tập:

- Hiểu trạng thái `CLOSED`, `OPEN`, `HALF_OPEN` và cách circuit breaker quyết định cho phép gọi upstream.
- Cấu hình Spring Cloud OpenFeign kết hợp Spring Cloud CircuitBreaker/Resilience4j theo đúng version dự án.
- Dùng `@FeignClient(fallback=...)` hoặc `fallbackFactory=...`, hiểu khác biệt về nguyên nhân lỗi.
- Phân biệt lỗi HTTP 404/429/503, lỗi I/O, timeout và breaker-open, không biến mọi lỗi thành một object “thành công”.
- Thiết kế fallback có dấu **degraded/fresh/verified**, biết lúc nào phải **fail closed**.
- Phối hợp timeout, retry, idempotency, connection pool, bulkhead và deadline của nghiệp vụ.
- Kiểm thử cả fallback logic và việc breaker thực sự chặn request ở tầng network.

> **Phạm vi phiên bản:** Ví dụ dùng Spring Boot 3.x, Spring Cloud OpenFeign hiện đại, Spring Cloud CircuitBreaker và Resilience4j. API, tên breaker ID và convention cấu hình có thể thay đổi giữa các release train; phải dùng **Spring Cloud BOM tương thích Spring Boot** và kiểm tra dependency thực tế. Không sao chép các ví dụ Hystrix cũ rồi coi chúng là cấu hình mặc định hiện tại.

## 2. Kiến trúc Feign, breaker và fallback

```mermaid
flowchart TD
    A["OrderService"] --> B["Integration adapter"]
    B --> C["Spring Cloud OpenFeign proxy"]
    C --> D["Circuit breaker"]
    D --> E{"Có cho phép request?"}
    E -->|CLOSED hoặc HALF_OPEN được phép| F["Feign transport"]
    E -->|OPEN: từ chối| G["fallback / fallbackFactory"]
    F --> H["Upstream service"]
    H --> I{"Kết quả"}
    I -->|Thành công| J["DTO thật"]
    I -->|Lỗi / timeout| G
    J --> K["Adapter ánh xạ domain"]
    G --> K
```

Sơ đồ là mô hình khái niệm, không khẳng định mọi exception đều phải được biến thành giá trị fallback. **Fallback có thể ném exception**, và đây là lựa chọn đúng khi không có dữ liệu thay thế an toàn.

| Thành phần | Trách nhiệm chính | Không thể bảo đảm |
| --- | --- | --- |
| `@FeignClient` | Khai báo tên client, method, path, request/response DTO | Circuit breaker mặc nhiên được kích hoạt |
| HTTP transport | DNS, TCP, TLS, proxy, pooling, truyền request/response | Tự biết quy tắc giữ hàng |
| Circuit breaker | Theo dõi kết quả và chặn request mới theo policy | Tự sửa upstream hoặc hủy mọi in-flight request |
| Fallback | Trả kết quả giảm cấp có chủ đích hoặc báo lỗi | Dữ liệu đúng và mới như response gốc |
| Retry | Quyết định có tạo attempt mới | Mọi POST đều an toàn để thử lại |
| Bulkhead/rate limiter | Giới hạn tài nguyên đồng thời hoặc tốc độ | Thay được timeout/circuit breaker |
| Adapter nghiệp vụ | Chuyển dữ liệu/lỗi upstream sang kết quả ứng dụng | Được phép tự nhận một giao dịch đã commit |

**Feign interface vẫn là lời gọi mạng**, dù khi gọi từ Java trông giống một phương thức thông thường. Với OpenFeign phổ biến dạng đồng bộ, caller vẫn có thể phải chờ I/O, chịu connection reset hoặc nhận exception.

## 3. Ba trạng thái quan trọng của circuit breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Đủ mẫu và lỗi vượt ngưỡng
    OPEN --> HALF_OPEN: Qua thời gian chờ / có phép thử
    HALF_OPEN --> CLOSED: Probe đạt policy phục hồi
    HALF_OPEN --> OPEN: Probe tiếp tục lỗi
```

### 3.1. CLOSED

Breaker **cho phép** lời gọi tới upstream và ghi nhận kết quả. Theo cấu hình, nó có thể quan sát tỷ lệ lỗi, tỷ lệ gọi chậm, số mẫu tối thiểu và sliding window.

Ví dụ `slidingWindowSize = 20`, `minimumNumberOfCalls = 10` và `failureRateThreshold = 50`: chỉ sau khi có đủ mẫu mới đánh giá ngưỡng theo chính sách của Resilience4j. Không tự kết luận ba request thất bại đầu tiên phải làm breaker mở nếu policy còn yêu cầu mười mẫu.

### 3.2. OPEN

Breaker **từ chối các cuộc gọi mới** thay vì tiếp tục gửi tới upstream. Với Resilience4j, nguyên nhân có thể liên quan `CallNotPermittedException` (hoặc được bọc qua integration) và được tầng fallback tiếp nhận.

**OPEN không có nghĩa request đã gửi trước đó đã bị hủy.** Một request đi qua khi CLOSED có thể vẫn đang chờ phản hồi. Breaker cũng không thể rollback thao tác đã được upstream commit.

### 3.3. HALF_OPEN

Sau khoảng thời gian chờ, breaker có thể cho phép một **số lượng nhỏ phép thử** để đánh giá phục hồi. Nếu những lần thử đạt điều kiện, nó quay lại CLOSED; nếu tiếp tục lỗi, quay lại OPEN.

Hết thời gian chờ không nhất thiết có nghĩa một probe HTTP tự động xuất hiện ngay khi không có request; điều này còn phụ thuộc cấu hình chuyển trạng thái của implementation.

### 3.4. Các trạng thái đặc biệt

Resilience4j còn có `FORCED_OPEN`, `DISABLED` hoặc `METRICS_ONLY` tùy API. Chúng phục vụ vận hành/quan sát; dashboard và runbook không nên chỉ biết ba trạng thái. Việc cưỡng bức OPEN phải có kế hoạch phục hồi để không khóa dependency ngoài ý muốn.

## 4. Breaker khác timeout, retry, bulkhead và rate limiter

| Cơ chế | Câu hỏi nó giải quyết | Hiểu nhầm hay gặp |
| --- | --- | --- |
| Connect/read timeout | Một attempt được chờ I/O bao lâu? | Tưởng breakpoint OPEN sẽ thay mọi timeout |
| Circuit breaker | Có nên cho attempt tiếp theo vào dependency không? | Tưởng OPEN hủy giao dịch đã ghi |
| Fallback | Khi không có kết quả gốc, caller nên nhận gì? | Tưởng fallback luôn là thành công |
| Retry | Có nên thực hiện thêm HTTP attempt? | Tưởng retry làm POST tự idempotent |
| Bulkhead | Có bao nhiêu operation được chạy đồng thời? | Tưởng breaker giới hạn thread/socket ngay từ request đầu |
| Rate limiter | Có thể gửi bao nhiêu request theo thời gian? | Tưởng pool size tương đương QPS |
| Deadline tổng | Workflow phải dừng trong bao lâu kể cả retry/queue? | Tưởng timeout một Call giới hạn toàn workflow |

Một breaker cấu hình chuẩn nhưng Feign read timeout quá dài vẫn có thể giữ các thread ở những request đầu tiên khi sự cố bắt đầu. Một fallback gọi thêm ba dịch vụ khác mà không có timeout cũng có thể gây **cascading failure**. Vì vậy cần bảo vệ ở nhiều tầng với trách nhiệm rõ ràng.

## 5. Điều kiện bật hỗ trợ circuit breaker cho OpenFeign

Thông thường cần đủ:

1. Starter Spring Cloud OpenFeign tương thích release train.
2. Spring Cloud CircuitBreaker starter và implementation như Resilience4j.
3. Bật tính năng Feign circuit breaker bằng property.
4. Đăng ký fallback/fallbackFactory như Spring bean đúng kiểu.
5. Cấu hình tên instance và policy breaker, kiểm thử vì convention đặt tên có thể thay đổi theo version.

Ví dụ Maven không hard-code version (do BOM phù hợp quản lý):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-circuitbreaker-resilience4j</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-actuator` là lựa chọn để quan sát, không phải yêu cầu bắt buộc để gọi HTTP. Việc xuất Resilience4j/Micrometer metrics phụ thuộc các capabilities, registry và cấu hình thực tế.

```yaml
spring:
  cloud:
    openfeign:
      circuitbreaker:
        enabled: true
```

**Có Resilience4j trên classpath chưa chứng minh Feign đã được bao bởi breaker.** Phải xác minh tính năng đã enabled, đúng interface được scan và test gây lỗi cho thấy fallback thực sự được gọi.

### 5.1. Đăng ký các Feign interface trong ứng dụng

Spring cần biết những interface nào sẽ được tạo proxy. Ví dụ:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = {
        CatalogReadClient.class,
        ReservationClient.class
})
public class OrderApplication {
    // SpringApplication.run(OrderApplication.class, args);
}
```

`CatalogReadClient` và `ReservationClient` được định nghĩa trong các mục tiếp theo. Đoạn mã trên chỉ minh họa việc đăng ký proxy, còn `CatalogFallbackFactory` và `ReservationFallbackFactory` phải được component-scan hoặc khai báo thành bean. Với project nhiều package/module, chọn phạm vi scan rõ ràng để tránh thiếu client hoặc vô tình đăng ký cùng tên nhiều lần.

## 6. Feign client GET có hợp đồng dữ liệu rõ ràng

Giả sử API Catalog trả tên sản phẩm để **hiển thị tùy chọn**. Nếu Catalog tạm lỗi, UI vẫn có thể hiển thị placeholder, miễn là không xem thông tin đó như dữ liệu đáng tin để quyết định giá/tồn kho/thanh toán.

Hợp đồng upstream minh họa:

```http
GET /v1/products/SKU-42/summary HTTP/1.1
Host: catalog.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-42","title":"Bình nước 500 ml","verified":true}
```

Java:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "catalog-read",
        url = "${clients.catalog.base-url}",
        fallbackFactory = CatalogFallbackFactory.class)
public interface CatalogReadClient {

    @GetMapping("/v1/products/{sku}/summary")
    ProductSummary summary(@PathVariable("sku") String sku);
}

record ProductSummary(
        String sku,
        String title,
        boolean verified) {}
```

`ProductSummary` là wire DTO **theo hợp đồng giả định của bài**. Nếu upstream không công bố trường `verified`, adapter có thể ánh xạ response thật thành domain result `Verified`, còn fallback tạo result `Degraded`. Không được suy ra rằng mọi response giải mã thành công đều tự được xác minh.

`@FeignClient(name=...)` định danh client cho cấu hình; `url` lấy từ environment. Nếu dùng địa chỉ `url` tường minh, đích thường được chọn trực tiếp thay vì discovery/load-balancing theo service ID; muốn sử dụng discovery phải kiểm tra cấu hình client và bỏ URL tường minh theo kiến trúc.

## 7. FallbackFactory: biết nguyên nhân để chọn hành vi

`fallbackFactory` chỉ tới bean triển khai `FallbackFactory<CatalogReadClient>`. Factory nhận `Throwable cause` và trả một implementation của interface cho lần fallback đó:

```java
import feign.FeignException;
import org.springframework.cloud.openfeign.FallbackFactory;
import org.springframework.stereotype.Component;

@Component
public final class CatalogFallbackFactory
        implements FallbackFactory<CatalogReadClient> {

    @Override
    public CatalogReadClient create(Throwable cause) {
        return sku -> {
            // 401/403/404/400 thường không phải mất dịch vụ tạm thời.
            if (cause instanceof FeignException httpError) {
                int status = httpError.status();
                if (status >= 400 && status < 500 && status != 429) {
                    throw new CatalogRequestRejectedException(
                            "Catalog HTTP " + status, cause);
                }
            }

            // Chỉ cho nội dung tùy chọn, không dùng ở checkout.
            return new ProductSummary(
                    sku,
                    "Thông tin sản phẩm tạm thời không khả dụng",
                    false);
        };
    }
}

final class CatalogRequestRejectedException
        extends RuntimeException {
    CatalogRequestRejectedException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Các điểm quan trọng:

- `cause` có thể là `FeignException`, timeout, lỗi socket hoặc lỗi breaker-open. **Nó cũng có thể được bọc trong exception khác**; khi production cần phân loại chuẩn, phải xử lý cause chain có giới hạn thay vì chỉ một phép `instanceof`.
- `404` có thể là SKU không tồn tại; fallback ví dụ **không tạo fake product** cho trạng thái đó.
- `401/403` có thể là sai token/quyền; không che bằng placeholder rồi tưởng dependency chỉ đang chậm.
- `429` được cho phép giảm cấp **chỉ với thẻ sản phẩm phụ trợ**, không có nghĩa được retry không giới hạn.
- `verified=false` phải được consumer/adapter thực thi như **dữ liệu không xác minh**, không chỉ để trang trí.
- Factory nhận nguyên nhân nhưng không tự thay thế trách nhiệm `ErrorDecoder`, timeout hay retry.

Nếu một method dùng cho quyết định nghiệp vụ quan trọng, **đừng sao chép fallback trả placeholder này** sang đó.

## 8. `fallback` và `fallbackFactory` khác nhau

| Tiêu chí | `fallback = SomeClass.class` | `fallbackFactory = SomeFactory.class` |
| --- | --- | --- |
| Bean cần có | Một Spring bean triển khai Feign interface | Bean triển khai `FallbackFactory<T>` |
| Có `Throwable` theo từng lỗi? | Không được truyền trực tiếp cho phương thức fallback | Có qua `create(Throwable cause)` |
| Phù hợp | Phương án giảm cấp cố định, đơn giản | Cần phân biệt lỗi HTTP, network, breaker-open |
| Rủi ro | Dễ trả mặc định cho mọi nguyên nhân | Logic phân nhánh dễ phức tạp và làm mất dấu lỗi |

Ví dụ fallback cố định:

```java
import org.springframework.stereotype.Component;

@Component
public final class CatalogStaticFallback
        implements CatalogReadClient {

    @Override
    public ProductSummary summary(String sku) {
        return new ProductSummary(
                sku, "Thông tin tạm thời không khả dụng", false);
    }
}
```

Muốn sử dụng cách này, đổi `@FeignClient` thành `fallback = CatalogStaticFallback.class` **thay cho** `fallbackFactory = CatalogFallbackFactory.class`. Không gắn đồng thời hai cơ chế rồi trông đợi framework tự lựa chọn.

Fallback class/factory cần được Spring quản lý và phải đúng interface. Tạo class Java thôi chưa đủ nếu component scanning hoặc cấu hình bean không phát hiện nó.

## 9. Fallback không chỉ xảy ra khi breaker OPEN

Có ít nhất ba thời điểm khác nhau:

1. Breaker `CLOSED`, request vẫn được gửi nhưng trả `503`/timeout → có thể kích hoạt fallback.
2. Breaker `OPEN`, request mới bị chặn trước khi gửi → fallback có thể được dùng mà **backend không nhận request đó**.
3. Breaker `HALF_OPEN`, một phép thử được cho qua nhưng thất bại → fallback có thể chạy; breaker tiếp tục đánh giá state.

| Kịch bản | Request mới có thể tới backend? | Kết quả mong đợi |
| --- | --- | --- |
| CLOSED + `200` | Có | Dữ liệu thật |
| CLOSED + `503` | Có | Degraded result hoặc lỗi theo contract |
| CLOSED + `404` | Có | NotFound / lỗi hợp đồng, không fake stock |
| OPEN + lời gọi mới | Thường không | Fallback hoặc exception rõ ràng |
| HALF_OPEN + probe `200` | Có | Dữ liệu thật, breaker ghi nhận phục hồi |
| Token sai `401` | Có | Lỗi auth, không che giấu |
| POST commit rồi response mất | Có thể đã tới | Trạng thái không rõ, phải đối soát |

**UI đang hiển thị dữ liệu fallback không chứng minh breaker đang OPEN.** Nó có thể vẫn CLOSED nhưng vừa gặp một lỗi đơn lẻ; cần đo riêng số lần fallback và trạng thái breaker.

## 10. Cấu hình timeout Feign và Resilience4j

Ví dụ `application.yml` sử dụng đúng tên của Feign client:

```yaml
clients:
  catalog:
    base-url: https://catalog.example.com
  reservation:
    base-url: https://reservation.example.com

spring:
  cloud:
    openfeign:
      circuitbreaker:
        enabled: true
      client:
        config:
          catalog-read:
            connectTimeout: 1500
            readTimeout: 2500
          reservation-write:
            connectTimeout: 1500
            readTimeout: 3000
```

Giá trị Feign `connectTimeout` và `readTimeout` ở đây tính theo **mili giây**. Đây chỉ là số mẫu, phải dựa trên SLA, DNS/TLS, proxy, số retry, kích thước body và mạng thực tế. `connectTimeout` không phải deadline bao trùm cả DNS, TLS, upload/download và nghiệp vụ.

### 10.1. Tên breaker ID có thể phụ thuộc phiên bản

Spring Cloud OpenFeign có convention đặt tên breaker theo interface/method; thay đổi release train có thể ảnh hưởng tên và cách chuyển thành ID dùng trong properties. Nếu một instance Resilience4j được đặt tên sai, policy kỳ vọng có thể **không áp dụng đúng phương thức Feign**.

Ví dụ tạo tên ổn định bằng `CircuitBreakerNameResolver`:

```java
import org.springframework.cloud.openfeign.CircuitBreakerNameResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FeignCircuitBreakerNaming {
    @Bean
    CircuitBreakerNameResolver circuitBreakerNameResolver() {
        return (feignClientName, target, method) ->
                feignClientName.replace('-', '_')
                        + "_" + method.getName();
    }
}
```

Với `catalog-read` và method `summary`, tên mong đợi là **`catalog_read_summary`**. Nếu method overload hoặc các client/method có tên giống nhau, resolver ví dụ **có thể va chạm**; production cần convention duy nhất, có thể gồm signature, và kiểm tra ID thực trên metric/registry.

```yaml
resilience4j:
  circuitbreaker:
    instances:
      catalog_read_summary:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
```

Ngưỡng trên chỉ minh họa. Thời điểm OPEN → HALF_OPEN, cách đếm slow calls và tỷ lệ lỗi phụ thuộc policy implementation; phải kiểm chứng thay vì tính bằng giả định.

## 11. Không đếm nhầm lỗi nghiệp vụ thành outage

Circuit breaker có thể được cấu hình ghi nhận/loại trừ các exception. Nếu `404` vì SKU không tồn tại bị tính là **upstream failure**, lưu lượng tra SKU sai có thể làm breaker OPEN dù server khỏe.

| Lỗi hoặc HTTP status | Cách hiểu thông thường | Hướng phân loại |
| --- | --- | --- |
| Connect/read timeout, connection reset | Vấn đề network/transport | Thường tính failure nếu do dependency |
| `500/502/503/504` | Lỗi ứng dụng/gateway/upstream | Thường tính failure, xem contract và nguồn |
| `429` | Quota/rate limit | Tách policy throttle/retry; không nhất thiết upstream hỏng |
| `404` nghiệp vụ | SKU không tồn tại | Thường không tính lỗi availability |
| `400` do request sai | Lỗi dữ liệu/contract từ caller | Không đếm như outage |
| `401/403` | Auth/quyền | Báo sự cố auth; không chỉ fallback êm |
| `200` nhưng JSON sai schema | Vi phạm contract/decoder | Có thể tính dependency failure theo policy |
| Caller cancel request | Caller không còn cần dữ liệu | Không tự xem upstream hỏng |

Trong Resilience4j có các tùy chọn `recordExceptions`, `ignoreExceptions` hoặc predicate cho kết quả/exception. **Một `ErrorDecoder` đặt tên exception khác không tự khiến breaker bỏ qua exception đó**; policy recording phải được cấu hình tương ứng.

### 11.1. ErrorDecoder phục vụ phân loại HTTP error

Feign `ErrorDecoder` cho phép chuyển response status thành exception có ý nghĩa:

```java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class CatalogErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder delegate =
            new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new CatalogNotFoundException(
                    "SKU không tồn tại theo Catalog contract");
        }
        return delegate.decode(methodKey, response);
    }
}

final class CatalogNotFoundException
        extends RuntimeException {
    CatalogNotFoundException(String message) { super(message); }
}
```

Đăng ký decoder trong cấu hình **đúng Feign client**. Không để một bean configuration được component-scan toàn cục vô tình đổi `ErrorDecoder` của mọi Feign client khác. Nếu cần giữ 404 như một kết quả hợp lệ, adapter phải ánh xạ `CatalogNotFoundException` thành NotFound và cấu hình breaker **không đếm nó như availability failure**.

## 12. “Không có dữ liệu” khác “không biết dữ liệu”

API Inventory trả `available = 0` là kết quả **đã xác minh không còn hàng**. Nhưng API timeout nghĩa là **không biết** số lượng tồn kho; trả `0` trong fallback làm sai ngữ nghĩa.

```text
available = 0, verified=true
   => Đã kiểm tra, hiện hết hàng.

available = ?, source=FALLBACK
   => Không kiểm tra được, KHÔNG ĐƯỢC suy ra bằng 0.
```

| Kết quả domain | Ý nghĩa | Cách dùng hợp lý |
| --- | --- | --- |
| `Available(5)` | Có dữ liệu đã xác minh | Có thể áp dụng quy tắc giữ hàng |
| `OutOfStock` | Đã xác minh bằng 0 | Không cho giữ hàng |
| `NotFound` | SKU không tồn tại theo contract | Báo không tìm thấy |
| `Unavailable` | Không nhận được kết quả đáng tin | Báo chưa xác minh, ngăn commit |
| `Stale(snapshot, age)` | Dữ liệu cũ có dấu nguồn | Chỉ dùng trong trường hợp có chính sách rõ |

**Unavailable không phải OutOfStock.** Với giá thanh toán, số dư hay quyền truy cập, việc đưa ra một giá trị “mặc định an toàn” có thể lại là hành vi sai hợp đồng; phải xem domain thật sự cho phép gì.

### 12.1. Thể hiện degraded bằng một kiểu riêng

```java
public sealed interface CatalogCard
        permits CatalogCard.Verified, CatalogCard.Degraded {

    record Verified(String sku, String title)
            implements CatalogCard {}

    record Degraded(String sku, String message)
            implements CatalogCard {}
}
```

Adapter chuyển `ProductSummary` thành một trong hai biến thể:

```java
public CatalogCard toCard(ProductSummary summary) {
    return summary.verified()
            ? new CatalogCard.Verified(
                    summary.sku(), summary.title())
            : new CatalogCard.Degraded(
                    summary.sku(), summary.title());
}
```

`toCard` là một phương thức đặt trong lớp adapter, không phải hàm top-level Java. Hai biến thể giúp UI **không nhầm placeholder là dữ liệu đã xác minh**.

## 13. Khi nào fallback phù hợp?

| Tác vụ | Có thể giảm cấp không? | Chiến lược |
| --- | --- | --- |
| Tên/mô tả sản phẩm phụ trợ | Có, nếu chỉ để hiển thị | Placeholder có `verified=false` |
| Gợi ý sản phẩm liên quan | Thường có | Ẩn widget hoặc trả list có `degraded=true` |
| Báo cáo xem lại không bắt buộc realtime | Có điều kiện | Cache có timestamp/TTL và nhãn stale |
| Tồn kho ở bước xác nhận đơn | Thường không | Trả `Unavailable`, chưa cho commit |
| Giá lúc thanh toán | Phụ thuộc hợp đồng, thường nghiêm ngặt | Không dùng giá cũ nếu chưa được phép |
| Tạo reservation | Không thể tự báo success | Trả trạng thái chưa xác định/đối soát |
| Thanh toán | Không thể tự báo đã ghi | Idempotency key, truy vấn trạng thái |
| Kiểm tra quyền truy cập | Không fallback thành allow | Fail closed hoặc chính sách hạn chế |

**Empty list cũng có thể che lỗi.** “Không tìm thấy gợi ý” khác “dịch vụ gợi ý đang lỗi”; nếu danh sách có ảnh hưởng đến KPI, kiểm toán hay logic đặt hàng, cần giữ flag `degraded` hoặc kiểu kết quả riêng.

## 14. Side effect và kết quả không xác định sau POST

```mermaid
sequenceDiagram
    participant O as Order Service
    participant F as OpenFeign / breaker
    participant R as Reservation API
    O->>F: createReservation(command,key)
    F->>R: POST /v1/reservations
    R->>R: Ghi reservation thành công
    Note over F,R: Mất kết nối trước khi response tới client
    F-->>O: Timeout / network failure / fallback
    Note over O: Không chắc reservation đã tồn tại hay chưa
```

Nếu fallback trả `ReservationReceipt("SUCCESS")`, client có thể tin một giao dịch chưa được xác minh. Nếu fallback gửi lại POST mà không giữ idempotency key, có thể tạo **hai reservation**.

Do đó, với thao tác ghi:

1. Không tự trả thành công khi chưa có xác nhận có thể tin.
2. Giữ **cùng idempotency key** cho các attempt của cùng logical operation **nếu upstream thực thi cơ chế đó**.
3. Có API tra cứu, webhook hoặc đối soát để giải quyết kết quả chưa xác định.
4. Phân biệt HTTP 4xx có response với transport failure không có status.
5. Đặt giới hạn tổng attempt và deadline, không retry tự động vô hạn trong fallback.

**Circuit breaker OPEN hay client timeout không thể hoàn tác side effect đã commit ở server.**

## 15. Ví dụ Reservation Feign client: fallback phải fail closed

Định nghĩa API giữ hàng, trong đó một request ghi được gắn **idempotency key** của nghiệp vụ:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "reservation-write",
        url = "${clients.reservation.base-url}",
        fallbackFactory = ReservationFallbackFactory.class)
public interface ReservationClient {

    @PostMapping("/v1/reservations")
    ReservationReceipt create(
            @RequestBody ReservationCommand command,
            @RequestHeader("Idempotency-Key") String operationKey);
}

record ReservationCommand(String sku, int quantity) {}
record ReservationReceipt(String reservationId, String state) {}
```

Không nên làm fallback kiểu `return new ReservationReceipt("?", "SUCCESS")`. Thay vào đó, trả exception thể hiện **chưa xác định được kết quả**:

```java
import feign.FeignException;
import org.springframework.cloud.openfeign.FallbackFactory;
import org.springframework.stereotype.Component;

@Component
public final class ReservationFallbackFactory
        implements FallbackFactory<ReservationClient> {

    @Override
    public ReservationClient create(Throwable cause) {
        return (command, operationKey) -> {
            // Có response 4xx cụ thể: xử lý theo contract.
            if (cause instanceof FeignException httpError) {
                int status = httpError.status();
                if (status >= 400 && status < 500
                        && status != 429) {
                    throw new ReservationHttpOutcomeException(
                            "Reservation HTTP " + status, cause);
                }
            }
            // Với network error, 429, 5xx, breaker-open, ...
            // không được mặc định là request chưa tới server.
            throw new ReservationOutcomeUnknownException(
                    "Chưa xác minh được kết quả tạo reservation",
                    cause);
        };
    }
}

final class ReservationHttpOutcomeException
        extends RuntimeException {
    ReservationHttpOutcomeException(
            String message, Throwable cause) {
        super(message, cause);
    }
}

final class ReservationOutcomeUnknownException
        extends RuntimeException {
    ReservationOutcomeUnknownException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Ví dụ minh họa cách **không tạo receipt giả**, chưa phải state machine đầy đủ. Các status `400`, `401`, `403`, `404`, `409` có ngữ nghĩa riêng theo contract và cần mapper phù hợp. Với `429` hoặc `5xx`, một số server có thể cam kết chưa xử lý; khi không có cam kết đó, cách xử lý thận trọng là **tra cứu trạng thái trước khi retry**. Ngoài ra, `cause` có thể được bọc; ứng dụng cần cơ chế phân loại nhất quán.

**Lưu ý về idempotency:** header chỉ bảo vệ khỏi gửi trùng nếu upstream **thực sự hỗ trợ và thực thi đúng**. Với cùng logical operation, giữ cùng `operationKey` giữa các attempt; operation mới dùng key mới theo hợp đồng. Fallback không được tự tạo key mới rồi phát lại POST.

## 16. ErrorDecoder, breaker metrics và trạng thái HTTP

Feign có cơ chế `ErrorDecoder` để chuyển HTTP error status thành exception. Khi breaker bật, một exception do decoder tạo có thể được breaker ghi nhận là failure và kích hoạt fallback. Điều này dễ làm “HTTP 404 không có SKU” bị coi là sự cố upstream.

```text
GET /v1/products/MISSING/summary
   -> HTTP 404
   -> Feign exception / ErrorDecoder
   -> CircuitBreaker ghi nhận lỗi tùy policy
   -> fallbackFactory nhận cause
   -> Nếu trả placeholder cho mọi lỗi:
      caller mất tín hiệu thực sự là SKU không tồn tại.
```

Khi xây chính sách:

- `404`: map sang **NotFound** khi đúng hợp đồng, không coi là data degradation.
- `401/403`: phân biệt authentication/authorization; **không trả success giả**.
- `400/422`: lỗi request/validation; nên sửa caller hoặc contract mapping.
- `429`: rate limit, cần quota/throttling và `Retry-After`; không mặc định upstream bị outage.
- `500/502/503/504`: lỗi service/gateway; ghi đúng nguồn, cân nhắc breaker/retry theo contract.
- DNS/TCP/TLS lỗi: thường **không có HTTP status**, không tự điền `500`.

**Một decoder trả custom exception không tự khiến breaker bỏ qua exception đó**. Phải cấu hình `recordExceptions`, `ignoreExceptions` hoặc predicate trong Resilience4j, và kiểm thử với số request thực nhận bởi backend.

### 16.1. Trường hợp fallback trả dữ liệu che mất HTTP status

Nếu Feign interface trả `ProductSummary`, caller sẽ không nhìn thấy HTTP `503` sau khi factory đã trả placeholder. Điều đó **không có nghĩa upstream khỏe**. Nên giữ các thông tin:

1. Metric về lỗi HTTP gốc và nguyên nhân transport.
2. Metric count/outcome của fallback.
3. Trace ID để tương quan giữa lời gọi của application và gateway.
4. Một field/variant `degraded`, `verified`, `source` cho caller.
5. Retry hint như `Retry-After` ở tầng policy nếu cần, không trộn vào DTO success một cách tùy tiện.

## 17. Phối hợp retry với circuit breaker

Một request logic có thể tạo nhiều attempt vì code application, Feign, gateway và service mesh đều có retry.

```mermaid
flowchart LR
    A["1 request nghiệp vụ"] --> B["App retry x3"]
    B --> C["Gateway retry x2"]
    C --> D["Mesh retry x2"]
    D --> E["Tối đa 12 attempt đến backend"]
```

Con số chỉ là minh họa khi các tầng retry nhân lên. Số request thật phụ thuộc tình huống lỗi và mỗi policy. Không để một tầng retry “vô hạn cho chắc”, đặc biệt khi breaker đang OPEN: retry ngay có thể chỉ nhận thêm các lỗi bị chặn mà không giúp backend phục hồi.

**Nguyên tắc retry:**

- Có giới hạn số attempt **trên toàn logical operation**, không chỉ per client.
- Chỉ retry khi method và API contract cho phép; `GET` thường dễ hơn `POST` có side effect.
- Backoff có jitter để tránh tất cả caller thử lại cùng lúc.
- Cân nhắc `Retry-After` cho `429/503` trong ngân sách thời gian.
- Đặt **deadline tổng**, tính cả thời gian pending, network, fallback và backoff.
- Theo dõi retry ở từng hop; một lần gọi Feign không luôn tương đương một attempt đến backend.
- Giữ idempotency key với các attempt của cùng giao dịch khi server hỗ trợ.

### 17.1. Mặc định retry có thể khác Feign core

Trong các dòng Spring Cloud OpenFeign phổ biến, framework đăng ký `Retryer.NEVER_RETRY` theo mặc định, khác với hành vi retry của Feign core đối với một số lỗi I/O. Nhưng dự án có thể đã cung cấp `Retryer`, Spring Retry hoặc resilience layer riêng; **không suy luận từ tên framework rằng retry hiện đang bật hay tắt**. Test server phải đếm request thực nhận.

### 17.2. Thứ tự retry và breaker có ý nghĩa

Nếu retry diễn ra **bên trong** breaker, một logical request có thể mất nhiều attempt trước khi breaker nhận kết quả. Nếu retry ở **bên ngoài**, mỗi retry có thể đi qua breaker riêng. Cách wrapper được ghép trong stack thực tế quyết định metrics và thời điểm breaker OPEN. Vì thế cần kiểm chứng cả **retry count** lẫn **circuit state**, tránh giả định một thứ tự luôn đúng ở mọi phiên bản.

## 18. Timeout, deadline và fallback chậm

Circuit breaker không phải timeout. Một request Feign đã được cho qua có thể vẫn chờ DNS, TLS, server response hoặc body. Nếu read timeout quá dài, nhiều thread có thể bị giữ lại **trước khi breaker đạt đủ mẫu lỗi**.

```text
Ví dụ chính sách:
  Feign connectTimeout = 1.5 giây
  Feign readTimeout    = 2.5 giây
  Circuit breaker     = mở theo tỷ lệ lỗi với đủ mẫu
  Order operation     = deadline tổng 4 giây
```

Các con số là minh họa. Connect/read timeout thường không tạo một **deadline tuyệt đối cho toàn workflow**, và fallback cũng cần nằm trong ngân sách tổng.

### 18.1. TimeLimiter không thay cho timeout HTTP

Nếu hệ thống dùng Resilience4j TimeLimiter qua integration, hành vi hủy/tạm dừng còn phụ thuộc loại thực thi, đồng bộ hay bất đồng bộ, executor và transport. **Một wrapper timeout không bảo đảm socket đã đóng ngay hoặc server dừng xử lý**. Với OpenFeign đồng bộ, cần cấu hình connect/read timeout ở transport và kiểm thử trên môi trường thực tế.

### 18.2. Fallback không nên tự gây cascading failure

Một fallback gọi đồng bộ ba API khác để “cứu” API đầu tiên có thể khiến hệ thống tăng tải khi đang có sự cố. Nếu fallback cần cache/dịch vụ dự phòng:

- Có timeout và concurrency limit riêng cho dependency dự phòng.
- Không gọi lại chính upstream đang OPEN trong vòng lặp.
- Có giới hạn số bước và tổng deadline.
- Không che lỗi fallback bằng một kết quả thành công giả nữa.
- Cân nhắc cache local có TTL và policy stale rõ ràng cho dữ liệu đọc không quan trọng.

## 19. Fallback từ cache: stale data không đồng nghĩa dữ liệu thật

Một cache có thể cung cấp tên/mô tả sản phẩm khi Catalog không sẵn sàng. Nhưng phải biết dữ liệu **được lấy lúc nào**, dùng được trong hoàn cảnh nào và có thể lộ thông tin user/tenant khác không.

```json
{
  "sku": "SKU-42",
  "title": "Bình nước 500 ml",
  "cachedAt": "2026-12-10T10:00:00Z",
  "source": "CACHE",
  "verifiedNow": false
}
```

Đây là dữ liệu minh họa; cache entry phải lưu **thời điểm thực sự đã lấy/xác minh**, không tự gán `cachedAt=now()` khi đọc lại.

| Câu hỏi | Chính sách cần quyết định |
| --- | --- |
| Độ cũ tối đa? | TTL/stale window theo endpoint |
| Cache miss? | Trả Unavailable, không tạo dữ liệu |
| Cache chứa PII? | Cache key phải gồm scope/tenant phù hợp |
| Có giá tiền/tồn kho? | Tránh dùng bản cũ cho checkout nếu contract không cho phép |
| Khi server hồi phục? | Refresh, giới hạn tải và kiểm tra dữ liệu mới |
| Cache data sai schema? | Không dùng làm fallback hợp lệ |
| Ghi nhận độ mới? | `source=CACHE`, `age`, `fresh=false` hoặc variant riêng |

Khi không có dữ liệu cache phù hợp hoặc chính sách không cho dùng stale, **fail closed** tốt hơn trả thành công ảo.

## 20. Bulkhead và rate limiter: bảo vệ tài nguyên trước khi breaker mở

Trước khi breaker đạt số mẫu tối thiểu để OPEN, nhiều request vẫn có thể vào dependency chậm. Khi đó thread pool và connection pool có thể đã bị chiếm đầy.

```mermaid
flowchart TD
    A["Nhiều request vào Order API"] --> B["Bulkhead / concurrency limit"]
    B --> C["Circuit breaker"]
    C --> D["Feign transport với timeout"]
    D --> E["Upstream"]
    A -.-> F["Rate limiter / quota policy"]
    F -.-> B
```

**Bulkhead** giới hạn số operation đồng thời theo nhóm; **rate limiter** giới hạn số request theo thời gian. **Connection pool** giới hạn và tái sử dụng kết nối. **Circuit breaker** chặn cuộc gọi khi lịch sử lỗi/chậm đạt policy. Chúng bổ sung cho nhau nhưng không thay nhau.

Ví dụ nếu API đối tác cho phép 100 request/giây, một pool có 20 connection không tự đảm bảo chỉ có 100 request/giây. Tương tự, breaker OPEN không đảm bảo worker thread đang chạy đã được giải phóng ngay.

## 21. Granularity và cách đặt breaker name

Chọn một breaker chung hay nhiều breaker phụ thuộc **phạm vi lỗi và mức quan trọng**:

| Phạm vi | Lợi ích | Rủi ro |
| --- | --- | --- |
| Một breaker theo Feign method | Tách read/write, SLA và loại lỗi | Nhiều instance hơn, cần quản trị ID |
| Một breaker theo upstream | Dễ quan sát dependency | Endpoint lỗi có thể chặn endpoint vẫn khỏe |
| Theo nhóm nghiệp vụ | Tách checkout khỏi thông tin UI | Cần thiết kế ranh giới rõ |
| Theo tenant/id động | Có thể cô lập đặc thù | Cardinality, memory và vận hành rất lớn |

**Không dùng tên method đơn lẻ nếu có thể trùng giữa nhiều client.** Ví dụ resolver `catalog_read_summary` giúp cấu hình rõ, nhưng trong trường hợp overload cần bổ sung signature/ID duy nhất và kiểm chứng bằng metric.

Với một interface có cả GET tham khảo và POST thanh toán, fallback nhất quán rất khó: GET có thể giảm cấp, POST phải fail closed. Có thể tách `CatalogReadClient` khỏi `ReservationClient` hoặc ánh xạ policy từng method thận trọng.

## 22. Observability: đo cả lỗi gốc lẫn fallback

Nếu fallback trả 200 từ Order API, dashboard chỉ đo HTTP status ở Order có thể cho rằng mọi dependency đều khỏe. Cần đo ít nhất:

| Tín hiệu | Vì sao cần |
| --- | --- |
| Circuit state | Biết OPEN/CLOSED/HALF_OPEN |
| Số call permitted/rejected | Có chặn trước khi tới backend không |
| Failure rate/slow call rate | Vì sao breaker chuyển trạng thái |
| Số fallback invocation | Có bao nhiêu lời gọi dùng đường dự phòng |
| Loại fallback outcome | Placeholder, cache, exception/fail-closed |
| Feign HTTP status | `404`, `429`, `503`, `504` từ response thật |
| Transport exception class | DNS/TLS/connect timeout/read timeout/reset |
| Latency per attempt và operation | Phát hiện timeout hoặc retry vượt SLA |
| Retry attempt count | Phát hiện retry amplification |
| Pool/bulkhead metrics | Phát hiện nghẽn tài nguyên |

Spring Cloud, Resilience4j, Micrometer và Actuator có khả năng cung cấp metrics khi đúng dependencies/capabilities được bật. **Không khẳng định một metric sẽ tự xuất hiện chỉ vì thêm annotation**; kiểm tra tên metric, tag và registry thực tế của release train đang chạy.

### 22.1. Đừng log dữ liệu nhạy cảm trong fallbackFactory

Chỉ nên ghi tên upstream, route chuẩn hóa, operation, error category, status nếu có và trace ID. Tránh ghi:

- `Authorization`, `Cookie`, API key hoặc Proxy-Authorization;
- Body thanh toán, dữ liệu người dùng, thông tin bảo mật;
- Full URI có query token/PII;
- Nguyên `FeignException.getMessage()` nếu nó chứa response body chưa được lọc;
- Một log ERROR riêng cho **mọi** request bị chặn trong đợt outage khiến hệ thống ghi log quá tải.

Dùng metric cho count và sampled log cho lỗi điển hình. Không dùng request ID/SKU ngẫu nhiên làm metric label vì cardinality cao.

## 23. Adapter nghiệp vụ bắt buộc tôn trọng dấu degraded

Lớp domain adapter không nên truyền thẳng `ProductSummary` tới checkout. Một adapter cho UI có thể ánh xạ theo `verified`:

```java
public final class CatalogCardAdapter {

    private final CatalogReadClient client;

    public CatalogCardAdapter(CatalogReadClient client) {
        this.client = client;
    }

    public CatalogCard getCard(String sku) {
        ProductSummary response = client.summary(sku);

        if (response == null || response.sku() == null
                || !sku.equals(response.sku())) {
            throw new IllegalStateException(
                    "Catalog response không hợp lệ");
        }

        if (response.verified()) {
            return new CatalogCard.Verified(
                    response.sku(), response.title());
        }
        return new CatalogCard.Degraded(
                sku, "Thông tin chi tiết tạm thời không khả dụng");
    }
}
```

`CatalogCard` là kiểu hai biến thể ở mục 12. Nếu `CatalogFallbackFactory` ném `CatalogRequestRejectedException` cho một 4xx, adapter **không buộc phải nuốt lỗi đó**; error handler phía trên có thể chuyển thành response 404/401/403 phù hợp, hoặc lỗi dependency theo contract.

Đặc biệt, **“đã nhận một object” không đồng nghĩa “đã nhận dữ liệu đáng tin”**. Cần test rằng mọi consumer không được dùng `CatalogCard.Degraded` để xác nhận giá/tồn kho hoặc ghi giao dịch.

## 24. Unit test fallbackFactory không cần HTTP server

Unit test kiểm tra fallback **khi đã được gọi**, tách khỏi việc Spring wiring có bật hay không.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class CatalogFallbackFactoryTest {
    @Test
    void returnsUnverifiedDataForOptionalRead() {
        CatalogReadClient fallback =
                new CatalogFallbackFactory().create(
                        new IOException("simulated network failure"));

        ProductSummary result = fallback.summary("SKU-42");

        assertEquals("SKU-42", result.sku());
        assertFalse(result.verified());
    }
}
```

Test một thao tác ghi phải **không thể phát hành receipt thành công giả**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class ReservationFallbackFactoryTest {
    @Test
    void doesNotInventSuccessfulReservation() {
        ReservationClient fallback =
                new ReservationFallbackFactory().create(
                        new IOException("response lost"));

        assertThrows(
                ReservationOutcomeUnknownException.class,
                () -> fallback.create(
                        new ReservationCommand("SKU-42", 2),
                        "checkout-operation-42"));
    }
}
```

Những test này chỉ chứng minh logic của factory. **Chúng chưa chứng minh** Spring Cloud CircuitBreaker thực sự bọc Feign client, chuyển breaker sang OPEN hoặc ngăn HTTP request được gửi.

## 25. Integration test: chứng minh circuit breaker thực sự hoạt động

Dùng một HTTP test server có socket thật (WireMock, MockWebServer hoặc server tương đương) và Spring test context có Feign + CircuitBreaker enabled:

1. Bật `spring.cloud.openfeign.circuitbreaker.enabled=true` trong test.
2. Đăng ký `CatalogReadClient` và `CatalogFallbackFactory` như beans.
3. Trỏ `clients.catalog.base-url` đến HTTP test server (không phải Internet thật).
4. Đặt breaker instance ID **khớp resolver** và config ngưỡng đủ nhỏ để test ổn định.
5. Gửi số response `503` có kiểm soát, chờ/state-check cho đến khi breaker OPEN.
6. Gọi thêm một request và kiểm tra **fallback được dùng** nhưng **test server không nhận thêm HTTP request**.
7. Cho phép probe HALF_OPEN bằng state/test clock phù hợp, trả `200` và kiểm tra phục hồi theo policy.
8. Kiểm tra rằng `401/404` không bị trả placeholder khi contract không cho phép.

Một kịch bản cấu hình minh họa:

```text
Breaker instance: catalog_read_summary
Sliding window:   10
Minimum calls:     5
Failure threshold: 50%

Gửi đủ response 503 để vượt threshold -> OPEN
Gửi request mới:
    expect fallback verified=false
    expect backend request count không tăng
Cho breaker thử HALF_OPEN:
    server trả 200
    expect probe được phép và metric phản ánh kết quả
```

**Không đoán rằng cứ ba lỗi là breaker OPEN**: phải xét số mẫu tối thiểu, sliding window, exception predicate và retry. Test cần **reset breaker state** hoặc dùng instance ID riêng; trạng thái từ test trước có thể làm test sau thất bại ngẫu nhiên.

### 25.1. Kiểm thử timeout và network fault độc lập

Một mock responder chỉ trả `503` **không chứng minh connect timeout**. Muốn test transport:

- TCP connect không hoàn tất trong giới hạn hoặc connection bị từ chối;
- Server chấp nhận request nhưng trì hoãn response;
- Server trả headers rồi ngắt giữa body;
- Gateway trả `504` trước timeout client;
- POST đã ghi side effect nhưng response bị mất;
- Proxy/LB đóng stale keep-alive connection;
- TLS certificate sai và client từ chối an toàn.

Ghi **số request backend thực nhận**, tổng attempt và kết quả fallback. Không chỉ nhìn exception ở Java rồi tự suy luận server chưa xử lý.

## 26. Ma trận kiểm thử chính sách fallback

| Tình huống | HTTP/network | Kỳ vọng |
| --- | --- | --- |
| Catalog khỏe | `200` JSON đúng | Dữ liệu thật, `verified=true` |
| Catalog thiếu SKU | `404` | NotFound theo contract, không trả fake product |
| Credential sai | `401/403` | Báo lỗi auth, không che bằng fallback |
| Quá quota | `429` + `Retry-After` | Throttle/retry phù hợp; có thể degrade chỉ UI tùy chọn |
| Service tạm lỗi | `503` | Placeholder `verified=false` nếu policy cho phép |
| Gateway timeout | `504` HTTP | Phân biệt gateway status với local timeout |
| JSON 200 sai schema | Decoder/contract failure | Không coi là dữ liệu authoritative |
| DNS/TLS lỗi | Không có HTTP response | Phân loại transport failure |
| Connection reset | Lỗi I/O | Retry chỉ khi an toàn |
| Circuit OPEN | Request bị chặn trước transport | Backend count không tăng; fallback/exception |
| HALF_OPEN probe thành công | `200` | Breaker ghi nhận phục hồi |
| Cache hết TTL | Dữ liệu stale quá giới hạn | Không trả cache như dữ liệu mới |
| Fallback phụ thuộc mạng cũng lỗi | Dependency phụ trợ hỏng | Không retry vô hạn; báo lỗi rõ |
| Reservation success | `201` receipt hợp lệ | Ghi nhận thành công thực |
| Reservation đã commit, response mất | Transport failure | Không giả success; tra cứu/đối soát |
| Retry không idempotency | POST bị gửi lại | Test phát hiện nguy cơ tạo trùng |
| 3 tầng retry | Nhiều attempt tới backend | Đếm và giới hạn tổng attempt |
| Peak traffic + upstream chậm | Pool/thread bị sử dụng nhiều | Bulkhead/timeout/breaker bảo vệ tài nguyên |

**Assert cả tính đúng đắn nghiệp vụ, không chỉ việc có callback/fallback.** Với data degradation phải kiểm tra flag/variant, với ghi phải đảm bảo không có receipt giả, với OPEN phải kiểm tra backend request count.

## 27. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Thêm `fallback` là circuit breaker tự bật.” | Cần dependency, property enabled và bean wiring phù hợp. |
| “Fallback chỉ chạy khi breaker OPEN.” | Một request lỗi khi CLOSED cũng có thể đi vào fallback. |
| “Breaker OPEN sẽ hủy tất cả in-flight request.” | Chủ yếu chặn request mới; in-flight có lifecycle riêng. |
| “Breaker là timeout.” | Cần connect/read timeout và deadline tổng độc lập. |
| “Fallback trả DTO nghĩa là nghiệp vụ thành công.” | Dữ liệu có thể placeholder/stale; phải đánh dấu và kiểm tra. |
| “404 luôn chứng minh dependency bị lỗi.” | Có thể là kết quả NotFound hợp lệ của API. |
| “429 là server đã sập.” | Có thể là quota/rate limiting; cần policy riêng. |
| “`fallbackFactory` tự động retry.” | Factory chọn implementation fallback; retry là cơ chế khác. |
| “`fallback` và `fallbackFactory` nên dùng cùng nhau.” | Chọn một cơ chế phù hợp cho client. |
| “Cache có dữ liệu nghĩa là đủ mới để checkout.” | Dùng stale data tùy contract và loại tác vụ. |
| “Timeout POST nghĩa là server chưa commit.” | Response có thể mất sau commit; kết quả chưa rõ. |
| “Idempotency-Key tự bảo vệ POST khi chỉ gửi header.” | Server phải thực thi hợp đồng idempotency. |
| “Retry nhiều lần luôn giúp hồi phục nhanh.” | Có thể tạo retry amplification và quá tải. |
| “OPEN rồi thì không cần bulkhead hay rate limiter.” | Mỗi cơ chế bảo vệ loại tài nguyên khác nhau. |
| “Order API trả 200 nghĩa là mọi upstream khỏe.” | Fallback có thể che sự cố; cần metric riêng. |
| “Cấu hình một ID Resilience4j bất kỳ sẽ tác động đúng Feign client.” | Tên instance phải khớp resolver/version thực tế. |
| “Feign declarative interface đồng nghĩa non-blocking.” | Feign thường là HTTP client đồng bộ, caller vẫn chờ. |
| “Mọi exception nên được tính là breaker failure.” | Phải phân loại 4xx, cancel, contract và network. |

## 28. Checklist triển khai production

1. **Dependency:** Spring Cloud OpenFeign, Spring Cloud CircuitBreaker và Resilience4j có tương thích Spring Boot BOM không?
2. **Kích hoạt:** `spring.cloud.openfeign.circuitbreaker.enabled` có được bật trên môi trường cần thiết và test đúng không?
3. **Bean:** `@FeignClient` được scan, fallback/factory là Spring bean đúng kiểu và không cấu hình xung đột?
4. **Tên circuit:** ID từ Feign method có khớp Resilience4j instances/metrics, không va chạm overload?
5. **Threshold:** sliding window, minimum calls, failure/slow rate, OPEN wait, HALF_OPEN probe đã dựa trên tải chưa?
6. **Phân loại lỗi:** `404`, `401/403`, `429`, `503`, transport error, decoder error được xử lý đúng contract?
7. **Fallback an toàn:** có flag `verified/degraded/source` hoặc variant domain, không trả dữ liệu giả cho quyết định quan trọng?
8. **Thao tác ghi:** fallback không tạo receipt giả; có idempotency key và tra cứu/đối soát khi kết quả chưa rõ?
9. **Timeout:** Feign connect/read timeout, TLS/proxy/gateway timeout và operation deadline có phù hợp?
10. **Retry:** đã biết Retryer, service retry, gateway/mesh; tổng attempt, backoff và quota được giới hạn?
11. **Isolation:** bulkhead, rate limiter, connection pool và thread budget đủ bảo vệ khi breaker chưa OPEN?
12. **Cache:** cache key, TTL, timestamp, tenant/authorization scope và policy stale được xác định rõ?
13. **Observability:** breaker state, rejected calls, fallback outcome, status, lỗi transport, retry/latency metrics được ghi không lộ PII?
14. **Test:** đã có unit test fallback/fail-closed, integration OPEN/HALF_OPEN và network test với backend request count?
15. **Vận hành:** có dashboard, cảnh báo, runbook và quy trình khôi phục state/manual override?

## 29. Tổng kết

**Spring Cloud OpenFeign** giúp mô tả HTTP client bằng interface. Khi kết hợp với **Spring Cloud CircuitBreaker** và một implementation như Resilience4j, những lời gọi này có thể được giám sát, từ chối khi dependency đang lỗi và chuyển sang **`fallback`** hoặc **`fallbackFactory`**. Circuit breaker giảm **cascading failure**, nhưng không thay thế timeout, retry policy, connection pool, bulkhead hay deadline của nghiệp vụ.

**Fallback không đồng nghĩa thành công.** Với mô tả sản phẩm phụ trợ, placeholder hoặc cache có đánh dấu `verified=false` có thể là trải nghiệm giảm cấp hợp lý. Với tồn kho để xác nhận đơn, thanh toán, reservation và kiểm tra quyền, ứng dụng phải **fail closed, giữ trạng thái chưa xác định và đối soát** thay vì tự tạo kết quả thành công.

Đối với module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, một HTTP client đáng tin cậy phải tách interface Feign, transport, resilience policy và adapter nghiệp vụ; phân loại HTTP status so với lỗi network; phối hợp retry/timeout/idempotency; quan sát cả lỗi gốc và số lần fallback; kiểm thử số request thực sự đi tới backend. Chỉ khi **giữ đúng sự thật nghiệp vụ** và có khả năng quan sát đầy đủ, fallback mới tăng độ tin cậy thay vì âm thầm che giấu sự cố.
