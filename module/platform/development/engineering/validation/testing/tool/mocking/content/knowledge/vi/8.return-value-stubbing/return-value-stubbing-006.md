# Đối chiếu `when(...).thenReturn(...)` với `doReturn(...).when(...)`

Trong unit test Java dùng Mockito, **stubbing** cho phép quy định giá trị một cộng tác viên giả sẽ trả về khi nhận lời gọi cụ thể. Hai cú pháp phổ biến cho phương thức có giá trị trả về là:

```java
when(dependency.find("A")).thenReturn(result);
doReturn(result).when(dependency).find("A");
```

Trên **mock thông thường**, hai cách thường tạo ra kết quả giống nhau: khi đối tượng được kiểm thử gọi `find("A")`, dependency trả về `result`. Điểm khác biệt quyết định nằm ở **thời điểm và cách Mockito xử lý lời gọi lúc khai báo stub**. Sự khác biệt này rất rõ khi dùng `spy` hoặc khi một phương thức đã được cấu hình ném ngoại lệ.

Bài học thuộc chương **Khai báo giá trị trả về** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Nắm được hai cú pháp giúp chọn stub thích hợp, cô lập phụ thuộc với mock, stub, fake và spy, kết hợp argument matcher, `verify` và `ArgumentCaptor` đúng lúc, đồng thời tránh làm unit test phụ thuộc quá mức vào chi tiết triển khai.

## 1. Cú pháp và cơ chế

Giả sử có phương thức:

```java
interface StockGateway {
    int available(String sku);
}
```

Hai cách khai báo tương đương về **giá trị muốn trả về**:

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

StockGateway gateway = mock(StockGateway.class);

// Cách 1: BDD-like, dễ đọc từ lời gọi sang kết quả.
when(gateway.available("SKU-01")).thenReturn(8);

// Cách 2: khai báo kết quả trước, chỉ định lời gọi sau.
doReturn(8).when(gateway).available("SKU-01");
```

Không cần viết **cả hai** dòng trong cùng test để cùng cấu hình một lời gọi. Đoạn trên chỉ nhằm đối chiếu cú pháp; trong bài kiểm thử thật hãy chọn một dòng.

### `when(...).thenReturn(...)`

Biểu thức đối số của `when(...)` được Java **đánh giá trước khi gọi** phương thức `Mockito.when`. Vì vậy, câu lệnh `when(gateway.available("SKU-01"))` thực sự tiến hành một lời gọi đến `gateway.available(...)` trong lúc thiết lập stub:

- Với mock thông thường, Mockito chặn lời gọi, thường dùng câu trả lời mặc định khi chưa có stub rồi ghi nhận để thiết lập stubbing; **logic gateway thật không chạy**.
- Với spy, lời gọi chưa được stub có thể chạy **phương thức thực** của đối tượng đang được spy. Nó có thể đọc dữ liệu, thay đổi trạng thái hoặc ném exception trước cả khi `thenReturn(...)` được thực thi.
- Nếu một stub trước đó đã quy định phương thức ném ngoại lệ, việc đánh giá lời gọi để khai báo `when(...)` mới có thể kích hoạt chính ngoại lệ ấy.

### `doReturn(...).when(...)`

Với `doReturn(value).when(gateway).available("SKU-01")`, Mockito chuẩn bị giá trị trả về trước, rồi chặn lời gọi `available(...)` tiếp theo như thao tác **khai báo stubbing**. Trong lúc khai báo, nó không chạy logic thực của spy cho lời gọi này và không phải đi qua câu trả lời từ stub cũ theo cách `when(...)`.

Sau khi khai báo thành công, cả hai cú pháp đều phục vụ lời gọi tương ứng trong lúc chạy bài test. `doReturn` **không làm đối tượng biến thành mock mới**, không tự thay đổi các phương thức khác và không làm cho mọi lời gọi ngoài stub đều an toàn.

```mermaid
flowchart TD
    A["Cần stub phương thức có giá trị trả về"] --> B{"Đối tượng là spy hoặc lời gọi đã stub ném lỗi?"}
    B -- "Không" --> C["Ưu tiên when(...).thenReturn(...)"]
    B -- "Có" --> D["Cân nhắc doReturn(...).when(...)"]
    C --> E["Khai báo xong: gọi mã nghiệp vụ, assert kết quả"]
    D --> E
