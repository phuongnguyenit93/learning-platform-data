# Quy tắc độc quyền của khóa ghi

## 1. Khóa ghi bảo vệ điều gì?

Read-write lock cho phép nhiều luồng đọc cùng một trạng thái, nhưng yêu cầu quyền truy cập độc quyền khi có luồng thay đổi trạng thái. Trong Java, interface `ReadWriteLock` và implementation `ReentrantReadWriteLock` thuộc `java.util.concurrent.locks`, được giới thiệu từ Java 5 và vẫn hữu ích trong Java hiện đại.

Một read-write lock cung cấp hai khóa:

- **Read lock:** cho phép nhiều reader cùng giữ khóa, miễn là không có writer đang sở hữu write lock.
- **Write lock:** chỉ một writer được sở hữu; khi write lock đang được giữ, các luồng khác không thể lấy read lock hoặc write lock.

Quy tắc quan trọng nhất: **write lock là độc quyền đối với mọi luồng khác, cả reader lẫn writer**. Điều này bảo đảm writer có thể cập nhật trạng thái được bảo vệ mà không bị một reader khác quan sát trạng thái trung gian.

Ví dụ một cấu hình được nhiều request đọc nhưng chỉ admin mới cập nhật:

- Nhiều request có thể cùng đọc cấu hình.
- Khi admin cập nhật, các request mới phải chờ.
- Admin chỉ hoàn tất vùng ghi khi đã cập nhật xong toàn bộ trạng thái liên quan.
- Sau khi writer nhả khóa, các reader hoặc writer khác mới có thể tiếp tục theo chính sách lập lịch của lock.

## 2. ReadWriteLock và ReentrantReadWriteLock

`ReadWriteLock` định nghĩa hai phương thức:

~~~java
public interface ReadWriteLock {
    Lock readLock();
    Lock writeLock();
}
~~~

Implementation thường dùng là `ReentrantReadWriteLock`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock rwLock = new ReentrantReadWriteLock();

Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
~~~

Read lock và write lock là hai mặt của cùng một cơ chế đồng bộ. Không tạo hai lock độc lập để bảo vệ cùng trạng thái, vì khi đó reader có thể không phối hợp với writer.

`ReentrantReadWriteLock` có tính reentrant: luồng đang giữ write lock có thể lấy lại write lock; luồng đang giữ read lock có thể lấy thêm read hold. Việc lấy khóa lặp lại làm tăng số lần giữ tương ứng và phải được cân bằng bằng số lần unlock phù hợp.

## 3. Ma trận độc quyền của khóa ghi

Có thể tóm tắt quan hệ giữa các quyền sở hữu như sau:

| Khóa đang được giữ | Reader khác có thể lấy read lock? | Writer khác có thể lấy write lock? |
| --- | --- | --- |
| Chỉ có read lock | Có thể, tùy chính sách fairness và waiter | Không |
| Có write lock | Không | Không |
| Không có reader/writer | Có thể | Có thể, tùy luồng nào giành được trước |

Một writer sở hữu write lock là trường hợp đặc biệt: chính writer đó có thể tái nhập write lock và có thể lấy read lock để downgrade. Quyền này không áp dụng cho luồng khác.

Sơ đồ trực quan:

~~~text
Writer A giữ write lock
        |
        +-- Reader B: chờ
        |
        +-- Reader C: chờ
        |
        +-- Writer D: chờ
        |
        +-- Writer A lấy lại write lock: được phép (reentrant)
        |
        +-- Writer A lấy read lock: được phép để downgrade
~~~

Độc quyền không có nghĩa writer được chạy đồng thời với reader khác. Ngoại lệ chỉ là chính luồng sở hữu write lock được phép tái nhập theo các quy tắc của implementation.

## 4. Khi writer lấy khóa, reader phải chờ

Giả sử không có writer nào giữ khóa. Nhiều reader có thể cùng lấy read lock. Khi một writer yêu cầu write lock, writer phải chờ các read hold hiện tại được giải phóng.

