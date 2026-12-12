# Luồng hợp đồng, kiểm thử sinh tự động và stub được xác minh

**Spring Cloud Contract (SCC)** cho phép nhóm dịch vụ mô tả giao ước giữa provider và consumer bằng contract DSL, sau đó sinh tự động **provider tests** và **stub mappings** từ cùng một nguồn. Provider tests kiểm tra ứng dụng thật có tuân theo giao ước; stub giúp consumer phát triển và kiểm thử client mà không phải chờ provider được triển khai.

Luồng này giải quyết một vấn đề phổ biến trong hệ thống nhiều dịch vụ: consumer và provider phát hành độc lập, nên một thay đổi API có thể làm hỏng tích hợp dù từng ứng dụng vẫn chạy tốt khi kiểm thử riêng. Khi contract, generated tests và stub artifact được quản lý cùng phiên bản, nhóm có thể phát hiện thay đổi không tương thích sớm trong CI/CD.

Bài học thuộc chương **Spring Cloud Contract** của module thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là **luồng hợp đồng → kiểm thử sinh tự động → stub được phân phối và sử dụng**, cách tổ chức test trong Spring Boot, cách xác minh provider và các điểm kiểm soát để stub đại diện đúng giao ước.

## 1. Bức tranh tổng thể: một contract tạo ra hai loại bằng chứng

Giả sử `order-service` cung cấp API đọc đơn hàng cho `checkout-app`. Nhóm provider viết contract mô tả request và response mà consumer được phép dựa vào. Từ contract đó, SCC tạo:

1. **Provider verification test:** test tự động gọi endpoint của ứng dụng `order-service` thật và kiểm tra response có đáp ứng contract hay không.
2. **Stub artifact:** mô phỏng response theo contract để consumer kiểm thử client và luồng tích hợp mà không cần gọi provider thật.

```mermaid
flowchart TD
    A[Contract DSL do nhóm quản lý]
    B[SCC plugin đọc contract]
    C[Generated provider tests]
    D[Stub mappings / stub artifact]
    E[Chạy test trên provider thật]
    F[Publish stub artifact]
    G[Consumer test dùng Stub Runner]
    H[Phát hành ứng dụng]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> F --> G
    E --> H
```

**Hai đầu ra có mục đích khác nhau nhưng cùng xuất phát từ một contract.** Generated provider test trả lời *“provider implementation có tuân theo giao ước không?”*. Stub artifact trả lời *“consumer có thể phát triển và kiểm thử theo giao ước nào?”*. Consumer test chạy với stub không thay thế provider verification; provider test PASS cũng không chứng minh consumer client xử lý response đúng.

## 2. Vai trò của provider, consumer và công cụ SCC

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| **Provider/producer** | Sở hữu endpoint hoặc message phát ra; quản lý contract DSL và chạy generated tests | `order-service` |
| **Consumer** | Gọi API hoặc đọc message; dùng stub để kiểm thử hành vi tích hợp | `checkout-app` |
| **Contract DSL** | Mô tả request/response hoặc message expectation | `GET /orders/1001 → 200` |
| **SCC Maven/Gradle plugin** | Sinh provider tests và stub mappings/artifact | Build plugin trong repository provider |
| **Generated provider test** | Gửi request tới ứng dụng provider và xác minh response | Test chạy trong Maven/Gradle |
| **Stub artifact** | Chứa các mapping phản hồi được tạo từ contract | JAR classifier `stubs` |
| **Stub Runner** | Tải/khởi chạy stub để consumer test sử dụng | `@AutoConfigureStubRunner` |

Trong bài này, **provider** là dịch vụ sở hữu API và **producer** là phía tạo response hoặc message; với HTTP API, hai từ thường cùng chỉ `order-service`. SCC thường dùng **Groovy DSL** hoặc **YAML DSL** để mô tả contract, tùy cấu hình và phiên bản. Dù chọn cách viết nào, contract cần được quản lý như tài sản của nhóm, review trong code review và thay đổi cùng quy trình build.

Không nên sửa trực tiếp stub mapping được sinh để chữa một test lỗi; phải sửa contract nguồn rồi sinh lại. Nếu sửa generated output, lần build sau có thể ghi đè và provider tests không còn kiểm tra cùng nội dung với stub consumer sử dụng.

## 3. Viết contract HTTP bằng Groovy DSL

