# Mô hình `Gatherer<T, A, R>` cùng `initializer`, `integrator`, `combiner` và `finisher`

> **Chương: Stream Gatherers — Java 24.** `java.util.stream.Gatherer` và `Stream.gather(...)` được **chuẩn hóa trong Java 24 theo JEP 485**. Chúng tiếp tục có mặt trong API Java 25 và các JDK mới hơn: **không cần `--enable-preview`** để sử dụng Stream Gatherers trên JDK 24+. Bài tập trung vào hợp đồng của bốn thành phần cấu thành một gatherer, cách xử lý trạng thái, dừng sớm, kết hợp kết quả song song và kiểm thử. Tại thời điểm 29/11/2026, JDK 24 non-LTS đã qua giai đoạn cập nhật phổ biến; khi xây dựng dịch vụ mới, nên chọn một bản JDK còn được hỗ trợ (ví dụ JDK 25 LTS) và kiểm thử trên đúng bản phân phối triển khai.

## 1. Gatherer là gì và giải quyết vấn đề nào?

Các thao tác `map`, `filter` và `flatMap` thường đáp ứng tốt việc biến đổi từng phần tử. Nhưng một số phép biến đổi phải **nhớ phần tử đã đọc**, **tạo nhiều hoặc ít đầu ra hơn đầu vào**, **đệm dữ liệu** hoặc **phát kết quả khi nguồn kết thúc**. Stream Gatherers mở rộng chuỗi xử lý bằng một **intermediate operation** có thể tùy biến:

```java
Stream<R> result = source.gather(gatherer);
```

`gather(...)` trả về một `Stream<R>` mới; nó **không phải terminal operation**. Như các intermediate operation khác, công việc thường được trì hoãn cho tới khi có terminal operation như `toList()`, `count()` hoặc `forEach(...)`.

Ví dụ tính năng đã chuẩn hóa:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
// [[1, 2, 3], [4, 5, 6], [7]]
```

`windowFixed(3)` phải gom và giữ tối đa ba phần tử trước khi phát một danh sách. Đây là ví dụ rõ ràng về phép biến đổi có **trạng thái và tỉ lệ đầu vào/đầu ra không cố định**.

### So với các thao tác Stream quen thuộc

| Công cụ | Bản chất | Khi phù hợp |
| --- | --- | --- |
| `map` | Thường một đầu vào → một đầu ra | Đổi kiểu, ánh xạ từng giá trị độc lập |
| `filter` | Giữ hoặc bỏ phần tử | Điều kiện không cần trạng thái giữa các phần tử |
| `mapMulti` / `flatMap` | Một đầu vào → không/nhiều đầu ra | Mở rộng từng phần tử; không cần trạng thái tích lũy giữa các phần tử |
| `gather` | Intermediate operation tùy biến; có thể có trạng thái, đệm, dừng sớm, tạo đầu ra cuối | Cửa sổ, prefix scan, batch, xử lý theo chuỗi sự kiện |
| `collect` / `reduce` | **Terminal operation** | Thu kết quả sau khi kết thúc một stream |

**Nguyên tắc chọn:** nếu `map`/`filter` hoặc một `Gatherers.*` có sẵn đã diễn tả đúng phép biến đổi, ưu tiên chúng. Tự xây dựng `Gatherer` khi cần một quy tắc trung gian đặc thù.

## 2. Đọc kiểu generic `Gatherer<T, A, R>`

Khai báo API:

```java
public interface Gatherer<T, A, R>
```

| Tham số | Nghĩa | Ví dụ khi gom ba số thành một danh sách |
| --- | --- | --- |
| `T` | Kiểu **phần tử đầu vào** nhận từ upstream | `Integer` |
| `A` | Kiểu **trạng thái trung gian** của gatherer, có thể mutable | `ArrayList<Integer>` |
| `R` | Kiểu **phần tử đầu ra** đẩy xuống downstream | `List<Integer>` |

Ở đây `A` không phải accumulator của `Collector` và **không mặc định là kết quả cuối**. Nó là dữ liệu nội bộ mà các hàm của gatherer phối hợp sử dụng.

Các phương thức cốt lõi và chữ ký khái niệm:

```java
Supplier<A> initializer();

