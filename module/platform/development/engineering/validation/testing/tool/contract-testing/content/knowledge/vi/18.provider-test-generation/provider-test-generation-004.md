# Ánh xạ nhóm hợp đồng tới các lớp cơ sở

Trong Spring Cloud Contract (SCC), một file hợp đồng HTTP hoặc message không tự biết phải khởi động Spring Boot bằng cấu hình nào, chuẩn bị dữ liệu test ra sao, giả lập thành phần phụ thuộc nào hay chọn cách gửi request vào provider. SCC plugin **sinh kiểm thử provider** từ contract DSL; các lớp cơ sở (*base test classes*) cung cấp hạ tầng để những test được sinh có thể thực thi trên ứng dụng provider thật.

Khi một repository chỉ có vài hợp đồng HTTP giống nhau, một base class chung có thể đủ. Nhưng ở dự án lớn, hợp đồng được chia thành nhóm public API, admin API, version v1/v2, message event hoặc module có fixture khác nhau. Dùng một base class “ôm tất cả” dễ dẫn đến cấu hình bảo mật sai, state setup xung đột, Spring context nặng và những test chỉ chạy được theo một thứ tự tình cờ. **Ánh xạ nhóm hợp đồng tới đúng lớp cơ sở** giúp generated tests kế thừa cấu hình test và fixture phù hợp với từng nhóm.

Bài học thuộc chương **Sinh kiểm thử provider** của module kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là hiểu luồng sinh test, tổ chức nhóm contract, phân biệt `baseClassForTests` và `baseClassMappings`, cấu hình Maven/Gradle, thiết kế base class cho Spring MVC và message, và kiểm soát tính cô lập khi đưa các test sinh tự động vào CI/CD.

## 1. Vì sao generated test cần lớp cơ sở?

Một contract HTTP minh họa:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Đọc đơn hàng đã tồn tại"
    request {
        method GET()
        urlPath("/api/orders/O-700")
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
            orderId: "O-700",
            status : "PAID"
        ])
    }
}
```

Contract nói **gọi gì** và **kỳ vọng gì**, nhưng chưa nói:

- Provider Spring Boot phải được khởi động bằng `@SpringBootTest` hay kiểm thử slice nào?
- Test gửi HTTP qua `MockMvc`, cổng ngẫu nhiên, hay WebTestClient?
- Đơn `O-700` được insert vào database test khi nào?
- Đồng hồ, UUID generator, external HTTP clients và message broker được thay bằng gì?
- Endpoint bảo mật dùng identity nào?
- Làm thế nào để cleanup sau test và tránh race condition?

Những phần đó là trách nhiệm của **test base và môi trường test**. Base class có thể khai báo annotation Spring Test, inject bean, cấu hình Rest Assured, chuẩn bị fixture, cung cấp helper hoặc trigger method mà generated test sử dụng.

## 2. Sơ đồ luồng: contract → generated test → base class → provider

```mermaid
flowchart TD
    A[Contract DSL trong repository]
    B[SCC Maven/Gradle plugin]
    C[Generated provider test]
    D[Quy tắc ánh xạ base class]
    E[Base class nhóm HTTP public]
    F[Base class nhóm HTTP admin]
    G[Base class nhóm message]
    H[Provider Spring Boot/test context]
    A --> B --> C
    B --> D
    D --> E
    D --> F
    D --> G
    C --> H
    E --> H
    F --> H
    G --> H
```

SCC thường biến mỗi contract thành code test trong thư mục generated sources của build. Test được sinh có thể kế thừa một lớp cơ sở được cấu hình; constructor/annotations/helper ở base làm cho test có điều kiện chạy. **Ánh xạ base class không thay đổi nội dung request/response của contract**: nó thay đổi phần hạ tầng và setup mà generated test sử dụng.

Mô hình ở mức khái niệm:

```java
// Minh họa dạng test được sinh, không phải output chính xác
// của một phiên bản Spring Cloud Contract cụ thể.
public class GetExistingOrderTest extends PublicHttpContractBase {
    @Test
    void validateGetExistingOrder() {
        // Generated code: gửi GET và assert response từ contract.
    }
}
```

Nếu cùng contract đó vô tình kế thừa `MessageContractBase` hoặc `AdminHttpContractBase`, test có thể không có đúng HTTP target, không được inject bean phù hợp hoặc mang nhầm security context.

## 3. Một base class mặc định hoạt động như thế nào?

Khi các hợp đồng cùng dùng một kiểu test và fixture chung, có thể cấu hình `baseClassForTests`. Ví dụ cho Maven plugin:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
        <baseClassForTests>
            com.acme.orders.contract.BaseOrderContractTest
        </baseClassForTests>
    </configuration>
</plugin>
```

`SPRING_CLOUD_CONTRACT_VERSION` là placeholder, cần thay bằng phiên bản plugin thực được dự án quản lý; đồng bộ phiên bản SCC, Spring Boot, Java, JUnit và plugin. Trường cấu hình chính:

| Cấu hình | Ý nghĩa |
|---|---|
| `baseClassForTests` | FQN của lớp cơ sở dùng chung cho generated provider tests |
| `testFramework` | Framework test mà plugin dùng để sinh test, ví dụ JUnit 5 |
| `testMode` | Cách generated HTTP test tương tác với ứng dụng, ví dụ MockMvc |
| `baseClassMappings` | Tập quy tắc ánh xạ nhóm contract sang các base class khác nhau |
| `basePackageForTests` | Package đích cho generated tests, khi cần kiểm soát vị trí output; không đồng nghĩa mapping base class |

Với một base class mặc định, tất cả test thuộc phạm vi cấu hình liên quan có thể kế thừa cùng lớp. Cách này đơn giản nhưng bắt đầu gây trở ngại nếu nhóm contract cần cấu hình khác nhau.

### Khi nào một base class là đủ?

- Mọi hợp đồng là HTTP qua cùng một `MockMvc` target.
- Các endpoint dùng cùng kiểu security setup.
- Các fixture có thể dùng chung helper mà không xung đột dữ liệu.
- Không có nhóm messaging hoặc workflow có nhu cầu test target khác.
- Bật song song không làm shared state thay đổi giữa các test.

