# Phát kết quả tích lũy trung gian bằng scan

## 1. Scan giải quyết bài toán gì?

Trong **Dataflow Programming**, nút xử lý được kích hoạt theo dữ liệu và quan hệ phụ thuộc trên đồ thị. Các phép biến đổi như `map`, `filter` hay `flatMap` giúp thay đổi hoặc chọn phần tử; còn khi **kết quả tiếp theo phụ thuộc vào những phần tử đã xử lý trước đó**, ta cần một phép biến đổi có trạng thái. `scan` là một trong những phép biến đổi cơ bản nhất cho bài toán ấy.

Hãy tưởng tượng một luồng biến động số dư của một tài khoản. Số dư đầu kỳ là `0`, sau đó lần lượt có các biến động:

```text
+100, -30, +50, -10
```

Kết quả người dùng muốn xem **sau mỗi giao dịch** là:

```text
100, 70, 120, 110
```

Nếu chỉ tính tổng cuối cùng, ta nhận được `110` nhưng mất các mốc `100`, `70` và `120`. `scan` khắc phục điều này bằng cách cập nhật trạng thái tích lũy sau từng phần tử và **phát kết quả trung gian** cho downstream.

Bài này thuộc chương **Phép biến đổi** của module `DATAFLOW_PROGRAMMING`. Ta sẽ học `scan` từ ngữ nghĩa toán học, cách phát dữ liệu theo pipeline, khác biệt giữa các biến thể API, đến hiện thực với Java, `CompletableFuture` và Reactive Streams. Các nội dung về thứ tự, lập lịch, backpressure và xử lý phân tán là phần quan trọng vì `scan` phụ thuộc vào thứ tự và trạng thái.

Sau bài học, bạn cần:

1. Viết được hàm accumulator và tính chính xác mọi trạng thái trung gian.
2. Phân biệt `scan` với `reduce`, `map`, window aggregate và running aggregation theo khóa.
3. Hiểu ảnh hưởng của seed, thứ tự đầu vào, duplicate, lỗi, hủy và hoàn tất luồng.
4. Hiện thực một phép scan đơn giản có thể chạy bằng Java 17; biết giới hạn của `Flow.Subscriber` minh họa và các yêu cầu khi xây `Processor` thực sự.
5. Thiết kế kiểm thử và quan sát cho scan trong luồng nhiều khóa, nhiều worker hoặc nguồn dữ liệu có thể replay.

## 2. Định nghĩa chính xác bằng trạng thái và hàm tích lũy

Cho chuỗi đầu vào `x₁, x₂, ..., xₙ`, trạng thái đầu `s₀` và hàm tích lũy:

\[
f : S \times X \to S
\]

Trạng thái sau phần tử thứ `i` được định nghĩa:

\[
s_i = f(s_{i-1}, x_i), \qquad i \geq 1
\]

Với cách hiểu **scan phát trạng thái sau khi xử lý mỗi phần tử**, luồng đầu ra là:

\[
\operatorname{scan}(s_0, [x_1, \ldots, x_n])
= [s_1, s_2, \ldots, s_n]
\]

Trong ví dụ số dư:

\[
f(s, x) = s + x,\qquad s_0=0
\]

| Lượt | Input `xᵢ` | State trước `sᵢ₋₁` | State sau `sᵢ` | Output phát ra |
|---|---:|---:|---:|---:|
| 1 | +100 | 0 | 100 | 100 |
| 2 | -30 | 100 | 70 | 70 |
| 3 | +50 | 70 | 120 | 120 |
| 4 | -10 | 120 | 110 | 110 |

Như vậy, `scan` thực hiện chuỗi phụ thuộc:

```mermaid
flowchart LR
    Z["Seed s0 = 0"] --> A["f(s0, +100)"]
    A --> B["f(s1, -30)"]
    B --> C["f(s2, +50)"]
    C --> D["f(s3, -10)"]
    A -. "emit s1=100" .-> O1["100"]
    B -. "emit s2=70" .-> O2["70"]
    C -. "emit s3=120" .-> O3["120"]
    D -. "emit s4=110" .-> O4["110"]
```

Mỗi trạng thái mới phụ thuộc trực tiếp vào trạng thái trước. Trong mô hình tuần tự, đây là một **chuỗi phụ thuộc dữ liệu**, kể cả khi các nút khác của pipeline có thể chạy đồng thời.

### 2.1. Seed và trạng thái đầu không phải lúc nào cũng giống phần tử dữ liệu

`s₀` là giá trị khởi tạo của accumulator, chẳng hạn số dư đầu kỳ, bộ đếm `0`, một map trống hoặc trạng thái máy trạng thái ban đầu.

Nhưng **các API có cách phát seed khác nhau**:

- Một dạng `scan(seed, f)` có thể phát **seed trước**, rồi mới phát các trạng thái sau từng input.
- Một dạng scan có seed khác có thể chỉ phát `s₁...sₙ`.
- Một dạng `scan(f)` không có seed có thể dùng **phần tử đầu tiên làm trạng thái đầu**, sau đó áp dụng `f` từ phần tử thứ hai.
- Nếu nguồn rỗng, scan có seed có thể vẫn phát seed; scan không seed có thể không phát phần tử nào.

Ví dụ, với `[+100, -30]` và seed `0`:

| Ngữ nghĩa API | Output |
|---|---|
| Chỉ phát sau khi xử lý input | `[100, 70]` |
| Phát cả seed ban đầu | `[0, 100, 70]` |
| Scan không seed, dùng input đầu làm state | `[100, 70]` |

Không có quy tắc duy nhất cho mọi thư viện. Chẳng hạn, các biến thể `scan` có seed trong một số thư viện Reactive Streams phổ biến phát seed như một phần tử đầu ra; khi thiết kế hợp đồng, phải **kiểm tra tài liệu của chính operator đang dùng**. Hai pipeline có cùng công thức nhưng khác quy tắc phát seed sẽ có khác biệt về số output, biểu đồ UI và cách đếm sự kiện.

### 2.2. State có thể khác kiểu input và output

Với phép cộng, `S` và `X` đều có thể là số nguyên; nhưng không bắt buộc như vậy.

Ví dụ đếm lỗi theo luồng log:

```text
Input X: LogEvent(level, message, timestamp)
State S: ErrorStats(total, warningCount, errorCount)
Output: ErrorStats sau từng LogEvent
```

Một accumulator có thể là:

```java
record ErrorStats(long total, long warnings, long errors) {}

static ErrorStats accumulate(ErrorStats previous, LogEvent event) {
    return new ErrorStats(
        Math.addExact(previous.total(), 1),
        Math.addExact(previous.warnings(),
            event.level() == Level.WARN ? 1 : 0),
        Math.addExact(previous.errors(),
            event.level() == Level.ERROR ? 1 : 0)
    );
}
```

Đoạn mã trên minh họa chữ ký và logic của accumulator (giả định `LogEvent` và `Level` đã được định nghĩa). Nó trả **state mới** thay vì sửa một singleton dùng chung, giúp các lượt cập nhật dễ kiểm thử và hạn chế sai sót khi concurrency tăng.

## 3. Phân biệt scan, reduce, map và các phép xử lý trạng thái

| Phép biến đổi | Quan hệ với phần tử trước | Số output thông thường với N input | Tình huống phù hợp |
|---|---|---|---|
| `map(f)` | Độc lập với state tích lũy | N | Đổi định dạng mỗi record |
| `filter(p)` | Không cần state tích lũy trong trường hợp đơn giản | Từ 0 đến N | Chỉ giữ event đạt điều kiện |
| `reduce(f)` | Có accumulator, thường phát khi upstream kết thúc | Một kết quả cuối (tùy API/nguồn rỗng) | Tính tổng batch, thống kê cuối kỳ |
| `scan(seed,f)` | Mỗi kết quả dùng state của phần tử trước | N hoặc N+1 tùy seed/API | Số dư, running total, tiến độ theo từng event |
| `window aggregate` | Tích lũy trong cửa sổ được định nghĩa | Theo chính sách trigger/window | Tổng theo phút, giờ hoặc nhóm |
| `keyed scan` | Một accumulator riêng cho mỗi khóa | Theo số event và quy tắc phát | Số dư từng tài khoản, số lần lỗi từng thiết bị |

### 3.1. Scan và reduce có cùng phép tích lũy nhưng hợp đồng kết quả khác nhau

Cho `[3, 1, 4, 2]` với seed `0`:

```text
map(x -> x * 2)          = [6, 2, 8, 4]
reduce(sum)              = 10
scan(sum; emit after x)  = [3, 4, 8, 10]
```

`reduce` phù hợp khi chỉ cần kết quả tổng kết. `scan` phù hợp khi mỗi mốc thay đổi đều hữu ích cho hiển thị, cảnh báo, chuyển trạng thái hoặc các nút downstream khác.

Về tài nguyên, `scan` không nhất thiết phải lưu danh sách kết quả trước đó: với tổng cộng dồn, chỉ cần **một accumulator**. Tuy nhiên, vì phát nhiều giá trị hơn `reduce`, nó có thể tạo **nhiều áp lực hơn lên downstream**, nhất là khi mỗi output được gửi qua mạng hoặc ghi database.

### 3.2. Khi nào nên dùng scan thay vì map?

Nếu kết quả của một record chỉ phụ thuộc vào chính record đó, hãy dùng `map`:

```text
price -> price * 0.9
```

Nếu kết quả cần biết lịch sử được tích lũy, hãy dùng `scan`:

```text
(lastBalance, transaction) -> lastBalance + transaction.amount
```

Đừng dùng một biến `balance` toàn cục nằm ngoài lambda của `map` để giả vờ thực hiện scan trong môi trường nhiều thread. Cách làm đó giấu state và quan hệ phụ thuộc, dễ tạo race condition khi runtime thay đổi thứ tự, chia worker hoặc retry.

## 4. Một lần kích hoạt scan diễn ra thế nào?

Một operator scan có thể được mô hình hóa như một máy trạng thái lặp lại:

```mermaid
stateDiagram-v2
    [*] --> READY: seed initialized
    READY --> WAIT: demand / await next element
    WAIT --> CALCULATE: valid input and capacity available
    CALCULATE --> EMIT: new state = f(old state, input)
    EMIT --> WAIT: output handed over per contract
    WAIT --> COMPLETE: upstream completes and pending data handled
    CALCULATE --> ERROR: accumulator throws
    EMIT --> ERROR: downstream / emission fails
    WAIT --> CANCELLED: cancellation
    COMPLETE --> [*]
    ERROR --> [*]
    CANCELLED --> [*]
```

Đây là **mô hình logic**. Framework có thể không biểu diễn riêng từng trạng thái, và chính xác lúc nào callback chạy tùy scheduler, queue, demand và giao thức.

Bất biến cốt lõi:

1. Với cùng một chuỗi input có thứ tự và cùng seed, accumulator **xác định** phải tạo cùng chuỗi state, nếu không có phụ thuộc bất định bên ngoài.
2. Kết quả thứ `i` của cùng một state chain phải phụ thuộc vào việc tính xong trạng thái thứ `i−1`.
3. State của khóa này không được vô tình trộn với khóa khác.
4. Lỗi và hủy có thể dừng chuỗi trước khi phát hết output.
5. State tính xong chưa chắc đã được sink nhận hoặc commit thành công; cần phân biệt **compute**, **emit** và **acknowledge**.

### 4.1. Scan không tự sắp xếp sự kiện

Giả sử luồng đầu vào **nhận được** là `[+100, -30, +50]` thì scan chạy theo thứ tự đó. Nếu nguồn chuyển thành `[+50, +100, -30]`, các mốc trung gian sẽ là `[50, 150, 120]`.

Tổng cuối vẫn là `120` cho phép cộng chính xác, nhưng **ý nghĩa từng mốc** đã khác. Với những accumulator nhạy thứ tự như trạng thái đơn hàng, kiểm tra giới hạn chi tiêu hoặc phép nối chuỗi, thứ tự đến có thể làm thay đổi cả kết quả cuối.

Điều này quan trọng khi dùng `merge`, `flatMap` bất đồng bộ, nhiều partition hoặc executor song song: một stream sau khi ghép nhiều nguồn không tự có thứ tự sự kiện nghiệp vụ. Hợp đồng phải nói rõ quét theo thứ tự nào.

