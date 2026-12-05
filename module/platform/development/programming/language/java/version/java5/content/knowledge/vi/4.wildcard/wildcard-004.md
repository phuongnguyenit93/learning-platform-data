# Tính bất biến của kiểu generic

> **Chương:** Wildcard  
> **Phạm vi:** Module `JAVA_VERSION_JAVA5` — các nền tảng của Java 5 còn được dùng trong Java hiện đại. Bài học tập trung vào tính bất biến (*invariance*) của kiểu generic và cách dùng wildcard để thiết kế API linh hoạt mà vẫn an toàn kiểu. Các ví dụ phân biệt rõ cơ chế có từ Java 5 với cú pháp hoặc API được bổ sung ở các phiên bản sau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích được vì sao quan hệ kế thừa giữa `Integer` và `Number` không tự động chuyển thành quan hệ kế thừa giữa `List<Integer>` và `List<Number>`.
2. Phân biệt **invariance** của generic với **covariance** của mảng trong Java.
3. Chọn đúng `List<T>`, `List<? extends T>`, `List<? super T>` hoặc `List<?>` tùy việc đọc, ghi và truyền dữ liệu.
4. Giải thích lỗi biên dịch thường gặp và sửa bằng chữ ký generic phù hợp, không dựa vào raw type hoặc ép kiểu không kiểm tra.
5. Áp dụng nguyên tắc này cho `Collection`, `Map`, `Comparator`, `Future`, `AtomicReference` và các API vẫn thiết thực trong Java hiện đại.
6. Hiểu giới hạn: wildcard không tự tạo immutable collection, không thay thế đồng bộ hóa và không bảo đảm mọi quy tắc nghiệp vụ.

## 2. Tính bất biến của generic là gì?

Trong Java, `Integer` là kiểu con của `Number`, và `String` là kiểu con của `Object`:

~~~java
Integer count = 10;
Number numericValue = count;  // Hợp lệ: Integer là subtype của Number.

String label = "ready";
Object anyValue = label;      // Hợp lệ: String là subtype của Object.
~~~

Nhưng nếu `S` là kiểu con của `T`, điều đó **không** có nghĩa `List<S>` là kiểu con của `List<T>`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<>();
integers.add(10);

// List<Number> numbers = integers;
// LỖI BIÊN DỊCH: List<Integer> không phải List<Number>.

List<Number> numbers = new ArrayList<>();
numbers.add(10);      // Integer là Number.
numbers.add(2.5);     // Double cũng là Number.
~~~

Quy tắc này gọi là **tính bất biến của kiểu generic (generic invariance)**: khi một kiểu generic `G<T>` được tham số hóa bằng hai kiểu cụ thể khác nhau, quan hệ subtype giữa hai tham số kiểu không tự động kéo theo quan hệ subtype giữa hai kiểu `G<...>`.

Viết bằng ký hiệu:

~~~text
Integer <: Number

NHƯNG:

List<Integer> </: List<Number>
List<Number>  </: List<Integer>
~~~

Ký hiệu `<:` nghĩa là “là kiểu con của”, còn `</:` nghĩa là “không phải kiểu con của”. Quy tắc này cũng áp dụng cho `Set<E>`, `Collection<E>`, `Map<K,V>` và những lớp/giao diện generic do ứng dụng tự viết.

**Ý chính:** Java vẫn cho phép truyền một danh sách số nguyên vào nơi mong đợi **một nguồn chỉ đọc ra `Number`**. Để biểu diễn nhu cầu đó, Java dùng wildcard; không cần xóa bỏ tính bất biến của generic.

## 3. Vì sao Java cần tính bất biến?

Giả sử Java cho phép gán `List<Integer>` cho biến `List<Number>`. Khi đó code dùng biến `List<Number>` sẽ được phép thêm một `Double` vào danh sách gốc:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> integers = new ArrayList<>();
integers.add(1);

// Giả sử phép gán sau được cho phép (thực tế KHÔNG biên dịch):
// List<Number> numbers = integers;
// numbers.add(3.14);          // Hợp lệ với List<Number>, sai với List<Integer>.
// Integer first = integers.get(1); // Hợp đồng kiểu bị phá vỡ.
~~~

Nếu điều đó xảy ra, lời hứa “mọi phần tử của `List<Integer>` có kiểu `Integer`” không còn đúng. Compiler sẽ không thể bảo vệ các phép lấy phần tử theo kiểu đã khai báo.

Tương tự, chiều ngược lại cũng không hợp lệ: `List<Number>` có thể chứa `Integer`, `Double`, `Long`... nên không thể coi nó là `List<Integer>`.

Lập luận này không phụ thuộc vào việc danh sách thực tế *đang* chứa những phần tử nào. **Compiler kiểm tra hợp đồng kiểu**, không chỉ quan sát dữ liệu trong một lần chạy:

~~~java
List<Number> values = new ArrayList<>();
values.add(1);
values.add(2);

// List<Integer> ints = values;
// Vẫn lỗi dù hiện tại values chỉ chứa Integer.
~~~

Nếu thực sự cần một danh sách `Integer` mới, hãy kiểm tra/chuyển đổi từng phần tử rồi tạo danh sách đích có kiểu phù hợp. Không dùng ép kiểu unchecked để đánh lừa trình biên dịch.

## 4. Một sơ đồ quan hệ kiểu cần ghi nhớ

