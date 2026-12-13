# Đọc ngữ cảnh constructor và cấu hình từng mock được tạo

> **Chương:** Static và khởi tạo. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học này hướng dẫn dùng `Mockito.mockConstruction(...)`, `MockedConstruction.Context` và callback khởi tạo để **đọc đối số của lời gọi constructor, nhận biết constructor overload, phân biệt lượt tạo, rồi stub riêng từng instance được tạo bằng `new`**. Trọng tâm là kiểm thử unit Java bằng test double có kiểm soát, không thay thế bừa bãi logic của hệ thống đang kiểm thử (SUT).

## 1. Bài toán: SUT tự gọi new ở giữa nghiệp vụ

Một service cũ có thể tự khởi tạo đối tượng của thư viện:

```java
public String issueInvoice(String id, long cents) {
    LegacyInvoiceClient client = new LegacyInvoiceClient("VN", 2_000);
    return client.issue(id, cents);
}
```

Nếu `LegacyInvoiceClient.issue` thực sự gửi HTTP, unit test có nguy cơ truy cập hệ thống ngoài. Một Mockito mock thông thường như `mock(LegacyInvoiceClient.class)` **không tự động thay** đối tượng mà SUT tạo bằng `new`: test có một mock, nhưng SUT vẫn gọi constructor và sử dụng một instance khác.

Có ba hướng giải quyết:

1. **Ưu tiên thiết kế dài hạn:** inject `InvoiceClient` hoặc một `InvoiceClientFactory` vào service, để test cung cấp mock/stub/fake thông thường.
2. **Nếu code legacy khó sửa ngay:** dùng `Mockito.mockConstruction(LegacyInvoiceClient.class)` để chặn các lần tạo object thuộc lớp đó trong một phạm vi hẹp, trên thread tương ứng.
3. **Nếu mục tiêu là test chính logic constructor hoặc implementation của `LegacyInvoiceClient`:** tạo instance thật và kiểm tra trực tiếp, không dùng construction mocking để bỏ qua code cần test.

Chương này tập trung vào lựa chọn thứ hai, nhưng phải luôn biết vì sao nó là **công cụ hỗ trợ legacy/seam tạm thời**, không phải giải pháp kiến trúc mặc định.

### Khác biệt giữa mock object sẵn có và mock construction

```text
Test thông thường:
    LegacyInvoiceClient fake = mock(LegacyInvoiceClient.class)
    SUT vẫn chạy: new LegacyInvoiceClient(...)  -> instance khác

Test có mockConstruction:
    try (MockedConstruction<LegacyInvoiceClient> scope = ...) {
        SUT chạy: new LegacyInvoiceClient(...)
                        |
                        v
                   Mockito trả mock
                        |
                        v
                callback (mock, context)
                        |
                   stub cho instance vừa tạo
    }
    scope.close() -> kết thúc phạm vi can thiệp
```

Điểm phân biệt: **`mockConstruction` không biến SUT thành mock**. Code của SUT vẫn chạy thật; chỉ những instance của **loại được chỉ định** được tạo trong phạm vi can thiệp mới được Mockito thay thế.

## 2. Các thành phần chính của API

Ví dụ dạng đầy đủ thường dùng:

```java
import org.mockito.MockedConstruction;

import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(
                LegacyInvoiceClient.class,
                (mock, context) -> {
                    // Cấu hình riêng cho mock của lần new hiện tại.
                    when(mock.region()).thenReturn(
                            (String) context.arguments().get(0)
                    );
                })) {

    // Chỉ những lần new diễn ra trong scope và đúng thread
    // mới bị can thiệp theo cơ chế construction mocking.
    LegacyInvoiceClient client = new LegacyInvoiceClient("VN");
}
```

`MockedConstruction` thực hiện `AutoCloseable` nên `try-with-resources` được khuyến nghị. Callback nhận:

- `mock`: đối tượng Mockito mock **vừa được tạo** thay cho construction cụ thể; dùng nó để `when(...).thenReturn(...)`, `doReturn`, `doAnswer`, hoặc thiết lập quy tắc khác.
- `context`: một `MockedConstruction.Context` có thông tin về **lần gọi constructor đang được intercept**.

Ba phương thức `Context` cần nắm:

| API | Dữ liệu trả về | Cách dùng đúng |
| --- | --- | --- |
| `context.arguments()` | `List<?>` chứa các đối số truyền trực tiếp cho constructor của lần tạo hiện tại, theo thứ tự | Đọc region, timeout, ID... rồi cấu hình đúng phản hồi cho instance đó. |
| `context.constructor()` | `java.lang.reflect.Constructor<?>` mô tả constructor được gọi | Phân biệt overload qua `getParameterCount()` hoặc `getParameterTypes()`, không phải chỉ qua số lượng đối số khi kiểu khác nhau. |
| `context.getCount()` | Số thứ tự lượt construction trong scope, bắt đầu từ 1 | Đánh dấu lượt tạo để chẩn đoán, hoặc cấu hình kết quả theo lượt khi đó là contract thực sự. |

