# Đọc tham số, phương thức và mock trong một Answer

Trong Mockito, `thenReturn(...)` đủ cho những test mà dependency trả một giá trị cố định. Khi phản hồi phải **phụ thuộc vào đối số thực tế**, khi một callback cần **ghi nhận lời gọi**, hoặc khi một chính sách trả lời phải **phân biệt nhiều phương thức**, ta có thể dùng `Answer<T>`.

Điểm cốt lõi của `Answer` là tham số `InvocationOnMock`: nó cho biết **lời gọi nào đang được xử lý, với các đối số nào, trên mock nào**. Thông qua các phương thức `getArgument(...)`, `getArguments()`, `getMethod()` và `getMock()`, test có thể mô phỏng một phản hồi động có kiểm soát mà không cần tạo dependency thật.

> Bài này tập trung vào **đọc thông tin lời gọi bên trong một Answer**. Không nên viết một Answer phức tạp chỉ vì Mockito cho phép: nếu `thenReturn(...)` diễn đạt được kịch bản, lựa chọn đơn giản thường dễ đọc và bền vững hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết một `Answer<T>` bằng lambda và gắn vào một stubbing qua `thenAnswer(...)`.
2. Đọc đối số theo vị trí bằng `getArgument(index)` hoặc `getArgument(index, Class<T>)`.
3. Đọc tất cả đối số bằng `getArguments()` và hiểu vấn đề kiểu dữ liệu, `null`, index và varargs.
4. Sử dụng `getMethod()` để xem tên, kiểu trả về và chữ ký tham số của phương thức được gọi.
5. Sử dụng `getMock()` để nhận diện **chính instance mock** đang nhận lời gọi.
6. Phân biệt `thenAnswer`, `doAnswer` và `withSettings().defaultAnswer(...)`.
7. Xác định khi nào nên dùng `ArgumentCaptor` hoặc `verify(...)` thay cho một Answer chỉ để quan sát.
8. Tránh đặt lại thuật toán của đối tượng đang kiểm thử vào Answer, gây test xanh giả hoặc khó refactor.

## 2. Answer<T> và InvocationOnMock là gì?

`org.mockito.stubbing.Answer<T>` là một functional interface. Phương thức quan trọng của nó có dạng:

```java
T answer(org.mockito.invocation.InvocationOnMock invocation)
        throws Throwable;
```

Mockito gọi `answer(...)` khi **một lời gọi trên mock khớp với stubbing dùng Answer** hoặc khi lời gọi chưa stub được chuyển tới **default answer tùy chỉnh** của mock. Giá trị `T` phải tương thích với kiểu trả về mà phương thức được mock yêu cầu.

Ví dụ ngắn:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GreetingPort {
    String greet(String name);
}

GreetingPort greetings = mock(GreetingPort.class);

when(greetings.greet("Lan"))
        .thenAnswer(invocation -> {
            String name = invocation.getArgument(0);
            return "Xin chào, " + name;
        });

// Khi được gọi, greetings.greet("Lan") trả "Xin chào, Lan".
```

Ở đây `getArgument(0)` đọc **giá trị thật được truyền trong lời gọi khớp**. `thenAnswer` không được dùng để kiểm tra xem Mockito có hoạt động đúng không; trong một unit test nghiệp vụ, hãy chạy service thật sử dụng `GreetingPort` rồi assert **kết quả quan sát được của service**.

### Luồng xử lý một lời gọi

```mermaid
flowchart TD
    A["SUT gọi phương thức trên dependency mock"] --> B{"Có stubbing phù hợp?"}
    B -- "Có thenAnswer" --> C["Mockito gọi Answer.answer(invocation)"]
    B -- "Không" --> D["Dùng default answer của mock"]
    C --> E["getArguments / getArgument: đối số"]
    C --> F["getMethod: Method phản chiếu"]
    C --> G["getMock: mock nhận lời gọi"]
    E --> H["Trả giá trị tương thích hoặc ném ngoại lệ"]
    F --> H
    G --> H
    D --> H
    H --> I["SUT tiếp tục xử lý"]
