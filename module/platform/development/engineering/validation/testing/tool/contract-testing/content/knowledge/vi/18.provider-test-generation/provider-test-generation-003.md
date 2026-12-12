# Thiết lập lớp cơ sở cho kiểm thử được sinh

Khi sử dụng Spring Cloud Contract, một file hợp đồng HTTP có thể được chuyển thành test Java chạy trên ứng dụng provider. Tuy nhiên, mã được sinh không tự biết phải khởi động Spring Boot thế nào, gửi request vào controller nào, kết nối tới database test ra sao hay chuẩn bị dữ liệu nào trước khi gọi endpoint. Những trách nhiệm đó nằm ở **lớp cơ sở cho kiểm thử được sinh** (*base class for generated tests*).

Nếu lớp cơ sở được cấu hình đúng, mọi generated test sử dụng một môi trường chung, ổn định và đủ gần implementation thật để phát hiện lỗi giao tiếp. Nếu cấu hình sai, các bài test có thể không biên dịch, không tìm thấy Spring context, gọi nhầm cổng HTTP, thiếu dữ liệu, hoặc nguy hiểm hơn là chỉ kiểm tra mock thay vì provider thật.

Bài thuộc chương **Sinh kiểm thử provider**, trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**, tập trung thực hành contract testing với Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Mục tiêu ở đây là hiểu và thiết lập **lớp cơ sở cho kiểm thử provider do Spring Cloud Contract sinh**, thay vì viết lại từng generated test bằng tay. Những nội dung liên quan tới Pact sẽ được đối chiếu để tránh nhầm hai cơ chế xác minh.

## 1. Mô hình hoạt động: từ contract đến generated test

Spring Cloud Contract (SCC) thường thực hiện luồng sau ở phía provider:

1. Nhóm provider lưu HTTP contract bằng Groovy DSL, YAML DSL hoặc định dạng mà phiên bản SCC hỗ trợ.
2. Plugin SCC đọc các contract ở vị trí được cấu hình.
3. Plugin sinh các test Java thể hiện request và kỳ vọng response.
4. **Generated test kế thừa lớp cơ sở** do dự án cung cấp.
5. Lớp cơ sở khởi tạo Spring context, HTTP test adapter và dữ liệu tiền điều kiện.
6. Test được sinh gửi request vào provider implementation và so sánh kết quả với contract.
7. Nếu test đạt, pipeline có thể đóng gói/publish stub để consumer dùng.

```mermaid
flowchart TD
    A[HTTP contract DSL] --> B[Spring Cloud Contract plugin]
    B --> C[Generated provider tests]
    C --> D[Extends test base class]
    D --> E[Spring context and test HTTP target]
    D --> F[Deterministic fixtures and dependencies]
    E --> G[Real provider endpoint]
    F --> G
    G --> H[Assert status, headers and body]
    B --> I[Generated stubs]
    H --> J[Provider build gate]
    J --> K[Publish versioned stubs]
```

Lớp cơ sở không phải là một bản hợp đồng riêng, cũng không phải đối tượng thay thế generated tests. Nó là **bộ khởi tạo và điểm nối** giữa mã test do SCC tạo và ứng dụng provider mà các test đó phải gọi.

## 2. Vì sao không thể chỉ viết contract rồi chạy test?

Giả sử provider có endpoint:

```http
GET /api/orders/ord-100
Accept: application/json
```

Và response mong muốn:

```json
{
  "id": "ord-100",
  "status": "PAID"
}
```

Một contract mô tả request và response là chưa đủ để trả lời:

- HTTP request sẽ đi vào MockMvc, WebTestClient hay server thật?
- Spring application nào được khởi động?
- Các bean controller/service được tạo từ test profile nào?
- Vì sao order `ord-100` tồn tại trước khi request được gửi?
- Nếu endpoint yêu cầu authentication, request test có credential hợp lệ không?
- Hệ thống ngoài như payment gateway có được cô lập không?
- Transaction tạo fixture có được HTTP request nhìn thấy không?
- Generated test dùng JUnit 5 hay JUnit 4?
- Plugin có tìm thấy lớp Java base theo tên package đã cấu hình không?

Một số câu hỏi thuộc build configuration, một số thuộc lớp cơ sở và một số thuộc test environment. Thiết kế tốt phân định trách nhiệm của chúng; không nhồi tất cả vào một annotation hay một phương thức setup dài.

## 3. Ranh giới trách nhiệm của lớp cơ sở

Lớp cơ sở nên đảm nhận những thiết lập lặp lại và ổn định cho nhiều generated tests.

| Trách nhiệm | Đặt ở đâu? | Vì sao? |
|---|---|---|
| Chọn JUnit 5 và test mode | SCC build plugin | Quyết định loại mã test được sinh |
| Khai báo tên base class | SCC build plugin | Để generated test kế thừa đúng class |
| Khởi động Spring Boot context | Base class | Cấu hình môi trường chung |
| Gắn MockMvc hoặc HTTP port | Base class | Generated test biết gửi request vào đâu |
| Chuẩn bị fixture mặc định | Base class hoặc fixture helper | Dữ liệu có thể tái lập |
| Thiết lập fake dependency ngoài | Spring test configuration/extension | Không phụ thuộc mạng không liên quan |
| Mô tả method, path, body, response | Contract DSL | Đúng phần cam kết giao tiếp |
| So sánh response với contract | Generated test | Không viết lại assertion thủ công |
| Build/publish stubs JAR | Build/CI pipeline | Phân phối artifact có version |
| Chạy gate triển khai | CI/CD | Không thuộc trách nhiệm base class |

**Nguyên tắc:** lớp cơ sở hỗ trợ **thực thi** contract, không được tự thay đổi **kỳ vọng** contract. Nếu provider đổi response sai kiểu, không nên sửa lớp cơ sở để “ép” body trả đúng JSON mà bỏ qua implementation thật.

## 4. Ví dụ xuyên suốt: provider Order API

