# Bảo toàn thứ tự đầu ra khi tác vụ hoàn thành khác thứ tự

> **Chương:** Đồng thời và song song  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời kiểm soát trạng thái, cửa sổ thời gian, backpressure, lỗi và tính đúng đắn của kết quả.

Một chương trình đọc sáu giao dịch từ file theo thứ tự A, B, C, D, E, F. Để tăng tốc, chương trình gửi mỗi giao dịch cho một worker xử lý: parse JSON, chuẩn hóa khóa, tra bảng tham chiếu, tính số tiền và kiểm tra trạng thái. Worker xử lý B hoàn tất sau 5 ms; worker xử lý A phải gọi một nguồn dữ liệu chậm và hoàn tất sau 100 ms. Nếu mỗi worker tự ghi ngay kết quả khi nó hoàn thành, tập đầu ra có thể bắt đầu bằng B rồi C rồi A, **khác thứ tự dữ liệu gốc**.

Điều này không phải lúc nào cũng sai. Nếu chỉ cần tổng doanh thu, nhiều phép tổng hợp cho phép xử lý song song và kết hợp kết quả mà không cần giữ thứ tự từng giao dịch. Nhưng nếu đầu ra là file đối soát theo thứ tự nguồn, log áp dụng các thao tác cập nhật tuần tự cho một tài khoản, hoặc một consumer phải xác nhận **tiền tố offset liên tục**, thứ tự có thể là một phần của **hợp đồng nghiệp vụ**.

**Ý chính:** chạy song song không bắt buộc công bố kết quả theo thứ tự hoàn thành. Hãy tách **thứ tự xử lý/hoàn thành** khỏi **thứ tự công bố**, gán khóa thứ tự ổn định ngay khi nhận dữ liệu, cho worker xử lý độc lập, rồi hợp nhất theo khóa đó. Đồng thời phải thiết kế cho bản ghi bị lọc, lỗi, retry, timeout và giới hạn bộ nhớ; chỉ dùng `sorted()` hoặc `synchronized` ở cuối không đủ trong mọi trường hợp.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt *encounter order*, *submission order*, *start order*, *completion order*, *emission order* và *commit/acknowledgment order*.
2. Xác định lúc nào cần thứ tự toàn cục, thứ tự theo một khóa hoặc theo một partition; lúc nào không cần thứ tự để tận dụng song song.
3. Giải thích hành vi của Java Stream API: `parallelStream`, `map`, `toList`, `forEach`, `forEachOrdered`, `unordered`, `sorted` và `findFirst`.
4. Dùng Java 17 `ExecutorService`, `ExecutorCompletionService`, `Future`, `TreeMap` và sequence index để nhận tác vụ theo thứ tự hoàn thành nhưng xuất kết quả theo thứ tự đầu vào.
5. Thiết kế **bounded reorder buffer**, kiểm soát head-of-line blocking, backpressure và giới hạn tác vụ đang chờ.
6. Quy định cách giữ chỗ thứ tự cho bản ghi bị loại, bản ghi lỗi, fan-out một-nhiều, retry và cancellation.
7. Phối hợp trật tự đầu ra với event time, checkpoint per partition, sink idempotent/transactional và cơ chế phân tán.
8. Kiểm chứng thứ tự bằng bất biến, fault injection, đối soát số lượng và metric về chỗ trống chưa hoàn tất.

## 2. Có nhiều “thứ tự”; phải chọn đúng thứ tự nghiệp vụ

Một tác vụ có thể có nhiều mốc quan sát khác nhau:

| Thứ tự | Cách xác định | Có chắc giống thứ tự input không? |
| --- | --- | --- |
| **Encounter order** | Thứ tự được xác định của nguồn, ví dụ vị trí trong `List` | Có nếu nguồn có định nghĩa thứ tự |
| **Submission order** | Thứ tự đưa công việc vào executor | Có thể theo input nếu code chủ động gửi như vậy |
| **Start order** | Thứ tự worker thực sự bắt đầu chạy | Không; chịu ảnh hưởng scheduler và thread pool |
| **Completion order** | Thứ tự tác vụ xử lý xong và trả kết quả | Không; phụ thuộc thời gian xử lý |
| **Emission order** | Thứ tự một bộ phối hợp công bố kết quả | Có thể bảo toàn input nếu thiết kế bộ sắp lại |
| **Commit order** | Thứ tự sink xác nhận ghi bền | Không tự động bằng emission order nếu ghi bất đồng bộ |
| **Acknowledgment order** | Thứ tự hệ thống xác nhận tiến độ nguồn | Phải theo giao thức nguồn và các kết quả đã bền vững |

Ví dụ:

```text
Thứ tự input:         A   B   C   D   E
Sequence:             0   1   2   3   4
Thời gian chạy (ms): 90  10  30   5  20
Completion order:     B   C   D   E   A    (một lịch chạy có thể xảy ra)
Output yêu cầu:       A   B   C   D   E
```

Không có quy luật chung rằng hoàn thành theo submission order. Ngay cả khi số worker cố định, scheduler hệ điều hành, bộ nhớ đệm, thời gian GC, cache, I/O, retry và phân bố khóa đều có thể làm thứ tự hoàn thành thay đổi qua mỗi lần chạy.

### Encounter order phải thật sự tồn tại

Một `List`, array hoặc nguồn file được đọc tuần tự có thể cung cấp thứ tự encounter rõ ràng. Nhưng duyệt `HashSet` hoặc `HashMap.entrySet()` không cho thứ tự nghiệp vụ đã được bảo đảm. Nếu người dùng đòi đầu ra “theo thời gian sự kiện”, đừng gán index dựa trên thứ tự duyệt ngẫu nhiên của map và gọi đó là thứ tự thời gian.

Với broker có nhiều partition, offset thường có thứ tự **bên trong từng partition**, không phải thứ tự toàn cục giữa các partition. Một `sequence` lấy từ partition 0 không thể so trực tiếp với sequence của partition 1 mà không có giao thức gộp riêng.

## 3. Khi nào phải bảo toàn thứ tự và khi nào có thể bỏ?

| Công việc | Loại thứ tự thường cần | Lý do |
| --- | --- | --- |
| Chuyển đổi CSV/JSON một-một để xuất file khớp dòng nguồn | Encounter order toàn batch | Dễ đối chiếu từng vị trí đầu vào và đầu ra |
| Cập nhật số dư của **một tài khoản** bằng lệnh có thứ tự | Thứ tự theo `accountId` và sequence | Một số phép cập nhật không giao hoán |
| Bản cập nhật trạng thái đơn hàng có revision | Thứ tự theo khóa hoặc resolver revision xác định | Tránh phiên bản cũ ghi đè mới |
| Tổng `BigDecimal` theo khu vực, chỉ cần kết quả cuối | Không cần thứ tự record khi phép gộp đúng hợp đồng | Tận dụng parallel aggregation |
| Chọn “event mới nhất” | Thứ tự theo timestamp/sequence + tie-break | Arrival/completion order không quyết định newest |
| Đọc Kafka-like một partition, commit offset | Tiền tố offset liên tục | Không được ack qua khoảng trống chưa hoàn tất |
| Tổng hợp event-time window | Thứ tự event time chỉ ở nơi hợp đồng yêu cầu | Watermark/lateness khác completion order |
| Ghi audit theo đúng thứ tự nguồn | Thứ tự phát **và** commit quan sát được | Chỉ sắp các object trong RAM chưa đủ |
| Join với bảng tham chiếu | Tùy hợp đồng output | Join một-nhiều có thể có nhiều kết quả trên một record |
| Thống kê đếm theo key | Có thể không cần encounter order | Group count có thể merge, nhưng source version phải nhất quán |

