# Thu thập vào danh sách, tập hợp hoặc bộ chứa do người dùng chọn

Một pipeline Java Stream có thể biến đổi và lọc dữ liệu rất gọn:

```java
orders.stream()
    .filter(order -> order.isPaid())
    .map(order -> order.getId());
```

Nhưng biểu thức trên mới là **mô tả một Stream**. Nếu ứng dụng cần lưu kết quả để sử dụng sau này, truyền sang tầng khác hoặc hiển thị ở giao diện, ta thường cần **thu thập** (*collect*) các phần tử vào một **bộ chứa cụ thể**: danh sách, tập hợp, hàng đợi hoặc một cấu trúc do ứng dụng lựa chọn.

Trong Java, ba cách thường gặp là:

```java
stream.collect(Collectors.toList());
stream.collect(Collectors.toSet());
stream.collect(Collectors.toCollection(ArrayList::new));
```

Chúng **không thể tùy ý thay thế cho nhau**. `List` giữ các phần tử trùng lặp và hỗ trợ truy cập theo thứ tự; `Set` biểu diễn tập hợp các giá trị không trùng; còn `toCollection` cho phép yêu cầu một loại `Collection` cụ thể cùng các quy tắc của cấu trúc đó. Đặc biệt, **`Collectors.toList()` không hứa trả về `ArrayList` hoặc một list có thể sửa**, còn **`Collectors.toSet()` không hứa giữ thứ tự gặp phần tử**.

Bài thuộc chương **Collector** của module **FUNCTIONAL_PROGRAMMING**. Bài kết nối cơ chế Collector với tư duy hàm: tách pipeline biến đổi dữ liệu khỏi nơi thực hiện hiệu ứng, dùng hàm bậc cao và method reference, hiểu vai trò trạng thái tích lũy, tính bất biến, lazy evaluation và những đánh đổi về bộ nhớ, tính xác định và chạy song song.

**Phiên bản:** phần chính sử dụng Java 8+. Những API xuất hiện ở phiên bản mới hơn sẽ được ghi rõ: `Collectors.toUnmodifiableList`, `toUnmodifiableSet` và `List.copyOf` có từ Java 10; `Stream.toList()` có từ Java 16. Ví dụ chỉ minh họa một bước ngắn có thể sử dụng các import được nói rõ ở đầu đoạn hoặc ở phần trước.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `collect` là **terminal operation** và Collector quy định cách tích lũy phần tử thành kết quả.
2. Dùng `Collectors.toList()` và `Collectors.toSet()` mà không suy ra những bảo đảm không có trong API.
3. Sử dụng `Collectors.toCollection(Supplier<C>)` để chọn `ArrayList`, `LinkedList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `ArrayDeque` và những implementation `Collection` hợp lệ.
4. Phân biệt **encounter order**, **iteration order**, **thứ tự sắp xếp**, **giữ phần tử trùng** và **khả năng sửa kết quả**.
5. Hiểu `equals`/`hashCode` đối với set dựa trên băm và `Comparator` đối với `TreeSet`.
6. Phân biệt thu thập vào một collection với việc tự thay đổi một collection bên ngoài bằng `forEach`.
7. Mô tả ba thành phần `supplier`, `accumulator`, `combiner` và yêu cầu quan trọng khi collect song song.
8. Chọn cách tạo kết quả không sửa được, hiểu khác biệt giữa **unmodifiable view**, **bản sao**, và **immutable sâu**.
9. Đánh giá chi phí và kiểm thử đúng hợp đồng của collection đầu ra.

## 1. Collection là kết quả, Stream là mô tả xử lý

`Stream<T>` không phải một collection dữ liệu được thiết kế để lưu trữ lâu dài. Một Stream biểu diễn **chuỗi thao tác trên nguồn** và thường chỉ được tiêu thụ một lần.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class FirstCollect {
    static void demo() {
        Stream<String> pipeline = Arrays.asList(
            " an ", "Binh", "  ", "Chi"
        ).stream()
         .map(String::trim)
         .filter(name -> !name.isEmpty());

        List<String> names =
            pipeline.collect(Collectors.toList());

        System.out.println(names); // [an, Binh, Chi]
    }
}
```

Ở ví dụ:

- `map(String::trim)` và `filter(...)` là thao tác **trung gian**.
- `collect(...)` là thao tác **kết thúc**, yêu cầu Stream tạo kết quả.
- `names` là một `List<String>` có thể dùng để duyệt, truy cập theo chỉ số hoặc truyền tiếp.
- Sau khi `pipeline` đã được tiêu thụ bởi `collect`, không được tùy tiện chạy terminal operation khác trên chính Stream ấy.

Sơ đồ:

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["map / filter"]
    B --> C["Stream trung gian"]
    C --> D["collect(Collector)"]
    D --> E["Collection kết quả"]
```

**Lười không có nghĩa không cấp phát.** Pipeline thường chưa thực hiện `map` và `filter` khi mới được tạo; lúc `collect` chạy, Collector vẫn cần bộ chứa để tích lũy kết quả. Nếu kết quả có `n` phần tử, việc giữ các phần tử đó thường cần bộ nhớ tỷ lệ với `n`.

## 2. `Collectors.toList()`: giữ thứ tự và phần tử trùng khi nguồn có thứ tự

Phương thức:

```java
Collectors.toList()
```

trả về một Collector tích lũy phần tử thành `List<T>`.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class ToListExample {
    static void demo() {
        List<String> source =
            Arrays.asList("B", "A", "B", "C");

        List<String> result = source.stream()
            .collect(Collectors.toList());

        System.out.println(result); // [B, A, B, C]
    }
}
```

Với nguồn `List` có **encounter order**, kết quả giữ thứ tự gặp phần tử. **Phần tử trùng vẫn còn** vì `List` không áp đặt tính duy nhất.

### Hợp đồng thực sự của `toList`

Theo API `Collectors.toList()`, **không có bảo đảm** về:

- Kiểu implementation cụ thể: `ArrayList`, `LinkedList` hay kiểu khác.
- Khả năng sửa danh sách trả về.
- Khả năng tuần tự hóa (*serializability*).
- Tính an toàn luồng (*thread safety*).

Đây là điểm quan trọng dù trên một JDK cụ thể bạn quan sát được:

```java
List<String> result = source.stream()
    .collect(Collectors.toList());

// Không dựa vào giả định được API bảo đảm:
// result instanceof ArrayList
// result.add("D") luôn thành công.
```

Trong ví dụ đơn giản, **kiểu biến nên là `List<String>`**, không ép sang `ArrayList<String>` chỉ vì kết quả quan sát được trên một phiên bản JDK.

Nếu **bắt buộc** cần một `ArrayList` có thể sửa, hãy dùng `toCollection(ArrayList::new)` như phần tiếp theo.

## 3. `Collectors.toSet()`: khử trùng lặp, nhưng không hứa thứ tự

`Collectors.toSet()` tích lũy phần tử thành một `Set<T>`:

```java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

class ToSetExample {
    static void demo() {
        Set<String> result =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(Collectors.toSet());

        System.out.println(result.size());    // 3
        System.out.println(result.contains("A")); // true
    }
}
```

Dạng tập hợp giữ **mỗi giá trị phân biệt** theo quan hệ bằng nhau của implementation set. Đối với set theo băm thông thường, quan hệ này dựa trên `equals` cùng hợp đồng `hashCode`.

**Không kết luận** rằng `toSet()` trả `[B, A, C]`, rằng nó giữ thứ tự chèn hoặc là `HashSet`. API không cam kết implementation cụ thể, thứ tự duyệt, tính thread-safe, tính serializable hay khả năng sửa tập hợp.

### Khác nhau về ngữ nghĩa giữa List và Set

| Điều muốn bảo toàn | `List<T>` | `Set<T>` |
| --- | --- | --- |
| Giữ phần tử trùng | **Có** | **Không** theo quan hệ bằng nhau của set |
| Truy cập `get(index)` | Có | Không có trong `Set` |
| Thứ tự gặp từ một ordered stream | Có thể bảo toàn bằng `toList` | `toSet` **không cam kết** thứ tự duyệt |
| Tìm kiếm `contains` | Có | Có |
| Loại collection cụ thể | `toList` không cam kết | `toSet` không cam kết |
| Tính mutable | `toList` không cam kết | `toSet` không cam kết |