Một contract minh họa cho API đọc đơn:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Lấy một đơn hàng đã tồn tại"

    request {
        method GET()
        urlPath("/orders/1001")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: 1001,
            status : "CREATED"
        ])
    }
}
```

Đây là ví dụ contract theo phong cách Groovy DSL của SCC; package/import và cú pháp cần khớp phiên bản Spring Cloud Contract đã chọn. Contract mô tả:

- **Request:** HTTP GET tới `/orders/1001`, client chấp nhận JSON.
- **Response:** HTTP 200, content type JSON, body có `orderId` và `status`.
- **Ý nghĩa nghiệp vụ:** consumer có thể đọc mã đơn và trạng thái ban đầu.

Contract là **giao ước của hai phía**, không phải tài liệu mô tả mọi chi tiết nội bộ của provider. Không cần ghi database table, tên repository hoặc cách service tìm đơn nếu consumer không phụ thuộc vào các chi tiết đó.

### Contract cho trường hợp không tìm thấy

Một tình huống khác có thể mô tả:

```groovy
Contract.make {
    description "Trả lỗi khi đơn hàng không tồn tại"

    request {
        method GET()
        urlPath("/orders/404")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body([
            code   : "ORDER_NOT_FOUND",
            message: "Order was not found"
        ])
    }
}
```

Provider cần có dữ liệu test phù hợp để request đi vào nhánh không tìm thấy. Trong SCC, việc chuẩn bị trạng thái thường được thực hiện ở **base class của generated provider test** hoặc fixture được base class gọi. Không nên để test phụ thuộc vào một database tình cờ đang trống.

## 4. Matching và dữ liệu động: ví dụ phải đại diện được nhiều request hợp lệ

Nếu contract chỉ cố định `/orders/1001`, nó kiểm tra một request cụ thể. Với API nhận ID bất kỳ, contract có thể dùng regex/matcher để mô tả tập giá trị được chấp nhận. Cú pháp cụ thể phụ thuộc SCC DSL version; ví dụ ý nghĩa:

```groovy
Contract.make {
    request {
        method GET()
        urlPath(regex("/orders/[0-9]+"))
    }

    response {
        status OK()
        body([
            orderId: 1001,
            status : "CREATED"
        ])
        bodyMatchers {
            jsonPath('$.orderId', byRegex('[0-9]+'))
        }
    }
}
```

Đây là **ví dụ matcher minh họa**; cần kiểm tra cú pháp matcher trong phiên bản DSL của dự án và tránh khai báo trùng hoặc xung đột giữa example value và matcher. Mục tiêu là phân biệt:

- **Example value:** dữ liệu mẫu dùng trong stub response hoặc test.
- **Matcher:** quy tắc xác định giá trị nào hợp lệ khi provider test chạy.
- **Provider test fixture:** dữ liệu được chuẩn bị để endpoint thực trả về response phù hợp.

Ví dụ `1001` là example ID; matcher regex cho phép ID khác theo định dạng. Matcher không tự tạo bản ghi trong database và không bảo đảm provider trả đúng đơn được yêu cầu. Đó là trách nhiệm của implementation cùng provider test.

## 5. SCC sinh provider tests như thế nào?

Khi plugin đọc các contract, nó tạo test source cho từng interaction. Test được sinh có thể nằm trong thư mục build/generated tùy Maven/Gradle plugin và cấu hình. Nhóm thường cung cấp **base test class** để định nghĩa cách chạy ứng dụng và chuẩn bị trạng thái.

Với ứng dụng Spring MVC, một base class dùng MockMvc có thể như sau:

```java
import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseOrderContractTest {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Đây là **mẫu base class cho chế độ MockMvc**; cần dependency Rest Assured MockMvc, Spring Boot Test và cấu hình test framework tương thích. Generated test của SCC cần được cấu hình để kế thừa đúng lớp base và sử dụng chế độ test tương ứng. Với ứng dụng reactive hoặc muốn kiểm thử qua cổng HTTP thật, chọn test mode/base class khác phù hợp thay vì dùng MockMvc.

### Base class và fixture chuẩn bị provider state

Ví dụ endpoint cần đơn hàng tồn tại:

```java
public abstract class BaseOrderContractTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configure() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }

    public void prepareExistingOrder() {
        fixture.resetOrders();
        fixture.insertOrder(1001L, "CREATED");
    }
}
```

`OrderContractFixture` là helper do dự án tự xây dựng. **Không phải SCC tự động biết gọi mọi method có tên tùy ý.** Nhóm phải liên kết setup với từng generated test theo cơ chế được phiên bản SCC hỗ trợ: base class, convention test setup, label/input/trigger hook hoặc cơ chế tương ứng. Với HTTP contracts, không nên giả định một chuỗi `given` kiểu Pact sẽ tự gọi method trong base class nếu chưa cấu hình tích hợp đó.

Với nhiều trạng thái khác nhau, fixture nên cung cấp các thao tác có ý nghĩa như `prepareExistingOrder`, `prepareMissingOrder` và `prepareOutOfStock`. Mỗi generated test cần chạy trong trạng thái có thể tái lập, không dựa vào test khác chạy trước.

Fixture cần chuẩn bị dữ liệu trong **database test**, không phải database production. Với HTTP test chạy MockMvc, transaction setup có thể dùng cùng test context; với random-port server, cần chú ý transaction commit để server thấy dữ liệu. Không mặc định transaction của test sẽ rollback mọi thao tác xử lý trên HTTP server ở luồng khác.

## 6. Cấu hình plugin để sinh test và stub

Một cấu hình Maven minh họa:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <baseClassForTests>
            com.acme.orders.BaseOrderContractTest
        </baseClassForTests>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
    </configuration>
</plugin>
```

`SPRING_CLOUD_CONTRACT_VERSION` là placeholder cần thay bằng phiên bản đã được quản lý trong build; không dùng chuỗi này như version thực. Cần bảo đảm version SCC tương thích với Spring Boot, Java và JUnit của dự án. Tùy plugin version, một số tùy chọn có thể có tên hoặc kiểu khác; cấu hình phải được đối chiếu tài liệu chính thức tương ứng.

Plugin tích hợp các goal vào lifecycle để **chuyển contract thành test source và stub mappings**. Khi cần kiểm soát rõ ràng trong CI, có thể gọi các goal phù hợp như `generateTests` và `generateStubs` theo cách plugin version quy định. Không giả định một câu lệnh Maven chung cho mọi phiên bản; điều quan trọng là build có:

1. Đọc hết contract nguồn.
2. Sinh provider tests.
3. Sinh stub mappings/artifact.
4. Compile và thực thi generated tests.
5. Đóng gói/publish stub artifact theo version của provider.

### Gradle

SCC cũng có plugin Gradle. Cấu hình plugin và DSL thay đổi theo phiên bản Spring Cloud Contract/Gradle; cần khóa plugin version và áp dụng đúng task graph. Ý tưởng pipeline không đổi: **generate tests, generate stubs, run generated tests, package/publish stub**. Tránh tự tạo task chỉ copy file JSON/YAML sang JAR rồi tuyên bố đã xác minh provider; phần generated test là bằng chứng quan trọng.

## 7. Generated provider test kiểm tra implementation thật ra sao?

Contract DSL mô tả một giao ước; generated test biến giao ước thành một request và expected response có thể thực thi. Khi test chạy, request đi qua controller/router và các lớp service của provider trong test context. Framework so sánh response với contract:

```text
Contract:
  GET /orders/1001
  expected status 200
  expected body: orderId=1001, status=CREATED

Generated provider test:
  prepare provider state
  send GET /orders/1001 to order-service
  assert status, headers and body/matchers

Result:
  PASS -> implementation đáp ứng interaction này
  FAIL -> response thực không đáp ứng contract hoặc test setup sai
```

Một test PASS có phạm vi **interaction được sinh từ contract**. Nó không chứng minh mọi endpoint, mọi trường hợp dữ liệu hoặc mọi hiệu năng của provider đều đúng. Contract suite cần bao phủ các tương tác mà consumer phụ thuộc.

Nếu generated test FAIL, phân loại:

- **Contract mismatch thực:** provider đổi status, path, header hoặc body ngoài thỏa thuận.
- **State setup sai:** fixture không tạo dữ liệu hoặc tạo sai trạng thái.
- **Test target/config sai:** MockMvc/HTTP target không trỏ đúng ứng dụng.
- **Test framework lỗi:** dependency, generated source hoặc JUnit engine không tương thích.

Không nên sửa contract chỉ để làm test xanh nếu provider đã vi phạm cam kết đang được consumer sử dụng. Ngược lại, nếu contract mô tả kỳ vọng sai so với giao ước đã thống nhất, cập nhật contract cần được review cùng consumer.

## 8. Stub artifact được tạo và phân phối như thế nào?

Từ cùng contract DSL, SCC tạo **stub mappings** để mô phỏng phản hồi. Provider build có thể đóng gói các mappings thành JAR với classifier `stubs` và publish lên Maven repository/artifact repository.

Ví dụ tọa độ artifact:

```text
groupId    = com.acme
artifactId = order-service
version    = 2.4.0
classifier = stubs
type       = jar
```

Consumer không cần khởi động `order-service` thật; nó có thể tải stub artifact đúng version và chạy test client. Điều này cho phép nhóm consumer phát triển song song với provider, giảm phụ thuộc môi trường tích hợp chung.

**Stub artifact là sản phẩm được sinh từ contract**, không phải bản sao provider application. Nó không chứa logic nghiệp vụ đầy đủ, database thật hay mọi hành vi runtime của provider. Stub mô phỏng các request/response đã được mô tả; request ngoài phạm vi mappings có thể không khớp hoặc trả lỗi.

### Tại sao không sửa stub mapping bằng tay?

Nếu consumer cần response khác với stub hiện tại, hãy xác định:

1. Consumer có đang dùng sai contract/version không?
2. Provider contract có thiếu một interaction thực sự cần không?
3. Consumer có đang phụ thuộc vào chi tiết ngoài contract không?
4. Provider đã thay đổi hành vi mà chưa cập nhật contract chưa?

Sửa file generated mapping bằng tay tạo ra **stub không còn truy nguyên được về contract nguồn**. Lần build tiếp theo có thể ghi đè; provider tests và consumer stubs sẽ không còn cùng một sự thật.

## 9. Consumer dùng Stub Runner để chạy contract-derived stubs

Trong consumer Spring Boot, `Spring Cloud Contract Stub Runner` có thể tải stub artifact từ local Maven repository hoặc remote repository. Ví dụ:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner;
import org.springframework.cloud.contract.stubrunner.spring.StubRunnerProperties;
import org.junit.jupiter.api.Test;

@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:order-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutOrderClientTest {

    @Test
    void readsOrderUsingContractStub() {
        // Gọi OrderClient production của checkout-app.
        // Client phải trỏ tới port/service ID do Stub Runner cung cấp.
    }
}
```

Đây là **khung minh họa**. Cú pháp `ids` có dạng group/artifact/version/classifier/port theo convention của Stub Runner ở các phiên bản hỗ trợ; cần đối chiếu dependency và API version. `2.4.0` phải là version stub artifact đã được publish/cài đặt, không phải version mới nhất không kiểm soát. `LOCAL` yêu cầu artifact có sẵn trong local repository; nếu lấy từ remote Maven repository, chọn chế độ phù hợp và cấu hình credentials.

Trong thực tế, consumer phải cấu hình client gọi **port hoặc service ID mà Stub Runner cung cấp**, ví dụ qua service discovery/load-balanced client hoặc API lấy port của stub. Chỉ thêm annotation mà không kết nối `OrderClient` tới stub endpoint thì test chưa sử dụng stub.

### Consumer test chứng minh điều gì?

Khi consumer gọi client thật tới stub:

- Kiểm tra client tạo đúng HTTP method/path/header/body.
- Kiểm tra client giải mã response và xử lý các trường cần dùng.
- Phát hiện consumer phụ thuộc vào field/format không có trong contract-derived stub.

Nhưng consumer test **không chứng minh provider đang chạy thực tế trả đúng response**. Điều đó thuộc generated provider test. Hai phía bổ sung cho nhau:

| Test | Đầu vào | Điều được chứng minh |
|---|---|---|
| Generated provider test | Contract → provider implementation | Provider đáp ứng contract |
| Consumer test với Stub Runner | Contract-derived stub → consumer client | Consumer sử dụng contract đúng |
| End-to-end/integration test | Provider thật + broker/network + consumer thật | Một số luồng tích hợp runtime hoạt động trong môi trường thử |

## 10. Một luồng CI/CD hoàn chỉnh

Pipeline provider có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Commit contract DSL + provider code]
    B[Generate provider tests and stubs]
    C[Compile generated tests]
    D[Run generated provider tests]
    E{All contracts pass?}
    F[Package stubs artifact]
    G[Publish provider artifact + stubs]
    H[Consumer CI downloads pinned stub version]
    I[Run consumer client tests]
    J[Deploy provider artifact]
    A --> B --> C --> D --> E
    E -->|No| X[Fail build; inspect mismatch]
    E -->|Yes| F --> G
    G --> H --> I
    G --> J
