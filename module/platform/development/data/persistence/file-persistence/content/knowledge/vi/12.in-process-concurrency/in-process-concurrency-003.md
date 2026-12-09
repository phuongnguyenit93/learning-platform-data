# Đồng bộ thao tác đọc sửa ghi như một đơn vị nghiệp vụ

Một thao tác nghiệp vụ thường gồm nhiều bước: đọc trạng thái hiện tại, kiểm tra điều kiện, tính trạng thái mới rồi ghi kết quả. Khi nhiều thread cùng thực hiện các bước đó trên một tệp hoặc một đối tượng, việc mỗi lệnh đọc hay ghi riêng lẻ đều an toàn vẫn chưa đủ. Hai thread có thể cùng đọc một phiên bản, cùng tính kết quả và lần ghi sau ghi đè kết quả của lần ghi trước. Đây là lỗi lost update.

Trong ứng dụng lưu trữ bằng tệp, cần đồng bộ toàn bộ chuỗi đọc-sửa-ghi như một đơn vị nghiệp vụ. Khóa phải được lấy trước khi đọc trạng thái cần cập nhật và chỉ được nhả sau khi kết quả đã được commit theo giao thức lưu trữ. Như vậy, các thread trong cùng JVM sẽ thực hiện tuần tự những cập nhật có thể xung đột, giữ được bất biến và không ghi đè thay đổi của nhau.

## 1. Vì sao từng lệnh thread-safe vẫn chưa đủ?

Giả sử số dư ban đầu là 100. Hai thread cùng nạp tiền 10 và 20. Cả hai thực hiện ba bước:

1. Đọc số dư.
2. Cộng khoản tiền cần nạp.
3. Ghi số dư mới.

Một lịch thực thi có thể xảy ra như sau:

```text
Thread A                     Thread B
--------                     --------
read balance = 100
                             read balance = 100
calculate 110
                             calculate 120
write balance = 110
                             write balance = 120
```

Kết quả cuối cùng là 120, trong khi số dư đúng phải là 130. Không có lệnh ghi nào nhất thiết bị hỏng; lỗi nằm ở chỗ toàn bộ thao tác nghiệp vụ không được thực hiện như một đơn vị.

### 1.1. Read-modify-write là một thao tác ghép

Một thao tác đọc-sửa-ghi (read-modify-write) gồm nhiều bước có quan hệ phụ thuộc. Giá trị được ghi phải được tính từ trạng thái mới nhất tại thời điểm thao tác được quyền cập nhật.

Ví dụ khác:

- Trừ tiền phải kiểm tra số dư và cập nhật số dư trong cùng một vùng đồng bộ.
- Đặt chỗ phải kiểm tra số lượng còn lại rồi giảm số lượng trong cùng một giao dịch.
- Tăng sequence phải đọc sequence hiện tại, cấp số mới và lưu record kế tiếp như một đơn vị.
- Cập nhật index phải đồng bộ với thay đổi dữ liệu mà index đại diện.

Nếu chỉ khóa lệnh `write`, các thread vẫn có thể đọc cùng một trạng thái cũ trước khi lần lượt ghi. Khóa cần bao trùm cả đoạn đọc, kiểm tra, tính toán và ghi.

### 1.2. Bất biến nghiệp vụ là tiêu chí xác định vùng khóa

Hãy bắt đầu bằng câu hỏi: những giá trị nào phải luôn nhất quán với nhau? Nếu số dư, sequence và danh sách giao dịch cùng mô tả một tài khoản, cập nhật làm thay đổi các trường đó phải được bảo vệ như một đơn vị.

Ví dụ bất biến:

- Số dư không âm.
- Mỗi transaction ID chỉ được áp dụng một lần.
- Sequence của journal tăng đơn điệu.
- Tổng tiền ghi nợ và ghi có của một giao dịch cân bằng.
- Index chỉ trỏ đến record đã được commit.

Phạm vi khóa phải bao phủ tất cả dữ liệu cần thiết để kiểm tra và duy trì các bất biến này.

## 2. Critical section phải bao trùm toàn bộ nghiệp vụ

