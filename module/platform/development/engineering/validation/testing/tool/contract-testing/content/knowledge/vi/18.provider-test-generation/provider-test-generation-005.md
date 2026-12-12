# Cấu hình MockMvc và REST Assured trong lớp cơ sở

Trong **Spring Cloud Contract (SCC)**, việc viết một contract HTTP bằng Groovy hoặc YAML mới giải quyết được câu hỏi *provider phải đáp ứng những tương tác nào?*. Để kiểm tra mã Java/Spring thực sự đáp ứng hợp đồng, SCC cần sinh provider tests, khởi chạy test target và gửi request theo contract. Phần kết nối giữa **generated tests** và **Spring application** thường được đặt trong một **lớp cơ sở** (*base test class*).

Hai lựa chọn hay gặp là **MockMvc kết hợp REST Assured MockMvc** và **REST Assured qua HTTP thật**. Chúng không giống nhau. MockMvc mô phỏng quá trình xử lý request của Spring MVC trong ứng dụng mà không cần mở một cổng mạng; REST Assured HTTP gửi request tới web server đang lắng nghe trên cổng thật. Cấu hình sai giữa `testMode` của Spring Cloud Contract, lớp cơ sở và web stack sẽ khiến generated test không compile, trả 404/403 hoặc chạy trên một target khác với target bạn muốn xác minh.

Bài này thuộc chương **Sinh kiểm thử provider** trong lộ trình thực hành kiểm thử hợp đồng Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**, từ xác minh tương tác đến sinh stub và tích hợp CI/CD. Trọng tâm là Spring Cloud Contract generated provider tests; cuối bài cũng phân biệt cơ chế này với Pact provider verification để tránh ghép nhầm hai bộ API.

Sau bài học, bạn có thể chọn đúng test boundary, cấu hình Maven/Gradle phù hợp, viết `BaseContractTest` cho MockMvc và REST Assured, chuẩn bị fixture, xác định nguyên nhân một lỗi generated test và bảo đảm CI thực sự chạy contract tests.

## 1. Lớp cơ sở là mảnh ghép giữa contract và implementation

Một hợp đồng mẫu:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read an existing paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Contract này chưa biết controller nào đang chạy, port bao nhiêu, database nào cần có `ORD-42` hoặc client nào được sử dụng để gửi GET. Khi plugin SCC generate provider tests, chúng phải kế thừa lớp cơ sở để nhận **test context và cấu hình HTTP target**.

~~~mermaid
flowchart TD
  C["Contract Groovy/YAML"] --> G["SCC Maven/Gradle plugin"]
  G --> T["Generated provider test"]
  B["BaseContractTest"] --> T
  B --> S["Spring test context + fixture"]
  T --> M{"testMode"}
  M -->|"MOCKMVC"| A["REST Assured MockMvc<br/>Spring MVC, không mở socket"]
  M -->|"EXPLICIT / HTTP"| H["REST Assured HTTP<br/>localhost + random port"]
  A --> I["Provider controller / service / serializer"]
  H --> I
  I --> R["Response status + headers + body"]
  R --> V["Assertions từ contract"]
~~~

**Lớp cơ sở là mã test của provider**, không phải class được consumer viết. Provider quyết định cách khởi tạo ứng dụng và dữ liệu, nhưng không được thay đổi kỳ vọng của consumer chỉ để generated test xanh.

### 1.1. Các thành phần không được nhầm

| Thành phần | Vai trò |
|---|---|
| Contract DSL | Định nghĩa request/response, status, headers, body, matcher |
| SCC Maven/Gradle plugin | Convert contract và sinh provider tests/stubs |
| Verifier test dependency | Cung cấp thư viện hỗ trợ generated tests |
| `baseClassForTests` | Chỉ định lớp cơ sở mà generated tests sẽ kế thừa |
| `testFramework` | Chọn JUnit/TestNG theo khả năng của phiên bản plugin |
| `testMode` | Xác định kiểu client/target mà generated tests sử dụng |
| MockMvc | Chạy Spring MVC request trong test infrastructure |
| REST Assured MockMvc | DSL REST Assured kết nối với MockMvc thay vì HTTP socket |
| REST Assured HTTP | DSL REST Assured gửi request tới web server thật |
| Stub Runner | Phía consumer dùng stub artifact; không phải provider test target |

## 2. Chọn test boundary trước khi cấu hình

Câu hỏi đầu tiên không phải “thêm annotation nào?”, mà là **bài test cần đi qua những thành phần nào?**

| Tiêu chí | MockMvc + REST Assured MockMvc | REST Assured HTTP + Spring Boot server |
|---|---|---|
| Network socket | Thông thường không mở cổng HTTP | Có, qua localhost:port |
| DispatcherServlet / Spring MVC | Có | Có nếu app dùng Spring MVC |
| HTTP server/connector | Không kiểm tra connector thật | Có kiểm tra ở mức server được khởi chạy |
| Servlet filters / Spring Security | Có thể tham gia nếu test setup nạp đầy đủ | Tham gia theo cấu hình ứng dụng thật |
| Serializer / HTTP message converter | Có thể được kiểm tra | Được kiểm tra theo luồng HTTP server |
| Thời gian khởi động | Thường nhanh hơn | Có thể cao hơn |
| Port collision | Không cần port | Cần cổng động hoặc quản lý port |
| Phù hợp | Provider HTTP Spring MVC, contract chạy ở MVC boundary | Khi muốn test request đi qua HTTP transport thật |
| Không tương đương | Không chứng minh socket/TLS/proxy/network | Không tự chứng minh gateway/TLS production |

