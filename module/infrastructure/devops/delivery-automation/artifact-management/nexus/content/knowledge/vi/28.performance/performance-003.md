# Điều chỉnh JVM theo hướng dẫn của phiên bản đang dùng

> **Chương:** Hiệu năng
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Điều chỉnh JVM cho Sonatype Nexus Repository theo đúng release, Java runtime và database; phân bổ heap/direct memory, chọn nơi cấu hình theo package/container, quan sát GC và memory pressure, benchmark và rollback.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Xác định Nexus version, Java runtime, database và deployment model trước khi chỉnh JVM.
2. Phân biệt heap, direct memory, OS page cache, process/container memory và storage I/O.
3. Áp dụng nguyên tắc `-Xms` bằng `-Xmx` và phân bổ RAM theo hướng dẫn Sonatype.
4. Chỉnh đúng file `nexus.vmoptions` hoặc biến `INSTALL4J_ADD_VM_PARAMS` theo kiểu cài đặt/version.
5. Tránh áp dụng GC flags, JVM options hoặc Java runtime cũ vào release mới.
6. Đo heap, GC pauses, direct memory, RSS, OOM và latency trước/sau thay đổi.
7. Điều chỉnh theo profile workload và benchmark thay vì tăng heap theo cảm tính.
8. Lập kế hoạch restart, rollback và xác minh sau khi đổi JVM.

**Nguyên tắc:** không có một cấu hình JVM tối ưu cho mọi Nexus instance. Xác minh version, Java runtime, database, RAM thực được cấp cho process/container và workload trước. Chỉ thay đổi các tham số Sonatype hỗ trợ, từng nhóm một, có baseline và rollback.

## 2. Vì sao phải điều chỉnh theo phiên bản?

JVM options và cách đóng gói Java đã thay đổi qua các release Nexus Repository. Một cấu hình từng đúng ở bản cũ có thể không còn tác dụng hoặc gây lỗi ở bản mới.

### 2.1. Các mốc version quan trọng

| Nexus release | Thay đổi cần lưu ý | Tác động khi cấu hình |
| --- | --- | --- |
| Trước 3.78 | JVM options thường lấy từ `bin/nexus.vmoptions`; Java runtime có thể phụ thuộc gói cài hoặc cấu hình external | Đọc hướng dẫn của đúng release, không dùng cấu hình container mới một cách mặc định |
| 3.78+ Docker image | `nexus.vmoptions` không còn áp dụng cho Docker images; JVM options được truyền qua `INSTALL4J_ADD_VM_PARAMS` | Cập nhật env/container config, không sửa file vmoptions trong image để mong có hiệu lực |
| 3.87+ official packages/images | Bundle có Java 21 runtime được khuyến nghị | Thông thường không cần cài Java hệ thống riêng; kiểm tra external JVM override nếu có |
| 3.98 hiện hành | Các release notes có thay đổi runtime/security khác | Luôn đối chiếu release notes và cấu hình mới trước upgrade |

Nexus 3.87+ chính thức đi kèm Java 21. Nếu instance dùng external runtime qua `APP_JAVA_HOME` hoặc `INSTALL4J_JAVA_HOME_OVERRIDE`, phải kiểm tra Java Compatibility Matrix; không tự đổi sang một JDK chỉ vì host đã cài bản đó.

### 2.2. Xác minh runtime trước khi sửa

Ghi lại:

- Nexus version/build và edition;
- Java vendor/version thực tế của process Nexus;
- Cài đặt Linux/Windows service, Docker hay Kubernetes/Helm;
- Database: PostgreSQL hoặc H2; các bản rất cũ có thể từng dùng OrientDB;
- Host RAM, cgroup/container memory limit và CPU quota;
- Blob store type, database location và storage latency;
- Node count/HA topology;
- Giá trị JVM options hiện tại và nguồn cấu hình;
- Ngày thay đổi gần nhất, restart và peak workload.

