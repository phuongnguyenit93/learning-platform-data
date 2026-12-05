# Circuit breaker cho opaque token introspection: chịu lỗi mà không bỏ qua xác thực

Trong kiến trúc **OAuth 2.0 Resource Server** sử dụng **opaque access token**, mỗi yêu cầu API có thể khiến Spring Security phải gọi **Authorization Server (AS)** thông qua **token introspection (RFC 7662)**. Khi AS chậm, mất kết nối, gặp lỗi TLS hoặc quá tải, những lời gọi xác minh token có thể kéo dài, chiếm thread/connection của Resource Server (RS), làm các request mới tiếp tục dồn về AS và tạo hiệu ứng **cascading failure**.

**Circuit breaker** là cơ chế theo dõi kết quả gọi một phụ thuộc, tạm ngừng gọi khi dấu hiệu lỗi vượt ngưỡng, rồi cho phép một lượng nhỏ request thử lại khi phụ thuộc có cơ hội phục hồi. Đặt circuit breaker quanh lời gọi **`OpaqueTokenIntrospector`** có thể bảo vệ RS và AS khỏi retry/connection storm. Nhưng **circuit breaker không phải bộ xác thực**, không hiểu token có hợp lệ hay không và **không có quyền biến một lời gọi bị từ chối thành `Authentication` thành công**.

Bài thuộc chương **Remote call resilience** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu của module là hiểu opaque access token so với JWT, cách RS xác minh qua introspection, quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài tập trung vào **Circuit breaker** trong lời gọi introspection, sử dụng **Spring Security Servlet/MVC**, Resilience4j và các nguyên tắc OAuth bảo mật. Ví dụ có thể cần điều chỉnh theo phiên bản Spring Boot/Spring Security/Resilience4j của dự án.

> **Bất biến an ninh:** Khi circuit breaker **OPEN**, AS chưa xác minh được access token cho request mới. Kết quả đúng là **từ chối cấp quyền và báo dependency unavailable**, trừ khi có **kết quả introspection đã xác minh trước đó vẫn còn TTL hợp lệ theo chính sách được phê duyệt**. **Không** tự tạo principal, tự đặt `active:true`, không fallback sang JWT decoder tùy ý và không kéo dài cache hết hạn.

## 1. Bài toán: RS phụ thuộc introspection online

Ví dụ Orders API nhận:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Luồng bình thường:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database
    C->>RS: GET /api/orders/42 Bearer T1
    RS->>AS: POST /introspect T1; auth RS caller
    AS-->>RS: 200 active=true, aud, scope, exp
    RS->>RS: Kiểm audience/scope và tạo Authentication
    RS->>DB: Kiểm owner/tenant của order 42
    DB-->>RS: Order được phép
    RS-->>C: 200 OK
```

Nếu AS bị treo 5 giây, RS có 500 requests/giây và mỗi request đều khởi tạo một kết nối introspection riêng, số lời gọi đồng thời có thể tăng nhanh. Khi HTTP client không có timeout/pool limit, thread pool của RS bị giữ và **cả những request khác** cũng suy giảm. Các retries thiếu giới hạn còn làm AS bị tấn công tải ngay lúc đang yếu.

**Circuit breaker giải quyết nguy cơ tiếp tục gửi thêm lời gọi vào phụ thuộc đang lỗi**, không sửa nguyên nhân AS downtime, không giới hạn trực tiếp số luồng đồng thời và không thay timeout. Một hệ thống đúng cần **timeout + bulkhead/connection limits + circuit breaker + retry thận trọng + monitoring**, và chính sách fail-closed xuyên suốt.

## 2. Circuit breaker thực chất theo dõi điều gì?

Circuit breaker không kiểm định OAuth token. Nó theo dõi **kết quả và độ trễ của các lời gọi đến một phụ thuộc**.

| Tín hiệu | Ví dụ từ introspection | Có nên dùng để mở breaker? |
| --- | --- | --- |
| **Thất bại hạ tầng** | AS TCP timeout, TLS handshake fail, HTTP 5xx | **Có**, theo failure predicate |
| **Lời gọi chậm** | AS trả kết quả sau thời gian vượt ngưỡng | **Có thể**, theo slow-call threshold |
| **AS trả `active:false`** | Token sai, hết hạn, đã revoke hoặc ngoài phạm vi introspection caller | **Không xem là lỗi AS** |
| **AS trả `active:true`** | Token được AS công nhận | Remote call thành công, nhưng vẫn cần authorization |
| **Token đúng nhưng thiếu scope** | `SCOPE_orders.write` không có | **Không**, đó là authorization failure |
| **Token active nhưng sai audience** | `aud=billing-api` tại Orders API | **Không**, đó là RS token policy |
| **Không có bearer header** | Request chưa gửi credential | Không có lời gọi introspection để đo |
| **Request đã bị chặn tại gateway** | Duplicate Authorization header | Không tạo call AS; không làm breaker đổi state |

**Nên tạo một breaker theo AS endpoint/cluster hoặc nhóm phụ thuộc có cùng failure domain**, không phải một breaker riêng cho từng raw token hay user. Breaker theo token vừa thiếu ý nghĩa thống kê, vừa tạo hàng triệu instance và có thể lộ credential trong tên metric.

## 3. Ba trạng thái chính: CLOSED, OPEN, HALF_OPEN

Resilience4j dùng mô hình finite-state machine:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate >= ngưỡng\nsau minimumNumberOfCalls
    OPEN --> HALF_OPEN: Hết waitDuration;\ncó traffic hoặc automatic transition
    HALF_OPEN --> CLOSED: Probe đủ số;\nbackend phục hồi theo threshold
    HALF_OPEN --> OPEN: Probe lỗi/chậm vượt threshold
    OPEN --> OPEN: Request bị CallNotPermittedException
```

| Trạng thái | Quy tắc cho lời gọi introspection | Kết quả về xác thực |
| --- | --- | --- |
| **CLOSED** | Cho lời gọi đi AS và ghi nhận success/failure/slow | Token được đánh giá **qua AS**, không qua state của breaker |
| **OPEN** | Từ chối lời gọi mới ngay bằng `CallNotPermittedException` | **Không có bằng chứng mới**, phải fail-closed hoặc cache còn TTL |
| **HALF_OPEN** | Cho số lượng probe có giới hạn; phần vượt giới hạn bị từ chối | Chỉ probe được AS xác minh thành công mới có thể tiếp tục authorization |

### Các trạng thái đặc biệt

Resilience4j còn có **`METRICS_ONLY`**, **`DISABLED`** và **`FORCED_OPEN`**:

- **`METRICS_ONLY`** ghi metrics nhưng **không tự OPEN** dù vượt threshold.
- **`DISABLED`** bỏ chức năng bảo vệ breaker; request vẫn phụ thuộc timeout/bulkhead.
- **`FORCED_OPEN`** chặn tất cả lời gọi qua breaker.

Những trạng thái này là **cơ chế vận hành**, **không phải quyết định access token hợp lệ**. Đặc biệt, **`DISABLED` không có nghĩa tắt authentication**; nó chỉ tắt cơ chế ngắt lời gọi khi gặp lỗi.

## 4. CLOSED khác “AS khỏe mãi”; OPEN khác “token invalid”

Các trạng thái breaker là **đánh giá thống kê tạm thời về phụ thuộc**. Chúng không thay thế AS token state.

```text
Bearer T1:
  AS state = active=true
  RS audience = orders-api
  breaker = OPEN

=> RS không thể introspect mới khi breaker OPEN.
=> Không thể suy T1 active chỉ vì trước đây T1 từng hợp lệ.
=> Không thể suy T1 revoked chỉ vì breaker OPEN.
=> Nếu không có positive cache còn TTL theo policy: từ chối cấp quyền.
```

Ngược lại:

```text
Bearer T2:
  AS introspection response = 200 {"active":false}
  breaker = CLOSED

=> Remote dependency đã trả lời đúng.
=> T2 bị từ chối với 401 invalid_token.
=> Không cộng T2 vào số lỗi hạ tầng để mở breaker.
```

**Quan hệ độc lập** giữa circuit state và token activity là điều quan trọng nhất của chương này. Việc “circuit OPEN → cho qua tạm” chính là **fail-open**; việc “circuit OPEN → trả 401 invalid_token” là **fail-closed nhưng sai ngữ nghĩa**, có thể khiến OAuth client thực hiện lại consent/login vô ích.

## 5. Sliding window, failure rate và minimumNumberOfCalls

Resilience4j có hai cách thu thập thống kê:

- **`COUNT_BASED`**: cửa sổ chứa kết quả của **N lời gọi mới nhất**.
- **`TIME_BASED`**: cửa sổ chứa kết quả trong **N giây gần nhất**.

Breaker chỉ đánh giá failure/slow-call rate sau khi có ít nhất **`minimumNumberOfCalls`** được ghi nhận. Ngưỡng áp theo tỷ lệ phần trăm `failureRateThreshold` và `slowCallRateThreshold`, thường mở khi **bằng hoặc vượt** ngưỡng.

Ví dụ giả định:

```text
slidingWindowType              = COUNT_BASED
slidingWindowSize              = 20
minimumNumberOfCalls          = 10
failureRateThreshold          = 50%
slowCallRateThreshold         = 80%
slowCallDurationThreshold     = 300 ms
```

Trong 10 lời gọi introspection được tính:

| Kết quả | Số lần | Đóng góp vào failure rate |
| --- | ---: | --- |
| AS trả active=true nhanh | 3 | 0 failure |
| AS trả active=false đúng giao thức | 2 | 0 failure |
| AS timeout | 4 | 4 failures |
| AS trả HTTP 503 | 1 | 1 failure |
| **Tổng** | **10** | **5/10 = 50%** |

Với failure threshold **50%**, breaker có thể mở khi đã đủ `minimumNumberOfCalls`. Nếu 2 response `active:false` bị **đếm sai là failure**, failure rate sẽ là **70%**, tạo false circuit opens do client gửi token sai.

**Cẩn trọng:** Resilience4j có hai khái niệm **`recordException`** và **`ignoreException`** khác nhau. Exception không bị record như failure **có thể được tính là success**, trong khi exception bị **ignore** không góp vào mẫu thống kê. Đối với việc đánh giá **sức khỏe AS**, một kết luận `active:false` nhận được thành công thường nên được xem là **remote-call success**, không phải lỗi hoặc một mẫu bị loại bỏ không suy xét. Phải chọn đúng predicate và hiểu semantics.

## 6. Ngưỡng slow-call không phải timeout

**`slowCallDurationThreshold`** chỉ xác định bao lâu được coi là một lời gọi chậm để breaker thống kê. Nó **không tự hủy lời gọi HTTP**.

```text
AS response mất 5 giây
slowCallDurationThreshold = 300 ms
HTTP read timeout         = 8 giây

=> Thread vẫn có thể bị giữ ~5 giây trước khi breaker ghi nhận slow call.
=> Nếu 1000 request cùng đi vào trong trạng thái CLOSED,
   breaker không tự giới hạn concurrency.
```

Vì vậy, bảo vệ phụ thuộc nên có:

1. **Connect timeout** phù hợp latency budget.
2. **Response/read timeout** hữu hạn, kiểm hành vi HTTP client thật.
3. **Connection pool limits** hoặc **Bulkhead** để chặn mức đồng thời.
4. **Circuit breaker** để từ chối sớm khi lỗi/chậm vượt ngưỡng.
5. **Retry budget** rất hạn chế nếu có retry.

Resilience4j `TimeLimiter` có cơ chế riêng cho asynchronous operations; **không** mặc định áp timeout cho lời gọi HTTP đồng bộ chỉ bằng việc đặt một circuit breaker. Không nhầm `slowCallDurationThreshold` với `TimeLimiter.timeoutDuration`.

## 7. Phân loại exception trước khi đếm lỗi breaker

Trên Spring Security opaque Resource Server, **`OpaqueTokenIntrospector.introspect(String)`** trả một `OAuth2AuthenticatedPrincipal` khi xác minh thành công. Khi token không được AS công nhận, thường ném **`BadOpaqueTokenException`**; khi có vấn đề khác trong introspection, có thể ném **`OAuth2IntrospectionException`**. Loại exception thực tế phụ thuộc HTTP client/implementation.

| Kết quả | Exception có thể quan sát | Đếm vào breaker? | HTTP phía client sau mapping |
| --- | --- | --- | --- |
| AS `200 active=true` | Không exception | **Success** | Tiếp tục authorization |
| AS `200 active=false` | `BadOpaqueTokenException` | **Success của phụ thuộc**, nhưng **authentication failure** | 401 invalid_token |
| AS timeout, TLS, 5xx | `OAuth2IntrospectionException` hoặc loại transport đã được wrap | **Failure** | Không cấp quyền; có thể 503 |
| AS HTTP 401 (RS client secret sai) | Verification/client auth exception | **Failure** | Không trả “user token revoked”; 5xx/503 |
| Breaker OPEN từ chối call | `CallNotPermittedException` | **Không có remote call mới** | Không cấp quyền; dependency unavailable |
| Audience sai sau khi AS đã xác minh | `BadOpaqueTokenException` nếu RS chặn token | Không phải lỗi AS; **đặt check sau breaker** | Thường 401 invalid_token |
| Token active nhưng thiếu scope | Authorization deny | **Không phải lỗi AS** | 403 insufficient_scope |
| Lỗi lập trình `NullPointerException` trong wrapper | Lỗi code | Ghi metrics/alert riêng, fail closed | 5xx; không giả token invalid |

**Đừng dùng số lượng HTTP 401 của Orders API làm failure rate của AS**. Một HTTP 401 do token invalid có thể hoàn toàn chứng minh AS khỏe và phản hồi nhanh.

## 8. Kiến trúc nên đặt breaker ở đâu?

Đặt breaker **quanh lời gọi introspection tới AS**, không quanh toàn bộ quá trình **bearer credential parse + audience check + scope check + domain authorization**.

```mermaid
flowchart TD
    REQUEST["Bearer access token từ request"] --> RES["BearerTokenResolver\nkiểm header"]
    RES --> CACHE{"Positive introspection cache\ncòn TTL và hợp lệ?"}
    CACHE -- "Có" --> POLICY["Token-level policy\nissuer, aud, exp, cnf context"]
    CACHE -- "Không" --> CB["Circuit breaker\nquanh AS introspection"]
    CB --> OPEN{"Breaker OPEN?"}
    OPEN -- "Có" --> UNAV["Verification unavailable\nkhông tạo Authentication"]
    OPEN -- "Không" --> AS["SpringOpaqueTokenIntrospector\nPOST /introspect"]
    AS --> VER{"AS xác minh token?"}
    VER -- "active=false" --> BAD["401 invalid_token\nremote call không phải lỗi hạ tầng"]
    VER -- "timeout / 5xx" --> ERR["Dependency error\nbreaker ghi nhận failure"]
    VER -- "active=true" --> STORE["Lưu cache trong TTL theo policy"]
    STORE --> POLICY
    POLICY --> A{"Scope, audience, binding đạt?"}
    A -- "Không" --> DENY["Reject 401/403 theo policy"]
    A -- "Có" --> DATA["Object/tenant authorization"]
    DATA --> OK["Business response"]
```

**Lưu ý thứ tự:** nếu dùng cache **bên ngoài** breaker, cache hit hợp lệ không phải gọi AS; nhưng phải kiểm **TTL, revocation window và security policy hiện tại**. Nếu dùng cache **bên trong** breaker, breaker vẫn thấy thao tác trên wrapper nhưng có thể ghi “success” cho cache hit thay vì đo đúng availability của AS. Không có một thứ tự duy nhất cho mọi tổ chức; **phải chọn và kiểm đúng mục tiêu đo**.