```

Một chuỗi có kiểm soát:

1. Developer sửa contract và implementation trong cùng thay đổi hoặc thay đổi được review rõ ràng.
2. SCC plugin sinh provider tests và stub mappings từ contract.
3. Provider build chạy generated tests trên application test context và fixture cô lập.
4. Chỉ khi test phù hợp, build đóng gói/publish stub artifact theo version bất biến.
5. Consumer CI chọn đúng stub artifact version, chạy client test.
6. Provider artifact được deploy theo release pipeline; consumer và provider có thể phát hành độc lập nếu hợp đồng còn tương thích.

Không nhất thiết consumer CI luôn chờ provider release mới: stub artifact có thể được publish sớm trong quy trình contract review. Tuy nhiên, stub **chưa được provider tests xác minh** cần được đánh dấu/truyền thông rõ, tránh consumer coi đó là bằng chứng provider đã triển khai hỗ trợ.

### Version hóa stub cùng provider contract

Nếu `order-service` version `2.4.0` phát hành stub artifact `2.4.0:stubs`, consumer cần pin version đó để test tái lập. Không nên luôn dùng `+`/`latest` trong CI release-critical nếu muốn biết chính xác contract mà build đang kiểm thử. Version cố định giúp điều tra khi contract đổi hoặc artifact repository có nhiều bản.

Stub artifact và provider application artifact nên có quan hệ truy nguyên được: commit nguồn, contract revision, build ID và test result. Không tái sử dụng cùng version cho các nội dung stub khác nhau.

## 11. Thay đổi contract và phát hiện breaking change

Giả sử contract cũ trả:

```json
{
  "orderId": 1001,
  "status": "CREATED"
}
```

Provider thay response thành:

```json
{
  "id": 1001,
  "status": "CREATED"
}
```

Nếu consumer còn đọc `orderId`, generated provider test từ contract cũ sẽ thất bại. Đây là dấu hiệu breaking change. Không nên xóa field khỏi contract cũ ngay khi implementation đổi nếu các consumer đang dùng phiên bản contract ấy vẫn cần field.

Các thay đổi thường gặp:

| Thay đổi | Nguy cơ | Cách đánh giá |
|---|---|---|
| Bỏ field response consumer đang dùng | Breaking | Generated provider test và consumer test phải phản ánh nhu cầu |
| Đổi HTTP status `200` thành `204` | Có thể breaking nếu consumer cần body | Contract test cho status/body |
| Đổi path `/orders/{id}` | Breaking nếu consumer chưa đổi endpoint | Request contract và migration/versioning |
| Thêm field response tùy chọn | Thường có thể tương thích | Xem matcher/consumer parsing và chính sách schema |
| Thu hẹp regex/matcher | Có thể làm mất giá trị trước đây hợp lệ | Kiểm tra tập dữ liệu provider thực tế |
| Đổi error code | Breaking nếu consumer phân nhánh theo code | Contract riêng cho response lỗi |
| Thay đổi nội bộ database | Không nhất thiết ảnh hưởng contract | Generated tests bảo vệ hành vi bên ngoài |

**Contract test không tự quyết định một thay đổi là breaking theo ngữ nghĩa sản phẩm.** Nó cho biết response có đáp ứng expectation đã viết hay không. Nhóm cần quản lý phiên bản contract/stub và phối hợp thời điểm nâng consumer/provider.

## 12. Provider state và dữ liệu kiểm thử trong SCC

Generated provider tests phải có dữ liệu phù hợp cho mỗi contract. Ví dụ:

| Tình huống | Precondition cần có | Response kỳ vọng |
|---|---|---|
| Đọc đơn tồn tại | Đơn `1001` tồn tại, trạng thái `CREATED` | `200` |
| Đọc đơn không tồn tại | Đơn `404` không tồn tại | `404` |
| Tạo đơn đủ hàng | Customer hợp lệ, inventory có đủ hàng | `201` |
| Tạo đơn hết hàng | Inventory bằng 0 | `409` |

SCC không tự biết database cần insert gì. Base class hoặc fixture cần thiết lập state thông qua repository/service test helper. Có thể dùng H2, Testcontainers hoặc database test chuyên biệt; chọn theo độ tương đồng cần thiết với production.

Với test HTTP MockMvc, fixture có thể seed trước khi request đi qua MockMvc. Với random-port server, cần chú ý transaction commit để server thấy dữ liệu. Tránh:

- Dùng chung database thật hoặc staging chứa dữ liệu người dùng.
- Dựa vào test khác chạy trước để tạo đơn.
- Gọi `deleteAll()` trên bảng dùng chung khi chạy song song.
- Để inventory/payment endpoint trỏ tới production.
- Tạo dữ liệu ngẫu nhiên mà contract matcher không cho phép.

**Mỗi generated test cần có tiền điều kiện tái lập được.** Khi state setup sai, response mismatch có thể không phản ánh lỗi implementation.

## 13. Contract cho message/event trong Spring Cloud Contract

SCC cũng hỗ trợ kiểm thử message-based contracts trong những cấu hình phù hợp. Thay vì request/response HTTP, contract mô tả message được tạo hoặc xử lý, và generated tests có thể kết nối với message verification mechanism do dự án cấu hình.

Một event ví dụ:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "orderId": "1001",
  "status": "CREATED"
}
```

