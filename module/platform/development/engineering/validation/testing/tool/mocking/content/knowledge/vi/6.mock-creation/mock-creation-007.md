# Phân biệt `@Mock`, `@Spy` và đối tượng thật

## Mục tiêu học tập

Khi viết unit test Java với Mockito, một lựa chọn quan trọng là **đối tượng nào cần chạy logic thật, đối tượng nào cần được thay bằng test double**. Hai annotation `@Mock` và `@Spy` đều do Mockito cung cấp, nhưng hành vi mặc định khác nhau. Đối tượng tạo bằng `new` lại có một đặc điểm khác: chạy code thật nhưng Mockito không tự ghi nhận tương tác trên nó.

Trong phần *Khởi tạo mock*, bài học này giúp bạn:

- Phân biệt hành vi mặc định của **đối tượng thật**, **Mockito mock** và **Mockito spy**.
- Biết khi nào dùng `@Mock`, `@Spy` hoặc khởi tạo bằng `new`.
- Khởi tạo annotation đúng cách với **JUnit 5 + `MockitoExtension`**.
- Stub phụ thuộc bằng `when(...).thenReturn(...)`, tránh gọi phương thức thật ngoài ý muốn khi stub spy.
- Dùng `verify(...)` và `ArgumentCaptor` khi hợp đồng cần quan sát tương tác, đồng thời tránh làm test dễ vỡ khi refactor.

## 1. Ba kiểu đối tượng: cùng kiểu Java, khác hành vi khi kiểm thử

Hãy xem một lớp nhỏ có hành vi thật dễ quan sát:

```java
class FeeCalculator {
    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return subtotal + 2_000; // Phí dịch vụ cố định.
    }
}
```

Ta có ba cách dùng `FeeCalculator`:

```java
FeeCalculator real = new FeeCalculator();       // Đối tượng thật.
FeeCalculator mock = Mockito.mock(FeeCalculator.class);
FeeCalculator spy  = Mockito.spy(new FeeCalculator());
```

| Thuộc tính | `new FeeCalculator()` | `@Mock FeeCalculator` | `@Spy FeeCalculator` |
|---|---|---|---|
| Phương thức mặc định | **Chạy thật** | **Không chạy logic thật**; trả giá trị mặc định | **Chạy thật**, trừ phương thức đã stub |
| `total(10_000)` nếu chưa stub | `12_000` | `0` với kiểu trả về `long` | `12_000` |
| Có thể dùng `when(...)` để stub với Mockito | Không | Có | Có, nhưng phải lưu ý phương thức thật có thể chạy lúc stubbing |
| Có thể `verify(object).total(...)` | Không | Có | Có |
| Có nguy cơ gây side effect thật | Có | Thường không, với mock mặc định | Có |
| Mục đích thường gặp | **SUT** (lớp đang kiểm thử), đối tượng giá trị | Thay các **phụ thuộc bên ngoài** | Giữ một phần hành vi thật trong **legacy code**, kiểm thử partial behavior |

Các giá trị mặc định quen thuộc của mock chưa stub gồm `false` cho `boolean`, `0` cho kiểu số nguyên và `null` cho nhiều kiểu tham chiếu. Mockito cũng có thể trả về đối tượng rỗng cho một số kiểu được hỗ trợ như collection. Không nên dựa vào một quy tắc “mọi object đều là `null`”.

**Hai điểm cần nhớ:**

1. `@Mock` không có nghĩa là “bất cứ thứ gì test dùng đều bị mock”. Thông thường, **SUT là đối tượng thật**; các gateway, repository hoặc API client của nó mới là mock.
2. **Mockito spy khác Test Spy viết tay** trong phân loại test double: một Test Spy có thể chỉ ghi lại lời gọi mà không chạy code thật; `Mockito.spy(...)` mặc định thực thi phương thức thật và đồng thời cho phép `verify`.

## 2. Annotation có gì khác so với gọi `mock(...)` và `spy(...)`?

