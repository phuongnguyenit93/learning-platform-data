# RETURNS_SMART_NULLS và khả năng hỗ trợ tìm nguồn lỗi

> **Chương:** Hành vi mặc định. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này giải thích khi nào Mockito trả `null`, khi nào `RETURNS_SMART_NULLS` tạo một đối tượng chẩn đoán, cách đọc `SmartNullPointerException` để tìm lời gọi **chưa được stubbing**, và các giới hạn cần biết. Đây là nền tảng để dùng test double, stubbing, argument matcher, `verify` và `ArgumentCaptor` có chủ đích mà không làm unit test Java dễ vỡ khi refactor.

## 1. Vấn đề: lời gọi mock chưa được stub gây lỗi ở một vị trí khác

Hãy hình dung `ShippingStatusService` cần gọi `OrderApi.load(orderId)` để lấy thông tin đơn hàng. Nếu test tạo một Mockito mock cho `OrderApi` nhưng **quên cấu hình câu trả lời** của `load`, trong cấu hình thông thường, phương thức trả về một đối tượng tùy biến có thể nhận `null`. Khi service tiếp tục gọi `details.state()`, Java sẽ ném `NullPointerException`.

Dấu vết lỗi ban đầu có thể chỉ vào dòng đang sử dụng `details` trong service. Người viết test phải lần ngược lại xem dữ liệu `null` đến từ đâu, liệu service xử lý sai hay test chưa stub đúng dependency.

`RETURNS_SMART_NULLS` là một **default answer** của Mockito được thiết kế để trợ giúp việc chẩn đoán trường hợp này: thay vì trả `null` cho một số kiểu đối tượng **có thể mock được**, nó trả về một *smart null*. Khi code thử sử dụng smart null bằng cách gọi phương thức của nó, Mockito ném `SmartNullPointerException` có thông tin về lời gọi mock chưa được stub ban đầu.

Điều cốt lõi:

- **`RETURNS_SMART_NULLS` không tự tìm ra dữ liệu nghiệp vụ chính xác.** Nó chỉ giúp phát hiện và truy vết lời gọi thiếu stub.
- **Không phải mọi giá trị trả về đều là smart null.** Kiểu nguyên thủy, một số kiểu giá trị và tập hợp có thể nhận giá trị mặc định khác; một số kiểu không mock được vẫn trả `null`.
- **Không có lỗi ngay tại thời điểm trả về smart null.** Thường lỗi chỉ xảy ra khi SUT gọi phương thức trên đối tượng chẩn đoán đó.
- **Thông báo và stack trace là dữ liệu hỗ trợ debug**, không phải contract để test so sánh nguyên văn.

## 2. Cơ chế default answer trong Mockito

Khi mock nhận một lời gọi **không khớp với stub nào đã cấu hình**, Mockito dùng `Answer` mặc định của mock để tạo giá trị trả về. Mặc định thông dụng của `mock(Type.class)` là `RETURNS_DEFAULTS`; một lựa chọn khác là `RETURNS_SMART_NULLS`.

| Trường hợp | `RETURNS_DEFAULTS` | `RETURNS_SMART_NULLS` |
| --- | --- | --- |
| Phương thức trả `int` hoặc `boolean` | Giá trị như `0` hoặc `false` | Vẫn dùng giá trị mặc định tương ứng, không tạo smart null cho primitive. |
| Phương thức trả một số kiểu chuẩn có giá trị rỗng, như collection/`Optional` ở bản Mockito hỗ trợ | Có thể trả đối tượng rỗng thay vì `null` | Ưu tiên trả giá trị rỗng thông thường trước khi xét smart null. |
| Phương thức trả interface tùy biến **mock được** như `OrderDetails`, chưa có stub | Thông thường `null` | Có thể trả một smart null để báo rõ lỗi khi dùng. |
| Phương thức trả kiểu không thể mock trong runtime/mock maker hiện tại | Có thể là `null` | Không bảo đảm tạo được smart null; có thể vẫn `null`. |
| Lời gọi có stub khớp, ví dụ `thenReturn(details)` | Trả giá trị đã stub | Trả cùng giá trị đã stub; default answer không được dùng cho lời gọi này. |

