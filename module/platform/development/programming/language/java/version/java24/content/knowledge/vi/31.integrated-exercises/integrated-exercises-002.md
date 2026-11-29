# Tạo pipeline xử lý dữ liệu với built-in gatherer và custom gatherer

> **Chương:** Thực hành tổng hợp Java 24 — **JAVA_VERSION_JAVA24**. Bài thực hành xây dựng một **pipeline xử lý dữ liệu có thể chạy độc lập** bằng `Stream.gather(...)`, kết hợp **gatherers có sẵn** (`windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent`) với **custom gatherers** có trạng thái, hỗ trợ ghép nhóm theo điều kiện nghiệp vụ và xử lý nhóm cuối trong `finisher`. Ngoài kết quả đúng, bài còn tập trung vào short-circuiting, backpressure, quản lý trạng thái, giới hạn bộ nhớ và kiểm thử khi nâng JDK.

**Tính cập nhật — 29/11/2026:** **JEP 485 — Stream Gatherers** đã trở thành API **chuẩn từ JDK 24** sau các bản preview ở JDK 22 (JEP 461) và JDK 23 (JEP 473). `Stream.gather`, `java.util.stream.Gatherer` và `Gatherers` tiếp tục tồn tại trong JDK 25–27. **Trên JDK 24+ không cần `--enable-preview`** chỉ để dùng gatherers. `mapConcurrent` sử dụng **virtual threads**, giữ thứ tự encounter của stream, nhưng không bảo đảm mapper hoàn thành theo thứ tự và không tự biến mọi workload CPU-bound thành nhanh hơn.

## 1. Kết quả học tập

Sau khi hoàn thành, bạn sẽ có thể:

1. Phân biệt `map`, `filter`, `collect` với thao tác trung gian tổng quát `gather`.
2. Sử dụng đúng năm built-in gatherers và biết chúng tạo **0, 1 hoặc nhiều** phần tử đầu ra như thế nào.
3. Kết hợp các thao tác thành một **pipeline có kết quả tái lập**, không phải những ví dụ rời rạc.
4. Viết custom gatherer **loại bản ghi trùng liên tiếp** mà không chia sẻ trạng thái toàn cục.
5. Viết custom gatherer **gom nhóm theo tổng ngưỡng**, sử dụng `initializer`, `integrator` và `finisher`.
6. Đưa dữ liệu xuống bước sau bằng `downstream.push(...)` và xử lý `false` đúng ngữ nghĩa.
7. Giải thích vì sao `ofSequential(...)` thường đúng hơn việc tự khai báo một `combiner` không an toàn.
8. Đối chiếu `windowFixed` với `windowSliding`, nhất là nhóm cuối và stream rỗng/ngắn.
9. Dùng `scan` để tạo các tổng từng bước, `fold` để tổng hợp đầu ra cuối cùng.
10. Dùng `mapConcurrent` với **giới hạn concurrency** và mapper tương đối độc lập.
11. Kiểm chứng bằng assertions, dữ liệu biên và các ca lỗi dự kiến.
12. Xây dựng checklist áp dụng gatherers trên Java 24–27 với đúng kỳ vọng về thứ tự, hiệu năng và bảo mật dữ liệu.

**Điều kiện:** Biết `Stream`, records, lambda, `List` và Java generics. Có **JDK 24+** với `javac`/`java`. Mã ví dụ là Java thuần; không yêu cầu Gradle, Maven, thư viện ngoài hoặc bật preview.

## 2. Khi nào cần gatherer thay vì map/filter/collect?

`Stream.map` biến **một** phần tử thành **một** phần tử. `filter` giữ hoặc bỏ phần tử dựa vào predicate. `collect` là **terminal operation** gom kết quả vào một cấu trúc sau khi stream hoàn tất.

Một số bài toán không khớp trực tiếp với các phép này:

- Tạo **cửa sổ** 3 mẫu dữ liệu từ một stream liên tục.
- Phát ra **tổng tích lũy** sau mỗi phần tử.
- Gom thành **những lô có kích thước thay đổi** dựa trên tổng tải.
- Tránh bản ghi có **sequence trùng với bản ghi liền kề trước đó**.
- Thực hiện enrichment có **concurrency tối đa** nhưng giữ encounter order.
- Phát lô còn dở ở **cuối nguồn**.

`Gatherer<T, A, R>` hỗ trợ một thao tác trung gian tùy biến: nhận `T`, có thể giữ state kiểu `A`, và phát đầu ra kiểu `R`.

~~~mermaid
flowchart LR
    A["Stream<T> nguồn"] --> B["filter / map"]
    B --> C["gather(custom)"]
    C --> D["gather(built-in)"]
    D --> E["map / gather khác"]
    E --> F["toList / reduce / forEach"]
~~~

**Phân biệt quan trọng:** `Stream.gather` vẫn là **intermediate operation và lazy**; mã trong integrator không chạy khi bạn chỉ tạo pipeline, mà được thực thi khi có **terminal operation** như `toList()`, `count()` hoặc `findFirst()`.

## 3. API quan trọng theo JDK

| Phiên bản | Trạng thái gatherers | Cách biên dịch |
|---|---|---|
| **JDK 21** | Chưa có `Stream.gather` | Không thể biên dịch trực tiếp ví dụ Java 24 |
| **JDK 22** | **JEP 461 — Preview** | Phải bật preview đúng JDK 22 |
| **JDK 23** | **JEP 473 — Second Preview** | Phải bật preview đúng JDK 23 |
| **JDK 24** | **JEP 485 — Final** | `javac Example.java`, **không cần preview** |
| **JDK 25–27** | API chuẩn vẫn được hỗ trợ | Tiếp tục dùng API chuẩn; kiểm thử theo bản JDK đích |

Các kiểu nằm trong package `java.util.stream`:

~~~java
import java.util.stream.Stream;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
~~~

### 3.1. Năm built-in gatherers

| Built-in | Đầu vào / đầu ra | Ngữ nghĩa |
|---|---|---|
| `Gatherers.windowFixed(n)` | `T → List<T>` | Gom thành các nhóm **không chồng lấp** tối đa n phần tử; nhóm cuối có thể nhỏ hơn n |
| `Gatherers.windowSliding(n)` | `T → List<T>` | Mỗi cửa sổ đủ n phần tử **dịch một vị trí**; nếu toàn bộ input ngắn hơn n, phát một cửa sổ chứa toàn bộ input |
| `Gatherers.scan(initial, op)` | `T → R` | Phát **mỗi kết quả tích lũy**, từ phần tử đầu tiên |
| `Gatherers.fold(initial, op)` | `T → R` | Tích lũy rồi phát **một kết quả** (kể cả giá trị ban đầu khi nguồn rỗng) |
| `Gatherers.mapConcurrent(max, fn)` | `T → R` | Thực thi mapper trên **virtual threads**, giới hạn tác vụ đang xử lý, giữ **encounter order** đầu ra |

**Các giới hạn:**

- `windowFixed(0)`, `windowSliding(0)` và `mapConcurrent(0, fn)` không hợp lệ: n/max phải từ **1 trở lên**.
- Danh sách tạo bởi `windowFixed`/`windowSliding` là **unmodifiable** theo Javadoc. Không sửa trực tiếp các cửa sổ này.
- `mapConcurrent` có thể hủy công việc đang chạy trên cơ sở **best effort** khi downstream không nhận thêm dữ liệu; không được coi đây là một cơ chế transactional rollback.

## 4. Đề bài thực tế: xử lý dữ liệu thiết bị theo sequence