`@Mock` và `@Spy` giúp Mockito tạo hoặc chuẩn bị các field test khi framework khởi tạo test:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FeeCalculatorTest {
    @Mock
    FeeCalculator mockedCalculator;

    @Spy
    FeeCalculator spiedCalculator = new FeeCalculator();

    FeeCalculator realCalculator = new FeeCalculator();

    @Test
    void realObjectExecutesRealCode() {
        assertEquals(12_000, realCalculator.total(10_000));
        // verify(realCalculator).total(10_000); // Sai: không phải Mockito mock/spy.
    }

    @Test
    void mockReturnsDefaultUntilStubbed() {
        assertEquals(0, mockedCalculator.total(10_000));

        when(mockedCalculator.total(10_000)).thenReturn(15_000L);
        assertEquals(15_000, mockedCalculator.total(10_000));
        verify(mockedCalculator, org.mockito.Mockito.times(2)).total(10_000);
    }

    @Test
    void spyExecutesRealCodeAndRecordsCalls() {
        assertEquals(12_000, spiedCalculator.total(10_000));
        verify(spiedCalculator).total(10_000);
    }
}
```

Để ví dụ chạy, dự án cần **JUnit Jupiter**, **Mockito Core** và module **`mockito-junit-jupiter`** tương thích. `@ExtendWith(MockitoExtension.class)` kích hoạt việc khởi tạo annotation cho từng lượt chạy test và tích hợp vòng đời Mockito với JUnit 5. Không cần gọi `MockitoAnnotations.openMocks(this)` khi đã dùng extension này.

Hai cách tạo sau diễn đạt cùng một vai trò, khác **cách quản lý vòng đời**:

```java
@Mock FeeCalculator calculatorByAnnotation;
FeeCalculator calculatorByMethod = Mockito.mock(FeeCalculator.class);

@Spy FeeCalculator spyByAnnotation = new FeeCalculator();
FeeCalculator spyByMethod = Mockito.spy(new FeeCalculator());
```

Các field dùng annotation cần được **khởi tạo bởi Mockito** (chẳng hạn thông qua `MockitoExtension`); chỉ khai báo `@Mock` trong test thông thường mà không kích hoạt cơ chế này thì field có thể vẫn là `null`. Các lời gọi `mock(...)` và `spy(...)` trực tiếp tự tạo đối tượng ngay tại vị trí thực thi nên không cần extension chỉ để tạo ra chúng.

> `@Mock` và `@Spy` ở bài này là annotation của **Mockito** (`org.mockito.Mock`, `org.mockito.Spy`), không phải annotation quản lý bean của framework khác.

### Mockito thực sự quản lý điều gì?

Với `@Mock`, Mockito tạo một đối tượng giả để ghi nhận lời gọi, cho phép stubbing và trả lời giá trị mặc định khi chưa stub. Với `@Spy`, Mockito tạo hoặc chuẩn bị một đối tượng spy sao cho phần lớn phương thức gọi mã thật, đồng thời vẫn ghi nhận tương tác.

Nếu dùng `@Spy` trên field đã khởi tạo, hãy **dùng chính field spy sau khi Mockito xử lý**, không giữ tham chiếu riêng tới đối tượng ban đầu rồi giả định hai đối tượng luôn chia sẻ trạng thái. Với `spy(realObject)`, Mockito thường tạo **bản sao trạng thái ban đầu** thay vì một proxy luôn ủy quyền mọi lời gọi về đúng instance gốc.

## 3. Ví dụ gần thực tế: SUT thật, gateway được `@Mock`

Một dịch vụ thanh toán cần gọi gateway và gửi thông báo sau khi nhận mã giao dịch. Test không nên kết nối tới hệ thống thanh toán hoặc dịch vụ gửi email thật.

**Mã ứng dụng:**

```java
interface PaymentGateway {
    String charge(String orderId, long amount);
}

interface Notifier {
    void send(String email, String message);
}

class CheckoutService {
    private final PaymentGateway payments;
    private final Notifier notifier;

    CheckoutService(PaymentGateway payments, Notifier notifier) {
        this.payments = payments;
        this.notifier = notifier;
    }

