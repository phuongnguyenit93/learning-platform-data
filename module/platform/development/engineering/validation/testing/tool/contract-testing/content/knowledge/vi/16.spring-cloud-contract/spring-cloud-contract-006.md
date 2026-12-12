# Cấu hình Spring Cloud Contract Maven plugin

Trong một dự án Java/Spring dùng **Spring Cloud Contract (SCC)**, contract có thể được viết bằng Groovy DSL hoặc YAML, lưu cùng mã nguồn hoặc trong một kho contract riêng. Provider cần biến các contract đó thành **kiểm thử tự động chạy trên implementation thật**, còn consumer cần nhận **stub** để kiểm tra HTTP client mà không phụ thuộc provider đang chạy. `spring-cloud-contract-maven-plugin` là thành phần Maven ở phía producer/provider giúp kết nối các bước này với vòng đời build.

Cấu hình plugin không chỉ là thêm một dependency vào `pom.xml`. Nhóm cần xác định contract nằm ở đâu, test base class nào khởi tạo ứng dụng, framework kiểm thử nào được sinh, test mode nào phù hợp với Spring MVC/WebFlux, thời điểm sinh test và cách đóng gói stub artifact. Những lựa chọn ấy ảnh hưởng trực tiếp đến **mã provider nào được xác minh** và **stub nào được consumer sử dụng**.

Bài này hướng dẫn cấu hình plugin trong Maven theo hướng có thể áp dụng cho hệ thống Java/Spring, giải thích từng thuộc tính quan trọng, cách tổ chức contract nội bộ hoặc contract dependency, cách sinh provider tests và stub, cùng những giới hạn cần kiểm tra theo phiên bản Spring Boot, Spring Cloud Contract và Maven. Mục tiêu là tạo ra chuỗi bằng chứng rõ ràng: **contract có phiên bản → generated test → provider build → stub artifact → consumer test → CI/CD**.

## 1. Plugin nằm ở đâu trong quy trình Spring Cloud Contract?

SCC hỗ trợ một workflow contract testing có hai phía:

- **Provider/producer** sở hữu API và contract, chạy generated tests để chứng minh implementation đáp ứng contract, đồng thời có thể đóng gói stub cho consumer.
- **Consumer** dùng stub do provider phát hành để kiểm tra client và luồng xử lý của mình.
- **Maven plugin** chạy ở phía provider để đọc contract, chuyển đổi chúng và sinh test/stub theo cấu hình.
- **Stub Runner** là thành phần phía consumer dùng để tải hoặc tìm stub artifact và khởi động stub server trong test.

Một luồng tổng quát:

~~~mermaid
flowchart TD
  A["Contract DSL<br/>Groovy hoặc YAML"] --> B["spring-cloud-contract-maven-plugin"]
  B --> C["Convert contract"]
  C --> D["Generate provider tests"]
  D --> E["Maven test / verify"]
  E --> F["Provider implementation được xác minh"]
  C --> G["Generate stub mappings"]
  G --> H["Stub artifact"]
  H --> I["Maven repository"]
  I --> J["Consumer Stub Runner"]
  J --> K["Consumer test với HTTP client thật"]
~~~

Plugin **không tự biến một provider chưa được kiểm tra thành tương thích**. Generated tests phải thực sự chạy và pass. Tương tự, stub được sinh từ contract không tự chứng minh consumer đã gọi client đúng; consumer cần chạy test với stub để kiểm tra request và xử lý response.

### 1.1. Những thành phần cần phân biệt

| Thành phần | Vai trò | Thường được khai báo ở đâu? |
|---|---|---|
| `spring-cloud-contract-maven-plugin` | Convert contract, sinh test và stub | `build/plugins` trong POM provider |
| `spring-cloud-starter-contract-verifier` | Runtime/test support cho generated provider tests | `dependencies`, scope test |
| Contract DSL | Mô tả request/response hoặc message contract | Thư mục contract hoặc artifact riêng |
| Base test class | Khởi động Spring context, cấu hình MockMvc/WebTestClient hoặc test target | `src/test/java` |
| `spring-cloud-starter-contract-stub-runner` | Tải và chạy stub phía consumer test | `dependencies` của consumer, scope test |
| Stub artifact | Mapping mô phỏng provider được tạo từ contract | Maven repository hoặc classpath |
| Maven Surefire/Failsafe | Chạy test theo cấu hình Maven | Maven build lifecycle |

Đừng nhầm plugin với `spring-cloud-starter-contract-verifier`: **plugin điều phối việc sinh mã**, còn verifier dependency cung cấp thành phần cần thiết để generated tests thực thi.

## 2. Chuẩn bị phiên bản trước khi viết POM

SCC phát triển cùng hệ sinh thái Spring. Vì thế, trước khi chọn plugin version, cần xác định:

1. Java runtime và Maven Wrapper đang dùng.
2. Spring Boot version của provider.
3. Spring Cloud release train phù hợp với Spring Boot.
4. Spring Cloud Contract version thuộc release train đó.
5. JUnit version và test engine.
6. Spring MVC hay WebFlux là web stack thực tế.
7. Test mode và generated test API mà plugin version hỗ trợ.