**Lưu ý về phiên bản:** Danh mục kiểu trả về có giá trị rỗng, khả năng mock lớp `final` và thông điệp lỗi có thể khác theo phiên bản Mockito, mock maker và JDK. Vì vậy, dùng interface tùy biến trong ví dụ để minh họa phần cốt lõi của smart null, và không suy luận rằng *mọi* phương thức trả object đều có smart null.

### So sánh luồng lỗi

```text
SUT gọi api.load("O-42"), nhưng test chưa stub
             |
    +--------+-------------------+
    |                            |
RETURNS_DEFAULTS           RETURNS_SMART_NULLS
    |                            |
load(...) trả null         load(...) trả smart null
    |                            |
SUT gọi details.state()    SUT gọi details.state()
    |                            |
Java NullPointerException  Mockito SmartNullPointerException
ở vị trí dùng null          kèm gợi ý vị trí lời gọi chưa stub
```

Một smart null là **đối tượng dành cho chẩn đoán**, không phải `OrderDetails` hợp lệ. Đừng dùng nó làm dữ liệu thực cho thuật toán.

## 3. Ví dụ Java: SUT thật và một dependency có thể mock

Mã ví dụ dùng **Java 17 trở lên** và JUnit Jupiter. Đặt tệp `src/main/java/training/mockdefaults/ShippingStatusService.java`:

```java
package training.mockdefaults;

import java.util.Objects;

interface OrderDetails {
    String state();
}

interface OrderApi {
    OrderDetails load(String orderId);
}

public final class ShippingStatusService {
    private final OrderApi api;

    public ShippingStatusService(OrderApi api) {
        this.api = Objects.requireNonNull(api, "api");
    }

    public String labelFor(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        OrderDetails details = api.load(orderId);
        return "Trạng thái: " + details.state();
    }
}
```

**Ranh giới kiểm thử:** `ShippingStatusService` là *system under test (SUT)* và phải chạy mã thật; `OrderApi` là collaborator được thay bằng test double. Trong một tình huống hoàn chỉnh, contract của `load` có thể yêu cầu trả kết quả hợp lệ, trả `null` khi không tìm thấy hoặc ném ngoại lệ. Ví dụ hiện tại cố ý để `details.state()` truy cập một tham chiếu chưa được kiểm tra nhằm làm rõ hành vi default answer; production code thực tế cần xử lý tình huống “không tìm thấy” theo contract nghiệp vụ riêng.

## 4. Test so sánh mặc định và RETURNS_SMART_NULLS

Đặt tệp `src/test/java/training/mockdefaults/ShippingStatusServiceTest.java`:

```java
package training.mockdefaults;

import org.junit.jupiter.api.Test;
import org.mockito.Answers;
import org.mockito.exceptions.verification.SmartNullPointerException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ShippingStatusServiceTest {

    @Test
    void mockMacDinhTraNullChoInterfaceChuaStub() {
        OrderApi api = mock(OrderApi.class);
        ShippingStatusService sut = new ShippingStatusService(api);

        assertNull(api.load("O-42"));

        // Lỗi Java: SUT gọi state() trên null.
        assertThrows(NullPointerException.class,
                () -> sut.labelFor("O-42"));
    }

    @Test
    void smartNullChiBaoLoiKhiDuocSuDung() {
        OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
        ShippingStatusService sut = new ShippingStatusService(api);

        // OrderDetails là interface mock được: nhận smart null.
        OrderDetails unstubbed = api.load("O-42");
        assertNotNull(unstubbed);

        // Chỉ khi SUT gọi state() trên smart null, Mockito báo lỗi.
        assertThrows(SmartNullPointerException.class,
                () -> sut.labelFor("O-42"));
    }

    @Test
    void stubDungThiServiceTraKetQuaNghiepVu() {
        OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
        OrderDetails details = mock(OrderDetails.class);
        when(api.load("O-42")).thenReturn(details);
        when(details.state()).thenReturn("READY");

        ShippingStatusService sut = new ShippingStatusService(api);

        assertEquals("Trạng thái: READY", sut.labelFor("O-42"));
    }
}
```

