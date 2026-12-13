# `doReturn`, `doThrow` và `doAnswer` khi cấu hình spy

## 1. Spy khác mock ở điểm nào?

Trong unit test Java, Mockito hỗ trợ nhiều loại test double để cô lập phụ thuộc. **Mock** thông thường không chạy phương thức thật nếu chưa được stubbing; **spy** là một dạng *partial mock*: những phương thức chưa được thay thế hành vi có thể **chạy logic thật**, còn những phương thức được stub trả lời theo cấu hình của test.

Xét một lớp quản lý tồn kho kế thừa từ hệ thống cũ. Phương thức `reserve(...)` chứa quy tắc nghiệp vụ cần kiểm thử, nhưng `available(...)` có thể truy cập dữ liệu hoặc gây tác động phụ. Nếu dùng spy, test có thể chạy `reserve(...)` thật đồng thời thay thế riêng câu trả lời của `available(...)`.

~~~java
LegacyInventory inventory = spy(new LegacyInventory());
doReturn(5).when(inventory).available("BOOK-1");

boolean success = inventory.reserve("BOOK-1", 2);
~~~

Ở đây:

- `reserve(...)` là **phương thức thật**, trừ khi chính nó đã được stub.
- `available("BOOK-1")` trả `5` theo stubbing, **không thực hiện phần thân thật** trong lời gọi khớp.
- Các phương thức khác của spy vẫn có khả năng truy cập trạng thái và tạo tác động phụ.

**Điểm quan trọng nhất:** `when(spy.method()).thenReturn(...)` và `doReturn(...).when(spy).method()` **không tương đương về tác động lúc thiết lập stub**. Với spy, dạng `when(...)` phải đánh giá biểu thức `spy.method()` ngay, nên có thể gọi phương thức thật trong giai đoạn Arrange. Dạng `doReturn` tránh việc đó.

Bài này thuộc chương **Spy và mock một phần**, tập trung vào ba công cụ:

| API | Công dụng chính với spy | Điều cần đề phòng |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Thay giá trị trả về **mà không gọi phương thức thật khi stub**. | Có thể làm state của spy và kết quả stub không nhất quán. |
| `doThrow(exception).when(spy).method(args)` | Thay lời gọi bằng ngoại lệ có chủ đích, kể cả phương thức `void`. | Không nhầm với ngoại lệ do phương thức thật tự ném. |
| `doAnswer(answer).when(spy).method(args)` | Tính kết quả động, kiểm soát tác động, hoặc chọn gọi lại phương thức thật. | `callRealMethod()` vẫn chạy mã thật, có thể gây tác động phụ. |

## 2. Vì sao `when(spy.method())` dễ gây lỗi?

Giả sử có danh sách rỗng và một spy:

~~~java
List<String> listSpy = spy(new ArrayList<String>());

// Ví dụ SAI nếu muốn tránh gọi thật lúc stubbing:
// when(listSpy.get(0)).thenReturn("Java");
~~~

Dòng được chú thích có thể ném `IndexOutOfBoundsException` **ngay khi dựng stub**: để tạo đối số cho `when(...)`, Java phải gọi `listSpy.get(0)` trước, trong khi danh sách chưa có phần tử.

Thay bằng:

~~~java
doReturn("Java").when(listSpy).get(0);
assertEquals("Java", listSpy.get(0));
~~~

Khi thiết lập `doReturn(...)`, Mockito đăng ký phương thức cần thay thế mà **không thực thi `List.get(0)` thật**. Sau khi stub, lời gọi khớp mới trả `"Java"`.

Lưu ý: spy không làm danh sách rỗng bỗng có phần tử thật ở vị trí 0. `listSpy.size()` vẫn có thể trả `0`; nếu code khác vừa gọi `size()` vừa gọi `get(0)`, việc stubbing không phản ánh trạng thái collection thật. Đây là ví dụ học cơ chế, **không phải** khuyến nghị spy collection trong test nghiệp vụ.

### Dạng `when` có luôn sai với spy không?