```

## 2. So sánh nhanh

| Tiêu chí | `when(mock.method()).thenReturn(value)` | `doReturn(value).when(mock).method()` |
| --- | --- | --- |
| Cách đọc | Lời gọi trước, kết quả sau | Kết quả trước, lời gọi sau |
| Lúc khai báo | Java đánh giá biểu thức `method()` bên trong `when` | Mockito chặn lời gọi dùng để chỉ định method; không chạy method thực của spy |
| Mock thông thường | Thường an toàn, dễ hiểu; được ưu tiên | Cũng hoạt động, thường không cần thiết |
| Spy | Có thể thực thi phương thức thực ngay lúc khai báo | Thường thích hợp để tránh chạy phương thức thực khi khai báo |
| Stub cũ ném exception | Có thể kích hoạt exception trong lúc khai báo lại | Có thể khai báo ghi đè mà không kích hoạt stub cũ |
| Kiểm tra kiểu của giá trị trả về | API `thenReturn(T)` có kiểm tra kiểu ở thời điểm biên dịch | `doReturn(Object)` kém an toàn kiểu ở thời điểm biên dịch; Mockito có thể báo lỗi lúc chạy |
| Phương thức `void` | Không dùng `when(voidMethod())` với Java `void` | `doReturn` cũng không dành cho `void`; dùng `doNothing`, `doThrow`, `doAnswer` khi cần |
| Kết quả lúc code thật gọi phương thức | Theo stub đã khai báo | Theo stub đã khai báo |

**Quy tắc ưu tiên:** dùng `when(...).thenReturn(...)` cho phần lớn mock bình thường vì rõ ý nghĩa và an toàn kiểu hơn. Dùng `doReturn(...).when(...)` khi thật sự cần tránh chạy phương thức trong giai đoạn stubbing, nhất là với spy hoặc khi ghi đè một stub đang ném lỗi.

## 3. Ví dụ hoàn chỉnh với mock thông thường

Giả sử nghiệp vụ mua hàng hỏi một cổng tồn kho:

```java
interface StockGateway {
    int available(String sku);
}

final class PurchaseService {
    private final StockGateway stock;

    PurchaseService(StockGateway stock) {
        this.stock = stock;
    }

    boolean canPurchase(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return false;
        }
        return stock.available(sku) >= quantity;
    }
}
```

Unit test bằng JUnit 5 và Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PurchaseServiceTest {
    @Test
    void allowsPurchaseUsingWhenThenReturn() {
        StockGateway stock = mock(StockGateway.class);
        when(stock.available("SKU-01")).thenReturn(8);

        PurchaseService service = new PurchaseService(stock);

        assertTrue(service.canPurchase("SKU-01", 5));
        assertFalse(service.canPurchase("SKU-01", 10));
    }

    @Test
    void allowsPurchaseUsingDoReturnWhen() {
        StockGateway stock = mock(StockGateway.class);
        doReturn(8).when(stock).available("SKU-01");

        PurchaseService service = new PurchaseService(stock);

        assertTrue(service.canPurchase("SKU-01", 5));
        assertFalse(service.canPurchase("SKU-01", 10));
    }
}
```

Hai test trên chứng minh hành vi nghiệp vụ giống nhau. `StockGateway` là dependency của `PurchaseService`; Mockito tạo mock để service không cần truy cập hệ thống kho thật. Cả hai test cho kết quả `true` khi đặt 5 sản phẩm còn 8 đơn vị và `false` khi đặt 10 sản phẩm.

Ở đây `when(...).thenReturn(...)` rõ ràng hơn và không có lý do phải tránh lời gọi lúc stub vì `stock` là mock thông thường. Không cần thêm `verify(stock).available("SKU-01")` chỉ để xác nhận phương thức được gọi: quyết định có thể mua hàng đã được kiểm tra qua kết quả trả về. Khi số lần gọi tồn kho là một yêu cầu hiệu năng hoặc hợp đồng cụ thể, mới cân nhắc verify.

### Giá trị mặc định vẫn áp dụng cho lời gọi không khớp

Stub cho `"SKU-01"` không có nghĩa các SKU khác cũng có 8 đơn vị. Một mock với default answer thông thường `RETURNS_DEFAULTS` sẽ trả `0` cho lời gọi `int available(...)` không có stub khớp:

```java
StockGateway stock = mock(StockGateway.class);
when(stock.available("SKU-01")).thenReturn(8);

assertEquals(8, stock.available("SKU-01"));
assertEquals(0, stock.available("SKU-OTHER")); // Không khớp stub đã khai báo.
```

