# Chọn ZGC bằng `-XX:+UseZGC` và hiểu chế độ còn lại trong Java 24

> **Chương: ZGC chỉ còn generational — Java 24.** **JEP 490 — ZGC: Remove the Non-Generational Mode** loại bỏ chế độ ZGC **không phân thế hệ** từ **JDK 24**. Khi chọn ZGC bằng `-XX:+UseZGC` trên JDK 24+, JVM chạy **Generational ZGC** mà **không cần** `-XX:+ZGenerational`. Đây là cải tiến chính thức của HotSpot, **không phải preview**, không cần `--enable-preview` và vẫn đúng trên JDK 25–27. Tại thời điểm 29/11/2026, JDK 24 non-LTS đã qua vòng cập nhật thông thường; production nên ưu tiên một bản JDK còn nhận bản vá, chẳng hạn JDK 25 LTS.

## 1. Lịch sử: từ hai chế độ đến chỉ còn generational

**ZGC** là một garbage collector của HotSpot, tối ưu cho **độ trễ tạm dừng GC thấp** bằng cách thực hiện phần lớn công việc thu gom **đồng thời** với các thread Java.

| Bản Java | JEP | ZGC lúc đó | Cách chọn tương ứng |
| --- | --- | --- | --- |
| Java 21 | **JEP 439** | Thêm Generational ZGC dưới dạng tùy chọn, song song với non-generational ZGC | Khi đó dùng `-XX:+UseZGC -XX:+ZGenerational` để bật generational |
| Java 23 | **JEP 474** | **Generational trở thành mặc định bên trong ZGC**; non-generational bị deprecated for removal | `-XX:+UseZGC` chọn generational; lúc đó `-XX:-ZGenerational` còn có thể chọn chế độ cũ |
| **Java 24** | **JEP 490** | **Xóa hẳn chế độ non-generational** | **Chỉ `-XX:+UseZGC`** |
| Java 25 LTS, 26, 27 | Tiếp nối JEP 490 | ZGC chỉ còn cơ chế phân thế hệ | **Chỉ `-XX:+UseZGC`** |

Cần phân biệt **mặc định của ZGC** và **garbage collector mặc định của toàn JVM**. Trong Java 24, nếu đã chọn ZGC thì không còn chế độ non-generational; điều đó **không có nghĩa HotSpot tự chuyển sang dùng ZGC** cho mọi ứng dụng. **G1** vẫn là GC mặc định phổ biến trên nhiều cấu hình server. Muốn ZGC hãy chọn rõ ràng bằng `-XX:+UseZGC`.

### “Non-generational bị xóa” mang nghĩa gì?

- Implementation không phân thế hệ **không còn được cung cấp** như một mode để người dùng lựa chọn.
- Các cờ `+ZGenerational` và `-ZGenerational` **không còn mang ý nghĩa điều chỉnh mode** kể từ JDK 24.
- Không có một API Java, công tắc preview hay cấu hình JVM hiện đại để “khôi phục” implementation đã bị xóa.
- **ZGC vẫn tồn tại và được hỗ trợ**; thứ bị loại là **chế độ cũ**, không phải collector ZGC.

Vì vậy, JEP 490 là **thay đổi cấu trúc của HotSpot**, không phải thay đổi cú pháp Java hay API mà ứng dụng phải import.

## 2. Generational ZGC hoạt động theo nguyên tắc nào?

### Giả thuyết đối tượng chết trẻ

Trong nhiều dịch vụ Java, các object như request DTO, kết quả parsing, chuỗi trung gian và cấu trúc tính toán tạm thời thường **hết được tham chiếu tương đối nhanh**. Chỉ một số ít tiếp tục tồn tại trong cache, session, cấu hình hay các cấu trúc dữ liệu sống lâu.

Generational ZGC quản lý đối tượng theo hai nhóm logic:

- **Young generation**: nơi các object mới thường được cấp phát và được xử lý trong các chu kỳ thu gom trẻ thường xuyên hơn.
- **Old generation**: chứa các object đã sống lâu hơn và được đưa sang sau quá trình **promotion/tenuring** theo chính sách thích nghi của collector.

```mermaid
flowchart LR
    A["Ứng dụng cấp phát đối tượng"] --> Y["Young generation"]
    Y -->|Không còn được tham chiếu| FREE["Thu hồi bộ nhớ"]
    Y -->|Sống qua các chu kỳ phù hợp| O["Old generation"]
    O -->|Không còn được tham chiếu khi được thu gom| FREE
    Y --> MINOR["Young / minor collection"]
    O --> MAJOR["Major collection"]
```

