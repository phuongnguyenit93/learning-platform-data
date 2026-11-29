# Sự kiện trước và sau khi xóa keyspace

Spring Data KeyValue phát các sự kiện vòng đời để ứng dụng biết một thao tác lưu trữ đang diễn ra ở giai đoạn nào. Với thao tác xóa toàn bộ một keyspace, hai sự kiện quan trọng là `KeyValueEvent.BeforeDropKeySpaceEvent` và `KeyValueEvent.AfterDropKeySpaceEvent`.

Sự kiện trước được phát trước khi adapter xóa các phần tử trong keyspace. Sự kiện sau được phát khi thao tác xóa keyspace qua adapter đã hoàn tất. Ứng dụng có thể dùng chúng để ghi nhận hoạt động, cập nhật cache, phát thông báo hoặc thực hiện công việc hậu xử lý. Cần phân biệt chúng với sự kiện xóa một bản ghi theo ID và hiểu rõ sự kiện chỉ là thông báo về vòng đời, không tự tạo transaction hay cơ chế khôi phục dữ liệu.

## 1. Phân biệt xóa một bản ghi và xóa keyspace

Spring Data KeyValue có các sự kiện khác nhau cho hai phạm vi xóa:

| Phạm vi thao tác | Sự kiện trước | Sự kiện sau | Thông tin chính |
|---|---|---|---|
| Xóa một đối tượng theo ID | `KeyValueEvent.BeforeDeleteEvent` | `KeyValueEvent.AfterDeleteEvent` | ID, keyspace, kiểu entity; sự kiện sau có thể mang đối tượng đã xóa |
| Xóa toàn bộ một keyspace | `KeyValueEvent.BeforeDropKeySpaceEvent` | `KeyValueEvent.AfterDropKeySpaceEvent` | Keyspace và kiểu entity |

Ví dụ, xóa một sản phẩm theo ID thường đi qua thao tác như:

~~~java
operations.delete("p-100", Product.class);
~~~

Thao tác này nhắm đến một mục trong keyspace của Product và liên quan đến cặp sự kiện `BeforeDeleteEvent` / `AfterDeleteEvent`.

Nếu muốn xóa toàn bộ phần tử trong keyspace của một kiểu entity, dùng:

~~~java
operations.delete(Product.class);
~~~

Đường thao tác này phát cặp `BeforeDropKeySpaceEvent` / `AfterDropKeySpaceEvent`. Sự kiện drop keyspace không phải một sự kiện được phát riêng cho từng entity trong keyspace.

Trong mô hình nhiều entity cùng dùng một `@KeySpace`, xóa theo kiểu có thể ảnh hưởng đến các đối tượng khác có thể gán cho kiểu đó theo quy tắc mapping. Hãy kiểm tra keyspace được phân giải và phạm vi dữ liệu trước khi thực hiện thao tác.

## 2. Nội dung của sự kiện drop keyspace

Hai sự kiện drop keyspace là lớp lồng bên trong `KeyValueEvent`:

- `KeyValueEvent.BeforeDropKeySpaceEvent<T>`
- `KeyValueEvent.AfterDropKeySpaceEvent<T>`

Cả hai kế thừa `KeyValueEvent`, vì vậy có thể đọc tên keyspace qua `getKeyspace()`. Phương thức `getSource()` trả về kiểu entity liên quan đến thao tác.

Ví dụ, với Product được ánh xạ vào keyspace `products`, event có thể cho biết:

- Keyspace bị tác động: `products`.
- Kiểu entity dùng để yêu cầu xóa: `Product.class`.

Event drop keyspace không chứa danh sách mọi đối tượng đã bị xóa. Nếu cần lưu bản chụp dữ liệu trước khi xóa, ứng dụng phải chủ động đọc dữ liệu trước thao tác và lưu ở một nơi phù hợp. Không nên kỳ vọng event tự chứa payload của toàn bộ keyspace.

## 3. Đăng ký listener bằng @EventListener

Có thể đăng ký listener trong Spring application context bằng annotation `@EventListener`:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class ProductKeyspaceListener {

    private static final Logger log =
        LoggerFactory.getLogger(ProductKeyspaceListener.class);

    @EventListener
    public void beforeDrop(
            KeyValueEvent.BeforeDropKeySpaceEvent<?> event) {
        log.info(
            "Chuẩn bị xóa keyspace '{}' cho kiểu '{}'",
            event.getKeyspace(),
            event.getSource().getName()
        );
    }

    @EventListener
    public void afterDrop(
            KeyValueEvent.AfterDropKeySpaceEvent<?> event) {
        log.info(
            "Đã hoàn tất thao tác xóa keyspace '{}' cho kiểu '{}'",
            event.getKeyspace(),
            event.getSource().getName()
        );
    }
}
~~~

Spring phát sự kiện trong application context đến các listener phù hợp. Dùng kiểu event cụ thể giúp phương thức chỉ nhận thông báo đúng giai đoạn. Thông tin keyspace và kiểu entity đủ để ghi log, đo metric hoặc xác định cache cần làm mới.