Lựa chọn mặc định hợp lý cho provider Spring MVC là **MockMvc**, khi contract tập trung vào URL, method, headers và response JSON của MVC stack. Chọn HTTP thật nếu behavior phụ thuộc web server/connector, HTTP filter chain, encoding hoặc thành phần mà in-memory MVC test không thể mô phỏng đầy đủ.

**Spring WebFlux không phải Spring MVC**: với reactive controller, cân nhắc `WEBTESTCLIENT` theo khả năng SCC version thay vì ép MockMvc vào app WebFlux thuần.

## 3. Nền tảng Maven: dependency và plugin

Một POM provider thường cần starter test, verifier test runtime và Spring Cloud Contract plugin. Ví dụ khung:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <contractsDirectory>
                    ${project.basedir}/src/test/resources/contracts
                </contractsDirectory>
                <baseClassForTests>
                    com.acme.orders.contract.BaseContractTest
                </baseClassForTests>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`spring-cloud-contract.version` là **property do dự án khai báo và pin theo Spring Cloud release train tương thích với Spring Boot**; không phải một version có thể tùy tiện chọn. BOM có thể quản lý dependencies, nhưng Maven plugin version nên được chỉ định rõ hoặc quản lý trong `pluginManagement`.

### 3.1. REST Assured nào nằm trên test classpath?

REST Assured có nhiều module:

| Module | Tác dụng |
|---|---|
| `io.rest-assured:rest-assured` | Gửi HTTP request tới server và assert response |
| `io.rest-assured:spring-mock-mvc` | Cung cấp `RestAssuredMockMvc` để gọi Spring MockMvc |
| `spring-cloud-starter-contract-verifier` | Hỗ trợ generated contract verification; transitive dependencies tùy release |

Nếu generated tests import `io.restassured.module.mockmvc.RestAssuredMockMvc` nhưng compile lỗi “package does not exist”, hãy kiểm tra **dependency tree và phiên bản SCC/REST Assured**. Có thể cần thêm `spring-mock-mvc` vào test scope theo hướng dẫn release đang dùng. Đừng thêm cả hai module một cách mù quáng hoặc cố đổi import trong generated source.

### 3.2. JUnit 5 phải khớp generated test framework

Khi plugin sinh JUnit 5 tests, base class dùng `org.junit.jupiter.api.BeforeEach` / `AfterEach`. Maven Surefire phải hỗ trợ JUnit Platform. Một base class vẫn dùng `org.junit.Before` của JUnit 4 có thể compile nhưng **setup không được gọi** cho JUnit Jupiter tests.

Đừng chỉ thay `<testFramework>JUNIT5</testFramework>` trong POM mà giữ nguyên runner/annotation đời cũ.

## 4. Cấu trúc source và generated tests

~~~text
order-service/
├── pom.xml
└── src/
    ├── main/java/com/acme/orders/
    │   ├── OrderServiceApplication.java
    │   ├── api/OrderController.java
    │   └── service/OrderService.java
    └── test/
        ├── java/com/acme/orders/contract/
        │   ├── BaseContractTest.java
        │   └── OrderFixture.java
        └── resources/
            └── contracts/
                └── orders/
                    ├── get-paid-order.groovy
                    └── get-missing-order.groovy
~~~

Plugin sẽ đưa generated test source vào vùng output của Maven/Gradle, chẳng hạn một thư mục **generated-test-sources** dưới `target`; vị trí và tên file thực tế tùy phiên bản/cấu hình.

**Không sửa generated test trực tiếp.** Nếu target hoặc matcher sai, sửa contract, base class hoặc test configuration, rồi generate lại. Mã sinh là output tái tạo được.

Lớp cơ sở cần:

1. Nằm trong **test source** để test compiler tìm được.
2. Có package/full class name trùng `baseClassForTests`.
3. Khởi động đúng provider implementation.
4. Thiết lập đúng client/target cho generated tests.
5. Chuẩn bị provider state/fixture khi contract cần dữ liệu.
6. Không gọi production hay staging không kiểm soát.

## 5. Phương án A: MockMvc + REST Assured MockMvc

Đây là mô hình thường gặp khi provider dùng Spring MVC. Một lớp cơ sở JUnit 5:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureContractClient() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }

    @AfterEach
    void resetContractClient() {
        RestAssuredMockMvc.reset();
    }
}
~~~

Ví dụ dùng API REST Assured MockMvc có trong các phiên bản hỗ trợ; kiểm tra signature theo dependency được pin. Các điểm đáng chú ý:

- `@SpringBootTest(webEnvironment = MOCK)` tạo Spring application context phục vụ MVC test mà không cần HTTP socket.
- `@AutoConfigureMockMvc` cấu hình bean `MockMvc`.
- `RestAssuredMockMvc.mockMvc(mockMvc)` cung cấp target để generated tests có thể dùng DSL REST Assured MockMvc.
- `@BeforeEach` được JUnit Jupiter gọi trước từng generated test kế thừa base class.
- `reset()` giúp dọn cấu hình tĩnh sau test; vẫn phải thận trọng khi các suites chạy song song.

### 5.1. Vì sao đây không phải REST Assured HTTP?

Generated tests ở `MOCKMVC` có thể dùng `RestAssuredMockMvc` thay vì `RestAssured` thường. Đường đi là:

~~~text
Generated test
  -> REST Assured MockMvc DSL
  -> MockMvc
  -> DispatcherServlet / filters / controller
  -> service / mapper / response
  -> contract assertions
~~~

Nó **không gửi TCP request tới localhost:8080**. Nếu bạn set `RestAssured.port=8080` trong base class này mà generated tests dùng `RestAssuredMockMvc`, cấu hình port không giúp target hoạt động.

### 5.2. Dùng MockMvc bean hay tự tạo?

Ưu tiên inject `MockMvc` từ Spring Test khi cần Spring context và filter chain cấu hình nhất quán. Điều đó cho phép request đi qua controller, advice, conversion và các filter đã đăng ký cho test.

