# JEP 485: Stream Gatherers trở thành API chuẩn trong Java 24

> **Chương:** Stream Gatherers · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Stream Gatherers cho phép mở rộng pipeline `Stream` bằng các phép biến đổi trung gian có trạng thái, tạo nhiều/ít phần tử, xử lý cửa sổ dữ liệu và giới hạn xử lý đồng thời. Bài học tập trung vào **API chuẩn được đưa vào Java 24** và còn hiện diện trong JDK mới, đồng thời nêu rõ ranh giới với các cơ chế Java 24 chỉ có tính preview, incubator hoặc phụ thuộc cấu hình runtime.

## 1. Trạng thái chuẩn hóa của JEP 485 và cách đọc đúng tài liệu

**JEP 485 — Stream Gatherers** được đưa vào **Java SE 24 ngày 18/03/2025 dưới dạng API chuẩn (final)**, sau hai vòng preview:

| Java | JEP | Trạng thái tại thời điểm phát hành | Cần `--enable-preview` để gọi Gatherers? |
| --- | --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | Preview lần đầu | **Có** |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second Preview | **Có** |
| **Java 24** | **[JEP 485](https://openjdk.org/jeps/485)** | **Final / API chuẩn** | **Không** |
| Java 25 và Java 27 | API kế thừa từ Java 24 | API chuẩn vẫn được cung cấp | **Không** |

Các kiểu và phương thức ổn định trong module `java.base`:

- `java.util.stream.Gatherer<T,A,R>`: mô tả một phép biến đổi trung gian.
- `java.util.stream.Gatherers`: năm bộ gatherer có sẵn.
- `Stream<T>.gather(Gatherer<? super T, ?, R>)`: kết nối gatherer vào pipeline.
- `Gatherer.andThen(anotherGatherer)`: kết hợp hai gatherer để tái sử dụng.

**Bằng chứng đúng phiên bản:** [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) liệt kê “Stream Gatherers” độc lập với các JEP có nhãn Preview; [Javadoc `Gatherer` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html), [Javadoc `Gatherers` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html), [Javadoc `Stream.gather` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) đều ghi `Since: 24` và **không có dấu preview**. [Javadoc `Gatherers` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) tiếp tục công bố cùng API này.

> **Lưu ý về tài liệu cũ:** Trang [Oracle Core Libraries — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) hiện vẫn có dòng mô tả “This is a preview feature”, dù các ví dụ của trang hữu ích. Dòng này phản ánh nội dung chưa được cập nhật nhất quán sau khi JEP 485 hoàn thiện. Với Java 24 trở đi, **ưu tiên JEP 485, release notes và Javadoc chính thức của release đích**: sử dụng Stream Gatherers chuẩn **không** yêu cầu `--enable-preview`.

Java 24 là bản phát hành **non-LTS**, không nên chọn làm runtime dài hạn cho hệ thống mới vào cuối năm 2026. Có thể học, biên dịch và triển khai API này với một **JDK còn được hỗ trợ**, chẳng hạn **JDK 25 LTS**, rồi kiểm chứng trên runtime mục tiêu. Nếu cần kiểm tra chính xác sự thay đổi từ JDK 23 preview sang Java 24 final, dùng riêng môi trường test đúng release.

## 2. Vì sao Stream API cần một extension point mới?

Các phép trung gian truyền thống thường xử lý từng phần tử độc lập:

```java
Stream.of("a", "bb", "ccc", "dd")
        .filter(s -> s.length() >= 2)
        .map(String::toUpperCase)
        .toList(); // [BB, CCC, DD]
```

Khi yêu cầu là “cứ ba sự kiện thành một nhóm”, “tạo cửa sổ trượt”, “tính tổng tích lũy sau mỗi bản ghi”, “bỏ phần tử lặp liên tiếp”, hoặc “dừng sau một phần tử thỏa điều kiện nhưng vẫn giữ phần tử đó”, việc dùng `map`, `filter`, `flatMap` đơn lẻ thường dẫn đến mã phức tạp hoặc phải thu toàn bộ dữ liệu vào bộ nhớ.

**Gatherer là một *intermediate operation***, giống ở vị trí pipeline của `map` và `filter` nhưng linh hoạt hơn về tỉ lệ đầu vào/đầu ra và trạng thái. Nó có thể:

1. Phát **0, 1 hoặc nhiều** kết quả từ mỗi đầu vào; có thể giữ kết quả đến cuối nguồn.
2. Tạo **state riêng** cho mỗi lần thực thi hoặc mỗi phân vùng xử lý.
3. Gọi `downstream.push(result)` để phát dữ liệu vào phần tiếp theo của pipeline.
4. **Short-circuit** bằng cách trả về `false` từ `integrator` khi không muốn nhận thêm phần tử.
5. Hỗ trợ đánh giá **song song** nếu được thiết kế với `combiner` phù hợp.

### `gather` khác `collect` như thế nào?

| Khía cạnh | `Stream.gather(...)` | `Stream.collect(...)` |
| --- | --- | --- |
| Vị trí | **Trung gian**, trả về `Stream<R>` | **Kết thúc**, trả một kết quả tổng hợp |
| Số kết quả | 0, 1 hoặc nhiều phần tử ở mỗi giai đoạn | Thường tạo một container / giá trị tổng hợp |
| Pipeline tiếp tục với `filter`/`map`/`limit` | **Có** | Không (muốn tiếp tục phải tạo Stream mới) |
| Cửa sổ, tổng tích lũy, khử trùng lặp liên tiếp | Dùng trực tiếp gatherer | Thường phải viết collector/chuyển đổi khác |
| Song song | Phụ thuộc `combiner` và ngữ nghĩa gatherer | Phụ thuộc đặc tính collector và combiner |

Không cần thay mọi `map`/`filter`/`reduce` bằng `gather`. Các phép cơ bản vốn rõ ràng, hiệu quả và dễ tối ưu; gatherer có ích nhất khi pipeline đòi hỏi **trạng thái qua nhiều phần tử hoặc cách phát kết quả không thông thường**.

### Luồng dữ liệu tổng quát

```mermaid
flowchart LR
    A["Nguồn Stream<T>"] --> B["filter / map (tùy chọn)"]
    B --> C["gather(Gatherer<T,A,R>)"]
    C --> D["Phát 0..n phần tử R"]
    D --> E["map / filter / limit ..."]
    E --> F["terminal: toList / collect ..."]
```

Dù gatherer có thể giữ state, pipeline Stream vẫn **lazy**: nếu chưa gọi terminal operation như `toList`, `count` hoặc `forEach`, chưa có lý do để kỳ vọng việc xử lý nguồn đã chạy.

## 3. Năm gatherer dựng sẵn trong `Gatherers`

Java 24 cung cấp **đúng năm** factory hữu ích. Ví dụ sau dùng `Stream` đối tượng trong `java.util.stream`; muốn xuất phát từ `IntStream`, `LongStream` hoặc `DoubleStream`, dùng `boxed()` khi cần chuyển sang `Stream<Wrapper>` trước khi gọi `gather`.

| Factory | Chức năng | Số kết quả | Lưu ý quan trọng |
| --- | --- | --- | --- |
| `windowFixed(n)` | Gom **nhóm không chồng lấn** theo thứ tự nhận | Một `List<T>` cho mỗi nhóm | Nhóm cuối có thể thiếu phần tử; `n >= 1` |
| `windowSliding(n)` | Gom **cửa sổ trượt**, dịch một phần tử mỗi lần | Nhiều `List<T>` chồng lấn | Nguồn ngắn hơn n tạo **một** cửa sổ ngắn; `n >= 1` |
| `fold(initial, folder)` | Gộp theo thứ tự, chỉ phát **một kết quả cuối** nếu thành công | Một phần tử | Phù hợp tích lũy phụ thuộc thứ tự; `reduce` đơn giản vẫn nên ưu tiên |
| `scan(initial, scanner)` | Tích lũy lũy tiến, **phát mỗi trạng thái mới** | Một phần tử trên mỗi đầu vào | Không phát giá trị khởi đầu riêng |
| `mapConcurrent(max, mapper)` | Chạy ánh xạ đồng thời bằng **virtual threads** | Một kết quả trên mỗi đầu vào khi thành công | Bảo toàn thứ tự kết quả; phải kiểm soát I/O, timeout, hủy tác vụ |

### 3.1. `windowFixed` — phân nhóm theo số lượng

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindows {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

Ứng dụng: gửi log theo lô, chia sự kiện thành nhóm tối đa n phần tử, xử lý các đơn hàng theo batch. Khi nguồn rỗng, không có cửa sổ nào; **cửa sổ cuối được giữ**, kể cả ít hơn n. Mỗi cửa sổ là một **`List` không thể thay đổi (unmodifiable)**; không gọi `add`/`remove` trực tiếp lên danh sách do gatherer phát ra.

Nếu chỉ cần chia `List` đã có bằng chỉ số, vòng lặp hoặc `List.subList` có thể đơn giản hơn. `windowFixed` có lợi khi đang xử lý **Stream** và còn các phép trung gian tiếp theo.

### 3.2. `windowSliding` — cửa sổ trượt phục vụ xu hướng

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class MovingAverage {
    public static void main(String[] args) {
        List<Double> averages = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages);
        // [20.0, 30.0, 40.0]
    }
}
```

Các cửa sổ tương ứng: `[10,20,30]`, `[20,30,40]` và `[30,40,50]`. Phần tử xuất hiện trong nhiều cửa sổ nên phép tính nặng có thể bị lặp. Nếu nguồn **ít hơn ba phần tử**, `windowSliding(3)` trả về một cửa sổ chứa số phần tử hiện có; nếu nguồn **rỗng**, trả về stream rỗng.

Khi nghiệp vụ yêu cầu **chỉ** cửa sổ đủ n phần tử, phải lọc rõ:

```java
var complete = Stream.of(1, 2)
        .gather(Gatherers.windowSliding(3))
        .filter(window -> window.size() == 3)
        .toList(); // []
```

Không giả định mọi cửa sổ trượt đều đủ kích thước nếu dữ liệu ban đầu quá ngắn.

### 3.3. `fold` — một kết quả cuối

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldExample {
    public static void main(String[] args) {
        String joined = Stream.of("A", "B", "C")
                .gather(Gatherers.fold(
                        () -> "",
                        (current, next) -> current + next))
                .findFirst()
                .orElseThrow();

        System.out.println(joined); // ABC
    }
}
```

`fold` có ngữ nghĩa **gộp theo thứ tự** và chỉ phát kết quả khi tích lũy hoàn tất (trừ khi lỗi). Khi tính tổng số nguyên đơn giản, `mapToInt(...).sum()` hoặc `reduce` thường ngắn và phù hợp hơn. `fold` hữu ích khi cần một pipeline trung gian trả ra **khác kiểu** nhưng vẫn muốn xử lý tiếp kết quả như Stream.

### 3.4. `scan` — tổng tích lũy sau mỗi sự kiện

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotals {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(2, 3, -1, 5)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals); // [2, 5, 4, 9]
    }
}
```

Giá trị đầu là **`0` chỉ để khởi tạo state**, không được phát ra như phần tử đầu tiên. Nếu nguồn có n phần tử, `scan` thành công sẽ phát n giá trị tích lũy. Ứng dụng: số dư sau giao dịch, lượng tồn kho theo sự kiện, số lỗi cộng dồn.

Nếu tổng có thể vượt `Integer.MAX_VALUE`, thay `Integer` bằng `Long` hoặc `BigInteger` theo yêu cầu độ chính xác. API Gatherers không tự áp chính sách chống tràn.

### 3.5. `mapConcurrent` — ánh xạ đồng thời với virtual threads

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ConcurrentLookups {
    static String simulateBlockingCall(int id) {
        try {
            Thread.sleep(100); // minh họa thao tác có chờ I/O
            return "record-" + id;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Bị gián đoạn", e);
        }
    }

    public static void main(String[] args) {
        List<String> records = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.mapConcurrent(3, ConcurrentLookups::simulateBlockingCall))
                .toList();

        System.out.println(records);
        // [record-1, record-2, record-3, record-4, record-5]
    }
}
```

