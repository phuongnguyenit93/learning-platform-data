# Kết hợp ghi đè generic và phương thức bridge

## 1. Vì sao kiểu trả về đồng biến liên quan đến generics?

Khi xây dựng hệ thống Java, ta thường bắt đầu bằng một interface tổng quát, chẳng hạn `Repository<T>`, rồi tạo lớp triển khai cho dữ liệu cụ thể như `User`. Người gọi muốn nhận đúng kiểu `User` mà không phải ép kiểu thủ công. Java cho phép phương thức ghi đè (*override*) trả về một **kiểu tham chiếu cụ thể hơn** so với phương thức mà nó ghi đè. Cơ chế này được gọi là **kiểu trả về đồng biến** (*covariant return type*).

Generics cũng hỗ trợ truyền thông tin kiểu từ một hợp đồng tổng quát đến lớp triển khai. Tuy nhiên, generic type arguments phần lớn bị **xóa kiểu (*type erasure*)** trong biểu diễn phương thức ở bytecode. Để những lời gọi được biên dịch theo chữ ký đã bị xóa kiểu vẫn chạy đúng, trình biên dịch Java có thể sinh thêm **phương thức bridge** (*bridge method*).

Đây là chủ đề của chương **Kiểu trả về đồng biến** trong module `JAVA_VERSION_JAVA5`: generics và covariant returns đều là nền tảng Java 5 vẫn được dùng trong Java hiện đại. Bài này kết nối ba ý tưởng:

- **Override:** lớp con hoặc lớp triển khai cung cấp hành vi cho hợp đồng của supertype.
- **Covariant return:** kết quả trả về có thể chuyên biệt hơn, miễn thỏa quy tắc kiểu của Java.
- **Bridge method:** một phương thức do compiler sinh ra nhằm bảo toàn quan hệ override và khả năng gọi qua chữ ký JVM sau erasure.

Sau bài học, bạn có thể đọc đúng mã Java có generic override, giải thích vì sao Reflection có thể thấy nhiều phương thức dường như trùng tên, và tránh nhầm bridge method với overload do lập trình viên khai báo.

## 2. Ghi đè với kiểu trả về đồng biến

Trước Java 5, các giới hạn về kiểu trả về khi override chặt hơn. Covariant return cho phép lớp con trả về một subtype tham chiếu thay cho kiểu trả về ở phương thức cha.

~~~java
class Document {
    public Document duplicate() {
        return new Document();
    }
}

class PdfDocument extends Document {
    @Override
    public PdfDocument duplicate() {
        return new PdfDocument();
    }
}
~~~

Ở đây, phương thức `Document.duplicate()` trả `Document`, còn `PdfDocument.duplicate()` trả `PdfDocument`. Vì `PdfDocument extends Document`, phương thức con là một override hợp lệ.

~~~java
Document document = new PdfDocument();
Document copy = document.duplicate(); // Runtime dispatch sang PdfDocument

PdfDocument pdf = new PdfDocument();
PdfDocument pdfCopy = pdf.duplicate(); // Kiểu kết quả cụ thể hơn
~~~

Trong phương thức ghi đè, **kiểu trả về không tham gia việc chọn overload theo cú pháp nguồn**: không thể khai báo hai phương thức Java chỉ khác kiểu trả về mà có cùng tên và tham số. Đồng biến chỉ hợp lệ trong quan hệ override, dựa vào kiểu trả về của supertype.

| Tình huống | Hợp lệ? | Nguyên nhân |
| --- | --- | --- |
| Cha trả `Document`, con trả `PdfDocument` | Có | `PdfDocument` là subtype của `Document` |
| Cha trả `Object`, con trả `String` | Có | `String` là subtype của `Object` |
| Cha trả `Number`, con trả `Integer` | Có | `Integer` là subtype của `Number` |
| Cha trả `String`, con trả `Integer` | Không | Hai kiểu trả về không tương thích cho override |
| Cha trả `int`, con trả `long` | Không | Primitive không sử dụng cơ chế covariant return |
| Cha trả `void`, con trả kiểu có giá trị | Không | Không thể thay đổi `void` thành kiểu trả về khác |