Gatherer.Integrator<A, T, R> integrator();

BinaryOperator<A> combiner();

BiConsumer<A, Gatherer.Downstream<? super R>> finisher();
```

`integrator()` là thành phần **bắt buộc**. Ba thành phần còn lại có giá trị mặc định hợp lệ cho một số loại gatherer: **không có trạng thái**, **không cho xử lý song song** hoặc **không cần đầu ra cuối**.

### Bốn thành phần phối hợp

```mermaid
flowchart LR
    S["Nguồn Stream<T>"] --> INI["initializer()<br/>Tạo trạng thái A"]
    INI --> INT["integrator(A, T, downstream)<br/>Nhận từng phần tử; có thể push R"]
    INT --> CMB["combiner(A, A)<br/>Chỉ khi có kết hợp các phân vùng"]
    CMB --> FIN["finisher(A, downstream)<br/>Xử lý state cuối"]
    FIN --> OUT["Stream<R> → terminal operation"]
```

Sơ đồ minh họa **vai trò logic**, không khẳng định mọi lần chạy đều gọi đúng một lần mỗi hàm. Trong xử lý tuần tự, không cần gọi `combiner`; trong xử lý song song có thể có nhiều lần `initializer`/`integrator`/`combiner`; một số thành phần mặc định có thể được bỏ qua.

## 3. `initializer()`: tạo trạng thái độc lập

Chữ ký:

```java
Supplier<A> initializer()
```

Hàm này tạo **trạng thái ban đầu** cho phép gather. Với gatherer có trạng thái, kết quả từ `Supplier.get()` phải là một state mới, độc lập cho mỗi lần khởi tạo mà runtime yêu cầu.

Ví dụ:

```java
final class RunningState {
    long total;
    long count;
}

java.util.function.Supplier<RunningState> initializer = RunningState::new;
```

Khi xử lý luồng tuần tự, một state có thể được dùng xuyên suốt các lần `integrate`. Khi xử lý song song, có thể có **nhiều state**, mỗi state được dùng để xử lý một phân vùng độc lập.

### State có thể chứa gì?

- Dữ liệu đếm, tổng, accumulator, bộ đệm cửa sổ.
- Bản ghi các giá trị gần nhất cần cho logic dựa trên lịch sử.
- Bất kỳ dữ liệu cần tồn tại **giữa các lần `integrate` của cùng một phân vùng**.

Các thực hành cần tránh:

- **Không trả về cùng một `ArrayList` hoặc state singleton** cho tất cả lần gọi initializer: như vậy các phân vùng có thể dùng chung bộ nhớ mutable.
- **Không lưu state vào field toàn cục** để các lần gọi `stream.gather(...)` sau tiếp tục dùng lại một cách vô tình.
- **Không giữ tham chiếu state mà runtime cung cấp** để một thread bên ngoài truy cập. Hợp đồng Gatherer yêu cầu các state được quản lý nội bộ qua callback.

Nếu phép biến đổi **không cần trạng thái**, `defaultInitializer()` trả về cơ chế mặc định đánh dấu gatherer là *stateless*. Các factory `Gatherer.of(...) / ofSequential(...)` dạng không có `Supplier` sử dụng kiểu state `Void`, thường được biểu diễn bằng `null` và có thể tối ưu bỏ thao tác khởi tạo.

## 4. `integrator()`: nhận đầu vào, cập nhật state, phát đầu ra

Chữ ký trọng tâm:

```java
boolean integrate(
        A state,
        T element,
        Gatherer.Downstream<? super R> downstream);
