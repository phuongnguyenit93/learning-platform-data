# Tách mục tiêu của Mockito, MockMvc và công cụ giả lập dịch vụ

## 1. Ba công cụ giải quyết ba câu hỏi khác nhau

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập dependency trong unit test Java. Khi ứng dụng dùng Spring MVC và gọi dịch vụ HTTP bên ngoài, một câu hỏi thường gặp là: **nên dùng Mockito, MockMvc hay WireMock để kiểm thử?**

Ba công cụ này không thay thế lẫn nhau:

- **Mockito** thay collaborator bằng mock/stub/spy, điều khiển phản hồi và xác minh tương tác của lớp đang kiểm thử.
- **MockMvc** gửi request giả lập qua hạ tầng Spring MVC trong cùng tiến trình để kiểm tra route, binding, validation, response, exception handler và các thành phần web liên quan.
- **Service virtualization** như WireMock hoặc MockWebServer dựng endpoint HTTP có thể điều khiển để client của ứng dụng gửi request thật tới đó và nhận response giả lập.

Hãy hình dung request tạo đơn hàng đi qua:

~~~text
HTTP request
    -> OrderController
        -> PlaceOrderService
            -> CatalogPort
                -> HTTP client
                    -> Catalog service bên ngoài
~~~

| Công cụ | Câu hỏi chính | Điều nó không tự chứng minh |
| --- | --- | --- |
| Mockito | Service có gọi đúng dependency, tham số, nhánh và kết quả không? | HTTP request thực, JSON serialize đúng, server ngoài hoạt động |
| MockMvc | Spring MVC nhận request và tạo HTTP response đúng không? | TCP/TLS thật hoặc logic service nếu service đã bị mock |
| WireMock/MockWebServer | HTTP client gửi request và xử lý status/header/body ra sao? | Logic thật của dịch vụ downstream |
| Testcontainers | Ứng dụng tích hợp với database/broker/service thật thế nào? | Không thay thế unit test nhanh, tập trung |

**Chọn công cụ theo ranh giới cần kiểm chứng.** Mockito phù hợp cho logic ứng dụng; MockMvc phù hợp cho hợp đồng HTTP của ứng dụng Spring; WireMock phù hợp cho giao tiếp HTTP với dependency bên ngoài. Có thể kết hợp chúng trong cùng suite, nhưng mỗi test nên có mục tiêu rõ ràng.

### Sau bài học, bạn có thể

- Phân biệt unit test dùng Mockito, MVC test dùng MockMvc và HTTP adapter test dùng WireMock.
- Dựng service thật với port mock để kiểm tra logic nghiệp vụ mà không khởi động Spring context.
- Dùng `@WebMvcTest` và `@MockitoBean` để kiểm tra controller, JSON, validation và HTTP status.
- Hiểu khác biệt giữa `standaloneSetup`, `webAppContextSetup` và `@SpringBootTest + @AutoConfigureMockMvc`.
- Dùng WireMock giả lập status, header, body và lỗi từ downstream.
- Biết khi nào cần Testcontainers hoặc integration test với server thật.
- Tránh viết một test quá lớn vừa kiểm tra controller, service, HTTP client, database và broker.

> Ví dụ hướng tới **Java 17+, Spring Boot 3.x, Spring MVC, JUnit Jupiter và Mockito**. `RestClient` được giới thiệu trong Spring Framework 6.1 (thường đi cùng Spring Boot 3.2+). `@MockitoBean` thuộc Spring Framework 6.2+; dự án cũ hơn có thể cần `@MockBean` của Spring Boot. WireMock dùng phiên bản tương thích với dependency của dự án.

## 2. Kiến trúc ví dụ: controller, application service và HTTP adapter

Dùng luồng đặt hàng có ba lớp:

1. `OrderController` tiếp nhận HTTP request, kiểm tra đầu vào và chuyển thành command.
2. `PlaceOrderService` thực hiện logic đặt hàng, hỏi giá qua một port.
3. `CatalogHttpAdapter` triển khai port bằng HTTP client để gọi catalog bên ngoài.

~~~mermaid
flowchart LR
    Client["HTTP client"] --> MVC["Spring MVC / OrderController"]
    MVC --> App["PlaceOrderService"]
    App --> Port["CatalogPort"]
    Port --> Adapter["CatalogHttpAdapter"]
    Adapter --> HTTP["RestClient"]
    HTTP --> External["Catalog service"]
~~~

`PlaceOrderService` phụ thuộc vào **interface `CatalogPort`**, không phụ thuộc chi tiết HTTP. Vì thế:

- Unit test service thay `CatalogPort` bằng Mockito mock.
- MVC test thay `PlaceOrderService` bằng mock để tập trung vào HTTP contract.
- Adapter test giữ `CatalogHttpAdapter` và HTTP client thật, nhưng trỏ request tới WireMock.
- Integration test rộng hơn có thể chạy Spring context, database hoặc dịch vụ thật nếu cần.