~~~text
                Object
                   ^
                   |
                 Number
                 ^    ^
                 |    |
             Integer Double

      Các kiểu generic KHÔNG đi theo những mũi tên này:

       List<Integer>       List<Number>
             X-------------------X
                 Không gán được

      Nhưng cả hai có thể được nhìn qua:

              List<? extends Number>
                  ^          ^
                  |          |
       List<Integer>      List<Number>
~~~

Cần đọc đúng ý nghĩa của sơ đồ:

- `List<Integer>` và `List<Number>` không phải hai kiểu có quan hệ subtype trực tiếp.
- **Cả hai đều gán được** cho tham chiếu `List<? extends Number>`.
- `List<? extends Number>` là một **kiểu có wildcard**, biểu diễn danh sách có kiểu phần tử cụ thể nào đó là subtype của `Number`. Kiểu phần tử chính xác không được biết tại vị trí sử dụng tham chiếu này.
- Biến tham chiếu wildcard không sao chép danh sách và không sửa đổi kiểu của đối tượng gốc; nó chỉ giới hạn thao tác compiler cho phép thông qua tham chiếu đó.

Đó là nền tảng để hiểu vì sao wildcard cần thiết ngay khi muốn đọc hoặc ghi dữ liệu qua một API tổng quát.

## 5. `? extends T`: mở rộng khả năng **đọc** từ các kiểu con

Xét hàm tính tổng những giá trị số:

~~~java
import java.util.ArrayList;
import java.util.List;

public class NumberReader {
    static double sum(List<? extends Number> source) {
        double total = 0;
        for (Number number : source) {
            total += number.doubleValue();
        }
        return total;
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<>();
        integers.add(1);
        integers.add(2);

        List<Double> decimals = new ArrayList<>();
        decimals.add(1.5);
        decimals.add(2.5);

        List<Number> numbers = new ArrayList<>();
        numbers.add(4);
        numbers.add(0.5);

        System.out.println(sum(integers)); // 3.0
        System.out.println(sum(decimals)); // 4.0
        System.out.println(sum(numbers));  // 4.5
    }
}
~~~

Với tham số `List<? extends Number>`, compiler bảo đảm mỗi phần tử đọc ra đều có thể xem là `Number`. Vì vậy ta gọi được `doubleValue()` mà không ép kiểu.

### 5.1. Tại sao không thể thêm `Number` vào nguồn?

~~~java
static void inspect(List<? extends Number> values) {
    Number first = values.get(0); // Hợp lệ nếu danh sách không rỗng.

    // values.add(10);           // Lỗi biên dịch.
    // values.add(3.14);         // Lỗi biên dịch.
    // values.add((Number) 10);  // Vẫn lỗi biên dịch.

    // values.add(null);         // Hợp lệ về kiểu, nhưng thường không cần.
}
~~~

Vì tham chiếu có thể đang trỏ đến `List<Integer>`, `List<Double>` hoặc một kiểu con `Number` khác, compiler không biết thêm `Integer`/`Double` có phù hợp với kiểu phần tử thực sự hay không.

**Ghi nhớ:** “`extends` chỉ đọc” là cách nhớ nhanh về **khả năng thêm phần tử có kiểu**; không có nghĩa toàn bộ danh sách không thay đổi được. Ta vẫn có thể gọi các thao tác như `clear()` hoặc `remove(...)` nếu implementation cho phép. `List<? extends Number>` **không phải** là “immutable list”.

### 5.2. Kiểu của phần tử đọc ra

~~~java
List<? extends Number> values = new ArrayList<Integer>();

Number value = values.get(0); // Biên dịch được; chạy sẽ lỗi nếu list rỗng.
// Integer exact = values.get(0); // Không biên dịch.
~~~

Ví dụ trên minh họa **kiểu trả về**; do danh sách đang rỗng, không được thực thi `get(0)` nếu không thêm phần tử trước. Có thể viết ví dụ chạy được như sau:

~~~java
List<Integer> source = new ArrayList<>();
source.add(42);

List<? extends Number> values = source;
Number value = values.get(0); // 42
// Integer exact = values.get(0); // Không thể biết đây chắc chắn là Integer.
~~~

Qua tham chiếu wildcard, compiler chỉ biết phần tử là một `Number`. Hãy kiểm tra kiểu runtime nếu thật sự cần xử lý một subtype cụ thể, và chỉ làm vậy khi hợp đồng ứng dụng đòi hỏi.

## 6. `? super T`: mở rộng khả năng **ghi** vào các kiểu cha

Nếu nguồn có thể là một danh sách subtype, thì đích nhận giá trị có thể là một danh sách mang kiểu `T` hoặc **kiểu cha của `T`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class IntegerWriter {
    static void addDefaults(List<? super Integer> destination) {
        destination.add(10);
        destination.add(20);
        destination.add(Integer.valueOf(30));
    }

    public static void main(String[] args) {
        List<Integer> ints = new ArrayList<>();
        List<Number> numbers = new ArrayList<>();
        List<Object> objects = new ArrayList<>();

        addDefaults(ints);
        addDefaults(numbers);
        addDefaults(objects);

        // List<Double> decimals = new ArrayList<>();
        // addDefaults(decimals); // Không hợp lệ.
    }
}
~~~

Tại sao cả `List<Integer>`, `List<Number>` và `List<Object>` đều nhận được `Integer`? Vì mọi kiểu phần tử nói trên đều có thể chứa một đối tượng `Integer`.

### 6.1. Tại sao đọc ra chỉ chắc chắn là `Object`?

