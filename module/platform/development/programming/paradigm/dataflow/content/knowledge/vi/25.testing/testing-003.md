# So sánh kết quả đồ thị với một bản thực hiện tuần tự

Một dataflow graph có thể chạy nhiều node đồng thời, xử lý các phần tử theo thứ tự hoàn tất khác nhau và truyền lỗi qua nhiều stage. Khi kiểm thử, chỉ nhìn một vài output mẫu thường chưa đủ để phát hiện lỗi mất dữ liệu, nhân đôi, sai thứ tự, race condition hoặc checkpoint tiến quá sớm.

Một cách kiểm chứng hữu ích là xây dựng **bản thực hiện tuần tự làm oracle/reference implementation**. Cùng một input được đưa qua bản tuần tự và graph; sau đó so sánh kết quả theo hợp đồng nghiệp vụ đã xác định. Bản tuần tự cần đơn giản, dễ đọc và độc lập về thuật toán để giảm nguy cơ cả hai cách chạy cùng mắc một lỗi.

Bài này trình bày cách xác định equivalence contract, thiết kế oracle tuần tự, so sánh kết quả khi graph chạy song song, kiểm thử thứ tự, lỗi, state và checkpoint, cùng differential/property-based/metamorphic testing. Ví dụ Java 17 so sánh một vòng lặp tuần tự với pipeline dùng CompletableFuture để biến đổi song song rồi tổng hợp kết quả một cách xác định.

## 1. Vì sao cần một bản tham chiếu tuần tự?

Giả sử graph có các stage:

```mermaid
flowchart LR
    S["Source events"] --> N["Normalize"]
    N --> V["Validate / filter"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> K["Sink"]
```

Graph có thể thực hiện nhiều event cùng lúc. Một lỗi ở bất kỳ cạnh nào có thể làm thay đổi kết quả:

- Một event không được chuyển sang stage tiếp theo.
- Một event được gửi hai lần.
- Một filter loại nhầm event hợp lệ.
- Hai worker cập nhật state đồng thời và ghi đè nhau.
- Output được phát theo thứ tự hoàn tất thay vì thứ tự nghiệp vụ.
- Exception bị nuốt rồi biến thành kết quả mặc định.
- Checkpoint được commit trước khi sink hoàn tất.

Bản tham chiếu tuần tự xử lý cùng dữ liệu theo một đường đi dễ kiểm soát. Nó đóng vai trò như một **oracle**: kết quả của graph phải tương đương với kết quả mà hợp đồng nghiệp vụ mô tả.

### 1.1. Oracle không phải lúc nào cũng là code production cũ

Có thể dùng:

- Một implementation tuần tự ngắn, viết riêng cho kiểm thử.
- Một mô hình toán học hoặc hàm thuần mô tả kết quả.
- Một implementation đơn giản đã được xác minh độc lập.
- Một bộ fixture với expected output được review.

Không nên mặc định code tuần tự hiện tại luôn đúng. Nếu bản tuần tự và graph dùng chung một helper bị lỗi, phép so sánh có thể pass dù cả hai đều sai. Cần kiểm tra oracle bằng các ví dụ nhỏ có expected result được xác định độc lập.

## 2. Xác định hợp đồng tương đương trước khi so sánh

Hai lần chạy chỉ có thể được so sánh khi đã xác định điều gì phải giống nhau. Không phải mọi graph đều cần output giống nhau theo từng byte hoặc từng vị trí.

| Khía cạnh | Câu hỏi cần trả lời |
| --- | --- |
| Giá trị | Payload và các field nghiệp vụ có bằng nhau không? |
| Số lượng | Có mất hoặc nhân đôi record không? |
| Thứ tự | Output phải giữ input order, partition order hay không cần thứ tự? |
| Multiplicity | Hai record giống payload là hai event riêng hay một duplicate? |
| Lỗi | Cùng input lỗi phải fail, reject hay dead-letter? |
| State | State cuối và intermediate state nào phải tương đương? |
| Checkpoint | Source position có tương ứng với output đã commit không? |
| Side effect | Số lần gọi API/ghi database có được giới hạn hoặc idempotent không? |
| Thời gian | Deadline, window và watermark có cùng semantics không? |
| Precision | Số tiền, decimal hoặc floating-point được so sánh theo quy tắc nào? |

Hãy viết contract thành các câu có thể kiểm tra. Ví dụ:

1. Mỗi eventId chỉ được áp dụng một lần; nếu ID trùng thì bản ghi đầu tiên trong source order được giữ.
2. Event bị reject không làm thay đổi aggregate.
3. Account ID được trim và chuẩn hóa chữ hoa theo locale bất biến.
4. Tổng tiền được tính bằng integer cents và phải báo overflow.
5. Aggregate cuối không yêu cầu thứ tự event, nhưng key trong báo cáo được xuất theo thứ tự từ điển.
6. Graph chỉ commit checkpoint sau khi output tương ứng đã được sink xác nhận.

Khi contract rõ, ta mới chọn comparator phù hợp.

## 3. So sánh theo giá trị, sequence hay multiset?

### 3.1. So sánh chính xác theo sequence

Nếu thứ tự là một phần của semantics, so sánh danh sách theo từng vị trí:

```java
assertEquals(expectedEvents, actualEvents);
```

Ví dụ:

```text
Expected: [A, B, C]
Actual:   [A, C, B]
```

Hai danh sách có cùng phần tử nhưng không tương đương nếu downstream yêu cầu thứ tự A, B, C.

### 3.2. So sánh như tập hợp (set)

Set chỉ phù hợp khi:

- Thứ tự không quan trọng.
- Không có ý nghĩa về số lần xuất hiện.
- Duplicate đã được loại theo contract.

Set có thể che giấu lỗi nhân đôi. Nếu graph phát [A, A, B] trong khi reference phát [A, B], chuyển cả hai sang set sẽ cho cùng kết quả {A, B}.

### 3.3. So sánh multiset/bag

Multiset giữ số lần xuất hiện của mỗi giá trị nhưng bỏ qua thứ tự. Có thể dùng frequency map:

```java
static <T> Map<T, Long> frequencies(List<T> values) {
    Map<T, Long> counts = new HashMap<>();
    for (T value : values) {
        counts.merge(value, 1L, Long::sum);
    }
    return counts;
}
```

Sau đó so sánh frequency map của hai output. Cách này phát hiện cả missing record và duplicate record.

### 3.4. So sánh aggregate

Nếu graph tổng hợp dữ liệu thành map hoặc bảng tổng, có thể so sánh theo key/value:

```java
assertEquals(referenceTotals, graphTotals);
```

Nên chuẩn hóa key order trước khi serialize hoặc hiển thị diff. Map.equals không phụ thuộc iteration order; nếu thứ tự xuất file là yêu cầu, hãy kiểm tra riêng danh sách key.

## 4. Xây dựng oracle tuần tự độc lập

Oracle nên ưu tiên:

- Một vòng lặp rõ ràng, ít abstraction.
- Logic nghiệp vụ trực tiếp, dễ review.
- Không dùng executor, callback hoặc shared mutable state.
- Không gọi lại chính pipeline graph.
- Không chia sẻ helper transform phức tạp với implementation cần kiểm thử.

Ví dụ logic tuần tự:

```java
Map<String, Long> totals = new TreeMap<>();
Set<String> seenEventIds = new HashSet<>();

for (RawEvent event : events) {
    if (!seenEventIds.add(event.eventId())) {
        continue;
    }
    if (!event.accepted()) {
        continue;
    }

    String account = event.accountId();
    if (account == null) {
        continue;
    }
    account = account.strip().toUpperCase(Locale.ROOT);
    if (account.isEmpty() || event.amountCents() == 0) {
        continue;
    }

    long current = totals.getOrDefault(account, 0L);
    totals.put(account, Math.addExact(current, event.amountCents()));
}
```

Vòng lặp này mô tả trực tiếp semantics:

1. Giữ lần xuất hiện đầu tiên của event ID.
2. Bỏ event bị reject.
3. Chuẩn hóa account ID.
4. Bỏ account rỗng hoặc amount bằng 0.
5. Cộng integer cents và báo overflow.

Trong production, oracle có thể đơn giản hơn graph rất nhiều. Sự khác biệt về cấu trúc là có ích vì giảm nguy cơ cùng một lỗi implementation xuất hiện ở cả hai bên.

### 4.1. Không biến oracle thành một graph thứ hai

Nếu reference cũng dùng CompletableFuture, executor hoặc cùng một operator graph, hai implementation có thể chia sẻ cùng lỗi về scheduling, concurrency và backpressure. Oracle tuần tự nên loại bỏ các yếu tố đó để kiểm tra logic nghiệp vụ độc lập.

### 4.2. Xác minh oracle

Trước khi tin oracle:

- Viết expected result cho input rất nhỏ bằng tay.
- Kiểm tra empty input, một record và duplicate.
- Kiểm tra giá trị biên và overflow.
- Kiểm tra reject/filter.
- Review semantics về thứ tự và null.
- Nếu có thể, đối chiếu với một phép tính độc lập hoặc dữ liệu đã được domain owner xác nhận.

## 5. Chạy graph và thu kết quả để so sánh

Với graph bất đồng bộ, test cần đợi toàn bộ stage liên quan hoàn tất trước khi đọc output. Không nên đọc sink ngay sau khi submit input nếu pipeline chưa phát terminal signal hoặc chưa commit.

Một pattern cho graph finite:

1. Tạo source và các stage.
2. Kết nối sink trước khi source phát dữ liệu.
3. Submit cùng fixture đã đưa cho oracle.
4. Đợi terminal completion với timeout.
5. Thu output và metadata.
6. So sánh theo equivalence contract.
7. Đóng publisher, executor và resource.

Với graph vô hạn, thay vì đợi complete, test cần một boundary hữu hạn: số event, source offset, watermark, time window hoặc cancellation token.

### 5.1. Không so sánh trước khi graph hoàn tất

Một test đọc output quá sớm có thể báo thiếu record dù graph chỉ đang xử lý. Ngược lại, một test chờ cố định vài giây có thể pass trên máy nhanh và flaky trên máy chậm.

Nên chờ điều kiện hoàn tất có ý nghĩa:

- CompletableFuture hoàn tất.
- CountDownLatch được giải phóng khi sink terminal.
- Subscriber nhận onComplete hoặc onError.
- Checkpoint đạt offset được yêu cầu.
- Test harness xác nhận tất cả in-flight operation đã drain.

Luôn có timeout để test không treo vô hạn.

## 6. Differential testing

Differential testing chạy cùng một input qua hai implementation rồi so sánh:

```mermaid
flowchart TD
    I["Input fixture / generated input"] --> R["Sequential reference"]
    I --> G["Dataflow graph"]
    R --> CR["Canonicalize reference output"]
    G --> CG["Canonicalize graph output"]
    CR --> D["Comparator / diff"]
    CG --> D
    D --> P["Pass"]
    D --> F["Failure with counterexample"]
```

Một test case nên ghi lại:

- Seed hoặc input fixture.
- Reference output.
- Graph output.
- Comparator đã dùng.
- Graph configuration (parallelism, buffer, batch size).
- Error/timeout nếu có.
- Source position và checkpoint nếu có state.

Khi test fail, lưu input gây lỗi để có thể replay. Nếu chỉ log expected != actual mà không lưu fixture, việc tái hiện lỗi concurrency có thể rất khó.

### 6.1. So sánh cả output lẫn số lượng

Ngoài so sánh payload, nên kiểm tra:

- Input count.
- Accepted count.
- Rejected count.
- Output count.
- Duplicate count.
- Dead-letter count.
- Checkpoint/offset.

Các số lượng phải khớp với contract. Ví dụ:

\[
input = accepted + rejected + duplicate
\]

và nếu mỗi accepted event tạo đúng một output:

\[
output = accepted
\]

Nếu một input có thể tạo nhiều output, cần thay công thức theo fan-out contract.

## 7. Kiểm thử thứ tự và nondeterminism

Graph chạy song song thường không bảo đảm thứ tự hoàn tất giống thứ tự input. Điều đó không tự động là lỗi.

### 7.1. Phân biệt processing order và result semantics

Ví dụ ba tác vụ:

```text
Input order:       A, B, C
Completion order: B, C, A
```

Nếu mỗi tác vụ độc lập và sink lưu kết quả theo event ID, output cuối có thể tương đương dù completion order khác.

Nếu operator cập nhật state phụ thuộc thứ tự, ví dụ:

```text
balance = balance + deposit - withdrawal
```

thì cần xác định thứ tự nghiệp vụ. Có thể partition theo account, gắn sequence number và xử lý tuần tự trong từng partition.

### 7.2. Comparator phù hợp

| Semantics | Cách so sánh |
| --- | --- |
| Thứ tự bắt buộc | So sánh sequence |
| Không quan tâm thứ tự, có duplicate | So sánh multiset |
| Không quan tâm thứ tự, duplicate đã loại | So sánh set hoặc map |
| Aggregate theo key | So sánh map key/value |
| Output có timestamp | So sánh timestamp theo precision/tolerance đã định |

Không nên sort output trước khi so sánh nếu thứ tự là một phần yêu cầu. Sorting có thể che giấu lỗi ordering mà downstream phụ thuộc.

