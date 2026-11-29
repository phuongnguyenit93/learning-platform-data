# Đọc sự kiện JFR về pinning và thay đổi chẩn đoán `jdk.tracePinnedThreads`

## 1. Mục tiêu và trạng thái kỹ thuật hiện hành

Sau bài học này, bạn có thể:

1. Giải thích **carrier thread**, *mount/unmount* và **pinning** của virtual threads; biết vì sao pinning kéo dài có thể làm giảm khả năng phục vụ đồng thời.
2. Phân biệt **cách phát hiện cũ bằng `-Djdk.tracePinnedThreads`** với **chẩn đoán hiện hành bằng Java Flight Recorder (JFR)** trên JDK 24 trở lên.
3. Ghi một file `.jfr` bằng `java -XX:StartFlightRecording` hoặc `jcmd`, lọc `jdk.VirtualThreadPinned` và đọc các trường quan trọng.
4. Phân biệt **tranh chấp monitor**, **chờ I/O**, **pinning thực sự** và **thiếu sự kiện do ngưỡng JFR**, tránh sửa `synchronized` một cách máy móc.
5. Đọc JFR bằng chương trình Java với API `jdk.jfr.consumer` và xây quy trình kiểm thử khi nâng cấp JDK.

> **Kiến thức áp dụng đến tháng 11/2026:** Virtual threads là tính năng chuẩn từ **Java 21 (JEP 444)**. **Java 24 (JEP 491 — Synchronize Virtual Threads without Pinning)** cải tiến việc virtual thread chờ trong `synchronized`/`Object.wait()` để có thể nhả carrier; không cần bật preview. Từ Java 24 trở đi, tham số hệ thống **`-Djdk.tracePinnedThreads=full|short` đã bị loại bỏ khỏi cơ chế chẩn đoán**; không dùng tham số ấy để tìm pinning. Thay vào đó, sử dụng **JFR `jdk.VirtualThreadPinned`**, hiện vẫn được Oracle hướng dẫn trên JDK 25/26/27. JDK 24 không phải LTS và đã qua vòng cập nhật thông thường; đối với dự án mới, nên chọn JDK còn được nhà cung cấp hỗ trợ, chẳng hạn JDK 25 LTS.

Bài thuộc chương **Virtual thread và synchronized** của module `JAVA_VERSION_JAVA24`. Khi khảo sát các khả năng Java 24 như Stream Gatherers, Class-File API, AOT hoặc mật mã hậu lượng tử, cần đánh giá chính xác giới hạn concurrency của ứng dụng; tuy nhiên JFR và JEP 491 là cơ chế quan sát/tối ưu **virtual threads**, không tự tác động đến tính đúng của những API khác.

## 2. Hiểu đúng pinning, carrier và sự thay đổi của JEP 491

Virtual thread vẫn chạy trên một **platform thread** do Java scheduler cấp tạm thời, gọi là **carrier**. Khi một tác vụ chờ I/O được JDK hỗ trợ, virtual thread có thể **unmount** khỏi carrier để carrier phục vụ virtual thread khác.

```text
Tình huống chờ có thể unmount:

Virtual thread A --mount--> Carrier-1 --chạy Java-->
         |                                     |
         +--- gọi thao tác chờ ----------------+
         |                   unmount A; Carrier-1 rảnh
         v
      A tạm chờ          Carrier-1 --> Virtual thread B

Khi A có thể tiếp tục, scheduler đưa A lên một carrier phù hợp.
```

Nếu virtual thread **bị pinned** trong lúc thao tác có khả năng block, JVM không thể tháo virtual thread ấy ra khỏi carrier. Carrier phải đợi theo; số carrier khả dụng giảm. Pinning bản thân **không làm chương trình sai**. Vấn đề hiệu năng xuất hiện khi sự kiện xảy ra **thường xuyên, kéo dài hoặc nhiều carrier cùng bị giữ lại**, đặc biệt dưới tải I/O cao.

