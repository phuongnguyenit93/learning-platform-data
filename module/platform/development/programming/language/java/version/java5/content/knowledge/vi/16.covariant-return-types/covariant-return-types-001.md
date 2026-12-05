# Ghi đè phương thức với kiểu trả về tham chiếu cụ thể hơn

Trong lập trình hướng đối tượng Java, một lớp con thường **ghi đè (override)** phương thức của lớp cha để cung cấp cách triển khai chuyên biệt. Từ Java 5, Java cho phép phương thức ghi đè khai báo **kiểu trả về tham chiếu cụ thể hơn** kiểu trả về của phương thức bị ghi đè. Cơ chế này gọi là **covariant return types** (kiểu trả về đồng biến).

Ví dụ, nếu phương thức lớp cha trả về `Animal`, lớp con có thể trả về `Dog` khi `Dog extends Animal`. Nhờ đó, mã sử dụng lớp con nhận trực tiếp đối tượng có kiểu cụ thể hơn mà không cần ép kiểu thủ công, trong khi mã sử dụng giao diện/lớp cha vẫn hoạt động theo hợp đồng tổng quát.

Đây là một trong những cải tiến từ Java 5 vẫn thiết thực trong Java hiện đại, đặc biệt khi xây dựng **factory**, API đa hình, lớp triển khai interface và các phương thức trả về đối tượng chuyên biệt. Bài học tập trung vào quy tắc ghi đè, cách chọn phương thức tại runtime, kiểm tra kiểu tại compile time và các giới hạn quan trọng với primitive, overload và generic.

## 1. Khái niệm kiểu trả về đồng biến

Xét quan hệ kế thừa:

```text
Animal (lớp cha)
   ^
   |
  Dog (lớp con)

AnimalFactory.create(): Animal
       ^
       |
DogFactory.create(): Dog
```

Ở đây, phương thức `DogFactory.create()` có thể **ghi đè** `AnimalFactory.create()` vì `Dog` là một kiểu con của `Animal`.

Quy tắc cơ bản khi ghi đè một phương thức có kiểu trả về tham chiếu:

- Phương thức lớp con phải thỏa mãn quy tắc ghi đè của Java (tên, danh sách tham số và các ràng buộc liên quan).
- Kiểu trả về của phương thức ghi đè phải **thay thế được** kiểu trả về của phương thức cha. Trong trường hợp tham chiếu thông thường, lớp con có thể trả về cùng kiểu hoặc **một kiểu con**.
- Quan hệ cụ thể hơn được xét theo **hệ thống kiểu Java**, không phải theo tên lớp hay cảm giác “có liên quan” về nghiệp vụ.
- Cơ chế này chỉ cho phép hẹp kiểu trả về khi override; nó **không cho phép đổi tùy ý** thành một kiểu tham chiếu không tương thích.

So sánh hai dạng hợp lệ:

```java
class Animal { }
class Dog extends Animal { }

class AnimalFactory {
    Animal create() {
        return new Animal();
    }
}

class AnotherAnimalFactory extends AnimalFactory {
    @Override
    Animal create() { // Cùng kiểu trả về: hợp lệ.
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    Dog create() { // Kiểu cụ thể hơn: hợp lệ từ Java 5.
        return new Dog();
    }
}
```

`@Override` giúp trình biên dịch kiểm tra rằng phương thức thực sự ghi đè một phương thức hợp lệ. Đây là cách viết nên áp dụng khi thiết kế API hiện đại.

### Vì sao gọi là “đồng biến”?

Khi kiểu đối tượng chuyên biệt hơn từ `AnimalFactory` sang `DogFactory`, kiểu dữ liệu trả về cũng có thể chuyên biệt hơn từ `Animal` sang `Dog`. Hai quan hệ biến đổi **cùng chiều theo quan hệ kiểu con**:

```text
DogFactory  <:  AnimalFactory
Dog         <:  Animal
```

Ký hiệu `<:` trong sơ đồ có nghĩa “là kiểu con của”. Đây là mô tả quan hệ kiểu, không phải cú pháp Java.

## 2. Ví dụ Java hoàn chỉnh: factory trả về sản phẩm chuyên biệt

Đoạn sau có thể lưu thành `CovariantReturnDemo.java` và chạy với JDK hiện đại; các thành phần cốt lõi sử dụng cú pháp có từ Java 5.

