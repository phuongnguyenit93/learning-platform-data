# Quan sát lời gọi nội bộ và giới hạn theo cơ chế mocking

## 1. Vấn đề: spy có thấy lời gọi bên trong chính đối tượng không?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Những bài kiểm thử dùng `verify`, stubbing, argument matcher và `ArgumentCaptor` thường quan sát **tương tác giữa lớp đang kiểm thử với một phụ thuộc**. Khi học tới **Spy và mock một phần**, câu hỏi dễ xuất hiện là:

> Nếu gọi phương thức `checkout(...)` trên một spy, còn trong `checkout(...)` có lời gọi `calculateDiscount(...)` của chính đối tượng đó, liệu Mockito có ghi nhận lời gọi nội bộ hay không?

Câu trả lời có điều kiện: **với một lời gọi phương thức instance có thể được Mockito chặn trên chính spy, lời gọi nội bộ qua cơ chế dispatch của Java thường có thể được ghi nhận và verify**. Tuy nhiên, Mockito không phải bộ ghi vết mọi câu lệnh Java. Phương thức `private`, constructor, lời gọi `static`, thao tác trên object khác và một số cơ chế proxy hoặc mock maker có giới hạn riêng.

Điều quan trọng hơn là **có nên kiểm tra lời gọi nội bộ ấy hay không**. Đa số unit test nên ưu tiên **kết quả công khai và tương tác ở ranh giới nghiệp vụ**. Kiểm tra getter, helper hay thứ tự gọi phương thức nội bộ có thể khiến test hỏng sau một refactor hợp lệ.

Bài này giải quyết ba câu hỏi:

1. Mockito spy thực hiện phương thức thật và ghi nhận các lời gọi nội bộ bằng cơ chế nào?
2. Những lời gọi nào **có thể/không thể** được spy chặn, và vì sao `when(spy.method())` dễ gây tác dụng phụ?
3. Làm sao chọn phép verify **đúng hợp đồng**, tránh biến test thành bản sao cấu trúc implementation?

### Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt **real object**, **mock**, **stub**, **fake**, **spy** và **partial mock** trong một kịch bản Java.
- Tạo `spy(realObject)`, gọi phương thức thật, kiểm tra đầu ra và verify một lời gọi nội bộ được hỗ trợ.
- Giải thích sự khác nhau giữa `this.helper()`, `private helper`, `static utility` và lời gọi tới một collaborator khác.
- Chọn `doReturn(...).when(spy)...` thay vì `when(spy.method()).thenReturn(...)` khi không được phép chạy method thật lúc thiết lập stub.
- Nhận biết việc `spy(real)` thường tạo **bản sao trạng thái tại thời điểm tạo spy**, không đơn thuần chuyển tiếp mọi lời gọi về biến `real` ban đầu.
- Phân biệt spy thông thường với mock có `CALLS_REAL_METHODS` và mock ủy quyền `delegatesTo(...)`.
- Giải thích giới hạn theo mock maker, Java virtual dispatch, `private/final/static` và proxy Spring/AOP.
- Quyết định khi nào **không nên** verify phương thức nội bộ và cách tách phụ thuộc để kiểm thử ổn định hơn.

> Ví dụ dùng **Java 17+, JUnit Jupiter, Mockito**. Những ví dụ về Spring proxy chỉ là đối chiếu cơ chế, không yêu cầu chạy Spring context. Hỗ trợ can thiệp vào `final`/`static` tùy phiên bản Mockito, mock maker, JVM và cấu hình test; đừng suy diễn một hành vi chung cho mọi môi trường.

## 2. Spy, mock và partial mock khác nhau ở đâu?

**Mock thông thường** là một đối tượng test double có hành vi mặc định do Mockito cung cấp. Khi gọi một phương thức chưa stub, nó thường trả giá trị mặc định: `false`, `0`, `null` hoặc các giá trị rỗng đặc biệt tùy loại trả về và phiên bản. Nó ghi nhận tương tác để `verify`.

**Spy** được thiết lập từ một đối tượng thật hoặc được cấu hình gọi phương thức thật theo mặc định. Khi một lời gọi không bị override, spy thường **chạy implementation thật**, đồng thời Mockito có thể ghi nhận lời gọi. Đây là lý do spy có rủi ro cao hơn mock khi object thật có I/O, ghi trạng thái, gửi email hoặc ném ngoại lệ.

**Partial mock** là tên chỉ một phong cách: **một số phương thức chạy thật, một số phương thức bị stub/override**. Spy là một cách phổ biến để làm partial mocking, nhưng không phải cách duy nhất. Mockito cũng có `mock(SomeClass.class, CALLS_REAL_METHODS)`; cấu hình này khác việc đưa một instance đã khởi tạo vào `spy(...)`.

| Đối tượng | Phương thức chưa stub | Trạng thái ban đầu | Dùng khi |
| --- | --- | --- | --- |
| Real object | Chạy thật | Theo constructor và dữ liệu thật | Tốt nhất khi code độc lập, dễ dựng |
| Mock thông thường | Thường trả default answer, không chạy logic thật | Trạng thái mock, thường không chạy constructor thật | Cô lập một dependency |
| Stub | Trả lời đã định theo kịch bản | Tối thiểu | Cấp dữ liệu đầu vào cho test |
| Fake | Có implementation đơn giản, ví dụ kho trong memory | Do fake quản lý | Cần hành vi/trạng thái nhất quán |
| Spy | Chạy thật mặc định, ngoại trừ lời gọi đã stub | Thường bắt đầu từ bản sao trạng thái của object thật | Quan sát hoặc thay thế chọn lọc hành vi thật |
| `mock(..., CALLS_REAL_METHODS)` | Cố gọi method thật khi chưa stub | Không nhất thiết có trạng thái constructor của instance thật | Partial mock chủ đích, cần hiểu rủi ro khởi tạo |

**Đừng nhầm spy với “mock của mọi helper nội bộ”.** Spy không cho phép bạn tự do verify `private` method theo API Mockito chuẩn, và việc ghi nhận một lời gọi nội bộ cũng không đồng nghĩa lời gọi đó đáng kiểm tra.

## 3. Cơ chế Java: gọi trên spy và self-invocation

Java phân biệt lời gọi instance có **virtual dispatch** với những lời gọi không đi qua cùng cơ chế đó. Khi một phương thức thật đang chạy trên spy và gọi một phương thức instance có thể bị Mockito chặn **trên chính spy ấy**, lời gọi thứ hai có thể đi qua cơ chế interception và được ghi nhận.

Hình dung:

~~~java
class PriceCalculator {
    long total(long subtotalCents, int discountPercent) {
        long discount =
            calculateDiscount(subtotalCents, discountPercent);
        return subtotalCents - discount;
    }