`Context` **không phải instance thật đã chạy constructor**. Không dùng `context.arguments()` như chứng cứ rằng tác dụng phụ/validation trong thân constructor đã được thực thi: khi construction bị mock, các bước khởi tạo bình thường của object bị thay thế, và hành vi method không stub thường là default answer của Mockito.

## 3. Dựng ví dụ chạy được: InvoiceService và client tự khởi tạo

Ta cần một bài toán có **hai lượt new với hai bộ đối số khác nhau**, để thấy rõ việc callback nhận `Context` riêng cho từng lần.

Đặt `src/main/java/training/mockconstruction/InvoiceService.java`, dùng Java 17 trở lên:

```java
package training.mockconstruction;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record InvoiceRequest(String id, long cents) {
    InvoiceRequest {
        if (id == null || id.isBlank() || cents <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }
    }
}

class LegacyInvoiceClient {
    private final String region;
    private final int timeoutMillis;

    LegacyInvoiceClient(String region) {
        this(region, 1_000);
    }

    LegacyInvoiceClient(String region, int timeoutMillis) {
        this.region = Objects.requireNonNull(region, "region");
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        this.timeoutMillis = timeoutMillis;
    }

    String region() {
        return region;
    }

    int timeoutMillis() {
        return timeoutMillis;
    }

    String issue(String invoiceId, long cents) {
        // Mô phỏng một client I/O chưa kết nối: không gọi network thật.
        throw new UnsupportedOperationException("External invoice API");
    }
}

public final class InvoiceService {
    public List<String> issueAll(List<InvoiceRequest> requests) {
        Objects.requireNonNull(requests, "requests");

        List<String> responses = new ArrayList<>();
        for (InvoiceRequest request : requests) {
            Objects.requireNonNull(request, "request");

            String region = request.id().startsWith("EU-") ? "EU" : "VN";
            LegacyInvoiceClient client =
                    new LegacyInvoiceClient(region, 2_000);

            responses.add(client.issue(request.id(), request.cents()));
        }
        return List.copyOf(responses);
    }
}
```

**Ranh giới đang được kiểm thử:**

- SUT thật là `InvoiceService`. Nó xác định region, quyết định timeout, tạo client, truyền ID và số xu tới `issue`, thu kết quả theo thứ tự.
- `LegacyInvoiceClient` đóng vai trò collaborator được tạo bằng `new`. Với một client ngoài đời, `issue` có thể gọi HTTP. Trong ví dụ học tập, method ném `UnsupportedOperationException` để thể hiện rõ rằng **test không được chạy phương thức thật**.
- `InvoiceRequest` là record dữ liệu: tạo thật, không cần mock.

Không có code thật nào tính invoice response tại `InvoiceService`; trong unit test, phản hồi của client là dữ liệu giả có chủ đích. Test vẫn phải xác nhận những việc mà service chịu trách nhiệm: đúng region, đúng số tiền và đúng thứ tự kết quả.

### Vì sao ví dụ dùng overload?

`LegacyInvoiceClient` có hai constructor:

```java
new LegacyInvoiceClient("VN");
new LegacyInvoiceClient("EU", 2_000);
```

Lời gọi thứ nhất có một tham số `String`; lời gọi thứ hai có `String` và `int`. `context.constructor()` cho phép xác định chính xác constructor được gọi khi mock construction đang hoạt động.

## 4. Cấu hình từng mock dựa trên context.arguments()

Viết test tại `src/test/java/training/mockconstruction/InvoiceServiceTest.java`:

```java
package training.mockconstruction;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {

    @Test
    void moiConstructorTaoMockDuocStubTheoRegionCuaChinhNo() {
        try (MockedConstruction<LegacyInvoiceClient> construction =
                mockConstruction(LegacyInvoiceClient.class,
                        (mock, context) -> {
                            // SUT đang dùng constructor (String, int).
                            assertEquals(2,
                                    context.constructor().getParameterCount());

                            String region =
                                    (String) context.arguments().get(0);
                            int timeoutMillis =
                                    (Integer) context.arguments().get(1);
                            assertEquals(2_000, timeoutMillis);

                            // Stubbing này chỉ áp dụng cho mock hiện tại.
                            when(mock.region()).thenReturn(region);
                            when(mock.timeoutMillis()).thenReturn(timeoutMillis);

                            when(mock.issue(anyString(), anyLong()))
                                    .thenAnswer(invocation -> {
                                        String invoiceId =
                                                invocation.getArgument(
                                                        0, String.class
                                                );
                                        long cents =
                                                invocation.getArgument(
                                                        1, Long.class
                                                );
                                        return "ACK:" + region + ":"
                                                + invoiceId + ":" + cents;
                                    });
                        })) {

            InvoiceService sut = new InvoiceService();

            List<String> actual = sut.issueAll(List.of(
                    new InvoiceRequest("VN-101", 12_000L),
                    new InvoiceRequest("EU-202", 50_000L)
            ));

            assertEquals(List.of(
                    "ACK:VN:VN-101:12000",
                    "ACK:EU:EU-202:50000"
            ), actual);

            // Các mock được ghi nhận theo thứ tự construction.
            List<LegacyInvoiceClient> created =
                    construction.constructed();
            assertEquals(2, created.size());

            assertEquals("VN", created.get(0).region());
            assertEquals("EU", created.get(1).region());
            assertEquals(2_000, created.get(0).timeoutMillis());
            assertEquals(2_000, created.get(1).timeoutMillis());

            // Verification cho lời gọi nghiệp vụ trên từng instance.
            verify(created.get(0)).issue("VN-101", 12_000L);
            verify(created.get(1)).issue("EU-202", 50_000L);
        }
    }
}
```

