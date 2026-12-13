# Record và sealed type: cân nhắc kỹ thuật và mục đích sử dụng

Trong chương **Đặc điểm kiểu Java** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Hai đặc điểm ngôn ngữ thường xuất hiện ở code hiện đại là **record** (kiểu mang dữ liệu) và **sealed type** (kiểu hạn chế các lớp được phép kế thừa/triển khai). Chúng rất hữu ích khi mô hình hóa dữ liệu đầu vào, sự kiện, kết quả thành công/thất bại; nhưng cũng thay đổi cách chọn đối tượng **nên tạo thật**, **nên mock**, và **nên kiểm chứng** trong bài test.

**Nguyên tắc xuyên suốt:** không mock một đối tượng chỉ vì Mockito cho phép. **Record** thường nên được khởi tạo thật để tận dụng tính so sánh theo giá trị; **sealed type** thường nên được biểu diễn bằng những trường hợp cụ thể thật để kiểm tra từng nhánh nghiệp vụ. Dùng Mockito chủ yếu cho **collaborator** ở ranh giới như repository, payment gateway hoặc publisher, rồi áp dụng `when(...).thenReturn(...)`, argument matcher, `verify` và `ArgumentCaptor` một cách vừa đủ.

Bài này sử dụng **Java 17**, phiên bản hỗ trợ cả record và sealed class/interface mà không cần bật preview. Các mẫu `instanceof` được minh họa cũng là cú pháp ổn định trên Java 17.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích record sinh ra constructor, accessor, `equals`, `hashCode` và `toString` như thế nào; hiểu giới hạn **bất biến nông** (*shallow immutability*).
2. Mô hình hóa các kết quả hữu hạn bằng `sealed interface`, `permits` và các kiểu con `record`.
3. Phân biệt **kiểu dữ liệu/kiểu miền nghiệp vụ** với **cổng phụ thuộc** và chọn đối tượng thật hay test double hợp lý.
4. Viết unit test JUnit 5/Mockito kiểm tra nhánh thành công, từ chối và lỗi tạm thời mà không cần mock record/sealed root.
5. Nhận diện các vấn đề về final type, equality, collection mutable, pattern matching, khả năng mở rộng và test dễ vỡ khi refactor.

## 2. Record là gì và vì sao hợp với dữ liệu trong test?

Một record mô tả một tập **thành phần dữ liệu có tên và kiểu**. Ví dụ yêu cầu thanh toán:

```java
record PaymentRequest(String orderId, long amountVnd) {}
```

Với khai báo này, Java cung cấp các thành phần thiết yếu:

| Thành phần được sinh | Ví dụ sử dụng | Ý nghĩa với test |
| --- | --- | --- |
| Canonical constructor | `new PaymentRequest("ORD-7", 300_000L)` | Tạo dữ liệu đầu vào thật, không phải mock. |
| Accessor theo tên component | `request.orderId()`, `request.amountVnd()` | Đọc dữ liệu bằng tên rõ nghĩa; record không tự sinh `getOrderId()`. |
| `equals(Object)` | `assertEquals(expected, actual)` | So sánh giá trị các component theo hợp đồng record. |
| `hashCode()` | Sử dụng trong `Set`/`Map` | Tuân thủ quan hệ tương ứng với `equals`. |
| `toString()` | Hiển thị `PaymentRequest[orderId=..., amountVnd=...]` | Thường hữu ích khi assertion thất bại. |

Record là **class**, mặc định `final` và kế thừa từ `java.lang.Record`; không thể `extends` một class tùy ý. Nó **có thể implements interface**, gồm cả một sealed interface nếu được liệt kê là kiểu được phép.

Một record là **nominal type**: hai record có tên khác nhau không tự tương đương dù có cùng component. Ví dụ `PaymentRequest(String id, long amount)` và `RefundRequest(String id, long amount)` là hai kiểu khác nhau. Đây là ưu điểm nếu hai khái niệm có quy tắc nghiệp vụ riêng.

### So sánh theo giá trị giúp test ngắn hơn

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

PaymentRequest first = new PaymentRequest("ORD-7", 300_000L);
PaymentRequest sameData = new PaymentRequest("ORD-7", 300_000L);
PaymentRequest different = new PaymentRequest("ORD-7", 400_000L);