Các ràng buộc khác của override vẫn có hiệu lực: không thu hẹp quyền truy cập, không override phương thức `final` hoặc `static`, và phải thỏa quy tắc checked exceptions. `@Override` yêu cầu compiler kiểm tra ý định, nhưng không phải tác nhân tạo ra kiểu trả về đồng biến.

## 3. Generic specialization tạo ra kiểu trả về cụ thể

Xét một hợp đồng generic dùng kiểu `T`:

~~~java
interface Repository<T> {
    T findById(long id);
}

final class User {
    private final long id;
    private final String name;

    User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long id() {
        return id;
    }

    public String name() {
        return name;
    }
}

final class UserRepository implements Repository<User> {
    @Override
    public User findById(long id) {
        return new User(id, "alice");
    }
}
~~~

`UserRepository` hiện thực `Repository<User>`; ở cấp độ kiểm tra kiểu của mã nguồn, phương thức cần triển khai có kiểu kết quả `User`. Người dùng API có thể gọi:

~~~java
Repository<User> repository = new UserRepository();
User user = repository.findById(42L);

System.out.println(user.name()); // alice
~~~

Không cần ép `(User)` trong mã nguồn người gọi. Trình biên dịch đã kiểm tra hợp đồng `Repository<User>`. Tuy nhiên, **bytecode của interface `Repository<T>` không mang một phương thức riêng cho mỗi giá trị `T`**. Đó là lúc type erasure và bridge method trở nên liên quan.

**Phân biệt hai chiều thông tin:**

- Ở cấp **source/generic signature**, `Repository<User>` cung cấp kiểu trả về `User` cho lời gọi và cho kiểm tra override.
- Ở cấp **erased descriptor** của phương thức `Repository.findById(long)`, biến kiểu không ràng buộc `T` trở thành `Object`.

Hai biểu diễn này cần tương thích với nhau để lời gọi qua biến kiểu `Repository<User>` vẫn thực thi đúng phương thức của `UserRepository`.

## 4. Type erasure: chữ ký source và chữ ký runtime khác nhau thế nào?

Với một tham số kiểu không có upper bound tường minh, Java dùng `Object` làm kiểu xóa:

~~~java
interface Repository<T> {
    T findById(long id);
}
~~~

Ta có thể hình dung dạng erased của phương thức là:

~~~java
// Minh họa chữ ký sau erasure, KHÔNG phải mã nguồn cần viết:
interface RepositoryErased {
    Object findById(long id);
}
~~~

Trong khi đó, lớp triển khai có phương thức:

~~~java
// Phương thức khai báo bằng source:
public User findById(long id) {
    return new User(id, "alice");
}
~~~

Ở mức JVM, **method descriptor bao gồm cả kiểu trả về**. Vì vậy, hai descriptor sau là khác nhau:

~~~text
Repository.findById   (J)Ljava/lang/Object;
UserRepository.findById (J)LUser;
~~~

`J` là ký hiệu JVM cho `long`; `LUser;` minh họa tham chiếu đến lớp `User` trong cùng package (tên nhị phân thực tế có thể bao gồm package). Bytecode có thể có metadata generic signature bổ sung, nhưng JVM cần một phương thức khớp với descriptor của lời gọi đã được biên dịch để bảo đảm dispatch hoạt động theo hợp đồng cũ.

Nếu chỉ có `User findById(long)` trong class triển khai, descriptor đó không giống descriptor erased trả `Object` của interface. Trình biên dịch có thể sinh **bridge** thích hợp để kết nối hai dạng.

Cần phân biệt chữ ký theo **ngôn ngữ Java** với **descriptor JVM**: Java không cho overload chỉ dựa trên kiểu trả về, nhưng bytecode có thể chứa phương thức bridge và phương thức thực thi có cùng tên, cùng tham số, khác kiểu trả về. Người viết ứng dụng không cần tạo các phương thức này bằng tay.

## 5. Cơ chế bridge: compiler giữ tính đa hình sau erasure

Với `UserRepository` ở trên, một trình biên dịch Java thông dụng sẽ tạo ra hai phương thức cùng tên trong bytecode của lớp triển khai:

~~~java
// 1) Phương thức thật do lập trình viên viết:
public User findById(long id) {
    return new User(id, "alice");
}

