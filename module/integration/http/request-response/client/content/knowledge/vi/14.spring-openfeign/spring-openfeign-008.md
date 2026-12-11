# Retryer và khác biệt giữa Feign gốc với Spring Cloud OpenFeign

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy không chỉ gửi đúng URI, method, headers và body: nó còn phải xác thực đúng, phân loại phản hồi và lỗi mạng, quản lý timeout/connection pool, đồng thời tránh tạo tác dụng phụ trùng khi một request bị gửi lại. Với **OpenFeign**, câu hỏi “có tự retry không?” dễ có câu trả lời sai vì **Feign gốc** và **Spring Cloud OpenFeign** có **mặc định khác nhau**.

Bài thuộc chương **Spring Cloud OpenFeign**, tập trung vào `feign.Retryer`, `RetryableException`, `ErrorDecoder`, cấu hình cho từng client, tính an toàn/idempotency của request, và kiểm thử số lần gửi thực tế. Ví dụ dùng Java 17+, Feign và một Spring Boot/Spring Cloud release train tương thích; tên artifact và chữ ký API cần được kiểm chứng trên phiên bản dự án. Host `api.partner.example` chỉ minh họa.

> **Điểm quan trọng:** Feign core có `Retryer.Default` để thử lại một số lỗi có thể khôi phục; Spring Cloud OpenFeign theo cấu hình mặc định của các nhánh được tài liệu hóa tạo bean `Retryer.NEVER_RETRY`, **vô hiệu hóa retry tự động tại tầng Feign**. Cả hai không mặc nhiên retry mọi HTTP 500/503.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Feign core `Feign.builder()` với `@FeignClient` do Spring Cloud tạo.
2. Giải thích chính xác nhiệm vụ của `Retryer.Default`, `Retryer.NEVER_RETRY`, `RetryableException` và `ErrorDecoder`.
3. Phân loại lỗi I/O, status HTTP và những trường hợp `Retry-After` có thể ảnh hưởng retry.
4. Cấu hình Retryer theo **một Feign client**, không vô tình bật retry cho tất cả client trong ứng dụng.
5. Hiểu `Retryer.clone()`, cách đếm attempt, giới hạn thời gian và nguy cơ block thread.
6. Phân biệt **body phát lại được** với **HTTP operation an toàn/idempotent**, đặc biệt với POST thanh toán.
7. Ngăn retry chồng tầng ở Feign, transport, load balancer, Spring Retry và Resilience4j.
8. Dùng MockWebServer/JUnit để kiểm thử method, header, raw body, status, lỗi và số HTTP request thật.
9. Thiết kế metrics/tracing phân biệt logical call và physical attempts.

## 2. So sánh Feign core và Spring Cloud OpenFeign

**OpenFeign core** tạo client proxy từ Java interface và Feign contract, thường dùng `@RequestLine`, `@Param`, `@Headers`. Ứng dụng tự chọn builder, encoder, decoder, transport và retryer.

**Spring Cloud OpenFeign** tạo bean client bằng `@FeignClient`, mặc định dùng hợp đồng Spring MVC (ví dụ `@GetMapping`), tích hợp Spring message converters, cấu hình theo tên client, service discovery/load balancing khi dùng, và các bean tùy chỉnh.

| Khía cạnh | Feign core | Spring Cloud OpenFeign |
| --- | --- | --- |
| Khởi tạo | `Feign.builder().target(...)` | `@EnableFeignClients`, `@FeignClient` |
| Annotation request | `@RequestLine`, `@Param` | `@GetMapping`, `@PostMapping`, `@PathVariable` |
| Contract mặc định | Native Feign | Spring MVC contract |
| Serializer | `Encoder`/`Decoder` của Feign | Tích hợp Spring message converters trong cấu hình thông dụng |
| Retryer mặc định | `Retryer.Default` | **`Retryer.NEVER_RETRY`** |
| Cấu hình | Java `Feign.Builder` | Bean riêng, `@FeignClient(configuration=...)`, properties |
| Transport | `Client` implementation do builder sử dụng | HTTP client do cấu hình Spring Cloud chọn (JDK/OkHttp/Apache tùy bản) |
| Error mapping | `ErrorDecoder` | Vẫn dùng cơ chế Feign `ErrorDecoder` |
| Retry khác ngoài Feign | Code ứng dụng tự triển khai | Có thể thêm Spring Retry, Resilience4j, LoadBalancer |

**Không coi Spring Cloud OpenFeign là một implementation khác của `Retryer`.** Nó sử dụng Feign nhưng chọn retryer mặc định khác. Việc thay retryer ở Spring **không thay thế** timeout, connection pool hoặc chiến lược nghiệp vụ.

### 2.1. Vì sao thay mặc định có ý nghĩa?

Giả sử `GET /v1/orders/A-42` gặp một lỗi truyền tải tạm thời:

- **Feign core** có thể nhận `RetryableException` và retry theo `Retryer.Default`.
- **Spring Cloud OpenFeign** với `NEVER_RETRY` thường trả exception ngay tại tầng Feign.
- Nếu tầng service gọi client bên trong `@Retryable`, request vẫn có thể được gửi lại.
- Một số lỗi có thể được xử lý lại ở HTTP transport/gateway/load balancer, tùy cấu hình.

Muốn xác nhận hệ thống sẽ gửi bao nhiêu HTTP requests, phải kiểm tra **toàn chuỗi call** và đếm request thực ở server, không chỉ đọc tên class retryer.

## 3. Luồng xử lý retry trong Feign