Một dịch vụ nhận các bản ghi `Reading(sequence, units)` theo thứ tự:

- `sequence` là mã thứ tự đã được nguồn tạo; đôi khi một bản ghi được **gửi lặp ngay sau bản gốc**.
- `units` là số đơn vị tải không âm.
- Đầu vào được giả định là một **ordered stream**, không phải dữ liệu cần sắp xếp.
- Mục tiêu là **giữ bản ghi đầu tiên khi hai bản ghi liền kề có cùng sequence**, sau đó tạo báo cáo theo nhiều cách.

Nguồn thử nghiệm:

| Vị trí | Sequence | Units | Xử lý |
|---|---:|---:|---|
| 1 | 1 | 12 | Giữ |
| 2 | 1 | 999 | **Bỏ** — trùng sequence liên tiếp với bản trước |
| 3 | 2 | 18 | Giữ |
| 4 | 3 | 5 | Giữ |
| 5 | 4 | 25 | Giữ |
| 6 | 5 | 10 | Giữ |
| 7 | 6 | 15 | Giữ |
| 8 | 7 | 20 | Giữ |

Dữ liệu sau khi chuẩn hóa:

~~~text
[12, 18, 5, 25, 10, 15, 20]
Số phần tử = 7
Tổng units = 105
~~~

**Lưu ý nghiệp vụ:** Đây là **loại trùng liền kề**, không phải deduplication toàn cục. Nếu sequence `1` xuất hiện lại **sau** một bản ghi `2`, gatherer này sẽ coi đó là bản ghi mới. Hệ thống thật cần deduplication theo toàn bộ ID/key/event-time hoặc dữ liệu idempotency riêng nếu phải chống trùng cách xa nhau.

## 5. Thiết kế pipeline tổng hợp

~~~mermaid
flowchart TD
    A["8 Reading, có 1 duplicate liền kề"] --> B["Custom gatherer<br/>dropAdjacentDuplicateSequences"]
    B --> C["7 Reading hợp lệ"]
    C --> D["map(Reading::units)"]
    D --> E["[12,18,5,25,10,15,20]"]
    E --> F["windowFixed(3)"]
    F --> G["[[12,18,5],[25,10,15],[20]]"]
    G --> H["sum từng lô"]
    H --> I["[35,50,20]"]
    I --> J["scan(0, sum)"]
    J --> K["[35,85,105]"]
    E --> L["Custom batchBySumLimit(35)"]
    L --> M["[[12,18,5],[25,10],[15,20]]"]
    E --> N["windowSliding(3)"]
    N --> O["5 cửa sổ trượt"]
    E --> P["fold(0, sum)"]
    P --> Q["105"]
    E --> R["mapConcurrent(3, x → x*2)"]
    R --> S["[24,36,10,50,20,30,40]"]
~~~

Ta sẽ xây **một chương trình Java hoàn chỉnh**, cho tất cả các đường xử lý chạy từ **mỗi stream nguồn mới**. Điều này cần thiết vì một instance `Stream` **không thể tái sử dụng** sau khi đã có terminal operation.

### Các kết quả phải khớp

| Pipeline | Kết quả |
|---|---|
| Lọc bản ghi trùng liền kề | `[12, 18, 5, 25, 10, 15, 20]` |
| `windowFixed(3)` | `[[12,18,5],[25,10,15],[20]]` |
| Tổng mỗi cửa sổ fixed | `[35,50,20]` |
| `scan` trên tổng từng cửa sổ | `[35,85,105]` |
| Custom `batchBySumLimit(35)` | `[[12,18,5],[25,10],[15,20]]` |
| `windowSliding(3)` | `[[12,18,5],[18,5,25],[5,25,10],[25,10,15],[10,15,20]]` |
| `fold` | `105` |
| `mapConcurrent` nhân đôi | `[24,36,10,50,20,30,40]` |

## 6. Chương trình đầy đủ: IntegratedGathererPipeline.java

