# Khi nào nên sửa thiết kế thay vì bổ sung kỹ thuật mocking

> **Chương:** Thiết kế dễ kiểm thử. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này giúp người học quyết định khi nào dùng test double/Mockito để cô lập phụ thuộc, và khi nào khó khăn trong unit test thực chất là dấu hiệu cần cải thiện thiết kế Java. Các kỹ thuật như stubbing, argument matcher, `verify` và `ArgumentCaptor` chỉ có giá trị khi phục vụ một yêu cầu kiểm thử rõ ràng.

## 1. Câu hỏi gốc: test khó vì cần kiểm soát phụ thuộc hay vì thiết kế chưa rõ trách nhiệm?

Hãy xem hai tình huống:

- **Tình huống A — Dùng mock là hợp lý:** `CheckoutService` nhận `PaymentGateway` qua constructor. Bài test cần mô phỏng gateway trả về mã giao dịch hoặc ném lỗi, sau đó xác nhận service xử lý đúng. Một Mockito mock/stub giải quyết đúng nhu cầu.
- **Tình huống B — Nên xem lại thiết kế:** `CheckoutService` tự tạo HTTP client, lấy thông tin cấu hình từ biến toàn cục, đọc đồng hồ hệ thống, lưu database và gửi email trong một phương thức dài. Để viết một test, người học phải mock constructor, static method, chuỗi lời gọi nhiều tầng và nhiều trạng thái nội bộ. Số lượng kỹ thuật mock đang bù đắp cho một ranh giới trách nhiệm khó kiểm soát.

Cả hai đều có thể kiểm thử bằng các công cụ hiện đại, nhưng sự khác biệt nằm ở **vấn đề cần giải quyết**. Nếu ranh giới giữa logic nghiệp vụ và hệ thống bên ngoài đã rõ, hãy dùng test double. Nếu ranh giới bị giấu hoặc một đối tượng có quá nhiều trách nhiệm, **thay đổi thiết kế ở mức vừa đủ** thường làm mã và test dễ bảo trì hơn.

Đừng dùng số lượng mock như một quy tắc cứng. Một lớp điều phối nhiều dependency có thể hợp lý. Điều quan trọng là các dependency đó có thể giải thích bằng trách nhiệm của lớp, được truyền từ ngoài vào, và các test mô tả hành vi thay vì các bước thực thi nội bộ.

## 2. Các dấu hiệu nên ưu tiên cải thiện thiết kế

| Dấu hiệu khi viết test | Khó khăn thực sự | Hướng xem xét |
| --- | --- | --- |
| Phải chặn `new HttpClient(...)`, `new JdbcRepository(...)` ngay trong phương thức nghiệp vụ | SUT tự quyết định cách khởi tạo phụ thuộc hạ tầng | Tách construction khỏi use; inject interface hoặc factory ở ranh giới phù hợp. |
| Cần mock `Instant.now()`, `UUID.randomUUID()` hoặc trạng thái toàn cục ở hầu hết test | Kết quả phụ thuộc nguồn dữ liệu không tất định và bị giấu | Inject `Clock`, nguồn ID hoặc đối tượng cung cấp dữ liệu khi thực sự cần điều khiển chúng. |
| Phải dùng `RETURNS_DEEP_STUBS` để stub `a.getB().getC().doWork()` | SUT biết quá sâu về cấu trúc collaborator | Đưa thao tác có nghĩa lên hợp đồng rõ ràng; cân nhắc wrapper/adapter hoặc phương thức cấp cao. |
| Cần spy chính SUT và stub một số phương thức nội bộ của nó | Một lớp đang ôm nhiều trách nhiệm hoặc test phụ thuộc cách cài đặt | Tách logic thuần khỏi I/O; di chuyển phần cộng tác thành dependency riêng. |
| Test phải `verify` hàng chục lời gọi, đúng thứ tự và số lần | Test đang mô tả thuật toán triển khai hơn là yêu cầu | Khẳng định output, trạng thái hoặc side effect nghiệp vụ; chỉ verify tương tác thuộc contract. |
| Mỗi nhánh nhỏ cần cấu hình 6–10 mock không liên quan | Phương thức có thể trộn validation, tính toán, gọi dịch vụ và chuyển đổi dữ liệu | Xem xét chia trách nhiệm; giữ phần điều phối ở mức vừa đủ. |
| Phải thêm setter/public method chỉ để test gọi được phương thức `private` | Thiếu seam kiểm thử phù hợp, hoặc đang kiểm tra chi tiết riêng tư | Kiểm tra hành vi qua API công khai; trích cộng tác thực sự độc lập nếu cần. |
| Mock của thư viện bên thứ ba rò rỉ khắp domain | Logic nghiệp vụ phụ thuộc trực tiếp chi tiết SDK | Đặt adapter/gateway mỏng để dịch API bên ngoài thành interface phù hợp miền nghiệp vụ. |