Không giả định tất cả filter tự động được test trong mọi setup: cách cấu hình `@AutoConfigureMockMvc`, `addFilters`, Security và custom filter cần được kiểm tra. Đừng tắt filter chỉ để contract test xanh nếu consumer thực sự phụ thuộc behavior xác thực/ủy quyền.

## 6. Phương án B: webAppContextSetup

Một lựa chọn khác của REST Assured MockMvc là liên kết trực tiếp với `WebApplicationContext`:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class BaseContractTest {

    @Autowired
    private WebApplicationContext webContext;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(webContext);
    }
}
~~~

Phương án này để REST Assured MockMvc tạo/cấu hình liên kết từ web application context. Khi so sánh với inject sẵn `MockMvc`, cần chú ý:

- Có nạp đủ Spring MVC mappings và controller advice không?
- Có nạp Spring Security filter chain cần thiết không?
- Application context có được tạo với profile test đúng không?
- Custom MockMvc config/interceptors đã được áp dụng chưa?
- Generated tests có đi qua cùng target như REST Assured MockMvc đang dùng không?

Hai cách **có thể phục vụ cùng mục tiêu nhưng không phải mọi cấu hình đều tương đương**. Chọn một cách, xác nhận behavior và giữ nhất quán trong suite.

## 7. Phương án C: standaloneSetup cho controller test nhỏ

REST Assured MockMvc hỗ trợ dạng standalone test target:

~~~java
public abstract class BaseContractTest {

    @BeforeEach
    void setup() {
        OrderController controller = new OrderController(
            new FakeOrderService()
        );

        RestAssuredMockMvc.standaloneSetup(controller);
    }
}
~~~

Ví dụ giả định constructor và fake service do dự án tự định nghĩa. Khi dùng standalone setup, không nhất thiết khởi động toàn bộ Spring Boot context; test có thể nhanh hơn.

**Đổi lại, ranh giới kiểm tra hẹp hơn.** Một standalone controller setup thiếu các phần Spring context thực tế có thể bỏ sót:

- `@ControllerAdvice` dùng để chuyển exception thành error body.
- Spring Security và HTTP filters.
- Message converters/ObjectMapper tùy chỉnh.
- Interceptors, validation và formatting.
- Bean configuration/feature flag.
- Controller dependencies được wire bằng Spring.

Dùng standalone khi mục tiêu là một HTTP controller contract nhỏ và bạn **chủ động cung cấp** các thành phần cần thiết. Nếu generated test pass với fake service nhưng provider thật trả body khác vì production mapper hoặc advice, test không còn bảo vệ đúng boundary. Với integration contract testing, nhiều nhóm chọn Spring context + MockMvc để giảm khoảng cách ấy.

## 8. Phương án D: REST Assured qua HTTP server thật

Khi cần HTTP transport thật, có thể dùng Spring Boot với random port và REST Assured HTTP. Ví dụ cấu trúc:

~~~java
package com.acme.orders.contract;

import io.restassured.RestAssured;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class BaseContractTest {

    @LocalServerPort
    private int port;

    @BeforeEach
    void configureHttpTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }

    @AfterEach
    void resetHttpTarget() {
        RestAssured.reset();
    }
}
~~~

Lưu ý `LocalServerPort` ở ví dụ là package dành cho các dòng Spring Boot hiện đại; phiên bản Boot cũ có thể dùng package khác. Nếu generated tests sử dụng REST Assured HTTP, các cấu hình tĩnh trên điều khiển host/port mặc định; cần xác nhận **test mode/DSL được generated code thực sự dùng**.

Với Spring Cloud Contract, mô hình HTTP thực thường gắn với lựa chọn `EXPLICIT` theo những release hỗ trợ. Tuy nhiên, **không suy ra chỉ từ tên mode**: sau khi generate, xem imports và cách generated tests gọi request, rồi đối chiếu tài liệu plugin version đang dùng.

### 8.1. Không chạy cả hai target trên cùng một lớp cơ sở

Nếu base class vừa cấu hình `RestAssuredMockMvc.mockMvc(mockMvc)`, vừa đặt `RestAssured.port` nhưng generated tests chỉ dùng một API, phần còn lại có thể gây nhầm lẫn. Rõ ràng hơn là tạo base class riêng:

~~~text
MvcContractBase        -> MOCKMVC
HttpContractBase       -> EXPLICIT / REST Assured HTTP
ReactiveContractBase   -> WEBTESTCLIENT
~~~

Cấu hình `baseClassForTests` hoặc cơ chế base-class mapping phải trỏ đúng class tương ứng với contract/test mode. Không đặt nhiều dạng test target vào một base class lớn chỉ vì chúng đều liên quan HTTP.

### 8.2. Cổng động và CI song song

`RANDOM_PORT` tránh hai job cùng bind 8080. Nếu gọi server thật, phải bảo đảm URI/port trong generated code không bị hard-code. Nếu có API gateway hoặc proxy test, cấu hình target rõ ràng và dùng hostname test, không gọi staging/production.

REST Assured dùng một số cấu hình tĩnh có thể gây xung đột khi suite chạy song song trong cùng JVM. Cân nhắc request specification riêng, runner isolation hoặc tắt parallelism cho suites dùng static config, tùy khả năng generated code ở release hiện tại.

## 9. Cấu hình testMode và baseClassForTests phải khớp

Ví dụ trong Maven plugin:

~~~xml
<configuration>
    <contractsDirectory>
        ${project.basedir}/src/test/resources/contracts
    </contractsDirectory>
    <baseClassForTests>
        com.acme.orders.contract.BaseContractTest
    </baseClassForTests>
    <testFramework>JUNIT5</testFramework>
    <testMode>MOCKMVC</testMode>