Đoạn trên là ví dụ về cách Mockito hoạt động; trong test nghiệp vụ, nên stub rõ những giá trị thực sự cần cho nhánh đang kiểm tra, tránh để `0` mặc định vô tình khiến test pass.

## 4. Trường hợp quan trọng nhất: spy và phương thức thực

**Spy** thường gọi phương thức thực nếu lời gọi chưa được stub. Vì thế `when(spy.method()).thenReturn(value)` có thể thực thi logic thực **ngay khi khai báo stubbing**.

Ví dụ dễ tái hiện bằng một `List` thực đang rỗng:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class ListSpyTest {
    @Test
    void whenThenReturnEvaluatesRealMethodOnSpy() {
        List<String> listSpy = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class, () ->
            when(listSpy.get(0)).thenReturn("MOCKED")
        );
    }

    @Test
    void doReturnAvoidsRealMethodDuringStubbing() {
        List<String> listSpy = spy(new ArrayList<String>());

        doReturn("MOCKED").when(listSpy).get(0);

        assertEquals("MOCKED", listSpy.get(0));
    }
}
```

Trong test thứ nhất, Java đánh giá `listSpy.get(0)` trước khi Mockito nhận kết quả để cấu hình `thenReturn`. Danh sách thật rỗng, nên `get(0)` ném `IndexOutOfBoundsException` và quá trình stubbing không hoàn tất. Test dùng `assertThrows` ở đây để **minh họa điểm khác nhau giữa hai API**, không phải là mẫu kiểm thử nghiệp vụ cần lặp lại.

Trong test thứ hai, `doReturn("MOCKED")` đặt lời gọi `get(0)` vào chế độ khai báo stub, không chạy `ArrayList.get(0)` tại thời điểm đó. Khi gọi lại `listSpy.get(0)` sau khi cấu hình, Mockito trả `"MOCKED"`.

### Spy với phương thức có tác dụng phụ

Vấn đề không chỉ là ngoại lệ. Nếu phương thức thật gửi HTTP request, ghi log, cập nhật bộ đếm hoặc đọc file, cú pháp `when(spy.method())` có thể gây tác dụng phụ trong lúc chuẩn bị test.

```java
class ExternalRateReader {
    int readRate(String currency) {
        throw new IllegalStateException("Không được gọi dịch vụ ngoài trong unit test");
    }
}
```

```java
ExternalRateReader readerSpy = spy(new ExternalRateReader());

// Có thể gọi phương thức thực và ném lỗi ngay lúc khai báo:
// when(readerSpy.readRate("USD")).thenReturn(25_000);

// Chặn lời gọi thực trong bước khai báo:
doReturn(25_000).when(readerSpy).readRate("USD");
assertEquals(25_000, readerSpy.readRate("USD"));
```

Đây là tình huống `doReturn` có giá trị rõ ràng. Tuy nhiên, **cân nhắc có thực sự cần spy không**. Nếu `ExternalRateReader` có thể được thay bằng interface và truyền mock thông thường vào lớp nghiệp vụ, test sẽ đơn giản và tách hẳn khỏi logic bên ngoài. Spy có ích khi thật sự cần giữ một phần hành vi thực.

### Giới hạn của `doReturn` trên spy

`doReturn` chỉ ngăn chạy logic thực **khi khai báo stub tương ứng**; nó không tắt tất cả hành vi của spy. Một lời gọi **khác tham số** hoặc phương thức **khác chưa được stub** vẫn có thể chạy logic thực. Ví dụ, nếu chỉ stub `readRate("USD")` thì `readRate("EUR")` trên spy vẫn có thể ném exception.

## 5. Ghi đè một stub trước đó đã được cấu hình ném lỗi

Giả sử test thiết lập repository luôn ném lỗi cho một khóa, rồi trong quá trình chuẩn bị muốn thay bằng kết quả hợp lệ:

```java
interface UserDirectory {
    String findDisplayName(String userId);
}
```

Với mock thông thường, `when(...).thenReturn(...)` có thể gặp vấn đề nếu **stub hiện tại cho chính lời gọi đó** đang ném exception:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class RestubbingTest {
    @Test
    void replacesThrowingStubWithoutInvokingItDuringSetup() {
        UserDirectory directory = mock(UserDirectory.class);
        when(directory.findDisplayName("U-7"))
            .thenThrow(new IllegalStateException("Directory unavailable"));

        assertThrows(IllegalStateException.class, () ->
            when(directory.findDisplayName("U-7")).thenReturn("An")
        );

        doReturn("An").when(directory).findDisplayName("U-7");

        assertEquals("An", directory.findDisplayName("U-7"));
    }
}
```

