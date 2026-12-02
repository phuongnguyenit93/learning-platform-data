# Đọc khóa, keyspace, kiểu dữ liệu và dữ liệu kèm sự kiện

Trong Spring Data KeyValue, một entity thường được định danh bằng keyspace và key (ID). Khi một thao tác lưu trữ phát ra sự kiện, phần metadata đi kèm giúp listener biết sự kiện liên quan đến nhóm dữ liệu nào, khóa nào, kiểu entity nào và payload nào.

Đọc đúng các thông tin này rất hữu ích khi xây dựng audit log, đồng bộ dữ liệu, cache invalidation, giám sát hoặc tích hợp với các thành phần khác. Tuy nhiên, cần tách bạch **metadata định danh** với **payload entity**, đồng thời xác định rõ event đến từ Spring Data infrastructure, adapter hay do ứng dụng tự phát.

Một sự kiện có thể mang các thông tin:

- **Keyspace:** nhóm logic chứa bản ghi, ví dụ customers.
- **Key / ID:** định danh bản ghi trong keyspace, ví dụ cus-001.
- **Type:** kiểu entity liên quan, ví dụ Customer.
- **Value / payload:** dữ liệu entity hoặc dữ liệu mô tả thao tác.
- **Source / operation:** thành phần phát sự kiện hoặc loại thao tác, nếu event contract có cung cấp.

Không phải mọi adapter đều phát cùng một loại event hoặc cung cấp cùng payload. Hãy kiểm tra hợp đồng event của adapter và phiên bản Spring Data KeyValue đang dùng trước khi phụ thuộc vào một accessor cụ thể.

## 1. Phân biệt key, keyspace, type và value

Giả sử ứng dụng lưu một khách hàng:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;
}
```

Với một entity có ID cus-001, metadata logic có thể được hiểu như sau:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Keyspace | customers | Nhóm logic của entity Customer |
| Key / ID | cus-001 | Định danh bản ghi trong keyspace |
| Type | Customer.class | Kiểu Java của entity |
| Value | Customer instance | Dữ liệu entity được lưu hoặc liên quan đến thao tác |

Cặp keyspace và key tạo ra định danh logic:

```text
("customers", "cus-001")
```

Một entity Order có thể có cùng key cus-001 nhưng nằm trong keyspace orders. Vì vậy, chỉ ghi key mà bỏ qua keyspace có thể làm log hoặc hệ thống downstream không phân biệt được hai bản ghi.

Type và value cũng khác nhau. Type cho biết lớp dữ liệu; value là instance chứa giá trị thực tế. Payload có thể là entity, một projection, một cấu trúc dữ liệu hoặc thậm chí không có giá trị nếu event chỉ mô tả việc xóa.

## 2. Sự kiện trong Spring và Spring Data KeyValue

Spring ApplicationEvent là cơ chế truyền thông điệp trong phạm vi ApplicationContext. Thành phần phát event sử dụng ApplicationEventPublisher; listener có thể nhận event bằng @EventListener hoặc implement ApplicationListener.

Trong Spring Data, các module và adapter có thể phát event riêng để thông báo thao tác lưu trữ. Một event thuộc hạ tầng KeyValue có thể mang metadata keyspace, key/ID và dữ liệu liên quan. Nhưng không nên suy luận rằng mọi lệnh save, insert, update, delete hoặc mọi adapter đều phát một chuỗi event giống nhau.

Cần phân biệt ba nguồn event:

1. **Store/infrastructure event:** do module hoặc adapter phát ra theo hợp đồng của nó.
2. **Domain event:** do aggregate hoặc mô hình miền nghiệp vụ công bố, thường thông qua cơ chế repository domain events của Spring Data.
3. **Application event do ứng dụng tự phát:** do service phát khi một hành động nghiệp vụ hoàn tất hoặc đạt một mốc cụ thể.

Luồng tổng quát:

```mermaid
flowchart TD
    A["Service / Repository"]
    B["KeyValueTemplate"]
    C["KeyValueAdapter"]
    D["Backend lưu trữ"]
    E["Event publisher"]
    F["ApplicationEvent"]
    G["@EventListener"]
    H["Audit / cache / integration"]

    A --> B --> C --> D
    B -. "nếu infrastructure phát event" .-> E
    C -. "nếu adapter phát event" .-> E
    A -. "domain/application event" .-> E
    E --> F --> G --> H
