# Hạ cấp từ khóa ghi sang khóa đọc

## 1. Downgrade là gì?

`ReentrantReadWriteLock` cung cấp một write lock độc quyền và một read lock có thể được nhiều reader cùng giữ. Trong một số luồng xử lý, thread cần cập nhật trạng thái dưới write lock, sau đó tiếp tục đọc trạng thái vừa cập nhật trong khi cho phép các reader khác cùng truy cập.

**Hạ cấp (downgrade)** là thao tác chuyển từ quyền giữ write lock sang chỉ còn giữ read lock. Với `ReentrantReadWriteLock`, thread đang giữ write lock có thể lấy thêm read lock, sau đó nhả write lock. Từ thời điểm write lock được nhả hoàn toàn, các thread khác có thể lấy read lock, trong khi thread thực hiện downgrade vẫn giữ quyền đọc.

Thứ tự thao tác rất quan trọng:

1. Lấy write lock.
2. Cập nhật trạng thái dùng chung.
3. Lấy read lock khi vẫn còn giữ write lock.
4. Nhả write lock.
5. Thực hiện phần đọc trong khi vẫn giữ read lock.
6. Nhả read lock khi hoàn tất.

Nếu nhả write lock trước rồi mới lấy read lock, một writer khác có thể chen vào khoảng trống và thay đổi trạng thái trước khi thread ban đầu bắt đầu đọc.

`ReadWriteLock` và `ReentrantReadWriteLock` có từ Java 5, vẫn là API chuẩn trong Java hiện đại. Kỹ thuật downgrade hữu ích khi cần duy trì tính nhất quán giữa giai đoạn cập nhật và giai đoạn đọc tiếp theo.

## 2. Tại sao cần hạ cấp khóa?

Giả sử một cache đang lưu cấu hình. Một thread làm mới cache rồi cần đọc snapshot để tạo kết quả phản hồi. Trong lúc làm mới, không thread nào khác được đọc hoặc ghi trạng thái đang cập nhật. Sau khi dữ liệu mới đã được công bố, nhiều reader có thể đọc đồng thời.

Nếu thread làm mới thực hiện:

```text
write lock -> cập nhật cache -> unlock write
                              |
                              | khoảng trống
                              v
                         lock read -> đọc cache
```

Một writer khác có thể cập nhật cache trong khoảng trống đó. Thread đầu tiên sau đó đọc phiên bản do writer thứ hai tạo ra, dù mục tiêu của nó là đọc trạng thái ngay sau lần cập nhật của chính mình.

Downgrade loại bỏ khoảng trống này:

```text
write lock -> cập nhật cache -> lock read -> unlock write -> đọc cache
                                  |                         |
                                  +------ vẫn giữ read -----+
```

Thread khác không thể lấy write lock để sửa cache trong lúc thread đầu tiên còn giữ read lock. Những reader khác có thể lấy read lock sau khi write lock đã được nhả.

## 3. Mẫu downgrade đúng

Mẫu tổng quát:

```java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

writeLock.lock();
try {
    updateSharedState();
    readLock.lock();       // Lấy read lock khi vẫn đang giữ write lock
} finally {
    writeLock.unlock();    // Hạ cấp: chỉ còn giữ read lock
}

try {
    readConsistentState();
} finally {
    readLock.unlock();
}
```

Đối với `ReentrantReadWriteLock`, write owner được phép lấy read lock. Sau khi write lock được nhả, read hold vẫn còn nên thread khác không thể lấy write lock cho đến khi read hold cuối cùng được giải phóng.

Điểm quan trọng là `readLock.lock()` phải xảy ra trước `writeLock.unlock()`. Khi đã lấy read lock, thread giữ được quyền đọc liên tục qua ranh giới giữa hai giai đoạn.

### 3.1. Không nhả read lock quá sớm

Read lock phải được giữ trong toàn bộ đoạn đọc cần bảo vệ. Nếu nhả read lock trước khi đọc xong, writer khác có thể bắt đầu cập nhật và làm thay đổi trạng thái mà đoạn đọc đang sử dụng.

Luôn đặt `unlock()` trong `finally` để bảo đảm khóa được giải phóng khi thao tác đọc hoặc cập nhật ném exception.

## 4. Ví dụ sai: nhả write rồi mới lấy read

Đoạn sau không phải downgrade an toàn:

```java
writeLock.lock();
try {
    updateSharedState();
} finally {
    writeLock.unlock();
}

readLock.lock();
try {
    readSharedState();
} finally {
    readLock.unlock();
}
```

