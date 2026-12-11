# Tích hợp HttpComponentsClientHttpRequestFactory với Spring

## 1. Bối cảnh: Spring cần một HTTP transport đáng tin cậy

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, ứng dụng cần gọi API bên ngoài với URI, header, HTTP method, xác thực, timeout, retry có kiểm soát, connection pooling, quan sát và khả năng phục hồi trước lỗi mạng. Bài thuộc chương **Apache HttpClient 5** và tập trung vào cách dùng **`HttpComponentsClientHttpRequestFactory`** để đưa Apache HttpClient 5 vào HTTP client **đồng bộ** của Spring.

Ví dụ: một dịch vụ quản lý đơn hàng dùng Spring gọi `https://partner.example.com/orders/{id}`. Đối tác đôi khi phản hồi chậm, trả 429/503 hoặc đóng kết nối bất thường. Ứng dụng muốn tiếp tục sử dụng API Spring `RestClient` hoặc `RestTemplate` nhưng kiểm soát connection pool và transport của Apache.

Sau bài này, bạn có thể:

- Giải thích vai trò và ranh giới của Spring `ClientHttpRequestFactory` so với Apache `CloseableHttpClient`.
- Cấu hình Apache HttpClient 5 Classic và gắn vào `RestClient` hoặc `RestTemplate`.
- Phân biệt thời gian **chờ lấy connection**, **thiết lập kết nối** và **chờ phản hồi**, đồng thời đặt deadline toàn tác vụ.
- Quản lý vòng đời client/pool, xử lý lỗi HTTP khác lỗi I/O, thiết kế xác thực và retry an toàn.
- Phân biệt tích hợp đồng bộ qua `HttpComponentsClientHttpRequestFactory` với `WebClient` reactive.
- Kiểm thử bằng máy chủ HTTP thật ở localhost, bao gồm tải cao và sự cố mạng.

**Phạm vi phiên bản:** Mã ví dụ dùng **Java 17+**, **Spring Framework 6.1+** (API `RestClient` xuất hiện từ Spring 6.1) và **Apache HttpClient 5.x Classic** tương thích. Spring 6.0 vẫn có `RestTemplate` nhưng chưa có `RestClient`. Các lớp `org.apache.http.*` là của Apache HttpClient 4.x, không phù hợp với tích hợp Spring 6 dùng HttpClient 5. Kiểm tra dependency/BOM và Javadoc **phiên bản đã khóa** trước khi áp dụng cấu hình mở rộng.

## 2. Kiến trúc: Spring API ở trên, Apache transport ở dưới

```mermaid
flowchart TD
    A[Ứng dụng / OrderGateway] --> B[Spring RestClient hoặc RestTemplate]
    B --> C[HttpComponentsClientHttpRequestFactory]
    C --> D[Apache CloseableHttpClient 5 Classic]
    D --> E[PoolingHttpClientConnectionManager]
    E --> F[DNS / TCP / TLS / HTTP 1.1]
    F --> G[API đối tác]
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

**Trách nhiệm từng lớp:**

| Thành phần | Chịu trách nhiệm chính |
|---|---|
| `RestClient` / `RestTemplate` | Tạo request ở mức ứng dụng, convert JSON, cấu hình header, ánh xạ lỗi HTTP, interceptor/observation của Spring. |
| `ClientHttpRequestFactory` | Cầu nối biến request của Spring thành thao tác HTTP của client nền. |
| `HttpComponentsClientHttpRequestFactory` | Adapter **đồng bộ** từ Spring tới Apache HttpClient 5 Classic. |
| `CloseableHttpClient` | Thực thi HTTP, giữ cấu hình redirect, retry ở tầng Apache, xác thực/proxy và quản lý trao đổi I/O. |
| `PoolingHttpClientConnectionManager` | Tái sử dụng kết nối, áp dụng giới hạn tổng/per-route, xử lý thời gian chờ lấy kết nối. |
| Ứng dụng | Deadline tổng, retry nghiệp vụ, circuit breaker, idempotency, concurrency limit, bảo mật và metric. |

`HttpComponentsClientHttpRequestFactory` không tự biến một lời gọi `RestClient` thành non-blocking. `RestClient`/`RestTemplate` dùng API **blocking**, và Apache `CloseableHttpClient` trong ví dụ cũng là Classic blocking.

**Spring `WebClient` khác bản chất:** `WebClient` dùng giao diện reactive `ClientHttpConnector`, không nhận `ClientHttpRequestFactory`. Nếu muốn dùng Apache cho WebClient, phải chọn Apache **async client** và connector reactive phù hợp (`HttpComponentsClientHttpConnector`), không truyền factory Classic vào `WebClient`. Chi tiết ở mục 10.

## 3. Dependency và điều kiện tương thích

Nếu dùng Spring Boot cung cấp dependency management, nên để **Spring Boot BOM** chọn các phiên bản Spring và Apache tương thích. Với ứng dụng Spring Framework thuần, khóa version hoặc dùng BOM phù hợp.

Ví dụ khai báo Maven khi **đã có BOM quản lý phiên bản**:

```xml
<dependencies>
    <!-- Đã có sẵn khi dùng spring-boot-starter-web phù hợp -->
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-web</artifactId>
    </dependency>

    <!-- Client Classic 5.x, kéo theo các thành phần HttpCore cần thiết -->
    <dependency>
        <groupId>org.apache.httpcomponents.client5</groupId>
        <artifactId>httpclient5</artifactId>
    </dependency>