**Đọc từng test:**

1. `mock(OrderApi.class)` sử dụng default answer thông dụng. `load("O-42")` chưa stub trả `null`, nên gọi `details.state()` từ code thật dẫn tới `NullPointerException`.
2. `mock(OrderApi.class, Answers.RETURNS_SMART_NULLS)` tạo mock với câu trả lời thông minh cho lời gọi thiếu stub. `OrderDetails` là interface nên mock maker thông thường có thể tạo smart null. Việc **chỉ nhận giá trị** chưa gây lỗi; gọi `state()` trên giá trị đó sẽ gây `SmartNullPointerException`.
3. Khi đã khai báo `when(api.load("O-42")).thenReturn(details)` và `when(details.state()).thenReturn("READY")`, Mockito trả kết quả stub; SUT hoạt động như mong đợi. Lúc này không còn cần smart null cho đường gọi được kiểm soát.

Hai test đầu cố ý mong đợi ngoại lệ **để minh họa kỹ thuật**. Trong unit test nghiệp vụ thông thường, bạn nên chuẩn bị dữ liệu đầy đủ và khẳng định hành vi mong đợi; đừng viết test chỉ nhằm “chứng minh” một smart null đã xuất hiện ở production path.

### Một lưu ý khi sao chép ví dụ

Trong code hiện tại, `OrderDetails` và `OrderApi` là hai interface package-private nằm cùng tệp với `ShippingStatusService` để ví dụ ngắn gọn. Với dự án thật, có thể tách chúng thành các tệp riêng trong cùng package nếu hệ thống có tổ chức như vậy.

Cấu hình test cần có `org.junit.jupiter:junit-jupiter` và `org.mockito:mockito-core` ở test classpath. Nếu sử dụng annotation `@Mock`, nên tích hợp `mockito-junit-jupiter`. Không cần `MockitoExtension` chỉ để gọi trực tiếp `Mockito.mock(...)` như ví dụ trên.

## 5. Cách bật smart null qua @Mock và MockSettings

Có ba cách phổ biến để khai báo default answer cho một mock cụ thể.

**Cách 1 — Tạo mock trực tiếp:**

```java
OrderApi api = Mockito.mock(
        OrderApi.class,
        Answers.RETURNS_SMART_NULLS
);
```

**Cách 2 — Dùng @Mock và MockitoExtension trong JUnit Jupiter:**

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@ExtendWith(MockitoExtension.class)
class SmartNullAnnotationTest {
    @Mock(answer = Answers.RETURNS_SMART_NULLS)
    OrderApi api;

    @Test
    void chuaStubThiTraSmartNullChoInterface() {
        assertNotNull(api.load("O-42"));
    }
}
```

**Cách 3 — Dùng withSettings():**

```java
OrderApi api = Mockito.mock(
        OrderApi.class,
        Mockito.withSettings().defaultAnswer(Answers.RETURNS_SMART_NULLS)
);
```

Ba cách mô tả **cùng một ý định trên một mock**. Không cần khai báo chúng đồng thời. Không nên bật smart null trên mọi mock của cả dự án chỉ vì muốn log lỗi đẹp hơn; hãy chọn nó khi cách truy vết lời gọi chưa stub thực sự có ích.

Khi `@Mock` do `MockitoExtension` khởi tạo, bạn vẫn có thể stub như bình thường. Annotation `@InjectMocks` (nếu sử dụng) chỉ hỗ trợ lắp ghép các mock vào SUT **thật**, không làm SUT trở thành mock hay thay đổi default answer của các dependency.

## 6. Đọc SmartNullPointerException để tìm nguyên nhân

`SmartNullPointerException` thường giúp bạn trả lời **hai câu hỏi khác nhau**:

1. **Vị trí sử dụng sai:** code đã gọi phương thức trên smart null ở đâu?
2. **Nguồn smart null:** lời gọi nào tới Mockito mock trước đó **không được stub** và đã cung cấp smart null?

Ví dụ khi test gọi `sut.labelFor("O-42")`, thông tin chẩn đoán có thể chỉ ra lời gọi `OrderApi.load("O-42")` trong `ShippingStatusService` và dòng SUT tiếp tục dùng `state()`. Văn bản cụ thể của message/stack trace khác nhau tùy phiên bản Mockito, nên đoạn sau chỉ minh họa ý nghĩa:

```text
SmartNullPointerException
  - Đối tượng được dùng ở: ShippingStatusService.labelFor(...)
  - Nguồn chưa được stub: api.load("O-42")
  - Test liên quan: ShippingStatusServiceTest.smartNullChiBaoLoiKhiDuocSuDung(...)