// 2) Hình dung bridge do compiler sinh (KHÔNG viết vào source):
public Object findById(long id) {
    return findById(id);
}
~~~

Đoạn thứ hai chỉ là **mã giả giải thích bytecode**; hai phương thức này không thể khai báo trực tiếp cùng nhau trong Java source. Bridge có descriptor `(long)Object`, khớp dạng erased của phương thức trong interface. Nó chuyển tiếp lời gọi đến phương thức trả `User` thực sự, và kết quả `User` vốn cũng là một `Object`.

Luồng gọi:

~~~text
Repository<User> reference
            |
            | reference.findById(42)
            v
Repository.findById(long): Object   [descriptor sau erasure]
            |
            | dispatch tới instance UserRepository
            v
UserRepository.findById(long): Object   [bridge]
            |
            | gọi phương thức triển khai
            v
UserRepository.findById(long): User     [phương thức do developer viết]
            |
            v
User instance
~~~

Hệ quả:

1. Lời gọi đa hình qua interface `Repository` vẫn đến lớp triển khai đúng.
2. Mã nguồn người dùng `Repository<User>` vẫn có kiểu kết quả `User` khi compiler kiểm tra.
3. Lớp triển khai có thể dùng kiểu trả về cụ thể `User` mà không buộc developer viết thêm một method trả `Object`.
4. Trong Reflection, có thể nhìn thấy cả phương thức thực và bridge, tùy API chọn và cách trình biên dịch tạo bytecode.

**Bridge được sinh khi cần**, không phải mọi phương thức có `@Override` đều có bridge. Annotation `@Override` không kích hoạt bridge; nó chỉ yêu cầu compiler xác minh quan hệ override.

## 6. Ví dụ tự chạy: quan sát bridge với Reflection

Ví dụ dưới đây độc lập trong file `BridgeMethodDemo.java`. Nó chỉ dùng API JDK, không cần thư viện ngoài:

~~~java
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;

public final class BridgeMethodDemo {
    interface Provider<T> {
        T provide();
    }

    static final class TextProvider implements Provider<String> {
        @Override
        public String provide() {
            return "ready";
        }
    }

    public static void main(String[] args) {
        Provider<String> provider = new TextProvider();
        System.out.println(provider.provide()); // ready

        Method[] methods = TextProvider.class.getDeclaredMethods();
        Arrays.sort(methods, Comparator.comparing(Method::toString));

        for (Method method : methods) {
            if (!method.getName().equals("provide")) {
                continue;
            }
            System.out.printf(
                    "name=%s, return=%s, bridge=%s, synthetic=%s%n",
                    method.getName(),
                    method.getReturnType().getSimpleName(),
                    method.isBridge(),
                    method.isSynthetic()
            );
        }
    }
}
~~~

Một bản biên dịch bằng `javac` cho thấy các dòng tương ứng với:

~~~text
ready
name=provide, return=Object, bridge=true, synthetic=true
name=provide, return=String, bridge=false, synthetic=false
~~~

Thứ tự liệt kê tự nhiên của `getDeclaredMethods()` **không được bảo đảm**; vì thế code chủ động sắp xếp để dễ quan sát, và khi phân tích chỉ nên dựa vào các cờ/kiểu thực thay vì chỉ số mảng. Thứ tự sau sắp xếp cũng chỉ phục vụ hiển thị, không phải một hợp đồng hành vi.

Các API quan trọng:

| Reflection API | Ý nghĩa |
| --- | --- |
| `Class.getDeclaredMethods()` | Trả các method khai báo trong class, gồm method synthetic/bridge nếu có |
| `Method.isBridge()` | Nhận diện method được đánh dấu bridge trong bytecode |
| `Method.isSynthetic()` | Nhận diện method được tạo bởi compiler/công cụ ngoài source |
| `Method.getReturnType()` | Lấy kiểu trả về đã được biểu diễn ở runtime |
| `Method.getGenericReturnType()` | Đọc kiểu trả về theo generic metadata nếu có |
| `Method.getParameterTypes()` | Đọc các kiểu tham số sau erasure |
| `Method.getGenericParameterTypes()` | Đọc dạng tham số generic nếu có metadata |

