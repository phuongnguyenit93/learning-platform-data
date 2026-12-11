# ClientHttpRequestInterceptor và cấu hình request factory

## 1. Vấn đề cần giải quyết

Một ứng dụng Java gọi dịch vụ Tồn kho qua Spring `RestTemplate`. Mỗi request cần có mã tương quan (`X-Request-ID`), token phù hợp, cấu hình timeout, connection pool và khả năng ghi nhận lỗi. Nếu lặp lại toàn bộ logic ở từng chỗ gọi `getForObject()` hoặc `exchange()`, mã nguồn sẽ khó kiểm soát và dễ phát sinh các hành vi không nhất quán.

Spring phân tách những nhu cầu này thành các lớp có trách nhiệm khác nhau:

- **`ClientHttpRequestInterceptor`:** can thiệp vào request trước khi gửi, và quan sát hoặc xử lý response sau khi nhận. Thường dùng cho correlation ID, header theo chính sách, logging/metrics và một số cơ chế xác thực.
- **`ClientHttpRequestFactory`:** quyết định cách tạo request HTTP thực, sử dụng transport nào, timeout và khả năng kết nối tương ứng.
- **`ResponseErrorHandler`:** quyết định status nào là lỗi và cách biểu diễn lỗi HTTP.
- **`HttpMessageConverter`:** chuyển đổi giữa Java object và request/response body.

Trong chương **Spring RestTemplate** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, bài học tập trung vào **`ClientHttpRequestInterceptor` và cấu hình request factory**. Đây là một phần của mục tiêu rộng hơn: thiết kế HTTP client tích hợp dịch vụ tin cậy, từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường.

Sau bài học, bạn có thể:

1. Vẽ vòng đời `RestTemplate` và xác định vị trí interceptor, request factory, error handler và message converter.
2. Viết interceptor có thể dùng lại, an toàn với nhiều thread, không làm mất response hoặc lộ token.
3. Chọn `SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory` hoặc `HttpComponentsClientHttpRequestFactory` theo yêu cầu transport.
4. Cấu hình timeout, connection pool và vòng đời tài nguyên cho Apache HttpClient 5 khi tích hợp `RestTemplate`.
5. Phân biệt lỗi HTTP với lỗi kết nối; xây kiểm thử cho interceptor và network transport.

> **Phạm vi:** Ví dụ sử dụng phong cách Spring Framework 6.x, Java 17+ và Apache HttpClient 5.x cho những đoạn mã có Apache. Một số API cấu hình/constructor phụ thuộc phiên bản Spring; hãy đối chiếu phiên bản thực tế trước khi tích hợp. `RestTemplate` vẫn xuất hiện trong nhiều ứng dụng hiện có; với HTTP client đồng bộ mới, Spring `RestClient` là một lựa chọn hiện đại hơn trên các phiên bản Spring hỗ trợ.

## 2. Vòng đời thực thi của RestTemplate

`RestTemplate` là HTTP client **đồng bộ**: thread gọi thường chờ cho đến khi xử lý response hoặc lỗi hoàn tất. Interceptor không tự biến nó thành client bất đồng bộ.

```mermaid
flowchart TD
    A["Service nghiệp vụ gọi RestTemplate"] --> B["Tạo URI, method, headers và body"]
    B --> C["HttpMessageConverter ghi request body"]
    C --> D["Interceptor 1"]
    D --> E["Interceptor 2"]
    E --> F["ClientHttpRequestFactory / transport"]
    F --> G["Proxy, mạng và HTTP server"]
    G --> F
    F --> E
    E --> D
    D --> H["ResponseErrorHandler kiểm tra status"]
    H --> I["HttpMessageConverter đọc response body"]
    I --> J["DTO, ResponseEntity hoặc exception"]
```

Sơ đồ khái quát cho một request thông thường. Thứ tự chính xác một số bước nội bộ phụ thuộc cách `RestTemplate` chuẩn bị body, factory và version; **điểm cốt lõi** là interceptor bao quanh `execution.execute(request, body)`, còn factory tạo request đi qua transport.

| Thành phần | Câu hỏi nó trả lời | Không nên giao cho nó |
| --- | --- | --- |
| `RestTemplate` | API gọi GET/POST/PUT/DELETE và phối hợp chuyển đổi, xử lý phản hồi | Quyết định trực tiếp mọi chi tiết TCP socket |
| `ClientHttpRequestInterceptor` | Trước/sau khi gọi HTTP, phải thêm ngữ cảnh hoặc đo đạc gì? | Sửa cấu hình pool/SSL động cho mỗi request |
| `ClientHttpRequestFactory` | Request chạy trên HTTP transport nào và cách tạo request ra sao? | Quyết định nghiệp vụ “hết hàng” khi status 404 |
| `ResponseErrorHandler` | Status nào được coi là lỗi và báo lỗi bằng cơ chế nào? | Thay thế xác thực TLS hoặc timeout |
| `HttpMessageConverter` | Java object được mã hóa/giải mã thành media type gì? | Retry request hoặc chọn địa chỉ backend |

