# Chính sách công bằng và nguy cơ chờ lâu

## 1. Vì sao ReadWriteLock cần chính sách công bằng?

`ReadWriteLock` cho phép nhiều luồng đọc cùng lúc, trong khi thao tác ghi cần quyền độc quyền. Cách tổ chức này hữu ích khi dữ liệu được đọc thường xuyên và cập nhật ít hơn. Tuy nhiên, khi reader và writer cạnh tranh, một câu hỏi quan trọng xuất hiện: **luồng nào được cấp khóa tiếp theo?**

Nếu hệ thống liên tục nhận reader mới, writer đang chờ có thể phải đợi lâu. Ngược lại, nếu writer liên tục đến và chính sách luôn ưu tiên writer, reader có thể bị trì hoãn. Đây là vấn đề công bằng khi cấp khóa và có thể dẫn đến **starvation**: một luồng chờ rất lâu dù công việc của nó vẫn hợp lệ.

Java 5 cung cấp `ReentrantReadWriteLock` với hai chính sách:

- **Non-fair (không công bằng):** chế độ mặc định, không cam kết thứ tự cấp khóa giữa các luồng đang tranh chấp; thường có throughput cao hơn.
- **Fair (công bằng):** cố gắng cấp khóa theo thứ tự chờ gần với FIFO, có xét nhóm reader và writer; giúp giảm nguy cơ một loại luồng bị bỏ đói do luồng mới liên tục chen vào.

Fairness là lựa chọn về chính sách admission của khóa, không phải cam kết thời gian thực. Một luồng được chọn vẫn có thể chưa chạy ngay do bộ lập lịch hệ điều hành, CPU bận hoặc tác vụ khác.

Bài thuộc chương **ReadWriteLock** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào fairness của `ReentrantReadWriteLock`, nguy cơ reader/writer starvation, tác động của `tryLock()`, trade-off giữa throughput và thời gian chờ, cùng cách đo và lựa chọn chính sách trong Java hiện đại. Đây là API Java 5 vẫn còn áp dụng.

## 2. ReentrantReadWriteLock có hai chế độ

Tạo khóa non-fair:

~~~java
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock lock =
    new ReentrantReadWriteLock();
~~~

Constructor mặc định tương đương với `new ReentrantReadWriteLock(false)`. Nếu không chỉ định, chế độ non-fair được sử dụng.

Tạo khóa fair:

~~~java
ReentrantReadWriteLock fairLock =
    new ReentrantReadWriteLock(true);
~~~

Đối số `true` yêu cầu chính sách fair. Có thể lấy hai view khóa từ cùng đối tượng:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock rwLock =
    new ReentrantReadWriteLock(true);

Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
~~~

Các reader dùng `readLock`; writer dùng `writeLock`. Fairness được cấu hình trên `ReentrantReadWriteLock`, vì vậy hai view cùng tuân thủ chính sách của một đối tượng khóa.

`ReadWriteLock` là interface chỉ định cặp read/write lock, nhưng không có tham số fairness trong interface. Chính sách cụ thể phụ thuộc implementation. Khi cần chọn fair/non-fair với API chuẩn này, thường dùng `ReentrantReadWriteLock`.

## 3. Non-fair: throughput cao hơn nhưng thứ tự không được bảo đảm

Trong chế độ non-fair, luồng mới đến có thể lấy khóa trước một luồng đã chờ, nếu trạng thái khóa cho phép. Việc chen vào trước các waiter cũ thường được gọi là **barging**.

Với read-write lock, điều này có thể có lợi khi nhiều reader đến liên tục: reader mới có thể tham gia nhóm reader đang chạy thay vì chờ sau từng writer, giúp duy trì khả năng đọc song song. Nhưng writer đang đợi có thể liên tục bị reader mới trì hoãn.

Một tình huống minh họa:

~~~text
Writer W đang chờ write lock
       |
       v
Reader R1 đang giữ read lock
       |
       +---- R1 nhả read lock
                    |
                    v
             Reader R2 mới đến
             có thể chen vào trước W
                    |
                    v
             W tiếp tục phải chờ
~~~

Nếu luồng reader mới tiếp tục đến trong lúc writer chờ, thời gian chờ của writer có thể kéo dài. API không bảo đảm writer sẽ được cấp khóa sau một số lần reader cố định.

