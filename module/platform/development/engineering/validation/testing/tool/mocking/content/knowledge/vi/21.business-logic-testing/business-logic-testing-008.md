# Kiểm thử tính lặp an toàn bằng fake có trạng thái hoặc bằng tương tác phù hợp

## Mục tiêu học tập

Trong ứng dụng thật, một yêu cầu có thể được gửi **nhiều lần**: người dùng nhấn nút hai lần, HTTP client tự retry khi timeout, hoặc message broker phát lại thông điệp chưa được xác nhận. Với các thao tác như trừ tiền, tạo đơn hàng hay gửi hóa đơn, chạy lại một yêu cầu đã xử lý có thể gây tác dụng phụ nghiêm trọng.

Trong chương **Kiểm thử nghiệp vụ** của module thực hành test double và Mockito, bài này tập trung vào **tính lặp an toàn (*idempotency*)**. Bạn sẽ:

- Diễn đạt chính xác hợp đồng: lặp lại **cùng yêu cầu/cùng khóa** không tạo thêm tác dụng phụ, trong khi yêu cầu mới vẫn được xử lý.
- Phân biệt **mock** chỉ trả phản hồi đã stub với **fake có trạng thái** mô phỏng một phần hành vi lưu trữ hoặc số dư.
- Viết test JUnit 5 kết hợp fake repository, Mockito mock cho gateway và `verify(..., times(1))` tại ranh giới có side effect.
- Kiểm tra cả kết quả trả về, trạng thái sau nhiều lần gọi, đối số và **số lần** thực thi nghiệp vụ.
- Phát hiện lỗi khi một khóa idempotency được tái sử dụng với **payload khác**, hoặc khi hai khóa khác nhau bị gộp nhầm.
- Hiểu vì sao test tuần tự bằng fake/mock **không chứng minh** tính an toàn đồng thời, độ bền lưu trữ, transaction, retry sau crash hoặc side effect ở dịch vụ ngoài.
- Tránh over-verification khiến test vỡ khi refactor nhưng không làm thay đổi hợp đồng nghiệp vụ.

## 1. “Lặp an toàn” nghĩa là gì?

Một thao tác là *idempotent* theo một phạm vi xác định nếu thực hiện lại cùng yêu cầu không làm thay đổi trạng thái nghiệp vụ thêm lần nữa sau lần xử lý thành công đầu tiên.

Ví dụ: API trừ 20.000 đồng với `requestKey="REQ-7"`.

| Lời gọi | Khóa | Nội dung | Hành vi mong đợi |
|---|---|---|---|
| Lần đầu | `REQ-7` | Trừ 20.000 từ `ACC-1` | Thực hiện trừ tiền một lần, ghi kết quả |
| Phát lại | `REQ-7` | Cùng tài khoản, cùng số tiền | Trả kết quả đã ghi; **không trừ lần thứ hai** |
| Trùng khóa, khác nội dung | `REQ-7` | Trừ 30.000 từ `ACC-1` | Từ chối xung đột, không trừ thêm |
| Yêu cầu mới | `REQ-8` | Trừ 20.000 từ `ACC-1` | Xử lý một lần riêng biệt |

Định nghĩa cần đủ chặt nhưng không quá cứng: tính idempotent chủ yếu nói về **tác dụng nghiệp vụ**, không bắt buộc mọi byte của HTTP response hoặc timestamp quan sát được phải giống hệt nhau. Trong ví dụ này, hợp đồng của ứng dụng còn yêu cầu **trả lại receipt đã lưu** cho cùng khóa và payload; đó là quy tắc cụ thể sẽ được test.

### Phân biệt với các khái niệm gần giống

- **Retry** là *hành động thử lại*. Retry không tự bảo đảm an toàn; nó chỉ an toàn khi thao tác được thiết kế idempotent hoặc có cơ chế kiểm soát trùng lặp tương ứng.
- **Exactly once** ở phạm vi toàn hệ thống là một tuyên bố mạnh, đặc biệt khi có mạng, database và message broker. Unit test không thể chứng minh điều đó chỉ bằng `verify(times(1))`.
- **At-least-once delivery** có thể đưa cùng thông điệp đến nhiều lần; consumer cần chống tác dụng phụ trùng lặp theo khóa thích hợp.
- **Deduplication** theo khóa thường là một kỹ thuật triển khai idempotency, nhưng phải xét khóa, payload, vòng đời lưu giữ và khả năng cạnh tranh đồng thời.

