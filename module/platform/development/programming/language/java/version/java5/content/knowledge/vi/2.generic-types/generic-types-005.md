# Nhiều tham số kiểu và quan hệ giữa các tham số

> **Chương:** Kiểu generic — **Module:** `JAVA_VERSION_JAVA5`. Java 5 đưa *generics* vào ngôn ngữ; từ đó, một kiểu hoặc phương thức có thể khai báo nhiều tham số kiểu và mô tả quan hệ giữa dữ liệu đầu vào, đầu ra, khóa, giá trị hoặc các phần tử trong một cấu trúc. Bài học chỉ tập trung vào các cơ chế vẫn hữu ích trong Java hiện đại. Những ví dụ dùng API/cú pháp xuất hiện sau Java 5 sẽ được ghi rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Khai báo lớp, giao diện và phương thức có từ hai tham số kiểu trở lên, chẳng hạn `Pair<A, B>`, `Map<K, V>` và `BiFunction<T, U, R>`.
2. Phân biệt **tham số kiểu độc lập** với **tham số kiểu có quan hệ** qua việc lặp lại tên kiểu, giới hạn `extends` và wildcard.
3. Chỉ rõ kiểu nào được giữ nguyên, kiểu nào được chuyển đổi, và kiểu nào phải là kiểu con của kiểu khác trong chữ ký API.
4. Sử dụng type inference, bounded type parameter và quy tắc PECS để thiết kế phương thức generic linh hoạt mà vẫn an toàn kiểu.
5. Nhận diện các giới hạn do *type erasure*, tính bất biến (*invariance*) của generics và các lỗi thiết kế API thường gặp.

## 2. Bức tranh tổng quát: nhiều tham số kiểu dùng để làm gì?

Tham số kiểu là một **biến biểu diễn kiểu**, được khai báo trong dấu `<...>`. Lớp `List<E>` có một tham số kiểu; `Map<K, V>` có hai; `BiFunction<T, U, R>` có ba. Mỗi tham số đại diện cho **một vai trò** trong hợp đồng API.

| Ví dụ | Ý nghĩa của các tham số | Quan hệ được diễn đạt |
|---|---|---|
| `Pair<A, B>` | `A` là kiểu phần tử thứ nhất, `B` là kiểu phần tử thứ hai | Hai vị trí có thể chứa hai kiểu khác nhau |
| `Map<K, V>` | `K` là kiểu khóa, `V` là kiểu giá trị | Mỗi entry ghép một khóa kiểu `K` với giá trị kiểu `V` |
| `Map.Entry<K, V>` | Khóa và giá trị của **cùng một entry** | `getKey()` trả `K`; `getValue()` trả `V` |
| `Function<T, R>` | `T` là đầu vào, `R` là kết quả | Một lời gọi `apply(T)` tạo ra `R` |
| `BiFunction<T, U, R>` | Hai kiểu đầu vào `T`, `U` và một kiểu kết quả `R` | `apply(T, U)` trả `R` |
| `Repository<ID, ENTITY>` (do ứng dụng khai báo) | Kiểu định danh và kiểu thực thể | `findById(ID)` trả về thực thể cùng kiểu `ENTITY` |

`Map` và `Map.Entry` đã có từ trước Java 5 nhưng được **bổ sung generic** ở Java 5. `Function`/`BiFunction` là các giao diện của Java 8; chúng minh họa rõ cách những hợp đồng generics từ Java 5 tiếp tục được sử dụng hiện nay.

Điều cần phân biệt:

- **Độc lập:** `Pair<String, Integer>` có hai kiểu khác nhau; `A` và `B` không bắt buộc có quan hệ kế thừa.
- **Đồng nhất ở các vị trí:** nếu một phương thức dùng cùng biến kiểu `T` ở nhiều vị trí, compiler tìm một kiểu `T` thỏa mãn tất cả các ràng buộc.
- **Giới hạn:** `<T extends Number>` chỉ chấp nhận kiểu thỏa mãn giới hạn trên `Number`.
- **Quan hệ giữa hai biến kiểu:** `<Parent, Child extends Parent>` phát biểu rõ `Child` phải tương thích như kiểu con của `Parent`.
- **Hướng truyền dữ liệu:** `? extends T` mô tả nguồn tạo ra giá trị đọc được như `T`; `? super T` mô tả đích có thể nhận giá trị kiểu `T`.

Tên `K`/`V` hoặc `A`/`B` chỉ là quy ước, không có ý nghĩa đặc biệt với JVM. **Chính vị trí xuất hiện và ràng buộc của chúng** tạo nên hợp đồng kiểu.

## 3. Khai báo lớp với hai tham số kiểu

### 3.1. `Pair<A, B>`: hai thành phần có kiểu độc lập

Ví dụ một lớp chứa mã yêu cầu và số lần thử:

~~~java
public final class Pair<A, B> {
    private final A first;
    private final B second;

    private Pair(A first, B second) {
        this.first = first;
        this.second = second;
    }

    public static <X, Y> Pair<X, Y> of(X first, Y second) {
        return new Pair<>(first, second);
    }

    public A first() {
        return first;
    }

    public B second() {
        return second;
    }
}
~~~

Sử dụng lớp:

~~~java
Pair<String, Integer> attempt = Pair.of("JOB-17", 3);

String jobId = attempt.first();
int retries = attempt.second(); // Unboxing Integer -> int.

Pair<Long, String> user = Pair.of(101L, "Minh");
Long id = user.first();
String name = user.second();