### Trước và sau Java 24

| Tình huống | JDK 21–23 | JDK 24+ sau JEP 491 |
|---|---|---|
| `Thread.sleep`/I/O có thể unmount khi không có yếu tố cản trở | Có | Có |
| Virtual thread gọi thao tác blocking trong `synchronized` thuần Java | Thường **pin carrier** | **Không còn pin chỉ vì giữ monitor**; vẫn có thể unmount |
| Virtual thread chờ để vào `synchronized` đang bị thread khác giữ | Có thể giữ carrier | JDK có thể unmount thay vì giữ carrier |
| `Object.wait()` trong luồng Java thông thường | Có hạn chế/không unmount như mong muốn | Hỗ trợ unmount và khôi phục monitor phù hợp |
| Có **native frame, JNI, foreign function** hoặc một số **VM frame** khi block | Có thể pin | **Vẫn có thể pin** |
| Một số tình huống **class initialization** hoặc chờ JVM nội bộ | Có thể pin | **Vẫn có thể pin** |
| `-Djdk.tracePinnedThreads=full|short` | Có tác dụng in stack trace cho một số ca pinning | **Không còn là công cụ chẩn đoán được hỗ trợ** |
| `jdk.VirtualThreadPinned` trong JFR | Có | **Vẫn có**, tập nguyên nhân đã thay đổi |

Điều thay đổi lớn nhất của JEP 491 là cơ chế **monitor**. Vì vậy, khuyến nghị cũ “thấy `synchronized` thì phải thay bằng `ReentrantLock` để tránh pinning” **không còn đúng như một quy tắc chung trên JDK 24+**. Vẫn cần chọn công cụ đồng bộ dựa vào tính đúng, khả năng bảo trì, phạm vi khóa và contention thực tế.

Cũng đừng suy ra rằng **mọi chỗ dùng `Object.wait` hoặc `synchronized` đều không thể phát sinh event**: nếu tại thời điểm blocking còn có native/VM frame khiến thread không unmount được, một sự kiện pinning vẫn có thể xuất hiện, với nguyên nhân là **native/VM frame**, không đơn thuần do cú pháp `synchronized`.

## 3. Vì sao `jdk.tracePinnedThreads` trở thành cách làm cũ?

Trong các hướng dẫn **Java 21–23**, hai lựa chọn sau từng được dùng:

```text
-Djdk.tracePinnedThreads=full
-Djdk.tracePinnedThreads=short
```

Trên các bản cũ, chúng làm JVM in stack trace tới stderr khi virtual thread block trong trạng thái pinned; bản `full` chi tiết hơn `short`. Khả năng này chủ yếu hỗ trợ tìm pinning do monitor trước JEP 491, và không bao quát tốt tất cả trường hợp pinning có thể xảy ra.

**Từ JDK 24, JEP 491 đã loại bỏ cơ chế chẩn đoán này.** Việc truyền `-D...` vẫn có thể được JVM chấp nhận như một **system property tùy ý**, nhưng nó **không kích hoạt lại cách phát stack trace cũ**. Vì vậy, sự im lặng của stderr khi truyền property trên JDK 24/25/26 **không chứng minh** chương trình không có pinning.

| Vấn đề muốn giải quyết | Trước Java 24 | Java 24+ và bản hiện hành |
|---|---|---|
| Tìm pinning và stack trace | `-Djdk.tracePinnedThreads=full|short`, JFR | **JFR `jdk.VirtualThreadPinned`**, JDK Mission Control, Java JFR consumer API |
| Xác định event bao lâu mới được lưu | Khó chủ động với property cũ | Chỉnh **threshold** của JFR, mặc định thường **20 ms** |
| Biết block ở đâu, vì sao và carrier nào | Stack trace cũ có giới hạn | Các trường JFR như `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread`, `stackTrace` |
| Khám phá các virtual threads đang chờ | Thread dump hoặc công cụ khác | `jcmd <PID> Thread.dump_to_file -format=json ...` kết hợp JFR |
| Phân tích dài hạn và lọc theo nhiều phiên chạy | Text stderr khó tổng hợp | File `.jfr`, `jfr summary`, `jfr print` hoặc công cụ phân tích |

