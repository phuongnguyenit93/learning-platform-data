# Chẩn đoán rò rỉ bộ nhớ, hết bộ nhớ và thu gom rác kéo dài

Một dịch vụ có thể bắt đầu chậm dần mà chưa có exception nào: độ trễ p99 tăng, throughput giảm, CPU đôi lúc vọt lên, bộ nhớ sử dụng cứ tăng và các bản ghi cuối cùng chỉ cho thấy ứng dụng bị khởi động lại. Nhóm vận hành có thể kết luận vội “memory leak”, tăng memory limit và chờ; ít giờ sau hiện tượng lặp lại. Trong trường hợp khác, heap không tăng liên tục, nhưng ứng dụng phải xử lý một lượng đối tượng rất lớn trong thời gian ngắn, dẫn tới **garbage collection (GC) kéo dài**, timeout và health probe thất bại. Cũng có lúc process bị **OOMKilled** do giới hạn container dù biểu đồ heap của ngôn ngữ vẫn còn khoảng trống.

**Rò rỉ bộ nhớ, hết bộ nhớ (out-of-memory – OOM) và GC pause là các hiện tượng có liên quan nhưng không đồng nghĩa.** Việc chẩn đoán đúng đòi hỏi xem bộ nhớ ở đúng tầng, kết hợp thời gian, tải, phiên bản, log của hệ điều hành/runtime và tác động thực tế tới người dùng. Mục tiêu của Incident Command là giảm ảnh hưởng dịch vụ mà không biến một thao tác cứu hộ như restart, đổi limit hay rollback thành nguồn sự cố thứ cấp.

Bài thuộc chương **Sự cố ứng dụng**, module **DEVOPS_INCIDENT_MANAGEMENT**, nơi học cách phát hiện sự cố, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài tập trung vào **chẩn đoán rò rỉ bộ nhớ, OOM và thời gian thu gom rác kéo dài** trong các ứng dụng chạy trên container, Kubernetes hoặc host; ví dụ sử dụng JVM, Go, Node.js, Python và .NET. Lệnh, ngưỡng và dữ liệu tình huống là minh họa: phải đối chiếu quyền truy cập, phiên bản runtime, giới hạn tài nguyên, cách giám sát và chính sách production của tổ chức.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt bộ nhớ **heap, native/off-heap, RSS, virtual memory, page cache, cgroup usage và node memory**; giải thích vì sao các biểu đồ có thể không trùng nhau.
2. Nhận diện **memory leak thật**, tăng bộ nhớ do tải hợp lệ, retained objects, cache quá lớn, OOM ứng dụng, container OOMKilled và node pressure.
3. Diễn giải quan hệ giữa **allocation rate, heap occupancy sau GC, GC frequency/pause, CPU, latency, throughput và restart**.
4. Thu thập dữ kiện qua metric, log, sự kiện Kubernetes, runtime telemetry và profiling có kiểm soát; lưu ý bảo mật của heap dump.
5. Lập giả thuyết và chọn phép kiểm tra phân biệt nguyên nhân, không kết luận từ một biểu đồ hoặc một mã thoát.
6. Điều phối mitigation với **owner, blast radius, quyền phê duyệt, điều kiện dừng và tiêu chí recovery**, tránh gây thêm OOM hoặc mất dữ liệu.
7. Kiểm chứng phục hồi trên process, container, SLO và nghiệp vụ; bàn giao điều chưa giải quyết và viết postmortem không đổ lỗi.

## 1. Tư duy theo nhiều tầng bộ nhớ

Một tiến trình ứng dụng tồn tại trong hệ điều hành, container và runtime ngôn ngữ. Mỗi tầng đo một thứ khác nhau. Khi nghe “bộ nhớ ứng dụng đang 90%”, cần hỏi **90% của cái gì và tại thời điểm nào?**

| Thành phần | Diễn giải | Vì sao quan trọng khi điều tra |
| --- | --- | --- |
| **Virtual address space / VIRT** | Không gian địa chỉ mà process đã ánh xạ hoặc dành trước; không nhất thiết nằm trong RAM. | VIRT lớn không tự chứng minh dùng RAM lớn hoặc leak. |
| **RSS (resident set size)** | Các trang bộ nhớ của tiến trình hiện đang cư trú trong RAM; cách tính shared pages tùy công cụ. | Gần nhu cầu bộ nhớ thực của process hơn VIRT, nhưng không đồng nghĩa heap sống. |
| **Managed heap** | Vùng cấp phát đối tượng do GC quản lý ở JVM/V8/Go/.NET và một số runtime khác. | Đo occupancy, allocation và retained objects để hiểu GC/leak. |
| **Native/off-heap** | Direct buffers, malloc, JNI, native libraries, thread stacks, JIT/code cache, metadata và runtime structures. | RSS/cgroup tăng dù managed heap ổn định. |
| **Page cache / file-backed memory** | Bộ nhớ dùng cache file/page; có phần được thu hồi khi hệ thống cần tùy điều kiện. | Container usage và node used memory có thể tăng dù app heap không leak. |
| **Cgroup memory usage/limit** | Bộ nhớ được tính cho nhóm tài nguyên container/cgroup theo cơ chế kernel. | Có thể gây OOM kill dù heap metric chưa chạm giới hạn riêng của runtime. |
| **Node memory available/pressure** | Dung lượng và áp lực của toàn host, gồm các workload khác và kernel. | Có thể dẫn đến eviction, OOM hoặc suy giảm toàn node. |
| **Swap / reclaim / pressure stall** | Cơ chế thu hồi/tráo trang và thời gian tác vụ bị chặn vì áp lực. | Có thể làm p99 và probe tệ đi trước khi process chết. |

### Những bất đẳng thức không nên mặc định

- **Heap used không bằng RSS.** RSS còn có stacks, direct/native allocations, shared memory, runtime metadata và những trang heap đã commit nhưng chưa trả cho OS.
- **RSS không bằng memory usage của cgroup.** Accounting có thể gồm page cache và các thành phần khác, phụ thuộc hệ thống.
- **Memory request không phải hard limit.** Trong Kubernetes, request thường phục vụ scheduling/QoS, còn limit khi được cấu hình có thể là ngưỡng ràng buộc sử dụng.
- **Heap max không phải giới hạn toàn process.** Ví dụ JVM có thể dùng heap tối đa trong giới hạn riêng nhưng direct buffer, native thread stack và JIT còn tiêu thụ thêm bộ nhớ.
- **CPU cao không tự đồng nghĩa GC.** Cần GC telemetry hoặc profiler xác minh CPU được dùng cho GC, ứng dụng, system calls hay retries.

### Ví dụ hai biểu đồ có thể cùng đúng

Một JVM có **heap used sau GC khoảng 450 MiB**, nhưng process RSS là 1,1 GiB. Điều này có thể liên quan direct buffers, native allocations, metadata, thread stacks hoặc các trang heap đã commit. Không nên kết luận “heap metric sai” hoặc “đã có leak” khi chưa xem native/cgroup/container memory và xu hướng theo thời gian.

## 2. Phân biệt hiện tượng: leak, load, OOM, GC và restart

| Hiện tượng | Mẫu quan sát thường gặp | Điều chưa thể kết luận |
| --- | --- | --- |
| **Memory leak trong managed heap** | Số đối tượng còn được tham chiếu và baseline sau GC tăng dần trong cùng điều kiện tải. | Chưa biết object path nào giữ reference. |
| **Leak native/off-heap** | RSS/cgroup usage tăng, managed heap used ổn hoặc tăng ít. | Chưa biết thư viện/cơ chế malloc/threads/mapping liên quan. |
| **Tăng hợp lệ theo tải** | Heap/cache tăng khi nhiều user hoặc traffic; có thể ổn định khi workload đạt mức cân bằng. | Không thể gọi leak chỉ vì slope dương trong lúc tải tăng. |
| **Cache không giới hạn hợp lý** | Số entry/retained bytes tăng theo key/tenant, tỷ lệ hit không đủ lợi ích. | Có thể là chính sách lưu giữ sai, không nhất thiết “quên free”. |
| **Transient memory spike** | Đỉnh nhanh khi startup, batch, parse/decompress hoặc xử lý payload lớn. | Không phải leak nếu bộ nhớ trở lại sau công việc. |
| **OOM do runtime** | Runtime báo hết heap/không cấp phát được; có thể throw error hoặc terminate. | Không tự chứng minh cgroup OOMKilled. |
| **Container OOMKilled** | Container Last State reason=OOMKilled, có thể đi kèm exit code 137. | Chưa phân biệt leak, limit thấp, spike hay node pressure. |
| **GC pause kéo dài** | GC duration tăng, request latency p99 nhảy, throughput tụt trong những giai đoạn GC. | Chưa chắc là memory leak; có thể do allocation rate hoặc áp lực CPU. |
| **GC thrashing** | GC xảy ra liên tục, tốn nhiều CPU, nhưng lượng bộ nhớ giải phóng ít. | Cần xem live set, memory limit và pattern allocation. |
| **Restart do probe** | Events liveness failure/Killing, sau đó tiến trình restart. | Không nhất thiết đã OOM; GC pause có thể làm probe timeout. |

**Memory leak** thường có nghĩa tài nguyên bộ nhớ **không còn cần thiết nhưng vẫn bị giữ lại** hoặc không được thu hồi theo vòng đời dự kiến. Một cache được thiết kế giữ dữ liệu rất lâu có thể làm cạn bộ nhớ dù không có lỗi con trỏ; vấn đề vẫn là **vòng đời và giới hạn lưu giữ**.

### Dấu hiệu giúp phân biệt leak với tăng tải

- Với workload tương đương, **baseline sau GC** của heap có tiếp tục tăng qua nhiều chu kỳ không?
- Sau khi traffic giảm, lượng object sống hoặc cache có quay về vùng ổn định không?
- Xu hướng tăng xuất hiện **chỉ sau release/config change** hay xảy ra cả trước đó?
- Số đối tượng, key, tenant, connection, goroutine/thread, file mapping có tăng cùng RSS không?
- Spike có gắn với batch/input đặc biệt và hạ xuống sau khi batch kết thúc không?
- Tài nguyên bị giữ có lý do hợp lệ, TTL hoặc capacity limit không?

Một mẫu đồ thị “răng cưa” của heap có thể bình thường: allocation tăng, GC giảm. Điều đáng nghi hơn là **đáy răng cưa sau GC cứ tăng trong cùng điều kiện**, hoặc pause/throughput xấu dù dung lượng được giải phóng ít.

## 3. Cơ chế GC và vì sao pause có thể kéo dài

**Garbage collector** quản lý vùng đối tượng không còn reachable theo thiết kế runtime. Tùy ngôn ngữ, thuật toán có thể dùng tracing, generational collection, concurrent marking, copying/compaction hoặc kết hợp nhiều cách. **Không phải runtime nào cũng có cùng kiểu Stop-The-World (STW), tên generation hoặc chỉ số GC.**