Nếu nghiệp vụ cần danh sách không trùng **vẫn giữ thứ tự đầu vào**, một lựa chọn là:

```java
List<String> orderedUnique = source.stream()
    .distinct()
    .collect(Collectors.toList());
```

Ở ordered stream, `distinct()` là stable, giữ phần tử gặp đầu trong mỗi nhóm bằng nhau. Nhưng lựa chọn này tạo **List**, không phải **Set**, và `distinct` cũng có chi phí trạng thái.

Nếu cần kết quả đúng kiểu set có thứ tự chèn, sử dụng `LinkedHashSet` qua `toCollection`.

## 4. `toCollection(supplier)`: chọn cấu trúc đích

Chữ ký ý tưởng của API là:

```java
static <T, C extends Collection<T>>
Collector<T, ?, C> toCollection(Supplier<C> collectionFactory)
```

Một phiên bản trong JDK dùng khai báo generic tương đương và cho phép trả về **đúng loại `C`**.

`collectionFactory` là một **Supplier** tạo bộ chứa rỗng. Collector sử dụng các collection do supplier cung cấp để tích lũy dữ liệu.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class ExplicitArrayList {
    static void demo() {
        ArrayList<String> result =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(
                    Collectors.toCollection(ArrayList::new)
                );

        result.add("D");
        System.out.println(result); // [B, A, B, C, D]
    }
}
```

Khác với `Collectors.toList()`, ở đây **chính ta chỉ định `ArrayList`**. Ta có thể yêu cầu một `LinkedList`, `LinkedHashSet`, `TreeSet`, `ArrayDeque`, hoặc một lớp custom triển khai `Collection<T>` đáp ứng hợp đồng cần thiết.

### Công thức khái niệm

\[
collect_{C} : Stream<T> \times Supplier<C<T>> \to C<T>
\]

Ký hiệu trên mô tả **ý tưởng** chọn một collection `C<T>` thông qua factory; đó **không phải cú pháp generic Java** viết được với một tham số kiểu `C<T>` bất kỳ. Trong Java, kiểu `C extends Collection<T>` là một **kiểu collection hoàn chỉnh**, không phải higher-kinded type.

### Yêu cầu thiết yếu với supplier

Supplier nên tạo **một bộ chứa rỗng mới** mỗi lần được gọi:

```java
Collectors.toCollection(ArrayList::new)
```

Không cung cấp cùng một đối tượng shared:

```java
ArrayList<String> shared = new ArrayList<>();

// SAI thiết kế: supplier luôn trả cùng một list mutable.
// Collector có thể yêu cầu nhiều accumulator khi chạy song song.
// Collectors.toCollection(() -> shared)
```

Việc dùng bộ chứa dùng chung có thể làm dữ liệu bị lẫn giữa các lần collect, tạo race condition hoặc vi phạm hợp đồng Collector.

## 5. `ArrayList`, `LinkedList`: cùng kiểu List, đánh đổi khác nhau

Có thể chỉ định `ArrayList`:

```java
ArrayList<Integer> numbers = stream
    .collect(Collectors.toCollection(ArrayList::new));
```

hoặc `LinkedList`:

```java
LinkedList<Integer> numbers = stream
    .collect(Collectors.toCollection(LinkedList::new));
```

Các câu trên giả định `stream` là một `Stream<Integer>` chưa bị tiêu thụ, và import các class liên quan từ `java.util` cùng `Collectors`.

Với ordered stream, cả hai thường giữ thứ tự gặp và phần tử trùng theo hợp đồng thu thập.

| Cấu trúc | Cách lưu trữ điển hình | Điểm phù hợp | Điều cần lưu ý |
| --- | --- | --- | --- |
| `ArrayList` | Mảng động | Duyệt tuần tự, truy cập `get(i)` nhanh | Chèn/xóa ở đầu hoặc giữa có thể dời phần tử |
| `LinkedList` | Danh sách liên kết đôi | Có thể thêm/bớt ở đầu/cuối | Nhiều đối tượng node, độ cục bộ bộ nhớ kém; `get(i)` không truy cập ngẫu nhiên hiệu quả |
| `List` (interface) | Không chỉ định | Hợp đồng không khóa implementation | Không thể suy đoán mutability/hiệu năng nếu không biết triển khai |

**Không nên chọn `LinkedList` chỉ vì “thêm phần tử nhanh”.** Với workload thu thập rồi duyệt hoặc đọc theo chỉ số, `ArrayList` thường là điểm xuất phát hợp lý. Chọn theo cách sử dụng sau khi collect và đo hiệu năng nếu cần.

### Một lần collect không bảo đảm object phần tử bất biến

```java
List<MutableUser> copied = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Nếu `MutableUser` là class có trạng thái thay đổi được, list mới chỉ giữ **các tham chiếu** đến phần tử. Nó không tạo bản sao sâu từng user. Nếu cần snapshot bất biến, phải xây kiểu dữ liệu bất biến hoặc chủ động sao chép phần tử.

## 6. `HashSet` và `LinkedHashSet`: chọn chính sách thứ tự tập hợp

`HashSet` thường được dùng khi chỉ cần **tập giá trị duy nhất** và không quan tâm thứ tự duyệt:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.stream.Collectors;

class ExplicitHashSet {
    static void demo() {
        HashSet<String> names =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(Collectors.toCollection(HashSet::new));

        System.out.println(names.size()); // 3
    }
}
```

**Không có thứ tự duyệt được cam kết** với `HashSet`.

Nếu thứ tự gặp là một yêu cầu nghiệp vụ — ví dụ cần ghi log ID duy nhất theo thứ tự xuất hiện — dùng `LinkedHashSet`:

```java
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.stream.Collectors;

class OrderedSet {
    static void demo() {
        LinkedHashSet<String> names =
            Arrays.asList("B", "A", "B", "C")
                .stream()
                .collect(
                    Collectors.toCollection(LinkedHashSet::new)
                );

        System.out.println(names);
        // [B, A, C] với nguồn List có encounter order.
    }
}
```

Ở nguồn `List` có thứ tự, những lần thêm vào `LinkedHashSet` theo thứ tự encounter giúp kết quả duyệt theo thứ tự **chèn lần đầu**.

### `LinkedHashSet` không phải danh sách

`LinkedHashSet` giữ thứ tự chèn nhưng vẫn là `Set`:

- Không có `get(0)`.
- Không giữ nhiều bản cùng khóa bằng nhau.
- Nếu thêm lại phần tử đã tồn tại theo `equals`, vị trí chèn ban đầu thường không đổi.
- Truy vấn `contains` dùng ngữ nghĩa hash set; thứ tự chèn là một tính chất bổ sung.

Nếu cần **List** giữ thứ tự và loại trùng, `distinct().collect(toList())` có thể rõ hơn. Nếu cần **Set** vừa kiểm tra thành viên vừa giữ thứ tự, `toCollection(LinkedHashSet::new)` rất phù hợp.

## 7. `TreeSet`: kết quả có thứ tự nhưng “trùng” theo comparator

`TreeSet<T>` là một set có thứ tự. Nó duy trì phần tử theo **natural ordering** hoặc một `Comparator` được cung cấp.

```java
import java.util.Arrays;
import java.util.TreeSet;
import java.util.stream.Collectors;

class SortedSet {
    static void demo() {
        TreeSet<Integer> values =
            Arrays.asList(4, 2, 4, 1, 3)
                .stream()
                .collect(Collectors.toCollection(TreeSet::new));

        System.out.println(values); // [1, 2, 3, 4]
    }
}
```

`TreeSet` không phải chỉ là `HashSet` được in theo thứ tự. Nó dùng **quy tắc so sánh** để duy trì cây sắp xếp và xác định phần tử đã có hay chưa.

### Comparator có thể thay cả thứ tự và quan hệ duy nhất

```java
import java.util.Arrays;
import java.util.TreeSet;
import java.util.stream.Collectors;

