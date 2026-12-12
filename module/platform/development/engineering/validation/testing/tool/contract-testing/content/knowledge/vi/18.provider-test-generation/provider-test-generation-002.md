# Chọn framework kiểm thử và chế độ kiểm thử phù hợp

Trong Spring Cloud Contract (SCC), khai báo contract HTTP chỉ là điểm bắt đầu. Để xác minh producer (provider), công cụ phải **sinh test bằng một framework mà dự án có thể chạy** và **gửi request qua một cơ chế phù hợp với web stack của ứng dụng**. Một lựa chọn sai có thể dẫn tới generated tests không được phát hiện, import không biên dịch, thiếu đối tượng MockMvc/WebTestClient, request đi nhầm port hoặc test trả 404 mặc dù controller hoạt động bình thường.

Có hai quyết định khác nhau và cần tách bạch: **test framework** quyết định kiểu lớp, annotation và test runner được sinh; **test mode** quyết định cách generated test gửi HTTP request tới ứng dụng. JUnit 5 không đồng nghĩa với MockMvc; Spock cũng không đồng nghĩa với HTTP server thật. Một provider Spring MVC có thể chạy JUnit 5 với MockMvc hoặc với HTTP server thực, tùy phạm vi kiểm tra mà nhóm cần bảo vệ.

Bài thuộc chương **Sinh kiểm thử provider** của module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào lựa chọn framework/mode cho generated provider verification tests, định nghĩa base test class, nhận diện dependencies, giải thích sự khác biệt giữa mô phỏng tầng web và HTTP socket thực, và xây dựng quyết định có thể tái lập trong Gradle/CI. Những ví dụ có yếu tố phụ thuộc phiên bản được ghi rõ là minh họa: hãy đối chiếu tài liệu của đúng dòng Spring Cloud Contract, Spring Boot, JDK và Gradle được dự án ghim.

## 1. Vấn đề lựa chọn xuất hiện ở đâu trong quy trình SCC?

Giả sử `orders-api` có contract:

```http
GET /api/orders/ord-100
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-100","status":"CONFIRMED"}
```

Một file SCC DSL có thể mô tả interaction này. Gradle/Maven plugin đọc contract, tạo source test, biên dịch và chạy test trên ứng dụng provider. Cơ chế kiểm tra phải trả lời hai câu hỏi:

1. **Ai tổ chức và chạy test?** JUnit Jupiter, JUnit 4, Spock hoặc framework mà SCC version thực sự hỗ trợ.
2. **Request được chuyển tới controller/provider như thế nào?** MockMvc, WebTestClient, HTTP qua socket, hay cơ chế JAX-RS tương ứng.

```mermaid
flowchart TD
    C["SCC HTTP contract DSL"] --> G["Contract test generator"]
    F["Test framework: JUnit 5 / JUnit 4 / Spock"] --> G
    M["Test mode: MOCKMVC / WEBTESTCLIENT / EXPLICIT / JAXRSCLIENT"] --> G
    G --> T["Generated test source"]
    T --> B["Base test class + provider state"]
    B --> R["Selected request execution target"]
    R --> A["Real provider implementation / Spring context"]
    A --> V["Compare actual response with contract"]
    V --> E["CI report PASS / FAIL"]
```

Nếu framework sai, test có thể **không chạy**. Nếu mode hoặc target sai, test có thể **chạy nhưng không kiểm tra đúng ứng dụng**. Cả hai lỗi đều làm mất giá trị của contract verification.

### 1.1. Generated test không phải Pact consumer test

SCC sinh provider tests từ DSL. Ngược lại, trong luồng Pact, consumer tests sinh Pact interactions, còn Pact verifier replay chúng ở provider. Pact JVM cũng có tích hợp JUnit 5, nhưng cấu hình `contracts { testFramework ... testMode ... }` trong bài là cho **Spring Cloud Contract plugin**, không phải cấu hình Pact JVM.

Các giá trị như `JUNIT5` hay `MOCKMVC` không thay thế việc publish Pact/verification result lên Pact Broker. Đây là hai công cụ với vòng đời artifact khác nhau.

## 2. Tách hai chiều: framework kiểm thử và test mode

| Khía cạnh | Test framework | Test mode |
|---|---|---|
| Câu hỏi chính | Generated test chạy bằng engine nào? | Generated test gọi provider bằng cách nào? |
| Ví dụ | JUnit 5, JUnit 4, Spock nếu được hỗ trợ | MOCKMVC, WEBTESTCLIENT, EXPLICIT, JAXRSCLIENT |
| Ảnh hưởng tới | Annotation, lifecycle methods, assertions, runner, reports | Request execution client, network layer, server lifecycle, Spring context |
| Sai cấu hình | Test không compile/không được discover | Request trả 404/connection refused/thiếu target |
| Cấu hình liên quan | Gradle Test, JUnit Platform, dependency versions | Base class, Spring test context, port, MockMvc/WebTestClient |
| Kiểm tra đầu tiên | JUnit XML có generated tests không? | Request thực tế đi tới đúng endpoint/stack không? |

Ví dụ phối hợp thường hợp lý:

- **JUnit 5 + MOCKMVC:** Spring MVC provider, kiểm tra routing và JSON với Spring test context, không cần HTTP socket.
- **JUnit 5 + WEBTESTCLIENT:** Spring WebFlux/reactive provider, sử dụng test client phù hợp reactive stack.
- **JUnit 5 + EXPLICIT:** ứng dụng cần được khởi chạy bằng server thực trên port và verified qua HTTP.
- **JUnit 4 + MOCKMVC:** dự án legacy có runner JUnit 4 và SCC version tương thích.
- **Spock + mode được hỗ trợ:** dự án Groovy/Spock có convention rõ ràng.
- **JUnit + JAXRSCLIENT:** provider JAX-RS thay vì Spring MVC, nếu plugin/test libraries hỗ trợ chế độ này.

Không chọn một tổ hợp chỉ vì cả hai tên xuất hiện trong ví dụ trên mạng. Phiên bản SCC và mô hình thực tế của provider mới quyết định liệu test được sinh ra có tương thích hay không.

## 3. Chọn framework: JUnit 5 cho dự án Java/Spring hiện đại

Với ứng dụng Spring Boot mới dùng Java và Gradle, **JUnit 5 (Jupiter)** thường là lựa chọn đầu tiên: lifecycle annotations rõ, JUnit Platform được các công cụ build hiện đại hỗ trợ, có extension model và báo cáo CI thông dụng.