### Diễn giải từng bước

1. `mockConstruction(LegacyInvoiceClient.class, initializer)` thiết lập một scope can thiệp constructor của **một lớp**.
2. Với mỗi lời gọi `new LegacyInvoiceClient(region, 2_000)` phát sinh từ SUT, Mockito tạo **một mock mới** và gọi `(mock, context) -> ...` tương ứng với chính lần tạo đó.
3. `context.arguments().get(0)` cho biết region được truyền vào constructor **ở lần này**, không phải ở lần trước. Ở lượt đầu nhận `"VN"`, lượt hai nhận `"EU"`.
4. Callback stub `region()`, `timeoutMillis()` và `issue(...)` của **đúng mock vừa tạo**. Do đó mock số 1 và mock số 2 có phản hồi khác nhau mà không cần shared stubbing global.
5. `construction.constructed()` trả danh sách các mock đã được tạo trong scope, theo thứ tự tạo. Ta dùng danh sách này để verify đúng ID và số tiền của từng lời gọi `issue`.
6. Khi thoát khối `try`, `construction.close()` được gọi kể cả khi có exception. Phạm vi can thiệp được kết thúc.

Các assertion trong callback là kiểm tra thiết lập kỳ vọng của ví dụ. Nếu SUT đổi từ constructor hai tham số sang một tham số, test sẽ fail rõ chỗ signature/timeout không còn khớp. **Chỉ nên khóa signature này khi chính việc lựa chọn constructor và timeout là hành vi quan trọng**; nếu đó là chi tiết implementation, xem phương án inject factory ở mục 11.

### Vì sao đã stub issue(...) bằng matcher rộng vẫn verify đối số?

`when(mock.issue(anyString(), anyLong()))` giúp tạo phản hồi minh họa dễ quan sát. Nhưng `anyLong()` không bảo đảm SUT truyền đúng số xu. Vì vậy test vẫn thực hiện:

```java
verify(created.get(0)).issue("VN-101", 12_000L);
verify(created.get(1)).issue("EU-202", 50_000L);
```

Nếu đối số ID hoặc số tiền là contract, việc verify chính xác ở đây có giá trị. Ngược lại, không cần verify những getter hoặc method nội bộ không thuộc yêu cầu.

## 5. Đọc đủ ba thông tin: arguments, constructor, getCount

Với scope chỉ tạo một loại mock, bạn vẫn có thể có nhiều **constructor overload**. Thay vì đoán overload dựa vào dữ liệu, dùng `context.constructor()` để kiểm tra chữ ký.

Ví dụ test độc lập (đặt thêm method vào `InvoiceServiceTest`, bổ sung import `ArrayList`, `assertSame`, `assertEquals`):

```java
@Test
void docConstructorOverloadVaSoThuTuTungLanTao() {
    List<List<?>> argumentLists = new java.util.ArrayList<>();
    List<Integer> parameterCounts = new java.util.ArrayList<>();
    List<Integer> creationCounts = new java.util.ArrayList<>();

    try (MockedConstruction<LegacyInvoiceClient> construction =
            mockConstruction(LegacyInvoiceClient.class,
                    (mock, context) -> {
                        // Snapshot: không lưu tham chiếu List context dùng lại.
                        argumentLists.add(
                                List.copyOf(context.arguments())
                        );
                        parameterCounts.add(
                                context.constructor().getParameterCount()
                        );
                        creationCounts.add(context.getCount());

                        // Cả hai constructor đều nhận region ở vị trí 0.
                        String region =
                                (String) context.arguments().get(0);
                        when(mock.region()).thenReturn(region);
                    })) {

        LegacyInvoiceClient first = new LegacyInvoiceClient("VN");
        LegacyInvoiceClient second =
                new LegacyInvoiceClient("EU", 1_500);

        assertEquals(
                List.of(List.of("VN"), List.of("EU", 1_500)),
                argumentLists
        );
        assertEquals(List.of(1, 2), parameterCounts);
        assertEquals(List.of(1, 2), creationCounts);

        assertEquals("VN", first.region());
        assertEquals("EU", second.region());

        assertEquals(2, construction.constructed().size());
        org.junit.jupiter.api.Assertions.assertSame(
                first, construction.constructed().get(0)
        );
        org.junit.jupiter.api.Assertions.assertSame(
                second, construction.constructed().get(1)
        );
    }
}
```

Trong test này, `getCount()` tăng theo thứ tự các construction trong scope; lượt đầu có count 1. `constructor().getParameterCount()` phản ánh số tham số **của overload trực tiếp được gọi**. Các giá trị `"VN"`, `"EU"`, `1_500` trong `arguments()` là dữ liệu test đã truyền.