Nếu một trong các điều kiện này không còn đúng, xem xét chia base class theo nhóm thay vì thêm nhiều nhánh `if`/`switch` dựa vào tên test.

## 4. Chọn tiêu chí chia nhóm contract

Nhóm contract nên được xác định từ **nhu cầu kỹ thuật của provider test**, không chỉ theo sở thích đặt folder:

| Nhóm | Vì sao cần tách base | Ví dụ cấu hình |
|---|---|---|
| Public HTTP | Không có security context admin; data fixtures public | `PublicHttpContractBase` |
| Admin HTTP | Cần authentication/authorization và fixture quản trị | `AdminHttpContractBase` |
| Legacy API v1 | Serialization, compatibility hoặc routes riêng | `LegacyV1ContractBase` |
| Internal HTTP | Có test profile hoặc stubs cho downstream khác | `InternalHttpContractBase` |
| Messaging | Cần message verifier/trigger và broker test adapter | `OrderMessageContractBase` |
| Tách theo bounded context | Customer và order có database/fixture khác nhau | `CustomerContractBase`, `OrderContractBase` |

Mục tiêu của việc chia nhóm là **kế thừa đúng hạ tầng, không lặp hoặc lẫn setup**. Đừng tạo base class mới cho từng file contract nếu chúng dùng cùng context; việc đó làm tăng số lớp và chi phí bảo trì. Ngược lại, đừng ép nhóm không liên quan dùng một base class chỉ vì muốn giảm số file.

### Cấu trúc thư mục minh họa

```text
src/test/resources/contracts/
├── public-api/
│   ├── get-order.groovy
│   └── create-order.groovy
├── admin-api/
│   ├── list-audit.groovy
│   └── change-order-status.groovy
└── messaging/
    ├── order-created.groovy
    └── order-cancelled.groovy
```

Đây là ví dụ tổ chức source contracts; không phải yêu cầu SCC bắt buộc có ba folder với tên cố định. Điều quan trọng là đường dẫn/package mà plugin xác định cho mỗi contract có thể được ánh xạ **ổn định, rõ ràng** tới nhóm base test.

## 5. Từ contract path đến class mapping

Ở SCC Maven plugin, `baseClassMappings` có thể cung cấp các `baseClassMapping` theo regex của contract package và lớp cơ sở đích. Về ý nghĩa:

```text
Contract package/path thuộc nhóm public HTTP
    => com.acme.orders.contract.PublicHttpContractBase

Contract package/path thuộc nhóm admin HTTP
    => com.acme.orders.contract.AdminHttpContractBase

Contract package/path thuộc nhóm messaging
    => com.acme.orders.contract.OrderMessageContractBase
```

**Phải phân biệt tên file, đường dẫn vật lý và package mà plugin dùng để ánh xạ.** Một cấu hình gọi `contractPackageRegex` là regex trên contract package (theo cách SCC suy ra từ layout/cấu hình), không nên mặc nhiên cho rằng regex đó áp vào toàn bộ Windows path hoặc tên file `.groovy`. Dấu chấm, dấu gạch chéo, cách chuẩn hóa tên folder và thứ tự áp dụng rule cần khớp phiên bản SCC.

Nếu folder có dấu gạch ngang như `public-api` hoặc `admin-api`, đường dẫn contract có thể không được ánh xạ thành package Java giống nguyên văn folder. Đối với mapping bằng regex, nên chọn nhóm folder/package đặt tên đơn giản và kiểm chứng output generated test: lớp nào thực sự được kế thừa? Không coi một regex đẹp mắt là bằng chứng mapping đang đúng.

## 6. Cấu hình Maven với `baseClassMappings`

Giả sử repository dùng nhóm package contract `publicapi`, `adminapi` và `events`. Một cấu hình Maven minh họa:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
        <baseClassMappings>
            <baseClassMapping>
                <contractPackageRegex>.*publicapi.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.PublicHttpContractBase
                </baseClassFQN>
            </baseClassMapping>
            <baseClassMapping>
                <contractPackageRegex>.*adminapi.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.AdminHttpContractBase
                </baseClassFQN>
            </baseClassMapping>
            <baseClassMapping>
                <contractPackageRegex>.*events.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.OrderEventContractBase
                </baseClassFQN>
            </baseClassMapping>
        </baseClassMappings>
    </configuration>
</plugin>
```

Các phần `baseClassMappings`, `baseClassMapping`, `contractPackageRegex` và `baseClassFQN` minh họa mô hình ánh xạ của SCC Maven plugin; phải đối chiếu XSD/cấu hình của **phiên bản SCC được dự án khóa**. Regex `.*publicapi.*` dễ hiểu nhưng có thể match nhầm `oldpublicapi`; trong dự án thực tế nên làm pattern chặt hơn và kiểm tra cách plugin xác định contract package. Mẫu trên không xác nhận rằng ba nhóm đã được map đúng khi chưa quan sát generated source.

### Cẩn thận khi dùng nhiều test mode

Trong cấu hình trên, `testMode=MOCKMVC` là lựa chọn mang tính plugin/test-generation, không phải quy tắc tự động thay đổi theo `baseClassFQN`. Việc map một contract `events` sang lớp base messaging **không tự biến HTTP MockMvc mode thành message verifier mode**.

Nếu một repository chứa cả HTTP và messaging contracts, phải xác định SCC version/plugin có hỗ trợ sinh tương ứng trong cùng build không, generated test gọi cơ chế nào và base class có cấu hình transport/trigger phù hợp không. Khi các nhóm yêu cầu test target hoặc lifecycle không tương thích, cân nhắc tách source set, module hoặc tác vụ sinh test, thay vì mong `baseClassMappings` điều khiển mọi thuộc tính của plugin.

### Không nên vừa có rule mơ hồ vừa dựa vào fallback

Nếu thêm `baseClassForTests` như một giá trị mặc định đồng thời khai báo `baseClassMappings`, cần biết chính xác plugin xử lý contract không match ra sao. Semantics fallback, sự ưu tiên của mapping và cách plugin báo lỗi có thể thay đổi theo version. Đừng giả định “rule đầu tiên thắng”, “rule cuối cùng thắng” hoặc “không match thì luôn dùng base mặc định” nếu chưa có bằng chứng từ generated source.

Khuyến nghị thực hành là chia nhóm **không chồng lấn**, có thể xác định mapping rõ cho mọi contract cần chạy, và kiểm tra danh sách generated tests sau bước generate.

## 7. Đặt package contract để regex dễ kiểm soát

Một layout sử dụng tên package đơn giản:

```text
src/test/resources/contracts/
  com/acme/orders/publicapi/
    get_paid_order.groovy
    create_order.groovy
  com/acme/orders/adminapi/
    change_order_status.groovy
    list_audit.groovy
  com/acme/orders/events/
    order_created.groovy
