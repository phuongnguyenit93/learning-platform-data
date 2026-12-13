# Tùy chỉnh defaultAnswer cho một mock

Trong Mockito, khi một method của mock được gọi mà **không có stubbing phù hợp**, thư viện phải quyết định trả về gì. Theo cấu hình thông thường, câu trả lời mặc định (`RETURNS_DEFAULTS`) có thể là `false`, `0`, collection rỗng, `Optional.empty()` hoặc `null`, tùy kiểu trả về. Nhưng đôi khi bài kiểm thử cần một quy tắc khác: ví dụ cung cấp một giá trị cấu hình chung cho nhiều lời gọi, hoặc báo lỗi ngay khi code gọi một method mà test chưa dự liệu.

Mockito cho phép đặt **default answer riêng cho từng mock** thông qua `Answer<?>` và `withSettings().defaultAnswer(...)`. Đây là công cụ hữu ích khi phải kiểm soát nhiều lời gọi chưa stub, song cũng dễ che giấu thiếu sót trong dữ liệu test nếu sử dụng quá rộng.

> Nguyên tắc chính: **default answer là phương án dự phòng cho lời gọi chưa stub**. Nó không thay thế việc stub rõ các tình huống nghiệp vụ quan trọng và không có nghĩa là mọi mock trong bộ test đều phải dùng cùng một quy tắc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả thứ tự giữa **stubbing cụ thể** và **default answer** khi Mockito xử lý một lời gọi.
2. Tạo một mock với `withSettings().defaultAnswer(...)` và một implementation `Answer<?>` do mình định nghĩa.
3. Đọc tên method, kiểu trả về và các đối số từ `InvocationOnMock` để quyết định phản hồi phù hợp.
4. Kết hợp logic tùy chỉnh với `Answers.RETURNS_DEFAULTS` cho những method còn lại.
5. Phân biệt default answer của **toàn mock** với `thenAnswer(...)` hoặc `doAnswer(...)` dành cho một stubbing cụ thể.
6. Sử dụng chiến lược *fail-fast* một cách an toàn, hiểu vì sao `doReturn(...).when(...)` quan trọng trong trường hợp ấy.
7. Nhận diện rủi ro test xanh giả và chọn cơ chế đơn giản hơn khi không cần tùy chỉnh default answer.

## 2. Mockito quyết định giá trị trả về thế nào?

Một lời gọi vào mock đi qua hai nhánh quan trọng:

```mermaid
flowchart TD
    A["Code thật gọi dependency mock"] --> B{"Có stubbing khớp method và đối số?"}
    B -- "Có" --> C["Thực hiện thenReturn / thenThrow / thenAnswer"]
    B -- "Không" --> D["Thực hiện defaultAnswer của mock"]
    C --> E["Trả giá trị hoặc ném ngoại lệ"]
    D --> E
    E --> F["Code đang kiểm thử tiếp tục xử lý"]
```

Ví dụ:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface ProductGateway {
    int countAvailable();
}

ProductGateway gateway = mock(ProductGateway.class);

// Không có stubbing cho countAvailable() -> sử dụng default answer.
int initialCount = gateway.countAvailable(); // Thường là 0.

when(gateway.countAvailable()).thenReturn(12);
int nextCount = gateway.countAvailable();    // 12 từ stubbing.
```

Từ đó, cần tách hai khái niệm:

- **Stubbing:** “Khi `countAvailable()` được gọi trong tình huống này, trả 12.”
- **Default answer:** “Khi **bất kỳ lời gọi nào chưa được stub** trên mock này xảy ra, hãy áp dụng một quy tắc dự phòng.”

Default answer không phải lời khẳng định rằng dependency thật sẽ trả kết quả như thế. Nếu dùng nó để che trường hợp chưa chuẩn bị dữ liệu, test có thể đi nhầm nhánh mà vẫn xanh.

## 3. Những default answer có sẵn

Mockito cung cấp sẵn các chiến lược qua `org.mockito.Answers`:

| Answer | Cách hoạt động | Khi cân nhắc |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Giá trị mặc định cho primitive, wrapper và những container được hỗ trợ; object thường có thể là `null` | Phần lớn unit test |
| `RETURNS_SMART_NULLS` | Cố gắng cung cấp lỗi dễ chẩn đoán hơn khi dùng một giá trị object chưa stub; có fallback tùy kiểu | Khi cần truy vết lời gọi thiếu stub |
| `RETURNS_MOCKS` | Thử trả mock cho một số kiểu trả về thay vì `null` | Trường hợp đặc biệt; có thể che dependency chưa chuẩn bị |
| `RETURNS_DEEP_STUBS` | Hỗ trợ tạo mock cho các tầng trong chuỗi gọi tương thích | Mã legacy có chuỗi truy cập khó sửa |
| `CALLS_REAL_METHODS` | Dùng method thật làm câu trả lời mặc định khi có implementation | Partial mock, phải kiểm soát tác dụng phụ |
| `RETURNS_SELF` | Trả chính mock cho lời gọi có kiểu trả về phù hợp với nó | Một số builder/fluent API |

Để dùng một answer có sẵn:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

ProductGateway gateway =
        mock(ProductGateway.class, Answers.RETURNS_SMART_NULLS);
```

