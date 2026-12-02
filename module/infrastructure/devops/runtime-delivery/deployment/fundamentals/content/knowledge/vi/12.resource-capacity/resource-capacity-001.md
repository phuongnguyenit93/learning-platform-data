# Ước lượng CPU, bộ nhớ, lưu trữ và số kết nối cần thiết

Một dịch vụ có thể triển khai thành công nhưng vẫn không đáp ứng được tải production nếu tài nguyên được cấp quá ít. CPU thiếu làm tăng độ trễ và hàng đợi; bộ nhớ thiếu gây garbage collection kéo dài hoặc OOM; lưu trữ đầy khiến database không thể ghi; connection pool quá nhỏ làm request chờ, trong khi pool quá lớn có thể làm cạn giới hạn của database.

Ước lượng sức chứa (capacity planning) là quá trình dự báo nhu cầu tài nguyên từ đặc điểm workload, đo đạc hệ thống và mục tiêu vận hành. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc sizing cần diễn ra trước khi chọn cấu hình môi trường đích, đồng thời được kiểm chứng trong load test và theo dõi lại sau khi phát hành. Mục tiêu không phải tìm một con số cố định cho mọi thời điểm, mà là xác định mức tài nguyên đủ phục vụ tải dự kiến, có dự phòng cho biến động và có cách mở rộng khi nhu cầu tăng.

## 1. Capacity planning bắt đầu từ workload

Không nên chọn CPU, memory, disk và connection pool chỉ dựa trên số replica hoặc cấu hình của một dịch vụ tương tự. Hai ứng dụng có cùng số request mỗi giây có thể tiêu thụ tài nguyên rất khác nhau: một ứng dụng chủ yếu đọc cache, một ứng dụng thực hiện nhiều phép tính hoặc truy vấn database phức tạp.

Trước khi sizing, cần mô tả workload:

- **Throughput:** số request, message, job hoặc giao dịch trong một giây/phút/giờ.
- **Concurrency:** số request hoặc tác vụ đang hoạt động cùng lúc.
- **Latency:** thời gian xử lý trung bình và các percentile p50, p95, p99.
- **Request mix:** tỷ lệ đọc/ghi, endpoint nhẹ/nặng, payload nhỏ/lớn.
- **Burst và seasonality:** đỉnh tải, giờ cao điểm, batch theo lịch và chiến dịch.
- **Data profile:** kích thước bản ghi, tốc độ tăng dữ liệu, retention và tỷ lệ truy cập.
- **Dependency profile:** số lần gọi database, cache, broker và API bên ngoài cho mỗi request.
- **Availability target:** mức tải cần duy trì khi một replica, node hoặc zone không hoạt động.
- **Growth horizon:** dự báo nhu cầu trong khoảng thời gian lập kế hoạch tiếp theo.

### Từ request rate đến concurrency

Little's Law liên hệ số công việc đang tồn tại với tốc độ đến và thời gian ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số request trung bình đang ở trong hệ thống.
- \(\lambda\) là tốc độ request đến, ví dụ request/giây.
- \(W\) là thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, nếu dịch vụ nhận 200 request/giây và thời gian xử lý trung bình là 0,15 giây, số request đang hoạt động trung bình xấp xỉ 30. Con số này giúp ước lượng concurrency, thread/worker và số connection có thể cần. Nó không có nghĩa phải tạo đúng 30 thread hoặc 30 database connection: một request có thể chờ I/O, dùng async runtime hoặc không cần truy cập database.

### Phân biệt tải trung bình và tải đỉnh

Capacity phải phục vụ tải đỉnh trong điều kiện đã xác định, không chỉ tải trung bình ngày. Có thể dùng các mức:

- **Baseline:** tải thường xuyên.
- **Peak:** tải cao điểm có thể dự báo.
- **Burst:** đột biến ngắn hạn.
- **Failure load:** tải còn lại khi mất một replica, node hoặc zone.
- **Growth load:** tải dự kiến sau một khoảng thời gian.

Nếu chỉ sizing theo trung bình, hệ thống có thể quá tải trong giờ cao điểm. Nếu sizing toàn bộ hạ tầng cho một burst hiếm gặp mà không có autoscaling hoặc queueing, chi phí có thể quá cao. Cần kết hợp capacity nền, khả năng scale và giới hạn chấp nhận được của workload.

## 2. Quy trình sizing tổng quát

Một quy trình có thể lặp lại gồm:

1. **Xác định SLO và tải mục tiêu:** throughput, latency, error rate, availability và thời gian phục hồi.
2. **Đo workload đại diện:** dùng telemetry production đã được xử lý an toàn hoặc dữ liệu kiểm thử tổng hợp.
3. **Đo mức tiêu thụ theo đơn vị công việc:** CPU-seconds/request, memory/request hoặc per replica, bytes/record, DB operations/request.
4. **Tính nhu cầu tài nguyên:** dựa trên tải đỉnh, concurrency, tăng trưởng và overhead.
5. **Chọn giới hạn và dự phòng:** requests/limits, quota, disk headroom, pool size và capacity khi có lỗi.
6. **Load test và stress test:** kiểm tra hệ thống ở tải mục tiêu, burst và quá tải có kiểm soát.
7. **Xác định scaling policy:** ngưỡng scale, min/max replica, thời gian khởi động và cooldown.
8. **Theo dõi sau deploy:** so sánh dự báo với thực tế và điều chỉnh khi workload thay đổi.

~~~mermaid
flowchart TD
    A[Xác định SLO và workload] --> B[Đo tải và mức tiêu thụ]
    B --> C[Tính CPU, memory, storage, connections]
    C --> D[Thêm headroom và failure capacity]
    D --> E[Chọn requests, limits và scaling policy]
    E --> F[Load/stress test]
    F --> G{SLO đạt ở tải mục tiêu?}
    G -->|Không| H[Tìm bottleneck và điều chỉnh]
    H --> C
    G -->|Đạt| I[Deploy và quan sát]
    I --> J[So sánh dự báo với thực tế]
    J --> C
~~~

Các phép tính là điểm khởi đầu. Kết quả cuối cùng phải được xác nhận bằng đo đạc vì CPU cache, garbage collection, query plan, network latency và hành vi của dependency có thể làm mô hình đơn giản sai lệch.

## 3. Ước lượng CPU

CPU phục vụ các phép tính, xử lý request, serialize/deserialize, mã hóa, nén, garbage collection, xử lý background và hoạt động của runtime. CPU thiếu thường biểu hiện qua CPU utilization cao kéo dài, throttling, run queue tăng, latency và queue depth tăng.

### 3.1. Đo CPU trên mỗi đơn vị công việc

Một cách hữu ích là đo CPU time tiêu thụ cho một request hoặc job đại diện:

\[
CPU_{demand} = R \times C
\]

Trong đó:

- \(R\) là throughput, tính bằng request/giây.
- \(C\) là CPU-seconds tiêu thụ trung bình cho một request.
- \(CPU_{demand}\) là số core tương đương cần dùng ở mức tải đó.

Ví dụ, nếu một request tiêu thụ 0,012 CPU-seconds và dịch vụ nhận 250 request/giây:

\[
250 \times 0.012 = 3\ CPU\ cores
\]

Đây là nhu cầu CPU thuần theo phép đo, chưa bao gồm headroom và các tác vụ nền khác.

### 3.2. Tính theo utilization mục tiêu

Không nên thiết kế để CPU luôn chạy ở 100%. Khi CPU gần bão hòa, một đợt tăng tải nhỏ có thể làm hàng đợi tăng nhanh và latency xấu đi. Chọn utilization mục tiêu dựa trên độ nhạy latency, tính bursty và khả năng autoscale.

Công thức ước lượng tổng core capacity:

\[
Cores_{needed} = \left\lceil \frac{R \times C}{U_{target}} \right\rceil
\]

Trong đó \(U_{target}\) là tỷ lệ sử dụng CPU mục tiêu, biểu diễn dưới dạng số từ 0 đến 1. Nếu nhu cầu thuần là 3 core và mục tiêu utilization là 60%, cần khoảng 5 core capacity:

\[
\left\lceil \frac{3}{0.60} \right\rceil = 5
\]

Đây là mô hình cho tải ổn định. Với burst, CPU quota, tác vụ nền và thời gian scale-out, cần thêm dự phòng hoặc duy trì capacity nền cao hơn.

### 3.3. Từ core capacity đến số replica

Nếu mỗi replica có thể cung cấp 1 vCPU và cần giữ utilization quanh 60%, 5 replica cung cấp khoảng 5 vCPU capacity cho ví dụ trên. Nhưng cần tính thêm:

- CPU của sidecar, agent và runtime overhead.
- Tác vụ định kỳ hoặc batch chạy đồng thời.
- CPU throttling do container limit hoặc node contention.
- Replica mới đang warm-up.
- Số replica còn lại khi một node hoặc zone bị mất.
- maxSurge trong rolling update.

