# `replay`, `verify` và `reset` trong vòng đời kiểm thử

## Mục tiêu học tập

Khi thực hành test double cho unit test Java, **Mockito** thường cho phép viết `when(...).thenReturn(...)`, gọi SUT, sau đó `verify(mock)...` mà không cần chuyển trạng thái mock bằng tay. **EasyMock** có mô hình khác: người viết test khai báo **kỳ vọng trong pha record**, chuyển mock sang **pha replay**, gọi mã thật đang kiểm thử, rồi **verify** các kỳ vọng. Khi cần tái sử dụng mock, `reset` đưa mock về trạng thái ghi kỳ vọng mới.

Trong chương **EasyMock** của module thực hành mock, stub, fake, spy, argument matcher và verification, bạn sẽ:

- Giải thích chính xác vòng đời **record → replay → exercise → verify**.
- Hiểu vì sao các lời gọi lên mock trước `replay` là **khai báo kỳ vọng**, không phải hành động của SUT.
- Sử dụng `EasyMock.expect(...).andReturn(...).once()`, `expectLastCall()` cho phương thức `void` và `EasyMock.replay(...)/verify(...)`.
- Đọc lỗi khi thiếu hoặc thừa lời gọi, sai đối số hay gọi mock ở pha không phù hợp.
- Phân biệt `createMock`, `createStrictMock`, `createNiceMock` và phạm vi kiểm tra của từng loại.
- Biết `reset` xóa kỳ vọng/lịch sử của chu kỳ cũ và **không tự verify** các kỳ vọng còn thiếu.
- Tổ chức fixture bằng JUnit 5, giữ test độc lập, tránh lạm dụng `reset` trong `@AfterEach`.
- So sánh với Mockito để chuyển đổi tư duy khi đọc hoặc bảo trì bộ test EasyMock.
- Chọn assertion và verification **vừa đủ** để phát hiện lỗi nghiệp vụ mà không ràng buộc mọi chi tiết triển khai.

## 1. Vì sao EasyMock có pha `replay`?

Với Mockito, một lời gọi như:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

được diễn đạt như **stubbing**, còn các lời gọi trong quá trình thực thi SUT được Mockito ghi nhận để kiểm tra sau đó. EasyMock phân biệt **pha chuẩn bị kỳ vọng** và **pha chạy mock** rõ ràng hơn.

```text
Tạo mock
   ↓
RECORD: ghi những lời gọi được mong đợi và câu trả lời của mock
   ↓
replay(mock): chốt kỳ vọng, chuyển sang trả lời khi SUT gọi mock
   ↓
EXERCISE: gọi SUT thật; mock tiếp nhận lời gọi thực tế
   ↓
verify(mock): kiểm tra các kỳ vọng đã được đáp ứng
   ↓
[reset(mock) nếu thật sự muốn khai báo một chu kỳ mới]
```

**Ba quy tắc cơ bản:**

1. Trong **record**, `mock.method(...)` được EasyMock hiểu là đang **định nghĩa tương tác dự kiến**. Nó không có nghĩa SUT đã thực hiện hành vi đó.
2. Sau `replay`, khi SUT gọi phương thức, EasyMock sẽ kiểm tra lời gọi theo các expectation và trả dữ liệu/ngoại lệ đã ghi.
3. `verify` kiểm tra xem các expectation bắt buộc có được đáp ứng đầy đủ không; một số lỗi như **lời gọi không mong đợi** có thể bị phát hiện **ngay khi SUT gọi mock**, trước khi đến `verify`.

Không nhầm `replay` trong EasyMock với **phát lại yêu cầu nghiệp vụ** (idempotency/retry). Ở đây nó chỉ là tên bước chuyển trạng thái của mock.

## 2. Bảng so sánh vòng đời EasyMock và Mockito

| Nhu cầu | EasyMock | Mockito |
|---|---|---|
| Tạo instance mock | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` |
| Stub method trả giá trị | `expect(mock.get("x")).andReturn(v)` trong **record** | `when(mock.get("x")).thenReturn(v)` |
| Chuẩn bị lời gọi `void` | `mock.send(...); expectLastCall()` | `verify(mock).send(...)` sau Act; `doThrow(...)` nếu muốn stub lỗi |
| Kích hoạt mock cho SUT | **`replay(mock)` bắt buộc** theo vòng đời EasyMock chuẩn | Không có bước `replay` tương ứng |
| Xác minh kỳ vọng đã ghi | `verify(mock)` | `verify(mock).method(...)` |
| Xóa state để khai báo lại | `reset(mock)` | `reset(mock)` (thường không khuyến khích) |
| Mặc định với lời gọi không mong đợi | Mock bình thường thường **báo lỗi** | Mock chưa stub thường trả giá trị mặc định |
| Kiểm tra thứ tự | `createStrictMock` hoặc control có thứ tự | `InOrder` khi thứ tự là hợp đồng |

**Đừng chuyển code cơ học**: `verify(mock)` của EasyMock xác minh **các expectation đã record**, không giống cú pháp Mockito `verify(mock).someMethod(...)` dùng để chỉ ra lời gọi cần xác minh.

## 3. SUT mẫu: báo giá rồi gửi biên lai

Ta dùng một đối tượng Java thật chứa logic:

- Từ chối mã sản phẩm rỗng hoặc số lượng không dương.
- Tra đơn giá qua một cổng dữ liệu.
- Từ chối đơn giá không hợp lệ.
- Tính tổng và gửi biên lai qua một cổng có side effect.
- Trả tổng tiền cho caller.

```java
interface PriceCatalog {
    long priceCents(String sku);
}

