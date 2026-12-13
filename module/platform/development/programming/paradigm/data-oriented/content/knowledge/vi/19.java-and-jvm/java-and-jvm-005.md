# So sánh vòng lặp trực tiếp, Iterator và Stream theo khối lượng công việc

Trong **DATA_ORIENTED_PROGRAMMING**, cùng một phép xử lý dữ liệu có thể được viết bằng vòng `for` trực tiếp, bằng `Iterator` hoặc bằng **Java Stream API**. Chúng đều có thể tạo ra kết quả đúng, nhưng khác nhau về cách thể hiện ý định, khả năng dừng sớm, số lớp trừu tượng, cách duyệt cấu trúc dữ liệu và mức công việc mà JVM có thể tối ưu. Khi khối lượng xử lý tăng, khác biệt về **bố trí dữ liệu trong bộ nhớ**, **boxing/unboxing**, số lượng đối tượng, tính cục bộ và việc chạy song song đôi khi còn quan trọng hơn lựa chọn cú pháp vòng lặp.

Bài thuộc chương **Java và JVM**, trong module **DATA_ORIENTED_PROGRAMMING**: học cách biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi mô hình dữ liệu và cân nhắc cache, ECS, batch, SIMD trên cơ sở phép đo. Câu hỏi trọng tâm không phải “Stream hay for nhanh nhất?”, mà là **“với tập dữ liệu, phép toán và mục tiêu bảo trì cụ thể, cách duyệt nào phù hợp nhất?”**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **vòng lặp theo chỉ số**, vòng `for-each`, `Iterator<T>`, `PrimitiveIterator`, `Stream<T>` và các stream nguyên thủy như `IntStream`.
- So sánh chúng theo khối lượng công việc: tập nhỏ, tập lớn, quét tuần tự, dừng sớm, biến đổi nhiều bước, ghi/xóa trong lúc duyệt và tác vụ CPU-bound.
- Giải thích vì sao `int[]`, `ArrayList<Integer>` và `LinkedList<Integer>` có đặc điểm bộ nhớ và chi phí truy cập khác nhau.
- Viết chương trình Java 17 hoàn chỉnh tính cùng một kết quả bằng các cách duyệt, có cùng hợp đồng đầu vào và quy tắc số học.
- Nhận diện **boxing**, `mapToLong`, tính lười của Stream, intermediate/terminal operations, khả năng phân tách của `Spliterator` và các lỗi khi dùng `parallelStream`.
- Phân biệt những điều JVM **có thể** tối ưu nhờ inlining/JIT/escape analysis với những điều **không được bảo đảm** về SIMD hay thời gian chạy.
- Thiết kế benchmark JMH có đối chứng công bằng, đo cả cấp phát, GC và chi phí chuyển dạng dữ liệu.

## 2. Trước khi chọn cú pháp: xác định công việc

Giả sử hệ thống cần xử lý các giá trị cảm biến đã được giải mã thành số nguyên. Quy tắc nghiệp vụ đơn giản:

> Duyệt mọi giá trị, chỉ lấy giá trị **không âm**, cộng thành tổng kiểu `long`, không thay đổi dữ liệu đầu vào.

Với `[4, -1, 7, 0, -3, 12]`, kết quả là `23L`. Dù triển khai dưới dạng nào, ta cần giữ nguyên hợp đồng:

1. Mỗi phần tử hợp lệ được xét đúng một lần.
2. Số âm bị bỏ qua; số `0` được chấp nhận.
3. Trả `long` để tránh tràn `int` khi cộng nhiều giá trị `int`.
4. Không sửa mảng hoặc collection nguồn.
5. Đầu vào `null` bị từ chối. Với danh sách kiểu `Integer`, hợp đồng thêm rằng **phần tử không được `null`**.

Nếu thay mục tiêu bằng “tìm phần tử đầu tiên thỏa điều kiện”, “xóa phần tử trong khi duyệt”, “nhóm theo khóa” hoặc “cập nhật một triệu vị trí entity”, cấu trúc vòng xử lý tối ưu có thể thay đổi. Vì vậy, cần **đặt phép toán và đặc tính dữ liệu lên trước sở thích API**.

### Bảng nhìn nhanh

| Tiêu chí | Vòng `for` trực tiếp | `Iterator` / `for-each` | `Stream` tuần tự |
| --- | --- | --- | --- |
| Diễn đạt luồng điều khiển | Rõ cách đi từng phần tử, dễ `break`/`continue` | Tách cách duyệt khỏi cách lưu | Diễn đạt pipeline `filter/map/reduce` |
| Truy cập theo chỉ số | Thuận tiện cho array/`RandomAccess` list | Không cần chỉ số | Thường không biểu đạt index trực tiếp |
| Tạo kết quả mới | Tự kiểm soát buffer và lệnh ghi | Tự kiểm soát buffer và lệnh ghi | `map`, `collect`, `toList` tiện khi cần |
| Dừng sớm | `break`/`return` | `break`/`return` | `findFirst`, `anyMatch`, `limit` |
| Xóa an toàn khi duyệt | Phải cẩn thận với cấu trúc | `Iterator.remove()` nếu được hỗ trợ | Không nên thay đổi nguồn trong pipeline |
| Phần tử primitive | `int[]` thao tác trực tiếp | Collection generic thường dùng wrapper; có `PrimitiveIterator` | `IntStream`, `LongStream`, `DoubleStream` tránh boxing trong pipeline nguyên thủy |
| Tốc độ | Phụ thuộc dữ liệu, thao tác và JIT | Phụ thuộc iterator/collection | Phụ thuộc pipeline, source, JIT và collector |

Không có hàng nào trong bảng khẳng định một cột **luôn** nhanh nhất. Với những vòng tính đơn giản, cấu trúc thấp tầng giúp kiểm soát chi phí; với chuỗi biến đổi nhiều bước, API khai báo có thể dễ đọc và ít lỗi hơn. Độ rõ ràng và tốc độ cần được cân nhắc cùng nhau.

## 3. Vòng lặp trực tiếp: chủ động điều khiển chỉ số

Với mảng nguyên thủy, ta biết độ dài và cách truy cập phần tử:

```java
static long sumNonNegativeArray(int[] values) {
    java.util.Objects.requireNonNull(values, "values");
    long sum = 0L;
    for (int i = 0; i < values.length; i++) {
        int value = values[i];
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

Đặc điểm:

- `int[]` chứa **giá trị nguyên thủy** theo chỉ số trong payload của mảng; trên JVM thông dụng, dữ liệu phần tử được bố trí liên tiếp.
- Vòng `for` biểu diễn rõ thứ tự `0..length-1`, thuận tiện khi cần đọc các **cột đồng hàng** như `positionX[i]` và `velocityX[i]`.
- JIT **có thể** hoist kiểm tra độ dài, loại bớt range check, inline các phép nhỏ hoặc tự vector hóa những dạng vòng lặp phù hợp. Kết quả phụ thuộc phiên bản JVM, dữ liệu và điều kiện cụ thể.
- Khi nhiều trường hợp lỗi hoặc thao tác cập nhật tại chỗ xuất hiện, người viết phải tự bảo đảm hợp đồng về chỉ số, quyền ghi và trạng thái sau lỗi.

Vòng theo chỉ số trên **`ArrayList`** thường cũng hợp lý vì `get(i)` có chi phí `O(1)` theo mô hình truy cập. Nhưng không nên chuyển cùng cách viết sang mọi loại `List`.

## 4. `Iterator` và `for-each`: hợp đồng duyệt thay cho chỉ số

`Iterator<T>` biểu diễn một con trỏ duyệt logic qua các phần tử:

```java
static long sumNonNegativeIterator(java.util.List<Integer> values) {
    java.util.Objects.requireNonNull(values, "values");
    long sum = 0L;
    java.util.Iterator<Integer> it = values.iterator();
    while (it.hasNext()) {
        int value = it.next(); // unboxing từ Integer sang int
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

Vòng `for-each` thường ngắn hơn:

```java
static long sumNonNegativeForEach(java.util.List<Integer> values) {
    long sum = 0L;
    for (int value : values) {
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

Đối với **`Iterable`**, enhanced `for` được dịch theo ngữ nghĩa sử dụng iterator; đối với **array**, enhanced `for` dùng cách duyệt theo chỉ số. Vì vậy, hai vòng `for (int x : array)` và `for (Integer x : list)` **không có cùng chi phí dữ liệu**, dù cú pháp gần giống.

Ưu điểm của iterator:

- Không phụ thuộc collection cung cấp `get(i)` hay không.
- Phù hợp cho `LinkedList`, cấu trúc cây, kết quả truy vấn hoặc các loại collection có cơ chế duyệt riêng.
- Một số iterator hỗ trợ `remove()` để xóa phần tử vừa trả về mà vẫn tuân thủ hợp đồng của collection.
- Hợp đồng duyệt có thể che đi cấu trúc lưu trữ, giúp code tổng hợp làm việc với nhiều loại collection.

Chi phí/giới hạn:

- Với `Iterator<Integer>`, mỗi phần tử đọc ra là một `Integer` cần **unbox** nếu phép tính cần `int`; các wrapper đã tồn tại ở nguồn, không nhất thiết cấp phát mới cho từng `next()`.
- Iterator có thể là object riêng và lời gọi `hasNext/next` có thể cần inlining để giảm overhead.
- Một iterator thông thường là **một lượt duyệt**; nếu muốn duyệt lại, lấy iterator mới.
- Phần lớn iterator của collection phổ biến không cho phép vừa duyệt vừa **sửa cấu trúc nguồn theo cách tùy ý** ngoài giao thức được hỗ trợ.

### `Iterator.remove` không đồng nghĩa sửa tùy ý

```java
java.util.List<Integer> numbers =
    new java.util.ArrayList<>(java.util.List.of(1, 2, 3, 4));
java.util.Iterator<Integer> it = numbers.iterator();
while (it.hasNext()) {
    if ((it.next() & 1) == 0) {
        it.remove();
    }
}
System.out.println(numbers); // [1, 3]
```

Đây là thao tác hợp lệ của `ArrayList` iterator trong một thread khi không có thay đổi cấu trúc ngoài iterator. Nhưng `Iterator.remove()` là thao tác **tùy chọn**: iterator của danh sách không sửa được có thể ném `UnsupportedOperationException`. `ConcurrentModificationException` ở các iterator *fail-fast* chỉ là cơ chế **phát hiện lỗi theo best effort**, không phải phương thức đồng bộ hay bằng chứng an toàn đa luồng.

## 5. Java Stream: mô tả phép biến đổi, chưa thực thi ngay

Với một `List<Integer>`, biểu thức:

```java
long total = values.stream()
    .filter(value -> value >= 0)
    .mapToLong(Integer::longValue)
    .sum();
```

bao gồm:

- **Source:** `values.stream()` lấy luồng phần tử theo cấu trúc nguồn.
- **Intermediate operation:** `filter` giữ các phần tử thỏa điều kiện; `mapToLong` chuyển `Integer` sang dữ liệu nguyên thủy `long`.
- **Terminal operation:** `sum()` tiêu thụ pipeline và trả kết quả.

Một pipeline Stream thông thường **lười** (*lazy*): khai báo `filter` hoặc `map` chưa tự duyệt toàn bộ nguồn cho tới khi có terminal operation phù hợp. Một số phép trung gian có trạng thái như `sorted`, `distinct` có thể cần bộ đệm hoặc giữ trạng thái khi terminal chạy.

```java
java.util.stream.Stream<Integer> pipeline =
    values.stream().filter(v -> v > 5); // Chưa tính hết dữ liệu.
long count = pipeline.count();          // Terminal operation.

// pipeline.count(); // Sai: stream đã được sử dụng/tiêu thụ.
```

**Stream là một pipeline dùng một lần**, không phải collection có thể duyệt lại vô hạn. Muốn chạy lại, tạo stream mới từ nguồn. Khi nguồn có thể thay đổi, cũng phải xác định thời điểm dữ liệu được cố định; không được mặc định một `stream()` tự tạo snapshot độc lập của collection.

### Phân biệt Stream với danh sách kết quả

```java
java.util.List<Integer> positives = values.stream()
    .filter(v -> v >= 0)
    .toList(); // Java 16+: tạo danh sách kết quả không sửa được.
```

Nếu mục tiêu chỉ là tính tổng, không nên tạo `toList()` trung gian rồi lại lặp qua nó để cộng: như vậy có thể cấp phát và giữ thêm `O(K)` phần tử với `K` là số phần tử qua bộ lọc. Trực tiếp gọi `mapToLong(...).sum()` thể hiện đúng phép toán và cho pipeline cơ hội xử lý không cần materialize danh sách lọc.

`Stream.toList()` trả danh sách không thể sửa qua API danh sách; nó không biến các **object phần tử có thể sửa** thành bất biến sâu. Còn `Collectors.toList()` không cam kết cụ thể loại, tính sửa được hay cách cấp phát của danh sách kết quả theo hợp đồng API.

## 6. Ví dụ Java 17 hoàn chỉnh: so sánh cùng phép tính

Đặt mã nguồn sau trong `LoopFormsDemo.java`. Không cần dependency ngoài JDK 17. Ta cố ý dùng **cùng bộ lọc `value >= 0` và tổng kiểu `long`** cho mọi cách duyệt, sau đó kiểm tra chúng trả kết quả giống nhau.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class LoopFormsDemo {
    static long sumArrayDirect(int[] values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int i = 0; i < values.length; i++) {
            int value = values[i];
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumArrayIntStream(int[] values) {
        Objects.requireNonNull(values, "values");
        return Arrays.stream(values)
            .filter(value -> value >= 0)
            .asLongStream()
            .sum();
    }

    static long sumListIndexed(ArrayList<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int i = 0; i < values.size(); i++) {
            int value = values.get(i);
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListIterator(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (Iterator<Integer> it = values.iterator(); it.hasNext();) {
            int value = it.next();
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListForEach(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int value : values) {
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListStream(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        return values.stream()
            .filter(value -> value >= 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    public static void main(String[] args) {
        int[] source = {4, -1, 7, 0, -3, 12};
        ArrayList<Integer> boxed = new ArrayList<>(source.length);
        for (int value : source) boxed.add(value);

        long[] results = {
            sumArrayDirect(source),
            sumArrayIntStream(source),
            sumListIndexed(boxed),
            sumListIterator(boxed),
            sumListForEach(boxed),
            sumListStream(boxed)
        };
        for (long result : results) {
            if (result != 23L) {
                throw new AssertionError("Kết quả không nhất quán");
            }
        }
        System.out.println(Arrays.toString(results));
        // [23, 23, 23, 23, 23, 23]
        System.out.println(Arrays.toString(source));
        // [4, -1, 7, 0, -3, 12]: đầu vào không đổi.
    }
}
```

Các hàm đều có hợp đồng đầu vào là không `null`. Riêng `List<Integer>`, ví dụ giả định **không có phần tử `null`**: unboxing hoặc biểu thức lọc sẽ báo lỗi nếu gặp `null`. Đối với đầu vào không tin cậy, hãy validate tại biên hoặc định nghĩa rõ chính sách “bỏ qua null” rồi triển khai **cùng chính sách cho mọi biến thể**.

Ở đây **không được** lấy thời gian `sumArrayDirect(source)` so trực tiếp với `sumListStream(boxed)` rồi kết luận do cú pháp `for` hay Stream, bởi hai phương pháp sử dụng **hai biểu diễn dữ liệu khác nhau**. Đó là hai thí nghiệm riêng: so cách viết trên **cùng `ArrayList<Integer>`**; và so vòng trực tiếp với **`IntStream` trên cùng `int[]`**.

## 7. So sánh công bằng: giữ nguyên cấu trúc đầu vào

### Thí nghiệm A: một `ArrayList<Integer>`, ba cách duyệt

Trên cùng danh sách có sẵn, so:

1. `for (i = 0; i < list.size(); i++) list.get(i)`.
2. `Iterator<Integer>` hoặc enhanced `for`.
3. `list.stream().filter(...).mapToLong(...).sum()`.

Cả ba đều phải đọc `Integer` và unbox để tính tổng. Chúng khác cách tạo/dùng iterator, lambda/pipeline và việc JVM inlining ra sao; **không** khác việc nguồn là một mảng tham chiếu tới wrapper.

### Thí nghiệm B: một `int[]`, hai cách duyệt

Trên cùng mảng nguyên thủy, so:

1. `for` theo chỉ số trên `int[]`.
2. `Arrays.stream(int[])` tạo **`IntStream`**, lọc rồi `asLongStream().sum()`.

Nhánh này **không bắt buộc boxing mỗi số thành `Integer`**. Do vậy nó giúp tách chi phí của API stream khỏi chi phí dữ liệu wrapper. Tránh `Arrays.stream(values).boxed()` chỉ để quay lại `mapToInt`, trừ khi API ở giữa thật sự cần object.

### Thí nghiệm C: cùng bài toán, hai biểu diễn khác nhau

Sau khi đã đo A/B, mới so `ArrayList<Integer>` với `int[]` để trả lời câu hỏi riêng: **chi phí của bố trí dữ liệu và boxing**. Nếu dữ liệu đầu vào vốn là danh sách object, việc đổi sang mảng nguyên thủy cần thời gian copy/validate; benchmark đường xử lý thật phải **cộng cả chi phí chuyển đổi**.

## 8. `ArrayList`, `LinkedList` và `RandomAccess`: cùng API không cùng chi phí

Một trong những bẫy nổi bật nhất là dùng cách duyệt theo chỉ số cho mọi loại `List`:

```java
for (int i = 0; i < list.size(); i++) {
    Integer value = list.get(i);
    // ...
}
```

Với `ArrayList`, `get(i)` có chi phí truy cập theo chỉ số `O(1)` trong mô hình triển khai thông dụng. Với `LinkedList`, `get(i)` phải đi qua các node từ đầu hoặc cuối gần hơn; một vòng gọi `get(i)` cho mọi `i` có thể lên tới **`O(N²)`**.

Ngược lại, một iterator trên `LinkedList` đi tiếp từ node hiện tại có thể duyệt cả danh sách trong **`O(N)`**. Vì vậy “vòng for chậm” có thể thực ra là do **chọn sai mẫu truy cập cho cấu trúc nguồn**, không phải do vòng lặp tự thân.

| Nguồn dữ liệu | Mẫu truy cập phù hợp | Điểm cần nhớ |
| --- | --- | --- |
| `int[]`, `float[]`, `double[]` | Vòng chỉ số, enhanced `for`, primitive stream | Payload nguyên thủy liên tiếp trên JVM thông dụng |
| `ArrayList<T>` | Chỉ số, iterator, stream | Mảng tham chiếu liên tiếp; object được tham chiếu không phải luôn liền nhau |
| `LinkedList<T>` | Iterator hoặc stream duyệt tuần tự | Mỗi node có overhead và liên kết; `get(i)` lặp lại có thể là `O(N²)` |
| `HashSet<T>` | Iterator/stream | Không có truy cập theo chỉ số; thứ tự không phải mặc định có ý nghĩa nghiệp vụ |
| `TreeSet<T>` | Iterator/stream theo thứ tự sắp của tập | Duyệt dựa trên cấu trúc cây, không phải mảng liên tiếp |
| `Map<K,V>` | `entrySet()`, iterator, stream trên entry | Tránh `keySet()` rồi tra `get(key)` nếu có thể dùng entry trực tiếp |

Giao diện `RandomAccess` trong Java là một **marker** thể hiện rằng truy cập ngẫu nhiên có thể phù hợp cho thuật toán, không phải phép chứng minh độ trễ cố định ở mọi triển khai. Khi viết hàm thư viện dùng `List<T>` tổng quát, iterator thường an toàn hơn một vòng `get(i)` nếu không biết kiểu collection.

## 9. Boxing, object và tính cục bộ của bộ nhớ

Một `int[]` chứa các phần tử `int` 4 byte. Với `N = 10.000.000`, chỉ **payload dữ liệu nguyên thủy** đã là:

```text
10.000.000 × 4 = 40.000.000 byte = 40 MB (thập phân)
```

Một `ArrayList<Integer>` có mảng backing chứa **tham chiếu** tới `Integer`; các wrapper mang theo thông tin object (trừ trường hợp được cache/chia sẻ hoặc được runtime tối ưu trong một ngữ cảnh cụ thể). Nếu giả định tham chiếu nén 4 byte và mỗi `Integer` được cấp phát riêng ở kích thước minh họa 16 byte, phần tham chiếu và object có thể vào khoảng:

```text
10.000.000 × (4 + 16) = 200.000.000 byte
```

**200 MB là phép tính giả định**, không phải kích thước bảo đảm của Java hoặc `ArrayList`: header, alignment, compressed oops, khả năng cache wrapper, kích thước backing array và GC đều phụ thuộc môi trường. Những giá trị lặp nhỏ có thể dùng object `Integer` được cache; một số cấp phát trung gian có thể được JIT loại bỏ. Nhưng về hợp đồng, `List<Integer>` vẫn là một tập các **tham chiếu**, không phải một `int[]` được tự động lưu inline.

Với vòng chỉ đọc một trường số, dữ liệu primitive liên tiếp thường thuận lợi cho **spatial locality**, prefetch và giảm tải các object không liên quan. Với object có nhiều thuộc tính nghiệp vụ hoặc tập nhỏ, danh sách có thể dễ đọc và hoàn toàn đủ nhanh. Quyết định nên dựa trên chi phí **toàn pipeline** và khối lượng công việc thực tế.

## 10. `filter`, `map`, `reduce`: biểu diễn nhiều bước bằng Stream

Khi một phép xử lý có nhiều bước độc lập, Stream có thể làm hợp đồng dễ quan sát:

```java
record Reading(String sensorId, int temperatureCenti) {}

long totalAboveZero = readings.stream()
    .filter(reading -> reading.temperatureCenti() > 0)
    .mapToLong(Reading::temperatureCenti)
    .sum();
```

Đối với vòng `for`, ta có thể viết cùng ý nghĩa mà không tạo các collection trung gian:

```java
long total = 0L;
for (Reading reading : readings) {
    int value = reading.temperatureCenti();
    if (value > 0) {
        total += value;
    }
}
```

Điểm mạnh của Stream là cách diễn đạt **pipeline biến đổi**, đặc biệt khi cần `map`, `filter`, `flatMap`, `groupingBy`, `anyMatch`. Nhưng dễ mắc một số lỗi:

- Gọi `filter(...).toList().stream().map(...).toList()` tạo nhiều collection trung gian không cần thiết; thay bằng pipeline đơn khi có thể.
- Dùng `map` để ghi vào một `ArrayList` bên ngoài làm side effect khiến code khó đọc và nguy hiểm nếu chuyển sang parallel stream.
- `sorted` cần biết các phần tử liên quan trước khi xuất kết quả đã sắp, nên có thể làm tăng bộ nhớ theo kích thước nguồn.
- `distinct` phải nhớ những giá trị đã thấy theo ngữ nghĩa bằng nhau; trạng thái có thể tăng theo số khóa phân biệt.
- `reduce` với identity/accumulator/combiner không tương thích có thể cho kết quả khác nhau khi chạy song song.

**Lưu ý về hàm thuần:** các lambda không thay đổi trạng thái bên ngoài thường dễ kiểm thử và cho runtime linh hoạt trong thực thi. Nhưng “không side effect” không tự bảo đảm pipeline chạy nhanh; phải xét cấp phát, bố trí dữ liệu và thuật toán.

## 11. Dừng sớm: tìm một giá trị hay tính hết toàn bộ?

Không phải công việc nào cũng cần duyệt `N` phần tử. Ví dụ tìm giá trị đầu tiên vượt ngưỡng:

```java
int threshold = 100;

// Vòng trực tiếp:
Integer foundLoop = null;
for (int value : values) {
    if (value > threshold) {
        foundLoop = value;
        break;
    }
}

// Stream trên List<Integer>, giữ thứ tự encounter:
java.util.Optional<Integer> foundStream =
    values.stream().filter(v -> v > threshold).findFirst();
```

Nếu phần tử phù hợp nằm gần đầu, cả hai cách **có thể dừng sớm**. Vòng trực tiếp biểu diễn `break` rất rõ. `findFirst()` là terminal operation có short-circuit trên stream với encounter order; `findAny()` có hợp đồng khác và đặc biệt phù hợp khi **không cần** phần tử đầu tiên theo thứ tự.

Với tập dữ liệu không có thứ tự xác định (ví dụ `HashSet`), “đầu tiên” không nhất thiết là một lựa chọn nghiệp vụ ổn định. Nếu kết quả yêu cầu chọn phần tử có ID nhỏ nhất, hãy biểu diễn quy tắc đó bằng comparator hoặc thuật toán phù hợp, không dựa vào vị trí duyệt tình cờ.

`limit(k)` cũng có thể dừng sớm trên một số pipeline, nhưng các phép stateful hoặc pipeline song song có thứ tự có thể phải làm công việc nhiều hơn kỳ vọng. Phải đọc hợp đồng từng operation thay vì suy ra luôn chỉ xử lý đúng `k` phần tử.

## 12. Primitive Stream khác `Stream<Integer>` ở đâu?

Java cung cấp `IntStream`, `LongStream`, `DoubleStream` để biểu diễn pipeline trên **giá trị nguyên thủy**:

```java
int[] values = {1, -2, 3, 4};

long primitiveSum = java.util.Arrays.stream(values)
    .filter(v -> v >= 0)
    .asLongStream()
    .sum(); // 8

long boxedSum = java.util.Arrays.stream(values)
    .boxed()
    .filter(v -> v >= 0)
    .mapToLong(Integer::longValue)
    .sum(); // cũng 8 nhưng đã đưa wrapper vào pipeline
```

Hai kết quả bằng nhau về số học, nhưng nhánh `boxed()` tạo một luồng các `Integer` theo ngữ nghĩa API. JIT có thể tối ưu một phần cấp phát, song **không nên tạo boxing chỉ để tiếp tục tính toán số** nếu không cần một API generic.

Một lỗi khác:

```java
int dangerous = java.util.Arrays.stream(values).sum();
```

`IntStream.sum()` trả **`int`**, nên tổng có thể tràn theo ngữ nghĩa số nguyên Java. `asLongStream().sum()` dùng `long`, phù hợp hơn cho nhiều phép tổng `int`; `long` cũng có giới hạn và không tự kiểm tra tràn. Trong bài này, kích thước mảng/danh sách do Java giới hạn theo số phần tử `int`, nên tổng tối đa của các `int` không âm trong một mảng hợp lệ vẫn nằm trong miền `long`; với nguồn `LongStream` hoặc nhiều tập kết quả ghép lại, phải đánh giá giới hạn riêng.

### `PrimitiveIterator` khi không muốn phụ thuộc boxed `Iterator`

JDK có `PrimitiveIterator.OfInt` với `nextInt()`. Ví dụ:

```java
java.util.PrimitiveIterator.OfInt it =
    java.util.Arrays.stream(values).iterator();
long sum = 0L;
while (it.hasNext()) {
    int v = it.nextInt();
    if (v >= 0) sum += v;
}
```

Trong ví dụ này, iterator được tạo từ **một IntStream**, nên không nên dùng nó làm benchmark “iterator đơn giản độc lập với Stream” rồi kết luận mọi iterator đều có cùng chi phí. Nó chứng minh rằng **giao diện iterator cũng có biến thể nguyên thủy**; nguồn và cách tạo iterator vẫn ảnh hưởng hiệu năng.

## 13. JVM: vì sao kết quả hiệu năng có thể bất ngờ?

JVM có thể thực thi mã qua interpreter và JIT, chuyên biệt hóa những đoạn nóng dựa trên dữ liệu quan sát được. Trên các JVM phổ biến:

- **Inlining:** lời gọi `get(i)`, `hasNext()`, `next()` hoặc một lambda nhỏ có thể được inline nếu runtime xác định được đích và điều kiện phù hợp.
- **Escape analysis / scalar replacement:** một số object tạm không thoát ra ngoài có thể được tối ưu, làm chi phí cấp phát khác với số `new` nhìn thấy trong mã.
- **Bounds-check elimination:** JVM có thể loại bỏ một số kiểm tra chỉ số mảng khi chứng minh được phạm vi vòng lặp.
- **Loop optimizations:** compiler có thể thực hiện unrolling và, với các vòng số thích hợp, **tự vector hóa** một số thao tác.
- **Tiered compilation / warm-up:** những lượt chạy đầu có thể dùng mã máy chưa được tối ưu như trạng thái ổn định sau khi chương trình hoạt động đủ lâu.

Nhưng không có đặc tả Java nào bảo đảm `Stream` luôn được inline thành vòng `for`, cũng không bảo đảm một vòng `int[]` bất kỳ sẽ sinh SIMD. Những operation có nhánh, ngoại lệ, lời gọi không inline được hoặc phụ thuộc dữ liệu phức tạp có thể làm giới hạn tối ưu.

Vì thế, cùng mã nguồn có thể có kết quả khác nhau giữa JDK, GC, cấu hình heap, CPU, số lượng thread và dạng dữ liệu. Một benchmark chỉ chạy lần đầu bằng `System.nanoTime()` thường phản ánh JIT warm-up, JIT compilation, GC hoặc nhiễu scheduler hơn là chênh lệch nhỏ của ba API duyệt.

## 14. `parallelStream`: song song không có nghĩa luôn nhanh hơn

Java Stream có thể chạy theo pipeline song song:

```java
long result = java.util.Arrays.stream(values)
    .parallel()
    .filter(v -> v >= 0)
    .asLongStream()
    .sum();
```

Một stream song song cần **chia dữ liệu thành các phần**, phân công tác vụ và hợp nhất kết quả. `Spliterator` của source tham gia việc duyệt và tách nguồn; các đặc tính như `SIZED`, `SUBSIZED`, `ORDERED` có thể ảnh hưởng cách thực thi. Mảng và một số collection hỗ trợ chia việc tốt hơn những nguồn mà mỗi phần tử phải đi theo chuỗi node.

### Khi nào đáng thử?

- Dữ liệu đủ lớn, mỗi phần tử có công việc **CPU-bound độc lập** và đủ nặng.
- Phần tổng hợp có phép kết hợp đúng; không cần side effect trên state dùng chung.
- Source có thể chia việc hiệu quả, không bị hạn chế chủ yếu bởi băng thông bộ nhớ.
- Môi trường có đủ core và không đang bận nhiều công việc cạnh tranh.

### Những bẫy thường gặp

**Cập nhật mutable state bên ngoài:**

```java
// Sai: ArrayList không được dùng làm đích ghi đồng thời kiểu này.
java.util.List<Integer> output = new java.util.ArrayList<>();
values.parallelStream()
    .filter(v -> v >= 0)
    .forEach(output::add);
```

Hàm `forEach` chạy trên nhiều thread và danh sách không được đồng bộ có thể gặp data race, mất phần tử hoặc làm hỏng trạng thái. Dùng terminal operation phù hợp như `toList()`/collector có hợp đồng an toàn cho reduction, hoặc dùng buffer/phân vùng được cấp quyền ghi rõ ràng; không thêm `synchronized` bừa bãi rồi mong vẫn có lợi ích song song.

**Thứ tự và số thực:** `forEach` trên parallel stream không bảo đảm tác vụ chạy theo encounter order; `forEachOrdered` có quy tắc thứ tự nhưng có thể làm tăng chi phí phối hợp. Với tổng dấu phẩy động, thứ tự reduction có thể thay đổi sai số làm tròn. Nếu nghiệp vụ cần kết quả bitwise deterministic, phải thiết kế reduction phù hợp.

**Độ mới và cô lập dữ liệu:** pipeline không tự tạo snapshot; nếu collection nguồn bị sửa đồng thời ngoài hợp đồng, kết quả có thể sai hoặc thất bại. Đặt ranh giới dữ liệu trước khi chạy.

**Môi trường chia sẻ:** parallel stream có thể sử dụng common fork-join pool trong các tình huống thông dụng, chia sẻ tài nguyên với những công việc khác. Không nên dùng nó như cơ chế mặc định cho I/O blocking hoặc một ứng dụng server cần giới hạn/điều phối tài nguyên riêng, nếu chưa tính tác động hệ thống.

## 15. Stream API không đồng nghĩa xử lý dữ liệu cực lớn với bộ nhớ hữu hạn

Tên **Stream** dễ khiến người học hiểu lầm: `stream()` của một `List` đã được nạp trong RAM **không làm danh sách ấy tự biến mất khỏi bộ nhớ**. Nếu ban đầu gọi `readAllLines()` hoặc nạp toàn bộ bản ghi từ database, sau đó mới `list.stream()`, dữ liệu lớn vẫn đã được materialize.

Một số nguồn cung cấp luồng đọc gần với streaming I/O, chẳng hạn `Files.lines(path)`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(Path.of("readings.txt"))) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println(count);
}
```

`Files.lines` cần được **đóng** bằng `try-with-resources`. Ví dụ này duyệt từng dòng để đếm mà không chủ động giữ toàn bộ dòng, nhưng **không phải giới hạn bộ nhớ toàn diện** cho mọi dạng input: dòng cực dài, parser, các phép `sorted`/`distinct`, collector hoặc trạng thái tổng hợp vẫn có thể tiêu thụ nhiều RAM. Cần thêm giới hạn kích thước bản ghi, quản lý lỗi và backpressure ở nơi đọc/ghi khi nguồn có thể không tin cậy.

Đối với SQL, tìm API cursor/phân trang thật sự ở driver thay vì nghĩ rằng gọi `.stream()` trên một danh sách chứa toàn bộ result set sẽ giải quyết memory peak. Đối với dữ liệu batch, nên tách **lấy dữ liệu → validate → tính toán → công bố**; API duyệt chỉ là một phần của pipeline.

## 16. Tính cục bộ, SoA, ECS và SIMD: tác động lớn hơn cú pháp duyệt

Giả sử một hệ thống ECS cần cập nhật vị trí theo vận tốc:

```text
x[i] = x[i] + vx[i] * dt
y[i] = y[i] + vy[i] * dt
```

Nếu dữ liệu được lưu thành **SoA** với `float[] x`, `float[] y`, `float[] vx`, `float[] vy`, vòng chỉ số có thể quét các cột nguyên thủy liên tiếp:

```java
static void advance(
    float[] x, float[] y,
    float[] vx, float[] vy,
    float dt
) {
    int n = x.length;
    if (y.length != n || vx.length != n || vy.length != n) {
        throw new IllegalArgumentException("Độ dài cột không khớp");
    }
    if (!Float.isFinite(dt)) {
        throw new IllegalArgumentException("dt không hữu hạn");
    }
    for (int i = 0; i < n; i++) {
        x[i] += vx[i] * dt;
        y[i] += vy[i] * dt;
    }
}
```

Hàm này **sửa tại chỗ**. Caller phải cấp quyền ghi độc quyền đối với `x/y` và bảo đảm các cột không bị chồng alias theo cách làm thay đổi phép tính (ví dụ dùng cùng mảng cho `x` và `vx`). Ngoài ra, `dt` hữu hạn không bảo đảm mọi kết quả đều hữu hạn: nếu dữ liệu đầu vào lớn, phép nhân/cộng vẫn có thể overflow float. Muốn bảo đảm tính nguyên tử theo batch khi gặp giá trị sai, cần kiểm tra trước hoặc tính vào buffer kết quả rồi công bố sau.

Với ECS, quan trọng nhất là `x[i]`, `vx[i]` thuộc **cùng entity**. Hai sparse set khác thứ tự dense không được phép ghép trực tiếp bằng `i`; phải dùng bảng component cùng hàng theo archetype hoặc tra đúng entity ID. **Tính đúng của ánh xạ dữ liệu là điều kiện trước tối ưu SIMD.**

Một `IntStream.range(0, n)` cũng có thể diễn đạt phép biến đổi:

```java
java.util.stream.IntStream.range(0, x.length).forEach(i -> {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
});
```

Nhưng phiên bản `forEach` không tự khiến vòng lặp vector hóa hoặc có hiệu năng tốt hơn. Với `parallel()`, cần còn kiểm tra không có alias, không có thay đổi cấu trúc, chỉ số phân vùng không chồng nhau và mỗi system/worker có quyền ghi phù hợp. Với đường xử lý cực nóng, **layout, số byte được đọc, truy cập liên tiếp và quy tắc quyền sở hữu** có thể chi phối tốc độ nhiều hơn việc chọn cú pháp Iterator hay Stream.

## 17. Chọn theo kích thước và kiểu công việc

| Workload | Cách khởi đầu thường hợp lý | Điều cần đo hoặc kiểm tra |
| --- | --- | --- |
| Dưới vài trăm phần tử, một bước kiểm tra đơn giản | Dùng cách **rõ nhất** cho nhóm phát triển | Đừng tối ưu vi mô khi không có đường nóng |
| Một triệu `int`, tính tổng nhiều lần | Vòng `int[]` hoặc `IntStream` | JIT, boxing, thời gian/operation, chi phí materialize |
| `ArrayList<Integer>`, cần lọc/map/reduce đơn giản | Vòng lặp hoặc stream tuần tự | So sánh cùng một list, cấp phát và GC |
| `LinkedList<T>`, duyệt toàn bộ | Iterator/`for-each`/stream tuần tự | Tránh `get(i)` lặp tạo `O(N²)` |
| Cần tìm phần tử đầu tiên | `for` với `break` hoặc `findFirst` | Encounter order và dữ liệu có ở gần đầu hay không |
| Tập lớn, xử lý CPU nặng, phần tử độc lập | Benchmark thêm parallel stream/worker pool | Chi phí chia việc, reduction, core và memory bandwidth |
| Phép tính số liên tiếp trong vòng rất nóng | Primitive arrays, vòng chỉ số, SoA; cân nhắc vector API | Layout, SIMD, sai số, alias và throughput |
| Tệp nhiều GB, không được nạp hết RAM | Cursor/đọc từng khối; pipeline tuyến tính | Kích thước bản ghi, stateful ops, giới hạn bộ nhớ, I/O |
| Cần thay đổi collection khi duyệt | `Iterator.remove` nếu collection hỗ trợ, hoặc tạo collection mới | Bất biến, quyền sở hữu, thứ tự, đồng thời |

Các mốc như “một triệu” chỉ là **điểm khởi đầu để đặt thí nghiệm**, không phải quy tắc chọn API. Một phép tính tốn 1 micro giây mỗi phần tử và một phép cộng nguyên có yêu cầu tài nguyên rất khác nhau dù cùng `N`. Hãy ưu tiên workload thực tế của hệ thống.

## 18. Benchmark với JMH: thiết kế phép thử đúng câu hỏi

**JMH** (Java Microbenchmark Harness) giúp giảm các bẫy thường gặp khi đo microbenchmark trên JVM: làm nóng JIT, lặp nhiều lượt, tách trạng thái, chống compiler bỏ công việc không quan sát được và thu thống kê. Đây là **mã minh họa** cho một bộ benchmark, không phải kết quả benchmark đã chạy.

Một lớp JMH có thể dùng các hàm `LoopFormsDemo` ở mục 6. Nó cần JMH và cấu hình build chạy harness đúng cách; đây **không phải** mã biên dịch chỉ bằng JDK trần như `LoopFormsDemo`.

```java
import java.util.ArrayList;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LoopFormsBenchmark {
    @Param({"128", "1000000"})
    public int size;

    private int[] primitive;
    private ArrayList<Integer> boxed;

    @Setup(Level.Trial)
    public void prepare() {
        primitive = new int[size];
        boxed = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            int value = (i % 13) - 6;
            primitive[i] = value;
            boxed.add(value);
        }
    }

    @Benchmark
    public long arrayDirect() {
        return LoopFormsDemo.sumArrayDirect(primitive);
    }

    @Benchmark
    public long arrayIntStream() {
        return LoopFormsDemo.sumArrayIntStream(primitive);
    }

    @Benchmark
    public long arrayListIndexed() {
        return LoopFormsDemo.sumListIndexed(boxed);
    }

    @Benchmark
    public long arrayListIterator() {
        return LoopFormsDemo.sumListIterator(boxed);
    }

    @Benchmark
    public long arrayListStream() {
        return LoopFormsDemo.sumListStream(boxed);
    }
}
```

Trong harness, `@Benchmark` trả `long` để kết quả được quan sát; không tự in log trong vòng nóng. `@Setup` chỉ tạo dữ liệu một lần cho mỗi trial, vì ở đây ta đo **phép tính trên dữ liệu đã tồn tại**, không đo chi phí chuyển đổi từ mảng sang list. Muốn đo **toàn pipeline**, hãy tạo benchmark khác có bước chuyển đổi trong công việc được đo và đặt tên/phạm vi rõ.

### Tránh so sai và diễn giải sai

1. **Trên cùng nguồn:** so `arrayDirect` với `arrayIntStream`, và riêng ba cách chạy trên `boxed`; không gộp hai nhóm thành kết luận về API duyệt.
2. **Độ lớn và phân bố:** dùng nhiều `N` và tỷ lệ phần tử qua filter khác nhau. Các giá trị `-6..6` trong ví dụ được cache bởi `Integer` trên JVM phổ biến; vì vậy trường hợp này **không đại diện** cho list chứa nhiều giá trị wrapper mới lớn. Thêm bộ dữ liệu thực tế nếu cần.
3. **Warm-up, fork và môi trường:** ghi rõ phiên bản JDK, CPU, GC, heap, số luồng, tham số JMH và kết quả dao động; chạy đủ lượt thay vì chọn số nhanh nhất.
4. **Cấp phát/GC:** dùng profiler JMH hoặc công cụ phù hợp để đo allocation rate; đừng suy ra từ tốc độ một phép gọi rằng Stream hay iterator có “không cấp phát”.
5. **Tiêu thụ kết quả:** JMH hỗ trợ tiêu thụ return value; với benchmark tự viết, compiler có thể bỏ công việc không ảnh hưởng đầu ra.
6. **Kiểm tra trước khi đo:** mọi biến thể phải trả cùng giá trị và không sửa nguồn. Nếu đổi sang `parallelStream`, hãy đo riêng chi phí song song và thử nguồn có khả năng chia việc.
7. **Chi phí end-to-end:** nếu mỗi request phải nhận JSON, validate, tạo index, lọc và trả JSON, hãy đo toàn bộ request bên cạnh microbenchmark phần duyệt.

Đơn vị thời gian và cách lấy thống kê cũng cần rõ. `ns/op` của một lần quét **128 phần tử** không thể so trực tiếp với `ns/op` của một lần quét **1.000.000 phần tử** mà không ghi kích thước công việc; nếu tính `ns/element`, hãy nói rõ thao tác nào được tính và liệu pipeline có thực sự xử lý mọi phần tử hay dừng sớm.

## 19. Kiểm thử tính đúng trước khi tối ưu

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| Mảng/danh sách rỗng | Tổng bằng `0L` |
| Toàn bộ phần tử âm | Tổng bằng `0L` |
| Có `0` và giá trị dương | Bao gồm `0`, cộng chính xác các giá trị dương |
| Nhiều phần tử `Integer.MAX_VALUE` | Tổng `long` đúng, không dùng `IntStream.sum()` nếu tổng vượt `int` |
| Cùng dữ liệu nhưng đổi thứ tự | Tổng không đổi theo phép cộng nguyên an toàn |
| Đầu vào `null` | Bị từ chối theo hợp đồng |
| List chứa phần tử `null` | Bị từ chối hoặc xử lý theo một chính sách được áp dụng đồng nhất |
| Duyệt `LinkedList` | Tránh `get(i)` toàn bộ, dùng iterator hoặc stream |
| `findFirst` trên nguồn có thứ tự | Trả phần tử phù hợp đầu tiên theo encounter order |
| Stream đã terminal | Không tái sử dụng pipeline cũ |
| Xóa khi đang duyệt | Dùng API iterator/remove thích hợp hoặc tạo kết quả mới |
| Parallel pipeline | Không side effect vào mutable collection dùng chung |
| SoA với nhiều component | Các cột cùng index phải thuộc cùng entity |
| Kết quả số thực sau reduction | Tuân theo dung sai/độ chính xác đã cam kết |

Ví dụ kiểm tra rút gọn, dùng lớp ở mục 6:

```java
int[] empty = {};
if (LoopFormsDemo.sumArrayDirect(empty) != 0L ||
    LoopFormsDemo.sumArrayIntStream(empty) != 0L) {
    throw new AssertionError("Sai kết quả mảng rỗng");
}

