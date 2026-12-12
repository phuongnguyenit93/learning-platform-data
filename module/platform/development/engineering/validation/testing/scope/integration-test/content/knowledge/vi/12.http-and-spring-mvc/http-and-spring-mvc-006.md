# Filter, interceptor, converter và thứ tự xử lý

## 1. Vì sao cần hiểu thứ tự xử lý của một HTTP request?

Trong ứng dụng Spring Boot, một request HTTP tưởng như chỉ đi từ client vào controller rồi trả JSON. Trên thực tế, trước khi controller được gọi và sau khi nó trả kết quả, request có thể đi qua nhiều lớp:

- Servlet `Filter` để gắn correlation ID, xử lý CORS, security hoặc chuẩn hóa thông tin request.
- `DispatcherServlet` để xác định handler, gọi các thành phần Spring MVC tương ứng.
- `HandlerInterceptor` để thực hiện logic gắn với handler đã được chọn.
- `HandlerMethodArgumentResolver` và `HttpMessageConverter` để chuyển HTTP request body thành đối tượng Java.
- Controller/service/repository để xử lý nghiệp vụ và lưu PostgreSQL.
- `HandlerMethodReturnValueHandler` và `HttpMessageConverter` để chuyển Java object thành HTTP response body.
- Exception resolver, response advice và các filter/interceptor callbacks trong những trường hợp lỗi hoặc xử lý bất đồng bộ.

Nếu không hiểu **thành phần nào chạy trước, chạy sau và nhìn thấy trạng thái gì**, integration test rất dễ kiểm tra sai tầng. Ví dụ: một `HandlerInterceptor` có thể chạy trước controller nhưng **không đồng nghĩa** nó chạy trước servlet filters; `postHandle` chạy sau handler nhưng đối với `@ResponseBody`, response body có thể đã được converter ghi xong trước đó. Một HTTP response `401` có thể được Spring Security chặn ngay tại filter chain và chưa bao giờ đi vào controller interceptor.

Bài thuộc chương **HTTP và Spring MVC** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới xây dựng integration test với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm tra tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài một cách ổn định trong CI.

### Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Diễn giải thứ tự xử lý request/response trong Spring MVC chạy trên Servlet stack.
2. Phân biệt phạm vi và quyền hạn của `Filter`, `HandlerInterceptor` và `HttpMessageConverter`.
3. Giải thích thứ tự của `preHandle`, `postHandle`, `afterCompletion` và các filter wrappers.
4. Xác định thời điểm deserialization, validation, controller invocation và serialization diễn ra.
5. Phân tích các biến thể như lỗi JSON, exception handler, Spring Security, CORS và async dispatch.
6. Viết JUnit/MockMvc integration test quan sát thứ tự xử lý và HTTP contract.
7. Nhận biết khi nào cần HTTP server thực, PostgreSQL Testcontainers hoặc messaging thật để bảo vệ một ranh giới rộng hơn.

## 2. Phạm vi: Servlet Spring MVC, không phải WebFlux

Bài này mô tả **Spring MVC trên Servlet stack** (ví dụ Spring Boot với `spring-boot-starter-web`, `DispatcherServlet`, Tomcat/Jetty/Undertow thích hợp).

Đừng áp dụng nguyên xi chuỗi này cho Spring WebFlux: WebFlux dùng reactive processing pipeline, `WebFilter`, handler/filter functions và codecs, không dùng Servlet `Filter` + Spring MVC `HandlerInterceptor` theo cùng cấu trúc.

Các ví dụ minh họa sử dụng Spring Boot 3.x, Java 17+, Jakarta Servlet `jakarta.servlet.*`, JUnit Jupiter và Spring MVC. API và annotation của bản Spring Boot/Spring Security khác có thể thay đổi; cần chọn dependency tương thích trong dự án thật.

### 2.1. Cách hiểu các tầng

| Thành phần | Thuộc lớp nào? | Nhìn thấy/gây tác động gì? | Hạn chế chính |
| --- | --- | --- | --- |
| Servlet `Filter` | Servlet container/filter chain | Request/response, headers, wrapper, dispatch type | Không nhất thiết biết controller nào được chọn |
| Spring Security filter chain | Thường nằm trong Servlet filter chain qua `FilterChainProxy` | Authentication/authorization, CSRF, security headers | Có thể kết thúc request trước MVC |
| `DispatcherServlet` | Front controller của Spring MVC | Handler mapping, adapter, exception handling, view/result | Hoạt động sau khi request đã đi qua các filter cần thiết |
| `HandlerInterceptor` | Handler execution chain của Spring MVC | Handler đã được chọn, pre/post/after callbacks | Không bao phủ mọi request bị filter chặn |
| `HttpMessageConverter` | Spring MVC argument/return value handling | Chuyển bytes/media type ↔ Java object | Không tự xác thực nghiệp vụ hoặc quyết định authorization |
| `@ControllerAdvice` / `@RestControllerAdvice` | Exception/response processing của Spring MVC | Chuẩn hóa lỗi hoặc can thiệp response body qua advice | Không thay thế được lỗi bị chặn bên ngoài MVC |
| Controller/service | Application layer | Hành vi nghiệp vụ và transaction | Không nên gánh toàn bộ concerns của HTTP infrastructure |

**Điểm quyết định:** một request có thể thất bại tại filter, handler mapping, argument conversion, validation, controller, service hoặc response conversion. Mỗi vị trí để lại dấu hiệu khác nhau trong test và log.

## 3. Sơ đồ thứ tự xử lý HTTP request đồng bộ

Một đường đi **điển hình** đối với `POST /api/orders` nhận JSON và trả JSON:

~~~mermaid
flowchart TD
    A[HTTP Client] --> B[Servlet container]
    B --> C[Filter A: before chain]
    C --> D[Filter B: before chain]
    D --> E[DispatcherServlet]
    E --> F[HandlerMapping chọn Controller]
    F --> G[HandlerInterceptor preHandle]
    G --> H[HandlerAdapter / ArgumentResolvers]
    H --> I[HttpMessageConverter.read: JSON thành DTO]
    I --> J[Validation / Binding]
    J --> K[Controller + Service + DB]
    K --> L[ReturnValueHandler]
    L --> M[HttpMessageConverter.write: DTO thành JSON]
    M --> N[HandlerInterceptor postHandle]
    N --> O[HandlerInterceptor afterCompletion]
    O --> P[Filter B: sau chain]
    P --> Q[Filter A: sau chain]
    Q --> R[HTTP Response]
~~~

Sơ đồ nhằm minh họa luồng **thành công, đồng bộ, response body qua `@ResponseBody`/`ResponseEntity`**. Có các biến thể:

- Handler không được tìm thấy thì không có cùng một handler execution chain.
- Converter có thể không chạy nếu không có request/response body hoặc argument không dùng nó.
- Filter hoặc interceptor có thể từ chối request trước controller.
- Exception có thể khiến `postHandle` không chạy, dù `afterCompletion` vẫn chạy cho những interceptor phù hợp.
- View rendering thay vì JSON response có thứ tự chi tiết khác đối với `postHandle`.
- Async request có nhiều dispatch và callback khác với luồng đồng bộ.
- Security, CORS, error handling hoặc servlet container có thể trả response trước khi controller được gọi.

### 3.1. Nhìn từ phía filter: đi vào rồi đi ra như các lớp bọc

Khi servlet filter gọi `chain.doFilter(request, response)`, lời gọi kế tiếp có thể đi qua filter khác, `DispatcherServlet` rồi controller. Sau khi `chain.doFilter` trở về, phần mã tiếp theo của filter được thực thi.

~~~text
Filter A: before
  Filter B: before
    DispatcherServlet
      Interceptor 1: preHandle
      Interceptor 2: preHandle
        Đọc JSON, validation, controller, viết response
      Interceptor 2: postHandle
      Interceptor 1: postHandle
      Interceptor 2: afterCompletion
      Interceptor 1: afterCompletion
  Filter B: after
