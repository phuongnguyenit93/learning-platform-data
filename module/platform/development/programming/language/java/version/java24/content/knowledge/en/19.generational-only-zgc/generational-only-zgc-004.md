# Kiểm tra script khởi động và cấu hình GC sau khi nâng cấp: ZGC chỉ còn generational

> **Chương:** ZGC chỉ còn generational  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng từ Java 24 vẫn hữu ích trên JDK mới; phân biệt thay đổi chuẩn, hành vi phụ thuộc phiên bản, lựa chọn vận hành và kiểm thử nâng cấp.  
> **Cập nhật:** 29/11/2026. [JEP 490](https://openjdk.org/jeps/490) đã **loại bỏ non-generational ZGC trong JDK 24**. Với HotSpot JDK 24–27, khi chọn `-XX:+UseZGC`, ZGC hoạt động **generational**; tùy chọn `ZGenerational` đã bị loại bỏ. Từ JDK 27, JVM mặc định chọn **G1** nếu không chỉ định collector, theo [JEP 523](https://openjdk.org/jeps/523). Bài ưu tiên cấu hình **còn áp dụng hiện giờ**; mã lệnh legacy chỉ xuất hiện để nhận diện và di trú, không phải khuyến nghị sử dụng.

## 1. Vấn đề thực tế khi nâng JVM

Một dịch vụ đang chạy JDK 21/23 bằng ZGC non-generational, cấu hình:

```bash
# CŨ — chỉ để nhận diện, KHÔNG dùng lệnh này trên JDK 24+.
java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar service.jar
```

Nâng JDK nhưng giữ nguyên startup flags có thể gây:

- JVM cảnh báo **bỏ qua** một option cũ, khiến app chạy nhưng không còn chế độ mà người vận hành tưởng đang dùng.
- JVM **từ chối khởi động** với `Unrecognized VM option 'ZGenerational'`, tùy version/vendor.
- Người sửa launcher xóa cả `-XX:+UseZGC`, khiến collector được chọn **theo mặc định**, trên JDK 27 là **G1**, trái với yêu cầu độ trễ trước đây.
- Heap/headroom không còn phù hợp sau thay đổi collector, dẫn đến GC pressure, allocation stalls hoặc memory limit bị vượt.
- Dashboard quan sát GC vẫn dùng assumption/event của non-generational ZGC và báo sai.

**Cách sửa đúng khi vẫn muốn ZGC:**

```bash
# JDK 24–27: chọn ZGC; không cần và không được giữ ZGenerational.
java -XX:+UseZGC -Xmx4g -jar service.jar
```

**Cần phân biệt hai câu “mặc định”:**

1. **Bên trong ZGC:** từ JDK 24 chỉ còn **generational**.
2. **Bộ thu gom rác JVM tự chọn nếu không có GC flags:** trên **JDK 27 là G1**, **không phải ZGC**.

Việc loại bỏ `ZGenerational` không làm ZGC trở thành collector mặc định. Muốn giữ ZGC, hãy giữ `-XX:+UseZGC`.

## 2. Dòng thời gian và sự tương thích giữa JDK

| Phiên bản | Cột mốc | Các flags đã từng có ý nghĩa | Hướng sử dụng hiện hành |
|---|---|---|---|
| **Java 21** | [JEP 439](https://openjdk.org/jeps/439): Generational ZGC có thể chọn, non-generational còn là cấu hình phổ biến. | `-XX:+UseZGC -XX:+ZGenerational` bật generational; `-XX:+UseZGC` đơn lẻ có thể chọn chế độ non-generational. | Chỉ cần hiểu để xử lý rollback/migration từ JDK cũ. |
| **Java 23** | [JEP 474](https://openjdk.org/jeps/474): generational trở thành **chế độ mặc định khi chọn ZGC**; non-generational bị deprecate for removal. | `-XX:-ZGenerational` còn có thể chọn legacy mode. | Không mang tùy chọn legacy sang bản mới. |
| **Java 24** | [JEP 490](https://openjdk.org/jeps/490): xóa non-generational ZGC. | `-XX:+UseZGC` chọn ZGC generational; `ZGenerational` không còn tác dụng hỗ trợ. | Xóa mọi `-XX:±ZGenerational`. |
| **Java 25–26** | Tiếp tục chỉ có generational ZGC trong HotSpot. | Chỉ dùng `-XX:+UseZGC` để yêu cầu collector. | Smoke test flags và hiệu năng trên JDK đích. |
| **Java 27** | [JEP 523](https://openjdk.org/jeps/523): **G1 mặc định ở mọi môi trường** khi không chọn collector. | `-XX:+UseZGC` vẫn có để chọn ZGC generational. | Không phụ thuộc vào JVM default khi service có yêu cầu ZGC. |

**Thông tin lịch sử không phải API để dùng mãi:** Nếu một tutorial Java 21 yêu cầu `-XX:+ZGenerational`, điều đó **không còn đúng** cho JDK 24+. Một số bản JDK 24/25 chấp nhận nhưng **in cảnh báo bỏ qua**, một số bản JDK 26/27 trả lỗi; kết luận kỹ thuật vẫn là **loại bỏ flag khỏi script mới**, không dùng `-XX:+IgnoreUnrecognizedVMOptions` để che lỗi.

## 3. Generational ZGC ảnh hưởng tới việc vận hành thế nào?

ZGC là bộ thu gom rác độ trễ thấp: phần lớn công việc thu gom chạy **đồng thời** với các thread ứng dụng. Mô hình generational phân biệt **young generation** chứa đối tượng mới tạo và **old generation** chứa đối tượng sống lâu hơn; JVM tự điều chỉnh quy mô thế hệ, lịch chạy và các ngưỡng phù hợp.

```mermaid
flowchart LR
    A["Ứng dụng cấp phát object"] --> Y["Young generation"]
    Y -->|"Chết sớm"| F["Reclaim memory"]
    Y -->|"Sống đủ lâu"| O["Old generation"]
    O -->|"Khi cần"| C["Concurrent GC cycle"]
    A -.->|"Reference stores"| B["GC barriers và thông tin thế hệ"]
    B -.-> Y
    B -.-> O
```

ZGC thu gom mà không yêu cầu chương trình Java gọi API mới. JVM chọn collector theo flags và nền tảng, không phụ thuộc vào `javac --release 24` hoặc `--enable-preview`.

| Đặc trưng | Lợi ích kỳ vọng | Điều không nên khẳng định |
|---|---|---|
| Phân thế hệ | Xử lý hiệu quả hơn khi phần lớn objects có tuổi thọ ngắn. | “Đổi sang generational luôn tăng throughput của mọi chương trình”. |
| Công việc GC đồng thời | Hỗ trợ low-pause latency cho heap lớn. | “Tất cả pauses luôn bằng 0 hoặc đảm bảo dưới 1ms”. |
| Auto-tuning | Tự điều chỉnh generation size, GC threads, tenuring thresholds. | “Không cần đo heap headroom hoặc allocation stalls”. |
| Cơ chế Java bình thường | Không đổi ngữ nghĩa reference/monitor/JLS ở mã Java. | “Một collector chạy đúng sẽ loại bỏ rủi ro OOME/container kill”. |

## 4. Bảng chuyển đổi JVM flags

| Tùy chọn tìm được | Trạng thái trước nâng cấp | Quyết định cho JDK 24–27 |
|---|---|---|
| **`-XX:+UseZGC`** | Bật ZGC, ý nghĩa mode phụ thuộc JDK trước 24. | **Giữ** nếu muốn dùng ZGC generational. |
| **`-XX:+ZGenerational`** | Chọn generational ZGC trên JDK cũ. | **Xóa**; không còn là lựa chọn cần bật. |
| **`-XX:-ZGenerational`** | Chọn non-generational ZGC legacy. | **Xóa**; chế độ này đã bị loại bỏ. |
| `-XX:+UseG1GC` | Chọn G1. | Dùng nếu **chủ ý** chuyển G1; không bật cùng `UseZGC`. |
| Không truyền cờ GC | Ergonomics chọn collector. | **JDK 27 mặc định G1**; không phù hợp nếu yêu cầu giữ ZGC. |
| `-Xmx<size>` | Maximum Java heap. | **Giữ nhưng đánh giá lại** theo live set và allocation headroom. |
| `-Xms<size>` | Initial/minimum heap. | Tuning riêng cho latency/commit; không bắt buộc bằng `-Xmx`. |
| `-XX:SoftMaxHeapSize=<size>` | Mục tiêu mềm cho heap, **không phải giới hạn cứng**. | Vẫn hỗ trợ với ZGC; có thể tăng tới `-Xmx` khi cần. |
| `-XX:-ZUncommit` | Không trả lại các vùng heap không dùng cho OS. | Vẫn là lựa chọn tuning; cần đo trade-off RSS/latency. |
| `-XX:ZUncommitDelay=<seconds>` | Khoảng chờ trước khi uncommit. | Hợp lệ tùy JDK, đo theo workload. |
| `-XX:+AlwaysPreTouch` | Chuẩn bị trang heap khi start. | Có thể tăng startup/RSS, thích hợp một số cấu hình latency thấp. |
| `-Xlog:gc*`, `-Xlog:gc+init=info` | Log GC. | Hữu ích để xác minh collector, pause và GC pressure. |

### 4.1. Tại sao không dùng tùy chọn bỏ qua lỗi JVM?

Đừng thêm `-XX:+IgnoreUnrecognizedVMOptions` chỉ để process vẫn khởi động với `ZGenerational`. Việc “startup không báo lỗi” có thể che giấu cờ sai, khiến người vận hành tưởng collector đã được chọn nhưng thực tế không phải. **Kiểm kê, xóa và kiểm tra lại** là giải pháp có thể kiểm toán được.

## 5. Tìm cờ legacy ở đâu trong hệ thống?

Không nên chỉ sửa một dòng trong `start.sh`: nhiều lớp có thể **thêm JVM options** mà không hiện ra ở source Java.

| Nơi có thể chứa cờ | Cần kiểm tra |
|---|---|
| Shell/PowerShell/Windows Service | `*.sh`, `*.ps1`, `*.bat`, `*.cmd`, systemd `ExecStart`, service wrapper. |
| Java launcher environment | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS`. |
| Công cụ bên ngoài | `JAVA_OPTS`, `JAVA_OPTIONS` do **framework/buildpack/wrapper tự đọc**; không phải tất cả được `java` tiêu thụ tự động. |
| Docker image | `ENTRYPOINT`, `CMD`, Dockerfile và những script được COPY. |
| Kubernetes | `command`, `args`, `env`, ConfigMap, Helm values, rendered manifest, operator defaults. |
| CI/CD | JVM args của Maven/Gradle, smoke-test jobs, runner environment, release pipeline. |
| Monitoring/APM | Startup hooks và instrumentation agents có thể tự chèn flags. |

### 5.1. Trên Linux/macOS: static scan

```bash
# Chạy tại thư mục dự án được phép kiểm tra; giới hạn đuôi file text.
grep -RInE --include='*.sh' --include='*.yml' --include='*.yaml' \
  --include='Dockerfile*' --include='*.properties' \
  'ZGenerational|UseZGC|UseG1GC|SoftMaxHeapSize' .

# Chỉ in TÊN biến có cờ legacy, không in cả giá trị (có thể chứa secret).
for name in JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS _JAVA_OPTIONS; do
  if printenv "$name" 2>/dev/null | grep -q 'ZGenerational'; then
    printf 'Found ZGenerational in %s\n' "$name"
  fi
done
```

Đừng in nguyên biến chứa credentials/token vào CI log công khai; lọc hoặc che dữ liệu trước khi chia sẻ. Một số cấu hình được tạo động từ Helm/operator hoặc tải từ bên ngoài repository, vì vậy **static scan không chứng minh toàn bộ runtime đã sạch**.

### 5.2. Trên Windows PowerShell

```powershell
Get-ChildItem -Recurse -File -Include *.ps1,*.cmd,*.bat,*.yaml,*.yml,*.properties |
  Select-String -Pattern "ZGenerational|UseZGC|UseG1GC|SoftMaxHeapSize"

@("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS") |
  ForEach-Object {
    $value = [Environment]::GetEnvironmentVariable($_)
    if ($value -match "ZGenerational") {
      Write-Warning "Phát hiện ZGenerational trong biến môi trường $_"
    }
  }
```

Đây là cách tìm lỗi **trên máy hiện hành**. Production có thể chạy qua process manager khác hoặc image khác, cần kiểm tra process thực tế ở phần sau.

## 6. Sửa script khởi động trên Linux và Windows

### 6.1. POSIX shell: `start-service.sh`

```bash
#!/bin/sh
set -eu

JAVA_BIN=java
APP_JAR=service.jar

# JDK 24+: ZGC chỉ còn generational.
exec "$JAVA_BIN" \
  -XX:+UseZGC \
  -Xms512m -Xmx4g \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags \
  -jar "$APP_JAR"
```

`exec` thay shell bằng process Java, giúp container/service manager truyền SIGTERM và exit code theo process thật. `-Xms512m -Xmx4g` **chỉ là số minh họa**, không có nghĩa mọi container 4 GiB đều đủ để đặt `-Xmx4g`. Đường dẫn JAR và policy log phải điều chỉnh theo deployment.

### 6.2. Windows PowerShell: `start-service.ps1`

```powershell
param([string]$Jar = "service.jar")

$jvmArgs = @(
    "-XX:+UseZGC",
    "-Xms512m",
    "-Xmx4g",
    "-Xlog:gc*,gc+init=info:stdout:uptime,level,tags"
)

& java @jvmArgs -jar $Jar
exit $LASTEXITCODE
```

PowerShell sử dụng **array arguments**, không dùng `Invoke-Expression` để ghép chuỗi lệnh nhận từ input không đáng tin cậy. Trên Windows Service, lệnh `java` có thể được resolve bởi một đường dẫn khác `JAVA_HOME`; cần xác minh phiên bản Java thực.

### 6.3. Diff minh họa điều cần sửa

```diff
- java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar service.jar
+ java -XX:+UseZGC -Xmx4g -jar service.jar

- java -XX:+UseZGC -XX:+ZGenerational -Xmx4g -jar service.jar
+ java -XX:+UseZGC -Xmx4g -jar service.jar
```

Hai dòng dấu `-` ở trên là **cấu hình cũ để xóa**, không phải lệnh chạy trên JDK hiện hành. Nếu mục tiêu là **chuyển sang G1**, hãy đánh giá và ghi rõ lý do hiệu năng, không bỏ cờ `-XX:+UseZGC` một cách vô tình.

## 7. Kiểm tra startup và GC thực sự được chọn

### 7.1. Kiểm tra JVM nhận cờ trên đúng bản JDK

```bash
java -version
java -XX:+UseZGC -Xlog:gc+init=info -version

# Với JDK 27: không chỉ định GC → JVM mặc định chọn G1.
java -Xlog:gc+init=info -version
```

Đầu ra GC initialization logs cho thấy collector đang hoạt động, nhưng dòng text và nhãn có thể thay đổi theo vendor và bản JDK. Không viết test dựa vào **đúng một chuỗi log cố định**. Nếu build JVM hoặc kiến trúc không hỗ trợ ZGC, chương trình có thể không khởi động; phải phát hiện trong CI.

### 7.2. `PrintFlagsFinal` trên Linux và PowerShell

```bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseZGC|UseG1GC|SoftMaxHeapSize|ZUncommit'
```

```powershell
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'UseZGC|UseG1GC|SoftMaxHeapSize|ZUncommit'
```

Kiểm tra `UseZGC` có hiệu lực, không cấu hình đồng thời hai collector. Nhưng lệnh này **khởi tạo JVM mới**; chưa chứng minh process đã được deploy dùng cùng options.

### 7.3. Process đang chạy: `jcmd`

```bash
# Thay PID 12345 bằng PID thực, chạy trên host/namespace và user phù hợp.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
```

Các lệnh trên giúp xác nhận **JDK build**, flags khởi động và tình trạng heap của JVM thực. `VM.flags -all` có thể xem danh sách rộng hơn nếu runtime hỗ trợ. `jcmd` cần quyền attach/cùng user, không phải mọi container runtime image đều có công cụ; dùng logs/metrics khi quyền attach không được cấp. **Không đăng toàn bộ output `VM.command_line`** lên tickets công khai nếu launcher có token/secret.

## 8. GC logging và Java Flight Recorder sau nâng cấp

### 8.1. Cấu hình log có rotation

```bash
java -XX:+UseZGC -Xms512m -Xmx4g \
  -Xlog:gc*,gc+init=info:file=zgc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar service.jar
```

Quan sát chu kỳ GC, memory occupancy, mức tạm dừng, các dấu hiệu allocation stall và collector lúc init. Trong container, gửi log ra stdout cũng có thể thích hợp hơn ghi file. Dùng `java -Xlog:help` để kiểm tra các tag/level được hỗ trợ; không bật mọi tag ở `trace` trong production nếu chưa đo logging overhead.

### 8.2. JFR và giới hạn observability trên JDK 27

```bash
java -XX:+UseZGC -Xms512m -Xmx2g \
  -XX:StartFlightRecording=filename=zgc.jfr,dumponexit=true,settings=profile \
  -jar service.jar
jfr summary zgc.jfr
```

**Lưu ý JDK 27 (JDK-8382740):** Oracle đã **vô hiệu hóa sự kiện `jdk.OldObjectSample`** khi dùng generational ZGC vì tác động hiệu năng do weak references trong old generation. Một số bản cập nhật khác cũng có thể backport thay đổi này. Do đó:

- Dashboard leak profiling phụ thuộc sự kiện này có thể **không có dữ liệu**, dù GC hoạt động bình thường.
- Thiếu sự kiện **không chứng minh** ứng dụng không bị memory leak.
- Sử dụng các JFR events/heap metrics còn được hỗ trợ, heap dump hoặc những công cụ phù hợp, nhưng đánh giá chi phí thu thập.
- Ghi nhận thay đổi observability như một phần migration; không chỉ kiểm tra service có phản hồi HTTP.

## 9. Ví dụ Java xác minh JVM và chạy workload cấp phát

File `ZgcRuntimeAudit.java` dùng API Java chuẩn. Nó in phiên bản VM, các GC MXBeans và tạo những object ngắn sống để quan sát log. Ví dụ này **không thay đổi GC** và không đảm bảo số collection cố định.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.RuntimeMXBean;

public final class ZgcRuntimeAudit {
    private static volatile byte[][] retained;

    public static void main(String[] args) throws InterruptedException {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

        System.out.println("VM: " + runtime.getVmName());
        System.out.println("Version: " + runtime.getVmVersion());
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("Collector: %s, cycles=%d%n",
                    gc.getName(), gc.getCollectionCount());
        }

        byte[][] slots = new byte[32][];
        for (int i = 0; i < 2048; i++) {
            int index = i % slots.length;
            slots[index] = new byte[256 * 1024];
            slots[index][0] = (byte) i;
        }
        retained = slots;

        System.out.println("Heap used bytes: "
                + memory.getHeapMemoryUsage().getUsed());
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("After allocations: %s, cycles=%d%n",
                    gc.getName(), gc.getCollectionCount());
        }
        int seconds = args.length == 0 ? 0 : Integer.parseInt(args[0]);
        if (seconds > 0) {
            Thread.sleep(seconds * 1_000L);
        }
    }
}
```

Chạy bằng đúng JDK 24 hoặc mới hơn:

```bash
javac --release 24 ZgcRuntimeAudit.java

java -XX:+UseZGC -Xms128m -Xmx512m \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags ZgcRuntimeAudit

java -XX:+UseG1GC -Xms128m -Xmx512m \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags ZgcRuntimeAudit
```

Chương trình phân bổ tổng cộng khoảng 512 MiB **qua nhiều lượt** nhưng chỉ giữ tối đa 32 mảng 256 KiB (~8 MiB) tại một thời điểm, cộng overhead. Số collector beans, tên bean, số chu kỳ và kết quả memory dùng phụ thuộc JVM, GC, JIT và thời điểm đo. **Không hard-code số collection hoặc tên bean** trong test tính đúng. Nếu cần cho `jcmd` attach, truyền tham số số giây như `ZgcRuntimeAudit 10`.

## 10. Heap sizing và độ trễ sau khi chuyển sang ZGC generational

Tài liệu Oracle của JDK 24 và 27 đều nhấn mạnh: với ZGC, yếu tố tuning quan trọng nhất thường là **`-Xmx`**. ZGC thu gom đồng thời với ứng dụng đang cấp phát, nên heap cần chứa **live set** và có đủ **headroom** để các thread Java tiếp tục phân bổ khi GC xử lý.

| Chỉ số | Nếu bị giới hạn | Cách xử lý đúng |
|---|---|---|
| **Live set** | Không đủ chỗ cho dữ liệu còn sống. | Đo retained heap, giảm giữ object hoặc tăng max heap hợp lý. |
| **Allocation rate** | GC không theo kịp lượng cấp phát mới. | Profile allocations, xem CPU GC và headroom. |
| **GC CPU / throttling** | Concurrent GC threads bị tranh CPU, tail latency có thể xấu. | Đo CPU quota, thread pressure và throughput, đừng chỉ tăng cờ GC bừa. |
| **Heap headroom** | Allocation stalls hoặc OOME có thể xảy ra. | Đo heap occupancy, cân nhắc tăng `-Xmx` trong giới hạn RSS. |
| **Container memory** | RSS gồm heap, metaspace, stacks, direct buffers, code cache, native memory. | Giữ khoảng trống ngoài `-Xmx` và quan sát cgroup OOM kill. |
| **Tính ổn định latency** | Commit/uncommit có thể tạo spike; warm-up cũng có chi phí. | Thử `-Xms`/`-Xmx`, `AlwaysPreTouch` với benchmark thực. |

### 10.1. Soft maximum không phải hard limit

```bash
java -XX:+UseZGC -Xms1g -Xmx5g \
  -XX:SoftMaxHeapSize=4g \
  -jar service.jar
```

`-XX:SoftMaxHeapSize=4g` là **mục tiêu mềm** cho heuristic ZGC; khi cần JVM có thể tăng heap lên tới **`-Xmx5g`**. Dù vậy, RSS process còn có native allocations. Không được coi `SoftMaxHeapSize` là hard memory limit của container.

### 10.2. Uncommit và `-Xms = -Xmx`

Mặc định ZGC có thể **trả vùng heap không dùng về OS**. Nó không shrink dưới `-Xms`; nếu `-Xms = -Xmx` thì uncommit bị vô hiệu theo hệ quả của minimum heap.

```bash
# Chỉ thử trong môi trường có đủ RAM; đổi lại là startup/RSS cao hơn.
java -XX:+UseZGC -Xms4g -Xmx4g \
  -XX:+AlwaysPreTouch -jar service.jar
```

Oracle gợi ý cân nhắc cấu hình này khi ưu tiên độ ổn định latency, nhưng **không phải best practice cho mọi service**. Với ứng dụng nhỏ/container bị giới hạn RAM, đánh đổi có thể không chấp nhận được. Chọn giá trị dựa trên heap profiles, allocation pressure và SLA, không copy máy khác.

### 10.3. Không dùng cờ G1 để tuning ZGC

`-XX:G1HeapRegionSize`, `-XX:G1IHOP` và các tham số chỉ phục vụ G1 không thay thế việc đặt `-Xmx` đủ cho ZGC. `-XX:MaxGCPauseMillis` là pause target được Oracle mô tả cho G1/Parallel; đừng dùng để đòi hỏi ZGC đáp ứng mục tiêu cứng. **Tránh bật hai collector cùng lúc**, và đơn giản hóa launcher về các cờ thật sự hỗ trợ.

## 11. Docker, Kubernetes và pipeline release

### 11.1. Container image dùng một collector có chủ đích

```dockerfile
# Minh họa: thay bằng image/version hỗ trợ trong hệ thống thật.
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-XX:+UseZGC", "-Xms512m", "-Xmx2g", "-jar", "/app/service.jar"]
```

Buildpacks/operator có thể thay đổi ENTRYPOINT hoặc chèn JVM flags từ môi trường. Cần kiểm tra **image digest** và command line của Pod thực tế; Java process có thể dùng bản JDK khác bản container tag mong đợi.

### 11.2. Ví dụ Kubernetes container

```yaml
# Đoạn cấu hình riêng lẻ, không phải Deployment đầy đủ.
containers:
  - name: service
    image: registry.example.invalid/service:jdk27
    command: ["java"]
    args:
      - "-XX:+UseZGC"
      - "-Xms512m"
      - "-Xmx2g"
      - "-Xlog:gc*,gc+init=info:stdout:uptime,level,tags"
      - "-jar"
      - "/app/service.jar"
    resources:
      requests:
        memory: "3Gi"
      limits:
        memory: "3Gi"
```

Đây là ví dụ **có chừa** 1 GiB giữa `-Xmx2g` và limit `3Gi` cho các vùng ngoài heap, **không phải công thức chung**. Số memory thực tế tùy direct memory, thread counts, metaspace, JIT, JNI và workload.

### 11.3. CI gate phải kiểm tra cả static config và runtime

1. **Static:** quét các file cấu hình được build/render; **fail nếu vẫn còn chuỗi `ZGenerational`** trên đường chạy JDK 24+.
2. **JVM smoke:** dùng **đúng JDK image đích** chạy `java -XX:+UseZGC -Xlog:gc+init=info -version`; kiểm tra process có start được.
3. **App smoke:** chạy JAR thật với flags như production, kiểm tra health, error logs, collector và memory.
4. **Load tests:** so p50/p95/p99, CPU, heap, allocation stalls, GC pause và RSS ở tải đại diện.
5. **Observability:** xác minh JFR/GC dashboard còn ý nghĩa, đặc biệt `OldObjectSample` trên bản JDK mới.
6. **Rollback:** lưu image/JDK và tập JVM flags phù hợp; đừng cố giữ cùng startup flags giữa JDK 21 và 27.

## 12. Giữ ZGC hay chọn G1 trên JDK 27?

ZGC thường được xem xét khi **tail latency** quan trọng, nhưng có chi phí concurrent GC và nhu cầu heap headroom. G1 được thiết kế cân bằng throughput và pause goal cho nhiều ứng dụng; trên JDK 27 nó đã là collector mặc định trong mọi môi trường.

| Mục tiêu vận hành | Lựa chọn nên thử | Phép đo bắt buộc |
|---|---|---|
| Rất nhạy với p99/p999, heap lớn | ZGC generational với `-XX:+UseZGC`. | Allocation stalls, CPU GC, memory headroom, p99. |
| Cân bằng throughput/latency với ít tuning | G1 (mặc định JDK 27 hoặc `-XX:+UseG1GC`). | Throughput, p95/p99, GC pauses, CPU/RSS. |
| Batch throughput lớn | Thử G1/Parallel/ZGC trên cùng JVM đích. | Jobs/sec, total CPU, memory, pause acceptability. |
| Container nhỏ, RAM hạn chế | Benchmark thực trước khi chọn. | Peak RSS, native overhead, startup và OOM kills. |

```bash
# Cùng JDK, cùng bộ artifact và giới hạn tài nguyên:
java -XX:+UseG1GC -Xms1g -Xmx4g -Xlog:gc* -jar service.jar
java -XX:+UseZGC  -Xms1g -Xmx4g -Xlog:gc* -jar service.jar
```

**Không** so một bản JDK 23 non-generational ZGC với JDK 27 G1 rồi gán toàn bộ chênh lệch cho JEP 490: còn nhiều thay đổi JIT, GC, compact object headers, AOT và runtime. Để quyết định collector hiện hành, so **G1 và ZGC trên cùng bản JDK**, cùng container, cùng workload và điều kiện warm-up.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `Unrecognized VM option 'ZGenerational'` | Flag đã bị loại, JVM không nhận. | Xóa cả `-XX:+ZGenerational` và `-XX:-ZGenerational`. |
| Cảnh báo `Ignoring option ZGenerational` nhưng app vẫn chạy | Cờ đã obsolete, không còn làm thay đổi GC mode. | Xóa flag dù JVM chưa dừng; tăng kiểm tra static trong CI. |
| JDK 27 chạy G1 dù trước đây dùng ZGC | Launcher bị bỏ mất `-XX:+UseZGC`. | Giữ `UseZGC` nếu đó là mục tiêu; verify bằng log/flags. |
| Có cả `UseZGC` và `UseG1GC` | Nhiều nguồn injection flags xung đột. | Hợp nhất cấu hình để chỉ có một lựa chọn collector. |
| Startup vẫn báo cờ cũ dù script đã sửa | Biến môi trường, Helm-rendered config, image wrapper. | Kiểm tra process thực qua `jcmd` và image entrypoint. |
| `java -version` đúng nhưng service chạy bản Java khác | Nhiều Java installations hoặc image chưa deploy. | `jcmd PID VM.version`, image digest và runtime logs. |
| Service xuất hiện allocation stalls hoặc OOME | Heap headroom thiếu hoặc concurrent GC không theo kịp allocation. | Đo live set, allocation, GC CPU, cgroups; điều chỉnh capacity. |
| RSS cao hơn `SoftMaxHeapSize` | Soft max không phải giới hạn cứng, còn vùng ngoài heap. | Theo dõi `-Xmx`, native memory, RSS/container. |
| JFR không có `jdk.OldObjectSample` trên JDK 27 | Event bị disabled cho generational ZGC. | Dùng diagnostics khác, không kết luận không có leak. |
| GC log không xuất hiện | Sai vị trí log file/permissions/flags hoặc container stdout. | Xác minh `-Xlog:help`, đường dẫn, log rotation. |
| `jcmd` không attach được | Sai namespace/user, image không có tools, policy chặn. | Dùng đúng host/user hoặc observability được cấp. |
| Chạy chậm hơn sau nâng cấp | Không chỉ GC: JDK, heap, CPU quota, workload khác nhau. | Tách phép so collector cùng JDK và phép đo upgrade trước/sau. |

## 14. Checklist có thể đưa vào PR nâng JDK

```text
[ ] Ghi lại JDK vendor, build, OS/CPU và image digest cũ/mới.
[ ] Xác nhận collector đã dùng trước nâng cấp.
[ ] Tìm cờ ZGenerational trong scripts, manifests, CI và env.
[ ] Xóa cả -XX:+ZGenerational và -XX:-ZGenerational ở JDK 24+.
[ ] Giữ -XX:+UseZGC nếu vẫn yêu cầu ZGC.
[ ] Không đồng thời bật cờ chọn G1 và ZGC.
[ ] Đánh giá -Xmx, -Xms, SoftMaxHeapSize, container RSS/headroom.
[ ] Smoke test java -version và -Xlog:gc+init trên JDK đích.
[ ] Smoke test ứng dụng thật, kiểm tra effective JVM flags/logs.
[ ] So sánh p50/p95/p99, CPU, RSS, GC pause và allocation stalls.
[ ] Kiểm tra JFR/GC dashboards, đặc biệt OldObjectSample.
[ ] Canary rollout, xác minh alert và rollback JVM+flags.
```

### 14.1. Một PR được chấp nhận khi nào?

- **Đúng cấu hình:** Không còn `ZGenerational`, đã chỉ định rõ `UseZGC` nếu muốn ZGC.
- **Đúng runtime:** `VM.version`, `VM.command_line` và GC init log của **process thực** khớp với thiết kế.
- **Ứng dụng hoạt động:** startup và health/integration tests đạt, không có cờ bị từ chối hoặc OOME.
- **SLA đạt:** latency, CPU, GC pressure, heap/RSS nằm trong ngưỡng đã thống nhất.
- **Có phương án hồi phục:** rollback cả JDK image lẫn JVM arguments tương thích phiên bản cũ.

Nếu rollback về JDK 21, `-XX:+UseZGC` **không tự bảo đảm** generational mode như JDK 27. Do đó mỗi major JDK cần launcher/config phù hợp; đừng giữ một tập flag dùng chung và giả định semantics giống nhau.

## 15. Bài tập tự kiểm tra

**Bài 1 — Di trú từ JDK 23:** Với `java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar app.jar`, viết launcher JDK 27 vẫn dùng ZGC. *Đáp án:* Xóa `-XX:-ZGenerational`, giữ `-XX:+UseZGC` và kiểm tra GC init log.

**Bài 2 — Hai loại mặc định:** Giải thích vì sao “ZGC chỉ còn generational” **không** đồng nghĩa “HotSpot JDK 27 mặc định chạy ZGC”. *Gợi ý:* JEP 523 chọn G1 nếu không có GC flag.

**Bài 3 — Cờ bị bỏ qua:** App JDK 25 chạy với cảnh báo `Ignoring option ZGenerational`. Có nên để nguyên vì “không ảnh hưởng”? *Gợi ý:* Không; vòng JVM mới có thể dừng startup, và cấu hình không còn phản ánh ý nghĩa.

**Bài 4 — Soft maximum:** Với `-Xmx5g -XX:SoftMaxHeapSize=4g`, ZGC có thể dùng 4,5 GiB Java heap không? *Có,* soft max không phải hard limit.

**Bài 5 — Container memory:** Image limit 3 GiB với `-Xmx3g`. Nêu các vùng native ngoài heap cần dự phòng và vì sao Pod có thể bị OOM kill dù heap không vượt `-Xmx`.

**Bài 6 — JFR:** Sau nâng JDK 27, `jdk.OldObjectSample` không xuất hiện. Vì sao không thể kết luận không còn leak? *Gợi ý:* event bị vô hiệu hóa với generational ZGC.

**Bài 7 — Chọn collector:** Thiết kế A/B trên JDK 27 cho G1 và ZGC, cùng workload, `-Xmx`, CPU quota, cùng warm-up. Cần ghi p99, GC stalls, CPU và peak RSS.

**Bài 8 — Tìm injected flags:** Helm manifest không có `ZGenerational` nhưng JVM vẫn báo lỗi. Hãy kiểm tra `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, startup wrapper, image entrypoint và buildpack.

**Bài 9 — Kiểm tra đúng PID:** Terminal báo JDK 27 nhưng service chạy JVM khác. Chỉ ra `jcmd PID VM.version` và `jcmd PID VM.command_line` để chẩn đoán.

**Bài 10 — Rollback:** Vì sao rollback từ JDK 27 về JDK 21 cần kiểm tra lại cờ generational thay vì chỉ thay image tag?

## 16. Kết luận

Từ **JDK 24**, **ZGC chỉ còn generational**. Cần **gỡ bỏ hoàn toàn cờ `ZGenerational`** khỏi launcher JDK 24–27; không tiếp tục dùng `+ZGenerational` hoặc `-ZGenerational` dù một bản JVM cũ còn chấp nhận và cảnh báo bỏ qua. Khi ứng dụng **cần ZGC**, vẫn phải truyền **`-XX:+UseZGC`**. Trên **JDK 27**, nếu không chỉ định GC, HotSpot mặc định chọn **G1**, không phải ZGC.

Di trú thành công cần xác thực **cả mã cấu hình lẫn tiến trình thực**: script, biến môi trường, Docker/Kubernetes, CI runners, `jcmd`, startup logs, sizing heap/headroom, JFR và chỉ số SLA. Các tham số như `-Xmx`, `SoftMaxHeapSize`, uncommit và GC logging vẫn còn giá trị, nhưng phải quyết định bằng **runtime và workload hiện hành**, không dựa trên hướng dẫn non-generational ZGC trước Java 24.

## 17. Tài liệu chính thức

1. [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — điểm chuyển tiếp trong JDK 24.
2. [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — bối cảnh JDK 21 để đọc cấu hình cũ.
3. [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — thay đổi JDK 23 trước khi xóa legacy mode.
4. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 490.
5. [Oracle — Java SE 24, The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — xác nhận `ZGenerational` đã bị xóa; heap sizing và uncommit.
6. [Oracle — Java SE 27, The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — hướng dẫn hiện hành về headroom, `-Xmx`, `SoftMaxHeapSize`, uncommit và latency.
7. [Oracle — JDK 27 `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC` và GC flags đang hỗ trợ.
8. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — thay đổi collector mặc định ở JDK 27.
9. [Oracle — JDK 27 `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — kiểm tra `VM.command_line`, `VM.flags`, `GC.heap_info`.
10. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `jdk.OldObjectSample` disabled với generational ZGC (JDK-8382740).
11. [Inside.java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — thay đổi GC mặc định và JFR trên JDK mới.
12. [Oracle — JDK 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — hướng chọn collector/tuning trên workload.
13. [Oracle — JDK 27 Garbage-First GC](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — so sánh G1 và ZGC trên runtime đích.
14. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — bản ghi loại bỏ non-generational ZGC.

> **Giới hạn:** Các mẫu Dockerfile, YAML, script và số `-Xmx` là ví dụ học tập; phải chọn artifact/image và ngân sách memory đúng với hệ thống thật. Bước viết Markdown STEP 4 không tự chạy benchmark, CI hoặc vòng Content QA học thuật STEP 6.