</dependencies>
```

Nếu dự án đã có `spring-boot-starter-web`, không cần khai báo lặp `spring-web`. Nếu **không dùng BOM**, phải khai báo phiên bản cụ thể tương thích; đoạn XML trên sẽ không đủ để Maven resolve dependency.

Các package quan trọng:

```text
org.springframework.http.client.HttpComponentsClientHttpRequestFactory
org.springframework.web.client.RestClient
org.springframework.web.client.RestTemplate

org.apache.hc.client5.http.impl.classic.CloseableHttpClient
org.apache.hc.client5.http.impl.classic.HttpClients
org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder
org.apache.hc.client5.http.config.ConnectionConfig
org.apache.hc.client5.http.config.RequestConfig
org.apache.hc.core5.util.Timeout
```

Tên `HttpComponentsClientHttpRequestFactory` vẫn chứa chữ **HttpComponents**, nhưng với Spring Framework 6, lớp này dùng **Apache HttpClient 5**. Không ép dependency HttpClient 4.x cũ vào project chỉ vì thấy tên lớp.

## 4. Tích hợp chuẩn: tạo Apache client một lần, dùng lại qua Spring

### 4.1. Cấu hình bằng Spring `@Configuration`

Ví dụ đầy đủ sau tạo **một connection pool**, **một Apache Classic client**, và **một Spring RestClient** được liên kết với nhau:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class PartnerHttpConfiguration {

    @Bean(destroyMethod = "close")
    public CloseableHttpClient partnerApacheHttpClient() {
        var connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .build();

        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    public RestClient partnerRestClient(
            CloseableHttpClient partnerApacheHttpClient) {

        var factory = new HttpComponentsClientHttpRequestFactory(
                partnerApacheHttpClient
        );

        return RestClient.builder()
                .baseUrl("https://partner.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

**Diễn giải các quyết định quan trọng:**

1. **`@Bean(destroyMethod = "close")`:** Spring quản lý và đóng Apache client khi application context dừng. Connection manager/pool gắn với client được giải phóng theo vòng đời này. Factory trong ví dụ không được khai báo thành một bean sở hữu client thứ hai, tránh cấu hình shutdown hai nơi.
2. **`setMaxConnTotal(100)`:** giới hạn tổng số kết nối của pool; **`setMaxConnPerRoute(20)`** giới hạn theo route. Đây là ví dụ thiết kế, không phải thông số tối ưu cho mọi dự án.
3. **`setConnectionRequestTimeout(2s)`:** giới hạn thời gian chờ **mượn kết nối từ pool**. Khi có quá nhiều call tới cùng route, request có thể timeout ngay cả khi upstream hoàn toàn khỏe mạnh.
4. **`setConnectTimeout(3s)`:** giới hạn thiết lập kết nối TCP mới ở tầng Apache. Cấu hình này không đảm bảo bao trùm mọi giai đoạn DNS/TLS hoặc kết nối đã tái sử dụng; kiểm chứng thêm khi dùng proxy/mTLS.
5. **`setResponseTimeout(5s)`:** giới hạn chờ phản hồi/I/O ở tầng Apache theo semantics của phiên bản; **không đồng nghĩa deadline 5 giây cho toàn bộ pipeline, tất cả lần đọc body và retry**.
6. **`disableAutomaticRetries()`:** minh họa một chính sách dễ kiểm soát: để **lớp tích hợp/nghiệp vụ** định nghĩa retry rõ ràng. Nếu dùng retry nội bộ của Apache, phải hiểu số attempt và cơ chế phát lại body để tránh retry chồng lớp.
7. **`disableRedirectHandling()`:** buộc ứng dụng xử lý 3xx theo hợp đồng đối tác, tránh tự chuyển request mang header nhạy cảm sang host không mong muốn.
8. **`requestFactory(factory)`:** khiến Spring `RestClient` này thực sự sử dụng Apache client đã cấu hình. Không chỉ thêm dependency vào classpath rồi giả định mọi client của ứng dụng tự động dùng pool này.

**Lưu ý với Spring Boot:** `RestClient.Builder` do Boot cấu hình sẵn có thể mang các customizer, quan sát (observation) và thiết lập chung. Nếu muốn giữ chúng, inject `RestClient.Builder` do Boot cung cấp rồi gọi `builder.requestFactory(factory)` thay vì trực tiếp `RestClient.builder()`. Cần bảo đảm thứ tự customizer không ghi đè request factory cuối cùng.

### 4.2. Vì sao tạo client theo bean, không theo request?

**Sai:**

```java
// Anti-pattern: mỗi lần gọi lại dựng một pool / client mới.
RestClient callClient = RestClient.builder()
        .requestFactory(new HttpComponentsClientHttpRequestFactory(
                HttpClients.createDefault()))
        .build();