```java
interface Report {
    String render();
}

final class TextReport implements Report {
    @Override
    public String render() {
        return "Plain text report";
    }
}

final class PdfReport implements Report {
    @Override
    public String render() {
        return "PDF report";
    }

    public int pageCount() {
        return 3;
    }
}

class ReportFactory {
    public Report create() {
        return new TextReport();
    }
}

class PdfReportFactory extends ReportFactory {
    @Override
    public PdfReport create() {
        return new PdfReport();
    }
}

public class CovariantReturnDemo {
    public static void main(String[] args) {
        PdfReportFactory concrete = new PdfReportFactory();
        PdfReport pdf = concrete.create();
        System.out.println(pdf.pageCount()); // 3

        ReportFactory general = concrete;
        Report report = general.create();
        System.out.println(report.render()); // PDF report

        System.out.println(report instanceof PdfReport); // true
    }
}
```

Giải thích:

1. `ReportFactory.create()` trả về `Report` để mọi dạng báo cáo đều có thể sử dụng qua một hợp đồng thống nhất.
2. `PdfReportFactory.create()` trả về `PdfReport`, là kiểu thực thi `Report`. Đây là kiểu trả về **cụ thể hơn** và hợp lệ khi override.
3. Với biến `concrete` có kiểu tĩnh `PdfReportFactory`, lời gọi `concrete.create()` có **kiểu kết quả tại compile time là `PdfReport`**. Vì thế có thể gọi ngay `pageCount()` mà không cần cast.
4. Với biến `general` có kiểu tĩnh `ReportFactory`, lời gọi `general.create()` có **kiểu kết quả tại compile time là `Report`**. Tại runtime vẫn chạy phiên bản ghi đè trong `PdfReportFactory` và trả về một `PdfReport`.

Điểm cốt lõi là **kiểu kết quả mà trình biên dịch nhìn thấy** phụ thuộc vào kiểu tĩnh của biểu thức nhận, còn **phần triển khai được chạy** phụ thuộc vào đối tượng thực khi gọi phương thức instance có ghi đè.

## 3. Compile time và runtime nhìn phương thức như thế nào?

Giả sử vẫn sử dụng các lớp `ReportFactory` và `PdfReportFactory` ở phần trước:

```java
PdfReportFactory pdfFactory = new PdfReportFactory();
PdfReport pdf = pdfFactory.create(); // Kiểu tĩnh của kết quả: PdfReport.

ReportFactory factory = pdfFactory;
Report report = factory.create();    // Kiểu tĩnh của kết quả: Report.
```

Cả hai lời gọi đều chạy phương thức `PdfReportFactory.create()` trong ví dụ, nhưng khả năng dùng kết quả trực tiếp không giống nhau:

```java
pdf.pageCount(); // Hợp lệ vì pdf là PdfReport.

// report.pageCount(); // LỖI BIÊN DỊCH:
// Report không khai báo pageCount().
```

Nếu chắc chắn kết quả thật sự là `PdfReport`, mã có thể kiểm tra kiểu rồi ép kiểu:

```java
if (report instanceof PdfReport) {
    PdfReport actualPdf = (PdfReport) report;
    System.out.println(actualPdf.pageCount());
}
```

Nhưng lợi ích của kiểu trả về đồng biến là **giảm nhu cầu ép kiểu ở mã đã biết chính xác loại factory**. Khi mã chỉ làm việc qua `ReportFactory`, nó nên ưu tiên các hành vi công khai trong hợp đồng `Report`.

| Biến nhận | Kiểu tĩnh của biến | Phương thức được chạy trong ví dụ | Kiểu kết quả compiler sử dụng |
| --- | --- | --- | --- |
| `pdfFactory` | `PdfReportFactory` | `PdfReportFactory.create()` | `PdfReport` |
| `factory` | `ReportFactory` | `PdfReportFactory.create()` | `Report` |

**Không nhầm lẫn**: Java không chọn overload dựa trên kiểu biến nhận kết quả. Ở ví dụ này chỉ có **một chữ ký phương thức instance được override**; đối tượng runtime quyết định bản triển khai. Overload là một cơ chế khác, xem phần 5.

## 4. Phương thức override phải tuân thủ điều kiện nào?

Kiểu trả về cụ thể hơn là một thay đổi được cho phép, nhưng phương thức lớp con vẫn phải phù hợp với hợp đồng override.

