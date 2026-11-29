# Kiểm tra sự kiện vòng đời và ngoại lệ của listener

Sự kiện vòng đời giúp ứng dụng quan sát các mốc trước và sau thao tác đọc hoặc xóa trong kho khóa–giá trị. Kiểm thử cần xác nhận đúng loại event, đúng keyspace/key, đúng thứ tự so với thao tác lưu trữ và đúng hành vi khi listener ném exception. Đặc biệt, lỗi của listener sau thao tác có thể làm lời gọi service thất bại dù thao tác lưu trữ đã hoàn tất.

Trong module `SPRING_DATA_KEY_VALUE`, Repository và `KeyValueOperations` đi qua `KeyValueTemplate` tới `KeyValueAdapter`. Hợp đồng KeyValue chung không bảo đảm mọi adapter đều phát cùng một bộ lifecycle event. Vì vậy, bài này dùng application event do service phát tại ranh giới thao tác để minh họa cách kiểm thử nhất quán. Nếu adapter cụ thể có event riêng, cần bổ sung integration test theo đúng API và semantics của adapter đó.

## 1. Xác định điều cần kiểm thử

Với một thao tác đọc hoặc xóa theo key, test nên kiểm tra bốn nhóm hành vi:

| Nhóm | Câu hỏi kiểm thử |
|---|---|
| Event payload | Event có đúng operation, phase, keyspace và key không? |
| Ordering | Event `BEFORE` có xảy ra trước thao tác lưu trữ và event `AFTER` sau khi thao tác trả về bình thường không? |
| Failure | Nếu thao tác lưu trữ thất bại, `AFTER` có bị bỏ qua hoặc có phát event `FAILED` theo quy ước không? |
| Listener exception | Exception đồng bộ từ listener có truyền về caller không? Thao tác lưu trữ đã xảy ra trước exception hay chưa? |

Địa chỉ dữ liệu cần được nhận diện bằng cặp `(keyspace, key)`. Chỉ kiểm tra ID là chưa đủ nếu hai loại entity có thể dùng cùng ID trong hai keyspace khác nhau.

## 2. Định nghĩa event được kiểm thử

Ví dụ dùng một event nhỏ do ứng dụng định nghĩa:

```java
public record KeyValueOperationEvent(
        Operation operation,
        Phase phase,
        String keyspace,
        String key,
        Boolean found
) {
    public enum Operation {
        READ,
        DELETE
    }

    public enum Phase {
        BEFORE,
        AFTER
    }
}
```

`found` chỉ có ý nghĩa với thao tác đọc. Event `READ/AFTER` mang `true` nếu có entity và `false` nếu không tìm thấy. Event `BEFORE` chưa có kết quả nên để `found` là `null`. Với thao tác xóa, event `AFTER` biểu thị lời gọi xóa trả về bình thường; nó không nhất thiết chứng minh trước đó có value tồn tại.

Đây là application event. Nếu dự án sử dụng event class do adapter phát, hãy kiểm tra đúng kiểu event và payload của implementation đó; không đổi tên event minh họa thành API framework khi chưa có căn cứ.

## 3. Service phát event quanh thao tác KeyValue

Service dưới đây phát event trước và sau khi đọc hoặc xóa theo ID:

```java
import java.util.Optional;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerKeyValueService {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;
    private final ApplicationEventPublisher publisher;

    public CustomerKeyValueService(
            KeyValueOperations operations,
            ApplicationEventPublisher publisher) {
        this.operations = operations;
        this.publisher = publisher;
    }

    public Optional<Customer> findById(String id) {
        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.BEFORE,
                KEYSPACE,
                id,
                null
        ));

        Customer customer = operations.findById(
                id,
                Customer.class,
                KEYSPACE
        );

        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                customer != null
        ));

        return Optional.ofNullable(customer);
    }

    public void deleteById(String id) {
        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.DELETE,
                KeyValueOperationEvent.Phase.BEFORE,
                KEYSPACE,
                id,
                null
        ));

        operations.delete(id, KEYSPACE);

        publisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.DELETE,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                null
        ));
    }
}
```

`Customer` là entity của ứng dụng. Điểm phát event được đặt rõ trong service, nên test có thể kiểm tra thứ tự giữa publisher và `KeyValueOperations`. Nếu ứng dụng chỉ thao tác qua Repository, có thể áp dụng cùng cách kiểm thử ở service bao quanh Repository.