Cấu hình minh họa trong `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Dùng placeholder cho versions để không gợi ý một tổ hợp Spring Boot/SCC/Gradle chưa được kiểm tra. `spring-cloud-starter-contract-verifier` phải được quản lý theo dependency BOM/release train phù hợp; plugin version và dependency versions cần nhất quán.

### 3.1. Ý nghĩa của JUnit 5

Một generated test theo cấu hình JUnit 5 thường dựa trên JUnit Jupiter annotations và chạy thông qua JUnit Platform. Các khái niệm quan trọng:

| Thành phần | Công dụng |
|---|---|
| `@Test` | Đánh dấu test method thông thường |
| `@BeforeEach` | Khởi tạo trước mỗi test/interaction |
| `@ExtendWith` | Tích hợp extensions |
| JUnit Platform | Launcher/test discovery engine |
| Gradle `useJUnitPlatform()` | Yêu cầu Gradle chạy qua platform |
| JUnit XML reports | Bằng chứng tests thực sự chạy trong CI |

Đừng chọn JUnit 5 rồi giữ base class với chỉ `@Before` của JUnit 4, trừ khi có cơ chế tương thích được chứng minh. Generated tests có thể chạy nhưng fixture/setup không được thực hiện như mong muốn.

### 3.2. Vì sao “build xanh” có thể chưa đủ?

Nếu Gradle chỉ compile main source, hoặc test task không dùng JUnit Platform, một build có thể xanh dù không chạy generated provider tests. CI cần kiểm tra:

- Test source thực sự được sinh.
- Generated tests được biên dịch.
- Có test cases từ contract trong JUnit reports.
- Test count phù hợp contract selection kỳ vọng.
- Kết quả từng interaction được ghi nhận.

**0 generated tests + exit code 0 không phải bằng chứng provider tương thích.**

## 4. Khi nào còn cần JUnit 4?

Một repository Spring/Java legacy có thể dùng JUnit 4 runner, `@Before` và `@RunWith(SpringRunner.class)`. Nếu Spring Cloud Contract version đang ghim còn hỗ trợ JUnit 4, chọn framework này có thể giúp duy trì hiện trạng trong quá trình nâng cấp.

Ví dụ minh họa:

```groovy
contracts {
    testFramework = 'JUNIT'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.legacy.LegacyContractBase'
}
```

Giá trị nhận diện JUnit 4 và tên option phải được đối chiếu với đúng SCC version; một số dòng DSL/doc sử dụng tên khác hoặc thay đổi mức độ hỗ trợ. Không lấy `JUNIT` làm giá trị bảo đảm hợp lệ cho mọi phiên bản.

Base class JUnit 4 có thể dùng:

```java
@RunWith(SpringRunner.class)
@SpringBootTest
public abstract class LegacyContractBase {

    @Before
    public void setUp() {
        // Chuẩn bị request target và fixture.
    }
}
```

Điểm cần nhớ:

- Không trộn `@RunWith` (JUnit 4) với `@ExtendWith` (Jupiter) mà không có kế hoạch.
- JUnit Vintage engine có thể chạy một số JUnit 4 tests dưới JUnit Platform, nhưng không tự giải quyết mọi vấn đề generated source hoặc plugin compatibility.
- Nếu dự án đang nâng cấp Spring Boot/SCC, nên kiểm tra liệu JUnit 4 còn được plugin version hỗ trợ trước khi giữ lựa chọn cũ.
- Test base class cần nhất quán với framework thực sự mà generator chọn.

**Migration khuyến nghị:** chuyển test support và JUnit engine có chủ đích, sau đó đổi generator configuration, thay vì chỉ đổi chuỗi `JUNIT` thành `JUNIT5`.

## 5. Khi nào chọn Spock?

Spock phù hợp khi dự án chủ yếu dùng Groovy tests, thích cấu trúc `given/when/then`, data-driven specifications và có test infrastructure Spock ổn định. Chọn Spock cho generated SCC provider tests chỉ khi **phiên bản SCC và Spock/JUnit Platform đang dùng hỗ trợ tổ hợp đó**.

Ví dụ DSL cấu hình mang tính định hướng:

```groovy
contracts {
    testFramework = 'SPOCK'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.contract.BaseContractSpec'
}
```

Cần kiểm tra plugin version có hỗ trợ Spock trong mode chọn và output source directory tương ứng. Thông thường còn cần Groovy/Spock dependencies và test engine thích hợp. Với Spock 2, JUnit Platform đóng vai trò launcher, nhưng điều đó không có nghĩa code generated JUnit 5 và Spock specifications là cùng một thứ.

Một base specification ở mức khái niệm:

```groovy
@SpringBootTest
abstract class BaseContractSpec extends Specification {

    def setup() {
        // Chuẩn bị state và request target cho mỗi test.
    }
}
```

Không áp dụng Spock chỉ vì người đọc thích cú pháp `given/when/then` nếu toàn bộ provider repository là Java/JUnit 5, không có Groovy build pipeline và CI không biết chạy Spock engine. Chi phí tích hợp có thể lớn hơn lợi ích.

### 5.1. So sánh framework theo tiêu chí dự án

| Tiêu chí | JUnit 5 | JUnit 4 (legacy) | Spock |
|---|---|---|---|
| Hệ sinh thái Java/Spring mới | Phù hợp | Chỉ khi có ràng buộc lịch sử | Phù hợp nếu team quen Groovy |
| Test discovery | JUnit Platform | Runner/Vintage tùy setup | Spock engine theo version |
| Lifecycle | `@BeforeEach` | `@Before` | `setup()` |
| Source language | Java/Kotlin tùy generator | Java | Groovy |
| Build dependencies | Jupiter/Boot test | JUnit 4 + Spring test | Groovy + Spock |
| Rủi ro nâng cấp | Tương đối thấp nếu versions tương thích | Phụ thuộc hỗ trợ legacy | Phải đồng bộ Groovy, Spock, SCC |
| Nên chọn khi | Project mới hoặc đang chuyển sang Jupiter | Không thể migrate ngay | Team/monorepo đã tiêu chuẩn hóa Spock |

Không có framework nào tự làm provider verification “sát production” hơn. Phạm vi request execution nằm ở **test mode** và Spring test context.

## 6. Test mode MOCKMVC: Spring MVC không cần HTTP socket

`MOCKMVC` thường phù hợp với provider Spring MVC/Servlet khi mục tiêu là kiểm tra HTTP mapping, argument binding, validation, serialization và behavior của controller trong Spring context mà không phải khởi động một HTTP server thật để nhận request qua socket.

Đường đi khái niệm:

```text
Generated provider test
  -> REST Assured MockMvc integration / MockMvc
  -> Spring MVC DispatcherServlet test infrastructure
  -> Controller + service + configured dependencies
  -> Response checked against contract