**Ranh giới phiên bản cần nhớ:** nếu đang điều tra một hệ thống buộc chạy **JDK 21/23**, tài liệu cũ vẫn mô tả đúng hành vi của **chính JDK đó**. Trong chương trình mới chạy JDK 24+, hãy dùng hướng dẫn hiện hành thay vì sao chép nguyên các mẹo khắc phục pinning từ hệ thống trước JEP 491.

## 4. JFR ghi gì khi virtual thread thực sự pinned?

JFR là hệ thống ghi sự kiện chẩn đoán có sẵn trong JDK. Sự kiện **`jdk.VirtualThreadPinned`** được ghi khi một virtual thread **thực sự bị giữ trên carrier** trong thời gian vượt ngưỡng được cấu hình. Trên cấu hình chuẩn Oracle JDK 24+ nó thường **được bật**, với ngưỡng mặc định **20 ms**.

Các trường cần đọc:

| Trường | Ý nghĩa và cách dùng |
|---|---|
| `startTime` | Mốc thời gian bắt đầu sự kiện; đối chiếu với latency, request ID, log/trace của dịch vụ. |
| `duration` | Khoảng thời gian bị pin/block theo event; **không phải** tổng thời gian hoàn tất request hay thời gian CPU. |
| `eventThread` | Virtual thread gặp sự kiện; ID hữu ích hơn tên nếu virtual thread không được đặt tên. |
| `carrierThread` | Platform thread bị giữ trong lúc pinned; giúp xem tác động lên carrier pool. |
| `blockingOperation` | Phương thức/loại thao tác đang chờ, ví dụ `LockSupport.park`, `Object.wait`, `Contended monitor enter`. |
| `pinnedReason` | Lý do không thể unmount, ví dụ native/VM frame hoặc đang chờ class initialization. |
| `stackTrace` | Stack trace liên quan, dùng để tìm code của ứng dụng và đường gọi tới thư viện. |

**Chú ý phiên bản:** các trường mở rộng `blockingOperation`, `pinnedReason`, `carrierThread` xuất hiện trong sự kiện trên JDK hiện đại sau JEP 491. Khi dùng công cụ đọc nhiều phiên bản JFR (bao gồm JDK 21–23), hãy xem schema thực tế bằng `jfr metadata` và kiểm tra sự hiện diện của field trước khi truy cập; không giả định mọi bản JDK có tập trường hoàn toàn giống nhau.

Ví dụ hình thức của event đã lược giản để đọc ý nghĩa (chỉ minh họa; **không phải** kết quả được tạo từ một ví dụ mã ở phần sau):

```text
jdk.VirtualThreadPinned {
    duration = 72.3 ms
    blockingOperation = "LockSupport.park"
    pinnedReason = "Native or VM frame on stack"
    carrierThread = "ForkJoinPool-1-worker-2" (...)
    eventThread = "request-42" (..., virtual)
    stackTrace = [
        ...
        app.SomeWorker.blockingCall(...) ...
    ]
}
```

Ở đây, `pinnedReason` chỉ ra **nguyên nhân không unmount được**, còn `blockingOperation` cho biết **đang chờ việc gì**. Từ stack trace, truy ngược về code ứng dụng/thư viện rồi xem tần suất và thời lượng. **Không kết luận rằng `LockSupport.park` hoặc `Object.wait` tự nó luôn gây pinning**: cùng thao tác ấy có thể unmount bình thường nếu không có native/VM frame cản trở.

Những loại event khác hữu ích khi phân tích:

- `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd`: theo dõi vòng đời virtual thread, **thường tắt mặc định** để hạn chế chi phí.
- `jdk.VirtualThreadSubmitFailed`: phản ánh thất bại khi submit/unpark, thường **bật mặc định**; nó **không có nghĩa thread bị pinned**.
- `jdk.JavaMonitorEnter` / `jdk.JavaMonitorWait`: giúp quan sát contention/monitor wait; cần phân biệt **chờ monitor** với việc **pin carrier**.
- `jdk.SocketRead`, `jdk.ThreadSleep`, `jdk.ThreadPark`: cung cấp ngữ cảnh blocking mà không nhất thiết đồng nghĩa pinning.

## 5. Thu JFR khi khởi chạy ứng dụng

Trước hết kiểm tra công cụ thuộc JDK phù hợp:

```bash
java --version
javac --version
jfr --help
```

Dùng **JDK 24+** để thu và phân tích theo ngữ nghĩa của JEP 491. Với ứng dụng đã biên dịch tên `App`:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true App
```

Hoặc với JAR chạy được:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true -jar app.jar
```

`settings=profile` chọn profile JFR cho ghi nhận hiệu năng; `filename` xác định file đầu ra và `dumponexit=true` yêu cầu ghi ra khi JVM dừng. File JFR có thể chứa stack traces và thông tin về tên class, thread, đường dẫn hoặc metadata ứng dụng, vì vậy phải quản lý quyền đọc và thời gian lưu giữ như một artifact chẩn đoán.

Khi JVM kết thúc và đã tạo `pinning.jfr`, xem tổng quan và lọc sự kiện:

```bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
jfr print --events jdk.VirtualThreadPinned --stack-depth 30 pinning.jfr
```

Tùy mục đích, mở cùng file bằng **JDK Mission Control (JMC)** để xem timeline, thread view và call stacks, hoặc xuất JSON phục vụ phân tích:

```bash
jfr print --json --events jdk.VirtualThreadPinned pinning.jfr
```

**Không có event `jdk.VirtualThreadPinned` không mặc nhiên là lỗi:** ứng dụng có thể không hề pin, không có lần nào kéo dài quá ngưỡng, workload không đi qua code gây pin, hoặc event bị tắt bởi cấu hình JFR. Phải kiểm tra thời gian thu, ngưỡng và tải thử trước khi kết luận.

## 6. Thu JFR trên JVM đang chạy bằng jcmd

Nếu ứng dụng đã chạy mà chưa bật JFR từ đầu:

```bash
jcmd -l
```

Xác định PID của đúng tiến trình Java. **Thay `<PID>`** bằng số thật trong các lệnh sau:

```bash
jcmd <PID> JFR.start name=VirtualPinning settings=profile duration=60s filename=pinning.jfr
jcmd <PID> JFR.check
```

Sau khi hết 60 giây và file được ghi xong:

```bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned --stack-depth 30 pinning.jfr
```

Nếu cần thu theo một khoảng tùy chọn, có thể khởi động recording không đặt `duration`, để ứng dụng tiếp tục chạy, rồi dump thủ công:

```bash
jcmd <PID> JFR.start name=OnDemand settings=profile
jcmd <PID> JFR.dump name=OnDemand filename=pinning-on-demand.jfr
jcmd <PID> JFR.stop name=OnDemand
```

Các lệnh `JFR.dump` và `JFR.stop` ở trên phải thực hiện **sau khi workload cần quan sát đã chạy**, không cần dùng một lệnh chờ dài trong terminal. Công cụ `jcmd` cần quyền truy cập/attach phù hợp đến JVM đích; trên container hoặc môi trường bị giới hạn attach, chọn hình thức **khởi chạy JVM với JFR** thay vì giả định `jcmd` luôn hoạt động.

Để bổ sung ảnh chụp trạng thái các thread:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thread dump hữu ích cho việc xem thread đang ở trạng thái nào nhưng **không thay thế** JFR ghi pinning theo thời gian. Dữ liệu thread dump là ảnh chụp có hạn; các virtual thread rất ngắn có thể đã biến mất trước lúc thu.

