# AtomicBoolean, AtomicInteger và AtomicLong

Các lớp `AtomicBoolean`, `AtomicInteger` và `AtomicLong` trong package `java.util.concurrent.atomic` cung cấp thao tác đọc, ghi và cập nhật nguyên tử trên một giá trị đơn. Chúng được giới thiệu từ Java 5 và vẫn là công cụ nền tảng trong Java hiện đại khi nhiều thread cần phối hợp qua một trạng thái nhỏ như cờ bật/tắt, bộ đếm hoặc số thứ tự.

Điểm quan trọng là **một phép cập nhật nguyên tử không làm mọi chuỗi thao tác trở thành nguyên tử**. Ví dụ, `incrementAndGet()` tăng bộ đếm an toàn, còn mẫu đọc giá trị rồi cộng rồi ghi lại có thể làm mất cập nhật. Với điều kiện phức tạp, các lớp atomic cung cấp compare-and-set (CAS) để thay đổi giá trị chỉ khi nó vẫn bằng trạng thái kỳ vọng.

Các biến atomic cũng tạo quan hệ visibility theo Java Memory Model. Tuy nhiên, chúng chỉ bảo vệ giá trị atomic mà chúng quản lý; nếu giá trị là object mutable hoặc invariant trải qua nhiều trường, cần thiết kế thêm bằng immutable state, một atomic reference, lock hoặc transaction.

## 1. Ba lớp atomic cơ bản

| Lớp | Giá trị được quản lý | Trường hợp sử dụng |
| --- | --- | --- |
| `AtomicBoolean` | `boolean` | Cờ dừng, bật/tắt, claim một hành động trong JVM |
| `AtomicInteger` | `int` | Bộ đếm, số lần thử, trạng thái số nguyên nhỏ |
| `AtomicLong` | `long` | Bộ đếm lớn, sequence number, số lượng tích lũy |

Các lớp này là object tham chiếu, nhưng thao tác trên giá trị bên trong được cung cấp qua API atomic. Chúng không thay thế mọi primitive field trong ứng dụng; chỉ dùng khi có truy cập đồng thời cần thao tác nguyên tử hoặc visibility tương ứng.

Ví dụ khai báo:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

AtomicBoolean enabled = new AtomicBoolean(true);
AtomicInteger activeRequests = new AtomicInteger(0);
AtomicLong processedRecords = new AtomicLong(0L);
```

Constructor nhận giá trị ban đầu. Nếu không truyền giá trị, giá trị mặc định là `false`, `0` hoặc `0L` tương ứng.

## 2. AtomicBoolean: trạng thái true/false

`AtomicBoolean` hữu ích khi nhiều thread cần quan sát hoặc chuyển một cờ trạng thái:

```java
final AtomicBoolean acceptingRequests = new AtomicBoolean(true);

public void stopAccepting() {
    acceptingRequests.set(false);
}

public boolean isAccepting() {
    return acceptingRequests.get();
}
```

`get()` đọc giá trị hiện tại; `set(value)` ghi giá trị mới. Hai thao tác riêng lẻ là atomic, nhưng nếu quyết định phải dựa trên giá trị cũ thì nên dùng `compareAndSet(expected, update)`.

### 2.1. Claim một hành động chỉ một lần

Giả sử nhiều thread có thể gọi cùng một quy trình khởi động. Chỉ một thread được phép chuyển cờ từ `false` sang `true`:

```java
final AtomicBoolean started = new AtomicBoolean(false);

public void startOnce() {
    if (!started.compareAndSet(false, true)) {
        return; // Một thread khác đã claim việc khởi động.
    }

    startService();
}
```

`compareAndSet(false, true)` kiểm tra giá trị hiện tại và thay đổi nó trong một thao tác nguyên tử. Chỉ một caller có thể thành công khi trạng thái đang là `false`; các caller còn lại nhận `false` và không chạy nhánh khởi động.

Đây là cách tạo một cổng một lần trong **một JVM**. Nó không bảo đảm exactly-once trên nhiều process, qua restart hoặc với side effect bên ngoài. Nếu `startService()` thực hiện được một phần rồi thất bại, cờ vẫn là `true`; ứng dụng cần quyết định trạng thái lỗi, retry hoặc rollback.

### 2.2. Dùng getAndSet để lấy giá trị cũ và cập nhật

`getAndSet(newValue)` trả giá trị trước khi thay bằng giá trị mới:

```java
AtomicBoolean dirty = new AtomicBoolean(true);