```

Có thể cấu hình:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
}
```

Một base class minh họa cho Spring MVC:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Ví dụ giả định generator của SCC version đã chọn sử dụng tích hợp REST Assured MockMvc và dependencies tương ứng có sẵn. Một số version/DSL có thể sinh mã với cách khởi tạo khác; hãy xem generated source để khớp setup. Base class này cũng phải thiết lập provider state/fixture cần thiết; chỉ inject MockMvc chưa bảo đảm endpoint trả dữ liệu đúng.

### 6.1. MOCKMVC kiểm tra được gì?

Thông thường nó giúp kiểm tra:

- Spring MVC controller mapping.
- Path variable/query parameter/header binding.
- Request body và JSON serialization.
- HTTP status và response content type.
- Validation hoặc controller advice nếu chúng được nạp.
- Spring Security filter chain nếu test cấu hình bật filters cần thiết.
- Service/business logic và database nếu context thực sự sử dụng chúng.

Độ sâu tùy cấu hình context: `@SpringBootTest`, `@WebMvcTest`, mocks và profiles có thể tạo những phạm vi khác nhau.

### 6.2. MOCKMVC không tự chứng minh điều gì?

Nó không tự chứng minh:

- Container HTTP ngoài đời thật xử lý connection/TLS/proxy đúng.
- Reverse proxy hoặc gateway rewrite path đúng.
- Network timeouts, keep-alive, HTTP/2 hoặc load balancer.
- Production deployment configuration chính xác.
- Các service bên ngoài chạy thật và tương thích.

Khi những yếu tố này là rủi ro chính, dùng integration/system tests qua HTTP thực; có thể cân nhắc `EXPLICIT` cho provider contract test nếu phù hợp.

### 6.3. Lỗi MOCKMVC phổ biến

- Không có MockMvc target do base class chưa cấu hình.
- Generated test gọi static REST Assured MockMvc nhưng setup chưa chạy.
- Base class không được generator kế thừa do sai `baseClassForTests`.
- Có `@WebMvcTest` nhưng controller cần bean không được mock/import.
- Security filter tạo 401/403 trong khi request contract chưa có auth.
- Provider state chưa seed database, khiến 404 thay vì 200.

Không bỏ filters hoặc nới contract chỉ để chữa lỗi wiring. Cần xác định test muốn bảo vệ behavior nào.

## 7. Test mode WEBTESTCLIENT: phù hợp reactive WebFlux

Spring WebFlux sử dụng reactive stack. Khi provider dựa trên WebFlux, test mode `WEBTESTCLIENT` thường phù hợp hơn MockMvc, với điều kiện SCC version hỗ trợ. WebTestClient có thể bind vào application context hoặc gọi server đang chạy; cách generated tests thiết lập target phụ thuộc version và base class.

```mermaid
flowchart LR
    T["Generated test"] --> W["WebTestClient-compatible target"]
    W --> C["WebFlux handler / router"]
    C --> S["Reactive service"]
    S --> D["Reactive repository / test dependencies"]
    D --> R["HTTP representation"]
    R --> A["Contract assertions"]
```

Ví dụ phần chọn mode:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'WEBTESTCLIENT'
    baseClassForTests = 'com.example.catalog.contract.ReactiveBaseContractTest'
}
```

Khung Spring Boot base class:

```java
package com.example.catalog.contract;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
public abstract class ReactiveBaseContractTest {

    @Autowired
    protected WebTestClient webTestClient;

    // Bổ sung initialization mà generated test của SCC version yêu cầu.
    // Seed fixture và thiết lập WebFlux test target trước mỗi interaction.
}
```

**Lưu ý:** Inject `WebTestClient` là minh họa Spring test context, không bảo đảm generated SCC tests tự dùng đúng field này. Nhiều dòng SCC tạo tests thông qua adapter/test client riêng; hãy so sánh imports và target initialization trong generated source để viết base class phù hợp. Không đoán API khởi tạo từ tên testMode.

### 7.1. Khi nào WEBTESTCLIENT là lựa chọn tốt?

- Ứng dụng dùng `spring-boot-starter-webflux` và reactive controllers/functional routes.
- Test cần đi qua codec/filter/handler chain của WebFlux.
- Nhóm muốn verify HTTP contract nhanh, không cần external HTTP socket cho mọi interaction.
- Reactive repositories và provider states có test setup cô lập, có thể chờ asynchronous operations theo timeout rõ ràng.

### 7.2. Các rủi ro đặc trưng

- Chọn MockMvc khi ứng dụng chỉ có reactive context.
- Dùng blocking repository/mocking không phù hợp reactive flow.
- Setup fixture bất đồng bộ chưa hoàn tất trước khi verifier gửi request.
- Không bind WebTestClient đúng application context hoặc server.
- Test chỉ tạo client nhưng không gắn với generator API mà generated source yêu cầu.
- Dùng `block()` tùy tiện trong provider code sản xuất để làm test đơn giản.

WebFlux không làm thay đổi contract HTTP: method, path, query, header, body và response vẫn phải khớp. Nó làm thay đổi cách provider thực thi và cách test target được tạo.

## 8. Test mode EXPLICIT: chạy HTTP tới server thật

`EXPLICIT` phù hợp khi generated test cần gọi provider qua HTTP socket hoặc cơ chế explicit target thay vì qua MockMvc/WebTestClient bound vào context. Đây thường là lựa chọn khi nhóm muốn verify gần môi trường triển khai hơn, cần quan sát servlet filter/server configuration hoặc provider không dùng Spring MVC test infrastructure.

Luồng:

```text
Generated JUnit contract test
  -> REST Assured / HTTP client
  -> localhost:<test-port>
  -> Embedded server
  -> Spring filter chain / controller
  -> Business code
  -> HTTP response checked by generated test
```

Cấu hình minh họa:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'EXPLICIT'
    baseClassForTests = 'com.example.orders.contract.RealHttpContractBase'
}
```

Với Spring Boot random-port server, base class có thể thiết lập REST Assured:

```java
package com.example.orders.contract;

import io.restassured.RestAssured;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public abstract class RealHttpContractBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

**Quan trọng về phiên bản:** ví dụ `LocalServerPort` import ở trên là cách xuất hiện trong một số dòng Spring Boot cũ; ở Spring Boot mới, package annotation đã thay đổi, chẳng hạn `org.springframework.boot.test.web.server.LocalServerPort`. Người học phải chọn import theo Spring Boot version. Cách generator dùng REST Assured, static defaults và request specifications cũng phụ thuộc SCC version; xem generated tests trước khi chốt base class.

### 8.1. EXPLICIT bảo vệ thêm điều gì?

So với in-process MockMvc, một HTTP server thật có thể bao gồm:

- TCP socket/listening port và một phần web server behavior.
- Request/response serialization qua HTTP client/server.
- Servlet container hoặc reactive server được khởi chạy.
- Filter chain và error handling thực tế của test configuration.
- Một số behavior về redirect/encoding khác với test mock.

Tuy nhiên, nếu server là embedded Boot test context, **EXPLICIT vẫn chưa chứng minh production gateway, TLS ingress, load balancer và mạng thực tế**. Không gọi đây là full end-to-end test chỉ vì request dùng port.

### 8.2. Rủi ro của EXPLICIT

- Chưa khởi động server nên connection refused.
- Test target trỏ sai port hoặc sai base path.
- HTTP server thread có transaction boundary khác test thread; `@Transactional` ở test không tự rollback request transaction.
- Global `RestAssured.port` bị test song song ghi đè.
- Server khởi tạo chậm, CI flakiness.
- External dependencies chưa sẵn sàng.
- Test context không giống production config như dự định.

Với test song song, tránh chia sẻ global mutable request configuration giữa nhiều test classes/server ports. Có thể dùng request specifications hoặc cách target wiring được framework hỗ trợ để cô lập trạng thái.

## 9. JAXRSCLIENT: khi provider không phải Spring MVC

Một số dịch vụ Java dùng JAX-RS thay vì Spring MVC, ví dụ resource classes theo API JAX-RS. Ở những dòng SCC có mode `JAXRSCLIENT`, generator dùng cách tương tác phù hợp hệ sinh thái JAX-RS.

Không chọn `JAXRSCLIENT` chỉ vì ứng dụng có REST API. Hầu hết Spring MVC providers vẫn phù hợp với `MOCKMVC` hoặc `EXPLICIT`; WebFlux thì cân nhắc `WEBTESTCLIENT`. REST là kiến trúc giao diện, còn JAX-RS/Spring MVC là framework triển khai.

Cần xác minh trước khi chọn mode này:

- SCC version hỗ trợ `JAXRSCLIENT` với framework/test runner mong muốn.
- Provider thực sự dựa vào JAX-RS stack.
- Test dependencies và base class cung cấp client/server target đúng.
- Generated source có các imports/invocations mà build hiểu.
- Resource registration và injection phù hợp runtime của provider.

Không có cùng một template base class JAX-RS hoạt động cho mọi JAX-RS runtime. Chọn cụ thể theo Jersey, RESTEasy hoặc stack thực tế của dự án nếu công cụ hỗ trợ.

## 10. Ma trận chọn mode theo provider stack

| Provider stack / mục tiêu | Framework gợi ý | Mode gợi ý | Điều kiện |
|---|---|---|---|
| Spring MVC Boot hiện đại, verify HTTP mapping nhanh | JUnit 5 | MOCKMVC | Có MockMvc-compatible base/test context |
| Spring MVC, cần request qua embedded HTTP server | JUnit 5 | EXPLICIT | RANDOM_PORT và target HTTP đúng |
| Spring WebFlux reactive | JUnit 5 | WEBTESTCLIENT | SCC version hỗ trợ + base class wiring đúng |
| Spring WebFlux nhưng muốn HTTP network | JUnit 5 | EXPLICIT | Reactive server thực, target đã pin |
| Legacy Spring MVC/JUnit 4 | JUnit 4 nếu còn hỗ trợ | MOCKMVC | Compatible plugin/test engine |
| Groovy + Spock đã chuẩn hóa | Spock nếu còn hỗ trợ | Mode phù hợp stack | Groovy/Spock engine và generated source tương thích |
| JAX-RS service | Framework do SCC version hỗ trợ | JAXRSCLIENT nếu có | Runtime JAX-RS và base setup đúng |
| Provider deploy như process/container bên ngoài | JUnit 5 hoặc runner được hỗ trợ | EXPLICIT | Có URL/port rõ, quản lý lifecycle |
| Không cần Spring context đầy đủ, controller đơn giản | JUnit 5 | MOCKMVC | Controller slice/standalone target đủ behavior cần verify |

Bảng là **điểm xuất phát**, không phải compatibility matrix cho mọi phiên bản. Có những tổ hợp về mặt ý tưởng hợp lý nhưng SCC plugin version không hỗ trợ hoặc yêu cầu setup khác. Build phải được kiểm chứng bằng generated source và test reports của chính dự án.

## 11. Cây quyết định ngắn

```mermaid
flowchart TD
    A["Provider dùng web stack nào?"] --> B{"Spring MVC?"}
    B -->|Yes| C{"Cần test qua HTTP socket?"}
    C -->|No| D["MOCKMVC"]
    C -->|Yes| E["EXPLICIT"]
    B -->|No| F{"Spring WebFlux?"}
    F -->|Yes| G{"Cần HTTP socket?"}
    G -->|No| H["WEBTESTCLIENT nếu version hỗ trợ"]
    G -->|Yes| E
    F -->|No| I{"JAX-RS?"}
    I -->|Yes| J["JAXRSCLIENT nếu version hỗ trợ"]
    I -->|No| K["Kiểm tra custom target / integration approach"]
    D --> L["Chọn framework theo project: thường JUnit 5"]
    E --> L
    H --> L
    J --> L
    K --> L