Điểm dễ nhầm: **interceptor chạy trước error handler** trong đường nhận response bình thường. Vì vậy interceptor có thể thấy status 4xx/5xx mà không phải bản thân status đó đã ném ngoại lệ. Ngược lại, lỗi I/O từ transport có thể làm `execution.execute(...)` ném `IOException` trước khi có `ClientHttpResponse` nào để quan sát.

## 3. Giao diện ClientHttpRequestInterceptor

Phương thức chính có dạng:

```java
ClientHttpResponse intercept(
        HttpRequest request,
        byte[] body,
        ClientHttpRequestExecution execution
) throws IOException;
```

Ý nghĩa của ba tham số:

- `request`: chứa URI, method và headers mà interceptor có thể đọc, và trong phạm vi được hỗ trợ có thể thay đổi headers.
- `body`: mảng byte của request body được đưa qua chuỗi interceptor. Với body lớn, việc nắm giữ request body theo dạng byte array có **chi phí bộ nhớ**.
- `execution`: điểm chuyển tiếp sang interceptor kế tiếp hoặc xuống HTTP transport; gọi `execution.execute(request, body)` để thực hiện phần còn lại của pipeline.

Một interceptor thông thường **gọi `execute(...)` đúng một lần**, rồi trả `ClientHttpResponse` cho tầng bên ngoài. Nó có thể thay đổi header và đo thời gian mà không thay đổi nội dung body.

### 3.1. Thứ tự nhiều interceptor

Với danh sách `[A, B, C]` và mỗi interceptor gọi `execution.execute` đúng một lần:

```text
Request đi ra:   A -> B -> C -> HTTP transport
Response đi về:  HTTP transport -> C -> B -> A
```

Nếu interceptor B thay đổi `Authorization` sau A, giá trị mà HTTP transport nhận có thể khác giá trị A quan sát trước đó. Nếu C đọc hết response body, A hoặc `RestTemplate` có thể không đọc được lần tiếp theo. Vì vậy **thứ tự và trách nhiệm interceptor là một phần contract của client**.

Interceptor cũng có thể **short-circuit** mà không gọi `execute`, ví dụ trả về response giả lập để kiểm thử. Nếu cố ý gọi `execute` nhiều lần để retry, cần đánh giá khả năng phát lại body, idempotency, token, deadline và việc đóng từng response; **không viết retry vòng lặp tùy tiện** trong interceptor.

## 4. Ví dụ interceptor gắn correlation ID và đo thời gian

Ví dụ Java dưới đây đảm bảo mỗi request có `X-Request-ID`. Nếu bên gọi đã cung cấp ID hợp lệ, interceptor không ghi đè; khi thiếu ID, nó tạo giá trị mới.

```java
import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class CorrelationInterceptor
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
            LoggerFactory.getLogger(CorrelationInterceptor.class);

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        if (!request.getHeaders().containsKey("X-Request-ID")) {
            request.getHeaders().set(
                    "X-Request-ID", UUID.randomUUID().toString());
        }

        long started = System.nanoTime();
        try {
            ClientHttpResponse response = execution.execute(request, body);
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.info("HTTP method={}, status={}, elapsedMs={}",
                    request.getMethod(), response.getStatusCode().value(),
                    elapsedMs);
            return response; // Để RestTemplate xử lý/đóng response.
        } catch (IOException error) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            LOG.warn("HTTP method={}, transportError={}, elapsedMs={}",
                    request.getMethod(),
                    error.getClass().getSimpleName(),
                    elapsedMs);
            throw error;
        }
    }
}
```

Ví dụ không log toàn bộ URI, query string, header hay body vì chúng có thể chứa tên người dùng, token hoặc dữ liệu nhạy cảm. Trong ứng dụng thật, có thể ghi **tên route chuẩn hóa** (ví dụ `/v1/stocks/{sku}`), tên upstream và trace ID từ một nguồn ngữ cảnh đã kiểm tra.

**Các giới hạn cần hiểu:**

- Thời gian trong interceptor tính đến khi `execution.execute` trả về response. Nó **không nhất thiết bao gồm thời gian giải mã toàn bộ response body** ở tầng `RestTemplate`. Muốn đo latency end-to-end của nghiệp vụ, hãy bổ sung metric ở ngoài lời gọi hoặc instrumentation phù hợp.
- Nếu body được tiêu thụ sau khi interceptor trả về, lỗi đọc/parse body có thể xuất hiện ở tầng sau và không đi qua nhánh `catch IOException` của ví dụ.
- Gọi `getStatusCode()` thường không tiêu thụ body; đọc `response.getBody()` thì khác và cần cân nhắc buffering.
- ID sinh ra khi thiếu ngữ cảnh chỉ là lựa chọn minh họa. Với distributed tracing, nên dùng nguồn context do framework tracing quản lý và truyền ID hợp lệ xuyên các dịch vụ.

## 5. Cài interceptor vào một RestTemplate dùng chung

`RestTemplate` được cấu hình một lần lúc khởi tạo ứng dụng, sau đó tái sử dụng cho các lời gọi. Ví dụ:

```java
import java.util.List;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate();
restTemplate.setInterceptors(List.of(
        new CorrelationInterceptor()
));
```

Khi có nhiều interceptor, nên **thiết lập danh sách hoàn chỉnh lúc startup**. Không sửa danh sách interceptor trong lúc nhiều thread đang gọi HTTP, không lưu `HttpRequest` hoặc thông tin người dùng trong mutable field của singleton interceptor.

Nếu dự án đã có nhiều interceptor:

```java
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Cách thêm này nên thực hiện **trong giai đoạn cấu hình trước khi gửi request**. Với bean được quản lý bởi Spring, các thành phần đăng ký interceptor nên thống nhất thứ tự và tránh vô tình đăng ký cùng một interceptor hai lần. Không dựa vào thứ tự ngẫu nhiên của nhiều bean tùy biến khác nhau để quyết định credential nào được gửi.

### 5.1. Thiết kế interceptor stateless

Một interceptor có thể phục vụ hàng trăm lời gọi đồng thời. Tránh:

```java
// Mẫu SAI: token của request này có thể đè token request khác.
private String lastUserToken;
```

Thay vào đó, truyền token theo từng request, hoặc dùng provider lấy credential theo ngữ cảnh lời gọi. Nếu credential được lấy qua `ThreadLocal`, phải chắc chắn bối cảnh được truyền đúng qua executor/async boundary; không mặc định context tự xuất hiện trên thread bất kỳ.

## 6. Interceptor xác thực: giá trị cố định và giá trị theo request

Có hai tình huống thường gặp:

1. **Machine-to-machine:** adapter chuyên gọi một upstream bằng token của ứng dụng; token có thể được làm mới định kỳ.
2. **On-behalf-of-user:** token hoặc danh tính phụ thuộc người dùng của chính lời gọi hiện tại.

Với cả hai, **không đóng băng một token hết hạn** vào singleton khi ứng dụng khởi động. Một lớp cung cấp credential có thể lấy token hợp lệ trước khi gửi request:

```java
import java.io.IOException;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class BearerTokenInterceptor
        implements ClientHttpRequestInterceptor {

    private final Supplier<String> tokenSupplier;

    public BearerTokenInterceptor(Supplier<String> tokenSupplier) {
        this.tokenSupplier = Objects.requireNonNull(tokenSupplier);
    }

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request, byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        String token = tokenSupplier.get();
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Không có Bearer token hợp lệ");
        }

        request.getHeaders().setBearerAuth(token);
        return execution.execute(request, body);
    }
}
```

`Supplier` ở đây là **contract minh họa**: phần cung cấp token thực sự cần quản lý refresh, thời gian hết hạn, bảo vệ bí mật và phạm vi người dùng. Nếu token thuộc user, việc lấy từ provider phải gắn với đúng request context; không dùng biến toàn cục thay đổi giữa các request.

**Không gắn token cho mọi URL một cách mù quáng.** Nếu client cho phép truyền URL tùy ý hoặc tự theo redirect đến host khác, interceptor có thể tiết lộ Bearer token cho một đích không được phép. Hãy giới hạn hostname/scheme/đích gọi, cấu hình redirect theo chính sách và tách client theo trust boundary khi cần.

`Authorization` là credential dành cho API đích; `Proxy-Authorization` dành cho forward proxy. Hai header có vai trò khác nhau, không thay thế cho nhau.

## 7. Response lifecycle: quan sát nhưng không được làm mất body

Một `ClientHttpResponse` không chỉ có status và headers. Body của nó là một `InputStream` hoặc nguồn dữ liệu có lifecycle. Khi `RestTemplate` xử lý response, converter có thể cần đọc stream này **một lần** để tạo DTO.

Ví dụ interceptor **không tiêu thụ body**:

```java
@Override
public ClientHttpResponse intercept(
        HttpRequest request, byte[] body,
        ClientHttpRequestExecution execution) throws IOException {
    ClientHttpResponse response = execution.execute(request, body);
    int status = response.getStatusCode().value();
    // Ghi metric bằng status, tuyệt đối không đọc response.getBody()
    // chỉ để log payload nếu downstream còn cần body.
    return response;
}
```

Đối với interceptor có mục đích log body, sai lầm thường gặp là:

```java
// Mẫu SAI nếu không có cơ chế buffering/rewind:
byte[] bytes = response.getBody().readAllBytes();
logDebug(bytes);
return response;
// Message converter phía sau có thể không còn byte nào để đọc.
```

**Không tự gọi `response.close()` trước khi trả response cho `RestTemplate`**: làm vậy có thể khiến converter không đọc được body. Nếu interceptor **quyết định tự xử lý** response thay vì chuyển tiếp, nó phải tuân thủ trách nhiệm đóng/giải phóng tài nguyên của nhánh đó. Trong đường thực thi bình thường, `RestTemplate` chịu trách nhiệm kết thúc lifecycle response mà nó sử dụng.

## 8. BufferingClientHttpRequestFactory: khi thực sự phải đọc body nhiều lần

Spring có `BufferingClientHttpRequestFactory`, dùng để cho phép **đọc lại nội dung response** trong các trường hợp cần thiết, thông qua buffering. Ví dụ minh họa:

```java
import org.springframework.http.client.BufferingClientHttpRequestFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory transport =
        new SimpleClientHttpRequestFactory();

