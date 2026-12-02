# Stream.gather và cách chọn Gatherer, Collector hoặc intermediate operation có sẵn

## 1. Mục tiêu và trạng thái API

Sau bài học, bạn có thể:

1. Nhận biết `Stream.gather(Gatherer)` là một **intermediate operation** và phân biệt nó với `Stream.collect(Collector)`, vốn là **terminal operation**.
2. Chọn `map`, `filter`, `flatMap`, `mapMulti`, `distinct`, `sorted`, `limit`, `takeWhile`, `reduce` hoặc `collect` khi các phép toán đó đã giải quyết đủ yêu cầu.
3. Sử dụng năm Gatherer dựng sẵn: `windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent`.
4. Nhận ra thời điểm nên viết `Gatherer` tùy chỉnh để xử lý trạng thái qua nhiều phần tử, tạo 0–n đầu ra hay dừng luồng từ một điều kiện đặc thù.
5. Đánh giá tính lazy, encounter order, short-circuiting, xử lý song song và chi phí bộ nhớ trước khi lựa chọn.

> **Trạng thái hiện hành (11/2026):** Stream Gatherers là **API chuẩn từ JDK 24 theo JEP 485**, sau giai đoạn preview ở JDK 22 (JEP 461) và JDK 23 (JEP 473). Trong JDK 24 trở lên, `Stream.gather`, `Gatherer`, `Gatherers` **không cần `--enable-preview`**. Các API này tiếp tục xuất hiện trong tài liệu JDK 25 và các bản sau. Một số đoạn trong trang *Core Libraries / Stream Gatherers* của Oracle JDK 24 vẫn có ghi chú preview từ thời kỳ trước; hãy ưu tiên **JEP 485, API Specification JDK 24+ và release notes** khi xác định trạng thái chuẩn hóa. JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường; với dự án mới, chọn JDK còn được hỗ trợ và kiểm thử trên chính bản triển khai của dự án.

Bài này thuộc phần **Stream Gatherers** của module `JAVA_VERSION_JAVA24`. Gatherers mở rộng cách xử lý dữ liệu của Stream; nó có thể kết hợp với API Class-File chuẩn, đầu vào từ các tác vụ virtual threads hoặc các dịch vụ sử dụng AOT/mật mã hậu lượng tử, nhưng **không** tự kích hoạt các cơ chế đó. Trong `Gatherers.mapConcurrent`, virtual threads thực sự được dùng để hỗ trợ tác vụ mapper có thể chờ I/O.

## 2. Ba nhóm thao tác trong Stream

Một pipeline thường có dạng:

```text
Stream<T>
   | intermediate: map / filter / flatMap / distinct / gather ...
   | intermediate: map / limit / sorted / gather ...
   + terminal:    toList / collect / reduce / count / findFirst ...
                -> kết quả hoặc side effect cuối cùng
```

- **Intermediate operation** biến đổi `Stream<T>` thành một stream khác. Nó thường **lazy**: việc xử lý dữ liệu diễn ra khi terminal operation được thực thi, phù hợp với các ràng buộc tối ưu hóa và tính toán của pipeline.
- **Terminal operation** kích hoạt đánh giá pipeline và trả về kết quả cuối cùng, ví dụ `List`, `Map`, `Optional`, số hay `void`.
- **Gatherer** là một điểm mở rộng intermediate. Nó có thể nhận một phần tử rồi tạo 0, 1 hoặc nhiều đầu ra, giữ trạng thái giữa nhiều phần tử, đệm dữ liệu, xuất kết quả khi upstream kết thúc hoặc chủ động đề nghị ngừng nhận thêm đầu vào.

Ví dụ:

```java
List<Integer> answer = Stream.of(1, 2, 3, 4)
    .filter(n -> n % 2 == 0)     // intermediate co san
    .map(n -> n * n)             // intermediate co san
    .toList();                   // terminal

// [4, 16]
```