```

Sau khi chọn mode, lựa chọn framework:

1. Dự án Java/Spring hiện đại, test chạy JUnit Platform: ưu tiên JUnit 5.
2. Repository legacy chưa thể nâng: giữ JUnit 4 nếu plugin version hỗ trợ.
3. Repository Groovy/Spock: dùng Spock nếu tổ hợp được SCC hỗ trợ và CI đã chuẩn hóa.
4. Chỉ đổi framework khi có mục tiêu rõ; thay framework không giải quyết lỗi target mode.

## 12. Base test class là mối nối quan trọng nhất

Generated provider tests không tự tạo mọi precondition. Base class đóng vai trò nối generated code với ứng dụng thật:

- Khởi tạo Spring application context hoặc target.
- Cung cấp MockMvc/WebTestClient/HTTP base URL theo mode.
- Tạo dữ liệu cho provider states.
- Thiết lập test security/headers nếu cần.
- Cô lập database/cache.
- Điều khiển clock và external dependencies.
- Dọn fixture để interactions độc lập.
- Cho phép generated classes kế thừa đúng setup.

Một skeleton không hợp mode là nguyên nhân lỗi phổ biến:

```text
contracts.testMode = EXPLICIT
base class only initializes MockMvc
generated test uses HTTP client on localhost:8080
server was never started
=> connection refused
```

Ngược lại:

```text
contracts.testMode = MOCKMVC
base class starts RANDOM_PORT server
but does not configure MockMvc target
=> generated test cannot execute expected request
```

**Chọn mode và thiết kế base class phải là cùng một quyết định**, không phải hai cấu hình độc lập.

### 12.1. Nên dùng một base class hay nhiều base classes?

Provider có thể có nhiều nhóm hợp đồng:
- HTTP MVC.
- Reactive HTTP.
- Messaging events.
- Security-specific endpoints.
- Khác nhau về database fixture/tenant.

Nếu thực sự khác nhau, có thể dùng base class mapping hoặc tách module/test suite, tùy SCC version. Không ép tất cả generated tests kế thừa một base class vừa cấu hình MockMvc, vừa WebTestClient, vừa start server thật nếu không cần.

### 12.2. Generated source phải xác nhận base class nào được dùng

Kiểm tra generated class có:
- `extends BaseContractTest` đúng không;
- Test annotation/engine đúng không;
- Target invocation tương ứng mode không;
- Lifecycle method trong base class thực sự chạy không;
- Có test nào bị skip hoặc không discover không.

Đừng chỉ tin vào tên biến trong `build.gradle`; bằng chứng là generated source và test execution.

## 13. Ví dụ contract đơn giản dùng chung giữa các mode

Một HTTP contract DSL cho order:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order"

    request {
        method GET()
        urlPath("/api/orders/ord-100")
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
            id: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500
        )
    }
}
```

Contract không cần đổi chỉ vì nhóm chuyển từ JUnit 4 sang JUnit 5 hoặc từ MOCKMVC sang EXPLICIT, **nếu boundary HTTP mà consumer phụ thuộc không đổi**. Những gì cần đổi là generated test configuration, target setup và có thể dependency/test fixture wiring.

### 13.1. Thử cùng contract với MOCKMVC

- Generator tạo test framework JUnit 5.
- Base class setup MockMvc.
- Provider state seed order `ord-100`.
- Generated test gửi GET qua MockMvc.
- Response được so khớp với contract.

### 13.2. Thử cùng contract với EXPLICIT

- Generator tạo test JUnit 5 gửi HTTP request qua socket.
- Base class chạy server trên random port.
- Database fixture cần commit/visible tới server thread.
- Generated test gọi `http://localhost:<port>/api/orders/ord-100`.
- Response thật được so khớp với contract.

Với cùng dữ liệu, cả hai mode nên bảo vệ cùng HTTP expectation. Nếu mode A PASS nhưng mode B FAIL, cần điều tra sự khác biệt về application context, transaction, filters, path, port hoặc external dependencies, **không vội sửa contract**.

## 14. Phạm vi kiểm thử: mock slice, application context và HTTP thực

Chọn test mode chưa đủ; Spring test annotations còn quyết định phạm vi.

| Setup | Điều thường được tải | Lợi thế | Rủi ro |
|---|---|---|---|
| MockMvc standalone | Controller và các dependencies tự đăng ký | Rất nhanh, tập trung | Có thể bỏ sót filters/advice/configuration |
| `@WebMvcTest` | MVC slice với beans được chọn | Nhanh, kiểm tra binding | Cần mock nhiều services; không phải full context |
| `@SpringBootTest` + MockMvc | Spring application context rộng hơn | Bao phủ nhiều wiring thực | Chậm hơn, phụ thuộc fixture |
| `@SpringBootTest` + random port | Embedded server và HTTP request | Bao phủ thêm network/server behavior | Cần port và transaction isolation |
| WebFlux test context | Reactive routing/codecs/filter setup | Phù hợp reactive | Cần async setup và đúng binding |
| External process/container | Runtime riêng | Gần deployment hơn | Khó khởi tạo/cleanup, chậm và dễ flaky |

**Không có mối tương đương tự động giữa “MOCKMVC” và “unit test”.** MockMvc với `@SpringBootTest` có thể gọi service/repository thật. Ngược lại, EXPLICIT với toàn bộ downstream services bị mock không tự trở thành kiểm thử end-to-end hoàn chỉnh.

### 14.1. Chọn theo rủi ro thay vì tối đa hóa độ nặng

Nếu hợp đồng kiểm tra JSON field, status, validation và controller route, MockMvc thường đem lại feedback tốt với chi phí thấp. Nếu lỗi thường gặp do filters, HTTP encoding, server redirects hoặc deployment wiring, HTTP target thực có thể giá trị hơn.

Nhóm có thể dùng hai lớp:
- Contract verification nhanh trong PR.
- Integration tests qua server thật hoặc pre-release smoke tests cho rủi ro network/container.

Không cần biến mọi interaction thành một bài test full stack nặng nếu không có lợi ích tương ứng.

## 15. Spring MVC: ví dụ lựa chọn hoàn chỉnh

Giả sử `catalog-api` dùng Spring MVC và JUnit 5, database test được cô lập. Nhóm muốn chạy nhiều contract tests trên mỗi pull request, không cần kiểm tra proxy/TLS.

Lựa chọn:

- Framework: **JUnit 5**.
- Mode: **MOCKMVC**.
- Base class: Spring Boot test context + MockMvc target + fixture.
- CI: Generated tests và JUnit reports.

