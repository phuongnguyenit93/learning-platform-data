# Thực thi lười và quy tắc sử dụng Stream một lần

Trong **DATA_PROCESSING**, một pipeline xử lý dữ liệu thường cần chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Java Stream API cho phép mô tả một chuỗi thao tác như `filter`, `map` và `collect` ngắn gọn, nhưng kết quả thực thi phụ thuộc vào **hai quy tắc nền tảng**: phần lớn thao tác trung gian được **thực thi lười** (*lazy evaluation*), và **mỗi đối tượng `Stream` là một luồng xử lý một lần** (*one-shot / single-use*). Người mới học dễ nhầm việc khai báo pipeline với việc đã xử lý dữ liệu, hoặc giữ một biến Stream rồi dùng để tạo hai báo cáo khác nhau.

Bài thuộc chương **Java Stream** giải thích chính xác khi nào dữ liệu được duyệt, vì sao nhiều thao tác không chạy ngay, quy tắc kích hoạt bằng thao tác kết thúc (*terminal operation*), ngoại lệ khi stream đã tiêu thụ hoặc đóng, cách tạo lại stream an toàn và mối liên hệ với Collections, file I/O, kiểm thử, batch, streaming phân tán. Ví dụ sử dụng **Java 17**, phân biệt rõ Stream API trong một JVM với hệ thống luồng sự kiện vận hành lâu dài.

**Ghi nhớ trước:** *Stream là mô tả một quá trình duyệt/tính toán chứ không phải một collection chứa sẵn kết quả*. Khai báo pipeline không đồng nghĩa chạy nó; sau khi chạy một terminal operation, **không dùng lại cùng đối tượng Stream**. Muốn tính kết quả khác, tạo **Stream mới** từ nguồn còn hợp lệ hoặc lưu **kết quả đã vật chất hóa**.

## 1. Phân biệt collection, nguồn dữ liệu và Stream pipeline

Xét danh sách bản ghi:

~~~java
List<Integer> amounts = List.of(50, 120, 200, 80);
~~~

Một collection như `List` lưu các phần tử và thường có thể được duyệt nhiều lần:

~~~java
for (int value : amounts) {
    System.out.println(value);
}
for (int value : amounts) {
    System.out.println(value);
}
~~~

Tạo Stream từ collection:

~~~java
Stream<Integer> source = amounts.stream();
~~~

Điều này **không** sao chép toàn bộ collection thành một kết quả mới và không mặc định khởi chạy mọi phép biến đổi. `source` là một **đối tượng luồng** mô tả nguồn và khả năng tạo pipeline duyệt một lần.

| Đối tượng | Chứa gì về mặt khái niệm? | Có thể dùng lại trực tiếp? | Khi nào tính toán? |
|---|---|---|---|
| `List<T>` | Phần tử trong bộ sưu tập | Thường có, tùy trạng thái/mutability | Khi thao tác collection hoặc được duyệt |
| `Stream<T>` | Nguồn + chuỗi stage xử lý | **Không**, mỗi stream một lần | Khi terminal operation kích hoạt duyệt |
| `Supplier<Stream<T>>` | Hàm **tạo Stream mới** | Có thể gọi nhiều lần nếu nguồn còn dùng được | Mỗi lần lấy stream rồi chạy terminal |
| `List<T>` từ `toList()` | Kết quả đã được vật chất hóa | Có thể đọc/duyệt nhiều lần | Sau khi terminal `toList` hoàn tất |
| `Stream<String>` từ `Files.lines` | Dòng văn bản + tài nguyên file cần đóng | **Không** | Đọc dữ liệu lúc terminal; đóng tài nguyên khi xong |

**Lưu ý về từ “lười”:** nguồn có thể làm công việc ngay trong lúc **tạo** stream (ví dụ mở file, khởi tạo spliterator, kiểm tra tham số). Không được suy “không có bất kỳ I/O hay lỗi nào trước terminal”. Quy tắc đúng là **phần lớn thao tác trung gian không duyệt, biến đổi hoặc tiêu thụ các phần tử cho đến khi terminal bắt đầu**.

## 2. Pipeline gồm source, intermediate operations và terminal operation

~~~text
Source                     Intermediate stages                 Terminal
List.of(50,120,200,80) -> filter(x>=100) -> map(x*2) -> sorted() -> toList()
                            lazy             lazy       lazy      executes
~~~

Ba nhóm:

1. **Source:** collection, array, `Stream.of`, `IntStream.range`, `Files.lines`, `Stream.iterate`, `Stream.generate`, nguồn custom `Spliterator`.
2. **Intermediate operations:** `filter`, `map`, `flatMap`, `distinct`, `sorted`, `peek`, `limit`, `skip`, `takeWhile`, `dropWhile`, `mapToInt` … tạo ra **Stream mới** mô tả stage tiếp theo.
3. **Terminal operations:** `toList`, `collect`, `count`, `reduce`, `forEach`, `findFirst`, `anyMatch`, `allMatch`, `noneMatch`, `min`, `max`, `sum` trên primitive stream, và một số toán tử khác. Terminal **khởi động thực thi pipeline nếu cần** và khiến stream không còn dùng lại được.

Ví dụ:

~~~java
List<Integer> amounts = List.of(50, 120, 200, 80);

Stream<Integer> selected = amounts.stream()
        .filter(n -> n >= 100)
        .map(n -> n * 2);

// Tới đây chưa tạo List kết quả và filter/map
// thường chưa được gọi cho từng n.

List<Integer> result = selected.toList();
// result = [240, 400]
~~~

`selected` không phải một list lười đang giữ `[240,400]`; nó là stream chưa tiêu thụ. Sau `selected.toList()`, **`selected` đã được sử dụng**.

### Source có thể là một pipeline từ nguồn khác

~~~java
Stream<Integer> s1 = amounts.stream();
Stream<Integer> s2 = s1.filter(x -> x >= 100);
~~~

`s2` là một stream khác mô tả stage kế tiếp, nhưng **`s1` đã được liên kết để tạo pipeline**, và không được coi `s1` như một nhánh có thể tiếp tục dùng độc lập. Đừng tạo hai nhánh bằng cách gọi `s1.filter(...)` và `s1.map(...)`; việc dùng lại stream upstream có thể ném `IllegalStateException`.

## 3. Thực thi lười: lambda chưa chạy ở thời điểm khai báo

~~~java
List<Integer> nums = List.of(1, 2, 3);

Stream<Integer> pipeline = nums.stream()
        .filter(n -> {
            System.out.println("filter " + n);
            return n % 2 == 1;
        })
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        });

System.out.println("PIPELINE_READY");
// Chưa in "filter" hoặc "map" trong ví dụ này.

List<Integer> result = pipeline.toList();
System.out.println(result);
~~~

Theo cách đánh giá pipeline tuần tự thông thường, quan sát:

~~~text
PIPELINE_READY
filter 1
map 1
filter 2
filter 3
map 3
[10, 30]
~~~

Từ đây rút ra:

- Việc gọi `filter(...)` và `map(...)` **chưa** duyệt mọi phần tử.
- Các lambda chỉ được gọi khi terminal `toList()` yêu cầu duyệt nguồn.
- Khi thực thi, các stage thường được **fuse** theo từng phần tử: lọc 1 rồi biến đổi 1, sau đó mới đến 2; **không phải** luôn xử lý hết filter rồi mới làm map.
- Một phần tử bị filter loại (2) **không chạy map**.
- Nếu không có terminal operation, kết quả thường **không được tính**.

