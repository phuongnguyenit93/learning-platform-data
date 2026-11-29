# Thứ tự thực thi, lỗi trong listener và ảnh hưởng đến thao tác dữ liệu

Trong ứng dụng Spring Data KeyValue, thao tác lưu, cập nhật hoặc xóa entity có thể kích hoạt thêm công việc như ghi audit log, phát thông báo hoặc cập nhật một mô hình đọc. Spring Application Events cho phép tách các phản ứng đó khỏi service thực hiện thao tác dữ liệu. Tuy nhiên, thứ tự phát sự kiện và cách listener xử lý lỗi có thể ảnh hưởng trực tiếp đến kết quả mà caller quan sát được.

Điểm cần nắm là sự kiện không tự tạo ra giao dịch cho thao tác key-value. Với listener chạy đồng bộ, lỗi trước khi ghi có thể ngăn lệnh ghi được gọi; lỗi trong listener sau khi ghi có thể làm caller nhận exception dù dữ liệu đã thay đổi. Với listener bất đồng bộ, lỗi thường xảy ra ngoài luồng gọi ban đầu và không thể dùng để rollback thao tác đã hoàn tất.

## 1. Vòng đời một thao tác dữ liệu

Một use case lưu entity có thể được tổ chức thành ba giai đoạn:

1. **Before**: kiểm tra điều kiện, chuẩn bị dữ liệu hoặc ghi nhận ý định thực hiện thao tác.
2. **Operation**: gọi `KeyValueTemplate` hoặc repository để ghi/xóa entity qua adapter.
3. **After**: phát sự kiện thông báo thao tác đã hoàn tất và thực hiện các phản ứng hậu xử lý.

```mermaid
sequenceDiagram
    participant S as Service
    participant P as ApplicationEventPublisher
    participant L as Before listener
    participant T as KeyValueTemplate
    participant A as KeyValueAdapter
    participant H as After listener
    S->>P: publish PersonSavingEvent
    P->>L: invoke listener
    L-->>P: return
    S->>T: insert/update/delete
    T->>A: execute storage operation
    A-->>T: result
    T-->>S: return
    S->>P: publish PersonSavedEvent
    P->>H: invoke listener
    H-->>P: return
```

Đây là chuỗi do tầng service chủ động tổ chức bằng các event ứng dụng trong ví dụ. Nó giúp thể hiện rõ ranh giới trước và sau thao tác. Các event nội bộ do Spring Data hoặc adapter cụ thể phát ra (nếu có) là hợp đồng riêng theo phiên bản và implementation; không nên tự suy ra tên event hoặc thứ tự của chúng chỉ từ việc ứng dụng đang dùng `KeyValueTemplate`.

## 2. Tạo event ứng dụng cho vòng đời entity

Có thể dùng record để mang dữ liệu bất biến cần thiết cho listener:

```java
public record PersonSavingEvent(
    String personId,
    String email
) {
}

public record PersonSavedEvent(
    String personId,
    String email
) {
}

public record PersonDeletingEvent(String personId) {
}

public record PersonDeletedEvent(String personId) {
}
```

Các event này là kiểu do ứng dụng định nghĩa. Chúng không phải tên event mặc định được bảo đảm bởi mọi KeyValue adapter. Chỉ đưa vào event những dữ liệu listener thực sự cần; dùng ID và giá trị bất biến giúp tránh việc listener giữ một entity mutable rồi quan sát trạng thái đã bị thay đổi sau đó.

Entity được dùng trong các ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;
    private String name;
    private String email;

    protected Person() {
    }

    public Person(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() { return id; }
    public String getEmail() { return email; }
}
```

Service phát event và gọi template theo thứ tự tường minh:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final KeyValueTemplate template;
    private final ApplicationEventPublisher events;

    public PersonService(
            KeyValueTemplate template,
            ApplicationEventPublisher events) {
        this.template = template;
        this.events = events;
    }

    public void create(Person person) {
        events.publishEvent(new PersonSavingEvent(
            person.getId(), person.getEmail()
        ));

        template.insert(person);

        events.publishEvent(new PersonSavedEvent(
            person.getId(), person.getEmail()
        ));
    }
}
```