### 7.3. Lặp lại với nhiều mức parallelism

Chạy cùng fixture với:

- Một worker.
- Hai worker.
- Nhiều worker.
- Buffer nhỏ.
- Buffer lớn.
- Các mức batch khác nhau.

Kết quả nghiệp vụ cần tương đương ở mọi cấu hình được hỗ trợ. Nếu chỉ fail khi parallelism lớn, đó là tín hiệu về race condition, shared state hoặc ordering assumption.

## 8. Property-based và metamorphic testing

Fixture cố định chỉ kiểm tra một số trường hợp. Property-based testing tạo nhiều input khác nhau và xác minh invariant.

Ví dụ property:

- Tổng output bằng tổng amount của các event hợp lệ sau dedup.
- Mọi account ID đầu ra đã được normalize.
- Không có event ID được áp dụng quá một lần.
- Số output không vượt số accepted input nếu mỗi input tạo tối đa một output.
- Graph và reference luôn cho cùng aggregate.

### 8.1. Metamorphic testing

Metamorphic testing biến đổi input theo một quy tắc mà ta biết output phải thay đổi thế nào, ngay cả khi không có expected output độc lập cho mọi input.

| Biến đổi input | Quan hệ output mong đợi |
| --- | --- |
| Thêm event bị reject | Aggregate không đổi |
| Thêm event amount bằng 0 | Aggregate không đổi |
| Thêm event mới cho account A với +100 | Tổng A tăng 100 |
| Thêm event ID trùng theo policy first-wins | Output không đổi |
| Đổi chữ thường thành chữ hoa trong account ID | Aggregate không đổi sau normalize |
| Hoán vị event có ID duy nhất trong phép cộng | Aggregate không đổi |
| Chia input thành hai batch rồi hợp nhất partial totals | Kết quả bằng một lần xử lý toàn bộ nếu semantics associative |

Chỉ áp dụng phép hoán vị khi operation thực sự không phụ thuộc thứ tự. Nếu duplicate policy là first-wins hoặc phép tính không giao hoán, hoán vị input có thể hợp lệ làm thay đổi output.

### 8.2. Kiểm tra tính chất của phép tổng hợp

Phép reduce song song thường dựa vào tính kết hợp (associativity). Với phép cộng số nguyên không overflow, có thể chia dữ liệu thành các nhóm rồi cộng partial result.

Với phép trừ, nối chuỗi, state machine hoặc phép toán có side effect, việc đổi thứ tự hoặc nhóm có thể làm thay đổi kết quả. Không được parallelize chỉ vì operator có kiểu reduce.

## 9. Floating-point, decimal và timestamp

### 9.1. Floating-point

Phép cộng floating-point không có tính kết hợp tuyệt đối do sai số làm tròn:

```text
(a + b) + c  có thể khác  a + (b + c)
```

Graph có thể tổng hợp theo thứ tự khác bản tuần tự và tạo ra chênh lệch nhỏ. Cách xử lý:

- Dùng integer minor units cho tiền nếu miền giá trị cho phép.
- Dùng BigDecimal với scale/rounding policy rõ.
- Nếu buộc dùng double, xác định absolute/relative tolerance.
- Kiểm tra NaN, infinity và signed zero theo contract.
- Không dùng tolerance lớn đến mức che giấu sai lệch nghiệp vụ.

