# SSL bundle, timeout và transport được cấu hình qua builder

## 1. Mục tiêu bài học và bối cảnh

Bài thuộc chương **Spring RestClient** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Khi một dịch vụ Java gọi HTTPS tới đối tác, lời gọi thành công không chỉ phụ thuộc vào URI, method, header và JSON: ứng dụng còn phải **tin cậy đúng chứng chỉ máy chủ**, có thể xuất trình **chứng chỉ client (mTLS)**, giới hạn thời gian chờ và kiểm soát cách tái sử dụng kết nối.

Spring `RestClient` cho phép ứng dụng dùng một API HTTP đồng bộ, còn các thành phần Spring Boot như `RestClient.Builder`, **SSL bundles** và request factory giúp cấu hình transport. Bài này giải thích cách kết hợp chúng một cách có thể kiểm chứng, không cần tắt xác minh TLS hoặc tạo HTTP client mới cho từng request.

Sau bài học, bạn có thể:

- Phân biệt `RestClient`, `RestClient.Builder`, `ClientHttpRequestFactory` và HTTP transport thực sự.
- Khai báo SSL bundle để dùng truststore và, khi cần, keystore cho mTLS.
- Áp dụng bundle bằng tiện ích `RestClientSsl` của Spring Boot hoặc bằng `SslBundles` để tạo `SSLContext` cho JDK/Apache client.
- Cấu hình connect timeout, read/response timeout, timeout chờ connection pool và deadline tổng.
- Hiểu thứ tự cấu hình builder, vòng đời pool, lỗi HTTP so với lỗi TLS/I/O và giới hạn của retry.
- Kiểm thử chứng chỉ không tin cậy, mTLS, kết nối chậm, server ngắt giữa body và pool quá tải.

**Phạm vi phiên bản:** Các ví dụ dựa trên **Java 17+**, **Spring Framework 6.1+**, **Spring Boot 3.2+** và Apache HttpClient 5.x khi có ví dụ Apache. `RestClient` xuất hiện trong Spring Framework 6.1. API và vị trí package của các tiện ích Boot có thể thay đổi ở dòng Boot mới hơn; sử dụng dependency management/BOM của bản Boot đã khóa và đối chiếu Javadoc trước khi sao chép cấu hình sang bản khác. Những giá trị timeout và kích thước pool sau đây chỉ để minh họa, không phải cấu hình tối ưu mặc định.

## 2. Builder cấu hình API Spring, request factory quyết định transport

`RestClient` là API HTTP **đồng bộ (blocking)** có giao diện fluent. Một `RestClient.Builder` có thể cấu hình base URL, default headers, interceptors, status handlers và **`ClientHttpRequestFactory`**. Factory đóng vai trò cầu nối đến JDK HttpClient, Apache HttpClient 5 hoặc một transport khác.

```mermaid
flowchart TD
    A[Ứng dụng: OrderGateway] --> B[RestClient đã build]
    B --> C[ClientHttpRequestFactory]
    C --> D{Chọn transport}
    D --> E[JDK java.net.http.HttpClient]
    D --> F[Apache HttpClient 5 Classic]
    E --> G[TLS context / timeout / connection reuse]
    F --> H[TLS context / timeout / connection pool]
    G --> I[API HTTPS đối tác]
    H --> I
    J[Spring Boot SSL bundle] --> K[KeyManager / TrustManager / SSLContext]
    K --> G
    K --> H
```

| Thành phần | Chịu trách nhiệm | Điều cần lưu ý |
|---|---|---|
| `RestClient.Builder` | Cấu hình RestClient trước khi tạo instance | Không gửi request; gọi `build()` để tạo client. |
| `RestClient` | Tạo URI, method, header, đọc body, xử lý HTTP status theo API Spring | Blocking; không có backpressure reactive tự động. |
| `ClientHttpRequestFactory` | Chuyển thao tác Spring sang HTTP client nền | Quyết định phần lớn khả năng cấu hình I/O. |
| `SslBundles` / `RestClientSsl` | Cung cấp/cấu hình TLS từ bundle của Boot | Không thay thế kiểm soát hostname và phạm vi host tin cậy. |
| `SSLContext` | Dùng key/trust material cho TLS handshake | Không trực tiếp quyết định toàn bộ timeout hoặc retry. |
| Apache connection manager | Pool tổng, giới hạn per-route, tái sử dụng socket | Phải đóng khi ứng dụng shutdown. |
| Tầng ứng dụng | Deadline tổng, bulkhead, retry, idempotency, telemetry | Không tự có chỉ vì gọi `requestFactory(...)`. |

**Phân biệt quan trọng:** `RestClientSsl` là một tiện ích **cấu hình SSL lên builder** trong môi trường Spring Boot tương thích; `SslBundles` là registry chứa các SSL bundle đã được bind từ cấu hình. Cả hai không phải một HTTP client độc lập.

### 2.1. Nên inject builder đã được Spring Boot cấu hình

