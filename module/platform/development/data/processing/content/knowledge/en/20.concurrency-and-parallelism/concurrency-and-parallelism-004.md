# Quyền sở hữu dữ liệu và trạng thái giữa các tác vụ

Khi một pipeline đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp trên **nhiều tác vụ chạy đồng thời**, tốc độ có thể cải thiện nhưng tính đúng đắn không còn chỉ phụ thuộc vào từng hàm. Một bản ghi có thể được hai luồng xử lý; hai worker có thể cập nhật cùng một bộ đếm; một task đang ghi kết quả thì task khác đã xóa trạng thái hoặc nhận lại cùng sự kiện. Nếu không xác định **ai sở hữu dữ liệu, ai được quyền thay đổi trạng thái, và khi nào quyền đó được chuyển**, kết quả có thể mất cập nhật, bị nhân đôi hoặc không thể tái lập.

Trong chương **Đồng thời và song song** thuộc module **DATA_PROCESSING**, bài này xây dựng một hợp đồng **data ownership / state ownership** áp dụng cho Java Collections, Stream API, batch, streaming và xử lý phân tán. Nội dung bao gồm vùng dữ liệu được phép chia sẻ, state cục bộ hoặc theo khóa, nguyên tắc *single writer*, thiết kế chuyển giao giữa tác vụ, Java Memory Model, backpressure, checkpoint, rebalance, idempotency và kiểm thử các tình huống cạnh tranh.

> **Nguyên tắc nền tảng:** một đối tượng bất biến có thể được nhiều task cùng đọc; với trạng thái có thể thay đổi, phải có **một cơ chế sở hữu hoặc phối hợp cập nhật được chứng minh đúng**. Chạy song song không đồng nghĩa mọi task được phép tự do đọc–ghi cùng một `HashMap` hay cùng một biến tổng.

## 1. Quyền sở hữu dữ liệu khác quyền sở hữu công việc

Một **tác vụ** (*task*) là đơn vị thực thi: một lời gọi trong thread pool, một partition consumer, một operator instance hoặc một job con. **Dữ liệu** là những bản ghi được truyền giữa các stage. **State** là thông tin tích lũy để xử lý những bản ghi sau, như:

| Tài nguyên | Ví dụ | Có thể chia sẻ đọc? | Ai được phép ghi? |
|---|---|---|---|
| Bản ghi đã chuẩn hóa, bất biến | `PaymentEvent` với khóa, số cent và `Instant` | Nhiều task có thể đọc an toàn nếu được công bố đúng cách | Không sửa tại chỗ |
| Bảng tham chiếu snapshot | `Map<SKU, Price>` bất biến theo version | Có, nếu giá trị bên trong cũng bất biến | Task xây snapshot mới rồi chuyển phiên bản |
| Accumulator theo khách hàng | `count`, `totalCents` | Có thể tạo snapshot để các stage khác đọc | Chủ sở hữu của `CustomerKey` hoặc transaction tương đương |
| State khử gửi lại | `seen(eventId)`, kết quả đã áp dụng | Cần API tra cứu nhất quán | Chủ sở hữu event key hoặc kho idempotency nguyên tử |
| Buffer join | Các bản ghi trái/phải chờ match | Đọc/ghi có điều phối | Owner của join key/window |
| Checkpoint, offset, timer | Mốc xử lý an toàn của partition | Phục vụ quan sát/restore | Coordinator hoặc backend có fencing/CAS |
| Ghi sink | UPSERT kết quả theo key/version | Nhiều client có thể gọi API | Sink phải thực thi thứ tự/điều kiện commit phù hợp |

**Ownership không nhất thiết là một thread vật lý cố định mãi mãi.** Nó là quy tắc: **tại một thời điểm và trong một phạm vi state, ai có quyền tạo ra thay đổi có hiệu lực**. Một keyed state có thể chuyển từ worker A sang B khi rescale; trong quá trình chuyển phải tránh hai owner cùng ghi hoặc worker cũ ghi đè sau khi bàn giao.

### Bốn câu hỏi cho mỗi stage

1. Đơn vị sở hữu là **bản ghi**, **khóa entity**, **cửa sổ**, **partition** hay **toàn job**?
2. State là **immutable**, **thread-confined**, **shared mutable** hay **durable/distributed**?
3. Khi một task giao đầu ra cho task khác, giao **bản sao dữ liệu**, **tham chiếu bất biến** hay **quyền cập nhật state**?
4. Nếu một task crash sau khi ghi output nhưng trước checkpoint, **ai chịu trách nhiệm xử lý lại** và làm sao tránh áp dụng tác động hai lần?

Không trả lời các câu hỏi trên mà chỉ cấu hình `threads=8` hoặc gọi `parallelStream()` thì chưa có thiết kế đồng thời đúng.

## 2. Một lỗi mất cập nhật rất dễ xảy ra

Giả sử một payment có `amountCents=1000` và hai payment khác nhau, mỗi payment làm tăng số sự kiện của cùng khách. Hai task cùng chạy:

```java
import java.util.Map;

// VÍ DỤ SAI: shared HashMap không có phối hợp đọc–ghi.
Map<String, Long> totals = new java.util.HashMap<>();
totals.put("KH01", 0L);

// Task A và Task B cùng thực hiện:
long old = totals.get("KH01"); // cả hai có thể đọc 0
long next = old + 1000L;       // cả hai tính 1000
totals.put("KH01", next);      // cuối cùng chỉ còn 1000, đáng ra 2000
```

Lỗi không chỉ nằm ở `HashMap`: kể cả thay bằng `ConcurrentHashMap`, chuỗi **`get -> tính -> put`** vẫn gồm nhiều thao tác riêng và không tự trở thành phép tăng nguyên tử. Ngoài mất cập nhật, `HashMap` dùng chung không đồng bộ còn tạo **data race**, thiếu bảo đảm nhìn thấy cập nhật và những hành vi nguy hiểm khác khi thao tác đồng thời.

### Interleaving làm sai mà không ném ngoại lệ

```text
Số tiền ban đầu: 0

Task A: read total -> 0
Task B: read total -> 0
Task A: compute 0 + 1000
Task B: compute 0 + 1000
Task A: write total = 1000
Task B: write total = 1000

Kết quả mong đợi: 2000
Kết quả có thể nhận: 1000
```

Ngay cả khi mỗi phép ghi là một giá trị `long` hợp lệ, **bất biến nghiệp vụ** vẫn bị phá vỡ. Lỗi này thường không tái hiện trong test chỉ chạy một thread, và thêm `Thread.sleep` vào test không tạo chứng minh đúng về concurrency.

### Nhiều biến cùng tạo thành một trạng thái

Với một nhóm, ta thường cần đồng thời giữ:

```text
eventCount = 2
totalCents = 2000
lastEventId = "e02"
```