> Một phép thử “gọi hai lần và assert kết quả bằng nhau” **chưa đủ**. Service có thể trừ tiền hai lần nhưng vẫn trả cùng chuỗi `"OK"`. Test cần quan sát được **tác dụng phụ có quan trọng hay không**.

## 2. Chọn test double theo hành vi cần quan sát

Trong Mockito, các test double phục vụ các mục đích khác nhau:

| Test double | Đặc trưng | Giá trị khi test idempotency |
|---|---|---|
| **Mock** | Ghi nhận lời gọi; có thể được stub bằng `when(...)` | `verify(gateway, times(1)).debit(...)` phát hiện gửi lệnh trừ tiền lặp |
| **Stub** | Cung cấp một phản hồi xác định | Trả mã giao dịch; **tự nó không đếm tác dụng phụ** |
| **Fake có trạng thái** | Cài đặt rút gọn nhưng có lưu dữ liệu/thay đổi trạng thái | Kiểm tra số dư, số bản ghi và kết quả được nhớ qua nhiều lời gọi |
| **Spy** | Bọc đối tượng thật, mặc định gọi logic thật | Chỉ dùng khi cần; có nguy cơ chạy I/O hoặc tác dụng phụ thật |

Với một service dùng repository để lưu kết quả theo khóa:

- **Fake repository** giúp test quan sát có bao nhiêu kết quả đã được ghi sau khi gọi nhiều lần.
- **Mock gateway** giúp test xác minh chính xác bao nhiêu lệnh trừ tiền được yêu cầu và các đối số nào được gửi.
- **Mock publisher** giúp test phát hiện phát sự kiện trùng khi phát lại yêu cầu.

Đừng biến mọi phụ thuộc thành fake: fake cho một hệ thống phức tạp có thể vô tình tái triển khai logic production. Ngược lại, đừng mock mọi thứ chỉ để `thenReturn(...)`; khi cần quan sát **trạng thái sau nhiều lần gọi**, một fake đơn giản thường nói lên hợp đồng rõ hơn.

## 3. Thiết kế SUT: lưu receipt theo idempotency key

Ví dụ sau dùng Java 17+, các `record` bất biến và ba interface để tách hệ thống ngoài. Đây là mô hình đơn giản nhằm kiểm thử **các yêu cầu tuần tự**, không phải thiết kế hoàn chỉnh cho xử lý đồng thời hay crash recovery.

```java
record DebitRequest(String requestKey, String accountId, long cents) {}

record DebitReceipt(
    String requestKey, String accountId, long cents, String transactionId
) {}

interface LedgerGateway {
    // Khóa được truyền tiếp để gateway thật có thể áp dụng
    // chính sách idempotency ở ranh giới của nó.
    String debit(String requestKey, String accountId, long cents);
}

interface ReceiptRepository {
    java.util.Optional<DebitReceipt> findByKey(String key);
    void save(DebitReceipt receipt);
}

interface DebitEventPublisher {
    void publish(DebitReceipt receipt);
}
```

Service tuân theo quy tắc: **kiểm tra khóa trước, chỉ thực hiện side effect khi chưa có kết quả, rồi lưu receipt để dùng khi phát lại**.

```java
import java.util.Objects;
import java.util.Optional;

final class DebitService {
    private final LedgerGateway ledger;
    private final ReceiptRepository receipts;
    private final DebitEventPublisher events;

    DebitService(
            LedgerGateway ledger,
            ReceiptRepository receipts,
            DebitEventPublisher events) {
        this.ledger = Objects.requireNonNull(ledger);
        this.receipts = Objects.requireNonNull(receipts);
        this.events = Objects.requireNonNull(events);
    }

    DebitReceipt debit(DebitRequest request) {
        if (request == null
                || request.requestKey() == null
                || request.requestKey().isBlank()
                || request.accountId() == null
                || request.accountId().isBlank()
                || request.cents() <= 0) {
            throw new IllegalArgumentException("Invalid debit request");
        }

        Optional<DebitReceipt> previous =
            receipts.findByKey(request.requestKey());

        if (previous.isPresent()) {
            DebitReceipt stored = previous.get();
            if (!stored.accountId().equals(request.accountId())
                    || stored.cents() != request.cents()) {
                throw new IllegalArgumentException(
                    "Idempotency key reused with different payload"
                );
            }
            return stored;
        }

        String transactionId = ledger.debit(
            request.requestKey(), request.accountId(), request.cents()
        );
        DebitReceipt result = new DebitReceipt(
            request.requestKey(),
            request.accountId(),
            request.cents(),
            transactionId
        );

        receipts.save(result);
        events.publish(result);
        return result;
    }
}
```