Đây là **mô hình logic**, không phải lời hứa heap ZGC được chia thành hai mảng nhớ liên tục hay hai tỷ lệ kích thước cố định.

**Vì sao có thể hiệu quả hơn?** Nếu phần lớn object chết trẻ, collector có thể thu hồi chúng bằng cách quét young generation mà **không phải truy vết lại toàn bộ những object sống lâu ở mỗi chu kỳ**. Điều này có thể giảm GC CPU overhead trong nhiều workload, nhưng kết quả còn phụ thuộc allocation rate, live set, CPU và cấu trúc tham chiếu.

### Các chu kỳ young và major

Generational ZGC có thể thực hiện **young/minor collections** và **major collections** theo chính sách của JVM. Old generation **không bị bỏ quên**: nếu ứng dụng giữ rồi giải phóng những object lâu dài, bộ nhớ old cũng phải được thu hồi.

- Young collection xử lý các đối tượng tuổi trẻ, thường thường xuyên hơn.
- Major collection bao gồm công việc liên quan tới old generation và có thể có phạm vi rộng hơn.
- Kích thước generations và ngưỡng promotion được ZGC **tự điều chỉnh**.
- Số lượng chu kỳ, thời gian mỗi chu kỳ và thời điểm kích hoạt **không cố định**.
- Tên sự kiện trong GC logs/JMX có thể thay đổi theo JDK và vendor.

**Đừng áp dụng nguyên xi** các công thức về Eden/Survivor/Old của Serial/Parallel/G1 lên ZGC; các collectors có cơ chế quản lý heap khác nhau.

### Generational khác với “mọi GC pause biến mất”

ZGC vẫn có các pha **stop-the-world** ngắn cho những việc nhất định. “Low latency” nói về thiết kế giảm thời gian dừng do GC, **không hứa mọi request có p99 dưới 1 ms**. Ứng dụng vẫn có thể chậm vì allocation stalls, CPU throttling, network, database, khóa đồng bộ hoặc JIT.

## 3. Bật ZGC đúng trên Java 24 trở lên

Để kiểm tra đúng JDK đang chạy:

```sh
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

Nếu build HotSpot hỗ trợ ZGC và cờ hợp lệ, phần GC initialization log cho phép xác nhận collector. Chỉ in `java --version` **chưa đủ** để kết luận ứng dụng đang dùng collector nào.

Chạy ứng dụng:

```sh
java -XX:+UseZGC -Xms256m -Xmx1g -jar service.jar
```

Ý nghĩa:

| Option | Vai trò |
| --- | --- |
| `-XX:+UseZGC` | Yêu cầu HotSpot chọn **ZGC**, từ Java 24 chỉ còn generational |
| `-Xms256m` | Java heap ban đầu/tối thiểu |
| `-Xmx1g` | Giới hạn trên của Java heap |
| `-jar service.jar` | Chạy một JAR có entrypoint hợp lệ |

**Không cần** `-XX:+ZGenerational`, `-XX:+UseGenerationalZGC` hay `--enable-preview` cho JEP 490.

Đối chứng với G1:

```sh
java -XX:+UseG1GC -Xms256m -Xmx1g -jar service.jar
java -XX:+UseZGC -Xms256m -Xmx1g -jar service.jar
```

Lựa chọn collector nên dựa trên **SLO, throughput, CPU và dung lượng RAM**, không dựa trên tên thuật toán mới hơn.

## 4. Dọn các cờ `ZGenerational` đã lỗi thời

Đây là bước bắt buộc khi nâng cấp cấu hình từ Java 21/23:

| Dòng cấu hình cũ | Ý nghĩa lịch sử | Cấu hình Java 24+ |
| --- | --- | --- |
| `-XX:+UseZGC -XX:+ZGenerational` | Chọn mode generational lúc ZGC còn hai mode | **`-XX:+UseZGC`** |
| `-XX:+UseZGC -XX:-ZGenerational` | Chọn non-generational lúc còn tồn tại | **`-XX:+UseZGC`** — không thể chọn mode cũ |
| `-XX:+UseZGC` | Chọn ZGC; mode phụ thuộc phiên bản cũ | **Giữ nguyên** |
| `--enable-preview` | Chỉ phục vụ các tính năng preview khác | **Không liên quan** ZGC |

### JVM cảnh báo hay từ chối?

Sau khi mode bị xóa, **đừng dựa vào một phản ứng nhất định của JVM** với flag cũ:

- Một số bản **HotSpot Java 24/25** vẫn nhận diện tên cờ đã obsolete và in cảnh báo gần như `Ignoring option ZGenerational; support was removed in 24.0`, nhưng **vẫn chạy generational ZGC**.
- Các JDK mới hơn có thể coi nó là **Unrecognized VM option**, làm JVM không khởi động.
- Cảnh báo “ignored” **không chứng minh** `-XX:-ZGenerational` có thể quay lại mode non-generational.

Vì vậy hãy **xóa cả hai biến thể `+ZGenerational`/`-ZGenerational`** khỏi startup scripts, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, container entrypoints, Helm/Kubernetes manifests, các lệnh kiểm thử và tài liệu vận hành.

**Không che dấu cờ sai** bằng cách đưa `-XX:+IgnoreUnrecognizedVMOptions` vào production. Điều đó có thể che cả lỗi gõ nhầm của một tùy chọn quan trọng khác.

## 5. Các option ZGC vẫn còn giá trị sau Java 24

**Không phải mọi cờ bắt đầu bằng chữ Z đều bị loại bỏ**. Theo hướng dẫn Oracle Java 24 và Java 27, những tùy chọn sau vẫn có ý nghĩa.

| Tùy chọn | Tác dụng | Lưu ý |
| --- | --- | --- |
| `-XX:+UseZGC` | Chọn ZGC | Khi bật trên JDK 24+, là generational-only |
| `-Xmx<size>` | Hard maximum của Java heap | Thường là nút chỉnh quan trọng nhất |
| `-Xms<size>` | Kích thước Java heap tối thiểu/ban đầu | Có tác động đến khả năng trả memory về OS |
| `-XX:SoftMaxHeapSize=<size>` | **Mục tiêu mềm** của heap | Có thể vượt tới `-Xmx` để tránh allocation stalls |
| `-XX:+ZUncommit` | Cho phép trả heap đã commit nhưng không dùng về OS (thường bật sẵn) | Có thể tiết kiệm RSS khi workload hạ tải |
| `-XX:-ZUncommit` | **Tắt** uncommit | Cân nhắc với ứng dụng cực nhạy latency |
| `-XX:ZUncommitDelay=<seconds>` | Thời gian memory rỗi trước khi đủ điều kiện uncommit | Oracle docs ghi mặc định 300 giây |
| `-XX:+AlwaysPreTouch` | Chạm trước các memory pages, giảm một số page faults khi chạy | Có thể tăng thời gian khởi động |
| `-XX:+UseLargePages` | Sử dụng large pages trên OS được cấu hình hỗ trợ | Chỉ bật khi đã đo và kiểm tra quyền/OS |

**Rất dễ nhầm:** `-XX:-ZUncommit` **vẫn hợp lệ** trên JDK 24–27; **`-XX:-ZGenerational` mới là cờ mode lỗi thời**. Không xóa ZUncommit theo các migration snippets cũ thiếu đối chiếu tài liệu JDK hiện hành.

### Soft max khác hard max

```sh
java -XX:+UseZGC \
     -Xms256m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m \
     -jar service.jar
```

ZGC **cố gắng** giữ heap theo soft target 1536 MiB, nhưng **được phép vượt** tới 2 GiB để xử lý tải, tránh phải đợi GC giải phóng memory. Do đó:

- `SoftMaxHeapSize` **không phải** giới hạn cứng.
- `-Xmx` là giới hạn Java heap, **không phải giới hạn tổng bộ nhớ process**.
- Container memory limit còn phải chừa chỗ cho metaspace, direct buffers, thread stacks, code cache, GC/JIT native metadata và hệ điều hành.

## 6. Để concurrent ZGC hoạt động, cần heap headroom

Khi ZGC đang thu gom, các thread Java vẫn có thể **cấp phát object mới**. Vì thế live set và phần memory trống phải đủ cho **cả chương trình lẫn GC** tiếp tục tiến độ.

Nếu quá ít headroom, có thể xảy ra:

- **Allocation stalls:** ứng dụng phải chờ collector giải phóng heap.
- Tăng p95/p99 request latency dù GC STW pauses ngắn.
- GC threads sử dụng nhiều CPU khi allocation rate tăng.
- `OutOfMemoryError`, hoặc process bị container **OOMKill** nếu vượt memory cgroup.

Với ZGC, **`-Xmx` là nút tuning chủ đạo**. Collector thích nghi với kích thước young/old, ngưỡng tenuring và GC thread count; tránh ép các heuristics nội bộ khi chưa có dữ liệu đo.

### Hai cấu hình minh họa

**Tải dao động, muốn tiết kiệm memory khi rảnh:**

```sh
java -XX:+UseZGC -Xms256m -Xmx2g -jar service.jar
```

Khi uncommit đang bật, ZGC có thể trả lại phần committed heap không còn dùng, **không xuống dưới `-Xms`**.

**Chấp nhận bộ nhớ cố định để giảm chi phí commit/uncommit:**

```sh
java -XX:+UseZGC \
     -Xms2g -Xmx2g -XX:+AlwaysPreTouch \
     -jar service.jar