Nếu cần xử lý nhiều loại keyspace, listener có thể kiểm tra `event.getKeyspace()` hoặc `event.getSource()` để áp dụng chính sách phù hợp. Tránh ép kiểu tùy tiện hoặc giả định mọi event đều liên quan đến Product.

## 4. Cấu hình KeyValueTemplate để phát event

`KeyValueTemplate` triển khai `ApplicationEventPublisherAware` và có phương thức `setEventTypesToPublish` để chọn các loại event được phát. Trong ứng dụng Spring, template cần được quản lý như bean để nhận `ApplicationEventPublisher`; nếu tự tạo template bên ngoài container, cần cung cấp publisher một cách tường minh.

Ví dụ cấu hình một template chỉ phát hai sự kiện drop keyspace:

~~~java
import java.util.Set;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Configuration
public class KeyValueEventConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(
            KeyValueAdapter adapter,
            ApplicationEventPublisher publisher) {

        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setApplicationEventPublisher(publisher);

        Set<Class<? extends KeyValueEvent>> eventTypes = Set.of(
            KeyValueEvent.BeforeDropKeySpaceEvent.class,
            KeyValueEvent.AfterDropKeySpaceEvent.class
        );

        template.setEventTypesToPublish(eventTypes);
        return template;
    }
}
~~~

Nếu ứng dụng đã có một `KeyValueTemplate` do cấu hình repository tạo ra, hãy cấu hình đúng template đang được sử dụng. Không tạo thêm một template riêng rồi kỳ vọng repository tự động phát event qua bean mới đó.

Theo API hiện hành, `setEventTypesToPublish` nhận tập lớp event cần phát; truyền `null` hoặc tập rỗng sẽ tắt việc phát event. Nếu cần theo dõi thêm thao tác xóa từng bản ghi, bổ sung `BeforeDeleteEvent.class` và `AfterDeleteEvent.class` vào tập cấu hình.

Không nên nhầm việc có listener với việc event chắc chắn được phát. Listener có thể đã đăng ký nhưng template chưa được nối với publisher hoặc loại event đã bị loại khỏi cấu hình phát.

## 5. Thứ tự trước và sau khi xóa keyspace

Với thao tác `KeyValueTemplate.delete(Product.class)`, trình tự xử lý ở mức khái niệm như sau:

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Template as KeyValueTemplate
    participant Events as ApplicationEventPublisher
    participant Adapter as KeyValueAdapter

    App->>Template: delete(Product.class)
    Template->>Template: Phân giải keyspace
    Template->>Events: BeforeDropKeySpaceEvent
    Template->>Adapter: deleteAllOf(keyspace)
    Adapter-->>Template: Hoàn tất thao tác
    Template->>Events: AfterDropKeySpaceEvent
    Template-->>App: Kết thúc lời gọi
~~~

Sự kiện trước được phát trước lời gọi xóa keyspace trên adapter. Sự kiện sau được phát sau khi lời gọi adapter trả về. Nếu adapter ném exception trong lúc xóa, luồng xử lý có thể không đi đến bước phát sự kiện sau.

Thứ tự phát event trong lời gọi template không đồng nghĩa với thứ tự hoàn tất của mọi listener nếu ứng dụng cấu hình event multicaster chạy bất đồng bộ. Với listener đồng bộ mặc định, xử lý listener diễn ra trong luồng phát sự kiện; khi thêm executor hoặc cơ chế async, listener có thể hoàn tất sau khi thao tác lưu trữ đã tiếp tục. Nếu cần đảm bảo thứ tự cho một quy trình nghiệp vụ, hãy thiết kế cơ chế điều phối riêng thay vì phụ thuộc vào timing của listener.

## 6. Dùng BeforeDrop và AfterDrop cho công việc nào?

**BeforeDropKeySpaceEvent** phù hợp với công việc cần thực hiện khi thao tác xóa sắp bắt đầu:

- Ghi nhận keyspace và kiểu entity sẽ bị xóa.
- Gửi cảnh báo vận hành hoặc tăng metric về yêu cầu xóa.
- Chuẩn bị một bản snapshot nếu ứng dụng có cơ chế đọc và lưu dữ liệu riêng.
- Ghi lại người yêu cầu xóa nếu ngữ cảnh người dùng được truyền qua một cơ chế nghiệp vụ phù hợp.

**AfterDropKeySpaceEvent** phù hợp với công việc sau khi adapter đã hoàn tất thao tác:

- Xóa hoặc làm mới cache liên quan.
- Ghi metric về số lần xóa keyspace.
- Gửi thông báo cho thành phần khác.
- Cập nhật trạng thái điều phối của một tác vụ dọn dữ liệu.

Event chỉ mang keyspace và kiểu entity, không tự biết người dùng nào yêu cầu thao tác hoặc lý do nghiệp vụ. Nếu cần thông tin này, hãy ghi nhận ở service trước khi gọi template hoặc truyền context qua một cơ chế audit riêng.