Trong ứng dụng Spring Boot được auto-configure phù hợp, ưu tiên inject `RestClient.Builder` qua Spring container. Builder này có thể đã được Boot áp dụng các `RestClientCustomizer`, observation và cơ chế cấu hình chung.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfig {

    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://partner.example.com")
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

Đừng giả định `RestClient.builder()` tạo thủ công hoặc `new RestClient.Builder()` (không phải API sử dụng) tự áp dụng mọi customizer của Spring Boot. Cũng **không mặc định nghĩ Spring Boot tạo sẵn bean `RestClient` cho từng upstream**: ứng dụng cần định nghĩa bean riêng phù hợp với URL, chứng chỉ, token và SLO của đối tác.

Các thành phần như base URL và token phải có phạm vi rõ ràng. Không đặt Bearer token mutable toàn cục trong một client chia sẻ bởi nhiều tenant; hãy gắn token **theo từng request**.

## 3. SSL bundle giải quyết vấn đề gì?

Trong HTTPS, client xác minh chứng chỉ máy chủ và danh tính host để tránh kết nối tới máy chủ giả mạo. Khi đối tác yêu cầu **mutual TLS (mTLS)**, client còn gửi chứng chỉ và khóa riêng của chính mình khi server yêu cầu trong TLS handshake.

Một **SSL bundle** của Spring Boot đóng gói các thành phần liên quan tới TLS: key material, trust material và một số tùy chọn/thiết lập giao thức. Nó giúp **cấu hình TLS bằng tên** thay vì rải đường dẫn truststore, mật khẩu và mã tạo `SSLContext` khắp nhiều class.

| Thành phần | Chức năng | Có cần trong mọi kết nối HTTPS? |
|---|---|---|
| Truststore (hoặc trust certificates) | Những CA/chứng chỉ mà client dùng để xác minh máy chủ | Cần trust material thích hợp; có thể dùng truststore mặc định của JVM. |
| Keystore + private key | Chứng chỉ danh tính và khóa riêng client cho mTLS | Chỉ khi server yêu cầu xác thực client bằng chứng chỉ hoặc có yêu cầu tương tự. |
| `SSLContext` | Kết hợp trust managers, key managers và cấu hình TLS | Transport dùng để thực hiện handshake. |
| Hostname verification | Xác minh chứng chỉ hợp lệ cho hostname trong URI | **Phải được duy trì**, kể cả khi server có CA riêng. |
| TLS handshake | Thương lượng phiên bản, thuật toán, xác minh và thiết lập phiên | Có thể thất bại vì trust, thời hạn chứng chỉ, client cert, tên host, protocol. |

**SSL bundle không tự khiến mọi RestClient dùng TLS đó.** Bạn phải áp dụng bundle cho **đúng** builder/request factory. Nếu có ba đối tác, hãy đảm bảo không vô tình dùng truststore hoặc client certificate của đối tác A khi gọi đối tác B.

### 3.1. Khai báo truststore PKCS12 trong `application.yml`

Ví dụ máy chủ đối tác dùng CA nội bộ không nằm trong truststore mặc định của JVM. Tạo truststore được cấp phát an toàn, rồi khai báo:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner:
          truststore:
            location: file:/etc/integration/tls/partner-truststore.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

Cấu hình này đăng ký bundle tên **`partner`**. Từ khóa cấu hình `jks` của Boot dùng cho các keystore/truststore Java, bao gồm PKCS12 khi khai báo type tương ứng. Đường dẫn ví dụ là đường dẫn trong môi trường triển khai, không yêu cầu lưu secret hoặc truststore vào source repository.

- `location`: vị trí truststore trên hệ thống chạy ứng dụng. Cũng có thể dùng `classpath:...` cho tài nguyên không nhạy cảm được chủ động đóng gói; cần cân nhắc chính sách xoay vòng chứng chỉ.
- `password`: nạp từ secret store/environment; **không ghi mật khẩu thật vào Git, log hoặc exception message**.
- `type`: định dạng keystore, trong ví dụ là `PKCS12`.
- Cấu hình truststore riêng **không phải cơ chế bỏ qua hostname verification**. Chứng chỉ server vẫn phải phù hợp hostname và còn hợp lệ theo policy TLS.

**Sai lầm nghiêm trọng:** Dùng trust-all `TrustManager`, `NoopHostnameVerifier` hoặc tắt TLS validation để “sửa” lỗi môi trường test. Giải pháp đúng là cài đặt CA/chứng chỉ tin cậy và cấu hình hostname khớp với server hoặc sửa chứng chỉ đối tác.

### 3.2. Khi cần mTLS, bổ sung keystore

Nếu đối tác yêu cầu xác thực client bằng chứng chỉ, bổ sung các khóa sau **trong cùng bundle**:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner:
          keystore:
            location: file:/etc/integration/tls/client-identity.p12
            password: ${PARTNER_CLIENT_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/etc/integration/tls/partner-truststore.p12
            password: ${PARTNER_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

`keystore` chứa danh tính client và private key; `truststore` chứa trust material dùng để kiểm tra server. Nếu private key có mật khẩu riêng, cấu hình phần key của bundle theo định dạng file và phiên bản Boot đang dùng.

**mTLS gồm hai hướng xác minh khác nhau:** Server kiểm tra chứng chỉ client; client vẫn phải kiểm tra chứng chỉ server. Việc thêm client keystore không thay thế truststore hoặc hostname verification.

### 3.3. PEM bundle và luân chuyển chứng chỉ

Spring Boot cũng có SSL bundle dựa trên PEM, hữu ích khi nền tảng cấp certificate chain và private key dưới dạng PEM. Lựa chọn PEM hay JKS/PKCS12 phụ thuộc cách cấp phát secret của tổ chức; điều cốt lõi là tách danh tính client khỏi trust material và kiểm soát quyền đọc file.

**Không mặc định hot reload.** Việc thay file certificate/truststore trên đĩa không đảm bảo một `RestClient`/connection pool đã được tạo sẽ tự dùng khóa mới; còn phụ thuộc tính năng reload của bản Boot và HTTP transport thực tế. Cần kế hoạch rotation: cập nhật trust/key, khởi tạo lại context/client nếu cần, xử lý kết nối cũ và kiểm thử sau rotation.

## 4. Cách 1: Áp dụng bundle qua `RestClientSsl` của Spring Boot

Với bản Spring Boot có `RestClientSsl`, có thể áp dụng bundle trực tiếp cho builder. Cách này giúp giảm mã tự xây `SSLContext`/factory khi nhu cầu TLS không quá đặc thù.

```java
import org.springframework.boot.autoconfigure.web.client.RestClientSsl;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerSslConfiguration {

    @Bean
    RestClient partnerSslRestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
                .baseUrl("https://partner.example.com")
                .apply(ssl.fromBundle("partner"))
                .build();
    }
}
```

Ở đây:

1. Spring Boot bind `spring.ssl.bundle.jks.partner.*` thành SSL bundle.
2. `ssl.fromBundle("partner")` tạo customizer dành cho `RestClient.Builder`.
3. `builder.apply(...)` áp dụng cấu hình SSL tới HTTP transport mà tiện ích hỗ trợ.
4. `build()` tạo RestClient dùng HTTPS với trust/key material đã cấu hình.

**Điều kiện:** Cần có cấu hình SSL bundle hợp lệ và thành phần Spring Boot hỗ trợ `RestClientSsl`. Nếu bean không có hoặc API khác trong phiên bản đang dùng, dùng `SslBundles` + factory tường minh ở mục 5 hoặc điều chỉnh theo tài liệu phiên bản.

**Thứ tự cấu hình đặc biệt quan trọng:** Nếu sau `apply(ssl.fromBundle("partner"))` bạn gọi `requestFactory(...)` với một factory tự tạo khác, factory mới có thể **thay thế transport đã được tiện ích SSL cấu hình**. Kết quả là bundle không còn bảo vệ connection mà bạn kỳ vọng. Khi cần timeout, proxy, pool hoặc SSL đặc thù, hãy thiết kế **một factory cuối cùng** có đầy đủ cả TLS và transport setting, rồi xác minh bằng thử nghiệm.

### 4.1. Đặt header và gọi API

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public record OrderDto(String id, String state) {}

public OrderDto getOrder(
        RestClient partnerSslRestClient,
        String id,
        String accessToken) {

    return partnerSslRestClient.get()
            .uri("/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers -> headers.setBearerAuth(accessToken))
            .retrieve()
            .body(OrderDto.class);
}
```

`RestClient` chỉ xử lý fluent request và HTTP response; TLS được thực hiện ở transport nằm dưới. Với `retrieve()`, status 4xx/5xx thường được Spring xử lý như HTTP error. Nếu handshake thất bại trước khi có response, ta **không có status 401/500** để đọc; đó là lỗi transport/TLS.

## 5. Cách 2: Dùng `SslBundles` + JDK HttpClient, kiểm soát factory tường minh

Khi cần biết chắc client dùng transport JDK và timeout cụ thể, lấy `SSLContext` từ bundle rồi tạo `JdkClientHttpRequestFactory`.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;

import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerJdkTransportConfiguration {

    @Bean
    RestClient partnerJdkRestClient(
            RestClient.Builder builder, SslBundles sslBundles) {

        SslBundle bundle = sslBundles.getBundle("partner");
        SSLContext sslContext = bundle.createSslContext();

        HttpClient jdkClient = HttpClient.newBuilder()
                .sslContext(sslContext)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(jdkClient);

        factory.setReadTimeout(Duration.ofSeconds(5));

        return builder
                .baseUrl("https://partner.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

Đây là **một chiến lược thay thế cách 1**, không nên ghép cả hai cách vào một bean mà không hiểu quy tắc ghi đè.

**Vai trò của từng lớp:**

- `SslBundles` tìm cấu hình TLS theo tên; `createSslContext()` lấy context từ key/trust material tương ứng.
- `HttpClient.newBuilder().sslContext(...)` cấu hình JDK transport dùng context đó cho TLS. JDK HttpClient có cơ chế kết nối tái sử dụng, HTTP/2 nếu thương lượng được và `connectTimeout` cho kết nối mới.
- `JdkClientHttpRequestFactory` làm cầu nối blocking từ RestClient đến JDK HTTP client, đồng thời nhận `setReadTimeout` trong API Spring tương thích.
- `RestClient.Builder.requestFactory(...)` chọn factory đó làm transport cuối cùng cho bean.

**Cảnh báo timeout:** `setReadTimeout(Duration)` ở factory không phải bảo đảm một **deadline end-to-end** cho toàn bộ nghiệp vụ nhiều retry hoặc streaming. Ý nghĩa chi tiết phụ thuộc cách factory gắn timeout vào JDK request; hãy thử server chậm gửi headers và body để biết giới hạn thực tế của phiên bản.

### 5.1. Không vô hiệu hóa hostname verification

`SSLContext` xác định trust/key material nhưng không có nghĩa ứng dụng phải tắt kiểm tra host. JDK `HttpClient` cho HTTPS thực hiện xác minh theo cơ chế mặc định của JDK. Không tự truyền `SSLParameters` tùy biến có chế độ tắt endpoint identification hoặc sử dụng flag nội bộ của JDK để vượt hostname verification.

Khi gọi `https://partner.example.com`, chứng chỉ phải có SAN hợp lệ cho hostname đó. Nếu test server chạy `https://localhost` thì cấp chứng chỉ test có SAN `localhost`, thay vì tắt xác minh host.

### 5.2. Đường timeout cần nhìn như một tổng

```mermaid
sequenceDiagram
    participant A as RestClient / Gateway
    participant P as Transport / Pool
    participant S as HTTPS Server
    A->>P: Xin connection hoặc mở mới
    Note over A,P: Pool wait / connect timeout
    P->>S: TCP connect + TLS handshake
    Note over P,S: TLS có điều kiện chờ riêng tùy transport
    P->>S: HTTP request
    S-->>P: Status + headers
    S-->>P: Body từng chunk
    P-->>A: Spring response / DTO
    Note over A,S: Deadline toàn tác vụ tính cả body và retry
```

Trường hợp response body rất lớn hoặc streaming, caller phải kiểm soát lúc **đọc xong body**, không chỉ lúc nhận headers.

## 6. Cách 3: Apache HttpClient 5 khi cần pool và transport nhiều tùy chỉnh

Với gateway gọi nhiều đối tác, một HTTP connection pool cho phép đặt giới hạn tổng và theo route, timeout khi chờ lấy kết nối, proxy và một số tùy chọn mạng chi tiết. `HttpComponentsClientHttpRequestFactory` gắn Apache **Classic** vào Spring RestClient blocking.

Đoạn mã dưới đây minh họa việc đưa `SSLContext` từ bundle vào TLS socket factory của **Apache HttpClient 5 Classic**. API TLS/connection-manager của Apache 5 có thay đổi hoặc deprecate giữa các bản 5.x: ví dụ sử dụng nhánh socket factory phổ biến; với bản mới hơn có thể chuyển sang TLS socket strategy tương ứng. Cần đối chiếu dependency/BOM của ứng dụng.

```java
import java.time.Duration;
import javax.net.ssl.SSLContext;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.DefaultHostnameVerifier;
import org.apache.hc.client5.http.ssl.SSLConnectionSocketFactoryBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerApacheTransportConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient(SslBundles sslBundles) {
        SSLContext context =
                sslBundles.getBundle("partner").createSslContext();

        var tlsSockets = SSLConnectionSocketFactoryBuilder.create()
                .setSslContext(context)
                .setHostnameVerifier(new DefaultHostnameVerifier())
                .build();

        var pool = PoolingHttpClientConnectionManagerBuilder.create()
                .setSSLSocketFactory(tlsSockets)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(3))
                        .build())
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(6))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestClient partnerApacheRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        return builder
                .baseUrl("https://partner.example.com")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        partnerApacheClient))
                .build();
    }
}
```

Điểm quan trọng:

1. **Cùng SSL bundle:** Apache transport nhận `SSLContext` từ bundle `partner` và dùng `DefaultHostnameVerifier`. Không dùng trust-all hoặc no-op verifier.
2. **Pool dùng chung:** Bean `CloseableHttpClient` được đóng khi Spring context shutdown; factory dùng lại client này cho nhiều request.
3. **`setMaxConnTotal(80)`** và **`setMaxConnPerRoute(16)`** là giới hạn cho socket trong pool Apache Classic, không phải số request tối ưu cố định. Phải benchmark và quan sát leased/pending dưới tải.
4. **`setConnectionRequestTimeout(2s)`** giới hạn chờ lease khi pool bão hòa; **`setConnectTimeout(3s)`** cho kết nối mới; **`setResponseTimeout(6s)`** cho pha phản hồi theo semantics của Apache. Không gộp chúng thành “deadline 11 giây”.
5. **Tắt retry và redirect tự động** trong ví dụ để chủ động xử lý ở ranh giới nghiệp vụ. Nếu bật lại, phải kiểm soát retry kép và chuyển hướng chứa header Authorization.

**Vòng đời đúng:** Khi app shutdown, Spring đóng Apache client/pool có quản lý. Không đóng `CloseableHttpClient` ngay sau mỗi `RestClient.get()` và không tạo pool cho từng HTTP call. Nếu chia sẻ manager giữa nhiều client, xác định rõ **ai sở hữu việc đóng manager**.

**Lưu ý quan trọng:** Đoạn `PartnerApacheTransportConfiguration` và `PartnerJdkTransportConfiguration` là **hai lựa chọn độc lập**. Khi tham khảo vào cùng project, chỉ bật bean/`@Qualifier` cần dùng cho upstream đó; nếu đăng ký cả hai không phân biệt, việc inject theo type `RestClient` có thể mơ hồ.

## 7. Ba kiểu timeout và deadline tổng khác nhau

| Giới hạn | JDK/Spring factory | Apache 5 Classic | Điều nó không bảo đảm |
|---|---|---|---|
| Connect timeout | `HttpClient.Builder.connectTimeout` | `ConnectionConfig.connectTimeout` | Không bao trùm tất cả các bước DNS, TLS, wait, body và retry. |
| Chờ lấy connection | JDK không công khai một lease-timeout giống Apache | `RequestConfig.connectionRequestTimeout` | Không bảo đảm server trả response nhanh. |
| Chờ/đọc response | `JdkClientHttpRequestFactory.setReadTimeout` theo bản Spring | `RequestConfig.responseTimeout` | Không phải deadline tổng trên mọi lần đọc/body/retry. |
| Toàn bộ công việc | Tầng ứng dụng/điều phối phải quản lý | Tầng ứng dụng/điều phối phải quản lý | Chỉ hiệu quả khi cancellation và cleanup được nối tới call/stream. |

Nếu một tác vụ có **deadline 4 giây**, lần gọi đầu đã chờ pool 1 giây, connect/TLS 1 giây rồi nhận HTTP 503 sau 1,5 giây thì chỉ còn 0,5 giây cho attempt sau. Retry `Retry-After: 5` trong trường hợp này là vô nghĩa vì không đủ ngân sách thời gian.

Các mốc thời gian cần xét:

- Thời gian chờ queue/bulkhead của ứng dụng (nếu có).
- Thời gian chờ lấy connection từ pool.
- DNS, TCP connect, TLS handshake và proxy nếu sử dụng.
- Gửi request body, đợi headers, nhận/deserialize response body.
- Backoff và số lần retry.
- Thời gian ghi file hoặc xử lý kết quả nếu nghiệp vụ tính vào SLA.

Với response streaming, một read timeout cho mỗi thao tác I/O có thể không ngăn server gửi **một chunk nhỏ đều đặn** khiến tổng thời gian kéo dài quá lâu. Cần deadline tính đến **byte cuối**, cancellation và dọn tài nguyên.

### 7.1. Không đặt chồng timeout mà không hiểu thứ tự

Spring `RestClient.Builder` định nghĩa request factory; chính factory/transport xác định các timeout I/O. Nếu vừa cấu hình timeout trong Apache `RequestConfig`, vừa gọi các setter timeout trên factory ở một version khác hoặc dùng customizer cuối cùng ghi đè factory, hiệu lực cuối có thể khác dự kiến.

Quy tắc triển khai:

1. Chọn **một nguồn cấu hình rõ ràng** cho mỗi loại timeout.
2. Nêu rõ cả ba mốc: pool wait, connect, response/read và deadline tổng.
3. Kiểm tra factory thực tế mà RestClient đang sử dụng sau khi tất cả customizer đã chạy.
4. Xác minh bằng test lỗi mạng: chậm connect, chậm headers, body nhỏ giọt, pool bão hòa.
5. Đặt **concurrency limit/bulkhead** độc lập với pool để không cho quá nhiều caller chờ chiếm thread vô thời hạn.

### 7.2. Timeout TLS có điểm riêng

`connectTimeout` thường điều khiển thiết lập kết nối TCP, không nhất thiết bao trùm toàn bộ TLS handshake trong mọi client/version. Cần kiểm thử handshake chậm, server đóng socket trước/sau `ClientHello`, proxy CONNECT chậm, và xác minh timeout có hiệu lực đúng khi dùng mTLS.

Không áp dụng một giá trị “readTimeout 5 giây” cho mọi API: endpoint trả JSON 2 KiB và endpoint download 3 GiB có nhu cầu khác nhau. Tách client và deadline nếu SLO khác đáng kể.

## 8. Cấu hình bằng `@ConfigurationProperties` và tách client theo đối tác

Trong ứng dụng thật, không nên hard-code base URL/pool/timeout bên trong nhiều class. Có thể kết hợp cấu hình HTTP endpoint và SSL bundle bằng `@ConfigurationProperties`. Tên SSL bundle được tách khỏi mật khẩu trong cấu hình nghiệp vụ; secret thật nằm trong `spring.ssl.bundle.*`.

```yaml
integration:
  clients:
    partner:
      base-url: https://partner.example.com
      ssl-bundle: partner
      connect-timeout: 3s
      read-timeout: 6s
      max-concurrent-calls: 20
```

Record cấu hình:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.clients.partner")
public record PartnerClientProperties(
        URI baseUrl,
        String sslBundle,
        Duration connectTimeout,
        Duration readTimeout,
        int maxConcurrentCalls) {}
```

Bean dùng `PartnerClientProperties` phải được đăng ký qua `@EnableConfigurationProperties(PartnerClientProperties.class)` hoặc `@ConfigurationPropertiesScan`. Khi xây client, xác minh `baseUrl` dùng HTTPS, host nằm trong allowlist, bundle được đăng ký, duration dương và concurrency trong khoảng cho phép. Sau đó lấy `sslBundles.getBundle(properties.sslBundle())` để áp dụng vào transport như mục 5/6; thay các timeout cố định bằng giá trị từ properties.

**Cấu hình thành công không đồng nghĩa request đã đúng.** Một YAML key tự đặt dưới `integration.clients.partner.*` không tự tác động tới `RestClient` nếu ứng dụng chưa bind và sử dụng nó.

### 8.1. Nhiều upstream với TLS khác nhau

Ví dụ:

| Upstream | Cấu hình | Vì sao tách |
|---|---|---|
| Orders API | SSL bundle `orders`, deadline thấp, pool vừa | API giao dịch, cần p95 thấp và xác thực riêng. |
| Document API | SSL bundle `documents`, transfer dài, pool nhỏ | Không để download chiếm tài nguyên của đơn hàng. |
| Legacy API | Truststore riêng hoặc proxy/mTLS | Điều kiện bảo mật và mạng khác. |

Tách `RestClient` bean hoặc ít nhất tách factory/client/pool theo nơi cần cách ly. Nếu chỉ có một client với token/truststore mutable thay đổi giữa các request, dễ rò credential hoặc tạo race condition.

## 9. Kết quả HTTP, lỗi TLS và lỗi I/O phải được phân loại riêng

Khi gọi `RestClient.retrieve()`, phản hồi 4xx/5xx thường được Spring xử lý bằng các exception thuộc `RestClientResponseException`. Lỗi I/O/TLS xảy ra khi chưa có phản hồi HTTP sẽ được Spring bọc trong lỗi transport như `ResourceAccessException`, thường với cause bên dưới.

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public class PartnerOrderGateway {

    private final RestClient client;

    public PartnerOrderGateway(RestClient client) {
        this.client = client;
    }

    public record OrderDto(String id, String state) {}

    public OrderDto load(String id, String token) {
        try {
            return client.get()
                    .uri("/orders/{id}", id)
                    .headers(headers -> headers.setBearerAuth(token))
                    .retrieve()
                    .body(OrderDto.class);
        } catch (RestClientResponseException e) {
            throw new PartnerHttpFailure(e.getStatusCode().value(), e);
        } catch (ResourceAccessException e) {
            throw new PartnerTransportFailure(e);
        }
    }

    public static final class PartnerHttpFailure
            extends RuntimeException {
        private final int status;

        PartnerHttpFailure(int status, Throwable cause) {
            super("Partner responded with HTTP " + status, cause);
            this.status = status;
        }

        public int status() { return status; }
    }

    public static final class PartnerTransportFailure
            extends RuntimeException {
        PartnerTransportFailure(Throwable cause) {
            super("Partner transport failed", cause);
        }
    }
}
```

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| HTTPS trả HTTP 200 và JSON | `body(OrderDto.class)` trả DTO | Kiểm tra body null/hợp đồng dữ liệu. |
| HTTP 401/403 | Có HTTP status | Kiểm tra Bearer token/scope; không nhầm với TLS client certificate. |
| HTTP 429/503 | Có status và có thể `Retry-After` | Retry có giới hạn nếu idempotent và còn deadline. |
| Chứng chỉ server không tin cậy | Lỗi handshake/PKIX trong cause | Cài trust CA/chain đúng, không tắt verify. |
| Hostname không khớp SAN | Lỗi xác minh TLS | Sửa hostname/chứng chỉ, không dùng no-op verifier. |
| Server từ chối mTLS | Handshake thất bại hoặc server có thể trả lỗi HTTP tùy hệ thống | Kiểm tra keystore, alias/key, chain và yêu cầu server. |
| TCP refused, DNS failure, connection reset | Lỗi transport | Giữ cause, phân loại network; retry chỉ nếu an toàn. |
| Pool chờ quá lâu | Lỗi timeout lấy kết nối Apache | Theo dõi leased/pending/concurrency, không mặc định đổ lỗi TLS. |
| Body bị cắt sau 200 | Lỗi đọc body | Không coi response thành công đầy đủ; dọn tài nguyên/tệp tạm. |

Không ghi nguyên văn body lỗi hoặc toàn bộ URL chứa secret vào log. SSL exception có thể chứa path keystore hoặc tên host cần kiểm soát trong môi trường đa tenant. Luôn giữ cause để chẩn đoán nhưng dùng log redaction thích hợp.

### 9.1. Retry sau TLS failure có hợp lý không?

**Lỗi chứng chỉ không tin cậy, hostname mismatch hoặc client cert sai** thường là cấu hình/quan hệ tin cậy không hợp lệ. Retry liên tục gần như không giúp ích và có thể tạo retry storm. Chỉ xem xét retry cho lỗi mạng nhất thời, theo chính sách endpoint và deadline.

Nếu POST đã đến server rồi response bị mất, không biết chắc tác vụ đã được xử lý hay chưa. Sử dụng **idempotency key do server hỗ trợ** hoặc cơ chế đối soát; việc dùng SSL bundle không thay đổi tính chất này.

## 10. Quản lý kết nối, chứng chỉ và shutdown

Một client dùng chung đem lại connection reuse, giảm TCP/TLS handshake và ổn định mức dùng tài nguyên. Nhưng chứng chỉ, pool và socket có vòng đời:

- **Khởi tạo một lần:** Tạo bean `RestClient` và transport/pool theo upstream hoặc chính sách cấu hình.
- **Pool có giới hạn:** Apache `maxConnTotal` và `maxConnPerRoute` là cấu hình socket; đặt thêm giới hạn request đồng thời ở tầng ứng dụng.
- **Thời gian idle và kết nối stale:** Transport cần có chính sách xác minh/thu hồi kết nối hỏng theo khả năng và phiên bản; test sau khi upstream ngắt keep-alive.
- **Shutdown:** Đóng Apache `CloseableHttpClient`/connection manager và executor do ứng dụng sở hữu. Không đóng trong mỗi request.
- **Certificate rotation:** Khi CA hoặc client cert thay đổi, cần quy trình cập nhật context/client và bảo đảm kết nối mới dùng key/trust material mới; **không giả định file certificate thay đổi là đủ**.
- **Bảo mật runtime:** File private key/truststore phải có quyền đọc tối thiểu. Secret từ environment/Kubernetes secret manager không được in trong startup logs hay metrics.

Nếu vận hành WebClient thay vì RestClient, cần một connector reactive (`ClientHttpConnector`) và transport tương ứng. `HttpComponentsClientHttpRequestFactory` trong ví dụ Apache dành cho **RestClient blocking**, không truyền trực tiếp vào `WebClient`.

## 11. Observability cần đo cả HTTPS và HTTP

```mermaid
flowchart LR
    A[Caller] --> B[RestClient / Spring Observation]
    B --> C[Transport / connection pool]
    C --> D[DNS / TCP / TLS]
    D --> E[HTTP upstream]
    B -.-> F[HTTP status / error mapping]
    C -.-> G[Pool leased / pending]
    D -.-> H[TLS / connect / timeout]
    E -.-> I[Latency / retries / bytes]
```

Theo dõi những tín hiệu sau:

| Chỉ số | Vai trò |
|---|---|
| Upstream, HTTP method, route template | Phân loại lỗi theo dịch vụ, tránh metric label có ID thực. |
| p50/p95/p99 thời gian hoàn tất | Thấy đuôi độ trễ khi proxy, TLS hoặc body chậm. |
| HTTP status 2xx/4xx/429/5xx | Phân biệt upstream trả response với lỗi thiết lập kết nối. |
| Connect, handshake, timeout, I/O error | Chẩn đoán giai đoạn thất bại. |
| Apache pool leased/available/pending | Phát hiện thiếu connection, queue và tác động per-route. |
| Retry count/reason, deadline remaining | Phát hiện retry storm và request vượt ngân sách. |
| Trace/span và correlation ID | Liên kết inbound request, outbound HTTP call và log. |

Một `RestClient.Builder` từ Boot thường là điểm đưa observation/customizers vào client, tùy dependency và cấu hình Micrometer/tracing. Tuy nhiên **không giả định metric/tracing đã bật** chỉ vì có `RestClient`. Kiểm tra span và metric thực tế. Không log authorization, cookie, body nhạy cảm, private key, certificate password hoặc toàn bộ truststore path nếu chính sách bảo mật không cho phép.

## 12. Kiểm thử TLS bundle và timeout bằng mạng thật

`MockRestServiceServer` hữu ích để kiểm tra URI, header, converter và Spring HTTP status mapping, nhưng khi mock thay thế request factory, test **không chứng minh TLS, mTLS, socket timeout hoặc connection pooling hoạt động**. Phải có integration test trên endpoint HTTPS thật được kiểm soát (ví dụ WireMock hoặc MockWebServer có TLS, HTTPS local server với certificate test).

Ma trận kiểm thử đề xuất:

| Kịch bản | Cần xác minh |
|---|---|
| Server dùng chứng chỉ do CA trong bundle `partner` ký | Handshake thành công; nhận đúng HTTP response. |
| Server dùng CA chưa được tin cậy | Handshake thất bại, không gọi service như HTTP 500. |
| Chứng chỉ hợp lệ cho `api.example.com` nhưng URL là `localhost` | Hostname validation thất bại; không tắt để vượt test. |
| Server yêu cầu mTLS, client có cert hợp lệ | Handshake thành công; server xác thực được danh tính client. |
| Thiếu client cert, key sai hoặc cert hết hạn | Handshake thất bại rõ ràng, không retry vô hạn. |
| Connection connect chậm hoặc proxy CONNECT chậm | Timeout thực tế theo transport; test timeout riêng từng pha. |
| Server trả headers chậm hoặc body gửi từng chunk chậm | Phân biệt response/read timeout với deadline tổng. |
| 100 request đồng thời vào route có pool 16 kết nối | Quan sát pending, pool wait timeout và độ trễ; không mở socket vô hạn. |
| Server trả HTTP 429/503 với `Retry-After` | Có status; retry đúng policy và deadline. |
| Server đóng socket khi response đang được đọc | Không trả body thành công một phần; cleanup stream/file. |
| Đổi truststore/client cert khi client đang chạy | Xác minh cách reload/rebuild và quản lý kết nối cũ. |
| Shutdown khi còn request | Đóng client/pool có kiểm soát, không giữ socket/thread vô hạn. |

### 12.1. Trình tự test tích hợp có giá trị

1. Dựng server HTTPS local có certificate và SAN hợp lệ cho hostname test; tạo CA test riêng.
2. Đưa CA test vào truststore của bundle `partner`. Gọi endpoint qua **RestClient thực sự gắn request factory**.
3. Gọi cùng endpoint với bundle thiếu CA và xác nhận có lỗi TLS; **không đổi code để tắt xác minh**.
4. Bật yêu cầu client authentication trên server và cấp keystore test; xác minh trường hợp có/không có client certificate.
5. Tạo server chậm headers/body và load test pool; so sánh kết quả với các timeout đã cấu hình.
6. Kiểm tra không có secret trong log/trace; thay bundle và xác minh client sau rotation dùng trust/key mới theo thiết kế.

Nếu test chỉ sử dụng mock response ở tầng RestClient, các lỗi TLS ở bước 2–4 sẽ không được kích hoạt. Đây là lý do test socket thật là phần thiết yếu của lựa chọn transport.

## 13. Bài thực hành: hai đối tác với TLS và SLO khác nhau

**Bối cảnh:** Dịch vụ Spring Boot cần gọi:

- **Orders API:** `https://orders.example.com`, dùng mTLS với client certificate, p95 mục tiêu dưới 800 ms, tối đa 20 call đồng thời; GET và POST tạo đơn có idempotency key.
- **Reports API:** `https://reports.example.com`, dùng truststore CA riêng, download lớn, tối đa 4 download đồng thời; thời gian hoàn thành có thể dài.
- Mỗi đối tác có cách luân chuyển chứng chỉ và cấu hình timeout khác nhau.

**Yêu cầu thực hiện:**

1. Khai báo hai SSL bundles `orders` và `reports` bằng JKS/PKCS12 hoặc PEM, bảo đảm secret đến từ nguồn cấu hình an toàn.
2. Tạo hai bean `RestClient` qua builder Boot; chọn một trong hai cách: `RestClientSsl` để áp dụng bundle hoặc `SslBundles` + factory tường minh khi cần pool/timeout sâu.
3. Chứng minh bean Orders dùng đúng client certificate và xác minh server hostname; Reports chỉ tin đúng CA đã chỉ định.
4. Đặt timeout, deadline và concurrency riêng. Với Apache, kiểm chứng thời gian chờ pool bằng số request đồng thời vượt giới hạn per-route.
5. Tách HTTP status 429/503, lỗi PKIX/TLS và connect timeout trong error mapping và telemetry.
6. Viết integration tests có CA hợp lệ, CA sai, SAN không khớp, server yêu cầu mTLS, server trả body chậm, pool bão hòa và đóng socket.
7. Thực hành luân chuyển truststore/keystore ở môi trường test; quan sát phải rebuild/reload thành phần nào.
8. Bảo đảm POST không được retry khi không có hợp đồng idempotency, dù TLS đã được cấu hình thành công.

**Tiêu chí đạt:** Mỗi RestClient dùng đúng SSL bundle và transport; chứng chỉ không hợp lệ bị từ chối; timeout được đo ở tầng socket/pool; không giữ token hay private key trong log; retry có giới hạn; đóng tài nguyên đúng lifecycle và hai đối tác được cách ly phù hợp.

## 14. Những lỗi thường gặp và ghi nhớ

- **Cấu hình `spring.ssl.bundle.*` nhưng quên áp dụng vào builder/factory:** HTTP client vẫn có thể dùng truststore mặc định thay vì bundle dự kiến.
- **Dùng `RestClientSsl` rồi thay request factory ở bước sau:** SSL có thể không còn áp dụng vào transport cuối cùng.
- **Nhầm truststore và keystore:** Truststore xác minh server; keystore chứa danh tính client cho mTLS.
- **Tắt hostname verification:** Mất một lớp bảo vệ cốt lõi của TLS, dù kết nối “chạy được”.
- **Tin connect timeout bao phủ toàn bộ HTTPS call:** Bỏ sót DNS, TLS, pool, body và retry.
- **Coi `responseTimeout` là SLA tổng:** Response nhiều chunk hoặc nhiều attempt vẫn có thể kéo dài quá deadline.
- **Tạo pool/client mới mỗi request:** Lãng phí handshake và dễ rò socket.
- **Cho HTTP 503 và lỗi SSLHandshakeException cùng một loại lỗi:** Retry sai và che mất lỗi trust/certificate.
- **Tin certificate rotation tự động có hiệu lực trên mọi client đang sống:** Có thể cần cập nhật SSLContext và rebuild transport.
- **Dùng HTTP mock để khẳng định mTLS thành công:** Mock ở tầng Spring không xác minh đường TLS mạng thật.
- **Dùng Classic factory cho WebClient:** RestClient blocking và WebClient reactive có hai loại connector khác nhau.

**Ghi nhớ:** `RestClient.Builder` xác định API Spring và chọn `ClientHttpRequestFactory`; HTTP transport thực thi TLS, socket và pool. Spring Boot **SSL bundle** cung cấp key/trust material dùng chung theo tên; `RestClientSsl` là cách áp dụng thuận tiện khi tương thích, còn `SslBundles` cho phép cấu hình factory tường minh. Timeout, TLS verification, retry, vòng đời kết nối và kiểm thử mạng thật phải được thiết kế cùng nhau.

**Câu hỏi tự kiểm tra:** Nếu truststore đúng nhưng SAN chứng chỉ không khớp URL thì điều gì xảy ra? Vì sao `requestFactory(...)` gọi sau khi `apply(ssl.fromBundle(...))` có thể làm TLS cấu hình sai? HTTP 503 khác lỗi certificate ở đâu? Khi có 50 call cùng đợi pool 16 connection, bạn cần đo những timeout và metric nào? Khi thay client certificate trên đĩa, bạn sẽ kiểm chứng cách client đang chạy tiếp nhận khóa mới như thế nào?