Không nên lấy phiên bản plugin mới nhất một cách độc lập rồi ghép với một Spring Boot cũ. Các phiên bản có thể khác nhau về package, Jakarta namespace, test framework, test mode và cách sinh code.

### 2.1. Quản lý dependency version bằng Spring Cloud BOM

Trong dự án Spring Boot, thường import Spring Cloud BOM để quản lý phiên bản dependency thuộc release train. Ví dụ cấu trúc:

~~~xml
<properties>
    <java.version>21</java.version>
    <spring-boot.version>3.x.y</spring-boot.version>
    <spring-cloud.version>202x.x.x</spring-cloud.version>
    <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Các version ở trên là **placeholder minh họa**, không phải khuyến nghị ghép tùy ý. Chọn release train theo ma trận tương thích chính thức của Spring Cloud với Spring Boot đang dùng. Thuộc tính version cho plugin cần được pin rõ ràng theo bộ SCC tương ứng.

BOM trong `dependencyManagement` chủ yếu quản lý dependency. Không nên mặc định nó sẽ quản lý version của mọi Maven plugin trong `build/plugins`. Với `spring-cloud-contract-maven-plugin`, hãy khai báo version rõ ràng hoặc quản lý tập trung qua `pluginManagement`.

### 2.2. Đừng để dependency verifier và plugin lệch nhau

Một cấu hình dễ gây lỗi là plugin ở một dòng SCC nhưng dependency verifier lại được kéo từ một dòng khác bởi explicit version hoặc transitive dependency. Hệ quả có thể là:

- Generated test gọi API không tồn tại trong test classpath.
- Annotation hoặc package đã thay đổi.
- Generated source dùng JUnit 5 nhưng Surefire không có JUnit Platform provider phù hợp.
- Stub format và runtime consumer không tương thích.
- Build pass ở máy local nhờ dependency cache nhưng CI resolve dependency khác.

Nên dùng cùng một nguồn version management cho các dependency SCC, pin plugin version tương thích và kiểm tra dependency tree khi có xung đột. Không đặt một version cụ thể trong mọi ví dụ rồi áp dụng nguyên xi cho tất cả Spring Boot releases.

## 3. Khai báo dependency cho provider

Provider cần dependency hỗ trợ generated contract verification trong test scope. Ví dụ:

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
~~~

`spring-boot-starter-test` thường cung cấp Spring Test, JUnit và assertion/test utilities theo dependency management của Boot. `spring-cloud-starter-contract-verifier` cung cấp các thư viện cần cho generated provider tests.

Nếu dùng JUnit 5, phải bảo đảm generated test framework và test engine trong classpath nhất quán. Tránh thêm JUnit 4 runner chỉ vì một ví dụ base class cũ dùng `@RunWith`. Một số cấu hình legacy có thể cần thay đổi test framework hoặc base class khi chuyển sang JUnit Jupiter.

Với dự án chỉ tạo stub artifact nhưng không chạy generated tests trong module đó, dependencies có thể khác; tuy nhiên, nếu mục tiêu là chứng minh provider implementation đáp ứng contract, phải có verifier test runtime.

## 4. Cấu hình plugin cơ bản trong pom.xml

Một cấu hình nền tảng cho provider có thể trông như sau:

~~~xml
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

                <basePackageForTests>
                    com.acme.orders.contract
                </basePackageForTests>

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

Đây là cấu hình khung; version, test mode và các option phải phù hợp với phiên bản SCC thực tế. `extensions` cho phép plugin tham gia vào Maven lifecycle theo cơ chế mà phiên bản plugin cung cấp. Khi dùng extension/lifecycle binding, cần xem plugin đã tự gắn goal nào để tránh cấu hình execution trùng lặp.

Một cách khác là khai báo `executions` và các goal rõ ràng thay vì dựa vào lifecycle extension. Không nên trộn cả hai cách mà không hiểu thứ tự thực thi, nếu không contract có thể bị convert hoặc generate nhiều lần.

### 4.1. Ý nghĩa từng thuộc tính

| Thuộc tính | Mục đích | Lưu ý |
|---|---|---|
| `groupId` / `artifactId` | Xác định Maven plugin | Dùng đúng tọa độ của Spring Cloud Contract |
| `version` | Pin plugin version | Phải tương thích với Spring Boot/Cloud và verifier dependency |
| `extensions` | Đăng ký lifecycle extension của plugin | Có thể làm thay đổi goal/lifecycle binding |
| `contractsDirectory` | Thư mục chứa contract source | Đường dẫn cần tồn tại và được quản lý trong repository |
| `basePackageForTests` | Package gốc cho generated tests | Tránh package quá rộng hoặc trùng mã test |
| `baseClassForTests` | Base class cho generated tests | Base class phải nằm trong test source và được compile |
| `testFramework` | Framework test được sinh | Ví dụ JUnit 5 nếu version plugin hỗ trợ |
| `testMode` | Cách generated test gọi provider | Chọn theo Spring MVC/WebFlux và test boundary |

Plugin có nhiều thuộc tính khác; chỉ khai báo khi dự án cần. Không nên copy toàn bộ cấu hình từ một dự án khác vì một số thuộc tính có thể đã đổi hoặc không có ở version hiện tại.

