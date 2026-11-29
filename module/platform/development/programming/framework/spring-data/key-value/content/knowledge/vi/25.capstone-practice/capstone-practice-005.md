# Ghi nhận thay đổi dữ liệu qua KeyValueEvent

## Bối cảnh và mục tiêu

Một ứng dụng quản lý khách hàng cần ghi nhận các thay đổi dữ liệu để hỗ trợ audit, theo dõi vận hành và điều tra sự cố. Khi khách hàng được thêm, cập nhật hoặc xóa, ứng dụng cần lưu lại thao tác, keyspace, ID và ảnh chụp những trường nghiệp vụ cần thiết.

Spring Data KeyValue cung cấp `KeyValueEvent` để thông báo về các thao tác do `KeyValueTemplate` thực hiện. Các event này được phát qua Spring `ApplicationEventPublisher`; ứng dụng có thể đăng ký listener bằng `@EventListener`. `KeyValueTemplate.setEventTypesToPublish(...)` cho phép chọn những loại event được phát.

Capstone này xây dựng một luồng hoàn chỉnh cho keyspace `customers`:

1. Cấu hình `KeyValueTemplate` với Map adapter và chỉ bật event sau insert, update, delete.
2. Tạo entity `Customer` và service thao tác qua `KeyValueOperations`.
3. Lắng nghe event, lọc đúng keyspace và entity type.
4. Chuyển payload thành snapshot bất biến rồi ghi vào audit recorder.
5. Kiểm thử chuỗi tạo, cập nhật và xóa để xác nhận audit entry được tạo đúng.

Trong ví dụ, audit recorder dùng bộ nhớ để tập trung vào cách hoạt động của event. Dữ liệu audit này sẽ mất khi ứng dụng khởi động lại; phần cuối trình bày cách chuyển sang lưu trữ bền vững.

## 1. Kiến trúc của bài thực hành

```mermaid
flowchart TD
    A[CustomerService] --> B[KeyValueOperations]
    B --> C[KeyValueTemplate]
    C --> D[MapKeyValueAdapter]
    D --> E[Keyspace customers]
    C --> F[ApplicationEventPublisher]
    F --> G[CustomerAuditListener]
    G --> H[CustomerAuditRecorder]
    H --> I[Audit entries in memory]
```

`KeyValueTemplate` vừa thực hiện thao tác dữ liệu qua adapter, vừa phát các `KeyValueEvent` được cấu hình. Listener nhận event và ghi audit record vào một thành phần riêng. Audit recorder không ghi ngược vào cùng template, nhờ đó tránh tạo chuỗi event lặp lại khi lưu chính audit record.

Các lớp có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `Customer` | Entity được lưu trong keyspace `customers` |
| `CustomerService` | Thực hiện create, update, delete qua `KeyValueOperations` |
| `KeyValueTemplate` | Điều phối thao tác và phát event được cho phép |
| `CustomerAuditListener` | Lọc và diễn giải event của Customer |
| `CustomerAuditRecorder` | Lưu audit entry đã được chuẩn hóa |
| `CustomerSnapshot` | Ảnh chụp bất biến của dữ liệu được phép ghi audit |

## 2. Cấu hình KeyValueTemplate và event allowlist

Chỉ cần ghi nhận các thay đổi dữ liệu thành công, do đó cấu hình ba event sau:

- `AfterInsertEvent`: sau khi insert một entity.
- `AfterUpdateEvent`: sau khi update một entity.
- `AfterDeleteEvent`: sau khi xóa một entity.

