# Phân biệt phép toán có trạng thái với không trạng thái

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một hệ thống nhận hàng triệu giao dịch, cần chuẩn hóa khu vực, chỉ chọn giao dịch `PAID`, loại bản ghi trùng, sắp xếp theo số tiền rồi lấy ba giao dịch lớn nhất. Pipeline trông rất tự nhiên:

```java
List<Event> top3 = events.stream()
    .map(this::normalize)
    .filter(this::isPaid)
    .distinct()
    .sorted(byAmountDescending)
    .limit(3)
    .toList();
```

Mỗi lời gọi đều thuộc Stream API, nhưng chúng **không có cùng đặc tính**. `map` và `filter` thường xử lý một phần tử mà không cần biết các phần tử khác. `distinct` cần nhận ra phần tử đã gặp trước đó; `sorted` phải xét các phần tử thuộc phạm vi sắp xếp trước khi quyết định thứ tự; `limit` phải biết đã chọn bao nhiêu phần tử theo thứ tự cần tuân thủ. Sự khác biệt ảnh hưởng đến tính *lazy*, khả năng chia việc song song, độ trễ, bộ nhớ và ý nghĩa đầu ra.

Có một sự nhầm lẫn khác nguy hiểm không kém: một `filter` là phép toán trung gian **không trạng thái** theo phân loại API, nhưng người viết có thể lén đưa `HashSet` hoặc biến đếm mutable từ bên ngoài vào predicate. Khi đó **hàm truyền vào có trạng thái**, dù tên phép toán vẫn là `filter`; nếu chạy `parallelStream`, tái sử dụng lambda hoặc replay dữ liệu, kết quả rất dễ không xác định.

Bài học tập trung trả lời:

- **Stateless intermediate operation** là gì và những lời gọi nào thuộc nhóm đó?
- **Stateful intermediate operation** cần ghi nhớ điều gì giữa các phần tử và tại sao đôi khi đắt hơn?
- **Stateful behavioral parameter** khác gì với một phép toán trung gian được thiết kế có trạng thái?
- Trạng thái của `Collector`, keyed/window state và trạng thái bền qua checkpoint có giống trạng thái bên trong `distinct`/`sorted` không?
- Khi nào có thể chạy song song, chuyển sang batch/streaming phân tán hoặc tối ưu top-K mà vẫn giữ kết quả đúng?

**Nguyên tắc cốt lõi:** phân loại theo **hợp đồng phép toán** và **sự phụ thuộc giữa các phần tử**, không theo việc code có biến cục bộ hay không. Một phép toán có trạng thái không nhất thiết sai hoặc luôn tốn O(N) bộ nhớ; một phép toán không trạng thái cũng không tự bảo đảm thread-safety nếu lambda mà ta cung cấp có side effect.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả source, intermediate operations, terminal operation, tính lazy và đặc tính single-use của Java Stream.
2. Phân biệt `map`, `filter`, `flatMap`, `mapMulti`, `peek` (stateless intermediate operations) với `distinct`, `sorted`, `limit`, `skip`, `takeWhile` và `dropWhile` (stateful intermediate operations).
3. Giải thích `sorted`/`distinct` có thể cần quan sát phần tử trước đó, trong khi `limit`/`skip` có thể cần chỉ số hoặc tiến độ của prefix — *stateful không đồng nghĩa giữ toàn bộ N phần tử*.
4. Phân biệt *stateful operation* với *stateful lambda*, đặc biệt các predicate chứa `HashSet`, counter, cache hoặc cập nhật biến chia sẻ.
5. Giải thích encounter order, ordered/unordered streams, `findFirst`/`findAny` và ảnh hưởng tới `limit`, `skip`, `takeWhile`, `dropWhile` khi chạy song song.
6. Phân tích độ phức tạp thời gian/bộ nhớ, các ranh giới blocking, short-circuiting và hiệu quả sắp xếp rồi lấy top-K.
7. Viết ví dụ Java 17 chạy độc lập, dùng `record`, `BigDecimal`, `distinct`, `sorted`, `limit`, `takeWhile`/`dropWhile`, `groupingBy` và đối soát kết quả.
8. Thiết kế phép khử trùng lặp theo **business ID** đúng, không dùng `filter(e -> sharedSet.add(e.id()))` làm mẹo thiếu an toàn.
9. Biết khi nào một `Collector` có state được quản lý hợp lệ và khi nào state phải được checkpoint để dùng cho streaming/distributed processing.
10. Kiểm thử kết quả, thứ tự, replay, parallel execution, cardinality và backpressure bằng dữ liệu có chủ đích.

## 2. Stream pipeline thực hiện điều gì?

Java Stream mô tả **một luồng thao tác trên các phần tử**, không phải một collection lưu tất cả kết quả ở mỗi stage.

Một pipeline gồm:

```text
source
  → intermediate operation 1
  → intermediate operation 2
  → ...
  → terminal operation
```

Ví dụ:

```java
List<String> regions = List.of(" hcm ", "HN", "HCM", "DN");

List<String> result = regions.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter(s -> !s.equals("DN"))
    .distinct()
    .toList();
```

Kết quả theo encounter order của `List`: `["HCM", "HN"]`. `map` chuẩn hóa từng chuỗi; `filter` xét từng chuỗi; `distinct` giữ lại một đại diện cho mỗi giá trị bằng nhau; `toList` là terminal operation tạo danh sách kết quả.

Các phép trung gian **lazy**: chỉ định pipeline chưa tự xử lý dữ liệu.

```java
Stream<String> pipeline = regions.stream()
    .map(String::strip)
    .filter(s -> !s.isBlank());

// Ở đây chưa có terminal operation; pipeline chưa được
// yêu cầu duyệt phần tử để tạo kết quả.
List<String> values = pipeline.toList();
```

Một `Stream` thường chỉ được tiêu thụ **một lần**. Không nên cố gọi `count()` rồi `toList()` trên cùng stream:

```java
Stream<String> stream = regions.stream();
long n = stream.count();
// stream.toList(); // Lỗi: stream đã được tiêu thụ.
```

Muốn thực hiện hai terminal operations, tạo hai pipeline mới từ source có thể đọc lại, hoặc materialize kết quả một lần rồi sử dụng collection đó theo mục đích.

### Stream không phải hệ thống event streaming phân tán

Java `Stream<T>` là API xử lý phần tử trong một chương trình Java. Nó không tự cung cấp:

- Broker/source offset, watermark và event-time window.
- Checkpoint bền và exactly-once end-to-end.
- Scale-out nhiều máy, network shuffle, owner fencing.
- Tự động backpressure qua HTTP/broker/sink.
- State store tồn tại sau process crash.

Một Java Stream có thể được dùng **bên trong** batch worker hoặc một operator streaming, nhưng trạng thái của các intermediate operations là một khái niệm khác với trạng thái xuyên các micro-batch/window trong engine phân tán.

## 3. Ba tầng “trạng thái” thường bị trộn lẫn

| Tầng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **State của intermediate operation** | `distinct` nhớ giá trị đã gặp; `sorted` giữ dữ liệu để sort; `limit` theo dõi số đã lấy | Phần của **hợp đồng phép toán** khi tiêu thụ một stream |
| **State trong behavioral parameter** | Lambda `x -> seen.add(x.id())`; counter `i++`; mapper cập nhật map bên ngoài | Do **người lập trình tự đưa vào** predicate/mapper; có thể vi phạm stateless/non-interference |
| **State của terminal reduction/collector** | `groupingBy` dùng map accumulator, `collect` dùng supplier/accumulator/combiner | Trạng thái được **cơ chế reduction quản lý**; phải tuân thủ collector contract |
| **State của pipeline ứng dụng** | Dedup IDs, keyed-window accumulator, offset, checkpoint, retry ledger | Trạng thái nghiệp vụ có phạm vi **nhiều record, batch hoặc lần chạy**, cần ownership/durability |
| **External side effect** | Gửi email, update DB, ghi audit, gọi webhook | Một tác động ngoài stream; không phải trạng thái cần thiết để tính phép `map`/`filter` |

Một `filter` có thể có **trạng thái sai cách** trong lambda nhưng vẫn được gọi là *stateless intermediate operation* theo phân loại của Stream API. Ngược lại, `distinct` là một *stateful intermediate operation* được JDK thiết kế và quản lý hợp lệ — dùng nó không đồng nghĩa vi phạm quy tắc lập trình hàm.

**Hỏi đúng:** phép toán có cần quan sát/tích lũy thông tin về phần tử khác để xác định output không, hay chỉ hàm người dùng đang tùy tiện đọc/ghi một biến chia sẻ?

## 4. Phép toán trung gian không trạng thái là gì?

Một intermediate operation **stateless** là phép toán mà việc xử lý phần tử không phụ thuộc vào những phần tử đã được xử lý trước đó theo logic của phép toán. Với behavioral parameter thuần và không trạng thái, các phần tử có thể được biến đổi/lọc độc lập.

### `map`: biến đổi từng phần tử

```java
List<String> canonical = List.of(" hcm ", " hn ").stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
// ["HCM", "HN"]
```

Kết quả của một phần tử chỉ phụ thuộc vào giá trị phần tử đó và rule chuẩn hóa. Nếu rule/predicate sử dụng configuration bất biến, việc xử lý độc lập vẫn phù hợp. Nếu mapper sửa một counter toàn cục hoặc gọi remote I/O, behavior không còn thuần và có thể không ổn định khi parallel/retry.

### `filter`: xét từng phần tử bằng predicate

```java
List<Integer> even = List.of(1, 2, 3, 4, 5, 6)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();
// [2, 4, 6]
```

Predicate chỉ nhận `n` và xét `n % 2`. Nó không phải nhớ đã thấy bao nhiêu số chẵn. Do đó `filter` thuộc nhóm stateless, dù terminal operation có thể materialize một danh sách kết quả.

### `flatMap`: mỗi phần tử thành 0..n phần tử

```java
List<List<String>> batches = List.of(
    List.of("a", "b"),
    List.of("c")
);

List<String> flat = batches.stream()
    .flatMap(List::stream)
    .toList();
// ["a", "b", "c"]
```