class CaseInsensitiveSet {
    static void demo() {
        TreeSet<String> words =
            Arrays.asList("Java", "java", "JAVA", "Kotlin")
                .stream()
                .collect(Collectors.toCollection(
                    () -> new TreeSet<>(
                        String.CASE_INSENSITIVE_ORDER
                    )
                ));

        System.out.println(words.size()); // 2
        // Một đại diện cho Java/java/JAVA và "Kotlin".
    }
}
```

`String.CASE_INSENSITIVE_ORDER.compare("Java","java") == 0` nên `TreeSet` xem chúng như **một giá trị theo comparator**, dù `"Java".equals("java")` là `false`.

Điều này **khác với `Stream.distinct()`**, vốn dùng `Object.equals`.

| Cách khử trùng lặp | Quan hệ trùng | Kết quả với `"Java"` và `"java"` |
| --- | --- | --- |
| `stream.distinct()` | `equals` | Giữ cả hai |
| `toCollection(HashSet::new)` | `equals`/`hashCode` | Giữ cả hai |
| `toCollection(LinkedHashSet::new)` | `equals`/`hashCode` | Giữ cả hai |
| `toCollection(() -> new TreeSet<>(CASE_INSENSITIVE_ORDER))` | `compare == 0` | Chỉ một đại diện |

**Rủi ro:** Nếu comparator không nhất quán với `equals`, `TreeSet` có thể có ngữ nghĩa quan hệ phần tử không giống hợp đồng `Set` dựa trên `equals`. Cần chọn comparator có chủ đích và hiểu dữ liệu nào sẽ bị bỏ.

### Trường hợp nhiều phần tử có cùng khóa so sánh

Nếu `Comparator<Product>` chỉ so sánh giá tiền và hai sản phẩm có giá giống nhau, `TreeSet` có thể coi chúng là **một phần tử** dù SKU khác nhau. Muốn giữ hai sản phẩm, thêm khóa phụ:

```java
Comparator<Product> byPriceThenSku =
    Comparator.comparingLong(Product::priceCents)
        .thenComparing(Product::sku);
```

Ở đây `Product`, `priceCents()` và `sku()` là kiểu/phương thức nghiệp vụ giả định. Comparator cần có hợp đồng thứ tự nhất quán và dữ liệu đầu vào hợp lệ.

## 8. Truyền comparator bằng lambda factory: `toCollection` gọi cái gì?

`Collectors.toCollection` nhận **một hàm tạo collection**, không nhận một collection đã có:

```java
Comparator<String> order =
    String.CASE_INSENSITIVE_ORDER;

TreeSet<String> result = source.stream()
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(order)
    ));
```

Ở đây:

1. Lambda `() -> new TreeSet<>(order)` là một `Supplier<TreeSet<String>>`.
2. Supplier có thể được collector gọi để tạo các bộ tích lũy.
3. `order` được capture như cấu hình so sánh.
4. Các phần tử được thêm vào những `TreeSet` được tạo.
5. Kết quả là một `TreeSet<String>` có thứ tự theo comparator.

Lưu ý: `source` trong ví dụ là một `Collection<String>` hoặc nguồn phù hợp đã được khai báo ở nơi dùng.

### Những lựa chọn supplier chưa đúng

```java
TreeSet<String> shared = new TreeSet<>();

// Không dùng: tất cả yêu cầu bộ chứa đều nhận chung shared.
// Collectors.toCollection(() -> shared)

// Không dùng: trả bộ chứa không thể thêm phần tử mới.
// Collectors.toCollection(() -> Collections.emptyList())
```

Một supplier phù hợp phải **tạo collection mới, rỗng và có thể nhận phần tử**. Với `TreeSet`, hãy chắc chắn comparator **không thay đổi tùy tiện** trong lúc collect. Nếu comparator đọc một biến mutable, có thể phá bất biến thứ tự của cây.

### Khi nào `TreeSet` chấp nhận `null`?

`TreeSet` dùng natural ordering **không mặc định chấp nhận null**. Nếu cần `null` nằm đầu hoặc cuối, cung cấp comparator xử lý rõ:

```java
Comparator<String> nullsLast =
    Comparator.nullsLast(Comparator.naturalOrder());

TreeSet<String> values = stream.collect(
    Collectors.toCollection(
        () -> new TreeSet<>(nullsLast)
    )
);
```

Ví dụ giả định `stream` là `Stream<String>` có thể chứa `null`. Chọn giữ `null` như một giá trị trong tập hay loại `null` trước là quyết định **nghiệp vụ**, không phải lựa chọn trình biên dịch.

## 9. `ArrayDeque`: chọn một bộ chứa dùng như hàng đợi

`ArrayDeque<T>` triển khai `Deque<T>` và `Collection<T>`, nên có thể dùng với `toCollection`:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.stream.Collectors;

class QueueResult {
    static void demo() {
        ArrayDeque<String> queue =
            Arrays.asList("first", "second", "third")
                .stream()
                .collect(
                    Collectors.toCollection(ArrayDeque::new)
                );

        System.out.println(queue.pollFirst()); // first
        System.out.println(queue.pollFirst()); // second
    }
}
```

Bộ chứa này hữu ích khi kết quả sẽ được **lấy ra theo đầu/cuối** thay vì truy cập theo chỉ số như List.

**Những khác biệt quan trọng:**

- `ArrayDeque` **không cho phép phần tử `null`**.
- Nó cho phép các phần tử trùng lặp; đây **không phải set**.
- Nó không phải collection thread-safe để nhiều luồng tùy tiện gọi `add`/`poll` cùng lúc.
- Tính chất có thứ tự từ nguồn có encounter order giúp thu thập phù hợp với một hàng đợi theo thứ tự đầu vào; nếu nguồn unordered thì không được tự giả định thứ tự đầu ra.

### `PriorityQueue` khác `TreeSet`

`PriorityQueue<T>` cũng là một `Collection<T>` và có thể là nơi collect:

```java
import java.util.Arrays;
import java.util.PriorityQueue;
import java.util.stream.Collectors;

class PriorityCollector {
    static void demo() {
        PriorityQueue<Integer> queue =
            Arrays.asList(5, 1, 3, 1)
                .stream()
                .collect(Collectors.toCollection(
                    PriorityQueue::new
                ));

        System.out.println(queue.poll()); // 1
        System.out.println(queue.poll()); // 1
    }
}
```

Khác với `TreeSet`:

- `PriorityQueue` **cho phép phần tử trùng**.
- Gọi `poll()` cho phần tử có độ ưu tiên cao nhất theo comparator (mặc định số nhỏ nhất).
- **Duyệt trực tiếp `PriorityQueue` không được bảo đảm theo thứ tự đã sắp**. Nếu cần duyệt theo thứ tự, phải lấy ra bằng `poll` trên bản sao hoặc dùng cấu trúc khác.
- Nó cũng không chấp nhận `null`.

**Chọn bộ chứa dựa trên cách sử dụng sau khi thu thập.** Muốn một tập không trùng có thứ tự, chọn `TreeSet`. Muốn hàng đợi ưu tiên có thể chứa nhiều phần tử cùng mức ưu tiên, chọn `PriorityQueue`.

## 10. Bảng chọn Collector cho nhu cầu thông dụng

| Mục tiêu | Cách dùng Java 8+ | Kết quả và bảo đảm quan trọng |
| --- | --- | --- |
| Thu về một danh sách | `collect(toList())` | `List<T>`; không cam kết implementation/mutability |
| Thu về một tập | `collect(toSet())` | `Set<T>`; không cam kết kiểu cụ thể/thứ tự |
| Cần `ArrayList` sửa được | `collect(toCollection(ArrayList::new))` | `ArrayList<T>` |
| Cần `LinkedList` | `collect(toCollection(LinkedList::new))` | `LinkedList<T>` |
| Giữ thứ tự gặp và không trùng | `collect(toCollection(LinkedHashSet::new))` | `LinkedHashSet<T>` trên ordered stream |
| Tập có thứ tự tự nhiên | `collect(toCollection(TreeSet::new))` | `TreeSet<T>` với natural order |
| Tập có thứ tự tùy chỉnh | `collect(toCollection(() -> new TreeSet<>(cmp)))` | `TreeSet<T>` theo `cmp` |
| Hàng đợi hai đầu | `collect(toCollection(ArrayDeque::new))` | `ArrayDeque<T>` |
| Hàng đợi ưu tiên | `collect(toCollection(PriorityQueue::new))` | `PriorityQueue<T>`; `poll` theo ưu tiên, iteration không sắp |
| List kết quả không sửa được Java 10+ | `collect(toUnmodifiableList())` | List unmodifiable, từ chối `null` |
| List kết quả không sửa được Java 16+ | `stream.toList()` | List unmodifiable; khác `Collectors.toList()` |

