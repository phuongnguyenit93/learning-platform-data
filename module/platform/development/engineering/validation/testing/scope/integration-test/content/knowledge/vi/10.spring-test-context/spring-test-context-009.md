# Chẩn đoán thiếu bean, trùng bean và cấu hình không khớp

## 1. Khi một integration test chưa chạy đã thất bại

Trong chương **Spring TestContext** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, người học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ test ổn định trong CI. Tuy nhiên, trước khi bất kỳ assertion nào chạy, Spring phải dựng được một **ApplicationContext** với đúng các bean, profile, property và kết nối mà bài test cần.

Ví dụ một bài test `@SpringBootTest` muốn kiểm tra luồng tạo đơn hàng qua `OrderController → OrderService → OrderRepository → PostgreSQL`. Nếu Spring báo:

```text
Failed to load ApplicationContext
Caused by: UnsatisfiedDependencyException:
  Error creating bean with name 'orderController'
Caused by: NoSuchBeanDefinitionException:
  No qualifying bean of type 'OrderService' available
```

Test **chưa xác minh** được luồng đặt hàng. Lỗi nằm ở việc dựng context: không có bean `OrderService` phù hợp để tiêm vào controller. Việc sửa assertion, kéo dài thời gian chờ Testcontainers hoặc dọn database sẽ không giải quyết được tình huống này.

Một lỗi khác có thể xuất hiện khi context tìm thấy **hai** implementation:

```text
UnsatisfiedDependencyException:
  Error creating bean with name 'checkoutService'
Caused by: NoUniqueBeanDefinitionException:
  No qualifying bean of type 'PaymentGateway' available:
  expected single matching bean but found 2:
  remotePaymentGateway,stubPaymentGateway
```

Và có những lỗi không phải thiếu hay trùng bean:

```text
BeanCreationException: Error creating bean with name 'dataSource'
Caused by: ... Cannot connect to PostgreSQL
```

Ba lỗi trên cần hướng xử lý khác nhau. **Chẩn đoán có hệ thống bắt đầu từ việc xác định giai đoạn Spring thất bại, kiểu lỗi cuối cùng có ý nghĩa và cấu hình hiệu lực của lần chạy.**

## 2. Mô hình hình thành ApplicationContext trong test

Spring TestContext dựng môi trường theo các nguồn metadata như `@SpringBootTest`, `@ContextConfiguration`, `@WebMvcTest` hoặc `@DataJpaTest`, các active profile, property sources, config classes, auto-configuration và các cơ chế ghi đè bean dành cho test.

```mermaid
flowchart TD
    A["JUnit chọn test class"] --> B["Spring TestContext tìm cấu hình"]
    B --> C["Xác định active profiles và property sources"]
    C --> D["Scan / import / auto-configuration"]
    D --> E["Đánh giá @Profile, @Conditional..."]
    E --> F["Đăng ký BeanDefinition"]
    F --> G{"Resolve dependency theo type / qualifier"}
    G -->|0 bean| H["Thiếu bean"]
    G -->|Nhiều bean không phân giải được| I["Trùng ứng viên theo type"]
    G -->|1 bean phù hợp| J["Khởi tạo bean / inject / post-process"]
    J --> K{"Khởi tạo thành công?"}
    K -->|Không| L["BeanCreation / kết nối / bind property"]
    K -->|Có| M["Test body và assertion chạy"]
```

Đáng chú ý, việc “có class `@Service` trong repository” **không bảo đảm** class đó trở thành bean của test. Nó có thể nằm ngoài component scan, bị loại bởi test slice, bị `@Profile` chặn hoặc điều kiện `@ConditionalOnProperty` không được đáp ứng.

Ngược lại, việc “có đúng một bean cùng type” trên giấy cũng chưa chắc đủ: bean có thể lỗi trong constructor, thiếu một dependency khác, thất bại khi bind configuration properties hoặc phải kết nối database lúc khởi tạo.

### 2.1. Ba lớp câu hỏi cần phân biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đăng ký** | Spring có tạo BeanDefinition mong muốn không? | `OrderService` không được scan, profile chưa bật, config bị slice bỏ qua. |
| **Lựa chọn** | Có đúng ứng viên để inject theo type, name/qualifier, generic, primary không? | Hai `PaymentGateway` cùng active mà constructor chỉ nhận một. |
| **Khởi tạo / vận hành** | Bean được chọn có khởi tạo và kết nối phụ thuộc thành công không? | `DataSource` có BeanDefinition nhưng không thể kết nối PostgreSQL; Flyway lỗi. |

Chỉ đặt `@Autowired` lên một field khác không giải quyết bản chất lỗi đăng ký hoặc lỗi khởi tạo. Cần xác định **vì sao Spring thấy hoặc không thấy bean ở môi trường test cụ thể**.

## 3. Bắt đầu từ exception chain, không bắt đầu bằng suy đoán

Thông báo “Failed to load ApplicationContext” thường chỉ là **lớp bọc**. Đọc từ trên xuống để xác định bean nào bị ảnh hưởng, sau đó tìm `Caused by` sâu nhất **có ý nghĩa**.