**Chú ý:** `context.constructor()` còn hỗ trợ `getParameterTypes()`, `getDeclaringClass()` và các API Reflection chuẩn của `java.lang.reflect.Constructor`. Nếu hai overload đều có cùng số lượng tham số nhưng khác kiểu, phải phân biệt bằng **chữ ký kiểu** chứ không chỉ `getParameterCount()`.

### Khi nào dùng getCount() để stub?

Nếu contract thật sự quy định kết quả theo số lượt tạo, có thể dùng:

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class,
                (mock, context) -> {
                    String response = "CREATED-" + context.getCount();
                    when(mock.issue(anyString(), anyLong()))
                            .thenReturn(response);
                })) {

    LegacyInvoiceClient first = new LegacyInvoiceClient("VN");
    LegacyInvoiceClient second = new LegacyInvoiceClient("EU");

    assertEquals("CREATED-1", first.issue("A", 100L));
    assertEquals("CREATED-2", second.issue("B", 200L));
}
```

Nhưng trong đa số bài toán, **đối số có ý nghĩa nghiệp vụ** (`region`, `tenantId`, `currency`) tốt hơn `getCount()`. Nếu service đổi thứ tự tạo client mà kết quả vẫn đúng, stubbing phụ thuộc `getCount() == 1` cho khách đầu tiên có thể làm test gãy vì một refactor hợp lệ.

## 6. constructor() giúp kiểm tra overload nào đã được gọi

Với những class có nhiều overload, `arguments()` và `constructor()` trả lời **hai câu hỏi khác nhau**:

- **`arguments()`:** “Giá trị nào được truyền vào lần `new` này?”
- **`constructor()`:** “Lời gọi đã chọn overload với những kiểu tham số nào?”

Ví dụ kiểm tra constructor nhận `String` và `int`:

```java
Class<?>[] parameterTypes =
        context.constructor().getParameterTypes();

assertEquals(2, parameterTypes.length);
assertEquals(String.class, parameterTypes[0]);
assertEquals(int.class, parameterTypes[1]);
```

Đoạn trên thuộc bên trong callback construction mock; `context` là biến nhận từ callback. Một `int` primitive có kiểu tham số `int.class` dù giá trị khi lấy từ `List<?>` được boxing thành `Integer`.

Nếu constructor có varargs, `context.constructor().isVarArgs()` có thể giúp phân biệt đặc điểm chữ ký. Không dựa trên `String.valueOf(context.arguments())` để parse dữ liệu; dùng kiểu thực cùng cast phù hợp.

**Bẫy phổ biến:** kiểm tra `arguments().size()` rồi suy ra constructor overload mà quên rằng có thể tồn tại nhiều overload **cùng số tham số**; ở những lớp như vậy, dùng `getParameterTypes()` hoặc so sánh `constructor()` với một signature đã biết.

### Đối số constructor có thể null

`context.arguments()` được gắn với lời gọi constructor, nên nếu code truyền `null` cho tham số tham chiếu, phần tử tương ứng có thể là `null`. Hãy đọc và kiểm tra trước khi cast/gọi method:

```java
Object rawRegion = context.arguments().get(0);
String region = (String) rawRegion;

if (region == null) {
    throw new IllegalArgumentException(
            "SUT should not construct client with null region"
    );
}
```

Ví dụ từ mục 5 dùng `List.copyOf(context.arguments())` vì toàn bộ đối số đều không null. **`List.copyOf` từ chối phần tử null**; nếu muốn ghi nhận danh sách đối số có null, dùng `new ArrayList<>(context.arguments())` (giả định import `java.util.ArrayList`), hoặc ghi nhận từng phần tử bằng cấu trúc phù hợp.

Khi construction bị mock, thân constructor thật có thể không chạy, nên một constructor vốn kiểm tra `region != null` **không bảo đảm** sẽ ném lỗi như khi tạo instance thật. Nếu invariant constructor là thứ cần kiểm tra, viết test riêng với object thật.

## 7. constructed(): truy cập và verify từng mock đã tạo

`MockedConstruction.constructed()` cung cấp danh sách các instance mock được tạo trong thời gian scope hoạt động. Nó hữu ích vì trong production code, SUT không trả tham chiếu client ra ngoài; test bình thường không có biến trực tiếp để `verify`.

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class,
                (mock, context) -> {
                    when(mock.issue(anyString(), anyLong()))
                            .thenReturn("OK");
                })) {

    InvoiceService sut = new InvoiceService();
    sut.issueAll(List.of(
            new InvoiceRequest("VN-1", 1_000L),
            new InvoiceRequest("EU-2", 2_000L)
    ));

    List<LegacyInvoiceClient> created =
            construction.constructed();

    assertEquals(2, created.size());
    verify(created.get(0)).issue("VN-1", 1_000L);
    verify(created.get(1)).issue("EU-2", 2_000L);
}
```

Đọc đúng ý nghĩa:

- `created.size()` là số instance được can thiệp **trong scope** (trên thread áp dụng).
- `created.get(0)`, `created.get(1)` tương ứng thứ tự construction.
- Các lệnh `verify` xác minh invocation trên **từng mock**, không phải trên SUT thật.
- Không dùng `verify(sut)` vì `InvoiceService` là object thật.