Với yêu cầu lọc số chẵn rồi bình phương, **không cần Gatherer**. Mã dùng các thao tác có sẵn dễ đọc, ít trạng thái hơn và không đòi hỏi xây thêm abstraction.

Khi cần một nhóm ba giá trị liên tiếp để xử lý tiếp bằng `map`, Gatherer phù hợp hơn:

```java
List<Integer> groupTotals = Stream.of(1, 2, 3, 4, 5, 6, 7)
    .gather(Gatherers.windowFixed(3)) // Stream<List<Integer>>
    .map(window -> window.stream().mapToInt(Integer::intValue).sum())
    .toList();

// [6, 15, 7]
```

Ở đây, `gather` tạo **stream các cửa sổ** để vẫn có thể gọi `map`. Cùng nhu cầu gom thành `List<List<Integer>>` bằng một collector riêng sẽ biến thao tác gom nhóm thành bước terminal, kết thúc pipeline rồi mới có thể xây stream mới từ kết quả đó.

## 3. Bảng quyết định: dùng cái nào?

| Bài toán thực tế | Nên chọn | Vì sao |
|---|---|---|
| Biến đổi từng phần tử độc lập (chuẩn hóa chuỗi, đổi kiểu, tính công thức) | `map` | Một đầu vào → một đầu ra; không cần trạng thái qua các phần tử. |
| Bỏ phần tử theo điều kiện | `filter` | 0 hoặc 1 đầu ra cho từng phần tử. |
| Một phần tử tạo nhiều phần tử, độc lập với các phần tử trước | `flatMap` hoặc `mapMulti` | Đã giải quyết mô hình 1→n không có trạng thái liên phần tử. |
| Loại trùng **toàn cục** theo `equals` | `distinct` | Đã có sẵn và mang đúng ngữ nghĩa. |
| Chỉ giữ phần tử liên tiếp cho đến điều kiện hoặc giới hạn số lượng | `takeWhile`, `dropWhile`, `limit` | Các intermediate operation chuẩn đã có hành vi ngừng/loại bỏ phù hợp. |
| Sắp xếp toàn bộ stream | `sorted` | Được tối ưu cho bài toán sort; đừng tự xây Gatherer chỉ để sort. |
| Tính một tổng, min/max, nhóm theo khóa, phân vùng, dựng `Map` hoặc `List` **cuối pipeline** | `reduce` / `collect(Collector)` / `toList` | Terminal operation thể hiện rõ kết quả cuối cùng; có nhiều collector chuẩn. |
| Chia dòng dữ liệu thành **cửa sổ liên tiếp** và cần tiếp tục xử lý cửa sổ | `gather(Gatherers.windowFixed/windowSliding)` | Tạo `Stream<List<T>>` trung gian theo thứ tự encounter. |
| Tính giá trị **tích lũy từng bước**, ví dụ tổng chạy | `gather(Gatherers.scan)` | Phát ra một kết quả sau **mỗi** phần tử đầu vào. |
| Tích lũy có thứ tự, phát **một kết quả vào cuối** và cần nối thêm operation | `gather(Gatherers.fold)` | Một bước trung gian có trạng thái; nếu cần một kết quả cuối thì thường `reduce`/collector dễ hiểu hơn. |
| Gọi nhiều dịch vụ blocking độc lập với giới hạn số tác vụ đang chạy | `gather(Gatherers.mapConcurrent)` | Điều phối mapper bằng **virtual threads** và hạn mức đồng thời. |
| Loại bỏ phần tử trùng **kề nhau**, xử lý cửa sổ có quy tắc riêng hoặc dừng theo trạng thái tùy biến | `Gatherer` tự viết | Cần nhớ dữ liệu trước đó hoặc kiểm soát luồng phát 0–n kết quả theo quy tắc miền nghiệp vụ. |

