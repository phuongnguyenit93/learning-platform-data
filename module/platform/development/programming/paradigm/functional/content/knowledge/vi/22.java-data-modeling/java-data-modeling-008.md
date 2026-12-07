# Generic, wildcard và quy tắc PECS khi nhận hoặc trả về hàm

Khi làm việc với **hàm bậc cao trong Java**, chúng ta thường muốn truyền một hành vi có sẵn vào phương thức tổng quát: áp dụng một hàm cho danh sách phần tử, kiểm tra điều kiện, chuyển đổi kết quả hoặc trả về một hàm mới đã được cấu hình. Nhưng những phương thức ấy sẽ khó tái sử dụng nếu chỉ chấp nhận đúng một kiểu như **Function<Dog, String>**, trong khi người gọi đang có **Function<Animal, String>** vốn cũng xử lý được mọi Dog.

**Generic**, **wildcard** và quy tắc **PECS (Producer Extends, Consumer Super)** giải quyết vấn đề này theo hướng **an toàn kiểu tĩnh**. Điểm thú vị là một **Function<T,R> đồng thời là consumer của T và producer của R**. Vì thế khi *nhận một hàm làm tham số*, chữ ký thường là **Function<? super T, ? extends R>**, chứ không đơn giản dùng extends cho cả hai vị trí.

Bài thuộc chương **Mô hình dữ liệu Java** trong module **FUNCTIONAL_PROGRAMMING**. Ta học cách thiết kế API phục vụ pure function, dữ liệu bất biến và hợp thành hàm, đồng thời hiểu sự đánh đổi giữa API linh hoạt và độ rõ ràng kiểu. Ví dụ dùng Java 8+ trừ khi có ghi chú khác; không yêu cầu framework lập trình hàm bên ngoài.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **invariance của generic Java** và lý do **Function<Animal,String>** không tự gán được cho **Function<Dog,String>**.
2. Áp dụng PECS khi một cấu trúc **cung cấp dữ liệu**, khi một cấu trúc **nhận dữ liệu**, và khi một **Function nhận T nhưng trả R**.
3. Thiết kế đúng tham số **Function<? super T,? extends R>**, **Predicate<? super T>**, **Consumer<? super T>** hoặc **Supplier<? extends T>**.
4. Phân biệt **wildcard ở tham số nhận hàm** với **kiểu trả về của phương thức tạo hàm**; biết khi nào nên trả **Function<T,R>** chính xác.
5. Đọc những chữ ký thật của **Stream.map**, **Optional.map**, **Function.compose**, **Function.andThen** và **Comparator.comparing**.
6. Phân tích khả năng suy luận kiểu, hạn chế wildcard capture, type erasure và tác dụng phụ trong lambda.
7. Kiểm thử và điều chỉnh một API generic sao cho tái sử dụng tốt mà không phải dùng ép kiểu không an toàn.

## 1. Nền tảng: Generic của Java là bất biến (invariant)

Giả sử **Dog extends Animal**, và mọi Dog đều là một Animal:

~~~java
class Animal {
    private final String name;

    Animal(String name) {
        this.name = name;
    }

    String getName() {
        return name;
    }
}

class Dog extends Animal {
    Dog(String name) {
        super(name);
    }
}
~~~

Ở mức kiểu thông thường:

~~~java
Animal pet = new Dog("Milo"); // Hợp lệ: Dog là Animal.
~~~

Nhưng generic Java **không tự covariant**:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Dog> dogs = new ArrayList<>();

// KHÔNG BIÊN DỊCH:
// List<Animal> animals = dogs;
~~~

Nếu phép gán ấy hợp lệ, người gọi có thể thêm một Animal không phải Dog vào cùng danh sách, phá vỡ lời hứa **List<Dog>**. Vì vậy, mặc định **List<Dog> không phải List<Animal>**.

Điều tương tự áp dụng với Function:

~~~java
import java.util.function.Function;

Function<Animal, String> animalName =
    animal -> animal.getName();

// KHÔNG BIÊN DỊCH:
// Function<Dog, String> dogName = animalName;
~~~

Điều này có vẻ ngược trực giác: **animalName có thể xử lý Dog**, nhưng Java vẫn không cho gán trực tiếp vì hai kiểu generic là hai kiểu khác nhau và **Function<T,R> không khai báo variance ở mức type parameter**.

**Wildcard ở vị trí sử dụng (use-site variance)** cho phép ta diễn đạt sự linh hoạt cần thiết mà không phá an toàn kiểu:

~~~java
Function<? super Dog, ? extends CharSequence> nameOfDog =
    animalName;

CharSequence name = nameOfDog.apply(new Dog("Milo"));
System.out.println(name); // Milo
~~~

Hãy đọc từng phần:

- **? super Dog**: hàm có thể **nhận Dog**, hoặc nhận một kiểu cha của Dog (như Animal, Object).
- **? extends CharSequence**: kết quả là một kiểu con của CharSequence (như String), nên người gọi có thể đọc nó như CharSequence.

Trong ví dụ này, Function<Animal,String> đáp ứng cả hai phía.

## 2. PECS cơ bản: producer extends, consumer super

Quy tắc PECS xuất phát từ **hướng dữ liệu đi qua một API**:

- **Producer** cung cấp giá trị mà ta muốn đọc như T → dùng **? extends T**.
- **Consumer** nhận giá trị T mà ta muốn đưa vào → dùng **? super T**.

Chữ producer/consumer ở đây **mô tả vai trò đối với phương thức đang viết**, không phải tên class. Cùng một cấu trúc có thể được sử dụng theo những vai trò khác nhau.

### 2.1. Nguồn dữ liệu: extends

~~~java
import java.util.List;

static void printAnimalNames(List<? extends Animal> source) {
    for (Animal animal : source) {
        System.out.println(animal.getName());
    }
}

List<Dog> dogs = java.util.Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

printAnimalNames(dogs);
~~~

**List<? extends Animal>** có thể tham chiếu đến List<Animal>, List<Dog> hoặc danh sách của một subtype Animal khác. Đọc phần tử ra dưới kiểu Animal là an toàn.

Nhưng không thể thêm một Animal bất kỳ:

~~~java
static void notAllowed(List<? extends Animal> source) {
    // KHÔNG BIÊN DỊCH:
    // source.add(new Animal("Other"));
}
~~~

Vì biến source có thể đang trỏ đến List<Dog>, việc thêm một Animal không phải Dog sẽ không an toàn. Java cho phép thêm null trong các kiểu List phù hợp, nhưng đó không phải cơ chế nạp dữ liệu hữu ích và không thay đổi ý nghĩa producer.

### 2.2. Đích nhận dữ liệu: super

~~~java
import java.util.List;

static void appendDog(List<? super Dog> target, Dog dog) {
    target.add(dog);
}

List<Animal> animals = new java.util.ArrayList<>();
appendDog(animals, new Dog("Milo"));
~~~

**List<? super Dog>** có thể là List<Dog>, List<Animal> hoặc List<Object>. Tất cả đều có thể **nhận một Dog**.

Khi lấy phần tử từ loại danh sách này, Java chỉ đảm bảo kiểu **Object**:

~~~java
static Object firstOrNull(List<? super Dog> target) {
    return target.isEmpty() ? null : target.get(0);
}
~~~

Vì thật ra danh sách có thể là List<Object> chứa nhiều loại phần tử, Java không thể bảo đảm giá trị lấy ra là Dog.

### 2.3. Bảng PECS

| Vai trò đối với API | Kiểu mẫu | Được bảo đảm |
| --- | --- | --- |
| Cần đọc A từ cấu trúc | List<? extends A> | Lấy ra như A |
| Cần ghi A vào cấu trúc | List<? super A> | Có thể thêm A hoặc subtype |
| Cần cả đọc A chính xác lẫn ghi A | List<A> | Biết loại phần tử cụ thể |
| Không quan tâm loại phần tử | List<?> | Đọc an toàn như Object, không thêm tùy ý |

PECS **không phải lệnh “mọi generic đều thêm wildcard”**. Nếu API cần đọc và ghi cùng một kiểu, dùng tham số kiểu tường minh A thường phù hợp hơn.

