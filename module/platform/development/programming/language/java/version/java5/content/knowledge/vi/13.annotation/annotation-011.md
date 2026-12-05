# @Override và kiểm tra ý định ghi đè

## 1. Vì sao cần khai báo rõ ý định ghi đè?

Khi một lớp con muốn thay đổi hành vi của phương thức được kế thừa, hoặc khi một lớp triển khai phương thức do interface yêu cầu, **tên phương thức giống nhau chưa đủ để bảo đảm phương thức mới thực sự ghi đè (*override*)**. Chỉ cần sai một kiểu tham số, đổi cách viết tên hoặc thay đổi hợp đồng ở lớp cha, lập trình viên có thể vô tình tạo một phương thức khác (*overload*) mà chương trình vẫn biên dịch trong một số tình huống.

Annotation `@Override` yêu cầu trình biên dịch Java xác minh: **phương thức được đánh dấu phải thực sự ghi đè hoặc triển khai phương thức của một kiểu cha theo quy tắc ngôn ngữ**. Nếu không đáp ứng, lỗi xuất hiện khi biên dịch thay vì chỉ bộc lộ lúc chạy ứng dụng.

Đây là một phần quan trọng của module `JAVA_VERSION_JAVA5`: annotation và `@Override` được giới thiệu từ Java 5; cách dùng `@Override` vẫn là thực hành thông dụng trong Java hiện đại, từ thiết kế hướng đối tượng đến các interface của Collections, Executor, callback và ứng dụng dùng nhiều lớp kế thừa.

Sau bài học, bạn có thể:

- Viết `@Override` cho phương thức của lớp cha, lớp trừu tượng và interface.
- Phân biệt **override**, **overload** và **hiding** để hiểu khi nào compiler chấp nhận annotation.
- Phân tích lỗi do khác kiểu tham số, số lượng tham số, kiểu trả về, quyền truy cập hoặc khai báo `static`/`private`/`final`.
- Dùng `@Override` để ngăn lỗi khi thay đổi API và khi triển khai các hợp đồng quan trọng như `equals(Object)` và `hashCode()`.
- Hiểu giới hạn của kiểm tra compile-time: annotation xác minh quan hệ ghi đè, không xác minh đầy đủ ý nghĩa nghiệp vụ của phương thức.

## 2. Một ví dụ: sai chữ ký nhưng tưởng đã ghi đè

Xét hợp đồng xử lý một thông điệp:

~~~java
class MessageHandler {
    public void handle(Object message) {
        System.out.println("Base handler: " + message);
    }
}