```

Tùy cách SCC plugin cấu hình `contractsDslDir`, package được suy ra từ thư mục và cách package/test class được sinh ra có thể khác. Đây là sơ đồ tổ chức có chủ đích để tránh ký tự khó xử lý; không mặc định SCC bắt buộc cấu trúc `com/acme/orders/...`.

Mục tiêu khi chọn regex:

1. Regex nhận diện **duy nhất** nhóm đích.
2. Không match nhầm contract nằm trong thư mục mang tên tương tự.
3. Không phụ thuộc absolute path trên máy developer hoặc Windows drive letter.
4. Khi chuyển folder contract, mapping có thể được review ngay trong cùng pull request.
5. Output generated test thể hiện đúng `extends PublicHttpContractBase` hoặc base tương ứng.

Ví dụ về rủi ro regex:

```text
Rule:    .*admin.*
Matches: adminapi             (mong muốn)
Matches: publicadminlegacy    (có thể không mong muốn)
Matches: nonadmin             (có thể không mong muốn)
```

Trong quy trình build của dự án, nên xác minh cả trường hợp match và non-match. Không dùng regex quá rộng chỉ để tránh lỗi “không tìm được lớp cơ sở”.

## 8. Base class HTTP công khai với Spring Boot và MockMvc

Nhóm `publicapi` có thể dùng Spring MVC và Rest Assured MockMvc. Base class minh họa:

```java
import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class PublicHttpContractBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private PublicOrderFixture fixture;

    @BeforeEach
    void setUpContractEnvironment() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        fixture.resetPublicOrders();
        fixture.insertPaidOrder("O-700");
    }
}
```

Đây là ví dụ cho nhóm test mà mọi interaction đều sử dụng fixture `O-700` và một Spring context cùng loại. Trong dự án thật, một group có thể có nhiều scenario khác nhau; không nhất thiết seed `O-700` cho tất cả contract. Nếu có cả “order exists” và “order does not exist”, dùng setup có chủ đích cho từng interaction và không để một `@BeforeEach` chung tạo dữ liệu gây mâu thuẫn với test 404.

Giải thích vai trò:

- `@SpringBootTest` khởi động application context phục vụ contract tests.
- `@AutoConfigureMockMvc` cung cấp `MockMvc` với cấu hình Spring MVC tương ứng.
- `RestAssuredMockMvc.mockMvc(mockMvc)` thiết lập target cho generated test sử dụng Rest Assured MockMvc trong chế độ này.
- `PublicOrderFixture` chuẩn bị dữ liệu test có thể lặp lại.
- `@BeforeEach` chạy trước từng generated test theo cấu hình JUnit 5/kế thừa method hợp lệ.

### Tính truy cập của method setup

Trong ví dụ, base và generated classes có thể được sinh trong những package khác nhau. Để tránh phụ thuộc vào chi tiết visibility/inheritance hoặc convention của JUnit version, có thể chọn `protected`/`public` cho setup helpers được generated code cần gọi trực tiếp. Method `@BeforeEach` của JUnit 5 có thể được kế thừa theo quy tắc của framework, nhưng không nên giả định một method package-private ở package khác có thể gọi trực tiếp từ generated source.

Nếu provider dùng WebFlux hoặc cần gửi HTTP qua cổng thật để kiểm tra filter/network stack, MockMvc base này không nhất thiết phù hợp. Chọn test mode và base tương thích với transport của ứng dụng.

## 9. Base class cho admin API và security context

Nhóm admin thường cần identity/authorization khác public API. Ví dụ (yêu cầu Spring Security Test và cấu hình filter chain tương ứng):

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import io.restassured.module.mockmvc.RestAssuredMockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "contract-admin", roles = "ADMIN")
public abstract class AdminHttpContractBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private AdminOrderFixture fixture;

    @BeforeEach
    void setUpAdminContractEnvironment() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        fixture.prepareAuditScenario();
    }
}
```

Đây là cách setup **security context cho test**, không phải bằng chứng rằng cơ chế xác thực JWT/OAuth production hoạt động đúng. Nếu contract kiểm tra `Authorization` header hoặc một token thật được parse bởi security filter, cần test tương ứng và không thay bằng mock user mà che hành vi cần bảo vệ.

Không copy nguyên `@WithMockUser(roles="ADMIN")` lên base class dùng cho public endpoints: test có thể vô tình vượt qua ràng buộc quyền và khiến contract coverage sai. Tách base class giúp group admin có security fixture rõ ràng, còn group public chạy với identity phù hợp.

### Khi nào dùng một lớp chung kế thừa?

Hai base có thể chia sẻ mã tạo `MockMvc` setup hoặc fixture helper không liên quan security:

```java
public abstract class CommonHttpContractSupport {
    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    protected void configureHttpTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}

@SpringBootTest
@AutoConfigureMockMvc
public abstract class PublicHttpContractBase
        extends CommonHttpContractSupport {
}

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(roles = "ADMIN")
public abstract class AdminHttpContractBase
        extends CommonHttpContractSupport {
}
```

