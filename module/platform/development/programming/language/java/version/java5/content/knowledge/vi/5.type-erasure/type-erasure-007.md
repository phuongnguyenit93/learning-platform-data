# Giới hạn tạo đối tượng bằng `new T()`

## 1. Mục tiêu và bối cảnh

Trong Java, **generic** cho phép viết một lớp hoặc phương thức làm việc với nhiều kiểu mà vẫn được trình biên dịch kiểm tra. Tuy nhiên, tham số kiểu như `T` **không phải tên một lớp cụ thể có thể khởi tạo**. Vì thế, dù mã bên dưới trông hợp lý, `new T()` là **lỗi biên dịch**:

~~~java
class Box<T> {
    // T value = new T(); // Lỗi: không thể tạo đối tượng bằng tham số kiểu T.
}
~~~

Giới hạn này gắn với cơ chế **xóa kiểu (*type erasure*)**, một phần cốt lõi của generics từ Java 5 và vẫn còn nguyên ý nghĩa trong Java hiện đại. Bài học thuộc chương **Xóa kiểu** của module `JAVA_VERSION_JAVA5`, tập trung vào lý do và những giải pháp nên sử dụng hiện nay.

Sau khi học, bạn có thể:

- Giải thích tại sao `new T()` bị cấm ở cả lớp generic lẫn phương thức generic.
- Phân biệt **tham số kiểu** với **lớp cụ thể** dùng trong biểu thức `new`.
- Hiểu vì sao ràng buộc `T extends SomeClass` không giải quyết được vấn đề.
- Khởi tạo đối tượng đúng kiểu bằng `Supplier<? extends T>`, `Function<? super A, ? extends T>` hoặc `Class<T>` khi thực sự cần reflection.
- Chọn cách thiết kế an toàn kiểu, kiểm soát lỗi khởi tạo và tránh ép kiểu không được kiểm chứng.

## 2. Hiện tượng: trình biên dịch không chấp nhận `new T()`

### 2.1. Trong lớp generic

~~~java
final class Container<T> {
    private T value;

    // Container() {
    //     value = new T(); // KHÔNG BIÊN DỊCH.
    // }

    Container(T value) {
        this.value = value; // Hợp lệ: nhận một T đã được tạo.
    }

    T get() {
        return value;
    }
}
~~~

`T` có thể là `String`, `User`, một interface, lớp trừu tượng, hoặc lớp không có hàm tạo không tham số. Trình biên dịch không có cơ sở để tạo một đối tượng `T` chỉ từ tên tham số kiểu.

### 2.2. Trong phương thức generic

~~~java
final class Helpers {
    // static <T> T create() {
    //     return new T(); // KHÔNG BIÊN DỊCH.
    // }

    static <T> T identity(T value) {
        return value; // Hợp lệ: trả lại đối tượng đã có.
    }
}
~~~

Việc viết `Helpers.<User>create()` ở nơi gọi **không biến** `T` thành tên một lớp mà biểu thức `new T()` có thể sử dụng. Tham số kiểu tường minh chỉ hỗ trợ kiểm tra kiểu tại thời điểm biên dịch.

### 2.3. Trong constructor của lớp generic

Hàm tạo có thể dùng `T` để khai báo tham số hoặc field, nhưng không thể khởi tạo `T` bằng `new T()`:

~~~java
final class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value; // Đúng.
    }

    // Holder() {
    //     this.value = new T(); // Sai.
    // }
}
~~~

**Điểm cần nhớ:** Câu hỏi “phương thức có nhận/trả về kiểu `T` không?” khác hoàn toàn với câu hỏi “runtime phải gọi constructor của lớp nào để tạo `T`?”.

## 3. Type erasure giải thích giới hạn này như thế nào?

Khi biên dịch generics, Java sử dụng **type erasure**:

1. Trình biên dịch kiểm tra ràng buộc kiểu tại nơi khai báo và sử dụng.
2. Trong bytecode, tham số kiểu thường được thay bằng **giới hạn trên đầu tiên** của nó, hoặc `Object` nếu không có giới hạn.
3. Trình biên dịch có thể chèn các phép chuyển kiểu cần thiết để giữ hợp đồng kiểu tại nơi gọi và tạo *bridge method* cho tính đa hình khi cần.

Ví dụ mã nguồn:

~~~java
final class Slot<T> {
    private T value;

    Slot(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
~~~

Với `T` không có ràng buộc, kiểu lưu trữ và kiểu trả về trong phần mô tả mức bytecode tương ứng với `Object`. Người gọi vẫn có thể viết `Slot<String>` và được trình biên dịch kiểm tra:

~~~java
Slot<String> slot = new Slot<>("Java");
String text = slot.get(); // Kiểu tĩnh của biểu thức là String.
~~~

Nhưng bản thân đối tượng `Slot` không tự mang một “constructor của `String`” để có thể gọi `new T()`. Java có thể giữ **thông tin generic trong metadata của khai báo** để các API reflection đọc chữ ký generic; điều đó không có nghĩa mỗi instance đều biết chính xác các đối số kiểu để tạo đối tượng mới.

Nếu có ràng buộc:

~~~java
class Animal {
    public Animal() {}
}

class Dog extends Animal {
    public Dog(String name) {}
}

class AnimalBox<T extends Animal> {
    // T create() {
    //     return new T(); // Vẫn không biên dịch.
    // }
}
~~~

Giới hạn trên cho phép trình biên dịch biết `T` có các thành viên dùng được từ `Animal`; sau erasure, `T` có giới hạn trên là `Animal`. **Nó không đảm bảo** `T` luôn chính xác là `Animal`: đối tượng `AnimalBox<Dog>` phải xử lý `Dog`, nhưng `Dog` chỉ có constructor nhận `String`. Ngay cả khi `Animal` có constructor công khai không tham số, không có cơ chế `new T()` tự chọn constructor đúng của mọi lớp con.

| Biểu thức | Hợp lệ? | Vì sao |
| --- | --- | --- |
| `new Animal()` | Có | `Animal` là tên lớp cụ thể, có constructor dùng được |
| `new Dog("Bông")` | Có | Biết chính xác lớp và đối số constructor |
| `new T()` | Không | `T` là tham số kiểu, chưa biết lớp cụ thể cần khởi tạo |
| `new ArrayList<T>()` | Có | Khởi tạo lớp cụ thể `ArrayList`; `T` chỉ là đối số kiểu |
| `new ArrayList<>()` | Có | Toán tử diamond giúp suy luận đối số kiểu của `ArrayList` |

## 4. Giải pháp ưu tiên: truyền `Supplier<? extends T>`

Khi cần tạo một `T` mà **không cần đối số khởi tạo ngay tại điểm gọi**, hãy nhận một **factory** qua `Supplier`. `Supplier<T>` là functional interface có phương thức `T get()`, được bổ sung trong Java 8 và vẫn được sử dụng rộng rãi.

~~~java
import java.util.Objects;
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    Objects.requireNonNull(factory, "factory");
    return Objects.requireNonNull(factory.get(), "factory result");
}
~~~

Lời gọi minh họa:

~~~java
User a = create(User::new);
User b = create(() -> new User("Lan"));
~~~

Giả sử `User` có cả constructor không tham số và constructor nhận `String`. Khi đó:

- `User::new` cung cấp cách gọi constructor không tham số.
- `() -> new User("Lan")` là lambda tự tạo đối tượng bằng constructor có đối số cố định.
- `factory.get()` trả về một đối tượng có kiểu tương thích với `T`; phương thức không phải đoán tên lớp từ `T`.
- `? extends T` cho phép truyền factory tạo một lớp con của `T` khi thích hợp, vì factory đóng vai trò **nguồn cung cấp** giá trị.

Ví dụ trong một lớp generic:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class ObjectPool<T> {
    private final Supplier<? extends T> factory;

    ObjectPool(Supplier<? extends T> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    T createOne() {
        return Objects.requireNonNull(factory.get(), "factory result");
    }
}
~~~

Sử dụng:

~~~java
ObjectPool<User> pool = new ObjectPool<>(User::new);
User user = pool.createOne();
~~~

Lớp `ObjectPool<T>` có thể tạo `T` nhiều lần vì **người khởi tạo pool đã cung cấp cách tạo đối tượng**. `Supplier` chỉ cung cấp khả năng khởi tạo; nó không tự đảm bảo đối tượng mới mỗi lần gọi. Nếu factory trả về một singleton hoặc đối tượng được tái sử dụng, `createOne()` có thể nhận lại cùng một tham chiếu. Hợp đồng này phải được xác định theo nhu cầu.

### Ưu điểm và giới hạn của `Supplier`

**Ưu điểm:** An toàn kiểu tại compile time; không cần reflection; constructor được chọn rõ ở nơi cấu hình; hỗ trợ lambda, method reference và injection từ bên ngoài.

**Giới hạn:** Factory có thể trả về `null` hoặc ném ngoại lệ; ví dụ dùng `requireNonNull` để đặt hợp đồng không nhận giá trị `null`. Nếu khởi tạo cần dữ liệu thay đổi theo từng lần gọi, hãy truyền đầu vào qua một hàm chuyển đổi như `Function` ở mục tiếp theo.

## 5. Khi constructor cần đối số: dùng `Function` hoặc `BiFunction`

Nếu mỗi đối tượng được tạo từ một đầu vào khác nhau, một `Supplier` không có tham số thường kém rõ ràng. Hãy truyền factory có tham số:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, T> T createFrom(
        A input,
        Function<? super A, ? extends T> constructor) {
    Objects.requireNonNull(constructor, "constructor");
    return Objects.requireNonNull(
            constructor.apply(input), "constructor result");
}
~~~

Sử dụng constructor reference:

~~~java
User user = createFrom("Lan", User::new);
Invoice invoice = createFrom(123L, Invoice::new);
~~~

Ở đây giả sử `User(String)` và `Invoice(long)` tồn tại. Trong chữ ký `Function<? super A, ? extends T>`:

- `A` là kiểu dữ liệu nguồn; factory có thể **nhận** một `A` hoặc kiểu cha của `A` (`? super A`).
- `T` là kiểu đối tượng đầu ra; factory có thể **trả về** `T` hoặc lớp con (`? extends T`).
- Đây là ứng dụng của quy tắc **PECS**: *Consumer Super, Producer Extends* theo vai trò nhận và cung cấp giá trị.

Nếu constructor có hai đối số, có thể dùng `BiFunction<A, B, T>`:

~~~java
import java.util.function.BiFunction;

static <A, B, T> T createFromTwo(
        A first,
        B second,
        BiFunction<? super A, ? super B, ? extends T> constructor) {
    Objects.requireNonNull(constructor, "constructor");
    return Objects.requireNonNull(
            constructor.apply(first, second), "constructor result");
}
~~~

Chẳng hạn, với `Order(String code, int quantity)`:

~~~java
Order order = createFromTwo("DH-01", 3, Order::new);
~~~

Những ví dụ này cần các lớp `User`, `Invoice` và `Order` có constructor tương ứng; ví dụ chạy độc lập ở mục 7 sẽ khai báo đầy đủ hai lớp đầu.

## 6. Khi chỉ có thông tin lớp lúc chạy: `Class<T>` và reflection

Trong một số ứng dụng, lớp cần tạo được xác định **lúc runtime**, chẳng hạn qua cấu hình, một loại plugin đã được xác thực, hoặc factory registry. Khi đó, có thể truyền `Class<T>` để cung cấp thông tin lớp cụ thể:

~~~java
import java.util.Objects;

static <T> T createWithPublicNoArg(Class<T> type) {
    Objects.requireNonNull(type, "type");
    try {
        return type.getConstructor().newInstance();
    } catch (ReflectiveOperationException e) {
        throw new IllegalArgumentException(
                "Không tạo được đối tượng " + type.getName(), e);
    }
}
~~~

Sử dụng:

~~~java
User user = createWithPublicNoArg(User.class);
~~~

**Cơ chế:** `User.class` là *class token* được truyền từ bên ngoài. `getConstructor()` tìm một constructor **công khai, không có đối số**, và `newInstance()` gọi constructor đó. Giá trị trả về từ `Constructor<T>.newInstance()` có kiểu `T` theo chữ ký generic của reflection API.

### Những điều kiện và lỗi cần hiểu

| Tình huống | Kết quả/điểm cần xử lý |
| --- | --- |
| Lớp concrete có constructor `public User()` khả dụng | Có thể tạo đối tượng |
| Lớp chỉ có constructor nhận tham số | `getConstructor()` không tìm thấy constructor không tham số |
| Constructor không công khai | `getConstructor()` không nhìn thấy constructor đó |
| Kiểu là interface hoặc abstract class | Không thể tạo instance trực tiếp |
| Constructor ném ngoại lệ | Lỗi từ constructor có thể được bọc trong `InvocationTargetException` |
| Constructor không truy cập được do giới hạn truy cập/module | Có thể phát sinh lỗi truy cập |

`ReflectiveOperationException` bao gồm nhiều lỗi reflection cần xử lý, như không tìm thấy constructor, lỗi truy cập, lỗi khởi tạo và lỗi từ constructor được bọc lại. Những lỗi unchecked, lỗi khởi tạo lớp hoặc vấn đề môi trường khác cũng có thể xảy ra; phương thức ví dụ chỉ chuyển nhóm lỗi reflection sang `IllegalArgumentException` để báo không thể tạo instance.

Không cần tự ý vượt kiểm tra truy cập bằng `setAccessible(true)`. Trong ứng dụng Java có module, quyền truy cập phản chiếu còn phụ thuộc cấu hình module và khả năng mở package. Với kiểu đã biết lúc biên dịch, **constructor reference hoặc factory rõ ràng thường dễ bảo trì hơn reflection**.

Một điểm quan trọng: `Class<T>` cho biết **lớp runtime** nhưng không biểu diễn đầy đủ kiểu tham số hóa như `List<String>`. Bạn có thể dùng `ArrayList.class`, nhưng không có biểu thức `List<String>.class` hợp lệ. Nếu yêu cầu lưu kiểu generic lồng nhau để giải mã dữ liệu, cần một mô hình biểu diễn `Type` phù hợp; truyền `Class<T>` không tự giải quyết việc đó.

## 7. Ví dụ Java hoàn chỉnh, có thể chạy

Ví dụ dưới đây đặt ba cách tạo đối tượng cạnh nhau, từ trường hợp đơn giản đến trường hợp cần class token. Đây là chương trình độc lập và không yêu cầu thư viện ngoài JDK.

~~~java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

public class TypeErasureInstantiationDemo {

    static <T> T create(Supplier<? extends T> factory) {
        Objects.requireNonNull(factory, "factory");
        return Objects.requireNonNull(factory.get(), "factory result");
    }

    static <A, T> T createFrom(
            A input,
            Function<? super A, ? extends T> constructor) {
        Objects.requireNonNull(constructor, "constructor");
        return Objects.requireNonNull(
                constructor.apply(input), "constructor result");
    }

    static <T> T createWithPublicNoArg(Class<T> type) {
        Objects.requireNonNull(type, "type");
        try {
            return type.getConstructor().newInstance();
        } catch (ReflectiveOperationException e) {
            throw new IllegalArgumentException(
                    "Không tạo được đối tượng " + type.getName(), e);
        }
    }

    public static final class User {
        private final String name;

        public User() {
            this("anonymous");
        }

        public User(String name) {
            this.name = Objects.requireNonNull(name, "name");
        }

        public String name() {
            return name;
        }
    }

    public static final class Invoice {
        private final long number;

        public Invoice(long number) {
            this.number = number;
        }

        public long number() {
            return number;
        }
    }

    public static void main(String[] args) {
        // Không cần biết T là User như thế nào ở trong create().
        User first = create(User::new);
        User second = create(() -> new User("Lan"));

        // Constructor có tham số: ánh xạ từ nguồn sang đối tượng đích.
        User third = createFrom("Minh", User::new);
        Invoice invoice = createFrom(123L, Invoice::new);

        // Class token: yêu cầu constructor public không tham số.
        User fourth = createWithPublicNoArg(User.class);

        System.out.println(first.name());    // anonymous
        System.out.println(second.name());   // Lan
        System.out.println(third.name());    // Minh
        System.out.println(invoice.number()); // 123
        System.out.println(fourth.name());   // anonymous

        // createWithPublicNoArg(Invoice.class);
        // Dòng trên biên dịch được nhưng sẽ ném IllegalArgumentException
        // do Invoice không có constructor public không tham số.
    }
}
~~~

Lưu vào `TypeErasureInstantiationDemo.java`, biên dịch và chạy bằng JDK hiện đại:

~~~bash
javac TypeErasureInstantiationDemo.java
java TypeErasureInstantiationDemo
~~~

Kết quả:

~~~text
anonymous
Lan
Minh
123
anonymous
~~~

Phân tích nhanh:

1. Trong `create(User::new)`, Java suy luận `T` là `User` từ factory và kiểu kết quả mong muốn.
2. Trong `createFrom("Minh", User::new)`, kiểu nguồn `A` là `String`, kiểu kết quả `T` là `User`.
3. Trong `createFrom(123L, Invoice::new)`, method reference trỏ đến constructor nhận `long`. Đối số `Long` được unboxing khi cần, còn đối tượng trả về là `Invoice`.
4. Trong `createWithPublicNoArg(User.class)`, `Class<User>` cung cấp thông tin class thật ở runtime, nên reflection tìm được constructor phù hợp.
5. Với `Invoice.class`, trình biên dịch vẫn chấp nhận lời gọi nhưng **runtime có thể thất bại** do không có public no-arg constructor. `Class<T>` bảo toàn kiểu trả về, không bảo đảm constructor cần thiết tồn tại.

## 8. Những điều `new T()` không làm được và những điều vẫn hợp lệ

Một số biểu thức khác chịu ảnh hưởng của giới hạn đối với tham số kiểu:

~~~java
final class GenericRules<T> {
    // T value = new T();                // Sai.
    // Class<T> type = T.class;          // Sai.
    // T[] elements = new T[10];        // Sai.

    java.util.List<T> list = new java.util.ArrayList<>(); // Đúng.

    T keep(T value) {                    // Đúng.
        return value;
    }

    void describe(T value) {             // Đúng.
        System.out.println(value);
    }
}
~~~

Giải thích:

- `new T()` cần một lớp thực để khởi tạo; `T` không đáp ứng yêu cầu này.
- `T.class` không hợp lệ vì `T` là tham số kiểu, không phải class literal.
- `new T[10]` không hợp lệ vì Java không cho phép tạo trực tiếp mảng có kiểu thành phần là tham số kiểu. Mảng và generic có cơ chế kiểm tra kiểu khác nhau; với nhu cầu lưu tập phần tử `T`, `List<T>` thường là lựa chọn phù hợp.
- `new ArrayList<>()` **hợp lệ** vì lớp cần khởi tạo là `ArrayList`, một lớp cụ thể có constructor hợp lệ. Tham số kiểu của danh sách được suy luận từ ngữ cảnh.
- Khai báo field, tham số và kiểu trả về là `T` vẫn hợp lệ: đó là chức năng chính của generic.

### Đừng sửa lỗi bằng ép kiểu vô căn cứ

~~~java
// Ví dụ cần tránh:
// @SuppressWarnings("unchecked")
// static <T> T fakeCreate() {
//     return (T) new Object();
// }
~~~

Phép cast `(T)` với tham số kiểu không có bound có thể chỉ là ép kiểu không được kiểm chứng. Nó **không biến** một `Object` thành loại đối tượng mà người gọi yêu cầu:

~~~java
// String s = fakeCreate();
// Có thể biên dịch nhưng gây ClassCastException tại điểm sử dụng.
~~~

Để tạo đúng `T`, hãy lấy một cách khởi tạo có thể kiểm chứng: factory, constructor reference, hoặc class token trong phạm vi reflection được phép.

## 9. Chọn giải pháp nào trong dự án thực tế?

| Nhu cầu | Lựa chọn nên ưu tiên | Lý do |
| --- | --- | --- |
| Đối tượng đã có, chỉ cần lưu và trả lại | Nhận `T value` trực tiếp | Không cần khởi tạo thêm |
| Tạo mới không có dữ liệu đầu vào mỗi lần | `Supplier<? extends T>` | Hợp đồng rõ, kiểm tra kiểu ở compile time |
| Tạo từ một đầu vào | `Function<? super A, ? extends T>` | Mô tả quan hệ kiểu nguồn – đích |
| Tạo từ hai đầu vào | `BiFunction<? super A, ? super B, ? extends T>` | Gắn trực tiếp với hai tham số constructor |
| Nhiều lựa chọn khởi tạo tùy cấu hình | Bản đồ factory hoặc dependency injection | Không buộc mã generic tự đoán constructor |
| Chỉ biết class lúc runtime và yêu cầu constructor không tham số công khai | `Class<T>` + `getConstructor().newInstance()` | Có thông tin lớp tại runtime, cần xử lý lỗi reflection |
| Tạo collection lưu `T` | `new ArrayList<T>()` hoặc `new ArrayList<>()` | Khởi tạo lớp collection cụ thể; kiểu phần tử vẫn được kiểm tra |

Một số nguyên tắc áp dụng:

- **Để mã gọi quyết định cách tạo đối tượng.** Mã generic nhận factory hoặc đối tượng sẵn có, từ đó không phụ thuộc constructor của từng loại `T`.
- **Tách việc khởi tạo khỏi xử lý nghiệp vụ.** Ví dụ repository không nhất thiết cần tạo entity mới; có thể nhận entity do factory hoặc tầng ứng dụng tạo.
- **Không suy ra constructor từ bound.** `T extends Base` chỉ nói về kiểu và các thao tác được phép, không yêu cầu constructor cụ thể của lớp con.
- **Nêu rõ hợp đồng lỗi.** Factory có thể ném ngoại lệ hoặc trả `null`; reflection có thêm lỗi truy cập, thiếu constructor và lỗi gọi constructor.
- **Dùng reflection khi thật sự cần chọn class lúc runtime.** Truyền factory trực tiếp thường dễ đọc, dễ kiểm thử và ít phụ thuộc cấu hình truy cập module hơn.

## 10. Những hiểu lầm thường gặp

### “Đã viết `<T extends User>` thì `new T()` phải hợp lệ”

Không đúng. Giới hạn trên chỉ cho phép dùng API của `User` trên giá trị kiểu `T`. `T` vẫn có thể là lớp con có tập constructor khác. Java không có ràng buộc kiểu chung kiểu “`T` buộc phải có public no-arg constructor” trong cú pháp generics.

### “Tham số kiểu do nơi gọi cung cấp sẽ tồn tại đầy đủ ở runtime”

Không đúng theo cách cần cho `new T()`. Trình biên dịch có thể lưu chữ ký generic trong metadata của khai báo, nhưng một instance của lớp generic không tự mang class token cho từng đối số kiểu. Nếu runtime cần biết class, hãy truyền `Class<T>` hoặc factory.

### “`Class<T>` luôn tạo được một `T`”

Không. `Class<T>` biểu diễn lớp, nhưng lớp có thể abstract, là interface, không có constructor phù hợp, hoặc không được phép truy cập. Reflection còn có thể thất bại do constructor ném ngoại lệ.

### “Dùng reflection là cách duy nhất để khởi tạo kiểu generic”

Không. `Supplier`, `Function`, `BiFunction` và factory method truyền cách khởi tạo từ bên ngoài vào một cách an toàn kiểu. Với class được biết lúc biên dịch, chúng thường đơn giản hơn.

### “`new ArrayList<T>()` cũng sẽ lỗi vì có `T`”

Không. Biểu thức tạo **`ArrayList`**, không tạo trực tiếp `T`. Tham số kiểu `T` chỉ mô tả loại phần tử mà danh sách sẽ chứa theo kiểm tra của trình biên dịch.

## 11. Bài tập thực hành

### Bài 1 — Phát hiện lỗi biên dịch

Cho lớp:

~~~java
final class Holder<T> {
    // T item = new T();                    // (1)
    java.util.List<T> items = new java.util.ArrayList<>(); // (2)
    // Class<T> runtimeType = T.class;      // (3)
    // T[] buffer = new T[5];               // (4)
}
~~~

**Đáp án:** (1), (3), (4) không hợp lệ; (2) hợp lệ vì biết chính xác lớp collection được khởi tạo.

### Bài 2 — Chọn factory phù hợp

Viết `static <T> T make(Supplier<? extends T> factory)`; gọi được với `User::new` và `() -> new User("Hà")`. Giải thích vì sao trường hợp thứ hai có thể dùng `Supplier` dù constructor `User(String)` cần tham số: lambda đã **đóng gói** dữ liệu `"Hà"` từ ngữ cảnh.

### Bài 3 — Tạo đối tượng từ một giá trị

Viết `static <A, T> T from(A input, Function<? super A, ? extends T> factory)`. Tạo `User` từ `String` và `Invoice` từ `Long`. Vì sao kiểu đầu vào và đầu ra phải là hai tham số kiểu độc lập?

### Bài 4 — Phân tích lỗi runtime

~~~java
// Invoice chỉ có constructor public Invoice(long number).
// Invoice invoice = createWithPublicNoArg(Invoice.class);
~~~

Lời gọi trên có biên dịch không? Nếu có, lỗi xảy ra ở đâu? **Đáp án:** Biên dịch được, vì phương thức nhận `Class<Invoice>`. Khi chạy, `getConstructor()` không tìm được constructor public không tham số và gây `NoSuchMethodException`, được đoạn mã ví dụ bọc trong `IllegalArgumentException`. Nếu đã biết dữ liệu đầu vào, `createFrom(123L, Invoice::new)` rõ ràng hơn.

### Bài 5 — Thiết kế component generic

Thiết kế `MessageFactory<T>` giữ một `Supplier<? extends T>` trong field, có phương thức `T newMessage()`. Giải thích cách xử lý khi factory trả `null` hoặc ném ngoại lệ. Sau đó thử thay `Supplier` bằng `Function<String, ? extends T>` nếu mỗi lần tạo cần một mã thông điệp.

## 12. Ghi nhớ

- `new T()` **không hợp lệ**: `T` chỉ là tham số kiểu, không xác định một constructor có thể gọi tại runtime.
- Type erasure khiến các thao tác dựa vào lớp thực không thể chỉ trông cậy vào `T`. Ràng buộc `extends` vẫn không xác lập constructor cần dùng.
- **`Supplier<? extends T>`** thích hợp khi muốn nhận cách tạo một đối tượng không cần đối số tại lần gọi `get()`.
- **`Function<? super A, ? extends T>`** (hoặc `BiFunction`) thích hợp khi cách tạo phụ thuộc dữ liệu đầu vào.
- **`Class<T>` cùng reflection** phù hợp khi thực sự có class token lúc runtime; luôn xử lý trường hợp constructor không tồn tại hoặc không thể gọi.
- `new SomeConcreteClass<T>()` hợp lệ vì `SomeConcreteClass` là lớp cụ thể; điều bị cấm là cố khởi tạo trực tiếp tham số kiểu `T`.

Thiết kế Java hiện đại thường giải quyết nhu cầu tạo đối tượng bằng **factory được truyền rõ ràng**, giữ kiểm tra kiểu ở compile time và giúp mã generic độc lập với chi tiết constructor của từng lớp cụ thể.
