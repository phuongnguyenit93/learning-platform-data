# RETURNS_DEEP_STUBS và rủi ro gắn test với chuỗi lời gọi

Mockito thường được dùng để **thay một phụ thuộc ngoài bằng test double**. Ở dạng đơn giản, ta stub `when(repository.findById("C-42")).thenReturn(...)`, sau đó gọi **service thật** và assert kết quả. Nhưng một số thư viện có API dạng chuỗi:

```java
carrier.zones().forZone("HCM").quote(2).baseMinor();
```

Để stub mắt xích cuối, người viết test có thể phải tạo mock cho `ZoneCatalog`, `ZoneRate` và `CarrierQuote`, rồi nối từng mock với nhau. Mockito hỗ trợ **`RETURNS_DEEP_STUBS`** để tự tạo các mock trung gian, giúp đoạn Arrange ngắn:

```java
CarrierSdk carrier = mock(CarrierSdk.class, RETURNS_DEEP_STUBS);
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

Điểm đánh đổi: test nay **biết toàn bộ tuyến gọi nội bộ** của SDK. Nếu code production đổi từ `zones().forZone(...).quote(...)` sang một API khác nhưng vẫn trả giá vận chuyển chính xác, test có thể đỏ chỉ vì cấu trúc gọi method thay đổi. Vì vậy `RETURNS_DEEP_STUBS` là công cụ **tiện dùng nhưng cần hạn chế**, không phải lựa chọn mặc định cho mọi mock.

> Quy tắc cốt lõi: **deep stubbing giảm số dòng dựng mock, không giảm mức độ phụ thuộc vào cấu trúc của collaborator**. Trong unit test nghiệp vụ, hãy ưu tiên service thật, port ở ranh giới ngoài và assertion kết quả; chỉ dùng deep stubs khi có lý do rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `Answers.RETURNS_DEEP_STUBS` khác mock thông thường ra sao.
2. Tạo deep-stub mock bằng `mock(Type.class, RETURNS_DEEP_STUBS)` hoặc `@Mock(answer = Answers.RETURNS_DEEP_STUBS)`.
3. Stub lời gọi cuối của chuỗi method và hiểu hành vi của các mock trung gian.
4. Hiểu cơ chế **tái sử dụng mock trung gian** khi cùng invocation khớp và ảnh hưởng của argument matcher.
5. Phát hiện chỗ mà deep stub **không thể tạo hành vi nghiệp vụ thực**, chẳng hạn kết quả `String`, `Optional`, `long` hoặc các type không mock được.
6. Verify đúng điểm tương tác cần thiết và tránh khóa toàn bộ chuỗi method vào test.
7. So sánh deep stubs với việc tạo mock trung gian tường minh.
8. Nhận ra **Law of Demeter** và các dấu hiệu thiết kế “train wreck” khi service phải biết quá sâu về SDK.
9. Refactor sang **adapter + port + dependency injection** và dùng dữ liệu thật cho DTO/value object.
10. Phân biệt test đơn vị của service với contract/integration test của adapter SDK.

## 2. Vấn đề ban đầu: mock mặc định không tự tạo mọi mắt xích

Với một mock thông thường:

```java
CarrierSdk carrier = mock(CarrierSdk.class);

// zones() chưa stub, thường trả null ở RETURNS_DEFAULTS.
ZoneCatalog catalog = carrier.zones();
```

Nếu tiếp tục gọi:

```java
carrier.zones().forZone("HCM").quote(2).baseMinor();
```

thì `carrier.zones()` có thể trả `null` và đoạn code ném `NullPointerException` **trước khi** đến `baseMinor()`.

Điều này không nhất thiết là bug Mockito. Mock mặc định có **`RETURNS_DEFAULTS`**, trả phản hồi mặc định cho method chưa stub (ví dụ `0` cho số nguyên, `false` cho boolean, `null` cho nhiều reference, hoặc một số container rỗng theo loại return type/phiên bản).

Muốn gọi tiếp nhiều method trên mock thường, ta phải cấu hình **mỗi đối tượng trả về**.

## 3. API mẫu: SDK báo giá có bốn tầng

Giả sử một nhà vận chuyển cung cấp các interface:

```java
interface CarrierSdk {
    ZoneCatalog zones();
}

interface ZoneCatalog {
    ZoneRate forZone(String zone);
}

interface ZoneRate {
    CarrierQuote quote(int packages);
}

interface CarrierQuote {
    String currency();
    long baseMinor();
}
```

Một client dùng SDK:

```java
CarrierQuote quote = carrier.zones()
        .forZone("HCM")
        .quote(2);
long amount = quote.baseMinor();
String currency = quote.currency();
```

Với ứng dụng đang dùng đồng Việt Nam, `baseMinor()` của ví dụ được hiểu là **số đồng VND**. Trong sản phẩm đa tiền tệ, **không** được mặc định mọi loại tiền có cùng số chữ số thập phân; cần ranh giới dữ liệu tiền tệ rõ ràng.

### Sơ đồ chuỗi phụ thuộc

```mermaid
flowchart LR
    S["DeliveryFeeService"] --> A["CarrierSdk"]
    A --> B["ZoneCatalog"]
    B --> C["ZoneRate"]
    C --> D["CarrierQuote"]
    D --> E["currency / baseMinor"]
```

Đường đi này có thể phản ánh chính xác SDK bên ngoài, nhưng service nghiệp vụ **không nhất thiết phải biết cả bốn tầng**. Đó là một lựa chọn kiến trúc, không chỉ là vấn đề cú pháp Mockito.

## 4. Cách 1 — Dựng mock tường minh từng tầng

Không dùng deep stubs, một test có thể viết:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

CarrierSdk carrier = mock(CarrierSdk.class);
ZoneCatalog zones = mock(ZoneCatalog.class);
ZoneRate zoneRate = mock(ZoneRate.class);
CarrierQuote quote = mock(CarrierQuote.class);

when(carrier.zones()).thenReturn(zones);
when(zones.forZone("HCM")).thenReturn(zoneRate);
when(zoneRate.quote(2)).thenReturn(quote);
when(quote.currency()).thenReturn("VND");
when(quote.baseMinor()).thenReturn(20_000L);
```

