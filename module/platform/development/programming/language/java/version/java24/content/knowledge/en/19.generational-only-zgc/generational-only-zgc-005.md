# Đối chiếu đặc tính ZGC, Shenandoah và G1 theo workload

## 1. Mục tiêu và ranh giới phiên bản

Sau bài học, bạn có thể:

1. Giải thích **ZGC chỉ còn chế độ phân thế hệ** từ Java 24 và nhận ra cờ `ZGenerational` trong tài liệu cũ không còn hợp lệ.
2. So sánh **Generational ZGC**, **Shenandoah** và **G1** theo **thời gian tạm dừng GC**, throughput, CPU, bộ nhớ, lượng cấp phát và tỷ lệ đối tượng sống lâu.
3. Chọn một collector **theo mục tiêu workload**, thay vì áp dụng một công thức chung như “ZGC luôn tốt nhất” hoặc “G1 luôn tiết kiệm RAM”.
4. Phân biệt Shenandoah **SATB một thế hệ** với **Generational Shenandoah**, đặc biệt giữa JDK 24 và JDK 25–27.
5. Viết kịch bản chạy cùng một ứng dụng trên ba GC, ghi **Unified GC logs/JFR** và đo những chỉ số đủ để quyết định triển khai.
6. Nhận biết rủi ro khi đổi JDK: thay đổi collector mặc định, JVM options, chi phí vận hành, quan sát, và khả năng hỗ trợ của nhà cung cấp.

> **Tình trạng đến tháng 11/2026:** Java 21 có **Generational ZGC (JEP 439)**; Java 23 chuyển generational thành mặc định **khi đã chọn ZGC** theo **JEP 474**; **Java 24 loại bỏ hoàn toàn ZGC không phân thế hệ theo JEP 490**. Từ Java 24 đến JDK 27, `-XX:+UseZGC` chọn **Generational ZGC**, không cần `-XX:+ZGenerational`; tùy chọn `ZGenerational` đã **bị gỡ bỏ**. **ZGC không phải garbage collector mặc định của JVM.** Trên JDK 27, **G1 là collector mặc định trong mọi môi trường (JEP 523)**. Generational Shenandoah là **experimental trên JDK 24 (JEP 404)** nhưng thành **product mode từ JDK 25 (JEP 521)**; đến JDK 27, chỉ bật Shenandoah bằng `-XX:+UseShenandoahGC` vẫn chọn mode `satb` một thế hệ, muốn generational phải thêm `-XX:ShenandoahGCMode=generational`.

Các GC là cơ chế JVM, không phải API preview của ngôn ngữ; **không cần `--enable-preview`** để dùng G1/ZGC. Việc chọn Generational Shenandoah trên **JDK 24** yêu cầu **`-XX:+UnlockExperimentalVMOptions`**, không phải preview flag. JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường: dự án mới nên chọn JDK còn được nhà cung cấp hỗ trợ, ví dụ JDK 25 LTS, rồi đo với chính runtime và nền tảng đó.

Bài thuộc chương **ZGC chỉ còn generational** của module `JAVA_VERSION_JAVA24`. Các API mới (Stream Gatherers, Class-File API, virtual threads, AOT, mật mã hậu lượng tử) có thể ảnh hưởng workload nhưng **không tự quyết định GC**. Khả năng đồng thời của virtual threads hoặc tính năng AOT không biến các giới hạn CPU/heap, allocation rate hay pause time của GC thành không quan trọng.

## 2. Ba mục tiêu khác nhau: latency, throughput và footprint

Một lựa chọn GC phải bắt đầu từ **mục tiêu dịch vụ**, vì GC phải cân bằng ba nhóm chi phí:

| Mục tiêu | Cách hiểu chính xác | Điều cần đo |
|---|---|---|
| **Pause latency** | Thời gian các Java application threads bị dừng do GC/safepoint; đặc biệt cần xem tail | GC pause p95/p99/max, phân bố pause, tỷ lệ request ảnh hưởng |
| **Application latency** | Thời gian hoàn thành request/job; GC chỉ là **một** nguồn chậm | Request p50/p95/p99/max, timeout, lỗi, queueing |
| **Throughput** | Số request/s, event/s hoặc bytes/s xử lý khi còn đáp ứng latency | Throughput và CPU utilization tại cùng mức tải |
| **Memory footprint** | Bộ nhớ thực của quá trình/container, gồm heap committed, non-heap, thread stacks, native và metadata | RSS, cgroup peak, `-Xmx`, heap occupancy, native memory |
| **GC overhead** | CPU/băng thông/metadata/bộ nhớ tiêu tốn để thu gom và duy trì barriers | GC CPU time, concurrent cycles, remembered-set cost, allocation stalls |
| **Headroom** | Dung lượng còn để ứng dụng tiếp tục cấp phát khi GC chạy đồng thời | Free heap, live set, allocation spikes, container memory limit |

**Pause của GC khác p99 của request.** Ví dụ request mất 300 ms do database thì việc giảm GC pause từ 20 ms xuống 2 ms **không tự bảo đảm** request p99 giảm cùng mức. Ngược lại, khi workload cực kỳ nhạy với tail latency, một pause hiếm nhưng dài có thể phá SLA dù throughput trung bình rất tốt.

```text
Request latency = xử lý ứng dụng + I/O + chờ tài nguyên
                + ảnh hưởng của GC / scheduling / safepoints
                + các chi phí khác

GC pause rất nhỏ ≠ mọi request sẽ nhanh.
Throughput rất cao ≠ tail latency luôn đáp ứng SLA.
-Xmx nhỏ ≠ RSS/container memory nhỏ tương ứng.
```

