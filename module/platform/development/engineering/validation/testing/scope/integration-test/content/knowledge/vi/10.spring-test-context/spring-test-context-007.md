# @DirtiesContext và trường hợp cần đặt lại context

> **Chương:** Spring TestContext  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích cách **Spring TestContext Framework** cache và tái sử dụng **ApplicationContext** giữa các bài kiểm thử.
2. Hiểu **@DirtiesContext** làm gì, lựa chọn **methodMode**, **classMode** và **hierarchyMode** trong tình huống thích hợp.
3. Phân biệt việc **đặt lại Spring context** với **rollback transaction**, **xóa fixture**, **reset mock**, **khởi động lại Testcontainers** và **dọn message Kafka**.
4. Nhận diện những trường hợp context thật sự bị thay đổi hoặc chứa trạng thái không thể cô lập bằng cách nhẹ hơn.
5. Thiết kế JUnit/Spring integration test có dependency thật, vòng đời context/container tương thích, hiệu năng và tính ổn định phù hợp CI.

## 1. Vấn đề: context được tái sử dụng, nhưng state của test có thể thay đổi

Một integration test với **@SpringBootTest** thường phải nạp cấu hình, tạo bean, khởi tạo datasource, chạy một số cơ chế khởi tạo ứng dụng và thiết lập các thành phần như HTTP controller, repository hoặc message listener. Công việc này tốn thời gian đáng kể so với unit test thuần.

Vì vậy, Spring TestContext có cơ chế **cache ApplicationContext**: các test có cấu hình tương đương có thể dùng lại context đã tạo, thay vì khởi động toàn bộ ứng dụng cho từng test method.

Cache có lợi về tốc độ, nhưng phát sinh một câu hỏi quan trọng:

> **Nếu một test làm thay đổi bean singleton, cấu hình động hoặc thành phần bên trong context, test khác dùng lại context có còn được chạy trên trạng thái khởi đầu đúng không?**

Ví dụ một Spring bean giữ flag trong bộ nhớ:

~~~java
@Component
class LocalFeatureSwitch {
    private boolean enabled;

    void enable() {
        enabled = true;
    }

    boolean isEnabled() {
        return enabled;
    }
}
~~~

Nếu test A gọi **enable()**, rồi test B nhận lại **cùng instance** của bean từ context cache, B có thể thấy **enabled=true** thay vì mặc định **false**. Khi chạy riêng B xanh; chạy cùng A thì B đỏ. Đây là **rò rỉ trạng thái trong Spring context**.

Tuy nhiên, không phải mọi lỗi do test dùng chung dữ liệu đều là lỗi context. Nếu test A insert một row vào PostgreSQL thật và không dọn, việc tải lại ApplicationContext **không xóa row đó**. Cần nhận diện chính xác **tài nguyên nào bị bẩn** trước khi dùng **@DirtiesContext**.

## 2. ApplicationContext cache hoạt động thế nào?

### 2.1. Cache theo cấu hình, không đơn giản theo tên test

TestContext dùng một **khóa cấu hình context** để quyết định một ApplicationContext đã tạo có thể dùng lại hay không. Những yếu tố ảnh hưởng có thể bao gồm:

- Vị trí/lớp cấu hình được tải, context loader và các initializer.
- Cấu hình của **@SpringBootTest**, **@ContextConfiguration** và context hierarchy.
- **@ActiveProfiles**, test property sources, thuộc tính khai báo trực tiếp trên annotation test.
- Context customizers, ví dụ cấu hình bean override/mock và một số cơ chế dynamic properties.
- Cấu hình parent context trong hệ thống có hierarchy.

Hai test ở hai lớp khác nhau **vẫn có thể cùng dùng một context** nếu khóa tương ứng. Ngược lại, khác profile, thuộc tính hoặc cấu hình bean có thể tạo hai entry cache riêng dù cùng ứng dụng.

Lưu ý: cache được quản lý trong **quá trình thực thi Spring TestContext ở cùng JVM test process**. Nếu Gradle fork một JVM test worker mới, cache trong JVM cũ không tự được chia sẻ với JVM mới; tương tự không có cache Spring dùng chung giữa hai CI job độc lập.

~~~mermaid
flowchart TD
    T1[Test class A] --> K[Context cache key]
    T2[Test class B có cấu hình tương đương] --> K
    T3[Test class C khác profile] --> K2[Context cache key khác]
    K --> C1[Cached ApplicationContext 1]
    K2 --> C2[Cached ApplicationContext 2]
    C1 --> B[Singleton beans / datasource / listeners]
    B --> DB[(PostgreSQL thật)]
    B --> MQ[(Kafka thật nếu có)]
~~~

Cache được tái sử dụng để tiết kiệm startup. Nó không có nhiệm vụ snapshot và tự phục hồi state của mọi singleton giữa các method.

### 2.2. Điều gì có thể tồn tại sau một test?

| Trạng thái | Thường tồn tại ở đâu? | Việc tái sử dụng context có thể ảnh hưởng? |
|---|---|---|
| Trường mutable của bean singleton | Trong ApplicationContext | **Có**: instance bean có thể được dùng lại |
| Cache trong bean hoặc local in-memory repository | Trong ứng dụng/test context | **Có**, nếu state nằm trong bean được tái sử dụng |
| Bean/listener được đăng ký hay thay đổi programmatically | Trong cấu trúc/lifecycle context | **Có**, cần xem xét đặt lại context |
| Bản ghi PostgreSQL đã commit | Database ngoài context | **Không tự biến mất** khi nạp context mới |
| Message Kafka đã publish | Broker ngoài context | **Không tự biến mất** khi nạp context mới |
| Key Redis đã ghi | Redis ngoài context | **Không tự biến mất** khi nạp context mới |
| Static field hoặc biến môi trường của JVM | Ngoài ApplicationContext | **Không được reset** chỉ nhờ @DirtiesContext |
| Transaction test được quản lý bởi Spring | Transaction của test | Thường có rollback theo cấu hình, không phụ thuộc @DirtiesContext |
| Mock hoặc spy trong context | Bean override hoặc test infrastructure | Cần hiểu cơ chế reset mock riêng và lifecycle bean |

