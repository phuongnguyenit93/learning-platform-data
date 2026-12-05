# Phân biệt ghi đè với nạp chồng

## 1. Bối cảnh: cùng tên phương thức nhưng khác ý nghĩa

**Ghi đè** (*method overriding*) và **nạp chồng** (*method overloading*) đều cho phép nhiều phương thức có cùng tên, nhưng hoạt động theo những quy tắc khác nhau:

- **Ghi đè:** lớp con cung cấp cách triển khai mới cho phương thức instance có thể ghi đè của lớp cha. Chữ ký phải phù hợp với phương thức được kế thừa; Java chọn cách triển khai theo **kiểu thực của đối tượng** khi chạy.
- **Nạp chồng:** nhiều phương thức cùng tên có **danh sách tham số khác nhau**. Java chọn lời gọi phù hợp dựa trên kiểu biểu thức và các phương thức khả dụng tại **thời điểm biên dịch**.
- **Kiểu trả về đồng biến** (*covariant return type*): từ Java 5, phương thức ghi đè được phép trả về **kiểu tham chiếu cụ thể hơn** so với phương thức của lớp cha. Quy tắc này liên quan đến **ghi đè**, không biến sự khác nhau ở kiểu trả về thành một cách nạp chồng.

Bài thuộc chương **Kiểu trả về đồng biến** của module **JAVA_VERSION_JAVA5**. Đây là nền tảng vẫn thiết thực trong Java hiện đại khi xây dựng API hướng đối tượng, các lớp factory, repository, hierarchy của kết quả xử lý và chương trình sử dụng generics. Mục tiêu là đọc đúng chữ ký, dự đoán phương thức nào được gọi và thiết kế kiểu trả về thuận tiện mà vẫn tuân thủ hợp đồng của lớp cha.

## 2. Chữ ký phương thức: yếu tố đầu tiên phải kiểm tra

Trong cách phân biệt thông dụng, **chữ ký phương thức** xác định bởi tên phương thức và các kiểu tham số theo quy tắc của ngôn ngữ (có xét đến tham số kiểu khi liên quan). **Kiểu trả về không phải thành phần giúp phân biệt hai overload.**

Xét các khai báo:

~~~java
void send(String message) { /* ... */ }
void send(String message, int retryCount) { /* ... */ }
void send(int code) { /* ... */ }
~~~

Đây là ba phương thức **nạp chồng** vì danh sách tham số khác nhau:

| Phương thức | Danh sách kiểu tham số | Phân biệt được? |
|---|---|---|
| `send(String)` | `String` | Có |
| `send(String, int)` | `String, int` | Có |
| `send(int)` | `int` | Có |

Ngược lại, không thể phân biệt hai phương thức chỉ bằng kiểu trả về:

~~~java
// SAI: không thể cùng khai báo trong một lớp.
//
// class Reader {
//     String read() { return "data"; }
//     Object read() { return new Object(); }
// }
~~~

Hai phương thức trên đều có tên `read` và danh sách tham số rỗng. Chúng gây lỗi biên dịch dù một phương thức trả `String` và phương thức còn lại trả `Object`.

**Quy tắc thực hành:** khi thấy hai phương thức cùng tên, hãy nhìn **tham số trước**. Nếu tham số khác nhau, có khả năng là nạp chồng. Nếu chữ ký phù hợp trên hai lớp thuộc quan hệ kế thừa, hãy kiểm tra tiếp quy tắc ghi đè.

## 3. Ghi đè: cùng hợp đồng gọi, thay đổi cách triển khai

Ghi đè xảy ra khi lớp con định nghĩa một phương thức instance tương ứng với phương thức có thể được ghi đè của lớp cha:

~~~java
class Message {
    String text() {
        return "Thông điệp thông thường";
    }
}

class AlertMessage extends Message {
    @Override
    String text() {
        return "Thông điệp cảnh báo";
    }
}
~~~

Một biến kiểu lớp cha có thể trỏ đến đối tượng lớp con:

~~~java
Message message = new AlertMessage();

System.out.println(message.text());
// Thông điệp cảnh báo
~~~

Tại thời điểm biên dịch, lời gọi `text()` được kiểm tra theo kiểu khai báo `Message`. Nhưng tại thời điểm chạy, đối tượng thực là `AlertMessage`, nên Java gọi triển khai `AlertMessage.text()`.

Các điểm cần nhớ:

1. **Tên và tham số phù hợp:** ở cả lớp cha và lớp con, phương thức đều là `text()` không tham số.
2. **Có quan hệ kế thừa:** `AlertMessage extends Message`.
3. **Là phương thức instance có thể ghi đè:** phương thức lớp cha không phải `final`, `private` hoặc `static`.
4. **Kiểu trả về hợp lệ:** trong ví dụ, cả hai cùng trả `String`.
5. **Phân phối động:** đối tượng thực quyết định triển khai nào được chạy sau khi trình biên dịch xác định phương thức được gọi.

Annotation `@Override` giúp trình biên dịch phát hiện lỗi khi dự định ghi đè nhưng viết sai chữ ký. Vì vậy nên sử dụng `@Override` ở các phương thức ghi đè trong mã Java hiện đại.

## 4. Kiểu trả về đồng biến khi ghi đè

Trước hết, xem một factory tạo tài liệu:

~~~java
class Document {
    String format() {
        return "generic";
    }
}

class PdfDocument extends Document {
    @Override
    String format() {
        return "pdf";
    }
}

class DocumentFactory {
    public Document create() {
        return new Document();
    }
}
~~~

Lớp factory chuyên tạo PDF có thể **ghi đè** `create()` bằng kiểu trả về cụ thể hơn:

~~~java
class PdfFactory extends DocumentFactory {
    @Override
    public PdfDocument create() {
        return new PdfDocument();
    }
}
~~~

`PdfDocument` là lớp con của `Document`, nên kiểu trả về `PdfDocument` có thể thay thế `Document` theo quy tắc **covariant return type**.

Sử dụng qua hai kiểu tham chiếu:

~~~java
DocumentFactory genericFactory = new PdfFactory();
Document first = genericFactory.create();

PdfFactory pdfFactory = new PdfFactory();
PdfDocument second = pdfFactory.create();

System.out.println(first.format());  // pdf
System.out.println(second.format()); // pdf
~~~

Ở câu lệnh đầu, **kiểu biểu thức** `genericFactory.create()` được xác định từ `DocumentFactory` là `Document`, dù triển khai chạy thực tế tạo `PdfDocument`. Ở câu lệnh thứ hai, kiểu tĩnh của biến là `PdfFactory` nên trình biên dịch biết phương thức `create()` trả về `PdfDocument` và cho phép gán trực tiếp.

Điều này mang lại hai lợi ích:

- **Tương thích với API lớp cha:** mã cần `Document` vẫn dùng được `PdfFactory`.
- **Thuận tiện cho mã chuyên biệt:** mã dùng trực tiếp `PdfFactory` nhận `PdfDocument` mà không cần ép kiểu thủ công.

### Điều kiện để kiểu trả về đồng biến hợp lệ

Ở ví dụ thông thường với kiểu tham chiếu, kiểu trả về của phương thức ghi đè phải là **kiểu con hoặc cùng kiểu** so với kiểu trả về của phương thức lớp cha, sau khi áp dụng các quy tắc kiểu của Java.

| Lớp cha trả về | Lớp con trả về | Kết quả |
|---|---|---|
| `Document` | `Document` | Hợp lệ, cùng kiểu |
| `Document` | `PdfDocument` | Hợp lệ, kiểu trả về đồng biến |
| `Number` | `Integer` | Hợp lệ |
| `CharSequence` | `String` | Hợp lệ |
| `String` | `Object` | Không hợp lệ: mở rộng kiểu |
| `int` | `long` | Không hợp lệ: không áp dụng đồng biến cho primitive |
| `int` | `Integer` | Không hợp lệ: boxing không làm kiểu trả về trở thành đồng biến |
| `void` | `void` | Hợp lệ; phải giữ `void` |

**Lưu ý:** trong trường hợp generics, Java còn có quy tắc *return-type-substitutability* chi tiết hơn. Khi mới học, hãy nắm chắc các ví dụ lớp con/interface con trước, sau đó kiểm tra thêm các quy tắc generics và kiểu xóa (*erasure*) khi cần.

## 5. Nạp chồng: cùng tên, khác danh sách tham số

Nạp chồng cho phép một lớp cung cấp nhiều cách gọi một hành động:

~~~java
class Formatter {
    String format(int value) {
        return "Số nguyên: " + value;
    }

    String format(double value) {
        return "Số thực: " + value;
    }

    String format(String value) {
        return "Chuỗi: " + value;
    }
}
~~~

Sử dụng:

~~~java
Formatter formatter = new Formatter();

