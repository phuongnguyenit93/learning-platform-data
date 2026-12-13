# `stubOnly` khi chỉ cần cung cấp hành vi

Trong Mockito, phần lớn mock đảm nhiệm hai vai trò cùng lúc: **cung cấp phản hồi giả lập** cho phụ thuộc và **ghi nhận những lần gọi** để test có thể dùng `verify(...)`. Nhưng không phải bài kiểm thử nào cũng cần cả hai. Nhiều khi SUT (*system under test*) chỉ cần một cổng trả về giá, cấu hình hoặc kết quả tra cứu xác định, còn bài test chỉ kiểm tra kết quả nghiệp vụ.

Mockito có cấu hình `withSettings().stubOnly()` cho trường hợp đó. Mock được tạo vẫn có thể **stubbing** bằng `when(...).thenReturn(...)`, `thenThrow(...)` hoặc `thenAnswer(...)`, nhưng **không ghi lại các invocation để verification**. Vì vậy, ta **không thể dùng nó để chứng minh một method đã hoặc chưa được gọi**.

Bài thuộc chương **Cấu hình nâng cao** của module thực hành test double và Mockito trong unit test Java. Mục tiêu là biết khi nào `stubOnly` phù hợp, khi nào cần mock thường để `verify`/`ArgumentCaptor`, cách phối hợp cả hai trong một JUnit Jupiter test và những lỗi dễ mắc khi biến một test double chỉ để cung cấp dữ liệu thành bằng chứng kiểm thử tương tác.

## 1. Hiểu hai trách nhiệm của mock trước khi dùng `stubOnly`

Một Mockito mock thông thường có thể trả dữ liệu do test quy định **và** ghi lịch sử lời gọi:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

interface ExchangeRatePort {
    long centsPerUnit(String currency);
}

ExchangeRatePort rates = mock(ExchangeRatePort.class);

when(rates.centsPerUnit("USD")).thenReturn(25_000L);

long value = rates.centsPerUnit("USD"); // 25_000L

verify(rates).centsPerUnit("USD");
~~~

Trong đoạn này:

- `when(...).thenReturn(...)` định nghĩa **hành vi** của test double.
- Lời gọi thực tế `rates.centsPerUnit("USD")` chạy vào mock, được khớp với stubbing.
- `verify(...)` hỏi Mockito liệu lời gọi ấy đã được ghi nhận hay chưa.

Với `stubOnly`, ta chỉ giữ **nhiệm vụ cung cấp hành vi**:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

ExchangeRatePort rates = mock(
    ExchangeRatePort.class,
    withSettings().stubOnly()
);

when(rates.centsPerUnit("USD")).thenReturn(25_000L);

long value = rates.centsPerUnit("USD"); // 25_000L

// KHÔNG hợp lệ trên stub-only mock:
// verify(rates).centsPerUnit("USD");
~~~

Cả hai bản mock đều trả được `25_000L` cho lời gọi đã stub. Khác biệt quan trọng là bản `stubOnly` **không duy trì lịch sử tương tác cho `verify`**.

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["SUT thật"]
    S --> D{"Kiểu test double"}
    D --> N["Mock thường"]
    D --> O["Mock stub-only"]
    N --> NB["Trả giá trị theo stubbing"]
    N --> NH["Ghi nhận invocation<br/>có thể verify/capture"]
    O --> OB["Trả giá trị theo stubbing"]
    O -. "không lưu lịch sử tương tác" .-> X["Không dùng verify"]
~~~

**Không nhầm tên gọi:** `stubOnly` vẫn tạo ra một **Mockito mock**, không phải một class stub do người dùng tự viết. Thuật ngữ “stub” ở đây mô tả cách **dùng** test double, không thay đổi contract của interface hay làm SUT chạy code thật của phụ thuộc.

## 2. Cú pháp và giới hạn API

API được dùng trực tiếp trong Java:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

PriceReader reader = mock(
    PriceReader.class,
    withSettings().stubOnly()
);
~~~

`PriceReader` là interface ví dụ do ứng dụng định nghĩa. `withSettings()` tạo đối tượng `MockSettings`; `stubOnly()` bật chế độ không ghi nhận invocation. Điều này đặc biệt hữu ích khi test **không cần kiểm tra số lần gọi, thứ tự gọi, đối số được gửi hoặc không có tương tác** trên mock ấy.

Các cú pháp stubbing phổ biến vẫn áp dụng:

~~~java
import static org.mockito.Mockito.when;

when(reader.priceOf("SKU-7")).thenReturn(1_250L);
when(reader.priceOf("MISSING"))
    .thenThrow(new IllegalArgumentException("Không có SKU"));

when(reader.priceOf("SKU-8")).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    return sku.endsWith("8") ? 2_000L : 0L;
});
~~~

