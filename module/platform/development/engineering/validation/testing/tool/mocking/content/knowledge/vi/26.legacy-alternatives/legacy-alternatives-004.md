# PowerMock: nhu cầu lịch sử và các ràng buộc về classloader

## Mục tiêu học tập

Trong unit test Java, **Mockito** được dùng để thay các dependency bằng mock, khai báo phản hồi, đối sánh đối số và kiểm chứng tương tác. Nhưng nhiều hệ thống Java cũ không được thiết kế để inject dependency: chúng gọi **phương thức `static`**, trực tiếp viết **`new LegacyClient()`**, sử dụng class hoặc method `final`, hoặc chứa logic trong những đoạn khởi tạo khó cô lập. **PowerMock** ra đời để xử lý một số trường hợp vốn rất khó hoặc chưa được Mockito truyền thống hỗ trợ.

PowerMock có ích về mặt lịch sử, nhưng đi kèm một ranh giới kỹ thuật quan trọng: nó có thể dùng **classloader riêng và biến đổi bytecode** để điều khiển những lớp được tải cho test. Khi hệ sinh thái chuyển sang JVM có module mạnh hơn, Mockito inline mocking và JUnit Jupiter, chính cơ chế này tạo ra nhiều vấn đề tương thích.

Trong chương **Công cụ khác và mã cũ**, bài học giúp bạn:

- Nhận diện **nhu cầu lịch sử** dẫn đến việc sử dụng PowerMock trong bộ test Java legacy.
- Hiểu mô hình **`PowerMockRunner` + `@PrepareForTest` + PowerMockito API** thường gặp trong JUnit 4.
- Giải thích classloader ảnh hưởng đến **định danh class, liên kết kiểu, reflection và instrumentation** như thế nào.
- Viết một test ví dụ có `mockStatic(...)` và `whenNew(...)`, đồng thời biết giới hạn của các lời kiểm chứng ấy.
- Phân biệt **PowerMock**, **Mockito scoped static/constructor mocks**, **mock instance** và **dependency injection**.
- Đọc lỗi thường gặp như `ClassNotPreparedException`, `ClassCastException`, `NoClassDefFoundError` và lỗi quyền truy cập module mà không sửa bừa JVM flags.
- Đánh giá khi nào nên giữ test legacy tạm thời, khi nào nên **di trú** sang Mockito hiện đại hoặc tách adapter/factory.
- Thiết kế unit test tập trung vào **đầu ra và tương tác có ý nghĩa nghiệp vụ**, tránh test dễ vỡ khi refactor.

> Phạm vi phiên bản: các đoạn **PowerMock** dưới đây minh họa phong cách **JUnit 4 + PowerMock/PowerMockito + Mockito phiên bản tương thích** trong code legacy. Chúng **không cam kết** chạy nguyên trạng trên mọi JDK hiện đại hoặc mọi bản Mockito mới. Các ví dụ Mockito thay thế được viết theo API Mockito có hỗ trợ scoped static/constructor mocking trên JVM tương thích.

## 1. PowerMock xuất hiện để giải quyết vấn đề gì?

Trước khi các cơ chế mock hiện đại trở nên phổ biến, một số giới hạn thường gặp trong test Java là:

- Mockito truyền thống chủ yếu mock **instance method** trên những đối tượng có thể thay thế.
- Một phương thức `static` như `GlobalRates.taxPercent()` không được gọi qua một instance mock.
- Code viết trực tiếp `new PaymentGateway()` bên trong SUT tự tạo dependency, khiến test không có cách đơn giản truyền một mock vào.
- Class hoặc method `final` có thể không mock được với cơ chế proxy/subclass truyền thống.
- Một số lớp legacy gọi singleton, static factory hoặc code khởi tạo có side effect, làm test phụ thuộc môi trường ngoài.

PowerMock bổ sung những công cụ để **chặn hoặc biến đổi các lời gọi này** trong test. Nhưng khả năng mock những cấu trúc khó thay thế không tự khiến chúng trở thành thiết kế tốt; nó thường là giải pháp nhằm **bảo trì code chưa thể refactor ngay**.

| Nhu cầu | Cách legacy hay dùng với PowerMock | Phương án nên cân nhắc hiện nay |
|---|---|---|
| Mock method `static` | `PowerMockito.mockStatic(...)` | Mockito `mockStatic(...)` trong scope, hoặc inject adapter |
| Chặn lời gọi `new Client(...)` trong SUT | `PowerMockito.whenNew(...).withArguments(...).thenReturn(mock)` | Inject factory/`Supplier`, hoặc Mockito `mockConstruction(...)` có scope |
| Mock class/method `final` | PowerMock bytecode manipulation | Mockito MockMaker phù hợp, hoặc interface/adapter |
| Bỏ qua constructor/initializer khó kiểm soát | Cơ chế PowerMock đặc biệt, dễ phụ thuộc triển khai | Tách khởi tạo ra khỏi logic, inject dependency |
| Truy cập thành phần private nội bộ | Công cụ reflection/whitebox legacy | Kiểm thử qua public contract, tách trách nhiệm |
| Kiểm tra HTTP/database thật | **Không phải mục tiêu của mock** | Integration/contract test |

PowerMock không phải **fake repository** có trạng thái, không phải **spy** theo nghĩa luôn gọi method thật, và cũng không biến thao tác `static` bị mock thành kết nối ngoài thực sự. Nó chỉ thay đổi **đường đi thực thi trong phạm vi test**.

## 2. Một ví dụ legacy khó kiểm thử

Giả sử service phát hành hóa đơn gọi trực tiếp tiện ích thuế tĩnh rồi tạo một client ghi audit:

```java
final class LegacyTaxTable {
    private LegacyTaxTable() {}

    static int vatPercent() {
        return 8;
    }
}

class LegacyAuditClient {
    void send(String invoiceId, long totalCents) {
        // Trong ứng dụng thật: gọi một cổng audit bên ngoài.
        throw new IllegalStateException(
            "Legacy external audit should not run in a unit test"
        );
    }
}

final class LegacyInvoiceService {
    long issue(String invoiceId, long subtotalCents) {
        if (invoiceId == null || invoiceId.isBlank()
                || subtotalCents <= 0) {
            throw new IllegalArgumentException("Invalid invoice");
        }

        int percent = LegacyTaxTable.vatPercent();
        long taxCents =
            Math.multiplyExact(subtotalCents, percent) / 100;
        long totalCents =
            Math.addExact(subtotalCents, taxCents);

        new LegacyAuditClient().send(invoiceId, totalCents);
        return totalCents;
    }
}
```

