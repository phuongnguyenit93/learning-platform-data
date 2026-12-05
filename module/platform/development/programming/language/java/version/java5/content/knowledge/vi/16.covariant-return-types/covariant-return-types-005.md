# Kết hợp kiểu trả về đồng biến với giao diện trong Java

## 1. Bối cảnh và mục tiêu

**Kiểu trả về đồng biến (covariant return type)** cho phép phương thức ghi đè (*override*) trả về một **kiểu tham chiếu cụ thể hơn** kiểu trả về đã khai báo ở phương thức gốc. Java hỗ trợ khả năng này từ Java 5 và nó vẫn đặc biệt hữu ích khi một lớp triển khai `interface`, khi các interface có quan hệ kế thừa hoặc khi xây dựng API hướng đối tượng trong Java hiện đại.

Giả sử một giao diện chỉ hứa trả về một `Animal`. Lớp chuyên dùng cho chó có thể triển khai giao diện đó bằng phương thức trả về `Dog`, miễn là `Dog` là kiểu con của `Animal`. Người sử dụng giao diện vẫn nhận được một `Animal` theo hợp đồng; người sử dụng lớp cụ thể có thể nhận trực tiếp `Dog` mà không cần ép kiểu.

Kết thúc bài học, bạn cần:

- Hiểu điều kiện ghi đè hợp lệ khi thay đổi kiểu trả về của phương thức interface.
- Phân biệt **kiểu trả về được nhìn thấy khi biên dịch** và **đối tượng được trả về khi chạy**.
- Kết hợp nhiều interface có phương thức cùng tên, cùng danh sách tham số nhưng kiểu trả về khác nhau.
- Nhận diện giới hạn với kiểu nguyên thủy, generic bất biến (`List<Dog>` và `List<Animal>`), và các xung đột không thể giải quyết.
- Hiểu vai trò của phương thức cầu nối (*bridge method*) do trình biên dịch tạo ra để tương thích trên JVM.

## 2. Quy tắc nền tảng khi triển khai interface

Xét khai báo:

```java
interface Animal {
    String sound();
}

final class Dog implements Animal {
    @Override
    public String sound() {
        return "gâu";
    }

    public void bark() {
        System.out.println("Woof!");
    }
}

interface AnimalFactory {
    Animal create();
}
```

Lớp triển khai có thể trả về `Dog`:

```java
final class DefaultDogFactory implements AnimalFactory {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

`DefaultDogFactory.create()` **ghi đè** `AnimalFactory.create()` một cách hợp lệ vì:

1. Hai phương thức cùng tên `create` và không có tham số; chúng có chữ ký tương ứng để override.
2. Kiểu `Dog` triển khai `Animal`, vì vậy `Dog` là kiểu con của `Animal`.
3. Phương thức triển khai là `public`, đáp ứng quyền truy cập của phương thức trong interface.

Kiểu trả về thay thế phải thỏa quy tắc *return-type-substitutability* của Java. Với những kiểu tham chiếu thông thường, điều quan trọng nhất là kiểu trả về mới phải là kiểu con của kiểu trả về cũ (hoặc chính kiểu đó). Đây là điều kiện về **quan hệ kiểu**, không phải yêu cầu hai lớp có tên giống nhau hay cùng cấu trúc dữ liệu.

### Sơ đồ quan hệ

```text
Animal <---------------- Dog implements Animal
  ^                              ^
  | returns                      | returns
AnimalFactory.create()    DefaultDogFactory.create()
    : Animal                      : Dog
          \_______ override _______/
```

Trong ví dụ trên, không cần khai báo hai phương thức `create()` với hai kiểu trả về khác nhau ở lớp triển khai. **Một phương thức `public Dog create()` đáp ứng được hợp đồng trả `Animal`.**

## 3. Ví dụ tự chứa: một lớp triển khai hai giao diện

Một trường hợp thực tế hơn là hai interface cùng cung cấp cách truy cập một đối tượng nhưng có mức độ cụ thể khác nhau. Đặt đoạn mã sau trong tệp `CovariantInterfaceDemo.java`:

```java
public class CovariantInterfaceDemo {

    interface Animal {
        String sound();
    }

    static final class Dog implements Animal {
        @Override
        public String sound() {
            return "gâu";
        }

        public void bark() {
            System.out.println("Woof!");
        }
    }

