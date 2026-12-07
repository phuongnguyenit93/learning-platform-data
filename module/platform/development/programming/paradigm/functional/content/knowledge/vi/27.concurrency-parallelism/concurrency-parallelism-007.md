# Tác dụng phụ, bộ tích lũy chung và lỗi đua tranh trong pipeline

Trong Java, `Stream` và `parallelStream` giúp viết một chuỗi biến đổi dữ liệu rõ ràng, nhưng cũng làm xuất hiện một cạm bẫy: **callback trong pipeline vẫn là mã Java bình thường**, có thể sửa biến, ghi log, gọi HTTP hoặc thêm phần tử vào một collection bên ngoài. Khi chuyển sang thực thi song song, những hiệu ứng ẩn này có thể gây **data race**, mất phần tử, kết quả phụ thuộc lịch thực thi, thậm chí làm hỏng cấu trúc dữ liệu.

Một dòng code nhìn có vẻ vô hại:

```java
List<Integer> result = new ArrayList<>();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(result::add);
```

**Không phải cách thu thập kết quả an toàn.** `ArrayList` không được thiết kế để nhiều thread gọi `add` đồng thời mà không có đồng bộ; kết quả có thể thiếu phần tử, sai cấu trúc hoặc ném exception. Việc “chạy đúng trong vài lần thử” không phải bằng chứng an toàn.

Cách diễn đạt hợp đồng đúng hơn:

```java
List<Integer> result = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
```

Ở đây cơ chế `collect` quản lý **bộ tích lũy** phù hợp và kết hợp các kết quả trung gian theo hợp đồng của Collector. Đặc biệt, collector **không bắt buộc trả một collection có thể sửa được**, và tính đúng không đến từ việc tự `synchronized` một list dùng chung.

Bài thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là cách tư duy FP — hàm thuần, bất biến, hợp thành, phép giảm có tính kết hợp — giúp giảm phụ thuộc vào mutable shared state. Đồng thời, bài sẽ làm rõ giới hạn thực tế: Stream API không loại bỏ mọi tác dụng phụ, không tự giải quyết đồng bộ, không bảo đảm tăng tốc và không biến mọi collector thành concurrent.

**Phiên bản:** các ví dụ cốt lõi sử dụng Java 8+. Đoạn có `Stream.toList()` sẽ ghi rõ Java 16+, `record` hoặc `sealed` sẽ ghi rõ Java 17+. Các mã ví dụ ngắn là các snippet độc lập hoặc có giả định đã nêu; đoạn “chương trình hoàn chỉnh” có thể lưu vào một file Java 8.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **concurrency**, **parallelism** và tính **deterministic** của kết quả.
2. Giải thích tác dụng phụ, trạng thái dùng chung và **data race** trong callback `map`, `filter`, `peek`, `forEach`.
3. Phân biệt một thao tác Stream **stateless** với callback có thể **stateful**.
4. Nêu vì sao `ArrayList`, `HashMap` hoặc bộ đếm thường dùng chung bị ghi song song có thể sai.
5. Sử dụng `collect`, collector dựng sẵn và `reduce` đúng luật thay cho phép cập nhật shared accumulator.
6. Hiểu vai trò `supplier`, `accumulator`, `combiner`, `finisher`, cũng như sự khác nhau giữa **parallel collector** và **concurrent collector**.
7. Phân biệt **thread safety**, **encounter order**, **thứ tự tác dụng phụ** và **tính ổn định kết quả**.
8. Thiết kế phương án khử trùng lặp theo key, gom nhóm và tính tổng không phụ thuộc thứ tự thread.
9. Nhận diện tác dụng phụ trong nguồn, phần tử mutable và closure, kể cả khi collection đích thread-safe.
10. Nêu điều kiện cần để tối ưu song song có hiệu quả, cách kiểm thử và những giới hạn của Stream API.

## 1. Concurrency, parallelism và race condition không đồng nghĩa

**Concurrency** (*đồng thời*) là khả năng có nhiều tác vụ đang được quản lý trong cùng khoảng thời gian, dù CPU không nhất thiết thực thi chúng đúng cùng một thời điểm. **Parallelism** (*song song*) là các công việc thực sự diễn ra đồng thời trên các tài nguyên xử lý khác nhau.

Một pipeline Java:

```java
values.stream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
```

mặc định được yêu cầu ở **chế độ tuần tự**.

Một pipeline khác:

```java
values.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
```

yêu cầu **chế độ song song**. Việc có bao nhiêu thread, có tốc độ tăng hay không, và mức phân chia cụ thể tùy nguồn, pipeline, runtime, tài nguyên và môi trường thực thi.

**Race condition** là khi hành vi phụ thuộc vào trình tự/timing của nhiều thao tác có thể xen kẽ; **data race** theo mô hình bộ nhớ Java là trường hợp truy cập xung đột tới cùng một biến, ít nhất một bên ghi, mà thiếu quan hệ *happens-before* cần thiết.

Ví dụ, hai thread cùng thực hiện `count++` có thể **mất cập nhật**. Đó vừa là một race condition thường gặp, vừa liên quan data race khi dùng biến `int` thường không đồng bộ.

### Ba điều cần tách

| Khái niệm | Câu hỏi chính |
| --- | --- |
| Concurrency | Có nhiều tác vụ được quản lý chồng lấn thời gian không? |
| Parallelism | Có công việc thực sự được thực thi đồng thời không? |
| Determinism | Cùng đầu vào có cho cùng kết quả quan sát được, bất kể lịch xử lý hợp lệ không? |

Một chương trình có thể chạy song song **mà vẫn deterministic** nếu các phép tính độc lập và gộp kết quả đúng luật. Ngược lại, một chương trình chỉ một thread vẫn có thể không deterministic do đọc thời gian/ngẫu nhiên/I/O; không nên đồng nhất hai trục này.

## 2. Pipeline Stream và nơi tác dụng phụ xuất hiện

Một Stream thường gồm nguồn, thao tác trung gian và terminal operation:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class Pipeline {
    static void demo() {
        List<Integer> data = Arrays.asList(1, 2, 3, 4);

        List<Integer> squares = data.stream()
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .collect(Collectors.toList());

        System.out.println(squares); // [4, 16]
    }
}
```

`filter` và `map` có thể dùng callback **thuần**, nhưng API không chứng minh callback là thuần.

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

List<Integer> result = values.stream()
    .map(n -> {
        counter.incrementAndGet();
        return n * n;
    })
    .collect(Collectors.toList());
```

Ở đây `map` vẫn là **stateless intermediate operation theo phân loại của Stream API**, nhưng **callback** sửa `counter`, nên pipeline có tác dụng phụ.

**Đừng nhầm:**

- *Stateless operation:* thao tác trung gian không cần lưu lịch sử phần tử để áp dụng chức năng của chính nó.
- *Stateless behavioral parameter:* callback không phụ thuộc vào trạng thái có thể thay đổi từ ngoài.
- *Pure function:* với đầu vào phù hợp, không có hiệu ứng quan sát được và kết quả chỉ phụ thuộc đầu vào.

Một thao tác `map` stateless có thể nhận **callback stateful** và vì vậy vi phạm điều kiện mà Stream mong đợi để xử lý an toàn/hiệu quả.

## 3. Vì sao `counter++` không nguyên tử?

Giả sử có một biến:

```java
int counter = 0;
```

Câu lệnh `counter++` ở mức ý tưởng gồm:

```text
1. Đọc counter
2. Tính counter + 1
3. Ghi counter
```

Hai thread có thể xen kẽ:

```text
Giá trị đầu: counter = 0

Thread A              Thread B
--------              --------
đọc 0
                      đọc 0
tính 1
                      tính 1
ghi 1
                      ghi 1

Giá trị cuối: 1, không phải 2.
```

Sơ đồ:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared counter
    participant B as Thread B
    A->>M: read: 0
    B->>M: read: 0
    A->>A: compute 0 + 1
    B->>B: compute 0 + 1
    A->>M: write: 1
    B->>M: write: 1
    Note over M: Một lần tăng bị mất
```

Trong Java, ví dụ tăng một biến `int` được giữ ở object bên ngoài callback:

```java
final class MutableCounter {
    int value;
}

MutableCounter counter = new MutableCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.value++);
```

**Không an toàn.** `counter.value` có nhiều read/write xung đột mà không có đồng bộ; kết quả không được bảo đảm bằng `100_000`. Một lần chạy có thể ngẫu nhiên cho đúng số, nhưng không chứng minh chương trình không có race.

### Vì sao không viết `int count = 0;` rồi sửa trong lambda?

Java chỉ cho lambda capture local variable **final hoặc effectively final**. Vì thế đoạn sau không biên dịch:

```java
int count = 0;

// Không biên dịch: count không effectively final.
// IntStream.range(0, 100).parallel().forEach(i -> count++);
```

Ràng buộc này **ngăn một dạng sửa local variable**, nhưng không ngăn việc capture một **tham chiếu final đến object mutable** rồi sửa field của object. `final` cố định tham chiếu, **không làm object bất biến hay thread-safe**.

## 4. Lỗi quen thuộc: thêm vào `ArrayList` dùng chung

Giả sử muốn lấy các số chẵn từ `0` đến `9_999`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

class UnsafeList {
    static void demo() {
        List<Integer> out = new ArrayList<>();

        IntStream.range(0, 10_000)
            .parallel()
            .filter(n -> n % 2 == 0)
            .forEach(out::add);

        System.out.println(out.size()); // Không bảo đảm 5000.
    }
}
```