Không lấy `java -version` từ terminal làm bằng chứng duy nhất nếu Nexus dùng bundled Java hoặc service có `APP_JAVA_HOME` riêng. Xem process command line, startup log và runtime diagnostics.

## 3. Hiểu các vùng bộ nhớ

JVM và Nexus sử dụng nhiều vùng memory; heap chỉ là một phần.

### 3.1. Heap memory

Heap lưu Java objects do ứng dụng tạo. Garbage Collector (GC) thu hồi object không còn được tham chiếu.

- `-Xms`: initial/minimum heap size.
- `-Xmx`: maximum heap size.
- Sonatype yêu cầu hai giá trị bằng nhau trong hướng dẫn memory hiện hành.
- Tăng heap quá mức không tự động tăng hiệu năng; nó có thể làm OS thiếu RAM và GC pause dài hơn.

### 3.2. Direct memory

Direct memory được cấp ngoài heap và hỗ trợ I/O/buffer xử lý dữ liệu lớn. Cờ thường dùng để đặt giới hạn:

```text
-XX:MaxDirectMemorySize=<size>
```

Direct memory không nằm trong `-Xmx`; phải cộng vào ngân sách process. Không đặt heap và direct memory mỗi vùng chiếm 2/3 RAM vì tổng vượt khả năng host.

### 3.3. Native/process memory

Process còn cần:

- Metaspace và class metadata;
- Thread stacks;
- JIT/compiler và code cache;
- GC structures;
- Native libraries, TLS buffers và memory-mapped files;
- JVM/runtime overhead;
- Các agent/integration cùng process nếu có.

Do đó RSS/process memory thường lớn hơn heap committed/used. Container OOM có thể xảy ra dù heap chưa chạm `-Xmx`.

### 3.4. OS memory và page cache

Nexus cần RAM cho hệ điều hành, filesystem page cache, network buffers, database client và các process nền. Sonatype khuyến nghị giữ ít nhất 1/3 host RAM chưa phân bổ cho Nexus heap/direct memory để dành cho OS và buffers.

Không coi RAM trống là lãng phí. Cache của OS có thể cải thiện blob read throughput; cấp heap quá lớn có thể làm cache giảm và khiến hệ thống chậm hơn.

### 3.5. Tổng quan memory budget

```mermaid
flowchart TB
    RAM[Host or container memory budget]
    RAM --> JVM[JVM process]
    RAM --> OS[OS and filesystem page cache]
    JVM --> HEAP[Java heap: Xms/Xmx]
    JVM --> DIRECT[Direct memory]
    JVM --> NATIVE[Metaspace, thread stacks, JIT, GC, native overhead]
```

Đây là mô hình khái niệm. Trong container, tổng memory limit phải bao phủ toàn bộ memory mà cgroup tính vào container, không chỉ các cờ heap.

## 4. Nguyên tắc memory theo tài liệu Sonatype

Trang Nexus Repository Memory Overview hiện hành (cập nhật 20/11/2026) nêu các hướng dẫn sau:

1. `-Xms` và `-Xmx` phải bằng nhau.
2. Mức heap tối thiểu được trang này nêu là 2703M.
3. Không tăng heap vượt khuyến nghị hoặc đặt min/max khác nhau nếu không có chỉ dẫn cụ thể.
4. Với PostgreSQL/H2, hướng dẫn sizing tham khảo `-Xmx` khoảng 50% host RAM và Max Direct Memory khoảng 25% host RAM.
5. `max heap + max direct memory` không vượt 2/3 host RAM.
6. Giữ ít nhất 1/3 host RAM cho OS/buffers.
7. Nếu heap trên 8G, bảo đảm host đủ RAM và GC phù hợp được bật.

Đây là sizing guidance, không phải công thức thay cho capacity planning. Container memory limit, database workload, page cache, HA node sizing, request rate và storage latency đều ảnh hưởng.