~~~mermaid
flowchart TD
    A["Feign proxy method"] --> B["RequestTemplate + Encoder"]
    B --> C["HTTP Client / network"]
    C --> D{"Kết quả lần thử?"}
    D -- "2xx" --> E["Decoder trả DTO"]
    D -- "HTTP 4xx/5xx" --> F["ErrorDecoder -> Exception"]
    D -- "I/O / transport" --> G["Feign phân loại/wrap exception"]
    F --> H{"RetryableException?"}
    G --> H
    H -- "Không" --> I["Trả lỗi cho caller"]
    H -- "Có" --> J["Retryer.continueOrPropagate"]
    J --> K{"Còn attempts và policy cho phép?"}
    K -- "Không" --> I
    K -- "Có" --> L["Backoff / thử lại"]
    L --> B
~~~

Đây là **mô hình khái niệm**, không khẳng định từng internal class/branch giữ nguyên giữa mọi phiên bản.

**Ba đối tượng cốt lõi:**

- **`ErrorDecoder`** nhận response lỗi HTTP, quyết định trả Java exception nào. Nó không có nhiệm vụ tự gửi lại request.
- **`RetryableException`** báo một lỗi mà pipeline Feign **có thể xem xét retry**. Nó không chứng minh method/idempotency an toàn.
- **`Retryer`** được gọi khi Feign cần quyết định **tiếp tục hay ném lỗi** trên `RetryableException`. Nó không tự xử lý mọi HTTP response status.

Không nên diễn giải `503 Service Unavailable` = `RetryableException` trong mọi trường hợp. Phụ thuộc `ErrorDecoder`, header `Retry-After` và phiên bản Feign.

## 4. Feign core: Retryer.Default và NEVER_RETRY

Interface dùng Feign annotations gốc:

~~~java
import feign.Headers;
import feign.Param;
import feign.RequestLine;

interface CoreOrdersApi {
    @RequestLine("GET /v1/orders/{id}")
    @Headers("Accept: application/json")
    String getById(@Param("id") String id);
}
~~~

Tạo proxy bằng Feign core với retry có giới hạn:

~~~java
import feign.Feign;
import feign.Retryer;

CoreOrdersApi client = Feign.builder()
        .retryer(new Retryer.Default(
                200,   // period ban đầu: milliseconds
                1000,  // maxPeriod: milliseconds
                3))    // maxAttempts, gồm attempt đầu
        .target(CoreOrdersApi.class, "https://api.partner.example");

String json = client.getById("A-42");
~~~

Trong triển khai `Retryer.Default` thường dùng, tham số thứ ba là **số attempts tối đa tính cả attempt đầu**, chứ không phải “ba retries bổ sung”. Hai giá trị thời gian là **khoảng backoff**, không phải connect/read timeout hoặc deadline tổng. Cấu hình không có nghĩa mọi lỗi 503 đều khiến client thử đủ ba lần.

Tắt retry ở tầng Feign core:

~~~java
CoreOrdersApi client = Feign.builder()
        .retryer(Retryer.NEVER_RETRY)
        .target(CoreOrdersApi.class, "https://api.partner.example");
~~~

Ở cả hai ví dụ, `String` chỉ để minh họa HTTP response; với JSON DTO thật cần encoder/decoder phù hợp. Feign core contract không tự hiểu annotation `@GetMapping` của Spring nếu không cài `SpringMvcContract` hoặc contract tương thích.

### 4.1. Feign core mặc định retry cái gì?

Feign core có logic **thử lại một số lỗi I/O** khi chúng được biểu diễn dưới dạng `RetryableException`, và một số `RetryableException` do `ErrorDecoder` tạo. Không nên khái quát thành “Feign tự retry mọi `IOException` hoặc mọi 5xx”, vì khả năng tạo exception retryable và mức độ phục hồi phụ thuộc kiểu lỗi, Feign version và transport.

Đặc biệt, timeout **sau khi gửi POST** là trường hợp nguy hiểm: server có thể đã ghi giao dịch rồi response bị mất. Kể cả Feign coi lỗi mạng là retryable, nghiệp vụ có thể **không cho phép resend**.

## 5. Spring Cloud OpenFeign: mặc định tắt retry tại tầng Feign

Một Feign client thông dụng trong Spring:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "partnerOrders",
        url = "${partner.orders.base-url}")
public interface PartnerOrdersClient {

    @GetMapping("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);
}
~~~

Bật registration:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = PartnerOrdersClient.class)
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Khi không override `Retryer`, Spring Cloud OpenFeign ở các nhánh có tài liệu tương ứng tạo `Retryer.NEVER_RETRY`. Điều này làm **retry tự động do chính Feign điều phối bị tắt**. Một HTTP response lỗi vẫn được chuyển thành Feign exception theo decoder/status handling, và exception I/O vẫn được ném ra caller.

### 5.1. Vì sao mặc định thận trọng hữu ích?

Với `POST /payments` hoặc `POST /orders`, sau khi body đã được gửi, client mất kết nối không biết chắc server có lưu dữ liệu hay không. Tự gửi lại có thể tạo giao dịch thứ hai. Không tự retry ở tầng Feign cho phép **tầng nghiệp vụ có idempotency key, truy vấn trạng thái và deadline** quyết định thử lại có an toàn không.

Đánh đổi là GET có thể thất bại sớm dù lỗi tạm thời. Nếu GET thực sự safe theo contract, hãy **bật retry có chủ đích** cho client/operation tương ứng và kiểm thử.

### 5.2. NEVER_RETRY không có nghĩa đúng một HTTP exchange

`Retryer.NEVER_RETRY` không loại bỏ mọi khả năng có thêm request:

- **Spring Retry `@Retryable`** hoặc retry service layer bên ngoài Feign.
- **Resilience4j Retry** hoặc vòng retry do ứng dụng viết.
- Retry/connection recovery ở **HTTP transport** bên dưới (theo engine/config).
- Retry do **Spring Cloud LoadBalancer** nếu đã cấu hình.
- Redirect hoặc authentication handshake có thể tạo thêm HTTP exchanges.
- Proxy/gateway cũng có thể nhận rồi chuyển tiếp nhiều lần.

Vì vậy phải đo actual request count trên server/gateway thay vì chỉ đọc class `Retryer`.

## 6. HTTP 503, ErrorDecoder và RetryableException

Một response HTTP là kết quả **đã tới tầng ứng dụng** và có status. Một exception I/O có thể xảy ra trước khi có response hoàn chỉnh. Feign phân loại chúng khác nhau.

| Tình huống | Feign thường thấy | Retry ngay? |
| --- | --- | --- |
| HTTP 200 | Decode response thành DTO/String | Không |
| HTTP 400/415 | `FeignException` hoặc custom error exception | Không, cần sửa request |
| HTTP 401/403 | Exception theo status | Không retry y nguyên token/quyền |
| HTTP 404 | Exception hoặc giá trị tùy `dismiss404`/policy | Không mặc định retry |
| HTTP 429/503, có Retry-After | Default decoder **có thể** tạo `RetryableException` | Retryer và budget quyết định |
| HTTP 503 không Retry-After | Default decoder thường tạo exception status | Không giả định Retryer được gọi |
| HTTP 500 | HTTP error | Không phải mọi 500 đều transient |
| Connect/reset/timeout | `RetryableException`/lỗi transport theo Feign version | Cần cân nhắc điểm lỗi và idempotency |
| TLS certificate invalid | Lỗi transport/config | Thường không thử lại y nguyên |

### 6.1. Vai trò của Retry-After

Server có thể trả:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"code":"PARTNER_BUSY"}
~~~

Theo hành vi của nhiều phiên bản Feign, `ErrorDecoder.Default` có thể nhận `Retry-After` hợp lệ và tạo `RetryableException`. Khi đó:

- `Retryer.Default` có thể đợi và thử lại trong giới hạn.
- `Retryer.NEVER_RETRY` **không thử lại** ở tầng Feign.
- Một `Retryer` tùy chỉnh sẽ quyết định theo policy của nó.

`Retry-After` có thể là **số giây** hoặc **HTTP-date**, không phải lúc nào cũng là số nguyên. Cần kiểm tra decoder phiên bản dự án xử lý đúng những định dạng nào, đồng thời giới hạn thời gian chờ theo deadline. Header không tự khiến request an toàn để retry.

### 6.2. Một 503 không Retry-After có được retry không?

**Không mặc nhiên.** `ErrorDecoder.Default` có thể trả `FeignException` thường mà không tạo `RetryableException`, nên `Retryer` không có cơ hội xử lý response ấy. Nếu muốn retry 503 bất kể header, cần một custom decoder/response policy **chủ động** đánh dấu trường hợp đó retryable, nhưng chỉ trong phạm vi endpoint/method cho phép.

Không biến tất cả 4xx/5xx thành `RetryableException` chỉ để “ổn định hơn”. Điều đó có thể retry request JSON sai, credential hết hạn hoặc lệnh thanh toán trùng.

### 6.3. ErrorDecoder tùy chỉnh cho lỗi nghiệp vụ

Ví dụ chuyển 404 thành exception riêng, còn các status khác dùng decoder mặc định:

~~~java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class PartnerErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder delegate = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new OrderNotFoundException(
                    "Đối tác không tìm thấy đơn hàng");
        }
        return delegate.decode(methodKey, response);
    }
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String message) {
        super(message);
    }
}
~~~

Ví dụ không đọc body lỗi, tránh phức tạp hóa lifecycle. Nếu custom decoder cần JSON lỗi, hãy **đọc một lần**, giới hạn kích thước, giữ status/headers quan trọng và đóng nguồn dữ liệu phù hợp. Không đọc body trước rồi mặc nhiên để delegate đọc lại một stream đã tiêu thụ.

### 6.4. RetryableException là tín hiệu kỹ thuật, không phải quyết định nghiệp vụ

Ngay cả khi exception được đánh dấu retryable, nó **không biết** server đã xử lý POST tới đâu. Retryer không có thông tin transaction state của đối tác, và một timeout không chứng minh request đã thất bại ở server. Do đó cần chính sách kết hợp HTTP semantics, khả năng phát lại body, idempotency và deadline.

## 7. Bảng quyết định retry thực tế

| Thao tác / kết quả | Chính sách gợi ý | Điều kiện bổ sung |
| --- | --- | --- |
| GET/HEAD idempotent, connection reset | Retry có giới hạn | Lỗi transient, còn deadline |
| GET trả 429/503 | Có thể retry | Phân loại decoder, Retry-After, backoff, quota |
| PUT thay thế representation ổn định | Có thể | Body replayable, ETag/concurrency contract |
| DELETE đã xóa ở lần đầu | Tùy contract | Idempotent về hiệu ứng, status lần sau có thể 404 |
| PATCH tăng số lượng thêm một | Thường không | Không idempotent nếu thiếu cơ chế chống trùng |
| POST tạo đơn, timeout sau upload | **Không retry mù** | Idempotency key phía server hoặc truy vấn trạng thái |
| POST payment với idempotency key được hỗ trợ | Có thể có kiểm soát | Giữ nguyên key/payload/scope, TTL và deadline |
| HTTP 400/415 | Không | Sửa serialization, method, Content-Type |
| HTTP 401/403 | Không y nguyên | Sửa credential/quyền, có giới hạn refresh |
| HTTP 404 | Thường không | Có thể là kết quả nghiệp vụ bình thường |
| HTTP 500 | Không mặc định | Phân loại tính tạm thời theo hợp đồng |
| TLS trust failure | Không | Sửa cấu hình chứng chỉ, không retry mù |

