# Trình tự học và kiến thức Java, JUnit cần chuẩn bị

> **Phạm vi:** Bài tổng quan thuộc `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Mục đích là chuẩn bị nền tảng Java và JUnit để thực hành **test double và Mockito** trong unit test Java: cô lập phụ thuộc, stubbing, argument matcher, `verify` và `ArgumentCaptor`; đồng thời biết khi nào kiểm thử tương tác là cần thiết và tránh viết test dễ vỡ khi refactor.

Mockito chỉ có ích khi người học đã biết **đối tượng nào đang được kiểm thử, hành vi nào cần khẳng định và phụ thuộc nào cần thay thế**. Vì vậy, nên viết được unit test thuần JUnit trước khi tạo mock.

## 1. Kết quả cần đạt trước khi học Mockito chuyên sâu

Sau bài này, bạn cần có khả năng:

1. Đọc và viết lớp Java nhỏ có `interface`, constructor, phương thức, ngoại lệ và quan hệ cộng tác giữa các đối tượng.
2. Tổ chức mã nguồn chính và mã kiểm thử, chạy test bằng Maven hoặc Gradle, đọc kết quả pass/fail.
3. Viết unit test JUnit Jupiter theo cấu trúc **Arrange – Act – Assert**, kiểm tra kết quả và ngoại lệ mà không cần Mockito.
4. Nhận ra đâu là **system under test (SUT)**, đâu là dependency, và dùng constructor injection để có thể thay dependency trong test.
5. Phân biệt sơ bộ *stub, fake, mock, spy*; biết khi nào cần assertion về trạng thái và khi nào mới cần `verify` tương tác.

Một unit test tốt trước hết phải trả lời được: **đưa dữ liệu gì vào, kỳ vọng hành vi gì, và kết quả nào chứng minh kỳ vọng đó?** Công cụ mock là lựa chọn triển khai sau cùng.

## 2. Trình tự học đề xuất

| Chặng | Nội dung trọng tâm | Bài thực hành chứng minh đã sẵn sàng |
| --- | --- | --- |
| 1. Công cụ và Java cơ bản | JDK, IDE, Maven/Gradle, package, lớp, phương thức, kiểu dữ liệu | Chạy một chương trình Java và một test JUnit xanh |
| 2. Mô hình đối tượng | `interface`, constructor, `final`, `private`, exception, collection, lambda | Viết `CheckoutService` nhận một `ShippingFeePolicy` qua constructor |
| 3. Unit test với JUnit | `@Test`, assertion, `assertThrows`, đặt tên test, Arrange–Act–Assert | Kiểm tra nhánh hợp lệ và nhánh đầu vào sai mà không dùng Mockito |
| 4. Thiết kế điểm thay thế | SUT, dependency, dependency injection, side effect | Thay chính sách phí vận chuyển bằng một implementation đơn giản trong test |
| 5. Mockito căn bản | `@Mock`, `MockitoExtension`, `when(...).thenReturn(...)`, `verify(...)` | Thay cùng dependency bằng mock và kiểm tra hành vi của SUT |
| 6. Mockito có chọn lọc | `any`/`eq`, `ArgumentCaptor`, `spy`, kiểm thử tương tác và refactor | Chỉ xác minh tương tác là một phần của yêu cầu; tránh xác minh mọi lời gọi nội bộ |

Học theo thứ tự này giúp tách ba nhóm lỗi thường bị nhầm lẫn: **lỗi Java/thiết kế**, **lỗi assertion JUnit** và **lỗi cấu hình hoặc hành vi Mockito**.

```text
Java và mô hình đối tượng
        ↓
JUnit: kiểm chứng kết quả / ngoại lệ
        ↓
Thiết kế SUT có dependency thay thế được
        ↓
Mockito: stubbing → matcher → verify → ArgumentCaptor / spy
        ↓
