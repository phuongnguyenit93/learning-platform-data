# Lựa chọn sự kiện được phát bằng setEventTypesToPublish

## Bối cảnh

Spring Data KeyValue có thể phát các sự kiện vòng đời khi ứng dụng thao tác dữ liệu thông qua `KeyValueTemplate`. Các sự kiện cho biết một thao tác như đọc theo key, insert, update, delete hoặc xóa toàn bộ keyspace sắp diễn ra hay đã hoàn tất. Ứng dụng có thể lắng nghe chúng để ghi log, thu thập số liệu, làm mới cache hoặc kích hoạt xử lý nội bộ.

Không phải ứng dụng nào cũng cần mọi loại sự kiện. Phát nhiều event không cần thiết làm tăng số lần listener được gọi và tạo thêm công việc cho application event multicaster. `KeyValueTemplate.setEventTypesToPublish(...)` cho phép chọn chính xác các lớp `KeyValueEvent` mà template được phép phát.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository, Map adapter và vòng đời dữ liệu. Bài này trình bày cách chọn event types, cách vô hiệu hóa phát sự kiện, cách viết listener và cách kiểm thử cấu hình.

## 1. KeyValueEvent là gì?

`KeyValueEvent<T>` là một Spring `ApplicationEvent` dành cho thao tác trên kho key–value. `KeyValueTemplate` tạo và phát các event thông qua `ApplicationEventPublisher` khi thực hiện những thao tác được hỗ trợ.

Các event được chia thành hai nhóm theo thời điểm:

- **Before event:** được phát trước khi template gọi thao tác tương ứng trên adapter.
- **After event:** được phát sau khi thao tác adapter hoàn tất thành công và template quay lại bước phát event sau.

Các lớp event chính:

| Thao tác | Before event | After event | Ý nghĩa |
| --- | --- | --- | --- |
| Đọc entity theo key | `BeforeGetEvent` | `AfterGetEvent` | Trước và sau khi đọc một entity theo ID |
| Thêm entity | `BeforeInsertEvent` | `AfterInsertEvent` | Trước và sau khi insert một value |
| Cập nhật entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Trước và sau khi ghi value cập nhật |
| Xóa một entity | `BeforeDeleteEvent` | `AfterDeleteEvent` | Trước và sau khi xóa một key |
| Xóa toàn bộ keyspace của kiểu entity | `BeforeDropKeySpaceEvent` | `AfterDropKeySpaceEvent` | Trước và sau khi xóa các value trong keyspace |

Các event đều mang thông tin keyspace. Event theo key còn cung cấp thông tin liên quan tới key và kiểu entity; một số event mang theo value hoặc dữ liệu trước/sau thao tác. Ví dụ `AfterGetEvent` có thể mang value null nếu không tìm thấy bản ghi, còn `AfterUpdateEvent` cung cấp value mới và value trước cập nhật.

`KeyValueEvent` là event trong application context của Spring. Nó không phải message được ghi vào broker, không tự tạo outbox và không bảo đảm event tồn tại sau khi tiến trình dừng.

## 2. setEventTypesToPublish dùng để làm gì?

`KeyValueTemplate` cung cấp phương thức:

```java
void setEventTypesToPublish(Set<Class<? extends KeyValueEvent>> eventTypesToPublish)
```

Tham số là tập hợp các lớp event mà template được phép phát thông qua `ApplicationEventPublisher`. Vì vậy, cấu hình có thể được hiểu như một allowlist:

- Đưa `AfterInsertEvent.class` vào tập hợp để cho phép phát event sau insert.
- Đưa `BeforeDeleteEvent.class` vào tập hợp để cho phép phát event trước delete.
- Bỏ một lớp khỏi tập hợp để template không phát event thuộc lớp đó.
- Truyền `null` hoặc `Collections.emptySet()` để tắt phát KeyValue event.

Ví dụ, nếu ứng dụng chỉ cần theo dõi insert và delete thành công:

```java
template.setEventTypesToPublish(Set.of(
        KeyValueEvent.AfterInsertEvent.class,
        KeyValueEvent.AfterDeleteEvent.class
));
```

Khi đó, các event khác như `BeforeInsertEvent`, `AfterUpdateEvent` hoặc `AfterGetEvent` không nằm trong danh sách được chọn.

Lựa chọn event type được thực hiện ở phía `KeyValueTemplate`, trước khi event được gửi tới Spring application event publisher. Listener vẫn có thể lọc thêm theo keyspace hoặc kiểu entity sau khi nhận event.

## 3. Cấu hình trong Spring application context

`KeyValueTemplate` triển khai `ApplicationEventPublisherAware`. Khi template được đăng ký làm Spring bean, container có thể cung cấp `ApplicationEventPublisher` cho nó. Có thể khai báo template và event types ngay trong cấu hình:

