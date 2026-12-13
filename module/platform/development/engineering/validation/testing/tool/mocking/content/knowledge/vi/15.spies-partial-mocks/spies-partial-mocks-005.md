# doCallRealMethod và CALLS_REAL_METHODS

Trong Mockito, mock thông thường **không chạy implementation thật** của những method chưa được stub: nó trả các giá trị mặc định như `false`, `0`, `null` hoặc một số container rỗng. Ngược lại, **spy** thường thực thi method thật, trừ khi test thay thế hành vi cụ thể bằng stubbing.

Giữa hai lựa chọn đó, Mockito còn hỗ trợ *partial mocking* — chỉ cho **một số method hoặc lời gọi** chạy implementation thật. Hai công cụ cần phân biệt trong bài này là:

- `doCallRealMethod().when(mock).method(args)`: chọn một method/lời gọi cụ thể để **chạy code thật**.
- `mock(MyType.class, CALLS_REAL_METHODS)` hoặc `withSettings().defaultAnswer(CALLS_REAL_METHODS)`: dùng **gọi method thật làm hành vi mặc định** cho mock, trừ những lời gọi đã được stub.

Điều quan trọng: **chạy method thật trên mock không đồng nghĩa sở hữu một object thật đã khởi tạo đầy đủ**. Mockito thường không gọi constructor khi tạo mock class. Method thật có thể thấy field chưa khởi tạo, gọi tiếp một method vẫn đang bị mock, hoặc thực hiện tác dụng phụ ngoài ý muốn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa mock thuần, spy, `doCallRealMethod` và `CALLS_REAL_METHODS`.
2. Cấu hình một lời gọi cụ thể chạy code thật bằng `doCallRealMethod().when(...)`.
3. Hiểu khác biệt giữa `doCallRealMethod` và `when(...).thenCallRealMethod()` trong giai đoạn stubbing.
4. Tạo mock có default answer là `CALLS_REAL_METHODS` rồi ghi đè một vài lời gọi bằng `doReturn`.
5. Hiểu cách các method thật gọi tiếp method khác trên cùng mock, kể cả khi method được gọi tiếp vẫn bị stub.
6. Phát hiện rủi ro về constructor, instance field, ngoại lệ và I/O khi chạy một phần implementation thật.
7. Viết test Java 17 với JUnit 5 và Mockito; chọn mock/spy/test object thật theo mục tiêu.
8. Tránh partial mock khiến test ràng buộc vào chi tiết triển khai và khó refactor.

## 2. Bốn kiểu hành vi cần phân biệt

| Cách tạo/cấu hình | Hành vi khi một method chưa được stub | Trạng thái đối tượng |
| --- | --- | --- |
| `mock(FeeCalculator.class)` | Trả **mặc định của Mockito**, không chạy method thật | Constructor của class thông thường không chạy; field có thể là mặc định JVM |
| `mock(FeeCalculator.class)` + `doCallRealMethod` cho `total(...)` | **Chỉ lời gọi khớp** tới `total(...)` chạy implementation thật; phần khác vẫn mock | Vẫn là trạng thái của **mock**, không phải object đã cấu hình qua constructor |
| `mock(FeeCalculator.class, CALLS_REAL_METHODS)` | Method có implementation thật sẽ được gọi theo mặc định; lời gọi được stub dùng stubbing | Vẫn là **mock**, constructor thường không chạy |
| `spy(new FeeCalculator())` | Method thật được chạy mặc định, trừ khi stub | Spy xuất phát từ instance thật đã được khởi tạo; chú ý Mockito thường **sao chép trạng thái** của instance gốc |

`CALLS_REAL_METHODS` là một **Answer mặc định** của Mockito. Nó không biến đối tượng thành một instance production hoàn chỉnh hay tự khởi động những phụ thuộc cần constructor injection. Đối với method trừu tượng không có implementation, Mockito có thể dùng phản hồi mặc định thay vì “gọi code thật” không tồn tại.

**Quy tắc chọn nhanh:** test một service có dependency ngoài → ưu tiên **service thật + mock dependency**; kiểm thử phép tính thuần → ưu tiên **instance thật**; chỉ dùng spy/partial mock khi cần có chủ đích giữ một phần implementation nhưng thay phần còn lại.