boolean wasDirty = dirty.getAndSet(false);
if (wasDirty) {
    flushChanges();
}
```

Nhiều thread có thể cùng gọi `getAndSet(false)`; nếu không có thread nào đặt cờ trở lại `true` trong lúc cạnh tranh, chỉ một thread nhận `true` khi cờ ban đầu là `true`. Các thread khác nhận `false`. Đây là mẫu hữu ích để một thread nhận trách nhiệm xử lý trạng thái đang chờ.

Nếu `flushChanges()` thất bại, việc reset cờ đã xảy ra trước khi xử lý. Hãy quyết định có đặt lại cờ trong catch/finally hay ghi nhận một trạng thái lỗi riêng. Không giả định atomic flag tự khôi phục khi công việc thất bại.

## 3. AtomicInteger: bộ đếm và cập nhật số nguyên

`AtomicInteger` cung cấp các phép đọc/ghi và read-modify-write nguyên tử. Các phương thức thường dùng:

| Phương thức | Hành vi | Giá trị trả về |
| --- | --- | --- |
| `get()` | Đọc giá trị | Giá trị hiện tại |
| `set(value)` | Ghi giá trị | Không trả giá trị |
| `getAndSet(value)` | Ghi giá trị mới | Giá trị cũ |
| `incrementAndGet()` | Tăng 1 | Giá trị sau khi tăng |
| `getAndIncrement()` | Tăng 1 | Giá trị trước khi tăng |
| `decrementAndGet()` | Giảm 1 | Giá trị sau khi giảm |
| `addAndGet(delta)` | Cộng delta | Giá trị sau khi cộng |
| `getAndAdd(delta)` | Cộng delta | Giá trị trước khi cộng |
| `compareAndSet(expect, update)` | Chỉ cập nhật nếu giá trị hiện tại bằng expect | `true` nếu thành công |

### 3.1. Bộ đếm request an toàn

```java
final AtomicInteger requestCount = new AtomicInteger(0);

public void handleRequest() {
    int current = requestCount.incrementAndGet();
    processRequest();
    System.out.println("Requests started: " + current);
}
```

Nhiều thread có thể gọi `incrementAndGet()` đồng thời mà không làm mất lần tăng. Mỗi lời gọi trả về một giá trị sau tăng duy nhất trong chuỗi cập nhật của atomic integer.

Nếu cần số request đang hoạt động, phải giảm ở mọi đường thoát:

```java
final AtomicInteger active = new AtomicInteger(0);

public void handle() {
    active.incrementAndGet();
    try {
        process();
    } finally {
        active.decrementAndGet();
    }
}
```

Mẫu này giữ bộ đếm cân bằng kể cả khi xử lý ném exception. Tuy nhiên, nếu cần giới hạn số request đồng thời, bộ đếm atomic đơn lẻ chưa đủ: kiểm tra ngưỡng và tăng phải là một thao tác có điều kiện nguyên tử, hoặc dùng `Semaphore`.

### 3.2. Khác biệt giữa getAndIncrement và incrementAndGet

```java
AtomicInteger value = new AtomicInteger(10);

int before = value.getAndIncrement(); // before = 10, value = 11
int after = value.incrementAndGet();  // after = 12, value = 12
```

Tên phương thức thể hiện thời điểm lấy kết quả:

- `getAndIncrement()`: trả giá trị cũ rồi tăng.
- `incrementAndGet()`: tăng rồi trả giá trị mới.
- `getAndAdd(delta)` và `addAndGet(delta)` có quy tắc tương tự với delta.

Không dùng nhầm giá trị trả về khi cấp số thứ tự hoặc kiểm tra ngưỡng.

## 4. AtomicLong: bộ đếm dài và sequence number

`AtomicLong` cung cấp các thao tác tương tự `AtomicInteger` nhưng quản lý giá trị `long` 64-bit:

```java
final AtomicLong sequence = new AtomicLong(0L);