Đọc bảng như **quy tắc lựa chọn dựa trên hợp đồng**, không phải lời hứa rằng mọi implementation có cùng hiệu năng. Với một bài toán thực tế, hãy bắt đầu bằng **kiểu kết quả đúng** rồi tối ưu khi có dữ liệu đo lường.

## 11. `List` hay `Set`: thay đổi kết quả nghiệp vụ như thế nào?

Giả sử sự kiện của hệ thống là các mã đơn hàng:

```java
List<String> events =
    Arrays.asList("O-1", "O-2", "O-1", "O-3");
```

**Đếm sự kiện**:

```java
List<String> allEvents = events.stream()
    .collect(Collectors.toList());

int eventCount = allEvents.size(); // 4
```

**Đếm số mã đơn hàng khác nhau**:

```java
Set<String> uniqueOrderIds = events.stream()
    .collect(Collectors.toSet());

int uniqueCount = uniqueOrderIds.size(); // 3
```

Hai kết quả không thay thế được nhau: một đơn có thể xuất hiện trong nhiều sự kiện. Thu vào set **làm mất thông tin tần suất và vị trí lặp**.

Nếu cần **tần suất** mỗi ID, dùng một phép tổng hợp khác, ví dụ:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = events.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

// O-1 -> 2; O-2 -> 1; O-3 -> 1.
```

Đây là ví dụ cho thấy **chọn đúng mô hình kết quả** quan trọng hơn chọn collector ngắn nhất.

**Không dùng Set khi bản ghi trùng là dữ kiện cần thiết** như số lần retry, số lần mua, nhật ký hoạt động hoặc thứ tự audit.

## 12. Encounter order, thứ tự duyệt và thứ tự sắp xếp

Ba khái niệm khác nhau:

- **Encounter order:** thứ tự phần tử được nguồn Stream và chuỗi thao tác trung gian quy định.
- **Iteration order:** thứ tự bạn nhìn thấy khi **duyệt collection kết quả**.
- **Sorted order:** thứ tự được xác định bằng natural ordering hoặc comparator.

Ví dụ:

```java
List<String> source =
    Arrays.asList("C", "A", "B", "A");
```

Các kết quả:

```java
List<String> list = source.stream()
    .collect(Collectors.toList());
// [C, A, B, A]

LinkedHashSet<String> insertionOrdered =
    source.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
// [C, A, B]

TreeSet<String> sortedSet =
    source.stream()
        .collect(Collectors.toCollection(TreeSet::new));
// [A, B, C]
```

**Quan trọng:** khi collect từ một nguồn như `HashSet.stream()` vốn không có encounter order bảo đảm, `LinkedHashSet` giữ **thứ tự nhận các phần tử từ nguồn**, nhưng thứ tự ấy có thể không được xác định như một `List` đầu vào.

### `unordered()` không phải câu lệnh “sắp xếp ngẫu nhiên”

```java
source.stream()
    .unordered()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`unordered()` **gỡ bỏ ràng buộc encounter order** trong pipeline; nó không yêu cầu xáo trộn dữ liệu một cách ngẫu nhiên. Khi bỏ ràng buộc ấy, không nên suy rằng kết quả `LinkedHashSet` sẽ luôn phản ánh thứ tự của `source`.

**Thực hành:** nếu tính xác định của thứ tự là một yêu cầu của nghiệp vụ, dùng nguồn có thứ tự và **không tự bỏ encounter order**; nếu cần thứ tự theo khóa, dùng một comparator rõ ràng.

## 13. `equals`, `hashCode` và tính bất biến khi thu vào Set

Với `HashSet`, `LinkedHashSet`, và các tập hợp dựa trên băm, tính duy nhất thông thường sử dụng `equals` và `hashCode`. Khi tự định nghĩa object miền, cần làm đúng hợp đồng.

```java
import java.util.Objects;

final class UserKey {
    private final String id;

    UserKey(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof UserKey)) return false;
        UserKey other = (UserKey) value;
        return Objects.equals(id, other.id);
    }

    @Override
    public int hashCode() {
        return Objects.hash(id);
    }
}
```

Giả sử `UserKey` không đổi sau khi tạo. Khi collect:

```java
Set<UserKey> unique = users.stream()
    .map(User::key)
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`users` và `User` là những dữ liệu/kiểu giả định trong hệ thống. Kết quả có một khóa duy nhất cho mỗi `id` theo `UserKey.equals`.

### Vì sao trường mutable là nguy hiểm?

Giả sử `hashCode` được tính từ `id` nhưng `id` có setter. Nếu thêm object vào `HashSet` rồi đổi `id`, hash code của nó cũng đổi; tập có thể **không còn tìm ra** object theo đường tra cứu bình thường, hoặc xuất hiện hành vi khó hiểu.

**Nguyên tắc:** dùng khóa bất biến cho set/map; nếu muốn sửa một thuộc tính ảnh hưởng equality, thường cần **xóa và thêm lại** theo chính sách dữ liệu phù hợp, không sửa khóa đã được đặt trong tập.

### Không nhầm bằng nhau với cùng tham chiếu

Hai object khác tham chiếu vẫn có thể bằng nhau:

```java
UserKey a = new UserKey("U-1");
UserKey b = new UserKey("U-1");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
```

Trong một set theo `equals`, hai giá trị ấy sẽ được coi là trùng. Nếu dùng class không override `equals` phù hợp, kết quả có thể khác dù người đọc thấy các field giống nhau.

## 14. `toCollection` không tạo một collection “bất biến” chỉ vì pipeline trông thuần

`collect` là một **phép tích lũy có trạng thái**, thường dùng collection mutable làm **bộ đệm nội bộ**. Điều đó **không mâu thuẫn** với phong cách hàm nếu việc thay đổi bị **cô lập**, không lộ dữ liệu chia sẻ ngoài và hàm biến đổi nguồn thuần.

```java
List<Integer> source = Arrays.asList(1, 2, 3);

ArrayList<Integer> result = source.stream()
    .map(n -> n * 2)
    .collect(Collectors.toCollection(ArrayList::new));

result.add(8); // Hợp lệ: ta cố ý chọn ArrayList mutable.
```

Việc tạo một collection mới không có nghĩa source đã bị sửa:

```java
System.out.println(source); // [1, 2, 3]
```

Nhưng cần phân biệt **ba cấp độ bất biến**:

1. Không sửa trực tiếp collection nguồn trong lúc stream chạy.
2. Collection kết quả có/không cho phép các thao tác sửa cấu trúc (`add`, `remove`).
3. **Phần tử bên trong** collection kết quả có thể là object mutable và được chia sẻ với nguồn.

Một list không sửa được ở cấp cấu trúc **không tự tạo bản sao sâu** hay biến mọi object phần tử thành immutable.

### Không dùng supplier trả collection không hỗ trợ thêm

```java
// SAI cho luồng có phần tử:
// Collectors.toCollection(Collections::emptyList)
```

`Collections.emptyList()` trả list rỗng không sửa được. Collector cần thêm phần tử vào container; nó có thể ném `UnsupportedOperationException`.

Nếu cần kết quả cuối không sửa được, **tích lũy vào container thích hợp** rồi chọn bước kết thúc hoặc API tạo collection không sửa được.

## 15. `Collectors.toList()`, `Stream.toList()` và các cách không sửa được

Tên dễ nhầm nhất là `toList`. Có ít nhất ba API cần phân biệt theo **phiên bản và bảo đảm**.

### Java 8+: `Collectors.toList()`

```java
List<String> result = stream.collect(
    Collectors.toList()
);
```

- Có từ Java 8.
- Trả `List<T>`.
- Không cam kết implementation/mutability/serializability/thread-safety.
- Không đồng nghĩa luôn là `ArrayList`.

### Java 10+: `Collectors.toUnmodifiableList()`

```java
List<String> result = stream.collect(
    Collectors.toUnmodifiableList()
);
```

- Trả list **không cho sửa cấu trúc**.
- **Không chấp nhận phần tử `null`**; việc thu có thể ném `NullPointerException`.
- Tính bất biến ở đây là **của collection**, không làm các phần tử mutable trở thành immutable.

### Java 16+: `Stream.toList()`

```java
List<String> result = stream.toList();
```

- Là phương thức trực tiếp trên Stream, không phải `Collectors.toList()`.
- Trả List **unmodifiable**.
- Không cam kết loại implementation cụ thể.
- Với stream đối tượng, nó **có thể chứa phần tử `null`**, khác với `Collectors.toUnmodifiableList()`.

Ví dụ sự khác biệt về null trên Java 16+:

```java
import java.util.stream.Stream;