| Loại lỗi | Ý nghĩa thường gặp | Đầu mối nên kiểm tra |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Không có bean thỏa điều kiện inject | Scan, import, profile, conditional, slice, qualifier, tên bean. |
| `UnsatisfiedDependencyException` | Không thể cung cấp một dependency cho constructor/method/field | Xem bean đang được tạo và nguyên nhân sâu hơn; thường bọc lỗi thiếu hoặc trùng bean. |
| `NoUniqueBeanDefinitionException` | Có nhiều ứng viên theo type mà không chọn được một bean | Bean names, `@Primary`, `@Qualifier`, active profiles, test configuration. |
| `BeanDefinitionOverrideException` | Hai BeanDefinition có **cùng tên**, việc override không được cho phép | `@Bean` name, component name, cấu hình test ghi đè, config trùng lặp. |
| `BeanCreationException` | Bean được đăng ký nhưng không khởi tạo được | Factory method, constructor, property binding, init method, network/database. |
| `BeanCurrentlyInCreationException` | Thường gặp khi có dependency vòng hoặc bean đang được tạo lặp | Chuỗi constructor injection, thiết kế phụ thuộc giữa service. |
| `ConfigurationPropertiesBindException` hoặc lỗi bind bên trong `BeanCreationException` | Property không bind được vào object cấu hình | Key, kiểu dữ liệu, giá trị, validation, profile/property source. |
| `ApplicationContext failure threshold exceeded` | Framework đã ghi nhận lỗi tạo context cho cùng cấu hình và tránh thử lại | Tìm **lần lỗi đầu tiên** trong log; dòng này thường là hậu quả. |

Tên exception và cách hiển thị có thể khác tùy phiên bản Spring Framework/Spring Boot. Ví dụ JUnit đôi khi báo `ParameterResolutionException` do extension không cung cấp được dependency cho test constructor; phải đọc tiếp lỗi bên dưới để biết đây là vấn đề injection hay thiết lập test.

### 3.1. Chuyển log thành một giả thuyết kiểm chứng được

Một cách phân tích:

```text
Failed to load ApplicationContext
  ↓
Error creating bean 'orderController'
  ↓
constructor parameter 0: OrderService
  ↓
No qualifying bean of type OrderService
  ↓
Giả thuyết cần kiểm tra:
  1. Test slice chỉ tải controller?
  2. Service nằm ngoài component scan?
  3. Service cần profile/condition chưa bật?
  4. Bean bị loại do test config hoặc @Import?
```

Trước khi sửa code, hãy ghi lại **test class, annotation trên test, active profiles, property sources và lỗi đầu tiên**. Chúng thường đủ để chỉ đúng điểm cần điều tra.

## 4. Chẩn đoán thiếu bean: tại sao Spring không đăng ký ứng viên?

### 4.1. Bean nằm ngoài component scan

Giả sử application main class ở package `com.example.orders`:

```java
package com.example.orders;

@SpringBootApplication
public class OrdersApplication {
}
```

Trong cấu hình mặc định, component scan chủ yếu bắt đầu từ package chứa class cấu hình và các package con. Nếu `PaymentAdapter` nằm ở `com.example.sharedpayments` và không có cấu hình import/scan, Spring có thể **không tự đăng ký** adapter đó.

Các hướng sửa có chủ đích:

- Đưa bean vào phạm vi package được scan nếu phù hợp cấu trúc dự án.
- `@Import(PaymentAdapterConfiguration.class)` hoặc import configuration tạo bean rõ ràng.
- Cấu hình `scanBasePackages` hoặc `@ComponentScan` nếu dự án thực sự cần quét nhiều package và hiểu rủi ro kéo thêm bean.

**Không nên** mở scan tới toàn bộ namespace của công ty chỉ để sửa một test: điều đó có thể đưa vào những adapter production không liên quan, sinh trùng bean hoặc khiến test gọi phụ thuộc ngoài ý muốn.

### 4.2. Test slice cố ý không tải phần còn lại của ứng dụng