Với method `void`, cấu hình hành vi bằng `doThrow(...)` hoặc `doAnswer(...)` như ở mock thường, nếu đó là nhu cầu thực sự. **Dùng `stubOnly` không cấm stubbing method void; nó chỉ cấm kiểm chứng tương tác về sau.**

### Những điều `stubOnly` không mang lại

- Không làm phương thức thật chạy như `spy(real)`. Method chưa stub vẫn theo default answer đã cấu hình, không tự đi vào production implementation.
- Không làm mock trở nên **thread-safe** hoặc tự giải quyết race khi test nhiều luồng.
- Không thay cho một fake có trạng thái nghiệp vụ. Những lời gọi không stub không tự động được lưu vào một kho dữ liệu giả.
- Không đảm bảo mọi lời gọi sai tham số sẽ fail ngay. Stub không khớp vẫn có thể nhận default return value.
- Không tự thay thế việc thiết kế ranh giới I/O hoặc integration test cho adapter HTTP/database thật.

## 3. So sánh mock thường và mock stub-only

| Khả năng | Mock thường | Mock `stubOnly` |
| --- | --- | --- |
| `when(...).thenReturn(...)` | Có | Có |
| `thenThrow(...)` / `thenAnswer(...)` | Có | Có |
| Trả default answer khi không có stub khớp | Có | Có |
| `verify(mock).method(...)` | Có | **Không** |
| `verify(mock, never()).method(...)` | Có | **Không** |
| `verifyNoInteractions(mock)` | Có | **Không dùng để kết luận** |
| `InOrder.verify(mock)` | Có | **Không** |
| `ArgumentCaptor.capture()` trong `verify` | Có | **Không** |
| Kiểm tra logic nghiệp vụ qua kết quả SUT | Có | Có |
| Có thể làm code thật của phụ thuộc chạy theo mặc định | Không, nếu không cấu hình đặc biệt | Không |
| Có thể dùng để test adapter I/O thật | Không; adapter đã bị thay bởi mock | Không; adapter đã bị thay bởi mock |

Không được suy luận rằng “không ghi invocation” nghĩa là `verifyNoInteractions(stubOnlyMock)` luôn pass. **Đây không phải phép kiểm tra hợp lệ cho loại mock này.** Mockito có thể từ chối verification trên stub-only mock bằng một exception nêu rõ không thể verify; cách tổ chức exception/thông báo phụ thuộc phiên bản thư viện.

`stubOnly` có thể giảm chi phí lưu vết invocation khi có nhiều lời gọi, nhưng đó **không phải lý do để đánh đổi mất khả năng verify khi hợp đồng thật sự cần kiểm tra tương tác**. Không hứa trước mức tăng hiệu năng cụ thể; hãy tối ưu dựa trên test suite thực tế và khả năng đọc hiểu.

## 4. Chọn ranh giới: dữ liệu đầu vào và tác động nghiệp vụ

Giả sử service tính phí vận chuyển:

- `RateGateway` là cổng **đọc bảng giá**. Test chỉ cần nó trả mức phí xác định.
- `QuoteLedger` là cổng **ghi nhận báo giá**. Việc gọi `record(...)` với dữ liệu đúng là một tác động nghiệp vụ cần kiểm chứng.
- `ShippingQuoteService` là SUT thật, giữ quy tắc validation, chuẩn hóa vùng và tính tổng phí.

Sơ đồ:

~~~mermaid
flowchart TD
    J["JUnit Jupiter"] --> S["ShippingQuoteService<br/>SUT thật"]
    S --> R["RateGateway<br/>stub-only mock"]
    S --> L["QuoteLedger<br/>mock thường"]
    R --> RV["Cấp mức giá<br/>không verify"]
    L --> LV["Ghi nhận báo giá<br/>verify/captor"]
    R -. "thay adapter" .-> X["Bảng giá / API ngoài"]
    L -. "thay adapter" .-> Y["Database / event thật"]
~~~

Cấu hình này tránh hai cực đoan: dùng mock có ghi vết ở mọi nơi dù không cần tương tác, hoặc dùng `stubOnly` cho **cả hai cổng** rồi mất khả năng chứng minh rằng service đã ghi báo giá.

Nếu hợp đồng nghiệp vụ yêu cầu **không được gọi cổng tra giá khi input sai**, `RateGateway` không còn là phụ thuộc “chỉ cấp dữ liệu” trong **bài test kiểm chứng hợp đồng đó**. Khi ấy cần dùng mock thường cho `RateGateway`, không cố ép `stubOnly` làm việc nó không được thiết kế để làm.

## 5. Service Java 17 tự chứa dùng trong bài

Model giá và interface:

~~~java
record ShippingQuote(
    String zone,
    int grams,
    long rateMinorUnits,
    long handlingMinorUnits,
    long totalMinorUnits
) {}