```

Nếu `-Xms = -Xmx`, cơ chế uncommit không có chỗ để giảm committed heap xuống dưới minimum. `AlwaysPreTouch` có thể giảm page-fault spikes nhưng làm startup nặng hơn; **không bắt buộc và không phù hợp mọi ứng dụng**.

**Không dùng các con số heap trên như cấu hình mẫu production**. Hãy đo live set, allocation rate, container RAM/CPU quota và tổng memory process trước khi chọn.

## 7. Ví dụ Java tự chứa để quan sát ZGC

Chương trình sau tạo các object **ngắn hạn** đồng thời giữ một số object qua nhiều vòng lặp. Mục đích là cung cấp **workload nhất quán** để so ZGC và G1, chứ không nhằm chứng minh một object cụ thể đã chuyển vào old generation.

Tạo file **`GenerationalZgcDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class GenerationalZgcDemo {
    private static volatile long publishedChecksum;

    private static long generateLoad(int iterations) {
        byte[][] retained = new byte[256][];
        long checksum = 0;

        for (int i = 0; i < iterations; i++) {
            // Phần lớn mảng có thời gian sống ngắn.
            byte[] shortLived = new byte[4096 + (i & 511)];
            shortLived[0] = (byte) (i & 127);
            shortLived[shortLived.length - 1] = (byte) ((i >>> 2) & 127);

            checksum += shortLived[0] + shortLived[shortLived.length - 1];

            // Một số mảng được giữ qua nhiều lần lặp.
            if ((i & 63) == 0) {
                int slot = (i >>> 6) & 255;
                retained[slot] = new byte[32 * 1024];
                retained[slot][0] = (byte) (i >>> 6);
            }
        }

        for (byte[] array : retained) {
            if (array != null) {
                checksum += array.length + array[0];
            }
        }

        publishedChecksum = checksum;
        return checksum;
    }

    public static void main(String[] args) {
        int iterations = args.length == 0
                ? 150_000
                : Integer.parseInt(args[0]);

        if (iterations <= 0) {
            throw new IllegalArgumentException("iterations phải > 0");
        }

        long start = System.nanoTime();
        long result = generateLoad(iterations);
        double milliseconds = (System.nanoTime() - start) / 1_000_000.0;

        System.out.println("iterations=" + iterations);
        System.out.println("checksum=" + result);
        System.out.println("published=" + publishedChecksum);
        System.out.printf("elapsedMs=%.3f%n", milliseconds);

        for (GarbageCollectorMXBean bean
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean: " + bean.getName()
                    + ", count=" + bean.getCollectionCount());
        }
    }
}
```

**Biên dịch bằng JDK 24** (chỉ dùng Java API chuẩn):

```sh
javac --release 24 GenerationalZgcDemo.java
```

**Chạy và lưu GC logs với ZGC:**

```sh
java -XX:+UseZGC \
     -Xms128m -Xmx256m \
     -Xlog:gc*,safepoint:file=zgc-run.log:time,uptime,level,tags \
     GenerationalZgcDemo 150000
```

**Chạy đối chứng với G1:**

```sh
java -XX:+UseG1GC \
     -Xms128m -Xmx256m \
     -Xlog:gc*,safepoint:file=g1-run.log:time,uptime,level,tags \
     GenerationalZgcDemo 150000