class TextHandler extends MessageHandler {
    // Lập trình viên muốn override, nhưng thực tế đây là overload:
    public void handle(String message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

Cả hai phương thức đều tên là `handle`, nhưng kiểu tham số khác nhau: `handle(Object)` và `handle(String)`. Điều này tạo **overload** trong lớp con, không thay thế phương thức `handle(Object)` được kế thừa.

~~~java
public final class DispatchDemo {
    public static void main(String[] args) {
        MessageHandler handler = new TextHandler();
        handler.handle("hello"); // Base handler: hello
    }
}
~~~

Vì biến `handler` có kiểu khai báo `MessageHandler`, compiler chọn chữ ký `handle(Object)` từ các phương thức khả dụng ở kiểu này. Khi chạy, Java tìm bản ghi đè tương ứng với chữ ký `handle(Object)` trong đối tượng thực, nhưng `TextHandler` không ghi đè chữ ký đó. Do vậy phiên bản của lớp cha chạy; `handle(String)` không tự động được chọn lại dựa trên kiểu đối tượng ở runtime.

Thêm `@Override` vào phương thức có ý định thay thế:

~~~java
class TextHandler extends MessageHandler {
    @Override
    public void handle(String message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

Lúc này **compiler báo lỗi**, vì `handle(String)` không ghi đè `handle(Object)`. Cách sửa là dùng đúng chữ ký của lớp cha:

~~~java
class TextHandler extends MessageHandler {
    @Override
    public void handle(Object message) {
        System.out.println("Text handler: " + message);
    }
}
~~~

Khi đó `new TextHandler()` thực sự có bản ghi đè của `handle(Object)`, và lời gọi qua biến kiểu `MessageHandler` sẽ được phân phối đến phương thức của lớp con.

**Điểm quan trọng:** `@Override` không tạo ra quan hệ ghi đè. Quan hệ đó được quyết định bởi các quy tắc của Java; annotation chỉ yêu cầu compiler **kiểm tra ý định đã khai báo**.

## 3. Annotation `@Override` là gì?

`@Override` là annotation chuẩn trong package `java.lang`, nên không cần `import` tường minh:

~~~java
class Parent {
    public String display() {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    public String display() {
        return "child";
    }
}
~~~

Trong Java hiện đại, `@Override` có các đặc điểm:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Vị trí áp dụng | Trên khai báo **phương thức**, không phải trên trường, constructor hoặc một lớp |
| Thời điểm kiểm tra | Trình biên dịch xác minh quan hệ override/implement |
| Vòng đời annotation | Có `RetentionPolicy.SOURCE`: không phải metadata runtime để truy vấn bằng reflection |
| Độ ảnh hưởng đến logic | Không làm thay đổi dynamic dispatch, visibility, việc chọn overload hoặc hiệu năng |
| Giá trị cung cấp | Biến “tôi định ghi đè phương thức này” thành điều kiện biên dịch bắt buộc |

Cú pháp điển hình là đặt annotation ngay trước phương thức:

~~~java
@Override
public String toString() {
    return "some-value";
}
~~~

Với source code Java cần bảo trì, nên sử dụng `@Override` nhất quán ở mọi phương thức thực sự ghi đè/triển khai, thay vì chỉ dùng khi gặp lỗi. Nó là một chỉ dẫn rõ ràng cho cả compiler và người đọc code.

## 4. Ghi đè phương thức từ lớp cha

Ghi đè thực sự xảy ra khi lớp con định nghĩa một **instance method** thỏa quan hệ chữ ký và những giới hạn của ngôn ngữ so với phương thức ở lớp cha. Những đặc điểm cần nhớ:

- Tên và danh sách kiểu tham số phải tạo quan hệ chữ ký phù hợp; chỉ đổi **tên tham số** không ảnh hưởng chữ ký.
- Kiểu trả về phải tương thích với quy tắc override; với kiểu tham chiếu, Java hỗ trợ **covariant return type**.
- Không được thu hẹp quyền truy cập. Ví dụ, phương thức `public` của lớp cha không thể thành `protected` ở lớp con.
- Phương thức ghi đè không thể bổ sung một checked exception mới/rộng hơn mức mà phương thức cha cho phép.
- Các phương thức `static` được xử lý theo cơ chế hiding; phương thức `private` không được kế thừa để override và `final` không cho phép override.

### 4.1. Kiểu trả về covariant

~~~java
class Document {
    public Document copy() {
        return new Document();
    }
}

class PdfDocument extends Document {
    @Override
    public PdfDocument copy() {
        return new PdfDocument();
    }
}
~~~

`PdfDocument` là subtype của `Document`, nên phương thức con có thể trả về `PdfDocument` dù lớp cha khai báo `Document`. Đây là **covariant return**, hoàn toàn hợp lệ. Tuy nhiên, đổi kiểu trả về sang một kiểu không tương thích sẽ không biến phương thức thành overload: Java không dùng kiểu trả về để phân biệt hai overload cùng tên và tham số.

### 4.2. Quy tắc quyền truy cập

~~~java
class BaseService {
    protected void process() {
        // ...
    }
}

class PublicService extends BaseService {
    @Override
    public void process() {
        // Được phép mở rộng visibility từ protected lên public.
    }
}
~~~

Nếu thay `public void process()` bằng `private void process()`, trình biên dịch báo lỗi vì mức truy cập bị thu hẹp. `@Override` giúp biểu đạt ý định, nhưng chính quy tắc override khiến khai báo không hợp lệ.

### 4.3. Checked exceptions

~~~java
import java.io.IOException;

class ReaderBase {
    public String read() throws IOException {
        return "data";
    }
}

class SafeReader extends ReaderBase {
    @Override
    public String read() {
        return "safe"; // Không khai báo checked exception cũng hợp lệ.
    }
}
~~~

Bản override có thể thu hẹp hoặc bỏ checked exceptions được khai báo. Nhưng nếu `SafeReader.read()` khai báo `throws Exception` trong ví dụ này, Java báo lỗi vì `Exception` rộng hơn `IOException`. Với unchecked exceptions (`RuntimeException` và các lớp con), giới hạn của `throws` khác; annotation không thay thế thiết kế cách xử lý lỗi.

## 5. Ghi đè và triển khai phương thức interface

Một công dụng thường xuyên của `@Override` là đánh dấu phương thức triển khai một hợp đồng interface. Trong Java hiện đại, đây là cách dùng chuẩn, bao gồm cả các interface thuộc Collection Framework hoặc các API callback.

~~~java
interface PriceCalculator {
    long totalInCents(int units);
}

final class FixedPriceCalculator implements PriceCalculator {
    private final long unitPriceInCents;

    FixedPriceCalculator(long unitPriceInCents) {
        this.unitPriceInCents = unitPriceInCents;
    }

    @Override
    public long totalInCents(int units) {
        if (units < 0) {
            throw new IllegalArgumentException("units must be non-negative");
        }
        return Math.multiplyExact(unitPriceInCents, units);
    }
}
~~~

Ở đây `totalInCents(int)` triển khai phương thức của `PriceCalculator`. Compiler kiểm tra kiểu trả về, tên và tham số; nếu bạn vô tình viết `totalInCents(long)`, annotation sẽ báo rằng phương thức đó không thực sự triển khai hợp đồng. Vì lớp `FixedPriceCalculator` không phải `abstract`, compiler còn báo lớp chưa triển khai phương thức bắt buộc.

### 5.1. Interface có default method

Các interface hiện đại có thể có `default method`. Lớp triển khai có thể thay đổi hành vi mặc định và đánh dấu `@Override`:

~~~java
interface Greeter {
    default String greet(String user) {
        return "Hello, " + user;
    }
}

final class FormalGreeter implements Greeter {
    @Override
    public String greet(String user) {
        return "Good morning, " + user;
    }
}
~~~

`@Override` cũng giúp phát hiện sai chữ ký ở tình huống này. Tuy nhiên, **static method trong interface không được implement/override bởi instance method** của lớp thực thi; phải gọi static method của interface qua tên interface thích hợp.

### 5.2. Interface kế thừa interface khác

~~~java
interface Encoder {
    String encode(String text);
}

interface SafeEncoder extends Encoder {
    @Override
    String encode(String text);
}
~~~

Dù là khai báo interface, `encode(String)` vẫn có thể ghi đè khai báo từ superinterface. Việc đánh dấu `@Override` làm rõ mục đích bổ sung/redeclare hợp đồng ở lớp interface con.

## 6. Phân biệt override, overload và method hiding

Đây là ba khái niệm khác nhau:

| Hiện tượng | Khi nào xảy ra? | Có dùng `@Override`? | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Override** | Lớp con có instance method với quan hệ chữ ký ghi đè hợp lệ | Có; nên dùng | Lời gọi instance có thể dispatch đến phương thức con ở runtime |
| **Implement** | Lớp hiện thực hóa phương thức instance do interface yêu cầu | Có; nên dùng | Compiler kiểm tra hợp đồng phương thức của interface |
| **Overload** | Các phương thức cùng tên nhưng khác danh sách tham số | Không, trừ khi phương thức đó đồng thời override một phương thức từ kiểu cha | Compiler chọn overload theo kiểu đối số tại điểm gọi |
| **Method hiding** | Lớp con khai báo static method trùng với static method ở lớp cha | Không | Phương thức static không tham gia dynamic dispatch như instance method |

### 6.1. Overload không tương đương override

~~~java
class AuditLogger {
    public void log(Object event) {}
}

class JsonAuditLogger extends AuditLogger {
    public void log(String json) {} // Overload, không override log(Object).
}
~~~

Thêm `@Override` trên `log(String)` sẽ tạo lỗi biên dịch. Nếu mục đích chỉ thêm một cách gọi mới cho `String`, overload là hợp lệ và không cần annotation. Nếu mục đích thay đổi hành vi gọi `log(Object)`, hãy override chính phương thức đó.

Trong Java, autoboxing cũng không giúp một `log(Integer)` tự trở thành override của `log(int)`: danh sách kiểu tham số khác nhau. Tương tự, `log(Object)` không biến thành override của `log(String)` chỉ vì `String` là subtype của `Object`.

### 6.2. Static hiding không phải override

~~~java
class BaseFormatter {
    static String label() {
        return "base";
    }
}

class SpecializedFormatter extends BaseFormatter {
    static String label() {
        return "specialized"; // Đây là hiding, không phải override.
    }
}
~~~

`@Override` trên `SpecializedFormatter.label()` sẽ bị từ chối vì cả hai phương thức đều `static`. Gọi `BaseFormatter.label()` hay `SpecializedFormatter.label()` xác định rõ phương thức tĩnh nào được gọi; cơ chế này khác với dynamic dispatch của instance method.

### 6.3. Private và final

- `private` method của superclass không phải phương thức được lớp con kế thừa để override. Một phương thức cùng tên ở lớp con có thể là khai báo độc lập; đặt `@Override` vào nó sẽ lỗi nếu không có một phương thức hợp lệ khác để ghi đè.
- `final` instance method cấm lớp con override. Đặt `@Override` không thể bỏ giới hạn này.
- Constructor không được kế thừa và không thể override; annotation `@Override` không dùng trên constructor.

Khi gặp lỗi compiler, hãy kiểm tra **loại thành viên** và **tính truy cập/kế thừa**, không chỉ nhìn tên.

## 7. Tình huống thường gặp: viết sai `equals(Object)`

Một lỗi phổ biến là muốn sửa cách so sánh giá trị nhưng vô tình overload `equals` bằng kiểu đối số cụ thể:

~~~java
class ProductId {
    private final String value;

    ProductId(String value) {
        this.value = value;
    }

    // Đây chỉ là overload, không override equals(Object):
    public boolean equals(ProductId other) {
        return other != null && value.equals(other.value);
    }
}
~~~

Phương thức `equals(ProductId)` ở trên không thay thế `Object.equals(Object)`. Nếu gọi qua tham chiếu `Object` hoặc trong collection dựa trên `equals(Object)`, hành vi vẫn có thể là so sánh tham chiếu mặc định. Đặt `@Override` lên khai báo `equals(ProductId)` sẽ khiến compiler báo sai chữ ký, giúp phát hiện lỗi sớm.

Cách viết đúng phải có tham số kiểu `Object` và phối hợp với `hashCode()`:

~~~java
import java.util.Objects;

public final class ProductId {
    private final String value;

    public ProductId(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductId)) {
            return false;
        }
        ProductId that = (ProductId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return "ProductId[" + value + "]";
    }
}
~~~

Ví dụ trên trình bày mỗi đoạn code như một phương án độc lập (không đặt hai lớp cùng tên trong một file). `@Override` xác nhận cả ba phương thức `equals(Object)`, `hashCode()`, `toString()` thực sự ghi đè các phương thức của `Object`. Nhưng **annotation không bảo đảm hợp đồng của `equals` được viết đúng về mặt ngữ nghĩa**, ví dụ tính đối xứng, tính bắc cầu, tính nhất quán hoặc mối liên hệ giữa `equals` và `hashCode`. Những thuộc tính này vẫn cần được thiết kế và kiểm thử.

Với một kiểu dữ liệu đơn thuần trong Java hiện đại, `record` có thể tự sinh `equals`, `hashCode` và `toString` phù hợp với các thành phần record. Đó là một lựa chọn khác của thiết kế kiểu dữ liệu; khi tự khai báo các phương thức ghi đè, `@Override` vẫn hữu ích.

## 8. Generics và việc kiểm tra chữ ký sau chuyên biệt hóa

Generic interface/class giúp diễn đạt cùng một hợp đồng với nhiều kiểu dữ liệu. `@Override` kiểm tra quan hệ phương thức theo quy tắc generic của Java; không cần tự tạo phương thức dùng `Object` để xử lý type erasure.

~~~java
interface Converter<I, O> {
    O convert(I input);
}

final class TrimConverter implements Converter<String, String> {
    @Override
    public String convert(String input) {
        return input.trim();
    }
}
~~~

Khi `Converter<String, String>` được hiện thực, phương thức cần triển khai có kiểu hiệu quả `String convert(String)`. Vì thế annotation trên `convert(String)` là đúng. Trình biên dịch có thể sinh **bridge method** ở bytecode để bảo đảm đa hình khi generic bị xóa kiểu; phần này do compiler xử lý, không phải việc của người viết mã.

Đừng “sửa” một lỗi `@Override` bằng cách ép bỏ kiểu generic hoặc bỏ annotation. Hãy đối chiếu chính xác khai báo ở supertype, cách gán tham số kiểu và chữ ký phương thức. Nếu một method vô tình dùng sai kiểu tham số, có thể dẫn đến lỗi không implement hợp đồng hoặc xung đột tên sau erasure.

### Chữ ký có varargs

Varargs `String... args` được biểu diễn như `String[]` ở tham số phương thức. Vì vậy, chữ ký override phải được xem theo quy tắc varargs/mảng của Java, không suy luận rằng ba dấu chấm tạo một phương thức hoàn toàn khác.

~~~java
class Source {
    public void accept(String[] values) {}
}

class Target extends Source {
    @Override
    public void accept(String... values) {} // Cùng tham số mảng String[].
}
~~~

Điểm quan trọng là kiểu tham số sau quy tắc chữ ký, không chỉ hình thức của cú pháp `...` hoặc `[]`. Compiler có thể cung cấp cảnh báo về cách dùng varargs/mảng, nhưng `@Override` vẫn bảo vệ quan hệ ghi đè nếu chữ ký tương thích.

## 9. Những lỗi compiler thường được phát hiện nhờ `@Override`

| Thay đổi/sai sót | Ví dụ có vấn đề | Hệ quả |
| --- | --- | --- |
| Sai tên phương thức | `toStirng()` thay vì `toString()` | Không override `Object.toString` |
| Sai kiểu tham số | `equals(ProductId)` thay vì `equals(Object)` | Tạo overload thay vì override |
| Sai thứ tự hoặc số tham số | `process(int, String)` thay vì `process(String, int)` | Khác chữ ký với supertype |
| Dùng `static` khi muốn override instance method | `static void run()` thay cho instance `run()` | Không được phép override, báo lỗi |
| Ghi đè phương thức `final` | Cố triển khai lại `final void close()` | Không hợp lệ theo Java |
| Thu hẹp visibility | Override `public` bằng `protected` | Không hợp lệ |
| Kiểu trả về không tương thích | Supertype trả `String`, override trả `Integer` | Không đáp ứng quy tắc kiểu trả về |
| Khai báo checked exception rộng hơn | Cha `throws IOException`, con `throws Exception` | Vi phạm giới hạn throws của override |
| API supertype đổi tên/chữ ký | Code lớp con còn khai báo chữ ký cũ | Biên dịch lại có thể phát hiện không còn override |
| Chọn nhầm kiểu generic trong supertype | `Converter<String, String>` nhưng khai báo `convert(Integer)` | Không triển khai đúng hợp đồng |

Không phải mọi trường hợp trên đều chỉ bị phát hiện **nhờ annotation**: nhiều thay đổi đã là lỗi của Java kể cả khi không đánh dấu `@Override`. Giá trị nổi bật nhất của annotation là phát hiện **lỗi ý định** trong những trường hợp phương thức sai chữ ký vẫn có thể tồn tại như một phương thức mới hợp lệ.

## 10. Giới hạn: `@Override` không kiểm chứng mọi yêu cầu nghiệp vụ

Giả sử interface quy định phép xử lý cần trả về số lượng đơn hàng hợp lệ:

~~~java
interface QuantityPolicy {
    int normalize(int input);
}

final class WrongQuantityPolicy implements QuantityPolicy {
    @Override
    public int normalize(int input) {
        return -1; // Chữ ký đúng, nhưng có thể vi phạm hợp đồng nghiệp vụ.
    }
}
~~~

Annotation xác nhận `normalize(int)` là phương thức triển khai interface. Nó **không thể kết luận** giá trị `-1` có hợp lệ hay không; kiểm chứng cần đến điều kiện đầu vào/đầu ra, test case và quy tắc nghiệp vụ.

Các giới hạn đáng nhớ:

- `@Override` không bảo đảm method được gọi trong mọi trường hợp: overload resolution tại compile-time, kiểu tham chiếu, cách khởi tạo và luồng điều khiển vẫn quan trọng.
- Nó không tự thêm xử lý `null`, không bảo đảm thread-safety, không làm phương thức nhanh hơn và không kiểm tra tính đúng đắn của thuật toán.
- Vì là annotation chỉ phục vụ source/compiler, không nên dựa vào reflection lúc chạy để tìm `@Override`.
- Khi chỉnh sửa thư viện phụ thuộc, lợi ích phát hiện thay đổi chữ ký xuất hiện khi **biên dịch lại source** tương ứng. Annotation không thay thế kiểm tra tương thích nhị phân, chạy thử hệ thống hoặc kiểm thử tích hợp.

Vì vậy, nên coi `@Override` là một **hàng rào kiểm tra ý định tại biên dịch**, bổ sung cho thiết kế và kiểm thử chứ không thay thế chúng.

## 11. Thực hành: phân biệt phương thức hợp lệ và phương thức sai

Cho một API:

~~~java
abstract class TaskProcessor {
    public abstract String process(String task);
    protected void afterProcess() {}
    public final String type() {
        return "task";
    }
    public static String category() {
        return "general";
    }
}
~~~

Một lập trình viên viết:

~~~java
class EmailTaskProcessor extends TaskProcessor {
    @Override
    public String process(String task) {
        return "email:" + task;
    }

    @Override
    public void afterProcess() {
        System.out.println("done");
    }

    // Đừng bật cùng lúc các đoạn sai bên dưới:
    // @Override public String process(Object task) { return "x"; }
    // @Override public String type() { return "email"; }
    // @Override public static String category() { return "email"; }
}
~~~

**Câu hỏi:** Với từng phương thức, hãy quyết định annotation có hợp lệ không, nguyên nhân và cách sửa theo đúng ý định.

| Phương thức | Kết quả | Giải thích |
| --- | --- | --- |
| `process(String)` | Hợp lệ | Triển khai phương thức abstract với đúng chữ ký |
| `afterProcess()` | Hợp lệ | Override instance method; mở quyền truy cập từ `protected` sang `public` |
| `process(Object)` | Không hợp lệ với `@Override` | Là overload, khác tham số; nếu muốn thêm overload thì bỏ annotation |
| `type()` | Không hợp lệ | Phương thức lớp cha là `final` |
| `static category()` | Không hợp lệ với `@Override` | Method static không override, chỉ có thể hiding |

**Mở rộng:** Giả sử đổi `TaskProcessor.process(String)` thành `process(Object)` và lớp con chưa cập nhật. Vì phương thức cũ là abstract, lớp con sẽ không đáp ứng hợp đồng; `@Override` trên `process(String)` còn chỉ ra ngay rằng phương thức này không thực sự ghi đè khai báo mới. Hãy sửa theo chữ ký mới và kiểm tra lại ngữ nghĩa xử lý mọi kiểu `Object`, thay vì chỉ xóa annotation để ép code biên dịch.

## 12. Checklist đưa vào dự án Java

Khi review một class có `extends` hoặc `implements`:

1. **Đánh dấu tất cả ghi đè có chủ đích:** Dùng `@Override` với các phương thức thực sự override/implement.
2. **Đối chiếu hợp đồng supertype:** Kiểm tra tên, kiểu/số lượng tham số, kiểu trả về, quyền truy cập, generic và checked exceptions.
3. **Tách override khỏi overload:** Nếu muốn thêm overload, không đặt `@Override`; nếu muốn thay hành vi inherited method, cần chính xác chữ ký.
4. **Xem xét static/private/final:** Không dùng annotation với các phương thức không có cơ chế override.
5. **Chú ý các method thuộc `Object`:** Viết đúng `equals(Object)`, `hashCode()`, `toString()`; đặc biệt kiểm thử hợp đồng `equals` và `hashCode`.
6. **Biên dịch lại khi thay API:** Khi supertype thay đổi, lỗi `@Override` có thể giúp phát hiện một lớp con không còn đúng ý định.
7. **Kiểm thử hành vi:** Xác nhận kết quả nghiệp vụ và lời gọi đa hình thực tế; compiler chỉ kiểm tra cấu trúc chữ ký và quy tắc ngôn ngữ.

`@Override` là một công cụ nhỏ nhưng hiệu quả để giữ mã Java dễ hiểu và dễ bảo trì: nó công khai ý định ghi đè, phát hiện những sai lệch chữ ký ngay khi biên dịch, đồng thời khuyến khích lập trình viên đối chiếu hợp đồng giữa các kiểu. Đây vẫn là thực hành phù hợp trong Java hiện đại, đặc biệt khi phát triển cùng interface, generic, collections và các API mở rộng qua nhiều phiên bản.