Yêu cầu test: với hóa đơn `"INV-7"` và subtotal `10_000L`, giả lập thuế **10%**, kết quả phải là **`11_000L`**, đồng thời audit phải nhận đúng ID và tổng tiền **một lần**.

Khó khăn nằm ở **hai ranh giới không inject được**:

1. `LegacyTaxTable.vatPercent()` là lời gọi `static`, không đi qua interface/instance.
2. `new LegacyAuditClient()` xảy ra bên trong SUT, không có constructor parameter cho test truyền mock.

Một test chỉ gọi `new LegacyInvoiceService().issue(...)` sẽ chạm implementation thật. Tùy hệ thống, điều này có thể gây network I/O, ghi audit thật hoặc lỗi môi trường. Dùng PowerMock trong test legacy là một cách cô lập hai ranh giới đó mà chưa phải sửa SUT.

## 3. Mô hình thực thi của PowerMock: classloader và bytecode

Trong nhiều cấu hình cổ điển, PowerMock dùng **classloader được kiểm soát riêng** để tải và biến đổi những class được chỉ định. Nó có thể chỉnh các vị trí gọi method hoặc tạo object theo cách cho phép PowerMockito chặn chúng.

```mermaid
flowchart TD
    J["JUnit 4 runner"] --> P["PowerMockRunner"]
    P --> L["PowerMock-controlled classloader"]
    L --> B["Prepared classes / bytecode transformation"]
    B --> S["Legacy SUT: static call / new Client()"]
    S --> M["PowerMockito mocking expectations"]
    M --> A["JUnit assertions / verification"]
```

Hình này mô tả một **cơ chế lịch sử điển hình**, không có nghĩa mọi bản PowerMock và mọi MockMaker luôn hoạt động theo đúng một pipeline duy nhất.

Vì JVM định danh một class theo **tên nhị phân và classloader định nghĩa nó**, nên:

```text
com.example.LegacyClient, loader A
com.example.LegacyClient, loader B
```

có thể được coi là **hai kiểu khác nhau** ở runtime dù tên class giống hệt. Khi cùng một ứng dụng có Spring, logging, test runner hoặc thư viện cũng kiểm soát classloading, các ranh giới này dễ gây lỗi khó hiểu.

### Một class cùng tên có thể không cast được

Một thông báo dạng:

```text
ClassCastException: class com.example.Event cannot be cast to
class com.example.Event
```

nghe vô lý nếu chỉ nhìn tên. Nhưng khi phần chi tiết nêu hai classloader khác nhau, nó trở nên hợp lý: JVM không coi hai định nghĩa kiểu là cùng một class.

Không nên khắc phục bằng cách **ép kiểu khác**, chuyển hết sang `Object` hay bỏ assertion. Cần xác định class đã được load bởi ai, tại sao bị load lại và class nào thực sự cần PowerMock chuẩn bị.

## 4. Các thành phần thường gặp trong test PowerMock/JUnit 4

Ví dụ dự án legacy thường có tổ hợp khái niệm sau:

| Thành phần | Vai trò |
|---|---|
| `@RunWith(PowerMockRunner.class)` | Đăng ký runner JUnit 4 tích hợp PowerMock |
| `@PrepareForTest({...})` | Chỉ định class cần chuẩn bị để interception/bytecode transformation |
| `PowerMockito.mockStatic(SomeClass.class)` | Cấu hình mocking cho lời gọi static |
| `PowerMockito.when(SomeClass.method())` | Record stubbing trên static method đã mock |
| `PowerMockito.verifyStatic(SomeClass.class, times(1))` | Bắt đầu verification của một static call |
| `SomeClass.method()` ngay sau `verifyStatic` | Chỉ rõ static invocation được verify |
| `PowerMockito.whenNew(Client.class)...` | Chặn construction ở **call site đã được chuẩn bị** |
| `PowerMockito.verifyNew(...)` | Kiểm tra việc constructor được gọi theo điều kiện đã chuẩn bị |
| `Mockito.verify(instanceMock)...` | Verify instance mock mà `whenNew` trả lại |

Chú ý: đây là **API khác** với Mockito `MockedStatic.verify(() -> ...)` hoặc `MockedConstruction.constructed()`. Khi di trú, không thể chỉ thay tên method rồi giữ nguyên cơ chế runner/classloader.

### Vì sao có `@PrepareForTest`?

PowerMock phải biết **class nào được biến đổi** để intercept lời gọi:

- Khi mock `static` của `LegacyTaxTable`, trong cấu hình PowerMockito thông thường cần chuẩn bị **class chứa static method**.
- Khi chặn `new LegacyAuditClient()` bên trong `LegacyInvoiceService`, cần chuẩn bị **class thực hiện lời gọi `new`**, tức `LegacyInvoiceService`, không chỉ class của client.

Nhớ quy tắc thực hành:

> Với `whenNew`, tìm **nơi có biểu thức `new` thực thi**. Nếu bạn chỉ chuẩn bị class được tạo mà bỏ qua caller, interception có thể không diễn ra như mong đợi.

Thao tác khởi tạo class có thể đã xảy ra trước lúc test chuẩn bị mock, hoặc class đã được load bởi một loader khác; khi ấy annotation không tự bảo đảm mọi initialization effect đã được tránh.

## 5. Test JUnit 4 minh họa: static + constructor

Ví dụ sau dùng API kiểu PowerMock legacy. Chỉ đặt vào dự án **đã chọn bộ phiên bản PowerMock/Mockito/JUnit 4 tương thích** và test đã được cấu hình chạy bằng runner đó.