Nếu một task đã tăng `eventCount` nhưng chưa tăng `totalCents`, task khác đọc giữa chừng có thể thấy một tổ hợp chưa nhất quán. Một `AtomicLong` cho count và một `AtomicLong` cho total **không tự** cung cấp snapshot nguyên tử của **cả hai**. Cần một boundary cập nhật/snapshot phù hợp.

## 3. Hợp đồng ownership theo khóa nghiệp vụ

Trong DATA_PROCESSING, nhóm, dedup, join và window thường tự nhiên có **khóa**:

| Công đoạn | Khóa/ownership gợi ý | Bất biến cần bảo vệ |
|---|---|---|
| Tổng theo khách hàng | `(tenantId, customerId)` | Mọi đóng góp của một khách được áp đúng một lần |
| Trạng thái đơn hàng | `(sourceId, orderId)` | Revision cũ không ghi đè revision mới |
| Khử trùng sự kiện | `(sourceId, eventId)` theo phạm vi namespace | Cùng event không tạo hai tác động |
| Cửa sổ doanh thu | `(tenantId, customerId, windowStart, windowEnd)` | Cùng accumulator được cập nhật tuần tự/nhất quán |
| Join chờ theo SKU | `(tenantId, sku, referenceVersion)` | Pending được ghép với đúng phiên bản và không mất bản ghi |
| Checkpoint nguồn | `(sourceId, partition)` | Offset không nhảy qua output chưa xác nhận |

**Khóa sở hữu phải đủ namespace.** Nếu hai tenant đều có `customerId=42`, hash chỉ theo `customerId` có thể vừa gộp sai dữ liệu vừa gây rò rỉ qua một state dùng chung. Tách tenant ở khóa, kiểm quyền truy cập và thống nhất chuẩn hóa giữa các worker.

### Phân vùng theo key (*keyed partitioning*)

Một cách tổ chức:

```text
                       key hash / stable routing
Source -> validate --------------------------------------+
            |                                            |
            +-> owner-0 -> state keys A, D, ...           |
            +-> owner-1 -> state keys B, E, ...           |
            +-> owner-2 -> state keys C, F, ...           |
                         |                               |
                         +--> kết quả immutable ---------+--> sink
```

Các event của **cùng key** được đưa tới cùng một owner; những key độc lập có thể xử lý song song. Mô hình này thường dễ lập luận hơn việc để mọi task cùng sửa một map chung. Tuy nhiên:

- Routing nhất quán chỉ đảm bảo các event **đến cùng owner**, chưa chứng minh chúng đến theo **revision/event-time** mong muốn.
- Một owner có thể chứa nhiều key; **một key nóng** vẫn có thể nghẽn.
- Khi rescale, hash/owner mapping có thể đổi; state phải được di chuyển đúng khóa.
- Nếu một nghiệp vụ sửa **hai key cùng lúc**, single-writer cho từng key **không tự tạo transaction xuyên hai key**.

## 4. Các mô hình sở hữu state thường dùng

| Mô hình | Cách hoạt động | Phù hợp | Giới hạn |
|---|---|---|---|
| **Immutable / copy-on-write** | Mỗi task nhận snapshot và tạo giá trị mới | Parse, normalize, map/filter, snapshot tham chiếu | Copy có chi phí; trạng thái lớn cần cấu trúc chia sẻ hiệu quả |
| **Thread confinement** | State chỉ được truy cập từ một thread | Accumulator cục bộ, worker pipeline | Phải điều phối việc gửi task vào đúng thread |
| **Single-writer / actor** | Một owner xử lý các thông điệp của key theo hàng đợi | Keyed aggregation, dedup, session state | Queue có thể nghẽn; chưa tự có durability |
| **Lock / synchronized** | Nhiều thread dùng state chung nhưng khóa thao tác | Đoạn cập nhật đơn giản trong cùng JVM | Lock contention, deadlock, phạm vi nguyên tử phải đúng |
| **Atomic/CAS per key** | Conditional update theo version/điều kiện | Một state per-key trong `ConcurrentHashMap` hoặc DB | Không tự có atomicity giữa nhiều key/sink |
| **Transactional store** | Kho bền kiểm ACID/conditional writes | Multi-key invariants, output + checkpoint cùng DB | Chi phí transaction, isolation và contention |
| **Partitioned state backend** | Runtime phân phối state theo key, checkpoint, rescale | Streaming phân tán | Phụ thuộc contract framework, sink và source |

Không có mô hình nào luôn tốt nhất. Với bước `map` thuần, chia sẻ immutable event là đủ. Với phép tổng theo `customerId`, một owner/key hoặc reduction cục bộ–merge an toàn thường hợp lý. Với chuyển tiền giữa hai tài khoản có yêu cầu bảo toàn tổng, transaction hoặc giao thức phân tán là cần thiết; hai `ConcurrentHashMap.compute` riêng không đủ.

## 5. Sở hữu dữ liệu: bất biến thật sự và aliasing

Java `record` giúp mô tả dữ liệu có các trường `final`, nhưng **record không tự làm mọi đối tượng được tham chiếu trở thành bất biến sâu**.

Ví dụ nguy hiểm:

```java
record UnsafeEnvelope(String eventId, byte[] payload) {}

byte[] bytes = { 1, 2, 3 };
UnsafeEnvelope e = new UnsafeEnvelope("E01", bytes);
bytes[0] = 99;              // Đối tượng record bị ảnh hưởng gián tiếp.
e.payload()[1] = 88;       // Bên nhận cũng sửa cùng mảng.
```

Tương tự, `List.copyOf(items)` chỉ tạo **danh sách không cho thêm/xóa/thay phần tử**, không tự copy sâu các đối tượng mutable bên trong. Nếu một `Payment` chứa `Map<String,MutableValue>` rồi truyền qua queue giữa task, producer vẫn có thể thay đổi dữ liệu sau khi consumer đọc.