Không cần tạo interface cho mọi class. Chỉ tách port khi có ranh giới phụ thuộc cần thay thế hoặc kiểm soát.

## 3. Domain và port: dữ liệu thật, dependency có hành vi

Các record dưới đây là dữ liệu thật:

~~~java
package example.orders;

record CreateOrderRequest(String sku, int quantity) {}
record PlaceOrderCommand(String sku, int quantity) {}
record CatalogPrice(String sku, long unitPriceCents) {}

record OrderResult(
    String orderId,
    String sku,
    int quantity,
    long totalCents
) {}
~~~

Port của catalog và bộ sinh ID:

~~~java
package example.orders;

interface CatalogPort {
    CatalogPrice findPrice(String sku);
}

interface OrderIdGenerator {
    String nextId();
}
~~~

Các record có equality theo giá trị, dễ tạo fixture và assertion. `CatalogPort` và `OrderIdGenerator` là dependency có hành vi: chúng cung cấp dữ liệu từ nguồn khác hoặc tạo ID. Đây là các ứng viên hợp lý cho Mockito mock trong unit test service.

## 4. Service thật: logic nghiệp vụ không cần Spring MVC

~~~java
package example.orders;

final class ProductUnavailableException extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Product unavailable: " + sku);
    }
}

final class PlaceOrderService {
    private final CatalogPort catalog;
    private final OrderIdGenerator ids;

    PlaceOrderService(CatalogPort catalog, OrderIdGenerator ids) {
        this.catalog = catalog;
        this.ids = ids;
    }

    OrderResult place(PlaceOrderCommand command) {
        if (command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        CatalogPrice price = catalog.findPrice(command.sku());
        if (price == null) {
            throw new ProductUnavailableException(command.sku());
        }

        long total = Math.multiplyExact(
            price.unitPriceCents(), command.quantity()
        );

        return new OrderResult(
            ids.nextId(),
            command.sku(),
            command.quantity(),
            total
        );
    }
}
~~~

Service không biết HTTP status, JSON, header, URL hay MockMvc. Nó chỉ xử lý command và gọi port. Tách như vậy giúp unit test tập trung vào logic mà không cần khởi động Spring.

Giả định ví dụ: `CatalogPort` trả `null` khi không có sản phẩm để minh họa nhánh lỗi. Trong code production, nên chọn hợp đồng nhất quán như `Optional<CatalogPrice>` hoặc exception chuyên biệt và sử dụng xuyên suốt.

## 5. Unit test service: Mockito mock port, không mock service

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CatalogPort catalog;
    @Mock OrderIdGenerator ids;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(catalog, ids);
    }

    @Test
    void calculatesOrderTotalUsingCatalogPrice() {
        when(catalog.findPrice("SKU-BOOK"))
            .thenReturn(new CatalogPrice("SKU-BOOK", 1_250L));
        when(ids.nextId()).thenReturn("ORD-101");

        OrderResult actual = service.place(
            new PlaceOrderCommand("SKU-BOOK", 3)
        );

        assertEquals(
            new OrderResult("ORD-101", "SKU-BOOK", 3, 3_750L),
            actual
        );
        verify(catalog).findPrice("SKU-BOOK");
        verify(ids).nextId();
    }

    @Test
    void rejectsInvalidCommandBeforeCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(new PlaceOrderCommand("SKU-BOOK", 0))
        );

        verifyNoInteractions(catalog, ids);
    }

    @Test
    void rejectsMissingProduct() {
        when(catalog.findPrice("SKU-MISSING")).thenReturn(null);

        assertThrows(
            ProductUnavailableException.class,
            () -> service.place(
                new PlaceOrderCommand("SKU-MISSING", 1)
            )
        );

        verify(catalog).findPrice("SKU-MISSING");
        verifyNoInteractions(ids);
    }
}
~~~

Đây là unit test thuần:

- `PlaceOrderService` là **đối tượng thật**.
- `CatalogPort` và `OrderIdGenerator` là mock.
- `CatalogPrice`, `PlaceOrderCommand`, `OrderResult` là record thật.
- Không có Spring context, MVC dispatcher, HTTP server hoặc database.
- Test kiểm tra phép nhân và quyết định nghiệp vụ, đồng thời xác minh port được gọi đúng.

Không verify mọi helper hoặc chi tiết nội bộ chỉ vì Mockito có thể quan sát chúng.

## 6. Controller và HTTP contract

Controller nhận JSON, kiểm tra validation và chuyển request thành command. Dùng Bean Validation:

~~~java
package example.orders;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

record CreateOrderHttpRequest(
    @NotBlank String sku,
    @Positive int quantity
) {}

record OrderHttpResponse(
    String orderId,
    String sku,
    int quantity,
    long totalCents
) {}
~~~

Controller:

~~~java
package example.orders;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderService service;

    OrderController(PlaceOrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderHttpResponse> create(
        @Valid @RequestBody CreateOrderHttpRequest request
    ) {
        OrderResult result = service.place(
            new PlaceOrderCommand(request.sku(), request.quantity())
        );

        OrderHttpResponse response = new OrderHttpResponse(
            result.orderId(),
            result.sku(),
            result.quantity(),
            result.totalCents()
        );

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(response);
    }
}
~~~