`ArrayList.add` có thể thay đổi **kích thước và mảng bên trong**. Nhiều thread ghi vào cùng `ArrayList` mà không phối hợp có thể gây:

- Mất phần tử hoặc số lượng sai.
- Ghi đè phần tử.
- Quan sát cấu trúc không nhất quán.
- Exception hoặc các kết quả không dự đoán được.

Không cần chứng minh lỗi xuất hiện trong mọi lần chạy: **không có bảo đảm an toàn ngay từ hợp đồng**.

### Mẫu đúng: thu qua Collector

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> evens = IntStream.range(0, 10_000)
    .parallel()
    .filter(n -> n % 2 == 0)
    .boxed()
    .collect(Collectors.toList());

System.out.println(evens.size()); // 5000
```

Với nguồn `IntStream.range` có encounter order và collector `toList` thông thường, kết quả List giữ thứ tự từ nguồn trong phép thu thập có thứ tự; nếu cần bảo đảm kiểu `ArrayList`, chọn `Collectors.toCollection(ArrayList::new)`.

**Điểm mấu chốt:** `Collectors.toList()` **không bảo đảm list kết quả thuộc loại `ArrayList` hoặc có thể sửa**, nhưng nó cung cấp **phép thu thập phù hợp** cho cả pipeline tuần tự lẫn song song theo hợp đồng.

## 5. Vì sao `collect` an toàn dù `ArrayList` không thread-safe?

Cơ chế của một collector không có đặc tính `CONCURRENT` có thể tổ chức nhiều **bộ tích lũy riêng** cho các phần dữ liệu:

```text
Nguồn 0..9
   |
   +-- phân đoạn A [0,1,2] -> ArrayList riêng A
   +-- phân đoạn B [3,4,5] -> ArrayList riêng B
   +-- phân đoạn C [6,7,8,9] -> ArrayList riêng C
   |
   +-- combiner hợp nhất các accumulator
   |
   +-- List kết quả
```

```mermaid
flowchart TD
    A["Nguồn Stream"] --> B["Phân hoạch dữ liệu"]
    B --> C["Accumulator A"]
    B --> D["Accumulator B"]
    B --> E["Accumulator C"]
    C --> F["Combiner"]
    D --> F
    E --> F
    F --> G["Collection kết quả"]
```

Ta không cần để nhiều thread **đồng thời gọi `add` trên cùng một `ArrayList`**. Thư viện có thể phân chia công việc và gộp dữ liệu theo đúng Collector contract.

Ví dụ chỉ định `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

ArrayList<Integer> result = IntStream.range(0, 1000)
    .parallel()
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));
```

`ArrayList::new` là **supplier tạo instance rỗng mới**. Đây là điều kiện khác hẳn so với cung cấp một list chung đã tạo sẵn.

**Không kết luận `ArrayList` bỗng thành thread-safe.** Nó vẫn không phù hợp để bị các thread tự ý sửa đồng thời sau khi kết quả được trả ra; tính đúng của collector đến từ **quy trình tích lũy và kết hợp hợp lệ**.

## 6. Một sai lầm khác: supplier trả cùng object dùng chung

Không viết:

```java
List<Integer> shared = new ArrayList<>();

// SAI: supplier trả cùng một instance cho mọi accumulator.
// List<Integer> result = values.parallelStream()
//     .collect(Collectors.toCollection(() -> shared));
```

Tại sao sai?

1. Supplier có thể được gọi nhiều lần trong một phép thu thập song song.
2. Nếu luôn trả cùng `shared`, các nhánh có thể ghi lên **cùng object**.
3. Combiner có thể nhận **hai tham chiếu trỏ đến cùng object**, khiến việc gộp sai nghiêm trọng (ví dụ thêm một list vào chính nó).
4. Tái sử dụng collector hoặc gọi lại pipeline có thể trộn dữ liệu giữa các lần chạy.

Cách đúng:

```java
List<Integer> result = values.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Ở đây `values` là `Collection<Integer>` đã có, không bị sửa trong lúc stream duyệt.

**Điều kiện thiết yếu của supplier:** trả **một accumulator mới, rỗng, độc lập** mỗi lần được gọi, phù hợp hợp đồng collector.

## 7. `synchronizedList` có giải quyết được mọi vấn đề không?

Có thể bọc list bằng một wrapper đồng bộ:

```java
List<Integer> shared =
    java.util.Collections.synchronizedList(
        new java.util.ArrayList<>()
    );

IntStream.range(0, 10_000)
    .parallel()
    .forEach(shared::add);
```

Wrapper làm cho những lời gọi `add` riêng lẻ được đồng bộ theo hợp đồng, nhờ đó tránh data race bên trong thao tác `add` **nếu mọi truy cập đều qua wrapper đúng cách**.

Nhưng:

- **Thứ tự thêm** phụ thuộc lịch thread; không nhất thiết là `0,1,2,...`.
- Mỗi `add` tranh chấp một khóa có thể làm song song **chậm hơn**.
- Việc ghép nhiều thao tác thành một **giao dịch logic** không được bảo đảm nguyên tử chỉ vì từng thao tác được đồng bộ.
- Khi duyệt `synchronizedList`, caller thường phải **tự đồng bộ quanh iteration** theo hợp đồng JDK nếu có sửa đồng thời.
- Đọc và ghi từ các đường khác bỏ qua wrapper có thể phá tính an toàn.

Vì thế, `synchronizedList` có thể là một công cụ đồng bộ **đúng mục đích**, nhưng không phải lựa chọn mặc định để thu một Stream.

**Nếu yêu cầu là tạo một `List` từ Stream, ưu tiên `collect`.** Nếu yêu cầu thực sự là có nhiều producer đồng thời ghi vào cấu trúc chia sẻ, cần thiết kế **dòng sự kiện và chính sách đồng bộ** riêng.

## 8. `AtomicInteger`: không mất cập nhật, nhưng vẫn là hiệu ứng

Đối với một phép đếm dùng chung:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger count = new AtomicInteger();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(i -> count.incrementAndGet());

System.out.println(count.get()); // 10000
```

`incrementAndGet` là thao tác **nguyên tử**: không có lost update kiểu `count++` thường. Nhưng callback vẫn có **tác dụng phụ lên shared state**, và mọi nhánh cùng cập nhật một đối tượng.

Nếu mục tiêu chỉ là đếm phần tử, cách rõ hơn:

```java
long count = IntStream.range(0, 10_000)
    .parallel()
    .count();

System.out.println(count); // 10000
```

`AtomicInteger` phù hợp khi bản thân nghiệp vụ cần một **bộ đếm được cập nhật đồng thời**. Nó không cần thiết nếu bài toán chỉ là tổng hợp một stream mà thư viện đã có terminal operation chuyên dụng.

### Atomic không đồng nghĩa không có race về nghiệp vụ

Giả sử:

```java
if (balance.get() >= cost) {
    balance.addAndGet(-cost);
}
```

Hai thao tác đọc và ghi được thực hiện riêng biệt. **Cả quy trình kiểm tra rồi trừ không tự nguyên tử**; hai thread có thể đồng thời vượt qua điều kiện và cùng trừ. Cần dùng một thao tác atomic update phù hợp hoặc transaction, tùy miền dữ liệu.

**Thread-safe cho từng thao tác không bảo đảm đúng cho chuỗi nhiều thao tác.**

## 9. `LongAdder` và bộ đếm có tranh chấp

Trong một số trường hợp bộ đếm chịu nhiều cập nhật đồng thời, `LongAdder` có thể giảm tranh chấp so với một giá trị atomic duy nhất:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder adder = new LongAdder();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(i -> adder.increment());

System.out.println(adder.sum()); // 10000 sau khi tất cả hoàn tất.
```

`LongAdder.sum()` **không phải một snapshot nguyên tử** trong lúc các cập nhật đang diễn ra đồng thời. Vì vậy nó hợp cho những thống kê/metrics có thể quan sát gần đúng trong khi chạy, không thích hợp thay thế mọi bộ đếm dùng cho ràng buộc giao dịch.

Với một phép tính tổng đơn giản trên Stream, có thể dùng:

```java
long total = IntStream.rangeClosed(1, 1000)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(total); // 500500
```

**So sánh theo mục tiêu:**

| Nhu cầu | Cách diễn đạt thường phù hợp |
| --- | --- |
| Đếm phần tử Stream | `count()` |
| Tính tổng số Stream | `sum()` hoặc `reduce` hợp lệ |
| Bộ đếm metric được nhiều thread cập nhật lâu dài | `LongAdder` nếu đặc tính quan sát phù hợp |
| Bộ đếm nguyên tử với cập nhật/đọc rõ nghĩa | `AtomicInteger`/`AtomicLong` |
| Kiểm tra rồi cập nhật số dư hoặc tồn kho | Atomic compound operation hoặc transaction |