Ví dụ `build.gradle` ở mức hướng dẫn:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.CatalogBaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Base class:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class CatalogBaseContractTest {

    @Autowired
    private MockMvc mvc;

    @Autowired
    private ProductTestFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.resetAndSeed();
        RestAssuredMockMvc.mockMvc(mvc);
    }
}
```

Đây là skeleton giả định `ProductTestFixture` do dự án định nghĩa, imports tương ứng được khai báo và plugin dùng REST Assured MockMvc adapter. Với `@SpringBootTest` và transaction test, cần bảo đảm state được setup đúng thời điểm trước request.

### 15.1. Khi nào nên đổi sang EXPLICIT?

Giả sử production nhận request qua embedded server với filter tự viết và behavior phụ thuộc request attributes do server đặt. MockMvc suite PASS nhưng smoke tests thường lỗi encoding/redirect. Có thể thêm suite EXPLICIT để xác minh behavior ở HTTP boundary.

Không cần bỏ MOCKMVC ngay; hai suite có thể bổ sung nhau. Tuy nhiên, tránh chạy cùng mọi interaction ở cả hai mode mà không biết liệu độ phủ bổ sung có đáng chi phí CI.

## 16. WebFlux: tình huống reactive có backend bất đồng bộ

Giả sử `notifications-api` dùng WebFlux, reactive repositories và emits JSON qua functional routing.

Lựa chọn thường hợp lý:
- JUnit 5.
- WEBTESTCLIENT nếu SCC version hỗ trợ.
- Reactive base test class với target setup đúng generated source.
- Fixture preparation có thể chờ hoàn tất trước verification.

Nếu contract test cần bảo đảm HTTP socket handling thực tế (ví dụ response streaming/transport integration), dùng EXPLICIT với embedded reactive server. Khi chọn WebTestClient bound vào context, cần nhớ nó chưa kiểm tra mọi behavior network; với HTTP thật, cần timeout và server lifecycle đáng tin.

### 16.1. Đừng “chuyển WebFlux sang MockMvc” để chiều test generator

Nếu ứng dụng chỉ dùng WebFlux, thiếu MVC infrastructure là dấu hiệu chọn sai mode. Cần kiểm tra tương thích SCC WebTestClient version hoặc chọn explicit HTTP test, không thêm Spring MVC chỉ để có MockMvc bean nếu điều đó làm thay đổi production architecture.

### 16.2. Streaming và async response

Một số response streaming, SSE hoặc async flows không phù hợp với generated HTTP contract test đồng bộ theo cách mặc định. Contract test có thể chỉ kiểm tra status, headers và một sample representation; transport/backpressure/timing cần integration tests riêng. Chọn test mode theo behavior thực sự mà SCC version hỗ trợ, không suy rằng mọi WebFlux stream có thể verify như JSON response tĩnh.

## 17. Provider state và dữ liệu test trong từng mode

Framework và mode không tự tạo nghiệp vụ state. Với contract `GET /api/orders/ord-100`, base class phải đảm bảo row tồn tại và trạng thái CONFIRMED.

Một số lỗi xuất hiện khác nhau theo mode:

| Mode/context | Vấn đề state hay gặp | Cách xử lý |
|---|---|---|
| MOCKMVC, cùng test context | Fixture chưa seed hoặc cache cũ | Reset/seed trước mỗi interaction |
| MOCKMVC với `@WebMvcTest` | Repository/service không được load | Mock/import dependency theo scope mong muốn |
| WEBTESTCLIENT | Async seed chưa hoàn tất | Đảm bảo completion trước request |
| EXPLICIT RANDOM_PORT | Test transaction chưa commit nên server thread không thấy row | Commit setup hoặc dùng database isolation rõ |
| JAX-RS client/server target | Resource/test container chưa khởi tạo | Quản lý lifecycle phù hợp runtime |
| Parallel contract suites | Global fixture IDs hoặc static target bị ghi đè | Namespace/container/port riêng |

### 17.1. Cẩn thận với `@Transactional` khi dùng HTTP server

Spring Test rollback thường gắn với transaction của test thread. Request qua `RANDOM_PORT` được xử lý trong server thread/transaction khác. Nếu fixture được insert trong transaction chưa commit, server có thể không đọc thấy. Nếu request ghi dữ liệu, rollback test thread chưa chắc xóa được.

Với EXPLICIT, nên ưu tiên database riêng, reset/seed có commit rõ hoặc test fixtures được phân vùng theo run. Không giả định một annotation rollback giải quyết mọi tương tác.

### 17.2. Chạy parallel cần isolation ngoài framework

JUnit 5 có thể chạy parallel; Spock hay test runner khác cũng có tùy chọn concurrency. Nhưng test framework hỗ trợ parallel **không có nghĩa database, static REST Assured target, MockMvc global state hoặc external server ports an toàn khi chạy song song**.

Trước khi bật parallel contract verification, cần cô lập:
- Test database/schema hoặc tenant namespace.
- Mock server và external service stubs.
- Port/target configuration.
- Cache, Redis, message broker.
- Fixture IDs và cleanup.
- Generated test lifecycle nếu dùng shared mutable state.

## 18. Quản lý Gradle test discovery và generated source

Một cấu hình đúng cần biến contract source thành test source mà Gradle thực sự chạy.

```text
src/test/resources/contracts/
    orders/getOrder.groovy
          |
          v
generateContractTests
          |
          v
build/generated-.../...
          |
          v
compile generated tests
          |
          v
Gradle Test task -> JUnit Platform / legacy runner / Spock engine
          |
          v