**Ưu điểm:** mỗi collaborator hiện ra trực tiếp. Nếu muốn thay một mắt xích, xem mock riêng hoặc verify một lời gọi cụ thể, bạn biết object nào được dùng.

**Nhược điểm:** nhiều dòng Arrange, nhiều mock và sự ràng buộc vào chuỗi `zones → forZone → quote`.

Đây là trường hợp `RETURNS_DEEP_STUBS` có thể giảm boilerplate. Nhưng cần nhớ **cả cách tường minh và deep stubs đều đang biết cấu trúc chuỗi SDK**; cách thứ hai chỉ giấu bớt phần dựng mock.

## 5. Cách 2 — Tạo mock với RETURNS_DEEP_STUBS

`RETURNS_DEEP_STUBS` thuộc enum `org.mockito.Answers`. Có thể import tĩnh:

```java
import static org.mockito.Answers.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

CarrierSdk carrier =
        mock(CarrierSdk.class, RETURNS_DEEP_STUBS);

when(carrier.zones().forZone("HCM").quote(2).currency())
        .thenReturn("VND");
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

Khi đánh giá biểu thức trong `when(...)`:

1. `carrier.zones()` được gọi trên deep-stub mock.
2. Nếu return type là kiểu có thể mock, Mockito cung cấp một mock `ZoneCatalog`.
3. `forZone("HCM")` cung cấp một mock `ZoneRate` cho invocation khớp.
4. `quote(2)` cung cấp một mock `CarrierQuote` cho invocation khớp.
5. `currency()`/`baseMinor()` là phương thức cuối; giá trị cụ thể được stub bằng `thenReturn(...)`.

Điều này khiến setup trông như gọi một object thật, nhưng **các mắt xích trung gian chỉ là mock**, không phải dữ liệu SDK được truy xuất thực sự.

### Dạng @Mock trên JUnit Jupiter

```java
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(MockitoExtension.class)
class CarrierDeepStubTest {
    @Mock(answer = Answers.RETURNS_DEEP_STUBS)
    CarrierSdk carrier;
}
```

**Lưu ý:** `@Mock(answer = ...)` là annotation của Mockito, không tự thay một Spring bean. Với bài unit test thuần, hãy tạo service thật rồi inject field mock này qua constructor.

## 6. Service nghiệp vụ dùng trực tiếp chuỗi SDK

Để thấy vì sao deep stubs vừa tiện vừa dễ làm test mong manh, ta viết một service có trách nhiệm tính phụ phí xử lý theo số kiện.

```java
record DeliveryFee(
        String zone,
        int packages,
        long totalVnd) {
}

final class LegacyDeliveryFeeService {
    private final CarrierSdk carrier;

    LegacyDeliveryFeeService(CarrierSdk carrier) {
        this.carrier = java.util.Objects.requireNonNull(carrier);
    }

    DeliveryFee calculate(String zone, int packages) {
        if (zone == null || zone.isBlank() || packages <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu tính phí không hợp lệ");
        }

        CarrierQuote quote =
                carrier.zones().forZone(zone).quote(packages);

        if (quote == null || !"VND".equals(quote.currency())) {
            throw new IllegalStateException(
                    "Báo giá không phải VND");
        }

        long base = quote.baseMinor();
        if (base < 0) {
            throw new IllegalStateException(
                    "Giá cơ bản không hợp lệ");
        }

        long handling =
                Math.multiplyExact(1_000L, packages);
        long total = Math.addExact(base, handling);

        return new DeliveryFee(zone, packages, total);
    }
}
```

**Hợp đồng của service minh họa:**

- Từ chối vùng rỗng/số kiện không dương **trước khi gọi carrier**.
- Đòi báo giá VND, giá cơ bản không âm.
- Tổng phí = giá từ carrier + 1.000 VND × số kiện; dùng phép toán có kiểm tra tràn số.
- Trả một `DeliveryFee` thật, không cần mock record này.

`LegacyDeliveryFeeService` được gọi là “legacy” vì nó trực tiếp biết chuỗi method của SDK, **không phải** vì phép tính đang sai.

## 7. JUnit 5 + Mockito: kịch bản thành công bằng deep stubs

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class LegacyDeliveryFeeDeepStubTest {

    @Mock(answer = Answers.RETURNS_DEEP_STUBS)
    CarrierSdk carrier;

    @Test
    void baoGiaThanhCongTinhThemPhiXuLy() {
        when(carrier.zones().forZone("HCM").quote(2).currency())
                .thenReturn("VND");
        when(carrier.zones().forZone("HCM").quote(2).baseMinor())
                .thenReturn(20_000L);

        LegacyDeliveryFeeService service =
                new LegacyDeliveryFeeService(carrier);

        DeliveryFee actual = service.calculate("HCM", 2);

        assertEquals(
                new DeliveryFee("HCM", 2, 22_000L),
                actual);

        // Chỉ minh họa verify lời gọi cuối của một chain:
        verify(carrier.zones().forZone("HCM").quote(2))
                .baseMinor();
    }
}
```

Kết quả là **22.000 VND**: base 20.000 + handling 2 × 1.000.

Chú ý thứ tự thao tác:

1. Hai stubbing cho `currency()` và `baseMinor()` dùng **cùng chuỗi có đối số giống nhau**.
2. Service thật gọi chuỗi đó để lấy báo giá.
3. Mockito sử dụng các mock trung gian đã gắn cho invocation khớp, vì vậy cả hai stubbing áp dụng trên cùng nhánh.
4. `assertEquals(...)` kiểm tra phép tính thật của service.
5. `verify(...)` ở cuối là ví dụ kỹ thuật; trong bài test nghiệp vụ thông thường, **assert kết quả và kiểm tra request ở một port cấp cao** sẽ ổn định hơn.

**Giới hạn:** test trên **không** chứng minh carrier SDK thật tìm zone, tính bảng giá hay trả đơn vị tiền chính xác. Các method đều được mô phỏng.

## 8. Deep stubs tái sử dụng mock trung gian khi invocation khớp