Ví dụ comparator:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    if (Double.doubleToLongBits(expected)
            == Double.doubleToLongBits(actual)) {
        return true;
    }
    if (!Double.isFinite(expected) || !Double.isFinite(actual)) {
        return false;
    }
    double difference = Math.abs(expected - actual);
    return difference <= absoluteTolerance
            || difference <= relativeTolerance
                    * Math.max(Math.abs(expected), Math.abs(actual));
}
```

### 9.2. Thời gian

Nếu graph dùng event time, window hoặc watermark, so sánh phải dựa trên cùng clock và semantics:

- Dùng Clock có thể inject thay vì gọi trực tiếp system clock trong logic.
- Cố định timezone và precision.
- Phân biệt event time với processing time.
- Định nghĩa late event và allowed lateness.
- Không dùng Thread.sleep làm cách đồng bộ chính trong test.

Test window nên dùng clock giả hoặc trigger có kiểm soát để chạy tái lập.

## 10. So sánh lỗi, retry và side effect

Hai implementation không nhất thiết ném cùng một wrapper exception. Graph bất đồng bộ có thể bọc lỗi trong CompletionException; reference tuần tự ném trực tiếp ArithmeticException hoặc exception nghiệp vụ.

Hãy so sánh **error category và cause gốc**, không chỉ so sánh chuỗi message:

| Trường hợp | Contract cần xác định |
| --- | --- |
| Invalid input | Throw, reject hoặc dead-letter |
| Transient I/O | Retry có giới hạn hay fail |
| Permanent I/O | Fail ngay hay route lỗi |
| Overflow | Báo lỗi hay dùng saturation policy |
| Timeout | Fail, fallback hay partial result |
| Cancellation | Không phát thêm output; resource được dọn |

### 10.1. Không gọi external service hai lần chỉ để so sánh

Nếu reference và graph cùng gọi API thật, test có thể tạo hai side effect. Ví dụ payment, email hoặc tạo shipment không nên được chạy hai lần chỉ vì differential test.

Các cách an toàn:

- Dùng fake/stub adapter trả response cố định.
- Dùng sandbox có dữ liệu cô lập và cleanup.
- Ghi lại input request rồi so sánh request plan trước khi thực thi.
- Dùng idempotency key ổn định nếu test thật sự cần gửi request.
- So sánh command/output dự kiến trước khi gọi side effect.

### 10.2. Retry và duplicate

Retry có thể làm graph phát cùng một event nhiều lần. Oracle phải dùng cùng duplicate policy. Nếu sink idempotent theo event ID, kiểm tra cả:

- Số lần graph thử gửi.
- Số side effect thực sự được commit.
- Trạng thái deduplication store.
- Output cuối.

Chỉ so sánh aggregate cuối có thể che giấu việc một API đã bị gọi hai lần.

## 11. Stateful graph và checkpoint

Với stateful processor, kết quả cần so sánh không chỉ là output cuối mà còn có thể gồm:

- State sau mỗi logical batch.
- Source offset/sequence.
- Window state.
- Timer/watermark.
- Pending output.
- Version/schema của state.

### 11.1. Replay theo prefix

Chạy reference và graph trên các prefix của cùng một event sequence:

```text
prefix 1: e1
prefix 2: e1, e2
prefix 3: e1, e2, e3
...
prefix N: e1, e2, ..., eN
```

So sánh state sau mỗi prefix giúp xác định event đầu tiên làm hai implementation lệch nhau. Chỉ so sánh state cuối có thể khiến việc tìm nguyên nhân khó hơn.

### 11.2. Crash/restart test

Chèn điểm dừng có kiểm soát tại các ranh giới:

1. Sau khi source đọc event nhưng trước khi processor cập nhật state.
2. Sau khi state cập nhật nhưng trước khi sink commit.
3. Sau sink commit nhưng trước source checkpoint.
4. Sau checkpoint nhưng trước khi phát telemetry/ack.

Restart graph từ checkpoint đã lưu, replay input và so sánh state/output với reference. Cần xác định semantics của mỗi điểm crash để biết event được replay hay không.

### 11.3. Checkpoint consistency

Nếu sink commit trước checkpoint, event có thể được xử lý lại sau restart; sink cần idempotent. Nếu checkpoint tiến trước sink commit, event có thể bị mất. Test phải xác nhận đúng giao thức commit, không chỉ xác nhận graph chạy đến cuối.

## 12. Kiểm thử concurrency có thể tái lập

Race condition thường khó tái hiện nếu chỉ chạy test một lần. Một số cách tăng khả năng phát hiện:

- Lặp lại cùng fixture nhiều lần.
- Thay đổi số worker và queue capacity.
- Dùng barrier/latch để ép các tác vụ chạm shared state cùng lúc.
- Tạo completion order ngược input order.
- Inject lỗi tại một stage được chọn.
- Dùng deterministic executor hoặc controllable future trong unit test.
- Đặt timeout và thu thread dump khi test treo.

Không nên thêm sleep ngẫu nhiên rồi coi đó là kiểm thử concurrency đầy đủ. Delay chỉ thay đổi xác suất race, không bảo đảm interleaving cần kiểm tra.

### 12.1. Test không phụ thuộc scheduler

Nếu test yêu cầu một thứ tự cụ thể, hãy tạo điều kiện đồng bộ rõ ràng:

```java
CountDownLatch allowSecond = new CountDownLatch(1);

CompletableFuture<String> first = CompletableFuture.supplyAsync(() -> {
    await(allowSecond);
    return "first";
}, executor);