```

`integrator` được gọi khi gatherer nhận một phần tử `T`. Mỗi lần gọi có thể:

1. Đọc/cập nhật `state`.
2. **Không phát, phát một, hoặc phát nhiều** phần tử `R` bằng `downstream.push(...)`.
3. Trả về `true` nếu sẵn sàng nhận thêm đầu vào, hoặc **`false` nếu muốn dừng việc tiêu thụ upstream**.

Đây là khác biệt quan trọng với `map`: một lần `integrate` không nhất thiết tương ứng một giá trị đầu ra.

### Hai giá trị `boolean` rất dễ nhầm

| Vị trí | `true` | `false` |
| --- | --- | --- |
| Giá trị trả về từ **`integrator.integrate(...)`** | Gatherer vẫn muốn nhận thêm đầu vào | Yêu cầu dừng đọc thêm upstream (short-circuit) |
| Giá trị trả về từ **`downstream.push(value)`** | Downstream còn nhận thêm kết quả | Downstream không nhận thêm kết quả; cần ngừng push |

Cách viết thường dùng với một đầu ra:

```java
return downstream.push(value);
```

Nhờ đó, nếu downstream đã đủ dữ liệu (ví dụ `limit(2)`), integrator có thể dừng tiêu thụ upstream. Nếu chưa có đầu ra cần phát, thường trả về `true`.

**`downstream.isRejecting()`** là phép kiểm tra *best-effort* để biết downstream đã từ chối kết quả chưa. Giá trị `true` có thể dùng để tránh công việc thừa; `false` **không cam kết** rằng lần `push` kế tiếp chắc chắn được nhận.

### Không được cất giữ `Downstream`

Tham số `downstream` chỉ hợp lệ trong callback đang thực thi. Không giữ nó trong state để phát kết quả bất đồng bộ sau khi callback đã trả về; không cung cấp tham chiếu này cho thread khác. Dùng `finisher` khi cần phát phần còn lại **sau khi upstream kết thúc**.

### `Integrator.Greedy` khác gì integrator thông thường?

`Gatherer.Integrator.ofGreedy(...)` đánh dấu một integrator **không tự tạo điều kiện dừng upstream**, ngoài việc chuyển tiếp việc downstream từ chối nhận kết quả. Runtime có thể tối ưu nhờ hợp đồng này.

- **Phù hợp:** tích lũy tổng, tính prefix scan tiếp tục cho tới khi downstream dừng.
- **Không phù hợp:** “dừng khi gặp bản ghi lỗi”, “chỉ lấy các phần tử trước dấu kết thúc”. Trong hai tình huống đó, dùng integrator thường để chủ động trả `false`.

Không được đánh dấu `Greedy` cho một integrator chủ ý dừng trước khi hết dữ liệu, vì runtime được phép **bỏ qua giá trị trả về** của greedy integrator.

## 5. `combiner()`: kết hợp hai state khi thực thi song song

Chữ ký:

```java
BinaryOperator<A> combiner()
```

Khi stream được chia thành nhiều phân vùng, mỗi phân vùng có state `A` riêng. `combiner` nhận **hai state đã được tích lũy** và trả về một state đại diện cho kết quả tổng hợp.

Ví dụ với state chứa `sum` và `count`:

```java
(left, right) -> {
    left.sum += right.sum;
    left.count += right.count;
    return left;
}
```

Đây là phép kết hợp phù hợp cho phép tính **tổng và số lượng** khi không tràn số: kết quả không phụ thuộc cách nhóm các phân vùng. `combiner` chỉ ghép **state**, không nhận `Downstream` nên **không phát đầu ra trực tiếp**.

### Quy tắc an toàn của combiner

1. **Tính kết hợp (*associativity*)**: phép ghép phải giữ cùng kết quả khi thay đổi cách nhóm. Nên có một state trung tính từ `initializer`.
2. **Bảo toàn ý nghĩa thứ tự** nếu nghiệp vụ phụ thuộc encounter order. Ghép sai thứ tự có thể làm lệch cửa sổ hoặc chuỗi thời gian.
3. **Không giả định kích thước hoặc số phân vùng**: số lần gọi `combiner` là lựa chọn của runtime.
4. **Không dùng shared mutable state** giữa các phân vùng. Phép ghép có thể sửa `left` rồi trả nó về, miễn không để trạng thái thoát ra ngoài.
5. **Không tự gán combiner giả** chỉ để bật parallel. Nếu không có quy tắc ghép đúng, hãy dùng gatherer tuần tự.

Nếu `combiner()` trả về **`Gatherer.defaultCombiner()`**, runtime **chỉ được thực thi gatherer đó theo chế độ tuần tự**. Lệnh `source.parallel().gather(sequentialGatherer)` **không làm gatherer tự trở nên parallelizable**. Toàn pipeline vẫn có các đặc điểm riêng; điều cốt lõi là giai đoạn gather có hợp đồng tuần tự.

Đó là lý do Java cung cấp hai hướng factory rõ ràng:

```java
Gatherer.ofSequential(initializer, integrator, finisher);
// Không cung cấp combiner; gatherer phải xử lý tuần tự.