```

Sơ đồ cho thấy event có thể được phát ở nhiều tầng. Điểm phát và thời điểm phát phụ thuộc implementation. Không nên giả định event luôn được phát sau khi dữ liệu đã commit bền vững, đặc biệt khi adapter chỉ lưu trong bộ nhớ hoặc không có transaction.

## 3. Đọc metadata từ KeyValueEvent

Khi phiên bản Spring Data KeyValue hoặc adapter sử dụng cung cấp `KeyValueEvent`, hãy xem event đó là hợp đồng dữ liệu cụ thể của module. Những thông tin cần kiểm tra là keyspace, key/ID, type và value.

Một listener có thể được viết theo dạng:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class KeyValueEventLogger {

    @EventListener
    public void onKeyValueEvent(KeyValueEvent event) {

        String keyspace = event.getKeyspace();
        Object key = event.getKey();
        Object value = event.getValue();

        Class<?> valueType =
                value == null ? null : value.getClass();

        System.out.println("Keyspace: " + keyspace);
        System.out.println("Key: " + key);
        System.out.println("Type: "
                + (valueType == null ? "unknown" : valueType.getName()));
        System.out.println("Value: " + value);
    }
}
```

Tên accessor cụ thể cần đối chiếu với Javadoc của release train đang dùng. Một số API có thể gọi định danh là ID thay vì key; khi đó hãy dùng accessor tương ứng mà event class cung cấp. Nếu event có type metadata riêng, ưu tiên metadata đó thay vì luôn suy ra type từ payload, vì payload có thể null hoặc không phải entity gốc.

Đừng ép cast payload sang Customer trước khi kiểm tra type. Một event có thể liên quan đến nhiều entity hoặc một thao tác xóa không mang entity đầy đủ.

Ví dụ kiểm tra type an toàn:

```java
Object value = event.getValue();

if (value instanceof Customer customer) {
    System.out.println(customer.getEmail());
}
```

Nếu payload là null hoặc kiểu khác Customer, listener vẫn có thể xử lý metadata mà không ném ClassCastException.

## 4. Phân tích payload và kiểu dữ liệu

Payload không phải lúc nào cũng là entity đầy đủ. Tùy loại event và thời điểm phát, value có thể là:

- Entity trước khi lưu.
- Entity sau khi chuyển đổi hoặc cập nhật.
- Giá trị được đọc từ backend.
- ID hoặc dữ liệu tối thiểu phục vụ event.
- Null đối với một số thao tác hoặc event không mang payload.

Vì vậy, listener nên kiểm tra payload trước khi đọc thuộc tính:

```java
if (value == null) {
    // Chỉ xử lý metadata: keyspace, key và loại thao tác.
    return;
}

if (value instanceof Customer customer) {
    auditCustomer(customer.getId(), customer.getEmail());
}
```

Nếu event có trường type rõ ràng, hãy dùng trường đó để xác định kiểu entity ngay cả khi payload không có. Nếu không có type metadata, `value.getClass()` chỉ cho biết kiểu runtime của object đang được đính kèm, không nhất thiết là kiểu persistent entity gốc nếu payload đã được chuyển thành DTO hoặc wrapper.

Không nên serialize payload tùy tiện để ghi log. Entity có thể chứa email, số điện thoại, token hoặc thông tin riêng tư. Hãy chọn một tập field cho phép ghi nhận và che dữ liệu nhạy cảm.

## 5. Đăng ký listener bằng @EventListener

`@EventListener` là cách ngắn gọn để lắng nghe event trong Spring ApplicationContext:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerLifecycleListener {

    @EventListener
    public void onCustomerEvent(CustomerChangedEvent event) {
        System.out.println(
                event.keyspace() + "/" + event.key()
        );
    }
}
```

Spring phát hiện bean listener khi component scanning hoạt động. Khi event có kiểu phù hợp được publish trong ApplicationContext, method listener được gọi.

Một listener có thể nhận event cụ thể thay vì nhận mọi ApplicationEvent. Cách này giảm nhánh kiểm tra kiểu và giúp hợp đồng của listener rõ ràng hơn.

Nếu cần xử lý nhiều event khác nhau, có thể khai báo nhiều method listener hoặc dùng một method nhận interface/base type chung mà các event triển khai. Hãy tránh một listener tổng quát quá lớn phải tự phân tích hàng loạt kiểu không liên quan.

## 6. Tự định nghĩa event mang đủ metadata

Nếu adapter hiện tại không phát event có metadata mà ứng dụng cần, hãy định nghĩa application event rõ ràng ở tầng service. Ví dụ dùng Java record:

```java
public record CustomerChangedEvent(
        String keyspace,
        Object key,
        Class<?> valueType,
        Customer value,
        ChangeKind changeKind
) {
}
```

Enum mô tả loại thay đổi:

```java
public enum ChangeKind {
    CREATED,
    UPDATED,
    DELETED
}
```

Service publish event sau khi thao tác lưu thành công theo hợp đồng của adapter:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;
    private final ApplicationEventPublisher publisher;

    public CustomerService(
            CustomerRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    public Customer save(Customer customer) {
        Customer saved = repository.save(customer);

        publisher.publishEvent(
                new CustomerChangedEvent(
                        "customers",
                        saved.getId(),
                        saved.getClass(),
                        saved,
                        ChangeKind.UPDATED
                )
        );

        return saved;
    }
}
```