## 5. Tổ chức contract directory

Nếu provider sở hữu contract, cách tổ chức thường gặp:

~~~text
order-service/
├── pom.xml
├── src/
│   ├── main/java/com/acme/orders/
│   │   ├── api/
│   │   ├── application/
│   │   └── domain/
│   └── test/
│       ├── java/com/acme/orders/contract/
│       │   └── BaseContractTest.java
│       └── resources/
│           └── contracts/
│               ├── order/
│               │   ├── get-paid-order.groovy
│               │   └── create-order.groovy
│               └── payment/
│                   └── capture-payment.groovy
└── target/
    └── generated-test-sources/
~~~

Thư mục mặc định của dự án cần khớp với `contractsDirectory`. Không nên đặt contract trong `src/main/resources` nếu mục tiêu là test-only và cấu hình plugin đang đọc từ test resources.

Mỗi contract cần mô tả một tương tác có ý nghĩa. Tên file nên thể hiện hành vi, chẳng hạn `get-paid-order.groovy`, thay vì `test1.groovy`. Tổ chức theo domain/resource giúp provider tìm được contract và generated test tương ứng.

### 5.1. Contract Groovy minh họa

Ví dụ một contract HTTP:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Read a paid order"

    request {
        method GET()
        url "/v1/orders/ORD-42"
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
            orderId: $(consumer(regex('[A-Z0-9-]+')), producer('ORD-42')),
            status: 'PAID',
            totalCents: $(consumer(regex(number())), producer(125000))
        )
    }
}
~~~

Đây là ví dụ minh họa DSL; cú pháp matcher cụ thể và cách sinh test/stub cần đối chiếu với SCC version đang dùng. Ý nghĩa thiết kế:

- Request yêu cầu `GET /v1/orders/ORD-42`.
- Response phải là HTTP 200 và JSON.
- `orderId` có matcher cho giá trị consumer có thể chấp nhận, đồng thời có ví dụ phía provider.
- `status` được ràng buộc với giá trị nghiệp vụ `PAID`.
- `totalCents` cần biểu diễn một kiểu số phù hợp với dữ liệu API.

Contract không nên khóa những giá trị ngẫu nhiên nếu consumer chỉ cần kiểu dữ liệu; nhưng cũng không được nới matcher quá rộng nếu consumer phụ thuộc vào một enum/trạng thái cụ thể.

## 6. Base class cho generated provider tests

Generated tests cần biết cách khởi động và gọi provider. Base class là nơi nhóm cấu hình Spring context và test client phù hợp.

Ví dụ với Spring MVC và MockMvc:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest
public abstract class BaseContractTest {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
~~~

Đây là base class mẫu. Dự án cần các dependency tương ứng, cấu hình test application context và các bean thực tế. Nếu muốn test qua Spring MVC MockMvc, cấu hình plugin `testMode` phải tương thích với cách generated test gọi request.

### 6.1. Base class có provider state

Contract có thể yêu cầu một trạng thái trước khi test chạy. Provider cần chuẩn bị fixture trong base class hoặc state setup tương ứng mà generated test framework hỗ trợ. Ví dụ ý tưởng:

~~~java
@SpringBootTest
public abstract class BaseContractTest {

    @Autowired
    OrderTestFixture fixture;

    @BeforeEach
    void setup() {
        fixture.reset();
    }

    public void orderIsPaid() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }
}
~~~

Tên method state thực tế được sinh từ contract và convention của SCC; phải kiểm tra generated test source để xác định chính xác method nào được gọi. Không nên đoán tên Java method dựa trên chuỗi `given` mà không xem quy tắc chuyển đổi của version plugin.

Một nguyên tắc quan trọng: **base class phải chuẩn bị dữ liệu nhìn thấy được từ request đang được test**. Nếu generated tests chạy HTTP server thật trên một thread khác, transaction test chưa commit có thể khiến request không nhìn thấy fixture. Dùng dữ liệu cô lập và transaction có lifecycle rõ ràng.

## 7. Chọn testMode theo web stack và phạm vi cần xác minh

Plugin có thể sinh provider tests theo các test mode mà phiên bản SCC hỗ trợ. Những lựa chọn thường gặp trong hệ Spring gồm MockMvc và WebTestClient; một số integration/version có các mode khác. Không suy ra mọi mode có sẵn trên mọi release.

| Test mode | Thường phù hợp | Ranh giới kiểm tra |
|---|---|---|
| `MOCKMVC` | Spring MVC/Servlet application | Request đi qua MVC test infrastructure, không nhất thiết mở socket |
| `WEBTESTCLIENT` | WebFlux hoặc cách test reactive được SCC version hỗ trợ | WebTestClient thực hiện request theo mode được cấu hình |
| `EXPLICIT` hoặc mode mở rộng tương ứng | Dự án tự cấu hình test client trong base class | Cần hiểu rõ generated test contract và base class |
| Các mode khác theo version | Tùy integration cụ thể | Đọc tài liệu đúng version trước khi cấu hình |