interface RateGateway {
    long rateFor(String zone, int grams);
}

interface QuoteLedger {
    void record(ShippingQuote quote);
}

final class RateUnavailableException extends RuntimeException {
    RateUnavailableException(String message) {
        super(message);
    }
}
~~~

`minorUnits` dùng đơn vị tiền nhỏ nhất do hệ thống quy ước; tránh phép cộng số thực không cần thiết. `ShippingQuote` là record, có `equals` theo giá trị, giúp JUnit assertion và Mockito verification dễ đọc.

Service:

~~~java
import java.util.Locale;
import java.util.Objects;

final class ShippingQuoteService {
    private final RateGateway rates;
    private final QuoteLedger ledger;
    private final long handlingMinorUnits;

    ShippingQuoteService(
            RateGateway rates,
            QuoteLedger ledger,
            long handlingMinorUnits) {
        this.rates = Objects.requireNonNull(rates);
        this.ledger = Objects.requireNonNull(ledger);
        if (handlingMinorUnits < 0) {
            throw new IllegalArgumentException("Handling fee âm");
        }
        this.handlingMinorUnits = handlingMinorUnits;
    }

    ShippingQuote quote(String rawZone, int grams) {
        if (rawZone == null || rawZone.isBlank()
                || grams <= 0) {
            throw new IllegalArgumentException("Zone/weight sai");
        }

        String zone =
            rawZone.trim().toUpperCase(Locale.ROOT);
        if (!zone.matches("[A-Z]{2,6}")) {
            throw new IllegalArgumentException("Zone không hợp lệ");
        }

        long rate = rates.rateFor(zone, grams);
        if (rate < 0) {
            throw new IllegalStateException("Rate âm");
        }

        long total =
            Math.addExact(rate, handlingMinorUnits);

        ShippingQuote result = new ShippingQuote(
            zone, grams, rate, handlingMinorUnits, total
        );
        ledger.record(result);
        return result;
    }
}
~~~

Hợp đồng:

1. Input không hợp lệ → ném `IllegalArgumentException` trước khi tra giá hoặc ghi sổ.
2. Input hợp lệ → chuẩn hóa vùng, lấy giá rồi cộng phí xử lý.
3. Rate âm → báo lỗi, không ghi báo giá.
4. Cổng giá ném `RateUnavailableException` → lỗi lan ra, không ghi báo giá.
5. Thành công → lưu đúng `ShippingQuote` rồi trả nó cho caller.

SUT không dùng Spring, database hay HTTP trực tiếp. Tách phụ thuộc qua constructor giúp một unit test kiểm tra logic mà không gọi hạ tầng thật.

## 6. Unit test kết hợp stub-only và mock thường

Đây là cách sử dụng `stubOnly` có giá trị rõ ràng: một cổng chỉ trả dữ liệu, còn một cổng giữ trách nhiệm side effect cần verify.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    // Mock thường vì cần verify hành vi ghi sổ.
    @Mock QuoteLedger ledger;

    // Stub-only vì các test này chỉ cần trả rate.
    private RateGateway rates;
    private ShippingQuoteService service;

    @BeforeEach
    void setUp() {
        rates = mock(
            RateGateway.class,
            withSettings().stubOnly()
        );
        service = new ShippingQuoteService(
            rates, ledger, 5_000L
        );
    }

    @Test
    void tinhDungPhiVaGhiBaoGia() {
        when(rates.rateFor("HCM", 750))
            .thenReturn(25_000L);

        ShippingQuote actual =
            service.quote(" hcm ", 750);

        ShippingQuote expected = new ShippingQuote(
            "HCM", 750, 25_000L, 5_000L, 30_000L
        );
        assertEquals(expected, actual);

        // Chỉ verify tác động nghiệp vụ quan trọng.
        verify(ledger).record(expected);

        // KHÔNG được verify trên rates (stub-only).
    }

    @Test
    void khuVucSaiThiKhongGhiSo() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 750)
        );

        verifyNoInteractions(ledger);
    }

    @Test
    void congGiaLoiThiKhongGhiSo() {
        when(rates.rateFor("HCM", 750)).thenThrow(
            new RateUnavailableException("Rate API unavailable")
        );

        assertThrows(
            RateUnavailableException.class,
            () -> service.quote("HCM", 750)
        );

        verifyNoInteractions(ledger);
    }

    @Test
    void rateAmThiBiTuChoiVaKhongGhiSo() {
        when(rates.rateFor("HCM", 750))
            .thenReturn(-10L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("HCM", 750)
        );

        verifyNoInteractions(ledger);
    }
}
~~~

**Điểm chính:** việc `rates` là stub-only **không làm giảm giá trị của assertion kết quả** hay verification trên `ledger`. Nó chỉ giới hạn khả năng kiểm tra tương tác ở **chính cổng `rates`**.