Đánh giá test sau refactor: còn bảo vệ hành vi thật không?
```

## 3. Kiến thức Java phải nắm

### 3.1. Ngôn ngữ, đối tượng và lời gọi phương thức

| Chủ đề | Cần hiểu để viết test |
| --- | --- |
| Kiểu dữ liệu và biểu thức | Phân biệt `int`, `boolean`, `String`, đối tượng; hiểu giá trị trả về và điều kiện rẽ nhánh. |
| Lớp, đối tượng, constructor | Biết tạo SUT, trạng thái nào được khởi tạo khi `new`, vì sao dependency nên được truyền từ bên ngoài. |
| `interface` và đa hình | Có thể truyền một implementation thật, stub viết tay hoặc Mockito mock vào cùng tham số. |
| Phạm vi truy cập | Phân biệt `public`, package-private, `private`; ưu tiên kiểm thử qua API công khai có ý nghĩa thay vì kiểm tra chi tiết `private`. |
| Exception | Phân biệt hành vi trả về giá trị với hành vi ném `IllegalArgumentException` hoặc ngoại lệ miền nghiệp vụ. |
| `equals()` và tham chiếu | `assertEquals` kiểm tra sự bằng nhau theo `equals()`; `assertSame` mới kiểm tra cùng một đối tượng. |
| Collection và generic | Biết đọc `List<T>`, `Map<K,V>` và xác định dữ liệu mong đợi khi phương thức trả về tập hợp. |
| Lambda / functional interface | Có thể viết stub rất gọn bằng lambda nếu interface chỉ có một phương thức trừu tượng. |

Không cần học hết Java Reflection, concurrency hoặc bytecode trước khi bắt đầu. Tuy nhiên, cần hiểu sự khác nhau giữa **logic thuộc SUT** và **hành vi của đối tượng SUT gọi đến**.

### 3.2. Ví dụ xuyên suốt: tính tổng tiền đơn hàng

Giả sử dịch vụ tính tổng tiền theo đơn vị **xu**, cần hỏi một chính sách tính phí vận chuyển. Ta tách chính sách thành interface để chủ động thay thế khi kiểm thử.

`src/main/java/training/mocking/ShippingFeePolicy.java`:

```java
package training.mocking;

@FunctionalInterface
public interface ShippingFeePolicy {
    int feeFor(int subtotalInCents);
}
```

`src/main/java/training/mocking/CheckoutService.java`:

```java
package training.mocking;

import java.util.Objects;

public final class CheckoutService {
    private final ShippingFeePolicy shippingFeePolicy;