```java
import static org.junit.Assert.assertEquals;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.mockito.Mockito;
import org.powermock.api.mockito.PowerMockito;
import org.powermock.core.classloader.annotations.PrepareForTest;
import org.powermock.modules.junit4.PowerMockRunner;

@RunWith(PowerMockRunner.class)
@PrepareForTest({
    LegacyTaxTable.class,       // Static method cần chặn.
    LegacyInvoiceService.class  // Chứa lệnh new LegacyAuditClient().
})
public class LegacyInvoicePowerMockTest {

    @Test
    public void calculatesTaxAndAuditsOnce() throws Exception {
        // Given: mock static method.
        PowerMockito.mockStatic(LegacyTaxTable.class);
        PowerMockito.when(LegacyTaxTable.vatPercent())
            .thenReturn(10);

        // Given: mock instance sẽ được trả thay new Client().
        LegacyAuditClient audit =
            PowerMockito.mock(LegacyAuditClient.class);
        PowerMockito.whenNew(LegacyAuditClient.class)
            .withNoArguments()
            .thenReturn(audit);

        // When: SUT chạy code thật.
        long total = new LegacyInvoiceService()
            .issue("INV-7", 10_000L);

        // Then: kết quả nghiệp vụ.
        assertEquals(11_000L, total);

        // Verify lời gọi static theo giao thức PowerMockito.
        PowerMockito.verifyStatic(
            LegacyTaxTable.class, Mockito.times(1)
        );
        LegacyTaxTable.vatPercent();

        // Verify constructor được gọi và mock nhận audit.
        PowerMockito.verifyNew(
            LegacyAuditClient.class, Mockito.times(1)
        ).withNoArguments();
        Mockito.verify(audit, Mockito.times(1))
            .send("INV-7", 11_000L);
    }
}
```

**Đọc test theo thứ tự:**

1. Runner và `@PrepareForTest` cấu hình các class cần intercept **trước khi test chạy**.
2. `mockStatic` và `when(...).thenReturn(...)` xác định phản hồi cho `LegacyTaxTable.vatPercent()`.
3. `whenNew(...).withNoArguments().thenReturn(audit)` cho phép thay object được tạo ở call site của SUT.
4. Gọi **SUT thật** để kiểm tra validation và phép tính.
5. `assertEquals` bảo vệ tổng tiền; verification bảo vệ ranh giới gọi static, tạo client và audit.

Điểm dễ nhầm nhất là hai dòng:

```java
PowerMockito.verifyStatic(LegacyTaxTable.class, Mockito.times(1));
LegacyTaxTable.vatPercent();
```

Ở API này, **lời gọi static ngay sau `verifyStatic` là phần của câu lệnh kiểm chứng**, không phải một lần tính thuế nghiệp vụ mới. Đây là một cú pháp lịch sử dễ gây khó đọc, khác với scoped verification của Mockito hiện đại.

### Đừng nhầm test pass với gọi audit bên ngoài thật

`LegacyAuditClient` đã bị thay bằng mock khi constructor được intercept. `Mockito.verify(audit)...` chỉ chứng minh **mock nhận lời gọi đúng**. Nó không chứng minh HTTP/email/message broker thật đã hoàn thành giao dịch.

Nếu hệ thống muốn kiểm tra adapter audit thật, hãy viết integration/contract test riêng ở ranh giới phù hợp.

## 6. Tại sao test có thể fail dù logic nghiệp vụ không đổi?

PowerMock can thiệp sâu vào lớp và bytecode; vì vậy nhiều lỗi có thể đến từ **môi trường mocking** thay vì một assertion nghiệp vụ.

Các thay đổi tưởng như không quan trọng cũng có thể gây vấn đề:

- Chuyển một lời gọi `new LegacyAuditClient()` sang factory/helper khác khiến **call site thực sự** đổi sang class khác, trong khi `@PrepareForTest` vẫn chuẩn bị caller cũ.
- Đổi cách class được load trong test, ví dụ thêm Spring context, runtime proxy hoặc thư viện reflection.
- Nâng cấp JDK làm thay đổi cơ chế module, quyền truy cập và hỗ trợ bytecode.
- Nâng cấp Mockito hoặc MockMaker trong khi PowerMock adapter phụ thuộc API nội bộ của Mockito.
- Chạy JUnit Jupiter test nhưng vẫn mang annotation runner chỉ áp dụng cho JUnit 4.
- Chạy nhiều test dùng chung classloader và static state, hoặc dùng runner khác mà PowerMock chưa tích hợp phù hợp.

Vì vậy, bài test PowerMock legacy cần được **phân loại lỗi đúng** trước khi sửa production code.

## 7. Classloader và kiểu dữ liệu: những ràng buộc thực tế

### 7.1. Class identity, cast và reflection

JVM không chỉ dùng tên class để xác định kiểu; classloader định nghĩa nó cũng quan trọng. Nếu PowerMock tải/biến đổi một lớp bằng loader riêng trong khi thư viện khác kỳ vọng lớp do loader khác định nghĩa, có thể xuất hiện:

- `ClassCastException` hoặc `LinkageError` dù tên class trông giống nhau.
- Reflection tìm không thấy method/constructor mong đợi do object/class thuộc kiểu runtime khác.
- Annotation hoặc proxy framework gặp class khác loader so với class đang được quét.
- Serialization/deserialization hoặc việc đăng ký listener thất bại vì lớp không có cùng identity.

Không phải mọi lỗi như trên đều do PowerMock. Nhưng nếu lỗi chỉ xuất hiện **khi thêm runner/prepare annotation**, classloading là một giả thuyết cần kiểm tra.

### 7.2. Class nào nên được prepare?

Không phải càng thêm nhiều class vào `@PrepareForTest` càng tốt. Chuẩn bị quá rộng có thể tăng số lớp bị kiểm soát và làm khó tích hợp với framework.

**Nên làm:**

1. Xác định lời gọi khó cô lập: static method hay constructor.
2. Tìm đúng class **định nghĩa static method** hoặc **chứa lệnh new**.
3. Prepare phạm vi tối thiểu cần thiết.
4. Ghi rõ lý do để người bảo trì hiểu đường đi interception.
5. Nếu call site thường xuyên di chuyển, cân nhắc **factory/adapter** để tránh test phụ thuộc vị trí `new`.

### 7.3. `@PowerMockIgnore` không phải nút sửa mọi vấn đề

