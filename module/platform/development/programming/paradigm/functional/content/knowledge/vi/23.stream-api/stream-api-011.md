# Encounter order, forEach và forEachOrdered

Khi xử lý Java Stream, ta dễ thấy một pipeline chạy với `stream()` cho kết quả “đúng thứ tự”, nhưng đổi sang `parallelStream()` thì các dòng log lại xuất hiện lộn xộn. Có phải Stream đã làm đảo phần tử? Có cần thêm `sorted()` để sửa? Và `forEachOrdered()` có buộc toàn bộ pipeline chạy tuần tự không?

Để trả lời, phải phân biệt **encounter order** (thứ tự các phần tử được xác định theo nguồn và pipeline), **thứ tự thực thi từng phép biến đổi** và **thứ tự thực hiện hành động cuối cùng**. Đây là ba khái niệm liên quan nhưng không đồng nhất.

Bài học thuộc chương **Stream API** của module **`FUNCTIONAL_PROGRAMMING`**. Ta sẽ dùng các ví dụ Java 17 để hiểu hợp thành các thao tác trên Stream, lazy evaluation, hàm thuần, dữ liệu bất biến và sự đánh đổi khi dùng tác dụng phụ. Mục tiêu là thiết kế đúng hành vi, không phải dùng `forEachOrdered` như một cách chữa mọi vấn đề về thứ tự.

Sau bài này, bạn có thể:

- Giải thích **encounter order** và xác định nguồn Stream có thứ tự xác định hay không.
- Phân biệt `forEach`, `forEachOrdered`, `sorted`, `toList` và `unordered`.
- Dự đoán đúng điều gì được bảo đảm khi dùng `parallelStream()`.
- Hiểu phạm vi của cam kết **happens-before** trong `forEachOrdered`.
- Chọn cách thu thập dữ liệu và cách thực thi I/O mà không phụ thuộc vào thứ tự callback không được bảo đảm.
- Viết bài kiểm tra kiểm chứng tính đúng của pipeline có thứ tự mà không khẳng định một lịch thực thi song song cụ thể.

## 1. Encounter order là gì?

**Encounter order** là thứ tự mà một Stream được quy định để “gặp” các phần tử. Thứ tự này thường bắt nguồn từ **nguồn dữ liệu**, nhưng có thể bị thay đổi hoặc loại bỏ bởi thao tác trong pipeline.

Ví dụ, một `List` có thứ tự theo vị trí phần tử:

```java
import java.util.List;

List<String> names = List.of("Lan", "An", "Minh");

System.out.println(names);
// [Lan, An, Minh]

System.out.println(names.stream().toList());
// [Lan, An, Minh]
```

Stream tạo từ `List` có encounter order là `Lan → An → Minh`. Việc dùng `map` hoặc `filter` thuần thường giữ quan hệ thứ tự của các phần tử còn lại:

```java
List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .map(name -> name.toUpperCase(java.util.Locale.ROOT))
        .toList();

System.out.println(result);
// [LAN, MINH]
```

Tại đây, `filter` loại `An`, còn `map` đổi nội dung từng phần tử. Kết quả vẫn tuân theo thứ tự tương đối của các phần tử được giữ lại từ `names`.

**Có encounter order** không có nghĩa là Stream luôn đánh giá mọi callback lần lượt từ đầu đến cuối. Nó nghĩa là Stream có một **ràng buộc về thứ tự logic** mà những thao tác cần tôn trọng thứ tự phải xét đến.

## 2. Những nguồn nào có encounter order?

Các nguồn Stream có đặc tính khác nhau:

| Nguồn | Có encounter order xác định? | Ghi chú |
| --- | --- | --- |
| `List.of(...)`, `ArrayList` | Có | Theo vị trí phần tử trong danh sách |
| `LinkedHashSet` | Có | Theo thứ tự chèn, với cấu hình duyệt thông thường |
| `TreeSet` | Có | Theo thứ tự do comparator/natural ordering quy định |
| `HashSet` | Không có bảo đảm encounter order | Thứ tự lặp có thể có vẻ ổn định trong một lần chạy nhưng không phải hợp đồng |
| `HashMap.entrySet()` | Không có bảo đảm thứ tự | `HashMap` không cam kết thứ tự duyệt entry |
| `IntStream.range(1, 5)` | Có | Dãy `1, 2, 3, 4` |
| `Stream.of("A", "B")` | Có | Theo thứ tự các đối số được cung cấp |

Thử với tập hợp theo thứ tự chèn:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

Set<Integer> insertionOrdered =
        new LinkedHashSet<>(List.of(30, 10, 20));

insertionOrdered.stream().forEachOrdered(System.out::println);
// 30
// 10
// 20
```

Trong khi đó, `HashSet` không hứa hẹn thứ tự:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<Integer> unorderedSource =
        new HashSet<>(List.of(30, 10, 20));

unorderedSource.stream().forEachOrdered(System.out::println);
// Không có thứ tự cụ thể nào được bảo đảm.
```