## 3. Sơ đồ ưu tiên giữa stubbing và hành vi mặc định

```mermaid
flowchart TD
    A["SUT hoặc test gọi method trên mock"] --> B{"Có stubbing khớp?"}
    B -- "Có thenReturn / doReturn" --> C["Dùng giá trị được stub"]
    B -- "Có thenThrow / doThrow" --> D["Ném ngoại lệ được stub"]
    B -- "Có doCallRealMethod / thenCallRealMethod" --> E["Chạy method thật cho lời gọi đó"]
    B -- "Không" --> F{"Default answer của mock?"}
    F -- "RETURNS_DEFAULTS" --> G["Trả mặc định, không chạy implementation"]
    F -- "CALLS_REAL_METHODS" --> H["Chạy method có implementation thật"]
    H --> I["Method thật có thể gọi tiếp method khác trên chính mock"]
    E --> I
```

Ví dụ: một mock `CALLS_REAL_METHODS` được stub `doReturn(30_000L).when(calc).baseFee("REMOTE")`. Khi `calc.total("REMOTE", 2)` chạy thật và gọi `baseFee("REMOTE")`, lời gọi `baseFee` **khớp stubbing** nên nhận 30.000 VND, không chạy `baseFee` thật.

Chính sự phối hợp này cho phép partial mock, nhưng cũng khiến test phải hiểu **cấu trúc gọi method bên trong** của class nếu lạm dụng.

## 4. Ví dụ Java 17: một lớp có hai method nghiệp vụ

Để quan sát hành vi mà không dính database hay network, ta dùng một class tính phí hoàn toàn trong bộ nhớ:

```java
class FeeCalculator {
    public long baseFee(String zone) {
        if ("CITY".equals(zone)) {
            return 10_000L;
        }
        if ("REMOTE".equals(zone)) {
            return 20_000L;
        }
        throw new IllegalArgumentException("Vùng giao hàng không hợp lệ");
    }

    public long total(String zone, int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Số kiện phải dương");
        }

        long handling = Math.multiplyExact(1_000L, packages);
        return Math.addExact(baseFee(zone), handling);
    }
}
```

Giả sử `total("CITY", 2)` phải bằng **12.000 VND**: phí cơ bản 10.000 VND, cộng 2.000 VND phí xử lý.

Lớp này **không cần mock** để kiểm tra đúng phép tính. Nó được dùng như một đối tượng đơn giản nhằm so sánh kỹ thuật partial mock; cuối bài sẽ trình bày cách test nên ưu tiên trong ứng dụng thật.

## 5. doCallRealMethod: chạy đúng một lời gọi được chọn

Với mock thuần, `total(...)` không có stubbing sẽ **không chạy** công thức và thường trả `0L`. Ta có thể chọn lời gọi cần chạy thật:

```java
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertEquals;

FeeCalculator calculator = mock(FeeCalculator.class);

// baseFee trên mock vẫn được stub, không chạy method thật.
when(calculator.baseFee("CITY")).thenReturn(10_000L);

// Chỉ total("CITY", 2) được chuyển sang implementation thật.
doCallRealMethod().when(calculator).total("CITY", 2);

long actual = calculator.total("CITY", 2);

assertEquals(12_000L, actual);
verify(calculator).baseFee("CITY");
```

Phân tích theo từng bước:

1. `calculator` là **mock** của `FeeCalculator`; constructor của class không tự chạy theo cách tạo mock thông thường.
2. `baseFee("CITY")` được stub trả 10.000 VND.
3. `doCallRealMethod().when(calculator).total("CITY", 2)` cấu hình riêng lời gọi này.
4. Khi chạy `total(...)`, code thật gọi `baseFee("CITY")` bằng **lời gọi ảo trên chính mock**.
5. Vì `baseFee("CITY")` đã stub, nó trả 10.000 VND; công thức thật của `total` cộng 2.000 VND.
6. `verify(...)` cho thấy cuộc gọi nội bộ tới `baseFee` cũng được Mockito ghi nhận trong ví dụ này.