## 7. Hạ threshold trong phiên chẩn đoán khi cần

Mặc định `jdk.VirtualThreadPinned` chỉ được ghi nếu thời lượng vượt ngưỡng, thường 20 ms. Để tìm những sự kiện ngắn hơn trong một lần thử có kiểm soát, tạo file `.jfc` riêng bằng công cụ JDK:

```bash
jfr configure --output pinning-1ms.jfc jdk.VirtualThreadPinned#enabled=true jdk.VirtualThreadPinned#stackTrace=true jdk.VirtualThreadPinned#threshold=1ms
```

Sau đó chạy:

```bash
java -XX:StartFlightRecording=filename=pinning-1ms.jfr,settings=pinning-1ms.jfc,dumponexit=true App
jfr print --events jdk.VirtualThreadPinned pinning-1ms.jfr
```

**Tại sao không luôn đặt 0–1 ms?** Ngưỡng thấp làm tăng lượng sự kiện/stack trace, có thể tác động đến độ lớn bản ghi và chi phí chẩn đoán. Chỉ chỉnh cho môi trường test hoặc khi có mục tiêu điều tra cụ thể. Giữ `enabled=true`, `stackTrace=true`, và xác minh **file configuration được JVM thực sự sử dụng**.

Nếu cần xác nhận schema JFR trong bản ghi:

```bash
jfr metadata --events jdk.VirtualThreadPinned pinning-1ms.jfr
```

Kết quả metadata cho biết tên và kiểu các field; cách này cũng hữu ích khi so file từ JDK 21/23 với JDK 24+.

## 8. Thực hành: chờ trong synchronized trên JDK 24+

Thử nghiệm sau mô phỏng vài virtual thread cùng truy cập một monitor. Trong **JDK 21–23**, chờ lâu **bên trong `synchronized`** có thể giữ carrier theo hạn chế cũ. Trên **JDK 24+**, chỉ việc giữ monitor như vậy **không còn là nguyên nhân pinning tự thân**.

Tạo file `MonitorDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorDemo {
    private static final Object LOCK = new Object();

    static void callUnderLock() {
        synchronized (LOCK) {
            try {
                Thread.sleep(120);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        List<Future<?>> tasks = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 8; i++) {
                tasks.add(executor.submit(MonitorDemo::callUnderLock));
            }
            for (Future<?> task : tasks) {
                task.get();
            }
        }

        System.out.println("Completed on JDK " + Runtime.version());
    }
}
```

Biên dịch bằng JDK 24:

```bash
javac MonitorDemo.java
java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true MonitorDemo
jfr print --events jdk.VirtualThreadPinned monitor.jfr
```

**Dự kiến:** chương trình in `Completed...`; trên JDK 24+, việc sleep trong monitor **không tự sinh `jdk.VirtualThreadPinned` vì monitor**, dù các thread vẫn **chờ nhau vì mutual exclusion**. Không thấy pinned event là kết quả **hợp lý**, không phải thiếu tính năng.

Thử nghiệm này **không đảm bảo tạo được event pinning thật**: muốn quan sát pinning còn lại cần workload đi qua một **native/foreign frame** hoặc điều kiện VM có khả năng pin, chẳng hạn đợi class initialization. Không thêm JNI/FFM chỉ để “ép” bài học sinh ra event, trừ khi bạn có môi trường test cô lập và hiểu rõ điều kiện.

**Hai tín hiệu phải phân biệt:** nếu `jfr print` không có pinned event nhưng `jdk.JavaMonitorEnter` xuất hiện với thời gian chờ lớn, ứng dụng có thể đang **bị contention** trên lock mà không bị pinning. Cách cải thiện khi ấy là giảm phạm vi lock, giảm trạng thái chia sẻ hoặc điều chỉnh workload, **không chỉ** chuyển từ `synchronized` sang `ReentrantLock`.

## 9. Đọc file JFR bằng Java: lọc sự kiện có cấu trúc

