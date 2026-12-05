# Thiết kế API kế thừa dễ sử dụng bằng kiểu trả về phù hợp

## 1. Mục tiêu và bối cảnh

**Kiểu trả về đồng biến** (*covariant return type*) cho phép một phương thức trong lớp con khi **override** phương thức của lớp cha trả về **kiểu tham chiếu cụ thể hơn**, miễn kiểu trả về mới tương thích với kiểu mà hợp đồng cha đã hứa. Java hỗ trợ tính năng này từ Java 5 và đây vẫn là một công cụ thiết kế API có giá trị trong Java hiện đại.

Ví dụ:

```java
class Animal {
}

class Dog extends Animal {
}

class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() {
        return new Dog();
    }
}
```

`AnimalFactory.create()` hứa trả về `Animal`. `DogFactory.create()` đưa ra **bảo đảm mạnh hơn**: kết quả luôn có kiểu `Dog`, vốn là subtype của `Animal`. Người gọi qua `DogFactory` nhận được `Dog` ngay, không phải ép kiểu.

Tính năng này hữu ích cho:

- **Factory và service kế thừa**: lớp triển khai chuyên biệt trả đối tượng chuyên biệt.
- **Copy/transform API**: bản sao hoặc kết quả xử lý được trả về với kiểu cụ thể của đối tượng.
- **Fluent builder API**: phương thức trên builder con trả lại builder con để gọi tiếp phương thức riêng.
- **Interface và các implementation**: hợp đồng chung vẫn rõ, mỗi implementation trả về kiểu cụ thể hơn.

Bài học sẽ giải thích các quy tắc override, cách sử dụng ở thời điểm biên dịch và runtime, những bẫy khi kết hợp generics, và tiêu chí lựa chọn giữa kế thừa, interface, generic self-type và composition. Chỉ sử dụng kiến thức hiện còn áp dụng trong các phiên bản Java hiện đại.

**Sau bài học**, bạn có thể thiết kế một hệ API giữ được tính đa hình mà không ép kiểu thủ công, hiểu khi nào việc làm hẹp kiểu trả về hợp lệ, và tránh nhầm kiểu trả về đồng biến với overloading hoặc covariance của generic type arguments.

## 2. Quy tắc cốt lõi: override được phép trả về subtype

Xét:

```java
class Report {
}

class PdfReport extends Report {
}

class ReportLoader {
    public Report load() {
        return new Report();
    }
}

class PdfReportLoader extends ReportLoader {
    @Override
    public PdfReport load() {
        return new PdfReport();
    }
}
```

Đây là override hợp lệ vì:

1. Tên phương thức và danh sách tham số tương ứng với phương thức cha.
2. `PdfReport` là subtype của `Report`.
3. Phương thức con không giảm khả năng truy cập của phương thức cha.
4. Các quy tắc override khác như checked exceptions vẫn được tôn trọng.

Tính tương thích của kiểu trả về được JLS gọi là **return-type-substitutable**. Trong tình huống phổ biến với kiểu tham chiếu, bạn có thể nghĩ đơn giản: “lớp con trả kiểu bằng hoặc cụ thể hơn kiểu cha”. Với generic types, JLS có các quy tắc chi tiết hơn; không phải hai kiểu có quan hệ tên gọi tương tự nhau là có thể thay thế.

### 2.1. So sánh với Java trước khi có covariant return

Nếu một API buộc lớp con khai báo lại `Report load()`, người dùng muốn gọi phương thức của `PdfReport` thường phải cast:

```java
Report result = new PdfReportLoader().load();
// PdfReport pdf = (PdfReport) result;
```

Với covariant return, code hiện đại có thể viết:

```java
PdfReportLoader loader = new PdfReportLoader();
PdfReport result = loader.load(); // Không cần cast.
```

Lợi ích quan trọng không chỉ là viết ngắn hơn: **trình biên dịch xác nhận kiểu cụ thể theo chữ ký**. Một cast thủ công có thể sai tại runtime nếu implementation thay đổi; chữ ký trả về `PdfReport` làm kết quả mà API hứa trở nên rõ ràng hơn.

### 2.2. Mối quan hệ kiểu trả về là một chiều

| Kiểu trả về ở cha | Kiểu trả về ở con | Kết luận |
| --- | --- | --- |
| `Animal` | `Dog` | Hợp lệ vì `Dog extends Animal` |
| `Object` | `String` | Hợp lệ vì `String` là subtype của `Object` |
| `Number` | `Integer` | Hợp lệ vì `Integer extends Number` |
| `CharSequence` | `String` | Hợp lệ vì `String implements CharSequence` |
| `Dog` | `Animal` | Không hợp lệ: mở rộng kiểu trả về |
| `String` | `Integer` | Không hợp lệ: không có quan hệ subtype phù hợp |
| `int` | `long` | Không hợp lệ: primitive không có covariant return |
| `int` | `int` | Hợp lệ nhưng là cùng kiểu, không phải làm hẹp |
| `void` | `void` | Hợp lệ; không có giá trị để covariance |

**Lưu ý:** việc Java có thể tự chuyển từ `int` sang `long` trong một biểu thức không có nghĩa một phương thức `long calculate()` được override bằng `int calculate()`. Quy tắc widening primitive **không áp dụng như covariance cho return type của override**.

## 3. Ví dụ chạy độc lập: tăng độ chính xác của kiểu trả về