**Giới hạn của ví dụ:** `System.out.println` trong lambda là side effect để quan sát. Trong production không nên dựa vào **số lần gọi, thứ tự gọi, hoặc việc luôn gọi mọi lambda** để tạo tác dụng nghiệp vụ; Stream implementation có thể tối ưu và bỏ stage không cần thiết cho một số terminal operation.

## 4. Intermediate operations không tự materialize dữ liệu

Hai câu lệnh trông gần giống nhau nhưng ý nghĩa khác:

~~~java
Stream<String> normalizedStream = records.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty());

List<String> normalizedList = records.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
~~~

**`normalizedStream`:** có một pipeline chưa materialize; cần terminal để lấy kết quả, chỉ tiêu thụ một lần.

**`normalizedList`:** đã duyệt và tạo ra List kết quả; có thể duyệt lại nhiều lần, truyền sang những bước cần dùng chung. `Stream.toList()` trả về **List không cho sửa** (không nên giả định concrete implementation của List).

### “Intermediate trả về Stream” không có nghĩa nó rẻ

Một số thao tác trung gian **stateful** cần giữ dữ liệu:

| Intermediate | Đặc điểm khi thực thi | Hệ quả |
|---|---|---|
| `map` | Biến đổi phần tử, thường stateless | Có thể xử lý từng phần tử |
| `filter` | Chọn phần tử, thường stateless | Có thể bỏ sớm những phần tử không hợp lệ |
| `flatMap` | Mỗi phần tử sinh một stream con | Cần quản lý fanout, tài nguyên và thứ tự |
| `distinct` | Cần theo dõi các phần tử đã gặp | Có thể dùng nhiều bộ nhớ |
| `sorted` | Cần biết toàn bộ hoặc đủ tập để sắp xếp | Có thể buffer lớn trước khi phát phần tử đã sort |
| `limit` | Short-circuit nếu đủ phần tử theo encounter order/semantics | Có thể ngừng duyệt sớm |
| `skip` | Bỏ một số phần tử đầu theo semantics | Có thể phải duyệt qua các phần tử bị skip |
| `takeWhile` | Dừng theo điều kiện trong stream có thứ tự | Thích hợp dữ liệu đã sắp theo mốc |
| `dropWhile` | Bỏ tiền tố theo điều kiện trong stream có thứ tự | Không phải filter toàn bộ dữ liệu |

**Lười không đồng nghĩa dùng O(1) bộ nhớ.** Một `sorted` trên hàng triệu records có thể cần lưu rất nhiều phần tử khi terminal kích hoạt, dù `sorted()` tự nó trả lại ngay một Stream object.

## 5. Terminal operation kích hoạt pipeline nhưng có thể dừng sớm

Ví dụ cần tìm xem **có đơn hàng không hợp lệ hay không**, không cần tính cả tập:

~~~java
boolean anyInvalid = amounts.stream()
        .peek(x -> System.out.println("inspect " + x))
        .anyMatch(x -> x < 0);
~~~

`anyMatch` là **short-circuiting terminal**: nếu tìm thấy một phần tử âm, không cần duyệt mọi phần tử tiếp theo. Ngược lại, nếu không có phần tử âm, một stream hữu hạn thường phải xét đủ để trả `false`.

Các terminal operation đáng chú ý:

| Terminal | Có thể short-circuit? | Kết quả |
|---|---|---|
| `anyMatch(predicate)` | Có, khi có phần tử khớp | `boolean` |
| `allMatch(predicate)` | Có, khi có phần tử không khớp | `boolean` |
| `noneMatch(predicate)` | Có, khi có phần tử khớp | `boolean` |
| `findFirst()` | Có, cần phần tử đầu theo encounter order | `Optional<T>` |
| `findAny()` | Có, có thể lấy bất kỳ phần tử hợp lệ | `Optional<T>` |
| `limit(n).toList()` | Có thể ngừng sau n phần tử cần thiết | `List<T>` |
| `toList()` | Thường cần toàn bộ dữ liệu sẽ xuất | `List<T>` |
| `collect(...)` | Thường duyệt toàn bộ phần tử cần collect | Kết quả collector |
| `reduce(...)` | Thường duyệt đủ để tổng hợp | Giá trị/Optional |
| `count()` | Có thể tối ưu mà không gọi mọi stage | `long` |

**Đặc biệt với `count()`:** nếu nguồn là collection có kích thước đã biết, và một số intermediate operations được xác định không làm thay đổi số lượng phần tử, implementation có thể biết count **mà không cần duyệt từng phần tử**. Vì vậy `peek` hoặc `map` chỉ để ghi log không phải cơ chế bảo đảm “mỗi record phải được kiểm toán”.

### Ví dụ quan trọng về tối ưu

~~~java
long count = List.of("A", "B", "C").stream()
        .peek(x -> System.out.println("peek " + x))
        .count();

System.out.println(count);
~~~

Theo đặc tả Java Stream API, việc xác định kích thước có thể cho phép `count()` trả về `3` **mà không thực thi `peek`**. Không dựa vào câu lệnh `println` trong `peek` để ghi log audit hay gửi side effect.

## 6. Quy tắc chỉ sử dụng một lần: stream đã tiêu thụ

~~~java
List<Integer> nums = List.of(10, 20, 30);
Stream<Integer> stream = nums.stream();

long count = stream.count();  // terminal lần đầu: 3

long sum = stream.mapToInt(Integer::intValue).sum();
// KHÔNG hợp lệ: stream đã được tiêu thụ.
~~~

Với các implementation thông thường, lần dùng lại sẽ ném:

~~~text
java.lang.IllegalStateException:
stream has already been operated upon or closed
~~~

**Đừng phụ thuộc chính xác vào thông báo lỗi hoặc việc mọi implementation đều phát hiện được mọi lần dùng sai.** Hợp đồng của Stream là **không tái sử dụng**; ngoại lệ có thể được phát hiện theo implementation và thời điểm, nhưng ứng dụng phải tránh việc reuse ngay từ thiết kế.

### “Tiêu thụ” không cần duyệt tới cuối

~~~java
Stream<Integer> s = Stream.of(1, 2, 3);
boolean found = s.anyMatch(x -> x == 1);
~~~

Dù terminal dừng ngay sau phần tử đầu trong một pipeline tuần tự, `s` **vẫn đã bị tiêu thụ**. Hai phần tử còn lại không có nghĩa phần còn lại có thể được lấy qua `s` như một cursor.

### Terminal trả `Optional` cũng tiêu thụ stream

~~~java
Stream<String> s = Stream.of("A", "B");
Optional<String> first = s.findFirst();
// Không được dùng s.findAny() nữa.
~~~

**Quy tắc áp dụng theo đối tượng `Stream`**, không theo số phần tử đã đọc, giá trị trả về hay việc đầu ra là `Optional.empty()`.

## 7. Sử dụng một terminal cho nhiều aggregate khi có thể

Một sai lầm quen thuộc:

~~~java
Stream<Order> s = orders.stream();
long count = s.filter(Order::isValid).count();
BigDecimal total = s.filter(Order::isValid)
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
// Lần thứ hai sử dụng cùng s là sai.
~~~

