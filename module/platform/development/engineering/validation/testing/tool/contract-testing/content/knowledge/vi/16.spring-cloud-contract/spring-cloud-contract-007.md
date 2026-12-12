# Vai trò của Contract Verifier và phụ thuộc kiểm thử

Trong Spring Cloud Contract, một file contract mô tả cách ứng dụng giao tiếp với bên ngoài. Nhưng **file contract không tự chạy và cũng không tự chứng minh provider thực hiện đúng điều đã cam kết**. Thành phần biến contract thành kiểm thử có thể thực thi là **Contract Verifier**. Nó đọc các contract, sinh provider tests và đưa những test đó vào vòng đời build để kiểm tra ứng dụng thật.

Để kết quả có ý nghĩa, dự án phải khai báo đúng các **phụ thuộc kiểm thử**: plugin tạo test, thư viện verifier, framework test, Spring context, HTTP test client hoặc message test support và lớp base test cung cấp môi trường chạy. Thiếu một dependency, đặt sai scope hoặc dùng version không tương thích có thể khiến test không được sinh, không compile, không khởi động ứng dụng hoặc chạy qua một adapter khác với production.

Bài học này giải thích vai trò của Contract Verifier, phân biệt plugin với thư viện test runtime, chỉ ra dependency graph trong Java/Spring, hướng dẫn cấu hình Maven và Gradle ở mức minh họa, rồi chỉ cách chẩn đoán lỗi từ giai đoạn sinh test tới thực thi. Nội dung tập trung vào provider-side contract testing của **Spring Cloud Contract** và mối liên hệ với Pact, Pact Broker, Stub Runner trong quy trình kiểm thử hợp đồng.

## 1. Contract Verifier giải quyết vấn đề gì?

Giả sử `order-service` công bố một API để tạo đơn hàng. Contract yêu cầu:

- Request là `POST /api/orders`.
- Body chứa `customerId` và danh sách `items`.
- Khi dữ liệu hợp lệ, provider trả `201 Created`.
- Response chứa `orderId` và trạng thái `CREATED`.

Một file contract có thể mô tả yêu cầu này bằng DSL. Nhưng nếu chỉ lưu file trong Git, nó mới là **một đặc tả**, chưa phải bằng chứng rằng Spring MVC controller, serialization, validation và routing của ứng dụng đáp ứng đặc tả.

Contract Verifier thực hiện cầu nối:

1. Đọc contract do dự án quản lý.
2. Chuyển từng contract thành một test case của provider.
3. Gắn test vào base class/cấu hình test của dự án.
4. Gửi request hoặc kích hoạt message theo contract.
5. Nhận kết quả từ ứng dụng đang chạy trong test context.
6. So khớp status, headers, body hoặc message theo kỳ vọng.
7. Làm build thất bại khi provider không đáp ứng contract, theo cấu hình test.

```mermaid
flowchart TD
    A["Contract DSL trong repository"]
    B["Spring Cloud Contract plugin"]
    C["Contract Verifier sinh provider tests"]
    D["Test source được tạo"]
    E["JUnit/Spring test runtime"]
    F["Ứng dụng provider trong test context"]
    G["HTTP/message thực tế"]
    H{"Kết quả khớp contract?"}
    I["Build PASS"]
    J["Build FAIL"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Có| I
    H -->|Không| J
```

Điểm quan trọng: **Contract Verifier không phải một mock provider để thay ứng dụng thật**. Nó tạo test để gửi yêu cầu tới implementation của provider. Nếu test chỉ gọi một mock do chính test dựng lên, kết quả không chứng minh controller hoặc message producer thực tế tuân thủ contract.

## 2. Contract Verifier, plugin và test framework là ba vai trò khác nhau

Các tên artifact của Spring Cloud Contract dễ gây nhầm vì đều xuất hiện trong phần build. Cần tách:

| Thành phần | Vai trò | Thời điểm sử dụng |
|---|---|---|
| Spring Cloud Contract Maven/Gradle plugin | Tìm contract, sinh test source, tạo stub artifact theo cấu hình | Build/generate phase |
| Contract Verifier test library | Cung cấp API và assertion được test sinh ra sử dụng | Test compile/runtime |
| JUnit Platform/Jupiter hoặc test runner tương ứng | Phát hiện và thực thi test methods | Test execution |
| Spring Boot Test / Spring Test | Khởi tạo application context, web environment, dependency injection | Test execution |
| RestAssured MockMvc hoặc HTTP test client | Gửi request và kiểm tra HTTP response theo adapter được chọn | Test execution |
| Provider base class | Cung cấp setup chung cho các test sinh ra | Test execution |
| Message test support | Kích hoạt và kiểm tra message contract nếu dự án dùng messaging | Test execution |

Plugin và thư viện verifier không thay thế nhau:

- Plugin biết **cách tạo mã kiểm thử** từ contract.
- Verifier library cung cấp **các lớp/method mà mã kiểm thử được sinh ra cần**.
- JUnit và Spring test runtime cung cấp **môi trường chạy mã đó**.
- Base class nối test sinh ra với **ứng dụng provider và adapter thực tế**.