Ví dụ sau biểu diễn API cho phép đổi tên một báo cáo, đồng thời giữ kiểu cụ thể khi đang làm việc với báo cáo PDF.

Lưu thành `CovariantApiDemo.java`:

```java
public final class CovariantApiDemo {

    static class Report {
        private final String title;

        Report(String title) {
            this.title = title;
        }

        public String title() {
            return title;
        }

        public Report renamed(String newTitle) {
            return new Report(newTitle);
        }
    }

    static final class PdfReport extends Report {
        private final int pages;

        PdfReport(String title, int pages) {
            super(title);
            this.pages = pages;
        }

        public int pages() {
            return pages;
        }

        @Override
        public PdfReport renamed(String newTitle) {
            return new PdfReport(newTitle, pages);
        }
    }

    static class ReportSource {
        public Report read() {
            return new Report("General report");
        }
    }

    static final class PdfReportSource extends ReportSource {
        @Override
        public PdfReport read() {
            return new PdfReport("Quarterly report", 12);
        }
    }

    public static void main(String[] args) {
        PdfReportSource source = new PdfReportSource();

        PdfReport pdf = source.read();
        System.out.println(pdf.pages()); // 12

        PdfReport renamed = pdf.renamed("Annual report");
        System.out.println(renamed.title()); // Annual report
        System.out.println(renamed.pages()); // 12

        ReportSource baseRef = source;
        Report general = baseRef.read();

        System.out.println(general.getClass().getSimpleName());
        // PdfReport: phương thức override của runtime object được gọi.
    }
}
```

Biên dịch và chạy:

```text
javac CovariantApiDemo.java
java CovariantApiDemo
```

Kết quả:

```text
12
Annual report
12
PdfReport
```

Có hai nơi ứng dụng covariant return:

- `PdfReportSource.read()` trả `PdfReport` thay vì `Report`.
- `PdfReport.renamed(...)` trả `PdfReport` thay vì `Report`.

Nhờ đó, người dùng có biến kiểu `PdfReportSource` hoặc `PdfReport` không cần cast để gọi `pages()`. Đồng thời, chương trình vẫn có thể dùng chúng qua abstraction `ReportSource` hoặc `Report`.

### 3.1. Không phải đổi kiểu trả về thì tự động đúng hành vi

Hai phương thức `Report.renamed` và `PdfReport.renamed` đều trả đối tượng mới theo quy ước ví dụ. Nhưng ngôn ngữ chỉ kiểm tra **tính tương thích của kiểu trả về**, không kiểm tra rằng đối tượng mới đã sao chép đủ metadata, có giữ tính bất biến hay có đúng semantics “đổi tên” hay không.

Lớp con vẫn phải tuân thủ hợp đồng hành vi của lớp cha (*Liskov Substitution Principle*): không bất ngờ thay đổi ý nghĩa, làm mất dữ liệu, thêm các điều kiện tiên quyết nghiêm ngặt hơn hoặc phá kỳ vọng của caller. **Covariant return tăng độ chính xác về kiểu, không thay thế thiết kế hành vi đúng.**

## 4. Kiểu tĩnh của biến nhận kết quả và dispatch động

Một bẫy thường gặp: “Đối tượng thật là `PdfReportSource` thì mọi chỗ gọi `read()` đều có kiểu trả về `PdfReport`.” Điều này **không đúng tại compile time**.

```java
PdfReportSource concrete = new PdfReportSource();
PdfReport a = concrete.read(); // Hợp lệ.

ReportSource abstractRef = concrete;
Report b = abstractRef.read(); // Hợp lệ.

// PdfReport c = abstractRef.read();
// Lỗi biên dịch: qua ReportSource, chữ ký trả về là Report.
```

Hai vấn đề khác nhau:

1. **Compile time:** trình biên dịch dựa trên **kiểu tĩnh của biểu thức tham chiếu** và chữ ký method để xác định kiểu của biểu thức gọi.
2. **Runtime:** cơ chế dynamic dispatch chọn implementation override phù hợp với **đối tượng thực tế**.

Vì vậy trong:

```java
ReportSource source = new PdfReportSource();
Report report = source.read();
```

phương thức được thực thi là `PdfReportSource.read()`; object thật được trả về là `PdfReport`, nhưng biến `report` có kiểu tĩnh `Report`. Không thể gọi `report.pages()` chỉ vì object thật là PdfReport:

```java
// report.pages(); // Lỗi biên dịch: Report không khai báo pages().
```

Nếu thật sự cần tính năng riêng của PDF, có thể thiết kế API để caller dùng abstraction đủ chuyên biệt ngay từ đầu, hoặc ở ranh giới hợp lệ kiểm tra kiểu runtime:

```java
if (report instanceof PdfReport pdf) {
    System.out.println(pdf.pages());
}
```

Tuy nhiên, nếu cùng một thao tác luôn yêu cầu cast `Report` sang `PdfReport`, đó thường là dấu hiệu API đang dùng **kiểu trả về quá rộng** hoặc caller đã chọn sai abstraction.

### 4.1. Vì sao giữ tham chiếu kiểu cha vẫn hữu ích?

Không phải mọi caller đều cần `PdfReport`. Một module xử lý nhiều định dạng báo cáo chỉ quan tâm `Report.title()` có thể dùng:

```java
static String loadTitle(ReportSource source) {
    return source.read().title();
}
```