Nếu dữ liệu đủ nhỏ và cần nhiều lần duyệt, có thể materialize một danh sách đã lọc:

~~~java
List<Order> valid = orders.stream()
        .filter(Order::isValid)
        .toList();

long count = valid.size();
BigDecimal total = valid.stream()
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Ở đây hai lần gọi `valid.stream()` tạo ra **hai stream khác nhau** từ List, không phải dùng lại một stream. Đánh đổi: materialize giữ dữ liệu trong bộ nhớ và có thể tốn chi phí; cần cân nhắc với tập lớn.

Có thể dùng **một terminal collector** cho nhiều thống kê nếu kiểu dữ liệu và phép gộp cho phép (minh họa trong thân một phương thức, với các kiểu `Order` và `Summary` cục bộ):

~~~java
record Order(BigDecimal amount, boolean valid) {}
record Summary(long count, BigDecimal total) {}

class SummaryBox {
    long count;
    BigDecimal total = BigDecimal.ZERO;
}

List<Order> orders = List.of(
        new Order(new BigDecimal("100.00"), true),
        new Order(new BigDecimal("20.00"), false),
        new Order(new BigDecimal("30.00"), true));

Summary summary = orders.stream()
        .filter(Order::valid)
        .collect(
                Collector.of(
                        () -> new SummaryBox(),
                        (box, order) -> {
                            box.count++;
                            box.total = box.total.add(order.amount());
                        },
                        (a, b) -> {
                            a.count += b.count;
                            a.total = a.total.add(b.total);
                            return a;
                        },
                        box -> new Summary(box.count, box.total)
                )
        );
~~~

Trong đoạn minh họa này, mỗi lần `Collector` cần accumulator, supplier tạo một `SummaryBox` mới; count và total được kết hợp tại combiner. Để có một chương trình Java 17 chạy độc lập với `main`, xem mục 9. **Không được chia sẻ một accumulator mutable bên ngoài collector** giữa nhiều stream/thread.

## 8. Tạo Stream mới đúng cách: collection, factory và Supplier

Cách đơn giản nhất:

~~~java
List<String> raw = List.of("  VN ", " SG", "VN ");

long n = raw.stream()
        .map(String::trim)
        .filter(x -> !x.isEmpty())
        .count();

List<String> unique = raw.stream()
        .map(String::trim)
        .distinct()
        .toList();
~~~

Mỗi `raw.stream()` là **một stream mới**. Không có lỗi reuse.

Nếu muốn tái dùng **mô tả pipeline**:

~~~java
Supplier<Stream<String>> normalizedFactory =
        () -> raw.stream()
                .map(String::trim)
                .filter(x -> !x.isEmpty());

long count = normalizedFactory.get().count();
List<String> values = normalizedFactory.get().toList();
~~~

Mỗi `get()` cần trả về một đối tượng **mới và nguồn có thể duyệt lại**. Supplier chỉ lưu một stream đã tạo trước là **sai**:

~~~java
Stream<String> shared = raw.stream();

// SAI: get() luôn trả cùng shared Stream object.
Supplier<Stream<String>> wrong = () -> shared;
~~~

### Supplier không tự tạo snapshot

Nếu `raw` là danh sách mutable và bị thay đổi giữa hai lần `get()`, kết quả có thể khác nhau. Supplier cũng không thể tái tạo bản ghi nếu nguồn là socket, consumer log position đã vượt hay file đã bị xóa.

Muốn replay cùng dữ liệu:

- Giữ `List.copyOf(...)` hoặc một snapshot bất biến với các phần tử cũng phải được kiểm soát tính bất biến.
- Hoặc giữ file/object version, source ranges, schema/rule/reference version có khả năng đọc lại.
- Với stream sự kiện, cần cơ chế replay của nguồn/log và checkpoint tương ứng; **Java Stream API không tự ghi bền vững dữ liệu**.


## 9. Java 17: chương trình độc lập minh họa lazy và one-shot

Lưu thành `LazySingleUseDemo.java`. Ví dụ tách phần quan sát thứ tự lambda khỏi phần tổng hợp nghiệp vụ bằng collector.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collector;
import java.util.stream.Stream;

public final class LazySingleUseDemo {
    record Order(String eventId, BigDecimal amount, boolean valid) {}
    record Summary(long count, BigDecimal total) {}

    static final class Box {
        long count;
        BigDecimal total = BigDecimal.ZERO;

        void accept(Order order) {
            count++;
            total = total.add(order.amount());
        }
        Box combine(Box other) {
            count += other.count;
            total = total.add(other.total);
            return this;
        }
        Summary finish() { return new Summary(count, total); }
    }

    public static void main(String[] args) {
        List<String> trace = new ArrayList<>();
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
                .filter(n -> {
                    trace.add("F" + n);
                    return n % 2 == 1;
                })
                .map(n -> {
                    trace.add("M" + n);
                    return n * 10;
                });

        System.out.println("BEFORE=" + trace.size());
        System.out.println("RESULT=" + pipeline.toList());
        System.out.println("TRACE=" + trace);

        Stream<Integer> once = Stream.of(5, 10, 15);
        long count = once.count();
        boolean rejected = false;
        try {
            once.mapToInt(Integer::intValue).sum();
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        System.out.println("COUNT=" + count);
        System.out.println("REUSE_REJECTED=" + rejected);

        List<String> source = List.of(" VN ", "SG", "VN");
        Supplier<Stream<String>> factory =
                () -> source.stream().map(String::trim);
        System.out.println("UNIQUE_COUNT="
                + factory.get().distinct().count());
        System.out.println("UNIQUE="
                + factory.get().distinct().toList());

        List<Order> orders = List.of(
                new Order("E1", new BigDecimal("200.00"), true),
                new Order("E2", new BigDecimal("120.00"), false),
                new Order("E3", new BigDecimal("125.00"), true));

        Summary summary = orders.stream()
                .filter(Order::valid)
                .collect(Collector.of(
                        Box::new, Box::accept,
                        Box::combine, Box::finish));
        System.out.println("SUMMARY=" + summary);
    }
}
~~~

Output với pipeline tuần tự:

~~~text
BEFORE=0
RESULT=[10, 30]
TRACE=[F1, M1, F2, F3, M3]
COUNT=3
REUSE_REJECTED=true
UNIQUE_COUNT=2
UNIQUE=[VN, SG]
SUMMARY=Summary[count=2, total=325.00]
~~~

- `BEFORE=0` chứng minh lambda chưa chạy chỉ vì đã khai báo `filter/map`.
- `toList` thực thi pipeline theo từng phần tử; 2 bị lọc nên không được map.
- Stream `once` đã được terminal `count` tiêu thụ; code bắt `IllegalStateException` của implementation Java thông dụng khi cố reuse.
- Mỗi `factory.get()` tạo một Stream khác từ List không sửa được.
- `Collector.of` tạo accumulator riêng từ `Box::new` và dùng combiner để gộp partials nếu thực thi đòi hỏi. Không chia sẻ một `Box` global giữa nhiều luồng.
- `BigDecimal` cho phép tính tiền theo decimal; production vẫn cần rule currency, scale/rounding, refund, validation và dedup.
- Ví dụ chỉ thao tác trong một JVM, không có checkpoint hoặc sink bền vững.

## 10. Nguồn có thể đọc lại và nguồn một lượt

| Nguồn | Tạo Stream khác có cùng dữ liệu được không? |
|---|---|
| `List.copyOf(input)` với phần tử bất biến | Có, gọi `list.stream()` mới; cần đảm bảo phần tử không thay đổi |
| List mutable | Tạo mới được, nhưng dữ liệu có thể đã thay đổi |
| File immutable theo object version | Có nếu file/version còn và mở stream mới |
| DB query | Có thể query lại, nhưng snapshot khác nếu không pin transaction/version |
| Socket hoặc HTTP response body | Thường là một lần đọc; cần lưu hoặc gọi lại nguồn |
| Consumer broker | Muốn replay phải seek/restore theo log/offset contract |
| Random/time-based Supplier | Mỗi lần có thể cho dữ liệu mới |

**Tạo mới đối tượng Stream** và **tái hiện đúng tập dữ liệu trước đó** là hai điều khác nhau. Nếu nghiệp vụ cần tính lại kết quả sau lỗi, phải giữ snapshot/raw input, schema/rule/reference version và source positions theo hợp đồng.

### Stream upstream đã được liên kết không phải nhánh có thể dùng lại

~~~java
Stream<Integer> root = List.of(1, 2, 3).stream();
Stream<Integer> evens = root.filter(n -> n % 2 == 0);

// Sai: root đã được liên kết vào pipeline evens.
Stream<Integer> doubled = root.map(n -> n * 2);
~~~

Dùng một nguồn có thể tái duyệt:

~~~java
List<Integer> data = List.of(1, 2, 3);
List<Integer> evens = data.stream()
        .filter(n -> n % 2 == 0).toList();
List<Integer> doubled = data.stream()
        .map(n -> n * 2).toList();
~~~

Stream không có phương thức `reset` hay `clone`. Các terminal `iterator()` và `spliterator()` cũng là cách **tiêu thụ đối tượng Stream**; lấy iterator rồi không được gọi thêm `toList` trên chính stream đó.

## 11. Stream có tài nguyên nguồn phải được đóng

Với `List.stream()`, thường không cần đóng để giải phóng tài nguyên ngoài. Nhưng `Files.lines` giữ file handle và **phải đóng**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

Path path = Path.of("data", "events.txt");
try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    List<String> normalized = lines
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .toList();
    System.out.println(normalized.size());
}
~~~