**Kết luận:** **ApplicationContext** là một phạm vi tài nguyên cụ thể. Đừng dùng công cụ thay thế context để chữa một vấn đề thực chất nằm trong database, broker hay một static singleton toàn JVM.

## 3. @DirtiesContext thực sự làm gì?

**@DirtiesContext** là annotation của Spring TestContext cho phép đánh dấu ApplicationContext đang được test dùng là **“dirty”**. Khi đến thời điểm do annotation quy định, framework loại context tương ứng khỏi cache và **đóng context** đó. Lần tiếp theo cần cùng cấu hình, Spring phải khởi tạo ApplicationContext mới.

Điều này có thể:

- Hủy những Spring bean có lifecycle gắn với context và khởi tạo instance mới ở lần tải tiếp theo.
- Tạo lại bean singleton có state mà test trước đã sửa.
- Khởi tạo lại wiring/configuration khi test làm thay đổi cấu trúc hoặc state bên trong context.
- Giảm nguy cơ một test dùng lại bean/context đã bị test khác thay đổi.

Nhưng nó **không tự động**:

- Rollback một transaction đã commit từ HTTP server khác hoặc Kafka consumer.
- Truncate database, xóa Kafka topic/message, Redis key hoặc một sandbox bên ngoài.
- Khởi động/dừng Testcontainers theo cách đảm bảo một database sạch.
- Đặt lại static fields, clock toàn cục, system properties hoặc dữ liệu file do test sửa.
- Đảm bảo test chạy song song an toàn khi một test khác vẫn đang sử dụng context được đánh dấu dirty.

**Giá phải trả:** Context bị loại khỏi cache sẽ cần khởi động lại ở lần sử dụng tiếp theo. Với Spring Boot đầy đủ, migration, web context, security, Kafka listeners và nhiều bean, chi phí này có thể lớn. Vì vậy **@DirtiesContext là công cụ cách ly có chọn lọc**, không nên mặc định cho mọi integration test.

## 4. Các chế độ của @DirtiesContext

Spring cung cấp hai nhóm thời điểm chính: áp dụng cho **một test method** và áp dụng cho **toàn test class**.

### 4.1. methodMode: trước hoặc sau method

| Cú pháp | Thời điểm | Trường hợp thích hợp |
|---|---|---|
| **@DirtiesContext(methodMode = BEFORE_METHOD)** | Trước test method được đánh dấu | Test cần bắt đầu với context mới do không tin state của context cache trước đó |
| **@DirtiesContext(methodMode = AFTER_METHOD)** | Sau test method được đánh dấu | Chính test đó làm bẩn context, các test kế tiếp không nên kế thừa state |
| **@DirtiesContext** trên method, bỏ mode | Mặc định **AFTER_METHOD** | Test sửa state trong context rồi muốn evict sau khi chạy |

Ví dụ:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.DirtiesContext;

@Test
@DirtiesContext(methodMode =
        DirtiesContext.MethodMode.AFTER_METHOD)
void changesSingletonState() {
    // Test này cố ý sửa bean trong context.
    // Sau khi kết thúc, context sẽ bị đánh dấu dirty.
}
~~~

**BEFORE_METHOD** đặc biệt hữu ích khi một method yêu cầu context phải được dựng từ đầu (ví dụ test lifecycle/startup), nhưng nó không phải biện pháp thay thế cho việc xác định **test nào đã làm bẩn** context trước đó. Nếu xác định được test gây thay đổi, đánh dấu **AFTER_METHOD** ngay trên test đó thường rõ ràng hơn.

### 4.2. classMode: trước hoặc sau class, hoặc quanh từng method

| ClassMode | Ý nghĩa | Tình huống tham khảo |
|---|---|---|
| **BEFORE_CLASS** | Đánh dấu context dirty trước khi chạy test class | Cả class cần bắt đầu với context mới |
| **AFTER_CLASS** | Đánh dấu context dirty sau khi toàn bộ class kết thúc | Cả class sử dụng/biến đổi context không nên cho class tiếp theo dùng lại |
| **BEFORE_EACH_TEST_METHOD** | Đánh dấu dirty trước từng method của class | Mỗi method cần context mới lúc bắt đầu |
| **AFTER_EACH_TEST_METHOD** | Đánh dấu dirty sau từng method của class | Mỗi method có thể thay đổi state context |

Khi đặt trên class mà không chỉ định **classMode**, giá trị mặc định là **AFTER_CLASS**.

~~~java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class IntegrationTestsUsingClassScopedContainer {
    // Một số test class cần giải phóng context khi class kết thúc.
}
~~~

So sánh hai lựa chọn dễ nhầm:

- **AFTER_CLASS**: các method trong cùng class **có thể dùng chung context**; chỉ loại khỏi cache sau khi cả class hoàn tất.
- **AFTER_EACH_TEST_METHOD**: context bị loại khỏi cache **sau từng method**, nên các method tiếp theo thường phải khởi tạo lại context.

Nếu các method cùng class thay đổi bean singleton và dựa vào default ban đầu, **AFTER_CLASS không bảo vệ chúng khỏi ảnh hưởng lẫn nhau bên trong class**. Khi đó ưu tiên reset bean/fixture tường minh hoặc dùng **AFTER_METHOD/AFTER_EACH_TEST_METHOD** nếu cần reset cả context.

### 4.3. Chọn thời điểm theo nguồn làm bẩn