Đây là biến thể **thiết kế khác**, không phải đoạn code để dán thêm vào ví dụ base trước vì có trùng tên class. Đặt setup chung ở một base hỗ trợ, giữ security và state riêng trong từng group. Với test chạy song song, chú ý Rest Assured MockMvc static state hoặc fixture singleton: nếu target/context khác nhau, chạy tách biệt hoặc dùng cách cấu hình không gây nhiễu.

## 10. Thiết kế fixture khác nhau cho từng nhóm

Lớp cơ sở không chỉ chứa annotation; nó là nơi nhóm test thiết lập state có thể tái lập:

```java
@Component
public class PublicOrderFixture {
    private final OrderRepository repository;

    public PublicOrderFixture(OrderRepository repository) {
        this.repository = repository;
    }

    public void resetPublicOrders() {
        repository.deleteById("O-700");
    }

    public void insertPaidOrder(String id) {
        repository.save(new Order(id, OrderStatus.PAID));
    }
}
```

Fixture admin có thể chuẩn bị audit record, role hoặc action history mà public fixture không cần:

```java
@Component
public class AdminOrderFixture {
    private final AuditRepository audits;

    public AdminOrderFixture(AuditRepository audits) {
        this.audits = audits;
    }

    public void prepareAuditScenario() {
        audits.deleteById("AUD-700");
        audits.save(new AuditRecord("AUD-700", "ORDER_STATUS_CHANGED"));
    }
}
```

Các domain entity/repository ở đây là ví dụ, phải phù hợp project thật. Có một điểm quan trọng: việc `deleteById` rồi `save` chưa đủ an toàn nếu nhiều test song song cùng sử dụng key `O-700` hoặc `AUD-700` trong cùng database. Chia base class không tự động mang lại **database isolation**. Cần chọn:

- Container/database/schema tách theo nhóm test hoặc theo worker.
- Namespace ID theo scenario/run khi dùng chung database.
- Transaction rollback chỉ khi cùng transaction boundary.
- Cleanup đúng phạm vi dữ liệu do scenario sở hữu.
- Tắt chạy song song cho nhóm không thể cô lập, kèm lý do rõ.

### Tránh setup có điều kiện dựa trên tên generated test

Một base có kiểu:

```java
@BeforeEach
void setup(TestInfo info) {
    if (info.getDisplayName().contains("Paid")) {
        // Insert paid order.
    } else if (info.getDisplayName().contains("NotFound")) {
        // Delete order.
    }
}
```

phụ thuộc vào convention đặt tên generated test. Khi generator thay đổi tên phương thức hoặc contract được rename, fixture có thể sai âm thầm. Tốt hơn là tổ chức fixture theo nhóm nhỏ với setup rõ, hoặc dùng cơ chế hook/metadata được SCC version hỗ trợ khi từng contract có precondition riêng.

## 11. Nhóm theo API version và serialization contract

Có dự án duy trì cả `/api/v1/orders` và `/api/v2/orders` trong thời gian migration. Hai nhóm có thể dùng cùng business service nhưng DTO/serializer và schema khác:

| Nhóm | Contract kỳ vọng | Điều base class cần chuẩn bị |
|---|---|---|
| v1 | `order_id` (snake_case), status v1 | Test profile hoặc serializer compatibility |
| v2 | `orderId` (camelCase), status mở rộng | New serializer/config và fixture tương ứng |
| admin v2 | Header bảo mật và audit fields | Security context/fixture audit |

Nếu provider chạy cùng một application context phục vụ cả v1/v2, có thể dùng chung base class HTTP và chỉ chia contract folder để quản lý; không cần tạo base riêng nếu setup giống nhau. Nhưng nếu v1 cần custom configuration hoặc migration fixture khác, mapping theo nhóm giúp tránh điều kiện rối trong một class.

Ví dụ:

```text
contracts/com/acme/orders/api/v1/
    get_order.groovy
contracts/com/acme/orders/api/v2/
    get_order.groovy

Expected:
  v1 generated tests -> LegacyApiContractBase
  v2 generated tests -> CurrentApiContractBase
```

Không tự suy rằng package `api.v1` luôn ánh xạ được bằng pattern `.*v1.*` mà không có collision. Quy tắc matcher cần xem xét cả các version dạng `v10` và folder tên `migrationv1legacy`. Tốt nhất là viết quy tắc đủ chặt theo package segments và quan sát generated test output.

## 12. Nhóm message contracts khác HTTP contracts

SCC có thể kiểm tra message/event contracts khi cấu hình verifier và messaging integration phù hợp. Một contract message mô tả điều gì kích hoạt message, nơi gửi và body/headers kỳ vọng.

Ví dụ ý tưởng trong Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        body([
            eventType: "OrderCreated",
            orderId: "O-700"
        ])
    }
}
```

Trong một số cách dùng SCC messaging DSL, `triggeredBy(...)` dẫn tới phương thức được gọi trên base class/generated test context. Ví dụ base:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderEventContractBase {

    @Autowired
    private OrderEventPublisher publisher;

    public void triggerOrderCreated() {
        publisher.publishOrderCreated("O-700");
    }
}
```

Ở đây `OrderEventPublisher` phải là code ứng dụng thật hoặc adapter cần xác minh; test messaging infrastructure phải capture được event theo contract. Annotation/import `@AutoConfigureMessageVerifier`, transport integration (Kafka/RabbitMQ/Spring Integration, v.v.) và generated trigger code tùy SCC version. Không nên copy ví dụ rồi mặc định mọi broker đều tự được kết nối.

### Không tái sử dụng HTTP base cho message nếu transport khác

Nhóm HTTP dùng `RestAssuredMockMvc.mockMvc(mockMvc)` để gửi request. Message verifier có thể cần:

- Channel/broker destination test.
- Trigger method phát message.
- Stub/fake các dependency bên ngoài publisher.
- Cấu hình test transaction để event được publish/capture đúng lúc.
- Cơ chế chờ async event có timeout hữu hạn.

Nếu generated message tests kế thừa HTTP base, chúng có thể compile nhưng không nhận được event, hoặc dùng nhầm setup không liên quan. Ngược lại, không áp dụng message base cho test controller HTTP. **Mapping đúng base class là điều kiện cần, không thay thế cấu hình transport tương thích.**

