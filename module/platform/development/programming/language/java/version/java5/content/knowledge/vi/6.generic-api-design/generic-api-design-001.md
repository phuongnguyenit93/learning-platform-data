# Mô hình hóa quan hệ kiểu thay cho ép kiểu tại nơi sử dụng

> **Chương:** Thiết kế API generic  
> **Phạm vi:** Dùng generics xuất hiện từ Java 5 để biểu diễn mối liên hệ giữa kiểu dữ liệu đầu vào, đầu ra và các đối tượng cộng tác ngay trong hợp đồng API. Các nguyên tắc này tiếp tục thiết thực khi sử dụng Collections, factory, repository và các API Java hiện đại.

## 1. Vấn đề: API trả về `Object` đẩy trách nhiệm kiểm tra cho người gọi

Giả sử một API lấy dữ liệu theo mã định danh:

```java
interface Storage {
    Object find(String id);
}
```

Mã gọi phải tự ép kiểu:

```java
User user = (User) storage.find("u-42");
```

Điều này có ba vấn đề:

1. **Chữ ký không diễn tả hợp đồng kiểu.** Nhìn vào `find(String)`, trình biên dịch chỉ biết kết quả là `Object`.
2. **Người gọi phải đoán đúng kiểu.** Một giá trị không phải `User` vẫn có thể được trả về mà compiler không ngăn được.
3. **Lỗi dễ xuất hiện muộn.** Nếu dữ liệu thực tế không phù hợp, phép cast có thể ném `ClassCastException` khi chạy.

Mã có thể không chứa cast tường minh nhưng vẫn thiếu an toàn kiểu nếu API tự tuyên bố một kiểu bất kỳ mà không có ràng buộc từ đầu vào. Mục tiêu thiết kế là **đưa quan hệ kiểu có thật vào chữ ký**, sao cho compiler kiểm tra được phần lớn các phép gán và lời gọi.

Một hướng cải thiện là đặt kiểu đối tượng vào hợp đồng lưu trữ:

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E findById(ID id);
}
```

Khi người dùng khai báo `Repository<String, User>`, compiler biết `findById(String)` trả về `User`; không cần `(User)` ở phía gọi.

Hai tham số kiểu `ID` và `E` diễn đạt hai quan hệ riêng:

- `ID` nối kiểu khóa ở `save` với tham số tìm kiếm ở `findById`.
- `E` nối kiểu thực thể ở `save` với kết quả `findById`.

Sự liên kết này mới là giá trị chính của generics trong thiết kế API.

## 2. Tham số kiểu có tên biểu diễn một mối quan hệ

So sánh hai chữ ký:

```java
Object first(List<?> values);
```

và

```java
<T> T first(List<T> values);
```

Cả hai đều có thể đọc phần tử đầu tiên của danh sách. Tuy nhiên:

- Chữ ký thứ nhất nói: “Nhận một danh sách có kiểu phần tử chưa biết; chỉ bảo đảm kết quả là `Object`.”
- Chữ ký thứ hai nói: “Có một kiểu `T` chung giữa phần tử của danh sách và giá trị trả về.”

Với cách thứ hai:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

String firstName = first(Arrays.asList("Lan", "Minh"));
Integer firstScore = first(Arrays.asList(90, 95));
```

Compiler suy luận `T = String` cho lời gọi đầu và `T = Integer` cho lời gọi sau. Người gọi không phải ép kiểu.

Dấu `<T>` đứng trước kiểu trả về là **khai báo tham số kiểu của phương thức**; `T` ở `List<T>` và `T` ở kiểu trả về là những vị trí dùng **cùng một** tham số đã khai báo. Không nên hiểu `T` là “tự do thay thành kiểu bất kỳ ở từng vị trí”.

### Ba câu hỏi để xác định quan hệ kiểu

Trước khi viết chữ ký, cần trả lời:

1. **Kiểu nào phải giống nhau?** Ví dụ, phần tử của danh sách đầu vào và giá trị trả về đều là `T`.
2. **Kiểu nào độc lập?** Ví dụ, hàm chuyển đổi có kiểu nguồn `S` và kiểu đích `R`; hai kiểu này không buộc phải bằng nhau.
3. **Kiểu nào có ràng buộc?** Ví dụ, phép so sánh cần kiểu có hỗ trợ `Comparable`, không thể thao tác tùy ý trên một `Object`.

Nếu không có quan hệ nào cần diễn đạt, một wildcard như `Collection<?>` có thể đơn giản và rõ hơn việc khai báo thêm `<T>`.

## 3. Đặt tham số kiểu đúng nơi: lớp, interface hay phương thức?

### 3.1. Quan hệ tồn tại suốt vòng đời đối tượng: generic class/interface

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E findById(ID id);
}
```

Một triển khai có thể dùng:

```java
final class MapRepository<ID, E> implements Repository<ID, E> {
    private final Map<ID, E> data = new HashMap<ID, E>();

    @Override
    public void save(ID id, E entity) {
        data.put(id, entity);
    }

    @Override
    public E findById(ID id) {
        return data.get(id);
    }
}
```

Ví dụ:

```java
Repository<Long, User> users = new MapRepository<Long, User>();
users.save(42L, new User("Lan"));

User user = users.findById(42L);   // Compiler biết kiểu User
// users.save(42L, "không phải User"); // Lỗi biên dịch
```

`User` ở đây là kiểu nghiệp vụ do ứng dụng định nghĩa. Quan hệ `Long → User` là một phần hợp đồng của **một đối tượng repository cụ thể**. Vì vậy `ID` và `E` phù hợp để khai báo ở cấp interface/lớp.

Một điểm cần thiết kế riêng: khi không tìm thấy, `findById` ở ví dụ này trả `null`. Trên Java hiện đại, trả `Optional<E>` có thể diễn đạt trường hợp không có kết quả rõ hơn. `Optional` xuất hiện từ Java 8; nguyên tắc quan hệ kiểu `E` vẫn bắt nguồn từ Java 5.

### 3.2. Quan hệ chỉ áp dụng trong một lời gọi: generic method

```java
static <T> T choose(boolean selectFirst, T first, T second) {
    return selectFirst ? first : second;
}
```

`T` của phương thức này độc lập ở mỗi lời gọi:

```java
String selected = choose(true, "A", "B");
Integer winner = choose(false, 10, 20);
```

Khi đối số thuộc nhiều kiểu không có một kiểu cụ thể chung theo ý định, compiler có thể suy luận một kiểu cha chung như `Object`. Generics không tự khẳng định hai đối số cùng là `String` chỉ vì ta muốn vậy. Hợp đồng kiểu phải thể hiện đúng ràng buộc nghiệp vụ.

### 3.3. Generic static factory

Phương thức `static` không thể sử dụng tham số kiểu do lớp bao ngoài khai báo, nhưng có thể tự khai báo tham số kiểu:

```java
final class Box<T> {
    private final T value;

    private Box(T value) {
        this.value = value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }

    public T get() {
        return value;
    }
}

Box<String> text = Box.of("Java");
Box<Integer> number = Box.of(7);
```

`U` nối đối số của `of(U)` với tham số hóa của đối tượng `Box<U>` được trả về. `T` là tham số kiểu của từng `Box<T>`, còn `U` thuộc riêng phương thức `of`. Việc suy luận kiểu giúp mã gọi gọn mà vẫn kiểm tra được quan hệ.

## 4. Mô hình hóa quan hệ giữa nhiều tham số với wildcard

Khi cần **di chuyển dữ liệu** từ một collection sang collection khác, chữ ký `void copy(List<Object>, List<Object>)` có phạm vi rất hạn chế: nó không nhận `List<Integer>` dù `Integer` là con của `Object`.

Generics của Java bất biến: `List<Integer>` không phải `List<Number>`, cũng không phải `List<Object>`. Để diễn đạt quan hệ “nguồn cung cấp những giá trị kiểu `T`, đích có thể nhận `T`”, hãy dùng:

```java
static <T> void copy(
        List<? extends T> source,
        List<? super T> target) {
    for (T item : source) {
        target.add(item);
    }
}
```

Cách gọi:

```java
List<Integer> integers = Arrays.asList(1, 2, 3);
List<Number> numbers = new ArrayList<Number>();