Một cấu hình chỉ thêm plugin nhưng thiếu test dependency có thể sinh source nhưng compile thất bại. Ngược lại, chỉ thêm verifier library mà không cấu hình plugin/generation thì không tự tạo provider tests từ contract files.

## 3. Vòng đời sinh và chạy test

Một build provider thường có các giai đoạn:

```mermaid
flowchart LR
    A["src/test/resources/contracts"]
    B["Generate contract tests"]
    C["generated test sources"]
    D["testCompile"]
    E["test runtime"]
    F["JUnit report"]
    G["Build result"]
    A --> B --> C --> D --> E --> F --> G
```

### Giai đoạn 1 — Contract source

Nhóm duy trì các contract trong thư mục được plugin cấu hình, thường là một thư mục thuộc test resources. Contract có thể được viết bằng Groovy DSL hoặc YAML tùy phiên bản/cấu hình.

Ví dụ đường dẫn minh họa:

```text
src/
  main/
    java/
      com/example/orders/
  test/
    java/
      com/example/orders/contract/
        ContractVerifierBase.java
    resources/
      contracts/
        create-order.groovy
        find-order.groovy
```

Đây là contract source của provider-side Spring Cloud Contract. Không nên nhầm thư mục contract với thư mục Pact JSON mà Pact Broker quản lý.

### Giai đoạn 2 — Generate

Plugin đọc contract và sinh các test methods. Tên class, package, source directory và cấu trúc mã sinh phụ thuộc plugin version và cấu hình.

Các file sinh ra thường là **generated source**; không nên chỉnh sửa thủ công vì lần build sau có thể tạo lại chúng. Hãy sửa contract hoặc base class/template/configuration là nguồn của test.

### Giai đoạn 3 — Compile và execute

Compiler cần thấy verifier API, JUnit và những dependency mà generated tests tham chiếu. Test runner sau đó khởi động provider context, cấu hình request target, chuẩn bị dữ liệu và thực thi assertion.

Nếu generated tests không được đưa vào test source set, hoặc plugin chạy sau giai đoạn compile, test task có thể không tìm thấy chúng. Đây là lỗi build lifecycle, không phải mismatch contract.

### Giai đoạn 4 — Kết quả

- **PASS:** các test đã được sinh và thực thi, provider đáp ứng những contract đã chọn.
- **FAIL:** test không compile, context không khởi động, request thất bại hoặc response/message mismatch.
- **Không có test:** contract không được tìm thấy, plugin không chạy, test source không được đăng ký hoặc runner không phát hiện test.

Không được coi build xanh khi **không có test nào được thực thi** là bằng chứng provider tương thích.

## 4. Contract DSL và provider tests được sinh ra

Một contract Groovy DSL đơn giản:

```groovy
Contract.make {
    description "Create a valid order"

    request {
        method POST()
        url "/api/orders"
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "C-08",
            items: [
                [sku: "KB-42", quantity: 1]
            ]
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: $(consumer(regex(uuid())),
                       producer("f8f0f3a2-4b62-4c31-9b55-6a5c9f5c8e11")),
            status: "CREATED"
        )
    }
}
```

Đây là ví dụ DSL minh họa. Cú pháp matcher, import và cách biểu diễn dynamic values phải khớp phiên bản Spring Cloud Contract đang dùng. Trong thực tế, hãy kiểm tra rằng giá trị producer-side phù hợp kiểu dữ liệu của ứng dụng và consumer-side matcher đủ rộng cho ID được sinh động.

Contract Verifier có thể sinh provider test thể hiện logic tương đương:

```java
// Pseudocode minh họa ý nghĩa của test được sinh.
@Test
void createValidOrder_shouldReturnCreatedOrder() {
    given()
        .contentType("application/json")
        .body("""
            {
              "customerId": "C-08",
              "items": [
                {"sku": "KB-42", "quantity": 1}
              ]
            }
            """)
    .when()
        .post("/api/orders")
    .then()
        .statusCode(201)
        .body("status", equalTo("CREATED"))
        .body("orderId", matchesPattern(UUID_PATTERN));
}
```

Đây **không phải nội dung chính xác mà plugin luôn sinh ra**; nó chỉ biểu diễn hành vi mong muốn. Test source thực tế có thể dùng RestAssured MockMvc, WebTestClient, MockMvc hoặc HTTP target tùy cấu hình.

Điều cần hiểu là Contract Verifier tạo test dựa trên contract; developer không cần tự viết lại cùng một assertion cho mỗi contract. Nhưng nhóm vẫn cần cung cấp **test base và môi trường provider**.

## 5. Vai trò của provider base class

Provider base class là điểm kết nối giữa generated tests và ứng dụng Spring. Nó thường thiết lập:

- Application context hoặc web environment.
- Adapter gửi request: MockMvc, RestAssured MockMvc, WebTestClient hoặc HTTP client.
- Provider states/fixtures cần thiết.
- Các mock bean hoặc dependency test nếu cần.
- Thiết lập message trigger khi dùng contract bất đồng bộ.
- Dọn dẹp dữ liệu để mỗi contract test chạy độc lập.

Ví dụ base class theo hướng MockMvc:

```java
package com.example.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Đây là mẫu dành cho một cấu hình RestAssured MockMvc/JUnit Jupiter cụ thể. Tùy plugin version, generated test framework và base class convention, có thể cần annotation/import hoặc lifecycle khác. Một dự án dùng JUnit 4 không thể sao chép nguyên mẫu JUnit Jupiter này mà không điều chỉnh.

Plugin được cấu hình để các test sinh ra kế thừa class base tương ứng, ví dụ tên class `com.example.orders.contract.ContractVerifierBase`. **Tên class phải khớp cấu hình plugin và package thật**; nếu không, generated test có thể không compile hoặc không tìm được base class.

### Vì sao không đặt mọi thứ trong từng generated test?

Generated tests là output của contract. Nếu phải sửa từng file generated để khởi động Spring context, mỗi lần regenerate sẽ làm mất chỉnh sửa. Base class tập trung setup chung và cho phép contract test được tái tạo từ nguồn.

### Base class không nên che lỗi provider

Nếu base class mock toàn bộ controller và trả đúng response theo contract, test chỉ chứng minh mock của test đúng. Provider contract verification phải đi qua lớp ứng dụng mà nhóm muốn bảo vệ. Mock các hệ thống ngoài boundary có thể hợp lý, nhưng không thay thế endpoint/provider đang được xác minh.

## 6. Phụ thuộc build plugin: vì sao cần khai báo riêng?

Trong Maven hoặc Gradle, plugin là công cụ được build system gọi. Nó thường không tự trở thành dependency mà generated test có thể import.

Một dự án thường cần:

1. Plugin Spring Cloud Contract đúng version để sinh test/stub.
2. Verifier dependency ở test scope.
3. JUnit/test engine và Spring test support.
4. Adapter assertion phù hợp với chế độ test.
5. Các dependency ứng dụng cần để khởi động provider.

Nếu plugin và verifier library lệch version, generated code có thể gọi API không tồn tại trong test classpath.

### Dependency graph

```mermaid
flowchart TD
    PL["Contract plugin"]
    DSL["Contract files"]
    GEN["Generated tests"]
    VER["Contract Verifier library"]
    J["JUnit engine"]
    ST["Spring Boot Test / Spring Test"]
    AD["HTTP adapter / assertion library"]
    APP["Provider application classes"]
    RUN["Executable provider tests"]
    DSL --> PL --> GEN
    GEN --> VER
    GEN --> J
    GEN --> ST
    GEN --> AD
    ST --> APP
    VER --> RUN
    J --> RUN
    AD --> RUN
    APP --> RUN
```

Sơ đồ mô tả quan hệ logic. Dependency thực tế có thể được kéo bắc cầu từ starter hoặc BOM; hãy kiểm tra dependency tree của build thay vì thêm tất cả artifact một cách mù quáng.

## 7. Cấu hình Maven ở mức minh họa

Một cấu hình Maven điển hình cần plugin generate tests và verifier dependency trong test scope. Ví dụ rút gọn:

```xml
<properties>
    <spring-cloud-contract.version>
        YOUR_COMPATIBLE_SCC_VERSION
    </spring-cloud-contract.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>YOUR_COMPATIBLE_SCC_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <baseClassForTests>
                    com.example.orders.contract.ContractVerifierBase
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đây là **khung minh họa**, cần hoàn thiện theo Spring Cloud/Boot release train, JDK và plugin version của dự án. `YOUR_COMPATIBLE_SCC_VERSION` là placeholder; không được để nguyên trong build thực. Cách import BOM và cấu hình execution/goal có thể khác giữa các thế hệ plugin và cấu hình Maven. Hãy dùng đúng tài liệu của phiên bản đã chọn.

### Tại sao verifier dependency ở test scope?

Contract Verifier phục vụ kiểm thử provider trong build, không phải API mà ứng dụng cần để xử lý request production. Đặt dependency trong test scope giúp tránh đưa thư viện test vào runtime artifact.

`spring-boot-starter-test` thường cung cấp Spring Test, JUnit Jupiter và các tiện ích test phổ biến, nhưng không phải mọi adapter mà generated tests cần đều tự có. Nếu cấu hình RestAssured MockMvc hoặc chế độ khác, hãy bảo đảm adapter cần thiết có mặt theo đúng version tương thích.

### Maven plugin và test phase

Plugin phải chạy bước generate trước khi Maven compile/test các generated sources. Nếu execution/extension không được kích hoạt hoặc source directory không được đăng ký đúng, `mvn test` có thể chạy các test tự viết nhưng bỏ qua provider contract tests.

Khi debug, kiểm tra log build xem plugin có:
- Tìm thấy contract files không.
- Sinh test sources không.
- Đưa generated directory vào test compile không.
- Dùng đúng base class không.

Không cần chạy build trong phạm vi bài học này; đây là các điểm cần quan sát khi dự án thực thi quy trình.

## 8. Cấu hình Gradle ở mức minh họa

Gradle cũng cần plugin và test dependencies riêng. Ví dụ Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.cloud.contract' version 'YOUR_COMPATIBLE_SCC_VERSION'
}

