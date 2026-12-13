# Tiêm phụ thuộc có qualifier, tên bean và nhiều implementation

Khi một ứng dụng Spring có nhiều bean cùng triển khai một interface, việc tiêm dependency theo **kiểu** không còn đủ để chọn chính xác đối tượng cần dùng. Ví dụ, cả `EmailSender` và `SmsSender` đều triển khai `MessageSender`. Một service thanh toán chỉ được gửi thông báo bằng email, còn service xác thực có thể ưu tiên SMS. Nếu chọn nhầm bean, chương trình có thể vẫn biên dịch và unit test dùng mock vẫn đạt, nhưng hành vi khi Spring khởi tạo ứng dụng lại sai.

Spring hỗ trợ xác định dependency thông qua **bean name**, `@Qualifier`, `@Primary` và các quy tắc chọn ứng viên. Với Mockito, còn một câu hỏi riêng: **mock nào được tiêm vào đối tượng đang test?** Việc sử dụng `@Mock` thuần Mockito khác với việc thay bean trong một `ApplicationContext` bằng `@MockitoBean` (hoặc `@MockBean` ở các phiên bản Spring Boot cũ).

Bài học nằm trong chương **Kết hợp Spring** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành thiết kế dễ kiểm thử bằng constructor injection, cấu hình nhiều implementation, dùng mock/stub để cô lập cổng bên ngoài, kiểm tra Spring wiring bằng context test, áp dụng matcher và `verify` vừa đủ, đồng thời tránh biến test thành bản sao mong manh của cấu trúc DI nội bộ.

## 1. Tình huống nền: một interface, hai implementation

Giả sử ứng dụng có hai kênh gửi thông báo:

```java
interface MessageSender {
    String send(String recipient, String message);
}

final class EmailSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        // Minh họa logic: ứng dụng thật có thể gọi dịch vụ email bên ngoài.
        return "EMAIL:" + recipient + ":" + message;
    }
}

final class SmsSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        // Minh họa logic: ứng dụng thật có thể gọi SMS gateway.
        return "SMS:" + recipient + ":" + message;
    }
}
```

Một service cần gửi qua email:

```java
final class OrderNotificationService {
    private final MessageSender sender;

    OrderNotificationService(MessageSender sender) {
        this.sender = sender;
    }

    String notifyPaid(String recipient, String orderId) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("recipient is required");
        }
        return sender.send(recipient, "Order " + orderId + " paid");
    }
}
```

`OrderNotificationService` không quan tâm chi tiết SMTP/SMS và dễ unit test vì chỉ phụ thuộc vào `MessageSender`. Tuy nhiên, khi Spring phải tạo instance thực tế, nó cần biết **trong hai bean cùng kiểu `MessageSender`, bean nào dành cho service này**.

Sơ đồ:

```mermaid
flowchart TD
    A["OrderNotificationService"] --> B{"Spring chọn MessageSender nào?"}
    B --> C["emailSender : MessageSender"]
    B --> D["smsSender : MessageSender"]
    C --> E["Gửi email"]
    D --> F["Gửi SMS"]
    G["@Qualifier hoặc cấu hình @Bean"] --> B
```

**Hai vấn đề phải tách riêng:**

1. **Chọn dependency trong Spring:** khi tạo `OrderNotificationService`, container chọn đúng bean.
2. **Kiểm tra hành vi trong test:** khi service đã có dependency, Mockito xác minh service gọi đúng API/đối số và trả kết quả phù hợp.

Một unit test tự tạo `new OrderNotificationService(mockSender)` giải quyết vấn đề thứ hai, nhưng **không tự chứng minh Spring chọn đúng bean ở vấn đề thứ nhất**.

## 2. Spring quyết định dependency theo kiểu như thế nào?

Trong constructor injection, Spring sử dụng kiểu của tham số để tìm bean thích hợp. Nếu chỉ có **một** bean `MessageSender`, Spring thường có thể tiêm trực tiếp. Nếu có **hai bean cùng thỏa kiểu**, sự lựa chọn có thể cần thêm thông tin.

| Tình huống | Hành vi thường gặp |
| --- | --- |
| Không có bean phù hợp theo kiểu | Không thỏa dependency bắt buộc; thường dẫn tới lỗi kiểu `NoSuchBeanDefinitionException`/`UnsatisfiedDependencyException` lúc tạo context |
| Chỉ một bean phù hợp | Tiêm bean đó |
| Nhiều bean, không có tiêu chí phân biệt đủ rõ | Lỗi không xác định duy nhất, thường có `NoUniqueBeanDefinitionException` |
| Một ứng viên được chọn bằng qualifier phù hợp | Tiêm ứng viên được chọn khi không còn nhập nhằng |
| Một ứng viên `@Primary` cho một dependency đơn | Có thể ưu tiên bean primary |
| Nhiều ứng viên được tiêm vào `List<MessageSender>` hoặc `Map<String, MessageSender>` | Spring có thể tập hợp các ứng viên thay vì chỉ chọn một |