### Khái niệm thiết yếu

- **Allocation rate:** số byte/đối tượng được tạo mỗi đơn vị thời gian.
- **Live set:** các đối tượng vẫn còn reachable tại một thời điểm; muốn biết có leak phải xét chúng còn cần thiết hay không.
- **Heap occupancy:** lượng heap đang dùng, cần phân biệt heap reserved/committed/used.
- **GC frequency:** số lần/chu kỳ thu gom trong một khoảng.
- **Pause duration:** thời gian ứng dụng bị dừng hoặc hạn chế tiến trình đáng kể ở các pha GC.
- **GC CPU overhead:** phần tài nguyên tính toán dành cho GC, có thể gây giảm throughput.
- **Promotion/tenuring:** một số runtime chuyển đối tượng sống lâu sang vùng/generation khác.
- **Fragmentation:** bộ nhớ phân mảnh, đặc biệt với vùng native hoặc large objects, có thể gây khó cấp phát dù số byte trống chưa bằng 0.

### Những cơ chế tạo pause hoặc tăng độ trễ

1. **Live set lớn:** nhiều đối tượng vẫn có tham chiếu nên GC phải quét/đánh dấu nhiều.
2. **Allocation rate quá cao:** GC kích hoạt thường xuyên, cạnh tranh CPU với request.
3. **Thiếu headroom:** GC cố thu hồi nhưng lượng sống còn quá lớn so với giới hạn.
4. **Large objects và fragmentation:** cần vùng cấp phát lớn, có thể đòi công việc đặc biệt.
5. **CPU throttle/node pressure:** các pha GC hoặc ứng dụng kéo dài theo thời gian thực vì thiếu CPU.
6. **Runtime tuning không phù hợp:** heap sizing, collector choice, concurrent workers hoặc latency goals không phù hợp workload.
7. **Safepoint, lock, I/O hay scheduling:** có thể gây độ trễ trông giống GC; phải có telemetry xác nhận nguyên nhân.

**GC pause kéo dài không tự chứng minh leak.** Chẳng hạn một batch lớn tạo nhiều đối tượng tạm có thể gây GC CPU cao; sau batch, live set vẫn về baseline. Ngược lại, một leak có thể tồn tại lâu trước khi GC pause hoặc OOM xuất hiện.

## 4. Liên hệ GC, OOM, độ trễ và restart

~~~mermaid
flowchart TD
    A["Lưu lượng, payload hoặc thay đổi release"] --> B["Allocation và retained objects tăng"]
    B --> C{"Bộ nhớ đang tăng do gì?"}
    C -- "Objects sống lâu / leak" --> D["Post-GC live set tăng"]
    C -- "Tăng tạm thời hợp lệ" --> E["Allocation rate / peak tăng"]
    C -- "Native/off-heap" --> F["RSS/cgroup tăng, managed heap có thể ổn"]
    D --> G["GC frequency, overhead hoặc pause có thể tăng"]
    E --> G
    F --> H["Chạm giới hạn cgroup/node hoặc native allocation fail"]
    G --> I{"Có đủ headroom và CPU?"}
    I -- "Không" --> J["Độ trễ cao, timeout, GC thrash hoặc runtime OOM"]
    I -- "Có" --> K["Có thể ổn định sau giai đoạn tải"]
    J --> H
    H --> L["OOMKilled / process exit / restart loop"]
    J --> M["Liveness probe có thể thất bại do ứng dụng không đáp kịp"]
    M --> L
    L --> N["Ready capacity giảm; replica khỏe và dependency chịu tải thêm"]
    N --> B
~~~

Sơ đồ mô tả **các chuỗi khả dĩ**, không phải một chuỗi tất yếu. Cần xác minh mối liên hệ bằng timestamp. Ví dụ liveness probe thất bại có thể do network, event loop blocked hoặc CPU throttling, không nhất thiết do GC.

### Điểm nguy hiểm: vòng phản hồi dương

Khi một replica OOM hoặc pause dài, traffic dồn sang replica khác. Replica còn sống phải cấp phát nhiều hơn, kích hoạt GC hoặc OOM tiếp; autoscaling không tính đến dependency có thể thêm tải DB/cache. Muốn giảm tác động phải xem **toàn hệ thống**, không chỉ tăng memory cho một pod.

## 5. Triage theo ảnh hưởng, không theo dung lượng bộ nhớ tuyệt đối

Trong những phút đầu, IC cần hỏi **dịch vụ nào, người dùng nào, bao nhiêu replica, khả năng tiếp tục phục vụ và nguy cơ dữ liệu nào đang bị ảnh hưởng**.

| Tình huống | Hệ quả có thể | Điều cần ưu tiên |
| --- | --- | --- |
| Heap cao ổn định, latency và error vẫn trong SLO. | Có thể là cache/live set hợp lệ, chưa có incident tác động. | Xem headroom và xu hướng, thiết lập theo dõi. |
| RSS tăng liên tục trên một version mới, memory gần limit. | Nguy cơ OOM sắp xảy ra. | Thu dữ kiện trước khi process chết, đánh giá mitigation canary. |
| GC pause p99 dài, health probe timeout, 5xx tăng. | Người dùng chịu gián đoạn ngay cả khi không OOM. | Xác minh GC vs CPU/lock, bảo vệ capacity và giảm tải trong quyền. |
| Nhiều pod OOMKilled, Ready replicas giảm mạnh. | Capacity sụt, traffic dồn và restart storm. | Kích hoạt Incident Command, phân nhánh điều tra và giảm blast radius. |
| Worker có bộ nhớ tăng và retry job. | Có thể xử lý lặp giao dịch hoặc backlog tăng. | Kiểm tra idempotency và trạng thái nghiệp vụ cùng Data Owner. |
| Node memory pressure ảnh hưởng nhiều service. | Blast radius vượt một ứng dụng. | Platform xử lý node/cgroup/eviction, IC điều phối liên dịch vụ. |

### Sáu câu hỏi thực hành

1. **Ảnh hưởng thật:** error rate, timeout, p95/p99, throughput, queue lag và người dùng bị lỗi?
2. **Phạm vi:** một pod, một node, một revision, một zone/region hay cả fleet?
3. **Mốc:** triệu chứng bắt đầu khi nào, có release/limit/traffic thay đổi không?
4. **Dấu hiệu runtime:** heap used, post-GC baseline, allocation rate, GC pauses/CPU, OOM logs?
5. **Dấu hiệu hệ điều hành:** RSS, cgroup usage/limit, node pressure, signal/termination reason?
6. **Rủi ro phụ:** dữ liệu, giao dịch đang xử lý, fan-out sang dependency, restart gây lặp tác dụng phụ?

Severity phải theo **ma trận SEV/SLO của tổ chức**, không dựa vào duy nhất biểu đồ RAM 90%.

## 6. Vai trò Incident Command và cơ chế phối hợp

| Vai trò | Trách nhiệm trong sự cố memory/GC |
| --- | --- |
| **Incident Commander (IC)** | Xác nhận mức tác động/SEV, mục tiêu, phân vai, checkpoint, escalations, trạng thái và nhịp truyền thông. |
| **Technical Lead (TL)** | Tổng hợp bằng chứng từ app/runtime/platform, phân biệt giả thuyết, chọn phương án với guardrail và tiêu chí kiểm chứng. |
| **Runtime/Application SME** | Phân tích heap, allocation, GC, thread/goroutine, cache, phiên bản/commit và khả năng sửa/rollback. |
| **Platform/SRE Lead** | Cgroup limit, OOMKilled, node pressure, container stats, scheduling, autoscaler và capacity. |
| **Dependency/Data Owner** | DB/cache/queue, áp lực retry, tính nhất quán dữ liệu, idempotency và rủi ro nghiệp vụ. |
| **Operator** | Xác minh context/target, thực thi change trong quyền với approval và audit; báo kết quả. |
| **Communications Lead** | Tác động người dùng, điều đã xác minh, điều chưa biết và mốc cập nhật tiếp. |
| **Scribe/Timekeeper** | Timeline, decision log, workstream owner, evidence, blocker, approval và checkpoint. |

Trong đội nhỏ có thể kiêm vai **vận hành**, nhưng việc kiêm không tự trao quyền emergency change, quyền xử lý dữ liệu hoặc quyền công bố thông tin nhạy cảm. Khi có nguy cơ mất dữ liệu, gọi đúng DBA/Data/Risk Owner; khi nghi xâm nhập hay log nhạy cảm, cần Security/Privacy theo policy.

### Vòng điều phối đề xuất

- **IC:** “Tác động hiện tại là checkout p99 tăng, hai replica OOMKilled. Ưu tiên giữ giao dịch đúng, giảm lỗi.”
- **App TL:** “Post-GC live set của r42 tăng theo thời gian; cần phân biệt cache retention và native memory.”
- **Platform:** “Container memory usage chạm limit, node vẫn còn capacity; không thấy nhiều service cùng OOM.”
- **Data Owner:** “Worker restart có thể thử lại message; cần đối soát transaction trước khi tăng concurrency.”
- **IC:** “Giao owner từng nhánh; checkpoint kỹ thuật tiếp và lịch cập nhật khách hàng; chưa phê duyệt thay đổi cho tới khi đủ điều kiện.”

## 7. Thu bằng chứng theo thứ tự: triệu chứng → runtime → kernel → thay đổi

### Bước 1 — Snapshot tác động và bối cảnh

Ghi incident ID, service, vùng, revision/image digest, số Ready/desired replicas, error/latency, traffic, queue, thời điểm bắt đầu và các thay đổi gần đây. Hệ thống telemetry có thể dùng cửa sổ trung bình; phân biệt **thời điểm sự kiện** với **thời điểm mẫu được ghi**.

### Bước 2 — Chụp xu hướng bộ nhớ trước/sau GC

Ưu tiên tối thiểu:
- Managed heap used/committed/max và **mốc sau GC** nếu runtime có chỉ số.
- Resident/cgroup memory usage và limit; bộ nhớ dùng bởi node.
- Allocation rate, object count/size hoặc cache entries nếu sẵn.
- GC collection counts, pause duration, GC CPU time/overhead.
- Process restarts và termination reason; CPU utilization/throttling.
- Traffic và business metrics **trên cùng trục thời gian**.

### Bước 3 — Đọc logs, sự kiện và phần dễ mất

Thu previous logs trước khi pod bị thay thế, kernel/runtime OOM log theo quyền, GC logs đã cấu hình, thông điệp OutOfMemoryError/exception, events và change timeline. Không khởi động lại liên tiếp chỉ để “xem có tự khỏi không”.

### Bước 4 — Phân biệt managed và native memory

Nếu heap ổn nhưng RSS tăng, điều tra native/off-heap, direct buffers, threads, mmap, shared/file-backed accounting, connection buffers hoặc các thành phần runtime. Nếu heap post-GC tăng, kiểm tra retained objects/refs hoặc cache, nhưng vẫn cần phản chứng với xu hướng traffic và batch.