`maxConcurrency=3` giới hạn số phép gọi `mapper` đang thực hiện đồng thời trong **giai đoạn gatherer đó**; API dùng virtual threads và **giữ thứ tự phát kết quả theo nguồn có thứ tự**. Không cần gọi `parallel()` để kích hoạt tính đồng thời trong `mapConcurrent`. Phù hợp tác vụ có **thời gian chờ I/O** (gọi dịch vụ, truy vấn được kiểm soát); không mặc nhiên tăng tốc phép tính CPU-bound.

Cần lưu ý:

- `maxConcurrency` phải **≥ 1**, giống `windowSize`; giá trị không hợp lệ bị từ chối với `IllegalArgumentException`.
- Các tác vụ có thể hoàn tất **không theo thứ tự**, nhưng kết quả phát xuống vẫn theo thứ tự nguồn; một tác vụ chậm phía trước có thể trì hoãn đầu ra.
- Khi downstream dừng hoặc xảy ra lỗi, việc hủy các tác vụ đang chạy chỉ là **best effort**. Với HTTP/database, hãy đặt **timeout**, truyền tín hiệu hủy khi có thể và quản lý giới hạn kết nối/rate limit riêng.
- Khi `mapper` thất bại, gatherer phát lỗi tại điểm cần trả kết quả, và những công việc còn lại được cố gắng hủy; kiểm thử chính sách retry/exception của hệ thống.
- `mapper` có thể chạy đồng thời: tránh dùng dữ liệu mutable dùng chung không đồng bộ; giới hạn theo tài nguyên thực, **không đồng nhất số virtual threads với số kết nối database**.

