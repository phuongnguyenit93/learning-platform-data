# Phát hiện luồng chờ khóa và deadlock trong phạm vi được hỗ trợ

## 1. Phân biệt chờ khóa với deadlock

Một thread chờ khóa chưa chắc đã bị deadlock. Trong ứng dụng đa luồng, việc một thread tạm dừng để chờ monitor, condition, kết quả tác vụ hoặc I/O là hành vi bình thường. Deadlock xảy ra khi một nhóm thread tạo thành chu trình phụ thuộc: mỗi thread giữ một tài nguyên và chờ tài nguyên do thread khác trong chu trình nắm giữ, khiến không thread nào có thể tiếp tục.

Ví dụ hai thread:

- Thread A giữ monitor của đối tượng account và chờ monitor inventory.
- Thread B giữ monitor inventory và chờ monitor account.

Nếu cả hai tiếp tục chờ, không thread nào có thể lấy được monitor còn thiếu để thoát khỏi vùng tới hạn.

Một thread ở trạng thái BLOCKED hoặc WAITING chỉ là dấu hiệu cần điều tra. Muốn kết luận deadlock, cần xem quan hệ giữa thread đang chờ, lock mà nó cần và thread đang sở hữu lock đó.

## 2. Đọc trạng thái thread đúng cách

`Thread.State` mô tả trạng thái quan sát được của thread Java:

| Trạng thái | Ý nghĩa | Có tự chứng minh deadlock không? |
| --- | --- | --- |
| `NEW` | Đã tạo nhưng chưa start | Không |
| `RUNNABLE` | Đang chạy hoặc sẵn sàng chạy trong JVM; có thể đang chờ tài nguyên hệ điều hành | Không |
| `BLOCKED` | Đang chờ lấy intrinsic monitor để vào hoặc vào lại khối/phương thức synchronized | Không |
| `WAITING` | Chờ vô thời hạn một hành động của thread khác, ví dụ Object.wait(), Thread.join() hoặc LockSupport.park() | Không |
| `TIMED_WAITING` | Chờ có thời hạn, ví dụ sleep, timed wait, timed join hoặc timed park | Không |
| `TERMINATED` | Đã kết thúc | Không |

BLOCKED có nghĩa cụ thể là chờ intrinsic monitor. Khi thread chờ ReentrantLock, nó thường được park và có thể hiện là WAITING hoặc TIMED_WAITING. Vì vậy, chỉ lọc BLOCKED sẽ bỏ sót một số tình huống chờ khóa.

Object.wait() còn có ngữ nghĩa đặc biệt: thread phải sở hữu monitor trước khi gọi, sau đó nhả monitor và chờ notification, timeout hoặc interruption. Khi được đánh thức, nó phải lấy lại monitor trước khi tiếp tục. Một thread đang WAITING trong Object.wait() không mặc nhiên giữ monitor mà nó đã wait trên đó.

## 3. ThreadMXBean: API giám sát thread của JVM

JDK cung cấp ThreadMXBean trong package java.lang.management. Có thể lấy bean của JVM hiện tại bằng:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();
```

ThreadMXBean cho phép:

- Lấy số lượng thread hiện tại và số thread cực đại đã ghi nhận.
- Lấy trạng thái, stack trace, lock owner và thông tin khóa của thread.
- Kiểm tra khả năng theo dõi object monitor và ownable synchronizer của JVM.
- Phát hiện chu trình deadlock trong các loại khóa mà implementation hỗ trợ.
- Theo dõi thời gian blocked/waited nếu contention monitoring được hỗ trợ và bật.

Đây là API quản trị và chẩn đoán. Không dùng kết quả phát hiện deadlock làm cơ chế đồng bộ hóa nghiệp vụ hoặc làm điều kiện quyết định thread nào được phép chạy.

## 4. Hai mức phát hiện deadlock

ThreadMXBean có hai phương thức cần phân biệt:

| API | Phạm vi phát hiện | Mốc API |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Chu trình deadlock liên quan đến intrinsic object monitors (synchronized) | Java 5 |
| `findDeadlockedThreads()` | Chu trình liên quan đến object monitors và ownable synchronizers | Java 6 |

Ownable synchronizer là loại đồng bộ có một thread sở hữu độc quyền, ví dụ các lock dựa trên AbstractQueuedSynchronizer như ReentrantLock và lock của ReentrantReadWriteLock.

Nếu ứng dụng dùng ReentrantLock, findDeadlockedThreads() là lựa chọn bao quát hơn findMonitorDeadlockedThreads(). API này vẫn không phát hiện mọi dạng chờ trong ứng dụng. Ví dụ, phụ thuộc vòng giữa các Future, semaphore, CountDownLatch, message queue, database lock hoặc tài nguyên bên ngoài có thể không được biểu diễn thành chu trình monitor/ownable synchronizer mà ThreadMXBean nhận diện.

Cần kiểm tra khả năng của JVM trước khi yêu cầu thông tin:

```java
boolean monitorsSupported =
        threadMXBean.isObjectMonitorUsageSupported();