Không nên hiểu non-fair là “luôn ưu tiên reader”. Nó không định nghĩa thứ tự phục vụ cố định cho mọi tình huống. Tùy tải và lịch chạy, reader hoặc writer đều có thể bị trì hoãn lâu.

## 4. Fair: cấp khóa gần theo thứ tự chờ

Khi tạo `ReentrantReadWriteLock(true)`, các luồng tranh chấp sử dụng chính sách gần với thứ tự đến trước được phục vụ trước.

Khi chủ sở hữu hiện tại nhả khóa, chính sách fair sẽ chọn:

- Writer đang chờ lâu nhất; hoặc
- Nhóm reader đã chờ lâu hơn tất cả writer đang chờ.

Điều này cho phép nhiều reader cùng được cấp read lock khi nhóm reader của chúng đứng trước các writer trong hàng đợi. Nếu writer đã chờ trước reader mới, reader mới thường phải chờ thay vì chen lên trước writer.

Ví dụ khái quát:

~~~text
Hàng đợi chờ theo thứ tự:
  R1 -> R2 -> W1 -> R3

Khi khóa hiện tại được nhả:
  R1 và R2 có thể được cấp read lock cùng nhóm
  W1 chờ đến khi nhóm reader nhả khóa
  R3 đứng sau W1 nên không chen vào trước W1
~~~

Đây là mô tả trực quan về chính sách admission, không phải lịch chạy thời gian thực. Thời điểm các luồng thực sự được CPU thực thi vẫn do runtime và hệ điều hành quyết định.

### Fair không có nghĩa mỗi luồng được chạy riêng từng lượt

Read lock có thể được cấp cho nhiều reader cùng lúc. Nếu một nhóm reader đứng trước writer, chúng có thể cùng nhận read lock. Do đó, fairness của read-write lock không phải FIFO tuyệt đối theo từng lần thực thi độc lập; nó phải tôn trọng khả năng chia sẻ read lock.

## 5. Writer starvation và reader starvation

**Writer starvation** xảy ra khi writer chờ write lock nhưng liên tục có reader mới được nhận read lock trước khi writer có cơ hội chạy. Tình huống này dễ xuất hiện trong hệ thống đọc nhiều, ghi ít nhưng tải đọc liên tục.

**Reader starvation** có thể xảy ra khi reader liên tục bị trì hoãn bởi các writer hoặc bởi cách phối hợp khóa không phù hợp. Trong chế độ non-fair, API không bảo đảm không có reader hoặc writer nào bị trì hoãn vô thời hạn.

Ví dụ về writer starvation:

~~~text
Reader A giữ read lock
Reader B được cấp read lock
Writer W chờ write lock
Reader C đến và được cấp read lock trong non-fair mode
Reader D đến...
W vẫn chưa thể lấy write lock
~~~

Ví dụ về reader chờ lâu:

~~~text
Writer A giữ write lock
Reader R chờ read lock
Các writer khác tiếp tục cạnh tranh
R có thể bị trì hoãn tùy chính sách cấp khóa
~~~

Fair mode được thiết kế để giảm tình trạng một luồng chờ lâu bị các luồng đến sau vượt qua liên tục. Nó không bảo đảm mọi tác vụ hoàn thành trong deadline và không ngăn các nguyên nhân starvation bên ngoài khóa, chẳng hạn thread bị treo, CPU starvation hoặc một critical section giữ khóa quá lâu.

## 6. Cấu hình fair và non-fair trong cùng một kiểu dữ liệu