### 4.1. Ví dụ tham khảo PostgreSQL/H2

| Host RAM | Xms = Xmx | MaxDirectMemorySize | Phần còn lại cho OS/overhead tối thiểu theo ví dụ |
| --- | --- | --- | --- |
| 8 GiB | 4 GiB | 2 GiB | 2 GiB |
| 16 GiB | 8 GiB | 4 GiB | 4 GiB |
| 32 GiB | 16 GiB | 8 GiB | 8 GiB |
| 64 GiB | 30 GiB | 16 GiB | 18 GiB |

Đây là các cấu hình ví dụ do Sonatype công bố cho PostgreSQL/H2, không phải khuyến nghị áp dụng tự động. Ở 32 GiB, Compressed OOPs có thể bị tắt làm JVM sử dụng nhiều memory hơn. Tài liệu hiện hành khuyến nghị PostgreSQL cho triển khai mới; không dùng cột OrientDB trong bảng cũ để thiết kế deployment mới.

### 4.2. Kiểm tra container limit

Ví dụ container được cấp 8 GiB:

- Không thể chỉ đặt heap 8 GiB rồi kỳ vọng container đủ bộ nhớ;
- Heap và direct memory phải nằm trong container budget;
- Native memory và OS/container overhead vẫn cần không gian;
- Cgroup limit có thể thấp hơn host RAM; tính theo giá trị container thực sự được cấp.

Đối với Kubernetes, kiểm tra `resources.requests` và `resources.limits.memory`; JVM heap không tự động bằng memory limit. Nếu limit thấp hơn tổng heap + direct + native overhead, container có thể bị OOMKilled.

## 5. Chọn heap và direct memory

### 5.1. Không tăng heap để sửa mọi triệu chứng

Heap pressure có thể do:

- Nhiều concurrent requests hoặc large metadata scans;
- Search/query workload nặng;
- Nhiều components/assets hoặc metadata cache;
- Task cleanup/compact cùng chạy với traffic;
- Plugin hoặc integration tạo object retention;
- Memory leak hoặc bug;
- Heap thực sự quá nhỏ so với profile.

Nhưng latency cao cũng có thể do disk I/O, network, database, upstream proxy hoặc GC pause. Trước khi tăng heap, đối chiếu GC logs, heap occupancy, CPU, database, storage và request latency.

### 5.2. Ví dụ tính ngân sách

Host 16 GiB, dùng PostgreSQL theo ví dụ Sonatype:

```text
Host RAM:                 16 GiB
Heap Xms/Xmx:              8 GiB
Max Direct Memory:         4 GiB
Remaining host RAM:        4 GiB
```

Phần 4 GiB còn lại dành cho OS, filesystem cache và native/process overhead. Nếu có sidecar, monitoring agent hoặc database chạy cùng host, chúng cũng phải nằm trong ngân sách; cần giảm cấu hình hoặc tách workload.

### 5.3. H2 và PostgreSQL

Không áp dụng ví dụ database cũ như một kế hoạch dài hạn cho production. System Requirements hiện hành khuyến nghị PostgreSQL; H2 embedded chỉ phù hợp workload nhỏ trong giới hạn được công bố và container-based deployments không được hỗ trợ với H2 theo trang requirements.

Khi chuyển từ H2 sang PostgreSQL, memory topology cũng thay đổi vì database có thể chạy ngoài host Nexus. Tính heap/direct theo process Nexus, sau đó sizing PostgreSQL riêng; không cộng RAM database ngoài host vào ngân sách JVM Nexus.

### 5.4. HA

Trong HA, memory sizing được áp dụng cho từng node. Không chia tổng RAM của cluster cho các node rồi cấu hình mỗi node như thể dùng chung heap. Mỗi node cần đủ RAM, CPU và memory budget riêng theo profile và reference architecture.

## 6. Garbage Collection (GC)

GC thu hồi heap nhưng cũng tiêu thụ CPU và có thể tạo pause. Cần xem loại collector đang chạy trước khi đổi flags.