Hàm này dùng được với nhiều subtype của `ReportSource` và không cần biết báo cáo PDF có bao nhiêu trang. **Covariant return không ép mọi caller phải phụ thuộc kiểu con**; nó chỉ làm API lớp con tiện hơn cho những caller có nhu cầu cụ thể.

## 5. Thiết kế API interface: hợp đồng chung, kết quả chuyên biệt

Covariant return cũng áp dụng khi một class triển khai interface.

```java
interface Snapshot {
    String content();

    Snapshot copy();
}

final class MemorySnapshot implements Snapshot {
    private final String content;

    MemorySnapshot(String content) {
        this.content = content;
    }

    @Override
    public String content() {
        return content;
    }

    @Override
    public MemorySnapshot copy() {
        return new MemorySnapshot(content);
    }

    public int size() {
        return content.length();
    }
}
```

Sử dụng:

```java
MemorySnapshot memory = new MemorySnapshot("hello");

MemorySnapshot copied = memory.copy();
System.out.println(copied.size()); // 5

Snapshot generic = memory;
Snapshot other = generic.copy();
System.out.println(other.content()); // hello
```

`Snapshot.copy()` định nghĩa hợp đồng tối thiểu có thể sử dụng qua interface. `MemorySnapshot.copy()` trả kiểu cụ thể để người dùng không phải ép kiểu, đồng thời vẫn đáp ứng đúng hợp đồng chung.

### 5.1. Khi nào nên dùng interface thay vì lớp cha?

Nếu các implementation không chia sẻ trạng thái/logic mà chỉ chia sẻ **hợp đồng thao tác**, interface giúp code phụ thuộc abstraction thay vì một cấu trúc kế thừa cụ thể. Covariant return phù hợp với cả hai hướng:

- **Abstract class/base class:** chia sẻ implementation và cung cấp điểm mở rộng.
- **Interface:** mô tả hợp đồng mà nhiều loại không nhất thiết có chung tổ tiên nghiệp vụ có thể đáp ứng.

Chọn interface hay class kế thừa dựa trên thiết kế hệ thống, **không** chỉ vì covariant return có thể dùng được.

## 6. Mẫu thiết kế factory và specialized service

Factory là trường hợp rõ nhất của việc làm hẹp kiểu trả về:

```java
interface Document {
    String format();
}

final class HtmlDocument implements Document {
    @Override
    public String format() {
        return "html";
    }

    public String renderHtml() {
        return "<html></html>";
    }
}

interface DocumentFactory {
    Document create();
}

final class HtmlDocumentFactory implements DocumentFactory {
    @Override
    public HtmlDocument create() {
        return new HtmlDocument();
    }
}
```

Người dùng generic:

```java
DocumentFactory factory = new HtmlDocumentFactory();
Document doc = factory.create();
System.out.println(doc.format()); // html
```

Người dùng chuyên biệt:

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
HtmlDocument doc = factory.create();
System.out.println(doc.renderHtml()); // <html></html>
```

Không cần tạo thêm phương thức `createHtmlDocument()` chỉ để có kiểu trả về chính xác, nếu phương thức `create()` vốn đã mang cùng ý nghĩa nghiệp vụ. Đó là điểm mạnh của covariant return trong API factory.

**Lưu ý:** nếu người dùng chỉ được phép thấy interface `DocumentFactory`, chữ ký ở interface vẫn trả `Document`. Có thể cần factory/interface generic, hoặc một interface chuyên biệt với covariant return, khi việc bảo toàn kiểu cụ thể qua abstraction là yêu cầu cốt lõi.

## 7. Fluent API và builder: trả về đúng subtype để nối chuỗi lời gọi

Builder là kiểu API dễ gặp rắc rối khi lớp cha có các phương thức trả về `this` nhưng được khai báo trả về kiểu cha.

Xét:

```java
class RequestBuilder {
    protected int timeoutMs = 1_000;

    public RequestBuilder timeoutMs(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        timeoutMs = value;
        return this;
    }
}

class HttpRequestBuilder extends RequestBuilder {
    private String header = "";

    public HttpRequestBuilder header(String value) {
        header = value;
        return this;
    }
}
```

Gọi:

```java
HttpRequestBuilder builder = new HttpRequestBuilder();

// builder.timeoutMs(2_000).header("application/json");
// Lỗi biên dịch: timeoutMs() được khai báo trả RequestBuilder,
// RequestBuilder không khai báo header().
```

Mặc dù `timeoutMs` thật sự trả cùng object `HttpRequestBuilder` ở runtime, **kiểu tĩnh của biểu thức sau lời gọi** chỉ là `RequestBuilder`.

### 7.1. Override với kiểu trả về đồng biến

```java
class HttpRequestBuilder extends RequestBuilder {
    private String header = "";

    @Override
    public HttpRequestBuilder timeoutMs(int value) {
        super.timeoutMs(value);
        return this;
    }

    public HttpRequestBuilder header(String value) {
        header = value;
        return this;
    }

    public String summary() {
        return "timeout=" + timeoutMs + ", header=" + header;
    }
}
```

Giờ có thể dùng:

```java
String config = new HttpRequestBuilder()
        .timeoutMs(2_000)
        .header("application/json")
        .summary();