Filter A: after
~~~

Ví dụ trên có hai filters và hai interceptors đều được áp dụng, toàn bộ `preHandle` trả `true`, không có xử lý async, và response đi qua luồng MVC bình thường.

**Đặc biệt:** các filter chạy theo thứ tự A → B ở chiều vào; ở chiều ra, phần sau `doFilter` thường chạy B → A. Với interceptors, `preHandle` theo thứ tự đăng ký, `postHandle` và `afterCompletion` theo thứ tự ngược lại trong đường thành công thông thường.

### 3.2. Không nhầm thứ tự với trách nhiệm

- Filter A có thể đọc header `X-Request-Id` trước mọi handler.
- Interceptor có thể biết `HandlerMethod` và ghi nhận annotation của endpoint đã match.
- Converter chỉ chuyển body theo media type, không cần biết có Kafka listener phía sau.
- Service có thể ghi DB và phát sinh outbox event; đó là hành vi nghiệp vụ phải có assertion riêng.

Một kiểm thử trace thứ tự không thể thay thế kiểm thử transaction hay message delivery. Ngược lại, một API test tạo order có thể pass dù trace header filter chưa được cấu hình đúng nếu không assert header và correlation.

## 4. Servlet Filter: nằm ở đâu, dùng để làm gì?

Servlet `Filter` là thành phần thuộc Servlet API. Nó được áp dụng cho request theo filter registration và dispatcher types; có thể được gọi **trước khi** `DispatcherServlet` chọn handler.

Các mục đích thường thấy:

- Đọc/chuẩn hóa hoặc sinh correlation/request ID.
- Gắn/truyền headers, encoding, CORS/security-related headers.
- Tạo request/response wrapper phục vụ quan sát hoặc biến đổi ở tầng servlet.
- Theo dõi request duration và truy xuất thông tin chung.
- Thực thi authentication/authorization thông qua Spring Security filter infrastructure.
- Ngăn một request không hợp lệ trước khi đi vào MVC.

Một filter **không nên** là nơi thực hiện transaction nghiệp vụ hoặc tùy ý tiêu thụ request body trước khi Spring MVC đọc nó.

### 4.1. Ví dụ `OncePerRequestFilter` gắn request ID

Spring cung cấp `OncePerRequestFilter` để giảm lặp xử lý filter trong một request dispatch phù hợp; cần lưu ý async và error dispatch được điều khiển bởi các hook riêng.

~~~java
package com.example.shop.http;

import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

public class RequestIdFilter extends OncePerRequestFilter {

    public static final String ATTRIBUTE = "it.requestId";
    public static final String HEADER = "X-Request-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String received = request.getHeader(HEADER);
        String requestId =
                (received == null || received.isBlank())
                    ? UUID.randomUUID().toString()
                    : received;

        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader(HEADER, requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            // Ghi duration/log hoặc dọn thread-local nếu filter có dùng.
            // Không coi finally là bằng chứng HTTP response body đã hoàn tất
            // trong mọi trường hợp xử lý async.
        }
    }
}
~~~

Ví dụ này giữ nguyên client-supplied ID để dễ minh họa. Trong production, cần **xác thực định dạng, độ dài và nguồn đáng tin** của `X-Request-Id`; không dùng ID bất kỳ từ client làm bằng chứng đã xác thực người dùng, và tránh log injection qua headers.

`OncePerRequestFilter` không bảo đảm “chỉ được gọi một lần cho toàn bộ mọi dispatcher type trong suốt request” theo cách đơn giản. Khi async hoặc error dispatch diễn ra, phải xét `shouldNotFilterAsyncDispatch()` và `shouldNotFilterErrorDispatch()` cũng như cách filter được map vào dispatcher types.

### 4.2. Đăng ký filter và quyết định thứ tự

Một cách rõ ràng trong Spring Boot:

~~~java
package com.example.shop.http;

import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration(proxyBeanMethods = false)
class RequestFilterConfig {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilterRegistration() {
        FilterRegistrationBean<RequestIdFilter> registration =
                new FilterRegistrationBean<>();

        registration.setFilter(new RequestIdFilter());
        registration.addUrlPatterns("/api/*");
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE + 20);
        return registration;
    }
}
~~~

Đây là ví dụ sử dụng **một registration bean**; không đồng thời gắn `@Component` lên cùng instance filter theo cách dẫn đến đăng ký trùng. Nếu dùng `@WebFilter` hoặc `@Component` thì phải hiểu cơ chế Servlet registration của dự án để tránh cùng một filter chạy nhiều lần ngoài dự kiến.

Thứ tự của **Servlet filter registrations** có thể được đặt qua `FilterRegistrationBean#setOrder` hoặc các cơ chế ordering liên quan. Đây không phải thứ tự của `HandlerInterceptor` hay `HttpMessageConverter`.

### 4.3. Lưu ý về Spring Security

Spring Security trên Servlet stack thường được gắn vào filter chain qua `DelegatingFilterProxy` và `FilterChainProxy`. Bên trong `SecurityFilterChain` lại có các security filters theo thứ tự riêng.

Vì vậy:

- “RequestIdFilter có order nhỏ hơn một filter khác” cần làm rõ là **thứ tự registration cấp servlet** hay thứ tự **bên trong security filter chain**.
- Nếu filter bắt buộc chạy ở vị trí cụ thể so với authentication/authorization, cân nhắc đăng ký trong `HttpSecurity` bằng `addFilterBefore`/`addFilterAfter` với filter phù hợp, thay vì đoán từ order của filter servlet bên ngoài.
- Request bị Security từ chối với `401` hoặc `403` có thể không đi đến MVC interceptor hoặc controller.
- Để kiểm tra security path, cần chạy cấu hình Security filter chain thật trong test.

**Không dùng `HandlerInterceptor` như lớp bảo vệ phân quyền duy nhất.** Nó không bao quát những request bị chặn trước `DispatcherServlet`, cũng không thay thế các cơ chế security đầy đủ.

## 5. HandlerInterceptor: chạy trong Spring MVC, sau khi có handler

`HandlerInterceptor` là thành phần của **Spring MVC handler execution chain**, không phải một Servlet filter. Nó thường có ba callback:

~~~java
public interface HandlerInterceptor {

    default boolean preHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler) throws Exception {
        return true;
    }

    default void postHandle(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        ModelAndView modelAndView) throws Exception {
    }

    default void afterCompletion(
        HttpServletRequest request,
        HttpServletResponse response,
        Object handler,
        Exception ex) throws Exception {
    }
}
~~~

### 5.1. `preHandle`

Được gọi sau khi Spring tìm được handler và trước khi handler được invoke. Phù hợp để:

- Ghi metrics/log theo handler hoặc annotation.
- Kiểm tra một điều kiện phụ thuộc vào `HandlerMethod`, nếu không phải cơ chế bảo mật thay thế Spring Security.
- Đưa metadata gắn với handler vào request attributes.
- Quyết định dừng chuỗi MVC bằng cách trả `false` và tự xử lý response thích hợp.

Nếu `preHandle` trả `false`, Spring không gọi handler; các interceptor phía sau chưa được gọi. `afterCompletion` của interceptor **chính nó** thường không được gọi nếu preHandle của nó trả false; các interceptor đã hoàn thành `preHandle=true` trước đó có thể nhận `afterCompletion` khi chain được trigger cleanup.

### 5.2. `postHandle`

Được gọi sau khi handler đã được thực thi thành công, **trước bước render view** trong MVC view-based flow. Tuy nhiên, với `@RestController`, `@ResponseBody` hoặc `ResponseEntity`, việc xử lý return value có thể đã dùng `HttpMessageConverter` để viết response trước `postHandle`.

Vì vậy:

- `postHandle` có thể dùng cho theo dõi handler outcome hoặc chỉnh `ModelAndView` trong MVC view flow.
- **Không nên dựa vào `postHandle` để sửa JSON body hoặc gắn header sau cùng**: response có thể đã được ghi hoặc commit.
- Nếu handler ném exception, `postHandle` thường bị bỏ qua và Spring đi vào exception resolution.

Nếu muốn thống nhất JSON response body, dùng `ResponseBodyAdvice` hoặc cơ chế return-value handling phù hợp. Nếu muốn gắn header cho mọi response ở tầng Servlet, filter trước `chain.doFilter` là lựa chọn cần cân nhắc.

### 5.3. `afterCompletion`

Được gọi khi quá trình xử lý request đồng bộ kết thúc đối với những interceptors đã pre-handle thành công. Thường dùng để:

- Dọn ThreadLocal/trace context đã thiết lập ở interceptor.
- Ghi lại duration hoặc kết quả xử lý.
- Giải phóng tài nguyên gắn với MVC handler.

Đối số `Exception ex` **không phải bằng chứng đầy đủ** rằng response đã lỗi hay đã thành công: ngoại lệ có thể được `HandlerExceptionResolver` xử lý và biểu diễn dưới dạng một HTTP response, trong khi `ex` có thể là `null` ở callback sau xử lý. Khi cần xác minh status/body, kiểm tra trực tiếp response/result trong test.

### 5.4. Ví dụ interceptor dùng request ID do filter tạo

~~~java
package com.example.shop.http;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.ModelAndView;

@Component
public class RequestTraceInterceptor implements HandlerInterceptor {

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        Object requestId =
                request.getAttribute(RequestIdFilter.ATTRIBUTE);

        // Ghi trace theo handler khi cần.
        if (handler instanceof HandlerMethod method) {
            String action = method.getMethod().getName();
            // log.debug("requestId={} action={}", requestId, action);
        }

        return true;
    }

    @Override
    public void postHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            ModelAndView modelAndView) {

        // Chỉ quan sát/log; không giả định JSON còn chưa được ghi.
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        // Dọn metadata gắn với interceptor khi có.
    }
}
~~~

Ví dụ ngắn gọn giữ phần logging dưới dạng comment để tập trung vào callbacks. Với production, có thể dùng SLF4J và MDC nhưng phải dọn state đúng vòng đời, đặc biệt khi có async dispatch để không rò trace sang request khác trên thread pool.

### 5.5. Đăng ký bằng `WebMvcConfigurer`

~~~java
package com.example.shop.http;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration(proxyBeanMethods = false)
class MvcInterceptorConfig implements WebMvcConfigurer {

    private final RequestTraceInterceptor requestTrace;

    MvcInterceptorConfig(RequestTraceInterceptor requestTrace) {
        this.requestTrace = requestTrace;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(requestTrace)
                .addPathPatterns("/api/**")
                .order(10);
    }
}
~~~

`order(10)` ở đây quyết định thứ tự **trong interceptor registry**, không phải filter order. Khi có nhiều interceptors, thứ tự `preHandle` theo order, còn `postHandle`/`afterCompletion` thường ngược lại.

Path patterns còn phụ thuộc HandlerMapping và cấu hình path matching. Đừng giả định một interceptor trên `/api/**` được gọi cho mọi endpoint Actuator, static resource hoặc request không đi qua MVC handler mapping tương ứng.

## 6. HttpMessageConverter: chuyển body, không thay thế controller

Spring MVC dùng `HttpMessageConverter` để **đọc** HTTP request body và **ghi** HTTP response body theo type và content negotiation. Ví dụ trong một REST API:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"clientOrderId":"6fe...","sku":"BOOK-001","quantity":2}
~~~

Khi controller khai báo `@RequestBody CreateOrderRequest`, Spring MVC thường dùng một argument resolver rồi ủy quyền cho converter phù hợp để deserialize JSON thành Java object. Với Spring Boot có Jackson, converter phù hợp thường là Jackson JSON message converter.

Khi controller trả `ResponseEntity<OrderCreatedResponse>`, return-value handler xử lý response và chọn converter phù hợp để serialize body ra JSON.

### 6.1. Hai chiều chuyển đổi

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant D as DispatcherServlet
    participant A as HandlerAdapter/Resolvers
    participant M as HttpMessageConverter
    participant V as Validation
    participant H as Controller

    C->>D: POST /api/orders, JSON bytes
    D->>A: Gọi handler được chọn
    A->>M: read(request body, Content-Type, target type)
    M-->>A: CreateOrderRequest
    A->>V: @Valid trên DTO
    V-->>A: Hợp lệ
    A->>H: create(request)
    H-->>A: ResponseEntity<OrderCreatedResponse>
    A->>M: write(response object, negotiated media type)
    M-->>C: 201 + JSON bytes
~~~

**Không nhầm:** converter không quyết định rằng `sku` có bán được không, order có tồn tại không hoặc payment có hợp lệ không. Những quyết định đó thuộc validation/business/service. Converter quyết định khả năng đọc/ghi biểu diễn HTTP cho kiểu Java cụ thể.

### 6.2. `Content-Type` và `Accept` làm việc khác nhau

| Header | Áp dụng | Ý nghĩa |
| --- | --- | --- |
| `Content-Type: application/json` | Request body | Client gửi body thuộc media type JSON; server tìm converter **đọc được** kiểu này |
| `Accept: application/json` | Response | Client chấp nhận JSON; server chọn converter **ghi được** kiểu response theo negotiation |
| `Content-Type: text/plain` | Request body | Nếu handler yêu cầu DTO JSON nhưng không có converter phù hợp, có thể trả `415 Unsupported Media Type` |
| `Accept: application/xml` | Response | Nếu không có converter có thể ghi XML và không có media type phù hợp, có thể trả `406 Not Acceptable` |

Không mặc định tất cả `406` hoặc `415` đều do controller sai. Chúng có thể phát sinh trước khi handler method chạy hoặc trong lúc xử lý return value.

### 6.3. Status code và vị trí phát sinh

| Phản hồi | Nguyên nhân có thể | Thành phần cần quan sát |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON, conversion failure, validation/binding failure | Converter, argument resolver, validator, exception resolver |
| `401 Unauthorized` | Chưa xác thực | Spring Security filter chain |
| `403 Forbidden` | Đã xác thực nhưng thiếu quyền, CSRF hoặc policy khác | Security filters/authorization |
| `404 Not Found` | Không match handler/resource, hoặc nghiệp vụ không tìm thấy | Handler mapping hoặc controller/service |
| `405 Method Not Allowed` | Đường dẫn match nhưng HTTP method không phù hợp | Handler mapping |
| `406 Not Acceptable` | Không thể tạo response phù hợp `Accept` | Content negotiation/converter |
| `415 Unsupported Media Type` | Không thể nhận `Content-Type`/body phù hợp | Handler mapping/argument conversion |
| `500 Internal Server Error` | Exception không được xử lý hoặc lỗi hạ tầng | Controller/service/converter/exception resolution |

Bảng là các nguyên nhân phổ biến, không phải quy tắc một-một. Một ứng dụng có `@ExceptionHandler` hoặc error mapping riêng có thể trả status khác. Integration test phải kiểm tra **hợp đồng của chính ứng dụng**, không chỉ giả định mặc định framework.

## 7. Ví dụ trọn luồng: filter → interceptor → converter → controller

### 7.1. Hợp đồng API được minh họa

Giả sử một dịch vụ đặt hàng dùng:

- `POST /api/orders` nhận body JSON gồm `clientOrderId`, `sku` và `quantity`.
- `RequestIdFilter` nhận hoặc sinh `X-Request-Id`, đặt request attribute và response header.
- `RequestTraceInterceptor` được đăng ký trên `/api/**`.
- Jackson đọc JSON vào Java record, Jakarta Validation kiểm tra fields.
- Controller gọi `OrderService` thật; service tạo order trong PostgreSQL.
- Controller trả HTTP `201` cùng JSON gồm `orderId`, `clientOrderId` và `requestId`.