Một hiểu nhầm là mỗi lần gọi `carrier.zones()`, Mockito luôn tạo **một mock hoàn toàn mới**. Với `RETURNS_DEEP_STUBS`, những lời gọi được hệ thống coi là **cùng invocation** có thể trả lại mock trung gian đã gắn, để các chuỗi stubbing hoạt động nhất quán.

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Answers.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;

CarrierSdk carrier =
        mock(CarrierSdk.class, RETURNS_DEEP_STUBS);

ZoneCatalog firstCatalog = carrier.zones();
ZoneCatalog secondCatalog = carrier.zones();

assertSame(firstCatalog, secondCatalog);

ZoneRate hcm1 = carrier.zones().forZone("HCM");
ZoneRate hcm2 = carrier.zones().forZone("HCM");
ZoneRate hanoi = carrier.zones().forZone("HN");

assertSame(hcm1, hcm2);
assertNotSame(hcm1, hanoi);
```

Ở đây `ZoneRate` là kiểu có thể mock, và `forZone("HCM")` khác `forZone("HN")` theo đối số, nên các nhánh riêng có thể được tạo. Điều này giải thích vì sao stubbing cho “HCM” **không tự áp dụng** cho “HN”.

### Nhưng matcher có thể mở rộng phạm vi khớp

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.anyInt;

when(carrier.zones()
        .forZone(anyString())
        .quote(anyInt())
        .baseMinor()).thenReturn(10_000L);
```

Một stubbing kiểu này có thể áp dụng cho **nhiều lời gọi được matcher chấp nhận**. Hãy cân nhắc nếu test cần phát hiện SUT gửi sai zone/số kiện. Matcher rộng có thể khiến test xanh trong khi request gửi tới SDK sai.

Không được suy rằng mọi lần dùng matcher đều cho đúng một instance mock trung gian; cơ chế tái sử dụng phụ thuộc các invocation/stubbing thực tế. Với test nghiệp vụ, hãy kiểm tra **đối số thực sự truyền ra** thay vì dựa vào identity của deep-stub mock.

## 9. Cách stubbing sâu có thể che lỗi tham số

Giả sử SUT được kỳ vọng gọi `forZone("HCM").quote(2)` nhưng có bug gọi:

```java
carrier.zones().forZone("HN").quote(2);
```

Nếu test chỉ dùng:

```java
when(carrier.zones()
        .forZone(anyString())
        .quote(anyInt())
        .baseMinor()).thenReturn(20_000L);
```

thì cùng phản hồi có thể áp dụng cho cả zone sai.

Cách có chủ đích hơn:

```java
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

và test:

```java
assertEquals(
        new DeliveryFee("HCM", 2, 22_000L),
        service.calculate("HCM", 2));
```

Nếu còn cần currency, hãy stub `currency()` tương ứng. Với test thuần logic, **truyền request cụ thể + assert đầu ra cụ thể** tốt hơn stubbing quá rộng.

Tuy nhiên, cách này vẫn khóa test vào method chain của SDK. Mục 16 trở đi sẽ chỉ ra cách bảo vệ input quan trọng **mà không phải biết `zones().forZone().quote()`** trong test service.

## 10. Kiểm tra dữ liệu sai và nhánh exception với deep stub

Một deep-stub mock vẫn là mock. Ta có thể dùng nó để kiểm tra validation **không chạm dependency** khi đầu vào sai:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void zoneRongBiTuChoiTruocKhiGoiCarrier() {
    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalArgumentException.class,
            () -> service.calculate(" ", 2));

    verifyNoInteractions(carrier);
}
```

Đoạn `@Test` này được đặt trong lớp test có field `carrier` ở mục 7. Vì không có stubbing trong `@BeforeEach`, test invalid input không bị tạo stubbing thừa.

### Khi currency không được hỗ trợ

```java
@Test
void currencyKhacVndBiTuChoi() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("USD");

    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalStateException.class,
            () -> service.calculate("HCM", 2));
}
```

Không stub `baseMinor()` ở test này: service từ chối ngay sau khi đọc currency. Đừng đặt mọi stubbing vào `@BeforeEach` và buộc các nhánh không dùng tới chúng.

### Khi giá cơ bản âm

```java
@Test
void baseAmBiTuChoi() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("VND");
    when(carrier.zones().forZone("HCM").quote(2).baseMinor())
            .thenReturn(-1L);

    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalStateException.class,
            () -> service.calculate("HCM", 2));
}
```

Ở đây chúng ta vẫn **chạy service thật** và kiểm chứng nhánh validation nghiệp vụ; deep stub chỉ thay nguồn dữ liệu.

## 11. Điểm cần hiểu: deep stub không tự tạo business value đúng

`RETURNS_DEEP_STUBS` chỉ tự tạo mock **khi cần và khi kiểu trả về có thể được mock**. Nó không biết số tiền vận chuyển hợp lệ là bao nhiêu hay currency nào được chấp nhận.

Nếu không stub:

```java
long base =
        carrier.zones().forZone("HCM").quote(2).baseMinor();
```

`base` thường là **`0L`**, vì `baseMinor()` trả `long` primitive. Đó **không** phải báo giá thực.

Tương tự, nếu không stub:

```java
String currency =
        carrier.zones().forZone("HCM").quote(2).currency();
```

`currency` thường là **`null`**. Mockito không tự sinh ra một chuỗi `"VND"` phù hợp nghiệp vụ.

Một test chỉ:

```java
assertTrue(service.calculate("HCM", 2).totalVnd() > 0);
```

có thể **xanh sai** nếu test vô tình chỉ stub currency, còn `baseMinor()` bằng `0L`, vì handling fee đã làm tổng dương. Đây là false positive do assertion quá yếu, **không phải** dấu hiệu deep stub đã tạo giá đúng.

**Cách phòng tránh:** stub đúng dữ liệu nghiệp vụ cần thiết và assert **giá trị đầu ra cụ thể**, không chỉ kiểm tra khác `null` hoặc lớn hơn 0.

## 12. Chuỗi trả về Optional, String và những kiểu không phù hợp

