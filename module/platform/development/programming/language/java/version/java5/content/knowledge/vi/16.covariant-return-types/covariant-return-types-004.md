# Kiểu tĩnh và kiểu thực tế tại nơi gọi phương thức

## 1. Vì sao kiểu trả về đồng biến dễ gây nhầm lẫn?

**Kiểu trả về đồng biến** (*covariant return type*) cho phép một phương thức khi **override** trả về kiểu tham chiếu cụ thể hơn kiểu trả về của phương thức ở lớp cha hoặc interface. Tính năng này có từ Java 5 và vẫn quan trọng khi thiết kế các API hướng đối tượng trong Java hiện đại.

Điểm dễ nhầm là: **phương thức nào thực sự chạy** và **trình biên dịch xem kết quả lời gọi thuộc kiểu nào** là hai câu hỏi khác nhau.

```java
class Document {}

class PdfDocument extends Document {
    void sign() {
        System.out.println("Sign PDF");
    }
}

class DocumentFactory {
    Document create() {
        return new Document();
    }
}

class PdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return new PdfDocument();
    }
}
```

Xét lời gọi:

```java
DocumentFactory factory = new PdfFactory();
Document value = factory.create(); // biên dịch được

// PdfDocument pdf = factory.create(); // lỗi biên dịch
// factory.create().sign();            // lỗi biên dịch
```

Dù đối tượng `factory` thực sự là `PdfFactory` và phương thức được thực thi là `PdfFactory.create()`, biểu thức `factory.create()` vẫn có **kiểu tĩnh `Document`**. Trình biên dịch không dùng kiểu runtime của đối tượng để thay đổi kết quả kiểm tra kiểu ở dòng gọi.

Sau bài học, bạn sẽ:

- Phân biệt kiểu tĩnh của biến nhận (*receiver*), kiểu thực tế của đối tượng nhận, kiểu tĩnh của biểu thức kết quả và kiểu thực tế của đối tượng được trả về.
- Giải thích sự phối hợp giữa **chọn phương thức tại thời điểm biên dịch** và **dynamic dispatch tại thời điểm chạy**.
- Nhận biết khi nào kiểu trả về đồng biến giúp gọi phương thức cụ thể hơn mà không cần ép kiểu.
- Dự đoán lỗi biên dịch, `ClassCastException` và hành vi của overload, `var`, reflection.
- Áp dụng đúng quy tắc override trong API hiện đại, kể cả với interface và generics.

## 2. Bốn khái niệm cần phân biệt

Với biểu thức `factory.create()`, cần trả lời **bốn câu hỏi**:

| Khái niệm | Được xác định khi nào? | Ví dụ |
| --- | --- | --- |
| **Kiểu tĩnh của receiver** | Khi biên dịch, dựa vào kiểu của biểu thức trước dấu chấm | `factory` khai báo là `DocumentFactory` |
| **Kiểu thực tế của receiver** | Khi chạy, dựa vào đối tượng đang được tham chiếu | `new PdfFactory()` |
| **Kiểu tĩnh của kết quả lời gọi** | Khi biên dịch, từ khai báo phương thức được xác định trong ngữ cảnh kiểu tĩnh | `factory.create()` có kiểu `Document` |
| **Kiểu thực tế của đối tượng trả về** | Khi chạy, dựa vào đối tượng mà phương thức được thực thi trả về | Một đối tượng `PdfDocument` |

Mối quan hệ có thể hình dung:

```text
DocumentFactory factory = new PdfFactory();
                |                 |
         kiểu tĩnh receiver    kiểu runtime receiver
                |                 |
  Biên dịch: DocumentFactory.create(): Document
                                  |
       Runtime: PdfFactory.create(): PdfDocument
                                  |
      Kết quả thực tế: đối tượng PdfDocument
      Kiểu tĩnh của factory.create(): Document
```

**Kiểu tĩnh** quyết định những thao tác mà Java chấp nhận trong mã nguồn. **Kiểu runtime** giúp lựa chọn phần triển khai override và xác định đối tượng thực sự đang tồn tại. Đối tượng được trả về cũng có thể là một kiểu con sâu hơn nữa, miễn thỏa hợp đồng kiểu trả về.

### 2.1. Kiểu tĩnh không thay đổi khi gán đối tượng lớp con