    String checkout(String orderId, long amount, String email) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        String reference = payments.charge(orderId, amount);
        notifier.send(email, "PAID:" + reference);
        return reference;
    }
}
```

**Unit test dùng Mockito:**

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway payments;
    @Mock Notifier notifier;

    @Test
    void chargesAndSendsConfirmation() {
        CheckoutService service = new CheckoutService(payments, notifier);
        when(payments.charge("ORDER-7", 50_000L)).thenReturn("TXN-9");

        String reference = service.checkout(
            "ORDER-7", 50_000L, "an@example.com"
        );

        assertEquals("TXN-9", reference);
        verify(payments).charge("ORDER-7", 50_000L);
        verify(notifier).send("an@example.com", "PAID:TXN-9");
    }
}
```

Ở đây, **`CheckoutService` là đối tượng thật** chạy đầy đủ logic. `payments` và `notifier` là hai **mock** được inject vào constructor. `when(...).thenReturn(...)` đóng vai trò **stub** đầu ra của gateway; `verify(...)` kiểm tra những tương tác có ý nghĩa: yêu cầu thu tiền và phát thông báo.

Không cần `@Spy CheckoutService` để test checkout. Spy trên chính SUT có thể làm test bị phụ thuộc vào lời gọi nội bộ và che mất nhu cầu thiết kế các interface phụ thuộc rõ ràng.

### `@InjectMocks` có tạo ra một mock của SUT không?

Không. `@InjectMocks` yêu cầu Mockito **tạo hoặc tìm đối tượng thật và thử inject các mock/spy phù hợp** vào nó; bản thân đối tượng nhận injection **không tự trở thành mock**.

```java
@Mock PaymentGateway payments;
@Mock Notifier notifier;
@org.mockito.InjectMocks CheckoutService service;
```

Ví dụ trên có thể thay cho `new CheckoutService(payments, notifier)` khi có constructor thích hợp. Tuy nhiên, `@InjectMocks` không phải một dependency injection framework hoàn chỉnh; với nhiều constructor, phụ thuộc mơ hồ hoặc cấu hình phức tạp, nên **khởi tạo SUT tường minh** để dễ thấy dependency nào được truyền vào và tránh injection thiếu mà không dễ nhận ra.

## 4. Khi nào `@Spy` có ích?

Một lý do thực tế để dùng spy là kiểm thử **mã cũ khó tách phụ thuộc**: một phương thức chứa logic cần kiểm tra, nhưng một phương thức khác cần được thay bằng giá trị kiểm soát được.

```java
class LegacyPriceService {
    int lookupTaxRate() {
        // Minh họa một phương thức thực tế có thể phụ thuộc môi trường.
        return 10;
    }

    int totalAfterTax(int subtotal) {
        return subtotal + subtotal * lookupTaxRate() / 100;
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class LegacyPriceServiceTest {
    @Spy LegacyPriceService service = new LegacyPriceService();

    @Test
    void calculatesWithControlledTaxRate() {
        doReturn(20).when(service).lookupTaxRate();

        assertEquals(120, service.totalAfterTax(100));
    }
}
```

Trong test này, `totalAfterTax(...)` thực thi **logic thật**; riêng `lookupTaxRate()` trả giá trị được stub. Đây là cách **partial mocking**, có thể là bước chuyển tiếp hợp lý khi bảo trì legacy code.

Trong thiết kế mới, nên tách `lookupTaxRate()` thành một interface như `TaxPolicy` rồi inject nó vào service. Test khi đó dùng **`@Mock TaxPolicy` + `new PriceService(taxPolicy)`**, thường đơn giản và ít phụ thuộc vào chi tiết triển khai hơn.

## 5. Cạm bẫy lớn nhất: `when(spy.method())` có thể chạy phương thức thật

Với mock mặc định, biểu thức `when(mock.method())` không chạy logic thật. Với spy, Java phải **gọi `spy.method()` trước khi Mockito thiết lập kết quả stub**, nên phương thức thật có thể ném lỗi, ghi dữ liệu hoặc thực hiện I/O ngay trong phần arrange.

Ví dụ với danh sách rỗng:

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

List<String> names = spy(new ArrayList<>());

// Không thực hiện dòng sau: get(0) thật ném IndexOutOfBoundsException.
// when(names.get(0)).thenReturn("An");

