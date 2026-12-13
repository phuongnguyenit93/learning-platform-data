# Khai báo hành vi với generic và suy luận kiểu

## 1. Vì sao generic quan trọng khi stubbing bằng Mockito?

Trong unit test Java, **Mockito** cung cấp mock để cô lập repository, HTTP client hoặc các cổng phụ thuộc. Với `when(...).thenReturn(...)`, test quy định kết quả mà một phương thức của mock sẽ trả về. Nếu phương thức sử dụng **generic** như `Repository<User>`, `Optional<User>` hoặc `List<User>`, trình biên dịch Java phải suy luận đúng kiểu ở cả hai phía của lời gọi stubbing.

Ví dụ một repository có kiểu phần tử là `User`:

~~~java
interface Repository<T> {
    Optional<T> findById(String id);
    T save(T value);
}

record User(String id, String email) {}
~~~

Với một mock khai báo đúng kiểu, Java có thể kiểm tra kết quả stub ngay khi biên dịch:

~~~java
Repository<User> users = mock(Repository.class); // Có cảnh báo unchecked.

User lan = new User("u-1", "lan@example.com");
when(users.findById("u-1")).thenReturn(Optional.of(lan));
when(users.save(lan)).thenReturn(lan);
~~~

Đoạn trên minh họa kiểu trả về nhưng cách gọi `mock(Repository.class)` gây cảnh báo generic không được kiểm tra. Trong test JUnit 5, hãy ưu tiên `@Mock Repository<User> users` cùng `MockitoExtension` như ví dụ đầy đủ ở phần 3, để tránh phải tự ép kiểu. **Không dùng raw type `Repository`** nếu có thể chỉ rõ tham số `User`.

Sự bảo vệ này đến từ **kiểm tra kiểu tĩnh của Java**, không phải Mockito tự kiểm tra toàn bộ generic khi chạy. Java sử dụng *type erasure*, nên các tham số kiểu như `User` trong `List<User>` không còn nguyên vẹn ở phần lớn thao tác runtime.

## 2. Những trường hợp cần suy luận kiểu

| Khai báo API | Kiểu Mockito phải trả về | Điểm cần chú ý |
| --- | --- | --- |
| `User find(String id)` | `User` | Stub bằng đúng đối tượng miền. |
| `Optional<User> find(String id)` | `Optional<User>` | Không trả trực tiếp `User` hoặc `Optional<String>`. |
| `List<User> all()` | `List<User>` | Phần tử trong danh sách cũng phải có kiểu `User` ở compile time. |
| `T save(T value)` của `Repository<User>` | `User` | `T` đã được cố định thành `User` khi sử dụng repository. |
| `<T> T decode(String body, Class<T> type)` | Tùy `Class<T>` truyền vào | `User.class` giúp suy luận `T = User`; `Order.class` giúp suy luận `T = Order`. |
| `<T> Optional<T> decodeOptional(String, Class<T>)` | `Optional<T>` tương ứng | Kiểu lồng nhau vẫn được kiểm tra khi biên dịch. |

Hai nguồn suy luận thường xuất hiện là **tham số kiểu của interface** (`Repository<User>`) và **tham số kiểu của từng phương thức** (`<T> T decode(...)`). Với cả hai, kiểu của `thenReturn` phải tương thích với kiểu trả về của lời gọi trong `when`.

## 3. Ví dụ tự chứa: mock repository generic và phương thức generic

Xét chức năng nhập người dùng. `ImportService` giải mã dữ liệu, kiểm tra người dùng đã tồn tại chưa, rồi yêu cầu lưu người dùng mới. Để test logic đó, ta dùng:

- `Repository<User>`: cùng một interface generic được chuyên biệt hóa cho `User`.
- `Decoder`: một cổng có phương thức generic `<T> T decode(String, Class<T>)`.
- `@Mock`: tạo hai mock trong JUnit Jupiter; **ImportService vẫn là đối tượng thật**.
- `@Captor`: kiểm tra danh sách kiểu `List<User>` được chuyển tới cổng lưu trữ.

Ví dụ dùng Java 17, JUnit Jupiter và Mockito. Các dependency kiểm thử Maven tham khảo:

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