Không bật `AfterGetEvent` vì đọc dữ liệu không phải thay đổi cần audit trong bài này. Các event `Before...` cũng chưa cần thiết vì audit cần phản ánh kết quả thao tác.

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        KeyValueTemplate template =
                new KeyValueTemplate(new MapKeyValueAdapter());

        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.AfterInsertEvent.class,
                KeyValueEvent.AfterUpdateEvent.class,
                KeyValueEvent.AfterDeleteEvent.class
        ));

        return template;
    }
}
```

Spring quản lý `KeyValueTemplate` như bean và cung cấp `ApplicationEventPublisher` thông qua cơ chế aware của template. Service có thể inject `KeyValueOperations`, vì `KeyValueTemplate` triển khai interface này.

Nếu ứng dụng gọi CRUD qua repository, cấu hình Map repository phải tham chiếu đúng bean template này, ví dụ `@EnableMapRepositories(keyValueTemplateRef = "keyValueTemplate")`. Khi repository dùng một template khác, event allowlist cấu hình ở bean trên sẽ không tự áp dụng cho thao tác của repository đó. Trong capstone, service gọi `KeyValueOperations` trực tiếp để làm rõ đường đi của từng thao tác.

Event được phát bởi các thao tác qua `KeyValueTemplate`. Nếu code gọi trực tiếp `KeyValueAdapter` hoặc client native, luồng đó bỏ qua template và không tự phát các `KeyValueEvent` của template.

Nếu cần ghi nhận thao tác xóa toàn bộ keyspace, có thể bổ sung `KeyValueEvent.AfterDropKeySpaceEvent.class`. Event đó biểu thị thao tác drop keyspace; nó không tương đương với một event delete riêng cho từng entity.

## 3. Tạo entity Customer

Entity có ID tường minh và keyspace cố định:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

`@KeySpace("customers")` xác định namespace lưu trữ; `@Id` đánh dấu thuộc tính được dùng làm key. Trong capstone, ID được cấp từ service để các ví dụ dễ theo dõi.

## 4. Tạo CustomerService sử dụng KeyValueOperations

Service sử dụng các thao tác tường minh của KeyValue API. Cách này giúp nhìn thấy chính xác thao tác nào làm phát event:

```java
import java.util.UUID;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer create(String fullName, String email) {
        String id = UUID.randomUUID().toString();
        Customer customer = new Customer(id, fullName, email);

        return operations.insert(id, customer);
    }

    public Customer updateEmail(String id, String newEmail) {
        Customer current = operations.findById(id, Customer.class)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        Customer updated = new Customer(
                current.getId(), current.getFullName(), newEmail);

        return operations.update(id, updated);
    }

    public void delete(String id) {
        Customer deleted = operations.delete(id, Customer.class);

        if (deleted == null) {
            throw new CustomerNotFoundException(id);
        }
    }
}
```

`CustomerNotFoundException` là exception runtime do ứng dụng định nghĩa, ví dụ:

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found: " + id);
    }
}
```

`insert(id, customer)` tạo entry mới; `update(id, customer)` thay value tại key; `delete(id, Customer.class)` xóa một entity và trả về value đã xóa hoặc `null` nếu không tìm thấy.

Khi update, service tạo một object mới thay vì sửa trực tiếp object vừa đọc. Điều này giúp event update có thể mang giá trị trước và sau rõ ràng hơn, tránh làm thay đổi object cũ qua cùng một tham chiếu trước khi template ghi value mới.

## 5. Định nghĩa audit snapshot và audit entry

Không nên lưu trực tiếp toàn bộ entity vào audit log. Entity có thể chứa field nhạy cảm hoặc object mutable. Thay vào đó, chọn một số field được phép ghi nhận và sao chép thành record bất biến:

```java
public record CustomerSnapshot(
        String id,
        String fullName,
        String email) {
}
```

Audit entry lưu thao tác, keyspace, key, thời điểm và snapshot trước/sau:

```java
import java.time.Instant;

public record CustomerAuditEntry(
        String action,
        String keyspace,
        String key,
        Instant occurredAt,
        CustomerSnapshot before,
        CustomerSnapshot after) {
}
```

Quy ước của bài:

| Event | `action` | `before` | `after` |
| --- | --- | --- | --- |
| `AfterInsertEvent` | `INSERT` | `null` | Snapshot vừa insert |
| `AfterUpdateEvent` | `UPDATE` | Snapshot trước update | Snapshot hiện tại |
| `AfterDeleteEvent` | `DELETE` | Snapshot vừa xóa | `null` |

`before` hoặc `after` có thể null nếu adapter/event không cung cấp payload tương ứng. Listener phải xử lý trường hợp này thay vì giả định mọi event luôn có đầy đủ object.

## 6. Tạo audit recorder

Recorder dùng `ConcurrentLinkedQueue` để nhận event từ nhiều thread. `CustomerAuditEntry` và `CustomerSnapshot` là record bất biến nên sau khi được thêm vào queue, listener không cần chia sẻ entity mutable với consumer khác.

Tách hợp đồng sink khỏi implementation để sau này có thể thay queue bằng database hoặc message sink:

```java
public interface CustomerAuditSink {
    void append(CustomerAuditEntry entry);
}
```

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.stereotype.Component;

@Component
public class CustomerAuditRecorder implements CustomerAuditSink {

    private final ConcurrentLinkedQueue<CustomerAuditEntry> entries =
            new ConcurrentLinkedQueue<>();

    @Override
    public void append(CustomerAuditEntry entry) {
        entries.add(entry);
    }

    public List<CustomerAuditEntry> findAll() {
        return List.copyOf(entries);
    }

    public void clear() {
        entries.clear();
    }
}
```

Queue an toàn cho thao tác thêm/đọc đồng thời ở cấp collection. Nó không tạo transaction, không bảo đảm thứ tự nghiệp vụ toàn cục giữa nhiều thread và không lưu dữ liệu qua lần restart. Bài dùng nó làm audit sink đơn giản cho môi trường thực hành.

## 7. Viết CustomerAuditListener

Listener chỉ xử lý event thuộc keyspace `customers` và entity type `Customer`. Nó snapshot payload ngay khi nhận event:

```java
import java.time.Instant;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerAuditListener {

    private static final String CUSTOMER_KEYSPACE = "customers";

    private final CustomerAuditSink recorder;

    public CustomerAuditListener(CustomerAuditSink recorder) {
        this.recorder = recorder;
    }

    @EventListener
    public void afterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot after = snapshot(event.getPayload());

        append("INSERT", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), null, after);
    }

    @EventListener
    public void afterUpdate(KeyValueEvent.AfterUpdateEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot before = snapshot(event.before());
        CustomerSnapshot after = snapshot(event.after());

        append("UPDATE", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), before, after);
    }

    @EventListener
    public void afterDelete(KeyValueEvent.AfterDeleteEvent<?> event) {
        if (!isCustomerEvent(event.getKeyspace(), event.getType())) {
            return;
        }

        CustomerSnapshot before = snapshot(event.getPayload());

        append("DELETE", event.getKeyspace(), event.getKey(),
                event.getTimestamp(), before, null);
    }

    private boolean isCustomerEvent(String keyspace, Class<?> type) {
        return CUSTOMER_KEYSPACE.equals(keyspace)
                && Customer.class.isAssignableFrom(type);
    }

    private CustomerSnapshot snapshot(Object value) {
        if (!(value instanceof Customer customer)) {
            return null;
        }

        return new CustomerSnapshot(
                customer.getId(),
                customer.getFullName(),
                customer.getEmail());
    }

    private void append(
            String action,
            String keyspace,
            Object key,
            long timestamp,
            CustomerSnapshot before,
            CustomerSnapshot after) {

        recorder.append(new CustomerAuditEntry(
                action,
                keyspace,
                String.valueOf(key),
                Instant.ofEpochMilli(timestamp),
                before,
                after));
    }
}
```

Các API được dùng trong listener:

- `getKeyspace()` lấy keyspace bị ảnh hưởng.
- `getType()` lấy kiểu entity liên quan tới event.
- `getKey()` lấy key của thao tác.
- `getPayload()` lấy value được event tham chiếu trong event insert/delete.
- `before()` và `after()` của `AfterUpdateEvent` lần lượt trả value trước và sau cập nhật.
- `getTimestamp()` được kế thừa từ `ApplicationEvent`.

`getPayload()` của một số event và `before()`/`after()` của update có thể trả null. Hàm `snapshot` xử lý điều đó bằng cách trả null khi payload không phải `Customer`.

## 8. Vì sao phải lọc keyspace và entity type?

Một `KeyValueTemplate` có thể phục vụ nhiều kiểu entity và nhiều keyspace. Nếu listener chỉ nhận `AfterInsertEvent<?>` rồi ghi audit mọi payload, nó có thể ghi cả dữ liệu không thuộc nghiệp vụ khách hàng.

Điều kiện sau giới hạn đúng phạm vi:

```java
return "customers".equals(keyspace)
        && Customer.class.isAssignableFrom(type);