**Thứ tự lựa chọn:** tìm thao tác chuẩn phù hợp → nếu cần kết quả terminal thì tìm `Collector` chuẩn → nếu cần biến đổi trung gian đặc thù thì dùng `Gatherers` dựng sẵn → cuối cùng mới viết `Gatherer` tùy chỉnh. Một Gatherer mới phải được bảo trì, kiểm thử và đánh giá về hiệu năng; bản thân việc dùng API mới không mang lại lợi ích nếu bài toán đã có phép toán ngắn gọn.

## 4. Năm Gatherer dựng sẵn trong JDK 24+

Import:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

### 4.1. `windowFixed(n)`: chia nhóm liên tiếp không chồng lấp

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
    .gather(Gatherers.windowFixed(3))
    .toList();

System.out.println(batches);
// [[1, 2, 3], [4, 5, 6], [7]]
```

- Mỗi cửa sổ có tối đa `n` phần tử.
- Cửa sổ **cuối có thể ngắn hơn** `n`.
- Stream rỗng không tạo cửa sổ.
- `n` phải từ 1 trở lên, nếu không ném `IllegalArgumentException`.
- Mỗi danh sách cửa sổ xuất ra là **unmodifiable**; không gọi `add` hay `set` trên nó.

Dùng khi xử lý bản ghi theo lô 100 phần tử, chia đoạn dữ liệu, gửi trang nhỏ cho bước downstream. Tuy nhiên, nếu thao tác cần xử lý batch có side effect (ghi DB, HTTP), cân nhắc retry, thứ tự và tính idempotent thay vì giả định gatherer tự điều phối transaction.

### 4.2. `windowSliding(n)`: cửa sổ trượt trên phần tử kề nhau

```java
List<List<Integer>> windows = Stream.of(2, 4, 6, 8, 10)
    .gather(Gatherers.windowSliding(3))
    .toList();

System.out.println(windows);
// [[2, 4, 6], [4, 6, 8], [6, 8, 10]]
```

- Cửa sổ kế tiếp bỏ phần tử đầu của cửa sổ trước và thêm phần tử mới.
- Nếu tổng số phần tử nhỏ hơn `n` nhưng không rỗng, **chỉ phát một cửa sổ ngắn** gồm toàn bộ đầu vào.
- Nếu luồng có ít nhất `n` phần tử thì không tạo các cửa sổ ngắn ở cuối.
- Danh sách cửa sổ cũng **unmodifiable**.

Dùng cho trung bình trượt, phát hiện bất thường theo vài sự kiện gần nhất, so sánh cặp/phân đoạn kề nhau. Bộ nhớ và chi phí sao chép/giữ cửa sổ tăng theo `n`; tránh tạo cửa sổ khổng lồ rồi mới `toList()` trên nguồn dữ liệu rất lớn.

### 4.3. `scan(initial, scanner)`: phát mọi giá trị tích lũy

```java
List<Integer> running = Stream.of(5, 2, 7)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList();

System.out.println(running);
// [5, 7, 14]
```

`initial` tạo giá trị ban đầu (ở đây là 0); với mỗi phần tử, `scanner` cập nhật giá trị tích lũy rồi **phát giá trị mới**. `scan` khác `reduce`: nó phát từng tổng trung gian, không chỉ tổng cuối. Hoạt động này có tính thứ tự; nếu nghiệp vụ yêu cầu đúng tiền tố theo encounter order, hãy sử dụng stream có thứ tự và kiểm thử đầu vào thực tế.

### 4.4. `fold(initial, folder)`: phát một giá trị tích lũy vào cuối

```java
String summary = Stream.of("red", "green", "blue")
    .gather(Gatherers.fold(
        () -> "",
        (acc, color) -> acc.isEmpty() ? color : acc + "/" + color
    ))
    .findFirst()
    .orElse("");