### 4.2. Điều kiện phát output khi có backpressure

Một phép scan đúng theo hợp đồng Reactive Streams không được đẩy vô hạn `onNext` tới subscriber chưa có demand. Với operator có trạng thái, runtime cần phối hợp:

```text
upstream input
      ↓
scan(state, input) ──> produced prefix result
      ↓
downstream request(n) / available capacity
      ↓
onNext(prefix result)
```

Nếu downstream chậm, scan và các nút upstream có thể bị giới hạn tốc độ hoặc đệm theo một chính sách hữu hạn. Một số API nhận input và cập nhật state trước khi output được tiêu thụ; ranh giới này phụ thuộc vào runtime. **Không suy rằng state đã cập nhật thì kết quả đã được sink ghi bền vững.**

## 5. Ví dụ thực tế: số dư giao dịch và trạng thái theo khóa

Một ngân hàng hoặc ví điện tử cần cập nhật trạng thái tài khoản sau mỗi biến động.

```text
Account A: +100, -30, +50
Account B: +20,  -5
```

Nếu trộn hai tài khoản vào một accumulator, ta nhận một số dư vô nghĩa. Do đó cần **scan riêng theo khóa**:

| Thứ tự quan sát | Khóa tài khoản | Thay đổi | State A | State B | Output |
|---|---|---:|---:|---:|---|
| 1 | A | +100 | 100 | 0 | A = 100 |
| 2 | B | +20 | 100 | 20 | B = 20 |
| 3 | A | -30 | 70 | 20 | A = 70 |
| 4 | B | -5 | 70 | 15 | B = 15 |
| 5 | A | +50 | 120 | 15 | A = 120 |

Trạng thái toàn cục lúc này là một ánh xạ:

\[
State = \{A \mapsto 120,\ B \mapsto 15\}
\]

Một cách triển khai ở mức ý tưởng:

```text
event stream
    -> validate + deduplicate (if required)
    -> keyBy(accountId)
    -> scan per accountId
    -> emit BalanceUpdated(accountId, balance, eventId)
    -> downstream sink
```

### 5.1. Lưu ý về thứ tự và bản ghi trùng

Giả sử cùng một giao dịch `tx-9 (-30)` được giao lại hai lần vì consumer chết trước khi ack. Scan thuần túy sẽ trừ `30` hai lần, bởi đối với nó **đó là hai phần tử đầu vào**.

Muốn tránh điều đó, cần kiểm tra `eventId` hoặc idempotency key theo chính sách, lưu state và tiến độ xử lý một cách bền vững nếu cần. Nhưng chỉ lọc trùng trong RAM không đủ khi worker restart. Cũng không được dùng `accountId` để deduplicate vì nhiều giao dịch hợp lệ có cùng account ID.

Tương tự, sự kiện đến sai thứ tự phải được giải quyết **trước hoặc trong** phép scan bằng chiến lược có nghĩa nghiệp vụ, chẳng hạn sequence number liên tục theo tài khoản, buffer để reorder, hoặc quy trình sửa trạng thái đã công bố. Timestamp không phải lúc nào cũng đủ để tạo thứ tự duy nhất.

### 5.2. Không nhầm phép tính running balance với ledger thực tế

Ví dụ số dư ở trên giải thích toán tử `scan`. Hệ thống kế toán và thanh toán thực tế cần thêm quy tắc xử lý tiền tệ (đơn vị nhỏ nhất/decimal), giao dịch nguyên tử, hạn mức, phân quyền, double-entry ledger và đối soát. **Output scan chỉ là giá trị được tính từ luồng đầu vào**, không tự bảo đảm số dư có thẩm quyền của một hệ thống tài chính.

## 6. Ví dụ Java 17: scan bằng vòng lặp thuần

Trước khi đưa vào framework Reactive, có thể hiện thực ngữ nghĩa scan dưới dạng một hàm thuần, dễ kiểm thử và xác định chính xác khi nào phát output.

```java
import java.util.ArrayList;
import java.util.List;

public class RunningBalanceScan {
    record Change(String eventId, long amount) {}

    // Emits one intermediate balance AFTER each input change.
    static List<Long> scan(long openingBalance, List<Change> changes) {
        long balance = openingBalance;
        List<Long> output = new ArrayList<>(changes.size());

        for (Change change : changes) {
            balance = Math.addExact(balance, change.amount());
            output.add(balance);
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
            new Change("tx-1", +100),
            new Change("tx-2", -30),
            new Change("tx-3", +50),
            new Change("tx-4", -10)
        );

        System.out.println(scan(0, changes));
        // [100, 70, 120, 110]
        System.out.println(scan(500, changes));
        // [600, 570, 620, 610]
        System.out.println(scan(0, List.of()));
        // []
    }
}
```

Lưu file `RunningBalanceScan.java`, biên dịch bằng `javac RunningBalanceScan.java` và chạy `java RunningBalanceScan`. Ví dụ sử dụng Java 17 (hỗ trợ `record`) và thư viện chuẩn JDK.

Các điểm cần chú ý:

- Kết quả chứa **một trạng thái cho mỗi phần tử input**, **không** tự phát seed ban đầu. Đây là hợp đồng của hàm `scan` ta vừa viết, không đại diện cho mọi API có tên `scan`.
- `Math.addExact` báo lỗi khi số nguyên `long` tràn; nếu đổi thành toán tử `+`, Java có thể tràn số im lặng và cho kết quả sai.
- `List.copyOf` giúp output không bị thêm/xóa phần tử từ bên ngoài; khi state là object mutable cần quy tắc sao chép/immutability chặt chẽ hơn.
- Đây là **batch scan**: hàm trả toàn bộ list sau khi xử lý xong, nên dùng bộ nhớ `O(N)` cho các kết quả. **Streaming scan** có thể chỉ giữ `O(1)` state cho phép cộng và phát từng kết quả để không giữ toàn bộ lịch sử trong RAM.

### 6.1. Hàm accumulator quan trọng hơn cú pháp API

Với phép cộng, accumulator:

```java
long next = Math.addExact(previous, change.amount());
```

Với máy trạng thái đơn hàng:

```text
state = CREATED
on PAYMENT_CONFIRMED -> PAID
on SHIPPED           -> SHIPPED
on CANCELLED         -> CANCELLED (chỉ nếu transition hợp lệ)
```