Tạo tệp **`IntegratedGathererPipeline.java`** và chép **toàn bộ** đoạn sau:

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class IntegratedGathererPipeline {

    record Reading(long sequence, int units) {
        Reading {
            if (sequence <= 0 || units < 0) {
                throw new IllegalArgumentException(
                        "sequence must be positive and units nonnegative");
            }
        }
    }

    // Custom gatherer 1: chỉ bỏ phần tử có sequence trùng
    // với phần tử đứng liền kề trước nó.
    static Gatherer<Reading, ?, Reading>
            dropAdjacentDuplicateSequences() {

        class State {
            long previous;
            boolean seen;
        }

        return Gatherer.<Reading, State, Reading>ofSequential(
                State::new,
                Gatherer.Integrator.ofGreedy(
                        (state, reading, downstream) -> {
                            if (state.seen
                                    && state.previous == reading.sequence()) {
                                return true; // Bỏ duplicate, vẫn nhận input.
                            }
                            state.previous = reading.sequence();
                            state.seen = true;
                            return downstream.push(reading);
                        }
                )
        );
    }

    // Custom gatherer 2: gom lô sao cho tổng units
    // trong từng lô không vượt maxSum; phát lô cuối ở finisher.
    static Gatherer<Integer, ?, List<Integer>>
            batchBySumLimit(int maxSum) {
        if (maxSum <= 0) {
            throw new IllegalArgumentException("maxSum must be positive");
        }

        class State {
            final ArrayList<Integer> items = new ArrayList<>();
            long total;
        }

        return Gatherer.<Integer, State, List<Integer>>ofSequential(
                State::new,
                Gatherer.Integrator.ofGreedy(
                        (state, value, downstream) -> {
                            if (value < 0 || value > maxSum) {
                                throw new IllegalArgumentException(
                                        "Each item must be in [0, maxSum]");
                            }

                            if (!state.items.isEmpty()
                                    && state.total + value > maxSum) {
                                // Snapshot: không phát ArrayList mutable.
                                boolean canContinue =
                                        downstream.push(List.copyOf(state.items));
                                if (!canContinue) {
                                    return false;
                                }
                                state.items.clear();
                                state.total = 0;
                            }

                            state.items.add(value);
                            state.total += value;
                            return true;
                        }
                ),
                (state, downstream) -> {
                    if (!state.items.isEmpty()
                            && !downstream.isRejecting()) {
                        downstream.push(List.copyOf(state.items));
                    }
                }
        );
    }

    // Mỗi lời gọi tạo Stream mới: không tái sử dụng Stream cũ.
    static Stream<Integer> normalizedUnits(List<Reading> source) {
        return source.stream()
                .gather(dropAdjacentDuplicateSequences())
                .map(Reading::units);
    }

    static void expectEquals(String label,
                             Object expected,
                             Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label
                    + ": expected=" + expected + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        List<Reading> readings = List.of(
                new Reading(1, 12),
                new Reading(1, 999),  // duplicate liền kề
                new Reading(2, 18),
                new Reading(3, 5),
                new Reading(4, 25),
                new Reading(5, 10),
                new Reading(6, 15),
                new Reading(7, 20)
        );

        List<Integer> normalized =
                normalizedUnits(readings).toList();

        // Built-in 1: các cửa sổ không chồng lấp.
        List<List<Integer>> fixed =
                normalizedUnits(readings)
                        .gather(Gatherers.windowFixed(3))
                        .toList();

        // Built-in 2: tổng từng lô, rồi tổng tích lũy.
        List<Integer> runningTotals =
                normalizedUnits(readings)
                        .gather(Gatherers.windowFixed(3))
                        .map(batch -> batch.stream()
                                .mapToInt(Integer::intValue).sum())
                        .gather(Gatherers.scan(
                                () -> 0,
                                Integer::sum))
                        .toList();

        // Custom 2: lô có tổng không quá 35 đơn vị.
        List<List<Integer>> variable =
                normalizedUnits(readings)
                        .gather(batchBySumLimit(35))
                        .toList();

        // Built-in 3: cửa sổ trượt độ rộng 3.
        List<List<Integer>> sliding =
                normalizedUnits(readings)
                        .gather(Gatherers.windowSliding(3))
                        .toList();

        // Built-in 4: một kết quả tổng cuối.
        int total = normalizedUnits(readings)
                .gather(Gatherers.fold(
                        () -> 0,
                        Integer::sum))
                .findFirst()
                .orElseThrow();

        // Built-in 5: mapper chạy với concurrency tối đa 3,
        // output vẫn theo encounter order của source.
        List<Integer> doubled =
                normalizedUnits(readings)
                        .gather(Gatherers.mapConcurrent(3, value -> {
                            try {
                                Thread.sleep(Duration.ofMillis(15));
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                throw new IllegalStateException(
                                        "Enrichment was interrupted", ex);
                            }
                            return value * 2;
                        }))
                        .toList();

        expectEquals("normalized",
                List.of(12, 18, 5, 25, 10, 15, 20),
                normalized);

        expectEquals("fixed",
                List.of(
                        List.of(12, 18, 5),
                        List.of(25, 10, 15),
                        List.of(20)),
                fixed);

        expectEquals("runningTotals",
                List.of(35, 85, 105),
                runningTotals);

        expectEquals("variable",
                List.of(
                        List.of(12, 18, 5),
                        List.of(25, 10),
                        List.of(15, 20)),
                variable);

        expectEquals("sliding",
                List.of(
                        List.of(12, 18, 5),
                        List.of(18, 5, 25),
                        List.of(5, 25, 10),
                        List.of(25, 10, 15),
                        List.of(10, 15, 20)),
                sliding);

        expectEquals("fold", 105, total);
        expectEquals("mapConcurrent",
                List.of(24, 36, 10, 50, 20, 30, 40),
                doubled);

        System.out.println("normalized = " + normalized);
        System.out.println("fixed = " + fixed);
        System.out.println("runningTotals = " + runningTotals);
        System.out.println("variable = " + variable);
        System.out.println("sliding = " + sliding);
        System.out.println("fold = " + total);
        System.out.println("mapConcurrent = " + doubled);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

### Biên dịch và chạy

Trên **JDK 24**:

~~~shell
java --version
javac --release 24 IntegratedGathererPipeline.java
java IntegratedGathererPipeline
~~~

Hoặc ngắn hơn:

~~~shell
javac IntegratedGathererPipeline.java
java IntegratedGathererPipeline
~~~

Trên **JDK 25/26/27**, dùng cùng đoạn code và không cần `--enable-preview`. Nếu compiler của bạn đang ở JDK 21 hoặc 23, nó **không thể nhắm `--release 24`**: phải cài/chọn toolchain JDK 24+.

### Kết quả mong đợi

~~~text
normalized = [12, 18, 5, 25, 10, 15, 20]
fixed = [[12, 18, 5], [25, 10, 15], [20]]
runningTotals = [35, 85, 105]
variable = [[12, 18, 5], [25, 10], [15, 20]]
sliding = [[12, 18, 5], [18, 5, 25], [5, 25, 10], [25, 10, 15], [10, 15, 20]]
fold = 105
mapConcurrent = [24, 36, 10, 50, 20, 30, 40]
ALL CHECKS PASSED
~~~

`mapConcurrent` **không bảo đảm thứ tự bắt đầu hoặc kết thúc mapper**, nhưng Javadoc bảo đảm **thứ tự kết quả phù hợp encounter order**. Do đó, danh sách `doubled` vẫn có thứ tự đã nêu; **thời gian chạy không được hard-code** vào assertion.

**Lưu ý về trạng thái kiểm thử:** Đoạn trên có **assertions nội bộ** khi bạn chạy nó. Nội dung bài chưa mặc định khẳng định rằng code đã được thực thi trên mọi vendor/JDK; hãy chạy ở môi trường của chính bạn trước khi sử dụng trong sản phẩm.

## 7. Phân tích custom gatherer thứ nhất: bỏ bản ghi trùng liền kề

Đây là phép biến đổi **nhiều đầu vào → ít hơn hoặc bằng số đầu vào**, nhưng phải giữ **sequence trước đó**.

~~~java
static Gatherer<Reading, ?, Reading>
        dropAdjacentDuplicateSequences() {

    class State {
        long previous;
        boolean seen;
    }

    return Gatherer.<Reading, State, Reading>ofSequential(
            State::new,
            Gatherer.Integrator.ofGreedy((state, reading, downstream) -> {
                if (state.seen
                        && state.previous == reading.sequence()) {
                    return true;
                }
                state.previous = reading.sequence();
                state.seen = true;
                return downstream.push(reading);
            })
    );
}
~~~

### Ý nghĩa ba tham số type

- `T = Reading` — kiểu mỗi phần tử **đầu vào**.
- `A = State` — kiểu **trạng thái nội bộ**, ở đây gồm `previous` và `seen`.
- `R = Reading` — kiểu mỗi phần tử **đầu ra**.

`?` trong kiểu trả về `Gatherer<Reading, ?, Reading>` giúp **ẩn implementation detail** `State` với người sử dụng, không bắt họ biết lớp state nội bộ.

### Vì sao cần boolean seen?

Nếu dùng mỗi `previous = 0` làm sentinel, dữ liệu thực có thể có sequence bằng `0` trong những bài toán khác và khiến kiểm tra sai. Ở ví dụ này `Reading` yêu cầu sequence dương, nhưng `seen` vẫn cho thấy cách phân biệt rõ **chưa có phần tử nào** với **đã ghi nhận một giá trị**.

### Vì sao cập nhật previous chỉ với phần tử được giữ?

Bài toán yêu cầu bỏ bản ghi trùng **liền kề theo sequence**. Khi phần tử thứ hai cùng sequence bị bỏ, state vẫn giữ sequence đó để các bản ghi lặp tiếp tục bị bỏ. Sau khi gặp một sequence mới, state cập nhật.

**Cảnh báo:** Nếu nguồn có `(1,12), (2,18), (1,999)`, phần tử `(1,999)` **không** bị bỏ: nó không trùng với sequence ngay trước nó. Đừng sử dụng gatherer này làm **exactly-once ingestion** hay global idempotency.

### Vì sao dùng ofSequential?

Trạng thái `previous` có ý nghĩa **phụ thuộc vào thứ tự encounter**. Nếu stream bị chia thành nhiều phân đoạn để chạy song song, ta không thể quyết định một phần tử có trùng “liền kề” hay không chỉ bằng state độc lập của từng phân đoạn, trừ khi tự định nghĩa phép combine chính xác cho biên giữa chúng.

`Gatherer.ofSequential(...)` dùng **default combiner** biểu thị gatherer phải được đánh giá tuần tự. Đây là lựa chọn đúng, thay vì viết `(left, right) -> left` rồi làm mất dữ liệu biên.

## 8. Custom gatherer thứ hai: chia lô với giới hạn tổng

Một built-in `windowFixed(3)` chỉ biết **số phần tử**, không biết **tổng units** của từng lô. Bài toán thực có thể cần:

> Trong mỗi lô, tổng units **không vượt 35**, nhưng số phần tử mỗi lô được phép khác nhau.

Dữ liệu:

~~~text
12, 18, 5, 25, 10, 15, 20
~~~

Từng bước:

| Input hiện tại | Lô đang giữ | Tổng | Hành động |
|---|---|---:|---|
| 12 | [12] | 12 | Giữ |
| 18 | [12,18] | 30 | Giữ |
| 5 | [12,18,5] | 35 | Giữ |
| 25 | [25] | 25 | **Phát [12,18,5]** trước khi thêm 25 |
| 10 | [25,10] | 35 | Giữ |
| 15 | [15] | 15 | **Phát [25,10]** trước khi thêm 15 |
| 20 | [15,20] | 35 | Giữ |
| Kết thúc nguồn | [] | — | **Finisher phát [15,20]** |

Kết quả: `[[12,18,5], [25,10], [15,20]]`.

### Ba callback trong ofSequential

~~~java
Gatherer.ofSequential(
        initializer,  // State mới cho mỗi evaluation
        integrator,   // Xử lý từng input
        finisher      // Đẩy nhóm còn dở ở cuối
);
~~~

Đối chiếu ý nghĩa:

| Callback | Chức năng | Trong ví dụ |
|---|---|---|
| `initializer` | Tạo state cho một lần thực thi gatherer | `new State()` chứa `ArrayList<Integer>` và `total` |
| `integrator` | Nhận `value`, kiểm tra điều kiện và tùy lúc phát nhóm | Nếu thêm value làm vượt max, `push(List.copyOf(items))` trước |
| `finisher` | Được gọi khi kết thúc xử lý gatherer, có thể phát kết quả cuối | Phát `items` còn lại nếu downstream không từ chối |
| `combiner` | Cần nếu hỗ trợ kết hợp states khi parallel | **Không cung cấp**; thực thi tuần tự đúng thứ tự |

### Vì sao sử dụng List.copyOf?

Nếu gọi:

~~~java
// KHÔNG làm trong custom gatherer có thể clear buffer:
downstream.push(state.items);
state.items.clear();
~~~

thì downstream có thể giữ tham chiếu tới **chính ArrayList mutable** vừa bị xóa. Sau đó một kết quả tưởng là `[12,18,5]` có thể trở thành `[]` hoặc bị thay đổi bởi các input tiếp theo.

Thay bằng:

~~~java
boolean accepted =
        downstream.push(List.copyOf(state.items));
~~~

`List.copyOf` tạo một **snapshot không thay đổi** của các phần tử hiện tại. Với `Integer` là immutable, điều này phù hợp. Nếu phần tử là một object mutable, `List.copyOf` chỉ **copy các tham chiếu**, không deep-copy toàn bộ object graph.

### Tại sao phải có finisher?

Một gatherer chỉ phát khi lô **sắp vượt max** sẽ không phát **lô cuối** nếu nguồn kết thúc mà không có input tiếp theo.

~~~mermaid
flowchart TD
    A["state.items đang chứa phần tử"] --> B{"input tiếp theo làm vượt max?"}
    B -->|"Có"| C["push(snapshot lô cũ)"]
    C --> D["reset state và thêm input mới"]
    B -->|"Không"| E["thêm input vào state"]
    D --> F["Tiếp tục"]
    E --> F
    F --> G{"Nguồn hết?"}
    G -->|"Có"| H["finisher → push lô cuối nếu còn"]
    G -->|"Không"| B
~~~

Đây là ví dụ điển hình mà `Gatherers.windowFixed` không thay thế nguyên xi vì quy tắc lô dựa trên **tổng**, không phải **số lượng**.

### Điều gì xảy ra với một phần tử vượt max?

`batchBySumLimit(35)` trong ví dụ **từ chối** `value=36` bằng `IllegalArgumentException`. Một thiết kế sản phẩm có thể thay bằng:

- Tách phần tử ra thành nhiều đơn vị nhỏ hơn, **nếu** ngữ nghĩa nghiệp vụ cho phép.
- Đưa phần tử sang **dead-letter queue**.
- Trả lỗi validation rõ ràng cho nguồn.
- Dùng policy lô vượt giới hạn, nhưng phải **thay đổi hợp đồng** và kiểm thử.

Không im lặng bỏ qua một phần tử lớn, vì điều đó có thể làm sai số liệu và gây mất dữ liệu.

## 9. Downstream, return boolean và short-circuit

`Gatherer.Integrator.integrate(state, element, downstream)` trả `boolean`:

- `true`: có thể tiếp tục nhận **input tiếp theo**.
- `false`: báo không nhận thêm input từ upstream.
- `downstream.push(value)` cũng trả `boolean`: `true` nếu downstream vẫn sẵn sàng nhận thêm; `false` nếu không.

### Đường đi trong custom gatherer

~~~java
boolean canContinue =
        downstream.push(List.copyOf(state.items));

if (!canContinue) {
    return false;
}
~~~

Khi terminal operation như `findFirst` hoặc `limit` không cần thêm phần tử, downstream có thể trả `false`. Custom gatherer phải **tôn trọng** điều đó, tránh lặp vô hạn hoặc phát kết quả vô ích.

**Không nhầm hai boolean:** return của `integrator` quyết định có tiếp tục **tiêu thụ input** hay không; return của `push` báo phía **downstream còn nhận output** hay không.

### Vì sao dùng Integrator.ofGreedy?

`Gatherer.Integrator.ofGreedy(...)` mô tả integrator **tiêu thụ input tới khi downstream không muốn nhận thêm**. Hai custom gatherers trong bài **không tự chọn một điều kiện cắt upstream**; chúng chỉ trả `false` khi `downstream.push` từ chối.

Nếu bạn cần kết thúc đọc nguồn theo **quy tắc nghiệp vụ riêng** (ví dụ “dừng tại marker”), hãy dùng một `Integrator` thông thường, và trả `false` cho trường hợp đó — không ép nó vào `ofGreedy` rồi phá hợp đồng.

### isRejecting là best effort

`downstream.isRejecting()` giúp biết downstream **đã được biết là không nhận thêm**. Javadoc xác nhận đây là phép kiểm tra **best effort**: `false` **không bảo đảm** push tiếp sẽ được chấp nhận.

Trong `finisher` của bài:

~~~java
if (!state.items.isEmpty() && !downstream.isRejecting()) {
    downstream.push(List.copyOf(state.items));
}
~~~

Ta không dựa vào `isRejecting()` để khẳng định toàn hệ thống không thể short-circuit; kiểm tra chỉ tránh một số phát sinh kết quả không cần thiết.

### Một finisher có phải luôn “commit” không?

**Không.** `finisher` hỗ trợ đẩy trạng thái còn lại khi gatherer hoàn thành quá trình đánh giá, nhưng **không phải transaction commit hook**, không bảo đảm được gọi trong tất cả tình huống JVM bị kill, process crash, cancellation hoặc exception. Không dùng nó để quyết định **lưu dữ liệu quan trọng duy nhất** mà không có cơ chế transaction/ack/recovery của hệ thống.

## 10. windowFixed: lô theo số lượng cố định

Ví dụ đơn giản:

~~~java
List<List<Integer>> result = Stream.of(12, 18, 5, 25, 10, 15, 20)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[12,18,5],[25,10,15],[20]]
~~~

**Bốn đặc điểm cần nhớ:**

1. Các nhóm **không chồng lấp**.
2. Phần tử **giữ encounter order**.
3. Nhóm cuối có thể có **ít hơn 3 phần tử**.
4. Stream rỗng **không tạo nhóm**, khác với `fold`.

### Cases biên

| Input | `windowFixed(3)` |
|---|---|
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1,2]` | `[[1,2]]` |
| `[1,2,3]` | `[[1,2,3]]` |
| `[1,2,3,4,5]` | `[[1,2,3],[4,5]]` |

Window được trả về là **unmodifiable List**. `windowFixed(0)` hoặc kích thước âm ném `IllegalArgumentException`.

**Rủi ro bộ nhớ:** Javadoc cảnh báo implementation có thể cấp phát bộ nhớ theo window size sớm và liên tục; dùng `windowFixed(1_000_000)` cho stream có vài phần tử có thể rất tốn bộ nhớ trong thời gian đánh giá. Kiểm tra kích thước từ cấu hình trước khi tạo gatherer.

## 11. windowSliding: cửa sổ trượt và thống kê rolling

~~~java
List<List<Integer>> rolling = Stream.of(12, 18, 5, 25, 10)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[12,18,5], [18,5,25], [5,25,10]]
~~~

Khác `windowFixed`, cửa sổ sau **chia sẻ n − 1 phần tử** với cửa sổ trước. Vì vậy, số lượng cửa sổ không đồng nghĩa số bản ghi được nhóm.

### Cases biên thường sai

| Input | `windowSliding(3)` |
|---|---|
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1,2]` | `[[1,2]]` |
| `[1,2,3]` | `[[1,2,3]]` |
| `[1,2,3,4]` | `[[1,2,3],[2,3,4]]` |