```

Trên JDK 25, có thể biên dịch lại với `javac --release 25` rồi chạy không cần preview. Các số lượng iterations và heap sizes chỉ phục vụ **thí nghiệm có kiểm soát**; tránh dùng làm baseline của hệ thống thật mà chưa xem tải và RAM máy.

### Cần nhìn gì trong output?

- Chương trình in `iterations`, `checksum` và thời gian chạy **trên máy hiện tại**.
- Danh sách **GarbageCollectorMXBean** cho biết các bộ đếm GC được runtime phơi bày. Một bản Generational ZGC có thể biểu diễn thông tin qua các bean **minor/major cycles**, nhưng tên/số lượng và sự hiện diện cụ thể là thuộc implementation.
- Các file `zgc-run.log` và `g1-run.log` cung cấp GC initialization, collection events, heap statistics và safepoint events.
- Chạy dưới tải quá nhỏ có thể chỉ xuất hiện ít GC cycles; **không lấy số lần GC cố định làm expected output**.

**Giới hạn:** việc tạo byte arrays trong source không bảo đảm mọi allocation còn tồn tại sau tối ưu JIT, và không có bảo đảm mỗi object ở `retained` được promote sang old generation. Dùng JFR/GC logs để quan sát điều thực tế xảy ra. Một lần chạy có `System.nanoTime` chỉ là kết quả khám phá, **không phải JMH benchmark**.

## 8. GC logs: phân biệt collector, GC pauses và allocation stalls

Đối với dịch vụ thực, thêm unified logging:

```sh
java -XX:+UseZGC -Xms256m -Xmx1g \
     -Xlog:gc*:file=zgc.log:time,uptime,level,tags \
     -jar service.jar
```

Những điểm nên đọc:

| Log/metric | Câu hỏi cần trả lời |
| --- | --- |
| GC initialization | JVM **thực sự chọn ZGC** hay đang chạy G1/collector khác? |
| Young/minor collections | Tần suất thu gom object trẻ có tương ứng allocation rate? |
| Major collections | Có áp lực từ đối tượng sống lâu, old generation và live set? |
| Pauses | Các pha stop-the-world ngắn bao nhiêu? |
| Concurrent phases | CPU và thời gian xử lý đồng thời có lớn không? |
| Allocation stalls | Ứng dụng đã phải đợi GC vì thiếu không gian heap? |
| Heap used/committed/reserved | Phân biệt **dữ liệu còn sống**, bộ nhớ được commit và không gian địa chỉ dự trữ |
| Uncommit | Bộ nhớ đã trả cho OS, có các đợt commit trở lại không? |

**Không dùng một regex duy nhất** cho toàn bộ JDK/vendor. GC log có thể dùng tên như *Minor Collection* và *Major Collection*, nhưng câu chữ/tags/format không phải public Java API bất biến.

### Quan trọng: “GC pause rất ngắn” vẫn có thể có p99 cao

Giả sử GC pause chart trông đẹp, nhưng p99 endpoint tăng khi traffic tăng mạnh. Có nhiều giả thuyết độc lập cần kiểm tra:

1. **Allocation stalls** vì Java heap thiếu headroom.
2. GC concurrent threads tranh CPU với các application threads.
3. Container bị CPU throttling hoặc giới hạn memory.
4. Page faults, swap hoặc ghi/đọc native memory.
5. Database/HTTP timeout, lock contention hoặc thread pool queues.
6. Class loading, JIT warm-up, xử lý ứng dụng không liên quan GC.

Đừng gán mọi biến động độ trễ cho stop-the-world GC. **Thu thập cả metrics cấp ứng dụng**: p50, p95, p99, p99.9 latency, throughput, error rate, memory RSS và CPU.

## 9. Java Flight Recorder và công cụ vận hành

**Java Flight Recorder (JFR)** cho phép quan sát GC cùng CPU và allocation activity.

```sh
java -XX:+UseZGC -Xms128m -Xmx256m \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
     GenerationalZgcDemo 150000
```

Đọc file JFR:

```sh
jfr summary zgc.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.GCPhasePause zgc.jfr
```

Các events thực sự xuất hiện phụ thuộc cấu hình recording, thresholds, phiên bản JDK và workload. **Không kết luận “không có GC”** chỉ vì bản ghi không có một event khi cấu hình đang tắt nó hoặc chương trình kết thúc quá nhanh.

Khi ứng dụng đang chạy, có thể kiểm tra bằng JDK tool:

```sh
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

Thay `<PID>` bằng PID của tiến trình Java. Trong container, cần quyền attach phù hợp và image có thể không đóng gói `jcmd`. Nếu cần phân tích tập trung, kết hợp JFR và telemetry của service thay vì lệ thuộc một lệnh chẩn đoán chỉ chạy trên developer machine.