## 4. Unit test xác nhận event trước và sau khi đọc

Dùng JUnit 5, Mockito và AssertJ để mock `KeyValueOperations` cùng `ApplicationEventPublisher`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;

class CustomerKeyValueServiceTest {

    private KeyValueOperations operations;
    private ApplicationEventPublisher publisher;
    private CustomerKeyValueService service;

    @BeforeEach
    void setUp() {
        operations = mock(KeyValueOperations.class);
        publisher = mock(ApplicationEventPublisher.class);
        service = new CustomerKeyValueService(operations, publisher);
    }

    @Test
    void publishesBeforeAndAfterWhenCustomerIsFound() {
        Customer customer = new Customer("C-100", "Linh");
        when(operations.findById("C-100", Customer.class, "customers"))
                .thenReturn(customer);

        assertThat(service.findById("C-100")).contains(customer);

        ArgumentCaptor<KeyValueOperationEvent> captor =
                ArgumentCaptor.forClass(KeyValueOperationEvent.class);
        verify(publisher, times(2)).publishEvent(captor.capture());

        List<KeyValueOperationEvent> events = captor.getAllValues();
        assertThat(events)
                .extracting(KeyValueOperationEvent::phase)
                .containsExactly(
                        KeyValueOperationEvent.Phase.BEFORE,
                        KeyValueOperationEvent.Phase.AFTER
                );
        assertThat(events).allSatisfy(event -> {
            assertThat(event.operation())
                    .isEqualTo(KeyValueOperationEvent.Operation.READ);
            assertThat(event.keyspace()).isEqualTo("customers");
            assertThat(event.key()).isEqualTo("C-100");
        });
        assertThat(events.get(0).found()).isNull();
        assertThat(events.get(1).found()).isTrue();

        InOrder order = inOrder(publisher, operations);
        order.verify(publisher).publishEvent(events.get(0));
        order.verify(operations).findById("C-100", Customer.class, "customers");
        order.verify(publisher).publishEvent(events.get(1));
    }
}
```

Test xác minh cả payload lẫn thứ tự: `BEFORE` được phát trước `findById`, còn `AFTER` được phát sau khi thao tác đọc trả về. Mock giúp test service độc lập với backend, nhưng chưa kiểm tra listener Spring thật hoặc hành vi của adapter.

## 5. Kiểm tra trường hợp không tìm thấy entity

Không tìm thấy dữ liệu là kết quả đọc hợp lệ, không phải exception của listener hoặc backend. Test cần xác nhận service trả `Optional.empty()` và event sau đọc mang `found=false`:

```java
@Test
void publishesReadAfterWithFoundFalseWhenKeyDoesNotExist() {
    when(operations.findById("C-404", Customer.class, "customers"))
            .thenReturn(null);

    assertThat(service.findById("C-404")).isEmpty();

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher, times(2)).publishEvent(captor.capture());

    assertThat(captor.getAllValues().get(1).phase())
            .isEqualTo(KeyValueOperationEvent.Phase.AFTER);
    assertThat(captor.getAllValues().get(1).found()).isFalse();
}
```

Test này ngăn việc nhầm lẫn giữa cache/data miss với lỗi đọc. Nếu backend ném exception, service phải đi theo nhánh lỗi riêng.

## 6. Kiểm tra khi thao tác lưu trữ thất bại

Nếu `findById` ném exception, service trong ví dụ chưa tới dòng phát `READ/AFTER`. Có thể xác minh điều đó:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void doesNotPublishReadAfterWhenStorageReadFails() {
    when(operations.findById("C-100", Customer.class, "customers"))
            .thenThrow(new IllegalStateException("storage unavailable"));

    assertThatThrownBy(() -> service.findById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("storage unavailable");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher).publishEvent(captor.capture());
    assertThat(captor.getValue().phase())
            .isEqualTo(KeyValueOperationEvent.Phase.BEFORE);
}
```

Nếu ứng dụng cần ghi nhận lỗi một cách tường minh, có thể mở rộng event model với phase `FAILED` và phát event trong `catch`. Khi đó test phải xác nhận `FAILED` chứa loại lỗi hoặc correlation ID cần thiết, đồng thời exception gốc vẫn được ném lên caller. Không nên dùng `AFTER` để biểu thị cả thành công lẫn thất bại vì listener sẽ không phân biệt được hai trạng thái.