Nếu `PersonSavingEvent` được phát thành công, service mới đi tiếp tới `template.insert`. Sau khi insert trả về bình thường, service mới phát `PersonSavedEvent`. Vì vậy, `PersonSavedEvent` ở ví dụ có nghĩa là lệnh insert đã trả về, không tự khẳng định dữ liệu đã được ghi bền vững xuống đĩa hoặc đã được replicate ở backend.

## 3. Listener đồng bộ và thứ tự thực thi

Listener có thể được khai báo bằng `@EventListener`:

```java
import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
public class PersonAuditListener {

    @EventListener
    @Order(10)
    public void recordSaving(PersonSavingEvent event) {
        System.out.println("Preparing to save " + event.personId());
    }

    @EventListener
    @Order(10)
    public void recordSaved(PersonSavedEvent event) {
        System.out.println("Saved " + event.personId());
    }
}
```

Với cấu hình Spring mặc định, event multicaster gọi listener đồng bộ trên luồng phát sự kiện. `publishEvent(...)` chỉ hoàn tất sau khi các listener đồng bộ phù hợp đã được gọi. Do đó, listener là một phần của đường thực thi mà caller đang chờ.

`@Order` xác định thứ tự tương đối giữa các listener cùng nhận một event: giá trị order nhỏ hơn có độ ưu tiên cao hơn. Nếu listener A cần chuẩn bị dữ liệu trước listener B, có thể đặt order rõ ràng. Không nên dựa vào thứ tự khởi tạo bean hoặc thứ tự khai báo method trong source code.

Thứ tự giữa các giai đoạn trong ví dụ được xác định bởi các lệnh publish của service:

```text
PersonSavingEvent
    -> các listener đồng bộ của event này
    -> template.insert(person)
    -> PersonSavedEvent
    -> các listener đồng bộ của event này
```

`@Order` sắp xếp listener trong một lần dispatch; nó không tự sắp xếp lại thứ tự gọi `publishEvent` của service. Nếu event được phát bất đồng bộ hoặc multicaster được cấu hình executor, không thể dựa vào việc listener hoàn tất trước khi luồng gọi tiếp tục.

## 4. Lỗi trong listener trước thao tác ghi

Giả sử một listener kiểm tra chính sách trước khi tạo Person:

```java
@Component
public class PersonPolicyListener {

    @EventListener
    public void validate(PersonSavingEvent event) {
        if (event.email().endsWith("@blocked.example")) {
            throw new IllegalArgumentException("Email domain is blocked");
        }
    }
}
```

Trong cấu hình listener đồng bộ mặc định, nếu listener ném exception khi xử lý `PersonSavingEvent`:

1. `publishEvent` không hoàn tất bình thường.
2. Luồng service thoát khỏi lời gọi `publishEvent` bằng exception.
3. Dòng `template.insert(person)` phía sau không được thực thi.
4. `PersonSavedEvent` cũng không được phát.

Điều này khiến listener trước thao tác có thể ngăn lệnh ghi trong luồng service cụ thể. Tuy nhiên, không nên biến event listener thành nơi duy nhất thực thi validation quan trọng nếu caller cần nhận lỗi nghiệp vụ rõ ràng. Kiểm tra dữ liệu và quy tắc miền cốt lõi nên được thực hiện tường minh trong service/domain trước khi phát event hoặc gọi adapter.

Một listener trước thao tác cũng có thể tạo side effect bên ngoài rồi lệnh ghi chính thất bại sau đó. Side effect đó không tự được hoàn tác. Ví dụ listener gửi email cảnh báo trước insert, nhưng adapter insert gặp lỗi; email đã gửi vẫn tồn tại.

## 5. Lỗi trong listener sau thao tác ghi