### 6.1. Java runtime hiện hành

Nexus 3.87+ official bundle có Java 21. JVM hiện đại có mặc định GC được chọn theo runtime/heap/platform. Không thêm một cờ GC cũ chỉ vì thấy trong blog hoặc nexus.vmoptions của bản legacy.

### 6.2. G1GC và Java 8 legacy

Trang Memory Overview ghi `-XX:+UseG1GC` trong mục **Legacy Java 8 Only**, với heap từ 8GB trở lên. Đây là hướng dẫn cho runtime legacy đó; không sao chép cờ sang Java 21 một cách máy móc.

Nếu đang chạy Java 8/Nexus cũ, kiểm tra Java compatibility matrix và đúng tài liệu release. Việc bật G1GC không thay cho sizing heap/direct và quan sát GC pause.

### 6.3. Đọc triệu chứng GC

| Dấu hiệu | Có thể chỉ ra | Kiểm tra tiếp |
| --- | --- | --- |
| Heap occupancy luôn cao sau full GC | Retained objects, cache, leak hoặc heap thiếu | Heap dump/GC logs, object histogram, allocation |
| GC pause dài | Heap lớn, allocation pressure hoặc collector/flags không phù hợp | GC log, pause percentiles, CPU |
| GC liên tục nhưng heap chưa cao | Allocation rate cao hoặc workload burst | Allocation profiling, request/task concurrency |
| CPU cao trong GC | GC pressure hoặc heap/object churn | GC CPU time, allocation rate |
| Container OOMKilled nhưng heap dưới Xmx | Direct/native/thread/page cache hoặc cgroup limit | RSS, cgroup memory, NMT nếu được phép |

Không tự động giảm GC pause bằng cách đặt hàng loạt `-XX` flags chưa được Sonatype hỗ trợ. Thu log/profiling trong cửa sổ ngắn, có kế hoạch bảo vệ dữ liệu.

## 7. Chỉnh JVM theo cách cài đặt

### 7.1. Standard self-hosted installation

Sonatype mô tả JVM startup options trong:

```text
$install-dir/bin/nexus.vmoptions
```

Mỗi JVM option nằm trên một dòng. Trước khi chỉnh:

1. Xác nhận process thực sự đọc file này.
2. Backup file hiện tại và ghi checksum.
3. Chỉnh đúng các dòng memory (`-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`).
4. Giữ các property còn lại nguyên vẹn.
5. Đảm bảo owner/permission của file đúng user chạy Nexus.
6. Restart Nexus theo service procedure.
7. Xác minh startup log và runtime arguments.

Ví dụ cấu trúc:

```text
-Xms8G
-Xmx8G
-XX:MaxDirectMemorySize=4G
```

Chỉ dùng ví dụ khi host/process budget phù hợp, chẳng hạn ví dụ 16 GiB PostgreSQL/H2 trong bảng trên. Không thay nguyên file bằng ba dòng này vì file có thể chứa các property runtime cần thiết khác.

### 7.2. Docker image từ Nexus 3.78 trở lên

Từ Nexus Repository 3.78, `nexus.vmoptions` không áp dụng cho Docker images. Cấu hình JVM dùng environment variable:

```text
INSTALL4J_ADD_VM_PARAMS
```

Ví dụ Docker Compose:

```yaml
services:
  nexus:
    image: sonatype/nexus3:<version-pinned>
    environment:
      INSTALL4J_ADD_VM_PARAMS: >-
        -Xms4G -Xmx4G
        -XX:MaxDirectMemorySize=2G
    deploy:
      resources:
        limits:
          memory: 8G
```

Đây là ví dụ minh họa cho container limit 8 GiB, không phải sizing universal. Compose `deploy.resources` có thể được triển khai khác tùy runtime; xác minh Docker/Swarm/Kubernetes thực sự enforce limit. Không dùng tag `latest` cho môi trường production.