Ví dụ trên minh họa application event do service phát. Trong ứng dụng thực tế, cần xác định CREATED hay UPDATED dựa trên quy tắc nghiệp vụ hoặc trạng thái trước khi lưu; đoạn code dùng UPDATED như một giá trị minh họa đơn giản.

Với thao tác xóa, payload entity có thể không còn sẵn sau khi xóa. Nếu listener cần dữ liệu trước khi xóa, service nên đọc entity trước, thực hiện delete, rồi phát event có payload snapshot phù hợp. Nếu chỉ cần metadata, event có thể chứa keyspace, key, type và changeKind mà không cần toàn bộ entity.

## 7. Phân biệt domain event và store event

Domain event biểu đạt một điều có ý nghĩa trong nghiệp vụ, ví dụ CustomerRegistered hoặc OrderCancelled. Store event mô tả một thao tác ở tầng lưu trữ, ví dụ một key được ghi hoặc xóa.

| Tiêu chí | Domain event | Store/infrastructure event |
|---|---|---|
| Ý nghĩa | Một điều đã xảy ra trong miền nghiệp vụ | Một thao tác hoặc thay đổi ở tầng lưu trữ |
| Nguồn phát | Aggregate/service/domain layer | Spring Data module hoặc adapter |
| Payload | Dữ liệu nghiệp vụ cần cho consumer | Keyspace, key, type, value hoặc metadata thao tác |
| Phụ thuộc backend | Thấp hơn | Có thể phụ thuộc adapter |
| Ví dụ | CustomerRegistered | KeyValueEvent |
| Consumer thường dùng | Notification, workflow, integration | Audit kỹ thuật, cache invalidation, monitoring |

Spring Data repository hỗ trợ domain events thông qua `@DomainEvents` và `@AfterDomainEventPublication` trong các aggregate phù hợp. Cơ chế này cho phép repository công bố các domain event được aggregate cung cấp khi các thao tác repository liên quan được gọi.

Ví dụ:

```java
import java.util.Collection;
import java.util.List;

import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer extends AbstractAggregateRoot<Customer> {

    @Id
    private String id;

    private String email;

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;

        registerEvent(new CustomerRegistered(id, email));
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

Trong ví dụ, `CustomerRegistered` là domain event. `AbstractAggregateRoot` giữ các event đã đăng ký và cung cấp chúng cho repository infrastructure theo hợp đồng Spring Data. Hãy xác nhận repository implementation đang dùng hỗ trợ cơ chế domain events trong phiên bản dự án.

Không dùng domain event để thay thế metadata keyspace/key nếu consumer cần biết chi tiết lưu trữ. Ngược lại, không để domain consumer phụ thuộc vào một event kỹ thuật chỉ vì nó được phát sau thao tác ghi.

## 8. Thời điểm phát event và tính nhất quán

`ApplicationEventPublisher` mặc định phát event đồng bộ trong ApplicationContext. Listener có thể chạy ngay trong luồng gọi publishEvent. Điều này có nghĩa:

- Listener chậm có thể làm chậm thao tác gọi.
- Exception từ listener đồng bộ có thể ảnh hưởng luồng xử lý tùy multicaster và cấu hình.
- Event được phát sau một lệnh save không tự bảo đảm dữ liệu đã commit trong một transaction bên ngoài.
- Nếu thao tác lưu không transactional, event chỉ phản ánh vị trí trong luồng chương trình nơi publisher được gọi.

Nếu ứng dụng dùng transaction manager và cần listener chỉ chạy sau commit, có thể dùng `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
public class CustomerAfterCommitListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCustomerChanged(CustomerChangedEvent event) {
        // Chỉ xử lý sau commit khi có transaction phù hợp.
    }
}
```

Cơ chế này chỉ có ý nghĩa khi event được publish trong transaction được Spring quản lý và có transaction synchronization phù hợp. Nếu không có transaction đang hoạt động, listener transactional có thể không được gọi theo cách mà ứng dụng kỳ vọng; cần kiểm tra cấu hình fallbackExecution nếu muốn xử lý cả trường hợp đó.

MapKeyValueAdapter lưu trong bộ nhớ và bản thân nó không cung cấp transaction bền vững. Không dùng `AFTER_COMMIT` để suy ra Map adapter có khả năng rollback hoặc bảo đảm durability.

## 9. Listener bất đồng bộ và thứ tự xử lý

Có thể chạy listener bất đồng bộ bằng `@Async` nếu ứng dụng bật async processing:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.context.event.EventListener;

@Component
public class CustomerAsyncListener {

    @Async
    @EventListener
    public void onCustomerChanged(CustomerChangedEvent event) {
        // Ví dụ: gửi thông tin tới một hệ thống phụ.
    }
}
```