    interface AnimalFactory {
        Animal create();
    }

    interface DogFactory {
        Dog create();
    }

    static final class Factory implements AnimalFactory, DogFactory {
        @Override
        public Dog create() {
            return new Dog();
        }
    }

    public static void main(String[] args) {
        Factory concreteFactory = new Factory();
        Dog directDog = concreteFactory.create();
        directDog.bark(); // Woof!

        AnimalFactory generalFactory = concreteFactory;
        Animal animal = generalFactory.create();
        System.out.println(animal.sound()); // gâu

        DogFactory specificFactory = concreteFactory;
        Dog dog = specificFactory.create();
        dog.bark(); // Woof!
    }
}
```

Ở đây, `AnimalFactory` và `DogFactory` là **hai giao diện độc lập** nhưng khai báo phương thức `create()` cùng danh sách tham số. Lớp `Factory` dùng **một bản triển khai** trả `Dog` để đáp ứng cả hai: `Dog` vừa là kiểu trả về đúng theo `DogFactory`, vừa là kiểu con được chấp nhận cho `AnimalFactory`.

Ba lời gọi `create()` trong ví dụ đều tạo đối tượng `Dog` khi chạy. Tuy nhiên, kiểu của **biểu thức gọi phương thức** phụ thuộc vào **kiểu tham chiếu tại vị trí gọi**:

| Biến giữ factory | Kiểu biểu thức `create()` khi biên dịch | Có gọi được `bark()` ngay không? |
| --- | --- | --- |
| `Factory concreteFactory` | `Dog` | Có. |
| `AnimalFactory generalFactory` | `Animal` | Không; `Animal` chỉ khai báo `sound()`. |
| `DogFactory specificFactory` | `Dog` | Có. |

Trình biên dịch dựa trên hợp đồng của kiểu tham chiếu; JVM thực hiện **dynamic dispatch** để chọn phần triển khai tương ứng với đối tượng `Factory`. Kiểu trả về đồng biến không biến mọi tham chiếu `AnimalFactory` thành tham chiếu kiểu `DogFactory`.

Ví dụ sau không hợp lệ tại thời điểm biên dịch:

```java
AnimalFactory factory = new Factory();
// Dog dog = factory.create(); // Lỗi: biểu thức có kiểu Animal
Animal animal = factory.create(); // Hợp lệ
```

Các khai báo `AnimalFactory`, `Dog` và `Factory` trong đoạn ngắn trên là những kiểu đã định nghĩa trong ví dụ hoàn chỉnh. Nếu muốn truy cập tính năng riêng của `Dog`, nên nhận `DogFactory` hoặc `Factory` qua một API có kiểu phù hợp. Ép kiểu kết quả từ `Animal` sang `Dog` chỉ an toàn khi thực sự xác nhận được kiểu đối tượng lúc chạy.

## 4. Interface con thu hẹp kiểu trả về của interface cha

Không chỉ lớp triển khai, **interface mở rộng interface khác** cũng có thể khai báo lại phương thức với kiểu trả về cụ thể hơn:

```java
interface Document {
    String text();
}

final class PdfDocument implements Document {
    @Override
    public String text() {
        return "Nội dung PDF";
    }

    public int pageCount() {
        return 3;
    }
}

interface DocumentLoader {
    Document load();
}

interface PdfLoader extends DocumentLoader {
    @Override
    PdfDocument load();
}

final class LocalPdfLoader implements PdfLoader {
    @Override
    public PdfDocument load() {
        return new PdfDocument();
    }
}
```

`PdfLoader` kế thừa hợp đồng của `DocumentLoader`, đồng thời cam kết rõ hơn rằng kết quả `load()` là `PdfDocument`. Một triển khai `LocalPdfLoader` đáp ứng cả hai mức hợp đồng. Điều này có ích khi xây dựng các **giao diện chuyên biệt** mà vẫn cho phép truyền đối tượng qua API tổng quát.

```java
PdfLoader pdfLoader = new LocalPdfLoader();
int pages = pdfLoader.load().pageCount(); // 3