Contract có thể xác minh body/metadata của event theo khả năng DSL và integration được cấu hình. Tuy nhiên, stub message đúng cấu trúc **không tự bảo đảm** thứ tự event, retry, acknowledgement, redelivery hay exactly-once delivery. Các thuộc tính runtime này cần broker integration tests, failure injection và idempotency tests riêng.

Đối với HTTP, Stub Runner thường khởi chạy stub server mô phỏng endpoint. Đối với message contracts, cách stub/trigger/verify phụ thuộc broker adapter và phiên bản SCC; không suy diễn mọi tính năng HTTP Stub Runner đều áp dụng giống hệt cho Kafka/RabbitMQ.

## 14. Lỗi thường gặp trong luồng sinh test và stub

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không sinh generated tests | Contract path sai, plugin chưa chạy hoặc DSL lỗi | Kiểm tra cấu hình source contracts và plugin version |
| Generated test compile lỗi | Base class/import/test framework không tương thích | Kiểm tra `baseClassForTests`, JUnit version và test mode |
| Test trả `404` bất ngờ | Fixture chưa tạo state hoặc request path khác | Kiểm tra contract và setup database |
| Test chỉ PASS khi chạy cả suite | State phụ thuộc dữ liệu test trước | Mỗi test chuẩn bị dữ liệu độc lập |
| Stub artifact không xuất hiện | Goal generateStubs/package hoặc classifier chưa cấu hình | Kiểm tra lifecycle, artifact output và build log |
| Consumer không tìm được stub | Sai GAV/version/classifier hoặc repository mode | Kiểm tra tọa độ artifact và local/remote repository |
| Consumer gọi nhầm port | Stub Runner khởi chạy port khác nhưng client hard-code URL | Dùng service ID/port được Stub Runner cấp |
| Consumer test PASS nhưng provider thật lỗi | Stub chưa được đối chiếu với provider implementation | Chạy generated provider tests và publish stub sau verification |
| Sửa mapping nhưng build sau mất thay đổi | Sửa generated artifact thay vì contract nguồn | Sửa DSL và generate lại |
| Stub version cũ được dùng nhầm | Dùng wildcard/latest hoặc repository cache | Pin version và kiểm tra artifact metadata |
| Test xanh nhưng không có contract nào chạy | Generated test discovery hoặc build task sai | Kiểm tra số test/interactions được thực thi |