Gatherer.of(initializer, integrator, combiner, finisher);
// Có combiner; có thể đánh giá gatherer theo các phân vùng song song.
```

**Có combiner không bảo đảm nhanh hơn.** Việc chia dữ liệu, giữ state riêng và ghép lại đều tốn chi phí. Đo hiệu năng bằng dữ liệu thật trước khi chọn parallel.

## 6. `finisher()`: xử lý state cuối và phát dữ liệu còn lại

Chữ ký:

```java
BiConsumer<A, Gatherer.Downstream<? super R>> finisher()
```

Một integrator có thể **giữ lại đầu ra trong buffer** cho đến khi đủ điều kiện. Khi upstream kết thúc hoặc giai đoạn gather hoàn tất, `finisher` cho phép xử lý state cuối và phát phần còn lại.

Ví dụ logic:

```java
(state, downstream) -> {
    if (!state.isEmpty() && !downstream.isRejecting()) {
        downstream.push(List.copyOf(state));
    }
}
```

Nếu đầu vào có 7 phần tử và kích thước batch là 3, integrator phát hai batch `[1,2,3]`, `[4,5,6]`, còn `finisher` phát `[7]`.

**Finisher không phải `collect`:** `gather` vẫn là intermediate operation; đầu ra từ finisher đi vào các giai đoạn Stream phía sau. Finisher chỉ chạy khi pipeline thực sự được đánh giá, và đầu ra có thể bị downstream từ chối nếu một thao tác như `limit` đã đủ kết quả. Không dùng side effect ở finisher làm tín hiệu chắc chắn rằng tất cả nguồn đã được tiêu thụ.

Khi không cần hành động cuối, `Gatherer.defaultFinisher()` là cơ chế mặc định; runtime có thể bỏ qua bước gọi finisher đó. Với gatherer song song, finisher nhận **state cuối sau các bước kết hợp**.

## 7. Ví dụ 1 — Gom batch: initializer, integrator và finisher

Tạo **`BatchGathererDemo.java`**. Mục tiêu: tự viết một gatherer tuần tự để nhìn rõ vòng đời của state. Trong ứng dụng thật, `Gatherers.windowFixed(...)` thường là cách ngắn gọn hơn.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchGathererDemo {

    static Gatherer<Integer, ArrayList<Integer>, List<Integer>> batches(int size) {
        if (size < 1) {
            throw new IllegalArgumentException("size phải >= 1");
        }

        return Gatherer
                .<Integer, ArrayList<Integer>, List<Integer>>ofSequential(
                ArrayList::new, // initializer: một buffer riêng

                (buffer, value, downstream) -> { // integrator
                    buffer.add(value);

                    if (buffer.size() == size) {
                        List<Integer> snapshot = List.copyOf(buffer);
                        buffer.clear(); // buffer vẫn thuộc state nội bộ
                        return downstream.push(snapshot);
                    }

                    return true; // chưa đủ một batch
                },

                (buffer, downstream) -> { // finisher
                    if (!buffer.isEmpty() && !downstream.isRejecting()) {
                        downstream.push(List.copyOf(buffer));
                    }
                }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> output = Stream
                .of(1, 2, 3, 4, 5, 6, 7)
                .gather(batches(3))
                .toList();

        System.out.println(output);
    }
}
```

