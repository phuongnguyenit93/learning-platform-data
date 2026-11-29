# `KeyValueEvent` và cơ chế phát sự kiện qua Spring

Spring Data KeyValue phát các sự kiện vòng đời để ứng dụng quan sát một số thao tác đọc, ghi và xóa thông qua `KeyValueTemplate`. Các sự kiện này có tên dạng `Before...Event` và `After...Event`, kế thừa `ApplicationEvent` của Spring. `KeyValueTemplate` sử dụng `ApplicationEventPublisher` để gửi sự kiện vào `ApplicationContext`; bean lắng nghe có thể nhận sự kiện bằng `@EventListener` hoặc `ApplicationListener`.

Sự kiện hữu ích cho logging, audit, đo lường và kích hoạt các xử lý phụ thuộc vào thao tác lưu trữ. Cần hiểu chính xác thao tác nào phát sự kiện, dữ liệu nào có trong event và thời điểm listener được gọi. `KeyValueEvent` là cơ chế thông báo trong tiến trình; nó không phải hàng đợi bền vững và không thay thế cơ chế callback chuyên dùng để chỉnh sửa entity trước khi lưu.

## 1. `KeyValueEvent` là gì?

`KeyValueEvent<T>` nằm trong package `org.springframework.data.keyvalue.core.event` và kế thừa `org.springframework.context.ApplicationEvent`. Mỗi event mô tả một thao tác KeyValue cùng thông tin liên quan như keyspace, key, kiểu entity và payload nếu loại event đó cung cấp.

Các thông tin thường dùng:

- `getKeyspace()` trả về keyspace chịu ảnh hưởng.
- `getKey()` trả về key của entity đối với các event theo key.
- `getType()` trả về kiểu entity liên quan.
- `getPayload()` trả về entity được tham chiếu bởi event nếu loại event hỗ trợ payload.
- `before()` và `after()` trên `AfterUpdateEvent` lần lượt cung cấp giá trị trước và sau cập nhật.

Event theo key được xây dựng từ các lớp con của `KeyValueEvent`. Tên lớp cho biết thời điểm và thao tác đã xảy ra, ví dụ `BeforeInsertEvent` hoặc `AfterDeleteEvent`. Việc dùng các lớp event riêng giúp listener đăng ký đúng loại sự kiện cần quan tâm thay vì phải phân tích một chuỗi tên sự kiện.

## 2. Những sự kiện vòng đời được hỗ trợ

Spring Data KeyValue định nghĩa các cặp event trước và sau cho những thao tác sau:

| Thao tác | Sự kiện trước | Sự kiện sau | Dữ liệu chính |
| --- | --- | --- | --- |
| Đọc theo ID | `BeforeGetEvent` | `AfterGetEvent` | Key, keyspace, kiểu entity; event sau có payload đọc được và payload có thể null nếu không tìm thấy. |
| Chèn entity | `BeforeInsertEvent` | `AfterInsertEvent` | Key, keyspace, kiểu entity và entity được chèn. |
| Cập nhật entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Key, keyspace, kiểu entity; event sau có giá trị trước và sau cập nhật. |
| Xóa theo ID | `BeforeDeleteEvent` | `AfterDeleteEvent` | Event trước có key và kiểu; event sau có payload của entity bị xóa, có thể null nếu không có entity tương ứng. |
| Xóa toàn bộ entity trong keyspace | `BeforeDropKeySpaceEvent` | `AfterDropKeySpaceEvent` | Keyspace và kiểu entity liên quan. |

Một số điểm cần chú ý:

- `BeforeGetEvent` và `AfterGetEvent` gắn với thao tác lấy entity theo ID, tức `findById`/`KeyValueOperations.findById`.
- `delete(Class<?>)` xóa toàn bộ entry thuộc keyspace tương ứng và phát cặp `BeforeDropKeySpaceEvent`/`AfterDropKeySpaceEvent`.
- `BeforeDeleteEvent` chỉ mô tả key và kiểu entity; nó không chứa entity sắp bị xóa. `AfterDeleteEvent` mới có payload trả về từ thao tác xóa.
- `AfterUpdateEvent.before()` có thể null nếu adapter không có giá trị cũ; `after()` là giá trị hiện tại sau cập nhật.