public long nextId() {
    return sequence.incrementAndGet();
}
```

Các thread gọi `nextId()` nhận các giá trị tăng nguyên tử trong cùng instance. Cách này hữu ích cho sequence trong một process, nhưng không tạo ID duy nhất toàn cluster nếu nhiều JVM cùng bắt đầu từ một giá trị. Hệ thống phân tán cần namespace, database sequence, ID generator phân tán hoặc một cơ chế cấp số khác.

### 4.1. Tràn số

`int` và `long` có phạm vi hữu hạn. Khi tăng vượt giá trị lớn nhất, phép toán số nguyên Java quay vòng theo biểu diễn bù hai; atomic class không tự ném exception khi overflow.

Nếu overflow là hợp lệ, hãy định nghĩa rõ cách diễn giải. Nếu không được phép, cần kiểm tra và cập nhật có điều kiện:

```java
final AtomicLong sequence = new AtomicLong(0L);

long nextSequence() {
    while (true) {
        long current = sequence.get();
        if (current == Long.MAX_VALUE) {
            throw new IllegalStateException("sequence exhausted");
        }

        long next = current + 1L;
        if (sequence.compareAndSet(current, next)) {
            return next;
        }
    }
}
```

Nếu một thread khác cập nhật trước khi CAS thành công, vòng lặp đọc lại giá trị mới và thử lại. Không giả định phép đọc rồi cộng rồi ghi là nguyên tử nếu không có CAS hoặc API read-modify-write tương ứng.

## 5. CAS: compare-and-set

CAS là thao tác nguyên tử có ba phần:

1. Đọc giá trị hiện tại.
2. So sánh với giá trị kỳ vọng.
3. Nếu bằng nhau, thay bằng giá trị mới; nếu khác, không thay đổi.

Toàn bộ phép kiểm tra và thay thế diễn ra như một thao tác nguyên tử. Với các lớp atomic, phương thức tiêu biểu là `compareAndSet(expected, update)`.

```text
compareAndSet(expected, update)

Giá trị hiện tại == expected?
       /             \
     Có               Không
     |                  |
Ghi update          Giữ nguyên
Trả true            Trả false
```

Ví dụ chuyển trạng thái chỉ khi đang ở `READY`:

```java
final AtomicInteger state = new AtomicInteger(0);
final int READY = 0;
final int RUNNING = 1;

boolean claimJob() {
    return state.compareAndSet(READY, RUNNING);
}
```

Chỉ một thread có thể chuyển trạng thái từ `READY` sang `RUNNING`. Thread khác nhìn thấy `RUNNING` sẽ nhận `false`.

### 5.1. Vòng lặp CAS cho điều kiện phức tạp

Khi API không có sẵn phép cập nhật phù hợp, có thể viết vòng lặp CAS:

```java
final AtomicInteger maximum = new AtomicInteger(0);

void recordIfGreater(int candidate) {
    while (true) {
        int current = maximum.get();
        if (candidate <= current) {
            return;
        }

        if (maximum.compareAndSet(current, candidate)) {
            return;
        }
        // Thread khác đã cập nhật; đọc lại và kiểm tra lại.
    }
}
```

Vòng lặp kết thúc khi candidate không còn lớn hơn giá trị hiện tại hoặc CAS thành công. Đây là mẫu cập nhật maximum an toàn khi nhiều thread cạnh tranh.

### 5.2. Không đặt side effect vào vòng lặp CAS

CAS có thể thất bại vì thread khác cập nhật trước. Do đó, code trong vòng lặp có thể chạy nhiều lần:

```java
while (true) {
    int current = count.get();
    int next = calculateNext(current);
    if (count.compareAndSet(current, next)) {
        break;
    }
}
```

`calculateNext` phải có thể chạy lại an toàn và tốt nhất là thuần tính toán. Không gửi email, ghi database, tăng một bộ đếm khác hoặc gọi API ngoài trước khi CAS thành công; nếu CAS thất bại, side effect có thể lặp dù cập nhật chính chưa được commit.

## 6. Atomic update functions từ Java 8

Từ Java 8, `AtomicInteger` và `AtomicLong` bổ sung các phương thức như `updateAndGet`, `getAndUpdate`, `accumulateAndGet` và `getAndAccumulate`. Chúng nhận function để tính giá trị mới và dùng cơ chế cập nhật nguyên tử:

```java
AtomicInteger count = new AtomicInteger(10);

