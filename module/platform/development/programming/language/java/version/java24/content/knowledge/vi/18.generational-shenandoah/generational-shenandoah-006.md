# Đọc GC log và đánh giá pause time, throughput cùng mức dùng bộ nhớ

> **Chương:** Generational Shenandoah · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Mục tiêu của bài là đọc được dấu hiệu **young/old collection, stop-the-world pause, concurrent work, thất bại thu gom và mức dùng heap** trong log Generational Shenandoah; thiết kế phép so sánh có đối chứng; và chọn GC theo **SLO độ trễ, throughput, CPU và giới hạn bộ nhớ** của ứng dụng. Phạm vi ưu tiên kiến thức còn áp dụng trên **JDK 25–27**, đồng thời phân biệt chính xác trạng thái experimental của **JDK 24**.

## 1. Trạng thái hiện hành và cờ bật đúng theo JDK

**Generational Shenandoah không còn là tính năng experimental từ JDK 25**, nhưng **chưa phải chế độ mặc định của Shenandoah trên JDK 27**. Ba mốc phải được giữ riêng:

| JDK | JEP | Trạng thái của Generational Shenandoah | Cách dùng |
| --- | --- | --- | --- |
| **24** | [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) | **Experimental**, opt-in; JDK 24 non-LTS | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **25 (LTS)** | [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521) | **Product feature**, opt-in; không cần unlock experimental | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **26–27** | Tiếp nối JEP 521 | **Product feature**, opt-in | Giống JDK 25 |
| **28 — chưa phát hành tính đến 11/2026** | [JEP 535 — Generational Mode by Default](https://openjdk.org/jeps/535) | Dự kiến đổi mặc định và deprecate non-generational | **Không coi là hành vi đã áp dụng trên JDK 27** |

[Oracle Java Command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) nêu rõ `ShenandoahGCMode` có hai giá trị:

- `satb`: chế độ **một thế hệ**, dùng snapshot-at-the-beginning; **mặc định trên JDK 27** nếu đã chọn Shenandoah mà không chỉ định mode.
- `generational`: chế độ **hai thế hệ young/old**, vẫn thu gom chủ yếu concurrent với ứng dụng; muốn dùng phải chọn **tường minh**.

**Cẩn trọng:** Mặc định GC của nhiều bản HotSpot phổ biến là **G1**, không phải Shenandoah. Lệnh `java -jar app.jar` chưa chắc dùng Shenandoah; lệnh `java -XX:+UseShenandoahGC -jar app.jar` chọn Shenandoah nhưng trên JDK 27 **vẫn là `satb`**. Vì thế phải kiểm tra **cả collector và mode** trước khi đọc số liệu.

`ShenandoahGCHeuristics=adaptive` là heuristics mặc định và **là lựa chọn duy nhất được hỗ trợ khi `ShenandoahGCMode=generational`** ở JDK 27. Không sao chép các mẹo của Shenandoah `satb` dùng `static`/`compact` sang generational. Cũng không coi `-XX:MaxGCPauseMillis` là một cam kết thời gian pause cứng; SLO được xác minh bằng dữ liệu thực.

Nguồn: [Oracle JDK 27 `java` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Red Hat OpenJDK 25 release notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_red_hat_build_of_openjdk_25.0.1/index), [JEP 404](https://openjdk.org/jeps/404), [JEP 521](https://openjdk.org/jeps/521), [JEP 535 — kế hoạch JDK 28](https://openjdk.org/jeps/535).

## 2. Cơ chế: hai thế hệ nhưng vẫn ưu tiên pause ngắn

Shenandoah là **concurrent garbage collector**: nhiều bước như marking và evacuation chạy đồng thời với Java application threads (*mutators*), giảm nhu cầu dừng toàn bộ ứng dụng trong các pha dài. Generational mode bổ sung phân loại theo **tuổi thọ object**, phù hợp thực tế phần lớn object mới được cấp phát chết sớm.

```mermaid
flowchart TD
    A["Application cấp phát object"] --> B["Young generation: object mới"]
    B --> C{"Object còn sống sau các lần young GC?"}
    C -- "Không" --> D["Thu hồi vùng nhớ ngắn hạn"]
    C -- "Có đủ tuổi" --> E["Được chuyển/promote sang old"]
    E --> F["Old generation: object sống lâu"]
    F --> G["Old/global collection khi cần"]
    B --> H["Concurrent GC phases + những STW pauses ngắn"]
    F --> H
    H --> I["Mutators vẫn dùng CPU cùng GC, trừ lúc pause"]
```

**Lý do có thể cải thiện throughput:** Nếu phần lớn allocation là tạm thời, GC có thể thu dọn phần young mà không phải lặp lại cùng lượng công việc trên toàn bộ heap ở mỗi cycle. Nhưng generational mode có **write barriers, remembered-set/cross-generation tracking và promotion costs**; nó không mặc nhiên nhanh hơn một thế hệ ở mọi workload.

| Thành phần | Ý nghĩa đối với log và hiệu năng |
| --- | --- |
| **Young** | Thu hồi nhiều object ngắn hạn; có thể có nhiều young cycles trong một quãng đo |
| **Old** | Chứa object sống lâu; nếu old tăng liên tục cần xem retention, promotion, fragmentation và chu kỳ old/global |
| **Global** | Thu gom trên phạm vi rộng hơn young; chú ý điều kiện và nguyên nhân kích hoạt |
| **Concurrent marking** | Đánh dấu reachable objects trong khi ứng dụng vẫn chạy; **thời lượng không phải toàn bộ STW pause** |
| **Concurrent evacuation/update references** | Di chuyển object/cập nhật tham chiếu đồng thời; có thể tiêu thụ CPU, memory bandwidth |
| **Pause Init/Final ...** | Điểm đồng bộ **stop-the-world**; đọc thời lượng cuối dòng với đơn vị `ms` |
| **Degenerated GC** | Cơ chế fallback khi không duy trì được vòng concurrent bình thường; thường gây pause dài hơn |
| **Full GC** | Đường cứu hộ/thu gom toàn heap, có thể stop-the-world nặng; sự kiện đáng điều tra ngay cả nếu ít xảy ra |

**Không đánh đồng** “nhiều young GCs” với “rất chậm”: có thể có nhiều pha young ngắn, giảm tổng CPU GC, ít full GC và tăng throughput. Cũng không suy rằng “ít full GC” chắc chắn tốt: concurrent CPU cao hoặc latency p99 kém vẫn là vấn đề.

## 3. Bật đúng mode và xác minh JVM thực sự sử dụng

### 3.1. Java 25–27: cấu hình được khuyến nghị cho phép thử

Ví dụ trên JDK 25 LTS hoặc JDK 27 có tích hợp Shenandoah:

```bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Dùng **Windows PowerShell** thì đặt cùng một dòng, hoặc dùng cú pháp nối dòng PowerShell thay vì backslash của shell POSIX:

```powershell
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms1g -Xmx1g "-Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
```

`-Xlog:gc*` lấy các messages có ít nhất tag `gc` ở cấp `info`, kể cả kết hợp `gc,heap`/`gc,ergo`; output được xoay tối đa năm file cỡ ~20 MiB mỗi file. Dùng `time` và `uptime` để đối chiếu timestamp với log ứng dụng. Vị trí `app.jar` chỉ là ví dụ: thay bằng artifact có thể chạy trên đúng JDK.

### 3.2. Java 24: chỉ để tái hiện experimental feature

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -Xlog:gc*:file=gc-gen24.log:time,uptime,level,tags \
  -jar app.jar
```

Đây là **cấu hình lịch sử của JDK 24**, không cần áp dụng `UnlockExperimentalVMOptions` khi dùng **product mode từ JDK 25**. Không duy trì JDK 24 non-LTS cho production mới vào cuối 2026 chỉ vì muốn thử Generational Shenandoah.

### 3.3. Kiểm tra trước khi so sánh hiệu năng

```bash
java -version
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
  -Xlog:gc -version
java -Xlog:help
```

Lệnh chạy phiên bản trên chỉ chứng minh bản VM **chấp nhận flag và có collector**, chưa cho phép kết luận GC sẽ nhanh hơn. Một số vendor/runtime image hoặc platform có thể thiếu Shenandoah; nếu nhận lỗi kiểu `Unrecognized VM option` hoặc `Shenandoah GC is not supported`, phải chọn build hỗ trợ và kiểm tra quyền hạn/configuration, không cố ép flag khác.

Khi ứng dụng đang chạy:

```text
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

Thay `<PID>` bằng process ID thực, chỉ dùng trên tiến trình có quyền attach; kiểm tra `ShenandoahGCMode`, `UseShenandoahGC`, kích thước heap/GC và phiên bản JDK. Một số cấu hình container vô hiệu hóa attach; có thể dựa vào GC startup log và các startup flags được quản lý tập trung.

**Cảnh báo về log:** Có sự khác nhau về tên pha, level, dấu `Young`/`Old`, và lượng thông tin giữa JDK 24, 25, 27. **Đừng chỉ grep từ “Shenandoah” rồi cho rằng generational đã bật**, vì cả mode `satb` cũng dùng Shenandoah. Hãy đối chiếu cờ thực và các event young/old.

## 4. Unified GC Logging: đọc đúng cú pháp và mức độ chi tiết

JDK 24–27 dùng hệ thống **Unified Logging** của HotSpot, có định dạng tổng quát:

```text
[time][uptime][level][tags] GC(n) <description / phase> <elapsed>
```

| Thành phần | Ý nghĩa thực tế |
| --- | --- |
| `time` | Wall-clock timestamp; đối chiếu với request latency, CPU/cgroup metrics |
| `uptime` | Thời gian từ khi JVM khởi động; phù hợp ghép chuỗi events của một process |
| `level` | `info`, `debug`, `trace`...; verbosity tăng có thể làm thay đổi overhead |
| `tags` | `gc`, `gc,start`, `gc,heap`, `gc,ergo`, `safepoint`...; một dòng có thể có nhiều tag |
| `GC(n)` | ID của GC cycle/event group, giúp ghép các phase có liên quan |
| `Pause` | Dấu hiệu phần dừng toàn bộ Java mutators (*STW*) trong Shenandoah; chỉ tính duration của dòng hoàn thành |
| `Concurrent` | Việc collector chạy cùng ứng dụng; thời lượng **không phải STW pause** |
| `xxxM->yyyM(zzzM)` | Dung lượng trước→sau (trong capacity), **phạm vi có thể là toàn heap hoặc generation tùy dòng** |

### 4.1. Mức log khuyến nghị

```bash
# Baseline vừa đủ để tính phần lớn GC pause/cycle:
-Xlog:gc:file=gc-simple.log:time,uptime,level,tags

# Quan sát toàn bộ nhóm gc, phù hợp thử tải:
-Xlog:gc*:file=gc-detailed.log:time,uptime,level,tags:filecount=5,filesize=20M

# Thêm quyết định heuristics, heap, safepoints khi điều tra:
-Xlog:gc*=info,gc+ergo=debug,gc+heap=debug,safepoint=info:file=gc-debug.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Các dòng trên là **JVM options**, dùng **một cấu hình ở mỗi lần chạy**, không phải lệnh shell độc lập. Nếu một tag combination cụ thể không tồn tại trong bản JDK, xem `java -Xlog:help` và điều chỉnh. Bật `debug/trace` trên workload nóng có thể tăng kích thước log, I/O và overhead; giữ cấu hình giống nhau trong phép đo đối chứng.

**Không áp dụng các cờ log đời Java 8** như `-XX:+PrintGCDetails`, `-XX:+PrintGCTimeStamps`, `-XX:+PrintTenuringDistribution` làm cách chuẩn cho JDK mới. Dùng `-Xlog` và kiểm tra tags theo VM. Nguồn: [Oracle Java 27 — Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle Java 27 — Migration GC Logging](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).

### 4.2. Ví dụ đọc log — **minh họa, không phải log đã đo**

```text
[0.025s][info][gc] Using Shenandoah
[3.120s][info][gc] GC(7) Pause Init Mark (Young) 0.45ms
[3.167s][info][gc] GC(7) Concurrent marking (Young) 220M->245M(512M) 46.50ms
[3.170s][info][gc] GC(7) Pause Final Mark (Young) 0.90ms
[3.194s][info][gc] GC(7) Concurrent evacuation (Young) 240M->173M(512M) 23.40ms
[3.195s][info][gc] GC(7) Pause Final Update Refs (Young) 0.50ms
```

Những dòng trên là **mẫu tổng hợp để đọc khái niệm**; tên pha, heap values, thứ tự và mức log **không đại diện đầu ra chính xác mọi build JDK**. Trong ứng dụng thật, chỉ dùng log được ghi bởi JVM đích, không lấy mẫu minh họa để kiểm định parser.

Cách diễn giải:

- `GC(7)` nối các pha của một chu kỳ (ví dụ young).
- `Pause Init Mark 0.45ms`, `Pause Final Mark 0.90ms` và `Pause Final Update Refs 0.50ms` là **ba STW pauses tách biệt**. Tổng minh họa = **1.85 ms** (chỉ cho ba dòng đã liệt kê).
- `Concurrent marking ... 46.50ms` và `Concurrent evacuation ... 23.40ms` là công việc chạy song song với mutator. **Không cộng 46.50 + 23.40 vào STW pause time**.
- `220M->245M(512M)` không phải “GC bị lỗi vì heap tăng”: ứng dụng có thể **vẫn cấp phát trong giai đoạn concurrent**, và dòng này mô tả mức occupancy ở hai thời điểm.
- `(Young)` trong nhãn pha minh họa cho **phạm vi thế hệ**; nếu log là `Old`/`Global`, không áp dụng cùng giả định về tập object được xử lý.

Không cộng **một dòng tổng hợp cycle** và **các phase con của cùng cycle** như những khoản thời gian độc lập; việc này thường khiến biểu đồ GC duration sai.

## 5. Phân biệt pause time, GC cycle duration và latency của request

Đối với low-latency GC, ít nhất có **ba đại lượng khác nhau**:

1. **STW pause duration**: thời gian mutators bị dừng tại một điểm GC cụ thể. Dòng `Pause ... <ms>` hoặc JFR `jdk.GCPhasePause` giúp đánh giá.
2. **Concurrent GC duration**: thời gian một hoạt động GC diễn ra cùng ứng dụng. Nó có thể dùng CPU và memory bandwidth trong thời gian dài **mà không dừng hoàn toàn Java threads**.
3. **Application response latency**: thời gian request từ lúc nhận đến lúc hoàn thành; chịu tác động của GC, CPU, lock, thread scheduling, I/O và tài nguyên downstream.

**Không nói “p99 request latency = p99 GC pause”**. Một GC pause 1 ms có thể trùng request đang chờ DB 100 ms; một GC phase concurrent kéo dài cũng có thể gián tiếp tăng tail latency vì tranh CPU. Phân tích SLO cần kết hợp **GC logs + request metrics + CPU/network/DB**.

### 5.1. Những thống kê pause có ý nghĩa

| Metric | Công thức / cách diễn giải | Cách sử dụng |
| --- | --- | --- |
| **Pause count** | Số **sự kiện STW pause kết thúc** trong cửa sổ đo | Cùng độ dài test để so tần suất |
| **Maximum pause** | `max(pause_ms)` | Đánh giá ca xấu nhất, dễ bị nhiễu bởi một outlier |
| **p50/p95/p99 GC pause** | Percentile của **các event pause** đã lọc đúng | Không đồng nghĩa percentile request |
| **Total STW wall time** | Tổng duration các pause STW **không trùng/đếm lặp** trong khoảng đo | Tỷ lệ thời gian JVM bị dừng |
| **STW fraction** | `total_stw_ms / wall_elapsed_ms` | Thước đo mất thời gian vì STW, **không phải toàn GC overhead** |
| **Concurrent cycle duration** | Từ khi chu kỳ/phase bắt đầu đến khi kết thúc | Phân tích tiến độ GC, không cộng vào STW |
| **Degenerated/Full count & time** | Số lần fallback và độ dài pause liên quan | Tín hiệu heap/headroom không đủ hoặc GC bị trễ |

Ví dụ có **4 pauses**: `[0.4, 0.7, 1.2, 6.0] ms`. `max=6.0ms` và `total=8.3ms`. Với chỉ bốn mẫu, **p99 không ổn định** và phụ thuộc định nghĩa percentile/interpolation của công cụ: đừng dựa vào một vài chục events để cam kết một SLO p99 GC nghiêm ngặt.

**Lưu ý chọn dữ liệu:**

- Không tính các dòng `[gc,start]` báo bắt đầu pha như một pause hoàn tất; nhiều dòng chỉ có tên phase **chưa có duration**.
- Không cộng các subphase `gc,phases` vào pause tổng của chúng; điều đó **double count**.
- Không xem `Full GC` là một event bình thường nếu mục tiêu là collector concurrent; phân tích riêng nguyên nhân và tác động.
- Khi GC log bị rotate hoặc mất file, không tính metric trên tập thiếu dữ liệu mà vẫn ghi “toàn thời gian”.

### 5.2. Tính p95/p99 application latency đúng cách

SLO ứng dụng có thể là: *“99% request HTTP hoàn thành dưới 80 ms tại tải 2.000 req/s”*. Đo bằng client/load generator hoặc telemetry đầu-cuối, không bằng số `Pause Final Mark` trong GC log. Ghép timestamps của latency spikes với các event `Pause`, `Full/Degenerated`, CPU throttling, DB pool wait và network errors.

Cùng một vùng quan sát nên có:

```text
wall_clock:     2026-11-29 09:00:00 -> 09:10:00 (+0700)
workload:       2,000 rps target, 100 concurrent clients
application:    p50 / p95 / p99 / max latency, errors, actual completed rps
GC:             Pause count, p95/p99/max, total STW, Degenerated/Full
CPU/system:     user/sys CPU time, throttling, RSS, GC worker utilization
memory:         heap used after GC, heap committed, old occupancy, OOMs
```

Dù GC pause ngắn, nếu **application p99 vượt SLO**, không kết luận cấu hình tốt chỉ vì vài dòng GC log đẹp.

## 6. Throughput: GC chạy concurrent vẫn có thể làm ứng dụng chậm

**Throughput hữu ích** thường là số công việc hoàn tất trong một đơn vị thời gian (*requests/s*, transactions/s, records/s), không phải “tổng thời gian GC ít nhất”.

```text
throughput = số request thành công / thời gian đo thực tế (giây)
error_rate = request lỗi / tổng request (cùng cửa sổ)
```

Chẳng hạn kết quả minh họa:

| Cấu hình | Completed rps | p99 request | Max STW pause | CPU process | Degenerated/Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shenandoah `satb` | 1.850 | 92 ms | 7 ms | 75% quota | 0 |
| **Shenandoah generational** | **1.970** | **79 ms** | 8 ms | 77% quota | 0 |
| G1 | 2.010 | 103 ms | 45 ms | 70% quota | 0 |

**Các số trong bảng hoàn toàn giả định để minh họa quyết định, không phải benchmark thực hiện ở đây.** Nếu yêu cầu là p99 dưới 80 ms, cấu hình generational có thể đạt trong ví dụ này, G1 không; nếu SLO cho phép 120 ms và tối ưu chi phí CPU, kết luận có thể khác.

### 6.1. Vì sao chỉ lấy “GC time / wall time” sẽ sai?

Trong collector STW thuần, người ta đôi khi ước lượng *mutator utilization* qua tỷ lệ thời gian không GC. Nhưng Shenandoah có nhiều **concurrent phases**, nên:

- Các pha concurrent **chồng lấn với thời gian ứng dụng đang chạy**.
- Tính `1 - (tổng duration của mọi GC phase) / wall time` có thể cho kết quả sai, thậm chí âm, vì cộng thời gian đồng thời.
- **STW fraction** chỉ đo phần ứng dụng dừng hoàn toàn; nó không đo CPU bị collector lấy đi **trong thời gian chạy song song**.
- Muốn ước lượng chi phí GC, cần **CPU time**, tình trạng cgroup quota/throttling, GC worker time nếu có, đồng thời đo **throughput thực tế**.

Một cấu hình có max pause 1 ms vẫn có thể làm throughput giảm nếu GC threads chiếm CPU thường xuyên. Ngược lại, mức chi phí CPU nhất định có thể đáng đánh đổi để đạt p99 latency thấp và tránh full GC.

## 7. Phân tích mức dùng bộ nhớ đúng cấp độ

**Java heap occupancy không phải process RSS**. Trong Shenandoah generational, còn cần phân biệt **young**, **old**, **free/reserve/headroom**, **committed** và **live**.

| Khái niệm | Diễn giải | Bẫy thường gặp |
| --- | --- | --- |
| `-Xmx` | Giới hạn heap tối đa | Không có nghĩa JVM đã commit hoặc dùng hết |
| `-Xms` | Heap khởi tạo theo cấu hình | Dùng `Xms=Xmx` có thể che khác biệt RSS khi so GC |
| **Used heap** | Dung lượng đang dùng tại một điểm đo | Đang có concurrent GC nên có thể tăng giữa các log lines |
| **Live heap after collection** | Lượng object còn reachable sau phase GC thích hợp | Phải đo sau thời điểm đồng nhất, không lấy một dòng tùy ý |
| **Young occupancy** | Object trong young và vùng dành cho thế hệ trẻ | Thay đổi nhanh; cần hiểu nhãn event và GC mode |
| **Old occupancy** | Object sống lâu, promotion, large objects tùy quy tắc collector | Tăng mãi có thể là retention, thiếu old reclamation hoặc leak |
| **Committed heap** | Bộ nhớ VM đã commit | Có thể lớn hơn live heap đáng kể |
| **RSS / cgroup memory** | Bộ nhớ cư trú toàn tiến trình/container | Bao gồm heap + metaspace + threads + code cache + native memory |
| **Allocation rate** | Bytes cấp phát trên đơn vị thời gian | Cao không tự chứng minh leak; xem tỷ lệ sống sót |

### 7.1. Đọc số kiểu `220M->173M(512M)`

Dòng `before->after(capacity)` mô tả một mốc occupancy; phạm vi có thể là heap tổng hoặc thế hệ riêng tùy tag và loại thông điệp. **Không** tính `220-173=47M` rồi nói “đã giải phóng 47M từ young” nếu log là **whole-heap occupancy** của concurrent phase.

Cũng không nhất thiết `before > after`. Trong concurrent marking/evacuation, ứng dụng vẫn allocate, nên số `after` có thể tăng. Nhìn thêm `[gc,heap]`, tên generation, thời điểm collection hoàn thành và ảnh snapshot sau một GC đủ điều kiện.

### 7.2. Bộ nhớ dư quyết định khả năng tránh fallback

Shenandoah cần đủ **headroom** để hoàn tất các concurrent cycles **trong lúc mutators vẫn cấp phát**. Nếu heap quá chật hoặc allocation spike quá nhanh, GC có thể không kịp thu hồi/evacuate, dẫn đến **Degenerated** hoặc **Full** fallback. Cơ chế generational cải thiện cơ hội thu hồi object ngắn hạn nhưng **không biến heap thiếu headroom thành vô hạn**.

Đọc GC logs để xem chuỗi nhân quả:

```text
Allocation tăng mạnh
    ↓
Available/free heap hoặc generation reserve thấp
    ↓
Heuristics kích hoạt Young/Old/Global cycle
    ↓
GC có kịp reclaim và để lại headroom?
    ├─ Có: trở lại chu kỳ bình thường
    └─ Không: Degenerated / Full GC → pause lớn, ảnh hưởng SLO
```

Điều tra các dấu hiệu `Allocation Failure`, `Degenerated GC`, `Full GC`, `OutOfMemoryError`, số lượng promotion, old growth, và tỉ lệ heap sau collection. Việc thấy **một** full GC khi startup/diagnostic không nhất thiết cùng mức độ nghiêm trọng với **full GC liên tiếp dưới tải ổn định**; phải phân tích nguyên nhân và frequency.

### 7.3. Memory metrics trong container

Chọn cùng cgroup limit, `-Xms/-Xmx`, JVM update, GC, CPU quota và native memory usage khi đo. **Heap used nhỏ hơn chưa chắc RSS nhỏ hơn**, nhất là khi `Xms=Xmx`, pre-touch hoặc page retention làm committed memory tương tự nhau. Trong production, theo dõi `container_memory_working_set` / cgroup `memory.current` và OOM kill tách biệt với Java `OutOfMemoryError`.

Với native memory nghi ngờ tăng, bật **Native Memory Tracking** có cân nhắc overhead (`-XX:NativeMemoryTracking=summary`) và xem `jcmd <PID> VM.native_memory summary`; **NMT không mặc định bật**, và NMT không giải thích toàn bộ bộ nhớ do native libraries ngoài sự theo dõi của VM.

## 8. JFR để kiểm chứng GC pause và lý do latency tăng

GC log text nhanh để tra nguyên nhân, nhưng **JFR (Java Flight Recorder)** cung cấp dữ liệu sự kiện chuẩn và có thể đối chiếu CPU, allocation, safepoints.

```bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
  -Xlog:gc*:file=shenandoah.log:time,uptime,level,tags \
  -jar app.jar
```

Đọc bằng `jfr` nếu bản JDK có công cụ:

```text
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause shenandoah.jfr
```

Event names và fields được cung cấp theo bản JDK/JFR configuration; nếu một event không có, kiểm tra recording settings, ngưỡng event và bản build. `jdk.GarbageCollection` đại diện cho thông tin về collection, **không tự đồng nghĩa một lần stop-the-world**; `jdk.GCPhasePause` dành cho phase pause. Không cộng một summary event và các phase pause của cùng cycle.

Để phân tích production:

- Tìm GC pause dài và đồng bộ với **p99 latency spike**.
- Nhìn `GCPhasePause` song song với **CPU load, allocation rate, thread states, class loading**.
- Nếu GC pauses không trùng tail latency, điều tra **concurrent CPU saturation, I/O, lock contention, throttling**.
- Chạy recording với **cùng cấu hình** trên hai nhánh A/B và xác nhận profiler overhead không làm lệch kết quả.

Nguồn: [Oracle JDK 27 — JFR & Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle Java 27 — Flight Recorder](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 9. Thiết kế phép thử A/B công bằng trên cùng JDK

Mục tiêu khoa học: đánh giá **Generational Shenandoah có cải thiện workload của hệ thống không**, chứ không chỉ tìm GC log đẹp. Cần ít nhất **hai cấu hình Shenandoah trên cùng binary JDK**; có thể bổ sung G1/ZGC nếu muốn chọn collector.

| Nhánh | GC mode | Flags riêng | Mục tiêu |
| --- | --- | --- | --- |
| **A — baseline** | Shenandoah single generation `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | So với thuật toán Shenandoah trước generational |
| **B — treatment** | Generational Shenandoah | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Đo lợi ích hai thế hệ trên cùng JVM |
| **C — tùy chọn** | G1 | `-XX:+UseG1GC` | Biết trade-off với collector mặc định |
| **D — tùy chọn** | ZGC | `-XX:+UseZGC` | So latency/CPU/memory với low-latency collector khác |

Trên **JDK 25–27**, **A/B** không cần `UnlockExperimentalVMOptions`. Trên **JDK 24** phải thêm unlock **chỉ cho B** vì B experimental; bản 24 chỉ để khảo sát lịch sử. Không lấy **JDK 24 A vs JDK 27 B** để kết luận Generational Shenandoah tốt hơn: khác JDK còn có JIT, GC, CDS, compact object headers, compiler và thư viện.

### 9.1. Các yếu tố phải giữ cố định

- **JDK vendor/build/update, OS/arch, CPU model, CPU quota/vCPU, cgroup limit**; sử dụng image/container cùng cấu hình.
- **Application artifact**, classpath/module path, request distribution, tỉ lệ đọc/ghi, kích cỡ dữ liệu, live set, các bước warm-up.
- **`-Xms/-Xmx`**, compact headers, compressed oops, large pages, memory pre-touch, GC log/JFR settings; nếu một lựa chọn GC không hỗ trợ flag đặc thù thì ghi rõ khác biệt.
- **Client concurrency, request arrival rate, duration** và seed dữ liệu; dùng nhiều vòng lặp và randomize thứ tự A/B để giảm lệch do cache/host.
- Các điều kiện **downstream**: DB connection pool, API rate limiting, I/O, mạng và các dịch vụ phụ trợ; nếu chúng là bottleneck thì không thể suy từ throughput về GC.

### 9.2. Cần thử nhiều dạng workload

| Workload | Điểm muốn kiểm tra |
| --- | --- |
| **Short-lived allocations** nhiều | Young reclamation, allocation throughput và CPU GC |
| **Live set lớn** / cache giữ lâu | Old cycles, old occupancy, promotion, memory overhead |
| **Burst allocation** bất ngờ | Khả năng tránh Degenerated/Full, p99 latency spike |
| **Heap sát giới hạn** | Headroom, OOM, degraded GC, throughput |
| **Stable throughput** 15–30 phút hoặc lâu hơn | GC ergonomics sau warm-up, steady state |
| **Cold startup/scale-up** | Khởi động, CDS/AOT và JIT (đo riêng steady state) |
| **Mix đọc/ghi/số lượng threads** giống production | Cross-generation references và write barrier costs |

Chạy đủ lâu để **xuất hiện young và old/global cycles** nếu cần đánh giá old footprint; một test chỉ chạy vài giây rồi kết luận chưa phản ánh bền vững của collector. Nếu không có events, đừng tự suy “không có GC tức nhanh hơn”; hãy xem allocation volume và window đo.

### 9.3. Bộ chỉ số quyết định

```mermaid
flowchart TD
    A["A/B trên cùng JDK và cùng workload"] --> B["Đọc GC log/JFR"]
    B --> C["GC: max/p99 pause, Full/Degenerated, concurrent CPU"]
    B --> D["Heap: live set, occupancy young/old, headroom"]
    A --> E["Ứng dụng: completed rps, p99 latency, error rate"]
    A --> F["Hệ thống: CPU, cgroup RSS, throttling, OOM"]
    C --> G{"SLO + tài nguyên + độ ổn định đều đạt?"}
    D --> G
    E --> G
    F --> G
    G -- "Có" --> H["Canary và triển khai có giám sát"]
    G -- "Không" --> I["Chẩn đoán bottleneck trước khi tuning"]
```

**Quyết định phải là một trade-off có số liệu**. Ví dụ: generational tăng throughput 9% nhưng memory RSS tăng 12% trong container đã gần OOM: cần đánh giá rủi ro chi phí/ổn định trước khi chọn. Ngược lại, nếu p99 request và allocation failures tốt hơn rõ rệt với cùng footprint, đó là bằng chứng có giá trị hơn số lượng young cycles.

## 10. Ví dụ tải thực nghiệm có kiểm soát bằng Java chuẩn

Ví dụ dưới tạo **nhiều object ngắn hạn** và một tập **object còn sống tạm thời**. Nó hữu ích để làm xuất hiện GC logs trong môi trường học, **không thay thế benchmark của service thật**.

Tạo file `ShenandoahLoad.java`:

```java
import java.util.concurrent.TimeUnit;

public class ShenandoahLoad {
    // Tham chiếu còn sống đến cuối bài thử để quan sát live-set ổn định.
    static volatile byte[][] retained;
    static volatile long sink;

    public static void main(String[] args) {
        int seconds = args.length == 0 ? 60 : Integer.parseInt(args[0]);
        if (seconds <= 0) throw new IllegalArgumentException("seconds > 0");

        byte[][] ring = new byte[4096][];
        long started = System.nanoTime();
        long deadline = started + TimeUnit.SECONDS.toNanos(seconds);
        long operations = 0;
        long checksum = 0;

        while (System.nanoTime() < deadline) {
            int size = 256 + (int) (operations & 511);
            byte[] temporary = new byte[size];
            byte[] surviving = new byte[2048];
            surviving[0] = (byte) operations;

            ring[(int) (operations % ring.length)] = surviving;
            checksum += temporary.length + surviving[0];
            operations++;

            if ((operations & 8191L) == 0) {
                // Quan sát được để giảm nguy cơ JIT loại bỏ toàn bộ workload.
                sink = checksum;
            }
        }

        retained = ring;
        sink = checksum;
        double elapsed = (System.nanoTime() - started) / 1e9;
        System.out.printf("operations=%d elapsed=%.3fs ops_per_sec=%.1f checksum=%d%n",
                operations, elapsed, operations / elapsed, checksum);
    }
}
```

Biên dịch trên JDK 25/27:

```bash
javac ShenandoahLoad.java

# A: Shenandoah một thế hệ, có mode rõ ràng
java -Xms256m -Xmx256m \
  -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
  -Xlog:gc*:file=run-satb.log:time,uptime,level,tags \
  ShenandoahLoad 60

# B: Generational Shenandoah, cùng JDK/heap/input
java -Xms256m -Xmx256m \
  -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
  -Xlog:gc*:file=run-gen.log:time,uptime,level,tags \
  ShenandoahLoad 60
```

Thử nghiệm này có độ biến thiên do JIT, runtime và CPU scheduler; `ops_per_sec` chỉ là **throughput nội bộ của workload mô phỏng**, không phải số request HTTP hay khả năng thực tế của ứng dụng. Mảng `ring` chiếm khoảng 8 MiB dữ liệu còn sống, cùng overhead của các mảng con; `temporary` có thể bị tối ưu bởi JIT tùy trường hợp. Muốn đo allocation behavior cụ thể, dùng **JFR allocation samples/GC logs**, tránh cho rằng số byte cấp phát bằng phép nhân lý thuyết của nguồn Java.

**Không cố tình gây `OutOfMemoryError` trên production** để tạo full GC. Nếu dùng bài thử để khảo sát heap pressure, chạy trên máy test có cgroup/heap giới hạn và thu thập log/traces đầy đủ.

## 11. Cách tổng hợp kết quả GC log để không đọc nhầm

### 11.1. Bước xử lý đúng

1. **Xác định config**: JDK/vender/VM version, ShenandoahGCMode, GC heuristics, `-Xms/-Xmx`; xác nhận event có young/old.
2. **Chọn cửa sổ steady state**: tách JVM startup/warm-up và shutdown; giữ timestamp đồng nhất với load test.
3. **Nhóm theo `GC(n)`** nhưng không giả định một dòng đồng nghĩa một cycle hoàn chỉnh.
4. **Lọc STW pauses kết thúc**: event có `Pause` và duration `ms`; bỏ `gc,start` và các subphase lồng khi tính tổng.
5. **Tách concurrent phases**: tính duration riêng để xem progress/GC CPU work; không đưa vào p99 STW.
6. **Đếm fallback**: Degenerated, Full GC, allocation failures, OOM; ghi thời điểm và heap pressure trước đó.
7. **Tính distribution**: count, max, p50/p95/p99 và tổng STW với số lượng mẫu đủ lớn.
8. **Đọc heap ở mốc nhất quán**: trước/sau collection và generation rõ ràng, không coi mọi `M->M` là live-set.
9. **Kết hợp request throughput/latency + CPU + RSS** để đánh giá kết quả.
10. **Lưu log gốc, cấu hình parser, JDK version** để tái hiện; kết quả của tool phân tích cần cross-check với JFR/nhãn log.

### 11.2. Ví dụ bảng tóm tắt sau khi phân tích

Bảng dưới là **mẫu báo cáo cần điền từ dữ liệu đo**, không phải số liệu do bài học đã chạy:

| Metric | Shenandoah `satb` | Shenandoah `generational` | Hướng đánh giá |
| --- | --- | --- | --- |
| Actual completed rps | … | … | Cao hơn nếu error rate không tăng |
| HTTP p99 latency (ms) | … | … | Phải dưới ngưỡng SLO |
| GC STW p99 / max (ms) | … | … | Thấp hơn có lợi, nhưng chưa đủ |
| Total STW / 10 min (ms) | … | … | Không double count phases |
| Young cycle count | N/A | … | So đúng cơ chế, không lấy nhiều hơn là xấu |
| Old/global cycle count | … | … | Xem old reclamation và cause |
| Degenerated GC count | … | … | Thường kỳ vọng rất ít/0 |
| Full GC count | … | … | Thường kỳ vọng rất ít/0 |
| Live heap sau GC (MiB) | … | … | Cùng dữ liệu đầu vào |
| Process RSS / cgroup peak (MiB) | … | … | Phản ánh tổng RAM vận hành |
| Process CPU / GC CPU | … | … | Cost/performance |
| OOM, errors, timeouts | … | … | Không chấp nhận hồi quy độ đúng |

### 11.3. Chú ý khi dùng GCViewer/GCEasy và parser tự viết

Không phải parser GC logs nào cũng hiểu **Generational Shenandoah trong JDK 25–27**. Một parser dành cho Shenandoah `satb` (chỉ một thế hệ) có thể:

- Không nhận ra `Young`/`Old` và coi tất cả là global.
- Tính đồng thời `Concurrent` thành `Pause`, làm max GC pause cao giả tạo.
- Không phân biệt một line `gc,start` với line completed.
- Cộng duration các subphases với phase tổng, dẫn đến double count.
- Không nhận `Degenerated` / `Full` hoặc phân loại sai.

Khi cần tự viết parser, dùng test input **từ đúng bản JDK**; nên dựa trên **tag/level, GC ID, loại event và JFR metadata** thay vì chỉ regex tìm số cuối dòng. Một dashboard không nhận diện được generational Shenandoah **không phải bằng chứng GC không hoạt động**.

## 12. Chẩn đoán các trường hợp quan trọng

| Triệu chứng quan sát | Cách diễn giải đúng | Hành động tiếp theo |
| --- | --- | --- |
| Startup ghi `Using Shenandoah` nhưng không có Young/Old | Có thể đang ở mode **`satb`** | Xem `ShenandoahGCMode` trong `VM.flags -all` |
| `ShenandoahGCMode=generational` bị từ chối trên JDK 24 | Quên `UnlockExperimentalVMOptions` hoặc build thiếu mode | Dùng đúng flags JDK 24; không chọn JDK 24 non-LTS cho production mới |
| Nhiều `Pause ... (Young)` ngắn | Young cycles đang làm nhiệm vụ; không mặc định là vấn đề | Xem tổng STW, allocation rate và request throughput |
| Concurrent marking/evacuation kéo dài | Collector làm việc đồng thời; duration không đồng nghĩa STW | Xem CPU quota, GC workers, allocation và ứng dụng |
| Heap occupancy tăng dù concurrent GC chạy | Mutators vẫn cấp phát; line là snapshot của một pha | Đọc heap sau complete collection, old live set và headroom |
| Old occupancy tăng dần nhiều giờ | Cache giữ lâu, promotion, rò rỉ hoặc old collection không đủ | Heap dump/JFR ở staging, kiểm tra allocation-retention |
| `Degenerated GC` lặp lại | Concurrent collection không kịp đối phó áp lực | Xem `-Xmx`, allocation bursts, CPU contention, free reserve |
| `Full GC` gây p99 spike | Fallback tốn pause; ưu tiên điều tra | Phân tích nguyên nhân, heap/live set, scale và GC logs |
| GC pause rất thấp nhưng p99 request cao | Có thể I/O, lock, CPU throttling, GC concurrent cạnh tranh CPU | Ghép JFR, request traces, CPU and DB metrics |
| Throughput tăng nhưng RSS/cgroup peak tăng nhiều | Trade-off memory versus CPU/time | Đánh giá RAM budget, OOM risk, deployment density |
| Gen mode chạy với `ShenandoahGCHeuristics=compact` thất bại | Generational chỉ hỗ trợ `adaptive` theo JDK 27 man page | Bỏ heuristics không tương thích |
| GC log parser cho p99 pause 1 giây nhưng JFR chỉ vài ms | Có thể đếm concurrent cycle là STW hoặc double count | Kiểm tra nhãn `Pause`/`Concurrent` và JFR phase pause |
| Chạy benchmark trên Java 27 mặc định và thấy không có Shenandoah | Default collector không phải Shenandoah | Bật `-XX:+UseShenandoahGC`, xác nhận collector/mode |
| Kết quả Java 24 vs Java 27 thay đổi mạnh | Nhiều đổi khác ngoài GC | A/B trên **cùng JDK** trước khi so phiên bản |

### Có nên chuyển ngay sang G1 hoặc ZGC?

Không có GC nào thắng cho mọi workload. **G1** thường là baseline hợp lý cho ứng dụng phổ thông; **ZGC** cũng nhắm mục tiêu low latency; **Generational Shenandoah** có thể hấp dẫn khi allocation cao, muốn pause ngắn và cải thiện throughput với heap bị giới hạn. So sánh phải đặt trên **yêu cầu request SLO, RAM/cgroup, CPU quota và cost**, không chỉ tuyên bố “Shenandoah là low-pause GC nên luôn tốt nhất”.

Lưu ý khi đối chiếu logs: **G1 dùng thuật ngữ Young/Mixed STW evacuation**, còn **Generational Shenandoah kết hợp nhiều phần concurrent**. Parser và công thức tính “GC time” cần tôn trọng thiết kế collector. **ZGC từ JDK 24 không còn non-generational mode** (JEP 490), nên cũng không bê nguyên cấu hình ZGC cũ khi làm phép so sánh trên JDK 25/27.

## 13. Checklist vận hành và nâng cấp

- [ ] Dùng **JDK vendor/binary còn được cập nhật**, ưu tiên JDK 25 LTS khi hệ thống cần chính sách LTS; không duy trì JDK 24 non-LTS làm production mới.
- [ ] Nhớ **JEP 404 experimental JDK 24** và **JEP 521 product từ JDK 25**; không thêm unlock flag theo hướng dẫn cũ nếu đang trên JDK 25–27.
- [ ] Xác nhận **JDK 27 mặc định ShenandoahGCMode=satb**, JEP 535 nhắm JDK 28 và chưa phải hành vi ổn định của JDK 27.
- [ ] Bật chính xác **`-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`** và kiểm tra flag qua `VM.flags -all`; không suy từ tên collector.
- [ ] Giữ `ShenandoahGCHeuristics=adaptive` trong generational mode trừ khi tài liệu bản JDK mới xác nhận thay đổi.
- [ ] Ghi log `-Xlog:gc*` với timestamp và uptime; kiểm soát số file rotation, overhead và quyền truy cập.
- [ ] Phân loại `Pause` vs `Concurrent`, young/old/global, bình thường vs Degenerated/Full; không double count phase/cycle.
- [ ] Tách **GC pause p99** khỏi **HTTP p99** và **GC CPU time** khỏi **GC wall-clock duration**.
- [ ] Đánh giá throughput bằng **successful completed requests/s** tại error rate và arrival rate tương đương.
- [ ] Theo dõi live heap, young/old occupancy, allocation/promotion, RSS/cgroup memory và OOM độc lập.
- [ ] Thử allocation bursts, live set lớn, heap pressure và steady state đủ lâu để có old cycles.
- [ ] A/B **trên cùng JDK, cùng workload, heap, CPU quota, GC log/JFR settings**, lặp nhiều lần và ghi số liệu phân tán.
- [ ] Nếu full/degenerated xảy ra, giải quyết thiếu headroom/CPU/retention trước khi chỉnh các cờ tuning không có bằng chứng.
- [ ] Không giả định các GC log parsers cũ hỗ trợ Shenandoah generational; đối chiếu với JFR và raw logs.
- [ ] Canary trên production, đặt cảnh báo p99 latency, full/degenerated rate, cgroup memory và CPU throttling; có kế hoạch rollback collector.
- [ ] Khi nâng từ JDK 25/27 lên JDK 28 về sau, kiểm tra lại default Shenandoah mode theo JEP 535, không tự coi việc đổi mặc định đã xảy ra ở 27.

## 14. Câu hỏi ôn tập

**1. Trên JDK 27, chỉ bật `-XX:+UseShenandoahGC` có dùng generational không?** Không. Mặc định mode vẫn `satb`; thêm `-XX:ShenandoahGCMode=generational` và kiểm tra cờ thực.

**2. `Concurrent marking 60ms` có được cộng vào `total STW pause time` không?** Không. Nó phản ánh pha concurrent. Chỉ tính các STW `Pause` events đã hoàn tất; dùng JFR để xác nhận loại event.

**3. Tại sao log `180M->200M` trong một concurrent phase không chứng minh memory leak?** Mutators vẫn allocate trong lúc collector làm việc. Leak cần chứng minh live set/retention tăng theo nhiều complete collections và thời gian thực tế.

**4. Thấy nhiều young cycles nhưng throughput tăng, p99 request tốt và full GC giảm, nên kết luận gì?** Nhiều young cycles tự nó không xấu. Đánh giá theo throughput/latency/memory/CPU và cost tổng thể.

**5. Khi nào `Degenerated` hoặc `Full GC` đáng lo nhất?** Khi lặp lại dưới tải ổn định, làm p99 latency xấu hoặc dẫn tới OOM; cần phân tích headroom, CPU, old occupancy và allocation spikes.

**6. Vì sao không thể lấy `1 − tổng concurrent GC seconds / wall seconds` làm mutator utilization?** Vì GC chạy **đồng thời** với ứng dụng; cộng thời lượng concurrent và trừ khỏi wall-clock là sai mô hình.

**7. Có nên dùng `ShenandoahGCHeuristics=static` khi chạy generational trên JDK 27 không?** Không. Tài liệu `java` JDK 27 chỉ hỗ trợ **`adaptive`** cho generational mode.

**8. JEP 535 đã khiến JDK 27 dùng generational mặc định chưa?** Chưa. Đây là thay đổi được đưa vào kế hoạch **JDK 28**, không áp dụng hồi tố cho bản JDK 27 đã phát hành.

## 15. Tài liệu tham khảo còn hiệu lực

1. [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): thiết kế và cách opt-in trong **JDK 24**.
2. [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): chuyển thành **product feature trong JDK 25**, mục tiêu throughput, memory và resilience.
3. [JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): **kế hoạch cho JDK 28**, không dùng để suy mặc định trên JDK 27.
4. [Oracle — The java Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics=adaptive`, Unified Logging/rotation.
5. [Red Hat — OpenJDK 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_red_hat_build_of_openjdk_25.0.1/index): xác nhận mode generational product ở JDK 25 và bỏ requirement `UnlockExperimentalVMOptions`.
6. [Oracle — JDK 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): nguyên tắc chọn collector, đánh giá throughput, pause, heap.
7. [Oracle — JDK 27 Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog:gc*`, levels, decorators, file rotation, hạn chế parser cũ.
8. [Oracle — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): thay thế `PrintGCDetails` và các flag logging cũ.
9. [Oracle — JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, jcmd, heap, phương pháp chẩn đoán.
10. [OpenJDK JEP 271 — Unified GC Logging](https://openjdk.org/jeps/271): cấu trúc logging chuẩn còn dùng ở JDK hiện hành.
11. [Red Hat Developer — A Beginner's Guide to Shenandoah GC](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): **tham khảo khái niệm concurrent Shenandoah**, nhưng bài này mô tả **chế độ cũ chỉ một thế hệ**, không được dùng để phủ nhận generational trong JDK 25–27.

> **Ghi nhớ:** Đọc Generational Shenandoah phải bắt đầu từ **JDK + GC mode đã xác nhận**, sau đó **tách stop-the-world pauses khỏi các concurrent phases** và đánh giá **throughput ứng dụng, request p99, CPU, live heap, RSS và sự kiện Degenerated/Full** trong cùng workload. Từ **JDK 25**, chế độ generational là product feature nhưng vẫn **opt-in đến JDK 27**; default mới theo JEP 535 thuộc JDK 28 trong tương lai.