Đây là các phiên bản minh họa, không hàm ý bản mới nhất. Dự án cần có test runner hỗ trợ JUnit Jupiter; Maven Surefire phiên bản phù hợp hoặc Gradle `useJUnitPlatform()` đều dùng được.

Tạo file `src/test/java/demo/GenericStubbingTest.java`:

~~~java
package demo;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class GenericStubbingTest {

    record User(String id, String email) {}

    interface Repository<T> {
        Optional<T> findById(String id);
        List<T> saveAll(List<T> entities);
    }

    interface Decoder {
        <T> T decode(String payload, Class<T> targetType);
    }

    static final class ImportService {
        private final Repository<User> users;
        private final Decoder decoder;

        ImportService(Repository<User> users, Decoder decoder) {
            this.users = users;
            this.decoder = decoder;
        }

        List<User> importOne(String payload) {
            User user = decoder.decode(payload, User.class);

            if (users.findById(user.id()).isPresent()) {
                return List.of();
            }

            return users.saveAll(List.of(user));
        }
    }

    @Mock
    Repository<User> users;

    @Mock
    Decoder decoder;

    @Captor
    ArgumentCaptor<List<User>> savedBatch;

    @Test
    void importsNewUserAndCapturesTypedList() {
        User lan = new User("u-1", "lan@example.com");

        // Class<User> ràng buộc T của decode thành User.
        when(decoder.decode("payload-1", User.class))
            .thenReturn(lan);

        // T của Repository<T> đã được ràng buộc thành User.
        when(users.findById("u-1"))
            .thenReturn(Optional.empty());
        when(users.saveAll(anyList()))
            .thenReturn(List.of(lan));

        ImportService service = new ImportService(users, decoder);
        List<User> result = service.importOne("payload-1");

        assertEquals(List.of(lan), result);
        verify(users).saveAll(savedBatch.capture());
        assertEquals(List.of(lan), savedBatch.getValue());
    }

    @Test
    void doesNotSaveExistingUser() {
        User lan = new User("u-1", "lan@example.com");
        when(decoder.decode("payload-1", User.class))
            .thenReturn(lan);
        when(users.findById("u-1"))
            .thenReturn(Optional.of(lan));

        ImportService service = new ImportService(users, decoder);
        assertTrue(service.importOne("payload-1").isEmpty());

        verify(users, never()).saveAll(anyList());
    }
}
~~~

Hai test sử dụng đối tượng `ImportService` thật; hai cộng tác viên là mock. Trong test đầu, `@Captor ArgumentCaptor<List<User>>` cho phép lấy danh sách được truyền qua `saveAll` mà không cần ép kiểu thô từ `List.class`. Test thứ hai không stub `saveAll` vì nhánh “đã tồn tại” không được gọi tới cổng lưu trữ.

Chạy với Maven Surefire đã hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=GenericStubbingTest test
~~~

Kết quả kỳ vọng: **2 test chạy, 0 failures, 0 errors**. Bài ví dụ không mở kết nối database, HTTP hoặc dịch vụ ngoài; test xanh chỉ chứng minh service phản ứng đúng với các kết quả đã giả lập.

## 4. Generic trên interface và generic trên phương thức khác nhau ra sao?

Với `Repository<T>`, tham số kiểu được chọn khi khai báo biến hoặc field:

~~~java
@Mock Repository<User> users;
~~~

Lúc này chữ ký `Optional<T> findById(...)` được hiểu là `Optional<User>`. Vì vậy, dòng dưới **không hợp lệ về kiểu** và cần bị compiler từ chối:

~~~java
// KHÔNG biên dịch: Optional<String> khác Optional<User>.
// when(users.findById("u-1"))
//     .thenReturn(Optional.of("không phải User"));
~~~

Với phương thức generic:

~~~java
interface Decoder {
    <T> T decode(String payload, Class<T> targetType);
}
~~~

`T` được suy luận **cho từng lời gọi**:

~~~java
record Order(String id) {}

Decoder decoder = mock(Decoder.class);
User user = new User("u-1", "lan@example.com");
Order order = new Order("o-1");

when(decoder.decode("user-json", User.class)).thenReturn(user);
when(decoder.decode("order-json", Order.class)).thenReturn(order);
~~~