Nhìn vào điểm quyết định nghiệp vụ: nếu `findByKey` trả lại receipt phù hợp, service **return ngay**, không gọi `ledger.debit`, không lưu bản ghi mới và không publish event lần nữa. Nếu payload khác nhưng dùng cùng khóa, nó báo lỗi thay vì lặng lẽ trả về một kết quả không liên quan.

**Giới hạn đã chủ động chấp nhận:** thuật toán “đọc trước → gọi gateway → lưu” chưa an toàn trước hai request **chạy đồng thời** hoặc crash sau khi gateway đã xử lý nhưng trước khi receipt được lưu. Những tình huống đó cần thiết kế hạ tầng và integration test riêng ở phần sau.

## 4. Fake repository có trạng thái: một bản ghi cho mỗi khóa

Một fake đơn giản dùng `HashMap` lưu receipt theo `requestKey`. Nó cung cấp hành vi thật ở mức in-memory, không chỉ trả một danh sách giá trị đã stub.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryReceiptRepository implements ReceiptRepository {
    private final Map<String, DebitReceipt> byKey = new HashMap<>();

    @Override
    public Optional<DebitReceipt> findByKey(String key) {
        return Optional.ofNullable(byKey.get(key));
    }

    @Override
    public void save(DebitReceipt receipt) {
        DebitReceipt previous =
            byKey.putIfAbsent(receipt.requestKey(), receipt);
        if (previous != null) {
            throw new IllegalStateException(
                "Receipt already exists for this key"
            );
        }
    }

    // Phương thức quan sát dành cho test, không thuộc port production.
    int recordCount() {
        return byKey.size();
    }
}
```

Những điểm quan trọng của fake:

- `save` làm thay đổi bản đồ; `findByKey` trả dữ liệu **đã được lưu ở một lời gọi trước**.
- `putIfAbsent` không âm thầm ghi đè receipt có sẵn; test có thể phát hiện hành vi lưu trùng trong chuỗi gọi đơn luồng.
- `recordCount()` cho test biết có thực sự phát sinh thêm bản ghi hay không.
- Mỗi test nên tạo **một fake mới**, tránh dữ liệu của test trước bị giữ lại.
- `HashMap` và thao tác `findByKey`/`save` này **không được bảo đảm an toàn đồng thời**. Không dùng nó để suy luận về transaction hoặc unique constraint của database.

Đây là **fake**, không phải mock: nó có trạng thái và một phần logic lưu trữ thật. Nó cũng không phải database integration test: không có transaction, commit, locking, I/O hay dữ liệu bền vững sau khi process dừng.

## 5. Test chính: cùng khóa và payload không bị trừ tiền lần hai

Kết hợp **fake repository** với hai **Mockito mock** ở những ranh giới có side effect. `DebitService` vẫn là đối tượng thật.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DebitServiceIdempotencyTest {
    @Mock LedgerGateway ledger;
    @Mock DebitEventPublisher events;

    private InMemoryReceiptRepository receipts;
    private DebitService service;

    @BeforeEach
    void setUp() {
        receipts = new InMemoryReceiptRepository();
        service = new DebitService(ledger, receipts, events);
    }

    @Test
    void repeatsSameRequestWithoutRepeatingSideEffects() {
        // Given: một giao dịch được gateway giả chấp nhận.
        when(ledger.debit("REQ-7", "ACC-1", 20_000L))
            .thenReturn("TX-91");
        DebitRequest request =
            new DebitRequest("REQ-7", "ACC-1", 20_000L);

        // When: cùng yêu cầu được gửi lần đầu rồi bị phát lại.
        DebitReceipt first = service.debit(request);
        DebitReceipt replay = service.debit(request);

        // Then: kết quả nghiệp vụ vẫn ổn định.
        DebitReceipt expected =
            new DebitReceipt("REQ-7", "ACC-1", 20_000L, "TX-91");
        assertEquals(expected, first);
        assertEquals(expected, replay);

        // Then: fake chỉ giữ một receipt cho khóa ấy.
        assertEquals(1, receipts.recordCount());
        assertEquals(expected, receipts.findByKey("REQ-7").orElseThrow());

        // Then: gateway và event publisher chỉ nhận một lời gọi.
        verify(ledger, times(1))
            .debit("REQ-7", "ACC-1", 20_000L);
        verify(events, times(1)).publish(expected);

        // Không chấp nhận lời gọi side effect khác, kể cả khác đối số.
        verifyNoMoreInteractions(ledger, events);
    }
}
```

**Vì sao test này mạnh hơn kiểm tra hai kết quả bằng nhau?**