~~~mermaid
flowchart TD
    A[Test hoặc test class có vấn đề state] --> B{State nằm trong Spring context?}
    B -->|Không| C[Dọn DB/broker/static/fixture đúng tài nguyên]
    B -->|Có| D{Có thể reset riêng bean mà vẫn đáng tin?}
    D -->|Có| E[Reset bean/test fixture, không cần evict context]
    D -->|Không| F{Một method hay cả class làm thay đổi context?}
    F -->|Một method| G[AFTER_METHOD; hoặc BEFORE_METHOD khi cần context sạch từ đầu]
    F -->|Cả class| H[AFTER_CLASS; nếu mỗi method độc lập cần mới: AFTER_EACH]
    G --> I[Đọc lại assertion và chi phí startup]
    H --> I
~~~

Hãy ưu tiên **nguyên nhân cụ thể** thay vì thêm annotation một cách thử-và-sai để làm bộ test bớt đỏ.

## 5. Ví dụ JUnit: singleton bị thay đổi giữa các method

Đây là ví dụ **test tự chứa về cơ chế context**, giả định một dự án Spring Boot có JUnit Jupiter và Spring Boot Test. Bean **LocalSwitch** chỉ tồn tại trong cấu hình test, không phải API production. Mục tiêu là quan sát vì sao context cần được đặt lại khi bean singleton thay đổi trạng thái.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.annotation.DirtiesContext;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class SingletonContextIsolationTest {

    static final class LocalSwitch {
        private final AtomicBoolean enabled = new AtomicBoolean(false);

        boolean isEnabled() {
            return enabled.get();
        }

        void enable() {
            enabled.set(true);
        }
    }

    @TestConfiguration
    static class TestBeans {
        @Bean
        LocalSwitch localSwitch() {
            return new LocalSwitch();
        }
    }

    @Autowired LocalSwitch localSwitch;

    @Test
    @DirtiesContext(
        methodMode = DirtiesContext.MethodMode.AFTER_METHOD
    )
    void enablingLocalSwitchDirtiesContext() {
        assertFalse(localSwitch.isEnabled());
        localSwitch.enable();
        assertTrue(localSwitch.isEnabled());
        // Context bị đánh dấu dirty sau method.
    }

    @Test
    void defaultSwitchMustBeOff() {
        assertFalse(localSwitch.isEnabled());
    }
}
~~~

**Đọc kết quả:**

1. **LocalSwitch** là singleton bean do Spring quản lý, trạng thái ban đầu **false**.
2. Test **enablingLocalSwitchDirtiesContext** cố ý thay đổi bean sang **true**.
3. **AFTER_METHOD** làm Spring loại context ra khỏi cache khi test đó kết thúc.
4. Test **defaultSwitchMustBeOff** có thể nhận instance mới từ context khi cần, nên không kế thừa state **true** từ method trước.

Ví dụ không yêu cầu thứ tự test cố định: nếu method kiểm tra mặc định chạy trước, nó thấy state chưa bị thay đổi; nếu chạy sau, method đã làm bẩn context được đánh dấu để không tái sử dụng.

**Không diễn giải quá mức:** Nếu bật **parallel execution** và hai test dùng cùng context đồng thời, một method có thể nhìn thấy mutation trong khi method khác đang chạy. **@DirtiesContext không phải cơ chế đồng bộ hoặc lock** bảo vệ một singleton đang được dùng bởi hai test đồng thời. Khi chủ động thử sửa bean mutable, hãy tránh các test đó chạy song song trên cùng state hoặc sử dụng cách ly phù hợp.

### Cách ưu tiên hơn khi chỉ có một state đơn giản

Với bean có reset rõ ràng, có thể không cần @DirtiesContext:

~~~java
@AfterEach
void resetLocalSwitch() {
    localSwitch.disable();
}
~~~

Đây là mẫu minh họa: muốn biên dịch cần bổ sung phương thức **disable()** cho bean và import **@AfterEach**. Cách này thường nhanh hơn nhiều so với nạp lại toàn bộ Spring context. Chỉ áp dụng khi có thể reset **toàn bộ** state bị thay đổi và không có callback/lifecycle bất ngờ.

## 6. Ví dụ integration test với PostgreSQL: context và database là hai vòng đời khác nhau

Một lỗi điển hình xuất hiện khi test class dùng **static @Container** thuộc vòng đời của JUnit class, trong khi Spring TestContext **có thể cache ApplicationContext qua nhiều test class**.

### 6.1. Tình huống rò rỉ connection details

Giả sử:

1. Test class A khởi động PostgreSQL container **DB-A** và cung cấp JDBC URL qua **@DynamicPropertySource**.
2. Spring tạo ApplicationContext với datasource trỏ đến **DB-A**; sau khi class A hoàn tất, JUnit/Testcontainers dừng DB-A.
3. Test class B có cấu hình context tương đương; Spring có thể tái sử dụng ApplicationContext từ cache trong khi datasource vẫn trỏ tới **DB-A** đã dừng.
4. Class B khởi động **DB-B** nhưng context cache không nhất thiết được dựng lại chỉ vì **giá trị** JDBC URL mà supplier trả ra đã khác.

Kết quả có thể là **connection refused**, migration/fixture chạy nhầm vào datasource hoặc test chạy riêng xanh nhưng chạy cả suite đỏ.

**Cách ưu tiên:** Điều chỉnh vòng đời container và context để các container mà datasource sử dụng còn sống ít nhất trong thời gian context được dùng. Chẳng hạn, dùng một container chung được khởi động và quản lý theo phạm vi phù hợp với các test classes dùng chung cache; các test vẫn phải cô lập fixture bên trong database.