```java
DocumentFactory factory = new PdfFactory();
```

Phép gán hợp lệ vì `PdfFactory` là kiểu con của `DocumentFactory`. Tuy nhiên, biến `factory` vẫn có kiểu khai báo `DocumentFactory`. Java không thay kiểu biến thành `PdfFactory` chỉ vì ta vừa gán một đối tượng cụ thể.

Tương tự, phép ép kiểu khi dùng đúng điều kiện có thể thay đổi **kiểu tĩnh của biểu thức**, nhưng không biến đổi bản chất của đối tượng đang tồn tại.

## 3. Ví dụ hoàn chỉnh: cùng một đối tượng, hai kiểu nhìn thấy

Tạo tệp `CovariantReturnDemo.java` (các lớp phụ được viết lồng để có thể chạy từ một tệp):

```java
public class CovariantReturnDemo {

    static class Document {
        String format() {
            return "generic";
        }
    }

    static final class PdfDocument extends Document {
        @Override
        String format() {
            return "pdf";
        }

        String sign() {
            return "PDF signed";
        }
    }

    static class DocumentFactory {
        Document create() {
            return new Document();
        }
    }

    static final class PdfFactory extends DocumentFactory {
        @Override
        PdfDocument create() {
            return new PdfDocument();
        }
    }

    public static void main(String[] args) {
        DocumentFactory general = new PdfFactory();
        Document first = general.create();

        System.out.println(first.format()); // pdf
        System.out.println(first.getClass().getSimpleName()); // PdfDocument

        PdfFactory specific = new PdfFactory();
        PdfDocument second = specific.create();
        System.out.println(second.sign()); // PDF signed

        // PdfDocument invalid = general.create(); // không biên dịch
        // general.create().sign();                // không biên dịch
    }
}
```

**Vì sao `first.format()` in `pdf`?**

1. Ở `general.create()`, kiểu tĩnh của `general` là `DocumentFactory`; trình biên dịch xem biểu thức này trả về `Document`.
2. Tại runtime, `general` trỏ đến `PdfFactory`, nên dynamic dispatch chạy `PdfFactory.create()`; kết quả là một `PdfDocument`.
3. Giá trị đó được lưu trong biến `first` có kiểu tĩnh `Document`.
4. Khi gọi `first.format()`, trình biên dịch biết `Document` có phương thức `format()`. Tại runtime, đối tượng thực sự là `PdfDocument`, nên phiên bản override `PdfDocument.format()` chạy.

**Vì sao `first.sign()` không biên dịch?** Vì kiểu tĩnh `Document` không khai báo `sign()`. Việc đối tượng thực là `PdfDocument` không tự mở rộng tập phương thức mà trình biên dịch cho phép gọi.

### 3.1. Bảng kết quả tại nơi gọi

| Biểu thức | Kiểu tĩnh của receiver | Phương thức chạy | Kiểu tĩnh kết quả | Kiểu đối tượng kết quả trong ví dụ |
| --- | --- | --- | --- | --- |
| `general.create()` | `DocumentFactory` | `PdfFactory.create()` | `Document` | `PdfDocument` |
| `specific.create()` | `PdfFactory` | `PdfFactory.create()` | `PdfDocument` | `PdfDocument` |
| `new DocumentFactory().create()` | `DocumentFactory` | `DocumentFactory.create()` | `Document` | `Document` |
| `((PdfFactory) general).create()` | `PdfFactory` | `PdfFactory.create()` | `PdfDocument` | `PdfDocument` |

Hàng cuối chỉ đúng tại runtime khi `general` thực sự tham chiếu một đối tượng có thể ép sang `PdfFactory`. Nếu không, phép ép kiểu sẽ ném `ClassCastException` **trước** khi gọi phương thức.

## 4. Trình biên dịch xác định kiểu của lời gọi như thế nào?

Với một lời gọi phương thức instance, Java phân tích ở thời điểm biên dịch:

1. **Kiểu của biểu thức receiver** và phạm vi thành viên có thể truy cập.
2. Tên phương thức, số lượng và kiểu các đối số để tìm phương thức áp dụng được.
3. Nếu có nhiều phương thức overload, chọn phương thức phù hợp nhất theo quy tắc của ngôn ngữ.
4. **Kiểu của biểu thức lời gọi**, dựa trên kiểu trả về của phương thức được chọn, cùng các quy tắc generic/type inference nếu có.