Các quy tắc của Spring có thêm chi tiết như `@Priority`, khả năng khớp tên field/tham số và cách cấu hình application context. Vì vậy, **đừng xây thiết kế dựa trên suy đoán rằng tên biến tình cờ trùng bean name luôn được ưu tiên**. Khi việc chọn implementation là một yêu cầu quan trọng, hãy thể hiện rõ bằng qualifier hoặc cấu hình `@Bean`.

## 3. Bean name được tạo từ đâu?

*Bean name* là tên Spring dùng để quản lý một bean definition trong `ApplicationContext`. Tên này khác với tên kiểu Java.

### 3.1. Đặt tên tường minh bằng `@Component`

```java
import org.springframework.stereotype.Component;

@Component("emailSender")
class SpringEmailSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        return "EMAIL:" + recipient + ":" + message;
    }
}

@Component("smsSender")
class SpringSmsSender implements MessageSender {
    @Override
    public String send(String recipient, String message) {
        return "SMS:" + recipient + ":" + message;
    }
}
```

Nếu những class này nằm trong phạm vi component scanning, Spring tạo hai bean có tên đã khai báo. Không cần dựa vào quy tắc mặc định chuyển tên class thành bean name.

### 3.2. Đặt tên bằng `@Bean`

Khi muốn cấu hình bằng Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SenderConfiguration {
    @Bean("emailSender")
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }
}
```

Ở đây tên bean được gán tường minh là `emailSender` và `smsSender`. Nếu không khai báo tên trong `@Bean`, tên mặc định thường là **tên phương thức tạo bean**.

Hai cách `@Component` và `@Bean` là **các phương án cấu hình thay thế** trong ví dụ. Không đưa cả `SpringEmailSender`, `SpringSmsSender` và `SenderConfiguration` vào cùng phạm vi context nếu chúng cùng tạo những bean tên `emailSender` và `smsSender`; việc trùng tên có thể gây lỗi hoặc hành vi override không mong muốn tùy cấu hình.

### Bean name có phải qualifier không?

Spring có thể dùng bean name làm một giá trị khớp qualifier. Vì thế `@Qualifier("emailSender")` thường chọn đúng bean mang tên `emailSender`. Nhưng **qualifier về mặt khái niệm là điều kiện lọc ứng viên**, không chỉ là “lệnh tra cứu tên bean”; một qualifier tùy chỉnh có thể được gán cho nhiều bean và vẫn cần thêm cơ chế phân biệt.

## 4. `@Qualifier` trên constructor: chọn đúng implementation

Với hai bean cùng interface, cách diễn đạt rõ là đặt qualifier tại **điểm tiêm dependency**:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class QualifiedOrderNotificationService {
    private final MessageSender sender;

    // Một constructor nên không bắt buộc ghi @Autowired trong Spring hiện đại.
    QualifiedOrderNotificationService(
        @Qualifier("emailSender") MessageSender sender
    ) {
        this.sender = sender;
    }

    String notifyPaid(String recipient, String orderId) {
        return sender.send(recipient, "Order " + orderId + " paid");
    }
}
```

Trong context có cả `emailSender` và `smsSender`, Spring biết cần ứng viên khớp qualifier `emailSender`. Cách này phù hợp khi **tất cả lần tạo `QualifiedOrderNotificationService` bởi Spring đều phải dùng email**.

**Lưu ý scope của annotation:** Spring xử lý `@Qualifier` khi **chính Spring thực hiện injection**. Nếu test tự viết:

```java
MessageSender senderMock = mock(MessageSender.class);
QualifiedOrderNotificationService service =
    new QualifiedOrderNotificationService(senderMock);
```

thì constructor Java vẫn nhận đối số đã truyền. Annotation `@Qualifier` không tự thay `senderMock` bằng một bean trong context, vì test không nhờ Spring khởi tạo service.

### Có nên tiêm dependency qua field?

```java
@Autowired
@Qualifier("emailSender")
private MessageSender sender;
```

Spring hỗ trợ cách này, nhưng **constructor injection** thường dễ kiểm thử hơn: dependency là bắt buộc, dễ nhìn thấy ở API constructor, có thể dùng field `final` và không cần Spring context cho unit test. Với ứng dụng có nhiều implementation, khai báo qualifier tại constructor giúp làm rõ chính sách chọn bean ngay ở ranh giới phụ thuộc.

## 5. Dùng `@Bean` method có qualifier ở tham số