List<String> values = Stream.of("A", null, "B")
    .toList();

// values có ba phần tử; values.get(1) == null.
```

Nhưng:

```java
// Ném NullPointerException khi collect:
// Stream.of("A", null, "B")
//     .collect(Collectors.toUnmodifiableList());
```

**Đừng dùng `Stream.toList()` nếu dự án phải chạy trên Java 8.** Với Java 8, muốn một list do mình sở hữu rồi cung cấp giao diện không cho sửa, có thể kết hợp `toCollection(ArrayList::new)` với `Collections.unmodifiableList(...)` theo quy tắc đã xét ở phần tiếp theo.

## 16. Unmodifiable view và bản sao: hai điều khác nhau

Java cung cấp wrapper không cho sửa cấu trúc qua wrapper:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("A");

List<String> readOnlyView =
    Collections.unmodifiableList(mutable);

mutable.add("B");

System.out.println(readOnlyView); // [A, B]
```

`readOnlyView` **không cho sửa thông qua chính view**, nhưng nó phản ánh thay đổi của collection nguồn. Nó **không phải snapshot độc lập**.

Nếu cần bản sao có cấu trúc tách khỏi nguồn, có thể làm:

```java
List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(mutable)
);

mutable.add("C");

System.out.println(snapshot); // [A, B]
```

Ở đây `snapshot` giữ bản sao của **cấu trúc danh sách**, nhưng các object phần tử mutable vẫn có thể được chia sẻ.

### Java 10+: `List.copyOf`

```java
List<String> copied = List.copyOf(mutable);
```

- Tạo một list không sửa được, với nội dung của collection nguồn tại thời điểm gọi.
- Từ chối phần tử `null`.
- Có thể **tái sử dụng** đối tượng đầu vào nếu nó đã là một collection không sửa được thích hợp; không nên dựa vào identity.
- Không sao chép sâu phần tử.

### Nếu cần một `Set` không sửa được

Từ Java 10:

```java
Set<String> values = stream.collect(
    Collectors.toUnmodifiableSet()
);
```

Collector này từ chối `null` và **không bảo đảm chọn đại diện nào** nếu các phần tử bằng nhau theo `equals` mà khác tham chiếu/chi tiết ngoài equality. Đừng dựa vào thứ tự duyệt hoặc khả năng sửa.

**Chọn API dựa trên hợp đồng đầu ra:** chỉ cần ngăn caller sửa, cần snapshot độc lập, cần chọn đại diện đầu, hay cần immutable sâu. Đây là những mục tiêu khác nhau.

## 17. `collect` gồm supplier, accumulator, combiner như thế nào?

Bên dưới các Collector quen thuộc là mô hình **tích lũy**. Với `Stream.collect(Supplier<R>, BiConsumer<R,T>, BiConsumer<R,R>)`, ta có thể tự định nghĩa cách thu dữ liệu.

```java
import java.util.ArrayList;
import java.util.Arrays;

class ThreeArguments {
    static void demo() {
        ArrayList<String> values =
            Arrays.asList("A", "B", "C").stream()
                .collect(
                    ArrayList::new, // supplier
                    ArrayList::add, // accumulator
                    ArrayList::addAll // combiner
                );

        System.out.println(values); // [A, B, C]
    }
}
```

Ba thành phần:

1. **Supplier:** tạo một kết quả tích lũy rỗng.
2. **Accumulator:** đưa một phần tử `T` vào kết quả tích lũy `R`.
3. **Combiner:** kết hợp **hai kết quả tích lũy** đã tạo từ các phần dữ liệu khác nhau.

Mô hình:

```mermaid
flowchart TD
    A["Nguồn Stream<T>"] --> B{"Có thể tách phần để xử lý?"}
    B --> C["Accumulator R1"]
    B --> D["Accumulator R2"]
    C --> E["Combiner: gộp R1 + R2"]
    D --> E
    E --> F["R kết quả"]
```

Với luồng tuần tự, implementation có thể chỉ cần một accumulator. Với luồng song song, collector có thể tạo nhiều accumulator **độc lập**, rồi kết hợp chúng.

### Tại sao combiner không được bỏ qua?

Sai:

```java
// SAI cho parallel reduction:
// stream.parallel().collect(
//     ArrayList::new,
//     ArrayList::add,
//     (left, right) -> {}
// );
```

Nếu có nhiều bộ tích lũy, combiner bỏ qua `right` làm mất dữ liệu. Một combiner đúng cho list kết hợp dữ liệu từ phải vào trái:

```java
(left, right) -> left.addAll(right)
```

Đây là `BiConsumer`, phép gọi `addAll` có thể trả `boolean` nhưng kết quả ấy bị bỏ trong ngữ cảnh callback có kiểu `void`; đoạn lambda trên hợp lệ theo quy tắc biểu thức Java.

### Không sửa collection ngoài khi chạy parallel

Tránh:

```java
List<String> shared = new ArrayList<>();

// Không an toàn khi xử lý song song:
// source.parallelStream().forEach(shared::add);
```

`ArrayList` không đồng bộ và các callback có thể chạy cùng lúc. Dùng `collect` để framework quản lý các kết quả tích lũy phù hợp thay vì cho nhiều luồng ghi vào một list bên ngoài.

## 18. `Collectors.toCollection` và `Collector.of` khác nhau ở đâu?

Khi kết quả đích **là một `Collection<T>`** cần tích lũy từng phần tử theo `add`, `toCollection` thường là lựa chọn đơn giản nhất:

```java
LinkedHashSet<String> result = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Nhưng không phải mọi kết quả đều là Collection. Đôi khi muốn thu vào một **bộ thống kê** hoặc **đối tượng tổng hợp riêng**.

Một collector tùy biến bằng `Collector.of`:

```java
import java.util.ArrayList;
import java.util.stream.Collector;

class CustomCollector {
    static <T> Collector<T, ?, ArrayList<T>> arrayListCollector() {
        return Collector.of(
            ArrayList::new,
            ArrayList::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            }
        );
    }
}
```

Khác biệt với `Stream.collect` ba tham số:

- `Collector.of(...)` tạo một **giá trị Collector** có thể truyền, tái sử dụng và kết hợp với những collector khác.
- Combiner trong `Collector.of` là một **`BinaryOperator<A>`**, trả về **kết quả kết hợp**.
- Với `collect(supplier, accumulator, combiner)` ba tham số, combiner là **`BiConsumer<R,R>`**, trả `void`.
- Khi cần bước **finisher** đổi bộ tích lũy nội bộ sang kiểu kết quả khác, `Collector.of` có overload phù hợp.

**Không tự gắn `Collector.Characteristics.CONCURRENT`** cho một collector sử dụng `ArrayList` hoặc `HashSet` không thread-safe chỉ vì muốn chạy nhanh. `CONCURRENT` mang ý nghĩa collector hỗ trợ nhiều luồng tích lũy đồng thời vào **cùng một container** theo hợp đồng cụ thể; việc xử lý song song có nhiều container riêng là vấn đề khác.

## 19. Thu thập song song: vì sao supplier phải độc lập?

Với nguồn lớn, có thể cân nhắc:

```java
List<Integer> result = source.parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toCollection(ArrayList::new));
```

`source` ở đây là một `Collection<Integer>` có phần tử phù hợp và chưa được sửa trong lúc duyệt.

**Điều quan trọng:** `ArrayList` không phải collection thread-safe, nhưng collector **không-concurrent** vẫn có thể dùng trong parallel reduction. Framework có thể tích lũy vào **những list riêng** trên từng phần dữ liệu, rồi gộp chúng bằng combiner. Không có yêu cầu “mọi container dùng trong parallel collector phải thread-safe”.

Ngược lại:

```java
ArrayList<Integer> shared = new ArrayList<>();