## 3. Function có hai chiều: tiêu thụ T, sản xuất R

Giả sử một Function có chữ ký:

~~~java
interface Function<T, R> {
    R apply(T value);
}
~~~

Ở đây **T đi vào Function**, còn **R đi ra khỏi Function**:

~~~text
T  ----[ Function<T,R> ]---->  R
^                             ^
|                             |
Function nhận T               Function trả R
(consumer của T)              (producer của R)
~~~

Vì thế khi phương thức của ta **nhận một hàm để gọi**, hai biến kiểu có hướng ngược nhau:

~~~text
Function<? super T, ? extends R>
          ^             ^
          |             |
   nhận T hoặc cha      trả R hoặc con
~~~

### 3.1. Vì sao cần super ở đầu vào?

Giả sử API sẽ gọi **mapper.apply(dog)**. Một Function nhận Animal vẫn đáp ứng được vì **Dog là Animal**:

~~~java
import java.util.function.Function;

Function<Animal, String> displayAnimal =
    a -> a.getName().toUpperCase();

Function<? super Dog, String> displayDog =
    displayAnimal;

String text = displayDog.apply(new Dog("Milo"));
~~~

Nếu thay bằng **Function<? extends Dog,String>**, hàm có thể thực sự nhận một subtype rất cụ thể của Dog mà ta không biết. Ta **không thể bảo đảm** Dog bất kỳ phù hợp với đầu vào của hàm ấy.

### 3.2. Vì sao cần extends ở kết quả?

API chỉ cần kết quả kiểu **CharSequence**, vậy hàm trả String là hợp lệ:

~~~java
Function<Dog, String> dogLabel =
    dog -> "Dog: " + dog.getName();

Function<Dog, ? extends CharSequence> label =
    dogLabel;

CharSequence result = label.apply(new Dog("Milo"));
~~~

Nếu dùng **? super CharSequence** cho kết quả, Function có thể trả Object; không có bảo đảm Object là CharSequence. Vì vậy **extends** mới đúng cho phía **giá trị được cung cấp**.

### 3.3. Kết hợp cả hai

~~~java
Function<Animal, String> animalName =
    animal -> animal.getName();

Function<? super Dog, ? extends CharSequence> flexible =
    animalName;

CharSequence output = flexible.apply(new Dog("Milo"));
~~~

Đây là **PECS ở hai tham số kiểu của cùng một Function**. Phương thức áp dụng Function không cần biết chính xác nó nhận Animal hay Dog, trả String hay một subtype CharSequence khác; chỉ cần biết **có thể gọi với Dog** và **đọc kết quả như CharSequence**.

## 4. Thiết kế phương thức nhận hàm: từ chữ ký hẹp đến chữ ký linh hoạt

Ta xây dựng một phép map thủ công với Java 8 để quan sát generic:

### 4.1. Phiên bản quá hẹp

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapStrict(
        List<T> values,
        Function<T, R> mapper) {
    List<R> result = new ArrayList<>();
    for (T value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

Chữ ký này hợp lệ và có thể đủ cho nhiều ứng dụng. Tuy nhiên, nó yêu cầu **hai vị trí dùng cùng T/R một cách chính xác**, nên kém linh hoạt hơn khi caller đã có một danh sách subtype và một callback nhận supertype hoặc trả subtype.

### 4.2. Phiên bản áp dụng PECS

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapFlexible(
        List<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();

    for (T value : source) {
        R transformed = mapper.apply(value);
        result.add(transformed);
    }

    return result;
}
~~~

Giải thích theo luồng dữ liệu:

1. **source** là một producer: đọc phần tử như T → **List<? extends T>**.
2. **mapper** nhận T hoặc một kiểu cha của T → **Function<? super T,...>**.
3. **mapper** trả một giá trị thuộc R hoặc subtype R → **Function<...,? extends R>**.
4. **result** được tạo mới với kiểu chính xác List<R> và thuộc quyền quản lý của hàm; không cần wildcard.

### 4.3. Lời gọi sử dụng subtype và supertype

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

Function<Animal, String> getAnimalName =
    animal -> animal.getName();

List<String> names =
    mapFlexible(dogs, getAnimalName);

System.out.println(names); // [Milo, Luna]
~~~

Chữ ký linh hoạt diễn đạt điều mà nghiệp vụ cần: **nguồn cung cấp các Dog** và **callback đủ khả năng xử lý Dog**, chứ không buộc mọi chỗ phải dùng Function<Dog,String>.

Chữ ký này cũng có thể cho ra một loại kết quả rộng hơn:

~~~java
List<CharSequence> labels =
    mapFlexible(dogs, getAnimalName);
~~~

Vì String triển khai CharSequence, Java có thể chọn R phù hợp với kiểu đích List<CharSequence>. Khả năng này vẫn phụ thuộc ràng buộc generic của toàn lời gọi; không nên dựa vào unchecked cast để ép kiểu khi trình biên dịch không tìm được lời giải.

### 4.4. Vì sao không nên chỉ dùng Function<Object,Object>?

~~~java
static List<Object> mapEverything(
        List<Object> values,
        Function<Object, Object> mapper) {
    List<Object> result = new ArrayList<>();
    for (Object value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

Chữ ký này **không nhận được List<Dog>** như List<Object> vì invariance, và làm mất thông tin kết quả. Generic với hai tham số T/R và wildcard theo vị trí vẫn cho phép compiler kiểm tra rằng **R là đúng kiểu caller mong đợi**.

### 4.5. Tính thuần túy không đến từ wildcard

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Function<Animal, String> countedName = animal -> {
    counter.incrementAndGet();
    return animal.getName();
};

List<String> names = mapFlexible(dogs, countedName);
~~~

Kiểu PECS hoàn toàn hợp lệ, nhưng callback cập nhật counter và có **tác dụng phụ**. Wildcard bảo đảm **quan hệ kiểu**, không bảo đảm callback pure, không khởi chạy song song, không tự ngăn dữ liệu mutable hoặc ném ngoại lệ.

## 5. Các functional interface khác nhìn qua quy tắc PECS

Không phải mọi callback đều có hai tham số kiểu như Function<T,R>. Muốn chọn wildcard, hãy nhìn **phương thức SAM (single abstract method)** và hỏi: **giá trị đi vào callback hay đi ra từ callback?**

### 5.1. Consumer: chỉ nhận T, nên dùng super

**Consumer<T>** có SAM:

~~~java
void accept(T value);
~~~

Nếu một API nhận Consumer để đưa Dog vào, callback **chấp nhận Animal** cũng hợp lệ:

~~~java
import java.util.function.Consumer;

static void announceDog(
        Dog dog,
        Consumer<? super Dog> announce) {
    announce.accept(dog);
}

Consumer<Animal> printAnimal =
    animal -> System.out.println(animal.getName());

announceDog(new Dog("Milo"), printAnimal);
~~~

Hàm announceDog có nhiệm vụ **cung cấp Dog cho callback**; nhìn từ **chính Consumer**, nó **tiêu thụ Dog**, nên cần **? super Dog**.

Ví dụ này cũng cho thấy khi nói producer hay consumer phải xác định **vai trò tại vị trí đang xét**. Phương thức ngoài là bên tạo dữ liệu, nhưng kiểu tham số callback mô tả **năng lực nhận dữ liệu** của Consumer.

### 5.2. Supplier: chỉ cung cấp T, nên dùng extends

**Supplier<T>** có SAM:

~~~java
T get();
~~~

Một Supplier tạo Dog có thể dùng ở chỗ chỉ cần Animal:

~~~java
import java.util.function.Supplier;

static Animal obtainAnimal(Supplier<? extends Animal> source) {
    return source.get();
}

Supplier<Dog> createDog = () -> new Dog("Milo");
Animal animal = obtainAnimal(createDog);
~~~

Supplier không nhận Animal để xử lý; nó **trả ra** một giá trị thuộc Animal hoặc subtype. Vì vậy **extends** ở vị trí **kết quả**.

### 5.3. Predicate: nhận T, nên dùng super

**Predicate<T>** nhận T và trả boolean:

~~~java
boolean test(T value);
~~~

Với API cần kiểm tra Dog, một Predicate kiểm tra **Animal** là đủ:

~~~java
import java.util.function.Predicate;

static boolean checkDog(
        Dog dog,
        Predicate<? super Dog> test) {
    return test.test(dog);
}

Predicate<Animal> hasName =
    animal -> !animal.getName().isEmpty();

boolean accepted = checkDog(new Dog("Milo"), hasName);
~~~

Ta không viết **Predicate<? extends Dog>** cho mục tiêu này vì callback có thể chỉ biết nhận một subtype Dog hẹp hơn và không nhận Dog tùy ý.

### 5.4. BiFunction: cả hai đối số đều super, kết quả extends

**BiFunction<A,B,R>** có SAM:

~~~java
R apply(A a, B b);
~~~

Với hai đầu vào cần đưa vào callback, **cả hai đều tiêu thụ dữ liệu**:

~~~java
import java.util.function.BiFunction;

static CharSequence labelDog(
        Dog dog,
        Integer count,
        BiFunction<? super Dog, ? super Integer,
                   ? extends CharSequence> maker) {
    return maker.apply(dog, count);
}

BiFunction<Animal, Number, String> formatter =
    (animal, amount) -> animal.getName() + ": " + amount;

CharSequence text =
    labelDog(new Dog("Milo"), 3, formatter);

System.out.println(text); // Milo: 3
~~~

Formatter nhận Animal và Number (đều là supertype tương ứng), trả String (là subtype CharSequence). Quy tắc áp dụng theo **từng vị trí kiểu**:

~~~text
BiFunction<? super A, ? super B, ? extends R>
                 ^          ^           ^
                 |          |           |
              nhận A     nhận B       trả R
~~~

### 5.5. Comparator: nhận hai giá trị T, nên dùng super

**Comparator<T>** có phương thức so sánh hai T:

~~~java
int compare(T left, T right);
~~~

Nếu ta muốn sắp xếp Dog, Comparator<Animal> cũng có thể so sánh hai Dog:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Dog> dogs = new java.util.ArrayList<>(Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
));

Comparator<Animal> byName =
    (left, right) ->
        left.getName().compareTo(right.getName());

dogs.sort(byName);
~~~

Chữ ký **List.sort(Comparator<? super E>)** cho phép điều đó. Đây là cùng nguyên tắc với Consumer: comparator **nhận giá trị E để so sánh**, không phải sinh ra E.

### 5.6. Bảng tổng hợp giao diện hàm

| Callback | Phương thức chính | Kiểu linh hoạt khi API đưa T vào hoặc lấy R ra |
| --- | --- | --- |
| Function<T,R> | R apply(T) | Function<? super T, ? extends R> |
| Consumer<T> | void accept(T) | Consumer<? super T> |
| Predicate<T> | boolean test(T) | Predicate<? super T> |
| Supplier<R> | R get() | Supplier<? extends R> |
| BiFunction<A,B,R> | R apply(A,B) | BiFunction<? super A, ? super B, ? extends R> |
| Comparator<T> | int compare(T,T) | Comparator<? super T> |

Không dùng tất cả wildcard này một cách máy móc trong **mỗi khai báo biến**. Chúng đặc biệt hữu ích tại **ranh giới API** nhận callback do caller cung cấp, nơi ta muốn chấp nhận nhiều Function/Consumer/Supplier tương thích.

## 6. Khi phương thức trả về một hàm: cân nhắc dùng kiểu chính xác

PECS rất có ích khi **nhận hàm do người gọi cung cấp**. Nhưng nếu **một phương thức tạo và trả về Function** để người gọi tiếp tục sử dụng, chữ ký trả về có wildcard đôi khi khiến API khó hợp thành và khó hiểu hơn.

### 6.1. Factory trả một Function cụ thể

~~~java
import java.util.function.Function;

static Function<Dog, String> dogLabeler(String prefix) {
    return dog -> prefix + dog.getName();
}

Function<Dog, String> label = dogLabeler("Dog: ");
System.out.println(label.apply(new Dog("Milo")));
// Dog: Milo
~~~

Hàm trả về có kiểu **Function<Dog,String>** chính xác: bên gọi biết cần truyền Dog và nhận String. Không có lý do thêm wildcard khi ta đã biết rõ hợp đồng mà factory hứa.

### 6.2. Factory generic nhận một Function linh hoạt rồi trả Function rõ kiểu

~~~java
import java.util.function.Function;

static <T> Function<T, String> createLabeler(
        String prefix,
        Function<? super T, ? extends CharSequence> stringify) {
    return value -> prefix + stringify.apply(value);
}

Function<Animal, String> animalName =
    animal -> animal.getName();

Function<Dog, String> dogLabel =
    createLabeler("Pet: ", animalName);

System.out.println(dogLabel.apply(new Dog("Luna")));
// Pet: Luna
~~~

Vì createLabeler **tiêu thụ Function do caller cung cấp**, tham số của nó dùng PECS. Nhưng chính factory **đảm bảo** rằng Function mới được trả về sẽ nhận T và trả String, nên **Function<T,String>** là hợp đồng đơn giản, chính xác.

### 6.3. Khi chỉ cần chuyển tiếp một Function

~~~java
import java.util.function.Function;

static <T, R> Function<T, R> adapt(
        Function<? super T, ? extends R> mapper) {
    return value -> mapper.apply(value);
}

Function<Animal, String> animalName =
    animal -> animal.getName();

Function<Dog, CharSequence> dogName =
    adapt(animalName);
~~~

Hàm adapt tạo một adapter nhận chính xác T và trả R (có thể là kiểu rộng hơn kết quả thực). Việc này giúp người gọi dùng một **Function<T,R>** rõ ràng mà không cần giữ các capture wildcard trong những bước API tiếp theo.

Adapter không làm thay đổi tính thuần túy của callback gốc, không clone dữ liệu và không tự ghi nhớ kết quả. Mỗi lần gọi Function adapter, callback gốc vẫn được gọi.

### 6.4. Trả trực tiếp kiểu wildcard có thể gây khó sử dụng

~~~java
import java.util.function.Function;

static Function<? super Dog, ? extends CharSequence> looseDogName() {
    Function<Animal, String> name =
        animal -> animal.getName();
    return name;
}

Function<? super Dog, ? extends CharSequence> loose =
    looseDogName();

CharSequence name = loose.apply(new Dog("Milo")); // Hợp lệ.

// KHÔNG BIÊN DỊCH: Java không gán một Function với
// hai wildcard capture vào Function<Dog, CharSequence> chính xác.
// Function<Dog, CharSequence> exact = looseDogName();
~~~

Kiểu trả về wildcard **không sai**: caller vẫn có thể gọi apply(Dog) và lấy CharSequence. Nhưng nó công bố một hợp đồng **ít cụ thể hơn** về loại Function thực, làm người dùng khó gán cho API cần chính xác Function<Dog,CharSequence>.

**Khuyến nghị thiết kế:** ưu tiên **kiểu trả về đủ rõ và ổn định**, như Function<T,R>, nếu phương thức thực sự cung cấp khả năng đó. Dùng wildcard ở kết quả khi cần mô tả một bất biến hoặc giới hạn cố ý, không vì hiểu nhầm rằng PECS bắt buộc ở mọi nơi.

### 6.5. Không phải lúc nào generic return type cũng cần Function

Nếu caller chỉ cần một **giá trị** sau biến đổi, trả R thay vì trả Function:

~~~java
import java.util.function.Function;

static <T, R> R convert(
        T value,
        Function<? super T, ? extends R> converter) {
    return converter.apply(value);
}

String text = convert(new Dog("Milo"),
    (Animal a) -> a.getName());
~~~

Nếu caller cần một **pipeline tái sử dụng**, trả Function. Nếu caller chỉ cần kết quả, API trả R thường đơn giản hơn và bộc lộ ít chi tiết triển khai.

## 7. Hợp thành Function với chữ ký generic an toàn

Hợp thành rất phù hợp để quan sát hướng **đầu vào/đầu ra** vì Function thứ nhất **tạo ra** giá trị mà Function thứ hai **nhận vào**.

### 7.1. andThen và compose trong thư viện Java

Với Function<T,R>:

~~~java
<V> Function<T, V> andThen(
        Function<? super R, ? extends V> after);

<V> Function<V, R> compose(
        Function<? super V, ? extends T> before);
~~~

Đọc theo PECS:

- **andThen(after)**: Function hiện tại trả R, vậy after phải **nhận được R** → **? super R**. Kết quả của after dùng như V → **? extends V**.
- **compose(before)**: before nhận V để xử lý trước → **? super V**; before phải **trả một giá trị dùng được như T** → **? extends T**.

~~~text
Function<T,R>.andThen(Function<? super R,? extends V>)

T ---> R ---> V

Function<T,R>.compose(Function<? super V,? extends T>)

V ---> T ---> R
~~~

### 7.2. Ví dụ dùng kiểu cha ở bước sau

~~~java
import java.util.function.Function;

Function<Dog, String> readName =
    Dog::getName;

Function<CharSequence, Integer> countChars =
    chars -> chars.length();

Function<Dog, Integer> nameLength =
    readName.andThen(countChars);

System.out.println(nameLength.apply(new Dog("Milo"))); // 4
~~~

Đầu ra String của readName là một CharSequence; Function ở bước sau **nhận CharSequence** nên có thể xử lý String.

### 7.3. Ví dụ dùng kiểu cha ở bước trước

~~~java
Function<Dog, String> readName = Dog::getName;
Function<Animal, Dog> toDog = animal -> new Dog(animal.getName());

Function<Animal, String> nameFromAnimal =
    readName.compose(toDog);

System.out.println(
    nameFromAnimal.apply(new Animal("Luna"))
); // Luna
~~~

Trong ví dụ này, toDog nhận Animal và trả Dog, phù hợp kiểu đầu vào Dog mà readName yêu cầu. Không cần cast Function<Animal,Dog> sang Function<Animal,Animal>.

### 7.4. Tự viết hàm hợp thành generic

~~~java
import java.util.function.Function;

static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    return value -> second.apply(first.apply(value));
}

Function<Animal, String> getName = Animal::getName;
Function<CharSequence, Integer> count = CharSequence::length;

Function<Dog, Integer> dogNameLength =
    chain(getName, count);
~~~

Chữ ký của chain nhận **hai callback linh hoạt**, rồi trả về một Function **nhận chính xác A và trả C**. Đây là mẫu hữu ích khi viết một thư viện chuyển đổi dữ liệu thuần túy.

Nhưng không cần viết lại Function.andThen trong dự án nếu API chuẩn đã đáp ứng. Ví dụ chain nhằm **làm rõ cơ chế PECS**, không khuyến nghị tạo wrapper dư thừa.

## 8. PECS đồng thời cho nguồn, đích và hàm chuyển đổi

Một tác vụ thực tế thường không chỉ nhận callback, mà còn nhận **nguồn dữ liệu** và **đích nhận kết quả**.

~~~java
import java.util.Collection;
import java.util.function.Function;

static <A, B> void transferMapped(
        Iterable<? extends A> source,
        Collection<? super B> destination,
        Function<? super A, ? extends B> mapper) {
    for (A item : source) {
        destination.add(mapper.apply(item));
    }
}
~~~

Theo luồng giá trị:

~~~text
Iterable<? extends A>
       |
       | tạo A
       v
Function<? super A, ? extends B>
       |
       | tạo B
       v
Collection<? super B>
       |
       | nhận B
       v
    Lưu kết quả
~~~

### 8.1. Gọi với Dog, Animal và Object

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.function.Function;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

Function<Animal, String> getName = Animal::getName;
Collection<Object> output = new ArrayList<>();

transferMapped(dogs, output, getName);

System.out.println(output); // [Milo, Luna]
~~~

Các kiểu không cần đồng nhất tuyệt đối:

- **List<Dog>** có thể cung cấp A = Dog (hoặc A phù hợp hơn).
- **Function<Animal,String>** có thể nhận Dog và trả String.
- **Collection<Object>** có thể nhận String vì String là Object.

### 8.2. Vì sao không dùng Collection<? extends B> làm đích?

~~~java
static <B> void cannotAppend(
        Collection<? extends B> destination,
        B value) {
    // KHÔNG BIÊN DỊCH:
    // destination.add(value);
}
~~~

Destination là nơi **tiêu thụ B**. Nếu dùng extends, Java không biết subtype cụ thể được lưu bên trong, nên không cho thêm một B tùy ý.

### 8.3. Vì sao không dùng Iterable<? super A> làm nguồn?

~~~java
static <A> void cannotReadAsA(
        Iterable<? super A> source) {
    for (Object item : source) {
        // Chỉ chắc chắn đọc được Object.
    }
}
~~~

Với **? super A**, phần tử có thể là Object thuộc nhiều loại. Muốn lấy ra A an toàn, **? extends A** là lựa chọn tự nhiên.

### 8.4. Hướng đọc/ghi không thay đổi dù API dùng lambda

Thay mapper từ lambda sang method reference không thay đổi hướng dữ liệu:

~~~java
Collection<Object> result = new ArrayList<>();
transferMapped(dogs, result, Animal::getName);
~~~

Điều quan trọng là **chữ ký đầu vào/đầu ra của callback**, không phải cú pháp callback là lambda, method reference hay anonymous class.

## 9. Đọc chữ ký PECS trong API Java chuẩn

Những quy tắc vừa xây dựng không phải một mẹo riêng cho hàm tự viết. Thư viện Java sử dụng chúng ở nhiều phương thức trọng tâm của lập trình hàm.

### 9.1. Stream.map

Với **Stream<T>**, chữ ký của map là:

~~~java
<R> Stream<R> map(
        Function<? super T, ? extends R> mapper);
~~~

Đọc thành lời: Stream cung cấp phần tử T cho mapper; mapper được phép **nhận T hoặc supertype T**, và được phép **trả R hoặc subtype R**.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Dog> dogs = Arrays.asList(new Dog("Milo"), new Dog("Luna"));
Function<Animal, String> animalName = Animal::getName;

List<String> names = dogs.stream()
    .map(animalName)
    .collect(Collectors.toList());

System.out.println(names); // [Milo, Luna]
~~~

Nếu map chỉ nhận **Function<Dog,String>**, một Function<Animal,String> như animalName sẽ khó tái sử dụng. Wildcard PECS ở API thư viện khắc phục điều đó.

### 9.2. Optional.map

Với **Optional<T>**, Java có chữ ký:

~~~java
<U> Optional<U> map(
        Function<? super T, ? extends U> mapper);
~~~

~~~java
import java.util.Optional;
import java.util.function.Function;

Optional<Dog> maybeDog =
    Optional.of(new Dog("Milo"));

Function<Animal, String> animalName =
    Animal::getName;

Optional<String> name = maybeDog.map(animalName);
System.out.println(name); // Optional[Milo]
~~~

Optional.map chỉ gọi mapper khi có giá trị. Theo hợp đồng Optional, nếu mapper trả null, kết quả là Optional.empty(). Nhưng **Optional.map không bắt mọi ngoại lệ**; nếu mapper ném lỗi runtime, lỗi vẫn lan truyền.

### 9.3. Stream.flatMap: nhiều tầng generic

Với Stream<T>, chữ ký được mô tả như sau:

~~~java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper);
~~~

Có hai tầng producer:

1. **Function** nhận T → **? super T**.
2. **Function** trả một Stream có thể cung cấp các giá trị subtype R → **? extends Stream<? extends R>**.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

List<CharSequence> names = dogs.stream()
    .flatMap(dog -> Stream.of(dog.getName()))
    .collect(Collectors.toList());

System.out.println(names); // [Milo, Luna]
~~~

Mỗi Dog tạo một Stream<String>; String là subtype CharSequence, nên có thể gộp thành Stream<CharSequence> theo ngữ cảnh kiểu thích hợp.

**Đừng nhầm wildcard với flatMap:** Wildcard làm chữ ký **chấp nhận nhiều kiểu liên quan an toàn**, còn flatMap thực hiện **gộp một tầng cấu trúc Stream**. Đó là hai khái niệm độc lập.

### 9.4. Comparator.comparing

Một overload của Comparator.comparing có chữ ký:

~~~java
static <T, U extends Comparable<? super U>>
Comparator<T> comparing(
    Function<? super T, ? extends U> keyExtractor);
~~~

Ở đây:

- **keyExtractor** nhận T, trả U → dùng **Function<? super T,? extends U>**.
- Ràng buộc **U extends Comparable<? super U>** cho phép so sánh khóa kiểu U với những giá trị U khác, kể cả khi Comparable được định nghĩa trên một kiểu cha phù hợp.

~~~java
import java.util.Comparator;

Comparator<Dog> dogsByName =
    Comparator.comparing(Animal::getName);
~~~

Với Animal::getName, trình biên dịch có thể dùng method reference nhận Animal để trích khóa String từ Dog.

### 9.5. Function.compose và andThen

Các chữ ký sau cũng là ví dụ PECS rất rõ:

~~~java
// Trong Function<T, R>:
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before);