Không. Khi bạn **chủ động muốn** chạy phương thức thật trong bước thiết lập và biết chắc nó an toàn, `when(spy.safeMethod()).thenReturn(...)` vẫn có thể hoạt động. Tuy nhiên, trong unit test với spy có state, I/O, exception hoặc side effect, `doReturn` là lựa chọn dễ kiểm soát hơn.

Đừng sử dụng `when` trên spy chỉ vì đó là cú pháp quen thuộc từ mock thuần. Hãy xem phần thân thật của phương thức có thể làm gì **ngay khi thiết lập**.

## 3. Ví dụ JUnit 5 và Mockito tự chứa

Ta xây dựng một lớp `LegacyInventory` tối giản để quan sát rõ sự khác biệt giữa gọi thật và thay thế hành vi:

- `available(sku)` ghi lại một sự kiện đọc dữ liệu, mặc định trả `0`. Với mã `REMOTE`, nó mô phỏng lỗi truy cập nguồn ngoài.
- `reserve(sku, quantity)` là logic thật: từ chối số lượng không hợp lệ, kiểm tra số lượng sẵn có rồi ghi sự kiện nếu đủ hàng.
- `publish(sku)` là phương thức `void` có tác động ghi sự kiện.
- `events()` cho phép đọc lại các tác động xảy ra, không cần database hay network.

### Dependency kiểm thử

Với Java 17, có thể dùng JUnit Jupiter và Mockito Jupiter:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Các phiên bản là ví dụ minh họa được ghim; dự án thật cần sử dụng phiên bản và test runner tương thích với cấu hình build của mình.

### Mã thực hành