Critical section là đoạn code chỉ một thread được thực hiện tại một thời điểm đối với cùng tài nguyên được bảo vệ. Với thao tác đọc-sửa-ghi trên một đối tượng, trình tự cơ bản là:

```text
Acquire lock
    Read current state
    Validate business rules
    Calculate next state
    Persist next state
    Publish next in-memory state
Release lock
```

Khóa được lấy trước khi đọc. Nếu lấy khóa sau khi đọc, hai thread vẫn có thể cùng lấy snapshot cũ rồi lần lượt ghi hai kết quả khác nhau.

Khóa chỉ cần tuần tự hóa những thao tác có khả năng xung đột. Nếu hai tài khoản hoàn toàn độc lập, có thể dùng hai khóa riêng để chúng được cập nhật song song. Nếu một giao dịch chuyển tiền giữa hai tài khoản, phải khóa cả hai theo một thứ tự nhất quán để tránh deadlock.

## 3. Dùng synchronized để bảo vệ thao tác ghép

Java có thể dùng `synchronized` trên một phương thức hoặc một block. Khi thread vào vùng `synchronized` gắn với cùng monitor, các thread khác phải chờ monitor đó được nhả.

Ví dụ một đối tượng tài khoản giữ trạng thái trong bộ nhớ và ghi snapshot ra repository:

```java
import java.io.IOException;

final class AccountService {
    private final Object stateLock = new Object();
    private final AccountRepository repository;
    private AccountState current;

    AccountService(AccountRepository repository, AccountState initial) {
        this.repository = repository;
        this.current = initial;
    }

    public AccountState deposit(long amountMinor) throws IOException {
        synchronized (stateLock) {
            if (amountMinor <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }

            AccountState next = current.withBalance(
                    Math.addExact(current.balanceMinor(), amountMinor));

            repository.saveAtomically(next);
            current = next;
            return next;
        }
    }

    public AccountState readCurrent() {
        synchronized (stateLock) {
            return current;
        }
    }
}
```

`deposit` được thực hiện dưới cùng monitor riêng với `readCurrent`. Một thread khác không thể chen vào giữa lúc đọc `current`, tính `next`, ghi snapshot và cập nhật biến `current`. Monitor riêng cũng tránh để caller vô tình khóa service object từ bên ngoài.

Ví dụ giả định `AccountState` là immutable và `saveAtomically` chỉ trả về bình thường sau khi giao thức commit thành công. Nếu repository có thể báo lỗi sau khi trạng thái trên đĩa đã được publish nhưng durability chưa xác định, service cần đánh dấu trạng thái cần recovery thay vì tiếp tục phục vụ cập nhật từ cache cũ.

### 3.1. synchronized trên phương thức và block

Hai cách sau dùng monitor của đối tượng hiện tại:

```java
public synchronized void update() {
    // critical section
}
```

Tương đương về phạm vi khóa với:

```java
public void update() {
    synchronized (this) {
        // critical section
    }
}
```

Block cho phép đặt phần công việc không cần khóa ở bên ngoài. Ví dụ, có thể xác thực cú pháp request trước khi lấy khóa nếu việc xác thực không phụ thuộc trạng thái đang thay đổi. Tuy nhiên, kiểm tra số dư hoặc sequence phải nằm trong vùng khóa vì nó phụ thuộc trạng thái hiện tại.

### 3.2. Không khóa trên đối tượng công khai

Tránh dùng `synchronized (this)` nếu đối tượng service được chia sẻ rộng và caller bên ngoài có thể tự đồng bộ trên nó. Tránh khóa trên `String`, boxed primitive hoặc đối tượng dùng chung từ nơi khác; các đối tượng này có thể bị khóa ngoài ý muốn.

Có thể dùng monitor riêng:

```java
private final Object stateLock = new Object();

public AccountState deposit(long amountMinor) throws IOException {
    synchronized (stateLock) {
        // read, validate, calculate, persist, publish
    }
}
```

Monitor phải ổn định trong suốt vòng đời tài nguyên. Không gán lại `stateLock` sau khi thread đã bắt đầu sử dụng.

## 4. Dùng ReentrantLock khi cần điều khiển khóa rõ hơn

`ReentrantLock` thuộc `java.util.concurrent.locks`. Nó cung cấp các thao tác như `lock`, `lockInterruptibly`, `tryLock`, tùy chọn fairness và `Condition`.