```

## 3. Bốn API đọc thông tin lời gọi

| API | Trả về | Dùng khi |
| --- | --- | --- |
| `invocation.getArgument(0)` | Đối số ở vị trí 0; kiểu được suy ra theo ngữ cảnh | Biết rõ chữ ký và cần một đối số |
| `invocation.getArgument(1, Integer.class)` | Đối số vị trí 1 theo kiểu mong đợi | Muốn làm rõ kiểu, nhất là primitive được boxing |
| `invocation.getArguments()` | Mảng `Object[]` chứa các đối số mà Mockito cung cấp cho invocation | Cần duyệt hoặc chụp nhiều đối số |
| `invocation.getMethod()` | `java.lang.reflect.Method` | Cần tên, số tham số, kiểu tham số, kiểu trả về, overload |
| `invocation.getMock()` | Chính mock nhận lời gọi | Dùng chung một Answer cho nhiều mock hoặc ghi lại danh tính |

Một số API bổ sung:

- `getRawArguments()`: hữu ích khi muốn nhìn cách đối số được biểu diễn **trước xử lý mở rộng varargs**.
- `callRealMethod()`: yêu cầu gọi implementation thật nếu có thể; đây **không phải** một phương thức chỉ đọc và có thể gây tác dụng phụ. Không dùng nó tùy tiện trong Answer đang mô phỏng dependency ngoài.

**Chỉ số đối số bắt đầu từ 0**, như mảng Java. `getArgument(2)` trên method chỉ nhận hai tham số sẽ gây lỗi chỉ số. Việc ép một đối số không đúng kiểu có thể gây `ClassCastException`.

## 4. Ví dụ xuyên suốt: Answer đọc hai tham số để trả biểu phí

Ta xây một service báo phí giao hàng. Service thật sẽ lấy phí cơ bản từ cổng bên ngoài và cộng một khoản xử lý cố định. Trong test, `RateGateway` là mock; `thenAnswer` đóng vai trò **dữ liệu biểu phí của dependency**, thay vì gọi API vận chuyển thật.

### 4.1. Mã Java 17 của đối tượng cần kiểm thử

```java
record ShippingRequest(
        String orderId,
        String zone,
        int weightGrams) {
}

record ShippingQuote(String orderId, long feeVnd) {
}

interface RateGateway {
    long baseRateVnd(String zone, int weightGrams);
}

final class ShippingQuoteService {
    private static final long HANDLING_VND = 5_000L;

    private final RateGateway rates;

    ShippingQuoteService(RateGateway rates) {
        this.rates = java.util.Objects.requireNonNull(rates);
    }