## 3. Luồng phát sự kiện trong `KeyValueTemplate`

`KeyValueTemplate` triển khai `ApplicationEventPublisherAware`. Khi Spring tạo template như một bean, container gọi `setApplicationEventPublisher(...)` và cung cấp publisher của `ApplicationContext`.

Với thao tác chèn, luồng xử lý khái quát là:

```mermaid
sequenceDiagram
    participant S as Service / Repository
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event Listener
    participant A as KeyValueAdapter

    S->>T: insert(entity)
    T->>P: BeforeInsertEvent
    P->>L: dispatch event
    T->>A: put(key, entity, keyspace)
    A-->>T: hoàn tất thao tác
    T->>P: AfterInsertEvent
    P->>L: dispatch event
    T-->>S: trả entity
```

Các thao tác update, delete, get theo ID và drop keyspace cũng phát event trước và sau thao tác adapter tương ứng. Event `Before...` được phát trước khi gọi thao tác lưu trữ; event `After...` được phát sau khi thao tác adapter hoàn tất thành công.

Nếu template được tạo thủ công bằng `new KeyValueTemplate(...)` bên ngoài Spring, không có publisher tự động được gắn. Khi đó, muốn nhận sự kiện cần cung cấp `ApplicationEventPublisher` bằng `setApplicationEventPublisher(...)`. Trong ứng dụng Spring thông thường, nên để container quản lý template để lifecycle và publisher được kết nối tự động.

## 4. Lắng nghe bằng `@EventListener`

Tạo một Spring bean có phương thức mang annotation `@EventListener`. Spring đăng ký phương thức đó làm listener trong application context.

Ví dụ listener chỉ quan tâm các thao tác với entity `Customer`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerKeyValueEventListener {

    private static final Logger log =
            LoggerFactory.getLogger(CustomerKeyValueEventListener.class);

    @EventListener
    public void afterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        log.info("Customer inserted: keyspace={}, key={}",
                event.getKeyspace(), event.getKey());
    }

    @EventListener
    public void afterDelete(KeyValueEvent.AfterDeleteEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        Object deletedCustomer = event.getPayload();
        log.info("Customer deleted: keyspace={}, key={}, payloadPresent={}",
                event.getKeyspace(), event.getKey(), deletedCustomer != null);
    }
}
```

Ví dụ dùng `<?>` để listener có thể nhận event của nhiều kiểu entity, sau đó kiểm tra `getType()` trước khi xử lý. Nếu listener chỉ dành cho một kiểu entity và generic event được Spring phân giải phù hợp trong cấu hình ứng dụng, có thể khai báo kiểu cụ thể hơn. Cách kiểm tra `getType()` tường minh giúp code dễ đọc khi một template phục vụ nhiều keyspace.

## 5. Đọc dữ liệu trước và sau cập nhật

`AfterUpdateEvent` cung cấp cả giá trị cũ lẫn giá trị mới. Có thể dùng thông tin này để ghi audit hoặc so sánh thay đổi:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class CustomerUpdateListener {

    @EventListener
    public void afterUpdate(KeyValueEvent.AfterUpdateEvent<?> event) {
        if (!Customer.class.isAssignableFrom(event.getType())) {
            return;
        }

        Object before = event.before();
        Object after = event.after();

        // Ghi nhận thay đổi phù hợp với chính sách audit của ứng dụng.
    }
}
```

`before()` trả về giá trị tồn tại trước khi cập nhật và có thể null; `after()` trả về giá trị hiện tại và cũng có thể null theo hợp đồng API. `getPayload()` là payload gắn với event. Nếu cần so sánh field cụ thể, hãy kiểm tra kiểu entity trước khi ép kiểu và cân nhắc cách ghi audit để tránh lưu dữ liệu nhạy cảm không cần thiết.