Nếu context bắt buộc gắn với container theo class, có thể đánh dấu dirty sau class, với điều kiện toàn bộ những class cùng kiểu đã được thiết kế thống nhất:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ReservationWithClassScopedDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Test thật cần @Autowired controller/repository/JdbcTemplate,
    // fixture theo từng method và assertion trên dữ liệu PostgreSQL.
}
~~~

Đoạn mã là **khung cấu hình**, chưa phải một integration test có assertion. **AFTER_CLASS** giúp context gắn với class này không tiếp tục ở cache sau class, trước khi các class tiếp theo dùng lại cùng cấu hình. Đây là giải pháp có chi phí khởi động lại; không áp dụng đại trà nếu container chia sẻ có lifecycle đúng và context an toàn để tái sử dụng.

### 6.2. Điểm tinh tế của @DynamicPropertySource

**@DynamicPropertySource** cung cấp các supplier cho property (như **spring.datasource.url**). Cơ chế cache quan tâm cấu hình của context và các customizer, không nên giả định Spring tự nhận diện **mọi thay đổi runtime** của giá trị được supplier trả về.

Điều này đặc biệt quan trọng nếu nhiều test class **kế thừa một base test class** chứa cùng phương thức **@DynamicPropertySource**, nhưng supplier dựa vào container khác nhau ở từng subclass. Những subclass có cấu hình cache tương đương có thể dùng lại context dù endpoint thực tế khác nhau.

Các hướng xử lý:

- Dùng chung container có vòng đời phù hợp với context được cache.
- Làm cho cấu hình giữa các nhóm test tách biệt rõ ràng khi chúng thật sự cần context khác nhau.
- Dùng **@DirtiesContext** có mục đích để buộc context phù hợp được khởi tạo lại; khi dùng trên subclass có dynamic properties thay đổi, cần kiểm soát thời điểm trước/sau class.
- Cân nhắc cơ chế tích hợp connection details như **@ServiceConnection** trong các phiên bản Spring Boot phù hợp, nhưng vẫn phải quản lý vòng đời container/context nhất quán.

**@DirtiesContext không khởi động lại hoặc reset container**. Sau khi context mới được tạo, nếu datasource tiếp tục trỏ đến container không tồn tại, lỗi kết nối vẫn xảy ra. Vì vậy annotation này không thay thế thiết kế lifecycle đúng.

## 7. Trường hợp nên dùng và không nên dùng @DirtiesContext

### 7.1. Những trường hợp có lý do dùng rõ ràng

**Trường hợp A — Test thay đổi singleton state mà không có cách reset đáng tin cậy.** Ví dụ bean chứa registry hoặc bộ lập lịch được thay đổi sâu, khó đưa về đúng trạng thái ban đầu bằng một hàm cleanup. Đánh dấu **AFTER_METHOD** trên test gây thay đổi.

**Trường hợp B — Test làm thay đổi cấu trúc hoặc lifecycle của context.** Chẳng hạn test có thao tác can thiệp trực tiếp vào registry, đóng/thay đổi một thành phần do context quản lý, hoặc cố ý làm cho context không còn an toàn để tái sử dụng. Nếu test tạo ra một context không thể trả về trạng thái ban đầu, nên loại context khỏi cache sau test.

**Trường hợp C — Cần chứng minh khởi tạo context từ đầu.** Một bài test liên quan startup, initialization hoặc việc tạo một số bean chỉ xảy ra khi ApplicationContext mới được nạp. **BEFORE_METHOD** hoặc **BEFORE_CLASS** giúp đặt tiền điều kiện về context mới; nhưng vẫn cần bảo đảm dữ liệu bên ngoài và môi trường thực sự phù hợp.

**Trường hợp D — Context gắn với phụ thuộc có vòng đời ngắn hơn cache.** Ví dụ một số lớp integration test dùng container theo class và các connection details không thể được tái sử dụng sau class. Có thể dùng **AFTER_CLASS**, đồng thời sửa vòng đời để tránh context trỏ vào dependency đã dừng.

**Trường hợp E — Test kế thừa dynamic configuration mà giá trị cần khác hẳn giữa các subclass.** Nếu Spring cache không phân biệt được sự thay đổi cần thiết ở thời điểm runtime, việc đánh dấu dirty đúng phạm vi có thể buộc context nạp lại. Tốt hơn nữa là thiết kế cấu hình context rõ ràng và không phụ thuộc state static thay đổi âm thầm.

### 7.2. Những trường hợp thường không nên dùng

| Vấn đề | Vì sao @DirtiesContext không phải cách sửa phù hợp | Biện pháp ưu tiên |
|---|---|---|
| Test insert reservation nhưng không xóa | Database nằm ngoài Spring context | Cleanup bằng test ID, schema/database riêng, transaction phù hợp |
| Kafka consumer nhận lại message cũ | Broker, group offset và message ở ngoài context | Topic/group/namespace riêng, consumer readiness, dedup và cleanup |
| Mock được cấu hình sai giữa các test | Có thể là trạng thái mock/test double có cơ chế reset riêng | Dùng reset mechanism của framework hoặc tạo mock theo phạm vi test |
| Test thay System property hoặc static mutable field | Static/global state nằm ngoài Spring context | Hoàn nguyên chính xác trong finally/@AfterEach; bỏ shared mutable global nếu có thể |
| Spring context nạp chậm | Evict cache khiến nạp lại nhiều hơn | Giảm số biến thể cấu hình, dùng slice/context nhỏ khi phù hợp |
| Test fail vì thiếu migration | Context mới vẫn có cấu hình/schema sai | Sửa migration, datasource và thứ tự startup |
| Test bị race trên cùng DB row | Context mới không tạo lock nghiệp vụ | Dữ liệu cô lập, transaction/locking và test đồng thời thật |
| HTTP service đối tác trả 500 | Lỗi phụ thuộc/hợp đồng hoặc môi trường | Contract test, sandbox, log và trạng thái service thật |

