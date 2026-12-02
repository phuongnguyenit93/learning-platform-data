# Sự kiện trước và sau khi chèn hoặc cập nhật đối tượng

Spring Data KeyValue có thể phát các application event quanh thao tác ghi dữ liệu. Với thao tác chèn, nhóm event gồm `BeforeInsertEvent` và `AfterInsertEvent`; với thao tác cập nhật, nhóm event gồm `BeforeUpdateEvent` và `AfterUpdateEvent`. Listener có thể dùng các sự kiện này để quan sát hoặc thực hiện xử lý phụ trợ khi một entity được đưa vào hoặc thay đổi trong key-value store.

Điểm quan trọng là hiểu đúng thời điểm event được phát. Event `Before...` được phát trước thao tác ghi của adapter; event `After...` được phát sau khi thao tác tương ứng hoàn tất theo luồng của template. Điều đó không tự tạo transaction, không bảo đảm dữ liệu Map đã được ghi bền vững và cũng không có nghĩa listener sau ghi là một cơ chế commit hook cho mọi backend.

## 1. Các event insert và update

Spring Data KeyValue cung cấp các event theo cặp trước/sau:

| Thao tác | Event trước | Event sau | Thời điểm sử dụng |
|---|---|---|---|
| Chèn entity | `BeforeInsertEvent` | `AfterInsertEvent` | Quan sát hoặc xử lý quanh thao tác insert. |
| Cập nhật entity | `BeforeUpdateEvent` | `AfterUpdateEvent` | Quan sát hoặc xử lý quanh thao tác update. |

Các lớp event thuộc package `org.springframework.data.keyvalue.core.event`. Chúng là Spring application event được phát trong quá trình `KeyValueTemplate` thực hiện thao tác. Event mang ngữ cảnh của thao tác và entity; accessor cụ thể nên được đối chiếu với Javadoc của phiên bản Spring Data đang dùng.

Không nên nhầm nhóm event này với event của module Spring Data khác. Ví dụ, MongoDB có các event riêng liên quan đến convert/save, còn JPA có lifecycle callback theo entity manager. Tên và thời điểm event phụ thuộc module dữ liệu.

## 2. Trình tự phát event khi insert

Khi ứng dụng gọi thao tác insert qua `KeyValueOperations` hoặc `KeyValueTemplate`, luồng khái niệm như sau:

```mermaid
sequenceDiagram
    participant App as Service
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event listener
    participant A as KeyValueAdapter
    App->>T: insert(entity)
    T->>P: BeforeInsertEvent
    P->>L: dispatch event
    L-->>P: listener hoàn tất
    T->>A: ghi entry vào keyspace
    A-->>T: thao tác insert hoàn tất
    T->>P: AfterInsertEvent
    P->>L: dispatch event
    L-->>P: listener hoàn tất
    T-->>App: trả kết quả
```

Trình tự giúp phân biệt hai mục đích:

- `BeforeInsertEvent` cho phép listener quan sát dữ liệu trước khi adapter thực hiện thao tác ghi.
- `AfterInsertEvent` cho phép listener phản ứng sau khi thao tác insert đã hoàn tất theo luồng của template.

Nếu thao tác adapter thất bại, event sau insert thường không được phát vì luồng ghi chưa đi tới bước sau thao tác. Cần kiểm tra exception và hành vi của adapter thực tế; không xử lý event trước như bằng chứng rằng dữ liệu chắc chắn đã được lưu.

## 3. Trình tự phát event khi update

Với thao tác update, cặp event tương ứng là `BeforeUpdateEvent` và `AfterUpdateEvent`:

```mermaid
sequenceDiagram
    participant App as Service
    participant T as KeyValueTemplate
    participant P as ApplicationEventPublisher
    participant L as Event listener
    participant A as KeyValueAdapter
    App->>T: update(entity)
    T->>P: BeforeUpdateEvent
    P->>L: dispatch event
    L-->>P: listener hoàn tất
    T->>A: cập nhật entry
    A-->>T: thao tác update hoàn tất
    T->>P: AfterUpdateEvent
    P->>L: dispatch event
    L-->>P: listener hoàn tất
    T-->>App: trả kết quả
```

`BeforeUpdateEvent` phù hợp cho logic quan sát hoặc chuẩn bị trước khi ghi. `AfterUpdateEvent` phù hợp cho các phản ứng sau khi adapter hoàn tất cập nhật, chẳng hạn ghi log, phát tín hiệu nội bộ hoặc cập nhật một read model phụ nếu kiến trúc cho phép.

Không dùng event update để giả định backend đã commit một transaction phân tán hoặc đã đồng bộ dữ liệu tới mọi replica. Ý nghĩa chính xác của “after” là sau thao tác mà template vừa thực hiện; durability và consistency là đặc tính của adapter/backend.

