# Thiết kế port/adapter để thay thư viện mà giữ hợp đồng ứng dụng

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client thuộc tầng tích hợp: nó tạo URI, gửi method/headers/body, xác thực server, xử lý response, timeout, retry, connection pool và lỗi mạng. Ứng dụng nghiệp vụ thường cần gọi hệ thống bên ngoài, nhưng không nên để toàn bộ logic nghiệp vụ phụ thuộc trực tiếp vào một thư viện HTTP cụ thể.

Bài thuộc chương **Thiết kế tầng tích hợp**, tập trung vào **thiết kế port/adapter để thay thư viện mà giữ hợp đồng ứng dụng**. Ta sẽ đặt một port do application layer sở hữu, xây dựng adapter cho Spring RestClient và JDK HttpClient, xem xét WebClient trong ứng dụng reactive, chuyển DTO/status/header của đối tác thành kiểu dữ liệu và lỗi có ý nghĩa với ứng dụng, rồi kiểm thử contract trước khi thay implementation.

Các ví dụ dùng Java 17+, Jackson, Spring Framework 6.1+, Spring Boot 3.x, Spring WebFlux/Reactor và JUnit 5. API cụ thể cần khớp version đang dùng.

> **Nguyên tắc:** Application layer định nghĩa **điều nó cần**, còn adapter quyết định **gọi HTTP bằng cách nào**. Port không nên phơi bày RestClient, WebClient, HttpRequest, ResponseEntity, Feign RequestTemplate hay DTO riêng của nhà cung cấp. Khi thay thư viện, thay adapter và cấu hình composition root; giữ nguyên hợp đồng và quy tắc nghiệp vụ của application layer.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dependency direction trong kiến trúc ports and adapters (hexagonal architecture).
2. Phân biệt port thuộc application contract với adapter thuộc infrastructure.
3. Thiết kế interface theo use case thay vì bọc nguyên API của thư viện HTTP.
4. Dùng application-owned DTO/value objects để tránh rò rỉ provider schema.
5. Chuyển HTTP status, headers, response body và transport exceptions thành kết quả/lỗi ứng dụng ổn định.
6. Tách authentication, timeout, retry, connection pool và observability khỏi business use case.
7. Viết adapter dùng Spring RestClient và JDK HttpClient cho cùng một port.
8. Nhận biết khi nào WebClient cần một reactive port riêng và vì sao không nên block event loop.
9. Dùng composition root/Dependency Injection để chọn adapter tại runtime.
10. Kiểm thử application service bằng fake port và kiểm thử adapter bằng HTTP test server.
11. Thay thư viện HTTP theo từng bước mà không thay application contract.
12. Tránh generic HTTP wrapper, leaky DTO, retry ở nhiều tầng và global interceptor gửi nhầm credential.

## 2. Vấn đề: business code phụ thuộc trực tiếp thư viện HTTP

Một service nghiệp vụ có thể bắt đầu đơn giản:

~~~java
@Service
public class OrderService {
    private final RestClient restClient;

    public OrderService(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://partner.example")
                .build();
    }

    public Order approve(String id) {
        return restClient.post()
                .uri("/v1/orders/{id}/approve", id)
                .retrieve()
                .body(PartnerOrderDto.class)
                .toDomain();
    }
}
~~~

Đoạn code có một số vấn đề kiến trúc:

- Business service biết hostname, path, HTTP method và endpoint của đối tác.
- Business service phụ thuộc RestClient và DTO của đối tác.
- Quy tắc xử lý 404/409/429/5xx dễ bị trộn vào service.
- Thay RestClient bằng JDK HttpClient hoặc Feign buộc sửa code nghiệp vụ.
- Unit test phải mock chi tiết fluent API của HTTP library.
- Thay đổi response schema của đối tác có thể lan vào domain/application model.
- Nhiều service có thể tự cấu hình timeout/retry/auth khác nhau cho cùng upstream.

Port/adapter tạo ranh giới rõ: application chỉ biết thao tác nghiệp vụ cần thực hiện và kết quả nó cần nhận.

## 3. Dependency direction: ứng dụng sở hữu port

Trong Ports and Adapters:

- **Application core:** use cases, application services, domain/application models và các port.
- **Outbound adapter:** hiện thực port bằng HTTP, database, message broker hoặc SDK.
- **Composition root:** lắp ráp port với adapter cụ thể bằng dependency injection/configuration.

~~~mermaid
flowchart LR
    U["Inbound adapter\nREST controller / job"] --> A["Application service"]
    A --> P["Outbound port\nOrdersGateway"]
    P -. "interface" .-> R["RestClient adapter"]
    P -. "interface" .-> J["JDK HttpClient adapter"]
    P -. "interface" .-> W["WebClient adapter"]
    R --> H["Partner Orders API"]
    J --> H
    W --> H
    C["Composition root / DI"] -. "select one implementation" .-> R
~~~

Mũi tên phụ thuộc source code hướng về abstraction do application sở hữu. Adapter phụ thuộc port và implement nó. Application service không cần import package của HTTP client.

### 3.1. Port là hợp đồng của application

Một port trả lời câu hỏi: “Use case này cần khả năng gì từ hệ thống bên ngoài?”

~~~java
public interface OrdersGateway {
    Optional<OrderSnapshot> findById(OrderId orderId);

    OrderSnapshot approve(
            OrderId orderId,
            ApprovalCommand command);
}
~~~

Tên OrdersGateway thể hiện vai trò tích hợp. Các method thể hiện nhu cầu của application: tìm order và yêu cầu approve. Port không yêu cầu caller biết GET, POST, status code hoặc JSON field name.

Port có thể là inbound hoặc outbound:

- **Inbound port:** use case được bên ngoài gọi, ví dụ ApproveOrderUseCase.
- **Outbound port:** khả năng application cần từ hệ thống ngoài, ví dụ OrdersGateway.

Bài này tập trung vào outbound port cho HTTP integration.

### 3.2. Không thiết kế port như generic HTTP client

Một interface như sau thường là abstraction sai:

~~~java
public interface HttpPort {
    HttpResponse<byte[]> exchange(
            String url,
            String method,
            Map<String, String> headers,
            byte[] body);
}
~~~

Nó vẫn buộc application biết HTTP protocol, headers, serialization, response status và body. Adapter chỉ chuyển lời gọi generic sang thư viện khác; business code vẫn bị khóa vào mô hình HTTP.

Port nên thể hiện **ngôn ngữ của use case**, không phải bản sao của transport API.

## 4. Đặt package theo dependency direction

Một cách tổ chức package:

~~~text
com.example.orders
├── domain
│   ├── OrderId.java
│   ├── OrderSnapshot.java
│   └── ApprovalCommand.java
├── application
│   ├── ApproveOrderService.java
│   ├── port
│   │   └── out
│   │       └── OrdersGateway.java
│   └── error
│       ├── PartnerUnavailableException.java
│       └── PartnerRejectedException.java
├── adapter
│   └── out
│       └── partner
│           ├── restclient
│           │   └── RestClientOrdersAdapter.java
│           ├── jdk
│           │   └── JdkOrdersAdapter.java
│           ├── dto
│           │   ├── PartnerOrderResponse.java
│           │   └── PartnerApprovalRequest.java
│           └── mapping
│               └── PartnerOrderMapper.java
└── configuration
    └── PartnerHttpConfiguration.java