**Lưu ý:** đây là tín hiệu để đánh giá, không phải bằng chứng tuyệt đối rằng thiết kế sai. Mockito hiện đại hỗ trợ nhiều kiểu mock, gồm final class và trong điều kiện phù hợp cả static/constructor mocking. Khả năng mock được **không tự chứng minh** rằng nên dùng kỹ thuật đó ở mọi test.

## 3. Khung ra quyết định: dùng mock hay refactor?

Trước khi thêm một cách mock đặc biệt, hãy trả lời theo thứ tự:

1. **Hành vi cần bảo vệ là gì?** Ví dụ: “thanh toán thành công phải lưu biên nhận đúng mã giao dịch”; “lỗi gateway không được ghi dữ liệu”.
2. **Dependency nào tạo ra sự khó kiểm soát?** Xác định I/O, thời gian, ngẫu nhiên, môi trường, đối tượng có trạng thái hoặc API bên ngoài. Đừng mock những value object và hàm thuần chỉ vì chúng xuất hiện trong lời gọi.
3. **Đã có seam rõ ràng chưa?** Seam là điểm có thể thay collaborator mà không sửa thuật toán SUT, chẳng hạn constructor parameter, factory hoặc một interface miền nghiệp vụ.
4. **Kỹ thuật mock bổ sung có khiến test phụ thuộc vào chi tiết nội bộ không?** Nếu test phải biết SUT gọi phương thức nào trước, tạo đối tượng nào ở giữa hoặc truy cập bao nhiêu tầng, hãy cân nhắc refactor.
5. **Đổi thiết kế có làm tăng độ rõ ràng của production code không?** Một interface nhỏ ở ranh giới với cổng thanh toán thường hữu ích. Tạo interface cho từng value object, phép tính hoặc getter chỉ vì Mockito thường là quá mức.
6. **Chi phí và rủi ro refactor có phù hợp không?** Với legacy code hoặc API không thể sửa, mock kỹ thuật đặc biệt có thể là cầu nối tạm thời trong phạm vi nhỏ, kèm test bảo vệ hành vi hiện có.

Một cách ghi nhớ:

```text
Có thể phát biểu rõ hành vi cần test?
  ├─ Chưa → làm rõ yêu cầu/contract trước.
  └─ Có
       ↓
Dependency đã được đưa vào qua ranh giới dễ thay thế?
  ├─ Có → dùng stub, fake hoặc Mockito mock ở ranh giới đó.
  └─ Chưa
       ↓
Việc tách dependency có cải thiện cả production code?
  ├─ Có → refactor nhỏ, thêm seam rõ ràng, rồi viết test.
  └─ Chưa / chi phí quá cao
       → cân nhắc kỹ thuật mock có phạm vi hẹp;
         giữ test ở mức hành vi và ghi nhận điểm cần cải thiện.
```

## 4. Ví dụ 1: sửa ranh giới thay vì mock constructor và I/O

Giả sử một phương thức thanh toán thực hiện cả ba việc: tạo gateway HTTP, tạo store JDBC và tính kết quả.

### 4.1. Thiết kế ban đầu khó cô lập

Đoạn sau là **mã minh họa**; các lớp hạ tầng chưa được định nghĩa:

```java
public Receipt checkout(Order order) {
    PaymentGateway gateway = new HttpPaymentGateway(httpConfig);
    ReceiptStore store = new JdbcReceiptStore(dataSource);

    String transactionId = gateway.charge(order);
    Receipt receipt = new Receipt(order.id(), transactionId);
    store.save(receipt);
    return receipt;
}
```