RestTemplate restTemplate = new RestTemplate(
        new BufferingClientHttpRequestFactory(transport));
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Đây **không phải** lời khuyên bật buffering cho mọi ứng dụng. Những điểm phải cân nhắc:

- Buffering có thể tăng **bộ nhớ và số lần sao chép dữ liệu** khi request hoặc response body lớn.
- Interceptor nhận request body dưới dạng `byte[]`, vì vậy việc can thiệp vào upload/streaming có thể phá lợi ích streaming hoặc tạo chi phí bộ nhớ ngay cả khi không ghi log body.
- Nếu cần log payload, hãy đặt **giới hạn byte, cắt bớt và che thông tin nhạy cảm**. Tránh log token, cookie, PII, dữ liệu thanh toán hay file nhị phân.
- Tên class và khả năng chọn lọc buffering có khác biệt theo phiên bản Spring; phải kiểm tra API của phiên bản dự án.
- Việc đọc body nhiều lần không khiến lời gọi an toàn để retry: **request body có thể không tái phát được**, còn thao tác ghi có thể đã được server thực hiện.

Trong phần lớn hệ thống, **log status, thời lượng, endpoint đã chuẩn hóa và trace ID** có giá trị quan sát cao hơn mà ít rủi ro hơn so với log toàn bộ request/response body.

## 9. Request factory giải quyết vấn đề gì?

`RestTemplate` là API bậc cao; **`ClientHttpRequestFactory`** tạo đối tượng request dựa trên transport cụ thể. Vì vậy timeout, proxy, pooling, TLS, redirect và các giới hạn giao thức thực tế thường phụ thuộc factory/underlying client.

| Factory phổ biến | Transport nền | Phù hợp khi | Điều cần biết |
| --- | --- | --- | --- |
| `SimpleClientHttpRequestFactory` | `HttpURLConnection` của JDK | Ví dụ đơn giản, ứng dụng nhỏ hoặc khi phù hợp với môi trường | Khả năng pool, proxy và timeout phụ thuộc cơ chế JDK; không có manager Apache cấu hình chi tiết |
| `JdkClientHttpRequestFactory` | `java.net.http.HttpClient` (Java 11+) | Muốn tận dụng JDK HttpClient và cấu hình transport qua client có sẵn | Cần phiên bản Spring tương thích; timeout/redirect/proxy do JDK client và factory quản lý |
| `HttpComponentsClientHttpRequestFactory` | Apache HttpClient 5 ở Spring 6.x | Cần pooling, route limits, proxy/TLS và cấu hình connection chuyên sâu | Phải tạo/giám sát `CloseableHttpClient` và connection manager đúng lifecycle |
| Factory tùy chỉnh | HTTP stack của tổ chức | Có yêu cầu riêng đã kiểm chứng | Phải đảm bảo tương thích contract `RestTemplate` và giải phóng tài nguyên |

**Chọn factory trước khi điều chỉnh timeout.** Nếu ứng dụng đang dùng `SimpleClientHttpRequestFactory` nhưng bạn sửa config của một Apache client không được gắn vào `RestTemplate`, cấu hình đó sẽ không có tác dụng.

### 9.1. Cấu hình factory một lần

`RestTemplate` được thiết kế để tái sử dụng sau khi cấu hình. Nên thiết lập request factory và interceptor **trước khi công bố bean cho các thread sử dụng**. Không đổi factory mỗi lần thực thi request để đạt timeout khác nhau: việc thay đổi cấu hình chia sẻ trong lúc có request đang chạy có thể gây hành vi khó đoán.

## 10. SimpleClientHttpRequestFactory: ví dụ cơ bản

Nếu ứng dụng dùng factory dựa trên `HttpURLConnection`:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000); // millisecond
factory.setReadTimeout(3_000);    // millisecond

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Lưu ý:

- **Connect timeout** chủ yếu giới hạn giai đoạn thiết lập kết nối mạng; không phải tổng thời gian gọi.
- **Read timeout** liên quan thời gian chờ dữ liệu khi đọc; không đảm bảo toàn bộ response body được tải xong trong đúng ba giây.
- Cấu hình thời gian ở đây dùng **milli giây** với API `int` của factory. Các API hiện đại có thể cung cấp overload khác theo version.
- `HttpURLConnection` có chính sách keep-alive/connection reuse của JDK; không mặc định rằng bạn có một Apache-style pool với `maxConnPerRoute`.
- Nếu cần giới hạn chi tiết theo route, thống kê connection manager và phục hồi stale connection, cân nhắc transport chuyên dụng thay vì cố thêm các field HTTP tùy ý.