Lưu ý vòng đời: `MockitoExtension` quản lý field `@Mock QuoteLedger`; `rates` được tạo tường minh ở `@BeforeEach` và mỗi lần đều là instance mới. Đừng giữ một stub-only mock qua nhiều test rồi giả định tất cả stubbing, trạng thái hoặc cấu hình đều được xóa sạch.

### Tại sao không stub sẵn ở `@BeforeEach`?

Nếu viết `when(rates.rateFor("HCM", 750)).thenReturn(...)` cho mọi test, nhánh input sai sẽ **không dùng stub**. Khi môi trường chạy với strict stubbing, stub thừa có thể tạo cảnh báo/exception không cần thiết. Đặt cấu hình gần bài test sử dụng giúp fixture dễ hiểu. `stubOnly` **không phải lệnh tắt strictness**; phải xem chính sách strict stubbing của Mockito/JUnit extension riêng với việc có ghi nhận interaction phục vụ `verify` hay không.

## 7. Không verify stub-only mock: giới hạn phải chấp nhận

Những câu sau **không phải test hợp lệ** khi `rates` là mock tạo bằng `withSettings().stubOnly()`:

~~~java
// KHÔNG làm với stub-only mock:
verify(rates).rateFor("HCM", 750);

verify(rates, never()).rateFor("HCM", 750);

verifyNoInteractions(rates);
~~~

Chúng là code minh họa **cố ý không được thực thi**, không phải các assertion cần bổ sung vào `ShippingQuoteServiceTest`. Mockito không lưu lịch sử lời gọi để trả lời các câu hỏi này.

Việc test trước đó dùng `when(rates.rateFor("HCM", 750)).thenReturn(...)` cũng **không phải bằng chứng SUT đã gọi** `rateFor(...)`. Stubbing chỉ là điều kiện được chuẩn bị. Nếu SUT bỏ qua cổng giá rồi tự trả kết quả sai, assertion trên `ShippingQuote` mới là bằng chứng bắt bug liên quan đến kết quả.

Đối với mock thường, những phép kiểm tra tương tác có thể hữu ích. Đối với stub-only, **đừng cố khôi phục verification** bằng `Mockito.reset(...)` hoặc dựa vào `mockingDetails(...).getInvocations()`: loại mock này đã được tạo với mục tiêu không lưu lịch sử đó. Hãy tạo **mock thường** cho bài test cần verify.

## 8. Khi cần chứng minh “input sai không gọi cổng”, dùng mock thường

Yêu cầu “không tra giá khi input không hợp lệ” là một **quy tắc về tương tác** với `RateGateway`, không chỉ một phép tính. Bài test sau tạo mock thường để kiểm chứng đúng điều đó:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class ShippingQuoteServiceValidationTest {
    @Test
    void inputSaiThiKhongDuocChamVaoCongGiaVaSo() {
        // Cả hai đều là mock thường: cần verify.
        RateGateway rates = mock(RateGateway.class);
        QuoteLedger ledger = mock(QuoteLedger.class);

        ShippingQuoteService service =
            new ShippingQuoteService(
                rates, ledger, 5_000L
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote(" ", 750)
        );

        verifyNoInteractions(rates, ledger);
    }
}
~~~

Không có mâu thuẫn giữa hai lớp test:

- `ShippingQuoteServiceTest` ở mục 6 dùng `rates` làm stub-only vì **chỉ cần phản hồi giá**, đồng thời verify tác động trên `ledger`.
- `ShippingQuoteServiceValidationTest` dùng `rates` làm mock thường vì **phải chứng minh không có lời gọi nào** tới cổng giá khi input sai.

**Chọn test double theo điều cần kiểm chứng trong chính bài test**, chứ không dán nhãn một interface là “luôn stub-only” hoặc “luôn mock thường” ở mọi nơi.

Không cần sử dụng spy chỉ để xem rate có được hỏi hay không. Spy có thể chạy implementation thật và gây I/O; mock thường là đủ để xác minh tương tác ở ranh giới.

## 9. `ArgumentCaptor` hoạt động ở mock cần quan sát, không ở stub-only

Giả sử muốn kiểm tra payload mà SUT tạo để ghi sổ:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Đặt trong một @Test có ledger là mock thường,
// service đã chạy thành công.
ArgumentCaptor<ShippingQuote> captor =
    ArgumentCaptor.forClass(ShippingQuote.class);

verify(ledger).record(captor.capture());

ShippingQuote saved = captor.getValue();
assertEquals("HCM", saved.zone());
assertEquals(750, saved.grams());
assertEquals(30_000L, saved.totalMinorUnits());
~~~

Captor **bắt đối số từ interaction được Mockito ghi nhận trên `ledger`**. Nó không thể lấy đối số từ `rates` khi rates được cấu hình `stubOnly`.