1. `assertEquals(expected, replay)` bảo vệ giá trị trả về khi phát lại.
2. `recordCount()==1` bảo vệ kết quả **lưu theo khóa** của fake.
3. `verify(ledger, times(1))` bảo vệ số lần gửi lệnh có side effect đến gateway.
4. `verify(events, times(1))` bảo vệ việc không phát sự kiện trùng ở nhánh xử lý thành công.

`times(1)` tương đương chế độ mặc định của `verify(ledger)`; viết tường minh ở đây để nhấn mạnh **số lần gọi là một phần hợp đồng**, không phải chi tiết triển khai. `times(1)` chỉ đếm các lời gọi **khớp biểu thức verify**; vì bài toán cấm mọi lệnh debit/publish bổ sung trên hai cổng này, `verifyNoMoreInteractions(ledger, events)` được dùng **có chủ đích** để bắt cả lời gọi khác đối số. Trong nhiều test khác, không cần đếm hoặc cấm mọi tương tác nội bộ.

Lưu ý: `times(1)` ở mock chỉ đếm **lời gọi khớp trên mock trong test**, chưa chứng minh gateway thật trừ tiền chính xác một lần ở môi trường có mạng/retry/crash.

## 6. Những kịch bản âm và kịch bản phân biệt khóa

Chỉ test “hai lần cùng khóa” vẫn chưa đầy đủ. Một triển khai sai có thể luôn trả receipt đầu tiên, kể cả khi nhận khóa mới. Hoặc nó cho phép thay số tiền trên một khóa cũ. Cần kiểm tra cả **xung đột payload** và **khóa khác nhau**.

### 6.1. Cùng khóa nhưng payload khác phải bị từ chối

Đặt test này vào cùng `DebitServiceIdempotencyTest` ở mục 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void rejectsKeyReusedForDifferentAmount() {
    when(ledger.debit("REQ-7", "ACC-1", 20_000L))
        .thenReturn("TX-91");

    DebitReceipt first = service.debit(
        new DebitRequest("REQ-7", "ACC-1", 20_000L)
    );

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.debit(
            new DebitRequest("REQ-7", "ACC-1", 30_000L)
        )
    );

    assertEquals(
        "Idempotency key reused with different payload",
        error.getMessage()
    );
    assertEquals(1, receipts.recordCount());
    assertEquals(first, receipts.findByKey("REQ-7").orElseThrow());
    verify(ledger).debit("REQ-7", "ACC-1", 20_000L);
    verify(events).publish(first);
}
```

Đây là đoạn **phương thức test bổ sung**, cần các field/extension trong class ở mục 5. Để kiểm tra xung đột theo tài khoản, thêm trường hợp cùng `requestKey` nhưng `accountId` khác. Khóa idempotency thực tế còn nên được **scope theo khách hàng/tenant và loại thao tác** để tránh vô tình gộp yêu cầu của những chủ thể khác nhau.

### 6.2. Khóa khác phải được xử lý độc lập

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void processesDifferentKeysIndependently() {
    when(ledger.debit("REQ-7", "ACC-1", 20_000L))
        .thenReturn("TX-91");
    when(ledger.debit("REQ-8", "ACC-1", 20_000L))
        .thenReturn("TX-92");

    DebitReceipt first = service.debit(
        new DebitRequest("REQ-7", "ACC-1", 20_000L)
    );
    DebitReceipt second = service.debit(
        new DebitRequest("REQ-8", "ACC-1", 20_000L)
    );

    assertNotEquals(first.transactionId(), second.transactionId());
    assertEquals(2, receipts.recordCount());
    verify(ledger).debit("REQ-7", "ACC-1", 20_000L);
    verify(ledger).debit("REQ-8", "ACC-1", 20_000L);
    verify(events).publish(first);
    verify(events).publish(second);
}
```

Nếu một service sai luôn dùng cùng một khóa cứng để tra repository, test này sẽ phát hiện vì `REQ-8` không có receipt riêng, mã giao dịch không đúng hoặc gateway không nhận lời gọi thứ hai.