Ở runtime, với phương thức instance có thể override, Java xác định **phần triển khai** dựa vào lớp thực tế của receiver. Dynamic dispatch không thay lại kiểu tĩnh mà compiler đã kiểm tra.

```text
                  BIÊN DỊCH
   receiver expression: DocumentFactory
                 |
      chọn create(): Document
                 |
   kết quả biểu thức có kiểu Document

                   RUNTIME
   receiver thực tế: PdfFactory
                 |
       gọi PdfFactory.create()
                 |
       trả đối tượng PdfDocument
```

Khi nói “phương thức được chọn”, cần phân biệt **khai báo dùng để kiểm tra kiểu khi biên dịch** và **phần triển khai được dispatch khi chạy**. Với các phương thức generic hoặc overload phức tạp, compiler có thêm bước suy luận kiểu, nhưng nguyên tắc phân biệt hai giai đoạn vẫn giữ nguyên.

### 4.1. Kiểu kết quả không được suy ra từ phép gán bên trái

```java
DocumentFactory general = new PdfFactory();
Document value = general.create(); // hợp lệ

// PdfDocument value2 = general.create(); // không biên dịch
```

Việc biến nhận có kiểu `PdfDocument` **không khiến lời gọi** `general.create()` tự chuyển thành phiên bản có kiểu tĩnh `PdfDocument`. Để sử dụng trực tiếp kết quả kiểu con, caller cần một receiver có kiểu tĩnh phù hợp hoặc một phép kiểm tra/ép kiểu có cơ sở.

## 5. Quy tắc của covariant return khi override

Trong Java 5 trở đi, khi phương thức ở lớp con override phương thức ở lớp cha, kiểu trả về dạng **tham chiếu** có thể được thu hẹp về một kiểu con hợp lệ (*return-type-substitutable*).

```java
class Animal {}
class Dog extends Animal {}

class AnimalShelter {
    public Animal adopt() {
        return new Animal();
    }
}

class DogShelter extends AnimalShelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

`DogShelter.adopt()` hợp lệ vì `Dog` là kiểu con của `Animal`. Đối tượng `DogShelter` vẫn có thể được dùng qua tham chiếu `AnimalShelter` mà không phá vỡ hợp đồng “trả về một `Animal`”.

Một số quy tắc cần nhớ:

| Trường hợp | Có hợp lệ khi override? | Lý do |
| --- | --- | --- |
| `Animal adopt()` → `Dog adopt()` | Có | Kiểu trả về tham chiếu được thu hẹp |
| `Object name()` → `String name()` | Có | `String` là kiểu con của `Object` |
| `Number value()` → `Integer value()` | Có | `Integer` là kiểu con của `Number` |
| `int count()` → `long count()` | Không | Với primitive, kiểu trả về phải giống nhau; widening không áp dụng cho override |
| `void reset()` → `boolean reset()` | Không | `void` không đổi thành kiểu có giá trị |
| `Dog adopt()` → `Animal adopt()` | Không, nếu đó là override | Mở rộng kiểu trả về làm yếu đi hợp đồng của phương thức bị override |

Phương thức override còn phải tuân thủ quy tắc khác: đúng chữ ký, quyền truy cập không bị thu hẹp, không mở rộng các checked exception bị cấm, và phương thức cha phải thực sự cho phép override. `@Override` giúp compiler phát hiện nhiều lỗi khai báo.

**Không thể overload chỉ bằng kiểu trả về.** Trong cùng một lớp, hai phương thức có cùng tên và danh sách tham số nhưng chỉ khác kiểu trả về không tạo thành hai overload hợp lệ:

```java
// class InvalidFactory {
//     Document create() { return new Document(); }
//     PdfDocument create() { return new PdfDocument(); }
//     // Lỗi: hai phương thức có cùng signature
// }
```

Covariant return thuộc **override giữa các kiểu có quan hệ kế thừa/triển khai**, không phải cách khai báo hai overload.

## 6. Overload dùng kiểu tĩnh; override dùng kiểu runtime

Overload và override có thể xuất hiện cùng lúc, nhưng chúng có vai trò khác nhau:

```java
static String inspect(Document value) {
    return "Document overload";
}

