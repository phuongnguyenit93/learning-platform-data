# Tính giá trị trả về dựa trên đầu vào với Mockito `Answer`

## 1. Bài toán: cùng một phương thức nhưng đầu vào thay đổi

Trong unit test Java, cách stubbing quen thuộc nhất của Mockito là trả về một giá trị đã biết:

```java
when(shippingRatePort.feeVnd("HCM", 2)).thenReturn(18_000L);
```

Đây là lựa chọn tốt nếu test chỉ cần **một trường hợp cụ thể**. Nhưng nếu một bài kiểm thử chủ ý gọi cùng phương thức với nhiều giá trị và muốn phản hồi thay đổi tương ứng, ta có thể phải viết hàng loạt stub:

```java
when(shippingRatePort.feeVnd("HCM", 2)).thenReturn(18_000L);
when(shippingRatePort.feeVnd("HN", 3)).thenReturn(34_000L);
when(shippingRatePort.feeVnd("HCM", 4)).thenReturn(24_000L);
```

Khi quy tắc của dependency đơn giản, rõ ràng và **chính sự thay đổi của đầu vào là điều test cần mô phỏng**, Mockito hỗ trợ một lựa chọn khác:

```java
when(shippingRatePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String region = invocation.getArgument(0);
            int kilograms = invocation.getArgument(1);
            return calculateFeeForTest(region, kilograms);
        });
```

`thenAnswer(...)` nhận một hàm được gọi **mỗi khi invocation khớp stub**. Hàm đó đọc các tham số thực tế và quyết định giá trị trả về. Đó là chủ đề trực tiếp của bài **“Tính giá trị trả về dựa trên đầu vào”** trong chương **Answer tùy biến**.

Ta sẽ thực hành:

- Đọc đối số bằng `InvocationOnMock.getArgument(...)`.
- Trả một giá trị khác nhau cho các cặp tham số khác nhau.
- Viết unit test JUnit Jupiter kiểm tra logic SUT khi dependency có phản hồi động.
- So sánh `thenAnswer` với `thenReturn`, `doAnswer` và một test fake.
- Nhận diện các rủi ro: test tự tính lại logic của SUT, matcher quá rộng, giả định sai về null, trạng thái ẩn và thời gian ngẫu nhiên.

**Mục tiêu không phải tạo mock “thông minh” nhất.** Mục tiêu là thiết lập đủ dữ liệu gián tiếp để kiểm thử hành vi nghiệp vụ một cách dễ hiểu và ít bị ảnh hưởng khi refactor.

## 2. `Answer<T>` và `InvocationOnMock` hoạt động như thế nào?

Trong Mockito, `Answer<T>` là một giao diện hàm (functional interface). Khi dùng `thenAnswer(answer)`, Mockito gọi hàm xử lý của Answer tại thời điểm một phương thức mock được gọi khớp với cấu hình.

```java
import org.mockito.stubbing.Answer;

Answer<Long> dynamicFee = invocation -> {
    String region = invocation.getArgument(0);
    int kilograms = invocation.getArgument(1);
    return "HCM".equals(region) ? 12_000L + 3_000L * kilograms
                                : 25_000L + 3_000L * kilograms;
};

when(shippingRatePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(dynamicFee);
```

Trong đoạn minh họa này:

1. `anyString()` và `anyInt()` xác định **tập lời gọi khớp stub**, không phải là các giá trị thật để truyền vào hàm.
2. `invocation.getArgument(0)` đọc **tham số thứ nhất thực tế** của lời gọi: `region`.
3. `invocation.getArgument(1)` đọc **tham số thứ hai thực tế**: `kilograms`.
4. Biểu thức `return ...` tạo một giá trị `Long` thích hợp với kiểu trả về `long` của phương thức.
5. Mỗi invocation khớp được xử lý lại, nên `feeVnd("HCM", 2)` và `feeVnd("HN", 3)` có thể nhận kết quả khác nhau từ **cùng một stub**.

Ví dụ đầu tiên minh họa API; với hệ thống thật, code nên xử lý rõ vùng không được hỗ trợ thay vì tự mặc định mọi vùng khác `HCM` thành `HN`. Chúng ta sẽ sửa điểm này ở test hoàn chỉnh.

### 2.1. Sơ đồ thời điểm tính toán