Nếu code chỉ yêu cầu “tạo được một kết quả đúng” mà không quy định **bao nhiêu client** hay **thứ tự tạo client**, đếm danh sách mock có thể khiến test quá chặt. Trong ví dụ này, số lần tạo được kiểm tra để luyện API và xác nhận việc service xử lý mỗi request bằng một client; còn trong sản phẩm thật, việc tái sử dụng client có thể là tối ưu hợp lệ.

### Không nhầm constructed() với đối số constructor

`constructed()` là các **mock đã được tạo**. `context.arguments()` là **dữ liệu constructor** của một lượt cụ thể. Đừng cố lấy thông số cấu hình bằng cách gọi `created.get(0).region()` nếu callback **chưa stub `region()`**: mock construction không bảo đảm đã chạy field assignment của constructor, nên getter có thể trả `null` thay vì giá trị đã truyền.

## 8. Cấu hình theo từng mock: ba chiến lược

Có ba phương án thường gặp để tạo phản hồi riêng cho các instance:

| Chiến lược | Dùng dữ liệu nào? | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Theo **đối số constructor** | `context.arguments()` | Gắn trực tiếp với region, tenant, endpoint, timeout | Phụ thuộc thứ tự/ý nghĩa tham số constructor, dễ gãy khi đổi thiết kế legacy. |
| Theo **overload** | `context.constructor()` | Có thể mô phỏng khác nhau theo constructor được chọn | Bám chữ ký cụ thể, không cần nếu test chỉ quan tâm output. |
| Theo **lượt tạo** | `context.getCount()` | Tiện chẩn đoán và kịch bản cố ý phụ thuộc lượt | Dễ bám thứ tự tạo object thay vì contract. |

### 8.1. Theo region trong constructor (phương án ưu tiên cho ví dụ)

```java
String region = (String) context.arguments().get(0);

when(mock.issue(anyString(), anyLong()))
        .thenAnswer(call -> {
            String id = call.getArgument(0, String.class);
            return region + ":" + id;
        });
```

Đây là đoạn nằm trong callback, sử dụng `context` của lượt tạo hiện tại. Đừng đặt biến `region` dùng chung ngoài callback rồi thay đổi qua từng lượt nếu test có thể gặp tạo object nhiều lần; biến local được capture riêng an toàn và dễ hiểu hơn.

### 8.2. Theo overload

```java
int parameters = context.constructor().getParameterCount();

if (parameters == 1) {
    when(mock.region()).thenReturn("DEFAULT");
} else if (parameters == 2) {
    when(mock.region()).thenReturn(
            (String) context.arguments().get(0)
    );
} else {
    throw new AssertionError("Unexpected constructor overload");
}
```

Cách này chỉ hợp lý khi các overload mang **ngữ nghĩa thực sự khác nhau** và test cần làm rõ khác biệt ấy. Nếu overload thay đổi nhưng hành vi nghiệp vụ vẫn đúng, test quá cụ thể sẽ khó bảo trì.

### 8.3. Theo thứ tự tạo

```java
int number = context.getCount();
when(mock.issue(anyString(), anyLong()))
        .thenReturn("RESPONSE-" + number);
```

Dùng cho bài tập hoặc flow có contract “lượt đầu tiên, lượt thứ hai”. Đừng dùng số lần tạo object làm đại diện thay cho ID/region khi những dữ liệu đó đã có sẵn.

## 9. Phạm vi, try-with-resources và thread: nơi dễ mắc lỗi

### 9.1. Đóng scope là điều bắt buộc

`MockedConstruction` là scoped mock; nếu để scope mở quá lâu, các lời gọi constructor không liên quan trên cùng thread có thể bị can thiệp, khiến test khác nhận mock bất ngờ.

**Đúng:**

```java
try (MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class)) {

    // Các new trong khối có thể bị can thiệp.
    InvoiceService sut = new InvoiceService();
    sut.issueAll(List.of(new InvoiceRequest("VN-1", 1_000L)));
}
// Scope tự đóng kể cả khi test ném exception.
```

Đoạn trên **không phải test nghiệp vụ kỳ vọng xanh** với `InvoiceService` ví dụ: chưa stub `issue(...)`, nên mock có thể trả `null`, và `List.copyOf(responses)` sẽ không chấp nhận phần tử null. Ví dụ chỉ nhằm minh họa **cấu trúc try-with-resources**; khi kiểm thử chức năng, dùng callback stubbing như mục 4.

**Không nên:**

```java
MockedConstruction<LegacyInvoiceClient> construction =
        mockConstruction(LegacyInvoiceClient.class);

// ... nhiều thao tác, không gọi close(), ảnh hưởng test khác.
```

Nếu thực sự phải quản lý scope không dùng try-with-resources, bảo đảm `close()` trong `finally`. Không khởi tạo construction mock trong `@BeforeAll` rồi quên đóng hoặc chia sẻ cho cả test suite.

### 9.2. Phạm vi gắn với thread

Scoped construction mocking của Mockito được áp dụng trên **thread tạo scope**. Nếu SUT dùng `CompletableFuture`, executor hoặc một thread khác để chạy `new LegacyInvoiceClient(...)`, không được mặc định rằng scope được chuyển sang thread đó.