Không nhất thiết phải ghi `@Service` và component-scan class service. Có thể lắp ráp đối tượng tại một `@Configuration`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class NotificationWiring {
    @Bean("emailSender")
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }

    @Bean
    OrderNotificationService orderNotificationService(
        @Qualifier("emailSender") MessageSender sender
    ) {
        return new OrderNotificationService(sender);
    }
}
```

Đây là **cấu hình hoàn chỉnh, độc lập** với `SenderConfiguration` ở mục 3. Trong `NotificationWiring`, Spring biết chính xác cần truyền bean `emailSender` cho service. Constructor `OrderNotificationService(MessageSender sender)` không cần annotation Spring vì việc chọn bean đã nằm trong tham số của `@Bean` method.

Hai cách tổ chức có ý nghĩa thiết kế khác nhau:

- **Qualifier tại constructor:** class service tự khai báo chính sách chọn implementation khi Spring tạo nó.
- **Qualifier tại `@Bean` method:** quyết định lắp ráp nằm ở *composition root*; class service thuần Java, ít phụ thuộc Spring hơn.

Nếu muốn tái sử dụng `OrderNotificationService` ngoài Spring, cách thứ hai thường giữ lớp nghiệp vụ gọn hơn. Quan trọng là chọn một nơi rõ ràng cho quyết định chọn implementation thay vì phụ thuộc tên field một cách ngẫu nhiên.

## 6. `@Primary`: chọn mặc định cho một dependency đơn

Nếu đa số nơi cần `MessageSender` nên dùng email, có thể đánh dấu email là bean ưu tiên:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
class PrimarySenderConfiguration {
    @Bean("emailSender")
    @Primary
    MessageSender emailSender() {
        return new EmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new SmsSender();
    }
}
```

Một điểm injection không chỉ rõ qualifier:

```java
OrderNotificationService service(MessageSender sender) {
    return new OrderNotificationService(sender);
}
```

được Spring ưu tiên chọn `emailSender` khi chỉ có một bean primary phù hợp. Đoạn minh họa này là phần signature của một `@Bean` method (ví dụ đặt trong `@Configuration` tương ứng), không phải method Java tự động được Spring quản lý nếu đứng riêng lẻ.

**Những giới hạn quan trọng của `@Primary`:**

1. `@Primary` tác động chủ yếu đến việc cần **một ứng viên**. Nếu muốn nhận tất cả implementation dưới dạng collection, primary không loại bỏ các bean còn lại.
2. `@Qualifier("smsSender")` tại điểm injection vẫn yêu cầu bean phù hợp với qualifier đó; `@Primary` trên email **không phải quyền ghi đè qualifier**.
3. Nếu có nhiều bean primary cùng thỏa một dependency đơn, hệ thống vẫn có thể nhập nhằng.
4. `@Primary` không thể hiện tốt yêu cầu “service này **bắt buộc** phải dùng SMS”; khi đó `@Qualifier` cụ thể rõ hơn.

**Quy tắc chọn:** dùng `@Primary` cho mặc định thật sự có ý nghĩa trên toàn context; dùng `@Qualifier` khi một consumer cụ thể cần implementation khác, hoặc khi chính sự lựa chọn là một phần hợp đồng.

## 7. Qualifier tùy chỉnh không nhất thiết là bean name

`@Qualifier` có thể mô tả một **nhóm ứng viên**, không chỉ một tên duy nhất. Ví dụ:

```java
@Bean("emailSender")
@Qualifier("external")
MessageSender emailSender() {
    return new EmailSender();
}

@Bean("smsSender")
@Qualifier("external")
MessageSender smsSender() {
    return new SmsSender();
}
```

Đây là hai method thuộc một class `@Configuration` đã có các import `@Bean` và `@Qualifier`. Cả hai bean đều mang qualifier `external`. Nếu constructor yêu cầu:

```java
SomeService(@Qualifier("external") MessageSender sender) {
    // ...
}
```

thì **vẫn có hai ứng viên** thỏa điều kiện `external`. Qualifier đã lọc ứng viên nhưng chưa chắc chọn được đúng một bean. Có thể cần qualifier cụ thể hơn, `@Primary` phù hợp hoặc chỉnh lại thiết kế.

Trong dự án lớn, có thể tự định nghĩa annotation qualifier biểu đạt nghiệp vụ, ví dụ `@TransactionalSender` hoặc `@SmsChannel`, thay vì dùng chuỗi lặp ở nhiều lớp. Nhưng điều này chỉ nên làm khi thật sự có nhiều injection point dùng cùng quy tắc; không cần tạo annotation mới cho từng bean.

## 8. Tiêm nhiều implementation: `List`, `Set` và `Map`

Đôi khi ứng dụng cần **tất cả kênh gửi**, không phải chọn một. Spring hỗ trợ tiêm collection các bean cùng kiểu:

```java
import java.util.List;
import java.util.Map;

final class SenderCatalog {
    private final List<MessageSender> senders;
    private final Map<String, MessageSender> sendersByBeanName;

    SenderCatalog(
        List<MessageSender> senders,
        Map<String, MessageSender> sendersByBeanName
    ) {
        this.senders = List.copyOf(senders);
        this.sendersByBeanName = Map.copyOf(sendersByBeanName);
    }

    int count() {
        return senders.size();
    }

    MessageSender byName(String beanName) {
        MessageSender sender = sendersByBeanName.get(beanName);
        if (sender == null) {
            throw new IllegalArgumentException("Unknown sender: " + beanName);
        }
        return sender;
    }
}
```

Và cấu hình:

```java
@Bean
SenderCatalog senderCatalog(
    List<MessageSender> senders,
    Map<String, MessageSender> sendersByBeanName
) {
    return new SenderCatalog(senders, sendersByBeanName);
}
```

