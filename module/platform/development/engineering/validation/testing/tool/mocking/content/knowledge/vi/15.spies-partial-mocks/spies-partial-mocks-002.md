# Tạo spy từ đối tượng đã có và từ lớp phù hợp

Trong unit test Java, đôi khi ta muốn giữ **một phần hành vi thật** của một cộng tác viên nhưng chủ động thay thế một phương thức riêng để cô lập tác dụng phụ hoặc tạo dữ liệu đặc biệt. Mockito cung cấp **spy** để thực hiện kiểu kiểm thử này: lời gọi chưa được stub thường chạy phương thức thực, còn lời gọi được stub có thể trả kết quả do test quy định.

Hai cách khởi tạo quan trọng là:

```java
MyComponent component = new MyComponent(/* cấu hình */);
MyComponent fromInstance = Mockito.spy(component);

MyComponent fromClass = Mockito.spy(MyComponent.class);
```

Hai cách trên **không hoàn toàn hoán đổi cho nhau**: cách thứ nhất tạo spy từ trạng thái của **đối tượng đã có**, còn cách thứ hai yêu cầu Mockito **tạo một đối tượng của lớp phù hợp**, thông thường qua constructor không tham số. Ngoài ra, spy **không phải lớp vỏ tự động chuyển tiếp mọi cuộc gọi về đúng instance ban đầu**; Mockito tạo một đối tượng spy riêng với trạng thái ban đầu được sao chép khi dùng `spy(existing)`.

Bài học thuộc chương **Spy và mock một phần** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành tạo spy từ instance và từ class, dùng `@Spy` với JUnit Jupiter, lựa chọn stubbing an toàn, phân biệt với mock/stub/fake, đồng thời nhận diện lúc nào spy khiến test gắn chặt vào chi tiết triển khai và dễ vỡ khi refactor.

## 1. Spy là gì và khác mock thông thường ở đâu?

Với Mockito, một mock tạo theo `mock(SomeClass.class)` thường **không thực thi logic thật** của phương thức chưa được stub. Nó trả về câu trả lời mặc định như `0`, `false`, `null` hoặc collection rỗng tùy kiểu và phiên bản Mockito.

Ngược lại, một spy thường có câu trả lời mặc định tương đương **gọi phương thức thực**. Điều đó có nghĩa:

- Lời gọi chưa được stub vào spy có thể thực thi logic tính toán thật.
- Lời gọi chưa được stub cũng có thể **sửa trạng thái, đọc file, truy cập mạng hoặc ném exception** nếu phương thức thực làm như vậy.
- Mockito vẫn có thể ghi nhận lời gọi tới spy để kiểm tra bằng `verify(...)`.
- Có thể stub một số phương thức để tạo một **partial mock**: phần được stub trả kết quả giả lập; phần khác tiếp tục chạy mã thật.

| Đặc điểm | Mock thông thường | Spy từ instance/class |
| --- | --- | --- |
| Phương thức chưa stub | Trả câu trả lời mặc định, không chạy logic thật | Thường chạy phương thức thực |
| Trạng thái ban đầu của lớp | Thường không khởi tạo qua constructor, trừ khi cấu hình khác | Có trạng thái từ instance đã có hoặc constructor được gọi |
| Dùng `when(...).thenReturn(...)` | Thường phù hợp | Có thể chạy phương thức thật **ngay lúc khai báo stub** |
| Dùng `doReturn(...).when(...)` | Dùng được nhưng thường không cần | Thường là lựa chọn an toàn để tránh gọi thật trong bước setup |
| Nguy cơ I/O hoặc tác dụng phụ | Thấp nếu là mock thuần | Cao hơn vì method thực có thể chạy |
| Trường hợp thích hợp | Cô lập cổng ngoài và xác minh hợp đồng | Cố ý giữ một phần hành vi thật trong test |

**Spy không đồng nghĩa với một test double “tốt hơn mock”.** Nó là công cụ có phạm vi sử dụng hẹp hơn và cần thận trọng với những gì được phép chạy thật.