~~~

Quy ước quan trọng:

- domain không import Spring, Jackson, Feign hay JDK HTTP request classes.
- application.port.out không import transport-specific types.
- adapter.out.partner được phép phụ thuộc HTTP library, JSON codec và provider DTO.
- configuration là nơi lắp adapter cụ thể.
- Provider DTO không đặt trong domain package.
- Không để controller hoặc job tự khởi tạo HTTP client.

Tên package chỉ là ví dụ. Có thể tổ chức theo feature/module thay vì layer toàn cục, miễn dependency direction được giữ.

## 5. Xây application model trước khi viết adapter

Port cần kiểu dữ liệu ổn định, do application/domain định nghĩa.

### 5.1. Value object cho định danh

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order id");
        }
    }
}
~~~

Validation này là rule minh họa cho format ID mà application chấp nhận. Nếu ID thực tế cho phép Unicode hoặc ký tự khác, hãy định nghĩa theo domain contract; không sao chép validation ngẫu nhiên từ URL encoder.

### 5.2. Application snapshot

~~~java
import java.time.Instant;

public record OrderSnapshot(
        OrderId id,
        OrderStatus status,
        Instant updatedAt,
        String partnerReference) {}

public enum OrderStatus {
    PENDING,
    APPROVED,
    REJECTED,
    CANCELLED
}
~~~

OrderSnapshot là model application cần. Nó không chứa field chỉ phục vụ serialization như JsonProperty, ResponseEntity, HttpHeaders hay provider envelope.

Nếu partnerReference không thuộc ngôn ngữ nghiệp vụ, có thể giữ nó trong adapter hoặc integration metadata model riêng. Đừng thêm mọi field của đối tác vào domain chỉ vì API response có chúng.

### 5.3. Command thể hiện intent

~~~java
public record ApprovalCommand(
        String approvedBy,
        String reason,
        String idempotencyKey) {

    public ApprovalCommand {
        if (approvedBy == null || approvedBy.isBlank()) {
            throw new IllegalArgumentException("approvedBy is required");
        }
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("reason is required");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "idempotencyKey is required");
        }
    }
}
~~~

Application gửi intent approve và dữ liệu nghiệp vụ. Adapter quyết định request body JSON, header idempotency và endpoint cụ thể.

Không đặt HttpHeaders trong ApprovalCommand. Nếu cần tenant/correlation/deadline, tạo context type có ý nghĩa ở application boundary thay vì chuyển map headers tùy ý.

## 6. Định nghĩa outbound port theo use case

~~~java
import java.util.Optional;

public interface OrdersGateway {
    Optional<OrderSnapshot> findById(OrderId orderId);

    OrderSnapshot approve(
            OrderId orderId,
            ApprovalCommand command);
}
~~~

Hợp đồng cần ghi rõ semantics:

- findById trả Optional.empty() nếu order không tồn tại theo contract; lỗi upstream vẫn là lỗi.
- approve trả snapshot sau khi partner xác nhận thành công.
- Nếu partner trả conflict vì order đã được xử lý, adapter ánh xạ thành lỗi nghiệp vụ phù hợp.
- Nếu request timeout sau khi body đã gửi, kết quả có thể chưa xác định; caller phải dùng idempotency key hoặc query trạng thái.
- Port không hứa mọi lỗi đều retryable.

Một port tốt thường nhỏ và có cohesion. Nếu một interface gom orders, invoices, files, auth, health checks và pagination của nhiều upstream khác nhau, nó có thể đang phản ánh tổ chức kỹ thuật thay vì nhu cầu của một use case.

### 6.1. Port không cần mirror endpoint 1:1

Một API partner có thể có 12 endpoints, nhưng application chỉ cần hai khả năng. Port không cần phơi tất cả endpoints. Adapter có thể thực hiện nhiều HTTP calls để hoàn thành một method port nếu contract ứng dụng yêu cầu.

Ngược lại, một endpoint HTTP có thể phục vụ nhiều port/use case. Ranh giới port dựa trên application capability, không phải số lượng URL.

### 6.2. Hợp đồng đồng bộ hay bất đồng bộ?

Nếu application đang là blocking MVC/job worker, port đồng bộ có thể phù hợp:

~~~java
Optional<OrderSnapshot> findById(OrderId id);
~~~

Nếu application thực sự reactive end-to-end, port có thể dùng Mono/Flux:

~~~java
public interface ReactiveOrdersGateway {
    Mono<Optional<OrderSnapshot>> findById(OrderId id);

    Mono<OrderSnapshot> approve(
            OrderId id,
            ApprovalCommand command);
}
~~~

Điều này khiến application contract phụ thuộc Reactor API. Đó có thể là lựa chọn hợp lý nếu Reactor là programming model chủ ý của application, nhưng không nên để một adapter WebClient ép một ứng dụng blocking chuyển sang reactive chỉ để gọi một upstream.

Một abstraction trung lập hơn có thể dùng CompletionStage hoặc Flow.Publisher, nhưng mỗi abstraction có trade-offs về cancellation, backpressure và composition. Chọn theo kiến trúc của application, không theo sở thích của adapter.

**Không** implement blocking port bằng cách gọi WebClient.block() trên Reactor event-loop. Nếu buộc phải bridge hai execution models, thực hiện ở boundary có scheduler/lifecycle rõ và test dưới tải.

## 7. Lỗi ứng dụng ổn định qua nhiều adapter

HTTP library có exception taxonomy riêng:

- JDK: IOException, HttpTimeoutException, InterruptedException.
- Spring: RestClientResponseException, ResourceAccessException, WebClientResponseException.
- Apache HC5: HttpHostConnectException, ConnectTimeoutException, protocol/response exceptions.
- Feign: FeignException, RetryableException.

Không để application service catch tất cả các loại trên. Adapter chuyển chúng thành lỗi có ý nghĩa đối với application.

### 7.1. Ví dụ exception taxonomy

~~~java
public class PartnerUnavailableException extends RuntimeException {
    public PartnerUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PartnerAuthenticationException extends RuntimeException {
    public PartnerAuthenticationException(String message) {
        super(message);
    }
}

public class PartnerRejectedException extends RuntimeException {
    private final String reasonCode;

    public PartnerRejectedException(String reasonCode, String message) {
        super(message);
        this.reasonCode = reasonCode;
    }

    public String reasonCode() {
        return reasonCode;
    }
}

public class PartnerThrottledException extends RuntimeException {
    private final java.time.Duration retryAfter;

    public PartnerThrottledException(java.time.Duration retryAfter) {
        super("Partner rate limit reached");
        this.retryAfter = retryAfter;
    }