Nếu mục tiêu là kiểm tra **HTTP server thật và cổng động**, cần xác định SCC version/test mode có hỗ trợ cách đó và base class khởi động ứng dụng phù hợp. Không được mặc định `MOCKMVC` tương đương HTTP socket thật.

Với WebFlux, WebTestClient có thể được bind in-memory hoặc tới server thật tùy cấu hình. Tên test mode không tự chứng minh transport nào đang được kiểm tra. Hãy đọc base class và generated test để biết test đi qua handler in-memory hay HTTP endpoint thật.

### 7.1. Tránh cấu hình test mode và base class mâu thuẫn

Ví dụ plugin được đặt `MOCKMVC` nhưng base class chỉ cấu hình WebTestClient có thể khiến generated code gọi API không tương ứng. Ngược lại, cấu hình `WEBTESTCLIENT` trong ứng dụng chỉ có Spring MVC có thể không có bean/context reactive phù hợp.

Khi gặp lỗi compile hoặc runtime, kiểm tra theo thứ tự:

1. Plugin version có hỗ trợ test mode không?
2. Generated source gọi API nào?
3. Base class có cấu hình đúng test client không?
4. ApplicationContext có web stack tương ứng không?
5. Test dependency có chứa adapter cần thiết không?

## 8. Các thuộc tính quan trọng nên cấu hình có chủ đích

Ngoài bốn thuộc tính nền tảng, có những lựa chọn thường cần khi dự án mở rộng.

### 8.1. contractsDirectory

Đây là nguồn contract local. Có thể dùng đường dẫn tuyệt đối hoặc đường dẫn tương đối với project. Nên để contract nằm trong repository và được review như mã nguồn.

Nếu nhiều module dùng chung contract, tránh mỗi module tự trỏ tới một thư mục không có version. Dùng một nguồn contract có quản lý release hoặc một artifact dependency được pin.

### 8.2. baseClassForTests và packageWithBaseClasses

`baseClassForTests` chỉ định một base class mặc định. Nếu nhiều nhóm contract cần cấu hình khác nhau, có thể dùng cơ chế mapping package/base class được plugin version hỗ trợ, chẳng hạn package mapping.

Ví dụ cấu trúc:

~~~text
com.acme.orders.contract
  -> OrderBaseContractTest

com.acme.payments.contract
  -> PaymentBaseContractTest
~~~

Điều này giúp mỗi nhóm có fixture/security/configuration riêng. Không nên đặt một base class khổng lồ chứa mọi test state cho cả hệ thống; điều đó khiến contract độc lập nhưng test setup lại phụ thuộc lẫn nhau.

### 8.3. testFramework

Chọn framework generated test phù hợp với test engine trong Maven. Nếu dự án dùng JUnit 5, cấu hình `JUNIT5` theo plugin version tương ứng và bảo đảm Surefire hỗ trợ JUnit Platform.

Nếu vẫn có JUnit 4 tests, có thể chạy song song trong một số cấu hình, nhưng cần tránh import annotation hoặc runner không tương thích giữa hai thế hệ. Đừng chỉ đổi tên framework trong POM mà không cập nhật base class.

### 8.4. contractsDirectory và contractDependency

Contract có thể nằm trong cùng repository hoặc được cung cấp qua Maven artifact riêng.

- **Local contracts:** dễ review cùng provider code; cấu hình `contractsDirectory`.
- **External contract artifact:** phù hợp khi contract được quản lý độc lập và phát hành có version; plugin có thể được cấu hình để lấy contract dependency/path theo khả năng version.

Ví dụ cấu hình khái niệm:

~~~xml
<configuration>
    <contractDependency>
        <groupId>com.acme.contracts</groupId>
        <artifactId>order-service-contracts</artifactId>
        <version>2.4.0</version>
    </contractDependency>
    <contractsPath>contracts/order</contractsPath>
</configuration>
~~~

Đây là cấu trúc minh họa; tên/thành phần cấu hình chính xác phải được kiểm tra trong plugin version. Không nên đoán classifier hoặc cách đóng gói contract source artifact nếu repository của tổ chức có convention riêng.

**Điểm bắt buộc:** pin contract dependency version. Không dùng version mutable như `LATEST` hoặc snapshot bị ghi đè nếu cần tái tạo chính xác provider verification.

### 8.5. failOnNoContracts

Một số version hỗ trợ tùy chọn quy định build xử lý thế nào khi không tìm thấy contract. Nếu module được kỳ vọng phải có contract, cấu hình fail khi không có contract giúp tránh một build “xanh” nhưng thực tế không chạy generated tests.

Nếu module chỉ có nhiệm vụ phụ hoặc contract optional, chính sách có thể khác. Cần ghi rõ lý do. **Không có contract được chọn không đồng nghĩa contract đã pass.**

### 8.6. generated test source và output directory

Plugin tạo source trong thư mục build, không nên chỉnh sửa generated test thủ công. Khi cần debug:

- Đọc generated source để biết contract được chuyển thành assertion nào.
- Sửa contract hoặc base class là nguồn có thẩm quyền.
- Chạy lại goal convert/generate tests.
- Không commit generated files nếu chính sách project không yêu cầu.
- Dọn output cũ theo lifecycle build khi đổi contract hoặc plugin version.