assertEquals(first, sameData);
assertNotEquals(first, different);
assertEquals("ORD-7", first.orderId());
assertEquals(300_000L, first.amountVnd());
```

Những assertion này kiểm tra dữ liệu thật; không cần `mock(PaymentRequest.class)`. Khi SUT gửi một record tới collaborator, Mockito cũng có thể so sánh đối số theo `equals`:

```java
// Sau khi SUT gọi gateway.charge(...) với PaymentRequest tương ứng:
verify(gateway).charge(new PaymentRequest("ORD-7", 300_000L));
```

Đoạn `verify` giả định `gateway` là mock đã nhận lời gọi từ SUT. So sánh trực tiếp rõ hơn một `ArgumentCaptor` nếu test biết toàn bộ record kỳ vọng.

### Bổ sung invariant bằng compact constructor

Record không có nghĩa là dữ liệu đầu vào luôn hợp lệ. Ta có thể định nghĩa **compact constructor** để bảo đảm invariant ngay khi khởi tạo:

```java
record PaymentRequest(String orderId, long amountVnd) {
    PaymentRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

Cú pháp `PaymentRequest { ... }` là compact canonical constructor. Các giá trị component được gán vào field tương ứng sau phần thân constructor; không viết `this.orderId = ...` trong compact constructor.

Unit test cho invariant là test **trực tiếp kiểu dữ liệu**, không phải test tương tác:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(
        IllegalArgumentException.class,
        () -> new PaymentRequest("", 300_000L));

assertThrows(
        IllegalArgumentException.class,
        () -> new PaymentRequest("ORD-7", 0));
```

Nếu cần chuẩn hóa dữ liệu, có thể gán lại tham số constructor, chẳng hạn `orderId = orderId.trim();` sau khi xác nhận nó khác `null`. Khi đó test cần khẳng định accessor trả giá trị chuẩn hóa. Việc chuẩn hóa hay từ chối nên xuất phát từ hợp đồng nghiệp vụ, không chỉ để test dễ viết.

## 3. Record không bảo đảm deep immutability

Field của record là final, nhưng **đối tượng được trỏ tới bởi field** vẫn có thể thay đổi nếu bản thân nó mutable. Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

record DeliveryBatch(List<String> orderIds) {}

List<String> source = new ArrayList<>(List.of("ORD-1"));
DeliveryBatch batch = new DeliveryBatch(source);

source.add("ORD-2");

// Record không đổi tham chiếu, nhưng nội dung List đã thay đổi.
assertEquals(List.of("ORD-1", "ORD-2"), batch.orderIds());
```

Điều này có hậu quả trong test: đối tượng được SUT gửi tới mock có thể bị sửa **sau** lời gọi, và `ArgumentCaptor` giữ tham chiếu chứ không tự tạo snapshot. Một test đọc lại dữ liệu có thể nhìn thấy trạng thái cuối thay vì trạng thái lúc gửi.

Với collection chứa các phần tử bất biến như `String`, có thể tạo bản sao bất biến phòng vệ:

```java
import java.util.List;
import java.util.Objects;

record DeliveryBatch(List<String> orderIds) {
    DeliveryBatch {
        orderIds = List.copyOf(
                Objects.requireNonNull(orderIds, "orderIds"));
    }
}
```

`List.copyOf` tạo danh sách không sửa đổi được và tách khỏi việc bổ sung/xóa phần tử trên danh sách mutable truyền vào (nó có thể tái sử dụng một danh sách đã bất biến). Nó cũng không chấp nhận phần tử `null`. Tuy nhiên, nếu các phần tử bên trong là object mutable, cách này **không deep-copy từng phần tử**.

### Cạm bẫy equality với mảng

Record được sinh `equals` theo từng component. Với component là **mảng**, `equals` mặc định của mảng so sánh **tham chiếu**, không so sánh nội dung:

```java
record BinaryPayload(byte[] bytes) {}

BinaryPayload left = new BinaryPayload(new byte[]{1, 2});
BinaryPayload right = new BinaryPayload(new byte[]{1, 2});

// Hai byte[] khác tham chiếu dù cùng nội dung:
assertNotEquals(left, right);
```

Nếu hợp đồng yêu cầu so sánh theo nội dung mảng, cần thiết kế một kiểu giá trị chuyên biệt với `equals`/`hashCode` phù hợp hoặc biểu diễn dữ liệu bằng một cấu trúc có ngữ nghĩa value equality. Nếu dữ liệu nhạy cảm với mutation, còn cần phòng vệ ở constructor **và** accessor; chỉ clone lúc tạo chưa đủ nếu accessor trả ra chính mảng nội bộ.

**Hệ quả cho Mockito:** `verify(mock).send(new BinaryPayload(new byte[]{1,2}))` có thể fail dù nội dung byte giống nhau, vì record mặc định dùng equality của mảng. Cần xác minh theo hợp đồng với `argThat`, captor rồi so mảng bằng `assertArrayEquals`, hoặc sửa thiết kế value type nếu muốn value equality lâu dài.

## 4. Sealed type: đóng tập kiểu con được phép

Record mô tả một **giá trị cụ thể**. Sealed type giải quyết vấn đề khác: giới hạn các kiểu được phép trực tiếp kế thừa hoặc triển khai một type.

Giả sử kết quả từ cổng thanh toán có ba trạng thái đã xác định:

- **Chấp nhận thanh toán:** có mã giao dịch.
- **Từ chối thanh toán:** có lý do nghiệp vụ.
- **Tạm thời không xác định/không sẵn sàng:** có mã lỗi kỹ thuật.

Ta có thể mô hình hóa bằng sealed interface và các record:

```java
sealed interface ChargeResult
        permits ChargeApproved, ChargeRejected, ChargeUnavailable {}

record ChargeApproved(String transactionId)
        implements ChargeResult {
    ChargeApproved {
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalArgumentException(
                    "Transaction ID is required");
        }
    }
}

record ChargeRejected(String reason)
        implements ChargeResult {}

record ChargeUnavailable(String errorCode)
        implements ChargeResult {}
```

Các record trên tự là `final`, phù hợp yêu cầu của sealed hierarchy. Nếu một permitted subtype là class hoặc interface không phải record, nó cần khai báo đường đi kế thừa rõ ràng bằng `final`, `sealed` hoặc `non-sealed` (tùy kiểu và vai trò). Những kiểu **được phép trực tiếp** triển khai/kế thừa sealed type phải tuân thủ giới hạn về module/package của Java.

```mermaid
flowchart TD
    R["sealed interface ChargeResult"] --> A["record ChargeApproved<br/>final"]
    R --> B["record ChargeRejected<br/>final"]
    R --> C["record ChargeUnavailable<br/>final"]
```

**Không thể tự ý thêm `class FakeChargeResult implements ChargeResult` trong test** nếu nó không thuộc danh sách kiểu con được phép. Đây chính là ý nghĩa của `sealed`: giữ tập biến thể được kiểm soát. Nếu bạn muốn người dùng thư viện hay plugin tùy ý mở rộng, sealing một API công khai có thể là lựa chọn không phù hợp.

### `final`, `sealed` và `non-sealed` khác nhau ra sao?

| Từ khóa | Ý nghĩa | Trường hợp dùng |
| --- | --- | --- |
| `final` | Không cho lớp con tiếp tục kế thừa. | Lá của hierarchy; record mặc định final. |
| `sealed` | Chỉ cho các kiểu con trực tiếp được liệt kê/cho phép. | Trạng thái nghiệp vụ có tập biến thể chủ đích hữu hạn. |
| `non-sealed` | Dỡ bỏ hạn chế sealed ở nhánh đó. | Chủ ý mở rộng một nhánh sau khi kế thừa sealed type. |

Không phải mọi hierarchy đều nên sealed. Với **PaymentGateway**, **Repository** và các cổng phụ thuộc cần được thay bằng fake/mock trong nhiều dự án, **interface thông thường** thường là lựa chọn linh hoạt hơn. Với **ChargeResult** là loại kết quả nghiệp vụ hữu hạn, sealed giúp diễn đạt rằng người dùng cần xét các trạng thái đã biết.

### Java 17 và pattern matching: tránh dựa vào preview

Java 17 hỗ trợ `instanceof` pattern matching ổn định:

```java
ChargeResult result = new ChargeApproved("TX-101");

if (result instanceof ChargeApproved approved) {
    System.out.println(approved.transactionId());
} else if (result instanceof ChargeRejected rejected) {
    System.out.println(rejected.reason());
} else if (result instanceof ChargeUnavailable unavailable) {
    System.out.println(unavailable.errorCode());
}
```

**Pattern matching cho `switch` với sealed type chưa phải tính năng ổn định của Java 17**; trên Java 17 nó nằm trong preview. Không nên viết tài liệu Java 17 yêu cầu `switch (result) { case ChargeApproved a -> ... }` mà quên cờ preview và thiết lập build. Từ Java 21, pattern matching cho `switch` đã được chuẩn hóa và có thể giúp trình biên dịch kiểm tra tính đầy đủ của các nhánh sealed hierarchy. Trong ví dụ Java 17 ở bài này, ta dùng `if/else if` với `instanceof`.

Hãy nhớ: `if/else if` **không có bảo đảm exhaustiveness ở thời điểm biên dịch** như một pattern switch phù hợp. Khi thêm subtype mới, test cần bổ sung ca tương ứng và SUT cần xử lý nhánh đó theo hợp đồng.

## 5. Ví dụ hoàn chỉnh: record làm dữ liệu thật, sealed type làm kết quả thật

Trong ví dụ thanh toán, `PaymentService` là **SUT** thật. Nó nhận `PaymentRequest` thật, gọi `PaymentGateway` bên ngoài và chỉ xuất bản `ReceiptIssued` khi gateway trả kết quả `ChargeApproved`.

Những thành phần dưới đây có thể đặt vào một tệp Java package-private cùng package khi thực hành; record và sealed interface được hỗ trợ ổn định trên Java 17.

### Mã sản xuất

```java
import java.util.Objects;

record PaymentRequest(String orderId, long amountVnd) {
    PaymentRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}

sealed interface ChargeResult
        permits ChargeApproved, ChargeRejected, ChargeUnavailable {}

record ChargeApproved(String transactionId) implements ChargeResult {
    ChargeApproved {
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalArgumentException(
                    "Transaction ID is required");
        }
    }
}

record ChargeRejected(String reason) implements ChargeResult {}
record ChargeUnavailable(String errorCode) implements ChargeResult {}

record ReceiptIssued(String orderId, String transactionId, long amountVnd) {}

interface PaymentGateway {
    ChargeResult charge(PaymentRequest request);
}

interface ReceiptPublisher {
    void publish(ReceiptIssued receipt);
}

final class PaymentService {
    private final PaymentGateway gateway;
    private final ReceiptPublisher publisher;

    PaymentService(PaymentGateway gateway, ReceiptPublisher publisher) {
        this.gateway = gateway;
        this.publisher = publisher;
    }

    ChargeResult pay(PaymentRequest request) {
        Objects.requireNonNull(request, "request");

        ChargeResult result = gateway.charge(request);

        if (result instanceof ChargeApproved approved) {
            publisher.publish(new ReceiptIssued(
                    request.orderId(),
                    approved.transactionId(),
                    request.amountVnd()));
            return result;
        }

        if (result instanceof ChargeRejected
                || result instanceof ChargeUnavailable) {
            // Thất bại hoặc chưa xác định: không phát biên lai thành công.
            return result;
        }

        // Ví dụ này coi kết quả null là lỗi hợp đồng của collaborator.
        throw new IllegalStateException("Unexpected charge result");
    }
}
```

Mỗi loại có một trách nhiệm rõ ràng:

| Loại | Vai trò | Có nên mock trong unit test của `PaymentService`? |
| --- | --- | --- |
| `PaymentRequest` | Dữ liệu đầu vào có invariant | **Không cần.** Tạo record thật. |
| `ChargeApproved`, `ChargeRejected`, `ChargeUnavailable` | Các trạng thái kết quả nghiệp vụ | **Không cần.** Trả record thật từ stub của gateway. |
| `ReceiptIssued` | Sự kiện đầu ra của SUT | **Không cần.** Dùng record thật làm giá trị kỳ vọng. |
| `PaymentGateway` | Cổng thanh toán bên ngoài | **Nên cô lập** bằng mock/stub hoặc fake phù hợp. |
| `ReceiptPublisher` | Cổng phát sự kiện bên ngoài | **Nên cô lập** bằng mock; verify tương tác quan trọng. |
| `PaymentService` | SUT được kiểm thử | **Không mock.** Chạy logic thật. |

Sơ đồ luồng nghiệp vụ:

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["PaymentService thật"]
    S --> G["PaymentGateway mock<br/>trả ChargeResult thật"]
    G --> A{"Sealed ChargeResult"}
    A -->|ChargeApproved| P["ReceiptPublisher mock<br/>phải nhận ReceiptIssued"]
    A -->|ChargeRejected| N["Không phát biên lai"]
    A -->|ChargeUnavailable| N
```

Sealed hierarchy giúp mô hình hóa hợp đồng đầu ra của gateway. Nó **không tự thực thi quy tắc** “chỉ xuất biên lai khi thành công”; logic này vẫn nằm trong `PaymentService` và được kiểm chứng bởi unit test.

## 6. Unit test JUnit 5 + Mockito cho từng nhánh sealed type

Giả sử dự án đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Tạo `PaymentServiceTest.java` cùng package với các kiểu sản xuất:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptPublisher publisher;

    private PaymentService sut;

    @BeforeEach
    void setUp() {
        sut = new PaymentService(gateway, publisher);
    }

    @Test
    void approvedPaymentPublishesReceiptWithExactData() {
        // Arrange: giá trị thật, chỉ cô lập cổng phụ thuộc.
        PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
        when(gateway.charge(request))
                .thenReturn(new ChargeApproved("TX-101"));

        // Act: chạy SUT thật.
        ChargeResult actual = sut.pay(request);

        // Assert: record equality kiểm tra trạng thái.
        assertEquals(new ChargeApproved("TX-101"), actual);

        // Đây là tương tác nghiệp vụ quan trọng.
        verify(gateway).charge(
                new PaymentRequest("ORD-7", 300_000L));
        verify(publisher).publish(
                new ReceiptIssued("ORD-7", "TX-101", 300_000L));
    }

    @Test
    void rejectedPaymentMustNotPublishSuccessfulReceipt() {
        PaymentRequest request = new PaymentRequest("ORD-8", 200_000L);
        ChargeRejected rejected = new ChargeRejected("Limit exceeded");
        when(gateway.charge(request)).thenReturn(rejected);

        ChargeResult actual = sut.pay(request);

        assertEquals(rejected, actual);
        verifyNoInteractions(publisher);
    }

    @Test
    void unavailablePaymentMustNotPublishSuccessfulReceipt() {
        PaymentRequest request = new PaymentRequest("ORD-9", 120_000L);
        ChargeUnavailable unavailable = new ChargeUnavailable("TIMEOUT");
        when(gateway.charge(request)).thenReturn(unavailable);

        ChargeResult actual = sut.pay(request);

        assertEquals(unavailable, actual);
        verifyNoInteractions(publisher);
    }

    @Test
    void nullGatewayResultFailsFastWithoutPublishing() {
        PaymentRequest request = new PaymentRequest("ORD-10", 90_000L);
        when(gateway.charge(request)).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> sut.pay(request));
        verifyNoInteractions(publisher);
    }

    @Test
    void nullRequestFailsBeforeGatewayIsContacted() {
        assertThrows(NullPointerException.class, () -> sut.pay(null));
        verifyNoInteractions(gateway, publisher);
    }
}
```

### Giải thích cách kiểm thử

**Ca thành công:** stub `PaymentGateway` trả `new ChargeApproved("TX-101")` — đây là **record thật**, không cần mock kiểu sealed. SUT kiểm tra biến thể và phát `ReceiptIssued` thật. `assertEquals` và `verify` bảo vệ đúng mã đơn, mã giao dịch, số tiền. Nhờ `equals` của record, không cần captor chỉ để so sánh từng component đã biết.

**Ca từ chối:** stub trả `ChargeRejected`, rồi kiểm tra SUT trả đúng trạng thái và **không xuất biên lai thành công**. `verifyNoInteractions(publisher)` là một khẳng định có ý nghĩa, không phải bước kiểm tra nội bộ tùy ý.

**Ca không sẵn sàng:** stub trả `ChargeUnavailable`, SUT vẫn không phát biên lai. Trong ứng dụng thanh toán thực tế, “gateway timeout” **không đồng nghĩa chắc chắn chưa trừ tiền**; trạng thái có thể cần đối soát, retry an toàn hoặc idempotency. Ví dụ này chỉ kiểm tra rằng SUT không phát **biên lai thành công** khi chưa có xác nhận thành công.

**Ca kết quả `null`:** mẫu `sealed interface` không cấm Java reference mang `null`. Bởi thế, SUT phải quyết định cách xử lý `null` từ một collaborator lỗi hợp đồng. Ở ví dụ, nó ném `IllegalStateException`. Test không dùng `assertEquals` trên `null` như một trạng thái nghiệp vụ được phép.

**Ca request `null`:** `Objects.requireNonNull` từ chối trước khi chạm gateway. Test xác nhận không có I/O ở nhánh bị từ chối sớm.

Lưu ý `MockitoExtension` hỗ trợ khởi tạo và quản lý mock cho từng test; ở đây không cần giả lập hoặc subclass record/final class.

## 7. Khi nào cần `ArgumentCaptor` với record?

Không phải lúc nào record cũng đủ để so sánh trực tiếp. Nếu SUT tạo một sự kiện với nhiều component, trong đó một số giá trị phát sinh khi runtime, `ArgumentCaptor` giúp đọc đúng đối số đã gửi.

Ví dụ thay **một dòng** xác minh `ReceiptIssued` trong test thành công bằng:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;

ArgumentCaptor<ReceiptIssued> captor =
        ArgumentCaptor.forClass(ReceiptIssued.class);

verify(publisher).publish(captor.capture());

ReceiptIssued issued = captor.getValue();
assertEquals("ORD-7", issued.orderId());
assertEquals("TX-101", issued.transactionId());
assertEquals(300_000L, issued.amountVnd());
```

Đây là **trích đoạn đặt trong test đã chạy SUT**, không phải một file Java độc lập. `capture()` thu đối số trên lời gọi `publish` đã được `verify`; `getValue()` trả đối số được bắt gần nhất.

**Khi nào nên dùng?** Khi cần kiểm tra riêng vài trường, kiểm tra quan hệ giữa dữ liệu, hoặc đối tượng có component không tiện so sánh toàn bộ. Khi biết chính xác mọi giá trị như ví dụ này, `verify(publisher).publish(new ReceiptIssued(...))` vẫn ngắn hơn.

### Sealed type không thay thế matcher

Giả sử muốn kiểm tra gateway trả một loại kết quả cụ thể; có thể dùng `assertInstanceOf` của JUnit Jupiter và sau đó đọc component:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

ChargeResult actual = sut.pay(request);
ChargeApproved approved =
        assertInstanceOf(ChargeApproved.class, actual);
assertEquals("TX-101", approved.transactionId());
```

Đoạn này giả định đã stub gateway trả `ChargeApproved` cho một `request` hợp lệ và dùng ở nhánh thành công; nó là **lựa chọn thay thế** một phần assertion trong test đầy đủ. `assertEquals(new ChargeApproved("TX-101"), actual)` còn ngắn và kiểm tra đủ giá trị. Hãy chọn câu khẳng định làm rõ yêu cầu, không thêm matcher/captor chỉ vì có thể.

## 8. Mockito với record và sealed type: giới hạn kỹ thuật

### Record là final: có mock được không?

Record là `final`. Mockito hiện đại có khả năng mock một số final class/record khi cơ chế mock maker hỗ trợ (ví dụ Mockito 5 sử dụng inline mock maker mặc định trong cấu hình phổ biến). Tuy nhiên, khả năng này **phụ thuộc phiên bản, mock maker, cấu hình runtime và môi trường chạy**, nên không nên mặc định mọi dự án có thể `mock(MyRecord.class)`.

Quan trọng hơn, với **record thuần dữ liệu**, mock thường gây **mất ý nghĩa của phép kiểm tra**:

```java
// Phản ví dụ: bỏ qua dữ liệu và invariant của record.
PaymentRequest mockedRequest = mock(PaymentRequest.class);
when(mockedRequest.orderId()).thenReturn("ORD-7");
when(mockedRequest.amountVnd()).thenReturn(300_000L);
```

Đoạn trên là minh họa phản ví dụ khi runtime hỗ trợ final mocking. Nó không chạy constructor xác thực của `PaymentRequest` và chỉ kiểm tra cách Mockito trả những giá trị đã stub. Thay bằng:

```java
PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
```

Như vậy test luôn dùng dữ liệu có invariant thật và tận dụng so sánh theo giá trị.

### Có mock trực tiếp sealed interface không?

**Không nên coi `mock(ChargeResult.class)` là lựa chọn mặc định.** Java giới hạn những class được phép triển khai `ChargeResult`, khiến mock maker dựa trên subclass không thể tùy ý tạo implementation. Với một số cấu hình Mockito/mock maker, mock sealed interface còn có thể không được hỗ trợ hoặc không ổn định. Dù có workaround, mock kiểu kết quả thường không mang lại giá trị học thuật so với tạo các biến thể thật.

Cách bền hơn trong bài này:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
ChargeResult approved = new ChargeApproved("TX-101");

when(gateway.charge(request)).thenReturn(approved);
```

`PaymentGateway` là **interface thường**, phù hợp để cô lập. `ChargeApproved` là **giá trị thật** của miền nghiệp vụ. Không cần tạo một lớp `FakeChargeResult` ngoài danh sách `permits` — hành động đó sẽ vi phạm ràng buộc của Java.

### Sealed type có phù hợp làm interface cho repository/gateway không?

Cần xem xét khả năng mở rộng:

- **Domain result hữu hạn:** `ChargeResult` với approved/rejected/unavailable rất hợp lý khi muốn kiểm soát các trạng thái và hướng tới xử lý đầy đủ.
- **Extension point bên ngoài:** `PaymentGateway` hoặc `Repository` thường cần nhiều implementation (production, test fake, adapter môi trường). Sealing có thể gây khó khăn không cần thiết.
- **Thiết kế thư viện công khai:** thêm một subtype mới trong sealed hierarchy có thể thay đổi giả định của mã client, nhất là với pattern switch đầy đủ ở Java 21+. Phải cân nhắc phiên bản API và khả năng tương thích.

Đừng đồng nhất **cần dùng Mockito** với **cần tránh Java record/sealed**. Cả hai tương thích nếu đặt đúng trách nhiệm: **giá trị thật trong domain, double ở boundary**.

## 9. Record và sealed type không tự bảo đảm toàn bộ tính đúng đắn

### Record không thay thế validation hay mô hình trạng thái

Record giúp mô tả giá trị, nhưng nếu không viết invariant, `new PaymentRequest("", -1L)` vẫn hợp lệ về cú pháp. Một record chứa `List` mutable không tự deep immutable. Record chứa mảng không tự so sánh nội dung. Nếu dùng record cho DTO qua JSON, ORM hoặc messaging, cần kiểm tra hỗ trợ của framework đang dùng: cách binding constructor, serialization, mapping và khả năng tạo proxy khác nhau giữa các thư viện/phiên bản. Không nên chọn record chỉ vì giảm boilerplate mà bỏ qua cách hệ thống thực tế khởi tạo nó.

### Sealed type không cấm null hay lỗi phân nhánh nghiệp vụ

`ChargeResult` là sealed nhưng `gateway.charge(request)` vẫn có thể trả `null` nếu collaborator sai hợp đồng, đặc biệt khi test dùng mock chưa stub. `sealed` không tự ngăn trường hợp này. Việc xử lý đầy đủ các trạng thái cũng không tự xảy ra nếu SUT chỉ dùng `if (result instanceof ChargeApproved)` rồi bỏ qua các nhánh còn lại. Ở Java 17, việc dùng `instanceof` không ép lập trình viên xử lý đủ mọi biến thể.

Ngoài ra, ý nghĩa nghiệp vụ của `ChargeUnavailable` phải được định nghĩa rõ: lỗi timeout có thể là **chưa biết kết quả**, không hẳn là **giao dịch bị từ chối**. Đó là phân biệt miền nghiệp vụ mà sealed type làm nổi bật, nhưng code và test vẫn phải thực hiện hành vi xử lý phù hợp.

### Thay đổi component ảnh hưởng equality và contract

Nếu thêm `currency` hoặc `timestamp` vào record `ReceiptIssued`, constructor, `equals` và `toString` do Java sinh có thể thay đổi hành vi kiểm tra. Test so sánh toàn bộ record sẽ bắt được thay đổi đó — điều này tốt **khi component mới thuộc hợp đồng**. Nếu timestamp kỹ thuật không quan trọng với bài test, `ArgumentCaptor` hoặc assertion chọn lọc có thể tránh buộc test phụ thuộc vào chi tiết ngoài phạm vi.

Ngược lại, nếu sửa sealed hierarchy bằng cách thêm `ChargePending`, những test chỉ kiểm tra ba trạng thái cũ có thể vẫn xanh dù SUT chưa xử lý trạng thái mới. Nên cập nhật use case, logic xử lý và ca test tương ứng khi mở rộng các biến thể.

## 10. Chọn assertion và test double theo vai trò

Từ góc nhìn Mockito, **vai trò test double không được quyết định bởi tên thư viện**. Một đối tượng `@Mock PaymentGateway` có thể:

- Đóng **vai trò stub** khi `when(gateway.charge(request)).thenReturn(new ChargeApproved(...))` điều khiển đầu vào gián tiếp của SUT.
- Đóng **vai trò mock/test spy** khi `verify(gateway).charge(request)` kiểm tra lời gọi có ý nghĩa.
- Một **fake gateway** tự viết có thể trả kết quả dựa trên trạng thái in-memory nếu nhiều bài test cần hành vi lặp lại; nhưng fake đó nên implements `PaymentGateway`, không giả mạo subtype của `ChargeResult`.
- Không cần `Mockito.spy(realRecord)` để quan sát một record: record là dữ liệu, không phải collaborator có hành vi cần partial mocking.

### Quy tắc quyết định nhanh

| Câu hỏi | Lựa chọn tốt để bắt đầu |
| --- | --- |
| Đầu vào chỉ mang dữ liệu và có invariant? | Record thật, constructor và assertion theo giá trị. |
| Kết quả có một số biến thể nghiệp vụ rõ ràng? | Sealed interface + các record/class được phép. |
| SUT gọi mạng, database hoặc broker? | Interface port thông thường + Mockito mock/fake. |
| Cần mô phỏng trạng thái approved/rejected/unavailable? | `thenReturn` các subtype thật từ mock gateway. |
| Cần bảo vệ nội dung sự kiện đầu ra? | `verify` với record kỳ vọng; `ArgumentCaptor` nếu cần soi từng trường. |
| Có cần kiểm tra mọi helper/constructor? | Thường không; kiểm tra kết quả và tác dụng phụ thuộc hợp đồng. |
| Muốn test không dễ vỡ khi refactor? | Tránh mock DTO/record, tránh ràng buộc số lần gọi nội bộ, tách logic thuần và boundary. |

Đặc biệt, một đối tượng `ChargeApproved` chỉ mô tả kết quả; nó **không phải “stub” chỉ vì được trả từ stubbing**. **Stub** ở đây là hành vi trả lời của `PaymentGateway` được cấu hình bằng Mockito. Điều này giúp phân biệt rõ **dữ liệu nghiệp vụ** và **công cụ thay thế phụ thuộc**.

## 11. Bài tập thực hành

**Bài 1.** Record này có thật sự bất biến sâu không?

```java
record CustomerView(java.util.List<String> tags) {}
```

**Gợi ý:** Không. Field `tags` là final nhưng danh sách có thể mutable. Nếu yêu cầu không thay đổi danh sách, compact constructor có thể dùng `List.copyOf(tags)`; nếu từng phần tử cũng mutable, vẫn cần cân nhắc deep copying.

**Bài 2.** Vì sao dùng `verify(publisher).publish(new ReceiptIssued(...))` thường không cần `ArgumentCaptor`?

**Gợi ý:** `ReceiptIssued` là record có `equals` so sánh các component. Nếu toàn bộ giá trị kỳ vọng đã biết, verify trực tiếp rõ và gọn. Captor hữu ích khi cần đọc riêng vài trường hoặc kiểm tra quan hệ động.

**Bài 3.** Một test viết `class FakeChargeResult implements ChargeResult` nhưng `FakeChargeResult` không nằm trong `permits`. Điều gì xảy ra?

**Gợi ý:** Java từ chối vì sealed interface không cho phép một kiểu con trực tiếp ngoài danh sách được phép. Hãy tạo subtype thật như `ChargeRejected`, hoặc đưa khả năng fake vào interface port `PaymentGateway`.

**Bài 4.** Với `ChargeResult result` trên Java 17, dùng `instanceof` pattern có phải bật preview không?

**Đáp án:** Không. `instanceof` pattern matching ổn định trên Java 17. Nhưng pattern matching trong `switch` với record/sealed type chưa phải tính năng ổn định của Java 17; tránh dùng cú pháp Java 21 trong ví dụ ghi rõ yêu cầu Java 17.

**Bài 5.** Nếu gateway trả `ChargeUnavailable("TIMEOUT")`, có thể lập tức kết luận khách chưa bị trừ tiền không?

**Đáp án:** Không. Một timeout có thể khiến trạng thái thực tế chưa xác định. Test ví dụ chỉ chứng minh SUT **không phát biên lai thành công khi chưa có xác nhận**, còn xử lý đối soát/idempotency cần chính sách và test riêng.

**Bài 6.** Hai record chứa hai mảng byte khác tham chiếu nhưng cùng nội dung có `equals` mặc định bằng nhau không?

**Đáp án:** Không. Mảng Java dùng identity equality theo mặc định. Cần biểu diễn value type phù hợp hoặc kiểm tra nội dung bằng `assertArrayEquals` sau khi lấy dữ liệu thực.

**Bài 7.** Tại sao không mock `PaymentRequest` rồi stub `orderId()` và `amountVnd()`?

**Đáp án:** Vì khi đó test không kiểm tra constructor/invariant thật, lại phải viết thừa stubbing. Tạo `new PaymentRequest(...)` đơn giản hơn và đúng vai trò value object.

**Bài 8.** Sau khi bổ sung một trạng thái `ChargePending` vào sealed hierarchy, chỉ sửa `permits` đã đủ chưa?

**Gợi ý:** Chưa. Cần khai báo kiểu con mới hợp lệ, xem lại các điểm xử lý trạng thái (đặc biệt các pattern switch exhaustive), bổ sung hành vi SUT và unit test ứng với hợp đồng mới.

## Ghi nhớ

**Record** phù hợp cho dữ liệu có cấu trúc, constructor/invariant rõ, so sánh theo giá trị và test dễ đọc; nhưng record **chỉ bất biến nông**, nên phải cẩn thận với collection, mảng và component mutable. **Sealed type** phù hợp mô hình hóa tập trạng thái nghiệp vụ có kiểm soát; nó không tự xử lý `null` hay bảo đảm mọi nhánh logic đúng. Trong unit test Java với Mockito, hãy **tạo các record và biến thể sealed thật, mock/fake các cổng phụ thuộc thông thường**, rồi dùng `assertEquals`, `assertThrows`, `verify` và `ArgumentCaptor` khi thực sự cần kiểm tra hợp đồng hành vi. Lựa chọn kiểu dữ liệu đúng chỗ sẽ giúp test vừa rõ ràng, vừa ít vỡ khi refactor.