```

Keyspace giúp phân biệt namespace; type giúp phân biệt kiểu entity. Kết hợp cả hai làm rõ ý định của listener và giảm phụ thuộc vào tên class hoặc payload cast tùy tiện.

Không nên chỉ kiểm tra `event.getKeyspace().contains("customer")`; so sánh chính xác keyspace đã cấu hình để tránh nhận nhầm namespace có tên gần giống.

## 9. Luồng event khi create, update và delete

Với allowlist hiện tại, các thao tác được xử lý như sau:

```mermaid
sequenceDiagram
    participant S as CustomerService
    participant T as KeyValueTemplate
    participant A as MapKeyValueAdapter
    participant P as ApplicationEventPublisher
    participant L as CustomerAuditListener
    participant R as CustomerAuditRecorder

    S->>T: insert(id, customer)
    T->>A: put customer
    A-->>T: insert completed
    T->>P: AfterInsertEvent
    P->>L: afterInsert(event)
    L->>R: append INSERT snapshot
    T-->>S: inserted customer

    S->>T: update(id, updatedCustomer)
    T->>A: update value
    A-->>T: update completed
    T->>P: AfterUpdateEvent(before, after)
    P->>L: afterUpdate(event)
    L->>R: append UPDATE snapshots
    T-->>S: updated customer

    S->>T: delete(id, Customer.class)
    T->>A: remove key
    A-->>T: delete completed
    T->>P: AfterDeleteEvent
    P->>L: afterDelete(event)
    L->>R: append DELETE snapshot
    T-->>S: deleted customer
```

Before event không được bật trong cấu hình hiện tại. Event after được phát sau khi thao tác adapter tương ứng hoàn tất; listener ghi lại trạng thái quan sát được tại thời điểm đó.

## 10. Kiểm thử tích hợp cho toàn bộ luồng

Test cần chạy trong Spring application context để template nhận publisher và listener được đăng ký như bean:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerAuditIntegrationTest {

    @Autowired
    private CustomerService customerService;

    @Autowired
    private CustomerAuditRecorder auditRecorder;

    @BeforeEach
    void clearAuditEntries() {
        auditRecorder.clear();
    }

    @Test
    void recordsInsertUpdateAndDelete() {
        Customer created = customerService.create(
                "An Nguyen", "an@example.com");
        String id = created.getId();

        customerService.updateEmail(id, "new@example.com");
        customerService.delete(id);

        List<CustomerAuditEntry> entries = auditRecorder.findAll().stream()
                .filter(entry -> id.equals(entry.key()))
                .toList();

        assertThat(entries)
                .extracting(CustomerAuditEntry::action)
                .containsExactly("INSERT", "UPDATE", "DELETE");

        assertThat(entries.get(0).before()).isNull();
        assertThat(entries.get(0).after().email())
                .isEqualTo("an@example.com");
        assertThat(entries.get(1).before().email())
                .isEqualTo("an@example.com");
        assertThat(entries.get(1).after().email())
                .isEqualTo("new@example.com");
        assertThat(entries.get(2).before().email())
                .isEqualTo("new@example.com");
    }
}
```

Test dùng ID được trả về từ `create`, do đó update và delete tác động đúng entity vừa tạo. Nếu muốn test tự kiểm soát ID, có thể bổ sung overload nhận ID:

```java
public Customer create(String id, String fullName, String email) {
    Customer customer = new Customer(id, fullName, email);
    return operations.insert(id, customer);
}
```

Sau đó test gọi `customerService.create(id, "An Nguyen", "an@example.com")` trước khi update và delete. Đây là cách thuận tiện để test xác định chính xác entity cần theo dõi.

Test giả định application event multicaster chạy đồng bộ theo cấu hình mặc định. Nếu ứng dụng bật async listener hoặc dùng multicaster bất đồng bộ, cần đồng bộ test bằng latch/awaitility thay vì đọc recorder ngay sau lời gọi service.

## 11. Kiểm thử event filter

Ngoài test luồng CRUD, cần xác nhận chỉ những event type được chọn mới được phát:

| Thao tác | Event type | Có được phát? |
| --- | --- | --- |
| Insert Customer | `AfterInsertEvent` | Có |
| Update Customer | `AfterUpdateEvent` | Có |
| Delete Customer | `AfterDeleteEvent` | Có |
| Find Customer by ID | `AfterGetEvent` | Không |
| Trước insert | `BeforeInsertEvent` | Không |
| Xóa toàn keyspace | `AfterDropKeySpaceEvent` | Không trong cấu hình hiện tại |