Với pipeline giám sát hoặc bộ so sánh nhiều bản JDK, bạn có thể đọc JFR bằng **`jdk.jfr.consumer.RecordingFile`**, là API công khai đã có trước JDK 24. Ví dụ sau đọc **từng event** (không tải toàn bộ file một lần) và kiểm tra sự tồn tại của những field được bổ sung theo phiên bản.

Tạo `PinningReport.java`:

```java
import java.io.IOException;
import java.nio.file.Path;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public class PinningReport {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java PinningReport <file.jfr>");
            return;
        }

        long count = 0;
        double totalMillis = 0.0;

        try (RecordingFile file = new RecordingFile(Path.of(args[0]))) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                if (!"jdk.VirtualThreadPinned".equals(
                        event.getEventType().getName())) {
                    continue;
                }

                count++;
                double millis = event.getDuration().toNanos() / 1_000_000.0;
                totalMillis += millis;

                String operation = event.hasField("blockingOperation")
                        ? event.getString("blockingOperation") : "(not available)";
                String reason = event.hasField("pinnedReason")
                        ? event.getString("pinnedReason") : "(not available)";

                RecordedThread carrier = event.hasField("carrierThread")
                        ? event.getThread("carrierThread") : null;
                String carrierName = carrier == null
                        ? "(unknown)" : carrier.getJavaName();

                System.out.printf(
                        "at=%s duration=%.2fms operation=%s reason=%s carrier=%s%n",
                        event.getStartTime(), millis,
                        operation, reason, carrierName);
            }
        }

        System.out.printf("Pinned events=%d; total recorded duration=%.2fms%n",
                count, totalMillis);
    }
}
```

Biên dịch/chạy:

```bash
javac PinningReport.java
java PinningReport pinning.jfr
```

Vì dùng các method `hasField`, `getString`, `getThread` của `RecordedObject`, chương trình không giả định mọi file JFR đều có `carrierThread` và `pinnedReason`. Tuy nhiên, tổng `totalMillis` là **tổng thời lượng các event đã được ghi**, không phải một đo đạc chính xác về tổng thời gian mất của ứng dụng; nhiều event có thể chồng lấp trên nhiều carrier. Nếu cần phân tích thống kê, nên nhóm theo `blockingOperation`, `pinnedReason`, carrier ID và stack trace, rồi đối chiếu tải/throughput.

Khi cần đọc một đoạn stack trace chi tiết hơn, dùng `jfr print --stack-depth 30`. Khi muốn thống kê và vẽ xu hướng, có thể xuất JSON bằng `jfr print --json` hoặc dùng trực tiếp JFR consumer API để lọc theo thời gian, loại event và call site.

## 10. Quy trình chẩn đoán pinning còn lại trên Java hiện đại

**Bước 1 — Xác minh JDK và tải:** xem `java --version` của tiến trình thực tế, bao gồm container image/CI/server. Kiểm tra rằng workload test đủ đại diện cho I/O và mức đồng thời, vì không phải mọi code path đều gây pinning.

**Bước 2 — Thu JFR:** dùng `profile` hoặc cấu hình `.jfc` tương ứng, bắt đầu ghi **trước** giai đoạn có vấn đề. Kiểm tra file JFR được tạo, các event có bật và ngưỡng thích hợp.

**Bước 3 — Đọc `jdk.VirtualThreadPinned`:** ưu tiên `duration`, `pinnedReason`, `blockingOperation`, `carrierThread` và stack trace. Tìm call site của ứng dụng và thư viện, phân biệt native/FFM, class initialization và điều kiện JVM khác.

**Bước 4 — Đối chiếu các tín hiệu khác:** nếu pinned events thấp nhưng latency vẫn cao, kiểm tra monitor contention (`jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`), socket I/O, connection pool, rate limits, thread scheduling, GC, CPU và backend. JEP 491 giải quyết một nguồn mất carrier, **không loại bỏ mọi nút thắt throughput**.