</configuration>
~~~

Kiểm tra cấu hình theo một chuỗi:

| Cấu hình | Câu hỏi |
|---|---|
| `contractsDirectory` | Plugin đọc đúng contract source chưa? |
| `baseClassForTests` | Full class name, package và test source có đúng? |
| `testFramework` | Generated tests dùng JUnit Jupiter hay một engine khác? |
| `testMode` | Generated code gọi RestAssuredMockMvc, RestAssured hay WebTestClient? |
| Test dependencies | Các module được generated code import có trên test classpath không? |
| Spring profile | App dùng đúng security, serializer, DB, feature flags test? |
| Test target | Controller/application có thật và là đúng provider implementation? |

### 9.1. Nhìn generated source để xác nhận

Generated code có thể trông **tương tự**:

~~~java
public class GetPaidOrderTest extends BaseContractTest {

    @Test
    void validate_get_paid_order() {
        RestAssuredMockMvc
            .given()
                .header("Accept", "application/json")
            .when()
                .get("/v1/orders/ORD-42")
            .then()
                .statusCode(200);
    }
}
~~~

Đây chỉ là ví dụ minh họa ý tưởng, **không phải output chính xác của mọi phiên bản SCC**. Generated code thật có thể chứa assertions body/headers khác, imports khác và DSL khác. Khi chẩn đoán, **hãy đọc file do plugin của chính dự án sinh ra** thay vì cố áp đặt một mẫu từ tài liệu cũ.

Nếu code import `RestAssuredMockMvc`, nó cần MockMvc target; nếu import `RestAssured`, nó cần một HTTP server/port. Nếu test dùng WebTestClient, cả hai cấu hình trên đều không phải target đúng.

## 10. Base class cần chuẩn bị dữ liệu nghiệp vụ

MockMvc hay HTTP thật chỉ giải quyết chuyện **gửi request bằng cách nào**. Contract có thể yêu cầu `GET /v1/orders/ORD-42` trả `PAID`; base class/test fixture phải bảo đảm ứng dụng có dữ liệu tương ứng.

Ví dụ fixture:

~~~java
@Component
class OrderContractFixture {

    private final OrderRepository repository;

    OrderContractFixture(OrderRepository repository) {
        this.repository = repository;
    }

    void ensurePaidOrder() {
        repository.deleteById("ORD-42");

        repository.save(
            new OrderEntity(
                "ORD-42", "PAID", 125000L
            )
        );
    }
}
~~~

Ví dụ tập trung vào ý tưởng; entity/constructor là mã của dự án. **Chỉ sử dụng delete/replace theo ID trong database cô lập của test**, không trong staging hoặc production.

Trong base class:

~~~java
@Autowired
OrderContractFixture fixture;

@BeforeEach
void setupContractData() {
    fixture.ensurePaidOrder();
}
~~~

Khi dùng cả `@BeforeEach` setup target và setup fixture, cần đảm bảo cả hai hoàn thành trước request. Có thể gộp vào một method để thứ tự rõ ràng. Nếu fixture tạo dữ liệu bằng transaction chưa commit nhưng HTTP request chạy trong thread khác, request có thể **không nhìn thấy** dữ liệu.

### 10.1. Fixture phải tái tạo được

- Không lấy dữ liệu khách hàng thật.
- Không dựa vào order đã có trong database dùng chung.
- Không phụ thuộc test trước đã chạy.
- Dữ liệu được reset/seed theo từng interaction hoặc suite.
- Với CI song song, dùng database/schema/container hoặc namespace riêng.
- Nếu database có migration, dùng version schema phù hợp.
- Với message broker, tránh gửi event thật ra Kafka production.

## 11. Cách xử lý nhiều trạng thái provider trong SCC

Spring Cloud Contract HTTP DSL cho phép mô tả điều kiện trước khi gọi provider, nhưng **không nên giả định annotation provider state của Pact có thể dùng trực tiếp cho SCC**.

Ví dụ hai tình huống:

~~~text
GET /v1/orders/ORD-42 -> 200 PAID
GET /v1/orders/ORD-404 -> 404 ORDER_NOT_FOUND
~~~

Có thể tổ chức fixtures:

~~~java
void setupPaidOrder() {
    repository.save(paidOrder("ORD-42"));
}

void setupMissingOrder() {
    repository.deleteById("ORD-404");
}
~~~

Trong SCC, cách generated test gọi các setup method phụ thuộc contract DSL (ví dụ cơ chế `given`/`triggeredBy`/executed methods, tùy loại contract) và phiên bản plugin. Hãy đọc generated source để xác định tên method được gọi, không đoán rằng `@State("...")` của Pact sẽ tự được SCC phát hiện.

Một cách khác cho HTTP tests đơn giản là seed một fixture ổn định trong `@BeforeEach`, gồm cả order tồn tại và bảo đảm order không tồn tại. Khi test cases có side effects, tách setup từng interaction để tránh state leak.

## 12. REST Assured MockMvc thực sự kiểm tra những gì?

REST Assured MockMvc là **DSL assertion/request** đặt trên Spring MockMvc. Nó có thể kiểm tra:

- HTTP method và path.
- Query parameters và request headers.
- JSON/XML body được gửi.
- Controller route, validation và exception mapping.
- Response status, headers và body.
- Serialization của Spring MVC theo converters đang được cấu hình.

Tùy cách setup, nó **không nhất thiết** kiểm tra:

- TCP connection, TLS handshake hoặc load balancer.
- Embedded Tomcat/Jetty/Undertow connector.
- HTTP client timeout ở tầng socket.
- Gateway/proxy routing nằm ngoài app.
- Một số filter/interceptor nếu standalone setup không nạp chúng.
- Các điều kiện production-only như secret store và service mesh.