### 7.2. DTO request/response

~~~java
package com.example.shop.ordering;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateOrderRequest(
        @NotBlank String clientOrderId,
        @NotBlank String sku,
        @Min(1) int quantity) {
}

public record OrderCreatedResponse(
        String orderId,
        String clientOrderId,
        String requestId) {
}
~~~

Điều kiện: dự án có Spring MVC, Jackson và Bean Validation provider (thường từ `spring-boot-starter-validation` trong Spring Boot 3.x). `@Valid` ở controller mới kích hoạt validation cho tham số request trong ví dụ.

### 7.3. REST controller gọi service thực

~~~java
package com.example.shop.ordering;

import com.example.shop.http.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderCreatedResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            HttpServletRequest servletRequest) {

        String orderId = service.createOrder(
                request.clientOrderId(),
                request.sku(),
                request.quantity());

        String requestId = (String) servletRequest.getAttribute(
                RequestIdFilter.ATTRIBUTE);

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new OrderCreatedResponse(
                        orderId,
                        request.clientOrderId(),
                        requestId));
    }
}
~~~

`OrderService` là một application service giả định của dự án, với contract `String createOrder(String clientOrderId, String sku, int quantity)`; phần code này tập trung vào đường HTTP/MVC và không định nghĩa đầy đủ persistence logic. Nếu dùng Spring Boot full integration test, bean `OrderService` và datasource thật phải tồn tại.

### 7.4. Dự kiến thứ tự quan sát

Cho request hợp lệ:

~~~text
1. RequestIdFilter trước chain:
     đọc/sinh X-Request-Id, đặt request attribute
2. RequestTraceInterceptor.preHandle:
     nhìn thấy handler được chọn và request attribute
3. Spring MVC argument resolver + JSON converter:
     đọc bytes → CreateOrderRequest
4. Bean Validation:
     @NotBlank/@Min hợp lệ
5. OrderController.create:
     gọi OrderService → PostgreSQL
6. Return-value handling:
     chọn JSON converter, serialize OrderCreatedResponse
7. RequestTraceInterceptor.postHandle:
     lưu ý body đã có thể được viết
8. RequestTraceInterceptor.afterCompletion
9. RequestIdFilter sau chain (nếu đã viết code tương ứng)
10. Response trở về client
~~~

Đây là điều kiện thành công đồng bộ; application filters, Security/CORS và các custom resolvers khác có thể thêm bước hoặc từ chối request sớm.

## 8. Phép thử thứ tự: không chỉ kiểm tra HTTP status

### 8.1. Vì sao assert mỗi status 201 là chưa đủ?

API có thể trả `201` dù:

- `X-Request-Id` không được phản hồi như hợp đồng.
- Interceptor chưa được đăng ký ở path mong muốn.
- Request body bị converter custom deserialize sai kiểu.
- Controller dùng ID của test khác hoặc không lưu order vào database.
- Filter bị chạy hai lần hoặc không chạy cho error dispatch.

Cần kết hợp **assertion HTTP contract**, điểm quan sát phù hợp và, khi cần, assertion DB/messaging.

### 8.2. Kiểm thử MockMvc với full Spring context

Ví dụ giả định các thành phần ở mục 7 đã được đăng ký và service tạo order thật:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHttpPipelineIT {

    @Autowired MockMvc mvc;

    @Test
    void propagatesRequestIdAndConvertsJson() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String requestId = "it-" + UUID.randomUUID();

        mvc.perform(post("/api/orders")
                .header("X-Request-Id", requestId)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 2
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated())
            .andExpect(header().string("X-Request-Id", requestId))
            .andExpect(jsonPath("$.clientOrderId")
                    .value(clientOrderId))
            .andExpect(jsonPath("$.requestId")
                    .value(requestId))
            .andExpect(jsonPath("$.orderId").isNotEmpty());
    }
}
~~~

**Điều kiện của ví dụ:** `OrderService` và database/service dependencies cần thiết hoạt động, Spring Security cho phép request thử nghiệm hoặc được xác thực đúng, request ID filter đã được cấu hình, Jackson/Validation trên classpath.

`MockMvc` mô phỏng Servlet request/response và gọi Spring MVC test infrastructure; khi dùng `@SpringBootTest` + `@AutoConfigureMockMvc`, các filter có trong application context được tích hợp theo cấu hình, mặc định `addFilters=true`. Đây **không phải HTTP socket thực**.

### 8.3. Kiểm tra đúng thứ tự bằng event recorder phục vụ test

Nếu thứ tự là chính hành vi cần bảo vệ, có thể tạo một recorder thuộc test infrastructure (đơn giản hóa):

~~~java
public class PipelineEvents {

    private final java.util.List<String> events =
            new java.util.ArrayList<>();

    public void add(String name) {
        events.add(name);
    }

    public java.util.List<String> snapshot() {
        return java.util.List.copyOf(events);
    }
}
~~~

Trong một test chạy tuần tự, có thể thêm hooks tại filter, interceptor và body advice để ghi sự kiện:

~~~text
filter-before
interceptor-pre
converter-read        (thường quan sát qua RequestBodyAdvice)
controller
converter-write       (thường quan sát qua ResponseBodyAdvice)
interceptor-post
interceptor-complete
filter-after
~~~

Không khẳng định `RequestBodyAdvice` và `ResponseBodyAdvice` luôn là chính converter; advice chạy quanh giai đoạn read/write của converter. Để test nội bộ converter cụ thể, có thể dùng một converter có instrumentation chuyên biệt hoặc kiểm tra media types/body output trực tiếp.

**Quan trọng:** recorder là mutable state. Nếu giữ singleton trong context và nhiều request/test chạy song song, dùng recorder an toàn luồng **và** phân vùng bằng correlation ID, hoặc inject recorder theo test/request để không ghép event của request khác. Test chỉ kiểm tra status/header/body có thể không cần recorder.

### 8.4. Bài test thứ tự nên assert theo những mốc quan trọng

Một phương án ít giòn hơn so với assert toàn bộ chi tiết framework là quan sát:

- Filter đã cung cấp request ID trước khi controller đọc attribute.
- Interceptor `preHandle` đã được gọi cho path được chọn.
- Controller chỉ được gọi khi JSON valid và validation pass.
- Response body có đúng JSON shape/media type.
- Với lỗi security, controller không được gọi.
- `postHandle` không bị dùng để chỉnh body sau serialization.

Chỉ assert toàn bộ sequence khi **thứ tự đó là một phần hợp đồng bạn thực sự cần giữ**. Nếu framework thêm một interceptor nội bộ nhưng behavior không đổi, test không nên vỡ vì chi tiết không liên quan.

## 9. Kiểm tra lỗi JSON, validation và content negotiation

### 9.1. Malformed JSON: controller chưa được gọi

~~~java
@Test
void rejectsMalformedJson() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\": "))
        .andExpect(status().isBadRequest());
}
~~~

Theo cấu hình Spring MVC/exception resolver thông dụng, converter không đọc được JSON và một `HttpMessageNotReadableException` được chuyển thành HTTP `400`. Controller method chưa được gọi. Filter đã vào request, và `preHandle` thường đã chạy vì handler đã match, nhưng `postHandle` có thể không chạy do exception trong argument resolution.

Nếu ứng dụng có `@RestControllerAdvice` riêng, body lỗi có thể được converter ghi dưới dạng JSON theo error contract. Test cần assert theo hợp đồng đó, không suy luận chỉ từ status.

### 9.2. Validation: đã deserialize, chưa vào service