Ví dụ ý tưởng:

```java
try (MockedConstruction<LegacyInvoiceClient> scope =
        mockConstruction(LegacyInvoiceClient.class)) {

    // Nếu issueAll chạy bên trong executor khác thread,
    // constructor interception ở scope thread hiện tại
    // không nhất thiết áp dụng cho thread đó.
}
```

Với luồng bất đồng bộ, kiểm tra thiết kế để có một `InvoiceClientFactory` được inject thường dễ điều khiển, không phụ thuộc thread-local instrumentation. Không dùng `Thread.sleep` để “đợi Mockito bắt kịp”; vấn đề ở đây là **phạm vi**, không chỉ là chậm.

### 9.3. Mock không thay đổi instance đã tồn tại

Object tạo **trước** khi mở `mockConstruction` không tự biến thành mock. Tương tự, đóng scope không làm các object **đã được mock tạo trong scope** lập tức trở thành object thật; nó chỉ kết thúc can thiệp đối với những lần `new` tiếp theo.

Vì vậy đừng dùng các mock đã constructed làm client production sau khi scope đóng. Chúng vẫn là test double, và hành vi chưa stub vẫn là giá trị mặc định của Mockito.

## 10. Construction mock khác static mock, mock thường và spy

| Kỹ thuật | Can thiệp vào đâu? | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| `mock(LegacyInvoiceClient.class)` | Tạo **một mock tường minh** cho biến test quản lý | `client = mock(...)` | Không thay được `new` bên trong SUT nếu SUT không nhận mock đó. |
| `mockConstruction(LegacyInvoiceClient.class)` | Chặn construction của một lớp trong scope | `new LegacyInvoiceClient(...)` trong SUT | Gắn với constructor, instrumentation và thread; dễ phụ thuộc implementation. |
| `mockStatic(Foo.class)` | Mock **lời gọi phương thức static** trong scope | `Foo.someStaticMethod()` | Không thay `new Foo(...)`; có phạm vi và hạn chế riêng. |
| `spy(new Client(...))` | Tạo một Mockito spy từ object đã có | `spy(client)` | Không thay các object SUT tự `new`; có thể gọi phương thức thật. |
| Factory inject được | SUT nhận `ClientFactory`, test cung cấp mock/fake | `factory.create(region, timeout)` | Cần sửa thiết kế; thường dễ test và ít phụ thuộc Mockito instrumentation hơn. |

`mockConstruction` và `mockStatic` là **hai khả năng khác nhau**, mặc dù cùng yêu cầu hỗ trợ phù hợp từ mock maker. Nếu SUT gọi `ClientFactory.global()` rồi `new Client(...)`, bạn cần chọn điểm cô lập thích hợp; không nên bật đồng thời nhiều kiểu can thiệp chỉ để test đi qua được.

Không mock code thuần như `MoneyMath.add(...)` hoặc constructor của value object chỉ vì có thể. Nếu thuật toán là thứ cần bảo vệ, phải để nó chạy thật.

## 11. Thiết kế lâu dài: đưa constructor ra sau factory được inject

Dùng construction mocking để xử lý legacy có giới hạn là hợp lý, nhưng thiết kế cho code mới thường tốt hơn khi đưa điểm tạo client vào một collaborator.

Ví dụ đơn giản:

```java
package training.mockconstruction;

interface InvoiceClient {
    String issue(String invoiceId, long cents);
}

interface InvoiceClientFactory {
    InvoiceClient create(String region, int timeoutMillis);
}

final class InvoiceServiceWithFactory {
    private final InvoiceClientFactory factory;

    InvoiceServiceWithFactory(InvoiceClientFactory factory) {
        this.factory = factory;
    }

    String issueOne(InvoiceRequest request) {
        String region = request.id().startsWith("EU-") ? "EU" : "VN";
        InvoiceClient client = factory.create(region, 2_000);
        return client.issue(request.id(), request.cents());
    }
}
```

Test không cần instrumentation cho constructor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

InvoiceClientFactory factory = mock(InvoiceClientFactory.class);
InvoiceClient client = mock(InvoiceClient.class);

when(factory.create("EU", 2_000)).thenReturn(client);
when(client.issue("EU-22", 8_000L)).thenReturn("ACK-EU-22");

InvoiceServiceWithFactory sut = new InvoiceServiceWithFactory(factory);
String actual = sut.issueOne(new InvoiceRequest("EU-22", 8_000L));