`@WebMvcTest` và `@DataJpaTest` được thiết kế để chỉ tải phần cấu hình phù hợp với mục tiêu kiểm tra. Khi một controller cần service, test slice HTTP có thể không có service đó:

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebTest {

    @Autowired MockMvc mvc;

    // Với Spring Framework 6.2+ và stack test hỗ trợ @MockitoBean:
    @MockitoBean OrderService orderService;

    @Test
    void rejectsMalformedRequestBody() throws Exception {
        mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{"))
                .andExpect(status().isBadRequest());
    }
}
```

Ví dụ giả định `OrderController` có endpoint nhận JSON và validation/exception mapping phù hợp; đoạn trích lược `import` để nhấn mạnh phạm vi. Với Spring Boot cũ hơn, `@MockBean` có thể là cơ chế thay thế tương ứng; cần kiểm tra API được hỗ trợ bởi phiên bản Framework/Boot của dự án.

**Vì sao dùng mock ở đây là hợp lý?** Mục tiêu bài test là phản hồi HTTP khi payload sai; không yêu cầu Spring tải `OrderService` hay PostgreSQL thật. Bean giả giúp thỏa constructor của controller trong slice.

**Nhưng nếu yêu cầu là “POST /api/orders thực sự lưu order vào PostgreSQL”**, dùng `@WebMvcTest` và mock service sẽ không đủ bằng chứng. Khi đó phải dựng bài test qua service và adapter thật, chẳng hạn `@SpringBootTest(webEnvironment = RANDOM_PORT)` với PostgreSQL Testcontainers và assertion trạng thái DB.

> Thiếu bean vì **test slice** là một quyết định phạm vi; thiếu bean vì **application wiring sai** là lỗi tích hợp. Không nên dùng cùng một cách sửa cho cả hai.

### 4.3. `@Profile` không khớp

Ví dụ:

```java
@Service
@Profile("payments-real")
class HttpPaymentGateway implements PaymentGateway {
    // Gọi provider thật.
}
```

Nếu test chỉ bật `@ActiveProfiles("it")`, bean trên không được đăng ký. Có thể dùng một implementation dành cho môi trường test:

```java
@Service
@Profile("payments-stub")
class StubPaymentGateway implements PaymentGateway {
    // Trả kết quả có kiểm soát.
}

@SpringBootTest
@ActiveProfiles({"it", "payments-stub"})
class OrderApplicationIT {
    // Khởi tạo với stub theo chính sách của bài test.
}
```

Tuy nhiên, hai profile `payments-real` và `payments-stub` đều có thể được bật cùng lúc nếu cấu hình sai. Khi đó hai bean cùng type xuất hiện và phát sinh `NoUniqueBeanDefinitionException`. Thiết kế profile độc lập, thể hiện rõ policy hoặc dùng điều kiện chọn implementation tránh trạng thái mâu thuẫn.

### 4.4. `@ConditionalOnProperty` không khớp

Ví dụ cấu hình rõ ràng:

```java
@Configuration(proxyBeanMethods = false)
class PaymentGatewayConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "payments",
        name = "adapter",
        havingValue = "stub"
    )
    PaymentGateway stubPaymentGateway() {
        return new StubPaymentGateway();
    }

    @Bean
    @ConditionalOnProperty(
        prefix = "payments",
        name = "adapter",
        havingValue = "http"
    )
    PaymentGateway httpPaymentGateway(
            PaymentHttpClient httpClient) {
        return new HttpPaymentGateway(httpClient);
    }
}
```

Nếu `payments.adapter` chưa được cấu hình hoặc có giá trị khác `stub`/`http`, có thể **không có bean `PaymentGateway`** nào. Test cần quyết định rõ mode:

```java
@SpringBootTest(
    properties = "payments.adapter=stub"
)
class PaymentCoordinatorIT {
    // Chỉ chọn stub adapter theo điều kiện.
}
```

Đoạn cấu hình trên giả định các constructor/class `PaymentGateway`, `StubPaymentGateway`, `HttpPaymentGateway` và `PaymentHttpClient` tồn tại; mục đích là minh họa điều kiện đăng ký bean. Nếu application không import/scan `PaymentGatewayConfiguration`, chỉ đặt property **không đủ** để tạo bean; phải kiểm tra cả nguồn cấu hình lẫn condition.

Đừng tự động thêm `matchIfMissing = true` chỉ để test xanh. Điều đó có thể khiến production chọn stub khi thiếu một property quan trọng. Nếu production cần cấu hình bắt buộc, thiết kế fail-fast có thể là lựa chọn an toàn hơn.

### 4.5. Generic và qualifier cũng có thể làm “thiếu bean”

Spring có thể phân giải dependency theo **generic type**, qualifier và metadata khác chứ không chỉ tên interface thô. Chẳng hạn bean `Handler<OrderCreated>` không nhất thiết là ứng viên phù hợp cho `Handler<PaymentCaptured>`.

Ngoài ra:

```java
CheckoutService(
        @Qualifier("priorityPaymentGateway")
        PaymentGateway gateway) {
    this.gateway = gateway;
}
```

Nếu chỉ có bean tên `standardPaymentGateway`, lỗi có thể thông báo không có bean **thỏa qualifier**, dù trong context có một bean kiểu `PaymentGateway`. Hãy đối chiếu chính xác **type, generic, qualifier, bean name** được yêu cầu.

## 5. Chẩn đoán nhiều bean: trùng ứng viên khác với trùng tên

### 5.1. Hai implementation cùng type dẫn đến `NoUniqueBeanDefinitionException`

Ví dụ:

```java
interface NotificationSender {
    void send(String orderId);
}

@Component("emailNotificationSender")
class EmailNotificationSender implements NotificationSender {
    public void send(String orderId) { /* ... */ }
}

@Component("smsNotificationSender")
class SmsNotificationSender implements NotificationSender {
    public void send(String orderId) { /* ... */ }
}

@Service
class OrderNotifier {
    OrderNotifier(NotificationSender sender) {
        // Không biết nên chọn email hay sms.
    }
}
```

Khi cả hai adapter được scan, constructor nhận một `NotificationSender` là mơ hồ.

**Cách sửa phụ thuộc vào nghiệp vụ:**

- Nếu use case phải gửi **email**, tiêm đúng bean bằng `@Qualifier("emailNotificationSender")`.
- Nếu có một mặc định thực sự, có thể đánh dấu đúng một bean bằng `@Primary`. Cần hiểu điều gì xảy ra khi thêm implementation mới.
- Nếu cần gửi **cả email lẫn SMS**, inject `List<NotificationSender>` hoặc `Map<String, NotificationSender>` và thực thi quy tắc chọn/duyệt rõ ràng.
- Nếu hai implementation chỉ tồn tại trong những môi trường khác nhau, dùng profile/condition loại trừ nhau để không cùng active.

Ví dụ giải quyết bằng qualifier:

```java
@Service
class OrderNotifier {
    private final NotificationSender sender;

    OrderNotifier(
            @Qualifier("emailNotificationSender")
            NotificationSender sender) {
        this.sender = sender;
    }