## 4. Đăng ký listener bằng @EventListener

Trong ứng dụng Spring, có thể đăng ký một bean listener bằng `@Component` và các phương thức `@EventListener`:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import org.springframework.data.keyvalue.core.event.AfterInsertEvent;
import org.springframework.data.keyvalue.core.event.AfterUpdateEvent;
import org.springframework.data.keyvalue.core.event.BeforeInsertEvent;
import org.springframework.data.keyvalue.core.event.BeforeUpdateEvent;

@Component
public class PersonKeyValueEventListener {

    @EventListener
    public void beforeInsert(BeforeInsertEvent event) {
        // Quan sát thao tác trước khi insert.
    }

    @EventListener
    public void afterInsert(AfterInsertEvent event) {
        // Phản ứng sau khi insert hoàn tất.
    }

    @EventListener
    public void beforeUpdate(BeforeUpdateEvent event) {
        // Quan sát thao tác trước khi update.
    }

    @EventListener
    public void afterUpdate(AfterUpdateEvent event) {
        // Phản ứng sau khi update hoàn tất.
    }
}
```

Spring đăng ký các phương thức listener trên bean và dispatch event theo kiểu tham số. Ví dụ chỉ minh họa cách đăng ký listener; phần thân cần được thay bằng logic thực tế và accessor event phù hợp với phiên bản thư viện đang dùng.

Có thể dùng một listener cho một event cụ thể hoặc một phương thức nhận kiểu cha nếu API event cho phép. Nên giữ handler nhỏ, có tên thể hiện rõ giai đoạn và tránh gộp nhiều thao tác nghiệp vụ không liên quan vào cùng listener.

## 5. Đảm bảo template được Spring quản lý

Event được phát thông qua `ApplicationEventPublisher`. Trong ứng dụng Spring, template cần được tạo và quản lý như một bean trong `ApplicationContext` để cơ chế publisher được kết nối.

Ví dụ cấu hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Khi Spring tạo bean `KeyValueTemplate`, container có thể áp dụng các callback nhận biết application context/publisher mà template hỗ trợ. Listener `@Component` cũng được đăng ký trong cùng context.

Nếu tự tạo template bằng `new KeyValueTemplate(...)` trong service hoặc test và không kết nối publisher, không nên mặc định các application event sẽ được phát tới listener của context. Hãy inject bean template được cấu hình trong context hoặc cấu hình publisher đúng theo API của phiên bản.

## 6. Gọi insert và update trực tiếp

Khi cần thể hiện rõ thao tác nào đang diễn ra, có thể gọi API của `KeyValueOperations`:

```java
operations.insert(person);