Ở ví dụ `HashSet`, `forEachOrdered` **không tự tạo ra** thứ tự chèn hay thứ tự tăng dần. Nếu nguồn không có encounter order, phương thức này không có thứ tự phần tử đã được xác định để bảo vệ.

> **Quy tắc quan trọng:** Thứ tự tình cờ quan sát thấy trong một lần chạy không có nghĩa là API đã cam kết thứ tự đó.

## 3. Ba loại thứ tự không nên đánh đồng

Có thể quan sát ít nhất ba loại thứ tự khi một pipeline hoạt động:

| Loại thứ tự | Câu hỏi | Có thể khác nhau khi chạy song song? |
| --- | --- | --- |
| **Encounter order** | Phần tử nào đứng trước phần tử nào theo nghĩa logic? | Có thể vẫn giữ nguyên dù xử lý song song |
| **Thứ tự xử lý** | Callback `map`/`filter` cho phần tử nào thực sự chạy trước? | Có; các luồng có thể xử lý không theo encounter order |
| **Thứ tự hành động terminal** | Callback của `forEach`/`forEachOrdered` được thực hiện theo thứ tự nào? | Phụ thuộc terminal operation và nguồn |

Ví dụ một Stream có encounter order `4 → 1 → 3 → 2`. Các phép `map` có thể chạy `3` trước `4` khi song song. Nhưng khi thu thập bằng terminal operation giữ thứ tự, kết quả vẫn có thể là `40, 10, 30, 20` theo thứ tự ban đầu.

```mermaid
flowchart TD
    A["Nguồn List: 4 → 1 → 3 → 2"] --> B["Pipeline song song: map(x → x × 10)"]
    B --> C["Các callback map có thể chạy không theo thứ tự"]
    B --> D["toList: kết quả 40, 10, 30, 20"]
    B --> E["forEachOrdered: hành động 40 → 10 → 30 → 20"]
    B --> F["forEach: không bảo đảm thứ tự hành động"]
```

Đây là nền tảng để hiểu vì sao **thứ tự kết quả có thể xác định**, trong khi **thứ tự chạy của các callback trung gian không xác định**.

## 4. `forEach` làm gì và không hứa hẹn điều gì?

`Stream.forEach(Consumer<? super T> action)` là **terminal operation**: nó yêu cầu tiêu thụ Stream để thực hiện một hành động với các phần tử.

```java
import java.util.List;

List<Integer> values = List.of(4, 1, 3, 2);

values.stream().forEach(System.out::println);
```

Trong cách sử dụng tuần tự quen thuộc này, bạn thường quan sát đầu ra theo thứ tự duyệt danh sách:

```text
4
1
3
2
```

Nhưng hợp đồng `Stream.forEach` được thiết kế cho một hành động **không buộc phải tuân theo encounter order**, đặc biệt khi thực thi song song. Đừng dựa vào một lần in theo thứ tự trong mã tuần tự rồi suy rộng điều đó thành bảo đảm cho `parallelStream()`.

Thử:

```java
values.parallelStream().forEach(System.out::println);
```

Kết quả có thể là `3, 2, 1, 4`, hoặc một thứ tự khác. **Không có một thứ tự đầu ra cố định để ghi thành đáp án.** Runtime được phép thực hiện action của những phần tử khác nhau vào những thời điểm và luồng khác nhau.

Đây không phải lỗi của Stream; đó là lựa chọn API giúp `forEach` không phải trả chi phí duy trì thứ tự khi tác vụ có thể thực thi độc lập.

### 4.1. `List.forEach` không phải `Stream.forEach`

Hai biểu thức này có tên giống nhau nhưng thuộc các API khác nhau:

```java
List<String> codes = List.of("A", "B", "C");

codes.forEach(System.out::println);            // Iterable.forEach
codes.stream().forEach(System.out::println);   // Stream.forEach
codes.parallelStream().forEach(System.out::println);
```

Với một `List` bình thường, `Iterable.forEach` duyệt theo thứ tự lặp của danh sách. `Stream.forEach` thuộc hợp đồng xử lý Stream, trong đó phiên bản song song không bảo đảm encounter order.

Không nên xem lời gọi `collection.forEach` và `collection.parallelStream().forEach` là tương đương chỉ vì đều có từ `forEach`.

## 5. `forEachOrdered` bảo đảm điều gì?

`Stream.forEachOrdered(Consumer<? super T> action)` cũng là **terminal operation**, nhưng nó thực hiện action **theo encounter order nếu Stream có encounter order được xác định**.

```java
import java.util.List;

List<Integer> values = List.of(4, 1, 3, 2);

values.parallelStream().forEachOrdered(System.out::println);
```

Đầu ra theo thứ tự phần tử của `List`:

```text
4
1
3
2
```

Dù pipeline có thể xử lý song song, action dành cho `4` phải được thực hiện trước action dành cho `1`, rồi `3` và `2`.

Điều này **không phải sắp xếp tăng dần**. Nếu cần tăng dần, dùng `sorted()` ở pipeline:

```java
values.parallelStream()
      .sorted()
      .forEachOrdered(System.out::println);
// 1
// 2
// 3
// 4
```

### 5.1. Phạm vi của bảo đảm happens-before

Đối với `forEachOrdered`, Java quy định rằng việc thực hiện action cho một phần tử **happens-before** việc thực hiện action cho phần tử tiếp theo theo thứ tự encounter order.

Cách hiểu thực dụng:

- Các action của `forEachOrdered` được thực hiện **từng phần tử theo thứ tự logic**.
- Runtime vẫn có thể chọn **luồng khác nhau** để thực hiện action của các phần tử khác nhau.
- Bảo đảm happens-before liên quan đến **hành động terminal**; nó không buộc mọi `map`, `filter` và truy xuất nguồn ở phía trước phải chạy tuần tự.

Ví dụ sau ghi số vào `StringBuilder` chỉ nhằm minh họa thứ tự action:

```java
import java.util.stream.IntStream;

StringBuilder trace = new StringBuilder();

IntStream.rangeClosed(1, 5)
        .parallel()
        .forEachOrdered(n -> trace.append(n));

System.out.println(trace); // 12345
```

Ở đây, `StringBuilder` không thread-safe nói chung; ví dụ dựa vào đúng cam kết **các action của `forEachOrdered` diễn ra nối tiếp với quan hệ happens-before**. Điều đó **không** có nghĩa có thể dùng cùng `StringBuilder` từ những callback trung gian chạy song song hoặc từ luồng khác không được đồng bộ.

Với mục tiêu **tạo chuỗi dữ liệu**, cách hợp thành thuần rõ nghĩa hơn là sử dụng `collect` hoặc `Collectors.joining` thay vì tạo side effect vào `StringBuilder` bên ngoài:

```java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

String result = IntStream.rangeClosed(1, 5)
        .parallel()
        .mapToObj(String::valueOf)
        .collect(Collectors.joining());

System.out.println(result); // 12345
```

## 6. `forEachOrdered` không buộc mọi bước trước đó chạy tuần tự

Đây là hiểu nhầm rất phổ biến. Xét:

```java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 6)
        .parallel()
        .map(n -> {
            System.out.println("map: " + n);
            return n * 10;
        })
        .forEachOrdered(n -> System.out.println("out: " + n));
```

Các dòng bắt đầu bằng `out:` được thực hiện theo thứ tự:

```text
out: 10
out: 20
out: 30
out: 40
out: 50
out: 60
```

Tuy nhiên, **không được mong đợi toàn bộ stdout của chương trình đúng bằng khối trên**. Các dòng `map:` có thể xuất hiện theo thứ tự khác, và xen giữa các dòng `out:` vì phép `map` phía trước được xử lý song song.

Quan trọng hơn, nếu `map` cập nhật trạng thái chia sẻ mà không đồng bộ, `forEachOrdered` **không sửa được race condition đã xảy ra ở phía trước**.

```java
// Mã minh họa thiết kế sai; đừng dùng như giải pháp tích lũy.
int[] total = {0};

IntStream.rangeClosed(1, 1_000)
        .parallel()
        .map(n -> {
            total[0] += n; // Race condition: nhiều callback cùng sửa.
            return n;
        })
        .forEachOrdered(n -> { /* không làm gì */ });

// total[0] không có bảo đảm là tổng đúng.
```

Nếu mục tiêu là tính tổng, dùng phép giảm thuần:

```java
int sum = IntStream.rangeClosed(1, 1_000)
        .parallel()
        .sum();

System.out.println(sum); // 500500
```

Khi cần biến đổi dữ liệu, hãy dùng `map`, `filter`, `reduce` hoặc `collect` để trả kết quả, thay vì dùng `forEachOrdered` như một cơ chế chữa lỗi cập nhật biến chung.

## 7. `sorted`, `unordered` và `forEachOrdered` là ba việc khác nhau

Ba công cụ này thường bị nhầm vì đều liên quan đến “order”:

| Công cụ | Vai trò | Có tự tạo thứ tự tăng dần không? |
| --- | --- | --- |
| `sorted()` | Sắp xếp các phần tử theo natural ordering hoặc comparator; tạo encounter order đã sắp xếp | Có, theo tiêu chí sắp xếp |
| `unordered()` | Loại bỏ ràng buộc encounter order của pipeline, **không yêu cầu xáo trộn dữ liệu** | Không |
| `forEachOrdered(action)` | Thực hiện action theo encounter order đang có, nếu được xác định | Không |

Ví dụ với danh sách ban đầu không tăng dần:

```java
List<Integer> values = List.of(30, 10, 20);

values.parallelStream().forEachOrdered(System.out::println);
// 30, 10, 20 (mỗi giá trị một dòng)

values.parallelStream().sorted().forEachOrdered(System.out::println);
// 10, 20, 30
```

Còn với `unordered()`:

```java
values.parallelStream()
      .unordered()
      .forEachOrdered(System.out::println);
// Không có bảo đảm thứ tự 30, 10, 20.
```