    public java.time.Duration retryAfter() {
        return retryAfter;
    }
}

public class PartnerProtocolException extends RuntimeException {
    public PartnerProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Đây là các lỗi application-level. Chúng không nhất thiết chứa HTTP status code. Nếu application cần phân biệt conflict, not-found, throttled hoặc unavailable, biểu diễn bằng type/code ổn định; không buộc caller biết 429 hay 503.

### 7.2. Không ánh xạ mọi lỗi thành unavailable

Sai:

~~~java
try {
    return callPartner();
} catch (Exception e) {
    throw new PartnerUnavailableException("Partner failed", e);
}
~~~

Cách này biến bug mapping, 401 credential sai, 403 thiếu quyền, 404 business absence, 409 conflict và malformed JSON thành cùng một lỗi. Retry/circuit breaker sẽ có quyết định sai và dashboard mất khả năng chẩn đoán.

| Lỗi upstream/transport | Application meaning thường gặp |
| --- | --- |
| DNS/connect reset/connect timeout | Partner unavailable |
| Response timeout | Partner timeout/unavailable; outcome tùy operation |
| HTTP 401 | Partner authentication/configuration failure |
| HTTP 403 | Partner authorization/configuration failure |
| HTTP 404 | Empty result hoặc not found theo port contract |
| HTTP 409/422 | Business rejection/conflict |
| HTTP 429 | Partner throttled; có thể kèm retry-after |
| HTTP 5xx | Partner unavailable/transient theo contract |
| 2xx nhưng JSON sai schema | Partner protocol failure |
| TLS trust/hostname failure | Integration security/configuration failure |
| Caller interrupt/cancel | Propagate cancellation; không biến thành retryable error |

### 7.3. Outcome không xác định sau timeout

Một POST approve có thể đã được partner xử lý nhưng response bị mất. Adapter không nên giả vờ đó là “chắc chắn chưa thực hiện”. Application cần một cách reconcile: idempotency key, lookup theo command ID hoặc query trạng thái.

Port contract nên mô tả trường hợp outcome unknown nếu nghiệp vụ cần phân biệt. Không retry command side-effect chỉ vì transport ném timeout.

## 8. Adapter là anti-corruption layer

Adapter chịu trách nhiệm chuyển đổi hai mô hình:

~~~mermaid
flowchart LR
    A["Application service"] --> P["OrdersGateway port"]
    P --> D["Partner HTTP adapter"]
    D --> Q["Build URI, headers, body"]
    Q --> H["HTTP library"]
    H --> R["Partner response/status"]
    R --> M["Map DTO + status + errors"]
    M --> P
~~~

Adapter thực hiện:

1. Nhận application command/value objects.
2. Tạo URI, method, headers và request body theo partner API.
3. Lấy credentials từ cơ chế auth được cấu hình.
4. Gửi request bằng HTTP engine.
5. Kiểm tra status và response headers.
6. Deserialize provider DTO.
7. Validate dữ liệu từ upstream.
8. Map provider DTO sang application model.
9. Map transport/protocol/status failures thành application errors.
10. Emit metrics/traces an toàn.

Adapter không nên chứa quyết định nghiệp vụ như “order có được approve trong tenant này không” nếu đó là rule của application/domain. Nó chỉ diễn giải response partner theo contract.

## 9. Provider DTO chỉ thuộc adapter

Ví dụ partner response:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerOrderResponse(
        @JsonProperty("order_ref") String orderReference,
        @JsonProperty("state") String state,
        @JsonProperty("modified_at") String modifiedAt,
        @JsonProperty("partner_extra") String partnerExtra) {}
~~~

Request của partner:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerApprovalRequest(
        @JsonProperty("approved_by") String approvedBy,
        @JsonProperty("approval_reason") String reason) {}
~~~

Mapper:

~~~java
import java.time.Instant;

public final class PartnerOrderMapper {
    public OrderSnapshot toApplication(PartnerOrderResponse response) {
        if (response.orderReference() == null
                || response.state() == null
                || response.modifiedAt() == null) {
            throw new PartnerProtocolException(
                    "Partner order response misses required fields", null);
        }

        try {
            OrderStatus status = switch (response.state()) {
                case "WAITING" -> OrderStatus.PENDING;
                case "ACCEPTED" -> OrderStatus.APPROVED;
                case "DECLINED" -> OrderStatus.REJECTED;
                case "VOID" -> OrderStatus.CANCELLED;
                default -> throw new PartnerProtocolException(
                        "Unknown partner order state: " + response.state(), null);
            };

            return new OrderSnapshot(
                    new OrderId(response.orderReference()),
                    status,
                    Instant.parse(response.modifiedAt()),
                    response.orderReference());
        } catch (PartnerProtocolException e) {
            throw e;
        } catch (RuntimeException e) {
            throw new PartnerProtocolException(
                    "Partner order fields do not match the application contract",
                    e);
        }
    }

    public PartnerApprovalRequest toPartner(ApprovalCommand command) {
        return new PartnerApprovalRequest(
                command.approvedBy(),
                command.reason());
    }
}
~~~

Mapping WAITING sang PENDING là ví dụ; mapping thực phải theo partner contract và domain semantics. Unknown enum value không nên tự biến thành PENDING, vì có thể làm application hiểu sai trạng thái. partner_extra được bỏ qua nếu application không cần.

**Không đặt annotation provider-specific trên domain model.** Nếu đổi JSON field name, adapter mapper/DTO thay đổi; port và application service không cần biết.

## 10. Spring RestClient adapter

RestClient phù hợp với ứng dụng blocking. Tạo adapter implement đúng OrdersGateway.

### 10.1. Adapter code

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.time.Duration;
import java.util.Optional;

public final class RestClientOrdersAdapter implements OrdersGateway {
    private final RestClient client;
    private final PartnerOrderMapper mapper;
    private final ObjectMapper objectMapper;

    public RestClientOrdersAdapter(
            RestClient client,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        this.client = client;
        this.mapper = mapper;
        this.objectMapper = objectMapper;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        try {
            return client.get()
                    .uri("/v1/orders/{id}", id.value())
                    .accept(org.springframework.http.MediaType.APPLICATION_JSON)
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 404) {
                            return Optional.empty();
                        }
                        if (status == 401 || status == 403) {
                            throw new PartnerAuthenticationException(
                                    "Partner rejected client credentials");
                        }
                        if (status == 429) {
                            throw new PartnerThrottledException(
                                    parseRetryAfter(
                                            response.getHeaders()
                                                    .getFirst("Retry-After")));
                        }
                        if (status >= 500) {
                            throw new PartnerUnavailableException(
                                    "Partner server error: " + status, null);
                        }
                        if (!response.getStatusCode().is2xxSuccessful()) {
                            throw new PartnerRejectedException(
                                    "HTTP_" + status,
                                    "Partner rejected order lookup");
                        }

                        PartnerOrderResponse dto =
                                objectMapper.readValue(
                                        response.getBody(),
                                        PartnerOrderResponse.class);

                        return Optional.of(mapper.toApplication(dto));
                    });
        } catch (ResourceAccessException e) {
            throw new PartnerUnavailableException(
                    "Could not reach partner", e);
        } catch (PartnerAuthenticationException
                 | PartnerThrottledException
                 | PartnerUnavailableException
                 | PartnerRejectedException
                 | PartnerProtocolException e) {
            throw e;
        } catch (Exception e) {
            throw new PartnerProtocolException(
                    "Invalid partner order response", e);
        }
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        try {
            return client.post()
                    .uri("/v1/orders/{id}/approve", id.value())
                    .header("Idempotency-Key", command.idempotencyKey())
                    .body(mapper.toPartner(command))
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 401 || status == 403) {
                            throw new PartnerAuthenticationException(
                                    "Partner rejected client credentials");
                        }
                        if (status == 409 || status == 422) {
                            throw new PartnerRejectedException(
                                    "APPROVAL_REJECTED",
                                    "Partner rejected approval");
                        }
                        if (status == 429) {
                            throw new PartnerThrottledException(
                                    parseRetryAfter(
                                            response.getHeaders()
                                                    .getFirst("Retry-After")));
                        }
                        if (status >= 500) {
                            throw new PartnerUnavailableException(
                                    "Partner approval outcome may be unknown: "
                                            + status, null);
                        }
                        if (!response.getStatusCode().is2xxSuccessful()) {
                            throw new PartnerRejectedException(
                                    "HTTP_" + status,
                                    "Partner rejected approval");
                        }