Khi debug, đi theo thứ tự: **contract có được đọc không → generated test có được tạo không → test có chạy không → provider target/state có đúng không → stub artifact có được đóng gói đúng version không → consumer có tải đúng artifact không**. Đừng nhảy thẳng tới sửa API khi lỗi nằm ở build lifecycle hoặc artifact resolution.

## 15. Phân biệt generated tests, stub tests và unit tests

| Loại test | Đối tượng | Có phụ thuộc contract DSL? | Bằng chứng |
|---|---|---|---|
| **Unit test** | Một class/service riêng lẻ | Không bắt buộc | Logic cục bộ theo test |
| **Generated provider contract test** | HTTP/message behavior của provider theo contract | Có | Provider implementation đáp ứng contract |
| **Consumer test với stub** | Client/adapter và xử lý response của consumer | Dùng stub sinh từ contract | Consumer sử dụng giao ước đúng |
| **Integration test với provider thật** | Các thành phần chạy cùng nhau trong môi trường test | Có thể dùng contract làm căn cứ | Một luồng runtime cụ thể hoạt động |
| **End-to-end test** | Nhiều dịch vụ và hạ tầng | Không nhất thiết | Một số luồng toàn tuyến |

Không gọi mọi generated test là unit test. Provider contract test thường đi qua controller, routing, serialization và một phần service/repository test context. Mức độ “thật” phụ thuộc test mode (MockMvc, WebTestClient, random port, message integration) và fixture; phải mô tả đúng phạm vi thay vì nói chung là “test toàn bộ hệ thống”.