**Quy tắc thực dụng:** Nếu bài test chỉ thay đổi **dữ liệu** trong PostgreSQL hoặc Kafka, hãy dọn **dữ liệu**. Nếu nó làm thay đổi **context hoặc bean singleton** đến mức không thể tái sử dụng an toàn, mới cân nhắc dọn **context**.

## 8. @DirtiesContext và transaction của Spring TestContext

Spring TestContext có cơ chế **test-managed transaction** (thường qua **@Transactional**) có thể rollback một số thao tác database sau test. Điều này **khác** với @DirtiesContext:

| Khía cạnh | @Transactional trong test | @DirtiesContext |
|---|---|---|
| Đối tượng tác động chính | Transaction do test framework quản lý | ApplicationContext trong test context cache |
| Kết quả điển hình | Rollback dữ liệu trong transaction phù hợp | Đóng và loại context khỏi cache, tải lại khi cần |
| Tác động đến singleton bean state | Không mặc định | Bean instance mới khi context mới được nạp |
| Tác động đến DB commit từ server/process khác | Không tự rollback | Không tự rollback |
| Tác động đến Kafka message đã publish | Không tự thu hồi | Không tự thu hồi |
| Chi phí chủ yếu | Transaction/setup và database | Khởi động lại Spring context/bean/config |

Ví dụ nghiệp vụ giữ hàng gồm:

1. Controller nhận **POST /v1/reservations**.
2. Service trừ stock trong PostgreSQL.
3. Service tạo reservation rồi commit.
4. Có thể publish một event qua Kafka hoặc transactional outbox.

Nếu integration test kiểm tra **commit thực**, việc thêm **@Transactional** lên test method có thể khiến giao dịch trong cùng luồng tham gia transaction của test và bị rollback sau đó. Một số assertion có thể kiểm tra được dữ liệu tạm thời nhưng chưa chứng minh **commit độc lập**.

Nếu chạy **@SpringBootTest(webEnvironment = RANDOM_PORT)**, request được xử lý ở phía server trong thread/transaction khác với test client; rollback transaction của test không tự động đảo ngược commit do server xử lý. Với Kafka consumer, hiệu ứng bất đồng bộ còn có transaction và thời điểm commit riêng.

Vì thế, khi mục tiêu là kiểm chứng API, service, database và messaging thật, cần xác định **ranh giới transaction** và dùng assertion trên state phù hợp. @DirtiesContext không giải quyết việc rollback hay dọn side effect xuyên nhiều phụ thuộc.

### 8.1. Ví dụ chọn đúng phép dọn

**Tình huống:** Test gửi yêu cầu giữ hàng thành công, đọc PostgreSQL thấy một reservation, sau đó method khác thấy duplicate key do dùng cùng orderId.

**Nguyên nhân:** Fixture/DB chưa được dọn hoặc test dùng chung business key. **Không phải** singleton bị bẩn. Cách xử lý:

~~~java
@BeforeEach
void setup() {
    // Dùng orderId và sku độc lập với các test khác.
    jdbc.update(
        "insert into stock(sku, available) values (?, ?)",
        sku, 3
    );
}

@AfterEach
void cleanup() {
    // Xóa dữ liệu do chính test tạo theo thứ tự foreign key.
    jdbc.update(
        "delete from reservations where order_id = ?",
        orderId
    );
    jdbc.update("delete from stock where sku = ?", sku);
}
~~~

Đây là mẫu rút gọn minh họa, giả định **jdbc**, **orderId**, **sku** đã được khai báo trong test và dữ liệu có schema tương ứng. Đừng tự thêm @DirtiesContext chỉ để che lỗi cleanup. Nếu test còn tạo outbox/inbox, nhiều bảng hoặc event async, kế hoạch dọn phải mở rộng sang các tài nguyên đó.

### 8.2. @Sql hoặc cleanup tự động có thay được @DirtiesContext?

**@Sql** có thể chạy script setup/cleanup ở các pha test phù hợp; **@BeforeEach/@AfterEach** có thể dùng fixture store, còn database/schema cấp riêng theo run có thể được reset. Những cách này xử lý **state dữ liệu**, không khởi tạo lại bean singleton.

Lựa chọn phụ thuộc mục tiêu:

- Dữ liệu cần seed/dọn → fixture setup/cleanup, **@Sql** hoặc DB riêng.
- Bean giữ state cần reset → gọi phương thức reset đáng tin cậy, tạo bean theo scope phù hợp, hoặc **@DirtiesContext** nếu thật sự cần.
- Dependency ngoài tiến trình → cleanup qua API/broker/schema hoặc reset môi trường do test sở hữu.

## 9. Context hierarchy: hierarchyMode và phạm vi đặt lại

Một số hệ thống dùng **@ContextHierarchy**, trong đó có parent context dùng chung, còn child context chứa cấu hình riêng của web layer hoặc từng module.

~~~mermaid
flowchart TD
    P[Parent ApplicationContext: shared services] --> C1[Child context A: web layer]
    P --> C2[Child context B: admin layer]
    T[Test chỉnh child A] --> C1
~~~

Ở dạng này, câu hỏi không chỉ là **khi nào** loại context khỏi cache, mà còn là **loại những cấp nào** trong hierarchy.

Hai lựa chọn:

| HierarchyMode | Ý nghĩa khái quát | Cân nhắc |
|---|---|---|
| **EXHAUSTIVE** (mặc định) | Loại các hierarchy có chung ancestor context theo thuật toán của Spring TestContext | An toàn hơn nếu parent/shared state cũng bị thay đổi, nhưng có thể buộc tạo lại nhiều context |
| **CURRENT_LEVEL** | Chỉ loại context ở cấp đang xét thay vì mở rộng theo ancestor chung | Giảm phá cache khi parent/shared context được bảo đảm không thay đổi |