int updated = count.updateAndGet(current -> current + 5);
// updated = 15
```

Hoặc:

```java
AtomicLong total = new AtomicLong(100L);

long previous = total.getAndUpdate(current -> current * 2L);
// previous = 100, total = 200
```

Function có thể được đánh giá lại nếu cạnh tranh làm CAS thất bại. Vì vậy function phải không có side effect hoặc phải chấp nhận việc chạy nhiều lần. Chỉ dựa vào giá trị đầu vào để tính giá trị đầu ra.

Các phương thức lambda này thuộc Java 8+, không có trong baseline Java 5. Nếu code cần biên dịch trên JDK 5, dùng các thao tác có sẵn như `compareAndSet` với vòng lặp hoặc các phép read-modify-write trực tiếp.

## 7. Atomic và volatile khác nhau thế nào?

`volatile` bảo đảm visibility và thứ tự truy cập theo Java Memory Model cho một biến, nhưng không làm chuỗi đọc-sửa-ghi trở thành nguyên tử.

Ví dụ không an toàn:

```java
private volatile int count;

void increment() {
    count++; // Đọc, cộng, ghi là nhiều bước.
}
```

Hai thread có thể cùng đọc `count = 5`, cùng tính 6 rồi cùng ghi 6. Một lần tăng bị mất dù field là volatile.

Dùng atomic:

```java
private final AtomicInteger count = new AtomicInteger(0);

void increment() {
    count.incrementAndGet();
}
```

`incrementAndGet()` thực hiện read-modify-write nguyên tử. Nếu chỉ cần công bố một giá trị đơn và không có cập nhật phụ thuộc giá trị cũ, `volatile` có thể đủ. Nếu cần cập nhật có điều kiện hoặc tăng/giảm nguyên tử, dùng atomic class hoặc lock.

| Nhu cầu | `volatile` | Atomic variable |
| --- | --- | --- |
| Đọc/ghi một giá trị đơn có visibility | Có | Có |
| Tăng/giảm không mất cập nhật | Không với `++` | Có với `incrementAndGet()` |
| Compare-and-set | Không | Có |
| Cập nhật nguyên tử dựa trên giá trị cũ | Không bằng chuỗi đọc/ghi thường | Có qua CAS hoặc update method |
| Bảo vệ invariant nhiều biến | Không | Không tự động |

## 8. Atomic và synchronized/Lock

Atomic class phù hợp với trạng thái đơn giản có thể cập nhật qua một giá trị. Lock phù hợp khi critical section bao gồm nhiều thao tác hoặc nhiều biến phải thay đổi cùng nhau.

| Tiêu chí | Atomic variable | `synchronized` / `Lock` |
| --- | --- | --- |
| Phạm vi tự bảo vệ | Một giá trị atomic | Toàn bộ vùng code được khóa |
| Cập nhật có điều kiện | CAS và các API update | Có thể kiểm tra rồi cập nhật trong critical section |
| Nhiều trường phải nhất quán | Cần đóng gói thành một state hoặc thêm cơ chế phối hợp | Tự nhiên hơn khi mọi truy cập dùng cùng lock |
| Chờ điều kiện | Không có Condition trực tiếp | Có `Condition` hoặc `wait/notify` |
| Tranh chấp cao | CAS retry có thể lặp nhiều | Thread có thể bị block; hiệu năng tùy workload |

Không thay lock bằng atomic chỉ vì atomic có vẻ nhẹ hơn. Nếu một thao tác phải cập nhật `balance`, `reserved` và `auditState` cùng nhau, một atomic integer riêng lẻ không bảo vệ được invariant tổng thể.

## 9. Dùng AtomicReference khi một trạng thái gồm nhiều trường

Khi nhiều trường phải thay đổi cùng nhau, có thể đóng gói chúng vào một object immutable rồi lưu object đó trong `AtomicReference`. CAS sẽ thay thế toàn bộ reference như một thao tác:

```java
import java.util.concurrent.atomic.AtomicReference;