Sử dụng `Atomic*` hoặc `LongAdder` để “sửa” mọi lambda có side effect là thay đổi **cơ chế**, chưa chắc đã đúng **mô hình dữ liệu và yêu cầu nghiệp vụ**.

## 10. Tính đúng của kết quả khác với thứ tự thực thi

Một pipeline thuần:

```java
List<Integer> values = Arrays.asList(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());

// [1, 4, 9, 16] với nguồn List có encounter order.
```

Các lời gọi mapper có thể xảy ra theo thứ tự khác `1,2,3,4`, nhưng kết quả thu về List vẫn có thể **giữ encounter order** do hợp đồng kết quả.

Nếu thêm `System.out.println`:

```java
values.parallelStream()
    .map(n -> {
        System.out.println("Đang xử lý " + n);
        return n * n;
    })
    .collect(Collectors.toList());
```

Các dòng log có thể xuất hiện ở thứ tự khác nhau, dù list kết quả vẫn đúng.

**Phân biệt:**

```text
Thứ tự phần tử trong kết quả:
  do encounter order và hợp đồng terminal/collector.

Thứ tự callback được thực thi hoặc ghi log:
  do scheduling; không suy ra trực tiếp từ list kết quả.
```

Không dùng thứ tự console/log bên trong `map` để làm **khóa thứ tự nghiệp vụ**. Nếu cần xử lý theo một thứ tự xác định, hãy biểu diễn thứ tự đó trong dữ liệu hoặc chọn terminal operation với hợp đồng phù hợp.

## 11. `forEach` và `forEachOrdered` không giống nhau

Trên parallel stream:

```java
IntStream.range(0, 5)
    .parallel()
    .forEach(System.out::println);
```

`forEach` **không bảo đảm encounter order**. Kết quả có thể in theo thứ tự khác `0,1,2,3,4`.

Để thực hiện hành động theo encounter order:

```java
IntStream.range(0, 5)
    .parallel()
    .forEachOrdered(System.out::println);
```

`forEachOrdered` bảo đảm hành động được thực hiện **theo encounter order** nếu nguồn có encounter order.

Tuy nhiên:

- Không có cam kết rằng mỗi hành động chạy trên một **thread cụ thể**.
- Ép thứ tự có thể hạn chế lợi ích song song.
- Nếu nguồn vốn unordered, không thể đòi “thứ tự ban đầu” không được định nghĩa.
- `forEachOrdered` không biến side effect thành phép biến đổi dữ liệu thuần.

**Chọn phương thức theo kết quả nghiệp vụ.** Nếu chỉ cần collection kết quả có thứ tự, `collect(Collectors.toList())` thường rõ ràng hơn `forEachOrdered(shared::add)`.

## 12. `peek` không phải nơi chứa logic nghiệp vụ

`peek` được thiết kế chủ yếu cho mục đích **quan sát/debug** một pipeline:

```java
List<Integer> result = values.stream()
    .peek(n -> System.out.println("Saw: " + n))
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

**Không dùng `peek` để ghi audit bắt buộc**, thanh toán, phát sự kiện hay cập nhật trạng thái công việc.

Tại sao?

1. Stream trung gian **lười**: nếu không có terminal operation, `peek` thường không chạy.
2. Một số tối ưu có thể **bỏ qua việc đánh giá một số stage/callback** khi kết quả terminal vẫn được xác định đúng; không nên coi số lần `peek` là hợp đồng bất biến.
3. Trong parallel stream, thứ tự callback có thể thay đổi.
4. Side effect quan trọng cần cơ chế **lỗi, retry, giao dịch và idempotency**, không nên lệ thuộc một callback quan sát dữ liệu.

Ví dụ:

```java
long count = Arrays.asList(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
```

Trong các tình huống JDK có thể xác định `count()` từ nguồn `SIZED` mà không cần duyệt phần tử, các dòng `peek` **có thể không được in**. Vì vậy code nghiệp vụ **không được dựa vào việc `peek` chắc chắn chạy**.

Muốn ghi audit, hãy làm ở ranh giới điều phối rõ ràng, với chính sách thành công/thất bại phù hợp.

## 13. `reduce`: kết hợp giá trị, không cùng sửa một object

`reduce` diễn đạt phép **gộp nhiều giá trị thành một giá trị**:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(1, 2, 3, 4);

int total = numbers.parallelStream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

Đối với `reduce(identity, accumulator)`, Java có thể phân hoạch nguồn và kết hợp kết quả từng nhánh. Điều kiện quan trọng là hàm kết hợp **associative**, có identity phù hợp, không phụ thuộc thứ tự lịch thread và không sửa trạng thái chia sẻ.

Tính kết hợp:

\[
(a \oplus b)\oplus c = a \oplus(b\oplus c)
\]

Identity \(e\):

\[
e \oplus a = a \oplus e = a
\]

Với tổng số nguyên có tính cộng theo quy tắc số học của Java, identity là `0`. Với phép nhân thích hợp, identity là `1`.

### Vì sao không dùng phép trừ làm reduction song song?

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Phép trừ không có tính kết hợp:

```text
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Nó cũng không có `0` là identity hai phía (`0 - a` không bằng `a`). Với pipeline song song, cách chia và gộp nhánh có thể khiến kết quả không tương đương phép duyệt tuần tự theo tưởng tượng của người viết.

**Luật của phép giảm là điều kiện về ngữ nghĩa, không phải một gợi ý tối ưu.**

### Khi số thực không kết hợp chính xác

Phép cộng `double` có thể cho sai khác do làm tròn và thứ tự gộp. Dù phép cộng số thực toán học có tính kết hợp, dấu phẩy động theo IEEE không bảo đảm:

```text
(a + b) + c == a + (b + c)
```

cho mọi `double`.

Nếu nghiệp vụ yêu cầu đúng tuyệt đối từng đơn vị tiền, hãy dùng đơn vị nguyên với kiểm tra tràn hoặc `BigDecimal` với quy tắc scale/rounding phù hợp. Không suy rằng `parallel().sum()` trên `double` luôn cho **cùng bit kết quả** như tuần tự.

## 14. Sai lầm: dùng `reduce` với accumulator mutable

Một anti-pattern:

```java
import java.util.ArrayList;
import java.util.List;

// Không dùng kiểu reduction này:
List<Integer> result = values.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, value) -> {
            acc.add(value); // mutate acc
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

Với dạng `reduce(identity, accumulator, combiner)`, `identity` phải là **giá trị trung lập** có thể được dùng cho nhiều nhánh, và kết hợp không được dựa vào việc **sửa cùng một object** được tái sử dụng như identity.

Ở code trên, `new ArrayList<Integer>()` có thể bị các nhánh cùng dùng làm identity, gây mutable shared state và sai luật reduction. `reduce` **không phải** công cụ đúng để thêm nhiều phần tử vào một list mutable.

**Sử dụng `collect`**:

```java
List<Integer> result = values.parallelStream()
    .collect(Collectors.toList());
```

Hoặc khi cần `ArrayList` cụ thể:

```java
ArrayList<Integer> result = values.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
```

**Phân biệt:**

| Câu hỏi | `reduce` | `collect` |
| --- | --- | --- |
| Tạo kết quả kiểu giá trị bất biến | Rất phù hợp khi phép gộp có luật | Có thể, nhưng thường không cần |
| Tích lũy vào `List`/`Map` mutable | Không nên dùng mutable identity chia sẻ | Chính là use case của Collector |
| Hợp nhất các nhánh | Phép kết hợp giá trị có tính kết hợp | Combiner gộp accumulator riêng |
| Trạng thái nội bộ | Tránh mutation side effect | Có thể mutation được cô lập |
| Điều kiện song song | Associativity/identity/non-interference | Supplier/accumulator/combiner/finisher đúng contract |

Không có quy tắc “`reduce` luôn tốt hơn `collect` vì FP”. **Tính đúng và kiểu kết quả** quyết định lựa chọn.

## 15. `collect`: supplier, accumulator, combiner

Có hai hình thức quan trọng.

### Collector dựng sẵn

```java
List<String> names = users.parallelStream()
    .map(User::name)
    .collect(Collectors.toList());
```

`User` là kiểu nghiệp vụ giả định có method `name()` thuần.

### `collect` ba tham số

```java
import java.util.ArrayList;
import java.util.Arrays;

ArrayList<String> list = Arrays.asList("A", "B", "C")
    .parallelStream()
    .collect(
        ArrayList::new,    // supplier
        ArrayList::add,    // accumulator
        ArrayList::addAll  // combiner
    );
```

Ý nghĩa:

1. **Supplier:** tạo một accumulator rỗng, độc lập.
2. **Accumulator:** thêm từng phần tử vào accumulator của phần đang xử lý.
3. **Combiner:** kết hợp hai accumulator từ các phần dữ liệu.

Một combiner sai:

```java
// SAI nếu có nhiều nhánh:
// (left, right) -> { }
```

có thể làm mất toàn bộ dữ liệu trong `right`.

Một combiner khác có thể gộp trùng dữ liệu nếu tự thêm dữ liệu của `left` nhiều lần hoặc dùng object chung.

**Với collection, dùng collector có sẵn là mặc định an toàn về thiết kế hơn** so với tự viết một accumulator phức tạp, bởi thư viện đã mang hợp đồng cần thiết.

## 16. Collector tự định nghĩa và luật kết hợp

`Collector.of` tạo một collector có thể tái sử dụng:

```java
import java.util.ArrayList;
import java.util.stream.Collector;

static <T> Collector<T, ?, ArrayList<T>> toArrayList() {
    return Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
}
```

Trong `Collector.of`, combiner có dạng **trả accumulator đã kết hợp**, khác với `BiConsumer<R,R>` trả `void` của `Stream.collect` ba tham số.

Một Collector hợp lệ phải tôn trọng các nguyên tắc quan trọng:

- Supplier tạo một kết quả tích lũy có trạng thái **trung lập/rỗng**.
- Accumulator sử dụng bộ chứa của nhánh mà không tự ý chia sẻ trạng thái với nhánh khác, trừ khi collector được thiết kế và khai báo concurrent đúng.
- Combiner có thể kết hợp nhiều phân hoạch khác nhau và tạo **kết quả tương đương**.
- Khi có finisher, nó phải chuyển trạng thái tích lũy sang kết quả theo hợp đồng.
- Các characteristics được khai báo phải đúng với implementation.

Một ví dụ sai là combiner nối chuỗi rồi tự tiện **đảo thứ tự** ở một nhánh; kết quả có thể khác khi phân hoạch thay đổi.

### Mutability được cô lập không phải là lỗi

`ArrayList` được dùng như accumulator mutable **bên trong collector** là mô hình hợp lệ. Cái sai là một mutable list **được chia sẻ không kiểm soát** giữa các callback/nhánh và bị sửa khi không có phối hợp.

## 17. `CONCURRENT` không đồng nghĩa “dùng được trong parallel stream”

Một collector có thể chạy **đúng** trên parallel stream mà **không** có `Collector.Characteristics.CONCURRENT`.

- Collector **không-concurrent** như `toList` có thể dùng accumulator riêng và combiner.
- Collector có characteristic **`CONCURRENT`** tuyên bố accumulator của nó có thể được **nhiều thread gọi đồng thời trên cùng một container** theo hợp đồng.
- `UNORDERED` nói rằng kết quả không cam kết encounter order.
- `IDENTITY_FINISH` nói rằng phép kết thúc không cần chuyển đổi kiểu/trạng thái có ý nghĩa ngoài accumulator (theo điều kiện của Collector).

Các characteristics có thể tương tác; `CONCURRENT` **không tự hàm ý `UNORDERED`**. Với pipeline có encounter order, cách runtime có thể dùng concurrent accumulation còn phụ thuộc yêu cầu thứ tự và đặc tính collector.

**Không tự thêm `CONCURRENT` vào collector dùng `ArrayList` hoặc `HashMap` không thread-safe** chỉ để hy vọng chạy nhanh hơn.

### Khi có thể dùng concurrent collection

Ví dụ:

```java
java.util.concurrent.ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        )
    );