~~~java
static void writeAndRead(List<? super Integer> destination) {
    destination.add(7);

    Object value = destination.get(0); // Hợp lệ nếu có ít nhất một phần tử.
    // Integer exact = destination.get(0); // Lỗi biên dịch.
}
~~~

Tham chiếu `List<? super Integer>` có thể là `List<Object>`, vốn có thể chứa `String`, `Integer` và nhiều kiểu khác. Vì vậy **không được giả định mọi phần tử đã nằm trong danh sách đều là `Integer`**.

Một chú ý nữa: `List<? super Integer>` cho phép thêm `Integer`, không cho phép thêm một `Number` bất kỳ:

~~~java
static void insert(List<? super Integer> target) {
    target.add(5);  // Hợp lệ.
    // Number n = 5;
    // target.add(n); // Không biên dịch: n có kiểu Number.
    // target.add(2.5); // Không biên dịch: Double không phải Integer.
}
~~~

Nguyên tắc này bảo vệ cả trường hợp đích thực tế là `List<Integer>`.

## 7. So sánh nhanh bốn dạng chữ ký

| Kiểu tham số | Có thể truyền vào | Đọc phần tử an toàn dưới kiểu | Thêm phần tử an toàn theo kiểu | Khi nào phù hợp |
|---|---|---|---|---|
| `List<Number>` | `List<Number>` | `Number` | `Number` và subtype của nó | Vừa đọc vừa ghi, biết chính xác tham số kiểu |
| `List<? extends Number>` | `List<Integer>`, `List<Double>`, `List<Number>`... | `Number` | Không thêm `Number` bất kỳ | Nguồn cung cấp số |
| `List<? super Integer>` | `List<Integer>`, `List<Number>`, `List<Object>` | `Object` | `Integer` | Đích nhận số nguyên |
| `List<?>` | `List<String>`, `List<Integer>`, v.v. | `Object` | Không thêm phần tử khác `null` | Chỉ cần xử lý cấu trúc, không cần biết kiểu phần tử |

**Lưu ý:** `List<?>` có thể cho phép `add(null)` ở cấp độ compiler, nhưng implementation cụ thể có thể từ chối `null` hoặc không cho phép sửa. Bảng chỉ mô tả **an toàn kiểu**, không khẳng định collection luôn mutable hoặc chứa được `null`.

Phân biệt hai câu hỏi:

1. **Kiểu có cho phép thao tác không?** Do `List<T>` hoặc wildcard quyết định lúc biên dịch.
2. **Đối tượng cụ thể có thực hiện được thao tác không?** Phụ thuộc implementation và dữ liệu, ví dụ `List.of(...)` (Java 9+) không cho sửa và sẽ ném `UnsupportedOperationException` khi gọi phương thức sửa đổi.

## 8. PECS: Producer Extends, Consumer Super

PECS là quy tắc chọn wildcard dựa trên vai trò của một tham số trong **phương thức**:

- **Producer Extends:** nếu tham số chủ yếu cung cấp dữ liệu cho phương thức, dùng `? extends T`.
- **Consumer Super:** nếu tham số chủ yếu nhận dữ liệu kiểu `T` từ phương thức, dùng `? super T`.

Ví dụ chuyển phần tử từ nguồn sang đích:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

public class TransferExample {
    static <T> void appendAll(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }

    public static void main(String[] args) {
        List<Integer> ids = new ArrayList<>();
        ids.add(11);
        ids.add(12);

        List<Number> numbers = new ArrayList<>();
        appendAll(numbers, ids);

        List<Object> objects = new ArrayList<>();
        appendAll(objects, ids);

        System.out.println(numbers); // [11, 12]
        System.out.println(objects); // [11, 12]
    }
}
~~~

Ở đây, một tham số kiểu `T` liên kết **dữ liệu từ nguồn** với **dữ liệu mà đích có thể nhận**. Khi gọi với `List<Integer>` và `List<Number>`, compiler tìm được quan hệ tương thích, ví dụ chọn `T = Integer`.

Dùng đúng cơ chế có sẵn của Java còn đơn giản hơn nếu việc cần làm đã có API chuẩn:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> source = Arrays.asList(1, 2, 3);
List<Number> destination = new java.util.ArrayList<>(
        Arrays.asList(0, 0, 0)
);

Collections.copy(destination, source);
System.out.println(destination); // [1, 2, 3]
~~~

Chữ ký cốt lõi của `Collections.copy` là:

~~~java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
~~~

Phương thức này yêu cầu **danh sách đích có sẵn ít nhất số vị trí bằng danh sách nguồn**; nó thay thế phần tử tại các vị trí tương ứng chứ không làm danh sách đích tự động lớn lên. Nếu đích quá ngắn, phương thức ném `IndexOutOfBoundsException`. Đây là lý do ví dụ đã tạo sẵn ba phần tử ở đích.

`Collections.copy`, generics và wildcard đã có trong Java 5; toán tử diamond `<>` trong ví dụ xuất hiện ở Java 7.

## 9. `List<T>` vẫn có chỗ đứng: khi cần vừa đọc vừa ghi cùng một kiểu

PECS không yêu cầu mọi tham số đều phải có wildcard. Nếu thuật toán cần **đọc và ghi các giá trị của cùng một kiểu đã biết**, `List<T>` thường rõ ràng hơn:

~~~java
import java.util.List;

class Replacements {
    static <T> void replaceFirst(List<T> values, T replacement) {
        if (!values.isEmpty()) {
            values.set(0, replacement);
        }
    }
}
~~~