static String inspect(PdfDocument value) {
    return "PdfDocument overload";
}

DocumentFactory general = new PdfFactory();
Document doc = general.create();

System.out.println(inspect(doc)); // Document overload
System.out.println(inspect((PdfDocument) doc)); // PdfDocument overload
```

Đây là ví dụ các phương thức `inspect` được khai báo trong cùng lớp bao quanh đoạn mã. `doc` có kiểu tĩnh `Document`, nên compiler chọn overload nhận `Document`. Khi ép kiểu biểu thức thành `PdfDocument`, compiler mới chọn overload nhận `PdfDocument`.

So sánh:

| Bài toán | Thời điểm quyết định | Cơ sở chính |
| --- | --- | --- |
| Chọn overload `inspect(Document)` hay `inspect(PdfDocument)` | Biên dịch | Kiểu tĩnh của đối số |
| Chọn implementation override của `create()` | Runtime | Kiểu thực tế của receiver |
| Xác định kiểu tĩnh của `general.create()` | Biên dịch | Kiểu phương thức nhìn thấy qua receiver `DocumentFactory` |
| Xác định lớp đối tượng được trả về | Runtime | Giá trị thực sự do thân phương thức trả về |

Đừng dự đoán overload theo `doc.getClass()`. Phương thức `getClass()` có thể cho biết lớp runtime của đối tượng, nhưng compiler đã quyết định overload từ kiểu tĩnh trước khi chương trình chạy.

### 6.1. Phương thức static không có dynamic dispatch kiểu instance

Phương thức `static` được **ẩn** (*method hiding*), không được override theo cơ chế instance dispatch:

```java
class BaseNames {
    static String label() { return "base"; }
}

class SpecializedNames extends BaseNames {
    static String label() { return "special"; }
}

System.out.println(BaseNames.label());        // base
System.out.println(SpecializedNames.label()); // special
```

Để làm rõ ý định, gọi static method qua tên lớp. Không dùng ví dụ method hiding để suy ra quy tắc của instance override; hai cơ chế phân giải khác nhau.

## 7. Sử dụng kiểu con tại nơi gọi một cách an toàn

Khi API trả về `Document` theo kiểu tĩnh nhưng chương trình cần thao tác chỉ có trên `PdfDocument`, có một số cách giải quyết.

### 7.1. Dùng receiver có kiểu tĩnh cụ thể

```java
PdfFactory factory = new PdfFactory();
PdfDocument pdf = factory.create();
pdf.sign();
```

Đây là lợi ích trực tiếp của covariant return: mã làm việc với `PdfFactory` có thể sử dụng kết quả cụ thể hơn mà không cần cast.

### 7.2. Kiểm tra kiểu trước khi thu hẹp

```java
DocumentFactory general = new PdfFactory();
Document document = general.create();

if (document instanceof PdfDocument pdf) {
    System.out.println(pdf.sign());
} else {
    System.out.println("Not a PDF");
}
```

Đây là **pattern matching for `instanceof`** (chính thức từ Java 16). Nếu dùng phiên bản Java cũ hơn, có thể viết `if (document instanceof PdfDocument) { PdfDocument pdf = (PdfDocument) document; ... }`.

Không nên cast chỉ vì thấy một loại implementation trong lúc phát triển:

```java
// Chỉ an toàn nếu kết quả thực là PdfDocument:
PdfDocument pdf = (PdfDocument) general.create();
```

Một implementation khác của `DocumentFactory` có thể trả về `Document` hoặc loại tài liệu khác. Khi đó, phép ép kiểu gây `ClassCastException`. Hãy dùng hợp đồng API thể hiện điều cần bảo đảm, hoặc kiểm tra kiểu trước khi dùng.

### 7.3. `null` không có lớp đối tượng để kiểm tra

Một phương thức khai báo trả về `PdfDocument` vẫn có thể trả `null` nếu hợp đồng không cấm:

```java
class NullablePdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return null; // hợp lệ về mặt kiểu tham chiếu
    }
}
```

Khi trả về `null`, không có đối tượng runtime thuộc kiểu `PdfDocument`. `create()` vẫn có kiểu tĩnh theo khai báo, nhưng gọi `sign()` trên kết quả null sẽ ném `NullPointerException`. Covariant return **không tự tạo bảo đảm non-null**.

## 8. `var` và kiểu suy luận ở phía caller

Từ Java 10, `var` cho phép suy luận kiểu biến cục bộ từ **kiểu tĩnh của biểu thức khởi tạo**, không dựa trên đối tượng runtime:

```java
DocumentFactory general = new PdfFactory();
var first = general.create(); // được suy luận là Document