**Không ép toàn bộ hệ thống vào thứ tự toàn cục nếu nghiệp vụ chỉ cần thứ tự theo key.** Chờ một task chậm ở HCM trước khi công bố mọi kết quả của HN có thể giảm throughput mà không mang lại giá trị. Có thể dùng nhiều hàng đợi theo key/partition và giữ thứ tự riêng từng hàng.

Ngược lại, nếu yêu cầu là một báo cáo duy nhất **sắp theo thời điểm sự kiện toàn cầu**, chỉ giữ thứ tự trong từng partition vẫn chưa đủ; cần định nghĩa tie-break và điều kiện biết khi nào không còn sự kiện thời gian cũ hơn.

## 4. Tính chất của Stream API trên Java 17

Java Stream phân biệt nguồn có encounter order và không có encounter order. Một số terminal operation tôn trọng encounter order, một số không bảo đảm thứ tự callback.

### 4.1. `parallelStream().map(...).toList()`

```java
import java.util.List;
import java.util.Locale;

List<String> input = List.of("a", "b", "c");

List<String> output = input.parallelStream()
    .map(value -> value.toUpperCase(Locale.ROOT))
    .toList();

// output là [A, B, C] theo encounter order.
```

Nguồn `List` có thứ tự. Với `map` độc lập, Stream implementation có thể xử lý các phần tử ở nhiều thread, nhưng `toList()` của ordered stream tạo kết quả theo encounter order. **Không kết luận rằng callback xử lý A chắc chắn chạy trước B.** Bảo đảm ở đây là thứ tự kết quả, không phải thứ tự thực thi của lambda.

Trên Java 17, `Stream.toList()` trả list không cho thay đổi cấu trúc. Đây là snapshot kết quả theo API, nhưng nếu các phần tử bên trong là object mutable thì bản thân chúng vẫn có thể bị sửa qua tham chiếu khác.

### 4.2. `forEach` khác `forEachOrdered`

```java
input.parallelStream().forEach(System.out::println);
// Có thể in b, c, a; không được dựa vào thứ tự quan sát.

input.parallelStream().forEachOrdered(System.out::println);
// Với ordered stream: các callback được thực hiện
// theo encounter order.
```

`forEachOrdered` bảo đảm hành động tôn trọng encounter order khi stream có thứ tự. Tuy vậy, nó có thể hạn chế độ song song và tạo **head-of-line blocking** ở giai đoạn phát kết quả; không có nghĩa upstream không chạy song song.

**Quan trọng:** `forEachOrdered` không tự bảo đảm ghi DB/HTTP **bền vững đúng thứ tự** nếu callback chỉ gửi request bất đồng bộ rồi trả về. Khi callback kết thúc, việc ghi remote có thể chưa commit. Hợp đồng phải quy định điểm xác nhận của sink.

### 4.3. `unordered()`, `findFirst()` và `findAny()`

```java
var first = input.parallelStream()
    .findFirst(); // Theo encounter order nếu nguồn ordered.

var any = input.parallelStream()
    .findAny();   // Không phải lời hứa phần tử đầu tiên.
```

`unordered()` thể hiện việc **bỏ ràng buộc encounter order** cho phần downstream nơi có thể; nó không phải phép shuffle có chủ ý, nhưng các operation sau không còn phải giữ thứ tự trước đó.

```java
var values = input.parallelStream()
    .unordered()
    .map(String::toUpperCase)
    .toList();
```

Nếu hợp đồng output yêu cầu thứ tự ban đầu, đừng dùng `unordered()` rồi dựa vào kết quả thử nghiệm tình cờ trùng thứ tự.

### 4.4. `sorted`, `distinct`, `groupingBy`

- `sorted(comparator)` có thể xác lập thứ tự theo comparator. Với ordered stream, phép sort của Stream có bảo đảm **stable** (các phần tử comparator coi là bằng nhau giữ tương quan encounter order); nguồn unordered không được bảo đảm như vậy.
- `distinct()` trên ordered stream giữ lần xuất hiện đầu của các phần tử bằng nhau theo `equals`, nhưng việc dedup theo event ID/payload/revision phải có logic nghiệp vụ riêng.
- `Collectors.groupingBy` thường trả một `Map` mà contract **không bảo đảm** thứ tự iteration. Không được gán “thứ tự đầu ra” bằng việc duyệt `entrySet()` của một map không được yêu cầu có thứ tự.
- `Collectors.toMap` cũng không mặc nhiên tạo `LinkedHashMap`; nếu cần thứ tự theo khóa, hãy sort kết quả hoặc cung cấp map factory và comparator phù hợp.
- `map`, `filter`, `flatMap` trong pipeline có encounter order phải được hiểu theo hợp đồng stream; side effect và kết quả đã lọc không được coi là một-một theo index nếu không có mapping/decision rõ.

### Khi nào dùng Stream, khi nào cần executor?

Với biến đổi stateless, hữu hạn, đầu vào `List` và chỉ cần một `List` đầu ra cùng thứ tự, `parallelStream().map(...).toList()` thường là lựa chọn ngắn gọn.

Nếu cần:

- Điều khiển rõ số task in-flight.
- Nhận callback theo completion order.
- Retry từng record.
- Giới hạn bộ đệm do task chậm.
- Quản lý timeout, cancellation và công bố tuần tự vào sink.
- Gắn checkpoint/sequence với nguồn.

thì mô hình worker pool + coordinator/reorder buffer có thể làm chính sách hiển thị rõ hơn. Không tự xây scheduling phức tạp nếu framework hiện có đã cung cấp operator giữ thứ tự đúng ngữ nghĩa.

## 5. Vì sao dùng `synchronized` để sửa thứ tự thường không đủ?

Giả sử nhiều task thực hiện:

```java
synchronized (writer) {
    writer.write(result);
}
```

Đồng bộ này có thể ngăn hai thread ghi đồng thời vào cùng writer, nhưng **thread nào lấy lock trước không nhất thiết có index đầu vào nhỏ nhất**. Nếu worker B hoàn tất trước worker A, B vẫn có thể lấy lock trước và ghi ra trước. `synchronized` bảo vệ critical section, không tự tạo trình tự nghiệp vụ.

Tương tự, `ConcurrentLinkedQueue` bảo đảm một số thao tác queue thread-safe, nhưng nếu worker tự `add(result)` khi xong, thứ tự queue là thứ tự hoàn thành, **không phải** encounter order.

Giải pháp đúng thường tách hai vai trò:

- **Workers:** làm những việc có thể song song, trả kết quả cùng một khóa thứ tự.
- **Coordinator/emitter:** chỉ công bố khi đã có **kết quả terminal của vị trí kế tiếp** cần phát.

## 6. Mô hình sequence và reorder buffer

Gán một sequence tăng dần tại ranh giới dữ liệu **đã xác định thứ tự**:

```text
Input:
  sequence 0 -> A
  sequence 1 -> B
  sequence 2 -> C
  sequence 3 -> D
  sequence 4 -> E

Workers hoàn tất:
  B(1)  D(3)  C(2)  A(0)  E(4)

Ready buffer:
  sau B(1): {1:B}, đang chờ 0
  sau D(3): {1:B, 3:D}, đang chờ 0
  sau C(2): {1:B, 2:C, 3:D}, đang chờ 0
  sau A(0): có thể phát 0, 1, 2, 3 liên tiếp
  sau E(4): phát 4
```

Dữ liệu gắn sequence phải tồn tại cùng kết quả:

```java
record IndexedResult(
    long sequence, String eventId, String normalizedValue
) {}
```

Khi một worker hoàn thành:

1. Đặt kết quả vào buffer theo `sequence`.
2. Kiểm tra `sequence` có phải vị trí đang chờ `nextToEmit` không.
3. Trong khi buffer chứa vị trí `nextToEmit`, lấy ra và phát, rồi tăng `nextToEmit`.
4. Không phát vị trí lớn hơn khi còn lỗ hổng nhỏ hơn, nếu yêu cầu thứ tự toàn cục.