<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after);
~~~

**compose**: before phải **trả được T**, nên kết quả của before là **? extends T**. **andThen**: after phải **nhận được R**, nên đầu vào after là **? super R**.

Điều này liên kết quy tắc PECS với **thứ tự hợp thành**:

~~~text
before : V -> T
current: T -> R
after  : R -> X

current.compose(before)   : V -> R
current.andThen(after)    : T -> X
~~~

### 9.6. Predicate.and và Consumer.andThen

Các phương thức kết hợp cùng loại cũng dùng wildcard:

~~~java
// Trong Predicate<T>:
Predicate<T> and(Predicate<? super T> other);

// Trong Consumer<T>:
Consumer<T> andThen(Consumer<? super T> after);
~~~

Với Predicate, phép and đánh giá điều kiện đầu trước và **short-circuit** nếu false. Với Consumer, andThen thực hiện hai hành động theo thứ tự trên **cùng giá trị T**, không chuyển kết quả của Consumer đầu tiên cho Consumer thứ hai vì Consumer trả void.

PECS chỉ hỗ trợ **đúng kiểu** của callback thứ hai; thứ tự và cách thực thi vẫn do hợp đồng từng phương thức quyết định.

## 10. Suy luận kiểu, wildcard capture và giới hạn

### 10.1. Java không tự khai báo variance trên Function