System.out.println(formatter.format(10));      // Số nguyên: 10
System.out.println(formatter.format(2.5));     // Số thực: 2.5
System.out.println(formatter.format("hello")); // Chuỗi: hello
~~~

Ba lời gọi đều có tên `format`, nhưng Java chọn overload phù hợp dựa trên **kiểu đối số tại thời điểm biên dịch**.

Nạp chồng có thể xuất hiện trong cùng một lớp hoặc giữa lớp cha và lớp con:

~~~java
class BasePrinter {
    void print(Object value) {
        System.out.println("Object");
    }
}

class TextPrinter extends BasePrinter {
    void print(String value) {
        System.out.println("String");
    }
}
~~~

`TextPrinter.print(String)` **không ghi đè** `BasePrinter.print(Object)`, vì tham số khác nhau. Lớp `TextPrinter` có hai overload khả dụng: một phương thức `print(Object)` kế thừa và một phương thức `print(String)` tự khai báo.

~~~java
TextPrinter printer = new TextPrinter();

printer.print("hello");            // String
printer.print(new Object());       // Object
~~~

Không cần quan hệ kiểu con giữa **kiểu trả về** của các overload; chỉ cần mỗi khai báo phương thức hợp lệ, danh sách tham số phải phân biệt được và Java có thể chọn overload ở vị trí gọi.

## 6. Bảng so sánh: ghi đè và nạp chồng

| Tiêu chí | Ghi đè (*overriding*) | Nạp chồng (*overloading*) |
|---|---|---|
| Mục đích | Thay đổi triển khai của hợp đồng kế thừa | Cung cấp nhiều cách gọi cùng tên |
| Quan hệ lớp | Phụ thuộc quan hệ kế thừa hoặc triển khai hợp đồng được kế thừa | Có thể trong cùng lớp hoặc giữa các lớp |
| Tên phương thức | Phù hợp với phương thức được ghi đè | Giống nhau |
| Danh sách tham số | Chữ ký phải phù hợp để ghi đè | Phải khác nhau |
| Kiểu trả về | Phải tương thích; có thể đồng biến với kiểu tham chiếu | Không quyết định overload |
| Cách chọn | Triển khai instance được chọn theo đối tượng thực lúc chạy | Chữ ký lời gọi được chọn lúc biên dịch |
| `@Override` | Nên dùng; giúp kiểm tra ý định | Không dùng chỉ vì trùng tên |
| Ví dụ | `PdfFactory.create(): PdfDocument` ghi đè `create(): Document` | `format(int)` và `format(String)` |

Một cách tự kiểm tra nhanh:

- Nếu sửa **chỉ kiểu trả về** trong cùng lớp, bạn **không** tạo được một overload mới.
- Nếu giữ **cùng chữ ký** của phương thức lớp cha và trả về kiểu tham chiếu cụ thể hơn, đó có thể là ghi đè hợp lệ.
- Nếu đổi **tham số** khi viết phương thức lớp con, có thể bạn đã tạo một overload thay vì ghi đè mong muốn.

## 7. Khi ghi đè và nạp chồng cùng xuất hiện: chọn phương thức theo hai bước

Đây là tình huống dễ gây nhầm nhất. Xét chương trình độc lập sau, dùng các quy tắc từ Java 5:

~~~java
public class MethodDispatchDemo {

    static class Animal {
    }

    static class Dog extends Animal {
    }

    static class Result {
        final String description;

        Result(String description) {
            this.description = description;
        }
    }

    static class DetailedResult extends Result {
        DetailedResult(String description) {
            super(description);
        }
    }

    static class Processor {
        Result process(Animal animal) {
            return new Result("Processor: Animal");
        }

        Result process(Dog dog) {
            return new Result("Processor: Dog");
        }
    }

    static class SpecialProcessor extends Processor {
        @Override
        DetailedResult process(Animal animal) {
            return new DetailedResult("SpecialProcessor: Animal");
        }

        // Không ghi đè process(Dog), nên kế thừa triển khai lớp cha.
    }

    public static void main(String[] args) {
        Processor processor = new SpecialProcessor();
        Animal animal = new Dog();

        Result first = processor.process(animal);
        Result second = processor.process((Dog) animal);

        System.out.println(first.description);
        System.out.println(second.description);

        DetailedResult third =
            new SpecialProcessor().process(animal);

        System.out.println(third.description);
    }
}
~~~

Kết quả:

~~~text
SpecialProcessor: Animal
Processor: Dog
SpecialProcessor: Animal
~~~

Phân tích từng lời gọi:

**Lời gọi 1 — `processor.process(animal)`**

- Biến `processor` có kiểu khai báo `Processor`, còn `animal` có kiểu khai báo `Animal`.
- **Bước biên dịch:** overload `process(Animal)` được chọn theo kiểu đối số `Animal`.
- **Bước runtime:** đối tượng nhận lời gọi thực là `SpecialProcessor`, nên chạy phiên bản đã ghi đè `process(Animal)`.
- Kết quả là `"SpecialProcessor: Animal"` dù `animal` thực chất chứa một `Dog`.

**Lời gọi 2 — `processor.process((Dog) animal)`**

- Phép ép kiểu làm biểu thức đối số có kiểu `Dog` ở vị trí gọi.
- **Bước biên dịch:** overload `process(Dog)` được chọn.
- **Bước runtime:** `SpecialProcessor` không ghi đè overload này, nên dùng triển khai kế thừa từ `Processor`.
- Kết quả là `"Processor: Dog"`.

**Lời gọi 3 — `new SpecialProcessor().process(animal)`**

- Biểu thức nhận lời gọi có kiểu `SpecialProcessor`, nên trình biên dịch biết `process(Animal)` ghi đè có kiểu trả về `DetailedResult`.
- Có thể gán trực tiếp kết quả cho `DetailedResult`.
- Lời gọi vẫn chạy `SpecialProcessor.process(Animal)`.

Có thể diễn tả đường đi bằng sơ đồ:

~~~mermaid
flowchart TD
    A["processor.process(animal)"] --> B["Biên dịch: chọn overload theo kiểu tĩnh Animal"]
    B --> C["Chọn chữ ký process(Animal)"]
    C --> D["Lúc chạy: đối tượng là SpecialProcessor"]
    D --> E["Gọi SpecialProcessor.process(Animal)"]
    E --> F["Nhận DetailedResult dưới kiểu tĩnh Result"]
~~~

**Kết luận kỹ thuật:** nạp chồng chọn **chữ ký phương thức** khi biên dịch; ghi đè chọn **triển khai phương thức instance** lúc chạy. Chỉ sau khi xác định đúng hai bước này mới suy luận chính xác kết quả.

## 8. Các trường hợp tưởng ghi đè nhưng thực chất là nạp chồng

### 8.1. Đổi kiểu tham số của phương thức lớp cha

~~~java
class Parser {
    Object parse(Object input) {
        return input;
    }
}

class StringParser extends Parser {
    String parse(String input) {
        return input.trim();
    }
}
~~~

`StringParser.parse(String)` có kiểu trả về hẹp hơn `Parser.parse(Object)`, nhưng đây **không phải ghi đè** vì tham số đã đổi từ `Object` sang `String`.

Nếu thêm `@Override`:

~~~java
// Sai: không ghi đè phương thức parse(Object).
// @Override
// String parse(String input) { return input.trim(); }
~~~

Trình biên dịch báo lỗi; chính lỗi này giúp phát hiện định nghĩa sai ý định.

Để thật sự ghi đè và có kiểu trả về đồng biến, giữ tham số `Object`:

~~~java
class CorrectStringParser extends Parser {
    @Override
    String parse(Object input) {
        return String.valueOf(input).trim();
    }
}
~~~

`String` là kiểu con của `Object` nên có thể dùng làm kiểu trả về ghi đè. Khi muốn hỗ trợ thêm lời gọi chuyên biệt `parse(String)`, có thể khai báo overload đó **ngoài** phương thức ghi đè và chủ động xác định hành vi.

### 8.2. Chỉ thay kiểu trả về

~~~java
class Parent {
    Number value() {
        return Integer.valueOf(10);
    }
}

class Child extends Parent {
    @Override
    Integer value() {
        return Integer.valueOf(20);
    }
}
~~~

Đây là **ghi đè hợp lệ** với kiểu trả về đồng biến, vì `Integer extends Number`. Nó không phải nạp chồng dù kiểu trả về khác nhau.

Đổi thành `String value()` sẽ không hợp lệ vì `String` không phải kiểu con của `Number`:

~~~java
// Không biên dịch:
// class InvalidChild extends Parent {
//     @Override String value() { return "20"; }
// }
~~~

### 8.3. Khác kiểu primitive ở vị trí trả về

~~~java
class Metric {
    int count() {
        return 1;
    }
}

// Không hợp lệ: long không thể thay thế int khi ghi đè.
// class WrongMetric extends Metric {
//     @Override
//     long count() { return 1L; }
// }
~~~