Tên thư mục output và thuộc tính tùy biến có thể thay đổi theo phiên bản. Dùng đường dẫn thực do plugin báo trong build output, không hard-code giả định vào CI.

## 9. Goals và Maven lifecycle

Plugin có các goal để xử lý contract và sinh artifact. Các goal thường gặp gồm:

| Goal | Mục đích khái quát |
|---|---|
| `convert` | Đọc và chuyển đổi contract source sang biểu diễn nội bộ phù hợp |
| `generateTests` | Sinh provider tests từ contract |
| `generateStubs` | Sinh stub mappings/artifact để consumer sử dụng |
| Các goal publish/push theo plugin version | Phát hành stub hoặc đồng bộ theo workflow được cấu hình |

Tên goal, phase mặc định và lifecycle binding cần đối chiếu với version plugin đang dùng. Không phải dự án nào cũng cần tự gọi từng goal; khi bật `extensions`, plugin có thể đăng ký lifecycle integration.

### 9.1. Dùng lifecycle extension

Cấu hình `extensions` giúp plugin tham gia Maven lifecycle. Một build kiểu:

~~~bash
./mvnw clean verify
~~~

có thể thực hiện các bước convert/generate/test theo lifecycle binding của plugin. Tuy nhiên, chỉ khi plugin và POM được cấu hình đúng. Hãy kiểm tra build log để xác nhận generated tests đã được tạo và thực thi, thay vì giả định lệnh `verify` luôn có đủ mọi goal.

### 9.2. Gọi goal tường minh

Trong một số dự án, nhóm muốn gọi goal tường minh hoặc debug riêng:

~~~bash
./mvnw spring-cloud-contract:convert
./mvnw spring-cloud-contract:generateTests
./mvnw test
~~~

Cú pháp này minh họa tên plugin prefix và goal; Maven cần resolve đúng plugin/version. Nếu plugin đã gắn goal qua extension/lifecycle, chạy tường minh thêm lần nữa có thể tạo công việc trùng. Kiểm tra effective POM và build log trước khi phối hợp hai cách.

### 9.3. Thứ tự quan trọng

Generated tests phải được tạo **trước khi Maven test compiler/test runner cần compile và chạy chúng**. Nếu convert/generate xảy ra quá muộn, Maven có thể không đưa generated source vào test compile. Nếu source được tạo nhưng Surefire không nhận JUnit 5, build có thể báo không có test chạy.

Khi điều tra build xanh đáng ngờ, hãy kiểm tra:

- Có bao nhiêu contract được phát hiện?
- Có bao nhiêu generated test được tạo?
- Generated source có được đưa vào test compile không?
- Surefire/Failsafe có thực sự chạy test đó không?
- Build có báo `Tests run: 0` không?

## 10. Sinh stub artifact cho consumer

Provider có thể đóng gói stub từ cùng contract source để consumer test dùng. Tùy plugin version và cấu hình, goal sinh stub có thể tạo artifact classifier riêng, thường gặp là `stubs`. Artifact được publish lên Maven repository nội bộ để consumer tải.

Ví dụ cách nghĩ về tọa độ:

~~~text
groupId    = com.acme
artifactId = order-service
version    = 2.4.0
classifier = stubs
~~~

Đây là tọa độ minh họa, không khẳng định project nào cũng dùng cùng classifier. Cần xác nhận packaging và artifact thực tế mà plugin version tạo ra.

### 10.1. Consumer dùng Stub Runner

Consumer thường thêm dependency test scope:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
~~~

Consumer test có thể khai báo Stub Runner để lấy stub từ classpath hoặc remote repository, tùy mode. Ví dụ khái niệm:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:order-service:+:stubs:8085",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Test WebClient/RestClient production của consumer
}
~~~

Cú pháp ID và annotation options phụ thuộc Stub Runner version. Không nên dùng version selector mở như `+` trong CI release nếu cần build có thể tái tạo; pin stub version cụ thể. Dùng `REMOTE` cần cấu hình repository credentials/mirror đúng; `CLASSPATH` dùng khi stub artifact đã có trong test classpath.

### 10.2. Consumer phải kiểm tra client thật

Stub server trả response theo contract nhưng không tự gọi client ứng dụng. Consumer test nên inject WebClient/RestClient/Feign client production, cấu hình base URL tới stub và assert kết quả đã deserialize hoặc logic xử lý. Nếu test chỉ gửi request thủ công bằng một HTTP client khác, nó không bảo vệ cách consumer thực sự sử dụng API.

## 11. Maven profile và multi-module project

Trong một monorepo Maven nhiều module, không phải module nào cũng là provider có contract. Không nên khai báo plugin ở parent POM rồi vô tình chạy generated tests trên mọi child module.