~~~java
@Test
void rejectsInvalidQuantity() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "clientOrderId": "it-invalid-quantity",
                  "sku": "BOOK-001",
                  "quantity": 0
                }
                """))
        .andExpect(status().isBadRequest());
}
~~~

Đối với `@Valid @RequestBody`, JSON converter có thể deserialize DTO thành công, nhưng Bean Validation phát hiện `@Min(1)` vi phạm và Spring MVC có thể trả `400` qua exception resolution. Để chứng minh không tạo order, bổ sung kiểm tra database theo ID hoặc verify service không được gọi trong một test slice có mock phù hợp.

### 9.3. Content-Type không được hỗ trợ

~~~java
@Test
void rejectsPlainTextForJsonDto() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("not-a-json-dto"))
        .andExpect(status().isUnsupportedMediaType());
}
~~~

Kỳ vọng `415` phù hợp khi handler yêu cầu DTO và không có converter khác có thể đọc `text/plain` sang kiểu đó. Nếu dự án đăng ký converter tùy chỉnh hỗ trợ loại này, kỳ vọng cần thay theo contract thực.

### 9.4. Accept không tương thích

~~~java
@Test
void rejectsUnsupportedResponseRepresentation() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_XML)
            .content("""
                {
                  "clientOrderId": "it-xml-probe",
                  "sku": "BOOK-001",
                  "quantity": 1
                }
                """))
        .andExpect(status().isNotAcceptable());
}
~~~

Đoạn này **chỉ có ý nghĩa nếu ứng dụng được cấu hình hỗ trợ JSON nhưng không có converter XML hoặc content negotiation fallback phù hợp**. Hơn nữa, handler có thể **đã thực hiện side effect** trước khi Spring phát hiện không thể serialize response thành XML. Vì vậy không nên kích hoạt một đơn hàng thật với ID cố định như trên nếu không kiểm soát cleanup; hãy tạo ID riêng, kiểm tra/cleanup theo ID, hoặc dùng endpoint read-only cho negative content-negotiation test.

Điểm học thuật: lỗi `406` có thể xuất hiện **sau khi controller đã chạy**, không phải luôn trước mọi nghiệp vụ. Thiết kế API/service cần chủ động bảo vệ transaction và idempotency theo hợp đồng chứ không dựa vào response serialization sẽ luôn thành công.

## 10. Exception resolution và thứ tự callback

### 10.1. Khi controller ném exception

Trong luồng thành công, `postHandle` được gọi; trong luồng lỗi, Spring MVC chuyển sang các `HandlerExceptionResolver` như:

- `ExceptionHandlerExceptionResolver` xử lý `@ExceptionHandler` trên controller/advice.
- `ResponseStatusExceptionResolver` xử lý status exceptions/annotations phù hợp.
- `DefaultHandlerExceptionResolver` xử lý nhiều exception framework và status thông dụng.

Khi lỗi được resolver xử lý và response được tạo, filter bên ngoài vẫn có thể thực hiện phần sau `chain.doFilter`. `afterCompletion` của interceptor có thể chạy để cleanup, nhưng **không nên mặc định postHandle chạy sau mọi exception**.

~~~mermaid
flowchart TD
    A[DispatcherServlet] --> B[Interceptor preHandle]
    B --> C[Argument conversion / Controller]
    C --> D{Có exception?}
    D -- Không --> E[Return value + converter.write]
    E --> F[Interceptor postHandle]
    F --> G[afterCompletion]
    D -- Có --> H[HandlerExceptionResolver]
    H --> I{Exception được xử lý?}
    I -- Có --> J[Error response được tạo/serialize]
    J --> G
    I -- Không --> K[Exception propagate / container error]
    K --> L[Servlet ERROR dispatch có thể xảy ra]
~~~

Sơ đồ chỉ là khái quát; một lỗi tại filter, handler mapping hay interceptor chính nó có thể tạo nhánh khác. Không dùng sơ đồ này để suy luận rằng tất cả callbacks luôn chạy mọi trường hợp.

### 10.2. Ví dụ `@RestControllerAdvice`

~~~java
package com.example.shop.http;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ErrorBody> notFound(OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorBody("ORDER_NOT_FOUND", ex.getMessage()));
    }

    record ErrorBody(String code, String message) {}
}
~~~

`OrderNotFoundException` là exception nghiệp vụ giả định; có thể là class tự định nghĩa. Đối với application đã dùng `ProblemDetail`/RFC 9457 error representation, có thể áp dụng contract lỗi đó thay vì record `ErrorBody`.

Đường đi lúc này thường gồm controller ném exception, resolver tìm advice, advice tạo error body, converter ghi JSON và filter tiếp tục hoàn tất. Test cần assert `404` và `$.code = ORDER_NOT_FOUND` khi đây là contract chính thức.

### 10.3. ResponseBodyAdvice khác HandlerInterceptor.postHandle

Để thêm metadata vào body của một số endpoint, `ResponseBodyAdvice` hỗ trợ callback `beforeBodyWrite` trước khi message converter ghi kết quả:

~~~java
@RestControllerAdvice
class ResponseEnvelopeAdvice implements ResponseBodyAdvice<Object> {

    @Override
    public boolean supports(
            MethodParameter returnType,
            Class<? extends HttpMessageConverter<?>> converterType) {
        return false; // Ví dụ an toàn: chưa bật biến đổi body mặc định.
    }

    @Override
    public Object beforeBodyWrite(
            Object body,
            MethodParameter returnType,
            MediaType selectedContentType,
            Class<? extends HttpMessageConverter<?>> selectedConverterType,
            ServerHttpRequest request,
            ServerHttpResponse response) {
        return body;
    }
}
~~~

Đây là **khung minh họa API** để phân biệt lifecycle, cần imports phù hợp từ Spring MVC/HTTP. `supports=false` được chọn cố ý để không bất ngờ đổi contract JSON của ứng dụng. Nếu bật envelope, phải xét kiểu body, `StringHttpMessageConverter`, streaming responses, response đã được quyết định `Content-Type` và giới hạn của contract.

Không dùng interceptor `postHandle` để viết lại JSON bằng chuỗi sau khi converter đã gửi response; cách này rất dễ hỏng response length, encoding hoặc stream.

## 11. Đọc request body trong filter: bẫy tiêu thụ InputStream

### 11.1. Body thường chỉ đọc được theo một dòng tiêu thụ

Ví dụ filter sai:

~~~java
String rawBody = new String(
        request.getInputStream().readAllBytes(),
        java.nio.charset.StandardCharsets.UTF_8);

chain.doFilter(request, response);
~~~

Sau khi filter đọc hết request `InputStream`, converter của `@RequestBody` có thể không còn dữ liệu để deserialize. Kết quả là `400`, empty body, hoặc lỗi khác tùy controller/framework.

**Tránh** đọc body trước MVC chỉ để log ở filter. Với logging, cân nhắc body size limit, redaction, privacy, performance và compliance; không log password/token/PII vào CI.

### 11.2. `ContentCachingRequestWrapper` không phải wrapper replay tùy ý

Spring `ContentCachingRequestWrapper` giúp **cache dữ liệu khi nó được đọc**. Nó không tự đọc body trước và cũng **không mặc nhiên cho phép tạo một InputStream mới để parser đọc lại từ đầu** theo ý muốn. Nếu muốn log bytes mà MVC đã tiêu thụ, có thể bọc request trước `chain.doFilter` rồi lấy cached content sau; nhưng cần hiểu thời điểm body được đọc, response async và giới hạn dung lượng.

Ví dụ khung:

~~~java
ContentCachingRequestWrapper wrapped =
        new ContentCachingRequestWrapper(request, 8 * 1024);

try {
    chain.doFilter(wrapped, response);
} finally {
    byte[] consumed = wrapped.getContentAsByteArray();
    // Dữ liệu có thể rỗng nếu body chưa được đọc.
    // Nếu dùng để quan sát, phải redaction và giới hạn kích thước.
}
~~~

Không xem đoạn này là chiến lược logging production đã hoàn chỉnh; cần thêm quản lý async, sensitive data, binary upload và response/error dispatch.

### 11.3. Khi thực sự cần biến đổi request body

Nếu nghiệp vụ yêu cầu giải mã, giải nén hoặc verify signature của body, có thể cần custom servlet request wrapper lưu bytes có giới hạn và cung cấp một `ServletInputStream` mới với semantics chính xác. Đây là hạ tầng phức tạp, có rủi ro security/DoS nếu body quá lớn. Hãy ưu tiên standard argument resolvers, request advice hoặc endpoint-specific logic khi chúng giải quyết được yêu cầu với ít side effects hơn.

## 12. Async processing và ERROR dispatch

### 12.1. Xử lý async thay đổi callback timeline

Spring MVC hỗ trợ xử lý bất đồng bộ, ví dụ controller trả `Callable`, `DeferredResult` hoặc streaming response. Trong trường hợp này, việc controller bắt đầu xử lý **không đồng nghĩa** HTTP response đã hoàn thành trước khi dispatch đầu tiên kết thúc.

Một số khác biệt:

- Initial Servlet filter invocation có thể trở về trong khi async work vẫn chạy.
- `HandlerInterceptor` thông thường có thể không nhận `postHandle`/`afterCompletion` trong initial dispatch của async request.
- `AsyncHandlerInterceptor#afterConcurrentHandlingStarted` cho phép xử lý khi controller chuyển sang concurrent handling.
- Khi async result hoàn tất, Servlet container có thể dispatch request lại; interceptor chain có thể chạy trong async dispatch rồi mới nhận completion callbacks theo semantics tương ứng.
- `OncePerRequestFilter` có những cơ chế chọn lọc việc áp dụng cho async/error dispatch; không nên coi một lần thực thi ở thread đầu tiên là toàn bộ vòng đời request.

### 12.2. Không dùng ThreadLocal/MDC thiếu cleanup

Nếu filter/interceptor đặt MDC request ID, phải bảo đảm xóa hoặc propagate phù hợp:

~~~text
Request thread #1:
  setup MDC
  start async
  cleanup state thread #1

Worker thread:
  nếu cần trace phải propagate context rõ ràng
  execute async logic
  cleanup state worker thread

Async dispatch thread:
  restore/derive trace nếu cần
  serialize response
  cleanup state
~~~

Không nên dựa vào `finally` của filter initial dispatch để đo tổng thời gian cho mọi async response; kết quả đó có thể chỉ là thời gian gửi công việc sang async, chưa phải thời gian hoàn thành.

### 12.3. Error dispatch là một luồng riêng

Khi exception không được MVC xử lý, servlet container có thể thực hiện `ERROR` dispatch tới error endpoint, ví dụ `/error` tùy cấu hình. Một số filters có thể áp dụng thêm trong `ERROR` dispatch nếu registration và hooks cho phép.

Khi test thấy filter log hai lần cho một request lỗi, cần xem dispatcher types, `shouldNotFilterErrorDispatch` và cơ chế error handling, không vội kết luận filter bị đăng ký trùng. Ngược lại, nếu filter thực sự được auto-register hai lần, cũng cần kiểm tra bean/registration thật.

## 13. Tác động của CORS và Spring Security lên thứ tự

### 13.1. Preflight request có thể được xử lý trước controller

Trình duyệt có thể gửi CORS preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

Tùy cấu hình CORS ở filter/Spring MVC/Security, preflight có thể được xử lý sớm và **không chạy controller POST**. Không assert rằng `OrderController.create()` phải chạy cho preflight. Một số path có thể được Spring MVC handler mapping/CORS processor xử lý; các lớp khác có thể bị Security chặn trước khi tới đó nếu CORS không tích hợp đúng.

### 13.2. Security có thể trả 401/403 trước MVC

Nếu API dùng Spring Security:

- Một filter bảo vệ authentication/authorization có thể dừng request trước `DispatcherServlet`.
- `HandlerInterceptor.preHandle` không thể thay thế security enforcement.
- Với MockMvc, việc tắt servlet filters sẽ làm mất một phần bằng chứng về security.
- Các test có `@WithMockUser` có thể mô phỏng authentication nhưng không kiểm chứng toàn bộ quy trình lấy JWT từ network. Muốn kiểm tra JWT filter thực, gửi Authorization header và dùng security chain/issuer setup phù hợp.

Một test phải xác nhận đúng boundary cần bảo vệ: nếu yêu cầu là “request thiếu token bị từ chối bởi security filter chain”, không bỏ `SecurityFilterChain` chỉ để API test pass.

### 13.3. Thứ tự CORS và security không nên đoán

Preflight thường không mang credentials/token như request chính. Nếu Security xử lý trước CORS không đúng, preflight có thể bị từ chối. Thiết kế CORS configuration trong Security/filter chain theo khuyến nghị của stack đang dùng; test `OPTIONS` và actual `POST` riêng.

## 14. MockMvc, WebMvcTest và HTTP server thật khác nhau thế nào?

### 14.1. `MockMvc` kiểm tra Spring MVC mà không mở socket

`MockMvc` mô phỏng servlet request/response và chạy MVC infrastructure. Nó phù hợp kiểm tra:

- Routing, HTTP method và status.
- Content-Type/Accept và conversion.
- Bean validation và exception advice.
- Header/filter/interceptor behavior **nếu chúng được đăng ký trong test setup**.
- Controller/service/DB behavior khi dùng full Spring Boot test context với datasource thật.

Nhưng `MockMvc` không kiểm tra network TCP/TLS, container-specific behavior của embedded server, reverse proxy hoặc deployment topology.

### 14.2. `@WebMvcTest` là MVC slice

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService service;

    // Kiểm tra MVC contract trong một context được giới hạn.
}
~~~

`@MockitoBean` có trong Spring Framework 6.2+/Spring Boot phiên bản tương thích; dự án cũ có thể dùng `@MockBean`. Ví dụ cần các import tương ứng. MVC slice thường chỉ tải tập component MVC, không tự khởi động database hoặc toàn bộ service. Filter, interceptor, advice và security nào hiện diện phụ thuộc slice scanning/config và những class được import.

**Cảnh báo:** `@WebMvcTest` không phải cách mặc định để chứng minh `OrderService` đã commit dữ liệu vào PostgreSQL hoặc Kafka producer gửi thành công.

### 14.3. `@SpringBootTest` + `@AutoConfigureMockMvc`

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderFullMvcIT {
    @Autowired MockMvc mvc;
}
~~~

Cách này nạp application context rộng hơn, có thể dùng service/repository thật và Testcontainers datasource. Nhưng HTTP request vẫn được đưa qua MockMvc, không qua socket thực.

Đừng vô tình dùng:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

khi bài test cần chứng minh Servlet filters/Spring Security filter chain chạy. Tùy cấu hình test, bỏ filters sẽ khiến request được xử lý mà không đi qua logic bạn định kiểm tra.

### 14.4. `MockMvcBuilders.standaloneSetup` cần đăng ký explicit

Với setup thủ công:

~~~java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new OrderController(orderService))
        .addFilters(new RequestIdFilter())
        .addInterceptors(new RequestTraceInterceptor())
        .build();
~~~

Đây là khung minh họa để nêu rõ việc **manual registration**: standalone setup không tự tải toàn bộ Spring Boot configuration, security filters hoặc Jackson modules tùy chỉnh. Nếu integration test cần pipeline giống application thật, thường chọn `webAppContextSetup` với config phù hợp hoặc `@SpringBootTest` + `@AutoConfigureMockMvc`.

### 14.5. Khi nào phải chạy HTTP server thật?

Nếu yêu cầu bao gồm socket behavior, actual servlet container, TLS, reverse proxy, deployed filters, forwarded headers hoặc runtime networking, cân nhắc:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpSocketIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Test
    void servesRequestOverHttpSocket() {
        // Gửi request đến ứng dụng đang lắng nghe trên random port.
        // Assert HTTP status, headers, content type và body.
    }
}
~~~

Ví dụ cần imports `org.springframework.boot.test.web.server.LocalServerPort`, `org.springframework.boot.test.web.client.TestRestTemplate` và Spring Boot test/JUnit. Đây là skeleton để phân biệt scope; API request/fixture cụ thể phải được bổ sung. `RANDOM_PORT` chạy server thực, nhưng không tự kiểm tra production reverse proxy/TLS nếu những thành phần ấy chưa nằm trong môi trường test.

**Lựa chọn hợp lý:** dùng MockMvc để phản hồi nhanh về MVC contract, và một số bài HTTP socket thật cho những rủi ro cần container/network semantics.

## 15. Thực hành HTTP + PostgreSQL Testcontainers: chứng minh nhiều tầng

### 15.1. Vì sao pipeline HTTP xanh vẫn chưa chắc DB đúng?

Trong ví dụ controller ở mục 7, status `201` và JSON contract cho thấy filter/MVC/converter hoạt động, nhưng để chứng minh service ghi database thật, cần query đúng row do request tạo.

Mục tiêu scenario:

> `POST /api/orders` với ID riêng phải trả `201`, echo request ID, serialize JSON đúng và lưu đúng một order trong PostgreSQL.

Với application có PostgreSQL Testcontainers đã cấu hình bằng `@ServiceConnection` hoặc `@DynamicPropertySource`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiDatabaseIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void passesHttpPipelineAndPersistsOrder() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String trace = "it-" + UUID.randomUUID();

        mvc.perform(post("/api/orders")
                .header("X-Request-Id", trace)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 1
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated())
            .andExpect(header().string("X-Request-Id", trace))
            .andExpect(jsonPath("$.requestId").value(trace))
            .andExpect(jsonPath("$.clientOrderId")
                    .value(clientOrderId));

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE client_order_id = ?
            """,
            Integer.class,
            clientOrderId);

        assertThat(count).isEqualTo(1);
    }
}
~~~

