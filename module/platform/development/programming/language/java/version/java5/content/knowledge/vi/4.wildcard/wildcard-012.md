# Lựa chọn wildcard hay tham số kiểu có tên trong chữ ký API

## 1. Vấn đề thiết kế: cùng là generics, vì sao có hai cách viết?

Trong Java, **wildcard** (`?`) và **tham số kiểu có tên** (`T`, `E`, `R`...) đều giúp API generic làm việc với nhiều kiểu dữ liệu. Chúng đã có từ Java 5 và vẫn được sử dụng rộng rãi trong Collections Framework, `Optional`, `Comparator`, `Function`, `Future` và các thư viện Java hiện đại.

Xét hai khai báo:

```java
static void printAll(List<?> items) { /* ... */ }

static <T> T first(List<T> items) { /* ... */ }
```

Trong `printAll`, phương thức chỉ cần biết rằng đầu vào là một danh sách; kiểu phần tử cụ thể không ảnh hưởng đến kết quả. Wildcard `?` diễn tả chính xác điều đó. Trong `first`, kiểu phần tử phải được liên kết với **kiểu trả về**, vì vậy `T` cần có tên để thể hiện quan hệ `List<T> -> T`.

**Nguyên tắc chính:** dùng wildcard khi một kiểu chỉ cần được chấp nhận theo giới hạn nhất định và không phải liên hệ với vị trí kiểu khác; dùng tham số kiểu có tên khi API cần **đặt tên và bảo đảm một mối quan hệ kiểu** giữa đối số, kết quả hoặc ràng buộc.

Hai cách thường **kết hợp trong cùng chữ ký**, ví dụ:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) { /* ... */ }
```

Ở đây `T` liên kết kiểu phần tử giữa nguồn và đích; hai wildcard giúp chấp nhận các danh sách có kiểu phần tử phù hợp theo từng chiều đọc/ghi.

### Mục tiêu bài học

- Phân biệt `?`, `? extends T`, `? super T` và `<T>` tại chữ ký phương thức.
- Chọn wildcard khi kiểu phần tử không cần được gọi tên.
- Đặt tên tham số kiểu khi cần liên hệ kiểu đầu vào, kiểu đầu ra hoặc ràng buộc kiểu.
- Áp dụng quy tắc **PECS** để làm API linh hoạt mà vẫn an toàn kiểu.
- Hiểu cách dùng đồng thời wildcard và tham số có tên, cũng như trường hợp cần *wildcard capture*.
- Tránh các chữ ký khó sử dụng, nhất là kiểu trả về chứa wildcard không cần thiết.

## 2. Nhận diện loại quan hệ kiểu cần diễn đạt

Trước khi chọn cú pháp, hãy hỏi API có thực sự cần biết **một kiểu cụ thể được dùng lại ở đâu** hay không.

| Nhu cầu của API | Dạng chữ ký gợi ý | Lý do |
| --- | --- | --- |
| Duyệt collection và chỉ xem các phần tử như `Object` | `void show(Iterable<?> items)` | Không cần gọi tên kiểu phần tử. |
| Đọc các phần tử như `Number` | `void sum(List<? extends Number> items)` | Chấp nhận `List<Integer>`, `List<Double>`... |
| Ghi `Integer` vào một collection | `void fill(Collection<? super Integer> target)` | Chấp nhận collection của `Integer` hoặc kiểu cha. |
| Trả về phần tử đúng kiểu của danh sách | `<T> T first(List<T> items)` | `T` nối kiểu phần tử với kiểu trả về. |
| Sao chép phần tử giữa hai collection tương thích | `<T> void copy(Collection<? extends T> a, Collection<? super T> b)` | `T` nối nguồn và đích; wildcard mở rộng kiểu nhận được. |
| Ánh xạ từ kiểu đầu vào sang kiểu kết quả | `<T, R> List<R> map(...)` | Phải giữ hai quan hệ kiểu riêng biệt. |
| Yêu cầu phần tử có thứ tự tự nhiên | `<T extends Comparable<? super T>>` | `T` có ràng buộc để gọi `compareTo`. |

Đây là **hướng dẫn thiết kế**, không phải thuật toán chọn chữ ký áp dụng máy móc cho mọi bài toán. Đặc biệt, tham số kiểu được khai báo ở mức **lớp hoặc giao diện** vẫn có ý nghĩa ngay cả khi nó chỉ xuất hiện một lần trong một phương thức.

## 3. Wildcard không giới hạn: khi không cần tên của kiểu phần tử

Giả sử phương thức chỉ in từng phần tử:

```java
import java.util.List;