Biên dịch và chạy với **JDK 24**:

```sh
javac --release 24 BatchGathererDemo.java
java BatchGathererDemo
```

Hoặc dùng **JDK 25**, vẫn không cần preview:

```sh
javac --release 25 BatchGathererDemo.java
java BatchGathererDemo
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7]]
```

### Đọc lại quá trình thực thi

| Phần tử đầu vào | Nội dung buffer sau xử lý | Kết quả mới được phát |
| --- | --- | --- |
| 1 | `[1]` | Chưa phát |
| 2 | `[1,2]` | Chưa phát |
| 3 | Xóa sau khi chụp `[1,2,3]` | `[1,2,3]` |
| 4 | `[4]` | Chưa phát |
| 5 | `[4,5]` | Chưa phát |
| 6 | Xóa sau khi chụp `[4,5,6]` | `[4,5,6]` |
| 7 | `[7]` | Chưa phát |
| Kết thúc | Finisher chụp buffer còn lại | `[7]` |

- **`initializer`**: cấp `ArrayList` riêng cho lần gather.
- **`integrator`**: gom dữ liệu, phát một `List<Integer>` mỗi khi đủ `size`.
- **`combiner`**: **không có** (factory `ofSequential`), vì việc tạo batch phụ thuộc thứ tự và ranh giới của dữ liệu đầu vào.
- **`finisher`**: phát batch cuối còn thiếu phần tử.

`List.copyOf(buffer)` tạo snapshot không thể chỉnh sửa, tránh lỗi **đầu ra trỏ vào cùng buffer đã bị `clear()`**. Dữ liệu ví dụ đều không `null`; `List.copyOf` không chấp nhận phần tử `null`.

## 8. Ví dụ 2 — Đủ bốn thành phần để chạy song song

Một phép **đếm + tính tổng** là ứng viên minh họa phù hợp cho gatherer song song vì state của các phân vùng có thể ghép đúng bằng phép cộng.