Ở đây `T` giữ cùng một quan hệ giữa loại phần tử của danh sách và giá trị thay thế. Dùng `List<? extends T>` cho tham số `values` sẽ làm mất khả năng thay thế tùy ý bằng một `T`, vì kiểu phần tử thực sự của danh sách có thể hẹp hơn `T`.

Cần hiểu chính xác: `<T>` ràng buộc **tính tương thích kiểu**; nó không đảm bảo hai giá trị luôn thuộc đúng cùng một lớp runtime. Compiler có thể suy luận một kiểu cha chung khi điều đó thỏa hợp đồng.

Đôi khi một API đòi hỏi **cùng kiểu phần tử ở nhiều tham số**:

~~~java
static <T> void replaceAllWith(List<T> destination, T value) {
    for (int i = 0; i < destination.size(); i++) {
        destination.set(i, value);
    }
}
~~~

Khi muốn chia sẻ một kiểu cụ thể xuyên suốt thao tác, hãy giữ tên `T` ở những vị trí liên quan. Khi chỉ quan tâm nguồn/đích với quan hệ subtype, dùng wildcard để tránh hạn chế không cần thiết.

## 10. Tính bất biến không đồng nghĩa “mọi generic API chỉ nhận đúng một kiểu”

Xét ba ví dụ:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();

// 1. Không hợp lệ — bất biến:
 // List<Number> a = ints;

// 2. Hợp lệ — tham chiếu wildcard đọc Number:
List<? extends Number> b = ints;

// 3. Hợp lệ — tham chiếu không cần biết phần tử:
List<?> c = ints;

// 4. Hợp lệ — mọi danh sách cũng là Object:
Object d = ints;
~~~

Mặc dù dòng 1 không hợp lệ, compiler vẫn cho phép những đường gán **an toàn** ở các dòng sau. Tên “bất biến” mô tả **quan hệ subtype giữa các instantiation cụ thể của generic**, không khẳng định các kiểu generic không thể được dùng đa hình.

### 10.1. Kế thừa lớp và interface vẫn hoạt động

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

ArrayList<Integer> arrayList = new ArrayList<>();
List<Integer> list = arrayList;                // Hợp lệ.
Collection<Integer> collection = arrayList;    // Hợp lệ.
Iterable<Integer> iterable = arrayList;        // Hợp lệ.
~~~

`ArrayList<E>` triển khai `List<E>`; `List<E>` mở rộng `Collection<E>`; `Collection<E>` mở rộng `Iterable<E>`. Các phép gán trên giữ **cùng đối số kiểu `Integer`** và đi theo quan hệ kế thừa của chính các lớp/giao diện.

Đừng nhầm quy tắc này với mong muốn biến `List<Integer>` thành `List<Number>`. Đó là **hai loại quan hệ** khác nhau.

### 10.2. Kiểu generic được thiết kế chỉ đọc vẫn có tính bất biến theo mặc định

~~~java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<Integer> integerBox = new Box<>(42);
// Box<Number> numberBox = integerBox; // Lỗi biên dịch.
Box<? extends Number> readableBox = integerBox;
Number value = readableBox.get();
~~~

Dù `Box<T>` chỉ có getter, Java không tự đánh dấu lớp generic này “covariant” dựa trên các phương thức hiện có. Wildcard nằm ở **vị trí dùng kiểu** mới cung cấp được góc nhìn covariance an toàn.

## 11. Đối chiếu với mảng: Java array có covariance và kiểm tra runtime

Mảng Java có quy tắc khác: nếu `Integer` là kiểu con của `Number`, thì `Integer[]` cũng là kiểu con của `Number[]`. Phép gán hợp lệ, nhưng JVM phải kiểm tra kiểu phần tử khi ghi:

~~~java
public class ArrayCovarianceExample {
    public static void main(String[] args) {
        Integer[] integers = {1, 2};
        Number[] numbers = integers; // Hợp lệ: array covariance.

        numbers[0] = 3;   // Hợp lệ: 3 được boxing thành Integer.

        try {
            numbers[1] = 2.5; // Biên dịch được, ném ArrayStoreException.
        } catch (ArrayStoreException ex) {
            System.out.println("Không thể thêm Double vào Integer[]");
        }
    }
}
~~~

Bảng đối chiếu:

| Đặc điểm | Mảng `Integer[]` | Generic `List<Integer>` |
|---|---|---|
| Quan hệ với `Number[]` / `List<Number>` | `Integer[]` gán được cho `Number[]` | `List<Integer>` không gán được cho `List<Number>` |
| Kiểm tra phần tử | Mảng biết kiểu thành phần ở runtime; ghi sai gây `ArrayStoreException` | Compiler kiểm tra generic type; thường gặp lỗi trước khi chạy |
| Cơ chế runtime | Mảng giữ kiểu thành phần (*reified*) | Generics chủ yếu dùng *type erasure* |
| Cách mở rộng đầu vào để đọc | `Number[]` có thể chứa tham chiếu mảng `Integer[]` | Dùng `List<? extends Number>` |
| Sai lầm cần tránh | Tưởng phép gán array covariant có nghĩa ghi gì cũng được | Cố ép `List<Integer>` thành `List<Number>` |

Tính bất biến của generics giúp tránh nhiều lỗi mà mảng chỉ phát hiện khi chương trình đã chạy. Tuy vậy, kiểu generic không loại bỏ mọi lỗi runtime: ép kiểu không kiểm tra, raw types, null và các thao tác thư viện vẫn có thể gây ngoại lệ.