Snippet giả định file tồn tại; không sinh file trong hướng dẫn này. **Terminal không tự động gọi `close()`** cho mọi stream. Try-with-resources đóng cả khi terminal ném exception.

### Sai: để stream phụ thuộc vào tài nguyên đã đóng

~~~java
Stream<String> escaped;
try (Stream<String> lines = Files.lines(path)) {
    escaped = lines.filter(s -> !s.isEmpty());
}
return escaped.toList();  // file đã bị đóng
~~~

Thực thi terminal **bên trong** scope sở hữu tài nguyên, hoặc chuyển giao quyền sở hữu stream và trách nhiệm đóng cho caller thật rõ.

`onClose` cho phép đăng ký close handlers, nhưng handlers chạy khi `close` được gọi, **không** mặc định vì terminal hoàn tất.

~~~java
Stream<String> s = Stream.of("A", "B")
        .onClose(() -> System.out.println("closed"));
s.toList();
s.close(); // gọi close handler
~~~

## 12. Exception trong lazy pipeline xuất hiện lúc thực thi

~~~java
Stream<Integer> parsed =
        List.of("10", "20", "oops").stream()
                .map(Integer::parseInt);

// Chưa parse từng chuỗi ở đây.
int sum = parsed.mapToInt(Integer::intValue).sum();
// NumberFormatException xảy ra khi terminal gặp "oops".
~~~

Điều này ảnh hưởng tới xử lý lỗi:

1. “Tạo pipeline thành công” **không** chứng minh dữ liệu hợp lệ.
2. Lỗi parser, I/O hoặc lambda có thể xuất hiện trong terminal `collect/toList/reduce`.
3. Nếu đã ghi một phần ra sink, retry cần idempotency để không tạo duplicate.
4. Sau terminal lỗi, **không dùng lại Stream cũ**; phải khôi phục từ nguồn/snapshot.
5. Với stream file-backed, đóng tài nguyên trong `finally`/try-with-resources.
6. Không biến mọi exception thành giá trị mặc định 0 hoặc bỏ record âm thầm.

Một thiết kế dữ liệu có thể dùng:

~~~java
record ParseResult(
        String raw, Integer value, String errorCode) {}

static ParseResult parse(String raw) {
    try {
        return new ParseResult(raw,
                Integer.valueOf(raw), null);
    } catch (NumberFormatException e) {
        return new ParseResult(raw, null, "INVALID_INTEGER");
    }
}
~~~

Sau khi map ra `ParseResult`, materialize hoặc dùng collector phân loại thành accepted và failed theo contract. Nếu lỗi phải vào DLQ, cần **failure envelope bền vững** có source identity, error reason và checkpoint/ACK phù hợp. `peek` ghi vào List bên ngoài không bảo đảm ghi mọi failure.

## 13. Short-circuit phụ thuộc thứ tự stage

~~~java
List<Integer> a = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .filter(n -> n % 2 == 0)
        .toList();
// [2, 4]

List<Integer> b = Stream.iterate(1, n -> n + 1)
        .filter(n -> n % 2 == 0)
        .limit(5)
        .toList();
// [2, 4, 6, 8, 10]
~~~

`limit(5)` **trước filter** lấy năm phần tử đầu của nguồn, rồi lọc; `limit(5)` **sau filter** lấy năm phần tử đã qua lọc. Cả hai kết thúc vì đủ số phần tử cần thiết.

Với nguồn chưa biết kết thúc:

~~~java
List<Integer> ten = Stream.iterate(1, n -> n + 1)
        .limit(10)
        .toList();
~~~

Đây là hữu hạn. Nhưng dùng `sorted()` trên dòng không giới hạn rồi `limit(10)` có thể không tạo kết quả vì `sorted` có thể cần toàn bộ nguồn. Tương tự, `filter` không bao giờ khớp rồi `findFirst` có thể không dừng.

### `takeWhile` không phải `filter`

~~~java
List<Integer> xs = List.of(1, 2, 5, 3, 4);

System.out.println(xs.stream()
        .takeWhile(n -> n < 4).toList());  // [1, 2]
System.out.println(xs.stream()
        .filter(n -> n < 4).toList());     // [1, 2, 3]
~~~

Trong ordered stream, `takeWhile` lấy tiền tố liên tiếp và ngừng ngay khi gặp 5; nó không tìm mọi giá trị phù hợp ở phần sau. Nếu cắt input theo event time, phải chứng minh nguồn **đã sắp xếp đúng thứ tự**; với event đến muộn, dùng `takeWhile` để loại các phần tử sau có thể làm mất dữ liệu.

## 14. `peek` và side effects không bảo đảm chạy mỗi record

~~~java
AtomicInteger observed = new AtomicInteger();
long count = records.stream()
        .peek(r -> observed.incrementAndGet())
        .count();
~~~

Không được bảo đảm `observed.get()==count`: engine có thể tối ưu `count()` mà không duyệt stage `peek` nếu số lượng phần tử đã biết và pipeline không đổi số lượng.