## 13. Gradle: cùng ý tưởng, DSL cấu hình khác Maven

SCC cũng cung cấp plugin Gradle. Ý tưởng vẫn là chọn lớp cơ sở theo regex nhóm contract, nhưng cách khai báo có thể khác giữa các phiên bản Gradle/plugin. Phác thảo theo phong cách Groovy DSL:

```groovy
contracts {
    // Cú pháp là phác thảo có chủ đích:
    // dùng properties/tasks đúng với plugin version của dự án.
    baseClassMappings {
        baseClassMapping(
            ".*publicapi.*",
            "com.acme.orders.contract.PublicHttpContractBase"
        )
        baseClassMapping(
            ".*adminapi.*",
            "com.acme.orders.contract.AdminHttpContractBase"
        )
    }
}
```

Trước khi đưa vào `build.gradle` hoặc `build.gradle.kts`, cần xác định API plugin tương ứng: property dạng setter, extension DSL, tên method mapping, test framework và thứ tự task có thể thay đổi. Ví dụ trên **không đại diện một cấu hình Gradle đã được kiểm chứng chạy**, mà giải thích mapping logic tương ứng với ví dụ Maven.

Trong Gradle, cũng phải chắc chắn generated sources được compile và generated tests được chạy trong lifecycle mà CI gọi. Nếu có nhiều source set hoặc module con, mỗi nơi cần version/contract source phù hợp; không assume cấu hình ở root tự động áp dụng cho mọi child project.

## 14. `basePackageForTests` không phải `baseClassMappings`

Hai tham số có chữ “base” dễ bị nhầm:

| Thuộc tính | Vai trò |
|---|---|
| `basePackageForTests` | Điều khiển package/vị trí package của generated tests, theo cách plugin áp dụng |
| `baseClassForTests` | Lớp cha chung mà generated tests kế thừa |
| `baseClassMappings` | Chọn lớp cha khác nhau dựa trên contract package regex |
| `contractsDslDir` | Đường dẫn gốc contract DSL, khi cần override |
| `testMode` | Chế độ test target/transport để sinh HTTP provider tests |

Đổi `basePackageForTests` không tự làm test của `adminapi` kế thừa `AdminHttpContractBase`. Tương tự, đặt base class trong một package gần generated test package không tạo mapping tự động nếu plugin không có quy tắc tương ứng.

### Khi code sinh ra không tìm thấy lớp base

Ví dụ generated test có:

```java
public class GetOrderTest extends PublicHttpContractBase {
}
```

nhưng lớp `PublicHttpContractBase` không được compile hoặc nằm trong package khác:

- Kiểm tra FQN trong `baseClassFQN`.
- Kiểm tra Java test source set chứa base class.
- Kiểm tra module chứa base class có nằm trên test classpath.
- Kiểm tra imports/generated package của test.
- Không sửa trực tiếp generated source; chỉnh plugin config/source và generate lại.

Lỗi `cannot find symbol: PublicHttpContractBase` là lỗi cấu hình/classpath, không đồng nghĩa provider không tuân theo contract.

## 15. Xác minh mapping thực tế ở generated source

Cấu hình XML/Groovy chỉ thể hiện **ý định**. Điều cần quan sát trong quá trình phát triển dự án là generated test có kế thừa đúng base class không. Với mỗi nhóm, chọn ít nhất một contract đại diện và xác định:

```text
Contract source:
  .../contracts/com/acme/orders/publicapi/get_order.groovy

Expected generated class:
  .../generated-test-sources/.../GetOrderTest.java

Expected inheritance:
  extends com.acme.orders.contract.PublicHttpContractBase
```

Quy trình kiểm tra khi cấu hình SCC trong repository:

1. Khóa version SCC plugin và chọn cấu hình Maven/Gradle tương ứng.
2. Đảm bảo contract source được plugin đọc đúng từ thư mục nguồn.
3. Thực thi tác vụ generate tests bằng quy trình build của dự án.
4. Mở generated test của từng nhóm.
5. Kiểm tra `extends` và package/import tương ứng với `baseClassFQN`.
6. Compile/run generated tests trong môi trường test.
7. Kiểm tra cả các contract **không thuộc nhóm** để phát hiện regex match sai.

Đây là **quy trình thực hành cho dự án**, không phải một tác vụ đang được thực thi khi soạn bài học. Generated output không nên được chỉnh tay vì lần generate sau có thể ghi đè.

### Bảng bằng chứng mapping

Một nhóm có thể lưu bảng kiểm soát trong tài liệu build:

| Contract group | Generated test đại diện | Expected base | Actual base |
|---|---|---|---|
| Public HTTP | `GetOrderTest` | `PublicHttpContractBase` | Đối chiếu output |
| Admin HTTP | `ChangeOrderStatusTest` | `AdminHttpContractBase` | Đối chiếu output |
| Messaging | `OrderCreatedTest` | `OrderEventContractBase` | Đối chiếu output |
| Legacy v1 | `GetLegacyOrderTest` | `LegacyApiContractBase` | Đối chiếu output |

Không cần kiểm tra thủ công mọi file mỗi lần nếu CI có guard tự động và plugin version cố định; nhưng khi đổi layout, regex hoặc upgrade plugin, việc đối chiếu generated source là cách nhanh nhất tìm lỗi mapping.

## 16. Base class không tự động hiểu precondition của từng contract

Một nhầm lẫn phổ biến: chỉ cần tạo `BaseOrderContractTest` với helper:

```java
public void orderExists() {
    fixture.insertOrder("O-700", OrderStatus.CREATED);
}
```

thì SCC sẽ tự tìm và gọi phương thức đó khi contract cần order. **Không đúng theo mặc định.** Base class được generated test kế thừa, nhưng việc gọi setup helper cần có lifecycle `@BeforeEach`, hook/DSL được hỗ trợ hoặc generated test code thực sự gọi method đó.

Ví dụ hai contract khác nhau:

```text
GET /orders/O-700
  Expected HTTP 200, order exists

GET /orders/O-404
  Expected HTTP 404, order does not exist
```

Nếu base luôn insert cả `O-700` và `O-404` trước mọi test, case 404 có thể bị phá. Tách group “success” và “not found” có thể giảm mâu thuẫn nhưng không cần thiết cho mọi repository; tổ chức setup theo scenario thường linh hoạt hơn.

Các lựa chọn:

- Fixture độc lập với dữ liệu có ID không đụng nhau và được chuẩn bị theo từng test.
- Hook lifecycle có logic setup tường minh, không dựa vào tên generated test nếu tránh được.
- Contract DSL kết nối tới setup/trigger API đúng phiên bản SCC hỗ trợ.
- Phân nhóm contract thành các base riêng khi nhu cầu context/fixture thực sự khác nhau.
- Test framework extension/helper có contract metadata đáng tin cậy.

### Phân biệt với Pact provider state

Trong Pact JVM, consumer khai báo provider state như `given("an order exists")` và provider verifier tìm `@State("an order exists")` để chuẩn bị fixture. **SCC `baseClassMappings` không phải Pact `@State` mapping**: một bên chọn lớp Java mà generated test kế thừa, một bên điều khiển precondition của một Pact interaction.

Nếu một service sử dụng cả Pact và Spring Cloud Contract, đừng nhầm annotation `@State` của Pact với cơ chế hook mà SCC generated tests sẽ gọi. Có thể tái sử dụng fixture nghiệp vụ thuần Java, nhưng lớp test entrypoint và lifecycle thuộc từng framework.

## 17. Test context, dependency injection và lifecycle

Một base class có thể dùng `@SpringBootTest` và `@TestConfiguration` để thay clock, ID generator, external client:

```java
@TestConfiguration
public class ContractTestDependencies {
    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:15:30Z"),
            ZoneOffset.UTC
        );
    }
}
```

Base class có thể import cấu hình đó:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(ContractTestDependencies.class)
public abstract class PublicHttpContractBase {
    // Setup HTTP target and isolated fixtures.
}
```

Những ví dụ này thể hiện **cấu hình thay dependency cho test**, không phải yêu cầu tất cả nhóm đều phải dùng `Clock.fixed`. Nếu nhóm admin cần time semantics khác, dùng cấu hình riêng; đừng mutate cùng bean singleton `Clock` giữa các test song song.

### Spring context caching

Spring TestContext có thể cache ApplicationContext giữa các lớp test cùng cấu hình. Điều này cải thiện tốc độ nhưng cũng tạo nguy cơ nếu:

- Một test sửa trạng thái của singleton bean dùng chung.
- Fake external client có interaction state chưa reset.
- Clock mutable tiếp tục được advance từ test trước.
- Fixture dùng static map không reset.
- Base class chung thiết lập Rest Assured MockMvc static target khác nhau giữa hai test chạy song song.

Giải pháp ưu tiên: fixture idempotent, dữ liệu theo scenario, bean immutable hoặc state reset có kiểm soát. `@DirtiesContext` có thể hữu ích cho trường hợp đặc biệt, nhưng làm tăng chi phí tạo context và không thay thế việc thiết kế isolation đúng.

### Transaction visibility

Với MockMvc, request thường chạy trong test/application context gần test hơn so với HTTP server thật. Với `RANDOM_PORT`, request xử lý ở server thread/transaction khác; dữ liệu do fixture ghi nhưng chưa commit có thể không thấy được. Một test `@Transactional` rollback ở test method không bảo đảm rollback thao tác HTTP server thread.

Do đó, mapping base class phải đi kèm lựa chọn test mode và transaction setup phù hợp. Một class kế thừa đúng `PublicHttpContractBase` vẫn có thể FAIL nếu fixture không được commit hoặc database dùng chung bị test khác xóa.

## 18. Khác nhau giữa HTTP MockMvc và HTTP qua cổng thật

Nếu provider có Spring MVC controller, MockMvc giúp test nhanh và không cần mở cổng mạng. Nhưng một số tích hợp cần network stack thật: reverse-proxy behavior, server filters, compression, TLS, HTTP client config hoặc WebFlux.

| Phương thức test | Base cần có | Phạm vi được kiểm tra | Lưu ý |
|---|---|---|---|
| MockMvc | `@AutoConfigureMockMvc` + RestAssuredMockMvc setup | Spring MVC stack trong test context | Không xác minh mọi thành phần mạng thực |
| Embedded HTTP server | `@SpringBootTest(RANDOM_PORT)` + HTTP target | Đường đi qua HTTP port của app | Transaction visibility/port lifecycle |
| WebFlux/WebTestClient | Reactive test setup tương ứng | Reactive routes/codecs | Không cấu hình như MockMvc nếu stack khác |
| Message verifier | Message capture/trigger adapter | Output message và metadata | Broker/async test setup riêng |

Ánh xạ base class giải quyết **ai setup hạ tầng test**. Nó không tự đổi generated test HTTP client nếu plugin đã sinh theo `testMode` không tương thích. Nếu các nhóm cần test mode thực sự khác nhau, cân nhắc tổ chức riêng build/module/source set hoặc cấu hình generation mà plugin version hỗ trợ.

## 19. Regex chồng lấn, fallback và contract bị bỏ sót

Đây là một trong những lỗi khó phát hiện nhất khi nhóm contract tăng số lượng. Ví dụ:

```text
Rule A: .*api.*
Rule B: .*adminapi.*

Contract: com.acme.orders.adminapi.changeOrder