Ví dụ:

```java
import java.io.IOException;
import java.util.concurrent.locks.ReentrantLock;

final class LockedAccountService {
    private final ReentrantLock lock = new ReentrantLock();
    private final AccountRepository repository;
    private AccountState current;

    LockedAccountService(AccountRepository repository, AccountState initial) {
        this.repository = repository;
        this.current = initial;
    }

    public AccountState deposit(long amountMinor) throws IOException {
        lock.lock();
        try {
            if (amountMinor <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }

            AccountState next = current.withBalance(
                    Math.addExact(current.balanceMinor(), amountMinor));

            repository.saveAtomically(next);
            current = next;
            return next;
        } finally {
            lock.unlock();
        }
    }
}
```

`unlock()` phải nằm trong `finally`. Nếu serialize, ghi tệp hoặc kiểm tra nghiệp vụ ném exception, khóa vẫn được nhả. Quên `unlock()` có thể làm mọi thread sau đó chờ vô hạn.

### 4.1. lock và lockInterruptibly

- `lock()` chờ đến khi lấy được khóa; thread bị interrupt vẫn tiếp tục chờ và trạng thái interrupt được giữ theo hợp đồng của phương thức.
- `lockInterruptibly()` cho phép việc chờ lấy khóa bị hủy bằng interrupt và ném `InterruptedException`.
- `tryLock()` thử lấy khóa ngay và trả `false` nếu chưa lấy được.
- `tryLock(timeout, unit)` chờ tối đa một khoảng thời gian và có thể bị interrupt.

Nếu tác vụ có thể bị hủy, `lockInterruptibly` hoặc `tryLock` có timeout có thể phù hợp. Khi bắt `InterruptedException`, thường nên khôi phục trạng thái interrupt nếu không truyền exception lên:

```java
try {
    lock.lockInterruptibly();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IOException("Interrupted while waiting for account lock",
            interrupted);
}
```

Không dùng `tryLock()` rồi tiếp tục cập nhật khi trả `false`. Nếu không lấy được khóa, hãy trả trạng thái bận, xếp hàng hoặc thử lại theo chính sách nghiệp vụ.

### 4.2. Fair lock

`new ReentrantLock(true)` yêu cầu chính sách công bằng gần FIFO giữa các thread đang chờ. Fairness có thể giảm nguy cơ một thread chờ quá lâu, nhưng thường làm giảm throughput. Fair lock cũng không bảo đảm thứ tự nghiệp vụ giữa các request đến từ nhiều máy hoặc nhiều process.

Chọn fairness theo yêu cầu latency và đo đạc thực tế; không bật chỉ vì tên gọi nghe an toàn hơn.

## 5. Khóa phải được chia sẻ bởi mọi đường cập nhật cùng tài nguyên

Một lỗi phổ biến là mỗi service hoặc repository tự tạo khóa riêng:

```java
final class AccountWriterA {
    private final Object lock = new Object();
}

final class AccountWriterB {
    private final Object lock = new Object();
}
```

Hai khóa trên là hai monitor khác nhau. Dù cùng bảo vệ một tệp `account-42.dat`, chúng không ngăn được A và B ghi đồng thời.

Mọi đường cập nhật cùng một tài nguyên phải dùng chung một cơ chế khóa trong JVM. Các lựa chọn thường gặp:

- Một service singleton duy nhất sở hữu repository và lock.
- Một lock registry dùng chung, ánh xạ storage ID sang lock.
- Một số lượng cố định lock stripe, ánh xạ nhiều ID vào các khóa có sẵn.
- Một single-writer executor nhận mọi lệnh ghi và xử lý tuần tự.

### 5.1. Lock theo tài nguyên

Nếu hệ thống có nhiều tài khoản độc lập, một khóa toàn cục sẽ tuần tự hóa mọi cập nhật dù chúng không xung đột. Khóa theo storage ID cho phép các tài khoản khác nhau tiến hành song song.

Ví dụ khái niệm:

```java
private final ConcurrentHashMap<String, ReentrantLock> locks =
        new ConcurrentHashMap<>();

private ReentrantLock lockFor(String accountId) {
    return locks.computeIfAbsent(accountId, ignored -> new ReentrantLock());
}
```