JUnit XML reports
```

Tên output directory và task dependency graph phụ thuộc SCC version và Gradle integration. Không đoán output path; xem thông tin task và generated source của build thực tế.

Các lệnh tham khảo dành cho người học khi làm dự án:

```bash
./gradlew generateContractTests
./gradlew test
```

Đây là lệnh minh họa trong bài, không phải lệnh được chạy trong quá trình soạn tài liệu. Nếu project tách `contractTest` khỏi `test`, phải đảm bảo generated source được gắn đúng source set và reports được CI thu thập.

### 18.1. Khi test không được phát hiện

Kiểm tra tuần tự:

1. Plugin có resolve và apply đúng module không?
2. `contractsDslDir` có trỏ tới file contracts hợp lệ không?
3. Generation task có chạy/sinh source không?
4. Output source có compile với dependencies hiện tại không?
5. `testFramework` có khớp annotations trong generated source không?
6. Gradle Test có engine phù hợp không?
7. Generated classes có bị exclude bởi filter/package pattern không?
8. Base class có bị abstract/sai package name hoặc không thể load không?
9. Test reports có interaction nào thực sự chạy không?

Đừng coi lỗi “no tests found” là một provider verification PASS. Đó là lỗi test discovery/evidence.

## 19. Cùng framework, khác mode: đọc lỗi theo triệu chứng

Giả sử JUnit 5 tests được discover và chạy, nhưng toàn suite fail. Đừng đổi sang Spock ngay; triệu chứng cho biết cần kiểm tra mode/target.

| Triệu chứng | Nguyên nhân thường gặp | Bước đầu tiên |
|---|---|---|
| `No tests found` | JUnit engine/source set/config sai | Kiểm tra generated source và test task |
| `NoClassDefFoundError` liên quan MockMvc adapter | Thiếu dependency hoặc mismatch version | Kiểm tra classpath/testMode |
| `MockMvc is not initialized` | Base class chưa setup target | Kiểm tra `@BeforeEach` và generated extends |
| `WebTestClient bean not found` | Reactive test context chưa cấu hình | Kiểm tra WebFlux setup và target wiring |
| `Connection refused` | EXPLICIT nhưng server không chạy/sai port | Kiểm tra RANDOM_PORT, baseURI/port |
| HTTP 404 | Context path, route, fixture, wrong target | So request path và provider state |
| HTTP 405 | Method không khớp route | Kiểm tra contract và controller mapping |
| HTTP 401/403 | Security filter/tenant/auth setup | Kiểm tra request headers và test profile |
| Test pass riêng, fail song song | Shared static target hoặc fixture | Tắt parallel rồi cô lập resources |
| Test pass MOCKMVC, fail EXPLICIT | Thread/transaction/network setup khác | Kiểm tra fixture visibility, port và filters |
| Test pass EXPLICIT, fail MOCKMVC | MockMvc slice thiếu config/filter/bean | Kiểm tra Spring test context |
| CI pass nhưng không có contract test result | Tests bị skip hoặc exclude | Đưa generated test count vào gate |

### 19.1. Phân biệt framework error với API mismatch

Framework error: test không compile, không discover, không init target hoặc không gửi request.

API mismatch: test gửi request đúng nhưng provider trả response không đáp ứng expectation. Khi đã xác nhận request target/fixture đúng, mới điều tra business implementation và contract.

Không sửa JSON contract để chữa lỗi missing WebTestClient bean. Không đổi JUnit runner để chữa lỗi endpoint trả status 500 do service logic.

## 20. Chính sách CI: khi nào chạy mode nào?

Một provider CI có thể tổ chức thành nhiều lớp:

| Pipeline stage | Framework/mode | Mục tiêu |
|---|---|---|
| Pull request nhanh | JUnit 5 + MOCKMVC (MVC) hoặc WEBTESTCLIENT (WebFlux) | Phát hiện mismatch sớm, feedback nhanh |
| Provider build candidate | Cùng mode chính, đủ selected contracts | Tạo verification evidence cho candidate |
| Integration smoke | JUnit 5 + EXPLICIT / HTTP | Kiểm tra server configuration/filters/network boundary |
| Pre-release | Tổ hợp test theo rủi ro + dependency checks | Xác định artifact sắp deploy có hợp tác với consumers |
| Production release gate | Pact Broker `can-i-deploy` nếu workflow dùng Pact | Đánh giá phiên bản liên quan theo environment |

Đây là ví dụ tổ chức, không phải yêu cầu phải chạy mọi mode. Đối với SCC, stub artifact cần được tạo/publish theo chính sách sau khi generated provider tests đạt; với Pact, verification records và Broker là đường bằng chứng riêng.

### 20.1. Tránh nhân đôi generated tests không cần thiết

Nếu một contract đã được kiểm tra đầy đủ bằng MOCKMVC và EXPLICIT chỉ thêm một phần network confidence, có thể giữ contract suite chính ở MOCKMVC và một nhóm smoke HTTP riêng. Điều này giảm thời gian build mà không bỏ qua rủi ro đã biết.

Nếu contract thực sự phụ thuộc HTTP transfer semantics (ví dụ header/content negotiation trên server), EXPLICIT có thể là mode chính. Quyết định dựa trên điều cần kiểm tra, không chạy cả hai chỉ để có nhiều test count.

### 20.2. Không publish artifact khi chưa có evidence

Nếu generated tests không chạy, không nên publish stub artifact như thể provider đã chứng minh compatibility. Với CI cần kiểm tra generation, test discovery, execution, result publication và artifact identity tách biệt.

## 21. Quy trình đổi framework hoặc test mode an toàn

Đổi từ JUnit 4 sang JUnit 5 hoặc MOCKMVC sang EXPLICIT là **thay đổi test infrastructure**; không nên đồng thời sửa các contract expectations chỉ vì đổi mode.

Một kế hoạch:

1. Ghim/kiểm tra phiên bản Spring Boot, SCC plugin, dependency BOM, Java và Gradle.
2. Ghi nhận generated test count và các interactions đang chạy.
3. Chọn framework/mode mới theo mục tiêu.
4. Cập nhật dependency/test engine.
5. Cập nhật base class/lifecycle annotation.
6. Cập nhật target initialization theo generated source.
7. Cấu hình provider state phù hợp transaction model mới.
8. Sinh lại tests từ cùng contract DSL.
9. Xác nhận generated tests được discover và chạy.
10. Đối chiếu failures: framework wiring hay incompatibility thật?
11. Kiểm tra task graph/test reports và CI gating.
12. Chỉ sau khi evidence ổn định mới bỏ configuration cũ.

### 21.1. Đổi mode có thể làm lộ lỗi thật

Khi từ MOCKMVC sang EXPLICIT, một số lỗi chỉ mới xuất hiện:
- Server/servlet filter được enable đầy đủ.
- Redirect/encoding khác.
- Transaction giữa test thread và server thread không chia sẻ.
- Port, context path hoặc security context khác.
- Side effects ngoài transaction test không rollback.

Đừng mặc định đó là false negative. Điều tra từng yếu tố rồi quyết định code/provider hay test setup cần sửa.

### 21.2. Framework migration không phải API migration

Đổi JUnit 4 sang JUnit 5 không có nghĩa consumer API contract đổi. Nếu request/response expectation cần sửa đồng thời, hãy tách commit và giải thích lý do; việc trộn hai mục tiêu làm khó truy vết regression.

## 22. Case study: cùng endpoint, hai lựa chọn hợp lý

Provider `payment-api` Spring Boot có endpoint:

```http
POST /api/payments/pay-42/confirm
Content-Type: application/json

{"confirmationCode":"ABC123"}

HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay-42","status":"CONFIRMED"}
```

### 22.1. Phương án A — JUnit 5 + MOCKMVC

Dùng khi:
- Cần phản hồi PR nhanh.
- Business logic test trên Spring context với database test cô lập.
- Không cần khởi động server qua network.
- Security filters có thể được cấu hình đúng bằng MockMvc.

Lưu ý:
- Provider state phải tạo `pay-42`.
- Test security phải xác định principal/headers nếu API yêu cầu.
- Không mock toàn bộ logic quan trọng chỉ để response cố định bằng contract.

### 22.2. Phương án B — JUnit 5 + EXPLICIT

Dùng khi:
- Request thật phải qua servlet container filter chain/network.
- Test cần nhìn HTTP header/redirect behavior của embedded server.
- Nhóm đã có hạ tầng RANDOM_PORT và fixture độc lập.

Lưu ý:
- Có server trên random port.
- Test target phải dùng đúng port.
- State setup phải commit/visible tới server thread.
- Resource cleanup cần tránh race nếu chạy parallel.

### 22.3. Quyết định thực tế

Nếu team chủ yếu sợ thay đổi controller/service làm sai response, A thường hiệu quả. Nếu từng gặp lỗi do filter/context path khi deploy, B hoặc một HTTP integration suite bổ sung có giá trị. Framework vẫn là JUnit 5 trong cả hai; chỉ **mode và phạm vi** khác.

## 23. Bài tập ra quyết định

### Tình huống A — Spring MVC Boot 3, Gradle, Java tests

Team dùng Jupiter và cần chạy contract tests trên mọi pull request.

**Lựa chọn gợi ý:** JUnit 5 + MOCKMVC. Base class khởi tạo MockMvc target và fixture. Dùng EXPLICIT riêng nếu có rủi ro network/server cần bảo vệ.

### Tình huống B — WebFlux thuần reactive

Không có MVC DispatcherServlet; Spring context có functional routes.

**Lựa chọn gợi ý:** JUnit 5 + WEBTESTCLIENT nếu SCC version hỗ trợ. Không thêm Spring MVC chỉ để test generator chạy; nếu không có integration phù hợp, cân nhắc EXPLICIT.

### Tình huống C — Provider đang dùng JUnit 4 legacy

Nâng framework sẽ làm hỏng hàng trăm tests; sprint hiện tại chỉ cần contract verification.

**Lựa chọn gợi ý:** giữ JUnit 4 nếu plugin version đang dùng hỗ trợ, đồng thời lập kế hoạch migration. Không sử dụng JUnit 5 generated tests nếu Gradle chưa có Jupiter discovery.

### Tình huống D — MockMvc PASS, HTTP thực trả 401

Test trong MockMvc đã tắt Spring Security filter chain; embedded server bật auth.

**Kết luận:** phạm vi test không giống nhau, không phải lựa chọn JUnit framework sai. Cần kiểm tra security policy và request contract; giữ filters phù hợp thay vì sửa expectation cho qua.

### Tình huống E — RANDOM_PORT verifier không thấy order vừa seed

Base class đặt `@Transactional` và insert dữ liệu nhưng server thread không thấy uncommitted transaction.

**Kết luận:** transaction/test isolation issue của EXPLICIT. Cần commit setup, database riêng hoặc fixture lifecycle phù hợp. Không đổi sang JUnit 4.

### Tình huống F — Gradle xanh, 0 generated tests

`contractsDslDir` sai hoặc generated source không nằm trong test task được chạy.

**Kết luận:** chưa có evidence. Sửa generation/discovery và thiết lập gate yêu cầu tests thực sự chạy; không coi build xanh là verification PASS.

### Tình huống G — Dự án JAX-RS với resource classes

Provider không dùng Spring MVC hoặc WebFlux nhưng API là HTTP REST.

**Lựa chọn:** kiểm tra `JAXRSCLIENT` được SCC version hỗ trợ và cấu hình runtime. Không chọn MOCKMVC chỉ vì endpoint dùng JSON.

## 24. Checklist chọn framework và mode

- [ ] Xác định rõ target là Spring MVC, WebFlux, JAX-RS hay external HTTP process.
- [ ] Nắm phạm vi contract: HTTP mapping, business behavior hay transport.
- [ ] Chọn framework được SCC plugin version thực sự hỗ trợ.
- [ ] Đối chiếu Spring Boot/SCC/Java/Gradle compatibility.
- [ ] Với JUnit 5, test task dùng JUnit Platform và Jupiter engine phù hợp.
- [ ] Với JUnit 4 legacy, runner/base class tương thích và có kế hoạch nâng cấp.
- [ ] Với Spock, Groovy/Spock engine và generated source được support.
- [ ] Chọn MOCKMVC chỉ khi provider có MVC infrastructure phù hợp.
- [ ] Chọn WEBTESTCLIENT khi reactive provider và SCC/test wiring hỗ trợ.
- [ ] Chọn EXPLICIT khi cần HTTP server thực và cấu hình target/port đầy đủ.
- [ ] Chọn JAXRSCLIENT chỉ với JAX-RS provider và plugin support.
- [ ] `baseClassForTests` trỏ tới class thực có thể kế thừa.
- [ ] Lifecycle setup `@BeforeEach`/`@Before`/`setup()` phù hợp framework.
- [ ] Generated test target initialization phù hợp mode.
- [ ] Provider state được seed/reset đúng trước mỗi interaction.
- [ ] Hiểu transaction boundary khi dùng HTTP server thread.
- [ ] Không chia sẻ global mutable target state giữa parallel workers.
- [ ] Generated tests được sinh trong build output và compile thành công.
- [ ] Gradle thực sự discover/chạy generated tests, không nhận 0 tests là PASS.
- [ ] JUnit reports lưu trong CI và phản ánh đúng interactions.
- [ ] Không sửa generated tests bằng tay thay cho DSL/base class.
- [ ] Không nới contract để chữa lỗi MockMvc/WebTestClient/port wiring.
- [ ] Stub publication theo policy chỉ sau verification đạt.
- [ ] Tách SCC generated tests khỏi Pact Broker verification evidence.
- [ ] Khi đổi mode/framework, ghi rõ tác động đến test scope và repeatability.

## Kết luận

Trong Spring Cloud Contract, **test framework** chọn cách generated tests được tổ chức và chạy; **test mode** chọn cách request đi vào provider. Với Java/Spring hiện đại, JUnit 5 thường là lựa chọn thuận tiện. Spring MVC thường phù hợp với MOCKMVC khi cần kiểm tra nhanh qua Spring test context; WebFlux cân nhắc WEBTESTCLIENT; EXPLICIT phù hợp khi cần HTTP server thật; còn JAXRSCLIENT hướng tới provider dùng JAX-RS nếu công cụ hỗ trợ. JUnit 4 và Spock vẫn có chỗ đứng trong những repository có ràng buộc và phiên bản tương thích.

Không có lựa chọn nào đúng nếu chỉ xem một dòng trong `build.gradle`. Cần đối chiếu generated source, base class, test engine, target setup, provider state, transaction isolation và JUnit reports. Khi quyết định framework/mode dựa trên stack và rủi ro thực tế, provider verification mới có thể tạo ra bằng chứng đáng tin cho việc giữ ổn định hợp đồng HTTP, sinh stub nhất quán và hỗ trợ CI/CD mà không tăng flakiness hoặc tạo ảo giác về coverage.

