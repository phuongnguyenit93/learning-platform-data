# Quan hệ kiểu con trong kiểu trả về của phương thức

## 1. Vì sao kiểu trả về đồng biến quan trọng?

Một API thường trả về kiểu trừu tượng để các phần khác của hệ thống không phụ thuộc vào lớp triển khai cụ thể. Chẳng hạn, một phương thức trong lớp cha hứa trả về `Animal`; lớp con chuyên xử lý chó có thể trả về `Dog`, vì mọi `Dog` đều là một `Animal`.

Từ **Java 5**, Java cho phép kiểu trả về của phương thức ghi đè (`override`) được **thu hẹp theo quan hệ kiểu con** khi dùng kiểu tham chiếu. Cơ chế này gọi là **covariant return type**, hay *kiểu trả về đồng biến*. Nó vẫn được dùng trong Java hiện đại để thiết kế factory, bộ dựng đối tượng, API phân cấp kiểu, thư viện và framework.

Ví dụ:

```java
class Animal {
    String sound() {
        return "?";
    }
}

class Dog extends Animal {
    @Override
    String sound() {
        return "woof";
    }

    void fetch() {
        System.out.println("Fetching");
    }
}

class AnimalFactory {
    public Animal create() {
        return new Animal();
    }
}

class DogFactory extends AnimalFactory {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

Phương thức `AnimalFactory.create()` công bố kiểu trả về `Animal`; `DogFactory.create()` ghi đè chính phương thức đó nhưng công bố kiểu trả về `Dog`. Cả hai khai báo đều hợp lệ vì **`Dog extends Animal`**.

Trong module học Java 5, kiến thức này kết nối trực tiếp với class/interface, generic, reflection và đa hình. Bài học tập trung vào quy tắc còn hiệu lực đến hiện nay, tránh những kỹ thuật cũ hoặc cách ép kiểu không an toàn.

## 2. Nắm quan hệ kiểu con trước khi đọc luật override

**Kiểu con** (subtype) là kiểu có thể được dùng ở vị trí mà kiểu cha (supertype) được yêu cầu, phù hợp các quy tắc chuyển đổi kiểu của Java.

Ví dụ:

```java
Dog dog = new Dog();

Animal animal = dog; // Hợp lệ: Dog là subtype của Animal.
Object object = dog; // Hợp lệ: Dog cũng là subtype của Object.
```

Có thể mô tả quan hệ:

```mermaid
classDiagram
    Object <|-- Animal
    Animal <|-- Dog
    AnimalFactory <|-- DogFactory
    class AnimalFactory {
        +create() Animal
    }
    class DogFactory {
        +create() Dog
    }
```

Trong ví dụ này:

- `Dog <: Animal`: `Dog` là subtype của `Animal`.
- `Animal <: Object`: `Animal` là subtype của `Object`.
- `DogFactory <: AnimalFactory`: một instance `DogFactory` dùng được ở vị trí `AnimalFactory`.
- Kiểu trả về của `DogFactory.create()` tương thích với hợp đồng của `AnimalFactory.create()` vì `Dog` là subtype của `Animal`.

Ký hiệu `A <: B` trong bài dùng để diễn đạt quan hệ subtype; đó không phải cú pháp Java.

Quy tắc tổng quát cho **kiểu trả về tham chiếu**:

> Khi lớp con ghi đè một instance method, kiểu trả về mới có thể **giữ nguyên** kiểu trả về gốc hoặc **cụ thể hơn**, miễn thỏa quy tắc *return-type-substitutability* của ngôn ngữ Java.

Trong những ví dụ đơn giản không có raw type hay chuyển đổi unchecked, có thể hiểu là: **kiểu trả về của phương thức con phải là subtype của kiểu trả về ở phương thức bị ghi đè**.

Lưu ý: đặc tả Java có thêm các trường hợp tương thích liên quan đến generic và chuyển đổi unchecked để hỗ trợ mã nguồn cũ. Khi viết code hiện đại có kiểu rõ ràng, nên ưu tiên quan hệ subtype an toàn thay vì dựa vào những ngoại lệ đó.

## 3. Đa hình và kiểu trả về nhìn từ nơi gọi

Hãy tiếp tục với `AnimalFactory` và `DogFactory`.

```java
DogFactory concrete = new DogFactory();
Dog dog = concrete.create(); // Hợp lệ, kết quả biên dịch là Dog.

AnimalFactory general = concrete;
Animal animal = general.create(); // Hợp lệ, kết quả biên dịch là Animal.