```

Việc này làm mất phần lớn lợi ích của keep-alive, tăng TCP/TLS handshake, tạo nhiều connection manager và khiến việc đóng tài nguyên trở nên khó kiểm soát. Nên dùng bean `RestClient`/`RestTemplate` và `CloseableHttpClient` **dùng chung theo upstream/cấu hình**.

Có thể tách **client theo đối tác** khi chính sách timeout, proxy, chứng chỉ, bảo mật hoặc pool khác nhau. Điều cần tránh là “mỗi HTTP call một client” hoặc “một pool khổng lồ mà mọi upstream không có giới hạn riêng”.

## 5. Gọi API bằng Spring RestClient

### 5.1. Một adapter có thể xử lý status và lỗi

Ví dụ sau đặt `Authorization` cho **từng request**, nhận JSON qua Spring converter và ánh xạ lỗi theo hai nhóm: **server có trả HTTP status** và **trao đổi I/O thất bại**.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PartnerOrderGateway {

    private final RestClient client;

    public PartnerOrderGateway(RestClient client) {
        this.client = client;
    }

    public record OrderDto(String id, String state) {}

    public OrderDto getOrder(String orderId, String accessToken) {
        try {
            return client.get()
                    .uri("/orders/{id}", orderId)
                    .header(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
                    .headers(headers -> headers.setBearerAuth(accessToken))
                    .retrieve()
                    .body(OrderDto.class);

        } catch (RestClientResponseException e) {
            // Mặc định retrieve() báo lỗi với 4xx/5xx.
            throw new PartnerHttpStatusException(
                    e.getStatusCode().value(), e);
        } catch (ResourceAccessException e) {
            // Các lỗi I/O như connect, timeout, reset hoặc TLS
            // thường được Spring bọc trong ResourceAccessException.
            throw new PartnerTransportException(e);
        }
    }

    public static final class PartnerHttpStatusException
            extends RuntimeException {
        private final int status;

        public PartnerHttpStatusException(int status, Throwable cause) {
            super("Partner returned HTTP " + status, cause);
            this.status = status;
        }

        public int status() {
            return status;
        }
    }

    public static final class PartnerTransportException
            extends RuntimeException {
        public PartnerTransportException(Throwable cause) {
            super("Partner transport failed", cause);
        }
    }
}
```

**Điểm cần nhớ:**

- `retrieve()` trong `RestClient` áp dụng **status handling mặc định**: 4xx/5xx thường dẫn đến exception nhóm `RestClientResponseException`. Điều này **khác** việc gọi Apache/JDK transport trực tiếp, nơi 404/503 vẫn là một response có status.
- Không đưa `e.getResponseBodyAsString()` trực tiếp vào log: body lỗi có thể chứa PII hoặc bí mật. Nếu cần chẩn đoán, áp dụng giới hạn dung lượng và lọc dữ liệu.
- `ResourceAccessException` thường chứa `IOException` ở chuỗi `cause`. Giữ nguyên cause để phân biệt connect timeout, socket reset, lỗi DNS hoặc TLS. Không coi mọi lỗi transport là HTTP 503.
- `body(OrderDto.class)` có thể trả `null` nếu server không có body (ví dụ HTTP 204); hợp đồng nghiệp vụ cần xử lý trường hợp này.
- Header Bearer phải dùng token do thành phần xác thực an toàn cung cấp; URI/host cho phép phải được kiểm soát để không gửi token tới địa chỉ không tin cậy.

### 5.2. Muốn tự quyết định mọi status? Dùng `exchange()`

Đôi khi API hợp lệ trả 404 nghĩa là “chưa có đơn” và ứng dụng muốn trả `Optional.empty()` thay vì exception. `RestClient.exchange(...)` cho phép đọc status và tự xử lý trong callback. **Các status handler của `retrieve()` không tự được áp dụng trong đường đi `exchange()`**.

Ví dụ mô tả:

```java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.client.RestClient;

Optional<String> result = client.get()
        .uri("/orders/{id}", orderId)
        .exchange((request, response) -> {
            if (response.getStatusCode() == HttpStatus.NOT_FOUND) {
                return Optional.empty();
            }
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "Unexpected status " + response.getStatusCode());
            }
            return Optional.of("Found");
        });
```