System.out.println(config);
// timeout=2000, header=application/json
```

Ở ví dụ này, phần cài đặt `timeoutMs` của lớp con **gọi lại implementation cha** để giữ validation và cập nhật trạng thái, rồi trả về `this` dưới kiểu `HttpRequestBuilder`. Điều này giúp giữ contract chung và nâng độ tiện dụng cho fluent API.

Đừng sao chép cùng một logic validation ở nhiều lớp con nếu có thể tái sử dụng qua `super`. Covariant return làm hẹp **kiểu**, không có nghĩa phải viết lại toàn bộ **hành vi**.

### 7.2. Khi nào cân nhắc generic self-type?

Nếu có **rất nhiều builder con** đều cần override hàng loạt phương thức fluent chỉ để đổi kiểu trả về, một cách khác là mẫu *self-referential generic* (F-bounded polymorphism):

```java
abstract class Builder<B extends Builder<B>> {
    private boolean enabled;

    protected abstract B self();

    public B enabled(boolean value) {
        enabled = value;
        return self();
    }

    public boolean isEnabled() {
        return enabled;
    }
}

final class SqlBuilder extends Builder<SqlBuilder> {
    @Override
    protected SqlBuilder self() {
        return this;
    }

    public SqlBuilder table(String name) {
        // Thiết lập tên bảng theo hợp đồng riêng.
        return this;
    }
}
```

```java
SqlBuilder sql = new SqlBuilder()
        .enabled(true)
        .table("orders");

System.out.println(sql.isEnabled()); // true
```

Mẫu này không cần mỗi subclass override `enabled`. Nhưng generic self-type khiến abstraction phức tạp hơn và cần quy ước type parameter đúng; nó không tự đảm bảo mọi subclass truyền chính kiểu của mình nếu không có ràng buộc thiết kế bổ sung.

**Khuyến nghị:** với một hoặc vài subtype, covariant override thường dễ đọc hơn. Khi hierarchy builder sâu và có nhiều phương thức fluent dùng chung, cân nhắc generic self-type hoặc **composition** thay vì liên tục nhân bản overload/override.

## 8. Quy tắc override không đổi: tham số, quyền truy cập, exception

Covariant return chỉ nới quy tắc đối với **kiểu tham chiếu trả về**. Nó không cho phép vi phạm những phần khác của override.

### 8.1. Đổi tham số thường tạo overload, không tạo override

```java
class BaseConverter {
    public Number convert(Number value) {
        return value;
    }
}

class IntegerConverter extends BaseConverter {
    // Đây KHÔNG phải override của convert(Number).
    public Integer convert(Integer value) {
        return value;
    }
}
```

Hai phương thức khác nhau về **kiểu tham số**. Đây là overload. Nếu thêm `@Override` trước `convert(Integer)`, compiler sẽ từ chối vì nó không override phương thức nào của `BaseConverter`.

Cách override hợp lệ:

```java
class IntegerConverter extends BaseConverter {
    @Override
    public Integer convert(Number value) {
        return Integer.valueOf(value.intValue());
    }
}
```

`Integer` là subtype của `Number`, còn tham số vẫn là `Number`. Caller của `BaseConverter` có thể truyền các đối tượng `Number` theo đúng hợp đồng; implementation con cần xử lý chúng phù hợp.

Đặc biệt, **không thể dùng kiểu trả về khác để overload hai phương thức có cùng tên và cùng tham số**:

```java
// Không thể cùng khai báo trong một class:
// Number result();
// Integer result();
```

Kiểu trả về không tạo ra một overload độc lập trong Java source.

### 8.2. Không được giảm mức truy cập

```java
class PublicProvider {
    public Number value() {
        return 1;
    }
}

class BadProvider extends PublicProvider {
    // @Override
    // protected Integer value() { return 1; }
    // Sai: giảm public xuống protected.
}
```

Khi override phương thức `public`, phương thức con vẫn phải `public`. Covariant return không thay thế quy tắc về khả năng truy cập.

### 8.3. Checked exceptions có quy tắc riêng

```java
import java.io.IOException;

class Reader {
    public Number read() throws IOException {
        return 1;
    }
}

class FastReader extends Reader {
    @Override
    public Integer read() {
        return 2;
    }
}
```

Hợp lệ: kiểu trả về được làm hẹp, đồng thời phương thức con **không khai báo checked exception**. Nhưng không thể mở rộng tập checked exception trong override theo cách vi phạm hợp đồng cha.

### 8.4. `final`, `private`, `static` và constructor

- Phương thức instance `final` **không thể** được override.
- Phương thức `private` không được kế thừa để override.
- Phương thức `static` ở lớp con có thể *hide* phương thức static của cha theo quy tắc riêng, **không phải instance overriding**.
- Constructor **không** được override và không có “covariant constructor return type”.

Vì thế, khi nói kiểu trả về đồng biến trong bài, ta đang nói về **instance method overriding** và các interface implementation, không phải việc chỉ tạo một phương thức mới có cùng tên.

### 8.5. Dùng `@Override` để bảo vệ ý định

Luôn sử dụng `@Override` ở phương thức cần override:

```java
class CacheStore {
    public Object find(String key) {
        return null;
    }
}

class StringStore extends CacheStore {
    @Override
    public String find(String key) {
        return "value for " + key;
    }
}
```

Compiler sẽ phát hiện nếu tham số, tên hoặc hợp đồng override bị lệch. Điều này giúp tránh lỗi “tưởng đang override nhưng thực ra overload”, nhất là khi refactor API.

## 9. Generics: subtype của type argument khác với subtype của cả generic type

Đây là ranh giới quan trọng khi dùng covariant return với collections.

Giả sử:

```java
class Animal {
}