Ví dụ cấu hình:

~~~java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS,
    hierarchyMode = DirtiesContext.HierarchyMode.CURRENT_LEVEL
)
class ChildWebContextTest {
    // Chỉ dùng khi thay đổi thực sự giới hạn ở cấp child này.
}
~~~

Đây là minh họa annotation; context hierarchy thực cần được khai báo trong cấu hình test của dự án. **CURRENT_LEVEL** là một lựa chọn có điều kiện: nếu test đã thay đổi singleton bean trong **parent**, chỉ đặt lại child có thể để state bẩn tiếp tục ảnh hưởng các child khác.

**EXHAUSTIVE** là mặc định để bảo đảm những hierarchy có quan hệ chung được xử lý theo chính sách an toàn của framework, dù chi phí tạo lại context có thể tăng. Đừng dùng CURRENT_LEVEL chỉ vì thấy startup chậm nếu không biết state thực sự nằm ở cấp nào.

## 10. Context cache và hiệu năng CI

### 10.1. Chi phí của context eviction

Một Spring Boot integration context có thể bao gồm:

- Quét cấu hình/component, xử lý điều kiện tự cấu hình.
- Tạo datasource và connection pool.
- Khởi tạo Hibernate/JPA, repository, validator.
- Khởi động web layer, security filter và bean liên quan.
- Kích hoạt các listener, scheduler, cache hoặc integration infrastructure khi được cấu hình.
- Gọi logic startup của ứng dụng; migration database cũng có thể được kiểm tra/tái chạy theo cấu hình.

Nếu **@DirtiesContext(AFTER_EACH_TEST_METHOD)** được đặt trên lớp có hàng chục method, ứng dụng có thể phải khởi tạo lại context liên tục. Điều này làm **CI chậm** và tăng cạnh tranh CPU/RAM/container/DB connection.

Sử dụng **AFTER_CLASS** khi chỉ cần evict sau cả nhóm, hoặc **AFTER_METHOD** trên đúng method gây thay đổi. Nếu state có thể reset tường minh trong **@AfterEach**, thường nên ưu tiên cách đó.

### 10.2. Đừng tạo quá nhiều cache key không cần thiết

Ngay cả khi không dùng @DirtiesContext, những test có cấu hình khác nhau có thể không chia sẻ context:

- Mỗi class khai báo **@SpringBootTest(properties=...)** với một giá trị khác.
- Mỗi class thêm các bean override/mock khác nhau.
- Mỗi class chọn profile riêng dù mục tiêu kiểm thử tương đương.
- Một số class dùng các initializer/dynamic properties khác nhau.

Việc chuẩn hóa **profile và cấu hình theo nhóm test** có thể cải thiện tái sử dụng context, nhưng **không được đổi cấu hình làm mất độ trung thực của test** chỉ để giảm thời gian chạy.

### 10.3. Log cache để xác định nguyên nhân chậm

Trong cấu hình logging dành riêng cho test, có thể bật DEBUG cho:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Sau đó quan sát thống kê **cache hit**, **cache miss**, số context đã tạo và tình huống context bị evict/close. Thống kê giúp phân biệt:

- Context phải tạo lại vì cấu hình test khác nhau.
- Context phải tạo lại do một method/class đánh dấu dirty.
- Context bị giới hạn cache hoặc vòng đời JVM test worker thay đổi.

Đừng giả định mọi lần khởi động Spring chậm đều do @DirtiesContext. Nếu Gradle fork nhiều JVM hoặc pipeline chạy từng class trong process khác nhau, lợi ích chia sẻ cache giữa các process cũng không còn.

## 11. Tổ chức test để tránh @DirtiesContext gây tác động dây chuyền

### 11.1. Tránh test song song cùng context đang bị thay đổi

Spring TestContext cache có thể được nhiều test class trong cùng process truy cập. Nếu một test đánh dấu context dirty trong lúc test khác đang sử dụng nó, test còn lại có nguy cơ sử dụng một context đang đóng hoặc đã mất tài nguyên phụ thuộc.

Với các test chủ động thay đổi context/singleton:

- Tránh chạy chúng song song với test dùng cùng context nếu chưa có cơ chế cách ly.
- Tách suite hoặc cấu hình chạy tuần tự nhóm đó khi cần.
- Ưu tiên tạo các context khác nhau bằng cấu hình thực sự khác biệt nếu các test cần môi trường tách biệt hoàn toàn.
- Không xem @DirtiesContext như một lock hoặc primitive đồng bộ giữa test threads.

### 11.2. Dùng bean phù hợp thay vì static state

Nếu một test thường xuyên phải đánh dấu dirty chỉ vì singleton giữ một biến, hãy xem lại thiết kế:

- State đó có thực sự cần là singleton không?
- Có thể đưa state theo request, tenant hoặc transaction thay vì trong memory dùng chung không?
- Có thể tạo một test double có reset sạch, chỉ dùng trong một test case không?
- Có thể khởi tạo dữ liệu từ fixture cho mỗi test và không giữ cache mutable ở service không?

Một bộ test liên tục phải làm mới toàn bộ Spring context có thể đang cho thấy **state ẩn** trong kiến trúc ứng dụng hoặc test setup cần được làm rõ.

### 11.3. Không biến context reset thành giải pháp cho flaky tests

Những dấu hiệu cần điều tra:

| Triệu chứng | Kiểm tra trước khi dùng @DirtiesContext |
|---|---|
| Class A chạy trước B thì B fail | Bean singleton bị sửa hay DB fixture tồn dư? |
| Chạy riêng xanh, chạy cùng suite connection refused | Container đã dừng nhưng context cache còn giữ datasource? |
| JUnit rollback nhưng Kafka vẫn có event | Event có nằm ngoài transaction của test? |
| Test async thỉnh thoảng timeout | Consumer readiness, topic/group, polling, offset, retry |
| Chạy song song thì duplicate key | Business ID/schema có được cô lập không? |
| Bật @DirtiesContext thì test xanh nhưng suite chậm | Annotation đang che vấn đề cleanup hay lifecycle? |
| Mỗi class khởi tạo Spring mới | Cache key khác nhau, quá nhiều overrides/profiles hay mỗi test chạy process riêng? |

Đọc log, xác định **điểm lưu state bị bẩn**, sau đó chọn giải pháp đúng phạm vi thay vì thêm annotation ở hàng loạt class.

## 12. Kịch bản tích hợp đầy đủ: Order, Inventory và Kafka

Giả sử Order Service nhận yêu cầu tạo đơn, ghi **Order DB**, gọi Inventory hoặc phát **reservation.requested** lên Kafka. Inventory consumer đọc event, giữ hàng và ghi **Inventory DB**. Một test tích hợp xuyên hệ thống kiểm chứng trạng thái ở cả hai phía.

~~~mermaid
flowchart LR
    T[Test JUnit + Spring context] --> A[Order API]
    A --> OD[(Order PostgreSQL)]
    A --> K[(Kafka)]
    K --> I[Inventory Consumer]
    I --> ID[(Inventory PostgreSQL)]
    T -. Kiểm tra order .-> OD
    T -. Chờ eventual state .-> ID
~~~

**Given:** Hai database chứa fixture riêng, Kafka topic/group có namespace phù hợp, không có reservation hoặc inbox marker trùng eventId. **When:** Gửi request vào Order API. **Then:** Quan sát trạng thái Order và reservation cuối cùng trong Inventory.

Ở đây:

- **@DirtiesContext** chỉ liên quan đến việc có cần tái sử dụng **Spring bean/context** của test/application hay không.
- **Testcontainers** có thể chạy database và broker thật nhưng vẫn phải quản lý container lifecycle.
- **Fixture cleanup** phải dọn dữ liệu Order DB, Inventory DB, inbox/outbox và tài nguyên message do test sở hữu.
- **Transaction** thường có phạm vi riêng từng service; không tự coi Kafka và hai DB thuộc một ACID transaction.
- **Awaitility** hoặc polling hữu hạn kiểm tra trạng thái cuối sau khi consumer xử lý; không dùng **Thread.sleep** cố định thay cho điều kiện hội tụ.

Nếu test fail vì consumer còn event chưa xử lý rồi ghi vào DB sau khi test đã cleanup, **đặt lại ApplicationContext không tự xóa message đó**. Cần xử lý event/consumer lifecycle và isolation. Nếu test fail vì một Spring singleton giả lập policy bị thay đổi giữa các case, **@DirtiesContext** hoặc reset bean mới có tác dụng ở đúng nơi.

### Bảng quyết định cho ví dụ

| Vấn đề trong luồng | Tài nguyên bị ảnh hưởng | Giải pháp chính |
|---|---|---|
| Test sửa trạng thái singleton của Order context | Spring ApplicationContext | Reset bean hoặc @DirtiesContext đúng method/class |
| Inventory DB có reservation từ test trước | PostgreSQL | Cleanup theo orderId/schema hoặc database riêng |
| Kafka event cũ được nhận lại | Kafka/topic/group + consumer state | Event ID riêng, dedup và kiểm soát offset/topic |
| Spring datasource trỏ tới container đã stop | Context cache + container lifecycle | Sửa lifecycle, có thể kết hợp AFTER_CLASS |
| Retry làm trừ stock hai lần | Business logic/transaction/idempotency | Test hành vi với DB/broker thật và sửa code nghiệp vụ |
| Hai test sử dụng một SKU toàn cục | Fixture data | Định danh riêng cho test độc lập, chỉ chia sẻ khi cố ý tạo race |

## 13. Những lỗi sử dụng @DirtiesContext phổ biến

| Anti-pattern | Hậu quả | Thay thế đúng |
|---|---|---|
| Gắn **@DirtiesContext** vào mọi lớp test | Context cache mất tác dụng, startup rất chậm | Đánh dấu đúng nơi làm bẩn hoặc reset fixture/bean |
| Dùng **AFTER_CLASS** dù mỗi method làm bẩn singleton | Method sau cùng class vẫn có thể thấy state trước đó | Reset state theo method hoặc AFTER_EACH |
| Dùng **BEFORE_METHOD** để chữa dữ liệu DB cũ | Context mới vẫn trỏ vào database chứa row cũ | Cleanup DB/schema |
| Tưởng annotation sẽ restart Docker container | Vòng đời container thực tế không đổi | Cấu hình Testcontainers lifecycle đúng |
| Tưởng annotation xóa Kafka messages | Broker/topic/offset không thuộc Spring cache | Test namespace, consumer setup và cleanup |
| Tưởng @DirtiesContext reset static field | Static tồn tại ngoài context | Reset global trong finally hoặc bỏ static mutable |
| Dùng **CURRENT_LEVEL** khi parent singleton đã thay đổi | Parent context vẫn bị bẩn | Chọn EXHAUSTIVE hoặc thiết kế lại state |
| Test dirty chạy song song với test chia sẻ context | Có thể đóng context đang được dùng | Tách/isolate hoặc chạy tuần tự nhóm phụ thuộc |
| Dùng @DirtiesContext thay vì sửa migration sai | Context mới vẫn lỗi khởi tạo schema | Sửa migration và test datasource |
| Bỏ qua chi phí khởi tạo lại context trong CI | Test chậm/flaky do resource pressure | Đo cache hit/miss, tối ưu theo nguyên nhân |