## 7. Kiểm tra event trước và sau khi xóa

Đối với thao tác xóa, cần xác minh event `DELETE/BEFORE` được phát trước `operations.delete`, và `DELETE/AFTER` chỉ được phát khi lời gọi xóa trả về bình thường.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

@Test
void publishesDeleteEventsInOrder() {
    service.deleteById("C-100");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher, times(2)).publishEvent(captor.capture());

    assertThat(captor.getAllValues())
            .extracting(KeyValueOperationEvent::phase)
            .containsExactly(
                    KeyValueOperationEvent.Phase.BEFORE,
                    KeyValueOperationEvent.Phase.AFTER
            );

    InOrder order = inOrder(publisher, operations);
    order.verify(publisher).publishEvent(captor.getAllValues().get(0));
    order.verify(operations).delete("C-100", "customers");
    order.verify(publisher).publishEvent(captor.getAllValues().get(1));
}

@Test
void doesNotPublishDeleteAfterWhenStorageDeleteFails() {
    doThrow(new IllegalStateException("delete failed"))
            .when(operations).delete("C-100", "customers");

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("delete failed");

    ArgumentCaptor<KeyValueOperationEvent> captor =
            ArgumentCaptor.forClass(KeyValueOperationEvent.class);
    verify(publisher).publishEvent(captor.capture());
    assertThat(captor.getValue().phase())
            .isEqualTo(KeyValueOperationEvent.Phase.BEFORE);
}
```

Trong test xóa, không nên khẳng định `DELETE/AFTER` có nghĩa chắc chắn một bản ghi đã bị xóa. Nếu API adapter không trả về thông tin key có tồn tại trước đó, event chỉ có thể khẳng định thao tác xóa đã trả về bình thường.

## 8. Kiểm tra listener đồng bộ bằng Spring ApplicationContext

Mock publisher xác minh service phát event, nhưng không kiểm tra cơ chế dispatch tới `@EventListener`. Có thể tạo một ApplicationContext nhỏ trong test để xác nhận listener thực sự nhận event:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.context.event.EventListener;

static class RecordingListener {

    private final List<KeyValueOperationEvent> received =
            new CopyOnWriteArrayList<>();

    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        received.add(event);
    }

    List<KeyValueOperationEvent> received() {
        return List.copyOf(received);
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class KeyValueEventListenerIntegrationTest {

    @Test
    void dispatchesEventToRegisteredListener() {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(RecordingListener.class)) {
            RecordingListener listener = context.getBean(RecordingListener.class);
            KeyValueOperationEvent event = new KeyValueOperationEvent(
                    KeyValueOperationEvent.Operation.READ,
                    KeyValueOperationEvent.Phase.AFTER,
                    "customers",
                    "C-100",
                    true
            );

            context.publishEvent(event);

            assertThat(listener.received()).containsExactly(event);
        }
    }
}
```

Với cấu hình mặc định, Spring application event listener được gọi đồng bộ trong luồng phát event. Test context này xác minh việc đăng ký và dispatch listener. Nó chưa xác minh thao tác `KeyValueAdapter`; integration test repository/template cần được thực hiện riêng.

## 9. Kiểm tra exception của listener đồng bộ

Nếu listener đồng bộ ném unchecked exception và event multicaster không cấu hình `ErrorHandler` để xử lý riêng, exception có thể truyền ngược từ `publishEvent` về caller.

```java
import org.springframework.context.event.EventListener;

static class ThrowingListener {

    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        throw new IllegalStateException("audit listener failed");
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class ListenerExceptionTest {

    @Test
    void propagatesSynchronousListenerExceptionWithDefaultMulticaster() {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(ThrowingListener.class)) {
            KeyValueOperationEvent event = new KeyValueOperationEvent(
                    KeyValueOperationEvent.Operation.DELETE,
                    KeyValueOperationEvent.Phase.AFTER,
                    "customers",
                    "C-100",
                    null
            );

            assertThatThrownBy(() -> context.publishEvent(event))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("audit listener failed");
        }
    }
}
```