// KHÔNG BIÊN DỊCH:
// Dog anotherDog = general.create();
```

Tại sao `general.create()` vẫn gọi triển khai của `DogFactory` nhưng không thể gán trực tiếp cho `Dog`?

Cần phân biệt **hai thời điểm**:

| Thời điểm | Điều Java dựa vào | Hệ quả |
|---|---|---|
| Biên dịch lời gọi | **Kiểu khai báo của biến tham chiếu** | `general` có kiểu `AnimalFactory` nên biểu thức `general.create()` được xem có kiểu `Animal` |
| Thực thi lời gọi instance method | **Kiểu thực tế của đối tượng nhận lời gọi** | `general` đang trỏ đến `DogFactory` nên chạy phần thân `DogFactory.create()` |
| Sau lời gọi | **Đối tượng thực sự được trả về** | Nếu triển khai trả về `new Dog()` thì đối tượng runtime là `Dog` |

Sơ đồ:

```mermaid
flowchart LR
    A["AnimalFactory general = new DogFactory()"] --> B["general.create()"]
    B --> C["Kiểu biểu thức lúc biên dịch: Animal"]
    B --> D["Phương thức chạy: DogFactory.create()"]
    D --> E["Đối tượng kết quả: Dog"]
```

Điều này chính là đa hình bình thường của Java, **không** phải một cơ chế chọn method mới dựa trên kiểu biến đích.

Nếu phía gọi biết chắc đang dùng `DogFactory`, hãy giữ tham chiếu có kiểu `DogFactory` khi cần trả về `Dog`. Tránh ép kiểu tùy tiện từ `Animal` sang `Dog` nếu hợp đồng API không bảo đảm điều đó.

## 4. Luật chính: cùng phương thức, kiểu trả về tham chiếu hẹp hơn

Một override hợp lệ cần thỏa những điều kiện của override nói chung: tên và danh sách tham số phù hợp, quan hệ kế thừa/triển khai thích hợp, mức truy cập và các điều kiện khác. Covariant return chỉ thay đổi **quy tắc tương thích kiểu trả về**.

Ví dụ minh họa bằng `Number` và `Integer`:

```java
class ValueProvider {
    public Number current() {
        return 0;
    }
}

class IntValueProvider extends ValueProvider {
    @Override
    public Integer current() {
        return 42;
    }
}
```

`Integer extends Number` nên `Integer` là kiểu trả về hợp lệ để ghi đè `Number`. Việc `0` và `42` được boxing thành wrapper khi trả về chỉ là chi tiết của hai thân phương thức; **quan hệ lớp `Integer <: Number`** mới là lý do override được chấp nhận.

Một trường hợp khác:

```java
class ObjectProvider {
    public Object get() {
        return "unknown";
    }
}

class StringProvider extends ObjectProvider {
    @Override
    public String get() {
        return "ready";
    }
}
```

`String <: Object`, vì vậy override này hợp lệ. Người gọi trực tiếp qua `StringProvider` có thể dùng ngay các phương thức của `String` mà không cần ép kiểu:

```java
StringProvider provider = new StringProvider();
int length = provider.get().length(); // 5
```

### 4.1. Giữ nguyên kiểu trả về cũng hợp lệ

Không bắt buộc phải thu hẹp kiểu trả về ở mọi override:

```java
class BaseParser {
    public String parse(String input) {
        return input.trim();
    }
}