[Đối chiếu trực tiếp Javadoc `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) để xem cam kết bảo toàn thứ tự, phạm vi đồng thời và ngữ nghĩa hủy tác vụ.

## 4. Viết Gatherer riêng: bốn thành phần chức năng

Kiểu `Gatherer<T,A,R>` mô tả:

| Thành phần | Trách nhiệm | Có thể bỏ qua? |
| --- | --- | --- |
| `initializer()` | Tạo state `A` cho lần thực thi/phân vùng | Có thể dùng mặc định với gatherer không state |
| `integrator()` | Nhận input `T`, cập nhật state, phát `R` qua `downstream.push` | **Bắt buộc** |
| `combiner()` | Gộp state của các phân vùng khi thực thi song song | Mặc định là `defaultCombiner()` => **chạy tuần tự** |
| `finisher()` | Phát kết quả cuối sau khi nguồn kết thúc | Không cần khi không có xử lý cuối |

Các factory `Gatherer.ofSequential(...)` và `Gatherer.of(...)` giúp xây gatherer mà không cần tự triển khai interface. `ofSequential` là lựa chọn tốt cho trạng thái phụ thuộc chặt vào thứ tự. `of` dành cho biến đổi stateless, có thể song song; muốn parallel stateful thực sự thì phải cung cấp **combiner hợp lệ** và đánh giá ngữ nghĩa kết hợp.

### 4.1. Ví dụ custom: bỏ các bản ghi trùng **liên tiếp**

`Stream.distinct()` khử trùng lặp trên **toàn bộ** stream, trong khi yêu cầu log/sự kiện đôi khi chỉ bỏ bản ghi giống **ngay trước nó**: `A,A,B,A,A,C` → `A,B,A,C`.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class AdjacentDistinct {
    static <T> Gatherer<T, ?, T> distinctAdjacent() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    if (!state.hasPrevious || !Objects.equals(state.previous, element)) {
                        state.hasPrevious = true;
                        state.previous = element;
                        return downstream.push(element);
                    }
                    return true;
                });
    }

    public static void main(String[] args) {
        List<String> result = Stream.of("A", "A", "B", "A", "A", "C")
                .gather(distinctAdjacent())
                .toList();

        System.out.println(result); // [A, B, A, C]
    }
}
```

Diễn giải:

1. `State` giữ xem đã gặp phần tử trước chưa; không cần `synchronized` vì gatherer được khai báo `ofSequential`.
2. Với phần tử khác giá trị trước, `downstream.push(element)` đẩy dữ liệu xuống giai đoạn tiếp theo.
3. `push` trả `false` nếu downstream không nhận thêm kết quả; integrator chuyển tiếp giá trị này để cho phép **dừng sớm**.
4. Với phần tử bị loại vì trùng liên tiếp, integrator trả `true` để tiếp tục duyệt nguồn.
5. State được tạo mới mỗi lần xử lý, không dùng biến `static` mutable giữa các stream.

**Bẫy:** `stream.parallel().gather(distinctAdjacent())` không khiến gatherer này tự xử lý song song, bởi combiner mặc định chỉ cho phép đánh giá tuần tự. Đổi sang `Gatherer.of(...)` và ghép state tùy tiện sẽ phá ngữ nghĩa “liền kề” tại ranh giới phân vùng. Chỉ song song hóa khi có thuật toán kết hợp đúng, được kiểm thử với nhiều thứ tự chia đầu vào.

### 4.2. Ví dụ custom: dừng ngay sau phần tử thỏa điều kiện

`Stream.takeWhile(predicate)` **không giữ** phần tử đầu tiên làm predicate sai. Khi nghiệp vụ muốn giữ phần tử đánh dấu kết thúc (ví dụ trạng thái `DONE`), gatherer custom có thể dừng **sau khi phát** phần tử đó:

```java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StopInclusive {
    static <T> Gatherer<T, ?, T> untilInclusive(Predicate<? super T> stop) {
        return Gatherer.ofSequential((unused, element, downstream) ->
                downstream.push(element) && !stop.test(element));
    }

    public static void main(String[] args) {
        List<String> result = Stream.of("QUEUED", "RUNNING", "DONE", "IGNORED")
                .gather(untilInclusive("DONE"::equals))
                .toList();

        System.out.println(result); // [QUEUED, RUNNING, DONE]
    }
}
```

Phương thức này không lưu state riêng nên dùng overload stateless của `ofSequential`. Sau khi phát phần tử điều kiện kết thúc, integrator trả `false`, khiến pipeline thôi yêu cầu các phần tử tiếp. **Lưu ý:** các nguồn dữ liệu có prefetch hoặc upstream có side effect vẫn có thể đã thực hiện một phần công việc; short-circuit không đồng nghĩa rollback mọi thao tác trước đó.

### 4.3. Compose nhiều gatherer bằng `andThen`

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class CompositeGatherers {
    public static void main(String[] args) {
        Gatherer<Integer, ?, List<Integer>> pairWindows = Gatherers.windowFixed(2);
        Gatherer<List<Integer>, ?, Integer> pairSums =
                Gatherer.ofSequential((unused, pair, downstream) ->
                        downstream.push(pair.stream()
                                .mapToInt(Integer::intValue).sum()));

        var pairsThenSums = pairWindows.andThen(pairSums);

        System.out.println(Stream.of(1, 2, 3, 4, 5)
                .gather(pairsThenSums)
                .toList());
        // [3, 7, 5]
    }
}
```

Khi hai gatherer được ghép bằng `andThen`, chúng tạo một gatherer mới có kiểu đầu vào từ bước trước và kiểu đầu ra từ bước sau. Cũng có thể viết hai lời gọi `gather` liên tiếp; JVM **có thể** tối ưu/fuse tùy implementation, nhưng không nên viết test dựa trên chi tiết tối ưu nội bộ.

Để mã dễ hiểu, không cần đưa mọi phép `map` thành Gatherer: ví dụ trên trong sản phẩm thông thường có thể ngắn hơn bằng `.gather(Gatherers.windowFixed(2)).map(pair -> ...)`. `andThen` phát huy tác dụng khi **đóng gói những Gatherer tái sử dụng**.

## 5. Giới hạn song song, thứ tự và khả năng dừng sớm

**Gatherer không mặc nhiên song song chỉ vì upstream có `parallel()`.** Theo hợp đồng `Gatherer`, khi combiner là `defaultCombiner()`, phép gather chỉ được đánh giá tuần tự. Để hỗ trợ parallel stateful một cách đúng đắn, state phải tách biệt giữa các phân vùng và `combiner` phải gộp được state một cách xác định; không truy cập state đã giao cho combiner/finisher như state đang hoạt động.

```mermaid
flowchart TD
    A["Đọc yêu cầu biến đổi"] --> B{"Có Gatherers dựng sẵn phù hợp?"}
    B -- "Có" --> C["Dùng window / fold / scan / mapConcurrent"]
    B -- "Không" --> D{"Cần state hay short-circuit?"}
    D -- "Không" --> E["Ưu tiên map / filter / flatMap"]
    D -- "Có" --> F["Tạo Gatherer.ofSequential"]
    F --> G{"Có nhu cầu song song thật?"}
    G -- "Không" --> H["Giữ tuần tự, kiểm tra tính đúng"]
    G -- "Có" --> I["Thiết kế initializer + combiner đúng"]
    I --> J["Kiểm chứng partitioning, ordering và hiệu năng"]
```

Các trường hợp dễ sai:

- **Tính toán phụ thuộc encounter order:** `scan` và khử trùng lặp liền kề cần state có thứ tự. Đánh giá song song không bảo đảm nhanh hơn, và đôi khi bị buộc tuần tự.
- **Downstream ngừng nhận:** `downstream.push(...)` có thể trả `false`; custom integrator nên tôn trọng tín hiệu và không tiếp tục gửi kết quả.
- **Finisher cuối nguồn:** chỉ dùng khi phép toán cần phát kết quả khi hết input; không đảm bảo finisher sẽ chạy “đúng một lần cho cả pipeline” trong mọi triển khai song song do cơ chế phân vùng và tối ưu.
- **Nguồn vô hạn:** `windowFixed`, `scan` hoặc gatherer custom có thể hoạt động với nguồn vô hạn nếu downstream đủ điều kiện dừng. Ngược lại, `fold` cần chờ nguồn kết thúc nên không phù hợp nếu không giới hạn input.
- **Bộ nhớ:** `windowSliding(n)` giữ dữ liệu cửa sổ, có thể phân bổ nhiều danh sách; n quá lớn làm tăng tiêu thụ bộ nhớ. `mapConcurrent(n, ...)` giữ tối đa n mapper đang chạy nhưng đầu ra có thể phải đợi kết quả trước.
- **Ngoại lệ:** Exception trong mapper/integrator/finisher có thể chấm dứt pipeline; ứng dụng nên định nghĩa rõ retry, timeout, đóng resource và kiểm thử đường đi bất thường.

### Những hợp đồng cần giữ khi tự viết Gatherer

- Mỗi lượt `initializer` phải trả state độc lập; không chia sẻ state mutable ngoài pipeline.
- `integrator` nên tránh thay đổi upstream collection và không lưu tham chiếu `downstream` sau khi kết thúc lời gọi.
- Hành vi phải nhất quán nếu gatherer được gọi nhiều lần với các stream khác nhau.
- Không giả định thứ tự gọi callback, số lượng partition, hay thời điểm thực thi trước terminal operator.
- Với `mapConcurrent`, đồng thời diễn ra **bên trong gatherer**, không đồng nghĩa mọi bước phía trước/phía sau đều chạy parallel.

Nguồn chuẩn: [`Gatherer` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) và [`Stream.gather` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html).

## 6. Biên dịch, build và chạy trên Java 24 trở lên

### Chạy ví dụ bằng `javac`, không cần preview

Ví dụ với file `FixedWindows.java` đã tạo ở trên:

```text
java -version
javac -version

javac --release 24 FixedWindows.java
java FixedWindows
```

Kết quả: `[[1, 2, 3], [4, 5, 6], [7, 8]]`.

`--release 24` chỉ có thể được sử dụng với compiler hiểu release 24. Nếu đang dùng `javac` JDK 21, sẽ không có `Gatherer`/`Stream.gather` và không thể yêu cầu `--release 24`. Nếu dùng **JDK 25 LTS** hoặc JDK mới hơn, vẫn có thể biên dịch với `--release 24` để nhắm API/class-file Java 24; cần kiểm thử trên runtime đích.

**Không thêm `--enable-preview` chỉ để dùng JEP 485 trên JDK 24+**. Preview chỉ cần cho **tính năng khác** chưa chuẩn hóa ở release đó. Trên JDK 22/23, bản Stream Gatherers preview có khác biệt về trạng thái phát hành và yêu cầu cờ preview; không dùng bytecode preview cũ như runtime library cho production mới.

### Gradle

Chọn JDK phù hợp cho toolchain và cấu hình mức tương thích theo mục tiêu:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25) // JDK 25 LTS
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24) // API và bytecode tối thiểu cho Gatherers
}
```

Đối với ứng dụng thực sự chạy trên JDK 25 LTS, có thể dùng `options.release.set(25)` theo chính sách tương thích của dự án. Ví dụ trên minh họa khả năng **compile bằng JDK còn hỗ trợ, target API Java 24**; không có `--enable-preview` vì JEP 485 là chuẩn.

Nếu chạy **Gradle daemon trên Java 24**, cần bản Gradle phù hợp: [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) ghi Java 24 được hỗ trợ chạy Gradle từ **8.14**. Một Gradle wrapper cũ hơn có thể chạy bằng JDK khác nhưng sử dụng toolchain 24 theo khả năng phiên bản; luôn kiểm tra `./gradlew -version` và `./gradlew -q javaToolchains` trước khi kết luận.

### Maven

Đối với dự án dùng JDK 25 làm compiler và target Java 24:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>
```

Đảm bảo `mvn -version` cho thấy Maven chạy bằng JDK phù hợp, hoặc sử dụng **Maven Toolchains** để chọn compiler. Không cần `enablePreview` cho JEP 485. Khi test, cấu hình JDK runtime giống môi trường đích; nếu dự án target JDK 24 mà production dùng JDK 25+, thực thi integration test trên ít nhất một runtime đúng production.

### Class-file và tương thích thư viện

`javac --release 24` tạo class-file major **68** khi không dùng tính năng preview khác. JVM Java 21 (major tối đa 65) không thể nạp class major 68. Ngược lại, việc JDK 25+ hiểu major 68 chỉ xác nhận điều kiện định dạng; vẫn phải kiểm tra API, provider, dependency native và hành vi runtime.

Nếu **đích triển khai bắt buộc là Java 21**, không thể gọi `Stream.gather` chuẩn qua Java 21 vì API này được giới thiệu ở Java 24; cần refactor bằng các phép Stream/cấu trúc dữ liệu tương thích Java 21 hoặc nâng JVM triển khai. Không kỳ vọng `--release 21` có thể gọi một API lần đầu có ở 24.

## 7. Ví dụ ứng dụng thực tế: xử lý sự kiện theo cửa sổ và kiểm tra kết quả

Giả sử một dịch vụ giám sát nhận dữ liệu nhiệt độ đã sắp theo thời gian và cần tính trung bình mỗi **ba mẫu liên tiếp** để tìm giai đoạn quá nóng. Có thể giữ toàn bộ pipeline lazy đến terminal operator:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class TemperatureAlerts {
    public record Reading(int second, double celsius) {}
    public record WindowAlert(int endSecond, double average) {}

    public static void main(String[] args) {
        List<Reading> readings = List.of(
                new Reading(0, 28),
                new Reading(1, 34),
                new Reading(2, 38),
                new Reading(3, 40),
                new Reading(4, 31));

        List<WindowAlert> alerts = readings.stream()
                .gather(Gatherers.windowSliding(3))
                .filter(window -> window.size() == 3)
                .map(window -> {
                    double avg = window.stream()
                            .mapToDouble(Reading::celsius)
                            .average()
                            .orElseThrow();
                    int ending = window.getLast().second();
                    return new WindowAlert(ending, avg);
                })
                .filter(alert -> alert.average() >= 35.0)
                .toList();

        System.out.println(alerts);
        // [WindowAlert[endSecond=3, average=37.333333333333336],
        //  WindowAlert[endSecond=4, average=36.333333333333336]]
    }
}
```

Cửa sổ thứ nhất `[28,34,38]` có trung bình 33.333… nên bị lọc; cửa sổ thứ hai `[34,38,40]` có trung bình 37.333…; thứ ba `[38,40,31]` có trung bình 36.333…. `windowSliding` xử lý cửa sổ, `map` chuyển sang DTO và `filter` giữ ngưỡng cảnh báo.

**Điều kiện của ví dụ:** `readings` đã có encounter order tương ứng thời gian. Nếu dữ liệu đến **không đúng thứ tự**, cửa sổ phản ánh thứ tự của nguồn Stream, không tự sắp theo timestamp; phải sắp xếp hoặc xác định chiến lược xử lý sự kiện trễ trước khi tính.

### Kiểm thử cần thực hiện

| Nhóm kiểm thử | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Nhóm cố định thiếu dữ liệu | `[1,2,3,4,5]` với `windowFixed(3)` | `[[1,2,3],[4,5]]` |
| Sliding không đủ n | `[1,2]` với `windowSliding(3)` | `[[1,2]]`; sau `filter(size==3)` là `[]` |
| Sliding rỗng | Stream rỗng với `windowSliding(3)` | Không phát cửa sổ |
| Scan có số âm | `[2,3,-1,5]` | `[2,5,4,9]` |
| Khử trùng lặp liền kề | `A,A,B,A,A,C` | `A,B,A,C` |
| Short-circuit giữ mốc | `QUEUED,RUNNING,DONE,IGNORED` | `QUEUED,RUNNING,DONE` |
| `mapConcurrent` | 5 input, concurrency 3, thời gian xử lý thay đổi | Kết quả bảo toàn encounter order; mapper đồng thời không vượt cấu hình |
| Dữ liệu đầu vào vô hạn | `Stream.iterate(...)` kết hợp gatherer dừng hoặc `limit` | Pipeline kết thúc, không treo vô hạn |
| Lỗi mapper | Một mapper ném exception | Pipeline báo lỗi; kiểm tra timeout, tác vụ đang chạy được hủy ở mức best effort |

Khi dùng `mapConcurrent` để gọi API, nên đo **throughput, tail latency, số kết nối thực, lỗi timeout và độ trễ do giữ thứ tự**, rồi chọn `maxConcurrency` phù hợp. Không mặc định giá trị càng cao càng tốt.

## 8. Khi nào chọn Gatherers trong dự án đang nâng cấp JDK?

| Yêu cầu | Lựa chọn khuyến nghị | Vì sao |
| --- | --- | --- |
| Lọc hoặc biến đổi độc lập | `filter`, `map` | Ngắn gọn và tối ưu sẵn |
| Gộp hết stream thành một kết quả | `reduce` hoặc `collect` | Phép terminal trực tiếp, dễ hiểu |
| Chia dữ liệu từ Stream theo lô | `Gatherers.windowFixed` | Có sẵn từ Java 24, giữ nhóm cuối |
| Cửa sổ theo số lượng phần tử | `Gatherers.windowSliding` | Giữ cửa sổ trượt theo encounter order |
| Tổng/số liệu tích lũy mỗi bước | `Gatherers.scan` | Trả lại trạng thái trung gian |
| Gom phụ thuộc thứ tự thành một phần tử Stream | `Gatherers.fold` | Có thể nối tiếp trong pipeline |
| Gọi nhiều I/O trong giới hạn và cần giữ thứ tự | `Gatherers.mapConcurrent` | Bounded concurrency bằng virtual threads |
| Khử lặp liên tiếp hoặc dừng sau marker | Gatherer custom tuần tự | Chủ động state và short-circuit |
| Triển khai bắt buộc trên Java 21 | Mã không phụ thuộc `Gatherer` hoặc nâng runtime | Java 21 chưa cung cấp API này |
| Xây hệ thống mới cuối 2026 | JDK LTS còn được cập nhật (ví dụ 25), dùng Gatherers chuẩn | Không phải gắn vòng đời hệ thống với JDK 24 non-LTS |

## 9. Bẫy và hiểu nhầm thường gặp

**“JEP 485 cần `--enable-preview`.”** Không đúng với **Java 24 trở lên**. Đó là yêu cầu của **JEP 461/473** trong JDK 22/23. Nếu một trang hướng dẫn còn ghi preview, so theo Java API Specification chính thức của phiên bản đang dùng.

**“`windowSliding(3)` luôn phát danh sách ba phần tử.”** Không đúng khi số phần tử đầu vào ít hơn ba: nó phát **một cửa sổ ngắn** (nếu nguồn không rỗng). Nếu chỉ chấp nhận đủ ba giá trị, dùng `filter(window -> window.size() == 3)`.

**“`parallel().gather(...)` khiến mọi gatherer nhanh hơn.”** Không đúng: gatherer không có combiner song song hóa được vẫn được đánh giá tuần tự. Cần benchmark trên workload thực tế; các bước có thứ tự và tạo list mới có thể làm tăng bộ nhớ.

**“`mapConcurrent` bảo đảm các lời gọi I/O đều hủy ngay.”** Không. Hủy là **best effort** và không thay thế timeout, giới hạn kết nối, chính sách retry hay xử lý idempotency.

**“Có Gatherers thì nên bỏ collector.”** Không. `Collector` rất phù hợp khi kết thúc pipeline bằng `Map`, `List`, thống kê hoặc một kết quả duy nhất; Gatherer giải quyết một nhóm yêu cầu biến đổi **trung gian**.

**“`Gatherer` là một dạng virtual thread.”** Không. `Gatherer` là API mở rộng Stream; chỉ một số phép xử lý như `Gatherers.mapConcurrent` **sử dụng virtual threads**. API này cũng không gắn trực tiếp với AOT, Class-File API hoặc các thuật toán mật mã hậu lượng tử. Chúng là **những thay đổi độc lập** trong Java 24 với trạng thái hỗ trợ khác nhau.

## 10. Checklist sử dụng trong thực tế

- [ ] Xác nhận runtime Java **24 trở lên**, ưu tiên nhánh **đang được bảo trì** trong production.
- [ ] Xác nhận API là **JEP 485 final**, không thêm preview flag vì Gatherers.
- [ ] Chọn built-in gatherer phù hợp trước khi tự viết custom.
- [ ] Đối chiếu semantics của cửa sổ cuối, stream rỗng, dữ liệu lặp, encounter order và short-circuit.
- [ ] Với state custom, dùng `ofSequential` trừ khi đã thiết kế combiner đúng và kiểm thử phân vùng.
- [ ] Với `mapConcurrent`, đặt giới hạn concurrency, timeout và kiểm tra hủy/lỗi.
- [ ] Chạy unit/integration tests với dữ liệu biên và JDK mà ứng dụng sẽ chạy thực tế.
- [ ] Đo hiệu năng trên tập dữ liệu đại diện; không giả định Gatherers luôn tốt hơn các phép Stream sẵn có.
- [ ] Nếu ứng dụng vẫn phải chạy Java 21, không cố compile `Stream.gather` bằng `--release 21`; đánh giá chi phí nâng runtime.

## Tài liệu chính thức và kiểm chứng phiên bản

1. [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) — mốc final trong Java 24 và mục tiêu mở rộng Stream API.
2. [JEP 461 — Stream Gatherers (Preview)](https://openjdk.org/jeps/461), [JEP 473 — Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — lịch sử trước Java 24, **không dùng làm trạng thái API hiện tại**.
3. [Javadoc Java 24 — `Gatherer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — khái niệm, thành phần, `ofSequential`/`of`, combiner, short-circuit.
4. [Javadoc Java 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — năm factory chuẩn và hành vi cửa sổ/đồng thời.
5. [Javadoc Java 24 — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) — phép intermediate stateful, `Since: 24`.
6. [Javadoc Java 27 — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — xác minh API vẫn tồn tại tại mốc 11/2026.
7. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — xác nhận JEP 485 phát hành trong Java 24 và phân biệt các JEP có nhãn preview/incubator.
8. [Oracle Core Libraries — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) — bài viết và ví dụ bổ sung; **chú thích preview trên trang chưa nhất quán** với bản API Java 24 final.
9. [Gradle Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/) — công cụ xây dựng phù hợp phiên bản đích.

> **Ghi nhớ:** `JEP 485` biến `Stream.gather` và `Gatherers` thành **API chuẩn từ Java 24**, vẫn dùng được trên JDK mới như 25/27 mà không cần preview flag. Giá trị bền vững là khả năng viết biến đổi trung gian có trạng thái, cửa sổ và xử lý đồng thời có giới hạn; mức tương thích runtime và chiến lược kiểm thử phải được quyết định theo **JDK triển khai thực tế**.
