# verifyNoMoreInteractions và các tương tác chưa được kiểm chứng

> **Chương:** Kiểm chứng tương tác. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học đi sâu vào `Mockito.verifyNoMoreInteractions(...)`: thế nào là một tương tác chưa được kiểm chứng, khi nào xác nhận “không còn lời gọi nào khác” có giá trị nghiệp vụ, và khi nào kiểm tra quá chặt khiến unit test Java dễ vỡ lúc refactor. Kiến thức này kết nối với việc dùng mock, stub, fake, spy, stubbing, argument matcher, `verify` và `ArgumentCaptor`.

## 1. Phân biệt hai ý: “đã gọi đúng” và “không còn lời gọi khác”

Giả sử một service cần gửi sự kiện sau khi giữ hàng thành công. Test có thể muốn bảo vệ hai điều:

1. **Tương tác bắt buộc:** hệ thống phải phát sự kiện `ReservationCreated` chứa đúng mã đơn và SKU.
2. **Giới hạn tương tác:** hệ thống không được phát **bất kỳ sự kiện bổ sung nào** tới cùng publisher trong lần xử lý này.

Với một Mockito mock, kiểm tra thứ nhất có thể viết:

```java
verify(events).publish(expectedEvent);
```

Kiểm tra thứ hai có thể viết **ngay sau khi đã xác minh tương tác bắt buộc**:

```java
verifyNoMoreInteractions(events);
```

`verifyNoMoreInteractions(events)` yêu cầu **không còn invocation nào chưa được đánh dấu là đã xác minh** trên mock `events`. Nó không đơn thuần hỏi “mock có được gọi không?”, cũng không tự khẳng định tất cả lời gọi hợp lệ theo nghiệp vụ. Nó so sánh lịch sử lời gọi Mockito đã ghi nhận với các lời gọi đã được kiểm chứng.

**Ý chính:** chỉ thêm `verifyNoMoreInteractions` nếu việc phát sinh **thêm một lời gọi** sẽ vi phạm yêu cầu. Đừng đặt nó ở cuối mọi test chỉ vì muốn “kiểm thử kỹ hơn”.

## 2. Một lời gọi được xem là “chưa kiểm chứng” khi nào?

Mockito ghi nhận các lần gọi trên mock, gồm phương thức, đối số và số lần xuất hiện. Sau khi test thực hiện:

```java
verify(events).publish(expectedEvent);
```

lời gọi khớp kỳ vọng đó được đánh dấu là đã được xác minh. Nếu mock đã nhận một lời gọi khác mà test chưa verify, `verifyNoMoreInteractions(events)` sẽ phát hiện.

Ví dụ về lịch sử gọi, giả sử `events` có một phương thức `publish`:

| Lịch sử của mock `events` | Lệnh đã verify | Kết quả của `verifyNoMoreInteractions(events)` |
| --- | --- | --- |
| Không có lời gọi nào | Không verify gì | **Pass**: không có lời gọi chưa kiểm chứng. |
| Một `publish(expected)` | `verify(events).publish(expected)` | **Pass**: lời gọi đã được kiểm chứng. |
| Một `publish(expected)` | Không có `verify` | **Fail**: lời gọi tồn tại nhưng chưa được kiểm chứng. |
| `publish(expected)` rồi `publish(other)` | Chỉ verify `publish(expected)` | **Fail**: `publish(other)` còn chưa được kiểm chứng. |
| `publish(expected)` rồi `publish(expected)` | `verify(events).publish(expected)` (mặc định đúng một lần) | `verify` đã **fail** vì gọi hai lần; không cần đợi đến `verifyNoMoreInteractions`. |
| `publish(expected)` rồi `publish(other)` | Verify chính xác từng lời gọi | **Pass** nếu cả hai được verify thành công, dù có hai lời gọi thực tế. |

Bảng này mô tả tình huống **không có cơ chế tự đánh dấu verified cho stubbed invocations**; ở chế độ `STRICT_STUBS` có một ngoại lệ quan trọng sẽ phân tích tại mục 7.

Điều cần tránh nhầm:

- `verify(mock).method(...)` xác minh một **kỳ vọng cụ thể**; mặc định số lần là `times(1)`.
- `verifyNoMoreInteractions(mock)` tìm **lời gọi chưa được verify** trên mock được truyền vào.
- `verifyNoInteractions(mock)` yêu cầu **chưa từng có lời gọi nào** trên mock (kể cả lời gọi trước đó đã verify).

## 3. Ví dụ Java: SUT thật và hai collaborator

Dùng Java 17 trở lên. Ta xây dựng `ReservationService` xử lý yêu cầu giữ hàng:

- Gọi cổng tồn kho `InventoryGateway.reserve` để giữ một số lượng SKU.
- Nếu thất bại, trả `false` và **không phát sự kiện**.
- Nếu thành công, tạo `ReservationCreated`, phát đúng một sự kiện và trả `true`.

Đặt mã trong `src/main/java/training/mockverification/ReservationService.java`. Các `record` và interface được khai báo package-private trong cùng tệp để ví dụ gọn.

```java
package training.mockverification;

import java.util.Objects;

record ReservationRequest(String orderId, String sku, int quantity) {
    ReservationRequest {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }
    }
}

record ReservationCreated(String orderId, String sku, int quantity) {}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface ReservationEventPublisher {
    void publish(ReservationCreated event);
}

public final class ReservationService {
    private final InventoryGateway inventory;
    private final ReservationEventPublisher events;

    public ReservationService(
            InventoryGateway inventory,
            ReservationEventPublisher events
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.events = Objects.requireNonNull(events, "events");
    }

    public boolean reserve(ReservationRequest request) {
        Objects.requireNonNull(request, "request");

        boolean reserved = inventory.reserve(request.sku(), request.quantity());
        if (!reserved) {
            return false;
        }

        events.publish(new ReservationCreated(
                request.orderId(), request.sku(), request.quantity()
        ));
        return true;
    }
}
```

Ở đây **SUT** là `ReservationService` thật. `InventoryGateway` và `ReservationEventPublisher` là các collaborator được thay bằng mock. Test không cần database, hệ thống event bus hay HTTP thật.

Để kiểm thử riêng tính đúng đắn của adapter tồn kho hoặc adapter publish, cần các test riêng ở mức phù hợp. Unit test của service chỉ giả định hợp đồng các interface và xác minh cách service ứng xử.

## 4. Unit test JUnit Jupiter: dùng verifyNoMoreInteractions có chủ đích

Tệp `src/test/java/training/mockverification/ReservationServiceTest.java`:

```java
package training.mockverification;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock
    InventoryGateway inventory;

    @Mock
    ReservationEventPublisher events;

    @Test
    void giuHangThanhCongThiChiPhatMotSuKienDungNoiDung() {
        // Arrange: chỉ mô phỏng phản hồi cổng tồn kho.
        ReservationRequest request =
                new ReservationRequest("ORD-1", "SKU-1", 2);
        when(inventory.reserve("SKU-1", 2)).thenReturn(true);
        ReservationService sut = new ReservationService(inventory, events);

        // Act: chạy mã thật của SUT.
        boolean result = sut.reserve(request);

        // Assert: hành vi và side effect nghiệp vụ.
        assertTrue(result);
        ReservationCreated expected =
                new ReservationCreated("ORD-1", "SKU-1", 2);
        verify(events).publish(expected);

        // Yêu cầu bài toán: không phát thêm sự kiện nào khác.
        verifyNoMoreInteractions(events);
    }

    @Test
    void khongGiuDuocHangThiKhongPhatSuKien() {
        ReservationRequest request =
                new ReservationRequest("ORD-2", "SKU-2", 3);
        when(inventory.reserve("SKU-2", 3)).thenReturn(false);
        ReservationService sut = new ReservationService(inventory, events);

        assertFalse(sut.reserve(request));

        // Publisher phải hoàn toàn không được gọi trong nhánh lỗi.
        verifyNoInteractions(events);
    }

    @Test
    void requestNullThiKhongChamCollaboratorNao() {
        ReservationService sut = new ReservationService(inventory, events);

        assertThrows(NullPointerException.class, () -> sut.reserve(null));
        verifyNoInteractions(inventory, events);
    }
}
```