    public CheckoutService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = Objects.requireNonNull(shippingFeePolicy);
    }

    public int totalInCents(int subtotalInCents) {
        if (subtotalInCents < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }

        return subtotalInCents + shippingFeePolicy.feeFor(subtotalInCents);
    }
}
```

Xác định ranh giới:

- **SUT:** `CheckoutService`, nơi quyết định thứ tự kiểm tra đầu vào và cách tính tổng.
- **Dependency:** `ShippingFeePolicy`, nơi cung cấp phí vận chuyển. Test của `CheckoutService` không cần kiểm thử lại thuật toán của chính sách này.
- **Đầu vào:** `subtotalInCents`; **đầu ra:** tổng tiền hoặc `IllegalArgumentException`.
- **Điểm có thể thay thế:** đối tượng được truyền vào constructor. Không cần khởi động framework DI hay kết nối hệ thống bên ngoài.

Đây là ví dụ của **constructor injection**. Nếu service tự `new` chính sách, gọi API bên ngoài hoặc đọc trực tiếp cơ sở dữ liệu ở bên trong, test sẽ khó cô lập hơn.

## 4. Nắm chắc JUnit Jupiter trước khi dùng mock

Trong tài liệu này, **JUnit Jupiter** là API kiểm thử của JUnit 5; hãy dùng import `org.junit.jupiter.api.Test`, không nhầm với `org.junit.Test` của JUnit 4. Mục tiêu đầu tiên là hiểu test tự chạy, tự so sánh kỳ vọng với kết quả thực tế và báo lỗi rõ ràng.

| Cú pháp | Mục đích | Ví dụ |
| --- | --- | --- |
| `@Test` | Đánh dấu một phương thức kiểm thử. | `@Test void tinhTongDung()` |
| `assertEquals(expected, actual)` | Khẳng định giá trị trả về. | `assertEquals(11_500, result)` |
| `assertTrue(condition)` / `assertFalse(condition)` | Kiểm tra điều kiện boolean. | `assertTrue(items.isEmpty())` |
| `assertThrows(Type.class, executable)` | Khẳng định một thao tác ném ngoại lệ tương ứng. | `assertThrows(IllegalArgumentException.class, () -> ...)` |
| `assertAll(...)` | Gom các assertion và báo được nhiều lỗi trong một lần chạy. | Dùng khi nhiều thuộc tính cùng thể hiện một kết quả. |
| `@BeforeEach` | Chuẩn bị dữ liệu mới trước từng test. | Tạo fixture chung nếu việc lặp lại thực sự gây khó đọc. |
| `@ParameterizedTest` | Chạy cùng quy tắc trên nhiều bộ dữ liệu. | Kết hợp `@CsvSource` để kiểm tra nhiều cặp input/output. |

### 4.1. Viết test không cần Mockito

`src/test/java/training/mocking/CheckoutServiceTest.java`:

```java
package training.mocking;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceTest {

    @Test
    void congPhiVanChuyenVaoTamTinh() {
        // Arrange: chính sách đơn giản, kiểm soát được trong test.
        ShippingFeePolicy fixedFee = subtotal -> 1_500;
        CheckoutService service = new CheckoutService(fixedFee);

        // Act
        int actual = service.totalInCents(10_000);

        // Assert
        assertEquals(11_500, actual);
    }

    @Test
    void tuChoiTamTinhAmTruocKhiTinhPhi() {
        ShippingFeePolicy mustNotBeCalled = subtotal -> {
            throw new AssertionError("Policy must not be called");
        };
        CheckoutService service = new CheckoutService(mustNotBeCalled);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalInCents(-1));
    }
}
```

Test thứ nhất dùng **stub viết tay bằng lambda**: hễ service hỏi phí thì stub trả về `1_500`. Test thứ hai bắt lỗi nếu service gọi dependency trước khi từ chối dữ liệu âm. Cả hai chạy độc lập và không cần Mockito.

Điểm cần quan sát: tên test nói về hành vi, giá trị kỳ vọng được viết tường minh, mỗi test có thể chạy riêng, không phụ thuộc thứ tự chạy và không cần truy cập network hay database.

### 4.2. Cách suy nghĩ khi viết assertion

Thực hiện lần lượt:

1. **Arrange:** tạo dữ liệu, SUT và các dependency đơn giản nhất đủ cho kịch bản.
2. **Act:** gọi một hành vi công khai của SUT.
3. **Assert:** khẳng định kết quả hoặc ngoại lệ quan sát được. Với đầu ra phức tạp, chỉ khẳng định phần có ý nghĩa với yêu cầu.

Một test có thể có nhiều assertion nếu chúng mô tả cùng một kết quả. Tránh nhồi nhiều kịch bản nghiệp vụ độc lập vào một test vì khi fail sẽ khó xác định nguyên nhân.

## 5. Chuẩn bị môi trường chạy kiểm thử

**Bộ công cụ tối thiểu:** JDK được dự án hỗ trợ (có thể luyện với Java 17), IDE có khả năng chạy JUnit, Maven hoặc Gradle và bộ dependency cho JUnit Jupiter. Khi học Mockito, bổ sung `mockito-junit-jupiter`; artifact này cung cấp tích hợp `MockitoExtension` và phụ thuộc Mockito phù hợp.

| Thành phần | Điều cần kiểm tra |
| --- | --- |
| JDK / toolchain | IDE, terminal và build tool dùng Java tương thích với phiên bản dependency. |
| JUnit Jupiter | Có `org.junit.jupiter:junit-jupiter` ở phạm vi test và test runner hỗ trợ JUnit Platform. |
| Mockito | Có `org.mockito:mockito-junit-jupiter` ở phạm vi test khi dùng `@ExtendWith(MockitoExtension.class)`. |
| Maven | Dùng Maven Surefire phiên bản hỗ trợ JUnit Platform; kiểm tra Maven Wrapper nếu repository có sẵn. |
| Gradle | Bật `useJUnitPlatform()` cho tác vụ `test`; dùng cấu hình test dependencies tương ứng. |
| Tổ chức tệp | Mã ứng dụng trong `src/main/java`; mã kiểm thử trong `src/test/java`; cùng package để ví dụ có thể truy cập đúng các lớp. |

Ví dụ **Gradle Kotlin DSL** nếu dự án đã quản lý phiên bản thư viện thông qua BOM hoặc dependency constraints:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

**Lưu ý:** hai dependency trong ví dụ không ghi phiên bản vì giả định project đã cung cấp phiên bản thông qua BOM hoặc dependency constraints. Nếu dùng version catalog, hãy tham chiếu các alias có version được khai báo; với project mới, cần khai báo phiên bản tương thích theo cách dự án đang dùng. Không sao chép nguyên đoạn trên vào project chưa có cơ chế quản lý phiên bản rồi kỳ vọng build thành công.

Chạy test bằng lệnh tương ứng với môi trường:

```text
Maven:            mvn test
Maven Wrapper:    ./mvnw test       (Windows: .\mvnw.cmd test)
Gradle Wrapper:   ./gradlew test    (Windows: .\gradlew.bat test)
```

Trước khi tiếp tục, chạy được **ít nhất một test JUnit thuần** và cố ý đổi `assertEquals(11_500, actual)` thành giá trị sai để thấy thông báo expected/actual. Sau đó khôi phục assertion đúng.

## 6. Từ stub viết tay sang Mockito

Khi đã hiểu JUnit và constructor injection, có thể thay lambda ở ví dụ trước bằng Mockito mock. Mockito tạo đối tượng thay thế cho interface; test chỉ định giá trị trả về của một lời gọi và quan sát hành vi của SUT.

`src/test/java/training/mocking/CheckoutServiceMockitoTest.java`:

```java
package training.mocking;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceMockitoTest {

    @Mock
    ShippingFeePolicy shippingFeePolicy;

    @Test
    void tinhTongBangPhiDuocCauHinh() {
        when(shippingFeePolicy.feeFor(10_000)).thenReturn(1_500);
        CheckoutService service = new CheckoutService(shippingFeePolicy);

        int actual = service.totalInCents(10_000);

        assertEquals(11_500, actual);
    }

    @Test
    void dauVaoAmKhongDuocGoiChinhSachPhi() {
        CheckoutService service = new CheckoutService(shippingFeePolicy);

        assertThrows(IllegalArgumentException.class,
                () -> service.totalInCents(-1));
        verifyNoInteractions(shippingFeePolicy);
    }
}
```

Đọc ví dụ theo vai trò:

- `@Mock` tạo **dependency giả lập**, còn `CheckoutService` là SUT thật đang được kiểm thử.
- `MockitoExtension` khởi tạo mock và tích hợp vòng đời JUnit Jupiter.
- `when(...).thenReturn(...)` là **stubbing**: khi dependency nhận lời gọi đã chỉ rõ, trả về kết quả được kiểm soát.
- `assertEquals(...)` kiểm tra kết quả nghiệp vụ. Trong test này, không cần thêm `verify(shippingFeePolicy).feeFor(10_000)` chỉ để chứng minh một lời gọi đã xảy ra; kết quả đã bao phủ điều cần khẳng định.
- `verifyNoInteractions(...)` ở nhánh từ chối đầu vào là kiểm tra tương tác **có ý nghĩa**: quy tắc yêu cầu không tham vấn dependency khi dữ liệu không hợp lệ.

**Quy tắc nhớ:** stub thiết lập *dependency sẽ phản hồi thế nào*; assertion hoặc `verify` chứng minh *SUT đã hành xử đúng thế nào*. Stub tự nó không phải là bằng chứng test pass.

## 7. Phân biệt các test double để chọn đúng công cụ

**Test double** là tên chung cho đối tượng thay thế collaborator thật trong quá trình kiểm thử.

| Loại | Đặc điểm | Ví dụ và tình huống phù hợp |
| --- | --- | --- |
| **Stub** | Trả dữ liệu được lập trình sẵn cho SUT. | Lambda `subtotal -> 1_500`; dùng khi test chỉ cần một giá trị từ dependency. |
| **Fake** | Có triển khai đơn giản nhưng hoạt động được, thường lưu trạng thái trong bộ nhớ. | `InMemoryOrderRepository`; phù hợp khi cần mô phỏng thao tác lưu/tìm cho nhiều kịch bản. |
| **Mock** | Đối tượng thay thế có thể cấu hình phản hồi và kiểm tra tương tác. | Mockito `@Mock ShippingFeePolicy`; hữu ích ở ranh giới tích hợp hoặc khi yêu cầu quy định phải gửi lệnh tới collaborator. |
| **Spy** | Bọc quanh đối tượng thật và mặc định có thể gọi hành vi thật, đồng thời cho phép quan sát/stub. | Hữu ích trong tình huống đặc biệt với một phần hành vi thật; cần thận trọng vì stubbing kiểu `when(spy.method())` có thể chạy phương thức thật ngay lúc thiết lập. |

Một fake hoặc stub viết tay đôi khi giúp test dễ hiểu hơn mock. Hãy chọn cách có ít cấu hình nhất nhưng vẫn làm rõ hành vi cần bảo vệ.

### Lộ trình học tiếp trong module

1. **Stubbing:** dùng `when(...).thenReturn(...)`; tìm hiểu `thenThrow(...)`, `doReturn(...).when(...)` và trường hợp không nên stub quá nhiều.
2. **Argument matcher:** hiểu `anyString()`, `anyInt()`, `eq(value)`; khi một lời gọi dùng matcher, các tham số còn lại cũng cần biểu diễn bằng matcher. Ví dụ `verify(repo).save(eq("A"), anyInt())` thay vì trộn `"A"` với `anyInt()`.
3. **Verify:** kiểm tra lệnh gửi email, lưu dữ liệu, gọi gateway hoặc không gọi khi validation thất bại; hạn chế đếm số lần gọi nếu số lần không nằm trong contract.
4. **ArgumentCaptor:** bắt đối tượng được truyền tới collaborator khi cần kiểm tra dữ liệu tạo ra bên trong SUT, chẳng hạn nội dung một `Notification` đã gửi. Nếu có thể kiểm tra trực tiếp đối số bằng `eq(...)`, không nhất thiết phải dùng captor.
5. **Spy và refactor:** nhận biết hành vi thật của spy, test nào quá phụ thuộc vào thứ tự hoặc cấu trúc gọi nội bộ, và cách đơn giản hóa test mà vẫn giữ yêu cầu nghiệp vụ.

## 8. Các lỗi thường gặp khi bắt đầu

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| IDE/build báo không tìm thấy test | Trộn import JUnit 4 với JUnit Jupiter; chưa cấu hình JUnit Platform hoặc test source set. | Kiểm tra import `org.junit.jupiter.api.Test`, dependency và runner. |
| `@Mock` vẫn là `null` | Chưa kích hoạt Mockito extension hoặc chưa khởi tạo mock. | Dùng `@ExtendWith(MockitoExtension.class)` trong JUnit Jupiter. |
| `UnnecessaryStubbingException` | Có stub không được sử dụng trong test khi Mockito kiểm tra strict stubbing. | Bỏ stub thừa; chỉ khai báo stub tại kịch bản cần nó. |
| `Wanted but not invoked` khi `verify` | SUT không gọi collaborator như kỳ vọng, hoặc test đang verify sai mock/đối số. | Xác định lại contract và dependency thực sự được truyền vào SUT. |
| `InvalidUseOfMatchersException` | Trộn giá trị thô và argument matcher trong cùng lời gọi, hoặc dùng matcher sai ngữ cảnh. | Dùng `eq(...)` cho đối số cụ thể bên cạnh `any...()`. |
| Test fail sau refactor dù đầu ra đúng | Test ràng buộc quá chặt với thứ tự gọi, số lời gọi hoặc phương thức nội bộ. | Ưu tiên assertion về kết quả; chỉ verify tương tác mà yêu cầu thật sự quy định. |

Đừng dùng mock để che giấu lỗi thiết kế, chẳng hạn service có quá nhiều dependency không liên quan hoặc một phương thức vừa tính toán, vừa truy cập mạng, vừa ghi dữ liệu. Việc tách trách nhiệm thường giúp test dễ viết hơn bất kỳ thủ thuật Mockito nào.

## 9. Bài tự luyện và tiêu chí sẵn sàng

**Bài 1 — Chỉ Java và JUnit.** Dùng `CheckoutService` ở trên, viết thêm test cho đầu vào bằng `0` với phí cố định `500` xu. Kỳ vọng kết quả là `500`. Giải thích vì sao lambda trong test là một stub đủ dùng.

**Bài 2 — Bảo vệ nhánh lỗi.** Sửa tạm `CheckoutService` để gọi `shippingFeePolicy.feeFor(...)` trước khi kiểm tra số âm. Chạy lại test `tuChoiTamTinhAmTruocKhiTinhPhi()` và test `dauVaoAmKhongDuocGoiChinhSachPhi()`. Cả hai phải giúp phát hiện vi phạm theo cách khác nhau: stub ném `AssertionError` và Mockito xác minh không có tương tác. Khôi phục mã nguồn sau thí nghiệm.

**Bài 3 — Chọn assertion hay verify.** Giả sử service gọi `NotificationGateway.send(message)` khi một giao dịch đã hoàn tất. Nếu yêu cầu là **phải gửi đúng một thông báo**, việc kiểm tra lời gọi đến gateway là hợp lý. Nếu yêu cầu chỉ là **tổng tiền trả về đúng**, hãy ưu tiên `assertEquals` và không gắn test với mọi lời gọi tới chính sách phí.

Bạn đã sẵn sàng học stubbing và matcher sâu hơn khi tự trả lời được các câu hỏi sau:

- Test đang kiểm tra hành vi nào của SUT? Đâu là đầu vào, đầu ra và các ngoại lệ có ý nghĩa?
- Có thể chạy test độc lập, lặp lại được và không cần kết nối dịch vụ thật không?
- Dependency nào có thể thay bằng stub/fake đơn giản, dependency nào thực sự cần Mockito mock?
- Khi test fail, bạn phân biệt được **assertion fail**, **lỗi thiết lập mock** và **lỗi sản phẩm** không?
- Một lần refactor giữ nguyên hành vi công khai có nên làm test này fail không? Nếu không, hãy xem lại các lệnh `verify` quá chi tiết.

**Nguyên tắc xuyên suốt:** học đủ Java để tạo ranh giới cộng tác rõ ràng, dùng JUnit để phát biểu kỳ vọng, rồi mới dùng Mockito để kiểm soát dependency và xác minh tương tác cần thiết. Chất lượng test nằm ở hành vi được bảo vệ, không nằm ở số lượng mock hay lệnh `verify`.