Both rules may match.
```

Tùy cách plugin lựa chọn rule, generated test có thể nhận base không mong muốn. Nếu plugin version không xác định một hành vi selection duy nhất trong tài liệu, **không dựa vào thứ tự khai báo** để “giải quyết” chồng lấn.

Nên có nguyên tắc:

1. Các nhóm cần base khác nhau phải có regex không giao nhau.
2. Nhóm mới có ít nhất một contract chứng minh rule được áp dụng.
3. Mỗi contract thuộc một nhóm có base rõ ràng.
4. Contract được chuyển thư mục phải cập nhật mapping trong cùng thay đổi.
5. Không dùng fallback không được hiểu rõ để che thiếu rule.
6. Kiểm tra số generated tests so với số interactions/contract files kỳ vọng.

### “Không có generated test” nguy hiểm hơn compile error

Khi compile error xảy ra, CI thường đỏ và dễ thấy. Nhưng khi một nhóm contract bị bỏ qua vì source path hoặc plugin config sai, build có thể báo xanh với **0 test được thực thi**. Cần guard kiểm soát test discovery và số lượng interactions, thay vì chỉ dựa vào exit code của Maven/Gradle.

Không dùng `-DskipTests` hoặc cấu hình exclude test classes do generator tạo ở release-critical verification job. Nếu hợp đồng chưa được xác minh, artifact không nên được tuyên bố đã có provider contract evidence.

## 20. CI/CD: bảo vệ từng nhóm contract trong pipeline provider

Trong module thực hành Pact, Pact Broker và Spring Cloud Contract, generated provider tests thường được chạy trong build của provider trước khi publish artifact/stub hoặc deploy. Khi một repository có nhiều nhóm contract, pipeline cần đảm bảo **mọi nhóm bắt buộc đều được sinh và chạy**.

```mermaid
flowchart TD
    A[Commit contract DSL và provider code]
    B[Compile source + test dependencies]
    C[Generate provider tests]
    D[Kiểm tra output từng nhóm]
    E[Chạy generated tests]
    F{Mọi nhóm bắt buộc PASS?}
    G[Package và publish stub artifacts]
    H[Deploy artifact theo release gate]
    I[Fail build và phân loại lỗi]
    A --> B --> C --> D --> E --> F
    F -->|Có| G --> H
    F -->|Không| I
```

Các điểm kiểm soát phù hợp:

- Plugin version được khóa và tương thích với Spring Boot/JUnit.
- Contract source paths và DSL formats được plugin đọc đúng.
- Mapping regex của các nhóm có thể được kiểm tra qua generated classes.
- Generated tests nằm trên test compile/runtime classpath.
- Mỗi nhóm cần có test thực thi, tránh “0 tests” được đánh dấu xanh.
- Test fixture có database và external dependencies cô lập.
- Nếu publish stub JAR, stub được sinh từ cùng contract revision đã dùng tạo provider tests.
- Artifact được publish/deploy mang version bất biến; không trộn generated tests của commit cũ với implementation mới.

### Example contract matrix cho CI

| Nhóm | Số contract mục tiêu (minh họa) | Expected base | Gate |
|---|---:|---|---|
| publicapi | 6 | `PublicHttpContractBase` | Không thiếu generated tests, PASS |
| adminapi | 4 | `AdminHttpContractBase` | Security fixture đúng, PASS |
| events | 3 | `OrderEventContractBase` | Message trigger/capture PASS |
| legacyv1 | 2 | `LegacyApiContractBase` | Serialization v1 PASS |

Số lượng trong bảng là **giả định minh họa**, không phải số liệu của repository được giao. Trong một dự án thật, số lượng có thể thay đổi khi thêm/bớt contract; gate nên đo theo source hiện hành và metadata của test suite, không hard-code số lỗi thời rồi bỏ qua tương tác mới.

## 21. Những triệu chứng lỗi và cách khoanh vùng

| Triệu chứng | Nguyên nhân khả dĩ | Điểm cần xem |
|---|---|---|
| Generated test extends sai lớp | Regex match nhầm hoặc mapping precedence | `contractPackageRegex`, generated `extends` |
| Generated test không extends lớp nào mong muốn | Rule không match, fallback không đúng kỳ vọng | Package contract mà plugin xác định |
| Compile `cannot find symbol: BaseClass` | FQN hoặc test classpath sai | `baseClassFQN`, test source set |
| `NoSuchBeanDefinitionException` | Base import sai Spring context hoặc thiếu bean | `@SpringBootTest`/`@Import` |
| Test gửi request nhưng luôn 404 | Target/route sai hoặc fixture thiếu | Test mode, path, dữ liệu seed |
| Admin API 403 dù contract expected 200 | Security fixture/test filter khác nhau | Admin base, user roles, security config |
| Public API PASS khi không nên PASS | Base có mock admin identity quá rộng | Group public và auth verification |
| Message test không nhận được event | Trigger không được gọi hoặc capture adapter sai | `triggeredBy`, message verifier config |
| Test chỉ FAIL khi chạy song song | Shared database/static target/clock | Isolation theo scenario |
| Test FAIL khi chạy server thật nhưng PASS với MockMvc | Transaction chưa commit hoặc network behavior khác | HTTP test mode, transaction boundary |
| Build PASS với 0 generated tests | Contract path hoặc test discovery sai | Plugin lifecycle, test reports |
| Stub response không khớp provider | Stub mapping sinh từ contract khác revision hoặc provider test chưa chạy | Contract revision, generated tests, artifact |

Khi lỗi xảy ra, đi theo thứ tự:

1. **Contract có được plugin đọc?**
2. **Generated test có được tạo?**
3. **Generated test extends đúng base?**
4. **Base có compile và load đúng Spring context?**
5. **Fixture/hook có chạy trước interaction đúng không?**
6. **Provider request/message target đã được cấu hình phù hợp chưa?**
7. **Actual response/message vi phạm contract hay chỉ test setup sai?**

Không sửa contract expectation để làm test xanh trước khi xác định lỗi bắt nguồn từ việc chọn sai base class hay môi trường test.

## 22. Quyết định nhanh: giữ chung hay tách base class?

```mermaid
flowchart TD
    A[Các contract có cùng test mode và Spring context?]
    B{Cùng security và dependency setup?}
    C{Fixture có thể cô lập trong cùng nhóm?}
    D[Dùng một base chung và helper rõ ràng]
    E[Phân nhóm theo nhu cầu hạ tầng]
    F[Mapping package regex sang base riêng]
    G[Quan sát generated extends và test result]
    A -->|Có| B
    A -->|Không| E
    B -->|Có| C
    B -->|Không| E
    C -->|Có| D
    C -->|Không| E
    E --> F --> G