                        PartnerOrderResponse dto =
                                objectMapper.readValue(
                                        response.getBody(),
                                        PartnerOrderResponse.class);
                        return mapper.toApplication(dto);
                    });
        } catch (ResourceAccessException e) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        } catch (PartnerAuthenticationException
                 | PartnerThrottledException
                 | PartnerUnavailableException
                 | PartnerRejectedException
                 | PartnerProtocolException e) {
            throw e;
        } catch (Exception e) {
            throw new PartnerProtocolException(
                    "Invalid partner approval response", e);
        }
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

Đây là skeleton mapping để minh họa ranh giới. Production cần parse cả hai dạng Retry-After: số giây và HTTP-date; chỉ retry nếu delay nằm trong deadline và operation an toàn. Có thể trích status mapping thành helper dùng chung. Exchange callback tự kiểm tra status; không trông chờ status handlers của retrieve() chạy thay bạn.

Response body được đọc trong callback để response lifecycle rõ ràng. Với 4xx/5xx, nếu cần diagnostic body, đọc có giới hạn và không đưa raw payload nhạy cảm vào exception/log.

### 10.2. RestClient configuration nằm ngoài adapter

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerHttpConfiguration {

    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://api.partner.example")
                .defaultHeader("Accept", "application/json")
                .build();
    }

    @Bean
    OrdersGateway ordersGateway(
            RestClient partnerRestClient,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        return new RestClientOrdersAdapter(
                partnerRestClient, mapper, objectMapper);
    }
}
~~~

Bean configuration là composition root. Thực tế nên cấu hình request factory/HTTP engine với connection pool, connect/read timeout, TLS, proxy, observation và auth. Adapter không tự tạo một RestClient mới cho mỗi request.

Nếu có nhiều upstream, tạo client riêng theo logical destination/trust boundary. Không gắn một global Bearer interceptor vào client có thể gọi nhiều host.

## 11. JDK HttpClient adapter cho cùng port

Khi thay Spring RestClient bằng JDK HttpClient, application contract vẫn là OrdersGateway. Chỉ implementation của adapter thay đổi.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;
import java.util.function.Supplier;

public final class JdkOrdersAdapter implements OrdersGateway {
    private final HttpClient http;
    private final URI baseUri;
    private final Supplier<String> accessToken;
    private final ObjectMapper objectMapper;
    private final PartnerOrderMapper mapper;

    public JdkOrdersAdapter(
            HttpClient http,
            URI baseUri,
            Supplier<String> accessToken,
            ObjectMapper objectMapper,
            PartnerOrderMapper mapper) {
        this.http = http;
        this.baseUri = baseUri;
        this.accessToken = accessToken;
        this.objectMapper = objectMapper;
        this.mapper = mapper;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        URI uri = baseUri.resolve("/v1/orders/" + id.value());

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken.get())
                .GET()
                .build();

        HttpResponse<String> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException(
                    "Partner request interrupted", e);
        } catch (IOException e) {
            throw new PartnerUnavailableException(
                    "Could not complete partner request", e);
        }

        int status = response.statusCode();
        if (status == 404) {
            return Optional.empty();
        }
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException(
                    "Partner rejected client credentials");
        }
        if (status == 429) {
            throw new PartnerThrottledException(
                    parseRetryAfter(
                            response.headers().firstValue("Retry-After")
                                    .orElse(null)));
        }
        if (status >= 500) {
            throw new PartnerUnavailableException(
                    "Partner server error: " + status, null);
        }
        if (status / 100 != 2) {
            throw new PartnerRejectedException(
                    "HTTP_" + status, "Partner rejected order lookup");
        }

        try {
            PartnerOrderResponse dto = objectMapper.readValue(
                    response.body(), PartnerOrderResponse.class);
            return Optional.of(mapper.toApplication(dto));
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Invalid partner order response", e);
        }
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        URI uri = baseUri.resolve(
                "/v1/orders/" + id.value() + "/approve");

        String json;
        try {
            json = objectMapper.writeValueAsString(mapper.toPartner(command));
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Could not encode partner approval request", e);
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Content-Type", "application/json")
                .header("Authorization", "Bearer " + accessToken.get())
                .header("Idempotency-Key", command.idempotencyKey())
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        HttpResponse<String> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        } catch (IOException e) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown", e);
        }

        int status = response.statusCode();
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException(
                    "Partner rejected client credentials");
        }
        if (status == 409 || status == 422) {
            throw new PartnerRejectedException(
                    "APPROVAL_REJECTED", "Partner rejected approval");
        }
        if (status == 429) {
            throw new PartnerThrottledException(
                    parseRetryAfter(
                            response.headers().firstValue("Retry-After")
                                    .orElse(null)));
        }
        if (status >= 500) {
            throw new PartnerUnavailableException(
                    "Partner approval outcome may be unknown: " + status,
                    null);
        }
        if (status / 100 != 2) {
            throw new PartnerRejectedException(
                    "HTTP_" + status, "Partner rejected approval");
        }

        try {
            PartnerOrderResponse dto = objectMapper.readValue(
                    response.body(), PartnerOrderResponse.class);
            return mapper.toApplication(dto);
        } catch (IOException e) {
            throw new PartnerProtocolException(
                    "Invalid partner approval response", e);
        }
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

Ví dụ giả định OrderId đã giới hạn ký tự thành path segment an toàn và baseUri trỏ tới origin root (không có path prefix). Nếu ID cho phép ký tự khác hoặc upstream đặt API dưới path prefix, dùng URI builder để encode path segment và ghép base path đúng chuẩn thay vì nối chuỗi. Base URI phải là cấu hình tin cậy với HTTPS/host allowlist.

Đoạn trên dùng ofString() cho dễ đọc; nếu response có thể rất lớn, dùng streaming handler phù hợp. JDK HttpClient nên được tái sử dụng và cấu hình một lần. Java 17 không có lifecycle close như một số HTTP clients có pool do ứng dụng quản lý.

### 11.1. Cùng port, adapter khác

| Concern | RestClient adapter | JDK adapter |
| --- | --- | --- |
| Request construction | Fluent Spring API | HttpRequest.Builder |
| JSON mapping | Message converters hoặc Jackson | Jackson trực tiếp |
| Status handling | ClientHttpResponse trong exchange | HttpResponse.statusCode() |
| Timeout | Request factory/client config | HttpRequest.timeout, connect timeout |
| Connection management | Tùy request factory/engine | JDK client implementation |
| Errors | Spring exceptions + mapping | IOException/timeout/interruption + mapping |
| Application contract | OrdersGateway | OrdersGateway |

Application service không thay đổi khi chuyển từ adapter thứ nhất sang thứ hai. Đây là ý nghĩa thực tế của port/adapter.

