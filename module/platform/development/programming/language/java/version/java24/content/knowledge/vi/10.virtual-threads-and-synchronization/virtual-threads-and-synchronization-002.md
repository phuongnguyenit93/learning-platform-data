# Ôn mô hình carrier, mount, unmount và nguyên nhân pinning trước Java 24

## 1. Vì sao cần hiểu cơ chế cũ khi làm việc với JDK mới?

**Virtual threads** giúp viết chương trình xử lý nhiều yêu cầu I/O đồng thời theo lối *mỗi tác vụ một thread*, mà không cần dành một OS thread cố định cho mỗi yêu cầu. Chúng đã trở thành tính năng **chính thức từ Java 21 (JEP 444)**. Tuy nhiên, từ **JDK 21 đến JDK 23**, một giới hạn của triển khai khiến virtual thread đang chạy trong `synchronized` có thể bị **pinning** vào platform thread khi gặp thao tác blocking. Đây là kiến thức quan trọng để phân tích benchmark, thread dump và lời khuyên tối ưu hóa trong tài liệu cũ.

**Từ JDK 24, JEP 491 — Synchronize Virtual Threads without Pinning — đã loại bỏ nguyên nhân pinning gắn với Java monitor trong `synchronized`.** Thay đổi này thuộc runtime, **không phải preview** và không yêu cầu sửa cú pháp hay bật `--enable-preview`. Các trường hợp khác, nhất là native/foreign code, vẫn có thể giữ carrier. Tài liệu JDK 24 và JDK 27 đều xác nhận giới hạn còn lại. Vì vậy, một quy tắc như “cứ có `synchronized` thì phải chuyển sang `ReentrantLock` để cứu virtual threads” đã **không còn là khuyến nghị chung cho JDK 24+**.

Bài này thuộc chương **Virtual thread và synchronized** của module **JAVA_VERSION_JAVA24**. Trọng tâm là **ôn lại mô hình carrier, mount, unmount và nguyên nhân pinning trước Java 24**, rồi kết nối với quyết định dùng JDK mới, kiểm thử và nâng cấp hiện nay. Sau bài học, bạn có thể:

1. Phân biệt virtual thread, platform thread và carrier; mô tả một lần **mount → unmount → remount**.
2. Giải thích vì sao trong JDK 21–23, blocking khi đang giữ monitor có thể làm giảm khả năng xử lý của virtual-thread scheduler.
3. Phân biệt **pinning**, **monitor contention**, **blocking I/O**, **CPU saturation** và **giới hạn kết nối đến dịch vụ ngoài**.
4. Nêu đúng thay đổi của JEP 491 trong JDK 24, những tình huống vẫn có thể giữ carrier và cách chẩn đoán bằng JFR.
5. Thử một ví dụ có các monitor **khác nhau** để so sánh hai thế hệ JDK, sau đó đưa ra lựa chọn kỹ thuật phù hợp cho ứng dụng hiện đại.