Method `@Bean` này có thể đặt vào `NotificationWiring` ở mục 5. Khi có hai bean `emailSender` và `smsSender`:

- `List<MessageSender>` nhận các implementation khớp kiểu. Nếu **thứ tự** là yêu cầu, dùng cơ chế như `@Order`/`Ordered` hoặc sắp xếp rõ ràng; đừng mặc định thứ tự dựa trên tên bean.
- `Set<MessageSender>` cũng có thể dùng để lấy các bean khớp kiểu, khi thích hợp.
- `Map<String, MessageSender>` thường chứa cặp **bean name → bean instance**, phù hợp khi logic cần tra theo tên cấu hình.
- `@Primary` **không làm danh sách chỉ còn một bean**; nó liên quan việc chọn một ứng viên đơn.

**Cảnh báo thiết kế:** Bean name là chi tiết của cấu hình DI. Nếu chuỗi `"emailSender"` được đưa vào database, message payload hoặc API công khai như một mã nghiệp vụ, việc đổi tên bean có thể vô tình phá hợp đồng. Với business routing, nên định nghĩa một kiểu khóa riêng (ví dụ enum `DeliveryChannel.EMAIL`/`SMS`) và xây registry có ánh xạ tường minh.

## 9. Unit test Mockito thuần: kiểm tra hành vi, không kiểm tra Spring wiring

Với `OrderNotificationService` ở mục 1, một unit test không cần khởi động Spring context:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderNotificationServiceUnitTest {
    @Mock
    MessageSender sender;

    @Test
    void delegatesToSenderWithCorrectBusinessData() {
        when(sender.send("user@example.test", "Order O-42 paid"))
            .thenReturn("ACCEPTED");

        OrderNotificationService service =
            new OrderNotificationService(sender);

        assertEquals("ACCEPTED",
                     service.notifyPaid("user@example.test", "O-42"));
        verify(sender).send("user@example.test", "Order O-42 paid");
    }
}
```

Test này có giá trị:

- Cô lập `MessageSender` bằng mock.
- Kiểm tra service dựng thông điệp đúng và trả kết quả dependency cung cấp.
- Không mở HTTP gateway, database hoặc application context.

Nhưng **nó không kiểm tra** rằng ứng dụng thực tế tiêm bean tên `emailSender` thay vì `smsSender`. Test đã trực tiếp truyền biến `sender` vào constructor, nên quy tắc chọn bean của Spring không được thực thi.

Điều đó không phải lỗi: **unit test và wiring test bảo vệ hai hợp đồng khác nhau**. Đừng bắt mỗi unit test phải chạy cả Spring context chỉ để tạo một mock.

## 10. `@Mock`, `@InjectMocks` khác với mock bean trong context

| Công cụ | Ai quản lý? | Nên dùng để |
| --- | --- | --- |
| `@Mock` | Mockito (ví dụ qua `MockitoExtension`) | Tạo dependency giả trong unit test thuần |
| `@InjectMocks` | Mockito cố gắng inject mock/spy vào đối tượng đích | Tiện cho một số unit test, nhưng không thay thế dependency injection rõ ràng |
| `@Autowired` | Spring `ApplicationContext` | Lấy bean đang được context quản lý |
| `@MockitoBean` | Spring Test bean-override infrastructure | Thay hoặc tạo bean Mockito trong test context theo chính sách override |
| `@MockBean` | Spring Boot test support ở các dòng phiên bản còn cung cấp annotation này | Cách cũ để thay bean trong Boot test context |

**Hai sự nhầm lẫn thường gặp:**

1. Field `@Mock MessageSender sender` không tự trở thành bean của Spring. Nếu service được Spring tạo bằng `@Autowired` từ context, nó thường không nhận mock thuần Mockito này chỉ vì field cùng tên.
2. `@InjectMocks` dùng quy tắc injection của Mockito, **không phải Spring's bean resolution với `@Qualifier`, `@Primary` và bean names**. Dùng nó trong một unit test có thể chạy đúng nhưng không chứng minh wiring của Spring.

Với service chỉ có một constructor, việc khởi tạo `new OrderNotificationService(sender)` trong test thường minh bạch hơn `@InjectMocks`: người đọc biết chính xác mock nào được đưa vào.

## 11. Context test: thay **đúng bean** bằng `@MockitoBean`

Nếu mục tiêu là xác minh `NotificationWiring` ở mục 5 thật sự chọn email, ta cần một test khởi tạo Spring context. Trong các phiên bản Spring Framework **từ 6.2** có cơ chế `@MockitoBean` ở package `org.springframework.test.context.bean.override.mockito`.

Ví dụ dùng JUnit Jupiter và Spring Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(NotificationWiring.class)
class NotificationWiringTest {
    @MockitoBean(name = "emailSender", enforceOverride = true)
    MessageSender emailSender;

    @Autowired
    OrderNotificationService service;

    @Test
    void springInjectsReplacedEmailBeanIntoService() {
        when(emailSender.send("user@example.test", "Order O-42 paid"))
            .thenReturn("ACCEPTED");

        assertEquals("ACCEPTED",
                     service.notifyPaid("user@example.test", "O-42"));

        verify(emailSender).send("user@example.test", "Order O-42 paid");
    }
}
```