Một scan state machine phải **từ chối transition không hợp lệ**, không chỉ lưu trạng thái mới nhất mà bỏ qua lịch sử và bất biến nghiệp vụ. Lập trình viên có thể truyền các event tới một hàm `transition(state, event)`, rồi phát `state` sau từng event hợp lệ.

## 7. Ví dụ Java 17 với `Flow`: tính và quan sát scan từng phần tử

Giao thức Reactive Streams mô tả truyền nhiều phần tử qua `Publisher` và `Subscriber` với cơ chế demand. Java có các interface tương ứng trong `java.util.concurrent.Flow`.

Ví dụ sau dùng `SubmissionPublisher<Change>` tạo dòng sự kiện và `Subscriber<Change>` giữ accumulator, in trạng thái sau từng `onNext`. Subscriber yêu cầu từng phần tử bằng `request(1)` để minh họa **demand**, đồng thời phát hiện lỗi phép cộng và cancel subscription.

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class FlowRunningScanDemo {
    record Change(String eventId, long amount) {}

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try (SubmissionPublisher<Change> publisher =
                 new SubmissionPublisher<>()) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;
                private long balance = 0;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    this.subscription = s;
                    s.request(1);
                }

                @Override
                public void onNext(Change change) {
                    try {
                        balance = Math.addExact(balance, change.amount());
                        // Intermediate result computed for this input.
                        System.out.printf(
                            "%s -> %d%n", change.eventId(), balance);
                        subscription.request(1);
                    } catch (ArithmeticException error) {
                        // Local failure. Stop receiving future elements.
                        failure.set(error);
                        subscription.cancel();
                        finished.countDown();
                    }
                }

                @Override
                public void onError(Throwable error) {
                    failure.set(error);
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Source completed");
                    finished.countDown();
                }
            });

            List<Change> changes = List.of(
                new Change("tx-1", +100),
                new Change("tx-2", -30),
                new Change("tx-3", +50),
                new Change("tx-4", -10)
            );

            for (Change change : changes) {
                publisher.submit(change);
            }
            publisher.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
            }
        }

        if (failure.get() != null) {
            throw new IllegalStateException("Scan failed", failure.get());
        }
    }
}
```

Lưu `FlowRunningScanDemo.java`, chạy `javac FlowRunningScanDemo.java` rồi `java FlowRunningScanDemo`. Với input đã cho, các dòng tính kết quả trung gian được in theo thứ tự:

```text
tx-1 -> 100
tx-2 -> 70
tx-3 -> 120
tx-4 -> 110
Source completed
```

**Giới hạn rất quan trọng của ví dụ:**

1. Đây là **subscriber cuối** thực hiện logic scan và in output. Nó **chưa phải** một `Flow.Processor` đưa các trạng thái trung gian cho subscriber khác. Muốn xây processor có thể ghép vào pipeline, phải thực hiện đầy đủ hợp đồng `Publisher` *và* `Subscriber`, quản lý demand/buffer/hủy/terminal ở cả hai phía.
2. `request(1)` giới hạn số `onNext` upstream được phép gửi chưa có demand; `SubmissionPublisher` vẫn có thể giữ các phần tử đã `submit` trong buffer. `submit` có thể block khi buffer đầy; không nên coi ví dụ là hệ thống có bảo đảm quản lý bộ nhớ/độ bền hoàn chỉnh.
3. Accumulator `balance` thuộc **một subscription**. Các tín hiệu tới cùng subscriber theo `Flow` được tuần tự hóa, nên ví dụ không đòi lock riêng cho cập nhật đơn giản này. Không nên chuyển `balance` thành biến `static` chia sẻ giữa nhiều subscriber.
4. Khi `Math.addExact` thất bại, subscriber tự ghi nhận lỗi, gọi `cancel()` và hoàn tất latch; điều này **không phải** publisher đã phát `onError`. Hủy không buộc publisher gửi terminal callback.
5. `onComplete` báo nguồn đã kết thúc bình thường theo subscription. Nó không tự chứng minh từng dòng log hoặc kết quả downstream đã được ghi bền vững.

### 7.1. Nếu cần phát kết quả scan cho downstream?

Trong thư viện Reactive có operator scan chuyên dụng, có thể mô tả ở mức ý tưởng như sau:

```text
Publisher<Change>
    .scan(openingBalance, (balance, change) -> balance + change.amount)
    -> Publisher<BalanceUpdated>
```

Đây là **pseudocode**: `scan` và tên kiểu do thư viện quyết định. `java.util.concurrent.Flow` chỉ định nghĩa các interface; **JDK không cung cấp operator `scan` trực tiếp trên `Flow.Publisher`**. Một số thư viện có biến thể phát seed, một số có biến thể không phát seed; cần đọc hợp đồng cụ thể và test số phần tử.

Có hai cách triển khai ứng dụng thực tế: dùng operator của thư viện Reactive có backpressure, hoặc viết `Flow.Processor` kiểm soát nội bộ demand, terminal state, bộ đệm và hủy. Việc tự xây processor đúng giao thức phức tạp hơn nhiều so với vài dòng cập nhật biến, vì một subscriber có thể yêu cầu dữ liệu chậm hơn upstream; có thể nhiều subscriber tùy thiết kế và cần xác định khi nào thực thi accumulator so với khi nào publish output.

## 8. Scan với `CompletableFuture`: quan hệ phụ thuộc tuần tự

`CompletableFuture<T>` biểu diễn **một kết quả hoàn tất**, không phải một stream nhiều phần tử. Dù vậy, ta có thể nối các future để mô tả một chuỗi phụ thuộc của phép scan hữu hạn.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class FutureScanDemo {
    public static void main(String[] args) {
        List<Long> changes = List.of(100L, -30L, 50L, -10L);

        CompletableFuture<Long> stage =
            CompletableFuture.completedFuture(0L);

        for (long delta : changes) {
            stage = stage.thenApply(previous -> {
                long next = Math.addExact(previous, delta);
                System.out.println(next);
                return next;
            });
        }

        long finalBalance = stage.join();
        System.out.println("Final=" + finalBalance);
    }
}
```

Output ở dạng:

```text
100
70
120
110
Final=110
```