### 7.3. Kubernetes/Helm

Với Helm chart/operator, đưa JVM params qua values/environment mechanism được chart/version hỗ trợ. Không sửa trực tiếp pod đang chạy vì thay đổi sẽ mất khi reschedule/upgrade.

Kiểm tra:

- Pod memory request/limit;
- Env `INSTALL4J_ADD_VM_PARAMS` trong rendered manifest;
- Java runtime thực tế;
- Restart rollout và readiness;
- OOMKilled/restart count;
- Persistent data volume và database connection.

Chart/operator có thể có cấu hình riêng cho JVM. Dùng values schema của đúng chart release thay vì đoán key.

### 7.4. Windows service

Với Windows service, Sonatype có hướng dẫn cấu hình `nexus.vmoptions`, nhưng khi Nexus đã được cài làm Windows service, thay đổi file có thể không được service nhận tự động; tài liệu cài đặt lưu ý service có thể cần được reinstall để nhận thay đổi cấu hình do installer thiết lập.

Trước khi thay:

1. Xác định cách service được cài và version.
2. Backup service configuration và vmoptions.
3. Theo Windows service instructions của release.
4. Thực hiện restart/reinstall theo hướng dẫn hỗ trợ.
5. Xác minh process command line và JVM args mới.

Không uninstall service theo suy đoán; bảo đảm data directory và service identity được giữ nguyên.

## 8. Java runtime và upgrade

### 8.1. Bundled Java

Từ Nexus 3.87, official packages/images gồm bundled Java 21. Điều này giảm nhu cầu quản lý system Java riêng nhưng không có nghĩa mọi custom Java option từ runtime cũ đều nên được giữ.

### 8.2. Java compatibility matrix

Nếu dùng external runtime, kiểm tra:

- Nexus version được hỗ trợ với Java major version nào;
- Vendor/distribution được kiểm thử;
- `APP_JAVA_HOME` hoặc override đang có hiệu lực;
- Các native/JVM agents có tương thích Java mới không;
- Truststore/certificate và DNS behavior sau upgrade;
- GC flags/diagnostic options còn hợp lệ không.

### 8.3. Upgrade và custom options

Trước upgrade:

1. So sánh `nexus.vmoptions` mới với file cũ.
2. Review từng custom option, không copy tất cả.
3. Xác minh option còn được nhận trong Java bundle mới.
4. Revalidate memory budget và container limits.
5. Benchmark sau upgrade bằng cùng workload.

Sonatype lưu ý Java 21 bundle từ 3.87+ có truststore mặc định mới; custom certificates được thêm vào Java truststore cũ có thể cần được cấu hình lại. Dù không trực tiếp là memory setting, điều này có thể làm outbound integrations fail sau upgrade; đưa vào smoke test.

## 9. Không chỉ JVM: giới hạn hệ thống ảnh hưởng hiệu năng

Tài liệu System Requirements nhấn mạnh Nexus thường bị giới hạn bởi I/O (disk và network) hơn CPU. JVM tuning không giải quyết:

- Blob store disk latency/throughput;
- PostgreSQL latency/connection pool;
- Network congestion hoặc reverse proxy timeout;
- DNS/upstream registry latency;
- File descriptor limit;
- Container CPU throttling;
- Cleanup/compact task cạnh tranh I/O;
- Quá nhiều concurrent requests/threads.

Trước khi tăng heap, kiểm tra CPU, disk queue, storage latency, database wait, network và file descriptors. Sizing profile của Sonatype là hướng dẫn tổng thể cho node (CPU/RAM/requests), không phải bảng heap trực tiếp.

### 9.1. Khi nào cần tăng node/profile thay vì heap?

Cân nhắc tăng profile hoặc scale-out khi:

- Request rate thường xuyên vượt profile;
- CPU/thread pool hoặc I/O saturation dù heap ổn;
- Nhiều consumer song song và queue tăng;
- HA deployment cần thêm node theo reference architecture;
- Database/storage đã được tối ưu và vẫn là bottleneck;
- Một node cần phục vụ workload khác trust/availability domain.

Không nhân bản node chỉ để che memory leak; trước tiên xác định root cause.

## 10. Quan sát JVM sau khi chỉnh

### 10.1. Baseline trước thay đổi

Ghi ít nhất:

| Chỉ số | Vì sao cần |
| --- | --- |
| Heap used/committed/max | Xác định heap pressure |
| Direct memory | Phát hiện off-heap pressure |
| Process RSS/cgroup memory | So với Xmx và container limit |
| GC count/time/pause | Đánh giá collector và pause |
| CPU/process throttling | Phân biệt GC/CPU contention |
| Thread count | Nhận diện concurrency/thread growth |
| Request latency/error | Xác định tác động người dùng |
| Upload/download throughput | Đo workload repository thực tế |
| Disk I/O latency/queue | Phát hiện storage bottleneck |
| Database latency/connections | Phát hiện DB bottleneck |

### 10.2. GC logs và diagnostics

Các cờ JVM logging thay đổi theo Java version. Ưu tiên GC logging syntax được hỗ trợ bởi Java runtime thực tế và tài liệu Sonatype. Không dùng flags Java 8 cũ cho Java 21 nếu chưa xác minh.

Khi cần heap dump/thread dump:

- Xác định output path và free disk trước;
- Bảo vệ dump vì có thể chứa repository metadata, credentials hoặc thông tin nhạy cảm;
- Chụp trong maintenance/diagnostic window có kiểm soát;
- Không chụp nhiều heap dump lớn liên tiếp trên production;
- Xóa/retention theo policy sau khi phân tích.

### 10.3. So sánh trước/sau

Giữ workload và cửa sổ đo tương đương:

- Cùng client mix (Maven/npm/Docker);
- Cùng tỷ lệ cache hit/miss;
- Cùng kích thước artifact;
- Cùng concurrency và request rate;
- Cùng database/blob store/network;
- So p50/p95/p99, 5xx, throughput, GC pause và RSS.

Nếu chỉ thay heap nhưng benchmark khác tải, không thể kết luận cấu hình mới tốt hơn.

## 11. Tuning workflow an toàn

1. Ghi version/runtime/database/deployment topology.
2. Thu baseline trong giờ cao điểm và bình thường.
3. Xác định triệu chứng cụ thể: heap OOM, direct OOM, GC pause hay host OOM.
4. Đối chiếu Sonatype memory guidelines và profile sizing.
5. Chọn một thay đổi nhỏ (heap/direct hoặc runtime) có giả thuyết.
6. Backup cấu hình và chuẩn bị rollback.
7. Test ở staging với workload đại diện.
8. Triển khai theo maintenance window/rolling method được hỗ trợ.
9. Xác minh JVM args mới, startup, readiness và repository operations.
10. Theo dõi đủ chu kỳ cao điểm; so sánh baseline.
11. Giữ hoặc rollback dựa trên số liệu, không dựa cảm giác.
12. Cập nhật runbook và configuration-as-code.

