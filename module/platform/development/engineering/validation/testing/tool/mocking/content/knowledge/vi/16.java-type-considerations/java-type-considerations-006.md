# Generic, bridge method và phương thức nạp chồng

Khi dùng Mockito với Java, một lời gọi có thể chịu ảnh hưởng đồng thời của **generic type**, **type erasure**, **bridge method** và **method overloading**. Nếu không phân biệt các khái niệm này, ta dễ gặp lỗi biên dịch khi dùng matcher, stub nhầm overload, truyền sai kiểu qua raw type hoặc verify một phương thức mà mã nguồn Java không khai báo trực tiếp.

Ba ý cốt lõi:

- **Generic** giúp compiler kiểm tra kiểu ở thời điểm biên dịch; phần lớn thông tin tham số kiểu bị xóa khi JVM chạy.
- **Bridge method** là phương thức tổng hợp do compiler tạo để duy trì tính đa hình sau type erasure. Đây là chi tiết bytecode, không phải overload nghiệp vụ mới.
- **Overload** là nhiều phương thức cùng tên nhưng khác danh sách tham số ở mã nguồn. Java chọn overload tại compile time; Mockito chỉ stubbing hoặc verify phương thức mà biểu thức Java đã chọn.

Bài thuộc chương **Đặc điểm kiểu Java** trong module thực hành test double và Mockito. Ta sẽ xem generic contract, bridge method được sinh ra thế nào, rồi áp dụng matcher có kiểu cho overload và generic method. Mục tiêu là viết unit test rõ ràng, tránh raw type và không khóa test vào chi tiết bytecode.

## 1. Generic giúp an toàn kiểu ở thời điểm biên dịch

Generic cho phép một interface hoặc class làm việc với nhiều kiểu dữ liệu mà vẫn giữ được kiểm tra kiểu:

~~~java
interface Handler<T> {
    T handle(T input);
}
~~~

Khi khai báo `Handler<String>`, compiler hiểu rằng `handle` nhận và trả về `String`:

~~~java
Handler<String> stringHandler = ...;
String result = stringHandler.handle("hello");

// Không biên dịch: kiểu đầu vào phải là String.
// stringHandler.handle(42);
~~~

Một repository tổng quát có thể viết:

~~~java
import java.util.Optional;

interface Repository<T, ID> {
    Optional<T> findById(ID id);
    void save(T entity);
}
~~~

và được sử dụng với các kiểu domain khác nhau:

~~~java
Repository<Customer, String> customers = ...;
Repository<Invoice, Long> invoices = ...;

Optional<Customer> customer = customers.findById("C-7");
Optional<Invoice> invoice = invoices.findById(42L);
~~~

JVM không tạo class riêng cho mọi tổ hợp tham số kiểu như `Repository<Customer, String>` và `Repository<Invoice, Long>`. Java sử dụng **type erasure**.

## 2. Type erasure và xung đột chữ ký

Khi biên dịch, compiler thay tham số kiểu bằng giới hạn của nó:

- `T` không có bound tường minh thường bị xóa thành `Object`.
- `T extends Number` bị xóa thành `Number`.
- `List<String>` và `List<Integer>` đều có kiểu runtime là `List`.

Ví dụ:

~~~java
interface Handler<T> {
    T handle(T input);
}
~~~

Về mặt chữ ký bytecode sau erasure, phương thức tương ứng có dạng gần như:

~~~java
Object handle(Object input);
~~~

Điều đó **không có nghĩa** source code của `Handler<String>` bỗng chấp nhận mọi object. Compiler vẫn kiểm tra `String` tại nơi sử dụng generic type. Erasure là quy tắc chuyển đổi để duy trì tương thích bytecode và generic của Java, không xóa toàn bộ kiểm tra kiểu trong mã nguồn.

Hai phương thức chỉ khác tham số generic nhưng có cùng kiểu thô sẽ xung đột sau erasure:

~~~java
interface InvalidProcessor {
    // KHÔNG HỢP LỆ: cả hai tham số đều bị xóa thành List.
    // void process(List<String> values);
    // void process(List<Integer> values);
}
~~~

Compiler không thể tạo hai method descriptor riêng cho cùng tên `process` và cùng tham số `List`. Ngược lại, kiểu thô khác nhau vẫn có thể tạo overload:

~~~java
interface ValidProcessor {
    void process(java.util.List<String> values);
    void process(java.util.Set<Integer> values);
}
~~~

Một overload nhận `List`, overload kia nhận `Set`; sau erasure chữ ký vẫn khác nhau.