PowerMock có cơ chế cho phép **bỏ qua/delegate các package nhất định** cho classloader khác, thường gặp trong legacy test dưới dạng `@PowerMockIgnore(...)`.

Nó có thể giúp một số xung đột classloading, nhưng:

- Ignore quá rộng có thể khiến class bạn muốn intercept **không được biến đổi**.
- Nó không khắc phục mọi lỗi module của JDK mới.
- Nó không đảm bảo tương thích với mọi phiên bản Mockito, Spring hoặc bytecode library.
- Việc copy một danh sách package ignore từ diễn đàn vào dự án mà không hiểu đường đi classloader có thể che nguyên nhân thật.

Chỉ dùng cấu hình này sau khi đã xác định package/type gây xung đột và kiểm chứng trên đúng bộ phiên bản của dự án.

## 8. Ràng buộc Java 9+, JPMS và reflection

Từ Java 9, **Java Platform Module System (JPMS)** tăng ràng buộc khả năng truy cập vào các package/module. Nhiều kỹ thuật mocking/bytecode của các công cụ legacy có thể đụng các giới hạn này, nhất là khi chạy trên JDK mới.

Một thông báo điển hình có thể liên quan đến:

```text
java.lang.reflect.InaccessibleObjectException
Unable to make ... accessible:
module java.base does not "opens ..." to ...
```

Không nên kết luận ngay “logic Java bị lỗi”. Đây có thể là vấn đề **reflection/module access** của framework test. Các JVM flag như `--add-opens` đôi khi là biện pháp tương thích **có điều kiện**, nhưng:

- Phải biết **module/package nào** cần mở và vì sao.
- Không phải lỗi Mockito/PowerMock nào cũng giải quyết được bằng mở module.
- Mở rộng quyền truy cập có thể là cấu hình mong manh khi nâng JDK.
- Một cấu hình chạy được trên máy cá nhân chưa chắc chạy được trong CI/container.
- Những lỗi do **MockMaker/bytecode API không tương thích** không trở thành hợp lệ chỉ vì thêm `--add-opens`.

**Chiến lược tốt hơn:** tách test nghiệp vụ khỏi cơ chế interception phức tạp, dùng API Mockito scoped mocking trên JVM được hỗ trợ hoặc chuyển sang dependency injection khi có thể.

## 9. JUnit 4 runner và giới hạn khi chuyển sang JUnit 5

PowerMock legacy thường xuất hiện với:

```java
@RunWith(PowerMockRunner.class)
public class LegacyTest {
    @Test
    public void works() {
        // ...
    }
}
```

Trong khi JUnit Jupiter dùng:

```java
@ExtendWith(MockitoExtension.class)
class NewStyleTest {
    @Test
    void works() {
        // ...
    }
}
```

**`@RunWith` và `@ExtendWith` không tương đương.** `@RunWith(PowerMockRunner.class)` là cơ chế runner **JUnit 4**, không tự biến thành Jupiter extension khi thay import annotation.

Một số dự án có thể chạy JUnit 4 legacy tests qua **JUnit Vintage engine** trong môi trường JUnit Platform. Nhưng điều đó chỉ là **cách chạy test JUnit 4**; nó không biến PowerMock thành một extension Jupiter hay loại bỏ ràng buộc classloader/phiên bản.

Bản thân JUnit 4 còn giới hạn số runner trực tiếp gắn lên một test class bằng `@RunWith`. Khi test muốn dùng PowerMock runner đồng thời với runner của framework khác, cấu hình có thể trở nên khó phối hợp. Một số công cụ PowerMock có cơ chế tích hợp riêng, nhưng phải xét phiên bản và cách chạy; không nên coi chúng là thay thế phổ quát cho một test Jupiter đơn giản.

### Vì sao không nên nâng cấp bằng đổi annotation cơ học?

Giả sử test cũ dùng `@PrepareForTest` và `PowerMockito.whenNew`. Nếu chỉ đổi sang `@ExtendWith(MockitoExtension.class)` nhưng giữ `whenNew`, cơ chế classloader prepare do PowerMockRunner đảm nhiệm **không được kích hoạt chỉ vì MockitoExtension hiện diện**.

Một kế hoạch migration cần thay **cả cơ chế mocking** lẫn lifecycle test, không chỉ cú pháp JUnit.

## 10. Tương thích giữa PowerMock, Mockito và MockMaker

PowerMock thường tích hợp với framework mocking như Mockito. Sự tích hợp đó **không hoàn toàn độc lập phiên bản**: nó có thể phụ thuộc các API/hành vi nội bộ của Mockito và cơ chế tạo mock ở thời điểm thư viện được phát triển.

Trong khi đó, Mockito hiện đại có những khả năng trước đây cần PowerMock, chẳng hạn:

- Mock một số **final classes/methods** với MockMaker hỗ trợ.
- Mock `static` trong **scope** bằng `MockedStatic<T>`.
- Intercept construction trong **scope** bằng `MockedConstruction<T>`.

Đặc biệt, Mockito 5 trên JVM hỗ trợ cấu hình **inline mock maker** cho nhiều trường hợp. Điều này không đồng nghĩa “PowerMock + Mockito 5” là tổ hợp luôn chạy: các cơ chế MockMaker và mức độ tương thích API phải được kiểm tra riêng.

**Không nên giả định phiên bản từ tên artifact.** Với dự án thực, cần kiểm tra bộ phiên bản cụ thể của JDK, Mockito, PowerMock, JUnit và plugin/agent. Một test legacy đã chạy với Java 8/JUnit 4 không mặc nhiên chạy nguyên trạng với Java 17 hoặc Java 21.

### Những gì không nên làm khi gặp lỗi nâng cấp

- Không tự thêm nhiều dependency Mockito khác phiên bản để “thử cho chạy”.
- Không gắn mọi JVM flag được tìm thấy trên mạng vào cả test suite.
- Không chuyển toàn bộ test thành lenient/nice mock để che lỗi runtime.
- Không xóa assertion nghiệp vụ để test xanh.
- Không đổ lỗi cho code production trước khi phân biệt **lỗi classloading** với **lỗi logic**.

## 11. So sánh PowerMock với Mockito scoped static mocking