Không nên lấy CPU request bằng đúng mức sử dụng trung bình. Request nên phản ánh nhu cầu tài nguyên để scheduler đặt workload; limit cần cân nhắc hành vi throttling và isolation của nền tảng.

### 3.4. CPU request, limit và node capacity

Trong môi trường container:

- **CPU request** là lượng CPU được dùng để lập lịch và tính quota theo cơ chế của nền tảng.
- **CPU limit** là giới hạn CPU mà container có thể sử dụng theo cơ chế enforcement.
- **Node allocatable** là tài nguyên node có thể cấp cho workload sau khi trừ phần dành cho hệ thống và kubelet/agent.

Nếu limit thấp hơn nhu cầu trong giờ cao điểm, container có thể bị throttling dù node còn CPU nhàn rỗi. Nếu request quá thấp, scheduler có thể đặt quá nhiều workload lên cùng node và gây contention. Nếu request quá cao, cluster có thể thiếu chỗ dù mức sử dụng thực tế thấp.

Cần xem cả utilization và throttling. CPU utilization trung bình không cao nhưng latency tăng cùng throttling có thể cho thấy limit quá chặt hoặc workload có burst ngắn.

## 4. Ước lượng bộ nhớ

Memory chứa heap, object, cache, buffer, thread stack, runtime metadata, native allocation, shared library, memory-mapped file và dữ liệu của sidecar. Khác với CPU, memory pressure có thể dẫn đến OOM kill hoặc garbage collection kéo dài; hệ thống không phải lúc nào cũng tự phục hồi bằng cách chờ thêm CPU.

### 4.1. Phân rã bộ nhớ

Một mô hình sizing đơn giản:

\[
M_{total} = M_{runtime} + M_{baseline} + M_{concurrency} + M_{cache} + M_{native} + M_{headroom}
\]

Trong đó:

- \(M_{runtime}\): overhead của runtime, framework và thư viện.
- \(M_{baseline}\): dữ liệu và cấu trúc luôn tồn tại.
- \(M_{concurrency}\): buffer, object và stack phát sinh theo số request/worker đồng thời.
- \(M_{cache}\): cache trong bộ nhớ.
- \(M_{native}\): native memory, direct buffer, mmap và thành phần ngoài heap.
- \(M_{headroom}\): khoảng dự phòng cho peak và biến động.

Công thức này giúp phân loại nguồn tiêu thụ, không phải lúc nào cũng đo được từng phần độc lập. Nên dùng working set, RSS, heap metrics và container memory metrics để đối chiếu.

### 4.2. Đo mức sử dụng theo tải

Đo memory khi:

- Ứng dụng vừa khởi động và sau warm-up.
- Tải baseline và peak.
- Concurrency tăng.
- Cache đạt kích thước thường dùng.
- Chạy batch hoặc tác vụ nền.
- Thực hiện rolling update hoặc autoscaling.

Dùng p95/p99 hoặc peak quan sát trong một khoảng thời gian phù hợp, không chỉ lấy một snapshot. Cần phân biệt heap đã cấp phát với heap thực dùng, RSS với virtual memory và container working set với tổng bộ nhớ node.

### 4.3. Memory theo concurrency

Một ứng dụng có thể có bộ nhớ nền tương đối ổn định nhưng mỗi request đang xử lý tạo thêm buffer hoặc object. Có thể ước lượng:

\[
M_{concurrency} \approx N_{active} \times M_{per\ request}
\]

Nếu có 100 request đồng thời và mỗi request giữ trung bình 2 MiB dữ liệu tạm, phần memory này có thể xấp xỉ 200 MiB. Đây chỉ là ước lượng; object sharing, allocation lifetime và garbage collection làm số đo thực tế khác đi.

Giới hạn concurrency có thể là biện pháp bảo vệ memory hiệu quả hơn việc chỉ tăng limit. Queue nội bộ cần có giới hạn để không tích lũy vô hạn khi tốc độ đến lớn hơn tốc độ xử lý.

### 4.4. Heap, native memory và OOM

Đặt heap tối đa bằng toàn bộ container memory limit có thể gây OOM vì runtime còn cần native memory, thread stack, direct buffer và các vùng khác. Cần chừa khoảng cho overhead và theo dõi RSS/container memory.

Các dấu hiệu cần phân tích:

- Heap tăng liên tục và không giảm sau GC: có thể rò rỉ hoặc giữ reference quá lâu.
- GC pause dài: heap quá nhỏ, allocation rate cao hoặc cấu hình collector không phù hợp.
- RSS tăng nhưng heap ổn định: xem native memory, direct buffer, thread hoặc mmap.
- OOM kill: container vượt memory limit hoặc node chịu memory pressure.
- Cache eviction quá thường xuyên: cache quá nhỏ hoặc working set lớn hơn dự kiến.