// Pair<String, Integer> invalid = Pair.of(123, "JOB-17");
// Lỗi biên dịch: kiểu của hai thành phần không đúng hợp đồng khai báo.
~~~

Điểm đáng chú ý:

- `Pair<A, B>` có **hai tham số kiểu ở cấp lớp**. Bên trong lớp, `A` và `B` xuất hiện trong kiểu của trường, tham số constructor và kiểu trả về.
- `Pair<String, Integer>` và `Pair<Long, String>` dùng **cùng một định nghĩa lớp** với các kiểu cụ thể khác nhau.
- `static <X, Y> Pair<X, Y> of(...)` có **tham số kiểu riêng của phương thức static**. Phương thức static không thể tham chiếu trực tiếp `A`/`B` của từng đối tượng; vì thế nó tự khai báo `<X, Y>`.
- `new Pair<>(...)` dùng toán tử diamond (Java 7+). Với Java 5, phải chỉ rõ kiểu ở lời gọi constructor: `new Pair<X, Y>(first, second)`.
- Hai trường `final` giúp tham chiếu trong `Pair` không bị gán lại sau khi tạo; nhưng nếu đối tượng mà một trường trỏ tới là mutable, bản thân đối tượng ấy vẫn có thể thay đổi. Đó là **bất biến nông**, không phải bất biến sâu.

Trong Java hiện đại, một cấu trúc dữ liệu đơn giản cũng có thể biểu diễn bằng `record Pair<A, B>(A first, B second) {}` (records được chuẩn hóa ở Java 16). Generics và quan hệ `A`/`B` vẫn giữ nguyên; `record` chỉ rút gọn phần khai báo dữ liệu.

### 3.2. Khi nào chọn hai tham số thay vì một?

Nếu hai giá trị **có thể khác kiểu**, dùng `<A, B>`. Nếu mọi vị trí **phải vận hành theo cùng một kiểu được tham số hóa**, dùng một biến kiểu `<T>` lặp lại ở những vị trí đó.

~~~java
// Hai vai trò độc lập:
Pair<String, Integer> productQuantity = Pair.of("SSD", 2);

// Hai giá trị đều được nhìn dưới cùng một kiểu trong API:
Pair<String, String> endpoints = Pair.of("api-a", "api-b");
~~~

Một biến `T` lặp lại ở nhiều tham số **không đảm bảo hai đối số có cùng lớp runtime chính xác**. Compiler có thể chọn một kiểu cha chung. Ví dụ, `String` và `Integer` đều gán được cho `Object` nên phương thức `<T>` nhận hai `T` vẫn có thể nhận chúng khi `T` được suy luận thành `Object`. Điều được đảm bảo là **tương thích kiểu theo hợp đồng compile-time**, không phải đồng nhất lớp runtime.

## 4. Mối quan hệ được tạo ra khi dùng cùng tên kiểu

Giả sử ta muốn nối các phần tử vào danh sách đích:

~~~java
import java.util.ArrayList;
import java.util.List;

public class AppendExample {
    static <T> void append(List<T> destination, List<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Number> numbers = new ArrayList<>();
        List<Integer> integers = List.of(1, 2, 3);

        append(numbers, integers);
        System.out.println(numbers); // [1, 2, 3]
    }
}
~~~

`T` xuất hiện ở **hai tham số**: đích chứa `T`, nguồn chứa các phần tử thuộc một kiểu con của `T`. Ở lời gọi trên, `T` có thể là `Number`. Không cần ép kiểu; compiler chứng minh rằng mỗi phần tử của `List<Integer>` có thể thêm vào `List<Number>`.

`List.of` ra đời ở Java 9; thay bằng `Arrays.asList(1, 2, 3)` nếu cần chạy ví dụ trên môi trường Java cũ. Phần generic `<T>` và `? extends T` xuất hiện từ Java 5.

**Vì sao không chỉ dùng `List<?>` cho cả hai bên?**

~~~java
// Ý tưởng không an toàn:
// static void appendUnknown(List<?> target, List<?> source) {
//     target.add(source.get(0)); // Không biên dịch.
// }
~~~

Mỗi ký hiệu `?` có thể là **một kiểu chưa biết khác nhau**. Compiler không có bằng chứng rằng phần tử lấy từ `source` an toàn để chèn vào `target`. Một biến kiểu được **đặt tên** như `T` giúp biểu diễn và ràng buộc các vị trí với nhau.

**Nguyên tắc:** nếu cần diễn đạt quan hệ giữa đầu vào và đầu ra, hoặc giữa nhiều tham số, thường cần biến kiểu được đặt tên (`T`, `K`, `V`, ...) thay vì dùng wildcard độc lập khắp nơi.

## 5. Phương thức có nhiều tham số kiểu: `<A, B, R>`

Một phương thức generic có thể khai báo các tham số kiểu **độc lập với kiểu của lớp chứa nó**. Xét bài toán ghép hai danh sách theo từng vị trí và tạo ra một kết quả mới.

### 5.1. Ví dụ `zipWith`: hai nguồn, một kết quả

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;

public class ZipWithExample {
    static <A, B, R> List<R> zipWith(
            List<? extends A> left,
            List<? extends B> right,
            BiFunction<? super A, ? super B, ? extends R> combine) {

        if (left.size() != right.size()) {
            throw new IllegalArgumentException("Hai danh sách phải cùng kích thước");
        }

        List<R> result = new ArrayList<>();
        for (int i = 0; i < left.size(); i++) {
            R item = combine.apply(left.get(i), right.get(i));
            result.add(item);
        }
        return result;
    }