**Bước 5 — Chỉ sửa theo nguyên nhân thật:**

| Dấu hiệu | Điều nên làm |
|---|---|
| `pinnedReason` cho thấy native/VM frame | Tìm thư viện native/FFM hoặc đoạn code gọi qua native; đánh giá cách gọi không blocking, điều kiện quay lại Java, hoặc sửa/đổi thư viện có hỗ trợ virtual threads. |
| Đợi class initialization kéo dài | Rà soát static initialization, việc giữ khóa lúc khởi tạo và I/O/blocking trong `<clinit>`; chuyển phần khởi tạo nặng sang giai đoạn startup có kiểm soát nếu phù hợp. |
| Tranh chấp `synchronized` nhiều nhưng không có pinning | Tối ưu contention theo lock/critical section, giảm trạng thái chia sẻ; không tự động thay lock chỉ để tránh pinning. |
| I/O blocking nhiều nhưng không có pinned event | Virtual thread có thể đang unmount như thiết kế; đo connection pool, timeout, backend latency và số task chờ. |
| `jdk.VirtualThreadSubmitFailed` xuất hiện | Điều tra lỗi scheduler, thiếu tài nguyên, áp lực submit; đây **không phải** bằng chứng của pinning. |
| JFR chỉ có vài event ngắn | Xem tần suất và tác động lên carrier thực tế; tránh tối ưu hóa thiếu bằng chứng. |

**Bước 6 — Kiểm tra lại sau thay đổi:** chạy cùng workload, cùng cấu hình JFR, so sánh phân bố duration, số carrier bị chiếm, throughput, p95/p99 latency và CPU. Có thể theo dõi virtual-thread scheduler qua công cụ/JMX trên JDK hỗ trợ; không coi duy nhất số event pinned là KPI toàn diện của hệ thống.

## 11. Những nhầm lẫn và lỗi thường gặp

| Triệu chứng hoặc nhận định | Cách hiểu/sửa đúng |
|---|---|
| “Có `synchronized`, chắc chắn pin carrier.” | **Sai trên Java 24+** với monitor thông thường sau JEP 491. Kiểm chứng JFR dưới tải. |
| “Gắn `-Djdk.tracePinnedThreads=full` nhưng không có stack trace, vậy không pin.” | Property cũ **không còn công dụng ở JDK 24+**. Dùng JFR. |
| “JFR không có `jdk.VirtualThreadPinned`, chắc chắn mọi request đều không pin.” | Có thể không đủ tải, record sai khoảng hoặc event nằm dưới ngưỡng 20 ms; kiểm tra `.jfc`, threshold và workload. |
| “Thấy `jdk.JavaMonitorEnter` nghĩa là virtual thread bị pin.” | Event monitor contention và pinning là hai khái niệm khác nhau; phải xem `jdk.VirtualThreadPinned`. |
| “Thay toàn bộ `synchronized` bằng `ReentrantLock` giúp Java 24 nhanh hơn.” | Không có bảo đảm; cần benchmark, xét semantics và contention. |
| “`Object.wait` là nguyên nhân pinning như Java 21.” | JEP 491 xử lý tình huống thông thường; chỉ một số điều kiện native/VM frame vẫn có thể pin. |
| “Thấy `LockSupport.park` trong stack trace là lỗi.” | Đây là thao tác chờ hợp lệ; xác định `pinnedReason` và phần stack cản trở unmount. |
| “JFR cũ và mới có cùng mọi field.” | Schema có thể thay đổi. Dùng `jfr metadata` và `RecordedObject.hasField`. |
| “Tổng duration các event chính là tổng latency đã mất.” | Các event có thể song song; cần liên hệ request/throughput và số carrier. |
| “Thu JFR nhưng `jfr print` báo thiếu file.” | File chưa được dump/ghi sau `duration`, sai `filename` hoặc đường dẫn. Dùng `jcmd ... JFR.check` rồi ghi/dump và xác minh nơi lưu. |