```mermaid
flowchart TD
    A["Arrange: thenAnswer(...) đăng ký hàm xử lý"] --> B["Act: SUT gọi ratePort.feeVnd(region, kg)"]
    B --> C{"Các đối số khớp matcher?"}
    C -->|Có| D["Mockito chạy Answer với InvocationOnMock"]
    D --> E["getArgument(0), getArgument(1)"]
    E --> F["Answer tính và trả phí cho SUT"]
    C -->|Không| G["Dùng stub khác hoặc default answer của mock"]
    F --> H["SUT áp dụng logic nghiệp vụ"]
    G --> H
    H --> I["JUnit assert kết quả/side effect"]
```

Hàm Answer **không chạy khi chỉ khai báo** `when(...).thenAnswer(...)` trên một mock thông thường. Nó chạy khi có lời gọi **sử dụng stub**. Điểm này khác với việc hiểu nhầm rằng `thenAnswer(...)` tính sẵn một giá trị lúc Arrange.

### 2.2. Những thông tin có thể đọc từ invocation

| API | Vai trò | Cách dùng phù hợp |
| --- | --- | --- |
| `getArgument(0)` | Lấy đối số theo vị trí, cast theo kiểu đích bằng suy luận generic | Lấy `region` dưới dạng `String` |
| `getArgument(1, Integer.class)` | Lấy đối số theo vị trí với class tường minh | Làm rõ kiểu wrapper của tham số `int` |
| `getArguments()` | Lấy mảng `Object[]` của các đối số thực tế | Hữu ích khi chẩn đoán hoặc khi cần xử lý số tham số động |
| `getMethod()` | Đọc metadata của phương thức được gọi | Khi một default answer dùng chung cho nhiều phương thức |
| `getMock()` | Lấy object mock đang nhận lời gọi | Ít cần trong các stub nghiệp vụ thông thường |

Với một interface có khai báo `long feeVnd(String region, int kilograms)`, index **0** là `String`, index **1** là `Integer` khi đi qua API `Object` do boxing. Đọc nhầm thứ tự hay cast sang loại không tương thích có thể khiến test thất bại vì lỗi của **test double**, không phải vì SUT.

## 3. Một tình huống nghiệp vụ Java tự chứa

Giả sử dịch vụ checkout có yêu cầu giả định sau:

- Tiền hàng phải lớn hơn 0, mã vùng không được rỗng, trọng lượng nguyên dương.
- Đơn có tiền hàng **từ 500.000 VND trở lên** được miễn vận chuyển và **không cần hỏi bảng giá**.
- Đơn dưới ngưỡng phải gọi `ShippingRatePort.feeVnd(region, kilograms)` và cộng phí vào tiền hàng.
- Nếu cổng phí trả số âm, SUT phải ném `IllegalStateException`.

Những mức phí trong bài chỉ là **quy tắc giả lập của dependency**:

| Vùng | Phí cơ sở | Phụ thu mỗi kg | Ví dụ |
| --- | ---: | ---: | --- |
| `HCM` | 12.000 VND | 3.000 VND | 2 kg → 18.000 VND |
| `HN` | 25.000 VND | 3.000 VND | 3 kg → 34.000 VND |

Lưu ý ranh giới: **công thức phí thuộc cổng báo giá giả lập**, còn quy tắc **khi nào miễn phí và cộng phí vào subtotal** thuộc SUT cần kiểm thử. Test không được sao chép cách SUT chọn ngưỡng miễn phí để tự tính expected, vì làm vậy có thể tái tạo cùng một lỗi ở cả hai nơi.

### 3.1. Interface của dependency

Đặt file `src/main/java/com/example/checkout/ShippingRatePort.java`:

```java
package com.example.checkout;

public interface ShippingRatePort {
    long feeVnd(String region, int kilograms);
}
```

Cổng này chỉ mô tả phụ thuộc bên ngoài. Trong sản phẩm thực tế, một adapter có thể gọi API vận chuyển hoặc cơ sở dữ liệu bảng giá. Unit test không cần khởi động những thành phần đó.

### 3.2. Lớp được kiểm thử (SUT)