PdfFactory specific = new PdfFactory();
var second = specific.create(); // được suy luận là PdfDocument

// first.sign(); // lỗi biên dịch: first có kiểu Document
second.sign();   // hợp lệ: second có kiểu PdfDocument
```

`var` không phải “kiểu động”; Java vẫn là ngôn ngữ kiểm tra kiểu tĩnh ở những trường hợp này. Ngay sau khi suy luận, biến có kiểu xác định cho việc kiểm tra những lời gọi tiếp theo.

Điều này hữu ích khi đọc code hiện đại: cần xem **kiểu của biểu thức khởi tạo**, không chỉ nhìn từ khóa `var` để đoán kiểu của biến.

## 9. Interface và API factory trong ứng dụng thực tế

Covariant return không giới hạn ở lớp cụ thể. Một lớp triển khai interface cũng có thể chọn kiểu trả về cụ thể hơn, miễn tuân thủ hợp đồng của interface.

```java
interface ExportResult {
    String location();
}

final class PdfExportResult implements ExportResult {
    private final String path;

    PdfExportResult(String path) {
        this.path = path;
    }

    @Override
    public String location() {
        return path;
    }

    public boolean hasPdfExtension() {
        return path.endsWith(".pdf");
    }
}

interface Exporter {
    ExportResult export(String name);
}

final class PdfExporter implements Exporter {
    @Override
    public PdfExportResult export(String name) {
        return new PdfExportResult(name + ".pdf");
    }
}
```

Khi dùng:

```java
Exporter generalExporter = new PdfExporter();
ExportResult generalResult = generalExporter.export("monthly");
System.out.println(generalResult.location()); // monthly.pdf

PdfExporter pdfExporter = new PdfExporter();
PdfExportResult pdfResult = pdfExporter.export("monthly");
System.out.println(pdfResult.hasPdfExtension()); // true

// generalExporter.export("monthly").hasPdfExtension(); // lỗi biên dịch
```

Thiết kế này giữ được hai cấp hợp đồng:

- **`Exporter`** phù hợp với mã tổng quát chỉ cần `ExportResult`.
- **`PdfExporter`** cho phép caller biết chắc đang dùng bộ xuất PDF tận dụng kiểu kết quả cụ thể `PdfExportResult`.

Nếu mã gọi phụ thuộc quá nhiều vào các phương thức chỉ có trên kiểu con, hãy cân nhắc liệu hợp đồng interface có thiếu một hành vi chung quan trọng hay không. Không cần ép mọi caller chuyển sang kiểu triển khai chỉ vì có covariance.

## 10. Covariant return và generics: một giới hạn thường gặp

Kiểu trả về đồng biến hoạt động với quan hệ subtype hợp lệ. Nhưng **generic type arguments của Java mặc định bất biến** (*invariant*): `List<Integer>` không phải kiểu con của `List<Number>` chỉ vì `Integer extends Number`.

Ví dụ sau không biên dịch:

```java
import java.util.List;

class BaseNumbers {
    List<Number> values() {
        return List.of(1, 2);
    }
}

// class IntegerNumbers extends BaseNumbers {
//     @Override
//     List<Integer> values() {  // lỗi: List<Integer> không phải subtype của List<Number>
//         return List.of(1, 2);
//     }
// }
```

Một thiết kế với wildcard có thể hỗ trợ việc thu hẹp kiểu trả về:

```java
class FlexibleNumbers {
    List<? extends Number> values() {
        return List.of(1.5, 2.5);
    }
}

class IntegerNumbers extends FlexibleNumbers {
    @Override
    List<Integer> values() {
        return List.of(1, 2);
    }
}
```

`List<Integer>` tương thích với `List<? extends Number>` trong quan hệ subtype của Java. Nhưng khi giữ tham chiếu kiểu `FlexibleNumbers`, biểu thức `values()` vẫn có kiểu tĩnh `List<? extends Number>`; chỉ khi receiver có kiểu tĩnh `IntegerNumbers` thì kết quả biểu thức mới là `List<Integer>`.

```java
FlexibleNumbers general = new IntegerNumbers();
List<? extends Number> first = general.values();