// Không gọi get(0) thật trong giai đoạn thiết lập stub.
doReturn("An").when(names).get(0);
```

Lựa chọn cú pháp thích hợp:

| Đối tượng | Thường dùng | Lý do |
|---|---|---|
| `@Mock` với phương thức trả về | `when(mock.method()).thenReturn(value)` | Không gọi logic thật với mock mặc định |
| `@Spy` với phương thức trả về | `doReturn(value).when(spy).method()` | Tránh thực thi phương thức thật **lúc stub** |
| `@Spy` với phương thức `void` cần chặn | `doNothing().when(spy).method()` | Ngăn side effect của lời gọi được stub |
| Mock/spy cần ném lỗi đã định | `doThrow(exception).when(...).method()` khi phù hợp | Điều khiển nhánh lỗi |

`doReturn(...).when(spy)...` không khiến **mọi** phương thức của spy ngừng chạy thật; những lời gọi chưa stub vẫn có thể gây side effect. Vì vậy, không nên đặt spy trực tiếp lên repository production, HTTP client hoặc thành phần gửi email thật rồi kỳ vọng test được cô lập.

## 6. `verify`, matcher và `ArgumentCaptor`: dùng đúng nơi

Bạn có thể `verify` **mock** và **spy** vì Mockito ghi nhận lời gọi tới cả hai. `verify` trên một đối tượng thật chưa được Mockito quản lý là không hợp lệ (thường sinh `NotAMockException`).

Trong ví dụ `CheckoutService`, nếu hợp đồng cần biết chính xác thông báo đã phát, ta có thể dùng `@Captor`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutMessageTest {
    @Mock PaymentGateway payments;
    @Mock Notifier notifier;
    @Captor ArgumentCaptor<String> messageCaptor;

    @Test
    void sendsMessageContainingTransactionReference() {
        when(payments.charge("ORDER-7", 50_000L)).thenReturn("TXN-9");
        CheckoutService service = new CheckoutService(payments, notifier);

        service.checkout("ORDER-7", 50_000L, "an@example.com");

        verify(notifier).send(
            eq("an@example.com"),
            messageCaptor.capture()
        );
        assertEquals("PAID:TXN-9", messageCaptor.getValue());
    }
}
```

`eq("an@example.com")` là **argument matcher**. Trong một lời gọi được verify hoặc stub, khi đã dùng matcher cho một đối số, hãy dùng matcher cho các đối số còn lại theo đúng API Mockito, ví dụ `eq(...)` kết hợp `capture()`. `ArgumentCaptor` hữu ích khi đối số được tạo ở trong SUT và cần kiểm tra nhiều thuộc tính; với hai chuỗi đơn giản, `verify(notifier).send("an@example.com", "PAID:TXN-9")` ngắn gọn hơn.

`verify(mock)` mặc định tương đương xác nhận **một lời gọi khớp**. `times(n)`, `never()` và `atLeastOnce()` hữu ích khi số lần gọi là yêu cầu nghiệp vụ. Đừng xác minh mọi helper chỉ vì có thể; phép refactor hợp lệ dễ làm test thất bại dù hành vi bên ngoài vẫn đúng.

## 7. Chọn đối tượng nào theo mục tiêu test?

| Tình huống | Lựa chọn thường phù hợp | Vì sao? |
|---|---|---|
| Kiểm thử hàm nghiệp vụ của `CheckoutService` | **Đối tượng thật** `new CheckoutService(...)` | Chạy logic cần bảo vệ |
| Không muốn trừ tiền hay gửi email trong unit test | **`@Mock`** cho `PaymentGateway` và `Notifier` | Cô lập side effect bên ngoài, có thể stub/verify |
| Cần dữ liệu đọc được từ repository nhưng không truy cập DB thật | **`@Mock`** repository hoặc fake lưu trong bộ nhớ | Cung cấp dữ liệu xác định |
| Cần kiểm thử mã cũ, giữ `totalAfterTax()` thật nhưng thay `lookupTaxRate()` | **`@Spy`** như giải pháp chuyển tiếp | Stub một phần hành vi |
| Kiểm tra một immutable value object hoặc thuật toán thuần | **Đối tượng thật** | Không cần Mockito |
| Chỉ muốn xem `send(...)` có được gọi | **`@Mock` + `verify`** hoặc Test Spy ghi nhận | Không cần chạy phương thức thật |