Ví dụ là phần nội dung một lớp JUnit minh họa, cần imports và hạ tầng/schema/service như đã mô tả. Đặc biệt:

- Không tự nhận DB thật nếu datasource vẫn trỏ H2/in-memory.
- Không mặc định thêm `@Transactional` vào test nếu muốn xác minh dữ liệu commit của controller/service trong transaction của ứng dụng.
- Nếu request xử lý bất đồng bộ, chờ kết quả nghiệp vụ có deadline trước khi query.
- Query theo `clientOrderId` riêng để tránh pass giả từ dữ liệu test khác.
- Dọn dữ liệu theo quyền sở hữu; không `TRUNCATE` bảng dùng chung trong khi các test chạy song song.

### 15.2. Khi hành vi còn liên quan Kafka/outbox

Một test đầy đủ hơn có thể:

1. Gửi HTTP request qua filter/interceptor/converter.
2. Assert database row và outbox event tương ứng ID riêng.
3. Kích hoạt outbox publisher thực.
4. Đọc một Kafka record đúng topic/key/event ID.
5. Assert consumer hoặc downstream effect bằng polling theo ID.

Không nên gộp Kafka vào mọi bài filter/interceptor chỉ vì hệ thống dùng Kafka. Chia thành test HTTP pipeline, test transaction/outbox và test messaging để lỗi dễ định vị. Khi thật sự cần full flow, dùng hạ tầng và correlation ID để theo dõi từng ranh giới.