Khi so sánh GCs, **chọn cùng một JDK release/build, CPU quota, heap và workload**, rồi chỉ thay collector. Không so G1 trên JDK 24 với ZGC trên JDK 27 để suy ra chênh lệch chỉ do GC: JIT, class headers, GC implementation và nhiều tối ưu runtime khác cũng đã thay đổi.

## 3. Kiến trúc tổng quan của G1, ZGC và Shenandoah

### G1: cân bằng, chủ yếu đồng thời nhưng vẫn dừng ứng dụng để evacuate

**Garbage-First (G1)** là collector **phân thế hệ** dùng các **heap regions**; nó ưu tiên những vùng có thể thu hồi được nhiều rác và dự đoán chi phí để đáp ứng mục tiêu pause. Một phần marking diễn ra đồng thời với ứng dụng, nhưng **young/mixed evacuation là các stop-the-world pauses**.

```text
          G1 heap (theo regions)
   +-----------+-----------+-----------+
   | Young     | Old       | Free      |
   +-----------+-----------+-----------+
   | Eden      | Old       | Survivor  |
   +-----------+-----------+-----------+
         |             |
     Young GC      Concurrent mark
         |             |
         +--- Mixed GC (chọn old regions phù hợp)

Young/Mixed evacuation có các pause STW có thể đo được.
```

G1 là **điểm khởi đầu hợp lý** khi ứng dụng chưa có yêu cầu pause cực thấp, muốn throughput tốt với cấu hình tương đối tự động. `-XX:MaxGCPauseMillis=200` là **mục tiêu heuristic**, **không phải giới hạn tối đa được JVM cam kết**; mặc định của G1 trên JDK hiện hành thường là mục tiêu 200 ms. Dưới áp lực heap lớn, remembered-set work, humongous objects hoặc full GC, pause có thể vượt mục tiêu.

### ZGC: phân thế hệ, phần việc nặng chạy đồng thời để ưu tiên pause rất thấp

**ZGC** thu gom bằng cách thực hiện phần lớn công việc đánh dấu/di chuyển đối tượng **đồng thời** với application threads, dùng các cơ chế phối hợp pointer/barrier của JVM để hạn chế thời gian dừng.

```text
            Generational ZGC (Java 24+)
  Application threads  <----->  GC threads chạy đồng thời
         |                          |
         +-- Young generation       +-- Young collections
         +-- Old generation         +-- Old collections
                                        |
                           ít dừng ứng dụng cho công việc nặng
```

Điểm cần nhớ:

- ZGC **vẫn có pause ngắn**, không phải “zero pause”. Tài liệu Oracle nhắm tới pause rất nhỏ, gần hoặc dưới mức mili giây trong điều kiện phù hợp, nhưng **không cam kết SLA tuyệt đối** trên mọi máy.
- Nhờ cơ chế generational, ZGC tận dụng hiện tượng nhiều đối tượng chết khi còn trẻ, điều chỉnh **kích thước thế hệ, số GC threads và tenuring thresholds** theo workload.
- Chi phí đổi lấy latency thấp có thể là **CPU/băng thông**, barriers, metadata và **nhu cầu heap headroom** để các thread Java tiếp tục cấp phát trong khi GC chạy.
- Tham số quan trọng đầu tiên là **`-Xmx` đủ cho live set và allocation bursts**. Nếu GC không kịp trả bộ nhớ, ứng dụng có thể gặp **allocation stalls** và latency tăng dù các pause GC ngắn.

### Shenandoah: thu gom/di chuyển đồng thời, có hai mode đến JDK 27

**Shenandoah** cũng ưu tiên pause thấp bằng marking/evacuation và cập nhật tham chiếu **đồng thời** với application threads, với cách triển khai/barriers khác ZGC.

```text
Shenandoah (JDK 25–27)
    |
    +-- satb                 : một thế hệ, default khi chọn Shenandoah
    |
    `-- generational         : young/old, cần opt-in,
                               product mode từ JDK 25