    public static void main(String[] args) {
        List<String> names = List.of("Bút", "Vở", "Sách");
        List<Integer> quantities = List.of(4, 2, 1);

        List<String> summaries = zipWith(
                names,
                quantities,
                (name, quantity) -> name + ": " + quantity
        );

        System.out.println(summaries);
        // [Bút: 4, Vở: 2, Sách: 1]
    }
}
~~~

Trong lời gọi này, có thể hiểu `A = String`, `B = Integer` và `R = String`:

| Vị trí | Quan hệ kiểu |
|---|---|
| `List<? extends A> left` | Cung cấp phần tử đọc được như kiểu `A` |
| `List<? extends B> right` | Cung cấp phần tử đọc được như kiểu `B` |
| `BiFunction<? super A, ? super B, ? extends R>` | Nhận dữ liệu thuộc kiểu `A`/`B` và tạo kết quả đọc được như `R` |
| `List<R>` | Kết quả luôn là danh sách phần tử thuộc kiểu `R` |

Vì sao cần **ba** tham số kiểu? Hai đầu vào có thể khác kiểu và đầu ra có thể là kiểu thứ ba. Nếu dùng một `T` cho tất cả, API sẽ mất khả năng diễn đạt sự khác biệt này hoặc cần ép kiểu không cần thiết.

`BiFunction` và lambda ra đời ở Java 8, `List.of` ở Java 9; chúng vẫn sử dụng cú pháp khai báo generic đã có từ Java 5. Hàm trên cố ý ném lỗi khi hai danh sách khác số phần tử để tránh lặng lẽ làm mất dữ liệu. Một API khác có thể chọn chính sách ghép đến độ dài nhỏ hơn, nhưng nên nêu rõ trong hợp đồng.

### 5.2. Định nghĩa kiểu ở đâu?

~~~java
class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    // R là biến kiểu của phương thức, có thể khác T của lớp.
    <R> R convert(java.util.function.Function<? super T, ? extends R> mapper) {
        return mapper.apply(value);
    }

    // U là biến kiểu riêng của phương thức static.
    static <U> Holder<U> of(U value) {
        return new Holder<>(value);
    }
}
~~~

- `T` tồn tại trong **phạm vi của lớp `Holder<T>`**.
- `R` tồn tại trong **phạm vi phương thức `convert`**, diễn đạt kiểu kết quả chuyển đổi.
- `U` tồn tại trong **phạm vi phương thức static `of`**. Phương thức static không dùng được `T` của đối tượng mà không tự khai báo biến kiểu.
- Có thể viết tên biến kiểu khác nhau theo vai trò, chẳng hạn `ID`, `ENTITY`, `IN`, `OUT`; chúng vẫn là biến kiểu hợp lệ của Java.

Tránh viết một phương thức `<T>` nằm bên trong lớp `Holder<T>` chỉ để tái sử dụng chữ `T`: trong phạm vi phương thức, `T` mới có thể **che khuất** `T` của lớp và gây hiểu nhầm. Chọn tên khác khi vai trò khác nhau.

## 6. Tương tác giữa hai tham số của `Map<K, V>`

`Map<K, V>` là ví dụ thực tế nhất về một API hai tham số kiểu. Khi sử dụng:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("keyboard", 12);
stock.put("monitor", 3);

Integer keyboardCount = stock.get("keyboard");
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String sku = entry.getKey();
    Integer count = entry.getValue();
    System.out.println(sku + " = " + count);
}
~~~

Chữ ký của các phương thức và cấu trúc bên trong đã liên kết vai trò của `K` và `V`:

- `put(K key, V value)` nhận khóa và giá trị với kiểu được khai báo.
- `get(Object key)` trả `V` (hoặc `null`), vì chữ ký `Map.get` cố ý nhận `Object` thay vì `K`. **Đừng suy luận** rằng Java luôn buộc đối số truy vấn `get` có kiểu `K` ở thời điểm biên dịch.
- `entrySet()` cho phép duyệt `Set<Map.Entry<K, V>>`, trong đó `getKey()` có kiểu `K` và `getValue()` có kiểu `V`.
- `Map<K, V>` không tự đảm bảo mọi giá trị `V` là duy nhất hoặc khóa và giá trị có quan hệ nghiệp vụ cụ thể; nó chủ yếu mô tả **kiểu của từng vai trò**.

### 6.1. Biến đổi cấu trúc kết quả: `Map<K, V>` thành `Map<V, List<K>>`

Nếu nhiều khóa cùng trỏ đến một giá trị, đảo map thành `Map<V, K>` có thể làm mất khóa. Phương thức sau nhóm tất cả các khóa theo giá trị:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class GroupKeysExample {
    static <K, V> Map<V, List<K>> groupKeysByValue(Map<K, V> source) {
        Map<V, List<K>> result = new HashMap<>();

        for (Map.Entry<K, V> entry : source.entrySet()) {
            result.computeIfAbsent(
                    entry.getValue(),
                    ignored -> new ArrayList<>()
            ).add(entry.getKey());
        }
        return result;
    }

    public static void main(String[] args) {
        Map<String, Integer> source = Map.of(
                "job-A", 200,
                "job-B", 200,
                "job-C", 404
        );

        Map<Integer, List<String>> grouped = groupKeysByValue(source);
        System.out.println(grouped.get(200)); // [job-A, job-B] hoặc [job-B, job-A]
    }
}
~~~

Đây là **một quan hệ kiểu cụ thể**: đầu vào có khóa `K` và giá trị `V`; đầu ra dùng `V` làm khóa, còn giá trị là **danh sách `K`**. Không cần ép kiểu. Thứ tự phần tử trong từng danh sách phụ thuộc vào thứ tự duyệt map nguồn; `Map.of` không cam kết thứ tự duyệt.