class Dog extends Animal {
}
```

`Dog` là subtype của `Animal`, **nhưng** `List<Dog>` **không** là subtype của `List<Animal>`. Generic types ở vị trí type argument như `List<T>` thường **invariant**.

Ví dụ override không hợp lệ:

```java
import java.util.List;

class AnimalRepository {
    public List<Animal> findAll() {
        return List.of(new Animal());
    }
}

class DogRepository extends AnimalRepository {
    // @Override
    // public List<Dog> findAll() {
    //     return List.of(new Dog());
    // }
    // Sai: List<Dog> không thay thế được List<Animal>.
}
```

Tại sao? Nếu `List<Dog>` được coi là `List<Animal>`, code có thể tìm cách thêm một `Animal` không phải `Dog` vào danh sách vốn chỉ chấp nhận Dog, phá an toàn kiểu. Java không cho phép quan hệ subtype đó.

### 9.1. Thiết kế API đọc dữ liệu bằng wildcard phù hợp

Nếu abstraction cha chỉ cần trả một danh sách **các phần tử là subtype của Animal** và chủ yếu phục vụ đọc, có thể chọn:

```java
import java.util.List;

class AnimalRepository {
    public List<? extends Animal> findAll() {
        return List.of(new Animal());
    }
}

class DogRepository extends AnimalRepository {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }
}
```

`List<Dog>` là subtype của `List<? extends Animal>`, nên override hợp lệ.

```java
DogRepository dogs = new DogRepository();
List<Dog> dogList = dogs.findAll();

AnimalRepository animals = dogs;
List<? extends Animal> animalList = animals.findAll();

Animal first = animalList.get(0); // Hợp lệ.
// animalList.add(new Animal());  // Không hợp lệ với wildcard extends.
```

**Đánh đổi:** `List<? extends Animal>` cho phép **đọc** phần tử như `Animal`, nhưng caller không thể tự do thêm một `Animal` vào list vì compiler không biết subtype chính xác. `extends` wildcard không tự làm danh sách **bất biến**; nó chỉ ràng buộc thao tác qua kiểu tham chiếu này.

### 9.2. Khi nào nên dùng generic interface thay vì wildcard?

Nếu từng repository có một **kiểu thực thể ổn định** cần truyền qua nhiều phương thức, cách khác là generic hóa abstraction:

```java
import java.util.List;

interface Repository<T extends Animal> {
    List<T> findAll();

    T findFirst();
}

final class DogRepository implements Repository<Dog> {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }

    @Override
    public Dog findFirst() {
        return new Dog();
    }
}
```

`Repository<Dog>` có thể giúp giữ đúng kiểu `Dog` xuyên suốt API mà không cần cast. Đây là **thiết kế generic type parameter**, kết hợp được với khả năng trả subtype, chứ không phải phép “biến `List<Dog>` thành `List<Animal>`”.

**Quyết định thiết kế:** khi có một kiểu chuyên biệt xuyên suốt hợp đồng, cân nhắc `Repository<T>`. Khi chỉ cần khả năng đọc dữ liệu subtype từ một interface chung, `List<? extends Animal>` có thể đơn giản hơn. Khi mục đích chỉ là kết quả cụ thể ở một phương thức, covariant override trực tiếp có thể đủ.

### 9.3. `Optional` không tự đồng biến

Tương tự `List`:

```java
// Nếu cha khai báo Optional<Animal> find(),
// con KHÔNG thể override thành Optional<Dog> find().
```

Một hợp đồng như `Optional<? extends Animal>` có thể cho phép trả `Optional<Dog>`, nhưng cần cân nhắc khả năng sử dụng của caller. Đừng chỉ nhìn quan hệ `Dog extends Animal` mà kết luận mọi generic container chứa Dog là subtype của container chứa Animal.

## 10. Mảng cũng có covariance, nhưng cần hiểu rủi ro

Java cho phép các **kiểu mảng tham chiếu** có quan hệ đồng biến. Ví dụ `Dog[]` là subtype của `Animal[]`, nên kiểu trả về mảng cũng có thể được làm hẹp:

```java
class Animal {
}

class Dog extends Animal {
}

class AnimalSource {
    public Animal[] loadAll() {
        return new Animal[0];
    }
}

class DogSource extends AnimalSource {
    @Override
    public Dog[] loadAll() {
        return new Dog[] {new Dog()};
    }
}
```

Tuy nhiên, covariance của mảng mang theo **kiểm tra store ở runtime**:

```java
AnimalSource source = new DogSource();
Animal[] animals = source.loadAll(); // Object thật là Dog[].

// animals[0] = new Animal();
// Biên dịch được, nhưng ném ArrayStoreException ở runtime.
```

Đây là lý do không nên chọn mảng mutable chỉ để dễ làm covariant return. Nếu API trao dữ liệu cho người dùng mà không muốn họ sửa, có thể cân nhắc thiết kế trả một collection phù hợp và cung cấp cách đọc an toàn; khi đó phải giải quyết bài toán invariance của generic đúng quy tắc.

Covariant return với `Dog[]` **hợp lệ về kiểu** nhưng chưa chắc là **thiết kế API tốt nhất** nếu mảng được chia sẻ và có thể thay đổi.

## 11. Bridge method: compiler duy trì hợp đồng override ở JVM

Trong class file, descriptor của phương thức JVM có thông tin kiểu trả về. Khi Java cho phép override với kiểu trả về khác, compiler phải bảo đảm lời gọi đã biên dịch theo chữ ký base vẫn hoạt động đúng.

Ví dụ:

```java
class BaseId {
    public Number id() {
        return 1;
    }
}