**Tại sao dùng API khác nhau trong mỗi trường hợp?**

- Test **thành công**: `verify(events).publish(expected)` đảm bảo một sự kiện đúng đã được phát. `verifyNoMoreInteractions(events)` nhấn mạnh yêu cầu không có sự kiện nào khác. Với interface chỉ có `publish`, đây là kiểm tra bổ sung cho các sự kiện có nội dung khác.
- Test **giữ hàng thất bại**: contract là *publisher không được gọi chút nào*, nên `verifyNoInteractions(events)` diễn đạt tốt hơn. Không có lý do verify event không xảy ra từng loại.
- Test **request null**: do service từ chối trước khi gọi dependency, `verifyNoInteractions(inventory, events)` bảo vệ thứ tự validation có ý nghĩa. Test không kiểm tra các bước xử lý nội bộ.

Lưu ý trong test thành công, ta **không** thêm `verifyNoMoreInteractions(inventory)` để cấm mọi lần gọi thêm đến inventory, vì yêu cầu ví dụ không quy định số lượt trao đổi khác phục vụ kiểm tra tồn kho. Nếu yêu cầu thật sự là “chỉ được reserve đúng một lần” nhằm tránh giao dịch giữ hàng lặp, hãy viết assertion/verification tương ứng với quy tắc đó.

### Khi nào chỉ cần verify?

Nếu yêu cầu chỉ nêu “thành công thì có một sự kiện `ReservationCreated` đúng nội dung”, bước Then thường có thể kết thúc ngay sau:

```java
verify(events).publish(expected);
```

`verifyNoMoreInteractions(events)` làm test nghiêm ngặt hơn: **mọi tương tác khác với mock events** sẽ bị xem là vi phạm. Đây là ràng buộc mạnh, cần có lý do nghiệp vụ.

## 5. Một lời gọi chưa verify làm test fail như thế nào?

Đây là ví dụ **cố ý thất bại**, dùng để hiểu cách Mockito ghi nhận invocation. **Không đưa nguyên đoạn này vào bộ test chạy thường xuyên như một test kỳ vọng xanh.**

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoMoreInteractions;

InventoryGateway inventory = mock(InventoryGateway.class);
ReservationEventPublisher events = mock(ReservationEventPublisher.class);
ReservationService sut = new ReservationService(inventory, events);

ReservationRequest request =
        new ReservationRequest("ORD-3", "SKU-3", 1);

// Chưa stub: boolean mặc định của mock là false.
boolean result = sut.reserve(request);