Trong ví dụ, controller chịu trách nhiệm HTTP mapping:

- `POST /orders` là route.
- JSON body được deserialize thành request record.
- `@Valid` yêu cầu validation chạy.
- Request hợp lệ được chuyển thành command.
- Service result được chuyển thành response DTO.
- Thành công trả HTTP `201 Created`.

Controller không tính tổng tiền; đó là logic service. MVC test có thể thay service bằng mock để tập trung kiểm tra HTTP contract.

## 7. MockMvc kiểm tra điều gì?

`MockMvc` là framework Spring Test cho phép gửi request qua hạ tầng Spring MVC mà không cần mở HTTP server thật trên TCP port. Nó thực thi request qua `DispatcherServlet` và các thành phần MVC được cấu hình trong test context phù hợp.

Các mục tiêu phù hợp:

- Route, HTTP method và path variable.
- Deserialize JSON body, bind query/path parameters.
- Bean Validation và phản hồi `400 Bad Request`.
- Status code, response header và JSON response.
- Controller advice và exception mapping.
- Filter/interceptor nếu chúng được nạp trong cấu hình test.
- Controller gọi đúng application service với command đã chuyển đổi.

**MockMvc không tự kiểm tra** HTTP client của service gọi ra ngoài, TLS, socket, reverse proxy, network latency hoặc hành vi thật của dịch vụ downstream. Nếu service được mock trong MVC slice, logic bên trong service cũng không được thực thi.

### Các cách tạo MockMvc

- `MockMvcBuilders.standaloneSetup(controller)`: dựng MVC infrastructure tối thiểu quanh controller đã tạo; cần đăng ký converter, advice, validator hoặc interceptor cần thiết.
- `MockMvcBuilders.webAppContextSetup(context)`: dùng `WebApplicationContext` để lấy MVC infrastructure đã cấu hình.
- `@WebMvcTest`: Spring Boot test slice, thường tiện để nạp controller và MVC components liên quan.
- `@SpringBootTest` kết hợp `@AutoConfigureMockMvc`: nạp application context rộng hơn và cung cấp MockMvc.

## 8. MVC slice test: @WebMvcTest + @MockitoBean

Với Spring Framework 6.2+ (thường đi cùng Spring Boot 3.4+), có thể dùng `@MockitoBean` để thay bean service bằng Mockito mock trong test context.