Trong ví dụ này, callback cố ý chỉ minh họa **nhánh status**; không parse body. Khi cần trả về dữ liệu, xử lý body **ngay trong callback**, theo kiểu response và converter thích hợp. Không giữ tham chiếu `response.getBody()` rồi đọc sau khi callback hoàn tất, vì Spring quản lý vòng đời response.

`exchange()` phù hợp khi bạn thật sự muốn toàn quyền xử lý status/body. Với trường hợp thông thường, `retrieve()` + mapping lỗi rõ ràng sẽ ngắn và ít lỗi hơn.

## 6. Tích hợp với RestTemplate trong hệ thống cũ

`RestTemplate` cũng dùng `ClientHttpRequestFactory`. Điều này giúp nâng transport sang Apache HttpClient 5 mà chưa cần thay toàn bộ mã gọi REST:

```java
import java.util.List;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

public final class LegacyPartnerClient {

    private final RestTemplate restTemplate;

    public LegacyPartnerClient(CloseableHttpClient apacheClient) {
        var factory = new HttpComponentsClientHttpRequestFactory(
                apacheClient);
        this.restTemplate = new RestTemplate(factory);
    }

    public String getOrderJson(String id, String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(token);

        var entity = new HttpEntity<Void>(headers);

        ResponseEntity<String> response = restTemplate.exchange(
                "https://partner.example.com/orders/{id}",
                HttpMethod.GET,
                entity,
                String.class,
                id
        );

        return response.getBody();
    }
}
```

Client Apache được truyền từ bean do Spring quản lý, **không tạo hoặc đóng lại trong mỗi phương thức**. `RestTemplate` dùng `ResponseErrorHandler` để kiểm soát status; mặc định, 4xx/5xx thường ném `HttpClientErrorException` hoặc `HttpServerErrorException`. Lỗi I/O thường là `ResourceAccessException`.

Đừng lẫn tên:

- **Apache `HttpClient`:** transport thực thi HTTP.
- **Spring `RestClient`:** facade đồng bộ mức ứng dụng, hiện đại hơn `RestTemplate`.
- **Spring `RestTemplate`:** API đồng bộ truyền thống, vẫn hiện diện trong nhiều hệ thống.
- **Spring `WebClient`:** API reactive, connector khác hoàn toàn.

## 7. Timeout và connection pool: những gì factory giúp kiểm soát

### 7.1. Ba mốc timeout độc lập

```mermaid
sequenceDiagram
    participant S as Spring RestClient
    participant P as Apache Pool
    participant U as Upstream
    S->>P: Xin kết nối cho route
    Note over S,P: connectionRequestTimeout
    P->>U: Nếu cần, TCP connect
    Note over P,U: connectTimeout
    S->>U: Gửi HTTP request
    U-->>S: Headers và body
    Note over S,U: responseTimeout / I-O
```

| Tham số | Đặt tại đâu trong ví dụ | Giới hạn chính | Không bảo đảm |
|---|---|---|---|
| Chờ kết nối từ pool | `RequestConfig.connectionRequestTimeout` | Thời gian chờ lease khi pool bận | Tổng thời gian của HTTP call |
| Kết nối mới | `ConnectionConfig.connectTimeout` | TCP connect tới server/proxy | Toàn bộ DNS/TLS/request/retry |
| Chờ phản hồi / I/O | `RequestConfig.responseTimeout` | Thời gian phản hồi ở tầng Apache, tùy socket/client semantics | Deadline từ đầu đến cuối |
| Deadline nghiệp vụ | Tầng dịch vụ/điều phối | Tổng thời gian cho mọi attempt và xử lý body | Không tự có chỉ vì đặt ba timeout ở trên |

Giả sử một lần gọi phải hoàn thành trong **2 giây**, nhưng đã chờ pool 1 giây, connect 1 giây và đợi response 2 giây. Mỗi timeout có thể không vi phạm mà **tổng thời gian đã vượt SLO**. Cần một **deadline end-to-end** do tầng ứng dụng quản lý, đồng thời phân bổ ngân sách cho mỗi attempt và dừng retry khi không đủ thời gian.

Trong Spring, timeout đặt tại `HttpComponentsClientHttpRequestFactory` ở một số phiên bản có thể tương tác hoặc ghi đè `RequestConfig` của Apache. Nên thống nhất một nguồn cấu hình có chủ đích và xác nhận bằng test. Ví dụ chọn **Apache RequestConfig và ConnectionConfig** để dễ thấy phạm vi, không đặt chồng timeout trên factory.

**TLS handshake:** Không giả định `connectTimeout` luôn bao trùm toàn bộ SSL handshake. Apache HttpClient 5 có cấu hình TLS/socket riêng tùy phiên bản; với hệ thống dùng mTLS hoặc proxy, kiểm thử lỗi handshake chậm cụ thể.

### 7.2. Pool bão hòa trông giống điều gì?