Điều xảy ra:

1. Stub ban đầu biến lời gọi `findDisplayName("U-7")` thành lời gọi ném lỗi.
2. Khi thử `when(directory.findDisplayName("U-7"))`, biểu thức bên trong `when` kích hoạt stub cũ và ném lỗi trước khi `thenReturn("An")` được thực thi.
3. `doReturn("An").when(directory).findDisplayName("U-7")` tránh việc kích hoạt stub cũ trong bước thiết lập.
4. Sau khi ghi đè thành công, lời gọi tương ứng nhận `"An"`.

Đây là **tình huống đặc biệt hợp lệ để dùng `doReturn` trên mock thuần**. Tuy vậy, liên tục thay đổi cùng một stub giữa nhiều pha của một test dễ làm khó đọc và khó đoán hành vi. Trong test nghiệp vụ, thường rõ ràng hơn nếu mỗi kịch bản có một mock riêng và một cấu hình đầu vào nhất quán. Ví dụ trên chủ yếu để hiểu cơ chế ghi đè.

## 6. Khác biệt về kiểm tra kiểu khi biên dịch

`thenReturn` gắn với kiểu trả về của biểu thức truyền vào `when`. Nhờ đó, trình biên dịch thường bắt được lỗi khai báo sai kiểu sớm hơn.

```java
interface ProfileRepository {
    String displayName(String id);
}
```

```java
ProfileRepository repository = mock(ProfileRepository.class);

when(repository.displayName("U-7")).thenReturn("An"); // Đúng kiểu String.

// Không biên dịch: thenReturn yêu cầu String, không nhận Integer.
// when(repository.displayName("U-7")).thenReturn(123);
```

Ngược lại, `doReturn(Object)` nhận giá trị kiểu `Object` trước khi biết method sẽ được stub. Vì vậy:

```java
// Dòng sau có thể qua bước biên dịch:
// doReturn(123).when(repository).displayName("U-7");
```

Nhưng Mockito kiểm tra tính tương thích tại runtime và có thể báo `WrongTypeOfReturnValue` trong quá trình stubbing. `doReturn` **không có quyền bỏ qua hợp đồng kiểu của Java**.

Điểm này củng cố quy tắc ưu tiên: dùng `when(...).thenReturn(...)` trên mock thông thường để nhận thông báo lỗi kiểu sớm. Chỉ chấp nhận đánh đổi kiểm tra kiểu yếu hơn của `doReturn` khi có nhu cầu thực sự.

> Với generic, overload và kiểu kế thừa phức tạp, chi tiết thông báo có thể khác nhau giữa các phiên bản Mockito/Java. Điều thiết yếu là `thenReturn(T)` định kiểu theo method, còn `doReturn(Object)` kiểm tra muộn hơn.

## 7. Kết hợp với argument matcher và giá trị trả về liên tiếp

Hai cú pháp đều hoạt động với matcher như `eq(...)`, `anyString()` và `anyInt()`.

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.when;

interface PriceLookup {
    int lookup(String region, String sku);
}

PriceLookup lookup = mock(PriceLookup.class);

when(lookup.lookup(eq("VN"), anyString())).thenReturn(100);

// Dạng tương đương, dùng khi thật sự cần tránh gọi method lúc stub.
doReturn(100).when(lookup).lookup(eq("VN"), anyString());
```

Đây cũng là đoạn đối chiếu cú pháp; trong test thực tế chỉ cần một trong hai câu lệnh. Một lời gọi Mockito đã dùng matcher phải dùng matcher cho **toàn bộ đối số** thuộc lời gọi đó. Ví dụ `lookup("VN", anyString())` là không hợp lệ; viết `lookup(eq("VN"), anyString())`.

Với một mock có nhiều kết quả trả về **theo thứ tự các lời gọi**, cả hai cách đều có biến thể:

```java
StockGateway gateway = mock(StockGateway.class);
when(gateway.available("SKU-01")).thenReturn(8, 5, 0);