**Idempotent** nói về **hiệu ứng mong muốn** khi gửi yêu cầu tương đương nhiều lần; không buộc mọi response code giống nhau. **Repeatable body** chỉ nói về khả năng phát lại bytes, không bảo đảm tác dụng phụ không lặp.

## 8. Cấu hình Retryer riêng trong Spring Cloud OpenFeign

Có hai cách chính: **bean theo `@FeignClient(configuration=...)`** hoặc **configuration properties**. Tránh khai báo cùng chính sách ở nhiều nơi không kiểm soát được thứ tự ưu tiên.

### 8.1. Bean riêng của một client

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Đặt class ngoài component scan chung để không áp dụng toàn cục.
@Configuration(proxyBeanMethods = false)
public class PartnerFeignConfiguration {

    @Bean
    Retryer partnerRetryer() {
        return new Retryer.Default(200, 1000, 3);
    }
}
~~~

Gắn cấu hình:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "partnerOrders",
        url = "${partner.orders.base-url}",
        configuration = PartnerFeignConfiguration.class)
public interface PartnerOrdersClient {

    @GetMapping("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);
}
~~~

Cấu hình `PartnerFeignConfiguration` cần **nằm ngoài component scan mặc định** hoặc được tổ chức để chỉ client đó dùng. Nếu `@Configuration` bị component-scan toàn cục, bean có thể vô tình xuất hiện trong parent context và ảnh hưởng những Feign clients khác.

### 8.2. Configuration properties theo client name

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
            retryer: com.example.integration.PartnerRetryer
~~~

`partnerOrders` phải khớp **khóa cấu hình của Feign client** (name/contextId theo release train). Class Retryer cần có cách khởi tạo phù hợp: một implementation có no-arg constructor hoặc bean do Spring quản lý, tùy cách binding của phiên bản. Nếu muốn inject dependency vào constructor, dùng bean tường minh thường dễ kiểm soát hơn.

**Không suy từ YAML rằng client chắc chắn đã đổi Retryer.** Nếu có cả bean/properties hoặc config dùng contextId khác, cần kiểm tra effective configuration bằng integration test.

### 8.3. Độ ưu tiên bean và properties

Trong Spring Cloud OpenFeign thông dụng, **properties có thể được ưu tiên hơn bean configuration** theo mặc định khi cùng định nghĩa thuộc tính. Có flag:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        default-to-properties: false
~~~

Flag này đổi cách ưu tiên khi cấu hình, có thể ảnh hưởng **nhiều Feign clients**. Không bật/tắt toàn cục chỉ để vá một lỗi mà chưa kiểm tra tất cả client và Spring Cloud release train.

### 8.4. Muốn tắt retry tường minh?

~~~java
@Bean
Retryer partnerRetryer() {
    return Retryer.NEVER_RETRY;
}
~~~

Một cách tổ chức hợp lý là tách client/endpoint chỉ đọc và client thao tác ghi nếu policy khác nhau rõ rệt. Retryer per-client không tự suy ra rằng `POST /payments` nguy hiểm hơn `GET /health` nếu bạn dùng chung một client cho cả hai.

## 9. Retryer.clone và trạng thái per-invocation

Feign `Retryer` có hợp đồng lõi:

~~~java
public interface Retryer extends Cloneable {
    void continueOrPropagate(RetryableException e);
    Retryer clone();
}
~~~

Trong cơ chế thông dụng, Feign nhận một **clone của Retryer cho mỗi invocation**, giúp bộ đếm attempts không bị trộn giữa các cuộc gọi đồng thời.

### 9.1. Custom Retryer đơn giản để hiểu lifecycle

~~~java
import feign.RetryableException;
import feign.Retryer;

public final class LimitedRetryer implements Retryer {
    private final int maxAttempts;
    private final long delayMillis;
    private int attempt = 1;

    public LimitedRetryer(int maxAttempts, long delayMillis) {
        if (maxAttempts < 1 || delayMillis < 0) {
            throw new IllegalArgumentException("Sai retry config");
        }
        this.maxAttempts = maxAttempts;
        this.delayMillis = delayMillis;
    }

    @Override
    public void continueOrPropagate(RetryableException cause) {
        if (attempt >= maxAttempts) {
            throw cause;
        }
        attempt++;

        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw cause;
        }
    }

    @Override
    public Retryer clone() {
        // Mỗi invocation có counter mới.
        return new LimitedRetryer(maxAttempts, delayMillis);
    }
}
~~~

**Ví dụ này chưa phải retry policy production:**

- Retry tất cả `RetryableException` đến giới hạn, chưa kiểm tra method/idempotency.
- Delay cố định; thiếu exponential backoff, jitter, Retry-After và deadline tổng.
- `Thread.sleep` **block thread** Feign đồng bộ. Nhiều request cùng retry có thể gây thread exhaustion.
- Với interrupt, flag được phục hồi và exception được propagate; caller còn phải hủy workflow đúng cách.
- Nếu `clone()` trả `this` trong khi counter mutable, nhiều invocations sẽ chia sẻ trạng thái và đếm sai.

Có thể chọn `Retryer.NEVER_RETRY` hoặc `Retryer.Default` tường minh để giảm logic tự viết, nhưng **hai lựa chọn vẫn cần test trên lỗi/endpoint thực**.

### 9.2. Clone không đồng nghĩa copy hết mọi tài nguyên