copy(integers, numbers); // Hợp lệ: Integer là Number
```

Giải thích:

- `T` đặt tên cho kiểu dữ liệu được chuyển.
- `? extends T` ở **nguồn** cho phép đọc phần tử như `T`, kể cả khi danh sách thực chứa một kiểu con của `T`.
- `? super T` ở **đích** cho phép thêm giá trị `T`, kể cả khi danh sách đích được tham số hóa bởi một kiểu cha của `T`.
- Không có cast ở bên gọi và không có cast unchecked trong phương thức.

Đây là ứng dụng của nguyên tắc **PECS — Producer Extends, Consumer Super**. Nó hữu ích khi biến thể kiểu là một phần của hợp đồng; không cần nhồi wildcard vào mọi chữ ký.

### Bảng chọn dạng tham số

| Nhu cầu của API | Dạng thường phù hợp | Quan hệ biểu diễn |
|---|---|---|
| Chỉ đếm, in hoặc quan sát collection bất kỳ | `Collection<?>` | Không cần biết kiểu phần tử |
| Lấy phần tử và trả lại đúng kiểu | `<T> T first(List<T>)` | Đầu vào và kết quả có cùng `T` |
| Đọc phần tử dưới dạng `Number` | `List<? extends Number>` | Kiểu phần tử là một subtype của `Number` |
| Thêm `Integer` vào danh sách có thể nhận nó | `List<? super Integer>` | Đích là consumer của `Integer` |
| Chuyển dữ liệu giữa hai danh sách liên quan | `<T> copy(List<? extends T>, List<? super T>)` | Cùng kiểu dữ liệu `T` nối nguồn và đích |
| Chuyển từ kiểu nguồn sang kiểu đích khác | `<S, R>` với bộ chuyển đổi có kiểu | Kết quả kiểu `R` do hàm chuyển đổi quyết định |

Không nên chỉ thay mọi `Object` thành `T` một cách cơ học. Điều quan trọng là tham số kiểu xuất hiện tại **những vị trí thực sự cần ràng buộc với nhau**.

## 5. Mô hình hóa phép biến đổi dữ liệu: hai kiểu độc lập `S` và `R`

Trong một API ánh xạ danh sách, kiểu phần tử đầu vào và đầu ra có thể khác nhau. Ví dụ chuyển danh sách ID `Integer` thành nhãn `String`.

Một chữ ký thiếu thông tin:

```java
List<Object> transform(List<Object> source);
```

Người gọi phải tự ép kiểu kết quả và không thể truyền trực tiếp `List<Integer>` vì tính bất biến của generic.

Trên Java hiện đại, `Function<T, R>` và lambda (xuất hiện từ Java 8) cung cấp một cách diễn đạt rõ:

```java
static <S, R> List<R> transform(
        List<? extends S> source,
        Function<? super S, ? extends R> mapper) {

    List<R> result = new ArrayList<R>();
    for (S item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
```

Ví dụ gọi:

```java
List<Integer> ids = Arrays.asList(10, 20, 30);
List<String> labels = transform(ids, id -> "ID-" + id);
```

Đọc chữ ký từ trái sang phải:

- `S` là kiểu nguồn được phương thức xử lý.
- `R` là kiểu đích do `mapper` tạo ra.
- `source` cung cấp các phần tử có thể đọc như `S`.
- `mapper` chấp nhận `S` (hoặc kiểu cha của nó) và trả `R` (hoặc kiểu con của nó).
- Kết quả là `List<R>`; bên gọi biết chính xác đây là `List<String>` trong ví dụ.

Quan hệ kiểu này được compiler duy trì từ dữ liệu đầu vào **qua hàm biến đổi** đến dữ liệu trả về, nên không cần `(List<String>)` hay ép kiểu các phần tử tại nơi sử dụng.

Nếu chỉ viết Java 5 mà chưa có `Function`, vẫn có thể khai báo interface generic `Mapper<S, R>` với phương thức `R apply(S value)`. Sự khác nhau là API tiện ích trong thư viện, còn nguyên tắc type parameter `S`/`R` đã có từ Java 5.

## 6. Bound diễn đạt khả năng cần thiết của kiểu `T`

Không phải mọi `T` đều đáp ứng một thao tác như so sánh, tính tổng hoặc trích xuất mã định danh.

Ví dụ thiết kế một phương thức tìm phần tử lớn nhất. Chữ ký `<T> T maximum(List<T>)` không đủ để gọi `compareTo` trên `T`. Cần khai báo ràng buộc:

```java
static <T extends Comparable<? super T>>
T maximum(List<? extends T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }

    T best = values.get(0);
    for (T candidate : values) {
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Ví dụ:

```java
Integer largest = maximum(Arrays.asList(3, 9, 5));
String lastAlphabetically = maximum(Arrays.asList("A", "C", "B"));
```

Ở đây:

- `T extends Comparable<? super T>` yêu cầu `T` có thể được so sánh qua một `Comparable` phù hợp với `T` hoặc kiểu cha của nó.
- `List<? extends T>` cho phép nguồn cung cấp các phần tử có thể đọc như `T`.
- Kết quả `T` giữ quan hệ với kiểu phần tử đầu vào, giúp bên gọi nhận `Integer` hoặc `String`.

Dạng `Comparable<? super T>` linh hoạt hơn `Comparable<T>` khi lớp triển khai khả năng so sánh ở một kiểu cha có ý nghĩa. Những bound nên mô tả **khả năng thuật toán cần**, tránh yêu cầu một kiểu con cụ thể khi chỉ cần interface.

Với dữ liệu có `null`, phương thức trên cần thêm hợp đồng rõ ràng: từ chối `null` hoặc định nghĩa thứ tự. Generic bound không tự quyết định chính sách `null`. Đồng thời, `Comparable` chỉ bảo đảm có phép so sánh; nó không bảo đảm quan hệ so sánh của mọi lớp đều đúng về mặt nghiệp vụ.

## 7. Đừng tạo “an toàn kiểu giả” bằng một tham số kiểu chỉ xuất hiện ở kết quả

Xem API dễ gây hiểu lầm:

```java
// Chữ ký nguy hiểm nếu không có cơ chế xác minh kiểu phù hợp:
static <T> T load(String key);
```

Người gọi có thể viết:

```java
String name = load("user-age");
Integer age = load("user-age");
```

Cả hai lời gọi có thể được compiler suy luận `T` theo **kiểu kết quả mong đợi**, dù chúng truy cập cùng một khóa. Nếu `load` thực sự chỉ lấy `Object` từ một kho dữ liệu rồi ép unchecked sang `T`, chữ ký này **không chứng minh** giá trị tương ứng với kiểu yêu cầu.

Một triển khai sai thường trông như:

```java
@SuppressWarnings("unchecked")
static <T> T unsafeLoad(Map<String, Object> store, String key) {
    return (T) store.get(key); // Cast unchecked không kiểm tra được T ở đây.
}
```

Chương trình có thể biên dịch nhưng thất bại tại vị trí sử dụng với `ClassCastException`. Hãy lưu ý `@SuppressWarnings("unchecked")` chỉ ẩn cảnh báo, không xác thực dữ liệu.

**Các phương án tốt hơn:**

1. Nếu kho dữ liệu có **một kiểu phần tử thống nhất**, đặt `T` trên chính kho hoặc repository, như `Repository<ID, E>`.
2. Nếu kết quả phụ thuộc vào một cơ chế chuyển đổi, truyền `Function<String, T>` hoặc parser có kiểu; quan hệ `T` được gắn với bộ chuyển đổi.
3. Nếu dữ liệu có sẵn là `Object` và cần kiểm tra một **lớp runtime cụ thể**, truyền `Class<T>` vào API và gọi `Class.cast`.
4. Nếu một container lưu nhiều kiểu theo khóa, thiết kế **khóa có mang thông tin kiểu** và kiểm tra tính nhất quán tại biên lưu/truy xuất, thay vì chỉ tự tuyên bố `<T> T get(String)`.

Một nguyên tắc hữu ích: hãy tìm xem `T` của kết quả được **ràng buộc bởi dữ liệu, đối số hoặc hợp đồng nào**. Nếu không có cơ sở ấy, chữ ký generic có thể chỉ che giấu một phép cast không an toàn.

## 8. Khi thật sự cần kiểu runtime: `Class<T>` và type erasure

Generics của Java sử dụng *type erasure*. `List<String>` và `List<Integer>` không tạo hai lớp `List` khác nhau tại runtime. Vì thế, chỉ có `T` trong chữ ký không giúp kiểm tra giá trị runtime thuộc lớp nào.

Khi cần kiểm tra một kiểu có thể biểu diễn bằng `Class`, một API có thể nhận type token:

```java
static <T> T requireType(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}
```

Ví dụ:

```java
Object value = "Java";

String text = requireType(value, String.class); // Hợp lệ
// Integer count = requireType(value, Integer.class);
// Biên dịch được nhưng ClassCastException khi chạy.
```

Quan hệ `T` xuất hiện ở cả `Class<T>` đầu vào và `T` đầu ra. `Class.cast` thực hiện kiểm tra runtime với lớp do bên gọi truyền, nên không cần unchecked cast do người lập trình viết.

Điều này có giới hạn:

- `String.class` hoặc `User.class` biểu diễn được một lớp cụ thể.
- Không có `List<String>.class`: `Class<List>` không thể kiểm tra từng phần tử của `List<String>`.
- `Class.cast` không biến đổi dữ liệu. Nó chỉ kiểm tra giá trị có tương thích với kiểu runtime được yêu cầu hay không.
- Nếu cần chuyển chuỗi JSON thành một cấu trúc generic phức tạp, phải dùng API có mô hình kiểu thích hợp và bộ giải mã thực sự áp dụng hợp đồng đó. Một `Class<T>` đơn lẻ có thể không đủ.

**Chọn cơ chế theo nhu cầu:** generic type parameter biểu diễn quan hệ để compiler kiểm tra; `Class<T>` bổ sung một kiểm tra runtime khi cần. Hai cơ chế phối hợp nhưng không thay thế hoàn toàn cho nhau.

## 9. Ví dụ hoàn chỉnh: repository, copy, transform, maximum và runtime check

Tạo tệp `GenericApiDesignDemo.java`. Ví dụ dưới đây dùng cơ chế generics xuất hiện từ Java 5 và những API còn phổ biến trên JDK hiện đại. `Optional`, `Function` và lambda được bổ sung ở Java 8; cú pháp diamond `<>` có từ Java 7.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public final class GenericApiDesignDemo {

    static final class User {
        private final String name;

        User(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }
    }

    interface Repository<ID, E> {
        void save(ID id, E entity);
        Optional<E> findById(ID id);
    }

    static final class MapRepository<ID, E> implements Repository<ID, E> {
        private final Map<ID, E> entries = new HashMap<>();

        @Override
        public void save(ID id, E entity) {
            entries.put(
                    Objects.requireNonNull(id),
                    Objects.requireNonNull(entity));
        }

        @Override
        public Optional<E> findById(ID id) {
            return Optional.ofNullable(entries.get(
                    Objects.requireNonNull(id)));
        }
    }

    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return values.get(0);
    }

    static <T> void copy(
            List<? extends T> source,
            List<? super T> target) {
        for (T element : source) {
            target.add(element);
        }
    }

    static <S, R> List<R> transform(
            List<? extends S> source,
            Function<? super S, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (S element : source) {
            result.add(mapper.apply(element));
        }
        return result;
    }

    static <T extends Comparable<? super T>>
    T maximum(List<? extends T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }

        T best = values.get(0);
        for (T candidate : values) {
            if (candidate.compareTo(best) > 0) {
                best = candidate;
            }
        }
        return best;
    }

    static <T> T requireType(Object value, Class<T> expectedType) {
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Repository<Long, User> users = new MapRepository<>();
        users.save(7L, new User("Mai"));

        User user = users.findById(7L).orElseThrow(
                () -> new IllegalStateException("Không tìm thấy"));
        System.out.println("user = " + user.name());

        List<Integer> ids = Arrays.asList(7, 9);
        List<Number> numbers = new ArrayList<>();
        copy(ids, numbers);
        System.out.println("numbers = " + numbers);

        List<String> labels = transform(ids, id -> "ID-" + id);
        System.out.println("labels = " + labels);
        System.out.println("first = " + first(labels));
        System.out.println("max = " + maximum(ids));

        User checked = requireType(user, User.class);
        System.out.println("checked = " + checked.name());
    }
}
```

Kết quả mong đợi:

```text
user = Mai
numbers = [7, 9]
labels = [ID-7, ID-9]
first = ID-7
max = 9
checked = Mai
```

Từng quan hệ kiểu xuất hiện rõ trong mã:

| Thành phần | Quan hệ do chữ ký đảm bảo |
|---|---|
| `Repository<ID, E>` | Kiểu ID của khóa và kiểu E của thực thể nhất quán qua các phương thức |
| `Optional<E> findById(ID)` | Kết quả khi có dữ liệu là E; trường hợp không có được biểu diễn bằng Optional |
| `<T> T first(List<T>)` | Kiểu phần tử của danh sách được giữ ở kết quả |
| `<T> copy(List<? extends T>, List<? super T>)` | Kiểu phần tử ở nguồn có thể thêm vào đích |
| `<S, R> List<R> transform(..., Function<? super S, ? extends R>)` | Bộ chuyển đổi quyết định kiểu kết quả R |
| `<T extends Comparable<? super T>> T maximum(...)` | T có năng lực so sánh phù hợp; kết quả vẫn là T |
| `<T> T requireType(Object, Class<T>)` | Runtime kiểm tra lớp tương ứng với T qua type token |

Ví dụ không có ép kiểu thủ công tại nơi gọi. Trình biên dịch giữ quan hệ kiểu qua các phương thức; `Class.cast` chỉ dùng tại ranh giới thật sự yêu cầu xác nhận kiểu runtime.

**Giới hạn ví dụ:** `MapRepository` minh họa quan hệ kiểu, không phải một kho dữ liệu đồng thời hoặc hệ thống lưu trữ bền vững. Trong mã production, cần chính sách xử lý đồng thời, vòng đời dữ liệu và lỗi phù hợp. Các yếu tố đó độc lập với việc thiết kế generic type parameters.

## 10. Những thiết kế thường gây mất an toàn kiểu

### 10.1. Trả về `Object` rồi yêu cầu tất cả caller ép kiểu

```java
Object getValue(String id); // Caller phải đoán kiểu.
```

**Cải thiện:** đưa kiểu dữ liệu vào interface/lớp như `Repository<ID, E>`, hoặc vào tham số có thể kiểm tra như `Class<T>` khi dữ liệu không cùng một kiểu.

### 10.2. Trả về generic `T` mà không có nguồn bảo đảm kiểu

```java
<T> T get(String id); // Không cho thấy T gắn với khóa id như thế nào.
```

**Cải thiện:** xác định quan hệ kiểu thật sự: container đồng nhất `Store<T>`, khóa kiểu hóa `Key<T>`, parser/factory có kiểu hoặc `Class<T>` có kiểm tra runtime.

### 10.3. Lạm dụng `List<Object>` để nhận danh sách mọi kiểu

```java
void print(List<Object> values);
```

`List<String>` không thể truyền trực tiếp cho phương thức này. Nếu chỉ cần đọc hoặc in mọi danh sách, `List<?>` phù hợp hơn. Nếu cần giữ kiểu phần tử ở kết quả, dùng `<T>`; nếu cần đọc kiểu cha hoặc ghi kiểu con, dùng bounded wildcard.

### 10.4. Trả về wildcard khi caller cần giữ kiểu cụ thể

```java
List<?> convert(List<String> source);
```

Nếu thực tế đầu ra luôn là `List<Integer>`, hãy khai báo `List<Integer>`. Nếu đầu ra do một hàm chuyển đổi quyết định, dùng `<S, R> List<R> transform(...)`. Trả về `List<?>` hợp lệ nhưng làm caller mất thông tin kiểu cần thiết.

### 10.5. Đặt quá nhiều type parameter không mang quan hệ

```java
static <T> int count(Collection<T> values) {
    return values.size();
}
```

Phương thức này hợp lệ, nhưng `T` không nối với kết quả hay ràng buộc nào khác. Chữ ký sau rõ ý định hơn:

```java
static int count(Collection<?> values) {
    return values.size();
}
```

Đây là quy tắc thiết kế hữu ích, **không phải** quy tắc cú pháp bắt buộc: đôi khi một tham số kiểu xuất hiện ở một vị trí vẫn có ích nếu tham gia bound, ràng buộc suy luận hoặc hợp đồng API khác.

### 10.6. Tưởng generic tự xác thực dữ liệu sau type erasure

```java
// Không thể kiểm tra trực tiếp mọi phần tử bằng:
 // value instanceof List<String>
```

Generic argument thường không còn là một kiểu runtime có thể kiểm tra đầy đủ. Tránh dùng raw type/unchecked cast để che giấu thiếu sót của hợp đồng dữ liệu. Nếu cần xác minh một danh sách nhập từ bên ngoài, kiểm tra hoặc giải mã từng phần tử theo kiểu mà ứng dụng mong đợi.

## 11. Chiến lược thiết kế API generic từng bước

Khi định nghĩa một API mới, có thể làm theo quy trình:

1. **Viết hợp đồng nghiệp vụ bằng lời.** Ví dụ: “Tìm một thực thể bằng ID”, “Chuyển các phần tử nguồn thành phần tử đích”, “Chép phần tử từ nguồn sang đích tương thích”.
2. **Đặt tên các kiểu độc lập.** Ví dụ `ID` và `E` cho repository, `S` và `R` cho phép biến đổi.
3. **Dùng cùng một tên ở những vị trí phải liên kết.** `E` xuất hiện ở `save(E)` và `findById(...): E`; `R` xuất hiện ở đầu ra mapper và danh sách kết quả.
4. **Chỉ thêm bound khi thuật toán đòi hỏi.** Ví dụ `Comparable<? super T>` cho phép so sánh; không cần ép mọi `T` kế thừa một class nghiệp vụ cụ thể.
5. **Dùng wildcard ở ranh giới đọc/ghi khi hữu ích.** `? extends T` ở nguồn và `? super T` ở đích thể hiện quan hệ biến thể một cách kiểm tra được.
6. **Xác định nhu cầu runtime riêng.** `Class<T>`/parser/factory hữu ích khi phải kiểm tra hoặc tạo dữ liệu lúc chạy; chỉ viết `<T>` không tự mang runtime type token.
7. **Thử gọi API bằng các kiểu khác nhau.** Nếu `List<Integer>`, `List<Number>`, `Repository<Long, User>` hoạt động đúng theo hợp đồng và compiler từ chối sự kết hợp sai, thiết kế có cơ sở tốt.

Lưu ý: generic không tự giải quyết các lỗi khác như `null`, thứ tự, quyền truy cập, tính đồng thời và dữ liệu đầu vào không hợp lệ. Những thuộc tính này cần hợp đồng và kiểm tra riêng, bên cạnh quan hệ kiểu.

## 12. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Loại bỏ cast ở repository

Cho:

```java
interface Repository {
    void save(Object id, Object entity);
    Object find(Object id);
}
```

Hãy khai báo lại interface bằng hai tham số kiểu, để một `Repository<Long, User>` chỉ nhận khóa `Long` và thực thể `User`, đồng thời `find` trả `User`.

**Đáp án gợi ý:**

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E find(ID id);
}
```

Compiler sẽ từ chối việc `save` nhận một kiểu thực thể không tương thích với `E` mà repository đã khai báo.

### Bài 2 — Phân biệt `?` và `T`

Chọn chữ ký phù hợp:

- Một phương thức nhận danh sách bất kỳ và trả độ dài.
- Một phương thức nhận danh sách có kiểu phần tử `T` và trả phần tử cuối cùng cùng kiểu đó.

**Đáp án gợi ý:**

```java
static int size(List<?> values) {
    return values.size();
}

static <T> T last(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(values.size() - 1);
}
```

Trong `size` không cần mang kiểu phần tử đến kết quả; trong `last`, `T` nối đầu vào với đầu ra.

### Bài 3 — Thiết kế hàm chuyển đổi có hai kiểu

Hãy viết phương thức nhận `List<Integer>` và một hàm chuyển `Integer` thành `String`, trả về `List<String>` mà không cast tại caller. Sau đó mở rộng chữ ký để hỗ trợ nguồn `S` và đích `R` bất kỳ.

**Gợi ý:** Dùng `<S, R>` và `Function<? super S, ? extends R>` như mục 5. Thử:

```java
List<Integer> ids = Arrays.asList(2, 4, 6);
List<String> labels = transform(ids, id -> "#" + id);
```

### Bài 4 — Chữ ký generic có thật sự an toàn?

Phân tích:

```java
static <T> T fromStore(String key) {
    // Giả sử dữ liệu thực lấy từ Map<String, Object>.
    throw new UnsupportedOperationException();
}
```

Liệu `String text = fromStore("age")` có chứng minh giá trị là `String` không? **Không.** Kết quả được suy luận từ ngữ cảnh nhưng chữ ký không đưa ra một ràng buộc hoặc kiểm tra runtime nào bảo đảm dữ liệu mang đúng kiểu đó. Thiết kế lại bằng repository đồng nhất, khóa có kiểu hoặc token `Class<T>` kèm xác minh.

### Bài 5 — Quan hệ kiểu và giới hạn ghi

Giải thích vì sao:

```java
List<Integer> source = Arrays.asList(1, 2);
List<Number> target = new ArrayList<Number>();
copy(source, target); // Hợp lệ với copy(List<? extends T>, List<? super T>)
```

Nhưng phép gán sau không hợp lệ:

```java
// List<Number> wrong = source;
```

**Đáp án:** `List<Integer>` không phải subtype của `List<Number>` do generics invariant. Phương thức `copy` không cần coi hai danh sách là cùng một kiểu; nó mô tả quan hệ đọc từ nguồn kiểu con và ghi vào đích kiểu cha bằng wildcard có bound.

## 13. Những điều cần ghi nhớ

- Mục tiêu của thiết kế generic là **biểu diễn quan hệ kiểu có thật trong chữ ký API**, để compiler kiểm tra đầu vào, đầu ra và các đối tượng cộng tác.
- Dùng generic class/interface khi quan hệ kiểu kéo dài suốt vòng đời đối tượng; dùng generic method khi quan hệ chỉ thuộc một lời gọi.
- `<T>` có tên khi cần nối nhiều vị trí kiểu; `?` phù hợp khi mã không cần biết hoặc giữ lại tên kiểu. Wildcard có bound giúp diễn đạt quan hệ producer/consumer.
- `<S, R>` mô tả phép biến đổi từ kiểu nguồn sang kiểu đích. Bound như `<T extends Comparable<? super T>>` mô tả năng lực thuật toán cần.
- Một kết quả `<T> T` **không tự tạo an toàn kiểu** nếu không có dữ liệu hoặc kiểm tra nào ràng buộc `T`. Khi cần xác minh runtime, dùng `Class<T>` hoặc công cụ giải mã phù hợp.
- Các cơ chế generics có từ Java 5 vẫn là nền tảng của Java hiện đại. Những API bổ sung sau đó như `Optional` và `Function` giúp thể hiện hợp đồng dữ liệu rõ ràng hơn mà không thay đổi các quy tắc kiểu cốt lõi.

### Tài liệu tham khảo

- [Java Language Specification — Parameterized Types và Type Arguments (mục 4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5).
- [Java Language Specification — Type Parameters (mục 4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4).
- [Java Language Specification — Generic Methods (mục 8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) và [Type Inference (chương 18)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html).
- [Java API — `Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html), [`Function<T, R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html) và [`Class<T>.cast()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#cast(java.lang.Object)).