interface ReceiptChannel {
    void send(String email, long totalCents);
}

final class CheckoutService {
    private final PriceCatalog catalog;
    private final ReceiptChannel channel;

    CheckoutService(PriceCatalog catalog, ReceiptChannel channel) {
        this.catalog = catalog;
        this.channel = channel;
    }

    long checkout(String sku, int quantity, String email) {
        if (sku == null || sku.isBlank()
                || quantity <= 0
                || email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        long unitPrice = catalog.priceCents(sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        channel.send(email, total);
        return total;
    }
}
```

Trong mọi test dưới đây, **`CheckoutService` là SUT thật**. `PriceCatalog` và `ReceiptChannel` là những phụ thuộc được thay bằng EasyMock mock. Mock service sẽ làm mất chính logic validation, phép nhân và quyết định gửi biên lai mà bài học muốn bảo vệ.

## 4. Test hoàn chỉnh: Record → Replay → Exercise → Verify

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutEasyMockTest {
    @Test
    void calculatesTotalAndSendsReceipt() {
        // 1. Tạo hai mock độc lập.
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);

        CheckoutService service =
            new CheckoutService(catalog, channel);

        // 2. RECORD: định nghĩa kỳ vọng.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();

        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        // 3. REPLAY: chuyển cả hai mock sang chế độ chạy.
        replay(catalog, channel);

        // 4. EXERCISE: gọi SUT thật.
        long total =
            service.checkout("SKU-7", 2, "an@example.com");

        // 5. ASSERT kết quả nghiệp vụ.
        assertEquals(5_000L, total);

        // 6. VERIFY: kiểm tra các kỳ vọng đã ghi.
        verify(catalog, channel);
    }
}
```

Các dòng quan trọng:

- `expect(catalog.priceCents("SKU-7"))`: lời gọi được đánh giá ở **pha record**, để EasyMock biết method và đối số nào được mong đợi.
- `andReturn(2_500L)`: xác định giá trị mock sẽ trả ở **pha replay**.
- `once()`: yêu cầu lời gọi xảy ra **đúng một lần**; đây là ràng buộc có ý nghĩa khi chỉ được gửi một biên lai.
- `channel.send(...)`: vì phương thức trả `void`, test không thể đưa lời gọi vào `expect(...)` theo cách của method trả giá trị.
- `expectLastCall().once()`: gắn số lần mong đợi cho **lời gọi mock vừa record**.
- `replay(catalog, channel)`: nếu quên, SUT gọi mock vẫn bị hiểu là tiếp tục **ghi expectation** hoặc gây lỗi trạng thái.
- `verify(catalog, channel)`: phát hiện kỳ vọng bắt buộc chưa được đáp ứng.

**Quan trọng:** dòng `channel.send("an@example.com", 5_000L)` trong pha record **không gửi email thật**. Nó là một lời gọi lên **mock** để ghi lại expectation.

### Vì sao phải dùng cả assertion và verify?

Nếu test chỉ `verify` lời gọi gửi biên lai với tổng `5_000L`, vẫn có thể bỏ sót lỗi **giá trị trả về cho caller**. Ngược lại, nếu chỉ `assertEquals(5_000L, total)`, SUT có thể quên gọi `channel.send(...)` nhưng test vẫn PASS.

Hai bằng chứng bổ sung nhau:

1. **Assertion** bảo vệ kết quả của `CheckoutService`.
2. **Verification** bảo vệ hợp đồng giao tiếp với dependency, ở đây là gửi đúng một biên lai chứa tổng tiền chính xác.

## 5. Pha record không phải pha Act

Sai lầm hay gặp là nghĩ rằng mọi lần gọi mock trong test đều được xem là tương tác thực tế. Ví dụ:

```java
PriceCatalog catalog = createMock(PriceCatalog.class);

// Đây là một lời gọi trong RECORD, không phải SUT đã đọc giá.
expect(catalog.priceCents("SKU-7")).andReturn(2_500L);

// Chưa có replay, cũng chưa có lời gọi từ CheckoutService.
```

Sau `replay`, EasyMock mới bắt đầu kiểm tra các lời gọi **thực tế của SUT** so với kỳ vọng vừa khai báo.

Nếu muốn test rằng SUT **không đọc giá khi input sai**, đừng record một lời gọi giá rồi mong `verify` xem đó là lời gọi của SUT. Hãy **không record** lời gọi lên catalog, cho mock vào replay, rồi gọi SUT với input sai.

## 6. Test validation: không có interaction nào được phép

Khi input không hợp lệ, service phải ném exception **trước khi gọi** catalog hoặc channel:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutValidationEasyMockTest {
    @Test
    void rejectsInvalidInputWithoutCallingCollaborators() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        // RECORD: không có lời gọi nào được kỳ vọng.
        replay(catalog, channel);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(" ", 2, "an@example.com")
        );

        // Không có kỳ vọng chưa dùng và không có lời gọi bất ngờ.
        verify(catalog, channel);
    }
}
```

Ở đây EasyMock **normal mock** không được chuẩn bị để cho phép lời gọi không mong đợi. Nếu SUT vô tình gọi `catalog.priceCents(...)` trong pha replay, EasyMock có thể ném `AssertionError` ngay tại lời gọi đó; `assertThrows(IllegalArgumentException.class, ...)` không chấp nhận loại lỗi sai. Vì vậy test phát hiện lỗi validation đi qua dependency.

Không cần record/stub một giá `2_500L` mà nhánh validation sẽ không sử dụng. Đặt stubbing đúng vào từng kịch bản khiến test ngắn, tránh kỳ vọng thừa và dễ bảo trì.

## 7. `verify` bắt các lời gọi chưa đủ — không chỉ lời gọi sai

Một test có thể chưa đáp ứng hết những expectation đã record mà không gặp lỗi ở thời điểm chạy SUT. Ví dụ dự kiến đọc catalog **hai lần**, nhưng SUT chỉ đọc một lần:

```java
PriceCatalog catalog = createMock(PriceCatalog.class);

expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .times(2);

replay(catalog);

// Mới có một lời gọi:
assertEquals(2_500L, catalog.priceCents("SKU-7"));

// Phải FAIL: còn thiếu một lời gọi so với times(2).
verify(catalog);
```

Đây là **ví dụ cố tình FAIL** để quan sát hành vi `verify`, không phải một bài test cần đưa nguyên trạng vào CI.

Một vài chế độ đếm lời gọi:

| Cú pháp trên expectation | Ý nghĩa cơ bản |
|---|---|
| `once()` | Chính xác một lời gọi |
| `times(2)` | Chính xác hai lời gọi |
| `times(1, 3)` | Từ một đến ba lời gọi |
| `anyTimes()` | Cho phép không hoặc nhiều lời gọi |
| `atLeastOnce()` | Một hoặc nhiều lời gọi |

Tùy kiểu expectation, khi số lần **vượt mức** hoặc xuất hiện một lời gọi không được mong đợi, EasyMock có thể báo lỗi ngay lúc gọi mock trong replay. Khi số lần **chưa đủ**, `verify` thường là bước phát hiện.

**Đừng chỉ thêm `times(2)` vì implementation hiện tại đọc catalog hai lần.** Nếu số lượt đọc không thuộc hợp đồng nghiệp vụ, ràng buộc này khiến test dễ vỡ khi refactor tối ưu hoặc thêm cache.

## 8. Phương thức `void` và `expectLastCall()`

Với method trả giá trị, EasyMock dùng:

```java
expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
```

Với method `void`:

```java
channel.send("an@example.com", 5_000L);
expectLastCall().once();
```

**Hai dòng `void` cần đặt liền nhau về ý nghĩa:** `expectLastCall()` điều chỉnh lời gọi mock vừa được ghi gần nhất. Nếu bạn thêm nhiều lời gọi mock khác chen giữa rồi mới viết `expectLastCall()`, test có thể điều chỉnh **sai expectation**.

Nếu muốn giả lập lỗi từ một method `void`:

```java
channel.send("an@example.com", 5_000L);
expectLastCall()
    .andThrow(new IllegalStateException("mail provider down"))
    .once();
```

Đây vẫn là **pha record**. Ngoại lệ chỉ được ném khi SUT thực hiện lời gọi khớp trong **pha replay**.

### Test lỗi gửi biên lai

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutChannelFailureTest {
    @Test
    void propagatesChannelFailure() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();
        channel.send("an@example.com", 5_000L);
        expectLastCall()
            .andThrow(new IllegalStateException("mail provider down"))
            .once();

        replay(catalog, channel);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-7", 2, "an@example.com")
        );

        assertEquals("mail provider down", error.getMessage());
        verify(catalog, channel);
    }
}
```

`verify` vẫn có thể PASS dù SUT ném ngoại lệ: các lời gọi được mong đợi đã xảy ra, còn exception là hành vi do test khai báo. **Không nhầm** “kỳ vọng tương tác đã đạt” với “nghiệp vụ đã thành công”.

Nếu bạn cần kiểm tra chính sách **không gửi biên lai khi catalog không có giá**, hãy record chỉ lời gọi catalog trả `0L`, không record lời gửi.