Nếu gọi `total("REMOTE", 2)` trên cùng mock mà **không cấu hình thêm**, lời gọi đó không khớp quy tắc `doCallRealMethod` và theo default answer của mock, thường trả `0L`. Đây chỉ là minh họa cơ chế, **không phải giá trị nghiệp vụ đúng**. Test sản phẩm không nên vô tình dựa vào những giá trị mặc định như vậy.

### Phân biệt chọn method với chọn bộ đối số

`doCallRealMethod().when(calculator).total("CITY", 2)` khớp hai đối số cụ thể. Nếu muốn cho `total` chạy thật với **mọi** vùng không-null và số kiện bất kỳ, có thể dùng matcher:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;

doCallRealMethod().when(calculator)
        .total(anyString(), anyInt());
```

Tuy nhiên, thực tế thì `total(...)` sẽ gọi `baseFee(zone)`; nếu method ấy không được stub hoặc cũng không chạy thật, kết quả có thể sai. Matcher rộng chỉ nên dùng khi test đã kiểm soát đầy đủ hành vi phía sau và cố ý cho phép nhiều đầu vào.

## 6. Test JUnit 5 hoàn chỉnh: hành vi chọn lọc

Các test sau minh họa partial mock trong môi trường JUnit Jupiter và Mockito. Chỉ cần các dependency tương ứng `junit-jupiter`, `mockito-core` và bộ chạy JUnit 5; vì dùng `mock(...)` thủ công nên **không bắt buộc MockitoExtension**.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class FeeCalculatorSelectiveRealMethodTest {

    @Test
    void chiTotalDuocChayThatKhiKhopDoiSo() {
        FeeCalculator calculator = mock(FeeCalculator.class);
        when(calculator.baseFee("CITY")).thenReturn(10_000L);
        doCallRealMethod().when(calculator).total("CITY", 2);

        assertEquals(12_000L, calculator.total("CITY", 2));
        verify(calculator).baseFee("CITY");
    }

    @Test
    void methodThatVanKiemTraDauVao() {
        FeeCalculator calculator = mock(FeeCalculator.class);
        doCallRealMethod().when(calculator).total("CITY", 0);

        assertThrows(IllegalArgumentException.class,
                () -> calculator.total("CITY", 0));
    }
}
```

Ở test thứ hai, lỗi validation đến từ **method thật** `total`. Không có yêu cầu stub `baseFee` vì method ném lỗi **trước khi** đi tới phép tính phí cơ bản.

Test đầu kiểm tra cơ chế partial mocking. Trong sản phẩm thực tế, có thể thay bằng một instance `new FeeCalculator()` cùng assertion đầu ra để giảm ràng buộc vào lời gọi `baseFee` nội bộ.

## 7. doCallRealMethod cho method void

`doCallRealMethod` dùng được với method trả `void`. Đây cũng là lý do cú pháp `do...when(...)` quan trọng: `when(mock.voidMethod(...))` không hợp lệ với Java vì `void` không có giá trị để truyền cho `when`.

```java
import java.util.List;

class EventTagger {
    public void addTag(String event, List<String> tags) {
        tags.add("event:" + event);
    }
}
```

Test minh họa:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;

class EventTaggerTest {
    @Test
    void chayMethodVoidThatTrenMockKhiDuocChon() {
        EventTagger tagger = mock(EventTagger.class);
        List<String> tags = new ArrayList<>();

        doCallRealMethod().when(tagger)
                .addTag(eq("PAID"), anyList());

        tagger.addTag("PAID", tags);

        assertEquals(List.of("event:PAID"), tags);
    }
}
```

Vì method thật thay đổi `tags` do **test cung cấp**, nên sự thay đổi có thể quan sát bằng assertion. Trong ứng dụng thật, đừng cho method thật của một mock gửi HTTP, ghi tệp, ghi database hoặc dùng dữ liệu production chỉ để “kiểm chứng” partial mocking.

## 8. thenCallRealMethod và vì sao doCallRealMethod thường an toàn hơn

Mockito còn có:

```java
when(calculator.total("CITY", 2)).thenCallRealMethod();
```

Với **mock thuần** chưa có stubbing cho `total(...)`, cách này có thể cho kết quả cuối cùng tương tự `doCallRealMethod().when(calculator).total("CITY", 2)`. Nhưng có khác biệt quan trọng trong **giai đoạn Arrange**:

`when(calculator.total(...))` là biểu thức Java. Trước khi Mockito nhận được lời gọi `when(...)`, Java phải **thực thi biểu thức `calculator.total(...)`**. Khi `calculator` là **spy**, hoặc là mock `CALLS_REAL_METHODS`, method thật có thể chạy **ngay trong lúc khai báo stubbing**.

Ví dụ phản tác dụng trên spy:

```java
FeeCalculator calculator = spy(new FeeCalculator());