**Hệ quả cho Mockito:** không thể dùng matcher để “chọn” một chữ ký mà Java không thể phân biệt. Trước tiên phải hiểu chữ ký source và kiểu tĩnh của đối số; sau đó mới chọn matcher phù hợp.

## 3. Bridge method là gì?

Xét implementation cụ thể của `Handler<T>`:

~~~java
class StringHandler implements Handler<String> {
    @Override
    public String handle(String input) {
        return "[" + input.trim() + "]";
    }
}
~~~

Ở mã nguồn, class chỉ khai báo `handle(String)`. Nhưng interface sau erasure yêu cầu một method có descriptor tương ứng `handle(Object)`. Để lời gọi qua tham chiếu `Handler` vẫn dispatch đến implementation đúng, compiler tạo thêm **bridge method** tương đương về ý tưởng:

~~~java
// PSEUDOCODE: compiler sinh ra, không viết thủ công.
public Object handle(Object input) {
    return handle((String) input);
}
~~~

Bridge method thường được đánh dấu bằng các cờ bytecode `ACC_BRIDGE` và `ACC_SYNTHETIC`. Nó chuyển tiếp đến phương thức source-level và thực hiện cast cần thiết.

~~~mermaid
flowchart TD
    A["Caller có Handler&lt;String&gt;"] --> B["handle(Object)<br/>bridge method do compiler sinh"]
    B --> C["Cast Object thành String"]
    C --> D["StringHandler.handle(String)<br/>method trong source"]
    D --> E["Kết quả String"]
~~~

Bridge method không phải overload mà lập trình viên tự định nghĩa. Nó tồn tại để bảo toàn quy tắc overriding khi kiểu generic bị xóa.

### Xem bridge method bằng javap

Nếu class được biên dịch vào thư mục `out`, có thể xem bytecode bằng:

~~~bash
javac -d out Handler.java StringHandler.java
javap -classpath out -p -c -v StringHandler
~~~

Trong output, tìm method `handle(java.lang.Object)` và các cờ tương tự `ACC_BRIDGE, ACC_SYNTHETIC`. Output thực tế phụ thuộc phiên bản compiler và cách trình bày; điều cần nhận diện là method bridge gọi method source-level `handle(java.lang.String)` sau khi cast.

Không nên dùng output javap làm assertion trong unit test nghiệp vụ. Đây là công cụ chẩn đoán bytecode khi điều tra vấn đề tương thích hoặc dispatch.

## 4. Bridge method không phải overload nghiệp vụ

| Khái niệm | Được tạo bởi | Có phải API source-level mới? | Ví dụ |
| --- | --- | --- | --- |
| Generic method/class | Lập trình viên khai báo tham số kiểu | Có | `Handler<T>` |
| Override | Lập trình viên triển khai method của kiểu cha/interface | Có | `StringHandler.handle(String)` |
| Bridge method | Compiler sinh để giữ dispatch sau erasure | Không, là chi tiết bytecode | `handle(Object)` tổng hợp |
| Overload | Lập trình viên khai báo nhiều chữ ký cùng tên | Có | `find(String)` và `find(UUID)` |

Khi viết Mockito test, hãy stub và verify **method source-level qua kiểu tham chiếu có kiểu rõ ràng**. Không cố gọi bridge method bằng reflection hoặc raw type chỉ để làm test “đi sâu” hơn. Compiler và JVM đã xử lý bridge cho dispatch; Mockito cũng có cơ chế xử lý bridge method trong việc nhận diện phương thức. Cách sử dụng ổn định là dựa trên API Java mà caller thực sự nhìn thấy, không phụ thuộc tên/descriptor tổng hợp.

## 5. Generic interface với Mockito: giữ kiểu tham chiếu cụ thể

Test dùng JUnit Jupiter và MockitoExtension:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class StringHandlerTest {
    @Mock Handler<String> handler;

    @Test
    void stubVaVerifyTheoKieuString() {
        when(handler.handle("hello")).thenReturn("HELLO");

        String actual = handler.handle("hello");

        assertEquals("HELLO", actual);
        verify(handler).handle("hello");
    }
}
~~~

Field `handler` có kiểu source-level `Handler<String>`, nên compiler kiểm tra đầu vào và kết quả là `String`. Mockito vẫn tạo mock dựa trên kiểu runtime đã erasure; annotation generic không tạo một class runtime riêng cho `Handler<String>`.

Với class triển khai generic interface:

~~~java
@ExtendWith(MockitoExtension.class)
class ConcreteStringHandlerTest {
    @Mock StringHandler handler;

    @Test
    void mockImplementationCoBridgeMethod() {
        when(handler.handle(" hello ")).thenReturn("STUBBED");

        assertEquals("STUBBED", handler.handle(" hello "));
        verify(handler).handle(" hello ");
    }
}
~~~

Test tiếp tục dùng method `handle(String)` được khai báo trong source. Không cần và không nên stub riêng bridge method `handle(Object)`.

### Cẩn thận khi dùng raw type

Đây là cách dễ làm mất an toàn kiểu:

~~~java
// RAW TYPE: compiler không còn kiểm tra T là String.
Handler raw = new StringHandler();

Object result = raw.handle(42); // Có thể ném ClassCastException trong bridge.
~~~

Khi lời gọi đi qua raw interface, compiler cho phép truyền `Integer` như một `Object`. Bridge method của `StringHandler` cố cast đầu vào sang `String` và có thể ném `ClassCastException`. Mockito không thể biến một raw type không an toàn thành API có kiểu đúng.

**Cách tốt hơn:** khai báo `Handler<String>` hoặc `Handler<User>` ngay tại field, tham số constructor và biến trong test. Tránh raw type, cast unchecked và `@SuppressWarnings("unchecked")` nếu không có lý do kỹ thuật rõ ràng.

## 6. Mockito matcher với overload: kiểu tĩnh quyết định method

Giả sử một cổng tra cứu có hai overload:

~~~java
import java.util.UUID;

interface CustomerLookup {
    Customer find(String customerCode);
    Customer find(UUID customerId);
}

record Customer(String id, String name) {}
~~~

Các stub sau chọn overload rõ ràng:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

when(lookup.find(anyString())).thenReturn(
    new Customer("C-7", "An")
);

when(lookup.find(any(UUID.class))).thenReturn(
    new Customer("C-8", "Bình")
);
~~~

- `anyString()` có kiểu biểu thức `String`, nên Java chọn `find(String)`.
- `any(UUID.class)` có kiểu `UUID`, nên Java chọn `find(UUID)`.
- `any()` generic không chỉ rõ kiểu đủ cụ thể trong trường hợp này; Java có thể báo overload ambiguous.

Ví dụ không biên dịch:

~~~java
// KHÔNG BIÊN DỊCH: any() có thể suy diễn thành String hoặc UUID.
// when(lookup.find(any())).thenReturn(customer);
~~~

Có thể chỉ rõ type witness cho generic matcher:

~~~java
when(lookup.find(
    org.mockito.ArgumentMatchers.<String>any()
)).thenReturn(new Customer("C-7", "An"));
~~~

Nhưng `anyString()` thường dễ đọc hơn. Cũng cần nhớ `anyString()` không khớp `null`, còn generic `any()` có thể khớp `null`. Khi cần khớp null, hãy chọn overload có kiểu rõ:

~~~java
import static org.mockito.ArgumentMatchers.isNull;

when(lookup.find(isNull(String.class)))
    .thenReturn(new Customer("UNKNOWN", "Khách chưa định danh"));
~~~

Trong mã nguồn gọi trực tiếp `lookup.find(null)` cũng bị nhập nhằng vì `String` và `UUID` là hai kiểu tham chiếu không liên quan. Ép kiểu sẽ chọn overload:

~~~java
lookup.find((String) null);
~~~

Không dùng `null` chỉ để vượt qua compiler; test nên phản ánh hợp đồng API về việc có chấp nhận giá trị null hay không.

## 7. Generic method và matcher có kiểu

Một API có thể khai báo method generic:

~~~java
interface PayloadDecoder {
    <T> T decode(byte[] payload, Class<T> targetType);
}
~~~

Caller cung cấp `Class<T>` để xác định kiểu đích. Khi stubbing, để kiểu generic được suy ra từ class literal:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

User expected = new User("U-7", "Mai");

when(decoder.decode(
    any(byte[].class),
    eq(User.class)
)).thenReturn(expected);
~~~

Đoạn ví dụ giả định `User` là kiểu domain đã được định nghĩa và `decoder` là mock `PayloadDecoder`. `any(byte[].class)` chọn tham số mảng byte; `eq(User.class)` chọn kiểu đích. Giá trị trả về `expected` là **đối tượng thật do test tạo**, không phải matcher.

Với method generic có tham số đầu vào kiểu `T`:

~~~java
interface EchoPort {
    <T> T echo(T value);
}
~~~

có thể gọi theo một kiểu cụ thể:

~~~java
EchoPort echo = ...;
String text = echo.echo("hello");
Integer number = echo.echo(7);
~~~

## 8. Overload và generic erasure cùng xuất hiện

Ví dụ:

~~~java
import java.util.UUID;

interface DocumentLookup {
    Document find(String key);
    Document find(UUID id);
    <T> T decode(byte[] data, Class<T> targetType);
}

record Document(String id) {}
~~~

Ba method có mục đích khác nhau:

- `find(String)` và `find(UUID)` là overload do source code khai báo.
- `decode(byte[], Class<T>)` là generic method; `T` được suy ra từ tham số `Class<T>` và ngữ cảnh trả về.
- Không có bridge method chỉ vì một method generic tồn tại. Bridge method thường phát sinh khi **một implementation override method mà chữ ký sau erasure không còn trùng trực tiếp với chữ ký source-level đã chuyên biệt hóa**.

Trong Mockito test, cấu hình riêng theo từng chữ ký:

~~~java
when(lookup.find(anyString())).thenReturn(new Document("DOC-1"));

when(lookup.find(any(UUID.class)))
    .thenReturn(new Document("DOC-2"));

when(lookup.decode(
    any(byte[].class),
    eq(Document.class)
)).thenReturn(new Document("DOC-3"));
~~~

Không có matcher “chọn bridge”. Overload được Java chọn từ kiểu tham số; generic return type được suy luận từ chữ ký; bridge dispatch được compiler/JVM xử lý khi gọi implementation.

## 9. ArgumentCaptor với generic type

Khi cần thu đối số generic, khai báo captor với kiểu cụ thể:

~~~java
interface EventSink<T> {
    void publish(T event);
}

record UserCreated(String userId, String email) {}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Giả định sink là mock EventSink<UserCreated> và SUT đã publish.
ArgumentCaptor<UserCreated> captor =
    ArgumentCaptor.forClass(UserCreated.class);

verify(sink).publish(captor.capture());

UserCreated actual = captor.getValue();
assertEquals("U-7", actual.userId());
assertEquals("mai@example.test", actual.email());
~~~

Ở runtime, `EventSink<T>` vẫn bị erasure; nhưng captor được tạo với `UserCreated.class` nên có kiểu cụ thể phù hợp với đối số cần kiểm tra. Với kiểu generic lồng như `List<UserCreated>`, Java không có `List<UserCreated>.class`. Khi cần capture list, có thể dùng `ArgumentCaptor.forClass(List.class)` nhưng sẽ có raw/unchecked warning; hãy giới hạn cast ở một helper nhỏ và chỉ khi thật sự cần kiểm tra nội dung generic. Nếu có thể, thiết kế một request/record cụ thể thay vì truyền generic collection không định danh qua ranh giới.

Không nên capture để kiểm tra mọi chi tiết nội bộ. Nếu expected object đã có `equals` theo giá trị, `verify(sink).publish(expected)` có thể rõ hơn.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `reference to find is ambiguous` | Matcher `any()` hoặc `null` không đủ kiểu giữa các overload | Dùng `anyString()`, `any(UUID.class)`, `isNull(String.class)` hoặc cast có chủ đích. |
| `name clash: same erasure` | Hai method generic khác tham số kiểu nhưng cùng chữ ký sau erasure | Đổi tên method, đổi kiểu thô hoặc thiết kế API khác. |
| `ClassCastException` trong bridge method | Raw type hoặc unchecked cast truyền kiểu không đúng cho implementation | Giữ generic type cụ thể từ declaration đến SUT. |
| Stub đã khai báo nhưng không được sử dụng | SUT gọi overload khác hoặc mock khác | Kiểm tra kiểu tĩnh của biến, đối số thực tế và dependency được inject. |
| `UnnecessaryStubbingException` | Stub không được nhánh test dùng | Đặt stub sát test cần nó; xóa cấu hình thừa. |
| `InvalidUseOfMatchersException` | Trộn matcher và literal trong cùng lời gọi, hoặc gọi matcher ngoài ngữ cảnh | Khi đã dùng matcher, bọc đối số literal còn lại bằng `eq(...)`; không dùng matcher làm dữ liệu. |
| Verify bridge method không như kỳ vọng | Test phụ thuộc vào method tổng hợp thay vì API source-level | Verify method được khai báo trong interface/class với kiểu tham chiếu có kiểu. |
| `WrongTypeOfReturnValue` | Kiểu trả về stub không tương thích method được Java chọn | Kiểm tra overload và generic return type đã được suy luận. |
| Captor generic cần raw cast | Không có class literal cho tham số generic lồng | Capture bằng kiểu runtime có sẵn, giới hạn unchecked cast hoặc thiết kế request cụ thể. |