Các phép mở rộng primitive như `int -> long` có thể hợp lệ khi **gán giá trị** trong các ngữ cảnh nhất định, nhưng không cho phép đổi kiểu trả về như vậy khi ghi đè. Kiểu trả về primitive phải giữ đúng kiểu của phương thức bị ghi đè.

## 9. Các giới hạn khác của ghi đè dễ bị bỏ sót

Ngay cả khi chữ ký và kiểu trả về đúng, phương thức lớp con còn phải tuân thủ các quy tắc khác.

### Mức truy cập không được thu hẹp

~~~java
class Service {
    protected Number load() {
        return Integer.valueOf(1);
    }
}

class PublicService extends Service {
    @Override
    public Integer load() {
        return Integer.valueOf(2);
    }
}
~~~

Lớp con **mở rộng** quyền truy cập từ `protected` thành `public` và thu hẹp kiểu trả về từ `Number` thành `Integer`, nên đây là ghi đè hợp lệ.

Nếu thay `public` bằng `private` thì không hợp lệ vì sẽ thu hẹp phạm vi truy cập đối với phương thức được ghi đè.

### Không được mở rộng checked exception

~~~java
import java.io.FileNotFoundException;
import java.io.IOException;

class FileService {
    public Number read() throws IOException {
        return Integer.valueOf(1);
    }
}

class SpecializedFileService extends FileService {
    @Override
    public Integer read() throws FileNotFoundException {
        return Integer.valueOf(2);
    }
}
~~~

Phương thức lớp con được phép khai báo checked exception **hẹp hơn**, ở đây là `FileNotFoundException` thuộc `IOException`. Không được thêm checked exception rộng hơn hoặc không tương thích với hợp đồng của phương thức bị ghi đè. Quy tắc này không liên quan đến nạp chồng.

### `final`, `private` và `static` không hoạt động như ghi đè instance

| Loại phương thức lớp cha | Điều xảy ra ở lớp con |
|---|---|
| Instance method có thể ghi đè | Có thể override nếu thỏa các quy tắc |
| `final` instance method | Không thể override |
| `private` method | Không được kế thừa như phương thức có thể override; cùng tên ở lớp con không phải override phương thức đó |
| `static` method | Có thể **che khuất** (*method hiding*) bằng static method phù hợp, không phải ghi đè động |
| Constructor | Không được kế thừa như phương thức nên không thể override |

Ví dụ che khuất phương thức static:

~~~java
class BaseVersion {
    static String name() {
        return "base";
    }
}

class NewVersion extends BaseVersion {
    static String name() {
        return "new";
    }
}

BaseVersion version = new NewVersion();

System.out.println(version.name());      // base
System.out.println(NewVersion.name());   // new
~~~

Để mã rõ mục đích, nên gọi static method qua tên lớp như `BaseVersion.name()` hoặc `NewVersion.name()`. Lời gọi qua biến `version` vẫn có thể biên dịch, nhưng dễ bị nhầm với phân phối động của phương thức instance.

## 10. `@Override` là một phép kiểm tra ý định

Khi khai báo:

~~~java
class Storage {
    Object load(String id) {
        return id;
    }
}
~~~

Lớp con có thể vô tình gõ sai tham số:

~~~java
class TypedStorage extends Storage {
    // Chỉ là overload, không override.
    String load(Object id) {
        return String.valueOf(id);
    }
}
~~~

Nếu muốn ghi đè, thêm `@Override` để trình biên dịch kiểm tra:

~~~java
class CorrectTypedStorage extends Storage {
    @Override
    String load(String id) {
        return id.trim();
    }
}
~~~

Đây là một thực hành tốt còn được dùng trong Java hiện đại: khi định nghĩa phương thức nhằm thay thế một hành vi được kế thừa, đặt `@Override` để lỗi chữ ký xuất hiện sớm trong quá trình biên dịch.

Lưu ý phiên bản: cú pháp annotation `@Override` có từ Java 5. Các bản Java hiện đại cũng cho phép dùng `@Override` khi triển khai phương thức của interface; nếu biên dịch nguồn với mức tương thích Java 5, quy tắc áp dụng `@Override` cho phương thức triển khai interface có khác biệt lịch sử. Các ví dụ trong bài chỉ dùng `@Override` trên phương thức thật sự ghi đè từ lớp cha.

## 11. Liên hệ với generics và bridge method

Covariant return type tương tác với generics và *type erasure* (xóa kiểu) khi biên dịch.