## 16. Spring Cloud Contract và Pact khác nhau ở luồng tạo bằng chứng

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Nguồn hợp đồng phổ biến | DSL contract do nhóm quản lý | Consumer test sinh Pact |
| Provider-side validation | Sinh provider tests từ contract DSL | Provider verifier chạy Pact interactions |
| Stub | Plugin tạo stub artifact từ contract | Mock server/contract tooling tùy luồng; Pact không đồng nhất với SCC stub JAR |
| Consumer testing | Stub Runner tải stub artifact | Pact consumer test chạy với Pact mock server |
| Quản lý tương thích phiên bản | Build artifact/repository và quy trình dự án | Pact Broker lưu Pact, verification results, deployment/release metadata |
| Mục tiêu chung | Phát hiện mismatch giữa dịch vụ | Phát hiện mismatch giữa dịch vụ |

Hai công cụ đều có thể hỗ trợ consumer/provider contract testing nhưng **không dùng chung mọi DSL, metadata hay plugin**. Không lấy một stub JAR của SCC rồi publish như Pact; cũng không mong Pact Broker tự sinh SCC stub artifact.

Một tổ chức có thể dùng cả hai trong các hệ thống khác nhau. Cần xác định rõ service nào sở hữu contract, artifact nào là nguồn sự thật và gate tương thích nào được dùng trước khi deploy.