public static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

Người gọi có thể truyền vào những kiểu danh sách khác nhau:

```java
printAll(List.of("An", "Bình")); // List<String>
printAll(List.of(10, 20));      // List<Integer>
```

Trong phương thức, kiểu phần tử chưa biết nhưng mọi phần tử kiểu tham chiếu đều có thể đọc dưới dạng `Object`. Vì `printAll` không thêm giá trị mới và không trả về một `T`, tên kiểu cụ thể không mang thêm thông tin hữu ích.

Có thể viết phiên bản generic có tên:

```java
public static <T> void printAllNamed(List<T> items) {
    for (T item : items) {
        System.out.println(item);
    }
}
```

Phiên bản này vẫn hợp lệ. Tuy nhiên, `T` chỉ xuất hiện ở một vị trí trong chữ ký và không diễn tả quan hệ kiểu cần thiết; `List<?>` thường ngắn gọn, dễ đọc và nêu rõ ý định hơn.

### Vì sao không dùng `List<Object>`?

```java
List<String> names = List.of("An", "Bình");

List<?> anyItems = names;         // Hợp lệ
// List<Object> objects = names;  // Lỗi biên dịch
```

Generics của Java có tính **bất biến** (*invariance*): `List<String>` không phải kiểu con của `List<Object>`, dù `String` là kiểu con của `Object`. `List<?>` mang ý nghĩa “danh sách với một kiểu phần tử chưa biết” và chấp nhận mọi đối số kiểu tham chiếu.

Với `List<?>`, không thể thêm một `String` hay `Object` tùy ý bởi kiểu phần tử thật có thể khác:

```java
static void inspect(List<?> items) {
    Object first = items.isEmpty() ? null : items.get(0);
    // items.add("mới"); // Lỗi biên dịch
}
```

Có thể thêm `null` trong phạm vi kiểm tra kiểu, nhưng collection cụ thể có thể không chấp nhận `null` hoặc không hỗ trợ sửa đổi. Các thao tác không đòi hỏi biết kiểu phần tử (như `clear`, `remove(int)` với `List` sửa đổi được) vẫn có thể dùng. Vì vậy, wildcard không phải cơ chế tạo collection *read-only* hoàn toàn.

## 4. Wildcard có giới hạn: chọn theo chiều sử dụng dữ liệu

Hai dạng wildcard quan trọng là:

- `? extends T`: một kiểu chưa biết là `T` hoặc kiểu con của `T`.
- `? super T`: một kiểu chưa biết là `T` hoặc kiểu cha của `T`.

Quy tắc thường dùng là **PECS — Producer Extends, Consumer Super**. “Producer” là đối tượng cung cấp phần tử cho phương thức; “consumer” là đối tượng nhận phần tử từ phương thức.

### 4.1. Chỉ cần đọc: `? extends T`

```java
import java.util.Collection;

static double total(Collection<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}
```

```java
double a = total(List.of(1, 2, 3));     // List<Integer>
double b = total(List.of(1.5, 2.5));   // List<Double>
```

Phương thức chỉ đọc các phần tử qua giao diện `Number`, không cần đặt tên kiểu chính xác của collection. `Collection<? extends Number>` linh hoạt hơn `Collection<Number>`, vì nhận được các collection của kiểu con.

```java
static void cannotAppend(List<? extends Number> values) {
    // values.add(1);   // Lỗi biên dịch
    // values.add(1.5); // Lỗi biên dịch
}
```