## 2. Cách 1: `spy(existingInstance)` — bắt đầu từ đối tượng đã có

Đây là phương án trực quan khi cần một đối tượng **đã được khởi tạo và cấu hình**. Ví dụ một bộ đếm có trạng thái ban đầu được truyền qua constructor:

```java
class VisitCounter {
    private int visits;

    VisitCounter(int initialVisits) {
        if (initialVisits < 0) {
            throw new IllegalArgumentException("initialVisits must be >= 0");
        }
        visits = initialVisits;
    }

    int increment() {
        return ++visits;
    }

    int current() {
        return visits;
    }
}
```

Trong test, tạo đối tượng thật trước, sau đó đưa cho Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class ExistingInstanceSpyTest {
    @Test
    void createsSpyWithInitialStateAndCallsRealMethods() {
        VisitCounter original = new VisitCounter(5);
        VisitCounter counterSpy = spy(original);

        assertNotSame(original, counterSpy);
        assertEquals(5, counterSpy.current());
        assertEquals(6, counterSpy.increment());
        assertEquals(6, counterSpy.current());

        // Đối tượng gốc không tăng cùng với spy.
        assertEquals(5, original.current());

        verify(counterSpy).increment();
    }
}
```

Điểm cần hiểu:

1. `new VisitCounter(5)` chạy constructor thật, tạo trạng thái ban đầu bằng 5.
2. `spy(original)` tạo spy khởi đầu từ trạng thái của `original`; **đừng giả định mỗi lời gọi vào spy đều được chuyển tiếp đến instance `original`**.
3. `counterSpy.increment()` chạy logic thật trên **spy**, khiến trạng thái của spy chuyển thành 6.
4. `original.current()` vẫn bằng 5 vì đây là đối tượng khác.
5. `verify(counterSpy).increment()` xác minh một tương tác trên spy; trong ví dụ này assertion về kết quả đã là bằng chứng mạnh, nên verify chỉ dùng để minh họa khả năng của Mockito, không phải bước luôn bắt buộc.

**Lưu ý về sao chép trạng thái:** mô tả “Mockito tạo bản sao của đối tượng đã có” không có nghĩa Mockito làm *deep clone* toàn bộ đồ thị object. Các trường chứa tham chiếu tới collection hoặc đối tượng mutable khác có thể vẫn chia sẻ những đối tượng bên trong, tùy cấu trúc lớp. Vì thế **không được suy diễn rằng spy và original hoàn toàn cách ly mọi dữ liệu lồng nhau**. Khi cần đảm bảo cách ly, ưu tiên tạo dữ liệu test độc lập hoặc thiết kế class có trạng thái bất biến.

### Khi nào chọn cách này?

`spy(existingInstance)` phù hợp khi:

- Lớp có constructor yêu cầu đối số, ví dụ `new VisitCounter(5)`.
- Cần chuẩn bị trạng thái thật trước khi dùng spy.
- Có một cộng tác viên nhẹ, không kết nối tài nguyên ngoài, mà vài phương thức thực có giá trị trong test.
- Muốn giữ phần lớn hành vi thật và thay thế một phương thức được kiểm soát.

Không nên gọi `spy(existing)` rồi tiếp tục thay đổi `existing` với kỳ vọng spy sẽ đồng bộ trạng thái. Hãy sử dụng **một tham chiếu spy nhất quán** trong test và truyền chính spy vào SUT nếu muốn SUT gọi spy.

## 3. Cách 2: `spy(SomeClass.class)` — Mockito tự tạo instance

Mockito còn hỗ trợ tạo spy **trực tiếp từ một lớp cụ thể có thể khởi tạo**, không cần viết `new` trước:

```java
FeeCalculator calculatorSpy = spy(FeeCalculator.class);
```

Để cách này hoạt động theo cách thông thường, lớp cần có **constructor không tham số sử dụng được**, và việc gọi constructor phải phù hợp với môi trường test. Cơ chế này tạo đối tượng có trạng thái khởi tạo từ constructor, không lấy trạng thái đã sửa trên một instance khác.

Ví dụ:

```java
class FeeCalculator {
    private final int fixedFee;