Hoặc với annotation:

```java
import org.mockito.Answers;
import org.mockito.Mock;

@Mock(answer = Answers.RETURNS_SMART_NULLS)
ProductGateway gateway;
```

`@Mock(answer = ...)` nhận một giá trị trong enum `Answers`. Nếu muốn viết **Answer tùy chỉnh**, dùng `mock(..., withSettings().defaultAnswer(customAnswer))`. Không thể truyền một class triển khai `Answer` bất kỳ trực tiếp vào tham số annotation ấy.

## 4. Cú pháp tạo một mock với defaultAnswer tùy chỉnh

`Answer<T>` là functional interface có phương thức `answer(InvocationOnMock invocation)`. Vì vậy có thể viết lambda:

```java
import org.mockito.stubbing.Answer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

Answer<Object> customAnswer = invocation -> {
    // Quyết định kết quả dựa trên lời gọi chưa stub.
    return null;
};

ProductGateway gateway = mock(
        ProductGateway.class,
        withSettings().defaultAnswer(customAnswer)
);
```

Đoạn trên chỉ mô tả cú pháp: việc trả `null` cho mọi kiểu là **không an toàn** nếu method trả primitive hoặc container mà code cần sử dụng. Một custom answer thực tế phải trả giá trị **tương thích với kiểu trả về** hoặc chuyển cho answer chuẩn xử lý.

Có thể xây bằng class riêng thay cho lambda nếu nhiều test dùng chung quy tắc:

```java
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class LocalDefaults implements Answer<Object> {
    @Override
    public Object answer(InvocationOnMock invocation) throws Throwable {
        // Quy tắc tùy biến ở đây.
        return org.mockito.Answers.RETURNS_DEFAULTS.answer(invocation);
    }
}
```

Nếu quy tắc không phức tạp, lambda trong fixture test thường dễ đọc hơn việc tạo class dùng chung.

## 5. Ví dụ đầy đủ: tùy chỉnh một method và giữ các mặc định còn lại

Giả sử một service cần đọc giới hạn số lần yêu cầu từ gateway trước khi tra cứu khách hàng. Để nhiều bài test cùng sử dụng giới hạn cố định, ta muốn mock trả `3` cho `requestLimit()` khi chưa stub. Những lời gọi còn lại vẫn theo `RETURNS_DEFAULTS`.

### 5.1. Mã nghiệp vụ thật

```java
import java.util.Optional;

record Customer(String id, String displayName) {}

interface CustomerGateway {
    int requestLimit();
    Optional<Customer> findById(String id);
    boolean maintenanceMode();
}

final class GreetingService {
    private final CustomerGateway customers;

    GreetingService(CustomerGateway customers) {
        this.customers = customers;
    }

    String greet(String customerId) {
        if (customers.requestLimit() <= 0) {
            throw new IllegalStateException("Không được phép gửi yêu cầu");
        }
        if (customers.maintenanceMode()) {
            return "Hệ thống đang bảo trì";
        }
        return customers.findById(customerId)
                .map(customer -> "Xin chào, " + customer.displayName())
                .orElse("Không tìm thấy khách hàng");
    }
}
```

Service vẫn là đối tượng thật. Chỉ interface `CustomerGateway` được thay bằng mock trong bài test.

### 5.2. Unit test JUnit 5 + Mockito