Không nên tăng memory limit mà chưa kiểm tra xu hướng tăng trưởng. Nếu memory leak tồn tại, limit lớn hơn chỉ trì hoãn sự cố.

## 5. Ước lượng lưu trữ

Storage capacity cần tính cả dữ liệu nghiệp vụ và phần phụ trợ. Database có thể cần index, WAL/transaction log, temporary space, vacuum/rebuild space và replication. File service có thể cần metadata, phiên bản object, multipart upload và vùng tạm. Log và artifact cũng tiêu thụ storage nhưng có retention khác nhau.

### 5.1. Ước lượng dung lượng dữ liệu

Một mô hình cơ bản:

\[
D_{future} = D_{current} + G \times T
\]

Trong đó:

- \(D_{current}\): dung lượng hiện tại.
- \(G\): tốc độ tăng dữ liệu trong một đơn vị thời gian.
- \(T\): khoảng thời gian lập kế hoạch.

Sau đó tính overhead:

\[
D_{provisioned} = D_{future} \times (1 + O) \times (1 + H)
\]

Trong đó \(O\) là tỷ lệ overhead của index, metadata, WAL và dữ liệu phụ; \(H\) là headroom. Cần tránh tính trùng replication nếu dung lượng được cấp riêng cho từng replica hoặc volume.

### 5.2. Những phần storage cần tính

- Dữ liệu chính và bản ghi lịch sử.
- Index, materialized view và metadata.
- WAL, transaction log, journal và temporary files.
- File upload, object version và dữ liệu staging.
- Log, trace và metric nếu lưu cục bộ hoặc trên volume.
- Artifact, image layer và cache build.
- Snapshot, backup và bản sao phục hồi.
- Dung lượng cần cho migration, reindex hoặc compaction.

Backup thường được tính trong một hệ thống lưu trữ/retention riêng. Không nên chỉ cộng backup vào volume database mà bỏ qua retention, số phiên bản và chi phí restore.

### 5.3. Dung lượng không phải là hiệu năng storage

Một volume đủ GB vẫn có thể quá chậm. Cần sizing cả:

- **IOPS:** số thao tác đọc/ghi mỗi giây.
- **Throughput:** lượng dữ liệu đọc/ghi mỗi giây.
- **Latency:** thời gian hoàn tất thao tác I/O.
- **Queue depth:** số yêu cầu I/O đang chờ.
- **Read/write mix:** tỷ lệ đọc và ghi, kích thước block và tính ngẫu nhiên.
- **Durability/replication:** mức bảo vệ dữ liệu và chi phí tương ứng.

Database giao dịch nhỏ nhưng nhiều thao tác ngẫu nhiên có thể cần IOPS cao. Batch analytics đọc tuần tự dữ liệu lớn có thể cần throughput cao. Cần benchmark theo pattern thật thay vì chỉ so sánh dung lượng.

### 5.4. Retention và tăng trưởng

Retention quyết định lượng dữ liệu phải giữ. Ví dụ, nếu log tăng 15 GB/ngày và giữ 14 ngày, phần dung lượng log thô cần khoảng 210 GB trước overhead và bản sao. Nếu retention tăng gấp đôi, storage cũng tăng gần gấp đôi khi tốc độ ingest ổn định.

Cần có policy xóa hoặc archive tự động, cảnh báo theo dự báo ngày đầy và kế hoạch mở rộng trước khi chạm ngưỡng. Volume đầy có thể khiến database chuyển read-only, không ghi được WAL hoặc dừng dịch vụ.

## 6. Ước lượng số kết nối

Connection capacity thường bị bỏ sót khi sizing. Mỗi replica có thể mở nhiều kết nối đến database, cache, broker và API bên ngoài. Khi rollout hoặc autoscaling, số replica tăng tạm thời và có thể vượt giới hạn của dependency.

### 6.1. Connection pool theo replica

Một công thức tổng quát cho dependency:

\[
Connections_{peak} = R_{max} \times P_{max} + C_{other} + C_{surge}
\]

Trong đó:

- \(R_{max}\): số replica tối đa theo autoscaler.
- \(P_{max}\): pool max trên mỗi replica đến dependency đó.
- \(C_{other}\): kết nối từ job, migration, admin, monitoring và ứng dụng khác.
- \(C_{surge}\): kết nối bổ sung trong rolling update hoặc replacement nếu chưa được tính trong \(R_{max}\).