### 6.3. Đầu vào sai không được sinh side effect

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void rejectsInvalidRequestWithoutEffects() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.debit(new DebitRequest("REQ-7", "ACC-1", 0L))
    );

    assertEquals(0, receipts.recordCount());
    verifyNoInteractions(ledger, events);
}
```

Không stub gateway ở test validation: nếu đặt stub vào `@BeforeEach`, test này không dùng nó và `STRICT_STUBS` có thể báo `UnnecessaryStubbingException`. Thiết lập chung nên tạo object/fixture; dữ liệu stubbing cụ thể đặt trong từng test.

## 7. Fake có trạng thái còn có thể phát hiện việc trừ số dư hai lần

`InMemoryReceiptRepository` giúp quan sát **kết quả theo khóa**, còn `verify(ledger, times(1))` kiểm soát số lần gửi lệnh ra gateway. Khi muốn quan sát **thay đổi số dư thật trong phạm vi in-memory**, ta có thể viết thêm một fake cho `LedgerGateway`:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryLedgerGateway implements LedgerGateway {
    private final Map<String, Long> balances = new HashMap<>();
    private int debitsPerformed;

    InMemoryLedgerGateway(String accountId, long initialCents) {
        balances.put(accountId, initialCents);
    }

    @Override
    public String debit(String requestKey, String accountId, long cents) {
        long current = balanceOf(accountId);
        if (cents <= 0 || current < cents) {
            throw new IllegalStateException("Insufficient balance");
        }
        balances.put(accountId, Math.subtractExact(current, cents));
        debitsPerformed++;
        return "TX-" + debitsPerformed;
    }

    long balanceOf(String accountId) {
        return balances.getOrDefault(accountId, 0L);
    }

    int debitsPerformed() {
        return debitsPerformed;
    }
}
```

Fake này **cố ý không tự chống trùng khóa**: trách nhiệm của `DebitService` trong bài là không gọi gateway hai lần cho replay tuần tự. Nếu service gọi `debit` lần nữa, fake sẽ trừ tiền thêm lần nữa; đó chính là lỗi ta muốn test nhìn thấy.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class DebitServiceWithStatefulFakeTest {
    @Test
    void replayDoesNotReduceBalanceTwice() {
        InMemoryLedgerGateway ledger =
            new InMemoryLedgerGateway("ACC-1", 100_000L);
        InMemoryReceiptRepository receipts =
            new InMemoryReceiptRepository();
        DebitEventPublisher events = mock(DebitEventPublisher.class);
        DebitService service = new DebitService(ledger, receipts, events);

        DebitRequest request =
            new DebitRequest("REQ-7", "ACC-1", 20_000L);

        DebitReceipt first = service.debit(request);
        DebitReceipt replay = service.debit(request);

        assertEquals(first, replay);
        assertEquals(80_000L, ledger.balanceOf("ACC-1"));
        assertEquals(1, ledger.debitsPerformed());
        assertEquals(1, receipts.recordCount());
        verify(events).publish(first);
    }
}
```

Phép kiểm tra **số dư còn 80.000** và **chỉ một lần ghi nợ** phát hiện bug thực chất mà một mock chỉ trả `"TX-1"` cho mọi lần gọi có thể che giấu. Trong kịch bản này, fake đủ nhỏ và xác định để test tin cậy; không cố mô phỏng transaction, locking hoặc SQL của ledger production.

### Đừng đánh đồng fake với hạ tầng thật

Ngay cả khi test fake cho thấy số dư đúng, chưa thể kết luận hai request chạy ở hai JVM khác nhau sẽ không trừ tiền hai lần. Fake theo process không mang đặc tính **durability, atomicity, transaction isolation hoặc distributed locking** của production.

## 8. Khi chỉ cần mock và `verify` là đủ

Không phải mọi phép kiểm tra idempotency đều cần viết fake có trạng thái. Nếu SUT đã có quy tắc rõ ràng về duplicate và nhiệm vụ cần bảo vệ là **không gửi lại một lệnh có side effect**, mock tương tác có thể là cách biểu đạt ngắn nhất.

Ví dụ minh họa một service nhận một kho tra cứu đã stub sẵn có receipt:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class DebitReplayFromStoreTest {
    @Test
    void returnsStoredResultWithoutCallingExternalPorts() {
        ReceiptRepository receipts = mock(ReceiptRepository.class);
        LedgerGateway ledger = mock(LedgerGateway.class);
        DebitEventPublisher events = mock(DebitEventPublisher.class);
        DebitReceipt saved =
            new DebitReceipt("REQ-7", "ACC-1", 20_000L, "TX-91");

        when(receipts.findByKey("REQ-7"))
            .thenReturn(Optional.of(saved));

        DebitReceipt actual = new DebitService(ledger, receipts, events)
            .debit(new DebitRequest("REQ-7", "ACC-1", 20_000L));

        assertEquals(saved, actual);
        verifyNoInteractions(ledger, events);
    }
}
```