    void notifyOrder(String orderId) {
        sender.send(orderId);
    }
}
```

Không nên dùng `@Primary` một cách tùy tiện khi nghiệp vụ cần chọn đúng provider theo use case; nhãn primary tạo mặc định trên nhiều điểm inject và có thể làm lỗi định tuyến khó nhận biết.

### 5.2. Cùng bean name dẫn đến `BeanDefinitionOverrideException`

Đây là lỗi **khác** trường hợp hai bean cùng type. Ví dụ production có:

```java
@Configuration
class PaymentConfig {
    @Bean("paymentGateway")
    PaymentGateway paymentGateway() {
        return new RemotePaymentGateway();
    }
}
```

Và test import thêm:

```java
@TestConfiguration
class PaymentTestConfig {
    @Bean("paymentGateway")
    PaymentGateway paymentGateway() {
        return new StubPaymentGateway();
    }
}
```

Nếu cả hai cấu hình được đăng ký và bean definition overriding bị vô hiệu hóa, Spring có thể báo `BeanDefinitionOverrideException`. Khi đó `@Primary` **không** giải quyết hai định nghĩa cùng tên, vì lỗi đã xảy ra ở bước đăng ký.

Cách sửa:

1. Xem cả hai nguồn BeanDefinition nào đang cùng khai báo tên `paymentGateway`.
2. Nếu cần thay một bean production trong test, cân nhắc cơ chế **test bean override có chủ đích**, ví dụ `@MockitoBean` khi phù hợp mục tiêu.
3. Nếu hai bean nên tồn tại song song, đặt tên riêng và chọn bằng `@Qualifier`/`@Primary` theo thiết kế.
4. Nếu chỉ nên có một bean theo môi trường, dùng profile/condition rõ ràng để tránh đăng ký hai định nghĩa.

Không bật `spring.main.allow-bean-definition-overriding=true` chỉ để “dập lỗi” khi chưa hiểu bean nào sẽ thắng. Việc thay định nghĩa âm thầm có thể khiến integration test kiểm tra stub trong khi production dùng adapter thật.

## 6. `@TestConfiguration`, `@Import` và bean override trong test

`@TestConfiguration` dùng để cung cấp bean hoặc cấu hình hỗ trợ test. Một class `@TestConfiguration` ở cấp top-level thường cần được **import rõ ràng** ở nơi muốn dùng, trong khi một nested static test configuration có thể được Spring Boot test phát hiện theo quy tắc hỗ trợ của nó.

Ví dụ test muốn thay **dịch vụ bên ngoài** bằng một fake có thể điều khiển, nhưng vẫn giữ repository và PostgreSQL thật:

```java
@SpringBootTest
@Import(PaymentStubConfiguration.class)
class CreateOrderIntegrationIT {
    // Luồng create order vẫn cần real service và real DB.
}

@TestConfiguration(proxyBeanMethods = false)
class PaymentStubConfiguration {
    @Bean
    @Primary
    PaymentGateway predictablePaymentGateway() {
        return new StubPaymentGateway();
    }
}
```

Ví dụ trên giả định bean `PaymentGateway` production có **tên khác** với `predictablePaymentGateway`, để tránh tranh chấp tên. `@Primary` cho Spring một ứng viên mặc định khi có nhiều bean type đó. Nếu production adapter kết nối network trong lúc khởi tạo, chỉ thêm `@Primary` **không bảo đảm ngăn** bean production khởi tạo hoặc gọi ra ngoài; khi đó nên cấu hình loại bean production bằng profile/condition hoặc dùng cơ chế override rõ ràng.

### 6.1. `@MockitoBean` dùng khi nào?

Với Spring Framework từ phiên bản hỗ trợ `@MockitoBean` (và Spring Boot tương ứng):

```java
@SpringBootTest
class CreateOrderIntegrationIT {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired OrderService orderService;

    // Configure Mockito behavior theo một kịch bản cụ thể,
    // rồi assert tác dụng phụ của OrderService với các adapter thật khác.
}
```

Khi chỉ có một bean phù hợp, `@MockitoBean` có thể thay bean đó bằng mock; khi chưa có, tùy strategy nó có thể tạo bean mới. Nếu có nhiều ứng viên, cần chỉ rõ target bằng name/qualifier. Cú pháp/API có thể khác trên Spring Boot cũ: `@MockBean` là cơ chế quen thuộc nhưng đã được đánh dấu deprecated trong những phiên bản mới. Luôn dùng API đúng dependency mà repository thực sự sử dụng.

**Giới hạn bằng chứng:** nếu đang muốn kiểm tra client HTTP thật, repository hay Kafka publisher, mock chính adapter đó sẽ làm mất ranh giới tích hợp quan trọng. Mock chỉ thích hợp với phụ thuộc **ngoài phạm vi** của tình huống đã định.

### 6.2. `@Primary`, `@Qualifier` và override không tương đương

| Cơ chế | Giải quyết vấn đề nào? | Không giải quyết điều gì? |
| --- | --- | --- |
| `@Qualifier` | Chỉ rõ dependency được inject tại một điểm tiêu thụ | Không tạo bean thiếu hoặc xử lý cấu hình khởi tạo sai. |
| `@Primary` | Chỉ định mặc định khi có nhiều ứng viên phù hợp | Không loại bỏ BeanDefinition cùng tên, không ngăn bean khác khởi tạo. |
| `@Profile`/`@Conditional...` | Chọn bean được đăng ký theo môi trường/cấu hình | Cần property/profile đúng và cấu hình được scan/import. |
| `@Import` | Đưa một configuration/class vào context cụ thể | Có thể tạo trùng nếu import không tính đến cấu hình đã có. |
| `@MockitoBean`/test override | Thay hoặc tạo mock trong test theo strategy | Không xác minh được hành vi thực của bean bị mock. |
| `@DirtiesContext` | Buộc context được tạo lại trong những điều kiện cần thiết | Không sửa lỗi scan, qualifier, condition hoặc bean definition thực. |

## 7. Cấu hình không khớp: profile, property và nguồn kết nối

Một application context có thể đăng ký đúng bean nhưng dùng **cấu hình sai**, ví dụ:

- Test kỳ vọng PostgreSQL Testcontainers nhưng `spring.datasource.url` trỏ H2 hoặc DB ngoài.
- Kafka consumer test kỳ vọng bootstrap URL động nhưng config cũ trỏ `localhost:9092`.
- Test bật profile `it` nhưng property `payment.adapter=real` bị override ở nguồn ưu tiên cao.
- `@ConditionalOnProperty` cần `feature.outbox.enabled=true` nhưng test không cấu hình.
- `@ConfigurationProperties` không bind được do đổi tên key hoặc sai kiểu giá trị.

### 7.1. Chỉ nhìn `application-it.yml` chưa đủ

Các nguồn property có thể đến từ `@SpringBootTest(properties=...)`, `@TestPropertySource`, system properties, environment variables, profile config, `@DynamicPropertySource` và những cơ chế test khác. Spring có quy tắc ưu tiên theo nguồn; `@DynamicPropertySource` có độ ưu tiên cao so với `@TestPropertySource` trong Spring TestContext.

Thay vì hỏi “đã khai báo ở file nào?”, hãy hỏi **“giá trị hiệu lực tại lúc context được tạo là gì và đến từ nguồn nào?”**. Với thông tin không nhạy cảm, có thể ghi host/port, active profile và tên nguồn cấu hình trong log chẩn đoán. Không log password, secret, connection URL chứa token hoặc payload khách hàng.

### 7.2. Kết nối PostgreSQL Testcontainers qua `@DynamicPropertySource`

Đây là khung test minh họa dùng **JUnit 5, Spring Boot, Testcontainers**; tên application và bảng được giả định:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("it")
@Testcontainers
class PersistenceContextWiringIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired ApplicationContext context;
    @Autowired Environment environment;
    @Autowired JdbcTemplate jdbc;

    @Test
    void contextUsesExpectedProfilesAndRealPostgres() {
        assertThat(environment.getActiveProfiles()).contains("it");
        assertThat(context.containsBean("dataSource")).isTrue();
        Integer result = jdbc.queryForObject(
                "select 1", Integer.class
        );
        assertThat(result).isEqualTo(1);
    }
}
```