// Không đáp ứng yêu cầu supplier độc lập:
// source.parallelStream().collect(
//     Collectors.toCollection(() -> shared)
// );
```

Có thể gây ghi đồng thời vào cùng list, trộn kết quả của nhiều nhánh hoặc kết quả của nhiều lời gọi.

### Có luôn nhanh hơn tuần tự?

Không. Parallelism có chi phí:

- Tách nguồn và tạo nhiều accumulator.
- Phối hợp và gộp các kết quả.
- Cấp phát collection, bộ nhớ trung gian và áp lực GC.
- Giữ encounter order nếu kết quả yêu cầu.
- Rủi ro cạnh tranh tài nguyên khi mapper hoặc accumulator có hiệu ứng.

Với vài trăm phần tử, stream tuần tự thường dễ hiểu và có thể hiệu quả hơn. Với khối lượng lớn và phép tính độc lập tốn CPU, parallel có thể có lợi; cần đo với workload thật.

**Một collector có thể được dùng trên parallel stream không đồng nghĩa collector có đặc tính `CONCURRENT`.** Đây là hai câu hỏi khác nhau.

## 20. Tính kết hợp và luật của phép thu thập

Để collector hoạt động nhất quán giữa tuần tự và song song, việc tích lũy và kết hợp phải tuân các điều kiện tương đương phù hợp.

Hình dung một danh sách các phần tử chia làm ba phần:

```text
X = [a, b]
Y = [c]
Z = [d, e]
```

Ta mong việc ghép theo hai cách:

```text
combine(combine(X, Y), Z)
combine(X, combine(Y, Z))
```

cho **kết quả tương đương theo ngữ nghĩa collector**. Đó là lý do hàm kết hợp cần có tính **kết hợp** (*associative*) phù hợp.

Với List, phép nối giữ thứ tự có tính kết hợp:

\[
(X \mathbin{+\!\!+} Y)\mathbin{+\!\!+} Z
=
X\mathbin{+\!\!+}(Y\mathbin{+\!\!+}Z)
\]

trong đó `++` là phép nối danh sách, không phải toán tử Java.

Một phép trừ số học tùy tiện không phải combiner đúng cho nhiều phép tổng hợp:

```java
// Với các bộ đếm, kiểu kết hợp sau thường sai:
// (left, right) -> left - right
```

Ví dụ `(10 - 3) - 2 = 5`, trong khi `10 - (3 - 2) = 9`. Kết quả có thể khác theo cách chia nhóm, gây khó tái lập giữa tuần tự và song song.

### Không chỉ có luật kết hợp

Một Collector còn cần:

- Supplier tạo **đối tượng trung lập/rỗng** thích hợp.
- Accumulator và combiner **tương thích** về cách diễn giải dữ liệu.
- Kết quả cuối phản ánh các phần tử của nguồn **không mất hoặc nhân đôi** ngoài chính sách chủ đích.
- Nếu có `finisher`, nó chuyển trạng thái tích lũy sang kết quả cuối đúng hợp đồng.
- Khi dùng với ordered stream, những collector không phải `UNORDERED` cần tôn trọng ngữ nghĩa thứ tự tương ứng.

Các luật này là một phần thực tiễn của **hợp thành và suy luận kiểu FP**, dù phép tích lũy thường dùng mutation **được kiểm soát** bên trong Collector.

## 21. Trường hợp biên: `null`, nguồn rỗng, dữ liệu mutable

### 21.1. Nguồn rỗng

```java
import java.util.Collections;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.stream.Collectors;

ArrayList<String> list = Collections.<String>emptyList()
    .stream()
    .collect(Collectors.toCollection(ArrayList::new));

LinkedHashSet<String> set = Collections.<String>emptyList()
    .stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

// list.isEmpty() == true
// set.isEmpty() == true
```

Supplier vẫn phải tạo **một kết quả tích lũy hợp lệ**, ngay cả khi không có phần tử để thêm.

### 21.2. `null` không có một chính sách chung

Các collection khác nhau có quy tắc khác nhau:

- `ArrayList` chấp nhận `null`.
- `HashSet` và `LinkedHashSet` chấp nhận một `null` theo hợp đồng implementation.
- `ArrayDeque`, `PriorityQueue` không chấp nhận `null`.
- `TreeSet` natural ordering không có xử lý null mặc định thích hợp trong ví dụ.
- `Collectors.toUnmodifiableList`/`toUnmodifiableSet` **từ chối null**.
- `Stream.toList()` Java 16+ có thể giữ `null`.

Ví dụ:

```java
List<String> source = Arrays.asList("A", null, "B");

ArrayList<String> withNull = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));

// withNull: [A, null, B].
```

Nhưng:

```java
// Ném NullPointerException khi cố thêm null:
// source.stream()
//     .collect(Collectors.toCollection(ArrayDeque::new));
```

**Chọn một chính sách rõ ràng:** bỏ null bằng `filter(Objects::nonNull)`, biến null thành một kiểu vắng mặt (`Optional`), hoặc từ chối dữ liệu đầu vào. Không nên ngầm để collection đích quyết định thay quy tắc nghiệp vụ mà không giải thích.

### 21.3. Dữ liệu mutable và non-interference

Với Stream, nguồn không nên bị **sửa cấu trúc bất ngờ** trong lúc pipeline đang được thực thi. Những callback như `map`, `filter`, `sorted` comparator cần tránh sửa collection nguồn hoặc các trạng thái chia sẻ liên quan.

Có thể gặp `ConcurrentModificationException` hoặc hành vi khó đoán nếu một collection nguồn bị sửa trong lúc stream duyệt; nhưng exception không phải cơ chế bảo vệ được bảo đảm trong mọi trường hợp. Hãy tách thời điểm thay đổi dữ liệu khỏi thời điểm xử lý hoặc dùng snapshot theo nhu cầu nhất quán.

## 22. Chi phí bộ nhớ, thời gian và lựa chọn bộ chứa

Giả sử sau các bước `map`/`filter`, có `n` phần tử đi vào Collector, trong đó `u` phần tử phân biệt theo quan hệ trùng của bộ chứa.

| Collection | Chi phí thêm thường gặp | Bộ nhớ giữ phần tử | Tính chất |
| --- | --- | --- | --- |
| `ArrayList` | `O(1)` trung bình khấu hao mỗi `add` | `O(n)` | Giữ trùng, duyệt theo thứ tự |
| `LinkedList` | `O(1)` khi thêm cuối | `O(n)` kèm overhead node | Giữ trùng, không phù hợp truy cập chỉ số ngẫu nhiên |
| `HashSet` | Kỳ vọng `O(1)` mỗi `add` | `O(u)` | Loại trùng theo hash/equality, unordered |
| `LinkedHashSet` | Kỳ vọng `O(1)` mỗi `add` | `O(u)` + liên kết thứ tự | Loại trùng và giữ thứ tự chèn |
| `TreeSet` | `O(log u)` mỗi `add` | `O(u)` | Sắp xếp và trùng theo comparator |
| `ArrayDeque` | Thường `O(1)` khấu hao khi thêm cuối | `O(n)` | Hàng đợi hai đầu, cho phép trùng |
| `PriorityQueue` | Thường `O(log n)` mỗi lần thêm | `O(n)` | Lấy phần tử ưu tiên bằng `poll`, iteration không được sắp |

Đây là **mức độ điển hình**, không phải bảo đảm cứng cho mọi dữ liệu/hệ điều hành/phiên bản JDK. Chi phí còn phụ thuộc hash code, comparator, kích thước phần tử, nguồn song song và cách trình biên dịch JIT tối ưu.

### Lọc trước để giảm lượng thu thập

```java
ArrayList<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.toCollection(ArrayList::new));
```

Ở đây `Order` và `isPaid` là kiểu/phương thức nghiệp vụ giả định. Nếu bộ lọc thuần và hợp đồng cho phép, việc lọc trước giúp ít phần tử đi vào container, giảm lượng bộ nhớ cho kết quả.

### Đẩy việc xử lý vào nguồn dữ liệu khi thích hợp

Nếu dữ liệu nằm trong DB, một truy vấn có `WHERE`, `ORDER BY`, `DISTINCT`, `LIMIT` có thể tránh chuyển toàn bộ bản ghi qua ứng dụng. Nhưng **ngữ nghĩa SQL** về null, collation và loại trùng có thể khác Java `equals`/`Comparator`; phải xác nhận tính tương đương trước khi tối ưu.

**Không tối ưu chỉ bằng cách đổi `List` thành `Set`:** đổi collection có thể làm mất dữ liệu trùng và thay thứ tự, là thay đổi chức năng chứ không chỉ hiệu năng.

## 23. Ví dụ xuyên suốt: chọn nơi chứa kết quả sự kiện

Giả sử một ứng dụng có các mã sự kiện xuất hiện theo thời gian:

```java
import java.util.Arrays;
import java.util.List;