Đây là **chuỗi các stage tương lai**, có phụ thuộc vào kết quả trước. Nó dùng `System.out.println` để quan sát giá trị trung gian; nó **không chuyển thành publisher có backpressure**. Đặc biệt, vì future ban đầu đã hoàn tất, các callback `thenApply` có thể chạy ngay trong thread đăng ký; không được dùng ví dụ này để kết luận mỗi stage sẽ chạy trên một thread khác hoặc cải thiện throughput nhờ song song.

Nếu mỗi bước cần I/O bất đồng bộ, `thenCompose` giúp biểu diễn bước tiếp theo trả về một future; nhưng quan hệ tích lũy theo state trước vẫn hạn chế khả năng song song của chuỗi cùng khóa.

## 9. Inclusive, exclusive và scan không seed

Trong một số bài toán, cần quyết định output ứng với trạng thái **trước** hay **sau** khi xử lý phần tử.

Với seed `s₀=0` và input `[2, 3, 4]`:

- **Inclusive scan:** trạng thái sau mỗi input, `[2, 5, 9]`.
- **Exclusive scan:** trạng thái trước mỗi input, `[0, 2, 5]`.
- **Scan phát seed rồi inclusive:** `[0, 2, 5, 9]` (N+1 output).
- **Không seed:** có thể lấy input đầu làm accumulator, `[2, 5, 9]` với phép cộng; với kiểu `S` khác `X`, biến thể không seed có thể không thích hợp.

Những thuật ngữ **inclusive/exclusive scan** phổ biến trong thuật toán prefix-sum; tên API trong thư viện luồng không nhất thiết tương ứng một đối một. Khi chuyển dữ liệu qua các node, phải xác định rõ giá trị mang ý nghĩa nào. Ví dụ, giới hạn tín dụng cần kiểm tra **trước khi áp dụng giao dịch** có thể dùng exclusive state; bảng biến động số dư muốn hiển thị **sau mỗi giao dịch** sẽ dùng inclusive state.

### 9.1. Scan có seed cho source rỗng

Cho source rỗng `[]`:

```text
inclusive emit-after-input: []
emit-seed-then-update : [seed]
reduce-with-identity : seed (một kết quả cuối khi complete)
```

Điều này ảnh hưởng đến logic downstream. Nếu một batch không có giao dịch, việc nhận một output seed có thể đúng để hiển thị số dư đầu kỳ, nhưng nếu downstream hiểu mỗi output là một giao dịch đã xử lý thì sẽ **đếm thừa**.

### 9.2. Có cần phát trạng thái không đổi?

Hãy xét một event không ảnh hưởng accumulator, chẳng hạn giao dịch đã bị loại vì không hợp lệ. Có hai chính sách:

1. **Filter trước scan:** không đưa event tới accumulator, nên không có prefix output tương ứng.
2. **Scan vẫn nhận event:** accumulator trả state cũ, nên có thể phát **cùng một giá trị hai lần**.

Dùng `distinctUntilChanged` sau scan có thể loại output số dư lặp, nhưng cũng có thể xóa mất tín hiệu \"đã xử lý event\". Vì vậy việc lọc trùng output phải dựa trên hợp đồng nghiệp vụ, không chỉ trên việc hai state bằng nhau.

## 10. Tính kết hợp, parallel prefix và giới hạn song song

Với phép cộng, ta có:

\[
(a+b)+c=a+(b+c)
\]

Đây là tính **kết hợp** (*associativity*). Nếu toán tử kết hợp và có phần tử đơn vị `e` sao cho `f(e,x)=f(x,e)=x`, cấu trúc này tạo thành một **monoid**, giúp một số thuật toán parallel prefix scan tính kết quả bằng các pha trên những đoạn độc lập.

Ví dụ input `[1,2,3,4,5,6]` có thể tách thành các đoạn, tính tổng nội bộ, sau đó áp dụng tổng từ các đoạn trước để chỉnh các prefix của đoạn sau. Dù vậy, **một scan stateful bất kỳ không tự động song song hóa được**:

- Nếu `f` phụ thuộc vào state trước theo cách không kết hợp hoặc có side effect, không thể tùy ý hoán đổi hay chia đoạn.
- Với số thực dấu phẩy động, phép cộng **không kết hợp chính xác theo IEEE 754**, nên đổi thứ tự tính có thể đổi bit kết quả; chính sách sai số và tính tái lập cần được xác định.
- Kết hợp không có nghĩa **giao hoán**. Ví dụ nối chuỗi là kết hợp nhưng đổi thứ tự phần tử làm đổi output.
- Trong stream dài hạn, operator scan vẫn phải bảo toàn thứ tự ý nghĩa trong **mỗi chuỗi trạng thái**, ngay cả khi runtime có thể xử lý các khóa khác nhau song song.

Không nên bật `parallelStream()` hay thêm executor vào giữa một chuỗi scan mutable rồi tin rằng vẫn có đúng thứ tự. Cần chứng minh tính kết hợp, phần tử đơn vị, quy tắc chia đoạn và cách ghép prefix nếu muốn dùng thuật toán parallel scan.

## 11. Windowed scan và điểm reset trạng thái

Một scan liên tục sẽ tích lũy từ seed ban đầu cho tới khi kết thúc hoặc được reset. Với luồng vô hạn, điều này có thể đúng (ví dụ tổng từ đầu phiên), nhưng nhiều nghiệp vụ cần **state theo phiên hoặc cửa sổ**.

Ví dụ thống kê số request trong mỗi phút:

```text
minute 10:00 -> counts 1, 2, 3, 4
minute 10:01 -> counts 1, 2, ...
```

Lúc đó mỗi window có seed riêng và vòng đời riêng. Cần định nghĩa:

- Cửa sổ theo **event time** hay **processing time**?
- Tài khoản/nhóm nào là khóa để tách state?
- Khi nào window được mở, đóng và phát output cuối?
- Khi có **late event** thuộc window đã đóng, hệ thống bỏ qua, sửa lại kết quả hay phát bản hiệu chỉnh?
- Nếu người dùng yêu cầu output trung gian, các cập nhật lại của cùng window được định danh bằng version nào?

### 11.1. Không đánh đồng windowed scan với running total toàn thời gian