`flatMap` là stateless intermediate operation trong phân loại Stream API: logic flatten của mỗi danh sách không cần một tập các danh sách đã đi qua. Tuy nhiên **cardinality thay đổi**: N input có thể tạo E output lớn hơn nhiều. Vì vậy một operation stateless không mặc nhiên rẻ về tổng công việc hoặc bộ nhớ đầu ra.

Tương tự, `mapMulti` (Java 16+) có thể phát 0..n output qua consumer cho từng input; nó không tự dedup hay bảo toàn quan hệ 1:1.

### `peek`: quan sát, không phải nơi đặt side effect quan trọng

```java
List<Integer> squared = List.of(1, 2, 3).stream()
    .map(n -> n * n)
    .peek(n -> debugLog(n)) // Chỉ minh họa, debugLog tự định nghĩa.
    .toList();
```

`peek` là intermediate operation không trạng thái theo API, nhưng action được cung cấp **có side effect**. JDK có thể tối ưu pipeline; action không được bảo đảm chạy cho mọi phần tử nếu không cần thực thi pipeline hoặc short-circuit bỏ qua phần tử. Không dùng `peek` để ghi thanh toán, audit bắt buộc hoặc tăng counter cần đối soát.

**Tổng kết:** tính không trạng thái thuộc **bản chất thao tác stream**, còn side effect và external state của lambda là trách nhiệm người lập trình.

## 5. Phép toán trung gian có trạng thái là gì?

Một intermediate operation **stateful** cần phụ thuộc vào những phần tử khác hoặc vị trí trong một prefix để tạo output đúng theo hợp đồng.

| Operation | Trạng thái/phụ thuộc cốt lõi | Nhận xét |
| --- | --- | --- |
| `distinct()` | Theo dõi các giá trị `equals` đã gặp hoặc đồng bộ các phân vùng | Có thể cần bộ nhớ theo số giá trị duy nhất |
| `sorted()`, `sorted(comparator)` | Biết tập các phần tử cần sắp xếp để xác định thứ tự | Thường phải đọc toàn bộ nguồn hữu hạn trước khi phát kết quả đầu tiên |
| `limit(n)` | Theo dõi đã chọn bao nhiêu phần tử, nhất là encounter order | Stateful **và short-circuiting**; không nhất thiết phải giữ N phần tử |
| `skip(n)` | Theo dõi số phần tử bị bỏ theo prefix | Stateful; với ordered parallel có thể tốn chi phí phối hợp |
| `takeWhile(predicate)` | Xác định prefix liên tiếp còn thỏa predicate | Stateful và short-circuiting trên ordered stream |
| `dropWhile(predicate)` | Bỏ prefix thỏa predicate rồi giữ phần còn lại | Stateful; sau ranh giới prefix không tương đương filter |
| `distinct/sorted` sau `flatMap` | Phải xét **phần tử sau fan-out** | State phụ thuộc cardinality đầu ra của flatMap |

**Stateful không đồng nghĩa O(N) bộ nhớ.** `limit(3)` có thể chỉ cần đếm số phần tử và kết thúc sớm; `distinct()` trên D giá trị duy nhất có thể cần state O(D), còn `sorted()` trên nguồn hữu hạn có thể cần O(N) memory/buffer trong triển khai thông thường.

### Vì sao lại dùng từ “có trạng thái”?

Một số phép không thể quyết định output của một phần tử chỉ dựa vào nó:

- Để biết một số 42 có phải bản thứ hai bị trùng không, `distinct` cần biết đã gặp 42 chưa.
- Để biết 100 có thuộc ba số nhỏ nhất không, `sorted` cần so với những số khác.
- Để biết phần tử có nằm trong 3 phần tử **đầu tiên** không, `limit` cần xác định vị trí encounter.
- Để biết một bản ghi thuộc đoạn “từ đầu đến khi gặp điều kiện chặn” không, `takeWhile` cần biết prefix trước đó.

Đây là **state được API quản lý**. Nó khác một mapper chủ động sửa dữ liệu global trong mỗi lần gọi.

## 6. `distinct`: trạng thái nhận diện phần tử trùng

```java
List<String> names = List.of(
    "HCM", "HN", "HCM", "DN", "HN"
);

List<String> unique = names.stream()
    .distinct()
    .toList();
// ["HCM", "HN", "DN"]
```

Với stream **có encounter order**, `distinct()` giữ phần tử xuất hiện đầu tiên trong các phần tử được coi là bằng nhau. Với stream **không có encounter order**, không có bảo đảm chọn “bản đầu tiên” nào.

### `equals`/`hashCode` quyết định duplicate

`distinct()` dùng equality của kiểu phần tử (đối tượng dùng `equals`). Với Java `record`, `equals` xét các component. Hai giao dịch có cùng `eventId` nhưng khác `amount` có thể **không bằng nhau** và cả hai cùng vượt `distinct()`.

```java
record Payment(String eventId, BigDecimal amount) {}

Payment oldVersion =
    new Payment("e42", new BigDecimal("100.00"));
Payment newVersion =
    new Payment("e42", new BigDecimal("120.00"));

long n = Stream.of(oldVersion, newVersion)
    .distinct()
    .count();
// n = 2; cùng eventId KHÔNG làm hai record bằng nhau.
```

Nếu nghiệp vụ yêu cầu duy nhất theo `(tenantId,eventId,revision)` hoặc chọn revision mới nhất, phải xây policy riêng với `toMap`, resolver hoặc một keyed state store. `distinct` trên toàn object không thay thế **business dedup**.

### Bộ nhớ và nguồn vô hạn

Với N input và D giá trị khác nhau, `distinct` trên stream tuần tự hữu hạn thường có nhu cầu lưu lịch sử equality cỡ O(D). Nếu D tăng theo thời gian, pipeline dùng `distinct()` trên một stream lý thuyết không giới hạn có thể giữ state ngày càng lớn.

Với stream sự kiện liên tục, cần **dedup window/TTL, event ID, retention horizon và checkpoint** theo hợp đồng. Java Stream không tự dọn state theo event time.

### Distinct và dữ liệu phân tán

Local `distinct()` trong từng worker không đủ nếu cùng logical event xuất hiện trên hai partition. Global dedup cần đưa tất cả đóng góp theo cùng identity về một nơi có quyền phân giải, hoặc dùng durable/idempotent state có phạm vi tương ứng. Không gọi local duplicate suppression là exactly-once end-to-end.

## 7. `sorted`: ranh giới sắp xếp phụ thuộc toàn tập

```java
List<Integer> sorted = List.of(7, 2, 9, 1, 5).stream()
    .sorted()
    .toList();
// [1, 2, 5, 7, 9]
```

Để biết phần tử nhỏ nhất, operator thường phải đọc các phần tử phía sau; phần tử 1 có thể xuất hiện tận cuối nguồn. Do đó `sorted` khác `map` hoặc `filter` vốn có thể phát output ngay khi một input được xử lý.

Với N phần tử, sort thông thường cần O(N log N) thời gian và có thể cần O(N) bộ nhớ/buffer (chi tiết tùy implementation, nguồn và primitive/reference stream). `sorted` không phải công cụ thích hợp để tự chạy trên một nguồn vô hạn mà yêu cầu phát danh sách đã sắp xếp toàn cục.

### Comparator cần là một thứ tự đúng và ổn định

```java
Comparator<Payment> order =
    Comparator.comparing(Payment::amount)
        .reversed()
        .thenComparing(Payment::eventId);
```

Comparator nên nhất quán, có tính bắc cầu và không phụ thuộc trạng thái mutable. Nếu comparator đọc giá trị thay đổi giữa các lần so, thuật toán sắp xếp có thể tạo kết quả sai hoặc ném lỗi.

Dùng `thenComparing` để có tie-break xác định khi số tiền bằng nhau. Điều này hỗ trợ xuất báo cáo tái lập, nhưng chỉ đúng nếu các khóa so sánh thực sự mang nghĩa nghiệp vụ.

### `sorted` có luôn tốn O(N) bộ nhớ?

Không nên tuyên bố tuyệt đối cho mọi pipeline và mọi triển khai. JDK có tối ưu cho một số nguồn/dạng stream; nhưng về mặt thiết kế, phải lập ngân sách cho trường hợp tổng quát: một stream không biết trước thứ tự cần quan sát tập các phần tử trước khi xác định đầu ra đã sort. Với N rất lớn, nên xem xét external sort, sort theo chunk rồi merge hoặc index có thứ tự.

### `sorted().limit(3)` vẫn thường phải đọc hết đầu vào

```java
List<Payment> biggest = payments.stream()
    .sorted(order)
    .limit(3)
    .toList();
```

Dù chỉ lấy ba record, `sorted` phải biết có record lớn hơn ở cuối stream không. **Short-circuit của `limit` ở phía sau không cho phép tùy tiện bỏ các phần tử cần thiết cho việc xếp hạng.** Với N lớn và chỉ cần top-T, dùng bounded heap O(N log T) thời gian và O(T) bộ nhớ có thể phù hợp hơn, nếu semantics về tie/duplicates được giữ đúng.

## 8. `limit` và `skip`: có trạng thái nhưng có thể rất nhẹ

```java
List<Integer> first3 = List.of(10, 20, 30, 40, 50)
    .stream()
    .limit(3)
    .toList();
// [10, 20, 30]

List<Integer> after2 = List.of(10, 20, 30, 40, 50)
    .stream()
    .skip(2)
    .toList();
// [30, 40, 50]
```

Cả hai là **stateful intermediate operations**. Với ordered stream, `limit(3)` cần giữ ba phần tử đầu theo encounter order; `skip(2)` bỏ đúng hai phần tử đầu. Một implementation tuần tự có thể chỉ cần counter — không nhất thiết buffer cả dữ liệu.

### `limit` là short-circuiting, `skip` thường không

Với ordered finite stream, `limit(3)` có thể ngừng yêu cầu thêm phần tử khi đủ ba đầu ra. `skip(2)` vẫn có thể cần đi qua tất cả phần tử còn lại để phục vụ terminal operation. Vấn đề cũng phụ thuộc pipeline phía trước.

Ví dụ:

```java
List<Integer> result = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
// [2, 4, 6, 8, 10]
```