    long calculateDiscount(long subtotalCents, int percent) {
        return Math.multiplyExact(subtotalCents, percent) / 100;
    }
}
~~~

Trong `total(...)`, lời gọi không ghi rõ receiver:

~~~java
calculateDiscount(subtotalCents, discountPercent);
~~~

về mặt ý nghĩa là lời gọi trên `this`:

~~~java
this.calculateDiscount(subtotalCents, discountPercent);
~~~

Khi `total(...)` được gọi **trên spy** và `calculateDiscount(...)` là phương thức mà Mockito có thể intercept, lời gọi nội bộ thường được ghi trong lịch sử tương tác của spy.

~~~mermaid
flowchart TD
    T["JUnit test"] --> S["spy(PriceCalculator)"]
    S --> A["total(...) chạy code thật"]
    A --> B["this.calculateDiscount(...)"]
    B --> I{"Lời gọi có thể được mock maker chặn?"}
    I -->|Có| M["Mockito intercept và ghi tương tác"]
    I -->|Không| R["Java chạy theo cơ chế riêng; không verify bằng spy thông thường"]
    M --> V["verify(spy).calculateDiscount(...)"]
~~~

**Giới hạn cần hiểu:**

- `this.helper()` chạy **trên chính spy** khác với `otherObject.helper()` chạy trên một object thật khác.
- Với `private helper`, trình biên dịch không cung cấp cùng khả năng override như một phương thức virtual thông thường; Mockito spy chuẩn không cho verify trực tiếp private method.
- Một lời gọi `static method` thuộc lớp, không thuộc instance spy. Mockito có tính năng mock static được quản lý theo scope trong môi trường hỗ trợ, nhưng đó **không phải** cơ chế `spy(instance)` thông thường.
- `final method` có thể được Mockito hiện đại chặn khi dùng mock maker hỗ trợ inline; không nên phát biểu rằng mọi final method luôn bị bỏ qua hay luôn được hỗ trợ ở mọi runtime.
- Các giới hạn của native method, package, module, security/JVM instrumentation có thể thay đổi theo phiên bản và môi trường.

### Quan sát khác với hợp đồng

Việc Mockito *có thể* ghi nhận `calculateDiscount(...)` chưa có nghĩa **người dùng quan tâm tới cách tính được chia thành mấy phương thức**. Trong ví dụ này, người dùng thường chỉ cần biết tổng tiền đúng. Nếu code được refactor để tính giảm giá bằng công thức trực tiếp, tổng vẫn đúng nhưng `verify(spy).calculateDiscount(...)` sẽ fail. Đây là test dễ vỡ.

## 4. Ví dụ xuyên suốt: CheckoutService thật và cổng ghi nhận thanh toán

Để thấy rõ khi nào cần spy và khi nào không, ta dùng một đối tượng dịch vụ thật. Nó tự tính giảm giá rồi gọi một phụ thuộc `ChargeRecorder` có tác dụng phụ.

Các kiểu ví dụ có thể đặt trong package `example.checkout`:

~~~java
package example.checkout;

record CheckoutRequest(
    String orderId,
    long subtotalCents,
    int discountPercent
) {}

record CheckoutResult(
    String orderId,
    long chargedCents
) {}

interface ChargeRecorder {
    void recordCharge(String orderId, long amountCents);
}
~~~

Lớp đang kiểm thử:

~~~java
package example.checkout;

class CheckoutService {
    private final ChargeRecorder recorder;

    CheckoutService(ChargeRecorder recorder) {
        this.recorder = recorder;
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.subtotalCents() <= 0
                || request.discountPercent() < 0
                || request.discountPercent() > 100) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        long discount = calculateDiscount(
            request.subtotalCents(),
            request.discountPercent()
        );
        long charged = Math.subtractExact(
            request.subtotalCents(), discount
        );

        recorder.recordCharge(request.orderId(), charged);

        return new CheckoutResult(
            request.orderId(), charged
        );
    }

    // Package-private, non-final: dễ minh họa virtual self-invocation.
    long calculateDiscount(long subtotalCents, int percent) {
        return Math.multiplyExact(subtotalCents, percent) / 100;
    }
}
~~~

Một đơn trị giá **10.000 cent** với mức giảm **10%** phải được ghi nhận thu **9.000 cent**.

**Phạm vi:** `ChargeRecorder` là cổng giả lập, không thực hiện giao dịch tiền thật. Việc dùng `Math.multiplyExact` làm phép tính có kiểm tra overflow; quy tắc làm tròn tiền tệ, thuế, hoàn tiền và idempotency cần mô hình riêng trong ứng dụng production.

Sơ đồ hai cách kiểm tra:

~~~mermaid
flowchart LR
    T["JUnit test"] --> C["CheckoutService thật / spy"]
    C --> H["calculateDiscount (nội bộ)"]
    C --> P["ChargeRecorder mock (ranh giới)"]
    T -.-> O["assert CheckoutResult"]
    T -.-> V["verify ChargeRecorder"]
    T -.-> Q["verify helper trên spy (tùy mục tiêu)"]
~~~

## 5. Test ưu tiên: không cần spy, chỉ kiểm tra hợp đồng

Trước tiên viết unit test đơn giản nhất, nơi `CheckoutService` là **đối tượng thật** còn phụ thuộc ghi nhận tiền là mock:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock ChargeRecorder recorder;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(recorder);
    }

    @Test
    void calculatesDiscountAndRecordsCorrectCharge() {
        CheckoutRequest request =
            new CheckoutRequest("ORD-1", 10_000L, 10);

        CheckoutResult result = service.checkout(request);

        assertEquals(
            new CheckoutResult("ORD-1", 9_000L),
            result
        );
        verify(recorder).recordCharge("ORD-1", 9_000L);
    }
}
~~~

Test đã bảo vệ hai điều:

1. **Kết quả công khai** của `checkout(...)` chứa mã đơn và số tiền đúng.
2. **Tác dụng phụ qua ranh giới** `ChargeRecorder` được yêu cầu với dữ liệu đúng.

Test **không quan tâm** discount được tính trong một helper, qua một factory, một record, hay inline trong `checkout`. Nếu nhóm refactor implementation mà giữ hợp đồng, test vẫn nên xanh.

**Đây là lựa chọn mặc định nên ưu tiên.** Chỉ đưa spy vào khi có một lý do riêng đáng bảo vệ hoặc cần kiểm soát hành vi thật khó thay thế trong code legacy.

## 6. Quan sát lời gọi nội bộ bằng spy

Với class `CheckoutService` ở mục 4, có thể tạo spy từ dịch vụ thật:

~~~java
@Test
void spyCanObserveSupportedSelfInvocation() {
    CheckoutService spied =
        spy(new CheckoutService(recorder));

    CheckoutRequest request =
        new CheckoutRequest("ORD-2", 10_000L, 10);

    CheckoutResult result = spied.checkout(request);

    assertEquals(9_000L, result.chargedCents());

    // Lời gọi discount xảy ra bên trong checkout(...)
    // và được gọi trên chính spy qua virtual dispatch.
    verify(spied).calculateDiscount(10_000L, 10);

    // Tương tác ngoài hệ thống vẫn được kiểm tra riêng.
    verify(recorder).recordCharge("ORD-2", 9_000L);
}
~~~

Đặt phương thức `@Test` này bên trong `CheckoutServiceTest` ở mục 5 để dùng cùng import và trường `recorder`. `CheckoutService` không có `private` modifier cho `calculateDiscount`; package test cùng `example.checkout` nên có thể gọi method trong `verify`.

Ở đây, `spied.checkout(request)` chạy method thật. Từ method thật, lời gọi đến `calculateDiscount(...)` được dispatch trên spy và có thể được Mockito ghi nhận. Sau bước Act, `verify(spied).calculateDiscount(...)` chỉ **đọc lịch sử tương tác**, không thực thi lại phép tính giảm giá.

Có thể xác minh lời gọi ngoài:

~~~java
verify(spied).checkout(request);
~~~

nhưng thường **không cần**: test đã chủ động gọi `spied.checkout(request)` trong bước Act, nên verify lại chính lời gọi ấy ít tạo giá trị. Verify nội bộ chỉ có ý nghĩa khi bạn thực sự cần ràng buộc luồng điều khiển theo một hợp đồng đặc biệt.

### Điều kiện để ví dụ hoạt động

- `spied` là **chính instance mà test gọi `checkout(...)`**.
- `checkout` gọi `calculateDiscount` trên `this`, không trên một instance mới khác.
- Phương thức được chặn thuộc loại Mockito có thể intercept trong runtime đang dùng.
- Test không thay thế method thật bằng stubbing chặn luôn lộ trình cần quan sát.

Nếu các điều kiện này thay đổi, không nên mặc định spy sẽ ghi được mọi call.

## 7. Vì sao verify phương thức nội bộ thường làm test mong manh?

Hãy giả sử nhóm refactor `CheckoutService`:

~~~java
CheckoutResult checkout(CheckoutRequest request) {
    // Validation giữ như trước.
    long discount = Math.multiplyExact(
        request.subtotalCents(),
        request.discountPercent()
    ) / 100;

    long charged = request.subtotalCents() - discount;
    recorder.recordCharge(request.orderId(), charged);
    return new CheckoutResult(request.orderId(), charged);
}
~~~

Đoạn minh họa chỉ thay phần tính toán sau validation; các phép kiểm tra đầu vào của implementation đầy đủ ở mục 4 vẫn được giữ.

Với input 10.000 cent và giảm 10%, kết quả vẫn **9.000 cent** và cổng ghi nhận tiền vẫn được gọi đúng. Test ở mục 5 vẫn pass. Nhưng test sau sẽ fail:

~~~java
verify(spied).calculateDiscount(10_000L, 10);
~~~

vì method helper không còn được gọi, dù **hành vi quan sát được không sai**.

Đây là ví dụ của **oververification**: test kiểm tra **cách triển khai** chứ không kiểm tra **hợp đồng**.

### Khi nào kiểm tra nội bộ có thể hợp lý?

Có một số tình huống ngoại lệ, cần cân nhắc cẩn thận:

- Một lớp legacy có quy trình gọi method được mô tả như **giao thức bắt buộc** và bạn chưa thể tách phụ thuộc.
- Bạn đang viết characterization test tạm thời trước refactor, muốn ghi nhận hành vi hiện có để đánh giá rủi ro thay đổi.
- Có yêu cầu **không được thực hiện thao tác tốn kém** nhiều lần, và tạm thời bạn chỉ có thể quan sát một method được hỗ trợ; về lâu dài nên chuyển kiểm tra sang cổng/counter thực sự đại diện chi phí.
- Bạn đang điều tra bug, cần hiểu một lời gọi self-invocation có thực sự xảy ra.

Ngay cả ở các tình huống đó, nên ghi rõ vì sao ràng buộc nội bộ là cần thiết. Sau khi refactor xong, hãy thay test tạm bằng assertion kết quả và tương tác tại ranh giới nếu có thể.

## 8. Bẫy lớn nhất: when(spy.method()) chạy method thật lúc stubbing

Với mock thuần, viết `when(mock.method()).thenReturn(value)` thường an toàn vì method chưa stub không chạy logic thật. Với **spy**, cách viết này **gọi method thật ngay lúc cấu hình stubbing**:

~~~java
CheckoutService spied =
    spy(new CheckoutService(recorder));

// calculateDiscount(...) được thực thi NGAY trong when(...).
when(spied.calculateDiscount(10_000L, 10))
    .thenReturn(1_000L);
~~~

Trong ví dụ trên, việc gọi method thật lúc setup không có side effect nguy hiểm vì phép tính thuần túy. Nhưng nếu method thật ghi file, gửi request, sửa collection, yêu cầu kết nối DB hoặc ném lỗi, test có thể gây tác dụng phụ **ngay ở phần Arrange**.

Trường hợp rõ ràng hơn là spy trên danh sách rỗng:

~~~java
java.util.List<String> list =
    spy(new java.util.ArrayList<>());

// SAI cho một list rỗng: get(0) thật chạy lúc cấu hình.
// Có thể ném IndexOutOfBoundsException ngay tại đây.
when(list.get(0)).thenReturn("A");
~~~

Đừng hiểu lỗi này là "Mockito không stub được spy". Vấn đề nằm ở cách `when(...)` cần đánh giá lời gọi phương thức ở đối số của nó trong Java.

### Giải pháp: doReturn(...).when(spy).method(...)

~~~java
java.util.List<String> list =
    spy(new java.util.ArrayList<>());

doReturn("A").when(list).get(0);

// Không truy cập phần tử thật ở bước stubbing.
assertEquals("A", list.get(0));
~~~

Với `CheckoutService`:

~~~java
CheckoutService spied =
    spy(new CheckoutService(recorder));

// Không thực thi calculateDiscount thật khi stub.
doReturn(1_000L)
    .when(spied)
    .calculateDiscount(10_000L, 10);
~~~

Cú pháp `doReturn` đặc biệt hữu ích khi bạn **phải** dùng spy và không muốn method thật chạy trong Arrange. Tương tự, Mockito cung cấp `doThrow`, `doAnswer`, `doNothing` và `doCallRealMethod` cho các trường hợp có chủ đích.

