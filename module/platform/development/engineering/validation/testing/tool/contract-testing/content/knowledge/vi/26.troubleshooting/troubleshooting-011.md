# Không sinh được kiểm thử Spring Cloud Contract hoặc sai lớp cơ sở

Spring Cloud Contract (SCC) biến các hợp đồng Groovy/YAML thành những đầu ra có thể dùng trong quy trình contract testing: **provider verification tests** và **stub mappings**. Khi quá trình sinh kiểm thử thất bại, lỗi có thể nằm ở nhiều giai đoạn: plugin không được nạp, contract không được phát hiện, DSL không parse được, generator không tạo source, source được tạo nhưng không compile, hoặc generated test không tìm thấy lớp cơ sở (base class) phù hợp.

Một nhóm lỗi phổ biến là cấu hình **baseClassForTests** hoặc **baseClassMappings** không khớp với package/class mà generator mong đợi. Kết quả có thể là generated test kế thừa một class không tồn tại, dùng sai test framework, không khởi tạo Spring context hoặc gọi nhầm HTTP test mode. Việc thêm một class có tên gần giống vào project chưa chắc giải quyết được lỗi: package, access modifier, test lifecycle, driver và cấu hình generator đều phải tương thích.

Bài học thuộc chương **Chẩn đoán sự cố** trong mô-đun thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Nội dung tập trung vào cách chẩn đoán có thứ tự, phân biệt lỗi discovery/parse/generate/compile/runtime, xác định generated test đang kế thừa lớp nào, sửa cấu hình Gradle/Maven và xây dựng base class Spring MVC phù hợp. Mục tiêu là khôi phục đúng luồng provider verification mà không che lỗi bằng cách bỏ generated tests hoặc sửa source do generator tạo ra.

## 1. Pipeline sinh provider test và vị trí lỗi

SCC không nhảy thẳng từ một file Groovy/YAML đến một test đã chạy. Quá trình có nhiều giai đoạn:

```mermaid
flowchart TD
    A[Contract files] --> B[Plugin discovers contracts]
    B --> C[Parse Groovy/YAML DSL]
    C --> D[Build contract model]
    D --> E[Generate provider test source]
    E --> F[Resolve base class and test framework]
    F --> G[Compile generated source]
    G --> H[Start Spring test context]
    H --> I[Execute generated request/assertions]
    I --> J[Provider verification result]
```

Có thể phân loại lỗi theo giai đoạn:

| Giai đoạn | Triệu chứng | Ý nghĩa |
|---|---|---|
| Plugin loading | Không nhận ra plugin/task/extension | Build chưa cấu hình SCC đúng |
| Discovery | Không tìm thấy contract hoặc sinh 0 test | Sai thư mục, filter hoặc source input |
| Parse | Groovy/YAML syntax error | Contract không hợp lệ với DSL/parser |
| Generate | Task chạy nhưng không tạo source như mong đợi | Generator config, format hoặc version không phù hợp |
| Base class resolution | Generated test extends class không tồn tại | Sai baseClassForTests/baseClassMappings/package |
| Compile | Thiếu import, annotation, test API hoặc dependency | Test framework/driver/classpath không tương thích |
| Runtime setup | Spring context không khởi động hoặc fixture lỗi | Base class/configuration/environment sai |
| Verification | Request chạy nhưng status/header/body khác | Provider implementation hoặc contract mismatch |

Đừng sửa controller khi lỗi xảy ra ở discovery; đừng đổi contract matcher khi compiler báo không tìm thấy base class. Xác định đúng giai đoạn trước khi thay đổi cấu hình.

## 2. Phân biệt “không sinh test” với “test không chạy”

Hai tình huống nhìn từ CI có thể giống nhau nhưng nguyên nhân khác:

- **Không sinh test:** không có generated Java test source tương ứng với contract.
- **Có sinh test nhưng không chạy:** source tồn tại hoặc compile được, nhưng test runner không phát hiện, bị filter, bị skip hoặc task không được gọi.

Một build xanh không chứng minh contract verification đã chạy. Ví dụ:

```text
Contracts discovered: 0
Generated provider tests: 0
Unit tests: 128 passed
Build: SUCCESS
```

Build trên có thể xanh vì unit tests chạy bình thường, trong khi toàn bộ contract suite không được thực thi. Với module bắt buộc có contract tests, số contract/test bằng 0 phải được điều tra hoặc chặn bởi CI policy.

Cần ghi nhận riêng:

1. Số contract files được phát hiện.
2. Số interactions được xử lý.
3. Số generated test classes/methods.
4. Số tests thực sự executed.
5. Số tests failed/skipped/ignored.

Số file contract không nhất thiết bằng số test method; một file có thể chứa nhiều interaction hoặc được chuyển đổi theo cách phụ thuộc format/plugin. Theo dõi inventory theo scenario quan trọng thay vì áp đặt quan hệ một-một.

## 3. Kiểm tra đầu vào contract trước khi xem base class

Mặc định, SCC thường tìm contract trong thư mục test resources theo convention của project, phổ biến là:

```text
src/
  test/
    resources/
      contracts/
        reservations/
          createReservation.groovy
          reservationNotFound.groovy
```