Trong một số ngôn ngữ có generic declaration-site variance, có thể đánh dấu tham số đầu vào **contravariant** và tham số kết quả **covariant** ngay trong khai báo kiểu hàm. Java thường diễn đạt nhu cầu này bằng **wildcard tại vị trí sử dụng**.

~~~java
Function<Animal, String> animalName = Animal::getName;

// KHÔNG BIÊN DỊCH vì generic bất biến:
// Function<Dog, CharSequence> direct = animalName;

// Hợp lệ qua wildcard:
Function<? super Dog, ? extends CharSequence> flexible =
    animalName;
~~~

Đừng nhầm **gán kiểu generic** với **gọi hàm**. Một Function<Animal,String> gọi với Dog là hợp lệ; việc nó không gán thẳng thành Function<Dog,CharSequence> là quy tắc về **kiểu tham chiếu generic**.

### 10.2. Wildcard không phải một type parameter có tên

**? extends T** nói rằng có một kiểu cụ thể chưa biết nằm dưới T; **? super T** nói rằng có một kiểu cụ thể chưa biết nằm trên T. Dấu hỏi **không hứa hai vị trí khác nhau có cùng kiểu**.

~~~java
import java.util.List;

static void cannotMove(List<?> source, List<?> target) {
    // Không thể bảo đảm kiểu phần tử tương thích:
    // target.add(source.get(0)); // KHÔNG BIÊN DỊCH.
}
~~~

Nếu phương thức cần bảo đảm **cùng một kiểu T được đọc ở một nơi và ghi ở nơi khác**, dùng generic có tên:

~~~java
import java.util.List;

static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> target) {
    if (!source.isEmpty()) {
        target.add(source.get(0));
    }
}
~~~

Ở đây **T** tạo liên hệ giữa nguồn và đích; extends/super xác định đúng hướng truyền dữ liệu. Wildcard riêng lẻ không thể thay thế hoàn toàn vai trò của type variable có tên.

### 10.3. Wildcard capture và helper generic

Đôi khi Java không thể trực tiếp gán lại một phần tử từ List<?> vào chính danh sách, dù thao tác đó hợp logic. Ta có thể để một helper generic **đặt tên cho capture**:

~~~java
import java.util.List;

static void replaceFirstWithItself(List<?> values) {
    replaceCaptured(values);
}

private static <T> void replaceCaptured(List<T> values) {
    if (!values.isEmpty()) {
        T first = values.get(0);
        values.set(0, first);
    }
}
~~~

Vì **T** biểu diễn một kiểu phần tử cố định trong helper, get và set có quan hệ kiểu chính xác. Đây là ví dụ về **wildcard capture conversion**, không phải ép kiểu runtime hoặc thủ thuật bỏ qua type safety.

Tuy nhiên, helper này chỉ minh họa nguyên lý: việc gán lại cùng phần tử không đem lại giá trị nghiệp vụ. Trong code thật, chỉ dùng wildcard capture khi chữ ký API thực sự đòi hỏi.

### 10.4. Wildcard quá phức tạp có thể làm suy luận khó đọc

Chữ ký càng nhiều lớp, compiler càng phải giải quyết nhiều ràng buộc:

~~~java
static <A, B, C> java.util.function.Function<A, C> chain(
        java.util.function.Function<? super A, ? extends B> f,
        java.util.function.Function<? super B, ? extends C> g) {
    return a -> g.apply(f.apply(a));
}
~~~

Nếu lời gọi không suy ra kiểu như mong muốn, hãy thử:

1. **Khai báo biến trung gian có kiểu**, ví dụ Function<Animal,String>.
2. **Ghi kiểu đích** cho giá trị nhận, ví dụ Function<Dog,Integer>.
3. **Dùng type witness** khi API generic hỗ trợ, thay vì cast unchecked.
4. **Tách một lambda phức tạp** thành Function có chữ ký rõ.
5. **Xem lại thiết kế API**: đôi khi wildcard không cần thiết đang làm mờ quan hệ T/R.

Chỉ khi cần mô hình hóa thật sự mới nên tăng mức tổng quát. Một API dễ đọc với hợp đồng đủ linh hoạt thường có giá trị hơn chữ ký tối đa hóa mọi wildcard.

## 11. Type erasure, bất biến và tác dụng phụ

### 11.1. Generic và wildcard chủ yếu được kiểm tra ở compile time

Java generic sử dụng **type erasure**: nhiều thông tin tham số kiểu không được giữ như một đối tượng kiểu cụ thể tại runtime.

~~~java
import java.util.List;

static void inspect(List<? extends Animal> values) {
    System.out.println(values.getClass().getName());
}
~~~

Không thể dựa vào **instanceof List<Dog>** để phân loại chính xác tham số generic ở runtime:

~~~java
// KHÔNG BIÊN DỊCH:
// if (values instanceof List<Dog>) { ... }
~~~

Thông tin wildcard không biến thành phép kiểm tra runtime giúp phát hiện mọi kiểu dữ liệu sai do nguồn bên ngoài hoặc raw type gây ra.

### 11.2. Dùng raw type và unchecked cast có thể phá an toàn kiểu

~~~java
import java.util.ArrayList;
import java.util.List;

List<Dog> dogs = new ArrayList<>();

// Code legacy dùng raw type có thể bỏ qua nhiều kiểm tra:
// List raw = dogs;
// raw.add(new Animal("Not a dog"));
~~~

Compiler có thể cảnh báo **unchecked/rawtypes**, nhưng code vẫn có nguy cơ **ClassCastException** khi lấy giá trị. Đừng dùng raw type hoặc cast unchecked chỉ để né một lỗi suy luận có thể giải bằng PECS đúng hướng.