**Lưu ý:** họ `doReturn/doAnswer` không kiểm tra kiểu giá trị trả về chặt chẽ ở thời điểm biên dịch như một số overload của `thenReturn`; dùng đúng kiểu để tránh lỗi runtime. Và một stub quá rộng trên spy có thể che mất bug của method thật mà bạn tưởng đang kiểm thử.

## 9. Partial mocking: chỉ thay một helper, phần còn lại chạy thật

Có thể mô phỏng kết quả của `calculateDiscount(...)` trong khi để `checkout(...)` thực thi thật:

~~~java
@Test
void partialStubbingChangesDiscountButRunsCheckout() {
    CheckoutService spied =
        spy(new CheckoutService(recorder));

    doReturn(1_250L)
        .when(spied)
        .calculateDiscount(10_000L, 20);

    CheckoutResult result = spied.checkout(
        new CheckoutRequest("ORD-3", 10_000L, 20)
    );

    assertEquals(
        new CheckoutResult("ORD-3", 8_750L),
        result
    );
    verify(recorder).recordCharge("ORD-3", 8_750L);
}
~~~

Phần giải thích quan trọng:

- Với luật thật `20%`, số tiền giảm của 10.000 cent là **2.000 cent**; tổng còn 8.000.
- Test này **cố tình thay** lời gọi `calculateDiscount(...)` bằng **1.250 cent**, nên code thực của `checkout` thu 8.750 cent.
- Do đó, test **không kiểm chứng thuật toán giảm giá thật**. Nó chỉ kiểm tra cách `checkout` xử lý kết quả helper giả lập.

Nếu mục tiêu là bảo vệ tính đúng đắn của phép giảm giá, phải có test **không stub helper** và assert 8.000 cent. Nếu mục tiêu là cô lập một nghiệp vụ giảm giá phức tạp để test orchestration, tốt hơn là **tách `DiscountPolicy` ra thành một dependency** để mock trực tiếp, thay vì partial-mock phương thức bên trong cùng service.

### Tại sao partial mock khó bảo trì?

Khi implementation đổi từ gọi `calculateDiscount` sang dùng một policy object hoặc inline công thức, stub ở test không còn tác dụng. Test có thể fail hoặc bắt đầu chạy logic khác, dù hợp đồng public vẫn đúng.

Partial mocking làm test **biết nhiều về cấu trúc lớp**. Điều này đôi lúc cần thiết với code legacy, nhưng không nên xem là phương pháp unit test mặc định.

## 10. Spy không giống wrapper ủy quyền tới object ban đầu

Một hiểu nhầm phổ biến: `spy(real)` chỉ là một lớp bọc chuyển mọi lời gọi tới đúng instance `real` đang giữ trong biến. Mockito mô tả rằng spy **thường tạo bản sao của trạng thái object được truyền vào** và thực hiện lời gọi trên spy, **không đơn thuần delegate** về object gốc.

Ví dụ dùng class có trạng thái riêng:

~~~java
class Counter {
    private int value;

    void increment() {
        value++;
    }

    int current() {
        return value;
    }
}
~~~

Test:

~~~java
@Test
void spyAndOriginalAreNotTheSameStatefulInstance() {
    Counter original = new Counter();
    Counter spied = spy(original);

    assertNotSame(original, spied);

    spied.increment();

    assertEquals(1, spied.current());
    assertEquals(0, original.current());
}
~~~

Với state dạng `int` trực tiếp trong object, việc thay đổi `spied` không cập nhật `original`. Đây là một điểm cần nhớ khi test giữ biến tham chiếu tới cả original và spy.

**Cẩn thận với object lồng nhau:** bản sao không nhất thiết là một deep copy độc lập của toàn bộ object graph. Nếu original giữ tham chiếu tới một `List` hoặc collaborator bên ngoài, các tham chiếu ấy có thể được chia sẻ. Do đó, không nên suy diễn mọi nested mutable state đều tách biệt như trường `int value` ở ví dụ này.

### Hãy thao tác nhất quán trên spy

Không nên làm:

~~~java
Counter original = new Counter();
Counter spied = spy(original);

original.increment();

// Kiểm tra tương tác trên spied sẽ không thấy lời gọi
// được thực hiện trực tiếp trên original.
verify(spied).increment(); // Fail.
~~~

Lời gọi được ghi nhận phải xảy ra **trên spy**. Nếu code dưới test nhận `original` thay vì `spied`, việc test verify `spied` không có ý nghĩa.

Khi cần thiết lập test, nên tạo object thật với trạng thái đúng rồi spy nó, **sau đó truyền spy cho code cần quan sát**. Tránh tiếp tục chỉnh sửa/call object gốc rồi mong spy cập nhật cùng trạng thái.

## 11. Giới hạn từng loại phương thức theo cơ chế mocking

Không nên gộp mọi lời gọi Java thành cùng một trường hợp. Bảng sau giúp xác định khả năng quan sát từ một **Mockito spy thông thường**:

| Loại lời gọi | Quan sát/stub bằng spy thông thường? | Lưu ý |
| --- | --- | --- |
| Public/protected/package-private instance method, có thể intercept | **Thường được** | Đúng instance spy, đúng phạm vi truy cập và mock maker |
| `this.helper()` là instance method được hỗ trợ | **Thường được** | Có thể ghi nhận self-invocation qua virtual dispatch |
| Private method `this.privateHelper()` | **Không trực tiếp bằng Mockito.spy chuẩn** | Không có API `verify(spy).privateMethod(...)`; hãy kiểm tra hiệu ứng công khai |
| Constructor của object | **Không qua spy đã tạo xong** | Mockito có tính năng mock construction theo scope riêng, không đồng nghĩa spy mọi constructor |
| Static method | **Không phải interaction trên instance spy** | Mockito có `mockStatic` trong môi trường hỗ trợ; là cơ chế khác |
| Final instance method | **Phụ thuộc mock maker/runtime** | Mock maker inline hiện đại hỗ trợ nhiều trường hợp final; đừng giả định tuyệt đối |
| Native method và một số method đặc biệt | **Có thể có giới hạn** | Phụ thuộc JVM/Mockito và kỹ thuật instrumentation |
| Code gọi `new OtherClass().method()` | **Không ghi trên spy của class hiện tại** | Lời gọi được thực hiện trên object khác |
| Code gọi collaborator được inject | **Verify trên collaborator mock** | Ranh giới phụ thuộc là điểm quan sát tự nhiên |
| `equals()` và `hashCode()` | **Có xử lý đặc biệt trong Mockito** | Không dùng chúng như helper để stubbing/verification tùy tiện |

**Điểm cần phân biệt:** “Mockito có hỗ trợ mock static/final trong một số cấu hình” **không đồng nghĩa** “spy của đối tượng bất kỳ sẽ tự ghi được mọi lời gọi static/final/private”.