Một phương thức bridge thông thường cũng là synthetic, nhưng **không phải mọi synthetic method đều là bridge**. Khi cần kiểm tra riêng bridge, dùng `isBridge()` thay vì chỉ suy luận từ `isSynthetic()`.

## 7. Bridge không chỉ xử lý kiểu trả về: tham số generic cũng bị xóa

Nếu biến kiểu `T` xuất hiện ở **tham số**, compiler có thể cần thêm bridge để nhận đối số theo descriptor erased rồi chuyển sang method đã chuyên biệt hóa.

~~~java
interface Converter<T> {
    T convert(T value);
}

final class TrimConverter implements Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}
~~~

Sau type erasure, hợp đồng `Converter<T>` có dạng `Object convert(Object)`. Trong khi phương thức source của `TrimConverter` là `String convert(String)`.

Hãy hình dung bridge được compiler sinh:

~~~java
// Mã giả mô tả bridge; KHÔNG viết vào source:
public Object convert(Object value) {
    return convert((String) value);
}
~~~

Bridge thực hiện một phép ép kiểu vì phía triển khai cần `String`. Với mã Java có generics đúng, compiler ngăn phần lớn lời gọi sai kiểu:

~~~java
Converter<String> converter = new TrimConverter();
String value = converter.convert("  java  "); // "java"
~~~

Nếu một thành phần dùng raw type, Reflection sai cách hoặc bytecode không tuân hợp đồng truyền đối số không phải `String` vào method bridge, phép ép kiểu bên trong có thể ném `ClassCastException`. Bridge **không biến generic thành cơ chế kiểm tra kiểu đầy đủ ở runtime**; nó chỉ giúp lời gọi theo descriptor erased được chuyển tiếp đúng.

Ở cấp source, `convert(String)` triển khai `Converter<String>.convert(String)` và `@Override` là hợp lệ. Đừng nhầm sự khác nhau giữa descriptor erased và chữ ký source đã chuyên biệt hóa với một overload tùy ý.

## 8. Bound của biến kiểu quyết định erased signature

Erasure không phải lúc nào cũng là `Object`. Nếu tham số kiểu có bound, erasure của nó là **bound đầu tiên sau erasure**.

~~~java
abstract class NumberReader<T extends Number> {
    public abstract T read();
}

final class IntegerReader extends NumberReader<Integer> {
    @Override
    public Integer read() {
        return 42;
    }
}
~~~

Trong `NumberReader<T extends Number>`, `T` xóa thành `Number`, nên phương thức superclass có erased return `Number`. Lớp `IntegerReader` trả về `Integer`. Compiler có thể sinh bridge có chữ ký tương ứng:

~~~java
// Mã giả mô tả bytecode của IntegerReader:
public Number read() {
    return read(); // Chuyển tiếp đến Integer read()
}
~~~

| Khai báo biến kiểu | Bound đầu tiên | Kiểu erased |
| --- | --- | --- |
| `<T>` | `Object` ngầm định | `Object` |
| `<T extends Number>` | `Number` | `Number` |
| `<T extends CharSequence & Comparable<T>>` | `CharSequence` | `CharSequence` |
| `<T extends Runnable & AutoCloseable>` | `Runnable` | `Runnable` |

Một bound có thể gồm nhiều interface; `getBounds()` trả toàn bộ danh sách, còn erased descriptor dùng bound đầu tiên. Vì vậy khi phân tích Reflection/bridge, không nên mặc định mọi generic method trả `Object`.

## 9. Covariant return có thể cần bridge ngay cả khi không có generics

Ví dụ `Document`/`PdfDocument` ở đầu bài không dùng tham số kiểu. Tuy nhiên, override trả `PdfDocument` cụ thể hơn `Document` cũng có thể khiến compiler cần bridge để bảo đảm phương thức mang descriptor của superclass vẫn dispatch đúng ở runtime.

~~~java
class BaseEvent {
    public BaseEvent copy() {
        return new BaseEvent();
    }
}

class SpecialEvent extends BaseEvent {
    @Override
    public SpecialEvent copy() {
        return new SpecialEvent();
    }
}
~~~

Phương thức lớp cha có descriptor trả `BaseEvent`, lớp con trả `SpecialEvent`. Trình biên dịch thường sinh một bridge có descriptor trả `BaseEvent`, chuyển tiếp đến `SpecialEvent copy()`.