Không gọi MockMvc verification là “end-to-end test production”. Đây là **contract verification ở MVC boundary**, có giá trị vì nhanh và chạy được tự động trong CI, nhưng không thay thế integration/smoke tests cho phần nằm ngoài boundary.

## 13. Spring Security: vì sao generated test trả 401/403?

Giả sử request contract là:

~~~http
POST /v1/orders
Content-Type: application/json
Authorization: Bearer test-token

{"customerId":"CUS-TEST-91"}
~~~

Provider có Spring Security. Generated test nhận 401/403 dù endpoint hoạt động khi gọi thủ công. Các nguyên nhân có thể:

1. Test token không được test security setup chấp nhận.
2. Filter chain được nạp nhưng authentication giả chưa cấu hình.
3. CSRF protection chặn POST/PUT/PATCH/DELETE.
4. Request thiếu header mà consumer thật gửi.
5. `standaloneSetup` bỏ qua filter nên local xanh, CI Spring context lại đỏ.
6. Filter/authorization config khác giữa profile test và production.

### 13.1. Giữ đúng boundary security

Nếu consumer **thực sự cần gửi bearer token**, contract nên mô tả sự hiện diện/format phù hợp mà không chứa token production. Trong base class, dùng fake test issuer/token validator hoặc security config an toàn đủ giống behavior cần bảo vệ.

Nếu security không thuộc phạm vi interaction, có thể chủ động cô lập authentication layer; nhưng phải mô tả giới hạn, không im lặng tắt mọi filter và tuyên bố authentication contract đã được xác minh.

Đừng thêm `@WithMockUser` rồi mặc định mọi request HTTP được xác thực trong mọi setup. Cách security context tác động tới MockMvc cần phù hợp với Spring Security test integration và client path thực tế.

### 13.2. 403 không nhất thiết là lỗi contract

Trước khi đổi status expected từ 201 sang 403, kiểm tra xem **setup security bị thiếu** hay provider thật đang thay đổi behavior. Contract không nên bị sửa chỉ để phản ánh một test environment cấu hình sai.

## 14. ControllerAdvice và response lỗi

Contract không chỉ kiểm tra 200/201. Một endpoint có thể trả 404, 409, 422 hoặc Problem Details:

~~~groovy
Contract.make {
    request {
        method GET()
        url '/v1/orders/ORD-404'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType('application/problem+json')
        }
        body(
            status: 404,
            code: 'ORDER_NOT_FOUND'
        )
    }
}
~~~

Nếu app dùng `@RestControllerAdvice` hoặc Spring Framework `ProblemDetail`, MockMvc integration test nên đi qua **exception handling và serializer** đúng. Standalone setup không được cấu hình controller advice có thể trả response khác với production.

Các câu hỏi cần xem xét:

- Controller advice có được Spring test context nạp chưa?
- JSON ObjectMapper có cùng custom module/naming strategy không?
- Content-Type có là `application/problem+json` như contract không?
- Error field `code` nằm đúng đường dẫn không?
- Missing order fixture có thực sự không tồn tại không?

Một error contract đúng có thể fail vì test fixture sai, không phải vì API behavior sai. Đọc mismatch theo **status → header → body path → expected/actual type**.

## 15. @WebMvcTest hay @SpringBootTest?

Hai test slices có mục tiêu khác nhau.

### 15.1. @WebMvcTest

`@WebMvcTest(OrderController.class)` tạo slice tập trung vào Spring MVC. Nó nhanh hơn toàn application context, nhưng các service/repository dependencies thường cần mock/test bean.

Phù hợp khi:

- Controller contract đơn giản.
- Muốn xác minh routing/validation/serialization gần MVC layer.
- Business dependencies được test double có kiểm soát.
- Không cần chứng minh persistence hoặc service implementation trong cùng test.

Giới hạn:

- Có thể không chạy toàn bộ service, JPA hoặc configuration.
- Security, message converters và advice có thể cần cấu hình bổ sung.
- Nếu mock trả DTO mẫu bất kể request, generated test có thể không bảo vệ behavior provider thực.

### 15.2. @SpringBootTest

`@SpringBootTest(webEnvironment=MOCK)` với `@AutoConfigureMockMvc` tạo context rộng hơn. Có thể dùng repository/test database và xử lý nghiệp vụ thật, nhưng khởi động chậm hơn và cần cô lập dependencies.

Phù hợp khi mục tiêu là **provider implementation đáp ứng contract** qua các thành phần chính của ứng dụng.

**Không có lựa chọn luôn đúng.** Xác định contract cần bảo vệ controller/serialization hay cả application service/persistence. Đừng để suite chậm vì khởi chạy mọi thứ không cần, cũng đừng để suite pass vì đã mock chính behavior cần xác minh.

## 16. REST Assured: request body, Content-Type và JSON matcher

Một generated test có thể cần gửi request JSON từ contract:

~~~groovy
Contract.make {
    request {
        method POST()
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: 'CUS-TEST-91',
            quantity: 2
        )
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'CREATED'
        )
    }
}
~~~

Nếu provider trả:

~~~json
{"orderId": "ORD-42", "status": "CREATED"}
~~~

test sẽ kiểm tra status/headers/body theo generated assertions. Nếu provider trả `{"quantity":"2"}` thay vì JSON number ở response nào đó, matcher có thể phát hiện type mismatch; nhưng nếu contract chỉ dùng matcher string quá lỏng, test có thể bỏ lọt.

### 16.1. Type matchers và exact values

Với dữ liệu động, cân nhắc matcher:

- ID theo string/regex.
- Timestamp theo định dạng nếu consumer cần format.
- Number/int đúng kiểu nếu client tính toán.
- Error code exact nếu consumer rẽ nhánh.
- Array/object đúng shape, không biến thành string JSON hóa.