// inventory.reserve(...) ĐÃ được gọi, nhưng CHƯA được verify.
verifyNoMoreInteractions(inventory); // FAIL: NoInteractionsWanted
```

Cách sửa **nếu hợp đồng thực sự cần kiểm chứng lời gọi reserve**:

```java
verify(inventory).reserve("SKU-3", 1);
verifyNoMoreInteractions(inventory); // PASS khi không có lời gọi khác.
```

Những điểm cần hiểu:

1. `verifyNoMoreInteractions` không tự đánh dấu mọi lời gọi là hợp lệ. Nó chỉ tìm lời gọi nào **chưa có verification**.
2. `verify(inventory).reserve("SKU-3", 1)` xác minh hành vi đã xảy ra và đánh dấu lời gọi phù hợp.
3. `verifyNoMoreInteractions(inventory)` sau đó pass vì không còn invocation chưa kiểm chứng.
4. `verifyNoInteractions(inventory)` vẫn **fail**, kể cả sau khi `verify` thành công, vì mock thực tế đã được gọi.
5. Khi chưa có lời gọi nào, `verifyNoMoreInteractions(inventory)` có thể **pass mà không chứng minh SUT làm gì**. Vì thế nó không thay thế `verify` hay assertion kết quả.

Lỗi Mockito thường là `NoInteractionsWanted`, với thông tin về lời gọi không mong muốn. Hãy xem lời gọi thực tế trong stack trace và phân biệt **tương tác đáng cấm** với **chi tiết implementation không cần đóng đinh**.

## 6. verifyNoMoreInteractions khác verifyNoInteractions, never và only

| API | Điều muốn khẳng định | Phạm vi / lưu ý |
| --- | --- | --- |
| `verify(mock).method(args)` | Có đúng một lời gọi khớp phương thức/đối số (mặc định `times(1)`) | Không cấm một lời gọi khác loại trên cùng mock. |
| `verify(mock, times(n)).method(args)` | Có đúng `n` lần gọi khớp | Chỉ kiểm tra phương thức và đối số được chọn. |
| `verify(mock, never()).method(args)` | Không có lời gọi **khớp cụ thể** đó | Các lời gọi khác tới cùng mock vẫn có thể tồn tại. |
| `verifyNoInteractions(mock)` | Mock **không nhận bất kỳ lời gọi nào** | Lời gọi đã verify vẫn là lời gọi thực và sẽ khiến kiểm tra fail. |
| `verifyNoMoreInteractions(mock)` | Không còn lời gọi **chưa verify** | Cho phép các tương tác đã verify; một số chế độ strictness còn tự đánh dấu stubbed invocations. |
| `verify(mock, only()).method(args)` | Có đúng một lời gọi phù hợp và không còn lời gọi khác trên **mock đó** | Tương đương về ý định với verify phương thức rồi `verifyNoMoreInteractions` cho chính mock ấy trong nhiều tình huống. |

**Ví dụ không gọi tới publisher khi lỗi:**

```java
verifyNoInteractions(events);
```

Nếu nghiệp vụ chỉ cấm sự kiện thành công, nhưng cho phép các sự kiện lỗi khác, kiểm tra chặt hơn ở trên có thể sai mục tiêu. Có thể chỉ cần:

```java
import static org.mockito.Mockito.never;

verify(events, never()).publish(expectedSuccessEvent);
```

Đoạn này giả định `expectedSuccessEvent` là đối tượng sự kiện đã tạo trong test. Nhưng nếu `ReservationEventPublisher` chỉ có `publish(ReservationCreated)`, mọi sự kiện khác cũng cùng kiểu; muốn cấm mọi sự kiện thành công bất kể nội dung, có thể cân nhắc `never().publish(any(ReservationCreated.class))` với matcher phù hợp.

**Đừng thay `verifyNoInteractions(events)` bằng `verifyNoMoreInteractions(events)` khi mong đợi không có lời gọi:** phiên bản thứ hai vẫn có thể pass nếu test đã verify một lời gọi đến events.

## 7. Nuance quan trọng: STRICT_STUBS và lời gọi đã stub

Mockito có khái niệm **strictness**, bao gồm `STRICT_STUBS`. Khi dùng `MockitoExtension` trong JUnit Jupiter (với thiết lập strictness thông dụng của extension), strict stubbing giúp phát hiện stub thừa và một số trường hợp gọi không khớp stub.

Một đặc tính đáng chú ý: trong chế độ `STRICT_STUBS`, **những invocation thực tế khớp với stubbing được tự động xem là đã verify cho mục đích của `verifyNoMoreInteractions`**. Vì thế, ví dụ sau có thể pass trong `STRICT_STUBS` mà không cần `verify(inventory).reserve(...)` tường minh:

```java
@ExtendWith(MockitoExtension.class)
class StrictStubsExample {
    @Mock InventoryGateway inventory;