Test này chứng minh context tải được, bean datasource được tạo và truy vấn SQL chạy qua datasource đã cấu hình cho test. Để xác nhận **thực sự** là container PostgreSQL mong muốn, có thể bổ sung truy vấn PostgreSQL đặc thù hoặc đối chiếu thông tin kết nối đã che secrets; chỉ `select 1` tự nó không phân biệt PostgreSQL với một database khác.

Code giả định có Spring Boot test, Spring JDBC, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL, Docker và application context tải được. `@SpringBootTest` tải toàn bộ ứng dụng theo cấu hình hiện tại; nếu application có thêm bean Kafka/HTTP bắt buộc, cần cấp phụ thuộc tương ứng hoặc dùng slice hẹp phù hợp mục tiêu.

Một lưu ý: với HTTP server thực `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request chạy ở một luồng khác; `@Transactional` gắn vào phương thức test không tự rollback transaction ở luồng server. Nếu muốn xác minh commit, hãy đọc dữ liệu sau request và chủ động dọn fixture.

### 7.3. Cấu hình Spring Boot sai không đồng nghĩa container lỗi

Ví dụ:

```text
PostgreSQL container: running, accepts connections
Spring application: Failed to configure a DataSource
Root cause: property spring.datasource.url chưa được cung cấp cho context
```

Đây là lỗi **gắn kết cấu hình** giữa Testcontainers và Spring, không phải tiến trình PostgreSQL chết. Cần kiểm tra annotation `@DynamicPropertySource` có nằm đúng test class không, method có `static` không, container được khai báo đúng và có config/profile khác ghi đè hoặc vô hiệu hóa datasource không.

Ngược lại, nếu Spring lấy được JDBC URL nhưng mạng Docker/host không thể truy cập hoặc authentication thất bại, phải xem cả container log, mapped port, credentials và stack trace của JDBC driver.

## 8. Đọc Condition Evaluation Report khi auto-configuration không chạy

Khi Spring Boot tạo context, nhiều auto-configuration class được bật/tắt dựa trên điều kiện như classpath, bean hiện diện, property hoặc loại web application. Ví dụ datasource auto-configuration có thể không chạy nếu thiếu dependency hoặc đã có một bean khác thay thế.

Thông tin về **positive/negative matches** trong Condition Evaluation Report giúp trả lời “vì sao Spring không tạo bean đó?” thay vì suy đoán.

Trong môi trường test có thể bật logging phục vụ điều tra:

```java
@SpringBootTest(properties = {
    "debug=true",
    "logging.level.org.springframework.context.annotation=DEBUG",
    "logging.level.org.springframework.beans.factory.support=DEBUG"
})
class ContextDiagnosisIT {
    // Chỉ bật log chi tiết khi thực sự cần điều tra.
}
```

`debug=true` ở Spring Boot có thể khiến condition evaluation details được in khi khởi động. Độ chi tiết và cách in báo cáo khác nhau tùy phiên bản; cần đọc những điều kiện liên quan bean đang thiếu, chẳng hạn:

```text
PaymentGatewayAutoConfiguration:
  Did not match:
    - @ConditionalOnProperty(payments.adapter=real)
      found different value 'stub'
```

Đây là một **minh họa dạng log**, không phải output chính xác của một phiên bản Spring cụ thể. Nếu test đang tải sai slice, report cũng có thể chỉ ra auto-configuration không thuộc tập được import.

Không bật mức `TRACE/DEBUG` rộng trong mọi lần chạy CI mà không giới hạn: log rất dài và có nguy cơ lộ cấu hình nhạy cảm. Có thể dùng log chi tiết trong job chuyên chẩn đoán và đính kèm artifact đã lọc.

### 8.1. Kiểm tra BeanDefinition của context đã khởi tạo thành công

Nếu context **đã tạo được**, một test nhỏ có thể xác nhận có bao nhiêu bean phù hợp:

```java
@Autowired ApplicationContext context;