Các tham số immutable như maxAttempts/delay có thể được dùng chung. Chỉ **mutable per-call state** như attempt counter cần tách riêng. Metrics registry hoặc logger thread-safe có thể được chia sẻ có kiểm soát. Nếu custom Retryer có idempotency key, nó phải được gắn với **logical operation context**, không tự tạo key mới trong mỗi `clone()`.

## 10. Timeout của Feign và tổng deadline

Cấu hình Spring Cloud OpenFeign thường gặp:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
~~~

Giá trị `connectTimeout` và `readTimeout` trong cấu hình thông dụng được biểu diễn bằng **milliseconds**. Luôn kiểm tra binding của phiên bản đang dùng.

| Loại thời gian | Tác dụng | Không có nghĩa |
| --- | --- | --- |
| Connect timeout | Giới hạn thiết lập kết nối mới | Giới hạn tổng HTTP call |
| Read timeout | Giới hạn chờ/đọc theo HTTP transport | Giới hạn mọi lần retry |
| Pool acquire timeout | Thời gian chờ connection từ pool | Giống TCP connect timeout |
| Retry backoff | Chủ động chờ giữa các attempts | Timeout mạng |
| Total deadline | Ngân sách cả nghiệp vụ, retries và backoff | Chỉ một request timeout |

Nếu mỗi attempt có read timeout 5 giây, ba attempts cùng backoff **có thể vượt 15 giây**. Với SLA tám giây, phải áp dụng tổng deadline ở tầng sở hữu workflow và bảo đảm attempts mới không bắt đầu sau khi budget hết.

Một số blocking I/O không bị hủy tức thì chỉ bằng thread interrupt. Cần kiểm thử connector/engine cụ thể, tránh khẳng định “timeout sẽ lập tức hủy mọi request đang bay”.

## 11. Retry-After, backoff và jitter

Một response có thể hướng dẫn chờ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