    FeeCalculator() {
        this.fixedFee = 20;
    }

    int subtotal(int units, int priceEach) {
        return units * priceEach;
    }

    int total(int units, int priceEach) {
        return subtotal(units, priceEach) + fixedFee;
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

class ClassSpyTest {
    @Test
    void constructsSpyAndUsesRealMethodUnlessStubbed() {
        FeeCalculator calculator = spy(FeeCalculator.class);

        assertEquals(220, calculator.total(2, 100));

        // Chỉ thay subtotal; total vẫn chạy mã thật.
        doReturn(150).when(calculator).subtotal(2, 100);

        assertEquals(170, calculator.total(2, 100));
    }
}
```

Ở lời gọi đầu, `total(2, 100)` dùng `subtotal` thật (200) và `fixedFee` thật (20). Sau `doReturn(150)`, lời gọi `total(...)` vẫn chạy method thật, nhưng lời gọi nội bộ `subtotal(2, 100)` trên spy được Mockito áp dụng stub, nên kết quả là 170.

Đây là **minh họa về partial mocking**. Trong sản phẩm thật, nếu `FeeCalculator` là logic thuần túy và dễ kiểm thử, một test dùng instance thật thường tốt hơn spy. Đừng tách/stub phương thức nội bộ chỉ để ép một kết quả mong muốn; điều đó khiến test phụ thuộc cấu trúc triển khai.

### So sánh nhanh hai lối tạo

```java
FeeCalculator a = spy(new FeeCalculator()); // Java gọi constructor khi new.
FeeCalculator b = spy(FeeCalculator.class);  // Mockito khởi tạo qua constructor.
```

Cả hai đều có thể tạo một spy với trạng thái mặc định của `FeeCalculator`. Khác biệt quan trọng xuất hiện khi bạn có **trạng thái tùy biến trước khi spy** hoặc **constructor cần tham số**:

| Câu hỏi | `spy(existingInstance)` | `spy(MyClass.class)` |
| --- | --- | --- |
| Có cần instance sẵn? | Có | Không |
| Dùng trạng thái đã cấu hình trước? | Có, thông qua trạng thái được sao chép tại lúc tạo spy | Không; dùng trạng thái do constructor tạo |
| Lớp chỉ có constructor có tham số? | Phù hợp: `spy(new MyClass(args))` | Không dùng trực tiếp theo cách thông thường; cần chọn phương án constructor khác |
| Constructor có thể có tác dụng phụ? | Constructor chạy lúc tạo `existing` | Constructor có thể chạy khi Mockito tạo spy |
| Mong spy thay đổi chính đối tượng gốc? | Không nên giả định như vậy | Không có instance gốc |

## 4. Khi lớp không có constructor mặc định

Ví dụ một bộ tính giá bắt buộc nhận phí cấu hình:

```java
class PricingEngine {
    private final int baseFee;

    PricingEngine(int baseFee) {
        this.baseFee = baseFee;
    }

    int quote(int price) {
        return price + baseFee;
    }
}
```

Cách đơn giản và dễ hiểu nhất:

```java
PricingEngine pricing = spy(new PricingEngine(30));
assertEquals(230, pricing.quote(200));
```

Nếu có nhu cầu cấu hình một partial mock qua Mockito settings, có thể yêu cầu Mockito **dùng constructor với đối số** và gọi phương thức thật mặc định:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

PricingEngine pricing = mock(
    PricingEngine.class,
    withSettings()
        .useConstructor(30)
        .defaultAnswer(CALLS_REAL_METHODS)
);

assertEquals(230, pricing.quote(200));
```

Đây là **lựa chọn mở rộng** của Mockito, không phải cú pháp `spy(Class)` nhận tham số constructor. Không cần dùng settings phức tạp nếu `spy(new PricingEngine(30))` đã diễn đạt rõ điều bạn muốn.

Phân biệt thêm với:

```java
PricingEngine partial = mock(
    PricingEngine.class,
    CALLS_REAL_METHODS
);
```

Đoạn `mock(..., CALLS_REAL_METHODS)` **không mặc nhiên chạy constructor**. Nếu gọi method thật cần trạng thái khởi tạo (như `baseFee` hoặc collection được tạo trong constructor), đối tượng có thể có giá trị field mặc định và dẫn tới kết quả sai hoặc `NullPointerException`. Khi cần state được khởi tạo hợp lệ, ưu tiên `spy(new ...)`, `spy(Class)` với constructor phù hợp hoặc cấu hình `useConstructor(...)` rõ ràng.

## 5. Vì sao `doReturn(...).when(spy)` thường an toàn hơn `when(spy.method())`?

Đây là khác biệt dễ gây bug nhất khi học spy. Java đánh giá biểu thức nằm bên trong `when(...)` **trước khi Mockito thiết lập `thenReturn(...)`**. Nếu đối tượng là spy, biểu thức đó có thể chạy phương thức thật ngay lúc setup.

Ví dụ với danh sách rỗng:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class SpyStubbingTest {
    @Test
    void whenThenReturnEvaluatesRealGetDuringSetup() {
        List<String> items = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class, () ->
            when(items.get(0)).thenReturn("READY")
        );
    }

    @Test
    void doReturnAvoidsCallingRealGetDuringSetup() {
        List<String> items = spy(new ArrayList<String>());

        doReturn("READY").when(items).get(0);

        assertEquals("READY", items.get(0));
    }
}
```

Test đầu minh họa: `items.get(0)` là lời gọi vào phương thức thực của `ArrayList` đang rỗng, gây `IndexOutOfBoundsException` **trước khi** có stub. Test sau dùng `doReturn` để Mockito chặn lời gọi trong giai đoạn định nghĩa stub; khi gọi `get(0)` sau đó, spy trả `"READY"`.

### Không nhầm lời gọi trong lúc setup với lúc chạy test

```mermaid
flowchart TD
    A["Cần stub một method trên spy"] --> B{"Dùng when(spy.method())?"}
    B -- "Có" --> C["Java đánh giá spy.method() khi setup"]
    C --> D["Có thể chạy code thật / ném lỗi / gây tác dụng phụ"]
    B -- "Không: doReturn(...).when(spy).method()" --> E["Mockito ghi nhận lời gọi để khai báo stub"]
    E --> F["Không gọi logic thật cho lời gọi setup đó"]
    D --> G["Nếu setup qua được, stub được thiết lập"]
    F --> H["Khi SUT gọi method khớp, trả giá trị stub"]
    G --> H
```

`doReturn` **không ngăn mọi lời gọi thật trên spy**. Chỉ method/đối số khớp stub mới được thay thế; method chưa stub vẫn có thể gọi I/O hoặc sửa trạng thái. Vì `doReturn(Object)` có kiểm tra kiểu yếu hơn `thenReturn(T)` tại compile time, dùng nó có chủ đích cho spy và các tình huống đặc biệt; với mock thông thường, `when(...).thenReturn(...)` vẫn thường rõ hơn.

## 6. Stub method `void` trên spy để tránh tác dụng phụ thật

Với spy, phương thức `void` chưa stub vẫn có thể thực thi. Giả sử một đối tượng thông báo ghi vào danh sách nội bộ:

```java
import java.util.ArrayList;
import java.util.List;

class InMemoryNotifier {
    private final List<String> sent = new ArrayList<>();