boolean synchronizersSupported =
        threadMXBean.isSynchronizerUsageSupported();
```

Nếu implementation không hỗ trợ loại usage cần thiết, thao tác yêu cầu thông tin tương ứng có thể ném UnsupportedOperationException. Ghi nhận giới hạn đó trong kết quả giám sát thay vì kết luận rằng không có deadlock.

## 5. Phát hiện monitor deadlock

findMonitorDeadlockedThreads() trả về ID các thread tạo thành chu trình chờ intrinsic monitor; trả null nếu không tìm thấy:

```java
long[] deadlockedIds =
        threadMXBean.findMonitorDeadlockedThreads();

if (deadlockedIds == null) {
    System.out.println("No monitor deadlock detected");
} else {
    for (int i = 0; i < deadlockedIds.length; i++) {
        System.out.println(
                "Deadlocked thread id=" + deadlockedIds[i]);
    }
}
```

Phương thức này phù hợp khi cần tương thích với phạm vi API Java 5 và ứng dụng chủ yếu dùng synchronized. Nó không đủ để kiểm tra deadlock có liên quan đến ownable synchronizer.

## 6. Phát hiện deadlock gồm cả ownable synchronizer

Trên JVM hỗ trợ object monitor usage và synchronizer usage, dùng findDeadlockedThreads():

```java
long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds == null) {
    System.out.println("No supported lock deadlock detected");
} else {
    System.out.println(
            "Detected deadlocked threads: " + deadlockedIds.length);
}
```

Phương thức này bao gồm deadlock trên intrinsic monitor và ownable synchronizer. Nó hữu ích trong ứng dụng dùng đồng thời synchronized, ReentrantLock hoặc ReentrantReadWriteLock.

Trước khi gọi, nên kiểm tra:

```java
if (!threadMXBean.isObjectMonitorUsageSupported()
        || !threadMXBean.isSynchronizerUsageSupported()) {
    throw new UnsupportedOperationException(
            "JVM does not support full deadlock monitoring");
}
```

Nếu chỉ một loại usage được hỗ trợ, có thể chọn findMonitorDeadlockedThreads() khi object monitor usage được hỗ trợ và báo rõ rằng ownable synchronizer chưa được bao phủ. Không diễn giải kết quả monitor-only thành kết luận không có deadlock ở toàn ứng dụng.

## 7. Lấy stack trace, lock owner và thông tin khóa

Khi phát hiện ID đáng ngờ, cần lấy thông tin để hiểu thread đang ở đâu và đang chờ ai. ThreadInfo có các dữ liệu quan trọng:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `getThreadName()` / `getThreadId()` | Tên và ID thread |
| `getThreadState()` | Trạng thái tại thời điểm snapshot |
| `getStackTrace()` | Stack trace của thread |
| `getLockInfo()` | Lock mà thread đang chờ |
| `getLockOwnerId()` / `getLockOwnerName()` | Thread sở hữu lock đang chờ, nếu xác định được |
| `getLockedMonitors()` | Các intrinsic monitor thread đang giữ, nếu được yêu cầu và hỗ trợ |
| `getLockedSynchronizers()` | Các ownable synchronizer thread đang giữ, nếu được yêu cầu và hỗ trợ |

ThreadInfo là snapshot tại một thời điểm. Thread có thể đổi trạng thái hoặc kết thúc ngay sau khi lấy snapshot; do đó thông tin có thể không còn phản ánh trạng thái hiện tại khi bạn đọc log.

## 8. Thu thập snapshot đầy đủ cho các thread deadlock

Ví dụ sau dùng API dumpAllThreads(boolean, boolean, int) có từ JDK 10 để lấy stack trace cùng thông tin monitor và synchronizer, rồi lọc những ID được phát hiện:

```java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashSet;
import java.util.Set;