Cần xác định rõ Rmax đã bao gồm maxSurge chưa để tránh tính thiếu hoặc tính hai lần. Với database dùng chung, phải cộng tất cả service và môi trường có thể truy cập database đó.

### 6.2. Ước lượng connection đang hoạt động

Little's Law có thể áp dụng cho thời gian giữ connection:

\[
Active\ connections \approx DB\ operations/sec \times DB\ time
\]

Ví dụ, dịch vụ thực hiện 300 thao tác database mỗi giây và mỗi thao tác giữ connection trung bình 0,04 giây, số connection hoạt động trung bình khoảng 12. Pool cần đủ cho peak và biến động, nhưng không nhất thiết bằng tổng số request đồng thời nếu nhiều request không truy cập database hoặc dùng transaction ngắn.

### 6.3. Connection pool quá nhỏ hoặc quá lớn

**Pool quá nhỏ:**

- Request chờ lấy connection.
- Pool wait time và request latency tăng.
- Worker có thể bị chiếm bởi tác vụ đang chờ.
- Throughput không tăng dù CPU còn dư.

**Pool quá lớn:**

- Database phải quản lý quá nhiều session.
- Memory và scheduler overhead ở database tăng.
- Nhiều query đồng thời tranh CPU, lock và I/O.
- Rolling update có thể tạo spike kết nối.
- Một service có thể chiếm hết connection slot của các service khác.

Pool size phải dựa trên khả năng xử lý của database và nhu cầu đồng thời của workload, không chỉ dựa vào số thread của ứng dụng.

### 6.4. Dành chỗ cho hệ thống và thao tác vận hành

Không dùng hết giới hạn connection của database cho application pool. Cần dành chỗ cho:

- Superuser/admin và thao tác khẩn cấp.
- Monitoring, replication và backup.
- Migration, maintenance và job nền.
- Các service khác cùng sử dụng database.
- Kết nối trong lúc rollout, failover hoặc autoscaling.

Có thể dùng connection pooler hoặc proxy để quản lý số session backend, nhưng cần hiểu giới hạn transaction pooling, session state, prepared statement và timeout theo sản phẩm đang dùng.

## 7. Headroom, redundancy và failure capacity

Capacity cần có khoảng dự phòng để hấp thụ biến động và giữ dịch vụ hoạt động khi một thành phần mất khả năng phục vụ. Headroom không phải một tỷ lệ cố định cho mọi hệ thống; nó phụ thuộc burst, thời gian scale-out, SLO và khả năng degrade.

Các lớp dự phòng:

- **Runtime headroom:** CPU và memory chưa sử dụng để xử lý peak ngắn hạn.
- **Rollout headroom:** tài nguyên cho replica mới trong maxSurge.
- **Failure headroom:** capacity còn lại khi mất một node hoặc zone.
- **Storage headroom:** dung lượng trống cho growth, WAL, compaction và recovery.
- **Connection headroom:** slot dành cho admin, monitoring, migration và các service khác.
- **Dependency headroom:** capacity của database, cache và broker cho spike từ nhiều client.

### N+1 và capacity khi mất một node

Nếu một dịch vụ cần 5 node-equivalent để phục vụ tải mục tiêu, triển khai đúng 5 node có thể không còn đủ capacity khi một node mất. Thiết kế N+1 cần thêm ít nhất một đơn vị capacity phù hợp với failure domain.

Trong cluster, scheduler còn cần tính replica distribution, anti-affinity, zone topology và node allocatable. Có đủ tổng CPU trong cluster không đồng nghĩa có thể đặt Pod nếu tài nguyên bị phân mảnh hoặc ràng buộc topology không phù hợp.

### Rolling update và autoscaling

Trong rolling update, số replica có thể tạm thời vượt desired replica count do maxSurge. Autoscaler có thể đồng thời tăng replica khi tải tăng. Capacity planning cần xét trường hợp cả hai diễn ra cùng lúc.

Không nên đặt max replica cao hơn khả năng của database hoặc broker. Scale application mà dependency không scale theo có thể làm lỗi lan rộng nhanh hơn.

## 8. Chọn requests, limits và autoscaling

Requests, limits và autoscaling là ba cơ chế khác nhau:

- Requests hỗ trợ scheduler phân bổ tài nguyên.
- Limits đặt giới hạn tài nguyên theo cơ chế runtime.
- Autoscaler thay đổi số replica hoặc tài nguyên theo tín hiệu được cấu hình.

### CPU và memory requests