Giả sử `order-provider` có endpoint:

```http
GET /api/orders/ord-100
Accept: application/json
```

Khi đơn hàng tồn tại và đã thanh toán, trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-100",
  "status": "PAID"
}
```

Nếu không tìm thấy đơn hàng, trả 404. Trong ví dụ, mục tiêu là kiểm tra controller, HTTP mapping, JSON serialization và hành vi đọc order thật. Ta sẽ:

- Viết một contract cho order đã tồn tại.
- Cấu hình SCC sinh test JUnit 5 theo chế độ MockMvc.
- Tạo lớp `ContractVerifierBase`.
- Chuẩn bị order `ord-100` trong fixture.
- Để generated test gửi request vào Spring MVC và assert kết quả.

Tên package, tên class và đường dẫn chỉ mang tính minh họa. Dự án cần điều chỉnh theo phiên bản Spring Boot/SCC và cấu trúc build thực tế.

## 5. Viết contract HTTP đầu tiên

Một file Groovy DSL có thể đặt tại:

```text
src/test/resources/contracts/orders/get_paid_order.groovy
```

Ví dụ:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "An existing paid order can be retrieved"

    request {
        method GET()
        url "/api/orders/ord-100"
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
            status: "PAID"
        )
    }
}
```

Contract quy định một interaction cụ thể. Plugin sẽ sinh test gửi GET tới đường dẫn tương ứng và kiểm tra status, content type, JSON body theo cấu hình/matching rules.

**Lưu ý:** file contract không tự tạo order trong database. Trước khi generated test gọi URL, môi trường provider cần có order `ord-100`. Đây là lý do phải chuẩn bị fixture.

### Đừng nhầm contract source với generated test

- `get_paid_order.groovy`: source được review và version hóa.
- Java generated test: đầu ra từ công cụ, có thể thay đổi theo phiên bản plugin.
- `ContractVerifierBase.java`: code do dự án viết, thường đặt trong test source.
- Stub mappings: artifact sinh từ contract để consumer mô phỏng provider.

Không chỉnh generated Java để sửa request hoặc assertion; hãy sửa contract source. Không chỉnh generated Java để sửa startup; hãy sửa base class hoặc cấu hình plugin.

## 6. Tạo lớp cơ sở bằng Spring Boot + MockMvc + JUnit 5

Với REST API dùng Spring MVC, một lựa chọn phổ biến là cấu hình generated tests theo **MOCKMVC**. Khi đó test không cần khởi động HTTP server thật trên port TCP. Request đi qua MockMvc vào Spring MVC stack trong test context.

Ví dụ lớp cơ sở:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    classes = OrderProviderApplication.class
)
@AutoConfigureMockMvc
@ActiveProfiles("contract")
public abstract class ContractVerifierBase {

    @Autowired
    protected MockMvc mockMvc;

    @Autowired
    protected OrderContractFixtures fixtures;

