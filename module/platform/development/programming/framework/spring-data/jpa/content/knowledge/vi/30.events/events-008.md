# Giới hạn giao nhận sự kiện trong bộ nhớ

Một service cập nhật đơn hàng thành `APPROVED`, commit thành công rồi dùng sự kiện Spring để yêu cầu tạo phiếu giao hàng. Trên máy phát triển, listener luôn chạy. Khi triển khai lại ứng dụng đúng lúc, đơn hàng đã được duyệt nhưng phiếu giao hàng không xuất hiện. Database không mất đơn hàng; phần ý định xử lý tiếp theo chỉ tồn tại trong bộ nhớ tiến trình và không có cơ chế khôi phục.

Spring application events phù hợp để giao tiếp giữa các bean trong ứng dụng. Chúng giúp tách nơi phát sinh một sự kiện khỏi các thành phần quan tâm, nhưng bản thân việc tách listener không tạo hàng đợi bền vững, giao thức xác nhận xử lý hay cơ chế phát lại sau restart.

Bài học đặt giới hạn đó trong ứng dụng Spring Data JPA: quan hệ giữa cập nhật entity, phát sự kiện, commit và tác dụng phụ. Ví dụ dùng Java 17 trở lên, Spring Framework 6.2, Spring Data JPA 3.5 và JPA với transaction manager theo thread. Các cơ chế bổ sung như retry bền vững hoặc outbox phải được thiết kế riêng; không suy chúng từ annotation listener.

## 1. Phải phân biệt phát, xử lý và hoàn thành nghiệp vụ

Có ít nhất bốn mốc độc lập:

| Mốc | Điều đã xảy ra | Điều chưa thể suy ra |
| --- | --- | --- |
| Tạo event object | Có một object biểu diễn sự kiện | Có nơi nào đã nhận hoặc lưu nó |
| Gọi `publishEvent()` | Chuyển sự kiện cho hạ tầng phát của Spring | Đã lưu sự kiện bền vững hoặc tác dụng phụ đã hoàn tất |
| Listener bắt đầu chạy | Một thành phần đã bắt đầu xử lý | Xử lý thành công, commit hoặc có thể tiếp tục sau restart |
| Tác dụng phụ hoàn tất | Một công việc cụ thể đã đạt kết quả | Mọi listener khác cũng thành công hoặc không bao giờ bị lặp |

