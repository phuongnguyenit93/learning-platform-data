# Đánh giá workload dùng G1 bằng GC log và số liệu hiệu năng

> **Phạm vi cập nhật — 29/11/2026.** [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) được tích hợp **chính thức từ JDK 24**; đây là cải tiến **nội bộ của HotSpot C2 JIT**, không phải preview API và không yêu cầu ứng dụng bật một tùy chọn `late barrier` riêng. Bài ưu tiên quy trình đánh giá thực tế trên **JDK 25 LTS hoặc JDK 27**, dùng **Unified JVM Logging, JDK Flight Recorder (JFR), `jcmd` và số liệu ứng dụng** còn áp dụng hiện nay. Không dùng các cờ GC logging cũ như `-XX:+PrintGCDetails` làm hướng dẫn chính.

## 1. Bài toán cần trả lời

**G1 (Garbage-First GC)** là garbage collector mặc định trên các cấu hình HotSpot server thông dụng, cân bằng throughput và mục tiêu thời gian dừng (*pause-time goal*). Một phiên bản JDK mới có thể cải tiến cả JIT, GC, thư viện, thread scheduling và runtime. Do đó khi đánh giá workload đang dùng G1, **không đủ** để chỉ xem ứng dụng “nhanh hơn” hoặc GC log “ít dòng hơn”.

Một đánh giá tốt cần trả lời:

1. **Tính đúng:** phiên bản mới chạy đúng cùng nghiệp vụ, không phát sinh `OutOfMemoryError`, dữ liệu sai hoặc thay đổi ngữ nghĩa.
2. **Khởi động và warm-up:** mất bao lâu để đạt readiness/throughput ổn định; CPU và bộ nhớ tiêu tốn trong giai đoạn C2 compilation là bao nhiêu?
3. **Throughput:** xử lý được bao nhiêu request/s hoặc operation/s ở mức tải đại diện, sau khi hệ thống ổn định?
4. **Latency:** p50/p95/p99 của request, **GC pause** và safepoint có đáp ứng SLO riêng không?
5. **Bộ nhớ:** allocation rate, heap occupancy, RSS, số lần Full GC và xu hướng old/humongous regions ra sao?
6. **Nguyên nhân:** kết quả có phải do bản JDK, thay đổi heap, workload, compiler warm-up hay log overhead, thay vì do một cải tiến JEP đơn lẻ?

### Ba nhóm công cụ quan sát

| Nhóm | Công cụ | Loại bằng chứng |
|---|---|---|
| **GC / safepoint** | `-Xlog:gc*,safepoint=info`, `-Xlog:gc*=debug` | GC type, duration, memory trước–sau, pause phases, CPU trong pause, humongous regions, full collections. |
| **Runtime / compiler** | JFR, `jcmd`, `jstat` (nếu cần) | CPU, heap, allocation, JIT compilation/code cache, các sự kiện JVM có timestamp. |
| **Ứng dụng / hệ điều hành** | Load generator, metrics service, OS/container telemetry | RPS/ops/s, request latency, error rate, readiness, process CPU, RSS, cgroup memory/CPU throttling. |

**Mục tiêu của bài** là xây dựng một quy trình đối chiếu **workload + log + số liệu**, đủ để quyết định tiếp tục dùng G1 mặc định, điều chỉnh giới hạn hợp lý hay điều tra một bottleneck khác.

## 2. JEP 475 thay đổi gì và không thay đổi gì?

### 2.1. G1 barriers là gì?

Trong quá trình ứng dụng chạy, bộ thu gom G1 cần biết những tham chiếu object quan trọng cho việc xác định vùng nhớ còn sống và quản lý quan hệ giữa các heap regions.

Các **barrier** do JVM/JIT chèn quanh một số thao tác truy cập/ghi tham chiếu để duy trì thông tin mà collector cần. Nói khái quát:

- **Pre-write barrier** giúp duy trì thông tin cần thiết cho thuật toán đánh dấu đồng thời kiểu *snapshot-at-the-beginning* (SATB) khi phù hợp.
- **Post-write barrier** hỗ trợ việc ghi nhận thay đổi tham chiếu, đặc biệt các quan hệ giữa heap regions, để G1 cập nhật cấu trúc theo dõi như card table/remembered sets.
- Không phải **mọi** phép gán đều phải thực thi cùng một chuỗi barrier: JIT có thể chứng minh thao tác không cần một số bước hoặc tối ưu hóa theo ngữ cảnh.

```text
Java: olderNode.child = newlyAllocatedNode;
               |
               v
    C2 biểu diễn phép ghi object reference
               |
               v
    Phân tích / tối ưu hóa IR
               |
               v
    Chèn / mở rộng logic barrier khi sinh mã
               |
               v
    Machine instructions + G1 bookkeeping khi cần
```

Trong cách triển khai cũ, một phần lớn logic barrier được **mở rộng sớm trong C2 intermediate representation (IR)**. Những node/barrier phức tạp đó phải đi qua nhiều vòng tối ưu hóa, làm tăng chi phí xử lý compiler.

**JEP 475** chuyển **barrier expansion** sang **giai đoạn muộn hơn** trong C2, giúp IR trong phần lớn compilation pipeline gọn và dễ tối ưu hơn. Theo tài liệu [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/), lợi ích quan sát đáng kể là giảm **thời gian và bộ nhớ dùng cho C2 compilation**, nhất là ở **startup/warm-up**.

### 2.2. Những điều không được suy diễn

| Nhận định | Đánh giá đúng |
|---|---|
| “JEP 475 là một thuật toán GC mới.” | **Sai.** G1 vẫn là G1; thay đổi nằm chủ yếu ở cách **C2 JIT triển khai barrier**, không thay thế collector hay cấu trúc heap. |
| “JEP 475 chắc chắn làm mọi GC pause ngắn hơn.” | **Không có bảo đảm.** Pause của G1 phụ thuộc kích thước/live set, evacuation, remembered sets, reference processing, CPU, heap và workload. |
| “Có thể bật/tắt JEP 475 bằng một cờ ứng dụng để A/B test.” | **Không phải một user-facing tuning flag được khuyến nghị.** Muốn quy kết riêng thay đổi compiler phải dùng bản build/đối chứng chuyên biệt, không phải chuyển `-XX:+UseG1GC`. |
| “Nếu dùng interpreter/C1 thì lợi ích C2 giống ứng dụng C2-heavy.” | **Không.** Mức tác động phụ thuộc giai đoạn compilation và lượng code được C2 tối ưu. |
| “GC log sẽ trực tiếp hiện ‘late barrier expansion = X ms’.” | **Không.** GC log báo hoạt động collector; việc giảm C2 compile cost cần JFR/compiler telemetry hoặc benchmark warm-up. |
| “JDK 25 và JDK 27 khác nhau chủ yếu vì JEP 475.” | **Sai về quy kết.** Cả hai đã có JEP 475; các thay đổi khác giữa các bản JDK vẫn tác động kết quả. |

Vì yêu cầu chỉ dùng kiến thức **còn áp dụng hiện tại**, bài dùng JEP 475 làm **bối cảnh kiến trúc**. Khi nâng cấp, cách làm đúng là **đo đầu cuối trên JDK đang được hỗ trợ**, không cố tìm các cờ nội bộ hoặc tái hiện pipeline compiler trước Java 24 trong production.

## 3. GC log cho biết gì — và không cho biết gì?

### Những dòng G1 thường gặp