| Yếu tố | Quy tắc cần nhớ |
| --- | --- |
| **Tên phương thức** | Giữ cùng tên |
| **Danh sách tham số** | Giữ chữ ký phù hợp để override; không được tự ý thêm hoặc đổi kiểu tham số rồi gọi đó là override |
| **Kiểu trả về tham chiếu** | Cùng kiểu hoặc kiểu con/kiểu thay thế hợp lệ |
| **Mức truy cập** | Không được thu hẹp quyền truy cập so với phương thức bị override |
| **Phương thức `final`** | Không thể override |
| **Phương thức `static`** | Có cơ chế che khuất (hiding), không có dynamic dispatch theo override |
| **Phương thức `private`** | Không được override như một phương thức kế thừa thông thường |
| **Ngoại lệ checked** | Phương thức override không được mở rộng tùy ý tập ngoại lệ checked đã khai báo |

Ví dụ về tăng phạm vi truy cập hợp lệ:

```java
class BaseBuilder {
    protected Report build() {
        return new TextReport();
    }
}

class PdfBuilder extends BaseBuilder {
    @Override
    public PdfReport build() { // public rộng hơn protected; PdfReport cụ thể hơn.
        return new PdfReport();
    }
}
```

Trong cùng một ghi đè, Java cho phép đồng thời **nới rộng mức truy cập** và **hẹp kiểu trả về**, miễn mọi ràng buộc còn lại đều đúng.

### Trả về `null` có còn hợp lệ?

Có. Kiểu trả về `PdfReport` không bảo đảm giá trị khác `null`:

```java
class OptionalPdfFactory extends ReportFactory {
    @Override
    public PdfReport create() {
        return null; // Hợp lệ về mặt kiểu, nhưng hợp đồng API cần xác định.
    }
}
```

Nếu người gọi kỳ vọng luôn có báo cáo, cách làm này có thể gây `NullPointerException` ở nơi sử dụng. Covariant return types chỉ giải quyết **tính tương thích kiểu trả về**, không tự giải quyết hợp đồng non-null hay tính đúng đắn nghiệp vụ.

## 5. Phân biệt override, overload và phương thức static

### 5.1. Chỉ đổi kiểu trả về không tạo overload mới

Hai phương thức trong cùng một lớp không thể chỉ khác nhau ở kiểu trả về:

```java
// KHÔNG hợp lệ:
// class InvalidFactory {
//     Report create() { return new TextReport(); }
//     PdfReport create() { return new PdfReport(); }
// }
```

Cùng tên và cùng danh sách tham số khiến hai khai báo có chữ ký trùng nhau. Java không dùng kiểu biến nhận kết quả để phân biệt chúng.

### 5.2. Đổi tham số sẽ tạo overload, không còn là override

```java
class GeneralFactory {
    Report create() {
        return new TextReport();
    }
}

class SpecialFactory extends GeneralFactory {
    PdfReport create(String format) {
        return new PdfReport();
    }
}
```

`SpecialFactory.create(String)` là một **overload mới**. Nó không ghi đè `GeneralFactory.create()` vì có thêm tham số `String`:

```java
SpecialFactory factory = new SpecialFactory();

Report ordinary = factory.create();     // Phương thức thừa kế từ lớp cha.
PdfReport special = factory.create("pdf"); // Phương thức riêng của lớp con.
```

Nếu thêm `@Override` lên `create(String)`, trình biên dịch sẽ phát hiện rằng phương thức không override và báo lỗi. Đây là một lợi ích thiết thực của `@Override`.

### 5.3. Static method hiding khác với overriding

```java
class GeneralVersion {
    static String label() {
        return "general";
    }
}

class SpecializedVersion extends GeneralVersion {
    static String label() {
        return "special";
    }
}
```

Các phương thức `static` được chọn theo **kiểu tĩnh hoặc tên lớp tại vị trí gọi**:

```java
GeneralVersion a = new SpecializedVersion();
System.out.println(a.label());                  // general
System.out.println(SpecializedVersion.label()); // special
```

Trong code thật, nên gọi phương thức static qua **tên lớp** để rõ nghĩa. Không dùng ví dụ hiding để suy luận về cách dispatch của phương thức instance có kiểu trả về đồng biến.