Xét chuỗi:

```java
template.insert(person);
events.publishEvent(new PersonSavedEvent(person.getId(), person.getEmail()));
```

Nếu insert thành công nhưng listener của `PersonSavedEvent` ném exception, trạng thái quan sát được có thể là:

- Value đã được ghi vào store.
- `publishEvent` ném exception về service/caller.
- Caller thấy request thất bại dù dữ liệu đã thay đổi.
- Caller thử lại có thể tạo side effect lặp hoặc gặp xung đột ID.

Đây là lý do cần phân biệt lỗi thao tác lưu trữ với lỗi hậu xử lý. Một exception phát ra từ service không tự chứng minh thao tác lưu chưa xảy ra.

Listener sau thao tác nên được thiết kế idempotent khi có thể. Nếu xử lý thông báo hoặc cập nhật hệ thống khác, hãy dùng một event ID hoặc khóa nghiệp vụ để nhận diện và loại bỏ lần xử lý lặp. Không nên để một listener gửi thông báo thất bại khiến caller hiểu nhầm rằng dữ liệu chắc chắn chưa được ghi.

## 6. Bảng tác động theo vị trí listener

| Vị trí lỗi | Thao tác dữ liệu chính | Kết quả caller thường thấy với listener đồng bộ |
|---|---|---|
| Listener trước insert/update/delete | Chưa được gọi | Exception; lệnh template phía sau bị bỏ qua |
| Adapter khi insert/update/delete | Đã được gọi nhưng báo lỗi | Exception từ thao tác; trạng thái backend tùy hợp đồng adapter |
| Listener sau thao tác thành công | Đã trả về thành công | Exception có thể truyền về dù dữ liệu đã thay đổi |
| Listener bất đồng bộ | Thao tác chính có thể đã hoàn tất | Lỗi listener tách khỏi luồng caller; cần cơ chế xử lý lỗi async |

Bảng mô tả luồng service có publish before/after như ví dụ. Nếu adapter hoặc framework tự phát event bên trong thao tác, cần kiểm tra vị trí publish thực tế để xác định listener chạy trước hay sau mutation.

## 7. Sự kiện bất đồng bộ với `@Async`

Nếu listener làm công việc chậm như gọi dịch vụ ngoài hoặc gửi thông báo, có thể cấu hình xử lý bất đồng bộ:

```java
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class PersonNotificationListener {

    @Async
    @EventListener
    public void notifyAfterSave(PersonSavedEvent event) {
        // Gọi dịch vụ thông báo hoặc xử lý tác vụ chậm.
    }
}
```

Ứng dụng cần bật async processing, ví dụ bằng `@EnableAsync` trên cấu hình phù hợp. Khi listener được chạy qua executor, `publishEvent` không chờ phần thân listener hoàn tất như listener đồng bộ. Vì vậy:

- Lỗi trong listener async không được ném ngược về caller ban đầu.
- Cần cấu hình và giám sát `AsyncUncaughtExceptionHandler` hoặc cơ chế xử lý lỗi phù hợp với kiểu method.
- Không có bảo đảm thứ tự hoàn thành giữa các tác vụ async nếu executor cho phép chạy song song.
- Event payload nên bất biến và chứa đủ dữ liệu cần thiết; không nên dựa vào một entity mutable có thể bị thay đổi sau khi publish.

Async giúp giảm thời gian chờ ở luồng request nhưng không biến event thành thông điệp bền vững. Nếu tiến trình dừng trước khi executor xử lý xong, tác vụ trong bộ nhớ có thể bị mất.

## 8. Listener và giao dịch

Event Spring và transaction là hai cơ chế riêng. `@EventListener` thông thường không tự bảo đảm rằng thao tác listener và thao tác key-value cùng commit hoặc rollback.