Sau đó, mọi thao tác trên cùng `accountId` lấy khóa từ registry này. Khóa phải được lấy trước khi load state và giữ đến sau commit.

Registry đơn giản trên có thể tăng không giới hạn khi số ID lớn. Không được xóa lock khỏi map tùy tiện ngay sau `unlock()`: một thread khác có thể đã lấy tham chiếu tới lock cũ trong khi thread thứ ba tạo lock mới cho cùng ID. Khi đó hai lock cùng tồn tại và không còn bảo vệ chung một tài nguyên.

Nếu tập ID lớn, có thể dùng lock striping với số lượng cố định:

```java
private final ReentrantLock[] stripes;

LockTable(int stripeCount) {
    if (stripeCount <= 0) {
        throw new IllegalArgumentException("stripeCount must be positive");
    }
    this.stripes = new ReentrantLock[stripeCount];
    for (int i = 0; i < stripeCount; i++) {
        this.stripes[i] = new ReentrantLock();
    }
}

private ReentrantLock lockFor(String id) {
    int index = Math.floorMod(id.hashCode(), stripes.length);
    return stripes[index];
}
```

Nhiều ID có thể dùng chung một stripe nên đôi khi bị chặn không cần thiết, nhưng số lock được giới hạn và các ID giống nhau luôn ánh xạ cùng một lock trong cùng cấu hình. Cần khởi tạo mọi phần tử trước khi dùng và giữ số stripe/cách ánh xạ ổn định trong vòng đời tiến trình.

### 5.2. Lock theo instance hay theo tệp?

Lock theo instance chỉ đúng khi có một instance duy nhất quản lý tài nguyên đó. Nếu cùng một đường dẫn được mở bởi hai repository instance, mỗi instance có lock riêng sẽ không đồng bộ với nhau.

Hãy chọn một định danh khóa chuẩn, thường là storage ID hoặc đường dẫn đã được chuẩn hóa theo một quy tắc thống nhất. Nếu hai alias có thể trỏ đến cùng tệp, cần ánh xạ chúng về cùng resource key trước khi lấy khóa.

## 6. Khóa cả đọc, kiểm tra, tính toán và ghi

Ví dụ sau vẫn sai dù phần ghi được khóa:

```java
AccountState current = repository.load();
AccountState next = current.withBalance(current.balanceMinor() + amount);

synchronized (stateLock) {
    repository.saveAtomically(next);
}
```

Hai thread có thể cùng load `current` trước khi một thread vào monitor. Khi đó phần ghi được tuần tự hóa nhưng cả hai vẫn ghi kết quả dựa trên cùng trạng thái cũ.

Phải chuyển toàn bộ chuỗi vào trong critical section:

```java
synchronized (stateLock) {
    AccountState current = repository.load();
    validate(current, command);
    AccountState next = apply(current, command);
    repository.saveAtomically(next);
}
```

Nếu `current` đã được cache trong bộ nhớ, việc đọc cache cũng phải nằm trong vùng khóa hoặc dùng một thiết kế snapshot bất biến có version và cơ chế cập nhật nguyên tử phù hợp.

## 7. Giữ trạng thái bộ nhớ và tệp nhất quán

Khi service vừa giữ cache trong RAM vừa lưu snapshot trên đĩa, thứ tự cập nhật rất quan trọng.

### 7.1. Tính trạng thái mới mà chưa thay đổi trạng thái hiện hành

Ưu tiên dùng object bất biến để tính `next`:

```java
AccountState next = current.withBalance(newBalance);
```

Không sửa trực tiếp object đang được thread khác đọc trước khi persistence thành công. Nếu ghi thất bại, cache có thể đã chuyển sang trạng thái mới trong khi đĩa vẫn chứa trạng thái cũ.

### 7.2. Persist trước, publish cache sau

Một trình tự phổ biến:

1. Giữ khóa.
2. Đọc trạng thái hiện hành.
3. Kiểm tra điều kiện và tạo object `next`.
4. Ghi `next` theo giao thức durable/atomic của repository.
5. Chỉ khi repository xác nhận commit mới gán `current = next`.
6. Nhả khóa.