Requests nên phản ánh nhu cầu thực tế đã đo trong workload đại diện, có tính đến mức tải mà replica cần đảm nhận. Nếu request quá thấp, scheduler có thể overcommit node; nếu quá cao, tài nguyên bị giữ chỗ nhưng không sử dụng hiệu quả.

### CPU và memory limits

CPU limit có thể dẫn đến throttling khi workload cần burst. Memory limit thường là ranh giới quan trọng vì vượt ngưỡng có thể dẫn đến OOM kill. Chọn limit dựa trên phân bố sử dụng và khả năng bảo vệ node, không chỉ đặt bằng một hệ số tùy ý so với request.

### Autoscaling

HPA hoặc cơ chế tương đương có thể scale theo CPU, memory hoặc custom metric như queue depth, request rate và concurrency. CPU không phải lúc nào cũng phản ánh bottleneck: một worker có thể chờ database trong khi CPU thấp nhưng queue lag tăng.

Cần xác định:

- Min/max replicas.
- Metric và target.
- Scale-up/down behavior và stabilization window.
- Thời gian khởi động/warm-up.
- Capacity node và quota.
- Giới hạn của dependency.
- Hành vi khi metric mất hoặc stale.

Autoscaling không thay thế capacity nền. Nếu scale-out mất 2 phút nhưng burst chỉ kéo dài 30 giây, cần queueing, admission control, capacity dự phòng hoặc scaling dự báo.

## 9. Load test để xác minh sizing

Capacity model cần được kiểm tra bằng tải có kiểm soát. Các loại kiểm thử thường dùng:

- **Load test:** chạy ở mức tải dự kiến để kiểm tra SLO.
- **Stress test:** tăng tải vượt mục tiêu để tìm điểm bão hòa và failure mode.
- **Spike test:** tăng tải đột ngột để kiểm tra khả năng phản ứng.
- **Soak test:** duy trì tải lâu để phát hiện leak, queue buildup và suy giảm dần.
- **Capacity test:** tăng dần tải để xác định throughput tối đa tại SLO.
- **Failover test:** kiểm tra tải còn lại khi mất replica, node hoặc zone.

### Cách tổ chức test

1. Chuẩn bị dữ liệu và topology đại diện.
2. Xác định request mix, concurrency và ramp-up.
3. Warm-up hệ thống nếu workload cần.
4. Chạy tải theo từng mức, giữ đủ thời gian để ổn định.
5. Thu thập CPU, memory, I/O, connection, queue và latency.
6. Xác định bottleneck đầu tiên.
7. Thay đổi một yếu tố mỗi lần và chạy lại.
8. Ghi capacity đạt SLO cùng giả định và giới hạn.

Không nên chỉ nhìn throughput tối đa. Một hệ thống có thể xử lý nhiều request hơn nhưng latency p99 vượt SLO hoặc error rate tăng. Capacity hữu ích là mức tải cao nhất mà hệ thống vẫn đáp ứng mục tiêu đã cam kết.

## 10. Nhận diện bottleneck qua tín hiệu vận hành

| Triệu chứng | Tài nguyên hoặc lớp cần kiểm tra | Chỉ số gợi ý |
|---|---|---|
| CPU cao, latency tăng | CPU, throttling, lock contention | CPU usage, throttled time, run queue |
| CPU thấp nhưng request chờ | I/O, dependency hoặc connection pool | Pool wait, DB latency, queue depth |
| OOM hoặc restart | Memory, heap, native allocation | RSS, heap, GC pause, OOM event |
| Database không ghi được | Storage capacity hoặc I/O | Disk free, IOPS, WAL growth, fsync latency |
| Request chờ DB connection | Pool sizing hoặc DB connection limit | Active/idle/waiting connections |
| Queue lag tăng | Worker capacity hoặc dependency chậm | Consumer throughput, in-flight, oldest age |
| Latency tăng theo dữ liệu | Index, query plan, storage I/O | Query latency, cache hit, disk queue |
| Scale không tạo thêm throughput | Dependency bottleneck hoặc shared lock | DB saturation, broker throttling, lock wait |

Một bottleneck có thể kéo theo bottleneck khác. Ví dụ, database chậm làm connection bị giữ lâu; pool đầy khiến request chờ; request timeout dẫn đến retry; retry lại tăng tải database. Cần tìm nguyên nhân đầu tiên trong chuỗi thay vì chỉ tăng số replica.

## 11. Ví dụ tính toán cho orders-api