@Test
void hasOnePersistencePort() {
    String[] names =
            context.getBeanNamesForType(OrderPersistencePort.class);

    assertThat(names).hasSize(1);
    // Sau đó kiểm tra hành vi thật của adapter qua PostgreSQL.
}
```

Đoạn này giả định `OrderPersistencePort` là interface thật trong application. **Nếu context đã thất bại trước test body**, code trên không chạy được; hãy dùng exception/condition report hoặc một test context nhỏ hơn để điều tra. Một số bean có thể là Spring proxy; đừng dựa vào `bean.getClass() == JpaOrderAdapter.class` như phép xác nhận duy nhất vì runtime class có thể là proxy.

### 8.2. Dùng `ApplicationContextRunner` để cô lập một điều kiện cấu hình

Spring Boot cung cấp `ApplicationContextRunner` trong thư viện test, hữu ích để kiểm tra cấu hình độc lập với toàn application:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import static org.assertj.core.api.Assertions.assertThat;

class PaymentGatewayConditionsTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(PaymentGatewayConfiguration.class);

    @Test
    void registersStubOnlyWhenSelected() {
        runner.withPropertyValues("payments.adapter=stub")
                .run(context -> {
                    assertThat(context).hasSingleBean(PaymentGateway.class);
                    assertThat(context).hasBean("stubPaymentGateway");
                });
    }

    @Test
    void reportsMissingGatewayWithoutMode() {
        runner.run(context -> {
            assertThat(context)
                    .doesNotHaveBean(PaymentGateway.class);
        });
    }
}
```

Ví dụ dựa trên `PaymentGatewayConfiguration` ở phần trước, với những dependency cần thiết có thể được cung cấp qua runner. Nó phù hợp để chứng minh **condition đăng ký bean**, không thay thế cho integration test qua HTTP, PostgreSQL hoặc Kafka thật. Khi cần chẩn đoán startup failure theo cấu hình, cách này nhanh và ít nhiễu hơn khởi chạy toàn ứng dụng.

## 9. Context caching có thể làm lỗi xuất hiện “chỉ khi chạy cả suite”

Spring TestContext **cache ApplicationContext** để giảm thời gian khởi tạo. Cache key phụ thuộc vào nhiều yếu tố của cấu hình test như class cấu hình, active profiles, property sources, context customizers và các override bean. Hai test dùng cấu hình tương đương có thể chia sẻ context; thay đổi mutable state bên trong một bean đã khởi tạo có thể ảnh hưởng test khác.

Triệu chứng thường thấy:

- Test chạy riêng xanh nhưng chạy sau một test khác thì không thấy bean/nhận dữ liệu sai.
- Một test đổi property hoặc sửa state của singleton tại runtime và giả định Spring tự dựng lại context.
- Hai class dùng chung `@DynamicPropertySource` kế thừa nhưng liên kết đến những container hoặc cổng động khác nhau.
- `@MockBean`/`@MockitoBean` hoặc một `@TestConfiguration` không thống nhất làm context bị chia thành nhiều biến thể, chậm suite hoặc làm người đọc nhầm phạm vi.

**Hướng xử lý:** xác định những phần nào là cấu hình bất biến của context, những phần nào là dữ liệu mutable cần reset. Các thay đổi về active profile hoặc property **được khai báo trong metadata test** thường tạo cấu hình context khác nhau; chỉnh một system property sau khi context đã cache lại không tương đương đổi cấu hình test từ đầu.

`@DirtiesContext` có thể buộc Spring đánh dấu context cần đóng và tạo lại ở lần sau. Đây là công cụ hữu ích khi test thực sự thay đổi cấu hình/state không thể reset an toàn, nhưng dùng đại trà sẽ làm suite chậm và có thể che các vấn đề cô lập fixture/bean state.

Với `@DynamicPropertySource` thừa kế ở test class khác nhau nhưng cần giá trị khác nhau, phải kiểm tra chiến lược cache/dynamic properties; trong những trường hợp không thể chia sẻ context an toàn, dùng cấu hình tách biệt hoặc `@DirtiesContext` có chủ đích.

### 9.1. Spring context cache khác data isolation

Chia sẻ một ApplicationContext không đồng nghĩa được phép chia sẻ dữ liệu nghiệp vụ. PostgreSQL rows, Redis keys, Kafka topics, giả lập HTTP request và mutable singleton cần được cô lập/reset theo quy tắc suite. Một test có bean wiring đúng vẫn có thể thất bại vì state từ test khác; đừng chữa bằng cách thêm `@DirtiesContext` khi nguồn nhiễm là dữ liệu ngoài context chưa được cleanup.

## 10. Quy trình chẩn đoán từng bước cho CI và máy cá nhân

### Bước 1 — Ghi nhận bằng chứng đầu vào

Lưu tên test class, commit, Spring Framework/Boot version, JUnit version, profiles, thông tin môi trường CI, và toàn bộ exception chain. Chỉ một lỗi setup có thể khiến rất nhiều test trong cùng context báo fail; đừng tính chúng thành từng lỗi nghiệp vụ độc lập ngay.

### Bước 2 — Xác định test đang dựng loại context nào

Đọc annotation tại test class và base class: `@SpringBootTest`, `@WebMvcTest`, `@DataJpaTest`, `@ContextConfiguration`, `@ActiveProfiles`, `@TestPropertySource`, `@Import`, `@MockitoBean`/`@MockBean`. Kiểm tra có nested `@TestConfiguration` nào không.

### Bước 3 — Tìm dependency lỗi sâu nhất

Nếu thông báo là `UnsatisfiedDependencyException`, tìm tiếp `NoSuchBeanDefinitionException`, `NoUniqueBeanDefinitionException` hoặc `BeanCreationException`. Ghi bean đang được tạo, constructor parameter index, requested type/generic/qualifier và bean names được liệt kê.

### Bước 4 — Kiểm tra nguồn đăng ký bean

Bean có `@Component`/`@Service`/`@Repository` hay `@Bean` không? Package có được scan không? Config có được import không? Slice có loại bean đó không? Bean có bị chặn bởi `@Profile` hoặc `@Conditional...` không?

### Bước 5 — Nếu nhiều bean, phân biệt trùng type và trùng name

Hai ứng viên cùng interface cần xét `@Qualifier`/`@Primary`/profile. Hai BeanDefinition cùng tên cần xét nguồn khai báo và cơ chế override. Không dùng một property global để lờ mọi lỗi trùng bean.