Với Unified Logging, một phần của log G1 có thể trông như sau (**số liệu hoàn toàn minh họa, không phải benchmark thật**):

```text
[0.410s][info][gc] Using G1
[5.102s][info][gc,start] GC(7) Pause Young (Normal) (G1 Evacuation Pause)
[5.113s][info][gc,heap] GC(7) Eden regions: 78->0(65)
[5.113s][info][gc,heap] GC(7) Survivor regions: 7->10(11)
[5.113s][info][gc,heap] GC(7) Old regions: 29->31
[5.113s][info][gc] GC(7) Pause Young (Normal) (G1 Evacuation Pause) 230M->86M(512M) 11.200ms
[5.113s][info][gc,cpu] GC(7) User=0.06s Sys=0.01s Real=0.01s
```

**Cách đọc:**

- `GC(7)` là **ID của một GC event**, dùng để liên hệ nhiều dòng về cùng collection; không phải số thứ tự request.
- `Pause Young` là một **stop-the-world (STW)** collection ở thế hệ trẻ; `Pause Young (Mixed)` (nếu có) còn thu hồi một phần old regions.
- `230M->86M(512M)` biểu thị **dung lượng heap đã dùng trước → sau GC (kích thước heap của JVM tại thời điểm đó)**; đây **không phải RSS toàn process**.
- `11.200ms` là duration của pause đó; **không phải p99**, không phải tổng GC trong cả phiên chạy.
- `User/Sys/Real` là thời gian CPU user/kernel và elapsed wall time của **các worker trong lần pause**. Khi GC làm việc song song, `User` có thể **lớn hơn `Real`** mà không có lỗi.

### Các dấu hiệu cần tìm trước khi tuning

| Dấu hiệu trong log | Gợi ý điều tra |
|---|---|
| `Pause Young (Normal)` rất thường xuyên | Allocation rate cao, young-gen sizing/heap size hoặc workload tạo nhiều object ngắn hạn. |
| `Pause Young (Mixed)` kéo dài | Evacuation phải xử lý cả old regions; xem `gc+phases` và live-set. |
| `Pause Full (G1 Compaction Pause)` | Tình huống cần điều tra nghiêm túc, thường có áp lực old-generation, allocation/evacuation failure hoặc `System.gc()`. |
| `to-space exhausted` / `Evacuation Failure` | Có thể không đủ không gian di chuyển object; kiểm tra heap occupancy, live set, pinning/humongous, tốc độ cấp phát. |
| `Humongous regions: X->Y` lớn | Object rất lớn tiêu thụ nhiều regions, có thể gây áp lực phân mảnh và tiến trình đánh dấu. |
| `Scan Heap Roots` / `Merge Heap Roots` chiếm nhiều thời gian | Remembered-set/card scanning đáng quan tâm; có thể liên quan workload cập nhật tham chiếu qua nhiều regions. |
| `Concurrent Mark Cycle` kéo dài hoặc dồn dập | Old/live-set lớn, allocation áp lực hoặc thiếu CPU cho background GC work. |
| `gc,cpu`: `Sys` cao hoặc `Real` quá lớn so với CPU work | Nghi ngờ hệ điều hành, memory page faults, contention, I/O log, CPU throttling/container. |

**Lưu ý:** tên chính xác của GC phases và một số chuỗi log thay đổi qua JDK release; đây **không phải API bất biến**. Khi xây hệ thống phân tích tự động, phải version parser, lưu raw logs và kiểm thử trên đúng JDK/vendor.

## 4. Thiết kế phép đo đúng trước khi tối ưu

GC log là **một trong nhiều nguồn chứng cứ**. Kết luận từ một log đơn lẻ dễ bị sai vì workload không tương đồng, startup chưa warm, CPU bị throttling hoặc ảnh hưởng của các options JVM khác.

### Ma trận số liệu tối thiểu

| Nhóm | Metric | Cách lấy | Ý nghĩa |
|---|---|---|---|
| **Kết quả nghiệp vụ** | Throughput (`requests/s`, `ops/s`); error rate | Load generator và application metrics | Năng lực xử lý **thực tế** ở cùng mức tải. |
| **Latency** | Request p50/p95/p99/p99.9, timeout | Histogram từ service/load test | Mức đáp ứng SLO, bao gồm thời gian chờ ngoài GC. |
| **GC latency** | Pause p50/p95/p99/max, số STW events | Parse `-Xlog:gc*` hoặc JFR GC pause events | Tần suất và tail latency của collector. |
| **GC cost** | Tổng pause duration / wall-clock, GC CPU, concurrent activity | GC log, JFR, OS metrics | Chi phí GC so với thời gian chạy; cần phân biệt STW và concurrent work. |
| **Memory** | Allocation `bytes/s`, heap before/after, live set, old/humongous occupancy | JFR, GC log, `jcmd GC.heap_info` | Tốc độ cấp phát và mức áp lực heap. |
| **Runtime/compiler** | Compiler CPU/time, số compilation, code cache, warm-up time | JFR compilation events, `jcmd Compiler.codecache`, CPU telemetry | Quan trọng đặc biệt khi đánh giá lợi ích liên quan **JEP 475**. |
| **Process/OS** | CPU utilization, RSS, container memory, CPU throttling | OS/cgroup/container metrics | Phân biệt GC/JIT bottleneck với giới hạn hạ tầng. |
| **Deployment** | Startup / time to ready / first-request latency | Readiness probes và timestamps | Đánh giá tác động từ khởi động đến phục vụ traffic. |

### Các biến cần cố định giữa các lượt chạy

1. **Cùng workload:** dữ liệu, endpoint mix, số request/concurrency, payload, tỷ lệ read/write và quy trình ramp-up giống nhau.
2. **Cùng tài nguyên:** CPU quota, RAM, NUMA/architecture, OS, container base image, giới hạn cgroup, hệ thống I/O và background tasks.
3. **Cùng ứng dụng:** dependency, flags nghiệp vụ, cấu hình DB/cache, dataset, JVM arguments, các agent monitoring/tracing.
4. **Cùng collector:** ghi rõ `-XX:+UseG1GC` ở các lượt thử thay vì đoán default, đặc biệt khi so sánh vendor/runtime.
5. **Cùng heap:** ban đầu cố định `-Xms`/`-Xmx` để giảm biến nhiễu; sau đó đánh giá sizing linh hoạt của production trong một thử nghiệm khác.
6. **Cùng giai đoạn:** tách **cold start**, **warm-up** (C2/JIT hoạt động mạnh) và **steady-state**; không trộn startup cùng số liệu throughput ở phút cuối.
7. **Nhiều lần chạy độc lập:** trộn thứ tự các phiên bản A/B theo lịch ngẫu nhiên, ghi median/phân tán và kiểm tra outliers; không lấy “lần thứ hai nhanh hơn” làm bằng chứng.

**Mốc so sánh hợp lý hiện nay** là một bản **JDK 25 LTS được hỗ trợ** với một bản **JDK mới** (ví dụ 27) theo chính sách nâng cấp, vì cả hai đã bao gồm JEP 475. Kết quả cho biết **hiệu quả nâng JDK tổng thể**, không cho biết đóng góp độc lập của JEP 475. Để gán nguyên nhân riêng JEP cần **các bản HotSpot build kiểm soát cùng mọi biến trừ patch compiler**, vốn không phải workflow sản phẩm thông thường.

## 5. Workload mẫu: cấp phát object và cập nhật tham chiếu