## 6. Ghi đè phương thức từ interface và abstract class

Không chỉ lớp cha cụ thể: phương thức được khai báo trong interface hoặc abstract class cũng có thể được triển khai với kiểu trả về cụ thể hơn.

### 6.1. Triển khai interface

```java
interface ReportProvider {
    Report generate();
}

final class PdfProvider implements ReportProvider {
    @Override
    public PdfReport generate() {
        return new PdfReport();
    }
}
```

`PdfProvider` thỏa mãn hợp đồng `ReportProvider` vì `PdfReport` là một `Report`.

```java
PdfProvider concrete = new PdfProvider();
PdfReport pdf = concrete.generate();

ReportProvider provider = concrete;
Report general = provider.generate();
```

Với biến interface, kết quả được nhìn dưới kiểu `Report`; với biến triển khai, kết quả được nhìn dưới kiểu `PdfReport`.

### 6.2. Ghi đè phương thức abstract

```java
abstract class AbstractReportCreator {
    public abstract Report create();
}

final class ConcretePdfCreator extends AbstractReportCreator {
    @Override
    public PdfReport create() {
        return new PdfReport();
    }
}
```

Đây là trường hợp rất phù hợp với covariant return types: lớp trừu tượng định nghĩa **hợp đồng tổng quát**, còn lớp con vừa hiện thực hành vi, vừa công bố kiểu trả về hữu ích hơn.

### 6.3. Nhiều interface có kiểu trả về tương thích

```java
interface GeneralName {
    CharSequence name();
}

interface SpecificName {
    String name();
}

final class NamedService implements GeneralName, SpecificName {
    @Override
    public String name() {
        return "order-service";
    }
}
```

`String` triển khai `CharSequence`, nên một phương thức `String name()` có thể thỏa mãn đồng thời cả hai hợp đồng. Nếu hai interface yêu cầu **hai kiểu trả về tham chiếu không tương thích**, chỉ cùng tên và tham số sẽ không đủ để triển khai cả hai bằng một phương thức hợp lệ.

## 7. Primitive và `void` không có quy tắc đồng biến tương tự

Kiểu trả về đồng biến áp dụng cho **kiểu tham chiếu**. Các kiểu nguyên thủy (`int`, `long`, `double`...) không có quan hệ kiểu con, dù Java cho phép widening primitive khi gán hoặc truyền đối số.

Ví dụ sai:

```java
class IntCounter {
    int count() {
        return 10;
    }
}

// Không hợp lệ:
// class LongCounter extends IntCounter {
//     @Override
//     long count() {
//         return 10L;
//     }
// }
```

`int` có thể được chuyển thành `long` trong phép gán:

```java
int count = 10;
long widened = count; // Hợp lệ.
```

Nhưng điều đó không làm `long count()` trở thành một override hợp lệ của `int count()`. Hai kiểu trả về primitive của phương thức ghi đè phải **giống nhau**; phương thức trả về `void` cũng không thể ghi đè bằng phương thức trả về giá trị hay ngược lại.

Tương tự, unboxing/boxing không biến một kiểu primitive thành kiểu con của wrapper:

```java
class NumberSupplier {
    Number get() {
        return Integer.valueOf(10);
    }
}

class IntegerSupplier extends NumberSupplier {
    @Override
    Integer get() { // Hợp lệ: Integer extends Number.
        return Integer.valueOf(10);
    }
}

// Không hợp lệ nếu đổi kiểu trả về thành int:
// @Override int get() { return 10; }
```

`Integer` là kiểu tham chiếu con của `Number`; `int` là kiểu nguyên thủy, **không** có quan hệ kế thừa với `Number`.

## 8. Covariant returns và generics: chú ý tính bất biến

Generics được giới thiệu trong Java 5 cùng thời với covariant returns. Hai tính năng cùng hoạt động trong hệ thống kiểu, nhưng **generic type arguments thường là bất biến (invariant)**.

Cho:

```java
class Animal { }
class Dog extends Animal { }
```

Mặc dù `Dog` là kiểu con của `Animal`, `List<Dog>` **không phải** kiểu con của `List<Animal>`. Vì vậy, kiểu trả về dưới đây **không được xem là đồng biến**:

```java
import java.util.List;

class AnimalDirectory {
    public List<Animal> members() {
        return java.util.Collections.emptyList();
    }
}

// KHÔNG hợp lệ:
// class DogDirectory extends AnimalDirectory {
//     @Override
//     public List<Dog> members() { ... }
// }
```

Nếu `List<Dog>` được thay thế tự do cho `List<Animal>`, nơi khác có thể tưởng rằng được phép thêm một `Cat` vào danh sách vốn chỉ chứa `Dog`. Tính bất biến của generic type arguments ngăn những tình huống không an toàn như vậy.

### Cách thiết kế hợp đồng tổng quát với wildcard

Khi API **chỉ cần đọc các phần tử như `Animal`**, có thể sử dụng một kiểu trả về phù hợp hơn:

```java
import java.util.Collection;
import java.util.Collections;
import java.util.List;

class AnimalDirectory {
    public Collection<? extends Animal> members() {
        return Collections.emptyList();
    }
}

class DogDirectory extends AnimalDirectory {
    @Override
    public List<Dog> members() {
        return Collections.singletonList(new Dog());
    }
}
```

Trong trường hợp này, `List<Dog>` là kiểu con của `Collection<? extends Animal>` nên override hợp lệ. Mã qua kiểu `AnimalDirectory` có thể lặp và đọc mỗi phần tử như `Animal`, nhưng không thể tùy ý thêm một `Animal` mới vào collection được mô tả bằng wildcard `? extends Animal`.

**Không tự động đổi mọi API sang wildcard** chỉ để tạo covariant return. Chọn kiểu trả về dựa trên các thao tác thực sự muốn cho phép. Nếu hợp đồng của lớp cha yêu cầu một `List<Animal>` có thể thêm các loài động vật bất kỳ, lớp con không thể âm thầm thu hẹp nó thành danh sách chỉ chứa `Dog`.

### Generics ở interface cũng có thể cho kiểu cụ thể

```java
interface Repository<T> {
    T load(long id);
}

final class DogRepository implements Repository<Dog> {
    @Override
    public Dog load(long id) {
        return new Dog();
    }
}
```

Ở đây, việc thay `T` bằng `Dog` qua tham số kiểu khiến `DogRepository` cung cấp API trả `Dog`. Đây là một cách hiện đại khác để thiết kế hợp đồng có kiểu cụ thể, thường dùng cùng covariant returns trong hệ phân cấp lớp/interface.

## 9. JVM thực thi covariant return: bridge methods

Một chi tiết triển khai quan trọng là **chữ ký phương thức mà JVM sử dụng có phần mô tả kiểu trả về**. Ở mã nguồn Java, hai phương thức ghi đè có thể trả hai kiểu tham chiếu khác nhau, nhưng tại cấp bytecode, phần mô tả phương thức không hoàn toàn trùng nhau.

Để bảo toàn cơ chế dispatch đa hình và tương thích với mã đã biên dịch, trình biên dịch Java có thể sinh **bridge method** trong lớp con.

Ví dụ với:

```java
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

Khi biên dịch, lớp `DogFactory` có thể có cả phương thức thực sự trả `Dog` lẫn một phương thức **bridge** tương ứng với descriptor trả `Animal`. Bridge chuyển tiếp lời gọi tới bản triển khai cụ thể, để các lời gọi qua `AnimalFactory` vẫn chọn đúng hành vi của `DogFactory`.

```text
Lời gọi được biên dịch qua AnimalFactory.create(): Animal
                        |
                        v
             bridge trong DogFactory (do compiler tạo)
                        |
                        v
               DogFactory.create(): Dog
                        |
                        v
                   đối tượng Dog
```

Đây là cơ chế của trình biên dịch/JVM; **lập trình viên không cần và không nên tự viết bridge method**. Trong trường hợp có bridge, Java reflection có thể nhìn thấy các phương thức bổ sung:

```java
import java.lang.reflect.Method;