**Base class không quyết định matching rules.** Nó cung cấp target và fixture. Kỳ vọng matching thuộc contract DSL; không sửa base class để ép provider trả đúng một giá trị giả khi nghiệp vụ cần giá trị động.

## 17. @BeforeEach, @BeforeAll và lifecycle JUnit

Một lỗi tinh vi là đặt setup trong lifecycle hook không thực thi như mong đợi.

| Hook | Dùng cho | Rủi ro |
|---|---|---|
| `@BeforeAll` | Setup tài nguyên tốn kém dùng chung suite | Không tự reset mutable data giữa interactions |
| `@BeforeEach` | Target setup và fixture cho từng generated test | Phải idempotent, hoạt động với JUnit engine đã chọn |
| `@AfterEach` | Reset REST Assured state và cleanup scoped resources | Không nên xóa dữ liệu run khác |
| `@AfterAll` | Đóng test resources/cleanup suite | Có thể không chạy khi runner bị kill |
| Testcontainers lifecycle | Container DB/broker theo class/suite | Cần reset state khi chia sẻ container |

Trong JUnit 5, `@BeforeEach` ở superclass thường được thực thi cho generated subclasses. Nhưng nếu subclass override method hoặc test engine khác, behavior có thể thay đổi. Đọc test report và generated source để xác nhận.

### 17.1. Static REST Assured configuration và parallel tests

Các API như `RestAssured.port` và một số cài đặt `RestAssuredMockMvc` mang state tĩnh. Khi test class A đặt port X và class B đặt port Y trong cùng JVM chạy song song, chúng có thể ghi đè cấu hình lẫn nhau.

Ưu tiên isolation theo test JVM/process, config instance phù hợp hoặc vô hiệu hóa parallel execution cho suite dùng global configuration. `reset()` có ích cho cleanup nhưng không phải giải pháp race condition khi hai thread cùng chạy đồng thời.

## 18. Database, Testcontainers và random port

Provider tests cần dữ liệu kiểm soát, đặc biệt khi đi qua service/repository thật. Ví dụ khung Testcontainers:

~~~java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
abstract class BaseContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
~~~

Đây là cấu trúc minh họa và phải được tích hợp đúng vòng đời JUnit/Testcontainers thực tế; `@DynamicPropertySource` và cách container khởi động cần phù hợp với dependencies/version của dự án. Giữ fixture trong database container test, không sử dụng production credentials.

### 18.1. Transaction rollback không phải lúc nào cũng giống nhau

Với MockMvc, request có thể chạy trong hạ tầng test MVC mà không mở cổng thật, nhưng transaction boundary vẫn phụ thuộc cách test/context/service được triển khai. Với HTTP thật ở `RANDOM_PORT`, request thường chạy ở server thread khác; transaction do test thread mở **không bảo đảm** áp dụng cho request. Fixture chưa commit có thể không xuất hiện và side effects trong server thread có thể không bị rollback.

Hãy commit fixture rõ ràng, dùng database/schema riêng và cleanup đúng namespace. Không xem `@Transactional` trên test class là giải pháp isolation phổ quát cho cả MockMvc và HTTP.

## 19. MockMvc và REST Assured trong Gradle

Với Gradle, ý tưởng giống Maven: cấu hình plugin SCC, dependencies và base class/test mode đồng bộ. Một đoạn minh họa về các dependency:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-verifier"
    )
}

tasks.test {
    useJUnitPlatform()
}
~~~

Các dependency phải được version-manage theo Spring Boot/Spring Cloud release train và SCC Gradle plugin. Cách khai báo `contracts { ... }`, `testMode`, `baseClassForTests` thay đổi giữa phiên bản plugin Groovy/Kotlin DSL; hãy đối chiếu tài liệu release đang dùng trước khi copy block.

**Chọn một workflow build chính**, không để Maven và Gradle cùng generate các bài test khác nhau từ hai contract directory mà không có governance. Mục tiêu là một nguồn contract nhất quán.

## 20. Các lỗi thường gặp trong lớp cơ sở

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Generated tests không compile | Base class sai package hoặc dependency mismatch | `baseClassForTests`, imports, test classpath |
| `RestAssuredMockMvc` chưa được khởi tạo | Thiếu `@BeforeEach` hoặc setup sai JUnit version | Lifecycle và base class |
| Không tìm thấy MockMvc bean | Thiếu `@AutoConfigureMockMvc` hoặc context sai loại | MVC test configuration |
| Test gọi localhost:8080 | Generated code dùng REST Assured HTTP thay vì MockMvc | `testMode` và generated imports |
| HTTP connection refused | Server chưa mở hoặc port cấu hình sai | `RANDOM_PORT`, `@LocalServerPort` |
| Expected 200, actual 404 | Sai route, app context path hoặc fixture | MVC mappings, request path, test state |
| Expected 201, actual 401 | Thiếu authentication | Spring Security test configuration |
| Expected 201, actual 403 | CSRF hoặc authorization | Security filters, token/test auth |
| JSON mismatch | ObjectMapper/DTO/fixture khác contract | Body path, type, converter |
| Content-Type mismatch | Produces/converter/advice trả media type khác | Response headers |
| Một test pass, cả suite fail | Dữ liệu hoặc static REST Assured state bị chia sẻ | Fixture lifecycle, parallelism |
| Test pass nhưng controller thật lỗi | `standaloneSetup` dùng fake quá nhiều | Boundary cần test, Spring context |
| CI chạy 0 contract tests | Plugin goal không chạy hoặc runner không nhận tests | Build logs, test count, generated source |
| Stub đúng nhưng provider test đỏ | Stub chỉ là mẫu, provider thật không đáp ứng | Generated assertions và provider logs |
| Local pass, CI fail | Version, profile, database hoặc JDK khác | Toolchain, config snapshot, reports |