Tạo `src/test/java/demo/SpyStubbingTest.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SpyStubbingTest {

    // Lớp thực tế với state để quan sát lời gọi thật.
    static class LegacyInventory {
        private final List<String> eventLog = new ArrayList<>();

        int available(String sku) {
            eventLog.add("read:" + sku);
            if ("REMOTE".equals(sku)) {
                throw new IllegalStateException(
                    "Nguồn dữ liệu không sẵn sàng");
            }
            return 0;
        }

        boolean reserve(String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Số lượng phải dương");
            }
            int remaining = available(sku);
            if (remaining < quantity) {
                return false;
            }
            eventLog.add("reserved:" + sku + ":" + quantity);
            return true;
        }

        void publish(String sku) {
            eventLog.add("published:" + sku);
        }

        List<String> events() {
            return List.copyOf(eventLog);
        }
    }

    @Spy
    LegacyInventory inventory = new LegacyInventory();

    @Test
    void unstubbedSpyMethodRunsRealImplementation() {
        assertEquals(0, inventory.available("BOOK-0"));

        // Không stub: phần thân thật đã ghi một sự kiện đọc.
        assertEquals(List.of("read:BOOK-0"), inventory.events());
        verify(inventory).available("BOOK-0");
    }

    @Test
    void doReturnReplacesReadWithoutCallingRealMethod() {
        // Arrange: không gọi available(...) thật khi stubbing.
        doReturn(5).when(inventory).available("BOOK-1");
        assertTrue(inventory.events().isEmpty());

        // reserve(...) chạy thật; available(...) trả giá trị đã stub.
        assertTrue(inventory.reserve("BOOK-1", 2));

        // Không có "read:BOOK-1" vì lời gọi available đã bị thay thế.
        assertEquals(
            List.of("reserved:BOOK-1:2"),
            inventory.events());
        verify(inventory).available("BOOK-1");
    }

    @Test
    void doThrowReplacesVoidMethodWithFailure() {
        doThrow(new IllegalStateException("Audit offline"))
            .when(inventory).publish("BOOK-2");

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> inventory.publish("BOOK-2"));

        assertEquals("Audit offline", error.getMessage());
        assertTrue(inventory.events().isEmpty());
        verify(inventory).publish("BOOK-2");
    }

    @Test
    void doAnswerCanChooseStubOrCallRealMethod() {
        doAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            if ("BOOK-3".equals(sku)) {
                return 4;
            }
            return invocation.callRealMethod();
        }).when(inventory).available(anyString());

        // Nhánh BOOK-3 trả 4 mà không ghi sự kiện "read".
        assertTrue(inventory.reserve("BOOK-3", 3));

        // Nhánh OTHER chạy available(...) thật, trả 0.
        assertFalse(inventory.reserve("OTHER", 1));
        assertEquals(
            List.of("reserved:BOOK-3:3", "read:OTHER"),
            inventory.events());
    }

    @Test
    void doAnswerCanCallRealVoidMethod() {
        doAnswer(invocation -> {
            invocation.callRealMethod();
            return null;
        }).when(inventory).publish(eq("BOOK-4"));

        // Chưa gọi publish thật ở lúc cấu hình Answer.
        assertTrue(inventory.events().isEmpty());

        inventory.publish("BOOK-4");
        assertEquals(
            List.of("published:BOOK-4"),
            inventory.events());
    }
}
~~~

Đây là **năm test độc lập**; với vòng đời JUnit Jupiter mặc định, `@Spy` được khởi tạo lại theo từng test, không chia sẻ `eventLog` giữa các kịch bản.

Chạy trong dự án Maven đã có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=SpyStubbingTest test
~~~

Kết quả kỳ vọng là **5 tests, 0 failures, 0 errors**. Đây là kết quả dự kiến theo mã minh họa, không phải xác nhận đã chạy build thực tế.

## 4. Phân tích `doReturn`: thay một phương thức, giữ phần còn lại thật

Trong test `doReturnReplacesReadWithoutCallingRealMethod`, thứ tự xảy ra là:

~~~text
1. doReturn(5).when(inventory).available("BOOK-1")
   -> Mockito thiết lập stub, không chạy available thật.

2. inventory.reserve("BOOK-1", 2)
   -> Chạy reserve thật.

3. reserve gọi available("BOOK-1")
   -> Lời gọi khớp stub, trả 5; không ghi "read:BOOK-1".

4. reserve ghi "reserved:BOOK-1:2" rồi trả true.
~~~

Điều này chứng minh `spy` cho phép kiểm thử một phần logic thật trong khi cô lập một điểm gây tác động phụ. Nếu thay bằng mock thuần `mock(LegacyInventory.class)`, `reserve(...)` không tự chạy quy tắc thật mà mặc định trả `false`; như vậy test sẽ không kiểm tra được logic dự trữ hàng trừ khi bạn tự cấu hình mock hoặc dùng `CALLS_REAL_METHODS` có chủ đích.

### Cú pháp `doReturn` với nhiều giá trị

Giống stubbing tuần tự nói chung, có thể dùng:

~~~java
doReturn(5, 3, 0)
    .when(inventory).available("BOOK-5");
~~~

Các lời gọi khớp `available("BOOK-5")` lần lượt trả `5`, `3`, `0`, và sau đó **tiếp tục trả giá trị cuối là `0`**. Điều này không có nghĩa đối tượng tồn kho thật đang thay đổi trạng thái tương ứng. Chỉ dùng chuỗi khi kịch bản thật sự cần mô phỏng nguồn trả dữ liệu thay đổi theo các lần gọi.

### Cẩn thận về an toàn kiểu

`doReturn(...)` nhận dữ liệu theo API linh hoạt hơn `when(...).thenReturn(...)`, do đó một số lỗi kiểu không được phát hiện sớm như mong muốn tại compile time. Ví dụ:

~~~java
// KHÔNG NÊN: available trả int, nhưng stub lại là String.
// doReturn("five").when(inventory).available("BOOK-1");
~~~

Mockito có thể báo lỗi kiểu giá trị trả về không hợp lệ khi thiết lập hoặc dùng stub, chẳng hạn `WrongTypeOfReturnValue`. Với spy, **ưu tiên đúng kiểu trả về của phương thức**; không dùng sự linh hoạt của `doReturn` để ép dữ liệu không đúng hợp đồng.

## 5. `doThrow`: thay lời gọi bằng ngoại lệ

`doThrow(...)` phù hợp khi cần mô phỏng phụ thuộc hoặc phương thức được spy gây lỗi, đặc biệt với **phương thức `void`**:

~~~java
doThrow(new IllegalStateException("Audit offline"))
    .when(inventory).publish("BOOK-2");

assertThrows(IllegalStateException.class,
    () -> inventory.publish("BOOK-2"));
~~~

Lúc thiết lập, `publish(...)` thật **không được gọi**. Khi test gọi `publish("BOOK-2")`, Mockito ném ngoại lệ thay vì ghi `published:BOOK-2`. Điều này giúp kiểm tra tình huống lỗi có thể xuất hiện ở một ranh giới mà không phải dựng server hoặc hệ thống audit thật.

`doThrow(...)` cũng có thể dùng với một phương thức **không trả `void`**:

~~~java
doThrow(new IllegalStateException("Nguồn dữ liệu lỗi"))
    .when(inventory).available("BOOK-6");

assertThrows(IllegalStateException.class,
    () -> inventory.reserve("BOOK-6", 1));
~~~

Ở đây `reserve(...)` chạy thật, gọi `available(...)` đã stub để ném lỗi. Vì `reserve` không bắt ngoại lệ, lỗi truyền ra ngoài và việc ghi `reserved:BOOK-6:1` không xảy ra.

**Không nhầm hai kịch bản:** dùng `doThrow` là test **chủ động tạo lỗi**. Nếu muốn kiểm chứng chính logic kiểm tra lỗi của `available("REMOTE")` thật, đừng stub phương thức đó; hãy gọi nó thật trong một kịch bản phù hợp và kiểm soát tác động.

Nếu dùng checked exception, ngoại lệ được cấu hình phải phù hợp với chữ ký khai báo hoặc quy tắc Mockito cho phương thức đó. Không ép một checked exception tùy ý lên phương thức không khai báo nó chỉ để có test giả lập dễ viết.

## 6. `doAnswer`: quyết định từng lời gọi và có thể chuyển về mã thật

`doAnswer(...)` nhận một implementation của `Answer<T>`. Khi spy nhận lời gọi khớp, Mockito đưa vào Answer một `InvocationOnMock` có thông tin đối số, phương thức và đối tượng mock. Với ví dụ:

~~~java
doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);

    if ("BOOK-3".equals(sku)) {
        return 4;
    }
    return invocation.callRealMethod();
}).when(inventory).available(anyString());
~~~

Answer trên thiết lập **hai hành vi** trong cùng một stub:

| Đối số | Hành vi | Tác động |
| --- | --- | --- |
| `"BOOK-3"` | Trả `4` từ Answer. | Bỏ qua phần thân `available` thật. |
| Các chuỗi khác, ví dụ `"OTHER"` | `invocation.callRealMethod()`. | Chạy `available` thật và ghi sự kiện đọc dữ liệu. |

`invocation.getArgument(0, String.class)` lấy tham số tại vị trí 0. `callRealMethod()` cho phép **chạy thực thi gốc của phương thức đang được chặn** trong lời gọi đó. Nó không đồng nghĩa với `thenCallRealMethod()` cho mọi phương thức, mà là quyết định được đưa ra **ngay trong Answer**.

### Không tự gọi lại đúng phương thức trên spy từ Answer

Trong Answer của `available(...)`, cách viết sau có thể tự gọi lặp đi lặp lại:

~~~java
// KHÔNG NÊN: gọi lại phương thức đã được stub từ chính Answer.
// doAnswer(invocation -> inventory.available(
//     invocation.getArgument(0, String.class)))
//     .when(inventory).available(anyString());
~~~

Lời gọi `inventory.available(...)` lại khớp chính Answer đó, có thể gây **đệ quy vô hạn hoặc `StackOverflowError`**. Khi muốn thực thi phương thức thật, dùng `invocation.callRealMethod()`. Dù vậy, hãy thận trọng: phương thức thật vẫn có thể truy cập mạng, ghi file, thay đổi state hoặc ném ngoại lệ.

### Answer với phương thức `void`

Với `publish(...)`, Answer cũng có thể gọi mã thật:

~~~java
doAnswer(invocation -> {
    invocation.callRealMethod();
    return null;
}).when(inventory).publish(eq("BOOK-4"));
~~~

Vì phương thức được spy trả `void`, Answer trả `null` là phù hợp. Trong kịch bản test, `publish` thật **chỉ chạy khi lời gọi khớp xảy ra**, không chạy lúc cấu hình `doAnswer`.

Nếu chỉ muốn một phương thức `void` trên spy tiếp tục gọi thật, thường **không cần stub gì cả**: đó vốn là hành vi mặc định của spy. `doAnswer` chỉ có ích nếu test cần thêm logic như tính kết quả, giám sát đầu vào có ý nghĩa hoặc chọn có điều kiện giữa trả giả và gọi thật.

## 7. Spy, mock và fake: chọn đúng test double

| Loại test double | Phương thức chưa stub | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Mock** | Thường trả giá trị mặc định theo Mockito. | Cô lập repository/API, kiểm tra kết quả và tương tác qua cổng. | Quên stub có thể khiến test pass sai do `0`/`false`/`null` mặc định. |
| **Spy** | Có thể gọi phương thức thật. | Cần kiểm thử một phần logic của đối tượng có state và thay một điểm khó kiểm soát. | Mã thật có thể gây tác động phụ; state dễ không đồng nhất với stub. |
| **Fake** | Chạy implementation đơn giản do test viết, thường có state. | Cần nhiều thao tác trạng thái nhất quán, ví dụ repository in-memory. | Fake có thể trôi khỏi hợp đồng của adapter thật. |
| **Stub** (vai trò) | Cung cấp kết quả định trước. | Chỉ cần kiểm soát phản hồi phụ thuộc. | Có thể không phản ánh dữ liệu hay lỗi thật. |

Nếu muốn kiểm thử `CheckoutService` phụ thuộc vào repository và HTTP client, cách thông thường là **chạy service thật và mock các interface phụ thuộc**. Dùng spy cho service chính thường cho thấy thiết kế đang khó cô lập hoặc test đang phải can thiệp vào chi tiết nội bộ.

Nếu spy ngày càng cần nhiều `doReturn` để giữ trạng thái “giả”, hãy cân nhắc tách phụ thuộc ra interface, truyền qua constructor và mock interface đó; hoặc dùng fake in-memory rõ ràng khi cần dữ liệu thay đổi theo thời gian.

## 8. Những hiểu nhầm về spy và đối tượng gốc

### Spy không nhất thiết ủy quyền mọi lời gọi về chính instance ban đầu

Theo cơ chế spy của Mockito, `spy(realObject)` có thể tạo một đối tượng spy dựa trên **trạng thái được sao chép** từ đối tượng đầu vào, thay vì giữ một proxy ủy quyền trực tiếp về đúng instance gốc. Vì vậy, không nên giả định sửa state trên `realObject` sau khi tạo spy sẽ đồng bộ tự động với state trên spy.

~~~java
LegacyInventory original = new LegacyInventory();
LegacyInventory spyInventory = spy(original);

// Từ đây hãy thao tác và assert trên chính spyInventory;
// đừng mặc định original và spyInventory là cùng một instance.
~~~

Điều này cũng giải thích vì sao một số state ban đầu có thể được sao chép, nhưng việc kiểm chứng nên tập trung vào **instance mà service nhận**. Khi inject spy vào service, hãy đưa đúng `spyInventory` thay vì vô tình truyền `original`.

### Spy không tự biến I/O thành giả

Nếu phương thức thật đọc database, gọi HTTP, ghi file hoặc khóa thread, các lời gọi chưa stub trên spy **vẫn có thể thực thi các thao tác đó**. `doReturn` chỉ cô lập những lời gọi **khớp stubbing**; các đối số khác có thể đi vào implementation thật.

Ví dụ:

~~~java
doReturn(5).when(inventory).available("BOOK-1");

// Cảnh báo: available("REMOTE") không khớp stub BOOK-1;
// có thể chạy phương thức thật và ném lỗi.
// inventory.available("REMOTE");
~~~

Chỉ dùng spy trên đối tượng có thể kiểm soát được mọi nhánh hoặc đã tách các tác động bên ngoài thành cổng riêng. Tránh tạo test có thể vô tình truy cập dữ liệu thật.

### Method `final`, `private` và công cụ mocking

Khả năng intercept phương thức `final` phụ thuộc phiên bản Mockito và mock maker đang dùng; Mockito hiện đại hỗ trợ nhiều trường hợp thông qua inline mock maker. Tuy nhiên, không nên dựa vào việc spy có thể thay mọi phương thức trong mọi môi trường. Phương thức `private` không được cấu hình stubbing trực tiếp bằng API công khai `when(spy.method())`/`doReturn(...).when(spy)` vì không thể gọi nó từ test như một phương thức truy cập bình thường.

Nếu cần thay phương thức riêng hoặc cấu trúc sâu để test, nên xem lại thiết kế và tách tác vụ gây I/O thành cộng tác viên có thể inject.

## 9. Cách dùng matcher và verification cùng spy

Các quy tắc argument matcher của Mockito **không đổi** khi đối tượng là spy:

~~~java
doReturn(7).when(inventory).available(eq("BOOK-7"));
~~~

Nếu lời gọi có nhiều tham số và một tham số dùng matcher, **mọi tham số còn lại phải dùng matcher** như `eq(...)`; không trộn literal và matcher. `anyString()` thường không khớp `null`, nên việc dùng matcher rộng cần phản ánh điều kiện thật của API.

`verify(spy).method(...)` cũng hoạt động: Mockito lưu lịch sử tương tác với spy, kể cả lời gọi mà phần thân thật được thực thi, hoặc lời gọi bị stub thay thế.

Trong test `doReturnReplacesReadWithoutCallingRealMethod`:

~~~java
verify(inventory).available("BOOK-1");
~~~

Verification này có ý nghĩa vì `reserve(...)` **phải đọc số lượng sẵn có** để ra quyết định. Nhưng đừng verify tất cả getter, helper hoặc thứ tự nội bộ chỉ vì Mockito có thể ghi nhận chúng. Tương tác đáng kiểm chứng là tương tác thuộc **hợp đồng quan sát được**.

Đừng mặc định `verifyNoMoreInteractions(inventory)` phù hợp với spy. Các phương thức thật có thể tự gọi lẫn nhau, khiến lịch sử tương tác thay đổi khi refactor dù kết quả nghiệp vụ vẫn đúng.

## 10. Cạm bẫy thường gặp khi dùng `doReturn`, `doThrow`, `doAnswer`

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Exception xuất hiện ngay ở `when(spy.method()).thenReturn(...)` | `spy.method()` đã chạy thật khi xây dựng biểu thức `when`. | Dùng `doReturn(...).when(spy).method(...)`. |
| `doReturn` có kiểu trả về sai | Dữ liệu trong stub không tương thích kiểu của method. | Trả đúng kiểu; đọc lỗi `WrongTypeOfReturnValue` nếu có. |
| Stub `doThrow` không ném như mong muốn | Lời gọi không khớp đối số được stub hoặc method khác được thực thi. | Kiểm tra tham số, matcher, instance spy và luồng thực tế. |
| `doAnswer` bị `StackOverflowError` | Answer gọi lại chính phương thức đang bị chặn trên spy. | Dùng `invocation.callRealMethod()` cho nhánh cần chạy thật. |
| Test xuất hiện sự kiện đọc dữ liệu trước bước Act | Đã gọi thật khi cấu hình hoặc setup spy. | Kiểm tra thứ tự Arrange/Act; dùng nhóm API `do...when(...)`. |
| Giá trị mock không khớp state thực của spy | Stub thay câu trả lời nhưng không cập nhật các field tương ứng. | Không gán ý nghĩa trạng thái thật cho dữ liệu stub; cân nhắc fake có state. |
| Test vô tình truy cập mạng/dữ liệu thật | Một phương thức chưa stub của spy chạy implementation thật. | Cô lập I/O bằng mock riêng hoặc stub chính xác mọi điểm có thể gọi thật. |
| Spy đã tạo nhưng service dùng object gốc | Inject nhầm instance; lời gọi không đi qua spy. | Truyền đúng spy vào constructor và verify đúng instance. |
| Test vỡ sau refactor nội bộ | Verify tất cả lời gọi trên spy thay vì kết quả nghiệp vụ. | Ưu tiên assertion đầu ra/tác động quan trọng, chỉ verify khi thật sự cần. |

**Lưu ý về strict stubbing:** `MockitoExtension` có thể báo stub không dùng hoặc mismatch trong những trường hợp thích hợp. Điều này giúp giảm setup thừa, nhưng không tự bảo đảm spy không gây tác động phụ và không chứng minh hợp đồng của phụ thuộc thật.

## 11. Bài luyện tập

Từ `SpyStubbingTest`, thực hiện các thử nghiệm độc lập:

1. Trong test `doReturnReplacesReadWithoutCallingRealMethod`, thử thay `doReturn(5).when(inventory).available("BOOK-1")` bằng `when(inventory.available("BOOK-1")).thenReturn(5)`. Quan sát `eventLog` đã thay đổi **ngay lúc thiết lập**, làm assertion `events().isEmpty()` thất bại. Khôi phục `doReturn`.
2. Dùng `when(inventory.available("REMOTE")).thenReturn(5)` trong một test thí nghiệm riêng và quan sát phương thức thật có thể ném lỗi trước `thenReturn`. Dùng `doReturn(5).when(inventory).available("REMOTE")` để tránh lỗi lúc cấu hình.
3. Với `publish("BOOK-2")`, bỏ `doThrow` và gọi phương thức thật. Kiểm tra `events()` chứa `"published:BOOK-2"`; sau đó khôi phục kịch bản lỗi và kiểm tra không có sự kiện được ghi.
4. Trong test `doAnswerCanChooseStubOrCallRealMethod`, thay đối số `"OTHER"` bằng `"REMOTE"`. Giải thích vì sao `callRealMethod()` có thể ném exception; không mặc định nhánh chạy thật luôn an toàn.
5. Thử thay `return invocation.callRealMethod()` bằng `return inventory.available(sku)` ở test thử nghiệm và giải thích rủi ro đệ quy. Khôi phục phương thức chuẩn ngay sau quan sát.
6. Viết test cho `reserve("BOOK-8", 1)` với `doReturn(0)` rồi `doReturn(2)` trong hai kịch bản riêng, xác nhận nhánh không đủ và đủ hàng. Hạn chế verification ở các tác động cần thiết.

**Tiêu chí hoàn thành:** người học giải thích được vì sao `when(spy.method())` có thể chạy thật khi stub, áp dụng `doReturn` để tránh side effect, dùng `doThrow` cho lỗi có chủ đích và `doAnswer` để kiểm soát hành vi hoặc gọi `invocation.callRealMethod()`. Đồng thời, cần nhận biết giới hạn của spy đối với state và I/O.

**Ghi nhớ:** spy là **partial mock**: lời gọi chưa stub có thể chạy mã thật. Với spy, `doReturn`, `doThrow` và `doAnswer` là những API đặc biệt hữu ích vì giúp cấu hình hành vi **mà không vô tình chạy phương thức thật ngay trong lúc stubbing**. Chỉ dùng spy khi thực sự cần kiểm thử một phần implementation; với phụ thuộc ngoài, ưu tiên mock interface hoặc fake có hợp đồng rõ ràng để unit test đáng tin cậy và ít vỡ khi refactor.