```

`Event` là kiểu giả định có method `category()` thuần, ổn định. `groupingByConcurrent` là một collector hỗ trợ chiến lược tích lũy đồng thời và có ngữ nghĩa **unordered**. Kết quả `ConcurrentMap` không bảo đảm thứ tự key hoặc thứ tự các phần tử trong nhóm.

Cần chú ý rằng “map concurrent” **không đồng nghĩa toàn bộ các giá trị mutable trong map đều tự thread-safe**, và downstream collector có thể cần những cơ chế đồng bộ riêng mà thư viện phải điều phối.

## 18. `groupingBy` và `groupingByConcurrent`

Đây là hai lựa chọn thường bị hiểu lầm:

```java
Map<String, List<Event>> orderedStyle = events
    .parallelStream()
    .collect(Collectors.groupingBy(Event::category));
```

```java
java.util.concurrent.ConcurrentMap<String, List<Event>> concurrent =
    events.parallelStream()
        .collect(
            Collectors.groupingByConcurrent(Event::category)
        );
```

`Event` và `category()` là những kiểu thành phần đã được ứng dụng cung cấp.

**Khác biệt chính:**

| Khía cạnh | `groupingBy` | `groupingByConcurrent` |
| --- | --- | --- |
| Kiểu trả mặc định | `Map<K,List<T>>` | `ConcurrentMap<K,List<T>>` |
| Đặc tính Collector | Không là concurrent collector mặc định | Concurrent, unordered |
| Dùng trên parallel stream | Có, qua các accumulator và combiner thích hợp | Có thể đồng thời tích lũy |
| Thứ tự các phần tử nhóm | Theo hợp đồng encounter order/downstream khi cần bảo toàn | **Không bảo đảm** thứ tự như nguồn |
| Loại map cụ thể | Không nên mặc định `HashMap` | Contract ConcurrentMap; implementation cụ thể không nên suy đoán |
| Phù hợp | Cần nhóm có ngữ nghĩa thứ tự/merge cụ thể | Không quan tâm encounter order, số nhóm/dữ liệu phù hợp |

Nếu downstream là `Collectors.toList()`, các list trong kết quả `groupingByConcurrent` **không nên được coi là thread-safe cho việc sửa đồng thời sau collect**. Mỗi thao tác truy cập shared list về sau cần hợp đồng của chính list đó.

### Khi nào concurrent grouping có lợi?

Khi dữ liệu lớn, nguồn tách tốt, hàm phân loại thuần, không yêu cầu thứ tự trong nhóm, và số lượng/độ phân bố khóa phù hợp. Nhưng nếu tất cả phần tử đều thuộc **một khóa**, tranh chấp tích lũy có thể cao, tốc độ không nhất thiết tốt.

**Chạy benchmark với dữ liệu thật**, không suy tốc độ từ tên `Concurrent`.

## 19. `toMap`, `toConcurrentMap` và hàm merge có luật

Một pipeline gom số lượng theo SKU:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::sku,
        Collectors.counting()
    ));
```

`Order` là kiểu giả định có method `sku()` ổn định.

Một trường hợp khác: chọn bản ghi có version lớn nhất cho mỗi SKU:

```java
Map<String, Order> latest = orders.parallelStream()
    .collect(Collectors.toMap(
        Order::sku,
        Function.identity(),
        (a, b) -> a.version() >= b.version() ? a : b
    ));
```

Điểm cần thận trọng: nếu **hai bản có cùng version**, merge function chọn bên `a`. Trong pipeline **unordered hoặc concurrent**, `a` không nên được mặc định hiểu là **bản gặp đầu tiên trong nguồn**. Nếu các bản cùng version khác dữ liệu ngoài khóa, kết quả có thể phụ thuộc cách hợp nhất.

Một chính sách tốt hơn cần **tie-breaker quyết định được từ giá trị**, ví dụ version rồi event ID:

```java
Comparator<Order> byVersionThenEventId =
    Comparator.comparingLong(Order::version)
        .thenComparing(Order::eventId);

Map<String, Order> latest = orders.parallelStream()
    .collect(Collectors.toMap(
        Order::sku,
        Function.identity(),
        java.util.function.BinaryOperator.maxBy(
            byVersionThenEventId
        )
    ));
```

Đoạn này giả định `eventId()` là khóa phụ khác nhau/ổn định khi cần quyết định đại diện duy nhất. Nếu comparator trả `0` cho hai object khác nhau và nghiệp vụ phân biệt chúng, lựa chọn đại diện vẫn cần chính sách rõ hơn.

### `toConcurrentMap`

```java
java.util.concurrent.ConcurrentMap<String, Order> latest =
    orders.parallelStream().collect(
        Collectors.toConcurrentMap(
            Order::sku,
            Function.identity(),
            java.util.function.BinaryOperator.maxBy(
                byVersionThenEventId
            )
        )
    );
```

`toConcurrentMap` phục vụ **concurrent, unordered accumulation**; không giữ ý nghĩa “bản gặp đầu tiên” như một hợp đồng.

**Hàm merge** cần phù hợp với các luật reduction/collector, có kết quả không phụ thuộc lịch xử lý nếu ứng dụng yêu cầu deterministic. Không nên đọc hoặc sửa shared state trong merge function.

## 20. `distinct` theo key: stateful predicate là cạm bẫy

Mẹo thường gặp:

```java
static <T> Predicate<T> distinctByKey(
    Function<T, ?> extractKey
) {
    Set<Object> seen = new HashSet<>();
    return item -> seen.add(extractKey.apply(item));
}
```

Dùng:

```java
List<User> unique = users.parallelStream()
    .filter(distinctByKey(User::id))
    .collect(Collectors.toList());
```

**Không an toàn.** `HashSet` không chịu được việc nhiều callback đồng thời ghi không đồng bộ. Hơn nữa, predicate còn giữ trạng thái lịch sử và phụ thuộc thứ tự phần tử đã được thread khác xử lý.

Thay `HashSet` bằng `ConcurrentHashMap.newKeySet()` có thể làm thao tác thêm key **an toàn luồng**, nhưng **không biến predicate thành stateless**. Trong parallel stream, đại diện nào của các record cùng key “được giữ đầu tiên” phụ thuộc lịch xử lý; nó không bảo đảm tương ứng với encounter order.

Hướng thay thế:

1. Nếu **chỉ cần các khóa**, dùng `map(User::id).distinct()`.
2. Nếu `User.equals/hashCode` đúng theo ID mà nghiệp vụ muốn, dùng `distinct()` trực tiếp trên `User`.
3. Nếu muốn **mỗi ID chọn một record theo tiêu chí**, dùng `toMap`/`toConcurrentMap` với merge function **có luật và deterministic**.
4. Nếu phải giữ **bản đầu tiên theo encounter order**, dùng thuật toán/collector có hợp đồng giữ thứ tự rõ, không tự suy rằng concurrent set chọn được bản đầu.

**Kết luận:** đồng bộ dữ liệu dùng chung là một vấn đề; **ngữ nghĩa chọn đại diện** là vấn đề khác.

## 21. `sorted`, `distinct`, `limit` có trạng thái nhưng không giống callback stateful

Trong Stream API:

- `map` và `filter` là **stateless intermediate operations** theo phân loại API.
- `distinct` thường cần ghi nhớ giá trị đã gặp.
- `sorted` thường phải giữ dữ liệu để sắp xếp toàn cục.
- `limit`/`skip` có trạng thái đếm và trên ordered parallel pipeline có thể cần phối hợp để biết phần tử nào được giữ.

Những thao tác stateful được **thư viện triển khai có kiểm soát**. Chúng không giống việc người dùng tự tạo:

```java
Set<Integer> seen = new HashSet<>();

stream.parallel().filter(seen::add);
```

Thư viện có thể tổ chức `distinct()` với bộ nhớ và đồng bộ cần thiết để giữ **đúng hợp đồng Stream**. Predicate tự giữ `seen` dễ làm mất an toàn hoặc tính đúng.

### Chi phí song song không miễn phí

`sorted().limit(10)` không nhất thiết chỉ phải xem 10 phần tử đầu để chọn 10 giá trị nhỏ nhất toàn cục. `distinct()` trên ordered parallel stream có thể cần barrier hoặc buffering đắt để giữ **đại diện xuất hiện đầu**.

Đổi vị trí các thao tác chỉ vì tốc độ có thể đổi **ngữ nghĩa**:

```text
sorted().limit(10): 10 giá trị nhỏ nhất của toàn nguồn
limit(10).sorted(): sắp 10 phần tử đầu của nguồn
```

Tương tự, `distinct().limit(k)` nghĩa là k giá trị khác nhau đầu tiên, còn `limit(k).distinct()` chỉ khử trùng lặp trong k vị trí đầu.

## 22. Encounter order và tính xác định đầu ra

Một `List` có encounter order:

```java
List<Integer> values = Arrays.asList(4, 1, 3, 2);
```

Mặc dù mapper có thể chạy ở nhiều thread:

```java
List<Integer> doubled = values.parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toList());

// [8, 2, 6, 4]
```

List kết quả giữ encounter order vì nguồn có thứ tự và phép thu List có hợp đồng tương ứng.

Ngược lại:

```java
List<Integer> unpredictable = new CopyOnWriteArrayList<>();

values.parallelStream()
    .forEach(n -> unpredictable.add(n * 2));
```

`CopyOnWriteArrayList` có các thao tác thread-safe theo hợp đồng, nhưng **thứ tự thêm** phụ thuộc lịch thread. Điều này không có nghĩa code bị data race trong list, nhưng kết quả có thể không phản ánh thứ tự ban đầu và chi phí copy-on-write có thể rất lớn khi ghi nhiều.

### Thứ tự trong một tập hợp

```java
Set<Integer> set = values.parallelStream()
    .collect(Collectors.toSet());
```

`Collectors.toSet()` không bảo đảm kiểu set cụ thể hoặc iteration order. Vì vậy không test theo một thứ tự cố định của `set`.

Nếu cần `List` có thứ tự, dùng Collector cho List. Nếu cần set giữ thứ tự chèn, có thể chọn `Collectors.toCollection(LinkedHashSet::new)` trên **ordered stream** theo hợp đồng tương ứng.

**Thread-safe không đồng nghĩa ordered; ordered không đồng nghĩa thread-safe.**

## 23. `.unordered()`: gỡ bỏ yêu cầu thứ tự, không xáo trộn ngẫu nhiên

```java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .collect(Collectors.toList());
```

`unordered()` cho phép xử lý **không cần bảo toàn encounter order**; nó không ra lệnh phải shuffle dữ liệu.

Khi bỏ ràng buộc thứ tự, một số stateful operations có thể được thực hiện hiệu quả hơn. Nhưng:

- Không được tự yêu cầu kết quả là “đại diện đầu tiên trong nguồn”.
- `findAny` và `findFirst` có hợp đồng khác; trên unordered stream, không thể suy ra “đầu tiên theo list gốc”.
- `limit(k)` trên unordered stream không nhất thiết chọn **k phần tử đầu** của nguồn ban đầu.
- Các phép biến đổi dựa vào thứ tự có thể thay đổi kết quả nghiệp vụ.

Chỉ dùng `unordered()` khi ứng dụng **thật sự không quan tâm encounter order**, kể cả trường hợp nhiều record bằng nhau nhưng khác dữ liệu phụ.

## 24. Mô hình bộ nhớ Java: visibility và happens-before

Một câu hỏi cần phân biệt là **atomicity** và **visibility**.

- **Atomicity:** một thao tác có bị các thread khác quan sát như một đơn vị không thể xen kẽ không?
- **Visibility:** khi một thread ghi giá trị, thread khác có bảo đảm nhìn thấy bản ghi mới nhất theo những quan hệ đồng bộ cần thiết không?
- **Ordering:** compiler/CPU/runtime có quyền sắp xếp lại những thao tác nào mà vẫn đúng JMM?

Ví dụ chia sẻ cờ:

```java
final class TaskState {
    boolean done;
}
```

Nếu thread A ghi `done = true`, thread B bận đọc `done` trong vòng lặp không có đồng bộ, **không có bảo đảm visibility/happens-before** cần thiết để B quan sát thay đổi đúng lúc.

Có thể dùng:

```java
final class TaskState {
    volatile boolean done;
}
```

`volatile` cung cấp những bảo đảm visibility và ordering phù hợp cho biến cờ khi được dùng đúng. Nhưng:

```java
volatile int counter;
```

vẫn **không** làm `counter++` trở thành phép tăng nguyên tử.

Với compound update cần `AtomicInteger`, lock hoặc một cơ chế đồng bộ đúng.

### Terminal operation và kết quả hoàn tất

Một lời gọi terminal operation đồng bộ trên parallel stream chỉ trả về sau khi phép xử lý của nó hoàn tất theo hợp đồng. Điều đó giúp caller tiếp nhận **kết quả đã được tổng hợp**. Tuy nhiên không nên từ đó suy ra rằng mọi shared state được callback sửa không đồng bộ đã trở thành một mô hình sử dụng hợp lệ. **Non-interference, stateless callback và sự an toàn của dữ liệu chia sẻ vẫn là điều kiện riêng.**

### Safe publication và phần tử mutable

Ngay cả khi list kết quả được tạo đúng, nếu các phần tử bên trong chứa mutable field và đang bị thread khác sửa, những phép đọc ở mapper vẫn có thể có race/visibility issue.

```java
final class Score {
    int points;
}
```

Chia sẻ `Score` giữa các thread rồi thay đổi `points` không đồng bộ có thể làm kết quả `mapToInt(s -> s.points)` thiếu nhất quán, bất kể Collector có đúng.

**Ưu tiên snapshot bất biến hoặc các cơ chế đồng bộ rõ ràng**, thay vì coi `parallelStream()` là “giải pháp thread-safe cho toàn bộ object graph”.

## 25. Ví dụ Java 8 hoàn chỉnh: biến đổi thuần, gộp đúng luật

Bài toán: nhận nhiều phiên bản đơn hàng theo SKU. Ta muốn:

1. Chỉ giữ các dòng có `units > 1` và lấy danh sách SKU theo thứ tự nguồn.
2. Tính tổng đơn vị của **mọi bản ghi**, không có bộ đếm dùng chung.
3. Chọn bản ghi **mới nhất theo revision và event ID** cho mỗi SKU.
4. Xuất danh sách kết quả theo SKU tăng dần, không phụ thuộc thứ tự thread xử lý.