`computeIfAbsent` được thêm vào `Map` ở Java 8 và `Map.of` ở Java 9. Bài toán và chữ ký generic vẫn áp dụng với Java hiện đại, dù cách cài đặt trên Java 5 cần dùng `get`/`put` thủ công.

**Lưu ý về khóa:** các kiểu dùng làm khóa map cần có hợp đồng `equals`/`hashCode` phù hợp và tránh thay đổi trạng thái ảnh hưởng đến chúng khi đang nằm trong map. Quan hệ `K`/`V` không thay thế những quy tắc này.

## 7. Quan hệ subtype giữa các tham số: `<Parent, Child extends Parent>`

Hai biến kiểu không nhất thiết độc lập. Có thể yêu cầu biến kiểu thứ hai có quan hệ kế thừa với biến thứ nhất:

~~~java
import java.util.ArrayList;
import java.util.List;

class MergeExample {
    static <Parent, Child extends Parent> List<Parent> merge(
            Parent first,
            List<Child> additions) {
        List<Parent> result = new ArrayList<>();
        result.add(first);
        result.addAll(additions);
        return result;
    }

    static void demo() {
        List<Number> numbers = merge(
                3.5, // Double, có thể được nhìn như Number.
                List.of(1, 2, 3) // List<Integer>.
        );
        System.out.println(numbers);
    }
}
~~~

Phần `Child extends Parent` diễn đạt **Child phải là subtype của Parent** (hoặc chính Parent). Các tham số kiểu được khai báo theo thứ tự để `Child` có thể dùng `Parent` trong giới hạn. Trong ví dụ, có thể suy luận `Parent = Number`, `Child = Integer`.

Tuy nhiên, nếu `Child` chỉ xuất hiện **một lần** trong chữ ký, có thể viết gọn hơn:

~~~java
static <Parent> List<Parent> merge(
        Parent first,
        List<? extends Parent> additions) {
    List<Parent> result = new java.util.ArrayList<>();
    result.add(first);
    result.addAll(additions);
    return result;
}
~~~

**Quy tắc thiết kế:** chỉ đặt tên một tham số kiểu mới khi cần **tham chiếu lại nó** hoặc diễn đạt một quan hệ không thể nói rõ bằng wildcard. Trong API công khai, thêm biến kiểu mà không mang thêm ý nghĩa sẽ khiến chữ ký phức tạp hơn.

## 8. Giới hạn kiểu: một tham số bị ràng buộc bởi hợp đồng khác

### 8.1. Giới hạn trên với `extends`

Giả sử ta cần trả về các khóa có thứ tự tự nhiên từ một map:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

class KeySorter {
    static <K extends Comparable<? super K>, V>
    List<K> sortedKeys(Map<K, V> values) {
        List<K> keys = new ArrayList<>(values.keySet());
        Collections.sort(keys);
        return keys;
    }
}
~~~

Ở đây:

- `K` vừa là **kiểu khóa của map**, vừa là **kiểu phần tử của danh sách kết quả**.
- `K extends Comparable<? super K>` đảm bảo khóa có thể so sánh với khóa cùng kiểu theo hợp đồng phù hợp; dùng `? super K` để hỗ trợ cả một kiểu `K` triển khai `Comparable` của một kiểu cha.
- `V` độc lập: không có yêu cầu về khả năng so sánh, vì thuật toán chỉ sắp xếp **khóa**.

Thay `<K extends Comparable<? super K>, V>` bằng `<K, V>` rồi gọi `Collections.sort(keys)` sẽ không biên dịch: compiler không có bằng chứng rằng mọi `K` đều có thể so sánh theo thứ tự tự nhiên.

**Chú ý:** nếu map chứa khóa `null` hoặc các đối tượng có `compareTo` không tuân thủ hợp đồng so sánh, việc sắp xếp vẫn có thể thất bại. Giới hạn kiểu cung cấp hợp đồng cấp kiểu, không tự kiểm tra toàn bộ dữ liệu runtime.

### 8.2. Nhiều giới hạn (*intersection bound*)

Java cho phép một biến kiểu có nhiều giới hạn với ký hiệu `&`:

~~~java
static <T extends Number & Comparable<T>> T maxNumber(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}

Integer bigger = maxNumber(5, 9);      // 9
Double greater = maxNumber(2.5, 1.5); // 2.5
~~~

Trong `<T extends Number & Comparable<T>>`, `T` phải thỏa **cả hai** hợp đồng: là `Number` và triển khai `Comparable<T>`. Nếu có giới hạn là lớp thì lớp phải đứng **đầu tiên**; các giới hạn sau là giao diện. Không thể đưa nhiều lớp không có quan hệ kế thừa vào một intersection bound để mô phỏng đa kế thừa.

Mỗi giới hạn chỉ nên xuất hiện khi phương thức cần sử dụng khả năng đó. Không thêm giới hạn chỉ để “chặt chẽ hơn” nếu nó loại bỏ các kiểu hợp lệ mà thuật toán vẫn có thể xử lý.

### 8.3. Giới hạn tự tham chiếu: `<E extends Enum<E>>`

Đây là một mẫu quan hệ đặc biệt, có sẵn trong các API hiện đại:

~~~java
import java.util.EnumSet;

enum Access { READ, WRITE, ADMIN }

class EnumHelpers {
    static <E extends Enum<E>> EnumSet<E> one(E value) {
        return EnumSet.of(value);
    }