## 16. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Thành phần đáng nghi | Cách xác minh |
| --- | --- | --- |
| `X-Request-Id` không có trên response | Filter chưa đăng ký/path mismatch hoặc logic header | Kiểm tra FilterRegistrationBean, MockMvc addFilters, request/response headers |
| Filter log hai lần cho request lỗi | ERROR dispatch hoặc đăng ký trùng | Xem DispatcherType và cơ chế filter registration |
| Interceptor không chạy cho 401 | Security chặn trước MVC | Kiểm tra Spring Security filter chain và authorization |
| `preHandle` chạy, controller không chạy | Validation/converter lỗi hoặc preHandle khác trả false | Xem handler mapping, exception type, interceptor ordering |
| `postHandle` không chạy khi malformed JSON | Exception trong argument conversion | Kiểm tra HandlerExceptionResolver/`afterCompletion` |
| `postHandle` không thể chỉnh JSON | Body được converter ghi trước callback | Dùng ResponseBodyAdvice/return-value handling phù hợp |
| Controller nhận DTO null/thiếu field | Converter/JSON naming/binding khác contract | Assert raw request, Content-Type, Jackson config, validation |
| Request nhận `415` | Không có converter đọc media type/handler consumes mismatch | Kiểm tra Content-Type, converters, `@PostMapping(consumes=...)` |
| Response nhận `406` | Không có converter ghi representation client chấp nhận | Kiểm tra Accept, produces, converter list |
| API trả 200 nhưng body sai UTF-8 | Encoding/serialization/header xử lý sai | Kiểm tra charset, actual bytes, response headers |
| `MockMvc` pass nhưng HTTP socket test fail | Server/filter/forwarded header/TLS behavior khác | Dùng RANDOM_PORT và client thật |
| Body rỗng khi tới `@RequestBody` | Filter đọc request InputStream trước converter | Dùng wrapper/đổi vị trí logging |
| Request async log kết thúc quá sớm | Filter đo initial dispatch, chưa đến completion | Dùng async-aware instrumentation |
| Query DB pass nhờ data cũ | Assertion không lọc theo test ID | Tạo unique ID, query/cleanup theo ID |
| CI chỉ fail khi chạy toàn suite | Mutable state, context cache, container lifecycle | Xem log filter chain, Spring cache, Testcontainers, fixture |

## 17. Những phản mẫu cần tránh

### 17.1. Dùng Filter để làm business transaction

Filter không biết đầy đủ hợp đồng service, không quản lý tự nhiên transaction của nghiệp vụ và có thể áp dụng cho mọi endpoint kể cả health/error. Đặt transaction trong service/application layer; filter chỉ xử lý concerns cross-cutting ở tầng servlet.

### 17.2. Dùng Interceptor để làm security thay vì SecurityFilterChain

Interceptor không bao phủ request bị filter chặn hoặc những luồng không đi tới handler mapping. Authorization nên dùng Spring Security và cơ chế bảo vệ phù hợp; interceptor chỉ hỗ trợ metadata/quan sát có tính chất MVC khi cần.

### 17.3. Dựa vào postHandle để thay đổi JSON response

Đối với `@ResponseBody`/`ResponseEntity`, converter có thể đã ghi body khi `postHandle` được gọi. Dùng `ResponseBodyAdvice` hoặc thiết kế response DTO/serializer hợp lý trước bước write.

### 17.4. Đọc request body hai lần không có wrapper đúng

Servlet input stream không phải buffer tùy ý có thể đọc lại. Logging filter không được phá `@RequestBody` conversion. Đặc biệt cẩn trọng khi upload file lớn hoặc có thông tin nhạy cảm.

### 17.5. Đoán thứ tự Filter bằng tên class

Filter order là thông số registration; security chain có ordering riêng; dispatcher types ảnh hưởng số lần lọc. Test thứ tự theo tình huống thực và inspect configuration.

### 17.6. Bật MockMvc mà bỏ toàn bộ filters

`@AutoConfigureMockMvc(addFilters=false)` giúp đơn giản hóa một số test nhưng làm sai phạm vi khi bài test phải bảo vệ security, CORS hoặc request ID filter.

### 17.7. Cho rằng HTTP 201 đủ chứng minh DB/Kafka

Một response tốt không chứng minh transaction/outbox/message delivery. Cần query/probe theo ID riêng ở các ranh giới quan trọng hoặc test riêng từng seam.