### Private helper

Giả sử:

~~~java
class ReportFormatter {
    String format(String text) {
        return normalize(text);
    }

    private String normalize(String text) {
        return text.trim();
    }
}
~~~

Test hợp lý:

~~~java
@Test
void formatTrimsWhitespace() {
    ReportFormatter formatter = new ReportFormatter();

    assertEquals("hello", formatter.format("  hello  "));
}
~~~

Không cần và không thể dùng Mockito chuẩn để viết `verify(spy).normalize("  hello  ")` từ code Java thông thường, vì `normalize` là private và không thể truy cập ở test. Đổi private thành public **chỉ để verify** là dấu hiệu thiết kế test không tốt.

### Static/constructor là ranh giới khác

Mockito cung cấp các API có scope như `MockedStatic` và `MockedConstruction` ở những môi trường được hỗ trợ. Chúng là công cụ khác với `spy(realObject)` và cần quản lý vòng đời cẩn thận (thường qua `try-with-resources`) để không làm bẩn test khác.

Nếu ứng dụng liên tục phụ thuộc các lời gọi static hoặc `new` có I/O, cân nhắc dependency injection hoặc factory interface trước khi dùng cơ chế can thiệp rộng vào quá trình tạo đối tượng.

## 12. CALLS_REAL_METHODS không tự có trạng thái đã khởi tạo

Mockito có thể tạo partial mock trực tiếp:

~~~java
import static org.mockito.Mockito.*;

PriceEngine engine =
    mock(PriceEngine.class, CALLS_REAL_METHODS);
~~~

Nhưng đây không phải trường hợp `spy(new PriceEngine(...))`. Một mock được tạo với `CALLS_REAL_METHODS` không mặc nhiên chạy constructor và nạp các field như instance bình thường, trừ khi bạn chủ động yêu cầu một cơ chế khởi tạo được hỗ trợ.

Ví dụ minh họa:

~~~java
class PriceEngine {
    private int baseline = 7;

    int baseline() {
        return baseline;
    }

    int twice() {
        return baseline() * 2;
    }
}
~~~

So sánh:

~~~java
@Test
void partialMockMayLackConstructorInitializedState() {
    PriceEngine real = new PriceEngine();
    PriceEngine spied = spy(real);

    PriceEngine partial =
        mock(PriceEngine.class, CALLS_REAL_METHODS);

    assertEquals(14, spied.twice());

    // Với mock mặc định không chạy constructor/initializer
    // như một instance PriceEngine được tạo thật:
    assertEquals(0, partial.twice());
}
~~~

Ví dụ này nhấn mạnh rủi ro khi real method đọc field chưa được khởi tạo. Với class phức tạp, hậu quả có thể là `NullPointerException` thay vì giá trị 0.

**Khuyến nghị:** nếu cần trạng thái thật, tạo một instance thật đúng cách rồi dùng spy, hoặc tốt hơn là test object thật với mock ở các collaborator. Không mặc định `CALLS_REAL_METHODS` là một “spy giống hệt” với constructor đầy đủ.

## 13. Mockito spy và proxy Spring/AOP có thể khác nhau

Có một điểm dễ gây nhầm lẫn cho người dùng Spring:

- **Mockito spy**: ghi nhận lời gọi nhờ cơ chế interception của Mockito trên spy. Với `this.helper()` được hỗ trợ, lời gọi nội bộ có thể đi qua spy và được ghi nhận.
- **Spring AOP proxy-based advice**: trong cấu hình proxy thông thường, một phương thức trong target gọi một phương thức khác bằng `this.someMethod()` có thể **bỏ qua proxy**, nên advice như `@Transactional`, `@Cacheable` hay `@Async` trên phương thức được gọi nội bộ không nhất thiết được áp dụng theo kỳ vọng.

Hai ý trên **không mâu thuẫn**: một bên là cơ chế mocking/interception của Mockito, bên còn lại là cơ chế áp dụng advice qua Spring proxy. Spring có nhiều kiểu proxy/weaving khác nhau; không nên kết luận bằng một câu duy nhất cho mọi cấu hình Spring.

Ví dụ khái niệm:

~~~java
class PaymentFacade {
    void process() {
        saveInTransaction(); // self-invocation
    }

    // Trong ứng dụng Spring, @Transactional trên method này
    // cần được xem xét với cơ chế AOP proxy được cấu hình.
    void saveInTransaction() { /* ... */ }
}
~~~

Nếu cần kiểm tra giao dịch thật, **Mockito spy verify self-invocation không chứng minh transaction được mở**. Phải dùng integration test với Spring transaction manager và persistence phù hợp.

Đặc biệt, đừng dùng spy để “chứng minh” Spring proxy sẽ intercept `this.method()`. Test phải phân biệt lớp đang chạy là proxy, target hay một Mockito spy được bọc quanh một trong hai. Khi đang học Mockito đơn thuần, ví dụ `CheckoutService` Java thuần giúp quan sát cơ chế rõ ràng hơn.

## 14. Mock ủy quyền delegatesTo(real) có thể không ghi self-invocation

Ngoài spy, Mockito có một cơ chế mock mà default answer **chuyển tiếp lời gọi tới một object thật khác**, thường được gọi qua `AdditionalAnswers.delegatesTo(realObject)`.

Khái niệm:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.*;

PriceCalculator real = new PriceCalculator();

PriceCalculator forwarding =
    mock(PriceCalculator.class, delegatesTo(real));
~~~

Ở đây, `forwarding.total(...)` chuyển tiếp tới `real.total(...)`. Trong `real.total(...)`, lời gọi `this.calculateDiscount(...)` chạy **trên real**, không phải trên forwarding mock.

Hệ quả: Mockito có thể ghi nhận **lời gọi vào forwarding mock**, nhưng **không nên giả định** nó cũng ghi lại lời gọi tự thân bên trong object delegate:

~~~java
forwarding.total(10_000L, 10);

verify(forwarding).total(10_000L, 10);

// Không nên kỳ vọng verify dưới đây luôn được hỗ trợ
// như một spy tự thực thi code trên chính nó:
// verify(forwarding).calculateDiscount(10_000L, 10);
~~~

Chính vì khác cơ chế receiver, **spy(real)** và **mock có delegatesTo(real)** không hoán đổi cho nhau khi mục tiêu là quan sát self-invocation.

Nhắc lại: phần lớn bài kiểm tra nghiệp vụ vẫn nên chọn **assert kết quả `9_000L`** thay vì gắn test vào lời gọi `calculateDiscount`.

## 15. Dùng spy với phương thức void và tác dụng phụ thật: đặc biệt thận trọng