### 11.3. Readonly không tự có trong List

Một tham số **List<? extends Animal>** không đồng nghĩa danh sách không thể bị sửa bởi mọi tham chiếu:

~~~java
List<Dog> dogs = new ArrayList<>();
List<? extends Animal> view = dogs;

dogs.add(new Dog("Milo")); // Sửa qua tham chiếu gốc.
Animal first = view.get(0);
~~~

PECS hạn chế **những thao tác được phép qua biến view**, không làm object bất biến. Nếu API cần dữ liệu snapshot, hãy xác định việc sao chép, ownership, unmodifiable wrapper hoặc cấu trúc bất biến phù hợp.

### 11.4. API tổng quát không tự bảo đảm pure function

~~~java
static <T, R> R applyOnce(
        T value,
        java.util.function.Function<? super T, ? extends R> fn) {
    return fn.apply(value);
}
~~~

Chữ ký này không nói callback có ghi log, dùng đồng hồ, mutate state hay gửi HTTP hay không. Nếu logic nghiệp vụ cần tính thuần túy để suy luận và kiểm thử, phải thiết kế **quy ước hiệu ứng và ranh giới I/O** ngoài hệ thống kiểu Function chuẩn của Java.

Không nên nhầm “có generic đẹp” với “không có tác dụng phụ” hoặc “luôn thread-safe”. An toàn kiểu và tính thuần túy là hai tính chất khác nhau.

## 12. Quy trình chọn generic/wildcard cho API có hàm

Khi viết một phương thức nhận/trả callback, thực hiện theo thứ tự:

1. **Viết SAM của callback**: A apply(T), void accept(T), R get(), v.v.
2. **Xác định dữ liệu nào được gọi vào callback**: các tham số mà API cung cấp cho lambda → **? super T**.
3. **Xác định dữ liệu nào được callback cung cấp cho API**: kết quả mà API đọc như R → **? extends R**.
4. **Kiểm tra nguồn/đích khác trong API**: nguồn Iterable<? extends T>, đích Collection<? super R>.
5. **Dùng type parameter có tên khi cần liên hệ nhiều vị trí**: <T,R> nối loại phần tử nguồn và kết quả callback.
6. **Chọn kiểu trả về của phương thức công bố API**: ưu tiên List<R>, R, Function<T,R> nếu đúng hợp đồng cụ thể; wildcard chỉ khi có lý do.
7. **Thử với subtype/supertype**: List<Dog>, Function<Animal,String>, Collection<Object> có hoạt động không?
8. **Thử trường hợp sai**: Function<Cat,String> không được chấp nhận nếu phương thức sẽ truyền Dog.
9. **Xem xét lỗi và hiệu ứng**: null, exception, mutable state, parallel stream; wildcard không giải quyết chúng.

### Cây suy luận nhanh

~~~mermaid
flowchart TD
    A["Giá trị loại T tại vị trí này dùng để làm gì?"] --> B{"API đọc ra như T?"}
    B -->|Có| C["Producer: ? extends T"]
    B -->|Không| D{"API đưa T vào?"}
    D -->|Có| E["Consumer: ? super T"]
    D -->|Không| F["Có cần quan hệ kiểu chính xác?"]
    F -->|Có| G["Dùng type variable T"]
    F -->|Không| H["Xem xét wildcard ?"]
    C --> I["Với Function: T đầu vào là super"]
    E --> I
    I --> J["R đầu ra của Function là extends"]
~~~

Sơ đồ là gợi ý nhận diện **hướng sử dụng**, không phải luật cú pháp áp dụng bất kể ngữ cảnh. Khi một phương thức vừa đọc vừa ghi cùng kiểu, cần **định nghĩa quan hệ kiểu chặt hơn** thay vì cố gán mọi vị trí thành extends/super.

### Bảng quyết định cuối

| Mục đích | Chữ ký phù hợp thường gặp |
| --- | --- |
| Duyệt các Animal từ nhiều loại danh sách con | Iterable<? extends Animal> |
| Đưa Dog vào một collection bất kỳ có thể chứa Dog | Collection<? super Dog> |
| Nhận hàm biến T thành R | Function<? super T, ? extends R> |
| Nhận điều kiện cho T | Predicate<? super T> |
| Nhận lệnh xử lý T | Consumer<? super T> |
| Nhận nguồn tạo giá trị R | Supplier<? extends R> |
| Nhận hàm hai đối số A/B, trả R | BiFunction<? super A, ? super B, ? extends R> |
| Trả một Function do factory tạo có hợp đồng rõ | Function<T,R> |
| Trả tập dữ liệu kết quả mới | List<R> hoặc kiểu kết quả cụ thể khác |

**PECS là quy tắc diễn giải hướng dữ liệu, không phải một cú pháp thần kỳ**. Việc biết phương thức *sử dụng* callback thế nào là quan trọng hơn việc ghi nhớ hàng loạt dấu hỏi.

## 13. Ví dụ Java hoàn chỉnh: generic API nhận và trả về hàm

Ví dụ dưới đây có thể được đặt trong file **PecsDemo.java** và biên dịch với Java 8+. Nó cho thấy **một hàm nhận Animal** có thể xử lý **danh sách Dog**, và một factory nhận callback linh hoạt nhưng trả **Function<Dog,String>** rõ kiểu:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

public final class PecsDemo {
    static class Animal {
        private final String name;

        Animal(String name) {
            this.name = name;
        }

        String getName() {
            return name;
        }
    }

    static final class Dog extends Animal {
        Dog(String name) {
            super(name);
        }
    }