    static void demo() {
        EnumSet<Access> permissions = one(Access.READ);
        System.out.println(permissions.contains(Access.READ)); // true
    }
}
~~~

`E extends Enum<E>` ràng buộc `E` là một kiểu enum. Cả `EnumSet` và mẫu giới hạn này vẫn rất hữu ích để tạo thư viện làm việc với **bất kỳ enum nào** mà không đánh mất kiểu cụ thể. Đây là một ví dụ của **F-bounded polymorphism**: biến kiểu xuất hiện trong chính giới hạn của nó. Không cần tự tái tạo kiểu `Enum`; hãy sử dụng các API chuẩn.

## 9. Wildcard khi nhiều tham số đi qua các tầng API

### 9.1. Vì sao `Map<String, Integer>` không phải `Map<Object, Number>`?

Generics của Java **bất biến (invariant)**: mặc dù `String` là subtype của `Object` và `Integer` là subtype của `Number`, một `Map<String, Integer>` **không** là subtype của `Map<Object, Number>`. Nếu được phép gán trực tiếp, mã có thể chèn khóa hoặc giá trị sai kiểu vào map gốc.

~~~java
Map<String, Integer> source = new java.util.HashMap<>();
// Map<Object, Number> wrong = source; // Lỗi biên dịch.

Map<? extends Object, ? extends Number> readable = source;
// readable.put("another", 10); // Không an toàn để ghi: kiểu cụ thể chưa biết.
~~~

Wildcard cung cấp **khả năng quan sát theo kiểu rộng hơn** mà vẫn giữ an toàn kiểu. Mỗi `?` có ý nghĩa độc lập trừ khi được liên kết qua biến kiểu được đặt tên trong chữ ký.

### 9.2. Sao chép entry giữa hai map có kiểu tương thích

~~~java
import java.util.HashMap;
import java.util.Map;

public class CopyMapExample {
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    public static void main(String[] args) {
        Map<String, Integer> input = Map.of("A", 10, "B", 20);
        Map<Object, Number> output = new HashMap<>();
        copyEntries(input, output);
        System.out.println(output);
    }
}
~~~

Đọc chữ ký này theo **PECS — Producer Extends, Consumer Super**:

| Vai trò | Kiểu | Thao tác được đảm bảo an toàn |
|---|---|---|
| `source` — nguồn | `Map<? extends K, ? extends V>` | Lấy khóa như `K`, lấy giá trị như `V` |
| `destination` — đích | `Map<? super K, ? super V>` | Thêm khóa kiểu `K` và giá trị kiểu `V` |
| Từng entry | `Map.Entry<? extends K, ? extends V>` | Đọc khóa/giá trị từ nguồn, không cần ép kiểu |

`K` và `V` ở đây **được dùng lại trong cả hai tham số**: compiler phải tìm các kiểu `K`/`V` làm cầu nối giữa dữ liệu nguồn và cấu trúc đích. Nếu đích là `Map<Number, String>` còn nguồn là `Map<String, Integer>`, các ràng buộc sẽ không thỏa vì khóa chuỗi không thể thêm như một `Number`.

Trên map cụ thể, `Map.putAll` đã cung cấp cơ chế sao chép rất hữu ích với wildcard. Ví dụ tự viết ở trên giúp phân tích quan hệ kiểu, không có ý định thay thế API chuẩn khi `putAll` đã phù hợp.

**Giới hạn:** hàm sao chép không tự thực hiện đồng bộ hóa. Nếu nhiều luồng truy cập cùng map, cần xét đến `ConcurrentHashMap`, khóa hoặc mô hình sở hữu dữ liệu theo yêu cầu nghiệp vụ.

## 10. Thiết kế API nhiều tham số cho ứng dụng

Một mô hình thực tế là repository nhận định danh kiểu `ID` và quản lý thực thể kiểu `ENTITY`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

interface Repository<ID, ENTITY> {
    void save(ID id, ENTITY entity);
    Optional<ENTITY> findById(ID id);
}

final class InMemoryRepository<ID, ENTITY>
        implements Repository<ID, ENTITY> {

    private final Map<ID, ENTITY> data = new HashMap<>();

    @Override
    public void save(ID id, ENTITY entity) {
        data.put(
                Objects.requireNonNull(id, "id"),
                Objects.requireNonNull(entity, "entity")
        );
    }

    @Override
    public Optional<ENTITY> findById(ID id) {
        return Optional.ofNullable(data.get(id));
    }
}

public class RepositoryExample {
    public static void main(String[] args) {
        Repository<Long, String> users = new InMemoryRepository<>();
        users.save(1001L, "An");

        String name = users.findById(1001L).orElse("Không tìm thấy");
        System.out.println(name); // An

        // users.save("1001", "An"); // Lỗi biên dịch: ID phải là Long.
        // Integer age = users.findById(1001L).orElse(0);
        // Lỗi biên dịch: kết quả là String, không phải Integer.
    }
}
~~~

Các mối quan hệ mà kiểu generic biểu diễn:

1. `Repository<ID, ENTITY>` tách **kiểu khóa** và **kiểu thực thể**.
2. `save(ID, ENTITY)` ràng buộc cả hai vai trò khi lưu.
3. `findById(ID)` nhận **cùng kiểu ID** và trả `Optional<ENTITY>` với **cùng kiểu ENTITY** đã khai báo.
4. `InMemoryRepository<ID, ENTITY> implements Repository<ID, ENTITY>` giữ nguyên hợp đồng qua lớp triển khai; kiểu không bị mất khi đi từ giao diện vào cài đặt.
5. Khi khai báo `Repository<Long, String>`, toàn bộ phương thức được nhìn dưới kiểu cụ thể `Long` và `String`.