Một spy gọi method thật mặc định. Nếu method void thật ghi file hay phát event, một lời gọi trong test có thể **thực sự tạo side effect**. Vì thế, không nên spy trực tiếp một service có I/O rồi gọi nó trong unit test nếu chưa thay thế các cổng nguy hiểm.

Ví dụ một class có counter:

~~~java
class AuditCounter {
    private int recorded;

    void record() {
        recorded++;
    }

    int recordedCount() {
        return recorded;
    }
}
~~~

Test với phương thức void thật:

~~~java
@Test
void realVoidMethodRunsOnSpyUnlessStubbed() {
    AuditCounter spied = spy(new AuditCounter());

    spied.record();

    assertEquals(1, spied.recordedCount());
    verify(spied).record();
}
~~~

Nếu muốn chặn riêng hành vi `record()` nhưng vẫn verify được lời gọi:

~~~java
@Test
void doNothingSuppressesRealVoidMethodOnSpy() {
    AuditCounter spied = spy(new AuditCounter());

    doNothing().when(spied).record();

    spied.record();

    assertEquals(0, spied.recordedCount());
    verify(spied).record();
}
~~~

Điều này chứng minh: **Mockito có thể ghi nhận lời gọi dù implementation thật của method bị thay thế**. Nhưng nếu mục tiêu là kiểm thử `AuditCounter.record()` tăng state đúng, thì test `doNothing` không chứng minh điều đó.

Các API hữu ích:

- `doNothing().when(spy).voidMethod(...)`: chặn hành vi void thật, nếu cần.
- `doThrow(exception).when(spy).voidMethod(...)`: ném lỗi có chủ đích mà không chạy method thật.
- `doAnswer(invocation -> { ...; return null; }).when(spy).voidMethod(...)`: tạo tác dụng phụ giả có kiểm soát.
- `doCallRealMethod().when(mockOrSpy).method(...)`: chủ động chọn chạy implementation thật khi hợp đồng test cần.

Không biến mọi method void thành spy chỉ vì nó không trả giá trị. Với collaborator có tác dụng phụ, **mock interface và verify lời gọi** thường đơn giản hơn.

## 16. Tách dependency thay vì partial-mock một helper khó kiểm soát

Giả sử `calculateDiscount` sau này cần chính sách ưu đãi thay đổi theo khách hàng. Nếu test liên tục viết:

~~~java
doReturn(1_000L)
    .when(spiedCheckout)
    .calculateDiscount(10_000L, 10);
~~~

thì test đang điều khiển logic nghiệp vụ **qua chi tiết nội bộ** của `CheckoutService`. Một cách thiết kế bền vững hơn là tạo ranh giới dependency có tên thể hiện chính sách.

Ví dụ:

~~~java
package example.checkout;

interface DiscountPolicy {
    long discountCents(long subtotalCents, int percent);
}

class CheckoutWithPolicy {
    private final DiscountPolicy discounts;
    private final ChargeRecorder recorder;

    CheckoutWithPolicy(
        DiscountPolicy discounts,
        ChargeRecorder recorder
    ) {
        this.discounts = discounts;
        this.recorder = recorder;
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.subtotalCents() <= 0
                || request.discountPercent() < 0
                || request.discountPercent() > 100) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        long discount = discounts.discountCents(
            request.subtotalCents(), request.discountPercent()
        );
        long charged =
            Math.subtractExact(request.subtotalCents(), discount);

        recorder.recordCharge(request.orderId(), charged);
        return new CheckoutResult(request.orderId(), charged);
    }
}
~~~

Test chỉ cần mock policy và recorder:

~~~java
@Test
void checkoutUsesDiscountPolicyAndRecordsCharge() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    ChargeRecorder recorder = mock(ChargeRecorder.class);

    when(discounts.discountCents(10_000L, 10))
        .thenReturn(1_000L);

    CheckoutWithPolicy service =
        new CheckoutWithPolicy(discounts, recorder);

    CheckoutResult result = service.checkout(
        new CheckoutRequest("ORD-4", 10_000L, 10)
    );

    assertEquals(9_000L, result.chargedCents());
    verify(discounts).discountCents(10_000L, 10);
    verify(recorder).recordCharge("ORD-4", 9_000L);
}
~~~

Đây là **một ví dụ thiết kế thay thế**, không phải phần tự động được chèn vào `CheckoutServiceTest` ở mục 5; nếu đưa vào dự án, hãy đặt test trong lớp và package phù hợp.

Lợi ích:

- `DiscountPolicy` là **ranh giới phụ thuộc thật**, nên verify lời gọi chính sách có ý nghĩa hợp đồng.
- Test có thể thay đổi implementation `CheckoutWithPolicy` mà không phụ thuộc vào method helper bên trong.
- Chính sách giảm giá thật có thể được kiểm thử riêng bằng object thật với các trường hợp biên.

**Quy tắc thực hành:** nếu liên tục phải spy và stub một helper để kiểm tra dịch vụ, xem xét liệu helper đó có đang che giấu một trách nhiệm độc lập cần interface hay không.

## 17. Matcher, ArgumentCaptor và InOrder khi làm việc với spy

Mockito vẫn ghi nhận đối số để `verify` trên spy:

~~~java
verify(spied).calculateDiscount(10_000L, 10);
~~~

Nếu một tham số cần chính xác còn tham số khác dùng matcher, phải tuân thủ quy tắc **mọi tham số đều là matcher trong cùng invocation**:

~~~java
verify(spied).calculateDiscount(
    eq(10_000L),
    anyInt()
);
~~~

Để biên dịch đoạn trên, thêm static imports của `org.mockito.ArgumentMatchers.eq` và `anyInt` (hoặc `import static org.mockito.ArgumentMatchers.*;`).

Tuy nhiên, `anyInt()` là quá rộng nếu mục tiêu test là bảo đảm phần trăm giảm **10%**. Thay vì dùng matcher rộng để một test pass, hãy giữ literal khi các giá trị phải chính xác.

### ArgumentCaptor nên ở ranh giới nào?

Nếu dịch vụ tạo DTO đưa cho collaborator, dùng captor trên **collaborator mock**:

~~~java
interface ChargeCommandPort {
    void charge(ChargeCommand command);
}

record ChargeCommand(String orderId, long amountCents) {}
~~~

Sau bước Act đã gọi `charge(... )`:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(chargePort).charge(captor.capture());
assertEquals("ORD-5", captor.getValue().orderId());
assertEquals(9_000L, captor.getValue().amountCents());
~~~

Đoạn trên giả định `chargePort` là mock đã được inject vào một service phù hợp và `ArgumentCaptor` được import. Nó minh họa một **ranh giới thay thế**, không phải API của `ChargeRecorder` trong ví dụ chính.