for (Method method : DogFactory.class.getDeclaredMethods()) {
    if (method.isBridge()) {
        System.out.println("Bridge: " + method.getName());
    }
}
```

`Method.isBridge()` giúp phân biệt phương thức bridge do compiler tạo với API do lập trình viên khai báo. Các framework dùng reflection nên chú ý tới bridge/synthetic methods để tránh xử lý trùng một hành vi.

**Tương thích:** việc đổi kiểu trả về giữa các API công khai có thể ảnh hưởng đến mã nguồn hoặc nhị phân trong nhiều hoàn cảnh. Bridge methods giúp thực thi override có covariant return đúng quy tắc, nhưng không có nghĩa mọi thay đổi chữ ký, thay kiểu generic hay đổi hợp đồng API đều tương thích ngược. Khi sửa thư viện đã phát hành, cần kiểm tra caller và hợp đồng hiện có.

## 10. Thiết kế API: khi nào nên dùng kiểu trả về cụ thể hơn?

| Tình huống | Thiết kế được cân nhắc | Lợi ích |
| --- | --- | --- |
| Factory tổng quát tạo nhiều loại `Report` | Lớp cha trả `Report`, factory chuyên biệt trả `PdfReport` | Caller cụ thể không phải cast |
| Interface có một kết quả chuyên biệt ở implementation | Interface trả kiểu hợp đồng; implementation trả subtype | Giữ đa hình và cung cấp API giàu thông tin |
| Abstract creator trong thư viện | Subclass trả đối tượng con của kiểu sản phẩm chung | Biểu diễn kết quả sát với triển khai |
| Danh sách chỉ đọc các subtype | Kiểu cha cân nhắc `Collection<? extends Base>` | Cho phép override với `List<Child>` hợp lệ |
| Mã chỉ cần hợp đồng tổng quát | Dùng kiểu trả về giao diện ở biến nhận | Giảm phụ thuộc vào lớp triển khai cụ thể |

### Khi nào không nên thu hẹp kiểu trả về?

Không phải chỗ nào cũng cần trả về kiểu chuyên biệt. Giả sử một API muốn người dùng lập trình dựa trên `Report` mà không phụ thuộc cách tạo PDF:

```java
ReportFactory factory = obtainFactoryFromConfiguration();
Report report = factory.create();
```

Ở đây, API của `ReportFactory` trả `Report` là hợp lý. Việc lớp con được phép trả `PdfReport` không yêu cầu caller ép kiểu hoặc xử lý mọi implementation theo lớp cụ thể. Chỉ nên tận dụng kiểu trả về hẹp khi người gọi **thật sự biết** và cần khả năng của kiểu con.

Nếu thay đổi kiểu trả về khiến mã ngoài thư viện lệ thuộc chặt vào một lớp triển khai, cân nhắc giữ hợp đồng trừu tượng ở ranh giới công khai và cung cấp API chuyên biệt ở nơi cần thiết.

### Tính thay thế và hợp đồng nghiệp vụ

Việc override biên dịch thành công chưa đủ bảo đảm phương thức làm đúng nghiệp vụ. `PdfReportFactory.create()` vẫn phải giữ các cam kết cơ bản của `ReportFactory.create()`, chẳng hạn dữ liệu hợp lệ, xử lý lỗi và điều kiện trả về. Covariant returns cho phép tăng **độ cụ thể của kiểu**, không cho phép tự ý phá vỡ điều kiện mà caller của lớp cha đang dựa vào.

Ví dụ nếu `ReportFactory.create()` có hợp đồng “không bao giờ trả `null`”, một override khai báo `PdfReport` nhưng trả `null` vẫn làm sai hợp đồng dù Java cho biên dịch.

## 11. Lỗi thường gặp

| Nhầm lẫn | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| Nghĩ mọi kiểu trả về khác đều được override | Chỉ cùng kiểu hoặc kiểu tham chiếu thay thế hợp lệ | Kiểm tra quan hệ kiểu con |
| Nghĩ đổi tham số vẫn là override | Đổi danh sách tham số thường tạo overload | Dùng `@Override` để compiler phát hiện |
| Nghĩ `int` có thể đổi thành `long` khi override | Widening primitive không phải quan hệ kiểu con | Giữ nguyên kiểu primitive trả về |
| Nghĩ `List<Dog>` là subtype của `List<Animal>` | Generic type arguments thường bất biến | Xem xét wildcard/cấu trúc API phù hợp |
| Tưởng biến kiểu cha có thể gọi phương thức riêng của subtype | Kiểu kết quả tại compile time vẫn theo khai báo của lớp cha | Dùng biến có kiểu cụ thể khi hợp đồng cho phép |
| Nghĩ method static override như instance method | Static hiding không dùng runtime dispatch | Gọi static method qua tên lớp |
| Nghĩ return type cụ thể hơn tự bảo đảm không null | `null` vẫn hợp lệ với kiểu tham chiếu | Xác định và kiểm tra hợp đồng non-null |
| Tưởng bridge là một API phải tự triển khai | Compiler tạo bridge khi cần | Không thêm bridge thủ công, cẩn trọng khi quét reflection |

## 12. Bài tập thực hành

### Bài 1 — Kiểu trả về nào hợp lệ?

Cho:

```java
class Vehicle { }
class Car extends Vehicle { }
class Bike extends Vehicle { }