`unordered()` là một **gợi ý ngữ nghĩa mạnh** rằng chương trình không cần duy trì thứ tự encounter order. Nó có thể cho phép runtime tối ưu các phép xử lý nhạy thứ tự, nhất là khi song song. Nhưng `unordered()` **không phải hàm shuffle**: ngay cả khi nhiều lần chạy vẫn hiện `30, 10, 20`, ứng dụng không được lấy đó làm hợp đồng.

Nếu muốn kết quả xác định theo một quy tắc, hãy dùng `sorted(comparator)` với một comparator phù hợp thay vì `unordered()` hoặc dựa vào cách `HashSet` lặp phần tử.

### 7.1. Gắn thứ tự cho một nguồn vốn không có thứ tự

`HashSet` không cam kết encounter order, nhưng thao tác `sorted` có thể thiết lập thứ tự sắp xếp cho đầu ra:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<Integer> numbers = new HashSet<>(List.of(30, 10, 20));

numbers.parallelStream()
       .sorted()
       .forEachOrdered(System.out::println);
// 10
// 20
// 30
```

Ở đây, chính `sorted()` định nghĩa thứ tự đầu ra. `forEachOrdered()` chỉ làm cho hành động in tuân theo thứ tự đó.

## 8. `toList` vẫn giữ encounter order ngay cả khi xử lý song song

Muốn tạo một **giá trị kết quả có thứ tự**, không nhất thiết phải tự ghi vào danh sách bên ngoài bằng `forEachOrdered`.

```java
import java.util.List;

List<Integer> source = List.of(40, 10, 30, 20);

List<Integer> scaled = source.parallelStream()
        .map(n -> n / 10)
        .toList();

System.out.println(scaled); // [4, 1, 3, 2]
```

Với nguồn `List` có encounter order và `map` không làm mất thứ tự, `toList` trả danh sách kết quả theo thứ tự encounter order, **không phụ thuộc callback xử lý phần tử nào trước**.

Trong Java 16+, `Stream.toList()` trả danh sách không cho sửa cấu trúc. `Collectors.toList()` không cam kết kiểu hiện thực hay khả năng sửa danh sách; nếu cần `ArrayList` mutable, hãy dùng `Collectors.toCollection(ArrayList::new)`.

Cách **không nên dùng** để thu thập kết quả khi song song:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

source.parallelStream()
      .map(n -> n / 10)
      .forEach(result::add); // Không an toàn: ArrayList bị sửa đồng thời.
```

Lúc này có hai vấn đề độc lập: `ArrayList` không thread-safe cho nhiều lần `add` cùng lúc, và `forEach` không giữ encounter order khi song song.

Ngay cả nếu đổi thành `Collections.synchronizedList(new ArrayList<>())`, chỉ có thao tác thêm được đồng bộ; **thứ tự thêm vẫn không được bảo đảm theo thứ tự nguồn**.

Có thể dùng `forEachOrdered(result::add)` trên một pipeline có thứ tự để hành động thêm diễn ra đúng thứ tự, nhưng **`toList` hoặc collector thích hợp** thường rõ nghĩa và ít phụ thuộc trạng thái bên ngoài hơn.

> **Phân biệt mục tiêu:** Muốn **dữ liệu kết quả** → ưu tiên `map`/`filter`/`collect`/`toList`. Muốn **thực hiện hành động** → xem xét `forEach`/`forEachOrdered` và hợp đồng của hiệu ứng.

## 9. Ví dụ nghiệp vụ hoàn chỉnh: xuất sự kiện theo thứ tự đơn hàng

Giả sử một hệ thống có danh sách sự kiện đã được sắp theo **thứ tự nghiệp vụ**. Yêu cầu là tạo một chuỗi bản ghi xuất để lưu/hiển thị, đồng thời có thể ghi chúng ra một kênh đồng bộ theo đúng thứ tự danh sách.

Mã Java 17 sau có thể chạy độc lập:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

public class EncounterOrderDemo {

    record OrderEvent(long sequence, String orderId, String status) {}

    record ExportLine(long sequence, String text) {}

    static ExportLine formatEvent(OrderEvent event) {
        String status = event.status().toUpperCase(Locale.ROOT);
        return new ExportLine(
                event.sequence(),
                event.orderId() + "," + status
        );
    }