Với backend có transaction manager phù hợp, `@TransactionalEventListener` có thể gắn xử lý event với một transaction phase, chẳng hạn `AFTER_COMMIT`. Nhưng cơ chế này chỉ có ý nghĩa khi có transaction đang hoạt động và event được phát trong phạm vi transaction đó. Nếu không có transaction, listener mặc định có thể không được gọi trừ khi bật `fallbackExecution`.

Không nên giả định Map adapter trong bộ nhớ tự cung cấp transaction chỉ vì ứng dụng có thể dùng Spring events. Map operation và listener side effect vẫn có thể xảy ra độc lập. Nếu cần bảo đảm nguyên tử giữa ghi dữ liệu và phát thông điệp, cần backend/transactional messaging phù hợp; Map in-memory không cung cấp durable outbox.

## 9. Áp dụng cho insert, update và delete

Các thao tác có thể dùng cặp event riêng để thể hiện rõ ý định:

```java
public void update(Person person) {
    events.publishEvent(new PersonSavingEvent(
        person.getId(), person.getEmail()
    ));

    template.update(person);

    events.publishEvent(new PersonSavedEvent(
        person.getId(), person.getEmail()
    ));
}

public void delete(String personId) {
    events.publishEvent(new PersonDeletingEvent(personId));

    template.delete(personId, Person.class);

    events.publishEvent(new PersonDeletedEvent(personId));
}
```

Tên event trong ví dụ mô tả nghiệp vụ của ứng dụng. `PersonSavedEvent` có thể được dùng sau insert hoặc update nếu ứng dụng không cần phân biệt hai thao tác; nếu cần audit riêng, hãy định nghĩa event `PersonCreatedEvent` và `PersonUpdatedEvent`.

Đối với delete, event trước thao tác có thể ghi nhận ý định xóa; event sau thao tác chỉ nên phát sau khi template trả về bình thường. Tuy nhiên, một phương thức delete có thể trả về kết quả cho biết có entry bị xóa hay không tùy API được gọi; service nên dùng kết quả đó để xác định nội dung event hậu xử lý chính xác.

## 10. Thiết kế listener an toàn

Một listener tốt nên có phạm vi trách nhiệm nhỏ và hành vi lỗi có thể dự đoán:

- **Giữ listener ngắn:** tránh đặt truy vấn lớn hoặc công việc mạng kéo dài trong listener đồng bộ của request.
- **Phân loại lỗi:** phân biệt lỗi validation trước thao tác, lỗi adapter và lỗi hậu xử lý.
- **Idempotency:** bảo đảm cùng một event được xử lý lặp không tạo side effect trùng ngoài ý muốn.
- **Payload bất biến:** truyền ID, timestamp, loại thao tác và dữ liệu snapshot cần thiết thay vì chia sẻ object mutable.
- **Quan sát được:** ghi log event ID, entity ID, operation và lỗi để truy vết.
- **Không nuốt lỗi tùy tiện:** nếu listener bắt exception và chỉ ghi log, caller có thể tưởng toàn bộ quy trình đã hoàn tất. Chỉ làm vậy khi đó là chính sách được thiết kế rõ.
- **Giới hạn retry:** retry tác vụ ngoài cần backoff và cơ chế chống lặp; retry toàn bộ request có thể lặp lại thao tác đã ghi thành công.

## 11. Kiểm thử thứ tự và lỗi listener

Nên kiểm thử các tình huống quan trọng thay vì chỉ xác nhận listener đã được gọi:

1. Listener before chạy trước thao tác template.
2. Listener before ném exception thì thao tác template phía sau không được gọi trong luồng đồng bộ.
3. Adapter thất bại thì event after không được phát trong chuỗi service đã mô tả.
4. Listener after thất bại thì caller nhận exception nhưng cần xác minh trạng thái dữ liệu đã thay đổi.
5. Các listener cùng nhận một event chạy theo `@Order` đã khai báo.
6. Listener async có cơ chế quan sát lỗi riêng và không được giả định hoàn tất trước khi service trả về.
7. Event payload giữ đúng snapshot dữ liệu cần xử lý.