IntegerNumbers concrete = new IntegerNumbers();
List<Integer> second = concrete.values();
```

Với generics phức tạp, thuật ngữ chuẩn là **return-type-substitutability** và còn có một số quy tắc tương thích nguồn cho mã generic/raw type. Tránh coi “covariant” là quyền đổi tùy ý mọi tham số generic khi override.

## 11. Bridge method: trình biên dịch duy trì cơ chế override như thế nào?

Ở cấp bytecode, chữ ký method của JVM có thông tin về kiểu trả về, trong khi ở cấp mã nguồn Java, override có thể thu hẹp kiểu trả về. Để bảo đảm lời gọi qua kiểu cha vẫn được định tuyến đúng, trình biên dịch Java có thể tạo **bridge method** tổng hợp (*synthetic bridge method*).

Ví dụ với `DocumentFactory.create(): Document` và `PdfFactory.create(): PdfDocument`, compiler thường sinh thêm phương thức cầu nối trong lớp con để lời gọi theo hợp đồng của lớp cha chuyển tới phần triển khai trả `PdfDocument`. Đây là chi tiết hỗ trợ khả năng tương thích ở cấp JVM; lập trình viên không cần viết bridge method bằng tay.

Java Reflection cho phép phân biệt phương thức do compiler sinh:

```java
import java.lang.reflect.Method;

for (Method method : PdfFactory.class.getDeclaredMethods()) {
    if (method.getName().equals("create")) {
        System.out.println(
                method.getReturnType().getSimpleName()
                + ", bridge=" + method.isBridge()
                + ", synthetic=" + method.isSynthetic());
    }
}
```

Đoạn trên minh họa API `Method.isBridge()` và `isSynthetic()`; tập phương thức cụ thể có thể phụ thuộc cách trình biên dịch tạo bytecode. **Không dựa vào số lượng bridge method hay thứ tự reflection** để viết logic nghiệp vụ. Nếu xây framework quét phương thức, nên có chính sách xử lý phương thức tổng hợp/cầu nối rõ ràng để tránh đăng ký trùng.

Bridge method **không làm thay đổi** kiểu tĩnh của biểu thức `general.create()` trong mã nguồn. Nó giúp duy trì dispatch và khả năng tương thích, không “nâng cấp” tự động kiểu trả về mà caller nhìn thấy.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `factory.create().sign()` không biên dịch | Kiểu tĩnh kết quả là `Document` | Dùng kiểu receiver cụ thể hoặc kiểm tra/cast kết quả |
| Runtime trả `PdfDocument` nhưng biến vẫn có kiểu `Document` | Kiểu biến đã được xác định khi biên dịch | Phân biệt kiểu khai báo với `getClass()` |
| `var result` bị hiểu lầm là kiểu runtime | `var` suy luận từ kiểu tĩnh của biểu thức khởi tạo | Xem kiểu khởi tạo và chữ ký method nhìn thấy |
| Overload không gọi phiên bản nhận `PdfDocument` | Compiler chọn overload từ kiểu tĩnh của đối số | Điều chỉnh hợp đồng, dùng kiểu tĩnh thích hợp |
| Ép kiểu sang `PdfDocument` gây `ClassCastException` | Đối tượng thực tế không phải `PdfDocument` | Kiểm tra với `instanceof` hoặc tránh giả định runtime |
| Phương thức trả về `null` rồi gây `NullPointerException` | Covariance không bảo đảm non-null | Định nghĩa và kiểm tra hợp đồng nullability |
| Override `int` bằng `long` bị từ chối | Primitive return types không covariant | Giữ cùng kiểu trả về |
| Override `List<Number>` bằng `List<Integer>` bị từ chối | Generics bất biến | Thiết kế subtype/wildcard phù hợp |
| Reflection thấy phương thức `create` bổ sung | Compiler sinh bridge method | Kiểm tra `Method.isBridge()` / `isSynthetic()` |

Khi gặp lỗi, hãy xác định theo thứ tự: **kiểu tĩnh của receiver → phương thức được compiler chọn → kiểu tĩnh của lời gọi → đối tượng và phần triển khai thực tế**. Cách này thường giải thích được cả lỗi biên dịch và sai khác lúc chạy.

## 13. Bài tập tự kiểm tra

### Bài 1. Dự đoán kiểu và kết quả

```java
class Item {
    String name() { return "item"; }
}