~~~java
class Repository<T> {
    public T find() {
        return null;
    }
}

class NameRepository extends Repository<String> {
    @Override
    public String find() {
        return "Lan";
    }
}
~~~

Sau khi thay `T` bằng `String` ở ngữ cảnh kế thừa, `NameRepository.find(): String` ghi đè `Repository<String>.find()` một cách hợp lệ. Có thể gọi:

~~~java
Repository<String> repository = new NameRepository();
String name = repository.find();

System.out.println(name); // Lan
~~~

Để giữ tính đa hình sau *erasure* khi triển khai bytecode, trình biên dịch Java có thể sinh **bridge method** (phương thức cầu nối) tương ứng với chữ ký đã bị xóa kiểu. Đây là cơ chế vẫn còn quan trọng trong Java hiện đại, nhất là khi đọc bytecode hoặc kết quả reflection. Code ứng dụng bình thường không cần tự viết bridge method.

### Generics cũng có thể khiến overload không hợp lệ

~~~java
// Không hợp lệ: hai phương thức có cùng erasure.
//
// void consume(java.util.List<String> values) { }
// void consume(java.util.List<Integer> values) { }
~~~

Dù `List<String>` và `List<Integer>` là hai kiểu generic khác nhau ở mã nguồn, sau xóa kiểu cả hai cùng dựa trên `List`; không thể dùng chúng làm hai overload chỉ khác tham số kiểu generic như ví dụ này.

Điều này cho thấy khi học ghi đè và nạp chồng trong dự án dùng generics, cần quan sát thêm **erasure**, bên cạnh tên và danh sách tham số ở cấp mã nguồn.

## 12. Nạp chồng có thể mơ hồ ở nơi gọi

Việc khai báo các overload hợp lệ không bảo đảm **mọi** lời gọi đều có đúng một phương thức phù hợp.

~~~java
class Reporter {
    void report(String message) {
        System.out.println("String");
    }

    void report(Integer code) {
        System.out.println("Integer");
    }
}
~~~

Hai overload trên hợp lệ. Nhưng:

~~~java
Reporter reporter = new Reporter();

// reporter.report(null); // Lỗi biên dịch: lời gọi mơ hồ.
~~~

Giá trị `null` tương thích cả `String` và `Integer`, trong khi hai kiểu không có quan hệ kiểu con với nhau; trình biên dịch không thể chọn overload cụ thể hơn.

Nếu ý định đã rõ, có thể ép kiểu tại vị trí gọi:

~~~java
reporter.report((String) null);  // String
reporter.report((Integer) null); // Integer
~~~

Khi thiết kế API, hãy hạn chế nhiều overload có các kiểu tham chiếu không liên quan nếu người dùng thường cần truyền `null`. Đây là vấn đề **giải quyết overload lúc biên dịch**, không phải vấn đề ghi đè hay covariant return.

### Varargs cũng không tạo chữ ký khác với mảng tương ứng

~~~java
// Không thể khai báo đồng thời:
//
// void log(String[] values) { }
// void log(String... values) { }
~~~

`String...` tương ứng với tham số mảng `String[]`. Đổi cú pháp từ mảng sang varargs không tạo một overload khác. Đây là một ví dụ quan trọng vì varargs cũng là đặc trưng đưa vào từ Java 5 và vẫn được dùng rộng rãi.

## 13. Ví dụ thiết kế API: cùng tên tìm kiếm, nhưng ý định khác nhau

Giả sử hệ thống truy xuất dữ liệu theo mã đơn hàng hoặc theo mã khách hàng.

Nếu phương thức thực hiện **cùng một hành động với các kiểu đầu vào khác nhau**, nạp chồng có thể hợp lý:

~~~java
class OrderService {
    String findById(long orderId) {
        return "Order #" + orderId;
    }

    String findById(String externalId) {
        return "External order " + externalId;
    }
}
~~~

Hai overload phân biệt bằng `long` và `String`. Không có quan hệ ghi đè; kiểu trả về đều là `String` chỉ là lựa chọn của API, không tạo ra sự khác biệt về chữ ký.

Ngược lại, nếu lớp chuyên biệt cần trả về **loại kết quả cụ thể hơn** từ một hợp đồng chung, hãy dùng covariant return khi ghi đè:

~~~java
class SearchResult {
    String summary() {
        return "Kết quả chung";
    }
}

class OrderResult extends SearchResult {
    @Override
    String summary() {
        return "Kết quả đơn hàng";
    }
}