Giới hạn `extends` không bảo đảm danh sách thật có thể nhận một giá trị `Number` bất kỳ: ví dụ nó có thể là `List<Double>` hoặc `List<Integer>`. Do đó, ta được **đọc phần tử như `Number`** nhưng không thêm một phần tử `Number` tùy ý.

### 4.2. Chủ yếu ghi: `? super T`

```java
static void addDefaults(Collection<? super Integer> target) {
    target.add(0);
    target.add(10);
}
```

```java
List<Integer> integers = new java.util.ArrayList<>();
List<Number> numbers = new java.util.ArrayList<>();
List<Object> objects = new java.util.ArrayList<>();

addDefaults(integers);
addDefaults(numbers);
addDefaults(objects);
```

Vì cả `Integer`, `Number` lẫn `Object` đều có thể nhận giá trị `Integer`, thao tác ghi là an toàn. Nhưng đọc phần tử từ `Collection<? super Integer>` chỉ được bảo đảm kiểu `Object`:

```java
static void showReceiver(List<? super Integer> target) {
    target.add(42);
    Object item = target.get(0);
    // Integer n = target.get(0); // Không hợp lệ: chỉ bảo đảm Object
}
```

Lưu ý: *producer/consumer* mô tả vai trò của tham số trong thuật toán, không có nghĩa Java cấm mọi phương thức sửa đổi trên `extends` hoặc cấm mọi thao tác đọc trên `super`.

## 5. Tham số kiểu có tên: khi kiểu xuất hiện trong nhiều vị trí có quan hệ

Khi kiểu phần tử của đối số phải liên kết với kiểu trả về, hãy khai báo `T`:

```java
import java.util.NoSuchElementException;

public static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách rỗng");
    }
    return items.get(0);
}
```

```java
String name = first(List.of("An", "Bình"));
Integer score = first(List.of(8, 9));
```

Tại lời gọi thứ nhất, trình biên dịch suy luận `T = String`; tại lời gọi thứ hai, `T = Integer`. Người gọi nhận chính kiểu phần tử đã khai báo ở danh sách, không phải ép kiểu thủ công.

Nếu thay bằng wildcard trong đầu vào và `Object` trong đầu ra:

```java
static Object firstUnknown(List<?> items) {
    return items.get(0);
}

Object any = firstUnknown(List.of("An"));
// String name = firstUnknown(List.of("An")); // Lỗi biên dịch
```

Phiên bản này làm mất quan hệ kiểu hữu ích giữa collection và kết quả. Trả về `T` là một lý do quan trọng để đặt tên tham số kiểu.

### 5.1. Khi phải dùng chung một kiểu trong hai vị trí đầu vào

```java
static <T> void replaceFirst(List<T> items, T replacement) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    items.set(0, replacement);
}
```

```java
List<String> names = new java.util.ArrayList<>(List.of("An", "Bình"));
replaceFirst(names, "Chi"); // Hợp lệ
// replaceFirst(names, 10); // Không phù hợp với List<String>
```

Chữ ký này thể hiện quan hệ: giá trị thay thế phải tương thích với kiểu phần tử của danh sách. Ta không thể diễn đạt mối liên hệ tương đương bằng cách đặt hai wildcard độc lập `List<?>` và `Object`.

Tuy nhiên, không nên hiểu `T` là yêu cầu hai đối tượng luôn phải có **cùng lớp cụ thể tại thời điểm chạy**. Với tham số nhận trực tiếp kiểu `T`, trình biên dịch có thể suy luận một kiểu cha chung; điều kiện thực tế là các biểu thức phải tương thích với cùng kiểu `T` được suy luận và các ràng buộc của nó.

### 5.2. Ràng buộc có tên để sử dụng một năng lực cụ thể

Không phải lúc nào `T` cũng phải xuất hiện hai lần trong danh sách tham số. Nó có thể cần thiết để biểu diễn ràng buộc giữa kiểu và chính nó:

```java
static <T extends Comparable<? super T>> T maximum(
        Collection<? extends T> items) {
    java.util.Iterator<? extends T> it = items.iterator();
    if (!it.hasNext()) {
        throw new NoSuchElementException("Danh sách rỗng");
    }

    T best = java.util.Objects.requireNonNull(it.next());
    while (it.hasNext()) {
        T candidate = java.util.Objects.requireNonNull(it.next());
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Giới hạn `Comparable<? super T>` đảm bảo phần tử có thể so sánh với chính nó hoặc một kiểu cha của nó. `T` vừa liên kết kiểu kết quả với kiểu đầu vào vừa cho phép gọi `compareTo` một cách an toàn khi biên dịch.

## 6. Kết hợp `<T>` với wildcard để tái sử dụng tốt hơn

Đây là tình huống thường gặp nhất khi thiết kế API collection. Giả sử cần sao chép các phần tử từ danh sách nguồn sang danh sách đích:

```java
static <T> void copySame(List<T> source, List<T> target) {
    target.addAll(source);
}
```

Phương thức này hợp lệ khi hai danh sách được khai báo có cùng đối số kiểu, nhưng không nhận được cặp nguồn `List<Integer>` và đích `List<Number>`:

```java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new java.util.ArrayList<>();

// copySame(integers, numbers); // Không biên dịch vì List<T> bất biến
```

Trong bài toán sao chép, điều thực sự cần bảo đảm là **mỗi phần tử đọc từ nguồn đều được đích chấp nhận**. Chữ ký dưới đây diễn đạt đúng quan hệ đó:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}
```

```java
appendAll(integers, numbers); // Hợp lệ
System.out.println(numbers); // [1, 2, 3]
```

Giải thích theo từng thành phần:

1. `<T>` **đặt tên** cho kiểu dữ liệu được chuyển từ nguồn sang đích.
2. `? extends T` cho phép nguồn chứa `T` hoặc kiểu con của `T`.
3. `? super T` cho phép đích chứa `T` hoặc kiểu cha của `T`.
4. Trình biên dịch kiểm tra sự tồn tại của quan hệ kiểu phù hợp trước khi chấp nhận lời gọi.

Đó là cách **named type parameter** và **wildcard** bổ sung cho nhau. Không cần chọn chỉ một trong hai cho toàn bộ chữ ký.

### Thêm một phần tử từ API generic

Với bài toán đưa một giá trị vào collection bất kỳ có thể nhận nó:

```java
static <T> void addOne(Collection<? super T> destination, T value) {
    destination.add(value);
}
```

Người gọi có thể truyền `List<Number>` và một `Integer`:

```java
List<Number> values = new java.util.ArrayList<>();
addOne(values, 12);
```

Khi loại phần tử cần thêm đã cố định, ví dụ luôn là `Integer`, khai báo `Collection<? super Integer>` là đủ và không cần `<T>`. Khi cần giữ liên hệ với **kiểu của tham số `value` bất kỳ**, `<T>` trở nên hữu ích.

## 7. Nhiều tham số kiểu: quan hệ đầu vào, kết quả và callback

Ví dụ một phương thức chuyển đổi một collection thành danh sách kiểu khác, thông qua hàm do người gọi cung cấp. Có hai kiểu riêng biệt:

- `T`: kiểu dữ liệu đầu vào.
- `R`: kiểu dữ liệu trả về sau chuyển đổi.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapAll(
        Iterable<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
```

```java
List<Integer> ids = List.of(101, 202, 303);
List<String> labels = mapAll(ids, id -> "ID-" + id);
System.out.println(labels); // [ID-101, ID-202, ID-303]
```

Chữ ký kết hợp cả hai công cụ:

- `<T, R>` liên kết **nguồn với đầu vào của hàm** và **đầu ra của hàm với danh sách kết quả**.
- `Iterable<? extends T>` cho phép nguồn cung cấp `T` hoặc một kiểu con.
- `Function<? super T, ? extends R>` cho phép hàm nhận `T` qua một kiểu cha, và trả về `R` hoặc một kiểu con.
- `List<R>` là kết quả có kiểu rõ ràng, thuận tiện cho người gọi.

`Function`, lambda và method reference xuất hiện từ Java 8; đây là những API phổ biến trong Java hiện đại. Với Java 5, ý tưởng tương tự vẫn áp dụng nếu thay `Function` bằng một giao diện do ứng dụng tự định nghĩa.

Các API chuẩn như `Comparator<? super T>` cũng dùng wildcard vì một comparator so sánh được kiểu cha có thể so sánh các đối tượng kiểu con:

```java
static <T> void sortWith(
        List<T> items,
        java.util.Comparator<? super T> order) {
    items.sort(order);
}
```

Ở ví dụ này, `List<T>` diễn tả danh sách thực sự sẽ được sắp xếp, còn `Comparator<? super T>` chấp nhận bộ so sánh có khả năng xử lý `T`. `List.sort` có từ Java 8.

## 8. Khi `List<T>` phù hợp hơn `List<? extends T>`

Không phải mọi collection đầu vào đều cần wildcard. Nếu phương thức vừa **đọc** vừa **ghi giá trị cùng kiểu `T`** vào chính collection đó, `List<T>` làm ý định rõ hơn.

```java
static <T> void replaceAt(List<T> items, int index, T newValue) {
    items.set(index, newValue);
}
```

Ở đây phương thức phải thêm `newValue` vào danh sách, vì vậy nếu viết `List<? extends T>` thì việc ghi `newValue` thường không thể kiểm tra an toàn:

```java
static <T> void cannotReplace(
        List<? extends T> items, int index, T newValue) {
    // items.set(index, newValue); // Không biên dịch
}
```

Lý do: danh sách có thể là `List<MộtKiểuConCủaT>`, chưa chắc chứa được mọi giá trị `T`.

Ngược lại, nếu phương thức **chỉ đọc** từ danh sách, `List<? extends T>` có thể phù hợp hơn. Điều cần đánh giá là thao tác và quan hệ kiểu mà hợp đồng API phải cho phép.

### Tham số kiểu ở mức lớp

Một điểm dễ nhầm khác là kiểu `T` của lớp đã được xác định bởi chính lớp:

```java
final class Box<T> {
    private T value;

    void set(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

Trong `set(T value)`, `T` chỉ xuất hiện một lần ở **chữ ký phương thức** nhưng vẫn liên hệ với trường `value` và phương thức `get()` của toàn bộ lớp `Box<T>`. Không thể tùy tiện thay bằng wildcard; wildcard không dùng để **khai báo** tham số kiểu của lớp hoặc phương thức.

## 9. Đừng trả wildcard nếu API biết kiểu kết quả

Phần lớn API sẽ dễ sử dụng hơn khi kiểu trả về thể hiện rõ giá trị người gọi nhận được:

```java
static List<String> getNames() {
    return List.of("An", "Bình");
}
```

Người gọi nhận `List<String>` và có thể sử dụng trực tiếp:

```java
List<String> names = getNames();
String name = names.get(0);
```

Nếu khai báo:

```java
static List<? extends CharSequence> getNamesWildcard() {
    return List.of("An", "Bình");
}
```

thì người gọi chỉ biết phần tử là một kiểu con **chưa biết** của `CharSequence`:

```java
List<? extends CharSequence> names = getNamesWildcard();
CharSequence name = names.get(0);
// names.add("Chi"); // Không biên dịch
```

Hãy dùng wildcard làm kiểu trả về khi mục tiêu thật sự là **giấu kiểu phần tử cụ thể** hoặc hợp đồng chỉ bảo đảm một tập khả năng giới hạn. Nếu biết kết quả là `List<String>`, nên công bố `List<String>` và cân nhắc chính sách có được sửa đổi danh sách hay không một cách riêng biệt.

**Không đồng nhất “dùng `List<?>`” với “trả về collection bất biến”**. Tính không sửa đổi được phụ thuộc đối tượng trả về hoặc việc dùng API tạo bản sao không sửa đổi được, chứ không được bảo đảm hoàn toàn bởi wildcard.

Nếu API có khả năng trả đúng kiểu phần tử mà người gọi truyền vào, tham số kiểu có tên bảo vệ quan hệ đó:

```java
static <T> List<T> singletonList(T value) {
    return List.of(value);
}
```

### Trường hợp wildcard ở kiểu trả về vẫn hợp lý

Ví dụ một API tổng quát chỉ biết rằng kết quả là tập các đối tượng thuộc một kiểu chưa xác định, và người dùng chỉ cần lặp xem:

```java
static Iterable<?> previewItems() {
    return List.of("one", 2, true);
}
```

Trong trường hợp này, wildcard diễn đạt đúng sự giới hạn của hợp đồng. Không nên ép kiểu danh sách thành `Iterable<String>` chỉ để tạo cảm giác cụ thể, vì dữ liệu thực tế không có bảo đảm đó.

## 10. Wildcard capture: khi `?` cần tên ở bên trong phần triển khai

Wildcard đại diện cho một **kiểu cụ thể nhưng chưa biết**. Đôi khi bên ngoài API không cần nêu tên kiểu đó, còn mã bên trong lại phải đọc và ghi các giá trị **về đúng cùng vị trí kiểu**.

Ví dụ phương thức hoán đổi hai phần tử đầu tiên của danh sách:

```java
static void swapFirstTwo(List<?> items) {
    if (items.size() < 2) {
        return;
    }
    swapCaptured(items);
}

private static <T> void swapCaptured(List<T> items) {
    T first = items.get(0);
    items.set(0, items.get(1));
    items.set(1, first);
}
```

Lời gọi:

```java
List<String> words = new java.util.ArrayList<>(List.of("A", "B", "C"));
swapFirstTwo(words);
System.out.println(words); // [B, A, C]
```

Trình biên dịch áp dụng **capture conversion**: nó tạm gán một tên kiểu nội bộ cho wildcard `?` khi truyền `List<?>` vào phương thức generic `swapCaptured`. Bên trong helper, `T` liên kết giá trị lấy ra và vị trí ghi vào cùng một danh sách.

Ta không cần tạo kiểu `List<Object>` hay ép kiểu không an toàn. Điều này cũng minh họa quyết định thiết kế quan trọng:

- **API public:** `swapFirstTwo(List<?>)`, vì người gọi không cần biết tên kiểu phần tử.
- **Helper private:** `<T> void swapCaptured(List<T>)`, vì phần triển khai cần giữ quan hệ kiểu giữa các thao tác.

Thực tế, để hoán đổi vị trí tùy ý, có thể dùng sẵn `Collections.swap(List<?>, int, int)` của Java. Ví dụ helper ở trên nhằm giải thích cơ chế wildcard capture vẫn áp dụng hiện nay.

## 11. Những bẫy khi quyết định chữ ký

### 11.1. Hai wildcard độc lập không giữ được quan hệ cùng kiểu

```java
static void badCopy(List<?> source, List<?> destination) {
    // destination.add(source.get(0)); // Không biên dịch
}
```

Mỗi wildcard có thể đại diện cho một kiểu phần tử **khác nhau**. Không thể chuyển phần tử từ danh sách nguồn sang đích một cách an toàn nếu không có quan hệ kiểu. Dùng:

```java
static <T> void goodCopy(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T element : source) {
        destination.add(element);
    }
}
```

### 11.2. Không thêm `<T>` chỉ để làm chữ ký trông tổng quát

Chữ ký sau là hợp lệ nhưng `T` không kết nối các vị trí kiểu khác và không có ràng buộc riêng:

```java
static <T> int count(Iterable<T> values) {
    int total = 0;
    for (T ignored : values) {
        total++;
    }
    return total;
}
```

Thông thường, chữ ký wildcard rõ mục đích hơn:

```java
static int countAny(Iterable<?> values) {
    int total = 0;
    for (Object ignored : values) {
        total++;
    }
    return total;
}
```

### 11.3. Đừng dùng raw type để tránh chọn generic

```java
// static void printRaw(List values) { ... } // Nên tránh
static void printTyped(List<?> values) { /* ... */ }
```

Raw type như `List` làm mất phần thông tin kiểu và có thể gây cảnh báo hoặc lỗi tại thời điểm chạy. `List<?>` vẫn giữ hợp đồng rằng đây là một danh sách có kiểu phần tử nào đó, dù không biết chính xác kiểu nào.

### 11.4. Đừng hiểu `? super T` là cách đọc ra `T`

```java
static void writeAndRead(List<? super Integer> target) {
    target.add(10);
    Object value = target.get(0); // Chỉ bảo đảm Object
}
```

Nếu cần kết quả đọc có kiểu `Integer`, yêu cầu một danh sách `List<Integer>` hoặc thiết kế quan hệ `T` phù hợp; không ép kiểu tùy ý vì danh sách có thể chứa nhiều loại `Number` hoặc `Object`.

### 11.5. Type erasure không làm các quy tắc trên trở nên tùy chọn

Generics được Java kiểm tra chủ yếu khi biên dịch. Sau **type erasure**, mã bytecode không lưu đối số kiểu theo cách cho phép xác minh một danh sách đang chứa đúng mọi phần tử `T` tại runtime. Không được suy luận rằng `List<?>`, `List<Integer>` và `List<? extends Number>` có thể hoán đổi tùy ý vì cùng là `List` sau khi xóa kiểu.

```java
Object unknown = List.of(1, 2, 3);
boolean isList = unknown instanceof List<?>; // Hợp lệ
// unknown instanceof List<Integer>            // Không hợp lệ
```

Kiểm tra tại thời điểm biên dịch, xác thực dữ liệu đầu vào và chính sách xử lý `null` là những việc khác nhau; wildcard không tự giải quyết tất cả.

## 12. Ví dụ tích hợp: chữ ký API vừa linh hoạt vừa giữ quan hệ kiểu

Ví dụ dưới đây chạy trên Java 9+ (vì dùng `List.of`), kết hợp các quyết định thường gặp: dùng `?` khi chỉ xem dữ liệu, `<T>` khi cần trả đúng kiểu, và kết hợp cả hai khi sao chép hoặc biến đổi.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.function.Function;

public class WildcardOrTypeParameterDemo {
    static void printAll(Iterable<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    static <T> T first(List<T> items) {
        if (items.isEmpty()) {
            throw new NoSuchElementException("Danh sách rỗng");
        }
        return items.get(0);
    }

    static <T> void appendAll(
            Collection<? extends T> source,
            Collection<? super T> destination) {
        for (T item : source) {
            destination.add(item);
        }
    }

    static <T, R> List<R> mapAll(
            Iterable<? extends T> source,
            Function<? super T, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> scores = List.of(8, 9, 10);
        List<Number> history = new ArrayList<>();

        appendAll(scores, history);         // Integer -> Number
        Number firstScore = first(history); // Kiểu kết quả là Number
        System.out.println(firstScore);    // 8

        List<String> labels = mapAll(scores, n -> "Score " + n);
        printAll(labels);                  // Score 8, Score 9, Score 10
    }
}
```

Trong ví dụ này, `printAll` không cần đặt tên kiểu phần tử; `first` giữ đúng kiểu kết quả; `appendAll` cho phép nguồn và đích khác kiểu nhưng vẫn tương thích; `mapAll` bảo toàn quan hệ giữa kiểu đầu vào, hàm biến đổi và kiểu trả về. Không cần ép kiểu không an toàn hoặc raw type.

## 13. Cách quyết định nhanh khi viết API mới

| Câu hỏi cần trả lời | Lựa chọn ưu tiên |
| --- | --- |
| Phương thức chỉ xem từng phần tử mà không cần biết kiểu? | `Iterable<?>`, `Collection<?>`, `List<?>`. |
| Phương thức chỉ đọc phần tử như một kiểu cha cố định? | `Collection<? extends Base>`. |
| Phương thức đưa một kiểu giá trị cố định vào collection? | `Collection<? super Value>`. |
| Kiểu phần tử phải trùng với kiểu kết quả hoặc tham số khác? | Khai báo `<T>` và lặp lại `T` ở các vị trí liên quan. |
| Có cả nguồn đọc và đích ghi với kiểu tương thích? | `<T>` cùng `? extends T` và `? super T`. |
| Cần kết nối kiểu đầu vào với kiểu đầu ra của mapper? | `<T, R>` và `Function<? super T, ? extends R>`. |
| Phần triển khai cần đặt lại phần tử vào cùng `List<?>`? | Helper generic dùng wildcard capture khi cần. |
| API biết chính xác kiểu phần tử của kết quả? | Trả `List<T>` hoặc `List<SpecificType>`, tránh wildcard dư thừa. |
| Một kiểu cần được dùng nhất quán ở mức cả lớp? | Khai báo tham số kiểu của lớp, ví dụ `class Box<T>`. |

### Tự kiểm tra kiến thức

**Câu 1.** Phương thức chỉ đếm phần tử trong `Collection<String>` hoặc `Collection<Long>` nên dùng `<T> int count(Collection<T>)` hay `int count(Collection<?>)`?

**Trả lời:** `Collection<?>` thường rõ hơn vì kiểu phần tử không có vai trò trong kết quả và không cần liên kết với vị trí kiểu nào khác.

**Câu 2.** Tại sao `<T> T first(List<T>)` hữu ích hơn `Object first(List<?>)`?

**Trả lời:** Dạng có `T` bảo đảm kiểu trả về đúng với kiểu phần tử của danh sách tại thời điểm biên dịch, giúp người gọi không phải ép kiểu.

**Câu 3.** Muốn chuyển phần tử từ `List<Integer>` sang `List<Number>`, chữ ký nào phù hợp?

**Trả lời:** `<T> void appendAll(Collection<? extends T> source, Collection<? super T> destination)`. Nguồn cung cấp giá trị kiểu `T`, đích có thể nhận `T`.

**Câu 4.** `List<? extends Number>` có nghĩa là luôn được phép thêm `Integer` không?

**Trả lời:** Không. Kiểu phần tử thật có thể là `Double` hoặc một kiểu con khác của `Number`; do đó không thể thêm `Integer` tùy ý.

**Câu 5.** Vì sao một helper `<T> void swap(List<T>)` có thể hữu ích khi API bên ngoài nhận `List<?>`?

**Trả lời:** Helper đặt tên cho kiểu phần tử đã được *capture*, để giá trị đọc ra có thể được ghi trở lại đúng cùng danh sách mà không cần ép kiểu không an toàn.

**Câu 6.** Khi nào wildcard ở kiểu trả về có thể là lựa chọn có chủ đích?

**Trả lời:** Khi API thực sự chỉ bảo đảm một kiểu phần tử không xác định và muốn giới hạn những thao tác người gọi được giả định. Nếu kiểu kết quả đã biết, nên trả kiểu cụ thể để người gọi dễ sử dụng.

## Ghi nhớ

Khi thiết kế chữ ký API Java, hãy bắt đầu từ **quan hệ kiểu mà phương thức cần bảo đảm**. Wildcard diễn tả sự linh hoạt ở từng vị trí: `?` khi không cần biết kiểu, `? extends T` khi lấy dữ liệu, `? super T` khi cung cấp dữ liệu cho đích. Tham số có tên như `T` và `R` giữ mối liên hệ kiểu giữa nhiều tham số, kết quả hoặc ràng buộc. **Một chữ ký tốt thường dùng cả hai công cụ** để người gọi truyền được những kiểu tương thích, trong khi trình biên dịch vẫn phát hiện lỗi trước khi chạy.