    public static void main(String[] args) {
        List<OrderEvent> events = List.of(
                new OrderEvent(30, "O-03", "paid"),
                new OrderEvent(10, "O-01", "created"),
                new OrderEvent(20, "O-02", "paid")
        );

        // Nguồn List có encounter order: 30 -> 10 -> 20.
        List<ExportLine> inInputOrder = events.parallelStream()
                .map(EncounterOrderDemo::formatEvent)
                .toList();

        System.out.println(inInputOrder);
        // [ExportLine[sequence=30, text=O-03,PAID],
        //  ExportLine[sequence=10, text=O-01,CREATED],
        //  ExportLine[sequence=20, text=O-02,PAID]]

        // Định nghĩa encounter order mới theo số thứ tự nghiệp vụ.
        List<ExportLine> bySequence = events.parallelStream()
                .sorted(Comparator.comparingLong(OrderEvent::sequence))
                .map(EncounterOrderDemo::formatEvent)
                .toList();

        System.out.println(bySequence);
        // [ExportLine[sequence=10, text=O-01,CREATED],
        //  ExportLine[sequence=20, text=O-02,PAID],
        //  ExportLine[sequence=30, text=O-03,PAID]]

        // In lần lượt theo thứ tự vừa tạo.
        bySequence.parallelStream()
                .forEachOrdered(line -> System.out.println(line.text()));
        // O-01,CREATED
        // O-02,PAID
        // O-03,PAID
    }
}
```

### 9.1. Ba quyết định tách biệt

1. **`events` có encounter order theo vị trí danh sách**, ở đây là `30 → 10 → 20`. Điều đó không có nghĩa danh sách đã sắp đúng số thứ tự nghiệp vụ.
2. **`sorted` thiết lập thứ tự theo `sequence`**, nên kết quả `bySequence` là `10 → 20 → 30`. `toList` giữ thứ tự ấy dù `map` có thể chạy song song.
3. **`forEachOrdered` thực hiện thao tác in** theo encounter order của `bySequence`. Nếu chỉ cần dữ liệu xuất, không cần thực hiện bước in; danh sách đã có thứ tự phù hợp.

Mô hình này tách **quyết định thuần** (chọn và sắp thứ tự bản ghi) khỏi **tác dụng phụ** (ghi ra đầu ra). Đây là một nguyên tắc của phong cách **functional core, imperative shell**.

### 9.2. Nếu nhiều sự kiện có cùng sequence?

`Comparator.comparingLong(OrderEvent::sequence)` chỉ phân biệt giá trị `sequence`. Nếu cần thứ tự xác định tuyệt đối theo nghiệp vụ, phải bổ sung tiêu chí phá hòa, chẳng hạn `orderId`:

```java
Comparator<OrderEvent> bySequenceThenId =
        Comparator.comparingLong(OrderEvent::sequence)
                  .thenComparing(OrderEvent::orderId);
```

Đừng ngầm giả định “danh sách đầu vào luôn duy nhất” nếu tính đúng của bản xuất phụ thuộc vào điều đó. Dữ liệu đầu vào có bất biến nào (không trùng sequence, không thiếu orderId, không thiếu status) cần được kiểm tra ở ranh giới thích hợp.

## 10. Short-circuit, limit và findFirst cũng liên quan encounter order

Encounter order không chỉ ảnh hưởng `forEachOrdered`. Nhiều thao tác khác cũng có hợp đồng phụ thuộc việc Stream được sắp thứ tự hay không.

### 10.1. `limit` trên stream có thứ tự

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> firstFive = IntStream.rangeClosed(1, 100)
        .parallel()
        .limit(5)
        .boxed()
        .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
```

Nguồn `IntStream.rangeClosed` có encounter order. `limit(5)` phải chọn **năm phần tử đầu theo encounter order**, ngay cả khi pipeline chạy song song.

Khi thứ tự không cần thiết:

```java
List<Integer> anyFive = IntStream.rangeClosed(1, 100)
        .parallel()
        .unordered()
        .limit(5)
        .boxed()
        .toList();

// Chỉ dựa vào việc có tối đa 5 phần tử từ nguồn.
// Không được khẳng định luôn là [1, 2, 3, 4, 5].
```

`unordered()` có thể giúp giảm chi phí duy trì thứ tự khi kết hợp `limit` trong pipeline song song, nhưng chỉ nên dùng nếu nghiệp vụ **thật sự không cần “năm phần tử đầu”**.