List<String> eventIds =
    Arrays.asList("E-3", "E-1", "E-3", "E-2");
```

Ta cần ba loại đầu ra cho ba nhu cầu khác nhau.

### A. Ghi lại mọi sự kiện theo thứ tự

```java
ArrayList<String> auditEvents = eventIds.stream()
    .collect(Collectors.toCollection(ArrayList::new));

// [E-3, E-1, E-3, E-2]
```

Dùng List vì **số lần xuất hiện và thứ tự** đều có ý nghĩa.

### B. Hiển thị mã sự kiện duy nhất theo thứ tự gặp

```java
LinkedHashSet<String> firstSeenIds = eventIds.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));

// [E-3, E-1, E-2]
```

Dùng `LinkedHashSet` vì muốn **không trùng** nhưng vẫn theo thứ tự xuất hiện đầu.

### C. Xuất danh sách mã sự kiện duy nhất theo thứ tự chữ cái

```java
TreeSet<String> sortedIds = eventIds.stream()
    .collect(Collectors.toCollection(TreeSet::new));

// [E-1, E-2, E-3]
```

Dùng `TreeSet` vì muốn **tập không trùng** và **thứ tự sắp xếp**.

### Thử biểu diễn bằng sơ đồ

```mermaid
flowchart TD
    A["Input [E-3,E-1,E-3,E-2]"] --> B["toCollection(ArrayList::new)"]
    A --> C["toCollection(LinkedHashSet::new)"]
    A --> D["toCollection(TreeSet::new)"]
    B --> E["[E-3,E-1,E-3,E-2]"]
    C --> F["[E-3,E-1,E-2]"]
    D --> G["[E-1,E-2,E-3]"]
```

**Bài học thiết kế:** lựa chọn container là một phần **mô hình hóa đầu ra nghiệp vụ**. Trước khi chọn Collector, cần trả lời xem hệ thống cần **mọi sự kiện**, **những ID duy nhất theo thứ tự ghi nhận**, hay **danh mục ID có thứ tự để tra cứu**.

Nếu dùng `Collectors.toSet()` ở cả B và C, bạn đã đánh mất những bảo đảm thứ tự mà hai use case yêu cầu.

## 24. Cách kiểm thử Collector mà không phụ thuộc implementation tình cờ

Một bài test tốt kiểm tra **hợp đồng thực sự** thay vì ngẫu nhiên đúng trên một JDK.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

class CollectorTests {
    static void demo() {
        java.util.List<String> source =
            Arrays.asList("B", "A", "B", "C");

        ArrayList<String> list = source.stream()
            .collect(Collectors.toCollection(ArrayList::new));

        if (!list.equals(Arrays.asList("B", "A", "B", "C"))) {
            throw new AssertionError("List preserves duplicates");
        }

        LinkedHashSet<String> ordered = source.stream()
            .collect(Collectors.toCollection(LinkedHashSet::new));

        if (!new ArrayList<>(ordered)
                .equals(Arrays.asList("B", "A", "C"))) {
            throw new AssertionError("Insertion order lost");
        }

        TreeSet<String> sorted = source.stream()
            .collect(Collectors.toCollection(TreeSet::new));

        if (!new ArrayList<>(sorted)
                .equals(Arrays.asList("A", "B", "C"))) {
            throw new AssertionError("Sorted order incorrect");
        }

        Set<String> unspecifiedSet = source.stream()
            .collect(Collectors.toSet());

        if (!unspecifiedSet.equals(
                new java.util.HashSet<>(Arrays.asList("A", "B", "C"))
            )) {
            throw new AssertionError("Unexpected set members");
        }
    }
}
```

Điều quan trọng: với `Collectors.toSet()`, test dùng **`Set.equals` và quan hệ thành viên**, **không** cố so sánh thứ tự duyệt với một mảng cố định.

### Test nguồn rỗng

```java
ArrayList<String> empty = java.util.stream.Stream
    .<String>empty()
    .collect(Collectors.toCollection(ArrayList::new));

if (!empty.isEmpty()) {
    throw new AssertionError("Expected an empty collection");
}
```

### Test comparator không nhất quán `equals`

```java
TreeSet<String> caseInsensitive = Arrays.asList(
    "Java", "java", "Kotlin"
).stream().collect(Collectors.toCollection(
    () -> new TreeSet<>(String.CASE_INSENSITIVE_ORDER)
));

if (caseInsensitive.size() != 2) {
    throw new AssertionError("Comparator uniqueness incorrect");
}
```

Phân biệt **kiểm thử ví dụ** với **chứng minh tổng quát**: một tập dữ liệu nhỏ không đảm bảo comparator của bạn có tính bắc cầu, hoặc một custom Collector có kết hợp đúng trên mọi cách phân hoạch song song. Với collector tùy biến, cần thêm property-based tests, test parallel và kiểm tra contract.

## 25. Những nhầm lẫn thường gặp

| Nhận định | Điều cần hiểu đúng |
| --- | --- |
| “`Collectors.toList()` luôn trả `ArrayList`.” | Không có bảo đảm về implementation cụ thể. |
| “`Collectors.toList()` luôn trả list có thể sửa.” | Không có bảo đảm về mutability. |
| “`Collectors.toSet()` giữ thứ tự phần tử đầu.” | Không có bảo đảm thứ tự duyệt hoặc implementation. |
| “Set luôn sắp xếp.” | `HashSet` không hứa thứ tự; `TreeSet` sắp theo comparator/natural order. |
| “`LinkedHashSet` giữ cả phần tử trùng.” | Không; nó là set, chỉ giữ một đại diện mỗi nhóm bằng nhau. |
| “`TreeSet` dùng `hashCode` để loại trùng.” | Không. Nó dùng comparator/natural ordering (`compare == 0`). |
| “`distinct` và `TreeSet` có cùng quan hệ trùng.” | Không nhất thiết: `distinct` dựa `equals`, `TreeSet` dựa comparator. |
| “`toCollection` nhận một collection đã có.” | Nó nhận supplier **tạo collection mới, rỗng**. |
| “Có thể trả một biến `shared` từ supplier để giảm cấp phát.” | Vi phạm yêu cầu supplier độc lập; dễ sai với parallel/reuse. |
| “Dùng `ArrayList` trong parallel collector là sai.” | Không mặc định; collector không-concurrent có thể dùng các accumulator riêng. |
| “`CONCURRENT` chỉ là bật chế độ song song.” | Không. Nó yêu cầu đặc tính tích lũy đồng thời trong cùng accumulator. |
| “`ArrayDeque` có thể chứa null giống ArrayList.” | Không; ArrayDeque từ chối null. |
| “Duyệt `PriorityQueue` luôn ra thứ tự ưu tiên.” | Không; `poll()` mới cho phần tử theo ưu tiên. |
| “Một unmodifiable list là deep immutable.” | Không. Các phần tử object có thể vẫn mutable. |
| “`Collections.unmodifiableList` luôn chụp snapshot.” | Không; đó là view phản ánh thay đổi của list nền. |
| “`Stream.toList()` có từ Java 8.” | Không. Có từ Java 16. |
| “`Collectors.toUnmodifiableList()` nhận null.” | Không. Nó từ chối null. |
| “Thêm `forEach` vào shared list là cách collect song song đơn giản.” | Không an toàn khi nhiều thread ghi vào mutable list. |
| “Đổi List sang Set chỉ là tối ưu tốc độ.” | Có thể làm mất trùng lặp và thay nghĩa nghiệp vụ. |