Lưu vào `ParallelStreamSafety.java`:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class ParallelStreamSafety {

    static final class Order {
        private final String sku;
        private final long units;
        private final long revision;
        private final String eventId;

        Order(String sku, long units, long revision, String eventId) {
            this.sku = java.util.Objects.requireNonNull(sku);
            this.eventId = java.util.Objects.requireNonNull(eventId);
            this.units = units;
            this.revision = revision;
        }

        String sku() { return sku; }
        long units() { return units; }
        long revision() { return revision; }
        String eventId() { return eventId; }
    }

    static final Comparator<Order> NEWEST =
        Comparator.comparingLong(Order::revision)
            .thenComparing(Order::eventId);

    static List<String> selectedSkus(List<Order> input) {
        return input.parallelStream()
            .filter(o -> o.units() > 1)
            .map(Order::sku)
            .collect(Collectors.toList());
    }

    static long totalUnits(List<Order> input) {
        return input.parallelStream()
            .mapToLong(Order::units)
            .sum();
    }

    static Map<String, Order> latestBySku(List<Order> input) {
        return input.parallelStream()
            .collect(Collectors.toMap(
                Order::sku,
                Function.identity(),
                BinaryOperator.maxBy(NEWEST)
            ));
    }

    static String report(Map<String, Order> latest) {
        return latest.values().stream()
            .sorted(Comparator.comparing(Order::sku))
            .map(o -> o.sku() + "=" + o.units())
            .collect(Collectors.joining(" | "));
    }

    public static void main(String[] args) {
        List<Order> input = Arrays.asList(
            new Order("P-01", 2, 2, "e2"),
            new Order("P-02", 3, 1, "e3"),
            new Order("P-01", 4, 3, "e5"),
            new Order("P-03", 1, 1, "e9")
        );

        List<String> selected = selectedSkus(input);
        long total = totalUnits(input);
        Map<String, Order> latest = latestBySku(input);

        System.out.println(selected);
        // [P-01, P-02, P-01]

        System.out.println(total);
        // 10

        System.out.println(report(latest));
        // P-01=4 | P-02=3 | P-03=1
    }
}
```

### Vì sao ví dụ này không cần shared accumulator?

- `Order` là dữ liệu bất biến theo cấu trúc field của ví dụ; các giá trị trong field cũng bất biến (`String`, `long`).
- `filter`, `map`, `mapToLong` và comparator chỉ đọc input.
- `selectedSkus` dùng Collector cho list kết quả; không `forEach` vào một list ở bên ngoài.
- `totalUnits` dùng phép tổng hợp số học, không tăng `counter` dùng chung.
- `latestBySku` sử dụng merge function theo comparator có quy tắc chọn đại diện rõ. Khi `revision` bằng nhau, so `eventId`; ví dụ giả định cặp `(revision, eventId)` tạo thứ tự đủ để chọn kết quả theo nghiệp vụ.
- `report` sắp kết quả theo SKU để **có thứ tự xuất ra rõ**, không dựa vào thứ tự duyệt của `HashMap` hay thread.

### Giới hạn cần nói thẳng

- Tổng `long` có thể tràn nếu dữ liệu quá lớn; `LongStream.sum()` không tự báo `ArithmeticException` khi tràn. Với nghiệp vụ tiền/giới hạn lớn, cần chính sách overflow hoặc kiểu số phù hợp.
- Nếu hai `Order` cùng SKU, revision và eventId nhưng khác `units`, comparator trả `0`, nên việc chọn đại diện có thể chưa xác định theo đúng nghiệp vụ. Cần quy tắc bổ sung hoặc coi dữ liệu ấy là lỗi.
- Chương trình không thay đổi nguồn trong lúc stream duyệt. Nếu nguồn hoặc các phần tử bị sửa đồng thời, phải dùng snapshot hay đồng bộ phù hợp.
- Không có cam kết rằng bản parallel **nhanh hơn** bản tuần tự. Đây là ví dụ **đúng ngữ nghĩa khi song song**, không phải benchmark hiệu năng.

## 26. Kiểm thử: không chỉ kiểm tra một lần chạy may mắn

Một kiểm thử tốt nên tập trung vào **hợp đồng đầu ra**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;

class ParallelStreamTests {
    static void demo() {
        List<ParallelStreamSafety.Order> orders =
            Arrays.asList(
                new ParallelStreamSafety.Order(
                    "P-01", 2, 1, "e1"
                ),
                new ParallelStreamSafety.Order(
                    "P-01", 4, 2, "e2"
                ),
                new ParallelStreamSafety.Order(
                    "P-02", 3, 1, "e3"
                )
            );

        List<String> skus =
            ParallelStreamSafety.selectedSkus(orders);

        if (!skus.equals(
                Arrays.asList("P-01", "P-01", "P-02")
            )) {
            throw new AssertionError("Encounter order");
        }

        long total =
            ParallelStreamSafety.totalUnits(orders);

        if (total != 9L) {
            throw new AssertionError("Total units");
        }

        Map<String, ParallelStreamSafety.Order> latest =
            ParallelStreamSafety.latestBySku(orders);

        if (latest.get("P-01").units() != 4L) {
            throw new AssertionError("Merge rule");
        }
    }
}
```

Với cùng `input`, hãy kiểm tra **pipeline tuần tự và song song** cho kết quả tương đương theo hợp đồng:

```java
List<Integer> source = Arrays.asList(1, 2, 3, 4);

List<Integer> sequential = source.stream()
    .map(n -> n * n)
    .collect(Collectors.toList());

List<Integer> parallel = source.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());

if (!sequential.equals(parallel)) {
    throw new AssertionError("Different results");
}
```

### Những trường hợp nên thêm

- Nguồn rỗng, một phần tử, nhiều phần tử.
- Tất cả phần tử cùng key.
- Không phần tử nào trùng key.
- Tie-breaker bằng nhau hoặc thiếu trường phân định.
- Nguồn ordered và unordered.
- Phép tính số lớn có nguy cơ overflow.
- Dữ liệu mutable bị sửa đồng thời (thiết kế để **phát hiện rủi ro**, không lấy exception làm oracle).
- Comparator sai luật hoặc merge function không kết hợp.
- Một pipeline dùng `limit`, `findAny`, `distinct` hay `sorted` có ràng buộc thứ tự.

**Không có chiến lược “chạy 1.000 lần là chứng minh không có data race”.** Data race có thể xuất hiện phụ thuộc lịch thực thi cực hiếm. Bên cạnh test, cần xem hợp đồng đồng bộ, non-interference và kiểu dữ liệu.

## 27. Những race ít lộ hơn: nguồn mutable và state ẩn trong closure

Kể cả không ghi kết quả vào list chung, một pipeline có thể vẫn đọc dữ liệu đang biến đổi:

```java
List<MutableOrder> orders = loadOrders();

// Một thread khác đang sửa MutableOrder.amount.
long total = orders.parallelStream()
    .mapToLong(MutableOrder::amount)
    .sum();
```

`MutableOrder` và `loadOrders()` là các thành phần giả định. Nếu field `amount` không được bảo vệ bằng cơ chế đồng bộ và có ghi đồng thời, kết quả có thể không nhất quán.

Một closure có thể giữ state:

```java
Map<String, Integer> counts = new HashMap<>();

// Không phù hợp:
users.parallelStream()
    .forEach(user -> counts.merge(user.role(), 1, Integer::sum));
```

`HashMap` không thread-safe. Dùng `ConcurrentHashMap` có thể bảo vệ từng thao tác `merge`, nhưng phải xét **ý nghĩa của kết quả**, quy tắc merge và trách nhiệm sở hữu map sau khi xử lý.

Một cách tổng hợp rõ hơn:

```java
Map<String, Long> countsByRole = users.parallelStream()
    .collect(Collectors.groupingBy(
        User::role,
        Collectors.counting()
    ));
```

Nếu phải dùng shared state, hãy **chủ động thiết kế cơ chế đồng bộ**, không để nó vô tình lọt vào callback của pipeline xử lý dữ liệu.

### `ConcurrentModificationException` không phải bảo đảm chẩn đoán

Sửa cấu trúc nguồn `ArrayList` trong khi stream duyệt có thể dẫn tới `ConcurrentModificationException` ở một số tình huống. Nhưng cơ chế fail-fast **không bảo đảm phát hiện mọi sửa đổi đồng thời**. Không có exception không chứng minh dữ liệu nhất quán.

## 28. Nguồn và phần tử bất biến giúp giảm phạm vi đồng bộ

Một cách tiếp cận FP là **xây snapshot trước khi xử lý**:

```java
List<Order> snapshot = new ArrayList<>(orders);

List<Long> amounts = snapshot.parallelStream()
    .map(Order::amountCents)
    .collect(Collectors.toList());
```

`Order` là một kiểu bất biến giả định có method `amountCents()` thuần.

Bản sao cấu trúc list giúp giảm rủi ro **collection nguồn bị caller sửa** thông qua list gốc sau khi sao chép, nhưng vẫn cần chú ý:

- `new ArrayList<>(orders)` chỉ sao chép **tham chiếu tới phần tử**, không sao chép sâu `Order`.
- Nếu `Order` mutable hoặc adapter còn sửa các object ấy, snapshot **chưa bất biến sâu**.
- Nếu `orders` đang bị sửa đồng thời trong chính lúc sao chép, việc tạo bản sao không tự bảo đảm snapshot nhất quán; cần phối hợp với writer hoặc nguồn cung cấp snapshot/transaction.
- `Collections.unmodifiableList(...)` ngăn sửa qua view, nhưng nếu giữ tham chiếu tới backing list mutable thì view vẫn có thể thấy thay đổi.

**Tư duy đúng:** tách thời điểm **thu thập dữ liệu từ môi trường** khỏi thời điểm **biến đổi một bộ giá trị ổn định**. Khi không thể tạo snapshot, phải thiết kế đồng bộ và semantic consistency ở ranh giới.

## 29. Side effect đối với I/O: `parallelStream` không phải executor tùy ý

Một tình huống hay gặp:

```java
List<User> users = ...;

users.parallelStream()
    .map(user -> remoteApi.loadProfile(user.id()))
    .collect(Collectors.toList());
```

`User`, `remoteApi` và `loadProfile` là những thành phần giả định. Code có thể chạy, nhưng đừng coi đây là chiến lược mặc định để gọi nhiều API mạng:

- I/O chặn có thể làm các worker bị kẹt, ảnh hưởng tài nguyên xử lý khác.
- Số lượng tác vụ đồng thời có thể không phù hợp giới hạn rate limit hoặc connection pool.
- Xử lý timeout, retry, cancellation, circuit breaker và backpressure không hiện rõ.
- Một lời gọi thất bại có thể khiến terminal operation thất bại, nhưng các request khác đã bắt đầu **không mặc định được rollback**.
- Thứ tự trả về hay ghi log có thể khác thứ tự input.
- `parallelStream` không cho ứng dụng một hợp đồng rõ để điều khiển mọi chi tiết scheduling/executor qua bản thân API Stream.

Với I/O mạng lớn, thường nên xem xét **executor được cấu hình, `CompletableFuture` hoặc thư viện xử lý bất đồng bộ** có giới hạn concurrency, timeout và chính sách lỗi phù hợp. Cần chọn giải pháp theo mục tiêu, không chỉ theo từ khóa `parallel`.

### Batch thay vì N request

Nếu API/DB có bulk endpoint, một phương án tốt có thể là:

```text
Đọc danh sách ID
    -> gọi một batch API ở boundary
    -> tạo dữ liệu snapshot
    -> dùng hàm thuần để lọc, map, gom nhóm
```

Điều này có thể giảm số round-trip và làm giao dịch/quan sát rõ hơn, dù hiệu quả thực tế phải được đo.

## 30. Lỗi và cancellation trong pipeline có tác dụng phụ

Một exception trong callback:

```java
values.parallelStream()
    .map(value -> mayThrow(value))
    .collect(Collectors.toList());
```

có thể khiến terminal operation thất bại. Nhưng **không được mặc định rằng mọi callback khác chưa kịp chạy**, hoặc side effect đã xảy ra sẽ được hoàn tác.

Ví dụ:

```java
orders.parallelStream()
    .forEach(order -> paymentGateway.charge(order));
```

Nếu một lệnh thu tiền thất bại, các lệnh khác có thể đã hoàn tất. Không có transaction toàn hệ thống hay rollback được Stream tự cung cấp.

### Hướng thiết kế an toàn hơn

- Để core tính **dữ liệu command** hoặc quyết định thuần.
- Boundary quyết định cách **thực thi command**.
- Xác định chính sách **partial failure**, retry và idempotency.
- Giới hạn độ song song theo tài nguyên thật.
- Ghi log/metrics với correlation ID rõ, tránh dựa vào thứ tự thread.
- Nếu nghiệp vụ yêu cầu “tất cả hoặc không gì”, cần transaction/compensation ở tầng thực thi phù hợp, không dựa vào `forEach`.

**Không dùng Stream API như công cụ quản lý giao dịch phân tán.** Nó là abstraction xử lý dữ liệu, không phải trình điều phối nghiệp vụ có bảo đảm exactly-once.

## 31. Hiệu năng: khi nào parallel đáng dùng?

Việc chuyển `.stream()` sang `.parallelStream()` **không bảo đảm** nhanh hơn. Tốc độ phụ thuộc:

1. Kích thước nguồn: quá ít phần tử có thể không bù được overhead.
2. Khả năng phân chia nguồn (*splitting*): mảng và `ArrayList` thường thuận lợi; nguồn khó chia có thể kém.
3. Độ nặng phép tính: việc `n -> n + 1` thường quá nhẹ để bù overhead trên dữ liệu nhỏ.
4. Số lõi và tải hệ thống.
5. Chi phí cấp phát, boxing/unboxing, bộ nhớ cache, băng thông bộ nhớ.
6. Những thao tác có trạng thái như `sorted`, `distinct`, ordered `limit`.
7. Chi phí tạo/gộp accumulator.
8. Cạnh tranh khóa hoặc concurrent map.
9. Các callback đọc I/O hoặc phụ thuộc tài nguyên bị giới hạn.
10. Cách đo: JIT warm-up, dữ liệu thực, phân bổ heap và môi trường.

Ví dụ so sánh ở mức thiết kế:

| Workload | Chế độ nên thử trước | Lý do |
| --- | --- | --- |
| Vài trăm số nguyên, phép cộng đơn giản | Tuần tự | Overhead song song có thể lớn hơn công việc |
| Mảng lớn với phép CPU nặng, độc lập | Đo cả hai | Có tiềm năng chia việc |
| Tính tổng trên stream với stateful counter dùng chung | Thiết kế lại | Phải bỏ shared update trước khi benchmark |
| Nhiều request mạng cần timeout/rate limit | Executor/bất đồng bộ có kiểm soát | Stream không phải bộ điều phối I/O toàn diện |
| Pipeline phải giữ encounter order và sort toàn cục | Đo thận trọng | Barrier, buffering, merge có thể đắt |

**Cách đo tốt:** dùng benchmark đúng cách (ví dụ JMH trong một bước QA/performance riêng) và đo cả **throughput, latency, allocation, GC**, không chỉ một lần chạy `System.nanoTime()`.

Không suy từ tên `Concurrent`/`parallel` rằng throughput luôn tăng. Đôi khi xử lý tuần tự là lựa chọn **dễ hiểu và nhanh hơn**.

## 32. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`parallelStream()` tự làm mọi collection thread-safe.” | Không; shared `ArrayList`/`HashMap` vẫn có race nếu ghi đồng thời. |
| “Lambda trong `map` luôn thuần.” | Không; callback có thể sửa trạng thái hoặc gọi I/O. |
| “`map` stateless nghĩa callback không có state.” | Phân loại thao tác khác với hành vi thực tế của callback. |
| “`final` làm mọi object an toàn luồng.” | `final` không biến field/object mutable thành immutable sâu. |
| “Chạy đúng vài lần chứng minh không có data race.” | Không; lịch thread có thể che lỗi trong thử nghiệm. |
| “`counter++` là một phép nguyên tử.” | Không; đọc, tính, ghi có thể xen kẽ. |
| “`volatile int` làm `++` nguyên tử.” | Không; volatile chủ yếu về visibility/ordering theo JMM. |
| “Đổi `++` sang `AtomicInteger` là xong toàn bộ bài toán.” | Atomic update không xử lý mọi compound invariant và ngữ nghĩa side effect. |
| “`synchronizedList` bảo đảm thứ tự đầu vào.” | Nó đồng bộ thao tác; thứ tự gọi giữa các thread vẫn không xác định. |
| “`collect(toList())` sai trong parallel vì ArrayList không thread-safe.” | Collector không-concurrent có thể dùng accumulator riêng và combiner hợp lệ. |
| “Supplier trả cùng list để tiết kiệm bộ nhớ.” | Phá tính độc lập của accumulator, có thể gây race và double merge. |
| “Collector dùng được trong parallel thì phải có `CONCURRENT`.” | Không; không-concurrent collector vẫn dùng song song qua các container riêng. |
| “`CONCURRENT` có nghĩa luôn nhanh hơn.” | Phụ thuộc tranh chấp khóa và workload, không có bảo đảm. |
| “`groupingByConcurrent` giữ thứ tự phần tử như nguồn.” | Collector này unordered, không bảo đảm encounter order trong nhóm. |
| “`toConcurrentMap` luôn giữ bản đầu theo source.” | Không; merge và order cần hợp đồng riêng. |
| “`reduce` có thể sửa một `ArrayList` identity chung.” | Sai mô hình reduction; dùng `collect`. |
| “Phép trừ là phép gộp tốt cho parallel reduction.” | Không có associativity/identity thích hợp. |
| “Dùng ConcurrentHashMap trong `distinctByKey` bảo đảm first encounter.” | Thread-safe cho set không bảo đảm đại diện theo encounter order. |
| “`forEachOrdered` ép mọi xử lý chạy trên một thread cố định.” | Nó bảo đảm thứ tự hành động theo encounter order, không cam kết thread ID. |
| “`peek` phù hợp để ghi audit bắt buộc.” | Không; callback có thể bị bỏ qua do laziness/optimization. |
| “Stream trả về kết quả là mọi side effect trước đó đều đúng.” | Non-interference, đồng bộ và tính toàn vẹn side effect là nghĩa vụ riêng. |
| “Parallel nhanh hơn trên mọi nguồn.” | Overhead, stateful operation, I/O và tranh chấp có thể làm chậm. |
| “Một callback lỗi thì mọi thao tác ngoài đã rollback.” | Không; Stream không cung cấp transaction hay exactly-once. |

## 33. Bài tập và lời giải

### Bài 1. Tìm lỗi trong shared `ArrayList`

```java
List<Integer> out = new ArrayList<>();

IntStream.range(0, 1_000)
    .parallel()
    .forEach(out::add);
```

**Đáp án:** Nhiều thread cùng gọi `ArrayList.add` không đồng bộ; kết quả có thể thiếu/sai. Dùng:

```java
List<Integer> out = IntStream.range(0, 1_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
```

### Bài 2. Tại sao `AtomicInteger` khác `int++`?

Một `AtomicInteger` dùng `incrementAndGet` được tăng 10.000 lần trong một pipeline song song hoàn tất.