~~~java
package example.orders;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired MockMvc mockMvc;

    @MockitoBean PlaceOrderService service;

    @Test
    void createsOrderAndReturns201() throws Exception {
        when(service.place(any(PlaceOrderCommand.class)))
            .thenReturn(new OrderResult(
                "ORD-101", "SKU-BOOK", 3, 3_750L
            ));

        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "sku": "SKU-BOOK",
                      "quantity": 3
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.orderId").value("ORD-101"))
            .andExpect(jsonPath("$.sku").value("SKU-BOOK"))
            .andExpect(jsonPath("$.quantity").value(3))
            .andExpect(jsonPath("$.totalCents").value(3750));

        verify(service).place(argThat(command ->
            command != null
                && command.sku().equals("SKU-BOOK")
                && command.quantity() == 3
        ));
    }

    @Test
    void invalidQuantityReturns400WithoutCallingService()
            throws Exception {
        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "sku": "SKU-BOOK",
                      "quantity": 0
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
~~~

Test đầu kiểm tra HTTP response và command controller gửi cho service. Service là mock nên không tính tổng tiền thật; expected `3_750` là phản hồi test cấu hình. Logic tính tiền đã được kiểm tra riêng trong `PlaceOrderServiceTest`.

Test thứ hai xác minh validation dừng request trước khi gọi service. Để `@Valid` hoạt động, dự án cần dependency Bean Validation phù hợp, thường là `spring-boot-starter-validation`.

### @MockitoBean và @MockBean theo phiên bản

- `@MockitoBean` thuộc Spring Framework 6.2+, package `org.springframework.test.context.bean.override.mockito.MockitoBean`.
- Ở dự án Spring Boot cũ hơn, thường dùng `@MockBean` từ `org.springframework.boot.test.mock.mockito.MockBean`.
- `@MockBean` đã bị deprecated từ Spring Boot 3.4 để chuyển sang cơ chế bean override của Spring Framework. Dùng annotation tương thích với version dự án.

`@MockitoBean` thay bean trong Spring test context; nó không giống field `@Mock` được MockitoExtension khởi tạo trong unit test thuần. Cả hai tạo mock Mockito nhưng được quản lý bởi lifecycle khác nhau.
## 9. MockMvc standaloneSetup và webAppContextSetup

Nếu không cần Spring Boot test slice, có thể dựng controller trực tiếp:

~~~java
@Test
void standaloneControllerReturnsCreated() throws Exception {
    PlaceOrderService service = mock(PlaceOrderService.class);
    when(service.place(new PlaceOrderCommand("SKU-BOOK", 2)))
        .thenReturn(new OrderResult(
            "ORD-1", "SKU-BOOK", 2, 2_500L
        ));

    OrderController controller = new OrderController(service);

    MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .build();

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"SKU-BOOK","quantity":2}
                """))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.orderId").value("ORD-1"));
}
~~~

Đoạn này cần imports cho `MockMvcBuilders`, `MediaType`, `MockMvcRequestBuilders`, `MockMvcResultMatchers` và Mockito. Nó minh họa controller test không cần nạp toàn bộ application context.

| Cách dựng | Dùng khi | Cân nhắc |
| --- | --- | --- |
| `standaloneSetup` | Test một controller, cấu hình nhỏ | Phải đăng ký thành phần MVC cần kiểm tra |
| `webAppContextSetup` | Muốn dùng MVC config từ Spring context | Cần dựng context |
| `@WebMvcTest` | Muốn test slice controller với auto-configuration MVC | Dependency ngoài slice thường phải mock/override |
| `@SpringBootTest + @AutoConfigureMockMvc` | Muốn test ứng dụng rộng hơn trong context | Chậm hơn, nhiều bean hơn, vẫn không mở TCP server |

Đừng chọn `standaloneSetup` rồi kết luận đã kiểm tra toàn bộ MVC production nếu test không đăng ký các thành phần đó.

## 10. @SpringBootTest + MockMvc khác @WebMvcTest

`@WebMvcTest` nạp lát cắt tập trung vào MVC. `@SpringBootTest` thường nạp application context rộng hơn, và `@AutoConfigureMockMvc` cung cấp MockMvc trong context đó.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApplicationMvcIntegrationTest {
    @Autowired MockMvc mockMvc;

    // Có thể dùng bean thật của service, repository và cấu hình được nạp.
}
~~~

Với full context, test có thể kiểm tra wiring controller → service → repository nếu các dependency được cấu hình. Tuy nhiên, nếu thay `CatalogPort` bằng `@MockitoBean` thì ranh giới catalog vẫn là mock. **Full context không đồng nghĩa mọi dependency đều thật.**

MockMvc vẫn xử lý request trong tiến trình test; nó không mở cổng HTTP như `@SpringBootTest(webEnvironment = RANDOM_PORT)`. Khi muốn kiểm tra embedded server và client HTTP thật gọi vào ứng dụng, chọn random port và HTTP client phù hợp.

## 11. Service virtualization: khi cần kiểm tra HTTP client thật

Giả sử `CatalogHttpAdapter` dùng Spring `RestClient` gọi catalog. Unit test service với Mockito chỉ kiểm tra `CatalogPort`; nó không xác minh adapter tạo đúng URL, HTTP method, header hoặc JSON request/response.

WireMock dựng HTTP server giả lập. Ứng dụng vẫn dùng HTTP client thật để gửi request tới endpoint WireMock. Test có thể điều khiển response:

- HTTP `200` với JSON giá.
- HTTP `404` khi SKU không tồn tại.
- HTTP `503` khi dịch vụ tạm thời không sẵn sàng.
- Response chậm, header đặc biệt hoặc body không hợp lệ.
- Xác minh HTTP method, path, query, header và body client thực gửi.

MockWebServer cũng có thể dùng để kiểm tra HTTP client; lựa chọn phụ thuộc stack và nhu cầu. Service virtualization mô phỏng **giao thức ở ranh giới**, không chạy business logic thật của downstream.

| Mockito mock | WireMock server |
| --- | --- |
| Được gọi như object Java trong JVM | Được gọi qua HTTP |
| Verify method và đối số Java | Verify HTTP method/path/header/body |
| Stub return object hoặc throw exception | Stub status/header/body/delay |
| Không kiểm tra HTTP serialization | Có thể kiểm tra JSON và HTTP exchange |
| Nhanh, phù hợp unit test | Phù hợp adapter/contract test |
| Không chứng minh network request | Client thật gửi HTTP request tới server giả |
## 12. Adapter HTTP: giữ chi tiết HTTP ngoài service

Port:

~~~java
interface CatalogPort {
    CatalogPrice findPrice(String sku);
}
~~~

Adapter triển khai port bằng `RestClient`:

~~~java
package example.orders;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

final class CatalogHttpAdapter implements CatalogPort {
    private final RestClient client;

    CatalogHttpAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public CatalogPrice findPrice(String sku) {
        try {
            CatalogPrice price = client.get()
                .uri("/catalog/{sku}", sku)
                .retrieve()
                .body(CatalogPrice.class);

            if (price == null) {
                throw new CatalogUnavailableException(
                    "Catalog returned an empty body"
                );
            }
            return price;
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 404) {
                throw new ProductUnavailableException(sku);
            }
            throw new CatalogUnavailableException(
                "Catalog request failed", ex
            );
        }
    }
}

final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message) {
        super(message);
    }

    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Adapter ánh xạ 404 thành exception domain `ProductUnavailableException`; status khác trong nhóm `RestClientResponseException` thành `CatalogUnavailableException`. Lỗi kết nối không có HTTP response có thể phát sinh loại exception khác; nếu cần mapping thống nhất, bổ sung xử lý theo hợp đồng ứng dụng.

Để tránh network thật, test tạo `RestClient` thật nhưng trỏ base URL tới WireMock.

## 13. WireMock test: request thật, response được điều khiển

Ví dụ dùng WireMock 3 và JUnit Jupiter. Dự án cần thêm test dependency WireMock tương thích với build/version; package Java phổ biến vẫn dùng `com.github.tomakehurst.wiremock`.

~~~java
package example.orders;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class CatalogHttpAdapterTest {
    private WireMockServer server;
    private CatalogHttpAdapter adapter;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(wireMockConfig().dynamicPort());
        server.start();

        RestClient client = RestClient.builder()
            .baseUrl(server.baseUrl())
            .build();

        adapter = new CatalogHttpAdapter(client);
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.stop();
        }
    }

    @Test
    void sendsGetRequestAndMapsJsonResponse() {
        server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "sku": "SKU-BOOK",
                      "unitPriceCents": 1250
                    }
                    """)));

        CatalogPrice actual = adapter.findPrice("SKU-BOOK");

        assertEquals(
            new CatalogPrice("SKU-BOOK", 1_250L),
            actual
        );

        server.verify(1,
            getRequestedFor(urlPathEqualTo("/catalog/SKU-BOOK"))
        );
    }

    @Test
    void mapsHttp404ToProductUnavailable() {
        server.stubFor(get(urlPathEqualTo("/catalog/MISSING"))
            .willReturn(aResponse().withStatus(404)));

        assertThrows(
            ProductUnavailableException.class,
            () -> adapter.findPrice("MISSING")
        );
    }

    @Test
    void mapsHttp503ToCatalogUnavailable() {
        server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
            .willReturn(aResponse().withStatus(503)));

        assertThrows(
            CatalogUnavailableException.class,
            () -> adapter.findPrice("SKU-BOOK")
        );
    }
}
~~~