`User.class` có kiểu `Class<User>` và `Order.class` có kiểu `Class<Order>`, nên trình biên dịch suy luận lần lượt `T = User` và `T = Order`. Dùng một `Decoder` cho nhiều kiểu không có nghĩa là mock mất kiểu trong từng lời gọi Java.

Khi biểu thức phức tạp và Java báo lỗi suy luận kiểu, ta có thể **khai báo tường minh tham số kiểu của phương thức**:

~~~java
when(decoder.<User>decode("user-json", User.class))
    .thenReturn(user);
~~~

Việc viết `<User>` làm ý định rõ ràng, nhưng thường không cần khi `Class<User>` đã cung cấp đủ thông tin. Không nên thêm type witness vào mọi lời gọi một cách máy móc.

## 5. Argument matcher có tác động gì đến suy luận kiểu?

Mockito sử dụng matcher `any()`, `anyList()`, `eq(...)` hoặc `argThat(...)` để mô tả điều kiện khớp đối số. Matcher cũng là phương thức Java có generic, vì vậy cần đặc biệt chú ý kiểu được suy luận.

### Matcher có kiểu trong lời gọi generic

~~~java
User lan = new User("u-1", "lan@example.com");

when(decoder.decode(anyString(), eq(User.class)))
    .thenReturn(lan);
~~~

`eq(User.class)` giữ cho tham số thứ hai là `Class<User>`; compiler có căn cứ để chọn `T = User`. Trong cùng một lời gọi đã dùng matcher, **mọi đối số đều phải dùng matcher**; ví dụ sau là cách trộn sai:

~~~java
// SAI khi thực thi stubbing: dùng matcher với một đối số thô.
// when(decoder.decode(anyString(), User.class)).thenReturn(lan);
~~~

### Với collection, dùng matcher tương ứng

~~~java
when(users.saveAll(anyList())).thenReturn(List.of(lan));
~~~

Với `Repository<User>`, tham số `saveAll` là `List<User>`. `anyList()` cung cấp matcher cho một danh sách phù hợp và phù hợp với trường hợp chỉ quan tâm rằng service đã gửi *một danh sách*. Nếu danh sách chứa đúng người dùng nào là yêu cầu nghiệp vụ, hãy kiểm tra bằng `verify`, `argThat` hoặc `ArgumentCaptor<List<User>>`.

Có thể cung cấp tham số kiểu tường minh cho matcher trong trường hợp trình biên dịch cần hỗ trợ:

~~~java
when(users.saveAll(
        org.mockito.ArgumentMatchers.<User>anyList()))
    .thenReturn(List.of(lan));
~~~

Phần `<User>` ở đây xác định **kiểu phần tử mà compiler dùng để kiểm tra**, không phải yêu cầu Mockito kiểm tra từng phần tử của danh sách ở runtime. Matcher `anyList()` thông thường cũng không khớp `null`; nếu muốn mô phỏng null, hãy xác định rõ vì sao đầu vào đó hợp lệ theo hợp đồng.

### Khi có overload

Nếu API có nhiều overload hoặc generic lồng nhau khiến `any()` làm lời gọi mơ hồ, hãy chọn matcher có kiểu thích hợp như `any(User.class)` hoặc `ArgumentMatchers.<User>any()`. Tuy vậy, tránh tăng độ phức tạp của API chỉ để phù hợp cách stub: interface rõ ràng với đối số cụ thể giúp cả production code và test dễ hiểu hơn.

## 6. `Optional<T>`, `List<T>` và các kiểu lồng nhau

Các kiểu lồng nhau giúp biểu đạt chính xác hợp đồng. Chẳng hạn:

~~~java
interface SearchPort<T> {
    Optional<List<T>> search(String query);
}

@Mock
SearchPort<User> searchPort;
~~~

Với `SearchPort<User>`, kết quả của `search(...)` là `Optional<List<User>>`:

~~~java
User lan = new User("u-1", "lan@example.com");

when(searchPort.search("java"))
    .thenReturn(Optional.of(List.of(lan)));

when(searchPort.search("không có"))
    .thenReturn(Optional.empty());
~~~