## 9. Khi dependency trả giá trị lỗi

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutUnavailablePriceTest {
    @Test
    void skipsSendingReceiptWhenPriceUnavailable() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        expect(catalog.priceCents("SKU-7"))
            .andReturn(0L)
            .once();
        // RECORD: không có expectation cho channel.send(...).

        replay(catalog, channel);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-7", 2, "an@example.com")
        );

        verify(catalog, channel);
    }
}
```

Test này minh họa cách EasyMock mô tả **tương tác phủ định**: không record lời gọi lên channel khi nhánh lỗi không được gửi. Với normal mock, một lời gửi bất ngờ sẽ bị từ chối khi SUT thực thi.

Khi kiểm thử với Mockito, cùng hợp đồng thường dùng `verifyNoInteractions(channel)`. Không cần ép hai framework phải viết cú pháp giống nhau.

## 10. `reset` làm gì trong vòng đời EasyMock?

`reset(mock)` đưa một EasyMock mock về **pha record ban đầu**, xóa expectation, trạng thái lời gọi và kết quả verification đang được lưu của chu kỳ trước. Nó **không tự gọi `verify`** trước khi xóa.

```text
Record kỳ vọng A
   ↓
replay(mock)
   ↓
SUT gọi mock, expectation A được xử lý
   ↓
verify(mock)       ← kiểm tra expectation A
   ↓
reset(mock)        ← xóa state A, quay lại Record
   ↓
Record kỳ vọng B
   ↓
replay(mock)
   ↓
SUT gọi mock lần nữa
   ↓
verify(mock)       ← kiểm tra expectation B
```

**Cảnh báo:** nếu bạn gọi `reset` trước `verify` để “dọn cho sạch” thì các kỳ vọng chưa được đáp ứng của chu kỳ trước có thể bị xóa **mà không tạo ra lỗi verification**. Vì vậy, `reset` tuyệt đối không phải cách thay thế `verify`.

### Ví dụ hợp lệ nhưng không phải cách mặc định nên dùng

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.reset;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class EasyMockResetCycleTest {
    @Test
    void canStartSecondRecordReplayCycleOnSameMock() {
        PriceCatalog catalog = createMock(PriceCatalog.class);

        // Chu kỳ thứ nhất.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();
        replay(catalog);
        assertEquals(2_500L, catalog.priceCents("SKU-7"));
        verify(catalog);

        // Xóa state cũ và trở lại chế độ record.
        reset(catalog);

        // Chu kỳ thứ hai: cấu hình mới, expectation mới.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(3_000L)
            .once();
        replay(catalog);
        assertEquals(3_000L, catalog.priceCents("SKU-7"));
        verify(catalog);
    }
}
```

Test trên minh họa **cơ chế API `reset`**. Nhưng nếu đang kiểm tra hai hành vi nghiệp vụ độc lập, tốt hơn thường là **viết hai `@Test`**, mỗi test tạo mock mới. Dùng `reset` giữa một test dài có thể làm mất tính rõ ràng của Given/When/Then và khiến phát hiện lỗi khó hơn.

### Những điều `reset` không làm

- Không khôi phục dữ liệu database hay nội dung file thật.
- Không hoàn tác side effect SUT đã thực hiện trên object thật.
- Không xác minh các expectation cũ trước khi xóa.
- Không biến mock thành một loại dependency khác.
- Không thay thế cleanup cho resource thật như `ExecutorService`, socket hoặc tệp tạm.

## 11. Vì sao không nên `reset` theo thói quen trong `@AfterEach`?

Một mẫu dễ gây khó bảo trì:

```java
@AfterEach
void tearDown() {
    reset(catalog, channel);
}
```

Nếu `reset` được gọi **mà không có `verify`**, các expectation chưa đạt có thể bị xóa trước khi được kiểm tra. Test có thể kết thúc mà thiếu bằng chứng cho những tương tác bắt buộc.

Ngay cả khi bạn đặt `verify` trước `reset` trong `@AfterEach`, test có thể bị khó đọc vì điều kiện của từng kịch bản bị tách khỏi phần Then. Với một test thất bại sẵn vì assertion, lỗi verification ở cleanup cũng có thể làm việc chẩn đoán khó hơn.

**Ưu tiên:**

1. Tạo mock **mới cho từng test**.
2. Record những expectation riêng của kịch bản.
3. `replay` trước khi gọi SUT.
4. Assert kết quả và `verify` trước khi kết thúc test.
5. Chỉ dùng `reset` nếu **chính test** có lý do thật để chứng minh nhiều chu kỳ trên cùng mock.

JUnit Jupiter mặc định tạo instance test theo `PER_METHOD`, nên field test thông thường không cần `reset` để cô lập test tiếp theo. Nếu dùng `@TestInstance(PER_CLASS)`, tránh tái sử dụng state của mock qua các test; tạo mock lại trong `@BeforeEach` vẫn rõ ràng hơn.

## 12. Tổ chức fixture với JUnit 5 `@BeforeEach`