Các quy tắc:

- `peek` thích hợp quan sát/debug, **không phải commit nghiệp vụ**.
- Các lambda trong `filter/map` nên **stateless** và **non-interfering**.
- `anyMatch/findFirst/limit` có thể bỏ qua phần còn lại do short-circuit.
- `parallelStream` có thể đổi thứ tự và thread gọi lambda.
- Việc sửa collection nguồn trong khi stream đang duyệt là vi phạm thiết kế non-interference.

Ví dụ sai:

~~~java
List<Integer> xs = new ArrayList<>(List.of(1, 2, 3));
xs.stream()
        .peek(n -> xs.add(n * 10))
        .forEach(System.out::println);
~~~

Đoạn trên có thể gây lỗi `ConcurrentModificationException` hoặc hành vi không đáng tin. Muốn fanout/biến đổi, dùng `flatMap/map` và thu thập vào **kết quả mới** hoặc stage xử lý dữ liệu có trạng thái được thiết kế rõ.

## 15. Parallel Stream vẫn lazy và one-shot

~~~java
Stream<Integer> parallel = numbers.parallelStream();

List<Integer> doubled = parallel
        .filter(n -> n > 0)
        .map(n -> n * 2)
        .toList();

// Sai: parallel.count() sau terminal.
~~~

- Intermediate operations vẫn lazy, terminal vẫn kích hoạt.
- Stream vẫn tiêu thụ **một lần**.
- Các phép trên phần tử có thể thực hiện trên nhiều threads, không bảo đảm timing/thứ tự side effects.
- `forEach` không bảo đảm encounter order; `forEachOrdered` ràng buộc thứ tự hơn nhưng có thể giảm hiệu năng.
- `findAny` có thể lấy bất kỳ phần tử, `findFirst` ràng buộc encounter order nếu stream có thứ tự.
- `limit/skip` trên parallel ordered streams có thể đắt hơn do phối hợp giữ prefix.
- Không sửa shared `ArrayList/HashMap` bên ngoài từ nhiều lambda không đồng bộ.

Sai:

~~~java
List<Integer> out = new ArrayList<>();
numbers.parallelStream().forEach(out::add);
~~~

Đúng hơn:

~~~java
List<Integer> out = numbers.parallelStream().toList();
~~~

`parallelStream` tận dụng khả năng song song trong **JVM hiện tại**, không tự cấp distributed partitions, state checkpoint hay broker replay. Collector phải tuân thủ luật combiner và tính kết hợp để chạy song song đúng.

## 16. Lazy không đồng nghĩa bộ nhớ luôn nhỏ

Các intermediate stateful:

| Stage | Tài nguyên/rủi ro khi terminal chạy |
|---|---|
| `map/filter` | Thường xử lý từng phần tử; lambda có thể tốn CPU/I/O |
| `flatMap` | Fanout có thể làm lượng output lớn hơn input rất nhiều |
| `distinct` | Theo dõi phần tử đã gặp, có thể tiêu tốn bộ nhớ |
| `sorted` | Có thể phải buffer/sort toàn bộ |
| `limit` | Có thể ngừng sớm nhưng không loại bỏ buffer stage phía trước |
| `takeWhile` | Ngừng theo tiền tố trên ordered stream; sai nếu input chưa sắp |
| `groupingBy` collector | Tạo Map theo số key/group, không giới hạn bộ nhớ tự động |
| `reduce` | Có thể giữ state nhỏ với accumulator thích hợp |

Ví dụ:

~~~java
List<Order> top10 = orders.stream()
        .sorted(Comparator.comparing(
                Order::amount).reversed())
        .limit(10)
        .toList();
~~~

Không suy pipeline dùng O(10) RAM vì `sorted` có thể cần giữ mọi record trước khi chọn top 10. Với input rất lớn, cân nhắc **bounded heap top-K**, external sort hoặc engine hỗ trợ spill/backpressure.

### Tổng tài nguyên của pipeline

~~~text
retainedMemory =
    intermediate buffers
  + parser/decode allocations
  + dedup/grouping state
  + downstream queues/in-flight
  + sink staging/retries
  + runtime overhead
~~~

Một pipeline cú pháp ngắn vẫn có thể gây OOM khi nguồn không giới hạn, fanout lớn hoặc giữ mọi key.


## 17. Các terminal operations đều làm đối tượng Stream không thể tái sử dụng

Nhiều người chỉ nhớ `toList` hoặc `collect` là terminal rồi cho rằng `count`, `forEach` hoặc `iterator` không “thật sự dùng” stream. Điều đó sai.

| Mã terminal | Mục đích | Stream dùng lại được? |
|---|---|---|
| `s.toList()` | Tạo List không thể sửa trực tiếp | **Không** |
| `s.collect(collector)` | Tạo kết quả collector | **Không** |
| `s.count()` | Đếm phần tử | **Không** |
| `s.findFirst()` | Lấy phần tử đầu nếu có | **Không** |
| `s.findAny()` | Lấy một phần tử nếu có | **Không** |
| `s.anyMatch(p)` | Hỏi có phần tử thỏa điều kiện? | **Không** |
| `s.allMatch(p)` | Mọi phần tử đều thỏa? | **Không** |
| `s.noneMatch(p)` | Không phần tử nào thỏa? | **Không** |
| `s.reduce(...)` | Gộp kết quả | **Không** |
| `s.min/max(comparator)` | Tìm cực trị | **Không** |
| `s.forEach(action)` | Duyệt để thực hiện action | **Không** |
| `s.forEachOrdered(action)` | Duyệt theo thứ tự thích hợp | **Không** |
| `s.toArray()` | Tạo mảng | **Không** |
| `s.iterator()` | Lấy iterator từ stream | **Không** |
| `s.spliterator()` | Lấy spliterator từ stream | **Không** |

### Stream rỗng cũng chỉ dùng một lần

~~~java
Stream<String> empty = Stream.empty();
long n = empty.count(); // 0

// Không được tiếp tục dùng empty.toList() dù n = 0.
~~~

Nếu terminal trả kết quả rỗng, không có nghĩa Stream “chưa chạy”. Số phần tử **không liên quan** đến trạng thái đã tiêu thụ.

### Có thể sử dụng kết quả terminal nhiều lần

~~~java
List<Integer> result = source.stream()
        .map(x -> x * 2)
        .toList();

System.out.println(result.size());
System.out.println(result);
System.out.println(result.stream().count());
~~~

Ở đây **`result` là List**, hai lần đọc trực tiếp và `result.stream()` là stream mới; không có lỗi reuse.

## 18. `Stream.toList` và `Collectors.toList` khác nhau ở hợp đồng mutability

Trong Java 17:

~~~java
List<String> a = Stream.of("A", "B").toList();
// a là unmodifiable List theo hợp đồng Stream.toList()

List<String> b = Stream.of("A", "B")
        .collect(Collectors.toList());
// Không được dựa vào kiểu concrete hoặc khả năng sửa được
// của List trả về từ Collectors.toList().
~~~

**Đừng giả định** `Collectors.toList()` chắc chắn trả `ArrayList` hoặc luôn có thể thêm phần tử theo hợp đồng API. Nếu cần chắc chắn có một List có thể sửa:

~~~java
List<String> modifiable = Stream.of("A", "B")
        .collect(Collectors.toCollection(ArrayList::new));