Để luyện đọc GC log, ta tạo một chương trình **có nhiều object ngắn hạn**, nhưng giữ lại một mảng object sống tương đối lâu. Các object lâu sống liên tục cập nhật field tham chiếu, tạo thao tác liên quan tới công việc barrier của G1.

Đây là **workload tổng hợp phục vụ học tập**, không mô phỏng chính xác một hệ thống web/database thật. Việc nhiều reference writes không đồng nghĩa sẽ quan sát được lợi ích độc lập của JEP 475; JEP này tác động tới **cách C2 biên dịch barrier**, còn GC log cho biết diễn biến cấp phát và thu gom khi chương trình chạy.

Tạo file **`G1Workload.java`**:

```java
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class G1Workload {
    private static final int SLOT_COUNT = 1 << 15; // 32,768
    private static final int SLOT_MASK = SLOT_COUNT - 1;

    private static final class Slot {
        final int index;
        Object reference;

        Slot(int index) {
            this.index = index;
        }
    }

    private static final class Payload {
        final long id;
        final byte[] data = new byte[128];

        Payload(long id) {
            this.id = id;
            data[0] = (byte) id;
        }
    }

    // Cho phép dữ liệu live được quan sát từ ngoài phương thức main.
    private static volatile Slot[] retained;
    private static volatile long checksum;

    public static void main(String[] args) {
        int seconds = args.length > 0
                ? Integer.parseInt(args[0])
                : 60;
        if (seconds <= 0 || seconds > 3600) {
            throw new IllegalArgumentException("seconds must be 1..3600");
        }

        Slot[] slots = new Slot[SLOT_COUNT];
        for (int i = 0; i < slots.length; i++) {
            slots[i] = new Slot(i);
        }
        retained = slots;

        long operations = 0L;
        long check = 0L;
        long start = System.nanoTime();
        long deadline = start + TimeUnit.SECONDS.toNanos(seconds);

        while (System.nanoTime() < deadline) {
            // Kiểm tra đồng hồ theo batch để giảm overhead đo đạc.
            for (int j = 0; j < 4096; j++) {
                int index = (int) operations & SLOT_MASK;
                Payload payload = new Payload(operations);

                // Ghi tham chiếu vào object giữ lâu (G1 barriers khi cần).
                slots[index].reference = payload;

                if ((operations & 1023) == 0) {
                    Payload observed = (Payload) slots[index].reference;
                    check += observed.id + observed.data[0]
                            + slots[index].index;
                }
                operations++;
            }
        }

        checksum = check ^ operations;
        double elapsed = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf(Locale.ROOT,
                "operations=%d elapsed=%.3fs ops_per_sec=%.0f checksum=%d%n",
                operations, elapsed, operations / elapsed, checksum);
    }
}
```

### Đọc đúng vai trò của từng phần

- `Payload` được cấp phát liên tục: nó kích thích các young collections và tạo số liệu allocation.
- `Slot[]` được giữ qua field `volatile retained`: object chứa tham chiếu có thể tồn tại lâu hơn object mới, qua các chu kỳ GC.
- Dòng `slots[index].reference = payload` là **reference write**, phù hợp để thảo luận cơ chế G1 barriers. C2 vẫn có quyền tối ưu theo kiến thức của compiler; chương trình không ép mọi phép ghi tạo mọi loại barrier.
- `checksum` có chủ đích ngăn kết quả tính toán thành hoàn toàn vô nghĩa dưới tối ưu hóa. Dù vậy đây **không thay thế** phương pháp benchmark chuyên nghiệp như JMH.
- `seconds` kiểm soát **thời lượng**, không kiểm soát tổng số operation. Khi CPU/GC nhanh hơn, chương trình sẽ thực hiện nhiều operation hơn; dùng `ops_per_sec` để đánh giá throughput.

**Không** dùng bài này như một benchmark “100% G1 barrier cost”: cấp phát, loop, JIT, cache hierarchy, GC, CPU và memory subsystem đều tham gia. Nếu muốn kiểm tra riêng chi phí compiler, hãy bổ sung **sự kiện JFR compilation** và benchmark C2/JIT chuyên biệt.

### Biên dịch trên JDK 25 LTS hoặc mới hơn

```bash
java -version
javac -version
javac --release 25 G1Workload.java
```

Không có preview API. Nếu chạy bằng JDK 27 nhưng cần hỗ trợ bytecode Java 25, `--release 25` giữ baseline; **không** có nghĩa các tối ưu HotSpot lúc chạy bị cố định ở mức JDK 25. Để so sánh các JVM, biên dịch **một lần**, sau đó chạy **cùng tệp `.class`** với runtime mục tiêu.

## 6. Thu GC log chuẩn hiện hành bằng Unified Logging

### 6.1. Đo một lần với G1

Tạo trước thư mục `logs`. Trên **Bash (Linux/macOS)**:

```bash
mkdir -p logs
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*,safepoint=info:file=logs/g1-run.log:time,uptime,level,tags:filecount=5,filesize=20M' \
     G1Workload 60
```

Trên **PowerShell (Windows)**:

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*,safepoint=info:file=logs/g1-run.log:time,uptime,level,tags:filecount=5,filesize=20M" G1Workload 60
```

Giải thích:

| Tham số | Tác dụng | Điều cần nhớ |
|---|---|---|
| `-Xms512m -Xmx512m` | Cố định heap size ở mức 512 MiB cho bài thực nghiệm. | Để so sánh có kiểm soát; **không mặc định** phù hợp mọi service, nhất là container hạn chế RAM. |
| `-XX:+UseG1GC` | Chọn collector **G1** tường minh. | Ghi nhận `Using G1` trong log; không suy collector chỉ từ số bản Java. |
| `-Xlog:gc*` | Ghi các thông điệp có tag `gc` (và tag kết hợp) ở mức `info`. | Đủ để bắt đầu với pause, memory, event và nhiều phase summaries. |
| `safepoint=info` | Ghi các sự kiện safepoint. | **Không** đánh đồng mọi safepoint với GC pause. |
| `file=...` | Ghi log vào file riêng. | Thư mục phải tồn tại và process phải có quyền ghi. |
| `time,uptime,level,tags` | Ghi wall-clock, JVM uptime, mức log và tag. | Giúp đồng bộ với application/server metrics và xác định loại dòng. |
| `filecount=5,filesize=20M` | Quay vòng log, mỗi tệp giới hạn kích thước xấp xỉ 20 MiB. | Log dài có thể **ghi đè sự kiện cũ**; tăng retention trước test kéo dài. |

**Đây là bộ cờ đánh giá G1 hợp lệ trên JDK 25–27.** Cú pháp kiểu `-XX:+PrintGCDetails` hay `-Xloggc:old.log` thuộc cách logging cũ/deprecated; dùng `-Xlog` hiện hành để tránh parser và cấu hình lỗi thời.

### 6.2. Khi cần điều tra chi tiết hơn

Chỉ bật mức `debug` trong một lượt chẩn đoán riêng:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*=debug,safepoint=info:file=logs/g1-debug.log:time,uptime,level,tags:filecount=5,filesize=40M' \
     G1Workload 60
```

Tùy JDK và workload, output sẽ có thêm thông tin về **GC phases**, worker/regions, heuristics và remembered sets. Theo hướng dẫn Oracle G1, `-Xlog:gc*=debug` là điểm khởi đầu hợp lý khi điều tra vấn đề GC chi tiết.