Khi không thể refactor code ngay, một số tình huống PowerMock trước đây xử lý có thể chuyển sang Mockito scoped mocking.

| Mục | PowerMock legacy | Mockito scoped mocking |
|---|---|---|
| Static method | `PowerMockito.mockStatic(Type.class)` | `try (MockedStatic<Type> scope = mockStatic(Type.class))` |
| Stub static | `PowerMockito.when(Type.method()).thenReturn(v)` | `scope.when(Type::method).thenReturn(v)` |
| Verify static | `verifyStatic(Type.class, times(n)); Type.method();` | `scope.verify(Type::method, times(n))` |
| Constructor | `PowerMockito.whenNew(Type.class)...` | `mockConstruction(Type.class)` trong scope |
| Những instance đã intercept | Xác minh qua mock được trả/`verifyNew` | `scope.constructed()` |
| Lifecycle | JUnit 4 runner/prepare và cơ chế PowerMock | `AutoCloseable`, `try-with-resources` |
| Thread scope | Phụ thuộc cơ chế interception/classloading | Scoped static/constructor mock gắn với **thread tạo scope** |
| Rủi ro thiết kế | Phụ thuộc classloader và call site | Vẫn phụ thuộc static/constructor usage; nên cân nhắc injection |

**Không phải phép thay thế 1:1.** Với constructor mocking, API Mockito có ngữ nghĩa scope khác `whenNew`: nó chặn construction của kiểu trong scope/thread phù hợp, thay vì cấu hình prepare caller theo PowerMock. Các lời gọi xảy ra trên **worker thread khác** không tự thừa hưởng scoped mock mở trên thread JUnit.

## 12. Ví dụ thay thế trên Mockito hiện đại: giữ SUT legacy

Test sau vẫn kiểm tra `LegacyInvoiceService` cũ mà không dùng `PowerMockRunner` hay `@PrepareForTest`. Giả định dự án đã chọn Mockito/JUnit phiên bản và cấu hình MockMaker hỗ trợ static/constructor mocking.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;

class LegacyInvoiceMockitoScopedTest {
    @Test
    void calculatesTaxAndAuditsWithScopedMocks() {
        try (MockedStatic<LegacyTaxTable> taxes =
                 mockStatic(LegacyTaxTable.class);
             MockedConstruction<LegacyAuditClient> clients =
                 mockConstruction(LegacyAuditClient.class)) {

            taxes.when(LegacyTaxTable::vatPercent)
                .thenReturn(10);

            long total = new LegacyInvoiceService()
                .issue("INV-7", 10_000L);

            assertEquals(11_000L, total);

            taxes.verify(
                LegacyTaxTable::vatPercent, times(1)
            );
            assertEquals(1, clients.constructed().size());
            verify(clients.constructed().get(0), times(1))
                .send("INV-7", 11_000L);
        }
        // Cả hai scope được đóng kể cả khi assertion ném lỗi.
    }
}
```

Lợi ích:

1. **Không cần prepare caller** bằng annotation `@PrepareForTest`.
2. Phạm vi interception được biểu đạt trực tiếp qua `try-with-resources`.
3. Dễ thấy khi nào static/constructor mock bắt đầu và kết thúc.
4. SUT thật vẫn chạy phép tính và điều kiện nghiệp vụ.
5. Sau khi scope đóng, Mockito không nên còn giữ interception của scope đó trên thread sở hữu.

**Giới hạn vẫn tồn tại:** test phụ thuộc chi tiết rằng SUT gọi đúng static method và `new LegacyAuditClient()`. Nếu refactor sang factory khác mà hành vi nghiệp vụ không đổi, test có thể cần sửa vì đã chặn đúng một cấu trúc nội bộ. Vì vậy đây thường là **bước chuyển tiếp**, không phải thiết kế unit test cuối cùng.

### Không lẫn static scope với mock instance

`MockedStatic<LegacyTaxTable>` là **bộ điều khiển** cho lời gọi static, không phải một object `LegacyTaxTable`. `MockedConstruction<LegacyAuditClient>` quản lý những constructed mocks bị intercept; cần đóng scope, không thể thay bằng `reset(mock)`.

Không chia sẻ scoped mocks qua nhiều test và không dùng `clearInvocations()` để thay `close()`.

## 13. Refactor tốt hơn: đưa dependency ra constructor

Với code mới hoặc khi có cơ hội cải tiến legacy, thay các lời gọi toàn cục bằng **cổng được inject** thường giúp unit test ngắn hơn và ít phụ thuộc MockMaker.

### 13.1. Hai interface và SUT mới

```java
interface TaxRateSource {
    int vatPercent();
}

interface AuditPort {
    void send(String invoiceId, long totalCents);
}

final class InvoiceService {
    private final TaxRateSource taxes;
    private final AuditPort audit;

    InvoiceService(TaxRateSource taxes, AuditPort audit) {
        this.taxes = taxes;
        this.audit = audit;
    }

    long issue(String invoiceId, long subtotalCents) {
        if (invoiceId == null || invoiceId.isBlank()
                || subtotalCents <= 0) {
            throw new IllegalArgumentException("Invalid invoice");
        }

        int percent = taxes.vatPercent();
        long taxCents =
            Math.multiplyExact(subtotalCents, percent) / 100;
        long totalCents =
            Math.addExact(subtotalCents, taxCents);

        audit.send(invoiceId, totalCents);
        return totalCents;
    }
}
```

Trong production, có thể viết adapter:

```java
final class LegacyTaxRateAdapter implements TaxRateSource {
    @Override
    public int vatPercent() {
        return LegacyTaxTable.vatPercent();
    }
}

final class LegacyAuditAdapter implements AuditPort {
    @Override
    public void send(String invoiceId, long totalCents) {
        new LegacyAuditClient().send(invoiceId, totalCents);
    }
}
```

**Ranh giới trở nên rõ:** business logic phụ thuộc vào `TaxRateSource` và `AuditPort`. Adapter thật mới gọi các API static và constructor legacy. Các adapter này có thể được kiểm tra riêng bằng test thích hợp nếu hành vi tương tác với thư viện thật là quan trọng.

### 13.2. Unit test JUnit 5/Mockito không cần PowerMock

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock TaxRateSource taxes;
    @Mock AuditPort audit;

    private InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(taxes, audit);
    }

    @Test
    void calculatesTotalAndSendsAudit() {
        when(taxes.vatPercent()).thenReturn(10);

        long total = service.issue("INV-7", 10_000L);

        assertEquals(11_000L, total);
        verify(audit).send("INV-7", 11_000L);
    }

    @Test
    void rejectsInvalidInputBeforeDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", 10_000L)
        );
        verifyNoInteractions(taxes, audit);
    }
}
```