Khi một lớp có nhiều test dùng chung SUT/dependency, có thể khởi tạo mock mới ở `@BeforeEach` nhưng giữ expectation trong từng test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutWithLifecycleTest {
    private PriceCatalog catalog;
    private ReceiptChannel channel;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Khởi tạo MỚI ở mỗi test.
        catalog = createMock(PriceCatalog.class);
        channel = createMock(ReceiptChannel.class);
        service = new CheckoutService(catalog, channel);
    }

    @Test
    void completesSuccessfulCheckout() {
        expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        replay(catalog, channel);
        assertEquals(
            5_000L,
            service.checkout("SKU-7", 2, "an@example.com")
        );
        verify(catalog, channel);
    }

    @Test
    void rejectsInvalidRequestBeforeReadingCatalog() {
        // Không record tương tác nào vì request sai từ đầu.
        replay(catalog, channel);
        org.junit.jupiter.api.Assertions.assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("", 2, "an@example.com")
        );
        verify(catalog, channel);
    }
}
```

**Điểm hay của fixture này:** `@BeforeEach` chỉ chuẩn bị **cấu trúc chung**, còn kỳ vọng nằm ngay ở test liên quan. Không cần `@AfterEach` chỉ để reset mock.

Nếu các test cần expectation hoàn toàn khác nhau, việc tập trung chúng trong `@BeforeEach` có thể tạo ràng buộc thừa và khiến test validation không còn đọc độc lập được. Đây là vấn đề tương tự **shared stubbing** trong Mockito, chỉ khác cách EasyMock thực thi expectation.

## 13. `createMock`, `createStrictMock` và `createNiceMock`

EasyMock cung cấp các loại mock liên quan đến việc **xử lý lời gọi ngoài expectation** và **thứ tự tương tác**.

| Cách tạo | Đặc trưng | Nên dùng khi |
|---|---|---|
| `createMock(Port.class)` | **Normal mock**: kiểm tra các expected calls, thông thường không ép thứ tự các lời gọi | **Lựa chọn mặc định** cho nhiều unit test |
| `createStrictMock(Port.class)` | Kiểm tra expectation theo **thứ tự đã record** | Thứ tự lời gọi là **hợp đồng quan trọng** |
| `createNiceMock(Port.class)` | Chấp nhận một số lời gọi không mong đợi và trả giá trị mặc định | Chỉ cho trường hợp cần khoan dung có chủ đích |

### Normal mock: đếm và đối số, không ép thứ tự

Giả sử service hợp lệ có thể kiểm tra cache trước hoặc sau khi đọc một metadata port. Nếu thứ tự không ảnh hưởng kết quả, dùng `createMock` thay vì `createStrictMock` để tránh test vỡ khi refactor.

Tuy vậy, normal mock **vẫn kiểm tra sự hiện diện, đối số và số lần gọi** của những expectation được record. “Không ép thứ tự” không đồng nghĩa “mọi lời gọi đều được phép”.

### Strict mock: chỉ khi trình tự là hợp đồng

```java
import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface TransferPort {
    void reserve(String id);
    void commit(String id);
}

TransferPort transfer = createStrictMock(TransferPort.class);

// RECORD: thứ tự được coi là quan trọng.
transfer.reserve("TX-1");
expectLastCall().once();

transfer.commit("TX-1");
expectLastCall().once();

replay(transfer);

// EXERCISE: đúng thứ tự.
transfer.reserve("TX-1");
transfer.commit("TX-1");

verify(transfer);
```

Đây là ví dụ cơ chế **strict order** trên một mock. Nếu thứ tự `reserve → commit` là một quy tắc thật, strict mock có ý nghĩa. Nhưng nếu chỉ là hai lời gọi độc lập, nó có thể buộc test FAIL khi code thay thứ tự mà nghiệp vụ không đổi.

Nếu cần kiểm tra thứ tự **giữa nhiều mock**, nên tìm hiểu shared `IMocksControl`/strict control phù hợp; tạo hai strict mock **riêng** không mặc nhiên bảo đảm trật tự toàn cục giữa hai object.

### Nice mock: dễ che giấu lời gọi ngoài dự kiến

```java
import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;

PriceCatalog catalog = createNiceMock(PriceCatalog.class);
replay(catalog);

// Không có expectation riêng: nice mock có thể trả 0L.
long value = catalog.priceCents("UNKNOWN");
```

Nếu SUT nhìn giá trị mặc định `0L` như “hết hàng”, test có thể PASS dù đã gọi nhầm SKU. Nice mock **không phải mặc định an toàn** cho logic nhạy cảm như thanh toán, phân quyền, giao dịch hoặc ghi dữ liệu.

Việc khoan dung với **lời gọi không mong đợi** không đồng nghĩa mọi expectation đã record được bỏ qua. Nếu ghi kỳ vọng bắt buộc rồi không đáp ứng, `verify` vẫn cần được hiểu theo luật expectation của EasyMock.

## 14. Số lần gọi và argument matcher: đừng khóa chặt chi tiết nội bộ

EasyMock có argument matcher như `eq(...)` và `anyString()` khi record expectation. Ví dụ:

```java
import static org.easymock.EasyMock.anyString;
import static org.easymock.EasyMock.expect;

expect(catalog.priceCents(anyString()))
    .andReturn(2_500L)
    .once();
```

Nhưng matcher quá rộng có thể che bug: SUT gọi `"WRONG-SKU"` cũng khớp `anyString()`. Nếu nghiệp vụ yêu cầu đúng SKU, hãy dùng giá trị cụ thể:

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .once();
```