DocumentLoader genericLoader = pdfLoader;
String content = genericLoader.load().text(); // "Nội dung PDF"
```

Trong cách thiết kế này, hãy cân nhắc phạm vi cam kết của interface: chỉ khai báo kiểu `PdfDocument` khi người triển khai **thực sự luôn trả được một đối tượng đáp ứng kiểu đó**. Kiểu trả về cụ thể hơn cũng là một phần của API mà client có thể dựa vào.

## 5. Nhiều interface có kiểu trả về khác nhau

Khi hai interface có phương thức cùng chữ ký, phải xét liệu **có một kiểu trả về đáp ứng được cả hai** hay không.

### 5.1. Hai kiểu trả về có quan hệ cha con

```java
interface NumberSource {
    Number get();
}

interface IntegerSource {
    Integer get();
}

final class FixedSource implements NumberSource, IntegerSource {
    @Override
    public Integer get() {
        return 42;
    }
}
```

`Integer` là kiểu con của `Number`, vì vậy `Integer get()` là một triển khai hợp lệ của cả hai interface. Không cần một overload riêng trả `Number`.

### 5.2. Hai kiểu trả về là các interface không liên quan trực tiếp

Các kiểu trả về không nhất thiết phải có quan hệ kế thừa với nhau. Miễn có **một kiểu cụ thể** là kiểu con của cả hai, một phương thức có thể đáp ứng cả hai hợp đồng:

```java
import java.io.Serializable;

interface TextSupplier {
    CharSequence value();
}

interface SerializableSupplier {
    Serializable value();
}

final class MessageSupplier
        implements TextSupplier, SerializableSupplier {
    @Override
    public String value() {
        return "hello";
    }
}
```

`String` triển khai cả `CharSequence` và `Serializable`, nên `String value()` được chấp nhận. Đây là một trường hợp cho thấy điều cần xác định là **kiểu trả về cụ thể có thỏa tất cả hợp đồng hay không**, không chỉ xét hai kiểu trả về gốc có phải cha con hay không.

### 5.3. Hai kiểu trả về không thể thay thế lẫn nhau

```java
interface StringSource {
    String read();
}

interface IntegerSource {
    Integer read();
}

// Không biên dịch:
// final class InvalidSource implements StringSource, IntegerSource {
//     @Override
//     public String read() { return "data"; }
// }
```

`String` không phải kiểu con của `Integer` và ngược lại; cả hai là lớp `final` nên không tồn tại một lớp con chung để trả về. Vì vậy, một lớp không thể đáp ứng đồng thời hai hợp đồng `read()` như trên.

Không thể sửa bằng cách khai báo thêm một phương thức `Integer read()` ở cùng lớp:

```java
// Cũng không biên dịch vì Java không overload chỉ theo kiểu trả về:
// String read() { return "x"; }
// Integer read() { return 1; }
```

Khi hai API có hợp đồng trả về không tương thích, hãy đổi thiết kế: phân biệt tên phương thức, dùng adapter riêng hoặc xây abstraction rõ ràng, thay vì cố ép kiểu trả về cho thỏa cú pháp.

## 6. Kết hợp với generics: cẩn thận tính bất biến

Generics cũng xuất hiện từ Java 5, nhưng **các kiểu generic có tham số khác nhau không mặc nhiên có quan hệ cha con**.

Xét `Dog implements Animal`:

```java
import java.util.List;

interface AnimalCatalog {
    List<Animal> findAll();
}

// Không biên dịch:
// final class DogCatalog implements AnimalCatalog {
//     @Override
//     public List<Dog> findAll() {
//         return List.of(new Dog());
//     }
// }
```

Lý do: `List<Dog>` **không phải** kiểu con của `List<Animal>`. Nếu cho phép thay thế như vậy, mã giữ `List<Animal>` có thể thêm một `Cat` khác vào danh sách vốn chỉ dành cho `Dog`, làm mất an toàn kiểu.

Không nên suy ra `Dog <: Animal` đồng nghĩa với `List<Dog> <: List<Animal>`. Đây là sự khác nhau giữa **covariant return** và **invariance của generic type argument**.

### Dùng wildcard khi hợp đồng chỉ cần đọc từ collection

Nếu chức năng trả về là cung cấp các đối tượng `Animal` để đọc, giao diện có thể khai báo:

```java
import java.util.List;

interface ReadOnlyAnimalCatalog {
    List<? extends Animal> findAll();
}

