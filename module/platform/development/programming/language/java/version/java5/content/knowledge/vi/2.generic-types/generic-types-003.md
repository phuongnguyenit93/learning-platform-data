# Khai báo giao diện generic và lớp triển khai

## 1. Mục tiêu và bối cảnh

**Generic (kiểu tham số hóa)** là một trong những nền tảng quan trọng được đưa vào từ Java 5 và vẫn được sử dụng rộng rãi trong Java hiện đại. Khi thiết kế thư viện, tầng truy cập dữ liệu hoặc các thành phần dùng lại, ta thường muốn khai báo **một giao diện có hợp đồng xử lý chung**, còn kiểu dữ liệu cụ thể được quyết định khi sử dụng hoặc khi viết lớp triển khai.

Ví dụ, một repository có thể lưu `User` với khóa `Long`, một repository khác lưu `Product` với khóa `String`. Cả hai có thể tuân theo cùng một hợp đồng mà trình biên dịch vẫn phát hiện lỗi dùng sai kiểu.

Sau bài học, bạn có thể:

- Khai báo giao diện với một hoặc nhiều tham số kiểu, chẳng hạn `interface Repository<ID, E>`.
- Viết lớp triển khai **tiếp tục generic** hoặc **cố định kiểu** khi `implements` một giao diện.
- Đặt ràng buộc `extends` cho tham số kiểu và hiểu quan hệ giữa các tham số.
- Phân biệt tham số kiểu của lớp/giao diện, tham số kiểu của phương thức, và wildcard trong API.
- Tránh raw type, hiểu giới hạn do type erasure và thiết kế API an toàn kiểu trong Java hiện đại.

## 2. Khai báo giao diện generic

Tham số kiểu được khai báo trong cặp dấu `<...>` ngay sau tên giao diện:

~~~java
interface KeyValueStore<K, V> {
    void put(K key, V value);
    V getRequired(K key);
}
~~~

Ở đây, `K` đại diện cho kiểu khóa, `V` đại diện cho kiểu giá trị. Hai tham số này có hiệu lực trong phần thân giao diện: chúng có thể xuất hiện ở kiểu tham số, kiểu trả về và các chữ ký phương thức.

Giao diện `KeyValueStore<K, V>` chưa chọn kiểu cụ thể. Khi khai báo:

~~~java
KeyValueStore<Long, String> names = /* một lớp triển khai tương ứng */;
~~~

trình biên dịch hiểu `put` nhận một `Long` và một `String`, còn `getRequired` trả về `String`. Lời gọi `names.put("1", 123)` bị từ chối ngay lúc biên dịch.

Một số quy ước tên quen thuộc: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result). Với API miền nghiệp vụ, tên như `ID` hoặc `ENTITY` cũng hợp lý nếu giúp quan hệ giữa các kiểu dễ đọc hơn. Đây là **tên tham số kiểu**, không phải một kiểu hay một biến thực tế.

## 3. Hai cách triển khai giao diện generic

Giả sử có hợp đồng nhận dữ liệu:

~~~java
interface Sink<T> {
    void accept(T value);
}
~~~

### Cách A: Lớp triển khai vẫn generic

~~~java
final class PrintingSink<T> implements Sink<T> {
    @Override
    public void accept(T value) {
        System.out.println(value);
    }
}

Sink<String> textSink = new PrintingSink<String>();
textSink.accept("Xin chào");

Sink<Integer> numberSink = new PrintingSink<Integer>();
numberSink.accept(42);
~~~

`PrintingSink<T>` tự khai báo `T`. Trong mệnh đề `implements Sink<T>`, nó truyền tham số kiểu ấy cho giao diện. Do đó, cùng một lớp triển khai có thể được sử dụng với nhiều kiểu mà vẫn an toàn kiểu.

### Cách B: Lớp triển khai cố định một kiểu

~~~java
final class StringLengthSink implements Sink<String> {
    @Override
    public void accept(String value) {
        System.out.println(value.length());
    }
}