Với method nhiều tham số, khi sử dụng argument matcher trong cùng lời gọi, hãy dùng matcher phù hợp cho **tất cả tham số** theo quy tắc EasyMock, tránh trộn tùy tiện một matcher với literal.

Ví dụ:

```java
import static org.easymock.EasyMock.eq;
import static org.easymock.EasyMock.expectLastCall;

channel.send(eq("an@example.com"), eq(5_000L));
expectLastCall().once();
```

Các matcher chỉ có ý nghĩa trong **bối cảnh ghi expectation**. Không dùng `eq("SKU-7")` như một cách “tạo dữ liệu” bình thường ngoài EasyMock rồi mong nó trả về string thực.

## 15. Lỗi khi gọi sai pha: nên chẩn đoán thế nào?

| Hiện tượng | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| Test chạy nhưng `verify` báo thiếu lời gọi | SUT không thực hiện đủ expected calls | Kiểm tra logic SUT, số lần/đối số record |
| SUT gọi mock bị `AssertionError` ngay | Có lời gọi không mong đợi, sai đối số, thừa số lần hoặc sai thứ tự | Đối chiếu expectation với yêu cầu thật |
| Quên `replay` | Mock còn ở pha record, SUT không nhận câu trả lời theo dự kiến | `replay` **mọi mock liên quan** trước Act |
| Gọi `expect(...)` sau `replay` | Đang cố khai báo expectation trong replay | Khai báo trong record; nếu cần chu kỳ mới, `verify` rồi `reset` |
| Dùng `expect(mock.voidMethod())` | Java không cho truyền lời gọi `void` làm giá trị | Gọi `voidMethod()` trong record rồi `expectLastCall()` |
| Dùng `expectLastCall()` sau sai lời gọi | Expectation cuối không phải method `void` muốn chỉnh | Đặt ngay sau lời gọi mock cần cấu hình |
| `reset` trước `verify` làm test “xanh” bất thường | Expectation còn thiếu đã bị xóa | `verify` trước `reset` hoặc tách test |
| `createNiceMock` che lỗi đối số | Lời gọi không mong đợi được cho qua với default | Dùng normal mock và dữ liệu cụ thể |
| `createStrictMock` FAIL sau refactor hợp lệ | Thứ tự internal được record quá chặt | Dùng normal mock nếu thứ tự không thuộc hợp đồng |
| `verify` không thấy một email thật | Dependency là mock, không thực hiện I/O | Integration test adapter/mail provider thật khi cần |
| `@BeforeEach` chia sẻ quá nhiều expectation | Các kịch bản không có cùng Given | Tạo mock chung, record expectation trong mỗi test |

### Một quy trình chẩn đoán gọn

1. Kiểm tra test có **đúng một đoạn record** trước `replay` hay không.
2. Kiểm tra đã gọi `replay` trên **toàn bộ** mock mà SUT sử dụng chưa.
3. Xác định lỗi xuất hiện **trong Act** hay **ở `verify`**.
4. So sánh đối số và số lần đã record với hợp đồng nghiệp vụ.
5. Nếu lỗi liên quan thứ tự, xem có thật sự cần `createStrictMock` hay không.
6. Nếu muốn làm test PASS bằng cách reset/nice/anyTimes, hãy chắc chắn không che một bug thật.

## 16. `EasyMockSupport` và quản lý nhiều mock

Khi test có nhiều mock, EasyMock cung cấp `EasyMockSupport` để tạo và quản lý nhóm mock cùng nhau bằng các thao tác như `replayAll()`, `verifyAll()`, `resetAll()`.

Ví dụ dùng JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;

import org.easymock.EasyMockSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutWithEasyMockSupportTest extends EasyMockSupport {
    private PriceCatalog catalog;
    private ReceiptChannel channel;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        catalog = createMock(PriceCatalog.class);
        channel = createMock(ReceiptChannel.class);
        service = new CheckoutService(catalog, channel);
    }

    @Test
    void handlesSuccessfulCheckout() {
        expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        replayAll();

        assertEquals(
            5_000L,
            service.checkout("SKU-7", 2, "an@example.com")
        );

        verifyAll();
    }
}
```

`EasyMockSupport` giúp giảm lặp danh sách mock, nhưng nó **không làm mất yêu cầu chuyển pha**. Khi thêm một mock vào fixture, cần quản lý expectation/vòng đời của nó rõ ràng.

**Lưu ý khi dùng `resetAll()`:** nó cũng xóa kỳ vọng của nhóm mock. Đừng gọi để thay `verifyAll()` hoặc như cách “dọn sau test” vô điều kiện.

Khi lớp test đơn giản, dùng trực tiếp `replay(catalog, channel)` và `verify(catalog, channel)` có thể minh bạch hơn một base class.

## 17. EasyMock và Mockito: chuyển tư duy giữa hai framework

Một team có thể có test legacy viết bằng EasyMock và test mới bằng Mockito. Điều cần nắm không chỉ là đổi tên API mà là đổi **tư duy xác minh**.

### EasyMock: expectation được khai báo trước Act

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .once();
channel.send("an@example.com", 5_000L);
expectLastCall().once();

replay(catalog, channel);

long result = service.checkout(
    "SKU-7", 2, "an@example.com"
);
assertEquals(5_000L, result);
verify(catalog, channel);
```