### InOrder có cần không?

Chỉ khi **thứ tự là một phần của hợp đồng**. Nếu cần kiểm tra rằng kiểm tra quyền được thực hiện trước khi ghi nhận tiền, cách tốt là có `AuthorizationPort` và `ChargeRecorder` riêng rồi dùng `InOrder` **trên các collaborator mock**, thay vì ép xác minh thứ tự của các helper private/public nội bộ.

Không nên viết `verifyNoMoreInteractions(spied)` sau mọi test. Spy có thể ghi nhận cả lời gọi mà test không quan tâm, nên việc cấm hết tương tác nội bộ rất dễ khiến test gãy khi refactor.

## 18. So sánh những tình huống dễ nhầm

| Tình huống | Có thể quan sát bằng spy không? | Phương án nên ưu tiên |
| --- | --- | --- |
| `checkout` gọi `calculateDiscount` instance non-private trên chính spy | Thường có | Assert kết quả và verify collaborator; chỉ verify helper khi thực sự cần |
| `checkout` gọi `private validate()` | Không trực tiếp bằng Mockito spy chuẩn | Test input sai và không có tác dụng phụ |
| `checkout` tạo `new Helper()` rồi gọi method | Không thấy trên spy của checkout | Inject Helper interface/factory nếu đó là dependency |
| `checkout` gọi cổng `ChargeRecorder` được inject | Verify trên mock của port | Assert lệnh ghi đúng tiền và mã đơn |
| Spy được tạo rồi test tiếp tục gọi original | Spy không thấy lời gọi trên original | Gọi và inject đúng spy |
| `when(spy.method())` với method có tác dụng phụ | Method thật có thể chạy lúc stubbing | `doReturn/doThrow/doAnswer` nếu phải thay hành vi |
| `mock(Class, CALLS_REAL_METHODS)` đọc field cần constructor | Có rủi ro field chưa khởi tạo | Spy trên instance thật hoặc dùng DI |
| Spring target tự gọi `this.transactionalMethod()` | Tùy cơ chế Spring; thường bypass advice ở proxy mode | Integration test transaction/proxy |
| Cần verify gọi helper đúng 3 lần vì hiệu năng | Có thể nhưng dễ khóa implementation | Quan sát cổng tốn kém/counter theo hợp đồng nếu có |
| Refactor inline helper không đổi kết quả | Verify helper sẽ fail | Chỉ assert hành vi quan sát được |

## 19. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `verify(spy).helper(...)` báo chưa được gọi | Helper chạy trên object khác, method không intercept được hoặc nhánh không tới | Xác định receiver thật và đường đi invocation |
| Test ném lỗi ngay trong `when(spy.method())` | Method thật bị gọi khi stubbing | Dùng `doReturn(...).when(spy).method(...)` |
| Test xanh nhưng method thật không chạy | Helper đã bị stub bởi `doReturn` | Tách test cho real logic; đừng coi partial mock là kiểm tra helper |
| Spy không thấy thay đổi vừa làm trên original | `spy(real)` không đơn thuần delegate mọi lời gọi về original | Thao tác trên spy và kiểm tra trạng thái object đã inject |
| `verify(spy).privateMethod(...)` không biên dịch | Private method không truy cập được và Mockito chuẩn không verify trực tiếp | Kiểm tra kết quả công khai |
| Static helper không xuất hiện trong lịch sử spy | Static không phải lời gọi trên instance spy | Test kết quả hoặc dùng scope mock static nếu thật sự cần |
| Final method hoạt động ở máy A nhưng không ở máy B | Mock maker/JVM/Mockito version khác nhau | Kiểm tra cấu hình, không giả định hỗ trợ tuyệt đối |
| Test gãy sau khi gộp helper vào checkout | Verify phương thức nội bộ không phải hợp đồng | Bỏ verify helper; assert đầu ra/port |
| `CALLS_REAL_METHODS` gây NPE | Field chưa được khởi tạo qua constructor | Dùng instance thật/spy hoặc DI |
| Proxy Spring không áp dụng advice cho self-call | Self-invocation không đi qua AOP proxy trong proxy mode | Điều chỉnh thiết kế hoặc kiểm tra cơ chế Spring |
| Verify một spy có cả loạt tương tác dư | Test áp `verifyNoMoreInteractions` quá chặt | Chỉ verify các tương tác thuộc hợp đồng |
| Test gây network/file write thật | Spy chạy method thật mặc định | Mock collaborator I/O, không spy service có side effect không kiểm soát |
| Mockito báo mismatch đối số | Matcher quá rộng/hẹp hoặc object bằng nhau sai | Kiểm tra actual invocation, `equals` và ranh giới tương ứng |

### Quy trình tìm lỗi verify self-invocation

Khi `verify(spied).helper(...)` thất bại, đặt sáu câu hỏi theo thứ tự:

1. **Bước Act có gọi trên spy không**, hay trên original/một instance khác?
2. **Method thật có chạy không**, hay `checkout` đã bị stub khiến nhánh bên trong không thực thi?
3. **Code gọi helper qua receiver nào** — `this`, một field collaborator hay `new SomeHelper()`?
4. **Helper có thuộc loại Mockito chặn được không** — package access, private/static/final/mock maker?
5. **Đối số verify có khớp không** — cùng giá trị, `equals` phù hợp, matcher đúng?
6. **Có đáng kiểm tra helper không**, hay nên thay bằng assertion đầu ra và verify trên dependency?

Câu hỏi số 6 giúp sửa **thiết kế test**, không chỉ làm Mockito ngừng báo lỗi.

## 20. Bài tập thực hành

**Bài A — phân biệt mock và spy:** Tạo `PriceCalculator` như mục 3. Gọi `total(10_000L, 10)` trên real object, mock thông thường và spy. Dự đoán kết quả khi chưa stub và giải thích vì sao chúng khác nhau.

**Bài B — self-invocation:** Tạo `CheckoutService` từ mục 4, spy nó và gọi `checkout(...)`. Viết `verify(spy).calculateDiscount(10_000L, 10)`. Phương thức cần thỏa điều kiện nào để lời gọi được ghi nhận?

**Bài C — nguy cơ refactor:** Inline công thức giảm giá vào `checkout` mà giữ nguyên đầu ra 9.000 cent. Những test nào nên xanh và những test nào sẽ đỏ? Chỉ ra phép kiểm tra nào phụ thuộc implementation.

**Bài D — when trên spy:** Spy một `ArrayList` rỗng rồi viết `when(spyList.get(0)).thenReturn("A")`. Nó có thể ném lỗi gì? Viết lại bằng `doReturn` và giải thích lúc nào method thật chạy.