    ShippingQuote quote(ShippingRequest request) {
        if (request == null
                || request.orderId() == null || request.orderId().isBlank()
                || request.zone() == null || request.zone().isBlank()
                || request.weightGrams() <= 0) {
            throw new IllegalArgumentException("Thông tin giao hàng không hợp lệ");
        }

        long baseRate =
                rates.baseRateVnd(request.zone(), request.weightGrams());
        if (baseRate < 0) {
            throw new IllegalStateException("Đơn giá không hợp lệ");
        }

        return new ShippingQuote(
                request.orderId(),
                Math.addExact(baseRate, HANDLING_VND));
    }
}
```

Phạm vi unit test của `ShippingQuoteService` là **kiểm tra đầu vào, nhận phí từ dependency, cộng phí xử lý và trả báo giá**. Phí cơ bản ở đây được mô phỏng; thuật toán tính biểu phí thật của đơn vị vận chuyển sẽ cần test riêng.

### 4.2. Unit test hoàn chỉnh: đọc đối số, method và mock

```java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.stubbing.Answer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ShippingQuoteServiceTest {
    record SeenCall(
            Method method,
            Object mock,
            String zone,
            int grams,
            int argumentCount) {
    }

    @Test
    void docThamSoPhuongThucVaMockTrongAnswer() throws Exception {
        RateGateway rates = mock(RateGateway.class);
        ShippingQuoteService service = new ShippingQuoteService(rates);
        List<SeenCall> seen = new ArrayList<>();

        Answer<Long> rateTable = invocation -> {
            String zone = invocation.getArgument(0, String.class);
            int grams = invocation.getArgument(1, Integer.class);
            Object[] arguments = invocation.getArguments();

            seen.add(new SeenCall(
                    invocation.getMethod(),
                    invocation.getMock(),
                    zone,
                    grams,
                    arguments.length));

            long base = "CITY".equals(zone) ? 12_000L : 20_000L;
            long weightFee = (grams / 1_000L) * 2_000L;
            return base + weightFee;
        };

        when(rates.baseRateVnd(anyString(), anyInt()))
                .thenAnswer(rateTable);

        ShippingQuote city = service.quote(
                new ShippingRequest("O-1", "CITY", 2_500));
        ShippingQuote remote = service.quote(
                new ShippingRequest("O-2", "REMOTE", 1_300));

        // CITY: 12.000 + 4.000 + 5.000 phí xử lý.
        assertEquals(new ShippingQuote("O-1", 21_000L), city);
        // REMOTE: 20.000 + 2.000 + 5.000 phí xử lý.
        assertEquals(new ShippingQuote("O-2", 27_000L), remote);

        assertEquals(2, seen.size());
        assertEquals("CITY", seen.get(0).zone());
        assertEquals(2_500, seen.get(0).grams());
        assertEquals(2, seen.get(0).argumentCount());
        assertSame(rates, seen.get(0).mock());
        assertEquals(
                RateGateway.class.getMethod(
                        "baseRateVnd", String.class, int.class),
                seen.get(0).method());
        assertSame(rates, seen.get(1).mock());

        verify(rates).baseRateVnd("CITY", 2_500);
        verify(rates).baseRateVnd("REMOTE", 1_300);
    }
}
```

Ở test này:

1. `when(...).thenAnswer(rateTable)` thiết lập **một stubbing** áp dụng cho cả hai lời gọi khớp matcher.
2. `getArgument(0, String.class)` trả vùng giao hàng, còn `getArgument(1, Integer.class)` trả cân nặng; giá trị `int` được boxing thành `Integer` khi đọc qua API generic.
3. `getArguments()` cho mảng có **hai đối số** của method `baseRateVnd(...)`.
4. `getMethod()` cho phép đối chiếu đúng `Method` khai báo bởi `RateGateway`.
5. `getMock()` chỉ ra **mock `rates`**, không phải service thật.
6. Assertion về `ShippingQuote` chứng minh **service chạy quy tắc phí xử lý**, thay vì chỉ kiểm tra Answer tự trả giá trị nào.
7. `verify(...)` giúp bảo vệ zone và cân nặng truyền sang dependency; không cần verify mọi lời gọi nội bộ của service.

Đây là ví dụ giáo dục về **phản hồi phụ thuộc tham số**. Nếu mỗi test chỉ cần một con số cố định, hai dòng `when(rates.baseRateVnd("CITY", 2_500)).thenReturn(16_000L)` sẽ ngắn và ít logic giả hơn. Không nên đưa thuật toán biểu phí production vào Answer rồi dùng chính Answer ấy làm bằng chứng rằng thuật toán tính phí thật đúng.

## 5. getArgument: đọc đúng vị trí và đúng kiểu

Method:

```java
long baseRateVnd(String zone, int weightGrams);
```

có hai tham số theo thứ tự:

| Index | Giá trị runtime | Kiểu tương ứng |
| --- | --- | --- |
| `0` | `"CITY"` | `String` |
| `1` | `2_500` | `int`, được boxing thành `Integer` trong `Object[]` |

Hai cách đọc:

```java
String zone = invocation.getArgument(0);
int grams = invocation.getArgument(1);
```

hoặc:

```java
String zone = invocation.getArgument(0, String.class);
int grams = invocation.getArgument(1, Integer.class);
```

Cách thứ hai làm rõ kiểu mong đợi và tránh phụ thuộc vào khả năng suy luận generic ở một số biểu thức Java. Nó **không biến đổi** một `String` thành `Integer`; nếu dữ liệu không có kiểu đúng, cần sửa chữ ký hoặc logic test chứ không ép kiểu tùy tiện.

### Kiểm tra null và giới hạn index

`getArgument(...)` có thể trả `null` nếu chính lời gọi nhận `null` ở vị trí đó và kiểu method cho phép; đừng gọi `zone.startsWith(...)` khi chưa xác định `zone != null` nếu điều kiện này quan trọng.

Ví dụ Answer có xử lý dữ liệu lỗi một cách tường minh:

```java
Answer<String> reply = invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    if (recipient == null || recipient.isBlank()) {
        throw new IllegalArgumentException("Thiếu người nhận");
    }
    return "ACCEPTED:" + recipient;
};
```

Đây là minh họa về cách đọc và kiểm tra tham số, không phải lý do để thay validation production bằng logic trong mock. Nếu việc kiểm tra người nhận là trách nhiệm của service thật, hãy test trực tiếp service và chỉ dùng Answer cho phản hồi của collaborator.

## 6. getArguments: lấy toàn bộ danh sách đối số

`getArguments()` trả về `Object[]`, phù hợp khi:

- Cần ghi lại nhiều trường của lời gọi trong một snapshot để assert sau bước Act.
- Có một helper dùng chung cho vài method cùng hợp đồng.
- Cần quan sát số tham số hoặc duyệt các giá trị theo thứ tự.

Ví dụ:

```java
Answer<Object> inspect = invocation -> {
    Object[] args = invocation.getArguments();
    String method = invocation.getMethod().getName();

    // Không sửa mảng args hoặc các object mutable bên trong.
    System.out.println(method + " có " + args.length + " đối số");
    return org.mockito.Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

`System.out.println` chỉ là ví dụ nhìn giá trị lúc học; trong test tự động, nên **lưu snapshot vào một cấu trúc thuộc fixture và assert** thay vì dựa vào nội dung console.

Trong các trường hợp varargs, cần chú ý Mockito có thể cung cấp các tham số varargs ở dạng **đã mở rộng** qua `getArguments()`. `getRawArguments()` giúp đọc dạng đối số gốc khi cần phân biệt mảng varargs ở chữ ký Java. Không nên tự viết logic index cố định dựa trên giả định một đối số `String...` luôn là một phần tử `String[]` trong `getArguments()`.

Ví dụ hợp đồng có varargs:

```java
interface TagPort {
    void publish(String event, String... tags);
}
```

Đối với `publish("CREATED", "order", "priority")`, hãy kiểm tra hành vi mở rộng/raw arguments của phiên bản Mockito trong dự án nếu Answer thực sự cần đọc `tags`; hoặc tránh phân tích varargs phức tạp bằng cách kiểm tra tham số ở tầng API chuyên biệt hơn. `getMethod().isVarArgs()` là thông tin hữu ích trước khi truy cập cấu trúc varargs.

## 7. getMethod: phân biệt method và chữ ký overload

`getMethod()` trả về `java.lang.reflect.Method`, có thể cung cấp:

| Method phản chiếu | Ý nghĩa |
| --- | --- |
| `getName()` | Tên method |
| `getParameterCount()` | Số tham số khai báo trong chữ ký |
| `getParameterTypes()` | Danh sách kiểu tham số khai báo |
| `getReturnType()` | Kiểu trả về (`void.class`, `int.class`, `String.class`, v.v.) |
| `getDeclaringClass()` | Class/interface khai báo method |
| `isVarArgs()` | Method được khai báo với varargs hay không |

**Chỉ kiểm tra tên method là chưa đủ khi có overload.** Ví dụ:

```java
interface RemoteSettings {
    String read(String key);
    String read(String key, String fallback);
    int revision();
}
```

Hai method `read` cùng tên nhưng số tham số khác nhau. Một default answer có thể phân biệt chúng bằng `Method`:

```java
import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

Answer<Object> defaults = invocation -> {
    java.lang.reflect.Method method = invocation.getMethod();

    if ("read".equals(method.getName())
            && method.getParameterCount() == 1
            && method.getParameterTypes()[0] == String.class) {
        return "configured";
    }

    if ("read".equals(method.getName())
            && method.getParameterCount() == 2
            && method.getParameterTypes()[0] == String.class
            && method.getParameterTypes()[1] == String.class) {
        return invocation.getArgument(1, String.class);
    }

    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

RemoteSettings settings = mock(
        RemoteSettings.class,
        withSettings().defaultAnswer(defaults));
```

Kết quả minh họa:

```java
assertEquals("configured", settings.read("delivery.mode"));
assertEquals("fallback", settings.read("unknown", "fallback"));
assertEquals(0, settings.revision());
```

Đây là **ví dụ kỹ thuật để quan sát dispatch của Answer**, không phải bài test nghiệp vụ: các assertion đang kiểm tra chính fixture mock. Trong dự án thực, nên kiểm thử một service thật gọi `RemoteSettings` và quan sát kết quả của service.

### Vì sao ủy quyền về RETURNS_DEFAULTS?

`Answers.RETURNS_DEFAULTS.answer(invocation)` bảo toàn cơ chế trả mặc định phù hợp của Mockito cho method chưa có quy tắc riêng. Nếu chỉ trả `null` từ một `Answer<Object>` cho mọi method, lời gọi trả primitive như `int revision()` có thể lỗi; một method trả `Optional` cũng có thể gây `NullPointerException` khi service dùng kết quả.

Đừng triển khai hàng trăm trường hợp dựa vào tên method nếu nhu cầu thật chỉ là hai giá trị cụ thể trong một test. Hãy dùng `when(...).thenReturn(...)` hoặc tạo một fake đơn giản khi dependency có trạng thái phong phú.

## 8. getMock: xác định instance nào nhận lời gọi

`invocation.getMock()` trả **instance mock** đang nhận lời gọi, không phải class của mock, không phải đối tượng nghiệp vụ thật. Thông tin này có ích khi cùng một Answer được chia sẻ cho **nhiều mock cùng interface**.

Ví dụ với hai nguồn cấu hình, mỗi mock phải có tên riêng:

```java
import java.util.IdentityHashMap;
import java.util.Map;

import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

interface OriginPort {
    String source();
    int maxAttempts();
}

Map<Object, String> labels = new IdentityHashMap<>();

Answer<Object> byMock = invocation -> {
    if (invocation.getMethod().getName().equals("source")
            && invocation.getMethod().getParameterCount() == 0) {
        return labels.get(invocation.getMock());
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

OriginPort primary = mock(
        OriginPort.class, withSettings().defaultAnswer(byMock));
OriginPort backup = mock(
        OriginPort.class, withSettings().defaultAnswer(byMock));

labels.put(primary, "primary");
labels.put(backup, "backup");

assertEquals("primary", primary.source());
assertEquals("backup", backup.source());
assertEquals(0, primary.maxAttempts());
```

`IdentityHashMap` ở đây chỉ dùng để diễn đạt rõ **so sánh instance bằng tham chiếu** khi tra cứu: hai mock cùng kiểu vẫn là hai đối tượng khác nhau. Đừng đưa pattern này vào tất cả fixture; thường việc tạo hai mock với stubbing riêng sẽ đơn giản hơn.

Khi cần kiểm chứng danh tính mock được ghi nhận, JUnit có `assertSame(expectedMock, actualMock)`. Trong test `ShippingQuoteServiceTest` ở mục 4, ta đã dùng `assertSame(rates, seen.get(0).mock())`; điều đó chứng minh `getMock()` trả về đúng mock đã được inject.

### Cần tránh điều gì?

- Không giả định `getMock()` trả đối tượng thật phía sau một spy; nó trả đối tượng mock/spy đang nhận invocation.
- Không dùng `getMock().toString()` làm định danh nghiệp vụ ổn định.
- Không coi tên class của mock là dấu hiệu chắc chắn của nhánh nghiệp vụ, vì nhiều mock có thể cùng interface.
- Đừng dùng so sánh identity thay cho kiểm tra giá trị của một DTO. `same(...)` và `eq(...)` là hai ý nghĩa khác nhau.

## 9. thenAnswer, doAnswer và defaultAnswer có phạm vi khác nhau

| API | Áp dụng cho | Tình huống sử dụng |
| --- | --- | --- |
| `when(mock.method(...)).thenReturn(value)` | Một stubbing cụ thể | Giá trị cố định, rõ kịch bản |
| `when(mock.method(...)).thenAnswer(answer)` | Một stubbing cụ thể | Phản hồi phụ thuộc đối số thực tế |
| `doAnswer(answer).when(mock).voidMethod(...)` | Một stubbing cụ thể, dùng được với `void` | Quan sát hoặc mô phỏng tác dụng phụ của method `void` |
| `withSettings().defaultAnswer(answer)` | Lời gọi **chưa có stubbing phù hợp** trên một mock | Chính sách dự phòng của mock |

Mẫu `thenAnswer`:

```java
when(rates.baseRateVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String zone = invocation.getArgument(0);
            int grams = invocation.getArgument(1);
            return "CITY".equals(zone) ? 12_000L : 20_000L;
        });
```

Mẫu này chỉ gắn vào `baseRateVnd(...)` khi hai đối số khớp matcher; nó **không thay đổi default answer của toàn bộ mock**.

Mẫu `defaultAnswer`:

```java
Answer<Object> fallback = invocation -> {
    if (invocation.getMethod().getName().equals("source")) {
        return "test-source";
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

OriginPort origin = mock(
        OriginPort.class,
        withSettings().defaultAnswer(fallback));
```

Giữa hai mẫu, **stubbing khớp có quyền ưu tiên** hơn default answer. Khi test cần phản hồi riêng cho một tình huống, `thenAnswer`/`thenReturn` thường rõ hơn `defaultAnswer` quá rộng.

## 10. doAnswer với method void: đọc dữ liệu được gửi

`doAnswer` đặc biệt hữu ích khi method của collaborator trả `void`, vì không thể dùng `when(mock.voidMethod(...))`.

Giả sử service thật gửi một bản ghi audit:

```java
interface AuditPort {
    void record(String category, String detail);
}

final class OrderWorkflow {
    private final AuditPort audit;

    OrderWorkflow(AuditPort audit) {
        this.audit = java.util.Objects.requireNonNull(audit);
    }

    void confirm(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Mã đơn rỗng");
        }
        audit.record("ORDER", "CONFIRMED:" + orderId);
    }
}
```

Trong test:

```java
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

AuditPort audit = mock(AuditPort.class);
List<String> observed = new ArrayList<>();

doAnswer(invocation -> {
    String category = invocation.getArgument(0, String.class);
    String detail = invocation.getArgument(1, String.class);
    observed.add(category + ":" + detail);
    return null; // Method void: không có kết quả trả về.
}).when(audit).record(anyString(), anyString());

new OrderWorkflow(audit).confirm("O-9");
assertEquals(List.of("ORDER:CONFIRMED:O-9"), observed);
```

Trong `doAnswer`, đối số vẫn được đọc từ `InvocationOnMock` giống `thenAnswer`. Nếu Answer muốn giả lập lỗi, nó có thể `throw new IllegalStateException(...)`; đó là lỗi **giả lập của collaborator**, không phải logic từ service thật.

**Có cần doAnswer chỉ để kiểm tra hai đối số không?** Thường là không. Đoạn test trên có thể viết ngắn hơn:

```java
AuditPort audit = mock(AuditPort.class);
new OrderWorkflow(audit).confirm("O-9");
verify(audit).record("ORDER", "CONFIRMED:O-9");
```

`verify(...)` đủ khi chỉ cần xác minh một lời gọi. Hãy dùng `doAnswer` khi code cần **quan sát phản hồi động, mô phỏng callback hoặc tác dụng phụ có ích cho kịch bản**, không phải vì mọi method `void` đều cần stub.

## 11. Giá trị trả về phải tương thích chữ ký method

Một `Answer<Long>` cho method `long baseRateVnd(...)` phải trả giá trị có thể unbox thành `long`. Ví dụ:

```java
Answer<Long> validRate = invocation -> 12_000L;
```

Một số lỗi thường gặp:

- Trả `String` cho method khai báo `int` hoặc `long`.
- Trả `null` cho method trả primitive.
- Trả `null` cho method trả `Optional<T>`, sau đó service gọi `map(...)` hoặc `isEmpty()` và phát sinh `NullPointerException`.
- Đọc `Integer` nhưng ép thành `String` ở index tương ứng với `weightGrams`.
- Ném exception không phù hợp hợp đồng method hay không phải lỗi mà kịch bản đang mô phỏng.

Với `Answer<Object>` làm default answer, hãy dùng `getMethod().getReturnType()` để hiểu chữ ký, hoặc **ủy quyền `Answers.RETURNS_DEFAULTS`** khi method không thuộc quy tắc tùy chỉnh.

```java
Answer<Object> safeFallback = invocation -> {
    if (invocation.getMethod().getName().equals("source")
            && invocation.getMethod().getReturnType() == String.class) {
        return "test-source";
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

Kiểu generic trong `Answer<T>` giúp kiểm tra một phần ở thời điểm biên dịch, nhưng không bảo đảm mọi giá trị runtime trả từ `Answer<Object>` đều phù hợp. Khi phát sinh lỗi kiểu trả về, hãy kiểm tra cả chữ ký method lẫn giá trị từ lambda.

## 12. Bẫy khi default answer fail-fast và cú pháp when(...)

Một default answer có thể được viết để **ném lỗi ngay khi gặp lời gọi chưa stub**:

```java
Answer<Object> failUnexpected = invocation -> {
    throw new AssertionError(
            "Chưa khai báo: " + invocation.getMethod().getName());
};

RateGateway rates = mock(
        RateGateway.class,
        withSettings().defaultAnswer(failUnexpected));
```

Hãy nhớ cú pháp:

```java
when(rates.baseRateVnd("CITY", 1_000)).thenReturn(12_000L);
```

phải **đánh giá biểu thức `rates.baseRateVnd(...)` trước** để Mockito ghi nhận stubbing. Nếu chưa có stub nào khớp, default answer fail-fast có thể chạy ngay trong giai đoạn Arrange và ném lỗi trước khi tới `thenReturn(...)`.

Với chính sách fail-fast như vậy, dùng dạng `doReturn` hoặc `doAnswer`:

```java
doReturn(12_000L)
        .when(rates).baseRateVnd("CITY", 1_000);
```

hoặc:

```java
doAnswer(invocation -> 12_000L)
        .when(rates).baseRateVnd("CITY", 1_000);
```

Cần static import `org.mockito.Mockito.doReturn` hoặc `doAnswer`. Không cần chọn fail-fast cho mọi mock: điều đó có thể khiến setup dài, làm các test nhạy cảm với những lời gọi không liên quan. Trong đa số unit test, hãy dùng default của Mockito và stub những điều kiện nghiệp vụ thực sự quan trọng.

## 13. Phân biệt đọc đối số bằng Answer và ArgumentCaptor

Khi muốn quan sát dữ liệu truyền sang dependency, có hai kỹ thuật:

**Answer:** thực thi code **ngay khi lời gọi mock xảy ra** và có thể quyết định giá trị trả về.

**ArgumentCaptor:** thường lấy lại đối số **sau khi SUT chạy**, tại bước verify, để assert nội dung.

Ví dụ:

```java
import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.verify;

AuditPort audit = mock(AuditPort.class);
new OrderWorkflow(audit).confirm("O-9");

ArgumentCaptor<String> detail =
        ArgumentCaptor.forClass(String.class);

verify(audit).record(
        org.mockito.ArgumentMatchers.eq("ORDER"),
        detail.capture());

assertEquals("CONFIRMED:O-9", detail.getValue());
```

Nếu chỉ cần biết nội dung, `verify(audit).record("ORDER", "CONFIRMED:O-9")` còn đơn giản hơn. Dùng `ArgumentCaptor` khi cần nhiều assertion trên DTO hoặc nhiều lời gọi; dùng `Answer` nếu phản hồi phụ thuộc đối số hoặc cần mô phỏng một callback đặc biệt.

| Nhu cầu | Công cụ ưu tiên |
| --- | --- |
| Method trả kết quả cố định | `thenReturn` |
| Kết quả phải phụ thuộc đối số | `thenAnswer` + `getArgument` |
| Method `void` cần callback/tác dụng phụ mô phỏng | `doAnswer` |
| Xem đối số sau khi service chạy | `verify` hoặc `ArgumentCaptor` |
| Phân biệt nhiều method chưa stub trên cùng mock | Custom `defaultAnswer` + `getMethod` |
| Phân biệt hai mock dùng chung một Answer | `getMock` |
| Kiểm tra một thuộc tính của đối số | `argThat` hoặc matcher chuyên biệt |

## 14. Các nguyên tắc để Answer không che lỗi nghiệp vụ

`Answer` được dùng để **cô lập dependency**. Nó không nên tự trở thành một phiên bản thứ hai của phần mềm cần kiểm thử.

### 14.1. Không mô phỏng lại chính thuật toán của SUT

Nếu `ShippingQuoteService` chịu trách nhiệm cộng phí xử lý 5.000 VND, Answer chỉ nên mô phỏng **phí cơ bản do RateGateway trả**. Nếu Answer lại trả luôn giá trị có cả phí xử lý, ta có thể vô tình kiểm tra một phép tính bị lặp hoặc bỏ qua logic thật.

### 14.2. Có dữ liệu đối lập và giá trị biên

Test chỉ dùng `"CITY"` có thể không phát hiện việc service truyền nhầm zone cố định. Tạo thêm test `"REMOTE"`, mức cân nặng khác và kiểm tra tham số gửi sang gateway. Tránh dùng `anyString()`/`anyInt()` quá rộng mà không assert đầu vào thật khi chúng là một phần hợp đồng.

### 14.3. Không lưu trạng thái toàn cục hoặc phụ thuộc thời gian thật

Một Answer dùng `Instant.now()`, `Random` không kiểm soát hoặc bộ đếm static có thể làm test phụ thuộc thời điểm và thứ tự chạy. Ưu tiên dữ liệu cố định, state nằm trong từng test hoặc đối tượng cung cấp thời gian được inject.

### 14.4. Đừng gọi I/O thật từ Answer

Nếu Answer thật sự gọi HTTP hoặc database, unit test không còn được cô lập. Hãy để integration test kiểm tra adapter thật; Answer của unit test chỉ mô phỏng phản hồi cần thiết.

### 14.5. Tránh logic phức tạp trong lambda

Một Answer hàng trăm dòng điều khiển nhiều trạng thái có thể cho thấy mock đang mô phỏng cả subsystem. Hãy cân nhắc một **fake/in-memory implementation** có hợp đồng rõ ràng, hoặc chia lại interface theo mục đích sử dụng.

## 15. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `ClassCastException` trong Answer | Đọc sai index hoặc ép đối số sang kiểu khác chữ ký | Kiểm tra `getMethod().getParameterTypes()` và vị trí `getArgument` |
| `IndexOutOfBoundsException` hoặc lỗi index | Method có ít đối số hơn giả định | Kiểm tra `getArguments().length`, xử lý overload/varargs |
| Mockito báo sai kiểu giá trị trả về | Answer trả giá trị không tương thích | Xem `getMethod().getReturnType()`, dùng `Answer<T>` cụ thể |
| `NullPointerException` sau khi gọi mock | Answer trả `null` cho container mà SUT kỳ vọng không-null | Trả `Optional.empty()` phù hợp hoặc fallback `RETURNS_DEFAULTS` |
| Kịch bản luôn trả giống nhau dù đối số khác | Answer bỏ qua `getArgument` hoặc matcher quá rộng | Đọc đúng đối số; kiểm tra kịch bản đối lập |
| Không vào `thenAnswer` | Stubbing không khớp method/đối số, hoặc SUT không gọi dependency mong đợi | Kiểm tra `verify(...)`, matcher và đối tượng mock được inject |
| Nhầm overload cùng tên | Chỉ dùng `getName()` | Kiểm tra thêm `getParameterCount()`/`getParameterTypes()` |
| Không phân biệt được hai mock | Dùng class name thay vì instance | Dùng `getMock()`/`assertSame(...)` |
| Default answer ném lỗi ngay khi stubbing | `when(mock.call(...))` đã thực thi default answer | Dùng `doReturn(...)`/`doAnswer(...)` khi cấu hình |
| Test đỏ sau refactor dù output đúng | Answer/verification phụ thuộc chi tiết nội bộ | Thu hẹp mô phỏng về hợp đồng dependency và assert hành vi |
| Test chỉ xác nhận Answer trả đúng | SUT không thực sự được chạy | Tạo SUT thật, stub dependency và kiểm tra kết quả/tương tác |

Đọc lỗi từ Mockito và stack trace cùng với **lời gọi thật** trước khi sửa stubbing. Việc thay `eq("CITY")` thành `anyString()` để test xanh có thể che một lỗi truyền sai zone mà chính test cần phát hiện.

## 16. Bài tập thực hành

Giả sử bạn có một workflow tạo hóa đơn với interface:

```java
interface InvoiceNumberPort {
    String nextNumber(String branchCode, int year);
    String providerName();
}

record InvoiceDraft(String branchCode, int year, long totalVnd) {}
record IssuedInvoice(String number, long totalVnd) {}
```

`InvoiceService.issue(InvoiceDraft)` phải từ chối tổng tiền không dương, gọi `InvoiceNumberPort.nextNumber(...)` bằng **đúng branchCode và year**, rồi trả `IssuedInvoice` với số hóa đơn và tổng tiền ban đầu.

### Yêu cầu

1. Tạo mock `InvoiceNumberPort`, dùng `thenAnswer` trên `nextNumber(anyString(), anyInt())`.
2. Dùng `getArgument(0, String.class)` và `getArgument(1, Integer.class)` để tạo số hóa đơn có dạng `branchCode + "-" + year + "-001"`.
3. Trong Answer, lưu `getMethod()` và `getMock()` vào một snapshot thuộc fixture; sau Act kiểm tra tên method `"nextNumber"`, kiểu trả về `String.class` và mock đúng instance.
4. Viết test cho hai chi nhánh `"HN"` và `"HCM"`, assert số hóa đơn, tổng tiền và `verify(...)` đối số thực tế.
5. Viết test tổng tiền bằng 0: service phải ném `IllegalArgumentException` và `verifyNoInteractions(numbers)`; **không cần stubbing**.
6. Thử tạo Answer làm default cho `providerName()` trả `"sandbox"`, còn method khác fallback `Answers.RETURNS_DEFAULTS`.

### Câu hỏi tự kiểm tra

- Vì sao `getMock()` khác `getMethod().getDeclaringClass()`?
- Nếu method có hai overload `nextNumber(String)` và `nextNumber(String, int)`, vì sao `getName()` chưa đủ?
- Khi `nextNumber(...)` trả chuỗi cố định trong mọi test, có cần `thenAnswer` không?
- Nếu chỉ muốn kiểm tra số hóa đơn được gửi sang port khác, nên chọn `Answer`, `ArgumentCaptor` hay `verify(...)`?
- Nếu default answer cố ý ném ngoại lệ, tại sao `doReturn(...)` thường an toàn hơn `when(...).thenReturn(...)` trong bước Arrange?

## 17. Tổng kết

`InvocationOnMock` là nguồn thông tin giúp `Answer` phản hồi theo **lời gọi thực tế**:

- `getArgument(...)` đọc một đối số theo vị trí và kiểu.
- `getArguments()` đọc danh sách đối số, cần chú ý kiểu và varargs.
- `getMethod()` đọc phương thức `Method`, hữu ích khi phân biệt overload và kiểu trả về.
- `getMock()` nhận diện **instance mock** được gọi.

Hãy chọn `thenAnswer` khi phản hồi phải phụ thuộc đối số, `doAnswer` cho callback hoặc method `void` khi thật sự cần, và `defaultAnswer` khi cần chính sách dự phòng của **một mock**. Với những kịch bản đơn giản, `thenReturn`, `verify` hoặc `ArgumentCaptor` giúp test ngắn và dễ hiểu hơn.

Cuối cùng, một Answer tốt **chỉ mô phỏng phần phụ thuộc cần cô lập**; logic nghiệp vụ phải chạy trên **đối tượng thật đang kiểm thử**. Kết hợp dữ liệu test có chủ đích, assertion kết quả và verification vừa đủ để tránh test xanh giả và giữ test bền vững khi refactor.