System.out.println(summary);
// red/green/blue
```

`fold` là Gatherer có kết quả kiểu Stream ở **giai đoạn trung gian**, khác với `reduce` và `collect` kết thúc pipeline. `fold` thường được dùng khi kết quả tích lũy **cần chảy qua một intermediate operation khác**. Nếu chỉ cần một chuỗi cuối cùng, giải pháp đơn giản hơn là:

```java
String summary = Stream.of("red", "green", "blue")
    .collect(java.util.stream.Collectors.joining("/"));
```

Không nên chọn `fold` chỉ để thay thế `reduce`/collector đã chuẩn. Trong ví dụ ghép chuỗi nhiều phần tử, `Collectors.joining` còn tránh tạo nhiều chuỗi tạm do nối dồn.

### 4.5. `mapConcurrent(maxConcurrency, mapper)`: giới hạn số mapper blocking

```java
List<String> responses = Stream.of("req-a", "req-b", "req-c")
    .gather(Gatherers.mapConcurrent(2, key -> {
        try {
            // Mo phong tac vu I/O cho: trong ung dung la goi dich vu.
            Thread.sleep(30);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Bi ngat", ex);
        }
        return key.toUpperCase(java.util.Locale.ROOT);
    }))
    .toList();

System.out.println(responses);
// [REQ-A, REQ-B, REQ-C]
```

`mapConcurrent` dùng **virtual threads** để chạy mapper đồng thời, nhận `maxConcurrency >= 1`, và **giữ encounter order** ở đầu ra. Nếu một mapper ném lỗi, lỗi có thể được chuyển thành `RuntimeException`; các tác vụ còn lại được cố gắng hủy. Khi downstream không muốn nhận thêm dữ liệu, việc hủy tác vụ đang chạy là **best effort**, không đảm bảo ngắt ngay mọi tác vụ hoặc hoàn tác mọi side effect.

Phù hợp khi gọi HTTP/database hoặc I/O blocking **độc lập**, số tác vụ đang chạy phải được khống chế. Không mặc định nó nhanh hơn `map` đối với các phép tính CPU ngắn; `maxConcurrency` cần căn theo giới hạn của dịch vụ, băng thông, pool kết nối, rate limit và số lượng yêu cầu. `mapConcurrent` không thay thế kiểm soát timeout, retry, idempotency và quan sát lỗi.

## 5. Ví dụ chạy được: chọn đúng thao tác trong cùng bài toán

Tạo `GatherChoiceDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Gatherers;