Tạo **`StatsGathererDemo.java`**:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StatsGathererDemo {

    private static final class Stats {
        long count;
        long sum;
    }

    static Gatherer<Integer, Stats, String> summarize() {
        return Gatherer.<Integer, Stats, String>of(
                Stats::new, // 1. initializer

                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    // 2. integrator: tích lũy, chưa phát dữ liệu
                    state.count++;
                    state.sum += value;
                    return true; // không tự short-circuit
                }),

                (left, right) -> {
                    // 3. combiner: ghép state của hai phân vùng
                    left.count += right.count;
                    left.sum += right.sum;
                    return left;
                },

                (state, downstream) -> {
                    // 4. finisher: phát kết quả từ state đã hợp nhất
                    if (!downstream.isRejecting()) {
                        downstream.push("count=" + state.count + ", sum=" + state.sum);
                    }
                }
        );
    }

    public static void main(String[] args) {
        List<String> output = Stream
                .of(1, 2, 3, 4, 5)
                .parallel()
                .gather(summarize())
                .toList();

        System.out.println(output);
    }
}
```

Biên dịch/chạy với JDK 24 trở lên:

```sh
javac --release 24 StatsGathererDemo.java
java StatsGathererDemo
```

Kết quả:

```text
[count=5, sum=15]
```

Số phân vùng và thứ tự gọi `combiner` **không cố định**; phép cộng count/sum cho ra cùng giá trị. Vì dữ liệu được phát **một lần trong finisher** trên state cuối, kết quả là một chuỗi tổng hợp. Nếu đây là bài toán chỉ cần một aggregate terminal, `summaryStatistics()`, `reduce` hoặc `collect` có thể ngắn hơn; mục đích ví dụ là giải thích đầy đủ **bốn callback** của Gatherer.

**Giới hạn kiểu số:** `long sum` có thể tràn với dữ liệu cực lớn. Nếu bài toán yêu cầu tổng chính xác trong mọi miền đầu vào, dùng `Math.addExact` kèm xử lý lỗi hoặc kiểu `BigInteger`.

## 9. Ví dụ 3 — Dừng sớm và cách `integrator` trả `false`

Với bài toán “lấy tất cả giá trị không âm **cho đến giá trị âm đầu tiên**”, có thể tạo gatherer không có trạng thái:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StopGathererDemo {
    static Gatherer<Integer, Void, Integer> nonNegativePrefix() {
        return Gatherer.<Integer, Integer>ofSequential(
                (unused, number, downstream) -> {
                    if (number < 0) {
                        return false; // chủ động dừng upstream
                    }
                    return downstream.push(number);
                }
        );
    }

    public static void main(String[] args) {
        List<Integer> output = Stream.of(2, 4, -1, 8, 10)
                .gather(nonNegativePrefix())
                .toList();

        System.out.println(output);
    }
}
```

Kết quả:

```text
[2, 4]
```

- `A = Void` vì không cần state tích lũy.
- `ofSequential` áp dụng đúng thứ tự gặp phần tử (*encounter order*), cần thiết để xác định “âm đầu tiên”.
- Integrator thông thường được phép trả `false` **do điều kiện nghiệp vụ**. **Không dùng `ofGreedy`** cho trường hợp này.

`filter(n -> n >= 0)` không tương đương: `filter` sẽ bỏ `-1` rồi vẫn nhận `8, 10`, còn gatherer dừng toàn bộ phép tiêu thụ tại `-1`.

## 10. Chọn `ofSequential`, `of` và API dựng sẵn

| Cách tạo | Trạng thái | Song song hóa gatherer | Dùng khi |
| --- | --- | --- | --- |
| `Gatherer.ofSequential(integrator)` | Không cần state (`Void`) | Không | Điều kiện dừng sớm theo thứ tự |
| `Gatherer.ofSequential(initializer, integrator)` | Có state | Không | Prefix scan, phép biến đổi cần lịch sử |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Có state; có đầu ra cuối | Không | Window/batch có phần dư |
| `Gatherer.of(integrator)` | Không cần state | Có thể | Phép biến đổi stateless, phù hợp xử lý phân vùng |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Có state; có phép ghép hợp lệ | Có thể | Aggregate song song phát kết quả cuối |
| `Gatherers.*` | Do thư viện quản lý | Theo từng gatherer | Khi đã có chức năng đúng nhu cầu |

Từ Java 24, `java.util.stream.Gatherers` cung cấp:

- **`windowFixed(n)`**: các batch kích thước cố định; batch cuối có thể nhỏ hơn `n`.
- **`windowSliding(n)`**: các cửa sổ trượt theo encounter order.
- **`scan(initial, scanner)`**: tích lũy prefix, phát kết quả sau mỗi phần tử.
- **`fold(initial, folder)`**: tích lũy như reduction, phát kết quả của phép fold ở cuối.
- **`mapConcurrent(maxConcurrency, mapper)`**: biến đổi đồng thời bằng **virtual threads** với giới hạn concurrency, đồng thời duy trì encounter order của stream theo hợp đồng API.