```

- **SATB một thế hệ** xử lý heap theo chính sách một thế hệ; không phải giống G1 hoặc giống ZGC hiện đại.
- **Generational Shenandoah** áp dụng giả thuyết đối tượng trẻ chết sớm, bổ sung young/old, remembered sets và các đường thu gom tương ứng; có thể giảm GC work trong workload allocation cao, nhưng tăng overhead barriers/metadata.
- Shenandoah có thể xuất hiện **degenerated/full GC** nếu concurrent collector không theo kịp hoặc thiếu dung lượng, làm pause tăng rõ rệt.
- **Availability phụ thuộc JDK vendor, OS và CPU architecture**: phải xác minh bản runtime có `UseShenandoahGC`, không suy rằng mọi Oracle/Temurin/Red Hat build đều giống nhau.

## 4. Ma trận so sánh theo các đặc tính cần ra quyết định

| Tiêu chí | G1 | Generational ZGC (JDK 24+) | Shenandoah (`satb` / generational) |
|---|---|---|---|
| Mặc định ở JDK 27 | **Có**, JEP 523 mọi môi trường | Không | Không |
| Phân thế hệ | **Có** | **Có; là lựa chọn duy nhất** của ZGC | `satb`: không; `generational`: có |
| Trọng tâm | Cân bằng throughput và pause | Pause **cực thấp** với concurrent GC | Pause thấp với concurrent GC |
| Evacuation chính | Thực hiện nhiều công việc trong **STW pauses** | Chủ yếu đồng thời | Chủ yếu đồng thời |
| Pause quan sát được | Có thể vài ms đến cao hơn tùy heap/workload; mục tiêu heuristic | Thường nhắm tới rất thấp, không phải zero | Thường nhắm tới thấp, có thể tăng ở degenerated/full |
| Throughput | Thường cạnh tranh tốt vì nhiều công việc được làm trong pause | Có thể trả chi phí throughput do concurrent GC/barriers | Có thể trả chi phí throughput do concurrent GC/barriers |
| CPU áp lực | Có concurrent marking và các giai đoạn STW | Concurrent threads cạnh tranh CPU liên tục khi GC hoạt động | Concurrent threads cạnh tranh CPU; các mode có overhead khác nhau |
| Heap headroom | Cần khoảng trống cho allocation/evacuation; có thể full GC nếu thiếu | **Rất quan trọng** cho concurrent collection và spikes; tránh allocation stall | **Rất quan trọng** cho concurrent evacuation/promotion; tránh degenerated/full |
| Tự điều chỉnh | Region sets, adaptive young, pause heuristics | Adaptive generations/threads/tenuring | Adaptive heuristics; generational hỗ trợ `adaptive` |
| Dùng khi | SLA pause không quá khắt khe và cần baseline mạnh | p99/p999 rất nhạy với **GC-induced pause** | Cần pause thấp và muốn đánh giá một concurrent collector khác |
| Lưu ý đặc biệt | `MaxGCPauseMillis` là **goal**, không đảm bảo | `ZGenerational` **đã bị xóa** | Java 24 generational experimental; JDK 25+ product; JDK 27 default vẫn `satb` |

**Đừng xem hàng “pause” là số benchmark.** Từng collector được thiết kế theo những ưu tiên khác nhau, nhưng kết quả trên ứng dụng thật có thể đảo chiều vì allocation rate, live set, CPU quota, hiệu ứng cache/NUMA, size của heap, container memory limit hoặc workload có nhiều tham chiếu old→young.

Đặc biệt, **bộ nhớ** cần đo cả `heap committed`, RSS, memory charge của cgroup và native footprint. Không được lấy `-Xmx` làm thước đo duy nhất, cũng không suy ra “ZGC luôn tốn RAM hơn Shenandoah” hay “Shenandoah luôn nhẹ hơn G1” khi chưa có số liệu của chính môi trường triển khai.

## 5. Từ non-generational ZGC đến generational-only: lộ trình đúng

| Phiên bản | Trạng thái ZGC | Câu lệnh/thói quen đúng |
|---|---|---|
| JDK 21–22 | Generational ZGC đã có nhưng không phải luôn default | Tài liệu cũ có thể dùng `-XX:+ZGenerational` |
| JDK 23 | Generational ZGC **mặc định khi chọn ZGC** theo JEP 474; non-generational vẫn còn nhưng deprecated | `-XX:+UseZGC` thường đã chọn generational |
| **JDK 24** | **JEP 490: xóa non-generational ZGC** | Chỉ cần **`-XX:+UseZGC`** |
| JDK 25–27 | **Vẫn generational-only** | Giữ `-XX:+UseZGC`; **bỏ** cả `-XX:+ZGenerational` và `-XX:-ZGenerational` |

Chính xác hơn:

- `-XX:+UseZGC` **không đồng nghĩa tất cả JVM mặc định dùng ZGC**; flag này chỉ dùng khi bạn **chủ động chọn** collector.
- `-XX:+ZGenerational` / `-XX:-ZGenerational` là cờ thuộc các bản trước; **đã bị loại bỏ trên Java 24+**. Không dùng một biến cấu hình “cho tương thích cả cũ lẫn mới” mà đính kèm cờ ấy vào JDK 24.
- Không tìm cách “bật lại non-generational ZGC” qua `-XX:ZGenerational=false` hay bất kỳ alias không được tài liệu công bố: **không còn chế độ đó trong JDK 24+**.
- Không nên sử dụng Java 21–23 chỉ để duy trì non-generational ZGC. Nếu mục tiêu là nâng cấp có bảo mật, hãy chuyển sang một collector còn được hỗ trợ và kiểm thử tác động thực tế.

Trên JDK 24+ kiểm tra:

```bash
java --version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

Hãy xác minh log khởi động phản ánh ZGC, không suy ra mode chỉ vì command line có từ `ZGC`. Nếu JVM báo flag không được nhận diện hoặc collector không có, kiểm tra `java -version`, vendor/build, OS/architecture và tham số được truyền bởi launcher/container.

## 6. Các lệnh chạy ba GC trên **JDK 24**

### 6.1. G1 baseline

```bash
java -XX:+UseG1GC \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=g1.log:time,uptime,level,tags \
     -jar app.jar
```

G1 là baseline quan trọng: trước khi thử concurrent collectors, cần biết liệu ứng dụng **thực sự có vấn đề về GC pauses** hay latency bị chi phối bởi database, network, queue, scheduling hoặc locks. Khi cần mục tiêu pause cụ thể, có thể thử `-XX:MaxGCPauseMillis=100` nhưng hãy nhớ **đây chỉ là goal**, không phải “hard timeout”.

### 6.2. Generational ZGC — **không dùng ZGenerational**

```bash
java -XX:+UseZGC \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
     -jar app.jar
```

**Không thêm `-XX:+ZGenerational`.** Trên JDK 24, ZGC chỉ còn generational. Khi có allocation spikes, mức `-Xmx` phải có đủ headroom cho cả live set lẫn quá trình GC chạy đồng thời.