    void send(String message) {
        sent.add(message);
    }

    int count() {
        return sent.size();
    }
}
```

Khi muốn bỏ qua một lời gọi có điều kiện mà vẫn dùng logic thật của `count()`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class VoidSpyTest {
    @Test
    void suppressesOnlyOneKindOfSend() {
        InMemoryNotifier notifier = spy(new InMemoryNotifier());

        doNothing().when(notifier).send("DRY_RUN");

        notifier.send("DRY_RUN");  // Không thực hiện add thật.
        notifier.send("READY");    // Lời gọi không stub, chạy thật.

        assertEquals(1, notifier.count());
        verify(notifier).send("DRY_RUN");
    }
}
```

Phương thức `send("DRY_RUN")` vẫn được Mockito **ghi nhận** dù body thật không chạy. `verify(...)` vì thế chỉ cho biết **đã có lời gọi**, không chứng minh hệ thống bên ngoài đã nhận thông báo hay có tác dụng phụ thật.

Nếu muốn mô phỏng một ngoại lệ:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Transport offline"))
    .when(notifier).send("FAIL");
```

Nếu cần xử lý linh hoạt theo đối số hoặc gọi callback, dùng `doAnswer(...)`. Đừng sử dụng `doReturn(...)` cho phương thức `void`: loại đó không có giá trị trả về để stub. Trên **mock thông thường**, lời gọi `void` chưa stub đã mặc định không làm gì; `doNothing` chủ yếu hữu ích trong trường hợp spy hoặc thay một stub `void` đã có.

## 7. `@Spy` với JUnit 5: khởi tạo từ field hoặc từ constructor mặc định

Ngoài lời gọi `spy(...)` trực tiếp, Mockito có annotation `@Spy`. Trong JUnit Jupiter, cách phổ biến là dùng `MockitoExtension` để Mockito khởi tạo các field có annotation trước mỗi test.

### 7.1. Field được gán một đối tượng đã khởi tạo

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class AnnotatedExistingSpyTest {
    @Spy
    private VisitCounter counter = new VisitCounter(10);

    @Test
    void usesInitializedState() {
        assertEquals(11, counter.increment());
        verify(counter).increment();
    }
}
```

Field đã có instance với giá trị 10; extension xử lý annotation và tạo spy phù hợp. Lối này hữu ích nếu nhiều test dùng cùng một kiểu fixture, nhưng vẫn nên giữ mỗi test độc lập và không giấu setup phức tạp trong field.

### 7.2. Field chưa có instance

Với lớp có constructor không tham số phù hợp:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(MockitoExtension.class)
class AnnotatedClassSpyTest {
    @Spy
    private FeeCalculator calculator;