Giả định `NotificationWiring` và các lớp phụ thuộc ở mục 1/5 nằm trên classpath kiểm thử. Không cần khởi động toàn bộ Spring Boot application; `@SpringJUnitConfig` tải cấu hình test được chỉ định.

Ý nghĩa của test:

1. `NotificationWiring` khai báo hai bean cùng kiểu `MessageSender`.
2. `@MockitoBean(name = "emailSender", enforceOverride = true)` yêu cầu **thay bean đã có tên `emailSender`** bằng Mockito mock. Tùy cấu hình phiên bản, `enforceOverride = true` yêu cầu bean đích phải tồn tại thay vì âm thầm tạo mới.
3. Spring tạo `OrderNotificationService` qua `@Bean` method với `@Qualifier("emailSender")`.
4. Service nhận chính mock đã thay thế email bean; lời gọi `notifyPaid(...)` sẽ đi vào mock ấy.
5. `verify(emailSender)...` bảo vệ ranh giới giữa Spring wiring và tương tác mong đợi.

Test này kiểm tra một **hợp đồng lắp ráp**, không phải hoạt động của email gateway thật. Dùng mock để tránh I/O; nếu cần chứng minh SMTP/HTTP thực sự thành công, phải có bài integration/contract test phù hợp ở ranh giới khác.

### Vì sao nên chỉ rõ tên bean?

Khi context có nhiều `MessageSender`, một override chỉ dựa vào kiểu có thể không xác định được đích. Tên `emailSender` làm rõ bean cần thay, tránh trường hợp **test mock nhầm SMS nhưng lại nghĩ mình đang giả lập email**. Đặt `enforceOverride = true` còn giúp phát hiện cấu hình tên bean thay đổi khiến override không còn nhắm đúng đối tượng.

**Lưu ý version:** `@MockitoBean` thuộc **Spring Test** trên các phiên bản hỗ trợ cơ chế bean override, không phải annotation của Mockito Core. Nếu dự án đang dùng Spring Framework/Spring Boot cũ chưa có API này, xem mục tiếp theo và kiểm tra đúng dependency của dự án; không thêm `@MockitoBean` vào classpath chỉ bằng import.

## 12. Dự án Spring Boot cũ: `@MockBean` và chuyển đổi phiên bản

Trong các thế hệ Spring Boot test trước khi có `@MockitoBean`, người ta thường sử dụng:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@MockBean(name = "emailSender")
MessageSender emailSender;
```

`@MockBean` là API Spring Boot để thêm/thay Mockito mock trong context. Trong những dòng Spring Boot mới bắt đầu từ **3.4**, annotation này được đánh dấu **deprecated** nhằm hướng tới `@MockitoBean` của Spring Framework; ở các dòng mới hơn, trạng thái khả dụng phụ thuộc phiên bản mà dự án sử dụng.

Điểm cần bảo vệ khi chuyển đổi **không phải chỉ đổi tên annotation**:

- Kiểm tra package: `org.springframework.test.context.bean.override.mockito.MockitoBean` so với `org.springframework.boot.test.mock.mockito.MockBean`.
- Xác định bean mục tiêu bằng tên/qualifier cho trường hợp nhiều implementation.
- Kiểm tra chính sách **replace-only** hay **replace-or-create**. `@MockitoBean` có thể tạo bean mới theo mặc định trong một số trường hợp, còn `enforceOverride = true` yêu cầu override bean tồn tại.
- Chạy lại những wiring test đặc trưng, vì chỉ mock một bean mới **không chứng minh** bean cũ đã bị thay đúng chỗ.
- Không sử dụng hai annotation để thay **cùng một bean** trong cùng test context, vì có thể gây xung đột cấu hình.

Không có một đoạn annotation dùng chung cho mọi phiên bản Spring. Hãy chọn API phù hợp BOM của dự án và thiết kế test xác minh **bean đích thực sự được tiêm vào SUT**.

## 13. `@MockitoBean` theo tên, theo qualifier và field name

Trong test context có nhiều bean cùng kiểu, nên ưu tiên định danh rõ ràng:

```java
@MockitoBean(name = "smsSender", enforceOverride = true)
MessageSender smsSender;
```

Hoặc khi test dùng một qualifier rõ:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
@Qualifier("emailSender")
MessageSender emailSender;
```

Spring Test có thể dùng qualifier và, khi không có qualifier khác, tên field như một tiêu chí dự phòng để chọn bean cần override. Tuy nhiên **không nên dựa vào việc đổi tên biến field sẽ luôn an toàn**: trong những context có nhiều bean, field name có thể ảnh hưởng bean được chọn; nó còn có thể ảnh hưởng khả năng tái sử dụng cached test context.

**Khuyến nghị cho nhiều implementation:** dùng `name = "..."` hoặc `@Qualifier("...")` nhất quán trong các test, đặc biệt nếu SUT có các đường wiring khác nhau theo môi trường. Như vậy mục tiêu override không phụ thuộc vào tên field ngẫu nhiên.

