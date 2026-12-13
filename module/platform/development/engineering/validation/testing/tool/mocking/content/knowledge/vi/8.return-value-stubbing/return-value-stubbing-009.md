# Phong cách BDD: given–willReturn

> **Chương:** Khai báo giá trị trả về. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học tập trung vào cú pháp **`BDDMockito.given(...).willReturn(...)`** khi dùng Mockito để cô lập phụ thuộc trong unit test Java. Người học sẽ đặt stubbing vào ngữ cảnh **Given – When – Then**, kiểm tra kết quả bằng JUnit Jupiter, sử dụng matcher và xác minh tương tác khi cần, đồng thời tránh tạo test dễ vỡ sau refactor.

## 1. BDD trong unit test Mockito là gì?

**Behavior-Driven Development (BDD)** khuyến khích mô tả hành vi theo cách người đọc hiểu được *bối cảnh*, *hành động* và *kết quả mong đợi*. Trong unit test, cách trình bày phổ biến là:

- **Given (Cho trước):** Các điều kiện và phản hồi của dependency đã được xác định. Nếu cần mock một cổng thanh toán, đây là nơi đặt stubbing.
- **When (Khi):** Gọi hành vi thật của **system under test (SUT)**, ví dụ `checkoutService.checkout(order)`.
- **Then (Thì):** Kiểm tra kết quả, ngoại lệ và các tương tác thực sự thuộc yêu cầu.

Đây là cách diễn đạt tương ứng với **Arrange – Act – Assert**. BDDMockito bổ sung cú pháp gần với ngôn ngữ BDD; nó không tự động tạo kịch bản nghiệp vụ, cũng không bắt buộc dùng Gherkin, Cucumber hay khởi động Spring context.

Ví dụ cách đọc một test:

```text
Given  gateway.charge(...) sẽ trả mã "TX-85"
When   service.checkout(order) được gọi
Then   service trả Receipt với mã "TX-85"
And    receiptStore nhận yêu cầu lưu Receipt đó
```

Trong Mockito, dòng stubbing ở bước Given có thể viết:

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

**Đọc đúng:** *Khi mock `gateway` nhận lời gọi `charge` khớp với hai đối số này, hãy trả chuỗi `"TX-85"`.* Dòng đó **chưa phải một assertion** và không chứng minh SUT hoạt động. Bằng chứng nằm ở những kiểm tra sau khi gọi SUT trong bước Then.

## 2. given(...).willReturn(...) tương đương when(...).thenReturn(...)

Mockito hỗ trợ hai cách diễn đạt cùng một thao tác khai báo kết quả trả về:

```java
import static org.mockito.Mockito.when;
import static org.mockito.BDDMockito.given;

// Cú pháp thông thường:
when(gateway.charge("ORD-7", 200_000)).thenReturn("TX-85");

// Cú pháp BDD:
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

Hai dòng là **lựa chọn thay thế nhau**, không nên khai báo cả hai stub giống nhau trong cùng một test. Cả hai đều thiết lập hành vi cho một lời gọi mock cụ thể. Cú pháp BDD không làm mock “thật hơn” hoặc thay đổi thuật toán của SUT; khác biệt chính là khả năng đọc mạch **Given – When – Then**.

| Tiêu chí | `when(...).thenReturn(...)` | `given(...).willReturn(...)` |
| --- | --- | --- |
| Cách đọc | Khi lời gọi xảy ra thì trả giá trị | Giả định lời gọi sẽ trả giá trị |
| API | `org.mockito.Mockito` | `org.mockito.BDDMockito` |
| Tác dụng lên mock | Khai báo một stub trả giá trị | Khai báo cùng loại stub trả giá trị |
| Khi nào dùng | Test theo Arrange – Act – Assert hoặc quy ước dự án | Test được tổ chức theo Given – When – Then |
| Có chạy code thật của SUT không? | Không: chỉ khai báo hành vi dependency | Không: chỉ khai báo hành vi dependency |
| Có tránh thực thi phương thức thật trên spy khi thiết lập không? | Không, kiểu cú pháp này vẫn đánh giá lời gọi trên spy | Không; cần dạng `willReturn(value).given(spy).method()` khi muốn tránh gọi thật |

**Import chính xác:**

```java
import static org.mockito.BDDMockito.given;
```

Tên `given` là một phương thức tĩnh, không phải annotation. Trong Java, tên biến `given` hay import nhầm thư viện khác có thể làm ví dụ không biên dịch; hãy kiểm tra `org.mockito.BDDMockito`.

Dù chọn phong cách nào, vẫn dùng **JUnit Jupiter** để thực thi các test và assertion như `assertEquals`, `assertThrows`. BDDMockito hỗ trợ cách tổ chức nội dung test, không thay thế JUnit.

## 3. Ví dụ hoàn chỉnh: cô lập cổng thanh toán

Để thấy sự khác nhau giữa *stub* và *hành vi đang kiểm thử*, xét một dịch vụ thanh toán đơn giản: service gọi cổng thanh toán để lấy mã giao dịch, tạo biên nhận và yêu cầu lưu biên nhận đó.

### 3.1. Mã production Java 17

Đặt đoạn sau trong `src/main/java/training/bddstubbing/CheckoutService.java`. Các `record` và interface package-private được viết trong cùng file để dễ chạy thử; trong dự án thực tế có thể tách từng kiểu thành tệp riêng.

```java
package training.bddstubbing;