    static <T, R> List<R> mapFlexible(
            List<? extends T> source,
            Function<? super T, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    static <T> Function<T, String> createLabeler(
            String prefix,
            Function<? super T, ? extends CharSequence> toText) {
        return value -> prefix + toText.apply(value);
    }

    static void consumeDog(
            Dog value,
            Consumer<? super Dog> consumer) {
        consumer.accept(value);
    }

    static Animal obtainAnimal(
            Supplier<? extends Animal> supplier) {
        return supplier.get();
    }

    public static void main(String[] args) {
        List<Dog> dogs = Arrays.asList(
            new Dog("Milo"),
            new Dog("Luna")
        );

        Function<Animal, String> getName = Animal::getName;
        List<String> names = mapFlexible(dogs, getName);

        if (!names.equals(Arrays.asList("Milo", "Luna"))) {
            throw new AssertionError("Kết quả map không đúng");
        }

        Function<Dog, String> dogLabel =
            createLabeler("Pet: ", getName);

        if (!"Pet: Milo".equals(dogLabel.apply(dogs.get(0)))) {
            throw new AssertionError("Factory không đúng");
        }

        Consumer<Animal> showName =
            animal -> System.out.println(animal.getName());
        consumeDog(dogs.get(1), showName); // Luna

        Supplier<Dog> newDog =
            () -> new Dog("Nova");
        Animal created = obtainAnimal(newDog);
        System.out.println(created.getName()); // Nova

        System.out.println(names); // [Milo, Luna]
    }
}
~~~

**Điểm kiểm tra:** Compiler cho phép dùng Function<Animal,String> ở nơi API **đưa Dog vào callback**. Nó cũng cho phép dùng Supplier<Dog> ở nơi API **đọc một Animal từ callback**. Không có cast unchecked, không phải giả định mọi Function đều có kiểu Object và không cần dùng framework riêng.

Đối với đoạn map, khi callback và dữ liệu đều thuần túy, API dễ suy luận: mỗi phần tử được biến đổi và kết quả được tập hợp vào một danh sách mới. Nhưng bản thân **generic và wildcard không chứng minh callback thuần túy**; nếu getName hoặc callback khác có I/O, tác dụng phụ vẫn xảy ra khi được gọi.

## 14. Những hiểu nhầm hay gặp

### 14.1. “Dog extends Animal nên Function<Dog,R> cũng extends Function<Animal,R>”

Sai. Function<Dog,R> **chỉ nhận Dog**; nó không hứa nhận một Animal bất kỳ. Ngược lại, Function<Animal,R> xử lý được Dog nhưng Java vẫn yêu cầu wildcard hoặc adapter để công bố quan hệ kiểu ở vị trí sử dụng.

### 14.2. “Mọi tham số generic đều dùng ? extends”

Sai. Một Consumer<? extends Dog> có thể thực sự nhận một subtype Dog không biết trước; caller không thể yên tâm đưa Dog tùy ý vào. **Input của callback dùng super** khi caller sẽ truyền Dog.

### 14.3. “Kết quả Function dùng ? super vì trả về cho caller”

Sai. Khi API gọi callback, **Function là producer của kết quả R**; để đọc kết quả như R phải dùng **? extends R**. Dùng super có thể trả một kiểu cha quá rộng.

### 14.4. “Đã dùng wildcard thì không cần tham số T/R”

Sai. Các type variable **T/R** giúp nối quan hệ giữa nguồn, hàm biến đổi và đích. Dấu hỏi chỉ mô tả **giới hạn kiểu ở một vị trí** chứ không tự đặt tên mối liên hệ giữa nhiều vị trí.

### 14.5. “Trả về Function<?,?> luôn linh hoạt nhất”

Không hẳn. **Function<?,?>** thiếu thông tin để caller an toàn gọi apply với một giá trị cụ thể khác null. Một factory biết rõ nhận Dog và trả String thường nên trả **Function<Dog,String>**; wildcards rộng quá mức có thể làm giảm tính hữu ích của API.

### 14.6. “List<? extends Animal> là bất biến”

Sai. Hạn chế ghi qua **một tham chiếu kiểu wildcard** không đồng nghĩa object không thể bị sửa qua tham chiếu khác.

### 14.7. “Generic sẽ kiểm tra mọi kiểu ở runtime”

Sai. **Type erasure**, raw type, phản chiếu hoặc dữ liệu bên ngoài có thể khiến runtime vẫn phải kiểm tra schema và xử lý lỗi. Compiler không thay thế xác thực đầu vào không tin cậy.

### 14.8. “PECS làm callback an toàn chạy song song”

Sai. Wildcard không xử lý shared mutable state, ngoại lệ, race condition, idempotency hoặc thứ tự gọi. Đặc biệt với Stream.parallel(), hãy xét tính thuần túy và thread safety của callback.

### 14.9. “Càng nhiều wildcard càng tốt”

Không đúng. Wildcard có giá trị khi chúng mở rộng **sự linh hoạt có ích, có lý do**. Nếu một phương thức trả về object mới với kiểu xác định, hãy trả kiểu cụ thể cho người dùng thay vì bắt họ xử lý wildcard capture không cần thiết.

## 15. Bài tập thực hành

### Bài 1 — Phân loại producer và consumer

Với các hoạt động dưới đây, xác định dùng **? extends** hay **? super**:

1. Phương thức đọc Animal từ List có thể chứa Dog.
2. Phương thức thêm Dog vào List có thể chứa Animal.
3. Phương thức gọi callback với Dog.
4. Phương thức nhận một callback không có đối số, kỳ vọng được trả Animal.

Giải thích hướng dữ liệu trong từng tình huống.

### Bài 2 — Chọn kiểu Function chính xác

Một API nhận các giá trị kiểu T, đưa mỗi giá trị cho callback và đọc kết quả như R. Hãy chọn trong bốn kiểu:

~~~java
Function<T, R>
Function<? extends T, ? super R>
Function<? super T, ? extends R>
Function<? super R, ? extends T>
~~~

Kiểu nào **linh hoạt nhất mà vẫn an toàn** trong tình huống này? Nêu lý do từng wildcard.

### Bài 3 — Suy luận subtype và supertype

Cho:

~~~java
class Animal {}
class Dog extends Animal {}

Function<Animal, String> name = animal -> "Animal";
~~~

Hãy giải thích:

1. Có thể gọi **name.apply(new Dog())** không?
2. Có thể gán trực tiếp **Function<Dog,String> exact = name** không?
3. Có thể gán **Function<? super Dog,? extends CharSequence> flexible = name** không?
4. Vì sao kết quả flexible.apply(new Dog()) chỉ được compiler đảm bảo như CharSequence?

### Bài 4 — Hoàn thành API biến đổi danh sách

Hãy điền wildcard còn thiếu:

~~~java
static <T, R> List<R> mapAll(
        List<? ... T> source,
        Function<? ... T, ? ... R> mapper) {
    List<R> result = new ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
~~~

Viết một lời gọi sử dụng **List<Dog>** và **Function<Animal,String>** mà không cast.

### Bài 5 — Chọn chữ ký factory

Một factory nhận **String prefix** và **Function<? super T, ? extends CharSequence> stringify**, sau đó trả một callback dùng được với T để tạo nhãn String.

Hãy xác định kiểu trả về phù hợp:

~~~java
Function<T, String>
Function<? super T, ? extends CharSequence>
Function<?, ?>
~~~

Trong trường hợp factory hứa rõ đầu vào/đầu ra, vì sao kiểu chính xác thường tốt hơn kiểu wildcard?

### Bài 6 — Consumer và Supplier

Cho:

~~~java
Consumer<Animal> printAnimal =
    animal -> System.out.println(animal);
Supplier<Dog> createDog =
    () -> new Dog();
~~~

Hãy viết hai phương thức:

- **processDog(Dog, ...)** có thể nhận printAnimal.
- **readAnimal(...)** có thể nhận createDog và trả Animal.

Giải thích tại sao **hai wildcard phải đi ngược chiều nhau**.

### Bài 7 — BiFunction có ba hướng kiểu

Một phương thức nhận **Dog**, **Integer** và một callback tạo **CharSequence**. Callback thực tế là **BiFunction<Animal,Number,String>**.

Hãy viết chữ ký BiFunction cho phép truyền callback ấy mà vẫn giữ an toàn kiểu. Giải thích vị trí **? super** và **? extends**.

### Bài 8 — Tự đọc API chuẩn

Không tra cứu tài liệu, hãy suy luận từ PECS vì sao:

~~~java
Stream<T>.map(Function<? super T, ? extends R>)
Optional<T>.map(Function<? super T, ? extends U>)
Function<T,R>.andThen(Function<? super R, ? extends V>)
~~~

đều có mẫu **đầu vào super, kết quả extends** cho callback.

### Bài 9 — Nguồn, đích và mapper

Hoàn thành chữ ký:

~~~java
static <A, B> void transfer(
        Iterable<? ... A> source,
        Collection<? ... B> target,
        Function<? ... A, ? ... B> mapper);
~~~

Vì sao **Collection<Object>** có thể làm đích nhận kết quả String?

### Bài 10 — Wildcard ở kiểu trả về

Một phương thức trả **Function<? super Dog,? extends CharSequence>**. Người gọi có thể truyền Dog cho apply và nhận CharSequence. Nhưng tại sao không thể gán chắc chắn sang **Function<Dog,CharSequence>**?

Hãy đề xuất chữ ký trả về đơn giản hơn nếu factory thật sự tạo được hàm nhận Dog và trả String.

### Bài 11 — Wildcard capture

Tại sao phương thức có hai tham số **List<?> source** và **List<?> target** không thể mặc định đưa phần tử source.get(0) vào target.add(...)?

Viết lại bằng **<T>**, **List<? extends T>** và **List<? super T>** để bảo đảm hai bên tương thích.

### Bài 12 — Tổng quát hóa có chừng mực

Nhận xét hai API:

~~~java
static <T, R> R convert(
    T value,
    Function<? super T, ? extends R> mapper);

static Function<? super Dog, ? extends CharSequence>
    makeDogLabeler(String prefix);
~~~

API nào sử dụng wildcard hữu ích hơn? Có nên đổi API thứ hai thành **Function<Dog,String>** nếu triển khai thực sự có hợp đồng đó?

### Bài 13 — Kiểu an toàn và tính thuần túy

Một callback nhận Animal, tăng counter toàn cục rồi trả tên String. Nó hoàn toàn phù hợp kiểu **Function<? super Dog,? extends CharSequence>**. Có thể coi callback là pure function hay mặc định dùng trong parallel stream không? Nêu ranh giới giữa **type safety** và **effect safety**.

### Bài 14 — Phát hiện sai lầm

Cho một API có đầu vào Dog và đầu ra CharSequence. Hãy sửa:

~~~java
static CharSequence use(
    Dog dog,
    Function<? extends Dog, ? super CharSequence> wrong) {
    // Không thể gọi apply(dog) và đọc CharSequence an toàn.
    return null;
}
~~~

Giải thích riêng vì sao mỗi wildcard sai hướng.

### Bài 15 — Thiết kế API hợp thành

Viết helper tổng quát nhận hai hàm liên tiếp **A → B** và **B → C** theo quy tắc PECS, trả **Function<A,C>**. Có thể dùng helper với:

- Function<Animal,String> lấy tên,
- Function<CharSequence,Integer> lấy độ dài,
- Và muốn tạo Function<Dog,Integer> không?

Hãy lập sơ đồ dòng giá trị A -> B -> C.

## 16. Gợi ý đáp án và cách tự kiểm tra

**Bài 1.** (1) List<? extends Animal>, vì danh sách **cung cấp Animal**; (2) List<? super Dog>, vì danh sách **nhận Dog**; (3) Consumer<? super Dog> hoặc Function<? super Dog,...>, vì callback **nhận Dog**; (4) Supplier<? extends Animal>, vì callback **trả Animal hoặc subtype**.

**Bài 2.** **Function<? super T, ? extends R>**. Phía input cần nhận T (hoặc supertype T); phía output cần cung cấp R (hoặc subtype R). Chữ ký Function<T,R> an toàn nhưng hạn chế hơn trong tương quan subtype/supertype.

**Bài 3.** (1) Có: Animal nhận Dog. (2) Không: Java generic invariant. (3) Có: Animal là supertype Dog, String là subtype CharSequence. (4) Vì wildcard **? extends CharSequence** không hứa chính xác String, nên người gọi chỉ được đảm bảo kết quả là CharSequence.

**Bài 4.** Chữ ký:

~~~java
static <T, R> List<R> mapAll(
        List<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();
    for (T value : source) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

Ví dụ **List<String> names = mapAll(dogs, animalName)**, với dogs là List<Dog> và animalName là Function<Animal,String>.

**Bài 5.** **Function<T,String>**. Factory biết Function tạo ra luôn nhận T và trả String, nên không cần làm người gọi xử lý wildcard capture không cần thiết. Input của factory vẫn có thể dùng Function<? super T,? extends CharSequence>.

**Bài 6.** Ví dụ:

~~~java
static void processDog(
        Dog dog, Consumer<? super Dog> consumer) {
    consumer.accept(dog);
}

static Animal readAnimal(
        Supplier<? extends Animal> supplier) {
    return supplier.get();
}
~~~

Consumer nhận Dog → super. Supplier tạo Animal → extends.

**Bài 7.** **BiFunction<? super Dog, ? super Integer, ? extends CharSequence>**. BiFunction<Animal,Number,String> hợp lệ vì hai đối số có kiểu cha đủ rộng và kết quả là một subtype phù hợp.

**Bài 8.** Stream.map và Optional.map đều đưa phần tử T vào callback và lấy R/U từ callback. Function.andThen đưa giá trị R của Function đầu vào callback after rồi đọc kết quả V. Các hướng giống hệt mẫu PECS của Function.

**Bài 9.** Đáp án:

~~~java
static <A, B> void transfer(
        Iterable<? extends A> source,
        Collection<? super B> target,
        Function<? super A, ? extends B> mapper);
~~~

Collection<Object> là đích hợp lệ khi B là String vì nó có thể nhận các giá trị String.

**Bài 10.** Wildcard chỉ bảo đảm khả năng gọi Dog và nhận CharSequence, không bảo đảm hai tham số generic chính xác Dog/CharSequence. Nếu factory thật sự hứa String từ Dog, nên công bố **Function<Dog,String>**.

**Bài 11.** Hai dấu **?** có thể đại diện cho hai loại phần tử khác nhau. Dùng một biến kiểu có tên T để liên kết nguồn và đích:

~~~java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> target) {
    if (!source.isEmpty()) target.add(source.get(0));
}
~~~

**Bài 12.** Convert nhận callback linh hoạt, nên wildcard có ích. Factory trả Function với hợp đồng cụ thể nên thường công bố Function<Dog,String> cho người dùng. Không phải mọi vị trí generic đều phải có dấu hỏi.

**Bài 13.** Callback có side effect qua counter, nên không thuần túy theo mô hình thông thường. PECS chỉ chứng minh khả năng gọi/đọc đúng kiểu. Chạy song song cần xét thread safety, thứ tự, yêu cầu kết quả và tác dụng phụ.

**Bài 14.** Sửa thành:

~~~java
static CharSequence use(
        Dog dog,
        Function<? super Dog, ? extends CharSequence> correct) {
    return correct.apply(dog);
}
~~~

Đầu vào **? extends Dog** là sai vì callback có thể chỉ nhận subtype Dog không biết trước; kết quả **? super CharSequence** là sai vì có thể trả Object không dùng được như CharSequence.

**Bài 15.** Helper:

~~~java
static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    return value -> second.apply(first.apply(value));
}
~~~

Với A=Dog, đầu vào của hàm lấy tên Animal đủ rộng; kết quả String được hàm nhận CharSequence xử lý; C=Integer. Do vậy có thể tạo **Function<Dog,Integer>**.

### Câu hỏi tự kiểm tra sau bài

Không nhìn bảng, hãy trả lời nhanh ba câu:

1. **Ai đưa T vào Function.apply?** Chính API gọi callback; vì vậy callback phải nhận **T hoặc supertype T**.
2. **Ai nhận R do Function.apply trả?** API cần đọc kết quả như R; vì vậy callback phải trả **R hoặc subtype R**.
3. **Ai sử dụng Function do factory trả về?** Caller; nếu factory biết rõ hợp đồng, hãy công bố kiểu **Function<T,R>** cụ thể để caller dễ dùng.

## Ghi nhớ

- **Generic Java mặc định invariant**. Việc Dog extends Animal không làm **Function<Dog,R>** tự có quan hệ kế thừa với **Function<Animal,R>**.
- **PECS = Producer Extends, Consumer Super**. Với Function<T,R>, **T là input cần tiêu thụ** và **R là output cần cung cấp**, nên API **nhận Function** thường viết **Function<? super T,? extends R>**.
- Với các functional interface: **Consumer/Predicate/Comparator** thường nhận **? super T**; **Supplier** thường trả **? extends R**; **BiFunction** cần super cho cả hai input và extends cho output.
- Một API có thể dùng **Iterable<? extends A>**, **Function<? super A,? extends B>** và **Collection<? super B>** trong cùng một luồng chuyển đổi an toàn.
- **Nhận callback linh hoạt** không đồng nghĩa **trả callback mơ hồ**. Khi một factory thực sự cung cấp Function nhận T và trả R, kiểu trả về **Function<T,R>** thường rõ ràng hơn wildcard.
- Wildcard không thay thế mọi **type variable có tên**. Dùng <T,R> để ràng buộc quan hệ giữa các vị trí; khi cần, helper generic hỗ trợ **capture conversion**.
- **Type erasure**, null, ngoại lệ, mutable state và tác dụng phụ là những vấn đề riêng. PECS tăng tính tái sử dụng và an toàn kiểu tại compile time, không tự biến callback thành pure function.

Để thiết kế hàm bậc cao trong Java, hãy luôn vẽ dòng dữ liệu từ **nguồn**, qua **callback**, đến **kết quả**. Khi nhận diện đúng chỗ nào **đưa dữ liệu vào** và chỗ nào **lấy dữ liệu ra**, hướng **super/extends** trở nên dễ suy luận; generic và wildcard lúc ấy giúp API linh hoạt mà vẫn thể hiện chính xác hợp đồng kiểu của chương trình.