**Đặc biệt:** Nếu toàn bộ stream **ngắn hơn kích thước window**, Javadoc `windowSliding` quy định phát **đúng một cửa sổ** chứa tất cả input (nếu không rỗng). **Không** phát mọi prefix ngắn `[1]`, `[1,2]` theo cách của một số thư viện streaming khác.

### Ví dụ rolling average

~~~java
List<Double> averages = Stream.of(12, 18, 5, 25, 10)
        .gather(Gatherers.windowSliding(3))
        .map(window -> window.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();
~~~

Với input đủ dài, ở đây ta có **3 trung bình của 3 cửa sổ trượt**. Nhưng nếu input chỉ có một phần tử, sẽ có một trung bình từ **cửa sổ 1 phần tử**; phải quyết định nghiệp vụ có chấp nhận “warm-up window” đó không.

Nếu cần **chỉ cửa sổ đầy đủ**, có thể thêm:

~~~java
.filter(window -> window.size() == 3)
~~~

trước `map`. Đó là quyết định của ứng dụng, **không phải thay đổi hành vi `windowSliding`**.

## 12. scan và fold: cùng tích lũy nhưng khác số phần tử phát ra

Giả sử các tổng mỗi lô cố định là `[35,50,20]`.

### scan: mỗi bước một kết quả

~~~java
List<Integer> running = Stream.of(35, 50, 20)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

// [35,85,105]
~~~

`scan` áp dụng `sum` sau **mỗi phần tử input** rồi phát kết quả mới. Nó **không phát giá trị seed `0` trước phần tử đầu tiên**.

### fold: một kết quả cuối

~~~java
List<Integer> totals = Stream.of(35, 50, 20)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

// [105]
~~~

`fold` phát **một giá trị** khi hoàn tất xử lý, phù hợp với tính toán reduction không có combiner phù hợp hoặc phụ thuộc thứ tự. Khi stream **rỗng**, `fold` vẫn phát giá trị được cung cấp bởi `initial`:

~~~java
List<Integer> empty = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

// [0]
~~~

### Bảng đối chiếu

| Tiêu chí | `scan` | `fold` |
|---|---|---|
| Input ba phần tử | 3 output | 1 output |
| Output ứng với input `[35,50,20]` | `[35,85,105]` | `[105]` |
| Input rỗng | `[]` | `[0]` khi initial = 0 |
| Thời điểm phát | Sau từng lần tích lũy | Khi hoàn tất |
| Use case | Running balance, cumulative metrics | Kết quả cuối theo thứ tự |

**Không dùng `fold` như mặc định cho mọi phép cộng**: một `IntStream.sum()` hay `reduce` đơn giản thường rõ hơn khi chỉ cần tổng cuối. `fold` đáng giá khi bạn muốn **ghép thành gatherer**, hoặc khi phép tích lũy có ngữ nghĩa đặc biệt cần giữ dưới dạng intermediate operation.

## 13. mapConcurrent: xử lý mapper đồng thời có giới hạn

`Gatherers.mapConcurrent(maxConcurrency, mapper)` là built-in cho mapper chạy trên **virtual threads** và giữ encounter order của output.

~~~java
List<String> enriched = Stream.of("a", "b", "c", "d")
        .gather(Gatherers.mapConcurrent(3, value -> {
            try {
                Thread.sleep(Duration.ofMillis(30));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Mapper cancelled", ex);
            }
            return value.toUpperCase();
        }))
        .toList();

// [A, B, C, D]
~~~

Đoạn này dùng `Duration` nên cần `import java.time.Duration;`. Nếu bạn chỉ viết `String::toUpperCase` mà không có I/O/đợi, dùng `map(String::toUpperCase)` thường đơn giản và tiết kiệm hơn.

### Nó bảo đảm gì?

| Thuộc tính | Bảo đảm / giới hạn |
|---|---|
| **Concurrency** | Số mapper đang hoạt động bị giới hạn bởi `maxConcurrency` |
| **Threads** | Sử dụng **virtual threads** |
| **Output order** | Giữ **encounter order** của ordered stream |
| **Thời điểm mapper bắt đầu/kết thúc** | Không bảo đảm giống encounter order |
| **Exceptions** | Lỗi mapper được đưa ra trong quá trình gather, thường dạng `RuntimeException`; các task còn lại được yêu cầu hủy |
| **Cancellation** | **Best effort**, không rollback giao dịch bên ngoài |
| **CPU speed-up** | **Không tự bảo đảm**; phụ thuộc CPU quota, loại công việc, downstream |

### Vì sao mapper phải an toàn khi chạy đồng thời?

Không nên dùng một `ArrayList` shared mutable không đồng bộ bên trong mapper:

~~~java
// Ví dụ SAI: shared mutable list không thread-safe.
List<Integer> sideEffects = new ArrayList<>();

var result = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.mapConcurrent(4, x -> {
            sideEffects.add(x); // Có thể data race / mất phần tử.
            return x * 2;
        }))
        .toList();