`Optional` xuất hiện ở Java 8 và vẫn được dùng nhiều để biểu diễn kết quả có thể vắng mặt. `Objects.requireNonNull` xuất hiện ở Java 7. `HashMap` trong ví dụ **không thread-safe**; một repository được gọi đồng thời cần chọn cấu trúc và cách đồng bộ hóa phù hợp. Không suy ra khả năng chạy đồng thời chỉ từ việc có generics.

**Giới hạn của hợp đồng:** `Repository<Long, String>` chỉ đảm bảo *kiểu* định danh và thực thể. Nó không tự ràng buộc quan hệ nghiệp vụ như “giá trị ID phải bằng trường id nằm trong ENTITY”, không tự xác thực dữ liệu và không tạo transaction.

## 11. Suy luận kiểu (*type inference*) khi có nhiều tham số

Compiler Java thường xác định kiểu dựa trên đối số, kiểu mong đợi ở vị trí gán và các ràng buộc:

~~~java
Pair<String, Integer> a = Pair.of("timeout", 30);
Pair<Long, String> b = Pair.of(200L, "OK");

// Chỉ rõ kiểu khi cần hoặc khi muốn làm ý định thật tường minh:
Pair<String, Integer> c = Pair.<String, Integer>of("retries", 3);

// Kiểu suy luận được ràng buộc bởi biến nhận:
Pair<Object, Object> d = Pair.of("x", 42);

// Không thể đưa Integer vào vị trí B khi B phải là String:
// Pair<String, String> invalid = Pair.of("x", 42);
~~~

Trong API hiện đại, cách viết như `var item = Pair.of("x", 42);` (Java 10+) cũng có thể được compiler suy luận, nhưng **kiểu suy ra** phụ thuộc vào biểu thức bên phải. Dùng kiểu khai báo cụ thể khi nó giúp người đọc hiểu hợp đồng hoặc khi cần điều khiển giới hạn suy luận.

### 11.1. Cùng một biến kiểu không có nghĩa hai lớp runtime giống hệt nhau

~~~java
import java.util.List;

class TypeInferenceExample {
    static <T> List<T> together(T left, T right) {
        return List.of(left, right);
    }

    static void demo() {
        List<String> strings = together("A", "B");
        List<Object> mixed = together("A", 10);
        System.out.println(strings);
        System.out.println(mixed);
    }
}
~~~

`List<Object> mixed` hợp lệ: `T` có thể được suy luận là `Object` từ ngữ cảnh. Do đó, nếu yêu cầu là **hai đối số phải có cùng lớp runtime chính xác**, chỉ khai báo `<T>` là chưa đủ; cần kiểm tra dữ liệu/runtime theo hợp đồng riêng nếu bài toán thực sự cần điều kiện đó.

### 11.2. Khi type inference khó hiểu

Một chữ ký nhiều tham số kiểu với các wildcard lồng nhau có thể khiến thông báo lỗi dài. Cách phân tích:

1. Xác định **từng vai trò** (`A`: nguồn thứ nhất, `B`: nguồn thứ hai, `R`: kết quả).
2. Ghi lại **kiểu thực tế** ở lời gọi và **kiểu mong đợi** ở nơi gán.
3. Đọc giới hạn như các điều kiện: `X extends T` phải thỏa giới hạn trên; `? super T` phải nhận được `T`.
4. Nếu cần, thêm kiểu cục bộ rõ ràng hoặc chỉ định type witness như `Pair.<String, Integer>of(...)`.
5. Nếu API cần quá nhiều biến kiểu chỉ để gọi được, xem lại mô hình dữ liệu và hợp đồng; đôi khi một kiểu miền nghiệp vụ rõ ràng dễ dùng hơn.

Không dùng raw type hoặc ép kiểu không kiểm tra chỉ để “né” lỗi suy luận: như vậy sẽ chuyển lỗi compile-time thành lỗi runtime tiềm ẩn.

## 12. Type erasure và giới hạn trong Java hiện đại

Generics Java dựa chủ yếu trên **type erasure**. Compiler kiểm tra các ràng buộc khi biên dịch và mã bytecode không tạo riêng một lớp runtime cho mỗi tổ hợp tham số kiểu. Vì vậy:

~~~java
Pair<String, Integer> first = Pair.of("a", 1);
Pair<Long, Double> second = Pair.of(2L, 3.5);

System.out.println(first.getClass() == second.getClass()); // true
~~~

Một số hệ quả quan trọng:

| Tình huống | Hợp lệ? | Lý do |
|---|---|---|
| `new Pair<String, Integer>(...)` khi constructor cho phép | Có | Kiểu được kiểm tra khi biên dịch |
| `value instanceof Pair<?, ?>` | Có | Kiểm tra lớp runtime với wildcard không bị ràng buộc |
| `value instanceof Pair<String, Integer>` | Không | Không thể kiểm tra đối số kiểu cụ thể như một lớp runtime riêng |
| `new Pair<String, Integer>[5]` | Không | Không được tạo trực tiếp mảng của kiểu tham số hóa không reifiable |
| `Pair<int, Integer>` | Không | Tham số generic cần kiểu tham chiếu; primitive như `int` không hợp lệ |
| Quá tải `f(Pair<String, Integer>)` và `f(Pair<Long, Double>)` | Không | Sau erasure, hai chữ ký tham số có cùng dạng `Pair` |

Ví dụ một kiểu raw cần tránh:

~~~java
// Raw type làm mất một phần kiểm tra kiểu và có thể tạo cảnh báo unchecked:
// Pair raw = Pair.of("x", 2);
// Pair<String, Integer> typed = raw;
~~~

Vẫn có metadata generic được lưu trong một số chữ ký lớp/phương thức và có thể đọc bằng reflection; *erasure* không có nghĩa mọi dấu vết generic bị xóa khỏi mọi metadata. Tuy vậy, bạn không thể phân biệt hai đối tượng `Pair<String, Integer>` và `Pair<Long, Double>` chỉ bằng `getClass()`.

## 13. Lỗi thường gặp khi thiết kế quan hệ giữa các kiểu

### 13.1. Dùng `Object` khi mối quan hệ thật sự có thể được biểu đạt

~~~java
// Quá rộng: caller phải ép kiểu và có thể sai runtime.
// static Object convert(Object input) { ... }

// Giữ rõ kiểu đầu vào và kết quả:
static <IN, OUT> OUT convert(
        IN input,
        java.util.function.Function<? super IN, ? extends OUT> mapper) {
    return mapper.apply(input);
}
~~~

Trên Java hiện đại, nhiều trường hợp chỉ cần gọi trực tiếp `mapper.apply(input)`. Mục đích của ví dụ là thấy `IN` và `OUT` giữ quan hệ trong hợp đồng, không phải khuyến khích tạo wrapper vô ích.

### 13.2. Dùng quá nhiều tham số kiểu

Nếu một tham số kiểu chỉ xuất hiện một lần và không có ràng buộc đặc biệt, có thể dùng wildcard. Chẳng hạn `<T, U extends T> void add(List<T> list, U item)` thường có thể đơn giản thành `<T> void add(List<T> list, T item)`. Mỗi biến kiểu mới nên có lý do: **nối các vị trí với nhau** hoặc **phát biểu một giới hạn**.

### 13.3. Hiểu sai hướng đọc/ghi của wildcard

`List<? extends T>` thường cho phép đọc thành `T` nhưng không cho chèn phần tử kiểu `T` bất kỳ. `List<? super T>` cho phép thêm phần tử kiểu `T` nhưng khi đọc chỉ có thể chắc chắn một kiểu rộng như `Object`. Nếu phương thức **vừa đọc vừa ghi** cùng một danh sách với kiểu phần tử đã biết, thường dùng `List<T>`.

### 13.4. Nhầm lẫn an toàn kiểu với hợp đồng runtime

- `Map<K, V>` không kiểm tra nghiệp vụ, không đảm bảo khóa độc nhất theo logic ngoài quy tắc `equals`, không bảo đảm thứ tự nếu implementation không cam kết.
- `Pair<A, B>` không tự tạo equals/hashCode dựa trên hai thành phần khi bạn viết lớp thường. Nếu cần so sánh theo giá trị, hãy định nghĩa chúng hoặc dùng record khi phù hợp.
- `Repository<ID, ENTITY>` không tự tạo lưu trữ bền vững, transaction hoặc thread safety.
- `Future<V>` (nền tảng `java.util.concurrent` từ Java 5) diễn đạt **kiểu kết quả của tác vụ**; nó không đảm bảo tác vụ thành công, không chặn lỗi nghiệp vụ và có thể đòi hỏi xử lý hủy/ngắt/timeout.
- `AtomicReference<T>` kiểm soát các cập nhật atomic lên **tham chiếu**, không tự làm mọi đối tượng mutable bên trong trở nên thread-safe.

### 13.5. Thiết kế tên kiểu không truyền đạt vai trò

Ở cấu trúc generic tổng quát, `T`, `U`, `R` hoặc `K`, `V` là tên quen thuộc. Trong mã miền nghiệp vụ, `ID`, `ENTITY`, `REQUEST`, `RESPONSE` có thể rõ hơn:

~~~java
interface Handler<REQUEST, RESPONSE> {
    RESPONSE handle(REQUEST request);
}
~~~

Ở đây một phương thức `handle` liên kết trực tiếp hai tham số kiểu của giao diện. Tên mang ý nghĩa giúp người đọc kiểm tra hợp đồng mà không cần mở phần cài đặt.

## 14. Tổng hợp lựa chọn thiết kế

| Mục đích | Mẫu chữ ký | Khi nào nên dùng |
|---|---|---|
| Lưu hai thành phần có thể khác kiểu | `Pair<A, B>` | Dữ liệu nhỏ, hai vai trò rõ ràng; cân nhắc kiểu miền nghiệp vụ nếu ý nghĩa quan trọng |
| Ghép định danh với thực thể | `Repository<ID, ENTITY>` | Hợp đồng dữ liệu cần giữ qua nhiều lớp |
| Nhận nhiều giá trị cùng kiểu quan hệ | `<T> ... (T x, T y)` | Caller và compiler có thể xác định kiểu `T` chung |
| Một nguồn, một kết quả khác kiểu | `<IN, OUT> OUT ... (IN value, ...)` | Chuyển đổi dữ liệu có kiểu |
| Hai nguồn, một kết quả | `<A, B, R> R ... (A a, B b, ...)` | Kết hợp hai nguồn khác kiểu |
| Đòi hỏi subtype giữa các biến | `<Parent, Child extends Parent>` | Cần giữ rõ `Child` ở nhiều vị trí |
| Chỉ cần đọc phần tử subtype | `? extends T` | Tham số nguồn, đọc qua kiểu `T` |
| Chỉ cần nhận phần tử kiểu T | `? super T` | Tham số đích, thêm `T` an toàn |
| Cần khả năng so sánh | `<T extends Comparable<? super T>>` | Sắp xếp hoặc lựa chọn theo thứ tự tự nhiên |
| API làm việc với mọi enum | `<E extends Enum<E>>` | `EnumSet`, `EnumMap` và tiện ích xử lý enum |