Entity được dùng trong các ví dụ:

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
}
```

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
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

Trong ví dụ, template chỉ cho phép phát event sau khi thêm, cập nhật hoặc xóa một entity. Spring sẽ quản lý bean và gọi các callback aware phù hợp trong vòng đời bean, bao gồm việc cung cấp application event publisher.

Nếu repository cũng cần sử dụng template này, hãy bảo đảm cấu hình repository tham chiếu đúng bean `KeyValueOperations`/`KeyValueTemplate` theo thuộc tính cấu hình của `@EnableMapRepositories`. Không tạo một template thứ hai rồi giả định cả hai cùng dùng một adapter hoặc cùng event filter.

## 4. Chỉ phát một số event types

Chọn event theo nhu cầu thực tế giúp listener chỉ nhận các thông báo cần xử lý. Ví dụ, một service muốn ghi audit khi khách hàng được thêm hoặc xóa, nhưng không cần nhận event đọc dữ liệu:

```java
template.setEventTypesToPublish(Set.of(
        KeyValueEvent.AfterInsertEvent.class,
        KeyValueEvent.AfterDeleteEvent.class
));
```

Một số cấu hình thường gặp:

| Nhu cầu | Event types có thể chọn |
| --- | --- |
| Ghi audit sau khi thay đổi dữ liệu | `AfterInsertEvent`, `AfterUpdateEvent`, `AfterDeleteEvent` |
| Kiểm tra trước khi ghi | `BeforeInsertEvent`, `BeforeUpdateEvent` |
| Theo dõi thao tác đọc theo ID | `BeforeGetEvent`, `AfterGetEvent` |
| Theo dõi thao tác xóa toàn bộ keyspace | `BeforeDropKeySpaceEvent`, `AfterDropKeySpaceEvent` |
| Không cần lifecycle event | Tập rỗng hoặc `null` |

Không cần đăng ký cả cặp before/after nếu ứng dụng chỉ cần một mốc. Ví dụ, audit kết quả ghi thường chỉ cần event `After...`; kiểm tra dữ liệu trước khi ghi có thể chỉ cần event `Before...`.

## 5. Tắt phát event

Nếu ứng dụng không sử dụng KeyValue lifecycle event, có thể tắt bằng tập rỗng:

```java
import java.util.Collections;

template.setEventTypesToPublish(Collections.emptySet());
```

API cũng chấp nhận `null` với ý nghĩa dừng phát event. Dùng `Collections.emptySet()` thường dễ đọc hơn vì thể hiện rõ đây là cấu hình không có event type nào được cho phép.

Khi đã tắt, các thao tác insert, update, get, delete và drop keyspace thông qua template vẫn thực hiện chức năng dữ liệu của chúng; template không gửi các `KeyValueEvent` tương ứng qua publisher. Cấu hình này không tắt những loại Spring application event khác do component khác trong ứng dụng phát.

## 6. Viết listener cho event được chọn

Có thể dùng `@EventListener` để lắng nghe một lớp event cụ thể:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
class CustomerLifecycleListener {

    @EventListener
    public void afterCustomerInsert(
            KeyValueEvent.AfterInsertEvent<?> event) {

        if (!"customers".equals(event.getKeyspace())) {
            return;
        }

        System.out.println(
                "A customer was inserted into " + event.getKeyspace());
    }
}
```

Listener khai báo kiểu `AfterInsertEvent` nên chỉ quan tâm event sau insert. Kiểm tra `getKeyspace()` giúp giới hạn xử lý cho namespace `customers`, đặc biệt khi cùng một template phục vụ nhiều kiểu entity.

Nếu listener chỉ cần log hoặc metric, không nên ghi toàn bộ entity hay thông tin nhạy cảm vào log. Event có thể chứa dữ liệu nghiệp vụ; chỉ đọc những trường thực sự cần thiết.

Có thể dùng listener tổng quát nếu muốn xử lý nhiều event types tại một điểm:

```java
@EventListener
public void onKeyValueEvent(KeyValueEvent<?> event) {
    System.out.println("Keyspace: " + event.getKeyspace());
}
```

Listener tổng quát cần tự phân biệt event cụ thể nếu logic khác nhau theo thao tác. Với xử lý nghiệp vụ, listener có kiểu cụ thể thường dễ đọc và dễ kiểm thử hơn.

## 7. Phân biệt event filter và listener filter

Hai lớp lọc này có vai trò khác nhau:

| Cơ chế | Nơi hoạt động | Tác dụng |
| --- | --- | --- |
| `setEventTypesToPublish` | Trong `KeyValueTemplate` trước khi phát | Giới hạn lớp `KeyValueEvent` được gửi tới application event publisher |
| Kiểu tham số `@EventListener` | Trong đăng ký listener của Spring | Chọn loại event mà một listener nhận |
| Điều kiện trong listener | Sau khi listener được gọi | Lọc theo keyspace, entity type, key hoặc điều kiện nghiệp vụ |