## 26. Bài tập tự kiểm tra và lời giải

### Bài 1. List hay Set?

Nguồn `["A","B","A"]`. Cần giữ **mọi lần xuất hiện** để đếm sự kiện.

**Đáp án:** Dùng `collect(Collectors.toList())` hoặc `toCollection(ArrayList::new)` nếu cần loại `ArrayList` cụ thể. Kết quả giữ ba phần tử.

### Bài 2. Vì sao không ép `toList` sang `ArrayList`?

```java
ArrayList<String> result =
    (ArrayList<String>) source.stream()
        .collect(Collectors.toList());
```

**Đáp án:** `toList` không cam kết implementation; cast có thể thất bại ở runtime hoặc phụ thuộc JDK. Dùng `toCollection(ArrayList::new)` để yêu cầu cụ thể.

### Bài 3. Giữ không trùng nhưng theo thứ tự chèn

Nguồn `["B","A","B","C"]`. Cần set duyệt thành `["B","A","C"]`.

**Đáp án:**

```java
LinkedHashSet<String> result = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Điều kiện là nguồn có encounter order như `List`.

### Bài 4. Chọn thứ tự tự nhiên

Có Stream số nguyên `[8,3,8,1]`. Muốn tập duy nhất được sắp tăng.

**Đáp án:**

```java
TreeSet<Integer> result = source.stream()
    .collect(Collectors.toCollection(TreeSet::new));

// [1, 3, 8]
```

### Bài 5. So sánh không phân biệt hoa/thường

`"Java"` và `"java"` nên được xem như một khóa duy nhất. `Collectors.toSet()` có đủ không?

**Đáp án:** Không, vì `String.equals` phân biệt hoa/thường. Có thể dùng `toCollection(() -> new TreeSet<>(String.CASE_INSENSITIVE_ORDER))` nếu cần một set có thứ tự phù hợp chính sách. Nếu cần giữ mọi bản ghi kèm dữ liệu gốc, phải xác định cách chọn đại diện.

### Bài 6. `ArrayDeque` có cho phép null?

```java
Stream.of("A", null, "B")
    .collect(Collectors.toCollection(ArrayDeque::new));
```

**Đáp án:** Không; việc thêm `null` vào `ArrayDeque` sẽ ném `NullPointerException`. Cần lọc, chuyển đổi hoặc từ chối null trước, theo hợp đồng nghiệp vụ.

### Bài 7. Supplier sai ở đâu?

```java
ArrayList<String> target = new ArrayList<>();

Collector<String, ?, ArrayList<String>> collector =
    Collectors.toCollection(() -> target);
```

**Đáp án:** Supplier luôn trả cùng `target` thay vì collection mới, rỗng; có thể gây lẫn dữ liệu và lỗi trong parallel reduction hoặc khi tái sử dụng collector. Dùng `ArrayList::new`.

### Bài 8. `toList` nào không sửa được?

Chọn một cách thu list không sửa được trên Java 16+, và nói khác gì với Java 8.

**Đáp án:**

```java
List<String> result = source.stream().toList();
```

`Stream.toList()` có từ Java 16, không cho sửa. Trên Java 8 không có method này; có thể dùng bản sao và `Collections.unmodifiableList` khi cần.

### Bài 9. Lỗi trong combiner

Cho:

```java
stream.parallel().collect(
    ArrayList::new,
    ArrayList::add,
    (left, right) -> {}
);
```

**Đáp án:** `right` bị bỏ, nên dữ liệu của các nhánh song song có thể mất. Combiner phải hợp nhất hai kết quả, ví dụ `(left,right) -> left.addAll(right)`.

### Bài 10. `PriorityQueue` khác `TreeSet`

Cùng dữ liệu `[3,1,3,2]`, cần lần lượt lấy **1,2,3,3** bằng `poll`. Chọn container nào?

**Đáp án:** `PriorityQueue`, vì cho phép trùng và `poll()` theo thứ tự ưu tiên. `TreeSet` chỉ giữ `[1,2,3]`; không đúng nếu phải giữ hai lần xuất hiện của `3`. Không dựa vào thứ tự iterator của `PriorityQueue`.

### Bài 11. View và snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);

source.add("B");
```

**Đáp án:** `view` bây giờ quan sát được `[A,B]`. Muốn snapshot tách khỏi cấu trúc nguồn, có thể dùng `Collections.unmodifiableList(new ArrayList<>(source))` tại thời điểm cần chụp.

### Bài 12. Chọn API cho một chức năng cụ thể

Ứng dụng cần ba kết quả từ luồng ID đơn hàng: (a) tất cả các lần xuất hiện, (b) mỗi ID chỉ một lần theo thứ tự đầu tiên, (c) các ID duy nhất sắp tăng.

**Đáp án:** (a) List qua `toList` hoặc `toCollection(ArrayList::new)`; (b) `LinkedHashSet` qua `toCollection`; (c) `TreeSet` qua `toCollection`. Ba nhu cầu có **ngữ nghĩa đầu ra khác nhau**, không nên buộc vào một `toSet`.

## 27. Checklist khi chọn Collector

1. **Cần giữ trùng không?** Nếu có, ưu tiên `List` hoặc queue; nếu không, xác định quan hệ trùng của `Set`.
2. **Thứ tự nào có ý nghĩa?** Encounter order, insertion order, comparator order hay không quan tâm thứ tự?
3. **Kiểu kết quả có cần cụ thể không?** `List`/`Set` interface đủ hay phải là `ArrayList`, `LinkedHashSet`, `TreeSet`?
4. **Có cần chỉnh sửa kết quả không?** Chọn `toCollection` với loại mutable cụ thể hoặc API unmodifiable đúng phiên bản.
5. **Dữ liệu có `null` không?** Container đích và collector có chấp nhận null, hay cần xử lý trước?
6. **Khóa trùng được định nghĩa ở đâu?** `equals`/`hashCode` hay `Comparator`? Có nhất quán với nghiệp vụ không?
7. **Element có thể mutate không?** Thu một collection mới không bảo đảm immutable sâu.
8. **Supplier tạo bộ chứa như thế nào?** Có tạo **mới, rỗng, độc lập** mỗi lần gọi không?
9. **Có chạy song song không?** Accumulator/combiner có đúng contract? Có shared state hoặc side effect không?
10. **Có phải một collection chuẩn không?** Nếu không, dùng `Collector.of` hoặc `collect` ba tham số.
11. **Chi phí bộ nhớ có chấp nhận được không?** Muốn giữ `n` phần tử sẽ cần bộ nhớ; có thể lọc/giới hạn dữ liệu trước không?
12. **Kết quả cần serialize hay truyền qua API?** API `toList`/`toSet` không cam kết serializability; chọn kiểu và codec phù hợp.
13. **Có dựa vào thứ tự không được bảo đảm không?** Đặc biệt với `toSet`, `HashSet` và unordered stream.
14. **Phiên bản Java là gì?** `Stream.toList` Java 16+, `toUnmodifiable...` Java 10+, các API nền có từ Java 8.
15. **Test đang xác nhận điều gì?** Kiểm tra contract như thứ tự, uniqueness, mutability theo API; không kiểm tra implementation ngẫu nhiên.

**Kết luận:** `Collectors.toList()` và `Collectors.toSet()` là hai cách nhanh để đưa Stream vào **kiểu kết quả theo giao diện**, nhưng chúng cố ý **không bảo đảm nhiều chi tiết implementation**. Khi nghiệp vụ cần một cấu trúc cụ thể — `ArrayList` có thể sửa, `LinkedHashSet` giữ thứ tự lần gặp, `TreeSet` theo comparator hoặc `ArrayDeque` làm hàng đợi — `Collectors.toCollection(supplier)` giúp biểu đạt đúng ý định. Trong mô hình lập trình hàm, Collector cho phép **cô lập trạng thái tích lũy** trong một ranh giới rõ ràng; còn tính đúng, thứ tự, khả năng sửa và hiệu năng vẫn phụ thuộc **hợp đồng bộ chứa và cách ghép các kết quả**. Hãy chọn collection dựa trên dữ liệu cần bảo toàn, không chỉ vì một phương thức có tên ngắn hơn.