public class GatherChoiceDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3, 4, 5, 6, 7, 8);

        // Intermediate operations co san: bo loc, bien doi 1 -> 1.
        List<Integer> evenSquares = values.stream()
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .toList();

        // Terminal collector: chia nhom va tra ve Map cuoi pipeline.
        Map<Boolean, List<Integer>> byParity = values.stream()
            .collect(Collectors.partitioningBy(n -> n % 2 == 0));

        // Gatherer: tao cac batch trung gian, con co the map sau do.
        List<List<Integer>> batches = values.stream()
            .gather(Gatherers.windowFixed(3))
            .toList();

        // Gatherer: tao cac cua so truot trung gian.
        List<List<Integer>> sliding = values.stream()
            .gather(Gatherers.windowSliding(3))
            .toList();

        // Gatherer: can tong sau tung phan tu.
        List<Integer> running = values.stream()
            .gather(Gatherers.scan(() -> 0, Integer::sum))
            .toList();

        // Terminal operation thuan: tong cuoi, khong can Gatherer.
        int total = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

        // Vi du so sanh fold la intermediate, ket thuc bang terminal.
        int folded = values.stream()
            .gather(Gatherers.fold(() -> 0, Integer::sum))
            .findFirst()
            .orElse(0);

        System.out.println("Even squares: " + evenSquares);
        System.out.println("Odd count: " + byParity.get(false).size());
        System.out.println("Fixed: " + batches);
        System.out.println("Sliding count: " + sliding.size());
        System.out.println("Running: " + running);
        System.out.println("Total: " + total);
        System.out.println("Folded: " + folded);
    }
}
```

Chạy bằng JDK 24 hoặc bản Java mới hơn có Gatherers:

```bash
java --version
javac --version
javac GatherChoiceDemo.java
java GatherChoiceDemo
```

Kết quả mong đợi:

```text
Even squares: [4, 16, 36, 64]
Odd count: 4
Fixed: [[1, 2, 3], [4, 5, 6], [7, 8]]
Sliding count: 6
Running: [1, 3, 6, 10, 15, 21, 28, 36]
Total: 36
Folded: 36
```

Không có cờ `--enable-preview` trong ví dụ vì **Stream Gatherers đã chuẩn hóa ngay trong Java 24**. Lưu ý `Map` sinh từ `partitioningBy` không được dùng để dựa vào thứ tự lặp key; ví dụ chỉ truy vấn bucket `false`.

## 6. Ví dụ cần Gatherer tự viết: bỏ trùng **liền kề**

Giả sử các trạng thái đến theo thời gian:

```text
OK, OK, WARN, WARN, OK
```

Ta muốn:

```text
OK, WARN, OK
```

`Stream.distinct()` **không đúng**: nó loại trùng toàn cục và sẽ bỏ `OK` cuối, trong khi yêu cầu chỉ gộp những giá trị **liền kề**. Đây là bài toán cần nhớ phần tử ngay trước đó — một Gatherer có trạng thái là lựa chọn phù hợp.

Tạo `ConsecutiveDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDemo {

    private static final class Previous {
        boolean seen;
        String last;
    }

    static Gatherer<String, ?, String> collapseConsecutive() {
        return Gatherer.ofSequential(
            Previous::new,
            (state, current, downstream) -> {
                if (!state.seen || !Objects.equals(state.last, current)) {
                    state.seen = true;
                    state.last = current;
                    return downstream.push(current);
                }
                return !downstream.isRejecting();
            }
        );
    }

    public static void main(String[] args) {
        List<String> compact = Stream
            .of("OK", "OK", "WARN", "WARN", "OK")
            .gather(collapseConsecutive())
            .toList();

        List<String> globalDistinct = Stream
            .of("OK", "OK", "WARN", "WARN", "OK")
            .distinct()
            .toList();

        System.out.println("Adjacent: " + compact);
        System.out.println("Global:   " + globalDistinct);
    }
}
```

Chạy:

```bash
javac ConsecutiveDemo.java
java ConsecutiveDemo
```

Kết quả:

```text
Adjacent: [OK, WARN, OK]
Global:   [OK, WARN]
```

Các điểm cần chú ý:

- `Previous::new` tạo **trạng thái riêng cho một lần đánh giá gather**. Không chia sẻ một `Previous` mutable toàn cục giữa các pipeline.
- `integrator` nhận `state`, `current`, `downstream`, cập nhật trạng thái và quyết định có phát phần tử hay không.
- `downstream.push(current)` vừa chuyển phần tử đến bước sau, vừa trả `boolean` báo downstream còn muốn nhận thêm hay không. Khi không phát phần tử, dùng `!downstream.isRejecting()` để tôn trọng tín hiệu dừng.
- `ofSequential` nêu rõ gatherer này **xử lý theo thứ tự**. Việc thêm `.parallel()` không tự biến một stateful gatherer thiếu combiner thành gatherer song song an toàn.
- Mã có thể xử lý cả `null` nếu nguồn stream cho phép, nhờ cờ `seen` phân biệt “chưa có phần tử” với “phần tử trước là null”.

Khi cần một Gatherer riêng cho nghiệp vụ, chọn phương thức factory `Gatherer.ofSequential(...)` hoặc `Gatherer.of(...)` phù hợp, thay vì cố ép mọi thao tác thành `map` với biến mutable được giữ ngoài stream.

## 7. Bốn thành phần tạo Gatherer và quy tắc song song

`Gatherer<T, A, R>` có các tham số kiểu:

- `T`: kiểu phần tử đầu vào;
- `A`: kiểu **trạng thái nội bộ** (có thể ẩn trong `?`);
- `R`: kiểu phần tử đầu ra.

Gatherer mô tả tối đa **bốn hành vi**:

| Thành phần | Chức năng |
|---|---|
| `initializer()` | Tạo trạng thái `A` cho lần đánh giá/partition. |
| `integrator()` | Nhận phần tử đầu vào, có thể sửa trạng thái và gọi `downstream.push` từ 0 đến nhiều lần; trả về `boolean` để tiếp tục hoặc kết thúc tiêu thụ. |
| `combiner()` | Gộp trạng thái của các partition khi thuật toán **hỗ trợ** xử lý song song. |
| `finisher()` | Có thể phát đầu ra cuối cùng khi upstream kết thúc, ví dụ trả batch còn dang dở. |

Những hành vi không cần thiết có thể dùng implementation mặc định. Ví dụ `Gatherer.ofSequential(Previous::new, integrator)` đã đủ cho bài toán kề nhau; không cần tự viết `combiner` khó kiểm chứng.

### Các ràng buộc cần kiểm tra

**1. Đánh giá lazy không có nghĩa không cần bộ nhớ.** `windowFixed`, `windowSliding`, `sorted` đều có thể phải đệm dữ liệu. `toList()` sẽ giữ toàn bộ kết quả cuối trong bộ nhớ. Với stream rất lớn, hãy cân nhắc terminal operation xử lý lần lượt và cấu hình backpressure khi dữ liệu đến từ hệ thống bên ngoài.

**2. `Downstream.push` và short-circuit.** Nếu trả `false`, downstream không muốn nhận thêm; integrator tùy chỉnh phải truyền đúng tín hiệu để tránh xử lý dư. `isRejecting()` chỉ là tín hiệu *best effort*; thiết kế gatherer không được dựa vào nó để đảm bảo tính đúng đắn duy nhất.

**3. Song song cần combiner phù hợp.** Gatherer có `defaultCombiner()` **chỉ được đánh giá tuần tự**, kể cả khi stream sử dụng `parallel()`. Muốn hỗ trợ song song, phải thiết kế phép gộp trạng thái đúng ngữ nghĩa và xem xét cách combine thứ tự các partition. Đừng tự dùng chung `ArrayList` hay bộ đếm bên ngoài giữa các nhánh song song. `mapConcurrent` có cơ chế riêng dùng virtual threads; nó không đồng nghĩa với việc gọi `parallelStream()`.

**4. Trạng thái phải nằm trong vòng đời gatherer.** Không giữ reference đến state hoặc `Gatherer.Downstream` sau khi integrator/finisher trả về, không chuyển chúng tùy tiện đến thread khác; API có yêu cầu về an toàn xử lý và isolation của trạng thái.

**5. Thứ tự và tác dụng phụ.** `windowFixed`, `windowSliding`, `scan` và `fold` có ý nghĩa gắn với encounter order; `mapConcurrent` giữ thứ tự phát kết quả nhưng **thứ tự hoàn thành các mapper có thể khác nhau**. Không dùng chúng để đảm bảo thứ tự ghi ra DB/dịch vụ bên ngoài nếu mapper có side effect.

**6. Chi phí so sánh và profile.** Với dữ liệu nhỏ hoặc phép tính đơn giản, việc tạo danh sách cửa sổ hoặc điều phối concurrency có thể đắt hơn `map/filter/reduce`. Chỉ đo benchmark sau khi xác định đúng yêu cầu; tính đúng và tính dễ bảo trì là tiêu chí đầu tiên.

## 8. Những lựa chọn trông tương đương nhưng khác ngữ nghĩa

### `distinct()` và Gatherer nhớ phần tử trước

```java
Stream.of("a", "a", "b", "a").distinct().toList();
// [a, b]