Với reader dùng cùng khóa, reader không quan sát trạng thái trung gian. Nếu reader chỉ đọc một tham chiếu immutable qua `volatile`, nó có thể thấy phiên bản cũ hoặc mới; cả hai đều nhất quán, miễn là object không bị mutate sau khi publish.

### 7.3. Khi kết quả ghi không rõ

Một số lỗi xuất hiện sau khi thao tác đã thay đổi storage, ví dụ move đã xảy ra nhưng bước đồng bộ directory metadata thất bại, hoặc `force` trả lỗi sau khi byte đã được ghi. Khi đó không thể luôn kết luận dữ liệu trên đĩa vẫn là phiên bản cũ.

Không tiếp tục xử lý request tiếp theo bằng cache cũ như thể chưa có gì xảy ra. Hãy đánh dấu store ở trạng thái cần recovery, chặn ghi mới, đọc lại manifest/journal/checksum để xác định commit đã xảy ra hay chưa và đồng bộ lại cache. Transaction ID ổn định giúp caller retry mà không áp dụng nghiệp vụ hai lần.

## 8. Vì sao volatile và AtomicLong không thay thế khóa nghiệp vụ?

`volatile` bảo đảm khả năng nhìn thấy giá trị được ghi giữa các thread và áp dụng quy tắc happens-before, nhưng không biến nhiều thao tác thành một đơn vị nguyên tử.

Khi một thread nhả monitor bằng cách thoát khỏi block `synchronized`, các thao tác trước đó được công bố tới thread sau khi lấy cùng monitor. `ReentrantLock` cũng cung cấp quan hệ memory synchronization tương ứng giữa `unlock()` và lần `lock()` thành công tiếp theo trên cùng lock. Quan hệ này bảo đảm khả năng nhìn thấy dữ liệu trong bộ nhớ; nó không tự ghi dữ liệu xuống đĩa.

Ví dụ:

```java
private volatile long balance;

void deposit(long amount) {
    balance = balance + amount;
}
```

Phép `balance + amount` gồm đọc, cộng và ghi. Hai thread vẫn có thể đọc cùng giá trị rồi ghi đè nhau.

`AtomicLong.addAndGet` làm một phép cập nhật số nguyên tử trên biến đó:

```java
long updated = balance.addAndGet(amount);
```

Nhưng nó không tự đồng bộ một giao dịch gồm nhiều trường như số dư, sequence, transaction ID và journal. Nếu phải lưu các trường đó cùng nhau, cần một critical section hoặc một thuật toán transaction/version đầy đủ.

### 8.1. ConcurrentHashMap cũng có phạm vi giới hạn

`ConcurrentHashMap` bảo vệ các thao tác trên map và cung cấp các phép như `compute` cho một key. Nó không tự tạo transaction giữa map, file journal và snapshot.

Không nên đặt I/O chậm hoặc side effect không idempotent trong hàm `compute` chỉ để tận dụng tính nguyên tử của map. Hãy dùng lock/transaction service quản lý rõ cả trạng thái trong bộ nhớ lẫn commit trên đĩa.

### 8.2. CAS và optimistic update

Với trạng thái thuần trong bộ nhớ, có thể dùng `AtomicReference.compareAndSet` để thử thay một snapshot immutable theo version. Nếu CAS thất bại, phải đọc lại và tính lại.

Nhưng nếu thao tác có ghi file, không được thực hiện side effect trước CAS rồi lặp lại toàn bộ khi CAS thất bại; có thể ghi trùng. Muốn dùng optimistic concurrency cho persistence, cần một giao thức commit có expected version, transaction ID và cách xác định kết quả sau lỗi. Với nhiều ứng dụng file-based, khóa rõ ràng quanh toàn bộ read-modify-write thường dễ kiểm chứng hơn.

## 9. Chuyển tiền giữa hai tài khoản: khóa nhiều tài nguyên

Một giao dịch chuyển tiền phải cập nhật cả tài khoản nguồn và đích. Khóa từng tài khoản riêng nhưng lấy không theo thứ tự cố định có thể gây deadlock:

```text
Thread A: khóa account-1, chờ account-2
Thread B: khóa account-2, chờ account-1
```