Điều này nhấn mạnh: **bridge phục vụ tương thích các chữ ký đã được biên dịch của quan hệ override**, không chỉ xử lý các tham số kiểu generic. Đừng định nghĩa bridge là “một phương thức được sinh chỉ khi dùng `<T>`”.

Cũng không nên suy luận ngược rằng mọi thay đổi kiểu trả về đều cần bridge. Compiler có thể không cần bridge khi erased descriptor của phương thức override đã khớp hoặc trong những tình huống phương thức không thực sự override. Dựa vào kết quả `Method.isBridge()` hoặc bytecode thực tế để xác nhận cho từng class cụ thể.

## 10. Phân biệt generic method với phương thức dùng type variable của class

Một generic method **tự khai báo** tham số kiểu ở vị trí trước kiểu trả về:

~~~java
class GenericUtility {
    public <T> T identity(T input) {
        return input;
    }
}
~~~

Phương thức trên độc lập với generic class. Sau erasure, `identity` có dạng `Object identity(Object)`. Nếu lớp con viết:

~~~java
class StringUtility extends GenericUtility {
    // Đây là overload, không ghi đè phương thức generic identity(T):
    public String identity(String input) {
        return input;
    }
}
~~~

Hai phương thức có danh sách tham số source khác nhau. `@Override` trên `StringUtility.identity(String)` sẽ bị compiler từ chối. Bridge không thể “sửa hộ” một khai báo không hình thành quan hệ override hợp lệ.

Ngược lại, một class triển khai `Repository<User>` đã **chuyên biệt hóa type variable của interface** `Repository<T>`. Compiler có thể xét `User findById(long)` là phương thức triển khai đúng hợp đồng rồi tự tạo bridge nếu cần.

Có thể ghi đè một generic method bằng một generic method tương thích mà vẫn giữ tham số kiểu ở method:

~~~java
class EchoBase {
    public <T> T echo(T value) {
        return value;
    }
}

class EchoChild extends EchoBase {
    @Override
    public <T> T echo(T value) {
        return value;
    }
}
~~~

Ví dụ này có cùng kiểu erased ở lớp cha và lớp con, nên **không tự động đòi hỏi bridge chỉ vì phương thức có `<T>`**. Muốn hiểu có cần bridge không, phải xét quan hệ override cùng descriptor sau erasure.

## 11. Reflection và các framework: vì sao một tên method xuất hiện nhiều lần?

Các framework Java có thể quét method để đọc annotation, tìm handler, xây schema, gọi plugin hoặc tìm getter. Với một class triển khai generic interface, `getDeclaredMethods()` có thể cho thấy cả:

- Phương thức nghiệp vụ thật như `String convert(String)`.
- Phương thức bridge như `Object convert(Object)` do compiler sinh.

Nếu một scanner chỉ xét **tên phương thức** mà không phân biệt method bridge, nó có thể:

- Đăng ký cùng một hành vi hai lần, dù hai method cùng chuyển đến một triển khai.
- Chọn nhầm phương thức trả `Object` thay vì `String` khi suy luận metadata.
- Đọc annotation sai chỗ hoặc dựa vào giả định annotation được sao chép sang bridge.
- Gọi nhầm một bridge bằng Reflection với đối số không tương thích và gặp `ClassCastException`.

Một công cụ phân tích method của lớp triển khai có thể bắt đầu bằng cách bỏ qua bridge trong những tình huống chỉ cần method source:

~~~java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public final class MethodScanner {
    public static List<Method> userDeclaredMethods(Class<?> type) {
        List<Method> result = new ArrayList<>();
        for (Method method : type.getDeclaredMethods()) {
            if (method.isBridge() || method.isSynthetic()) {
                continue;
            }
            result.add(method);
        }
        return List.copyOf(result);
    }
}
~~~

Đây là một **chính sách quét mẫu**, phù hợp khi chỉ muốn tìm những method do developer khai báo; không phải quy tắc bắt buộc cho mọi framework. Có thư viện cần liên hệ bridge với method gốc, nhất là để xác định override, kế thừa annotation hoặc xử lý kiểu generic. Nếu chỉ loại bỏ bridge mà không xem cây kiểu, scanner có thể làm mất thông tin cần thiết cho cách tích hợp riêng.