Đừng nhầm **`mapConcurrent`** (thực thi mapper đồng thời với virtual threads) với việc chỉ gọi **`parallel()`** trên stream. Đây là hai cơ chế khác nhau. Chỉ dùng mapper có hành vi an toàn khi chạy đồng thời; giới hạn `maxConcurrency` tránh tạo tải ngoài dự kiến, và cần xác minh khả năng hủy, lỗi và thứ tự kết quả khi tích hợp I/O.

### Kết hợp Gatherer

Có thể tạo chuỗi biến đổi:

```java
var output = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .gather(Gatherers.windowFixed(2))
        .toList();

// [[1, 3], [6, 10]]
```

Hoặc xây một gatherer tổng hợp bằng `gatherer1.andThen(gatherer2)` nếu kiểu đầu ra của bước 1 tương thích đầu vào bước 2. Runtime **có thể**, nhưng không bắt buộc, gộp các giai đoạn liên tiếp để tối ưu. Không dựa vào việc callback được gọi số lần cố định để xác định đúng sai.

## 11. Quy tắc tương thích và an toàn triển khai

### API chuẩn và giới hạn phiên bản

**JEP 485 là tính năng final trong Java 24.** Những phiên bản trước đó có các đợt **preview** (Java 22, Java 23), nhưng cờ preview của các bản cũ không phải yêu cầu của API chính thức Java 24. Trên JDK 24, 25, 26 và 27, `Gatherer` là API chuẩn; không cần `javac --enable-preview` hoặc `java --enable-preview` **chỉ để gọi `Stream.gather`**.

Một số trang nội dung hướng dẫn JDK 24 có thể vẫn gắn nhãn “preview” do chưa cập nhật câu chú thích; khi phân biệt trạng thái, **ưu tiên JEP 485, release notes và Javadoc Java SE 24**. Các trang Javadoc chính thức ghi `Since: 24` cho API final.

**Đừng suy ra khả năng chạy từ JDK biên dịch:** mã có `Stream.gather` không thể chạy trên một runtime Java 21 chưa có API đó. Nếu ứng dụng bắt buộc chạy Java 21, hãy duy trì giải pháp tương thích như `map`/`flatMap`/`Collector` hoặc biến đổi tuần tự rõ ràng; `javac --release 21` sẽ giúp phát hiện việc gọi API chưa xuất hiện trong Java 21.

### Giữ hợp đồng callback

- **Mỗi state thuộc một lần đánh giá/phân vùng** và phải được quản lý bởi Gatherer; không giữ nó ngoài callback.
- **Không giữ `Downstream`** hoặc đẩy kết quả từ thread riêng sau khi `integrate`/`finish` kết thúc.
- **Không chia sẻ mutable buffer** giữa các kết quả đầu ra; chụp snapshot khi phát dữ liệu.
- **Không dựa vào số lần gọi `initializer`/`combiner`** hoặc giả định input luôn được đọc hết. `limit`, `findFirst` và integrator có thể dừng sớm.
- **Không dùng combiner thiếu tính kết hợp** chỉ để “ép” chạy song song.
- **Không dùng `Greedy` khi có điều kiện dừng nghiệp vụ**.
- **Xử lý ngoại lệ** trong callback có chủ đích. Nếu `integrator` hoặc `finisher` ném ngoại lệ, pipeline có thể kết thúc trước khi phát hết kết quả.

## 12. Ma trận kiểm thử có ý nghĩa