Khi đọc stack trace, phân biệt lỗi ở **compile time** (Java không chọn được overload hoặc name clash sau erasure) với lỗi **runtime** (ClassCastException do raw type, stubbing sai hoặc matcher misuse). Mockito không thể sửa một chữ ký Java không hợp lệ.
## 11. Thực hành: chọn đúng overload và không phụ thuộc bridge

Cho API sau:

~~~java
import java.util.UUID;

interface ProfilePort<T> {
    T load(String username);
    T load(UUID profileId);
}

interface Transformer<T> {
    T transform(T input);
}

final class StringTransformer implements Transformer<String> {
    @Override
    public String transform(String input) {
        return input.trim().toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

**Yêu cầu:**

1. Viết hai stub cho `ProfilePort<User>`: một cho username `"mai"`, một cho UUID. Dùng matcher có kiểu cho từng overload.
2. Giải thích vì sao `load(any())` có thể gây ambiguous compile error.
3. Viết test cho `StringTransformer` qua `Transformer<String>` để kiểm tra `transform(" hello ")` trả `"HELLO"`.
4. Mô tả bridge method mà compiler có thể sinh cho `StringTransformer.transform(String)` sau erasure.
5. Giải thích vì sao test nên verify `transform(" hello ")` qua API source-level, không verify method synthetic `transform(Object)`.
6. Thử dùng raw `Transformer` truyền một `Integer` vào `StringTransformer`; dự đoán vì sao có thể xảy ra `ClassCastException`.

**Gợi ý stubbing:**

~~~java
when(profilePort.load(anyString()))
    .thenReturn(new User("U-7", "Mai"));

when(profilePort.load(any(UUID.class)))
    .thenReturn(new User("U-8", "Mai"));
~~~

Đây là các dòng gợi ý đặt trong test có `@Mock ProfilePort<User> profilePort`. `User` là record/domain type do bài tập định nghĩa. Test hoàn chỉnh cần gọi service/SUT sử dụng cổng đó và assert kết quả; không chỉ gọi mock trực tiếp rồi so sánh với giá trị đã stub.

## 12. Checklist trước khi viết Mockito test với generic và overload

- **Kiểu tham chiếu:** Field/biến mock có giữ generic type cụ thể như `Repository<User, UUID>` không?
- **Overload:** Kiểu tĩnh của từng đối số có làm Java chọn đúng method mong muốn?
- **Matcher:** Có dùng matcher có kiểu khi `any()`/`null` gây ambiguous không?
- **Erasure:** Có hai method khác tham số generic nhưng cùng chữ ký thô không hợp lệ?
- **Bridge:** Có đang coi bridge method là API nghiệp vụ hoặc cố verify chi tiết synthetic?
- **Raw type:** Có raw declaration hay unchecked cast làm mất kiểm tra kiểu không?
- **Stubbing:** Giá trị `thenReturn` có tương thích với method/overload thực sự được chọn?
- **Captor:** Có dùng class token hợp lệ cho kiểu runtime và giới hạn unchecked cast?
- **Verification:** Chỉ xác minh tác động nghiệp vụ; không khóa test vào bridge/self-call/chi tiết bytecode?
- **SUT:** Test có chạy logic thật và assert kết quả công khai?

**Tài liệu tra cứu:** [Java Language Specification — Type Erasure](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6), [JLS — Method Overloading and Resolution](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12), [Java Compiler javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html), và [Mockito Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html). Hãy đối chiếu tài liệu với phiên bản JDK/Mockito mà dự án đang dùng.

**Ghi nhớ:** Generic cung cấp kiểm tra kiểu ở compile time; type erasure chuyển chữ ký generic sang kiểu runtime; bridge method giữ cho overriding và dispatch hoạt động sau erasure; overload được Java chọn từ kiểu tĩnh của đối số. Khi dùng Mockito, giữ mock và captor có kiểu cụ thể, chọn matcher đúng overload, và verify API source-level. Không cần kiểm thử riêng bridge method hoặc dựa vào raw type để đạt độ bao phủ; hãy bảo vệ hành vi nghiệp vụ với test rõ ràng, ổn định khi refactor.