Không cần `@PrepareForTest`, `@RunWith`, `mockStatic` hay `whenNew`. Mockito `@Mock` tạo instance mock cho **hai interface rõ ràng**; `InvoiceService` là đối tượng thật.

Test đầu bảo vệ kết quả và audit thuộc hợp đồng. Test validation bảo vệ việc không có side effect khi input sai. Nếu service đổi cách tính nội bộ nhưng vẫn giữ kết quả và side effect đúng, test ít có nguy cơ vỡ hơn.

## 14. Khi nào chọn factory thay vì interface trực tiếp?

Không phải mọi API đều đơn giản là gọi một method trên một dependency. Một service có thể cần tạo **client theo cấu hình hoặc theo request**. Thay vì chặn `new Client(...)` ở call site, hãy tạo factory:

```java
interface LegacyClientFactory {
    LegacyClient open(String tenantId);
}

interface LegacyClient {
    String fetch(String documentId);
}
```

SUT dùng:

```java
final class DocumentService {
    private final LegacyClientFactory clients;

    DocumentService(LegacyClientFactory clients) {
        this.clients = clients;
    }

    String download(String tenantId, String documentId) {
        if (tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        return clients.open(tenantId).fetch(documentId);
    }
}
```

Test có thể tạo **mock factory** và **mock client**:

```java
LegacyClientFactory factory = mock(LegacyClientFactory.class);
LegacyClient client = mock(LegacyClient.class);

when(factory.open("TENANT-7")).thenReturn(client);
when(client.fetch("DOC-9")).thenReturn("DOCUMENT");

assertEquals(
    "DOCUMENT",
    new DocumentService(factory)
        .download("TENANT-7", "DOC-9")
);
verify(factory).open("TENANT-7");
verify(client).fetch("DOC-9");
```

Đoạn trên minh họa **phần thân một test Mockito** với import JUnit/Mockito phù hợp. Nó diễn đạt hợp đồng **“tạo client phù hợp rồi dùng client”** mà không phụ thuộc vào constructor của implementation cụ thể.

Nếu cần quản lý `close()` của client, hãy đưa `AutoCloseable` hoặc một port lifecycle rõ ràng vào hợp đồng và kiểm tra việc đóng đúng cách. Không tự tạo adapter/factory phức tạp hơn yêu cầu.

## 15. Giữ PowerMock tạm thời hay di trú ngay?

Không có một câu trả lời giống nhau cho mọi dự án. Hãy đánh giá **rủi ro và chi phí**:

| Dấu hiệu | Giữ test legacy tạm thời | Nên ưu tiên di trú |
|---|---|---|
| Dự án cố định JDK/Mockito/JUnit 4 và CI xanh ổn định | Có thể hợp lý | Di trú có thể lên kế hoạch |
| Đang nâng lên JDK mới hoặc JUnit 5 | Rủi ro classloader cao hơn | **Nên ưu tiên** |
| Test dùng hàng chục `@PrepareForTest`/`whenNew` | Khó bảo trì | Refactor những dependency quan trọng |
| Logic service thuần có thể tách interface đơn giản | Ít lý do giữ PowerMock | Constructor injection / adapter |
| Client legacy chỉ có một lời gọi static nhỏ | Có thể giữ cho đến đợt refactor | Mockito scoped static là bước trung gian |
| CI thất bại vì module/classloader/MockMaker | Giữ mà vá cờ có thể tốn chi phí | Điều tra và thay cơ chế |
| Test cần chứng minh DB/HTTP thật hoạt động | PowerMock không đáp ứng | Integration/contract test |

**Không cần xóa tất cả test PowerMock trong một lần.** Một chiến lược thực tế là chuyển dần các test có giá trị cao và thay những chỗ gây thất bại khi nâng cấp, giữ khả năng kiểm soát rủi ro qua từng bước.

## 16. Lộ trình di trú từng bước, có kiểm soát

1. **Kiểm kê** những vị trí dùng `PowerMockRunner`, `@PrepareForTest`, `mockStatic`, `whenNew`, suppress/whitebox và runner/framework tích hợp.
2. **Đọc hợp đồng thật**: test đang bảo vệ đầu ra/side effect gì, hay đang verify chi tiết như số lần `new` mà không mang ý nghĩa nghiệp vụ?
3. **Phân nhóm dependency**: static function thuần; thời gian/ID ngẫu nhiên; client I/O; constructor có side effect; global state.
4. **Ưu tiên tách nguồn không xác định** như đồng hồ qua `Clock`, ID generator hoặc supplier/interface được inject.
5. Với static/constructor chưa thể refactor, **thử scoped Mockito mock** trên đúng tổ hợp JDK/Mockito được hỗ trợ, dùng `try-with-resources` để đóng scope.
6. **Đổi runner/JUnit lifecycle có ý thức**: chuyển assertion và `@Test` sang JUnit Jupiter khi thích hợp; không chỉ đổi annotation rồi giữ PowerMock interception cũ.
7. **Giữ SUT thật** và assertion cho nghiệp vụ; giảm verification đối với call site hoặc thứ tự không quan trọng.
8. **Chạy lại test bằng môi trường thực tế của dự án**. Nếu có lỗi classloader/module, tách khỏi lỗi nghiệp vụ trước khi quyết định vá cấu hình.
9. **Bổ sung integration test** khi trước đây PowerMock đã che một ranh giới hạ tầng mà sản phẩm thật cần bảo vệ.
10. **Xóa dependency/runner/flags không còn dùng** sau khi toàn bộ vùng tương ứng được di trú và xác minh theo quy trình của dự án.

### Quyết định giữ hoặc bỏ một verify

Ví dụ một PowerMock test ghi:

```java
PowerMockito.verifyNew(LegacyAuditClient.class)
    .withNoArguments();
```

Câu hỏi cần đặt ra: **“SUT phải tạo chính xác một object `LegacyAuditClient`”** có thật sự là hợp đồng không? Hay hợp đồng chỉ là **“phải gửi audit đúng ID và số tiền”**?

Nếu implementation mới dùng pool hoặc factory để tái sử dụng client mà vẫn gửi audit đúng, test phụ thuộc `verifyNew` có thể thất bại một cách không cần thiết. Khi refactor, hãy giữ assertion/verification ở **ranh giới nghiệp vụ** và bỏ ràng buộc số lần construction không có giá trị.

## 17. Các giới hạn của cả PowerMock lẫn Mockito scoped mocking

Dù framework hỗ trợ chặn method khó mock, một số vấn đề vẫn không được chứng minh bằng unit test:

- **Side effect bên ngoài:** `verify(mock).send(...)` không chứng minh broker/HTTP/email thật đã nhận dữ liệu.
- **Transaction:** mock repository không chứng minh database commit/rollback.
- **Tính an toàn đa luồng:** một static/constructor mock hoạt động trên thread test không chứng minh scope sẽ truyền sang worker thread.
- **Độ bền dữ liệu:** mock in-memory không mô phỏng crash/restart hoặc locking của database.
- **Tác động class initialization:** các hằng số `static final` có thể được compiler inline; không nên coi mock static là cách thay mọi hằng compile-time.
- **Kịch bản lỗi theo thời gian:** test chỉ verify một lời gọi có thể không nhận ra `CompletableFuture` chưa hoàn thành hoặc thất bại về sau.

Đây là lý do tốt để phân biệt rõ **mock, stub, fake, spy** và **test tích hợp**, thay vì coi một mocking framework có nhiều quyền can thiệp là thay thế cho mọi kỹ thuật kiểm thử.

## 18. Bảng chẩn đoán lỗi PowerMock legacy

| Triệu chứng | Giả thuyết hợp lý | Hướng kiểm tra |
|---|---|---|
| `ClassNotPreparedException` | Class được gọi chưa được prepare phù hợp | Kiểm tra `@PrepareForTest`, đặc biệt class **chứa `new`** |
| `ClassCastException` với tên kiểu giống nhau | Hai classloader định nghĩa cùng tên class | Xem loader trong stack trace, prepare/ignore tối thiểu |
| `NoClassDefFoundError` hoặc `LinkageError` | Phụ thuộc, classloading hoặc binary compatibility | Kiểm tra dependency tree và loader/runtime |
| `InaccessibleObjectException` trên JDK mới | Reflection bị module access chặn | Kiểm tra JDK/JPMS; đừng mặc định `--add-opens` là đủ |
| `NoSuchMethodError` sau nâng Mockito | API/binary version mismatch | Kiểm tra bộ phiên bản PowerMock/Mockito |
| `whenNew` không có hiệu lực | Prepare nhầm class hoặc call site đã đổi | Tìm class thực sự chạy biểu thức `new` |
| `verifyStatic` fail dù code dùng static | Static method/kiểu không được intercept như mong đợi | Kiểm tra prepare, class initialization, call site |
| JUnit Jupiter không chạy như JUnit 4 trước đây | Runner `@RunWith` không phải extension | Dùng môi trường JUnit 4/Vintage hoặc migration |
| Chỉ fail khi thêm Spring/agent khác | Classloader/proxy/instrumentation xung đột | Giảm prepare, kiểm tra cấu hình từng framework |
| Test đỏ sau refactor factory | Test phụ thuộc constructor nội bộ | Chuyển verification sang audit/result thuộc hợp đồng |
| Test pass nhưng gọi network thật | Static/constructor interception không xảy ra | Xác minh scope/call site; inject adapter để cô lập |

**Đừng chữa tất cả lỗi bằng cách hạ kỳ vọng verification.** Nếu mock không intercept và SUT gọi network thật, lỗi nằm ở **thiết lập test/ràng buộc dependency**, không phải vì test “quá nghiêm ngặt”.

## 19. Bài tập mutation: test có bảo vệ hành vi hay chỉ phụ thuộc framework?

### Mutation A — SUT tính sai phần trăm thuế

```diff
- long taxCents =
-     Math.multiplyExact(subtotalCents, percent) / 100;
+ long taxCents =
+     Math.multiplyExact(subtotalCents, percent) / 10;
```

Test PowerMock ở mục 5 và test Mockito ở mục 12 đều phải **FAIL ở assertion tổng tiền**. Đây là lỗi nghiệp vụ, độc lập với cơ chế mock static.

### Mutation B — bỏ gọi audit

```diff
- new LegacyAuditClient().send(invoiceId, totalCents);
  return totalCents;
```

Assertion tổng tiền có thể vẫn PASS, nhưng verification trên audit hoặc constructor sẽ phát hiện thiếu tương tác. Sau refactor qua `AuditPort`, `verify(audit).send(...)` bảo vệ ý nghĩa nghiệp vụ rõ hơn `verifyNew(LegacyAuditClient.class)`.

### Mutation C — đổi cách tạo client nhưng không đổi kết quả nghiệp vụ

```diff
- new LegacyAuditClient().send(invoiceId, totalCents);
+ auditFactory.open().send(invoiceId, totalCents);
```

Một test PowerMock chỉ chặn `new` có thể FAIL vì **call site không còn tồn tại**. Nếu yêu cầu của ứng dụng chỉ là audit được gửi đúng, việc đổi sang factory không phải bug. Đây là tín hiệu cần xem lại **mức độ gắn test với implementation**.

### Mutation D — chuyển code sang worker thread

Nếu `LegacyInvoiceService` đẩy logic tạo client sang `CompletableFuture.supplyAsync(...)` trên một worker, test dùng Mockito scoped static/constructor mock mở **trên JUnit thread** có thể **không intercept** lời gọi trên worker. Không sửa bằng `Thread.sleep`; hãy inject dependency hoặc điều khiển executor và completion theo hợp đồng.

**Sau mỗi mutation, khôi phục mã đúng.** Mutation chỉ có ý nghĩa khi test FAIL vì một hợp đồng quan trọng bị vi phạm, không phải chỉ vì implementation đã được tổ chức khác đi.