Không thay nhiều JVM flags cùng lúc. Nếu hiệu năng xấu đi, thay từng biến giúp khoanh vùng nguyên nhân.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Nexus không start sau chỉnh | Sai đơn vị, typo, option không hỗ trợ hoặc heap/direct vượt memory | Đọc `jvm.log`/`nexus.log`, rollback vmoptions/env |
| Container OOMKilled | Heap + direct + native vượt cgroup limit | Kiểm tra cgroup/RSS; tính lại toàn memory budget |
| `OutOfMemoryError: Java heap space` | Heap thiếu, leak hoặc object retention | GC/heap analysis; tăng heap chỉ khi budget cho phép |
| `OutOfMemoryError: Direct buffer memory` | Direct memory limit hoặc workload buffer | Xem direct allocation/I/O; kiểm tra guidance trước khi tăng |
| GC pause kéo dài | Heap/GC/allocation pressure | GC logs, allocation rate, heap sizing, Java runtime |
| Heap thấp nhưng process RSS cao | Direct/native/thread/file mapping/page cache | OS/cgroup metrics, NMT nếu hỗ trợ |
| Thay vmoptions không có hiệu lực | Docker 3.78+ hoặc Windows service config khác | Kiểm tra nguồn config đúng deployment |
| Java version không tương thích | External JVM override hoặc bundle khác | Java compatibility matrix và process args |
| Chậm sau upgrade | Runtime/GC/database/storage/custom options thay đổi | So release notes, GC, DB và I/O baseline |
| Nexus chậm nhưng heap bình thường | Disk/network/DB/upstream/thread saturation | Phân tích các lớp ngoài JVM trước |
| License/custom cert mất sau upgrade | Bundled Java truststore thay đổi | Import lại CA theo hướng dẫn và test outbound |

### 12.1. Phân biệt heap OOM và container OOM

- `Java heap space`: JVM không cấp thêm object trên heap.
- `Direct buffer memory`: vùng direct memory không đáp ứng allocation.
- `OOMKilled`/exit 137: container runtime hoặc OS kết thúc process do memory pressure; không nhất thiết có Java stack trace.
- Host swap/major page faults: host thiếu memory dù JVM chưa throw OOM.

Kiểm tra exit reason, kernel/container event và memory cgroup; không chỉ đọc `nexus.log`.

## 13. Bài thực hành: điều chỉnh memory cho một Nexus node

### Điều kiện lab

- Nexus Repository self-hosted lab;
- Ghi được Nexus version và Java runtime;
- Host hoặc container RAM được kiểm soát;
- PostgreSQL hoặc H2 lab;
- Có Prometheus/JMX/OS metrics và log access;
- Có bản backup config và khả năng rollback.

Không thực hành thay JVM memory trên production trong bài này.

### Bước A — Khảo sát

1. Ghi version, Java, database, deployment type.
2. Xác định host RAM và cgroup limit.
3. Thu `-Xms`, `-Xmx`, `MaxDirectMemorySize` đang chạy.
4. Đo heap/direct/RSS/GC/CPU/storage/request latency.
5. Chạy workload resolve/download/upload có kích thước và concurrency xác định.

### Bước B — Tính ngân sách

Với lab PostgreSQL host 16 GiB, tham khảo cấu hình trong Memory Overview:

```text
-Xms8G
-Xmx8G
-XX:MaxDirectMemorySize=4G
```

Kiểm tra còn khoảng 4 GiB cho OS/native/buffers và các process khác. Nếu container limit thấp hơn host RAM hoặc database cùng host, tính lại; không dùng ví dụ trên nguyên xi.

### Bước C — Chỉnh đúng cơ chế

- Standard install: backup và chỉnh `bin/nexus.vmoptions`.
- Docker 3.78+: truyền `INSTALL4J_ADD_VM_PARAMS` trong deployment manifest.
- Kubernetes: chỉnh Helm values/env theo chart version.
- Windows service: theo hướng dẫn service configuration và xác nhận service nhận giá trị mới.

### Bước D — Restart và verify

1. Restart lab instance.
2. Kiểm tra startup log không có JVM option errors.
3. Xác minh process dùng giá trị Xms/Xmx/direct mới.
4. Kiểm tra health/readiness và UI.
5. Resolve dependency qua proxy/group.
6. Upload artifact test vào hosted.
7. Kiểm tra logs và metrics.

### Bước E — So sánh

| Chỉ số | Baseline | Sau tuning |
| --- | --- | --- |
| Heap max | Điền | Điền |
| Peak heap used | Điền | Điền |
| Peak direct/RSS | Điền | Điền |
| GC pause p95 | Điền | Điền |
| CPU | Điền | Điền |
| Download p95 | Điền | Điền |
| Upload throughput | Điền | Điền |
| 5xx/error rate | Điền | Điền |
| Container/host memory headroom | Điền | Điền |