person.setLastname("Stark");
operations.update(person);
```

Lần gọi đầu phát cặp event insert; lần gọi sau phát cặp event update theo thao tác template. Đây là cách minh họa rõ nhất để quan sát sự khác nhau giữa hai nhóm event.

Trong ứng dụng dùng repository, thao tác `save(entity)` có thể được repository triển khai bằng insert hoặc update tùy cách xác định entity mới/cũ và implementation của module. Do đó, không nên suy luận event chỉ từ tên `save`. Nếu cần bảo đảm một nhánh event cụ thể, hãy hiểu quy tắc xác định trạng thái mới của entity trong phiên bản Spring Data đang dùng hoặc gọi thao tác template rõ ràng.

## 7. Listener nên làm gì?

Lifecycle event phù hợp cho các tác vụ phụ trợ có ranh giới rõ ràng:

- Ghi log thao tác insert/update với thông tin cần thiết.
- Thu thập metric về số lần ghi hoặc thời gian xử lý.
- Quan sát thay đổi để cập nhật một read model phụ trong cùng ứng dụng.
- Kiểm tra quy tắc kỹ thuật trước khi ghi nếu event và API cho phép xử lý phù hợp.
- Phát tín hiệu nội bộ cho thành phần khác sau khi thao tác hoàn tất.

Tuy nhiên, không nên dồn toàn bộ nghiệp vụ vào listener. Một listener khó nhìn thấy trong luồng service có thể làm side effect trở nên khó truy vết. Những quy tắc bắt buộc quyết định thao tác có được phép hay không thường nên nằm trong service/domain layer hoặc cơ chế validation rõ ràng.

### 7.1. Tránh gọi lại cùng template gây vòng lặp

Nếu listener nhận `AfterInsertEvent` rồi lại gọi `insert` trên cùng loại entity, thao tác mới có thể phát một `BeforeInsertEvent` và `AfterInsertEvent` khác, dẫn tới vòng lặp hoặc tạo thêm dữ liệu ngoài ý muốn.

Ví dụ không nên làm:

```java
@EventListener
public void afterInsert(AfterInsertEvent event) {
    // Không gọi insert cùng entity một cách vô điều kiện ở đây.
    // Có thể kích hoạt chuỗi event lặp lại.
}
```

Nếu cần tạo dữ liệu phụ, hãy xác định rõ điều kiện, idempotency key và giới hạn event được xử lý. Tốt hơn nữa, điều phối thao tác phụ trong service hoặc một handler chuyên biệt có kiểm soát vòng lặp.

### 7.2. Giữ listener ngắn và idempotent

Một event có thể được phát lại trong một số kiến trúc hoặc quy trình retry ở tầng ứng dụng. Nếu listener tạo side effect bên ngoài như gửi thông báo hoặc gọi dịch vụ khác, cần thiết kế để xử lý lặp an toàn.

Nên:

- Dùng ID entity và loại thao tác làm dữ liệu nhận diện sự kiện.
- Tránh gửi thông báo không thể thu hồi chỉ vì một thao tác ghi thử nghiệm.
- Đưa công việc nặng sang queue/worker khi cần, với cơ chế retry và deduplication rõ ràng.
- Ghi log lỗi listener cùng ID thao tác để có thể điều tra.

## 8. Đồng bộ, bất đồng bộ và exception của listener

`ApplicationEventPublisher` chuyển event tới event multicaster của Spring. Với `SimpleApplicationEventMulticaster` mặc định không cấu hình executor, listener thường được gọi đồng bộ trên thread phát event. Nếu ứng dụng cấu hình executor hoặc dùng `@Async`, thời điểm hoàn tất listener và cách exception được truyền đi có thể thay đổi.

Điều này tạo ra hai điểm cần lưu ý:

1. **Listener đồng bộ:** thời gian xử lý listener có thể nằm trong thời gian gọi insert/update. Nếu listener ném exception, exception có thể truyền ngược qua luồng publish; với event sau ghi, dữ liệu có thể đã được adapter cập nhật trước khi listener thất bại.
2. **Listener bất đồng bộ:** thao tác ghi có thể trả về trước khi listener hoàn tất. Lỗi trong listener không nhất thiết được trả về cho caller ban đầu; cần cơ chế xử lý lỗi, retry và quan sát riêng.

Không giả định mọi listener đều chạy async chỉ vì chúng là event. Hãy kiểm tra cấu hình multicaster và `@Async` của ứng dụng. Nếu listener thực hiện side effect quan trọng, cần xác định rõ điều gì xảy ra khi listener lỗi và ai chịu trách nhiệm retry.

## 9. Event không thay thế transaction hoặc durability

Sự kiện `AfterInsertEvent` và `AfterUpdateEvent` chỉ cho biết thao tác template tương ứng đã đi qua bước ghi adapter. Chúng không tự bảo đảm:

- Dữ liệu đã được commit trong transaction.
- Dữ liệu đã được flush xuống đĩa.
- Dữ liệu đã được replicate tới mọi node.
- Một side effect bên ngoài đã được thực hiện đúng một lần.
- Thao tác có thể rollback nếu listener sau đó thất bại.

Với `MapKeyValueAdapter`, ghi dữ liệu thường chỉ làm thay đổi cấu trúc trong bộ nhớ của tiến trình. `AfterInsertEvent` được phát không làm Map trở thành kho bền vững; dữ liệu vẫn có thể mất khi tiến trình kết thúc.

Nếu ứng dụng cần phát message chỉ khi transaction database commit, hãy dùng transaction event phù hợp của Spring và một transaction manager thực sự hỗ trợ transaction đó. Nếu cần bảo đảm đồng bộ giữa ghi dữ liệu và phát message, xem xét transactional outbox hoặc cơ chế tương đương mà backend hỗ trợ. Không dùng KeyValue lifecycle event như một cam kết atomic giữa hai hệ thống.

## 10. Kiểm thử thứ tự event

Một test có thể ghi lại tên event để xác nhận thứ tự phát:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class EventRecorder {

    private final List<String> events = new ArrayList<>();

    @EventListener
    public void beforeInsert(BeforeInsertEvent event) {
        events.add("before-insert");
    }

    @EventListener
    public void afterInsert(AfterInsertEvent event) {
        events.add("after-insert");
    }

    @EventListener
    public void beforeUpdate(BeforeUpdateEvent event) {
        events.add("before-update");
    }

    @EventListener
    public void afterUpdate(AfterUpdateEvent event) {
        events.add("after-update");
    }

    List<String> recordedEvents() {
        return List.copyOf(events);
    }
}
```

Trong test tích hợp, lấy `EventRecorder` và template từ cùng application context, xóa lịch sử event trước mỗi kịch bản, sau đó gọi insert hoặc update. Với cấu hình listener đồng bộ mặc định, có thể xác nhận thứ tự trước/sau trong cùng lời gọi.