Cần bật async processing bằng `@EnableAsync` ở cấu hình Spring. Khi listener chạy bất đồng bộ:

- Luồng gọi publisher không đợi listener hoàn thành.
- Thứ tự xử lý giữa nhiều event không được bảo đảm nếu executor không có cấu hình phù hợp.
- Exception trong listener không quay lại luồng gọi như listener đồng bộ.
- Ứng dụng cần quản lý executor, queue, retry và shutdown.

Nếu event quan trọng và không được phép mất khi ứng dụng dừng, ApplicationEvent trong bộ nhớ không đủ. Hãy cân nhắc transactional outbox, message broker hoặc cơ chế lưu event bền vững phù hợp với kiến trúc hệ thống.

## 10. Kiểm tra type và xử lý payload an toàn

Một listener nên xác thực kiểu dữ liệu trước khi sử dụng payload:

```java
@EventListener
public void onCustomerChanged(CustomerChangedEvent event) {

    if (!Customer.class.equals(event.valueType())) {
        return;
    }

    Customer customer = event.value();

    if (customer == null) {
        return;
    }

    audit(event.keyspace(), event.key(), customer.getId());
}
```

Với event tự định nghĩa, type và payload được kiểm soát bởi ứng dụng. Nếu event đến từ adapter, cần đọc type metadata hoặc kiểm tra `instanceof` theo contract thực tế.

Không nên dùng tên lớp từ một chuỗi không tin cậy để tải class bằng reflection. Nếu event đi qua message broker, hãy dùng schema hoặc allowlist type đã được định nghĩa, rồi validate payload trước khi deserialize.

Khi cần tương thích nhiều phiên bản, tránh để consumer phụ thuộc vào tên implementation class cụ thể. Tạo một interface event ở tầng ứng dụng để chuẩn hóa keyspace, key, type và payload mà consumer cần.

## 11. Kiểm thử event listener