Với cấu trúc này, test của `checkout` phải xử lý cách `HttpPaymentGateway` và `JdbcReceiptStore` được tạo. Nếu các adapter thật hoạt động ngay khi khởi tạo hoặc được gọi, unit test có nguy cơ dùng mạng và database. Test có thể dùng constructor mocking để chặn hai lệnh `new`, nhưng sẽ biết chi tiết cài đặt mà yêu cầu “lưu biên nhận sau thanh toán” không đòi hỏi.

**Thay đổi cần thiết:** chuyển trách nhiệm tạo adapter sang nơi lắp ghép ứng dụng (composition root), còn service chỉ sử dụng hợp đồng nhận qua constructor.

### 4.2. Thiết kế sau refactor

Đây là ví dụ Java 17 hoàn chỉnh ở mức lớp nghiệp vụ. Đặt mã dưới đây trong `src/main/java/training/mockdesign/CheckoutService.java`; các record và interface chỉ dùng trong package nên được khai báo package-private.

```java
package training.mockdesign;

import java.util.Objects;

record Order(String id, long amountInCents) {
    Order {
        if (id == null || id.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

record Receipt(String orderId, String transactionId) {}

interface PaymentGateway {
    String charge(Order order);
}

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway);
        this.store = Objects.requireNonNull(store);
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");
        String transactionId = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

Ở production, code bootstrap tạo `HttpPaymentGateway` và `JdbcReceiptStore` từ cấu hình thật, rồi truyền cả hai vào `new CheckoutService(gateway, store)`. Ở test, ta truyền stub/mock. Logic của `checkout` không cần biết collaborator được tạo theo cách nào.

Quan sát một chi tiết: `new Receipt(...)` **vẫn nằm trong SUT**. Đây là value object được tạo như một phần kết quả nghiệp vụ, không phải kết nối hạ tầng có tác dụng phụ. Không cần biến mọi lệnh `new` thành factory.

### 4.3. Test JUnit + Mockito sau refactor

Lưu trong `src/test/java/training/mockdesign/CheckoutServiceTest.java`. Ví dụ giả định project đã cấu hình JUnit Jupiter, Mockito và `mockito-junit-jupiter` tương thích.

```java
package training.mockdesign;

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
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void thanhToanThanhCongThiLuuBienNhanDungNoiDung() {
        Order order = new Order("O-17", 50_000);
        when(gateway.charge(order)).thenReturn("TX-42");
        CheckoutService sut = new CheckoutService(gateway, store);

        Receipt actual = sut.checkout(order);

        Receipt expected = new Receipt("O-17", "TX-42");
        assertEquals(expected, actual);
        verify(store).save(expected);
    }

    @Test
    void gatewayBaoLoiThiKhongLuuBienNhan() {
        Order order = new Order("O-18", 60_000);
        when(gateway.charge(order))
                .thenThrow(new IllegalStateException("gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class, () -> sut.checkout(order));
        verifyNoInteractions(store);
    }
}
```

Ở đây **Mockito là lựa chọn đúng**: ranh giới dependency đã rõ, test stub phản hồi từ gateway, rồi dùng assertion và `verify` để xác nhận quy tắc nghiệp vụ. Không cần mock constructor, database client hoặc lớp `Receipt`.

Test thành công kiểm tra hai yêu cầu: trả về biên nhận đúng và yêu cầu lưu đúng biên nhận. Test lỗi kiểm tra điều kiện không được lưu sau khi gateway thất bại. Không thêm `verify(gateway).charge(order)` hoặc `verifyNoMoreInteractions(...)` theo thói quen nếu chúng không bảo vệ một yêu cầu riêng.

### 4.4. Có cần ArgumentCaptor không?

Nếu `Receipt` có thể so sánh bằng `equals`, `verify(store).save(expected)` đã rõ và gọn. Chỉ dùng `ArgumentCaptor<Receipt>` khi phải khảo sát một object do SUT tạo mà không tiện so sánh nguyên object, ví dụ đối tượng chứa nhiều thuộc tính nhưng test chỉ quan tâm một số thuộc tính nghiệp vụ. Không biến captor thành cơ chế kiểm tra toàn bộ cấu trúc bên trong.

Tương tự, một matcher quá rộng như `verify(store).save(any())` có thể cho phép biên nhận sai vẫn khiến test pass. Nếu nội dung dữ liệu là yêu cầu, hãy kiểm tra đúng nội dung bằng đối số cụ thể, `argThat(...)` hoặc captor có mục đích.

## 5. Ví dụ 2: tách nguồn dữ liệu không tất định thay vì mock static ở khắp nơi

Giả sử `ReminderPlanner` tính thời điểm nhắc dựa trên `Instant.now()`:

```java
Instant nextAt(java.time.Duration delay) {
    return java.time.Instant.now().plus(delay);
}
```

Test kiểm tra chính xác `nextAt` sẽ phải tính toán theo thời gian đang trôi, đặt khoảng sai số hoặc cố can thiệp vào lời gọi static. Test dạng này dễ không ổn định và khó kiểm tra điều kiện ở ranh giới ngày/giờ.

Nếu thời gian là một phụ thuộc của quy tắc nghiệp vụ, Java đã có abstraction chuẩn **`Clock`**. Ta có thể đưa clock vào constructor:

```java
package training.mockdesign;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ReminderPlanner {
    private final Clock clock;

    public ReminderPlanner(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Instant nextAt(Duration delay) {
        Objects.requireNonNull(delay);
        if (delay.isZero() || delay.isNegative()) {
            throw new IllegalArgumentException("delay must be positive");
        }
        return clock.instant().plus(delay);
    }
}
```

Test **không cần Mockito**:

```java
package training.mockdesign;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReminderPlannerTest {
    @Test
    void tinhThoiDiemNhacCoDinh() {
        Instant fixed = Instant.parse("2026-01-01T09:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        ReminderPlanner planner = new ReminderPlanner(clock);

        Instant result = planner.nextAt(Duration.ofMinutes(30));

        assertEquals(Instant.parse("2026-01-01T09:30:00Z"), result);
    }
}
```

Ở production, composition root có thể dùng `new ReminderPlanner(Clock.systemUTC())`. Test dùng `Clock.fixed(...)` để kiểm soát thời gian, tạo ra một kết quả lặp lại được.

**Phân biệt vấn đề:** Nếu thời gian chỉ được dùng để ghi log và không tác động đến hành vi cần test, có thể không cần inject clock. Nếu thời gian ảnh hưởng chính sách hết hạn, hạn thanh toán hoặc múi giờ, việc thể hiện nó như dependency thường làm thiết kế rõ hơn.

Những trường hợp tương tự gồm ID tạo ngẫu nhiên (`Supplier<UUID>`), nguồn số ngẫu nhiên được kiểm soát hoặc bộ chọn ngôn ngữ theo môi trường. Chọn abstraction nhỏ nhất vừa đủ; đừng dựng một hệ thống provider phức tạp cho mọi giá trị.

## 6. Ví dụ 3: nhiều tầng mock báo hiệu phụ thuộc quá sâu

Xét đoạn giả định:

```java
String currency = customerClient
        .fetchCustomer(customerId)
        .getSettings()
        .getBillingProfile()
        .getCurrency();
```

Test có thể phải tạo bốn mock và stub từng bước, hoặc dùng `RETURNS_DEEP_STUBS` để ngắn hóa việc stub. Nhưng service chỉ cần biết **đồng tiền thanh toán của khách hàng**; việc đi qua `Settings` và `BillingProfile` là chi tiết mô hình của client.

Hướng refactor có thể là một cổng có ý nghĩa:

```java
public interface BillingPreferences {
    String currencyFor(String customerId);
}
```

Khi đó SUT chỉ gọi `billingPreferences.currencyFor(customerId)`. Adapter bên ngoài chịu trách nhiệm truy cập API khách hàng, duyệt cấu trúc dữ liệu và xử lý định dạng. Test nghiệp vụ stub trực tiếp kết quả `currencyFor(...)`.

Lợi ích không chỉ là giảm số mock. Service cũng bớt phụ thuộc cấu trúc lồng nhau của SDK, nên việc SDK đổi tên `getSettings()` hoặc thêm một tầng DTO sẽ ảnh hưởng chủ yếu tới adapter.

**Không nên refactor máy móc:** Nếu SUT thực sự có trách nhiệm xử lý cấu trúc phân cấp đó, việc kiểm tra từng tầng có thể là hợp lý. Chỉ tạo wrapper khi nó biểu diễn một **hành vi hữu ích tại ranh giới**, chứ không phải chỉ để che một dòng code.

## 7. Khi nào thêm kỹ thuật mocking vẫn tốt hơn refactor?

Không phải test khó nào cũng là vấn đề thiết kế. Những trường hợp dưới đây thường có lý do chính đáng để dùng Mockito hoặc test double trực tiếp:

| Tình huống | Lựa chọn thực tế | Vì sao |
| --- | --- | --- |
| SUT đã nhận dependency qua constructor, chỉ cần mô phỏng thành công/lỗi | `when(...).thenReturn(...)`, `thenThrow(...)` hoặc stub viết tay | Ranh giới đã rõ; thêm abstraction không tạo thêm giá trị. |
| Gửi sự kiện, email hoặc ghi lệnh đến cổng bên ngoài là yêu cầu | `verify(...)` đúng lời gọi/đối số cần thiết | Tương tác với collaborator là một phần hành vi quan sát được. |
| SUT tạo object rồi chuyển cho collaborator, cần kiểm tra dữ liệu của object đó | `ArgumentCaptor` hoặc `argThat(...)` | Kiểm tra side effect nghiệp vụ mà không cần lộ object từ SUT chỉ để test. |
| Một adapter bên thứ ba khó thay thế và API không nằm trong quyền sửa | Mock một wrapper nhỏ hoặc mock trực tiếp SDK nếu đơn giản, ổn định | Refactor rộng có thể vượt quá phạm vi bài toán. |
| Mã legacy có rủi ro sửa cao và chưa có test bảo vệ | Dùng mock static/constructor **trong phạm vi hẹp** để tạo test đặc tả trước | Giúp khóa hành vi hiện tại trước khi tách trách nhiệm từng bước. |
| Một object thật có phần lớn hành vi đơn giản, chỉ một nhánh cần kiểm soát | Cân nhắc spy có chủ đích, nếu phương thức thật không gây side effect không mong muốn | Không nhất thiết thay toàn bộ đối tượng bằng mock; phải hiểu sự khác biệt giữa spy và mock. |

Mockito có thể cung cấp static mocking trong một phạm vi có quản lý (ví dụ cơ chế `mockStatic`) và constructor mocking (`mockConstruction`) trong môi trường/phụ thuộc tương thích. Những công cụ này hữu ích cho legacy hoặc code không thể thay đổi. Tuy nhiên, mỗi test sử dụng chúng cần được đọc theo **phụ thuộc đang bị chặn**, tránh để chúng trở thành cách mặc định vượt qua thiết kế không rõ ràng.

Với spy, hãy nhớ `when(spy.method())` có thể gọi phương thức thật khi cấu hình. Nếu dùng spy và cần tránh lời gọi thật lúc stub, cân nhắc cú pháp `doReturn(value).when(spy).method()`. Không dùng spy để che việc SUT đang làm quá nhiều công việc độc lập.

## 8. Đừng để kiểm thử tương tác trở thành bản sao của implementation

Một test như sau dễ vỡ nếu yêu cầu chỉ là “trả về tổng tiền đúng”:

```java
verify(discountPolicy).loadRules(customerId);
verify(discountPolicy).calculate(order);
verify(taxService).compute(order);
verify(roundingService).round(any());
verifyNoMoreInteractions(discountPolicy, taxService, roundingService);
```

Nếu refactor gộp hai bước tính hoặc thay đổi thứ tự hai phép toán độc lập mà **kết quả vẫn đúng**, test có thể fail dù hành vi công khai không thay đổi. Test cũng không tự khẳng định số tiền là đúng.

Ngược lại, có những tương tác là **contract thực sự**:

- Thanh toán thất bại thì **không được** lưu biên nhận và không được gửi thông báo thành công.
- Một lệnh chuyển tiền phải gửi **đúng một lần** tới cổng thanh toán, vì gọi hai lần có thể gây giao dịch trùng.
- Sau khi lưu, một sự kiện có nội dung nghiệp vụ xác định phải được công bố, nếu đó là cam kết hệ thống.

Trong các trường hợp này, `verify`, `times(1)` hoặc kiểm tra thứ tự có thể đúng; cần giải thích rõ **vì sao số lần/thứ tự là yêu cầu**, thay vì mặc định mọi cuộc gọi đều phải được đóng đinh. Với yêu cầu giao dịch không được lặp do retry, test tương tác nên đi kèm kiểm thử các cơ chế idempotency ở mức thích hợp.

Một tiêu chí thực dụng:

> Nếu đổi cách tính hoặc cách tổ chức mã mà vẫn giữ contract khiến test fail, hãy kiểm tra lại test. Nếu đổi thứ tự/số lần gọi làm thay đổi hành vi quan sát được hoặc tính an toàn nghiệp vụ, xác minh tương tác đó có thể là thiết yếu.

## 9. Cách refactor có kiểm soát để tránh thay đổi hành vi

Ưu tiên **một seam tại một thời điểm**. Không nên viết lại toàn bộ service chỉ vì test hiện tại có nhiều mock.

1. **Chốt hành vi trước:** Liệt kê đầu vào, kết quả, ngoại lệ và side effect cần bảo toàn. Nếu có thể, bổ sung characterization test hoặc test mức tích hợp đang chạy được để ghi nhận hành vi cũ.
2. **Xác định nguyên nhân khó kiểm thử:** dependency tự tạo, I/O ẩn, thời gian ngầm định, trạng thái dùng chung, chuỗi gọi SDK hay nhiều trách nhiệm cùng nằm trong một lớp?
3. **Chọn điểm tách nhỏ:** constructor injection cho dependency bắt buộc; factory khi thực sự cần tạo đối tượng theo từng thao tác; `Clock` cho thời gian; adapter cho SDK.
4. **Dời wiring về ranh giới ứng dụng:** Đặt cấu hình, tài nguyên và chọn implementation vào composition root; bảo đảm vòng đời client, transaction và connection vẫn đúng.
5. **Giữ thuật toán và ý nghĩa side effect:** Không vô tình đổi thứ tự thanh toán/lưu dữ liệu, thay exception, bỏ retry, thay transaction boundary hoặc thay quy tắc xử lý lỗi.
6. **Thay test phức tạp bằng test hành vi:** Dùng stub/mock tại seam mới, assert giá trị quan sát được; verify những hành động có ý nghĩa. Không giữ lại test chỉ kiểm tra internal call path nếu không có giá trị nghiệp vụ.
7. **Xác nhận nhiều tầng:** Unit test bảo vệ logic; integration/contract test bảo vệ adapter và wiring thật. Unit test với mock không đủ để chứng minh HTTP client, cấu hình hoặc database adapter hoạt động đúng.

### Sơ đồ lựa chọn phạm vi

```mermaid
flowchart TD
    A[Unit test khó viết hoặc dễ vỡ] --> B{Đã có ranh giới dependency rõ?}
    B -->|Có| C[Dùng stub/mock để điều khiển collaborator]
    B -->|Không| D{Tách seam có làm production code rõ hơn?}
    D -->|Có| E[Refactor nhỏ: inject dependency hoặc adapter]
    D -->|Chưa thể| F[Mock đặc biệt có phạm vi hẹp để bảo vệ legacy]
    E --> G[Test hành vi và kiểm tra wiring thật]
    C --> G
    F --> H[Ghi nhận nợ thiết kế; tiến tới seam khi phù hợp]
```

## 10. Các kiểu “sửa thiết kế để test được” dễ đi quá đà

Không phải thay đổi nào tăng khả năng mock cũng khiến thiết kế tốt hơn:

| Phản ứng quá mức | Rủi ro | Cách làm phù hợp hơn |
| --- | --- | --- |
| Tạo interface cho mọi lớp, kể cả value object | Tăng số tệp, số abstraction, giảm khả năng đọc code | Chỉ trừu tượng hóa dependency có nhiều implementation có ích hoặc cần ranh giới rõ. |
| Biến mọi phương thức private thành public | Mở rộng API không cần thiết, tạo cam kết mới | Kiểm tra hành vi qua public API; trích lớp riêng nếu có trách nhiệm độc lập. |
| Thêm `if (isTestMode)` để bỏ qua mạng/database | Production code chứa nhánh đặc biệt, khó tin cậy | Inject adapter để test thay implementation. |
| Bỏ hết `new` khỏi business code | Khiến việc tạo list/value object bình thường trở nên phức tạp | Chỉ tách construction có side effect, vòng đời hoặc biến thiên cần kiểm soát. |
| Dùng mock cho cả phép tính thuần | Test lặp lại logic của mock thay vì test phép tính | Dùng đối tượng thật và assert kết quả. |
| Tách một service thành nhiều lớp rất nhỏ chỉ để giảm số mock | Kiến trúc phân mảnh, khó lần theo nghiệp vụ | Tách theo trách nhiệm rõ ràng; đo lợi ích ở độ dễ hiểu và thay đổi. |
| Dùng mock mọi dependency rồi bỏ test integration | Sai wiring, cấu hình hoặc giao ước với hệ thống thật không được phát hiện | Kết hợp unit test với integration/contract test ở ranh giới bên ngoài. |

**Câu hỏi quyết định:** Sau refactor, một lập trình viên chỉ đọc production code có hiểu sự phân chia trách nhiệm tốt hơn không? Nếu thay đổi chỉ giúp Mockito “dễ stub” mà khiến thiết kế kém tự nhiên hơn, nên cân nhắc lại.

## 11. Bài thực hành và câu hỏi tự kiểm tra

### Bài A — Chẩn đoán trước khi mock

Một `InvoiceService.generate(invoiceId)` tự gọi `LocalDate.now()`, đọc `System.getenv("TAX_REGION")`, tạo `HttpTaxClient`, tính số thuế rồi gọi `SmtpMailClient.send(...)`. Bạn cần test “thuế tính đúng cho vùng đã chọn” và “nếu thuế lỗi thì không gửi email”.

Hãy xác định **ít nhất ba seam** có giá trị. Gợi ý: đưa ngày/tax region thành đầu vào hoặc provider có nghĩa; gói cổng thuế bằng interface; đưa cổng gửi mail qua constructor. Mô tả xem test thuế thuần có cần SMTP mock không, hay có thể tách phần tính thuế thành logic thuần.

**Tiêu chí đạt:** mỗi abstraction đề xuất có trách nhiệm rõ ràng trong production; test tạo được kịch bản thành công/lỗi mà không dùng mạng.

### Bài B — Chọn giữa verify và assertion

Trong ba yêu cầu sau, chọn cách kiểm chứng chính và giải thích:

1. `PriceCalculator.total(items)` trả đúng `12_500` xu.
2. `TransferService.transfer(...)` chỉ gọi `bankGateway.transfer(...)` một lần khi người dùng nhấn xác nhận.
3. `NotificationService` tạo thông báo có `recipientId` và `templateId` đúng rồi chuyển cho publisher.

Gợi ý: (1) assert giá trị, có thể không cần mock; (2) xác minh tương tác là yêu cầu; (3) verify đối số cụ thể, `argThat(...)` hoặc `ArgumentCaptor` nếu cần kiểm tra object sinh ra bên trong.

### Bài C — Quyết định có refactor hay không

Bạn đang bảo trì một lớp legacy dùng phương thức static trong SDK, không thể thay đổi ngay vì đợt phát hành sắp tới. Mô tả một chiến lược **hai bước**: (i) viết characterization test bằng cơ chế mock phù hợp, giới hạn phạm vi để bảo vệ hành vi; (ii) ở lần refactor sau, trích adapter, inject collaborator và thay test bằng kiểm chứng hành vi. Chỉ ra test adapter/integration nào vẫn cần giữ.

### Checklist trước khi thêm một thủ thuật Mockito

- [ ] Tôi có thể diễn đạt hành vi cần bảo vệ bằng một câu nghiệp vụ.
- [ ] Tôi đã xác định đúng SUT và collaborator cần cô lập.
- [ ] Test thất bại có thể chỉ ra **sai hành vi**, không chỉ thay đổi lời gọi nội bộ.
- [ ] Tôi đã xem xét stub/fake viết tay hoặc dependency injection trước khi dùng deep stub, spy, static/constructor mock.
- [ ] Một seam mới sẽ giúp cả production code rõ trách nhiệm và dễ thay adapter.
- [ ] Nếu buộc dùng mock đặc biệt, phạm vi hẹp, có lý do và không biến nó thành mặc định.
- [ ] Tôi không dùng unit test giả lập để thay thế mọi kiểm tra wiring/integration thật.

**Ghi nhớ:** Không cần chọn cực đoan “mọi thứ phải mock” hay “mọi code khó test đều phải viết lại”. **Sửa thiết kế** khi khó khăn phản ánh dependency bị giấu, trách nhiệm lẫn lộn hoặc test bám sâu vào implementation. **Dùng Mockito** khi ranh giới cộng tác đã rõ và cần kiểm soát phản hồi hay xác minh tương tác đúng với contract. Mục tiêu cuối cùng là kiểm thử có khả năng phát hiện lỗi nghiệp vụ mà vẫn chịu được những lần refactor hợp lệ.