Đặt file `src/main/java/com/example/checkout/CheckoutTotalService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingRatePort ratePort;

    public CheckoutTotalService(ShippingRatePort ratePort) {
        this.ratePort = Objects.requireNonNull(ratePort, "ratePort");
    }

    public long totalToPay(long subtotalVnd, String region, int kilograms) {
        if (subtotalVnd <= 0 || region == null || region.isBlank()
                || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        long feeVnd = ratePort.feeVnd(region, kilograms);
        if (feeVnd < 0) {
            throw new IllegalStateException("Shipping fee cannot be negative");
        }

        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

Các điểm thiết kế có ích cho test:

- SUT nhận `ShippingRatePort` qua constructor nên dễ thay dependency bằng mock, không cần PowerMock hoặc can thiệp static/global state.
- Đầu vào được kiểm tra **trước** khi gọi collaborator.
- Nhánh miễn phí không gọi `ratePort`, tránh thao tác hạ tầng không cần thiết.
- Dùng `long` cho số tiền VND nhằm tránh lỗi làm tròn số thực trong ví dụ; `Math.addExact` giúp không âm thầm tràn số nguyên.

## 4. Test JUnit Jupiter với một `thenAnswer` động

Đặt file `src/test/java/com/example/checkout/CheckoutTotalServiceTest.java`. Test class dùng `MockitoExtension` để khởi tạo trường `@Mock` trước từng test:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock ShippingRatePort ratePort;

    @Test
    void computesDifferentTotalsFromDifferentGatewayInputs() {
        // Arrange: cùng một Answer xử lý mọi cặp region/kg hợp lệ.
        when(ratePort.feeVnd(anyString(), anyInt()))
                .thenAnswer(invocation -> {
                    String region = invocation.getArgument(0);
                    int kilograms = invocation.getArgument(1);

                    long base = switch (region) {
                        case "HCM" -> 12_000L;
                        case "HN" -> 25_000L;
                        default -> throw new IllegalArgumentException(
                                "Unknown shipping region: " + region);
                    };
                    return Math.addExact(
                            base,
                            Math.multiplyExact(3_000L, kilograms));
                });

        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        // Act và Assert: các giá trị kỳ vọng được ghi rõ theo yêu cầu.
        assertEquals(218_000L, service.totalToPay(200_000L, "HCM", 2));
        assertEquals(334_000L, service.totalToPay(300_000L, "HN", 3));
        assertEquals(224_000L, service.totalToPay(200_000L, "HCM", 4));
    }

    @Test
    void freeShippingSkipsGatewayAndReturnsSubtotal() {
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertEquals(500_000L, service.totalToPay(500_000L, "HCM", 2));
        verifyNoInteractions(ratePort);
    }

    @Test
    void rejectsInvalidWeightBeforeUsingGateway() {
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalToPay(200_000L, "HCM", 0));
        verifyNoInteractions(ratePort);
    }

    @Test
    void rejectsNegativeFeeFromGateway() {
        // Một giá trị cố định là đủ, không cần Answer động.
        when(ratePort.feeVnd("HCM", 2)).thenReturn(-5L);
        CheckoutTotalService service = new CheckoutTotalService(ratePort);

        assertThrows(IllegalStateException.class,
                () -> service.totalToPay(200_000L, "HCM", 2));
    }
}
```

Trong test đầu, Answer lần lượt nhận:

| Invocation trên mock | `getArgument(0)` | `getArgument(1)` | Phí Answer trả | Tổng SUT phải trả |
| --- | --- | ---: | ---: | ---: |
| `feeVnd("HCM", 2)` | `"HCM"` | 2 | 18.000 | 218.000 |
| `feeVnd("HN", 3)` | `"HN"` | 3 | 34.000 | 334.000 |
| `feeVnd("HCM", 4)` | `"HCM"` | 4 | 24.000 | 224.000 |

Như vậy, **một cấu hình `thenAnswer`** cung cấp các giá trị khác nhau mà không phải khai báo ba lần `thenReturn`.

Ở test miễn phí vận chuyển, ta **không stub** phí vì theo yêu cầu SUT không gọi cổng. `verifyNoInteractions(ratePort)` là phù hợp vì việc **không truy cập** cổng ở nhánh này là hợp đồng của ví dụ. Nếu chỉ muốn kiểm tra tổng tiền mà không có yêu cầu tránh gọi cổng, verification đó có thể quá chặt.

Để chạy những ví dụ trong dự án đã cấu hình JUnit Jupiter và Mockito, có thể dùng `./gradlew test` (hoặc `.\gradlew.bat test` trên Windows) hay `mvn test`. Các đoạn code là nội dung học tập; bài Markdown này không giả định đã chạy build trên môi trường hiện tại.