// Gatherer custom collapseConsecutive (vi du phan 6):
// [a, b, a]
```

Cần phân biệt **trùng toàn cục** với **trùng kề nhau**; nếu ý định là giữ mỗi giá trị duy nhất, `distinct` đã đủ.

### `collect(groupingBy)` và `windowFixed`

```java
Map<Integer, List<String>> byLength = Stream.of("a", "bb", "c")
    .collect(java.util.stream.Collectors.groupingBy(String::length));
// Gom theo KHOA: do dai chuoi.

List<List<String>> windows = Stream.of("a", "bb", "c")
    .gather(Gatherers.windowFixed(2))
    .toList();
// [[a, bb], [c]]; chia thanh CAC DOAN Lien tiep.
```

`groupingBy` tạo `Map` theo khóa, có thể gom những phần tử ở rất xa nhau. `windowFixed` phân đoạn **theo thứ tự trong stream**, không cần một khóa group.

### `mapMulti` và Gatherer tùy chỉnh

```java
List<Integer> duplicated = Stream.of(2, 3)
    .<Integer>mapMulti((n, out) -> {
        out.accept(n);
        out.accept(n * 10);
    })
    .toList();

// [2, 20, 3, 30]
```

Nếu việc phát nhiều phần tử chỉ phụ thuộc vào **phần tử hiện tại**, dùng `mapMulti`/ `flatMap` thay vì viết `Gatherer`. Chỉ cần Gatherer khi phép biến đổi còn phụ thuộc vào **những phần tử trước/sau**, điều kiện dừng riêng hoặc phát kết quả lúc kết thúc upstream.

### `scan` và `reduce`

```java
List<Integer> prefixes = Stream.of(2, 3, 4)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList(); // [2, 5, 9]