```java
import org.junit.jupiter.api.Test;
import org.mockito.Answers;
import org.mockito.stubbing.Answer;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

class GreetingServiceTest {
    private CustomerGateway createGateway() {
        Answer<Object> defaults = invocation -> {
            if (invocation.getMethod().getName().equals("requestLimit")
                    && invocation.getMethod().getParameterCount() == 0) {
                return 3;
            }
            return Answers.RETURNS_DEFAULTS.answer(invocation);
        };
        return mock(CustomerGateway.class,
                withSettings().defaultAnswer(defaults));
    }

    @Test
    void layTenKhachHangKhiTonTai() {
        CustomerGateway gateway = createGateway();
        when(gateway.findById("C-1"))
                .thenReturn(Optional.of(new Customer("C-1", "Lan")));
        GreetingService service = new GreetingService(gateway);

        assertEquals("Xin chào, Lan", service.greet("C-1"));
        verify(gateway).findById("C-1");
    }

    @Test
    void khongTimThayKhachHang() {
        CustomerGateway gateway = createGateway();
        GreetingService service = new GreetingService(gateway);

        // Chưa stub findById: RETURNS_DEFAULTS cho Optional.empty().
        assertEquals("Không tìm thấy khách hàng", service.greet("C-404"));
    }

    @Test
    void stubCuTheGhiDeDefaultAnswer() {
        CustomerGateway gateway = createGateway();
        when(gateway.requestLimit()).thenReturn(0);
        GreetingService service = new GreetingService(gateway);

        assertThrows(IllegalStateException.class,
                () -> service.greet("C-1"));
    }
}
```

Trong ví dụ:

1. `createGateway()` áp dụng quy tắc **chỉ cho mock được tạo tại đó**; những mock khác không bị ảnh hưởng.
2. Khi `requestLimit()` chưa được stub, custom answer trả `3`.
3. Khi `findById(...)` chưa được stub, việc chuyển sang `Answers.RETURNS_DEFAULTS` giúp phương thức trả `Optional.empty()` thay vì `null`.
4. `when(gateway.findById("C-1"))` vẫn có quyền ưu tiên; kết quả trong test đầu là khách hàng đã stub.
5. `when(gateway.requestLimit()).thenReturn(0)` cũng ghi đè quy tắc dự phòng cho method đó.

**Lưu ý về chất lượng test:** bài `khongTimThayKhachHang` ở đây cố ý dựa vào default answer để **minh họa cơ chế**. Trong unit test nghiệp vụ, thông thường nên viết `when(gateway.findById("C-404")).thenReturn(Optional.empty())` để diễn đạt rõ tình huống. Nếu chỉ dùng giá trị mặc định, việc gọi nhầm method hoặc truyền nhầm mã có thể bị che giấu.

## 6. Sử dụng InvocationOnMock đúng cách

`InvocationOnMock` cho phép xem thông tin của lời gọi đang được xử lý:

| API | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| `invocation.getMethod()` | `java.lang.reflect.Method` được gọi | Xem tên, parameter types và kiểu trả về |
| `invocation.getArguments()` | Mảng các đối số thực tế | Đọc `customerId` hoặc ghi thông tin lỗi |
| `invocation.getArgument(0)` | Lấy đối số theo vị trí, có hỗ trợ generic | Dùng khi biết chữ ký method |
| `invocation.getMock()` | Chính instance mock nhận lời gọi | Phân biệt khi một Answer được gắn cho nhiều mock |
| `invocation.callRealMethod()` | Gọi method thật nếu có thể | Chỉ dành cho partial mock có chủ đích |

Chẳng hạn, một default answer tính kết quả dựa trên đối số:

```java
interface QuotaGateway {
    int quotaFor(String tier);
    boolean enabled();
}

Answer<Object> quotaDefaults = invocation -> {
    if (invocation.getMethod().getName().equals("quotaFor")) {
        String tier = invocation.getArgument(0);
        return "PREMIUM".equals(tier) ? 20 : 5;
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};

QuotaGateway quotas = mock(QuotaGateway.class,
        withSettings().defaultAnswer(quotaDefaults));
```