## 5. So sánh `thenReturn`, `thenAnswer` và `thenThrow`

| Nhu cầu của test | Công cụ phù hợp | Ví dụ |
| --- | --- | --- |
| Trả một giá trị đã biết cho một lời gọi | `thenReturn(value)` | `thenReturn(18_000L)` |
| Cùng lời gọi khớp nhưng phản hồi cần được **tính từ đối số thực tế** | `thenAnswer(answer)` | `region` và `kilograms` quyết định phí |
| Mô phỏng phụ thuộc ném ngoại lệ | `thenThrow(exception)` | `thenThrow(new IllegalStateException("API unavailable"))` |
| Nhiều kết quả **theo thứ tự invocation** nhưng không phụ thuộc đối số | `thenReturn(first, second)` hoặc chuỗi `thenReturn(...)` | Phản hồi 1 lần lỗi/tồn kho thay đổi |
| Phương thức `void` cần hành vi tùy biến | `doAnswer(...).when(mock).voidMethod(...)` | Thu thập/thẩm định dữ liệu gửi đi |

**Không có quy tắc “luôn dùng Answer”.** Nếu test chỉ cần `feeVnd("HCM", 2) = 18_000L`, câu lệnh `thenReturn(18_000L)` ngắn hơn, dễ đọc hơn và không có nguy cơ biến test double thành một module nghiệp vụ thứ hai.

### 5.1. Một stub chính xác thường rõ ràng hơn matcher quá rộng

```java
when(ratePort.feeVnd("HCM", 2)).thenReturn(18_000L);
```

Với test chỉ kiểm tra một giỏ hàng, matcher chính xác giúp phát hiện SUT truyền sai mã vùng hay trọng lượng. Còn câu:

```java
when(ratePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation -> 18_000L);
```

cho mọi vùng và mọi trọng lượng đều cùng một giá trị, nên có thể **che lỗi truyền tham số**. Nếu phản hồi không phụ thuộc đầu vào, hãy dùng `thenReturn` và matcher cụ thể thay vì một Answer chỉ trả hằng số.

## 6. Một số quy tắc quan trọng về đối số và matcher

### 6.1. Index bắt đầu từ 0

Với interface:

```java
long feeVnd(String region, int kilograms);
```

cách đọc đúng:

```java
String region = invocation.getArgument(0);
int kilograms = invocation.getArgument(1);
```

Có thể viết tường minh bằng class:

```java
String region = invocation.getArgument(0, String.class);
Integer kilograms = invocation.getArgument(1, Integer.class);
```

Trong trường hợp `int`, Mockito đóng gói giá trị khi đi qua `Object` thành `Integer`. Nếu đổi vị trí hoặc cố lấy kiểu `Long` cho tham số thứ hai, code của Answer có thể lỗi trước khi ta kiểm chứng được SUT.

### 6.2. Matcher typed không đồng nghĩa mọi giá trị kể cả `null`

`anyString()` match chuỗi **không-null**, `anyInt()` match giá trị `int`/wrapper tương ứng theo API Mockito, không phải một lời cam kết rằng mọi object đều khớp. Nếu một chữ ký thực sự cho phép `null`, hãy cân nhắc `isNull()` hoặc `nullable(String.class)` và xử lý null trong Answer một cách có chủ đích.

Trong ví dụ checkout, SUT từ chối region `null` hoặc rỗng trước khi gọi cổng, vì thế không cần tạo stub chung để nhận null.

### 6.3. Đã dùng matcher cho một đối số thì các đối số còn lại cũng dùng matcher

```java
// SAI: trộn literal với matcher trong cùng một lời gọi.
when(ratePort.feeVnd("HCM", anyInt()))
        .thenReturn(18_000L);

// ĐÚNG: tất cả đối số của lời gọi stubbing đều là matcher.
when(ratePort.feeVnd(eq("HCM"), anyInt()))
        .thenAnswer(invocation -> {
            int kilograms = invocation.getArgument(1);
            return 12_000L + 3_000L * kilograms;
        });
```