### 6.3. Shenandoah SATB (một thế hệ)

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     -jar app.jar
```

Mode `satb` là baseline hợp lý nếu bạn muốn đánh giá **Shenandoah một thế hệ** trên JDK 24/25/26/27. Tùy JDK build, Shenandoah có thể không được đóng gói; nếu JVM từ chối `UseShenandoahGC`, đừng cố “sửa lỗi” bằng những flags GC không có tài liệu.

### 6.4. Generational Shenandoah trên Java 24 — experimental

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     -jar app.jar
```

**Tại sao cần unlock?** Trên JDK 24, Generational Shenandoah là chế độ **experimental** của VM theo JEP 404. Flag `-XX:+UnlockExperimentalVMOptions` chỉ cho phép các tùy chọn VM thử nghiệm và có rủi ro tương ứng; nó **khác `--enable-preview`** cho language/API preview. Đây không nên là mặc định triển khai lâu dài chỉ vì “có chữ generational”.

Các khối lệnh dùng cú pháp nối dòng POSIX (`\`). Nếu sử dụng PowerShell/CMD, nhập từng lệnh thành **một dòng** và giữ nguyên các flags.

## 7. Chạy trên JDK 25–27 và thay đổi mặc định của JVM

Từ **JDK 25**, Generational Shenandoah đã là product mode theo JEP 521. Lệnh:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx512m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     -jar app.jar
```

**Không cần** `-XX:+UnlockExperimentalVMOptions` chỉ để chọn generational mode. Tuy nhiên trên JDK 27, nếu bạn chạy:

```bash
java -XX:+UseShenandoahGC \
     -Xlog:gc+init=info \
     -version
```

thì mode mặc định của Shenandoah **vẫn là `satb`**, theo tài liệu launcher JDK 27. Muốn generational phải chỉ định `-XX:ShenandoahGCMode=generational`.

**G1 và JDK 27:** JEP 523 đổi lựa chọn collector mặc định của JVM để **G1 là mặc định trong mọi môi trường**, kể cả một số cấu hình tài nguyên nhỏ trước đây có thể dùng Serial GC tự động. Vì vậy, trong benchmark hãy **chọn collector tường minh** (`-XX:+UseG1GC`, `-XX:+UseZGC`...) thay vì đo “default” giữa các JDK và tự cho rằng nó không thay đổi.

Khi chuyển từ JDK 24 lên JDK 27, JVM và JIT, object header layout (JEP 534), collectors và heuristics đều có thể khác. Nếu muốn so **riêng GC**, dùng cùng release/build cho ba phương án; sau đó mở một vòng benchmark **nâng JDK** tách biệt.

## 8. Chọn collector theo tình huống workload

Bảng này là **gợi ý thí nghiệm**, không phải kết quả đo được hay quy định bắt buộc.

| Workload | Điểm cần quan tâm | Collector bắt đầu thử | Điều kiện có thể đổi quyết định |
|---|---|---|---|
| **Web API CRUD** vừa/nhỏ, request p99 chịu chi phối I/O | Throughput, CPU, RSS, chi phí vận hành, pause không quá khắt khe | **G1** | Nếu GC pause thực sự phá SLA, so với ZGC/Shenandoah |
| **Dịch vụ giao dịch realtime** có yêu cầu pause GC rất ngắn | GC pause p99/max, request p999, allocation stalls | **Generational ZGC**, thử **Generational Shenandoah** trên JDK hỗ trợ | Nếu GC CPU/RSS quá lớn hoặc tail vẫn do mạng/lock, xem lại |
| **Dịch vụ event streaming/ingestion**, cấp phát hàng triệu objects nhỏ | Allocation rate, survivor/promote, CPU GC, heap headroom | **G1 và ZGC**; Shenandoah generational là ứng viên | Nếu object sống lâu tăng, bớt lợi ích của phân thế hệ |
| **Large in-memory cache/index** có old live set lớn | Heap occupancy, concurrent work, RSS, throughput, pause | So sánh **G1/ZGC/Shenandoah** trong cùng điều kiện | Nếu heap gần đầy hoặc nhiều long-lived, concurrent GC cần headroom |
| **Batch/ETL** chỉ quan tâm kết thúc nhanh | Throughput, CPU, tổng wall-clock, GC overhead | **G1**; cũng nên benchmark **Parallel GC** nếu phù hợp | Nếu có deadline latency nhỏ cho từng phase, thử low-pause collector |
| **Ứng dụng trong container** CPU/memory quota chặt | RSS/cgroup peak, CPU quota, allocation stalls, OOM kill | **G1** làm baseline | ZGC/Shenandoah có thể tốt nếu được cấp đủ headroom và CPU |
| **Tương tác với rất nhiều virtual threads** | Tốc độ cấp phát, nhiều stack/continuation objects, request p99 | **Đo G1 trước**, so với ZGC/Shenandoah nếu pause là bottleneck | Virtual thread count không tự chỉ ra GC tốt nhất |
| **Ứng dụng desktop/CLI ngắn hạn** | Startup, footprint, thời gian thoát | Collector mặc định **G1** hoặc lựa chọn khác tùy runtime | Tối ưu pause concurrent không nhất thiết có lợi cho startup |

### Hai ví dụ ra quyết định

**Ví dụ A — 4 CPU, heap 1 GiB, p99 request 250 ms, GC pause p99 8 ms.** Trước khi chuyển sang ZGC, phân tích I/O, thread pools, SQL và chờ tài nguyên. Nếu phần lớn latency nằm ngoài GC, low-pause collector có thể chỉ tăng overhead mà không cải thiện SLA.

**Ví dụ B — 16 CPU, heap 16 GiB, p99 request 45 ms nhưng có spike 300 ms trùng với GC pauses dài.** ZGC hoặc Shenandoah là các ứng viên đáng thử. Khi chuyển, cần đo mức **GC CPU**, memory headroom, allocation stalls, throughput và RSS. Nếu GC pause giảm nhưng CPU tăng làm request queue dài, mục tiêu ứng dụng vẫn có thể không đạt.

Những con số trên là **kịch bản giả định để luyện phân tích**, không phải kết quả benchmark giữa các collector.

## 9. Tuning nên bắt đầu từ đâu?

### Với G1: heap và pause goal, rồi mới vào chi tiết

Khởi đầu bằng G1 mặc định và heap phù hợp:

```bash
java -XX:+UseG1GC \
     -Xmx2g \
     -XX:MaxGCPauseMillis=100 \
     -Xlog:gc*=info:file=g1-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- `MaxGCPauseMillis=100` chỉ là **mục tiêu**, không phải bảo đảm mọi pause dưới 100 ms.
- G1 chủ động điều chỉnh kích thước young generation để theo đuổi mục tiêu đó; **tránh ép `-Xmn`, `NewRatio` hoặc kích thước young cố định** trước khi có bằng chứng rõ ràng.
- Nếu throughput quan trọng hơn latency, mục tiêu pause **nới lỏng hơn** có thể cho GC xử lý nhiều việc trong mỗi pause với overhead thấp hơn.
- Khi quan sát thấy full GC hoặc nhiều humongous objects, hãy phân tích nguyên nhân chứ không chỉ liên tục giảm `MaxGCPauseMillis`.

### Với ZGC: ưu tiên `-Xmx` và khả năng chịu allocation spikes

```bash
java -XX:+UseZGC \
     -Xms512m -Xmx2g \
     -Xlog:gc*=info:file=zgc-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- Heap phải chứa **live set** và đủ **headroom** để GC concurrent chạy trong khi ứng dụng tiếp tục cấp phát.
- `-XX:SoftMaxHeapSize=1536m` là **mục tiêu mềm** khi đã đặt `-Xmx2g`: ZGC có thể vượt soft max đến hard max để tránh stall. **Không** thay `-Xmx` bằng soft max.
- ZGC mặc định có cơ chế **uncommit bộ nhớ không dùng** (trong điều kiện phù hợp). Nếu đặt **`-Xms` bằng `-Xmx`**, cơ chế co heap xuống dưới `-Xms` không xảy ra, nên không thể suy ra RSS sẽ tự giảm nhiều.
- Với mục tiêu latency đặc biệt khắt khe và đủ RAM, tài liệu Oracle gợi ý xem xét `-Xms` bằng `-Xmx` và `-XX:+AlwaysPreTouch` để giảm biến động commit/page faults; phải đánh đổi **startup và memory commitment**.
- Không tùy tiện tăng giảm `ConcGCThreads`, `ZCollectionInterval`, `ZAllocationSpikeTolerance`, `ZUncommitDelay` khi chưa hiểu workload; bắt đầu với ergonomic defaults.

### Với Shenandoah: kiểm tra mode, headroom và fallback

```bash
# JDK 25+ có Shenandoah:
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms512m -Xmx2g \
     -Xlog:gc*=info:file=shen-tuned.log:time,uptime,level,tags \
     -jar app.jar
```

- Với mode generational, Oracle ghi **`ShenandoahGCHeuristics=adaptive` là lựa chọn hỗ trợ**. Đừng copy tuning heuristics từ các tutorial `satb` cũ vào mode generational.
- Nếu log có degenerated/full GC, kiểm tra **headroom, allocation spikes, old live set**, áp lực cgroup, và việc collector không kịp concurrent work.
- Nếu ứng dụng có nhiều old→young reference updates, chi phí nhớ tham chiếu/barriers có thể cao; so sánh throughput và CPU với G1/ZGC.
- Không tăng `-Xmx` đến sát memory limit của container mà quên native memory, thread stacks, JIT code cache, metadata và overhead collector.

## 10. Thực hành: một workload thử được bằng Java 24+

Để so sánh mà không cần thư viện bên ngoài, tạo **`GcWorkload.java`**:

```java
public class GcWorkload {

    // Giữ mảng trong một object graph có thể quan sát từ static field.
    private static final byte[][] LONG_LIVED = new byte[128][];
    private static final byte[][] RECENT = new byte[64][];
    private static volatile long sink;

    public static void main(String[] args) throws InterruptedException {
        int count = args.length == 0 ? 600_000
                                     : Integer.parseInt(args[0]);
        if (count < 0) throw new IllegalArgumentException("negative count");

        // ~4 MiB payload sống lâu (128 x 32 KiB).
        for (int i = 0; i < LONG_LIVED.length; i++) {
            LONG_LIVED[i] = new byte[32 * 1024];
        }

        long started = System.nanoTime();
        long checksum = 0;

        for (int i = 0; i < count; i++) {
            // Mỗi lần ~2 KiB; mảng cũ bị thay khỏi 64 slot.
            byte[] buffer = new byte[2048];
            buffer[0] = (byte) i;
            buffer[buffer.length - 1] = (byte) (i >>> 8);
            RECENT[i % RECENT.length] = buffer;
            checksum += buffer[0] & 0xff;

            // Cập nhật đôi khi tập mảng tồn tại lâu.
            if (i > 0 && i % 20_000 == 0) {
                LONG_LIVED[(i / 20_000) % LONG_LIVED.length] =
                        new byte[32 * 1024];
                Thread.sleep(2);
            }
        }

        // Consume kết quả và long-lived state để tránh một số
        // tối ưu loại bỏ công việc không có quan sát.
        for (byte[] value : LONG_LIVED) {
            if (value != null) checksum += value.length;
        }
        sink = checksum;
        long elapsedMs = (System.nanoTime() - started) / 1_000_000;

        System.out.printf("iterations=%d elapsedMs=%d checksum=%d%n",
                count, elapsedMs, sink);
    }
}
```

Mã này sử dụng **Java chuẩn**, không phụ thuộc API incubator/preview; biên dịch được bằng JDK 24 hoặc JDK mới hơn:

```bash
java --version
javac --version
javac GcWorkload.java
```

**Giải thích mô hình cấp phát:**

- `LONG_LIVED` giữ khoảng 4 MiB dữ liệu sống trong suốt bài thử. Nó là *long-lived object graph* về mặt reachability, **không chứng minh mọi mảng đã nằm ở old generation** tại từng thời điểm.
- `RECENT` giữ tối đa 64 mảng mới nhất; phần lớn mảng thay thế sẽ trở thành **ứng viên thu hồi** nếu không có tham chiếu khác.
- `600_000 × 2048` byte là tổng payload cấp phát lý thuyết khoảng 1,17 GiB trước overhead, **không phải heap size cùng lúc**.
- Mô phỏng có `Thread.sleep(2)` định kỳ để tạo khoảng thời gian cho concurrent GC; do đó **thời gian in ra không phải benchmark thuần GC**.
- JIT, escape analysis và scheduler vẫn có thể tối ưu/ảnh hưởng chi phí; đây là **bài quan sát cơ chế**, không phải phép đo hiệu năng production.

### Chạy lần lượt trên cùng JDK, CPU quota và heap

**G1:**

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=g1.log:time,uptime,level,tags \
     GcWorkload
```

**ZGC (Java 24+ chỉ còn generational):**

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
     GcWorkload
```

**Shenandoah SATB:**

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-satb.log:time,uptime,level,tags \
     GcWorkload
```

**Generational Shenandoah trên JDK 24:**

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen24.log:time,uptime,level,tags \
     GcWorkload
```

**Generational Shenandoah trên JDK 25–27:**

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info:file=shen-gen.log:time,uptime,level,tags \
     GcWorkload
```

Trong **cùng một lần so sánh** hãy dùng **một** JDK release/build. Nếu JDK/vị trí triển khai không hỗ trợ Shenandoah, bỏ lựa chọn này khỏi phép so sánh và ghi rõ lý do; đừng tuyên bố kết quả cho GC **chưa chạy được**.

Các lệnh trên nối dòng theo POSIX shell. Trên Windows PowerShell/CMD, đặt mỗi lệnh trên **một dòng**.

## 11. Đọc GC logs và Java Flight Recorder đúng mục tiêu

### Unified GC logging

Các file `g1.log`, `zgc.log`, `shen-*.log` có thể chứa:

- Collector/mode được chọn lúc JVM khởi tạo.
- Thời điểm các GC cycles/phases bắt đầu và kết thúc.
- Pause time, concurrent work time, heap trước/sau GC.
- Với G1: Young, Mixed, Concurrent Mark, Full GC khi có.
- Với ZGC: Young/Old và các concurrent phases, dấu hiệu **allocation stall** khi thiếu headroom.
- Với Shenandoah: tên cycle/mode và các **degenerated/full events** nếu xảy ra.

Không giả định **mọi collector đều dùng cùng tên event và format log**. So sánh bằng những chỉ số được định nghĩa chung như phân vị pause, GC CPU, heap live/committed và application latency; không chỉ đếm số dòng chứa chữ `GC`.

Để xem log nhiều hơn trên phiên chạy chẩn đoán:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -Xlog:gc*=debug:file=zgc-debug.log:time,uptime,level,tags \
     GcWorkload
```

**Không dùng debug logging như thiết lập benchmark mặc định** vì ghi log chi tiết làm tăng I/O/CPU và có thể làm sai lệch thời gian chạy.

### Đo bằng JFR để liên hệ GC với ứng dụng

Trên JDK có JFR:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
     GcWorkload

jfr summary zgc.jfr
jfr print --events jdk.GarbageCollection zgc.jfr
```

Dùng cấu hình JFR tương tự khi chạy G1 và Shenandoah để so sánh. `jdk.GarbageCollection` là điểm bắt đầu; còn các sự kiện allocation, safepoint, pause hoặc heap statistics chi tiết có thể khác theo JDK/collector, event threshold và `.jfc` profile. Có thể đọc file `.jfr` bằng Java Mission Control để đặt **GC pauses lên cùng timeline với request spikes, CPU và threads**.

**Lưu ý JDK 27:** Oracle đã ghi nhận event JFR **`jdk.OldObjectSample` bị tắt khi dùng Generational ZGC**. Vì vậy, thiếu event ấy **không chứng minh ứng dụng không có object sống lâu hoặc memory leak**. Muốn phân tích leak, cân nhắc heap dump, allocation profiling và các công cụ phù hợp với collector/version thay vì dựa vào một sự kiện bị tắt.

### Những chỉ số phải thu cho mỗi GC

| Metric | Cách sử dụng |
|---|---|
| **Request throughput** | So requests/s ở cùng mức tải và SLA |
| **Request p95/p99/p999** | Tìm tail latency có thật ở ứng dụng |
| **GC pause p50/p95/p99/max** | So mức dừng Java threads, không đồng nhất với request latency |
| **GC CPU time / tổng CPU** | Xem overhead thu gom concurrent so với throughput |
| **Allocation rate (MB/s)** | Xác định sức ép cấp phát, spikes |
| **Live set / old occupancy / promotion** | Xem tỷ lệ sống lâu và tác động lên generational GC |
| **RSS, committed heap, cgroup peak** | Tránh OOM kill/chi phí memory ngoài heap |
| **Allocation stalls, Full/Degenerated GC** | Phát hiện GC không theo kịp hoặc heap thiếu headroom |
| **Startup/warm-up** | Không nhầm ảnh hưởng của JIT, AOT, GC và mức nạp classes |
| **Timeouts/errors** | Xác nhận thay đổi GC không phá chức năng hoặc SLO |

## 12. Thiết kế benchmark công bằng

Đừng dùng một lần chạy `GcWorkload` rồi nói “ZGC nhanh hơn G1 20%”. Quy trình nên như sau:

1. **Giữ nguyên** source, artifact/JAR, JDK vendor/build, OS/CPU architecture, số CPU khả dụng, `-Xms`/`-Xmx`, container memory limit, phiên bản framework và dữ liệu đầu vào.
2. Chạy **warm-up** đủ để JIT và caches ổn định; có thể dùng JMH cho microbenchmarks, nhưng phải ưu tiên **benchmark end-to-end** cho hệ thống có I/O và nhiều services.
3. Chạy nhiều lượt, đảo thứ tự GC (`G1 → ZGC → Shenandoah`, rồi `Shenandoah → G1 → ZGC`) để giảm bias do nhiệt độ CPU, GC của host và noisy neighbors.
4. Đo **vài mức tải**: thấp, tải trung bình, gần ngưỡng bão hòa và allocation spikes; thêm một trường hợp old live set lớn.
5. Chạy mỗi phương án **cùng heap limit**, rồi nếu cần tạo một thí nghiệm **tối ưu riêng heap/headroom** cho từng GC. Đánh dấu rõ vì đây là **hai cách so sánh khác nhau**.
6. Phân tách **GC pause** với **request latency** và **CPU overhead**; số request p99 lớn có thể đến từ DB/network/locks ngay cả khi pause GC cực thấp.
7. Đặt **tiêu chí thắng rõ ràng**: ví dụ request p99 ≤ 80 ms, throughput ≥ N req/s, RSS/cgroup peak < giới hạn an toàn và không có allocation stall kéo dài.
8. Kiểm thử **rollback**: thay flags và trở về collector cũ trong quy trình deployment nếu có hồi quy hoặc vendor không hỗ trợ.
9. Ghi **full command line/JVM flags, release/build, CPU and memory quota, workload version, GC logs/JFR và thống kê** để tái hiện phép thử.

Với container, `-Xmx` không bao gồm toàn bộ native/JIT/metaspace/threads/GC metadata; đừng cấp `-Xmx` sát cgroup limit. **Concurrent collectors cần cả CPU và RAM headroom**, đặc biệt khi workload có spikes. Một ứng dụng có thể bị OOMKilled do RSS vượt quota trong khi heap chưa chạm `-Xmx`.

### Đưa ra quyết định bằng biểu mẫu ngắn

```text
SLO bắt buộc:
  request p99, request p999, GC pause max, throughput, RSS limit

Workload:
  allocation rate, live set, transient/long-lived ratio, CPU quota

Các ứng viên đã chạy được:
  G1 / Generational ZGC / Shenandoah satb / Shenandoah generational

Kết quả đo:
  request p99, GC pause p99/max, throughput, CPU, memory peak,
  allocation stalls hoặc degenerated/full GC

Quyết định:
  collector, version/build JDK, flags, rollback plan, người chịu trách nhiệm
```

Nếu hệ thống chưa đo được **GC pause có thật là nút thắt**, thường nên giữ G1 baseline tốt thay vì đổi collector như một phản xạ.

## 13. Lỗi và các tuyên bố đã lỗi thời

| Lỗi/nhận định | Giải thích đúng trên Java 24+ |
|---|---|
| “Thêm `-XX:+ZGenerational` để bật ZGC mới.” | **Sai**. JEP 490 đã xóa cờ; `-XX:+UseZGC` là đủ để chọn ZGC generational. |
| “ZGC là GC mặc định của Java 24.” | **Sai**. `UseZGC` phải được chọn; G1 là điểm mặc định phổ biến, và JDK 27 JEP 523 đặt G1 mặc định mọi môi trường. |
| “Tôi muốn quay lại non-generational ZGC ở Java 24.” | **Không còn chế độ này**. Chọn collector khác và kiểm thử thay vì tìm flag bỏ sót. |
| “Shenandoah mặc định generational trên JDK 27.” | **Sai**. Mặc định `ShenandoahGCMode=satb`; thêm `generational` khi muốn. |
| “Generational Shenandoah vẫn experimental trên mọi JDK.” | **Sai**. Experimental trên JDK 24, product từ JDK 25 (JEP 521). |
| “ZGC không bao giờ pause hay stall.” | **Sai**. Có pause ngắn; heap thiếu headroom có thể gây **allocation stalls**. |
| “G1 cam kết `MaxGCPauseMillis=100` mọi lần dưới 100 ms.” | Đây là **mục tiêu heuristic**, không phải giới hạn cứng. |
| “Shenandoah không bao giờ Full GC.” | Có thể xảy ra degenerated/full khi thiếu không gian hoặc GC không theo kịp. |
| “Pause thấp nhất chắc chắn là request p99 tốt nhất.” | Không chắc; concurrent GC tiêu thụ CPU/băng thông, còn request bị ảnh hưởng bởi nhiều nguồn khác. |
| “RSS giống `-Xmx`.” | Còn native memory, JIT, metaspace, thread stacks, GC metadata và filesystem/page effects. |
| “Thấy không có `jdk.OldObjectSample` trong JFR tức không có leak.” | Từ JDK 27 event này bị tắt trên Generational ZGC; chọn công cụ phân tích khác. |
| “Một benchmark chạy trên JDK 24 áp dụng cho JDK 27.” | Runtime/collector/JIT/header defaults có thay đổi; **chạy lại phép đo** trên version đích. |
| “G1 luôn nhanh hơn, Shenandoah luôn tiết kiệm RAM, ZGC luôn có p99 thấp nhất.” | Những mệnh đề tuyệt đối này không có cơ sở; so sánh theo **workload thực và SLO**. |

## 14. Bài tập thực hành và checklist

### Bài tập

1. Lập bảng khác biệt giữa **JEP 439**, **JEP 474** và **JEP 490**. Trong bản Java nào `ZGenerational` không còn dùng được?
2. Giải thích vì sao **ZGC chỉ còn generational** nhưng **JVM vẫn mặc định G1**. Phân biệt “default mode **của ZGC**” với “default **garbage collector của JVM**”.
3. Chạy `GcWorkload` trên JDK 24 có G1 và ZGC; thu log. Đừng kết luận hiệu năng chỉ bằng `elapsedMs` một lần.
4. Nếu có JDK 25+ hỗ trợ Shenandoah, so sánh `satb` với `generational` trong cùng điều kiện. Vì sao chỉ một mode tận dụng young/old?
5. Tạo workload giữ object lâu hơn (tăng `LONG_LIVED`, thay đổi cách giữ `RECENT`) và đo impact lên GC cycles, RSS và stalls.
6. Tăng `-Xmx` nhưng giữ lượng dữ liệu sống không đổi, xem ZGC có giảm allocation stalls không. Vì sao concurrent GC cần headroom?
7. Trên G1 đặt `-XX:MaxGCPauseMillis=100` rồi quan sát max pause. Nếu có pause 130 ms, tại sao điều đó không có nghĩa JVM vi phạm một cam kết?
8. Mô tả cách dùng JFR timeline để phân biệt GC pause gây request spike với request spike do database.
9. Trên JDK 27, kiểm tra `-XX:+UseShenandoahGC` có bật generational hay chưa và giải thích JEP 523 ảnh hưởng gì tới default collector.
10. Xây một bảng so ba GC gồm **request p99, GC pause p99/max, throughput, CPU, RSS, lỗi và footprint** cho hai mức tải; đề xuất quyết định canary/rollback.

### Checklist

- [ ] Biết **ZGC non-generational đã bị xóa từ JDK 24** và không dùng `ZGenerational` trên JDK mới.
- [ ] Biết `-XX:+UseZGC` chọn **Generational ZGC**, không làm ZGC thành mặc định JVM.
- [ ] Biết G1 là default ở JDK 27, có STW young/mixed evacuation và mục tiêu pause **không phải SLA hard limit**.
- [ ] Biết Shenandoah hỗ trợ low-pause concurrent collection, `satb` vs `generational` khác nhau.
- [ ] Biết Generational Shenandoah experimental ở JDK 24, product từ JDK 25 nhưng vẫn opt-in đến JDK 27.
- [ ] Phân biệt request latency, GC pause, throughput, GC CPU và memory footprint.
- [ ] Biết ZGC cần heap headroom, `SoftMaxHeapSize` không thay thế `-Xmx`, uncommit phụ thuộc `-Xms`.
- [ ] Biết Shenandoah cũng cần headroom và có thể có degenerated/full collection.
- [ ] Thu được GC log và JFR để so sánh trên **cùng một JDK/build và workload**.
- [ ] Không đưa ra kết luận tuyệt đối khi thiếu benchmark.
- [ ] Có kế hoạch nâng JDK, kiểm tra vendor/platform support và rollback flags/collector.

## Nguồn chính thức và tham khảo cập nhật

1. [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — thay đổi cốt lõi Java 24.
2. [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu phân thế hệ cho ZGC.
3. [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — chuyển mặc định **trong ZGC** ở Java 23.
4. [Oracle Java 24 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — `ZGenerational` đã bị xóa, heap headroom, `SoftMaxHeapSize`, uncommit.
5. [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 490.
6. [Oracle Java 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — lựa chọn G1/ZGC theo workload.
7. [Oracle Java 27 — Garbage-First (G1) Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — regions, young/mixed pauses và default.
8. [Oracle Java 27 — G1 Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — pause goal, heap và những cờ nên tránh khi tuning.
9. [Oracle Java 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseZGC`, `UseG1GC`, `UseShenandoahGC`, `ShenandoahGCMode`.
10. [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — thử nghiệm trong Java 24.
11. [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — product mode từ Java 25.
12. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27.
13. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — xác nhận JEP 523 và lưu ý JFR `jdk.OldObjectSample` với Generational ZGC.
14. [Oracle Java 27 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — cơ sở đánh giá collector theo bản hiện hành.