Đoạn mã là khung minh họa. Trong test chạy song song hoặc listener async, `ArrayList` không phù hợp làm recorder dùng chung; hãy dùng cấu trúc thread-safe, đồng bộ hóa hoặc chờ điều kiện hoàn tất. Cũng cần bảo đảm test thật sự đi qua `KeyValueTemplate` phát event, không thao tác trực tiếp với adapter.

Các kịch bản nên kiểm tra:

1. Insert thành công phát `BeforeInsertEvent` trước `AfterInsertEvent`.
2. Update thành công phát `BeforeUpdateEvent` trước `AfterUpdateEvent`.
3. Adapter ném lỗi trong thao tác ghi: xác minh event trước đã phát và event sau không xuất hiện theo luồng thực tế.
4. Listener sau ghi ném lỗi: xác minh trạng thái dữ liệu và exception mà caller nhận được.
5. Listener async: xác minh cách chờ, retry và quan sát lỗi.

## 11. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không thấy event | Template không được kết nối publisher hoặc thao tác không đi qua template | Dùng bean Spring-managed và kiểm tra luồng gọi. |
| Nhầm event insert với update | Không phân biệt thao tác template thực tế hoặc cách repository xác định entity mới | Kiểm tra nhánh insert/update trong phiên bản đang dùng. |
| Event sau không xuất hiện | Adapter ghi lỗi hoặc luồng không tới bước phát event sau | Đọc exception và kiểm tra kết quả adapter. |
| Listener làm thao tác ghi chậm | Listener đồng bộ thực hiện công việc nặng | Giữ listener ngắn hoặc chuyển việc nặng sang xử lý async có kiểm soát. |
| Listener tạo vòng lặp | Listener gọi lại insert/update gây phát event mới | Dùng điều kiện, idempotency và tránh re-enter vô hạn. |
| Caller nhận lỗi sau khi dữ liệu đã thay đổi | Listener đồng bộ sau ghi ném exception | Thiết kế side effect và xử lý lỗi riêng; không giả định rollback. |
| Nhầm after event với commit | Event sau thao tác không đồng nghĩa transaction commit/durable write | Dùng transaction-aware mechanism hoặc outbox khi cần. |

## 12. Bài tập và checklist

**Bài 1 — Quan sát insert:** tạo listener cho `BeforeInsertEvent` và `AfterInsertEvent`; lưu một Person qua template và ghi lại thứ tự event.

**Bài 2 — Quan sát update:** cập nhật Person đã tồn tại; xác nhận cặp `BeforeUpdateEvent` và `AfterUpdateEvent` được phát.

**Bài 3 — So sánh repository save:** gọi `repository.save` với entity mới và entity đã tồn tại; quan sát event nào xuất hiện trong phiên bản/configuration đang dùng.

**Bài 4 — Listener lỗi:** tạo listener sau insert ném exception có chủ đích trong môi trường test; xác minh thao tác ghi đã thay đổi dữ liệu hay chưa và caller nhận lỗi thế nào.

**Bài 5 — Async listener:** cấu hình listener bất đồng bộ, đo thời gian trả về của insert/update và thiết kế cách quan sát lỗi listener.

**Bài 6 — Độ bền:** chạy với Map adapter, nhận `AfterInsertEvent`, sau đó đóng và tạo context mới. Xác minh event không làm dữ liệu trong Map trở nên bền vững.

- [ ] Tôi phân biệt được `BeforeInsertEvent` và `AfterInsertEvent`.
- [ ] Tôi phân biệt được `BeforeUpdateEvent` và `AfterUpdateEvent`.
- [ ] Tôi biết event được phát quanh thao tác adapter của template.
- [ ] Tôi đăng ký được listener bằng `@EventListener`.
- [ ] Tôi hiểu repository `save` có thể chọn insert/update theo trạng thái entity.
- [ ] Tôi kiểm tra được listener đồng bộ và bất đồng bộ.
- [ ] Tôi không dùng lifecycle event thay cho transaction commit hoặc durability.
- [ ] Tôi thiết kế listener ngắn, có kiểm soát lỗi và idempotency.

Lifecycle event giúp quan sát và mở rộng luồng ghi của Spring Data KeyValue. Hãy dùng event trước để xử lý những việc cần xảy ra trước thao tác adapter, event sau để phản ứng khi thao tác template hoàn tất, và luôn xác minh hành vi trên phiên bản cùng adapter thực tế. Transaction, độ bền dữ liệu và side effect liên hệ nhiều hệ thống cần cơ chế riêng; bản thân cặp event trước/sau không cung cấp các bảo đảm đó.