Giải pháp cơ bản là sắp xếp resource ID rồi lấy khóa theo cùng thứ tự ở mọi đường code:

```java
String firstId = sourceId.compareTo(targetId) <= 0
        ? sourceId : targetId;
String secondId = sourceId.compareTo(targetId) <= 0
        ? targetId : sourceId;

ReentrantLock first = lockFor(firstId);
ReentrantLock second = lockFor(secondId);

first.lock();
try {
    boolean secondAcquired = second != first;
    if (secondAcquired) {
        second.lock();
    }
    try {
        // Đọc cả hai trạng thái, kiểm tra, tính và commit giao dịch.
    } finally {
        if (secondAcquired) {
            second.unlock();
        }
    }
} finally {
    first.unlock();
}
```

Nếu hai ID giống nhau, chỉ lấy khóa một lần. Trong hệ thống thực tế, phần commit hai tài khoản còn cần một giao thức persistence để đảm bảo crash không chỉ ghi nợ mà chưa ghi có. Khóa trong JVM chỉ ngăn thread khác chen vào; nó không biến hai file thành một transaction bền vững. Có thể cần journal giao dịch chung, intent/commit record hoặc manifest generation để phục hồi cả hai phía.

## 10. Không giữ khóa trong các thao tác không cần thiết

Khóa quá rộng làm giảm throughput và có thể gây deadlock. Tuy nhiên, thu hẹp khóa bằng cách đưa một bước phụ thuộc trạng thái ra ngoài lại phá tính đúng đắn.

Nên thực hiện trước khi lấy khóa nếu không phụ thuộc trạng thái hiện hành:

- Kiểm tra định dạng request.
- Xác thực chữ ký hoặc token độc lập với trạng thái tài khoản.
- Parse payload và giới hạn kích thước.
- Chuẩn bị dữ liệu immutable không thay đổi kết quả nghiệp vụ.

Phải thực hiện trong khóa nếu phụ thuộc trạng thái cần cập nhật:

- Đọc balance/version/sequence hiện hành.
- Kiểm tra số dư hoặc quota còn lại.
- Kiểm tra transaction ID đã áp dụng hay chưa.
- Tính trạng thái mới.
- Commit journal/snapshot/index liên quan.
- Publish cache và version mới.

Không gọi HTTP, gửi email hoặc thực hiện callback tùy ý trong critical section. Những thao tác bên ngoài có thể chậm, gọi ngược vào service hoặc thất bại độc lập. Hãy commit trạng thái trước, sau đó phát sự kiện/outbox theo giao thức phù hợp.

Với file persistence, I/O nằm trong critical section nếu cần bảo vệ chuỗi đọc-sửa-ghi. Để giảm thời gian giữ khóa, có thể serialize trước những phần không phụ thuộc trạng thái, dùng per-key lock, partition hoặc single-writer queue. Không bỏ bước commit khỏi vùng đồng bộ chỉ để khóa ngắn hơn.

## 11. Ranh giới giữa khóa trong JVM và khóa liên tiến trình

`synchronized` và `ReentrantLock` chỉ phối hợp các thread chia sẻ cùng đối tượng khóa trong một JVM. Nếu hai tiến trình Java cùng mở một thư mục dữ liệu, mỗi tiến trình có lock riêng và không nhìn thấy lock của tiến trình kia.

Đối với nhiều process, có thể cần `FileLock` hoặc một cơ chế khóa liên tiến trình khác. Nhưng `FileLock` không thay thế khóa trong JVM:

| Cơ chế | Phạm vi | Vai trò |
|---|---|---|
| `synchronized` | Thread trong cùng monitor/JVM | Bảo vệ vùng code dùng chung. |
| `ReentrantLock` | Thread chia sẻ cùng instance lock/JVM | Có timeout, interruptible, fairness và Condition. |
| `FileLock` | Phối hợp giữa process theo provider/filesystem | Khóa vùng file hoặc file để các process tuân thủ cùng giao thức. |

Trong cùng JVM, các yêu cầu `FileLock` chồng lấn có thể ném `OverlappingFileLockException` thay vì chờ như một mutex giữa thread. Vì vậy, mẫu phổ biến khi có nhiều thread và nhiều process là:

1. Lấy khóa trong JVM theo storage ID.
2. Lấy `FileLock` trên lock file ổn định.
3. Thực hiện read-modify-write và commit.
4. Nhả `FileLock`.
5. Nhả khóa trong JVM.

Mọi process phải lấy khóa theo cùng thứ tự để tránh deadlock. Lock file cần có đường dẫn ổn định; không xóa và tạo lại file trong khi process khác có thể đang giữ khóa. `FileLock` thường mang tính advisory, do đó mọi writer phải tuân thủ giao thức. Network filesystem có thể có semantics khác; hãy kiểm thử trên môi trường triển khai.

## 12. Deadlock, reentrancy và thứ tự khóa

Deadlock xảy ra khi các thread giữ tài nguyên mà thread khác cần và cùng chờ vô hạn. Những nguyên nhân phổ biến:

- Lấy nhiều lock theo thứ tự khác nhau ở các đường code.
- Gọi service khác trong khi đang giữ lock; service đó lấy lock ngược thứ tự.
- Chờ Future hoặc callback mà callback cần chính lock đang được giữ.
- Giữ lock trong lúc chờ I/O hoặc thao tác mạng không có timeout.

Biện pháp:

1. Định nghĩa thứ tự khóa toàn cục theo resource ID hoặc loại tài nguyên.
2. Giữ critical section nhỏ nhất có thể mà vẫn bao trùm toàn bộ nghiệp vụ.
3. Tránh gọi code không kiểm soát được bên trong lock.
4. Dùng timeout/tryLock khi nghiệp vụ có thể trả trạng thái bận.
5. Ghi nhận thời gian chờ và thời gian giữ lock để phát hiện contention.

`ReentrantLock` cho phép thread đang giữ khóa lấy lại cùng khóa mà không tự deadlock, nhưng reentrancy không sửa được thứ tự khóa sai giữa nhiều tài nguyên. Mỗi lần `lock()` thành công phải có một lần `unlock()` tương ứng.

## 13. Kiểm thử read-modify-write đồng thời

Test tuần tự không phát hiện được lost update. Cần tạo tranh chấp có kiểm soát và xác minh kết quả cuối cùng.

Ví dụ ý tưởng: khởi tạo số dư 0, chạy nhiều worker, mỗi worker nạp 1 đơn vị N lần. Kết quả mong đợi là tổng số lần nạp:

```java
int workers = 8;
int depositsPerWorker = 1_000;
long expected = (long) workers * depositsPerWorker;
```

Test nên dùng `CountDownLatch` hoặc barrier để các worker bắt đầu gần như cùng lúc, chờ tất cả Future hoàn tất rồi đọc lại trạng thái đã commit. Không dùng `Thread.sleep` để cố tạo race condition vì kết quả phụ thuộc scheduler.

Các trường hợp cần kiểm tra:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Nhiều thread cập nhật cùng một tài khoản | Không mất update; sequence và balance đúng. |
| Nhiều thread cập nhật tài khoản khác nhau | Có thể chạy song song và không dùng nhầm lock. |
| Hai service instance cùng JVM cùng ghi một ID | Cùng dùng một lock registry hoặc một repository owner. |
| Exception khi serialize/ghi | Lock luôn được nhả; cache không publish trạng thái chưa commit. |
| Lỗi sau điểm publish nhưng trước xác nhận durability | Store chuyển sang trạng thái cần recovery; không tiếp tục bằng cache cũ. |
| Chuyển tiền hai tài khoản theo hai chiều | Không deadlock; bất biến tổng tiền được giữ. |
| Thread bị interrupt khi chờ khóa | Hành vi hủy và interrupt status đúng hợp đồng. |
| Nhiều process cùng cập nhật | Có kiểm thử riêng cho FileLock và provider thực tế. |