// KHÔNG NÊN: real method chạy ngay khi biểu thức when(...) được đánh giá.
// Nếu vùng "UNKNOWN" được dùng, method thật sẽ ném lỗi trước thenReturn.
when(calculator.baseFee("UNKNOWN")).thenReturn(30_000L);
```

Cách tránh gọi method thật ở setup:

```java
import static org.mockito.Mockito.doReturn;

doReturn(30_000L)
        .when(calculator).baseFee("UNKNOWN");
```

Tương tự, khi muốn **chọn real method** để chạy trong Act mà không chạm vào method ngay trong lúc setup, viết:

```java
doCallRealMethod().when(calculator).total("CITY", 2);
```

**Không phải mọi `when(...).thenCallRealMethod()` đều sai.** Trên mock thuần với default answer thông thường, nó có thể thuận tiện. Nhưng `doCallRealMethod` có lợi thế là tránh vô tình thực thi method thật ngay ở Arrange trên spy hoặc mock mặc định gọi code thật.

## 9. CALLS_REAL_METHODS: mặc định chạy method thật

`org.mockito.Answers.CALLS_REAL_METHODS` là một `Answer` được dùng làm hành vi mặc định của một mock. Có hai cách viết:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

FeeCalculator calculator =
        mock(FeeCalculator.class, CALLS_REAL_METHODS);
```

hoặc:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

FeeCalculator calculator = mock(
        FeeCalculator.class,
        withSettings().defaultAnswer(CALLS_REAL_METHODS));
```

Chỉ chọn **một** cách khai báo trong mỗi test, vì cả hai đều minh họa cùng mục đích.

Trên `FeeCalculator` không có state:

```java
assertEquals(12_000L, calculator.total("CITY", 2));
assertEquals(22_000L, calculator.total("REMOTE", 2));
```

Ở đây **cả `total` và `baseFee` đều thực thi code thật** nếu chưa có stubbing ghi đè. Không cần `doCallRealMethod` cho từng bộ đối số.

### Khi ghi đè một nhánh trên mock CALLS_REAL_METHODS

Vì method thật sẽ chạy trong `when(...)` trên mock `CALLS_REAL_METHODS`, nên để stub mà không kích hoạt method thật ở Arrange, ưu tiên `doReturn`:

```java
import static org.mockito.Mockito.doReturn;

doReturn(30_000L).when(calculator).baseFee("REMOTE");

// total chạy thật, nhưng baseFee("REMOTE") dùng giá trị đã stub.
assertEquals(33_000L, calculator.total("REMOTE", 3));
```

Giống cách làm trên spy, nó giúp tránh chạy code thật **tại thời điểm khai báo phản hồi**. Đây là điểm khác nhau quan trọng so với mock thuần có `RETURNS_DEFAULTS`.

## 10. Test CALLS_REAL_METHODS bằng JUnit 5

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class FeeCalculatorDefaultRealMethodsTest {

    @Test
    void khongStubThiGoiMethodThat() {
        FeeCalculator calculator =
                mock(FeeCalculator.class, CALLS_REAL_METHODS);

        assertEquals(12_000L, calculator.total("CITY", 2));
        assertEquals(22_000L, calculator.total("REMOTE", 2));
    }

    @Test
    void stubGhiDeDuocPhanHoiMacDinhGoiMethodThat() {
        FeeCalculator calculator =
                mock(FeeCalculator.class, CALLS_REAL_METHODS);
        doReturn(30_000L).when(calculator).baseFee("REMOTE");

        long actual = calculator.total("REMOTE", 3);

        assertEquals(33_000L, actual);
        verify(calculator).baseFee("REMOTE");
    }
}
```