### Bước 5 — Ghi giả thuyết và phép kiểm tra

Mỗi giả thuyết có:
- **Quan sát hỗ trợ** và nguồn.
- **Giải thích thay thế** cần loại trừ.
- **Phép kiểm tra ít rủi ro** và người thực hiện.
- **Điểm ra quyết định** và mốc kế tiếp.
- **Nguy cơ nếu sai** và hạn chế với dữ liệu/người dùng.

Không biến một bảng memory thành lời kết luận “do developer viết code leak” khi thiếu dữ kiện.

## 8. Kubernetes: phân biệt OOMKilled, eviction và liveness restart

Những lệnh sau chỉ mang tính **quan sát read-only**, yêu cầu xác nhận context, quyền và đối tượng. Một số lệnh có thể không có dữ liệu khi metrics server hoặc logging bị thiếu.

### Xem workload, restart và node

~~~bash
# Chạy trên context và namespace được phép.
kubectl config current-context
kubectl get pods -n <namespace> -l app=<app-label> -o wide
kubectl get deployments -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
~~~

Ghi lại **State, Last State (Terminated), reason, exitCode, finishedAt, restartCount, pod conditions**. Một pod nhiều container cần xác định **container nào** bị kết thúc. So sánh replica khỏe/lỗi theo revision, node và zone.

### Đọc previous logs và events

~~~bash
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous --timestamps --tail=200
kubectl logs <pod-name> -n <namespace> -c <container-name> --timestamps --tail=200
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

**--previous** có thể trả lỗi vì không còn container instance trước hoặc log đã rotate. Khi đó dùng central logging/runtime telemetry đúng quyền. Events có thể bị giữ trong thời gian ngắn; ghi timestamp và nguồn.

### Xem tài nguyên khả dụng

~~~bash
kubectl top pod -n <namespace> --containers
kubectl top node
kubectl describe node <node-name>
kubectl get hpa -n <namespace>
~~~

Các phép đo kiểu top là **snapshot**, thường không bắt đỉnh memory ngay trước khi OOM. Phải đối chiếu biểu đồ lịch sử với giới hạn tài nguyên và node conditions.

### Cách diễn giải cần giữ ranh giới

| Dấu hiệu | Có thể gợi ý | Cần kiểm chứng |
| --- | --- | --- |
| **Last State reason=OOMKilled** | Container bị hệ thống kết thúc bởi OOM. | Cgroup/node metrics, memory limit, spike, leak, cùng thời điểm. |
| **Exit code 137** | Thường là SIGKILL theo convention 128+9. | Không tự là OOM; xem Last State và nguồn signal. |
| **Reason=Error, exit=1** | Process tự kết thúc do lỗi. | App logs, config, runtime OOM exception. |
| **Events: Killing do liveness** | Probe thất bại và kubelet restart. | GC pauses, CPU throttling, event loop, probe tuning. |
| **Evicted / memory pressure** | Có thể liên quan áp lực node hoặc chính sách eviction. | Node conditions/events, nhiều workload và QoS. |
| **Pod RestartCount tăng nhưng heap metric không có** | Process có thể chết trước khi exporter kịp ghi metric. | Previous logs, events, GC log/metrics trước lúc chết. |

**Exit 137 không tự chứng minh “memory leak”, và OOMKilled không tự chứng minh object nào bị giữ.** Việc tăng limit, thay request, đổi probe hoặc scale là change production phải đánh giá capacity và quyền.

## 9. Xây một “bản đồ thời gian” để tránh kết luận sai

Trong ứng cứu memory/GC, việc **so sánh trên cùng trục thời gian** thường mang lại nhiều giá trị hơn một ảnh chụp snapshot.

| Mốc (giả định, ICT) | Ứng dụng/runtime | Nền tảng | Người dùng |
| --- | --- | --- | --- |
| 13:40 | Release r42 bắt đầu phục vụ. | Replica Ready 4/4. | Checkout success bình thường. |
| 14:05 | Allocation rate và post-GC live set r42 tăng. | RSS vùng A tăng theo. | p99 bắt đầu lệch baseline. |
| 14:12 | GC pause p99 tăng; CPU GC chiếm nhiều hơn. | Cgroup usage tiến gần limit. | Timeout/5xx xuất hiện. |
| 14:16 | Một container OOMKilled. | Ready 3/4; traffic sang replica còn lại. | Error rate tăng thêm. |
| 14:19 | Restart pod, cache warmup lại. | Memory tăng nhanh trở lại. | Một phần request phục hồi, p99 vẫn cao. |
| 14:25 | TL phát hiện retained map tăng theo tenant. | Node chưa có pressure rộng. | Chưa thể kết luận dữ liệu nghiệp vụ đã ổn. |

Bảng này **chưa tự chứng minh** map là root cause. TL phải kiểm tra cache retention, phiên bản và workload; Platform đối chiếu native/cgroup; Product/Payments xác nhận luồng người dùng.

### Phân biệt quan sát và kết luận

- **Quan sát:** “Post-GC heap dùng tăng cùng cache entries trên r42.”
- **Giả thuyết:** “Cache thiếu giới hạn có thể giữ nhiều object.”
- **Phép kiểm tra:** “So sánh số entry/TTL và retained size giữa r41/r42 dưới tải tương đương.”
- **Quyết định:** “Cân nhắc tắt tính năng cache theo feature flag trong scope được phê duyệt.”
- **Kết quả:** “Sau mitigation, slope post-GC và p99 giảm qua một cửa sổ tải phù hợp.”
- **Root cause:** chỉ xác nhận khi có bằng chứng đủ mạnh từ phân tích kỹ thuật/hậu kiểm.

## 10. Những nguồn memory leak phổ biến trong ứng dụng

### 10.1. Cache hoặc map không có giới hạn

Một global map giữ dữ liệu theo request ID, user, tenant hoặc key; entry được thêm nhưng không hết hạn. GC vẫn chạy, nhưng đối tượng **còn tham chiếu** nên không thể thu hồi.

**Tín hiệu:** số key/entry và post-GC live set tăng; giữ reference từ map/cache singleton. **Kiểm soát:** bounded cache, TTL, eviction policy, ownership, kiểm thử với cardinality lớn.

### 10.2. Listener, callback và subscription không được hủy

Event listener, timer, observable subscription hoặc callback được đăng ký mỗi request nhưng không cleanup khi phiên kết thúc.

**Tín hiệu:** số listener/subscription tăng theo request; retaining path từ event emitter hoặc registry. **Kiểm soát:** unsubscribe/cleanup, lifecycle tests, instrumentation số registration.

### 10.3. Collection giữ request/session quá lâu

Session store, request context, in-memory queue, future/promise hoặc task registry không loại bỏ phần tử sau khi hoàn tất/lỗi.

**Tín hiệu:** completed tasks vẫn nằm trong collection; object count theo request ID tăng. **Kiểm soát:** explicit lifecycle, max queue length, timeout/cancel và kiểm thử trường hợp lỗi.

### 10.4. Buffer lớn, stream và native resource

DirectByteBuffer, Buffer, mmap, compression/crypto/native library, images hoặc HTTP body được giữ lâu hơn dự kiến. Có thể làm **RSS tăng mà managed heap không tăng tương ứng**.

**Kiểm soát:** streaming thay toàn bộ-buffer, giới hạn payload, close/dispose tài nguyên, kiểm tra native allocations và sở hữu của buffer.

### 10.5. Thread, goroutine, task hoặc connection bị giữ

Goroutine chờ trên channel không còn người nhận, thread pool/coroutine task không được hủy, connection/session giữ state.

**Tín hiệu:** số goroutines/threads/connections tăng, stack memory và RSS tăng. **Kiểm soát:** timeout, context cancellation, bounded pool, resource lifecycle.

### 10.6. Metadata, classloader, dynamic code và plugin

Môi trường JVM/.NET hoặc plugin architecture có thể giữ classloaders, assemblies, generated types, JIT artifacts hoặc metadata khi liên tục tải module mới.

**Tín hiệu:** non-heap/native usage tăng, số loaded classes/modules bất thường, restart mới giải phóng. **Kiểm soát:** vòng đời plugin, release references, instrumentation có quyền.

### 10.7. Hành vi trông giống leak nhưng khác

- Cache tăng tới giới hạn dự kiến rồi ổn định.
- Runtime giữ trang heap đã commit để tái sử dụng, RSS không giảm ngay sau GC.
- Allocator hoặc kernel chưa trả bộ nhớ về OS dù object đã free.
- Một batch chưa hoàn tất đang giữ object hợp lệ.
- Lượng khách hàng/tenant tăng thật khiến live set tăng cùng quy mô.
- Page cache được cgroup accounting nhưng có thể reclaim khi cần.

Những trường hợp này vẫn có thể gây OOM nếu sizing sai. Phân biệt **lỗi vòng đời object**, **chiến lược giữ cache** và **thiếu headroom** để chọn biện pháp đúng.

## 11. GC kéo dài: dấu hiệu và phép kiểm tra phân biệt

### Tín hiệu nên xem cùng nhau

| Tín hiệu | Cách đọc | Cạm bẫy |
| --- | --- | --- |
| **GC pause duration p95/p99/max** | Có đợt pause dài làm tail latency tăng không? | Chỉ nhìn average che mất outlier. |
| **GC frequency và GC CPU** | Collector đang chạy thường xuyên hoặc chiếm tài nguyên? | CPU cao có thể từ request hay logging khác. |
| **Heap used sau GC** | Live set có tăng qua chu kỳ tương đương không? | Nhiều runtime không đo chính xác “sau GC” qua exporter chung. |
| **Allocation rate** | Có burst object tạm làm GC liên tục? | Allocation cao nhưng live set thấp không tự là leak. |
| **Committed/max heap** | Đang gần giới hạn runtime hay còn headroom? | RSS/cgroup còn chi phí native. |
| **CPU throttling/PSI** | Có thiếu CPU/memory pressure làm mọi thứ chậm? | Thời gian GC có thể tăng vì thiếu CPU, không chỉ do heap. |
| **Request latency/queue** | GC pause có tương quan timeout/queue backlog không? | Correlation không loại trừ lock contention hoặc dependency. |
| **Safepoint/runtime events** | Tác vụ bị dừng do GC hay nguyên nhân runtime khác? | Cần runtime-specific data. |

### Ba dạng nên phân biệt

1. **Pause hiếm nhưng rất dài:** tác động p99, timeout, liveness; xem collector phases, heap size, large objects và CPU pressure.
2. **Pause ngắn nhưng dày đặc:** throughput giảm do allocation/GC overhead, có thể xem allocation rate, object churn và capacity.
3. **GC dày đặc nhưng thu hồi ít:** live set có thể quá lớn, cache/retention tăng hoặc heap sizing thiếu; cần phân tích retained objects thay vì chỉ tuning collector.

### Bằng chứng phủ định quan trọng