Deep stubbing **không có nghĩa** rằng mọi method của mọi return type đều tự chạy được:

```java
// Giả định có method optionalQuote() trả Optional<CarrierQuote>.
// Không được mặc định chuỗi dưới đây có object:
client.optionalQuote().orElseThrow().baseMinor();
```

Nếu `optionalQuote()` chưa stub, mock maker/default answer có thể trả `Optional.empty()` cho return type này; `orElseThrow()` sẽ ném exception trước khi tới `baseMinor()`. Nên tạo **Optional chứa dữ liệu thật hoặc mock chủ đích**:

```java
CarrierQuote quote = mock(CarrierQuote.class);
when(quote.baseMinor()).thenReturn(20_000L);
when(client.optionalQuote())
        .thenReturn(java.util.Optional.of(quote));
```

`client` là một interface giả định khác có `optionalQuote()` trả `Optional<CarrierQuote>`; đây là **snippet minh họa về wrapper**, không thuộc `CarrierSdk` ở mục 3.

Tương tự, kết quả `String`, primitive, enum và value object có ý nghĩa nghiệp vụ **không nên** bị xem như các mắt xích vô tận của deep stubs. Với một số final type, khả năng mock còn phụ thuộc mock maker và môi trường; đừng thiết kế test dựa vào giả định Mockito sẽ mock thành công mọi object.

**Quy tắc:** deep stub giúp đi qua **các return type mockable**, không tạo một graph dữ liệu production đúng về domain.

## 13. Deep stubs và generic return type

Java có cơ chế *type erasure*. Mockito có thể dùng thông tin generic có sẵn khi tạo deep stubs cho chuỗi method, nhưng vẫn có giới hạn với raw type, wildcard hoặc type không mockable.

Ví dụ:

```java
interface ResultPort<T> {
    T value();
}

interface InvoiceViewPort {
    String invoiceNumber();
}

interface InvoiceApi {
    ResultPort<InvoiceViewPort> invoice();
}
```

Với type generic rõ ràng:

```java
InvoiceApi api = mock(InvoiceApi.class, RETURNS_DEEP_STUBS);

when(api.invoice().value().invoiceNumber())
        .thenReturn("INV-42");

assertEquals("INV-42",
        api.invoice().value().invoiceNumber());
```

Mockito có thể khai thác chữ ký `ResultPort<InvoiceViewPort>` để tạo mock của `InvoiceViewPort` ở mắt xích `value()`.

Nhưng nếu API dùng raw type `ResultPort`, compiler có thể chỉ biết `value()` trả `Object`; câu lệnh `api.invoice().value().invoiceNumber()` sẽ **không compile** nếu kiểu tĩnh của `value()` là `Object`. Deep stubs không thay thế hệ thống type của Java.

**Lưu ý về mục tiêu test:** ví dụ này chỉ minh họa Mockito xử lý generics. Trong unit test nghiệp vụ, một `InvoiceView` record thật thường dễ hiểu hơn một chuỗi mock lấy invoice number.

## 14. Verification trên chuỗi: chỉ nên kiểm tra điểm có ý nghĩa

Mockito hỗ trợ verify lời gọi cuối trên deep-stub mock được trả về từ chuỗi:

```java
CarrierQuote quote =
        carrier.zones().forZone("HCM").quote(2);

verify(quote).baseMinor();
```

hoặc:

```java
verify(carrier.zones().forZone("HCM").quote(2))
        .baseMinor();
```

Hai cách trên đều minh họa kiểm tra `baseMinor()` **trên mock `CarrierQuote` được trả về**. Cần chạy service ở bước Act trước khi verify; nếu test chưa gọi service thì verification sẽ không có interaction cần thiết.

### Vì sao không verify từng link như một hợp đồng?

Giả sử bạn verify:

```java
verify(carrier).zones();
verify(carrier.zones()).forZone("HCM");
verify(carrier.zones().forZone("HCM")).quote(2);
verify(carrier.zones().forZone("HCM").quote(2))
        .baseMinor();
```

Những dòng này **không nên được xem là khuôn mẫu**. Việc dựng stubbing và truy xuất mock trung gian cũng tạo ra các lời gọi qua chain; việc verify nhiều tầng dễ gặp đếm tương tác khó hiểu, đồng thời khóa test vào cấu trúc SDK chi tiết. Deep stubbing được thiết kế chủ yếu để **stub chuỗi** và có thể verify **lời gọi cuối trên mock tương ứng**, không phải để tái hiện một bản đồ toàn bộ method nội bộ.

Đối với test service, thường tốt hơn:

- Assert `DeliveryFee` cuối cùng.
- Nếu cần bảo vệ request, verify `CarrierRatePort.rate("HCM", 2)` sau refactor.
- Chỉ verify method sâu của SDK trong **test adapter**, nơi chính mapping chain là trách nhiệm cần kiểm tra.

## 15. Rủi ro chính: test phụ thuộc chuỗi lời gọi thay vì hợp đồng

Giả sử phiên bản mới của SDK thêm method `pricing()`:

```java
// SDK cũ
carrier.zones().forZone("HCM").quote(2).baseMinor();

// SDK mới (giả định)
carrier.pricing().estimate("HCM", 2).baseMinor();
```

Nếu kết quả nghiệp vụ vẫn là giá cơ bản 20.000 VND, test `DeliveryFeeService` **không nên thất bại chỉ vì adapter gọi SDK theo cách khác**.

Nhưng khi test service đang stub:

```java
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

nó trở nên phụ thuộc trực tiếp vào đường gọi cũ. Sau refactor, stubbing không còn khớp (hoặc source không compile nếu API bị xóa), và test đỏ dù thuật toán cộng handling fee vẫn đúng.

**Đây là rủi ro test dễ vỡ khi refactor**: test mô tả **cách service truy cập bên trong SDK**, thay vì chỉ mô tả **đầu vào/đầu ra hợp đồng mà service cần**.

### Liên hệ Law of Demeter

Một method business như `calculate(...)` phải biết `carrier.zones().forZone().quote()` là dấu hiệu nó **nói chuyện với object của object của object**. Không phải mọi chain đều xấu — fluent API được thiết kế có chủ đích có thể hợp lý — nhưng sự phụ thuộc sâu vào cấu trúc collaborator thường khiến code khó đổi SDK và khó test.

## 16. Refactor: thay chuỗi SDK bằng port nghiệp vụ

Một interface ở ranh giới ngoài có thể che cấu trúc bên trong SDK:

```java
record BaseRate(long amountMinor, String currency) {
}