Nhớ thêm `import static org.mockito.ArgumentMatchers.eq;` cho ví dụ thứ hai. Mockito sẽ báo `InvalidUseOfMatchersException` ở cách viết trộn matcher/literal. Không gọi matcher bên ngoài ngữ cảnh `when` hoặc `verify` rồi lưu kết quả vào biến với hy vọng đó là giá trị đầu vào thực.

### 6.4. Stub chỉ thực thi khi lời gọi khớp

Nếu khai báo:

```java
when(ratePort.feeVnd(eq("HCM"), anyInt()))
        .thenAnswer(invocation -> {
            int kilograms = invocation.getArgument(1);
            return 12_000L + 3_000L * kilograms;
        });
```

thì `feeVnd("HN", 3)` **không** chạy Answer đó; trong mock mặc định, lời gọi không có stub phù hợp thường trả `0L`. Khi dùng `MockitoExtension` với strict stubs, một mismatch giữa lời gọi thực tế và đối số đã stub còn có thể dẫn đến `PotentialStubbingProblem`. Đừng dựa vào fallback `0L` để tạo tình huống có ý nghĩa nghiệp vụ; hãy stub đúng lời gọi hoặc chọn matcher phù hợp với mục đích test.

## 7. `doAnswer`: dạng tương ứng cho phương thức `void`

`thenAnswer` tiện cho phương thức có giá trị trả về. Với phương thức `void`, Java không cho viết `when(mock.voidMethod())`; vì vậy Mockito cung cấp dạng:

```java
import static org.mockito.Mockito.doAnswer;

doAnswer(invocation -> {
    String eventType = invocation.getArgument(0);
    String payload = invocation.getArgument(1);

    if ("ORDER_PAID".equals(eventType) && payload.isBlank()) {
        throw new IllegalArgumentException("Missing event payload");
    }
    return null; // Answer cho phương thức void.
}).when(eventSink).publish(anyString(), anyString());
```

Giả sử `eventSink` là mock của interface `EventSink` có chữ ký `void publish(String eventType, String payload)`. Đoạn này minh họa: khi SUT gọi `publish(...)`, Answer kiểm tra tham số và có thể ném ngoại lệ. Callback trả `null` vì phương thức `void` không có giá trị để đưa về cho caller.

**Nhưng hãy cân nhắc mục đích:** Nếu yêu cầu chỉ là xác minh SUT đã gửi đúng event, cách dễ đọc hơn thường là **`verify(eventSink).publish(...)` hoặc `ArgumentCaptor` sau Act**, thay vì thực hiện assertion phức tạp ngay trong `doAnswer`. `doAnswer` là công cụ sắp đặt **hành vi của collaborator**, còn `verify`/captor là công cụ xác minh **lời gọi thực tế**.

`doAnswer(...)` cũng được dùng khi stubbing spy hoặc mock có những lời gọi mà dạng `when(...)` không phù hợp: khi viết `when(spy.realMethod())`, phương thức thật của spy có thể chạy **ngay lúc thiết lập stub**. Với `doAnswer(...).when(spy).realMethod()`, ta tránh gọi phương thức thật trong lúc Arrange. Dù vậy, đừng dùng spy nếu một mock của interface đã đủ; spy làm test dễ phụ thuộc vào trạng thái và side effect thật.

## 8. Answer tính động không phải là kiểm tra tính đúng của thuật toán

Đây là rủi ro dễ bị bỏ qua trong bài học: **nếu Answer tính lại chính công thức mà SUT phải tính, test có thể kiểm tra hai bản sao của cùng một lỗi**.

Ví dụ sai về tư duy:

```java
// Giả sử SUT cũng đang được kiểm thử chính công thức giảm giá này.
when(discountPort.discount(anyLong()))
        .thenAnswer(invocation -> {
            long subtotal = invocation.getArgument(0);
            return subtotal / 10; // Lặp lại công thức ta định kiểm thử.
        });

// Nếu cả SUT và Answer đều nhầm tỷ lệ, test có thể vẫn xanh.
```

Khi SUT cần tự tính giảm giá, hãy cấp cho nó một dependency đơn giản hoặc dữ liệu cố định và **assert một con số kỳ vọng độc lập đã tính từ yêu cầu**. Trong ví dụ checkout ở mục 4, Answer mô phỏng **bảng phí vận chuyển** của collaborator, còn logic SUT cần kiểm thử là **miễn phí khi đủ ngưỡng, cộng phí khi dưới ngưỡng và xử lý phí bất thường**.