Nguồn `Stream.iterate` không giới hạn, nhưng `limit(5)` ở đây làm pipeline kết thúc vì filter có vô hạn phần tử phù hợp. Nếu đặt `sorted()` trước `limit` trên nguồn vô hạn, không thể dựa vào short-circuit đó để hoàn tất.

### Thứ tự của `limit` và `filter` quan trọng

```java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> a = numbers.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList();
// [2, 4]

List<Integer> b = numbers.stream()
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList();
// [2]
```

Pipeline A lấy hai số chẵn **đầu tiên**; pipeline B lấy hai số đầu tiên rồi lọc chẵn. Không được hoán đổi các stage chỉ vì muốn tối ưu tốc độ mà không chứng minh chúng tương đương.

### Phân trang bằng `skip` không phải offset bền

`stream.skip(1000).limit(100)` chỉ là logic chọn vị trí trong **traversal hiện tại**. Nó không đồng nghĩa source offset của broker, cursor bền hay pagination ổn định khi dữ liệu bị thêm/xóa giữa các trang. Với API phân trang lớn, cần ordering xác định và thường nên dùng keyset/cursor phù hợp hơn skip tuyến tính.

## 9. `takeWhile` và `dropWhile` khác `filter`

Cho chuỗi có encounter order:

```java
List<Integer> values = List.of(1, 2, 3, 1, 4);

List<Integer> selected = values.stream()
    .takeWhile(n -> n < 3)
    .toList();
// [1, 2]

List<Integer> remaining = values.stream()
    .dropWhile(n -> n < 3)
    .toList();
// [3, 1, 4]

List<Integer> filtered = values.stream()
    .filter(n -> n < 3)
    .toList();
// [1, 2, 1]
```

- `filter` chọn **mọi phần tử** thỏa predicate.
- `takeWhile` lấy **prefix dài nhất liên tiếp** còn thỏa predicate trên ordered stream; gặp 3 thì dừng, không quay lại lấy 1 ở phía sau.
- `dropWhile` bỏ prefix thỏa predicate; sau khi gặp 3, giữ cả 1 phía sau dù 1 vẫn thỏa predicate.

Hai operation *while* là stateful; `takeWhile` cũng short-circuiting. `dropWhile` không phải phiên bản viết khác của `filter(!predicate)`, vì predicate chỉ dùng để xác định **ranh giới prefix**, không kiểm tra loại bỏ mọi phần tử sau đó.

### Điều kiện thứ tự phải được nói rõ

Với **unordered stream**, `takeWhile`/`dropWhile` không có một prefix theo thứ tự encounter rõ ràng như `List`; API cho phép kết quả lựa chọn khác, phù hợp với việc bỏ qua tính thứ tự. Vì vậy không dùng chúng trên unordered/parallel stream nếu cần biểu diễn “tất cả sự kiện trước offset X” hoặc “dữ liệu tới watermark Y” mà chưa xác lập ordering tương ứng.

### Nguy cơ sai với dữ liệu không được sort

`takeWhile(event -> event.eventTime().isBefore(cutoff))` **không** phải phép lọc thời gian tổng quát khi input có event time đến lệch thứ tự. Nó dừng ngay ở event đầu tiên không thỏa, có thể bỏ các event đến sau nhưng timestamp cũ hơn.

Muốn chọn tất cả event trước cutoff, `filter` thường thể hiện đúng điều kiện hơn; muốn một prefix theo thứ tự tăng event time, phải bảo đảm nguồn **đã được sắp xếp theo tiêu chí đó** và xử lý event muộn/correction theo nghiệp vụ.

## 10. Lazy evaluation và short-circuit: đừng dùng log làm chứng cứ nghiệp vụ

Không phải mọi lời gọi trung gian luôn được gọi trên mọi phần tử. Ví dụ:

```java
List<Integer> out = List.of(1, 2, 3, 4, 5).stream()
    .map(n -> n * 10)
    .limit(2)
    .toList();
// [10, 20]; map không cần chạy cho cả năm phần tử.
```

JDK có quyền tối ưu một số pipeline nếu vẫn giữ đúng kết quả của Stream API. Với các phép short-circuit, nó có thể bỏ qua nhiều phần tử; với một số terminal operations như `count()` trên nguồn đã biết size, nó có thể tránh duyệt pipeline vốn không làm thay đổi cardinality.

```java
long count = List.of("a", "b", "c").stream()
    .peek(s -> System.out.println("visited " + s))
    .count();
// count = 3; không được dựa vào việc peek in ba dòng.
```

**Không ghi audit, update DB, gửi email hay tăng counter nghiệp vụ trong `peek`** rồi mong mọi callback sẽ chạy. Cũng không dùng số lần gọi mapper/predicate làm số event “đã xử lý bền”.

Nếu cần kiểm chứng số record thực sự đã commit, thiết kế một stage/transaction/ledger có bằng chứng riêng; không dựa vào debug side effect trong Stream pipeline.

### `anyMatch`, `allMatch`, `noneMatch`, `findFirst` và `findAny`

Chúng là **terminal operations** có thể short-circuit; không phải intermediate operations thuộc bảng stateless/stateful ở trên.

```java
boolean hasNegative = List.of(3, 1, -2, 5).stream()
    .anyMatch(n -> n < 0);
// true; không cần xét mọi phần tử sau khi tìm được -2.
```

`findFirst` tuân theo encounter order khi stream có thứ tự; `findAny` có thể trả phần tử bất kỳ để hỗ trợ song song. Nếu nghiệp vụ cần “record mới nhất theo revision”, không được dùng `findAny` rồi xem đó là record mới nhất.

## 11. Encounter order, sorted order và thứ tự hoàn thành

**Encounter order** là thứ tự stream nhận phần tử từ nguồn có đặc tính `ORDERED`, ví dụ `List`. `HashSet` không hứa một thứ tự encounter ổn định tương tự.

**Sorted order** được tạo bởi `sorted` theo comparator; đây có thể khác encounter order ban đầu.

**Completion order** là thứ tự thread/task xử lý xong trong một chương trình song song; nó không tự tương đương hai thứ tự trên.

| Nguồn hoặc thao tác | Thứ tự có nghĩa gì? |
| --- | --- |
| `list.stream()` | Encounter order theo thứ tự của list |
| `hashSet.stream()` | Không nên giả định có thứ tự ổn định |
| `stream.sorted(comparator)` | Áp thứ tự comparator cho output |
| `stream.unordered()` | Bỏ yêu cầu duy trì encounter order nếu có |
| `parallelStream().forEach(...)` | Không bảo đảm action chạy theo encounter order |
| `parallelStream().forEachOrdered(...)` | Có bảo đảm hành vi action theo encounter order nếu stream có thứ tự, nhưng có thể giảm hiệu năng song song |
| `stream.findFirst()` | Phần tử đầu theo encounter order khi có |
| `stream.findAny()` | Một phần tử phù hợp bất kỳ, có lợi khi song song |
| `List.parallelStream().distinct().toList()` | Bảo toàn encounter order với ordered stream, nhưng có thể tốn phối hợp |

### Vì sao `unordered()` có thể giúp performance?

Với các operation cần ổn định theo encounter order như `distinct`, `limit` và `skip`, việc giữ chính xác prefix hoặc phần tử đầu tiên trong parallel execution có thể đòi đồng bộ/buffering giữa task. Nếu nghiệp vụ **không yêu cầu thứ tự**, `unordered()` có thể cho runtime tự do hơn, đôi khi nhanh hơn.

Nhưng `unordered()` thay đổi **hợp đồng kết quả**. Ví dụ `limit(5)` trên unordered stream có thể chọn bất kỳ năm phần tử phù hợp; không còn là “năm giao dịch đầu tiên theo file nguồn”. Chỉ dùng khi mọi phần tử được phép thay thế nhau hoặc đã có điều kiện ordering khác.

### Không dùng thứ tự đến làm revision

Trong distributed processing, bản `revision=3` có thể đến trước `revision=2` vì retry/partition scheduling. Dù `forEachOrdered` giữ thứ tự encounter trong một stream cục bộ, nó không tạo quyền “revision cuối cùng theo thời gian thực” cho toàn hệ. Cần comparator/version policy, key owner và thông tin nguồn có căn cứ.

## 12. Stateful operation không giống stateful lambda

Một phản ví dụ thường được viết để “distinct theo ID”:

```java
Set<String> seen = new HashSet<>();

List<Event> uniqueById = events.stream()
    .filter(event -> seen.add(event.eventId()))
    .toList();
```

**Đừng xem đây là cách dùng Stream đúng tổng quát.** Bên ngoài `filter` có một `Set` mutable đang được thay đổi. Predicate:

- Cho kết quả phụ thuộc phần tử đã chạy trước đó.
- Có thể sai hoặc race khi `parallelStream`.
- Nếu dùng lại `seen` cho một lần chạy khác, lần sau có thể bị lọc hết.
- Có thể bị ảnh hưởng bởi việc pipeline/terminal operation tối ưu, bỏ bớt hoặc thay đổi cách đánh giá.
- Không biểu đạt rõ policy khi **cùng ID khác payload/revision**.
- Không có checkpoint/replay durability nếu `seen` chỉ nằm trong RAM.

`AtomicInteger` hoặc `ConcurrentHashMap.newKeySet()` có thể làm một số thao tác thread-safe ở mức dữ liệu, nhưng **không khiến encounter-order semantics, source replay hay business dedup tự đúng**. Một tập concurrent dùng ở predicate vẫn là behavioral parameter có trạng thái và thường không đáp ứng khuyến nghị stateless/non-interference của Stream.

### Cách làm rõ nghĩa hơn: materialize rồi dùng Map với conflict policy

```java
Map<String, Event> unique = new LinkedHashMap<>();

for (Event event : events) {
    Event previous = unique.putIfAbsent(
        event.eventId(), event);

    if (previous != null && !previous.equals(event)) {
        throw new IllegalStateException(
            "Conflicting event ID: " + event.eventId()
        );
    }
}
```

Đây là snippet theo ngữ cảnh. Nó có **state rõ ràng, quyền sở hữu rõ** và tách biệt bước dedup khỏi phép `filter`. Dùng `LinkedHashMap` nếu cần giữ thứ tự event ID xuất hiện đầu tiên trong một traversal tuần tự; với business revision/correction, thay chính sách bằng resolver có version, không chỉ `putIfAbsent`.