**Không nên suy ra rằng mảng nói chung đã lỗi thời.** Mảng vẫn thiết thực khi cần cấu trúc có kích thước cố định, API mảng, dữ liệu primitive hoặc khi cần kiểm soát hiệu năng. Bài này so sánh **quy tắc kiểu**, không đưa ra kết luận phải bỏ mảng.

## 12. `Map<K, V>`: tính bất biến ở cả khóa và giá trị

`Map` có hai tham số kiểu. Dù `String <: Object` và `Integer <: Number`, phép gán sau vẫn không hợp lệ:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
counts.put("ok", 3);

// Map<Object, Number> wider = counts; // Lỗi biên dịch.
~~~

Nếu phép gán được cho phép, người dùng của `wider` có thể chèn một khóa `Long` hoặc giá trị `Double`, phá vỡ hợp đồng `Map<String, Integer>` ban đầu.

Khi API chỉ cần **đọc** khóa/giá trị, có thể dùng wildcard ở cả hai vị trí:

~~~java
Map<String, Integer> counts = new HashMap<>();
counts.put("ok", 3);

Map<? extends CharSequence, ? extends Number> source = counts;

for (Map.Entry<? extends CharSequence, ? extends Number> entry
        : source.entrySet()) {
    CharSequence key = entry.getKey();
    Number value = entry.getValue();
    System.out.println(key + ": " + value);
}

// source.put("new", 5); // Không biên dịch qua wildcard extends.
~~~

Nếu API chỉ cần **ghi** cặp `String`/`Integer` vào map có thể dùng kiểu cha:

~~~java
static void record(
        Map<? super String, ? super Integer> destination) {
    destination.put("created", 1);
    destination.put("updated", 2);

    Object result = destination.get("created");
    // Integer exact = destination.get("created"); // Không bảo đảm.
}
~~~

Ví dụ có thể gọi với `Map<String, Integer>`, `Map<Object, Number>`, v.v. Lưu ý `get(Object)` của `Map` vốn nhận `Object`; đó là lựa chọn chữ ký API chuẩn, không làm mất quy tắc bất biến của `Map<K, V>`.

### 12.1. Khi cần sao chép entry giữa hai kiểu map

~~~java
import java.util.HashMap;
import java.util.Map;

public class MapTransfer {
    static <K, V> void copyInto(
            Map<? extends K, ? extends V> from,
            Map<? super K, ? super V> to) {
        for (Map.Entry<? extends K, ? extends V> entry
                : from.entrySet()) {
            to.put(entry.getKey(), entry.getValue());
        }
    }

    public static void main(String[] args) {
        Map<String, Integer> counters = new HashMap<>();
        counters.put("A", 1);
        counters.put("B", 2);

        Map<Object, Number> storage = new HashMap<>();
        copyInto(counters, storage);
        System.out.println(storage);
    }
}
~~~

Ở đây `K` và `V` liên kết hai phía của phép sao chép. Trong trường hợp chỉ cần chức năng sẵn có, hãy ưu tiên `Map.putAll`: chữ ký của nó cũng hỗ trợ sao chép từ map có khóa và giá trị phù hợp bằng wildcard.

## 13. `Comparator<? super T>`: consumer không nhất thiết là collection

Quy tắc `? super T` không chỉ dùng cho danh sách nhận phần tử. Nó còn phù hợp với **đối tượng xử lý giá trị kiểu `T`**.

`Comparator<T>` nhận hai giá trị kiểu `T` để so sánh. Một comparator có thể so sánh mọi `Number` cũng có thể so sánh riêng một danh sách `Integer`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public class ComparatorExample {
    public static void main(String[] args) {
        Comparator<Number> byNumericValue = (a, b) ->
                Double.compare(a.doubleValue(), b.doubleValue());

        List<Integer> values = new ArrayList<>(Arrays.asList(12, 3, 8));
        Collections.sort(values, byNumericValue);

        System.out.println(values); // [3, 8, 12]
    }
}
~~~

`Collections.sort(List<T>, Comparator<? super T>)` có hợp đồng đủ rộng để nhận `Comparator<Number>` cho `List<Integer>`. Không có nghĩa `Comparator<Number>` là `Comparator<Integer>`; wildcard chỉ nói thuật toán cần một đối tượng **nhận được** `Integer` để so sánh.

Lambda trong ví dụ xuất hiện ở Java 8. Generic `Comparator<T>` và phương thức `Collections.sort` với tham số comparator là những API chuẩn vẫn được sử dụng.

**Điểm thiết kế:** chọn hướng `? super T` theo **vai trò tiêu thụ giá trị**, không theo việc đối tượng đó có phương thức `add` hay không.

## 14. Bất biến generic trong API đồng thời hiện đại

Nền tảng `java.util.concurrent` được đưa vào từ Java 5 cũng sử dụng generics. Quy tắc bất biến áp dụng như với collections.

### 14.1. `Future<V>` biểu diễn kiểu kết quả

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

class FutureReader {
    static Number readNumber(Future<? extends Number> future)
            throws InterruptedException, ExecutionException {
        return future.get();
    }
}
~~~

Phương thức có thể nhận `Future<Integer>` hoặc `Future<Double>`, vì chúng là những **nguồn cung cấp kết quả đọc được như `Number`**:

~~~java
// Future<Integer> countFuture = executor.submit(() -> 42);
// Number value = FutureReader.readNumber(countFuture);
~~~