### Bước F — Rollback

1. Nếu startup fail hoặc OOM, dừng rollout.
2. Khôi phục vmoptions/env manifest đã backup.
3. Restart theo service/container orchestration procedure.
4. Xác minh health, repository read/write và task scheduler.
5. Ghi nguyên nhân, log và chỉ số để thiết kế lần tuning kế tiếp.

**Tiêu chí đạt:** xác định đúng runtime và nguồn config; heap/direct nằm trong RAM budget; instance khởi động; artifact read/write hoạt động; metrics chứng minh không tăng GC pause/OOM và không làm giảm OS memory headroom.

## 14. Checklist production

- [ ] Nexus version/build và Java runtime đã xác minh.
- [ ] External JVM override được ghi nhận nếu có.
- [ ] Đúng nguồn cấu hình theo package/container/Windows service.
- [ ] `-Xms` bằng `-Xmx` theo hướng dẫn.
- [ ] Heap và direct memory cộng lại không vượt ngân sách.
- [ ] Ít nhất 1/3 host RAM được giữ cho OS/buffers theo guideline.
- [ ] Container memory limit được tính theo cgroup, không theo host RAM.
- [ ] GC flags phù hợp Java major version; không copy legacy Java 8 flags sang Java 21.
- [ ] Database topology và sizing được xem xét riêng.
- [ ] CPU, I/O, network, DB và file descriptors được kiểm tra trước khi tăng heap.
- [ ] Có baseline p95/p99, GC pause, RSS và throughput.
- [ ] Config backup, maintenance window và rollback đã sẵn sàng.
- [ ] Staging benchmark đạt trước production rollout.
- [ ] HA sizing áp dụng cho từng node.
- [ ] Custom JVM options được review sau mỗi Nexus upgrade.
- [ ] Heap dump/GC logs được bảo vệ và retention phù hợp.
- [ ] Có alert heap/direct/RSS/OOM/GC pause.

## 15. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype của đúng Nexus release/deployment:

1. [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, RAM budget và ví dụ sizing; trang được cập nhật 20/11/2026.
2. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `nexus.vmoptions`, memory arguments và container environment variable.
3. [Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java version, profile sizing, RAM, database và I/O considerations.
4. [Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): package/service/container setup.
5. [Run as a Service](https://help.sonatype.com/en/run-as-a-service.html): service runtime và Windows service behavior.
6. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): compare vmoptions và custom configuration khi upgrade.
7. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 và external Java runtime.
8. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-runtime-compatibility-matrix.html): Java support theo release.

## 16. Tổng kết

JVM tuning cho Nexus bắt đầu bằng version và topology, không bắt đầu bằng cách tăng `-Xmx`. Heap, direct memory, native memory, OS page cache và container limit cùng tiêu thụ tài nguyên; Sonatype khuyến nghị `-Xms` bằng `-Xmx`, giới hạn heap/direct trong khoảng RAM phù hợp và giữ ít nhất một phần ba RAM cho OS/buffers. Ví dụ 16 GiB PostgreSQL/H2 là heap 8 GiB và direct 4 GiB, nhưng chỉ dùng sau khi xác nhận budget thực tế.

Đường cấu hình cũng thay đổi: standard install dùng `nexus.vmoptions`, Docker từ 3.78 dùng `INSTALL4J_ADD_VM_PARAMS`, còn Nexus 3.87+ có bundled Java 21. Cờ GC legacy Java 8 không nên sao chép sang Java 21. Trước và sau mỗi thay đổi, đo heap/direct/RSS, GC pauses, latency, upload/download throughput và I/O; nếu kết quả không cải thiện hoặc memory headroom giảm, rollback và điều tra database/storage/network thay vì tiếp tục tăng heap.