```

**Quy trình truy vết thực tế:**

1. Tìm **lời gọi đến dependency mock** trong stack trace hoặc thông báo Mockito. Trong ví dụ, đó là `api.load("O-42")`.
2. Kiểm tra test đã stub đúng phương thức, đúng mock instance và **đúng đối số** chưa. `when(api.load("O-43"))` không khớp với lời gọi `api.load("O-42")`.
3. Kiểm tra SUT có thực sự nhận **chính mock đã được stub** hay không. Nếu code production tự tạo `new HttpOrderApi(...)` bên trong, stub của mock trong test sẽ không có tác dụng.
4. Xem xét xem thiếu stub là **lỗi thiết lập test** hay là **nhánh nghiệp vụ chưa xử lý**. Đừng chỉ thêm `thenReturn(...)` để che một trường hợp mà production cần xử lý.
5. Khi sửa xong, **assert kết quả nghiệp vụ**; chỉ dùng `verify` nếu tương tác là phần contract thật sự.

**Không nên assert nguyên văn thông báo SmartNullPointerException.** Chuỗi này được thiết kế để hỗ trợ lập trình viên và có thể thay đổi giữa các phiên bản Mockito. Kiểm chứng hành vi qua output/ngoại lệ miền nghiệp vụ sẽ bền vững hơn.

### Phân biệt lỗi do stub sai đối số

Ví dụ:

```java
OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);

OrderDetails details = mock(OrderDetails.class);
when(api.load("O-99")).thenReturn(details); // Stub cho mã khác.

ShippingStatusService sut = new ShippingStatusService(api);
sut.labelFor("O-42"); // Không khớp stub, nên có thể nhận smart null.
```

Hãy đọc phương thức thật mà SUT gọi và đối số thực tế trước khi dùng `anyString()` để “sửa” lỗi. Matcher rộng có thể làm test xanh nhưng che việc service truyền sai ID. Nếu yêu cầu cần đúng `O-42`, giữ stubbing cụ thể hoặc dùng `eq("O-42")` khi kết hợp nhiều matcher.

## 7. Giới hạn quan trọng của RETURNS_SMART_NULLS

### 7.1. Không phải lúc nào cũng trả smart null

Đối với kiểu nguyên thủy như `int`, `boolean`, Mockito có giá trị mặc định phù hợp; một số kiểu như collection, `Optional` hoặc các kiểu giá trị phổ biến cũng có quy tắc trả rỗng riêng tùy bản Mockito. Cơ chế smart null chỉ áp dụng khi cần và khi **kiểu trả về có thể mock**.

Nếu kiểu trả về không thể mock bằng mock maker/runtime hiện tại, `RETURNS_SMART_NULLS` có thể trở về `null`. Không thể lấy việc “không có SmartNullPointerException” làm bằng chứng toàn bộ lời gọi đã được stub.

### 7.2. Smart null có thể đổi nhánh if-null

Giả sử SUT có hợp đồng “không tìm thấy đơn hàng thì API trả `null`”:

```java
OrderDetails details = api.load(orderId);

if (details == null) {
    return "Không tìm thấy";
}