### 10.2. `findFirst` và `findAny`

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.rangeClosed(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findFirst();

OptionalInt any = IntStream.rangeClosed(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findAny();

System.out.println(first.orElseThrow()); // 7
// any.orElseThrow() là bội của 7 trong miền 1..100;
// không bảo đảm là bội nào.
```

`findFirst` phải tôn trọng encounter order của nguồn có thứ tự. `findAny` được phép chọn phần tử phù hợp bất kỳ và hữu ích khi không cần duy trì ràng buộc “đầu tiên”.

### 10.3. `distinct` và encounter order

`distinct()` loại các phần tử bằng nhau theo `equals`. Với stream có thứ tự, kết quả giữ **lần xuất hiện đầu tiên** của mỗi giá trị:

```java
List<Integer> distinct = List.of(3, 1, 3, 2, 1)
        .parallelStream()
        .distinct()
        .toList();

System.out.println(distinct); // [3, 1, 2]
```

Khi bỏ yêu cầu thứ tự với `unordered()`, runtime có thể linh hoạt hơn trong cách giữ đại diện của các phần tử trùng và thứ tự kết quả. Không dùng lựa chọn ấy nếu “lần xuất hiện đầu” có ý nghĩa nghiệp vụ.

## 11. Thứ tự callback không phải thứ tự hoàn tất bên ngoài

`forEachOrdered` cung cấp thứ tự **thực hiện action trong Java**. Nó không thể tự bảo đảm rằng một dịch vụ bên ngoài **hoàn tất công việc** đúng thứ tự nếu action chỉ khởi chạy công việc bất đồng bộ.

Ví dụ:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> messages = List.of("first", "second", "third");

messages.parallelStream().forEachOrdered(message -> {
    // Chỉ lên lịch công việc, không chờ nó hoàn tất!
    CompletableFuture.runAsync(() -> sendMessage(message));
});
```

Ở đây `sendMessage` tượng trưng cho một API gửi thông điệp do ứng dụng cung cấp. `forEachOrdered` chỉ bảo đảm các action **gọi `runAsync`** theo thứ tự encounter order; các công việc được lên lịch có thể chạy và hoàn tất theo thứ tự khác. Khi terminal operation kết thúc, các công việc bất đồng bộ thậm chí có thể vẫn đang chạy.

Nếu hệ thống yêu cầu gửi tuần tự **và phải chờ kết quả từng lần gửi trước khi bắt đầu lần sau**, cần điều phối từng tác vụ và chờ chúng hoàn tất theo hợp đồng:

```java
// Ví dụ: sendMessage là thao tác đồng bộ,
// trả về chỉ khi đã hoàn tất công việc mà nó cam kết.
for (String message : messages) {
    sendMessage(message);
}
```

Nếu `sendMessage` trả `CompletableFuture`, ứng dụng cần chuỗi phụ thuộc như `thenCompose` hoặc cơ chế hàng đợi/worker tuần tự phù hợp, đồng thời có chính sách xử lý lỗi, timeout và retry. Dùng `forEachOrdered` đơn thuần **không** biến tác vụ async thành một workflow chờ đợi có thứ tự.

Với các hệ thống email, mạng hoặc message broker, còn phải phân biệt:

- Thứ tự **khởi tạo yêu cầu**.
- Thứ tự **hoàn tất xử lý** của từng yêu cầu.
- Thứ tự **người nhận quan sát được** ở hệ thống ngoài.

Không nên đánh đồng ba mức này. Nếu thứ tự giao hàng là bất biến quan trọng, cơ chế phân phối bên ngoài phải cung cấp hợp đồng phù hợp.

## 12. Chi phí duy trì thứ tự trong pipeline song song

Với pipeline song song, việc không cần giữ thứ tự thường giúp runtime phân chia và gộp công việc linh hoạt hơn. Trong khi đó, `forEachOrdered` phải phối hợp để thực hiện action theo encounter order.

Hệ quả có thể có:

- **Ít cơ hội chạy action song song** hơn so với `forEach`.
- Có thể tăng chi phí đồng bộ hoặc đệm kết quả để bảo toàn thứ tự.
- Lợi ích của xử lý song song phía trước vẫn có thể tồn tại nếu các phép biến đổi đủ nặng.
- Với dữ liệu nhỏ, chi phí parallel stream có thể lớn hơn lợi ích, bất kể dùng terminal nào.

Không có định luật “`forEachOrdered` luôn chậm hơn `forEach`” cho mọi bài toán. Nếu action bản chất là I/O chậm hoặc mỗi phần tử rất nhẹ, chi phí và mô hình hoạt động có thể hoàn toàn khác. Hãy **đo đạc bằng dữ liệu thực tế** trước khi tối ưu.

Nếu nghiệp vụ không cần thứ tự, có thể dùng `forEach` với action độc lập, thread-safe và hiểu rằng thứ tự xảy ra không xác định. Nếu nghiệp vụ cần thứ tự, đừng hy sinh tính đúng chỉ để mong đạt hiệu năng song song.

## 13. Cách kiểm thử để không phụ thuộc lịch chạy song song

Một kiểm thử tốt phải kiểm tra **hợp đồng**, không kiểm tra một thứ tự tình cờ.

### 13.1. Kiểm thử `forEachOrdered` trên nguồn có thứ tự

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> encountered = new ArrayList<>();

List.of(4, 1, 3, 2)
    .parallelStream()
    .forEachOrdered(encountered::add);

if (!encountered.equals(List.of(4, 1, 3, 2))) {
    throw new AssertionError("Encounter order was not preserved");
}
```

Việc ghi lần lượt vào `encountered` ở đây an toàn theo hợp đồng action của `forEachOrdered`; không có callback trung gian hay luồng ngoài khác cùng sửa danh sách. Tuy nhiên, **trong mã nghiệp vụ nên ưu tiên `toList`** nếu chỉ muốn danh sách kết quả.

### 13.2. Kiểm thử `forEach` song song theo tập kết quả

Nếu dùng `forEach` song song chỉ để quan sát hành động, không nên viết kiểm thử khẳng định thứ tự cụ thể:

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<Integer> seen =
        new ConcurrentLinkedQueue<>();

List.of(4, 1, 3, 2)
    .parallelStream()
    .forEach(seen::add);

// Không kiểm tra seen.equals(List.of(4, 1, 3, 2)).
// Nếu thứ tự không có ý nghĩa, kiểm tra tập giá trị thay vì thứ tự:
if (!seen.containsAll(List.of(4, 1, 3, 2)) ||
    seen.size() != 4) {
    throw new AssertionError("Missing element");
}
```

Ví dụ này dùng `ConcurrentLinkedQueue` vì các action có thể chạy ở nhiều luồng. Cách kiểm tra này phù hợp với dữ liệu ví dụ **không có phần tử trùng**. Nếu dữ liệu có trùng, cần kiểm tra cả số lần xuất hiện từng giá trị, chẳng hạn sắp xếp danh sách quan sát rồi so với danh sách mong muốn.

Trong code sản phẩm, đừng dùng một collection ngoài để tự thu thập nếu `toList`/`collect` đã diễn đạt được kết quả.

### 13.3. Không kiểm thử “map phải chạy trước filter theo từng log”

Trong stream tuần tự, quan sát log có thể giúp hiểu chương trình. Nhưng trong stream song song, các callback khác nhau có thể chạy trên nhiều luồng và interleave. Một số pipeline còn có tối ưu hóa bỏ qua những thao tác không cần thiết khi tính kết quả. Vì thế kiểm thử số lần gọi/ thứ tự gọi của callback trung gian không nên thay thế kiểm thử **giá trị cuối và các bất biến**.

## 14. Những nhầm lẫn thường gặp

**“`forEachOrdered` luôn sắp xếp tăng dần.”** Không. Nó giữ encounter order đang có; muốn sắp xếp thì thêm `sorted()` với tiêu chí phù hợp.

**“`forEach` trên `parallelStream` vẫn giữ thứ tự của `List`.”** Không. Nguồn có thứ tự không ép terminal `forEach` tôn trọng thứ tự đó khi xử lý song song.

**“`forEachOrdered` khiến toàn bộ pipeline thành tuần tự.”** Không. Nó ràng buộc thứ tự **terminal action**; các thao tác trung gian vẫn có thể được thực hiện song song.

**“`forEachOrdered` luôn chạy một luồng Java cố định.”** Không. Runtime có thể chọn các luồng khác nhau; hợp đồng quan trọng là thứ tự và quan hệ happens-before giữa action kế tiếp nhau.

**“`HashSet.stream().forEachOrdered` sẽ in theo thứ tự thêm vào set.”** Không. `HashSet` không bảo đảm encounter order, nên không có thứ tự chèn bắt buộc để `forEachOrdered` bảo vệ.

**“`unordered()` xáo trộn dữ liệu như `shuffle`.”** Không. Nó loại yêu cầu encounter order; thứ tự quan sát có thể vẫn giống như trước trong một lần chạy.

**“`parallelStream().toList()` trả các phần tử theo thứ tự hoàn tất `map`.”** Không. Với nguồn có encounter order và pipeline giữ thứ tự, `toList` bảo toàn encounter order, không phải thứ tự lịch xử lý.

**“Đổi `forEach` thành `forEachOrdered` là hết race condition.”** Không. Nếu race nằm trong `map` hoặc có luồng bên ngoài sửa cùng trạng thái, terminal không tự giải quyết.

**“`forEachOrdered` đảm bảo email đến theo thứ tự.”** Không. Nó điều khiển thứ tự gọi action ở phía Java; thứ tự xử lý và giao nhận bên ngoài có thể khác.

**“Dùng `Collections.synchronizedList` trong `forEach` song song vừa an toàn vừa giữ thứ tự.”** Chỉ có khả năng đồng bộ thao tác thêm, không bảo đảm thứ tự thêm theo encounter order. Khi cần dữ liệu kết quả, dùng collector hoặc `toList`.

## 15. Bài tập vận dụng

### Bài 1 — Dự đoán và giải thích thứ tự

Cho:

```java
List<Integer> values = List.of(9, 2, 7, 4);

values.parallelStream().forEach(System.out::println);
values.parallelStream().forEachOrdered(System.out::println);
values.parallelStream().sorted().forEachOrdered(System.out::println);
```

Hãy nêu điều gì được bảo đảm về từng lời gọi. **Gợi ý đáp án:** lời gọi đầu không bảo đảm thứ tự in; lời gọi thứ hai in `9, 2, 7, 4`; lời gọi thứ ba in `2, 4, 7, 9` (mỗi giá trị một dòng). Không đoán một thứ tự cố định cho lời gọi đầu.

### Bài 2 — Nguồn nào có encounter order?

Xét các nguồn: `ArrayList`, `LinkedHashSet`, `HashSet`, `TreeSet`, `IntStream.range` và `HashMap.entrySet()`. Hãy phân loại nguồn có/không có encounter order được bảo đảm. Với `HashSet`, hãy thiết kế một pipeline cho kết quả tăng dần mà không dựa vào thứ tự nội bộ của set.

**Gợi ý:** `hashSet.stream().sorted().toList()` nếu phần tử có thứ tự tự nhiên hoặc có comparator phù hợp.

### Bài 3 — `forEachOrdered` có sửa thứ tự `map` không?

Dự đoán những dòng bắt đầu bằng `result:` trong đoạn mã sau, đồng thời giải thích vì sao không thể khẳng định thứ tự của các dòng `processing:`:

```java
IntStream.rangeClosed(1, 4)
        .parallel()
        .map(n -> {
            System.out.println("processing: " + n);
            return n * n;
        })
        .forEachOrdered(n -> System.out.println("result: " + n));
```

**Đáp án:** thứ tự các action `result:` là `1, 4, 9, 16`. Nhưng các dòng `processing:` có thể chạy xen kẽ, theo thứ tự khác; việc chèn log vào `map` không phải là mẫu thiết kế thuần.

### Bài 4 — Chọn terminal operation

Bạn cần tạo một `List<String>` chứa mã đơn hàng sau khi `filter` và `map`, giữ thứ tự danh sách nguồn dù muốn xử lý phần tử song song. Hãy chọn giữa `forEach(result::add)`, `forEachOrdered(result::add)` và `toList()`. Giải thích vì sao cách bạn chọn tránh trạng thái dùng chung.

**Gợi ý đáp án:** `toList()` là lựa chọn trực tiếp, hợp đồng đầu ra rõ ràng, bảo toàn encounter order trên nguồn có thứ tự và không cần danh sách mutable bên ngoài.

### Bài 5 — `unordered` và phần tử “đầu tiên”

```java
List<Integer> first = IntStream.rangeClosed(1, 100)
        .parallel()
        .limit(5)
        .boxed()
        .toList();

List<Integer> any = IntStream.rangeClosed(1, 100)
        .parallel()
        .unordered()
        .limit(5)
        .boxed()
        .toList();
```

Hãy cho biết phép tính nào luôn lấy năm phần tử đầu theo encounter order. Nếu nghiệp vụ là “chọn năm bản ghi bất kỳ để lấy mẫu” thì có thể cân nhắc phép tính nào? Có thể gọi `unordered()` là một phép lấy mẫu ngẫu nhiên công bằng không?

**Đáp án định hướng:** `first` lấy `[1, 2, 3, 4, 5]`. `any` không cam kết chọn năm phần tử đầu, nhưng **không phải thuật toán lấy mẫu ngẫu nhiên công bằng**; nếu cần random sampling thật, hãy dùng thuật toán có hợp đồng phân phối xác suất phù hợp.

### Bài 6 — I/O bất đồng bộ

Một pipeline dùng `forEachOrdered` để gọi `CompletableFuture.runAsync(() -> send(message))`. Vì sao thao tác này vẫn có thể khiến thông điệp hoàn tất không đúng thứ tự? Hãy đề xuất dùng thao tác gửi đồng bộ và chờ hoàn tất từng lần, hoặc xây chuỗi `thenCompose` với chính sách lỗi rõ ràng.

### Bài 7 — Thiết kế báo cáo thứ tự sự kiện

Cho danh sách sự kiện có `sequence` là `20, 10, 30` và mã tương ứng. Thiết kế:

1. Một pipeline thuần trả `List<ExportLine>` đã sắp theo `sequence`.
2. Một ranh giới I/O xuất bản ghi theo encounter order.
3. Một kiểm thử không phụ thuộc vào lịch chạy của các callback trung gian.

Giải thích vì sao việc dùng `forEachOrdered` để in không thay thế được tiêu chí `sorted` trong bước tính dữ liệu.

## 16. Tổng kết

**Encounter order** là thứ tự logic của phần tử do nguồn và pipeline xác định. `forEach` thực hiện action mà không buộc bảo toàn thứ tự trong parallel stream; `forEachOrdered` thực hiện action theo encounter order nếu có, với bảo đảm happens-before giữa các action kế tiếp. Cả hai đều là **terminal operation mang ý nghĩa hành động**.

Ba quy tắc thực dụng cần nhớ:

1. **Muốn kết quả dữ liệu có thứ tự:** giữ nguồn có encounter order, sắp xếp khi nghiệp vụ cần, rồi dùng `toList`/`collect`.
2. **Muốn thực hiện một hiệu ứng theo thứ tự phần tử:** dùng `forEachOrdered` trên stream có encounter order, nhưng hiểu rằng phép xử lý phía trước vẫn có thể song song.
3. **Muốn bảo đảm thứ tự hoàn tất I/O hoặc giao nhận ở hệ thống ngoài:** cần một hợp đồng điều phối, chờ hoàn tất và xử lý lỗi thích hợp, không chỉ dựa vào `forEachOrdered`.

Khi tách **phép biến đổi dữ liệu thuần** khỏi **hành động có tác dụng phụ**, ta có thể tận dụng Stream API và song song hóa ở những nơi hợp lý mà không phải đánh đổi tính đúng đắn của thứ tự nghiệp vụ.