Trong code production, map dedup theo `(tenantId,eventId,revision)` hoặc khóa phù hợp và chỉ commit output khi đã đối soát. Với stream nhiều partition, phải đưa các ID cùng phạm vi về cùng resolver hoặc state store có quyền sở hữu, không chỉ giữ map trong một worker.

### `distinct()` có phải “không an toàn” như `filter(seen.add)`?

Không. `distinct()` là **một operation stateful được Stream API định nghĩa rõ**, runtime kiểm soát dữ liệu và parallel semantics. Mẹo `filter(seen.add)` đưa state ẩn vào predicate mà API mong stateless, làm mất các bảo đảm tối ưu/song song. Hai cách cùng “nhớ phần tử cũ” nhưng khác hẳn hợp đồng.

## 13. Không can thiệp source trong khi traversal

Một behavioral parameter phải **non-interfering**: không sửa nguồn dữ liệu non-concurrent đang được stream duyệt.

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// PHẢN VÍ DỤ: sửa chính source bên trong stream.
values.stream()
    .filter(n -> {
        values.add(99);
        return n % 2 == 1;
    })
    .toList();
```

Hành vi có thể gây `ConcurrentModificationException` hoặc kết quả không được bảo đảm. Đừng dùng exception đó như phương pháp phát hiện sửa source đầy đủ: không phải mọi lần vi phạm đều bị bắt đúng.

Một phiên bản an toàn hơn:

```java
List<Integer> inputSnapshot = List.copyOf(values);

List<Integer> odds = inputSnapshot.stream()
    .filter(n -> n % 2 == 1)
    .toList();
// [1, 3]
```

`List.copyOf` tạo snapshot về **các reference tới phần tử** và ngăn sửa cấu trúc qua list đó. Nếu các phần tử là object mutable, cần thêm defensive copy hoặc chính sách ownership để tránh chúng bị thay đổi trong khi xử lý.

### Predicate phải có kết quả ổn định

Một filter như `event -> System.currentTimeMillis() % 2 == 0` phụ thuộc vào clock thay đổi, không phản ánh business contract ổn định. Nếu cần cutoff time, tính một `Instant cutoff` bất biến **trước** pipeline và truyền nó vào predicate. Với event time, dùng `event.eventTime`, không thay bằng thời gian xử lý nếu yêu cầu tái lập window.

## 14. Ví dụ Java 17: so sánh stateless và stateful trong cùng pipeline

Chương trình độc lập dưới đây minh họa:

- `map/filter` trên từng event và `limit` để lấy ba giao dịch PAID đầu theo encounter order.
- `distinct()` loại một bản ghi duplicate **giống hệt toàn record**, không có nghĩa dedup theo ID nghiệp vụ.
- `sorted(...).limit(3)` lấy top 3 theo amount, khác ba bản đầu theo nguồn.
- `takeWhile`/`dropWhile` so với `filter` trên chuỗi không đơn điệu.
- `Collectors.groupingBy(..., counting())` và `Map.merge` cho kết quả count/amount bằng nhau.
- `parallelStream` trên **ordered List** vẫn có kết quả `distinct().toList()` theo encounter order, dù bên trong có thể dùng state/synchronization khác.
- Bất biến input → distinct → filter và tổng tiền theo từng currency, không trộn VND với USD.

**Dữ liệu minh họa:** 13 dòng đầu vào, gồm một duplicate `e04` giống hệt; 12 record duy nhất, trong đó một `CANCELLED`. Vì vậy có 11 logical PAID records sau `distinct`; chúng được chia thành bốn group `(region,currency)`.

Lưu thành `StatefulVsStatelessStreamsDemo.java`, chạy với Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StatefulVsStatelessStreamsDemo {
    record Event(
        String eventId,
        String region,
        String currency,
        BigDecimal amount,
        String status
    ) {
        Event {
            eventId = Objects.requireNonNull(
                eventId, "eventId").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            status = Objects.requireNonNull(
                status, "status").strip()
                .toUpperCase(Locale.ROOT);

            if (!eventId.matches("[a-z0-9-]{1,32}")
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
                    || amount.signum() < 0
                    || !(status.equals("PAID")
                      || status.equals("CANCELLED"))) {
                throw new IllegalArgumentException(
                    "Invalid event");
            }
        }
    }

    record GroupKey(String region, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Nonempty summary requires count > 0");
            }
            Objects.requireNonNull(total, "total");
        }

        static Summary one(Event e) {
            return new Summary(1L, e.amount());
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count),
                total.add(other.total)
            );
        }
    }

    static Event event(
        String id, String region, String currency,
        String amount, String status
    ) {
        return new Event(
            id, region, currency,
            new BigDecimal(amount), status
        );
    }

    static GroupKey keyOf(Event event) {
        return new GroupKey(
            event.region(), event.currency()
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Event e04 = event(
            "e04", "HN", "VND", "30.00", "PAID");

        List<Event> input = List.of(
            event("e01", " hcm ", "VND", "100.00", "PAID"),
            event("e02", "HCM", "VND", "50.00", "PAID"),
            event("e03", "HN", "VND", "20.00", "CANCELLED"),
            e04,
            event("e05", "HCM", "USD", "5.00", "PAID"),
            event("e06", "HN", "VND", "40.00", "PAID"),
            event("e07", "HCM", "VND", "25.00", "PAID"),
            event("e08", "DN", "VND", "70.00", "PAID"),
            event("e09", "HCM", "VND", "50.00", "PAID"),
            event("e10", "HN", "VND", "10.00", "PAID"),
            e04, // Duplicate chính xác của e04.
            event("e11", "HCM", "VND", "60.00", "PAID"),
            event("e12", "HCM", "VND", "90.00", "PAID")
        );

        // filter/map: stateless; limit: stateful,
        // short-circuit theo encounter order.
        List<String> firstThreePaid = input.stream()
            .filter(e -> e.status().equals("PAID"))
            .map(Event::eventId)
            .limit(3)
            .toList();

        check(firstThreePaid.equals(
                List.of("e01", "e02", "e04")),
            "Wrong first-three PAID events");

        // distinct: stateful; bình đẳng theo toàn record.
        List<Event> unique = input.stream()
            .distinct()
            .toList();

        List<Event> accepted = unique.stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();

        check(input.size() == 13
                && unique.size() == 12
                && accepted.size() == 11,
            "Wrong distinct/filter accounting");

        // sorted: stateful và xét toàn tập trước limit.
        Comparator<Event> byAmountDescending =
            Comparator.comparing(Event::amount)
                .reversed()
                .thenComparing(Event::eventId);

        List<String> topThreeByAmount = accepted.stream()
            .sorted(byAmountDescending)
            .limit(3)
            .map(Event::eventId)
            .toList();

        check(topThreeByAmount.equals(
                List.of("e01", "e12", "e08")),
            "Wrong top-three by amount");

        // distinct() không phải business dedup theo ID.
        Event conflictingSameId = event(
            "e04", "HN", "VND", "31.00", "PAID");
        long distinctSameId = Stream.of(
            e04, conflictingSameId
        ).distinct().count();

        check(distinctSameId == 2,
            "Different payloads must not be equal records");

        // takeWhile/dropWhile: theo prefix; khác filter.
        List<Integer> values = List.of(1, 2, 3, 1, 4);

        List<Integer> taken = values.stream()
            .takeWhile(n -> n < 3)
            .toList();
        List<Integer> dropped = values.stream()
            .dropWhile(n -> n < 3)
            .toList();
        List<Integer> filtered = values.stream()
            .filter(n -> n < 3)
            .toList();

        check(taken.equals(List.of(1, 2))
                && dropped.equals(List.of(3, 1, 4))
                && filtered.equals(List.of(1, 2, 1)),
            "Wrong prefix/filter semantics");

        // Terminal aggregation bằng Map.merge.
        Map<GroupKey, Summary> accumulator =
            new HashMap<>();

        for (Event e : accepted) {
            accumulator.merge(
                keyOf(e), Summary.one(e),
                Summary::merge
            );
        }
        Map<GroupKey, Summary> groups =
            Map.copyOf(accumulator);

        // Oracle thứ hai: Stream collector counting().
        Map<GroupKey, Long> countsFromStream =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    StatefulVsStatelessStreamsDemo::keyOf,
                    Collectors.counting()
                ));

        check(groups.size() == 4
                && groups.size() == countsFromStream.size(),
            "Wrong group count");

        for (var entry : groups.entrySet()) {
            check(Objects.equals(
                    countsFromStream.get(entry.getKey()),
                    entry.getValue().count()),
                "Map.merge and Stream counting disagree");
        }

        Summary hcmVnd = groups.get(
            new GroupKey("HCM", "VND"));
        check(hcmVnd != null
                && hcmVnd.count() == 6L
                && hcmVnd.total().compareTo(
                    new BigDecimal("375.00")) == 0,
            "Wrong HCM/VND group");

        long sumCounts = groups.values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(sumCounts == accepted.size(),
            "Group contributions were lost or duplicated");

        Map<String, BigDecimal> totalsByCurrency =
            new HashMap<>();
        groups.forEach((key, summary) ->
            totalsByCurrency.merge(
                key.currency(), summary.total(),
                BigDecimal::add
            )
        );

        check(totalsByCurrency.get("VND").compareTo(
                    new BigDecimal("525.00")) == 0
                && totalsByCurrency.get("USD").compareTo(
                    new BigDecimal("5.00")) == 0,
            "Currency totals mismatch");

        // Với ordered List, parallel distinct vẫn
        // bảo toàn kết quả theo encounter order.
        List<Event> parallelOrderedUnique =
            input.parallelStream()
                .distinct()
                .toList();

        check(parallelOrderedUnique.equals(unique),
            "Ordered parallel distinct changed result");

        // flatMap: một intermediate operation stateless.
        List<String> flattened =
            List.of(
                List.of("a", "b"),
                List.of("c"))
            .stream()
            .flatMap(List::stream)
            .toList();

        check(flattened.equals(List.of("a", "b", "c")),
            "Wrong flatMap result");

        System.out.println(
            "Input rows=13, unique records=12, accepted PAID=11");
        System.out.println(
            "First 3 PAID=" + firstThreePaid);
        System.out.println(
            "Top 3 by amount=" + topThreeByAmount);
        System.out.println(
            "Groups=4, HCM/VND count=6 sum="
                + hcmVnd.total());
        System.out.println(
            "Currency VND=525.00 USD=5.00");
        System.out.println(
            "takeWhile=" + taken
                + " dropWhile=" + dropped
                + " filter=" + filtered);
        System.out.println(
            "Same ID but conflicting payload remains distinct: PASS");
        System.out.println(
            "Parallel ordered distinct result equality: PASS");
        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
Input rows=13, unique records=12, accepted PAID=11
First 3 PAID=[e01, e02, e04]
Top 3 by amount=[e01, e12, e08]
Groups=4, HCM/VND count=6 sum=375.00
Currency VND=525.00 USD=5.00
takeWhile=[1, 2] dropWhile=[3, 1, 4] filter=[1, 2, 1]
Same ID but conflicting payload remains distinct: PASS
Parallel ordered distinct result equality: PASS
Reconciliation: PASS
```