Một test nên xác nhận listener đọc đúng metadata và payload. Với application event do service tự phát, có thể kiểm tra publisher được gọi bằng event đúng:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class CustomerServiceTest {

    @Test
    void publishesCustomerChangedEventAfterSave() {
        Customer saved =
                new Customer("cus-001", "an@example.com");

        when(repository.save(any(Customer.class))).thenReturn(saved);

        service.save(saved);

        verify(publisher).publishEvent(
                argThat(event ->
                        event instanceof CustomerChangedEvent changed
                        && "customers".equals(changed.keyspace())
                        && "cus-001".equals(changed.key())
                        && changed.valueType().equals(Customer.class)
                )
        );
    }
}
```

Đây là ví dụ minh họa; test fixture cần khởi tạo repository, publisher và service bằng mock tương ứng. Test cũng cần import các matcher Mockito được sử dụng.

Nếu kiểm thử event do adapter phát, hãy dùng ApplicationContext và adapter thực tế của module. Xác minh rõ thao tác nào phát event, event được phát khi nào, payload có giá trị gì và hành vi ra sao khi không tìm thấy key.

Các trường hợp nên kiểm tra:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Ghi entity | Keyspace, key và type đúng |
| Đọc entity | Payload đúng kiểu và đúng dữ liệu |
| Xóa entity | Event có key và keyspace dù payload có thể vắng mặt |
| Key không tồn tại | Event có phát hay không theo contract |
| Hai keyspace cùng ID | Listener phân biệt bằng cả keyspace và key |
| Payload null | Listener không ném NullPointerException |
| Event không phải Customer | Listener không cast sai |
| Listener đồng bộ lỗi | Luồng publish có hành vi lỗi được hiểu rõ |
| Listener async lỗi | Error được log/monitor/retry theo thiết kế |

## 12. Giới hạn của event khi dùng Map adapter

MapKeyValueAdapter giữ dữ liệu trong Map của tiến trình JVM. Event được phát trong ApplicationContext cũng là thông điệp nội bộ của tiến trình, trừ khi ứng dụng tự chuyển tiếp nó ra hệ thống bên ngoài.

Một số giới hạn:

- Khởi động lại JVM làm mất dữ liệu Map.
- Event trong bộ nhớ không tự được lưu để phát lại sau restart.
- Nhiều instance không tự chia sẻ event hoặc Map.
- Listener thành công không đồng nghĩa dữ liệu đã được sao lưu hoặc commit bền vững.
- Event không thay thế cơ chế đồng bộ giữa các instance.

Nếu ứng dụng cần audit bền vững, nên ghi audit record vào nơi lưu trữ phù hợp hoặc gửi event qua message broker. Nếu cần đảm bảo event chỉ được phát khi dữ liệu đã commit, hãy thiết kế transaction/outbox theo khả năng backend; Map adapter không cung cấp đảm bảo đó.

## 13. Lỗi thường gặp khi đọc event

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Keyspace rỗng | Event không mang keyspace hoặc listener dùng nhầm event type | Kiểm tra contract và event source |
| Chỉ log key nên không phân biệt bản ghi | Bỏ qua keyspace | Luôn ghi cặp keyspace + key |
| Type khác với entity mong đợi | Payload là DTO/wrapper hoặc event của kiểu khác | Dùng type metadata và kiểm tra instanceof |
| Payload null | Event chỉ mang metadata hoặc thao tác xóa không giữ entity | Thiết kế listener chấp nhận payload vắng mặt |
| Không nhận được event | Adapter không publish event hoặc listener không thuộc cùng ApplicationContext | Kiểm tra publisher, adapter và component scan |
| Listener chạy trước commit | Dùng ApplicationEvent đồng bộ thay vì transactional listener | Dùng transaction event khi backend có transaction |
| Event bị mất sau restart | Event chỉ nằm trong bộ nhớ | Dùng outbox hoặc broker nếu cần độ bền |
| Listener làm chậm thao tác lưu | Listener chạy đồng bộ và xử lý lâu | Chuyển phần việc phù hợp sang async hoặc queue |
| Duplicate event | Retry hoặc nhiều tầng cùng publish | Thiết kế consumer idempotent bằng event ID/business key |

## 14. Quy trình đọc và xử lý một sự kiện

1. Xác định event được phát từ Spring Data infrastructure, adapter hay service.
2. Kiểm tra event class và accessor trong đúng phiên bản dependency.
3. Đọc keyspace và key/ID để xác định bản ghi.
4. Đọc type metadata nếu có; nếu không, kiểm tra kiểu runtime của payload.
5. Kiểm tra payload null trước khi cast hoặc truy cập property.
6. Chỉ lấy những field cần thiết cho listener.
7. Không log payload nhạy cảm hoặc deserialize type tùy ý.
8. Xác định event phát đồng bộ, bất đồng bộ hay sau transaction commit.
9. Viết listener idempotent nếu có khả năng nhận event lặp.
10. Kiểm thử cả event hợp lệ, payload null, type khác và key không tồn tại.
11. Nếu cần bảo đảm không mất event, dùng cơ chế phát và lưu event bền vững.
12. Ghi rõ adapter nào thực sự phát event; không suy luận từ việc repository save thành công.

Trong Spring Data KeyValue, keyspace và key định danh bản ghi, type cho biết kiểu dữ liệu, còn payload chứa dữ liệu liên quan đến sự kiện. Đọc đủ bốn thành phần giúp listener xử lý đúng entity và đúng nhóm dữ liệu. Khi tách event hạ tầng khỏi domain event, xác minh contract của adapter và thiết kế consumer an toàn, ứng dụng có thể dùng sự kiện để audit, đồng bộ và tích hợp mà không phụ thuộc vào giả định sai về vòng đời dữ liệu.