Sink<String> sink = new StringLengthSink();
sink.accept("Java"); // 4
// sink.accept(123); // Lỗi biên dịch: yêu cầu String
~~~

`StringLengthSink` không cần khai báo `<T>` vì nó đã chọn `String`. Phương thức triển khai **phải có chữ ký phù hợp sau khi thay** `T` bằng `String`: ở ví dụ này là `accept(String)`. `@Override` giúp trình biên dịch kiểm tra rằng phương thức thực sự đang triển khai hợp đồng.

| Khai báo lớp | Ý nghĩa | Tình huống phù hợp |
| --- | --- | --- |
| `class A<T> implements Sink<T>` | Giữ `T` là tham số kiểu của lớp | Lớp xử lý dùng lại cho nhiều kiểu |
| `class B implements Sink<String>` | Cố định `T = String` | Lớp chuyên xử lý một loại dữ liệu |
| `class C<E> implements Sink<E>` | Đổi tên tham số kiểu khi truyền vào giao diện | Tên `E` diễn đạt vai trò phần tử tốt hơn |

Lưu ý: `implements Sink` (không có tham số kiểu) là **raw type**. Cú pháp này vẫn được trình biên dịch chấp nhận để tương thích mã cũ nhưng làm mất kiểm tra kiểu tại biên dịch; không dùng để viết API mới.

## 4. Ví dụ hoàn chỉnh: Repository generic với ràng buộc kiểu

Một vấn đề thường gặp ở tầng dữ liệu là **kiểu khóa định danh phải khớp với kiểu ID của đối tượng**. Có thể thể hiện yêu cầu ấy trực tiếp trong hệ thống kiểu:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;

// Đối tượng có ID với kiểu do bên sử dụng quyết định.
interface Identifiable<ID> {
    ID id();
}

// E phải là đối tượng có ID đúng kiểu ID.
interface Repository<ID, E extends Identifiable<ID>> {
    void save(E entity);
    E getRequired(ID id);
    List<E> findAll();
}

// Giữ nguyên hai tham số kiểu khi triển khai hợp đồng.
final class InMemoryRepository<ID, E extends Identifiable<ID>>
        implements Repository<ID, E> {

    private final Map<ID, E> byId = new HashMap<>();

    @Override
    public void save(E entity) {
        Objects.requireNonNull(entity, "entity");
        ID id = Objects.requireNonNull(entity.id(), "id");
        byId.put(id, entity);
    }

    @Override
    public E getRequired(ID id) {
        E entity = byId.get(Objects.requireNonNull(id, "id"));
        if (entity == null) {
            throw new NoSuchElementException("Không có ID: " + id);
        }
        return entity;
    }

    @Override
    public List<E> findAll() {
        // Trả về snapshot không thể sửa; không lộ Map nội bộ.
        return Collections.unmodifiableList(new ArrayList<>(byId.values()));
    }
}

final class User implements Identifiable<Long> {
    private final Long id;
    private final String name;

    User(Long id, String name) {
        this.id = Objects.requireNonNull(id, "id");
        this.name = Objects.requireNonNull(name, "name");
    }

    @Override
    public Long id() {
        return id;
    }

    public String name() {
        return name;
    }
}

public class GenericRepositoryDemo {
    public static void main(String[] args) {
        Repository<Long, User> users = new InMemoryRepository<>();
        users.save(new User(7L, "Lan"));

        User found = users.getRequired(7L);
        System.out.println(found.name());       // Lan
        System.out.println(users.findAll().size()); // 1

        // users.getRequired("7"); // Lỗi biên dịch: ID phải là Long.
        // users.save("Lan");       // Lỗi biên dịch: cần User.
    }
}
~~~

Lưu mã trong `GenericRepositoryDemo.java`, biên dịch với JDK hiện đại:

~~~bash
javac GenericRepositoryDemo.java
java GenericRepositoryDemo
~~~

