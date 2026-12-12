# Đưa provider state vào cấu hình kiểm thử Spring

Trong một ứng dụng Java/Spring, **Pact provider state** không chỉ là một tên xuất hiện trong file hợp đồng. Để xác minh tương tác, Pact phải kết nối tên đó với **mã chuẩn bị môi trường kiểm thử**: tạo bản ghi trong database test, đặt trạng thái nghiệp vụ, điều khiển các dịch vụ phụ thuộc hoặc cấp dữ liệu động cho request. Spring Test cung cấp ApplicationContext, dependency injection, profile và các công cụ fixture để thực hiện công việc ấy có kiểm soát.

Bài học thuộc phần **Pact với Spring** của module thực hành kiểm thử hợp đồng bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là **đưa provider state vào cấu hình kiểm thử Spring Boot** sao cho Pact JUnit 5 nhận đúng callback, callback sử dụng được Spring bean thực, dữ liệu sẵn sàng trước HTTP verification và mỗi tương tác có trạng thái độc lập. Những ví dụ dùng `order-service` làm provider và `checkout-app` làm consumer; tên lớp, trường dữ liệu và URL là ví dụ cần điều chỉnh theo ứng dụng thực tế.

## 1. Kết nối hai cơ chế: Pact interaction và Spring Test context

Giả sử consumer cần đọc đơn hàng:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

Provider cam kết trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-700",
  "status": "CREATED"
}
```

Nếu provider không có đơn `O-700` trong database test, một provider đúng nghiệp vụ sẽ trả `404`, khiến Pact verification thất bại không đúng nguyên nhân. Vì vậy consumer mô tả tiền điều kiện `given("order O-700 exists")`; phía provider phải có **state handler** đưa hệ thống vào tình trạng ấy trước khi Pact gửi request.

```mermaid
flowchart TD
    A[Consumer Pact: given + request + response]
    B[Pact JUnit 5 đọc interaction]
    C[Spring Test khởi động ApplicationContext]
    D[Pact gọi @State trong lớp test]
    E[State method gọi Spring fixture bean]
    F[Fixture chuẩn bị DB / downstream test]
    G[Pact gửi HTTP tới Spring Boot thật]
    H[Pact so response với hợp đồng]
    A --> B --> D --> E --> F --> G --> H
    C --> D
    C --> G
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Chức năng | Không nên dùng để |
|---|---|---|
| Pact `given(...)` | Đặt tên tiền điều kiện trong hợp đồng | Chạy SQL ở consumer test |
| Pact `@State` | Đánh dấu callback thiết lập tiền điều kiện lúc provider verification | Thay thế controller hoặc tự trả HTTP response |
| Spring `@SpringBootTest` | Tạo Spring context và có thể khởi động HTTP server thật | Tự sinh dữ liệu đúng cho mọi Pact interaction |
| Spring `@TestConfiguration` / `@Import` | Đăng ký fixture và dependency dành cho test | Vô tình đưa bean test vào production |
| Spring `@Autowired` | Inject repository, service hoặc fixture vào test | Đảm bảo transaction setup đã commit chỉ bằng việc inject |
| Pact `HttpTestTarget` | Chỉ nơi verifier gửi request HTTP thật | Giả lập provider dưới test |
| JUnit `@TestTemplate` | Cho Pact tạo lượt xác minh theo interaction | Chuẩn bị trạng thái nghiệp vụ thay cho `@State` |

**Nguyên tắc:** Pact quyết định *khi nào và state nào phải được chuẩn bị*; Spring cung cấp *các bean và cấu hình để chuẩn bị nó*; ứng dụng provider thật quyết định *response được trả như thế nào*.

## 2. Quy trình provider verification trong một Spring Boot test

Một bộ kiểm thử điển hình có các bước:

1. JUnit tạo lớp test và Spring Test nạp `ApplicationContext` (ví dụ với profile `contract`).
2. Spring khởi động `order-service` trên cổng test, tạo repository và các bean fixture đã đăng ký.
3. Pact tải hợp đồng từ thư mục local hoặc Pact Broker, chọn những interaction có provider name phù hợp.
4. Với mỗi interaction, Pact gọi method `@State` có tên khớp `given(...)` (nếu state được khai báo).
5. Method sử dụng Spring bean để reset/seed dữ liệu hoặc cấu hình phụ thuộc test.
6. Pact gửi request tới HTTP target của `order-service` và so sánh status, header, body với matching rules.
7. CI ghi lại PASS/FAIL; nếu dùng Pact Broker và cấu hình publish, kết quả có thể được công bố theo provider version.

**Cần phân biệt hai thời điểm:** consumer contract test sử dụng Pact mock server **không chạy** state handler Spring của provider. Handler `@State` chỉ có ý nghĩa khi **provider verification** thực thi trên provider thật. Việc một tên state xuất hiện trong Pact file không tự tạo bảng, khách hàng hay đơn hàng.

## 3. Cấu hình thư viện cho Spring Test và Pact JUnit 5

Ví dụ phụ thuộc Maven cho một dự án Spring Boot có quản lý phiên bản phù hợp:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`pact.version` là property cần gán cho **một phiên bản Pact JVM tương thích** với JDK, Spring và JUnit Platform/Jupiter của dự án. Không chèn tùy ý các phiên bản JUnit riêng lẻ làm lệch dependency management do Spring Boot cung cấp. Dự án có thể cần thêm thư viện database test, Testcontainers hoặc WireMock tùy môi trường.

Với Gradle Kotlin DSL, phần tương đương có thể là:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

`PACT_VERSION` là placeholder, không phải phiên bản có thể tải trực tiếp. Maven Surefire/Failsafe hoặc Gradle test task phải thực sự khám phá JUnit 5 `@TestTemplate`. Nếu JUnit chạy **0 tests**, không được kết luận provider đã xác minh hợp đồng. Nếu dùng nhánh Pact JVM có hỗ trợ Spring integration riêng, hãy kiểm tra tài liệu của đúng phiên bản khi chọn extension/target; ví dụ bên dưới sử dụng **HTTP provider verification** trên Spring Boot server thật.

## 4. Từ `given(...)` trong consumer đến `@State` của provider