**Khuyến nghị cho bài toán này:** breaker chỉ bao lời gọi từ RS đến AS; cache positive ở lớp riêng, policy audience/scope/binding phải áp trên dữ liệu đã xác minh sau đó. Không đặt các lỗi authorization do user/client tạo vào đường thống kê AS failure.

## 9. Chọn Resilience4j: dependency và phạm vi

Một lựa chọn phổ biến là **Resilience4j CircuitBreaker**. Khi tự bọc `OpaqueTokenIntrospector` bằng Java, có thể dùng **resilience4j-circuitbreaker** (không bắt buộc dùng AOP hoặc `@CircuitBreaker`).

```xml
<!-- Fragment Maven: version cần do BOM/dependencyManagement quản lý. -->
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-circuitbreaker</artifactId>
</dependency>
```

Với Spring Cloud CircuitBreaker/Resilience4j hoặc Spring Boot starter riêng, còn có auto-configuration, metrics, annotation và các property `resilience4j.circuitbreaker.instances...`. Nhưng **không trộn giả định của hai cách cấu hình**:

- **Programmatic core API:** tự tạo `CircuitBreakerConfig`, `CircuitBreaker` và inject bean.
- **Spring starter/AOP:** starter và cấu hình annotation/property tạo breaker theo instance name; phải kiểm aspect và fallback thật chạy.
- **Spring Cloud CircuitBreaker:** dùng factory abstraction, có thể kết hợp TimeLimiter/Reactive; cần đối chiếu BOM tương ứng.

**Ví dụ trong bài dùng programmatic core API** để thấy rõ việc loại lỗi OAuth không phải lỗi AS khỏi failure rate. Nếu dự án đang dùng starter, có thể quy đổi các thông số sang cấu hình tương ứng và **kiểm bằng integration test**.

## 10. Java: cấu hình một breaker riêng cho introspection AS

Một cấu hình minh họa cho dịch vụ Orders API:

```java
package example.security;

import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

@Configuration
class IntrospectionCircuitBreakerConfiguration {

    @Bean
    CircuitBreaker asIntrospectionCircuitBreaker() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
            .slidingWindowType(CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
            .slidingWindowSize(20)
            .minimumNumberOfCalls(10)
            .failureRateThreshold(50.0f)
            .slowCallRateThreshold(80.0f)
            .slowCallDurationThreshold(Duration.ofMillis(300))
            .waitDurationInOpenState(Duration.ofSeconds(5))
            .permittedNumberOfCallsInHalfOpenState(3)
            .automaticTransitionFromOpenToHalfOpenEnabled(false)
            // Đếm exception hạ tầng/không phân loại là failure.
            // BadOpaqueTokenException là một kết luận token không hợp lệ,
            // không phải AS mất khả dụng: recordException trả false
            // để lời gọi này được tính như success của dependency.
            .recordException(ex -> !(ex instanceof BadOpaqueTokenException))
            .build();

        return CircuitBreaker.of("auth-as-introspection", config);
    }
}
```

**Thông số chỉ là ví dụ**, không phải mặc định bảo mật tối ưu. Chọn window/threshold từ AS latency, volume từng region, false-open/false-closed tradeoff và SLO. Một AS nhỏ có ít traffic có thể cần `TIME_BASED` hoặc `minimumNumberOfCalls` khác, nhưng giảm quá thấp sẽ khiến một lỗi lẻ làm OPEN liên tục.

**Tại sao không gọi `ignoreException(ex -> ex instanceof BadOpaqueTokenException)` ở đây?** Cả hai cách đều tránh tính token invalid là failure, nhưng **ignore** loại kết quả khỏi denominator. Đối với **sức khỏe remote call**, AS trả `active:false` đúng giao thức là **một lần tương tác thành công**, nên cấu hình ví dụ **không ignore** mà để `recordException` trả false. Resilience4j sẽ tính exception đó là thành công theo cơ chế classification.

**Tradeoff:** predicate trên cũng ghi **lỗi lập trình không phải `BadOpaqueTokenException`** vào failure rate. Đó là lựa chọn an toàn về việc không tiếp tục dồn call khi hệ thống đang bất thường, nhưng phải **phân loại root cause riêng**, không chẩn đoán mọi breaker OPEN đều do AS. Hệ thống phức tạp có thể dùng typed wrapper cho lỗi AS đã chuẩn hóa và predicate chặt hơn, kèm unit tests đảm bảo exception lạ không bị tính success ngoài ý muốn.

## 11. Java: CircuitBreakingOpaqueTokenIntrospector

Decorator thực hiện hai nhiệm vụ:

1. Ủy quyền xác minh token cho `delegate.introspect(token)` thông qua CircuitBreaker.
2. Khi breaker không cho gọi (`CallNotPermittedException`), ném **`OAuth2IntrospectionException`** để authentication layer hiểu **verification unavailable**, không phải token invalid.

```java
package example.security;

import java.util.Objects;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CircuitBreakingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final CircuitBreaker breaker;

    public CircuitBreakingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, CircuitBreaker breaker) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.breaker = Objects.requireNonNull(breaker, "breaker");
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            // Supplier trả về principal chỉ khi delegate đã kiểm token.
            return CircuitBreaker.decorateSupplier(
                breaker, () -> delegate.introspect(token)).get();
        } catch (CallNotPermittedException denied) {
            // Breaker OPEN: chưa có kết luận về hiệu lực token.
            // Không dùng BadOpaqueTokenException và không tạo principal.
            throw new OAuth2IntrospectionException(
                "Token verification temporarily unavailable", denied);
        }
    }
}
```

**Những gì code cố tình không làm:**

- Không tạo `OAuth2AuthenticatedPrincipal` fallback từ `sub` cũ hay header `X-User-ID`.
- Không tự suy `active:false` khi breaker từ chối.
- Không log raw `token` trong exception message.
- Không tự decode opaque access token như JWT.
- Không gộp authorization policy của Orders vào thống kê phụ thuộc AS.
- Không dùng `CallNotPermittedException` như lý do retry ngay với AS khác.

**Đây là decorator đồng bộ**, phù hợp kiểu `OpaqueTokenIntrospector.introspect(String)` trên Servlet stack. Với WebFlux/Reactor, cần operator/circuit breaker phù hợp reactive và Reactor security context; không copy đoạn mã đồng bộ để block event loop.

## 12. Wiring Spring Boot: dùng đúng AS và đúng breaker

Ví dụ cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**`client-id`/`client-secret` là credential của RS khi gọi introspection**, khác `client_id` có thể xuất hiện trong metadata token của OAuth client. Secret phải đến từ secret manager/environ­ment injection phù hợp và không xuất hiện trong repository/log/metrics.

Tạo bean `OpaqueTokenIntrospector` được Spring Security sử dụng:

```java
package example.security;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueTokenResilienceConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret,
        CircuitBreaker asIntrospectionCircuitBreaker
    ) {
        // Spring Security 6.5+ hỗ trợ builder này;
        // kiểm phiên bản Spring Security thực của dự án.
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new CircuitBreakingOpaqueTokenIntrospector(
            delegate, asIntrospectionCircuitBreaker);
    }
}
```

**Lưu ý về bean wiring:**