Nếu GC pause chart bình thường nhưng p99 tăng, điều tra **event-loop blocking, locks, thread pool starvation, I/O, network, CPU throttle** trước khi gán cho GC. Nếu GC pause tăng nhưng 5xx không tăng và headroom tốt, mức ưu tiên ứng cứu có thể khác trường hợp toàn dịch vụ không phản hồi.

## 12. JVM: chẩn đoán heap, GC và native memory

Các dịch vụ JVM có nhiều tầng: Java heap, metaspace, code cache, direct/native buffers, thread stacks, JIT/runtime, v.v. Một lỗi **java.lang.OutOfMemoryError** có thể xảy ra trong Java heap hoặc thành phần khác; một container **OOMKilled** có thể chấm dứt JVM trước khi JVM kịp ghi exception.

### Nguồn telemetry hữu ích

- Heap used/committed/max, generation/old occupancy theo GC collector đang dùng.
- GC logs về pause, cause, duration, heap before/after và concurrent phases.
- Allocation rate, object counts và class histogram nếu có công cụ phù hợp.
- Thread count, direct buffer memory, metaspace và native memory tracking nếu đã bật.
- RSS, cgroup limit, CPU throttle và pod termination events.
- Application SLO, request rate, payload và thay đổi phiên bản/JVM flags.

### Ví dụ quan sát trên JVM có quyền

~~~bash
# Ví dụ đối với JDK hỗ trợ; xác minh phiên bản JDK và PID.
jcmd <pid> VM.version
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jstat -gcutil <pid> 1000 5
~~~

Các lệnh JDK attach **không phải lúc nào cũng là read-only không tốn chi phí**: kết nối process, truy vấn runtime và quyền bảo mật có thể ảnh hưởng tài nguyên. Chỉ chạy trong quyền và khi TL đánh giá phù hợp. Phần mềm chạy với container tối giản có thể không có jcmd/jstat hoặc tắt attach.

### GC log và heap dump có rủi ro khác nhau

- **GC log:** hữu ích xác định frequency, pauses, before/after heap, allocation pressure; cần cấu hình theo phiên bản JDK và kiểm soát nội dung.
- **Class histogram/heap dump:** có thể làm dừng ứng dụng, sử dụng CPU/đĩa/bộ nhớ và tạo file chứa secrets, PII, nội dung request, token. Thu dump production chỉ khi **có quyền, storage bảo mật, headroom đủ và kế hoạch xử lý/xóa**.
- **Native Memory Tracking:** có thể hữu ích khi RSS tăng ngoài heap, nhưng việc bật và chi phí phụ thuộc cấu hình/phiên bản; không tự bật trong sự cố ngoài quy trình.

### Một kết luận chưa đủ

“JVM Xmx là 768 MiB còn container limit là 1 GiB, nên không thể OOMKilled.”

Chưa đủ vì JVM dùng thêm **native/off-heap** và cgroup accounting có thể chứa thành phần khác. Phải đo tổng thể RSS/cgroup với tải thực, thread count, direct memory và memory pressure.

## 13. Go: heap profile, goroutine, GOGC và memory limit

Go dùng GC concurrent và có runtime metrics; chi phí process ngoài heap object vẫn tồn tại. Dịch vụ Go có thể tăng bộ nhớ do giữ slice/map, buffer, goroutine sống lâu hoặc native allocations qua cgo.

### Các nguồn kiểm tra

- Heap in-use/retained objects và allocation rate từ runtime telemetry.
- Goroutine count và trạng thái block.
- GC cycles, pause/CPU fraction, heap goal hoặc memory limit của runtime.
- RSS/cgroup usage, peak tải và request/queue behavior.
- Heap/block/goroutine profiles qua hệ thống profiling **được bảo vệ truy cập**.

### Phân biệt memory allocation và retained memory

Một chương trình cấp phát rất nhiều đối tượng ngắn hạn có thể có **cumulative allocated bytes** tăng rất nhanh, nhưng heap còn dùng sau GC không tăng tương ứng. Đây có thể là allocation churn gây GC overhead chứ không phải leak.

### Lưu ý GOMEMLIMIT và GOGC

Các cấu hình như **GOMEMLIMIT** và **GOGC** (trong những phiên bản Go hỗ trợ) tác động mục tiêu bộ nhớ hoặc chiến lược GC. Chúng **không tự chữa leak**, không bảo đảm RSS luôn dưới cgroup limit và không thay thế đo native/cgo, stacks hoặc page cache. Thay đổi khi incident cần đánh giá hiệu ứng CPU/latency, quy trình change và cửa sổ kiểm chứng.

### Profiling trong production

Heap profile hoặc goroutine profile có thể giúp xác định nơi tạo/giữ bộ nhớ; nhưng bật endpoint profiling không bảo vệ có thể **lộ thông tin nội bộ**. Dùng công cụ đã chuẩn hóa, giới hạn quyền truy cập và thời gian, xác minh chi phí thu thập trên hệ thống đang áp lực. Không mở cổng profiling công khai chỉ vì cần khẩn cấp.

## 14. Node.js/V8: heap, external và event-loop latency

Node.js thường sử dụng V8 heap cho JavaScript objects, nhưng process còn dùng **external memory** như ArrayBuffer/Buffer, native modules, libuv và các thành phần khác. V8 heap ổn định không chứng minh RSS ổn định.

### Metrics hữu ích khi đã có instrumentation

- Heap used/total và heap limit theo V8/runtime.
- Process RSS và external/array-buffer memory.
- GC frequency/duration và event-loop delay.
- Active handles/listeners/connections, cache entries và request concurrency.
- Error rate, p99 latency, payload size và version/flag.

### Mẫu leak thường gặp

- Global Map hoặc cache theo user/session không có TTL/eviction.
- EventEmitter listeners không được remove khi request kết thúc.
- Closure giữ reference tới object/request payload lớn.
- Buffer được giữ trong queue hoặc registry lâu hơn vòng đời cần thiết.
- Promise/task registry không xóa entry khi hoàn thành hoặc lỗi.

### Cẩn trọng với heap limit

Tăng **max-old-space-size** có thể kéo dài thời gian trước OOM nếu live set tăng vô hạn; đồng thời RSS vẫn có external/native overhead và cgroup limit. Cần đo heap vs external và headroom trước khi chọn tuning.

**Event-loop blocked không đồng nghĩa GC pause.** Cần phân biệt GC events với synchronous CPU-heavy work, JSON parsing, regex pathological cases, I/O và scheduler. Nếu p99 tăng mà GC pause thấp, điều tra event-loop delay và phần code blocking.

## 15. Python và .NET: đừng suy mô hình GC của JVM

### Python

Trong triển khai CPython phổ biến, quản lý bộ nhớ kết hợp **reference counting** với GC phát hiện một số vòng tham chiếu; allocator có thể giữ arenas/pools để tái sử dụng. RSS không giảm sau khi xóa object chưa đủ chứng minh leak. C extension và native library có thể cấp phát ngoài phạm vi các object mà tracemalloc theo dõi.

Nguồn hữu ích:
- Process RSS/USS nếu có metrics và memory peak.
- Số worker/process, kích thước payload, cache, queue.
- Tracemalloc snapshots **nếu được cấu hình/bật có kiểm soát**, so sánh allocation sources.
- Object/reference cycles và C extension/native memory khi nghi ngờ.
- Worker restart, pod OOMKilled, latency/throughput và request types.

Thay đổi cách cấu hình GC hoặc ép gc.collect liên tục không thay thế điều tra retaining references và có thể tăng latency.

### .NET

Ở .NET, cần xem managed heap, Gen 0/1/2 collections, large object heap, allocation rate, GC pause/time và native/unmanaged memory; cách đặt tên metric tùy phiên bản/runtime. Công cụ counters/trace/dump có thể giúp nhưng cần quyền, overhead budget và kiểm soát dữ liệu nhạy cảm. Một OutOfMemoryException không nhất thiết tương đương container OOMKilled; muốn phân biệt phải đối chiếu process logs, cgroup/host telemetry và thời điểm kết thúc.

### Điểm chung qua các runtime

**Không dùng cùng một quy tắc “GC mỗi X giây” cho tất cả ngôn ngữ.** Quan sát chung cần giữ là allocation, retained/live memory, native/process memory, time spent in GC, tail latency, tài nguyên host và hành trình người dùng. Cách thu dữ kiện chi tiết phải theo runtime và phiên bản thực tế.

## 16. Bài toán xu hướng: từ biểu đồ tới giả thuyết có thể kiểm chứng

Một đồ thị memory đang tăng là tín hiệu khởi đầu. Để dự đoán nguy cơ, hãy so sánh **post-GC baseline dưới tải tương đương** và khoảng cách tới giới hạn có ý nghĩa với process/cgroup.

### Ví dụ số liệu giả định

| Thời điểm | RPS | Post-GC heap | Process RSS | GC pause p99 |
| --- | ---: | ---: | ---: | ---: |
| 10:00 | 400 | 350 MiB | 620 MiB | 18 ms |
| 10:20 | 405 | 430 MiB | 710 MiB | 35 ms |
| 10:40 | 395 | 510 MiB | 810 MiB | 90 ms |
| 11:00 | 410 | 590 MiB | 920 MiB | 260 ms |

**Diễn giải sơ bộ:** RPS gần như tương tự, đáy heap và RSS tăng, pause p99 xấu đi. Đó là tín hiệu đáng điều tra **retention hoặc growing live set**, nhưng vẫn phải xem tenant cardinality, cache warmup, batch, release và native allocations. Không lấy đường tăng tuyến tính ngắn để đảm bảo “chính xác X phút nữa OOM”, vì traffic, GC, reclaim và cgroup behavior có thể thay đổi đột ngột.

### Một phép kiểm tra giúp phân biệt

Giả sử cache entries tăng đồng thời với post-GC live set trên revision r42 nhưng không tăng trên r41 với traffic tương đương. TL kiểm tra TTL/eviction và retaining path, tạo giả thuyết cache không có giới hạn. Nếu tắt tính năng cache trong **phạm vi được duyệt** khiến slope ổn định qua đủ chu kỳ, đó là bằng chứng hỗ trợ mitigation; vẫn cần phân tích hậu kiểm để xác nhận cơ chế và sửa dài hạn.

## 17. Quy trình quyết định triage khi không đủ thời gian điều tra hết

~~~mermaid
flowchart TD
    A["Tác động: p99/5xx/queue/restart tăng"] --> B["IC xác định SEV, phạm vi, Ready capacity"]
    B --> C["Đối chiếu runtime heap/GC với RSS/cgroup/node"]
    C --> D{"Có OOMKilled hoặc runtime OOM?"}
    D -- "Có" --> E["Xác minh limit, peak, live set, native, pressure"]
    D -- "Không" --> F{"GC pause/overhead tăng?"}
    F -- "Có" --> G["Allocation churn, retained set, CPU throttle, safepoint"]
    F -- "Không" --> H["Điều tra lock, I/O, event loop, dependency khác"]
    E --> I["Tạo giả thuyết và phân loại rủi ro dữ liệu"]
    G --> I
    H --> I
    I --> J{"Có mitigation trong quyền và an toàn?"}
    J -- "Không" --> K["Thu chứng cứ, gọi SME/approver, bảo vệ hệ thống"]
    K --> I
    J -- "Có" --> L["Preflight + approval + target readback + guardrail"]
    L --> M["Canary/giới hạn thay đổi và đo trước–sau"]
    M --> N{"SLO, GC, memory, nghiệp vụ đạt?"}
    N -- "Chưa" --> I
    N -- "Có" --> O["Monitoring, Comms, owner hậu xử lý và postmortem"]