Lambda trong ví dụ gọi `submit` là cú pháp Java 8; `ExecutorService`, `Future` và `Callable<V>` có từ Java 5. `Future.get()` có thể chặn luồng, ném `InterruptedException` hoặc `ExecutionException`; wildcard chỉ giúp xử lý **kiểu kết quả**, không xử lý lỗi thực thi hay việc ngắt/hủy tác vụ.

### 14.2. `AtomicReference<T>` có thể đọc và ghi nên bất biến

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> counter = new AtomicReference<>(1);

// AtomicReference<Number> wrong = counter; // Lỗi biên dịch.

AtomicReference<? extends Number> readable = counter;
Number current = readable.get();

// readable.set(3.5); // Không biên dịch.

AtomicReference<? super Integer> writable = counter;
writable.set(2);      // Hợp lệ.
Object updated = writable.get();
~~~

`AtomicReference<T>` cho phép `set(T)`, vì vậy việc coi `AtomicReference<Integer>` như `AtomicReference<Number>` sẽ phá vỡ hợp đồng kiểu tương tự `List<Integer>`. Bản thân các thao tác atomic có quy tắc đồng thời riêng; kiểu wildcard không tạo nên tính thread-safe cho những đối tượng mutable nằm bên trong tham chiếu.

Tương tự, `BlockingQueue<Integer>` không phải `BlockingQueue<Number>`, ngay cả khi cả hai đều dùng trong mô hình producer–consumer. Nếu muốn API nhận mọi queue có thể cung cấp `Number`, có thể xem xét `BlockingQueue<? extends Number>` và các giới hạn thao tác tương ứng.

## 15. Wildcard capture: compiler vẫn có thể “biết” kiểu chưa đặt tên

Một wildcard như `?` biểu diễn một **kiểu cụ thể nhưng chưa biết** trong ngữ cảnh sử dụng, không phải một kiểu mà lúc thì `Integer`, lúc thì `String` trong cùng một danh sách.

Ví dụ sau muốn lấy phần tử đầu tiên rồi chèn bản sao của nó vào cuối danh sách:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class CaptureExample {
    static void duplicateFirst(List<?> values) {
        duplicateFirstTyped(values);
    }

    private static <T> void duplicateFirstTyped(List<T> values) {
        if (!values.isEmpty()) {
            values.add(values.get(0));
        }
    }

    public static void main(String[] args) {
        List<String> names =
                new ArrayList<>(Arrays.asList("Lan", "Minh"));
        duplicateFirst(names);
        System.out.println(names); // [Lan, Minh, Lan]
    }
}
~~~

Phương thức trợ giúp `<T>` cho compiler đặt một tên kiểu tạm cho wildcard đã được **capture**, nhờ đó giá trị đọc từ `List<T>` có thể ghi lại vào **chính danh sách ấy** một cách an toàn.

Điều này **không** cho phép ghi một giá trị `Object` tùy ý vào `List<?>` hoặc sao chép không kiểm soát giữa hai `List<?>` độc lập. Mỗi wildcard có thể đại diện cho một kiểu phần tử khác nhau.

Cũng cần chọn collection mutable khi thao tác cần thay đổi kích thước. Nếu truyền `List.of(...)` (Java 9+) hoặc danh sách có kích thước cố định từ `Arrays.asList(...)`, `add` có thể ném `UnsupportedOperationException`. Wildcard capture giải quyết vấn đề **kiểu**, không thay đổi khả năng chỉnh sửa của implementation.

## 16. Type erasure và những cách “vượt rào” nguy hiểm

Generics Java chủ yếu triển khai bằng *type erasure*: compiler kiểm tra kiểu tham số hóa, nhưng Java thường không tạo class runtime riêng cho mỗi tổ hợp `List<Integer>`, `List<Number>` hay `List<String>`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();
List<Number> numbers = new ArrayList<>();

System.out.println(ints.getClass() == numbers.getClass()); // true
~~~

**Erasure không phải lý do để bỏ qua invariance.** Tính bất biến là quy tắc compile-time nhằm giữ an toàn kiểu; erasure là cơ chế triển khai. Một số thông tin chữ ký generic vẫn có thể được lưu trong metadata và đọc qua reflection, nhưng `getClass()` không phân biệt hai đối số kiểu của `ArrayList`.

### 16.1. Đừng dùng raw type để ép gán

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> ints = new ArrayList<>();
ints.add(1);

// Ví dụ cố tình nguy hiểm — KHÔNG dùng trong mã ứng dụng:
// List raw = ints;
// List<Number> forged = raw; // Cảnh báo unchecked.
// forged.add(2.5);
// Integer x = ints.get(1); // Có thể ném ClassCastException.
~~~

Raw type làm mất các kiểm tra generic ở compiler, khiến giá trị sai kiểu lọt vào cấu trúc dữ liệu. Nếu compiler báo không tương thích giữa `List<Integer>` và `List<Number>`, hãy xem lại **ý nghĩa API** và dùng wildcard/phương thức generic phù hợp. Không giải quyết bằng ép kiểu qua `List` thô.

### 16.2. Không dùng phép kiểm tra runtime với kiểu generic cụ thể

~~~java
Object value = new ArrayList<String>();

if (value instanceof List<?>) {
    System.out.println("Đây là một List");
}

// if (value instanceof List<String>) { } // Không hợp lệ.
~~~

`List<String>` không phải kiểu có thể xác định đầy đủ bằng `instanceof` ở runtime. Nếu cần bảo đảm phần tử đều là chuỗi khi đọc dữ liệu không đáng tin cậy, hãy kiểm tra từng phần tử trước khi chuyển sang danh sách có kiểu `String`.