### 14.1. Tại sao hai nhóm ba giao dịch khác nhau?

`firstThreePaid` lấy **ba PAID đầu tiên theo danh sách nguồn**, nên trả `e01,e02,e04`. `topThreeByAmount` phải xét mọi PAID đã dedup để xếp theo amount giảm dần, nên trả `e01,e12,e08`. Đây là **hai câu hỏi nghiệp vụ khác nhau** — không thể thay `sorted().limit(3)` bằng `limit(3).sorted()`.

### 14.2. Tại sao `distinct()` không đủ cho event ID?

Bản lặp `e04` có mọi trường giống nhau nên được loại bởi `distinct()`. Nhưng `e04` với amount 31.00 khác `e04` với amount 30.00; `record.equals` coi chúng là hai phần tử khác nhau. Để giải quyết xung đột theo ID/revision phải có logic nghiệp vụ riêng, không dựa vào object equality.

### 14.3. Vì sao `Map.merge` và `groupingBy(counting())` được so?

Đây là hai biểu diễn của phép **đếm các accepted events theo GroupKey**. So sánh bảo đảm số contribution không bị mất trong vòng lặp summary. Tuy nhiên cả hai cùng dựa trên `accepted`; một bug **ở bước dedup/filter trước đó** có thể làm cả hai cùng sai. Test production còn cần oracle từ snapshot nguồn hoặc audit ledger độc lập.

### 14.4. Kết quả song song có nói rằng parallel luôn nhanh hơn?

Không. Test chỉ xác nhận **kết quả của một ordered stream** khi dùng `distinct` vẫn bằng kết quả tuần tự. Nó không đo hiệu năng, peak memory hay barrier cost. Với số phần tử nhỏ, `parallelStream` thường có thể chậm hơn vì chia task và phối hợp.

### 14.5. Ví dụ có lưu state không?

Có, nhưng ở nhiều tầng:

- `distinct()` giữ state nội bộ của intermediate operation.
- `sorted()` xử lý thứ tự toàn tập.
- `limit(3)` theo dõi prefix cần giữ.
- `Map<GroupKey,Summary>` là state terminal aggregation ta xây thủ công.
- `List<Event> accepted` là materialization phục vụ kiểm chứng và ví dụ.

**Không gọi toàn bộ bộ nhớ trên là “state của map/filter”.** Mỗi thành phần có ý nghĩa và vòng đời riêng.

## 15. Hoán đổi thứ tự stage: tối ưu hay đổi nghĩa dữ liệu?

Với behavioral parameters thuần và contract tương thích, một số phép có thể chuyển vị trí để giảm lượng dữ liệu, nhưng **không được hoán đổi tùy tiện**.

| Trước → sau | Hoán đổi có luôn tương đương? | Lý do |
| --- | --- | --- |
| `map(normalize) → filter(isValid)` | Không | `isValid` có thể kiểm tra dữ liệu đã chuẩn hóa |
| `filter(p) → filter(q)` | Thường cùng tập kết quả nếu p/q thuần, không side effect; cần xét short-circuit/exception và ordering | Hàm có side effect hoặc ngoại lệ thay đổi ý nghĩa thực thi |
| `filter(even) → limit(2)` | **Không** | Lấy hai số chẵn khác lấy hai số đầu rồi lọc |
| `distinct → map(toRegion)` | Không luôn | Hai events khác nhau có cùng region |
| `map(toRegion) → distinct` | Không luôn | Dedup theo region, không theo event |
| `sorted → limit(3)` | **Không** | Top-3 khác ba bản đầu |
| `limit(3) → sorted` | **Không** | Chỉ sort prefix ba bản |
| `filter(p) → sorted` | Tập phần tử thường giống với `sorted → filter(p)` nếu p thuần và comparator ổn định, nhưng cost/side effects và output semantics cần xét | Filter trước sort có thể giảm N cần sắp |
| `map(immutableProjection) → distinct` | Phụ thuộc phép chiếu | Equality có thể thay đổi sau projection |
| `skip(10) → limit(5)` | Không luôn với thứ tự đảo | Chọn các vị trí khác |
| `takeWhile(p)` vs `filter(p)` | **Không** | Prefix vs tất cả phần tử |
| `unordered() → limit(3)` | Có thể thay đổi output | Không còn chính xác ba phần tử đầu |

Một nguyên tắc thực tế: **đưa filter có chọn lọc lên trước sorted/distinct nếu không đổi ý nghĩa và không làm mất thông tin cần thiết**. Ví dụ chỉ sort giao dịch PAID, thay vì sort mọi trạng thái rồi mới filter, thường giảm số phần tử phải buffer. Nhưng nếu yêu cầu “lấy ba giao dịch lớn nhất rồi chỉ giữ PAID”, không thể đổi thành “lọc PAID rồi lấy top 3”.

### Sơ đồ ranh giới xử lý

```mermaid
flowchart TD
    S["Source N events"] --> M["map / filter: per-element, stateless"]
    M --> D["distinct: remembers encountered equality classes"]
    D --> R["sorted: global ordering state"]
    R --> L["limit: prefix count, short-circuit"]
    L --> T["terminal: toList / collect / reduce"]
```

Mục đích sơ đồ là giúp nhận diện **nơi cần state và nơi có thể tạo barrier**, không phải khẳng định JDK thực thi mỗi stage thành một vòng lặp/materialization riêng. Stream runtime có thể fusion pipeline và tối ưu số bước trong phạm vi contract.

## 16. Chi phí thuật toán: N, D, K, T và kích thước dữ liệu

Đặt:

- `N`: số phần tử đầu vào tại stage đang xét.
- `N'`: số phần tử sau filter.
- `D`: số giá trị khác nhau theo `equals` cho `distinct`.
- `K`: số group keys khi thực hiện collector.
- `T`: số kết quả cần chọn top-T hoặc giới hạn.
- `L`: chi phí hash/equals/compare/serialize key hoặc record.
- `P`: số worker/task khi chạy song song.
- `F`: fan-out trung bình khi `flatMap` tạo nhiều output.

| Operation | Thời gian thường gặp | Bộ nhớ phụ/đặc điểm |
| --- | --- | --- |
| `map(f)` | `O(N×cost(f))` | Có thể per-element, không cần giữ N |
| `filter(p)` | `O(N×cost(p))` | Per-element; N'≤N |
| `flatMap(f)` | Phụ thuộc số output E≈NF | Không tự giữ N, nhưng fan-out tăng tổng công |
| `distinct()` | Kỳ vọng gần `O(N)` với hash tốt; cost equality/hash ảnh hưởng | Có thể gần `O(D)` state; ordered parallel phối hợp |
| `sorted()` | Thường `O(N log N)` trên dữ liệu không có cấu trúc đặc biệt | Có thể cần `O(N)` buffer |
| `limit(T)` | Có thể dừng sớm trên ordered sequential nếu upstream cho phép | Counter nhỏ; ordered parallel có coordination |
| `skip(T)` | Cần bỏ prefix T trước khi phát phần còn lại | Không nhất thiết giữ N, nhưng truy cập nguồn có thể vẫn tốn |
| `takeWhile(p)` | Duyệt tới phần tử đầu không thỏa trên ordered stream | Prefix state, short-circuit |
| `dropWhile(p)` | Duyệt toàn output sau prefix bị bỏ | Prefix tracking |
| `groupingBy(key, counting())` | Hash group kỳ vọng `O(N)` | `O(K)` map count |
| `groupingBy(key)` | Hash group kỳ vọng `O(N)` | `O(N+K)` vì giữ List reference |
| `sorted().limit(T)` | Thường vẫn có chi phí sort gần `O(N log N)` | Tùy implementation, thường buffer lớn |
| Heap top-T tự thiết kế | `O(N log T)` | `O(T)` state với comparator đúng |

Không dùng Big-O để bảo đảm latency thực tế. Lambda gọi DB, allocate object lớn, regex nặng, GC pause, boxing/unboxing và data skew đều có thể chi phối tổng chi phí.

**Quan trọng:** một phép stateless như `flatMap` vẫn có thể phát nửa tỷ phần tử hoặc gọi logic nặng; một phép stateful như `limit(5)` có thể rất nhẹ. Nhãn stateless/stateful giúp lập luận **phụ thuộc dữ liệu và khả năng tối ưu**, không tự động xếp hạng nhanh/chậm.

## 17. Tối ưu top-T: `sorted().limit(T)` hay heap?

Nếu câu hỏi là “ba khách hàng có tổng doanh thu cao nhất”, hãy **group/aggregate trước**, rồi chọn top-T từ K group, thay vì sort N raw events.

```text
N raw events
  → normalize/filter/dedup
  → groupBy customer → K summaries
  → top-T trên K summaries
  → publish
```

Khi K lớn nhưng T nhỏ, bounded heap là một lựa chọn:

```java
// Pseudocode Java-like: comparator worstFirst đúng theo
// thứ tự rank nghiệp vụ phải được định nghĩa trước.
PriorityQueue<SummaryRow> heap =
    new PriorityQueue<>(worstFirst);

for (SummaryRow row : groupRows) {
    if (heap.size() < topT) {
        heap.add(row);
    } else if (bestFirst.compare(row, heap.peek()) < 0) {
        heap.remove();
        heap.add(row);
    }
}
```