import java.util.Objects;

record Order(String id, int amountInCents) {
    Order {
        if (id == null || id.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, String transactionId) {}

interface PaymentGateway {
    String charge(String orderId, int amountInCents);
}

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        String transactionId =
                gateway.charge(order.id(), order.amountInCents());
        Receipt receipt = new Receipt(order.id(), transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

Các trách nhiệm được phân chia rõ:

- **SUT thật:** `CheckoutService`, nơi chứa thuật toán tạo và lưu biên nhận.
- **Dependency thay thế được:** `PaymentGateway` và `ReceiptStore`. Chúng có thể là mock, stub viết tay hoặc adapter thật tùy ngữ cảnh.
- **Dữ liệu thuần:** `Order` và `Receipt`. Test tạo chúng trực tiếp; không cần mock các record.

Constructor injection giữ logic nghiệp vụ độc lập với HTTP và database. Khi unit test `CheckoutService`, cả hai collaborator có thể được mô phỏng mà không cần mạng hay cơ sở dữ liệu.

### 3.2. Unit test JUnit Jupiter + Mockito theo Given – When – Then

Đặt file `src/test/java/training/bddstubbing/CheckoutServiceTest.java`:

```java
package training.bddstubbing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void checkoutThanhCongTraVaLuuBienNhan() {
        // Given: cổng thanh toán trả một mã giao dịch đã biết.
        Order order = new Order("ORD-7", 200_000);
        given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
        CheckoutService sut = new CheckoutService(gateway, store);

        // When: SUT thật xử lý đơn.
        Receipt actual = sut.checkout(order);

        // Then: kết quả và tác dụng phụ đúng yêu cầu.
        Receipt expected = new Receipt("ORD-7", "TX-85");
        assertEquals(expected, actual);
        then(store).should().save(expected);
    }

    @Test
    void gatewayBaoLoiThiKhongLuuBienNhan() {
        // Given
        Order order = new Order("ORD-8", 90_000);
        given(gateway.charge("ORD-8", 90_000))
                .willThrow(new IllegalStateException("Gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        // When + Then: service không tự nuốt lỗi.
        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        // Không tạo side effect lưu khi thanh toán thất bại.
        then(store).shouldHaveNoInteractions();
    }
}
```

Điều kiện để chạy ví dụ: JDK 17+, JUnit Jupiter, Mockito và `mockito-junit-jupiter` có phiên bản tương thích; dự án có test runner chạy JUnit Platform. `MockitoExtension` tạo mock cho mỗi test và hỗ trợ phát hiện một số stub thừa/sai theo cấu hình strictness.

Trong test thành công:

1. `given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85")` khai báo phản hồi của **mock gateway**.
2. `sut.checkout(order)` chạy **mã Java thật** của `CheckoutService`. Mockito không can thiệp vào logic tạo `Receipt`.
3. `assertEquals(expected, actual)` kiểm tra kết quả trả về của SUT.
4. `then(store).should().save(expected)` là cách diễn đạt BDD của `verify(store).save(expected)`. Nó có ý nghĩa vì “thanh toán thành công phải lưu biên nhận” là yêu cầu.

Test lỗi dùng `given(...).willThrow(...)`, một biến thể cùng phong cách BDD cho phương thức **có giá trị trả về**. Assertion về ngoại lệ và kiểm tra không lưu biên nhận xác nhận quy tắc xử lý thất bại.

**Không cần** thêm `then(gateway).should().charge(...)` vào mọi test chỉ để chứng minh mock đã được gọi. Khi test đã kiểm tra kết quả và side effect đúng contract, việc đóng đinh thêm từng cuộc gọi nội bộ có thể khiến test dễ vỡ khi refactor.

## 4. Phân biệt Given, When và Then trong cùng một test

Một test dễ đọc giữ vai trò từng phần rõ ràng:

```java
// Given: dữ liệu và phản hồi từ mock.
Order order = new Order("ORD-7", 200_000);
given(gateway.charge(order.id(), order.amountInCents()))
        .willReturn("TX-85");
CheckoutService sut = new CheckoutService(gateway, store);

// When: hành động cần kiểm tra.
Receipt actual = sut.checkout(order);

// Then: quan sát kết quả.
assertEquals(new Receipt("ORD-7", "TX-85"), actual);
```

Không nhất thiết phải thêm comment `Given`/`When`/`Then` nếu tên biến và các bước đã rõ. Nhưng khi bắt đầu học, việc phân chia này giúp tránh ba sai lầm thường gặp:

- **Stub thay cho assertion:** Chỉ có `given(...).willReturn(...)` rồi cho test pass, chưa gọi SUT thì chưa kiểm tra gì.
- **Stub chính SUT:** Nếu `CheckoutService` là đối tượng thật, không viết `given(sut.checkout(order)).willReturn(...)`; lời gọi thật sẽ chạy ngay khi thiết lập stub và có thể phát sinh side effect.
- **Assert nhầm mock:** Ví dụ `assertEquals("TX-85", gateway.charge(...))` chỉ xác nhận Mockito trả đúng giá trị đã cấu hình, không xác nhận `CheckoutService` xử lý đúng.

Trong một unit test tốt, SUT thường là một **đối tượng thật**, còn những collaborator cần kiểm soát mới là mock hoặc fake.

## 5. Cách chọn giá trị trả về và đối số

### 5.1. Giá trị cụ thể giúp test mạnh hơn matcher quá rộng

Nếu yêu cầu là cổng thanh toán phải nhận đúng đơn hàng và số tiền, hãy dùng đối số cụ thể:

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

Mockito chỉ áp dụng stub này cho lời gọi khớp cả hai đối số. Nếu production code truyền sai ID hoặc số tiền, lời gọi có thể không khớp stub, khiến kết quả test thay đổi và giúp bạn phát hiện vấn đề.

Khi muốn linh hoạt hơn, dùng **argument matcher**:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

given(gateway.charge(eq("ORD-7"), anyInt()))
        .willReturn("TX-85");
```

**Quy tắc:** trong *cùng một lời gọi Mockito*, nếu dùng matcher ở một đối số thì tất cả các đối số còn lại cũng phải dùng matcher. Câu lệnh sai dưới đây dễ sinh `InvalidUseOfMatchersException`:

```java
// Sai: một đối số là raw literal, đối số khác là matcher.
given(gateway.charge("ORD-7", anyInt())).willReturn("TX-85");
```

Hãy sửa thành `eq("ORD-7")` với `anyInt()`, hoặc dùng hai đối số cụ thể khi chúng thực sự quan trọng.

### 5.2. Đừng dùng matcher rộng để che sai nghiệp vụ

Nếu service cần truyền chính xác `200_000` xu, `anyInt()` có thể cho test xanh ngay cả khi service truyền `20_000` hoặc `0`. Cách chọn phụ thuộc contract:

| Điều cần kiểm tra | Stubbing gợi ý | Bảo vệ điều gì? |
| --- | --- | --- |
| Phải gửi đúng ID và số tiền | `given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85")` | Phát hiện lời gọi sai đối số và vẫn đơn giản. |
| ID quan trọng, số tiền hợp lệ sẽ được kiểm tra riêng | `given(gateway.charge(eq("ORD-7"), anyInt())).willReturn("TX-85")` | Dễ tạo nhiều kịch bản, nhưng cần assertion/verify riêng nếu số tiền là yêu cầu. |
| Muốn xác minh nội dung object SUT tạo để lưu | `then(store).should().save(expected)` | Kiểm chứng side effect sau khi chạy SUT. |
| Object quá phức tạp để so sánh trực tiếp | `ArgumentCaptor` hoặc `argThat(...)` khi cần | Kiểm tra một số trường nghiệp vụ của đối số. |

**Lưu ý:** matcher chỉ ghi nhận tiêu chí so khớp trong ngữ cảnh gọi Mockito. Nó không phải giá trị đầu vào thật để dùng tùy ý trong logic Java bên ngoài `given`/`verify`.

### 5.3. Khi cần nhiều kết quả nối tiếp

Trong một số tình huống cần mô phỏng dependency thay đổi kết quả qua các lần gọi:

```java
given(gateway.charge("ORD-7", 200_000))
        .willReturn("TX-FIRST", "TX-SECOND");
```

Với các lần gọi khớp liên tiếp, Mockito trả `"TX-FIRST"` rồi `"TX-SECOND"`; những lần tiếp theo theo cơ chế stubbing nối tiếp sẽ tiếp tục trả giá trị cuối, trừ khi đã cấu hình thêm hành vi khác.

Tuy nhiên, **đừng mô phỏng nhiều lần gọi chỉ để xác minh chi tiết loop nội bộ**. Chỉ dùng khi kịch bản thật sự yêu cầu các phản hồi khác nhau theo thời gian, ví dụ truy vấn trạng thái chuyển từ “PENDING” sang “READY”. Nếu hai lần gọi là hai kịch bản độc lập, hai test riêng thường rõ hơn.

## 6. Phân biệt giá trị trả về, ngoại lệ và phương thức void

### 6.1. given(...).willReturn(...) chỉ dành cho lời gọi có giá trị trả về

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

Giá trị sau `willReturn(...)` phải tương thích kiểu trả về thực của phương thức. Khi phương thức trả `String`, thử khai báo một object kiểu khác sẽ gây lỗi biên dịch hoặc lỗi Mockito tùy cách viết. Không dùng giá trị giả chỉ để test qua được; phản hồi stub cần có ý nghĩa với kịch bản.

### 6.2. Mô phỏng ngoại lệ của một phương thức có return

```java
given(gateway.charge("ORD-7", 200_000))
        .willThrow(new IllegalStateException("Gateway unavailable"));
```

Đây là cách tạo tình huống lỗi ở collaborator mà không gọi cổng thanh toán thật. SUT vẫn chạy mã thật và test dùng `assertThrows` để kiểm tra hành vi xử lý lỗi, hoặc xác minh một side effect **không** xảy ra.

### 6.3. Phương thức void cần cách stubbing khác

`ReceiptStore.save(Receipt)` trả `void`. Vì Java không cho dùng lời gọi `void` làm biểu thức trong `given(voidCall)`, không thể viết:

```java
// Không biên dịch: save(...) trả void.
given(store.save(new Receipt("ORD-7", "TX-85")))
        .willReturn(null);
```

Với mock, phương thức `void` thường mặc định không làm gì. Nếu cần mô phỏng lỗi khi lưu:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.willThrow;

willThrow(new IllegalStateException("Storage unavailable"))
        .given(store)
        .save(any(Receipt.class));
```

Đây là **phong cách BDD do-style**, tương tự `doThrow(...).when(store).save(...)` của Mockito thông thường. `willDoNothing().given(store).save(...)` cũng tồn tại, nhưng thường không cần nếu mock void method đã mặc định không có side effect.

### 6.4. Dùng willReturn(...).given(spy) khi cần tránh gọi phương thức thật lúc stub

Nếu collaborator là **spy** (có thể chạy hành vi thật), cú pháp:

```java
given(spyFormatter.format(1_000)).willReturn("1.000 VND");
```

có thể **gọi phương thức thật ngay lúc thiết lập stubbing**. Điều này nguy hiểm nếu phương thức thật truy cập tài nguyên, thay đổi trạng thái hoặc ném ngoại lệ.

Một cách viết an toàn hơn trong trường hợp cần spy:

```java
import static org.mockito.BDDMockito.willReturn;
import static org.mockito.Mockito.spy;

class CurrencyFormatter {
    String format(int amountInCents) {
        throw new IllegalStateException("Real formatter invoked");
    }
}

CurrencyFormatter spyFormatter = spy(new CurrencyFormatter());

// Không gọi format() thật trong lúc khai báo stub:
willReturn("1.000 VND").given(spyFormatter).format(1_000);
assertEquals("1.000 VND", spyFormatter.format(1_000));
```

**Khác biệt quan trọng:**

- `given(spy.method()).willReturn(value)`: Java đánh giá `spy.method()` trong lúc chuẩn bị stub, có thể chạy method thật.
- `willReturn(value).given(spy).method()`: dạng do-style cho phép stubbing mà không phải thực thi phương thức thật lúc thiết lập.

Trên code mới, nếu chỉ cần thay collaborator có I/O, ưu tiên **mock interface** hoặc stub/fake viết tay thay vì spy một object thật. Spy chỉ phù hợp khi giữ phần lớn hành vi thật thực sự có ích cho kịch bản.

## 7. Then: assertion và verify phải phản ánh yêu cầu

Phong cách BDD không đòi hỏi `verify` mọi lời gọi. Tùy loại hành vi, bước Then có thể gồm:

| Hành vi cần bảo vệ | Cách kiểm tra thích hợp |
| --- | --- |
| Hàm tính toán trả đúng tổng tiền | `assertEquals(expected, actual)`, có thể không cần Mockito. |
| Khi gateway thành công phải lưu biên nhận đúng | `assertEquals` kết quả và `then(store).should().save(expected)`. |
| Khi thanh toán lỗi thì không được lưu | `assertThrows(...)` và `then(store).shouldHaveNoInteractions()`. |
| Lệnh chuyển tiền phải gửi đúng một lần | `then(gateway).should(times(1)).transfer(...)` nếu “một lần” là yêu cầu thực sự. |
| SUT tạo message rồi gửi sang publisher, cần kiểm tra các trường | `then(publisher).should().publish(captor.capture())` hoặc so khớp trực tiếp. |

BDDMockito hỗ trợ cách xác minh tương tác theo cấu trúc:

```java
import static org.mockito.BDDMockito.then;

then(store).should().save(new Receipt("ORD-7", "TX-85"));
```

Cách thông thường tương đương:

```java
import static org.mockito.Mockito.verify;

verify(store).save(new Receipt("ORD-7", "TX-85"));
```

**Điều cần tránh:** `then(mock).shouldHaveNoMoreInteractions()` trong mọi test, đếm tất cả lần gọi, hoặc xác minh thứ tự gọi không phải một phần contract. Một lần refactor hợp lệ có thể thay đổi các bước nội bộ nhưng giữ nguyên kết quả và side effect quan trọng.

Nếu đối số là một value object có `equals` tốt (như `Receipt` record), xác minh trực tiếp thường đủ; `ArgumentCaptor` có ích khi cần quan sát object SUT tạo ra và đối chiếu một số trường không tiện biểu diễn bằng `equals`. Không dùng captor chỉ vì nó là tính năng có sẵn.

## 8. Lỗi thường gặp khi sử dụng given–willReturn

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| SUT nhận `null` dù test đã `given(...).willReturn(...)` | Stub sai đối số, sai mock instance hoặc SUT dùng collaborator khác | Kiểm tra lời gọi thực và đối số, bảo đảm inject đúng mock. |
| `PotentialStubbingProblem` với strict stubbing | Trong một số cấu hình Mockito nghiêm ngặt, lời gọi thực không khớp stub | Kiểm tra xem đây là bug của SUT hay test stub sai; đừng vô hiệu strictness để che lỗi. |
| `UnnecessaryStubbingException` | Có stub không được sử dụng trong test | Xóa stubbing thừa hoặc chuyển nó đến test cần dùng. |
| `InvalidUseOfMatchersException` | Trộn giá trị thô với matcher trong cùng lời gọi | Thay literal bằng `eq(...)` hoặc dùng tất cả literal. |
| `MissingMethodInvocationException` | `given(...)` không chứa lời gọi của mock hợp lệ, ví dụ cố stub SUT thật | Stub collaborator mock; gọi SUT thật trong bước When. |
| Lỗi hoặc side effect khi cấu hình spy | `given(spy.method())` gọi method thật ngay khi stub | Dùng `willReturn(value).given(spy).method()` khi cần; cân nhắc thay spy bằng mock. |
| `Wanted but not invoked` ở bước Then | Verify trên mock sai, đối số sai, hoặc SUT không gọi như kỳ vọng | Đối chiếu contract; chỉ giữ tương tác có ý nghĩa. |
| Test pass chỉ vì mock trả giá trị đã thiết lập | Test chưa gọi hoặc chưa assert SUT thật | Tách rõ Given/When/Then và assert output thực tế. |
| Test lỗi sau refactor dù output vẫn đúng | Quá nhiều verify các chi tiết gọi nội bộ | Giữ assertion và verification phản ánh hành vi nghiệp vụ. |
| Không khởi tạo được mock `final` hay inline mock maker | Vấn đề JDK/Mockito/Byte Buddy/agent hoặc cấu hình runtime | Kiểm tra môi trường mock maker; không sửa bằng cách thay cú pháp Given/When. |

### Minh họa: test stub sai ID

```java
given(gateway.charge("ORD-99", 200_000)).willReturn("TX-85");

CheckoutService sut = new CheckoutService(gateway, store);
Receipt actual = sut.checkout(new Order("ORD-7", 200_000));
```

Lời gọi tới gateway thực tế có ID `ORD-7`, không khớp stub `ORD-99`. Với **strict stubbing** của `MockitoExtension`, tình huống sai đối số có thể phát sinh `PotentialStubbingProblem`. Nếu chế độ strictness không chặn mismatch, mock của phương thức trả `String` có thể trả `null` theo default answer; service sẽ tạo `Receipt("ORD-7", null)` và có thể tiếp tục lưu. Đây là lý do cần **assert kết quả thực tế** và chú ý dữ liệu stub, thay vì chỉ kiểm tra “service không ném lỗi”. Trong code nghiệp vụ thật, hãy thiết kế hợp đồng gateway rõ ràng và xử lý kết quả thiếu/không hợp lệ theo yêu cầu.

Nếu đổi stub sang `anyString()` chỉ để test xanh, bạn có thể bỏ sót bug service truyền sai ID. Hãy sửa dữ liệu Given hoặc xử lý SUT dựa trên contract trước.

## 9. Chọn BDDMockito hay Mockito thông thường?

Cả hai đều là API của Mockito. Việc chọn chủ yếu liên quan đến **quy ước diễn đạt test**:

- Nếu nhóm dùng **Given – When – Then** xuyên suốt, `given(...).willReturn(...)` và `then(mock).should()` giúp code gần với cách đọc kịch bản.
- Nếu nhóm đã dùng **Arrange – Act – Assert** với `when(...).thenReturn(...)` và `verify(...)` rõ ràng, không cần đổi chỉ vì BDD là một tên gọi quen thuộc.
- Có thể dùng `given` cho stubbing và `assertEquals` của JUnit ở bước Then; BDDMockito **không yêu cầu** chỉ sử dụng các API mang tiền tố BDD.
- Không cần chuyển một test có stub viết tay hoặc fake sang mock chỉ để áp dụng cú pháp `given`.

Một test tốt phải có mục tiêu cụ thể, đầu vào có ý nghĩa, kết quả quan sát được và độc lập với mạng/database thật nếu là unit test. **Chất lượng không đến từ cú pháp stubbing**, mà từ contract được bảo vệ.

## 10. Bài thực hành

### Bài A — Chuyển cú pháp sang phong cách BDD

Cho test sau:

```java
Order order = new Order("ORD-7", 200_000);
when(gateway.charge("ORD-7", 200_000)).thenReturn("TX-85");
Receipt result = new CheckoutService(gateway, store).checkout(order);
assertEquals(new Receipt("ORD-7", "TX-85"), result);
verify(store).save(result);
```

Hãy viết lại theo ba phần `Given`/`When`/`Then`; sử dụng `given(...).willReturn(...)` ở bước Given và `then(store).should().save(...)` ở bước Then. Giải thích vì sao kết quả test phải không đổi.

### Bài B — Sửa matcher sai

Đoạn sau không hợp lệ:

```java
given(gateway.charge("ORD-7", anyInt())).willReturn("TX-85");
```

Hãy viết hai phiên bản sửa: (1) dùng toàn bộ literal, (2) dùng `eq("ORD-7")` với `anyInt()`. Chọn phiên bản bảo vệ được yêu cầu “gửi đúng cả ID và số tiền”, rồi nêu lý do.

### Bài C — Kiểm thử xử lý lỗi

Thêm test cho tình huống `gateway.charge(...)` ném `IllegalStateException`. Dùng `given(...).willThrow(...)`, `assertThrows` và `then(store).shouldHaveNoInteractions()`. Hãy mô tả vì sao đây là tương tác đáng kiểm tra, trong khi đếm số lần gọi getter của `Order` là không cần thiết.

### Bài D — Khác biệt trên spy

Tạo một spy từ `CurrencyFormatter` trong mục 6.4. Thử thiết lập `given(spyFormatter.format(1_000)).willReturn("1.000 VND")` và quan sát điều gì xảy ra. Sau đó thay bằng `willReturn("1.000 VND").given(spyFormatter).format(1_000)`. Giải thích vì sao dạng thứ hai không gọi phương thức thật lúc chuẩn bị stub.

### Bài E — Trường hợp không cần mock

Viết một `PriceCalculator.total(int priceInCents, int quantity)` tính toán thuần, kiểm tra `assertEquals(expected, actual)`. Hãy giải thích vì sao việc tạo mock của chính `PriceCalculator` rồi `given(mock.total(...)).willReturn(expected)` không bảo vệ thuật toán tính giá.

## 11. Checklist khi dùng given–willReturn

- [ ] Tôi đã xác định **SUT thật** và dependency cần stub; mock không thay thế toàn bộ logic đang kiểm thử.
- [ ] Bước **Given** chứa dữ liệu đầu vào và các stub đúng đối số.
- [ ] Bước **When** thực sự gọi phương thức của SUT.
- [ ] Bước **Then** khẳng định output/exception hoặc side effect thuộc contract.
- [ ] Tôi sử dụng `given(...).willReturn(...)` cho phương thức có return, và dạng `willThrow(...).given(mock).voidMethod(...)` khi cần stub ngoại lệ của `void`.
- [ ] Nếu dùng matcher, tôi không trộn matcher với raw argument trong cùng lời gọi Mockito.
- [ ] Nếu sử dụng spy, tôi hiểu `given(spy.method())` có thể gọi thật và biết khi nào dùng `willReturn(...).given(spy)`.
- [ ] Tôi không khai báo stub thừa hoặc xác minh từng lời gọi nội bộ không thuộc yêu cầu.
- [ ] Test vẫn có thể phát hiện sai hành vi nghiệp vụ khi implementation được refactor hợp lệ.

**Kết luận:** `given(...).willReturn(...)` là cách viết **stubbing có giá trị trả về** theo phong cách BDD của Mockito, tương đương về ý nghĩa với `when(...).thenReturn(...)`. Nó giúp người đọc nhìn rõ điều kiện trước khi SUT chạy, nhưng không tự kiểm tra kết quả. Hãy giữ ranh giới giữa mock và SUT thật, dùng JUnit để khẳng định hành vi, và chỉ dùng `then(...).should()`/`ArgumentCaptor` cho những tương tác cần bảo vệ. Như vậy test vừa diễn đạt được yêu cầu, vừa ít bị ảnh hưởng bởi refactor.