Tương tự, không nên dùng `thenAnswer(inv -> inv.getArgument(0))` để kiểm thử một hàm mà yêu cầu duy nhất cũng là trả lại nguyên tham số, rồi tự khẳng định rằng việc có đối số được truyền là đủ. Tách rõ hành vi của **dependency** và hành vi của **SUT**.

### Dấu hiệu nên quay về `thenReturn`

- Chỉ có **một** bộ đối số trong test.
- Có thể diễn đạt giá trị mock cần trả bằng **một hằng số rõ ràng**.
- Answer bắt đầu cần điều kiện nhánh phức tạp, lưu trạng thái hoặc gọi service khác.
- Người đọc phải chạy phép toán dài mới hiểu vì sao assertion mong đợi một số cụ thể.

Trong những trường hợp đó, stub đơn giản thường minh bạch hơn.

## 9. Khi nào cân nhắc fake thay vì `thenAnswer`?

Một **fake** là một implementation đơn giản có hoạt động hợp lý, thường lưu trạng thái trong bộ nhớ. Trong khi đó, `thenAnswer` là **một phản hồi tùy biến gắn với phương thức của mock**.

| Tình huống | Cách thường phù hợp |
| --- | --- |
| Một phương thức tra phí trả giá trị theo 1–2 đối số | `thenAnswer(...)` nếu nhiều bộ đầu vào cần cùng quy tắc |
| Một lời gọi cụ thể nhận phản hồi cố định | `thenReturn(...)` |
| Cần nhớ nhiều bản ghi, cập nhật/xóa rồi tra cứu lại qua nhiều phương thức | Fake repository trong bộ nhớ |
| Cần mô phỏng logic mạng/retry/timeout phức tạp | Kiểm thử ở tầng adapter/integration thích hợp; không biến unit-test Answer thành hệ thống mô phỏng lớn |
| Chỉ cần xác minh dữ liệu gửi tới một cổng `void` | `verify(...)`/`ArgumentCaptor` |

Nếu phải tạo nhiều `AtomicInteger`, `Map` trạng thái và logic đồng bộ bên trong một lambda Answer, hãy xem lại: có thể một fake dễ đọc hơn hoặc test đang cố kiểm tra quá nhiều trách nhiệm cùng lúc.

## 10. Những lỗi thường gặp với Answer tùy biến

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `ClassCastException` trong Answer | Đọc nhầm vị trí/kiểu của `getArgument` | Xem chữ ký method, dùng overload có `Class` để rõ kiểu |
| Answer không được gọi | Lời gọi SUT không khớp matcher hoặc SUT không đi vào nhánh đó | Kiểm tra dữ liệu trực tiếp, luồng SUT và stubbing |
| Kết quả luôn là `0L` dù đã viết Answer | Có thể đang dùng default answer do không khớp stub | Kiểm tra `eq(...)`, `anyString()` và strict stubs |
| `InvalidUseOfMatchersException` | Trộn literal và matcher trong cùng lời gọi | Dùng `eq(...)` cho đối số cố định |
| `UnnecessaryStubbingException` | Test khai báo Answer nhưng nhánh không gọi dependency | Xóa stubbing thừa; không lạm dụng `lenient()` |
| Test dùng ngày hiện tại, random hoặc phụ thuộc thứ tự gọi | Answer không xác định, tạo test flaky | Dùng input cố định; tách thời gian thành `Clock` nếu cần |
| Answer tự gọi lại đúng phương thức mock với cùng đối số | Có nguy cơ đệ quy không kiểm soát | Tránh gọi lại mock trong Answer; tính từ argument đơn thuần |
| Dùng Answer để kiểm tra mọi side effect | Đang trộn setup với assertion | Dùng `verify`/captor sau Act khi kiểm tra tương tác |
| Trả giá trị không tương thích với kiểu trả về | Phản hồi của Answer sai hợp đồng Java | Trả `Long`/`long` cho phương thức `long`; tránh `null` cho primitive |
| Test đỏ sau refactor không làm đổi kết quả nghiệp vụ | Answer/verify gắn quá chặt với chi tiết bên trong SUT | Bám vào đầu vào và đầu ra được hợp đồng quy định |

### Một lưu ý về trạng thái và concurrency