### 20.1. Đọc lỗi theo lớp

Đừng đổi toàn bộ contract ngay khi thấy “test failed”. Phân loại:

1. **Generation** — contract không được phát hiện hoặc converter lỗi.
2. **Compilation** — import/annotation/base class sai.
3. **Spring startup** — bean, profile, migration, security hoặc dependency.
4. **Target** — MockMvc chưa set, port sai hoặc server chưa sẵn sàng.
5. **State/fixture** — dữ liệu cần thiết chưa có.
6. **HTTP behavior** — route, auth, request validation.
7. **Matching** — status, headers, body, JSON type/path.
8. **Publication** — stub/test reports hoặc artifact chưa được publish đúng version.

Việc xác định lớp lỗi giúp tránh “sửa” matcher để che một lỗi cấu hình.

## 21. Minh họa luồng xử lý một lỗi 404 bất ngờ

Cho contract mong:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

Response mong đợi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

Nhưng generated test nhận 404.

Cách điều tra:

1. Mở generated test để xác nhận method và path thực sự gửi.
2. Xác định generated code đang dùng `RestAssuredMockMvc` hay `RestAssured`.
3. Nếu MockMvc, kiểm tra controller mapping và `MockMvc` được cấu hình.
4. Nếu HTTP, kiểm tra random port, base URI và context path.
5. Kiểm tra request có qua Security/filters không.
6. Xác nhận fixture `ORD-42` đã được tạo và được request thread nhìn thấy.
7. Đọc response body để phân biệt route 404 với business “order not found”.
8. Kiểm tra contract có đang mô tả đúng API consumer cần không.
9. Chạy lại generated test sau khi sửa target hoặc fixture.
10. Lưu report/log và xác minh không chỉ test đơn mà cả suite pass.

**404 do thiếu fixture và 404 do route không tồn tại là hai lỗi khác nhau.** Chỉ nhìn status sẽ không phân biệt được. Log provider state, mapping và response body giúp xác định nguyên nhân.

## 22. Cách phối hợp SCC generated tests với Pact

Spring Cloud Contract và Pact cùng bảo vệ tương tác nhưng **khác test engine**.

| Nội dung | Spring Cloud Contract | Pact JVM |
|---|---|---|
| Nguồn hợp đồng | Groovy/YAML DSL hoặc contract artifact | Pact consumer test sinh Pact JSON |
| Provider test | Plugin sinh test kế thừa base class | Pact verifier đọc Pact artifact |
| Cấu hình target | `testMode` + base class MockMvc/REST Assured | `PactVerificationContext` + `HttpTestTarget` hoặc target khác |
| Test fixture | Base class hoặc cơ chế contract DSL phù hợp | `@State` provider state handlers |
| Stub | SCC plugin sinh mappings, Stub Runner tải | Pact mock server trong consumer test |
| Kho hợp đồng | Maven repository/contract repo theo workflow | Pact Broker |
| Deployment gate | CI policy riêng | Pact Broker Matrix và `can-i-deploy` |

Một Pact provider test điển hình dùng:

~~~java
@BeforeEach
void setupPactTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
~~~

Đoạn trên chỉ minh họa API Pact; **không đặt vào SCC-generated-test base class rồi kỳ vọng SCC tự dùng PactVerificationContext**. Ngược lại, `RestAssuredMockMvc.mockMvc(mockMvc)` không tự cấu hình target của Pact verifier.

Nếu tổ chức chạy cả hai loại contract test, đặt test classes và evidence artifacts tách biệt, tránh nhập nhằng tên `ProviderPactTest` với `BaseContractTest` của SCC.

## 23. CI/CD: xác nhận test được sinh và chạy thật

Một provider pipeline tối thiểu có logic:

~~~mermaid
flowchart TD
  A["Checkout commit bất biến"] --> B["Resolve JDK + Spring/SCC versions"]
  B --> C["Convert contract"]
  C --> D["Generate provider tests"]
  D --> E["Compile test sources"]
  E --> F["Khởi tạo Spring test context"]
  F --> G["Setup MockMvc/REST Assured target"]
  G --> H["Chuẩn bị fixture"]
  H --> I["Run generated tests"]
  I --> J{"Tests pass?"}
  J -->|"Không"| K["Fail build + lưu reports/logs"]
  J -->|"Có"| L["Package provider/stubs"]
  L --> M["Publish đúng artifact version"]
~~~

Ví dụ câu lệnh chạy trong tài liệu (không chạy trong bước biên soạn bài này):

~~~bash
./mvnw -B clean verify
~~~

Đừng chỉ dựa vào exit code. CI cần xác nhận:

- Plugin tìm thấy các contract kỳ vọng.
- Generated test sources được tạo và compile.
- Surefire/Failsafe thực sự chạy test (không phải `Tests run: 0`).
- Các test không bị skip bởi `-DskipTests` hoặc profile khác.
- Logs cho biết Spring profile/test mode đang hoạt động.
- Reports được upload kể cả khi test fail.
- Stub artifact và provider build cùng được truy xuất về contract revision và commit.
- Dữ liệu test, secrets và database/broker được cô lập.

### 23.1. Những bằng chứng hữu ích khi fail

~~~text
service: order-service
provider-commit: <full-sha>
scc-plugin-version: <pinned-version>
test-mode: MOCKMVC
test-framework: JUNIT5
base-class: com.acme.orders.contract.BaseContractTest
generated-test: GetPaidOrderTest
contract: orders/get-paid-order.groovy
spring-profile: contract-test
failed-interaction: GET /v1/orders/ORD-42
expected-status: 200
actual-status: 404
~~~