**Bài E — partial stub:** Dùng `doReturn(1_250L)` để thay `calculateDiscount(10_000L, 20)`. Kết quả của `checkout` là bao nhiêu? Test này có kiểm chứng thuật toán chiết khấu thật không?

**Bài F — sao chép trạng thái:** Tạo `Counter original`, spy nó rồi tăng giá trị trên spy. Giá trị `original.current()` và `spy.current()` ra sao? Nếu counter chứa một `List` mutable, vì sao cần xem xét rủi ro chia sẻ tham chiếu?

**Bài G — giới hạn mocking:** Liệt kê cách tiếp cận phù hợp cho `private normalize()`, `static IdFactory.next()`, một `final method` và một collaborator interface. Không thay đổi access modifier chỉ để làm `verify` chạy.

**Bài H — CALLS_REAL_METHODS:** Dùng `mock(PriceEngine.class, CALLS_REAL_METHODS)` cho class ở mục 12. Vì sao `twice()` có thể trả 0 thay vì 14? Cách nào giữ trạng thái constructor hợp lệ?

**Bài I — proxy và self-invocation:** Một Spring service gọi `this.saveWithTransaction()` trong `process()`. Mockito spy thấy một lời gọi nội bộ được hỗ trợ. Có thể kết luận Spring `@Transactional` đã áp dụng không? Mức test nào cần để chứng minh điều đó?

**Bài J — thiết kế lại test:** Một lớp có sáu helper nội bộ và ba dependency thật: pricing API, repository, notifier. Nhóm đang verify mọi helper bằng spy và `verifyNoMoreInteractions(spy)`. Hãy đề xuất test tập trung vào kết quả, dữ liệu ghi vào repository và thông báo đầu ra.

**Bài K — đọc hành vi delegatesTo:** Với `mock(PriceCalculator.class, delegatesTo(real))`, lời gọi `forwarding.total(...)` thực thi ở đâu? Tại sao `verify(forwarding).calculateDiscount(...)` không nên là kỳ vọng mặc định?

**Bài L — void:** Spy `AuditCounter`. So sánh kết quả giữa gọi `record()` thật và dùng `doNothing().when(spy).record()` trước khi gọi. Trong trường hợp nào bạn muốn chặn tác dụng phụ thực?

### Gợi ý đáp án

| Bài | Ý chính |
| --- | --- |
| A | Real/spy chạy phép tính ra 9.000; mock thường trả long mặc định 0 nếu chưa stub |
| B | Gọi checkout trên chính spy; helper instance có thể intercept qua virtual dispatch |
| C | Test kết quả/ChargeRecorder xanh; test verify helper đỏ khi helper không còn được gọi |
| D | `IndexOutOfBoundsException` khi stubbing bằng `when`; `doReturn("A").when(spyList).get(0)` tránh chạy `get(0)` thật lúc setup |
| E | 10.000 − 1.250 = 8.750; không chứng minh discount algorithm thật |
| F | Original vẫn 0, spy tăng thành 1 trong ví dụ field `int`; nested mutable reference có thể được chia sẻ |
| G | Private: test công khai; static: mockStatic có scope khi cần; final: phụ thuộc mock maker; collaborator: verify mock interface |
| H | Mock không nhất thiết chạy constructor/initializer, field vẫn default; dùng spy của instance đã khởi tạo hoặc DI |
| I | Không; Mockito interception khác Spring AOP proxy; cần integration test transaction/proxy |
| J | Đưa verify tới các cổng phụ thuộc và assert kết quả; tránh khóa getter/helper/thứ tự không thuộc contract |
| K | Delegate chạy trên real; self-call có thể bỏ qua mock forwarding nên không được ghi như spy |
| L | Method thật tăng counter; `doNothing` không tăng nhưng vẫn ghi invocation để verify |

## 21. Checklist trước khi quyết định dùng spy

- [ ] Tôi đã thử viết test với **đối tượng thật và mock ở collaborator** trước khi chọn spy.
- [ ] Tôi biết chính xác **hợp đồng** của test: kết quả, trạng thái hay side effect ở ranh giới.
- [ ] Tôi không verify helper nội bộ chỉ vì nó có thể được ghi nhận.
- [ ] Tôi phân biệt `spy(real)` với `mock(..., CALLS_REAL_METHODS)` và `delegatesTo(real)`.
- [ ] Tôi hiểu spy chạy real method mặc định và có thể gây side effect.
- [ ] Khi stub spy, tôi dùng `doReturn/doThrow/doAnswer` nếu method thật không được phép chạy trong Arrange.
- [ ] Tôi không giả định `spy(real)` là một wrapper luôn cùng trạng thái với original.
- [ ] Test đang gọi đúng **spy instance**, không lẫn với original.
- [ ] Tôi biết self-invocation chỉ được observe khi lời gọi đi qua cơ chế mà Mockito có thể intercept.
- [ ] Tôi không cố verify `private` method bằng API Mockito chuẩn.
- [ ] Tôi không lẫn phương thức static/final/constructor với instance virtual method thông thường.
- [ ] Nếu dùng Spring/AOP, tôi phân biệt Mockito self-interception với proxy advice.
- [ ] Tôi không dùng partial stub để khẳng định logic của helper thật đã được kiểm thử.
- [ ] Tôi tránh `verifyNoMoreInteractions(spy)` trừ khi mọi tương tác ấy thực sự bị ràng buộc.
- [ ] Tôi ưu tiên tách interface cho dependency thực khi phải stub helper lặp đi lặp lại.
- [ ] Test vẫn xanh sau một refactor hợp lệ giữ nguyên kết quả và dữ liệu gửi ra ngoài.
- [ ] Tôi hiểu spy/mock không chứng minh database, mạng, transaction hay broker thật.

### Tài liệu tham khảo

- [Mockito — API `spy`, `doReturn`, `CALLS_REAL_METHODS` và partial mocks](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — `AdditionalAnswers.delegatesTo`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/AdditionalAnswers.html)
- [Mockito — `MockSettings` và mock maker](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockSettings.html)
- [Mockito — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Spring Framework — AOP proxying mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)

---

**Ghi nhớ:** Mockito spy có thể ghi nhận **lời gọi nội bộ qua các instance method được hỗ trợ trên chính spy**, nhưng không phải máy ghi vết mọi đoạn code Java. `private`, `static`, constructor, object delegate và proxy Spring có cơ chế khác nhau; `final` còn tùy mock maker. Quan trọng nhất, **verify được không có nghĩa nên verify**. Ưu tiên kiểm tra kết quả công khai và tương tác ở ranh giới nghiệp vụ; chỉ dùng spy/partial mock khi có lý do rõ ràng, tránh chạy method thật ngoài ý muốn và không khóa test vào cấu trúc helper dễ thay đổi.