final class DogCatalog implements ReadOnlyAnimalCatalog {
    @Override
    public List<Dog> findAll() {
        return List.of(new Dog());
    }
}
```

`List<Dog>` là kiểu con của `List<? extends Animal>` theo hệ thống kiểu của Java, nên override này hợp lệ. Client có thể duyệt phần tử như `Animal`:

```java
ReadOnlyAnimalCatalog catalog = new DogCatalog();
for (Animal animal : catalog.findAll()) {
    System.out.println(animal.sound());
}
```

Lưu ý `List<? extends Animal>` **không đảm bảo bản thân danh sách là bất biến**; nó chỉ giới hạn những phần tử có thể thêm qua tham chiếu với wildcard (ngoại trừ `null`). `List.of(...)` được dùng trong ví dụ trả về một danh sách không sửa được; đây là API từ Java 9, phù hợp với cách viết Java hiện đại.

### Type parameter của interface và kiểu trả về đồng biến

```java
interface Provider<T> {
    T get();
}

final class DogProvider implements Provider<Animal> {
    @Override
    public Dog get() {
        return new Dog();
    }
}
```

Trong `Provider<Animal>`, phương thức `get()` có kiểu trả về theo hợp đồng là `Animal`. `DogProvider.get()` vẫn có thể trả `Dog`. Generics tạo sự ràng buộc kiểu `T`, còn tính đồng biến cho phép lớp triển khai thu hẹp từ kiểu hiệu dụng `Animal` về `Dog`.

## 7. Phương thức mặc định của interface và kiểu trả về đồng biến

Interface hiện đại có thể khai báo phương thức `default` có phần thân. Lớp triển khai vẫn có thể ghi đè phương thức đó với kiểu trả về cụ thể hơn:

```java
interface LabelProvider {
    default CharSequence label() {
        return "unknown";
    }
}

final class ProductLabel implements LabelProvider {
    @Override
    public String label() {
        return "product-001";
    }
}
```

`String` triển khai `CharSequence` nên override hợp lệ. Khi gọi qua tham chiếu `LabelProvider`, kiểu biểu thức là `CharSequence`; khi gọi qua `ProductLabel`, kiểu biểu thức là `String`.

Nếu hai interface cung cấp **hai default method** cùng chữ ký, lớp triển khai phải giải quyết xung đột default method theo quy tắc Java; việc hai kiểu trả về tương thích **không tự quyết định dùng phần thân mặc định nào**. Một lớp có thể ghi đè bằng một phương thức duy nhất có kiểu trả về hợp lệ và tự định nghĩa hành vi:

```java
interface BaseText {
    default CharSequence text() {
        return "base";
    }
}

interface SpecificText {
    default String text() {
        return "specific";
    }
}

final class CombinedText implements BaseText, SpecificText {
    @Override
    public String text() {
        return "combined";
    }
}
```

`CombinedText.text()` trả `String` và ghi đè cả hai default method; phần thân cụ thể được xác định rõ. Quy tắc override của **phương thức instance** áp dụng ở đây. Phương thức `static` trong interface không được override theo cùng cơ chế.

## 8. Vì sao JVM có thể cần bridge method?

Trong Java, lời gọi phương thức ở mức bytecode gắn với mô tả kiểu của phương thức. Khi kiểu trả về của phương thức ghi đè khác kiểu được khai báo ở interface hoặc khi generic bị xóa kiểu, trình biên dịch có thể sinh **bridge method** để duy trì tính đa hình và tương thích nhị phân.

Ví dụ:

```java
interface ResultSource {
    Object result();
}