## 12. WebClient và ranh giới reactive

WebClient không chỉ là một HTTP library khác. Nó thường được dùng cùng Reactor và non-blocking execution. Có hai lựa chọn kiến trúc:

1. Application contract là blocking; dùng RestClient/JDK synchronous adapter.
2. Application contract là reactive; define reactive port và implement bằng WebClient.

Không nên implement một port đồng bộ bằng WebClient rồi gọi block() trong mọi request mà không đánh giá scheduler, thread usage và cancellation.

### 12.1. Reactive port nếu application đã reactive

~~~java
import reactor.core.publisher.Mono;

public interface ReactiveOrdersGateway {
    Mono<Optional<OrderSnapshot>> findById(OrderId id);

    Mono<OrderSnapshot> approve(
            OrderId id,
            ApprovalCommand command);
}
~~~

Port này phụ thuộc Reactor; đó là quyết định kiến trúc có chủ ý. Các use cases reactive sẽ compose bằng Mono/Flux thay vì block.

### 12.2. WebClient adapter fragment

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class WebClientOrdersAdapter
        implements ReactiveOrdersGateway {

    private final WebClient client;
    private final PartnerOrderMapper mapper;

    public WebClientOrdersAdapter(
            WebClient client, PartnerOrderMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public Mono<Optional<OrderSnapshot>> findById(OrderId id) {
        return client.get()
                .uri("/v1/orders/{id}", id.value())
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 404) {
                        return Mono.just(Optional.empty());
                    }
                    if (status == 401 || status == 403) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerAuthenticationException(
                                                "Partner rejected credentials")));
                    }
                    if (status == 429) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerThrottledException(
                                                parseRetryAfter(
                                                        response.headers()
                                                                .asHttpHeaders()
                                                                .getFirst("Retry-After")))));
                    }
                    if (status >= 500) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerUnavailableException(
                                                "Partner server error: " + status,
                                                null)));
                    }
                    if (!response.statusCode().is2xxSuccessful()) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "HTTP_" + status,
                                                "Partner rejected lookup")));
                    }

                    return response.bodyToMono(PartnerOrderResponse.class)
                            .map(dto -> Optional.of(
                                    mapper.toApplication(dto)));
                })
                .onErrorMap(
                        org.springframework.web.reactive.function.client
                                .WebClientRequestException.class,
                        error -> new PartnerUnavailableException(
                                "Could not reach partner", error))
                .onErrorMap(
                        org.springframework.core.codec.DecodingException.class,
                        error -> new PartnerProtocolException(
                                "Invalid partner order response", error));
    }

    @Override
    public Mono<OrderSnapshot> approve(
            OrderId id, ApprovalCommand command) {
        return client.post()
                .uri("/v1/orders/{id}/approve", id.value())
                .header("Idempotency-Key", command.idempotencyKey())
                .bodyValue(mapper.toPartner(command))
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 401 || status == 403) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerAuthenticationException(
                                                "Partner rejected credentials")));
                    }
                    if (status == 409 || status == 422) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "APPROVAL_REJECTED",
                                                "Partner rejected approval")));
                    }
                    if (status == 429) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerThrottledException(
                                                parseRetryAfter(
                                                        response.headers()
                                                                .asHttpHeaders()
                                                                .getFirst("Retry-After")))));
                    }
                    if (status >= 500) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerUnavailableException(
                                                "Approval outcome may be unknown",
                                                null)));
                    }
                    if (!response.statusCode().is2xxSuccessful()) {
                        return response.releaseBody()
                                .then(Mono.error(
                                        new PartnerRejectedException(
                                                "HTTP_" + status,
                                                "Partner rejected approval")));
                    }

                    return response.bodyToMono(PartnerOrderResponse.class)
                            .map(mapper::toApplication);
                })
                .onErrorMap(
                        org.springframework.web.reactive.function.client
                                .WebClientRequestException.class,
                        error -> new PartnerUnavailableException(
                                "Approval outcome may be unknown", error))
                .onErrorMap(
                        org.springframework.core.codec.DecodingException.class,
                        error -> new PartnerProtocolException(
                                "Invalid partner approval response", error));
    }

    private static Duration parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return Duration.ZERO;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(value));
        } catch (NumberFormatException ignored) {
            return Duration.ZERO; // Production: parse HTTP-date too.
        }
    }
}
~~~

Đây là fragment minh họa mapping theo status. Production cần parse cả dạng HTTP-date của Retry-After và giới hạn error body nếu cần đọc diagnostics. ExchangeToMono cho phép adapter tự quyết định status và body lifecycle; nhánh không dùng body gọi releaseBody() để giải phóng resource.

Port reactive là một lựa chọn có chủ ý của application. Không đưa Mono vào một port blocking chỉ vì adapter sử dụng WebClient.

### 12.3. Cancellation và backpressure

Reactive port cần giữ semantics cancellation. Khi caller hủy subscription:

- WebClient/connector có thể cancel request/response stream best-effort.
- Downstream không nên tiếp tục schedule side effects.
- Cancellation không rollback side effect đã commit ở partner.
- Không swallow cancellation rồi chuyển thành success.
- Queue và prefetch phải hữu hạn.

## 13. Adapter không quyết định business policy thay application

Một adapter có thể chịu trách nhiệm:

- Map HTTP 404 thành Optional.empty() nếu port định nghĩa not-found như absence.
- Map 409/422 thành PartnerRejectedException.
- Parse Retry-After.
- Chuyển connect/read/TLS failures thành integration error.
- Deserialize và validate provider schema.

Application/service hoặc decorator chịu trách nhiệm:

- Có retry use case này không?
- Có được retry POST không?
- Bao nhiêu attempts và total deadline?
- Nếu outcome unknown, reconcile bằng idempotency key thế nào?
- Business fallback/circuit behavior có được phép không?
- Khi partner unavailable, use case fail hay dùng cached result?

Không nên để adapter âm thầm retry mọi request vì nó không biết side effect/idempotency semantics của use case.

### 13.1. Retry decorator ở port boundary

~~~java
public final class RetryingOrdersGateway implements OrdersGateway {
    private final OrdersGateway delegate;
    private final RetryPolicy policy;

    public RetryingOrdersGateway(
            OrdersGateway delegate, RetryPolicy policy) {
        this.delegate = delegate;
        this.policy = policy;
    }

    @Override
    public Optional<OrderSnapshot> findById(OrderId id) {
        return policy.execute(() -> delegate.findById(id));
    }

    @Override
    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        // Chỉ retry khi partner bảo đảm idempotency key
        // và policy đã xác minh operation có thể replay.
        return policy.executeIdempotently(
                command.idempotencyKey(),
                () -> delegate.approve(id, command));
    }
}
~~~

RetryPolicy là application/infrastructure policy abstraction cần định nghĩa cụ thể. Ví dụ này không tự chứng minh POST an toàn: partner phải thực thi idempotency key đúng contract và caller phải biết cách xử lý outcome unknown. Đừng retry ở decorator, adapter và HTTP engine cùng lúc mà không có attempts budget tổng.

### 13.2. Circuit breaker và bulkhead

Có thể bọc port bằng resilience decorator hoặc áp dụng tại adapter boundary. Dù đặt ở đâu, key phải gắn đúng downstream/operation. Token endpoint, Orders API và Payments API là các dependencies khác nhau.