### Đọc chữ ký generic từ ngoài vào trong

1. `Identifiable<ID>` quy định một đối tượng cung cấp `id()` kiểu `ID`.
2. `Repository<ID, E extends Identifiable<ID>>` chỉ chấp nhận kiểu `E` có ID tương ứng với `ID`. Vì thế bên trong lớp triển khai, lời gọi `entity.id()` hợp lệ và trả về `ID`.
3. `InMemoryRepository<ID, E extends Identifiable<ID>> implements Repository<ID, E>` **phải lặp lại ràng buộc của `E`** khi khai báo lớp. Tham số kiểu của giao diện không tự trở thành tham số kiểu của lớp.
4. `User implements Identifiable<Long>` làm cho cặp `Repository<Long, User>` hợp lệ. Cặp `Repository<String, User>` không thỏa ràng buộc vì `User` có ID kiểu `Long`.
5. `Map<ID, E>` lưu các cặp khóa và đối tượng đúng kiểu; lớp trả về `E` từ `getRequired` mà không cần ép kiểu thủ công.

Trong ví dụ, `HashMap` không đảm bảo thứ tự và không an toàn khi nhiều luồng cùng sửa. `save` với ID đã tồn tại sẽ thay thế giá trị cũ. `findAll` tạo bản chụp chỉ đọc tại thời điểm gọi, không phải danh sách cập nhật theo repository. Đó là các lựa chọn hành vi cụ thể của lớp triển khai, **không phải đặc tính mặc định của generic**.

Các cú pháp chính về generic xuất hiện từ Java 5. Ví dụ trên dùng thêm `@Override` cho phương thức triển khai interface, `Objects.requireNonNull` và toán tử diamond `<>`, là các tiện ích được hỗ trợ ở những bản Java sau và vẫn phổ biến hiện nay.

## 5. Kế thừa giao diện generic và thay thế tham số kiểu

Một giao diện có thể kế thừa giao diện generic khác. Khi đó, nó có thể **truyền tiếp** tham số kiểu hoặc **cố định** tham số kiểu:

~~~java
// Tiếp tục generic, giữ mối quan hệ ID - E.
interface SearchableRepository<ID, E extends Identifiable<ID>>
        extends Repository<ID, E> {
    List<E> searchByKeyword(String keyword);
}

// Cố định kiểu cho một miền cụ thể.
interface UserRepository extends Repository<Long, User> {
    // Có thể khai báo thêm phương thức riêng cho User.
}
~~~

Một lớp `implements UserRepository` phải triển khai đầy đủ các phương thức được thừa hưởng từ `Repository<Long, User>` (trừ khi là lớp abstract). Trong chữ ký triển khai, `ID` tương ứng với `Long` và `E` tương ứng với `User`.

Với lớp con, quy tắc tương tự: `class Sub<T> extends Base<T>` truyền tiếp tham số kiểu, còn `class Sub extends Base<String>` cố định tham số kiểu. Chỉ sử dụng kế thừa lớp nếu thật sự có quan hệ mở rộng hành vi; có thể ưu tiên **ủy quyền (composition)** khi cần ghép chức năng.

## 6. Generic của giao diện/lớp và generic của phương thức

Tham số kiểu đặt ở tên giao diện hoặc lớp dùng được trong các phương thức instance của kiểu ấy. Một **phương thức generic** lại khai báo tham số kiểu riêng ngay trước kiểu trả về:

~~~java
final class CollectionTools {
    private CollectionTools() {}

    static <T> void copyAll(
            Iterable<? extends T> source,
            java.util.Collection<? super T> target) {
        for (T item : source) {
            target.add(item);
        }
    }
}

java.util.List<Integer> integers = java.util.Arrays.asList(1, 2, 3);
java.util.List<Number> numbers = new java.util.ArrayList<>();
CollectionTools.copyAll(integers, numbers);
~~~