Điều này mô phỏng quy tắc chung: `quotaFor("PREMIUM")` trả `20`, còn các tier khác trả `5` khi chưa stub. Tuy nhiên, nếu kiểm tra *logic tính quota* là mục tiêu test thì **không được đưa chính logic ấy vào Answer** rồi chỉ xác nhận mock trả đúng kết quả. Khi đó ta mới chỉ kiểm tra đoạn mã trong fixture, chưa kiểm tra implementation thật.

Việc so sánh tên method trong ví dụ giúp dễ hiểu cú pháp. Trong code test có nhiều overload, nên kiểm tra thêm **parameter types**, số lượng tham số hoặc chính đối tượng `Method` để tránh vô tình áp dụng quy tắc cho method khác trùng tên. Tránh sử dụng chuỗi tên method như một hợp đồng nghiệp vụ dài hạn.

## 7. Chọn defaultAnswer, thenAnswer hay doAnswer?

Ba API cùng liên quan đến `Answer` nhưng có **phạm vi khác nhau**:

| API | Phạm vi tác động | Ý nghĩa |
| --- | --- | --- |
| `withSettings().defaultAnswer(answer)` | **Các method chưa stub của một mock** | Chính sách dự phòng |
| `when(mock.method(args)).thenAnswer(answer)` | **Một method và bộ đối số được stub** | Phản hồi cho kịch bản cụ thể |
| `doAnswer(answer).when(mock).method(args)` | **Một stubbing cụ thể**, phù hợp cả method `void` | Cấu hình phản hồi mà không cần gọi method tại `when(...)` |

Ví dụ `thenAnswer(...)` chỉ cho một method:

```java
interface OrderLookup {
    String referenceFor(String orderId);
    int retryCount();
}

OrderLookup lookup = mock(OrderLookup.class);

when(lookup.referenceFor(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0);
            return "REF-" + id;
        });
```

Đoạn trên cần `import static org.mockito.ArgumentMatchers.anyString;`. `referenceFor("O-7")` trả `REF-O-7`, nhưng `retryCount()` vẫn theo default answer của mock. Không cần đổi chính sách mặc định cho mọi method chỉ để xây phản hồi theo đối số cho một API.

Với method `void`, `doAnswer(...)` giúp ghi nhận một tác dụng phụ vào dữ liệu kiểm thử:

```java
interface AuditSink {
    void record(String event);
}

AuditSink audit = mock(AuditSink.class);
java.util.List<String> events = new java.util.ArrayList<>();

doAnswer(invocation -> {
    events.add(invocation.getArgument(0));
    return null; // Method void.
}).when(audit).record(anyString());
```

Đoạn trên cần import `doAnswer` và `anyString`. Nếu mục tiêu chỉ là xác minh sự kiện đã được gửi, `verify(audit).record("ORDER_CREATED")` thường ngắn và ít phụ thuộc implementation hơn việc thu thập lại vào một danh sách. Dùng `doAnswer` khi thật sự cần mô phỏng phản hồi theo lời gọi hoặc tác dụng phụ để vận hành logic đang kiểm thử.

## 8. Fail-fast: báo lỗi khi một method chưa được stub

Một custom default answer có thể làm test **thất bại ngay** nếu code gọi method trên mock mà test chưa xác định phản hồi. Cách này hữu ích ở các ranh giới quan trọng, chẳng hạn cổng thanh toán hoặc hệ thống thực hiện lệnh có tác dụng phụ lớn.

Ví dụ:

```java
record PaymentReceipt(String transactionId) {}

interface PaymentPort {
    PaymentReceipt charge(String orderId, long amountVnd);
}

final class PaymentService {
    private final PaymentPort payments;

    PaymentService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(String orderId, long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
        return payments.charge(orderId, amountVnd);
    }
}
```

Test:

```java
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.mockito.stubbing.Answer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

class PaymentServiceFailFastTest {
    private PaymentPort createStrictPort() {
        Answer<Object> failOnUnexpectedCall = invocation -> {
            throw new AssertionError(
                    "Chưa stub: " + invocation.getMethod().getName()
                    + Arrays.toString(invocation.getArguments())
            );
        };
        return mock(PaymentPort.class,
                withSettings().defaultAnswer(failOnUnexpectedCall));
    }

    @Test
    void thanhToanTheoPhanHoiDaKhaiBao() {
        PaymentPort payments = createStrictPort();
        doReturn(new PaymentReceipt("TX-9"))
                .when(payments).charge("O-9", 250_000L);
        PaymentService service = new PaymentService(payments);

        assertEquals(new PaymentReceipt("TX-9"),
                service.pay("O-9", 250_000L));
    }

    @Test
    void loiNgayKhiGoiPhanHoiChuaDuocKhaiBao() {
        PaymentPort payments = createStrictPort();
        PaymentService service = new PaymentService(payments);

        assertThrows(AssertionError.class,
                () -> service.pay("O-10", 250_000L));
    }
}
```