int finalSum = Stream.of(2, 3, 4)
    .mapToInt(Integer::intValue)
    .sum(); // 9
```

Nếu chỉ cần `9` thì ưu tiên tổng cuối. Nếu cần cả **2 → 5 → 9** để phát hiện ngưỡng hoặc vẽ dữ liệu theo thời gian, `scan` phù hợp.

## 9. Xử lý lỗi và giới hạn thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `cannot find symbol: method gather(...)` hoặc `Gatherers` | Đang dùng JDK trước 24 hoặc import sai. | Kiểm tra cả `java --version`, `javac --version`; dùng JDK 24+ và import `java.util.stream.Gatherers`. |
| Dùng `IntStream.gather(...)` bị lỗi | `gather` là method của `Stream<T>`, không trực tiếp của primitive stream `IntStream`. | Cân nhắc thao tác primitive có sẵn; nếu cần thì `.boxed().gather(...)` và đo chi phí boxing. |
| `windowFixed(0)` hoặc `windowSliding(-1)` ném lỗi | Kích thước cửa sổ phải `>= 1`. | Xác thực cấu hình trước khi tạo gatherer. |
| `windowFixed` có batch cuối chỉ 1–2 phần tử | Đây là **hành vi chuẩn** đối với batch cuối chưa đủ. | Nếu nghiệp vụ không nhận batch lẻ, thêm `.filter(batch -> batch.size() == n)` sau `gather`. |
| `windowSliding(3)` với 2 phần tử trả một nhóm 2 | Với stream ngắn hơn cửa sổ, API phát **một cửa sổ ngắn**. | Cần group đủ kích thước thì lọc theo `size()`. |
| Sửa danh sách cửa sổ gây `UnsupportedOperationException` | Các window do gatherer dựng sẵn trả về **unmodifiable List**. | Tạo bản sao `new ArrayList<>(window)` khi thực sự cần sửa. |
| Thêm `.parallel()` nhưng gatherer stateful không nhanh hơn | Gatherer không có combiner thích hợp, hoặc overhead phân tách/gộp vượt lợi ích. | Xem `combiner` và tính đúng của parallel evaluation; ưu tiên đo benchmark. |
| `mapConcurrent` lỗi hoặc tác vụ không dừng ngay | Mapper lỗi; hủy tác vụ chỉ **best effort**. | Áp timeout/retry/idempotency ở chỗ gọi I/O; đừng giả định hủy tức thì. |
| Tạo Gatherer cho phép nhóm đơn giản nhưng mã trở nên dài | Bài toán đã có collector/intermediate operation chuẩn. | Quay về `map/filter/collect/reduce` hoặc Gatherer dựng sẵn. |

## 10. Bài tập và checklist

**Bài tập thực hành:**

1. Dùng `windowFixed(4)` với 10 số. Dự đoán kích thước các nhóm trước khi chạy, rồi giải thích vì sao nhóm cuối có 2 số.
2. Dùng `windowSliding(3)` với dãy `3, 6, 9, 12, 15` để tính trung bình mỗi cửa sổ và so sánh với phép `map` riêng lẻ.
3. Dùng `scan(() -> 0, Integer::sum)` để tìm **tổng đang chạy** của các khoản giao dịch; đối chiếu với `mapToInt().sum()`.
4. Thay `Gatherers.fold` ở phần 4 bằng `Collectors.joining` và giải thích sự khác nhau giữa intermediate và terminal.
5. Thử nhập các trạng thái `READY, READY, ERROR, READY` vào `collapseConsecutive`; so sánh với `distinct()`.
6. Với mapper mô phỏng I/O ở phần 4, thay `maxConcurrency` lần lượt 1, 2, 4. Kiểm tra **thứ tự kết quả** và quan sát thời gian một cách thận trọng, không kết luận tốc độ từ một lần đo.
7. Giải thích vì sao không viết `Gatherer` mới cho công việc `filter(n -> n > 0).limit(10).toList()`.

**Checklist hoàn thành:**

- [ ] Biết `Stream.gather` là intermediate operation chuẩn từ JDK 24, không cần preview.
- [ ] Chọn được `map/filter/flatMap/mapMulti` cho biến đổi không có trạng thái qua phần tử.
- [ ] Chọn được `reduce/collect` cho kết quả cuối; `gather` khi cần tiếp tục pipeline qua một biến đổi trung gian đặc biệt.
- [ ] Hiểu edge cases của `windowFixed`, `windowSliding` và biết danh sách cửa sổ unmodifiable.
- [ ] Phân biệt `scan` (phát từng prefix) và `fold` (tích lũy rồi phát kết quả).
- [ ] Biết `mapConcurrent` dùng virtual threads, giữ encounter order và hủy best effort.
- [ ] Viết được Gatherer tuần tự dùng `initializer`, `integrator`, `Downstream.push`.
- [ ] Biết parallel evaluation đòi hỏi combiner đúng; kiểm thử thứ tự, short-circuit và trạng thái.
- [ ] Đã chạy ví dụ bằng JDK được hỗ trợ và xác minh các kết quả mong đợi.

## Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): đặc tả **chuẩn hóa trong JDK 24**.
2. [Oracle Java 24 — `Stream.gather(Gatherer)`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): kiểu trả về Stream và ngữ nghĩa intermediate operation.
3. [Oracle Java 24 — `Gatherer` interface](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): initializer, integrator, combiner, finisher và quy tắc song song.
4. [Oracle Java 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): năm Gatherer dựng sẵn và các trường hợp biên.
5. [Oracle Java 24 — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push` và `isRejecting`.
6. [Oracle Java 25 — `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): xác nhận API tiếp tục có từ Java 24.
7. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): phân biệt các tính năng đã hoàn tất với những preview khác của JDK 24.
8. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): JEP 485 trong nhóm cải tiến thư viện chuẩn.