~~~

### Những điều không được bỏ qua dù đang khẩn cấp

- Không chạy heap dump nếu process có nguy cơ OOM và dump sẽ chiếm hết disk/CPU mà không có kế hoạch bảo vệ.
- Không coi heap tuning hay memory limit increase là biện pháp vô hại.
- Không tự thay đổi production khi approval hoặc quyền truy cập chưa rõ.
- Không restart đồng loạt stateful workers khi job có thể bị xử lý lặp.
- Không xem “container sống lại” là service recovery.

## 18. Chọn mitigation theo cơ chế và giới hạn an toàn

Biện pháp tốt nhất phụ thuộc **điều đã xác minh**, thời gian còn trước khi dịch vụ suy giảm nghiêm trọng, khả năng hoàn tác và quyền. Có thể phải chọn phương án giảm ảnh hưởng trước khi chứng minh root cause, nhưng cần nói rõ điều chưa biết.

| Quan sát/giả thuyết | Mitigation cần đánh giá | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Release mới làm post-GC live set tăng, bản cũ khỏe. | Cô lập cohort/version, dừng mở rộng rollout, cân nhắc rollback an toàn. | Schema/event backward compatibility, capacity bản cũ, approval. |
| Cache không giới hạn theo tenant. | Tắt feature hoặc đặt capacity/TTL đã thiết kế, giảm cohort. | Cache miss làm DB tải cao, cần giám sát dependency. |
| Burst payload/batch tạo peak. | Giới hạn batch/concurrency/payload, backpressure hoặc rate limiting. | Queue lag, thời gian xử lý, tác dụng phụ retry. |
| JVM heap cao và GC thrashing. | Giảm allocation pressure hoặc traffic; đánh giá tuning/heap sizing khi đủ dữ kiện. | Native headroom, node memory, tăng latency do tuning sai. |
| RSS tăng nhưng managed heap ổn. | Cô lập code path/native buffers hoặc connection source. | Heap-only action có thể không hiệu quả; profiler/native tool có chi phí. |
| Container memory limit quá thấp so với peak hợp lệ. | Đánh giá tăng limit/cải thiện scheduling/capacity. | Node pressure, evictions, QoS và chi phí cho workload khác. |
| Node memory pressure lan nhiều dịch vụ. | Điều phối Platform kiểm tra node, workload placement và resource contention. | Di chuyển workload có thể dồn tải sang zone khác. |
| GC pause làm liveness probe thất bại. | Kiểm tra pause/CPU; cân nhắc startup/liveness timing với thiết kế ứng dụng. | Nới probe quá mức che tiến trình bị treo. |
| Worker OOM khi xử lý message lớn. | Giới hạn inflight/batch, tạm giữ input quá lớn, phân loại dead-letter theo policy. | Retry/replay gây xử lý trùng và mất thứ tự; cần Data Owner. |
| Cần restart để phục hồi capacity tạm. | Thực hiện **rolling/controlled restart** trong quyền nếu an toàn. | Mất chứng cứ, cache warmup, startup storm, tải dồn, job side effects. |

### Vì sao restart không sửa leak?

Restart có thể giải phóng bộ nhớ của process cũ và tạm trả dịch vụ về baseline. Nếu **đối tượng vẫn tiếp tục bị giữ hoặc allocation pattern không đổi**, bộ nhớ lại tăng. Cần ghi restart là **mitigation tạm**, giữ ticket sửa nguyên nhân và theo dõi xu hướng ở chu kỳ tải tiếp theo.

### Vì sao tăng memory limit không vô hại?

- Với memory leak, tăng limit có thể chỉ kéo dài thời gian tới lần OOM tiếp theo.
- Với native memory tăng, tăng managed heap có thể làm phần headroom native **nhỏ hơn** nếu container limit giữ nguyên.
- Với cluster quá tải, tăng limit/request không đúng kế hoạch có thể tạo node pressure hoặc scheduling pending.
- Với GC, heap lớn hơn có thể thay đổi trade-off latency/CPU và chưa chắc làm pause ngắn hơn; cần đo theo collector/workload.
- Nếu ứng dụng là worker stateful, restart hàng loạt có thể gây replay trùng dữ liệu.

**Mỗi mitigation cần scope, owner, approval, guardrail, thời điểm và metric trước–sau.** Không có biện pháp phổ quát “tăng RAM rồi tính sau” cho mọi hệ thống.

## 19. Thu heap dump và profiling: bằng chứng hữu ích nhưng có chi phí

Heap dump, allocation profile, thread/goroutine dump và core dump có thể giúp xác định retaining paths, loại object hoặc native allocations. Trong production đang OOM, việc thu thập cần **đánh giá rủi ro nghiêm túc**.

### Rủi ro của việc thu dump

1. **Pause/CPU overhead:** công cụ có thể yêu cầu safepoint, duyệt heap hoặc gây tăng tải trên process vốn đang suy giảm.
2. **Memory spike:** thao tác profiling/dump có thể dùng thêm bộ nhớ và khiến container bị OOM.
3. **Dung lượng lưu trữ:** file có thể rất lớn, làm đầy ephemeral storage, gây lỗi node hoặc cản dịch vụ khác.
4. **Thông tin nhạy cảm:** heap/core dump có thể chứa token, key, dữ liệu thanh toán, nội dung HTTP request, PII hoặc secrets.
5. **Ảnh hưởng mạng:** chuyển dump có thể tạo traffic lớn và làm lộ thông tin nếu truyền sai kênh.
6. **Khả năng diễn giải:** snapshot đúng lúc peak có thể cho thấy nhiều object hợp lệ; một snapshot đơn lẻ không tự chứng minh leak.

### Checklist trước khi thu dump

- [ ] Có người có quyền và đủ chuyên môn phê duyệt/chịu trách nhiệm.
- [ ] Đã xác định mục tiêu chẩn đoán rõ, ví dụ “tìm retaining paths của cache theo tenant”.
- [ ] Có đủ RAM/CPU/disk/network headroom hoặc môi trường replica cô lập an toàn.
- [ ] Đã chọn mức chi phí thấp nhất đáp ứng mục tiêu, chẳng hạn metric/log/profile lấy mẫu thay vì full heap dump.
- [ ] Có vị trí lưu **hạn chế truy cập, mã hóa nếu policy yêu cầu, TTL/xóa và audit**.
- [ ] Không gửi file hoặc nội dung dump vào chat, issue hay kho có quyền rộng.
- [ ] Có guardrail để dừng/cancel thao tác thu thập theo hướng dẫn runtime.
- [ ] Có mốc đánh giá lại nếu dịch vụ suy giảm trong lúc thu dữ kiện.

### Chọn mức chi phí theo thứ tự phù hợp

**Metric và logs đã có** → **truy vấn telemetry read-only** → **sampled profiling hoặc heap statistics có kiểm soát** → **heap/core dump khi thực sự cần và được phê duyệt**. Không phải luôn cần đi tuần tự, nhưng nên ưu tiên bằng chứng ít xâm lấn nếu chất lượng đủ ra quyết định.

Nếu chưa có dump, có thể vẫn giảm tác động dựa trên version/feature correlation, cgroup memory và xu hướng GC, đồng thời thu dump ở canary/staging hoặc replica được cô lập khi đủ điều kiện.

## 20. Readback trước thay đổi bộ nhớ, GC hoặc capacity

Các thao tác như đổi memory limit, JVM heap flags, Go GC settings, Node heap limit, canary rollout, scale và restart đều có thể ảnh hưởng production. IC điều phối, TL đề xuất, approver xác nhận scope và Operator thực hiện trong quyền.

### Mẫu decision brief

~~~text
INCIDENT: INC-2026-074 | 14:28 ICT
Mục tiêu: giảm timeout checkout và tránh mất/ghi trùng giao dịch.
Tác động: p99 tăng 5x; 2/4 replica r42 đã OOMKilled; 5xx tăng.
Đã xác minh: post-GC heap r42 tăng qua các chu kỳ traffic tương đương;
             container memory chạm limit; r41 chưa có mẫu tăng tương tự.
Chưa rõ: leak tại cache hay native allocation; nguyên nhân gốc chưa xác nhận.
Lựa chọn A: giới hạn/tắt feature cache theo flag có scope hẹp.
Lựa chọn B: tăng memory limit; cần kiểm tra capacity và rủi ro node.
Lựa chọn C: rollback ứng dụng; cần kiểm tra schema/event compatibility.
Đề xuất TL: thử A với scope region-a, theo guardrail đã định.
Approver cần: emergency change approver; Data Owner nếu scope chạm dữ liệu.
Operator: E; preflight target/version/region/flag đã yêu cầu.
Guardrail: dừng mở rộng nếu error hoặc DB connection tăng;
           không replay queue; báo IC nếu có transaction bất thường.
Checkpoint: 14:40; xác minh p99/5xx, RSS, post-GC slope và business success.
Evidence: [dashboard] [GC metrics] [change ticket].
~~~

### Readback của Operator

~~~text
Operator E: Tôi sẽ thực thi CH-074 chỉ trên checkout-api region-a,
revision r42, flag cache-warmup. Không đổi region-b.
Approval áp dụng đúng phạm vi này; tôi đã xác nhận context và target.
Trước change: Ready 2/4, p99 cao, RSS r42 gần limit.
Sau change: đo Ready, 5xx, p99, RSS, GC pause và checkout success.
Nếu tín hiệu dữ liệu hoặc error xấu đi, tôi dừng mở rộng và báo TL/IC.
~~~

**Đã có approval không tự nghĩa an toàn mãi.** Nếu điều kiện preflight thay đổi hoặc target khác scope, phải đánh giá lại và xin phê duyệt theo policy. IC không thể thay quyền Data Owner/approver chỉ vì cần giảm MTTR.

## 21. Kiểm chứng recovery: không chỉ hết OOM

### Bốn lớp tiêu chí

| Lớp | Cần kiểm tra | Cạm bẫy |
| --- | --- | --- |
| **Tiến trình/runtime** | Không còn crash loop/OOM mới; GC pause/frequency/CPU trở về vùng chấp nhận; post-GC live set ổn qua tải phù hợp. | Heap giảm ngay sau restart không đủ chứng minh leak đã sửa. |
| **Container/cluster** | Ready replicas đạt nhu cầu, cgroup memory có headroom, node pressure giảm, autoscaler ổn. | Chỉ nhìn Running hoặc desired count. |
| **Service/SLO** | p95/p99, error rate, throughput, timeout, dependency load đạt baseline/SLO. | Trung bình tốt có thể che tail latency xấu. |
| **Nghiệp vụ** | Synthetic và luồng người dùng thật thành công; queue không tích thêm; transaction không mất/trùng; ticket tồn có owner. | API khỏe chưa chứng minh background workers và giao dịch cũ đúng. |