### Bước 6 — Xác minh property hiệu lực và phụ thuộc thật

Kiểm tra active profiles, property sources và condition evaluation. Với Testcontainers, lấy URL/port động bằng API container; nếu Spring không kết nối được, xem thêm logs của PostgreSQL, Kafka, Redis và mapped ports. Không ghi secrets vào báo cáo.

### Bước 7 — Sửa tại mức hẹp nhất mà vẫn bảo vệ mục tiêu

Nếu test chỉ kiểm tra HTTP mapping, có thể mock service trong `@WebMvcTest`. Nếu integration test cần DB thật, đừng mock repository; hãy sửa wiring/config để Spring sử dụng adapter và datasource thật. Giữ test bị lỗi làm regression evidence nếu nguyên nhân là lỗi cấu hình/bean thực.

### Bước 8 — Chạy lại và kiểm tra assertion có ý nghĩa

Context khởi tạo thành công mới là điều kiện tiên quyết. Cần tiếp tục xác minh hành vi thật: API trả đúng contract, database lưu record, message được xử lý, transaction rollback đúng tình huống. Kiểm tra JUnit report để biết số test thực sự được chạy; “BUILD SUCCESSFUL” không đảm bảo tất cả test liên quan đã được chọn.

## 11. Ma trận lỗi → điều tra → cách sửa

| Triệu chứng cụ thể | Nghi vấn ưu tiên | Cách xử lý đúng trọng tâm |
| --- | --- | --- |
| `@WebMvcTest` báo thiếu `OrderService` | Slice không đăng ký service | Mock service nếu chỉ test MVC; dùng `@SpringBootTest` nếu test cả luồng. |
| `@SpringBootTest` không thấy adapter ngoài package | Component scan hoặc config import thiếu | Chỉnh package/`@Import`/scan có chủ đích. |
| Có `@Service` nhưng vẫn thiếu bean | Profile/conditional/generic/qualifier không khớp | Xem active profile, property/condition report, requested type. |
| `NoUniqueBeanDefinitionException` liệt kê hai payment gateway | Hai implementation active | Chọn `@Qualifier`/`@Primary` hoặc profile/condition loại trừ nhau. |
| `BeanDefinitionOverrideException` | Trùng **bean name** | Loại đăng ký trùng hoặc dùng test override có chủ đích; `@Primary` không sửa loại lỗi này. |
| `BeanCreationException` ở `dataSource` | URL/credentials/network/driver/config | Đối chiếu Testcontainers URL, property hiệu lực, DB logs. |
| `BeanCreationException` ở Flyway | Migration hoặc schema sai | Kiểm tra migration version, DB schema, SQL error. |
| `ConfigurationPropertiesBindException` | Key, kiểu dữ liệu, validation property sai | Sửa property và kiểm thử bind trong môi trường có profile phù hợp. |
| `ApplicationContext failure threshold exceeded` | Lỗi context đã xảy ra trước đó | Tìm và phân tích **exception đầu tiên**, không chỉ dòng threshold. |
| Chỉ lỗi khi chạy nhiều class | Mutable singleton, context reuse, fixture dùng chung | Reset state, cô lập dữ liệu; chỉ dùng `@DirtiesContext` nếu cần. |
| Bean proxy có runtime class khác class triển khai | Spring AOP/transaction/security proxy | Kiểm chứng hành vi và type/bean definition thay vì so class bằng toán tử `==`. |

## 12. Một số anti-pattern dễ biến integration test thành test xanh giả

1. **Tạo mock cho mọi bean đang thiếu.** Có thể làm context khởi động nhưng che mất lỗi wiring của production. Chỉ mock phụ thuộc ngoài phạm vi bài test.
2. **Bật overriding toàn cục.** Có thể thay bean thật bằng stub cùng tên mà người viết không biết.
3. **Gắn `@Primary` cho mọi bean test.** Khi hai provider phải được chọn bằng nghiệp vụ, primary có thể che sai thiết kế.
4. **Mở component scan quá rộng.** Kéo thêm service/client thật không cần thiết, thậm chí kết nối dịch vụ ngoài.
5. **Dùng `@DirtiesContext` để sửa nhiễm fixture.** Context mới không xóa hàng PostgreSQL, key Redis hoặc event Kafka còn sót.
6. **Nhìn `@SpringBootTest` và kết luận mọi adapter đều thật.** Test config vẫn có thể thay beans, datasource hoặc profile.
7. **Chỉ kiểm tra context “loads” rồi tuyên bố use case đúng.** Context tải được không chứng minh SQL, HTTP, event hay rollback đúng.
8. **Tăng timeout Testcontainers khi bean không được đăng ký.** Lỗi thiếu bean là lỗi cấu hình Spring; phải xem nguyên nhân, không tăng thời gian chờ.
9. **Bỏ qua failure đầu tiên trong báo cáo CI.** Những test dùng chung context có thể chỉ nhận lỗi threshold lặp lại, che lỗi gốc.
10. **In toàn bộ Environment vào log.** Có thể lộ password, token, key; chỉ ghi metadata cần thiết và đã che secrets.

## 13. Bài tập thực hành: phân loại và khoanh vùng

### Tình huống A — Một controller test không thể tạo context

```text
@WebMvcTest(OrderController.class)
Error creating bean 'orderController'
No qualifying bean of type 'OrderService'
```

**Câu hỏi:** nên thêm `@ComponentScan` toàn application hay thay đổi cách dựng test?

**Gợi ý:** xác định mục tiêu trước. Nếu chỉ kiểm tra mapping/validation/status HTTP, cung cấp `@MockitoBean OrderService` trong slice. Nếu cần xác minh service ghi DB, chuyển sang test tích hợp rộng hơn với bean thật và PostgreSQL Testcontainers. Không mở scan toàn ứng dụng khi không cần.