Giữa hai vùng lock, thread khác có thể lấy write lock, cập nhật trạng thái rồi nhả khóa. Thread ban đầu sau đó đọc trạng thái mới hơn mà không nhận biết có writer khác đã chen vào.

Đây không phải lỗi của `ReentrantReadWriteLock`; code đã chủ động mở một khoảng thời gian không có khóa bảo vệ. Nếu nghiệp vụ cần đọc đúng trạng thái sau cập nhật của chính thread hiện tại, phải giữ liên tục ít nhất một read hold khi chuyển quyền.

## 5. Ví dụ thực tế: cập nhật cache rồi đọc snapshot

Ví dụ dưới đây dùng một map cache. Dữ liệu mới được chuẩn bị trước khi lấy write lock để không giữ khóa trong lúc thực hiện I/O hoặc tính toán dài. Sau khi công bố map mới, thread lấy read lock trước khi nhả write lock, rồi sao chép snapshot khi chỉ còn giữ read lock.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigCache {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private Map<String, String> values = new HashMap<String, String>();

    public Map<String, String> refreshAndReadSnapshot() {
        // Chuẩn bị dữ liệu bên ngoài critical section.
        Map<String, String> freshValues = loadFreshValues();

        writeLock.lock();
        try {
            // Công bố một map mới; không sửa map đã công bố tại chỗ.
            values = new HashMap<String, String>(freshValues);

            // Downgrade: giữ read lock trước khi nhả write lock.
            readLock.lock();
        } finally {
            writeLock.unlock();
        }

        try {
            // Không writer nào có thể thay values trong lúc copy.
            Map<String, String> snapshot =
                    new HashMap<String, String>(values);
            return Collections.unmodifiableMap(snapshot);
        } finally {
            readLock.unlock();
        }
    }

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
            Map<String, String> updated =
                    new HashMap<String, String>(values);
            updated.put(key, value);
            values = updated;
        } finally {
            writeLock.unlock();
        }
    }

    private Map<String, String> loadFreshValues() {
        Map<String, String> loaded = new HashMap<String, String>();
        loaded.put("region", "ap-southeast-1");
        loaded.put("mode", "active");
        return loaded;
    }
}
```

`refreshAndReadSnapshot()` thực hiện ba giai đoạn:

1. Tạo dữ liệu mới trước khi khóa để tránh giữ write lock trong lúc tải hoặc tính toán.
2. Dưới write lock, thay tham chiếu `values` bằng map mới và lấy read lock trước khi nhả write lock.
3. Dưới read lock, tạo bản sao độc lập rồi nhả read lock.

Map được trả về là bản sao không cho sửa qua API map đó. Vì ví dụ dùng `String` bất biến làm key và value, bản sao nông là đủ cho mục đích minh họa. Nếu value là object mutable, cần cân nhắc copy sâu hoặc thiết kế value bất biến.

## 6. Vì sao lấy read lock trước khi nhả write lock?

Giả sử thread A đang giữ write lock và vừa cập nhật dữ liệu. Thread B muốn ghi; thread C muốn đọc.

Khi A lấy read lock trong lúc vẫn giữ write lock:

- A vẫn là writer duy nhất trong giai đoạn chuyển tiếp.
- B không thể lấy write lock.
- C cũng chưa thể lấy read lock khi write lock vẫn đang được giữ.
- Khi A nhả write lock, A vẫn giữ read lock.
- C có thể lấy read lock và đọc đồng thời với A.
- B phải chờ đến khi tất cả read hold được giải phóng.

Vì vậy, downgrade chuyển từ độc quyền sang chia sẻ mà không tạo ra khoảng thời gian không có khóa bảo vệ.

Nếu A nhả write lock trước khi lấy read lock, B có thể lấy write lock trước A. Khi B cập nhật xong, A mới lấy được read lock; trạng thái A đọc không còn là trạng thái ngay sau cập nhật của A.

## 7. Read lock không thể nâng cấp trực tiếp thành write lock

`ReentrantReadWriteLock` hỗ trợ downgrade nhưng không hỗ trợ nâng cấp (upgrade) trực tiếp từ read lock lên write lock.

Giả sử hai thread A và B cùng giữ read lock. Nếu cả hai cùng cố lấy write lock trong khi vẫn giữ read lock:

- A phải chờ B nhả read lock.
- B phải chờ A nhả read lock.
- Cả hai đều không nhả read lock vì đang chờ write lock.

Kết quả là deadlock.

Mẫu sai:

```java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Không thể nâng cấp theo cách này
        try {
            update();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
```

Nếu cần cập nhật, thread phải nhả read lock trước, sau đó lấy write lock và **kiểm tra lại điều kiện** dưới write lock:

```java
boolean updateNeeded;

readLock.lock();
try {
    updateNeeded = needsUpdate();
} finally {
    readLock.unlock();
}

if (updateNeeded) {
    writeLock.lock();
    try {
        // Trạng thái có thể đã thay đổi sau khi nhả read lock.
        if (needsUpdate()) {
            update();
        }
    } finally {
        writeLock.unlock();
    }
}
```

Khi nhả read lock rồi lấy write lock, trạng thái có thể thay đổi trong khoảng trống. Vì vậy, phải kiểm tra lại predicate sau khi đã lấy write lock. Đây là cách chuyển pha an toàn, nhưng không phải upgrade nguyên tử.

Nếu cần thao tác nâng cấp nguyên tử, hãy cân nhắc thiết kế lại bằng một `Lock` độc quyền, một cơ chế optimistic read phù hợp, hoặc một thuật toán điều phối khác. `StampedLock` có `tryConvertToWriteLock` cho một số tình huống chuyển đổi, nhưng đây là API và semantics khác; không được áp dụng như thể `ReentrantReadWriteLock` có khả năng upgrade.

## 8. Reentrancy và số lần giữ khóa

`ReentrantReadWriteLock` là khóa tái nhập. Một thread có thể lấy write lock nhiều lần; mỗi lần `lock()` thành công phải có một lần `unlock()` tương ứng.

Để downgrade thực sự cho phép thread khác lấy read lock, write hold count phải về 0. Nếu thread lấy write lock hai lần nhưng chỉ nhả một lần, nó vẫn còn giữ write lock độc quyền dù đã có read hold.

Ví dụ minh họa:

```java
writeLock.lock();
writeLock.lock(); // write hold count = 2
try {
    update();
    readLock.lock(); // Lấy read hold khi vẫn là writer
} finally {
    writeLock.unlock(); // write hold count còn 1; chưa downgrade hoàn toàn
    writeLock.unlock(); // write hold count về 0; lúc này read hold còn giữ
}

try {
    readConsistentState();
} finally {
    readLock.unlock();
}
```

Trong code ứng dụng, nên để mỗi phương thức quản lý rõ số lần lock/unlock và tránh gọi lồng nhau không cần thiết. Ví dụ downgrade cơ bản thường chỉ lấy write lock một lần. Nếu dùng helper có thể tái nhập write lock, cần hiểu rõ hold count và nơi chịu trách nhiệm nhả từng lần.

## 9. Downgrade và fairness

`ReentrantReadWriteLock` hỗ trợ chế độ fair và non-fair:

- Non-fair mode thường cho throughput cao hơn nhưng một số waiter có thể phải chờ lâu khi contention lớn.
- Fair mode hướng tới thứ tự cấp khóa gần với thứ tự chờ; reader hoặc writer đến sau có thể phải chờ các waiter trước.

Downgrade vẫn theo cùng nguyên tắc ở cả hai chế độ: thread lấy read lock trước khi nhả write lock. Fairness ảnh hưởng các waiter khác khi chúng cạnh tranh sau đó; nó không thay đổi thứ tự bắt buộc của thao tác downgrade.

Không bật fair mode chỉ để “làm downgrade an toàn”. Tính đúng đắn đến từ việc giữ read lock trước khi nhả write lock. Fairness là quyết định về đặc tính chờ và thông lượng, cần đánh giá theo workload.

## 10. Những trường hợp không nên downgrade

Không phải mọi thao tác ghi đều cần giữ read lock sau đó. Nếu thread không cần đọc trạng thái sau cập nhật, hãy nhả write lock bình thường để giảm thời gian chặn writer khác.

Downgrade có thể làm writer khác chờ lâu nếu phần đọc tiếp theo kéo dài. Tránh giữ read lock trong khi:

- Gọi dịch vụ mạng hoặc I/O chậm.
- Chờ user input hoặc một callback bên ngoài.
- Thực hiện tính toán dài không cần truy cập trạng thái được bảo vệ.
- Gọi code bên ngoài không kiểm soát được thời gian hoặc thứ tự lấy lock.

Một cách thường tốt hơn là sao chép dữ liệu cần thiết trong vùng read lock ngắn, nhả khóa rồi thực hiện xử lý dài trên bản sao độc lập.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nhả write lock rồi mới lấy read lock | Writer khác có thể chen vào khoảng trống | Lấy read lock trước khi nhả write lock |
| Giữ read lock rồi chờ write lock | Có thể deadlock khi nhiều reader cùng nâng cấp | Nhả read lock, lấy write lock, kiểm tra lại predicate |
| Nghĩ downgrade tự động bảo đảm dữ liệu immutable | Object mutable vẫn có thể bị sửa nếu không theo lock | Bảo vệ mọi truy cập hoặc dùng object bất biến |
| Chỉ unlock write một lần dù đã lock lồng nhiều lần | Write hold count vẫn dương; reader khác chưa được vào | Cân bằng từng lần lock/unlock |
| Nhả read lock trước khi đọc xong | Writer có thể thay đổi trạng thái trong lúc đọc | Giữ read lock suốt đoạn cần bảo vệ |
| Giữ read lock trong I/O dài | Writer bị chặn lâu | Copy dữ liệu ngắn dưới lock rồi xử lý bên ngoài |
| Cho rằng fair mode sửa được thứ tự downgrade sai | Vẫn có khoảng trống không khóa | Sửa trình tự lấy/nhả khóa |
| Không kiểm tra lại predicate sau khi nhả read để lấy write | Dùng quyết định dựa trên trạng thái đã cũ | Kiểm tra lại dưới write lock |

## 12. Bài tập tự kiểm tra

1. Viết đoạn code lấy write lock, cập nhật trạng thái, lấy read lock rồi nhả write lock. Giải thích vì sao đây là downgrade.
2. Mô tả một lịch chạy trong đó writer khác chen vào giữa `writeLock.unlock()` và `readLock.lock()`. Trạng thái thread ban đầu đọc được có thể khác như thế nào?
3. Vì sao `ReentrantReadWriteLock` cho phép writer lấy read lock nhưng không cho phép reader nâng cấp trực tiếp lên write lock?
4. Hai reader cùng giữ read lock rồi cùng gọi `writeLock.lock()`. Mô tả điều kiện dẫn đến deadlock.
5. Sau khi nhả read lock để lấy write lock, vì sao phải kiểm tra lại điều kiện cập nhật?
6. Nếu write lock đã được lấy hai lần, chỉ gọi `unlock()` một lần có hoàn tất downgrade không? Giải thích bằng hold count.
7. Một cache refresh cần tải dữ liệu từ xa rồi công bố map mới. Vì sao nên tải dữ liệu trước khi lấy write lock?
8. Sau khi downgrade, phần đọc cần gọi một dịch vụ HTTP mất 10 giây. Tác động tới writer khác là gì và có thể thiết kế lại ra sao?
9. Fair mode có làm cho việc nhả write rồi mới lấy read trở nên an toàn không? Vì sao?
10. Khi nào nên dùng một read lock thông thường thay vì downgrade?

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Downgrade khi cần đọc tiếp trạng thái vừa cập nhật mà không cho writer khác chen vào giữa hai giai đoạn.
- Luôn lấy read lock khi vẫn đang giữ write lock, sau đó mới nhả write lock.
- Giữ read lock trong toàn bộ đoạn đọc cần bảo vệ và giải phóng trong `finally`.
- Không cố upgrade trực tiếp từ read lock sang write lock.
- Nếu phải chuyển từ read sang write, nhả read, lấy write rồi kiểm tra lại điều kiện.
- Cân bằng chính xác số lần lock/unlock khi dùng khóa tái nhập.
- Giữ critical section ngắn; tránh I/O và callback chậm khi đang giữ read/write lock.
- Dùng fairness theo yêu cầu về độ trễ chờ và throughput, không dùng nó thay thế quy tắc downgrade.
- Dùng dữ liệu bất biến hoặc bảo vệ riêng trạng thái mutable bên trong phần tử.

## Tài liệu tham khảo

- [Java SE 25 API – ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html) — hỗ trợ downgrade, reentrancy, read/write hold count và fairness.
- [Java SE 25 API – ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html) — hợp đồng read lock và write lock.
- [Java SE 25 API – Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — thao tác lock/unlock và memory synchronization.
- [Java SE 25 API – StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html) — một lựa chọn khác có API chuyển đổi stamp trong các trường hợp phù hợp.