class UppercaseParser extends BaseParser {
    @Override
    public String parse(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
```

Đây vẫn là override bình thường. Covariant return cung cấp **quyền chọn kiểu cụ thể hơn** khi cấu trúc phân cấp có ý nghĩa.

## 5. Quan hệ kiểu con không được đảo ngược

Lớp con **không được mở rộng** kiểu trả về từ cụ thể thành tổng quát hơn.

```java
class BaseService {
    public String name() {
        return "base";
    }
}

// KHÔNG BIÊN DỊCH:
class InvalidService extends BaseService {
    @Override
    public Object name() {
        return "child";
    }
}
```

Vì sao? Code khách hàng có thể viết:

```java
BaseService service = new BaseService();
String label = service.name();
```

Hợp đồng của `BaseService.name()` hứa trả `String`. Nếu một subclass được phép ghi đè trả `Object`, code nhận `String` sẽ mất bảo đảm kiểu. Quy tắc subtype bảo vệ điều đó.

| Phương thức gốc | Phương thức ghi đè | Hợp lệ? | Lý do |
|---|---|---|---|
| `Animal get()` | `Dog get()` | Có | `Dog <: Animal` |
| `Object get()` | `String get()` | Có | `String <: Object` |
| `Number get()` | `Integer get()` | Có | `Integer <: Number` |
| `Dog get()` | `Animal get()` | Không | Kiểu rộng hơn |
| `String get()` | `Object get()` | Không | Kiểu rộng hơn |
| `Animal get()` | `Animal get()` | Có | Cùng kiểu |

Mối quan hệ cần xét là **kiểu trả về được khai báo**, không phải việc thân phương thức có `return new Dog()` hay một biểu thức có kiểu hẹp hơn.

## 6. Phân biệt kiểu của biểu thức return với kiểu khai báo phương thức

Một phương thức có kiểu trả về `Animal` có thể **trả về đối tượng `Dog`** ngay cả khi không có override:

```java
class AnimalShelter {
    public Animal adopt() {
        return new Dog(); // Hợp lệ do gán Dog cho Animal.
    }
}
```

Điều này là chuyển đổi kiểu tham chiếu trong biểu thức `return`, **chưa phải** covariant return type. Covariant return xảy ra khi một **phương thức ghi đè** công bố kiểu trả về cụ thể hơn:

```java
class DogShelter extends AnimalShelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

So sánh:

- `AnimalShelter.adopt()` có **kiểu trả về khai báo** là `Animal`; body trả về `new Dog()`.
- `DogShelter.adopt()` có **kiểu trả về khai báo** là `Dog`; đây mới là điểm đồng biến.
- Cả hai có thể trả về một đối tượng `Dog` tại runtime. Giá trị thực tế một mình không quyết định đây là covariant return hay không.

## 7. Không phải mọi kiểu trả về đều dùng được quy tắc này

Đồng biến khi override áp dụng cho **kiểu tham chiếu** theo quy tắc tương thích kiểu của Java. Với **primitive** và `void`, override cần giữ nguyên kiểu trả về.

```java
class Counter {
    public int count() {
        return 1;
    }

    public void reset() {
    }
}

class ValidCounter extends Counter {
    @Override
    public int count() { // Đúng int.
        return 2;
    }

    @Override
    public void reset() { // Đúng void.
    }
}
```

Các ví dụ cố ý sai:

```java
// KHÔNG BIÊN DỊCH:
class InvalidCounter extends Counter {
    @Override
    public long count() { // int -> long không hợp lệ khi override.
        return 2L;
    }

    @Override
    public int reset() { // void -> int không hợp lệ.
        return 0;
    }
}
```

Và việc chuyển từ primitive sang wrapper cũng **không** tạo covariant return hợp lệ:

```java
// KHÔNG BIÊN DỊCH:
class AlsoInvalidCounter extends Counter {
    @Override
    public Integer count() { // int -> Integer: khác kiểu trả về.
        return 2;
    }
}
```

Java có auto-boxing/unboxing và widening trong những ngữ cảnh biểu thức, nhưng chúng **không** biến `int` thành subtype của `Integer`, hoặc `int` thành subtype của `long` trong luật override.

**Ghi nhớ:** `Integer` là subtype của `Number`, nhưng `int` không phải subtype của `Integer`. Hai điều đó rất khác nhau.

## 8. Override khác overload; không thể overload chỉ bằng kiểu trả về

**Overriding**: cùng tên và chữ ký tham số phù hợp trong quan hệ kế thừa. **Overloading**: cùng tên nhưng có danh sách tham số khác nhau. Java không dùng kiểu trả về để phân biệt hai overload.

```java
class Processor {
    public Animal convert(String input) {
        return new Animal();
    }
}

class DogProcessor extends Processor {
    @Override
    public Dog convert(String input) { // Override đồng biến.
        return new Dog();
    }

    public Dog convert(int id) { // Overload: khác kiểu tham số.
        return new Dog();
    }
}
```

Cố khai báo hai phương thức trong cùng một class chỉ khác return type:

```java
// KHÔNG BIÊN DỊCH:
class InvalidOverloads {
    Animal find() {
        return new Animal();
    }

    Dog find() { // Trùng chữ ký find().
        return new Dog();
    }
}
```

Tương tự, nếu muốn gọi một overload khác dựa trên kiểu biến kết quả, Java sẽ không thực hiện lựa chọn đó:

```java
DogProcessor processor = new DogProcessor();

Dog fromName = processor.convert("item"); // convert(String)
Dog fromId = processor.convert(12);       // convert(int)
```

Hai lời gọi được chọn theo **tham số truyền vào và kiểu receiver**, không theo việc gán vào biến `Dog`.

### 8.1. @Override giúp phát hiện lỗi chữ ký

```java
class Parent {
    public Animal create(String id) {
        return new Animal();
    }
}

class Child extends Parent {
    // KHÔNG BIÊN DỊCH khi có @Override:
    // @Override
    // public Dog create() {
    //     return new Dog();
    // }
}
```

Nếu bỏ `@Override`, phương thức `create()` với danh sách tham số khác trở thành một overload mới, có thể làm cho phần gọi qua `Parent` tiếp tục dùng phương thức cũ. Nên dùng `@Override` trên mọi phương thức ghi đè để compiler xác minh đúng hợp đồng.

## 9. Interface cũng hỗ trợ kiểu trả về đồng biến

Covariant return không chỉ có ở `extends` giữa các class. Một implementation của interface có thể dùng kiểu trả về hẹp hơn kiểu được interface yêu cầu.

```java
interface AnimalSource {
    Animal next();
}

class DogSource implements AnimalSource {
    @Override
    public Dog next() {
        return new Dog();
    }
}
```

`DogSource.next()` vẫn thực hiện hợp đồng `AnimalSource.next()` vì `Dog` là một `Animal`. Caller có thể lựa chọn mức trừu tượng:

```java
DogSource dogSource = new DogSource();
Dog concrete = dogSource.next();

AnimalSource generalSource = dogSource;
Animal generalAnimal = generalSource.next();
```

Một interface con cũng có thể khai báo lại phương thức với kiểu trả về hẹp hơn:

```java
interface Source {
    Animal next();
}

interface DogOnlySource extends Source {
    @Override
    Dog next();
}
```

Điều này rất hữu ích khi API cần biểu diễn một **chuyên biệt hóa có ý nghĩa**, ví dụ `DocumentRepository` trả về `Document` trong khi hợp đồng tổng quát trả về `Entity`.

## 10. Khi kế thừa từ nhiều interface

Một class có thể triển khai nhiều interface cùng yêu cầu phương thức tên và tham số giống nhau. Kiểu trả về khi đó phải tương thích với **tất cả** các hợp đồng.

Ví dụ hợp lệ:

```java
interface GeneralSupplier {
    Animal supply();
}

interface DogSupplier {
    Dog supply();
}

class DogProvider implements GeneralSupplier, DogSupplier {
    @Override
    public Dog supply() {
        return new Dog();
    }
}
```

`Dog` thỏa cả `GeneralSupplier.supply()` và `DogSupplier.supply()`. Vì vậy chỉ cần một method body `Dog supply()`.

Trường hợp không thể tìm một kiểu trả về phù hợp có thể khiến việc kết hợp interface bị compiler từ chối:

```java
final class Receipt {
}

final class Invoice {
}

interface ReceiptSource {
    Receipt load();
}

interface InvoiceSource {
    Invoice load();
}

// KHÔNG BIÊN DỊCH: Receipt và Invoice là hai class final khác nhau;
// không có kiểu class có thể là subtype của cả hai để làm kiểu trả về.
// class InvalidSource implements ReceiptSource, InvoiceSource {
// }
```

Khi thiết kế các interface có thể được kết hợp, cần xem quan hệ subtype của kiểu trả về như một phần của **hợp đồng API**, không chỉ kiểm tra tên phương thức.

## 11. Generic: đừng nhầm đồng biến của return với List<Dog> <: List<Animal>

Generic `List<T>` của Java **bất biến theo tham số kiểu** (*invariant*). Dù `Dog extends Animal` thì:

```java
java.util.List<Dog> dogs = new java.util.ArrayList<>();

// KHÔNG BIÊN DỊCH:
// java.util.List<Animal> animals = dogs;
```

Vì nếu cho phép phép gán đó, code có thể thêm một `Cat` vào danh sách `Dog`. Do vậy, kiểu trả về của override cũng phải tôn trọng quan hệ subtype của **toàn bộ kiểu generic**, chứ không suy từ quan hệ của phần tử.

### 11.1. Override sai với hai generic invariant

```java
import java.util.List;

class AnimalListProvider {
    public List<Animal> getAll() {
        return List.of(new Animal());
    }
}

// KHÔNG BIÊN DỊCH:
class InvalidDogListProvider extends AnimalListProvider {
    @Override
    public List<Dog> getAll() {
        return List.of(new Dog());
    }
}
```

Lý do: `List<Dog>` **không phải** subtype của `List<Animal>`. Covariant return **không** phá vỡ luật generic invariance.

### 11.2. Sử dụng wildcard khi hợp đồng cho phép subtype của phần tử

Nếu API chỉ cần đọc một tập động vật, lớp cha có thể công bố `List<? extends Animal>`:

```java
import java.util.List;

class ReadOnlyAnimalProvider {
    public List<? extends Animal> getAll() {
        return List.of(new Animal());
    }
}

class DogListProvider extends ReadOnlyAnimalProvider {
    @Override
    public List<Dog> getAll() {
        return List.of(new Dog());
    }
}
```

Ở đây `List<Dog>` là subtype của `List<? extends Animal>`, vì wildcard `? extends Animal` cho phép một kiểu tham số phù hợp là `Dog`.

Lời gọi qua lớp cha:

```java
ReadOnlyAnimalProvider provider = new DogListProvider();
java.util.List<? extends Animal> values = provider.getAll();

Animal first = values.get(0); // Hợp lệ.

// KHÔNG BIÊN DỊCH: không thể tùy ý thêm Animal vào List<? extends Animal>.
// values.add(new Animal());
```

Một collection với `? extends Animal` phù hợp cho tác vụ **đọc Animal**. Đừng vì muốn cho một phương thức override trả về `List<Dog>` mà mở rộng API thành raw `List`; raw type đánh mất kiểm tra generic quan trọng.

Ví dụ `List.of` là API được đưa vào từ Java 9; trong Java 5 có thể dùng `Collections.singletonList`. Quy tắc covariant return và generic invariance thì vẫn áp dụng giống nhau trong Java hiện đại.

## 12. Generic class và chuyên biệt hóa kiểu trả về theo type parameter

Một pattern phổ biến là lớp cơ sở được tham số hóa kiểu trả về:

```java
abstract class Creator<T extends Animal> {
    public abstract T create();
}

class DogCreator extends Creator<Dog> {
    @Override
    public Dog create() {
        return new Dog();
    }
}
```

Tại `Creator<T>`, phương thức trả về `T`. Khi lớp con `extends Creator<Dog>`, hợp đồng được chuyên biệt hóa thành trả về `Dog`, nên việc triển khai bằng `Dog create()` là tự nhiên.

```java
DogCreator dogCreator = new DogCreator();
Dog dog = dogCreator.create();

Creator<Dog> genericCreator = dogCreator;
Dog sameKind = genericCreator.create();
```

Trong trường hợp này, ngay cả một biến `Creator<Dog>` cũng có **kiểu trả về của lời gọi** là `Dog` nhờ generic type substitution. Đây là một lợi ích của việc thiết kế hợp đồng generic, đặc biệt khi thư viện có nhiều implementation trả về những kiểu con khác nhau.

### 12.1. Method generic và bounds

Một phương thức có thể khai báo type parameter riêng:

```java
abstract class DefaultFactory<T extends Animal> {
    abstract T build();
}
```

Trong `class DogFactory extends DefaultFactory<Dog>`, kiểu trả về của `build()` được ràng buộc theo `Dog`. Điều này khác với một method tự khai báo `<T extends Animal> T build()`: ở dạng sau, **người gọi** có thể yêu cầu nhiều kiểu `T`, và implementation không thể tùy tiện thay nó bằng `Dog build()` như một override của cùng hợp đồng.

Ví dụ cố ý sai:

```java
abstract class FlexibleFactory {
    abstract <T extends Animal> T build();
}

class IncorrectFlexibleFactory extends FlexibleFactory {
    // KHÔNG BIÊN DỊCH nếu gắn @Override:
    // @Override
    // Dog build() {
    //     return new Dog();
    // }
}
```

Để return type chuyên biệt hóa theo mỗi instance của factory, hãy đặt type parameter trên **class/interface** như `Creator<T>`; đừng nhầm sự tự do chọn `T` của method generic với quyền thu hẹp kết quả cố định của subclass.

## 13. Mảng cũng có quan hệ subtype, nhưng cần lưu ý rủi ro runtime

Trong Java, với hai kiểu tham chiếu `Dog <: Animal`, quan hệ mảng `Dog[] <: Animal[]` cũng hợp lệ. Vì vậy, kiểu trả về mảng có thể đồng biến:

```java
class AnimalArraySource {
    public Animal[] load() {
        return new Animal[]{new Animal()};
    }
}

class DogArraySource extends AnimalArraySource {
    @Override
    public Dog[] load() {
        return new Dog[]{new Dog()};
    }
}
```

Tuy nhiên, mảng Java là **covariant**, nhưng việc ghi phần tử sai kiểu thực tế bị kiểm tra tại runtime:

```java
Animal[] animals = new Dog[1];

// Biên dịch được, nhưng ném ArrayStoreException lúc chạy:
// animals[0] = new Animal();
```

Vì array covariance có thể phát sinh `ArrayStoreException`, hãy cân nhắc trả về `List<? extends Animal>` hoặc đối tượng dữ liệu chuyên biệt khi API chỉ cần đọc danh sách và không muốn cho bên gọi sửa mảng.

Không nên suy rằng “mảng covariant thì generic collection cũng covariant”. `List<Dog>` vẫn **không** là subtype của `List<Animal>`.

## 14. Kiểu trả về và các quy tắc override khác là độc lập

Covariant return không cho phép phá các quy tắc ghi đè khác. Một vài quy tắc cần luôn giữ:

| Chủ đề | Quy tắc cần tuân thủ |
|---|---|
| Access modifier | Không được giảm khả năng truy cập của method bị ghi đè |
| Tham số | Danh sách tham số phải phù hợp với override; đổi tham số thường là overload |
| `final` method | Không thể override |
| `private` method | Không bị override theo nghĩa đa hình thông thường |
| `static` method | Có thể *hide* một static method, không override theo dynamic dispatch |
| Checked exceptions | Không được khai báo thêm/bổ sung checked exception rộng hơn luật override cho phép |
| Kiểu trả về tham chiếu | Phải thỏa return-type-substitutability |
| Kiểu trả về primitive/`void` | Phải giữ nguyên |

Ví dụ sai vì giảm quyền truy cập:

```java
class PublicBase {
    public Animal get() {
        return new Animal();
    }
}

class InvalidAccess extends PublicBase {
    // KHÔNG BIÊN DỊCH: giảm public thành protected.
    @Override
    protected Dog get() {
        return new Dog();
    }
}
```

Nếu sửa thành `public Dog get()`, phần kiểu trả về và mức truy cập mới tương thích.

### 14.1. Không dùng static method để thay thế override

```java
class StaticBase {
    static Animal create() {
        return new Animal();
    }
}

class StaticChild extends StaticBase {
    // KHÔNG BIÊN DỊCH: không thể hide với kiểu trả về không tương thích.
    // static Object create() {
    //     return new Object();
    // }
}
```

Static method không dùng dispatch động theo đối tượng. Quy tắc kiểm tra kiểu trả về cũng có thể ảnh hưởng static method hiding, nhưng đó **không phải** ví dụ về covariant return trong instance overriding. Khi giảng về đa hình, hãy phân biệt hai cơ chế.

## 15. Bridge method: JVM và tương thích binary

Java biên dịch generic và covariant return xuống bytecode mà JVM có mô hình phương thức khác với cách Java source xác định override. Để giữ khả năng gọi đúng method qua kiểu lớp cha hoặc qua các API generic, compiler có thể sinh **bridge method**.

Ví dụ:

```java
class Shelter {
    public Animal adopt() {
        return new Animal();
    }
}

class DogShelter extends Shelter {
    @Override
    public Dog adopt() {
        return new Dog();
    }
}
```

Ở mã nguồn, `DogShelter` có một override rõ ràng là `Dog adopt()`. Một trình biên dịch Java thường sinh thêm method tổng hợp để chuyển tiếp lời gọi:

```text
MÔ HÌNH BYTECODE, KHÔNG PHẢI JAVA SOURCE:

Shelter.adopt() : Animal
        |
        v
DogShelter.adopt() : Animal    [bridge, synthetic]
        |
        v
DogShelter.adopt() : Dog       [implementation thực sự]
```

Bridge sử dụng mô tả phương thức ở mức JVM để gọi triển khai trả về `Dog` rồi trả kết quả phù hợp với hợp đồng `Animal`. Không thể tự đặt hai method chỉ khác kiểu trả về như trên trong Java source; sơ đồ này chỉ mô tả vai trò của bridge ở mức bytecode.

### 15.1. Quan sát qua reflection

```java
import java.lang.reflect.Method;

for (Method method : DogShelter.class.getDeclaredMethods()) {
    if (method.getName().equals("adopt")) {
        System.out.println(
                method.getReturnType().getSimpleName()
                + ", bridge=" + method.isBridge()
                + ", synthetic=" + method.isSynthetic());
    }
}
```

Với bytecode do `javac` tạo ra cho ví dụ này, thường thấy một method trả về `Dog` và một bridge trả về `Animal`, được đánh dấu `isBridge() == true` và `isSynthetic() == true`.

Ý nghĩa thực hành:

- Việc gọi `Shelter shelter = new DogShelter(); shelter.adopt();` vẫn được định tuyến tới triển khai đúng.
- Khi quét reflection của class, có thể gặp **nhiều đối tượng `Method` có cùng tên và cùng danh sách tham số theo Java source** vì bridge được sinh ở mức bytecode.
- Một framework khám phá method thường cần cân nhắc `Method.isBridge()` và `isSynthetic()` để tránh đăng ký cùng một operation hai lần.
- Bridge là **chi tiết triển khai hỗ trợ tương thích**, không phải một method nghiệp vụ để người viết Java gọi trực tiếp.

Hình dạng bytecode và các bridge cụ thể phụ thuộc trình biên dịch và hoàn cảnh; quan trọng nhất là hiểu quan hệ giữa **override đồng biến ở mã nguồn** và **cách JVM gọi đúng implementation**.

## 16. Reflection và generic return type

Reflection cung cấp cả kiểu trả về sau erasure và thông tin generic của method:

```java
import java.lang.reflect.Method;

Method method = DogListProvider.class.getDeclaredMethod("getAll");

System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.Dog> (tên đầy đủ tùy package)
```

Ví dụ trên giả định `DogListProvider` ở mục 11. Với một lớp khai báo trong package riêng, `getTypeName()` sử dụng tên package tương ứng của `Dog`.

Cũng nên phân biệt:

- `getReturnType()` trả về `Class<?>` của kiểu trả về sau erasure.
- `getGenericReturnType()` trả về `Type`, có thể là `ParameterizedType`, `TypeVariable` hoặc `Class<?>`.
- Với generic method hoặc cầu nối sinh ra bởi compiler, loại method mà bạn đang đọc (bridge hay implementation) có thể làm thông tin kiểu quan sát khác nhau.
- Không nên suy ra kiểu generic cụ thể của **mỗi đối tượng runtime** chỉ từ `Object.getClass()`; erasure vẫn áp dụng.

Trong tiện ích reflection, khi cần tìm một method nghiệp vụ đã ghi đè, nên xem xét cả hierarchy, tên, parameter types, return-type substitutability và bridge methods thay vì chỉ gom theo tên phương thức.

## 17. Khi nào nên thu hẹp kiểu trả về trong thiết kế thực tế?

Hãy xem một API factory cho tài liệu:

```java
abstract class Document {
    public abstract String render();
}

final class HtmlDocument extends Document {
    @Override
    public String render() {
        return "<p>Hello</p>";
    }

    public String contentType() {
        return "text/html";
    }
}

class DocumentFactory {
    public Document create() {
        throw new UnsupportedOperationException();
    }
}

class HtmlDocumentFactory extends DocumentFactory {
    @Override
    public HtmlDocument create() {
        return new HtmlDocument();
    }
}
```

Khi client dùng API tổng quát:

```java
DocumentFactory factory = new HtmlDocumentFactory();
Document document = factory.create();
System.out.println(document.render());
```

Khi client cần thao tác đặc thù:

```java
HtmlDocumentFactory factory = new HtmlDocumentFactory();
HtmlDocument document = factory.create();
System.out.println(document.contentType());
```

Ưu điểm:

1. **Giữ nguyên hợp đồng lớp cha**: mọi factory vẫn bảo đảm trả về `Document`.
2. **Cung cấp thêm thông tin kiểu ở lớp con**: client biết `HtmlDocumentFactory` có thể dùng `HtmlDocument` trực tiếp.
3. **Giảm nhu cầu ép kiểu**: code dùng implementation cụ thể không phải ép `Document` thành `HtmlDocument`.
4. **Giữ đa hình**: dùng factory qua kiểu cha vẫn hoạt động.

Tuy nhiên, không nên thu hẹp return type bằng một kiểu nội bộ chỉ vì có thể. Khi public API công bố `HtmlDocument`, client có thể bị ràng buộc chặt hơn với cấu trúc lớp cụ thể. Nếu mục tiêu là khả năng thay thế implementation, **hợp đồng trả về interface ổn định** hoặc generic abstraction có thể linh hoạt hơn.

### 17.1. Có nên dùng cast để “ép” kiểu trả về hẹp hơn?

```java
DogFactory concrete = new DogFactory();
Dog safe = concrete.create();
```

Đây là cách lấy `Dog` qua hợp đồng kiểu cụ thể. Còn:

```java
AnimalFactory general = concrete;
Dog castDog = (Dog) general.create();
```

Code thứ hai có thể chạy đúng với `DogFactory` hiện tại, nhưng compiler không bảo đảm mọi `AnimalFactory` đều trả `Dog`. Nếu đổi implementation, phép cast có thể gây `ClassCastException`. Hãy ưu tiên dùng chữ ký kiểu đúng thay vì lạm dụng cast ở caller.

## 18. Những hiểu lầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
|---|---|---|
| “Lớp con được trả về bất kỳ kiểu nào miễn `return` biên dịch.” | Sai | Kiểu khai báo của method ghi đè phải tương thích với method gốc |
| “`Integer` có thể ghi đè phương thức trả `Number`.” | Đúng | `Integer <: Number` |
| “`long` có thể ghi đè `int` vì widening.” | Sai | Primitive return trong override phải giống nhau |
| “`Integer` có thể ghi đè `int` nhờ boxing.” | Sai | Wrapper không thay thế primitive trong luật này |
| “`List<Dog>` có thể ghi đè `List<Animal>`.” | Sai | Generic invariance |
| “`List<Dog>` có thể ghi đè `List<? extends Animal>`.” | Đúng | Quan hệ subtype của toàn bộ kiểu generic phù hợp |
| “Gọi qua biến `AnimalFactory` thì biểu thức trả về có kiểu `Dog`.” | Sai | Kiểu biểu thức dựa trên kiểu khai báo receiver ở compile time |
| “Covariant return chỉ áp dụng cho class, không có ở interface.” | Sai | Interface method cũng có thể được triển khai với return type hẹp hơn |
| “Cùng tên/đối số nhưng khác return type thì overload được.” | Sai | Không overload chỉ bằng kiểu trả về |
| “Bridge method có thể xuất hiện khi dùng reflection.” | Đúng | Compiler có thể sinh method tổng hợp để bảo đảm dispatch và tương thích binary |

Khi gặp lỗi biên dịch kiểu “return type is not compatible”, trước tiên hãy kiểm tra **quan hệ subtype giữa hai kiểu trả về đầy đủ**, đặc biệt nếu có generic, wildcard hoặc nhiều interface.

## 19. Bài tập vận dụng

**Tình huống:** Một ứng dụng xử lý hồ sơ có lớp trừu tượng `Record`, lớp con `VerifiedRecord` và nhiều nguồn cung cấp hồ sơ.

### Bài A: Tạo override đồng biến

1. Định nghĩa `class Record` và `class VerifiedRecord extends Record`.
2. Định nghĩa `class RecordSource` có `Record load()`.
3. Tạo `class VerifiedRecordSource extends RecordSource`, override `VerifiedRecord load()` và sử dụng `@Override`.
4. Thử gọi qua biến `RecordSource` và biến `VerifiedRecordSource`. Ghi lại kiểu tĩnh của hai biểu thức `load()` và kiểu thực tế của đối tượng trả về.

### Bài B: Nhận diện trường hợp sai

Cho các chữ ký sau và giải thích trường hợp nào hợp lệ:

```java
// Giả định VerifiedRecord extends Record.

Record load();      // Ở lớp cha
VerifiedRecord load(); // Ở lớp con: hợp lệ.

// Giả định lớp cha có:
// int revision();
// Lớp con cố khai báo:
// long revision();     // Không hợp lệ khi override.

// Giả định lớp cha có:
// java.util.List<Record> loadAll();
// Lớp con cố khai báo:
// java.util.List<VerifiedRecord> loadAll(); // Không hợp lệ.
```

Hãy sửa `loadAll` bằng cách thay hợp đồng lớp cha thành `List<? extends Record>` nếu người gọi chỉ cần đọc phần tử.

### Bài C: Generic và reflection

1. Định nghĩa `interface Provider<T extends Record> { T get(); }`.
2. Tạo `class VerifiedProvider implements Provider<VerifiedRecord>` và triển khai `VerifiedRecord get()`.
3. Gọi `VerifiedProvider.class.getDeclaredMethods()`, xem `getReturnType()` và `isBridge()` của các method tên `get`.
4. Giải thích vì sao compiler có thể sinh bridge, và vì sao ứng dụng không cần gọi bridge trực tiếp.

### Bài D: Thiết kế API

So sánh hai phương án:

- `DocumentFactory.create(): Document`, lớp chuyên biệt trả `HtmlDocument` bằng covariant return.
- `Factory<T extends Document>.create(): T`, và `HtmlFactory implements Factory<HtmlDocument>`.

Chọn một phương án cho API của bạn, giải thích theo **mức trừu tượng mong muốn**, số loại implementation, nhu cầu tái sử dụng và mức độ phụ thuộc giữa các module.

**Tiêu chí tự kiểm tra:** diễn đạt được quan hệ subtype của return type, phân biệt instance overriding với overloading/static hiding, áp dụng đúng luật primitive/generic, hiểu sự khác biệt giữa kiểu tĩnh của lời gọi và giá trị runtime, và biết vai trò của bridge method.

## 20. Ghi nhớ trọng tâm

- **Covariant return type** (có từ Java 5) cho phép phương thức ghi đè dùng **kiểu tham chiếu con** cụ thể hơn kiểu của phương thức bị ghi đè, miễn thỏa *return-type-substitutability*.
- Kiểu trả về hẹp hơn tăng tính tiện lợi cho client của lớp chuyên biệt, nhưng không phá hợp đồng của lớp cha hay interface.
- Kiểu của biểu thức lời gọi được compiler xác định từ **kiểu tĩnh của receiver**; phần thân method thực thi lại dựa vào **kiểu runtime của đối tượng**.
- Primitive và `void` không được thay đổi kiểu trả về khi override; boxing hoặc widening không giúp hợp lệ hóa.
- Generic có luật subtype riêng: `List<Dog>` không phải `List<Animal>`; `List<? extends Animal>` có thể là hợp đồng phù hợp khi cần đọc subtype.
- Interface, generic class, array return type và bridge method là những nơi thường thấy quy tắc này trong Java hiện đại.
- Dùng `@Override`, giữ chữ ký tham số đúng và kiểm tra các giới hạn access, final, checked exceptions khi ghi đè.
- Covariant return giúp **diễn đạt kết quả cụ thể trong hệ thống kiểu**, không phải lý do để cast tùy tiện hoặc công bố lớp triển khai nội bộ ra API.

### Tài liệu chuẩn

- [Java Language Specification, mục 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5)
- [Java Language Specification, mục 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3)
- [Java Language Specification, mục 9.4.1.3 — Requirements in Overriding (Interfaces)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1.3)
- [Java Language Specification, mục 4.10 — Subtyping](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10)
- [Java Language Specification, mục 4.5.1 — Type Arguments and Wildcards](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1)
- [Java API — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html)