Nếu `ShippingQuote` là record đã có `equals` phù hợp, `verify(ledger).record(expected)` như ở mục 6 thường đơn giản hơn. Dùng captor khi payload có trường được tính động, object không có `equals` hợp lý, hoặc cần diễn giải một số trường theo hợp đồng. Không capture mọi thứ chỉ để tăng số assertion.

Với cổng cần verify hoặc capture thường xuyên, **dùng mock thường** là lựa chọn tự nhiên hơn việc cố ép một stub-only mock làm hai trách nhiệm.

## 10. `stubOnly` không đồng nghĩa với strict, lenient, deep stub hay spy

Các cấu hình này giải quyết **những vấn đề khác nhau**:

| Cơ chế | Mục đích | Khác với `stubOnly` |
| --- | --- | --- |
| `withSettings().stubOnly()` | Mock chỉ cấp hành vi, không ghi interaction để verify. | Chủ động từ bỏ verification trên mock đó. |
| Strict stubbing / `STRICT_STUBS` | Phát hiện stub thừa, sai đối số theo chính sách Mockito. | Là chính sách kiểm tra **stubbing**, không biến mock thành chỉ-cấp-dữ-liệu. |
| `lenient()` hoặc `withSettings().lenient()` | Giảm một số kiểm tra strict stubbing. | Không có nghĩa bỏ ghi nhận invocation để tối ưu stub-only. |
| `RETURNS_DEEP_STUBS` | Tạo mock cho lời gọi nối chuỗi trả về mock khác. | Không xóa nhu cầu thiết kế ranh giới hoặc verification. |
| `spy(real)` | Chạy implementation thật khi chưa stub; có thể ghi nhận lời gọi. | Khác hẳn mock stub-only không chạy method thật theo mặc định. |
| Fake tự viết | Thay dependency bằng logic/state đơn giản trong bộ nhớ. | Có thể hỗ trợ nhiều lời gọi/state, không phải Mockito mock. |
| `delegatesTo(real)` | Chuyển một số lời gọi mock đến delegate thật theo default answer. | Có thể chạy I/O thật; không đồng nghĩa với stub-only. |

### Strictness không được nhầm với việc ghi nhận verification

Trong Mockito, **stubbing** và **interaction verification** là hai mối quan tâm có liên hệ nhưng không giống nhau. `stubOnly` quy định loại mock không lưu invocation phục vụ `verify`. Còn strict stubbing là chính sách kiểm tra cách các stub được khai báo và sử dụng; hành vi cụ thể phụ thuộc phiên bản Mockito, lifecycle session và extension được dùng.

Vì thế, đừng dựa vào `stubOnly` để lặng lẽ bỏ qua mọi `UnnecessaryStubbingException` hoặc kích hoạt một “lenient mode” không được yêu cầu. Khi gặp stub thừa, cách ưu tiên vẫn là **xóa stub không dùng và đặt stub sát kịch bản**.

### Default answer không tự fail khi không có stub

Ví dụ `RateGateway.rateFor(...)` trả `long`. Với default answer thông thường, một lời gọi không khớp stub có thể trả `0L`. Nếu `0L` là một mức giá hợp lệ, test có thể bỏ lọt việc dùng sai tham số nếu assertion không đủ mạnh.

Để giảm nguy cơ, có thể kiểm soát đầu vào bằng một trong hai cách:

- Stub theo **đúng argument** và assert kết quả có giá trị phân biệt, ví dụ `25_000L`.
- Nếu yêu cầu thực sự cần kiểm tra argument được truyền, dùng **mock thường** để `verify(rates).rateFor("HCM", 750)`.
- Nếu cần một fake có quy tắc nghiêm ngặt, tạo một fake trả lỗi cho mọi key không có dữ liệu thay vì dựa vào default answer của Mockito.

Không dùng matcher quá rộng như `anyString()` cho mọi input nếu điều đó che lỗi normalization hoặc định tuyến.

## 11. Kết hợp `thenAnswer` với stub-only: dữ liệu thay đổi theo input

`stubOnly` không bắt buộc trả về một hằng số. Ta vẫn có thể tính dữ liệu từ đối số của lời gọi Java:

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

RateGateway rates = mock(
    RateGateway.class,
    withSettings().stubOnly()
);

when(rates.rateFor(anyString(), anyInt()))
    .thenAnswer(invocation -> {
        String zone =
            invocation.getArgument(0, String.class);
        int grams =
            invocation.getArgument(1, Integer.class);

        if ("HCM".equals(zone) && grams > 0) {
            return grams * 10L;
        }
        throw new IllegalArgumentException(
            "Không có rate cho vùng/trọng lượng này"
        );
    });
~~~

Khi SUT gọi `rates.rateFor("HCM", 750)`, Answer trả `7_500L`. Nếu gọi vùng khác, Answer ném lỗi theo logic test. Đây là **một stub tính từ input** chứ không phải fake hệ thống tính cước thật.