## 14. Bài tập thực hành

### Bài tập A — Chọn công cụ đặt lại đúng phạm vi

Với mỗi tình huống, hãy chọn **@DirtiesContext**, **fixture cleanup**, **transaction rollback**, **container lifecycle** hoặc một cách kết hợp:

1. Test A gọi **featureFlagBean.enable()**; test B dùng lại context và cần flag mặc định **false**.
2. Test tạo một reservation trong PostgreSQL rồi test tiếp theo thấy **duplicate key**.
3. Class A kết thúc, static PostgreSQL Testcontainer của class đã dừng; class B dùng cấu hình Spring cache tương đương và báo **connection refused**.
4. Test publish Kafka event, rollback DB test transaction, rồi consumer vẫn xử lý event.
5. Hai integration tests cùng dùng **SKU-TEST** nên chạy song song bị tranh stock.

**Gợi ý đáp án:** (1) reset bean, hoặc AFTER_METHOD nếu không thể reset đáng tin; (2) cleanup DB, transaction phù hợp hoặc database riêng; (3) sửa context/container lifecycle, AFTER_CLASS có thể hữu ích; (4) xử lý message/consumer và transaction boundary, không chỉ context; (5) cô lập business key/namespace trừ khi đang kiểm tra race có chủ đích.

### Bài tập B — Sửa mode không phù hợp

Giả sử lớp test có hai method:

~~~java
@SpringBootTest
@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_CLASS)
class StatefulSwitchIT {
    @Test void modifiesSingleton() {
        // Đổi singleton sang trạng thái khác mặc định.
    }

    @Test void assumesDefaultState() {
        // Muốn singleton ở trạng thái mặc định.
    }
}
~~~

Hãy giải thích vì sao **AFTER_CLASS** không đủ để đảm bảo hai method độc lập khi chúng chạy trong cùng class. Đề xuất một cách sửa theo **AFTER_METHOD** trên method gây thay đổi và một cách sửa bằng reset state trong **@AfterEach**. Nêu lợi ích/chi phí của từng cách.

### Bài tập C — Điều tra Spring context cache trên CI

Một dự án có 60 lớp integration test. Khi chạy từng lớp, mọi test xanh; chạy cả suite có lỗi datasource đã dừng và số lần Spring Boot startup tăng đột biến sau khi một developer thêm @DirtiesContext lên base test class.

Hãy lập kế hoạch điều tra:

1. Bật DEBUG cho **org.springframework.test.context.cache** và tìm cache hit/miss.
2. Kiểm tra lifecycle của **static @Container** và context cache giữa các class.
3. Xác nhận những lớp nào đang kế thừa **@DirtiesContext** và mode tương ứng.
4. Phân biệt context cần nạp lại với database/fixture state cần dọn.
5. Đề xuất container lifecycle phù hợp và chỉ giữ annotation ở những nơi thật sự không thể tái sử dụng context.

**Tiêu chí đạt:** Không chỉ nêu “dùng @DirtiesContext để test xanh”, mà phải xác định **context hay dependency nào bị bẩn**, nguyên nhân và tác động đến thời gian CI.

## 15. Checklist áp dụng trong code review

- [ ] Đã xác định state bị thay đổi nằm trong **Spring ApplicationContext** hay tài nguyên ngoài context.
- [ ] Hiểu rằng context cache có thể dùng chung giữa test classes có cấu hình tương đương.
- [ ] Không dùng @DirtiesContext để che lỗi fixture PostgreSQL/Kafka, transaction hoặc static/global state.
- [ ] Nếu một method cố ý làm bẩn context, xem xét **AFTER_METHOD** hoặc reset bean rõ ràng.
- [ ] Nếu cả class không nên cho class khác tái sử dụng context, cân nhắc **AFTER_CLASS** và chi phí startup.
- [ ] Nếu từng method phải có context mới, đã cân nhắc **BEFORE_EACH/AFTER_EACH** thay vì chỉ AFTER_CLASS.
- [ ] Nếu dùng **BEFORE_METHOD/BEFORE_CLASS**, có lý do rõ vì sao cần context mới ngay trước khi chạy.
- [ ] Nếu có **@ContextHierarchy**, đã xem state bẩn nằm ở child hay parent trước khi chọn CURRENT_LEVEL/EXHAUSTIVE.
- [ ] Testcontainers lifecycle tương thích với Spring TestContext cache; context không giữ datasource trỏ tới container đã dừng.
- [ ] Các dynamic properties, Spring profiles và bean overrides không thay đổi âm thầm ngoài cache key mong đợi.
- [ ] Test với @DirtiesContext không chạy song song một cách nguy hiểm trên cùng shared context.
- [ ] Fixture có định danh riêng, cleanup/transaction theo đúng phạm vi dữ liệu và phụ thuộc thật.
- [ ] Positive/negative integration tests kiểm chứng **HTTP/event** và **state thực**, không chỉ bean mock call.
- [ ] Đã đo chi phí context startup/cache miss; không đặt annotation lên base class một cách đại trà.
- [ ] Báo cáo CI có logs, correlation/test ID để phân biệt lỗi context với dữ liệu/broker.

**Ghi nhớ:** **@DirtiesContext là công cụ yêu cầu Spring TestContext loại ApplicationContext khỏi cache và dựng lại khi cần**. Nó không phải lệnh tổng quát “reset hệ thống”. Chỉ dùng khi **bản thân context hoặc bean do context quản lý không còn an toàn để tái sử dụng**; đối với PostgreSQL, Kafka, transaction, fixture và tài nguyên bên ngoài, phải chọn cơ chế cô lập và cleanup tương ứng. Thiết kế đúng ranh giới giúp integration test vừa đáng tin vừa đủ nhanh cho CI.