Chỉ lưu dữ liệu tổng hợp, không lưu production tokens/PII. Giữ generated test, Surefire report và log ở đúng build version để có thể tái hiện.

## 24. Bài tập thực hành

### Bài tập A — Cấu hình MockMvc

Giả sử provider là Spring MVC application; nhóm có contract GET paid order và POST create order.

Yêu cầu:

1. Cấu hình SCC Maven plugin với `testFramework=JUNIT5`, `testMode=MOCKMVC`.
2. Đặt `baseClassForTests` trỏ đúng package.
3. Viết lớp cơ sở `@SpringBootTest(webEnvironment=MOCK)` và `@AutoConfigureMockMvc`.
4. Inject `MockMvc` và gọi `RestAssuredMockMvc.mockMvc(mockMvc)` trong `@BeforeEach`.
5. Chuẩn bị paid-order fixture trong test database riêng.
6. Bổ sung error interaction 404 và kiểm tra `@RestControllerAdvice`.
7. Đọc generated sources để xác nhận imports/target.
8. Xác nhận test reports có số lượng generated tests phù hợp.

Câu hỏi: nếu setup dùng `@Before` của JUnit 4 trong khi generated tests dùng JUnit 5, điều gì có thể xảy ra? **Target setup có thể không chạy**, khiến REST Assured MockMvc chưa được cấu hình.

### Bài tập B — Chuyển sang HTTP thật

Provider cần kiểm tra web server thật thay vì MVC in-memory. Hãy:

1. Chọn SCC test mode HTTP được release hỗ trợ (thường là `EXPLICIT`).
2. Khởi chạy `SpringBootTest.WebEnvironment.RANDOM_PORT`.
3. Inject `@LocalServerPort` và thiết lập REST Assured baseURI/port.
4. Xác nhận generated code dùng đúng REST Assured HTTP API.
5. Kiểm tra fixture đã commit và request server thread đọc được.
6. Đảm bảo các suites chạy song song không ghi đè static REST Assured settings.
7. So sánh thời gian chạy và phạm vi kiểm tra so với MockMvc.

### Bài tập C — 403 từ Spring Security

Generated test POST trả 403, trong khi contract mong 201.

Chẩn đoán theo thứ tự:

- App có Spring Security không?
- `@AutoConfigureMockMvc` có nạp filters không?
- Test request có auth header/token hợp lệ không?
- CSRF có cần token cho POST không?
- Nếu dùng standalone setup, test có vô tình bỏ qua security không?
- Có thể tạo test security fixture an toàn thay vì tắt security không?

Không đổi status expected thành 403 trước khi xác nhận hợp đồng đúng hay sai.

## 25. Checklist trước khi merge base class

- [ ] Đã xác định test boundary: MVC in-memory, HTTP thật hay WebFlux.
- [ ] `testMode` khớp API target mà generated code sử dụng.
- [ ] Plugin/verifier/REST Assured dependencies tương thích với Spring Boot/JDK.
- [ ] `baseClassForTests` trỏ đúng class trong test source.
- [ ] JUnit 5 `@BeforeEach`/`@AfterEach` phù hợp generated framework.
- [ ] Với MOCKMVC, `MockMvc` được cấu hình và đăng ký vào `RestAssuredMockMvc`.
- [ ] Nếu dùng `webAppContextSetup`, đã kiểm tra MVC filters/advice/security.
- [ ] Nếu dùng `standaloneSetup`, các giới hạn của fake dependencies đã được ghi rõ.
- [ ] Với HTTP thật, server chạy random port và REST Assured gọi đúng port.
- [ ] Không trộn config HTTP port với MockMvc mà không có mục tiêu.
- [ ] Spring profile và message converters đúng môi trường test.
- [ ] Security/CSRF test setup không che hành vi contract cần bảo vệ.
- [ ] Provider fixture được seed độc lập, có thể chạy lại.
- [ ] Không dùng staging/production DB, tokens hoặc message brokers.
- [ ] Transaction/test thread và server thread được xử lý đúng.
- [ ] Static REST Assured state không gây race khi chạy song song.
- [ ] Generated test compile và thực sự chạy, không có `Tests run: 0`.
- [ ] Kiểm tra cả happy path, status lỗi, headers và body.
- [ ] Không chỉnh generated test thủ công.
- [ ] Stub artifact được sinh từ đúng contract revision.
- [ ] CI lưu reports/logs và provenance ngay cả khi build fail.

## 26. Tài liệu tham khảo theo phiên bản

- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/)
- [Spring Framework — Spring MVC Test Framework](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [REST Assured — Documentation](https://rest-assured.io/)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)

Tên `testMode`, cách generate source, loại matcher và vị trí package có thể thay đổi theo Spring Cloud Contract release. Khi áp dụng ví dụ, hãy đối chiếu đúng **Spring Boot, Spring Cloud Contract, JUnit và REST Assured versions** của dự án thay vì trộn code từ nhiều tutorial khác nhau.

---

**Kết luận:** Lớp cơ sở là cầu nối giữa **generated provider tests** và implementation Spring. Với Spring MVC, `RestAssuredMockMvc.mockMvc(mockMvc)` hoặc `webAppContextSetup` giúp generated tests kiểm tra controller, converters, status, headers và body mà không mở HTTP socket; với REST Assured HTTP, cần server thật, cổng động và test mode thích hợp. Cấu hình đáng tin phải đồng bộ `testMode`, `testFramework`, `baseClassForTests` và dependencies, đồng thời chuẩn bị fixture cô lập, bảo vệ security boundary và đọc generated tests để kiểm tra target thực sự. Chỉ khi generated tests chạy và pass trên đúng provider code, CI mới có bằng chứng contract verification hữu ích để phát hành Java/Spring services an toàn.