Một `Answer` có thể giữ biến ngoài lambda, ví dụ đếm số lần gọi để mỗi lần trả một giá trị khác. Cách đó mô phỏng **chuỗi lời gọi**, không còn thuần túy “tính theo tham số”:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

when(ratePort.feeVnd(anyString(), anyInt()))
        .thenAnswer(invocation ->
                counter.incrementAndGet() == 1 ? 10_000L : 20_000L);
```

Chỉ dùng khi thứ tự lượt gọi là một tình huống phải kiểm thử (chẳng hạn API phản hồi thay đổi). Nếu kết quả phải được tính từ vùng và trọng lượng, tránh phụ thuộc vào số lần gọi: test có thể thay đổi bất ngờ khi SUT được tối ưu hoặc gọi lại dependency. `AtomicInteger` làm phép đếm an toàn hơn trong môi trường nhiều luồng, **không tự biến** một test có trạng thái chia sẻ thành test ổn định.

## 11. Bài tập thực hành

1. **Tính từ một tham số:** Viết một interface `TaxPort` có `long taxVnd(long subtotal)`. Dùng `thenAnswer` để trả `subtotal / 20`, rồi gọi hai giá trị đầu vào khác nhau. Ghi rõ các kết quả kỳ vọng **bằng số cụ thể**.
2. **Tính từ hai tham số:** Với `ShippingRatePort`, thêm vùng `DN` có phí cơ sở 10.000 VND và phụ thu 2.000 VND/kg. Hãy sửa Answer và kiểm tra `feeVnd("DN", 4) = 18_000L`. Không sửa logic miễn phí của SUT.
3. **So sánh với stubbing cố định:** Viết cùng kịch bản `HCM`/2 kg bằng `thenReturn(18_000L)` và bằng `thenAnswer(...)`. Cách nào đọc nhanh hơn nếu test chỉ cần một lời gọi?
4. **Chẩn đoán matcher:** Đổi stub sang chỉ match `eq("HCM")` nhưng gọi SUT với `"HN"`. Nêu lý do Answer không được chạy và giải thích vì sao không nên mặc nhiên chấp nhận phí `0L`.
5. **Không stub ở nhánh miễn phí:** Viết test `subtotal = 500_000L`, `region = "HCM"`, `kg = 2`. Không tạo Answer; assert đúng tổng và chỉ `verifyNoInteractions(ratePort)` nếu hợp đồng yêu cầu không truy cập cổng.
6. **Chọn fake hay Answer:** Một repository giả cần `save`, `findById`, `delete` với bộ nhớ nhất quán. Giải thích vì sao fake trong bộ nhớ có thể rõ ràng hơn một tập Answer nhiều trạng thái.

### Checklist tự đánh giá

- [ ] Tôi hiểu `thenAnswer` chạy khi **lời gọi mock khớp stub**, không phải lúc khai báo.
- [ ] Tôi biết đọc các đối số theo thứ tự bằng `getArgument(...)`.
- [ ] Tôi phân biệt được **phản hồi động của dependency** với **logic SUT cần kiểm thử**.
- [ ] Tôi có assertion trên **giá trị kỳ vọng độc lập**, không chỉ xác nhận mock đã chạy.
- [ ] Tôi dùng `thenReturn` khi một giá trị cố định đã đủ.
- [ ] Tôi biết dùng `doAnswer` cho phương thức `void` khi thật sự cần phản hồi tùy biến.
- [ ] Tôi hiểu matcher và quy tắc loại bỏ null/kiểm tra đối số khớp.
- [ ] Tôi không lạm dụng state, random, time hoặc side effect trong Answer.
- [ ] Tôi chỉ `verify` những tương tác thực sự thuộc hợp đồng nghiệp vụ.

**Ghi nhớ:** `thenAnswer(...)` cho phép một mock **tính phản hồi từ các đối số thật của mỗi lời gọi**, phù hợp khi bài test cần nhiều dữ liệu gián tiếp có quy luật. Nó **không tự chứng minh hành vi SUT đúng**; kết quả cần được kiểm tra bằng assertion độc lập. Hãy ưu tiên `thenReturn` cho kịch bản đơn giản, `verify` hoặc `ArgumentCaptor` để kiểm tra tương tác, và fake khi mô phỏng trạng thái trở nên phức tạp — nhờ đó unit test vừa rõ ràng vừa không quá dễ vỡ khi refactor.