Ví dụ kiểm thử đơn vị cho thứ tự publish và thao tác:

```java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

class PersonServiceTest {

    @Test
    void publishesBeforeAndAfterAroundInsert() {
        KeyValueTemplate template = mock(KeyValueTemplate.class);
        ApplicationEventPublisher events = mock(ApplicationEventPublisher.class);
        PersonService service = new PersonService(template, events);
        Person person = new Person("p-101", "An", "an@example.test");

        service.create(person);

        InOrder order = inOrder(events, template);
        order.verify(events).publishEvent(new PersonSavingEvent(
            "p-101", "an@example.test"
        ));
        order.verify(template).insert(person);
        order.verify(events).publishEvent(new PersonSavedEvent(
            "p-101", "an@example.test"
        ));
    }
}
```

Ví dụ cần các import Mockito tương ứng (`mock`) và một constructor/entity `Person` phù hợp với phần trước. Kiểm thử này xác nhận thứ tự lời gọi trong service; nó không kiểm tra cơ chế dispatch thật của Spring hoặc hành vi của adapter.

Để kiểm tra exception của listener đồng bộ, dùng Spring test context với listener thật và xác minh exception thoát khỏi `publishEvent`. Để kiểm tra lỗi after-listener, hãy xác minh riêng rằng template đã thực hiện thao tác trước khi event listener ném lỗi.

## 12. Những nhầm lẫn thường gặp

**Cho rằng mọi event listener đều chạy sau khi dữ liệu được ghi.** Vị trí publish do code hoặc adapter quyết định. Event before và after có ý nghĩa khác nhau.

**Cho rằng lỗi listener luôn rollback dữ liệu.** Listener đồng bộ chỉ truyền exception trong luồng gọi; nó không tự hoàn tác mutation đã hoàn tất.

**Cho rằng `@Async` giữ nguyên thứ tự đồng bộ.** Async listener có thể chạy song song và hoàn tất theo thứ tự khác với thứ tự publish.

**Cho rằng event Spring là message bền vững.** Application event mặc định là cơ chế trong tiến trình; nó không tự được lưu vào broker hoặc khôi phục sau restart.

**Dùng listener để thực hiện validation cốt lõi duy nhất.** Validation quan trọng nên được đặt tường minh trong use case/domain để hợp đồng lỗi rõ ràng.

**Retry toàn bộ request khi listener after lỗi.** Dữ liệu có thể đã được ghi; retry cần idempotency hoặc kiểm tra trạng thái trước khi lặp side effect.

**Giả định Map adapter có transaction.** Cấu trúc Map trong bộ nhớ không tự cung cấp transaction xuyên dữ liệu và listener.

## 13. Checklist thiết kế lifecycle listener

- Xác định event được phát trước hay sau thao tác dữ liệu.
- Phân biệt event ứng dụng tự định nghĩa với event cụ thể do adapter/framework phát.
- Xác định listener chạy đồng bộ hay bất đồng bộ.
- Dùng `@Order` khi thứ tự giữa các listener cùng event là quan trọng.
- Xác định exception listener có được phép ngăn thao tác hoặc làm caller nhận lỗi hay không.
- Không giả định exception after-listener sẽ rollback dữ liệu.
- Làm listener idempotent nếu có retry hoặc xử lý async.
- Dùng payload bất biến và đủ dữ liệu để xử lý độc lập.
- Có log/metrics để theo dõi listener lỗi và tác vụ async.
- Chỉ dùng transaction-bound event khi có transaction manager và transaction thực sự.
- Đánh giá độ bền của event và adapter; Map trong JVM không phải durable message store.

Vòng đời event chỉ an toàn khi ứng dụng hiểu rõ thứ tự publish, cách listener được gọi và vị trí lỗi có thể xảy ra. Hãy thiết kế ranh giới before/operation/after tường minh, phân loại lỗi theo thời điểm, và không nhầm event notification với transaction hoặc cơ chế lưu thông điệp bền vững.