### Vì sao `enforceOverride = true` quan trọng?

Nếu tên bean thay từ `emailSender` sang `mailSender` mà test vẫn ghi `@MockitoBean(name = "emailSender")` với chính sách cho phép tạo mới, test context có thể **xuất hiện thêm một mock mới** thay vì thay bean thật mong đợi. Khi ấy bài test có thể thất bại vì nhập nhằng hoặc, nguy hiểm hơn, hiểu sai điều gì đang được kiểm tra.

Với chính sách require existing bean:

```java
@MockitoBean(name = "emailSender", enforceOverride = true)
MessageSender emailSender;
```

nếu bean đích không tồn tại hoặc không tương thích, việc tạo test context sẽ báo lỗi sớm thay vì âm thầm tạo một bean khác. Đây là một kiểu **fail fast** rất có ích cho wiring test.

## 14. Chứng minh bean được tiêm đúng: đừng chỉ assert mock được tạo

Test sau quá yếu:

```java
@MockitoBean(name = "emailSender")
MessageSender emailSender;

@Test
void beanExists() {
    assertNotNull(emailSender);
}
```

Nó chỉ biết field test nhận một mock; không biết service được cấu hình dùng bean nào, hoặc method nghiệp vụ gọi mock đó không.

**Cách kiểm tra có ý nghĩa hơn:**

```java
when(emailSender.send("user@example.test", "Order O-42 paid"))
    .thenReturn("ACCEPTED");

assertEquals("ACCEPTED",
             service.notifyPaid("user@example.test", "O-42"));
verify(emailSender).send("user@example.test", "Order O-42 paid");
```

Đoạn này nằm trong `NotificationWiringTest` đã tạo context và autowire service. Nếu Spring chọn nhầm `smsSender`, service sẽ không dùng stub của `emailSender` và test thường sẽ không nhận kết quả `"ACCEPTED"`; `verify` cũng giúp thấy không có lời gọi dự kiến vào mock email.

Với test chỉ cần kiểm tra **quyết định wiring**, không nhất thiết verify mọi method của service hay toàn bộ các bean khác trong context. Chỉ cần một đường nghiệp vụ có khả năng phân biệt đúng/sai implementation.

## 15. Multiple implementation và Mockito trong cùng test: những lỗi hay gặp

| Lỗi | Nguyên nhân hoặc hậu quả | Hướng khắc phục |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` khi tiêm `MessageSender` | Có nhiều bean cùng kiểu, không có quy tắc chọn đủ rõ | `@Qualifier` cụ thể, `@Primary` có ý nghĩa, hoặc chọn trong `@Bean` method |
| `NoSuchBeanDefinitionException` khi có `@Qualifier("email")` | Bean/qualifier mong muốn không có trong context | Kiểm tra bean name, scan/config, các annotation qualifier |
| Context test tạo mock nhưng service vẫn gọi bean thật | Mock sai bean hoặc service tự tạo dependency bằng `new` | Override đúng tên; dùng constructor/factory injection |
| `@Mock` xuất hiện trong test nhưng `@Autowired` SUT không dùng nó | Mockito mock không tự đăng ký vào Spring context | Dùng `@MockitoBean`/`@MockBean` phù hợp, hoặc thuần unit test với `new SUT(mock)` |
| `@InjectMocks` được coi như đang kiểm tra `@Qualifier` | Mockito injection không phải Spring bean resolution | Viết Spring context test nếu qualifier là hợp đồng cần kiểm tra |
| `@Primary` được dùng thay mọi qualifier | Consumer cần SMS nhưng lại nhận email primary | Đặt qualifier tường minh ở điểm injection |
| Dùng `@Qualifier("external")` cho hai bean và vẫn mong chọn một | Qualifier có thể khớp nhiều ứng viên | Dùng định danh chính xác hoặc điều chỉnh policy |
| Test dựa vào tên field `sender` để Spring tự chọn | Đổi tên biến hoặc thay build config làm resolution thay đổi | Khai báo `@Qualifier`/bean name rõ ràng |
| `@MockitoBean` không có trên classpath | Phiên bản Spring Test quá cũ hoặc sai dependency | Chọn API phù hợp version; không tự trộn dependency |
| Mock tạo mới mà không thay bean hiện có | Chế độ replace-or-create làm sai mục đích wiring test | Chỉ tên rõ, dùng `enforceOverride = true` khi cần kiểm tra bean đã tồn tại |
| Verify mọi bean trong `Map<String, Sender>` | Test ràng buộc vào cấu trúc registry và thứ tự không thuộc hợp đồng | Chỉ assert routing nghiệp vụ; tránh verify thừa |
| Field `@Qualifier` với constructor sinh bằng Lombok được kỳ vọng tự lan truyền | Annotation ở field không nhất thiết được copy sang parameter constructor | Kiểm tra mã constructor sinh ra, hoặc viết constructor/`@Bean` injection tường minh |

### Lưu ý với Spring proxies và AOP

Một bean có thể được Spring bọc proxy vì transaction, cache, security hoặc các cơ chế khác. Thay bean bằng mock phục vụ wiring test có thể loại bỏ phần hành vi thật hoặc làm thay đổi cách advice/proxy được áp dụng trong test. Do đó:

- Dùng mock bean để cô lập dependency và kiểm tra service gọi đúng cổng.
- Nếu mục tiêu là chứng minh `@Transactional`, bảo mật, caching hoặc retry hoạt động thật, cần test phù hợp với những thành phần hạ tầng thực thay vì thay toàn bộ chúng bằng mock.
- Nếu cần giữ logic thật của bean và chỉ quan sát/chặn một phần, `@MockitoSpyBean` có thể hữu ích ở các phiên bản Spring hỗ trợ, nhưng method chưa stub có thể chạy thật; với spy, thường ưu tiên dạng `doReturn(...).when(spy)...` để tránh thực thi method lúc setup.

Mock và spy là **công cụ cho các hợp đồng kiểm thử khác nhau**; không nên dùng spy chỉ vì muốn “context thật hơn” mà không hiểu tác dụng phụ.

## 16. Khi test cần chọn implementation theo nghiệp vụ

Không phải mọi tình huống nhiều implementation đều cần một qualifier tĩnh. Nếu người dùng chọn kênh email hay SMS theo request, service cần **điều phối nhiều implementation**:

```java
enum DeliveryChannel { EMAIL, SMS }