**Vì sao test đầu dùng `doReturn(...).when(...)`?** Với cú pháp `when(payments.charge(...)).thenReturn(...)`, Java phải **gọi `payments.charge(...)` trước** để Mockito ghi nhận việc stub. Khi đó custom default answer có thể ném `AssertionError` ngay ở giai đoạn Arrange, trước khi `thenReturn(...)` được thiết lập. Cú pháp `doReturn(...).when(...)` tránh việc thực thi default answer lúc cấu hình stubbing. Quy tắc này đặc biệt quan trọng với default answer có tác dụng phụ hoặc cố ý ném ngoại lệ.

`AssertionError` chỉ phù hợp trong fixture kiểm thử; không dùng chính sách này để thay thế xử lý lỗi nghiệp vụ trong production. Test thứ hai cố ý chứng minh chế độ fail-fast hoạt động. Trong bài test nghiệp vụ thông thường, ta không cần viết riêng test cho thư viện Mockito nếu chính sách đó đã được kiểm chứng và tái sử dụng.

### Giới hạn của fail-fast

- Một vài lời gọi gắn với hành vi nội bộ của mock như `equals`, `hashCode` hoặc `toString` có xử lý riêng; không nên thiết kế fail-fast bằng cách giả định custom answer sẽ nhìn thấy mọi lời gọi như vậy.
- Với method `void` chưa stub, Answer có thể được gọi; nếu muốn cho phép no-op, hãy nhận diện rõ method đó và trả `null`.
- Trong test dùng nhiều dependency, báo lỗi khi bất kỳ method chưa stub nào cũng có thể khiến setup dài và brittle. Chỉ áp dụng khi lợi ích phát hiện thiếu kịch bản đủ lớn.
- Nếu method quan trọng có nhiều biến thể đối số, stubbing không khớp sẽ đi tới default answer. Điều này có thể phát hiện lỗi; cũng có thể cần xem lại matcher thay vì vội mở rộng stubbing bằng `any()`.

## 9. Mô hình lai: tùy chỉnh ít, ủy quyền phần còn lại

Đối với phần lớn test, cách ít rủi ro là **chỉ tùy chỉnh những method thật sự cần** rồi chuyển các lời gọi khác về hành vi chuẩn:

```java
Answer<Object> configuredDefaults = invocation -> {
    if (invocation.getMethod().getName().equals("requestLimit")
            && invocation.getMethod().getParameterCount() == 0) {
        return 3;
    }
    return Answers.RETURNS_DEFAULTS.answer(invocation);
};
```

Nếu thay vào đó luôn trả `null`, một method kiểu `boolean` hoặc `int` có thể gặp lỗi kiểu, còn một method trả `Optional` có thể gây `NullPointerException` khi SUT sử dụng `map(...)`. Default answer **không tự ép kiểu tùy ý** cho kết quả bạn trả.

Khi cần ứng xử riêng cho nhiều method, có thể tổ chức quy tắc thành các hàm nhỏ dựa trên `Method` và các đối số. Tránh viết một Answer hàng trăm dòng mô phỏng toàn bộ dependency thực: việc đó thường là tín hiệu nên tạo **fake có trạng thái** hoặc **implementation in-memory** với hợp đồng rõ hơn.

Một số quy tắc an toàn:

1. Bảo đảm kết quả có kiểu tương thích với khai báo method, đặc biệt với primitive và generic container.
2. Giữ Answer **có tính quyết định**, không gọi mạng, thời gian thật hoặc trạng thái toàn cục nếu không cần.
3. Không dùng Answer để tái hiện chính thuật toán của SUT đang cần kiểm tra.
4. Stub các giá trị quyết định nhánh nghiệp vụ một cách tường minh, ngay cả khi chúng trùng default.
5. Dùng verify có chủ đích khi một tương tác là một phần hợp đồng; đừng verify mọi getter để bù việc dùng default answer rộng.