~~~

Đoạn sai không phải code khuyến nghị. Thay bằng mapper **thuần**, trả kết quả; để downstream/gatherer/collector thu thập theo ngữ nghĩa của stream. Nếu phải gọi service ngoài, cần thread-safe client, rate limit, timeout, retry/idempotency policy.

**Không dùng `mapConcurrent` như một distributed exactly-once processor.** Nếu mapper ghi database hoặc gửi request bên ngoài, side effect có thể đã xảy ra ngay cả khi pipeline thất bại/canceled; cần key idempotency, transaction boundary và recovery riêng.

## 14. Ghép gatherers bằng andThen

Có hai cách biểu diễn cùng ý định:

~~~java
// Có List<Reading> source và custom gatherer trong lớp ví dụ chính.
List<List<Reading>> a = source.stream()
        .gather(dropAdjacentDuplicateSequences())
        .gather(Gatherers.windowFixed(3))
        .toList();
~~~

Hoặc:

~~~java
Gatherer<Reading, ?, List<Reading>> composed =
        dropAdjacentDuplicateSequences()
                .andThen(Gatherers.windowFixed(3));

List<List<Reading>> b = source.stream()
        .gather(composed)
        .toList();
~~~

**`a` và `b` có cùng logic đầu ra**. `andThen` hữu ích khi muốn đóng gói một thao tác phức tạp thành một gatherer có tên riêng, tái sử dụng trong nhiều pipeline.