## 17. Checklist cho một luồng hợp đồng SCC có thể truy nguyên

- [ ] Contract DSL nằm trong repository và thư mục nguồn được plugin cấu hình rõ.
- [ ] Contract mô tả đúng request/response hoặc message mà consumer thực sự dùng.
- [ ] Example values và matchers phản ánh tập giá trị hợp lệ; không quá rộng hoặc quá chặt.
- [ ] Provider có base test class/fixture chuẩn bị dữ liệu độc lập cho từng contract.
- [ ] SCC plugin sinh generated provider tests từ đúng contract revision.
- [ ] Generated tests chạy trên provider implementation thật với test mode phù hợp.
- [ ] CI kiểm tra số generated tests thực thi; không coi 0 test là PASS.
- [ ] Test FAIL được phân loại giữa mismatch thật, fixture sai và lỗi build/toolchain.
- [ ] Stub mappings/artifact được sinh từ cùng contract revision đã được review.
- [ ] Stub artifact được version hóa bất biến và publish sau bước provider verification thành công theo chính sách.
- [ ] Consumer CI pin đúng stub artifact version và kết nối client production tới stub endpoint.
- [ ] Consumer tests kiểm tra request/response mapping của client thật.
- [ ] Không sửa trực tiếp file generated stub; mọi thay đổi quay về contract nguồn.
- [ ] Khi contract thay đổi, đánh giá consumer/provider versions còn được hỗ trợ và kế hoạch rollout.
- [ ] Với message contracts, ordering/retry/ack/delivery được kiểm thử riêng bằng broker integration/failure tests.
- [ ] Artifact được deploy có thể truy nguyên về commit, contract revision và build đã verify.

**Ghi nhớ:** Spring Cloud Contract tạo một luồng có thể truy nguyên: **contract DSL → generated provider tests + stub mappings → provider verification → stub artifact → consumer tests**. Generated provider test bảo vệ implementation của provider; stub artifact giúp consumer phát triển theo cùng giao ước. Khi contract được review, fixture độc lập, test thực thi đầy đủ và stub được publish theo đúng version, hai nhóm có thể phát triển song song mà giảm nguy cơ breaking change trong hệ thống Java/Spring.