Ví dụ, template cho phép `AfterInsertEvent` và `AfterDeleteEvent`; một listener chỉ nhận `AfterInsertEvent`, còn listener khác có thể nhận `KeyValueEvent<?>` rồi kiểm tra keyspace. Event type không được template cho phép sẽ không đến các listener thông qua luồng phát event của template.

Không nên thay thế event filter bằng nhiều listener có điều kiện giống nhau nếu mục tiêu là giảm số event được phát. Ngược lại, không nên đưa mọi logic nghiệp vụ vào `setEventTypesToPublish`; setter chỉ nhận diện lớp event, không lọc theo ID hoặc thuộc tính entity.

## 8. Chọn before hay after?

Before và after biểu thị hai mốc khác nhau trong luồng thao tác:

```mermaid
sequenceDiagram
    participant App as Application
    participant Template as KeyValueTemplate
    participant Listener as Event listener
    participant Adapter as KeyValueAdapter

    App->>Template: insert/update/delete
    Template->>Listener: Before event (nếu được chọn)
    Template->>Adapter: Thực hiện thao tác
    Adapter-->>Template: Kết quả
    Template->>Listener: After event (nếu được chọn)
    Template-->>App: Trả kết quả
```

**Before event** hữu ích khi cần quan sát hoặc kiểm tra dữ liệu trước khi adapter xử lý. Nếu listener thực hiện công việc nặng hoặc có thể phát sinh lỗi, nó có thể ảnh hưởng tới luồng gọi tùy cấu hình multicaster và cách exception được xử lý.

**After event** hữu ích khi cần phản ánh kết quả của thao tác đã hoàn tất ở adapter, chẳng hạn cập nhật metric hoặc yêu cầu làm mới cache. Nếu thao tác adapter thất bại và template không đi tới bước phát after event, listener không nhận được thông báo after tương ứng.

Không nên coi after event là bằng chứng rằng dữ liệu đã được commit trong một transaction bền vững. Map adapter chỉ lưu trong bộ nhớ; bản thân event không cung cấp transaction hoặc durability.

## 9. Event types có giới hạn theo API thao tác

Các `KeyValueEvent` được định nghĩa cho những thao tác như get theo key, insert, update, delete một key và drop keyspace. Không nên suy luận rằng mọi phương thức của `KeyValueOperations` đều có một event riêng.

Ví dụ, event `BeforeGetEvent`/`AfterGetEvent` mô tả việc tải một đối tượng bằng key. API event hiện có không định nghĩa một cặp event riêng chỉ để biểu diễn mọi truy vấn `findAll`, `find(query)` hoặc `count`. Nếu cần đo thời gian cho truy vấn hoặc quan sát mọi lần gọi API, hãy bổ sung instrumentation ở service, decorator hoặc tầng adapter phù hợp.

Tương tự, `AfterDropKeySpaceEvent` mô tả xóa toàn bộ phần tử của một keyspace. Nó khác với một chuỗi `AfterDeleteEvent` cho từng key; listener không nên giả định sẽ nhận một delete event riêng cho từng entity khi xóa toàn keyspace.

## 10. Event không thay thế EntityCallback

Spring Data còn có abstraction `EntityCallback` cho các hook trước/sau một số điểm trong quá trình xử lý entity. `EntityCallback` và `KeyValueEvent` có mục đích liên quan nhưng khác nhau:

| Tiêu chí | `KeyValueEvent` | `EntityCallback` |
| --- | --- | --- |
| Cơ chế | Spring `ApplicationEvent` được phát qua publisher | Callback được Spring Data gọi tại checkpoint xác định |
| Cấu hình chọn loại | `setEventTypesToPublish` nhận tập lớp event | Đăng ký callback theo interface callback tương ứng |
| Mục đích phù hợp | Thông báo cho listener về thao tác key–value | Điều chỉnh hoặc kiểm tra entity trong luồng xử lý được hỗ trợ |
| Thứ tự xử lý | Phụ thuộc application event multicaster, có thể cấu hình async | Callback được thiết kế để chạy theo thứ tự tại checkpoint của API |

Nếu cần biến đổi entity và trả lại instance đã thay đổi cho luồng lưu, hãy xem xét callback tương ứng thay vì giả định một application event listener sẽ thay thế callback. Nếu cần thông báo nội bộ cho các thành phần khác, event phù hợp hơn.

## 11. Kiểm thử lựa chọn event types