### Thứ tự composition quan trọng

~~~text
drop duplicates → windowFixed(3)
  = loại trùng trước; gom 3 phần tử đã chuẩn hóa

windowFixed(3) → drop duplicates
  = KHÔNG đúng kiểu: output là List<Reading>,
    không còn là Reading để kiểm tra sequence
~~~

Khi các kiểu vẫn phù hợp nhưng thứ tự đổi, logic vẫn có thể đổi kết quả:

- `mapConcurrent` trước bước dedup có thể tạo side effects không cần thiết trên bản ghi trùng.
- `windowFixed` trước `filter` có thể tạo các nhóm rỗng hoặc nhỏ không như kỳ vọng.
- `scan` trước `filter` tính tổng trên cả dữ liệu mà sau này bị loại.

**Quy tắc:** Viết các điều kiện business invariant trước (`validation → deduplication → enrichment → grouping/aggregation`), sau đó kiểm tra lại những trường hợp ngoại lệ.

## 15. Kiểm thử các trường hợp biên trong thực hành

Chương trình chính kiểm tra 8 assertions về output. Để nâng lên bộ test nghiêm túc, thêm các ca độc lập sau.

### 15.1. Stream rỗng và stream ngắn

~~~java
// Các đoạn có thể đặt vào main/test method dùng java.util.stream.Stream.

List<List<Integer>> a = Stream.<Integer>empty()
        .gather(Gatherers.windowFixed(3))
        .toList(); // []

List<List<Integer>> b = Stream.of(8, 9)
        .gather(Gatherers.windowSliding(3))
        .toList(); // [[8,9]]

List<Integer> c = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList(); // []

List<Integer> d = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList(); // [0]
~~~

### 15.2. Lô chưa đầy ở cuối nguồn

~~~java
List<List<Integer>> variable = Stream.of(10, 11)
        .gather(batchBySumLimit(35))
        .toList();

// [[10,11]], được phát bởi finisher.
~~~

Nếu bỏ `finisher`, kết quả ở đây sẽ thành `[]`. Đây là một test đặc biệt hữu ích vì lỗi mất lô cuối dễ bị che giấu khi bộ dữ liệu luôn đủ lớn để trigger một lần `push` trong integrator.

### 15.3. Chặn input sai

~~~java
// Dành cho test method trong lớp đã có batchBySumLimit.
try {
    Stream.of(10, 36)
            .gather(batchBySumLimit(35))
            .toList();
    throw new AssertionError("Expected invalid value rejection");
} catch (IllegalArgumentException expected) {
    System.out.println("Rejected oversized item");
}
~~~

Test này xác minh **không im lặng bỏ phần tử vượt max**. Nếu yêu cầu business khác, đổi test contract cùng implementation.

### 15.4. Trùng không liền kề

~~~text
Input:
Reading(1, 12), Reading(2, 18), Reading(1, 999)

Custom dropAdjacentDuplicateSequences:
giữ cả ba vì sequence liền kề lần lượt 1, 2, 1.
~~~

Nếu yêu cầu là **dedup toàn cục**, dùng keyed state có chính sách bộ nhớ và hạn tồn tại rõ ràng, hoặc database/stream processing system có state store. `HashSet` không giới hạn cho luồng vô tận có thể gây **memory leak logic**.

### 15.5. Thử short-circuit

~~~java
List<List<Integer>> firstBatch = Stream.of(
        12, 18, 5, 25, 10, 15, 20)
        .gather(batchBySumLimit(35))
        .limit(1)
        .toList();

// [[12,18,5]]
~~~

Khi downstream không nhận thêm phần tử, integrator nên truyền tín hiệu stop tương ứng. Không dựa vào việc finisher thực hiện side effects quan trọng sau khi `limit(1)` đã dừng pipeline.

### 15.6. Assertions cần chú ý

| Ca | Kết quả kỳ vọng |
|---|---|
| `windowFixed(0)` | `IllegalArgumentException` |
| `windowSliding(0)` | `IllegalArgumentException` |
| `mapConcurrent(0, mapper)` | `IllegalArgumentException` |
| `batchBySumLimit(0)` | `IllegalArgumentException` từ custom factory |
| Value âm trong custom batch | `IllegalArgumentException` |
| Value lớn hơn giới hạn | `IllegalArgumentException` |
| Empty custom batch | Không phát lô rỗng |
| Nguồn có duplicate liền kề | Chỉ giữ bản ghi đầu tiên của chuỗi trùng |
| Nguồn không có encounter order | Không có ý nghĩa “liền kề” theo thứ tự nghiệp vụ nếu chưa thiết lập order |
| Mapper bị interrupt | Propagate/cancel theo contract, không swallow im lặng |

**Không kiểm tra thứ tự task completion** của `mapConcurrent`; chỉ kiểm tra **đầu ra được đảm bảo**. Test thời gian quá sát scheduler có thể flake trên CI chạy chung tài nguyên.

## 16. State, parallel stream và hiệu năng

### 16.1. Vì sao không dùng biến static để nhớ phần tử trước?

~~~java
// Sai khi cùng gatherer được dùng bởi nhiều request/threads.
static long previousSequence;
~~~

Biến global có thể trộn dữ liệu giữa nhiều evaluation và vi phạm nguyên tắc cô lập state của Gatherer. Thay bằng `initializer` tạo `new State()` mỗi lần gatherer đánh giá.

Javadoc yêu cầu state và `Downstream` **không bị giữ lại/đưa cho thread khác** sau phạm vi invocation, vì chúng thuộc **vòng đời của pipeline**. Không cất `downstream` vào một field static hoặc gửi nó sang async callback để push sau.

### 16.2. Vấn đề parallelism

| Thiết kế | Dùng parallel stream? | Tại sao |
|---|---|---|
| `dropAdjacentDuplicateSequences` | **Cần ngữ nghĩa tuần tự** | Quyết định phụ thuộc biên giữa các phần tử |
| `batchBySumLimit` | **Cần ngữ nghĩa tuần tự** | Biên lô phụ thuộc tổng từ đầu và thứ tự encounter |
| `Gatherers.windowFixed/Sliding` | Có thể dùng theo contract, nhưng đo thực tế | Trạng thái/đặt cửa sổ có chi phí |
| `mapConcurrent` | **Đã có concurrency nội bộ** | Không cần thêm `parallel()` chỉ để chạy mapper đồng thời |
| `map`/`filter` thuần, stateless | Có thể cân nhắc parallel khi workloads lớn | Chi phí fork/join phải được bù bởi công việc hữu ích |

**Không cung cấp combiner giả** kiểu `(left, right) -> left` cho stateful gatherer: kết quả sẽ mất trạng thái/đầu ra của phân đoạn bên phải. Muốn hỗ trợ song song đúng, phải xác định **phép kết hợp state có ý nghĩa, tính kết hợp, encounter order và việc phát downstream**. Đối với bài batching phụ thuộc thứ tự, `ofSequential` là lựa chọn minh bạch.

### 16.3. Bộ nhớ và backpressure

Một pipeline có `toList()` **materialize toàn bộ output**; nó không phù hợp với nguồn dữ liệu rất lớn hoặc vô tận nếu bạn cần dùng bộ nhớ hằng số.