Đây là **adapter test**, không phải Mockito unit test thuần:

- `CatalogHttpAdapter` là object thật.
- `RestClient` là HTTP client thật.
- WireMock là HTTP server giả lập.
- Test xác minh request đã tới endpoint và response JSON được deserialize thành record.
- Test 404/503 kiểm tra mapping lỗi ở adapter.

Mỗi test class dùng server field và lifecycle PER_METHOD mặc định nên server được tạo/đóng riêng cho từng test. Nếu đổi sang PER_CLASS hoặc bật parallel, cần đánh giá lifecycle server và port; tránh chia sẻ server state/stub giữa test nếu không quản lý rõ.

### Header và query parameter

Nếu client phải gửi token hoặc query, WireMock có thể kiểm tra:

~~~java
server.verify(getRequestedFor(urlPathEqualTo("/catalog/SKU-BOOK"))
    .withHeader("X-Client-Version", equalTo("test"))
    .withQueryParam("region", equalTo("VN")));
~~~

Để kiểm tra body JSON, dùng matcher JSON tương ứng của WireMock. Nên xác minh field thuộc hợp đồng HTTP, không bắt thứ tự whitespace hoặc format không có ý nghĩa trong JSON.

## 14. Giả lập lỗi, timeout và response bất thường

WireMock có thể trả lỗi xác định:

~~~java
server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Retry-After", "2")
        .withBody("temporarily unavailable")));
~~~

Có thể mô phỏng độ trễ:

~~~java
server.stubFor(get(urlPathEqualTo("/catalog/SKU-BOOK"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(500)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"sku":"SKU-BOOK","unitPriceCents":1250}
            """)));
~~~

Dùng delay vừa đủ để test timeout/retry theo cấu hình HTTP client. Tránh thời gian quá dài hoặc delay ngẫu nhiên; test nên có timeout tổng và cleanup server.

Các kịch bản hữu ích:

- 404: ánh xạ thành không tìm thấy.
- 429: rate limit, nếu client có quy tắc retry/backoff.
- 500/503: downstream lỗi.
- Connection reset hoặc response malformed: kiểm tra lỗi transport/deserialize.
- Slow response: kiểm tra timeout.
- Header thiếu hoặc content type sai: kiểm tra hợp đồng protocol.

**Một stub 503 không chứng minh retry hoạt động.** Nếu client có retry policy, test phải xác minh số request và quy tắc retry theo cơ chế thời gian được kiểm soát. Nếu retry policy phức tạp, cân nhắc test riêng cho policy.

## 15. Kết hợp MockMvc với WireMock trong integration test rộng hơn

Có thể viết integration test Spring MVC dùng:

- MockMvc gửi request vào controller.
- Service và HTTP adapter thật trong application context.
- WireMock giả lập catalog bên ngoài.

~~~mermaid
flowchart LR
    T["JUnit"] --> MVC["MockMvc"]
    MVC --> C["OrderController thật"]
    C --> S["PlaceOrderService thật"]
    S --> A["CatalogHttpAdapter thật"]
    A --> R["RestClient thật"]
    R --> W["WireMock server"]
    W --> R
    R --> A
    A --> S
    S --> C
    C --> T
~~~

Loại test này kiểm tra nhiều lớp cùng lúc và chậm hơn. Chỉ nên dùng khi cần chứng minh tích hợp MVC → service → HTTP adapter. Không cần lặp lại mọi trường hợp lỗi ở mỗi tầng; unit test và adapter test riêng vẫn có vai trò.

Trong Spring Boot, có thể dùng `@SpringBootTest` + `@AutoConfigureMockMvc` và override property base URL để trỏ tới WireMock. Cần bảo đảm WireMock khởi động **trước khi** Spring context tạo bean `RestClient`/adapter. Có thể quản lý server theo lifecycle test class và đăng ký URL qua `@DynamicPropertySource`; khi server dùng chung trong class, cần dọn stub/request history giữa các method.

Nếu không cần full context, MVC slice test ở mục 8 và adapter test ở mục 13 thường dễ chẩn đoán hơn.
## 16. @WebMvcTest không phải test toàn bộ application

Một nhầm lẫn phổ biến là thấy `@WebMvcTest` xanh rồi kết luận service, database và HTTP downstream đều đúng.

`@WebMvcTest(OrderController.class)` chủ đích nạp lát cắt MVC; service dependency thường được thay bằng mock. Vì thế test có thể chứng minh:

- JSON request được bind.
- Validation chạy.
- Controller gọi service với command đúng.
- Response status/body đúng.

Nhưng nó **không chứng minh**:

- `PlaceOrderService` tính tiền đúng.
- `CatalogHttpAdapter` gọi đúng URL.
- Catalog downstream trả response đúng.
- Database commit thành công.
- Email/broker nhận sự kiện.

Mỗi điều thuộc một ranh giới khác và cần test phù hợp. Đây là lý do test suite cần nhiều lớp, không phải một test MVC khổng lồ.

## 17. Testcontainers khác WireMock thế nào?

WireMock **giả lập dịch vụ HTTP**. Testcontainers thường chạy **dependency thật** trong container, ví dụ PostgreSQL, Redis hoặc Kafka.

| Công cụ | Đối tượng kiểm thử | Hành vi |
| --- | --- | --- |
| Mockito | Java collaborator | Thay bằng mock trong JVM |
| MockMvc | Spring MVC stack | Dispatch request trong process |
| WireMock | HTTP downstream contract | Server giả trả response có thể điều khiển |
| MockWebServer | HTTP client request/response | Server giả, tiện với một số HTTP client |
| Testcontainers | Database, broker hoặc service thực | Chạy dependency thật trong container |
| `@SpringBootTest(RANDOM_PORT)` | Ứng dụng qua HTTP thật | Khởi động embedded server và dùng client gọi port |

Nếu muốn kiểm tra SQL, transaction, constraint, migration hoặc locking, WireMock không thay thế database; hãy dùng database thật hoặc Testcontainers. Nếu muốn kiểm tra JSON request của client và cách adapter xử lý 503, không cần khởi động catalog production; WireMock phù hợp hơn.

## 18. Quy trình chọn test theo ranh giới

Trước khi viết test, xác định câu hỏi:

1. **Logic service có đúng không?** Dùng service thật, Mockito mock các port.
2. **HTTP endpoint Spring có đúng không?** Dùng MockMvc, thường với `@WebMvcTest`.
3. **HTTP client gọi downstream đúng không?** Dùng adapter thật và WireMock/MockWebServer.
4. **Spring wiring nhiều lớp có đúng không?** Dùng `@SpringBootTest`; chọn MockMvc hoặc random port theo ranh giới.
5. **Database/broker thực có đúng không?** Integration test với Testcontainers hoặc môi trường phù hợp.

| Mục tiêu | Lớp thật | Test double/công cụ |
| --- | --- | --- |
| Tính tổng đơn hàng | `PlaceOrderService` | Mockito mock `CatalogPort`, `OrderIdGenerator` |
| Kiểm tra POST /orders trả 201 | `OrderController`, MVC infrastructure | MockMvc + mock service |
| Validation trả 400 | Controller + validation | MockMvc; verify service không bị gọi |
| Serialize/deserialize JSON downstream | `CatalogHttpAdapter`, `RestClient` | WireMock response/request |
| Mapping 404/503 của adapter | Adapter thật | WireMock stub status |
| Wiring controller → service → adapter | Spring context và bean được chọn | `@SpringBootTest`, WireMock nếu có HTTP |
| SQL/transaction thật | Repository/DB adapter | Database thật/Testcontainers |
| TCP server của ứng dụng | Embedded server | `RANDOM_PORT` + HTTP client |

## 19. Các anti-pattern khi trộn Mockito, MockMvc và WireMock

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Mock `OrderController` rồi dùng MockMvc để test controller | Không chạy logic controller thật | Để controller thật, mock service dependency |
| Dùng `@WebMvcTest` nhưng kỳ vọng service thật được test | MVC slice có thể thay service bằng mock | Unit test service riêng |
| Mock `CatalogHttpAdapter` trong adapter test | Không gửi HTTP request thật | Dùng adapter và RestClient thật, trỏ tới WireMock |
| Dùng WireMock để kiểm tra phép nhân số tiền | Test đi qua HTTP không cần thiết | Unit test service bằng Mockito |
| Mockito verify fluent method chain của RestClient | Bám chi tiết API, không chứng minh HTTP request | Adapter test với WireMock |
| Dùng WireMock rồi kết luận downstream logic thật đúng | WireMock chỉ trả response đã định | Contract/integration test với downstream khi cần |
| Dùng `@SpringBootTest` cho mọi test nhỏ | Chậm, khó chẩn đoán | Unit test và MVC slice theo mục tiêu |
| Dùng `@WebMvcTest` rồi kết luận DB commit | DB có thể không được nạp hoặc bị mock | Integration test persistence |
| Tắt filter chỉ để làm test xanh | Có thể bỏ qua security behavior | Chỉ tắt khi test chủ đích bỏ filter; có test riêng cho security |
| Dùng chung WireMock server/stub không cleanup | Test thấy request/stub từ kịch bản khác | Server per-test hoặc reset rõ ràng |
| Matcher quá rộng trong Mockito | Bỏ lọt sai tham số nghiệp vụ | Verify giá trị/DTO cần thiết |
| Verify mọi method nội bộ của adapter | Test khóa implementation | Kiểm tra HTTP request thực và kết quả mapping |

## 20. Chẩn đoán lỗi thường gặp

### MockMvc trả 404

- Kiểm tra request path và HTTP method.
- Kiểm tra controller có được đưa vào slice `@WebMvcTest` không.
- Nếu dùng `standaloneSetup`, kiểm tra controller đã được đăng ký.
- Kiểm tra context path hoặc servlet mapping nếu ứng dụng có cấu hình.

### MockMvc trả 400 trước khi service được gọi

- Kiểm tra JSON field, kiểu dữ liệu và Bean Validation.
- Kiểm tra dependency validation đã có.
- Xem response body để phân biệt deserialize lỗi với constraint validation.
- `verifyNoInteractions(service)` có thể xác nhận controller dừng trước application service.

### @MockitoBean không được nhận diện

- Kiểm tra Spring Framework có version 6.2+ không.
- Với Spring Boot cũ, dùng `@MockBean` tương thích.
- Kiểm tra import đúng package; annotation cùng tên ở thư viện khác có thể không thay bean trong test context.

### WireMock không nhận request

- Kiểm tra adapter base URL có trỏ tới `server.baseUrl()` không.
- Kiểm tra server đã `start()` trước khi gọi adapter.
- Kiểm tra path, method, encoding và query.
- Đảm bảo không vô tình dùng URL production từ application property.

### WireMock trả 404 ngoài dự kiến

- Stub path có đúng không?
- URL có prefix/base path hoặc encoding khác không?
- Request dùng GET hay POST?
- Có test khác reset stub trên server dùng chung không?

### Test pass nhưng không chứng minh điều cần thiết

- Mockito unit test chỉ chứng minh tương tác với mock.
- MVC slice chỉ chứng minh phần MVC được nạp.
- WireMock chỉ chứng minh HTTP exchange với server giả.
- Testcontainers chứng minh tích hợp với dependency container được khởi chạy.
- Chọn đúng test layer và không suy rộng kết luận vượt ranh giới đã chạy.

## 21. Bài tập thực hành

**Bài A — chọn công cụ:** Với các mục tiêu "tính tổng đơn hàng", "POST /orders trả 201", "HTTP client gửi đúng query parameter", "repository chạy SQL migration", hãy chọn Mockito, MockMvc, WireMock hay Testcontainers và giải thích.

**Bài B — unit test service:** Dùng Mockito mock `CatalogPort` và `OrderIdGenerator`; giữ `CatalogPrice`, `PlaceOrderCommand`, `OrderResult` là record thật. Assert tổng tiền và verify SKU.

**Bài C — MVC slice:** Viết `@WebMvcTest(OrderController.class)`, inject `MockMvc`, thay `PlaceOrderService` bằng `@MockitoBean`. Gửi JSON hợp lệ, assert 201 và response JSON. Tại sao test không chứng minh phép tính service?

**Bài D — validation:** Gửi quantity bằng 0. Assert 400 và `verifyNoInteractions(service)`. Dependency nào cần có để Bean Validation hoạt động?

**Bài E — phiên bản Spring:** Một dự án Spring Boot cũ chưa có `@MockitoBean`. Chọn annotation nào và cần kiểm tra version/package gì trước khi copy ví dụ?

**Bài F — adapter test:** Dùng WireMock server dynamic port và `RestClient` thật. Stub JSON giá sản phẩm, gọi `CatalogHttpAdapter.findPrice`, assert record. Điều gì làm test này khác Mockito mock `CatalogPort`?

**Bài G — lỗi downstream:** Stub 404 và 503. Xác định exception adapter phải trả theo mapping. Vì sao WireMock không chứng minh service catalog thật xử lý SKU đúng?

**Bài H — timeout:** Dùng WireMock delay để kích hoạt timeout client. Đề xuất cách giới hạn thời gian test và tránh test kéo dài/flaky.

**Bài I — full context:** Dùng `@SpringBootTest` + `@AutoConfigureMockMvc`. Nếu `CatalogPort` vẫn là mock, test có thể kết luận điều gì về catalog HTTP adapter? Vì sao không?

**Bài J — kiểm tra security:** Một test tắt filter để tránh 401. Khi nào điều đó hợp lý, và cần test nào để bảo vệ security chain thật?

**Bài K — test quá lớn:** Một test khởi động full Spring, mock controller, mock repository, stub HTTP server và assert 30 tương tác. Hãy chia thành unit service, MVC slice, adapter test và integration test.

**Bài L — contract:** Downstream thay JSON field `unitPriceCents` thành `price`. WireMock adapter test có thể phát hiện điều gì? Khi nào cần contract test phối hợp với provider?

### Gợi ý đáp án

| Bài | Điểm chính |
| --- | --- |
| A | Service logic: Mockito; HTTP controller: MockMvc; HTTP client: WireMock; DB migration: Testcontainers |
| B | Service thật, port mock, record và số học thật |
| C | MVC chạy thật nhưng service được mock; chỉ kiểm tra HTTP mapping |
| D | `spring-boot-starter-validation`; validation trước khi gọi service |
| E | `@MockBean` trong Spring Boot cũ; kiểm tra version/import, `@MockitoBean` cần Spring Framework 6.2+ |
| F | Request HTTP thật tới WireMock, response JSON deserialize qua RestClient |
| G | 404 → ProductUnavailable; 503 → CatalogUnavailable theo adapter; WireMock không chạy provider |
| H | Client timeout hữu hạn, await có giới hạn và cleanup server |
| I | Không kiểm tra adapter thật nếu port bị thay bằng mock |
| J | Chỉ tắt filter khi mục tiêu không kiểm tra security; cần test riêng filter/authorization |
| K | Tách theo ranh giới và mục tiêu, giảm fixture thừa |
| L | Adapter test phát hiện response mapping không còn khớp; contract test/provider verification kiểm tra thỏa thuận hai bên |

## 22. Checklist trước khi chọn công cụ

- [ ] Tôi đã viết ra **câu hỏi kiểm thử cụ thể** trước khi chọn công cụ.
- [ ] Logic service được test bằng service thật và mock đúng các port cần cô lập.
- [ ] Tôi không mock chính lớp đang muốn kiểm thử.
- [ ] MVC test giữ controller thật và chỉ mock service dependency khi phù hợp.
- [ ] Tôi hiểu `@WebMvcTest` là test slice, không phải full application.
- [ ] Tôi biết MockMvc dispatch trong process và không mở TCP server thật.
- [ ] Tôi kiểm tra validation, status, response body và exception mapping theo HTTP contract.
- [ ] Tôi dùng `@MockitoBean` hoặc `@MockBean` đúng version Spring.
- [ ] Adapter HTTP test giữ client/adapter thật và trỏ base URL tới WireMock/MockWebServer.
- [ ] WireMock test xác minh method, path, header/body và response mapping cần thiết.
- [ ] Tôi không kết luận downstream production logic đúng chỉ từ response giả.
- [ ] Tôi dùng Testcontainers hoặc dependency thật khi cần kiểm tra SQL, transaction, broker.
- [ ] Server giả lập, port và resource được khởi động/dừng đúng lifecycle.
- [ ] Test không chia sẻ stub/request history ngoài ý muốn.
- [ ] Không dùng `@SpringBootTest` cho mọi logic nhỏ nếu unit/slice test đã đủ.
- [ ] Không tắt security/filter chỉ để test pass mà thiếu test bảo vệ cấu hình thật.
- [ ] Mỗi test kiểm tra đúng ranh giới, không lặp lại toàn bộ pipeline ở mọi tầng.
- [ ] Matcher và assertion đủ chặt để bắt sai lệch nghiệp vụ nhưng không khóa implementation.

### Tài liệu tham khảo

- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework — @MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [WireMock — Documentation](https://wiremock.org/docs/)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Mockito — API và verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)

---

**Ghi nhớ:** **Mockito kiểm tra hành vi của service qua collaborator; MockMvc kiểm tra HTTP contract của Spring MVC; WireMock kiểm tra HTTP exchange với dependency bên ngoài.** Hãy để mỗi test tập trung vào đúng ranh giới. Một MVC slice không thay thế unit test service, một mock port không kiểm tra HTTP serialization, và một WireMock server không chứng minh logic downstream thật. Khi cần kiểm tra wiring rộng hơn, database hoặc server thật, hãy bổ sung integration test phù hợp.