Sau khi writer lấy được write lock:

- Không reader nào khác được lấy read lock.
- Không writer khác được lấy write lock.
- Reader mới phải chờ writer nhả khóa.
- Writer khác cũng phải chờ writer hiện tại nhả khóa.

Ví dụ:

~~~java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

readLock.lock();
try {
    inspectConfiguration();
} finally {
    readLock.unlock();
}

writeLock.lock();
try {
    updateConfiguration();
} finally {
    writeLock.unlock();
}
~~~

Ví dụ minh họa hai vùng thao tác riêng. Trong ứng dụng thật, mỗi phương thức phải dùng cùng read-write lock cho mọi đường đọc và ghi dữ liệu được bảo vệ.

Không được chỉ khóa writer trong khi reader vẫn truy cập trực tiếp dữ liệu mà không lấy read lock. Nếu làm vậy, writer có độc quyền với những luồng tuân thủ giao thức nhưng không thể bảo vệ trước các luồng bỏ qua lock.

## 5. Writer loại trừ writer khác

Write lock không chỉ ngăn reader. Nó còn bảo đảm chỉ một writer được cập nhật vùng trạng thái tại một thời điểm.

~~~java
writeLock.lock();
try {
    balance -= amount;
    ledger.add(createEntry(amount));
    updateVersion();
} finally {
    writeLock.unlock();
}
~~~

Nếu mọi thao tác cập nhật các trường trên đều tuân thủ cùng write lock, hai writer không thể xen kẽ các bước cập nhật của vùng tới hạn.

Điều này hữu ích khi một invariant liên quan nhiều trường trong cùng đối tượng, chẳng hạn:

- Số dư và danh sách giao dịch.
- Giá trị cấu hình và version của cấu hình.
- Trạng thái job và thông tin người đang xử lý.
- Nội dung cache và metadata của cache.

Khóa ghi bảo vệ invariant chỉ khi tất cả đường ghi liên quan dùng cùng khóa. Một luồng sửa trực tiếp trường bên ngoài vùng khóa vẫn có thể phá vỡ tính nhất quán.

## 6. Mẫu dùng write lock an toàn với try/finally

Luôn giải phóng write lock trong `finally`, kể cả khi thao tác cập nhật ném exception:

~~~java
private final ReadWriteLock rwLock =
        new ReentrantReadWriteLock();

private String configuration;

public void updateConfiguration(String value) {
    Lock write = rwLock.writeLock();

    write.lock();
    try {
        validate(value);
        configuration = value;
    } finally {
        write.unlock();
    }
}
~~~

Nếu quên unlock, các reader và writer khác có thể bị chặn vô thời hạn. Nếu unlock quá sớm, luồng khác có thể quan sát trạng thái chưa hoàn tất.

Không đặt phần xử lý không liên quan hoặc I/O chậm trong vùng write lock nếu có thể tránh. Write lock chặn toàn bộ reader và writer khác; thời gian giữ khóa càng dài, độ trễ của các luồng còn lại càng cao.

## 7. Tính reentrant của write lock

`ReentrantReadWriteLock.WriteLock` cho phép chính luồng sở hữu write lock lấy lại write lock nhiều lần. Mỗi lần lock thành công làm tăng hold count; mỗi lần unlock giảm một lần.

~~~java
writeLock.lock();
try {
    updateAll();

    writeLock.lock(); // Cùng thread được phép tái nhập.
    try {
        updateDerivedState();
    } finally {
        writeLock.unlock();
    }
} finally {
    writeLock.unlock();
}
~~~

Tính reentrant hữu ích khi một phương thức đã khóa gọi một phương thức khác cũng cần write lock. Tuy nhiên, nó không có nghĩa các luồng khác được phép đi vào.

Mỗi lần lock phải có lần unlock tương ứng. Thiếu một lần unlock khiến khóa vẫn bị giữ; unlock nhiều hơn số lần đã lock có thể ném `IllegalMonitorStateException`.