## 17. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Hướng sửa |
|---|---|---|
| `List<Number> n = integers;` không biên dịch | `List` là invariant | Nếu chỉ đọc: `List<? extends Number>`; nếu muốn ghi số bất kỳ: tạo `List<Number>` riêng |
| Phương thức `sum(List<Number>)` không nhận `List<Integer>` | Chữ ký đòi hỏi đúng `List<Number>` | Dùng `List<? extends Number>` hoặc `Iterable<? extends Number>` |
| Không thể `add(10)` vào `List<? extends Number>` | Kiểu con thực sự chưa biết | Ghi vào tham chiếu kiểu chính xác, hoặc thiết kế đích `? super Integer` |
| Đọc `Integer` từ `List<? super Integer>` báo lỗi | Phần tử có thể thuộc một kiểu cha rộng hơn | Đọc thành `Object`; dùng `List<Integer>` nếu cần kiểu chính xác |
| `Map<String,Integer>` không gán cho `Map<Object,Number>` | Hai tham số `K` và `V` đều bất biến | Dùng chữ ký đọc `? extends` hoặc ghi `? super` cho từng vai trò |
| `List<?>` không cho chèn phần tử cụ thể | Chưa biết kiểu phần tử | Dùng phương thức generic `<T>` để capture nếu giá trị ghi đến từ chính danh sách |
| Ép kiểu qua raw type chạy rồi lỗi `ClassCastException` | Mất kiểm tra generic lúc biên dịch | Không dùng raw type trong mã mới; biến đổi dữ liệu có kiểm tra |
| Tưởng `List<? extends T>` là immutable | Wildcard chỉ giới hạn an toàn kiểu | Chọn API immutable rõ ràng nếu cần bất biến dữ liệu |
| Tưởng `Collection<T>` luôn thread-safe | An toàn kiểu và an toàn luồng là hai vấn đề | Dùng API concurrent, khóa hoặc mô hình chia sẻ dữ liệu phù hợp |

Một quy trình sửa lỗi phù hợp:

1. **Xác định vai trò:** tham số đang cung cấp dữ liệu, nhận dữ liệu, hay làm cả hai?
2. **Đọc chữ ký:** danh sách đang dùng `List<T>`, `List<? extends T>`, `List<? super T>` hay `List<?>`?
3. **Kiểm tra quan hệ subtype:** kiểu phần tử thực tế có phải subtype/supertype theo ràng buộc không?
4. **Chọn chữ ký:** dùng `extends` cho producer, `super` cho consumer, `T` khi cần đọc và ghi cùng kiểu.
5. **Kiểm tra điều kiện runtime:** danh sách có phần tử không, có mutable không, có chứa `null` không, có truy cập đồng thời không?

## 18. Tình huống thực tế: API tính tổng, bổ sung dữ liệu và sắp xếp

Giả sử ứng dụng xử lý các nhóm số từ nhiều nguồn:

- Dữ liệu đo có thể là `List<Integer>` hoặc `List<Double>`.
- Kho tổng hợp lưu số dưới dạng `List<Number>`.
- Một comparator được định nghĩa ở mức `Number` nhưng cần dùng cho danh sách `Integer`.

Ta có thể thiết kế ba phương thức nhỏ, mỗi phương thức dùng một quan hệ kiểu phù hợp:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public class VarianceCaseStudy {
    // Producer: chấp nhận mọi nguồn cung cấp Number.
    static double total(Iterable<? extends Number> source) {
        double result = 0;
        for (Number value : source) {
            result += value.doubleValue();
        }
        return result;
    }

    // Producer + Consumer: chuyển các phần tử với kiểu tương thích.
    static <T> void append(
            Collection<? super T> destination,
            Iterable<? extends T> source) {
        for (T value : source) {
            destination.add(value);
        }
    }

    // Consumer: comparator có thể xử lý Integer qua Number.
    static void sortIntegers(
            List<Integer> source,
            Comparator<? super Integer> comparator) {
        Collections.sort(source, comparator);
    }

    public static void main(String[] args) {
        List<Integer> counts =
                new ArrayList<>(Arrays.asList(4, 1, 3));
        List<Double> weights =
                new ArrayList<>(Arrays.asList(1.5, 2.5));

        System.out.println(total(counts));  // 8.0
        System.out.println(total(weights)); // 4.0

        List<Number> archive = new ArrayList<>();
        append(archive, counts);
        append(archive, weights);
        System.out.println(archive); // [4, 1, 3, 1.5, 2.5]

        Comparator<Number> numericOrder =
                (a, b) -> Double.compare(a.doubleValue(), b.doubleValue());
        sortIntegers(counts, numericOrder);
        System.out.println(counts); // [1, 3, 4]
    }
}
~~~

Cả ba ý tưởng nằm trên nền generics/wildcard của Java 5. Lambda ở `numericOrder` là tính năng Java 8; nếu dùng Java 5, có thể tạo một lớp `Comparator<Number>` bằng anonymous class. Bài này ưu tiên cú pháp đang dùng trong Java hiện đại.

**Giới hạn thiết kế:** `total` giả định phần tử không phải `null`; thuật toán sẽ ném `NullPointerException` nếu nhận `null`. Để xử lý dữ liệu từ bên ngoài, hãy quyết định chính sách rõ ràng: từ chối, bỏ qua hay thay thế giá trị vắng mặt. Ngoài ra, `doubleValue()` có thể mất độ chính xác cho số nguyên rất lớn hoặc dữ liệu thập phân cần độ chính xác tuyệt đối; với nghiệp vụ tiền tệ cần mô hình số phù hợp như `BigDecimal`, không áp dụng máy móc phép tổng `double`.