### Tình huống B — Hai adapter được bật cùng lúc

```text
NoUniqueBeanDefinitionException:
PaymentGateway expected single matching bean but found 2:
httpPaymentGateway,stubPaymentGateway
Active profiles: it,payments-real,payments-stub
```

**Câu hỏi:** nên thêm `@Primary` vào stub ngay không?

**Gợi ý:** trước hết xác minh vì sao cả hai profile active. Nếu chính sách là chỉ dùng một adapter theo môi trường, sửa profile/condition để loại trừ nhau. Nếu use case cần hai adapter đồng thời, constructor phải chỉ rõ dependency mong muốn bằng qualifier hoặc một bộ chọn nghiệp vụ. `@Primary` chỉ phù hợp khi có một mặc định thật sự.

### Tình huống C — Có đúng một BeanDefinition nhưng vẫn không khởi tạo được

```text
BeanCreationException: Error creating bean with name 'orderRepository'
Caused by: ... Unable to obtain JDBC Connection
```

**Câu hỏi:** đây có phải lỗi thiếu bean?

**Gợi ý:** không nhất thiết. Repository đã được đăng ký nhưng khởi tạo/vận hành thất bại vì datasource. Kiểm tra property JDBC hiệu lực, URL lấy từ PostgreSQL Testcontainers, container readiness, credentials, Spring profile và logs.

### Tình huống D — Test xanh riêng, đỏ khi chạy cả suite

Hai test class dùng một nested/inherited `@DynamicPropertySource` nhưng trỏ đến container khác nhau; bean datasource đôi khi giữ URL cũ. Cùng lúc các test dùng chung `requestId` và dữ liệu PostgreSQL.

**Gợi ý:** tách hai hướng điều tra: **context cache/configuration** và **data isolation**. Chỉ dùng `@DirtiesContext` khi cần tạo lại context theo dynamic property khác; còn dữ liệu thì cần fixture ID riêng, cleanup và chiến lược container/schema phù hợp. Không dùng một annotation để thay tất cả biện pháp cô lập.

### Tình huống E — `@TestConfiguration` tạo trùng bean name

Test import một `@TestConfiguration` khai báo `@Bean("paymentGateway")`, trong khi production configuration cũng có `@Bean("paymentGateway")`.

**Gợi ý:** kiểm tra có thật sự muốn thay bean production không. Nếu muốn mock dependency bên ngoài, dùng cơ chế test override hỗ trợ bởi phiên bản hiện tại; nếu cần fake riêng, chọn tên bean riêng và xác định cách inject; nếu chỉ nên có một adapter theo profile, dùng condition rõ ràng. Không bật override toàn cục để che đăng ký trùng.

### Bài tập tổng hợp

Thiết kế hai bài test:

1. **MVC slice:** `@WebMvcTest(OrderController.class)`, fake/mock `OrderService` và assertion HTTP response khi payload không hợp lệ. Nêu rõ test không chứng minh PostgreSQL persistence.
2. **Luồng tích hợp:** `@SpringBootTest` cùng PostgreSQL Testcontainers, controller/service/persistence adapter thật, và một request tạo order có `requestId` duy nhất. Assert response **và** bản ghi từ database sau request; chủ động cleanup. Nếu PaymentGateway ngoài phạm vi, giải thích rõ vì sao dùng mock/stub cho gateway mà vẫn giữ persistence thật.

Sau đó tạo một lỗi có chủ đích bằng cách tắt profile đăng ký `OrderService`, ghi lại exception chain và Condition Evaluation Report. Chỉ rõ ở **bước nào** test thất bại, điều gì được quan sát và cách khắc phục không làm giảm phạm vi bằng chứng.

## 14. Checklist trước khi kết luận đã sửa xong lỗi context

- [ ] Đã ghi test class, Spring/Boot version, cấu hình test, active profiles và failure đầu tiên.
- [ ] Đã phân biệt thiếu BeanDefinition, nhiều ứng viên, trùng tên và bean khởi tạo thất bại.
- [ ] Đã xác minh component scan, `@Import`, slice scope và condition/profile của bean.
- [ ] Đã đối chiếu requested type, generic, `@Qualifier`, `@Primary` và tên bean.
- [ ] Đã kiểm tra property hiệu lực; các cấu hình URL/credential đã được che khi ghi log.
- [ ] Đã kiểm tra adapter thật/stub/mock có nằm đúng phạm vi bài test cần chứng minh.
- [ ] Đã giữ Testcontainers URL/port động, migration và fixture đúng môi trường.
- [ ] Đã xử lý context caching/mutable data đúng nguyên nhân, không lạm dụng `@DirtiesContext`.
- [ ] Test có assertion nghiệp vụ thật sau khi context khởi tạo được; báo cáo CI cho biết số test thực thi.
- [ ] Không tạo sửa đổi global che lỗi production chỉ để một test đơn lẻ chuyển xanh.

## Kết luận

Chẩn đoán lỗi Spring TestContext cần đi theo chuỗi **cấu hình được chọn → bean được đăng ký → dependency được phân giải → bean được khởi tạo → hành vi tích hợp được kiểm chứng**. Thiếu bean thường liên quan scan, slice, profile hoặc condition; nhiều bean cần quyết định rõ qualifier/default; trùng BeanDefinition name cần xử lý nguồn đăng ký; bean tạo thất bại phải kiểm tra property, driver, migration hoặc phụ thuộc thật. Khi giữ nguyên exception chain, đối chiếu cấu hình hiệu lực và chỉ thay test double tại ranh giới ngoài phạm vi, chúng ta vừa sửa được lỗi dựng context, vừa bảo vệ giá trị của các integration test đối với API, service, PostgreSQL, messaging và CI.