Giả sử một dịch vụ orders-api có mục tiêu phục vụ 250 request/giây ở peak. Mỗi request tiêu thụ trung bình 0,012 CPU-seconds; đo tải cho thấy memory working set p95 của một replica đã warm-up là 600 MiB. Dịch vụ dùng PostgreSQL và có thể scale tối đa 5 replica.

### CPU

Nhu cầu CPU thuần:

\[
250 \times 0.012 = 3\ cores
\]

Với utilization mục tiêu 60%:

\[
3 / 0.60 = 5\ vCPU
\]

Có thể bắt đầu bằng 5 replica, mỗi replica có CPU request 1 vCPU, rồi load test để kiểm tra throttling và latency. Nếu rolling update cho phép maxSurge 1, cluster cần chỗ cho 6 replica ở thời điểm thay thế, tức tối đa 6 vCPU request cho workload này, chưa kể sidecar và hệ thống nền.

### Memory

Giả sử working set p95 là 600 MiB/replica. Có thể bắt đầu đánh giá với memory request 768 MiB và limit 1 GiB, sau khi xác minh overhead runtime, native memory và peak trong soak test. Với 5 replica bình thường, request tổng là 3.75 GiB; trong rollout có một replica surge, request có thể lên 4.5 GiB.

Các giá trị này là điểm bắt đầu cho kiểm thử. Nếu container tiến gần limit hoặc có OOM/GC pause, cần điều chỉnh ứng dụng hoặc sizing.

### Storage

Giả sử database hiện có 80 GB dữ liệu và tăng trung bình 8 GB mỗi tháng. Với horizon 12 tháng:

\[
80 + (8 \times 12) = 176\ GB
\]

Nếu index, WAL và metadata cần thêm khoảng 35%, dung lượng primary ước lượng:

\[
176 \times 1.35 \approx 238\ GB
\]

Thêm 20% headroom:

\[
238 \times 1.20 \approx 286\ GB
\]

Có thể bắt đầu xem xét volume khoảng 300 GB cho bản dữ liệu primary, rồi tính riêng replica, backup, retention và yêu cầu IOPS/throughput. Nếu database có một bản replica vật lý với dung lượng tương đương, tổng storage vận hành cho hai bản sẽ gần gấp đôi phần dữ liệu tương ứng, chưa kể backup.

### Connections

Giả sử mỗi replica có pool tối đa 12 kết nối PostgreSQL và rollout có thể chạy 6 replica. Pool peak của orders-api:

\[
6 \times 12 = 72\ connections
\]

Cộng 20 kết nối dành cho migration, monitoring và tác vụ vận hành, tổng dự kiến là 92. Nếu database có giới hạn 120 connection, cần dành phần còn lại cho service khác và admin; phải xác minh database thực sự có thể xử lý 92 session đồng thời. Nếu không, giảm pool, dùng pooler hoặc điều chỉnh concurrency.

Ví dụ cho thấy CPU, memory, storage và connection phải được tính cùng nhau. Tăng replica để xử lý CPU có thể làm tăng connection và memory tổng, trong khi database hoặc node capacity trở thành bottleneck mới.

## 12. Quản lý quota và capacity ở cấp cluster

Ngay cả khi sizing một Pod hợp lý, workload vẫn có thể không được schedule nếu namespace quota, node allocatable hoặc cluster capacity không đủ.

Cần kiểm tra:

- Namespace ResourceQuota và LimitRange.
- Tổng CPU/memory requests của workload.
- Node allocatable sau system reservation.
- DaemonSet, system pod và sidecar overhead.
- Tài nguyên cần cho maxSurge và autoscaler.
- Taints, tolerations, affinity và topology spread.
- Persistent volume capacity và zone binding.
- IP address capacity, ephemeral port và file descriptor nếu có liên quan.

Một Pod ở trạng thái Pending do Insufficient CPU không nhất thiết có nghĩa toàn cluster hết CPU; có thể tài nguyên còn nhưng không nằm trên node thỏa điều kiện affinity hoặc volume zone. Capacity planning cần xem cả số lượng lẫn khả năng đặt tài nguyên.

## 13. Dự báo tăng trưởng và chu kỳ xem xét

Capacity là một dự báo có thời hạn. Khi traffic, dữ liệu, tính năng hoặc dependency thay đổi, mô hình sizing cần được cập nhật.

Nên xem xét lại khi:

- Request rate hoặc concurrency tăng đáng kể.
- Thêm endpoint hoặc luồng nghiệp vụ có chi phí cao.
- Thay runtime, framework, database hoặc cache.
- Thay đổi retention hoặc kích thước dữ liệu.
- Thay đổi số replica tối đa hoặc rollout strategy.
- SLO hoặc yêu cầu availability thay đổi.
- Một dependency bắt đầu throttling hoặc chạm quota.
- Chi phí tài nguyên tăng mà throughput không tăng tương ứng.