Lưu ý:

- `anyString()` và `anyInt()` là Mockito matcher chỉ dùng **bên trong stubbing/verification**, không phải giá trị dữ liệu tạo `ShippingQuote`.
- Nếu method có overload, kiểu tĩnh của matcher quyết định overload mà Java chọn.
- Callback `thenAnswer(...)` vẫn chạy khi stub khớp; `stubOnly` chỉ bỏ lịch sử interaction cho verification.
- Nếu logic trong Answer trở nên dài, có trạng thái, xử lý nhiều nhánh và phụ thuộc vào thứ tự lời gọi, hãy cân nhắc **fake class có tên rõ ràng** thay vì lạm dụng Answer.

Một Answer quá phức tạp dễ biến unit test thành nơi chứa logic bị kiểm thử lần thứ hai, làm lỗi của service hoặc fake khó phân biệt.

## 12. Khi có method `void` và tác động ngoài

Mockito mock thường cho method `void` mặc định **không làm gì**, trừ khi được cấu hình khác. Vì thế viết `doNothing().when(mock).voidMethod(...)` chỉ để method không ghi dữ liệu thường là thừa.

Giả sử:

~~~java
interface MessageSender {
    void send(String orderId);
}
~~~

Nếu bài test **chỉ cần một sender không gây tác động** và không quan tâm nó được gọi hay không:

~~~java
MessageSender sender = mock(
    MessageSender.class,
    withSettings().stubOnly()
);

// Có thể inject sender làm dependency "nuốt" lời gọi.
// Nhưng test sẽ KHÔNG verify được send(...).
~~~

Đây là tình huống có thể dùng stub-only; tuy nhiên, cẩn thận với mục tiêu nghiệp vụ. Với luồng “thanh toán thất bại thì **không được gửi** xác nhận”, chính **không gửi** là hợp đồng phải bảo vệ, nên tạo **mock thường**:

~~~java
MessageSender sender = mock(MessageSender.class);

// Sau khi gọi SUT thật và hoàn tất workflow:
verify(sender, never()).send("ORD-17");
~~~

Nếu yêu cầu cấm **mọi** lệnh gửi, `verifyNoInteractions(sender)` hoặc một verification `never()` với matcher đủ rộng có thể phù hợp hơn cấm một ID duy nhất. Cần xét method khác của sender có được phép hoạt động không.

**Đừng chọn stub-only vì “tất cả method void đều chỉ là tác dụng ngoài”.** Thường chính lời gọi method void là thứ quan trọng cần verify.

## 13. Đừng suy luận “không có bản ghi” từ mock chỉ cấp hành vi

Một stub-only mock không có lịch sử invocation phục vụ verification. Nó cũng không là database, không có transaction hay state production thật. Bởi vậy, nó **không chứng minh** bất cứ điều nào sau đây:

- Không có thao tác ghi được yêu cầu từ SUT.
- Database thật không có bản ghi.
- Giao dịch đã rollback khi exception xảy ra.
- Message broker không nhận sự kiện.
- Async worker sẽ không gọi phụ thuộc sau khi test kiểm tra xong.

Muốn chứng minh **không được gọi** một cổng Java, dùng **mock thường** và `verify(..., never())` hoặc `verifyNoInteractions(...)` đúng thời điểm. Muốn chứng minh **không có dữ liệu vật lý** sau transaction thật, cần integration test với database tương ứng. Muốn kiểm chứng **không gửi async**, phải chờ workflow hoàn tất hoặc điều khiển scheduler/executor trước verification.

Ví dụ:

~~~java
// Trong unit test dùng mock thường cho side effect:
verifyNoInteractions(ledger);

// Điều này chỉ chứng minh không có interaction trên đúng mock ledger.
// Nó không phải phép kiểm tra trực tiếp trạng thái database thật.
~~~

`stubOnly` giúp tối giản phần **cấp dữ liệu**, không phải một đường tắt cho các test âm tính cần quan sát side effect.

## 14. Không tự động biến mọi mock thành `stubOnly` vì hiệu năng

Vì `stubOnly` bỏ ghi nhận invocation, nó có thể giảm một phần bộ nhớ/công việc bookkeeping. Nhưng với phần lớn unit test nhỏ, yếu tố quan trọng hơn là **tính dễ hiểu và độ tin cậy của test**.

Một quyết định hợp lý:

| Trường hợp | Lựa chọn nên cân nhắc | Lý do |
| --- | --- | --- |
| Cổng chỉ trả giá và test chỉ assert tổng tiền | `stubOnly` hoặc stub/fake đơn giản | Không cần lịch sử gọi cho mục tiêu đó. |
| Cổng gửi email, test phải chứng minh chỉ gửi sau khi lưu | Mock thường | Cần `verify(...)` trên lệnh gửi. |
| Input sai thì tuyệt đối không gọi remote API | Mock thường | Cần negative verification trên chính API. |
| Cần `ArgumentCaptor` đọc payload được tạo | Mock thường trên cổng nhận payload | Captor dựa vào verification. |
| Có nhiều lời gọi tra cứu nhưng không cần biết số lần | `stubOnly` | Bớt ghi vết interaction không sử dụng. |
| Fake repository có `Map` và quy tắc save/find | Fake tự viết | Có state và semantics thực hành rõ hơn một chuỗi Answer. |
| Cần gọi một phần implementation thật | Spy có chủ đích hoặc thiết kế lại dependency | Stub-only không chạy code thật. |
| Cần kiểm tra HTTP request/SQL thực tế | Integration/contract test ở ranh giới adapter | Cả mock thường và stub-only đều không chạy adapter thật. |

Chỉ dùng `stubOnly` khi bạn **chấp nhận từ bỏ verification trên mock đó**. Nếu test đòi hỏi cả stubbing và verification, mock thường đã làm được cả hai mà không cần cách cấu hình vòng vèo.

## 15. Những lỗi thường gặp

| Triệu chứng | Lý do có thể gặp | Cách khắc phục |
| --- | --- | --- |
| `verify(stubOnlyMock)` ném exception | Mock được tạo với `stubOnly` và không ghi invocation. | Dùng mock thường cho dependency cần verify. |
| `verifyNoInteractions(stubOnlyMock)` không dùng được | Stub-only không cung cấp lịch sử cho verification. | Tạo mock thường nếu muốn chứng minh không gọi. |
| Test chỉ assert giá trị do mock trực tiếp trả | Test chưa chạy logic SUT thật. | Inject stub vào SUT, gọi phương thức nghiệp vụ và assert output. |
| Assertion đôi khi nhận `0` ngoài ý muốn | Lời gọi không khớp stub và nhận default primitive. | Dùng stub đúng argument, assertion có giá trị phân biệt hoặc fake fail-fast. |
| `UnnecessaryStubbingException` | Có stub thừa trong setup hoặc nhánh test không dùng. | Dọn stub thừa, chỉ stub ở kịch bản thực sự cần. |
| `InvalidUseOfMatchersException` | Trộn literal/matcher hoặc dùng matcher làm giá trị dữ liệu. | Chỉ dùng matcher trong stubbing/verification, dùng `eq(...)` khi cần. |
| `ArgumentCaptor` không lấy được lời gọi | Captor đòi verification trên mock có lịch sử. | Capture trên mock thường; không dùng stub-only cho cổng cần capture. |
| Spy gọi HTTP thật trong lúc stubbing | Spy có thể chạy method thật trong `when(spy.method())`. | Ưu tiên mock interface; nếu thật sự spy, dùng `doReturn` có chủ đích. |
| Test fail sau refactor dù nghiệp vụ không đổi | Verify quá nhiều interaction nội bộ. | Assert output, chỉ verify side effect là hợp đồng. |
| Test pass dù SUT gọi cổng ngoài không mong muốn | Đã bỏ khả năng verify bằng `stubOnly`. | Chuyển chính cổng ấy thành mock thường trong test bảo vệ bất biến. |
| Test xanh nhưng adapter production lỗi | Mock không chạy HTTP/SQL hoặc broker thật. | Thêm integration/contract test cho ranh giới tương ứng. |
| Test async kết luận không tương tác quá sớm | Worker chưa chạy trước khi verification. | Chờ future/completion signal hoặc điều khiển executor rồi dùng mock thường. |

**Cách chẩn đoán nhanh:** hỏi “bài test đang cần **phản hồi** từ dependency hay cần **bằng chứng rằng dependency đã/không bị gọi**?”. Câu trả lời quyết định liệu `stubOnly` có phù hợp.

## 16. Bài tập: thiết kế test double đúng mục tiêu

Một `DiscountCheckoutService` nhận:

~~~java
interface DiscountCatalog {
    int percentageFor(String customerTier);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountMinorUnits);
}

interface ReceiptSender {
    void sendReceipt(String orderId);
}
~~~

Chính sách minh họa:

- Nếu hạng khách hàng là `VIP`, catalog trả `20` phần trăm giảm giá.
- Nếu amount sau giảm không hợp lệ, service không được gọi gateway hoặc sender.
- Nếu charge bị từ chối, không được gửi receipt.
- Nếu charge thành công, service trả trạng thái `PAID` và gửi receipt đúng orderId.

**Yêu cầu:**