Test này mô tả hành vi với multicaster mặc định và listener đồng bộ. Nếu ứng dụng cấu hình `ErrorHandler`, executor hoặc event multicaster riêng, cần kiểm thử lại vì exception có thể được ghi nhận, chuyển hướng hoặc không truyền về caller theo cách trên.

## 10. Listener lỗi sau thao tác không rollback dữ liệu

Đây là trường hợp cần test rõ nhất. Giả sử service đã gọi `operations.delete` thành công rồi mới phát `DELETE/AFTER`. Listener ném exception có thể khiến `service.deleteById` ném lỗi về caller, nhưng lời gọi xóa đã xảy ra.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;

@Test
void afterListenerFailureDoesNotUndoCompletedDelete() {
    doAnswer(invocation -> {
        KeyValueOperationEvent event = invocation.getArgument(0);
        if (event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            throw new IllegalStateException("after listener failed");
        }
        return null;
    }).when(publisher).publishEvent(any(KeyValueOperationEvent.class));

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("after listener failed");

    verify(operations).delete("C-100", "customers");
}
```

Mock test xác nhận thứ tự gọi: xóa đã được yêu cầu trước khi publisher ném lỗi ở event `AFTER`. Với backend thật, integration test nên đọc lại key sau lời gọi để xác nhận trạng thái đã thay đổi như mong đợi.

Tương tự, nếu listener ném exception ở `BEFORE` và publisher chạy đồng bộ, service sẽ dừng trước khi gọi adapter:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void beforeListenerFailurePreventsStorageOperation() {
    doAnswer(invocation -> {
        KeyValueOperationEvent event = invocation.getArgument(0);
        if (event.phase() == KeyValueOperationEvent.Phase.BEFORE) {
            throw new IllegalStateException("before listener failed");
        }
        return null;
    }).when(publisher).publishEvent(any(KeyValueOperationEvent.class));

    assertThatThrownBy(() -> service.deleteById("C-100"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("before listener failed");

    verifyNoInteractions(operations);
}
```

Đây là hệ quả của listener đồng bộ và exception propagation. Không nên dựa vào event listener như cơ chế authorization chính; kiểm tra quyền cần được thể hiện rõ trong service/security layer.

Không nên diễn giải exception của listener sau xóa thành “xóa thất bại”. Có thể cần tách lỗi lưu trữ và lỗi xử lý hậu sự kiện thành hai kết quả riêng, hoặc dùng outbox/broker bền vững nếu hậu xử lý bắt buộc phải được giao nhận.

## 11. Kiểm tra listener bất đồng bộ

Khi listener dùng `@Async`, listener chạy trên executor thay vì luồng phát event. Lời gọi `publishEvent` thường không đợi listener hoàn tất; exception từ listener không thể truyền ngược về caller theo cách đồng bộ.

Ví dụ:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncAuditListener {

    @Async
    @EventListener
    public void onEvent(KeyValueOperationEvent event) {
        // Xử lý audit ở executor riêng.
    }
}
```

Ứng dụng cần bật async processing bằng `@EnableAsync` và cấu hình executor phù hợp. Với listener trả `void`, exception bất đồng bộ thường được chuyển tới `AsyncUncaughtExceptionHandler` (handler mặc định ghi log). Không nên trông đợi `ApplicationEventPublisher` trả về một `Future` từ phương thức `@EventListener`; giá trị trả về của listener event không phải cơ chế để publisher chờ hoặc thu exception bất đồng bộ.

Test async nên dùng `CountDownLatch`, future hoặc một cơ chế đồng bộ test tương đương để đợi listener chạy; không dùng `Thread.sleep` với thời gian tùy ý. Nếu cần xác nhận lỗi, cấu hình `AsyncUncaughtExceptionHandler` thu exception vào một collector thread-safe và chờ tín hiệu hoàn tất. Cần kiểm tra thêm hành vi khi executor đầy, bị shutdown hoặc từ chối task.

Async listener không phù hợp làm cơ chế chặn thao tác trước khi đọc/xóa vì publisher không chờ listener kiểm tra xong. Nếu cần quyết định cho phép hay từ chối thao tác, thực hiện validation/authorization đồng bộ trong service.

## 12. Kiểm tra `@TransactionalEventListener` khi có transaction

Nếu backend và transaction manager thực sự hỗ trợ transaction cho thao tác KeyValue, có thể dùng `@TransactionalEventListener` để chạy listener ở phase transaction phù hợp, ví dụ `AFTER_COMMIT`.

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class CustomerAfterCommitListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(KeyValueOperationEvent event) {
        // Chạy sau khi transaction chứa event commit thành công.
    }
}
```