- Khi tự khai báo bean `OpaqueTokenIntrospector`, Spring Boot auto-configuration thường **back off**, nhưng `SecurityFilterChain` phải thật sự dùng bean đó.
- Nếu chain cấu hình explicit introspector khác, breaker có thể **không chạy** dù bean đã tồn tại.
- Không tự inject `OpaqueTokenIntrospector` vào constructor của bean đang định nghĩa chính interface ấy (gây circular/self-reference).
- Nếu có nhiều AS/tenant/regions, cân nhắc breaker per trusted AS dependency; không tạo breaker mỗi request.
- Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` là API của một số bản hiện đại; đối chiếu phiên bản đang dùng thay vì đổi bừa dependency.

**Wiring không tự cung cấp timeout.** Cần cấu hình HTTP transport của delegate qua API phù hợp phiên bản và kiểm thực tế bằng một AS test stub.

## 13. Cấu hình SecurityFilterChain vẫn phải kiểm quyền

Breaker không thay OAuth security setup. Ví dụ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ phù hợp API không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Scope từ AS được Spring Security opaque Resource Server ánh xạ theo mặc định thành authority `SCOPE_...`. Nhưng **scope không phải audience** và **scope không thay object ownership**. Token `orders.read` của user A không được xem order của user B nếu domain policy không cho.

**Cấu hình trên chưa tự kiểm audience**. Khi `aud` cần thiết, thêm decorator/policy validation **bên ngoài breaker** để token sai audience không làm breaker coi AS lỗi. Nếu AS yêu cầu sender-constrained token, cần kiểm DPoP/mTLS trên request hiện tại, không chỉ introspection.

## 14. HTTP mapping: 401, 403 và 503 phải khác nhau

| Điều kiện | Ý nghĩa | Hướng response cho client |
| --- | --- | --- |
| Không Bearer token trên protected route | Chưa xác thực | **401** |
| AS trả `active:false` | Token không được AS công nhận | **401 `invalid_token`** |
| AS xác nhận token nhưng `aud` sai | Token không dành cho RS | Thường **401 `invalid_token`** |
| AS xác nhận token, scope thiếu | Đã xác thực nhưng thiếu quyền | **403 `insufficient_scope`** hoặc 403 theo policy |
| Token đúng nhưng object/tenant sai | Thiếu quyền nghiệp vụ | **403/404** theo policy |
| Breaker OPEN và không có cache hợp lệ | **Không thể kiểm token** | **503** theo custom dependency error mapping |
| AS timeout/5xx và không cache hợp lệ | **Không thể kiểm token** | Có thể **503** theo custom handler |
| Breaker HALF_OPEN giới hạn probe | Request không có permit | **503**, không phải token invalid |

Spring Security có các exception/handler liên quan:

- `BadOpaqueTokenException`: token opaque không được chấp nhận.
- `OAuth2IntrospectionException`: lỗi introspection tổng quát.
- `OpaqueTokenAuthenticationProvider` trong các phiên bản hiện hành chuyển `BadOpaqueTokenException` thành `InvalidBearerTokenException`.
- Các `OAuth2IntrospectionException` khác có thể thành `AuthenticationServiceException`.
- `BearerTokenAuthenticationEntryPoint` là đường xử lý authentication failure cho HTTP; khi muốn **503 cho dependency unavailable**, cần **custom mapping được kiểm thử**.

**Không hứa Spring Security mặc định trả 503 cho mọi lỗi AS.** Hãy test với AS stub và phiên bản chính xác; lỗi trong authentication filter có thể không đi qua `@ControllerAdvice` của Spring MVC.

## 15. Java: giữ dependency error ở HTTP layer mà không lộ token

Một `AuthenticationEntryPoint` minh họa:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

@Configuration
class AuthenticationFailureConfiguration {
    @Bean
    AuthenticationEntryPoint safeBearerEntryPoint() {
        AuthenticationEntryPoint normal =
            new BearerTokenAuthenticationEntryPoint();

        return (request, response, failure) -> {
            if (failure instanceof AuthenticationServiceException) {
                response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                response.setHeader("Cache-Control", "no-store");
                response.setCharacterEncoding("UTF-8");
                response.setContentType("application/json");
                response.getWriter().write(
                    "{\"error\":\"verification_unavailable\"}");
                return;
            }
            normal.commence(request, response, failure);
        };
    }
}
```

Gắn handler vào `oauth2ResourceServer`:

```java
// Fragment nằm trong bean SecurityFilterChain ở mục 13:
http.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationEntryPoint(safeBearerEntryPoint)
    .opaqueToken(Customizer.withDefaults()));
```

Fragment này giả định bean/biến `safeBearerEntryPoint` đã được inject; không copy song song hai cấu hình `oauth2ResourceServer` khác nhau mà không kiểm cấu trúc chain. Với nhiều filter chains, handler phải áp trên **đúng chain**. Trường hợp exception khác `AuthenticationServiceException` hoặc do custom transport trực tiếp ném cũng cần test error path phù hợp.

**Không echo `failure.getMessage()` hoặc cause từ AS** trong body công khai, vì có thể lộ endpoint nội bộ, client secret hoặc token metadata. `verification_unavailable` là mã lỗi ứng dụng cố định, **không phải Bearer `invalid_token`**.

## 16. Retry và circuit breaker: thứ tự làm thay đổi mẫu thống kê

Retry có thể giúp khắc phục **lỗi mạng thoáng qua**, nhưng dễ gây **retry storm** khi AS bị quá tải:

```text
Incoming API rate = 500 request/giây
Retry policy      = 2 retries sau lần đầu (tối đa 3 attempts)
Nếu toàn bộ request đều timeout:
Outbound AS rate có thể tiến tới 1500 attempts/giây
chưa kể các region/RS khác.
```

Có hai thứ tự phổ biến:

| Cách xếp | Cách breaker thống kê | Rủi ro |
| --- | --- | --- |
| **Breaker ngoài Retry** | Một business introspection operation có thể được tính sau nhiều attempts | Chậm phát hiện từng attempt lỗi; request giữ thread lâu |
| **Retry ngoài Breaker** | Mỗi attempt đi qua breaker; breaker nhìn nhiều failures | OPEN nhanh hơn, nhưng retries cùng request có thể làm tăng tải |

**Không có thứ tự mặc định an toàn cho mọi hệ thống**. Với authentication online, thường nên **retry rất ít hoặc không retry tại request path**, đặc biệt khi deadline ngắn và AS có nhiều replicas sau load balancer.

Nếu dùng retry:

- Chỉ retry lỗi **transport/5xx/429 theo policy**, không retry `BadOpaqueTokenException`/`active:false`.
- Không retry sai audience/scope hoặc credential RS 401.
- Giới hạn attempts, total deadline và jittered backoff.
- Không để retries của nhiều RS tạo đồng bộ traffic spike.
- Half-open probe cần giới hạn attempt để không bắn một probe thành nhiều request ngoài ý muốn.
- Khi breaker OPEN, **không** retry `CallNotPermittedException` liên tục; circuit state không phải lỗi có thể sửa bằng một lần retry ngay.

## 17. Bulkhead: breaker không giới hạn concurrency

Resilience4j **CircuitBreaker ghi outcome**, nhưng khi CLOSED nó không giới hạn số luồng/requests được phép đi vào trong cùng thời điểm. Ví dụ breaker có slidingWindowSize = 20 **không** đồng nghĩa chỉ cho 20 request đồng thời.

**Bulkhead** giúp giới hạn số concurrent calls/queue; HTTP client connection pool cũng có giới hạn tài nguyên riêng.

```mermaid
flowchart LR
    C["API requests"] --> B["Bulkhead/connection limit"]
    B --> CB["Circuit breaker"]
    CB --> HTTP["HTTP client\nconnect + read timeout"]
    HTTP --> AS["AS introspection"]
    B -- "No permit" --> RESP["Resource exhausted\nfail closed / dependency error"]
    CB -- "OPEN" --> RESP
```

| Lớp | Vai trò | Không thay thế |
| --- | --- | --- |
| **Circuit breaker** | Ngưng gọi phụ thuộc khi failure/slow-rate cao | Timeout, concurrency cap |
| **Semaphore bulkhead** | Giới hạn số lời gọi AS đồng thời | Token validation |
| **Connection pool** | Giới hạn sockets/tái sử dụng TCP/TLS | Business authorization |
| **Timeout** | Chặn chờ network vô hạn | Circuit-breaker statistical state |
| **Retry** | Thử lại lỗi ngắn hạn theo budget | AS cấp quyền |
| **Cache introspection** | Giảm số lần hỏi AS trong TTL | Revocation consistency |