Với `setMaxConnPerRoute(20)`, 100 request đồng thời tới cùng route trong mô hình Classic HTTP/1.1 có thể khiến nhiều request phải **chờ lấy connection**, dù server có thể xử lý nhanh. Nếu `connectionRequestTimeout` chỉ 2 giây, một số request thất bại vì **thiếu kết nối rảnh trong pool**.

Cần phân biệt:

- **Pool quá nhỏ**: chờ lease tăng; upstream chưa chắc chậm.
- **Upstream chậm**: connection bị giữ lâu, pool dần đầy.
- **Rò rỉ response**: connection không được trả về pool, dẫn đến tắc nghẽn sau một thời gian.
- **Đặt giới hạn quá lớn**: quá nhiều socket, thread và tải dồn sang upstream, có thể làm sự cố nặng hơn.

**Một pool không phải bộ giới hạn tất cả công việc.** Nên giới hạn tổng số call đang chạy hoặc xếp hàng theo upstream ở tầng ứng dụng; dùng bulkhead/concurrency limit khi cần. Timeout khi chờ connection là một tín hiệu quan sát hữu ích, không nên retry liên tục để “vượt” pool.

### 7.3. Response body và vòng đời kết nối

Khi dùng `retrieve().body(...)` hoặc `RestTemplate.exchange(...)` theo cách thông thường, Spring chịu trách nhiệm đọc và đóng response tương ứng trong pipeline. Tuy vậy, code tự xử lý streaming hoặc dùng `exchange` có thể tạo rủi ro nếu giữ stream ra ngoài vòng đời callback.

Quy tắc:

1. Client và pool **tạo một lần**; không tạo mới theo từng HTTP call.
2. Response phải được **tiêu thụ hoặc đóng**; đừng quên body ở cả nhánh status lỗi.
3. Download lớn phải dùng cơ chế streaming và hạn mức kích thước, tránh `byte[]` hoặc `String` không giới hạn.
4. Đóng client khi shutdown, không đóng trong mỗi call; tránh đóng pool từ nhiều bean với trách nhiệm không rõ ràng.
5. Nếu dùng connection manager **chia sẻ** giữa nhiều Apache clients, phải xác định rõ ai chịu trách nhiệm đóng manager (`setConnectionManagerShared(...)` và lifecycle phù hợp).

## 8. Xử lý lỗi và retry tại ranh giới Spring–Apache

| Tình huống thực tế | Lớp phát hiện / biểu hiện | Hướng xử lý |
|---|---|---|
| 200 + JSON hợp lệ | `RestClient.retrieve().body(...)` | Parse và kiểm tra hợp đồng dữ liệu. |
| 204 No Content | Spring có thể trả `null` body | Xử lý body rỗng theo hợp đồng API. |
| 400/404/409 | `RestClientResponseException` theo mặc định | Phân loại lỗi người gọi/nghiệp vụ, thông thường không retry. |
| 401/403 | HTTP status tại Spring | Kiểm tra token/scope; làm mới token tối đa theo chính sách, không lặp vô hạn. |
| 429 hoặc 503 | HTTP status và có thể có `Retry-After` | Retry giới hạn, đọc `Retry-After` nếu an toàn và còn deadline. |
| TCP reset/DNS lỗi/proxy từ chối | `ResourceAccessException` với cause từ I/O | Phân loại transport; cân nhắc retry có điều kiện. |
| Hết thời gian chờ lấy connection | Cause từ Apache pool/timeout | Theo dõi pool saturation, điều chỉnh concurrency/pool. |
| TLS certificate không hợp lệ | Lỗi SSL/TLS trong chuỗi cause | Sửa truststore/mTLS; không bỏ xác thực chứng chỉ. |

**Đừng dựa vào một catch cho mọi lỗi.** HTTP 503 đã có response; read timeout hoặc connect error là lỗi trước/trong giao tiếp. Nếu bắt `RestClientException` rồi chuyển mọi trường hợp thành “upstream trả 500”, bạn sẽ mất tín hiệu quan trọng để chẩn đoán.

### 8.1. Chọn đúng nơi thực hiện retry

Trong chuỗi `Spring → factory → Apache`, retry có thể được kích hoạt ở **nhiều tầng**: Apache execution/retry strategy, Spring Retry/Resilience4j, hoặc gateway tự viết. Nếu mỗi tầng đều thử ba lần, số attempt thực tế có thể lớn hơn dự tính và kéo dài deadline.

Đặt một retry policy có chủ sở hữu rõ ràng. Ví dụ chọn **tầng dịch vụ** (và tắt retry tự động của Apache trong cấu hình ở mục 4):