Một cách quản lý:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-contract-maven-plugin</artifactId>
                <version>${spring-cloud-contract.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Parent quản lý version/config mặc định; module provider chủ động khai báo plugin trong `build/plugins`. Consumer module có Stub Runner dependency và test riêng. Contract-only module có thể đóng gói contract source/stubs tùy kiến trúc.

Một cách khác là dùng Maven profile để bật plugin trong module/nhánh phù hợp, nhưng profile không được trở thành cách vô tình bỏ qua contract tests trên pipeline phát hành. Hãy phân biệt profile local tiện dụng với gate CI bắt buộc.

### 11.1. Reactor build và thứ tự module

Nếu contract được đóng gói thành artifact từ một module và provider module lấy artifact ấy làm contract dependency, Maven reactor cần biết quan hệ dependency để build đúng thứ tự. Tránh dùng một artifact snapshot cũ trong local repository mà không nhận ra.

Khi CI chạy multi-module, hãy xác định:

- Module contract source/stub được build trước module cần nó.
- Version contract dependency phù hợp với source trong cùng build.
- Maven reactor có resolve artifact nội bộ đúng version hay không.
- Consumer chỉ dùng stub artifact đã được publish hoặc được build trong reactor.
- Không dùng cache Maven để che một dependency contract chưa tồn tại.

## 12. Cấu hình test base theo Spring MVC và WebFlux

Plugin sinh test nhưng base class quyết định cách test gọi provider. Ví dụ Spring MVC:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
public abstract class MvcContractBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
~~~

Ví dụ WebFlux có thể dùng WebTestClient theo mode và adapter mà SCC version hỗ trợ. Cấu trúc khái niệm:

~~~java
@SpringBootTest
public abstract class ReactiveContractBase {

    @Autowired
    WebTestClient webTestClient;

    // Cấu hình client/context theo test mode của plugin.
}
~~~

Hai đoạn trên minh họa hai loại base class khác nhau. Không nên dùng Mvc base class cho WebFlux app hoặc ngược lại mà không xác minh test infrastructure. Với HTTP server thật, có thể cần cấu hình random port và client kết nối vào server; điều đó khác với in-memory test mode.

**Test mode phải thống nhất với base class và web stack thật của provider.** Nếu generated test fail do không tìm thấy RestAssuredMockMvc/WebTestClient, nguyên nhân có thể là dependency hoặc mode mismatch, không nhất thiết contract sai.

## 13. Cấu hình contract dependency từ kho riêng

Một số tổ chức quản lý contract trong repository độc lập, hoặc publish contract source như artifact versioned để provider và consumer lấy cùng nguồn. Khi đó plugin có thể cấu hình dependency và path bên trong artifact theo version hỗ trợ.

Các nguyên tắc:

1. Contract artifact có version bất biến.
2. Provider build pin đúng version contract cần xác minh.
3. CI không resolve `LATEST` hoặc snapshot mutable mà không có chính sách.
4. Credential repository đến từ Maven settings/secret store.
5. Generated tests và stubs đều truy xuất được về contract artifact cụ thể.
6. Khi contract đổi, provider test phải chạy với đúng revision mới.

Ví dụ Maven settings dùng server credentials cần được cấu hình ngoài POM, không lưu password/token trực tiếp trong source. Tương tự Pact Broker token, credentials không được in ra build log.

Nếu nhóm muốn một workflow consumer-driven thực sự, cần xác định **ai sở hữu contract và ai có quyền phát hành thay đổi**. SCC có thể quản lý contract theo provider repository hoặc contract repository riêng; không tự biến mọi contract thành Pact consumer-generated artifact.

## 14. Kiểm tra build output và xác nhận generated tests thực sự chạy

Một cấu hình Maven đúng không chỉ cần build exit code 0. Hãy xem các bằng chứng:

- Plugin đã tìm thấy contract source.
- Contract conversion hoàn tất.
- Generated test source được tạo.
- Generated tests compile thành công.
- Surefire/Failsafe chạy số lượng test mong đợi.
- Provider test thực sự gọi implementation hoặc test target đã cấu hình.
- Stub mappings được tạo nếu mục tiêu build cần stub.
- Artifact có classifier/version dự kiến được đóng gói và publish.

Ví dụ log khái niệm:

~~~text
[INFO] Found 4 contracts
[INFO] Converted contracts
[INFO] Generated provider tests
[INFO] Compiling generated test sources
[INFO] Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
[INFO] Generated stubs
[INFO] BUILD SUCCESS
~~~

Đây là log minh họa, không phải format bắt buộc của mọi phiên bản. Nếu `Tests run: 0` hoặc `Found 0 contracts`, đừng coi `BUILD SUCCESS` là bằng chứng provider đã được contract-verified.

### 14.1. Generated source không phải nơi sửa lỗi chính

Nếu generated test mong đợi field `currency` nhưng provider trả thiếu, không sửa generated Java để bỏ assertion. Sửa contract nếu yêu cầu consumer sai, hoặc sửa provider nếu contract đúng. Sau đó chạy lại goal convert/generate tests để source được tạo từ nguồn có thẩm quyền.

Không commit một bản generated test đã sửa thủ công rồi để plugin ghi đè ở lần build sau.

## 15. Các lỗi thường gặp khi cấu hình Maven plugin

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Plugin không resolve | Version sai, repository/mirror hoặc network | Kiểm tra tọa độ và Maven settings |
| Không tìm thấy contract | `contractsDirectory` sai hoặc file không đúng cấu trúc | Kiểm tra path, quyền đọc và contract format |
| Build pass nhưng không có generated test | Goal không chạy, không có contract hoặc source directory không được compile | Kiểm tra lifecycle binding, plugin log và test count |
| Generated test không compile | Base class/API/import hoặc JUnit mismatch | Kiểm tra generated source và dependency versions |
| Không tìm thấy RestAssuredMockMvc | Thiếu adapter/dependency hoặc testMode sai | Đối chiếu mode và test classpath |
| Spring context fail | Base class/config/profile/database không phù hợp | Kiểm tra test configuration và fixture |
| Provider test trả 404 | State fixture thiếu hoặc path contract không đúng | Kiểm tra state và endpoint thật |
| Test chạy local nhưng fail CI | Maven/JDK/dependency/secret khác | Dùng Maven Wrapper và version lock |
| Stub Runner không tìm thấy artifact | Stub chưa publish, classifier/version sai hoặc credentials thiếu | Kiểm tra repository và tọa độ stub |
| Consumer dùng stub version khác dự kiến | Dùng version động hoặc cache cũ | Pin stub version và quản lý cache |
| Generated test chạy hai lần | Lifecycle extension và explicit execution trùng | Kiểm tra effective POM/goal bindings |
| Maven không nhận JUnit 5 tests | Surefire/Test Platform chưa tương thích | Cập nhật plugin/test engine theo version |
| Plugin version mới không tương thích Boot | Ghép release train sai | Dùng ma trận Spring compatibility |
| Contract artifact từ module khác không được resolve | Reactor dependency/order hoặc version mismatch | Khai báo dependency và build module đúng thứ tự |

### 15.1. Phân loại lỗi theo lớp

Khi build đỏ, xác định nó thuộc lớp nào trước:

- **Maven resolution:** plugin/dependency không tải được.
- **Contract discovery/conversion:** plugin không đọc được contract.
- **Code generation:** generated test sai package/base class.
- **Compilation:** API/annotation/test framework không khớp.
- **Spring startup:** bean/profile/database/security fixture lỗi.
- **Provider behavior:** response thực không khớp contract.
- **Stub packaging/publication:** artifact/classifier/version sai.
- **Consumer integration:** Stub Runner không resolve hoặc client gửi request sai.

Không nên sửa matcher để chữa lỗi dependency hoặc sửa provider endpoint để chữa contract path bị đặt sai. Phân loại đúng giúp giữ nguyên ý nghĩa của contract.

## 16. Maven plugin và Pact JVM khác nhau ở đâu?

Cả Spring Cloud Contract và Pact đều hỗ trợ contract testing, nhưng cách quản lý nguồn hợp đồng khác nhau:

| Khía cạnh | Spring Cloud Contract Maven plugin | Pact JVM + Pact Broker |
|---|---|---|
| Nguồn contract phổ biến | Groovy/YAML DSL được quản lý trong repo/artifact | Consumer test tạo Pact artifact |
| Provider test | Plugin sinh generated tests từ contract | Pact verifier đọc pact và verify provider |
| Stub | Plugin có thể sinh stub artifact | Pact mock server phục vụ consumer test; workflow stub tùy integration |
| Consumer test | Stub Runner tải SCC stub | Consumer Pact test gọi mock server/client thật |
| Version management | Maven artifact/contract source version | Pact participant versions và pact content trên Broker |
| Deployment gate | Tích hợp policy CI/CD riêng | Pact Broker Matrix và can-i-deploy |
| Pending pact | Không tự động có semantics tương tự Pact Broker | Pending được tính theo pact content/branch/history |

Không dùng SCC plugin để đọc Pact JSON như thể đó là Groovy contract. Không coi Pact Broker tự động lưu hoặc hiểu SCC stub artifact. Nếu một tổ chức dùng cả hai, hãy quy định nguồn contract cho từng tích hợp, cách version hóa và cách công bố bằng chứng riêng.

## 17. CI/CD: cấu hình plugin thành một gate thực sự

Một provider pipeline có thể thực hiện:

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Resolve Maven dependencies"]
  B --> C["Convert contract + generate tests"]
  C --> D["Compile source và generated tests"]
  D --> E["Run unit/integration/contract tests"]
  E --> F{"Provider tests pass?"}
  F -->|"No"| G["Fail build"]
  F -->|"Yes"| H["Package provider + stubs"]
  H --> I["Publish immutable artifacts"]
  I --> J["Consumer tests dùng stub version"]
  J --> K["Deployment compatibility gates"]
  K --> L["Promote đúng artifact đã test"]
~~~

Các nguyên tắc quan trọng:

1. **Maven Wrapper:** dùng `./mvnw` để CI và developer chạy cùng Maven version.
2. **Pin plugin và dependencies:** không resolve version mutable trong build phát hành.
3. **Build từ contract source có version:** tránh dùng thư mục cache không rõ nguồn.
4. **Chạy generated tests thật:** kiểm tra test count và báo cáo Surefire.
5. **Không bỏ qua lỗi contract:** đừng dùng `-DskipTests` hoặc profile bỏ verifier trong release pipeline mà vẫn tuyên bố contract gate pass.
6. **Đóng gói stub từ cùng contract revision:** stub artifact phải có provenance.
7. **Publish artifact bất biến:** version và checksum có thể truy xuất.
8. **Consumer pin stub version:** test consumer phải biết đang dùng stub nào.
9. **Promote đúng artifact:** provider binary đã verify phải là binary được triển khai.
10. **Ghi nhận kết quả:** lưu test reports, commit, build ID và artifact identity.

Maven plugin không tự thực hiện toàn bộ release governance. Nó là một bước trong pipeline; cổng deploy còn cần môi trường, migration, security, health và các kiểm tra ngoài contract.

## 18. Bài thực hành: cấu hình order-service

Giả sử `order-service` là provider Spring Boot, contract local nằm ở `src/test/resources/contracts` và nhóm muốn dùng JUnit 5 + MockMvc.

Các bước cấu hình:

**Bước 1 — dependency.** Thêm `spring-cloud-starter-contract-verifier` với test scope và `spring-boot-starter-test` theo version management của dự án.

**Bước 2 — plugin.** Khai báo `spring-cloud-contract-maven-plugin` trong `build/plugins`, pin version SCC, cấu hình `contractsDirectory`, `basePackageForTests`, `baseClassForTests`, `testFramework` và `testMode`.

**Bước 3 — base class.** Tạo `BaseContractTest` để khởi động Spring context, cấu hình MockMvc và provider state fixture.

**Bước 4 — contract.** Viết một contract GET paid order với status 200, content type JSON, field orderId/string, status/PAID và totalCents/integer.

**Bước 5 — generate.** Chạy lifecycle hoặc goal phù hợp để convert và generate provider tests. Đọc generated source để xác nhận test dùng đúng base class.

**Bước 6 — verify.** Chạy Maven test/verify. Nếu response không khớp, phân loại lỗi ở provider, contract hoặc fixture.

**Bước 7 — stub.** Sinh stub artifact, kiểm tra classifier/version và publish vào Maven repository.

**Bước 8 — consumer.** Consumer module pin đúng stub version, khởi động Stub Runner và gọi WebClient production của consumer vào stub.

**Bước 9 — CI.** Lưu artifact digest, generated test reports và version contract; chỉ promote provider artifact đã được verify.

Khi thực hiện, không nên bắt đầu bằng việc sao chép một POM lớn. Hãy thêm từng phần và xác nhận Maven lifecycle hiểu plugin đúng như dự kiến.

## 19. Checklist trước khi merge POM

- [ ] Spring Boot và Spring Cloud release train tương thích.
- [ ] Plugin version được pin và phù hợp với verifier dependency.
- [ ] Maven Wrapper được sử dụng trong CI.
- [ ] Provider có dependency `spring-cloud-starter-contract-verifier` trong test scope.
- [ ] `contractsDirectory` trỏ đúng nguồn contract đã quản lý.
- [ ] `basePackageForTests` và `baseClassForTests` phù hợp với package/test setup.
- [ ] `testFramework` khớp JUnit engine và Surefire/Failsafe.
- [ ] `testMode` khớp Spring MVC/WebFlux và base class.
- [ ] Lifecycle extension và explicit executions không gọi goal trùng.
- [ ] Generated test source được compile và chạy; test count lớn hơn 0 khi module có contract.
- [ ] Provider state fixture tạo dữ liệu ổn định, cô lập và có thể lặp.
- [ ] Stub artifact được tạo với classifier/version dự kiến.
- [ ] Consumer dùng Stub Runner và pin stub version phù hợp.
- [ ] Không sửa generated source thủ công.
- [ ] Credentials Maven repository/Stub Runner được quản lý qua secrets/settings.
- [ ] CI không bỏ qua contract tests trong pipeline phát hành.
- [ ] Provider binary và stub artifact truy xuất được về contract revision/build tương ứng.
- [ ] Khi nâng Spring Boot/SCC, kiểm tra lại generated code, test mode và plugin goals.

## 20. Tài liệu tham khảo để tra cứu theo phiên bản

Các tài liệu sau giúp xác nhận tên thuộc tính, goal và compatibility của phiên bản đang dùng:

- [Spring Cloud Contract — Maven Plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Consumer side](https://docs.spring.io/spring-cloud-contract/reference/consumer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud release train compatibility](https://spring.io/projects/spring-cloud)

Tên goal, property và default có thể thay đổi giữa các dòng Spring Cloud Contract. Khi dự án nâng cấp, đối chiếu đúng tài liệu release thay vì dựa trên POM của một ứng dụng khác.

**Kết luận:** `spring-cloud-contract-maven-plugin` kết nối contract DSL với provider tests và stub artifact trong Maven build. Cấu hình đáng tin cần pin version tương thích, trỏ đúng contract source, chọn base class/test framework/test mode phù hợp và xác nhận generated tests thực sự chạy. Provider verification bảo vệ implementation; stub artifact hỗ trợ consumer test; CI/CD phải gắn cả hai với đúng contract revision và application build. Khi quản lý đúng chuỗi này, nhóm Java/Spring có thể phát hiện breaking changes sớm và triển khai các service độc lập với bằng chứng contract rõ ràng.