Đặc biệt, **không mặc định annotation của phương thức nguồn xuất hiện y hệt trên bridge**. Hành vi sao chép annotation có thể phụ thuộc compiler và dạng annotation. Framework nghiêm túc cần xác định phương thức đích và nguồn metadata theo quy tắc công khai của nó.

### Chọn phương thức bằng Reflection

`Class.getDeclaredMethods()` không cam kết thứ tự. Đừng dùng phần tử đầu tiên cùng tên hoặc chỉ dựa vào `getName()` để chọn method phù hợp. Khi định danh một method, hãy xét kiểu tham số, kiểu trả về, `isBridge()`, `isSynthetic()` và quan hệ supertype theo nhu cầu. Trong các kiểu kế thừa nhiều tầng, có thể có **nhiều bridge** do compiler sinh để phục vụ những descriptor khác nhau; logic phân tích không nên giả định mỗi tên chỉ có đúng một bridge.

## 12. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`@Override` tạo ra bridge.” | Annotation kiểm tra ý định; compiler sinh bridge khi cần bảo toàn override qua descriptor. |
| “Đã dùng `Repository<User>` thì JVM lưu riêng một method trả `User` ở interface.” | Interface generic có erased descriptor; thông tin generic phục vụ compiler/Reflection không tạo một lớp/method riêng cho mỗi kiểu tham số. |
| “Mọi generic method đều có bridge.” | Bridge chỉ xuất hiện khi quan hệ override và erased descriptor đòi hỏi. |
| “Bridge là một overload do developer viết.” | Bridge do compiler tạo, có cờ bridge và thường synthetic; không khai báo theo dạng source tương tự. |
| “Bridge chỉ xuất hiện khi return type là generic.” | Covariant returns không generic cũng có thể cần bridge; tham số generic có thể tạo bridge cần cast. |
| “`getDeclaredMethods()` chỉ trả method trong source.” | API còn có thể trả method synthetic/bridge trong class file. |
| “Bridge loại bỏ hoàn toàn lỗi ép kiểu runtime.” | Bridge của phương thức nhận tham số có thể cast; dữ liệu sai kiểu vẫn có thể dẫn đến `ClassCastException`. |
| “Type erasure làm mất mọi thông tin generic trong class file.” | Erased descriptor mất đối số kiểu, nhưng metadata generic signature có thể tồn tại và được Reflection đọc. |
| “Chỉ cần nhìn tên phương thức để biết override.” | Phải đối chiếu chữ ký, kiểu trả về tương thích, supertype và quy tắc ngôn ngữ. |
| “Có bridge thì thay đổi API bất kỳ cũng tương thích.” | Bridge phục vụ những quan hệ override cụ thể; thay đổi public API, kiểu tham số, binary compatibility vẫn cần được đánh giá riêng. |

## 13. Thiết kế API Java hiện đại dựa trên hiểu biết bridge

Khi thiết kế hoặc bảo trì một API có generics và lớp triển khai:

1. **Định nghĩa hợp đồng type-safe ở source:** Ví dụ `interface Loader<T> { T load(String key); }`; không thiết kế API theo tên bridge hoặc erased descriptor.
2. **Chuyên biệt hóa kiểu qua supertype:** `Loader<User>` và `User load(String)` giúp người dùng nhận kiểu cụ thể và compiler có thể tạo bridge khi cần.
3. **Đánh dấu override bằng `@Override`:** Phát hiện sớm lỗi viết sai chữ ký; không bỏ annotation chỉ vì gặp vấn đề liên quan generics.
4. **Giữ quy tắc trả về:** Dùng subtype tham chiếu tương thích; không kỳ vọng kiểu primitive được xử lý đồng biến.
5. **Hiểu boundary của type erasure:** Khi cần phân tích kiểu generic qua Reflection, cân nhắc `getGenericReturnType()`, `ParameterizedType`, `TypeVariable` và metadata của supertype.
6. **Nếu viết framework Reflection, phân biệt method bridge:** Kiểm tra `isBridge()` và quyết định cách liên kết tới method nguồn.
7. **Không dựa vào chi tiết bytecode không thuộc hợp đồng:** Số lượng bridge và thứ tự Reflection có thể khác theo cấu trúc class và compiler; xác minh khi cần.
8. **Đánh giá tương thích API bằng kiểm thử thực:** Bridge hỗ trợ dispatch cho quan hệ override, nhưng không thay thế kiểm tra tích hợp hoặc binary compatibility khi phát hành thư viện.