class IntegerId extends BaseId {
    @Override
    public Integer id() {
        return 2;
    }
}
```

Trình biên dịch Java thông thường sinh thêm một **bridge method** trong `IntegerId` (bên cạnh phương thức thực trả `Integer`) để lời gọi qua chữ ký `BaseId.id(): Number` vẫn dispatch đúng đến implementation chuyên biệt.

Bridge method cũng thường xuất hiện trong xử lý erasure của generic overrides:

```java
interface Supplier<T> {
    T get();
}

final class StringSupplier implements Supplier<String> {
    @Override
    public String get() {
        return "ok";
    }
}
```

Từ góc nhìn mã Java, người dùng chỉ làm việc với `get()` trả `String`. Bridge method là chi tiết **compiler/JVM** phục vụ tính tương thích nhị phân và đa hình; không cần tự viết hoặc gọi trực tiếp.

Nếu một thư viện dùng reflection duyệt tất cả phương thức đã khai báo, nó có thể thấy các phương thức do compiler sinh ra. Các API như `Method.isBridge()` và `Method.isSynthetic()` giúp phân biệt khi cần:

```java
for (java.lang.reflect.Method method
        : IntegerId.class.getDeclaredMethods()) {
    System.out.println(
        method.getName() + " return=" + method.getReturnType().getSimpleName()
        + " bridge=" + method.isBridge()
        + " synthetic=" + method.isSynthetic()
    );
}
```

Số phương thức và dạng bytecode thực tế có thể phụ thuộc compiler, nhưng nguyên lý là **không được coi mọi method reflection trả về đều là method người lập trình tự khai báo**.

### 11.1. Không suy ra API public chỉ từ bridge methods

Khi thiết kế framework reflection hoặc quét annotation, nên có tiêu chí riêng để chọn method nghiệp vụ; bridge có thể xuất hiện để giữ dispatch giữa chữ ký tổng quát và chữ ký cụ thể. Đừng đăng ký cả bridge lẫn method thật như hai endpoint khác nhau chỉ vì chúng cùng xuất hiện trong `getDeclaredMethods()`.

Cũng không nên dựa vào mô hình bridge để làm “thủ thuật” overload theo kiểu trả về trong mã Java. Ngôn ngữ vẫn không cho khai báo hai phương thức cùng tên/tham số chỉ khác return type.

## 12. Lợi ích thiết kế API và những trường hợp không nên dùng

### 12.1. Lợi ích cụ thể

**1. Ít cast và ít lỗi runtime hơn.**

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
String html = factory.create().renderHtml();
```

`create()` có kiểu `HtmlDocument` trong abstraction cụ thể, nên compiler xác thực được `renderHtml()`.

**2. Thể hiện hợp đồng mạnh hơn.** Một service `PdfReportSource` cam kết trả `PdfReport`, không chỉ “một loại Report nào đó”.

**3. Không phá khả năng dùng đa hình.** Người chỉ biết `ReportSource` vẫn nhận `Report` đúng hợp đồng, và implementation con có thể thay thế implementation cha khi semantics tương thích.

**4. Dễ thiết kế builder, factory, phương thức copy hoặc phép biến đổi** khi đối tượng kết quả hợp lý vẫn giữ kiểu chuyên biệt.

### 12.2. Không nên ép covariant return vào mọi thiết kế

Tránh cố làm hẹp kiểu trả về khi:

- **Tính chuyên biệt không được bảo đảm.** Nếu `ReportSource` có lúc trả HTML, lúc trả PDF, không thể hứa luôn `PdfReport`.
- **Lớp con làm mất semantics của cha.** Kiểu trả về đúng không bù được việc thay đổi ý nghĩa nghiệp vụ.
- **API public cần tách khỏi các lớp triển khai.** Trả concrete type ở interface chung có thể tạo coupling không cần thiết; giữ interface/abstraction khi caller chỉ cần hành vi chung.
- **Hệ kế thừa quá sâu** và chỉ tồn tại để tinh chỉnh return type. Cân nhắc composition hoặc generic interface đơn giản.
- **Kết quả là generic container bất biến kiểu**, ví dụ `List<Dog>` không thể thay `List<Animal>`; cần đổi hợp đồng hoặc thiết kế generic rõ ràng.
- **Kết quả có trạng thái mutable không nên chia sẻ**, ví dụ mảng. Covariance không giải quyết ownership và thread safety.

### 12.3. Refactor API công khai cần cân nhắc tương thích

Nếu API đã được sử dụng bởi nhiều module, thay đổi return type, dù có vẻ là “làm hẹp”, có thể ảnh hưởng đến code client, reflection, tooling và tương thích binary. Java compiler thường sinh bridge cho override covariant, nhưng **đó không phải giấy phép thay đổi tùy ý chữ ký của method đã công bố**.

Khi sửa library public:

1. Đảm bảo return-type-substitutable giữa base và override.
2. Biên dịch các caller đại diện từ cả base type và subtype.
3. Đánh giá source/binary compatibility của chính phiên bản API được thay đổi.
4. Kiểm thử framework dùng reflection/annotation trên các phương thức.
5. Duy trì tài liệu hợp đồng khi kết quả được làm hẹp.

## 13. Trường hợp thực tế: dịch vụ tạo biên bản theo định dạng