```mermaid
flowchart TD
    A["Startup: -XX:+UseZGC"] --> B["Kiểm tra GC init log"]
    B --> C["Young/Major cycles và allocation stalls"]
    C --> D["JFR: GC, CPU, allocation"]
    D --> E["App metrics: p99, throughput, lỗi"]
    E --> F{"Đạt SLO, CPU và RAM budget?"}
    F -->|Có| G["Lưu baseline và theo dõi"]
    F -->|Không| H["Rà headroom, tải, JDK settings"]
    H --> C
```

## 10. ZGC hay G1: chọn theo SLO chứ không theo mốt

ZGC và G1 **đều là garbage collectors nghiêm túc và phân thế hệ**, nhưng có các chiến lược khác nhau.

| Tiêu chí | Generational ZGC | G1 |
| --- | --- | --- |
| Mục tiêu thiết kế | **Rất thấp về GC pause latency**, nhiều công việc concurrent | Cân bằng throughput, footprint và mục tiêu pause |
| Cách chọn | `-XX:+UseZGC` | `-XX:+UseG1GC` |
| Đặc điểm generations | ZGC tự điều chỉnh young/old | G1 quản lý generations qua regions và chính sách riêng |
| Phần việc đồng thời | Phần lớn GC work chạy cùng mutators | Có nhiều pha concurrent và các evacuation pauses |
| CPU/throughput trade-off | Có thể tốn thêm CPU để duy trì pause thấp | Có thể tốt hơn khi workload ưu tiên throughput |
| Nhạy với memory headroom | **Rất quan trọng** để GC chạy đồng thời với allocation | Vẫn cần headroom, nhưng với thuật toán khác |
| Có nên benchmark? | **Có** | **Có** |

**Không tồn tại collector tốt nhất cho mọi workload.** Nếu ứng dụng chủ yếu chờ mạng và p99 tăng do database, chuyển collector sẽ không giải quyết nguồn gốc vấn đề. Nếu nhiều request có SLO khắt khe và GC pauses góp phần đáng kể vào tail latency, ZGC có thể đáng thử.

### Bộ chỉ tiêu dùng khi A/B test

- **Độ trễ:** p50/p95/p99/p99.9, so cùng phân phối tải.
- **Throughput:** request/giây hoặc operation/giây, tính số lỗi và timeout.
- **CPU:** application CPU, concurrent GC CPU và container throttling.
- **Heap:** live set, maximum committed, allocation rate, promotion pressure.
- **Total RSS:** heap + metaspace + native/direct buffers + JVM runtime.
- **GC:** minor/major cycles, pause distribution, allocation stalls.
- **Ổn định:** chạy nhiều JVM forks và workload tăng đột ngột, không chỉ test một lần.
- **Tính tái lập:** pin JDK vendor/patch, CPU/OS, RAM, JVM flags, application artifact.

Nếu dùng JMH để thử kernel cấp phát, kết quả microbenchmark **không thay cho** load test của service thực. JDK 24 có nhiều thay đổi khác ngoài JEP 490; chỉ so hai phiên bản JDK **không chứng minh** mọi chênh lệch đều do riêng thay đổi ZGC.

## 11. Lộ trình di trú cấu hình Java 21/23 sang Java 24+

**Bước 1 — Kiểm kê nơi lưu JVM flags.** Tìm trong startup scripts, systemd services, Dockerfiles, Helm/Kubernetes manifests, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Maven/Gradle test JVM arguments, CI pipeline và các template triển khai.

**Bước 2 — Xóa cờ ZGenerational lịch sử.**

```sh
# Các cách viết lịch sử (KHÔNG đem vào JDK 24+):
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
java -XX:+UseZGC -XX:-ZGenerational -jar app.jar

# Hình thức hiện hành trên Java 24+:
java -XX:+UseZGC -jar app.jar
```

**Bước 3 — Không xóa nhầm option khác.** `Xms`, `Xmx`, `SoftMaxHeapSize`, `ZUncommit` và `ZUncommitDelay` vẫn có thể là những lựa chọn hợp lệ. Rà từng option trên JDK đích thay vì xóa tất cả các flag có tiền tố Z.

**Bước 4 — Xác minh thực thi.**