Đối với dữ liệu hữu hạn có index nguyên liên tiếp, `TreeMap<Long,Result>` hoặc mảng/slot theo index có thể làm buffer. Không dùng `PriorityQueue` mà chỉ lấy phần tử nhỏ nhất rồi phát ngay: nếu phần tử nhỏ nhất **đã hoàn thành** là 1 nhưng sequence 0 chưa xong, không được phát 1.

### Bất biến cần duy trì

Gọi `nextToEmit` là sequence nhỏ nhất chưa công bố:

\[
\forall i < \mathrm{nextToEmit},\quad
i\ \text{đã có quyết định cuối và được phát theo hợp đồng}.
\]

Với tập kết quả có sequence tăng, emitter chỉ phát `i` khi mọi `j<i` trong cùng phạm vi đã được xử lý/phân loại và phát trước đó.

**Có chỗ trống, không có nghĩa dữ liệu bị mất.** Chỗ trống có thể là task chậm, retry hoặc đang chờ commit. Nhưng một chỗ trống không thể bị bỏ qua chỉ vì muốn tăng throughput mà không có quyết định terminal hợp lệ.

## 7. Head-of-line blocking và giới hạn bộ đệm

Nếu task sequence 0 chậm trong khi 1–999.999 xong, một reorder buffer không giới hạn có thể giữ gần một triệu kết quả chờ số 0. Đây là **head-of-line blocking**: một phần tử sớm làm chậm công bố của toàn đoạn sau.

Một thiết kế thường gặp chỉ giới hạn `maxInFlight=100` — số task hiện đang chạy/đợi — nhưng **chưa đủ**. Khi task 1 hoàn tất, scheduler lập tức nạp task mới, còn kết quả 1 được giữ trong buffer. Nếu task 0 tiếp tục chậm, nhiều task mới có thể hoàn tất và buffer vẫn tăng.

### Giới hạn đúng: số vị trí đã gửi nhưng chưa phát

Với input sequence liên tiếp, hãy giữ:

\[
\text{nextToSubmit}-\text{nextToEmit}\le B
\]

trong đó `B` là số **vị trí chưa được phát tối đa**, bao gồm cả task đang chạy **và** kết quả đã xong nhưng đang chờ.

Bảng đánh đổi:

| Chính sách | Lợi ích | Rủi ro |
| --- | --- | --- |
| Không giới hạn input đã gửi | Dễ tận dụng worker khi một task chậm | Reorder buffer và queue có thể tăng vô hạn |
| Chỉ giới hạn task đang chạy | Chặn số worker/HTTP request hoạt động | Không chặn số result đã xong đang chờ emit |
| Giới hạn `submitted - emitted ≤ B` | Giới hạn tổng vị trí outstanding, cả buffered result | Có thể giảm sử dụng CPU khi vướng head-of-line |
| Tăng B | Tăng độ song song và khả năng che giấu task chậm | Tăng peak RAM, retry pressure và độ trễ kết quả |
| Giữ thứ tự theo key/partition | Key nóng/chậm ít ảnh hưởng key khác | Không tạo thứ tự toàn cục giữa các key |
| Bỏ yêu cầu thứ tự nếu không cần | Throughput và latency có thể tốt hơn | Không phù hợp các contract cần thứ tự nguồn |

Nếu `B=3`, ban đầu có thể gửi 0,1,2. Dù 1 và 2 xong, vẫn không gửi 3 khi 0 chưa được phát, vì `nextToSubmit-nextToEmit=3`. Điều này làm chậm nạp thêm nhưng **bảo vệ giới hạn RAM/queue**.

Tùy SLA, có thể chuyển một task chậm sang hàng retry **có vị trí giữ chỗ** hoặc dùng per-key ordering. Nhưng không đánh dấu một tác vụ chưa hoàn tất thành success hoặc tự bỏ nó để làm cho con trỏ tăng.

## 8. Java 17: nhận theo completion order, xuất theo input order

Ví dụ hoàn chỉnh sử dụng:

- `ExecutorService` và `ExecutorCompletionService` để thực thi tác vụ song song và nhận kết quả **theo thứ tự hoàn tất**, không theo input.
- Index được gán từ `List` có encounter order ổn định.
- `TreeMap<Integer,Result>` giữ kết quả đã xong đang chờ vị trí đầu tiên.
- `nextToSubmit-nextToEmit < maxOutstanding` để giữ giới hạn số vị trí chưa phát.
- Mỗi bản ghi tạo **một quyết định terminal**: `SUCCESS`, `REJECTED` hoặc `FAILED`. Cả rejected/failed đều chiếm vị trí để con trỏ có thể đi tiếp.
- Một danh sách kết quả cuối và danh sách giá trị được chấp nhận, **theo input order**.
- Task chỉ mô phỏng xử lý dữ liệu với độ trễ khác nhau, không ghi DB hoặc state dùng chung.

Lưu vào `OrderedParallelResultsDemo.java` và chạy bằng Java 17+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

public class OrderedParallelResultsDemo {
    enum Disposition {
        SUCCESS, REJECTED, FAILED
    }

    record Input(String id, String raw, long delayMs) {
        Input {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(raw, "raw");
            if (id.isBlank() || delayMs < 0) {
                throw new IllegalArgumentException("Bad input");
            }
        }
    }