Cùng input nhưng quy tắc reset khác sẽ tạo kết quả khác. Nếu không ghi rõ phiên/window, một số `0` đầu window mới có thể bị hiểu nhầm thành reset bất thường của tài khoản.

Một hợp đồng output có thể là:

```text
BalanceSnapshot(
    accountId,
    windowStart,
    windowEnd,
    revision,
    eventId,
    balance
)
```

Thông tin window và revision giúp downstream phân biệt cập nhật cùng cửa sổ với output của cửa sổ mới. Nếu dùng watermark trong hệ thống xử lý theo event time, phải đặt chính sách riêng cho sự kiện đến muộn; scan không tự xử lý vấn đề đó.

## 12. Scan trong hệ thống phân tán: phân vùng, state và khôi phục

Trong luồng nhiều khóa, mỗi khóa có thể được đưa tới một phân vùng hoặc một nhóm worker giữ state riêng:

```mermaid
flowchart LR
    E[Transaction events] --> K[Key by accountId]
    K --> A[Partition 0 scan]
    K --> B[Partition 1 scan]
    K --> C[Partition 2 scan]
    A --> S[State / checkpoint]
    B --> S
    C --> S
    A --> O[Balance updates]
    B --> O
    C --> O
```

Bức tranh này yêu cầu các hợp đồng về:

| Vấn đề | Rủi ro | Biện pháp |
|---|---|---|
| Thứ tự theo khóa | Transaction cùng tài khoản bị áp dụng sai thứ tự | Quy tắc partition + sequence/version theo khóa |
| Worker restart | Mất state của accumulator trong RAM | Checkpoint/state store có thể phục hồi và input replay |
| Message được giao lại | Một delta bị cộng hai lần | Idempotency/dedup + commit/checkpoint nhất quán |
| Rebalance | Một khóa chuyển worker khi còn event in-flight | Handoff state, fence worker cũ, xử lý offset phù hợp |
| Tắc nghẽn theo khóa | Một tài khoản nóng làm nghẽn partition | Theo dõi hot key; tối ưu nhưng vẫn giữ thứ tự nghiệp vụ |
| Quá nhiều khóa | State map tăng không giới hạn | TTL/eviction chỉ khi semantics cho phép; state store bền vững |
| Sink chậm | Output prefix xếp hàng | Backpressure, bounded queue, capacity và retry có giới hạn |

### 12.1. Checkpoint state và offset phải tương thích

Giả sử worker xử lý `tx-10`, cập nhật state từ `100` lên `130` rồi chết trước khi commit offset. Khi khởi động lại, broker có thể giao `tx-10` lần nữa. Nếu phục hồi state đã là `130` nhưng vẫn cộng thêm `30`, ta được `160` sai.

Các hướng thiết kế gồm:

- Snapshot state và offset cùng một điểm nhất quán.
- Lưu ID sự kiện đã áp dụng hoặc sequence đã commit trong cùng giao dịch với state.
- Sử dụng framework/state backend có bảo đảm chính xác theo phạm vi đã nêu.
- Thiết kế sink idempotent cho output `BalanceUpdated`.

**Gắn thêm `eventId` vào record không tự tạo exactly-once**. Cần phối hợp ranh giới đọc, áp dụng state, phát kết quả và xác nhận/commit. Side effect ngoài cơ chế checkpoint cũng phải được xử lý theo hợp đồng riêng.

### 12.2. Replay có thể phát lại các mốc trung gian

Đọc lại cùng nguồn từ đầu với cùng seed và cùng thứ tự là cách dựng lại kết quả scan. Tuy nhiên replay có thể **phát lại toàn bộ output trung gian**. Nếu downstream thực hiện side effect (ghi lịch sử, phát thông báo, tính phí), cần đánh dấu chế độ replay hoặc dùng event ID/version ổn định cùng sink idempotent để tránh hiệu ứng lặp.

Muốn so sánh kết quả giữa các bản chạy, cần xác định phiên bản accumulator, seed, input range, ordering và snapshot. Nếu thay đổi quy tắc nghiệp vụ, cùng input có thể tạo prefix mới; không nên ghi đè lịch sử cũ một cách im lặng.

## 13. Lỗi, timeout, cancellation và completion

Scan giữ state qua nhiều phần tử, nên lỗi ở giữa luồng đặt ra câu hỏi: **đã xử lý những gì trước lỗi và còn có thể phát tiếp không?**

| Tình huống | Kết quả cần thiết kế rõ | Ví dụ |
|---|---|---|
| Accumulator ném lỗi | Dừng luồng hoặc chuyển lỗi thành dữ liệu theo policy | Tràn `long` khi cộng |
| Input sai nghiệp vụ | Loại, quarantine, hoặc chuyển thành `Failure` | Transaction thiếu accountId |
| Timeout upstream | Lỗi terminal, retry hoặc tạm dừng theo hợp đồng | Nguồn dữ liệu ngừng phát lâu |
| Subscriber hủy | Ngừng phát theo subscription; cleanup state/resource | Người dùng đóng dashboard |
| Source hoàn tất | Phát terminal completion sau khi phần tử đã được xử lý theo hợp đồng | Đọc hết file CSV |
| Downstream chậm | Chờ demand, buffer có giới hạn hoặc reject | Sink DB chỉ nhận 100 event/s |
| Worker restart | Khôi phục state và dữ liệu chưa ack | Có thể phải replay một số phần tử |

### 13.1. Lỗi giữa chuỗi tích lũy

Cho `[+100, -30, invalid, +50]`:

- Nếu `invalid` khiến operator **terminal error**, các output `[100,70]` đã phát trước đó vẫn có thể đã được downstream tiêu thụ; `+50` sẽ không tạo output trong subscription đó.
- Nếu policy cho phép **error-as-data** và lọc event lỗi khỏi phép tích lũy, prefix sau phần tử `+50` có thể là `120`, đồng thời stream lỗi nghiệp vụ ghi nhận event `invalid`.
- Nếu retry phần tử lỗi, phải bảo đảm phần tử thành công trước đó **không bị áp dụng lại** vào state một cách vô ý.

Hai cách xử lý khác nhau phải được diễn đạt trong hợp đồng; không nên tự `catch` rồi trả state cũ cho mọi lỗi vì có thể che mất lỗi nghiêm trọng.