```sh
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

**Bước 5 — Chạy lại smoke/load tests.** Thu thập GC logs, JFR, p99, throughput, CPU, memory/RSS, allocation stalls và hoạt động dưới tải đột biến. Thêm bước xác nhận container memory limit **lớn hơn toàn bộ memory process cần dùng**, không chỉ nhìn Java heap.

**Bước 6 — Chọn phiên bản được bảo trì.** Java 24 là non-LTS và không còn thuộc dòng cập nhật phổ biến. Với ứng dụng production mới, ưu tiên một **JDK còn nhận bản vá** (ví dụ Java 25 LTS) cùng chính sách rebuild runtime images nếu dùng `jlink`.

## 12. Ma trận kiểm thử tính đúng và khả năng vận hành

| Trường hợp | Thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Bật ZGC | `-XX:+UseZGC` trên JDK 24+ | JVM chọn ZGC và khởi động |
| Không bật ZGC | Không truyền cờ chọn collector | Không mặc định suy ra JVM đang chạy ZGC |
| Cờ mode cũ | `+ZGenerational`/`-ZGenerational`, chỉ thử ở môi trường test | Không phụ thuộc vào warning/error; **xóa khỏi cấu hình** |
| Không có preview | Chạy ZGC không có `--enable-preview` | Vẫn hoạt động bình thường |
| Tải cấp phát ngắn hạn | Nhiều object nhỏ hết sống nhanh | Quan sát young/minor activity qua GC logs |
| Đối tượng sống lâu | Giữ dữ liệu qua nhiều chu kỳ | Old/major cycles và heap footprint |
| Heap không đủ headroom | Giới hạn RAM có kiểm soát | Phát hiện stalls/OOME, không thử trên production |
| Tải tăng nhanh | Burst allocations với CPU quota rõ ràng | Theo dõi p99, GC CPU và thời gian phục hồi |
| Soft max | `SoftMaxHeapSize < Xmx` | Có thể vượt soft max, không vượt hard max của heap |
| Uncommit | `Xms < Xmx`, tải giảm | Theo dõi committed memory/RSS và độ trễ |
| Heap cố định | `Xms = Xmx` | Không mong heap được uncommit xuống dưới `Xms` |
| So G1/ZGC | Cùng JDK, artifact, input, CPU và RAM | Đo p99, throughput, CPU, memory và stalls |
| JDK vendor/patch mới | Chạy trên JVM đích đã vá | GC flags, logs và hành vi phù hợp |
| Container | Cgroup quotas giống production | Không có OOMKill/throttling ngoài dự tính |

## 13. Ngộ nhận cần tránh

| Ngộ nhận | Thực tế từ Java 24 |
| --- | --- |
| “`-XX:+UseZGC` vẫn bật mode non-generational.” | **Sai**: Java 24 chỉ còn generational ZGC |
| “Cần `-XX:+ZGenerational` để bật young và old.” | **Sai**: cờ đã obsolete/removed |
| “`-XX:-ZGenerational` khôi phục collector cũ.” | **Sai**: implementation đã bị xóa |
| “Vì JVM chỉ cảnh báo nên cờ cũ còn hiệu lực.” | **Sai**: warning có thể nói rõ flag bị bỏ qua |
| “Generational ZGC là collector mặc định của mọi JVM.” | **Sai**: JVM mặc định có thể chọn G1 |
| “ZGC chỉ thu gom young.” | **Sai**: old generation vẫn được thu gom |
| “ZGC không có GC pauses.” | **Sai**: có pause rất ngắn nhưng không phải bằng 0 |
| “GC pauses ngắn bảo đảm API p99 thấp.” | **Sai**: còn stalls, CPU, network, DB và khóa |
| “`SoftMaxHeapSize` là hard memory limit của container.” | **Sai**: soft heap target, còn native memory nằm ngoài heap |
| “`-XX:-ZUncommit` bị xóa cùng `ZGenerational`.” | **Sai**: vẫn được Oracle JDK 24–27 tài liệu hóa |
| “Có thể cố định young generation bằng cách tuning y hệt G1.” | **Không nên**: ZGC tự điều chỉnh generations |
| “JEP 490 cần `--enable-preview`.” | **Sai**: cải tiến HotSpot chính thức |
| “Benchmark trong JEP bảo đảm app nhanh hơn một tỷ lệ nhất định.” | **Sai**: phải đo workload thật |

## 14. Checklist triển khai

- [ ] Xác định **JDK vendor/patch, OS/CPU, container memory và CPU quotas**.
- [ ] Chọn ZGC bằng **`-XX:+UseZGC`**.
- [ ] Gỡ cả **`+ZGenerational` lẫn `-ZGenerational`** khỏi mọi script, CI và deployment.
- [ ] Không thêm preview flag chỉ để dùng ZGC.
- [ ] Xác minh collector từ **GC initialization logs**.
- [ ] Chọn `-Xmx` đủ headroom cho concurrent GC và live set.
- [ ] Xem `SoftMaxHeapSize` là mục tiêu mềm, **không** thay thế hard max.
- [ ] Không xóa nhầm cờ `ZUncommit` và `ZUncommitDelay`.
- [ ] So sánh footprint với commit/uncommit behavior và startup cost.
- [ ] Thu thập **GC logs, JFR, allocation stalls** và young/major activity.
- [ ] Theo dõi **application p95/p99**, throughput, error rate, GC CPU và RSS.
- [ ] Kiểm thử burst allocations, live set lớn và memory pressure.
- [ ] So với G1 hoặc collector trước đây trên đúng môi trường thực tế.
- [ ] Dùng bản JDK còn nhận **security patches**; rebuild runtime image sau cập nhật nếu có dùng `jlink`.

## 15. Câu hỏi tự kiểm tra

**1. Java 24 còn hai chế độ ZGC không?**

Không. JEP 490 đã xóa non-generational ZGC; chỉ còn Generational ZGC.

**2. Chọn ZGC bằng lệnh nào?**

Dùng **`java -XX:+UseZGC ...`**. Không cần cờ chọn mode riêng.

**3. Nếu JVM không truyền GC flag thì có tự chọn ZGC không?**

Không được suy ra như vậy. Trên nhiều nền tảng, G1 là mặc định; luôn kiểm tra startup log.

**4. Java 25 cảnh báo rồi vẫn chạy khi có `-XX:-ZGenerational` thì sao?**

Flag đó đã **không còn tác dụng chọn non-generational mode**. Hãy xóa để tránh nhầm lẫn và lỗi ở bản JDK sau.

**5. Vì sao ZGC cần heap headroom?**

Vì ứng dụng tiếp tục cấp phát trong lúc GC đang hoạt động đồng thời; nếu thiếu bộ nhớ, có thể phát sinh **allocation stalls**.

**6. `SoftMaxHeapSize` khác `Xmx` ở đâu?**

Một bên là mức mềm mà ZGC cố gắng tuân theo; bên kia là hard limit của Java heap.

**7. `-XX:-ZUncommit` có còn hợp lệ?**

Có. Oracle tiếp tục tài liệu hóa option tắt việc trả memory không dùng về OS trên JDK 24–27.

**8. GC pause ngắn có đủ chứng minh dịch vụ đáp ứng SLO?**

Không. Phải đo **độ trễ ứng dụng, allocation stalls, CPU và resource budgets**.

## 16. Kết luận

**Java 24 không thêm một mode ZGC mới mà xóa mode non-generational**, hoàn tất quá trình chuyển sang generational bắt đầu từ JDK 21 và mặc định từ JDK 23. Cách chọn hiện hành rất đơn giản: **`-XX:+UseZGC`**.

Khi di trú lên Java 24+, hãy **gỡ cờ `ZGenerational`**, kiểm tra các option tuning vẫn còn hợp lệ, cấp heap headroom phù hợp và đo GC/application latency trong đúng tải thực. Để vận hành dài hạn, sử dụng **JDK còn được hỗ trợ**, không giữ Java 24 non-LTS chỉ để khai thác một thay đổi đã được tích hợp vào các phiên bản mới.

## Tài liệu tham khảo chính thức

- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — xóa mode non-generational trong Java 24.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu generational ZGC từ Java 21.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — mode mặc định của ZGC trong Java 23.
- [Oracle Java 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — generational-only, heap, soft max, uncommit và large pages.
- [Oracle Java 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — xác nhận cách cấu hình vẫn phù hợp trên JDK mới.
- [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ghi nhận JEP 490 trong bản phát hành.
- [Oracle Java 23 — Available Collectors](https://docs.oracle.com/en/java/javase/23/gctuning/available-collectors.html) — **chỉ đối chiếu lịch sử** của cờ chọn ZGC mode, không phải hướng dẫn Java 24+.
- [Oracle Java 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseZGC` và các lựa chọn JVM hiện hành.
- [Inside Java — Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/) — cơ sở thiết kế và những số liệu nghiên cứu có giới hạn bối cảnh.
- [Oracle Java 24 — jfr Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — cách xem bản ghi Java Flight Recorder.
- [Oracle Java 24 — jcmd Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — đọc flags và trạng thái heap tại runtime.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chính sách hỗ trợ và bảo mật của từng dòng JDK.