Hai test này minh họa **thứ tự ưu tiên**: khi chưa stub, trả kết quả từ method thật; khi đã stub một method, kết quả stub được dùng dù method gọi phía ngoài vẫn chạy thật.

**Lưu ý về mục tiêu kiểm thử:** Ta đang quan sát kỹ thuật Mockito trên một class rất nhỏ. Để kiểm tra tính đúng của `FeeCalculator` trong dự án, test với `new FeeCalculator()` thường là lựa chọn tốt hơn vì nó không thay đổi ngữ nghĩa thực thi.

## 11. CALLS_REAL_METHODS không bảo đảm constructor và state thật

Một sai lầm phổ biến: nghĩ rằng `mock(MyClass.class, CALLS_REAL_METHODS)` tương đương `spy(new MyClass(...))`. Không đúng.

Xét class giữ cấu hình trong một field do constructor gán:

```java
class ReferenceFormatter {
    private final String prefix;

    ReferenceFormatter(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    public String format(String reference) {
        return prefix.concat(reference);
    }
}
```

Với object thật:

```java
ReferenceFormatter real = new ReferenceFormatter("ORDER-");
assertEquals("ORDER-7", real.format("7"));
```

Nếu tạo mock mặc định chạy method thật:

```java
ReferenceFormatter partial =
        mock(ReferenceFormatter.class, CALLS_REAL_METHODS);

// Nguy hiểm: constructor ReferenceFormatter("ORDER-") không được chạy.
// prefix có thể là null; format("7") sẽ ném NullPointerException.
// partial.format("7");
```

Trường `prefix` là `final` **không khiến Mockito tự thiết lập nó** khi bỏ qua constructor. Vì vậy:

- **Method thật** chạy trên mock có thể đọc các field đang bằng `null`, `0` hoặc `false`.
- Real method có thể truy cập dependency chưa được inject và ném lỗi.
- Một class có invariant do constructor thiết lập **không nên** được xem là an toàn để partial mock chỉ vì có `CALLS_REAL_METHODS`.

Nếu bắt buộc dùng constructor với mock, Mockito có API `withSettings().useConstructor(...)` trong các tình huống tương thích, nhưng giải pháp này cần cân nhắc cụ thể vì không biến partial mock thành một đối tượng bình thường. Nhiều trường hợp nên **dùng object thật hoặc spy trên instance đã được tạo** thay vì tăng cấu hình mocking.

## 12. Spy với object đã khởi tạo: khác gì CALLS_REAL_METHODS?

`spy(realObject)` được khởi tạo từ một object thật có sẵn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;

ReferenceFormatter real = new ReferenceFormatter("ORDER-");
ReferenceFormatter formatter = spy(real);

assertEquals("ORDER-7", formatter.format("7"));
```

Khác `CALLS_REAL_METHODS` trên mock, spy bắt đầu với **cấu hình và trạng thái** của instance đã tạo. Nhưng Mockito spy **không nhất thiết ủy quyền đến cùng instance ban đầu**: với cách tạo `spy(real)` thông thường, Mockito sao chép trạng thái tại thời điểm tạo spy. Nếu tiếp tục sửa `real` sau đó, spy không tự phản ánh mọi thay đổi; đừng dựa vào giả định hai object chia sẻ cùng một trạng thái.

Với class có state mutable, cần kiểm soát cả thời điểm khởi tạo và quan hệ giữa object thật với spy. Nếu mục tiêu không phải kiểm tra spy, một instance thật có thể đơn giản hơn.

### Spy cũng chạy code thật trong when(...)

```java
FeeCalculator spyCalculator = spy(new FeeCalculator());

// KHÔNG NÊN: baseFee("UNKNOWN") chạy thật ngay và ném lỗi.
// when(spyCalculator.baseFee("UNKNOWN")).thenReturn(30_000L);

// Nên dùng để tránh gọi method thật trong giai đoạn stubbing:
doReturn(30_000L)
        .when(spyCalculator).baseFee("UNKNOWN");