### Java 17: tạo bản ghi an toàn để chia sẻ

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record NormalizedPayment(
    String sourceId,
    String eventId,
    String tenantId,
    String accountId,
    long amountCents,
    Instant eventTime,
    List<String> tags
) {
    NormalizedPayment {
        Objects.requireNonNull(sourceId, "sourceId");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(accountId, "accountId");
        Objects.requireNonNull(eventTime, "eventTime");
        Objects.requireNonNull(tags, "tags");
        if (amountCents < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        // Chỉ an toàn khi các phần tử String là bất biến.
        tags = List.copyOf(tags);
    }
}
```

`String`, `Instant` và `BigDecimal` là các kiểu bất biến phù hợp để chia sẻ nếu giá trị đã được kiểm chứng. Đối với mảng byte, cần copy tại lúc nhận và khi trả về:

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutablePayload {
    private final byte[] content;

    ImmutablePayload(byte[] source) {
        this.content = Objects.requireNonNull(
            source, "source"
        ).clone();
    }

    byte[] copyBytes() {
        return content.clone();
    }

    int size() {
        return content.length;
    }
}
```

Sau khi xây dữ liệu bất biến, mỗi stage nên **tạo bản ghi mới** cho các trường được biến đổi, thay vì sửa object nguồn mà một task khác có thể đang đọc. Với payload lớn, copy có chi phí: có thể dùng buffer read-only/reference counting/ownership transfer được quản lý chặt, nhưng phải chứng minh bên gửi không còn sửa và bên nhận không bị dùng khi tài nguyên đã giải phóng.

## 6. Java Memory Model: an toàn nhìn thấy không đồng nghĩa nguyên tử

Trong một JVM, **Java Memory Model (JMM)** mô tả cách các thao tác đọc/ghi từ nhiều thread được quan sát. Khi không có quan hệ đồng bộ phù hợp, thread B không được bảo đảm thấy cập nhật của thread A theo thứ tự bạn mong đợi.

Các cơ chế thường dùng:

- `final` hỗ trợ xây giá trị bất biến và cách công bố an toàn theo quy tắc JMM, nhưng không đóng băng phần tử mutable được tham chiếu.
- `volatile` cho các biến đọc/ghi đơn lẻ bảo đảm visibility và một số thứ tự, **không** biến `count++` thành phép tăng nguyên tử.
- `synchronized` và `Lock` có thể bảo vệ một nhóm thao tác trong cùng critical section.
- `AtomicLong`, `AtomicReference`, CAS giúp thao tác nguyên tử trên một ô/điều kiện, không mặc nhiên bảo vệ bất biến nhiều đối tượng.
- Hàng đợi đồng thời và `ExecutorService` cung cấp cơ chế chuyển giao/công bố dữ liệu giữa thread; vẫn phải tránh producer sửa payload sau khi gửi.
- `Future.get()` hoặc cơ chế hoàn tất tương thích giúp caller chờ task thực hiện xong; **đợi hoàn tất** không chứng minh sink bên ngoài đã commit bền.

### `volatile` không sửa được lost update

```java
class WrongCounter {
    volatile long count;

    void increment() {
        count++; // Đọc -> cộng -> ghi; không nguyên tử.
    }
}
```

Nếu chỉ cần một counter không liên quan tới các trường khác, `AtomicLong.incrementAndGet()` có thể phù hợp. Nếu cần cập nhật **count và amount cùng lúc**, hãy dùng một trạng thái bất biến thay thế bằng CAS, critical section, hoặc single-owner.

**Đặc biệt trong pipeline:** việc một task thấy dữ liệu `amount` mới nhất không có nghĩa tác động output tương ứng đã ghi tới sink. Tính nhất quán bộ nhớ và tính bền vững giao dịch là hai vấn đề khác nhau.

## 7. Stream API: song song hóa phép biến đổi thuần

Một công đoạn `map/filter` không có side effect thường dễ song song hóa nhất:

```java
import java.util.List;

List<NormalizedPayment> source = List.of(/* immutable events */);

List<NormalizedPayment> eligible = source.parallelStream()
    .filter(p -> p.amountCents() > 0)
    .map(p -> new NormalizedPayment(
        p.sourceId(), p.eventId(),
        p.tenantId(), p.accountId(),
        p.amountCents(), p.eventTime(), p.tags()
    ))
    .toList();
```

Hàm `filter` và `map` trên chỉ đọc input và tạo output; không sửa map/counter dùng chung. Dù vậy, không nên mặc định `parallelStream` nhanh hơn: tạo task, chia nguồn, kết hợp kết quả, truy cập bộ nhớ và contention có thể tốn hơn công việc xử lý một phần tử.

### Sai: side effect trong `forEach`

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Long> totals = new HashMap<>();

// SAI khi chạy đồng thời trên map thường:
source.parallelStream().forEach(p -> {
    long old = totals.getOrDefault(p.accountId(), 0L);
    totals.put(p.accountId(), old + p.amountCents());
});
```

Đây vừa có race của `HashMap` vừa có lost update. Đổi `forEach` thành `forEachOrdered` có thể hạn chế thực thi song song ở một phần pipeline nhưng **không phải thiết kế ownership rõ ràng**, và thường làm mất lợi ích song song.

### Đúng hơn: reduction bằng collector có combiner

```java
import java.util.Map;
import java.util.stream.Collectors;

record PaymentGroup(String tenantId, String accountId) {}

Map<PaymentGroup, Long> byAccount =
    source.parallelStream().collect(
        Collectors.toMap(
            p -> new PaymentGroup(p.tenantId(), p.accountId()),
            NormalizedPayment::amountCents,
            Math::addExact
        )
    );
```

Collector được dùng theo hợp đồng `Stream.collect` để tích lũy/ghép kết quả phần việc; không có việc nhiều thread tự sửa một `HashMap` bên ngoài luồng. Với `long`, `Math.addExact` giúp phát hiện overflow thay vì lặng lẽ quay vòng. Kết quả có thể có thứ tự duyệt map khác nhau; nếu cần output có thứ tự ổn định, sort theo khóa sau khi tổng hợp.

**Tiền điều kiện quan trọng:** nguồn đã được chuẩn hóa, lọc và **khử replay đúng theo event identity** nếu mỗi event chỉ được tính một lần. Collector `toMap` ở trên **không tự dedup** các event trùng. Nếu hai payment hợp lệ khác event ID cùng account, chúng phải đều đóng góp; nếu một event được giao hai lần, nó phải được chống trùng ở đúng phạm vi.

## 8. Tính kết hợp, giao hoán và thứ tự reduction

Khi chia một phép tổng hợp thành nhiều task rồi merge, phép gộp phải có tính chất phù hợp:

| Phép toán | Có thể chia rồi merge? | Lưu ý |
|---|---|---|
| `COUNT` số nguyên | Có nếu các partition không đếm trùng | Cần chống replay, kiểm overflow |
| `SUM` cents nguyên | Có nếu đủ miền và các phần tử được tính đúng một lần | `Math.addExact` phát hiện tràn |
| `MIN/MAX` trên giá trị hợp lệ | Có | Chính sách `null`, NaN, tie-break cần rõ |
| Trung bình cộng | Gộp **(sum,count)** rồi mới chia | Không lấy trung bình các trung bình không trọng số |
| Exact distinct | Gộp các tập identity hoặc cơ chế exact tương đương | Chỉ cộng distinct count của partition là sai khi có key trùng |
| Top-K | Có thể merge các candidate nếu thuật toán đúng | Phải xét tie-break và dữ liệu cập nhật |
| Median/percentile exact | Thường không gộp từ một số scalar nhỏ tùy ý | Cần dữ liệu đủ, thuật toán chuyên dụng hoặc chấp nhận xấp xỉ |
| Cập nhật `SET` rồi `MULTIPLY` | **Không** tùy ý đổi thứ tự | Phải giữ thứ tự revision/transition |

**Phép cộng số thực** có sai số làm tròn: `(a+b)+c` có thể khác `a+(b+c)` với `double`. Vì vậy cùng dữ liệu chạy với số thread khác nhau có thể cho các chữ số cuối khác nhau. Với số đếm/tiền cần chính xác, dùng cent nguyên, `BigInteger`/`BigDecimal` hoặc cơ chế phù hợp; với đo đạc `double`, xác định sai số và thuật toán ổn định nếu cần.

### Local aggregation và merge

```text
Task A -> {KH01: 1000, KH02: 2000}
Task B -> {KH01: 3000, KH03: 4000}
                     |
                     v
          merge theo CÙNG khóa:
          {KH01: 4000, KH02: 2000, KH03: 4000}
```

Khi merge, cần xác định **owner của output cuối**, đảm bảo không có hai task cùng publish một nhóm như hai kết quả độc lập. Partial aggregates của các chunk có thể được ghi bền và merge, nhưng phải có khóa partial stable; nếu replay một chunk và cộng partial của nó hai lần, kết quả vẫn sai dù phép cộng có tính kết hợp.

## 9. Java 17: một chủ sở hữu state cho mỗi shard

Ví dụ hoàn chỉnh dưới đây mô phỏng **dữ liệu thanh toán append-only**, mỗi event chỉ thuộc **một tài khoản**. Ta phân công event theo `AccountKey(tenantId,accountId)` tới một trong nhiều **executor đơn luồng**. Mỗi executor sở hữu một `ShardState` riêng; các task của cùng account được **xử lý tuần tự** trên cùng executor. Các account thuộc shard khác có thể chạy song song.

Ví dụ có:

- **Immutable input/output records**, không trả reference tới `Map` mutable nội bộ.
- **Bộ đếm count và tổng cents** với `Math.addExact`.
- **Dấu event đã áp dụng** theo `(sourceId,eventId)` **trong phạm vi account**, kiểm replay và xung đột amount.
- **Queue có giới hạn** cho mỗi owner; khi đầy, từ chối rõ ràng.
- `CompletableFuture` báo kết quả tính toán cho caller; **không cam kết sink output bền**.

Đây là **mẫu JVM đơn tiến trình phục vụ giải thích ownership**, không phải một distributed exactly-once engine.

### 9.1. Một ví dụ có thể biên dịch với Java 17

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

record AccountKey(String tenantId, String accountId) {}
record EventKey(String sourceId, String eventId) {}

record Payment(
    String tenantId,
    String accountId,
    String sourceId,
    String eventId,
    long amountCents
) {
    AccountKey key() {
        return new AccountKey(tenantId, accountId);
    }
}

record AccountTotals(long eventCount, long totalCents) {}
record ApplyOutcome(
    boolean appliedNow,
    AccountKey key,
    AccountTotals totals
) {}

public final class KeyedOwnershipExample {
    // Chỉ có owner thread được dùng ShardState tương ứng.
    private static final class ShardState {
        private final Map<AccountKey, AccountTotals> accounts =
            new HashMap<>();
        private final Map<AccountKey, Map<EventKey, Long>> seen =
            new HashMap<>();

        ApplyOutcome apply(Payment p) {
            AccountKey key = p.key();
            EventKey eventKey = new EventKey(
                p.sourceId(), p.eventId()
            );
            Map<EventKey, Long> known = seen.get(key);
            Long oldAmount = known == null
                ? null : known.get(eventKey);

            AccountTotals current = accounts.getOrDefault(
                key, new AccountTotals(0L, 0L)
            );
            if (oldAmount != null) {
                if (oldAmount.longValue() != p.amountCents()) {
                    throw new IllegalStateException(
                        "Same event identity with conflicting amount"
                    );
                }
                return new ApplyOutcome(false, key, current);
            }

            // Tính cả hai trường TRƯỚC khi sửa state.
            AccountTotals next = new AccountTotals(
                Math.addExact(current.eventCount(), 1L),
                Math.addExact(current.totalCents(), p.amountCents())
            );

            if (known == null) {
                known = new HashMap<>();
                seen.put(key, known);
            }
            known.put(eventKey, p.amountCents());
            accounts.put(key, next);
            return new ApplyOutcome(true, key, next);
        }
    }

    private final ThreadPoolExecutor[] owners;
    private final ShardState[] shards;

    public KeyedOwnershipExample(
            int ownerCount, int maxQueuedPerOwner) {
        if (ownerCount <= 0 || maxQueuedPerOwner <= 0) {
            throw new IllegalArgumentException("Positive limits required");
        }
        owners = new ThreadPoolExecutor[ownerCount];
        shards = new ShardState[ownerCount];
        for (int i = 0; i < ownerCount; i++) {
            shards[i] = new ShardState();
            owners[i] = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxQueuedPerOwner),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }
    }

    private static void validate(Payment p) {
        if (p == null || p.tenantId() == null
                || p.tenantId().isBlank()
                || p.accountId() == null
                || p.accountId().isBlank()
                || p.sourceId() == null
                || p.sourceId().isBlank()
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    public CompletableFuture<ApplyOutcome> submit(Payment p) {
        validate(p);
        int shardId = Math.floorMod(
            p.key().hashCode(), owners.length
        );
        CompletableFuture<ApplyOutcome> result =
            new CompletableFuture<>();
        try {
            owners[shardId].execute(() -> {
                try {
                    result.complete(shards[shardId].apply(p));
                } catch (RuntimeException error) {
                    result.completeExceptionally(error);
                }
            });
        } catch (RejectedExecutionException fullOrClosed) {
            // Chưa nhận event. Caller phải retry/điều tiết.
            result.completeExceptionally(fullOrClosed);
        }
        return result;
    }

    public void shutdown() {
        for (ThreadPoolExecutor owner : owners) {
            owner.shutdown();
        }
    }

    public static void main(String[] args) {
        KeyedOwnershipExample pipeline =
            new KeyedOwnershipExample(2, 128);
        try {
            var a = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e1", 1000L)
            );
            var b = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e2", 2000L)
            );
            var replay = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e2", 2000L)
            );

            if (!a.join().appliedNow()
                    || !b.join().appliedNow()
                    || replay.join().appliedNow()
                    || replay.join().totals().eventCount() != 2
                    || replay.join().totals().totalCents() != 3000L) {
                throw new AssertionError("Ownership/dedup failed");
            }
        } finally {
            pipeline.shutdown();
        }
    }
}
```

### 9.2. Vì sao owner đơn luồng giúp logic dễ chứng minh?

- Các lời gọi `apply` của **cùng shard** chạy tuần tự; `HashMap` nội bộ không bị nhiều owner thread sửa đồng thời.
- Routing tính từ **cùng `AccountKey`**, nên mọi event của một account đi tới cùng shard trong một run với số owner cố định.
- Dữ liệu trả về là `ApplyOutcome` và `AccountTotals` **bất biến**, không để consumer lấy `Map` rồi sửa.
- `Math.addExact` làm lỗi tràn số rõ ràng **trước khi cập nhật count/total**.
- Queue `ArrayBlockingQueue` hữu hạn và `AbortPolicy` từ chối nếu quá tải. **Không dùng `CallerRunsPolicy`** cho mẫu single-owner: để producer bất chợt thực thi `apply` trên thread gọi có thể phá vỡ quyền sở hữu một thread.
- Caller chỉ nhận `CompletableFuture` hoàn tất sau khi operator tính xong. Nếu queue từ chối, future hoàn tất lỗi và event **chưa được nhận**, caller phải giữ quyền sở hữu dữ liệu đầu vào để retry/ghi log bền hoặc fail an toàn.

### 9.3. Những bảo đảm ví dụ **không** cung cấp

1. `HashMap`/`seen` chỉ nằm trong RAM; restart làm mất state, replay có thể được áp lại. Cần checkpoint/durable idempotency nếu yêu cầu.
2. Queue chỉ giới hạn **số tác vụ chờ**, không bao gồm task đang chạy, kích thước payload/bytes hay kết quả in-flight.
3. Số shard cố định trong run; thay `ownerCount` khiến routing thay đổi. Dùng `hashCode` của record làm route demo, **không dùng trực tiếp làm giao thức partition bền qua mọi JVM, phiên bản hay lần rescale** nếu chưa cam kết thuật toán hash/version.
4. Mã không xử lý cập nhật/DELETE, order revision, event-time window hay việc hai sự kiện độc lập cùng event ID nhưng thuộc **hai account**. Hợp đồng ví dụ xác định identity theo `(tenantId,accountId,sourceId,eventId)`.
5. `CompletableFuture.join()` báo task đã xong **trong RAM**, không phải output đã commit và không có checkpoint/offset.
6. Tác vụ gửi cùng key từ **hai producer đồng thời** được tuần tự hóa theo thứ tự vào executor, nhưng đó **không nhất thiết** là thứ tự commit, revision hay event-time ở nguồn.
7. Việc ghi hai map `seen` và `accounts` chưa phải transaction crash-safe. Các lỗi nghiêm trọng như hết bộ nhớ hoặc tiến trình chết giữa các cập nhật không được xử lý; production cần state backend có checkpoint/transaction và đường khôi phục đúng.
8. Không có cơ chế dọn `seen`; trong streaming vô hạn, state sẽ tăng vô hạn nếu không có TTL/durable idempotency policy.

## 10. Handoff: khi nào quyền sở hữu được chuyển?

Một pipeline thường có nhiều stage:

```text
Source reader
     |
     | handoff immutable event + provenance
     v
Validation / normalization (stateless workers)
     |
     | handoff canonical event
     v
Partition by key
     |
     | transfer responsibility: queue admission
     v
Keyed state owner
     |
     | immutable result / changelog entry
     v
Sink writer + durable acknowledgment
     |
     | confirmation
     v
Checkpoint/progress coordinator
```

**Chuyển một reference trong RAM không đồng nghĩa chuyển trách nhiệm bền vững.** Sau khi nguồn gửi event vào queue RAM, nếu worker crash thì queue mất; nếu nguồn đã ack/delete event mà không có cơ chế replay, dữ liệu bị mất.

Hợp đồng handoff nên định nghĩa:

| Ranh giới | Người gửi cam kết | Người nhận cam kết |
|---|---|---|
| Reader → validator | Event có source position và ID, có thể đọc lại | Phân loại hợp lệ/không hợp lệ |
| Validator → keyed owner | Event chuẩn hóa bất biến; khóa đầy đủ | Nhận theo admission/backpressure, không double-apply |
| Keyed owner → sink | Output có result key/version và provenance | Ghi idempotent/transactional, trả receipt theo contract |
| Sink → checkpoint | Receipt chỉ chứng minh phần đã commit | Chỉ nâng frontier của phần đầu vào an toàn |

### Quyền cập nhật và quyền đọc không giống nhau

Một task làm dashboard có thể cần đọc tổng theo khách. Đừng cho task ấy giữ reference đến `ShardState.accounts`. Thay vào đó owner trả `AccountTotals` bất biến hoặc một snapshot có version. Với yêu cầu đọc nhất quán giữa nhiều account, cần một **snapshot barrier/transaction**; hai lời gọi lấy snapshot lần lượt từ hai owner có thể phản ánh hai mốc khác nhau.

## 11. `ConcurrentHashMap`, `compute` và giới hạn atomicity

Khi một state cần dùng chung trong JVM, `ConcurrentHashMap` có thể hỗ trợ thao tác cập nhật nguyên tử **theo một key**:

```java
import java.util.concurrent.ConcurrentHashMap;

record Counts(long events, long cents) {}

final class ConcurrentAccountCounters {
    private final ConcurrentHashMap<String, Counts> counters =
        new ConcurrentHashMap<>();

    void accept(String accountId, long amountCents) {
        if (accountId == null || accountId.isBlank()
                || amountCents < 0) {
            throw new IllegalArgumentException("Invalid input");
        }
        counters.compute(accountId, (key, previous) -> {
            Counts old = previous == null
                ? new Counts(0L, 0L) : previous;
            return new Counts(
                Math.addExact(old.events(), 1L),
                Math.addExact(old.cents(), amountCents)
            );
        });
    }
}
```

Trong phạm vi **một account key**, callback `compute` được phối hợp để thay giá trị atomically theo hợp đồng của `ConcurrentHashMap`. Tuy nhiên:

- Đoạn code **chưa dedup eventId**: gọi lại cùng event sẽ cộng hai lần.
- Callback không nên thực hiện I/O/blocking lâu hoặc tác động sink bên ngoài; khi logic giữ lock/serialization trên bin/key, có thể gây contention và nguy cơ lỗi.
- `compute` cho key A và `compute` cho key B **không tạo transaction chung**.
- Đọc toàn bộ `entrySet()` trong khi các thread ghi có thể thấy một **bức tranh không đại diện cho cùng một thời điểm**.
- Một `ConcurrentHashMap<String,Long>` dùng `get` rồi `put` vẫn có lost update. **Phải chọn đúng thao tác atomic**.

### `LongAdder` không phải đáp án cho mọi metric

`LongAdder` hữu ích cho các counter cập nhật đồng thời với contention cao, nhưng `sum()` khi các thread đang cập nhật không phải snapshot nguyên tử của mọi thay đổi đang diễn ra; cũng không đảm bảo bất biến count và total nhất quán với nhau. Dùng nó cho **metric vận hành** thường phù hợp hơn cho một tài khoản thanh toán cần transaction, idempotency và audit chặt.

## 12. Bất biến xuyên nhiều key: khóa cục bộ chưa đủ

Giả sử chuyển 500 cent từ tài khoản A sang B:

```text
Trước: A=1000, B=2000
Sau:   A=500,  B=2500
Bất biến: A+B = 3000
```

Nếu A thuộc owner-0, B thuộc owner-1:

```text
Owner-0: A -= 500   (thành công)
        --- CRASH ---
Owner-1: B += 500   (chưa chạy)
```

Mỗi owner tự cập nhật đúng account của mình nhưng **toàn giao dịch** vẫn sai. Các cách giải phụ thuộc yêu cầu:

1. **Database transaction** bao trùm cả hai account với isolation thích hợp.
2. **Ledger bất biến** có transaction ID; xây các projection có idempotency, đối soát debit/credit và cơ chế bù trừ rõ ràng.
3. **Saga/điều phối** cho các hệ phân tán không có transaction chung; phải chấp nhận và quản lý các trạng thái trung gian/compensation.
4. **Co-location** những key phải thay đổi nguyên tử về cùng một phạm vi transaction, nếu bài toán cho phép và chứng minh được.

Đây là lý do cần định nghĩa **ranh giới bất biến** trước khi chọn partition key. Không nên tuyên bố “mỗi account có một owner” là đủ cho nghiệp vụ nhiều account.

## 13. Batch: chia việc rồi merge theo hợp đồng

Trong batch hữu hạn, có thể chia nguồn theo file/chunk cho nhiều task độc lập:

```text
Snapshot bất biến
    |
    +--> Chunk 0 -> transform, validate -> partial aggregates
    +--> Chunk 1 -> transform, validate -> partial aggregates
    +--> Chunk 2 -> transform, validate -> partial aggregates
                                      |
                                      v
                           deterministic merge by key
                                      |
                                      v
                          verify and publish final output
```

Để an toàn:

- **Nguồn phải chốt snapshot/cutoff** và mỗi chunk có range/key rõ; worker không được tự hiểu một file đang thay đổi như snapshot cố định.
- **Mỗi task sở hữu output tạm của chính chunk**; không cùng sửa một file kết quả chưa có giao thức đồng bộ.
- **Partial result có khóa ổn định** `(runId,chunkId,groupKey)` để replay chunk không append tác động lần hai.
- **Merge theo khóa và phép gộp đúng**: COUNT/SUM với cùng đơn vị; average bằng tổng và số lượng; distinct bằng identity, không cộng distinct count không có điều kiện.
- **Chỉ publish kết quả toàn job** khi các chunk cần thiết đã xác nhận, rejected branch được đối soát và lỗi đã xử lý theo contract.
- Nếu chunk finish không theo thứ tự, **checkpoint chỉ tiến qua khoảng liên tục đã xác nhận** hoặc ghi marker độc lập per-chunk, không lấy offset lớn nhất và bỏ qua chunk còn thiếu.

### Tránh aliasing giữa chunk

Nếu `List.subList` tạo view trên một `ArrayList` mutable, một thread sửa list gốc khi thread khác đang đọc chunk có thể gây dữ liệu không nhất quán. Hãy đóng băng nguồn, dùng snapshot bất biến hoặc copy phù hợp. Tránh dùng `Stream` trên một Collection bị sửa đồng thời nếu API không có hợp đồng concurrency rõ.

## 14. Streaming: keyed state, window và join ownership

Streaming có thêm vấn đề **thời gian và vòng đời state**:

| State | Owner nên được xác định theo | Phải kiểm thêm |
|---|---|---|
| Window sum | `(tenant,key,windowStart,windowEnd)` | Event-time, watermark, allowed lateness, update/retraction |
| Seen event set | Namespace event identity | Retention replay, consistency giữa state và sink |
| Entity revision | `(sourceId,entityId)` | Full after-image vs delta/patch, tombstone/version fence |
| Stream join buffers | Join key và cửa sổ/thời gian | Hai phía gặp cùng owner, match multiplicity, thời hạn cleanup |
| Session state | Key phiên và session boundaries | Event muộn có thể nối hai session |

**Route theo key không đồng nghĩa order theo event-time.** Owner có thể nhận event 10:06 rồi event 10:03. Với phép cộng append-only đã dedup, thứ tự đến có thể không đổi tổng cuối; nhưng với window, thời điểm nhận so với **watermark** quyết định event có còn hạn hay không. Với changelog revision, phải so revision/log position đáng tin; không lấy “event đến cuối” làm bản mới nhất.

### State window và chuyển quyền sở hữu

Nếu operator phát INITIAL ở watermark `10:05` nhưng cho phép late updates đến `10:07`, owner của window phải giữ accumulator để áp event muộn. Khi rescale, timer, watermark-relevant state và emission version cần đi cùng accumulator. Nếu worker B nhận key sau khi A đã emit nhưng chưa chuyển state, B có thể tính lại từ 0 hoặc phát thêm INITIAL, dẫn đến tổng sai.

### Join hai luồng

Với join một order và payment theo `orderId`, cả hai phía phải gặp cùng join owner hoặc một backend có lookup/transaction tương thích. Nếu order đến sau payment, pending payment không được xóa trước hạn match theo event-time. Nếu join là N:M, số cặp đầu ra còn phụ thuộc `L(k)×R(k)`; single-owner chỉ giúp tránh race, **không** sửa sai cardinality.

## 15. Phân tán: lease, epoch và fencing khi đổi owner

Trong một JVM, một `ThreadPoolExecutor` có thể quản lý một shard. Trong cluster, quyền sở hữu key/partition cần có **giao thức chuyển giao**:

```text
Epoch 7: worker A sở hữu partition P
  -> A checkpoint state + offset
  -> coordinator cấp lại partition P
Epoch 8: worker B restore state + offset, trở thành owner

Worker A có thể vẫn sống nhưng bị cách mạng/chậm mạng.
Nếu A ghi sink sau khi B đã nhận epoch 8 -> stale write.
```

Một **fencing token** (*epoch/generation*) tăng mỗi lần cấp quyền mới giúp sink/state store từ chối các thao tác từ owner cũ:

```text
conditionalWrite(
    partition=P,
    ownerEpoch=8,
    outputKey=(P,windowId),
    resultVersion=12
)

Sink chỉ chấp nhận nếu epoch/version hợp lệ
theo hợp đồng bền đã lưu.
```

**Lease expiration** một mình không đủ nếu worker cũ tạm dừng lâu rồi thức dậy, vẫn tin mình là owner. Worker cũ phải bị **fence tại nơi ghi có hiệu lực**, không chỉ qua biến `isLeader` nằm trong RAM của nó.

### Rescale và nhất quán partition

- Cần thuật toán routing/key-group ổn định, được versioning; `hashCode() % workerCount` là demo, không phải giao thức restore lâu dài không đổi.
- Tại thời điểm bàn giao, state của một key phải đi tới đúng owner mới, cùng tiến độ nguồn, dedup markers, window timers và version.
- Nếu nguồn là nhiều partition độc lập, không tự giả định thứ tự toàn cục; checkpoint có thể là **vector offsets**.
- Thay đổi normalized key có thể đổi partition owner và làm mất state cũ nếu không migration.
- Snapshot tham chiếu broadcast cần cùng version giữa worker để join và enrichment nhất quán.

### Hot key và công bằng tài nguyên

Một account cực nóng có thể làm một owner chậm trong khi các owner khác rảnh. Tăng worker count không tự giúp nếu key vẫn được route vào một owner. Có thể cần:

- Phân chia bài toán theo subkey với phép gộp **có tính kết hợp**, rồi merge chính xác.
- Kiểm quota per-key, per-tenant, bytes và backlog; áp backpressure upstream.
- Dùng local pre-aggregation nếu mỗi event chỉ phải đóng góp một lần và phép toán merge hợp lệ.
- Tránh phân mảnh state khi có invariant cần **thứ tự hoặc transaction theo entity**.

Một khoản chuyển tiền hoặc sequence patch không được chia tùy tiện cho nhiều owner chỉ để tăng throughput.

## 16. Ack, retry, checkpoint và quyền sở hữu khi có lỗi

**Quyền thực thi** và **quyền công bố kết quả bền vững** phải được thiết kế cùng nhau. Một task có thể:

```text
1. Nhận event E
2. Cập nhật keyed state
3. Phát output R
4. Sink commit R
5. Lưu checkpoint/offset
```

Nếu crash ở giữa (4) và (5), nguồn phát lại E. Nếu state/checkpoint cũng restore về trước E, E có thể được xử lý lại. Do đó:

- Giữ **stable eventId / resultKey / output version**.
- Sử dụng sink **idempotent/transactional** hoặc giao thức checkpoint có tích hợp sink.
- Phân biệt `Task completed` với `Sink durably acknowledged`.
- **Không ack nguồn chỉ vì event đã vào queue RAM** hoặc future của phép tính đã completed.
- Khi sink commit outcome không rõ vì timeout, retry theo khóa idempotency hoặc truy vấn trạng thái commit; không đoán “chưa ghi”.
- Checkpoint chỉ tiến qua những dữ liệu mà kết quả hoặc nhánh reject bắt buộc đã được xác nhận an toàn.

### Lỗi và trách nhiệm còn lại

| Điểm lỗi | Owner/nguồn cần làm gì? | Điều không được làm |
|---|---|---|
| Queue đầy | Giữ event để retry, backpressure hoặc fail rõ | Bỏ event rồi ack |
| Task bị từ chối | Không coi event đã nhận vào keyed state | Tự tăng offset |
| State overflow | Phát lỗi và không commit update dở | Ép `long` về giá trị sai |
| Worker crash | Restore state/offset phù hợp, replay | Bắt đầu với map rỗng và coi mọi replay là mới |
| Sink timeout | Retry idempotent/tra commit marker | Append lại tác động không có khóa |
| Coordinator cấp owner mới | Fence owner cũ ở sink/backend | Tin rằng owner cũ sẽ tự ngừng ngay |
| Late event sau cleanup | Theo policy late/correction/backfill | Tạo cửa sổ cũ từ 0 rồi append một tổng mới |

**Exactly-once end-to-end** là tuyên bố về một phạm vi nguồn–state–sink đã được xác minh, không phải thuộc tính mặc định của `synchronized`, `ConcurrentHashMap`, `CompletableFuture` hay một framework chỉ vì nó có checkpoint.

## 17. Backpressure và giới hạn tác vụ đang chạy

Chia sẻ state an toàn nhưng queue vô hạn vẫn có thể làm JVM hết RAM. Mỗi owner cần:

| Hạn mức | Ví dụ | Điều bảo vệ |
|---|---|---|
| `maxQueuedPerOwner` | 128 task chờ | Giảm nguy cơ queue phình |
| `maxInFlightOutputs` | 256 kết quả chờ ack sink | Không đẩy sink quá tải |
| `maxQueuedBytes` | 64 MiB payload | Chặn một ít phần tử rất lớn |
| `maxStateKeys` | 200.000 keyed states/worker | Bảo vệ state backend |
| `maxPendingJoinPerKey` | 1.000 bản ghi chờ | Không để một key chiếm toàn bộ buffer |
| `stateRetention` | Theo window/watermark hoặc replay SLA | Dọn đúng hạn, không giữ vô hạn |
| `taskTimeout` / `maxRetryAge` | Theo SLA và loại lỗi | Chặn retry chờ vô hạn |

Trong ví dụ `ThreadPoolExecutor`, `AbortPolicy` ném `RejectedExecutionException` khi queue đầy hoặc executor đã dừng. Caller nhận future lỗi, nhưng nguồn vẫn phải biết **event nào chưa được nhận**. **Không** bắt mọi exception rồi trả `SUCCESS` hoặc lưu checkpoint; điều đó phá tính đầy đủ của dữ liệu.

**Bộ đếm queue-depth** không phản ánh số task đang chạy; **byte quota** không thể suy từ count nếu payload có kích thước thay đổi. Khi dùng async sink, mỗi result cần biết ai đang sở hữu trách nhiệm retry cho đến lúc có ack bền.

## 18. Đối soát và giám sát quyền sở hữu

Một số metric nên được thiết kế theo **worker/shard/partition/contract version**, không dùng từng eventId làm label:

| Metric | Cách dùng |
|---|---|
| `keyed_owner_assignments` / `owner_epoch` | Truy vết giao quyền, phát hiện nhiều owner |
| `keys_per_shard` | Phân bố state giữa các owner |
| `hot_key_processing_lag` | Phát hiện key nghẽn |
| `queue_depth` / `queued_bytes` | Backpressure và ngân sách bộ đệm |
| `inflight_count` / `sink_ack_lag` | Phần đã tính nhưng chưa ghi bền |
| `state_entries` / `state_bytes` | Dung lượng và TTL/cleanup |
| `duplicate_attempts` / `identity_conflicts` | Replay và xung đột ID |
| `revision_stale_count` | Sai thứ tự của change |
| `fenced_stale_writes` | Owner cũ cố ghi sau khi bị thu hồi quyền |
| `checkpoint_duration` / `restore_failures` | Khả năng phục hồi |
| `repartitioned_keys` | Quy mô state migration |
| `reconciliation_mismatches` | So kết quả với batch đã chốt |

### Kiểm bất biến theo grain

Với mô hình thanh toán append-only của ví dụ Java:

```text
acceptedUniqueEventCount =
    tổng eventCount của những account trong cùng snapshot

acceptedUniqueAmountCents =
    tổng totalCents của những account trong cùng snapshot

deliveryAttempts =
    acceptedAttempts + replayAttempts + invalidAttempts
    + rejectedBeforeAdmissionAttempts + conflictAttempts
    (khi các nhánh rời nhau, cùng cutoff)
```

Nếu một event có thể chuyển account hoặc cập nhật amount, không thể dùng mô hình chỉ cộng append-only như trên; cần rút contribution cũ và thêm contribution mới một cách nguyên tử. Các phép đối soát cũng phải phân biệt **delivery attempts** với **unique business events**.

Với nhiều worker, đọc từng owner ở các thời điểm khác nhau không tạo một **snapshot nhất quán toàn job**. Nên dùng checkpoint barrier/version/cutoff đã chốt hoặc cơ chế snapshot ở backend khi so với bản tính lại.

## 19. Ma trận kiểm thử concurrency và ownership

Một bài kiểm thử đơn luồng đạt không có nghĩa pipeline song song an toàn. Cần kiểm theo **thứ tự tác vụ, chuyển quyền, crash và tải cao**.

| Trường hợp | Cách kích hoạt | Kỳ vọng |
|---|---|---|
| Hai event cùng key | Hai producer gửi đồng thời | Không mất cập nhật; count và amount đúng |
| Hai key khác nhau | Gửi vào nhiều shard | Có thể xử lý song song; không trộn state |
| Tenant trùng account ID | `T1/KH01` và `T2/KH01` | Không gộp nhầm, không rò dữ liệu |
| Replay cùng event | Gửi lại cùng identity và payload | Không cộng lần hai |
| Cùng ID khác payload | Cùng identity, amount khác | Báo `CONFLICT`, không chọn bản đến sau |
| Shared mutable array | Producer sửa payload sau handoff | Bị chặn bằng immutable copy/hợp đồng ownership |
| Race lost update | Thay `get-put` trên map chung bằng nhiều thread | Test/phân tích phải chỉ ra nguy cơ và giải đúng |
| Atomic một key | Dùng `compute` trên cùng key | Không lost update ở key, nhưng kiểm dedup riêng |
| Multi-key invariant | Chuyển tiền A→B giữa hai owner | Transaction/compensation bảo toàn tổng |
| Queue đầy | Đẩy nhiều event hơn capacity | Rejected rõ, input còn quyền retry |
| Executor shutdown | Gửi event sau khi dừng | Thất bại có kiểm soát, không ack sai |
| Task overflow | Tổng `long` vượt miền | Không ghi state sai |
| Hot key | Phần lớn event đi một key | Thấy lag/quota, không bỏ dữ liệu |
| Same key out of order | Revision 3 trước revision 2 | Owner tuần tự nhưng version guard mới quyết định đúng |
| Late event/window | Event-time cũ sau watermark | Xử lý theo allowed lateness/correction |
| Join hai nguồn | Hai phía nhận lệch thời điểm | State cùng key, không mất match hợp lệ |
| Worker A chậm sau rescale | A viết sau khi B nhận epoch mới | Bản ghi A bị fence |
| Crash sau sink commit | Checkpoint chưa bền, source replay | Không nhân tác động ở sink |
| Restore state | Replay từ offset cũ | Dedup/revision/window state khôi phục đúng |
| Parallel reduction | Chạy cùng dữ liệu với nhiều độ song song | Tổng cents/count đúng, không phụ thuộc interleaving |

### Ví dụ kiểm công đoạn reduction

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<NormalizedPayment> input = List.of(
    new NormalizedPayment(
        "GW", "e1", "T1", "KH01", 1000L, Instant.EPOCH, List.of()
    ),
    new NormalizedPayment(
        "GW", "e2", "T1", "KH01", 2000L, Instant.EPOCH, List.of()
    ),
    new NormalizedPayment(
        "GW", "e3", "T2", "KH01", 3000L, Instant.EPOCH, List.of()
    )
);

Map<PaymentGroup, Long> parallelSums = input.parallelStream()
    .collect(Collectors.toMap(
        p -> new PaymentGroup(p.tenantId(), p.accountId()),
        NormalizedPayment::amountCents,
        Math::addExact
    ));

if (parallelSums.get(new PaymentGroup("T1", "KH01")) != 3000L
        || parallelSums.get(new PaymentGroup("T2", "KH01")) != 3000L
        || parallelSums.size() != 2) {
    throw new AssertionError("Parallel reduction changed totals");
}
```

Kiểm này xác nhận phép tổng hợp của tập nhỏ có khóa đúng; nó **không** chứng minh phần phân phối, checkpoint, idempotent sink và race trong pipeline thực. Cần kiểm stress với nhiều worker, chạy lặp lại bằng các thứ tự arrival khác nhau, thay đổi partition mapping, inject crash và so với **batch reference trên cùng snapshot/cutoff**.

## 20. Checklist thiết kế trước production

1. **Dữ liệu nào immutable?** Có array, collection hay object mutable ẩn trong record được chia sẻ giữa thread không?
2. **Đơn vị state ownership** là key, window, partition, task hay transaction nhiều key? Đã ghi rõ namespace/tenant?
3. **Chỉ một owner có quyền ghi state tại một thời điểm?** Nếu không, lock/CAS/transaction nào bảo vệ bất biến?
4. **Thao tác nào cần nguyên tử?** Chỉ một counter, bộ `(count,sum)`, hay nhiều account/partition/sink?
5. **Handoff** có đúng từ event immutable đến queue bounded, owner, sink và checkpoint? Ack được đặt ở ranh giới nào?
6. **Song song hóa Stream API** có tránh side effect bên ngoài và dùng collector/combiner đúng không?
7. **Aggregation** có thể merge an toàn theo tính kết hợp/đơn vị và chính sách overflow không?
8. **Replay/dedup/version** đã định nghĩa key và thời hạn state? Owner tuần tự có bị nhầm với đảm bảo đúng revision không?
9. **Rescale/rebalance** có chuyển đầy đủ state, timers, watermark, offsets và có fencing worker cũ không?
10. **Multi-key invariants** có transaction hoặc giao thức điều phối/bù trừ phù hợp không?
11. **Queue và state quota** có giới hạn theo count, bytes, age, hot key và in-flight không?
12. **Sink** có stable output key, idempotency hoặc commit protocol để replay không nhân tác động không?
13. **Checkpoint** có chỉ tiến qua dữ liệu đã được xác nhận theo hợp đồng, không đồng nhất “task finished” với “output durable” không?
14. **Observability** có chỉ ra owner epoch, skew, rejected tasks, replay, conflict, restore và sink ack lag không?
15. **Kiểm thử** đã bao gồm race, contention, hot key, crash, rescale, event-time late và đối soát với một snapshot đã chốt chưa?

**Kết luận:** quyền sở hữu dữ liệu và trạng thái là cách làm rõ **ranh giới cho phép thay đổi** trong pipeline đồng thời. Với stage không trạng thái, ưu tiên giá trị bất biến và hàm thuần; với keyed aggregation, dedup, window và join, chọn một owner hoặc cơ chế cập nhật nguyên tử đã xác minh; với nghiệp vụ xuyên nhiều key, dùng transaction hay giao thức bù trừ phù hợp. Quyền sở hữu phải được duy trì qua **handoff, backpressure, checkpoint, restore, rescale và ghi sink**, vì an toàn thread chỉ là một phần của tính đúng đắn. Khi hợp đồng được thiết kế và kiểm thử theo đúng grain, pipeline DATA_PROCESSING có thể tăng độ song song mà không đánh đổi số liệu, khả năng phục hồi hay tính tái lập kết quả.