- `windowFixed(n)`/`windowSliding(n)` có thể dùng bộ nhớ theo `n` và tạo nhiều List.
- Custom `batchBySumLimit` giới hạn **tổng units**, nhưng không giới hạn **số phần tử** nếu có nhiều item `value=0`. Muốn giới hạn cả memory, thêm điều kiện `maxElements`.
- `mapConcurrent(n)` giới hạn tasks đồng thời nhưng không phải throttle tự động cho mọi downstream hoặc database.
- `fold` có thể chỉ giữ state nhỏ, nhưng tùy kiểu `R`; nếu `R` là String dài cộng liên tục, chi phí copy có thể lớn.
- `toList()`, `sorted()` hoặc collecting operations sau gatherer có thể cần bộ nhớ tỉ lệ với output.

**Điểm thiết kế:** Với stream từ file, DB hoặc socket, hãy xác định **backpressure, pagination, bounded buffer, cancellation và nguồn đóng tài nguyên**. `Stream.gather` không thay thế một message broker hoặc distributed stream processor có state persistence.

### 16.4. Benchmark đúng

Không kết luận `gather` luôn nhanh hơn vòng `for`:

1. Benchmark trên **cùng JDK build/vendor**, cùng input và JVM flags.
2. Có warm-up, chạy nhiều lượt, tránh kết luận từ `System.nanoTime` một lần.
3. Đo throughput, allocation rate, GC, p95/p99 latency và CPU.
4. Kiểm tra `mapConcurrent` chủ yếu trên workload **blocking/I/O-bound**, không chỉ các phép nhân `x*2`.
5. So kết quả **đúng như nhau** trước khi so tốc độ.
6. Khi cần kết luận hiệu năng chặt chẽ, dùng **JMH** hoặc harness tương đương được kiểm soát — không tự khẳng định bằng output demo.

## 17. Kết nối với các khả năng Java 24 khác

Bài học nằm trong module **JAVA_VERSION_JAVA24** — khảo sát những API có giá trị khi phát triển trên JDK mới và phân biệt tính năng chuẩn với cơ chế còn phụ thuộc phiên bản.

| Chủ đề liên quan | Vai trò trong hệ thống | Quan hệ với pipeline gatherer |
|---|---|---|
| **Virtual threads** | Chạy đồng thời các tác vụ I/O hiệu quả | `mapConcurrent` dựa trên virtual threads; nên hiểu blocking, cancellation và giới hạn concurrent calls |
| **JEP 491 — virtual threads + synchronization** | Java 24 giảm pinning do Java monitor | Có thể ảnh hưởng hiệu năng mapper dùng synchronized, nhưng không đổi ngữ nghĩa gatherer |
| **JFR/JMX observability** | Theo dõi CPU, threads, allocation và latency | Dùng để giải thích vì sao pipeline chậm, nhất là khi `mapConcurrent` |
| **Class-File API — JEP 484** | Đọc/viết/biến đổi class files, final từ JDK 24 | Một nguồn dữ liệu khác có thể được phân tích bằng Stream, nhưng không phải dependency của bài |
| **AOT class loading/linking — JEP 483** | Tối ưu startup trên runtime phù hợp | Không đổi kết quả gatherers; cần benchmark riêng |
| **HKDF / ML-KEM / ML-DSA** | API mật mã theo các trạng thái JDK tương ứng | Không dùng gatherers để thay primitives mật mã hoặc làm mất thứ tự bản ghi có chữ ký |
| **API preview khác** | Có thể yêu cầu `--enable-preview` | Không tự bật cờ preview vì `Stream.gather`: từ JDK 24 gatherers đã final |

Một pipeline có thể dùng các API khác trong ứng dụng thật, nhưng việc tích hợp phải tôn trọng **version floor**. Ví dụ, `Gatherers.mapConcurrent` sử dụng virtual threads ở JDK 24+, còn mô hình concurrency và provider-specific runtime behavior phải được thử ở bản JDK đích.

## 18. Vận hành sản phẩm: thiết kế một pipeline dữ liệu an toàn

### 18.1. Hợp đồng dữ liệu

Mô tả rõ:

- **Encounter order** đến từ đâu (partition/order key, timestamp, sequence được xác thực).
- Định nghĩa **duplicate**: liền kề hay toàn cục, phải xử lý late/out-of-order events hay không.
- Value hợp lệ: âm, null, tràn số, đơn vị khác nhau và tối đa mỗi record.
- **Window semantics**: cuối nguồn thiếu phần tử có được phát không? Sliding window ngắn hơn n có được tính không?
- **Batch limit**: giới hạn theo tổng value, số record, bytes, thời gian hay kết hợp?
- **Error policy**: fail-fast, quarantine, dead-letter queue, retry, idempotency.

### 18.2. Bảo vệ tài nguyên

Đối với data pipelines thực tế:

1. Không để `maxSum` hoặc window size đến trực tiếp từ untrusted input mà thiếu validation.
2. Giới hạn **số bản ghi trong batch** và tổng bytes, không chỉ số units.
3. Nếu mapper gọi HTTP/DB, có timeout, bounded connections, rate limiter và retry budget.
4. Không tạo side effects trước dedup nếu có thể gây ghi trùng hoặc tính phí lại.
5. Không log dữ liệu cá nhân/secrets trong exceptions hoặc complete output dumps.
6. Theo dõi memory allocation và GC vì các window lists/snapshots có chi phí.
7. Hỗ trợ cancellation; không giữ `Downstream` ngoài vòng đời integrator/finisher.
8. Khi cần exactly-once processing, sử dụng transaction/idempotency checkpoint bên ngoài gatherer.

### 18.3. Metrics và logs

| Metric | Tác dụng |
|---|---|
| `input_records_total` | Số phần tử nguồn đã nhận |
| `duplicates_dropped_total` | Quan sát số bản ghi trùng đã loại theo hợp đồng |
| `batches_emitted_total` | Số lô thành công được gửi downstream |
| `batch_size_records` / `batch_sum_units` | Phân bố kích thước lô, tìm rủi ro bộ nhớ |
| `mapper_in_flight` | Số enrichment calls đồng thời, cần instrumentation ở application layer |
| `mapper_latency_seconds` | Thời gian external enrichment |
| `pipeline_errors_total` | Số lỗi validation/mapper/terminal |
| `pipeline_end_to_end_latency` | Độ trễ đến khi tạo kết quả, cần phân biệt streaming và materialization |

**Không thêm side effect không thread-safe vào integrator chỉ để đếm metrics.** Dùng counter/timer thread-safe và nhận biết rằng pipeline có thể short-circuit: không phải mọi input dự kiến đều được đọc trong một lần evaluation.