Hai stub mô tả hai tình huống **có danh sách kết quả** và **không có kết quả**. `Optional.empty()` được compiler suy luận theo kiểu `Optional<List<User>>` nhờ ngữ cảnh `thenReturn`. Đừng vô tình trả `null` nếu hợp đồng của cổng quy định luôn trả một `Optional`.

Điểm cần phân biệt:

| Giá trị | Diễn giải thường gặp |
| --- | --- |
| `Optional.empty()` | Không có kết quả, theo hợp đồng trả `Optional`. |
| `Optional.of(List.of())` | Có giá trị `List`, nhưng danh sách đó rỗng. |
| `null` | Không phải một `Optional`; có thể vi phạm hợp đồng và gây `NullPointerException`. |

Chọn cách stub phù hợp với **ngữ nghĩa của phụ thuộc thật**. Việc mã biên dịch được không chứng minh cách biểu diễn trạng thái của test đúng với hệ thống bên ngoài.

## 7. Wildcard, raw type và giới hạn của type erasure

### Vì sao nên tránh raw type?

Đoạn sau đánh mất thông tin generic:

~~~java
// Không khuyến nghị: Repository là raw type.
Repository rawRepository = mock(Repository.class);
~~~

Với raw type, compiler khó kiểm tra `T` và dễ phát sinh cảnh báo `unchecked`. Một test có thể vô tình stub danh sách sai kiểu hoặc lưu đối tượng sai loại. Ưu tiên field có kiểu đầy đủ như `@Mock Repository<User> users`. Không nên dùng `@SuppressWarnings("unchecked")` trên toàn bộ lớp test chỉ để che sự thiếu chặt chẽ này.

### Type erasure có nghĩa gì?

Java kiểm tra `List<User>` ở thời điểm biên dịch, nhưng ở runtime phần tử kiểu `User` không được bảo toàn như một `Class<List<User>>`. Mockito có thể kiểm tra loại đối tượng trả về ở mức runtime, song không thể tự bảo đảm mọi phần tử của danh sách đều đúng kiểu khi đã dùng raw cast hoặc code không an toàn.

Vì thế đoạn sau là một ví dụ về **dữ liệu stub sai có thể lọt qua khi cố tình bỏ an toàn kiểu**:

~~~java
// Ví dụ KHÔNG NÊN làm: ép kiểu thô để vượt qua kiểm tra generic.
// List wrong = List.of("not-a-user");
// when(users.saveAll(anyList())).thenReturn(wrong);
~~~

Compiler sẽ cảnh báo hoặc code có thể thất bại về sau khi sử dụng phần tử như `User`. Cách sửa là giữ nguyên `List<User>` từ đầu và cung cấp đúng dữ liệu test.

### Wildcard và capture conversion

Với một method trả `List<? extends Number>`, biểu thức stubbing có thể gặp lỗi do **capture của wildcard**: compiler coi kiểu có dấu `?` ở lời gọi là một kiểu chưa biết cụ thể. Khi gặp lỗi suy luận với wildcard, đừng vội ép về raw type hoặc dùng `doReturn` chỉ để vượt qua compiler vì cách đó giảm bảo vệ kiểu.

Hãy cân nhắc dùng một biến trung gian có kiểu rõ ràng, điều chỉnh API trả về kiểu phù hợp với nhu cầu người gọi, hoặc dùng `thenAnswer` khi câu trả lời thực sự phải được tính động. Mỗi lựa chọn cần kiểm tra bằng compiler của dự án. Mục tiêu là làm rõ hợp đồng, không làm test vượt qua ràng buộc kiểu bằng các phép ép thiếu an toàn.

## 8. Khi nào `thenAnswer(...)` phù hợp hơn `thenReturn(...)`?

`thenReturn(...)` phù hợp khi test cần giá trị cố định. Nếu muốn kết quả phụ thuộc vào đối số truyền vào nhưng vẫn giữ generic, `thenAnswer(...)` có thể trả về một giá trị dựa trên lời gọi thực tế:

~~~java
when(users.saveAll(anyList()))
    .thenAnswer(invocation -> invocation.getArgument(0));
~~~