**Đáp án:** Phép tăng nguyên tử giúp không mất cập nhật. Nhưng callback vẫn có side effect, và nếu chỉ đếm phần tử thì `.count()` rõ nghĩa hơn.

### Bài 3. `volatile` có đủ không?

```java
volatile int count;
```

Hai thread cùng gọi `count++`.

**Đáp án:** Không; `volatile` không gộp read-modify-write thành thao tác nguyên tử. Dùng `AtomicInteger.incrementAndGet` hoặc phép tổng hợp dữ liệu `count()` tùy mục tiêu.

### Bài 4. `reduce` sai luật

```java
numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Đáp án:** Phép trừ không kết hợp; `0` cũng không là identity hai phía. Kết quả không có ngữ nghĩa reduction song song ổn định như cộng. Chọn phép toán có luật hoặc thuật toán tuần tự có định nghĩa thứ tự rõ.

### Bài 5. Supplier chung

```java
List<String> shared = new ArrayList<>();

stream.parallel().collect(
    Collectors.toCollection(() -> shared)
);
```

**Đáp án:** Supplier luôn trả cùng accumulator, phá yêu cầu độc lập; có thể tạo race và combiner tự gộp một object vào chính nó. Dùng `ArrayList::new`.

### Bài 6. Cấu trúc thread-safe bảo đảm kết quả có thứ tự không?

```java
List<Integer> out =
    new CopyOnWriteArrayList<>();

values.parallelStream().forEach(out::add);
```

**Đáp án:** Không; add thread-safe nhưng thứ tự thêm phụ thuộc scheduling. Muốn List giữ encounter order, dùng `collect(toList())` trên ordered stream.

### Bài 7. Khác `forEach` và `forEachOrdered`

Trên `IntStream.range(0, 4).parallel()`, phương thức nào bảo đảm in theo `0,1,2,3`?

**Đáp án:** `forEachOrdered` trên Stream có encounter order. `forEach` không có bảo đảm này. Cả hai không tự làm action thuần hay bảo đảm thread cụ thể.

### Bài 8. Tính tổng đơn vị không dùng biến chung

```java
List<Order> orders = ...;
```

Có `Order::units` trả `long`. Viết phép tổng.

**Đáp án:**

```java
long total = orders.parallelStream()
    .mapToLong(Order::units)
    .sum();
```

Nếu có nguy cơ vượt miền `long`, thiết kế chính sách xử lý tràn hoặc kiểu số lớn hơn.

### Bài 9. Chọn record phiên bản mới nhất

Có nhiều `Order` cùng SKU. Vì sao `distinct()` theo SKU tự viết bằng `HashSet` không chọn chắc bản mới nhất?

**Đáp án:** `distinct` chỉ nói về quan hệ trùng, không cung cấp chính sách chọn max version. Dùng `toMap(Order::sku, identity(), BinaryOperator.maxBy(comparator))` với comparator có tie-breaker rõ.

### Bài 10. `groupingByConcurrent` có bảo đảm thứ tự list trong nhóm?

**Đáp án:** Không; collector unordered và có thể tích lũy đồng thời. Nếu thứ tự phần tử trong từng nhóm là yêu cầu, cân nhắc `groupingBy` trên ordered stream hoặc thiết kế bước sắp xếp riêng.

### Bài 11. Callback `peek` ghi audit có được không?

**Đáp án:** Không nên. `peek` có thể không chạy khi không có terminal hoặc bị tối ưu bỏ qua ở một số pipeline. Audit là hành động nghiệp vụ cần hợp đồng riêng ở boundary.

### Bài 12. Khi nào `.unordered()` phù hợp?

Một pipeline chỉ cần tập SKU duy nhất, không quan tâm đại diện đầu và thứ tự.

**Đáp án:** Có thể xem xét `.unordered().distinct()` trên parallel stream nếu thực sự không quan tâm encounter order; vẫn cần đo hiệu năng, không bảo đảm nhanh hơn.

### Bài 13. Nguồn mutable

Tạo bản sao `new ArrayList<>(orders)` có tự làm mỗi `Order` immutable không?

**Đáp án:** Không; đó là bản sao nông của cấu trúc list. Cần `Order` bất biến hoặc snapshot từng phần tử, và phải bảo đảm nguồn không bị sửa đồng thời trong lúc tạo snapshot.

### Bài 14. Lỗi một tác vụ thanh toán

Một `forEach` song song gửi bốn lệnh thanh toán. Lệnh thứ ba ném exception. Ba lệnh còn lại chắc chắn bị rollback?

**Đáp án:** Không. Một số lệnh có thể đã thực hiện. Cần thiết kế idempotency, ghi trạng thái, cơ chế retry/compensation và chính sách partial failure.

### Bài 15. Có nên dùng `parallelStream` để gọi hàng nghìn API mạng?

**Đáp án:** Không phải lựa chọn mặc định. Cần giới hạn concurrency, timeout, rate limit, retry và backpressure; thường dùng executor/bất đồng bộ có kiểm soát hoặc batch API, tùy kiến trúc.

### Bài 16. Tìm lỗi của predicate stateful

```java
Set<String> seen = new HashSet<>();

List<User> unique = users.parallelStream()
    .filter(user -> seen.add(user.id()))
    .collect(Collectors.toList());
```

**Đáp án:** `HashSet` được cập nhật đồng thời không an toàn; callback `filter` còn stateful. Dùng `map(User::id).distinct()` nếu chỉ cần ID, hoặc `toMap` với merge policy phù hợp nếu cần giữ record.

## 34. Checklist khi viết pipeline đồng thời/song song

1. **Mục tiêu là biến đổi dữ liệu hay thực hiện side effect?** Nếu cần I/O, có boundary điều phối riêng không?
2. **Nguồn có ổn định không?** Collection hoặc phần tử có bị sửa trong khi duyệt không?
3. **Callback có phụ thuộc state ngoài không?** Closure capture list, map, counter, cache hoặc clock?
4. **Có thao tác nào cập nhật cùng object không?** Nếu có, vì sao không dùng reduction/collector?
5. **Đang dùng `forEach` để collect?** Có thể chuyển sang `collect(toList/toSet/toMap)` không?
6. **Supplier có tạo accumulator mới và rỗng?** Hay dùng chung một object?
7. **Combiner có gộp đủ dữ liệu và đúng luật không?** Có thể mất hoặc nhân đôi phần tử?
8. **Phép reduce có associative và identity không?** Có dùng phép trừ, floating-point hoặc mutable identity không?
9. **Collector có được khai báo `CONCURRENT` đúng không?** Bộ chứa có chịu được concurrent accumulation trên cùng instance?
10. **Cần giữ encounter order không?** `unordered`, `forEach`, `groupingByConcurrent` có phá yêu cầu không?
11. **Thread safety có bị nhầm với kết quả deterministic không?** Một list đồng bộ vẫn có thứ tự thêm bất định.
12. **Merge function có tie-breaker ổn định không?** Khi trùng key, có biết chọn record nào không?
13. **Có stateful operation trong pipeline không?** `sorted`, `distinct`, `limit` có tạo buffering/barrier không?
14. **Có dùng `peek` cho nghiệp vụ không?** Chuyển audit/notification sang boundary với chính sách rõ.
15. **Có race về visibility/happens-before không?** `volatile` và atomicity có được phân biệt đúng?
16. **Compound invariant có được bảo vệ không?** `check-then-act` cần atomic update/transaction phù hợp.
17. **Có exception/partial failure không?** Đã quyết định retry, idempotency và compensation?
18. **I/O có giới hạn concurrency không?** API, DB pool, rate limit và timeout được kiểm soát?
19. **Tốc độ đã được đo chưa?** Có warm-up, dữ liệu đại diện, throughput/latency/allocation?
20. **Đã test tuần tự và song song theo cùng hợp đồng chưa?** Có kiểm tra thứ tự, uniqueness, số lượng, lỗi và trường hợp biên?
21. **Có dùng immutable snapshot khi hợp lý không?** Có kiểm soát tính mới và quá trình sao chép?
22. **Phần logic nào có thể tách thành hàm thuần?** Giảm bề mặt cần khóa và đồng bộ.
23. **Những giả định nào phụ thuộc JDK/implementation?** Tránh suy thread count, kiểu List cụ thể, thứ tự callback.
24. **Đang tối ưu đúng vấn đề chưa?** Parallelism là một lựa chọn thực thi, không thay thế thiết kế dữ liệu và tính đúng.

**Kết luận:** Lỗi đua tranh trong Stream pipeline thường xuất hiện khi người viết **đưa mutable shared state vào callback** hoặc dùng một accumulator chung thay vì để phép giảm/collector quản lý trạng thái. Tư duy lập trình hàm — đầu vào bất biến, callback thuần, kết hợp theo luật đại số — giúp giảm các điểm phải đồng bộ và khiến kết quả có thể suy luận độc lập với lịch thread. Nhưng **thread-safe không có nghĩa ordered, concurrent không có nghĩa nhanh hơn, và `parallelStream` không phải trình điều phối giao dịch hay I/O**. Hãy chọn `reduce`, `collect`, concurrent collection, lock hoặc application service theo **hợp đồng thực tế**, kiểm thử đúng tính chất và chỉ tối ưu song song sau khi đã xác nhận tính đúng.