Đây là **snippet minh họa**, không phải đoạn độc lập biên dịch ngay; `SummaryRow`, `worstFirst`, `bestFirst`, `groupRows`, `topT` cần được định nghĩa. Tư tưởng: heap giữ bản xếp hạng thấp nhất trong T ứng viên ở đỉnh để dễ thay bằng ứng viên tốt hơn; output cuối cần sort T phần tử với tie-break.

### Không lấy top-T cục bộ rồi merge mù

Worker A: X=100, Z=99. Worker B: Y=100, Z=99. Top-1 theo từng worker chỉ có X và Y, nhưng toàn cục Z=198 mới là top-1.

Vì vậy không được chọn `localTop1` rồi xem đó là đủ để tính `globalTop1` khi cùng key có đóng góp trên nhiều worker. Cần **merge đầy đủ summary theo key** hoặc có cơ chế pruning/bounds được chứng minh đúng.

### Khi chỉ cần “ba phần tử đầu tiên”

Dùng `limit(3)`; không trả chi phí sort không cần thiết. Nhưng nếu đầu vào unordered, “đầu tiên” phải được định nghĩa lại. Nếu bắt buộc kết quả tái lập, dùng ordering key rõ trước khi lấy prefix.

## 18. Collector có state hợp lệ không?

Có. `collect`, `groupingBy`, `reducing` là **terminal operations**. Một collector có thể tạo state tạm theo supplier rồi combine các partial, và Java Stream API có quy tắc kiểm soát quá trình đó.

```java
Map<String, Long> counts = events.stream()
    .filter(e -> e.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Event::region,
        Collectors.counting()
    ));
```

Ở đây `filter` vẫn là **stateless intermediate operation**. Trạng thái `Map<String,Long>` được dùng bởi **terminal reduction** và không làm `filter` trở thành stateful intermediate operation.

### `Collector.of` với accumulator riêng

```java
record Total(long count, BigDecimal sum) {}

static final class Acc {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Total finish() {
        return new Total(count, sum);
    }
}
```

Snippet cần import `BigDecimal` và đặt trong class. Mỗi collector invocation phải được cung cấp accumulator theo lifecycle phù hợp; không dùng một `static Acc` chia sẻ giữa mọi task.

### Parallel collectors có bảo đảm gì?

Một collector đúng cần:

- Supplier tạo fresh accumulator.
- Accumulator cập nhật state thuộc về collector invocation.
- Combiner hợp nhất hai state theo tính kết hợp và identity thích hợp.
- Finisher tạo kết quả theo contract.
- Characteristics `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` chỉ được khai báo khi thật sự đáp ứng.

Một `HashMap` được quản lý **riêng cho từng partial** rồi merge hợp lệ khác với một `HashMap` chung bị mọi `parallelStream().forEach` ghi đồng thời.

### `Collectors.toMap` với duplicate key

```java
Map<String, Event> byId = events.stream()
    .collect(Collectors.toMap(
        Event::eventId,
        java.util.function.Function.identity()
    ));
```

Nếu có duplicate key, overload hai tham số của `toMap` ném `IllegalStateException`. Đó có thể là hành vi đúng nếu event ID phải duy nhất. Nếu dữ liệu có replay/versions, cần chọn merge function có **conflict policy**, không chỉ “lấy record đến sau” nếu encounter order không có bảo đảm. Với key có nhiều record hợp lệ, dùng `groupingBy` hoặc cấu trúc đa trị.

## 19. Song song: correctness, thread safety và coordination

`parallelStream` cho phép JDK chia traversal/reduction thành các task trong JVM. Nó không hứa tốc độ nhanh hơn, không tự dùng nhiều máy và không tự tạo checkpoint.

### Anti-pattern: mutable counter hoặc list chia sẻ

```java
List<Integer> results = new ArrayList<>();

numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .forEach(results::add); // KHÔNG an toàn.
```

`ArrayList` không an toàn cho nhiều `add` đồng thời. Chuyển sang synchronized list có thể tránh race nhưng lại thêm contention, thứ tự không còn tự đúng và side effects vẫn không phải cách thiết kế reduction tốt nhất.

Cách đơn giản hơn:

```java
List<Integer> results = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .toList();
```

Với ordered source, `toList()` bảo toàn encounter order. Sau `unordered()`, không nên dựa vào một thứ tự cụ thể. `toList()` trả list không sửa được qua API, nhưng bản thân phần tử nếu mutable vẫn có thể bị thay đổi.

### Stateful operation có thể giảm lợi ích song song

`distinct` trên ordered parallel stream có thể cần barrier để chọn đại diện đầu theo encounter order. `sorted` yêu cầu phối hợp sort/merge. `skip`/`limit`/`takeWhile`/`dropWhile` trên ordered parallel có thể đòi công việc đặc biệt để giữ đúng prefix.

**Không vì thấy parallel chậm mà xóa `sorted`, `distinct` hoặc gọi `unordered()` bừa:** hãy xác định có thật sự cần thứ tự/khử trùng lặp đó không, rồi mới đổi hợp đồng hoặc thuật toán.

### Biến local là state nhưng không phải “stateful parameter”

`map(e -> { BigDecimal tax = ...; return ...; })` dùng biến local chỉ phục vụ một lần gọi là bình thường. Vấn đề là **biến mutable được chia sẻ xuyên các phần tử/lượt gọi** khiến output của một phần tử phụ thuộc lịch sử phần tử khác. Phân biệt scope của state, không cấm mọi biến trong lambda.

## 20. Batch processing: chọn thứ tự stage để giới hạn state

Một batch hữu hạn có thể dùng Java Stream cho dữ liệu vừa bộ nhớ:

```text
Read input chunk
 → parse / normalize       [stateless per-record]
 → validate / filter       [stateless per-record]
 → resolve event identity  [stateful business dedup]
 → enrich reference        [lookup dependency/version]
 → group / aggregate       [terminal state per key]
 → sort groups / top-T     [stateful selection]
 → validate / stage
 → publish / checkpoint
```

Không nhất thiết bắt buộc **một pipeline Stream duy nhất**. Khi số record lớn hoặc có state cần bền, chia các ranh giới xử lý thành những stage/iterator/chunk/collector với ownership rõ thường giúp kiểm soát bộ nhớ và lỗi.

### Khi nào nên materialize?

Materialize kết quả sau filter/normalization khi:

- Cần dùng cùng snapshot cho nhiều phép kiểm chứng hoặc báo cáo.
- Cần tách một giai đoạn có ranh giới bền/đối soát.
- Đầu vào đủ nhỏ hoặc có spill/staging thích hợp.

Tránh materialize `List` cho mọi intermediate operation chỉ vì muốn in debug. Tính lazy và khả năng fusion giúp các operation stateless xử lý tuần tự mà không nhất thiết tạo N object list ở mỗi stage.

### External sort thay cho `sorted()` trên N quá lớn

Với N vượt RAM, có thể sắp từng chunk rồi merge các run đã sort trên đĩa. Đây là một **thuật toán sắp xếp ngoài bộ nhớ**, không phải quyền năng tự động của `stream.sorted()` trên mọi JVM/nguồn.

Sau khi tạo grouped summaries, số group K có thể nhỏ hơn N đáng kể. Sắp K groups thay vì N events thường là một chiến lược thiết kế tốt, nếu yêu cầu nghiệp vụ chỉ cần xếp hạng nhóm.

## 21. Streaming theo thời gian: stateful Java Stream khác keyed/window state

Trong một hệ thống event streaming, trạng thái có thể là:

```text
(tenantId, eventId, revision)      → dedup/decision
(region, currency, windowStart)   → count,sum,min,max
(sourceId,partitionId)            → checkpoint/cursor
(windowKey, outputVersion)        → published snapshot
```

Đây là **application state** có vòng đời vượt một lần gọi `list.stream()`, có thể cần khôi phục từ checkpoint và xử lý sự kiện đến muộn.

### Vì sao không dùng `distinct()` vô hạn cho dedup?

Một event ID hợp lệ có thể duy nhất và tăng liên tục. `distinct` trên toàn luồng Java có thể phải giữ mọi ID đã gặp, khiến state tăng không giới hạn. Hệ thống streaming cần chính sách cụ thể như:

- Dedup trong một cửa sổ thời gian/offset range.
- TTL tương thích replay horizon và source retention.
- Keyed state store có khả năng snapshot/recovery.
- Conflict policy khi cùng ID khác payload/revision.
- Output idempotency để ngăn commit lặp dù source replay.

Không thể vừa xóa ID sau 10 phút, vừa hứa ngăn duplicate từ source có thể replay sau một ngày, nếu không có cơ chế bổ sung khác.

### Watermark và `takeWhile` không tương đương

`takeWhile(e -> e.eventTime() < cutoff)` phụ thuộc **encounter order**, không tự quản lý watermark. Trong streaming phân tán, event có event time 10:03 có thể tới sau một event 10:06 vì mạng/partition. `takeWhile` sẽ dừng ở 10:06 và bỏ 10:03 tới muộn. Một engine event-time cần watermark, allowed lateness, key/window state và policy sửa kết quả rõ.

### Window đã phát chưa phải window không đổi

Một cửa sổ có thể fire on-time ở tổng 100 rồi nhận late correction thành 120. Nếu sink dùng snapshot, phải upsert version mới thay snapshot cũ, không cộng 100+120. Nếu dùng delta, phải nhận diện contribution ID và áp +20 đúng một lần. Đây là trạng thái nghiệp vụ/sink, không phải state đơn thuần của Java `sorted()`.

## 22. Phân tán: nơi đặt phép có trạng thái mới quyết định semantics

Trong xử lý phân tán, một operation như `map` có thể thực hiện độc lập trên các partition. Nhưng một operation `distinct` hoặc `sorted` **toàn cục** đòi phối hợp dữ liệu giữa các worker.