int[] edge = {Integer.MAX_VALUE, Integer.MAX_VALUE, -3};
long expected = 2L * Integer.MAX_VALUE;
if (LoopFormsDemo.sumArrayDirect(edge) != expected ||
    LoopFormsDemo.sumArrayIntStream(edge) != expected) {
    throw new AssertionError("Tổng phải được nâng lên long");
}
```

Có thể dùng property-based testing để sinh nhiều mảng ngẫu nhiên và so các biến thể trên **cùng dữ liệu đã được chuyển**; đồng thời kiểm tra nguồn không bị sửa. Với dữ liệu số thực, không dùng phép so `==` khi hợp đồng chấp nhận sai số do thứ tự cộng khác nhau. Với parallel stream, kiểm thử thêm các điều kiện rỗng, chunk nhỏ, phân chia không đều và các operation phụ thuộc thứ tự.

## 20. Những sai lầm thường gặp

1. **So `int[] for` với `ArrayList<Integer>.stream()` rồi quy mọi chênh lệch cho Stream:** khác cả bố trí dữ liệu và boxing.
2. **Dùng `get(i)` trên `LinkedList` trong mọi vòng lặp:** có thể tạo `O(N²)` thay vì `O(N)`.
3. **Hiểu enhanced `for` trên array và `List` có cùng cách thực thi:** array duyệt theo chỉ số, `Iterable` theo iterator.
4. **Cho rằng Stream luôn tạo collection trung gian:** các operation như `filter/map` thường lười và có thể xử lý một pipeline; chính `toList`, `sorted` hoặc phép stateful mới thay đổi mức giữ dữ liệu.
5. **Cho rằng Stream luôn không cấp phát:** pipeline, iterator, lambda và collector có thể có overhead; mức tối ưu JIT phụ thuộc trường hợp.
6. **Dùng `Stream<Integer>` cho mọi phép tính số:** có thể dùng `IntStream/LongStream/DoubleStream` để hạn chế boxing.
7. **Quên `IntStream.sum()` trả `int`:** phép tổng lớn có thể tràn.
8. **Dùng `parallelStream` chỉ vì tập có nhiều phần tử:** chia việc, phối hợp và băng thông có thể làm chậm hơn.
9. **Ghi vào `ArrayList` chung từ parallel `forEach`:** có thể gây data race và làm hỏng trạng thái.
10. **Cho rằng `forEachOrdered` miễn phí:** giữ thứ tự trong pipeline song song có thể tăng chi phí.
11. **Coi `Stream` là database cursor hay stream I/O chỉ nhờ tên gọi:** nguồn có thể đã được nạp toàn bộ vào RAM.
12. **Sửa nguồn khi pipeline đang duyệt:** không có hợp đồng snapshot/đồng bộ và dễ gây hành vi không xác định ở mức ứng dụng.
13. **Chỉ benchmark một lượt với `System.nanoTime()`:** dễ đo JIT, GC, scheduler thay vì phép toán.
14. **Đếm số lệnh Java rồi kết luận đã dùng SIMD:** JIT và CPU quyết định các tối ưu thực tế; phải xác nhận và đo.
15. **Chuyển sang SoA nhưng ghép cột sai entity ID:** chạy nhanh vẫn là kết quả sai; quyền sở hữu và mapping quan trọng hơn tốc độ.

## 21. Bài tập vận dụng

Một nền tảng xử lý **12 triệu sự kiện học tập** mỗi ngày. Mỗi sự kiện có `studentId`, `courseId`, `eventType`, `durationMs` và `timestampMs`. Các tác vụ:

- **A:** tính tổng `durationMs` không âm cho một lô đã được xác thực.
- **B:** tìm sự kiện đầu tiên có `durationMs` vượt ngưỡng theo đúng thứ tự nguồn.
- **C:** thống kê theo `courseId`, đồng thời giới hạn bộ nhớ khi số bản ghi tăng.
- **D:** tính những chỉ số số học giống nhau cho hàng triệu sự kiện đã chuyển sang mảng nguyên thủy.

Hãy thực hiện:

1. Thiết kế hợp đồng dữ liệu và chính sách `null`, số âm, overflow và thứ tự. Giải thích vì sao điều kiện “số đầu tiên” khác với phép cộng có thể thay đổi thứ tự.
2. Với tác vụ A, viết **ba phiên bản**: vòng `for` theo chỉ số trên `long[]` hoặc `int[]`, iterator trên `List<Integer>`, và primitive stream. Phân biệt các phép đo trên **cùng** cấu trúc với việc đo chuyển đổi cấu trúc.
3. Với tác vụ B, so `break`, `Iterator` và `findFirst` về khả năng dừng sớm; nêu trường hợp dùng `findAny` sẽ **không bảo toàn** yêu cầu đầu tiên theo thứ tự.
4. Với tác vụ C, dùng `groupingBy` hoặc một vòng với `Map<courseId, total>`. Giải thích bộ nhớ tăng theo **số khóa khác nhau** và cách hash partition/external aggregation nếu khóa quá nhiều.
5. Với tác vụ D, tạo snapshot `durationMs[]` và các cột khác theo cùng index. Đề xuất benchmark `for` vs primitive stream trên **cùng mảng**, có đo chi phí chuẩn bị snapshot, locality, allocation và khả năng vector hóa.
6. Đề xuất thử `parallelStream` chỉ cho phép tính thích hợp: phần tử độc lập, không ghi shared state và có đủ công việc per element. Nêu tác động của common pool, số core, băng thông và thứ tự kết quả.
7. Xây bộ JMH có ít nhất ba kích thước lô (`128`, `100.000`, `1.000.000`), các biến thể cùng dữ liệu, có kiểm thử kết quả và đo GC/throughput. Nêu những so sánh **không công bằng** cần tránh.
8. Trình bày tình huống mà Stream giúp code dễ bảo trì và không nằm trên đường nóng, nên **không cần** thay bằng vòng chỉ số dù microbenchmark chênh lệch nhỏ.

**Tự kiểm tra:** cùng một thuật toán trên cùng dữ liệu mới giúp kiểm tra ảnh hưởng của **cách duyệt**. Nếu đổi đồng thời `ArrayList<Integer>` thành `int[]`, bỏ boxing, thêm parallel, thay thứ tự duyệt và thay quy tắc số học thì số đo không còn trả lời câu hỏi “for, Iterator hay Stream?”. Trong lập trình hướng dữ liệu, **hợp đồng, bố trí lưu trữ và mẫu truy cập** quan trọng hơn tranh luận về cú pháp.

**Ghi nhớ:** vòng trực tiếp giúp kiểm soát chỉ số, buffer và đường tính nóng; `Iterator` biểu diễn cách duyệt độc lập với truy cập ngẫu nhiên và phù hợp nhiều collection; `Stream` biểu diễn pipeline biến đổi rõ nghĩa, có thể dừng sớm hoặc xử lý song song theo điều kiện thích hợp. Không cách nào nhanh nhất cho mọi khối lượng công việc. Hãy so sánh công bằng trên cùng nguồn, giữ nguyên tính đúng, đo JIT/GC/locality và chi phí toàn pipeline trước khi tối ưu sang primitive arrays, batch, ECS hay SIMD.