Đối với HTTPS, **không tắt kiểm tra chứng chỉ hoặc hostname để “chữa” TLS error**. Hãy cấu hình truststore/certificate phù hợp với hệ thống đích.

## 11. Apache HttpClient 5: factory cho connection pool và timeout

Một ứng dụng tải cao thường cần tái sử dụng kết nối, giới hạn số connection và chẩn đoán nghẽn pool. Với Spring 6.x, `HttpComponentsClientHttpRequestFactory` sử dụng **Apache HttpClient 5**. Ví dụ dưới đây chọn **Apache HttpClient 5.2+ Classic** và Java/Spring tương thích.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();

SocketConfig socketConfig = SocketConfig.custom()
        .setSoTimeout(Timeout.ofSeconds(4))
        .setTcpNoDelay(true)
        .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .setRedirectsEnabled(false)
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .setDefaultSocketConfig(socketConfig)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.setInterceptors(java.util.List.of(
        new CorrelationInterceptor()
));
```

Trong ví dụ:

1. **Pool** quản lý tối đa 100 connection và tối đa 20 connection theo route; không phải rate limit request/giây.
2. **`ConnectionConfig.connectTimeout`** liên quan thiết lập connection mới, **`RequestConfig.connectionRequestTimeout`** liên quan thời gian chờ **lease connection từ pool**. Hai bước khác nhau.
3. **`RequestConfig.responseTimeout`** liên quan chờ response trong Classic stack; không tự tạo deadline toàn bộ nghiệp vụ. Socket timeout và response timeout có thể tác động các pha gần nhau tùy cách transport triển khai.
4. **`SocketConfig`** quản lý thuộc tính socket như `SO_TIMEOUT`/TCP_NODELAY; không thay thế request-level timeout.
5. `RestTemplate` được tái sử dụng; **không tạo một Apache client + manager mới cho mỗi HTTP request**.

### 11.1. Ai đóng Apache client và connection manager?

Ở ví dụ trên, `apacheClient` và `manager` cần **sở hữu vòng đời rõ ràng**. Trong một Spring application, nên tạo chúng thành bean, để container shutdown/close đúng cách, tránh giữ socket hoặc thread sau khi ứng dụng dừng. **Không đóng `apacheClient` sau mỗi lần gọi `restTemplate.exchange(...)`** khi các request khác còn sử dụng pool.

Đừng tự ý đóng `ClientHttpResponse` bên trong interceptor đã trả response cho `RestTemplate`. Ngược lại, nếu dùng Apache client trực tiếp với response mở, phải đóng response theo API Apache để giải phóng connection.

### 11.2. Pool cạn gây timeout khác upstream chậm

Giả sử tất cả 20 connection của một route đang được thuê, request thứ 21 phải chờ. Nó có thể thất bại do **connection request timeout (pool lease)** trước khi TCP connect hoặc gửi request tới server. Tăng `responseTimeout` từ ba lên mười giây sẽ **không chữa** lỗi thiếu connection.

Khi chẩn đoán, theo dõi số connection **leased**, **available**, **pending** và giới hạn pool; đồng thời kiểm tra tất cả nhánh lỗi có tiêu thụ/đóng response hay không.

## 12. JdkClientHttpRequestFactory: tận dụng java.net.http.HttpClient

Trên phiên bản Spring hỗ trợ (ví dụ Spring Framework 6.1+), `JdkClientHttpRequestFactory` có thể nhận một `java.net.http.HttpClient` đã cấu hình:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);

RestTemplate restTemplate = new RestTemplate(factory);
restTemplate.getInterceptors().add(new CorrelationInterceptor());
```

Không suy luận JDK `HttpClient.Builder.connectTimeout` là giới hạn toàn bộ thời gian của `RestTemplate.exchange`. Connection reuse, DNS, TLS, đọc body và quá trình xử lý của request có các đặc điểm khác nhau. Spring factory có thêm lựa chọn timeout theo phiên bản; nên cấu hình cụ thể và kiểm thử với HTTP test server.

**Không trộn cấu hình của hai stack:** `PoolingHttpClientConnectionManager` là của Apache, không quản lý connection của JDK `HttpClient`. Nếu factory dùng JDK transport, sửa Apache `RequestConfig` sẽ không ảnh hưởng lời gọi.

## 13. RestTemplate, interceptors và error handler phối hợp thế nào?

Mặc định, `RestTemplate` có `DefaultResponseErrorHandler`, thường coi HTTP **4xx/5xx** là lỗi và ném ngoại lệ thích hợp. Vì vậy:

```java
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<String> result = restTemplate.exchange(
            "https://inventory.example.com/v1/stocks/{sku}",
            HttpMethod.GET,
            null,
            String.class,
            "SKU-42");

    System.out.println("HTTP status: " + result.getStatusCode().value());
    System.out.println("Response body: " + result.getBody());
} catch (HttpStatusCodeException error) {
    System.out.println("Server/proxy trả HTTP status: "
            + error.getStatusCode().value());
    // Có thể đọc error.getResponseHeaders() và body có giới hạn.
} catch (ResourceAccessException error) {
    System.out.println("Lỗi I/O hoặc truy cập transport: "
            + error.getClass().getSimpleName());
}
```