Có thể dùng xu hướng tăng trưởng theo tuần/tháng, forecast theo sự kiện kinh doanh và mức tăng theo mùa. Không nên ngoại suy tuyến tính vô thời hạn nếu workload có tính mùa vụ hoặc kiến trúc sắp thay đổi.

## 14. Những lỗi sizing thường gặp

- **Dùng tải trung bình để sizing:** không đủ capacity khi peak hoặc burst.
- **Chỉ nhìn CPU utilization:** bỏ qua throttling, memory, I/O, connection và dependency.
- **Cấp memory bằng heap size:** quên native memory, stack, sidecar và cache.
- **Chỉ tính dung lượng dữ liệu chính:** bỏ qua index, WAL, temp, retention và backup.
- **Chỉ tính connection theo replica hiện tại:** quên max replicas, surge và các service dùng chung database.
- **Đặt pool quá lớn:** làm cạn connection và tăng contention ở database.
- **Scale app mà không kiểm tra dependency:** throughput không tăng, database bị quá tải.
- **Không tính capacity khi mất node/zone:** dịch vụ không đạt SLO trong sự cố.
- **Bỏ qua warm-up và rollout overhead:** replica mới chưa đóng góp capacity ngay nhưng đã tiêu thụ tài nguyên.
- **Tin hoàn toàn vào công thức:** không xác minh bằng load test và telemetry thực tế.
- **Không đặt cảnh báo dự báo:** chỉ phát hiện storage hoặc connection đầy khi dịch vụ đã lỗi.
- **Không cập nhật mô hình:** sizing cũ không còn phản ánh workload hiện tại.

## 15. Checklist capacity trước khi production

### Workload và mục tiêu

- [ ] Có baseline, peak, burst và growth forecast.
- [ ] Có request mix, concurrency, latency percentile và dependency profile.
- [ ] SLO và failure scenario được xác định.
- [ ] Dữ liệu test đại diện cho kích thước và phân bố production.

### CPU và memory

- [ ] CPU-seconds/request hoặc mức CPU theo workload đã được đo.
- [ ] Utilization mục tiêu và headroom có lý do rõ ràng.
- [ ] CPU request/limit được kiểm tra với throttling.
- [ ] Memory working set, heap và native memory được đo.
- [ ] Có kiểm tra OOM, GC pause và concurrency peak.
- [ ] Đã tính sidecar, warm-up và maxSurge.

### Storage và connections

- [ ] Có tốc độ tăng dữ liệu và retention horizon.
- [ ] Đã tính index, WAL, metadata, temporary space và backup.
- [ ] IOPS, throughput và latency storage đáp ứng workload.
- [ ] Connection pool được tính theo max replicas và rollout surge.
- [ ] Có reserve cho admin, migration, monitoring và service khác.
- [ ] Database/broker có capacity cho tổng kết nối và concurrency dự kiến.

### Cluster và kiểm chứng

- [ ] Quota, node allocatable, topology và volume placement đủ chỗ.
- [ ] Có capacity khi mất node hoặc zone theo mục tiêu availability.
- [ ] Autoscaling có min/max, metric và thời gian warm-up phù hợp.
- [ ] Load, stress, spike và soak test được chạy theo mục tiêu.
- [ ] Bottleneck và ngưỡng cảnh báo được ghi nhận.
- [ ] Có kế hoạch xem xét lại capacity khi workload thay đổi.

## Kết luận

Ước lượng sức chứa cần bắt đầu từ workload và SLO, sau đó chuyển tải thành nhu cầu CPU, memory, storage và connection. CPU có thể ước lượng từ CPU time trên mỗi request và utilization mục tiêu; memory cần tính cả runtime, concurrency, cache và native allocation; storage cần tính tăng trưởng, retention, index, log và hiệu năng I/O; connection cần tính pool trên mỗi replica, max replicas, rollout surge và phần dự phòng cho các client khác.

Các con số tính toán chỉ là giả thuyết ban đầu. Load test, telemetry, headroom, failure capacity và giới hạn của dependency mới xác nhận cấu hình có đáp ứng được production hay không. Khi mô hình capacity được gắn với release, autoscaling và quy trình review định kỳ, nhóm có thể mở rộng dịch vụ có kiểm soát mà không tạo bottleneck mới ở lớp phụ thuộc.