assertEquals("ACK-EU-22", actual);
verify(factory).create("EU", 2_000);
verify(client).issue("EU-22", 8_000L);
```

Đây là snippet đặt trong một test JUnit Jupiter, với các kiểu `InvoiceRequest` và `InvoiceServiceWithFactory` cùng package đã định nghĩa ở trên.

**Lợi ích:** test tập trung vào **hợp đồng tạo client** (`region` và `timeout`) rồi **hợp đồng phát hành invoice** (`ID`, `cents`). Không cần biết class concrete được `new` bên trong factory hoặc constructor overload của client thật.

Factory không phải “một lớp bắt buộc cho mọi constructor”. Nếu đối tượng nhẹ, thuần và được tạo trong code với ý nghĩa dữ liệu (như `new InvoiceRequest(...)`), cứ dùng constructor thật. Factory có ích ở những ranh giới phức tạp, có I/O, tài nguyên hoặc lựa chọn implementation cần điều khiển.

## 12. Các rủi ro kỹ thuật và hướng chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `construction.constructed()` rỗng | `new` xảy ra trước scope, ở thread khác, hoặc SUT không tạo đúng lớp đó | Kiểm tra vị trí mở scope, luồng và lớp thực tế được tạo. |
| Có mock nhưng getter `region()` trả `null` | Constructor thật không thiết lập state thông thường khi bị mock; getter chưa stub | Đọc `context.arguments()` và stub getter nếu cần cho test, không suy luận state có thật. |
| Callback ném `ClassCastException` | Đọc sai index hoặc kiểu argument; nhầm overload | Kiểm tra `constructor().getParameterTypes()` và cấu trúc `arguments()`. |
| `IndexOutOfBoundsException` tại `arguments().get(1)` | SUT chọn constructor chỉ có một tham số | Phân nhánh theo `constructor()` trước khi đọc. |
| Test phụ thuộc `getCount()` fail sau refactor | Thứ tự tạo object thay đổi nhưng hành vi vẫn đúng | Stub theo đối số nghiệp vụ hoặc chuyển sang factory inject được. |
| `MockitoException` khi không thể tạo construction mock | Mock maker/runtime không hỗ trợ interception, thiếu instrumentation | Kiểm tra phiên bản Mockito, JDK, Byte Buddy/mock maker và cấu hình agent. |
| Cảnh báo dynamic agent hoặc vấn đề JDK mới | Runtime siết dynamic attach; mock maker cần instrumentation | Dùng cấu hình Mockito agent phù hợp runtime và quy ước dự án; không che bằng cách tắt cảnh báo vô điều kiện. |
| Mock vẫn ảnh hưởng đoạn test ngoài dự kiến | Scope chưa đóng hoặc ôm quá nhiều code | Dùng `try-with-resources` quanh một hành vi rõ ràng. |
| Không can thiệp được `new` trong tác vụ async | Construction scope có tính thread-local | Inject factory/mock collaborator qua luồng, đồng bộ test đúng cách. |
| `PotentialStubbingProblem` hoặc stub không khớp | Callback stub sai instance, sai đối số hoặc có strictness phù hợp | Xem `context.arguments()`, lời gọi thực tế và matcher; không dùng `any()` vô cớ. |
| Mock được tạo nhưng `issue` trả `null` | Callback không stub phương thức cần thiết | Stub có chủ đích trong `MockInitializer`; assert output thực sự của SUT. |
| Test pass khi constructor thật vốn sẽ ném exception | Construction mocking bỏ qua logic và validation constructor thật | Test constructor thật riêng; không dùng mock construction để xác nhận invariants của class đó. |
| Test dễ gãy khi đổi `new` sang factory | Test phụ thuộc việc class cụ thể được tạo nội bộ | Giữ test output và interaction cần thiết; refactor sang seam bền hơn nếu phù hợp. |

### Lưu ý về Mockito, JDK và inline mock maker

Construction mocking cần **mock maker có hỗ trợ instrumentation cho constructor**. Trong dòng Mockito hiện đại, inline mock maker thường được dùng; với những bản cũ hoặc cấu hình `SUBCLASS`, `mockConstruction` có thể không hoạt động. Trên một số JDK mới, khả năng attach agent động bị cảnh báo hoặc hạn chế, và dự án có thể cần cấu hình Mockito làm Java agent lúc khởi động test.

Không nên kết luận một lỗi setup mockConstruction là lỗi nghiệp vụ của `InvoiceService`. Đây có thể là vấn đề phiên bản Mockito/Byte Buddy, module Java, JVM hoặc cấu hình test runner. Đối với môi trường thực, nên dùng phiên bản và cấu hình agent đã được dự án xác nhận, rồi chạy test trên JDK mục tiêu.

Vì bài đang ở bước soạn nội dung, các đoạn code chỉ thể hiện API và ý định; việc chạy test/build cụ thể thuộc quy trình kiểm tra riêng của dự án.

## 13. Thực hành: từ đọc context tới kiểm tra hành vi

### Bài A — Phân biệt hai overload

Dùng class `LegacyInvoiceClient` ở mục 3. Trong một scope `mockConstruction`, tạo:

```java
new LegacyInvoiceClient("VN");
new LegacyInvoiceClient("EU", 1_500);
```

Hãy ghi lại `context.constructor().getParameterTypes()` và `context.arguments()` mỗi lần. Dự đoán:

- Lượt đầu: một tham số `String.class`, đối số `["VN"]`.
- Lượt hai: hai tham số `String.class` và `int.class`, đối số `["EU", 1500]`.

Sau đó assert `construction.constructed().size() == 2`. Không gọi HTTP hay tìm cách kiểm tra constructor thật qua scope mock.

### Bài B — Stub theo region, không theo thứ tự

Viết callback trả `"OK-VN"` nếu đối số region bằng `"VN"` và `"OK-EU"` nếu bằng `"EU"`. Đổi thứ tự danh sách request trong `issueAll`. Test phải vẫn đúng nếu phản hồi gắn với region, không gắn với `getCount()`.

**Tiêu chí đạt:** không dùng biến global “lượt 1 luôn là VN” khi đó không phải contract.

### Bài C — Kiểm tra truyền đúng số tiền

Cấu hình mock `issue(anyString(), anyLong())` để trả một kết quả có thể kiểm tra. Gọi SUT với số tiền `12_000L` và `50_000L`. Lấy `constructed().get(0)` và `get(1)` rồi verify **đúng ID và số xu**. Thử sửa service truyền sai số tiền để xác nhận test phát hiện.

### Bài D — Lỗi null và List.copyOf

Viết callback ghi snapshot `context.arguments()` vào một danh sách mới. Nếu constructor có thể nhận `null`, hãy giải thích vì sao `List.copyOf(context.arguments())` không phải lựa chọn phù hợp và vì sao construction mocking không bảo đảm validation của constructor thật được chạy.

### Bài E — Scope và thread

Viết mô tả (không cần chạy tác vụ async) khi `new LegacyInvoiceClient(...)` xảy ra trước scope, trong scope đúng thread, và trong executor khác thread. Chỉ ra trường hợp nào nằm dưới construction interception. Giải thích vì sao factory inject được phù hợp hơn nếu luồng xử lý bất đồng bộ.

### Bài F — Refactor sang factory

Chuyển `InvoiceService` sang nhận `InvoiceClientFactory` qua constructor. Viết test dùng `@Mock InvoiceClientFactory`, `@Mock InvoiceClient` và tạo **SUT thật**. Stub factory theo region, rồi verify `client.issue` với đối số cụ thể. So sánh với `mockConstruction` về khả năng phát hiện lỗi nghiệp vụ và độ bền trước refactor.

### Câu hỏi tự đánh giá

1. `context.arguments()` trả dữ liệu từ đâu, có phải field thật đã được constructor gán không?
2. Vì sao `context.constructor()` hữu ích khi class có các overload cùng số tham số?
3. `context.getCount()` đánh dấu lượt tạo hay ID nghiệp vụ?
4. `constructed()` trả instance của SUT hay danh sách mock đã tạo?
5. Vì sao phải đóng scope trong `try-with-resources`?
6. Nếu một đối tượng được `new` ở thread khác, scope hiện tại có nhất thiết áp dụng không?
7. Tại sao mock constructor không kiểm tra được code validation trong constructor thật?
8. Khi nào nên thay construction mocking bằng interface/factory được inject?

## 14. Checklist sử dụng MockedConstruction có trách nhiệm

- [ ] Tôi xác định đúng **SUT thật** và class collaborator bị tạo bằng `new`.
- [ ] Tôi chỉ dùng construction mocking khi không thể inject dependency dễ dàng hoặc đang xử lý legacy.
- [ ] Tôi tạo scope **ngắn** và đóng bằng `try-with-resources`.
- [ ] Tôi hiểu callback chạy riêng cho từng construction và mock mới.
- [ ] Tôi dùng `context.arguments()` để lấy dữ liệu constructor, kiểm tra kiểu và `null` khi cần.
- [ ] Tôi dùng `context.constructor()` để nhận diện overload bằng chữ ký thật.
- [ ] Tôi dùng `context.getCount()` cho chẩn đoán/lượt tạo, không nhầm nó là ID nghiệp vụ.
- [ ] Tôi dùng `construction.constructed()` để inspect/verify các mock được tạo trong scope.
- [ ] Tôi nhớ rằng **constructor thật không được kiểm chứng** chỉ vì SUT tạo được mocked instance.
- [ ] Tôi stub method trên từng mock có chủ đích; không giả định getter phản ánh field constructor thật.
- [ ] Tôi không dựa vào interception ở thread khác khi không có đảm bảo tương ứng.
- [ ] Tôi không kiểm tra số lần tạo và chữ ký overload nếu chúng không thuộc contract.
- [ ] Tôi assert kết quả SUT và chỉ `verify` những đối số/tương tác nghiệp vụ quan trọng.
- [ ] Tôi cân nhắc factory/constructor injection để loại bỏ nhu cầu interception khi code có thể được cải tiến.
- [ ] Tôi phân biệt lỗi mock maker/JDK/agent với lỗi nghiệp vụ trong code.

**Kết luận:** `Mockito.mockConstruction` cho phép thay các instance được tạo bằng `new` trong phạm vi kiểm thử. `MockedConstruction.Context.arguments()` cho biết **đối số constructor**, `constructor()` cho biết **overload/chữ ký**, `getCount()` cho biết **lượt tạo**, còn callback nhận `mock` để **cấu hình phản hồi riêng cho từng instance**. `constructed()` giúp inspect/verify những mock đã tạo. Hãy dùng các khả năng này để cô lập một điểm tạo dependency khó thay đổi, nhưng vẫn giữ assertion trên hành vi SUT và tránh khóa test vào chi tiết construction khi không cần thiết.