Có thể thêm test với publisher mock để xác nhận allowlist hoặc kiểm tra audit recorder không có entry `GET` sau khi service đọc entity. Cần nhớ service update có gọi `findById`, nhưng event get không nằm trong allowlist nên audit recorder không nhận event đọc.

## 12. Không tạo vòng lặp khi lưu audit record

Một lỗi thường gặp là listener nhận `AfterInsertEvent` rồi ghi audit record bằng chính `KeyValueTemplate` đang phát event:

```text
AfterInsert(Customer)
  -> listener ghi AuditEntry bằng template
      -> AfterInsert(AuditEntry)
          -> listener ghi AuditEntry tiếp
              -> ...
```

Listener trong capstone ghi vào `CustomerAuditRecorder`, một thành phần riêng không dùng template. Nếu cần lưu audit vào KeyValue store, hãy dùng template khác có event publishing tắt hoặc dùng một sink độc lập. Ngoài ra, listener phải lọc keyspace và entity type để không xử lý event của chính audit entity.

Không nên dựa vào điều kiện keyspace duy nhất để chống vòng lặp nếu sau này cấu hình thêm event types hoặc đổi keyspace. Tách audit sink và lọc entity type là cách làm rõ ràng hơn.

## 13. Before event và After event

Spring Data KeyValue định nghĩa các event trước và sau cho get, insert, update, delete và drop keyspace.

| Nhóm | Ví dụ | Khi nào dùng |
| --- | --- | --- |
| Before | `BeforeInsertEvent`, `BeforeUpdateEvent`, `BeforeDeleteEvent` | Quan sát ý định thao tác hoặc thực hiện kiểm tra trước khi adapter chạy |
| After | `AfterInsertEvent`, `AfterUpdateEvent`, `AfterDeleteEvent` | Ghi nhận kết quả sau thao tác adapter |

Before event không tự cung cấp cơ chế hủy thao tác theo kiểu validation interceptor. Nếu listener ném exception trong luồng đồng bộ, exception có thể ảnh hưởng caller, nhưng không nên dùng cách này thay cho validation/service policy được thiết kế rõ ràng.

After event phù hợp hơn cho audit kết quả, nhưng không có nghĩa event đã được commit vào một transaction bền vững. Spring Data KeyValue event là application event trong process; nó không tự tạo transaction, outbox hoặc message delivery guarantee.

## 14. Lỗi listener và kết quả ghi dữ liệu

Với application event multicaster đồng bộ mặc định, listener thường chạy trong luồng gọi `publishEvent`. Nếu listener ném exception, exception có thể quay lại caller. Vì after event được phát sau thao tác adapter, dữ liệu có thể đã được ghi dù service nhận exception từ listener.

Do đó:

- Giữ listener ngắn, ít phụ thuộc và không thực hiện HTTP call chậm trong cùng luồng ghi.
- Không giả định exception từ listener đồng nghĩa thao tác adapter chưa thành công.
- Nếu audit là yêu cầu bắt buộc, cần thiết kế cách xử lý lỗi ghi audit rõ ràng và có thể đối soát.
- Nếu listener được chạy bất đồng bộ, chấp nhận event đến trễ và thứ tự xử lý có thể khác thứ tự thao tác ban đầu.

## 15. Giới hạn của audit trong bộ nhớ

`CustomerAuditRecorder` dùng `ConcurrentLinkedQueue` chỉ để minh họa. Các giới hạn:

- Audit entry mất khi JVM dừng hoặc ứng dụng restart.
- Không có transaction chung giữa dữ liệu Customer và audit entry.
- Không bảo đảm event delivery exactly-once.
- Không tự đồng bộ audit giữa nhiều application instance.
- Thứ tự entry giữa nhiều thread có thể phản ánh thứ tự listener nhận event, không nhất thiết là thứ tự nghiệp vụ toàn cục.
- Nếu listener lỗi hoặc process dừng ở thời điểm không thuận lợi, audit có thể thiếu.

Không dùng in-memory event log làm bằng chứng audit pháp lý hoặc nguồn dữ liệu duy nhất cho nghiệp vụ quan trọng.

## 16. Nâng cấp sang audit bền vững

Nếu cần lưu audit lâu dài, thay `CustomerAuditRecorder` bằng một `CustomerAuditSink` có backend bền vững. Có thể dùng database riêng, message broker hoặc outbox tùy yêu cầu.