| Phép toán | Làm local từng worker có đủ để thay global không? | Điều kiện |
| --- | --- | --- |
| `map(normalize)` | Thường có thể | Hàm thuần, cùng rule version |
| `filter(isPaid)` | Thường có thể | Predicate độc lập, cùng policy |
| `flatMap(expand)` | Có thể | Fan-out đúng, identity/ordering theo contract |
| `distinct()` | Không luôn | Cùng value/ID có thể nằm ở nhiều worker |
| `sorted()` | Không luôn | Sort cục bộ không tạo thứ tự toàn cục |
| `limit(T)` | Không luôn | Local first-T của mỗi worker không tự là global first-T |
| `skip(T)` | Không luôn | Phụ thuộc prefix toàn cục |
| `takeWhile/dropWhile` | Không luôn | Cần encounter order/prefix toàn cục |
| `groupBy(key,sum)` | Có thể preaggregate local rồi merge | Phép merge associative, đủ state và chống duplicate |
| Top-T sau group | Local top-T không luôn đủ | Cần chứng minh pruning hoặc merge full group state |

### Shuffle cho phép tổng hợp đúng theo khóa

Có thể dùng `keyBy`/shuffle để các bản ghi cùng business key đến cùng owner, hoặc local combiner theo key rồi global merge. Nhưng phép cộng summary là associative/commutative **không đồng nghĩa idempotent**: nếu worker retry cùng partial, global merge hai lần sẽ double count.

Cần phân biệt `logicalContributionId` và `attemptId`, gắn checkpoint, outbox/sink và quyền owner/fencing nếu nghiệp vụ yêu cầu. Java Stream API một mình không quản lý các yếu tố đó.

### Global ordering có thể đắt

Nếu cần sort toàn bộ N records từ P worker, phải xác định comparator, partition boundaries và thứ tự merge. Nếu chỉ cần top-T theo một metric, một giải pháp distributed top-K có chứng minh upper bound có thể giảm dữ liệu, nhưng không được coi `parallelStream().sorted().limit(T)` trên từng máy là tương đương global sort/limit.

## 23. Đối soát kết quả: stateful stage không được làm mất đóng góp

Với một snapshot hữu hạn:

\[
N_{\text{raw}}
=N_{\text{duplicate}}
+N_{\text{rejected}}
+N_{\text{accepted}}
+N_{\text{other resolved/pending}},
\]

khi các nhóm đã được định nghĩa **loại trừ** theo một hợp đồng rõ ràng. Trong ví dụ Java ở mục 14:

\[
13=1_{\text{duplicate identical}}+
1_{\text{cancelled}}+
11_{\text{accepted PAID}}.
\]

Sau khi group theo `(region,currency)`, bốn group chứa tổng:

\[
\sum_{g\in\text{groups}}\mathrm{count}(g)=11.
\]

Cộng tiền **theo currency**:

\[
\sum_{\text{groups VND}}\mathrm{amountTotal}=525.00,
\]

\[
\sum_{\text{groups USD}}\mathrm{amountTotal}=5.00.
\]

Không cộng 525 VND + 5 USD thành “530 tiền” không có đơn vị. Nếu có tỷ giá, chỉ chuyển đổi với rule/time/rounding nhất quán.

### Với `flatMap` hoặc sliding window

Một input có thể tạo nhiều contributions. Khi đó `Σ groupCount` phải được so với **số đóng góp sau fan-out**, không phải số raw input. Một sự kiện thuộc ba cửa sổ trượt có thể đóng góp ba lần *theo định nghĩa*, không phải duplicate lỗi.

### Với `distinct()` theo toàn object

Nếu cùng event ID xuất hiện với amount khác nhau, `distinct()` không loại một trong hai vì record không equal. Đếm kết quả **sau `distinct()`** mà không đối chiếu ID/revision có thể che việc nhân doanh thu. Luôn phân biệt `record equality` với `logical event identity`.

### Với terminal collector chạy song song

Một collector đúng phải trả cùng kết quả ngữ nghĩa cho cùng input và hợp đồng; nhưng nếu dùng `double`, thứ tự cộng có thể làm kết quả lệch bit nhỏ do floating-point rounding. Với tiền, dùng decimal/fixed-point phù hợp; làm tròn ở đúng ranh giới nghiệp vụ.

## 24. Lỗi, side effect và tiến độ xử lý

Một pipeline Java Stream không tự ghi nhận `processed/committed/published` bền.

```text
Input fetched
 → map/filter/distinct/sorted trong JVM
 → terminal result computed
 → sink staged
 → sink committed
 → source checkpoint/ack
 → output published/visible
```

Một lỗi có thể xảy ra ở mỗi bước:

| Tình huống | Không được suy ra | Hành động phù hợp |
| --- | --- | --- |
| `map` ném do dữ liệu sai | Mọi input đều lỗi | Data validation/quarantine theo record |
| Predicate ném `NullPointerException` | Đó luôn là data error | Xác định contract và nguyên nhân bug/data |
| `distinct` dùng quá nhiều RAM | Chỉ cần thêm `parallel()` là hết | Thiết kế bounded dedup/state TTL/index |
| `sorted` OOM | Input xấu nên cứ bỏ record | External sort/top-T/chunking nếu hợp đồng cho |
| `peek` đã log | Sự kiện đã commit | Commit ledger/sink riêng |
| `forEach` gọi HTTP rồi timeout | Remote chắc chắn chưa nhận | Commit-unknown/idempotency/outbox |
| `collect` ra result trong RAM | Có output bền | Stage/transaction/manifest |
| Sink commit, checkpoint chưa ack | Có thể bỏ qua replay | Idempotent retry nếu nguồn phát lại |
| Worker bị rebalance | Attempt cũ không thể ghi nữa | Owner fencing và output version |
| Dữ liệu đến muộn | Event time sai | Window lateness/correction policy |

**Không đặt gửi email hoặc ghi DB bắt buộc trong `map/filter/peek`** rồi mong việc chạy lại pipeline an toàn. Với hậu xử lý, dùng outbox/durable intent và worker riêng; với dữ liệu chính, dùng transaction/sink protocol có xác nhận.

## 25. Bộ kiểm thử theo trạng thái và thứ tự

| Test | Dữ liệu/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| Nguồn rỗng | `List.of()` | Các phép thuần tạo kết quả rỗng đúng |
| Một phần tử | `filter/map` | Không tạo duplicate |
| `map` trên chuỗi có dấu cách | `" hcm "` | Canonical key theo rule |
| `filter` có prefix khác | 1,2,3,4,5 | Filter chọn mọi match |
| `limit` trước/sau filter | 1..6 | Hai kết quả có thể khác |
| `skip` trước/sau filter | 1..6 | Kiểm tra đúng vị trí |
| `takeWhile` vs filter | 1,2,3,1,4 | Prefix [1,2] khác [1,2,1] |
| `dropWhile` | 1,2,3,1,4 | [3,1,4] |
| `distinct` trên record giống | e04 lặp | Loại một duplicate theo equals |
| Cùng event ID khác amount | e04 v1/v2 | `distinct` giữ hai record; resolver phải xử lý |
| `distinct` trên unordered | Nhiều equal values | Không dựa vào phần tử đầu theo encounter order |
| `sorted` comparator tie | Hai amount bằng nhau | Tie-break ổn định |
| `sorted().limit` vs `limit().sorted` | Giá trị lớn ở cuối | Top-T khác prefix sort |
| `flatMap` nhiều output | Một event tạo ba tag | Đếm contribution sau fan-out |
| Stream chỉ có intermediate | Không terminal | Không dựa vào callback side effects |
| `peek().count()` | Nguồn known-size | Không dựa vào peek chạy mọi lần |
| Stream reuse | Hai terminal trên cùng stream | Nhận biết single-use |
| `parallelStream` ordered | Ordered list + distinct | Kết quả theo encounter order |
| `parallel forEach` ghi ArrayList | N lớn | Test nhận diện thiết kế sai/race |
| Stateful lambda shared HashSet | Parallel + replay | Test phơi bày non-interference/ordering issues |
| Stateful collector hợp lệ | Per-task accumulator | Số count/sum đúng |
| `groupingBy` giữ List | N lớn/K nhỏ | Nhận diện bộ nhớ O(N) |
| `counting` downstream | N lớn/K nhỏ | State O(K) và count đúng |
| Cardinality D≈N | Mỗi record khác | `distinct` state cao |
| Sorting N lớn | N tăng gấp đôi | Theo dõi CPU/heap/GC |
| `limit` trên infinite iterate | Filter có đủ match | Pipeline kết thúc |
| `sorted` trên infinite iterate | Nguồn vô hạn | Không thiết kế job chờ sort hoàn tất |
| Unordered + limit | Bỏ encounter order | Không đòi exact first-N |
| Event time lệch thứ tự | 10:06 rồi 10:03 | `takeWhile` không đại diện window |
| Currency khác nhau | VND/USD cùng region | Không cộng trộn |
| Duplicate xuyên partition | Cùng eventId ở worker khác | Local distinct không đủ |
| Partial retry | Cùng source range gửi hai lần | Không nhân global sum |
| Checkpoint mismatch | State cũ/offset mới | Phát hiện mất contribution |
| Window late correction | Snapshot cũ/mới | Upsert/delta không cộng hai snapshot |
| Quota đầy | Nhiều unique IDs | Backpressure/spill/fail rõ |
| Crash sau sink commit | Source ack chưa ghi | Replay idempotent, không double count |

### Những bất biến cốt lõi

1. **Không vi phạm non-interference:** behavioral parameters không sửa nguồn đang traversal hoặc shared state không được bảo vệ.
2. **Stateless stage có thể tái lập:** cùng event và cùng rule version cho cùng kết quả, không phụ thuộc lịch sử thread/clock.
3. **Stateful stage đúng semantics:** `distinct` theo equality, `sorted` theo comparator, `limit`/`skip` theo encounter order đã chọn.
4. **Đối soát logical contributions:** sau dedup/filter, số contribution được giải thích đầy đủ.
5. **Giữ đơn vị tiền:** count/sum theo currency/rule/window.
6. **Replay không nhân tác động:** cùng logical event/range/version không được cộng lại vào sink.
7. **Progress chỉ theo commit bền:** không ack nguồn dựa trên callback `map/filter/peek` hoặc `collect` trong RAM.
8. **Tài nguyên có giới hạn:** N, D, K, số active windows và flush/backpressure đều có budget.

## 26. Đo hiệu năng và quan sát hành vi thực tế

Không benchmark bằng cách chỉ in ra thời gian `map` mà bỏ qua terminal operation. Vì pipeline lazy, đoạn:

```java
long started = System.nanoTime();
Stream<Event> pipeline = events.stream()
    .filter(this::isPaid)
    .map(this::normalize);
long elapsed = System.nanoTime() - started;
```

không đo công việc transform các phần tử; nó chủ yếu đo việc dựng pipeline. Muốn đo **xử lý thực**, cần terminal operation và kiểm tra kết quả. Các hàm trên là API ứng dụng minh họa.

### Ba bộ tải quan trọng

1. **N lớn, D nhỏ:** 1 triệu events lặp nhiều giá trị, `distinct` có thể giảm mạnh output nhưng vẫn cần đọc input; state gần D.
2. **N lớn, D≈N:** hầu hết event unique, `distinct` giữ state lớn và giảm ít output.
3. **N lớn, cần top-T với T rất nhỏ:** so `sorted().limit(T)` với bounded heap trên cùng snapshot và comparator/tie-break.

Với `parallelStream`, đo cả tuần tự và song song; thay đổi N, kích thước phần tử, chi phí lambda, core count, GC và tỷ lệ key trùng. **Không so thời gian mà thiếu so kết quả**, vì bỏ order hoặc thay semantics có thể khiến thuật toán “nhanh” nhưng sai.

### Metric gợi ý

| Metric | Vai trò |
| --- | --- |
| `input_records_total` | Logical input theo scope/snapshot |
| `filter_rejected_total` | Bản bị loại theo policy |
| `distinct_input_total` và `distinct_output_total` | Mức giảm theo equality |
| `duplicate_conflict_total` | Cùng business ID khác payload/revision |
| `distinct_state_bytes` (nếu đo được) | Chi phí uniqueness tracking |
| `sort_input_count`, `sort_duration_seconds` | Chi phí full sort |
| `top_t_selected_count` | Kết quả được giữ theo rank |
| `group_key_count` | Cardinality terminal summary |
| `stream_processing_duration_seconds` | Chỉ đo khi có terminal |
| `allocation_rate`, `gc_pause_seconds` | Chi phí object/heap |
| `parallel_task_count`, `coordination_time` | Overhead song song khi instrument được |
| `checkpoint_lag`, `replay_attempts_total` | Đối chiếu processing và durability |
| `window_state_bytes`, `watermark_lag` | Application state/event-time progress |
| `sink_committed_unique_total` | Business effect đã ghi bền |
| `reconciliation_amount_gap_by_currency` | Phát hiện sai tiền |

Không dùng `eventId` làm label cho mọi time-series vì cardinality sẽ nổ. Giữ thông tin từng event trong audit/trace có kiểm soát retention và quyền truy cập.

## 27. Những nhầm lẫn cần tránh

| Khẳng định sai | Cách hiểu đúng |
| --- | --- |
| “Mọi intermediate operation đều stateless.” | `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, `dropWhile` là stateful |
| “Stateful nghĩa là luôn lưu O(N) phần tử.” | `limit`/`skip` có thể dùng counter; `distinct` phụ thuộc D, `sorted` thường lớn |
| “`map` có biến local nên là stateful operation.” | Biến local mỗi lời gọi không làm bản chất `map` thành stateful |
| “`filter(seen.add)` tương đương `distinct`.” | Stateful predicate phá stateless/non-interference, đặc biệt khi parallel/replay |
| “`AtomicInteger` làm mọi stateful lambda an toàn.” | Atomicity không tạo encounter-order/determinism |
| “`distinct()` khử trùng lặp theo event ID.” | Nó dùng object equality, không hiểu business identity |
| “`sorted().limit(3)` dừng đọc sau ba phần tử.” | Sort cần xét phần tử phía sau để xác định top 3 |
| “`filter` và `takeWhile` giống nhau.” | Filter mọi match; takeWhile lấy prefix |
| “`takeWhile` trên event time thay watermark.” | Không; event đến lệch thứ tự/late data cần state và policy |
| “`parallelStream` luôn nhanh hơn.” | Stateful coordination và overhead có thể chậm hơn |
| “`unordered()` chỉ tối ưu, không đổi kết quả.” | Có thể đổi phần tử được `limit`/`findAny` chọn |
| “`peek` chắc chắn chạy mỗi record.” | Không được dựa vào side effect của peek cho logic nghiệp vụ |
| “Collector có state là sai.” | Reduction state do collector quản lý hợp lệ nếu đúng contract |
| “`groupingBy` mặc định chỉ giữ số lượng.” | Mặc định tạo `Map<K,List<T>>`, giữ các phần tử |
| “`Stream<T>` tự là event streaming engine.” | Không có checkpoint/watermark/distributed shuffle tự động |
| “Count sau `distinct` bằng số unique business events.” | Chỉ đúng nếu equality khớp business identity đã xác minh |
| “Chỉ cần local distinct trong từng partition.” | Duplicate có thể xuất hiện xuyên partition |
| “Có output trong RAM nghĩa đã publish.” | Cần sink commit/manifest/version và source progress an toàn |

## 28. Bài tập vận dụng

Một hệ thống DATA_PROCESSING nhận 50 triệu payment events/ngày qua 16 partition. Mỗi event có:

```text
tenantId, eventId, revision, status, region, currency,
amount, eventTime, sourcePartition, sourceOffset
```

Dữ liệu có duplicate replay, correction cùng event ID khác revision, late events, hot keys và tham chiếu khách hàng thay đổi theo phiên bản. Bạn cần tính số giao dịch/doanh thu theo `(tenantId,region,currency,5-minute-window)`, xuất top 10 nhóm và bảo toàn kết quả khi retry.

Thực hiện:

1. Đánh dấu **stateless/stateful intermediate operations** trong pipeline chuẩn hóa → filter → distinct → sorted → limit, giải thích state cần giữ theo từng bước.
2. Phân biệt `map` stateless với một mapper tự tăng biến global; phân tích tại sao song song/replay có thể cho kết quả khác.
3. Viết Java 17 dùng `map/filter/flatMap` cho dữ liệu có fan-out, đo số contribution sau từng stage.
4. So `filter(p)`, `takeWhile(p)` và `dropWhile(p)` trên dãy có một phần tử không thỏa rồi lại có phần tử thỏa.
5. Chứng minh bằng ví dụ `filter(even).limit(3)` khác `limit(3).filter(even)`.
6. Tạo hai records cùng `eventId` nhưng khác amount; dùng `distinct()` và giải thích vì sao cần resolver theo `revision`.
7. Viết dedup theo `(tenant,eventId,revision)` với `Map.putIfAbsent` và conflict policy; không dùng `filter(seen.add)` làm lối tắt.
8. Viết chương trình `sorted(comparator).limit(10)` và một bounded heap top-10; so tập kết quả, tie-break, CPU/heap trên cùng snapshot.
9. So `parallelStream().distinct().toList()` với sequential trên ordered source; kiểm tra đúng output và đo overhead.
10. Giải thích tại sao `unordered().limit(10)` không thay `limit(10)` khi cần “mười bản ghi đầu của file”.
11. Xây collector `(sum,count)` để tính average đúng; không gộp trực tiếp average của hai worker.
12. Dùng `groupingBy(key,counting())` rồi so với `groupingBy(key)`, đo lượng retained records khi N lớn và K nhỏ.
13. Thiết kế event-time window cho stream đến muộn, không dùng `takeWhile(eventTime<cutoff)` làm watermark.
14. Thiết kế TTL của dedup state phù hợp source replay horizon và allowed lateness.
15. Chia input cho bốn worker, local aggregate rồi global merge; phát hiện trường hợp local `distinct` chưa đủ vì duplicate xuyên worker.
16. Thiết kế checkpoint/source offset, sink idempotency và partial identity để worker retry không nhân tổng.
17. Tạo fault injection khi sink commit thành công nhưng acknowledgment thất lạc; kiểm chứng replay giữ nguyên business result.
18. Đo workload N lớn/D nhỏ, D≈N và hot key, ghi nhận trạng thái `distinct`, sort memory, p95/p99, GC và backpressure.
19. Thiết kế metric đối soát số record/filter/dedup/contribution/group và tổng tiền theo currency.
20. Viết một *decision record* ngắn: khi nào dùng Java Stream pipeline thuần, khi nào tách stage vì state/durability, khi nào dùng external sort, keyed state backend hoặc engine phân tán.

**Tiêu chí hoàn thành:** reviewer có thể nói chính xác **operation nào cần state và vì sao, lambda có vi phạm stateless/non-interference không, order/short-circuit làm thay đổi kết quả ra sao, memory/state được giới hạn thế nào, và replay/checkpoint có giữ đúng doanh thu hay không**.

## Ghi nhớ

**Trong Java Stream, `map`, `filter` và `flatMap` là các phép toán trung gian không trạng thái; `distinct`, `sorted`, `limit`, `skip`, `takeWhile` và `dropWhile` là các phép toán trung gian có trạng thái.** Stateful không có nghĩa luôn giữ toàn bộ dữ liệu: `limit` theo prefix, `distinct` nhớ các giá trị khác nhau, còn `sorted` thường cần quan sát toàn tập. Tính lazy và short-circuit quyết định phần tử nào thực sự được xử lý; encounter order và `unordered` quyết định semantics của các phép lấy prefix hoặc tìm phần tử.

**Phân biệt phép toán có trạng thái với lambda có state bên ngoài.** Không viết `filter` phụ thuộc một `HashSet` chia sẻ rồi cho rằng nó tương đương `distinct` hoặc tự động đúng trên `parallelStream`. Nếu cần dedup theo business ID/revision, hãy thiết kế key, resolver, ownership và checkpoint có chủ đích. Trạng thái của `Collectors.groupingBy` hay keyed/window state là những tầng khác nhau, với quy tắc về merge/durability riêng.

Trong DATA_PROCESSING, một pipeline đáng tin không chỉ đúng ở `Stream.toList()`: nó cần đối soát số đóng góp theo khóa và currency, giữ đúng event time, tránh local/global duplicate, điều tiết bộ nhớ và công bố output theo sink/transaction/manifest. **Chỉ tối ưu thứ tự phép toán hoặc bật parallel khi có bằng chứng rằng kết quả nghiệp vụ vẫn đúng và trạng thái vẫn có thể khôi phục an toàn.**