static void reportDeadlocks(ThreadMXBean bean) {
    if (!bean.isObjectMonitorUsageSupported()
            || !bean.isSynchronizerUsageSupported()) {
        System.out.println(
                "Full monitor/synchronizer details are unsupported");
        return;
    }

    long[] deadlockedIds = bean.findDeadlockedThreads();
    if (deadlockedIds == null) {
        System.out.println("No supported lock deadlock detected");
        return;
    }

    Set<Long> deadlockedSet = new HashSet<Long>();
    for (int i = 0; i < deadlockedIds.length; i++) {
        deadlockedSet.add(Long.valueOf(deadlockedIds[i]));
    }

    ThreadInfo[] snapshot = bean.dumpAllThreads(true, true, 64);
    for (int i = 0; i < snapshot.length; i++) {
        ThreadInfo info = snapshot[i];
        if (info == null
                || !deadlockedSet.contains(
                        Long.valueOf(info.getThreadId()))) {
            continue;
        }

        System.out.println(info.toString());

        MonitorInfo[] monitors = info.getLockedMonitors();
        for (int j = 0; j < monitors.length; j++) {
            MonitorInfo monitor = monitors[j];
            System.out.println(
                    "  monitor=" + monitor
                    + ", lockedStackDepth="
                    + monitor.getLockedStackDepth());
        }

        LockInfo[] synchronizers = info.getLockedSynchronizers();
        for (int j = 0; j < synchronizers.length; j++) {
            System.out.println(
                    "  ownableSynchronizer=" + synchronizers[j]);
        }
    }
}

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
reportDeadlocks(bean);
```

dumpAllThreads(true, true, 64) giới hạn stack trace ở tối đa 64 frame và yêu cầu thông tin monitor/synchronizer. Đây là API JDK 10 trở lên. Nếu phải hỗ trợ JDK cũ hơn, dùng overload tương ứng được hỗ trợ bởi runtime hoặc lấy ThreadInfo theo ID với stack depth; khi đó cần ghi rõ thông tin monitor/synchronizer nào không thu thập được.

Giữa lúc findDeadlockedThreads() và dumpAllThreads() chạy, trạng thái thread có thể thay đổi. Một thread trong danh sách có thể kết thúc trước snapshot; ngược lại, snapshot có thể ghi nhận trạng thái mới. Khi điều tra sự cố, lưu thời điểm lấy mẫu và cân nhắc thu thập thêm một thread dump để đối chiếu.

## 9. Cách đọc một chu trình deadlock

Một báo cáo deadlock hữu ích phải giúp lần theo chu trình:

1. Xác định thread A đang chờ lock nào.
2. Đọc getLockOwnerId() để tìm thread sở hữu lock đó.
3. Xem thread owner đang giữ lock nào và chờ lock nào tiếp theo.
4. Lặp lại đến khi quay về thread ban đầu.
5. Đối chiếu stack trace để tìm vị trí code đã lấy lock và vị trí đang chờ lock.

Ví dụ minh họa:

```text
Thread-A:
  - waiting to lock: InventoryLock
  - lock owner: Thread-B
  - currently holds: AccountLock

Thread-B:
  - waiting to lock: AccountLock
  - lock owner: Thread-A
  - currently holds: InventoryLock