final class MultiChannelService {
    private final MessageSender email;
    private final MessageSender sms;

    MultiChannelService(MessageSender email, MessageSender sms) {
        this.email = email;
        this.sms = sms;
    }

    String dispatch(
        DeliveryChannel channel, String recipient, String message
    ) {
        return switch (channel) {
            case EMAIL -> email.send(recipient, message);
            case SMS -> sms.send(recipient, message);
        };
    }
}
```

Spring cấu hình rõ từng dependency:

```java
@Bean
MultiChannelService multiChannelService(
    @Qualifier("emailSender") MessageSender email,
    @Qualifier("smsSender") MessageSender sms
) {
    return new MultiChannelService(email, sms);
}
```

Đặt `@Bean` method này vào `NotificationWiring`, khi context có hai bean email và SMS. `MultiChannelService` không biết tên bean của Spring; nó làm việc với enum nghiệp vụ `DeliveryChannel`. Điều đó giúp refactor tên bean mà không phải sửa dữ liệu API hoặc logic routing.

### Unit test kiểm tra routing, không cần context

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.anyString;

class MultiChannelServiceTest {
    @Test
    void choosingEmailDoesNotSendSms() {
        MessageSender email = mock(MessageSender.class);
        MessageSender sms = mock(MessageSender.class);
        MultiChannelService service = new MultiChannelService(email, sms);

        when(email.send("user@example.test", "Paid"))
            .thenReturn("EMAIL_OK");

        assertEquals(
            "EMAIL_OK",
            service.dispatch(
                DeliveryChannel.EMAIL, "user@example.test", "Paid"
            )
        );

        verify(email).send("user@example.test", "Paid");
        verify(sms, never()).send(anyString(), anyString());
    }
}
```

Test này chứng minh **routing theo enum trong service**. Nó không chứng minh bean name/qualifier Spring được cấu hình đúng; cần context test riêng nếu đó là rủi ro cần bảo vệ.

Với kịch bản cấm mọi tương tác trên SMS khi chọn email, có thể thay dòng `verify(sms, never()).send(...)` bằng `verifyNoInteractions(sms)`. Câu đầu cấm method `send`, câu sau cấm mọi method trên mock SMS. Hãy chọn đúng **phạm vi phủ định** thuộc hợp đồng; không siết chặt chỉ vì có API.

## 17. Chiến lược test bền vững khi Spring có nhiều bean

Một bộ test hiệu quả thường có hai tầng bổ sung cho nhau:

| Tầng test | Mục tiêu | Công cụ chính | Điều không cần lặp lại |
| --- | --- | --- | --- |
| **Unit test thuần Java/Mockito** | Logic của service, dữ liệu gửi qua dependency, nhánh điều kiện, exception | `new Service(mock)`, `@Mock`, stubbing, `verify`/`ArgumentCaptor` | Không cần tạo ApplicationContext |
| **Spring wiring test hẹp** | Bean/qualifier/primary nào thật sự được tiêm; override đúng bean | `@SpringJUnitConfig` hoặc test slice phù hợp, `@MockitoBean` theo tên | Không cần kiểm tra lại mọi phép tính nghiệp vụ |
| **Integration/contract test** | Giao tiếp thật, transaction, HTTP, database, message broker | Hạ tầng thật hoặc môi trường test chuyên dụng | Không dùng mock để tuyên bố đã kiểm chứng hệ thống ngoài |

Lợi ích của cách chia này:

1. **Nhanh và dễ debug:** phần lớn test chỉ tạo Java object + Mockito mock.
2. **Phát hiện lỗi cấu hình:** một số wiring test tập trung sẽ bắt được việc đổi qualifier, bean name, `@Primary`.
3. **Ít phụ thuộc refactor:** không kiểm tra hàng loạt chi tiết nội bộ của Spring hay thứ tự gọi không thuộc yêu cầu.
4. **Không giả lập quá mức:** các tính chất liên quan runtime thật được kiểm tra ở tầng thích hợp.

### Checklist trước khi hoàn tất

1. Có bao nhiêu bean cùng triển khai interface? Chúng được tạo bởi `@Component` hay `@Bean`?
2. Tên bean nào là tường minh, tên nào là mặc định? Tên có đang bị trùng không?
3. Consumer cần **một** implementation hay **tất cả** dưới dạng `List`/`Map`?
4. Nếu cần một, quy tắc chọn là `@Qualifier`, `@Primary` hay cấu hình `@Bean`?
5. Nếu chọn theo nghiệp vụ lúc runtime, có nên tiêm cả hai và dùng enum/registry không?
6. Unit test hiện tại có nhầm việc tự truyền mock với việc Spring lựa chọn bean không?
7. Nếu cần context test, `@MockitoBean` đã nhắm đúng **bean name** chưa? Có cần `enforceOverride = true` không?
8. Dự án có hỗ trợ `@MockitoBean`, hay đang dùng `@MockBean` ở Spring Boot cũ?
9. Test có xác minh một hành vi đủ phân biệt **bean được tiêm đúng hay sai** không?
10. Có thể bỏ những `verify`, matcher hoặc kiểm tra bean name không thuộc hợp đồng không?

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Có hai bean `emailSender` và `smsSender` đều là `MessageSender`. Tại sao constructor `MyService(MessageSender sender)` có thể khiến context không khởi tạo?

**Trả lời:** Vì tiêm theo kiểu có hai ứng viên và không có quy tắc chọn duy nhất rõ ràng. Cần qualifier, primary có ý nghĩa hoặc cấu hình khác để phân biệt.

**Câu 2.** `@Primary` trên `emailSender` có khiến `List<MessageSender>` chỉ chứa email không?

**Trả lời:** Không. `@Primary` chủ yếu hỗ trợ chọn một dependency đơn; collection có thể nhận mọi bean phù hợp.

**Câu 3.** Unit test tạo `new OrderNotificationService(mockSender)` có chứng minh Spring chọn đúng `@Qualifier("emailSender")` không?

**Trả lời:** Không. Test trực tiếp truyền mock qua constructor và không chạy Spring bean resolution. Muốn kiểm tra wiring cần một Spring context test phù hợp.

**Câu 4.** Khi Spring context có hai bean cùng kiểu, vì sao `@MockitoBean(name = "emailSender", enforceOverride = true)` hữu ích?

**Trả lời:** Nó nhắm đúng bean cần thay và yêu cầu bean đó đã tồn tại. Nếu tên bean bị đổi hoặc cấu hình sai, test có xu hướng lỗi sớm thay vì tạo thêm một mock nhầm mục tiêu.

**Câu 5.** `@Mock` và `@MockitoBean` có thể dùng thay nhau hoàn toàn không?

**Trả lời:** Không. `@Mock` tạo một Mockito mock phục vụ unit test, còn `@MockitoBean` được Spring Test sử dụng để override bean trong ApplicationContext.

**Câu 6.** Hai bean cùng được gắn `@Qualifier("external")`. Một tham số `@Qualifier("external") MessageSender sender` đã bảo đảm chọn duy nhất chưa?

**Trả lời:** Chưa. Qualifier lọc được cả hai bean nên vẫn có thể nhập nhằng. Cần thêm cách phân biệt hoặc chọn cụ thể hơn.

**Câu 7.** Một service chọn kênh EMAIL/SMS dựa trên request. Nên lưu chuỗi bean name vào request để tra bean theo tên không?

**Trả lời:** Thường không. Nên dùng mã nghiệp vụ rõ ràng như `DeliveryChannel` và registry/điều phối được lắp ráp bằng DI. Bean name là chi tiết cấu hình, không mặc định là hợp đồng API.

**Câu 8.** Vì sao không nên bật cả ApplicationContext cho mọi unit test Mockito?

**Trả lời:** Vì đa số logic có thể test nhanh bằng constructor injection và mock; context test chỉ cần tập trung vào phần Spring wiring và tích hợp cần được xác minh, giúp giảm thời gian chạy và độ dễ vỡ khi refactor.

**Ghi nhớ:** Với nhiều implementation của cùng một interface, Spring phải chọn bean theo **kiểu và các điều kiện phân biệt**. Dùng `@Qualifier` khi consumer cần một bean cụ thể, `@Primary` cho mặc định thật sự phù hợp, `List`/`Map` khi cần nhiều implementation; đặt bean name rõ ràng khi wiring quan trọng. Mockito `@Mock` kiểm thử hành vi của service **ngoài Spring**, còn `@MockitoBean`/`@MockBean` thuộc **test context** để thay bean đang được Spring quản lý. Hãy kiểm tra đúng tầng, mock đúng bean và verify vừa đủ để unit test Java/Spring vừa chính xác vừa dễ bảo trì.