Các nhánh trên chỉ là minh họa; mã production cần **phân loại exception và dữ liệu response** theo API contract. `HttpStatusCodeException` không bao quát tất cả subclass hoặc dạng lỗi trong mọi phiên bản, và `ResourceAccessException` có thể bọc nhiều nguyên nhân khác nhau. Không tự gán lỗi TCP thành “HTTP 500” khi server không trả status.

Một interceptor có thể quan sát `response.getStatusCode()` trước khi `DefaultResponseErrorHandler` biến status 4xx/5xx thành exception. Nếu request thất bại ngay ở DNS/TLS, interceptor sẽ thấy `IOException` (hoặc lỗi liên quan) từ `execution.execute(...)` mà **không có response**.

### 13.1. Tùy biến ResponseErrorHandler khi hợp đồng yêu cầu

Ví dụ một API quy định `404` nghĩa là “SKU chưa tồn tại” và business layer muốn trả `Optional.empty()`. Có hai cách tiếp cận:

- Giữ error handler mặc định, bắt exception phù hợp ở adapter và ánh xạ `404` sang kết quả nghiệp vụ;
- Tùy biến `ResponseErrorHandler` có chủ đích, chỉ khi team muốn quy tắc chung khác mặc định.

**Không thiết lập error handler “bỏ qua mọi 4xx/5xx” chỉ để khỏi viết `catch`.** Nếu làm vậy, converter có thể cố parse JSON lỗi thành DTO thành công, dẫn tới dữ liệu sai hoặc lỗi khó chẩn đoán. Dù chọn cách nào, cần giữ status, headers và schema error body để xử lý đúng.

## 14. Request body, Content-Type và chi phí của interceptor

Interceptor nhận `byte[] body` nên rất thuận tiện khi thêm header hoặc chữ ký request, nhưng cần hiểu chi phí nếu upload hoặc streaming:

- Request JSON nhỏ có thể được giữ trong bộ nhớ để converter/interceptor xử lý.
- File lớn có thể không phù hợp với interceptor yêu cầu toàn bộ request body ở dạng `byte[]`. Phải cân nhắc chế độ streaming, transport và khả năng intercept phù hợp theo Spring version.
- Nếu interceptor ký request dựa trên body, cần canonical hóa đúng **byte thực gửi**, header và URI. Thay đổi body sau khi ký có thể làm chữ ký không hợp lệ.
- Chữ ký hoặc checksum không thay thế kiểm tra `Content-Type`, độ dài body, idempotency và xác thực TLS.
- Không tự đặt `Content-Length` sai với lượng byte thực tế hoặc cố ghi đè các header mà transport cần sở hữu.

Đối với một request:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Accept: application/json
Content-Type: application/json
X-Request-ID: req-12ab
Idempotency-Key: checkout-op-42

{"sku":"SKU-42","quantity":2}
```

`Accept` là định dạng response mong đợi; `Content-Type` mô tả request body. `Idempotency-Key` phải gắn với **một thao tác ghi logic** khi server hỗ trợ idempotency; không tạo một key mới ở mỗi retry của cùng thao tác.

## 15. Timeout, retry và trách nhiệm giữa interceptor với transport

Một cấu hình tốt phải phân biệt:

| Hiện tượng | Thành phần cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Chờ pool cấp connection | Apache connection manager/`RequestConfig` | Pool hết connection, pending tăng |
| Không tạo được TCP connection | Transport connect timeout, DNS, route, proxy | Firewall chặn hoặc upstream không lắng nghe |
| Server phản hồi chậm | Response/read timeout, gateway timeout | Response không có byte dữ liệu trong khoảng chờ |
| Trả `429` hoặc `503` | HTTP status + `Retry-After` + contract | Gateway giới hạn tải hoặc server không sẵn sàng |
| Đã nhận status nhưng lỗi đọc body | Stream/decoder/resource lifecycle | Response bị cắt giữa chừng |
| POST đã xử lý nhưng client timeout | Idempotency/đối soát nghiệp vụ | Có nguy cơ gửi giao dịch trùng |

**Không tự viết retry ngây thơ ngay trong interceptor:**

```java
// Mẫu NGUY HIỂM, không sử dụng:
for (int attempt = 0; attempt < 3; attempt++) {
    response = execution.execute(request, body);
}
```

Lý do:

1. Mỗi lần `execute` có thể gửi lại một request đã gây side effect.
2. Mỗi response phải được xử lý/đóng đúng lifecycle trước khi thử lại.
3. Token, request ID, idempotency key và body replayability có các quy tắc khác nhau.
4. Retry của proxy/gateway/service mesh có thể đã tồn tại, dẫn đến **retry amplification**.
5. Tổng thời gian cần có deadline và backoff, không đơn thuần dựa vào connect/read timeout mỗi attempt.

Để triển khai retry thực tế, xác định **tầng sở hữu chính sách retry**, các điều kiện được phép, giới hạn attempt và ngân sách tổng. Nếu dùng thư viện retry ngoài, hãy đặt ở ranh giới service/adapter phù hợp để có dữ liệu nghiệp vụ quyết định an toàn.

## 16. Proxy, TLS và chính sách redirect

Request factory/transport thường là nơi cấu hình:

- HTTP forward proxy và proxy authentication;
- DNS, TCP connect và connection pool;
- TLS truststore, client certificate nếu cần mTLS, hostname verification;
- Redirect policy và khả năng chuyển credential;
- Connection idle eviction, TTL và stale validation khi stack hỗ trợ.

Những chính sách này **không thuộc về logic thêm header ở interceptor**. Ví dụ, muốn dùng HTTPS qua proxy, cần cấu hình proxy ở HTTP stack; đổi URL thành `http://proxy.example:3128` hoặc thêm header `Proxy-Authorization` vào request đích không thể thay thế cấu hình transport phù hợp.