class VehicleFactory {
    Vehicle create() {
        return new Vehicle();
    }
}
```

Hãy đánh giá các override sau (được xét **riêng từng trường hợp**):

```java
// A. @Override Car create() { return new Car(); }
// B. @Override Vehicle create() { return new Car(); }
// C. @Override Object create() { return new Object(); }
// D. @Override int create() { return 1; }
// E. @Override Bike create() { return new Bike(); }
```

**Đáp án:** A, B và E hợp lệ: `Car` và `Bike` đều là subtype của `Vehicle`, còn B giữ nguyên kiểu trả về. C không hợp lệ vì `Object` tổng quát hơn `Vehicle`; D không hợp lệ vì `int` không phải kiểu tham chiếu con của `Vehicle`.

### Bài 2 — Kiểu tĩnh và phương thức runtime

Giả sử dùng các lớp `ReportFactory` và `PdfReportFactory` từ phần 2:

```java
ReportFactory factory = new PdfReportFactory();
Report report = factory.create();
System.out.println(report.render());
```

Hỏi: phương thức `create()` của lớp nào chạy? Compiler xem giá trị trả về là kiểu gì? Có thể gọi trực tiếp `report.pageCount()` không?

**Đáp án:** mã của `PdfReportFactory.create()` chạy; compiler nhìn kết quả là `Report` vì biến nhận có kiểu `ReportFactory`; không thể gọi trực tiếp `pageCount()` qua biến `Report`. Có thể dùng kiểu factory cụ thể hoặc kiểm tra và cast đối tượng nếu nghiệp vụ thực sự cần.

### Bài 3 — Generic nào được phép?

Cho `Dog extends Animal` và hai kiểu trả về:

```java
// (1) Lớp cha: List<Animal> findAll()
//     Lớp con: List<Dog> findAll()

// (2) Lớp cha: Collection<? extends Animal> findAll()
//     Lớp con: List<Dog> findAll()
```

**Đáp án:** (1) không hợp lệ vì `List<Dog>` không phải subtype của `List<Animal>`; (2) hợp lệ vì `List<Dog>` phù hợp với `Collection<? extends Animal>`.

### Bài 4 — Nhận diện overload

```java
class Base {
    Number calculate() {
        return Integer.valueOf(1);
    }
}

class Derived extends Base {
    Integer calculate(String mode) {
        return Integer.valueOf(2);
    }
}
```

Hỏi: `Derived.calculate(String)` có override `Base.calculate()` không? Làm thế nào để tạo một override có covariant return?

**Đáp án:** không, đây là overload vì khác danh sách tham số. Muốn override, khai báo `@Override Integer calculate()` trong `Derived`, giữ đúng danh sách tham số rỗng. `Integer` là subtype của `Number` nên hợp lệ.

## Ghi nhớ

- Covariant return types cho phép phương thức **override** trả về **kiểu tham chiếu cụ thể hơn** kiểu trả về của phương thức cha; tính năng có từ Java 5 và vẫn thiết thực.
- **Kiểu tĩnh** của biến nhận quyết định kiểu kết quả mà compiler nhìn thấy; **đối tượng runtime** quyết định triển khai instance method được chạy.
- Quy tắc đồng biến áp dụng khi ghi đè lớp hoặc triển khai interface, nhưng không biến primitive widening thành subtype hay biến `List<Dog>` thành subtype của `List<Animal>`.
- `@Override` giúp phát hiện sai chữ ký; kiểu trả về không thể tự tạo một overload mới.
- Trình biên dịch có thể tạo **bridge method** để bảo đảm dispatch ở bytecode; không cần tự viết bridge.
- Dùng kiểu trả về chuyên biệt khi nó giúp caller cụ thể tránh cast, đồng thời giữ hợp đồng tổng quát và các cam kết nghiệp vụ của API.