### Chọn cửa sổ theo cơ chế lỗi

- **Leak theo thời gian:** quan sát qua đủ chu kỳ traffic và thời gian trước đây bộ nhớ thường tăng; có thể cần giám sát dài hạn sau khi rời chế độ incident.
- **Peak theo batch:** chờ ít nhất một chu kỳ batch/cron có tải tương đương.
- **GC khi traffic peak:** xác minh tail latency ở đợt tải đại diện, không chỉ giờ thấp điểm.
- **Restart storm sau deploy:** quan sát cold start, cache warmup và steady-state.
- **Worker stateful:** xác minh idempotency, queue backlog, trạng thái dữ liệu và phần tồn.

Không có một mốc “ổn năm phút” áp dụng cho mọi dịch vụ. IC chọn trạng thái **monitoring/resolved** theo định nghĩa, bằng chứng và policy; nếu nguyên nhân chưa sửa triệt để, ghi rủi ro còn lại và owner theo dõi.

## 22. Tình huống xuyên suốt: JVM checkout suy giảm vì cache retention

*Tình huống giả định để luyện Incident Command; mọi giá trị, ngưỡng và hành động chỉ minh họa.*

### 22.1. Bối cảnh

Checkout API chạy trên JVM, bốn replica tại region-a. Lúc **13:40 ICT**, release r42 bật cache promotion theo tenant. Đến **14:12**, p99 checkout tăng từ 380 ms lên 2,1 giây; 5xx tăng. Hai pod restart, một pod Last State ghi OOMKilled, exit code 137. Hệ thống giám sát thấy container memory gần limit, GC pause tăng, nhưng node chưa báo memory pressure toàn diện.

IC A mở incident SEV-2 tạm thời theo policy giả định. App TL B, Platform C, Operator E, Payments Owner G, Comms F và Scribe H tham gia.

### 22.2. Phân công và quan sát

| Nhánh | Điều tra | Bằng chứng | Điều chưa rõ |
| --- | --- | --- | --- |
| **App/JVM** | GC log, heap metrics, cache entries và release diff. | Post-GC heap r42 tăng; cache entries tăng theo tenant. | Có thực sự thiếu eviction hay do warmup hợp lệ? |
| **Platform** | Cgroup limit, RSS, node pressure, termination events. | Một pod OOMKilled; RSS tăng; node còn headroom có giới hạn. | Bao nhiêu bộ nhớ native/off-heap? |
| **Payments/Support** | Transaction success, payment pending, ticket. | Checkout fail tăng; có giao dịch cần đối soát. | Retry khách có tạo trùng giao dịch không? |
| **Comms** | Ảnh hưởng người dùng và lịch thông báo. | Có bằng chứng về suy giảm checkout. | Chưa thể xác nhận root cause hoặc ETA. |

### 22.3. Timeline quyết định

| Giờ ICT | Sự kiện | Điều phối an toàn |
| --- | --- | --- |
| **14:15** | IC công bố tình trạng và mục tiêu bảo vệ checkout lẫn dữ liệu. | Có một IC, TL, owner, checkpoint và nguồn record. |
| **14:18** | TL thấy đáy heap sau GC tăng theo revision r42. | Ghi giả thuyết retention, không tuyên bố “leak đã chứng minh”. |
| **14:21** | Platform xác nhận OOMKilled ở cgroup, node chưa pressure rộng. | Chưa chọn scale/limit increase chỉ vì exit 137. |
| **14:24** | TL đề xuất giới hạn feature cache thay vì rollback ngay. | DBA cần xác minh rollback compatibility trước phương án khác. |
| **14:27** | Change approver duyệt tắt flag chỉ ở region-a. | Operator readback target và guardrail, không tác động vùng B. |
| **14:30** | Change được thực hiện, lượng cache entry ngừng tăng nhanh. | Theo dõi GC pauses, RSS, SLO và dependency load. |
| **14:38** | p99 giảm, Ready 4/4 nhưng backlog vẫn cần xử lý. | Monitoring có điều kiện; chưa khẳng định recovered toàn bộ. |
| **14:55** | Checkout synthetic và giao dịch mới đạt tiêu chí; tồn đọng có owner. | IC cân nhắc resolved theo policy, ghi follow-up leak analysis. |

### 22.4. Nhánh rủi ro: tắt cache làm DB quá tải

Cache bị tắt có thể làm **miss rate tăng và database chịu thêm truy vấn**. Vì vậy guardrail phải theo dõi connection pool, DB latency, transaction errors và queue, không chỉ memory giảm. Nếu DB saturation tăng, TL/IC đánh giá lại, không tiếp tục mở rộng cho tất cả vùng.

### 22.5. Hậu kiểm xác định nguyên nhân

Trong môi trường được phép, profiling cho thấy một map lưu cache theo tenant không có eviction khi tenant hết hoạt động. Object graph và kiểm thử tải xác nhận retained object count tăng theo tenant IDs. Đội sửa giới hạn cache, TTL và cleanup, thêm test cardinality, metric cache entries và canary guardrail. Đây là **kết luận giả định sau khi có đủ chứng cứ**, không phải giả định được phép công bố từ phút đầu.

## 23. Tình huống 2: RSS tăng nhưng JavaScript heap ổn định

Một dịch vụ Node.js xử lý hình ảnh có process RSS tăng liên tục. V8 heap used dao động quanh một vùng tương đối ổn, GC pause không tăng đáng kể. Node process cuối cùng bị container OOMKilled.

### Giả thuyết cần phân biệt

- Buffer/ArrayBuffer external hoặc native module giữ nội dung ảnh.
- Các tác vụ chuyển đổi ảnh chưa giải phóng buffer sau lỗi.
- Quá nhiều request đồng thời hoặc payload lớn tạo peak hợp lệ.
- Runtime/native allocator giữ bộ nhớ để tái sử dụng, không trả ngay cho OS.
- Cgroup usage gồm cache/nguồn khác hoặc giới hạn container thấp.

### Cách điều tra

1. So sánh **RSS, V8 heap, external/array-buffer, concurrency và kích thước ảnh** trên cùng trục thời gian.
2. So sánh revision lỗi và ổn định dưới workload tương đương.
3. Theo dõi active jobs, buffer lifecycle và số request bị hủy giữa chừng.
4. Nếu cần profile, sử dụng công cụ được phân quyền và giới hạn overhead.
5. Đánh giá mitigation giới hạn image size/concurrency hoặc cô lập code path trong quyền, kiểm tra queue/latency và các tác dụng phụ.

Không tăng max-old-space-size theo phản xạ khi **managed heap không phải thành phần tăng chính**.

## 24. Tình huống 3: GC pause làm liveness probe thất bại

Một dịch vụ JVM có heap lớn, traffic tăng bất thường; application latency p99 chạm ngưỡng timeout. Kubernetes events xuất hiện liveness probe failed rồi Killing. Previous logs không có OutOfMemoryError; GC logs ghi những pha pause dài gần thời điểm probe thất bại.

### Điều phải xác minh

- Pause GC có **trùng chính xác** các lần probe failure không?
- CPU throttling và thread pool saturation có làm probe chậm độc lập không?
- Liveness endpoint có phụ thuộc DB, lock hoặc cùng thread pool với request nặng không?
- Readiness có loại pod không sẵn sàng khỏi traffic trước khi bị kill không?
- Memory footprint và collection pressure có thay đổi sau release/payload không?

### Giải pháp cần đánh giá

Có thể giảm allocation pressure, giảm concurrency hoặc traffic, tối ưu cache/large-object handling; điều chỉnh probe timeout/threshold khi có bằng chứng và cơ chế kiểm chứng. **Không tắt liveness vô thời hạn** để che pause, vì sau đó một hung process thật có thể tiếp tục được tính là sống.

Đặc biệt, **probe failure là nguyên nhân trực tiếp khiến kubelet restart** trong tình huống này; nó không chứng minh container OOMKilled. Dùng event, exit reason và GC log để phân biệt.

## 25. Tình huống 4: Go worker giữ goroutine và queue tồn đọng

Một Go worker xử lý message nhanh hơn vào giờ thấp điểm, nhưng khi dependency chậm, số goroutine chờ tăng; các request context không được cancel và buffer công việc tiếp tục tích tụ. Process memory tăng, đôi lúc OOMKilled. Chỉ nhìn heap allocation cumulative có thể khiến đội hiểu nhầm đây là do lượng request hợp lệ.

### Phân tích cần làm

1. Đo **goroutine count**, queue depth, in-flight messages và thời gian chờ dependency.
2. Đối chiếu heap-in-use, allocation rate, RSS và cgroup limit; kiểm tra cgo/native memory nếu liên quan.
3. Xem khả năng cancel/timeout, giới hạn concurrency và trạng thái connection pool.
4. Đánh giá backpressure và worker limit; xác định tác động tới backlog và SLA.
5. Kiểm tra idempotency trước mọi replay/restart để tránh xử lý hai lần.

**Go GC không thể tự giải phóng đối tượng vẫn đang được goroutine/task giữ reference.** Nếu vòng đời công việc chưa kết thúc, chỉ chỉnh GOGC sẽ không loại bỏ nguyên nhân giữ bộ nhớ.

## 26. Truyền thông khi memory/GC chưa có root cause

Người dùng không cần toàn bộ thông tin heap/GC; họ cần **tác động, trạng thái, việc đang được thực hiện và mốc cập nhật tiếp**. Communications Lead phải phân biệt giả thuyết kỹ thuật với sự thật đã kiểm chứng.

### Mẫu cập nhật ban đầu

~~~text
[INC-074] 14:20 ICT — Đang điều tra
Chúng tôi ghi nhận một số yêu cầu checkout chậm hoặc thất bại ở vùng A.
Đội ứng cứu đang xác minh nguyên nhân và triển khai các bước giảm tác động
trong phạm vi an toàn. Hiện chưa có ETA khôi phục được xác minh.
Cập nhật tiếp theo: 14:35 ICT trên kênh chính thức.
~~~

### Sau mitigation nhưng đang theo dõi

~~~text
[INC-074] 14:40 ICT — Đang khôi phục
Một biện pháp giảm thiểu đã được triển khai có kiểm soát. Độ trễ và tỷ lệ
yêu cầu lỗi đang cải thiện; đội vẫn theo dõi tính ổn định của dịch vụ và
kiểm tra những giao dịch có thể bị ảnh hưởng trước đó.
Chúng tôi chưa xác nhận mọi giao dịch đã hoàn tất.
Cập nhật tiếp theo: 14:55 ICT.
~~~