final class AccountState {
    final int available;
    final int reserved;

    AccountState(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

final AtomicReference<AccountState> state =
        new AtomicReference<AccountState>(
                new AccountState(100, 0));

void reserve(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    while (true) {
        AccountState current = state.get();
        if (current.available < amount) {
            throw new IllegalStateException("insufficient balance");
        }

        AccountState next = new AccountState(
                current.available - amount,
                current.reserved + amount);

        if (state.compareAndSet(current, next)) {
            return;
        }
    }
}
```

Hai trường `available` và `reserved` được thay cùng nhau vì chúng nằm trong một object mới được công bố bằng CAS. Các field `final` giúp trạng thái sau khi tạo không bị sửa.

`AtomicReference.compareAndSet` so sánh reference theo identity, không gọi `equals()`. Vì vậy, trong vòng lặp phải dùng chính object reference vừa đọc làm giá trị kỳ vọng. Nếu một thread thay state rồi thay lại reference cũ, vấn đề ABA có thể xuất hiện trong một số thiết kế; khi cần phát hiện cả phiên bản thay đổi, cân nhắc `AtomicStampedReference` hoặc đưa version vào state.

AtomicReference chỉ bảo vệ việc thay reference. Nếu object được lưu là mutable và tiếp tục bị sửa sau khi công bố, những mutation đó cần đồng bộ riêng. Immutable state giúp giữ hợp đồng rõ ràng hơn.

## 10. LongAdder cho bộ đếm thống kê cạnh tranh cao

Từ Java 8, `LongAdder` cung cấp bộ đếm cộng dồn được thiết kế cho cập nhật từ nhiều thread với contention cao:

```java
import java.util.concurrent.atomic.LongAdder;

final LongAdder requests = new LongAdder();

void onRequest() {
    requests.increment();
}

long currentTotal() {
    return requests.sum();
}
```

`LongAdder` phân tán cập nhật qua nhiều ô nội bộ khi có tranh chấp rồi tổng hợp khi gọi `sum()`. Điều này thường cải thiện throughput cho metrics, thống kê hoặc số liệu tích lũy.

Phân biệt:

- Dùng `AtomicLong` khi cần giá trị đơn có cập nhật nguyên tử, CAS, sequence hoặc quyết định logic dựa trên giá trị chính xác của lần cập nhật.
- Dùng `LongAdder` cho bộ đếm thống kê có nhiều writer; `sum()` trong lúc cập nhật đồng thời không phải snapshot nguyên tử tại một thời điểm.
- `LongAdder` không cung cấp `compareAndSet` và không phù hợp để làm khóa logic như “chỉ cho phép tối đa N request đang hoạt động”.

`LongAdder` không thuộc Java 5; nó là tiện ích Java 8+ vẫn hữu ích trong Java hiện đại.

## 11. Memory visibility và publication

Các lớp atomic cung cấp memory effects theo Java Memory Model. Những thao tác đọc/ghi cơ bản có ngữ nghĩa tương ứng với truy cập volatile; các thao tác compare-and-set và read-modify-write còn kết hợp việc kiểm tra/cập nhật trong một phép nguyên tử.

Một lần ghi vào biến atomic có hiệu ứng như volatile write; một lần đọc tương ứng có hiệu ứng như volatile read. Khi reader quan sát lần ghi đó qua cùng biến atomic, volatile write happens-before volatile read. Đây là cơ chế visibility hữu ích khi một thread chuẩn bị trạng thái rồi công bố một cờ hoặc một reference:

```java
final class Snapshot {
    int version;
    String endpoint;
}

final AtomicReference<Snapshot> current =
        new AtomicReference<Snapshot>();

void publish() {
    Snapshot snapshot = new Snapshot();
    snapshot.version = 3;
    snapshot.endpoint = "https://api.internal";
    current.set(snapshot); // Công bố object đã được khởi tạo.
}

void readPublished() {
    Snapshot snapshot = current.get();
    if (snapshot != null) {
        use(snapshot.version, snapshot.endpoint);
    }
}
```

Khi reader lấy reference đã được writer công bố qua atomic variable, các thao tác khởi tạo trước lần set được công bố cho reader. Tuy nhiên, nếu writer tiếp tục sửa các trường mutable của object sau khi set trong khi reader đang truy cập, những mutation sau đó cần đồng bộ riêng. Publication không làm object mutable trở thành immutable hoặc thread-safe.

Đối với state được thay thế theo phiên bản, ưu tiên object immutable với các trường `final`. Khi đó writer tạo snapshot mới rồi set/CAS reference; reader giữ một snapshot nhất quán mà không cần writer sửa object đã công bố.

## 12. Giới hạn và bảo đảm tiến triển

Atomic variable làm cho thao tác trên giá trị trở nên nguyên tử, nhưng không bảo đảm toàn bộ thuật toán của ứng dụng luôn kết thúc nhanh.

- Vòng lặp CAS có thể thử lại nhiều lần khi contention cao.
- Một thread có thể liên tục thất bại CAS trong khi thread khác thành công; không có bảo đảm fairness cho từng caller.
- Một thuật toán lock-free có thể bảo đảm hệ thống có tiến triển tổng thể nhưng không nhất thiết mọi thread đều hoàn tất trong thời hạn.
- Atomic variable không làm I/O, database transaction hoặc side effect bên ngoài trở thành nguyên tử.

Nếu thao tác có thể chạy lâu hoặc cần chờ một điều kiện, dùng queue, semaphore, lock hoặc executor phù hợp thay vì spin liên tục quanh CAS.

## 13. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Dùng `volatile int` rồi gọi `count++` | Tăng là chuỗi đọc-sửa-ghi | Dùng `AtomicInteger` hoặc lock |
| Dùng `get()` rồi `set(get() + 1)` | Hai thread có thể ghi đè cập nhật | Dùng `incrementAndGet()` hoặc `getAndAdd()` |
| Nhầm `getAndIncrement()` với `incrementAndGet()` | Một phương thức trả giá trị cũ, phương thức kia trả giá trị mới | Chọn theo giá trị cần sử dụng |
| Cho rằng `compareAndSet` luôn thành công | Thread khác có thể cập nhật trước | Kiểm tra boolean và thử lại nếu phù hợp |
| Đặt side effect trong vòng lặp CAS | CAS thất bại khiến side effect có thể lặp | Tính toán thuần trong vòng lặp; side effect sau commit |
| Dùng AtomicBoolean làm distributed lock | Mỗi JVM có instance riêng | Dùng cơ chế phối hợp liên tiến trình |
| Dùng AtomicInteger để giữ quota bằng `if (get() < limit)` rồi tăng | Check và increment tách rời | CAS loop hoặc `Semaphore` |
| Nghĩ atomic object làm value mutable thread-safe | Atomic chỉ bảo vệ reference/primitive bên trong | Dùng immutable value hoặc đồng bộ riêng |
| Nghĩ atomic bảo vệ nhiều field | Mỗi biến atomic độc lập | Đóng gói immutable state trong `AtomicReference` hoặc dùng lock |
| Dùng AtomicLong sequence cho nhiều JVM | Mỗi process có counter riêng | Dùng ID/sequence generator phân tán |
| Không xét overflow | `int`/`long` có thể quay vòng | Định nghĩa chính sách và kiểm tra trước khi cập nhật |
| Dùng LongAdder cho quyết định cần CAS chính xác | `sum()` không phải snapshot nguyên tử khi đang cập nhật | Dùng AtomicLong hoặc lock theo invariant |
| Dùng update function có side effect | Function có thể được gọi lại khi CAS thất bại | Chỉ tính toán từ input, không tạo side effect |

## 14. Bài tập thực hành

### Bài 1 — Volatile có đủ cho bộ đếm?

```java
private volatile int count = 0;

void increment() {
    count++;
}
```

**Câu hỏi:** nếu nhiều thread cùng gọi `increment()`, count có chắc tăng đúng số lần không?

**Đáp án:** không. `count++` gồm đọc, cộng và ghi; nhiều thread có thể cùng đọc một giá trị rồi ghi cùng kết quả. Dùng `AtomicInteger.incrementAndGet()` hoặc lock.

### Bài 2 — Chỉ một thread claim trạng thái

Nhiều thread cùng gọi `compareAndSet(false, true)` trên một `AtomicBoolean` đang là false. Có bao nhiêu thread nhận true?

**Đáp án:** chỉ một thread thành công chuyển trạng thái từ false sang true; các thread còn lại nhận false nếu không có thao tác reset xen vào.

### Bài 3 — Giá trị cũ hay mới?

```java
AtomicInteger number = new AtomicInteger(7);
int a = number.getAndIncrement();
int b = number.incrementAndGet();
```

**Đáp án:** `a` bằng 7; sau lệnh đầu giá trị là 8. `b` bằng 9; giá trị cuối cùng là 9.

### Bài 4 — CAS có thể thất bại không?

Một thread đọc `current = 10`, tính `next = 11`; trước khi nó CAS, thread khác cập nhật giá trị thành 12. CAS với expected 10 có thành công không?

**Đáp án:** không. Giá trị hiện tại không còn bằng expected 10, nên CAS trả false và không ghi 11. Thread đầu phải đọc lại và tính lại theo trạng thái mới.

### Bài 5 — AtomicLong hay LongAdder?

Một metrics counter có hàng trăm thread tăng liên tục; ứng dụng chỉ cần tổng số gần nhất để hiển thị. Nên cân nhắc lớp nào?

**Đáp án:** `LongAdder` thường phù hợp khi contention cao và chỉ cần số liệu tổng hợp. Nếu cần CAS hoặc quyết định logic chính xác dựa trên một giá trị đơn, dùng `AtomicLong`.

### Bài 6 — Bảo vệ hai trường

Một trạng thái gồm `available` và `reserved`, cần luôn giữ tổng bằng 100. Hai `AtomicInteger` riêng có bảo vệ được invariant không?

**Đáp án:** không. Hai cập nhật có thể bị thread khác quan sát ở trạng thái trung gian. Đóng gói hai trường vào object immutable và cập nhật một `AtomicReference` bằng CAS, hoặc dùng lock chung.

### Bài 7 — Side effect trong CAS loop

Một vòng lặp CAS gửi thông báo trước khi gọi `compareAndSet`. CAS thất bại thì vòng lặp chạy lại. Điều gì có thể xảy ra?

**Đáp án:** thông báo có thể được gửi nhiều lần dù chỉ một lần cập nhật atomic thành công. Đưa side effect ra sau khi CAS thành công và dùng idempotency nếu side effect bên ngoài cần bảo đảm chống lặp.

## Ghi nhớ

- `AtomicBoolean`, `AtomicInteger` và `AtomicLong` cung cấp thao tác nguyên tử trên một giá trị và memory visibility theo Java Memory Model.
- Dùng `incrementAndGet`, `getAndAdd`, `getAndSet` hoặc `compareAndSet` thay cho chuỗi đọc-sửa-ghi thông thường.
- CAS chỉ cập nhật khi giá trị hiện tại vẫn bằng trạng thái kỳ vọng; kiểm tra kết quả và thử lại khi cần.
- Function dùng trong vòng lặp CAS hoặc các API update phải không có side effect vì có thể được đánh giá nhiều lần.
- Atomic variable không tự bảo vệ invariant nhiều field, object mutable, database hoặc nhiều JVM.
- Dùng `AtomicReference` với immutable state khi nhiều trường phải được thay cùng nhau; cân nhắc ABA nếu trạng thái có thể quay lại cùng reference/value.
- `LongAdder` từ Java 8 phù hợp với metrics contention cao; `AtomicLong` phù hợp khi cần CAS và giá trị đơn cho quyết định logic.
- Atomic không bảo đảm fairness hoặc thời gian hoàn tất cho từng thread; chọn lock, semaphore, queue hoặc executor khi cần chờ và phối hợp phức tạp.