    @BeforeEach
    void setUpContractEnvironment() {
        fixtures.reset();
        fixtures.paidOrder("ord-100");
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Ý nghĩa:

1. `@SpringBootTest` tải Spring application context của provider.
2. `@AutoConfigureMockMvc` chuẩn bị MockMvc liên kết với web application context.
3. `@ActiveProfiles("contract")` chọn profile test đã cấu hình; nó không tự tạo file profile.
4. `@Autowired MockMvc` lấy adapter sẽ được generated tests dùng.
5. Fixture helper dọn và tạo order test ổn định.
6. `RestAssuredMockMvc.mockMvc(mockMvc)` gắn adapter mà generated tests trong chế độ MOCKMVC thường dùng.
7. `@BeforeEach` của JUnit 5 chạy trước các test con do SCC sinh.

`OrderProviderApplication` và `OrderContractFixtures` là class do dự án cung cấp, không phải thành phần tự động có sẵn trong SCC. Nếu ứng dụng là Spring MVC controller slice thay vì full Spring Boot context, có thể dùng `@WebMvcTest` với những bean/mock phù hợp, nhưng cần hiểu phạm vi bằng chứng bị thu hẹp.

## 7. Fixture helper nên làm gì?

Lớp cơ sở nên ngắn. Đừng nhét hàng trăm câu lệnh SQL, mock setup và state mutation vào một phương thức `@BeforeEach`. Tách thành một helper có tên diễn đạt ý nghĩa nghiệp vụ.

Ví dụ giao diện:

```java
public interface OrderContractFixtures {
    void reset();
    void paidOrder(String orderId);
    void unpaidOrder(String orderId);
    void cancelableOrder(String orderId);
}
```

Một implementation test có thể ghi order vào database test hoặc adapter fixture. Đối với HTTP request được gửi ở thread khác, dữ liệu setup phải commit trước khi request thực thi.

Trong base class:

```java
@BeforeEach
void setUpContractEnvironment() {
    fixtures.reset();
    fixtures.paidOrder("ord-100");
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

Việc đặt `fixtures.reset()` trước insert giúp giảm nhiễu từ interaction cũ. Nhưng nếu nhiều contract được chạy song song, toàn cục reset có thể xóa dữ liệu của test khác. Khi đó phải cô lập bằng database/schema, tenant namespace hoặc resource IDs riêng theo test.

### Khi nào một fixture chung là không đủ?

Nếu có nhiều contract với states mâu thuẫn — chẳng hạn một test yêu cầu order `ord-100` tồn tại, test khác yêu cầu nó không tồn tại — việc seed cùng một order trước mọi test có thể làm test 404 thất bại.

Có thể:

- Tạo các fixture ID khác nhau theo interaction.
- Tách nhóm generated tests và các base classes riêng.
- Dùng endpoint/helper chuẩn bị trạng thái test được gọi theo quy ước có kiểm soát.
- Sử dụng test data có thể phục hồi về trạng thái chuẩn trước mỗi interaction.

Tránh để generated tests phụ thuộc thứ tự chạy. Không giả định test GET 200 chạy trước GET 404.

## 8. Cấu hình Maven để generated tests kế thừa base class

Một cấu hình Maven plugin minh họa:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.2.0</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.example.orders.contract.ContractVerifierBase
        </baseClassForTests>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
    </configuration>
</plugin>
```

Phiên bản `4.2.0` chỉ là ví dụ của một dòng phát hành SCC; dự án phải dùng phiên bản tương thích với Spring Boot và dependency management thực tế. Tên option, dạng cấu hình và API của generated tests cần được kiểm tra với đúng phiên bản plugin được pin.

Điểm cần hiểu:

- `baseClassForTests`: tên fully qualified class sẽ là parent của generated tests.
- `testFramework`: chọn framework test phù hợp, ở đây là JUnit 5.
- `testMode`: quyết định generated tests sử dụng MockMvc, HTTP thật hoặc một chế độ được hỗ trợ khác.
- `extensions` hoặc các goal/binding plugin: quyết định việc generate được gắn vào Maven lifecycle.

Bên cạnh plugin, test classpath phải có dependency cần thiết cho Spring Boot tests, Spring Cloud Contract verifier và Rest Assured MockMvc adapter theo dependency graph của dự án.

Một tập dependency Maven mang tính minh họa:

```xml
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
```

Cần cấu hình dependency versions/BOM nhất quán. Không thêm trực tiếp các version mâu thuẫn cho JUnit, Rest Assured và SCC chỉ để sửa lỗi compilation tạm thời.

## 9. Cấu hình Gradle: cùng ý tưởng, DSL khác nhau

Với Gradle, Spring Cloud Contract plugin cũng có cấu hình chỉ định base class. Dạng Groovy DSL thường được thể hiện bằng:

```groovy
contracts {
    baseClassForTests = 'com.example.orders.contract.ContractVerifierBase'
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
}
```

Đây là mẫu để giải thích ý tưởng. Cú pháp assignment/property và task names có thể thay đổi giữa các phiên bản SCC Gradle plugin; bản dùng Kotlin DSL có thể cần syntax khác. Hãy dùng tài liệu đúng phiên bản plugin của dự án khi chuyển từ ví dụ sang build file.

Cần bảo đảm:

- Plugin SCC được áp dụng cho đúng module provider.
- Contract source directory đúng.
- `ContractVerifierBase` nằm trong test source set được compile.
- Generated test source directory được thêm vào test compilation.
- JUnit 5 test engine được bật.
- Build chạy generated tests chứ không chỉ sinh source.
- CI fail nếu có generated test thất bại.

**Sai lầm thường gặp:** tác vụ sinh test thành công nhưng tác vụ test không thực sự thực thi generated tests. Khi đó build xanh không phải bằng chứng provider đáp ứng contract.

## 10. Generated test thực sự kế thừa lớp cơ sở như thế nào?

Mã do SCC sinh phụ thuộc phiên bản và DSL, nhưng ý tưởng có thể hình dung:

```java
// MINH HỌA CẤU TRÚC, KHÔNG PHẢI OUTPUT CỐ ĐỊNH CỦA PLUGIN
public class GetPaidOrderTest extends ContractVerifierBase {

    @Test
    void validateGetPaidOrder() {
        // Generated request via the configured HTTP test mode.
        // Generated assertions: status, headers, JSON body.
    }
}
```

Nếu base class được cấu hình đúng:

- Annotations Spring/JUnit 5 trên parent có thể được kế thừa theo cơ chế framework tương ứng.
- `@BeforeEach` trên parent sẽ chạy cho từng test method theo lifecycle JUnit 5.
- MockMvc được gắn trước khi generated test gửi request.
- Fixture đã có trong database/adapter test.
- Generated assertions vẫn được giữ nguyên từ contract source.

**Không nên tự thêm `extends ContractVerifierBase` vào generated file.** Sửa plugin configuration để generator làm đúng từ đầu. Generated source bị build lại có thể ghi đè mọi chỉnh sửa thủ công.

### Điều phải kiểm tra trong generated source

Khi test không chạy, kiểm tra class generated có `extends` đúng fully qualified base class hay không, đang import RestAssured hay RestAssuredMockMvc, có test annotation tương thích với JUnit engine và có được compile trong test source set hay không.

Đây là bước chẩn đoán trong quá trình phát triển; không được dùng việc “generated file trông ổn” để thay cho một lần test chạy thực tế.

## 11. Cơ chế MockMvc và giới hạn của nó

MockMvc gửi request qua Spring MVC framework trong JVM, không qua một socket HTTP thực. Điều này giúp:

- Test nhanh, không cần random TCP port.
- Kiểm tra `@RequestMapping`, `@GetMapping`, path variables và query parameters.
- Kiểm tra validation, exception handlers, JSON serialization.
- Kiểm tra controller/service trong Spring context được tải.
- Cô lập dependency ngoài bằng test configuration.

Nhưng MockMvc không tự kiểm tra:

- TLS termination hoặc reverse proxy production.
- Container networking/service discovery.
- HTTP server socket behavior ở runtime thật.
- Gateway ingress routing ngoài Spring app.
- Load balancer và network policies.

Nếu hợp đồng đi qua gateway hoặc yêu cầu behavior HTTP wire-level cụ thể, có thể cần bài test ở chế độ HTTP thật hoặc integration test riêng.

### Hai cách khởi tạo MockMvc

Cách dùng `@AutoConfigureMockMvc`:

```java
@Autowired
MockMvc mockMvc;

@BeforeEach
void setUp() {
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

Cách dùng `WebApplicationContext`, tùy integration version:

```java
@Autowired
WebApplicationContext context;

@BeforeEach
void setUp() {
    RestAssuredMockMvc.webAppContextSetup(context);
}
```

Không cần áp dụng cả hai cùng lúc. Chọn một cách nhất quán với Spring Boot version, mode của SCC và phạm vi context.

## 12. Chế độ HTTP thật: khi nào cần một base class khác?

Nếu generated tests được cấu hình chạy qua HTTP thật (thường được gọi là **EXPLICIT** trong cấu hình SCC), ứng dụng phải lắng nghe trên port và test client phải trỏ đúng host/port.

Một base class minh họa cho hướng này:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract")
public abstract class HttpContractVerifierBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureHttpClient() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Trong mode này, mã do SCC sinh phải dùng HTTP client tương thích, ví dụ Rest Assured cho HTTP thật. Nếu generator đang sinh `RestAssuredMockMvc` nhưng base class chỉ cấu hình `RestAssured.port`, request có thể không đi tới target mong muốn.

### Chọn mode theo mục tiêu

| Test mode / cách gọi | Mục tiêu | Thiết lập cơ sở |
|---|---|---|
| MockMvc | Spring MVC boundary trong JVM | `@SpringBootTest` hoặc MVC slice; gắn MockMvc |
| HTTP thật | Gửi request qua socket tới server | `RANDOM_PORT`; cấu hình host/port |
| WebTestClient | Stack reactive/WebFlux | Tạo/bind WebTestClient theo cấu hình tương thích |
| JAX-RS client | Boundary theo JAX-RS | Cấu hình ứng dụng và client JAX-RS tương ứng |

Tên test mode và API chính xác do phiên bản SCC hỗ trợ quyết định. Không kết hợp MockMvc setup, reactive mode và HTTP port trong một base class rồi hy vọng generator tự chọn.

## 13. Cấu hình Spring profile riêng cho contract tests

Một profile test, chẳng hạn `contract`, giúp cô lập môi trường provider verification khỏi development hoặc production. Nó có thể chọn:

- Database test hoặc Testcontainers.
- Fake outbound HTTP clients.
- Topic/queue test.
- Cấu hình security test.
- Tắt scheduled jobs không thuộc phạm vi hợp đồng.
- Dùng feature flags cố định.
- Timeout hữu hạn và log correlation ID.

Lớp cơ sở chỉ khai báo:

```java
@ActiveProfiles("contract")
```

Profile phải được chuẩn bị bởi cấu hình dự án. Annotation không tự tạo một test configuration có database/fake thích hợp.

### Tránh phụ thuộc môi trường developer

Một generated test không nên chỉ PASS khi máy developer đang chạy PostgreSQL ở cổng cố định hoặc có credential local. Các dependencies cần được cấp phát và cấu hình tự động trong test lifecycle.

Với Testcontainers, test database có thể được khởi động trước khi Spring context sử dụng datasource. Nếu external service không thuộc boundary đang verify, fake/stub nó. Không dùng endpoint production để lấy dữ liệu test.

## 14. Thiết lập dữ liệu: request phải nhìn thấy fixture

Một lỗi phổ biến: base class seed dữ liệu trong `@BeforeEach` nhưng generated HTTP test không thấy dữ liệu đó.

Các nguyên nhân:

1. Fixture được tạo trong transaction chưa commit.
2. Provider chạy ở thread/process khác.
3. Fixture ghi vào database/schema khác với datasource của ứng dụng.
4. Cache giữ state cũ.
5. Test khác vừa xóa hoặc sửa cùng record.
6. Fixture ID không khớp literal path trong contract.

### MockMvc và transaction

Với MockMvc, request thường chạy trong cùng test process và nhiều thành phần có thể chia sẻ thread/transaction context tùy cách cấu hình. Tuy nhiên, không nên dựa vào một giả định ngầm rằng mọi persistence call đều nhìn thấy fixture. Cần quan sát transaction boundary thực tế và state của datasource.

### HTTP thật và transaction

Với `RANDOM_PORT`, server xử lý request ở thread khác. Transaction mở trong test setup có thể chưa commit nên endpoint không nhìn thấy dữ liệu. Nếu dùng `@Transactional` để rollback toàn bộ test, hãy kiểm tra xem fixture và side effect của request có thực sự nằm trong cùng transaction không; nhiều trường hợp không như vậy.

Giải pháp ổn định:

- Seed qua helper có transaction commit rõ.
- Dùng database container/schema riêng cho test.
- Cleanup sau interaction hoặc recreate dữ liệu mỗi test.
- Tránh cùng ID khi chạy song song.
- Ghi dữ liệu theo version/state đã mô tả trong contract.

Đừng sửa contract thành một response sai chỉ để che fixture setup lỗi.

## 15. Nhiều hợp đồng với nhiều trạng thái: đừng seed một bộ dữ liệu chung quá rộng

Giả sử provider có ba contract:

1. GET order `ord-100` trả 200.
2. GET order `ord-404` trả 404.
3. POST /api/orders tạo order mới với total cụ thể.

Nếu base class seed mọi order và payment state trước mọi test, test 404 có thể vô tình thấy dữ liệu không mong đợi; test POST có thể vướng unique constraint.

Có ba chiến lược:

**A. Fixture độc lập theo ID:** mỗi contract dùng ID riêng và helper dọn đúng phạm vi.

**B. Base class theo nhóm:** contract retrieval và contract creation có setup riêng, được chọn qua mapping từ plugin.

**C. Reset toàn bộ test database/namespace:** dành cho suite nhỏ hoặc container cô lập, chấp nhận chi phí cao hơn.

Không để test phụ thuộc thứ tự; SCC có thể sinh class/method và JUnit có thể chạy theo thứ tự khác khi cấu hình thay đổi.

## 16. Một base class hay nhiều base classes?

Một lớp cơ sở dùng chung phù hợp khi mọi contract dùng cùng HTTP test mode, cùng Spring context và cùng chiến lược fixture.

Nhiều base classes hợp lý khi:

- Nhóm contract API public dùng security filter khác nhóm internal API.
- Một nhóm test dùng MockMvc, nhóm khác dùng HTTP thật.
- Contract của payment workflow cần fake gateway chuyên biệt.
- Một số provider modules trong multi-module build có Spring context khác nhau.
- Có nhóm contract cần fixture/database đặc thù không nên ảnh hưởng nhóm khác.

SCC có các cơ chế cấu hình như `baseClassForTests`, `baseClassMappings` hoặc `packageWithBaseClasses` trong các phiên bản thích hợp để ánh xạ contract tới base class. Cú pháp matcher/mapping cụ thể khác nhau theo build plugin và version.

**Quy tắc thiết kế:** tách base class theo sự khác biệt môi trường thực sự, không tạo mỗi interaction một base class chỉ để giấu fixture lỗi.

### Tên class và package

Nếu plugin cấu hình:

```text
com.example.orders.contract.ContractVerifierBase
```

thì class phải có:

```java
package com.example.orders.contract;

public abstract class ContractVerifierBase {
    // ...
}
```

Tên package, chữ hoa/chữ thường và vị trí test source phải khớp. Một base class chưa được compile hoặc nằm ở module khác không có trên test classpath sẽ làm generated tests không biên dịch.

## 17. Vì sao base class nên là abstract class?

Một base class thường khai báo:

```java
public abstract class ContractVerifierBase {
    // shared test configuration
}
```

Lợi ích:

- Không được coi là một test suite độc lập cần chạy trực tiếp.
- Có thể chứa `@BeforeEach` và protected helper methods.
- Generated class có thể kế thừa mà không phải tạo lại toàn bộ setup.
- Nhóm phân biệt code hạ tầng test với test do generator tạo.

Tuy nhiên, `abstract` **không tự sửa** cách JUnit tìm test. Việc test được thực thi còn phụ thuộc annotation, test engine, generated sources và build configuration. Một base class không abstract vẫn có thể hoạt động trong một số trường hợp, nhưng abstract thể hiện mục đích rõ hơn.

Không đặt `@Test` chung trong base class nếu nó không được thiết kế để chạy cùng tất cả generated subclasses; một test inherited không phù hợp có thể chạy lặp lại nhiều lần.

## 18. JUnit 5 lifecycle và thứ tự setup

Với generated tests chạy JUnit 5, `@BeforeEach` trong superclass được chạy trước các `@BeforeEach` của subclass theo lifecycle của JUnit Jupiter. Điều này giúp các bước khởi tạo chung diễn ra trước method do SCC sinh.

Ví dụ:

```java
public abstract class ContractVerifierBase {

    @BeforeEach
    void commonSetUp() {
        initializeHttpAdapter();
        prepareFixtures();
    }
}
```

Nếu test subclass hoặc custom nested class cũng có setup, phải xác định thứ tự và việc override method.

Một số lưu ý:

- Không override phương thức setup của superclass bằng method cùng signature mà quên gọi `super` nếu framework/lifecycle không chạy phương thức cha như mong muốn.
- Không dùng state mutable static giữa các generated tests chạy song song.
- Không lưu order/entity mutable trong singleton test bean rồi sửa ở nhiều test.
- Cleanup phải an toàn khi test fail giữa chừng.
- Không phụ thuộc thứ tự method do generator sinh.

Test execution có thể chạy song song tùy JUnit/CI configuration. Nếu adapter dùng static configuration của Rest Assured, cần đặc biệt thận trọng với isolation khi nhiều tests thay đổi port/base URI cùng lúc.

## 19. Controller slice hay toàn bộ ứng dụng?

Có thể tạo base class với `@WebMvcTest` thay cho `@SpringBootTest`:

```java
@WebMvcTest(OrderController.class)
@AutoConfigureMockMvc
public abstract class OrderControllerContractBase {
    @Autowired MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Với MVC slice, nhiều bean như service/repository không được tải tự động. Cần cung cấp mocks hoặc test configuration đúng. Nếu mock service trả sẵn object chính xác theo Pact, generated test có thể PASS dù business implementation thật không tạo dữ liệu đó.

### So sánh phạm vi

| Lựa chọn | Kiểm chứng tốt | Không tự kiểm chứng |
|---|---|---|
| `@WebMvcTest` + mock service | Route, controller, JSON serialization, validation trên slice | Service logic, repository, outbound integration |
| `@SpringBootTest` + MockMvc | Controller, service và các bean thật trong context được tải | Socket HTTP, proxy/network production |
| `@SpringBootTest(RANDOM_PORT)` | HTTP server thật và ứng dụng provider | Các thành phần gateway/infrastructure ngoài app nếu không đưa vào test |

Đừng chọn MVC slice chỉ để test chạy nhanh mà không ghi nhận nó đã mock đi behavior consumer phụ thuộc. Base class quyết định mức độ mạnh yếu của bằng chứng provider contract.

## 20. Bảo vệ security và authentication khi chạy generated tests

Nếu API yêu cầu Bearer token, session hoặc role, base class cần chuẩn bị môi trường test để generated requests thực sự đi qua security behavior phù hợp.

Có thể dùng:

- Token test hợp lệ, không chứa secret production.
- Test identity provider/fake JWT decoder theo boundary.
- Cấu hình test user/authority có chủ đích.
- Spring Security test support cho MockMvc.
- Stub external OAuth/JWKS endpoint khi xác minh security adapter.

**Không tắt tất cả security filters một cách mặc định** chỉ để generated tests pass, nếu consumer contract bao gồm behavior 401/403 hoặc authorization headers.

Ví dụ contract yêu cầu:

```http
GET /api/orders/ord-100
Authorization: Bearer test-token
```

Base class phải có cách kiểm soát token được ứng dụng chấp nhận trong test profile. Thêm header trong contract chưa bảo đảm token được Spring Security xử lý đúng.

Cũng cần phân biệt authentication requirement thuộc HTTP contract hay chính sách security hệ thống. Có những trường hợp integration/security tests riêng phù hợp hơn để kiểm tra scope, expiry, JWT signature hoặc fine-grained permissions.

## 21. Cô lập hệ thống ngoài, không mock chính endpoint

Ứng dụng provider có thể phụ thuộc database, Kafka, payment gateway, email service hoặc fraud scoring. Trong provider contract verification, nên giữ các thành phần thuộc boundary cần chứng minh và thay thế dependency không liên quan bằng fake/stub có kiểm soát.

Ví dụ:

- Giữ `OrderController` và `OrderService` thật.
- Dùng test database hoặc Testcontainers cho repository nếu cần kiểm tra persistence.
- Fake outbound payment gateway không liên quan interaction GET order.
- Tắt scheduled background job làm nhiễu dữ liệu.
- Dùng clock giả nếu response phụ thuộc thời gian và contract cần timestamp ổn định.

Sơ đồ:

```mermaid
flowchart LR
    T[Generated contract test] --> M[MockMvc / HTTP target]
    M --> C[Real OrderController]
    C --> S[Real OrderService]
    S --> D[(Isolated test database)]
    S --> O[Outbound port]
    O --> F[Controlled fake dependency]
```

Không mock controller rồi trả JSON khớp contract. Cách đó chỉ chứng minh mock hoạt động, không chứng minh provider implementation đáp ứng consumer expectation.

## 22. Lỗi thường gặp: base class không được tìm thấy

Thông báo compilation có thể tương tự:

```text
cannot find symbol: class ContractVerifierBase
```

Nguyên nhân phổ biến:

- `baseClassForTests` sai fully qualified name.
- Package declaration trong Java không khớp.
- Class nằm ở `src/main/java` hoặc source set khác không phù hợp.
- Multi-module build không có dependency chứa base class.
- Generated tests được compile trước khi base class có trên test classpath.
- Plugin đang lấy cấu hình từ module khác.

Cách điều tra:

1. Xác nhận file base class nằm ở test source hợp lệ.
2. So sánh fully qualified name với plugin configuration.
3. Kiểm tra generated source có `extends` đúng class không.
4. Kiểm tra compile classpath của generated tests.
5. Với multi-module, xác nhận contract source, provider implementation và base class thuộc đúng module.
6. Chạy lại generation/build theo pipeline sau khi sửa cấu hình.

Không sao chép base class vào generated source directory để “sửa nhanh”. Build sau có thể xóa hoặc ghi đè file đó.

## 23. Lỗi thường gặp: generated test chạy nhưng HTTP adapter chưa được khởi tạo

Các biểu hiện:

- Generated test không có MockMvc instance.
- Null pointer ở RestAssuredMockMvc setup.
- Request không tới controller.
- HTTP test client trỏ tới port mặc định sai.
- `Connection refused` khi dùng HTTP thật.
- Cấu hình test mode không khớp client trong generated source.

Chẩn đoán theo trình tự:

1. Xác định plugin đang dùng test mode nào.
2. Mở generated test và xem API gọi request.
3. Nếu dùng MockMvc, xác nhận `@AutoConfigureMockMvc` và adapter init chạy.
4. Nếu dùng HTTP thật, xác nhận random port đã được inject và client trỏ đúng.
5. Xác nhận Spring application context khởi động thành công.
6. Kiểm tra log controller để biết request đã tới endpoint chưa.
7. Nếu có request và response nhưng mismatch, chuyển sang điều tra contract/implementation.

Không sửa sai bằng cách cấu hình cả MockMvc lẫn một port tùy ý. Chọn mode phù hợp và thống nhất plugin với base class.

## 24. Lỗi thường gặp: test pass cục bộ nhưng CI fail

Một số nguyên nhân không phải mismatch contract:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| CI không tìm thấy database | Test dùng hostname local cố định | Dùng container/test database được cấp phát |
| Test fail ngẫu nhiên vì duplicate key | Fixture không reset hoặc dùng ID chung | Cô lập dữ liệu, dọn trước test |
| Generated test compile ở máy này, fail máy khác | Version JUnit/SCC/dependency khác | Pin versions và quản lý BOM |
| Local pass, CI nhận 401 | Security config hoặc test token khác | Cấu hình test auth ổn định |
| Local pass, CI 404 | Context path hoặc route profile khác | Khóa test profile và mapping |
| CI có test nhưng zero assertions executed | Generated tests không được test engine phát hiện | Kiểm tra task/test inclusion |
| MockMvc không thấy converter | MVC slice thiếu configuration | Dùng context phù hợp, nạp converter |
| Response date/time khác | Clock/timezone không cố định | Fake clock, timezone policy |
| Provider nhận null fixture | Transaction chưa commit hoặc datasource khác | Kiểm tra transaction và datasource |
| Test treo ở external API | Không stub dependency, timeout không hữu hạn | Dùng fake/stub, cấu hình timeout |
| Contract JSON mismatch | Provider thực sự đổi schema | Sửa implementation hoặc hợp đồng có kiểm soát |

CI phải báo riêng lỗi build/test infrastructure và mismatch từ generated assertions. Không đánh đồng lỗi thiếu database với thay đổi phá vỡ API.

## 25. Kiểm tra response động và matching rules

Generated test không nên yêu cầu UUID hoặc timestamp có cùng giá trị literal ở mọi lần chạy nếu consumer chỉ phụ thuộc kiểu/định dạng.

Ví dụ response:

```json
{
  "id": "ord-100",
  "status": "PAID",
  "receiptId": "rcp-48239"
}
```

Nếu `receiptId` thay đổi giữa các lần chạy, contract DSL có thể sử dụng matcher dựa trên regex hoặc type để kiểm tra định dạng thay vì giá trị cố định.

Ví dụ ý tưởng trong Groovy DSL:

```groovy
response {
    status OK()
    body(
        id: "ord-100",
        status: "PAID",
        receiptId: "rcp-48239"
    )
    bodyMatchers {
        jsonPath('$.receiptId', byRegex('rcp-[0-9]+'))
    }
}
```

Generated verifier sẽ kiểm tra định dạng theo matcher được cấu hình; stub vẫn cần dữ liệu ví dụ có thể trả cho consumer. Các matcher hỗ trợ và cú pháp có thể khác theo phiên bản SCC, vì vậy cần dùng đúng DSL của dự án.

### Base class không nên “chữa” dynamic response

Không hard-code ở base class một response object y hệt expected contract để test xanh. Nếu dữ liệu có thể thay đổi hợp lệ, sửa matching rule tại contract. Nếu cần dữ liệu xác định, seed fixture hoặc fake clock/ID generator. Mục tiêu là kiểm tra provider thật, không thay thế nó bằng fixture giả của generated test.

## 26. Một ví dụ end-to-end ở mức source và test

Giả sử dự án dùng cấu trúc:

```text
order-provider/
  pom.xml
  src/
    main/
      java/com/example/orders/
        OrderProviderApplication.java
        OrderController.java
        OrderService.java
    test/
      java/com/example/orders/contract/
        ContractVerifierBase.java
        OrderContractFixtures.java
      resources/
        contracts/orders/
          get_paid_order.groovy
```

Luồng chạy:

1. Developer chỉnh `get_paid_order.groovy` khi API contract cần thay đổi.
2. Build plugin sinh `GetPaidOrderTest` hoặc class tương đương.
3. Class được sinh kế thừa `ContractVerifierBase`.
4. JUnit 5 bắt đầu test và chạy setup của base class.
5. Spring Boot context có controller/service thật.
6. MockMvc được gắn vào RestAssuredMockMvc.
7. Fixture tạo order `ord-100`.
8. Generated test thực hiện GET và so khớp response.
9. Build báo PASS hoặc mismatch với thông tin cụ thể.
10. Sau khi provider verification đạt, pipeline có thể sinh/publish stubs JAR theo chính sách.

```mermaid
sequenceDiagram
    participant CI as Build runner
    participant SCC as SCC generator
    participant JT as JUnit generated test
    participant Base as ContractVerifierBase
    participant App as Spring MVC provider
    CI->>SCC: Read contract DSL
    SCC-->>CI: Generate Java test
    CI->>JT: Run JUnit 5
    JT->>Base: Inherited @BeforeEach
    Base->>Base: Seed fixture and attach MockMvc
    JT->>App: GET /api/orders/ord-100
    App-->>JT: 200 JSON response
    JT-->>CI: Generated assertions PASS/FAIL
```

Trong thực tế, framework quản lý lifecycle thay cho việc generated test gọi trực tiếp method setup; sơ đồ trên thể hiện thứ tự logic.

## 27. Kết hợp stub generation với base class

Spring Cloud Contract có thể tạo cả:

- **Provider verification tests**: chạy trong repository provider, dùng base class để khởi động ứng dụng và fixture.
- **Stub mappings/JAR**: dùng bởi consumer repository thông qua Stub Runner hoặc mock HTTP server tương ứng.

Điểm dễ nhầm: **stub không cần lớp cơ sở của provider để khởi chạy**. Consumer tải stubs JAR và Stub Runner dựng mock server từ mappings. Base class là cầu nối cho provider generated tests, không phải thành phần được đóng gói vào stub để consumer dùng.

Nếu provider generated tests PASS nhưng consumer test với stub FAIL, cần xem:

- Consumer có gọi đúng stub URL/port không?
- Stub artifact có đúng version/classifier không?
- Contract source có thay đổi nhưng stub chưa publish không?
- Request consumer gửi có khớp stub mapping không?
- Stub có dữ liệu ví dụ phù hợp với consumer expectations không?

Không tự động kết luận base class sai khi stub test lỗi; đây là hai giai đoạn khác nhau.

## 28. Phân biệt SCC generated provider tests với Pact provider verification

Hai công cụ đều liên quan tới contract testing nhưng có workflow khác.

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Nguồn hợp đồng phổ biến | Contract DSL được quản lý phía provider hoặc nguồn đã cấu hình | Consumer tạo Pact từ consumer tests |
| Tạo provider tests | Plugin sinh Java tests từ DSL | Pact verifier tải Pact và thực thi interactions |
| Base class | Generated test kế thừa base class được cấu hình | Provider verification test cấu hình verifier, target và state handlers |
| State setup | JUnit/Spring fixture, helper hoặc phương thức riêng | Provider states thường dùng `@State` theo Pact |
| Phân phối | Stubs JAR/artifact repository | Pact Broker, Pact content, verification results |
| Bằng chứng triển khai | Generated test results/CI và artifact versioning | Broker Matrix và `can-i-deploy` |

Không dùng `@PactBroker` hoặc `PactVerificationContext` để thay thế cơ chế base class của SCC. Ngược lại, SCC `baseClassForTests` không tự cấu hình selectors hay verification results cho Pact Broker.

Một dự án có thể dùng cả hai khi có lý do rõ ràng, nhưng cần tránh kiểm tra cùng boundary bằng hai nguồn contract mâu thuẫn mà không có policy.

## 29. Khi nào nên tránh quá nhiều logic trong base class?

Một lớp cơ sở lớn hàng nghìn dòng có thể trở thành điểm nghẽn phát triển. Mỗi thay đổi fixture chung có thể khiến hàng loạt generated tests lỗi ngoài dự kiến.

Dấu hiệu cần tách:

- `@BeforeEach` gọi nhiều HTTP API ngoài.
- Setup phụ thuộc vào environment staging.
- Fixture insert hàng trăm records dù mỗi contract chỉ dùng một vài.
- Base class chứa assertions chi tiết của từng interaction.
- Nhiều biến static mutable dùng chung.
- Catch-all exception biến lỗi setup thành response giả.
- Setup tắt security, validation hoặc serialization để tránh lỗi.
- Tất cả generated tests phải chạy tuần tự do data collision.

Giải pháp: giữ base class là **composition root của test environment**, tách fixture helper theo domain và external stubs vào cấu hình riêng. Nếu nhóm contract thật sự cần môi trường khác, dùng base class mapping thay vì tăng số lượng if/else theo tên test.

## 30. Hướng dẫn chẩn đoán khi generated tests thất bại

Nên điều tra theo tầng thay vì sửa bừa contract:

1. **Generation:** plugin có đọc được contract source không? Có sinh test không?
2. **Compilation:** generated test có `extends` đúng base class? Dependency có đủ?
3. **Test discovery:** JUnit engine có chạy generated methods không?
4. **Context startup:** Spring Boot có khởi động được không? Profile/dependency có đúng?
5. **HTTP target:** MockMvc/WebTestClient/RestAssured đã được cấu hình đúng mode?
6. **State setup:** fixture có tồn tại, được commit và truy cập đúng datasource?
7. **Request routing:** endpoint có nhận method/path/header đúng không?
8. **Response comparison:** status, headers, body và matcher có đúng contract không?
9. **Result publication:** CI có giữ report và publish stubs khi phù hợp không?

| Triệu chứng | Nên kiểm tra |
|---|---|
| Không có generated source | Plugin binding, contract path, extension |
| Java compilation error | Base FQCN, dependency, JUnit version |
| Zero tests executed | Test engine, generated source set, include patterns |
| Null MockMvc | Spring annotation và `@BeforeEach` |
| Connection refused | EXPLICIT port/server lifecycle, không phải MockMvc |
| HTTP 404 | Route, context path, fixture/ID |
| HTTP 401 | Auth test setup, filters/token |
| HTTP 500 | Provider exception, database hoặc external dependency |
| HTTP 200 nhưng JSON mismatch | DTO/serializer/business behavior hoặc contract matcher |
| Stub cũ | Publish pipeline, artifact coordinates/cache |
| Local PASS, CI FAIL | Profile, time, resource readiness, test isolation |

Chỉ kết luận breaking contract khi test đã có điều kiện thực thi hợp lệ và mismatch phản ánh implementation không đáp ứng kỳ vọng đã thỏa thuận.

## 31. Đưa generated tests vào CI/CD

Một quy trình provider CI nên có thứ tự:

1. Checkout source commit bất biến.
2. Resolve dependency/plugin versions đã pin.
3. Sinh contract tests từ source DSL.
4. Compile generated test sources cùng base class.
5. Khởi tạo test environment cô lập.
6. Chạy generated tests và ghi report.
7. Fail build nếu generation/compilation/execution không đạt.
8. Đóng gói provider và stubs artifact theo version đã xác định.
9. Publish stubs chỉ sau khi policy verification đạt.
10. Giữ source commit, build URL, contract revision và artifact digest để truy nguyên.

Với Maven, lệnh kiểm thử thường là:

```bash
./mvnw test
```

Với Gradle, có thể dùng:

```bash
./gradlew test
```

Đây là lệnh ví dụ để người học hiểu pipeline, **không phải thao tác thực thi trong bài viết này**. Thực tế phải bảo đảm generation goals/tasks được nối vào lifecycle của công cụ đang dùng; nếu không, `test` có thể chạy mà không có generated contract tests.

CI cần báo tổng số contract tests được sinh và số test đã thực thi. Một build PASS với zero generated tests không chứng minh provider compatibility.

## 32. Checklist trước khi chốt lớp cơ sở

| Câu hỏi | Điều kiện đạt |
|---|---|
| `menuLevel2` đã được triển khai đúng trọng tâm? | Base class phục vụ provider generated tests |
| Contract source được đặt đúng nơi? | SCC plugin nạp đúng đường dẫn |
| Test framework có thống nhất không? | JUnit 5 plugin và engine khớp |
| Test mode có thống nhất không? | MOCKMVC/EXPLICIT/WebFlux mode khớp adapter |
| Base class có fully qualified name đúng không? | Generated class kế thừa và compile |
| Spring context đúng ứng dụng không? | Không chạy nhầm module/provider |
| Test profile có độc lập không? | Không phụ thuộc production URL/credential |
| Request có tới provider implementation thật không? | Controller/serializer/business path cần test còn hoạt động |
| MockMvc/HTTP client đã được gắn chưa? | Setup chạy trước generated method |
| Fixture có tái lập không? | Có reset/namespace/commit phù hợp |
| Các contract có state mâu thuẫn không? | Có fixture chiến lược hoặc base mapping |
| Security có được kiểm chứng phù hợp không? | Không vô tình tắt filter |
| Generated source có được chạy không? | Test count và report khác 0 |
| Mismatch có được phân loại đúng không? | Phân biệt test setup với contract |
| Stub publication có bị gate không? | Chỉ publish artifact đúng policy |
| Bằng chứng có truy nguyên được không? | Build run, commit và contract version rõ |

## 33. Tóm tắt

**Lớp cơ sở là điểm nối giữa generated provider tests và runtime test của provider.** Trong Spring Cloud Contract, plugin đọc contract DSL và sinh test; build configuration chọn framework/mode và tên base class; base class khởi động Spring context, gắn MockMvc hoặc HTTP client thích hợp và chuẩn bị fixture trước khi generated assertions chạy.

Đối với Java/Spring MVC, một mẫu thực dụng là **JUnit 5 + Spring Boot test + `@AutoConfigureMockMvc` + `RestAssuredMockMvc.mockMvc(mockMvc)`**. Khi cần kiểm tra socket HTTP thật, dùng một cấu hình EXPLICIT có server port và HTTP client tương ứng. Dữ liệu phải cô lập, request phải tới implementation cần kiểm tra, và generated tests phải được compile/thực thi trong CI.

Không sửa generated code bằng tay, không mock chính endpoint để ép test xanh, không trộn Pact provider-state model với SCC base-class model, và không xem stub JAR là bằng chứng provider verification. Khi base class, contract source và build pipeline được nối đúng, những bài test sinh tự động mới cung cấp tín hiệu đáng tin về tương thích API trước khi phân phối stub và triển khai provider.