### 13.2. Hủy không nhất thiết hoàn tác state hoặc side effect

Trong Reactive Streams, `Subscription.cancel()` yêu cầu ngừng nhận thêm phần tử, nhưng nó không bảo đảm rằng những callback hoặc lời gọi I/O đang chạy được rollback. Nếu output prefix đã được ghi vào DB, hủy luồng sau đó không tự xóa các bản ghi ấy.

Với `CompletableFuture`, việc hoàn tất ngoại lệ bởi `orTimeout` hoặc `cancel` cũng không mặc nhiên ngắt công việc gốc. Khi scan kết hợp I/O hoặc ghi dữ liệu, cần cấu hình timeout ở client, hủy hợp tác và idempotency/transaction tại sink.

### 13.3. Khi nào scan kết thúc?

Một streaming scan **không phát hoàn tất chỉ vì đã phát một prefix**. Với nguồn hữu hạn, khi upstream phát `onComplete` và operator đã đáp ứng chính sách xử lý dữ liệu đang chờ, downstream có thể nhận completion. Với luồng vô hạn, operator có thể chạy mãi nếu không có lỗi hoặc hủy.

Đặc biệt, một scan có seed được **phát ra trước dữ liệu** không có nghĩa source đã hoàn tất; downstream cần phân biệt seed là snapshot ban đầu và một kết quả cập nhật thật.

## 14. Hiệu năng, bộ nhớ và backpressure của scan

Một scan cộng dồn theo một khóa có thể cập nhật state `O(1)` cho mỗi phần tử và giữ `O(1)` bộ nhớ cho accumulator. Nhưng toàn pipeline có thể tốn nhiều hơn:

- Kết quả trung gian phát sau **mỗi** phần tử, tạo lưu lượng downstream tương đương số phần tử (hoặc N+1 nếu có seed).
- Keyed scan có thể giữ `O(K)` state cho K khóa đang hoạt động, chưa kể trạng thái ghép luồng và bộ đệm.
- Accumulator giữ danh sách toàn bộ phần tử trước đó có thể tăng thành `O(N)` state và chi phí sao chép lặp lại rất lớn.
- Một consumer/sink chậm buộc upstream điều tiết, buffer hữu hạn hoặc có chính sách từ chối/loại bỏ được nghiệp vụ cho phép.
- Việc chia khóa sang nhiều worker có thể tăng throughput tổng, nhưng không xóa được đường phụ thuộc của **cùng một khóa**.

### 14.1. Phát mọi cập nhật hay giảm tần suất?

Không phải ứng dụng nào cũng cần hiển thị mọi prefix cho người dùng. Có thể dùng các phép sau scan như `sample`, `throttle` hoặc windowed snapshot (tùy thư viện) để giới hạn tốc độ hiển thị. Tuy nhiên:

**Lấy mẫu output không đồng nghĩa có thể bỏ input của accumulator.** Nếu bỏ một giao dịch trước khi scan, số dư cuối sẽ sai. Nếu scan xử lý đầy đủ input nhưng chỉ hiển thị một số snapshot, tính đúng của state vẫn có thể được giữ, miễn là downstream nào cần mọi thay đổi không bị bỏ cập nhật trái hợp đồng.

Một giao diện tiến độ thời gian thực có thể chỉ cần bản cập nhật mới nhất sau mỗi 250 ms, còn ledger backend phải xử lý từng giao dịch. Hãy đặt bước lấy mẫu ở **nhánh hiển thị** phù hợp.

### 14.2. Thước đo để phát hiện scan nghẽn

| Metric gợi ý | Ý nghĩa | Ghi chú |
|---|---|---|
| `scan_inputs_total{stage}` | Số input đã nhận | Tránh gắn `accountId` có cardinality cao |
| `scan_outputs_total{stage}` | Số prefix output đã phát | Có thể khác input khi filter/seed |
| `scan_update_seconds{stage}` | Thời gian tính accumulator | So với tổng latency để tìm nút nghẽn |
| `scan_pending_records{stage}` | Backlog đầu vào/đầu ra | Theo dõi giới hạn queue |
| `scan_active_keys{stage}` | Số khóa đang giữ state | Dự báo bộ nhớ |
| `scan_replay_events_total{stage}` | Số event replay/retry | Phân biệt với event mới |
| `scan_errors_total{reason}` | Lỗi accumulator, duplicate, overflow | Reason là tập giá trị có kiểm soát |

Tên metric là đề xuất thiết kế; các API JDK không tự sinh chúng. Khi đo và tracing, có thể gắn `eventId`/`accountId` trong log có kiểm soát, nhưng tránh tạo một time series riêng cho từng định danh.

## 15. Kiểm thử scan theo giá trị, thứ tự và vòng đời

| Kịch bản | Input / tình huống | Kết quả hoặc bất biến |
|---|---|---|
| Tổng đơn giản | Seed 0; `[100,-30,50,-10]` | `[100,70,120,110]` |
| Seed khác 0 | Seed 500; cùng input | `[600,570,620,610]` |
| Nguồn rỗng | Seed 0; `[]` | Output theo quy tắc seed của API đã chọn |
| Một input | Seed 5; `[2]` | Inclusive output `[7]` |
| Giá trị âm | Seed 10; `[-20]` | `[-10]` nếu nghiệp vụ cho phép |
| Zero delta | Seed 10; `[0]` | Có thể phát `10`; filter/suppress do hợp đồng quyết định |
| Overflow | Seed `Long.MAX_VALUE`; `[1]` | Báo lỗi có kiểm soát, không tràn im lặng |
| Hai khóa xen kẽ | A:+10, B:+5, A:-3 | A:10 rồi 7; B:5 |
| Đổi thứ tự | `[+100,-30,+50]` và `[+50,+100,-30]` | Prefix khác, dù tổng cuối bằng nhau |
| Duplicate | Hai lần cùng `eventId` | Xử lý đúng theo chính sách dedup; không nhân đôi side effect |
| Upstream lỗi | Lỗi sau phần tử thứ hai | Không phát thêm output thành công sau terminal error |
| Hủy | Subscriber hủy ở phần tử thứ hai | Cleanup an toàn; không chờ `onComplete` bắt buộc |
| Downstream chậm | Demand tăng từng đơn vị | Không phát vượt demand theo hợp đồng |
| Khởi động lại | Checkpoint state + replay | Prefix và state phục hồi không cộng trùng |
| Window reset | Sang window mới | Seed/state mới theo hợp đồng |
| Late event | Event của window đã đóng | Áp dụng chính sách drop/revise/reopen được công bố |