### Mockito: stubbing trước Act, verification sau Act

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

long result = service.checkout(
    "SKU-7", 2, "an@example.com"
);
assertEquals(5_000L, result);
verify(channel).send("an@example.com", 5_000L);
```

Đoạn Mockito giả định `catalog` và `channel` là **Mockito mocks**, không phải EasyMock mocks. Không trộn `EasyMock.replay(...)` với các mock tạo bằng Mockito, hoặc `Mockito.verify(...)` trên mock tạo bằng EasyMock rồi mong hoạt động tương đương.

**So sánh trọng tâm:**

- EasyMock dùng **record/replay**: kỳ vọng cả lời gọi `void` có thể được ghi **trước** Act.
- Mockito thường dùng **stub/act/verify**: `when(...)` chuẩn bị phản hồi, `verify(mock).method(...)` xác nhận interaction **sau** Act.
- `EasyMock.verify(mock)` kiểm tra kỳ vọng đã ghi; `Mockito.verify(mock).method(...)` chỉ rõ lời gọi muốn xác nhận.
- Với Mockito hiện đại, `STRICT_STUBS` có thể cảnh báo stub thừa; EasyMock có quy tắc riêng về expectation và số lần gọi.

Đừng kết luận framework nào “đúng” chỉ từ số dòng code. Hãy giữ test rõ ràng, kiểm tra đầu ra thật của SUT và kiểm soát tương tác ở đúng ranh giới.

## 18. Khi nào một expectation tạo test dễ vỡ?

Xem đoạn:

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .times(3);
```

Nếu yêu cầu nghiệp vụ chỉ là “giá cuối cùng phải bằng 5.000 đồng”, thì ép service **đọc catalog đúng ba lần** có thể là ràng buộc không cần thiết. Một refactor thêm cache hoặc gộp truy vấn sẽ khiến test FAIL dù kết quả vẫn chính xác.

Ngược lại, khi gửi biên lai hoặc trừ tiền, “**chỉ một lần**” có thể là hợp đồng quan trọng để tránh side effect trùng:

```java
channel.send("an@example.com", 5_000L);
expectLastCall().once();
```

Hãy tự hỏi từng expectation:

- **Đối số** có mang ý nghĩa nghiệp vụ (mã khách hàng, số tiền, email) hay chỉ là chi tiết nội bộ?
- **Số lần** gọi có quan trọng với chi phí, idempotency, hiệu ứng bên ngoài không?
- **Thứ tự** có cần để bảo đảm tính đúng đắn, hay chỉ phản ánh code đang được viết theo thứ tự đó?
- Nếu thay implementation nhưng không đổi hành vi quan sát được, **test có nên tiếp tục PASS không**?

Đó là cách dùng EasyMock để bảo vệ hợp đồng, không biến mock thành bản sao của implementation.

## 19. Bài tập mutation: thử làm sai SUT

Các phép biến đổi sau chỉ dùng trong môi trường học tập. Sau khi kiểm tra test có FAIL, **khôi phục mã đúng**.

### Mutation A — bỏ gửi biên lai

```diff
- channel.send(email, total);
  return total;
```

Test `calculatesTotalAndSendsReceipt` có thể vẫn đạt assertion `5_000L`, nhưng `verify(channel)` phải FAIL vì expectation gửi biên lai chưa đạt. Đây là ví dụ verification bảo vệ một side effect thật sự quan trọng.

### Mutation B — truyền sai số tiền

```diff
- channel.send(email, total);
+ channel.send(email, 0L);
```

Trong pha replay, EasyMock normal mock có thể báo **unexpected method call** vì đối số khác expectation `5_000L`. Test không nên sửa expectation thành `anyLong()` chỉ để PASS nếu số tiền là hợp đồng.

### Mutation C — đọc catalog dư lần

```diff
  long unitPrice = catalog.priceCents(sku);
+ catalog.priceCents(sku); // Lời gọi thừa.
```

Với `once()`, EasyMock có thể phát hiện lời gọi thứ hai không được mong đợi. Nhưng điều này có phải lỗi nghiệp vụ không? Nếu chỉ là truy vấn thuần, số lượt đọc có thể không thuộc yêu cầu; kiểm thử đang **over-specify** và nên được nới đúng chỗ.

### Mutation D — bỏ validation

```diff
- if (sku == null || sku.isBlank() || quantity <= 0
-         || email == null || email.isBlank()) {
-     throw new IllegalArgumentException("Invalid checkout request");
- }
```

Test `rejectsInvalidInputWithoutCallingCollaborators` phải FAIL: không còn ném đúng exception hoặc SUT gọi dependency dù không có expectation.

## 20. Checklist vòng đời EasyMock