Giả sử một hệ thống tạo biên bản từ nhiều nguồn:

```java
interface Receipt {
    String id();
}

final class PdfReceipt implements Receipt {
    private final String id;

    PdfReceipt(String id) {
        this.id = id;
    }

    @Override
    public String id() {
        return id;
    }

    public byte[] pdfBytes() {
        return new byte[] {37, 80, 68, 70};
    }
}

interface ReceiptService {
    Receipt create(String requestId);
}

final class PdfReceiptService implements ReceiptService {
    @Override
    public PdfReceipt create(String requestId) {
        return new PdfReceipt(requestId);
    }
}
```

Với module xử lý chung:

```java
static String audit(ReceiptService service, String requestId) {
    return service.create(requestId).id();
}
```

Với module cần dữ liệu PDF:

```java
PdfReceiptService service = new PdfReceiptService();
PdfReceipt receipt = service.create("REQ-100");
byte[] data = receipt.pdfBytes();
System.out.println(data.length); // 4
```

Ở đây:

- `ReceiptService` không cần biết `PdfReceipt`.
- `PdfReceiptService` đưa ra cam kết loại cụ thể hơn.
- Người dùng cần chức năng riêng của PDF sử dụng concrete service và nhận đúng kiểu.
- Nếu sau này thêm `HtmlReceiptService`, hợp đồng `ReceiptService` vẫn phù hợp với mã tổng quát.

Đây là ví dụ về **metadata/kiểu hợp đồng**, không phải đảm bảo nội dung bốn byte minh họa là tệp PDF hoàn chỉnh. Trong triển khai thực tế, trách nhiệm tạo dữ liệu hợp lệ vẫn thuộc tầng nghiệp vụ.

## 14. Những lỗi thường gặp và cách nhận diện

| Dấu hiệu | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Override từ `Number` sang `Object` | Trả kiểu rộng hơn | Dùng cùng kiểu hoặc subtype |
| Override từ `int` sang `long` | Primitive không có return covariance | Giữ đúng `int` hoặc thiết kế method khác |
| Đổi tham số từ `Animal` sang `Dog` | Thường tạo overload, không phải override | Giữ tham số tương ứng; dùng `@Override` |
| Cho rằng biến `Base` gọi method sẽ có kiểu trả về của `Derived` | Lẫn static type với dynamic dispatch | Dùng subtype reference hoặc thiết kế abstraction |
| Trả `List<Dog>` khi base trả `List<Animal>` | Generic invariance | Dùng wildcard hợp lý hoặc generic API |
| Trả `Dog[]` rồi cho caller sửa qua `Animal[]` | Array covariance có thể gây `ArrayStoreException` | Kiểm soát mutation/ownership; cân nhắc collection |
| Override builder không gọi lại logic cha | Validation bị bỏ qua | Gọi `super` hoặc dùng một nơi thực thi logic |
| Thấy nhiều method trong reflection và coi tất cả là endpoint | Bridge/synthetic method do compiler sinh ra | Kiểm tra `isBridge()`/`isSynthetic()` theo mục tiêu framework |
| Tưởng covariance đảm bảo cùng ý nghĩa nghiệp vụ | Kiểu không kiểm chứng semantics | Viết contract và test hành vi lớp con |
| Thay return type trong public library không kiểm tra compatibility | Có thể ảnh hưởng client/API tools | Kiểm thử source/binary/reflection compatibility |

## 15. Bài tập và đáp án

### Bài 1. Quy tắc override

Đâu là những override hợp lệ?

```java
class Parent {
    public Number read() {
        return 1;
    }
}

class CaseA extends Parent {
    @Override
    public Integer read() {
        return 2;
    }
}

// class CaseB extends Parent {
//     @Override
//     public Object read() { return new Object(); }
// }

// class CaseC extends Parent {
//     @Override
//     public Number read(int mode) { return mode; }
// }
```

**Đáp án:** `CaseA` hợp lệ. `CaseB` không hợp lệ vì `Object` không là subtype của `Number`. `CaseC` không override vì đã thêm tham số `int`; nếu giữ `@Override` sẽ lỗi biên dịch.

### Bài 2. Kiểu tĩnh của biểu thức

Cho:

```java
AnimalFactory factory = new DogFactory();
Animal animal = factory.create();
```

Hỏi: Phương thức nào thực thi, object được tạo thuộc kiểu gì và `factory.create()` có kiểu tĩnh nào?

**Đáp án:** Runtime gọi `DogFactory.create()`, kết quả thật là một `Dog`, nhưng kiểu tĩnh của biểu thức qua biến `factory` là `Animal`. Để nhận `Dog` trực tiếp mà không cast, caller dùng `DogFactory` (nếu đúng hợp đồng API) hoặc thiết kế abstraction generic/specialized phù hợp.

### Bài 3. Fluent builder

Cho:

```java
class BaseBuilder {
    BaseBuilder mode(String value) {
        return this;
    }
}

class CsvBuilder extends BaseBuilder {
    CsvBuilder delimiter(char value) {
        return this;
    }
}
```

Hỏi: vì sao `new CsvBuilder().mode("safe").delimiter(',')` không biên dịch? Hãy sửa để biên dịch.

**Đáp án:** `mode()` có kiểu trả về `BaseBuilder`, không khai báo `delimiter()`. Sửa:

```java
class CsvBuilder extends BaseBuilder {
    @Override
    CsvBuilder mode(String value) {
        super.mode(value);
        return this;
    }

    CsvBuilder delimiter(char value) {
        return this;
    }
}
```

Trong code thật, đặt validation và trạng thái có ý nghĩa trong base hoặc shared component để override không vô tình phá hợp đồng.

### Bài 4. Generics và mảng

Một lớp cha có `List<Animal> getAll()`. Lớp con muốn trả `List<Dog>`. Có thể override trực tiếp không? Nếu đổi cha sang `List<? extends Animal> getAll()` thì sao? Nếu thay bằng `Animal[] getAll()` và `Dog[] getAll()` thì sao?

**Đáp án:** `List<Dog>` không thay thế `List<Animal>`. Có thể dùng `List<? extends Animal>` ở cha để return `List<Dog>` ở con, hoặc thiết kế generic `Repository<T>`. `Dog[]` là subtype của `Animal[]` nên override kiểu mảng hợp lệ, nhưng nếu caller sửa mảng qua kiểu `Animal[]` thì có thể gặp `ArrayStoreException`.

### Bài 5. Bridge method

Vì sao khi reflection trên subclass covariant, có thể thấy một method có `isBridge() == true` dù trong mã nguồn chỉ khai báo một phương thức?

**Đáp án:** Compiler có thể sinh bridge để duy trì polymorphic dispatch và tương thích ở JVM khi kiểu trả về của override khác với chữ ký base hoặc khi generics bị erasure. Bridge không phải một thao tác nghiệp vụ riêng và thường không nên được đăng ký thành endpoint độc lập.

### Bài 6. Chọn giải pháp thiết kế

Một hệ thống có ba loại builder và mỗi loại cần giữ các phương thức fluent riêng, nhưng các phương thức cấu hình chung trong base trả `BaseBuilder`. Hãy nêu hai hướng giải quyết và đánh đổi.

**Đáp án:** (1) Override covariant các phương thức cấu hình chung tại mỗi subclass: đơn giản cho ít lớp, nhưng lặp nhiều code khi hierarchy lớn. (2) Dùng generic self-type `Builder<B extends Builder<B>>` để các phương thức chung trả `B`: tránh nhiều override nhưng tăng độ phức tạp generic. Có thể cân nhắc composition nếu không thực sự cần inheritance.

## 16. Checklist thiết kế API kế thừa

Trước khi chọn kiểu trả về cho một phương thức override:

1. **Hợp đồng cha:** Người gọi qua base/interface cần nhận kiểu tổng quát nào?
2. **Bảo đảm của lớp con:** Implementation con có thực sự luôn trả được subtype đã khai báo không?
3. **Tính thay thế:** Kết quả và semantics có đáp ứng mọi kỳ vọng mà caller của base cần không?
4. **Kiểu tĩnh của caller:** Caller cụ thể có nắm subtype ở compile time hay vẫn gọi qua base reference?
5. **Generics:** Nếu trả container, các kiểu tổng quát có quan hệ subtype thực sự không? Có cần wildcard hoặc generic parameter?
6. **Mutation:** Nếu trả mảng hoặc object mutable, ai sở hữu dữ liệu và ai được phép sửa?
7. **Override đúng nghĩa:** Tên, tham số, quyền truy cập, exception và `@Override` đã chính xác?
8. **Fluent API:** Trả `this` ở subtype có giữ chain không, có giữ validation của base không?
9. **Bridge/reflection:** Framework có phân biệt method business với bridge/synthetic method khi cần?
10. **Tương thích:** Thay đổi public return type có được kiểm thử với các caller hiện có?
11. **Độ phức tạp:** Có cần đến inheritance hay interface/generic/composition sẽ đơn giản hơn?
12. **Kiểm thử:** Có test cả caller qua subtype và caller qua base/interface, cùng semantics chính?

**Quy tắc thực dụng:** Nếu subclass có thể đưa ra **bảo đảm kiểu mạnh hơn mà không thay đổi ý nghĩa của phương thức**, hãy khai báo return type cụ thể hơn. Điều đó cải thiện trải nghiệm sử dụng API mà vẫn giữ đa hình. Nhưng không nên làm hẹp kiểu chỉ để giảm vài phép cast nếu đổi lại là phân cấp lớp phức tạp hoặc hợp đồng sai.

## 17. Tài liệu tham khảo

- [Java Language Specification `8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): định nghĩa return-type-substitutable và tính tương thích của kết quả phương thức.
- [Java Language Specification `8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): các điều kiện của override, gồm kiểu trả về, truy cập và checked exceptions.
- [Java Language Specification `9.4.1.2 — Overriding by Instance Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.2): quy tắc phương thức interface được override.
- [Java Language Specification `4.10 — Subtyping](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10): quan hệ subtype của kiểu tham chiếu, generic/wildcard và mảng.
- [Java SE 25 API — `java.lang.reflect.Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()` và `isSynthetic()` khi xử lý method qua reflection.

**Ghi nhớ:** Covariant return trong Java cho phép **override một phương thức trả về kiểu tham chiếu cụ thể hơn**, miễn tương thích hợp đồng của cha. Compiler dựa vào **kiểu tĩnh của receiver** để xác định kiểu biểu thức gọi, còn JVM dùng **đối tượng runtime** để chọn implementation. Hãy tận dụng nó cho factory, copy, specialized service và fluent API, nhưng luôn tôn trọng generic invariance, tính thay thế và ranh giới tương thích của public API.