Với `AfterGetEvent`, payload có thể null khi không tìm thấy entity. Với `AfterDeleteEvent`, payload có thể null nếu thao tác không tìm thấy giá trị tương ứng hoặc adapter không cung cấp giá trị đã xóa. Listener không nên giả định mọi event đều mang một entity khác null.

## 6. Lọc loại sự kiện bằng `setEventTypesToPublish`

`KeyValueTemplate.setEventTypesToPublish(...)` cho phép giới hạn các loại `KeyValueEvent` được gửi qua `ApplicationEventPublisher`. Điều này hữu ích khi ứng dụng chỉ cần audit thao tác ghi và không cần nhận thông báo mỗi lần đọc.

Ví dụ chỉ phát event sau khi insert, update và delete:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Configuration
public class KeyValueEventConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);

        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.AfterInsertEvent.class,
                KeyValueEvent.AfterUpdateEvent.class,
                KeyValueEvent.AfterDeleteEvent.class
        ));

        return template;
    }
}
```

Vì `KeyValueTemplate` là bean Spring và triển khai `ApplicationEventPublisherAware`, Spring sẽ gắn publisher của context vào template. Nếu repository cần sử dụng chính template này, cấu hình repository phải tham chiếu đúng bean `KeyValueOperations`/`KeyValueTemplate` đã khai báo.

Theo Javadoc, truyền `null` hoặc `Collections.emptySet()` vào `setEventTypesToPublish` sẽ tắt phát sự kiện. Nếu cần lọc, hãy truyền tập class event cụ thể như ví dụ. Việc lọc event tại template giúp tránh tạo thêm công việc cho listener đối với các loại thao tác không liên quan.

## 7. Những thao tác không nên mặc định là có `KeyValueEvent`

`KeyValueEvent` không phải nhật ký bao phủ mọi lời gọi `KeyValueOperations`. Trong luồng `KeyValueTemplate` chuẩn, các event vòng đời được phát cho `findById`, `insert`, `update`, `delete` theo ID và `delete(Class<?>)` để drop keyspace.

Các thao tác như `findAll`, `find(query, type)`, `findInRange`, `count` và `exists` không có cặp `Before...`/`After...` tương ứng trong luồng template chuẩn. Nếu ứng dụng cần đo lường truy vấn, số lượng kết quả hoặc thời gian thực thi query, hãy instrument ở service/repository, dùng AOP/metrics hoặc mở rộng adapter/query engine theo nhu cầu. Không nên dựa vào `AfterGetEvent` để ghi nhận mọi truy vấn đọc.

## 8. `KeyValueEvent` và `EntityCallback` khác nhau thế nào?

Hai cơ chế đều gắn với vòng đời entity nhưng phục vụ mục đích khác nhau:

| Tiêu chí | `KeyValueEvent` | `EntityCallback` |
| --- | --- | --- |
| Bản chất | Spring `ApplicationEvent` được publish qua application context | Hook callback được Spring Data gọi tại checkpoint xác định trong quá trình xử lý entity |
| Cách đăng ký | `@EventListener` hoặc `ApplicationListener` | Bean triển khai interface callback phù hợp |
| Mục đích chính | Thông báo để quan sát, audit, metrics hoặc kích hoạt xử lý phụ | Kiểm tra hoặc sửa entity và trả về instance tiếp tục được xử lý |
| Thứ tự xử lý | Phụ thuộc `ApplicationEventMulticaster` và cấu hình executor | Spring Data quản lý callback theo thứ tự callback đã cấu hình |
| Sửa entity trước khi lưu | Không phải cơ chế phù hợp để thay đổi entity đang được lưu | Phù hợp; callback có thể trả về entity đã sửa |

Nếu cần chuẩn hóa dữ liệu hoặc gán giá trị vào entity trước khi lưu, ưu tiên `EntityCallback` tương ứng, chẳng hạn callback trước khi save nếu module cung cấp. Nếu cần gửi thông tin cho audit listener sau thao tác lưu trữ, `KeyValueEvent` là lựa chọn phù hợp.

Tài liệu Spring Data Commons khuyến nghị Entity Callback cho các thao tác cần sửa entity vì callback chạy tại checkpoint xác định và trả về instance có thể đã thay đổi. Cấu hình `ApplicationEventMulticaster` với `TaskExecutor` bất đồng bộ có thể làm event listener chạy trên thread khác và tạo ra thứ tự xử lý khó dự đoán.

## 9. Đồng bộ, bất đồng bộ và lỗi trong listener

Theo cấu hình mặc định của Spring, event multicaster thường gọi listener đồng bộ trên thread phát event. Khi đó, listener chạy trong luồng thao tác gọi `KeyValueTemplate`. Nếu ứng dụng cấu hình multicaster với `TaskExecutor`, event có thể được xử lý bất đồng bộ.

Điều này có một số hệ quả:

- Listener đồng bộ có thể làm tăng thời gian của thao tác lưu trữ nếu thực hiện công việc nặng.
- Listener bất đồng bộ có thể xử lý sau khi phương thức repository/template đã trả về; không nên dựa vào nó để hoàn tất một bước cần thiết trước khi thao tác tiếp tục.
- Khi listener bất đồng bộ, thứ tự hoàn thành giữa các event không nhất thiết trùng thứ tự phát nếu executor xử lý song song.
- Lỗi trong listener đồng bộ có thể ảnh hưởng tới luồng gọi event publisher. Với event `Before...`, lỗi listener có thể ngăn thao tác adapter tiếp tục; với event `After...`, thao tác adapter có thể đã hoàn tất trước khi listener lỗi.
- Listener bất đồng bộ cần có cơ chế xử lý lỗi, retry và quan sát riêng; không nên giả định exception tự động quay lại request ban đầu.

Không nên đặt công việc kéo dài như gọi API bên ngoài hoặc gửi thông báo đồng bộ trực tiếp trong listener nếu nó làm chậm luồng lưu trữ. Có thể chuyển công việc sang executor hoặc hàng đợi chuyên dụng, nhưng cần thiết kế retry, idempotency và xử lý lỗi phù hợp.

## 10. Event trong tiến trình không phải message bền vững

`KeyValueEvent` được publish qua Spring application context của một tiến trình. Nó không tự động được ghi vào database, không được gửi sang instance khác và không bảo đảm được phát lại sau khi JVM dừng đột ngột.

Vì vậy:

- Không dùng event trong bộ nhớ làm bằng chứng duy nhất rằng một nghiệp vụ đã được ghi nhận bền vững.
- Không giả định listener ở instance khác sẽ nhận event được phát trong instance hiện tại.
- Không dựa vào event listener để bảo đảm gửi email, gọi webhook hoặc cập nhật hệ thống ngoài mà không có cơ chế retry/durable delivery.
- Nếu cần tích hợp đáng tin cậy giữa nhiều hệ thống, hãy dùng outbox, message broker hoặc cơ chế phát sự kiện bền vững phù hợp với backend.
- Nếu dùng Map adapter, dữ liệu bản thân đã chỉ tồn tại trong bộ nhớ của tiến trình; event không làm dữ liệu hay thông báo trở nên bền vững hơn.

## 11. Kiểm thử listener

Có thể kiểm tra listener bằng Spring integration test: khởi động context, thực hiện thao tác qua `KeyValueTemplate` hoặc repository đang dùng template đó, rồi xác nhận listener nhận đúng event. Một cách đơn giản là listener ghi nhận key/event vào một test recorder hoặc dùng `ApplicationEvents` của Spring Test để kiểm tra event đã publish.

Ví dụ listener dùng recorder đơn giản trong test:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class TestKeyValueEventRecorder {

    private final AtomicInteger insertedCustomers = new AtomicInteger();

    @EventListener
    public void onAfterInsert(KeyValueEvent.AfterInsertEvent<?> event) {
        if (Customer.class.isAssignableFrom(event.getType())) {
            insertedCustomers.incrementAndGet();
        }
    }

    public int insertedCustomerCount() {
        return insertedCustomers.get();
    }
}
```