1. Dùng `mock(DiscountCatalog.class, withSettings().stubOnly())` để cấp phần trăm cho bài test **chỉ kiểm tra phép tính**. Stub `percentageFor("VIP")` trả `20` rồi assert số tiền đúng qua SUT thật.
2. Dùng mock **thường** cho `PaymentGateway` và `ReceiptSender` khi phải verify charge và gửi receipt.
3. Viết test `DECLINED`: stub catalog và payment; assert status rồi `verifyNoInteractions(receiptSender)`.
4. Viết test input sai: vì cần chứng minh **không gọi catalog**, hãy thay catalog stub-only bằng **mock thường** riêng cho test này và dùng `verifyNoInteractions(catalog, payment, receiptSender)`.
5. Giải thích vì sao dùng `verify(discountCatalog).percentageFor("VIP")` trên stub-only sẽ không hợp lệ.
6. Nếu cần kiểm tra request mà service gửi đến payment gateway, dùng `ArgumentCaptor` trên **mock thường** của payment; cần capture kiểu request thực sự nếu API dùng request object.
7. Nếu catalog có trạng thái trong bộ nhớ và nhiều quy tắc phức tạp theo tier, khi nào một fake sẽ rõ ràng hơn chuỗi `thenAnswer(...)` dài?
8. Khi nhận email receipt thực hay commit thanh toán thật, có cần bổ sung integration/contract test hay không?

**Khung ví dụ cho Arrange:**

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

DiscountCatalog discounts = mock(
    DiscountCatalog.class,
    withSettings().stubOnly()
);
PaymentGateway payment = mock(PaymentGateway.class);
ReceiptSender receipts = mock(ReceiptSender.class);

when(discounts.percentageFor("VIP")).thenReturn(20);

// Tạo SUT thật bằng chính ba dependency ở trên.
// Stub payment theo từng nhánh, gọi SUT rồi assert + verify
// trên payment/receipts. Không verify trên discounts.
~~~

Khung này chưa khai báo `DiscountCheckoutService` hoặc model kết quả; đó là phần người học cần hoàn thiện. Không viết một test chỉ gọi `discounts.percentageFor("VIP")` rồi assert `20`, vì như vậy chỉ đang tự kiểm tra stub do test khai báo.

## 17. Checklist trước khi bật `stubOnly`

- **Mục tiêu:** Mock này chỉ cấp giá trị/ngoại lệ để SUT chạy, hay test cần biết nó được gọi lúc nào?
- **Không verify:** Có chấp nhận rằng không thể `verify(...)`, `never()`, `verifyNoInteractions(...)`, `InOrder` hoặc capture tương tác trên chính mock ấy?
- **SUT thật:** Đang kiểm tra output của code nghiệp vụ, không chỉ giá trị do mock trả lại?
- **Ranh giới:** Các cổng có side effect quan trọng vẫn là mock thường để bảo vệ tương tác?
- **Giá trị default:** Lời gọi không khớp stub có thể trả `0`, `false` hoặc `null`; test có assert đủ mạnh không?
- **Matcher:** Có dùng đúng kiểu đối số, tránh matcher quá rộng che lỗi?
- **Fixture:** Mock được tạo lại cho test cần nó; không tái dùng state và stubbing qua nhiều kịch bản?
- **Strictness:** Có phân biệt `stubOnly` với `lenient` và strict stubbing policy, không dùng nó như cách giấu stub thừa?
- **Void:** Method void có thực sự chỉ cần “không gây tác động”, hay lời gọi gửi/lưu là hợp đồng phải verify?
- **Captor:** Nếu phải thu đối số thì đã chọn mock thường trên đúng dependency?
- **Spy/fake:** Có cần code thật hoặc state tự quản lý? `stubOnly` không thay thế spy/fake.
- **Integration:** Nếu mục tiêu là kiểm tra HTTP/DB/broker thật, có test riêng ở ranh giới adapter?
- **Khả năng đọc:** Một người mới đọc test có hiểu vì sao cổng này stub-only còn cổng kia cần verify?
- **Khả năng bảo trì:** Test có tránh khóa vào số lần gọi và thứ tự không thuộc hợp đồng?

**Tài liệu tra cứu:** [Mockito `MockSettings` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/MockSettings.html), [Mockito API `mock(...)` và `withSettings()`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), cùng [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/). Hãy đối chiếu với phiên bản Mockito/JUnit thực tế của dự án.

**Ghi nhớ:** `withSettings().stubOnly()` dành cho test double **chỉ cần cung cấp hành vi**: nó vẫn nhận stubbing và trả dữ liệu giả lập, nhưng **không ghi lịch sử invocation để verify/capture**. Dùng nó cho cổng đọc dữ liệu khi output của SUT là bằng chứng đủ; dùng **mock thường** cho các phụ thuộc cần xác minh đã gọi, chưa gọi hoặc đã nhận đúng payload. Lựa chọn đúng ranh giới giúp test Java rõ ý nghĩa, cô lập phụ thuộc hiệu quả và ít vỡ khi refactor.