Ngoài test tải, cần fault injection tại các điểm: sau read, sau validate, sau tính toán, giữa lúc ghi, sau force và sau publish. Kiểm tra restart/recovery để xác định trạng thái trên đĩa và trạng thái cache sau lỗi.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ khóa lệnh ghi | Các thread vẫn có thể cùng đọc trạng thái cũ. | Khóa từ trước khi đọc đến sau commit. |
| Đọc trước khi lấy khóa | Snapshot có thể đã stale khi bắt đầu ghi. | Đọc trạng thái mới nhất bên trong critical section. |
| Mỗi repository instance có lock riêng | Hai instance cùng JVM không phối hợp. | Dùng owner/registry lock dùng chung theo resource. |
| Dùng `volatile` cho phép cộng | Read-modify-write vẫn có race. | Dùng lock hoặc atomic operation phù hợp với toàn bộ invariant. |
| Dùng `AtomicLong` cho giao dịch nhiều trường | Chỉ một biến được cập nhật nguyên tử. | Bảo vệ cả state transition bằng lock/transaction. |
| Cập nhật cache trước khi persist | Ghi lỗi làm RAM và đĩa lệch nhau. | Tính immutable next, persist rồi publish. |
| Nhả lock trước khi force/commit | Thread sau có thể đọc trạng thái chưa bền vững. | Giữ lock đến điểm commit được xác nhận. |
| Gọi network trong lock | Giữ lock lâu, dễ deadlock và timeout. | Tách side effect khỏi critical section. |
| Dùng `FileLock` như mutex thread | Overlapping lock trong JVM có thể ném exception. | Kết hợp khóa JVM và FileLock theo thứ tự thống nhất. |
| Xóa lock registry entry ngay sau unlock | Thread khác có thể giữ lock cũ trong khi entry mới được tạo. | Dùng registry có quản lý vòng đời hoặc lock striping. |

## 15. Checklist thiết kế một đơn vị đọc-sửa-ghi

- [ ] Đã xác định các field và bất biến phải được cập nhật cùng nhau.
- [ ] Khóa được lấy trước khi đọc trạng thái hiện hành.
- [ ] Validation phụ thuộc trạng thái, phép tính và ghi nằm trong cùng critical section.
- [ ] Mọi đường code cập nhật cùng resource dùng chung một lock trong JVM.
- [ ] Lock granularity phù hợp: theo resource/partition hoặc single writer.
- [ ] Mọi lần `lock()` đều được ghép với `unlock()` trong `finally`.
- [ ] Multi-lock được lấy theo thứ tự cố định.
- [ ] Không gọi network/callback không kiểm soát trong critical section.
- [ ] Trạng thái mới được tính riêng; cache chỉ publish sau commit thành công.
- [ ] Lỗi có outcome chưa rõ kích hoạt recovery, không tiếp tục bằng state cũ.
- [ ] Đã phân biệt khóa JVM với `FileLock` liên tiến trình.
- [ ] Reader/writer nhiều process cùng tuân thủ giao thức khóa và commit.
- [ ] Có transaction ID/version/sequence để chống cập nhật trùng và phát hiện stale state.
- [ ] Có kiểm thử nhiều thread, nhiều instance, exception và crash recovery.

## Kết luận

Đồng bộ thao tác đọc-sửa-ghi có nghĩa là coi toàn bộ quá trình đọc trạng thái, kiểm tra bất biến, tính kết quả và commit như một đơn vị nghiệp vụ. Khóa chỉ phần ghi là chưa đủ vì các thread vẫn có thể cùng tính từ một trạng thái cũ. Hãy lấy khóa trước khi đọc và nhả sau khi commit; dùng `synchronized`, `ReentrantLock`, lock registry theo resource hoặc single-writer tùy mô hình tải.

Với file persistence, cần tính trạng thái mới mà không mutate cache hiện hành, ghi theo giao thức an toàn rồi mới publish trạng thái trong bộ nhớ. `volatile`, `AtomicLong` và `ConcurrentHashMap` hữu ích trong phạm vi riêng nhưng không tự tạo transaction nhiều trường hoặc commit trên đĩa. Cuối cùng, khóa trong JVM chỉ bảo vệ thread cùng tiến trình; nếu có nhiều process, cần thêm `FileLock` hoặc cơ chế liên tiến trình và một giao thức phục hồi nhất quán. Khi các ranh giới này rõ ràng, hệ thống tránh được lost update, giữ bất biến và duy trì trạng thái nhất quán khi có nhiều request đồng thời.