## 10. Tùy chỉnh cho một mock không ảnh hưởng mock khác

Xét hai mock cùng kiểu:

```java
CustomerGateway first = mock(
        CustomerGateway.class,
        withSettings().defaultAnswer(invocation -> {
            if (invocation.getMethod().getName().equals("requestLimit")) {
                return 3;
            }
            return Answers.RETURNS_DEFAULTS.answer(invocation);
        })
);

CustomerGateway second = mock(CustomerGateway.class);
```

`first.requestLimit()` trả `3` khi chưa stub; `second.requestLimit()` theo cấu hình mặc định tiêu chuẩn, thường trả `0`. Hai mock có thể tiếp tục được stub và verify riêng. Đây là ưu điểm của `withSettings().defaultAnswer(...)` so với một sự thay đổi chính sách trả lời trên toàn môi trường test.

**Không tự ý đặt custom Answer toàn cục** chỉ để một nhóm test ngắn hơn: việc thay đổi mặc định có thể ảnh hưởng những bài test khác khó nhận ra. Nếu nhiều test thật sự cần quy tắc ấy, dùng một helper/factory tạo mock rõ tên, và để người đọc biết mock đó có hành vi đặc biệt.

## 11. Strict stubbing, custom Answer và “test xanh giả”

MockitoExtension với JUnit 5 thường bật cơ chế strict stubbing nhằm phát hiện các stub thừa hoặc một số trường hợp đối số stub không khớp. **Strict stubbing không có nghĩa mọi lời gọi chưa stub đều bị cấm.** Nếu không có stubbing khớp, mock vẫn có thể dùng default answer của nó.

Giả sử service gọi nhầm `findById("C-2")` trong khi test cần `findById("C-1")`. Nếu default answer trả `Optional.empty()`, bài test về “không tìm thấy” có thể xanh dù service truyền sai mã. Nếu custom answer trả một customer giả cho **mọi** mã, rủi ro này còn lớn hơn.

Để test có ý nghĩa:

- Stub rõ `findById("C-1")` trong kịch bản tìm thấy và assert dữ liệu đầu ra.
- Thêm nhánh không tìm thấy bằng `Optional.empty()` tường minh.
- Nếu mã khách hàng gửi tới dependency là hợp đồng quan trọng, dùng `verify(gateway).findById("C-1")`.
- Không mặc định đổi mọi đối số sang `anyString()` chỉ để khớp stubbing.

Một custom default answer rất rộng có thể làm hầu hết test “chạy được” nhưng giảm khả năng phát hiện sai logic. Hãy phân biệt **tính tiện lợi khi tạo mock** với **mức bảo đảm của assertion**.

## 12. Khi nào nên dùng cách khác đơn giản hơn?

| Nhu cầu | Lựa chọn thường hợp lý |
| --- | --- |
| Một method trả một giá trị cố định trong một test | `when(...).thenReturn(...)` |
| Một method trả kết quả phụ thuộc đối số | `thenAnswer(...)` trên method đó |
| Method `void` cần thực hiện hành vi mô phỏng hoặc bắt đối số | `doAnswer(...)` hoặc `ArgumentCaptor` nếu chỉ cần quan sát |
| Nhiều lời gọi chưa stub phải theo cùng quy tắc dự phòng | `withSettings().defaultAnswer(customAnswer)` |
| Muốn biết ngay khi gọi method ngoài kịch bản | Custom fail-fast Answer, kết hợp `doReturn`/`doThrow` để stub |
| Cần lưu và đọc dữ liệu có trạng thái qua nhiều lần gọi | Fake/in-memory implementation, thay vì Answer mô phỏng một kho dữ liệu |
| Cần chứng minh SQL, HTTP hoặc broker thực hoạt động | Integration/contract test trên adapter thật |
| Dependency lộ chuỗi getter sâu | Refactor interface/constructor injection; không dựa vào deep stubs lâu dài |

Khi dùng `Answers.CALLS_REAL_METHODS` hoặc `RETURNS_DEEP_STUBS`, vẫn cần xem xét giới hạn và tác dụng phụ. `CALLS_REAL_METHODS` có thể gọi code thật trên mock; `RETURNS_DEEP_STUBS` có thể khiến test phụ thuộc sâu vào cấu trúc object. Không nên dùng chúng như một phương án thay thế chung cho thiết kế dễ kiểm thử.