    @Test
    void createsSpyFromNoArgConstructor() {
        assertEquals(220, calculator.total(2, 100));
    }
}
```

Khi field chưa được gán, Mockito cần khởi tạo một đối tượng của lớp đó. Nếu lớp chỉ có constructor bắt buộc truyền tham số, hãy gán field rõ ràng (như ví dụ `VisitCounter`) hoặc tạo spy bằng `spy(new ...)` trong test.

**Lưu ý lifecycle:** `@Spy` không tự hoạt động khi thiếu cơ chế khởi tạo annotation. Có thể dùng `MockitoAnnotations.openMocks(this)` và đóng `AutoCloseable` đúng cách, nhưng với JUnit 5, `MockitoExtension` thường đơn giản hơn. **Không khởi tạo annotation hai lần** bằng cả extension lẫn `openMocks` trong cùng test class.

## 8. Ranh giới của lớp phù hợp để spy

Đừng đánh đồng “một class Java có thể gọi `spy`” với “class đó phù hợp về thiết kế để làm spy”.

**Lớp phù hợp thường có những đặc điểm sau:**

1. Có constructor có thể chạy an toàn trong test, không tự mở kết nối ngoài hoặc khởi động thread.
2. Có một phần logic thực đủ nhỏ, dễ hiểu và có giá trị kiểm tra.
3. Những method còn lại có thể được stub mà không che giấu toàn bộ nghiệp vụ chính.
4. Trạng thái của lớp ổn định, có thể được kiểm soát và không rò rỉ giữa các test.
5. Không phụ thuộc mạnh vào thời gian thực, filesystem, mạng hoặc global singleton.

**Lớp không phù hợp** có thể gồm client HTTP tự kết nối ở constructor, repository thật truy cập database, service chạy job nền ngay khi tạo hoặc lớp chứa rất nhiều mutable shared state. Một phương thức chưa stub có thể vô tình gây tác dụng phụ mà test không dự tính.

### Giới hạn kỹ thuật

- `spy(SomeClass.class)` cần một class có thể được khởi tạo theo cấu hình của Mockito. Nó không phải cơ chế khởi tạo tùy ý cho interface hoặc lớp không có constructor phù hợp.
- Method `private` không được stub hoặc verify trực tiếp bằng cú pháp Mockito thông thường.
- Với method `final`, class `final`, static method, constructor hoặc framework proxy đặc biệt, khả năng mocking/spying tùy vào phiên bản Mockito, cấu hình mock maker và giới hạn runtime. Không nên coi chúng luôn hỗ trợ như method instance thông thường.
- Mockito spy không đương nhiên vượt qua các ràng buộc của classloader, native method hoặc thiết kế đối tượng khó giả lập.

Trong những trường hợp khó, có thể **tách dependency qua interface và constructor injection** rồi dùng mock thông thường để cô lập hệ thống ngoài, thay vì ép spy hoạt động trên một lớp phức tạp.

## 9. Khi nào spy làm test dễ vỡ?

Xem lại ví dụ `FeeCalculator`:

```java
doReturn(150).when(calculator).subtotal(2, 100);
assertEquals(170, calculator.total(2, 100));
```

Test này dựa vào thực tế method `total` **gọi nội bộ** method `subtotal` với đúng đối số `(2, 100)`. Nếu về sau `total` được tối ưu để tính trực tiếp cùng một kết quả 220 từ công thức mà không gọi `subtotal`, stub không còn tác dụng. Test có thể thất bại dù hành vi thật của `FeeCalculator` vẫn đúng.

Đây là **partial mocking của chính đối tượng đang kiểm thử** — một dấu hiệu cần cân nhắc. Nếu mục tiêu là kiểm tra công thức tính phí, hãy dùng đối tượng thật:

```java
FeeCalculator calculator = new FeeCalculator();
assertEquals(220, calculator.total(2, 100));
```

Nếu `FeeCalculator` phải gọi một bộ cấp giá từ xa, nên tách phần cấp giá thành `PricePort` rồi **tiêm mock PricePort vào FeeCalculator** thay vì spy `FeeCalculator`:

```java
interface PricePort {
    int subtotal(int units, int priceEach);
}

class FeeService {
    private final PricePort prices;