hoặc:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` có thể là số giây (delta-seconds) hoặc HTTP-date. Chính sách production cần xử lý cả hai nếu API đối tác hỗ trợ, kiểm tra clock skew, giới hạn tối đa và **không ngủ vượt deadline**.

Backoff tăng dần thường dùng:

\[
d(n) = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Với `d0=200 ms`, các khoảng cơ bản là 200, 400, 800, 1600 ms trước khi chạm trần. **Jitter** giảm tình trạng nhiều instances retry cùng lúc sau một lỗi chung. Retry storm là vấn đề thực: thêm attempts khi upstream quá tải có thể làm sự cố nặng hơn.

Không giả định `Retryer.Default` tự có đầy đủ jitter/total deadline hay đã xử lý mọi cách viết `Retry-After`. Khi cần rate-limit tuân thủ nghiêm ngặt, xác minh behavior của Feign version và dùng policy cấp nghiệp vụ/gateway nếu cần.

## 12. Repeatable body khác idempotent operation

Giả sử client POST tạo đơn với body JSON. Feign có thể encode lại JSON theo từng attempt, nhưng **vẫn không thể biết server đã xử lý thành công hay chưa**.

~~~mermaid
sequenceDiagram
    participant C as Feign client
    participant S as Server đối tác
    C->>S: POST /v1/payments, Idempotency-Key=K
    S->>S: Ghi giao dịch theo K
    S--xC: Response bị mất
    Note over C: Timeout không chứng minh chưa thanh toán
    C->>S: Retry POST cùng K (chỉ khi hợp đồng cho phép)
    S-->>C: Trả kết quả giao dịch K, không tạo trùng
~~~

Phải phân biệt:

1. **Lỗi transient?** Thử lại có khả năng giúp xử lý sự cố không?
2. **Body replayable?** Encoder/stream có thể phát **đúng bytes** một lần nữa không?
3. **Operation idempotent?** Server nhận yêu cầu lặp có tạo cùng hiệu ứng mong muốn không?
4. **Còn budget?** Có đủ attempts, deadline và downstream capacity không?

Với POST có `Idempotency-Key`, chỉ retry khi đối tác thực sự triển khai lưu khóa/chống trùng, biết scope/TTL và quy tắc payload. **Không sinh key mới ở mỗi attempt**; làm vậy có thể biến retry thành một giao dịch mới.

### 12.1. Entity/stream chỉ dùng một lần

Multipart file upload, live stream hoặc InputStream do caller cung cấp có thể **không rewind** được. Một attempt đã đọc hết nguồn có thể khiến attempt kế tiếp gửi body thiếu hoặc rỗng. Retryer không tự làm lại nguồn.

Cần kiểm tra:

- Encoder có buffer hết bytes hay stream; mức dùng RAM của upload lớn.
- Nguồn có ổn định và mở lại được không.
- Dữ liệu có thay đổi giữa attempts (timestamp, boundary, random nonce)?
- Hash ở server của từng attempt có giống nhau khi contract đòi byte-for-byte không?
- API có hỗ trợ resumable upload hoặc chunk-level integrity không?

**Repeatable body là thuộc tính kỹ thuật, không phải giấy phép retry.** Một file ổn định có thể upload lại đúng bytes nhưng server vẫn tạo hai tài nguyên nếu thiếu idempotency.

## 13. Retry nhiều tầng và chi phí thật

~~~mermaid
flowchart LR
    A["Service method"] --> B["Spring Retry/Resilience4j"]
    B --> C["Feign Retryer"]
    C --> D["HTTP transport"]
    D --> E["Load balancer / gateway"]
    E --> F["Upstream"]
~~~

Sơ đồ chỉ mô tả các **vị trí có thể có retry**; không khẳng định tất cả được bật hoặc thứ tự chính xác ở mọi cấu hình.

Giả sử Spring Retry cho 3 lần gọi service, Feign retryer cho tối đa 3 attempts mỗi lần. Tình huống xấu có thể tạo **9 HTTP attempts** trước khi tính đến các lần thử nội bộ khác. Nếu 100 clients cùng chịu lỗi 503, số lần gửi tăng mạnh mà downstream đang quá tải.

**Thiết kế khuyến nghị:** quy định một tầng **sở hữu tổng attempt budget và deadline**, rồi cấu hình các tầng còn lại phù hợp. Với GET idempotent, một retry policy tập trung thường đủ. Với POST thanh toán, đặt policy ở tầng có thể đối soát nghiệp vụ và idempotency key.

### 13.1. Circuit breaker không thay thế retry

Circuit breaker hạn chế gọi upstream khi thấy nhiều lỗi; retry có thể tăng số calls lúc upstream đang lỗi. Hai cơ chế phối hợp cần rõ thứ tự và thống kê. Nếu fallback trả kết quả dự phòng sau một POST timeout, **không suy ra POST chắc chắn thất bại**; cần xác minh trạng thái giao dịch.

### 13.2. Redirect có thể phát lại request body

Redirect `307/308` yêu cầu giữ method/body nếu follow; `301/302` có thể thay POST thành GET tùy client policy. Feign Retryer và redirect không đồng nghĩa, nhưng **cả hai có thể tạo HTTP exchanges mới**. Nếu đích đổi origin:

- Không tự chuyển bearer token/cookie sang host không tin cậy.
- Không cho phép HTTPS→HTTP downgrade trái policy.
- Kiểm tra host, port, scheme và allowlist để tránh SSRF.
- Kiểm tra body replayability và số hop/total deadline.

## 14. Kiểm thử Retryer qua MockWebServer

Một unit test chỉ nhìn class `Retryer` không chứng minh điều gì về request thực. **MockWebServer** mở server HTTP trên loopback, xếp response theo thứ tự và đếm request đến server. Ví dụ dùng Feign core, JUnit 5 và `com.squareup.okhttp3:mockwebserver:4.12.0` (test scope).

### 14.1. Test NEVER_RETRY: một 503 thì dừng

~~~java
import static org.junit.jupiter.api.Assertions.*;

import feign.Feign;
import feign.FeignException;
import feign.RequestLine;
import feign.Retryer;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class FeignNeverRetryTest {
    interface Probe {
        @RequestLine("GET /probe")
        String get();
    }

    @Test
    void neverRetrySendsOneRequest() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("busy"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            Probe api = Feign.builder()
                    .retryer(Retryer.NEVER_RETRY)
                    .target(Probe.class, server.url("/").toString());

            assertThrows(FeignException.class, api::get);
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test có `Retry-After` để kiểm tra `NEVER_RETRY` ngay cả khi decoder có thể đánh dấu response là retryable. Kết luận của test chỉ áp dụng **tầng Feign core** trong cấu hình đó; Spring Cloud có thể có thêm transport/resilience khác.

### 14.2. Test Default khi ErrorDecoder tạo RetryableException

~~~java
import static org.junit.jupiter.api.Assertions.*;

import feign.Feign;
import feign.RequestLine;
import feign.Retryer;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class FeignDefaultRetryTest {
    interface Probe {
        @RequestLine("GET /probe")
        String get();
    }

    @Test
    void retriesThenReturnsOk() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("temporarily unavailable"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            Probe api = Feign.builder()
                    .retryer(new Retryer.Default(20, 100, 2))
                    .target(Probe.class, server.url("/").toString());

            assertEquals("ok", api.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Điều kiện của bài test:** Feign core version đang dùng phải có hành vi `ErrorDecoder.Default` chuyển `Retry-After: 0` thành `RetryableException`. Nếu test không đúng kỳ vọng, kiểm tra decoder đang thực sự được cài và dependency Feign core; không tăng retry vô hạn để “chữa” test. Cũng không suy ra 503 **thiếu Retry-After** sẽ tự retry.

### 14.3. Kiểm thử request body/idempotency

Với POST:

- Dùng `RecordedRequest.getMethod()` để assert method **POST** qua tất cả attempts.
- So sánh `getBody().readByteArray()` hoặc SHA-256 để xác nhận payload giữa attempts.
- Kiểm tra header `Idempotency-Key` không thay đổi trong cùng nghiệp vụ.
- Mô phỏng server **đã nhận và ghi giao dịch rồi mất response**; kiểm tra business state trên server, không chỉ status cuối.
- Không retry mọi POST chỉ vì test server trả 503.

Test socket reset/TLS handshake/partial body đòi server/proxy mô phỏng lỗi có chủ đích; một số chính sách ngắt kết nối xảy ra **trước khi server ghi nhận request**, nên `getRequestCount()` không đủ để xác định bytes đã tới server.

## 15. Kiểm thử Spring Cloud OpenFeign trong Spring context

Test Feign core không chứng minh Spring Cloud đã tạo `Retryer.NEVER_RETRY` hay override đúng. Cần integration test dùng **`@FeignClient` thật**, base URL trỏ tới MockWebServer và đếm requests thực.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import feign.FeignException;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(classes = OrdersApplication.class)
class SpringFeignDefaultRetryTest {
    private static final MockWebServer SERVER = startServer();

    @Autowired
    PartnerOrdersClient client;

    private static MockWebServer startServer() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void partnerUrl(DynamicPropertyRegistry registry) {
        registry.add("partner.orders.base-url",
                () -> SERVER.url("/").toString());
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }

    @Test
    void defaultPolicyDoesNotRetryAtFeignLayer() {
        SERVER.enqueue(new MockResponse()
                .setResponseCode(503)
                .addHeader("Retry-After", "0")
                .setBody("busy"));

        SERVER.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

        assertThrows(FeignException.class,
                () -> client.getById("A-42"));
        assertEquals(1, SERVER.getRequestCount());
    }
}
~~~

**Điều kiện:** test trên chỉ có ý nghĩa nếu `partnerOrders` **không có custom Retryer**, không bị service-layer retry bọc ngoài, và không có transport/load-balancer retry bổ sung. Nếu `PartnerFeignConfiguration` của phần 8 đang được gắn vào cùng client, kỳ vọng **một** attempt không còn đúng. Hãy tách test profiles/clients và kiểm tra effective configuration.

Khi chạy nhiều tests cùng server static, request count tích lũy và hàng đợi có thể khiến test phụ thuộc thứ tự. Dùng server/context riêng, dispatcher theo path hoặc quy tắc cô lập thích hợp thay vì dựa vào tests chạy tuần tự.

### 15.1. Ma trận kiểm thử cần có

| Kịch bản | Server / lỗi | Điều xác minh |
| --- | --- | --- |
| Spring default | 503 + Retry-After | Một Feign attempt nếu NEVER_RETRY và không có tầng khác |
| Core default | RetryableException do decoder | Nhiều attempts trong giới hạn |
| 400, 415 | Input sai | Không retry |
| 401, 403 | Credential/quyền | Không gửi lại y nguyên |
| 429/503 có Retry-After | Thời gian chờ từ server | Không vượt budget/deadline |
| 503 thiếu Retry-After | Default decoder | Không giả định đã retry |
| Socket reset | Ngắt kết nối | Phân loại Feign/network exception |
| Timeout sau POST body | Server ghi rồi mất response | Không tạo duplicate side effect |
| Streaming body | One-shot stream | Không gửi lại body thiếu/rỗng |
| Retry nhiều tầng | Feign + Spring Retry | Tổng requests trong giới hạn |
| Pool áp lực | Concurrent calls | Không giữ threads/connections vô hạn |
| Redirect 307/308 | Đích khác path/origin | Method/body/auth đúng policy |
| Deadline hết | Backoff kéo dài | Không gửi attempt sau deadline |

### 15.2. Kiểm chứng cùng mã lỗi nhưng kết quả khác

Cùng một response 503 có `Retry-After` có thể:

- Được Feign core `Retryer.Default` thử lại rồi nhận 200.
- Bị Spring Cloud OpenFeign `Retryer.NEVER_RETRY` ném ra ngay.
- Bị `@Retryable` ở service layer bắt rồi gọi Feign proxy thêm lần nữa.
- Được transport xử lý thêm ở một pha mạng mà không làm `Retryer` đếm được attempt.

**Chỉ đọc response cuối 200/503 không đủ** để biết hệ thống đã gửi bao nhiêu requests và có gây side effect hay không.

## 16. Observability: theo dõi logical call và HTTP attempts

| Tín hiệu | Nguồn | Lưu ý |
| --- | --- | --- |
| Feign client name | `partnerOrders` | Không dùng tên do người dùng nhập làm metric tag |
| URI template | `/v1/orders/{id}` | Không log raw order ID/email/token |
| HTTP method | GET/POST/... | Phân loại policy retry theo operation |
| Final status/exception | Feign proxy/caller | Không cho biết toàn bộ các attempts |
| Attempts thực | Transport/gateway/server logs | Đối chiếu với Retryer metrics |
| Retry reason | ErrorDecoder/I/O/Resilience layer | Ghi rõ tầng nào kích hoạt |
| Backoff thực | Retryer/Retry policy | So với Retry-After và total deadline |
| Pool leased/pending | HTTP engine | Retry storm có thể làm pool nghẽn |
| Idempotency result | Server/business state | Không log key nhạy cảm |
| Correlation ID | Request-scoped context | Giữ theo logical operation qua retries |

`Logger.Level.FULL` của Feign có thể ghi headers/body, rất dễ lộ `Authorization`, token, cookie hoặc dữ liệu thanh toán. Không bật logging toàn bộ traffic production nếu chưa có redaction và giới hạn phù hợp. Với metrics, chỉ dùng downstream/method/URI template/status class và loại lỗi đã chuẩn hóa để tránh cardinality lớn.

Nếu request cuối thành công sau ba attempts, nên có **hai số liệu khác nhau**: logical operation success và HTTP attempt errors/successes. Gộp chúng làm một sẽ khiến tỷ lệ lỗi upstream bị che khuất.

## 17. Những sai lầm thường gặp

**“Feign core và Spring Cloud OpenFeign có cùng retry mặc định.”** Không. Spring Cloud OpenFeign thường đặt `Retryer.NEVER_RETRY`, khác default ở core.

**“HTTP 503 luôn được Retryer xử lý.”** Không. Feign cần tạo `RetryableException`; 503 không tự chứng minh điều đó.

**“Có Retry-After là chắc chắn request được gửi lại.”** Không. Decoder, retryer và budget đều phải cho phép.

**“NEVER_RETRY đảm bảo upstream nhận đúng một request.”** Không tuyệt đối: transport, gateway, redirect hoặc tầng service khác có thể tạo exchanges mới.

**“POST có byte array JSON phát lại được thì idempotent.”** Không. Repeatability không ngăn server tạo hai đơn.

**“Timeout nghĩa server chưa xử lý.”** Không. Response có thể thất lạc sau khi side effect đã hoàn tất.

**“maxAttempts=3 nghĩa ba retries bổ sung.”** Không với `Retryer.Default` thông dụng: ba là số attempts tối đa tính cả lần đầu.

**“Một Retryer mutable dùng chung thread-safe.”** Không. `clone()` phải tách state per-invocation.

**“Cấu hình Retryer trong class @Configuration nào cũng chỉ áp dụng một Feign client.”** Không. Component scan có thể khiến bean ảnh hưởng toàn cục.

**“Properties và bean có cùng ưu tiên trên mọi bản Spring Cloud.”** Không nên giả định; kiểm tra effective configuration.

**“Chỉ cần readTimeout để giới hạn tổng retry.”** Không. Mỗi attempt, backoff, connect/pool wait cộng dồn.

**“Retry ở Feign và Resilience4j cùng lúc luôn tốt hơn.”** Có thể nhân attempts, gây retry storm và trùng giao dịch.

**“Mock exception đủ để test retry.”** Không. Cần request count/body ở server kiểm thử thật.

## 18. Checklist triển khai

- [ ] Đã xác nhận Feign core/Spring Cloud/Boot/transport versions tương thích.
- [ ] Biết **effective Retryer** của từng named client.
- [ ] Biết ErrorDecoder nào tạo `RetryableException` cho status/Retry-After.
- [ ] Quy định operation nào được retry và operation nào không.
- [ ] Kiểm tra body có phát lại **đúng bytes** hay không.
- [ ] Với POST/PATCH có side effect, xác nhận idempotency/đối soát server.
- [ ] Xác định maxAttempts, deadline tổng và backoff/jitter.
- [ ] Cấu hình connect, read và pool acquire timeout riêng theo transport.
- [ ] Không để retry lồng tầng vượt tổng ngân sách.
- [ ] Custom Retryer `clone()` đúng per-call và xử lý interrupt.
- [ ] Không gửi credential/body nhạy cảm tới redirect target không đáng tin.
- [ ] Đo số requests đến server, không chỉ logical invocation count.
- [ ] Kiểm thử 400/401/429/503, socket reset, partial upload và lost response.
- [ ] Metrics/logs đã che token, PII, nội dung giao dịch.

## 19. Bài tập tổng hợp

Bạn có hai Feign clients: một client GET tra cứu đơn và một client POST thanh toán.

1. Tạo client Feign core với `Retryer.Default(200, 1000, 3)`. Dùng MockWebServer trả lỗi retryable rồi 200; đếm số HTTP requests.
2. Thay bằng `Retryer.NEVER_RETRY` và xác minh request count chỉ bằng 1 trong điều kiện test.
3. Dùng `@FeignClient` Spring Cloud OpenFeign không override, chạy một integration test với 503 + Retry-After, xác nhận policy hiệu lực.
4. Cấu hình `Retryer.Default` chỉ cho client GET, không để `@Configuration` bị quét toàn cục.
5. Tạo một custom `LimitedRetryer` và chứng minh bộ đếm không bị chia sẻ giữa hai calls đồng thời.
6. Thử 429, 503 có/không Retry-After, kết hợp ErrorDecoder; giải thích tại sao cùng status cho kết quả khác nhau.
7. Giả lập POST thanh toán được server ghi rồi cắt response. Giữ `NEVER_RETRY` nếu chưa có cơ chế chống trùng; khi thêm idempotency, xác minh không tạo hai giao dịch.
8. Thêm `Retry-After`, backoff và deadline tổng; đo elapsed time và requests, không sleep sau khi hết ngân sách.
9. Bật thêm Spring Retry ở service layer để quan sát retry lồng nhau; sau đó cấu hình một tầng sở hữu tổng budget.
10. Ghi metric theo logical operation, attempts thực, status, lỗi, upstream; bảo đảm logs không chứa body/token nhạy cảm.

### Câu hỏi tự kiểm tra

**1.** Mặc định khác nhau chính ở đâu?  
**Đáp án:** Feign core có `Retryer.Default`, Spring Cloud OpenFeign thông dụng tạo `Retryer.NEVER_RETRY`.

**2.** Feign Retryer nhận mọi HTTP 503 không?  
**Đáp án:** Không. Một response chỉ được đưa tới Retryer khi pipeline tạo `RetryableException` theo decoder/xử lý lỗi.

**3.** `Retryer.NEVER_RETRY` có nghĩa chỉ một HTTP request vật lý không?  
**Đáp án:** Không tuyệt đối. Các tầng khác có thể retry, redirect hoặc phát sinh thêm exchanges.

**4.** Vì sao cần `Retryer.clone()`?  
**Đáp án:** Để mỗi invocation có state riêng như attempt counter, tránh lỗi khi nhiều calls đồng thời.

**5.** Một `RetryableException` sau POST có chứng minh server chưa ghi thanh toán không?  
**Đáp án:** Không. Client có thể mất response sau khi server đã thực hiện side effect.

**6.** Feign `readTimeout=5000` có phải deadline năm giây cho ba attempts không?  
**Đáp án:** Không. Read timeout là timeout ở pha đọc, còn các attempts/backoff có thể cộng dồn.

**7.** Tại sao cần MockWebServer đếm request?  
**Đáp án:** Vì status cuối không cho biết client đã gửi lại bao nhiêu lần; test server ghi nhận traffic thực.

**8.** Điều kiện nào cần trước khi retry POST tạo đơn?  
**Đáp án:** Lỗi đáng retry, body replayable, server bảo đảm idempotency hoặc có cách đối soát, còn attempt/deadline budget.

> **Ghi nhớ:** **Feign gốc** và **Spring Cloud OpenFeign** dùng chung cơ chế `Retryer`/`RetryableException` nhưng **khác retryer mặc định**. Retry chỉ an toàn khi lỗi và policy cho phép, body phát lại được, **ngữ nghĩa nghiệp vụ tránh side effect trùng**, và toàn bộ attempts nằm trong deadline. Hãy cấu hình chính sách tường minh, kiểm thử traffic thực và quan sát đủ mọi tầng retry.