Thiết kế tốt vẫn nên tránh lồng khóa không cần thiết. Reentrancy giúp tránh tự deadlock trong cùng luồng, nhưng không giải quyết deadlock giữa nhiều lock hoặc giữa nhiều luồng.

## 8. Writer có thể lấy read lock: downgrade hợp lệ

Một tính năng quan trọng của `ReentrantReadWriteLock` là luồng đang giữ write lock có thể lấy thêm read lock. Đây là cơ sở để **downgrade** từ quyền ghi độc quyền sang quyền đọc chia sẻ.

Thứ tự đúng:

1. Lấy write lock.
2. Cập nhật trạng thái.
3. Lấy read lock trong khi vẫn giữ write lock.
4. Nhả write lock.
5. Tiếp tục đọc dưới read lock.
6. Cuối cùng nhả read lock.

~~~java
Lock read = rwLock.readLock();
Lock write = rwLock.writeLock();

write.lock();
try {
    updateConfiguration();

    // Lấy read lock trước khi nhả write lock.
    read.lock();
} finally {
    write.unlock();
}

try {
    verifyPublishedConfiguration();
} finally {
    read.unlock();
}
~~~

Sau khi write lock được nhả, reader hoặc writer khác có thể cạnh tranh theo chính sách lock, nhưng luồng downgrade vẫn giữ read lock. Vì vậy writer khác chưa thể lấy write lock cho đến khi read hold này được giải phóng.

Mẫu này hữu ích khi writer cần cập nhật dữ liệu rồi tiếp tục đọc hoặc kiểm tra snapshot vừa công bố mà không muốn có khoảng trống giữa hai quyền sở hữu.

## 9. Vì sao phải lấy read lock trước khi nhả write lock?

Không nên làm theo thứ tự:

~~~java
write.lock();
try {
    updateConfiguration();
} finally {
    write.unlock();
}

read.lock();
try {
    verifyPublishedConfiguration();
} finally {
    read.unlock();
}
~~~

Giữa `write.unlock()` và `read.lock()`, một writer khác có thể lấy write lock và thay đổi dữ liệu. Khi luồng ban đầu lấy được read lock, nó có thể đang đọc một phiên bản khác với phiên bản vừa cập nhật.

Nếu cần bảo đảm giữ liên tục quyền truy cập từ lúc ghi sang lúc đọc, phải lấy read lock trước khi nhả write lock. Đây là downgrade có kiểm soát.

Nếu không cần giữ cùng phiên bản, khoảng trống đó có thể chấp nhận được; nhưng khi đó logic phải đọc lại và xác nhận trạng thái theo yêu cầu nghiệp vụ.

## 10. Không thể nâng cấp trực tiếp từ read lock lên write lock

`ReentrantReadWriteLock` không hỗ trợ nâng cấp (upgrade) trực tiếp từ read lock sang write lock. Một luồng đang giữ read lock rồi gọi `writeLock.lock()` sẽ chờ write lock, nhưng chính read hold của nó ngăn writer giành quyền độc quyền.

Ví dụ nguy hiểm:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Có thể chờ mãi: chính read hold đang chặn writer.
        try {
            updateState();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
~~~

Ngay cả khi chỉ có một reader, luồng đó vẫn không thể lấy write lock khi nó còn giữ read lock. Nếu có nhiều reader cùng cố nâng cấp, tất cả có thể cùng chờ trong khi mỗi luồng vẫn giữ read hold của mình.

Đây là nguy cơ deadlock, không phải cách đồng bộ hợp lệ.

Nếu một thao tác có thể cần ghi, lựa chọn đơn giản nhất là lấy write lock ngay từ đầu. Nếu chỉ sau khi đọc mới biết có cần ghi, phải giải phóng toàn bộ read hold, lấy write lock rồi **kiểm tra lại điều kiện** trước khi cập nhật.

## 11. Cách xử lý khi cần chuyển từ đọc sang ghi

Một chiến lược an toàn về mặt khóa là nhả read lock rồi mới lấy write lock:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        // Chỉ đọc và quyết định sơ bộ trong vùng read lock.
    } else {
        return;
    }
} finally {
    readLock.unlock();
}