    @Test
    void suDungStubDuocTinhLaVerifiedTrongStrictStubs() {
        when(inventory.reserve("SKU-1", 2)).thenReturn(true);

        boolean reserved = inventory.reserve("SKU-1", 2);

        assertTrue(reserved);
        // Trong STRICT_STUBS: invocation dùng stub đã được tính là verified.
        verifyNoMoreInteractions(inventory);
    }
}
```

Đoạn mã minh họa nằm cùng package với `InventoryGateway`, có các import JUnit/Mockito tương tự mục 4. Nếu muốn chỉ rõ chế độ thay vì dựa trên mặc định hiện tại của extension, có thể khai báo:

```java
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
```

với `org.mockito.junit.jupiter.MockitoSettings` và `org.mockito.quality.Strictness`, bên cạnh `@ExtendWith(MockitoExtension.class)`.

**Tại sao cần biết ngoại lệ này?**

- Không kết luận một mock “không hề được gọi” chỉ vì `verifyNoMoreInteractions` pass.
- Lời gọi đã stub **có thể không còn bị xem là chưa verify** trong strict stubs.
- `verifyNoInteractions` vẫn là phép kiểm tra đúng nếu contract yêu cầu mock tuyệt đối không được gọi.
- Nếu việc gọi `inventory.reserve(...)` là **một yêu cầu nghiệp vụ quan trọng**, một `verify(inventory).reserve(...)` rõ ràng vẫn có thể làm test dễ đọc hơn dù Mockito đã auto-verify về mặt kỹ thuật.

Một kịch bản không stub như ở mục 5 giúp nhìn thấy cơ chế “chưa verify” mà không bị ngoại lệ này làm nhiễu. Đừng chỉ ghi nhớ rằng “verifyNoMoreInteractions luôn fail nếu quên verify một lời gọi” — kết luận đó không chính xác trong mọi chế độ.

## 8. ignoreStubs: cố ý loại các lời gọi đã stub khỏi kiểm tra còn lại

Mockito cung cấp `ignoreStubs(mock...)` để đánh dấu các invocation khớp stubbing là đã được kiểm chứng, thường kết hợp với `verifyNoMoreInteractions`:

```java
import static org.mockito.Mockito.ignoreStubs;
import static org.mockito.Mockito.verifyNoMoreInteractions;

verifyNoMoreInteractions(ignoreStubs(inventory, events));
```

Cách này hữu ích trong **một số test legacy** cần tập trung vào tương tác chưa stub. Nó không phải lựa chọn mặc định:

- Nó có thể làm test **bỏ qua lời gọi đã stub** ngay cả khi lời gọi ấy là điều test cần bảo vệ.
- Nếu đã dùng `STRICT_STUBS`, nhiều lời gọi đã stub vốn được auto-verify cho mục đích `verifyNoMoreInteractions`; dùng thêm `ignoreStubs` thường không cần thiết.
- `ignoreStubs` không đảm bảo rằng stubbing đã xảy ra theo ý định nghiệp vụ. Nó chỉ đổi cách xử lý các lời gọi đã stub khi Mockito xét tương tác.

Ví dụ đơn giản khi muốn kiểm tra hợp đồng đầu ra, không cần kết hợp các API đặc biệt:

```java
when(inventory.reserve("SKU-1", 2)).thenReturn(true);
assertTrue(sut.reserve(new ReservationRequest("ORD-1", "SKU-1", 2)));
```

Nếu đang cần bảo vệ việc phát sự kiện thì `verify(events).publish(expected)` sẽ trực tiếp hơn. Không dùng `ignoreStubs` để dập mọi lỗi “unverified” mà chưa tìm hiểu bản chất lời gọi.

## 9. Khi nào verifyNoMoreInteractions làm test dễ vỡ?

Một test chỉ yêu cầu “đơn được giữ thành công và phát đúng sự kiện” có thể bị ràng buộc quá chặt như sau:

```java
verify(inventory).reserve("SKU-1", 2);
verify(events).publish(new ReservationCreated("ORD-1", "SKU-1", 2));