**Lưu ý:** `debug` sinh log lớn, gây I/O/CPU overhead và có thể ảnh hưởng phép đo throughput. **Không** đem số liệu throughput của lượt `debug` so trực tiếp với lượt `info` rồi kết luận ứng dụng bị thoái lui. Dùng một mức logging cố định cho các lần benchmark chính, một lượt riêng để phân tích.

### 6.3. Tách log của từng lượt chạy

Không dùng cùng `logs/g1-run.log` cho nhiều lượt nếu file có thể bị ghi đè/quay vòng. Ví dụ định danh:

```text
results/
  jdk25-run01/gc.log
  jdk25-run01/workload.txt
  jdk25-run01/metadata.txt
  jdk27-run01/gc.log
  jdk27-run01/workload.txt
  jdk27-run01/metadata.txt
```

Đây là **quy ước lưu số liệu đề xuất**, không phải tệp mà bài học tự tạo. `metadata.txt` nên chứa version/vendor/OS/CPU/heap/cgroup/JVM flags và digest code; dữ liệu này giúp đối chiếu khi kết quả khác nhau. Tuyệt đối không công bố log có chứa argument, đường dẫn hoặc metadata nhạy cảm nếu môi trường vận hành có chính sách bảo mật tương ứng.

## 7. Đọc log có hệ thống: event, phase, heap và CPU

### 7.1. Tách đúng các GC event

Các dòng `gc,start` báo **bắt đầu** một GC; dòng `gc` ở cuối event thường chứa **tên collection + heap trước/sau + duration**. Nếu cộng tất cả dòng có chuỗi `Pause` trong một tệp, có thể **đếm trùng** thời gian collection hoặc lẫn những phase khác.

Quy trình đọc:

1. Phân loại `GC(n)` theo event ID.
2. Lấy dòng tổng kết collection tương ứng (`Pause Young`, `Pause Full`, ...).
3. Tách duration và heap trước/sau khi format cung cấp.
4. Ghép các dòng `gc,phases`, `gc,heap` và `gc,cpu` của **cùng ID** để phân tích nguyên nhân.
5. Phân biệt pause **STW** với các công việc **concurrent**; không cộng duration concurrent mark vào tổng STW.

Trên **Bash**:

```bash
grep -E 'Pause Young|Pause Full|Evacuation Failure|to-space exhausted' logs/g1-run.log
grep -E 'Humongous regions|Scan Heap Roots|Merge Heap Roots' logs/g1-run.log
```

Trên **PowerShell**:

```powershell
Select-String -Path logs/g1-run.log -Pattern 'Pause Young','Pause Full','Evacuation Failure','to-space exhausted'
Select-String -Path logs/g1-run.log -Pattern 'Humongous regions','Scan Heap Roots','Merge Heap Roots'
```

Các lệnh trên chỉ **lọc dòng để quan sát**, không tự tạo histogram hoặc tính p99. Chúng có thể cho kết quả rỗng nếu workload không gây ra loại event đang tìm: ví dụ **không có Full GC** thường là tín hiệu tích cực trong phép thử đủ dài, chứ không phải lỗi của lệnh grep.

### 7.2. Phân biệt GC phases có độ trễ lớn

G1 có nhiều hoạt động khi di chuyển objects trong collection set. Các log `gc,phases` có thể cho thấy:

| Phase / trường | Ngữ nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| `Pre Evacuate Collection Set` | Chuẩn bị trước khi di chuyển object. | Kiểm tra chi tiết `gc+phases=debug` nếu bất thường. |
| `Evacuate Collection Set` | Di chuyển object sống từ các regions được thu gom. | Live data nhiều, tham chiếu phức tạp, số GC workers và băng thông bộ nhớ. |
| `Post Evacuate Collection Set` | Công việc hoàn tất sau evacuation, gồm cleanup/reference-related work. | Phân tích sub-phases như reference processing. |
| `Merge Heap Roots` | Kết hợp các tập heap roots/remembered sets phục vụ evacuation. | Mức độ cross-region references và remembered-set cost. |
| `Scan Heap Roots` | Quét các tham chiếu từ heap khác vào collection set. | Xem scanned/pending cards, lượng cập nhật tham chiếu, kích thước regions. |
| `Object Copy` | Sao chép các object sống. | Tỷ lệ survivor/live-set lớn; có thể cần giảm retention hoặc điều chỉnh heap. |
| `gc+cpu: User/Sys/Real` | CPU và wall time của một GC pause. | CPU contention, swapping/page faults, storage logging, oversubscription. |

Ví dụ workload trong bài ghi liên tục vào `slots[index].reference`, vì vậy **có thể** tạo áp lực lên các cơ chế remembered sets khi các đối tượng trải qua nhiều thế hệ/regions. Nhưng **không được suy** “`Scan Heap Roots` tăng là bug của JEP 475”: phase đó thuộc hoạt động G1 GC, còn JEP 475 thay đổi **thời điểm mở rộng machine-code barrier trong C2**.

### 7.3. Đọc occupancy đúng mức

Dòng:

```text
GC(7) Pause Young (...) 230M->86M(512M) 11.200ms
```

cho thấy **heap đã dùng giảm** qua một collection. `86M` **không phải lúc nào cũng là live set chính xác** của toàn bộ heap: một young GC chưa quét mọi old region và có thể giữ dữ liệu chưa cần thu hồi ở old generation. Nếu `heap after GC` cứ tăng qua **nhiều GC cycles tương đương**, hãy điều tra tỷ lệ object sống lâu, cache ứng dụng, queue backlog hoặc leak, nhưng đừng kết luận leak chỉ từ hai sự kiện liên tiếp.

Với G1, quan sát thêm `Eden regions`, `Survivor regions`, `Old regions` và `Humongous regions`. Một ứng dụng có tổng heap lớn nhưng **không** bị GC pressure nếu allocation rate thấp và live set ổn định; ngược lại heap nhỏ có thể làm G1 collection liên tục dù RSS chưa chạm giới hạn container.

## 8. Tính số liệu đúng từ log — không nhầm mẫu với kết quả thật

### 8.1. Tổng duration và GC pause percentiles

Giả sử một phép đo có `N` lần dừng STW với durations `d1, d2, …, dN` (milliseconds). Những metric cơ bản:

```text
Total pause time (ms) = d1 + d2 + ... + dN
Mean pause (ms)       = Total pause time / N
Max pause (ms)        = max(d1, ..., dN)
STW pause ratio (%)   = Total pause time / elapsed wall time * 100
```

Trong công thức cuối, **wall time phải cùng đơn vị milliseconds**. Đây là tỷ lệ thời gian ứng dụng bị dừng do **những GC STW events đã đo**, **không** bao gồm toàn bộ chi phí CPU của GC concurrent, JIT hoặc mọi safepoint ngoài GC.

Để tính p95/p99:

1. Chọn chính xác tập pauses cần đo (ví dụ **tất cả STW G1 pauses**, hoặc tách young/mixed/full).
2. Sắp xếp tăng dần durations.
3. Sử dụng một định nghĩa quantile thống nhất (nearest-rank, linear interpolation hoặc định nghĩa của công cụ), ghi rõ phương pháp.
4. Báo cáo cả **N**, **max** và khoảng thời gian đo. p99 trên 10 lần GC là số liệu rất kém ổn định.

Ví dụ **giả định**, trong một lượt chạy dài 60 giây có tổng thời gian các GC STW pauses là **1.200 ms**:

```text
STW pause ratio = 1.200 ms / 60.000 ms × 100 = 2%
```

Số `2%` chỉ nói về tổng thời gian pause trong ví dụ; **không có nghĩa** “GC chỉ tiêu thụ 2% CPU”, vì các GC worker có thể chạy song song và G1 còn có concurrent work.

### 8.2. Throughput và allocation rate

Ở ví dụ `G1Workload`:

```text
ops_per_sec = operations / elapsed_seconds
```

Đây là **throughput trung bình trên cả 60 giây**, bao gồm thời kỳ JIT warm-up đầu tiên. Nếu JDK A có C2 compilation nhanh hơn, số này có thể nhạy với warm-up; điều đó **hợp lý** nhưng chưa đủ để phân biệt compiler improvements và GC changes.

**Allocation rate** biểu thị số byte cấp phát trong một khoảng thời gian:

```text
allocation_rate_MBps = allocated_bytes_in_interval / interval_seconds / 1_000_000
```

GC logs chứa thông tin thay đổi heap và region sizes, nhưng **không cho một phép đếm chính xác mọi byte cấp phát của application trong mọi tình huống**. Muốn đo allocation chính xác hơn theo thread/type, dùng **JFR allocation events**, profiler hoặc counters có ý nghĩa rõ ràng, rồi kiểm tra overhead đo. **Không** suy ra allocation bytes bằng cách lấy `heap_before - heap_after`: đó là lượng heap giảm trong một collection, không phải lượng đã cấp phát.

### 8.3. Vì sao latency ứng dụng và GC pause p99 khác nhau?

Ví dụ một request mất 300 ms trong khi GC pause dài nhất là 20 ms. Phần lớn 300 ms có thể nằm ở database, network, lock contention hoặc CPU queueing. GC pause chỉ là một thành phần trễ. Ngược lại, một GC pause xảy ra lúc không có request đang chờ có thể không tạo ra spike rõ trên biểu đồ request latency.

**Luôn đặt GC events và ứng dụng metrics trên cùng timeline**, so sánh timestamps, load level và CPU metrics. Nếu p99 request tăng còn GC pauses không tăng, chuyển hướng điều tra sang I/O, queue/thread pool, lock, JIT warm-up, Linux scheduling hoặc hạ tầng — đừng tiếp tục vặn các tùy chọn G1 chỉ vì service viết bằng Java.

## 9. Thu thêm JFR, `jcmd` và `jstat`

### 9.1. JFR: bổ sung dữ liệu compiler và allocation

JDK Flight Recorder (*JFR*) cho phép lưu sự kiện JVM có timestamp với overhead tương đối thấp khi cấu hình hợp lý. Để ghi **một lượt thử riêng** với JFR (không trộn số liệu throughput với lượt không bật JFR nếu chưa kiểm soát overhead):

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*:file=logs/g1-jfr.log:time,uptime,level,tags:filecount=3,filesize=20M' \
     '-XX:StartFlightRecording=filename=logs/g1-run.jfr,settings=default,dumponexit=true' \
     G1Workload 60