Nếu gateway trả `504 Gateway Timeout`, `RestTemplate` có thể nhận **một HTTP response status 504** (sau đó error handler xử lý), dù client read timeout còn thời gian. Nếu DNS hoặc TLS thất bại trước response, sẽ **không có status**. Cần quan sát từng hop và phân biệt timeout của gateway với timeout cục bộ.

Không tắt TLS validation hoặc kiểm tra hostname chỉ để giải quyết lỗi cấu hình. Chứng chỉ sai phải được khắc phục bằng trust/material/hostname đúng hợp đồng.

## 17. Kiểm thử interceptor bằng MockRestServiceServer

Spring cung cấp `MockRestServiceServer` để kiểm tra request do `RestTemplate` tạo ra và response mà adapter xử lý, **không cần mở kết nối mạng thật**. Điều này phù hợp để xác minh header, thứ tự hành vi và mapping response.

Ví dụ test với JUnit 5, Spring Test và một interceptor có ID cố định để dễ xác nhận:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.io.IOException;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpRequest;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class RestTemplateInterceptorTest {

    @Test
    void addsCorrelationIdAndReadsJson() {
        RestTemplate template = new RestTemplate();
        template.setInterceptors(List.of(new FixedIdInterceptor()));
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Request-ID", "req-test-1"))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":3}",
                        MediaType.APPLICATION_JSON));

        String body = template.getForObject(
                "https://inventory.example.com/v1/stocks/{sku}",
                String.class, "SKU-42");

        org.junit.jupiter.api.Assertions.assertTrue(
                body.contains("SKU-42"));
        server.verify();
    }

    static final class FixedIdInterceptor
            implements ClientHttpRequestInterceptor {
        @Override
        public ClientHttpResponse intercept(
                HttpRequest request, byte[] body,
                ClientHttpRequestExecution execution) throws IOException {
            request.getHeaders().set("X-Request-ID", "req-test-1");
            return execution.execute(request, body);
        }
    }
}
```

Test kiểm tra interceptor **có thêm ID** và HTTP request được tạo đúng, nhưng **không chứng minh** Apache pool, TCP timeout hoặc SSL thực tế hoạt động. Khi muốn kiểm tra transport, cần một HTTP test server có socket thật hoặc proxy/gateway kiểm thử.

### 17.1. Kiểm thử lỗi HTTP khác lỗi transport

Với mock server, tạo response `404`, `429` hoặc `503` rồi kiểm tra error handler/mapping. Với test server có kết nối thật, tạo các lỗi như TCP reset, response chậm, body bị cắt hoặc server đóng idle connection.

**Không kỳ vọng `MockRestServiceServer` mô phỏng đầy đủ timeout TCP/TLS**: nó chủ yếu kiểm tra hành vi request/response ở mức `RestTemplate`, không kiểm chứng connection manager thực.

## 18. Ma trận kiểm thử end-to-end

| Tình huống | Công cụ phù hợp | Kỳ vọng |
| --- | --- | --- |
| Interceptor thêm header | `MockRestServiceServer` | Đúng `X-Request-ID`, header không bị nhân đôi |
| Interceptor đổi `Authorization` | Mock server + nhiều request đồng thời | Mỗi request nhận đúng token của ngữ cảnh tương ứng |
| Thứ tự interceptor A/B | Mock server + recorder | Request đi A→B, response quay lại B→A |
| HTTP `404`/`503` | Mock response | Interceptor thấy status, error handler ánh xạ theo policy |
| Chỉ quan sát status | Mock response JSON | Converter vẫn đọc được body sau interceptor |
| Logging body có buffering | Mock + response body kiểm soát | Không làm mất body; áp giới hạn kích thước và che dữ liệu |
| Thiếu request factory đúng | Kiểm tra cấu hình bean | Thực sự dùng transport đã chọn, không chỉnh nhầm client |
| Pool lease timeout | Test server giữ response + Apache pool nhỏ | Request pending rồi timeout ở bước chờ pool |
| Connect timeout | Tầng network có kiểm soát | Lỗi transport, không tự bịa status HTTP |
| Read timeout | Test server nhận request rồi giữ im lặng | Lỗi ở giai đoạn chờ dữ liệu, cleanup response |
| Body bị cắt | Test server ngắt giữa response | Lỗi đọc body, không trả DTO thành công |
| Stale keep-alive | Proxy/LB đóng connection idle | Xử lý reset/reconnect theo policy, không retry POST tùy tiện |
| `429 Retry-After` | Test server trả header phù hợp | Giới hạn backoff/attempt theo hợp đồng |
| Redirect sang host khác | Test server tạo redirect | Không phát tán Bearer token ra đích không tin cậy |
| POST commit rồi mất response | Test server ghi trạng thái trước khi cắt kết nối | Không tạo giao dịch trùng; hỗ trợ idempotency/đối soát |

Khi kiểm thử concurrency, dùng latch/barrier để kiểm soát request đang chạy, không chỉ dựa vào `Thread.sleep`. Hãy đo **số request thực tới backend** bên cạnh số lần adapter trả kết quả; retry ở client hoặc proxy có thể khiến hai số khác nhau.

## 19. Sai lầm thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đặt `connectTimeout` rồi cho rằng tổng request bị giới hạn | Body/response có thể kéo dài, request qua nhiều chặng | Phân bổ deadline tổng và kiểm tra từng pha |
| Sửa Apache manager nhưng `RestTemplate` dùng JDK factory | Cấu hình không có tác dụng | Xác minh factory/transport thực tế |
| Tạo `RestTemplate`/Apache pool mới mỗi request | Tốn tài nguyên, mất connection reuse | Khởi tạo client/manager dùng lại, quản lý shutdown |
| Interceptor lưu token user trong mutable field | Rò credential giữa request đồng thời | Lấy token theo request context |
| Interceptor đọc hết response body chỉ để log | Converter phía sau không còn dữ liệu | Tránh đọc body; nếu bắt buộc, buffering có giới hạn |
| Interceptor đóng response trước khi trả lại | Downstream không đọc được body | Giữ lifecycle đúng, để `RestTemplate` xử lý nhánh bình thường |
| Retry bằng cách gọi `execution.execute` nhiều lần | Tạo side effect trùng, rò response | Đặt retry policy tại tầng thích hợp, có idempotency |
| Coi mọi 4xx/5xx là `IOException` | Mất thông tin HTTP status và error body | Dùng status/error handler và phân loại ngoại lệ |
| Log toàn bộ headers/body | Lộ token, cookie, PII; tốn bộ nhớ | Redact, giới hạn byte, ghi metadata an toàn |
| Sửa danh sách interceptor giữa runtime | Hành vi không nhất quán qua các thread | Cấu hình hoàn chỉnh trước khi client được sử dụng |

## 20. Checklist áp dụng cho một HTTP adapter

1. **Scope client:** `RestTemplate` có dành riêng cho một upstream/trust boundary hợp lý hay không?
2. **Transport:** đã chọn đúng `ClientHttpRequestFactory` theo yêu cầu pool, TLS, proxy và giao thức?
3. **Timeout:** đã phân biệt connect timeout, pool lease timeout, read/response timeout và deadline nghiệp vụ?
4. **Interceptor:** mỗi interceptor có trách nhiệm rõ, thứ tự cố định và không lưu trạng thái người dùng dùng chung?
5. **Credential:** token được cấp theo ngữ cảnh và không chuyển sang đích redirect ngoài chính sách?
6. **Request:** URI được encode đúng, method/header/body tuân theo contract và idempotency key có phạm vi logic phù hợp?
7. **Response:** interceptor không làm mất body; error handler giữ status, headers và thông tin lỗi có ích?
8. **Resource:** response/connection được đóng hoặc tái sử dụng đúng, pool không cạn do nhánh lỗi?
9. **Retry:** đã biết tầng nào sở hữu retry, tổng attempt và deadline, đặc biệt đối với thao tác ghi?
10. **Quan sát và kiểm thử:** log/trace/metric không lộ dữ liệu nhạy cảm; có cả mock-level test và network-level test?

## 21. Tổng kết

**`ClientHttpRequestInterceptor` và `ClientHttpRequestFactory` phục vụ hai phạm vi khác nhau.** Interceptor là nơi thích hợp để thêm correlation ID, áp dụng header theo chính sách, thu thập metrics và quan sát HTTP response mà không phá lifecycle body. Request factory quyết định HTTP transport và khả năng kết nối thực tế; có thể dùng `SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory` hoặc `HttpComponentsClientHttpRequestFactory` với Apache HttpClient 5.

Một `RestTemplate` tin cậy cần được cấu hình ổn định, tái sử dụng giữa nhiều request, quản lý timeout và connection pool đúng tầng, bảo vệ token, không làm mất response body, không retry thao tác ghi một cách mù quáng và có kiểm thử cả mock lẫn lỗi mạng thật. Khi phân định rõ **interceptor – request factory – error handler – message converter**, việc sửa lỗi kết nối, timeout, xác thực và xử lý response sẽ chính xác và an toàn hơn.