### Hiệu năng có phải vấn đề lớn?

Bridge về bản chất thường chỉ là một phương thức chuyển tiếp ngắn, đôi khi có ép kiểu tham số. Java runtime và JIT có thể tối ưu lời gọi như những method khác; **không nên thiết kế bỏ generics hoặc bỏ kiểu trả về đồng biến chỉ để tránh bridge**. Nếu profiling thực tế chỉ ra một chi phí đáng kể, đo lường ở đường xử lý cụ thể trước khi thay đổi API. Type safety và khả năng bảo trì thường quan trọng hơn dự đoán về một tầng gọi nhỏ.

## 14. Bài tập kiểm tra hiểu biết

Xét các khai báo sau:

~~~java
interface Source<T extends CharSequence> {
    T fetch();
}

final class TextSource implements Source<String> {
    @Override
    public String fetch() {
        return "data";
    }
}

interface Mapper<T> {
    T map(T input);
}

final class NumberMapper implements Mapper<Integer> {
    @Override
    public Integer map(Integer input) {
        return input + 1;
    }
}
~~~

**Câu hỏi:**

1. Erased return type của `Source<T>.fetch()` là `Object` hay `CharSequence`? Vì sao?
2. `TextSource.fetch()` do developer viết có kiểu trả về gì? Bridge (nếu compiler sinh) có kiểu trả về nào?
3. Erased descriptor của `Mapper<T>.map(T)` dùng những kiểu nào ở tham số và kiểu trả về?
4. Bridge của `NumberMapper.map(Integer)` có cần ép kiểu tham số ở runtime không? Điều gì xảy ra nếu một lời gọi không tuân kiểu generics đưa `String` vào bridge đó?
5. Nếu `TextSource` tự khai báo thêm `String fetch(int version)`, đây là override hay overload? `@Override` có hợp lệ trên khai báo mới không?
6. Nếu scanner Reflection thấy hai phương thức tên `fetch` trong `TextSource`, nên xác định phương thức do người dùng viết bằng cách nào?

### Gợi ý đáp án

1. `CharSequence`: `T` có upper bound là `CharSequence`, nên đây là erasure của `T`.
2. Phương thức nguồn là `String fetch()`; bridge có thể là `CharSequence fetch()` để khớp descriptor của `Source`.
3. `Mapper<T>.map(T)` có kiểu tham số `Object` và kiểu trả về `Object` sau erasure.
4. Có. Bridge cần cast đối số `Object` sang `Integer` trước khi gọi `map(Integer)`; dữ liệu `String` không hợp lệ có thể gây `ClassCastException`.
5. `fetch(int)` là overload do khác số tham số so với `fetch()`. Nó không override phương thức của `Source`, nên `@Override` trên khai báo này sẽ báo lỗi.
6. Dùng metadata `isBridge()`/`isSynthetic()` kết hợp chữ ký và kiểu trả về; không chọn phần tử đầu tiên tùy ý. Nếu framework cần phục hồi hợp đồng generic, còn phải tra cứu interface/supertype.

## 15. Ghi nhớ

**Covariant return** cho phép phương thức override trả về subtype tham chiếu cụ thể hơn; **generic specialization** giúp hợp đồng như `Repository<User>` giữ thông tin kiểu ở source; còn **bridge method** nối lời gọi theo erased JVM descriptor với phương thức chuyên biệt hóa do lập trình viên viết. Hiểu mối quan hệ giữa ba cơ chế này giải thích được vì sao chương trình vẫn dispatch đúng, vì sao Reflection có thể liệt kê phương thức synthetic và vì sao không nên nhầm lỗi chữ ký override với hành vi bridge. Đây là kiến thức tiếp tục hữu ích trong Java hiện đại khi dùng generics, collections, interface, framework Reflection và API có nhiều phiên bản.