1. **Tạo mock mới cho kịch bản** và giữ SUT là object thật.
2. **Record** kỳ vọng chỉ cho những dependency/nhánh cần thiết.
3. Với method trả giá trị, dùng `expect(...).andReturn(...)` hoặc `andThrow(...)` phù hợp.
4. Với method `void`, gọi mock trong record rồi dùng `expectLastCall()`.
5. Chỉ quy định `once()`/`times(n)`/strict order khi **số lần hoặc thứ tự** thuộc hợp đồng.
6. **`replay(...)` tất cả mock** trước khi gọi SUT.
7. **Exercise** SUT thật, assert kết quả hoặc exception.
8. **`verify(...)` tất cả mock** có expectation bắt buộc, trước khi kết thúc test.
9. **Không `reset` để thay `verify`**; tạo mock mới ở test khác thay vì chia sẻ trạng thái.
10. Phân biệt normal/strict/nice và tránh cấu hình quá khoan dung khiến bug bị che.
11. Đừng chỉ verify interaction; assertion trên **logic nghiệp vụ** vẫn cần thiết.
12. Nếu có integration với database, email, HTTP, hãy nhớ mock không chứng minh hệ thống ngoài đã hoạt động.

## 21. Tự kiểm tra kiến thức

**Câu 1.** Trong EasyMock, `expect(catalog.priceCents("SKU-7")).andReturn(2500L)` có chứng minh SUT đã gọi catalog chưa?

**Đáp án:** Chưa. Nó chỉ **ghi expectation** trong pha record. Lời gọi thực tế cần xảy ra sau `replay`; `verify` xác nhận expectation đã được đáp ứng.

**Câu 2.** Nếu quên `replay(catalog)` trước khi SUT gọi catalog, vấn đề là gì?

**Đáp án:** Mock vẫn ở pha record, không thực hiện hợp đồng trả lời như lúc chạy. Test có thể báo lỗi trạng thái hoặc cho kết quả không đúng dự kiến; phải replay trước Act.

**Câu 3.** Muốn kỳ vọng `channel.send(...)` kiểu `void`, dùng API nào?

**Đáp án:** Gọi `channel.send(args)` trong pha record, sau đó `expectLastCall().once()`. Không dùng `expect(channel.send(...))` vì method `void` không tạo ra một giá trị để truyền vào `expect`.

**Câu 4.** `verify(mock)` được gọi để làm gì?

**Đáp án:** Kiểm tra các expectation đã record có được thực hiện đầy đủ hay không. Một số lỗi sai/thừa lời gọi có thể bị ném sớm ở pha replay.

**Câu 5.** `reset(mock)` có tự báo lỗi nếu một expectation của chu kỳ trước chưa được gọi không?

**Đáp án:** Không. Nó xóa trạng thái expectation/lời gọi và quay về record; phải `verify` trước khi `reset` nếu muốn bảo đảm chu kỳ trước đáp ứng đúng hợp đồng.

**Câu 6.** Khi nào `createStrictMock` có ích?

**Đáp án:** Khi thứ tự lời gọi **thực sự là hợp đồng**, như phải `reserve` trước `commit`. Không nên dùng chỉ để khóa thứ tự hiện tại của implementation.

**Câu 7.** Vì sao `createNiceMock` có thể khiến test xanh sai mục tiêu?

**Đáp án:** Nice mock có thể cho phép lời gọi ngoài expectation và trả giá trị mặc định, che việc SUT gọi nhầm đối số hoặc nhầm phương thức.

**Câu 8.** Có nên gọi `reset(catalog, channel)` trong mọi `@AfterEach` không?

**Đáp án:** Thường không. Tạo mock mới cho từng test và `verify` trong test liên quan rõ ràng hơn; reset vô điều kiện có thể xóa expectation chưa được kiểm tra.

**Câu 9.** `verify(channel)` PASS có chứng minh email thật đã gửi đi không?

**Đáp án:** Không. `channel` là mock. Test chỉ chứng minh SUT có lời gọi đúng như expectation; giao thức email/adapter thật cần integration test riêng.

### Ghi nhớ

- **EasyMock có vòng đời `record → replay → exercise → verify`**: thiếu `replay` hoặc `verify` dễ làm test mất ý nghĩa.
- **`expect(...).andReturn(...)`** khai báo lời gọi trả dữ liệu; method `void` dùng **`expectLastCall()`** sau lời gọi mock trong record.
- **`verify(mock)`** kiểm tra những expectation đã ghi; lỗi lời gọi sai/thừa cũng có thể xuất hiện ngay khi SUT chạy.
- **`reset(mock)`** xóa trạng thái và quay về record; **không** thay thế verification và không cần làm ở mọi `@AfterEach`.
- **Normal/strict/nice** mô tả mức kiểm soát kỳ vọng, thứ tự và lời gọi bất ngờ; chỉ siết hoặc nới khi phù hợp yêu cầu.
- Dù dùng EasyMock hay Mockito, hãy **giữ SUT thật, assert kết quả và verify side effect vừa đủ** để test phát hiện bug nhưng không dễ vỡ khi refactor.