```

Điều này tương tự việc dùng `doReturn` để ghi đè phản hồi trên mock `CALLS_REAL_METHODS`.

## 13. Method trừu tượng và interface default method

`CALLS_REAL_METHODS` có nghĩa “gọi implementation thật khi có thể”, không phải “mọi method đều có implementation”.

Với class trừu tượng:

```java
abstract class ApprovalPolicy {
    protected abstract boolean isAllowed(String userId);

    public boolean approve(String userId) {
        if (userId == null || userId.isBlank()) {
            return false;
        }
        return isAllowed(userId);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

ApprovalPolicy policy =
        mock(ApprovalPolicy.class, CALLS_REAL_METHODS);

// Method abstract không có implementation thật để gọi.
doReturn(true).when(policy).isAllowed("U-7");

// approve(...) có implementation thật và gọi isAllowed(...) đã stub.
assertTrue(policy.approve("U-7"));
```

Với một interface có `default method`, Mockito cũng có thể gọi phần triển khai mặc định khi cấu hình gọi method thật:

```java
interface LabelPort {
    String id();

    default String display() {
        return "ID:" + id();
    }
}

LabelPort labels = mock(LabelPort.class, CALLS_REAL_METHODS);
doReturn("A-1").when(labels).id();

assertEquals("ID:A-1", labels.display());
```

Các ví dụ này nhấn mạnh **method có code thật có thể gọi method trừu tượng/abstract đã được stub**, còn method không có code thật không thể tự sinh ra nghiệp vụ đúng chỉ vì default answer là `CALLS_REAL_METHODS`.

## 14. Khi nào real method trên mock gây tác dụng phụ nguy hiểm?

Đổi một lời gọi sang “real method” có thể khiến test làm nhiều việc hơn mong đợi:

| Tình huống | Rủi ro | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Real method gọi HTTP client | Unit test phụ thuộc mạng, xác thực, timeout | Inject HTTP port và mock port; chạy SUT thật |
| Real method ghi database | Làm thay đổi dữ liệu, cần transaction/cleanup | Integration test có môi trường kiểm soát |
| Real method ghi file | Tạo tác dụng phụ trên máy, dễ phụ thuộc path | Tách file I/O, hoặc dùng temp directory trong integration-style test |
| Real method dùng `Instant.now()` | Test phụ thuộc thời điểm | Truyền `Clock` hoặc `Instant` cố định |
| Real method sửa field nội bộ trên mock | Constructor không khởi tạo field | Dùng object thật/spy được khởi tạo phù hợp |
| Real method gọi thêm method khác trên mock | Nhận default value bất ngờ | Stub chính xác dependency hoặc bỏ partial mock |
| Spy trên collection mutable | Thay đổi bản sao state, không chắc đồng bộ với instance gốc | Dùng collection thật hoặc fake đơn giản |

Mockito giúp **cô lập dependency**; `CALLS_REAL_METHODS` hoặc `doCallRealMethod` nếu dùng không kiểm soát có thể làm mất chính tính cô lập đó.

**Tư duy kiểm soát:** trước khi cho một method chạy thật, hãy lần theo những gì nó sẽ làm — đọc field nào, gọi collaborator nào, tạo object nào, có ghi I/O hay ném lỗi từ nguồn ngoài không. Nếu câu trả lời không rõ, không nên bật `CALLS_REAL_METHODS` cho toàn bộ class.

## 15. Giải pháp thay thế partial mock: kiểm tra service thật, mock ranh giới

Trong phần lớn unit test ứng dụng, ta không cần partial mock chính class đang kiểm thử. Hãy minh họa bằng cách tách một nguồn phí bên ngoài khỏi logic tính tổng:

```java
interface BaseFeePort {
    long feeFor(String zone);
}

final class DeliveryService {
    private final BaseFeePort baseFees;

    DeliveryService(BaseFeePort baseFees) {
        this.baseFees = java.util.Objects.requireNonNull(baseFees);
    }

    long total(String zone, int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Số kiện phải dương");
        }
        long base = baseFees.feeFor(zone);
        return Math.addExact(base, Math.multiplyExact(packages, 1_000L));
    }
}
```

Unit test:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DeliveryServiceTest {
    @Test
    void tinhPhiTuNguonNgoaiDuocMock() {
        BaseFeePort fees = mock(BaseFeePort.class);
        DeliveryService service = new DeliveryService(fees);

        when(fees.feeFor("CITY")).thenReturn(10_000L);

        assertEquals(12_000L, service.total("CITY", 2));
        verify(fees).feeFor("CITY");
    }
}
```

Ở đây `DeliveryService` chạy **hoàn toàn thật** và chỉ `BaseFeePort` bị mock. Test bảo vệ tính toán và đối số gửi ra ngoài, nhưng không cần biết service dùng một hay nhiều helper nội bộ. Đây thường là một thiết kế **dễ bảo trì hơn** so với mock chính `DeliveryService` rồi chọn vài method chạy thật.

Một lựa chọn khác, nếu `FeeCalculator` thật sự là một class thuần và không có dependency ngoài, là:

```java
FeeCalculator realCalculator = new FeeCalculator();
assertEquals(12_000L, realCalculator.total("CITY", 2));
```

Không có lợi ích đáng kể khi partial mock một phép tính thuần chỉ để tạo thêm stubbing.

## 16. Tránh khóa test vào chi tiết triển khai

Partial mock thường đặt test gần **cấu trúc nội bộ của class**:

```java
when(calculator.baseFee("CITY")).thenReturn(10_000L);
doCallRealMethod().when(calculator).total("CITY", 2);
verify(calculator).baseFee("CITY");
```

Nếu sau này `total` không còn gọi `baseFee` mà tính phí bằng một table khác, test có thể đỏ dù kết quả nghiệp vụ vẫn đúng. Điều này **không có nghĩa mọi partial mock đều sai**; nó có nghĩa ta đang trả giá cho một ràng buộc nội bộ.

Hãy tự hỏi:

1. Đối tượng đang kiểm thử có thể dùng **instance thật** không?
2. Phần muốn thay thế có phải **dependency rõ ràng** nên inject qua constructor không?
3. Có thể dùng **fake nhỏ** thay vì giả lập một trạng thái phức tạp bằng nhiều method trên spy không?
4. Nếu refactor method nội bộ nhưng output không đổi, test có cần tiếp tục xanh không?
5. Khi đang verify một lời gọi nội bộ, đó có phải **hợp đồng quan sát được** hay chỉ là một bước tính?

Các câu hỏi này giúp chọn đúng giữa test black-box, partial mock, spy, fake và integration test.

## 17. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Method thật không chạy | Mock thuần không có `doCallRealMethod`, hoặc stubbing không khớp đối số | Kiểm tra cấu hình và argument matcher |
| Method trả `0`/`null` bất ngờ | Real method gọi tiếp method trên mock chưa stub | Cấu hình method phụ thuộc hoặc dùng instance thật |
| `NullPointerException` khi bật `CALLS_REAL_METHODS` | Real method đọc field mà constructor chưa thiết lập | Dùng spy trên object thật hoặc thiết kế dependency injection |
| Exception xảy ra **trong Arrange** tại `when(...)` | Spy hoặc `CALLS_REAL_METHODS` đã chạy real method lúc stubbing | Dùng `doReturn`, `doThrow` hay `doCallRealMethod` phù hợp |
| Mock có hành vi khác object production | Trộn thực thi thật với default answer, state không đủ | Giảm partial mock, dùng SUT thật |
| Test đỏ vì đổi tên helper nội bộ | Test stub/verify quá sâu vào phương thức nội bộ | Kiểm tra kết quả, tách dependency ngoài |
| Real method làm I/O không mong đợi | `CALLS_REAL_METHODS` chạy mọi method có implementation chưa stub | Không bật default này cho class có I/O không kiểm soát |
| Test đỏ sau khi sửa field trên original | Spy thường không tự đồng bộ state với instance gốc | Quản lý state trên spy hoặc tránh chia sẻ object mutable |
| Không gọi được method abstract thật | Không tồn tại implementation để thực thi | Stub method abstract hoặc tạo implementation cụ thể |
| Test chỉ verify mock được gọi, không chạy logic | Mock cả SUT mà không bật real method cần thiết | Dùng SUT thật và mock collaborator |
| `InvalidUseOfMatchersException` | Trộn matcher với literal trong một invocation | Dùng `eq(...)` cho các đối số còn lại |

Khi test partial mock thất bại, hãy xác định **method nào đang chạy thật, method nào đang bị mock, và method nào chỉ trả default value**. Đó thường là cách nhanh nhất để tìm ra lý do sai kết quả hoặc exception.

## 18. Bài tập thực hành

Cho một class xử lý định dạng mã giao dịch:

```java
class TransactionReference {
    public String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Mã trống");
        }
        return raw.trim().toUpperCase(java.util.Locale.ROOT);
    }

    public String format(String raw, int year) {
        if (year < 2020) {
            throw new IllegalArgumentException("Năm không hợp lệ");
        }
        return year + "-" + normalize(raw);
    }
}
```

### Yêu cầu

1. Tạo `mock(TransactionReference.class)`; dùng `doCallRealMethod` để `format("abc", 2026)` chạy thật, đồng thời stub `normalize("abc")` trả `"ABC"`. Assert `"2026-ABC"`.
2. Giữ mock thuần, thử gọi `format("xyz", 2026)` khi chưa stub. Quan sát giá trị mặc định; giải thích vì sao đó **không phải** logic production.
3. Tạo `mock(TransactionReference.class, CALLS_REAL_METHODS)`; test `format(" abc ", 2026)` cho kết quả `"2026-ABC"` mà không cần stub `normalize`.
4. Trên mock `CALLS_REAL_METHODS`, thử dùng `doReturn("SPECIAL").when(ref).normalize("abc")`. Kiểm tra `format("abc", 2026)` cho `"2026-SPECIAL"`.
5. Tạo `spy(new TransactionReference())` và so sánh kết quả với hai kiểu mock trên.
6. Viết test lỗi `format("abc", 2019)` và phân tích trường hợp nào bắt buộc chạy method thật để validation xảy ra.
7. Refactor thành một object thật có phương thức `format` và một port `Normalizer` được inject. Viết test object thật, mock `Normalizer`. So sánh độ phụ thuộc vào helper nội bộ giữa hai kiểu test.

### Câu hỏi tự kiểm tra

- Vì sao `doCallRealMethod().when(mock).format("abc", 2026)` không làm **mọi** lời gọi `format(...)` chạy thật?
- Vì sao `mock(Type.class, CALLS_REAL_METHODS)` có thể đọc field `null` dù method chạy là implementation thật?
- Vì sao `when(spy.method())` có thể làm thay đổi trạng thái ngay trong Arrange?
- Khi nào `verify(mock).internalMethod(...)` gây test dễ vỡ?
- Đâu là tình huống `new RealObject()` tốt hơn cả spy và partial mock?

## 19. Tổng kết

`doCallRealMethod()` cho phép **một lời gọi/method được chọn** trên mock thực thi code thật. `CALLS_REAL_METHODS` đặt **chạy method thật làm phản hồi mặc định** cho mock, nhưng những stubbing cụ thể vẫn được ưu tiên. `spy(realObject)` cũng thường chạy method thật, song bắt đầu từ trạng thái của một instance đã khởi tạo, khác với mock có constructor thường bị bỏ qua.

Hãy đặc biệt nhớ sự khác biệt giữa `when(...).thenCallRealMethod()` và `doCallRealMethod().when(...)`: biểu thức trong `when` có thể chạy method thật **ngay lúc cấu hình** trên spy hoặc mock `CALLS_REAL_METHODS`. Các dạng `do...when(...)` giúp giảm rủi ro ấy.

Partial mock là công cụ hữu ích trong một số trường hợp kế thừa, code khó tách hoặc kiểm chứng có chủ đích. Nhưng trong unit test thông thường, **chạy đối tượng nghiệp vụ thật, mock dependency ngoài, assert kết quả và verify tương tác vừa đủ** thường cho test rõ ràng, đáng tin cậy và ít dễ vỡ khi refactor hơn.