## 19. Troubleshooting thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| `cannot find symbol: Gatherer/Gatherers` | Toolchain trước Java 24 hoặc chưa bật preview trong JDK 22/23 | Dùng JDK 24+ chuẩn; không backport cú pháp vào JDK 21 |
| `NoSuchMethodError: Stream.gather` | Biên dịch bằng JDK 24 nhưng chạy runtime cũ | Đồng bộ build và runtime JDK 24+ |
| `IllegalStateException: stream has already been operated upon or closed` | Tái dùng cùng một `Stream` sau terminal operation | Tạo stream mới từ `List`/nguồn mới |
| Kết quả sai vì item `999` vẫn còn | Custom dedup không được đặt trước aggregate hoặc key sai | Kiểm tra thứ tự pipeline và state |
| Bỏ sót batch cuối | Custom gatherer thiếu `finisher` | Phát buffer còn dở cuối nguồn |
| Batch output bị thành `[]` | Đẩy `ArrayList` mutable rồi clear/reuse | `List.copyOf` trước `push` |
| Batches vượt giới hạn số record | Chỉ giới hạn tổng units; nhiều values bằng 0 | Thêm `maxElements` và `maxBytes` |
| `windowFixed(3)` phát batch cuối một phần tử | Đúng contract built-in | Lọc batch thiếu nếu nghiệp vụ yêu cầu |
| `windowSliding(3)` với hai phần tử lại phát một nhóm hai phần tử | Đúng contract JDK | Lọc `size==3` nếu cần full windows |
| `fold` cho một kết quả, `scan` cho nhiều | Đúng khác biệt output cardinality | Chọn đúng operation |
| `mapConcurrent` trả output theo thứ tự khác mapper completion | Javadoc bảo đảm encounter order, không bảo đảm completion order | Tránh đoán thứ tự hiệu ứng phụ |
| Dữ liệu bị race ở `mapConcurrent` | Mapper ghi vào cấu trúc mutable chia sẻ | Dùng mapper thuần, thread-safe client, đồng bộ nếu cần |
| `mapConcurrent` làm CPU-bound pipeline chậm hơn | Overhead của task scheduling/virtual threads | Dùng `map` hoặc benchmark workload thật |
| `parallel()` tạo kết quả không như mong muốn | Có state phụ thuộc thứ tự nhưng combiner tự viết sai | Dùng `ofSequential`, không trộn shared mutable state |
| Pipeline treo/đầy bộ nhớ | `toList` trên nguồn lớn/vô tận; window quá lớn | Bounded streams, pagination, giảm window, dùng terminal streaming |
| `NoSuchElementException` khi `findFirst` | Pipeline trước đó có thể không phát gì | Xử lý `Optional` hoặc chọn `fold` có seed đúng |
| Lỗi do validation `value > maxSum` | Contract batch giới hạn mỗi phần tử | Chuyển sang dead-letter policy hoặc thay business rule |
| Short-circuit nhưng integrator còn push | Không xử lý return từ `downstream.push` | Propagate `false`; không giữ downstream lâu dài |

## 20. Bộ bài tập mở rộng theo cấp độ

### Cấp độ A — đúng kết quả

1. Chạy `IntegratedGathererPipeline.java` và đối chiếu **tất cả output** với bảng kỳ vọng.
2. Đổi `windowFixed(3)` thành `windowFixed(2)`. Dự đoán các lô mới trước khi chạy.
3. Đổi `windowSliding(3)` thành `windowSliding(4)`. Dự đoán số cửa sổ và giá trị từng cửa sổ.
4. Dùng `scan` trực tiếp trên `normalizedUnits` thay vì trên tổng từng lô; so hai dãy tích lũy.
5. Thay `fold` bằng `mapToInt(...).sum()` cho tổng cuối và xác minh bằng nhau.
6. Xử lý nguồn rỗng và input có một bản ghi.
7. Thêm ba bản ghi sequence liên tiếp giống nhau; chỉ bản đầu nên được giữ.

### Cấp độ B — custom gatherer nâng cao

8. Sửa `batchBySumLimit` để giới hạn **cả `maxSum` và `maxElements`**. Không phát lô rỗng.
9. Thêm một trạng thái `batchCount` và giữ mọi kết quả dưới dạng **record `Batch`** gồm `count`, `sum`, `items`. Trả snapshots bất biến.
10. Viết ca test khi phần tử lớn hơn max gây `IllegalArgumentException`; mô tả cách đưa vào dead-letter queue.
11. Thử `.limit(1)` sau custom batch và giải thích downstream rejection.
12. Viết custom gatherer tách chuỗi liên tiếp theo **deviceId**, bảo đảm không gom cùng một deviceId ở hai vị trí không liền nhau nếu chúng bị ngăn bởi device khác.
13. Thử nguồn `[0,0,0,...]` rất dài và giải thích tại sao chỉ giới hạn tổng units là chưa đủ để khống chế bộ nhớ.
14. Nêu điều kiện để một `combiner` parallel hợp lệ và vì sao batch theo thứ tự trong ví dụ này không nên dùng combiner giả.

### Cấp độ C — concurrency và thiết kế hệ thống

15. Thay mapper nhân đôi bằng lời gọi HTTP giả lập có bounded timeout; dùng `mapConcurrent(4, ...)` và kiểm tra output order.
16. Tạo một mapper cố ý ném exception. Quan sát kết quả terminal, cancellation best effort và xử lý side effects của những mapper đã chạy.
17. So `mapConcurrent` và `parallelStream().map(...)` bằng workload **I/O-bound có cấu hình giống nhau**, ghi rõ metric/số liệu thay vì kết luận cảm tính.
18. Tạo endpoint/CLI nhận `windowSize`, `maxSum` và `maxConcurrency`, validate các tham số trước khi tạo pipeline.
19. Đưa metrics số input, duplicate drops, batch size và mapper latency vào báo cáo, nhưng không dùng shared mutable counter không an toàn.
20. Thử pipeline trên **JDK 24 và JDK 27** cùng dữ liệu, so correctness; nếu benchmark hiệu năng, cần giữ cố định CPU/heap/GC/config trước khi phân tích.

**Tiêu chí hoàn thành:** Bạn tạo được **pipeline có custom gatherer + built-in gatherers**, giải thích đúng **state, integrator, downstream, finisher**, có assertions cho kết quả, phát hiện dữ liệu biên, biết vì sao `mapConcurrent` giữ output order dù mapper chạy đồng thời, và không dựa vào API preview/legacy khi chạy **Java 24–27**.

## 21. Tài liệu tham khảo chính thức và còn áp dụng

1. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — Final từ JDK 24.
2. OpenJDK, [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — bối cảnh lịch sử của bản preview JDK 22, **không phải hướng dẫn để chạy trên JDK 24+**.
3. OpenJDK, [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — bối cảnh preview JDK 23.
4. Oracle, [Stream Gatherers — Core Libraries Developer Guide, JDK 24](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) — ví dụ `fold`, `scan`, `windowFixed`, `windowSliding`, custom gatherer và `andThen`.
5. Oracle, [`Gatherers` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — năm built-in gatherers và các hợp đồng biên.
6. Oracle, [`Gatherer` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher, `ofSequential`, `of` và `andThen`.
7. Oracle, [`Gatherer.Integrator` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — return boolean, `ofGreedy` và short-circuit.
8. Oracle, [`Gatherer.Downstream` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` và `isRejecting`.
9. Oracle, [`Stream` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) — `gather`, lazy evaluation, single-use streams và terminal operations.
10. Oracle, [`Gatherers` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — xác nhận API chuẩn vẫn tiếp tục được hỗ trợ và các giới hạn hiện hành.
11. Oracle, [`Gatherer` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — xác nhận contract custom gatherers còn áp dụng.
12. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — virtual threads và `sleep(Duration)` cho minh họa mapper.
13. Oracle, [`List` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/List.html) — `List.copyOf` và immutable collection snapshots.

> **Ghi nhớ:** `Gatherers.windowFixed` và `windowSliding` tạo cửa sổ, `scan` phát kết quả tích lũy từng bước, `fold` phát kết quả cuối, còn `mapConcurrent` chạy mapper đồng thời bằng **virtual threads** nhưng giữ output theo encounter order. Khi built-in chưa biểu diễn được quy tắc (ví dụ batch dựa vào tổng units), dùng `Gatherer.ofSequential(initializer, integrator, finisher)` để quản lý state riêng và phát buffer cuối. **JDK 24 đã chuẩn hóa Stream Gatherers**: không dùng cờ preview chỉ cho tính năng này.