### Bản ghi kỹ thuật cho bridge

~~~text
14:42 ICT | Tác động: checkout p99/5xx tại region-a đang cải thiện.
Đã xác minh: r42 có post-GC heap và RSS tăng trước mitigation.
Chưa xác minh: root cause chính xác, tác động native/off-heap còn lại.
Change: CH-074 tắt flag cache-warmup region-a; đang kiểm chứng.
Rủi ro: cache miss có thể tăng DB load; Payments đang đối soát backlog.
IC: A | TL: B | Operator: E | Comms: F
Checkpoint kỹ thuật: 14:50 ICT | Stakeholder update: 14:55 ICT.
~~~

Không công bố “memory leak đã sửa vĩnh viễn” nếu chỉ giảm slope sau một lần change, cũng không khẳng định “không mất dữ liệu” khi Payment/Data Owner chưa đối soát. **Lịch cập nhật không phải ETA recovery.**

## 27. Mẫu incident record và decision log

~~~yaml
# Thông tin giả định minh họa; không phải cấu hình production.
incident_id: "INC-2026-074"
service: "checkout-api"
chapter: "Sự cố ứng dụng"
symptoms:
  - "p99 tăng và 5xx tăng vùng A"
  - "Hai replica r42 đã OOMKilled"
severity: "SEV-2 tạm thời theo policy"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:15:00+07:00"
incident_commander: "A"
technical_lead: "B"
platform_lead: "C"
operator: "E"
communications_lead: "F"
payments_owner: "G"
observations:
  - "r42 post-GC heap baseline tăng trong cửa sổ traffic gần tương đương"
  - "cgroup memory tiến gần limit; node chưa pressure diện rộng"
  - "GC pause p99 tăng cùng latency"
hypotheses:
  - "cache promotion giữ entries quá lâu: đang kiểm chứng"
  - "native/off-heap memory tăng: chưa loại trừ"
unknowns:
  - "root cause"
  - "trạng thái cuối của giao dịch tồn"
active_work:
  - "B: xác minh cache keys/TTL và profile an toàn; checkpoint 14:50"
  - "C: đối chiếu cgroup/RSS/node pressure; checkpoint 14:50"
  - "G: đối soát transaction và backlog; checkpoint 15:00"
decision:
  id: "DEC-074"
  proposed_action: "Tắt feature cache-warmup chỉ region-a"
  rationale: "Giảm retained set khi chưa chọn rollback"
  approval_state: "PENDING"
  scope: "region-a, checkout-api r42"
  guardrails:
    - "Theo dõi DB connections và transaction errors"
    - "Không mở rộng sang region-b nếu thiếu decision mới"
next_technical_checkpoint: "2026-12-01T14:50:00+07:00"
next_stakeholder_update: "2026-12-01T14:55:00+07:00"
evidence_links:
  - "GC/dashboard [restricted link]"
  - "pod events/previous logs [restricted link]"
  - "change ticket [restricted link]"
~~~

Trạng thái **approval_state: PENDING** nghĩa là **chưa được thực thi một change yêu cầu phê duyệt**. Khi duyệt và thực hiện, thêm sự kiện với approver, thời gian, phạm vi, Operator và kết quả; không chỉnh lại lịch sử để tạo ấn tượng đã có approval trước đó.

### Timeline phân biệt loại thông tin

| Giờ ICT | Loại | Nội dung | Nguồn/owner |
| --- | --- | --- | --- |
| 14:12 | Quan sát | p99 và lỗi checkout tăng; một pod OOMKilled. | Dashboard, Platform. |
| 14:18 | Bằng chứng | Post-GC heap r42 tăng qua nhiều chu kỳ; GC pause cao. | Runtime metrics/App Lead. |
| 14:21 | Giả thuyết | Cache theo tenant có thể giữ objects. | App TL, cache metric. |
| 14:24 | Đề xuất | Giảm cache warmup trong một vùng. | TL, chờ duyệt. |
| 14:27 | Approval | Người được ủy quyền duyệt CH-074 đúng scope. | Change ticket. |
| 14:30 | Hành động | Operator thực hiện và lưu readback. | Change log. |
| 14:38 | Kết quả tạm | p99 giảm, memory slope ổn hơn; backlog còn. | Dashboard/Payments. |
| 14:55 | Kiểm chứng | Giao dịch mới đạt DoD; trường hợp tồn có owner. | TL/Payments/Support. |

## 28. Checklist điều tra và ứng cứu

### Phân loại triệu chứng

- [ ] Có một IC, TL và owner rõ cho runtime, platform, nghiệp vụ.
- [ ] Đã xác minh tác động user, Ready/desired, revision, node/zone, error/p99/queue.
- [ ] Đã phân biệt leak, tải hợp lệ, OOM, GC pause và probe restart.
- [ ] Đã ghi khoảng thời gian/timestamp, thay đổi gần đây và nguồn metric.
- [ ] Có phương án giữ capacity và bảo vệ dữ liệu trong quyền.

### Thu bằng chứng

- [ ] Có heap used/committed/max, **post-GC baseline** nếu runtime hỗ trợ.
- [ ] Có process RSS, cgroup memory usage/limit và node pressure.
- [ ] Có allocation rate, GC pause count/duration, CPU/GC overhead.
- [ ] Đã đọc Last State/termination reason, exit code, previous logs và events.
- [ ] Đã đối chiếu traffic, batch, request/tenant cardinality và version.
- [ ] Đã kiểm tra native/off-heap khi RSS tăng ngoài heap.
- [ ] Heap/core dump hoặc profile chỉ thu với headroom, quyền và lưu trữ bảo mật.
- [ ] Giả thuyết có phép kiểm tra phân biệt, phản chứng, owner và checkpoint.

### Mitigation và change

- [ ] Có mục tiêu người dùng, rủi ro dữ liệu, phương án, phạm vi và fallback.
- [ ] Đã xem capacity/node quota trước khi tăng memory hoặc replicas.
- [ ] Đã đánh giá compatibility nếu rollback version, schema hoặc message.
- [ ] Approver đúng quyền đã duyệt hoặc pre-approved runbook thực sự áp dụng.
- [ ] Operator readback cluster, namespace, deployment, version, region và guardrail.
- [ ] Không triển khai hai change xung đột mà thiếu kế hoạch đo tác động.
- [ ] Có checkpoint kỹ thuật, lịch cập nhật stakeholder và owner rõ.

### Recovery, handoff và postmortem

- [ ] GC pause/overhead, RSS/post-GC slope và OOM/restarts ổn qua tải phù hợp.
- [ ] Ready capacity, SLO latency/errors, throughput và dependency headroom đạt.
- [ ] Transaction success, queue lag, backlog và ticket nghiệp vụ đã kiểm tra.
- [ ] Những rủi ro chưa giải quyết có owner và mốc xem lại.
- [ ] IC cập nhật trạng thái theo policy, Comms không hứa ETA chưa xác minh.
- [ ] Handoff nêu change đang chạy, approval, giả thuyết và lịch thông tin.
- [ ] Postmortem action có owner, hạn và phép kiểm chứng.

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Coi memory cao là leak. | Tốn thời gian tối ưu sai hoặc restart vô ích. | So sánh post-GC baseline, tải, cache và retaining objects. |
| Coi exit 137 là leak chắc chắn. | Bỏ qua spike, kill khác hoặc node pressure. | Xem OOMKilled, cgroup/node, runtime logs. |
| Chỉ đo JVM/Node heap, bỏ RSS. | Bỏ sót native buffers, stack, mmap. | Đo heap + native/process + cgroup. |
| GC pause tăng là lỗi GC collector. | Tuning sai khi gốc là retained set/CPU throttle. | Kiểm tra allocation/live set, GC CPU, tải và safepoint. |
| Restart mọi pod khi OOM. | Mất chứng cứ, cold-start storm, mất Ready capacity. | Thu dữ kiện, rolling mitigation có scope và guardrail. |
| Tăng heap max gần bằng container limit. | Thiếu headroom native, bị OOMKilled tiếp. | Dự trù tổng process memory và node/cgroup. |
| Tăng replica dù DB/caches đang nghẽn. | Dồn connection/traffic sang dependency yếu. | Đánh giá capacity toàn tuyến, backpressure. |
| Thu full dump vào ổ đĩa node đang đầy. | Disk pressure/eviction, rò rỉ dữ liệu nhạy cảm. | Duyệt overhead, lưu trữ hạn chế, chọn profile ít xâm lấn. |
| Mở profiler port công khai để điều tra. | Lộ thông tin nội bộ/bí mật. | Dùng truy cập phân quyền và audit. |
| Tắt GC hoặc liveness để hết alert. | Ẩn lỗi, tăng rủi ro và độ trễ. | Tìm cơ chế, điều chỉnh có kiểm chứng. |
| Đóng incident khi RSS giảm sau restart. | Leak còn tồn, lần tải sau lặp lại. | Quan sát qua chu kỳ phù hợp, giữ follow-up owner. |
| Chỉ nhìn API mà không đo worker/transaction. | Data inconsistency hoặc backlog bị bỏ sót. | Business DoD và Data/Payments Owner. |
| Gắn lỗi cho người phát triển từ một biểu đồ. | Không sửa được quy trình/guardrail. | Hậu kiểm không đổ lỗi và bằng chứng đa tầng. |

## 30. Bài tập thực hành và gợi ý

### Bài tập A — Heap không tăng nhưng RSS tăng

Process Node.js có V8 heap used ổn, RSS tăng theo số request xử lý hình ảnh, rồi bị OOMKilled. Hãy nêu bốn nguồn dữ liệu cần so sánh và hai giả thuyết.

*Gợi ý:* External/ArrayBuffer memory, native module usage, image size, in-flight jobs, RSS/cgroup và heap; có thể do buffer giữ lâu, native leak, allocator retention hoặc peak concurrency. Đừng tăng V8 heap limit ngay.

### Bài tập B — OOMKilled hay OutOfMemoryError?

Một JVM có log OutOfMemoryError; container khác của cùng service ghi reason OOMKilled và exit 137. Có thể coi cùng một nguyên nhân và cùng một cơ chế không?

*Gợi ý:* Không. Runtime OOM có thể xảy ra khi Java heap hoặc vùng khác hết; container OOMKilled liên quan cgroup/kernel. So sánh JVM heap, native, RSS, cgroup limit, OOM events, time window và workload.

### Bài tập C — GC pause làm p99 tăng

JVM p99 tăng cùng GC pause, nhưng CPU throttling tăng đột ngột sau resource change. Hãy viết giả thuyết chính và phản chứng cần kiểm tra.

*Gợi ý:* GC có thể mất nhiều thời gian thực vì thiếu CPU, chứ không nhất thiết do leak. Xem heap after GC, allocation rate, throttling, request rate và collector logs; so sánh với revision cũ.

### Bài tập D — Tăng memory có phải luôn an toàn?