Test nên xác nhận:

1. Thao tác insert tạo `AfterInsertEvent` khi event type được bật.
2. Update phát `AfterUpdateEvent` và cung cấp giá trị trước/sau theo khả năng adapter.
3. Delete theo ID phát cặp event tương ứng.
4. Delete theo kiểu phát event drop keyspace.
5. Event của entity khác bị listener lọc bỏ đúng cách.
6. Truyền tập event rỗng vào `setEventTypesToPublish` tắt phát event.
7. Các thao tác `findAll`, `find(query)` và `count` không bị nhầm là đã có event nếu template không phát chúng.

Nếu test dùng Map adapter, tạo store riêng hoặc dọn dữ liệu giữa các test. Nếu event listener được cấu hình bất đồng bộ, test cần chờ có giới hạn hoặc đồng bộ theo cơ chế test; không dùng sleep cố định để giả định event đã hoàn tất.

## 12. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Listener không nhận event | Template không có `ApplicationEventPublisher` hoặc template không phải bean Spring | Để Spring quản lý `KeyValueTemplate` hoặc gắn publisher khi tự tạo template. |
| Chỉ một số event được nhận | `setEventTypesToPublish` đã giới hạn loại event | Kiểm tra class event được đưa vào tập cấu hình. |
| Không nhận event sau khi cấu hình tập rỗng | `null`/empty set có nghĩa tắt phát event | Truyền rõ các class event cần publish. |
| Listener không nhận khi gọi `findAll()` | `KeyValueEvent` không bao phủ mọi thao tác đọc | Instrument ở service/query layer nếu cần theo dõi truy vấn đó. |
| Payload null | Event loại đó cho phép payload null hoặc không tìm thấy entity | Kiểm tra null trước khi dùng payload. |
| Thao tác lưu chậm | Listener đồng bộ thực hiện công việc nặng | Giảm việc trong listener hoặc chuyển phần phụ sang xử lý bất đồng bộ có kiểm soát. |
| Thứ tự event khác mong đợi | Multicaster dùng executor bất đồng bộ | Xác định rõ yêu cầu thứ tự và cấu hình đồng bộ/tuần tự phù hợp. |
| Thông báo ngoài hệ thống bị mất khi ứng dụng dừng | Application event chỉ tồn tại trong tiến trình | Dùng outbox hoặc message broker khi cần phát bền vững. |