final class StringSource implements ResultSource {
    @Override
    public String result() {
        return "done";
    }
}
```

Trong mô hình Java nguồn, `StringSource` chỉ khai báo một phương thức `String result()`. Trình biên dịch có thể sinh thêm một phương thức tổng hợp có chữ ký JVM thích hợp cho `Object result()`, chuyển tiếp tới phần triển khai trả `String`. Người lập trình **không tự viết** phương thức cầu nối này.

Khi xây công cụ reflection quét `getDeclaredMethods()`, đôi khi bạn sẽ gặp cả phương thức do lập trình viên khai báo và phương thức tổng hợp:

```java
for (java.lang.reflect.Method method
        : StringSource.class.getDeclaredMethods()) {
    if (method.isBridge() || method.isSynthetic()) {
        continue; // Ví dụ: bỏ qua phương thức do compiler sinh
    }
    System.out.println(method.getName());
}
```

Không phải mọi trường hợp override đều cần bridge method. Hãy sử dụng `Method.isBridge()` và `isSynthetic()` khi công cụ của bạn cần phân biệt phương thức trong API nguồn với những chi tiết triển khai của trình biên dịch, thay vì suy luận đơn giản từ tên phương thức.

## 9. Các giới hạn và lỗi hay gặp

| Tình huống | Kết quả | Giải thích |
| --- | --- | --- |
| Interface trả `Animal`, lớp triển khai trả `Dog extends/implements Animal` | Hợp lệ. | Kiểu tham chiếu trả về được thu hẹp. |
| Interface trả `Dog`, lớp triển khai trả `Animal` | Lỗi biên dịch. | Kiểu trả về bị mở rộng, không đáp ứng hợp đồng cụ thể. |
| Interface trả `int`, lớp triển khai trả `long` | Lỗi biên dịch. | Kiểu nguyên thủy không áp dụng đồng biến như kiểu tham chiếu. |
| Interface trả `void`, lớp triển khai trả `Dog` | Lỗi biên dịch. | Không thể thay `void` bằng kiểu có giá trị. |
| Interface trả `List<Animal>`, lớp triển khai trả `List<Dog>` | Lỗi biên dịch. | Generic bất biến, không có quan hệ subtype giữa hai kiểu đó. |
| Interface trả `List<? extends Animal>`, lớp triển khai trả `List<Dog>` | Hợp lệ. | Wildcard cho phép mối quan hệ subtype cần thiết. |
| Hai interface trả `String` và `Integer` cho cùng chữ ký | Không thể cùng được thực thi bởi một lớp theo chữ ký đó. | Không có kiểu trả về phù hợp cả hai. |
| Lớp triển khai interface bằng phương thức `protected` | Lỗi biên dịch. | Phương thức interface `public` đòi triển khai vẫn `public`. |
| Phương thức ghi đè đổi danh sách tham số và vẫn ghi `@Override` | Lỗi biên dịch nếu không override được một phương thức gốc. | Đây là thay đổi chữ ký, không chỉ thay kiểu trả về. |
| Phương thức ghi đè mở rộng tập checked exception | Có thể lỗi biên dịch. | Tính đồng biến của kiểu trả về không miễn trừ ràng buộc `throws` khi override. |

### Kiểu trả về đồng biến không bảo đảm khác ngoài quan hệ kiểu

- **Không bảo đảm non-null:** phương thức khai báo `Dog create()` vẫn có thể trả `null` nếu không có hợp đồng riêng cấm điều đó.
- **Không thay đổi kiểu của interface ở phía gọi:** biến có kiểu `AnimalFactory` vẫn thấy `create()` trả `Animal`.
- **Không phải overload theo kiểu trả về:** không thể khai báo hai phương thức cùng tên và tham số chỉ khác kiểu trả về trong cùng lớp.
- **Không tự chuyển collection generic:** `List<Dog>` không biến thành `List<Animal>` chỉ vì `Dog` là kiểu con của `Animal`.

## 10. Hướng dẫn thiết kế và kiểm tra

Khi có nhu cầu kết hợp interface với kiểu trả về đồng biến trong một API, áp dụng quy trình sau:

1. **Xác định hợp đồng tối thiểu của interface.** Ví dụ, mọi factory đều trả về `Animal`, còn factory chuyên biệt mới cần cam kết `Dog`.
2. **Kiểm tra quan hệ subtype của kiểu trả về.** Với hai interface độc lập, chọn một kiểu trả về thỏa cả hai; nếu không có, chỉnh lại tên hoặc cấu trúc API.
3. **Sử dụng `@Override` và đúng phạm vi `public`.** Trình biên dịch sẽ kiểm tra phương thức triển khai có thực sự override hợp lệ không.
4. **Tách quyền truy cập tổng quát và chuyên biệt.** Client làm việc với `AnimalFactory` chỉ được yêu cầu những gì `Animal` cung cấp; client cần `Dog` có thể sử dụng `DogFactory`.
5. **Rà soát generic và wildcard.** Đặc biệt chú ý khi kiểu trả về là `List<T>`, `Map<K,V>`, `Optional<T>` hoặc các cấu trúc có tham số kiểu.
6. **Xem xét phương thức cầu nối nếu viết công cụ reflection.** Bỏ qua hoặc xử lý riêng bridge method theo mục đích công cụ, tránh coi nó là một API nghiệp vụ độc lập.

Một thiết kế có thể hoạt động đúng về mặt ngôn ngữ nhưng vẫn quá cụ thể với yêu cầu tương lai. Khi chọn kiểu trả về của interface công khai, hãy cân bằng giữa **độ chính xác mà client cần** và **khả năng của các bản triển khai**. Dùng kiểu đồng biến để hỗ trợ tính chuyên biệt, không buộc các bản triển khai khác phải trả về kiểu mà chúng không thể cung cấp.

## 11. Bài tập kiểm tra

**Câu 1.** `interface A { Number get(); }` và `class B implements A { public Integer get() { return 1; } }` có hợp lệ không?

**Đáp án:** Có. `Integer` là kiểu con của `Number`. `B.get()` là override hợp lệ, và `B` chỉ cần một phương thức triển khai.

**Câu 2.** Nếu `A a = new B();`, biểu thức `a.get()` có kiểu `Integer` hay `Number` tại thời điểm biên dịch?

**Đáp án:** `Number` theo khai báo của `A`. Khi chạy, bản triển khai trong `B` trả đối tượng `Integer`; dynamic dispatch không thay đổi kiểu tĩnh của biểu thức.

**Câu 3.** Vì sao `List<Dog> findAll()` không override hợp lệ `List<Animal> findAll()` dù `Dog` triển khai `Animal`?

**Đáp án:** Vì generics của Java bất biến. `List<Dog>` không phải kiểu con của `List<Animal>`. Nếu phù hợp với mục đích chỉ đọc, interface có thể trả `List<? extends Animal>`.

**Câu 4.** Có thể viết một lớp triển khai hai interface với `CharSequence value()` và `Serializable value()` bằng một phương thức `String value()` không?

**Đáp án:** Có. `String` triển khai cả `CharSequence` và `Serializable`, nên đáp ứng cả hai hợp đồng.

**Câu 5.** Vì sao một lớp không thể triển khai cùng lúc `String read()` và `Integer read()` từ hai interface bằng hai phương thức `read()` khác kiểu trả về?

**Đáp án:** Java không cho overload chỉ khác kiểu trả về; không có một kiểu trả về cụ thể phù hợp cả hai lớp `final` không liên quan.

**Câu 6.** Một interface khai báo `default CharSequence label()`. Lớp triển khai có thể ghi đè thành `public String label()` không?

**Đáp án:** Có, vì `String` là kiểu con của `CharSequence`. Phương thức `default` vẫn là phương thức instance có thể được override.

**Câu 7.** Reflection liệt kê hai phương thức tên `result` không tham số trên lớp có override đồng biến. Có chắc lập trình viên đã viết hai phương thức không?

**Đáp án:** Không. Trình biên dịch có thể tạo bridge method. Kiểm tra `Method.isBridge()` và `Method.isSynthetic()` trước khi xem đó là hai thành viên nghiệp vụ độc lập.

## Ghi nhớ

Kiểu trả về đồng biến cho phép lớp triển khai hoặc interface con **thu hẹp kiểu trả về tham chiếu** trong một phương thức override mà vẫn tuân thủ hợp đồng của interface cha. Một bản triển khai trả `Dog` có thể đáp ứng interface trả `Animal` và interface trả `Dog`, nhưng client gọi qua interface tổng quát vẫn nhìn thấy kiểu trả về tổng quát tại thời điểm biên dịch. Hãy phân biệt tính đồng biến này với **tính bất biến của generic** và luôn kiểm tra trường hợp nhiều interface có chữ ký giống nhau. Đây là nền tảng từ Java 5 vẫn thiết thực khi thiết kế API, dùng `@Override`, wildcard và reflection trong Java hiện đại.

### Tài liệu tham khảo

- [Java Language Specification, mục 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): quy tắc return-type-substitutability và kiểu trả về của phương thức.
- [Java Language Specification, mục 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): yêu cầu đối với phương thức override.
- [Java Language Specification, mục 9.4.1 — Inheritance and Overriding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1): phương thức của interface và quan hệ kế thừa.
- [Java SE API — `java.lang.reflect.Method.isBridge()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#isBridge()): nhận biết bridge method do compiler tạo.