- Circuit breaker không nên mở vì 400/401/403 nếu chúng là lỗi request/configuration.
- Bulkhead giới hạn in-flight operations.
- Rate limiter giới hạn tốc độ gọi.
- Timeout phải phù hợp business deadline.
- Metrics phải tách transport failure khỏi business rejection.

## 14. Context: correlation, tenant, deadline và idempotency

Một số thông tin request cần đi qua nhiều layer. Đừng biến port thành Map<String,String> headers.

Có thể dùng context type:

~~~java
import java.time.Instant;

public record IntegrationCallContext(
        String correlationId,
        String tenantId,
        Instant deadline,
        String idempotencyKey) {}
~~~

Port có thể nhận context tường minh:

~~~java
public interface OrdersGateway {
    Optional<OrderSnapshot> findById(
            OrderId id, IntegrationCallContext context);

    OrderSnapshot approve(
            OrderId id,
            ApprovalCommand command,
            IntegrationCallContext context);
}
~~~

Adapter map các trường phù hợp thành HTTP headers:

- correlationId → X-Correlation-Id theo partner contract.
- tenantId → tenant header nếu API yêu cầu và policy cho phép.
- deadline → timeout budget còn lại; không gửi timestamp tùy ý nếu partner không hỗ trợ.
- idempotencyKey → Idempotency-Key nếu partner có semantics này.

Không đưa Authorization header từ caller vào context để forward nguyên xi. Authentication nên được adapter/client configuration quản lý. Không dùng ThreadLocal làm cơ chế duy nhất cho tenant/correlation trong reactive flows; context propagation phải phù hợp execution model.

## 15. Authentication và destination thuộc adapter configuration

Application service không nên tự tạo Basic/Bearer header. Adapter lấy token qua credential provider hoặc Spring Security authorized-client manager, sau đó gắn vào request cho đúng upstream.

Ví dụ dependency:

~~~java
public interface PartnerAccessTokenProvider {
    String accessToken();
}
~~~

Adapter dùng provider để lấy token. Port application vẫn không biết OAuth client credentials, token endpoint hay refresh behavior.

Mỗi downstream nên có client configuration riêng nếu khác:

- Base URL/host allowlist.
- OAuth registration/audience/scope.
- TLS truststore/client certificate.
- Proxy route.
- Connection pool.
- Timeout.
- Rate limit/circuit breaker.

Không dùng một global interceptor gắn token Orders lên mọi URL. Nếu adapter nhận next URL từ response, phải validate destination trước khi gắn credential.

## 16. Composition root: thay adapter bằng cấu hình

Application service chỉ inject port:

~~~java
public final class ApproveOrderService {
    private final OrdersGateway orders;

    public ApproveOrderService(OrdersGateway orders) {
        this.orders = orders;
    }

    public OrderSnapshot approve(
            OrderId id, ApprovalCommand command) {
        OrderSnapshot current = orders.findById(id)
                .orElseThrow(() ->
                        new OrderNotFoundException(id));

        if (current.status() != OrderStatus.PENDING) {
            throw new OrderCannotBeApprovedException(id);
        }

        return orders.approve(id, command);
    }
}
~~~

Spring configuration chọn implementation:

~~~java
@Configuration(proxyBeanMethods = false)
public class OrdersAdapterConfiguration {

    @Bean
    OrdersGateway ordersGateway(
            RestClient partnerRestClient,
            PartnerOrderMapper mapper,
            ObjectMapper objectMapper) {
        return new RestClientOrdersAdapter(
                partnerRestClient, mapper, objectMapper);
    }
}
~~~

Khi chuyển sang JDK adapter, chỉ thay bean:

~~~java
@Bean
OrdersGateway ordersGateway(
        HttpClient partnerHttpClient,
        URI partnerBaseUri,
        PartnerAccessTokenProvider tokens,
        ObjectMapper objectMapper,
        PartnerOrderMapper mapper) {
    return new JdkOrdersAdapter(
            partnerHttpClient,
            partnerBaseUri,
            tokens::accessToken,
            objectMapper,
            mapper);
}
~~~

Không đăng ký đồng thời hai bean cùng implement port nếu không có qualifier/selection rõ. Dùng profile/property/conditional configuration có validation để đảm bảo chỉ một adapter active.

## 17. Kiểm thử: application service không cần HTTP mock

Application service test bằng fake port:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ApproveOrderServiceTest {

    @Test
    void approvesPendingOrderThroughPort() {
        OrderId id = new OrderId("A-101");
        OrderSnapshot pending = new OrderSnapshot(
                id, OrderStatus.PENDING,
                Instant.parse("2026-01-01T00:00:00Z"), "partner-1");
        OrderSnapshot approved = new OrderSnapshot(
                id, OrderStatus.APPROVED,
                Instant.parse("2026-01-01T00:01:00Z"), "partner-1");

        OrdersGateway fake = new OrdersGateway() {
            @Override
            public Optional<OrderSnapshot> findById(OrderId requested) {
                return Optional.of(pending);
            }

            @Override
            public OrderSnapshot approve(
                    OrderId requested, ApprovalCommand command) {
                assertEquals(id, requested);
                return approved;
            }
        };

        ApproveOrderService service = new ApproveOrderService(fake);
        OrderSnapshot result = service.approve(
                id,
                new ApprovalCommand("operator-7", "verified", "idem-001"));

        assertEquals(OrderStatus.APPROVED, result.status());
    }
}
~~~

Test không biết RestClient/JDK/JSON/HTTP status. Nó chỉ xác minh use case và port interaction. Fake phải phản ánh contract thật; không biến fake thành một implementation khác với semantics production.

### 17.1. Test application rule không gọi partner khi không hợp lệ

~~~java
@Test
void rejectsNonPendingOrderBeforeCallingApprove() {
    OrderId id = new OrderId("A-102");
    OrderSnapshot alreadyApproved = new OrderSnapshot(
            id, OrderStatus.APPROVED,
            Instant.parse("2026-01-01T00:00:00Z"), "partner-2");

    AtomicInteger approveCalls = new AtomicInteger();

    OrdersGateway fake = new OrdersGateway() {
        @Override
        public Optional<OrderSnapshot> findById(OrderId requested) {
            return Optional.of(alreadyApproved);
        }

        @Override
        public OrderSnapshot approve(
                OrderId requested, ApprovalCommand command) {
            approveCalls.incrementAndGet();
            throw new AssertionError("Must not call partner");
        }
    };

    var service = new ApproveOrderService(fake);

    assertThrows(OrderCannotBeApprovedException.class, () ->
            service.approve(
                    id,
                    new ApprovalCommand("operator-7", "review", "idem-002")));

    assertEquals(0, approveCalls.get());
}
~~~

Đây là test application policy, không phải adapter test.

## 18. Adapter contract tests với MockWebServer

Adapter test phải xác minh HTTP behavior và mapping. MockWebServer tạo một HTTP server loopback để ghi nhận request và trả response có kiểm soát.

### 18.1. Kiểm tra RestClient adapter gửi đúng request

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.util.Optional;

class RestClientOrdersAdapterTest {