verifyNoMoreInteractions(inventory, events);
```

Nếu sau này production code được bổ sung một cuộc gọi **đọc số lượng tồn** để đo lường hoặc hỗ trợ tối ưu thuật toán, kết quả giữ hàng và sự kiện vẫn đúng nhưng test có thể fail vì một tương tác bổ sung trên `inventory` chưa được verify. Test lúc đó đang bảo vệ **quy trình gọi nội bộ**, không chỉ hành vi nghiệp vụ.

Trong khi đó, có những tương tác bổ sung thực sự nguy hiểm:

- **Gửi hai lệnh chuyển tiền:** có nguy cơ trừ tiền hai lần.
- **Phát hai sự kiện đơn hàng:** downstream có thể xử lý trùng hoặc gửi thông báo hai lần.
- **Gửi email sau khi giao dịch thất bại:** thông báo sai tới người dùng.
- **Ghi kho sau khi đã rollback nghiệp vụ:** dữ liệu có thể mất nhất quán.

Trong các tình huống này, verify số lần hoặc không có tương tác bổ sung là hợp lý. Có thể dùng `verify(publisher, times(1)).publish(expected)`, `verifyNoInteractions(...)` hoặc `verifyNoMoreInteractions(publisher)` tùy contract.

### Cách quyết định

Trước khi thêm `verifyNoMoreInteractions(mock)`, hãy tự hỏi:

1. Nếu SUT gọi thêm **một phương thức khác** trên mock, yêu cầu nghiệp vụ có bị vi phạm không?
2. Nếu SUT gọi thêm cùng phương thức với đối số khác, test cần coi đó là lỗi không?
3. Nếu chỉ đổi implementation mà giữ nguyên output và side effect quan trọng, tôi có muốn test vẫn pass không?
4. Có kiểm chứng nào hẹp hơn diễn đạt đúng yêu cầu, ví dụ `never()`, `times(1)` hoặc assert giá trị?
5. Những invocation đã stub có thể được tự động verify vì strictness không?

**Nguyên tắc:** dùng xác minh **hẹp nhất mà vẫn bảo vệ được hành vi bắt buộc**.

## 10. Dùng matcher, ArgumentCaptor và thứ tự đúng mức

`verifyNoMoreInteractions` không thay thế việc so khớp đối số. Khi dữ liệu chuyển tới collaborator quan trọng, hãy kiểm tra nội dung chính xác:

```java
ReservationCreated expected =
        new ReservationCreated("ORD-1", "SKU-1", 2);
verify(events).publish(expected);
```

Vì `ReservationCreated` là `record`, Java có `equals` theo giá trị nên verify trực tiếp thường đủ. Nếu cần kiểm tra đối tượng phức tạp do SUT tạo mà không tiện so sánh nguyên object, dùng `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<ReservationCreated> captor =
        ArgumentCaptor.forClass(ReservationCreated.class);
verify(events).publish(captor.capture());

ReservationCreated actual = captor.getValue();
assertEquals("ORD-1", actual.orderId());
assertEquals("SKU-1", actual.sku());
```

Đoạn ví dụ dùng các assertion của JUnit Jupiter; giả định đã gọi `sut.reserve(...)` và kết quả thành công. Nếu chỉ cần kiểm tra chính xác dữ liệu đầy đủ của record, `verify(events).publish(expected)` ngắn hơn.

Matcher như `eq("SKU-1")`, `anyInt()`, `argThat(...)` giúp xác minh điều kiện đối số. **Đừng dùng `any()` quá rộng** khi contract quy định phải gửi đúng ID, SKU hoặc số lượng.

### Không tự suy ra thứ tự bằng verifyNoMoreInteractions

`verifyNoMoreInteractions` **không kiểm tra thứ tự** giữa các lời gọi. Nếu một nghiệp vụ thực sự yêu cầu “giữ hàng trước, sau đó mới phát sự kiện”, dùng `InOrder` khi cần:

```java
import static org.mockito.Mockito.inOrder;