## 7. Giới hạn: event không phải transaction hay cơ chế veto

Lifecycle event có ích để quan sát và phối hợp công việc, nhưng không thay thế các cơ chế đảm bảo dữ liệu:

- **Không tự tạo transaction:** cặp before/after không làm thao tác xóa trở thành transaction có thể rollback.
- **Không tự khôi phục dữ liệu:** AfterDrop không chứa bản sao các entity đã bị xóa.
- **Không phải cơ chế chặn nghiệp vụ:** không dùng listener như một hợp đồng veto đáng tin cậy để từ chối thao tác xóa. Nếu phải kiểm tra quyền hoặc điều kiện trước khi xóa, thực hiện trong service trước khi gọi template.
- **Không bảo đảm listener hoàn tất trước thao tác tiếp theo khi chạy async:** cần thiết kế đồng bộ hoặc xác nhận hoàn tất riêng nếu công việc hậu xử lý bắt buộc phải xong.
- **Không bảo đảm giao nhận bền vững:** application event trong bộ nhớ không tương đương message broker hoặc outbox bền vững.

Với Map-backed adapter, xóa keyspace tác động lên Map trong bộ nhớ của tiến trình. Event không biến thao tác đó thành thao tác bền vững, không lưu lịch sử tự động và không chia sẻ thông báo sang instance khác nếu chúng không cùng application event context.

Nếu yêu cầu audit không được mất, hãy ghi audit vào kho bền vững hoặc dùng outbox/message broker phù hợp. Nếu cần sao lưu trước khi xóa, thực hiện snapshot trước thao tác và xác nhận snapshot hoàn tất.

## 8. Kiểm thử sự kiện vòng đời

Có thể kiểm thử event bằng `ApplicationEvents` trong Spring Test hoặc một listener test ghi nhận các event nhận được. Ví dụ với listener đơn giản:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;

@Component
public class TestKeyspaceEventRecorder {

    private final List<String> received = new ArrayList<>();

    @EventListener
    public void onBeforeDrop(
            KeyValueEvent.BeforeDropKeySpaceEvent<?> event) {
        received.add("before:" + event.getKeyspace());
    }

    @EventListener
    public void onAfterDrop(
            KeyValueEvent.AfterDropKeySpaceEvent<?> event) {
        received.add("after:" + event.getKeyspace());
    }

    public List<String> getReceived() {
        return List.copyOf(received);
    }

    public void clear() {
        received.clear();
    }
}
~~~

Trong test, tạo dữ liệu trước, gọi `operations.delete(Product.class)`, sau đó xác nhận:

1. Listener nhận được event trước với keyspace mong đợi.
2. Listener nhận được event sau với cùng keyspace.
3. Dữ liệu trong keyspace đã bị xóa sau thao tác.
4. Xóa một ID chỉ phát cặp event delete theo ID, không nhầm thành drop keyspace.
5. Khi event type bị tắt trong cấu hình template, listener không nhận loại event đó.

Nếu dùng listener bất đồng bộ, cần đồng bộ test bằng latch hoặc cơ chế chờ có giới hạn; không dùng sleep cố định vì dễ gây test chập chờn.

## 9. Checklist triển khai

- [ ] Xác định thao tác là xóa một ID hay xóa toàn keyspace.
- [ ] Dùng `BeforeDropKeySpaceEvent` và `AfterDropKeySpaceEvent` cho thao tác xóa keyspace.
- [ ] Đọc keyspace qua `getKeyspace()` và kiểu entity qua `getSource()`.
- [ ] Bảo đảm KeyValueTemplate được nối với ApplicationEventPublisher.
- [ ] Kiểm tra `setEventTypesToPublish` có cho phép hai event cần dùng.
- [ ] Không kỳ vọng event drop chứa toàn bộ entity bị xóa.
- [ ] Thực hiện authorization và điều kiện nghiệp vụ trước khi gọi delete.
- [ ] Không coi event là transaction, veto hoặc audit bền vững.
- [ ] Kiểm thử cả thứ tự event lẫn trạng thái dữ liệu sau thao tác.
- [ ] Nếu dùng async listener, xác định cách chờ hoặc xác nhận hoàn tất.

Khi dùng đúng cặp sự kiện trước và sau khi xóa keyspace, ứng dụng có thể quan sát vòng đời thao tác lưu trữ và phối hợp các công việc liên quan. Hãy giữ phần quyết định có được phép xóa ở tầng nghiệp vụ, còn listener tập trung vào ghi nhận và xử lý các tác động phụ phù hợp.

## Tài liệu tham khảo

- [KeyValueEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.html)
- [BeforeDropKeySpaceEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.BeforeDropKeySpaceEvent.html)
- [AfterDropKeySpaceEvent API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/event/KeyValueEvent.AfterDropKeySpaceEvent.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)