Có thể kiểm thử trực tiếp `KeyValueTemplate` bằng một `ApplicationEventPublisher` giả lập. Ví dụ sau xác nhận chỉ `AfterInsertEvent` được phát:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;

class KeyValueEventPublishingTest {

    @Test
    void publishesOnlySelectedEventType() {
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);

        KeyValueTemplate template =
                new KeyValueTemplate(new MapKeyValueAdapter());

        template.setApplicationEventPublisher(publisher);
        template.setEventTypesToPublish(
                Set.of(KeyValueEvent.AfterInsertEvent.class));

        template.insert("customer-42", new Customer(
                "customer-42", "An Nguyen", "an@example.com"));

        verify(publisher).publishEvent(
                any(KeyValueEvent.AfterInsertEvent.class));
        verifyNoMoreInteractions(publisher);
    }
}
```

Ví dụ giả định `Customer` có `@KeySpace("customers")`, thuộc tính `@Id` và constructor tương ứng. Test gắn publisher trực tiếp vào template để quan sát event; trong ứng dụng Spring, publisher thường được cung cấp thông qua cơ chế aware của container.

Có thể kiểm thử trường hợp tắt event bằng cách gọi `setEventTypesToPublish(Collections.emptySet())`, thực hiện thao tác insert rồi xác nhận publisher không nhận lời gọi nào. Cũng nên kiểm thử các trường hợp:

- Chỉ chọn before event thì after event không được phát.
- Chỉ chọn after event thì before event không được phát.
- Chọn nhiều lớp event thì mỗi thao tác chỉ phát loại phù hợp.
- Event từ keyspace khác được listener bỏ qua nếu listener có điều kiện theo namespace.
- Lỗi ở thao tác adapter không tạo ra after event thành công.

## 12. Lưu ý về hiệu năng và độ tin cậy

Event listener chạy thêm công việc trong luồng xử lý. Một listener ghi log, gọi HTTP hoặc truy vấn dịch vụ khác có thể kéo dài thời gian thao tác của caller nếu event multicaster đang chạy đồng bộ.

Hãy áp dụng các nguyên tắc sau:

- Chỉ chọn event types mà ứng dụng thực sự cần.
- Giữ listener ngắn và tránh gọi dịch vụ chậm trực tiếp trong listener đồng bộ.
- Nếu cấu hình listener bất đồng bộ, xử lý khả năng event đến trễ và thứ tự xử lý thay đổi.
- Không dùng application event trong bộ nhớ làm hàng đợi bền vững hoặc cơ chế giao tiếp giữa nhiều instance.
- Nếu cần đảm bảo thông báo không bị mất khi tiến trình dừng, hãy thiết kế outbox hoặc một cơ chế message bền vững ở backend phù hợp.
- Tránh ghi payload nhạy cảm vào log và metric label.

Với Map adapter, event chỉ phản ánh thao tác trong tiến trình đang chạy. Khi ứng dụng khởi động lại, Map store được tạo lại và event đã phát trước đó không được lưu để phát lại.

## 13. Quy trình chọn event types

Khi cấu hình `setEventTypesToPublish`, có thể thực hiện theo trình tự:

1. Xác định thao tác cần quan sát: get, insert, update, delete hay drop keyspace.
2. Chọn mốc cần xử lý: before, after hoặc cả hai.
3. Khai báo tập hợp lớp event tương ứng bằng `Set.of(...)`.
4. Đăng ký listener theo event class và lọc thêm theo keyspace/entity khi cần.
5. Kiểm thử rằng event được chọn có phát và event không được chọn không phát.
6. Đánh giá thời gian listener, exception handling và việc có cần xử lý bất đồng bộ hay không.
7. Nếu cần đảm bảo delivery bền vững, chuyển sang cơ chế phù hợp thay vì dựa vào application event trong bộ nhớ.

## Kết luận

`KeyValueTemplate.setEventTypesToPublish` cho phép giới hạn những lớp `KeyValueEvent` được phát qua `ApplicationEventPublisher`. Ứng dụng có thể chọn event trước/sau insert, update, get, delete hoặc drop keyspace theo nhu cầu; truyền `null` hoặc `Collections.emptySet()` để dừng phát KeyValue event.

Hãy cấu hình allowlist rõ ràng, đăng ký listener theo event type và lọc theo keyspace khi cần. Before event diễn ra trước thao tác adapter; after event được phát sau khi thao tác hoàn tất. Các event này là thông báo nội bộ trong Spring application context, không thay thế `EntityCallback`, transaction, outbox hay message broker bền vững.

## Tài liệu tham khảo

- [KeyValueTemplate API — setEventTypesToPublish](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueEvent API — các lớp sự kiện vòng đời](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [Spring Framework — ApplicationEventPublisher](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html)
- [Spring Data KeyValue — Entity Callbacks](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/entity-callbacks.html)