API `ApplicationEventPublisher` mô tả việc phát như một lần chuyển giao cho multicaster; bản thân hợp đồng không quyết định chắc chắn xử lý đồng bộ, bất đồng bộ hay ngay lập tức. Cần biết cấu hình thực tế của ứng dụng. [Spring Framework: ApplicationEventPublisher](https://docs.spring.io/spring-framework/docs/6.2.5/javadoc-api/org/springframework/context/ApplicationEventPublisher.html)

Với cấu hình mặc định thông thường của application context, listener nhận sự kiện đồng bộ trên luồng phát. Tuy nhiên, `@Async`, một multicaster tùy biến hoặc listener gắn với pha transaction làm thay đổi thời điểm chạy. Không nên viết hợp đồng nghiệp vụ dựa trên tên phương thức `publishEvent()` mà bỏ qua những yếu tố này.

Một cách diễn đạt yêu cầu rõ hơn là: “Sau khi đơn hàng được duyệt, hệ thống phải tạo phiếu giao hàng, kể cả khi một instance dừng giữa chừng”. Yêu cầu đó mạnh hơn nhiều so với “phương thức đã gọi publisher”.

## 2. Trong bộ nhớ nghĩa là giới hạn ở đâu?

### 2.1. Phạm vi tiến trình và application context

Spring application events hướng đến giao tiếp giữa các bean trong cùng application context. Chúng không tự phát qua mạng đến tất cả instance đang chạy. [Spring Framework: khả năng sự kiện của ApplicationContext](https://docs.spring.io/spring/reference/6.2/core/beans/context-introduction.html)

Giả sử ứng dụng có ba instance A, B và C. Request được A xử lý và A gọi publisher. Điều đó không làm listener trên B hoặc C nhận được cùng sự kiện. Một hierarchy context hoặc cơ chế phân phối bổ sung trong một ứng dụng là cấu hình riêng, không biến application events thành hệ thống nhắn tin liên tiến trình.

Nhiều listener trong cùng context cũng không phải một nhóm consumer chia nhau lấy một message. Các listener phù hợp có thể cùng được gọi. Nếu hai listener cùng thực hiện một tác dụng phụ, không có cơ chế mặc định chọn đúng một trong hai để chạy thay mặt cả nhóm.

### 2.2. Không có kho công việc chờ xử lý tự động

Một object trên heap, một callback chờ transaction kết thúc hoặc một task nằm trong queue của executor đều có thể mất khi tiến trình dừng. Chúng không tự được tải lại từ database khi ứng dụng khởi động.

Restart thành công cũng không làm framework đọc các entity đã thay đổi và tái tạo những sự kiện từng được phát. Nếu muốn phục hồi bằng cách quét dữ liệu nghiệp vụ, cần có tiêu chí xác định công việc còn thiếu và một cơ chế xử lý bù được thiết kế rõ ràng.

### 2.3. Không có xác nhận bền vững theo từng listener

Application event thông thường không tạo một bản ghi kiểu “listener giao hàng chưa xử lý event E”. Nó cũng không tự lưu số lần thử, lịch hẹn retry hoặc nguyên nhân thất bại để một instance khác tiếp tục.

Điều này không có nghĩa listener chỉ có thể chạy đúng một lần. Publisher có thể phát lại, request có thể được gửi lại và code retry có thể gọi tác dụng phụ nhiều lần. Điều thiếu là một hợp đồng giao nhận và khôi phục bền vững, không phải một bảo đảm phổ quát về số lần chạy.

## 3. Giao dịch JPA không tự bao trùm mọi tác dụng phụ

### 3.1. Listener đồng bộ thông thường

Một `@EventListener` đồng bộ có thể chạy ngay trong ngữ cảnh transaction của publisher khi đang có transaction. Điều này hữu ích nếu listener thực hiện công việc database cần tham gia cùng đơn vị công việc.

Nhưng tác dụng phụ bên ngoài như gửi HTTP hoặc gửi email thường không được rollback cùng JPA. Trình tự sau vẫn có thể xảy ra:

```text
Đổi entity trong transaction
        |
        v
Phát event -> listener gửi HTTP thành công
        |
        v
Commit database thất bại
        |
        v
Database rollback, hệ thống ngoài đã nhận yêu cầu
```

Chạy đồng bộ giúp caller chờ và có thể nhận một số lỗi, nhưng không làm hai tài nguyên có cùng tính nguyên tử. Đưa tác dụng phụ sang listener chưa đủ để tránh tình huống “đã gửi nhưng dữ liệu chưa commit”.

### 3.2. Listener gắn với transaction

`@TransactionalEventListener` cho phép gắn xử lý với pha transaction, mặc định là `AFTER_COMMIT`. Các pha khác gồm `BEFORE_COMMIT`, `AFTER_ROLLBACK` và `AFTER_COMPLETION`. Nếu không có transaction, mặc định listener không được gọi; `fallbackExecution = true` thay đổi điều kiện này. [Spring Framework: Transaction-bound Events](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/event.html)

| Cách xử lý | Giúp điều gì | Giới hạn còn lại |
| --- | --- | --- |
| `@EventListener` đồng bộ | Phối hợp logic trong luồng gọi | Có thể chạy trước commit; tài nguyên ngoài không tự rollback |
| `BEFORE_COMMIT` | Thực hiện việc trước khi giao dịch hoàn tất | Commit vẫn có thể thất bại sau đó |
| `AFTER_COMMIT` | Chỉ bắt đầu sau commit thành công | Có khoảng commit xong nhưng công việc chưa hoàn tất |
| `AFTER_ROLLBACK` | Phản ứng với giao dịch rollback | Phản ứng vẫn ở trong bộ nhớ và có thể thất bại |
| `@Async` kết hợp listener | Chuyển công việc sang executor | Không tự có lưu bền vững, retry hay transaction của publisher |

Bật fallback không phải cơ chế retry. Nó cho phép xử lý trong trường hợp thiếu transaction, đồng thời thay đổi ý nghĩa “chỉ xử lý sau commit”. Nếu thiết kế đòi hỏi một transaction thật, cần tìm nguyên nhân thiếu transaction thay vì bật fallback để làm test chuyển xanh.

### 3.3. AFTER_COMMIT giải quyết thời điểm, không giải quyết độ bền

```text
T0: Thay đổi đơn hàng
T1: Đăng ký xử lý sự kiện theo transaction
T2: Database commit thành công
T3: Listener AFTER_COMMIT bắt đầu
T4: Hệ thống ngoài hoàn thành tác dụng phụ
```

Nếu tiến trình dừng sau T2 nhưng trước T3, đơn hàng vẫn đã được duyệt mà chưa có tác dụng phụ. Nếu dừng sau khi hệ thống ngoài xử lý nhưng trước khi ứng dụng ghi nhận kết quả, trạng thái hoàn thành có thể trở nên không chắc chắn.

Đổi từ listener trước commit sang `AFTER_COMMIT` loại bỏ một loại sai thời điểm, nhưng để lại bài toán khôi phục sau commit. Hai vấn đề cần được xử lý riêng.

## 4. Ví dụ một luồng duyệt đơn hàng dùng sự kiện trong bộ nhớ

Ví dụ nhằm minh họa ranh giới, chưa phải cơ chế giao nhận đáng tin cậy cho tác vụ bắt buộc. Các public type thuộc package `com.example.order`, mỗi type đặt trong file Java tương ứng.

### 4.1. Entity và event snapshot

```java
package com.example.order;

public enum OrderStatus {
    DRAFT,
    APPROVED
}
```

```java
package com.example.order;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerCode;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private long version;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String customerCode, BigDecimal total) {
        this.customerCode = customerCode;
        this.total = total;
        this.status = OrderStatus.DRAFT;
    }

    public void approve() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Đơn hàng không còn ở trạng thái DRAFT");
        }
        status = OrderStatus.APPROVED;
    }

    public Long getId() { return id; }
    public String getCustomerCode() { return customerCode; }
    public BigDecimal getTotal() { return total; }
    public OrderStatus getStatus() { return status; }
}
```

```java
package com.example.order;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderApproved(
    UUID eventId,
    Long orderId,
    String customerCode,
    BigDecimal total,
    Instant occurredAt
) {
}
```

Event chứa dữ liệu giá trị mô tả thời điểm phát, không giữ nguyên entity managed. Entity có thể bị thay đổi tiếp, bị detach hoặc chứa quan hệ lazy không thể truy cập khi listener chạy muộn hay trên thread khác. Snapshot không tự có độ bền, nhưng làm hợp đồng dữ liệu rõ ràng hơn.

`eventId` dùng để nhận diện một sự kiện cụ thể. `orderId` nhận diện đối tượng nghiệp vụ. Hai khóa không thay thế nhau: một đơn hàng có thể có nhiều sự kiện khác nhau, còn một sự kiện có thể được thử giao nhiều lần.

### 4.2. Service thay đổi entity và phát sự kiện

```java
package com.example.order;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<PurchaseOrder, Long> {
}
```

```java
package com.example.order;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTimeConfiguration {

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }
}
```

```java
package com.example.order;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository repository,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void approve(long orderId) {
        PurchaseOrder order = repository.findById(orderId).orElseThrow();
        order.approve();

        publisher.publishEvent(new OrderApproved(
            UUID.randomUUID(),
            order.getId(),
            order.getCustomerCode(),
            order.getTotal(),
            clock.instant()
        ));
    }
}
```

Caller phải gọi bean service qua proxy để transaction được áp dụng theo cấu hình thông thường. Entity được quản lý và thay đổi trong cùng giao dịch. Không cần thêm `save()` chỉ để dirty checking nhận diện một entity đã managed trong ví dụ này.

Ở thời điểm `publishEvent()`, giao dịch của `approve()` chưa nhất thiết commit. Ngay cả `flush()` trước khi phát cũng không biến thay đổi thành một commit đã hoàn tất: flush gửi SQL đồng bộ trạng thái, transaction vẫn có thể rollback.

### 4.3. Listener sau commit và adapter thực hành

```java
package com.example.order;

public interface DispatchGateway {
    void requestDispatch(OrderApproved event);
}
```

```java
package com.example.order;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class DispatchListener {

    private final DispatchGateway gateway;

    public DispatchListener(DispatchGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onApproved(OrderApproved event) {
        gateway.requestDispatch(event);
    }
}
```

Để chạy thử mà chưa nối hệ thống giao hàng, có thể dùng adapter sau. Nó chỉ ghi nhận lời gọi trong bộ nhớ, không tạo phiếu giao hàng thật và không có cơ chế khôi phục:

```java
package com.example.order;

import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.springframework.stereotype.Component;

@Component
public class RecordingDispatchGateway implements DispatchGateway {

    private final ConcurrentLinkedQueue<OrderApproved> received =
        new ConcurrentLinkedQueue<>();

    @Override
    public void requestDispatch(OrderApproved event) {
        received.add(event);
    }

    public List<OrderApproved> receivedEvents() {
        return List.copyOf(received);
    }
}
```

Sau khi một lời gọi service đã commit, có thể kiểm tra adapter nhận event với đúng `orderId`. Nếu thay adapter bằng HTTP client thật, cùng listener sẽ có những rủi ro như timeout, kết quả không chắc chắn và tác dụng phụ không thể rollback bằng JPA.

Ví dụ có chủ đích chưa ghi một bản ghi công việc chờ xử lý. Nếu tiến trình dừng sau commit nhưng trước khi gọi gateway, không có dữ liệu nào trong ví dụ để restart rồi giao lại event đó.

## 5. Lỗi được quan sát khác nhau theo kiểu listener

### 5.1. Listener đồng bộ thông thường

Trong cấu hình đồng bộ không có cơ chế bắt lỗi tùy biến, exception từ một listener thông thường có thể thoát về đường phát và làm việc gọi các listener sau đó bị gián đoạn. Nếu runtime exception tiếp tục thoát khỏi phương thức transactional, quy tắc rollback mặc định có thể áp dụng.

Nếu ứng dụng catch exception hoặc cấu hình error handler khác, hành vi thay đổi. Không coi câu “publisher trả về bình thường” là bằng chứng độc lập rằng mọi listener đã đạt mục tiêu nghiệp vụ trong mọi cấu hình.

Một listener trước đó có thể đã gửi yêu cầu ra hệ thống ngoài trước khi listener sau ném lỗi. Rollback JPA không hoàn tác được yêu cầu đã gửi. Thứ tự listener không tạo transaction phân tán cho các tác dụng phụ.

### 5.2. Listener AFTER_COMMIT

Khi listener chạy ở pha này, commit nghiệp vụ đã hoàn tất. Lỗi gửi phiếu giao hàng không làm đơn hàng tự quay lại `DRAFT`.

Cũng không nên kỳ vọng mọi lỗi sau commit đều được trả cho caller như lỗi từ một `@EventListener` đồng bộ thông thường. Spring mô tả pha `AFTER_COMMIT` của transactional event listener như một phần của chuỗi `AFTER_COMPLETION`; exception trong callback hoàn tất được xử lý theo cơ chế tương ứng, thường được ghi log thay vì truyền lại theo cách của callback trước commit. [Spring Framework: TransactionPhase](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/transaction/event/TransactionPhase.html), [TransactionSynchronization](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html)

Hợp đồng API đối với client phải dựa trên trạng thái bền vững mà hệ thống kiểm soát. “Đơn hàng đã duyệt” và “phiếu giao hàng đã tạo” nên là hai kết quả được phân biệt nếu chúng không nằm trong cùng một đơn vị công việc nguyên tử.

### 5.3. Ghi database từ listener sau commit

Ở pha sau commit, tài nguyên transaction cũ có thể vẫn còn truy cập được, nhưng thay đổi mới không tự có một lần commit tiếp theo. Spring cảnh báo rõ về trường hợp này trong hợp đồng `@TransactionalEventListener`. [Spring Framework: TransactionalEventListener](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)

Nếu listener cần ghi một trạng thái database riêng, hãy gọi một bean khác với transaction mới phù hợp, chẳng hạn phương thức public có `@Transactional(propagation = REQUIRES_NEW)`. Điều đó giúp thao tác ghi có ranh giới commit riêng.

Tuy nhiên, mở transaction mới chỉ khi listener bắt đầu vẫn để lại khoảng sau commit ban đầu nhưng trước khi transaction mới được tạo. Đây không phải cách làm cho sự kiện trong bộ nhớ trở nên bền vững. Nếu bản ghi công việc phải tồn tại cùng đơn hàng, cần ghi nó trong giao dịch ban đầu.

## 6. @Async thay đổi luồng chạy, không tạo hàng đợi bền vững

Có thể thay listener đồng bộ ở ví dụ bằng listener có `@Async` nếu ứng dụng bật async và cấu hình executor. Không đăng ký đồng thời hai phiên bản cho cùng tác dụng phụ nếu không chủ đích thực hiện hai lần.

Ví dụ phần phương thức xử lý của phiên bản bất đồng bộ:

```java
@Async("dispatchExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onApproved(OrderApproved event) {
    gateway.requestDispatch(event);
}
```

`@Async` thuộc `org.springframework.scheduling.annotation.Async`; hạ tầng cần `@EnableAsync` và executor mang tên tương ứng. Các cấu hình đó là điều kiện thực thi, không phải cơ chế lưu task xuống database.

Khi xử lý trên thread khác, transaction theo thread của publisher không tự được truyền sang. Nếu cần truy cập database, listener phải có ranh giới phù hợp của chính nó. Thread-local khác như context danh tính hoặc logging cũng cần chính sách truyền rõ ràng; không dựa vào việc chúng tình cờ còn trên một thread pool.

Exception trong listener bất đồng bộ không được truyền ngược cho caller như một lời gọi đồng bộ. Cần cấu hình quan sát lỗi tương ứng, nhưng ghi log lỗi cũng chưa tạo retry bền vững. [Spring Framework: asynchronous event listeners](https://docs.spring.io/spring/reference/6.2/core/beans/context-introduction.html)

Ngoài ra, từ Spring Framework 6.1, transaction-synchronized listener không bị multicaster tùy ý chuyển toàn bộ khâu đồng bộ transaction sang executor; đích xử lý của listener vẫn có thể dùng cơ chế async riêng. Vì vậy, không suy rằng chỉ thêm executor cho multicaster là mọi transactional listener đều được xử lý bất đồng bộ theo cùng cách. [Spring Framework: TransactionalApplicationListener](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/transaction/event/TransactionalApplicationListener.html)

### 6.1. Các giới hạn của executor vẫn còn nguyên

- Task đã nhận vào queue trong heap có thể mất khi tiến trình dừng đột ngột.
- Queue đầy có thể gây từ chối task theo chính sách executor; không được mặc định coi task đã được lưu để thử lại.
- Listener chậm có thể làm queue tăng và tiêu thụ bộ nhớ nếu không giới hạn phù hợp.
- Nhiều worker có thể hoàn thành sự kiện theo thứ tự khác thứ tự phát.
- Graceful shutdown có thể cho task thêm thời gian, nhưng không bao phủ mọi crash hoặc lần dừng cưỡng bức.

`@Async` phù hợp để tách thời gian xử lý khỏi luồng gọi khi các giới hạn đó chấp nhận được hoặc đã có cơ chế khôi phục bổ sung. Nó không phải một sự thay thế tự động cho hàng đợi có lưu trữ.

## 7. Domain events của Spring Data vẫn có cùng giới hạn giao nhận

`@DomainEvents` cho phép aggregate cung cấp sự kiện để Spring Data phát khi gọi các phương thức repository hỗ trợ. `@AfterDomainEventPublication` cho phép thực hiện việc như dọn danh sách sự kiện sau khi phát. Các sự kiện này được phát qua hạ tầng application events; annotation không tạo kho message bền vững. [Spring Data JPA: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/core-domain-events.html)

Cần phân biệt “đã phát khỏi aggregate” với “mọi bên nhận đã xử lý bền vững”. Một listener gắn với transaction có thể mới chỉ đăng ký chờ commit; một listener async có thể mới chỉ được xếp lịch. Việc dọn danh sách trong aggregate không phải acknowledgment của hệ thống giao hàng.

Đường kích hoạt cũng quan trọng. Việc dirty checking tự cập nhật một entity managed không đồng nghĩa mọi cơ chế phát domain events của repository đã được gọi. Ngược lại, gọi lại repository có thể làm phát thêm sự kiện nếu danh sách hoặc code nghiệp vụ tạo lại chúng. Không dùng annotation này để suy ra bảo đảm giao một lần duy nhất.

Dù phát thủ công từ service hay dùng domain events từ aggregate, vẫn cần trả lời cùng một câu hỏi: nếu tiến trình dừng ngay sau commit, thông tin nào còn tồn tại để công việc được tiếp tục?

## 8. Các khoảng lỗi cần vẽ ra trước khi chọn cơ chế

| Thời điểm lỗi | Trạng thái có thể còn lại | Có tự khôi phục bằng event trong bộ nhớ không? |
| --- | --- | --- |
| Trước commit | Transaction có thể rollback | Không cần phát tác dụng phụ cho một thay đổi chưa commit |
| Sau commit, trước listener | Đơn hàng đã duyệt, chưa tạo phiếu giao hàng | Không có bản ghi chờ thì không tự biết phải giao lại |
| Sau khi enqueue async, trước worker | Đơn hàng đã duyệt, task còn trên heap | Restart không tự khôi phục queue này |
| Hệ thống ngoài đã xử lý, response bị mất | Tác dụng phụ có thể đã xảy ra, caller chưa biết | Không thể suy từ timeout rằng chưa xử lý |
| Một listener thành công, listener khác lỗi | Một phần công việc đã hoàn tất | Không có transaction chung tự hoàn tác mọi bên |
| Request hoặc job được chạy lại | Có thể tạo thêm lần xử lý | Không có dedup mặc định theo nghiệp vụ |

Bảng này cũng chỉ ra vì sao “thử lại khi lỗi” chưa phải thiết kế đầy đủ. Retry phải biết công việc nào cần thử, giữ được thông tin đó sau restart và xử lý được trường hợp lần trước đã tạo tác dụng phụ nhưng chưa nhận xác nhận.

Không nên gắn nhãn một cơ chế đơn giản là “đúng một lần” chỉ vì một test gọi publisher một lần và mock nhận đúng một lần. Phép thử đó chưa bao phủ crash, timeout, retry request hoặc các đường phát trùng.

## 9. Khi công việc bắt buộc phải được phục hồi

### 9.1. Lưu ý định trong cùng transaction với dữ liệu nghiệp vụ

Nếu tạo phiếu giao hàng là bắt buộc, một hướng thiết kế là ghi ý định xử lý vào database cùng giao dịch duyệt đơn. Bản ghi có thể là một công việc chờ xử lý hoặc một sự kiện outbox, tùy hợp đồng của hệ thống.

```text
Transaction duyệt đơn
    |
    +-- UPDATE purchase_order -> APPROVED
    |
    +-- INSERT công việc chờ / outbox event
    |
    v
Commit cả hai hoặc rollback cả hai
    |
    v
Worker/relay đọc công việc đã commit
    |
    v
Gửi sang hệ thống ngoài
    |
    v
Ghi nhận kết quả, thử lại khi phù hợp
```

Đặc điểm cần có là worker có thể tìm lại công việc sau restart. Một listener trong bộ nhớ có thể dùng làm tín hiệu đánh thức worker cho nhanh, nhưng phải còn cơ chế đọc lại dữ liệu chờ khi tín hiệu đó mất.

Không ghi bản ghi chờ chỉ trong listener `AFTER_COMMIT` rồi coi nó đã nguyên tử với đơn hàng. Khoảng từ commit đơn hàng đến lúc listener ghi bản ghi vẫn tồn tại. Muốn hai phần cùng tồn tại, chúng phải được ghi trong cùng transaction ban đầu hoặc có cơ chế phối hợp tương đương được chứng minh.

### 9.2. Broker bền vững chưa tự giải quyết hai lần ghi độc lập

Gửi message đến broker và commit JPA là hai thao tác trên hai tài nguyên. Nếu gửi trước commit, message có thể ra ngoài dù database rollback. Nếu gửi sau commit, tiến trình có thể dừng trước khi gửi.

Một broker có lưu trữ giúp phía giao nhận message, nhưng không tự nối nguyên tử lần ghi đơn hàng với lần phát message. Cần thiết kế sự phối hợp này, chẳng hạn lưu outbox trong database rồi chuyển tiếp, thay vì chỉ thay lời gọi listener bằng lời gọi broker.

### 9.3. Có lưu bền vững vẫn phải xử lý lặp

Relay có thể gửi thành công rồi dừng trước khi đánh dấu đã gửi. Khi phục hồi, nó có thể gửi lại. Vì vậy, bên nhận cần một chính sách idempotency phù hợp với tác dụng phụ.

Một số thành phần của chính sách đó có thể gồm:

- ID của sự kiện được giữ nguyên giữa các lần thử giao cùng sự kiện.
- Khóa phân biệt từng consumer nếu một sự kiện có nhiều bên xử lý độc lập.
- Ràng buộc duy nhất hoặc trạng thái xử lý được lưu bền vững.
- Thay đổi nghiệp vụ và dấu đã xử lý được commit nguyên tử khi cùng ở một database.
- Idempotency key của hệ thống ngoài nếu thao tác diễn ra qua HTTP hoặc tài nguyên khác.

Một `Set<UUID>` trong bộ nhớ chỉ ngăn lặp trong vòng đời của tập đó và còn cần xử lý đồng thời phù hợp. Nó không thay cho dấu xử lý bền vững khi yêu cầu phải tồn tại sau restart.

`eventId` trong ví dụ được tạo khi thao tác duyệt phát sinh. Khi retry giao cùng sự kiện, phải giữ ID đó. Nếu mỗi lần retry tạo UUID mới, bên nhận không thể dedup theo event ID cũ. Nếu client retry toàn bộ lệnh nghiệp vụ, còn cần xác định tính lặp của chính lệnh đó bằng khóa hoặc trạng thái phù hợp.

### 9.4. Không dùng thứ tự listener làm workflow bền vững

`@Order` có thể giúp mô tả thứ tự xử lý listener trong phạm vi được hỗ trợ. Nó không tạo log tiến trình cho một chuỗi công việc, không giữ thứ tự giữa các instance và không bảo đảm thứ tự hoàn thành khi nhiều task chạy song song.

Nếu bước B chỉ được phép bắt đầu sau khi bước A đã được xác nhận bền vững, nên biểu đạt trạng thái và điều kiện chuyển bước rõ ràng. Chuỗi nhiều listener phụ thuộc nhau nhưng chỉ nối bằng thứ tự trong bộ nhớ sẽ khó khôi phục khi lỗi giữa chừng.

## 10. Chọn mức bảo đảm theo yêu cầu cụ thể

| Nhu cầu | Cách tiếp cận có thể phù hợp | Điều phải chấp nhận hoặc bổ sung |
| --- | --- | --- |
| Thông báo nội bộ có thể tính lại, ví dụ làm mới cache cục bộ | Application events | Có thể mất thông báo; phải có nguồn dữ liệu chuẩn để tính lại |
| Logic database phải cùng thành công với use case | Gọi trực tiếp hoặc listener đồng bộ trong cùng transaction phù hợp | Không bao trùm tài nguyên ngoài; cần quản lý thứ tự và lỗi |
| Tác vụ phụ có thể bỏ qua khi crash | Listener sau commit, có thể async | Nêu rõ giới hạn và quan sát lỗi |
| Công việc phải tiếp tục sau restart | Bản ghi công việc hoặc sự kiện lưu bền vững | Worker, trạng thái xử lý, retry và idempotency |
| Phân phối sang nhiều tiến trình hoặc dịch vụ | Hạ tầng giao nhận liên tiến trình phù hợp | Phối hợp với transaction JPA, schema và hợp đồng bên nhận |

Khả năng phục hồi bằng cách tính lại cũng cần được kiểm chứng. “Có thể quét đơn APPROVED chưa có phiếu” chỉ hữu ích nếu có cách xác định đáng tin cậy phiếu đã được tạo hay chưa, không bỏ sót trạng thái trung gian và không tạo trùng khi hệ thống ngoài phản hồi chậm.

Không phải mọi thông báo đều cần outbox. Tuy nhiên, khi một bước bắt buộc cho nghiệp vụ, việc thiếu cơ chế khôi phục phải là một quyết định được nhìn thấy rõ, không phải hệ quả vô tình của việc dùng annotation tiện lợi.

## 11. Thực hành kiểm thử thời điểm và giới hạn giao nhận

### 11.1. Kiểm tra commit và rollback bằng transaction thật

Kiểm thử `AFTER_COMMIT` phải thật sự đi qua commit. Một test có `@Transactional` rồi tự động rollback cuối test có thể khiến listener không chạy, dù service hoạt động đúng khi được request bình thường gọi.

Ví dụ dưới đây dùng `TransactionTemplate` để điều khiển ranh giới rõ ràng. Nó sử dụng adapter ghi nhận trong bộ nhớ của ví dụ, không thêm `@Async`. Class test không gắn `@Transactional` ở lớp hoặc phương thức.

```java
package com.example.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class OrderEventBoundaryTest {

    @Autowired OrderRepository repository;
    @Autowired OrderService service;
    @Autowired RecordingDispatchGateway gateway;
    @Autowired PlatformTransactionManager transactionManager;

    private TransactionTemplate tx() {
        return new TransactionTemplate(transactionManager);
    }

    private Long createDraft() {
        return tx().execute(status -> repository.saveAndFlush(
            new PurchaseOrder("customer-17", new BigDecimal("150.00"))
        ).getId());
    }

    private List<OrderApproved> eventsFor(Long orderId) {
        return gateway.receivedEvents().stream()
            .filter(event -> event.orderId().equals(orderId))
            .toList();
    }

    @Test
    void dispatchRunsAfterCommit() {
        Long orderId = createDraft();

        tx().executeWithoutResult(status -> {
            service.approve(orderId);
            assertThat(eventsFor(orderId)).isEmpty();
        });

        assertThat(eventsFor(orderId)).hasSize(1);
        OrderStatus savedStatus = tx().execute(status ->
            repository.findById(orderId).orElseThrow().getStatus());
        assertThat(savedStatus).isEqualTo(OrderStatus.APPROVED);
    }

    @Test
    void rollbackDoesNotDispatch() {
        Long orderId = createDraft();

        tx().executeWithoutResult(status -> {
            service.approve(orderId);
            status.setRollbackOnly();
        });

        assertThat(eventsFor(orderId)).isEmpty();
        OrderStatus savedStatus = tx().execute(status ->
            repository.findById(orderId).orElseThrow().getStatus());
        assertThat(savedStatus).isEqualTo(OrderStatus.DRAFT);
    }
}
```

Ví dụ cần ứng dụng Spring Boot thực hành đã cấu hình JPA datasource và các bean ở trên. Fixture phải được quản lý, dọn dẹp hoặc chạy trên database kiểm thử được tái tạo theo quy trình của dự án. Việc lọc theo `orderId` giúp các sự kiện từ ca khác không làm sai assertion.

Hai ca này chứng minh thời điểm xử lý và kết quả rollback trong cấu hình đồng bộ của ví dụ. Chúng không chứng minh sự kiện được lưu bền vững hoặc không thể mất khi crash.

### 11.2. Bổ sung các tình huống lỗi có mục đích

| Tình huống | Điều cần xác minh |
| --- | --- |
| Phát ngoài transaction, fallback tắt | Transactional listener không xử lý |
| Gateway ném lỗi sau commit | Đơn hàng vẫn đã commit; lỗi được quan sát ở đúng kênh của cấu hình |
| Một listener thường ném lỗi khi phát đồng bộ | Hành vi propagation, rollback và listener khác theo cấu hình thực tế |
| Async executor từ chối task | Không coi task là đã được lưu để xử lý lại |
| Gateway timeout sau khi đã thực hiện tác dụng phụ | Retry không tạo tác dụng phụ trùng theo hợp đồng idempotency |
| Restart khi còn công việc | Thiết kế có lưu bền vững tìm lại công việc; thiết kế chỉ trong bộ nhớ không có nguồn tự phát lại |
| Hai lần giao cùng event ID | Consumer đạt cùng kết quả nghiệp vụ theo chính sách xử lý lặp |

Để kiểm tra async, dùng cơ chế chờ có điều kiện và timeout rõ ràng như latch hoặc công cụ chờ assertion phù hợp. Không kiểm tra ngay sau `publishEvent()` rồi suy rằng listener không chạy, và không dùng một khoảng sleep tùy ý làm bằng chứng đáng tin cậy.

Crash cần một bài thử tích hợp hoặc diễn tập có kiểm soát. Ném exception trong listener không tương đương tiến trình bị dừng sau commit. Nếu kiểm tra phục hồi, phải chứng minh một tiến trình mới có thể tìm lại dữ liệu chờ và xử lý theo hợp đồng, không chỉ khởi động lại thành công.

### 11.3. Kiểm thử dữ liệu, không chỉ lời gọi mock

Một mock nhận event chứng minh có một lời gọi tương ứng trong ca thử. Nó chưa chứng minh database commit, hệ thống ngoài hoàn thành hay dấu xử lý được lưu. Với tác vụ bắt buộc, assertion cần bao phủ trạng thái nghiệp vụ và trạng thái công việc ở đúng ranh giới transaction.

Nếu dùng outbox, kiểm tra rollback không để lại event outbox cho một thay đổi bị hủy và commit giữ cả dữ liệu nghiệp vụ lẫn ý định xử lý. Nếu dùng consumer idempotent, kiểm tra bản ghi dedup và kết quả nghiệp vụ không thể lệch nhau sau một lỗi giữa chừng.

## 12. Quan sát vận hành và câu hỏi tự kiểm tra

Nên phân biệt các chỉ số hoặc log về lúc phát, lúc bắt đầu xử lý, lúc thành công và lúc thất bại. Gắn `eventId`, khóa aggregate và tên bên xử lý để lần theo một trường hợp cụ thể. Không đặt cùng một nhãn “đã gửi” cho cả việc tạo event object lẫn hệ thống ngoài xác nhận hoàn tất.

Log và counter giúp chẩn đoán, nhưng không tự trở thành danh sách công việc có thể replay. Nếu yêu cầu là xử lý lại, cần một nguồn dữ liệu bền vững mà worker hiểu và có thể truy vấn. Với hàng đợi trong bộ nhớ, quan sát độ dài queue và lỗi từ chối task giúp thấy áp lực, không loại bỏ giới hạn khi restart.

Hãy trả lời các câu hỏi sau để kiểm tra thiết kế:

1. `publishEvent()` trả về có chứng minh phiếu giao hàng đã được tạo không? Cấu hình nào ảnh hưởng câu trả lời?
2. Vì sao listener trước commit có thể tạo tác dụng phụ dù JPA rollback sau đó?
3. Khoảng lỗi nào vẫn còn khi chuyển sang `AFTER_COMMIT`?
4. Tại sao `@Async` không làm task sống lại sau restart?
5. Một instance phát application event có tự làm các instance khác nhận không?
6. Vì sao dọn danh sách `@DomainEvents` không phải xác nhận giao hàng từ mọi consumer?
7. Ghi outbox trong listener sau commit khác ghi trong transaction ban đầu ở điểm nào?
8. Tại sao một relay bền vững vẫn có thể giao cùng sự kiện nhiều lần?
9. Event ID cần giữ ổn định trong phạm vi nào, và command ID giải quyết vấn đề gì khác?
10. Test có transaction tự rollback cần thay đổi gì để kiểm tra listener sau commit?

Một thiết kế rõ ràng phải chỉ ra công việc nào có thể mất, công việc nào phải phục hồi, dữ liệu nào còn tồn tại sau crash và cách xử lý khi giao lặp. Sự kiện trong bộ nhớ là một cơ chế tách các thành phần trong ứng dụng; các bảo đảm giao nhận mạnh hơn cần được xây dựng và kiểm chứng riêng.