InOrder inOrder = inOrder(inventory, events);
inOrder.verify(inventory).reserve("SKU-1", 2);
inOrder.verify(events).publish(
        new ReservationCreated("ORD-1", "SKU-1", 2)
);
// Chỉ thêm khi contract còn cấm mọi tương tác khác:
// inOrder.verifyNoMoreInteractions();
```

`InOrder` và `verifyNoMoreInteractions` là hai khía cạnh khác nhau: **thứ tự** và **các lời gọi còn chưa được xác minh**. Việc buộc thứ tự cho những thao tác độc lập cũng có thể làm test khó bảo trì; chỉ kiểm tra thứ tự khi thay đổi thứ tự thực sự làm hỏng nghiệp vụ.

## 11. Những lỗi thường gặp khi dùng verifyNoMoreInteractions

| Triệu chứng | Nguyên nhân cần xét | Cách xử lý |
| --- | --- | --- |
| `NoInteractionsWanted` sau `verifyNoMoreInteractions` | Có invocation trên mock chưa được xác minh | Đọc lời gọi thực tế, quyết định nó vi phạm contract hay chỉ là chi tiết triển khai. |
| `verifyNoMoreInteractions` pass dù mock đã được gọi | Lời gọi trước đó đã verify hoặc đã được tính verified trong `STRICT_STUBS` | Không dùng API này để khẳng định mock chưa từng được gọi; dùng `verifyNoInteractions` khi cần. |
| Test pass dù SUT chưa gọi phương thức mong đợi | Chỉ có `verifyNoMoreInteractions`, không có `verify` hay assertion bắt buộc | Thêm một kỳ vọng dương cụ thể hoặc assert kết quả thật. |
| Test fail sau refactor hợp lệ | Đóng đinh mọi tương tác nội bộ không thuộc contract | Loại kiểm tra “không còn lời gọi” quá rộng, giữ verification thiết yếu. |
| `TooManyActualInvocations` khi `verify(mock).method(...)` | Lời gọi khớp xuất hiện hơn một lần (verify mặc định `times(1)`) | Xem việc gọi lặp có phải bug hay không, rồi chọn verification mode đúng. |
| `WantedButNotInvoked` khi `verify(mock).method(...)` | SUT không gọi mock/đối số đó hoặc test verify sai mock | Xem kết quả, contract và đối số thực tế; đừng thêm `verifyNoMoreInteractions` để chữa. |
| Tương tác xảy ra trong setup | `@BeforeEach` hoặc test helper đã gọi mock trước bước Act | Tránh dùng mock để làm việc không liên quan trong setup; xây fixture mới cho từng test. |
| Test quá phức tạp vì spy | Spy có thể thực thi phương thức thật và ghi nhận các lời gọi không mong muốn | Cân nhắc stub/mock interface; hiểu side effect trước khi dùng spy. |
| Gọi `verifyNoMoreInteractions` trên SUT thật | SUT không phải Mockito mock | Verify collaborator hoặc assert output; đừng verify SUT như mock. |
| Dùng `ignoreStubs` làm test xanh không rõ lý do | Đã loại invocation có stub khỏi bước kiểm tra | Chỉ dùng khi chủ đích; kiểm tra lại hành vi quan trọng bằng assertion/verify. |

Nếu một test liên tục cần `reset(mock)` hoặc `clearInvocations(mock)` để “dọn lịch sử” trước khi kiểm tra, trước tiên hãy xem lại cách tạo fixture. Một test độc lập thường nên tạo mock mới ở mỗi test, không chia sẻ mutable mock xuyên suốt suite. `reset` còn xóa cả cấu hình stubbing; `clearInvocations` giữ stubbing nhưng xóa lịch sử lời gọi. Cả hai công cụ có trường hợp hữu ích, nhưng không nên thay cho tách các kịch bản test.

## 12. Bài thực hành tự kiểm tra

### Bài A — Đọc lịch sử và dự đoán kết quả

Cho mock `events` đã nhận hai lời gọi:

```java
events.publish(new ReservationCreated("ORD-1", "SKU-1", 2));
events.publish(new ReservationCreated("ORD-2", "SKU-2", 1));
```

Giả sử đây là **các lời gọi thực tế tới mock trong test**, không phải code production. Sau đó:

```java
verify(events).publish(new ReservationCreated("ORD-1", "SKU-1", 2));
verifyNoMoreInteractions(events);
```

Dự đoán test có pass không, và giải thích **lời gọi nào còn chưa được verify**. Sửa bằng việc kiểm tra lời gọi thứ hai **nếu nó thuộc contract**; nếu nó không được phép, giữ nguyên test để phát hiện lỗi production.

### Bài B — So sánh ba API

SUT gọi `inventory.reserve("SKU-1", 2)` một lần. Hãy dự đoán kết quả của:

1. `verifyNoInteractions(inventory)`.
2. `verifyNoMoreInteractions(inventory)` trước mọi verification, với một lời gọi **không được stub**.
3. `verify(inventory).reserve("SKU-1", 2)` rồi `verifyNoMoreInteractions(inventory)`.

Sau đó lặp lại câu (2) với một lời gọi **khớp stub** trong chế độ `STRICT_STUBS` và giải thích vì sao kết quả có thể khác.

### Bài C — Viết test nhánh thất bại

Với `ReservationService` ở mục 3, viết test:

- Cho `inventory.reserve(...)` trả `false`.
- `assertFalse` kết quả của SUT.
- `verifyNoInteractions(events)`.

Giải thích vì sao đây là yêu cầu **không gửi sự kiện**, không phải chỉ là yêu cầu “không còn lời gọi chưa được verify”.

### Bài D — Nhận diện over-verification

Một test cho phép thêm lời gọi đọc số dư trong quá trình xử lý, miễn kết quả không đổi. Test hiện có:

```java
verify(inventory).reserve("SKU-1", 2);
verifyNoMoreInteractions(inventory);
```

Hãy sửa test để bảo vệ **kết quả** và **side effect thiết yếu** thay vì cấm mọi lời gọi bổ sung. Nếu ranh giới này thực sự cần đúng một lệnh giữ hàng, giữ `verify(inventory, times(1)).reserve(...)` và giải thích lý do.

### Bài E — Khi nào dùng InOrder?

Hệ thống chỉ cho phép publish sự kiện **sau khi** kho xác nhận giữ hàng. Viết một test với `InOrder` kiểm tra hai lời gọi theo đúng thứ tự. Chỉ thêm `inOrder.verifyNoMoreInteractions()` khi đề bài còn quy định không có tương tác nào khác thuộc danh sách mocks đang theo dõi.

## 13. Checklist trước khi gọi verifyNoMoreInteractions

- [ ] Tôi hiểu API này tìm **tương tác chưa verify**, không khẳng định mock chưa từng được gọi.
- [ ] Tôi đã assert kết quả thật hoặc verify tương tác bắt buộc trước khi kiểm tra phần còn lại.
- [ ] Một lời gọi bổ sung vào mock được kiểm tra sẽ thực sự vi phạm contract.
- [ ] Tôi chỉ truyền các mock cần giới hạn tương tác, không mặc định toàn bộ `@Mock` trong test.
- [ ] Khi yêu cầu “không được gọi”, tôi dùng `verifyNoInteractions` thay vì `verifyNoMoreInteractions`.
- [ ] Tôi hiểu trong `STRICT_STUBS` invocation khớp stub có thể đã được auto-verify.
- [ ] Tôi không dùng `ignoreStubs` để che lấp khác biệt giữa hành vi cần bảo vệ và chi tiết triển khai.
- [ ] Nếu số lần gọi là yêu cầu, tôi diễn đạt bằng `times(n)`/`never()`/`only()` khi thích hợp.
- [ ] Tôi chỉ kiểm tra thứ tự bằng `InOrder` khi thứ tự có ý nghĩa nghiệp vụ.
- [ ] Test vẫn dễ đọc và có thể sống sót qua một refactor giữ nguyên contract.

**Kết luận:** `verifyNoMoreInteractions(...)` là công cụ **kiểm tra phần tương tác còn lại chưa được xác minh**. Nó hữu ích khi chính yêu cầu nghiệp vụ cấm thêm lời gọi tới một collaborator, nhưng dễ làm test gắn chặt với cách cài đặt nếu dùng đại trà. Hãy kết hợp assertion kết quả với những lời gọi `verify` thực sự quan trọng; phân biệt rõ `verifyNoInteractions`, `never` và các ngoại lệ của `STRICT_STUBS`. Kiểm chứng tương tác vừa đủ sẽ giúp test phát hiện sai hành vi mà không gãy vì refactor hợp lệ.