CompletableFuture<String> second = CompletableFuture.completedFuture("second");
allowSecond.countDown();
```

Đây chỉ là phác thảo kỹ thuật điều khiển thứ tự. Test hoàn chỉnh cần quản lý timeout, interruption và executor lifecycle. Với logic cần kiểm tra thứ tự output, nên assert thứ tự theo contract thay vì dựa vào thời gian thread chạy.

## 13. Ví dụ Java 17: so sánh reference tuần tự với graph song song

Ví dụ dùng một tập ledger event:

- Bỏ event bị reject.
- Bỏ event có account ID rỗng hoặc amount bằng 0.
- Chuẩn hóa account ID bằng trim và uppercase.
- Dedupe theo event ID, giữ lần xuất hiện đầu tiên trong source order.
- Cộng amount theo account bằng integer cents.
- Báo overflow thay vì âm thầm wrap-around.

Reference dùng vòng lặp tuần tự. Graph chạy transform của từng event trên executor, đợi các task hoàn tất rồi reduce theo source order. Hai implementation không dùng chung hàm transform.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class SequentialVsGraphTest {
    record RawEvent(
            String eventId,
            String accountId,
            long amountCents,
            boolean accepted) {
        RawEvent {
            Objects.requireNonNull(eventId, "eventId");
        }
    }

    record LedgerEntry(
            String eventId,
            String accountId,
            long amountCents) {}

    // Independent, deliberately simple oracle.
    static Map<String, Long> sequential(List<RawEvent> events) {
        Map<String, Long> totals = new TreeMap<>();
        Set<String> seenEventIds = new HashSet<>();

        for (RawEvent event : events) {
            if (!seenEventIds.add(event.eventId())) {
                continue;
            }
            if (!event.accepted()) {
                continue;
            }

            String account = event.accountId();
            if (account == null) {
                continue;
            }
            account = account.strip().toUpperCase(Locale.ROOT);
            if (account.isEmpty() || event.amountCents() == 0) {
                continue;
            }

            long current = totals.getOrDefault(account, 0L);
            totals.put(
                    account,
                    Math.addExact(current, event.amountCents()));
        }

        return Collections.unmodifiableMap(totals);
    }

    // Graph-side transform is separate from the reference implementation.
    static Optional<LedgerEntry> graphTransform(RawEvent event) {
        if (!event.accepted()) {
            return Optional.empty();
        }

        if (event.accountId() == null) {
            return Optional.empty();
        }

        String normalizedAccount =
                event.accountId().strip().toUpperCase(Locale.ROOT);
        if (normalizedAccount.isEmpty() || event.amountCents() == 0) {
            return Optional.empty();
        }

        return Optional.of(new LedgerEntry(
                event.eventId(),
                normalizedAccount,
                event.amountCents()));
    }

    static Map<String, Long> graph(
            List<RawEvent> events,
            Executor executor) {
        // Deduplication is source-order-sensitive, so perform it before fan-out.
        List<RawEvent> firstOccurrenceById = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (RawEvent event : events) {
            if (seen.add(event.eventId())) {
                firstOccurrenceById.add(event);
            }
        }

        // Independent map tasks can finish in any order.
        List<CompletableFuture<Optional<LedgerEntry>>> tasks =
                new ArrayList<>();
        for (RawEvent event : firstOccurrenceById) {
            tasks.add(CompletableFuture.supplyAsync(
                    () -> graphTransform(event),
                    executor));
        }

        CompletableFuture<?>[] allTasks =
                tasks.toArray(CompletableFuture<?>[]::new);

        // allOf waits for every map task. Reduction reads results in source order.
        return CompletableFuture.allOf(allTasks)
                .thenApply(ignored -> {
                    Map<String, Long> totals = new TreeMap<>();
                    for (CompletableFuture<Optional<LedgerEntry>> task : tasks) {
                        task.join().ifPresent(entry ->
                                totals.merge(
                                        entry.accountId(),
                                        entry.amountCents(),
                                        Math::addExact));
                    }
                    return Collections.unmodifiableMap(totals);
                })
                .join();
    }

    static void testEquivalentResults(Executor executor) {
        List<RawEvent> events = List.of(
                new RawEvent("e-1", " acct-a ", 1_200, true),
                new RawEvent("e-2", "acct-b", 500, true),
                new RawEvent("e-3", "ACCT-A", -200, true),
                new RawEvent("e-4", "   ", 900, true),
                new RawEvent("e-5", "acct-b", 1_000, false),
                new RawEvent("e-6", "acct-b", 700, true),
                // Duplicate ID: first occurrence wins, so this event is ignored.
                new RawEvent("e-2", null, 999, true)
        );

        Map<String, Long> expected = new TreeMap<>();
        expected.put("ACCT-A", 1_000L);
        expected.put("ACCT-B", 1_200L);

        Map<String, Long> reference = sequential(events);
        Map<String, Long> actual = graph(events, executor);

        assertEquals(expected, reference, "reference fixture");
        assertEquals(reference, actual, "graph vs reference");
        assertEquals(
                List.of("ACCT-A", "ACCT-B"),
                new ArrayList<>(actual.keySet()),
                "canonical key order");
    }

    static void testEmptyInput(Executor executor) {
        Map<String, Long> expected = Map.of();
        assertEquals(expected, sequential(List.of()), "empty reference");
        assertEquals(expected, graph(List.of(), executor), "empty graph");
    }

    static void testPermutationInvariant(Executor executor) {
        List<RawEvent> original = List.of(
                new RawEvent("p-1", "A", 10, true),
                new RawEvent("p-2", "B", 20, true),
                new RawEvent("p-3", "A", 30, true)
        );
        List<RawEvent> permuted = List.of(
                original.get(2),
                original.get(0),
                original.get(1)
        );

        Map<String, Long> first = graph(original, executor);
        Map<String, Long> second = graph(permuted, executor);
        assertEquals(first, second, "permutation invariant aggregate");
        assertEquals(sequential(original), first, "first order reference");
        assertEquals(sequential(permuted), second, "permuted reference");
    }

    static void testOverflow(Executor executor) {
        List<RawEvent> events = List.of(
                new RawEvent("o-1", "A", Long.MAX_VALUE, true),
                new RawEvent("o-2", "A", 1, true)
        );

        boolean referenceFailed = false;
        try {
            sequential(events);
        } catch (ArithmeticException expected) {
            referenceFailed = true;
        }

        boolean graphFailedWithOverflow = false;
        try {
            graph(events, executor);
        } catch (CompletionException error) {
            graphFailedWithOverflow =
                    rootCause(error) instanceof ArithmeticException;
        }

        if (!referenceFailed || !graphFailedWithOverflow) {
            throw new AssertionError(
                    "Both implementations must report arithmetic overflow");
        }
    }

    static Throwable rootCause(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static void assertEquals(
            Object expected,
            Object actual,
            String label) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + " mismatch: expected=" + expected
                            + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            testEquivalentResults(executor);
            testEmptyInput(executor);
            testPermutationInvariant(executor);
            testOverflow(executor);
            System.out.println("ALL DIFFERENTIAL TESTS PASSED");
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException error) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Lưu thành SequentialVsGraphTest.java, biên dịch và chạy bằng JDK 17+:

```text
javac SequentialVsGraphTest.java
java SequentialVsGraphTest
```

Kết quả:

```text
ALL DIFFERENTIAL TESTS PASSED
```

### Phân tích ví dụ

- sequential là oracle dùng vòng lặp và cập nhật TreeMap.
- graphTransform được viết riêng, không gọi lại logic transform của oracle.
- Graph deduplicate trước khi fan-out vì policy giữ event ID đầu tiên phụ thuộc source order.
- Các tác vụ map chạy đồng thời qua executor.
- allOf đợi tất cả tác vụ hoàn tất trước khi reduce.
- Reduction đọc future theo thứ tự source để giữ semantics của phép cộng và overflow.
- So sánh Map.equals kiểm tra key/value; kiểm tra key list riêng xác nhận biểu diễn canonical.
- Test overflow chấp nhận wrapper CompletionException của graph nhưng kiểm tra cause gốc là ArithmeticException.

Ví dụ minh họa một graph finite với transform song song và reduce cuối. Nó chưa mô phỏng broker offset, durable sink, retry hoặc crash recovery; các phần đó cần integration test riêng.

## 14. Những trường hợp biên cần có trong test suite

| Nhóm | Input/cấu hình | Điều cần xác minh |
| --- | --- | --- |
| Empty | Không có event | Output rỗng, complete đúng |
| Single | Một event hợp lệ | Output đúng |
| Duplicate | Cùng event ID nhiều lần | Đúng duplicate policy |
| Invalid | Null/blank/field sai | Reject/error đúng contract |
| Boundary | 0, min/max, amount âm | Đúng rule và không overflow âm thầm |
| Large input | Nhiều partition/batch | Không mất record, không OOM |
| Out of order | Completion đảo thứ tự | Giữ hoặc bỏ order theo contract |
| Slow sink | Consumer chậm | Backpressure và bounded queue hoạt động |
| Failure | Một processor ném lỗi | Error được truyền đúng |
| Cancellation | Hủy giữa pipeline | Ngừng nhận việc và cleanup |
| Retry | Timeout sau side effect | Không tạo duplicate side effect |
| Restart | Crash giữa commit/checkpoint | Replay và state đúng |
| Time | Event trễ/window boundary | Watermark và allowed lateness đúng |
| Numeric | Tổng gần giới hạn | Overflow/precision policy đúng |

## 15. Đọc diff khi hai kết quả khác nhau

Khi test fail, đừng chỉ in toàn bộ hai map lớn. Tạo một report nhỏ:

1. Input seed hoặc event IDs liên quan.
2. Key bị thiếu trong graph.
3. Key chỉ xuất hiện trong graph.
4. Key có giá trị khác.
5. Record bị duplicate hoặc missing.
6. Stage cuối cùng mà hai đường chạy còn giống nhau.
7. Executor, parallelism, queue size và checkpoint.

Ví dụ report:

```text
Mismatch:
  account: ACCT-A
  reference: 12500
  graph:     12300
  delta:      -200