## 13. Checklist sử dụng `KeyValueEvent`

- Dùng event class đúng với thao tác cần quan sát.
- Lấy keyspace, key và type từ event thay vì tự suy đoán từ tên class.
- Kiểm tra payload null, nhất là `AfterGetEvent`, `AfterDeleteEvent` và `AfterUpdateEvent`.
- Đăng ký listener dưới dạng Spring bean bằng `@EventListener` hoặc `ApplicationListener`.
- Bảo đảm `KeyValueTemplate` có publisher; để Spring inject khi template là bean.
- Chỉ bật những event type cần thiết bằng `setEventTypesToPublish`.
- Không giả định `findAll`, `find(query)`, `count` hoặc `exists` đều phát event.
- Dùng `EntityCallback` nếu cần sửa entity tại checkpoint trước/sau persistence.
- Đánh giá tác động của listener đồng bộ và cấu hình multicaster bất đồng bộ.
- Dùng outbox/message broker nếu cần giao nhận sự kiện bền vững giữa hệ thống.

`KeyValueEvent` kết nối các thao tác vòng đời của `KeyValueTemplate` với hệ thống event của Spring. Khi chọn đúng loại event, đọc đúng metadata và thiết kế listener phù hợp với đồng bộ/bất đồng bộ, ứng dụng có thể bổ sung audit và quan sát mà không làm rối logic repository. Những yêu cầu chỉnh sửa entity hoặc giao nhận thông điệp bền vững cần dùng cơ chế phù hợp hơn với mục tiêu đó.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueEvent` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/entity-callbacks.html)