    record Result(
        int index,
        String id,
        Disposition disposition,
        String value,
        String reason
    ) {
        Result {
            if (index < 0) {
                throw new IllegalArgumentException("Negative index");
            }
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Report(
        List<Result> ordered,
        List<Integer> completionOrder,
        int peakReady,
        int maxOutstanding
    ) {
        Report {
            ordered = List.copyOf(ordered);
            completionOrder = List.copyOf(completionOrder);
            if (peakReady > maxOutstanding) {
                throw new IllegalArgumentException(
                    "Reorder buffer exceeded limit");
            }
        }

        List<String> acceptedValues() {
            return ordered.stream()
                .filter(r -> r.disposition()
                    == Disposition.SUCCESS)
                .map(Result::value)
                .toList();
        }

        Map<Disposition, Long> counts() {
            return ordered.stream().collect(
                Collectors.groupingBy(
                    Result::disposition,
                    Collectors.counting()
                )
            );
        }
    }

    static Result process(int index, Input input)
        throws InterruptedException {

        // Giả lập việc parse/lookup mất thời gian không đều.
        Thread.sleep(input.delayMs());

        String normalized = input.raw().strip()
            .toUpperCase(Locale.ROOT);

        if (normalized.isEmpty() ||
                normalized.equals("SKIP")) {
            return new Result(
                index, input.id(),
                Disposition.REJECTED,
                null, "POLICY_SKIP"
            );
        }

        if (!normalized.matches("[A-Z]+")) {
            return new Result(
                index, input.id(),
                Disposition.FAILED,
                null, "INVALID_PAYLOAD"
            );
        }

        return new Result(
            index, input.id(),
            Disposition.SUCCESS,
            normalized, "ACCEPTED"
        );
    }

    static Report run(
        List<Input> raw,
        int workerCount,
        int maxOutstanding
    ) throws InterruptedException, ExecutionException {

        List<Input> input = List.copyOf(
            Objects.requireNonNull(raw, "raw"));

        if (workerCount < 1 ||
                maxOutstanding < workerCount) {
            throw new IllegalArgumentException(
                "Require 1 <= workers <= maxOutstanding");
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(workerCount);
        CompletionService<Result> completions =
            new ExecutorCompletionService<>(pool);

        // Coordinator duy nhất sở hữu ready và counters.
        TreeMap<Integer, Result> ready = new TreeMap<>();
        List<Result> ordered = new ArrayList<>(input.size());
        List<Integer> completionOrder =
            new ArrayList<>(input.size());

        int nextSubmit = 0;
        int nextEmit = 0;
        int inFlight = 0;
        int peakReady = 0;
        boolean normalCompletion = false;

        try {
            while (nextEmit < input.size()) {
                // Cửa sổ giới hạn MỌI vị trí chưa emit,
                // không chỉ giới hạn task đang chạy.
                while (nextSubmit < input.size()
                        && nextSubmit - nextEmit
                            < maxOutstanding) {

                    final int index = nextSubmit;
                    final Input item = input.get(index);

                    Callable<Result> task =
                        () -> process(index, item);

                    completions.submit(task);
                    nextSubmit++;
                    inFlight++;
                }

                if (inFlight == 0) {
                    throw new IllegalStateException(
                        "Missing completion");
                }

                // Nhận tác vụ hoàn tất bất kỳ.
                Result result = completions.take().get();
                inFlight--;

                if (result.index() < nextEmit ||
                        result.index() >= nextSubmit ||
                        ready.putIfAbsent(
                            result.index(), result) != null) {
                    throw new IllegalStateException(
                        "Duplicate or unexpected result index");
                }

                completionOrder.add(result.index());
                peakReady = Math.max(
                    peakReady, ready.size());

                // Chỉ phát TIỀN TỐ liên tục theo index.
                while (true) {
                    Result next = ready.remove(nextEmit);
                    if (next == null) {
                        break;
                    }
                    ordered.add(next);
                    nextEmit++;
                }
            }

            normalCompletion = true;
            return new Report(
                ordered,
                completionOrder,
                peakReady,
                maxOutstanding
            );
        } finally {
            if (normalCompletion) {
                // Đã nhận toàn bộ N completion.
                pool.shutdown();
            } else {
                // Task demo xử lý interrupt hợp tác tại sleep.
                pool.shutdownNow();
            }
        }
    }

    static void check(boolean ok, String why) {
        if (!ok) {
            throw new AssertionError(why);
        }
    }

    public static void main(String[] args)
        throws InterruptedException, ExecutionException {

        List<Input> input = List.of(
            new Input("e0", " one ", 90),
            new Input("e1", "skip", 5),
            new Input("e2", "two", 20),
            new Input("e3", "bad#", 5),
            new Input("e4", "three", 15),
            new Input("e5", "four", 5)
        );

        Report result = run(input, 3, 3);

        check(result.ordered().size() == input.size(),
            "Every input needs one terminal result");

        for (int index = 0; index < input.size(); index++) {
            check(result.ordered().get(index).index() == index,
                "Output order differs from encounter order");
            check(result.ordered().get(index).id()
                    .equals(input.get(index).id()),
                "Wrong input/output pairing");
        }

        check(result.acceptedValues().equals(
                List.of("ONE", "TWO", "THREE", "FOUR")),
            "Accepted output order is wrong");

        Map<Disposition, Long> counts = result.counts();
        check(counts.get(Disposition.SUCCESS) == 4L,
            "Wrong success count");
        check(counts.get(Disposition.REJECTED) == 1L,
            "Wrong rejected count");
        check(counts.get(Disposition.FAILED) == 1L,
            "Wrong failed count");

        check(result.peakReady() <= 3,
            "Exceeded ready buffer bound");

        // Replay cùng input: thứ tự completion có thể khác,
        // nhưng thứ tự và quyết định cuối không đổi.
        Report replay = run(input, 3, 3);
        check(result.ordered().equals(replay.ordered()),
            "Output changed on replay");

        System.out.println(
            "Completion order (may vary): " +
            result.completionOrder());
        System.out.println(
            "Ordered indices: " +
            result.ordered().stream()
                .map(Result::index).toList());
        System.out.println(
            "Accepted: " + result.acceptedValues());
        System.out.println(
            "Reconciled: 4 success, 1 rejected, 1 failed");
        System.out.println("Ordered output: PASS");
    }
}
```

Các dòng kết quả **ổn định** phải bao gồm:

```text
Ordered indices: [0, 1, 2, 3, 4, 5]
Accepted: [ONE, TWO, THREE, FOUR]
Reconciled: 4 success, 1 rejected, 1 failed
Ordered output: PASS
```

Dòng `Completion order (may vary)` có thể khác nhau tùy hệ điều hành, JVM và lịch thread. Không được đưa một permutation cụ thể thành assertion của bài test; mục tiêu là **đầu ra bảo toàn thứ tự dù completion order thay đổi**.

### 8.1. Vì sao bộ đệm có giới hạn?

Tại mọi thời điểm, `nextSubmit` là số vị trí đầu vào đã gửi, còn `nextEmit` là số vị trí đầu tiên chưa được công bố. Hai con trỏ cùng tăng đơn điệu.

Điều kiện gửi:

\[
\mathrm{nextSubmit}-\mathrm{nextEmit}<B
\]

trước khi tăng `nextSubmit` bảo đảm sau thao tác gửi:

\[
0 \le \mathrm{nextSubmit}-\mathrm{nextEmit} \le B.
\]

Mọi task in-flight và mọi result đang chờ đều thuộc đoạn `[nextEmit,nextSubmit)`, nên số result chờ **không thể vượt B** theo thiết kế. Ví dụ tạo `maxOutstanding=3`, tức giới hạn ba vị trí chưa được emit, không chỉ giới hạn ba thread.

`TreeMap` dùng `O(\log B)` cho một số thao tác thêm/xóa. Coordinator không đòi giữ đủ `N` kết quả trong **buffer sắp lại**. Trong chương trình minh họa, `ordered` và `completionOrder` vẫn lưu toàn bộ kết quả để kiểm chứng, nên **tổng bộ nhớ của chương trình** vẫn có thành phần `O(N)`. Để biến thành pipeline thực sự giới hạn RAM, thay hai list ấy bằng sink tuần tự được quản lý commit và chỉ giữ metrics/offset cần thiết.

### 8.2. Vì sao không cập nhật `nextEmit` từ worker?

Nếu các worker tự tăng shared counter khi hoàn thành, worker chỉ biết việc của **chính nó**; nó không biết mọi vị trí nhỏ hơn đã có kết quả hay chưa. Một biến `AtomicInteger` chỉ bảo đảm cập nhật số nguyên an toàn, **không chứng minh thứ tự nghiệp vụ**.

Trong ví dụ, một coordinator duy nhất giữ `ready` và `nextEmit`. Workers không chia sẻ accumulator và chỉ trả `Result` bất biến. Đây là một mô hình sở hữu đơn giản giúp tránh race và dễ kiểm chứng.

### 8.3. Tại sao REJECTED/FAILED vẫn phải chiếm vị trí?

Giả sử record index 1 bị filter. Nếu worker im lặng không trả gì, emitter chờ index 1 mãi và không phát được index 2.

Vì vậy một record phải trả **kết quả terminal có sequence**:

- `SUCCESS`: có payload cần xuất.
- `REJECTED`: không xuất payload, nhưng ghi quyết định “bị loại đúng chính sách” cho index ấy.
- `FAILED`: nếu quy định đây là một quyết định lỗi đã được xử lý/quarantine **thành công về mặt nghiệp vụ vận hành**, có thể tiến con trỏ; nếu lỗi còn pending retry hoặc side output chưa commit, **chưa được coi là terminal**.

Ví dụ sử dụng `FAILED/INVALID_PAYLOAD` như một quyết định hoàn tất **trong RAM**. Khi chuyển sang streaming thật, kết quả lỗi cần được ghi bền đúng hợp đồng trước khi tiến checkpoint. Đừng đưa mọi exception bất ngờ thành “FAILED rồi bỏ qua”, vì như vậy dễ mất dữ liệu.

### 8.4. Executor lifecycle trong Java 17

`ExecutorService` của Java 17 dùng `shutdown`, `shutdownNow` và `awaitTermination` theo ownership; đừng giả định có thể đóng trực tiếp bằng `try-with-resources` như ở các JDK mới hơn. Ví dụ chỉ dùng tác vụ thuần, không có I/O bên ngoài; nhánh lỗi gọi `shutdownNow` để yêu cầu hủy task đang chờ/đang chạy.

**`shutdownNow` không đảm bảo dừng lập tức.** Ở ứng dụng thật phải phối hợp cancellation, interrupt và chờ task đã chấm dứt trước khi xóa scratch hoặc đóng resource task còn dùng. Khi task có side effect ngoài, cần cả fencing/idempotency và không được báo đã rollback chỉ vì worker bị interrupt.

## 9. Ba chiến lược khác nhau với Future

### 9.1. Gọi `Future.get()` theo thứ tự gửi

```java
List<Future<Result>> futures = new ArrayList<>();

for (Input item : inputs) {
    futures.add(pool.submit(() -> transform(item)));
}

for (Future<Result> future : futures) {
    emit(future.get());
}
```

**Điểm mạnh:** nếu `futures` được xây theo encounter order, việc gọi `get` tuần tự có thể giữ thứ tự phát, kể cả task hoàn thành không theo thứ tự.

**Giới hạn:** `get` ở đầu có thể chờ lâu trong khi nhiều kết quả sau đã hoàn tất. Nếu gửi toàn bộ N task cùng lúc, queue và danh sách `Future` có thể tiêu thụ bộ nhớ `O(N)`. Đây là lý do một danh sách Future đơn giản có thể phù hợp batch nhỏ nhưng không đủ cho stream vô hạn.

Các hàm `transform` và `emit` ở snippet minh họa là API do ứng dụng cung cấp, không thuộc class Java mặc định.

### 9.2. `ExecutorCompletionService.take()`

```java
CompletionService<Result> completion =
    new ExecutorCompletionService<>(pool);

completion.submit(taskA);
completion.submit(taskB);

Result firstFinished = completion.take().get();
```

`take` trả một future đã hoàn tất, **không hứa là taskA**. Cách này giúp phản ứng nhanh với kết quả sẵn sàng nhưng phải gắn sequence và reorder khi đầu ra có thứ tự.

**Cần giới hạn cả backlog của executor lẫn reorder buffer.** Mỗi lần có một kết quả sẵn sàng không có nghĩa cứ nạp thêm một task mới sẽ giữ được bộ nhớ giới hạn.

### 9.3. `CompletableFuture.allOf`

```java
List<CompletableFuture<Result>> futures = ...;

CompletableFuture.allOf(
    futures.toArray(new CompletableFuture<?>[0])
).join();

List<Result> ordered = futures.stream()
    .map(CompletableFuture::join)
    .toList();
```

Nếu `futures` được lưu đúng thứ tự input, duyệt danh sách đó sau `allOf` có thể cho kết quả theo input order. Tuy vậy, đây là một chiến lược **đợi toàn bộ batch**; với số task rất lớn, giữ đủ danh sách Future có thể làm tăng RAM. Khi một future thất bại, `join` có thể ném exception và cần policy cho phần còn lại. Không coi `allOf` là một giải pháp tự động cho retry, sink commit hoặc thứ tự event time.

## 10. Lỗi, retry và timeout: lỗ hổng không thể tự biến mất

Một task index 7 có thể chậm do DB; các index 8–20 đã xong. Nếu index 7 ném exception, có ít nhất ba chính sách:

1. **Fail-fast cả batch:** dừng việc nhận mới, không công bố batch final như đã hoàn thành; cleanup/rollback hoặc giữ output dở theo hợp đồng.
2. **Retry có giới hạn:** giữ sequence 7 ở trạng thái pending, backoff rồi xử lý lại. Đừng tạo hai attempt cùng có quyền công bố kết quả của sequence 7.
3. **Quarantine terminal:** nếu lỗi dữ liệu không thể tự khôi phục và policy cho phép, ghi một bản `FAILED`/reason vào side output bền, sau đó cho con trỏ qua 7.

**Không được dùng timeout để “ngầm xác nhận success”.** Nếu task vẫn có thể ghi ra sink sau timeout, việc tự bỏ vị trí ấy có thể tạo sự kiện đến muộn hoặc side effect trùng. Cần cancellation hợp tác, fencing token/attempt ID hoặc idempotent sink.

### Idempotency khi một task được retry

Với mỗi record, nên có khóa có nghĩa nghiệp vụ như `(tenantId,eventId,revision)` và một `sourcePosition` riêng. Sequence chỉ nói vị trí trong nguồn, không thay thế danh tính logic của sự kiện.

Ví dụ:

```text
sourcePosition=(partition=2, offset=105)
eventId=pay-810, revision=3
attempt A -> xử lý xong nhưng callback mất
attempt B -> retry cùng source position
```

Coordinator phải phân giải **một kết quả terminal có quyền công bố**, và sink phải có chính sách xử lý duplicate/xung đột khi retry phát cùng tác động. Nếu attempt A đã commit nhưng callback báo timeout, attempt B có thể vẫn cần đọc lại; tác động lặp không được nhân doanh thu.

### Tác vụ sinh ra không có kết quả

Một số phép xử lý chỉ lọc record. Đừng để worker không gửi completion khi filter loại tất cả dữ liệu, vì coordinator sẽ chờ sequence mãi. Có thể trả kết quả terminal với danh sách đầu ra rỗng, reason `FILTERED`.

Tương tự, lỗi parse không làm một record “mất vị trí”; nó chuyển thành terminal failure hoặc pending retry theo policy.

## 11. Một đầu vào có thể sinh nhiều đầu ra

`flatMap`, join một-nhiều hoặc tách một record thành nhiều dòng làm phép ánh xạ input index → output trở thành **một-nhiều**.

Giả sử:

```text
index 0 -> [a0, a1]
index 1 -> []            (bị filter)
index 2 -> [c0]
index 3 -> [d0, d1, d2]
```

Nếu yêu cầu là giữ các nhóm theo input order, output nên là:

```text
a0, a1, c0, d0, d1, d2
```

Một thiết kế hợp lệ:

- Worker trả `Result(index, List<Output>, status)` khi đã hoàn tất **toàn bộ** đầu vào đó.
- Emitter đợi index tiếp theo rồi phát tất cả phần tử trong list theo **thứ tự nội bộ đã được định nghĩa**.
- Result có list rỗng vẫn chiếm index và được coi là terminal nếu được phân loại đúng.
- Nếu một input sinh đầu ra rất lớn, giữ toàn bộ list trước khi phát có thể gây OOM. Khi đó cần **chunk/subsequence** như `(index, subIndex, isLastChunk)`, streaming sub-results có giới hạn và một giao thức xác nhận index đã hoàn tất.

**Thứ tự trong cùng một input cũng cần được định nghĩa.** Một join một-nhiều trả kết quả từ `HashMap`/DB không có `ORDER BY` có thể cho thứ tự con khác nhau. Nếu cần deterministic, sort các match bằng khóa ổn định hoặc tạo `subIndex` từ thứ tự nguồn đã có hợp đồng.

### Giữ thứ tự qua filter

Lọc index 1 không có nghĩa ta phải ghi một payload rỗng vào file chính. Emitter có thể ghi **không có dòng dữ liệu** cho index ấy, nhưng vẫn phải ghi nhận việc index 1 đã được xử lý để giải phóng chỗ chờ index 2.

Đối soát nên phân biệt `inputRecords`, `successRecords`, `rejectedRecords`, `failedRecords` và `outputRows`. Một input sinh ba dòng sau join **không biến thành ba input records**.

## 12. Thứ tự theo key, partition và thứ tự toàn cục

### 12.1. Thứ tự theo partition

Một broker dạng Kafka-like có thứ tự offset trong từng partition. Có thể chạy nhiều partition song song mà vẫn giữ thứ tự theo từng partition:

```text
partition 0: 0 → 1 → 2 → 3
partition 1: 8 → 9 → 10

Thứ tự hợp lệ của toàn hệ thống:
  p0-0, p1-8, p1-9, p0-1, ...
vì chỉ cần giữ thứ tự trong từng partition.
```

Có thể duy trì `nextEmit` và ready buffer **riêng cho từng partition**, thay vì một global `nextEmit`. Điều này tránh một partition có I/O chậm giữ toàn bộ partition khác.

### 12.2. Thứ tự theo business key

Nếu mọi cập nhật của một tài khoản phải tuần tự, có thể partition theo `accountId`, điều phối một owner tại một thời điểm cho mỗi key, hoặc giữ sequence theo key. Hai tài khoản khác nhau có thể xử lý và công bố độc lập.

Nhưng nếu cùng một `accountId` có sự kiện ở nhiều partition nguồn, chỉ partitioning theo accountId ở downstream có thể cần **repartition/join sequencing**; không tự coi offset từ các partition độc lập là một sequence tài khoản duy nhất.

### 12.3. Thứ tự toàn cục

Muốn một báo cáo được sắp theo `eventTime` của mọi partition, cần giải quyết:

- Đồng hồ sự kiện và timezone/Instant thống nhất.
- Tie-break như `(eventTime, sourceId, partitionId, offset, eventId)`.
- Tiến độ của mọi nguồn để biết khi nào an toàn công bố mốc tiếp theo.
- Late data khi sự kiện có eventTime cũ đến sau đã công bố.
- Backpressure và bộ nhớ của hàng đợi đợi “mốc toàn cục”.

Chỉ gom kết quả theo **completion order** rồi gọi `sorted` có thể giúp batch hữu hạn sau khi đã thu đủ kết quả, nhưng với streaming vô hạn không biết khi nào đã có đủ sự kiện trước mốc hiện tại. Khi đó event-time **watermark** và late-data policy tham gia quyết định khi nào có thể phát.

### Không nhầm thứ tự nguồn và thứ tự thời gian

Hai event A, B có thể đi vào nguồn theo offset A rồi B nhưng timestamp của B lại sớm hơn A. Bảo toàn **offset order** không tự tạo **event-time order**, và sort theo event time có thể đảo thứ tự lệnh cần áp dụng của một tài khoản. Chọn thứ tự theo **hợp đồng thực sự**, không theo từ “order” chung chung.

## 13. Phát kết quả theo thứ tự chưa chắc sink commit theo thứ tự

Một coordinator có thể gọi `emit(A)` rồi `emit(B)`, nhưng nếu hai hàm chỉ tạo HTTP request bất đồng bộ, server có thể commit B trước A.

```text
Coordinator: emit(A) -> enqueue request A
             emit(B) -> enqueue request B

Sink:        commit(B) trước commit(A)
```

Nếu sink yêu cầu thứ tự quan sát được, cần đảm bảo **cả commit/publish**:

- Với một file writer duy nhất, ghi theo thứ tự và đóng/flush đúng lifecycle.
- Với một transaction hoặc cơ chế commit log, sắp xếp theo sequence rồi commit theo protocol.
- Với request RPC, đợi xác nhận của A trước khi công bố B khi hợp đồng đòi một chuỗi tổng thể.
- Với khả năng dùng concurrent sink, chọn per-key ordering hoặc phiên bản tăng đơn điệu/fencing sao cho một kết quả cũ không ghi đè mới.
- Với object store nhiều file, dùng manifest/version để người đọc thấy một tập kết quả nhất quán, không dựa vào thời gian upload từng phần.

Nếu tác động không có thứ tự nghiệp vụ, tránh khóa toàn bộ sink chỉ vì “muốn an toàn”. Sử dụng upsert theo key/version, phép cộng có giao thức idempotent hoặc transactional state tùy yêu cầu.

## 14. Checkpoint và xác nhận offset theo tiền tố liên tục

Bảo toàn thứ tự đầu ra liên hệ trực tiếp với **dừng có kiểm soát và phục hồi**. Một consumer nhận offset 100,101,102,103. Nếu 100,102,103 đã có tác động bền nhưng 101 đang retry, không được xác nhận tiến độ qua 101.

```text
Offset:          100    101    102    103
Tác động bền:     OK    WAIT    OK     OK

Checkpoint an toàn (next offset): 101
```

Một thuật toán hợp lý giữ **tiền tố liên tục các vị trí đã được xác nhận**. Reorder buffer xử lý tương tự, nhưng cần phân biệt hai con trỏ:

- `nextToEmit`: vị trí đầu chưa được **phát từ coordinator**.
- `nextToAck`: vị trí đầu chưa có **tác động/decision bền vững tương ứng** và chưa được checkpoint.

Nếu emitter phát A/B vào queue nhưng sink chưa xác nhận, `nextToEmit` có thể **lớn hơn** `nextToAck`. Không được commit checkpoint theo `nextToEmit` khi chưa có bảo đảm bền vững. Trong Java demo, sink thật không tồn tại nên chưa mô phỏng khác biệt này.

### Trình tự dừng với in-flight task

Một quy trình điển hình:

1. Ngừng nhận/schedule input mới.
2. Đợi các task đang xử lý hoàn tất trong một deadline.
3. Xác định kết quả terminal của từng vị trí và giải quyết chỗ trống bằng retry/quarantine hoặc để chưa hoàn tất.
4. Commit các tác động đủ điều kiện và checkpoint tiền tố đã cam kết.
5. Hủy/bàn giao những task còn lại; restart đọc lại từ điểm đã xác nhận.
6. Đóng resource do run sở hữu, không xóa checkpoint/state cần replay.

Với streaming có trạng thái, checkpoint cần nhất quán với keyed/window state, dedup ID và tiến độ nguồn. Chỉ lưu offset nhưng để state tổng tiền cũ có thể làm mất đóng góp; lưu state mới nhưng rollback offset mà không có dedup có thể tạo double count.

## 15. State và phép tổng hợp có thể gộp không theo thứ tự

Không phải mọi phép tính đều cần tái lập encounter order trước khi aggregate.

| Phép tổng hợp | Có thể gộp các partial result khác thứ tự không? | Điều kiện |
| --- | --- | --- |
| Đếm số bản ghi | Thường có | Mỗi input đóng góp đúng một lần, không tràn |
| Tổng `BigDecimal` | Thường có | Cùng đơn vị, phép cộng chính xác, không làm tròn ở các nhánh khác nhau |
| Trung bình | Có, nếu lưu đủ state | Gộp `(sum,count)`; không lấy trung bình không trọng số của các partition |
| Min/max | Có với comparator nhất quán | Tie-break hoặc quy tắc khi giá trị bằng nhau |
| Tập ID duy nhất | Có nếu semantics set phù hợp | Identity, retention và conflict resolution rõ |
| Chuỗi các thao tác tài khoản | Không nhất thiết | Cần thứ tự nghiệp vụ, nhiều thao tác không giao hoán |
| “Bản ghi đầu tiên” | Phụ thuộc định nghĩa “đầu tiên” | Encounter order hoặc comparator/sequence có nghĩa |
| “Bản cập nhật mới nhất” | Không dựa vào completion order | Revision/event time/authority và tie-break |
| Top-K | Có thể gộp ứng viên khi thuật toán đúng | Comparator tổng thể, tie, correction, đủ state |
| Nối chuỗi/log theo input | Thường cần thứ tự | Nối A+B khác B+A |

Một phép toán cần xét cả **tính kết hợp** (*associativity*) và **tính giao hoán** (*commutativity*). Tổng số nguyên chính xác có thể gộp khác thứ tự; nối chuỗi thì không. Phép cộng số thực `double` không kết hợp chính xác do làm tròn IEEE 754, nên thứ tự gộp có thể làm thay đổi vài bit cuối; nếu cần kết quả tài chính chính xác, dùng `BigDecimal` với cùng policy scale/rounding.

Trong DATA_PROCESSING, điểm tối ưu thường là **để các stage map/filter/normalize độc lập chạy song song**, cho group/aggregate gộp theo tính chất toán học, và chỉ áp ràng buộc thứ tự ở **đúng ranh giới** cần xuất ra một sequence.

## 16. Độ phức tạp và tài nguyên khi sắp lại kết quả

Gọi:

- `N`: số bản ghi của một batch hữu hạn.
- `P`: số worker có thể chạy đồng thời.
- `B`: giới hạn số sequence đã gửi nhưng chưa phát.
- `R`: số result đã hoàn tất đang nằm trong reorder buffer.
- `C_i`: chi phí xử lý bản ghi thứ i.
- `K`: số key hoặc partition cần giữ thứ tự riêng.
- `F`: số kết quả trung bình sinh từ một input nếu fan-out.

Với `TreeMap` và một kết quả terminal mỗi input:

- Coordinator nhận và chèn result: tối đa `N` lần, khoảng `O(N log B)` cho các thao tác `TreeMap`.
- Ready buffer tại mọi thời điểm: `O(B)` result tham chiếu, mỗi result có thể chứa payload với kích thước khác nhau.
- Số task đã gửi nhưng chưa phát: tối đa `B`, với giả định đúng cửa sổ điều phối của ví dụ.
- Nếu lưu đủ `ordered` để trả list cuối, bộ nhớ của output vẫn là `O(N)`. Stream sang sink tuần tự có thể tránh thành phần này.
- Khi fan-out, số dòng output có thể là `E=Σ_i F_i`; nếu một result chứa toàn bộ list đầu ra, RAM còn phụ thuộc **kích thước fan-out lớn nhất**, không chỉ B.
- Nếu giữ reorder buffer riêng cho K partition/key, tổng bộ nhớ theo tổng các `B_k` của các scope đang hoạt động, không mặc nhiên chỉ là một B.

Về thời gian thực tế, xử lý song song có thể đạt tăng tốc khi tác vụ độc lập và có tài nguyên đủ, nhưng có giới hạn do:

- Một task đầu rất chậm gây **head-of-line blocking**.
- Số worker `P` và số vị trí `B`.
- CPU, I/O, DB rate limits, connection pool và GC.
- Chi phí reorder/serialize/commit tuần tự.
- Key skew, backpressure, checkpoint và retry.
- Khả năng phát kết quả theo thứ tự làm phần **serial** chi phối.

Không dự đoán thời gian chạy chỉ bằng `O(N/P)`: tốc độ còn phụ thuộc độ lệch thời gian từng task, contention và phần phải thực hiện nối tiếp.

### Tham số B nên chọn ra sao?

B lớn che giấu được nhiều bất thường ngắn khi task chậm, nhưng tăng RAM, tài nguyên đang giữ và số task có thể bị replay sau crash. B nhỏ giúp dễ kiểm soát và giảm memory, nhưng có thể khiến worker rảnh vì một sequence chưa hoàn tất. Đo các metric `peakReadyResults`, `oldestGapAge`, `inFlight`, `submissionBlockedTime`, `outputLag` và `sinkCommitLatency` để chọn giá trị dựa trên workload.

## 17. Kiểm chứng thứ tự và đối soát số lượng

Một suite kiểm thử tốt phải chủ động tạo completion order khác input order, không chỉ chạy tập nhỏ trùng hợp hoàn thành theo thứ tự.

| Trường hợp | Cách thiết lập | Kết quả cần đạt |
| --- | --- | --- |
| Một task | N=1, worker=1 | Một kết quả đúng vị trí |
| Batch rỗng | N=0 | Không chờ mãi, không tạo result giả |
| Task đầu chậm | index 0 chậm, 1–2 nhanh | Emit 0 trước 1 và 2 |
| Task giữa chậm | index 1 chậm, 0/2/3 nhanh | Chờ 1 trước khi emit 2 |
| Completion order thay đổi | Ngẫu nhiên hóa latency | Output vẫn giống thứ tự input |
| Bounded buffer | B=3, input dài | `submitted - emitted ≤ 3`, peak buffer ≤ 3 |
| Bằng số worker | `P=B` | Không gửi vượt cửa sổ outstanding |
| Một bản REJECTED | Filter một input ở giữa | Không tạo payload nhưng con trỏ vẫn tiến |
| Một bản FAILED terminal | Validation sai và quarantine thành công | Có decision và reason, không treo vị trí sau |
| Lỗi retry chưa xong | Index 3 pending | Không emit/ack qua 3 |
| Duplicate completion | Hai attempt trả cùng index | Không phát hai lần; có conflict policy |
| Timeout/cancel | Một task kéo dài quá deadline | Không gọi nó là success, không xóa resource task còn dùng |
| One-to-many | Một input sinh 0/3 outputs | Thứ tự group và subIndex đúng |
| Parallel Stream | Ordered list + `parallelStream().map().toList()` | Kết quả đúng encounter order |
| `forEach` trên parallel stream | Callback với sleep khác nhau | Không viết test bắt buộc callback theo input order |
| Map không có thứ tự | `HashMap.entrySet()` | Không suy encounter order nghiệp vụ |
| Per-key order | HCM chậm, HN nhanh | Mỗi key đúng sequence; không buộc thứ tự toàn cục nếu không yêu cầu |
| Per-partition checkpoint | Offset 100,102 xong; 101 pending | `nextToAck` không vượt 101 |
| Crash sau sink trước ack | Sink đã commit, offset chưa tăng | Replay không nhân kết quả nhờ idempotency |
| Event time đến muộn | Sự kiện cũ đến sau watermark | Late policy rõ, không âm thầm đổi processing time |
| Distributed retry | Worker cũ và mới cùng chạy một task | Fencing/idempotent sink; chỉ một kết quả có quyền công bố |
| Thay rule version | Same input, reference snapshot khác | Kết quả có version, không lẫn hai chính sách |

### Bất biến 1 — Mỗi input có một quyết định terminal

Với một batch đã phân loại hoàn chỉnh, gồm cả trường hợp filter và lỗi:

\[
N_{\mathrm{input}} =
N_{\mathrm{success}}+
N_{\mathrm{rejected}}+
N_{\mathrm{failed}}.
\]

Trong ví dụ, `6=4+1+1`. Nếu tác vụ bị hủy giữa chừng, phải có `N_{\mathrm{unprocessed}}` ở báo cáo attempt thay vì tự biến chúng thành failed.

### Bất biến 2 — Thứ tự công bố không giảm

Với chuỗi kết quả terminal được phát `r_0,r_1,\ldots` có sequence liên tục của batch:

\[
r_i.\mathrm{sequence}=i
\]

khi xuất đủ một decision cho mỗi input có index 0-based. Nếu chỉ công bố payload của SUCCESS, chỉ yêu cầu sequence của các payload được phát **tăng nghiêm ngặt**, còn các vị trí bị reject/fail đã được giải quyết theo policy.

### Bất biến 3 — Bộ đệm không vượt ngân sách

\[
0 \le \mathrm{nextToSubmit}-\mathrm{nextToEmit}\le B.
\]

Kiểm tra trong các thời điểm gửi task, khi task hoàn tất và sau khi giải phóng nhiều vị trí liên tiếp. Trong môi trường nhiều thread, biến giám sát này phải lấy snapshot nhất quán; không dựa vào hai metric đọc ở hai thời điểm khác nhau.

### Bất biến 4 — Thứ tự replay không đổi quyết định nghiệp vụ

Với cùng input có thứ tự, rule/reference version cố định và các phép biến đổi độc lập, output terminal theo index phải giống nhau, dù completionOrder thay đổi. Nếu nghiệp vụ có side effect, phải kết hợp idempotency/transaction để bảo đảm **kết quả đã commit** tương đương.

### Bất biến 5 — Tiền tố acknowledgment bền vững

Checkpoint theo offset kế tiếp của một partition chỉ được tăng khi mọi tác động/decision bắt buộc trước vị trí ấy đã bền vững; không suy từ `maxCompletedIndex` hoặc `lastFetchedOffset`.

## 18. Quan sát vận hành và cảnh báo

| Metric | Ý nghĩa |
| --- | --- |
| `next_expected_sequence` | Vị trí đầu tiên chưa được emit |
| `max_submitted_sequence` | Vị trí lớn nhất đã schedule |
| `in_flight_tasks` | Số task đang chạy/đợi kết quả |
| `ready_reorder_buffer_size` | Số result đã xong nhưng chưa phát |
| `peak_ready_buffer_size` | Đỉnh buffer; kiểm tra giới hạn B |
| `oldest_gap_age_seconds` | Vị trí sớm nhất đã chờ bao lâu |
| `submission_blocked_seconds` | Tổng thời gian không nạp thêm do cửa sổ outstanding đầy |
| `completion_to_emit_latency` | Độ trễ giữa worker hoàn thành và result được phát |
| `input_to_commit_latency` | Độ trễ end-to-end tới sink committed |
| `out_of_order_completion_count` | Bao nhiêu lần task hoàn thành khác vị trí đang chờ |
| `retry_count` và `timeout_count` | Nguồn làm xuất hiện lỗ hổng lâu |
| `terminal_failure_count` | Bản lỗi đã được quyết định và lưu bền theo hợp đồng |
| `sink_commit_lag` | Chênh lệch giữa phát và được sink xác nhận |
| `checkpoint_next_offset` | Vị trí tiếp tục an toàn, theo partition |
| `partition_skew` và `hot_key_fraction` | Sự lệch tải theo key/partition |
| `late_event_count` | Event đến muộn do event-time progress |
| `output_duplicate_prevented_count` | Replay đã được dedup/upsert đúng chính sách |

Nếu `next_expected_sequence` đứng lâu, hãy tìm task chậm/lỗi, log theo `sourcePosition`, `eventId`, `attemptId` và worker owner. Không biến `eventId` thành một nhãn metric độ lớn không giới hạn; dùng trace/log có quyền truy cập và retention để điều tra chi tiết.

Một cảnh báo tốt phân biệt:

- **CPU/DB chậm:** nhiều in-flight, latency xử lý cao.
- **Head-of-line blocking:** nhiều ready result nhưng `nextToEmit` không tăng.
- **Sink chậm:** emitter đã có đủ kết quả nhưng sink commit lag tăng.
- **Retry storm:** cùng vị trí có nhiều attempt, timeout nhiều.
- **Global ordering quá chặt:** một partition giữ tất cả kết quả khác dù chúng độc lập về nghiệp vụ.

## 19. Bài tập vận dụng

Một nền tảng thương mại điện tử xử lý batch và stream giao dịch từ bốn partition. Mỗi event có `tenantId`, `eventId`, `revision`, `accountId`, `amount`, `eventTime`, `partitionId` và `offset`. Pipeline:

```text
source (partition + offset)
  -> parse / normalize / validate
  -> dedup / resolve revision
  -> join reference snapshot
  -> compute commission
  -> filter / quarantine
  -> group / event-time windows
  -> sink + checkpoint
```

Do một số phép join chậm, task có thời gian hoàn tất khác nhau. Doanh nghiệp yêu cầu **cập nhật cho cùng account phải có thứ tự revision**, còn thống kê doanh thu giữa các account có thể song song. Dữ liệu lỗi cần quarantine, event đến muộn có thể correction và hệ thống phải resume an toàn sau restart.

Hãy giải quyết:

1. Định nghĩa **encounter order**, **event-time order**, **per-account order** và **per-partition offset order** của đầu vào. Giải thích vì sao không thể coi chúng là một thứ tự duy nhất.
2. Thiết kế cách gán `sourcePosition=(partitionId,offset)`, `businessKey=accountId` và revision/tie-break riêng. Nêu trường hợp cần reorder trước hay sau dedup.
3. Vẽ sơ đồ worker pool, queue, result buffer, coordinator, sink và checkpoint. Chỉ rõ ai sở hữu mutable state.
4. Viết Java 17 dùng `ExecutorCompletionService`, `TreeMap` hoặc cấu trúc tương đương để giữ thứ tự trong mỗi partition nhưng cho các partition chạy song song.
5. Đặt giới hạn `B` cho tổng vị trí outstanding. Chứng minh bound bằng bất biến `nextToSubmit-nextToEmit ≤ B`; so sánh với chỉ giới hạn số task đang chạy.
6. Giả lập index 10 mất 2 giây trong khi 11–15 hoàn tất trong 20 ms. Quan sát head-of-line blocking, peak ready buffer và worker utilization.
7. Thiết kế cách xử lý input index 12 bị filter (0 output), index 13 fan-out thành 4 output, index 14 có lỗi validation, index 15 retry ba lần. Không làm con trỏ mắc kẹt hoặc ghi trùng.
8. Cho biết khi nào `parallelStream().map(...).toList()` đủ; khi nào dùng `forEachOrdered`; khi nào cần coordinator vì sink/API bất đồng bộ.
9. Thiết kế callback sink có xác nhận bền vững và một `nextToAck` riêng, không lấy `nextToEmit` làm checkpoint nếu sink còn pending.
10. Thiết kế rollback/idempotency nếu worker A xử lý offset 105, mất callback, worker B retry 105 và worker A bất ngờ ghi muộn.
11. Nếu yêu cầu sắp theo event time toàn cầu, chỉ ra vai trò watermark, allowed lateness, tie-break, correction và lượng state phải giữ.
12. Đề xuất ít nhất 12 bài test gồm reorder, filter, failed decision, retry, crash before/after commit, duplicate attempt, per-key order, missing offset, fan-out, bounded buffer và rebalance.
13. Đề xuất metric và ngưỡng quan sát theo head-of-line age, sink lag, peak ready buffer, retry storm và thông lượng, đồng thời giải thích đánh đổi khi tăng B hoặc giảm số ràng buộc thứ tự.

**Tiêu chí hoàn thành:** một reviewer phải chỉ ra **thứ tự nào được bảo toàn, ở scope nào, sequence lấy từ đâu, vị trí nào đang chặn, dữ liệu nào được giữ trong buffer, khi nào được phát và khi nào mới được xác nhận bền vững**. Tăng số worker chỉ là tối ưu sau khi đã bảo đảm những bất biến đó.

## Ghi nhớ

**Thứ tự hoàn thành tác vụ không phải thứ tự đầu vào và không phải thứ tự commit.** Với Java Collections/Stream API, ordered parallel stream có thể bảo toàn thứ tự kết quả khi collect, nhưng `forEach` và callback I/O không tự bảo đảm thứ tự nghiệp vụ. Với executor bất đồng bộ, cần gắn sequence ổn định, gom kết quả vào reorder buffer và chỉ phát **tiền tố liên tục**.

Trong DATA_PROCESSING, **giới hạn cả số vị trí đã gửi nhưng chưa phát** để tránh buffer tăng không kiểm soát khi một task chậm; bản ghi bị lọc/lỗi vẫn cần quyết định terminal để không kẹt sequence. Chỉ áp thứ tự toàn cục nếu thực sự cần; ưu tiên thứ tự theo key/partition khi phù hợp, và phân biệt con trỏ **đã phát** với **đã commit/ack** để retry, checkpoint, streaming và xử lý phân tán không làm mất hoặc nhân dữ liệu. **Đúng thứ tự là một hợp đồng xuyên suốt từ nguồn tới kết quả bền vững, không chỉ là một hàm sort ở cuối pipeline.**