- Retry lỗi tạm thời theo whitelist, thường 429/502/503/504 hoặc một số lỗi kết nối; không retry mọi lỗi.
- Chỉ retry phương thức/nghiệp vụ **idempotent**. POST tạo đơn có thể đã thành công trên server khi client mất response; phải có idempotency key do server thực thi hoặc cơ chế đối soát.
- Giới hạn **tổng số attempt** (bao gồm lần đầu), dùng exponential backoff + jitter, tôn trọng `Retry-After` và deadline tổng.
- Nếu tác vụ bị hủy hoặc thread bị interrupt, dừng retry theo chính sách, không làm tiếp một request chỉ vì catch ngoại lệ quá rộng.
- Ghi nhận attempt count, lý do retry và kết quả cuối. Không log token/header nhạy cảm.

Ví dụ quyết định: request GET đang có deadline 3 giây, sau lần đầu nhận 503 với `Retry-After: 5`. **Không nên chờ rồi retry** vì thời gian chờ vượt ngân sách còn lại.

### 8.2. Request body có phát lại được không?

Với upload qua `RestClient`/`RestTemplate` và Apache, một body lớn hoặc streaming có thể **không thể phát lại nguyên vẹn**. Kể cả khi POST có idempotency key, client vẫn cần cơ chế tái tạo body và bảo đảm request idempotency được server hỗ trợ. Đừng giả định mọi request đều có thể retry chỉ vì bạn có một interceptor.

## 9. Bảo mật và quan sát khi dùng Spring cùng Apache

### 9.1. Xác thực, URI, TLS và redirect

- Dùng **HTTPS** và xác minh chứng chỉ/hostname chuẩn; nếu cần truststore riêng hoặc mTLS, tạo cấu hình TLS cho Apache client/connection manager phù hợp với phiên bản. **Không dùng trust-all certificate** trong production.
- Gửi bearer token theo **từng request** hoặc provider có scope rõ ràng, như `headers.setBearerAuth(token)`. Không đưa token vào query string/URL.
- Kiểm soát base URL/host allowlist; mã hóa đúng path/query parameter qua URI builder. Không để input người dùng điều khiển hostname rồi vô tình gửi Authorization đến server khác (SSRF hoặc lộ token).
- Chỉ cho redirect khi chính sách đối tác cho phép, đặc biệt với header Authorization, cookie và request body. Ví dụ cấu hình đã tắt redirect tự động.
- Nếu sử dụng corporate proxy, kiểm tra cả CONNECT/TLS và xác thực proxy; đừng giả định timeout kết nối trực tiếp sẽ hoạt động y hệt qua proxy.

### 9.2. Observability cần cả Spring và Apache

Tầng Spring thường có interceptor, observation/metrics/tracing; tầng Apache có logging và khả năng quan sát transport/pool cụ thể. Hai tầng bổ sung nhau.

```mermaid
flowchart LR
    A[OrderGateway] --> B[Spring Observation / tracing]
    B --> C[RestClient]
    C --> D[Apache connection pool]
    D --> E[Upstream]
    D -.-> F[Pool metrics]
    C -.-> G[HTTP status và lỗi I/O]
    B -.-> H[Latency / trace span]
```

Một số tín hiệu nên thu thập:

| Tín hiệu | Ý nghĩa |
|---|---|
| `upstream`, method, endpoint template, status | Tỷ lệ lỗi theo đối tác mà không tạo cardinality quá cao. |
| p50/p95/p99 thời gian gọi HTTP | Phát hiện upstream chậm và đuôi độ trễ dài. |
| Pool leased/available/pending connections | Phân biệt bão hòa pool với upstream response chậm. |
| Lỗi connect, response timeout, connection lease timeout | Định vị giai đoạn lỗi trước khi chọn retry. |
| Attempt count, retry reason, final outcome | Phát hiện retry storm, policy không hiệu quả. |
| Correlation ID / trace context | Liên kết outbound call với inbound request và downstream. |

Spring Boot thường có các cơ chế Observation/Micrometer khi dependency và cấu hình phù hợp; **chỉ gọi `RestClient.builder()` thủ công không bảo đảm đã tự động bật tracing**. Nếu dùng Boot, ưu tiên builder được cấu hình qua container; xác minh span/metric phát sinh bằng test hoặc môi trường chạy.

**Không log** bearer token, `Cookie`, mật khẩu, private key, request/response body nhạy cảm, hoặc URL query chứa secret. Không bật wire logging toàn bộ ở production mà chưa có cơ chế redaction và kiểm soát truy cập.

## 10. Ranh giới với Spring WebClient và HTTP/2

`HttpComponentsClientHttpRequestFactory` chỉ tích hợp vào **Spring HTTP client đồng bộ**. Không dùng nó cho `WebClient`, vì `WebClient` dùng `ClientHttpConnector` và mô hình reactive stream.