Một bulkhead rejection phải được map thành **verification/resource unavailable**, không biến thành `active:true` hoặc `active:false` giả. Cẩn trọng đo metrics để biết breaker OPEN do AS lỗi hay bulkhead thiếu capacity từ chính RS.

## 18. Positive introspection cache: cách dùng khi breaker OPEN

**Positive cache** có thể lưu kết quả `active:true` từ AS trong thời gian giới hạn. Đây là một **policy chấp nhận độ trễ thu hồi** chứ không phải quyền miễn xác thực.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant Cache as Verified introspection cache
    participant CB as Circuit Breaker
    participant AS as Authorization Server
    C->>RS: Bearer T1 request #1
    RS->>Cache: lookup T1
    Cache-->>RS: miss
    RS->>CB: call AS
    CB->>AS: POST /introspect T1
    AS-->>CB: active=true (T1)
    CB-->>RS: Verified principal
    RS->>Cache: store TTL + issuer/caller
    RS-->>C: Authenticated response sau authorization
    Note over AS: AS bị lỗi, breaker OPEN
    C->>RS: Bearer T1 request #2
    RS->>Cache: lookup T1
    alt Positive cache còn TTL
        Cache-->>RS: verified metadata trong giới hạn policy
        RS-->>C: Chỉ sau aud/scope/ownership checks
    else Cache hết TTL hoặc miss
        RS->>CB: call
        CB-->>RS: rejected (OPEN)
        RS-->>C: 503 verification_unavailable
    end
```

**Những điều bắt buộc khi cache active:true:**

- Key theo **issuer/AS + fingerprint token đã bảo vệ + RS introspection caller + policy projection**. Không cache theo `sub` đơn lẻ.
- TTL **không vượt `exp`** nếu AS có cung cấp và không vượt giới hạn bảo mật của **revocation SLO**.
- Không kéo dài TTL khi AS timeout, dù breaker OPEN.
- Không chia sẻ metadata AS cho RS khác nếu caller/audience disclosure khác nhau.
- Khi positive cache trả về, phải áp **audience, scope, policy version và object-level authorization** hiện hành.
- Sender-constrained tokens vẫn phải kiểm **proof của mỗi request**.

**Quan trọng:** nếu yêu cầu “revocation có hiệu lực ngay lập tức” thực sự là bất biến, positive cache không có invalidation mạnh có thể không đáp ứng. Cần thiết kế độ nhất quán, event invalidation hoặc bắt buộc xác minh online cho operation rủi ro cao.

## 19. Negative cache và `active:false` khi breaker mở

**`active:false`** có nhiều nguyên nhân theo RFC 7662: token chưa từng tồn tại, hết hạn, bị revoke hoặc không thuộc phạm vi caller introspection. AS cố ý không tiết lộ lý do cho RS bằng response thông thường.

| Trạng thái lưu trữ | Có thể dùng khi breaker OPEN? | Lưu ý |
| --- | --- | --- |
| **Positive cache còn TTL** | Có thể, theo policy đã phê duyệt | Chấp nhận revocation lag hữu hạn |
| **Positive cache hết TTL** | **Không** | Không “stale-forever” |
| **Negative cache `active:false` còn TTL** | Có thể tiếp tục từ chối token | Không tiết lộ revoked vs unknown |
| **AS timeout được cache như negative** | **Không nên** | Lỗi mạng không chứng minh token inactive |
| **Unknown token chưa từng được AS kiểm** | Không có bằng chứng | Từ chối xác thực khi breaker OPEN |

Negative cache nên có **TTL ngắn, giới hạn số entry và eviction policy**, tránh attacker gửi vô hạn token ngẫu nhiên để gây tốn bộ nhớ. Nó **không giải quyết nguy cơ fail-open**; nó chỉ giảm tải AS với những credential từng được kiểm invalid.

**Không trả 401 “revoked” cho tất cả request khi breaker OPEN**. Một token chưa từng được kiểm trong lúc AS outage thuộc trạng thái **verification unavailable**, không phải token confirmed inactive.

## 20. Revocation: SLO của token khác thời gian mở breaker

Một token có thể bị thu hồi trước khi hết hạn; AS đổi token state/refresh family/grant rồi introspection trả `active:false`. Nhưng RS có thể còn:

- Positive introspection cache từ trước revoke.
- AS replica/cache chưa đồng bộ.
- Request đã được xác thực trước thời điểm revoke.
- Gateway cache hoặc một vùng triển khai chưa nhận invalidation.

**`waitDurationInOpenState` không phải revocation TTL.** Nó chỉ giới hạn thời gian breaker chờ trước khi thử AS lại. **`slidingWindowSize` cũng không phải kích cỡ token cache**.

Định nghĩa ví dụ:

```text
Tại t0: AS commit revoke token T1.
Tại t0+2s: RS có cache active=true của T1 còn TTL.
Tại t0+5s: Breaker OPEN vì AS timeout.
Tại t0+10s: Cache T1 hết TTL.

=> Sau t0+10s, không dùng lại cache T1 nếu AS vẫn unavailable.
=> Không được gia hạn TTL cache đến khi breaker CLOSE.
=> Revocation SLO phải tính cả cache/replica/region, không
   thể suy từ waitDurationInOpenState.