Các điểm cần kiểm thử:

- Event được phát trong transaction đang hoạt động.
- Listener `AFTER_COMMIT` chạy sau commit thành công.
- Nếu transaction rollback, listener `AFTER_COMMIT` không chạy.
- Nếu không có transaction, listener transactional mặc định không chạy trừ khi bật `fallbackExecution`.
- Transaction manager và adapter phải thực sự tham gia cùng transaction; chỉ thêm `@Transactional` không tạo ra transaction cho Map adapter.

Test các phase transaction phải dùng transaction manager thật của cấu hình đang kiểm tra và xác minh trạng thái backend sau commit/rollback. Không dùng mock publisher để kết luận về transaction semantics.

## 13. Kiểm thử listener không làm lộ dữ liệu và không gây vòng lặp

Listener thường phục vụ audit, metrics hoặc cache invalidation. Test nên xác nhận payload chỉ chứa thông tin cần thiết:

- Có operation, phase, keyspace và key/correlation ID cần thiết.
- Không gửi toàn bộ entity hoặc trường nhạy cảm nếu listener không cần.
- Listener không gọi lại cùng service theo cách phát event vô hạn.
- Listener xử lý được event không liên quan hoặc bỏ qua loại event ngoài phạm vi.
- Listener không giữ tham chiếu tới entity mutable nếu chỉ cần dữ liệu tại thời điểm phát.

Nếu listener cần gọi lại Repository, nên dùng event riêng cho kết quả hậu xử lý hoặc đánh dấu nguồn phát để tránh recursion. Với cache invalidation, thường chỉ cần keyspace/key; không cần load lại toàn entity.

## 14. Ma trận test tối thiểu

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Đọc key tồn tại | `READ/BEFORE` → thao tác đọc → `READ/AFTER(found=true)` |
| Đọc key không tồn tại | `READ/BEFORE` → thao tác đọc → `READ/AFTER(found=false)` |
| Đọc phát sinh lỗi | Có `BEFORE`; không có `AFTER` nếu không định nghĩa `FAILED` |
| Xóa thành công | `DELETE/BEFORE` → thao tác xóa → `DELETE/AFTER` |
| Xóa phát sinh lỗi | Có `BEFORE`; không có `AFTER` |
| Listener đồng bộ lỗi ở `BEFORE` | Thao tác lưu trữ chưa được gọi nếu exception truyền ra |
| Listener đồng bộ lỗi ở `AFTER` | Thao tác lưu trữ đã được gọi; exception listener có thể truyền về caller |
| Listener async lỗi | Publisher không nhận exception theo đường đồng bộ; lỗi đi qua async handler/future |
| Listener transactional | Chạy đúng phase commit/rollback khi có transaction hỗ trợ |
| Adapter có event riêng | Payload và ordering đúng theo implementation adapter cụ thể |

## 15. Ghi nhớ

- Kiểm thử event cần xác minh payload, thứ tự, kết quả thao tác và hành vi lỗi.
- Với application event, đặt publisher ở ranh giới service giúp test rõ quan hệ giữa `BEFORE`, thao tác `KeyValueOperations` và `AFTER`.
- Không tìm thấy key là kết quả đọc hợp lệ; phân biệt `found=false` với exception backend.
- Nếu thao tác lưu trữ ném exception, event `AFTER` không tự xuất hiện trừ khi service định nghĩa và phát phase lỗi riêng.
- Listener đồng bộ có thể làm `publishEvent` ném exception; listener `AFTER` lỗi không tự rollback thao tác đã hoàn tất.
- Listener `@Async` chạy ngoài luồng publisher; kiểm thử bằng latch/future và quan sát exception qua async handler.
- `@TransactionalEventListener` cần transaction đang hoạt động và tài nguyên tham gia transaction thực sự; test bằng cấu hình transaction thật.
- Test mock publisher xác minh logic service; test ApplicationContext xác minh dispatch listener; integration test adapter xác minh trạng thái lưu trữ.
- Không mặc định mọi KeyValue adapter phát cùng lifecycle events. Test event riêng của adapter theo API và phiên bản cụ thể.