    FeeService(PricePort prices) {
        this.prices = prices;
    }

    int total(int units, int priceEach) {
        return prices.subtotal(units, priceEach) + 20;
    }
}
```

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class FeeServiceTest {
    @Test
    void addsFixedFeeToExternalSubtotal() {
        PricePort prices = mock(PricePort.class);
        when(prices.subtotal(2, 100)).thenReturn(150);

        FeeService service = new FeeService(prices);

        assertEquals(170, service.total(2, 100));
    }
}
```

Ở thiết kế này, dependency được cô lập tại **ranh giới rõ ràng**. Test kiểm tra kết quả nghiệp vụ mà không stub một phương thức nội bộ của chính đối tượng `FeeService` đang kiểm thử.

## 10. So sánh spy, mock, stub và fake theo mục tiêu

Trong một bài test, Mockito mock có thể được dùng như **stub** để cấp giá trị và như **mock** để verify tương tác. Spy là một loại test double giữ hành vi thật mặc định; fake là một bản triển khai giản lược có logic riêng.

| Nhu cầu | Lựa chọn nên cân nhắc |
| --- | --- |
| Cần cô lập API ngoài, không chạy logic thật | `mock(ExternalPort.class)` + stubbing cần thiết |
| Cần chủ động trả dữ liệu đơn giản từ dependency | Mock dùng như stub, với `when(...).thenReturn(...)` |
| Cần giữ một số method thật, thay một method đã chọn | Spy, với `doReturn` hoặc `doNothing` phù hợp |
| Cần mô phỏng repository có trạng thái qua nhiều thao tác | Một fake in-memory rõ hợp đồng có thể dễ kiểm soát hơn |
| Chỉ cần điền tham số không được sử dụng | Dummy đơn giản |
| Cần xác minh không gọi thanh toán khi đầu vào sai | Mockito mock và `verifyNoInteractions` hoặc `never()` theo phạm vi |
| Cần xem event do SUT gửi đi | Mock + `verify`/`ArgumentCaptor` |

Không nên dùng spy chỉ vì “có thể kiểm tra được nhiều thứ hơn”. Với nhiều unit test, một mock ở ranh giới dependency cộng assertion trên kết quả sẽ ngắn và đáng tin cậy hơn. Spy hữu ích nhất khi **việc giữ một phần logic thật là chủ đích rõ ràng**.

## 11. Lỗi thường gặp khi khởi tạo và sử dụng spy

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `spy(existing)` gọi trên chính instance gốc | Sửa state spy rồi đọc original thấy dữ liệu khác | Sử dụng chính spy trong SUT và assertion; không giả định delegation |
| Nghĩ spy tạo bản sao sâu mọi field | Collection lồng nhau có thể chia sẻ tham chiếu | Dùng fixture độc lập, state bất biến, tránh shared mutable data |
| `spy(Class)` với lớp không có constructor phù hợp | Mockito không tạo được spy | `spy(new Class(args))` hoặc constructor settings khi cần |
| Dùng `when(spy.method()).thenReturn(...)` khi method thật ném lỗi | Lỗi xảy ra **trong lúc setup** | Dùng `doReturn(...).when(spy).method(...)` |
| Spy một HTTP/database client thật | Lời gọi chưa stub có thể truy cập môi trường ngoài | Mock interface tại ranh giới I/O |
| Stub method `void` bằng `doReturn` | Sai API vì method không có giá trị trả về | `doNothing`, `doThrow`, `doAnswer` tùy kịch bản |
| `@Spy` nhưng thiếu MockitoExtension/openMocks | Annotation không được khởi tạo đúng | Thiết lập một cơ chế lifecycle rõ ràng |
| `mock(Class, CALLS_REAL_METHODS)` rồi giả định constructor đã chạy | Field chưa được khởi tạo như object thật | Dùng `spy(new ...)` hoặc `useConstructor(...)` |
| Verify mọi lời gọi nội bộ của spy | Test phụ thuộc cách implementation tự gọi method | Verify ranh giới nghiệp vụ, ưu tiên assert kết quả |
| Dùng spy như cách né vấn đề thiết kế khó test | Test phức tạp, phụ thuộc side effects | Refactor qua dependency injection, mock/fake hợp lý |

### Về verify trên spy

`verify(spy).method(...)` chỉ chứng minh lời gọi đó được Mockito ghi nhận, **không chứng minh tác dụng phụ ngoài hệ thống đã hoàn tất**. Ví dụ `verify(spy).send("PAYMENT")` không bảo đảm hệ thống thông báo thật đã giao thông điệp thành công.

Một method thật có thể gọi method khác bên trong spy; Mockito cũng có thể ghi nhận những lời gọi này. Nếu verify mọi bước nội bộ, test dễ vỡ khi triển khai thay đổi mà kết quả vẫn đúng. Hãy ưu tiên **hành vi quan sát được** và chỉ verify tương tác là hợp đồng.

## 12. Checklist chọn cách tạo spy

```mermaid
flowchart TD
    A["Muốn dùng một phần hành vi thật?"] --> B{"Có thực sự cần spy?"}
    B -- "Không" --> C["Dùng object thật, mock dependency hoặc fake"]
    B -- "Có" --> D{"Đã có instance được cấu hình sẵn?"}
    D -- "Có" --> E["spy(existingInstance)"]
    D -- "Không" --> F{"Class có no-arg constructor phù hợp?"}
    F -- "Có" --> G["spy(MyClass.class)"]
    F -- "Không" --> H["spy(new MyClass(args)) hoặc useConstructor(...)"]
    E --> I["Stub method nguy hiểm bằng doReturn/doNothing"]
    G --> I
    H --> I
    I --> J["Assert hành vi nghiệp vụ, verify vừa đủ"]
```

Trước khi hoàn thành bài test, kiểm tra:

1. **Trạng thái bắt đầu:** spy được tạo từ instance có cấu hình đúng hay qua constructor phù hợp?
2. **Dùng đúng đối tượng:** SUT được truyền **spy**, không phải original bị bỏ quên?
3. **Tác dụng phụ:** mọi method chưa stub có an toàn khi chạy thật không?
4. **Setup:** các method cần thay thế được stub bằng dạng `do...().when(...)` khi việc gọi thật lúc setup không mong muốn?
5. **Kiểu dữ liệu:** giá trị trong `doReturn` có phù hợp kiểu trả về method không?
6. **Vòng đời:** `@Spy` có được khởi tạo bởi extension hoặc `openMocks` đúng cách không?
7. **Assertion:** test chứng minh điều gì ở mức nghiệp vụ, thay vì chỉ kiểm tra một loạt internal call?
8. **Thiết kế:** có thể loại bỏ spy bằng cách tách một dependency qua interface và constructor injection không?

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Khi viết `VisitCounter original = new VisitCounter(5); VisitCounter s = spy(original);` rồi `s.increment();`, có thể kết luận `original.current() == 6` không?

**Trả lời:** Không. Mockito tạo spy riêng từ trạng thái ban đầu của instance; các thay đổi trên spy không mặc nhiên được áp dụng cho original. Lưu ý hai đối tượng vẫn có thể cùng tham chiếu một số object con mutable nếu thiết kế lớp cho phép.

**Câu 2.** Điều kiện nào khiến `spy(MyClass.class)` đơn giản để dùng?

**Trả lời:** Class có thể được khởi tạo an toàn theo cấu hình mặc định của Mockito, thông thường có constructor không tham số phù hợp. Khi cần đối số constructor, `spy(new MyClass(args))` thường trực quan hơn.

**Câu 3.** Vì sao `when(spyList.get(0)).thenReturn("X")` có thể ném `IndexOutOfBoundsException` nếu list rỗng?

**Trả lời:** Java đánh giá `spyList.get(0)` trước khi `thenReturn` hoàn tất; spy gọi method thật trong lúc setup. `doReturn("X").when(spyList).get(0)` tránh lời gọi thật tại thời điểm này.

**Câu 4.** `mock(MyClass.class, CALLS_REAL_METHODS)` và `spy(new MyClass())` có phải luôn tương đương không?

**Trả lời:** Không. `mock(..., CALLS_REAL_METHODS)` không mặc nhiên gọi constructor để khởi tạo state. Spy từ instance đã tạo hoặc spy từ class phù hợp có state được khởi tạo; với mock, có thể cần `useConstructor(...)`.

**Câu 5.** Vì sao stub `subtotal(...)` trên spy của `FeeCalculator` có thể làm test dễ vỡ?

**Trả lời:** Test phụ thuộc việc `total(...)` phải gọi đúng method nội bộ `subtotal(...)`. Một refactor hợp lệ thay công thức triển khai có thể làm stub không còn ảnh hưởng dù nghiệp vụ vẫn đúng. Nên kiểm thử logic thật hoặc cô lập dependency ở interface.

**Câu 6.** Nếu spy của một client có method `void send(...)` gọi mạng thật, cách nào thích hợp để tránh gửi trong test?

**Trả lời:** Ưu tiên mock một interface ranh giới thay cho client thật. Nếu thực sự phải dùng spy, stub `send(...)` bằng `doNothing` hoặc `doAnswer` an toàn cho lời gọi dự kiến; nhớ rằng **các lời gọi không khớp stub vẫn có thể chạy thật**.

**Ghi nhớ:** `spy(existingInstance)` giúp tạo spy từ trạng thái của đối tượng đã có; `spy(MyClass.class)` để Mockito khởi tạo spy từ một lớp phù hợp. Spy mặc định gọi phương thức thật nên phải kiểm soát constructor, trạng thái và tác dụng phụ; dùng `doReturn`/`doNothing` khi cần tránh chạy method thật trong giai đoạn stubbing. Hãy xem spy là lựa chọn có chủ đích cho partial mocking, không phải thay thế mặc định cho mock hay fake. Kiểm thử hành vi nghiệp vụ và verify vừa đủ sẽ giúp unit test Java bền vững hơn khi refactor.