## 13. Các lỗi thường gặp khi tự viết Answer

| Triệu chứng | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| `when(...).thenReturn(...)` ném lỗi ngay khi Arrange | Default Answer fail-fast đã chạy trước khi stubbing hoàn tất | Dùng `doReturn(...).when(...)` hoặc điều chỉnh chính sách |
| `NullPointerException` khi SUT gọi `Optional.map(...)` | Custom Answer trả `null` cho method `Optional` | Trả `Optional.empty()` hay ủy quyền `RETURNS_DEFAULTS` |
| Sai kiểu trả về của mock | Answer trả `String` cho method `int`, hoặc trả object không tương thích | Kiểm tra `getMethod().getReturnType()` và trả đúng kiểu |
| Test ngẫu nhiên đỏ trên CI | Answer đọc thời gian, random hoặc external state | Dùng giá trị cố định, inject nguồn dữ liệu kiểm soát được |
| Test xanh khi code gọi sai method | Answer quá rộng hoặc matcher luôn chấp nhận | Stub kịch bản rõ ràng, assert nhánh có dữ liệu, verify khi có nghĩa |
| Test khó đọc, Answer hàng trăm dòng | Mock đang giả lập một hệ thống có trạng thái phức tạp | Tạo fake hoặc adapter test nhỏ với API rõ |
| Mock khác cũng bị thay hành vi ngoài ý muốn | Shared fixture hoặc cấu hình mặc định được dùng quá rộng | Tạo mock bằng factory có tên rõ và chọn chính sách theo từng test |

Ngoài ra, phương thức `invocation.callRealMethod()` chỉ nên gọi khi thật sự có implementation phù hợp và test muốn chạy mã đó. Đừng gọi nó tùy tiện cho interface không có implementation hoặc cho dependency thực hiện I/O; việc gọi code thật có thể gây tác dụng phụ ngoài phạm vi unit test.

## 14. Bài tập tự thực hành

Bạn có interface:

```java
interface DiscountConfig {
    int defaultPercent();
    java.util.Optional<Integer> percentFor(String customerId);
    boolean campaignActive();
}
```

Hãy tạo một mock với default answer như sau:

1. `defaultPercent()` trả `5` nếu chưa stub.
2. `percentFor(...)` và `campaignActive()` tiếp tục dùng `Answers.RETURNS_DEFAULTS`.
3. Trong một bài test, stub `percentFor("C-1")` trả `Optional.of(10)` và kiểm tra một service áp dụng mức giảm 10%.
4. Trong bài test khác, stub `campaignActive()` trả `true` và kiểm tra nhánh chiến dịch.
5. Thử dùng default answer fail-fast; quan sát vì sao `when(mock.defaultPercent()).thenReturn(7)` có thể thất bại ngay lúc Arrange, rồi đổi sang `doReturn(7).when(mock).defaultPercent()`.

Tự trả lời ba câu hỏi: (a) mock không stub có thực sự phản ánh cấu hình production không? (b) khi sửa công thức giảm giá, test còn chạy logic thật của service không? (c) một fake cấu hình đơn giản có dễ hiểu hơn custom Answer dài không?

## 15. Những điều cần ghi nhớ

`defaultAnswer` cho phép định nghĩa **quy tắc dự phòng cho những lời gọi chưa stub trên một mock**. Có thể chọn chiến lược có sẵn từ `Answers` hoặc tự viết `Answer<Object>` và gắn qua `withSettings().defaultAnswer(...)`. Các stubbing phù hợp vẫn được ưu tiên; `thenAnswer` và `doAnswer` chỉ áp dụng cho các lời gọi được stub cụ thể.

Tùy chỉnh default answer có giá trị khi giúp fixture rõ ràng, có tính quyết định hoặc phát hiện lời gọi ngoài kịch bản. Nhưng khi default answer bắt đầu thay thế hầu hết dữ liệu test, hãy xem lại phạm vi mock và thiết kế dependency. Một unit test bền vững cần **chạy đối tượng nghiệp vụ thật, thiết lập các nhánh có chủ đích và kiểm tra đúng kết quả hoặc tương tác quan trọng**, thay vì để cơ chế trả lời dự phòng vô tình quyết định kết quả kiểm thử.