**Tài liệu nguồn:** [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444), [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491), [Oracle JDK 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html), [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html), [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

## 2. Virtual thread, platform thread và carrier là ba vai trò khác nhau

### 2.1. Platform thread là đơn vị được hệ điều hành lập lịch

Một **platform thread** là đối tượng `java.lang.Thread` gắn với một OS thread. Hệ điều hành quyết định khi nào OS thread được chạy trên CPU; stack và các tài nguyên gắn với OS thread khiến việc có rất nhiều platform thread đồng thời trở nên tốn kém. Trong chương trình *thread-per-request* dùng platform threads, mỗi yêu cầu đang chờ mạng hoặc database thường vẫn giữ OS thread của nó trong thời gian chờ.

### 2.2. Virtual thread vẫn là `Thread`, nhưng được JVM lập lịch

Một **virtual thread** cũng là đối tượng `java.lang.Thread`, có danh tính, stack trace, cơ chế interrupt và ngữ nghĩa đồng bộ hóa của Java. Điểm khác là JVM có thể **tạm ngừng virtual thread, lưu trạng thái thực thi của nó và chạy virtual thread khác trên OS thread sẵn có**. Trong triển khai HotSpot thông thường, các platform thread đang chạy virtual threads được gọi là **carrier threads**, do scheduler quản lý (thường liên quan đến `ForkJoinPool`).

**Carrier không phải tên gọi khác của virtual thread.** Một carrier có thể lần lượt chạy nhiều virtual threads; một virtual thread cũng có thể chạy trên những carrier khác nhau giữa các lần tiếp tục. Trong một thời điểm thực thi mã Java, virtual thread được gắn với một carrier, không đồng thời chạy trên hai carrier.

```mermaid
flowchart TD
    A[Virtual thread V1: ready] --> B[Mount V1 lên carrier C1]
    B --> C[Thực thi Java trên OS thread của C1]
    C --> D{Thao tác chặn có hỗ trợ unmount?}
    D -->|Có và không bị pin| E[Unmount V1: lưu trạng thái chờ]
    E --> F[Carrier C1 rảnh, nhận V2]
    E --> G[I/O hoàn thành hoặc V1 được đánh thức]
    G --> H[Mount lại V1 lên carrier khả dụng C1 hoặc C2]
    H --> C
    D -->|Không, carrier bị giữ| I[V1 chờ cùng C1]
    I --> J[C1 chưa thể chạy V2]
```

Đây là **mô hình khái niệm**, không phải cam kết rằng *mọi* lệnh blocking đều unmount hoặc việc remount sẽ dùng carrier khác. Cách lập lịch là chi tiết triển khai và phụ thuộc tình huống blocking, hệ điều hành, JDK và các native frames trên stack.

### 2.3. Mount và unmount diễn ra thế nào?

Một vòng đời đơn giản:

1. Chương trình tạo V1 bằng `Thread.ofVirtual().start(task)` hoặc `Executors.newVirtualThreadPerTaskExecutor()`.
2. Khi V1 sẵn sàng chạy, scheduler **mount** V1 lên carrier C1. Mã Java của tác vụ thực thi trên OS thread đứng sau C1.
3. V1 gọi một thao tác chờ có hỗ trợ cơ chế của virtual threads, ví dụ phần lớn socket I/O blocking. JVM có thể **unmount** V1, giữ lại trạng thái chờ của virtual thread rồi cho C1 chạy V2.
4. Khi dữ liệu đến hoặc tác vụ được đánh thức, V1 trở lại trạng thái runnable và được **remount** lên carrier còn trống, có thể là C1 hoặc C2.
5. V1 tiếp tục thực thi **trong cùng danh tính `Thread`**. `Thread.currentThread()` trong tác vụ vẫn trả về **V1**, không phải một virtual thread mới chỉ vì carrier đã thay đổi.

**Ví dụ đầu tiên, không cần preview trên JDK 21 trở lên:**

```java
public class VirtualThreadBasics {
    public static void main(String[] args) throws InterruptedException {
        Thread virtual = Thread.ofVirtual().name("request-1").start(() -> {
            System.out.println(Thread.currentThread());
            try {
                Thread.sleep(150);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
            System.out.println("isVirtual=" + Thread.currentThread().isVirtual());
        });
        virtual.join();
    }
}
```

`Thread.sleep(150)` trong một virtual thread bình thường thường cho phép unmount. **Đầu ra không chứng minh được V1 đã chạy trên carrier nào**, cũng không bảo đảm thứ tự thời gian chính xác của scheduler. Mục đích ví dụ là nhìn thấy danh tính virtual thread và cú pháp API chuẩn.

## 3. Chính xác pinning là gì?

**Pinning** là tình huống virtual thread **không thể unmount khỏi carrier tại điểm mà nó cần chờ**, khiến platform thread đứng sau carrier vẫn bị chiếm giữ cho tới khi thao tác kết thúc. Số virtual threads có thể rất lớn, nhưng **carrier vẫn là OS threads hữu hạn**, nên nhiều lần pinning kéo dài có thể giảm throughput hoặc làm độ trễ tăng mạnh.

Hãy phân biệt các thuật ngữ dễ nhầm:

| Hiện tượng | Carrier có thể chạy tác vụ khác? | Hậu quả chính |
| --- | --- | --- |
| V1 chờ socket I/O có hỗ trợ unmount | Thường **có**, sau khi V1 unmount | Sử dụng OS threads hiệu quả khi nhiều yêu cầu đang chờ |
| V1 chờ nhưng **bị pinning** | **Không**, khi vẫn phải chờ cùng carrier | Carrier bị giữ, có thể làm virtual-thread scheduler thiếu worker |
| V1 đang tính toán CPU liên tục | **Không**, trong thời gian V1 đang dùng carrier | CPU / thời gian chạy bị chiếm; **không tự động là pinning** |
| V1 và V2 cùng tranh một monitor | Chỉ một bên được vào critical section | **Lock contention/serialization** theo hợp đồng khóa; có thể xảy ra trên mọi JDK |
| Nhiều tác vụ chờ semaphore/connection pool | Tùy thao tác chờ và cách triển khai | Giới hạn tài nguyên bên ngoài; không thể kết luận do pinning |

> **Điểm cần nhớ:** Việc một virtual thread **đang giữ `synchronized`** không tự là một sự cố hiệu năng. Ở JDK 21–23, tác hại nghiêm trọng xuất hiện khi nó **thực hiện blocking thường xuyên hoặc đủ lâu trong khi còn ở monitor**. Một critical section tính toán ngắn, chỉ thao tác trong bộ nhớ, thường không phải vấn đề của pinning.

## 4. Vì sao `synchronized` từng làm pin carrier trên JDK 21–23?

### 4.1. Monitor từng gắn với danh tính carrier

Trong mô hình HotSpot trước JEP 491, các Java object monitors được quản lý theo cách gắn quyền sở hữu với **platform thread đang chạy virtual thread**. Nếu V1 đi vào `synchronized (lock)` rồi tới một thao tác có thể chặn như `Thread.sleep`, socket read hoặc `BlockingQueue.take()`, JVM **không thể unmount V1 trong ngữ cảnh đang giữ monitor** theo cách bình thường mà vẫn duy trì monitor ownership. Virtual thread phải tiếp tục gắn với carrier trong lúc chờ.

Ví dụ **hợp lệ về mặt Java**, nhưng có thể gây carrier pinning trên JDK 21–23:

```java
class LegacyMonitorCode {
    private final Object lock = new Object();

    void process() throws InterruptedException {
        synchronized (lock) {
            updateInMemoryState();
            Thread.sleep(300); // JDK 21-23: có thể giữ carrier khi chờ
        }
    }

    private void updateInMemoryState() { /* cập nhật trạng thái */ }
}
```

**Vì sao mã không sai về tính đúng đắn?** Java vẫn bảo đảm lock exclusivity, visibility và các quan hệ *happens-before* của `synchronized`. Vấn đề là **khả năng mở rộng của runtime**: thời gian V1 ngủ hoặc chờ I/O làm một carrier không thể phục vụ những virtual threads khác. Với vài yêu cầu đơn lẻ, khó thấy khác biệt; dưới tải cao, nhiều carrier bị chiếm cùng lúc có thể khiến tác vụ mới chờ lâu dù CPU chưa được sử dụng hết.

### 4.2. Chờ để *vào* monitor và `Object.wait()` là những trường hợp riêng

Ngoài chuyện **đang giữ** monitor rồi bị blocking, cần phân biệt:

- **Contended monitor enter:** V1 muốn vào `synchronized (lock)` nhưng lock đang do thread khác giữ. Trước JEP 491, cơ chế monitor có thể khiến carrier bị giữ khi chờ monitor; một lần tranh khóa kiểu này **khác** với việc giữ lock rồi gọi socket I/O.
- **`Object.wait()`:** theo quy tắc Java, thread gọi `wait()` phải sở hữu monitor và phải **tạm nhả monitor của chính object đó** trong thời gian chờ, rồi **giành lại** monitor trước khi tiếp tục. Trước JDK 24, việc chờ gắn với monitor không cung cấp cơ chế unmount linh hoạt như sau JEP 491; có trường hợp JVM phải dùng carrier bù để duy trì tiến độ. Đừng mô tả `Object.wait()` là “vẫn giữ monitor trong lúc chờ” — điều đó **sai về ngữ nghĩa khóa**.
- **Tranh chấp thật sự:** Nếu rất nhiều yêu cầu đều phải vào một critical section và phần bên trong chạy lâu, Java sẽ vẫn **nối đuôi nhau** ngay cả khi JEP 491 không còn làm pin carrier. Lời giải có thể là thu hẹp critical section, thay thiết kế chia sẻ trạng thái hoặc tránh I/O khi giữ lock; chỉ nâng JDK không xóa được bản chất tuần tự của monitor.

### 4.3. Pinning còn có thể đến từ native/foreign frames

Ngay cả trong JDK 21–23, `synchronized` **không phải nguyên nhân duy nhất**. Native methods (JNI) và foreign function calls có thể yêu cầu giữ gắn kết với OS thread khi stack chứa native/VM frames, khiến virtual thread không thể unmount tại điểm blocking. Giới hạn này vẫn cần đánh giá trên JDK mới hơn.

```text
JDK 21-23:
Virtual V1 → mount carrier C1 → synchronized → blocking I/O
                                  ↓
                     monitor-related pinning
                                  ↓
                  carrier C1 bị giữ khi V1 chờ

JDK 24+ (JEP 491):
Virtual V1 → mount carrier C1 → synchronized → blocking I/O
                                  ↓
                V1 thường unmount dù vẫn giữ monitor
                                  ↓
              carrier C1 có thể phục vụ V2
```

Đây là sự khác nhau của **cơ chế runtime**, không phải sự thay đổi quy tắc khóa Java: bên ngoài critical section, thread khác vẫn phải chờ cho đến khi V1 thật sự thoát khỏi `synchronized`.

## 5. JEP 491 trong Java 24 đã thay đổi điều gì?

[JEP 491](https://openjdk.org/jeps/491) được đưa vào **JDK 24** dưới tên **Synchronize Virtual Threads without Pinning**. JVM thay đổi cách xử lý object monitors để quyền sở hữu khóa không phụ thuộc vào carrier hiện tại. Một virtual thread có thể giữ monitor qua giai đoạn unmount/remount, hoặc chờ để vào monitor mà không mặc định chiếm OS thread cho cả thời gian chờ.

| Tình huống | JDK 21–23 | JDK 24+ |
| --- | --- | --- |
| Blocking I/O / `sleep` bên trong `synchronized` | Có thể pin carrier | **Không còn pin chỉ vì giữ Java monitor**; có thể unmount khi thao tác blocking hỗ trợ |
| V1 phải chờ để vào monitor đang bị chiếm | Có thể giữ carrier khi chờ | Cơ chế monitor đã hỗ trợ virtual thread chờ hiệu quả hơn |
| `Object.wait()`/`notify` | Việc chờ/reacquire monitor có giới hạn riêng về carrier | Có thể unmount phù hợp hơn; **quy tắc nhả/reacquire monitor không đổi** |
| Blocking trong JNI/FFM hoặc native/VM frame | Vẫn có thể pin | **Vẫn có thể pin**; JEP 491 không giải quyết mọi trường hợp |
| Critical section dài do lock contention | Các bên vẫn phải chờ khóa | **Vẫn phải chờ khóa**; JEP 491 không tạo parallelism cho cùng một monitor |
| Công việc CPU-bound, không blocking | Dùng carrier khi thực thi | Vẫn dùng carrier khi thực thi; virtual threads không tăng tốc CPU |

JEP 491 là **cải tiến runtime chính thức**, không phải API mới để gọi và không yêu cầu `--enable-preview`. Các lớp mã đã biên dịch hợp lệ có thể hưởng lợi khi chuyển runtime sang JDK 24+, nhưng cần kiểm thử hiệu năng và tương thích thư viện theo đúng môi trường.

**Lưu ý về pinning còn lại:** Tài liệu [Oracle JDK 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) và [Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) vẫn nêu native method và foreign function là nguyên nhân pinning cần lưu ý. Trong một số đường đi VM đặc biệt, như class initialization hoặc tương tác native, carrier cũng có thể bị giữ. Không suy ra “JDK 24 loại bỏ mọi pinning”.

## 6. Thử nghiệm phân biệt carrier pinning và lock contention

Thử nghiệm dưới đây sử dụng **một monitor riêng cho mỗi tác vụ**, nhằm làm rõ pinning lịch sử. Nếu cho tất cả tác vụ chung một monitor, thời gian chờ sẽ bị chi phối bởi **lock contention** và khó quy kết cho carrier.

Tạo `CarrierPinningLab.java`:

```java
import java.util.concurrent.Executors;

public class CarrierPinningLab {
    private static final Object SHARED_MONITOR = new Object();
    private static final int TASKS = 20;

    private static void doWork(boolean sharedMonitor) {
        Object monitor = sharedMonitor ? SHARED_MONITOR : new Object();
        synchronized (monitor) {
            try {
                Thread.sleep(200); // blocking while holding Java monitor
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) {
        boolean shared = args.length > 0 && args[0].equals("shared");
        long start = System.nanoTime();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < TASKS; i++) {
                executor.submit(() -> doWork(shared));
            }
        } // ExecutorService.close() chờ các tác vụ hoàn tất

        double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf("mode=%s, tasks=%d, elapsed=%.3f s%n",
                shared ? "shared-monitor" : "separate-monitors", TASKS, seconds);
    }
}
```

### 6.1. Cách chạy để so sánh

Biên dịch theo API chuẩn của Java 21 trở lên (chỉ cần chạy **mỗi JDK** tương ứng, không cần preview):

```bash
java --version
javac --version
javac CarrierPinningLab.java
```

Chạy hai chế độ với virtual-thread scheduler parallelism nhỏ để dễ quan sát. Đây là **thiết lập thí nghiệm**, không phải cấu hình mặc định nên dùng trong sản phẩm:

```bash
java -Djdk.virtualThreadScheduler.parallelism=2 CarrierPinningLab
java -Djdk.virtualThreadScheduler.parallelism=2 CarrierPinningLab shared
```

**Cách đọc kết quả (chỉ là xu hướng, không phải benchmark có số cố định):**

| Chế độ | JDK 21–23 | JDK 24+ |
| --- | --- | --- |
| `separate-monitors`: mỗi virtual thread giữ một lock riêng rồi `sleep` | Nhiều virtual threads đang ngủ **pin** carrier; tổng thời gian có thể tăng theo số carrier khả dụng | Virtual threads có thể **unmount** khi ngủ dù đang giữ monitor; thường hoàn tất gần nhau hơn |
| `shared-monitor`: mọi virtual threads tranh **cùng** lock | Các tác vụ phải vào critical section lần lượt; carrier pinning có thể làm tình hình tệ hơn | Các tác vụ **vẫn** phải vào lần lượt; giải quyết pinning không xóa lock contention |

`-Djdk.virtualThreadScheduler.parallelism=2` là thuộc tính điều chỉnh scheduler **đặc thù JDK/triển khai**, dùng để quan sát hành vi, không phải hợp đồng điều chỉnh hiệu năng ở mọi nhà cung cấp. Thời gian thực tế phụ thuộc CPU, tải máy, thời gian khởi động JVM, lịch scheduler và phiên bản JDK. Hãy chạy nhiều lần, so với bản đối chứng và tránh kết luận “không còn pinning” chỉ dựa vào một con số `elapsed`.

**Không dùng phép đo này để suy ra giới hạn của hệ thống thật:** ở production, I/O mạng, connection pool, database, thread-locals, transaction, class loading và các thư viện native có thể tạo những nút thắt khác. Thí nghiệm chỉ cô lập một cơ chế monitor lịch sử.

### 6.2. Vì sao không nên đổi tất cả `synchronized` thành `ReentrantLock`?

Trước Java 24, nếu một đoạn mã **blocking kéo dài và thường xuyên trong `synchronized`** làm nhiều carrier bị pin, đổi sang `ReentrantLock` tại đúng điểm nóng có thể giúp virtual threads park/unmount hiệu quả hơn:

```java
import java.util.concurrent.locks.ReentrantLock;

class LockAlternative {
    private final ReentrantLock lock = new ReentrantLock();

    void update() throws InterruptedException {
        lock.lock();
        try {
            Thread.sleep(200);
        } finally {
            lock.unlock();
        }
    }
}
```

**Đây là một phương án lịch sử để xử lý pinning của Java 21–23**, không phải quy tắc bắt buộc cho JDK 24+. Hơn nữa, `ReentrantLock` **vẫn là khóa**: nếu 20 tác vụ dùng chung một instance `LockAlternative`, mỗi tác vụ giữ lock trong 200 ms thì các tác vụ vẫn phải nối tiếp nhau. Trên JDK mới, chọn `ReentrantLock` khi cần các tính năng thực sự của nó (`tryLock`, thời hạn chờ, `lockInterruptibly`, nhiều `Condition`...) hoặc khi benchmark chứng minh lợi ích.

Với `synchronized` đơn giản bảo vệ thao tác trong bộ nhớ, giữ nguyên thường dễ đọc và ít mã hơn. Nếu vấn đề là giữ lock xuyên qua I/O, cân nhắc **thu hẹp phạm vi khóa, giảm trạng thái chia sẻ hoặc chuyển I/O ra ngoài critical section** theo ngữ nghĩa ứng dụng, thay vì chỉ thay loại lock.

## 7. Những lỗi chẩn đoán thường gặp

| Nhận định vội vàng | Cách phân tích chính xác |
| --- | --- |
| “Virtual thread đang `WAITING` nên đang chiếm một OS thread” | Virtual thread có thể **unmount** khi chờ; phải xem có pinning và carrier thực sự bị giữ không |
| “Có `synchronized` nên JDK 25 vẫn pin như Java 21” | **Sai với pinning do monitor:** JEP 491 đã được đưa vào Java 24; kiểm tra thêm các nguyên nhân native/VM khác |
| “Có nhiều virtual threads nên CPU sẽ chạy song song nhanh hơn” | Virtual threads cải thiện **concurrency của workload nhiều thời gian chờ**, không làm tăng số CPU cores |
| “Lock bị tranh chấp tức là JVM bị pinning” | Lock contention là **tranh quyền truy cập dữ liệu**; pinning là **không unmount được carrier khi chờ**. Hai vấn đề có thể đi cùng nhau nhưng khác nhau |
| “`Object.wait()` giữ nguyên monitor trong thời gian chờ” | `wait()` **nhả monitor của object đang được wait** và phải giành lại trước khi tiếp tục; carrier behavior là chuyện khác |
| “JEP 491 bỏ mọi nguyên nhân pinning” | Native/FFM và một số đường đi VM vẫn có thể giữ carrier |
| “Dùng `ReentrantLock` là mọi yêu cầu chạy song song” | Các yêu cầu dùng **cùng lock** vẫn thực hiện critical section tuần tự |
| “Không thấy JFR event nghĩa là không có điểm nghẽn” | Có ngưỡng thời gian, cấu hình event và các nút thắt khác; đối chiếu CPU, lock contention, I/O và tải hệ thống |
| “Virtual threads rẻ thì phải tạo pool giới hạn vài trăm thread” | Dùng **một virtual thread cho mỗi tác vụ**, giới hạn tài nguyên hữu hạn bằng semaphore/connection pool thay vì pool virtual threads |

**Ví dụ giới hạn tài nguyên đúng tầng:** Nếu database chỉ cho phép 20 kết nối đồng thời, hãy cấu hình connection pool hoặc `Semaphore(20)`, dù ứng dụng có thể có hàng nghìn virtual threads. Không dùng việc hạn chế tổng số virtual threads làm cơ chế duy nhất để giới hạn truy cập dịch vụ ngoài.

## 8. Dùng JFR và thread dump để kiểm tra trên JDK hiện nay

### 8.1. JFR là kênh quan sát pinning được duy trì

Java Flight Recorder có event **`jdk.VirtualThreadPinned`** để ghi nhận trường hợp một virtual thread bị pin khi blocking vượt ngưỡng. Tài liệu Oracle JDK 24 nêu event được bật mặc định với **threshold 20 ms** trong cấu hình được mô tả; ngưỡng và việc thu thập cần kiểm tra lại theo JFR configuration thực tế. Các event `jdk.VirtualThreadStart`, `jdk.VirtualThreadEnd` và `jdk.VirtualThreadSubmitFailed` cũng giúp quan sát vòng đời và sự cố lập lịch.

Ví dụ bật recording khi chạy ứng dụng bằng JDK 24+:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true CarrierPinningLab
jfr print --events jdk.VirtualThreadPinned pinning.jfr
```

Với ứng dụng đang chạy, có thể yêu cầu một bản dump thread (thay `<PID>` bằng process ID thật):

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thread dump và JFR là hai góc nhìn khác nhau: **dump** giúp biết các virtual threads đang ở đâu tại một thời điểm, **JFR** giúp biết những sự kiện nào xảy ra trong khoảng ghi. Một event `jdk.VirtualThreadPinned` thường có stack trace để tìm đường đi native/VM gây giữ carrier. Ở các JDK mới, event có thể cung cấp thêm thông tin lý do/loại blocking tùy release; đừng dựa vào format một bài viết cũ mà bỏ qua tài liệu và công cụ đang dùng.

### 8.2. `jdk.tracePinnedThreads` là tùy chọn lịch sử

Các tài liệu về **JDK 21–23** thường hướng dẫn:

```bash
# Chỉ dùng để tái hiện và phân tích các hệ thống JDK 21–23
java -Djdk.tracePinnedThreads=full CarrierPinningLab
```

Trong những bản này, thuộc tính in stack trace khi virtual thread gặp pinning, có thể đánh dấu các frame đang giữ monitor. **Đừng sao chép hướng dẫn ấy để chẩn đoán pinning trên JDK 24+**: cơ chế JEP 491 đã thay đổi và thuộc tính chẩn đoán cũ không còn cách được tài liệu hiện hành đề xuất; hãy dùng JFR `jdk.VirtualThreadPinned`. Không thêm cờ `--enable-preview` chỉ để quan sát pinning, bởi virtual threads và JEP 491 đều là tính năng chính thức trong JDK 24.

### 8.3. Khi không thấy pinned event nhưng ứng dụng vẫn chậm

Đặt thêm câu hỏi về **độ bão hòa của CPU**, **connection pool**, **database lock**, **HTTP rate limit**, **GC pauses**, **class initialization**, **native calls** và **monitor contention**. Kết hợp metric hoạt động, thời gian chờ trong dịch vụ ngoài và mẫu tải thực tế. Pinning là một nguyên nhân có thể có của vấn đề scalability, **không phải tên gọi chung của mọi lần chậm trong ứng dụng dùng virtual threads**.

## 9. Checklist nâng cấp từ Java 21–23 sang Java 24+

1. **Xác nhận JDK thực tế:** ghi `java --version`, runtime của service và nhà cung cấp. JDK 24 có JEP 491; các JDK mới hơn kế thừa thay đổi này. Nếu đang chọn nền tảng vận hành lâu dài, kiểm tra **phiên bản hiện được hỗ trợ** và lịch cập nhật bảo mật, không giữ Java 24 chỉ vì đó là bản đầu có JEP 491.
2. **Khoanh vùng workload I/O:** đo throughput, tail latency, số tác vụ chờ, CPU và nguồn giới hạn concurrency như connection pool. Không chỉ đếm số virtual threads.
3. **Kiểm kê các đoạn mã `synchronized` có blocking kéo dài** trong ứng dụng JDK 21–23 để hiểu vì sao có vấn đề cũ. Sau khi chuyển JDK, kiểm tra lại bằng JFR và load test; **không bắt buộc** thay chúng bằng `ReentrantLock` chỉ để tránh monitor pinning.
4. **Phân biệt pinning còn lại** trong JNI/FFM, class initialization và những thao tác có thể giữ OS thread theo chi tiết triển khai. Nếu chúng chiếm carrier trong đường xử lý chính, cân nhắc thay/thay đổi thư viện hoặc cô lập thao tác native phù hợp.
5. **Giữ ngữ nghĩa khóa:** dù JDK 24 cải tiến unmount, `synchronized`, `wait` và `notify` vẫn tuân theo Java Memory Model; không chuyển blocking I/O ra ngoài lock nếu việc đó thay đổi bất biến dữ liệu mà chưa thiết kế lại.
6. **Dùng virtual threads theo tác vụ:** `Executors.newVirtualThreadPerTaskExecutor()` là công cụ chuẩn, không phải pool số lượng virtual threads cố định. Giới hạn tải database, downstream API hoặc tài nguyên khác bằng cơ chế thích hợp.
7. **So sánh trước/sau trên cùng workload:** chạy với lưu lượng, dữ liệu, timeout và mức song song tương đương; đo JFR `jdk.VirtualThreadPinned`, monitor contention, latency và lỗi. Test thêm shutdown, interruption và overload của dịch vụ ngoài.

### Liên hệ với các khả năng Java 24 khác

JDK 24 còn chuẩn hóa **Stream Gatherers** (JEP 485), **Class-File API** (JEP 484), cải tiến **AOT class loading/linking** (JEP 483) và bổ sung thuật toán **ML-KEM/ML-DSA** (JEP 496/497). Chúng phục vụ các mục tiêu khác nhau, không tự giải quyết vấn đề pinning. Quyết định nâng cấp nên có các kiểm thử riêng cho xử lý stream, công cụ bytecode, thời gian khởi động và cấu hình mật mã, đồng thời đánh giá hiệu năng virtual threads theo đặc điểm I/O của ứng dụng.

## 10. Nguồn chính thức và hướng đọc tiếp

1. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): nền tảng lập lịch virtual threads, carrier, mount/unmount; virtual threads là tính năng chính thức từ Java 21.
2. [Oracle JDK 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): **đọc như lịch sử** để hiểu giới hạn pinning của `synchronized` trong JDK 21 và hướng dẫn `ReentrantLock` từng được áp dụng khi có blocking kéo dài.
3. [Oracle JDK 23 — Virtual Threads](https://docs.oracle.com/en/java/javase/23/core/virtual-threads.html): đối chiếu giới hạn monitor pinning ngay trước Java 24 và tùy chọn chẩn đoán cũ.
4. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) và [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): mốc thay đổi cơ chế monitor chính thức của Java 24.
5. [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): mô hình carrier hiện hành, nguyên nhân pinning còn lại, JFR events và `jcmd Thread.dump_to_file`.
6. [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): đối chiếu tính áp dụng trên JDK mới hơn khi xây dựng hệ thống hiện nay.
7. [Java SE 24 API — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html), [`Executors`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Executors.html), [`Object.wait`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Object.html): API chuẩn của Java, semantics interrupt và monitor không thay đổi vì JEP 491.