Trong `static <T> void copyAll(...)`, `<T>` thuộc **chính phương thức**, không phụ thuộc một lớp generic nào. Trình biên dịch suy luận `T` từ đối số (ở đây có thể chọn `Integer`). Phương thức `static` không thể dùng trực tiếp tham số kiểu `T` của một lớp `class Box<T>`; muốn generic, nó phải khai báo tham số kiểu của riêng mình.

Hai wildcard ở trên tuân theo nguyên tắc **PECS** (*Producer Extends, Consumer Super*):

- `Iterable<? extends T>` là **nguồn**: ta đọc mỗi phần tử dưới dạng `T`. Ví dụ, nguồn `Iterable<Integer>` có thể được đọc thành `Number`.
- `Collection<? super T>` là **đích**: ta có thể thêm phần tử kiểu `T` vào một collection nhận `T` hoặc kiểu cha của `T`.

Điều này hữu ích khi thiết kế phương thức tiêu thụ/sản xuất dữ liệu qua các giao diện collection. Không mặc định dùng wildcard ở mọi nơi: khi cần cả đọc và ghi cùng một kiểu chính xác, tham số kiểu cụ thể như `List<T>` thường rõ ràng hơn.

## 7. Những giới hạn quan trọng khi dùng generic

### 7.1. Generic trong Java bất biến về kiểu (*invariant*)

Mặc dù `Integer extends Number`, `List<Integer>` **không phải** là `List<Number>`. Tương tự, `Sink<Integer>` không phải `Sink<Number>`:

~~~java
java.util.List<Integer> ints = java.util.Arrays.asList(1, 2);
// java.util.List<Number> nums = ints; // Không biên dịch.

java.util.List<? extends Number> readable = ints; // Hợp lệ.
Number first = readable.get(0);
// readable.add(3); // Không được thêm Integer vì kiểu phần tử cụ thể chưa biết.
~~~

Wildcard giúp diễn đạt quan hệ sử dụng hợp lệ, nhưng không làm cho hai kiểu generic trở thành quan hệ kế thừa tùy ý.

### 7.2. Type erasure: tham số kiểu chủ yếu được kiểm tra lúc biên dịch

Trình biên dịch Java áp dụng **type erasure**: phần lớn thông tin tham số kiểu không tồn tại như một loại đối tượng riêng biệt ở runtime. Vì vậy:

~~~java
// Không hợp lệ:
// if (object instanceof Repository<Long, User>) { ... }
// E entity = new E();
// E[] array = new E[10];

// Hợp lệ khi chỉ cần kiểm tra loại giao diện, không kiểm tra tham số cụ thể:
if (object instanceof Repository<?, ?>) {
    // Vẫn chưa biết chính xác ID và E.
}
~~~

Không thể khai báo hai overload chỉ khác tham số kiểu, chẳng hạn `process(List<String>)` và `process(List<Integer>)`, vì sau erasure chúng có cùng chữ ký ở mức JVM. Khi cần biết kiểu thực ở runtime (ví dụ cho reflection hoặc chuyển đổi dữ liệu), có thể truyền một `Class<T>` hoặc một mô tả kiểu phù hợp làm đối số tường minh.

Java có thể sinh *bridge method* để duy trì cơ chế override và đa hình khi generic bị xóa kiểu. Bạn vẫn viết phương thức theo kiểu tĩnh đã khai báo trong hợp đồng; không cần tự tạo bridge method.

### 7.3. Không dùng kiểu nguyên thủy trực tiếp làm tham số kiểu

`Repository<long, User>` không hợp lệ. Tham số kiểu phải là **kiểu tham chiếu**, chẳng hạn `Long` thay vì `long`. Java có boxing/unboxing cho kiểu wrapper, nhưng điều đó không loại bỏ hoàn toàn chi phí tạo đối tượng và giá trị `null`; cân nhắc khi xử lý dữ liệu hiệu năng cao.

### 7.4. Tránh raw type và ép kiểu không kiểm soát