return details.state();
```

Nếu test **không stub** `load` mà dùng `RETURNS_SMART_NULLS`, nó có thể nhận một đối tượng smart null **khác `null`**, đi qua nhánh `details == null` và chỉ báo lỗi khi gọi `state()`. Kết quả này phản ánh default answer của mock, không khẳng định nhánh xử lý `null` của SUT sai.

Để kiểm thử đường “không tìm thấy”, **stub rõ ý định**:

```java
when(api.load("O-missing")).thenReturn(null);
assertEquals("Không tìm thấy", sut.labelFor("O-missing"));
```

Đoạn minh họa trên giả định `sut.labelFor` đã được thiết kế có nhánh xử lý `null` như code ngay phía trên; nó **khác** phiên bản `ShippingStatusService` đầy đủ ở mục 3 chưa có nhánh này. Trong bài tập, cần thêm nhánh vào SUT trước khi dùng assertion đó.

### 7.3. Smart null không thay thế strict stubbing

`MockitoExtension` thường tích hợp cách kiểm tra stub thừa hoặc không khớp theo chính sách strictness được cấu hình. Những lỗi như `UnnecessaryStubbingException` báo rằng bạn đã khai báo stub không dùng. `RETURNS_SMART_NULLS` giải quyết một câu hỏi khác: **nếu có lời gọi không khớp stub, đối tượng được trả ra giúp tìm nguồn lỗi thế nào?**

Không dùng smart null để tránh sửa stub sai, cũng không chuyển tất cả test sang lenient chỉ vì một số lời gọi không được dùng.

### 7.4. Smart null khác RETURNS_DEEP_STUBS

| Cơ chế | Mục tiêu | Khi chuỗi gọi chưa được stub |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Trả giá trị mặc định thông thường | Có thể gặp `NullPointerException` ở bước kế tiếp. |
| `RETURNS_SMART_NULLS` | **Báo nguồn lỗi tốt hơn** khi một kết quả mockable thiếu stub bị sử dụng | Có thể phát sinh `SmartNullPointerException` khi gọi phương thức trên smart null. |
| `RETURNS_DEEP_STUBS` | Tự tạo mock cho các tầng của lời gọi liên tiếp | Một số chuỗi gọi có thể chạy tiếp trên mock lồng nhau, nhưng test dễ bám vào cấu trúc collaborator. |

Đừng dùng `RETURNS_DEEP_STUBS` chỉ để “chữa” `SmartNullPointerException`. Nếu test phải viết `when(client.customer().address().country()).thenReturn("VN")`, hãy xem xét việc SUT có đang biết quá sâu về cấu trúc phía trong của collaborator không. Một interface có ý nghĩa như `customerCountry(customerId)` thường dễ mock và ít chịu ảnh hưởng từ refactor hơn nếu phù hợp trách nhiệm nghiệp vụ.

### 7.5. Một smart null không phải spy và cũng không phải fake

- **Mock:** đối tượng giả để cấu hình phản hồi và ghi nhận lời gọi.
- **Stub:** cách cung cấp dữ liệu đã lập trình sẵn cho SUT.
- **Fake:** implementation giản lược nhưng hoạt động được, ví dụ repository lưu trong bộ nhớ.
- **Spy:** dựa vào hành vi của đối tượng thật và có thể gọi phương thức thật nếu chưa stub.
- **Smart null:** giá trị chẩn đoán do **default answer của mock** tạo ra cho lời gọi chưa stub, không đại diện cho dữ liệu nghiệp vụ và không thay thế fake hay spy.

Cụm “smart null” dễ gây hiểu nhầm: nó không có khả năng suy đoán ý định của người viết test; chỉ giúp chỉ điểm thiếu stubbing.

## 8. Không biến test thành bài kiểm tra mọi tương tác

Khi `RETURNS_SMART_NULLS` chỉ ra một lời gọi chưa stub, người học có thể phản ứng bằng cách stub tất cả phương thức và thêm hàng loạt `verify`. Điều đó thường làm unit test khó bảo trì:

```java
// Ví dụ minh họa cách test bị gắn vào từng bước triển khai:
verify(api).load("O-42");
verify(details).state();
verifyNoMoreInteractions(api, details);
```

Nếu yêu cầu chỉ là “hiển thị trạng thái READY”, assertion sau đã trực tiếp bảo vệ kết quả:

```java
assertEquals("Trạng thái: READY", sut.labelFor("O-42"));
```

Một lần refactor hợp lệ có thể thay `state()` bằng dữ liệu đã được ánh xạ từ trước, hoặc gộp các bước lấy dữ liệu mà kết quả hiển thị vẫn đúng. Test chỉ khẳng định kết quả có khả năng thích nghi hơn với thay đổi nội bộ.

**Khi nên verify:** tương tác là một phần yêu cầu, chẳng hạn “không lưu biên nhận nếu gateway thất bại” hoặc “gửi đúng một thông báo khi đặt hàng thành công”. Khi đó `verify(repository).save(expected)` hay `verifyNoInteractions(repository)` có ý nghĩa. `ArgumentCaptor` hữu ích nếu cần kiểm tra một đối tượng do SUT tạo rồi chuyển vào collaborator, nhưng nếu đối số có `equals` rõ ràng thì `verify(...).save(expected)` thường đủ.

**Khi nên sửa thiết kế:** smart null lặp đi lặp lại chỉ ra SUT phải gọi qua nhiều tầng dependency hoặc tự tạo collaborator bên trong. Có thể dùng constructor injection, factory hay adapter hợp lý, thay vì thêm nhiều stub/spy để qua test.

## 9. Những lỗi thường gặp khi sử dụng

| Triệu chứng | Nguyên nhân cần xét | Hướng giải quyết |
| --- | --- | --- |
| `SmartNullPointerException` tại một dòng sử dụng DTO | Mock trước đó trả smart null vì thiếu stub hoặc stub không khớp | Tìm lời gọi được báo, kiểm tra mock instance và đối số, stub đúng dữ liệu cần thiết. |
| `NullPointerException` thông thường dù đã bật `RETURNS_SMART_NULLS` | Return type có thể không mock được; `null` đến từ nguồn khác; hoặc code tự trả `null` rõ ràng | Xem stack trace và kiểu giá trị; không giả định mọi null đều được thay bằng smart null. |
| Test nhánh “not found” không hoạt động như trước | Smart null khác `null`, thay đổi kết quả kiểm tra `== null` | Stub `thenReturn(null)` rõ ràng cho kịch bản không tìm thấy. |
| `UnnecessaryStubbingException` | Có stub không dùng dưới strict stubbing | Xóa stub thừa hoặc đặt stub ở kịch bản cần; không coi đây là lỗi agent. |
| `Wanted but not invoked` | Verify sai mock, đối số hoặc SUT đã đổi luồng gọi | Kiểm tra contract trước; giảm verify không có ý nghĩa nghiệp vụ. |
| `NotAMockException` khi `verify(sut)` | SUT thật tạo bằng constructor hoặc `@InjectMocks` không phải Mockito mock | Assert kết quả SUT và verify collaborator mock khi hợp lý. |
| Test pass dù thiếu stub cho primitive | Default answer trả `0`/`false`, tình cờ trùng kỳ vọng | Assert đầy đủ nhánh nghiệp vụ; stub phản hồi có ý nghĩa và cân nhắc test âm. |
| Nhiều tầng gọi bắt buộc deep stubs | SUT phụ thuộc chặt vào cấu trúc đối tượng từ collaborator | Đánh giá interface/adapter có ý nghĩa, ưu tiên test theo hành vi. |

Một lỗi môi trường như “không khởi tạo được inline Byte Buddy mock maker” khác với lỗi smart null: vấn đề đó liên quan JDK, Mockito mock maker hoặc instrumentation khi **tạo mock**, trước cả khi giá trị trả về của lời gọi được sử dụng.

## 10. Bài thực hành có hướng dẫn

### Bài A — Quan sát sự khác biệt giữa hai default answer

Dùng `ShippingStatusService` ở mục 3. Tạo hai test riêng:

1. `mock(OrderApi.class)` rồi gọi `sut.labelFor("O-42")` khi chưa stub.
2. `mock(OrderApi.class, Answers.RETURNS_SMART_NULLS)` rồi gọi cùng hàm.

Ghi nhận **kiểu ngoại lệ**, vị trí Java/Mockito báo lỗi và lời gọi mock chưa stub. Giải thích tại sao việc bật smart null giúp chẩn đoán nhưng không sửa lỗi thiết lập test.

**Tiêu chí đạt:** bạn chỉ ra được `api.load("O-42")` là nguồn dữ liệu thiếu và `details.state()` là điểm sử dụng dữ liệu đó.

### Bài B — Stub sai tham số

Viết test có:

```java
OrderApi api = mock(OrderApi.class, Answers.RETURNS_SMART_NULLS);
OrderDetails details = mock(OrderDetails.class);