```

Chu trình Thread-A → Thread-B → Thread-A cho thấy hai thread phụ thuộc lẫn nhau. Khi đọc báo cáo thực tế, cần kiểm tra object/lock identity và stack frame, không chỉ dựa vào tên lớp lock vì nhiều instance có thể cùng lớp.

## 10. Thread dump bằng jcmd

Khi cần chẩn đoán một JVM đang chạy, jcmd là công cụ JDK hiện đại để yêu cầu thread dump:

```bash
jcmd <pid> Thread.print -l
```

<pid> là process ID của JVM cần kiểm tra. Tùy hệ điều hành và quyền truy cập, lệnh phải chạy dưới user có quyền attach phù hợp. Tùy chọn -l yêu cầu thông tin lock bổ sung trong thread dump.

Khi đọc kết quả:

- Tìm phần mô tả deadlock mà JVM phát hiện.
- Đọc thread name, state và stack trace.
- Tìm lock đang chờ và lock đang được giữ.
- Với java.util.concurrent locks, xem thông tin ownable synchronizer nếu dump có cung cấp.
- Đối chiếu các thread trong cùng chu trình.

Không chạy lệnh dump liên tục với tần suất cao trong production. Thread dump lớn có thể tạo lượng log đáng kể và bản thân việc thu thập cũng có chi phí.

## 11. Theo dõi lock contention theo thời gian

Deadlock thường làm một nhóm thread ngừng tiến triển, nhưng contention thông thường cũng có thể làm độ trễ tăng cao mà không tạo chu trình. ThreadMXBean cung cấp blocked time và waited time nếu JVM hỗ trợ contention monitoring.

Kiểm tra và bật tính năng khi cần:

```java
if (bean.isThreadContentionMonitoringSupported()) {
    if (!bean.isThreadContentionMonitoringEnabled()) {
        bean.setThreadContentionMonitoringEnabled(true);
    }
}
```

getBlockedTime() và getWaitedTime() trong ThreadInfo là số mili giây tích lũy theo thread khi contention monitoring được bật; nếu không được hỗ trợ hoặc chưa bật, giá trị có thể là -1. Đây là chỉ số chẩn đoán, không phải thời gian đo chính xác cho từng request.

Bật monitoring có thể tạo overhead tùy JVM và workload. Đánh giá chi phí trước khi bật thường trực, đặc biệt ở hệ thống có nhiều thread.

## 12. Java Flight Recorder và công cụ quan sát

Java Flight Recorder (JFR) có thể ghi lại các sự kiện liên quan đến chờ khóa và park, hữu ích khi cần xem contention theo timeline thay vì chỉ chụp một thời điểm:

- jdk.JavaMonitorEnter: thời gian chờ khi vào intrinsic monitor.
- jdk.JavaMonitorWait: các lần thread gọi Object.wait().
- jdk.ThreadPark: các lần thread park, thường gặp trong cơ chế đồng bộ của java.util.concurrent.

Có thể bắt đầu một recording ngắn bằng jcmd trên JDK có hỗ trợ JFR:

```bash
jcmd <pid> JFR.start name=LockInvestigation settings=profile duration=60s filename=locks.jfr
```

Mở file recording bằng Java Mission Control để lọc theo thread, loại event, thời gian chờ và stack trace. Tên event và cấu hình recording phụ thuộc JDK/version; kiểm tra danh sách event có trong runtime mục tiêu.

JFR giúp phát hiện lock contention kéo dài, thread park và các vùng code thường xuyên chờ. Nó không thay thế việc phân tích chu trình deadlock bằng ThreadMXBean hoặc thread dump.

## 13. Phạm vi giới hạn của deadlock detection

Các API phát hiện deadlock của ThreadMXBean tập trung vào:

- Intrinsic object monitors, thường xuất hiện từ synchronized.
- Ownable synchronizers được JVM nhận diện, ví dụ một số lock độc quyền của java.util.concurrent.

Chúng không phải bộ phân tích toàn bộ dependency graph của ứng dụng. Một số tình huống có thể làm hệ thống ngừng tiến triển nhưng không xuất hiện trong kết quả:

- Hai tác vụ chờ kết quả Future của nhau.
- Thread chờ CountDownLatch mà không còn thread nào đếm xuống.
- Semaphore không được release.
- Deadlock giữa transaction/database lock ở hệ quản trị dữ liệu.
- Thread chờ phản hồi từ remote service hoặc message queue.
- Vòng phụ thuộc logic qua callback, executor hoặc resource pool.

Trong các trường hợp đó, kết hợp thread dump, log correlation ID, metrics của executor, tracing, database diagnostics và JFR. Đừng diễn giải findDeadlockedThreads() == null thành “ứng dụng chắc chắn không deadlock”.

## 14. Từ phát hiện đến khắc phục

Khi đã tìm thấy chu trình, ưu tiên sửa quy tắc lấy khóa:

- Quy định thứ tự lock toàn cục và tuân thủ ở mọi đường code.
- Giảm thời gian giữ lock; không gọi remote service hoặc thực hiện I/O chậm trong vùng đang giữ lock nếu tránh được.
- Tránh lồng nhiều lock khi không cần thiết.
- Với Lock, cân nhắc tryLock(timeout, unit) để giới hạn thời gian chờ và có đường xử lý khi không lấy được lock.
- Với thao tác cần hủy, cân nhắc lockInterruptibly() và thiết kế xử lý interruption đúng cách.
- Xem lại ownership và vòng đời tài nguyên để bảo đảm lock luôn được release trong finally hoặc try/finally tương ứng.

Ví dụ giới hạn thời gian chờ:

```java
if (lock.tryLock(500, TimeUnit.MILLISECONDS)) {
    try {
        updateAccount();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
```

Timeout không tự sửa được deadlock; nó tạo cơ hội để tác vụ thoát khỏi chờ vô hạn và xử lý lỗi có kiểm soát. Cần đánh giá tính nhất quán dữ liệu trước khi retry.

Không cố giết thread bằng API dừng thread không an toàn. Không thể giải phóng monitor đang giữ một cách an toàn bằng cách ép thread dừng; sửa thứ tự khóa và thiết kế vùng tới hạn mới là biện pháp bền vững.

## 15. Quy trình giám sát thực tế

Một quy trình vận hành có thể thực hiện theo các bước:

1. Theo dõi số thread, tỷ lệ BLOCKED, thời gian chờ và độ trễ của executor.
2. Khi có dấu hiệu bất thường, lấy thread dump bằng jcmd <pid> Thread.print -l.
3. Gọi ThreadMXBean.findDeadlockedThreads() nếu cần xác nhận chu trình monitor/ownable synchronizer trong JVM.
4. Lấy ThreadInfo, lock owner và stack trace của các thread liên quan.
5. Nếu chưa có chu trình nhưng contention cao, ghi JFR để xem monitor enter/wait và thread park theo thời gian.
6. Đối chiếu stack trace với lock ordering và code path để tìm nguyên nhân.
7. Sau khi sửa, chạy lại workload cạnh tranh và kiểm tra không còn chu trình hoặc contention vượt ngưỡng.

Nên ghi timestamp, PID, JVM version, thread ID/name, trạng thái, lock owner, stack trace và loại công cụ đã thu thập. Che dữ liệu nhạy cảm có thể xuất hiện trong argument, tên thread hoặc stack/log context trước khi chia sẻ báo cáo.

## 16. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Coi mọi thread BLOCKED là deadlock | Có thể chỉ là contention ngắn hạn | Kiểm tra chu trình owner → waiter |
| Coi mọi thread WAITING là deadlock | Thread có thể đang chờ notification hoặc tác vụ hợp lệ | Đọc stack trace và lock owner |
| Chỉ gọi findMonitorDeadlockedThreads() khi dùng ReentrantLock | Phương thức này chỉ xét object monitor | Dùng findDeadlockedThreads() khi synchronizer usage được hỗ trợ |
| Xem kết quả null là không có mọi loại deadlock | API không thấy mọi dependency ngoài monitor/ownable synchronizer | Kết hợp thread dump, JFR, executor và resource diagnostics |
| Bỏ qua support flags | JVM/provider có thể không hỗ trợ đầy đủ | Kiểm tra isObjectMonitorUsageSupported() và isSynchronizerUsageSupported() |
| Chỉ xem tên lớp lock | Nhiều instance có cùng tên lớp | Đọc lock identity, owner và stack frame |
| Lấy snapshot rồi giả định trạng thái không đổi | Thread có thể đã tiến triển hoặc kết thúc | Ghi thời điểm, lấy thêm dump để đối chiếu |
| Bật contention monitoring mà không đo overhead | Có thể ảnh hưởng workload | Đánh giá và bật theo nhu cầu |
| Dùng JFR như bộ xác nhận deadlock duy nhất | JFR cho thấy event contention, không thay thế chu trình lock | Kết hợp ThreadMXBean/thread dump |
| Chờ lock vô hạn trong code nghiệp vụ | Có thể làm request hoặc worker treo | Dùng timeout/cancellation khi phù hợp |
| Cố dừng thread để giải phóng lock | Có thể làm hỏng invariant và dữ liệu | Sửa lock ordering, vùng tới hạn và lifecycle |

## 17. Bài tập tự kiểm tra

### Bài 1: BLOCKED

Một thread ở trạng thái BLOCKED có chắc đang deadlock không?

**Đáp án:** Không. Nó đang chờ intrinsic monitor; cần xác định owner và xem có chu trình chờ khóa hay không.

### Bài 2: WAITING với ReentrantLock

Vì sao thread chờ ReentrantLock có thể không ở trạng thái BLOCKED?

**Đáp án:** Cơ chế lock có thể park thread qua LockSupport, khiến thread ở WAITING hoặc TIMED_WAITING.

### Bài 3: Hai API phát hiện

findMonitorDeadlockedThreads() khác findDeadlockedThreads() ở điểm nào?

**Đáp án:** API đầu phát hiện chu trình intrinsic monitor; API sau bao gồm cả ownable synchronizer nếu JVM hỗ trợ.

### Bài 4: ReentrantLock

Ứng dụng dùng ReentrantLock và cần phát hiện chu trình. Nên ưu tiên API nào?

**Đáp án:** findDeadlockedThreads(), sau khi kiểm tra monitor và synchronizer usage được hỗ trợ.

### Bài 5: Kết quả null

findDeadlockedThreads() trả null. Có thể kết luận không có dependency deadlock giữa Future và CountDownLatch không?

**Đáp án:** Không. Các dependency này nằm ngoài phạm vi chu trình monitor/ownable synchronizer mà API phát hiện.

### Bài 6: ThreadInfo

Trường nào giúp tìm thread đang sở hữu lock mà một thread khác chờ?

**Đáp án:** getLockOwnerId() và getLockOwnerName(), kết hợp getLockInfo() và stack trace.

### Bài 7: JFR

Event jdk.ThreadPark hữu ích trong trường hợp nào?

**Đáp án:** Quan sát thread park, thường gặp trong các cơ chế đồng bộ và chờ của java.util.concurrent; cần đối chiếu thêm để kết luận nguyên nhân.

### Bài 8: Khắc phục

Một deadlock xuất phát từ hai đoạn code lấy hai lock theo thứ tự ngược nhau. Cách sửa bền vững là gì?

**Đáp án:** Thiết lập thứ tự lấy lock thống nhất trên mọi code path, giảm thời gian giữ lock và bổ sung timeout/cancellation phù hợp.

## 18. Tài liệu đối chiếu

- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): phát hiện deadlock, trạng thái thread, contention monitoring và thread dump.
- [Java SE 25 API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): lock owner, stack trace, monitor và synchronizer đang giữ.
- [Java SE 25 API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): lấy platform MXBean.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock, timed tryLock và interruptible acquisition.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark và cơ chế hỗ trợ đồng bộ.
- [Java launcher tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): gửi lệnh chẩn đoán đến JVM đang chạy.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api-programmers-guide.pdf): ghi và phân tích sự kiện runtime.

**Ghi nhớ:** BLOCKED/WAITING là trạng thái chờ, chưa đủ kết luận deadlock. Dùng findMonitorDeadlockedThreads() cho chu trình intrinsic monitor và findDeadlockedThreads() để bao gồm ownable synchronizer khi JVM hỗ trợ. Đọc ThreadInfo, lock owner và stack trace để lần theo chu trình; kết hợp jcmd/JFR cho contention và các dependency nằm ngoài phạm vi API phát hiện.