modifiable.add("C");
~~~

Nếu muốn tránh sao chép không cần thiết, đừng materialize chỉ để tạo hai loại báo cáo có thể tính bằng một collector. Nếu cần truy vấn qua nhiều pass, việc materialize là lựa chọn rõ ràng nhưng phải cân đối bộ nhớ.

### Null và Stream

`Stream` có thể mang phần tử `null` tùy nguồn. `map(String::trim)` sẽ ném `NullPointerException` **khi terminal duyệt tới phần tử null**. Một cách minh bạch:

~~~java
List<String> safe = raw.stream()
        .filter(Objects::nonNull)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
~~~

Thứ tự `filter(Objects::nonNull)` trước `map(String::trim)` rất quan trọng. Nếu record missing/null là **lỗi dữ liệu cần audit**, không tự bỏ null mà không ghi reason; nên dùng kiểu kết quả validate rõ ràng, rồi split accepted/quarantine ở một bước có kiểm soát.

**Không nhầm `Stream.empty()` và `null`:** Stream rỗng là một nguồn hợp lệ có không phần tử; một giá trị `null` có thể là payload cần xử lý theo hợp đồng. `Stream.ofNullable(x)` biến một phần tử nullable thành stream rỗng hoặc một phần tử, nhưng chỉ nên dùng khi nghiệp vụ cho phép bỏ null.

## 19. DATA_PROCESSING: từ Collections pipeline tới batch processing

Một batch báo cáo cần:

~~~text
Immutable input snapshot
   -> decode/validate
   -> normalize
   -> dedup
   -> filter
   -> join/enrich
   -> group/aggregate
   -> output validation
   -> atomic publish
~~~

Java Stream API là một cách diễn đạt **các bước tính toán trong phạm vi tập có thể duyệt**. Nó không quyết định:

- Input snapshot đã chốt và đầy đủ chưa?
- Event ID được dedup ở phạm vi nào?
- Reference được join theo event time hay processing time?
- Output được ghi transactional/idempotent ra sao?
- Khi partial task lỗi có thể retry từ source nào?
- Có thể công bố khi một partition chưa hoàn tất không?

### Ví dụ: khai báo pipeline chưa đồng nghĩa input đã xử lý

~~~java
Stream<Fact> valid = facts.stream()
        .filter(Fact::valid)
        .map(Fact::normalized);

// Sai nếu tại đây báo job "COMPLETED":
// chưa chạy terminal, cũng chưa commit kết quả.

List<Fact> snapshotResult = valid.toList();
~~~

Cần thêm validations và publication giao dịch ở tầng application. `toList` chỉ chứng minh pipeline đã tạo một List từ nguồn đã đọc trong JVM; nó **không** chứng minh đã ghi bền vững vào sink hoặc đánh dấu source offsets chính xác.

### Làm gì khi cần nhiều phép tính?

Ví dụ cần số record hợp lệ và tổng tiền. Có thể:

- Tạo **hai stream mới** từ snapshot bất biến khi dữ liệu nhỏ.
- Dùng **một collector** trả về cả count và sum, có accumulator/combiner đúng.
- Materialize `List<Fact> validFacts` rồi dùng nhiều lần, nếu phù hợp memory budget.
- Với batch lớn, local aggregate theo chunk và global merge, mỗi chunk có stable ID; kết quả được đối soát trước khi publish.

Chọn cách nào phụ thuộc **độ lớn nguồn, số pass cần thiết, state và khả năng replay**, không chỉ cú pháp ngắn nhất.

## 20. Java Stream không phải hệ thống xử lý sự kiện streaming liên tục

Tên gọi gần nhau nhưng ranh giới khác:

| Java `Stream<T>` | Event streaming platform |
|---|---|
| Một pipeline duyệt phần tử trong ứng dụng | Hệ tiếp nhận dữ liệu liên tục |
| Mỗi đối tượng stream được dùng một lần | Nguồn log có thể tiêu thụ lại theo offset khi còn retention |
| Terminal kích hoạt traversal | Consumer/publisher chạy theo vòng đời lâu dài |
| Không có built-in durable checkpoint | Broker/engine có checkpoint/restore protocol |
| Không có event-time watermark | Engine streaming có thể hỗ trợ event-time/window |
| Không có mặc định exactly-once side effects | Cần sink/state transaction, idempotency và protocol |
| Có parallelism trong JVM | Có thể có nhiều partitions/tasks/nodes |
| Không mặc định backpressure end-to-end | Streaming engine có demand/credits/queues tùy hệ |

Có thể dùng Java Stream **bên trong một micro-batch**, ví dụ xử lý một `List<Event>` đã fetch trong một đợt:

~~~java
List<Normalized> batchResult = batch.stream()
        .filter(Event::isAcceptable)
        .map(Event::normalize)
        .toList();
~~~

Nhưng source checkpoint chỉ được tiến sau khi output đã commit theo policy, không khi `toList` hoàn tất trong RAM. Nếu một micro-batch bị phát lại, sink cần idempotent result keys. Nếu sự kiện đến muộn, quyết định cửa sổ được áp theo event time và allowed lateness bên ngoài Stream API.

### Không dùng một Stream tồn tại mãi như broker consumer

~~~java
Stream<Event> events = consumer.fetchOnce().stream();
long processed = events.count();

// Không thể ở vòng sau dùng lại events để xử lý dữ liệu mới.
~~~

Thay vào đó, mỗi fetch/micro-batch tạo một **stream mới**, trong khi durable source offset, state và result publication được quản lý bởi connector/processor riêng.

## 21. Lazy pipeline và lỗi recovery: kết quả một lượt không có checkpoint

Nếu một pipeline gọi `forEach` ghi dữ liệu từng record ra DB:

~~~java
events.stream()
        .filter(Event::valid)
        .map(Event::normalize)
        .forEach(sink::insert);
~~~

Điều gì xảy ra nếu `sink.insert` thành công với 100 record rồi thất bại ở record 101?

- Terminal ném exception, nhưng 100 side effects đã có thể thực hiện.
- `Stream` đã được dùng, không được “gọi tiếp `forEach`” để bắt đầu từ record 101.
- Nếu tạo stream mới từ đầu và gọi lại, 100 record có thể bị insert trùng.
- `forEach` không tạo transaction cho cả dataset.
- Với parallel Stream, thứ tự commit có thể khác encounter order.

### Thiết kế phục hồi ở tầng nghiệp vụ

1. **Xác định nguồn replay:** input snapshot và rule/decoder/reference version.
2. **Ghi output có idempotent key:** `(tenantId,eventId,ruleRevision)` hoặc một result identity phù hợp.
3. **Định nghĩa commit frontier:** chỉ tiến source checkpoint khi các record bắt buộc liên tiếp đã có kết quả bền vững/được routed bền vững.
4. **Ghi staging/transaction:** batch có thể chốt partials rồi atomic publish.
5. **Đối soát:** source records, accepted, filtered, quarantined và sink committed theo grain.
6. **Khi lỗi:** tạo **Stream mới** từ nguồn có thể đọc lại, không tái sử dụng object cũ.

**Một terminal operation thành công không tương đương exactly-once effect**, và terminal thất bại không cho biết chắc mọi side effect đã được rollback.

## 22. Lazy execution và quan sát/kiểm thử phải tách biệt