```

Các API nhạy cảm (chuyển tiền, xóa dữ liệu, quản trị) có thể cần **fresh introspection** hoặc reauthorization bổ sung thay vì cache cũ. Thiết kế này là **risk-based policy** của từng operation, không phải cấu hình của breaker đơn lẻ.

## 21. Multi-region, nhiều AS và chọn failure domain

Một hệ thống có nhiều AS clusters:

```text
Region HCM    -> AS cluster A (issuer-A)
Region SG     -> AS cluster B (issuer-B)
Region EU     -> AS replica A2 (cùng issuer-A, hợp đồng rõ)
```

**Nên cân nhắc breaker riêng theo failure domain**:

- Theo AS cluster hoặc upstream group có cùng SLO, không theo token/user.
- Cùng issuer nhưng có nhiều replicas được AS công bố: load balancer có thể chọn healthy replica **trong cùng trust boundary**.
- Khác issuer: **không gửi token sang AS khác để dò** vì có thể lộ credential và tạo token confusion.
- RS ở mỗi vùng có breaker state riêng; metrics toàn hệ thống phải phản ánh per-region divergence.
- Nếu dùng distributed cache, phải partition đúng issuer/caller/audience và thiết kế consistency.

**Opaque token thường không chứa issuer tự kiểm chứng bằng decode.** Không lấy `X-Issuer` từ client để chọn AS introspection, không thử mọi AS đến khi một nơi trả `active:true` và không fallback sang JWT acceptance khi AS tạm lỗi.

**Breaker tại RS không đo trực tiếp sức khỏe toàn AS cluster** nếu mỗi RS chỉ có ít traffic hoặc một pod bị network partition. Cần quan sát AS-side metrics, client-auth failures và replica health để tránh chẩn đoán sai.

## 22. Sender-constrained token: DPoP và mTLS vẫn phải được kiểm

Opaque token có thể là **Bearer** hoặc được ràng buộc với khóa/chứng chỉ:

- **DPoP (RFC 9449):** AS có thể trả `cnf.jkt`; RS phải kiểm proof JWT của request hiện tại gồm chữ ký, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi cần, rồi so thumbprint.
- **mTLS certificate-bound (RFC 8705):** RS phải kiểm client certificate đã được TLS stack/trusted gateway xác minh và so `cnf["x5t#S256"]`.

**Circuit breaker chỉ quanh `introspect(String token)`**, không có đủ HTTP method, URI, proof/cert context để thay sender validation.

| Tình huống | Cách xử lý |
| --- | --- |
| AS trả active=true, DPoP proof thiếu | **Từ chối**, dù breaker CLOSED |
| AS unavailable, DPoP proof hợp lệ | **Không** coi proof là bằng chứng token active |
| Breaker OPEN, có cache active còn TTL, DPoP proof sai | **Từ chối** |
| mTLS-bound token không có certificate đáng tin | **Từ chối** |
| `cnf` metadata thiếu theo sender-bound policy | **Từ chối** |

Không downgrade `Authorization: DPoP` thành Bearer khi request thiếu proof. Nếu AS outage, có khóa PoP không tự chứng minh grant còn tồn tại; kiểm proof và token state là **hai điều kiện độc lập**.

## 23. Monitoring: breaker OPEN có nghĩa gì đối với on-call?

Một bảng giám sát nên có **hai góc nhìn**: độ sẵn sàng của AS và quyết định bảo mật của RS.

| Metric / event | Giúp trả lời | Cảnh báo |
| --- | --- | --- |
| `circuitbreaker_state` | Breaker CLOSED/OPEN/HALF_OPEN bao lâu? | OPEN kéo dài, flapping |
| Failure rate và slow-call rate | AS mất khả dụng hay chậm? | Đối chiếu `minimumNumberOfCalls` |
| `not_permitted_calls` | Bao nhiêu introspection bị chặn sớm? | Tăng cao gây 503 |
| AS latency p50/p95/p99 | Thời gian remote call | Không đưa token vào label |
| AS 401 cho RS caller | Client secret/cert/permission sai? | Security/config incident |
| `token_inactive_total` | Bao nhiêu credential bị AS từ chối? | Không đồng nghĩa AS lỗi |
| `verification_unavailable_total` | Bao nhiêu request không kiểm được token? | Availability incident |
| Positive cache hit/TTL/invalidation | Cache có đang che lỗi/độ trễ revoke? | Bảo vệ SLO |
| Half-open probe outcomes | AS đã hồi phục thật chưa? | Tránh thundering herd |
| Connection pool/bulkhead saturation | RS có đang nghẽn không? | Breaker không tự giải quyết |

**Không dùng raw token, `sub`, `client_id`, user ID, URL query hay secret trong metric labels/logs**. Log nên ghi correlation ID, AS cluster tên ngắn do server đặt, route template, outcome category và latency.

Resilience4j có event publisher và metrics integration (thường qua Micrometer/starter). Một event chuyển `CLOSED → OPEN` nên gắn nguyên nhân thống kê và dependency, **không đính kèm exception message có thể chứa token/introspection URL/response body**.

### Health/readiness

Một breaker OPEN không nhất thiết phải khiến **liveness** của ứng dụng fail; việc restart hàng loạt RS có thể làm tình hình tệ hơn. **Readiness** có thể cân nhắc AS dependency theo kiến trúc, nhưng phải tránh loại mọi RS khỏi load balancer khi **AS toàn vùng bị lỗi**, gây cascading outage. Phải định nghĩa policy riêng với SRE.

## 24. Unit test: breaker mở nhưng không tự tạo principal

Ví dụ JUnit 5 dùng Resilience4j core, giả định lớp `CircuitBreakingOpaqueTokenIntrospector` ở mục 11 và Spring Security tương ứng:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class CircuitBreakingIntrospectorTest {

    private CircuitBreaker breaker() {
        var config = CircuitBreakerConfig.custom()
            .slidingWindowSize(2)
            .minimumNumberOfCalls(2)
            .failureRateThreshold(50.0f)
            .waitDurationInOpenState(Duration.ofSeconds(30))
            .recordException(ex -> !(ex instanceof BadOpaqueTokenException))
            .build();
        return CircuitBreaker.of("test-AS", config);
    }

    @Test
    void opensOnDependencyFailuresAndNeverFailsOpen() {
        AtomicInteger outboundCalls = new AtomicInteger();
        OpaqueTokenIntrospector delegate = token -> {
            outboundCalls.incrementAndGet();
            throw new OAuth2IntrospectionException("AS unavailable");
        };

        CircuitBreaker cb = breaker();
        var introspector = new CircuitBreakingOpaqueTokenIntrospector(delegate, cb);

        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T1"));
        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T2"));

        assertEquals(CircuitBreaker.State.OPEN, cb.getState());

        // Không được gọi AS thêm và không trả principal để xác thực.
        assertThrows(OAuth2IntrospectionException.class,
            () -> introspector.introspect("synthetic-T3"));
        assertEquals(2, outboundCalls.get());
    }

    @Test
    void invalidTokensDoNotTripDependencyBreaker() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Token inactive");
        };
        CircuitBreaker cb = breaker();
        var introspector = new CircuitBreakingOpaqueTokenIntrospector(delegate, cb);

        for (int i = 0; i < 4; i++) {
            assertThrows(BadOpaqueTokenException.class,
                () -> introspector.introspect("unknown-token"));
        }
        assertEquals(CircuitBreaker.State.CLOSED, cb.getState());
    }
}
```

**Điểm đáng học:** `BadOpaqueTokenException` vẫn được ném ra, bảo đảm token invalid bị từ chối, nhưng nó **không làm breaker OPEN** vì AS đã hoạt động đúng khi báo inactive. Hai lỗi `OAuth2IntrospectionException` liên tiếp khiến breaker OPEN (với ngưỡng test). Lời gọi thứ ba không đi delegate nhưng cũng **không được trở thành Authentication thành công**.

**Đây là test unit**; chưa chứng minh Spring Boot thật sự sử dụng bean decorator, client secret AS đúng hay HTTP error mapping ra 503.

## 25. Unit test HALF_OPEN và concurrency: tránh flaky tests

Trạng thái `HALF_OPEN` chỉ cho một số permit nhất định. Các test dựa trên `Thread.sleep` và timeout thực dễ bị flake khi CI chậm.

**Kịch bản test cần bao gồm:**

1. Tạo breaker riêng cho từng test, không dùng shared singleton làm test phụ thuộc thứ tự.
2. Dùng điều kiện lỗi có kiểm soát để đưa breaker từ CLOSED sang OPEN.
3. Chuyển sang HALF_OPEN bằng **test-only state transition** hoặc đồng hồ được điều khiển thông qua API phiên bản thư viện đang dùng.
4. Giữ một probe chờ tại barrier; gửi request vượt `permittedNumberOfCallsInHalfOpenState`, kỳ vọng `CallNotPermittedException` bên trong decorator được đổi thành verification unavailable.
5. Probe thành công đủ ngưỡng → CLOSED; probe lỗi/quá chậm → OPEN.
6. Cùng lúc, kiểm rằng không có principal được tạo cho request không có permit.

Ví dụ điều kiện mong muốn:

```text
permittedNumberOfCallsInHalfOpenState = 2

Probe #1: đã được permit, đang chờ AS
Probe #2: đã được permit, đang chờ AS
Probe #3: không có permit -> reject, không gọi AS

Khi #1 và #2 hoàn tất:
  nếu kết quả đạt threshold -> CLOSED
  nếu lỗi/chậm vượt threshold -> OPEN
```

**Không sử dụng `HALF_OPEN` như một cơ chế cho phép xác thực “dễ dãi hơn”**. Mỗi probe vẫn phải đi qua AS thật hoặc nguồn xác minh tin cậy và tiếp tục audience/scope/object authorization.

## 26. Integration test với AS stub: chứng minh wiring và HTTP mapping

Một test với **AS introspection stub** có thể mô phỏng `active:true`, `active:false`, timeout, AS 401 và HTTP 503.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot RS + Circuit breaker
    participant AS as AS Introspection Stub
    T->>RS: Bearer T_ACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=true, aud=orders-api, scope=orders.read
    RS-->>T: 200 nếu object policy đạt
    T->>RS: Bearer T_INACTIVE
    RS->>AS: POST /introspect
    AS-->>RS: 200 active=false
    RS-->>T: 401 invalid_token; breaker vẫn khỏe
    T->>RS: Bearer T_UNKNOWN khi AS lỗi
    RS->>AS: POST /introspect
    AS--xRS: Timeout / 503
    RS-->>T: 503 sau custom mapping
    Note over RS: Sau đủ failures breaker OPEN
    T->>RS: Bearer T_NEW
    Note over RS: Không gọi AS vì OPEN
    RS-->>T: 503 verification_unavailable