    @Test
    void mapsPartnerResponseIntoApplicationModel() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {
                              "order_ref": "A-101",
                              "state": "ACCEPTED",
                              "modified_at": "2026-01-01T00:00:00Z",
                              "partner_extra": "ignored"
                            }
                            """));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var adapter = new RestClientOrdersAdapter(
                    client,
                    new PartnerOrderMapper(),
                    new ObjectMapper());

            Optional<OrderSnapshot> result =
                    adapter.findById(new OrderId("A-101"));

            assertTrue(result.isPresent());
            assertEquals(OrderStatus.APPROVED, result.get().status());

            RecordedRequest request = server.takeRequest();
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/orders/A-101", request.getPath());
            assertEquals("application/json",
                    request.getHeader("Accept"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

Đây là adapter contract test. Nếu adapter cấu hình auth interceptor, kiểm tra request có Bearer token giả đúng nơi; không in token trong assertion failure message.

### 18.2. Kiểm tra status mapping

| Mock response | Kết quả port mong đợi |
| --- | --- |
| 200 JSON hợp lệ | Optional.of(OrderSnapshot) |
| 404 | Optional.empty() |
| 401/403 | PartnerAuthenticationException |
| 409/422 khi approve | PartnerRejectedException |
| 429 + Retry-After | PartnerThrottledException |
| 503 | PartnerUnavailableException |
| 200 malformed JSON | PartnerProtocolException |
| Disconnect/timeout | PartnerUnavailableException hoặc outcome-unknown theo operation |

Đừng chỉ assert exception class; kiểm tra rằng 404 không bị map thành unavailable và 401 không bị retry tự động. Với POST, xác minh idempotency key được gửi.

### 18.3. Chạy cùng contract suite cho hai adapter

Có thể tạo abstract contract test hoặc test factory nhận adapter factory:

~~~java
interface OrdersGatewayContract {
    OrdersGateway createAdapter(MockWebServer server);
}
~~~

Sau đó chạy cùng các trường hợp status, DTO mapping, request method/path/header và idempotency cho RestClient adapter lẫn JDK adapter. Điều này giảm nguy cơ adapter mới vô tình thay đổi semantics.

## 19. Kiểm thử kiến trúc và dependency leakage

Unit test không đủ để đảm bảo domain/application không import infrastructure. Có thể dùng ArchUnit hoặc module boundaries để kiểm tra:

- domain package không phụ thuộc Spring HTTP, Apache, OkHttp hay Feign.
- application.port package không phụ thuộc Spring HTTP hoặc Reactor nếu port blocking.
- adapter được phép phụ thuộc application port và HTTP library.
- configuration có thể phụ thuộc adapter để wiring.
- Provider DTO chỉ được tham chiếu trong adapter/mapping/tests.

Ví dụ ArchUnit concept:

~~~java
noClasses()
    .that().resideInAPackage("..domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "org.springframework..",
        "org.apache.hc..",
        "okhttp3..",
        "feign..");
~~~

Đây là fragment; cần import ArchUnit API và tích hợp vào test suite của dự án. Không block mọi dependency vào java.net nếu domain có lý do hợp lệ dùng URI/value types; rule phải phản ánh boundary thực.

## 20. Thay thư viện HTTP mà giữ application contract

Một migration an toàn có thể đi theo trình tự:

1. **Chụp contract hiện tại:** ghi lại method, status mapping, DTO semantics, timeout, retry, auth, TLS, proxy và pagination behavior.
2. **Định nghĩa port:** thiết kế theo use case và application model, không theo fluent API của thư viện cũ.
3. **Tách mapper/DTO:** chuyển provider JSON types ra khỏi application/domain.
4. **Đưa implementation cũ vào adapter:** giữ behavior hiện có trong khi service chuyển sang port.
5. **Viết application tests:** fake port để xác minh use case không phụ thuộc HTTP.
6. **Viết adapter contract tests:** request/response/status/error semantics.
7. **Implement adapter mới:** dùng cùng port và chạy cùng contract suite.
8. **So sánh operational config:** pool, TLS, proxy, timeouts, retries, metrics và shutdown lifecycle.
9. **Chọn adapter tại composition root:** dùng feature/config rollout có thể rollback.
10. **Quan sát production:** latency, error classes, pool pending, retry counts và partner quota.
11. **Gỡ implementation cũ:** chỉ sau khi behavior và vận hành ổn định.

Không đổi cả HTTP library, API contract, timeout, retry, TLS và response mapping trong cùng một release nếu không cần thiết. Tách thay đổi giúp xác định nguyên nhân khi có regression.

### 20.1. Không chạy hai side-effect adapters song song chỉ để so sánh

Với GET read-only, shadow request có thể hữu ích nếu upstream cho phép. Với POST approve/payment/create, gọi cả adapter cũ và mới có thể tạo side effect hai lần. Không dùng dual-write/shadow call cho command trừ khi có idempotency và partner contract cho phép.

### 20.2. Rollback phải đổi implementation, không đổi business rule

Nếu adapter mới lỗi, composition root có thể chuyển lại adapter cũ. Application service vẫn gọi cùng port. Nếu rollback cần sửa business service, boundary chưa đủ ổn định hoặc hai adapters đang implement semantics khác nhau.

## 21. Observability ở adapter boundary

Mỗi adapter nên tạo telemetry theo logical downstream và operation:

| Signal | Ghi nhận |
| --- | --- |
| Request duration | Tổng thời gian HTTP exchange |
| Status class | 2xx/4xx/5xx và status cụ thể ở telemetry nội bộ |
| Transport error | DNS/connect/TLS/timeout/reset |
| Mapping error | JSON/schema/unknown enum |
| Pool pending | Chờ connection |
| Retry attempts | Attempts theo operation và policy |
| Circuit state | Closed/open/half-open |
| Correlation ID | Trace/request correlation |
| Partner latency | Phân biệt token endpoint và business API |

Không dùng access token, secret, raw cursor, order ID hoặc PII làm metric labels. Không log toàn bộ Authorization headers/body. Error mapping nên giữ cause nội bộ để chẩn đoán nhưng message trả caller không chứa secret hoặc response body nhạy cảm.

### 21.1. Tách upstream dependencies

Nếu adapter cần gọi OAuth token endpoint trước Orders API, hai dependency phải có metrics riêng. Token endpoint 503 không đồng nghĩa Orders API 503. Nếu dùng circuit breaker, key theo downstream endpoint/operation và không để một dependency làm mở breaker cho dependency khác.

### 21.2. Không tạo telemetry hai lần ở mọi layer

Nếu HTTP engine, adapter decorator và application service đều tạo span/metric cho cùng một attempt, cần định nghĩa rõ parent/child span và naming. Application span đo use case; adapter span đo dependency call; retry attempt có thể là child span/event. Tránh đếm một request thành ba requests trong dashboard.

## 22. Những anti-pattern thường gặp

**“Port chỉ cần bọc RestClient.”** Sai. Port như exchange(url, method, headers, body) vẫn là HTTP abstraction.

**“Đặt interface trong adapter rồi để service import.”** Sai hướng dependency. Application sở hữu abstraction mà nó cần.

**“Domain model có JsonProperty của partner.”** Rò rỉ schema provider vào domain; tạo DTO và mapper riêng.

**“Trả ResponseEntity từ port.”** Caller phải biết Spring HTTP semantics; trả application model/result.

**“Trả WebClient Mono từ blocking application vì adapter dùng WebClient.”** Làm lộ implementation choice vào contract. Chỉ chọn reactive contract khi application architecture chủ ý reactive.

**“Dùng WebClient rồi block ở mọi method.”** Có thể gây block event-loop và mất lợi ích reactive; chọn execution model nhất quán.

**“Map mọi lỗi thành PartnerUnavailableException.”** Làm mất distinction giữa auth, rejection, not-found, throttling và protocol error.

**“Retry mọi IOException/5xx.”** Operation có thể đã commit side effect; cần idempotency/outcome reconciliation và deadline.

**“Adapter quyết định nghiệp vụ approve.”** Business rules thuộc application/domain; adapter chỉ giao tiếp và mapping.

**“Global interceptor gắn token cho mọi URL.”** Có nguy cơ gửi credential tới sai host/redirect.

**“Mỗi request tạo một HTTP client mới.”** Lãng phí pool/connection reuse và làm cấu hình phân tán.

**“Chỉ test application service bằng mock RestClient.”** Test bị khóa vào fluent API; dùng fake port cho business tests và HTTP test server cho adapter tests.

**“Hai adapter cùng implement port là tự động tương đương.”** Không. Chạy contract suite để kiểm tra status/error/mapping/idempotency semantics.

**“Thay implementation thì không cần theo dõi pool/TLS/proxy.”** Mỗi engine có default và lifecycle khác nhau; operational parity phải được xác minh.

## 23. Checklist production

- [ ] Port do application sở hữu và đặt ở application boundary.
- [ ] Port mô tả use case/capability, không mirror generic HTTP API.
- [ ] Domain/application model độc lập provider DTO và HTTP library.
- [ ] Provider DTO, JSON mapping và status mapping nằm trong adapter.
- [ ] Adapter chỉ làm transport, validation protocol và translation.
- [ ] Business rules nằm trong application/domain.
- [ ] Error taxonomy phân biệt unavailable, auth, rejection, throttling, protocol và not-found.
- [ ] Outcome unknown của side-effect request được mô tả và reconcile.
- [ ] Timeout/retry/deadline không bị nhân đôi qua nhiều layers.
- [ ] Retry chỉ áp dụng operation idempotent hoặc có partner idempotency contract.
- [ ] Authentication/token provider và TLS/proxy config scope đúng downstream.
- [ ] Không forward raw headers/Bearer token tới URL không được allowlist.
- [ ] Connection pool/client được reuse và đóng theo lifecycle.
- [ ] Chọn blocking/reactive contract theo application execution model.
- [ ] Không block Reactor event-loop.
- [ ] Composition root chọn một adapter rõ ràng.
- [ ] Application tests dùng fake port.
- [ ] Adapter tests xác minh request, response, status, headers và mapping.
- [ ] Cùng contract suite chạy cho adapters thay thế.
- [ ] Architecture tests chặn dependency leakage.
- [ ] Observability phân biệt use-case span và upstream request attempt.
- [ ] Không log credential, token hoặc payload nhạy cảm.
- [ ] Migration có rollout, rollback và không dual-call side-effect một cách mù quáng.

## 24. Bài tập thực hành tổng hợp

Một ứng dụng Orders đang dùng Spring RestClient gọi Partner API. Team muốn chuyển một số integration sang JDK HttpClient và WebClient, đồng thời giữ nguyên application service.

Thực hiện:

1. Vẽ dependency graph hiện tại và xác định business classes đang import RestClient/Partner DTO.
2. Định nghĩa OrdersGateway với các method theo use case.
3. Tạo OrderId, OrderSnapshot, ApprovalCommand và error types ở application/domain boundary.
4. Chuyển provider DTO và mapping WAITING/ACCEPTED/DECLINED vào adapter.
5. Implement RestClient adapter cho findById và approve.
6. Viết JUnit fake-port test cho ApproveOrderService.
7. Viết MockWebServer tests cho 200/404/401/403/409/429/503/malformed JSON.
8. Implement JDK HttpClient adapter cùng port; chạy cùng contract suite.
9. So sánh timeout, connection pooling, TLS, proxy và metrics giữa hai adapters.
10. Nếu application reactive, định nghĩa reactive port riêng và implement WebClient adapter.
11. Chứng minh không block event-loop và cancellation được propagate.
12. Viết retry decorator chỉ retry GET hoặc command có idempotency key được partner hỗ trợ.
13. Mô phỏng POST timeout sau khi partner commit; thiết kế status reconciliation.
14. Tạo composition-root configuration để chọn adapter theo property/profile.
15. Viết ArchUnit rule ngăn domain/application port import Spring HTTP types.
16. Chạy migration trong staging, so sánh latency/error rate/pool pending và kiểm tra rollback.
17. Xác minh không gọi song song hai adapter cho side-effect commands trong quá trình shadow test.
18. Viết tài liệu contract cho từng port: semantics, errors, deadlines và idempotency.

### Câu hỏi tự kiểm tra

**1.** Port thuộc layer nào?  
**Đáp án:** Port mô tả khả năng application cần nên thường thuộc application layer; domain có thể sở hữu abstraction nếu đó là dependency của domain rule.

**2.** Adapter làm nhiệm vụ gì?  
**Đáp án:** Hiện thực port bằng công nghệ cụ thể và chuyển đổi protocol/DTO/errors thành application contract.

**3.** Vì sao port không nên nhận HttpHeaders?  
**Đáp án:** Nó làm application contract phụ thuộc HTTP/Spring và cho phép transport details rò vào use case.

**4.** Có nên trả ResponseEntity<T> từ port không?  
**Đáp án:** Thường không. Adapter nên map status/body thành application result/error.

**5.** Vì sao provider DTO không nên là domain model?  
**Đáp án:** Partner schema có thể đổi độc lập; adapter mapper hấp thụ thay đổi và bảo vệ application/domain.

**6.** Khi nào một reactive port hợp lý?  
**Đáp án:** Khi application architecture chủ ý reactive và các use cases compose bằng non-blocking streams; không chỉ vì adapter chọn WebClient.

**7.** Ai quyết định retry một POST?  
**Đáp án:** Application policy/orchestration theo operation semantics và idempotency contract; adapter cung cấp lỗi/metadata cần thiết.

**8.** Adapter mới có thể thay thế adapter cũ khi nào?  
**Đáp án:** Khi cùng implement port và pass cùng contract tests về request semantics, mapping, errors, timeout và idempotency.

**9.** Composition root làm gì?  
**Đáp án:** Lắp port với implementation cụ thể bằng dependency injection/configuration.

**10.** Vì sao không shadow-call cả hai adapters cho POST approve?  
**Đáp án:** Có thể tạo side effect hai lần; chỉ shadow traffic khi operation read-only hoặc có idempotency/partner contract rõ ràng.

> **Ghi nhớ:** Port là **hợp đồng do application sở hữu**; adapter là **implementation có thể thay thế**. Đặt provider DTO, HTTP status, headers, serialization, TLS và client-specific exceptions ở adapter. Application chỉ nhận model và lỗi có ý nghĩa nghiệp vụ. Khi RestClient được thay bằng JDK HttpClient hoặc WebClient, giữ port và contract tests ổn định, chọn adapter tại composition root, rồi xác minh lại timeout, retry, pool, security và observability.