**Test quan trọng:** so sánh tất cả prefix, không chỉ tổng cuối. Hai pipeline có thể trả tổng cuối giống nhau nhưng phát prefix sai thứ tự, bỏ một prefix, phát seed thừa hoặc nhân đôi kết quả do retry.

Một phép kiểm tra tham chiếu hữu ích là xây `scan` tuần tự thuần (như Java ở mục 6), sau đó so sánh output và metadata của phiên bản Reactive với oracle này cho từng tập input hữu hạn. Cần tách rõ phạm vi test: sự tương đương chỉ đúng nếu có **cùng seed, cùng thứ tự, cùng quy tắc phát output và cùng policy lỗi**.

## 16. Bài tập thực hành

### Bài 1 — Tự tính prefix để hiểu seed

Cho input `[4, -1, 3, -2]`, seed `10`. Hãy viết từng trạng thái; sau đó lập ba phiên bản output: inclusive, exclusive và phát seed trước.

**Đáp án định hướng:**

```text
inclusive             = [14, 13, 16, 14]
exclusive             = [10, 14, 13, 16]
seed + inclusive      = [10, 14, 13, 16, 14]
```

### Bài 2 — Đếm lỗi bằng accumulator kiểu record

Thiết kế `ErrorStats(total, warnings, errors)`. Input là luồng `INFO, WARN, ERROR, WARN`. Viết kết quả scan sau mỗi phần tử và chứng minh accumulator không phụ thuộc vào một biến đếm `static` được chia sẻ.

**Đáp án định hướng:**

```text
INFO  -> (1,0,0)
WARN  -> (2,1,0)
ERROR -> (3,1,1)
WARN  -> (4,2,1)
```

### Bài 3 — Kết hợp keyed scan và xử lý duplicate

Cho các sự kiện theo thứ tự:

```text
(A, tx-1, +100)
(B, tx-2, +40)
(A, tx-3, -30)
(A, tx-3, -30)   <- delivery duplicate
(B, tx-4, -10)
```

Hãy thiết kế một trạng thái theo account và cơ chế dedup, rồi dự đoán mọi output nếu chính sách **bỏ qua eventId đã commit**.

**Đáp án định hướng:** A có các output `100,70`; B có `40,30`. Lần thứ hai `tx-3` không được thay đổi state; tùy hợp đồng có thể không phát output hoặc phát một kết quả `DUPLICATE_IGNORED` cho luồng audit riêng. Trong hệ thống phân tán, bảng ID đã áp dụng và state phải được khôi phục nhất quán, không chỉ lưu trong RAM.

### Bài 4 — Chuyển sang Flow mà không đánh mất hợp đồng

Lấy `FlowRunningScanDemo`, tạo một thiết kế `Publisher<BalanceUpdated>` thực sự. Ghi rõ cách áp dụng:

1. Demand của downstream và cách chuyển demand về upstream.
2. Khi nào accumulator được cập nhật và khi nào output được giữ trong buffer.
3. Hành vi khi buffer hết chỗ.
4. Chuyển `onError`, `onComplete` và `cancel()`.
5. Scope của state nếu có nhiều subscriber hoặc nhiều khóa.

**Tiêu chí đạt:** publisher không phát vượt demand, không mất input đã chấp nhận trái policy, không tiếp tục phát sau terminal, và không rò rỉ state khi một subscriber hủy.

### Bài 5 — Thiết kế restart an toàn

Một scan theo `accountId` đã xử lý `tx-1` và `tx-2`, checkpoint tại offset 10. Worker nhận `tx-3`, cập nhật state rồi chết trước khi commit offset 11. Hãy chỉ ra các trường hợp phục hồi dẫn đến đúng hoặc sai, và thiết kế một giải pháp đảm bảo không cộng `tx-3` hai lần.

**Gợi ý:** phân biệt state đã bền vững với state chỉ có trong RAM, offset đã commit với offset chưa commit, output đã publish với output còn chờ. Chỉ có thể kết luận chính xác khi xác định **ranh giới giao dịch/checkpoint** của framework và sink.

## 17. Checklist khi đưa scan vào pipeline thật

Trước khi hoàn thiện một phép scan, hãy trả lời các câu hỏi sau:

1. **Seed:** state đầu là gì, seed có phát thành một phần tử output không?
2. **Input/output contract:** accumulator có nhận cùng kiểu dữ liệu với state không; output phát trước hay sau cập nhật?
3. **Ordering:** sự kiện đến theo thứ tự nào, có phải bảo toàn thứ tự trên từng khóa, có cơ chế reorder không?
4. **Scope của state:** toàn luồng, mỗi key, mỗi window hay mỗi session? Khi nào reset/expire?
5. **Concurrency:** ai sở hữu state, bao nhiêu firing có thể cập nhật state của cùng khóa, có race không?
6. **Backpressure:** ai kiểm soát demand và buffer; khi downstream chậm thì scan và upstream phản ứng thế nào?
7. **Failure:** overflow, dữ liệu không hợp lệ, lỗi upstream và retry được xử lý như dữ liệu hay terminal error?
8. **Cancellation/completion:** có cleanup đúng khi hủy và flush/complete đúng sau input cuối?
9. **Replay:** state và offset được checkpoint đồng bộ thế nào, output có được ghi idempotent không?
10. **Observability:** có thể đo input, output, backlog, state size, latency, error và duplicate không?

Với dataflow, `scan` cho phép biến **mỗi lần cập nhật state** thành một dữ liệu mới để các nút downstream tiếp tục thực thi. Chìa khóa là xác định chính xác seed, thứ tự, phạm vi state và hợp đồng phát kết quả. Khi những điều đó rõ ràng, cùng một nguyên lý có thể áp dụng từ vòng lặp Java đơn giản, chuỗi `CompletableFuture`, Reactive Streams có backpressure, đến hệ thống nhiều worker xử lý và phục hồi trạng thái theo khóa.