## 19. Bài tập thực hành

### Bài tập 1 — Đọc lỗi biên dịch

Cho đoạn sau:

~~~java
List<Integer> ids = new java.util.ArrayList<>();
List<Number> values = ids;
values.add(3.5);
~~~

Hãy trả lời:

1. Dòng nào gây lỗi biên dịch, và vì sao?
2. Nếu compiler cho phép dòng đó, kiểu dữ liệu của `ids` có thể bị phá vỡ như thế nào?
3. Sửa chữ ký nếu nhu cầu chỉ là **đọc** các giá trị dưới dạng `Number`.

**Gợi ý:** tham chiếu `List<? extends Number>` giúp đọc; nó không cho phép thêm `Double`.

### Bài tập 2 — Producer và consumer

Viết phương thức `copyFirst` nhận một `List<? extends T>` và một `List<? super T>`; nếu nguồn không rỗng thì thêm phần tử đầu tiên vào đích. Thử với nguồn `List<Integer>` và đích `List<Number>`, rồi với `List<String>` và đích `List<Object>`.

### Bài tập 3 — Map với hai tham số kiểu

Cho `Map<String, Integer>`. Viết một phương thức chỉ đọc và in từng khóa như `CharSequence`, từng giá trị như `Number`. Thiết kế chữ ký sao cho chấp nhận được cả `Map<String, Integer>` và `Map<String, Double>`.

### Bài tập 4 — Array và generic

Giải thích tại sao Java chấp nhận:

~~~java
Number[] a = new Integer[2];
~~~

nhưng không chấp nhận:

~~~java
// List<Number> b = new ArrayList<Integer>();
~~~

Nếu gán `a[0] = 2.5` thì điều gì xảy ra? Vì sao compiler chặn cách làm tương tự với `List<Integer>`?

### Bài tập 5 — Wildcard capture

Viết `duplicateFirst(List<?> values)` bằng một helper generic `<T>`. Đảm bảo lời gọi với `ArrayList<String>` và `ArrayList<Integer>` đều biên dịch; giải thích vì sao helper chỉ thêm lại một phần tử đã có trong **cùng** danh sách.

### Bài tập 6 — Generic trong đồng thời

Viết hàm nhận `Future<? extends Number>` và trả `double` sau khi gọi `get()`. Xử lý ngoại lệ đúng theo hợp đồng `Future.get()`. Thử với `Future<Integer>` và `Future<Double>`; xác định phần nào liên quan đến tính bất biến, phần nào liên quan đến việc đợi tác vụ.

## 20. Tự kiểm tra kiến thức

1. Vì sao `Integer <: Number` không kéo theo `List<Integer> <: List<Number>`?
2. Giữa `List<Number>` và `List<? extends Number>`, kiểu nào nhận được `List<Integer>`? Kiểu nào cho thêm `Double`?
3. Khi nhận `List<? super Integer>`, tại sao chỉ đọc ra `Object` một cách chắc chắn?
4. `List<?>` khác gì `List<Object>` về khả năng nhận đối số và thêm phần tử?
5. Vì sao `Collections.copy` cần `<? super T>` ở đích và `<? extends T>` ở nguồn?
6. Việc dùng `List<? extends Number>` có làm danh sách trở thành immutable hoặc thread-safe không?
7. Tại sao `Number[] numbers = new Integer[2]` hợp lệ nhưng có thể gây `ArrayStoreException`?
8. Vì sao `Future<Integer>` không thể gán cho `Future<Number>` nhưng có thể dùng tại nơi nhận `Future<? extends Number>`?
9. Nếu cần vừa thay thế vừa đọc phần tử của cùng một danh sách dưới kiểu `T`, bạn sẽ chọn `List<T>` hay `List<? extends T>`?
10. Tại sao raw type và ép kiểu unchecked không phải cách sửa đúng khi gặp lỗi bất biến generic?

## 21. Tổng kết

**Tính bất biến của generic là một quy tắc an toàn kiểu quan trọng xuất hiện cùng generics trong Java 5 và vẫn giữ nguyên giá trị trong Java hiện đại.** Nếu `Integer` là subtype của `Number` thì `List<Integer>` vẫn không phải subtype của `List<Number>`, bởi một danh sách ghi được qua `List<Number>` có thể chứa những giá trị không phù hợp với `List<Integer>`.

Khi cần cho phép các quan hệ kiểu linh hoạt nhưng vẫn đúng, hãy diễn đạt **vai trò sử dụng** của tham số:

- `List<T>`: cần giữ quan hệ kiểu `T` rõ ràng, đặc biệt khi vừa đọc vừa ghi phần tử cùng kiểu.
- `List<? extends T>`: đọc dữ liệu từ một nguồn có kiểu phần tử là `T` hoặc subtype của `T`.
- `List<? super T>`: ghi giá trị `T` vào một đích có kiểu phần tử là `T` hoặc supertype của `T`.
- `List<?>`: chỉ cần xem hoặc thao tác cấu trúc mà không cần biết kiểu phần tử cụ thể.

Những quy tắc này lặp lại trong `Collection`, `Map`, `Comparator`, `Future` và các lớp atomic. Hiểu **invariance + wildcard + PECS** giúp giải thích được lỗi compile-time, thiết kế API tổng quát hơn và giữ vững kiểm tra kiểu mà không cần raw type hoặc ép kiểu không an toàn.