## 20. Checklist khi gặp một test PowerMock trong repository cũ

1. **Xác định công cụ:** test dùng PowerMock/PowerMockito hay Mockito scoped mocking? Đừng trộn API.
2. **Xác định JUnit:** có `@RunWith(PowerMockRunner.class)` không, hay đã chuyển sang Jupiter `@ExtendWith`?
3. **Xem class được prepare:** static method ở đâu, biểu thức `new` nằm trong class nào?
4. **Đọc stack trace đầy đủ:** lỗi logic, classloader, module access hay binary mismatch?
5. **Ghi lại mục tiêu nghiệp vụ:** giá trị trả về, exception, side effect hoặc số lần có thật sự quan trọng?
6. **Đánh giá mức mock:** mock instance/adapter có đủ chưa, hay thật sự cần static/constructor interception?
7. **Nếu dùng Mockito scoped mocking**, đóng scope bằng `try-with-resources` và tránh chạy việc cần intercept trên thread khác.
8. **Nếu refactor**, đưa client/static dependency thành constructor-injected interface hoặc factory.
9. **Giữ test độc lập:** không chia sẻ global mocking state, không reset/cấu hình quá rộng để che lỗi.
10. **Chạy integration test khi cần:** unit mock không bảo vệ quyền truy cập, dữ liệu lưu trữ hay mạng thật.
11. **Tránh giả định tương thích phiên bản:** JDK, Mockito, PowerMock, JUnit và agent phải được xem như một tổ hợp.
12. **Không bỏ assertion nghiệp vụ** chỉ để test legacy chạy trên JDK mới.

## 21. Tự kiểm tra kiến thức

**Câu 1.** Vì sao PowerMock từng cần thiết khi code gọi `SomeUtility.calculate()` kiểu `static`?

**Đáp án:** Mockito truyền thống không hỗ trợ mocking nhiều trường hợp static method theo cách phổ biến hiện nay. PowerMock có thể biến đổi/intercept bytecode của class được chuẩn bị để tạo phản hồi giả trong test legacy.

**Câu 2.** Muốn chặn `new LegacyAuditClient()` bên trong `LegacyInvoiceService`, cần chú ý điều gì về `@PrepareForTest`?

**Đáp án:** Thường phải prepare **class chứa biểu thức `new`**, tức caller `LegacyInvoiceService`, chứ không chỉ prepare class `LegacyAuditClient`.

**Câu 3.** Tại sao hai class cùng tên vẫn có thể gây `ClassCastException`?

**Đáp án:** JVM định danh kiểu bằng tên nhị phân **và classloader định nghĩa class**. Cùng tên nhưng được tải bởi hai loader khác nhau có thể là hai kiểu runtime khác nhau.

**Câu 4.** `@RunWith(PowerMockRunner.class)` có tự hoạt động như `@ExtendWith(MockitoExtension.class)` của JUnit Jupiter không?

**Đáp án:** Không. `@RunWith` là cơ chế runner JUnit 4; JUnit Jupiter dùng extension API khác. Chạy JUnit 4 qua Vintage không tự chuyển test thành Jupiter.

**Câu 5.** Thêm `--add-opens` có đảm bảo mọi test PowerMock chạy được trên JDK mới không?

**Đáp án:** Không. Nó chỉ có thể giải quyết một số vấn đề quyền truy cập module; lỗi MockMaker/bytecode API, classloader hoặc binary incompatibility vẫn có thể tồn tại.

**Câu 6.** Khi đã có Mockito `mockStatic` và `mockConstruction`, có nên dùng chúng cho mọi dependency thay vì tạo interface không?

**Đáp án:** Không. Chúng hữu ích để chuyển tiếp với legacy code, nhưng vẫn có scope và phụ thuộc chi tiết implementation. Constructor injection/factory thường làm SUT dễ test và dễ refactor hơn.

**Câu 7.** `Mockito.verify(audit).send(...)` có chứng minh audit server thật đã nhận request không?

**Đáp án:** Không. Nó chỉ chứng minh mock instance nhận lời gọi. Muốn kiểm chứng protocol và hệ thống thật cần integration/contract test.

**Câu 8.** Nếu test PowerMock fail sau khi thay `new Client()` bằng factory nhưng hành vi nghiệp vụ vẫn đúng, đó có chắc là bug không?

**Đáp án:** Không. Test có thể phụ thuộc vào call site/constructor cụ thể. Cần kiểm tra hợp đồng thật là tạo object hay gửi được dữ liệu/side effect đúng.

**Câu 9.** Mockito scoped mock static mở ở thread JUnit có tự áp dụng vào worker thread không?

**Đáp án:** Không. Scoped static/constructor mocks của Mockito có phạm vi theo thread tạo scope, không tự truyền theo `CompletableFuture` hoặc executor.

### Ghi nhớ

- **PowerMock là công cụ lịch sử** giúp test một số Java legacy code khó thay dependency, đặc biệt lời gọi `static`, constructor và các kiểu khó mock.
- PowerMock thường dùng **`PowerMockRunner`, `@PrepareForTest` và biến đổi bytecode/classloader**; chính cơ chế này có thể xung đột với class identity, JPMS, JDK/Mockito/framework mới.
- Với `whenNew`, phải hiểu **call site chứa `new`**; `verifyStatic` có cú pháp và lifecycle khác Mockito scoped mocking.
- **Không giả định** test JUnit 4/PowerMock chạy nguyên trạng trong JUnit Jupiter hoặc trên mọi JDK mới; phải kiểm tra tổ hợp phiên bản cụ thể.
- **Mockito `MockedStatic` và `MockedConstruction`** là phương án chuyển tiếp có scope rõ hơn, nhưng không xóa hoàn toàn coupling vào static/constructor.
- Về lâu dài, **constructor injection, adapter, factory, `Clock` và port interface** giúp unit test ít phụ thuộc classloader, nhanh hơn và bền hơn khi refactor.
- Dùng mock để **cô lập phụ thuộc và verify tương tác vừa đủ**, đồng thời assert kết quả nghiệp vụ; mock không chứng minh HTTP, database hay side effect thật.