Project có thể cấu hình thư mục khác. Hãy kiểm tra chính xác plugin đang đọc đường dẫn nào.

Một contract Groovy tối thiểu:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read an existing reservation'

    request {
        method GET()
        url '/api/reservations/res-test-801'
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

Một contract YAML có cùng ý nghĩa ở mức cơ bản:

```yaml
description: Read an existing reservation

request:
  method: GET
  url: /api/reservations/res-test-801

response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
```

Nếu contract không được phát hiện, hãy xác minh:

- File có nằm dưới contract root mà plugin cấu hình không?
- Extension/format có được version plugin hỗ trợ không?
- File có bị include/exclude pattern loại bỏ không?
- Contract có nằm nhầm trong main resources thay vì test resources không?
- Project đang chạy plugin trên đúng module/provider project không?
- Build đang dùng đúng working directory/module?
- Contract source có bị đặt ở repository riêng nhưng chưa checkout/resolve không?

Đừng tạo lại file hoặc đổi tên hàng loạt trước khi xác định plugin đang đọc nguồn nào.

## 4. Lỗi parse Groovy/YAML không phải lỗi base class

Nếu generator dừng trước khi tạo Java source, xem lỗi DSL đầu tiên trong log. Một số nguyên nhân thường gặp:

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| unable to resolve class Contract | Thiếu import hoặc contract DSL dependency | Kiểm tra import và plugin classpath |
| Method DSL không tồn tại | Dùng helper không có trong SCC version | Đối chiếu API/DSL version |
| YAML parse error | Indentation, quote hoặc scalar type | Sửa cấu trúc YAML |
| Unsupported matcher | Cú pháp matcher khác version/format | Dùng matcher được hỗ trợ |
| Contract file ignored | Sai extension/path/filter | Kiểm tra contract discovery |
| Duplicate/invalid contract metadata | Hai nguồn tạo tên/package xung đột | Kiểm tra naming và source roots |

Ví dụ YAML:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    active: true
    quantity: 2
```

true là boolean, 2 là number. Nếu consumer yêu cầu chuỗi, phải quote giá trị theo semantics thực tế. Tuy nhiên, lỗi parse thường xuất hiện trước khi generated test cần base class. Không xử lý nhầm parser error bằng cách đổi baseClassForTests.

## 5. Xác định đúng module đang áp dụng SCC plugin

Trong multi-module Gradle/Maven project, plugin có thể được khai báo ở root nhưng contract source và provider application nằm trong submodule khác. Nếu plugin không áp dụng vào module sở hữu provider, task có thể không chạy hoặc đọc nhầm resources.

Ví dụ cấu trúc:

```text
platform/
  build.gradle
  inventory-service/
    build.gradle
    src/main/java/
    src/test/java/
    src/test/resources/contracts/
  order-service/
    build.gradle
    src/test/java/
```

Contract provider của Inventory Service thường thuộc provider module. Consumer test của Order Service là một luồng khác; không nên chạy provider verifier trong module consumer rồi kỳ vọng nó tự tìm implementation provider.

Kiểm tra:

- SCC plugin được apply vào đúng provider module.
- Plugin version được resolve tại module đó.
- Dependency verifier nằm trên test classpath của module đó.
- Contract directory được tính tương đối từ đúng project/module.
- Base class nằm trong test source set cùng module hoặc dependency test phù hợp.
- Generated test task được gắn vào lifecycle của đúng module.
- CI gọi đúng Gradle project/Maven module.

Với Maven reactor, tương tự: plugin execution và contract source cần nằm trong module provider; không giả định plugin khai báo ở parent đã tự tạo generated tests cho mọi child module.

## 6. Cấu hình Gradle: plugin, verifier dependency và contracts block

Một khung Gradle Groovy DSL minh họa:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

Đây là cấu trúc minh họa, không phải file build hoàn chỉnh. Cần pin plugin version và dùng Spring Cloud dependency management tương thích với Spring Boot/JDK của dự án.

Một số thuộc tính có thể cấu hình trong contracts block tùy SCC version, chẳng hạn:

- Contract source directory.
- baseClassForTests.
- baseClassMappings.
- testFramework.
- testMode.
- Generated test package/output behavior.
- Stub generation/publication.

Không copy một cấu hình từ version khác mà không kiểm tra DSL/plugin đang dùng. Một thuộc tính bị đổi tên hoặc không được hỗ trợ có thể bị bỏ qua hoặc làm build fail.

### 6.1. Bảo đảm generated tests dùng JUnit engine đúng

Nếu project dùng JUnit 5, cấu hình Gradle thường cần JUnit Jupiter dependency và test task dùng JUnit Platform:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Plugin SCC cũng phải được cấu hình để sinh test theo framework phù hợp với version được sử dụng. Chỉ thêm useJUnitPlatform() không tự chuyển generated JUnit 4 tests thành JUnit 5 tests; ngược lại, chọn JUnit 5 generator nhưng thiếu Jupiter engine/API cũng làm compile hoặc discovery fail.

Với JUnit 4 project, cần runner/dependencies tương ứng. Không trộn lẫn annotation RunWith/Before của JUnit 4 với BeforeEach/extension của JUnit 5 trong cùng một base class mà không có thiết kế tương thích.

## 7. Cấu hình Maven: plugin và base class

Một cấu trúc plugin Maven minh họa:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Provider module cũng thường cần verifier dependency trong test scope:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Ví dụ trên cần version được quản lý qua Spring Cloud BOM/parent hoặc khai báo plugin version phù hợp. Có thể cấu hình test framework, contract directory, package/base class mappings và plugin executions theo SCC version.

### 7.1. Kiểm tra Maven lifecycle

Các plugin goals/executions và phase gắn với chúng có thể khác theo version/cấu hình. Cần xác minh:

- Plugin được resolve trong provider module.
- Goal sinh tests được thực thi.
- Generated test source được add vào test compile source roots.
- Test compiler nhìn thấy base class và dependencies.
- Surefire/Failsafe chạy đúng generated tests.
- Không có profile CI bỏ qua verifier.
- Skip flags không vô hiệu hóa test generation/execution.

Không suy ra “Maven build thành công” nghĩa là generated provider tests đã chạy. Đọc test reports và plugin execution log của đúng module.

## 8. baseClassForTests có vai trò gì?

Generated provider test cần một lớp cơ sở để kết nối code được sinh với môi trường kiểm thử của provider. Lớp này thường chịu trách nhiệm:

- Khởi động Spring application/test context hoặc thiết lập HTTP test driver.
- Cung cấp MockMvc, WebApplicationContext, WebTestClient hoặc cấu hình test phù hợp.
- Chuẩn bị provider state/fixtures cần thiết.
- Khởi tạo message verifier/binder nếu contract là messaging.
- Cung cấp helper/trigger được contract sử dụng.
- Cấu hình authentication/test identity nếu endpoint yêu cầu.

Cấu hình baseClassForTests là **tên class đầy đủ gồm package**, ví dụ:

```text
com.example.inventory.contracts.ContractTestBase
```

Nó không chỉ là tên file ContractTestBase.java. Nếu generated test khai báo:

```java
package contracts.reservations;

public class CreateReservationTest
        extends com.example.inventory.contracts.ContractTestBase {
}
```

thì class phải tồn tại đúng package/FQCN và nằm trên test compile classpath.

Một class có cùng simple name nhưng package khác không thỏa mãn tham chiếu.

## 9. Các lỗi base class thường gặp

| Triệu chứng | Nguyên nhân | Cách kiểm tra |
|---|---|---|
| cannot find symbol: ContractTestBase | Sai FQCN hoặc source set | Đọc extends trong generated source |
| package ... does not exist | Package khai báo không khớp folder/source root | Kiểm tra package và file path |
| Generated class extends base cũ | Config không được áp dụng hoặc mapping khác match | Kiểm tra plugin config/module |
| Class không public | Generated test ở package khác không truy cập được | Kiểm tra access modifier |
| Base class final | Không thể kế thừa | Bỏ final nếu generator cần extends |
| Không có test framework annotations | Base class không khởi động lifecycle phù hợp | Kiểm tra JUnit version/setup |
| BeforeEach không chạy | Generated test dùng JUnit 4 hoặc class không chạy Jupiter | Kiểm tra test framework và engine |
| RestAssuredMockMvc chưa setup | Thiếu MockMvc/WebApplicationContext wiring | Kiểm tra setup method |
| NoSuchBeanDefinitionException | Spring context không có dependency/bean | Kiểm tra component scan/configuration |
| Messaging trigger method không tồn tại | Tên triggeredBy không khớp base class method | So contract trigger và base class |
| Context load fail | Profile/config/DB/secret chưa sẵn sàng | Đọc root cause trong Spring test log |

Hãy đọc chính generated test source để xác định class nào đang được kế thừa. Không suy ra từ config mong muốn; config có thể không được plugin đọc hoặc bị mapping cụ thể ghi đè.

## 10. Cách đọc generated source để tìm lớp cơ sở

Khi source đã được sinh, mở đầu file generated test và tìm:

- Package declaration.
- Import list.
- Class declaration.
- extends ...
- JUnit annotations.
- MockMvc/RestAssured/WebTestClient calls.
- Các method được sinh cho request/response.

Ví dụ:

```java
package com.example.inventory.contracts.reservations;

import org.junit.jupiter.api.Test;

public class CreateReservationTest extends ContractTestBase {
    // Generated request and assertions
}
```

Nếu class được tham chiếu không qualified trong generated source, compiler tìm theo package/import rules. Khi đó, base class có thể cần nằm cùng package hoặc được import theo cơ chế generator đã tạo.

Nếu generated source dùng FQCN, so sánh nguyên văn với baseClassForTests. Nếu generated source không có extends, có thể test mode/framework đang dùng cách khởi tạo khác; không tự thêm base class trước khi hiểu generator output.

**Generated source là bằng chứng tốt nhất về config thực sự được áp dụng.** Dùng nó để chẩn đoán, không chỉnh trực tiếp file sinh ra.

## 11. baseClassForTests và baseClassMappings khác nhau thế nào?

baseClassForTests thường chỉ định lớp cơ sở mặc định cho generated tests.

baseClassMappings dùng khi các nhóm contract cần base class khác nhau, ví dụ:

- HTTP contracts dùng MockMvc.
- Messaging contracts cần message verifier/binder.
- Nhóm API admin cần security test configuration riêng.
- Các contract package khác nhau cần fixtures hoặc application context khác nhau.

Ý tưởng mapping là: dựa trên pattern/package của contract, generator chọn base class tương ứng. Cú pháp khai báo chính xác phụ thuộc plugin version và build tool.

Ví dụ logic mong muốn:

| Contract package/path | Base class mong muốn |
|---|---|
| ...contracts.reservations... | ReservationHttpContractBase |
| ...contracts.stock... | StockHttpContractBase |
| ...contracts.messaging... | MessagingContractBase |

Một cấu hình mapping minh họa theo dạng khái niệm:

```groovy
contracts {
    baseClassForTests =
        'com.example.inventory.contracts.DefaultContractBase'

    baseClassMappings {
        baseClassMapping(
            '.*contracts\\.messaging.*',
            'com.example.inventory.contracts.MessagingContractBase'
        )
    }
}
```

Đoạn trên minh họa ý tưởng và cần đối chiếu đúng API Gradle plugin của version SCC đang dùng. Không copy nguyên văn sang Maven hoặc plugin version khác nếu DSL/config schema khác.

### 11.1. Regex mapping không match vì package khác dự kiến

Giả sử contract nằm dưới:

```text
src/test/resources/contracts/messaging/reservationCreated.groovy
```

Generator có thể suy ra package theo conventions/configuration của project, nhưng không nên đoán rằng package chắc chắn là contracts.messaging. Hãy xem package thực tế trong generated test rồi viết regex mapping khớp đúng giá trị đó.

Một regex có thể quá hẹp, quá rộng hoặc escape sai dấu chấm. Nếu nhiều mapping cùng match, thứ tự/precedence có thể phụ thuộc plugin. Hãy kiểm tra documentation và log của version cụ thể, rồi xác nhận kết quả trong generated source.

## 12. Package của contract và package của base class

Ba khái niệm cần phân biệt:

1. **Contract file path:** vị trí file Groovy/YAML trong resources.
2. **Generated test package:** package Java mà generator đặt trong source.
3. **Base class package:** package khai báo bên trong Java base class.

Chúng không nhất thiết giống nhau.

Ví dụ:

```text
Contract source:
src/test/resources/contracts/reservations/createReservation.groovy

Generated test:
com.example.inventory.contracts.reservations.CreateReservationTest

Base class:
com.example.inventory.contracts.ContractTestBase
```

Generated test có thể import base class hoặc dùng qualified name tùy generator. Nếu base class đặt sai source root, compiler sẽ không thấy dù package đúng.

Với Java project, test base thường nằm dưới src/test/java/.... Nếu đặt nhầm dưới src/main/java, có thể kéo test-only dependency vào main code hoặc tạo vấn đề phân tầng. Nếu đặt ở thư mục ngoài source set mà build không add, file tồn tại nhưng compiler vẫn không nhìn thấy.

## 13. Base class Spring MVC dùng MockMvc

Một base class minh họa cho Spring Boot + Spring MVC + MockMvc + RestAssuredMockMvc:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Base class này cần:

- Được lưu ở test source root của provider.
- Package là com.example.inventory.contracts.
- Tên class là ContractTestBase.
- Có dependency RestAssured MockMvc và Spring Test phù hợp.
- Generated test được sinh theo test mode tương thích.
- Spring Boot application configuration có thể được tìm thấy.

Một số SCC setup có thể sinh test dùng RestAssuredMockMvc với webAppContextSetup(...) thay vì inject MockMvc. Hai cách là các setup khác nhau; chọn theo generated code và framework version.

### 13.1. Khi dùng WebApplicationContext

Ví dụ khác:

```java
@SpringBootTest
public abstract class ContractTestBase {

    @Autowired
    private WebApplicationContext context;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Không cần đồng thời gọi cả mockMvc(...) và webAppContextSetup(...) nếu một setup đã đủ. Chọn một cách nhất quán và tránh global static state rò giữa tests.

## 14. Test mode không khớp base class

SCC có thể hỗ trợ các cách thực thi provider tests khác nhau tùy version, ví dụ MockMvc, WebTestClient hoặc explicit HTTP setup. Test mode ảnh hưởng generated source và API mà base class cần cung cấp.

| Test mode/driver | Base setup thường cần | Rủi ro khi không khớp |
|---|---|---|
| MockMvc | Spring MVC context, MockMvc/RestAssuredMockMvc | Generated calls không có driver được setup |
| WebTestClient | WebFlux/WebTestClient context | Inject nhầm MockMvc hoặc thiếu WebFlux test support |
| Explicit/HTTP test | Server/port/client setup theo generator | Base class không khởi động hoặc expose endpoint |
| Messaging verifier | Message verifier, binder/trigger setup | Generated test không thu được message |

Tên enum/property và cách chọn test mode thay đổi theo SCC versions. Kiểm tra DSL thực tế thay vì đoán tên property.

Một lỗi thường gặp: generated tests được cấu hình cho MockMvc nhưng base class chỉ tạo WebTestClient, hoặc ngược lại. Compiler có thể fail do thiếu symbol, hoặc test compile được nhưng fail khi runtime vì static test driver chưa được khởi tạo.

## 15. JUnit 4 và JUnit 5 không thể trộn tùy tiện

Generated test framework phải đồng nhất với base class và test runtime.

JUnit 4 thường dùng:

```java
@RunWith(SpringRunner.class)
@Before
@Test
```

JUnit 5 dùng:

```java
@ExtendWith(...)
@BeforeEach
@Test
```

Nếu generator sinh JUnit 4 nhưng base class chỉ có setup trong BeforeEach, setup có thể không chạy. Nếu generator sinh JUnit 5 nhưng build chỉ có JUnit 4 runner/engine, test có thể không được phát hiện.

Kiểm tra đồng thời:

- SCC plugin test framework setting.
- JUnit API version.
- JUnit engine/runtime dependency.
- Gradle useJUnitPlatform() nếu dùng Jupiter.
- Maven Surefire/Failsafe version/configuration.
- Generated imports và annotations.
- Base class lifecycle annotations.

Không sửa base class bằng cách thêm cả hai bộ annotation một cách máy móc; việc đó có thể che cấu hình sai và tạo lifecycle chạy hai lần.

## 16. Base class cho WebFlux/WebTestClient

Với provider dùng Spring WebFlux, test có thể cần WebTestClient thay vì MockMvc. Một base class khái niệm:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
public abstract class ReactiveContractTestBase {

    @Autowired
    WebTestClient webTestClient;

    // Generated tests/driver phải được cấu hình
    // để sử dụng WebTestClient theo SCC version.
}
```

Đây không phải cấu hình universal cho mọi SCC WebTestClient mode. Generated source và plugin version phải hỗ trợ đúng driver/API. Nếu generated tests dùng RestAssuredMockMvc mà base class chỉ inject WebTestClient, việc đổi một field không đủ; cần thống nhất test mode hoặc chuyển base class sang đúng test driver.

## 17. Base class cho messaging contract

Messaging contracts không dùng HTTP MockMvc. Base class cần kích hoạt producer và thiết lập message verifier/binder.

Ví dụ contract:

```groovy
Contract.make {
    description 'Publish ReservationCreated event'
    label 'reservation-created'

    input {
        triggeredBy('publishReservationCreated()')
    }

    outputMessage {
        sentTo('inventory.reservations')
        headers {
            header('eventType', 'ReservationCreated')
            header('schemaVersion', '1')
        }
        body(
            eventId: 'evt-test-801',
            eventType: 'ReservationCreated',
            reservationId: 'res-test-801'
        )
    }
}
```

Base class cần cung cấp trigger tương ứng:

```java
@SpringBootTest
public abstract class MessagingContractBase {

    @Autowired
    ReservationPublisher publisher;

    public void publishReservationCreated() {
        publisher.publish(
            new ReservationCreated(
                "evt-test-801",
                "res-test-801",
                "ord-test-801"
            )
        );
    }
}
```

Tên method được tham chiếu trong triggeredBy phải tồn tại và accessible theo cách generated test gọi. Ngoài ra, messaging verifier/binder phải được cấu hình để thu output message. Một base class HTTP dùng MockMvc không thể thay thế messaging base class chỉ bằng cách đổi tên.

## 18. Lỗi base class ở compile time

Một số lỗi compiler thường gặp:

### 18.1. Cannot find symbol / package does not exist

Nguyên nhân:

- Sai baseClassForTests FQCN.
- File không nằm trong test source root.
- Package declaration trong Java không khớp.
- Base class nằm ở module khác nhưng dependency test chưa được khai báo.
- Generated test dùng package/import khác dự kiến.
- Build đang compile nhầm module.

Cách xử lý: mở generated source, lấy chính xác class name sau extends, rồi kiểm tra file base class và package declaration. Không tạo thêm class trùng tên trong package khác.

### 18.2. Method/constructor không tồn tại

Generated test có thể gọi helper được dự kiến bởi test mode hoặc messaging trigger. Nếu base class tự viết nhưng thiếu method, compiler báo không tìm thấy.

Đối chiếu:

- triggeredBy trong contract.
- Helper method trên base class.
- Signature/arguments.
- Visibility.
- Static/instance requirement theo generated call.
- Package/accessibility.

Không đổi tên trigger trong contract hoặc method tùy tiện; giữ chúng đồng nhất.

### 18.3. Incompatible types / missing test API

Nếu generated code dùng API của RestAssuredMockMvc nhưng dependency chỉ có RestAssured HTTP, hoặc dùng JUnit 5 annotations nhưng chỉ có JUnit 4, compiler sẽ báo type/import không tương thích.

Cách xử lý là sửa dependency/test framework/test mode, không thêm import ngẫu nhiên hoặc cast để ép compile.

## 19. Lỗi base class ở runtime

Generated tests có thể compile nhưng Spring context fail:

| Lỗi runtime | Nguyên nhân thường gặp | Cách điều tra |
|---|---|---|
| NoSuchBeanDefinitionException | Bean dependency không được scan/configure | Kiểm tra component scan và test configuration |
| Unable to find SpringBootConfiguration | Test package/context không tìm thấy application config | Khai báo classes/config rõ ràng |
| Database connection refused | Test profile vẫn trỏ DB ngoài | Kiểm tra profile/property/test container |
| Security returns 401/403 | Thiếu test principal/token/authority | Cấu hình test security đúng boundary |
| RestAssuredMockMvc not initialized | Base setup không chạy hoặc sai lifecycle | Kiểm tra JUnit/test mode |
| Port already in use | Nhiều test server dùng port cố định | Dùng random/dynamic port |
| Message verifier missing | Messaging test infrastructure chưa cấu hình | Kiểm tra binder/verifier bean |
| Trigger method throws | Fixture hoặc producer state không sẵn sàng | Đọc root cause của trigger |

Đọc exception đầu tiên có nguyên nhân cụ thể, không chỉ stack trace cuối. Nhiều lỗi context có thể là hệ quả của một property sai ở đầu log.

## 20. Test base phải chuẩn bị provider state nhưng không giả mạo provider

Với GET reservation tồn tại, test cần record trong test database. Base class hoặc provider state handler có thể tạo record trước interaction.

Điều hợp lý:

- Dùng database riêng/disposable.
- Seed dữ liệu synthetic.
- Gọi service/repository setup cần thiết.
- Reset state có kiểm soát.
- Giữ controller/serialization/business path cần xác minh thực.

Điều không hợp lý nếu mục tiêu là provider verification:

- Mock controller để luôn trả response trong contract.
- Mock toàn bộ service boundary thành JSON tĩnh.
- Gửi message mẫu từ test base thay cho producer code.
- Chạy generated test vào stub được sinh từ cùng contract.
- Bỏ qua security/validation dù consumer phụ thuộc behavior đó.

Base class là **test harness**, không phải nơi viết lại implementation để làm assertions luôn xanh.

## 21. Cấu hình package mapping khi có nhiều base class

Giả sử project có HTTP và messaging contracts:

```text
src/test/resources/contracts/
  reservations/
    createReservation.groovy
  messaging/
    reservationCreated.groovy
```

Có thể muốn HTTP tests kế thừa HttpContractBase, còn messaging tests kế thừa MessagingContractBase.

Trình tự chẩn đoán:

1. Sinh source để xem package từng generated test.
2. Xác định mapping nào được áp dụng.
3. So regex với package thực tế, không chỉ path của file.
4. Xác nhận base class FQCN có tồn tại.
5. Xác nhận mapping được khai báo trong đúng plugin/module.
6. Kiểm tra precedence khi nhiều mapping match.
7. Regenerate và đọc lại generated extends để xác nhận.

Không dựa vào giả định rằng folder messaging chắc chắn sinh package ...messaging. Package có thể chịu ảnh hưởng của converter, contract package configuration và plugin version.

## 22. Sai classpath: file tồn tại nhưng compiler không nhìn thấy

Một base class có thể có trên disk nhưng không nằm trong compile classpath của generated tests.

Với Gradle:

- File cần nằm trong source set mà test compile task sử dụng.
- Dependency test-only phải được khai báo ở đúng module.
- Nếu base class nằm ở một test fixtures module, consumer cần dependency/test fixture wiring phù hợp.
- Generated source directory phải được add vào test source set bởi plugin/version config.

Với Maven:

- Base class thường nằm trong src/test/java.
- Generated test source phải được add vào test compile roots.
- Module chứa base class cần được compile trước hoặc dependency test phù hợp.
- Profile/plugin execution không được bỏ qua generated source registration.

Nếu base class nằm trong src/main/java, có thể compile nhưng kéo test dependencies vào production classpath; đây thường là dấu hiệu đặt sai vị trí.

## 23. Generated source path và task names thay đổi theo plugin version

Các đường dẫn như build/generated-test-sources/contracts hoặc target/generated-test-sources/contracts thường gặp, nhưng không nên coi là hằng số cho mọi SCC version/build tool.

Cách xác định đúng:

- Đọc output của task generate.
- Tìm generated test source trong build output của module.
- Xem task log có báo số contracts/tests được xử lý.
- Kiểm tra test source roots sau plugin execution.
- Mở generated file để xác nhận package, class name và base class.
- Xác nhận task test/verification thực sự compile và chạy source đó.

Tương tự, task name có thể khác giữa Gradle plugin, Maven plugin và version. Hãy dùng task/goal được plugin hiện tại cung cấp; không đoán tên rồi thêm task tự tạo trùng lặp.

## 24. Lỗi version incompatibility giữa Spring Boot, Spring Cloud và SCC

SCC phụ thuộc vào hệ sinh thái Spring và test libraries. Nếu plugin, verifier dependency, Spring Boot và Spring Cloud Release Train không tương thích, lỗi có thể xuất hiện dưới dạng:

- Không resolve plugin/dependency.
- Missing class/method trong generator.
- Generated code import API đã thay đổi.
- JUnit integration không tương thích.
- Spring test context không khởi tạo.
- RestAssured/MockMvc API mismatch.

Nguyên tắc:

1. Chọn Spring Cloud release train tương thích với Spring Boot version.
2. Dùng SCC plugin và verifier dependencies cùng dòng version được hỗ trợ.
3. Pin JDK/toolchain.
4. Tránh override lẻ một dependency transitive của SCC nếu chưa hiểu ảnh hưởng.
5. Khi nâng version, đọc generated source diff và test report.
6. Không giải quyết version mismatch bằng cách copy class cũ vào project.

Một build file có thể compile contract DSL nhưng fail khi generated source dùng API test framework khác. Vì vậy, kiểm tra cả plugin runtime và test runtime.

## 25. Phân biệt lỗi generate và lỗi compile bằng bằng chứng

Dùng bảng sau:

| Bằng chứng | Kết luận phù hợp |
|---|---|
| Không có generated file và log báo parse error | DSL parse fail |
| Không có generated file nhưng task báo 0 contract | Discovery/filter/source root |
| Generated file tồn tại nhưng không có base class | Config/generator/base class mapping |
| Generated file có extends X, compiler không tìm X | FQCN/source set/classpath |
| Compiler báo missing org.junit.jupiter | Test framework dependency |
| Compile PASS nhưng test class không có trong report | Test discovery/lifecycle |
| Test chạy, Spring context fail | Base class/runtime setup |
| Test gửi request và assertion fail | Provider/contract mismatch |
| Provider tests PASS nhưng stub package fail | Packaging/artifact task riêng |

Không dùng một lỗi ở giai đoạn sau để suy ra giai đoạn trước đã đúng toàn bộ. Ví dụ generated source tồn tại chứng minh generator đã làm việc cho ít nhất một contract, nhưng chưa chứng minh tất cả contract files đã được phát hiện.

## 26. Checklist sửa lỗi baseClassForTests

Khi gặp lỗi không tìm thấy hoặc không dùng đúng base class:

- [ ] Xác định generated test file thực tế.
- [ ] Đọc package declaration.
- [ ] Đọc nguyên văn extends/import.
- [ ] Xác định plugin config đã được áp dụng ở module nào.
- [ ] Kiểm tra baseClassForTests là FQCN, không phải simple name.
- [ ] Kiểm tra package declaration của Java base class.
- [ ] Kiểm tra file nằm trong test source root.
- [ ] Kiểm tra class không bị final.
- [ ] Kiểm tra class/constructor/method có visibility phù hợp.
- [ ] Kiểm tra JUnit version và lifecycle annotation.
- [ ] Kiểm tra test mode/driver tương thích.
- [ ] Kiểm tra dependency RestAssured/MockMvc/WebTestClient.
- [ ] Kiểm tra Spring Boot application configuration.
- [ ] Kiểm tra fixture/provider state setup.
- [ ] Nếu dùng baseClassMappings, kiểm tra regex với generated package.
- [ ] Nếu có nhiều mapping, kiểm tra precedence.
- [ ] Regenerate và đọc lại extends sau khi sửa.
- [ ] Không sửa generated source bằng tay.

## 27. Checklist khi không sinh được provider tests

- [ ] SCC plugin được apply đúng provider module.
- [ ] Plugin version được pin và resolve thành công.
- [ ] Verifier dependency có trong test classpath.
- [ ] Contract root đúng và tồn tại.
- [ ] File contract có extension/format được hỗ trợ.
- [ ] Contract source không bị exclude.
- [ ] Groovy/YAML DSL parse được.
- [ ] Không có helper/matcher unsupported.
- [ ] Generator task/goal được gọi trong build.
- [ ] Generated source được tạo.
- [ ] Generated source được add vào test source set.
- [ ] Base class config được áp dụng.
- [ ] JUnit/test framework/driver đồng nhất.
- [ ] Generated tests compile.
- [ ] Test runner phát hiện và execute generated tests.
- [ ] Test report thuộc đúng module/commit.
- [ ] CI không skip/exclude contract tests.
- [ ] Số interaction/tests không bất thường bằng 0.

## 28. Bài thực hành: chẩn đoán một project không sinh được test

Giả sử Inventory Service có contract:

```text
src/test/resources/contracts/reservations/createReservation.groovy
```

Nhưng CI báo build xanh, không có provider test report.

### Bước 1 — Kiểm tra plugin

Xác định SCC plugin được apply trong inventory-service module, không chỉ root project hoặc order-service.

### Bước 2 — Kiểm tra discovery

Xem log generator có phát hiện contract file không. Nếu số contract bằng 0, kiểm tra source directory/filter/module path.

### Bước 3 — Kiểm tra generated source

Nếu file được sinh, mở đầu file và xem package, class declaration, imports và extends.

### Bước 4 — Kiểm tra base class

Giả sử generated test có:

```java
package com.example.inventory.contracts.reservations;

public class CreateReservationTest
        extends com.example.inventory.contracts.HttpContractBase {
}
```

Xác nhận class com.example.inventory.contracts.HttpContractBase tồn tại trong src/test/java của provider module và được compile.

### Bước 5 — Kiểm tra test framework

Nếu generated source dùng JUnit 5, xác nhận Jupiter API/engine và test runner phù hợp. Nếu base class dùng Before của JUnit 4, chuyển sang setup phù hợp với framework đã chọn hoặc điều chỉnh generator.

### Bước 6 — Kiểm tra driver

Nếu generated test dùng RestAssuredMockMvc, base class phải setup MockMvc/WebApplicationContext. Nếu generated test dùng WebTestClient, base class cần driver tương ứng.

### Bước 7 — Kiểm tra runtime

Khởi tạo Spring context, profile, test DB và provider state. Không mock toàn bộ controller/service để trả response đã ghi trong contract.

### Bước 8 — Kiểm tra report

Xác nhận generated test được execute và có kết quả. Không chỉ kiểm tra file source tồn tại.

### Tiêu chí đạt

- Contract được phát hiện và parse.
- Generated test source có package/class/base class đúng.
- Source compile.
- Spring context và test driver khởi tạo.
- Generated test thực thi request đến provider boundary.
- Response được assert theo contract.
- CI fail khi provider không đáp ứng hoặc khi expected tests không được phát hiện.

## 29. Không sửa generated code để che lỗi generator

Generated test source là output của contract và plugin configuration. Không chỉnh trực tiếp:

- extends trong generated class.
- Import/JUnit annotations.
- Request/response assertions.
- Method body được sinh.
- Package declaration.

Generated source có thể bị ghi đè ở lần generate sau và không phản ánh trong nguồn contract. Sửa đúng nơi:

| Vấn đề | Nơi nên sửa |
|---|---|
| Sai request/response expectation | Contract Groovy/YAML |
| Sai base class mặc định | baseClassForTests |
| Một nhóm contract cần base riêng | baseClassMappings |
| Sai Spring context/fixture | Base class/test configuration |
| Sai test framework | Plugin/test framework config và dependencies |
| Sai test mode | SCC plugin config |
| Sai source root | Contract directory/source set |
| Plugin/API không tương thích | Version management |

Sau khi sửa, regenerate và đọc lại source mới để xác nhận thay đổi thực sự được áp dụng.

## 30. CI/CD cần fail khi contract tests không được sinh hoặc không chạy

Một pipeline có thể xanh giả nếu:

- Generator không tìm thấy contract nhưng không coi 0 là lỗi.
- Generated source không được add vào test compilation.
- Test task bị skip.
- JUnit engine không discovery generated class.
- CI dùng profile không bật SCC plugin.
- Test failure bị ignore.
- Release job chỉ package stub mappings mà không chạy provider verification.

Một policy thực tế:

```text
1. Resolve pinned SCC/Spring/JDK toolchain.
2. Discover contracts and validate expected scenario inventory.
3. Generate provider tests.
4. Fail if required contracts/tests are missing.
5. Compile generated tests and base classes.
6. Execute generated provider tests.
7. Fail on unexpected skipped/ignored tests.
8. Preserve reports with provider commit and contract revision.
9. Only then package/publish stub artifact according to release policy.
```

Không yêu cầu mọi dự án có cùng số test cố định. Thay vào đó, theo dõi các scenarios bắt buộc và yêu cầu review khi inventory giảm bất thường.

## 31. Liên hệ với Pact: base class SCC không phải Pact verifier

Pact JVM thường chạy consumer tests qua Pact mock server và provider verification qua verifier/runner tích hợp. SCC có cơ chế sinh provider tests từ Groovy/YAML DSL và thường dùng base class để kết nối generated tests với Spring provider context.

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Contract input | Groovy/YAML source | Pact JSON từ consumer test |
| Provider verification | Generated tests | Provider verifier |
| Base class | Thường cấu hình cho generated tests | Tùy provider test integration; không dùng SCC baseClassForTests |
| Consumer stub | Generated mappings/JAR, Stub Runner | Pact mock server/workflow |
| Version/evidence | Source control, artifact repo, CI policy | Pact Broker versions/verification/deployment metadata |

Nếu provider dùng cả hai, cần quản lý hai pipelines và không gán lỗi SCC base class cho Pact verifier. Một Pact provider verification có thể PASS trong khi SCC generated tests không compile; ngược lại, SCC provider test PASS không tự cập nhật Pact Broker verification result.

## 32. Kết luận

Khi không sinh được Spring Cloud Contract provider tests hoặc generated tests dùng sai lớp cơ sở, hãy chẩn đoán theo đúng thứ tự: **plugin/module → contract discovery → DSL parsing → source generation → base class/package mapping → compile/test framework → Spring runtime → provider verification**.

baseClassForTests cần trỏ tới đúng fully qualified class name nằm trên test classpath. baseClassMappings chỉ nên dùng khi các nhóm contract thực sự cần test harness khác nhau; regex phải khớp package được sinh ra, không chỉ folder contract. Base class cần phù hợp với JUnit lifecycle, MockMvc/WebTestClient/explicit mode hoặc messaging verifier đang cấu hình.

Không sửa source được sinh ra và không bỏ qua generated tests để lấy build xanh. Hãy sửa contract, plugin config, base class hoặc test environment tại đúng tầng gây lỗi; sau đó xác nhận generated source mới kế thừa đúng class và test runner thực sự chạy provider verification. **Một file test được sinh ra chưa phải bằng chứng provider đã được kiểm tra; chỉ generated test thực thi thành công trên provider boundary mới tạo ra verification evidence cho interaction đó.**