```

PowerShell:

```powershell
java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*:file=logs/g1-jfr.log:time,uptime,level,tags:filecount=3,filesize=20M" "-XX:StartFlightRecording=filename=logs/g1-run.jfr,settings=default,dumponexit=true" G1Workload 60
```

Đọc kết quả:

```bash
jfr summary logs/g1-run.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.Compilation logs/g1-run.jfr
```

Một số event không xuất hiện nếu chúng không xảy ra hoặc cấu hình `.jfc` không bật chúng. Để **profiling sâu trong thời gian ngắn**, có thể dùng `settings=profile`, xem bằng **Java Mission Control (JMC)** hoặc xuất các sự kiện phù hợp; thường có thêm overhead so với `settings=default`. Không bật heap statistics/histogram chỉ để đo pause vì tính năng đó có thể gây thêm các GC đáng kể.

**Đánh giá JEP 475:** JFR compilation events, compiler CPU và quá trình warm-up **có liên quan trực tiếp hơn** tới JEP 475 so với tổng số dòng GC. Có thể kết hợp JFR với profiler/JMH để phân tích CPU sample và compilation overhead, nhưng tránh kết luận nhân quả từ một con số đơn lẻ.

### 9.2. `jcmd`: quan sát JVM đang chạy

Với process ứng dụng có PID `12345` (thay bằng PID thật):

```bash
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 Compiler.codecache
jcmd 12345 Compiler.queue
jcmd 12345 JFR.check
```

Các lệnh này **không yêu cầu chương trình Java tự chứa logic introspection**, nhưng cần quyền truy cập phù hợp và `jcmd` có trong JDK/container. `GC.heap_info` là snapshot, không đủ để chứng minh không leak. `Compiler.codecache` và `Compiler.queue` hỗ trợ nhận biết code cache/compilation queue nhưng chỉ là các lát cắt thời điểm; ghép chúng với timeline warm-up.

Nếu service chưa bật JFR, có thể bắt đầu một recording có thời lượng từ ngoài:

```bash
jcmd 12345 JFR.start name=g1check settings=default duration=60s filename=g1check.jfr
```

Chỉ gọi khi có quyền quản lý process và được phép tạo dữ liệu chẩn đoán. Recording có thể chứa stack traces, đường dẫn và metadata đáng bảo vệ. Nếu container thiếu `jcmd`, không nên thay image runtime production chỉ vì một lệnh demo; dùng công cụ quản trị/profiling được phê duyệt trong môi trường đó.

### 9.3. `jstat`: mẫu counters nhanh

```bash
jstat -gcutil 12345 1000 10
```

Lệnh lấy **10 samples**, cách nhau khoảng **1.000 ms**, của các GC utilization/counters có sẵn. Nó hữu ích để quan sát xu hướng YGC/FGC, trạng thái generations, nhưng **không cho histogram p99 GC pause** hoặc ngữ cảnh nguyên nhân như `gc+phases`. Các cột và ý nghĩa chi tiết có thể khác theo collector/JDK; đọc help của phiên bản dùng thật.

**Không chạy `jcmd GC.run` để “chuẩn hóa” trước mỗi benchmark**: đó là yêu cầu một GC thủ công, làm nhiễu kết quả và không đại diện cho ứng dụng production. Nếu cần trạng thái heap nhất quán, hãy thiết kế quy trình warm-up và so sánh một cách có kiểm soát.

## 10. So sánh JDK 25 LTS và JDK mới mà không quy kết sai cho JEP 475

### 10.1. Tách ba giai đoạn quan sát

| Giai đoạn | Điều nên đo | Vì sao |
|---|---|---|
| **Cold start** | Time to ready, first-request latency, process CPU/RSS, compilation activity, GC đầu tiên. | JDK/runtime/class loading và startup pressure có thể chi phối. |
| **Warm-up** | Thời gian đạt throughput/latency ổn định, JFR `jdk.Compilation`, compiler queue/code cache, GC behavior. | JEP 475 hướng tới giảm overhead **C2 compile time và memory**; cần quan sát đúng giai đoạn này. |
| **Steady-state** | Throughput, request latency histogram, GC pause distribution, allocation rate, process CPU/RSS. | Xác định ứng dụng chịu tải lâu dài như thế nào; tránh được lợi ngắn hạn rồi thoái lui sau nhiều giờ. |

Chương trình `G1Workload` ở mục 5 đo `ops_per_sec` **trung bình trong một lượt chạy**, bao gồm warm-up. Để có **steady-state** đáng tin cậy cho ứng dụng thực, dùng load generator duy trì traffic và phân tích riêng **cửa sổ thời gian sau khi các metrics đã ổn định**. Đừng chạy một JVM 15 giây rồi tắt và nghĩ lần khởi động JVM tiếp theo “đã warm”: JIT compilation state của process đã bị xóa khi nó thoát, trừ các cơ chế AOT chuyên biệt được cấu hình tương thích.

### 10.2. Quy trình A/B có thể lặp lại

1. **Khóa build ứng dụng:** biên dịch một artifact dùng API tương thích JDK 25 (ví dụ `--release 25`) và lưu checksum.
2. **Chọn hai JVM:** một JDK 25 LTS đang được cập nhật và bản JDK mới định nâng cấp. Ghi rõ vendor, patch/build, OS, architecture, container image.
3. **Giữ nguyên cấu hình hợp lệ:** `-XX:+UseG1GC`, `-Xms/-Xmx`, nguồn workload, service dependencies, network, CPU quota, memory limit và logging level.
4. **Tắt biến nhiễu không cần thiết:** không thay cùng lúc AOT cache, GC collector, heap size, tracing agent hoặc framework config. Nếu cần thay, làm thành experiment riêng.
5. **Warm-up có kiểm soát:** với service, dùng một số phút traffic định trước và ghi timestamp khi ổn định; với microbenchmark, ưu tiên JMH thay vì chỉ đo một vòng lặp.
6. **Đo ít nhất vài lần độc lập:** xen kẽ thứ tự bản JDK (A, B, B, A, …) để giảm bias từ CPU nhiệt, filesystem cache hoặc background load; nếu chỉ có một lượt, ghi rõ kết quả là sơ bộ.
7. **Thu cả hai loại dữ liệu:** GC log + JFR/JIT + application load-test metrics; phân tích bằng cùng parser/cách tính percentiles.
8. **So sánh với SLO:** không kết luận tốt hơn chỉ dựa vào một chỉ số. Nếu request p99 xấu dù throughput tăng, tính phù hợp tùy mục tiêu sản phẩm.
9. **Xem xét đổi hành vi ngoài JEP 475:** JDK mới có thể đổi heuristics, compiler optimization, runtime support hoặc logging format; đọc release notes của cả hai bản.
10. **Rollout có khả năng rollback:** canary với cùng chính sách heap/CPU, theo dõi errors, GC, CPU/RSS và SLO thực tế trước khi tăng traffic.

### 10.3. Bảng ghi kết quả cần có trong báo cáo

Điền các số **đo thật**, không thay bằng “nhanh hơn cảm giác”:

| Metric | JDK 25 LTS | JDK mới | Đánh giá/giới hạn |
|---|---|---|---|
| Run count và measurement window | … | … | Giống thời lượng và mức tải |
| Throughput trung vị (requests/s) | … | … | Cao hơn tốt nếu error rate tương đương |
| Request p95/p99 (ms) | … | … | So với SLO latency |
| GC pause p95/p99/max (ms) | … | … | Có đủ số lượng pauses để tin cậy? |
| Tổng STW pause ratio (%) | … | … | Chỉ phản ánh STW, không toàn GC CPU |
| Young / mixed / full GC count | … | … | Xem lý do khi Full GC tăng |
| Allocation (MB/s), old/humongous regions | … | … | Phân biệt workload thay đổi |
| CPU/RSS/cgroup throttling | … | … | Có bottleneck hạ tầng? |
| Compiler activity/warm-up time | … | … | Quan trọng với kỳ vọng về JEP 475 |
| Time to ready và error rate | … | … | Điều kiện chấp nhận nâng cấp |

Nếu kết quả chỉ là ứng dụng tổng hợp `G1Workload`, phải ghi rõ **đó là micro/workload demonstration**; đừng chuyển số đo ops/s thành lời hứa tăng request/s cho hệ thống thật.

### 10.4. Muốn biết **riêng JEP 475** đóng góp bao nhiêu?

Hai bản **JDK 25** và **JDK 27** đều đã áp dụng JEP 475. Phép so sánh của chúng đánh giá **toàn bộ thay đổi của HotSpot/JDK**, không phải phép đo before/after của riêng JEP. Để nghiên cứu nhân quả cần bản build đối chứng có/không có thay đổi JEP 475 trong các điều kiện khác tương đương, đồng thời profile compiler (C2), startup/warm-up và memory use. Đây là công việc chuyên sâu của JVM engineering, **không phải** một phép thử bằng GC flags thông thường.

Trong báo cáo nên dùng câu: **“Workload G1 trên JDK mới thay đổi chỉ số X dưới cấu hình Y”**; tránh câu **“JEP 475 làm p99 GC pause giảm X%”** trừ khi thực sự có bằng chứng đối chứng cô lập.

## 11. Khi nào nên điều chỉnh G1 và điều chỉnh điều gì?

Theo hướng dẫn [Oracle G1 Tuning cho JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html), điểm bắt đầu được khuyến nghị là **G1 với các giá trị mặc định**, có thể đặt `-Xmx` và **pause-time goal** phù hợp. Không nên bê nguyên bộ flags tuning của một collector/JDK cũ sang môi trường mới khi chưa có log chứng minh.

### Chỉ chỉnh một biến tại một thời điểm

| Quan sát thực tế | Định hướng ưu tiên | Không nên làm ngay |
|---|---|---|
| **GC pause p99 cao** nhưng throughput tốt | Phân loại young/mixed/full; xem `gc+phases`, CPU contention; cân nhắc `-XX:MaxGCPauseMillis` **như mục tiêu mềm**. | Không đặt target cực nhỏ rồi cam kết mọi pause dưới ngưỡng. |
| **Throughput thấp** và GC tần suất lớn | Kiểm tra allocation rate/object churn, heap size, GC CPU. Có thể thử heap lớn hơn hoặc nới pause-time goal **sau khi đo**. | Không giảm young-gen cố định chỉ để “GC nhanh hơn”. |
| **Full GC** hoặc evacuation failure | Kiểm tra old occupancy, humongous allocations, allocation/marking balance; cân nhắc giảm live set hoặc tăng heap. | Không che sự cố bằng cách tăng heap vô hạn. |
| **GC `Sys` hoặc `Real` bất thường** | Xem CPU throttling, swapping/page faults, memory commit, filesystem logging và OS metrics. | Không vặn remembered-set flags trước khi kiểm tra hạ tầng. |
| **Humongous regions quá nhiều** | Tìm object lớn, giảm kích thước/chia nhỏ payload; chỉ xem `G1HeapRegionSize` khi đã có lý do. | Không tăng region size cho mọi workload như một mẹo chung. |
| **C2 warm-up dài, compiler queue lớn** nhưng GC pauses ổn | Profile JIT/compiler, startup CPU và code-cache; benchmark đúng phase. | Không cố “sửa” compile cost chỉ bằng `MaxGCPauseMillis`. |
| **Request p99 cao** nhưng GC log bình thường | Kiểm tra DB, network, queueing, lock contention, thread pool, virtual-thread scheduling. | Không kết luận G1 là thủ phạm vì thấy ứng dụng có GC log. |

### Các cờ nên dùng đúng bối cảnh

| Cờ | Ý nghĩa | Lưu ý khi áp dụng |
|---|---|---|
| `-XX:+UseG1GC` | Chọn G1. | Nên cố định trong benchmark để tránh đổi collector ngầm. |
| `-Xmx` / `-Xms` | Giới hạn heap tối đa/ban đầu. | Heap quá nhỏ gây GC dày; heap quá lớn có thể tăng RSS hoặc vượt memory cgroup. |
| `-XX:MaxGCPauseMillis=200` | Đặt **soft goal** cho GC pauses ở mức 200 ms; không phải giới hạn cứng. | G1 điều chỉnh young generation để cố đáp ứng; target thấp có thể giảm throughput. |
| `-XX:+AlwaysPreTouch` | Yêu cầu OS-backed pages sớm hơn, khi phù hợp với heap sizing. | Có thể tăng startup time/RSS ban đầu; đo rõ trước khi dùng. |
| `-XX:G1HeapRegionSize=...` | Điều chỉnh kích thước heap region. | Cờ tuning chuyên sâu; chỉ khi log cho thấy nhu cầu, đặc biệt humongous/remembered sets. |
| `-XX:G1IHOP=...` | Tên option hiện hành về IHOP trong **JDK 27**. | Tên cũ `InitiatingHeapOccupancyPercent` là alias **deprecated** trên JDK 27; chỉ can thiệp khi log cho thấy cần, ưu tiên adaptive IHOP mặc định. |

**Tránh cờ khóa kích thước young generation** như `-Xmn`, `-XX:NewRatio` cho G1 trong thử nghiệm cơ bản: chúng làm mất hoặc giảm khả năng G1 **tự điều chỉnh young generation để đạt pause goal**, theo hướng dẫn Oracle. Đồng thời đừng sử dụng các cờ nội bộ C2/GC chưa được ghi nhận là supported public tuning interface chỉ để “bật JEP 475”: cải tiến đó đã nằm trong implementation từ JDK 24.

### Ví dụ thí nghiệm về pause-time goal

Giữ nguyên app, heap, JDK và logging level, chỉ đổi một cờ:

```bash
# Lượt A: không override pause goal, cho G1 dùng mặc định.
java -Xms512m -Xmx512m -XX:+UseG1GC G1Workload 60