writeLock.lock();
try {
    // Trạng thái có thể đã thay đổi kể từ lần đọc trước.
    if (needsUpdate()) {
        updateState();
    }
} finally {
    writeLock.unlock();
}
~~~

Có một khoảng thời gian giữa nhả read và lấy write. Luồng khác có thể cập nhật trạng thái trong khoảng đó. Vì vậy, không được dùng quyết định cũ như thể nó vẫn đúng; phải kiểm tra lại predicate dưới write lock.

Nếu việc nhả rồi lấy lại khóa làm cho logic quá phức tạp, hãy cân nhắc thiết kế thao tác ngay từ đầu dưới write lock, hoặc chuyển trạng thái thành một object immutable rồi thay thế bằng cơ chế atomic phù hợp.

Không giữ read lock trong lúc chờ write lock. Đây là điểm quan trọng để tránh tự chặn đường tiến triển của writer.

## 12. Ví dụ kho cấu hình với read-write lock

Ví dụ sau dùng read lock cho truy vấn và write lock cho cập nhật. Map nội bộ không phải concurrent map vì mọi truy cập cấu trúc đều đi qua cùng read-write lock.

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigurationStore {
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private final Map<String, String> values =
            new HashMap<String, String>();

    public String get(String key) {
        readLock.lock();
        try {
            return values.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(String key, String value) {
        writeLock.lock();
        try {
            values.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public void remove(String key) {
        writeLock.lock();
        try {
            values.remove(key);
        } finally {
            writeLock.unlock();
        }
    }

    public Map<String, String> snapshot() {
        readLock.lock();
        try {
            return Collections.unmodifiableMap(
                    new HashMap<String, String>(values)
            );
        } finally {
            readLock.unlock();
        }
    }
}
~~~

Các điểm cần chú ý:

- Nhiều lời gọi `get` có thể cùng giữ read lock.
- `put` và `remove` cần write lock, nên loại trừ mọi reader và writer khác.
- `snapshot` sao chép cấu trúc map trong read lock rồi trả về bản sao không cho sửa.
- Giá trị trong ví dụ là String bất biến; nếu value là object mutable, snapshot chỉ là bản sao nông và không tự bảo vệ object bên trong.

Đây là ví dụ đơn giản để thấy write lock bảo vệ cả thao tác thay đổi cấu trúc lẫn invariant của dữ liệu.

## 13. Fairness và nguy cơ writer phải chờ lâu

`ReentrantReadWriteLock` có constructor cho phép chọn chính sách fairness:

~~~java
ReadWriteLock nonFair = new ReentrantReadWriteLock();
ReadWriteLock fair = new ReentrantReadWriteLock(true);
~~~

- Mặc định là non-fair, thường ưu tiên throughput cao hơn.
- Fair mode áp dụng chính sách gần với thứ tự đến của các waiter.
- Fairness có thể giảm nguy cơ một writer phải chờ vô hạn do reader mới liên tục vào, nhưng có thể làm giảm throughput.
- Fairness không phải cam kết thời gian thực; thread vẫn phụ thuộc scheduler và các luồng đang giữ khóa.

Trong non-fair mode, reader hoặc writer mới có thể giành khóa trước waiter đã chờ, tùy trạng thái và thuật toán của implementation. Điều này có thể dẫn đến writer starvation trong workload đọc liên tục.

Một chi tiết quan trọng: lời gọi `tryLock()` không timeout trên read lock hoặc write lock có thể giành khóa ngay cả khi lock được cấu hình fair và đang có waiter. Nếu cần tôn trọng chính sách fairness, cân nhắc overload `tryLock(timeout, unit)` và xử lý `InterruptedException`.

Không bật fair mode chỉ vì nghĩ nó luôn tốt hơn. Hãy đo throughput, latency và thời gian chờ của cả reader lẫn writer trong workload thực tế.

## 14. Memory visibility khi nhả và lấy write lock

Lock cung cấp bảo đảm memory consistency. Một lần unlock thành công có quan hệ happens-before với lần lock thành công tiếp theo trên cùng lock.

Với read-write lock:

- Writer cập nhật dữ liệu khi giữ write lock.
- Writer nhả write lock.
- Reader lấy read lock sau đó.
- Reader nhìn thấy các cập nhật được công bố trước lần unlock theo quy tắc Java Memory Model.

Đây là lý do reader và writer phải phối hợp qua cùng read-write lock. Nếu một luồng đọc trường mà không lấy read lock hoặc một cơ chế đồng bộ tương đương, nó không được hưởng bảo đảm phối hợp đó.

Write lock bảo vệ visibility và mutual exclusion cho vùng tới hạn; nó không tự bảo vệ tham chiếu bị chia sẻ qua một đường truy cập khác không tuân thủ lock.

## 15. Condition gắn với write lock

Với `ReentrantReadWriteLock`, write lock hỗ trợ tạo Condition:

~~~java
Condition changed = rwLock.writeLock().newCondition();
~~~

Condition được sử dụng trong khi sở hữu write lock. Luồng chờ gọi await, nhả write lock khi chờ và giành lại write lock trước khi tiếp tục.

Read lock không hỗ trợ Condition; gọi `newCondition()` trên read lock sẽ ném `UnsupportedOperationException`.

Nếu cần phối hợp chờ điều kiện cùng trạng thái được bảo vệ bởi read-write lock, hãy dùng Condition của write lock và đặt predicate dưới write lock. Không dùng read lock để gọi await.

## 16. Khi nào read-write lock phù hợp?

Read-write lock hữu ích khi workload có nhiều lần đọc, ít lần ghi, và vùng đọc đủ dài để lợi ích chia sẻ reader bù được chi phí quản lý khóa.

| Đặc điểm workload | Đánh giá |
| --- | --- |
| Rất nhiều reader, ít writer | Có thể phù hợp |
| Reader chạy lâu, writer hiếm | Có thể tăng song song đọc nhưng cần xem fairness |
| Ghi thường xuyên | Lợi ích có thể thấp vì writer chặn tất cả reader |
| Vùng đọc rất ngắn | synchronized hoặc một cơ chế đơn giản hơn có thể đủ |
| Trạng thái chỉ thay bằng snapshot immutable | Có thể cân nhắc volatile/AtomicReference thay vì read-write lock |
| Nhiều thao tác cần invariant nhiều trường | Write lock có thể giúp bảo vệ toàn bộ cập nhật |

Không mặc định read-write lock luôn nhanh hơn synchronized. Chi phí quản lý reader count, cạnh tranh và fairness có thể khiến hiệu năng thấp hơn với workload nhỏ hoặc ghi nhiều. Cần đo bằng workload đại diện.

## 17. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ write lock chỉ loại trừ writer khác | Reader có thể đọc trạng thái đang cập nhật | Nhớ write lock loại trừ cả reader lẫn writer khác |
| Chỉ khóa writer, reader không lấy read lock | Reader không phối hợp với writer | Mọi đường đọc phải lấy read lock hoặc cơ chế tương đương |
| Giữ read lock rồi gọi writeLock.lock() | Có thể deadlock do không hỗ trợ upgrade | Nhả read lock, lấy write lock rồi kiểm tra lại |
| Nhả write rồi mới lấy read khi cần downgrade liên tục | Writer khác có thể chen vào giữa | Lấy read lock trước khi nhả write lock |
| Quên unlock trong finally | Các luồng khác có thể bị chặn vô hạn | Dùng try/finally cho mọi lần lock |
| Nghĩ signal hoặc fairness bảo đảm writer chạy ngay | Waiter vẫn phải giành lại khóa và được scheduler chạy | Không coi fairness là deadline |
| Giữ write lock trong lúc I/O chậm | Toàn bộ reader và writer khác bị chặn | Giảm thời gian vùng tới hạn |
| Dùng tryLock() không timeout rồi kỳ vọng fair ordering | tryLock tức thời có thể bỏ qua waiter | Dùng timed tryLock nếu cần chính sách fairness |
| Cho rằng snapshot map là deep copy | Object value mutable vẫn được chia sẻ | Dùng immutable value hoặc copy sâu theo miền dữ liệu |
| Gọi newCondition() trên read lock | UnsupportedOperationException | Tạo Condition từ write lock |

## 18. Bài tập thực hành

**Bài tập 1 — Quan sát writer độc quyền.** Tạo hai reader và hai writer dùng cùng ReentrantReadWriteLock. Dùng latch để giữ writer thứ nhất trong vùng tới hạn; xác minh reader và writer thứ hai không thể đi vào cho đến khi write lock được nhả.

**Bài tập 2 — Reentrancy.** Viết hai phương thức đều lấy write lock, trong đó phương thức ngoài gọi phương thức trong. Ghi nhận số lần lock/unlock và giải thích vì sao cùng thread có thể tái nhập.

**Bài tập 3 — Downgrade.** Lấy write lock, cập nhật version, lấy read lock trước khi nhả write lock, rồi đọc version. Dùng một writer khác để quan sát rằng nó phải chờ đến khi read hold được giải phóng.

**Bài tập 4 — Upgrade sai.** Viết ví dụ một thread giữ read lock rồi cố lấy write lock. Dùng timeout ở thread giám sát để quan sát tình trạng chờ; sau đó sửa bằng cách nhả read, lấy write và kiểm tra lại predicate.

**Bài tập 5 — Fair và non-fair.** Chạy workload nhiều reader và một writer với hai cấu hình fairness. Đo throughput và thời gian chờ của writer; không giả định kết quả giống nhau trên mọi máy.

**Bài tập 6 — Visibility.** Writer cập nhật một object dưới write lock, reader lấy read lock sau đó và kiểm tra dữ liệu. Thử bỏ read lock để nhận diện vì sao không còn cùng bảo đảm memory consistency.

**Bài tập 7 — Kho cấu hình.** Hoàn thiện ConfigurationStore với get, put, remove và snapshot. Đảm bảo mọi truy cập map dùng đúng read hoặc write lock và giá trị trả về không để lộ trạng thái mutable ngoài vùng bảo vệ.

## 19. Ghi nhớ

- Write lock là **độc quyền**: khi một luồng giữ write lock, reader khác và writer khác đều phải chờ.
- Read lock có thể được nhiều luồng cùng giữ nếu không có writer đang sở hữu khóa và chính sách lock cho phép.
- Write lock của ReentrantReadWriteLock có tính reentrant; chính writer có thể lấy lại write lock hoặc lấy read lock.
- Downgrade an toàn theo thứ tự: lấy write, cập nhật, lấy read, nhả write, đọc dưới read, rồi nhả read.
- Không thể nâng cấp trực tiếp từ read lock sang write lock; phải nhả read, lấy write và kiểm tra lại điều kiện vì trạng thái có thể đã thay đổi.
- Mọi đường đọc/ghi cùng trạng thái phải tuân thủ cùng read-write lock; write lock không bảo vệ các đường truy cập bỏ qua giao thức.
- Fairness có thể giảm nguy cơ starvation nhưng không bảo đảm deadline; untimed tryLock có thể không tuân theo hàng đợi fairness.
- Unlock và lần lock thành công tiếp theo trên cùng lock tạo quan hệ happens-before, giúp công bố các cập nhật cho luồng tiếp theo.
- Dùng read-write lock khi workload thực sự đọc nhiều, ghi ít; đo hiệu năng thay vì mặc định nó luôn nhanh hơn khóa đơn giản.