Thói quen debug không an toàn:

~~~java
Stream<Fact> pipeline = facts.stream()
        .peek(f -> audit.send("seen", f.id()))
        .filter(Fact::valid);

long resultCount = pipeline.count();
~~~

Có thể bỏ qua các lời gọi `peek` do tối ưu/short-circuit, gây audit thiếu. Đồng thời đây còn là network side effect phụ thuộc thời điểm terminal. Nếu network error xảy ra, có thể làm cả tính toán lỗi.

Thay vì vậy:

- Dùng kết quả `ValidationOutcome` có accepted/failure reason như một **giá trị**.
- Đặt sink/audit service sau một bước xử lý có **commit receipt**.
- Khi cần debug, ghi log instrumentation không được dùng làm chứng cứ duy nhất cho kết quả.
- Kiểm thử **kết quả thực tế** của terminal và đối soát, không chỉ số lần lambda chạy.
- Phân biệt record đi qua source, record được xử lý, record được commit và record bị quarantine.
- Không dùng `peek` để cập nhật checkpoint/offset hoặc ghi một bảng business.

### Kiểm thử đặc tính lazy đúng cách

~~~java
List<Integer> trace = new ArrayList<>();

Stream<Integer> s = List.of(1, 2).stream()
        .map(n -> {
            trace.add(n);
            return n * 10;
        });

assert trace.isEmpty();
assert s.toList().equals(List.of(10, 20));
assert trace.equals(List.of(1, 2));
~~~

Đây là **một tình huống thử nhỏ, pipeline tuần tự với terminal `toList`**. Không tổng quát hóa rằng mọi intermediate action đều buộc phải được gọi trong mọi terminal, đặc biệt `count` có thể tối ưu. Với mã production, chú trọng pure functions và terminal outputs hơn thứ tự debug side effects.

## 23. Các phép tính nên được đặt đúng ranh giới

### Pure transformations

~~~java
List<Normalized> output = input.stream()
        .map(this::normalize)
        .filter(this::isEligible)
        .toList();
~~~

Nếu `normalize` là hàm thuần và deterministic đối với cùng input/rule, việc tạo stream mới từ immutable input có thể cho kết quả tương đương. Khi join lookup external hoặc đọc đồng hồ, cần pin dependencies nếu muốn replay.

### Stateful aggregation

~~~java
Map<String, BigDecimal> totals = facts.stream()
        .collect(Collectors.groupingBy(
                Fact::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Fact::amount,
                        BigDecimal::add)));
~~~

Đây là một **terminal collector**. Sau phép tính, có `Map` chứa kết quả, không còn được dùng lại stream đầu vào. Nếu distinct/order/window là một phần hợp đồng, phải thêm logic đúng; `groupingBy` không tự dedup sự kiện hay giữ thứ tự nhóm.

### External publication

~~~text
List/Map in memory
   -> verify expected counts / business invariants
   -> stage result with runId and version
   -> commit immutable output
   -> update publication pointer atomically
   -> only then report durable completion
~~~

Không “publish” chỉ vì biến Stream được khai báo. Khi dùng **parallelStream**, checkpoint/sink atomicity vẫn là trách nhiệm của ứng dụng/engine.

## 24. Ma trận kiểm thử lazy và Stream một lần

| Ca kiểm thử | Thiết lập | Kỳ vọng |
|---|---|---|
| Chưa terminal | Chỉ gọi `filter/map` | Lambda không duyệt phần tử trong pipeline mẫu |
| Terminal `toList` | `filter/map/toList` tuần tự | Kết quả đúng, stage thực thi |
| Đã `count` | Gọi tiếp `map` trên cùng stream | Vi phạm one-shot, implementation thường ném `IllegalStateException` |
| Đã `findFirst` | Gọi `toList` trên cùng stream | Không hợp lệ dù chỉ lấy một phần tử |
| Stream rỗng | `Stream.empty().count()` rồi reuse | Vẫn không được reuse |
| Dùng upstream hai nhánh | `root.filter` rồi `root.map` | Vi phạm linked/consumed |
| Hai stream từ một List | `list.stream()` hai lần | Hợp lệ |
| Supplier tạo mới | `supplier.get()` hai lần | Hai pipeline riêng từ cùng snapshot |
| Supplier trả shared | `() -> sameStream` | Lần sau reuse sai |
| Source List bị mutate | Mutate giữa hai lần get | Kết quả có thể khác, không phải replay |
| Mutable elements | `List.copyOf` chứa POJO mutable | Element state vẫn có thể đổi |
| `count` + `peek` | Source sized | Không dựa vào side effect `peek` |
| `anyMatch` | Có match sớm | Không cần duyệt các phần tử sau |
| `findAny` parallel | Ordered source | Không kỳ vọng luôn là phần tử đầu |
| `takeWhile` | `[1,2,5,3,4]` | Tiền tố `[1,2]` |
| `filter` | `[1,2,5,3,4]` điều kiện `n<4` | `[1,2,3]` |
| `limit` trước filter | `[1..]` limit5 rồi even | `[2,4]` |
| `limit` sau filter | `[1..]` even rồi limit5 | `[2,4,6,8,10]` |
| `sorted` nguồn vô hạn | `sorted().limit(10)` | Không có bảo đảm dừng hoặc bounded memory |
| `distinct` cardinality lớn | Nhiều key phân biệt | Kiểm soát memory, không giả O(1) |
| Null source element | `map(String::trim)` trên null | Lỗi tại traversal, cần null policy |
| Parser error | `map(parseInt)` có "oops" | Terminal ném lỗi, không khi tạo stage |
| Resource close | `Files.lines` trong try | File được đóng kể cả khi terminal lỗi |
| Stream thoát try | Trả stream sau khi đóng source | Không hợp lệ về resource lifecycle |
| `onClose` | Stream có handler, chỉ terminal | Handler không được xem là đã chạy |
| Mutable shared list | `parallel().forEach(list::add)` | Race/rủi ro, dùng collector |
| Parallel order | `forEach` song song | Không dựa vào thứ tự |
| Collector count+sum | Một terminal `Collector.of` | Count=2, total=325.00 trong demo |
| `toList` mutability | `result.add(...)` | Ném `UnsupportedOperationException` |
| `Collectors.toList` | Cần guaranteed mutable List | Dùng `toCollection(ArrayList::new)` |
| Empty batch source | `List.of().stream().toList()` | Result rỗng hợp lệ |
| Replay after sink failure | Terminal ghi partial rồi lỗi | Không reuse; source reread + idempotent sink |
| Duplicate event | Input có hai attempts cùng ID | Dedup theo business identity, không theo stream instance |
| Số nguồn offset | Đọc broker rồi gọi terminal | Checkpoint không tự tiến chỉ vì terminal |
| File bị thay | Supplier mở lại same path | Phát hiện snapshot/version khác, không giả cùng input |
| Java demo | `LazySingleUseDemo` | Output minh họa và reuse rejection đúng |

### Phân loại kiểm thử

- **Unit:** hàm map/filter/normalize thuần theo input nhỏ.
- **Property-based:** với immutable snapshot, output business tương đương theo cùng rules khi chạy bằng stream mới.
- **Resource:** đếm số file handles/close, inject exception và kiểm tra cleanup.
- **Failure injection:** sink ghi một phần rồi crash, replay không double count.
- **Performance:** lượng RAM của `distinct/sorted/groupingBy` với key cardinality lớn.
- **Concurrency:** parallel output đúng, không dựa vào thứ tự các println.
- **Integration:** source snapshot/offset, DLQ, sink commit và report publication nhất quán.