assertEquals(8, gateway.available("SKU-01"));
assertEquals(5, gateway.available("SKU-01"));
assertEquals(0, gateway.available("SKU-01"));
assertEquals(0, gateway.available("SKU-01")); // Lặp lại kết quả cuối.
```

```java
StockGateway gateway = mock(StockGateway.class);
doReturn(8, 5, 0).when(gateway).available("SKU-01");
```

Nếu muốn mô phỏng nhiều trạng thái kế tiếp, hãy cân nhắc liệu việc phụ thuộc số lần gọi có thật sự thuộc kịch bản nghiệp vụ không. Test dễ vỡ nếu chỉ cần refactor thêm một lần gọi vào kho là chuỗi kết quả bị tiêu thụ sai. Một fake có trạng thái rõ ràng có thể hợp lý hơn khi cần mô phỏng workflow dài.

### Khi nào dùng `thenAnswer` hoặc `doAnswer`?

Nếu kết quả phụ thuộc đối số truyền vào hoặc cần mô phỏng một quy tắc, có thể dùng `thenAnswer`:

```java
when(gateway.available(anyString())).thenAnswer(invocation -> {
    String sku = invocation.getArgument(0);
    return sku.startsWith("VIP-") ? 10 : 1;
});
```

Với spy hoặc hoàn cảnh cần tránh chạy phương thức thực lúc cấu hình, có thể dùng `doAnswer(answer).when(spy).method(...)`. `Answer` có thể giúp tạo hành vi linh hoạt, nhưng khi quá phức tạp sẽ khiến test trở thành một bản triển khai khác của nghiệp vụ. Ưu tiên `thenReturn` cho trường hợp giá trị cố định và đủ đơn giản.

## 8. Các phương thức `void` và những API liên quan

`when(...).thenReturn(...)` và `doReturn(...).when(...)` đang xét đều dành cho **phương thức có giá trị trả về**. Nếu method có kiểu trả về `void`, không thể đặt lời gọi `void` làm đối số của `when(...)`; `doReturn(...)` cũng không phải cách để stub `void`.

```java
interface NotificationSink {
    void send(String message);
}
```

Với mock thông thường, lời gọi `void` chưa stub mặc định không làm gì, nên không phải lúc nào cũng cần `doNothing()`:

```java
NotificationSink sink = mock(NotificationSink.class);
sink.send("ORDER_PAID");
verify(sink).send("ORDER_PAID");
```

Để mô phỏng lỗi khi gửi, sử dụng:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Offline"))
    .when(sink).send("ORDER_PAID");
```

Với spy cần vô hiệu hóa tác dụng phụ của một method `void` khi test, có thể sử dụng `doNothing().when(spy).send(...)`; muốn tùy biến hành vi thì dùng `doAnswer(...)`. Đừng chuyển máy móc mọi `thenReturn` thành `doReturn` khi gặp `void`.

`thenThrow(...)` và `doThrow(...).when(...)` cũng có khác biệt tương tự về **thời điểm đánh giá lời gọi**: dạng `doThrow` hữu ích khi cần tránh thực thi phương thức thật của spy trong giai đoạn stubbing.

## 9. Những lỗi thường gặp

**1. Dùng `when(spy.method())` khi phương thức thật có tác dụng phụ.** Spy có thể chạy logic thật trong lúc khai báo và gây lỗi trước khi test bắt đầu. Khi cần spy, cân nhắc `doReturn`; tốt hơn nữa, xem dependency có thể được mock qua interface hay không.

**2. Dùng `doReturn` ở mọi nơi vì tưởng nó luôn tốt hơn.** Trên mock thông thường, dạng `when(...).thenReturn(...)` dễ đọc hơn và có kiểm tra kiểu lúc biên dịch tốt hơn.

**3. Nghĩ `doReturn` sẽ ngăn mọi phương thức thực của spy chạy.** Nó chỉ kiểm soát lời gọi được stub; lời gọi khác không khớp vẫn có thể chạy code thật.

**4. Mong `doReturn` khắc phục lỗi plugin/Byte Buddy hoặc mock maker.** Hai API stubbing không thay đổi cơ chế tạo mock. Nếu Mockito không tạo được spy/mock, cần kiểm tra runtime classpath và cấu hình mocking trước.

**5. Trộn giá trị thật với matcher trong một lời gọi.** `doReturn(8).when(gateway).available(anyString())` là hợp lệ cho method một đối số, nhưng với nhiều đối số phải dùng matcher cho tất cả nếu đã dùng matcher cho một đối số.