# Lượt B: đặt soft pause goal thấp hơn, kiểm tra trade-off.
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=100 G1Workload 60
```

Hai lệnh trên minh họa **so sánh một biến**; để thật sự phân tích GC, hãy thêm **cùng `-Xlog` options** vào cả hai và thu kết quả ở **các log khác tên**. Đừng tự kết luận lượt B “tốt hơn” nếu chưa đo throughput, pause distribution và CPU. `100` ms chỉ là mục tiêu mềm được chọn để làm thí nghiệm, không phải giá trị khuyến nghị chung cho mọi hệ thống.

## 12. Ánh xạ loại workload tới metric đáng ưu tiên

| Loại workload | Tín hiệu nên quan sát | Rủi ro đánh giá sai |
|---|---|---|
| **Startup/warm-up nhiều class/method** | Time to ready, compilation time, compiler CPU/memory, JFR `jdk.Compilation`, GC đầu chạy. | Chỉ đo GC pause sẽ bỏ qua lợi ích C2 của JEP 475. |
| **Reference-write-heavy** (object graph, cache/queues, actor state) | ops/s, CPU, GC `Scan Heap Roots`/`Merge Heap Roots`, heap/old-regions. | Mặc định mọi reference write đều dẫn đến chi phí barrier giống nhau. |
| **Allocation-heavy ngắn hạn** (serialization, streaming data) | allocation rate, young GC frequency, pause p95/p99, live set. | Tăng heap để che object churn mà không đo chi phí memory. |
| **Object retention / cache lớn** | old occupancy, mixed GC, concurrent marking, Full GC, RSS. | Đồng nhất heap sau young GC với live set chính xác. |
| **Object kích thước rất lớn** | humongous regions, fragmentation, old pressure, Full GC. | Dùng cùng region size/heap flags cho mọi ứng dụng. |
| **Web I/O, nhiều virtual threads** | request latency, blocking/scheduling, network/DB times, GC CPU, heap. | Đổ mọi độ trễ của request cho GC. |
| **Compute thuần, ít allocation** | CPU profiles, C2 optimization, throughput, code cache, compiler warm-up. | Dùng GC log làm nguồn duy nhất cho hiệu năng. |

Mỗi dịch vụ có thể kết hợp nhiều kiểu, nên **chia workload theo endpoint/traffic mix**. Một vài request “đọc dữ liệu nhỏ” không đại diện cho công việc “import 100.000 records và xây object graph”. Nếu sự khác nhau về traffic mix lớn hơn lợi ích tối ưu của JDK, kết luận performance sẽ không đáng tin.

## 13. Quy trình triage khi GC log và hiệu năng bất thường

### Tình huống A — Thấy `Pause Full` trong giờ cao điểm

1. Xác nhận đây là **G1 Full GC** thực sự bằng tên event `Pause Full (G1 Compaction Pause)`, không phải một phase khác có chữ Full.
2. Ghép các event trước đó: `Evacuation Failure`, `to-space exhausted`, `Humongous regions` hoặc `System.gc()`.
3. Đối chiếu memory metrics với **heap size**, old/live occupancy, allocation rate và application cache/backlog.
4. Kiểm tra container OOM/throttling, không chỉ JVM heap. Native memory, metaspace và code cache cũng sử dụng bộ nhớ process ngoài Java heap.
5. Đề xuất **thay đổi một yếu tố** (ví dụ giảm giữ object lâu, giới hạn queue, tăng heap nếu có RAM) và benchmark lại; chỉ can thiệp G1 reserve/region-size nếu có dữ liệu chi tiết.

### Tình huống B — Request p99 tăng nhưng GC pause không tăng

1. Đối chiếu timestamps từ GC log với request-latency graph.
2. Xem p99 của DB/network, lock waits, thread pool queue, CPU saturation, container throttling.
3. Dùng JFR/JMC để điều tra stall, allocation hotspots và compiler activity.
4. Kiểm tra startup/warm-up riêng nếu spike chỉ xuất hiện lúc service vừa mở; **JEP 475 liên quan compilation hơn là một metric pause đơn lẻ**.
5. Không đổi GC flags khi chưa có bằng chứng GC là bottleneck.

### Tình huống C — Throughput tăng nhưng RSS cũng tăng

1. Xem **heap committed/resident**, native memory, metaspace, code cache, threads và cấu hình `-Xms/-Xmx`; **RSS khác heap used**.
2. Kiểm tra cùng số lượng request và dataset. Nếu JDK mới xử lý nhiều hơn trong một khoảng thời gian, số byte cấp phát tổng cũng có thể lớn hơn dù allocation **trên mỗi operation** không đổi.
3. So sánh `bytes allocated/request` và `RSS at steady state`, không chỉ MB/s.
4. Đọc JDK release notes nếu có thay đổi heap sizing/GC ergonomics; giữ khả năng rollback khi vượt memory budget của container.

### Tình huống D — G1 chiếm nhiều thời gian ở `Scan Heap Roots`

1. Bật `gc*=debug` trong một lượt riêng và xem `Pending Cards`, `Scanned Cards`, `Merge Heap Roots`, `Object Copy`.
2. Xác định workload có cập nhật nhiều **cross-region references** hoặc giữ object graph phức tạp không.
3. Kiểm tra allocation rate, region-size, live-set, CPU/GC workers — không kết luận một barrier compiler optimization gây lỗi.
4. Ưu tiên giảm việc tạo/cập nhật object graph không cần thiết ở ứng dụng; chỉ đổi G1 region/refinement settings khi có thử nghiệm kiểm soát.

## 14. Checklist hoàn thành một báo cáo G1 performance

- [ ] Ghi chính xác **JDK version/vendor/build**, OS/CPU, container limits và JVM flags; xác nhận `Using G1`.
- [ ] Ghi rõ **dữ liệu thử**, mức traffic, endpoint mix, concurrency, warm-up duration và measurement window.
- [ ] Bảo đảm các lượt chạy dùng **cùng ứng dụng và artifact**, cùng heap/tuning/log level, không đổi các cờ khác cùng lúc.
- [ ] Thu và lưu **GC log có timestamp** bằng `-Xlog`; quản lý file rotation và dung lượng để không mất dữ liệu quan trọng.
- [ ] Phân loại **young/mixed/full GC**, STW vs concurrent, GC pause distribution, GC CPU và heap trước/sau.
- [ ] Kiểm tra **allocation rate**, old/humongous occupancy và xu hướng heap qua nhiều chu kỳ.
- [ ] Thu throughput, request p50/p95/p99, error rate, readiness, CPU, RSS và container throttling.
- [ ] Có số liệu JFR/compiler để đánh giá **warm-up/C2** nếu muốn liên hệ JEP 475.
- [ ] Tính GC pause ratio với **đúng đơn vị** và phân biệt nó với tổng CPU GC hoặc request latency.
- [ ] Đo **nhiều lượt độc lập**, báo cáo median/distribution và bất thường; giữ cùng phương pháp quantile.
- [ ] Tách **tác động nâng JDK tổng thể** khỏi **đóng góp riêng của JEP 475**; không đưa ra kết luận nhân quả thiếu đối chứng.
- [ ] Đề xuất một thay đổi có mục tiêu, đo trước–sau và ghi rollback plan nếu p99, CPU/RSS hoặc error rate không đáp ứng SLO.

### Mẫu kết luận phù hợp

> Trên workload W, cùng heap H và cùng tải C, cấu hình G1 với JDK mới cho kết quả throughput/latency/CPU/RSS ghi ở bảng. GC logs cho thấy các loại collection và thời gian pause như đã phân tích; JFR cung cấp bằng chứng compiler/warm-up. Vì cả hai JDK đều đã tích hợp JEP 475, đây là **đánh giá nâng cấp JDK tổng thể**, **không** phải phép đo cô lập riêng JEP 475. Quyết định triển khai dựa trên SLO và ngân sách tài nguyên, có điều kiện rollback rõ ràng.

Không điền số `“giảm 20% pause”`, `“tăng 15% throughput”` nếu chưa đo trong đúng môi trường. Kết luận có ích nhất phải **truy vết được tới log, số liệu ứng dụng và cấu hình đã lưu**.

## 15. Câu hỏi tự kiểm tra và bài tập

1. **JEP 475 thay đổi bước nào của C2?** Vì sao GC pause log không đo trực tiếp chi phí compiler IR?
2. Trong dòng `GC(7) Pause Young ... 230M->86M(512M) 11.200ms`, ba con số về heap biểu thị gì? `11.200ms` có phải request p99 không?
3. Nếu GC log có `User=0.18s` và `Real=0.02s` trong một pause, đó có phải lỗi đo thời gian không? Giải thích mối quan hệ với parallel GC workers.
4. Hãy phân biệt **STW pause ratio**, **GC CPU usage**, **allocation rate** và **request p99**. Metric nào dùng để đánh giá throughput bị giảm vì compiler warm-up?
5. Vì sao `-Xlog:gc*=debug` có thể làm nhiễu benchmark throughput nếu chỉ bật cho một trong hai bản JDK?
6. Workload tham chiếu ở mục 5 giữ một mảng `Slot[]` và thay `reference` liên tục nhằm minh họa điều gì? Vì sao vẫn chưa đủ để chứng minh JEP 475 tăng tốc một tỉ lệ cụ thể?
7. Một log có rất nhiều `Pause Young` nhưng không có `Pause Full`. Thông tin nào còn thiếu trước khi quyết định tăng `-Xmx`?
8. Nếu GC pause p99 thấp nhưng service request p99 tăng gấp đôi khi đổi JDK, bạn sẽ tìm dữ liệu gì trước khi tuning G1?
9. Vì sao không dùng `-Xmn` để cố định young generation khi mục tiêu là để G1 tự thích nghi với pause-time goal?
10. Khi JDK 27 báo tên `-XX:InitiatingHeapOccupancyPercent` deprecated, tên mới cần đối chiếu là gì? Có nên đổi IHOP mặc định trong mọi hệ thống không?
11. Thiết kế ba bộ test cho service: **cold start**, **warm-up** và **steady-state**, chỉ rõ metric cùng khoảng thời gian đo của từng bộ.
12. Hai bản JDK 25 và 27 đều đã có JEP 475. Nếu throughput khác nhau, cần thêm kiểu đối chứng nào mới có thể nói riêng JEP 475 là nguyên nhân?

## 16. Tài liệu chính thức và nguồn kiểm chứng

- [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475): thiết kế và mục tiêu chuyển G1 barrier expansion sang cuối pipeline C2; tính năng **chính thức trong Java 24**.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 475 thuộc **performance and runtime improvements**, không phải API preview.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): mô tả lợi ích giảm overhead **C2 compilation time/memory** ở startup và warm-up.
- [Oracle — G1 Garbage Collector Tuning, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): hướng dẫn default tuning, `gc*=debug`, Full GC, humongous, pause phases, throughput và heap sizing.
- [Oracle — Garbage-First (G1) Garbage Collector, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): cấu trúc G1, heap regions, pause phases và công việc concurrent.
- [Oracle — GC Logging Examples, JDK 25](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): ví dụ Unified Logging `gc*`, GC event và `gc+cpu`.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog`, file rotation, các JVM options và cách bật G1.
- [Oracle — `java` launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): xác minh cú pháp logging và GC flags còn áp dụng hiện nay.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): thay đổi tên option `-XX:G1IHOP`; tên `-XX:InitiatingHeapOccupancyPercent` trở thành alias deprecated.
- [Oracle — Troubleshoot Performance Issues Using JFR, JDK 25](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): cách phân tích GC pauses, CPU, allocation và các nguyên nhân phi GC.
- [Oracle — Diagnostic Tools, JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): dùng `jcmd`, `jfr` và công cụ chẩn đoán JVM.
- [Dev.java — Getting Started with JDK Flight Recorder](https://dev.java/learn/jvm/jfr/getting-started/): ví dụ ghi, dừng và đọc JFR qua launcher/`jcmd`.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/): framework benchmark khi cần nghiên cứu micro-level thay vì dựa vào một vòng lặp tự viết.

**Ghi nhớ:** JEP 475 giúp HotSpot **mở rộng G1 barriers muộn hơn trong C2**, với lợi ích quan trọng liên quan **thời gian và bộ nhớ biên dịch ở startup/warm-up**. Để đánh giá **workload G1**, phải kết hợp **GC logs, JFR/compiler telemetry, throughput, latency và tài nguyên process**. Hãy đo trên JDK mới được hỗ trợ, giữ cấu hình kiểm soát, phân biệt **GC pause** với **GC CPU** và **compiler overhead**, rồi tuning/rollout dựa trên SLO chứ không dựa trên kỳ vọng về một JEP đơn lẻ.