### Những lỗi hay gặp khi mới học Mockito

**1. Mock cả SUT:** `@Mock CheckoutService service` rồi assert `service.checkout(...)` thường chỉ kiểm tra hành vi giả đã được cấu hình, không kiểm tra logic checkout thật. Hãy khởi tạo SUT thật và mock **phụ thuộc** của nó.

**2. Spy vào thành phần có side effect:** `@Spy EmailSender sender` có thể gửi email thật nếu test gọi `send(...)`. Dùng mock khi nhiệm vụ của test là cô lập việc gửi.

**3. Dùng `when(...)` bất cẩn trên spy:** việc stubbing có thể chạy code thật trước `thenReturn(...)`. Chọn `doReturn(...)` khi cần stub spy mà không chạy phương thức thật ở bước arrange.

**4. Quên kích hoạt Mockito annotation:** khai báo `@Mock` không tự khởi tạo field nếu không có extension hoặc cách khởi tạo tương ứng; test có thể gặp `NullPointerException` từ fixture.

**5. Viết test chỉ có `verify` lời gọi nội bộ:** test có thể đỏ khi đổi cấu trúc mã mà kết quả vẫn đúng. Ưu tiên assertion trên **kết quả và trạng thái nghiệp vụ**; chỉ verify ở ranh giới có hợp đồng tương tác.

**6. Dùng quá nhiều `@InjectMocks` để che constructor:** khi đối tượng có nhiều phụ thuộc, một dòng `new CheckoutService(payments, notifier)` cho người đọc biết chính xác cách test lắp ráp SUT.

## 8. Tự kiểm tra

**Tình huống A:** Bạn viết `@Mock FeeCalculator calculator` và gọi `calculator.total(10_000)` khi chưa stub. Kết quả mặc định có phải `12_000` không?

**Trả lời:** Không. Với kiểu `long`, mock mặc định trả `0`; logic cộng phí không chạy.

**Tình huống B:** Bạn viết `@Spy FeeCalculator calculator = new FeeCalculator()`. Gọi `calculator.total(10_000)` khi chưa stub trả gì?

**Trả lời:** `12_000`, vì spy mặc định chạy phương thức thật. Mockito có thể ghi nhận lời gọi để `verify`.

**Tình huống C:** Một test cần xác nhận gateway thu tiền đúng một lần nhưng tuyệt đối không được thu tiền thật. Nên dùng `@Mock` hay `@Spy` cho gateway?

**Trả lời:** Dùng `@Mock`. Stub mã giao dịch rồi `verify(gateway).charge(...)`; không đặt spy lên gateway production.

**Tình huống D:** `@Mock` được khai báo nhưng khi test chạy field bằng `null`. Cần kiểm tra điều gì?

**Trả lời:** Kiểm tra đã kích hoạt `MockitoExtension` với `@ExtendWith(MockitoExtension.class)` (hoặc cơ chế khởi tạo Mockito tương ứng) hay chưa.

**Tình huống E:** Bạn muốn thay giá trị trả về từ phương thức của spy mà không gọi logic thật trong lúc stub. Cú pháp nào phù hợp?

**Trả lời:** `doReturn(value).when(spy).method()`. Các phương thức khác chưa stub vẫn chạy thật.

### Ghi nhớ

- **Đối tượng thật** thực thi logic thật và Mockito không tự ghi nhận lời gọi của nó.
- **`@Mock`** tạo test double không chạy logic thật theo mặc định; phù hợp để cô lập phụ thuộc và kiểm tra tương tác.
- **`@Spy`** thực thi logic thật theo mặc định, đồng thời hỗ trợ stub/verify; phù hợp chủ yếu với một số tình huống partial mocking có chủ đích.
- Với JUnit 5, dùng **`@ExtendWith(MockitoExtension.class)`** để khởi tạo các field Mockito annotation.
- Stub spy cẩn thận bằng họ **`doReturn` / `doThrow` / `doNothing`** khi cần tránh lời gọi thật ở bước thiết lập.
- Để test bền vững khi refactor, **kiểm tra kết quả nghiệp vụ trước**, verify tương tác khi tương tác đó là một phần hợp đồng.