## 25. Sai lầm phổ biến

1. **Cho rằng `filter` chạy ngay khi gọi.** Lambda thường chưa được thực thi trước terminal.
2. **Dùng cùng Stream cho count rồi sum.** Stream chỉ dùng một lần.
3. **Cho rằng stream rỗng vẫn dùng lại được.** Terminal rỗng cũng tiêu thụ stream.
4. **Nghĩ `findFirst` chỉ lấy một phần nên chưa tiêu thụ stream.** Short-circuit vẫn là terminal.
5. **Tạo hai nhánh từ cùng upstream.** Upstream đã liên kết với pipeline downstream.
6. **Giữ `Supplier` nhưng trả shared stream.** Supplier phải tạo stream mới.
7. **Gọi source.stream() hai lần và tin input luôn giống nhau.** Mutable source có thể đổi.
8. **Nhầm `List.copyOf` với deep copy.** Element objects vẫn có thể mutable.
9. **Cho `count` chắc chắn gọi mọi `peek`.** Engine có thể tối ưu bỏ traversal.
10. **Dùng `peek` ghi audit/ACK/sink.** Side effect có thể bị bỏ hoặc thiếu.
11. **Dùng `forEach` như một transaction.** Output trước lỗi có thể đã ghi.
12. **Không đóng `Files.lines`.** File handle có thể rò rỉ.
13. **Để stream lazy thoát khỏi try sau khi nguồn đóng.** Đọc sau đó không hợp lệ.
14. **Retry terminal trên same Stream sau exception.** Đã tiêu thụ; phải tạo mới từ source.
15. **Nghĩ lazy đồng nghĩa O(1) RAM.** `sorted/distinct/groupingBy` có thể giữ nhiều state.
16. **Đặt `limit` sau `sorted` nguồn vô hạn.** Có thể không dừng.
17. **Nhầm `takeWhile` với `filter`.** Tiền tố khác toàn tập.
18. **Dựa vào thứ tự side effects trong `parallelStream`.** Có thể không ổn định.
19. **Dùng shared mutable `ArrayList` trong parallel `forEach`.** Có nguy cơ race.
20. **Không làm rõ null/missing policy.** Null gây lỗi muộn hoặc bị bỏ không giải thích.
21. **Coi `Stream.toList` trả mutable `ArrayList`.** Java 17 trả unmodifiable List.
22. **Coi `Collectors.toList` luôn mutable.** API không bảo đảm concrete mutability.
23. **Coi Java Stream là distributed event stream.** Nó không có broker offsets/checkpoints.
24. **Báo job COMPLETED chỉ vì pipeline đã khai báo.** Chưa có terminal/commit.
25. **Báo output durable chỉ vì `toList` chạy xong.** Chưa ghi sink an toàn.
26. **Cố rewind Stream thay vì thiết kế source replay.** Không có `reset()`.
27. **Không pin rule/reference cho replay.** Tạo Stream mới nhưng kết quả có thể khác.
28. **Dùng `double` và reduction không có chính sách cho tiền.** Dễ sai precision.
29. **Đưa toàn bộ dataset vào `toList` không tính byte budget.** Có thể OOM.
30. **Đo hiệu năng chỉ bằng số stage/lệnh code.** Bottleneck nằm ở I/O, state, fanout, downstream.

## 26. Checklist sử dụng lazy Stream và one-shot đúng cách

- [ ] Phân biệt **collection nguồn**, **Stream pipeline** và **kết quả đã materialize**.
- [ ] Nhớ intermediate operations chủ yếu **lazy**, terminal operation kích hoạt traversal.
- [ ] Mỗi Stream object chỉ đi qua **một pipeline và một terminal usage** theo hợp đồng.
- [ ] Không dùng lại upstream sau khi đã liên kết với downstream.
- [ ] Không tái sử dụng stream sau `count/findFirst/anyMatch/toList/iterator`.
- [ ] Khi cần nhiều kết quả, chọn **tạo stream mới**, **một collector**, hoặc **materialize snapshot**.
- [ ] Nếu dùng `Supplier<Stream<T>>`, mỗi lần `get()` tạo stream mới từ nguồn còn hợp lệ.
- [ ] Nếu cần replay deterministic, source và rule/reference/code versions được pin rõ.
- [ ] Không coi việc tạo stream mới là bằng chứng cùng dữ liệu đối với mutable/live sources.
- [ ] Lambda dùng cho `map/filter` ưu tiên pure, stateless, non-interfering.
- [ ] Không dùng `peek` để thực hiện audit, checkpoint hoặc side effects bắt buộc.
- [ ] Không giả định mọi lambda được gọi khi terminal có tối ưu/short-circuit.
- [ ] Kiểm tra thứ tự `filter/limit/skip/takeWhile/sorted` theo business contract.
- [ ] Với infinite source, có điều kiện dừng hoặc short-circuit thực sự.
- [ ] Với `Files.lines`/file-backed stream, dùng **try-with-resources** đúng scope.
- [ ] Không để lazy stream bị đưa ra ngoài scope tài nguyên đã đóng.
- [ ] Xử lý exception ném **tại terminal**, không chỉ thời điểm tạo pipeline.
- [ ] Có null/invalid schema policy, failure identity và side output khi cần.
- [ ] Parallel Stream không ghi shared mutable state thiếu đồng bộ.
- [ ] Collector có supplier/accumulator/combiner đúng, phép merge associative phù hợp.
- [ ] Đã đánh giá memory của `distinct/sorted/groupingBy` và fanout `flatMap`.
- [ ] Có quota/in-flight/backpressure khi pipeline đọc nguồn lớn hoặc lâu dài.
- [ ] Batch chỉ công bố khi đã xử lý đủ input và output/sink commit an toàn.
- [ ] Với streaming thực, source offsets, event time, watermark, checkpoint nằm ngoài Stream API.
- [ ] Nếu replay sau lỗi, dùng **stream mới từ nguồn có thể đọc lại**, sink idempotent và reconciliation.
- [ ] Có tests cho lazy, one-shot, short-circuit, resource close, null, exceptions và parallel operations.
- [ ] Không đồng nhất `Stream.toList` trong RAM với công bố kết quả bền vững.

**Ghi nhớ:** Java Stream API mô tả một đường xử lý **lười**: phần lớn `filter/map/flatMap/distinct/sorted` chưa xử lý dữ liệu ở thời điểm được khai báo, cho tới khi một **terminal operation** yêu cầu thực thi. Một đối tượng `Stream` sau khi đã **liên kết vào pipeline hoặc được tiêu thụ/đóng** không phải nguồn để tiếp tục chạy lần thứ hai. Trong **DATA_PROCESSING**, muốn tính nhiều kết quả hoặc tái xử lý sau lỗi hãy tạo **stream mới từ nguồn phù hợp**, materialize có chủ đích hoặc dùng collector một lượt; đồng thời quản lý **tài nguyên file, state, nguồn có thể replay, checkpoint và sink commit** ở đúng tầng hệ thống, không gán cho Java Stream những bảo đảm mà nó không cung cấp.