when(api.load("O-99")).thenReturn(details);
when(details.state()).thenReturn("READY");

ShippingStatusService sut = new ShippingStatusService(api);
sut.labelFor("O-42");
```

Sau khi xem `SmartNullPointerException`, hãy sửa **mã đơn hàng** trong stub hoặc hành vi SUT đúng với yêu cầu. Không thay bằng `anyString()` nếu yêu cầu thực sự cần đúng ID `O-42`.

### Bài C — Kiểm thử nhánh không tìm thấy

Mở rộng `ShippingStatusService.labelFor` để nhận diện `api.load(orderId) == null` và trả `"Không tìm thấy"`. Viết test với smart-null mock nhưng **stub `load("O-missing")` trả `null` rõ ràng**, rồi assert kết quả. Giải thích vì sao không thể dựa vào default answer để tạo nhánh này.

### Bài D — Phân biệt các kiểu trả về mặc định

Thử các phương thức chưa stub trả `int`, `boolean`, `List<String>` và `OrderDetails`. Quan sát giá trị trả về ở phiên bản Mockito đang dùng, chỉ ra những trường hợp không tạo smart null và vì sao test “vô tình xanh” vẫn có thể xảy ra khi logic coi `0` hoặc tập hợp rỗng là dữ liệu thật.

### Bài E — Chọn giữa smart null, stub và fake

Một `OrderService` có test cần **nhiều thao tác lưu/tìm**. Bạn có thể dùng mock repository với các stub cụ thể hoặc fake repository trong bộ nhớ. Hãy giải thích vì sao fake có thể rõ hơn cho nhiều kịch bản trạng thái, còn `RETURNS_SMART_NULLS` chỉ hỗ trợ phát hiện một số đường gọi chưa stub chứ không biến mock thành kho dữ liệu hoạt động được.

## 11. Checklist trước khi dùng RETURNS_SMART_NULLS

- [ ] Tôi đã xác định **SUT thật** và dependency đang được mock.
- [ ] Tôi hiểu rằng `RETURNS_SMART_NULLS` là **default answer** cho lời gọi chưa stub, không phải cách tự sinh dữ liệu hợp lệ.
- [ ] Kiểu trả về mà tôi muốn chẩn đoán có thể mock được trong phiên bản Mockito/runtime hiện tại.
- [ ] Khi gặp `SmartNullPointerException`, tôi kiểm tra **nguồn lời gọi thiếu stub**, đối số và mock instance trước khi sửa.
- [ ] Tôi dùng `thenReturn(null)` rõ ràng khi muốn kiểm thử contract trả `null`.
- [ ] Tôi không dựa vào message nguyên văn hoặc chính sự xuất hiện của smart null để khẳng định hành vi nghiệp vụ.
- [ ] Tôi tránh stub thừa và verify mọi cuộc gọi chỉ nhằm dập tắt lỗi chẩn đoán.
- [ ] Tôi cân nhắc sửa ranh giới dependency nếu test liên tục cần deep stubs hoặc mock nhiều chi tiết triển khai.

**Kết luận:** `RETURNS_SMART_NULLS` là lựa chọn chẩn đoán hữu ích khi một mock trả về đối tượng chưa được stub và SUT dùng tiếp kết quả đó. Nó giúp làm rõ **lời gọi nào tạo ra giá trị thiếu** và **giá trị bị sử dụng ở đâu**; không bảo đảm phát hiện mọi trường hợp thiếu stub, không đại diện cho dữ liệu nghiệp vụ và không thay thế assertion. Dùng nó để tìm nguyên nhân, rồi sửa đúng stub hoặc xử lý nghiệp vụ; giữ test tập trung vào hành vi công khai để vẫn bền khi refactor.