class Book extends Item {
    @Override
    String name() { return "book"; }
    int pages() { return 100; }
}

class Store {
    Item pick() { return new Item(); }
}

class BookStore extends Store {
    @Override
    Book pick() { return new Book(); }
}

Store store = new BookStore();
Item item = store.pick();
System.out.println(item.name());
// System.out.println(store.pick().pages());
```

**Đáp án:** `item.name()` in `book` vì đối tượng thực là `Book` và `name()` được override. Lời gọi `store.pick()` có kiểu tĩnh `Item` nên `store.pick().pages()` không biên dịch, dù phương thức runtime trả về `Book`.

### Bài 2. Thay kiểu tĩnh của receiver

```java
BookStore concreteStore = new BookStore();
// A
Book book = concreteStore.pick();

Store genericStore = concreteStore;
// B
Item generalItem = genericStore.pick();
```

**Câu hỏi:** `A` và `B` gọi implementation nào? Kiểu tĩnh kết quả là gì?

**Đáp án:** Cả hai đều dispatch đến `BookStore.pick()` vì receiver thực là `BookStore`. Kết quả tại `A` có kiểu tĩnh `Book`, tại `B` có kiểu tĩnh `Item`.

### Bài 3. Overload nào được chọn?

```java
static String show(Item item) { return "item overload"; }
static String show(Book book) { return "book overload"; }

Store store = new BookStore();
Item item = store.pick();
System.out.println(show(item));
```

**Đáp án:** In `item overload`. Overload được compiler quyết định theo kiểu tĩnh `Item` của đối số. Đối tượng runtime `Book` không làm compiler tự đổi sang overload `show(Book)`.

### Bài 4. Đâu là override hợp lệ?

Cho phương thức lớp cha có khai báo:

```java
Number evaluate();
```

**Câu hỏi:** Lớp con có thể thay kiểu trả về bằng `Integer`, `Object`, `double`, `Number` không?

**Đáp án:** `Integer` và `Number` hợp lệ về mặt quy tắc kiểu trả về; `Object` rộng hơn `Number` nên không hợp lệ; `double` là primitive nên không hợp lệ. Ngoài kiểu trả về, override còn phải đúng chữ ký và các quy tắc khác.

### Bài 5. `var` và generic

```java
FlexibleNumbers source = new IntegerNumbers();
var first = source.values();

var second = new IntegerNumbers().values();
```

**Câu hỏi:** Kiểu tĩnh của `first` và `second` là gì?

**Đáp án:** `first` là `List<? extends Number>` vì biểu thức receiver có kiểu tĩnh `FlexibleNumbers`; `second` là `List<Integer>` vì receiver được biên dịch dưới kiểu `IntegerNumbers`. Cả hai có thể nhận danh sách số nguyên từ implementation tương ứng, nhưng kiểu tĩnh vẫn khác nhau.

## 14. Tài liệu đối chiếu

- [Java Language Specification — `8.4.5 Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): khái niệm return-type-substitutability và covariant return.
- [Java Language Specification — `8.4.8.3 Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): điều kiện kiểu trả về khi override.
- [Java Language Specification — `15.12.2.6 Method Invocation Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2.6): xác định kiểu biểu thức lời gọi ở thời điểm biên dịch.
- [Java Language Specification — `15.12.4.4 Locate Method to Invoke](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.4): lựa chọn method instance ở thời gian chạy.
- [Java SE 25 API — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()`, `isSynthetic()` và các phương thức phản chiếu.

**Ghi nhớ:** Covariant return cho phép phương thức override trả về kiểu tham chiếu cụ thể hơn. **Kiểu tĩnh tại nơi gọi** được compiler xác định từ receiver và khai báo method có thể nhìn thấy; **implementation được thực thi** dựa trên kiểu runtime của receiver. Một đối tượng trả về thực sự thuộc lớp con không khiến biểu thức đã biên dịch tự có kiểu tĩnh của lớp con.