```

**Test phải xác minh các mệnh đề:**

- `Spring Security SecurityFilterChain` thật dùng bean `CircuitBreakingOpaqueTokenIntrospector`, không phải delegate mặc định.
- RS gửi **đúng POST introspection** tới AS stub với **RS test credentials**, không phải production AS.
- `active:false` dẫn đến **401** và **không tính như dependency failure**.
- AS 401 cho introspection client không được biến thành `invalid_token` của user.
- AS 5xx/timeout đủ ngưỡng gây breaker OPEN; request tiếp theo **không chạm AS**.
- Breaker OPEN không tạo `Authentication`; route protected không được vào controller.
- `BadOpaqueTokenException` không làm breaker OPEN với cấu hình failure predicate đã chọn.
- Custom `AuthenticationEntryPoint` trả **503** theo API contract khi verification unavailable.
- Khi AS phục hồi, HALF_OPEN chỉ cho một số probe đã cấu hình; kết quả thành công đưa breaker trở lại CLOSED.
- Positive cache khi có vẫn giữ TTL và revocation SLO, không kéo dài do breaker OPEN.

**Spring Security Test `with(opaqueToken())` tạo Authentication giả**, thường bypass AS HTTP và CircuitBreaker introspection. Dùng nó cho controller authorization tests, **không** dùng làm bằng chứng breaker/wiring hoạt động.

## 27. Ma trận fault injection và security negative tests

| Tình huống thử | Kết quả mong đợi |
| --- | --- |
| Một token active, đúng audience/scope | AS xác minh; endpoint chỉ cho phép theo object policy |
| Token unknown, AS trả `200 {"active":false}` | 401; breaker không cộng dependency failure |
| 100 invalid tokens liên tiếp | Không làm breaker OPEN chỉ vì token invalid |
| AS HTTP 200 nhưng thiếu `active` | Malformed protocol; không cấp quyền |
| AS HTTP 200 `active` sai kiểu | Không tự hiểu là true |
| AS HTTP 200 `active:true` nhưng sai audience | Từ chối token tại RS, không tính lỗi AS |
| Token active thiếu scope | 403, không tính lỗi AS |
| Token đúng scope nhưng khác tenant | 403/404, không tính lỗi AS |
| AS HTTP 401 do RS secret sai | Dependency/caller auth failure, không 401 invalid user token |
| AS HTTP 429 | Rate limit/backoff phù hợp, không retry storm |
| AS HTTP 500 | Circuit breaker ghi failure |
| AS HTTP 502/503/504 | Circuit breaker ghi failure |
| TLS certificate hostname mismatch | Fail-closed, không tắt TLS validation |
| DNS/connect/read timeout | Fail-closed; ghi error/latency metrics |
| Breaker OPEN với token chưa từng kiểm | Không gọi AS; 503, không tự cấp quyền |
| Breaker OPEN với cached active còn TTL | Chỉ sử dụng nếu policy cho phép; kiểm lại aud/scope/object |
| Breaker OPEN với cached active hết TTL | Không dùng, 503 |
| Breaker OPEN với negative cache active=false còn hạn | Tiếp tục từ chối token; không lộ nguyên nhân |
| Positive cache key chỉ theo user ID | Test phát hiện trộn scope/audience token |
| Breaker theo mỗi token | Test/config review phát hiện instance/cardinality bùng nổ |
| HALF_OPEN cho tối đa N probes | Request vượt permit bị từ chối, không gọi AS |
| HALF_OPEN probes đều thành công | CLOSED theo threshold |
| HALF_OPEN probes lỗi/chậm | OPEN lại |
| Slow call threshold đặt nhỏ hơn actual latency | Nhận diện false opens qua telemetry |
| Chỉ bật breaker nhưng HTTP client không timeout | Test phát hiện request vẫn treo |
| 1000 requests đồng thời khi CLOSED | Bulkhead/pool cap bảo vệ tài nguyên |
| Retry trên `active:false` | Test fail: không retry |
| Retry ngay khi `CallNotPermittedException` | Test fail: không busy-loop |
| AS down, custom fallback tạo principal | Test fail: không bao giờ được fail-open |
| AS down, fallback JWT decoder bất kỳ | Test fail: token profile/issuer không được mở rộng |
| AS down, entry point trả `invalid_token` | Test phát hiện HTTP mapping sai |
| AS down, entry point trả 503 | Kết quả contract được kiểm thử |
| AS revoke token trong lúc breaker OPEN | Không gia hạn positive cache quá TTL/SLO |
| DPoP-bound token active nhưng thiếu proof | Từ chối request |
| mTLS-bound token không có client cert đã xác minh | Từ chối request |
| Multi-issuer gửi token T1 tới AS không sở hữu | Test phát hiện token leakage/trust failure |
| Actuator trả raw token/client secret | Security test fail, log redaction bắt lỗi |
| Metrics label theo user/token value | Kiểm cardinality/privacy fail |
| Liveness fail chỉ vì breaker OPEN toàn vùng | Kiểm lại health design, tránh restart storm |

**Dùng test tokens và AS stub trong môi trường được phép**, không đưa raw credentials production vào test logs, screenshots, APM hoặc public bug reports.

## 28. Tình huống thực tế: breaker OPEN trong đợt thu hồi token

Giả sử Orders API dùng opaque T1, AS cấp `orders.read` và `aud=orders-api`. **Riêng kịch bản này**, positive cache có **TTL 20 giây** tính từ lần xác minh thành công; breaker được đặt **`waitDurationInOpenState=30s`**, khác thông số minh họa 5 giây tại mục 10 để dễ quan sát hai cơ chế độc lập.

| Thời điểm | Sự kiện | Breaker/cache | Quyết định bảo mật |
| --- | --- | --- | --- |
| **10:00:00** | AS introspect T1 → active=true | CLOSED; positive cache T1 hết hạn ở 10:00:20 | Cho phép sau owner check |
| **10:00:03** | AS bị lỗi TCP liên tiếp ở nhiều token khác | Failure rate tăng | Không cấp quyền cho token chưa xác minh |
| **10:00:05** | Breaker OPEN sau đủ mẫu lỗi | Call mới bị chặn; đến 10:00:35 mới có thể HALF_OPEN | 503 nếu không có cached active hợp lệ |
| **10:00:10** | Client dùng T1 trước khi cache hết hạn | Cache hit còn TTL | Có thể cho phép theo policy và revocation SLO |
| **10:00:12** | User revoke T1 tại AS | AS cập nhật token state | RS có thể chưa thấy revoke đến khi cache hết TTL |
| **10:00:21** | Cache T1 đã hết TTL, breaker còn OPEN | Không có bằng chứng hợp lệ | **Không cấp quyền**, 503 thay vì 401 revoked giả |
| **10:00:36** | Request mới kích hoạt HALF_OPEN, probe T1 đến AS | AS trả active=false | Probe là remote-call success; T1 bị 401 invalid_token |
| **10:00:40** | Các probe AS khác hoàn tất thành công | Breaker có thể CLOSED theo threshold | Request sau được introspect theo policy |

**Các mốc là mô hình giả định**, không phải giá trị cấu hình khuyến nghị. Nếu một số probe HALF_OPEN chưa hoàn tất, breaker có thể tiếp tục ở HALF_OPEN; nếu probes lỗi, nó OPEN lại. Điểm chính là **breaker state không bao giờ được dùng để suy token còn hiệu lực hay đã revoke**, và **TTL cache không tự gia hạn** vì breaker OPEN.

## 29. Runbook: điều tra breaker OPEN mà không tắt authentication

### Bước 1 — Xác định scope sự cố

Đo breaker state theo AS cluster/region, AS request latency, 401 từ AS dành cho introspection caller, timeout/5xx, bulkhead saturation và số request `verification_unavailable`. Xác định một pod, toàn region hay AS toàn hệ thống bị ảnh hưởng.

### Bước 2 — Tách token invalid khỏi dependency error

`active:false` từ AS là kết quả có thẩm quyền cho token; nó không làm breaker OPEN. HTTP 401 **từ AS** do client secret RS sai là lỗi credential **của RS**, khác HTTP 401 **từ RS** trả về cho OAuth client vì token invalid. Xem dependency category và correlation ID an toàn, không log raw token.

### Bước 3 — Kiểm hạ tầng AS và HTTP client

Kiểm DNS, TLS chain/hostname, secret rotation, quota/rate limit, connection pool, timeout, AS dependency database và regional routing. Không bỏ TLS validation, không tăng retries vô hạn, không gửi raw token sang AS khác.

### Bước 4 — Kiểm cấu hình breaker

Đối chiếu `minimumNumberOfCalls`, sliding window, failure/slow threshold, `waitDurationInOpenState`, half-open permits và exception predicate. Một predicate đếm token invalid là failure sẽ mở breaker sai; một predicate coi network exception là success sẽ che AS outage.

### Bước 5 — Kiểm cache và revoke

Đo positive cache còn TTL và tốc độ invalidation, AS replica lag và revocation SLO. **Không kéo dài TTL cũ** chỉ để duy trì availability. Đặc biệt với operation rủi ro cao, cân nhắc buộc fresh verification.

### Bước 6 — Khôi phục và regression

Sửa AS/TLS/secret/config và quan sát HALF_OPEN probes rồi CLOSED. Viết integration test tái hiện nguyên nhân, mapping 503/401 và negative tests; **không bật `permitAll()`, không tự tạo principal mặc định**. Việc reset breaker thủ công là thao tác có rủi ro tạo burst tải lên AS, cần theo runbook có giới hạn.

## 30. Checklist triển khai trước production

- Resource Server thực sự dùng **`oauth2ResourceServer().opaqueToken()`** và gọi AS qua HTTPS/client auth.
- **Circuit breaker chỉ bao AS introspection dependency**, không bao scope/audience/object authorization theo cách làm sai failure metrics.
- Chọn breaker theo **AS failure domain/cluster**, không tạo theo token/user.
- `active:false` và `BadOpaqueTokenException` được coi là **AS trả lời thành công**, nhưng token vẫn bị từ chối.
- Lỗi timeout/TLS/AS 5xx/AS 401 của RS caller được phân loại là **verification failure**, không phải user token revoked.
- Khi breaker OPEN, **`CallNotPermittedException` không tạo Authentication**; map thành dependency unavailable.
- Client nhận 401 invalid token khác 403 insufficient scope và 503 verification unavailable, với custom handler đã test.
- `CircuitBreakerConfig` có window, `minimumNumberOfCalls`, failure/slow thresholds, OPEN wait và HALF_OPEN permits theo SLO.
- HTTP client có **connect/read timeout hữu hạn**; breaker không thay timeout.
- Có **Bulkhead/connection pool** giới hạn concurrency; breaker không tự giới hạn thread đồng thời.
- Retry ít và bounded, không retry inactive/wrong audience/missing scope.
- Cache introspection (nếu có) dùng **issuer + token fingerprint + RS caller/policy**, TTL và revoke SLO; không stale-extend lúc AS lỗi.
- AS outage không khiến RS thử JWT/AS khác ngoài trust contract.
- Sender-constrained token vẫn kiểm **DPoP/mTLS proof mỗi request**, kể cả cache hit.
- Không log bearer token, `client_secret`, introspection body, principal full hoặc PoP key.
- Có unit tests CLOSED/OPEN/HALF_OPEN và phân loại exception; có AS-stub integration/chaos tests.
- Metrics/health phân biệt circuit OPEN, AS outage, invalid token, cache stale, errors theo region.
- Readiness/liveness không gây restart/drain storm khi AS toàn vùng lỗi.
- Runbook secret rotation, TLS failure, rate limiting và safe breaker recovery đã được thử.

## 31. Câu hỏi tự kiểm tra

1. Circuit breaker giúp gì khi AS introspection chậm hoặc không khả dụng?
2. Vì sao **breaker OPEN không chứng minh token invalid**?
3. Ba trạng thái **CLOSED, OPEN, HALF_OPEN** khác nhau như thế nào?
4. Khi AS trả HTTP 200 với `{"active":false}`, Resilience4j nên tính đó là lỗi hạ tầng hay remote-call success?
5. Khác nhau giữa `recordException(...)` trả false và `ignoreException(...)` là gì?
6. `minimumNumberOfCalls` và `slidingWindowSize` tác động thế nào đến việc breaker mở?
7. Vì sao `slowCallDurationThreshold` không tự ngắt HTTP request chậm?
8. Breaker có giới hạn số lời gọi AS đồng thời khi CLOSED không? Cần thêm cơ chế gì?
9. Khi `CallNotPermittedException` xảy ra, tại sao wrapper nên ném lỗi verification unavailable, không ném `BadOpaqueTokenException`?
10. Khi nào positive introspection cache còn TTL có thể được dùng lúc breaker OPEN? Rủi ro revoke là gì?
11. Vì sao không cache token theo `sub`?
12. Tại sao không retry `active:false` hoặc lỗi AS 401 cho credential RS?
13. `@ControllerAdvice` có chắc bắt lỗi xác thực bên trong security filter không?
14. Làm sao kiểm integration test chứng minh request thứ ba **không gọi AS** sau khi breaker OPEN?
15. HALF_OPEN chỉ có một số permit; request vượt giới hạn phải được xử lý ra sao?
16. Nếu JWT self-contained token không cần introspection online, circuit breaker ở đây có vai trò gì? Có thể tùy ý fallback opaque sang JWT khi AS lỗi không?
17. Vì sao DPoP proof hợp lệ vẫn **không đủ** khi AS unavailable và không có cache token hợp lệ?
18. Breaker per user hoặc per token có vấn đề gì đối với bộ nhớ, metrics và privacy?
19. Sự khác nhau giữa **revocation TTL/SLO** và **breaker open-wait** là gì?
20. Một circuit breaker OPEN kéo dài nên ảnh hưởng đến readiness và liveness của RS như thế nào?

**Ghi nhớ:** **Circuit breaker bảo vệ lời gọi từ Resource Server tới Authorization Server, không thay Authorization Server để quyết định token hợp lệ.** Với opaque access token, **`active:false` là kết luận token không được chấp nhận nhưng vẫn là phản hồi hợp lệ từ AS**, trong khi **timeout/5xx/CallNotPermittedException** là trạng thái **verification unavailable**. Khi breaker OPEN, **fail closed**: không cấp quyền trừ khi có introspection result **đã xác minh còn TTL theo chính sách**; không kéo dài cache để né AS outage. Kết hợp breaker với **timeout, bulkhead, retry giới hạn, cache/revocation SLO, audience/scope/object authorization, sender proof khi áp dụng, HTTP 401/403/503 mapping, testing và observability**.

**Tài liệu chính thức và RFC tham khảo:**

- Resilience4j — *CircuitBreaker*: https://resilience4j.readme.io/docs/circuitbreaker
- Resilience4j — *CircuitBreakerConfig source*: https://github.com/resilience4j/resilience4j/blob/master/resilience4j-circuitbreaker/src/main/java/io/github/resilience4j/circuitbreaker/CircuitBreakerConfig.java
- Resilience4j — *Bulkhead*: https://resilience4j.readme.io/docs/bulkhead
- Resilience4j — *Retry*: https://resilience4j.readme.io/docs/retry
- Spring Cloud CircuitBreaker — *Resilience4j integration*: https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenIntrospector API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