interface CarrierRatePort {
    BaseRate rateFor(String zone, int packages);
}
```

Service nghiệp vụ mới:

```java
import java.util.Objects;

final class DeliveryFeeService {
    private final CarrierRatePort rates;

    DeliveryFeeService(CarrierRatePort rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    DeliveryFee calculate(String zone, int packages) {
        if (zone == null || zone.isBlank() || packages <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu tính phí không hợp lệ");
        }

        BaseRate rate = rates.rateFor(zone, packages);
        if (rate == null || !"VND".equals(rate.currency())) {
            throw new IllegalStateException(
                    "Báo giá không phải VND");
        }
        if (rate.amountMinor() < 0) {
            throw new IllegalStateException(
                    "Giá cơ bản không hợp lệ");
        }

        long handling = Math.multiplyExact(1_000L, packages);
        long total = Math.addExact(
                rate.amountMinor(), handling);

        return new DeliveryFee(zone, packages, total);
    }
}
```

Service chỉ biết **“lấy giá cơ bản theo zone và số kiện”**. Nó không phải biết `zones()`, `forZone()` hay `quote()`.

### Đúng ranh giới để dùng Mockito

`CarrierRatePort` là dependency dễ mock:

```java
CarrierRatePort rates = mock(CarrierRatePort.class);
when(rates.rateFor("HCM", 2))
        .thenReturn(new BaseRate(20_000L, "VND"));

DeliveryFeeService service = new DeliveryFeeService(rates);

assertEquals(
        new DeliveryFee("HCM", 2, 22_000L),
        service.calculate("HCM", 2));

verify(rates).rateFor("HCM", 2);
```

Không cần deep stub, không cần mock `ZoneCatalog` hoặc `CarrierQuote`. `BaseRate` và `DeliveryFee` là dữ liệu thật: test đọc được ngay nội dung nghiệp vụ.

## 17. JUnit Jupiter + MockitoExtension cho service sau refactor

Đây là một bộ test ngắn nhưng bảo vệ các nhánh quan trọng:

```java
import org.junit.jupiter.api.BeforeEach;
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
class DeliveryFeeServiceTest {
    @Mock CarrierRatePort rates;
    DeliveryFeeService service;

    @BeforeEach
    void setUp() {
        service = new DeliveryFeeService(rates);
    }

    @Test
    void tinhDungPhiVanChuyen() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(20_000L, "VND"));

        DeliveryFee actual = service.calculate("HCM", 2);

        assertEquals(
                new DeliveryFee("HCM", 2, 22_000L),
                actual);
        verify(rates).rateFor("HCM", 2);
    }

    @Test
    void inputSaiKhongTraCuuCarrier() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculate("", 2));

        verifyNoInteractions(rates);
    }

    @Test
    void currencySaiThiBiTuChoi() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(20_000L, "USD"));

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }

    @Test
    void giaAmThiBiTuChoi() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(-1L, "VND"));

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }

    @Test
    void ratePortTraNullThiFailFast() {
        when(rates.rateFor("HCM", 2)).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }
}
```

Bộ test này kiểm tra **business behavior** mà không cần chuỗi method của SDK. Nếu một phiên bản SDK đổi tên `forZone` hoặc thêm cấp object, chỉ adapter có thể cần sửa; unit test `DeliveryFeeService` vẫn có cơ hội giữ nguyên.

**Điểm quan trọng:** Mockito vẫn được dùng để mô phỏng ranh giới ngoài, nhưng test mock **một collaborator cấp 1** và dùng **record thật** cho dữ liệu.

## 18. Adapter: nơi chuỗi SDK nên nằm

Adapter production sẽ gói chuỗi gọi API:

```java
import java.util.Objects;

final class CarrierSdkRateAdapter implements CarrierRatePort {
    private final CarrierSdk carrier;

    CarrierSdkRateAdapter(CarrierSdk carrier) {
        this.carrier = Objects.requireNonNull(carrier);
    }

    @Override
    public BaseRate rateFor(String zone, int packages) {
        CarrierQuote quote = carrier.zones()
                .forZone(zone)
                .quote(packages);

        if (quote == null) {
            throw new IllegalStateException(
                    "SDK không trả báo giá");
        }
        return new BaseRate(
                quote.baseMinor(), quote.currency());
    }
}
```

**Vì sao adapter được phép biết chuỗi SDK?** Vì nhiệm vụ của nó chính là **chuyển API SDK thành `CarrierRatePort`**. Nếu nhà cung cấp đổi phương thức, adapter là lớp cần đổi.

Không nên hiểu refactor này bắt buộc phải có bốn mock trung gian trong mọi adapter test. Có thể dùng một stub HTTP, fake SDK client hoặc integration test với sandbox để kiểm tra giao tiếp thực tế. Điều quan trọng là **không để test nghiệp vụ service dính chặt vào SDK chain**.

### Unit test riêng cho adapter

Với adapter, việc kiểm tra đúng mapping chuỗi API là **hợp đồng của chính adapter**. Lúc này mock trung gian tường minh có thể thích hợp hơn deep stubs:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CarrierSdkRateAdapterTest {
    @Test
    void docBaoGiaTuChuoiSdk() {
        CarrierSdk carrier = mock(CarrierSdk.class);
        ZoneCatalog zones = mock(ZoneCatalog.class);
        ZoneRate zoneRate = mock(ZoneRate.class);
        CarrierQuote quote = mock(CarrierQuote.class);

        when(carrier.zones()).thenReturn(zones);
        when(zones.forZone("HCM")).thenReturn(zoneRate);
        when(zoneRate.quote(2)).thenReturn(quote);
        when(quote.currency()).thenReturn("VND");
        when(quote.baseMinor()).thenReturn(20_000L);

        CarrierRatePort adapter =
                new CarrierSdkRateAdapter(carrier);

        assertEquals(
                new BaseRate(20_000L, "VND"),
                adapter.rateFor("HCM", 2));

        verify(zones).forZone("HCM");
        verify(zoneRate).quote(2);
    }
}
```