## 12. Bài tập thực hành

1. Trên JDK 24+, chạy `MonitorDemo` với recording JFR. Quan sát rằng thời gian thực thi vẫn gần tổng thời gian vào monitor tuần tự nhưng **pinning do monitor không còn là cơ chế mặc định**. Giải thích sự khác nhau giữa contention và pinning.
2. Dùng `jfr configure` tạo hai cấu hình với threshold **20 ms** và **1 ms**. Chạy lại workload thực tế có native/VM blocking (nếu có) và so sánh sự kiện; không mong đợi sinh pinning chỉ từ demo `synchronized`.
3. Chạy `jfr summary`, `jfr print --stack-depth 30`, `jfr metadata` trên cùng file và giải thích vai trò mỗi công cụ.
4. Dùng `PinningReport.java` để đọc file `.jfr`. Nếu không có event, giải thích vì sao kết quả `count=0` không phải lỗi chương trình.
5. Xem cấu trúc `jdk.VirtualThreadPinned` trong một file JFR từ JDK 21/23 (nếu có) và một file từ JDK 24+, đối chiếu `hasField("pinnedReason")` và `hasField("carrierThread")`.
6. Với một backend I/O chậm, đối chiếu `jdk.SocketRead` và `jdk.VirtualThreadPinned`. Vì sao socket chờ lâu vẫn có thể **không** gây pinning?
7. Đánh giá một bài viết cũ đề nghị thay toàn bộ `synchronized` bằng `ReentrantLock`. Giải thích những điều kiện cần xác minh lại trên Java 24+.

**Checklist hoàn thành:**

- [ ] Phân biệt được virtual thread, carrier, mount/unmount và pinned state.
- [ ] Biết JEP 491 của Java 24 loại bỏ **monitor-related pinning thông thường**, nhưng native/VM-related pinning vẫn còn.
- [ ] Biết `jdk.tracePinnedThreads` là **di sản chẩn đoán Java 21–23** và không còn giải pháp trên JDK 24+.
- [ ] Thu được file `.jfr` qua startup flag hoặc `jcmd`.
- [ ] Lọc được `jdk.VirtualThreadPinned`; hiểu `duration`, `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread`, `stackTrace`.
- [ ] Biết threshold mặc định thường 20 ms và cách tạo cấu hình JFR riêng để điều tra.
- [ ] Phân biệt `jdk.JavaMonitorEnter`/`jdk.VirtualThreadSubmitFailed` với event pinning.
- [ ] Có thể đọc JFR bằng Java consumer API, kể cả khi schema event thay đổi.
- [ ] Chỉ tối ưu sau khi đã có bằng chứng liên hệ pinning với độ trễ, tải và giới hạn tài nguyên.

## Tài liệu tham khảo chính thức và có giá trị hiện hành

1. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — thay đổi core implementation về monitor từ Java 24 và chẩn đoán cũ.
2. [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — định nghĩa pinned, các JFR events, threshold và thread dumps.
3. [Oracle Java 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) — ví dụ `jdk.VirtualThreadPinned` có `blockingOperation`, `pinnedReason`, `carrierThread`; các trường hợp pinning còn lại.
4. [Oracle Java 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — kiểm tra rằng JFR và hướng chẩn đoán tiếp tục áp dụng.
5. [Oracle Java 24 — `jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — `print`, `summary`, `configure`, `metadata`, `--stack-depth`.
6. [Oracle Java 24 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html) — `jcmd` và lệnh điều khiển JFR trên JVM đang chạy.
7. [Oracle Java 24 — `RecordedObject`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html) — `hasField`, `getString`, `getThread`.
8. [Oracle Java 24 — `RecordingFile`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html) — đọc từng `RecordedEvent` từ file.
9. [Oracle Java 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 491 và trạng thái của cải tiến runtime.
10. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — nền tảng virtual threads chuẩn hóa từ Java 21 để so sánh chính xác qua phiên bản.