Ví dụ cache đọc nhiều, cập nhật ít:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class UserCache {
    private final Map<String, String> data =
        new HashMap<String, String>();

    private final ReentrantReadWriteLock rwLock;

    private final Lock readLock;
    private final Lock writeLock;

    UserCache(boolean fair) {
        rwLock = new ReentrantReadWriteLock(fair);
        readLock = rwLock.readLock();
        writeLock = rwLock.writeLock();
    }

    String get(String key) {
        readLock.lock();
        try {
            return data.get(key);
        } finally {
            readLock.unlock();
        }
    }

    void put(String key, String value) {
        writeLock.lock();
        try {
            data.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }
}
~~~

Có thể tạo hai cấu hình:

~~~java
UserCache throughputFirst = new UserCache(false);
UserCache boundedWaiting = new UserCache(true);
~~~

Tên biến chỉ là cách diễn đạt mục tiêu thiết kế, không phải bảo đảm định lượng. `false` không bảo đảm throughput luôn cao hơn trong mọi workload; `true` cũng không bảo đảm thời gian chờ có một giới hạn cố định.

Cả hai cấu hình đều phải dùng đúng cặp read/write lock cho mọi truy cập đến `data`. Không được để một đường code sửa `HashMap` trực tiếp ngoài write lock hoặc đọc dữ liệu dùng chung mà không có read lock tương ứng.

## 7. Fairness có chi phí throughput và latency

Fair mode giảm khả năng luồng mới chen ngang waiter cũ, nhưng điều đó có thể làm giảm throughput. Một số nguyên nhân:

- Ít cơ hội tận dụng luồng mới đang sẵn sàng khi waiter cũ chưa được CPU chạy.
- Các reader mới có thể phải chờ writer đang đứng trước trong hàng đợi.
- Việc duy trì thứ tự admission làm giảm tính linh hoạt khi tải thay đổi.
- Một nhóm waiter cũ có thể làm tăng latency của các yêu cầu mới dù chúng có thể xử lý nhanh.

Non-fair mode thường có throughput cao hơn vì cho phép barging. Đổi lại, một số luồng có thể chờ lâu hơn, đặc biệt khi tải liên tục và mất cân bằng.

| Tiêu chí | Non-fair | Fair |
|---|---|---|
| Thứ tự cấp khóa | Không cam kết thứ tự chờ | Gần với thứ tự chờ |
| Luồng mới chen trước waiter | Có thể xảy ra | Hạn chế theo hàng đợi |
| Nguy cơ starvation do barging | Cao hơn | Được giảm đáng kể |
| Throughput | Thường cao hơn | Có thể thấp hơn |
| Thời gian chờ | Có thể biến động mạnh | Công bằng hơn, nhưng không có deadline |
| Độ phù hợp | Throughput quan trọng, chấp nhận chờ không đồng đều | Muốn giảm nguy cơ một số luồng bị bỏ đói |

Không chọn fair chỉ vì “công bằng luôn tốt hơn”. Hãy đo trên workload thực tế và cân nhắc SLO latency của cả reader lẫn writer.

## 8. tryLock không thời hạn có thể bỏ qua fairness

Một điểm dễ gây bất ngờ: trong fair `ReentrantReadWriteLock`, lời gọi `tryLock()` không có timeout vẫn có thể lấy khóa ngay nếu khóa đang khả dụng, kể cả khi có waiter khác đang chờ lâu hơn.

Ví dụ:

~~~java
ReentrantReadWriteLock lock =
    new ReentrantReadWriteLock(true);

Lock writeLock = lock.writeLock();

if (writeLock.tryLock()) {
    try {
        updateState();
    } finally {
        writeLock.unlock();
    }
}
~~~

Đây là thao tác thử lấy ngay, không xếp hàng chờ theo chính sách fair. Vì vậy, nếu ứng dụng liên tục gọi `tryLock()` không thời hạn, các lần thử đó có thể chen trước các luồng đang chờ và làm giảm hiệu quả fairness.

Nếu cần thử lấy khóa nhưng vẫn tôn trọng chính sách fair, dùng overload có timeout:

~~~java
if (writeLock.tryLock(0, TimeUnit.SECONDS)) {
    try {
        updateState();
    } finally {
        writeLock.unlock();
    }
}
~~~

Overload timeout có thể ném `InterruptedException`. Timeout bằng 0 cho phép thử ngay mà vẫn đi qua quy tắc fairness của overload có thời hạn. Nếu luồng đang bị interrupt, cần xử lý theo hợp đồng interruption.

Đừng thay tất cả `tryLock()` bằng timed overload một cách máy móc. Hãy chọn theo yêu cầu: có cần tôn trọng hàng đợi fair hay không, caller có thể nhận checked exception không và timeout có ý nghĩa gì với nghiệp vụ.

## 9. Fairness không sửa được critical section quá dài

Một luồng giữ write lock trong thời gian dài sẽ chặn mọi reader và writer khác, dù lock được cấu hình fair. Fairness chỉ điều chỉnh ai được cấp khóa tiếp theo sau khi khóa có thể cấp; nó không thể buộc owner nhả khóa.

Ví dụ không tốt:

~~~java
writeLock.lock();
try {
    updateInMemoryState();
    callRemoteService();
    writeAuditFile();
} finally {
    writeLock.unlock();
}
~~~

Nếu gọi network hoặc ghi file chậm trong vùng khóa, mọi reader đều phải chờ. Fair mode không làm thao tác I/O nhanh hơn.

Hãy tách phần I/O khỏi vùng khóa khi có thể:

~~~java
RemoteData remote = callRemoteService();

writeLock.lock();
try {
    applyRemoteData(remote);
} finally {
    writeLock.unlock();
}

writeAuditFile();
~~~

Ví dụ này chỉ đúng nếu việc lấy dữ liệu remote trước rồi cập nhật sau vẫn giữ được invariant nghiệp vụ. Nếu trạng thái có thể thay đổi trong thời gian gọi remote, cần kiểm tra phiên bản hoặc điều kiện trước khi commit.

Thời gian giữ khóa ngắn thường có tác động lớn đến latency hơn việc chỉ đổi fair/non-fair.

## 10. Fairness không đồng nghĩa ưu tiên nghiệp vụ

Fair lock không biết task nào quan trọng hơn. Nó không hiểu:

- Request thanh toán quan trọng hơn request thống kê.
- Người dùng VIP cần được phục vụ trước.
- Task có deadline gần hơn cần chạy trước.
- Writer có mức độ khẩn cấp cao hơn reader.

Fairness quan tâm thứ tự chờ khóa theo chính sách của implementation. Nếu cần ưu tiên nghiệp vụ, hãy đưa quyết định đó vào tầng admission hoặc scheduler trước khi các tác vụ tranh chấp lock.

Không dùng fair lock như một priority queue. Cũng không nên tạo nhiều lock chồng chéo theo từng loại người dùng nếu chưa có mô hình nhất quán về dữ liệu được bảo vệ và thứ tự lấy khóa.

## 11. Reentrancy, downgrade và giới hạn upgrade

`ReentrantReadWriteLock` hỗ trợ reentrancy:

- Luồng đang giữ write lock có thể lấy lại write lock.
- Luồng đang giữ read lock có thể lấy lại read lock.
- Luồng đang giữ write lock có thể lấy read lock, sau đó nhả write lock và tiếp tục giữ read lock. Đây là **lock downgrading**.
- Luồng chỉ đang giữ read lock không thể nâng trực tiếp lên write lock bằng cách chờ `writeLock().lock()`; việc này có thể deadlock vì chính read lock của nó ngăn writer lấy khóa.

Ví dụ downgrade:

~~~java
writeLock.lock();
try {
    updateState();

    // Lấy read lock trước khi nhả write lock.
    readLock.lock();
} finally {
    writeLock.unlock();
}

try {
    readUpdatedState();
} finally {
    readLock.unlock();
}
~~~

Giữa lúc lấy read lock và nhả write lock, không có khoảng trống để writer khác thay đổi dữ liệu. Luồng hiện tại tiếp tục đọc dưới read lock sau khi đã công bố trạng thái cập nhật.

Không cố nâng read lock lên write lock bằng cách giữ read lock rồi gọi `writeLock().lock()`. Nếu cần cập nhật, hãy nhả read lock, lấy write lock rồi kiểm tra lại điều kiện vì trạng thái có thể đã thay đổi trong khoảng chuyển tiếp.

Fairness không thay đổi các quy tắc sở hữu và reentrancy này.

## 12. Fairness không bảo đảm công bằng của bộ lập lịch

Fair `ReentrantReadWriteLock` điều chỉnh thứ tự cấp khóa theo hàng đợi chờ. Nó không điều khiển bộ lập lịch thread của hệ điều hành.

Một luồng có thể được chọn để lấy khóa nhưng vẫn chưa chạy vì:

- CPU đang bận hoặc bị giới hạn quota.
- Thread bị scheduler ưu tiên thấp.
- JVM đang tạm dừng do GC hoặc safepoint.
- Luồng bị block bởi tài nguyên khác sau khi lấy khóa.
- Tác vụ trước đó giữ khóa quá lâu.

Vì vậy, fair lock không phải hệ thống real-time và không bảo đảm “mọi luồng chờ tối đa 100 ms”. Nếu cần deadline, hãy dùng timed acquisition, kiểm tra kết quả timeout và thiết kế fallback nghiệp vụ.

Cũng cần phân biệt fairness với thread priority. `Thread.setPriority()` không phải cách điều khiển thứ tự cấp `ReentrantReadWriteLock`; không dùng thread priority để thay thế chính sách fairness.

## 13. Quan sát mức tranh chấp và thời gian chờ

`ReentrantReadWriteLock` cung cấp các phương thức quan sát hữu ích:

| Phương thức | Ý nghĩa |
|---|---|
| `isFair()` | Cho biết lock có được cấu hình fair không |
| `isWriteLocked()` | Có writer đang giữ write lock hay không |
| `getReadLockCount()` | Ước lượng số read hold hiện tại trên toàn lock |
| `getReadHoldCount()` | Số lần luồng hiện tại giữ read lock |
| `getWriteHoldCount()` | Số lần luồng hiện tại giữ write lock |
| `hasQueuedThreads()` | Có luồng đang chờ lấy lock hay không |
| `getQueueLength()` | Ước lượng số luồng đang chờ |
| `hasQueuedThread(thread)` | Kiểm tra một luồng có đang trong hàng đợi hay không |

Ví dụ ghi metric:

~~~java
int readers = rwLock.getReadLockCount();
boolean writerActive = rwLock.isWriteLocked();
boolean queued = rwLock.hasQueuedThreads();
int waiters = rwLock.getQueueLength();

recordLockMetrics(
    readers,
    writerActive,
    queued,
    waiters
);
~~~

Các số liệu về queue và số reader là quan sát ước lượng tại thời điểm gọi, không phải snapshot nguyên tử và có thể thay đổi ngay sau đó. Dùng để giám sát, chẩn đoán và phân tích xu hướng; không dùng chúng làm điều kiện điều khiển correctness.

### Đo thời gian chờ thực tế

Có thể đo thời gian từ trước khi gọi acquire đến khi lấy được khóa:

~~~java
long start = System.nanoTime();

readLock.lock();
try {
    long waitNanos = System.nanoTime() - start;
    recordReadWaitNanos(waitNanos);

    readSharedState();
} finally {
    readLock.unlock();
}
~~~

Đo tương tự cho writer. Nên ghi nhận riêng:

- Reader wait time và writer wait time.
- Thời gian giữ read lock và write lock.
- Số lần timeout nếu dùng timed `tryLock`.
- Throughput và latency của thao tác nghiệp vụ.
- Tỷ lệ reader/writer và độ dài critical section.

Đo cả phân vị p50, p95, p99 thay vì chỉ trung bình. Một giá trị trung bình thấp có thể che khuất một nhóm writer có thời gian chờ rất cao.

## 14. Cách lựa chọn fair hay non-fair

Có thể dùng các câu hỏi sau để quyết định:

| Câu hỏi | Gợi ý |
|---|---|
| Hệ thống đọc rất nhiều, ghi ít và ưu tiên throughput? | Bắt đầu đo với non-fair |
| Writer có SLO về thời gian chờ và không được bị trì hoãn kéo dài? | Đánh giá fair mode |
| Có reader/writer starvation được quan sát trong production? | Kiểm tra thời gian giữ khóa, tải và thử fair mode |
| Critical section thường xuyên thực hiện I/O? | Rút ngắn vùng khóa trước khi đổi fairness |
| Có dùng `tryLock()` không thời hạn trong fair lock? | Kiểm tra nguy cơ barging |
| Tác vụ có deadline cứng? | Fairness không đủ; cần timed acquisition và fallback |
| Có nhiều loại ưu tiên nghiệp vụ? | Xử lý ở tầng scheduler/admission, không dựa vào fair lock |

Một quy trình hợp lý:

1. Bắt đầu bằng chính sách đơn giản phù hợp workload.
2. Đo read/write wait time dưới tải đại diện.
3. Kiểm tra writer và reader có bị chờ lâu bất thường không.
4. Nếu có dấu hiệu starvation do admission, thử fair mode.
5. So sánh throughput, p95/p99 latency và mức sử dụng CPU.
6. Chọn chính sách dựa trên SLO và kết quả đo.

Không thay đổi fairness giữa lúc lock đang được sử dụng. Chế độ fairness được chọn khi tạo `ReentrantReadWriteLock`; muốn đổi chính sách, cần thay thế đối tượng khóa theo một quy trình chuyển đổi an toàn, bảo đảm mọi luồng dùng cùng một lock mới và không còn truy cập trạng thái qua lock cũ.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ fair lock bảo đảm thời gian chờ tối đa | Hiểu sai fairness thành deadline | Đo wait time và dùng timeout/fallback |
| Nghĩ non-fair luôn ưu tiên reader | Giả định sai thứ tự cấp khóa | Hiểu non-fair là không cam kết thứ tự |
| Dùng fair lock nhưng giữ write lock quá lâu | Reader vẫn bị chặn lâu | Rút ngắn critical section |
| Gọi `tryLock()` không timeout và mong fair order | Có thể barging trước waiter | Dùng timed `tryLock` khi cần tôn trọng fairness |
| Bật fairness vì nghĩ luôn tốt hơn | Throughput có thể giảm | Benchmark cả hai chế độ |
| Chỉ đo thời gian chờ trung bình | Che khuất tail latency | Theo dõi p95/p99 riêng reader và writer |
| Coi fair lock là priority scheduler | Không phản ánh ưu tiên nghiệp vụ | Xử lý ưu tiên ở tầng admission |
| Giữ read lock rồi chờ write lock | Có thể deadlock khi nâng cấp | Nhả read lock, lấy write lock và kiểm tra lại |
| Nghĩ fair lock điều khiển scheduler hệ điều hành | Luồng được chọn vẫn có thể chưa được chạy | Phân biệt lock fairness với thread scheduling |
| Dùng queue introspection để quyết định correctness | Số liệu có thể đã lỗi thời ngay sau khi đọc | Chỉ dùng số liệu quan sát cho monitoring |

## 16. Ví dụ thực hành: so sánh cấu hình và đo thời gian chờ

Ví dụ sau tạo một cache có thể cấu hình fair/non-fair và đo thời gian chờ read lock. Cùng cách đo có thể áp dụng cho write lock:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class MeasuredCache {
    private final ReentrantReadWriteLock rwLock;
    private final Lock readLock;
    private final Lock writeLock;
    private String value;

    MeasuredCache(boolean fair, String initialValue) {
        rwLock = new ReentrantReadWriteLock(fair);
        readLock = rwLock.readLock();
        writeLock = rwLock.writeLock();
        value = initialValue;
    }

    String read() {
        long start = System.nanoTime();

        readLock.lock();
        try {
            long waited = System.nanoTime() - start;
            recordReadWait(waited);
            return value;
        } finally {
            readLock.unlock();
        }
    }

    boolean write(String newValue, long timeoutMillis)
            throws InterruptedException {

        long start = System.nanoTime();

        if (!writeLock.tryLock(timeoutMillis, TimeUnit.MILLISECONDS)) {
            recordWriteTimeout();
            return false;
        }

        try {
            long waited = System.nanoTime() - start;
            recordWriteWait(waited);
            value = newValue;
            return true;
        } finally {
            writeLock.unlock();
        }
    }

    private void recordReadWait(long nanos) {
        // Gửi metric read wait time.
    }

    private void recordWriteWait(long nanos) {
        // Gửi metric write wait time.
    }

    private void recordWriteTimeout() {
        // Ghi nhận timeout để theo dõi.
    }
}
~~~

Khởi tạo hai biến thể để benchmark:

~~~java
MeasuredCache nonFair =
    new MeasuredCache(false, "initial");

MeasuredCache fair =
    new MeasuredCache(true, "initial");
~~~

Để phép so sánh có ý nghĩa, hãy dùng cùng dữ liệu, tỷ lệ reader/writer, thời gian xử lý và tải producer. Chạy đủ lâu để quan sát tail latency; không kết luận từ một lần chạy ngắn hoặc một thứ tự log.

Ví dụ chỉ minh họa cách đo wait time và timeout. Các hàm metric cần được nối với hệ thống quan sát thực tế; tránh ghi log đồng bộ trong critical section vì chính việc ghi log có thể làm thay đổi thời gian giữ khóa.

## 17. Bài tập tự kiểm tra

### Bài 1 — Chế độ mặc định

`new ReentrantReadWriteLock()` tạo fair hay non-fair lock?

**Đáp án:** Non-fair. Muốn yêu cầu fair mode, truyền `true` vào constructor.

### Bài 2 — Writer starvation

Một hệ thống có reader liên tục đến, writer đang chờ. Vì sao non-fair mode có thể khiến writer chờ rất lâu?

**Đáp án:** Reader mới có thể chen vào trước waiter cũ theo chính sách non-fair, khiến write lock chưa có khoảng trống để được cấp.

### Bài 3 — Fair mode bảo đảm điều gì?

Fair `ReentrantReadWriteLock` có bảo đảm mọi luồng được chạy trong một thời gian cố định không?

**Đáp án:** Không. Nó cố gắng cấp khóa theo thứ tự chờ gần FIFO, có thể cấp một nhóm reader cùng lúc. Thread scheduler và thời gian giữ khóa vẫn ảnh hưởng thời điểm thực thi.

### Bài 4 — tryLock

Fair lock có waiter đang chờ. Một luồng mới gọi `tryLock()` không timeout. Nó có thể lấy khóa trước waiter không?

**Đáp án:** Có. Untimed `tryLock()` không tuân theo fairness và có thể barging. Dùng overload có timeout nếu cần tuân thủ chính sách fair.

### Bài 5 — Throughput

Vì sao fair mode có thể giảm throughput?

**Đáp án:** Nó hạn chế luồng mới chen vào và phải tôn trọng thứ tự waiter gần FIFO. Điều này có thể làm giảm tính linh hoạt, tăng thời gian chờ của request mới và tăng chi phí điều phối.

### Bài 6 — Critical section

Một writer giữ write lock trong lúc gọi API network mất hai giây. Bật fair mode có làm reader hết phải chờ hai giây không?

**Đáp án:** Không. Fairness không buộc owner nhả khóa. Cần xem xét đưa I/O ra ngoài vùng khóa hoặc giảm thời gian giữ write lock nếu invariant cho phép.

### Bài 7 — Reader to writer upgrade

Một luồng đang giữ read lock rồi gọi `writeLock().lock()`. Có thể nâng cấp an toàn trực tiếp không?

**Đáp án:** Không nên. Read lock của chính luồng vẫn ngăn writer lấy khóa, nên có thể deadlock. Nhả read lock, lấy write lock rồi kiểm tra lại điều kiện.

### Bài 8 — Chọn metric

Chỉ số nào giúp phát hiện writer starvation tốt hơn: throughput tổng hay writer wait time p99?

**Đáp án:** Writer wait time p99 thể hiện trực tiếp tail latency của writer. Vẫn cần xem throughput, reader wait time và thời gian giữ khóa để hiểu nguyên nhân.

## 18. Ghi nhớ khi áp dụng trong Java hiện đại

**Fairness của `ReentrantReadWriteLock` quyết định cách các luồng đang tranh chấp được cấp read/write lock.** Constructor mặc định dùng non-fair mode, thường có throughput cao hơn nhưng không cam kết thứ tự chờ; trong tải liên tục, reader hoặc writer có thể bị trì hoãn lâu. Fair mode cố gắng phục vụ theo thứ tự chờ gần FIFO và có thể cấp cả nhóm reader đứng trước writer, giúp giảm nguy cơ starvation do barging.

Fair mode không bảo đảm deadline, không điều khiển bộ lập lịch hệ điều hành và không khắc phục critical section dài. `tryLock()` không timeout có thể bỏ qua fairness; dùng overload có timeout nếu cần tôn trọng hàng đợi. Đo riêng read/write wait time, thời gian giữ khóa, throughput và p95/p99 latency trước khi chọn chính sách.

Chọn fair hay non-fair dựa trên yêu cầu phục vụ reader/writer và số liệu workload. Giữ vùng khóa ngắn, tránh I/O khi đang giữ khóa, không cố nâng read lock lên write lock và không dùng fairness như cơ chế ưu tiên nghiệp vụ. Đây là các nguyên tắc để dùng ReadWriteLock an toàn và dự đoán được trong Java hiện đại.