`CustomerAuditListener` chỉ phụ thuộc `CustomerAuditSink`; `CustomerAuditRecorder` là implementation trong bộ nhớ cho bài thực hành. Có thể thay implementation bằng database/message sink trong môi trường production mà không đổi logic diễn giải event.

Nếu cần bảo đảm dữ liệu chính và audit được ghi nguyên tử, application event đơn thuần không đủ. Dùng transaction/outbox ở backend hỗ trợ transaction hoặc cơ chế atomic tương ứng. Nếu backend KeyValue không có transaction, hãy công bố rõ khả năng mất một trong hai bản ghi và thiết kế retry/reconciliation.

Nếu dùng một `KeyValueTemplate` riêng để lưu audit, cấu hình event publishing rỗng cho template đó để tránh audit insert lại tạo `AfterInsertEvent`. Đồng thời, bảo đảm audit keyspace có chính sách retention, access control và tránh lưu dữ liệu nhạy cảm không cần thiết.

## 17. Bulk operation và drop keyspace

Capstone chỉ audit thao tác trên từng customer. Nếu gọi thao tác xóa toàn bộ entity type, template có thể phát `AfterDropKeySpaceEvent` thay vì phát một `AfterDeleteEvent` riêng cho mỗi key.

Nếu nghiệp vụ yêu cầu audit từng entity bị xóa, cần thiết kế luồng đọc ID/payload trước khi xóa hoặc dùng khả năng change stream/audit native của backend. Không giả định một bulk delete luôn tạo một event cho mỗi record.

## 18. Bảo vệ dữ liệu trong audit

Audit record có thể chứa thông tin cá nhân hoặc dữ liệu nhạy cảm. Trước khi ghi, xác định:

- Field nào cần thiết để điều tra thay đổi.
- Field nào phải loại bỏ hoặc che bớt, ví dụ token, password, secret hoặc dữ liệu thanh toán.
- Ai được phép đọc audit record.
- Thời gian lưu giữ và cách xóa theo chính sách.
- Cách bảo vệ tính toàn vẹn và khả năng truy vết của audit store.

Capstone chỉ snapshot `id`, `fullName` và `email` để minh họa. Ứng dụng thực tế cần điều chỉnh theo nguyên tắc tối thiểu hóa dữ liệu.

## 19. Bài tập mở rộng

1. Bổ sung `AfterDropKeySpaceEvent` và ghi một audit entry `DROP_KEYSPACE`.
2. Thêm field `status` cho Customer và xác nhận update event ghi cả snapshot trước/sau.
3. Thêm filter theo keyspace khác để chứng minh listener bỏ qua event không thuộc Customer.
4. Thay in-memory recorder bằng một audit store bền vững.
5. Cấu hình event publishing tắt trên audit template riêng.
6. Thêm kiểm thử listener lỗi và xác định caller quan sát kết quả thế nào.
7. Thử bật async event listener và kiểm tra cách đồng bộ test, thứ tự và retry.

## Kết luận

`KeyValueEvent` cho phép ứng dụng quan sát các thao tác do `KeyValueTemplate` thực hiện. Bằng cách cấu hình `setEventTypesToPublish` với `AfterInsertEvent`, `AfterUpdateEvent` và `AfterDeleteEvent`, listener có thể ghi lại các thay đổi Customer mà không phải đặt logic audit rải rác trong từng service method.

Một luồng audit tốt cần lọc đúng keyspace và entity type, snapshot payload ngay khi nhận event, xử lý null an toàn và tránh ghi audit ngược qua cùng template đang phát event. Event after phản ánh thao tác adapter đã hoàn tất, nhưng application event trong bộ nhớ không bảo đảm transaction, delivery exactly-once hay durability. Khi audit trở thành yêu cầu nghiệp vụ quan trọng, hãy thay in-memory recorder bằng sink bền vững và dùng outbox/transaction hoặc cơ chế atomic phù hợp với backend.

## Tài liệu tham khảo

- [KeyValueEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [KeyValueEvent.AfterInsertEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterInsertEvent.html)
- [KeyValueEvent.AfterUpdateEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterUpdateEvent.html)
- [KeyValueEvent.AfterDeleteEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterDeleteEvent.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