Test này tập trung đúng **nhánh replay đã có receipt**. Nhưng vì repository chỉ được stub một câu trả lời, nó **không chứng minh hành vi “lần đầu lưu, lần hai tìm thấy”**. Muốn kiểm tra toàn bộ chuỗi trên cùng state, dùng fake như mục 5; muốn kiểm tra nhánh sẵn có, mock như ở đây là đủ.

| Mục tiêu test | Test double và assertion hợp lý |
|---|---|
| Sau hai lần gọi, chỉ còn một bản ghi kết quả | Fake repository, kiểm tra `recordCount()` và receipt |
| Không gửi lại lệnh ghi nợ | Mockito mock ledger, `verify(..., times(1))` |
| Replay từ bản ghi đã có không gọi bất cứ cổng ngoài nào | Stub repository trả receipt, `verifyNoInteractions` các cổng |
| Có đúng một sự kiện thành công | `verify(events).publish(expected)` |
| Số dư không bị trừ hai lần | Stateful fake ledger, assert balance và số lần thực thi |
| Unique constraint/transaction khóa trùng dưới concurrency | Integration test với DB/hạ tầng thật |

## 9. `ArgumentCaptor` khi dữ liệu tạo động là một phần hợp đồng

Với `DebitReceipt` là `record`, `verify(events).publish(expected)` đã đủ do `equals` theo giá trị. Nếu event lớn hoặc có trường sinh động, bạn có thể capture để kiểm tra riêng những trường nghiệp vụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi service.debit(request) đã chạy một lần:
ArgumentCaptor<DebitReceipt> eventCaptor =
    ArgumentCaptor.forClass(DebitReceipt.class);
verify(events).publish(eventCaptor.capture());

assertEquals("REQ-7", eventCaptor.getValue().requestKey());
assertEquals("ACC-1", eventCaptor.getValue().accountId());
assertEquals(20_000L, eventCaptor.getValue().cents());
```

Đoạn trên là **mẫu bổ sung** trong test có fixture `events`/SUT phù hợp. Captor quan sát dữ liệu mock đã nhận; nó không chứng minh message broker thật đã lưu event. Nếu `verify(events).publish(expected)` ngắn hơn và thể hiện đúng hợp đồng, không cần captor chỉ để tăng số dòng.

## 10. Thử làm sai mã để kiểm tra test có bắt được lỗi

Một cách đánh giá chất lượng test là *mutation thủ công*: tạm thời thay một phần logic SUT bằng hành vi sai, xem test có FAIL không, rồi khôi phục mã đúng.

### Mutation A: bỏ tra cứu idempotency key

```diff
- Optional<DebitReceipt> previous =
-     receipts.findByKey(request.requestKey());
+ Optional<DebitReceipt> previous = Optional.empty();
```

Với yêu cầu `REQ-7` phát lại hai lần, SUT sai sẽ tiếp tục gọi `ledger.debit`; test mục 5 FAIL do số lần gọi gateway, còn test fake ledger mục 7 có thể thấy số dư bị trừ thêm 20.000.

### Mutation B: bỏ kiểm tra payload cho khóa cũ

```diff
  if (previous.isPresent()) {
      DebitReceipt stored = previous.get();
-     if (!stored.accountId().equals(request.accountId())
-             || stored.cents() != request.cents()) {
-         throw new IllegalArgumentException(
-             "Idempotency key reused with different payload"
-         );
-     }
      return stored;
  }
```

Test mục 6.1 phải FAIL: cùng key nhưng số tiền mới bị nhận nhầm là replay hợp lệ.

### Mutation C: bỏ side effect trong lần đầu

```diff
- events.publish(result);
  return result;