### 17.8. Assert callback order cứng nhắc trong mọi async/error path

Exception và async có thể làm `postHandle` không chạy ở lượt dispatch ban đầu; error dispatch có thể chạy filter thêm lần nữa. Chỉ đặt kỳ vọng đúng theo semantics của scenario cụ thể.

## 18. Bài tập thực hành

### Bài 1 — Dự đoán log thứ tự

Hai filter A/B có cùng URL mapping theo thứ tự A trước B; hai interceptor X/Y có thứ tự X trước Y. Mọi `preHandle` đều trả true và handler đồng bộ thành công, trả `ResponseEntity` JSON.

**Yêu cầu:** viết thứ tự các log `before`/`after` của filter, `pre`/`post`/`complete` của interceptor. Converter ghi JSON trước hay sau `postHandle`?

**Gợi ý:** filter A-before, B-before; interceptor X-pre, Y-pre; controller và conversion; Y-post, X-post; Y-complete, X-complete; B-after, A-after. Với response body trực tiếp, converter có thể ghi trước interceptor post callbacks.

### Bài 2 — Interceptor trả false

Interceptor X chạy trước Y. X.`preHandle` trả true; Y.`preHandle` trả false và tự ghi HTTP 403.

**Yêu cầu:** controller có chạy không? `postHandle` nào chạy? `afterCompletion` của X/Y có thể chạy thế nào?

**Gợi ý:** handler không được invoke; postHandle không chạy cho chuỗi bị chặn; afterCompletion của X có thể chạy để cleanup, nhưng Y chưa hoàn thành preHandle true nên không được gọi afterCompletion cho chính nó theo logic chain thông thường.

### Bài 3 — HTTP 400 khi controller chưa chạy

Một test gửi body `{"quantity":0}` tới endpoint `@Valid @RequestBody` có `@NotBlank sku` và `@Min(1) quantity`.

**Yêu cầu:** converter, validation, controller và interceptor nào có thể đã chạy? Viết MockMvc assertions phù hợp.

**Gợi ý:** handler đã match, preHandle có thể chạy, converter đọc JSON được, validation thất bại trước controller/service; exception resolver tạo 400; postHandle có thể không chạy. Assert status, error contract và không có DB row của test.

### Bài 4 — Debug request body bị mất

Một Servlet Filter dùng `request.getInputStream().readAllBytes()` để log trước `chain.doFilter`. Controller báo required request body missing.

**Yêu cầu:** chỉ ra vấn đề và đề xuất sửa an toàn cho production.

**Gợi ý:** filter đã tiêu thụ stream. Không đọc body trước; cân nhắc `ContentCachingRequestWrapper` để quan sát dữ liệu được downstream đọc, redaction và size limits, hoặc wrapper replay chuyên biệt nếu thật sự cần thay body.

### Bài 5 — Test MockMvc xanh nhưng production nhận 401

Test sử dụng `@AutoConfigureMockMvc(addFilters=false)` và gửi request không có token. Production dùng Spring Security.

**Yêu cầu:** vì sao test vẫn pass? Làm sao kiểm tra cả authentication và business status?

**Gợi ý:** servlet security filters đã bị bỏ khỏi test. Bật filters và cấu hình authentication test tương ứng; thêm ca không token nhận 401 và ca token hợp lệ đi vào controller.

### Bài 6 — Phân biệt `406` và `415`

Endpoint nhận JSON DTO và trả JSON, nhưng không có XML converter.

**Yêu cầu:** dự đoán kết quả khi gửi `Content-Type: text/plain` và khi gửi JSON hợp lệ cùng `Accept: application/xml`. Controller có thể đã chạy trong từng trường hợp không?

**Gợi ý:** `415` có thể xảy ra khi converter không đọc được body. Với `406` ở giai đoạn response serialization, side effect có thể đã diễn ra trước khi converter phát hiện không thể ghi XML. Phải thiết kế test cleanup và nghiệp vụ/idempotency tương ứng.

### Bài 7 — Mở rộng sang integration test thực

Ứng dụng lưu order và outbox trong PostgreSQL, sau đó outbox publisher gửi Kafka. Filter gắn request ID và controller trả JSON.

**Yêu cầu:** đề xuất bộ test ít trùng lặp nhưng đủ bằng chứng cho filter/header, transaction/outbox và Kafka delivery.

**Gợi ý:** một MVC HTTP contract test; một PostgreSQL IT qua API/service assert order/outbox sau commit và rollback negative path; một Kafka IT assert đúng event key/payload/delivery. Correlation ID và fixture riêng cho từng scenario, tránh bật Kafka cho mọi test.

## 19. Checklist khi review bài kiểm thử HTTP/Spring MVC

- [ ] Đã xác định ứng dụng chạy Servlet Spring MVC, không nhầm với WebFlux.
- [ ] Biết đường request đi qua servlet filters trước khi đến DispatcherServlet/handler.
- [ ] Filter registration/URL pattern/dispatcher types được kiểm tra, không chỉ tên class.
- [ ] Spring Security filter order được hiểu riêng với Servlet filter order.
- [ ] Interceptor được đăng ký qua HandlerMapping/WebMvcConfigurer với path/order hợp lý.
- [ ] `preHandle`, `postHandle`, `afterCompletion` được dùng đúng thời điểm.
- [ ] Không dựa vào `postHandle` để sửa JSON sau conversion.
- [ ] `Content-Type` và `Accept` được test riêng khi API contract yêu cầu.
- [ ] JSON conversion và Bean Validation được xem là bước khác nhau.
- [ ] Malformed JSON/invalid DTO không vô tình kích hoạt business side effects.
- [ ] Error handling có assertion về status và body, không suy diễn callback từ HTTP status.
- [ ] Các filter đọc body có wrapper/size limit/redaction phù hợp.
- [ ] Async và ERROR dispatch được xem xét nếu ứng dụng có sử dụng.
- [ ] CORS preflight và Security 401/403 có test riêng khi cần.
- [ ] `MockMvc` có filters thực nếu bài test cần kiểm tra filters/security.
- [ ] Test thực sự cần socket/TLS/container dùng HTTP server thật thay vì chỉ MockMvc.
- [ ] Nếu cần DB/messaging evidence, có Testcontainers hoặc phụ thuộc thật liên quan.
- [ ] Fixture có ID riêng, query/cleanup chỉ theo tài nguyên của test.
- [ ] Spring context cache và container lifecycle không để datasource stale.
- [ ] Có logs/correlation ID và test report giúp CI chẩn đoán đúng tầng thất bại.

## 20. Kết luận

**Servlet Filter, Spring MVC HandlerInterceptor và HttpMessageConverter nằm ở ba điểm khác nhau trong HTTP request pipeline.** Filter bao quanh xử lý ở tầng Servlet; interceptor quan sát/kiểm soát handler đã được MVC chọn; converter chuyển body theo Java type và media type trong bước argument/return-value handling. Thứ tự callbacks phụ thuộc vào đường đồng bộ, exception, Security, CORS hoặc async dispatch.

Đối với REST controller trả `@ResponseBody` hoặc `ResponseEntity`, không được suy luận `postHandle` có thể chỉnh JSON sau controller: body thường đã được serialize trước callback này. Tương tự, một request bị Security từ chối có thể không bao giờ vào MVC interceptor, còn filter có thể chạy thêm khi xảy ra ERROR dispatch.

Integration test tốt phải chọn điểm quan sát đúng: **MockMvc** cho MVC/filter/converter contract khi đăng ký đủ infrastructure, **HTTP server thật** cho socket/container behavior, và **Testcontainers + fixture/transaction cô lập** để chứng minh API thực sự tương tác với PostgreSQL, Kafka hoặc dịch vụ ngoài. Hiểu chính xác thứ tự xử lý giúp test phát hiện lỗi đúng tầng, tránh pass giả và giữ bộ kiểm thử ổn định trên CI.