class SearchEngine {
    SearchResult search(String keyword) {
        return new SearchResult();
    }
}

class OrderSearchEngine extends SearchEngine {
    @Override
    OrderResult search(String keyword) {
        return new OrderResult();
    }
}
~~~

`OrderSearchEngine.search(String)` có **cùng tham số** như `SearchEngine.search(String)` nên đây là ghi đè. Kiểu trả về `OrderResult` cụ thể hơn `SearchResult`, giúp mã chuyên biệt có kết quả mạnh kiểu hơn mà vẫn thực hiện hợp đồng tìm kiếm chung.

Trong hệ thống thực tế, nên đặt tên phương thức theo ý nghĩa. Nếu hai overload đại diện cho hai hành động hoàn toàn khác nhau nhưng chỉ “tiện” vì cùng tên, chúng dễ làm API khó hiểu. Không nên dùng nạp chồng để che sự khác nhau về nghiệp vụ.

## 14. Các sai lầm điển hình và cách sửa

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ đổi kiểu trả về và nghĩ là overload | Kiểu trả về không phân biệt hai phương thức cùng chữ ký | Đổi tham số nếu thật sự muốn overload |
| Đổi tham số trong lớp con và nghĩ là override | Khác chữ ký nên trở thành overload | Giữ chữ ký, thêm `@Override` |
| Trả `Object` khi phương thức lớp cha trả `String` | Đây là kiểu rộng hơn, không đồng biến | Giữ `String` hoặc kiểu con phù hợp |
| Đổi `int` thành `long` khi ghi đè | Primitive không áp dụng quy tắc trả về đồng biến | Giữ đúng kiểu `int` |
| Dự đoán overload theo kiểu thực của đối số | Chọn overload dựa trên kiểu tĩnh ở nơi gọi | Kiểm tra kiểu khai báo và phép ép kiểu |
| Dùng `==` kiểu đối tượng để suy đoán dispatch | Danh tính tham chiếu không quyết định quá trình chọn overload | Phân biệt bước biên dịch và runtime |
| Coi `static` method là override | Static method che khuất, không được dispatch động | Gọi qua tên lớp; dùng instance method khi cần đa hình |
| Bỏ `@Override` ở phương thức định ghi đè | Sai tham số có thể âm thầm tạo overload | Dùng `@Override` để phát hiện sớm |
| Tạo overload `List<String>` và `List<Integer>` | Hai danh sách tham số bị trùng sau erasure | Đổi tên API hoặc phân biệt tham số thực sự |
| Dùng quá nhiều overload nhận các kiểu không liên quan | Dễ gây lời gọi mơ hồ, nhất là với `null` | Thiết kế overload hoặc tên phương thức rõ hơn |

Một quy trình tự kiểm tra khi đọc mã kế thừa:

1. **Xác định chữ ký:** tên và các kiểu tham số tại nơi khai báo.
2. **Xác định quan hệ kế thừa:** lớp nào định nghĩa phương thức, lớp nào kế thừa?
3. **Kiểm tra kiểu trả về:** cùng kiểu, subtype hợp lệ hay không tương thích?
4. **Xác định overload ở nơi gọi:** kiểu tĩnh của đối tượng nhận lời gọi và từng đối số.
5. **Xác định ghi đè ở runtime:** đối tượng thực có triển khai lại chữ ký đã được chọn không?

Đi tuần tự các bước này thường giải quyết được những ví dụ “cùng tên nhưng chạy khác kết quả”.

## 15. Bài tập thực hành

### Bài 1 — Phân loại phương thức

Cho:

~~~java
class Base {
    Number get() {
        return Integer.valueOf(1);
    }

    void save(Object value) {
    }
}

class Derived extends Base {
    @Override
    Integer get() {
        return Integer.valueOf(2);
    }

    void save(String value) {
    }
}
~~~

Hãy phân loại `Derived.get()` và `Derived.save(String)`.

**Đáp án:** `get()` là **ghi đè** với kiểu trả về đồng biến `Integer` thay cho `Number`; `save(String)` là **nạp chồng**, vì `Base.save(Object)` có danh sách tham số khác.

### Bài 2 — Dự đoán kết quả theo kiểu tĩnh

Cho:

~~~java
class Parent {
    String run(Object value) {
        return "Parent Object";
    }

    String run(String value) {
        return "Parent String";
    }
}

class Child extends Parent {
    @Override
    String run(Object value) {
        return "Child Object";
    }
}
~~~

Với:

~~~java
Parent worker = new Child();
Object text = "Java";

System.out.println(worker.run(text));
System.out.println(worker.run((String) text));
~~~

**Đáp án:** lần lượt là `Child Object` và `Parent String`.

- Ở lời gọi đầu, `text` có kiểu tĩnh `Object` nên overload `run(Object)` được chọn; runtime chạy phiên bản override của `Child`.
- Ở lời gọi sau, phép ép kiểu làm đối số có kiểu tĩnh `String` nên overload `run(String)` được chọn; `Child` không override phương thức ấy.

### Bài 3 — Sửa lỗi kiểu trả về

Cho:

~~~java
class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

// Không hợp lệ:
// class BadFactory extends AnimalFactory {
//     @Override
//     Object create() {
//         return new Object();
//     }
// }
~~~

Hãy sửa phương thức lớp con nếu mục tiêu là tạo `Dog extends Animal`.

**Gợi ý lời giải:**

~~~java
class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
~~~

Kiểu `Dog` cụ thể hơn `Animal` và cùng chữ ký `create()`.

### Bài 4 — Có thể overload bằng kiểu trả về không?

~~~java
class Calculator {
    int convert(String value) {
        return Integer.parseInt(value);
    }

    // String convert(String value) {
    //     return value;
    // }
}
~~~

Hai phương thức trên có cùng tồn tại trong `Calculator` được không?

**Đáp án:** Không. Dù một phương thức trả `int` và phương thức kia trả `String`, cả hai có chữ ký `convert(String)` nên không thể dùng làm hai overload. Hãy đổi tên theo mục đích hoặc thay danh sách tham số nếu có sự khác biệt thật về cách gọi.

### Bài 5 — Dùng @Override để phát hiện lỗi

~~~java
class ParentFormatter {
    String format(Object value) {
        return String.valueOf(value);
    }
}

class ChildFormatter extends ParentFormatter {
    @Override
    String format(String value) {
        return value.trim();
    }
}
~~~

Có biên dịch được không? Nếu muốn override `format(Object)` thì sửa thế nào?

**Đáp án:** Không biên dịch vì `format(String)` có tham số khác `format(Object)`. Một cách sửa:

~~~java
class CorrectChildFormatter extends ParentFormatter {
    @Override
    String format(Object value) {
        return String.valueOf(value).trim();
    }
}
~~~

Ở đây chữ ký phù hợp, đồng thời kiểu trả về vẫn là `String` như phương thức cha.

### Bài 6 — Thiết kế API kết hợp overload và covariant return

Định nghĩa `Result`, `DetailedResult extends Result`, `BaseService` có `Result execute(String id)` và `Result execute(int id)`. Tạo `DetailedService extends BaseService` ghi đè **chỉ** `execute(String)` để trả `DetailedResult`.

**Gợi ý lời giải:**

~~~java
class Result {
}

class DetailedResult extends Result {
}

class BaseService {
    Result execute(String id) {
        return new Result();
    }

    Result execute(int id) {
        return new Result();
    }
}

class DetailedService extends BaseService {
    @Override
    DetailedResult execute(String id) {
        return new DetailedResult();
    }
}
~~~

`execute(String)` trong lớp con là override với kiểu trả về đồng biến; `execute(int)` vẫn được kế thừa. Hai phương thức `execute(String)` và `execute(int)` tạo nên một nhóm overload. Khi gọi qua biến `BaseService`, trình biên dịch vẫn xem kiểu trả về của mỗi overload là `Result`.

## 16. Ghi nhớ khi áp dụng trong Java hiện đại

**Ghi đè thay đổi cách triển khai của cùng một chữ ký, còn nạp chồng bổ sung chữ ký khác bằng cách đổi danh sách tham số.** Đối với phương thức instance, Java chọn overload tại thời điểm biên dịch và sau đó dispatch tới triển khai ghi đè theo đối tượng thực tại thời điểm chạy. Sự khác nhau về **kiểu trả về** không thể tự tạo overload.

**Kiểu trả về đồng biến** cho phép phương thức ghi đè trả về kiểu tham chiếu cụ thể hơn, như `Document -> PdfDocument` hoặc `Number -> Integer`. Tính năng xuất hiện từ Java 5 và vẫn là kỹ thuật tốt để thiết kế API có thể mở rộng mà vẫn thuận tiện cho lớp chuyên biệt. Hãy dùng `@Override`, kiểm tra chữ ký và quy tắc kế thừa trước khi cho rằng một phương thức đang ghi đè.