| Trường hợp | Phép thử | Điều cần quan sát |
| --- | --- | --- |
| Luồng rỗng | `Stream.<Integer>empty().gather(batches(3)).toList()` | Danh sách rỗng, không phát batch giả |
| Dưới kích thước batch | `[1,2]`, batch 3 | `[[1,2]]` nhờ finisher |
| Vừa đủ batch | `[1,2,3]`, batch 3 | `[[1,2,3]]`; không có batch rỗng ở cuối |
| Nhiều batch có phần dư | `[1..7]`, batch 3 | `[[1,2,3],[4,5,6],[7]]` |
| Dừng sớm | `[2,4,-1,8]` với `nonNegativePrefix` | `[2,4]`, không phát `8` |
| Downstream từ chối | `gather(batches(3)).limit(1)` | Chỉ một batch; không cố `push` thêm khi downstream đã từ chối |
| Song song | `parallel().gather(summarize())` với nhiều kích thước dữ liệu | Tổng và count khớp cách tính tuần tự |
| Tính cô lập | Tái sử dụng **đối tượng gatherer** cho nhiều stream độc lập | State không bị rò từ lần này sang lần khác |
| Di trú JDK | Build/run trên JDK 25 LTS và runtime triển khai | Không dùng preview, kết quả và hiệu năng phù hợp |

Với gatherer song song, nên thêm kiểm thử kích thước dữ liệu lớn, tính kết hợp khi thay đổi số phân vùng, luồng có thứ tự/không thứ tự và lỗi trong callback. Đối với `mapConcurrent`, kiểm thử cả mapper trả về ngoại lệ, hủy tác vụ và giới hạn số thao tác đồng thời.

## 13. Checklist khi viết Gatherer trong hệ thống thực tế

1. Viết rõ **`T`, `A`, `R`** trước khi triển khai: input gì, state nào, output gì?
2. Xác định thao tác là **stateless** hay cần `initializer`; luôn tạo state độc lập.
3. Quy định `integrator` **khi nào push**, **khi nào dừng**; kiểm tra `downstream.push`.
4. Nếu không thể tạo combiner đúng, dùng **`ofSequential`** và kiểm thử theo encounter order.
5. Khi có combiner, chứng minh tính kết hợp và kết quả dưới nhiều cách chia phân vùng.
6. Chỉ dùng `finisher` để phát kết quả/hoàn thiện state cuối; không xem nó là dấu hiệu chắc chắn mọi upstream element đã được đọc.
7. Kiểm thử luồng rỗng, phần tử cuối chưa đủ batch, short-circuit, parallel, lỗi callback và kiểm soát bộ nhớ.
8. Khóa bản phân phối JDK, bản vá và CI runtime, ưu tiên bản còn nhận cập nhật; Java 24 đã qua giai đoạn cập nhật thông thường.
9. Đối chiếu `Gatherers` dựng sẵn trước khi bảo trì một gatherer tùy biến.
10. Dùng `--release` để kiểm soát API đích; **không gắn cờ preview** cho Gatherer đã final từ Java 24.

**Kết luận kỹ thuật:** `Gatherer<T,A,R>` tách rõ bốn trách nhiệm: **cấp state**, **tiêu thụ/phát phần tử**, **ghép state song song** và **hoàn tất đầu ra**. Khi từng callback giữ đúng hợp đồng của API, Gatherer là một extension point chuẩn giúp viết các intermediate operation có trạng thái mà vẫn tận dụng được mô hình Stream của Java hiện đại.

## Tài liệu tham khảo chính thức

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): quá trình đưa API thành final trong Java 24.
- [Java SE 24 API — `Gatherer<T,A,R>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): bốn callback, `ofSequential`, `of`, hợp đồng combiner/finisher.
- [Java SE 24 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): `integrate`, `ofGreedy`, dừng sớm.
- [Java SE 24 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push`, `isRejecting`.
- [Java SE 24 API — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent`.
- [Java SE 24 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): intermediate operation và cách tương tác với parallel stream.
- [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): JEP 485 thuộc nhóm cải tiến thư viện đã phát hành.
- [Java SE 25 API — `Gatherer<T,A,R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.html): xác nhận API hiện diện trong JDK LTS mới hơn.
- [Java SE 27 — API New List](https://docs.oracle.com/en/java/javase/27/docs/api/new-list.html): đối chiếu thời điểm chuẩn hóa API (Java 24).
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): lựa chọn vòng đời JDK phù hợp khi triển khai và duy trì.