Trong ngữ cảnh `Repository<User>`, `saveAll` trả `List<User>` và `getArgument(0)` được dùng để lấy danh sách đầu vào. Điều này rất tiện khi cổng giả được giả định trả lại danh sách đã nhận.

Tuy vậy, Answer trên **không mô phỏng giao dịch hoặc việc cấp ID của database thật**. Nếu adapter thật thay đổi dữ liệu trước khi trả về, test cần dựng đúng hợp đồng đó. Không thêm logic phức tạp vào `Answer` chỉ để tạo một bản fake khó theo dõi; khi cần giữ trạng thái qua nhiều lời gọi, một fake riêng có thể rõ ràng hơn.

## 9. Kiểm thử tương tác vừa đủ với generic

Trong ví dụ nhập người dùng, việc xác nhận `verify(users).saveAll(savedBatch.capture())` là hợp lý vì lưu đúng tập người dùng là **tác động nghiệp vụ**. Ngược lại, không nhất thiết kiểm tra mọi lần gọi getter, mọi bước chuyển đổi nội bộ hoặc dùng `verifyNoMoreInteractions(...)` theo thói quen. Những assertion đó có thể khiến test dễ vỡ khi refactor mà không bổ sung bằng chứng về yêu cầu thực sự.

Một số nguyên tắc:

1. **Giữ loại dữ liệu sát hợp đồng:** `Repository<User>`, `Optional<User>`, `List<User>` rõ ràng từ đầu đến cuối.
2. **Đưa dữ liệu cụ thể vào stub khi quan trọng:** `when(users.findById("u-1"))` giúp xác định chính xác đối tượng đang được tìm.
3. **Chọn matcher có kiểu:** dùng `anyList()` hoặc `eq(User.class)` ở đúng vị trí; tránh matcher quá rộng khi giá trị đối số quan trọng.
4. **Dùng captor cho dữ liệu đi qua ranh giới:** `@Captor ArgumentCaptor<List<User>>` kiểm tra phần tử được lưu, nhưng không làm database thật chạy.
5. **Cập nhật stub khi hợp đồng đổi:** từ `Optional<T>` sang result wrapper hoặc từ exception sang kết quả thất bại là thay đổi cần phản ánh trong test.
6. **Bổ sung integration test tại cổng thật:** mock không chứng minh mapping generic sang JSON, truy vấn database, validation hoặc tính tương thích của dịch vụ bên ngoài.

## 10. Bài luyện tập

Từ `GenericStubbingTest`, thực hiện:

1. Thay người dùng `lan` bằng `minh` trong test nhập mới, cập nhật `id`, `payload` và stubbing tương ứng. Quan sát cách kiểu `User` nhất quán xuyên suốt.
2. Thử đưa `Optional.of("sai kiểu")` vào `thenReturn` của `users.findById(...)`. Compiler phải từ chối giá trị `Optional<String>` thay cho `Optional<User>`. Khôi phục `Optional.of(lan)`.
3. Thử thêm một phương thức generic trả `Order` vào `Decoder` và stub `decode(..., Order.class)` trong một test khác. Giải thích vì sao compiler suy luận `T` riêng cho mỗi lời gọi.
4. Thay matcher `anyList()` bằng `ArgumentMatchers.<User>anyList()` ở stub `saveAll` và so sánh tính rõ ràng của mã. Dùng `@Captor` xác nhận dữ liệu thật sự được truyền vào `saveAll`.
5. Đổi nhánh `findById("u-1")` từ `Optional.empty()` sang `Optional.of(lan)` và xác nhận service không gọi `saveAll`. Đây là một kiểm tra nghiệp vụ có ý nghĩa hơn việc xác minh mọi bước nội bộ.

**Ghi nhớ:** generic trong Mockito cần được hiểu trước hết là **hợp đồng kiểu của Java**. `thenReturn` nhận giá trị phù hợp với kiểu suy luận của lời gọi `when`; interface `Repository<User>` cố định `T`, còn phương thức `<T> T decode(...)` suy luận `T` theo từng lời gọi. Duy trì kiểu rõ ràng cho stub, matcher và captor giúp phát hiện lỗi sớm, đồng thời giữ unit test tập trung vào quyết định của đối tượng thật và các tương tác có ý nghĩa.