Consumer có thể khai báo tương tác bằng Pact Java DSL:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact existingOrderContract(PactDslWithProvider pact) {
    return pact
        .given("order O-700 exists")
        .uponReceiving("get an existing order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Consumer test phải gọi **HTTP client thật của checkout-app** vào Pact mock server; chỉ định nghĩa method `@Pact` mà không chạy client thì chưa có bằng chứng về request production. Sau khi consumer test chạy thành công, tệp Pact chứa tên state `order O-700 exists` và được cung cấp cho provider (local hoặc Broker).

Phía provider cần một method với annotation **trùng chính xác tên state**:

```java
@State("order O-700 exists")
void orderExists() {
    orderStateFixture.prepareExistingOrder("O-700", "CREATED");
}
```

Pact gọi method này **trước khi gửi request của interaction tương ứng**. `orderStateFixture` ở đây là Spring bean phụ trách chuẩn bị dữ liệu, không phải API được Pact tạo sẵn.

| Thành phần ở consumer | Thành phần ở provider | Điều bắt buộc tương ứng |
|---|---|---|
| `provider = "order-service"` | `@Provider("order-service")` | Cùng tên provider |
| `given("order O-700 exists")` | `@State("order O-700 exists")` | Cùng tên state |
| `GET /orders/O-700` | Request do Pact gửi vào Spring HTTP server | Path/method phải được provider xử lý |
| `200` và JSON đơn hàng | Kết quả từ controller/service thật | Khớp matcher/giá trị đã cam kết |

Nếu đổi tên state ở consumer mà quên cập nhật handler, verifier có thể báo không tìm thấy callback. Đừng “chữa” bằng cách xóa `given` khi dữ liệu vẫn cần chuẩn bị.

## 5. Mẫu lớp provider test tích hợp Spring Boot và Pact

Ví dụ dưới đây dùng `@SpringBootTest` để khởi động ứng dụng thật trên cổng ngẫu nhiên, `@Import` để đưa fixture test vào context, `@Autowired` để lấy fixture và `@State` để gắn từng tiền điều kiện.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    classes = OrderServiceApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("contract")
@Import(OrderContractTestConfiguration.class)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture states;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        states.prepareExistingOrder("O-700", "CREATED");
    }

    @State("order O-404 does not exist")
    void missingOrder() {
        states.prepareMissingOrder("O-404");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **khung kiểm thử**: `OrderServiceApplication` là lớp khởi động Spring Boot; `OrderContractTestConfiguration` và `OrderStateFixture` là các lớp fixture do dự án định nghĩa. Cần có repository/database test, cấu hình Pact source, dependency JUnit/Pact phù hợp và ứng dụng HTTP có các endpoint tương ứng. Đoạn mã không khẳng định có thể biên dịch nguyên xi khi thiếu các lớp miền nghiệp vụ đó.

### Vai trò từng annotation

| Annotation hoặc method | Ý nghĩa trong cấu hình Spring/Pact |
|---|---|
| `@SpringBootTest(... RANDOM_PORT)` | Khởi động ApplicationContext và HTTP server Spring trên cổng được cấp cho test |
| `@ActiveProfiles("contract")` | Nạp cấu hình môi trường contract thay vì dùng cấu hình production |
| `@Import(OrderContractTestConfiguration.class)` | Đưa bean fixture chuyên dụng vào ApplicationContext test |
| `@Autowired OrderStateFixture` | Inject Spring bean để `@State` có thể thao tác repository/phụ thuộc |
| `@Provider("order-service")` | Chọn provider có tên tương ứng trong Pact |
| `@PactFolder(...)` | Nạp Pact file từ thư mục cục bộ; có thể dùng nguồn Broker thay thế |
| `@LocalServerPort` | Lấy cổng Spring server được cấp động |
| `@BeforeEach` + `HttpTestTarget` | Trỏ verifier vào ứng dụng đang chạy |
| `@State` | Chuẩn bị tiền điều kiện của từng interaction |
| `@TestTemplate` + `PactVerificationInvocationContextProvider` | Cấp các lần xác minh cho JUnit và gọi `verifyInteraction()` |

`@SpringBootTest` không tự gọi `@State`; việc tìm tên state và chạy handler do Pact provider verifier đảm nhận. Ngược lại, `@State` không tạo Spring bean hoặc kết nối database nếu không có cấu hình Spring Test thích hợp.

**Lưu ý về cách tìm callback:** ví dụ đặt các method `@State` **ngay trong lớp verification test** rồi ủy quyền vào Spring bean. Đây là cách dễ kiểm soát phạm vi method mà Pact JUnit 5 có thể nhìn thấy. Không mặc nhiên cho rằng đặt `@State` trên mọi `@Component` bất kỳ sẽ được Pact tự quét và gọi; nếu muốn dùng state handler trong bean ngoài test class, phải cấu hình đúng cơ chế nhận handler của phiên bản Pact JVM/Spring integration đang dùng.

## 6. Đăng ký fixture bean bằng `@TestConfiguration`

Spring `@TestConfiguration` phù hợp để cung cấp các bean **chỉ phục vụ test**, ví dụ lớp tạo khách hàng và đơn hàng. Có thể khai báo:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class OrderContractTestConfiguration {

    @Bean
    OrderStateFixture orderStateFixture(
            OrderRepository orders,
            CustomerRepository customers) {
        return new OrderStateFixture(orders, customers);
    }
}
```

Vì lớp test `@Import(OrderContractTestConfiguration.class)`, Spring tạo `OrderStateFixture` từ repository thật của **database test** và inject nó vào `OrderProviderPactTest`. Không cần đưa fixture vào package component scan production hoặc bật profile contract ở môi trường đang phục vụ khách hàng.

Một implementation fixture có thể có cấu trúc:

```java
import org.springframework.transaction.annotation.Transactional;

class OrderStateFixture {
    private final OrderRepository orders;
    private final CustomerRepository customers;

    OrderStateFixture(OrderRepository orders,
                      CustomerRepository customers) {
        this.orders = orders;
        this.customers = customers;
    }

    @Transactional
    public void prepareExistingOrder(String id, String status) {
        // Chỉ xóa dữ liệu thuộc phạm vi test cô lập này.
        orders.deleteAll();
        customers.saveAndFlush(
            Customer.fixture("C-101"));
        orders.saveAndFlush(
            Order.fixture(id, "C-101", status));
    }

    @Transactional
    public void prepareMissingOrder(String id) {
        // Chủ động đảm bảo ID này không tồn tại.
        orders.deleteByIdIfPresent(id);
    }
}
```

`Customer.fixture(...)`, `Order.fixture(...)` và `deleteByIdIfPresent(...)` là **helper giả định do dự án tự định nghĩa**, không phải API chuẩn của JPA hay Spring Data. Nếu repository của bạn không có các method này, hiện thực bằng cách tạo entity đúng mapping và kiểm tra tồn tại trước khi xóa.

### Vì sao đặt `@Transactional` trên fixture bean thay vì chỉ trên test?

Khi Pact dùng `HttpTestTarget` với `RANDOM_PORT`, HTTP request của verifier được xử lý ở **luồng/transaction của server**, khác với luồng chuẩn bị test. Đặt `@Transactional` trên phương thức JUnit test rồi chờ Spring rollback mọi thay đổi do HTTP request gây ra là một giả định dễ sai.

Ví dụ trên gọi **phương thức public của một Spring bean được inject**, cho phép Spring transaction proxy bao quanh công việc seed/cleanup. Sau khi method kết thúc thành công, transaction setup có thể **commit trước khi Pact gửi HTTP**, để server thấy dữ liệu. Điều này còn phụ thuộc transaction manager và datasource thực tế; không dùng cùng database được chia sẻ với các test chạy song song mà tùy tiện gọi `deleteAll()`.

**Một quy tắc quan trọng:** nếu gọi `this.prepareExistingOrder(...)` từ một method khác **trong cùng bean**, Spring proxy transaction thông thường không can thiệp vào self-invocation. Khi có yêu cầu transaction rõ ràng, gọi phương thức fixture qua bean đã được Spring inject, hoặc dùng một cơ chế transaction tường minh khác.

## 7. Trạng thái tồn tại, không tồn tại và trạng thái dữ liệu khác nhau

Không phải chỉ cần insert dữ liệu cho happy path. Trong contract testing, từng tình huống cần precondition riêng:

| Interaction | `given` | Việc state handler cần đảm bảo |
|---|---|---|
| Đọc đơn thành công | `order O-700 exists` | Đơn tồn tại, trạng thái `CREATED` |
| Đọc đơn thất bại | `order O-404 does not exist` | Đơn này **không tồn tại**, kể cả sau test trước |
| Tạo đơn đủ hàng | `customer C-101 exists and SKU-01 has stock` | Khách hàng hợp lệ, tồn kho ít nhất số lượng đặt |
| Tạo đơn hết hàng | `customer C-101 exists and SKU-01 has no stock` | Khách hàng hợp lệ, tồn kho `0` |
| Hủy đơn không được phép | `order O-701 is already shipped` | Đơn tồn tại với trạng thái cấm hủy |

Ví dụ state chuẩn bị lỗi `404`:

```java
@State("order O-404 does not exist")
void missingOrder() {
    states.prepareMissingOrder("O-404");
}
```

Không nên chỉ “không insert `O-404`” rồi giả định nó sẽ vắng mặt: database test có thể chứa bản ghi từ lần chạy trước. State lỗi cũng là **tiền điều kiện chủ động** phải được bảo đảm. Nếu provider trả `200` vì dữ liệu rò rỉ, đó có thể là lỗi fixture chứ không phải mismatch thực của API.

Để tránh xung đột, không để test `GET /orders/O-700` phụ thuộc vào test `POST /orders` phải chạy trước để tạo đơn. Pact không hứa một thứ tự tương tác phục vụ mục đích tạo dữ liệu. Mỗi `@State` cần đủ điều kiện để chuẩn bị trạng thái riêng, có thể lặp lại và phù hợp chạy song song nếu hạ tầng cho phép.

## 8. Provider state có tham số và ID động trong Spring

Khi nhiều interaction chia sẻ một dạng tiền điều kiện, Pact có thể mang **provider state parameters** theo những phiên bản specification/JVM hỗ trợ. Ví dụ về ý nghĩa của dữ liệu state:

```json
{
  "name": "an order with specified status exists",
  "params": {
    "orderId": "O-700",
    "status": "CREATED"
  }
}
```

Đây là đoạn JSON minh họa **provider-state metadata**, không phải Pact file hoàn chỉnh để publish. Callback phía provider có thể nhận Map:

```java
@State("an order with specified status exists")
void orderWithStatus(Map<String, Object> params) {
    String id = (String) params.get("orderId");
    String status = (String) params.get("status");
    states.prepareExistingOrder(id, status);
}
```

Khi triển khai, kiểm tra API khai báo tham số ở consumer và chữ ký callback mà **phiên bản Pact JVM** hỗ trợ. Không chèn giá trị của user request chưa kiểm chứng vào database fixture: state parameters là dữ liệu test có kiểm soát, cần validate nếu có thể đến từ nguồn không đáng tin.

Nếu database **tự sinh ID**, state handler có thể trả về Map cho **Provider State generator**:

```java
@State("an order exists with generated ID")
Map<String, Object> generatedOrder() {
    String id = states.createOrderAndReturnGeneratedId("CREATED");
    return Map.of("orderId", id);
}
```

Khi Pact DSL/specification hỗ trợ, generator có thể dùng biểu thức `${orderId}` để thay ID ở request path hoặc vị trí kỳ vọng response. Trong consumer mock test vẫn dùng một example như `O-EXAMPLE`; khi provider verification chạy, key `orderId` trong Map cung cấp giá trị thực.

**Phân biệt:** state parameters là **đầu vào** của callback; Map được callback trả về là **dữ liệu đầu ra** cho generator; matching rules quyết định giá trị response nào là hợp lệ. Generator không thay cho fixture database, và chèn chuỗi `${orderId}` vào path thường không tự động tạo generator metadata.

## 9. Đưa phụ thuộc ngoài vào Spring test context

Không phải tiền điều kiện nào cũng nằm trong repository. Ví dụ `order-service` gọi `inventory-service` để kiểm tra tồn kho trước khi nhận đơn. Muốn xác minh response `409 OUT_OF_STOCK` thì `@State` có thể cần cấu hình inventory stub trả tồn kho `0`, trong khi **order-service vẫn phải chạy thật**.

```text
Pact verifier
   |
   | POST /orders
   v
Spring order-service thật
   |                 |
   | DB test         | GET /inventory/SKU-01
   v                 v
Order repository     WireMock inventory stub
                     trả availableQuantity = 0
   |
   v
order-service tự trả 409 OUT_OF_STOCK
```

Với WireMock làm server downstream, có thể đưa base URL của nó vào Spring context qua `@DynamicPropertySource`:

```java
private static final WireMockServer INVENTORY =
    new WireMockServer(wireMockConfig().dynamicPort());

static {
    INVENTORY.start();
}

@DynamicPropertySource
static void inventoryProperties(DynamicPropertyRegistry registry) {
    registry.add("inventory.base-url", INVENTORY::baseUrl);
}
```

Tên property `inventory.base-url` trong ví dụ **phải khớp** với cấu hình HTTP client inventory thực của `order-service`. `WireMockServer`, `wireMockConfig` và `DynamicPropertyRegistry` cần import và dependency tương ứng. Đây là một đoạn cấu hình minh họa; dự án phải quản lý lifecycle server và stop nó khi phù hợp. Nếu nhiều test class dùng Spring context cache, đừng dừng một stub chung rồi để context tái sử dụng URL cũ. Với chạy song song, tránh một WireMock instance toàn cục bị reset bởi nhiều test.

State callback có thể điều khiển stub:

```java
@State("customer C-101 exists and SKU-01 has no stock")
void outOfStock() {
    states.prepareActiveCustomer("C-101");

    INVENTORY.resetAll();
    INVENTORY.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(okJson("""
                {"sku":"SKU-01","availableQuantity":0}
                """)));
}
```

`states.prepareActiveCustomer` là helper ví dụ; `get`, `urlEqualTo` và `okJson` là DSL của WireMock với import static thích hợp. Kết quả mong đợi trong Pact là `order-service` tự chuyển số lượng tồn 0 thành `409` và JSON lỗi mà consumer đã thỏa thuận. **Không mock `POST /orders` để trả sẵn `409`**: như vậy bỏ qua chính provider implementation cần xác minh.

Nếu dùng `@MockBean`/`@MockitoBean` (tùy đời Spring Boot/Spring Framework), chỉ nên thay **dependency nằm sau ranh giới đang kiểm thử**, không mock chính controller/service tạo HTTP response cần verify. Nếu consumer yêu cầu bảo đảm một HTTP client gửi đúng request xuống inventory, bài kiểm thử hợp đồng ở ranh giới inventory có thể cần test riêng; `order-service` provider verification với checkout không tự bao phủ mọi chi tiết downstream.

## 10. Cấu hình profile và bảo vệ môi trường Spring

`@ActiveProfiles("contract")` giúp chọn các property và bean phù hợp với provider verification, nhưng **profile chỉ có hiệu lực nếu ứng dụng thực sự định nghĩa cấu hình cho profile đó**. Ví dụ nội dung YAML cấu hình test về mặt ý tưởng:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:contracttest
    username: sa
    password: ""

inventory:
  base-url: http://localhost:9999
```

Đây chỉ là **ví dụ giải thích cấu hình**, không phải tệp được tạo trong nhiệm vụ này và không phải URL phải hard-code trong mọi dự án. Khi dùng WireMock cổng động, `@DynamicPropertySource` cần cung cấp giá trị `inventory.base-url` thực tế để không trỏ nhầm vào cổng `9999`. Với database test, có thể dùng H2 hoặc Testcontainers tùy độ tương đồng cần thiết với production; nếu hành vi SQL/JPA quan trọng, dùng engine gần production thường giúp phát hiện sai biệt tốt hơn.

Các nguyên tắc phòng ngừa:

- Không trỏ provider verification đến database production hay tài khoản có dữ liệu thật.
- Không đưa secret, access token và credential Broker vào repository hoặc Pact file; dùng secret của CI và cấu hình phiên bản thư viện hỗ trợ.
- Không bật profile `contract` trong deployment production.
- Không đặt fixture bean dưới component scan production nếu chỉ dùng ở test; `@TestConfiguration` và `@Import` giúp giới hạn phạm vi.
- Với Spring Security, cần bảo đảm request verifier mang thông tin xác thực **theo đúng hợp đồng**. Không tắt toàn bộ security chỉ để biến một request đáng lẽ trả `401` thành `200`.
- Với clock, cache, message broker hoặc job nền, dùng phụ thuộc được kiểm soát nếu chúng làm response thay đổi theo thời gian hay môi trường.

## 11. Transaction, cleanup, context cache và chạy song song

Đây là phần dễ khiến provider state đúng khi chạy một mình nhưng thất bại trong CI:

| Tình huống | Vì sao xảy ra? | Cách xử lý |
|---|---|---|
| `@State` insert order nhưng HTTP GET trả `404` | Setup chưa commit hoặc server dùng datasource khác | Kiểm tra datasource của app và ranh giới transaction; commit fixture trước HTTP |
| Test chạy riêng qua, cả suite lại thất bại | Interaction dùng chung dữ liệu hoặc thứ tự chạy | Mỗi `@State` reset/seed đủ điều kiện |
| Test đồng thời làm mất order của nhau | `deleteAll()` hoặc WireMock `resetAll()` trên tài nguyên dùng chung | Dùng schema/container/stub riêng hoặc serialize suite |
| Context Spring được tái sử dụng với stub đã dừng | Context cache giữ URL từ `@DynamicPropertySource` cũ | Quản lý lifecycle tài nguyên tương ứng vòng đời context |
| `@Transactional` ở lớp test không rollback side effect | HTTP server chạy ở transaction khác | Cleanup tường minh hoặc cô lập database, đừng mặc định rollback |
| Fixture method có `@Transactional` nhưng không có transaction thực | Self-invocation, bean không đi qua Spring proxy hoặc sai transaction manager | Gọi public method qua injected Spring bean; xác nhận cấu hình transaction |
| `@DirtiesContext` khắp nơi làm test chậm | Context bị dựng lại sau mỗi interaction | Chỉ dùng khi test thật sự thay đổi cấu hình context không thể reset bằng fixture |

**Cách tổ chức khả thi:** test class giữ callback `@State` gọn, gọi bean fixture có API nghiệp vụ như `prepareExistingOrder`, `prepareMissingOrder` và `prepareOutOfStock`. Bean fixture chịu trách nhiệm transaction/cleanup, còn cấu hình test xử lý datasource, HTTP target và stub endpoint. Phân tách này giúp người viết Pact hiểu tên state mà không cần biết chi tiết database.

Không dùng một interaction Pact khác để chuẩn bị dữ liệu; giả định thứ tự POST rồi GET sẽ khiến verification mất tính độc lập. Không đưa toàn bộ setup vào `@BeforeEach` nếu mỗi interaction cần trạng thái khác nhau: `@BeforeEach` phù hợp đặt HTTP target và thông số chung, còn `@State` chịu trách nhiệm tiền điều kiện riêng.

## 12. Nếu nguồn Pact là Broker thì cấu hình Spring state có đổi không?

Không. Khác biệt nằm ở **nguồn hợp đồng**, không nằm ở cách Spring tạo dữ liệu. Ví dụ, thay:

```java
@PactFolder("src/test/resources/pacts")
```

bằng cấu hình nguồn:

```java
@PactBroker(url = "https://broker.example.invalid")
```

trong một suite/profile phù hợp, với URL, credentials và consumer version selectors thực tế theo **phiên bản Pact JVM**. Địa chỉ `example.invalid` chỉ minh họa và không truy cập được. Các method `@State`, `@Autowired` fixture, `@SpringBootTest`, `@LocalServerPort` và `HttpTestTarget` vẫn giữ vai trò cũ. Tránh đồng thời thêm nhiều loader khác nhau vào một suite khi chưa xác định rõ phạm vi Pact cần đọc.

Trong CI, consumer test tạo và publish Pact với **consumer version**; provider verification chọn đúng Pact, chạy các state và HTTP interactions, rồi publish kết quả với **provider version**. Khi Pact Broker được cấu hình đầy đủ, cơ chế như `can-i-deploy` có thể kiểm tra khả năng triển khai của các phiên bản dự kiến chạy cùng nhau.

Nếu Broker chọn **0 Pact** hoặc JUnit thực thi **0 interaction**, một build không báo lỗi nghiêm trọng vẫn không tạo bằng chứng khả năng tương thích. Cần kiểm tra số tương tác đã chạy và các selector được chọn, thay vì chỉ nhìn trạng thái tiến trình CI.

### Liên hệ Spring Cloud Contract

Spring Cloud Contract thường quản lý contract DSL để sinh provider tests và stub. Khi generated tests chạy trong Spring, vẫn có nhu cầu chuẩn bị dữ liệu qua test configuration, base class, fixture bean hoặc các hook của công cụ đó. Nhưng không được suy ra rằng **Spring Cloud Contract tự sử dụng annotation Pact `@State`**. Hai bộ công cụ có cách nạp contract và tích hợp test khác nhau; điểm chung là **provider thật phải được xác minh trong đúng trạng thái**, và stub/contract phải phản ánh hành vi consumer cần.

## 13. Quy trình chẩn đoán khi provider state không hoạt động

Giả sử Pact verification kỳ vọng `200` nhưng nhận `404`. Thay vì sửa matcher ngay, kiểm tra theo thứ tự:

1. **Pact có được nạp không?** `@Provider` khớp tên, source local/Broker đã chọn đúng hợp đồng và JUnit có thực thi interaction hay không?
2. **State handler có được tìm thấy không?** So khớp chính xác `given(...)` với `@State(...)`, kiểm tra method có nằm trên lớp mà Pact JUnit thực sự nhận diện.
3. **Spring context đã inject fixture chưa?** Nếu `states` là `null`, xem `@Import`, `@TestConfiguration` và package/module test.
4. **Fixture đã tạo đúng dữ liệu chưa?** Xem ID, trạng thái, quan hệ customer/order và datasource thực tế; setup có commit trước HTTP không?
5. **Pact gọi đúng HTTP server chưa?** Kiểm tra `@LocalServerPort` và `HttpTestTarget` để tránh trỏ sang instance khác.
6. **Có phụ thuộc ngoài nào làm lệch hành vi không?** Inventory stub không khớp path, cache cũ hoặc security chặn request có thể khiến response đổi.
7. **Sau khi xác nhận tiền điều kiện đúng**, mới phân tích mismatch thật về status, headers, JSON hoặc matching rules.

Bảng triệu chứng:

| Triệu chứng | Nơi kiểm tra trước |
|---|---|
| “No state change handler found” hoặc tương đương | Tên `given`/`@State`, nơi đặt callback, Pact extension |
| `NoSuchBeanDefinitionException` khi inject fixture | `@TestConfiguration` và `@Import` |
| `LazyInitializationException` hoặc dữ liệu chưa thấy | Transaction boundary, JPA và HTTP server datasource |
| `404` khi đã insert | ID sai, transaction chưa commit, target hoặc database khác |
| `403`/`401` không mong đợi | Spring Security, token/header và profile test |
| `409` không mong đợi | Trạng thái tồn kho/stub phụ thuộc chưa phù hợp |
| JUnit không có interactions | Pact loader, provider name, JUnit Platform và source selectors |
| Test chạy riêng qua, chạy cùng nhau lỗi | Fixture bị dùng chung, Spring context cache, parallel execution |

## 14. Checklist trước khi coi cấu hình state đã sẵn sàng

- [ ] Consumer định nghĩa `given(...)` diễn đạt tiền điều kiện cần thiết cho tương tác.
- [ ] Provider test dùng `@SpringBootTest` với đúng ứng dụng và **Spring HTTP server thật**.
- [ ] `@Provider` trùng tên provider trong Pact; Pact source local/Broker được chọn rõ ràng.
- [ ] `@State` có tên khớp `given`, được đặt ở vị trí Pact JUnit tìm thấy.
- [ ] Fixture là bean Spring được inject thành công qua `@TestConfiguration`/`@Import` hoặc cơ chế phù hợp.
- [ ] Fixture setup đúng dữ liệu, transaction commit và server có thể đọc trạng thái trước khi nhận request.
- [ ] `@BeforeEach` chỉ setup HTTP target chung; state dữ liệu riêng thuộc `@State`.
- [ ] Profile, datasource và dependency stub chỉ phục vụ test, không gọi hệ thống production.
- [ ] State “không tồn tại” chủ động bảo đảm không có bản ghi; state ID động trả Map đúng khi có generator.
- [ ] Không mock chính controller/service tạo response provider; nếu cần thì stub **phụ thuộc downstream**.
- [ ] Test có thể chạy lại, không phụ thuộc thứ tự và không phá dữ liệu test song song.
- [ ] JUnit thực thi đúng các Pact interactions và so status/header/body thật.
- [ ] CI ghi nhận đúng provider version và xác minh đúng consumer versions cần bảo vệ.

**Ghi nhớ:** đưa provider state vào Spring Test không có nghĩa chỉ thêm `@State` lên một method. Cần nối **tên state của Pact** với **bean fixture được Spring quản lý**, đảm bảo dữ liệu và phụ thuộc sẵn sàng trước request, rồi dùng `HttpTestTarget` để Pact xác minh **ứng dụng Spring thực**. Khi tổ chức đúng, các state trở nên dễ tái sử dụng, dễ chẩn đoán, độc lập với thứ tự test và đủ tin cậy để phát hiện thay đổi phá vỡ hợp đồng trong CI/CD.