Adapter test sẽ **có thể phải đổi** khi SDK đổi. Đó là phù hợp: chính adapter chịu trách nhiệm về việc gọi SDK.

Nhưng test này cũng chưa kiểm chứng serialization, authentication, timeout hoặc giá thật của PSP/carrier. Các hành vi phụ thuộc hạ tầng cần **contract/integration test** với API thật hoặc môi trường giả lập có kiểm soát.

## 19. Khi nào deep stubs có thể là lựa chọn thực dụng?

Không phải lúc nào cũng có quyền sửa code production. Có những trường hợp:

- Một SDK bên thứ ba có API deeply fluent và không thể thay đổi chữ ký.
- Test **characterization** cho legacy code cần có nhanh trước một đợt refactor.
- Test adapter vốn **chịu trách nhiệm** đi qua chuỗi SDK đó.
- Chuỗi rất ổn định, ít mắt xích, và deep stubs khiến fixture rõ ràng hơn dựng nhiều mock.
- Một test kiểm tra thao tác cụ thể trên client mà **bản thân chuỗi gọi là hợp đồng** của adapter.

Khi dùng, hãy đặt các giới hạn:

1. Dùng trong **test adapter** hoặc test legacy có chủ đích, không lan sâu vào mọi test nghiệp vụ.
2. Giữ chain ngắn và dễ đọc; tách biến trung gian nếu phải cuộn ngang nhiều lần.
3. Stub **đủ business value cụ thể**; không dựa vào mặc định `0`/`null`.
4. Assert output/exception trước, verify đúng điểm có ý nghĩa.
5. Không xem `RETURNS_DEEP_STUBS` là cách sửa cho thiết kế có quá nhiều dependency ẩn.
6. Xem đây là bước chuyển tiếp khi có kế hoạch tách adapter/port.

**Cân bằng:** deep stubs có thể là lựa chọn thực dụng khi bạn không sở hữu SDK hoặc cần ổn định test giai đoạn đầu. Nó trở thành vấn đề khi người viết test **không còn phân biệt unit test của service với test mapping của SDK**.

## 20. So sánh ba chiến lược mock cùng một API

| Tiêu chí | Mock từng tầng | `RETURNS_DEEP_STUBS` | Adapter + port cấp 1 |
| --- | --- | --- | --- |
| Số mock được dựng tường minh | Nhiều | Ít | Thường một mock |
| Số mắt xích SDK mà test service phải biết | Nhiều | **Vẫn nhiều** | **Không** |
| Stub riêng từng tầng | Rõ ràng | Tự động | Không cần |
| Bảo vệ mapping API SDK | Có, ở mức mock | Có, ở mức mock | Ở test adapter riêng |
| Bảo vệ business logic | Có nhưng fixture phức tạp | Có nhưng coupling cao | Thường **rõ nhất** |
| Dễ thay SDK mà giữ test service | Thấp | Thấp | Cao nếu hợp đồng port giữ nguyên |
| Rủi ro default value ẩn | Có | **Dễ bị che hơn** | Giảm khi dùng record thật |
| Phù hợp legacy không sửa được | Có | **Thực dụng khi chain dài** | Cần refactor |
| Mức bảo trì lâu dài | Tùy bối cảnh | Cẩn trọng | Thường tốt hơn |

**Điều cần nhìn:** dù deep stubbing giảm bớt boilerplate, nó **không thay đổi ranh giới kiến trúc**. Một API sâu vẫn là một API sâu.

## 21. RETURNS_DEEP_STUBS và các Answer khác

Mockito có nhiều default answer, mỗi loại giải một vấn đề:

| Default answer | Ý tưởng chính | Không nên nhầm với |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Giá trị mặc định cho lời gọi chưa stub | Tự điều hướng chuỗi object nhiều tầng |
| `RETURNS_DEEP_STUBS` | Tạo mock trung gian khi return type có thể mock, cho phép stubbing chain | Dựng dữ liệu nghiệp vụ thật hoặc tự hiểu SDK |
| `CALLS_REAL_METHODS` | Mặc định chạy implementation thật nơi có thể | Deep stubs; có thể có side effects/state chưa khởi tạo |
| `RETURNS_SELF` | Trả lại chính mock khi return type phù hợp, tiện cho một số builder API | Một mock mới cho mỗi cấp API |
| `RETURNS_SMART_NULLS` | Cung cấp phản hồi gợi ý lỗi tốt hơn ở một số kiểu reference | Deep stubs hoặc non-null domain data |

### Builder fluent có thể không cần deep stubs

Giả sử:

```java
interface RequestBuilder {
    RequestBuilder withZone(String zone);
    RequestBuilder withPackages(int packages);
    String build();
}
```

Với builder trả lại **cùng kiểu interface**, `RETURNS_SELF` có thể là một lựa chọn thích hợp để giữ chuỗi gọi trên **một mock**:

```java
import static org.mockito.Answers.RETURNS_SELF;

RequestBuilder builder =
        mock(RequestBuilder.class, RETURNS_SELF);
when(builder.build()).thenReturn("ready");

assertEquals("ready",
        builder.withZone("HCM").withPackages(2).build());
```

`RETURNS_SELF` không tạo ra những object `ZoneCatalog` hay `ZoneRate` khác nhau. Nó chỉ phù hợp nếu kiểu trả về tương thích với mock đang dùng. Việc `RETURNS_SELF` hay deep stubs đúng hơn phụ thuộc **ngữ nghĩa API** chứ không phải chuỗi trông dài bao nhiêu.

## 22. Dấu hiệu test đang quá phụ thuộc triển khai

Một test deep-stub đáng xem lại nếu:

- Một thay đổi tên method trong SDK khiến **hàng chục test service** đỏ.
- Test phải stub `client.a().b().c().d().e().value()` chỉ để tính một phép cộng nghiệp vụ.
- Nhiều test lặp cùng chain trong `@BeforeEach` dù mỗi test chỉ dùng một nhánh.
- Nhiều lời gọi `verify(...)` kiểm tra toàn bộ path, không có assertion trên kết quả cuối.
- Có nhiều `any()` làm test bỏ qua các đối số có giá trị nghiệp vụ.
- Object trả về là DTO nhưng bị mock toàn bộ thay vì tạo record/value object thật.
- Khi test fail, người sửa phải hiểu cơ chế caching và identity của mock trung gian thay vì nhìn hợp đồng.
- Một refactor vô hại của SDK adapter làm test logic nghiệp vụ phải sửa nhiều nơi.

### Không biến “bao nhiêu mock” thành mục tiêu duy nhất

Một test có hai mock nhưng kiểm tra logic thật rõ ràng **tốt hơn** test có một deep mock nhưng 12 lời gọi nối tiếp. Mức độ coupling nên được đo bằng:

1. Test biết bao nhiêu chi tiết triển khai ngoài hợp đồng?
2. Test sẽ thất bại trước **bug nghiệp vụ** nào?
3. Test có tiếp tục xanh khi implementation đổi nhưng behavior giữ nguyên không?
4. Các tác dụng phụ ngoài có được cô lập đúng ranh giới không?

Đây là cách đánh giá test thực chất hơn đếm số dòng `when(...)`.

## 23. STRICT_STUBS và cấu hình deep stubs

`MockitoExtension` thường dùng `Strictness.STRICT_STUBS`. Điều này cũng ảnh hưởng khi dùng deep stubs.

Ví dụ không nên làm trong `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("VND");
    when(carrier.zones().forZone("HCM").quote(2).baseMinor())
            .thenReturn(20_000L);
}
```

Một test chỉ gọi `service.calculate("", 2)` sẽ bị chặn ở validation **trước khi gọi SDK**; hai stubbing trên không được dùng, nên có thể gây `UnnecessaryStubbingException`.

**Cách tốt:** chỉ tạo SUT trong `@BeforeEach` (nếu cần), còn stubbing của chuỗi đặt ở đúng test sử dụng. Điều này giảm coupling giữa các test và giúp strict stubbing phát hiện fixture thừa.

Nếu Mockito báo `PotentialStubbingProblem` hoặc kết quả mặc định bất ngờ:

1. Kiểm tra **đối số tại từng mắt xích**.
2. Kiểm tra các stubbing có thực sự áp dụng lên **cùng mock trung gian** hay không.
3. Kiểm tra return type cuối có thể mock/stub hay không.
4. Tránh đổi mọi literal thành `anyString()`/`anyInt()` chỉ để làm test xanh.

`lenient()` là ngoại lệ có chủ đích cho một stubbing thực sự cần chia sẻ, không phải công tắc tắt cảnh báo cho cả lớp vì có nhiều deep stubs không dùng.

## 24. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NullPointerException` tại `carrier.zones().forZone(...)` | Mock thường trả `null` ở mắt xích chưa stub | Stub trung gian tường minh, hoặc cân nhắc deep stub ở đúng chỗ |
| Deep stub vẫn trả `null` ở method cuối | `String`/reference cuối chưa được stub; có kiểu không phù hợp | Stub business value rõ hoặc dùng DTO thật |
| Base amount bất ngờ bằng `0` | Method primitive chưa được stub | Assert giá trị chính xác; tránh dựa vào default |
| Stubbing chain không khớp khi đổi zone | Mỗi invocation với đối số khác có nhánh khác | Xem đối số thực, sửa bug hoặc thiết kế matcher đúng |
| Test xanh dù zone sai | Dùng `anyString()` quá rộng | Verify input cấp port hoặc dùng literal quan trọng |
| `UnnecessaryStubbingException` | Dựng nhiều chain dùng chung trong `@BeforeEach` | Stub theo từng test |
| `WrongTypeOfReturnValue` hoặc lỗi kiểu | Trả nhầm kiểu từ `thenReturn(...)`, raw/generic API | Kiểm tra chữ ký return type và kiểu dữ liệu |
| Cannot mock type | Return type/setting/mock maker không hỗ trợ trong môi trường | Dùng value object thật hoặc adapter, kiểm tra nguyên nhân |
| Test đỏ khi SDK thêm một method mới | Service test khóa toàn bộ chain SDK | Tách `CarrierRatePort`/adapter |
| Verify số lần gọi trung gian khó hiểu | Chuỗi được đánh giá lúc stubbing/verification | Verify lời gọi cuối có ý nghĩa hoặc port cấp 1 |
| Stub `Optional` như một object sâu | Wrapper thường không có dữ liệu thật để điều hướng | Stub `Optional.of(value)`/`Optional.empty()` tường minh |
| Test chỉ có `verify`, không assert total | Không bảo vệ phép tính nghiệp vụ | Assert `DeliveryFee` cụ thể |
| Test có rất nhiều mock dù dùng deep stubs | Cấu trúc API quá sâu hoặc nhiều collaborator | Xem lại service boundary và dependency injection |
| Deep stub trên spy / CALLS_REAL_METHODS gây bất ngờ | Trộn nhiều chiến lược thực thi trên cùng object | Chọn mock/spy theo mục đích, giảm cấu hình phức tạp |

**Khi debug:** kiểm tra xem test đang thiếu **một giá trị nghiệp vụ**, đang stub **sai nhánh invocation**, hay đang kiểm tra **quá nhiều chi tiết SDK**. Ba nhóm nguyên nhân này cần cách sửa khác nhau.

## 25. Bài tập thực hành: hệ thống tra cứu sản phẩm

Giả sử SDK thương mại điện tử có API:

```java
interface CatalogSdk {
    ProductQuery products();
}

interface ProductQuery {
    ProductSelection bySku(String sku);
}

interface ProductSelection {
    ProductDetails details();
}

interface ProductDetails {
    String title();
    long priceVnd();
}
```

Service legacy dùng:

```java
record ProductCard(String sku, String title, long priceVnd) {}

final class LegacyProductCardService {
    private final CatalogSdk catalog;

    LegacyProductCardService(CatalogSdk catalog) {
        this.catalog = catalog;
    }

    ProductCard get(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        ProductDetails d =
                catalog.products().bySku(sku).details();
        if (d == null || d.title() == null
                || d.title().isBlank() || d.priceVnd() < 0) {
            throw new IllegalStateException("Product data không hợp lệ");
        }
        return new ProductCard(sku, d.title(), d.priceVnd());
    }
}
```

### Phần A — Mock từng tầng

1. Tạo bốn mock `CatalogSdk`, `ProductQuery`, `ProductSelection`, `ProductDetails`.
2. Nối ba lời gọi trung gian bằng `thenReturn(...)`.
3. Stub `title()` trả `"Notebook"` và `priceVnd()` trả `15_000L`.
4. Gọi `LegacyProductCardService.get("SKU-7")` và assert `new ProductCard("SKU-7", "Notebook", 15_000L)`.
5. Giải thích test cần biết bao nhiêu method của SDK.

### Phần B — RETURNS_DEEP_STUBS

1. Thay bốn mock bằng `CatalogSdk catalog = mock(CatalogSdk.class, RETURNS_DEEP_STUBS)`.
2. Stub hai chuỗi kết thúc tại `title()` và `priceVnd()`.
3. Chạy lại test thành công.
4. Thử chỉ stub `title()`, không stub `priceVnd()`. Dự đoán giá trị mặc định và vì sao assertion phải đủ chặt.
5. Thử `bySku("SKU-8")` với stubbing chỉ có cho `"SKU-7"`; phân tích lời gọi sai nhánh.
6. Dùng `verify(catalog.products().bySku("SKU-7").details()).priceVnd()` để minh họa verify mắt xích cuối, sau đó đánh giá vì sao không nên verify toàn bộ path trong test nghiệp vụ.

### Phần C — Refactor

Thiết kế:

```java
record ProductData(String title, long priceVnd) {}

interface ProductCatalogPort {
    ProductData findBySku(String sku);
}
```

1. Tạo `ProductCardService` nhận `ProductCatalogPort` qua constructor.
2. Cho test stub `findBySku("SKU-7")` trả `new ProductData("Notebook", 15_000L)`.
3. Assert cùng `ProductCard` như trước, không dùng deep stubs.
4. Tạo `CatalogSdkAdapter implements ProductCatalogPort` chịu trách nhiệm gọi chain của `CatalogSdk`.
5. Viết test adapter riêng hoặc contract test xác nhận cách mapping SDK.
6. Giả định SDK chuyển sang `catalog.search().product("SKU-7")`; chỉ ra test nào **phải đổi** và test nào **nên giữ nguyên**.

### Câu hỏi tự kiểm tra

- `RETURNS_DEEP_STUBS` giải quyết **boilerplate** hay **coupling kiến trúc**?
- Vì sao stubbing `carrier.zones().forZone("HCM")` không tự bảo đảm `forZone("HN")` có cùng phản hồi?
- Câu lệnh `when(client.a().b().c()).thenReturn(x)` có thực sự chạy implementation của `a`/`b` không?
- Deep stubs có tự chọn currency hợp lệ hoặc số tiền đúng không?
- Vì sao verify toàn bộ chuỗi có thể khiến test dễ vỡ?
- Khi nào `RETURNS_SELF` tốt hơn deep stubs cho builder?
- Vì sao `@Mock(answer = ...)` không đồng nghĩa với `@MockitoBean` trong Spring?
- Khi nào adapter test nên biết chuỗi SDK, còn service test không nên?

## 26. Checklist khi cân nhắc RETURNS_DEEP_STUBS

1. Tôi đang test **service nghiệp vụ** hay **adapter của SDK**?
2. Có thể inject một port như `CarrierRatePort` thay vì để SUT gọi chuỗi nhiều tầng không?
3. Chuỗi method có phải **hợp đồng đáng bảo vệ**, hay chỉ là chi tiết SDK?
4. Các return type trung gian có thật sự **mockable** không?
5. Có wrapper `Optional`/value object/primitive nào cần stub bằng **giá trị thật** không?
6. Các đối số quan trọng (zone, số kiện, amount, customer ID) có bị matcher quá rộng che mất không?
7. Kết quả cuối đã được assert đầy đủ, không chỉ kiểm tra `> 0` hoặc `!= null` chưa?
8. Có đang verify từng mắt xích không cần thiết không?
9. Mỗi test chỉ stub đúng nhánh, không tạo stubbing không dùng trong `@BeforeEach` chứ?
10. Test có thất bại khi **bug nghiệp vụ** xuất hiện không?
11. Test có tiếp tục xanh khi SDK adapter refactor nhưng hợp đồng port giữ nguyên không?
12. Có cần một **contract/integration test** để kiểm tra SDK thật thay vì tin tưởng mock không?
13. Nếu đang làm legacy, có kế hoạch thay chuỗi bằng adapter/port khi phù hợp không?

Một câu trả lời “không” ở những mục quan trọng là tín hiệu nên **giảm độ sâu của đối tượng mà test phải biết**, không phải tăng số matcher hoặc bật lenient.

## 27. Tổng kết

`RETURNS_DEEP_STUBS` giúp Mockito tự tạo những **mock trung gian** cho chuỗi method, để test có thể stub `when(client.a().b().c()).thenReturn(value)` mà không dựng từng mock bằng tay. Nó hữu ích trong một số test adapter, fluent API ổn định hoặc giai đoạn kiểm chứng legacy. Tuy nhiên, nó **không tạo dữ liệu nghiệp vụ đúng**, **không sửa coupling** và có thể khiến test lệ thuộc vào cấu trúc SDK.

Khi test một service thực hiện logic nghiệp vụ, lựa chọn bền vững thường là **service thật + mock dependency cấp 1 + value object thật**, còn adapter chịu trách nhiệm gọi chuỗi SDK và được kiểm tra riêng. Nhờ vậy, test thất bại khi **kết quả, validation hoặc tương tác quan trọng sai**, chứ không phải chỉ vì một provider đổi tên method ở giữa chuỗi.