```

**Cùng test mode và context** chưa đủ để bắt buộc dùng một base. Có thể tách để security/fixture dễ hiểu, nhưng không nên chia theo mọi endpoint một cách máy móc.

Nếu khác transport hoặc plugin test mode, `baseClassMappings` chỉ giải quyết lựa chọn lớp cha; cần thêm quyết định tổ chức module/build để bảo đảm generated test tương thích với transport. Tách nhóm bằng regex không làm Spring MVC biến thành Kafka verifier.

## 23. Tình huống thực hành: ba nhóm cùng một provider

Giả sử `order-service` có:

```text
HTTP public:
  GET /api/orders/O-700
  POST /api/orders

HTTP admin:
  PATCH /admin/orders/O-700/status
  GET /admin/audit

Messaging:
  OrderCreated event
```

Yêu cầu test:

- Public API đọc dữ liệu đơn trong database test với account thường.
- Admin API cần quyền `ADMIN` và audit fixture.
- Messaging phải trigger code publish `OrderCreated` và xác minh message.

Thiết kế:

| Nhóm contract | Base class | Điều được tập trung |
|---|---|---|
| `publicapi` | `PublicHttpContractBase` | MockMvc, public fixtures |
| `adminapi` | `AdminHttpContractBase` | MockMvc, admin identity/audit fixtures |
| `events` | `OrderEventContractBase` | Trigger và message verification |

Một quy trình triển khai:

1. Đặt contract vào package/folder nhóm rõ ràng.
2. Khai báo mapping phù hợp trong plugin config.
3. Cung cấp Java base classes trong test source set.
4. Cấu hình fixture và target phù hợp cho từng nhóm.
5. Xem generated `extends` cho ít nhất một contract mỗi nhóm.
6. Chạy generated tests và xác nhận số lượng test không bằng 0.
7. Publish stub artifact sau khi provider verification đạt chính sách CI.
8. Nếu một contract chuyển từ public sang admin, cập nhật folder, mapping và test security cùng thay đổi.

Đừng cố gắng để một base class cho cả ba nhóm rồi kiểm tra tên test trong `@BeforeEach`. Cách đó làm provider test khó đọc, dễ rò security context và khó debug khi plugin thay đổi cách đặt tên generated class.

### Câu hỏi kiểm tra hiểu bài

**Tình huống A:** Một contract nằm trong `adminapi` nhưng generated test kế thừa `PublicHttpContractBase`. Nên sửa response matcher hay mapping? **Trả lời:** xem lại package regex và base mapping trước; response matcher không quyết định lớp cha.

**Tình huống B:** Generated admin test kế thừa đúng base nhưng luôn 403. Có nên đổi expected status thành 403? **Trả lời:** chưa; kiểm tra security setup và contract semantics. Nếu interaction yêu cầu admin đã xác thực, 403 có thể là lỗi fixture/context.

**Tình huống C:** Messaging test kế thừa đúng `OrderEventContractBase` nhưng không nhận message. Có phải base mapping đã đủ? **Trả lời:** không; cần xác minh trigger, message verifier integration, destination, transaction/async timing.

**Tình huống D:** Provider build xanh nhưng không có generated test `events` nào chạy. Có thể publish message stub và coi verified? **Trả lời:** không theo gate đòi provider evidence; phải xác định vì sao nhóm event không được sinh/chạy.

## 24. Checklist ánh xạ nhóm hợp đồng tới base class

- [ ] Xác định nhóm contract theo nhu cầu test mode, security, fixture hoặc bounded context.
- [ ] Không tạo quá nhiều base classes khi chúng thực sự có cùng hạ tầng.
- [ ] Contract source directory/package được plugin xác định rõ.
- [ ] `baseClassForTests` chỉ dùng làm base mặc định khi phù hợp với toàn bộ phạm vi.
- [ ] `baseClassMappings` có rule tường minh và không chồng lấn cho nhóm cần base riêng.
- [ ] `contractPackageRegex` được hiểu theo package do plugin dùng, không nhầm absolute file path.
- [ ] `baseClassFQN` trỏ tới class đã compile trên test classpath.
- [ ] Base class dùng đúng annotation Spring Test và target HTTP/message.
- [ ] Test framework/JUnit version và `testMode` tương thích với generated source.
- [ ] Không giả định base mapping tự thay đổi plugin test mode.
- [ ] Security context của admin không rò sang nhóm public.
- [ ] Fixture setup theo scenario, idempotent và không phụ thuộc tên generated test.
- [ ] Không dùng Pact `@State` như cơ chế ánh xạ base class của SCC.
- [ ] Database, clock, ID generator và fake dependencies được cô lập.
- [ ] Không dùng shared static mutable target trong các group chạy song song không kiểm soát.
- [ ] Mỗi nhóm có generated test thực sự kế thừa đúng base, không có missing/unmapped group.
- [ ] CI phát hiện zero tests và test compile failure.
- [ ] Stub artifact và provider tests sinh từ cùng contract revision và đúng application version.
- [ ] Không sửa generated test/stub bằng tay để khắc phục mapping.
- [ ] Khi đổi folder, regex hoặc nâng SCC plugin, đánh giá lại generated `extends` và integration setup.

**Ghi nhớ:** trong Spring Cloud Contract, contract DSL mô tả giao ước; **generated provider test** thực thi giao ước; còn **base test class** cung cấp Spring context, HTTP/message target và dữ liệu tiền điều kiện. `baseClassForTests` phù hợp với một hạ tầng chung, trong khi `baseClassMappings` chọn base riêng theo nhóm contract. Mapping đúng giúp test chạy đúng môi trường và dễ bảo trì, nhưng không tự giải quyết state per interaction, isolation, transport hoặc compatibility. Hãy quản lý regex rõ ràng, đọc generated source để xác nhận inheritance và đưa mọi nhóm bắt buộc qua verification gate trước khi phát hành provider/stub trong CI/CD.