| API Spring | Mô hình | Transport Apache phù hợp |
|---|---|---|
| `RestTemplate` | Blocking | `HttpComponentsClientHttpRequestFactory` + Apache Classic |
| `RestClient` | Blocking | `HttpComponentsClientHttpRequestFactory` + Apache Classic |
| `WebClient` | Reactive | `HttpComponentsClientHttpConnector` + Apache **Async** phù hợp, hoặc Reactor Netty mặc định phổ biến |

Ví dụ ý tưởng tích hợp reactive, **tách biệt** với bean Apache Classic:

```java
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;
import org.springframework.http.client.reactive.HttpComponentsClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

CloseableHttpAsyncClient asyncClient = HttpAsyncClients.createDefault();
asyncClient.start(); // Cần quản lý đóng client khi ứng dụng shutdown.

WebClient webClient = WebClient.builder()
        .clientConnector(new HttpComponentsClientHttpConnector(asyncClient))
        .baseUrl("https://partner.example.com")
        .build();
```

Đây là snippet minh họa API khi dependency Spring WebFlux/Apache async tương thích, chưa phải cấu hình production: cần biến async client thành bean được quản lý vòng đời, đặt pool/timeout/TLS/metric phù hợp và xử lý cancellation/backpressure.

**HTTP/2:** Apache **Classic** trong ví dụ chủ yếu dùng HTTP/1.1; các khả năng HTTP/2 của Apache HttpClient 5 gắn với stack async/chế độ giao thức phù hợp. Đừng kết luận rằng gắn `HttpComponentsClientHttpRequestFactory` vào `RestClient` tự động mang lại HTTP/2 multiplexing.

Nếu mục tiêu là blocking trên virtual thread, `RestClient` vẫn có thể phù hợp khi giới hạn concurrency và pool rõ ràng. Nếu mục tiêu là reactive end-to-end, đánh giá `WebClient` và connector theo mô hình bất đồng bộ.

## 11. Kiểm thử tích hợp để xác nhận transport thật

Có hai lớp kiểm thử khác nhau:

1. **Unit/client API test:** Spring `MockRestServiceServer` có thể kiểm tra cách tạo request, header và mapping status theo mock. Tuy nhiên mock request factory có thể **bỏ qua Apache network stack**, nên test loại này **không chứng minh pool/timeout/TLS Apache**.
2. **Integration test qua HTTP thật:** Chạy WireMock, MockWebServer hoặc `com.sun.net.httpserver.HttpServer` ở localhost và gửi request thực qua `HttpComponentsClientHttpRequestFactory`. Đây mới là nơi đo connect/read/pool và hành vi đóng kết nối.

Bộ kịch bản đề xuất:

| Tình huống test | Điều phải xác minh |
|---|---|
| 200 JSON và 204 rỗng | Deserialize đúng, không lỗi khi body vắng. |
| 400/404/429/503, có hoặc không `Retry-After` | Spring status handler đúng; không coi là lỗi I/O; retry đúng policy. |
| Server chậm trả headers hoặc từng chunk body | Quan sát timeout thực tế, deadline tổng và cleanup. |
| Server ngắt socket giữa body | Exception transport được giữ nguyên cause; không trả dữ liệu thành công một phần. |
| 50–100 request đồng thời tới cùng route | Số leased/pending, timeout chờ pool, latency p95/p99 và giới hạn đồng thời. |
| Nhiều host, một host chậm | Giới hạn per-route có cô lập tương đối; bulkhead ứng dụng không bị starvation. |
| Proxy/TLS handshake thất bại | Không bỏ xác thực TLS, không retry lỗi chứng chỉ vô hạn. |
| Shutdown khi đang gọi | Apache client/pool giải phóng có kiểm soát, không rò socket/thread. |
| Redirect sang host lạ kèm Authorization | Không vô tình gửi token ra ngoài allowlist. |
| POST gửi thành công nhưng mất response | Không retry gây tác dụng phụ trùng lặp khi thiếu idempotency. |

### 11.1. Kiểm tra request factory có thật sự được dùng

Khi debug một dự án Spring, hãy xác minh:

- `RestClient` cụ thể được inject vào gateway là bean đã gọi `requestFactory(factory)`.
- `HttpComponentsClientHttpRequestFactory` nhận đúng `CloseableHttpClient` đã cấu hình; không tồn tại bean `RestClient` khác dùng transport mặc định.
- Mọi timeout và pool limit quan trọng được đo trong test server chậm và test concurrency; không chỉ nhìn tên cấu hình.
- Khi dùng Spring Boot builder customizers, kiểm tra request factory sau khi áp dụng các cấu hình bổ sung.

Một integration test cần phát hiện được ít nhất một khác biệt giữa cấu hình pool nhỏ và pool lớn, cũng như timeout chờ connection. Nếu kết quả luôn như nhau, có thể test chưa tác động vào tầng Apache như dự tính.

## 12. Tình huống thực hành: thiết kế gateway cho hai đối tác

**Yêu cầu:** Dịch vụ Spring gọi:

- Đối tác **Orders API**: GET/POST JSON, p95 mục tiêu dưới 700 ms, tối đa 30 call đang hoạt động, hỗ trợ idempotency key cho POST.
- Đối tác **Reports API**: download file lớn, thường hoàn thành sau vài chục giây; tải tối đa 5 file đồng thời.
- Ứng dụng phải tránh để download chậm chiếm hết tài nguyên dành cho đơn hàng và không để lỗi mạng gây retry storm.

**Bài làm:**

1. Thiết kế **hai nhóm HTTP client/pool** hoặc giới hạn route/bulkhead rõ ràng; phân tích vì sao chỉ tăng `setMaxConnTotal` không đủ.
2. Tạo bean `CloseableHttpClient` và `RestClient` cho Orders bằng `HttpComponentsClientHttpRequestFactory`; gắn timeout chờ pool, connect, response phù hợp.
3. Tạo client riêng hoặc cơ chế streaming/download cho Reports; giới hạn dung lượng đĩa và dọn file tạm khi download thất bại.
4. Ánh xạ status 404/429/503 và lỗi kết nối thành loại lỗi ứng dụng khác nhau; bảo đảm không log Authorization.
5. Kiểm thử 100 GET tới Orders đồng thời với 5 download kéo dài; đo pool pending, p95, tỷ lệ timeout và retry.
6. Giải thích cách áp dụng deadline nghiệp vụ cho GET và idempotency key cho POST; chỉ retry khi an toàn và còn ngân sách.
7. Kiểm tra lifecycle trong Spring: shutdown đóng client/pool, không có bean sở hữu connection manager hai lần.

**Tiêu chí đạt:** Dùng đúng factory Apache 5; pool được tái sử dụng; status HTTP và transport error được phân biệt; retry không nhân đôi; có metrics; test chứng minh một upstream chậm không làm nghẽn toàn bộ HTTP client.

## 13. Những sai lầm thường gặp

- **Dùng Apache HttpClient 4.x với Spring 6:** Sai package `org.apache.http.*` và không tương thích factory mong đợi client 5.x.
- **Nghĩ thêm `httpclient5` là đủ:** Không cấu hình `requestFactory` hoặc không xác minh bean thực tế đang sử dụng transport mong muốn.
- **Tạo client/pool cho từng request:** Không tái sử dụng kết nối, rò tài nguyên, tăng handshake và độ trễ.
- **Dùng `responseTimeout` làm deadline toàn tác vụ:** Bỏ sót thời gian chờ pool, DNS/TLS, xử lý body và nhiều lần retry.
- **Tăng pool vô hạn khi có timeout:** Có thể đẩy quá tải sang upstream; phải đo pending/leased và đặt concurrency limit.
- **Retry cả trong Apache lẫn Spring:** Làm số attempt khó dự đoán, tăng độ trễ và nguy cơ tạo side effect.
- **Coi HTTP 503 là exception transport:** Mất status/`Retry-After` và dẫn đến chính sách retry thiếu chính xác.
- **Dùng factory Classic cho WebClient:** Không đúng interface; WebClient dùng `ClientHttpConnector`.
- **Log toàn bộ request/response để debug:** Có thể lộ Authorization, cookie, PII và tạo chi phí log lớn.
- **Chỉ test bằng `MockRestServiceServer`:** Không kiểm chứng được socket, pooling, timeout chờ connection hay TLS.

## 14. Tổng kết và câu hỏi tự kiểm tra

- `HttpComponentsClientHttpRequestFactory` là **adapter đồng bộ** từ Spring `RestClient`/`RestTemplate` sang Apache HttpClient 5 **Classic**.
- Cấu hình Apache client/pool dùng chung giúp kiểm soát **max connection tổng/per-route**, timeout lấy connection, connect và chờ response; các timeout này không thay thế deadline nghiệp vụ.
- `RestClient.retrieve()` thường phân loại 4xx/5xx thành exception theo chính sách Spring; lỗi I/O có đường exception khác. Thiết kế retry phải giữ sự phân biệt đó.
- Vòng đời Apache client, body, TLS, Authorization, metrics và kiểm thử network thực tế quyết định độ tin cậy của tích hợp.
- `WebClient` reactive cần connector/async client khác và không thể nhận trực tiếp `HttpComponentsClientHttpRequestFactory`.

**Tự kiểm tra:** Vì sao `connectionRequestTimeout` vẫn xảy ra khi upstream đang khỏe? Cấu hình ở đâu để `RestClient` chắc chắn dùng Apache HttpClient 5? Tại sao 503 với `Retry-After` không giống lỗi socket reset? Vì sao một `MockRestServiceServer` test chạy xanh chưa chứng minh connection pool hoạt động? Nếu phân tích rõ bốn tình huống này, bạn đã nắm được phần cốt lõi của tích hợp Spring–Apache.