**Nguyên tắc trọng tâm:** chọn số lượng tham số kiểu theo số lượng **vai trò kiểu thực sự độc lập**. Sau đó dùng lại tên kiểu, `extends` hoặc wildcard ở những vị trí cần liên hệ. Một chữ ký generic tốt cho phép compiler chứng minh điều mà người dùng API cần dựa vào.

## 15. Bài tập vận dụng

### Bài tập 1 — Xây dựng cấu trúc dữ liệu có hai vai trò

Viết `Pair<A, B>` chứa hai trường `final`, hai getter và static factory `of`. Tạo:

- `Pair<String, Integer>` cho mã sản phẩm và số lượng.
- `Pair<Long, Boolean>` cho định danh và trạng thái kích hoạt.
- Một lời gọi cố tình đảo vị trí kiểu để quan sát lỗi compiler.

**Tự giải thích:** tại sao factory phải khai báo `static <X, Y>` thay vì dùng trực tiếp `A`/`B` của lớp?

### Bài tập 2 — Dùng ba tham số kiểu

Viết `<A, B, R> List<R> zipWith(...)` nhận hai danh sách cùng kích thước và một `BiFunction`. Thử:

- `List<String>` + `List<Integer>` → `List<String>`, định dạng `"tên x số lượng"`.
- `List<Integer>` + `List<Integer>` → `List<Long>`, nhân hai số theo từng vị trí rồi chuyển thành `long`.
- Hai danh sách không cùng kích thước → ném `IllegalArgumentException` với thông báo rõ.

**Tự giải thích:** vì sao kiểu kết quả cần `R` riêng, không nên ép bằng `A` hoặc `B`?

### Bài tập 3 — Quan hệ producer/consumer

Viết `<K, V> void copyEntries(Map<? extends K, ? extends V> src, Map<? super K, ? super V> dst)`. Thử sao chép:

- `Map<String, Integer>` → `Map<Object, Number>`: hợp lệ.
- `Map<String, Integer>` → `Map<Number, Object>`: không hợp lệ.

**Tự giải thích:** từng `? extends` và `? super` bảo vệ thao tác đọc/ghi thế nào?

### Bài tập 4 — Bounded type parameter

Viết hàm `sortedKeys(Map<K, V>)` chỉ cho phép khóa có thứ tự tự nhiên. Kiểm tra `Map<String, Integer>` và giải thích tại sao không thể bỏ `K extends Comparable<? super K>` rồi vẫn dùng `Collections.sort` một cách an toàn.

### Bài tập 5 — Thiết kế theo miền nghiệp vụ

Tạo `Handler<REQUEST, RESPONSE>` với phương thức `RESPONSE handle(REQUEST request)`. Viết một implementation chuyển `String` sang `Integer`, xử lý đầu vào không hợp lệ bằng ngoại lệ phù hợp. Sau đó suy nghĩ: trong trường hợp nào nên dùng `Function<String, Integer>` có sẵn của Java 8 thay vì tạo giao diện mới?

## 16. Câu hỏi tự kiểm tra

1. Trong `Map<K, V>`, `K` và `V` có buộc phải là hai lớp khác nhau không?
2. Vì sao `Pair<String, Integer>` không tự động là subtype của `Pair<Object, Number>`?
3. Dùng cùng một biến kiểu `T` ở hai vị trí có đồng nghĩa với việc hai đối số luôn cùng lớp runtime không?
4. Khác nhau thế nào giữa `<T>`, `<? extends T>` và `<? super T>`?
5. Trong `<K extends Comparable<? super K>, V>`, giới hạn ràng buộc tham số nào và để làm gì?
6. Vì sao `Map<V, List<K>>` là kết quả an toàn hơn `Map<V, K>` khi nhóm những khóa có cùng giá trị?
7. Vì sao phương thức static trong `Pair<A, B>` cần khai báo tham số kiểu riêng?
8. Tại sao `instanceof Pair<String, Integer>` không hợp lệ trong Java?

## 17. Ghi nhớ

Từ Java 5 đến Java hiện đại, generics giúp kiểu dữ liệu trở thành một phần kiểm tra được của hợp đồng chương trình:

- **Nhiều tham số kiểu** mô tả các vai trò độc lập, như `K`/`V`, `A`/`B` hoặc `REQUEST`/`RESPONSE`.
- **Cùng biến kiểu ở nhiều vị trí** cho compiler cơ sở ràng buộc dữ liệu được trao đổi giữa tham số và kết quả.
- **Bound và wildcard** diễn đạt quan hệ subtype, hướng đọc/ghi và những khả năng tối thiểu mà thuật toán cần.
- **Type inference** giảm cú pháp lặp, nhưng không thay thế việc thiết kế chữ ký rõ ràng.
- **Type erasure** giới hạn những phép kiểm tra có thể thực hiện ở runtime; an toàn kiểu chủ yếu được kiểm tra khi biên dịch.

Khi đọc hoặc viết một API generic, hãy hỏi: **“Mỗi biến kiểu đại diện cho vai trò gì; nó xuất hiện ở những vị trí nào; và compiler cần chứng minh quan hệ nào giữa chúng?”** Đây là cách học generics có thể áp dụng trực tiếp vào collections, API chuyển đổi, repository và cả các kiểu kết quả đồng thời trong Java hiện đại.