```

Test mục 5 phải FAIL vì không còn lời gọi `publish(expected)`. Tuy nhiên, điều đó chỉ bảo vệ **lời gọi tới mock publisher**; không kiểm tra hệ thống broker production đã nhận sự kiện.

**Sau mỗi mutation, khôi phục mã đúng.** Nếu test vẫn PASS sau một thay đổi rõ ràng vi phạm hợp đồng, xem lại assertion/matcher. Chẳng hạn dùng `anyString()`, `any(DebitReceipt.class)` ở mọi chỗ có thể khiến test bỏ qua thông tin idempotency key hoặc số tiền quan trọng.

## 11. Giới hạn nghiêm trọng: đồng thời, crash và lỗi phân tán

Các test ở trên cố ý chạy **tuần tự**. Trong production, hai request giống nhau có thể đến cùng lúc:

```text
Request A                Request B
findByKey -> empty       findByKey -> empty
ledger.debit(...)        ledger.debit(...)   <-- có thể ghi nợ trùng
save(receipt)            save(receipt)       <-- một bản ghi có thể bị từ chối
```

Ngay cả khi database có unique constraint trên `requestKey`, một transaction thất bại lúc `save` **không tự hoàn tác tác dụng phụ ở gateway bên ngoài** đã xảy ra trước đó. Cần xem xét cả thứ tự ghi nhận yêu cầu và khả năng idempotent của hệ thống đích.

Những vấn đề cần thiết kế riêng:

- **Giành quyền xử lý khóa một cách atomic:** dùng unique constraint, transaction, compare-and-set, trạng thái `IN_PROGRESS`/`SUCCEEDED`/`FAILED` hoặc cơ chế khóa phù hợp để không có hai worker cùng xử lý.
- **Retry khi trạng thái chưa rõ:** nếu gateway đã trừ tiền nhưng response timeout, không được tự cho rằng giao dịch chưa xảy ra. Cần truy vấn trạng thái theo khóa hoặc dùng idempotency key được gateway hỗ trợ.
- **Kết quả bền vững:** receipt/transaction ID phải được lưu phù hợp với chính sách retention, restart và nhiều instance.
- **Khóa và payload:** xác định phạm vi tenant/người dùng/loại thao tác, kiểm tra payload hash hoặc các trường ổn định; cùng key + khác payload phải có chính sách xung đột rõ ràng.
- **Thông điệp sự kiện:** nếu `save(result)` thành công nhưng `events.publish(result)` thất bại, retry sẽ thấy receipt cũ và nhánh `return` có thể **không gửi lại event**, gây mất thông báo. Transactional outbox hoặc hàng đợi có dedup/ack là một phương án cần cân nhắc.
- **Thời hạn khóa:** nếu kết quả idempotency bị xóa sau TTL, request cũ phát lại sau TTL có thể trở thành yêu cầu mới. Hợp đồng phải quy định điều này.

### Vì sao cần integration test?

Để chứng minh cơ chế thật, tạo kịch bản hai request cạnh tranh trên cùng khóa bằng **database và transaction thực**, sau đó kiểm tra số bản ghi, trạng thái giao dịch và hiệu ứng ở các ranh giới. Đối với gateway thật, dùng sandbox/contract test theo API idempotency của nhà cung cấp. Không coi test dùng `HashMap` hay `verify(times(1))` là bằng chứng đã xử lý mọi race condition và crash.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao test có thể đánh giá sai? | Cách cải thiện |
|---|---|---|
| Chỉ `assertEquals("OK", first)` và `assertEquals("OK", second)` | Vẫn có thể trừ tiền hai lần | Assert state/số dư hoặc verify side effect một lần |
| Stub gateway luôn trả cùng `"TX-91"` rồi chỉ so sánh receipt | Mock có thể trả giống nhau dù bị gọi lặp | Thêm `verify(gateway, times(1))` hoặc fake ledger |
| `verifyNoMoreInteractions` trên mọi mock | Ràng buộc lời gọi đọc nội bộ không thuộc hợp đồng | Verify đúng ranh giới side effect; dùng no-more chỉ khi có lý do |
| Dùng cùng fake `HashMap` cho nhiều test | Test phụ thuộc thứ tự và trạng thái tồn đọng | Tạo fake mới ở `@BeforeEach` hoặc trong từng test |
| Chỉ test duplicate cùng khóa, không test khóa mới | SUT có thể gộp tất cả yêu cầu thành một | Test cả hai khóa hợp lệ độc lập |
| Không so sánh payload khi trùng key | Có thể chấp nhận lệnh 30.000 như replay của 20.000 | Test conflict trên amount/account |
| Xem `putIfAbsent` trên `HashMap` là bằng chứng concurrency | Fake và quy trình read–write không atomic qua nhiều worker | Thử trên DB/transaction thật |
| Giả định đã lưu receipt nghĩa là event chắc chắn phát ra | Lỗi publisher sau save có thể mất event khi replay | Thiết kế outbox/retry/dedup và test tích hợp |
| Mock SUT `DebitService` thay vì phụ thuộc | Không chạy logic idempotency thực | Giữ SUT thật, mock/fake những port được inject |

## 13. Checklist thiết kế test lặp an toàn

1. **Nêu rõ danh tính yêu cầu:** khóa nào định danh thao tác, phạm vi tenant/endpoint và payload nào phải bất biến?
2. **Chọn phép quan sát nghiệp vụ:** receipt ổn định, một bản ghi, một lần trừ số dư, một lần phát sự kiện?
3. **Tạo SUT thật:** giữ thuật toán dedup của production trong đường chạy test.
4. **Dùng fake có trạng thái khi cần:** repository/map hoặc ledger in-memory đủ đơn giản để quan sát trạng thái giữa các lời gọi.
5. **Dùng mock cho ranh giới side effect:** gateway, publisher; verify đúng số lần và giá trị quan trọng.
6. **Gọi hai lần cùng khóa và payload**, assert kết quả, trạng thái và không có tác dụng phụ bổ sung.
7. **Gọi cùng khóa với payload khác**, yêu cầu lỗi xung đột và không có tác dụng phụ mới.
8. **Gọi khóa mới**, xác nhận request hợp lệ mới không bị bỏ qua.
9. **Test trường hợp invalid và lỗi phụ thuộc**, không để test chỉ sống nhờ giá trị mặc định của mock.
10. **Tách giới hạn unit/integration:** concurrency, durability, rollback, crash và delivery cần bài test với hạ tầng thích hợp.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Hai lần gọi `debit("REQ-7", "ACC-1", 20_000)` cùng trả `"OK"`. Kết luận thao tác idempotent được chưa?

**Đáp án:** Chưa. Cần xác minh trạng thái/số dư không thay đổi lần thứ hai hoặc gateway chỉ được yêu cầu trừ tiền một lần. Hai chuỗi kết quả giống nhau không chứng minh side effect không lặp.

**Câu 2.** Khi nào nên dùng fake repository thay vì chỉ mock `findByKey` và `save`?

**Đáp án:** Khi test muốn quan sát trạng thái thực sự được lưu qua nhiều lần gọi (lần đầu `save`, lần sau `findByKey` thấy receipt). Với một nhánh đã có receipt, mock trả `Optional.of(saved)` là đủ.

**Câu 3.** Kiểm tra nào phát hiện SUT gửi lệnh ghi nợ hai lần đến mock gateway?

**Đáp án:** `verify(ledger, times(1)).debit("REQ-7", "ACC-1", 20_000L)`. Chỉ có ý nghĩa trong phạm vi tương tác đã ghi nhận bởi mock.

**Câu 4.** Vì sao phải kiểm tra cùng khóa với số tiền khác?

**Đáp án:** Tái sử dụng idempotency key cho một thao tác khác không nên âm thầm trả receipt cũ hoặc thực thi giao dịch mới. Test phải bảo vệ chính sách xung đột payload.

**Câu 5.** Một fake ledger trừ tiền trong `HashMap` và test chỉ thấy trừ một lần. Đã chứng minh an toàn khi hai request đồng thời chưa?

**Đáp án:** Chưa. Fake tuần tự không chứng minh atomicity, transaction/unique constraint hay phản ứng của gateway thật khi hai worker cùng xử lý.

**Câu 6.** Nếu `receipts.save(result)` thành công nhưng `events.publish(result)` thất bại, logic ví dụ có nguy cơ gì khi retry?

**Đáp án:** Lần retry thấy receipt đã lưu và return ngay, không phát lại event; thông điệp có thể bị mất. Nên xem xét transactional outbox, cơ chế retry/idempotent delivery và integration test thích hợp.

**Câu 7.** Có cần `ArgumentCaptor` cho mọi event để test idempotency không?

**Đáp án:** Không. Với record có `equals` phù hợp, `verify(events).publish(expected)` thường đủ. Captor hữu ích khi cần kiểm tra object được tạo động hoặc nhiều trường riêng.

### Ghi nhớ

- **Idempotency** bảo vệ **tác dụng nghiệp vụ** khi cùng yêu cầu được thực hiện lại; kết quả trả về bằng nhau chưa đủ.
- **Fake có trạng thái** giúp kiểm tra số dư/bản ghi sau nhiều lời gọi; **Mockito mock** giúp `verify` số lần và đối số ở ranh giới có side effect.
- Test tối thiểu cần cả **cùng key/cùng payload**, **cùng key/khác payload** và **khác key** để tránh bỏ sót các triển khai sai.
- Đừng chỉ stub câu trả lời: phải assert kết quả và kiểm chứng **không có tác dụng phụ lặp** bằng phép quan sát phù hợp.
- Test tuần tự bằng fake/mock **không chứng minh** atomicity, transaction, durability hoặc exactly-once xuyên hệ thống; cần thiết kế và integration test riêng.
- Giữ SUT thật, cô lập phụ thuộc vừa đủ và chỉ verify những tương tác thuộc hợp đồng để test không dễ vỡ khi refactor.