dependencies {
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

contracts {
    testFramework = 'JUNIT5'
    baseClassForTests = 'com.example.orders.contract.ContractVerifierBase'
}
```

Đây là khung cấu hình khái niệm; **tên plugin ID, DSL property, test framework option và version phải đối chiếu đúng Gradle plugin release**. Một số cấu hình dự án dùng plugin version qua `pluginManagement`, version catalog hoặc Spring Cloud BOM. Không sao chép placeholder vào build.

### Phân biệt plugin DSL với test runtime

Khối `plugins` áp dụng công cụ build. Khối `dependencies` cung cấp classpath cho ứng dụng/test. Khối `contracts` (nếu plugin version hỗ trợ cú pháp này) định nghĩa cách sinh test, base class và framework.

Nếu plugin chạy nhưng `testCompileJava` không tìm thấy `ContractVerifierBase` hoặc lớp RestAssured, lỗi nằm ở test source/dependency configuration. Nếu compile thành công nhưng test không được JUnit phát hiện, kiểm tra test engine và generated test naming/source set.

### Kotlin DSL

Với `build.gradle.kts`, cú pháp plugin và cấu hình có thể khác về cách truy cập extension. Đừng chuyển nguyên Groovy snippet sang Kotlin DSL rồi giả định nó compile. Tra cứu DSL được plugin version expose và giữ một nguồn version nhất quán.

## 9. Chọn JUnit 4 hay JUnit Jupiter nhất quán

Một dự án Spring Boot có thể sử dụng JUnit Jupiter. Contract Verifier cũng phải sinh test theo framework mà build test task thực thi.

Các thành phần cần đồng bộ:

| Thành phần | Điều cần thống nhất |
|---|---|
| Contract plugin | Có hỗ trợ sinh test cho framework đã chọn không? |
| Generated test annotations | JUnit 4 hay JUnit Jupiter? |
| Test engine | Có engine tương ứng trong test runtime không? |
| Base class | Dùng đúng annotation/lifecycle API của framework |
| Spring test support | Phiên bản tương thích với Spring Boot |
| Gradle/Maven test task | Có kích hoạt đúng runner/engine không? |

Ví dụ một base class JUnit Jupiter dùng `@BeforeEach`; base class JUnit 4 dùng lifecycle khác như `@Before`. Nếu generated tests dùng JUnit 4 nhưng build chỉ có JUnit Jupiter engine, test có thể không được phát hiện hoặc cần cấu hình Vintage engine theo kiến trúc được hỗ trợ.

Không nên thêm cả JUnit 4, Vintage và Jupiter chỉ để “thử cho hết lỗi”. Hãy chọn một framework mục tiêu, kiểm tra plugin version có hỗ trợ và cấu hình đúng engine.

## 10. HTTP adapter: MockMvc, WebTestClient hay HTTP server thật?

Contract Verifier cần gửi request tới provider. Cách gửi request ảnh hưởng những lớp được kiểm tra:

| Adapter/test mode | Đường thực thi | Phù hợp khi |
|---|---|---|
| RestAssured MockMvc | Qua Spring MVC mock web context | Muốn kiểm tra routing/controller/converter/filter phù hợp với MockMvc |
| MockMvc trực tiếp | Qua Spring MVC test infrastructure | Dự án có cấu hình kiểm thử MockMvc |
| WebTestClient | Qua reactive hoặc mock/server mode phù hợp | Provider dùng WebFlux hoặc adapter hỗ trợ |
| HTTP test target trên random port | Qua HTTP server được khởi động thật | Muốn kiểm tra embedded server và HTTP stack rộng hơn |

Không phải adapter nào cũng tương đương. MockMvc có thể không đi qua mọi thành phần mạng/embedded server như request từ bên ngoài. Random port kiểm tra HTTP stack thật hơn nhưng cần quản lý port, startup time và trạng thái dữ liệu.

Ví dụ với Spring Boot random port, base test có thể đặt target theo cách framework/verifier version hỗ trợ. Không được trộn cấu hình `RestAssuredMockMvc` với test được sinh cho HTTP RestAssured mà không xác nhận plugin đang chọn adapter nào.

### Kiểm tra đúng boundary

Nếu mục tiêu là contract giữa consumer và provider qua HTTP, hãy đảm bảo request đi tới đúng controller/API mapping và response serialization. Đừng mock chính controller hoặc trả canned response từ base class. Những dependency ngoài boundary như external payment API có thể được stub có chủ đích để test provider ổn định.

## 11. Provider states và dữ liệu kiểm thử

Contract thường mô tả trạng thái tiền đề:

```groovy
Contract.make {
    description "Find an existing product"

    request {
        method GET()
        url "/api/products/KB-42"
    }

    response {
        status OK()
        body(
            sku: "KB-42",
            available: true
        )
    }
}
```

Trong Spring Cloud Contract, provider state có thể được biểu diễn qua `given`/state setup theo DSL và kết nối với base class hoặc test setup tương ứng. Cơ chế chính xác tùy phiên bản và loại contract.

Một cách tổ chức fixture trong base test:

```java
@SpringBootTest
public abstract class ContractVerifierBase {

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void resetFixture() {
        fixture.resetContractData();
    }

    public void productExists(String sku) {
        fixture.insertProduct(sku, true);
    }
}
```

Các kiểu và phương thức của `ProductFixture` là fixture do dự án tự viết; nó không tự động liên kết với provider state nếu contract/plugin chưa được cấu hình gọi đúng phương thức.

Nguyên tắc:

- Mỗi contract test phải có dữ liệu đủ để chạy độc lập.
- Setup cần có khả năng lặp lại.
- Không phụ thuộc test trước đã tạo record.
- Dữ liệu phải được commit trước HTTP request nếu request chạy trên thread khác.
- Cleanup chỉ tác động phạm vi test.
- Không sử dụng dữ liệu production.

Contract Verifier sinh assertion; nó không tự bảo đảm fixture đúng nghiệp vụ hoặc không gây side effect chéo.

## 12. Dependency của test có thể bị thiếu ở đâu?

### 12.1. Thiếu plugin

Biểu hiện: contract files tồn tại nhưng không có generated tests.

Nguyên nhân có thể:
- Plugin không được apply.
- Plugin version không tương thích với build tool.
- Goal/task generate chưa được nối vào lifecycle.
- Contract directory sai hoặc không chứa file theo pattern plugin nhận diện.

### 12.2. Thiếu verifier test dependency

Biểu hiện: generated source tồn tại nhưng compile báo không tìm thấy package/class Contract Verifier.

Nguyên nhân:
- Chỉ khai báo plugin, quên dependency test runtime.
- Dependency đặt nhầm scope hoặc Gradle configuration.
- Version plugin và verifier library lệch nhau.

### 12.3. Thiếu JUnit engine

Biểu hiện: test source compile nhưng test report không có generated tests.

Nguyên nhân:
- Annotation framework không khớp engine.
- Test task chỉ chạy JUnit Platform nhưng generated tests theo runner khác.
- Test naming/source set không được nhận diện.

### 12.4. Thiếu Spring Test

Biểu hiện: test compile nhưng không khởi động context, không inject được bean hoặc không tìm thấy application configuration.

Nguyên nhân:
- Thiếu Spring Boot Test/Spring Test.
- Base class không nằm trong test source.
- Package scan hoặc cấu hình context sai.
- Test profile thiếu property/datasource cần thiết.

### 12.5. Thiếu HTTP adapter

Biểu hiện: generated test gọi API như RestAssured nhưng không tìm thấy class/method, hoặc test target không được khởi tạo.

Nguyên nhân:
- Chọn MockMvc nhưng thiếu RestAssured MockMvc adapter.
- Chọn WebTestClient nhưng thiếu dependency tương ứng.
- Adapter version không tương thích Spring/Boot.
- Base class setup dùng API khác với generated test.

### 12.6. Thiếu dependency ứng dụng hoặc cấu hình runtime

Biểu hiện: context startup fail, bean không được tạo, datasource hoặc serializer không hoạt động.

Nguyên nhân:
- Test profile không cung cấp datasource.
- Thiếu driver/test database.
- Thiếu configuration properties.
- External client không có test stub.
- Secret production bị yêu cầu trong môi trường test.

Không nên giải quyết bằng cách đưa mọi dependency vào `implementation` hoặc runtime scope. Hãy xác định **lớp nào thực sự cần classpath**.

## 13. Phân biệt compile dependency, test dependency và plugin dependency

Một bảng đơn giản:

| Loại | Ví dụ | Có nên nằm trong production artifact? |
|---|---|---|
| Application dependency | Spring MVC, Jackson, business libraries | Có nếu ứng dụng cần ở runtime |
| Test dependency | Spring Boot Test, JUnit, verifier, RestAssured | Thường không |
| Build plugin | Spring Cloud Contract Maven/Gradle plugin | Không phải runtime library |
| Generated source | Provider test source do plugin tạo | Không |
| Stub artifact | Stub được publish cho consumer test | Là test artifact, không phải provider runtime code |

Đưa Contract Verifier vào `implementation` chỉ vì compile error có thể làm thư viện test lọt vào application runtime. Ngược lại, đặt thư viện cần cho generated tests ở compile-only hoặc scope không có trong test runtime có thể khiến test chạy không tìm thấy class.

**Quy tắc:** plugin phục vụ build; verifier/framework/adapter phục vụ test classpath; application dependencies phục vụ implementation mà test khởi động.

## 14. Kiểm soát version và BOM

Spring Boot, Spring Cloud release train, Spring Cloud Contract, JUnit và RestAssured có quan hệ tương thích. Việc chọn version ngẫu nhiên cho từng artifact dễ tạo lỗi binary/API.

Một nguyên tắc quản lý:

1. Chọn Spring Boot version theo nền tảng ứng dụng.
2. Chọn Spring Cloud release train tương thích với Boot version đó.
3. Dùng Spring Cloud Contract version thuộc release train hoặc version được dự án chủ động quản lý.
4. Giữ plugin và verifier dependencies cùng một dòng/version phù hợp.
5. Kiểm tra JDK và build tool version được hỗ trợ.
6. Chỉ override một dependency bắc cầu khi biết lý do và đã kiểm tra compatibility.

Nếu dùng BOM, nó có thể quản lý dependency versions trong dependency graph. Nhưng **plugin version không phải lúc nào cũng được BOM quản lý**; Maven plugin và Gradle plugin có cơ chế khai báo riêng. Kiểm tra plugin version độc lập.

Ví dụ khái niệm:

```text
Spring Boot baseline
       |
       +-- compatible Spring Cloud release train
                    |
                    +-- Spring Cloud Contract plugin version
                    +-- Spring Cloud Contract verifier dependency

JUnit + Spring Test + HTTP adapter
       |
       +-- must be compatible with selected test framework
```

Không nên sao chép version từ bài blog cũ mà không kiểm tra Boot/JDK hiện tại. Một lỗi `NoSuchMethodError` thường là dấu hiệu các thư viện cùng package nhưng khác binary API/version đã lọt vào classpath.

## 15. Consumer-side test và Stub Runner có dependency khác provider verifier

Provider-side Contract Verifier tạo và chạy tests cho provider. Consumer-side test thường dùng **stub** để kiểm tra client của consumer mà không phụ thuộc provider đang chạy.

Spring Cloud Contract cung cấp Stub Runner để tải/chạy stub artifacts. Một cấu hình test consumer minh họa:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:+:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCatalogClientTest {
    // Gọi HTTP client thật của order-service tới stub server.
}
```

Đây là ví dụ khái niệm; tọa độ artifact, mode, port và cấu hình annotation phụ thuộc cách publish/download stubs của dự án. Consumer test cần dependency Stub Runner phù hợp; **không phải chỉ thêm Contract Verifier provider library**.

Phân biệt:

| Provider build | Consumer build |
|---|---|
| Đọc contract DSL | Đọc stub artifact |
| Sinh provider tests | Khởi chạy stub server |
| Kiểm tra implementation provider | Kiểm tra client consumer |
| Cần verifier/test framework/base class | Cần Stub Runner/test framework/client |
| Có thể đóng gói/publish stubs | Dùng stubs để kiểm tra consumer |

Đây là hai đường kiểm thử bổ sung nhau. Một provider test PASS không chứng minh consumer HTTP client xử lý mọi lỗi đúng; một consumer test với stub không chứng minh provider implementation thật đáp ứng contract.

## 16. Message contract cũng cần verifier và test dependencies phù hợp

Spring Cloud Contract hỗ trợ contract cho messaging. Khi provider tạo message, generated test cần một cơ chế kích hoạt producer và quan sát message được phát. Test base/trigger method có thể kết nối với Spring messaging abstraction hoặc broker test infrastructure tùy kiến trúc.

Ví dụ contract minh họa:

```groovy
Contract.make {
    description "Publish OrderPlaced event"
    label "orderPlaced"

    input {
        triggeredBy("publishOrderPlaced()")
    }

    outputMessage {
        sentTo("orders.events")
        body(
            eventType: "OrderPlaced",
            orderId: "ORD-201",
            schemaVersion: 1
        )
    }
}
```

Để generated test chạy, dự án cần:
- Provider contract plugin/verifier.
- Message test support tương ứng.
- Trigger method có thể gọi được trong test context.
- Cơ chế quan sát output message.
- Serializer/metadata setup phù hợp.
- Nếu cần broker thật, test container hoặc broker test environment được cấu hình riêng.

Đoạn DSL không tự khởi chạy Kafka hay chứng minh delivery/retry. Nếu chỉ test message factory hoặc output channel trong process, kết quả có phạm vi đó; routing, partition key, consumer group, retry, DLQ và idempotency cần integration tests bổ sung.

## 17. Những lỗi khiến generated tests chạy sai môi trường

### Contract directory sai

Plugin chạy nhưng không tìm thấy contract. Kiểm tra cấu hình source directory, file extension và cách plugin version nhận diện Groovy/YAML contracts.

### Base class không được liên kết

Generated tests kế thừa class sai package hoặc class không public/không nằm trong test classpath. Kiểm tra cấu hình base class và source set.

### Spring profile không đầy đủ

Test context yêu cầu cấu hình production như database URL, OAuth secret hoặc external service. Tạo test profile riêng và stub dependency ngoài boundary; không nhúng secret production.

### Request target không trỏ tới provider cần kiểm tra

MockMvc context hoặc HTTP port sai có thể gửi request tới một adapter/mock khác. Xác nhận generated tests thực sự đi qua application boundary cần bảo vệ.

### Fixture phụ thuộc thứ tự

Contract A tạo record mà contract B dùng lại. Khi test chạy riêng hoặc song song, B fail. Mỗi contract state cần chuẩn bị dữ liệu độc lập và có thể tái lập.

### Serializer khác nhau giữa test và production

Provider test tạo object nhưng không dùng serializer/configuration thật, trong khi production đổi naming strategy hoặc custom module. Test nên đi qua cùng serialization boundary hoặc xác minh wire representation phù hợp.

## 18. Chẩn đoán theo từng giai đoạn build

Thay vì thêm dependency ngẫu nhiên, xác định lỗi xảy ra ở đâu:

| Giai đoạn | Dấu hiệu | Câu hỏi đầu tiên |
|---|---|---|
| Plugin application | Không có task/goal Contract Verifier | Plugin đã apply và version tương thích chưa? |
| Contract discovery | Không có test được sinh | Contract directory/pattern/format đúng không? |
| Test generation | Lỗi parse DSL hoặc state | Contract syntax/matcher có hợp lệ không? |
| Test source registration | Generated file tồn tại nhưng compiler bỏ qua | Plugin có đăng ký generated source set không? |
| Test compile | Không tìm thấy class/method | Verifier/JUnit/adapter dependency có đúng scope/version không? |
| Context startup | Bean/configuration/database fail | Spring Test, profile, application config có đủ không? |
| Request/message execution | 404/500/timeout hoặc không có output | Target, provider state, trigger, test fixture đúng không? |
| Matching | Status/header/body/message khác | Implementation có đáp ứng contract không? |
| Test discovery | Compile xong nhưng report không có tests | Runner/engine/naming/lifecycle có khớp không? |
| CI publication | Test PASS nhưng không có stub/result mong đợi | Publish task, credentials và artifact coordinates có đúng không? |

### Khi nào lỗi là dependency, khi nào là behavior?

- `ClassNotFoundException`, `NoClassDefFoundError`: nghiêng về classpath/scope.
- `NoSuchMethodError`: thường là binary version mismatch hoặc dependency conflict.
- `UnsupportedClassVersionError`: JDK compile/runtime không tương thích.
- `Failed to load ApplicationContext`: cấu hình Spring/test profile/bean dependency.
- HTTP 404/500: có thể là routing, provider state, application behavior hoặc test target.
- Assertion mismatch: contract và provider behavior không khớp.
- Test count bằng 0: plugin, source registration, runner hoặc contract discovery.

Đây là dấu hiệu định hướng, không phải kết luận chắc chắn. Đọc stack trace từ lỗi đầu tiên có ý nghĩa và kiểm tra dependency graph trong phạm vi build.

## 19. CI/CD nên coi generated tests là kiểm thử bắt buộc

Một pipeline provider hợp lý:

```mermaid
flowchart TD
    A["Checkout provider source + contracts"]
    B["Resolve plugin and test dependencies"]
    C["Generate Contract Verifier tests"]
    D["Compile generated test sources"]
    E["Start Spring test context"]
    F["Execute provider tests"]
    G{"All expected contracts pass?"}
    H["Package application / stubs"]
    I["Fail build and report mismatch"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I
```

Các guardrail quan trọng:

- Không cho pipeline bỏ qua generation khi contract directory có contract bắt buộc.
- Kiểm tra generated test count hoặc test report để phát hiện zero tests.
- Không dùng `-DskipTests` cho job được coi là provider verification.
- Không nuốt lỗi test bằng cấu hình continue-on-error nếu release phụ thuộc kết quả.
- Gắn artifact và test report với commit/build version.
- Nếu build tạo stub artifact, chỉ publish khi generated tests và các kiểm tra cần thiết đã thành công theo policy.
- Tách unit tests, provider contract tests và integration tests để biết loại bằng chứng nào đang xanh.

Một job có tên `contract-test` nhưng chỉ chạy unit tests không tạo bằng chứng provider contract. Tên stage không thay thế test execution report.

## 20. Contract Verifier và Pact provider verification khác nhau ở đâu?

Cả hai đều có thể kiểm tra provider đáp ứng kỳ vọng consumer, nhưng quy trình nguồn hợp đồng và công cụ khác nhau.

| Khía cạnh | Spring Cloud Contract Verifier | Pact provider verification |
|---|---|---|
| Contract source | Contract DSL thường được provider quản lý | Pact do consumer test tạo và publish |
| Test generation | Plugin sinh provider tests từ DSL | Pact verifier đọc Pact và tạo invocation theo interactions |
| Provider test runtime | JUnit/test framework, Spring base class | Pact JVM provider JUnit integration và target/state |
| Consumer test | Stub Runner/stubs được sinh | Pact mock server/message consumer test |
| Quản lý contract | Repository và artifact/stub publishing theo quy trình dự án | Pact Broker quản lý Pact, versions, verification results |
| Bằng chứng deploy | CI/stub versions và policy phát hành của dự án | Có thể dùng Broker `can-i-deploy` và deployment records |

Không nên coi `spring-cloud-starter-contract-verifier` là dependency thay thế cho Pact JVM provider test. Tương tự, Pact Broker không tự sinh Spring Cloud Contract tests từ Groovy DSL.

Nếu một tổ chức dùng cả hai, cần xác định ranh giới nào dùng công cụ nào và tránh duy trì hai nguồn hợp đồng mâu thuẫn.

## 21. Checklist phụ thuộc kiểm thử

Trước khi bật provider Contract Verifier trong CI, kiểm tra:

- [ ] Spring Cloud Contract plugin được apply đúng build system.
- [ ] Plugin version tương thích với Spring Boot, Spring Cloud, JDK và Maven/Gradle.
- [ ] Contract directory và định dạng file được plugin nhận diện.
- [ ] Generated tests được tạo trước test compilation.
- [ ] Generated source directory được đưa vào test source set.
- [ ] Verifier library có trong test compile/runtime classpath.
- [ ] JUnit framework và engine khớp với generated test annotations.
- [ ] Spring Boot Test/Spring Test có đủ để khởi động provider.
- [ ] HTTP adapter đúng với test mode (MockMvc, WebTestClient, random port...).
- [ ] Provider base class đúng package, tên và lifecycle.
- [ ] Provider states/fixtures được chuẩn bị độc lập, có thể lặp lại.
- [ ] Test profile có datasource/configuration cần thiết mà không dùng secret production.
- [ ] Test thật sự đi qua provider boundary cần bảo vệ.
- [ ] Serializer/headers/message metadata được kiểm tra ở đúng lớp.
- [ ] CI report xác nhận expected generated tests đã được thực thi.
- [ ] Build fail khi provider mismatch; không che lỗi bằng skip/continue-on-error.
- [ ] Stub artifact chỉ được publish theo policy sau khi test thành công.
- [ ] Consumer Stub Runner dependencies được tách khỏi provider verifier dependencies.
- [ ] Version của plugin, verifier và test adapter được quản lý nhất quán.

## 22. Bài tập tình huống

### Tình huống A — Plugin sinh test nhưng compile thất bại

Maven log cho biết generated source không tìm thấy class thuộc Contract Verifier.

**Câu hỏi:** Nên sửa contract DSL hay thêm dependency vào `implementation`?

**Phân tích:** Trước tiên kiểm tra test classpath. Plugin và verifier runtime là hai thành phần khác nhau; thêm verifier dependency ở test scope với version tương thích thường là hướng cần kiểm tra. Không đưa thư viện test vào production runtime chỉ để làm compiler hết lỗi.

### Tình huống B — Test source tồn tại nhưng JUnit report không có test

Contract plugin đã tạo generated Java files, `testCompile` thành công, nhưng test report không liệt kê chúng.

**Phân tích:** Kiểm tra JUnit annotations, test engine, naming convention, generated test source registration và test task configuration. Nếu generated tests dùng framework khác framework được chạy, chúng có thể không được phát hiện.

### Tình huống C — Base class trả response hard-code

Generated test gọi `/api/orders`, nhưng base class dùng mock controller trả response 201 mà không đi qua `OrderController`.

**Phân tích:** Test không xác minh provider implementation thật. Hãy cấu hình MockMvc/WebTestClient/HTTP target để đi qua Spring application boundary cần kiểm tra. Chỉ mock dependency ngoài boundary khi cần kiểm soát môi trường.

### Tình huống D — Contract test chạy được local nhưng fail trên CI

Local có database cũ chứa sẵn customer `C-08`. CI dùng database rỗng nên request trả 404.

**Phân tích:** Provider state/fixture chưa tự chuẩn bị dữ liệu. Contract test phải tạo đủ tiền đề cho interaction, không dựa trên dữ liệu local còn sót. Fixture cần cô lập và commit trước HTTP request.

### Tình huống E — NoSuchMethodError sau nâng Spring Boot

Team nâng Spring Boot nhưng giữ Contract Verifier và RestAssured adapter từ dòng cũ. Generated test compile nhưng runtime báo `NoSuchMethodError`.

**Phân tích:** Nghi ngờ binary incompatibility/version conflict. Đối chiếu Spring Cloud release train, Contract plugin/verifier và adapter versions; kiểm tra dependency graph. Không chữa bằng cách thêm bản trùng lặp của cùng thư viện.

### Tình huống F — Consumer test xanh nhưng provider contract test không chạy

`order-service` dùng Stub Runner và pass. Provider build không có generated Contract Verifier tests.

**Phân tích:** Consumer stub test chứng minh client xử lý stub phù hợp. Nó không tự chứng minh provider implementation đáp ứng contract. Cần cấu hình provider-side plugin/verifier và chạy generated tests trong build provider.

### Tình huống G — Contract Verifier PASS nhưng Kafka message không tới consumer

Provider generated test kiểm tra message body được tạo đúng, nhưng production publish sai topic.

**Phân tích:** Phạm vi test hiện tại xác minh message content/trigger, không chứng minh routing/delivery thực tế. Bổ sung integration test với broker test environment để kiểm tra topic, key, headers, delivery, retry và consumer subscription.

### Tình huống H — Build xanh nhưng không có contract nào được chọn

Một thay đổi cấu hình làm plugin không còn tìm thấy contract directory; test task vẫn chạy unit tests và thành công.

**Phân tích:** Cần guardrail xác nhận số contract/generated tests mong đợi. Không kết luận provider tương thích khi contract generation đã bỏ qua toàn bộ đầu vào.

## Kết luận

**Contract Verifier là thành phần biến contract của Spring Cloud Contract thành provider tests có thể thực thi.** Plugin sinh test; verifier library cung cấp API kiểm tra; JUnit và Spring Test cung cấp môi trường chạy; HTTP/message adapter cùng provider base class nối test với implementation thật.

Để có bằng chứng đáng tin cậy, cần quản lý dependency đúng scope và version, bảo đảm generated tests được compile và thực thi, chuẩn bị provider states độc lập, kiểm tra đúng boundary và phát hiện trường hợp không có test. Consumer Stub Runner, provider Contract Verifier và Pact provider verification có vai trò khác nhau; không thể dùng kết quả của một phía để suy ra phía còn lại đã được kiểm tra. Khi dependency graph và build lifecycle được cấu hình đúng, contract tests mới giúp phát hiện breaking change trước khi các phiên bản Java/Spring được phát hành độc lập.