**6. Stub sai kiểu rồi trông chờ Mockito ép kiểu.** `doReturn(Object)` có thể qua biên dịch, nhưng Mockito không tự chuyển `Integer` thành `String` trong method trả `String`.

**7. Stub quá nhiều phương thức không được dùng.** Test khó đọc và có thể bị Mockito strict stubbing cảnh báo. `doReturn` không phải cách né kiểm tra unnecessary stubbing; hãy bỏ stub thừa và viết kịch bản rõ ràng.

**8. Verify mọi bước nội bộ sau khi stub.** Stubbing quy định *dependency trả gì*, còn `verify` kiểm tra *dependency được gọi như thế nào*. Không cần verify mọi cuộc gọi nếu assertion trên kết quả đã chứng minh yêu cầu. Sử dụng `ArgumentCaptor` khi cần xét dữ liệu gửi ra ngoài, tránh dùng để phụ thuộc vào chi tiết triển khai.

## 10. Checklist chọn cú pháp trong unit test

Trước khi viết stub, hãy tự hỏi:

1. **Đây là mock thông thường?** Ưu tiên `when(...).thenReturn(...)` với kết quả cố định.
2. **Đây là spy?** Xem phương thức thật có thể ném lỗi, thay đổi trạng thái, gọi mạng hoặc đọc file không. Nếu có, cân nhắc `doReturn(...).when(...)` hoặc thay spy bằng mock/fake phù hợp.
3. **Đã có stub ném exception cho cùng lời gọi?** Khi buộc phải ghi đè, `doReturn` giúp không kích hoạt stub cũ trong bước cấu hình.
4. **Kiểu kết quả có chính xác không?** `when/thenReturn` giúp compiler phát hiện nhiều trường hợp sai kiểu; với `doReturn` phải kiểm tra cẩn thận.
5. **Phương thức có `void` không?** Chọn `doNothing`, `doThrow` hoặc `doAnswer` theo nhu cầu, thay vì `doReturn`.
6. **Test đang chứng minh điều gì?** Stub dữ liệu cần thiết, assert hành vi quan sát được; chỉ verify tương tác thuộc hợp đồng.
7. **Có đang phụ thuộc vào chuỗi lời gọi hoặc trạng thái nội bộ?** Nếu test dễ hỏng sau một refactor hợp lệ, xem lại cách thiết kế test double và dữ liệu đầu vào.

### Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `when(spyList.get(0)).thenReturn("X")` có thể ném `IndexOutOfBoundsException` khi danh sách thật rỗng?

**Trả lời:** Java đánh giá `spyList.get(0)` trước khi `thenReturn` được cấu hình; spy có thể chạy phương thức thực ngay lúc stubbing.

**Câu 2.** Cú pháp nào phù hợp hơn để thay một stub đang ném exception cho cùng phương thức?

**Trả lời:** `doReturn(value).when(mock).method(...)`, vì nó không kích hoạt stub cũ lúc khai báo.

**Câu 3.** Có nên dùng `doReturn(123).when(repo).name(id)` nếu `name(id)` trả `String`?

**Trả lời:** Không. `doReturn` không đảm bảo kiểm tra kiểu tại compile time như `thenReturn(T)`; Mockito có thể báo `WrongTypeOfReturnValue` lúc chạy.

**Câu 4.** Khi một mock thường có method trả `void`, cần làm gì để method không gọi hệ thống bên ngoài?

**Trả lời:** Lời gọi `void` trên mock thường mặc định không làm gì. Chỉ thêm stubbing khi cần mô phỏng hành vi đặc biệt, chẳng hạn `doThrow` để mô phỏng lỗi; dùng `verify` nếu hành vi gửi là hợp đồng cần kiểm tra.

**Ghi nhớ:** `when(...).thenReturn(...)` là lựa chọn mặc định sáng sủa và an toàn kiểu hơn cho mock thường. `doReturn(...).when(...)` đặc biệt hữu ích khi **không muốn phương thức của spy hoặc stub cũ chạy trong lúc khai báo**. Cả hai chỉ định giá trị dependency trả về; chất lượng unit test vẫn đến từ việc stub đúng điều kiện nghiệp vụ, assert kết quả quan sát được và kiểm tra tương tác vừa đủ để không tạo test dễ vỡ khi refactor.