Input events:
  e-101 accepted +5000
  e-102 accepted +7500
  e-103 accepted -200

Last matching stage:
  normalize

First divergent stage:
  aggregate
```

Report theo stage giúp xác định lỗi nằm ở normalize, filter, transform, aggregate hay sink. Với graph lớn, có thể ghi digest theo partition/window để thu hẹp phạm vi trước khi lưu payload đầy đủ.

## 16. Performance testing tách khỏi correctness testing

Bản tuần tự thường chậm hơn graph song song. Không nên dùng thời gian chạy để quyết định hai kết quả có tương đương hay không.

Correctness test cần:

- Cùng input và contract.
- Không phụ thuộc timing của máy.
- Assert output, lỗi, state và checkpoint.
- Có timeout chỉ để tránh treo.

Performance benchmark cần:

- Warm-up JVM và JIT.
- Dataset đủ lớn và đại diện.
- Đo throughput, latency, allocation và GC.
- Thay đổi parallelism, batch size, queue capacity.
- Kiểm soát I/O và môi trường benchmark.
- So sánh cùng semantics và cùng lượng công việc.

Không nên benchmark một graph có retry hoặc side effect khác với bản tuần tự rồi kết luận graph nhanh hơn. Hai implementation phải làm cùng một lượng công việc nghiệp vụ.

## 17. Checklist kiểm chứng graph với bản tuần tự

Trước khi chấp nhận graph:

1. Oracle có độc lập với implementation graph không?
2. Expected output của fixture nhỏ đã được xác minh bằng tay chưa?
3. Contract quy định value, order, multiplicity và duplicate chưa?
4. Comparator có giữ thông tin duplicate khi cần không?
5. Graph đã hoàn tất/drain trước khi thu output chưa?
6. Lỗi được so sánh theo category và root cause chưa?
7. Side effect có được fake hoặc bảo vệ bằng idempotency không?
8. State/checkpoint có được so sánh cùng output không?
9. Có test nhiều mức parallelism và buffer không?
10. Có property/metamorphic test hợp lệ với algebra của phép tính không?
11. Numeric precision, timestamp và timezone có policy rõ không?
12. Failure, cancellation, timeout và restart có được kiểm thử không?
13. Test failure có lưu seed/input để replay không?
14. Performance benchmark có tách khỏi correctness assertion không?

## 18. Tổng kết

So sánh graph với một bản thực hiện tuần tự là cách kiểm chứng mạnh khi graph có concurrency, nhiều stage và state. Bản tuần tự đóng vai trò oracle độc lập; graph phải cho kết quả tương đương theo một contract cụ thể về giá trị, số lượng, thứ tự, lỗi, state, checkpoint và side effect.

Chọn comparator đúng là điều quyết định: sequence khi thứ tự có ý nghĩa, multiset khi cần giữ multiplicity nhưng không quan tâm thứ tự, map khi so sánh aggregate. Differential testing có thể kết hợp property-based và metamorphic testing để mở rộng dữ liệu kiểm tra; crash/restart và side-effect test cần kiểm tra các ranh giới commit thực tế.

Một graph chỉ đáng tin khi nó vừa cho kết quả tương đương với semantics đã xác định, vừa giữ được **không mất dữ liệu, không nhân đôi ngoài policy và phục hồi đúng sau lỗi**. Bản tham chiếu tuần tự giúp làm rõ semantics đó và biến chúng thành những kiểm tra có thể lặp lại.