~~~java
Sink<String> safe = new StringLengthSink();
safe.accept("abc"); // An toàn kiểu.

// Tránh viết:
// Sink raw = new StringLengthSink();
// raw.accept(123); // Cảnh báo unchecked, có thể lỗi ClassCastException khi chạy.
~~~

Hãy xử lý cảnh báo generic tại nguồn. Chỉ dùng `@SuppressWarnings("unchecked")` trong phạm vi nhỏ nếu thật sự cần làm việc tại ranh giới với API không có thông tin kiểu và đã kiểm chứng tính đúng đắn.

## 8. Các nguyên tắc thiết kế API hữu ích ngày nay

| Nguyên tắc | Tại sao |
| --- | --- |
| Tham số hóa **giao diện** trước, để lớp triển khai chọn cách xử lý | API phía gọi ít phụ thuộc cấu trúc lưu trữ nội bộ |
| Giữ quan hệ kiểu bằng `E extends Identifiable<ID>` khi có ràng buộc thực | Chặn sớm tổ hợp `ID` và entity không tương thích |
| Dùng `implements Contract<X>` thay cho raw `implements Contract` | Bảo toàn kiểm tra kiểu và chữ ký override |
| Dùng `? extends T` cho nguồn đọc, `? super T` cho đích ghi khi cần | Cho phép đối số đa dạng mà vẫn an toàn kiểu |
| Ưu tiên collection được tham số hóa như `List<E>`, `Map<ID, E>` | Tránh trả về `Object` hoặc yêu cầu ép kiểu từ bên gọi |
| Kiểm tra lỗi hợp đồng qua `@Override` và trình biên dịch | Phát hiện nhanh chữ ký triển khai không khớp |
| Tách hợp đồng generic khỏi tính đồng thời và cách lưu trữ | Generic không tự đảm bảo thread safety, bất biến hay thứ tự |

Với code Java hiện đại, `new InMemoryRepository<>()` thường dễ đọc hơn việc lặp lại toàn bộ kiểu ở phía phải; toán tử diamond chỉ rút gọn cú pháp khởi tạo, **không thay đổi** nguyên tắc kiểm tra kiểu. Ngoài ra, hãy dùng `Optional<E>` (từ Java 8) khi API cần biểu diễn rõ trường hợp không tìm thấy, hoặc quy định rõ phương thức sẽ ném ngoại lệ như `getRequired` trong ví dụ.

## 9. Tự luyện tập

**Bài 1.** Cho:

~~~java
interface Formatter<T> {
    String format(T input);
}
~~~

Hãy viết `JsonLikeFormatter<T> implements Formatter<T>` (định dạng đơn giản thành chuỗi) và `IntegerFormatter implements Formatter<Integer>`. Tự kiểm tra hai lớp có triển khai đúng `format(T)` và `format(Integer)` hay không.

**Bài 2.** Dự đoán kết quả biên dịch:

~~~java
Repository<Long, User> a = new InMemoryRepository<>();
// Repository<String, User> b = new InMemoryRepository<>();
~~~

`a` hợp lệ; `b` không hợp lệ vì `User implements Identifiable<Long>`, không phải `Identifiable<String>`.

**Bài 3.** Thiết kế `interface Cache<K, V>` với `void put(K key, V value)` và `V getRequired(K key)`, rồi viết `InMemoryCache<K, V> implements Cache<K, V>` bằng `Map<K, V>`. Hãy xác định trước quy ước cho khóa thiếu, giá trị `null`, cập nhật cùng khóa và truy cập từ nhiều luồng. Đây là những quyết định API cần được xác định riêng; generic chỉ bảo đảm sự nhất quán về kiểu.

**Ghi nhớ:** Giao diện generic mô tả hợp đồng theo các tham số kiểu; lớp triển khai có thể giữ hoặc cố định các tham số đó. Ràng buộc kiểu, wildcard và type erasure quyết định cách sử dụng hợp đồng an toàn trong những ứng dụng Java hiện đại.