Một pod có memory limit 1 GiB, node gần hết capacity; TL đề xuất tăng lên 2 GiB, không đo native memory. IC nên yêu cầu những thông tin gì trước approval?

*Gợi ý:* RSS/cgroup peak, node headroom, replica count, request/limit và scheduling, nguyên nhân leak/spike, rủi ro eviction dịch vụ khác, scope canary, fallback, owner và checkpoint.

### Bài tập E — Heap dump trong production

App chỉ còn vài chục MiB headroom, ephemeral disk trên node gần đầy. Nhóm muốn thu full heap dump để tìm retaining path. Đâu là nguy cơ và phương án an toàn hơn?

*Gợi ý:* Dump có thể làm process OOM, chậm dịch vụ, đầy disk và lộ dữ liệu nhạy cảm. Cân nhắc runtime metrics, sampled profiling trong quyền, replica cô lập hoặc diễn tập lại trên staging; thu dump chỉ khi được duyệt và có tài nguyên/lưu trữ bảo mật.

### Bài tập F — Worker giữ goroutine

Go worker goroutines tăng theo thời gian dependency timeout; memory tăng, queue lag cao. Hãy phân biệt leak vs backlog hợp lệ, đồng thời nêu cách kiểm chứng nghiệp vụ.

*Gợi ý:* Goroutine profiles, context cancellation, queue depth/inflight, timeout, heap in-use, native memory, ACK/idempotency và replay. Cần giới hạn concurrency/backpressure có quyền, không restart tất cả workers.

### Bài tập G — Cache và rủi ro downstream

Tắt cache giúp heap giảm nhưng DB connection tăng. Hãy thiết kế guardrail và điểm dừng trong một thay đổi có scope giới hạn.

*Gợi ý:* Giám sát DB p95, connections, saturation, error rate, checkout success, cache miss, RSS/post-GC và queue; mở rộng chỉ khi được đánh giá và phê duyệt lại nếu scope/rủi ro đổi.

### Bài tập H — Game day 30 phút

Tổ chức vai IC, App/Runtime TL, Platform/SRE, DBA, Operator, Comms, Scribe và Payments Owner. Người hướng dẫn lần lượt đưa thông tin:

1. **Phút 0:** checkout p99 và timeout tăng, memory usage cao.
2. **Phút 4:** một pod OOMKilled/137, pod khác restart do liveness.
3. **Phút 7:** JVM heap sau GC tăng qua nhiều chu kỳ; RSS tăng nhanh hơn heap.
4. **Phút 10:** native buffer metric tăng, đồng thời traffic tăng 20%.
5. **Phút 13:** TL đề nghị heap dump; node gần đầy đĩa.
6. **Phút 16:** phương án tăng memory limit làm node không còn headroom.
7. **Phút 19:** cache feature được nghi giữ object, Change Approver vắng mặt.
8. **Phút 22:** Approver dự phòng duyệt mitigation giới hạn vùng A.
9. **Phút 25:** p99 tốt hơn nhưng DB connection và queue lag tăng.
10. **Phút 30:** IC phải chọn monitoring hay tiếp tục mitigation và lịch Comms.

Đánh giá nhóm:
- Có phân biệt memory leak, GC pause, cgroup OOM và liveness restart không?
- Thu bằng chứng ở đúng tầng, đúng thời điểm chưa?
- Heap dump có được kiểm tra overhead và bảo mật không?
- Có tìm approver đúng quyền, preflight và readback scope chưa?
- Đã theo dõi rủi ro downstream và nghiệp vụ sau mitigation chưa?
- Có tránh tuyên bố root cause/recovery trước khi đủ bằng chứng không?
- Có owner, giờ, guardrail và hành động hậu kiểm không?

## 31. Phòng ngừa tái diễn: kiểm thử, giới hạn và observability

### 31.1. Thiết kế bộ nhớ có vòng đời rõ

- Có TTL/eviction, capacity bounds và ownership cho cache/map/session/task registry.
- Cleanup listeners, subscriptions, buffers, native handles và connection sau khi request kết thúc hoặc lỗi.
- Dùng streaming cho payload lớn khi phù hợp, giới hạn concurrency và batch size.
- Có timeout/cancellation cho thread/goroutine/task, xử lý paths lỗi và shutdown.
- Kiểm thử idempotency cho worker, tránh memory/restart incident tạo giao dịch trùng.

### 31.2. Đưa khả năng đo vào ứng dụng

- Managed heap used/committed/max và runtime-specific post-GC occupancy.
- Allocation rate, GC pause histograms, collection count và CPU spent in GC.
- Process RSS, cgroup memory/limit, node pressure, CPU throttling.
- Cache entries/bytes, native buffers, goroutine/thread count, connection pool, pending tasks.
- SLO p95/p99, error, throughput, queue lag và business success.
- Tự động liên kết release/config/feature/limit thay đổi với timeline metric.

### 31.3. Kiểm thử trong pipeline và diễn tập

- Soak test đủ dài để lộ retention; load test theo traffic thực và cardinality tenant.
- Burst/batch test đo memory peak và GC pauses, không chỉ average latency.
- Tái hiện kill/restart/probe fail có kiểm soát và idempotency của worker.
- Canary rollout với rollback compatibility, alerts và guardrails memory/GC.
- Tabletop tình huống heap dump không đủ disk, approver vắng, native memory tăng ngoài heap.
- Xác nhận thông báo stakeholder và recovery DoD có tín hiệu nghiệp vụ.

### 31.4. Alert phải phản ánh tác động, không chỉ metric bộ nhớ cao

| Alert hoặc cảnh báo | Mục tiêu | Tránh |
| --- | --- | --- |
| Memory usage tiến gần limit theo xu hướng | Phát hiện headroom xấu trước OOM. | Chỉ báo một điểm 90% và gọi đó là leak. |
| OOMKilled/restart increase | Nhận biết capacity mất và lỗi vòng lặp. | Kết luận nguyên nhân từ exit code. |
| GC pause p99/overhead tăng | Phát hiện tail latency và mất throughput. | Bỏ qua traffic và CPU throttle. |
| Post-GC live set tăng với tải tương đương | Phát hiện nghi ngờ retention. | Kết luận chắc chắn leak khi chưa xem cache/batch. |
| RSS tăng ngoài managed heap | Cảnh báo native/off-heap/cgroup. | Chỉ tăng heap max. |
| SLO/error/queue/business anomalies | Tác động người dùng và dữ liệu. | Tuyên bố recovered khi pod chỉ Running. |

## 32. Postmortem không đổ lỗi: từ triệu chứng tới hệ thống phòng ngừa

Postmortem hiệu quả không hỏi “ai viết code ngốn RAM?” rồi dừng. Nó xem **tại sao bộ nhớ tăng không được phát hiện, vì sao OOM/GC tác động lan rộng, vì sao mitigation gặp trở ngại và kiểm soát nào có thể cải thiện**.

### Câu hỏi hậu kiểm

1. Cơ chế lỗi nào được chứng minh: leak managed, native, peak hợp lệ, GC, OOMKilled, probe restart hay node pressure?
2. Vì sao các metric hiện có không giúp phân biệt sớm? Có thiếu post-GC, RSS hoặc cgroup history không?
3. Release/feature/cấu hình nào làm thay đổi allocation, retention, cache hoặc memory limit?
4. Test/soak/load/canary đã bao phủ traffic peak, cardinality và warmup chưa?
5. Có ai chạy restart, heap dump, scale hoặc tuning làm mất chứng cứ hay tăng tác động không?
6. Approver và runbook có quy định scope, headroom, dữ liệu và điều kiện dừng rõ không?
7. GC tuning hoặc memory limits được đặt dựa trên dữ liệu thực hay giả định cũ?
8. Có thể áp dụng bounded cache, backpressure, retry limit, graceful shutdown và idempotency để giảm nguy cơ không?
9. Recovery có được xác minh bằng SLO và nghiệp vụ, hay chỉ bằng container Running?
10. Lời hẹn thông báo, handoff và việc tồn có owner nào bị bỏ sót không?

### Chuyển phát hiện thành action kiểm chứng được

| Phát hiện | Cải tiến | Phép kiểm chứng |
| --- | --- | --- |
| Leak cache chỉ xuất hiện khi số tenant lớn. | TTL/eviction và giới hạn cache; metric entries/bytes. | Soak test nhiều tenant, post-GC baseline ổn. |
| RSS tăng dù heap ổn; không có native metric. | Bổ sung external/native/cgroup telemetry. | Diễn tập buffer retention, phát hiện đúng tầng. |
| GC pause p99 xấu khi CPU throttle. | Đánh giá CPU requests/limits và collector config theo tải. | Load test p99/GC/throttling có so sánh trước–sau. |
| Heap dump production làm đầy disk. | Runbook overhead, storage có quyền và phương án profile nhẹ. | Game day gần hết disk, không gây dịch vụ thứ cấp. |
| OOMKilled do memory request/limit sai. | Capacity model, headroom và canary guardrail. | Load test peak và node pressure. |
| Restart worker làm lặp giao dịch. | Idempotency và checkpoint/ack semantics. | Crash injection tại điểm trước/sau ghi dữ liệu. |
| Tắt cache gây DB overload. | Guardrail cả cache miss, DB latency, connection và business success. | Diễn tập mitigation có downstream saturation. |
| Đóng incident khi memory giảm sau restart. | Recovery DoD gồm post-GC trend, SLO và nghiệp vụ. | Game day leak tái phát qua traffic cycle. |
| Quyền thu dump/approver không rõ. | Cập nhật roster chuyên môn và emergency access/approval. | Tabletop approver vắng mặt, audit đầy đủ. |

Mỗi action có **owner, hạn và điều kiện hoàn tất có thể thử lại**. Một điều tra ban đầu chọn giả thuyết sai trong tình huống thiếu dữ kiện không phải lý do đổ lỗi; điều quan trọng là tổ chức có telemetry, phản biện và cơ chế cập nhật quyết định khi bằng chứng thay đổi.

## Ghi nhớ

**Rò rỉ bộ nhớ, OOM và GC pause kéo dài là những vấn đề khác nhau, dù có thể nối thành một vòng suy giảm.** Heap tăng không tự là leak; RSS tăng không tự là heap leak; exit 137 không tự là memory leak; OOMKilled cần đọc cùng cgroup và runtime; GC pause dài phải đối chiếu allocation, live set, CPU và tail latency. Hãy bắt đầu từ **tác động người dùng**, thu bằng chứng ở tầng **runtime → process → container → node**, so sánh tải và revision, rồi chọn mitigation có quyền, guardrail và nguồn kiểm chứng. Không tăng memory, restart, mở profiler hoặc thu dump thiếu kế hoạch. Chỉ xem phục hồi khi **bộ nhớ và GC ổn qua tải phù hợp, Ready capacity và SLO đạt, dữ liệu/giao dịch đúng, phần tồn có owner**. Từ đó viết postmortem không đổ lỗi và cải tiến runbook để lần ứng cứu sau an toàn hơn.

