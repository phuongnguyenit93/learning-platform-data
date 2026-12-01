# Đánh giá mở rộng tài nguyên so với nguy cơ khuếch đại điểm nghẽn

Khi hệ thống chậm hoặc trả nhiều lỗi, phản xạ thường gặp là **thêm pod, tăng replica, mở rộng node hoặc nâng cấu hình máy**. Nếu tài nguyên đang thiếu thật sự nằm ở lớp ứng dụng và các phụ thuộc vẫn còn sức chứa, mở rộng có thể khôi phục dịch vụ nhanh. Nhưng khi điểm nghẽn là database, khóa giao dịch, quota của một nhà cung cấp, một partition nóng hoặc vòng lặp retry, thêm nhiều instance phía trước có thể **đẩy nhiều công việc hơn vào đúng nơi đang nghẽn**, làm hệ thống xấu đi.

Trong chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`, việc đánh giá mở rộng tài nguyên là quyết định vận hành dưới áp lực: từ phát hiện, phân cấp mức ảnh hưởng và tổ chức *Incident Command* đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài học nhấn mạnh: **mở rộng tài nguyên là một giả thuyết giảm thiểu cần kiểm chứng, không phải một “nút tăng hiệu năng” luôn an toàn**.

**Mục tiêu học tập**

1. Phân biệt mở rộng ngang, mở rộng dọc, tăng concurrency, tăng số consumer và tăng tài nguyên hạ tầng; hiểu chúng không tương đương.
2. Xác định tài nguyên đang bão hòa và xem hệ thống hạ nguồn có đủ năng lực nhận tải sau khi mở rộng hay không.
3. Ước lượng giới hạn thông lượng, số connection, fan-out, backlog, quota, cold start và nguy cơ retry khuếch đại.
4. Chọn giữa mở rộng, cô lập, giảm tải, điều chỉnh quota/concurrency và tắt tính năng phụ dựa trên bằng chứng.
5. Điều phối thay đổi, xác nhận hiệu quả đầu cuối, dừng/hoàn tác và phục hồi theo quy trình Incident Command.

## 1. Mở rộng tài nguyên giải quyết vấn đề gì?

**Scaling** tăng năng lực mà một thành phần có thể cung cấp. Hai hình thức chính:

- **Scale out / horizontal scaling:** tăng số instance, pod, worker, node hoặc đơn vị phục vụ song song. Hiệu quả khi workload có thể chia đều và các phụ thuộc chịu được tổng lượng công việc tăng.
- **Scale up / vertical scaling:** tăng CPU, RAM, I/O hoặc cấu hình của một đơn vị đang chạy. Có thể cải thiện tác vụ đơn lẻ bị giới hạn tài nguyên, nhưng phụ thuộc khả năng áp dụng cấu hình, thời gian restart và giới hạn phần cứng.

Các hành động khác thường bị gọi chung là “scale” nhưng tác động không giống nhau:

| Thao tác | Điều thay đổi trực tiếp | Điều **không** tự thay đổi |
|---|---|---|
| Thêm application replicas | Nhiều tiến trình nhận request hơn | Năng lực database, quota API, tốc độ xử lý của một shard |
| Thêm worker consumers | Tăng số job có thể xử lý đồng thời | Số partition có thể phân công, năng lực DB và giới hạn thứ tự |
| Tăng CPU/RAM cho pod | Năng lực tính toán/bộ nhớ của pod | Độ trễ network, lock contention hoặc công suất của downstream |
| Thêm cluster nodes | Có chỗ chạy thêm workload | Lỗi logic, giới hạn storage, cloud quota hoặc một dịch vụ dùng chung |
| Tăng DB connection pool | Nhiều request được phép chờ/gửi vào DB hơn | CPU, I/O, lock và giới hạn connection của chính DB |
| Tăng số request concurrent | Mức song song được phép trong dịch vụ | Năng lực hoàn tất thực; có thể làm queue và timeout tăng |
| Mở rộng read replicas | Có thể tăng năng lực một số truy vấn đọc | Năng lực ghi của writer, độ mới dữ liệu và truy vấn bắt buộc nhất quán |

**Mở rộng không sửa một nguyên nhân logic** như deadlock, truy vấn thiếu index, khóa toàn cục, lỗi dữ liệu, retry vô hạn hay phân vùng nóng. Một lần scale thành công đôi khi chỉ giúp hệ thống chống đỡ trong khi đội kỹ thuật giải quyết nguyên nhân; kết luận sự cố đã sửa tận gốc cần bằng chứng riêng.

## 2. Hiểu điểm nghẽn: điều gì giới hạn thông lượng hữu ích?

Trong một luồng request nhiều tầng, thông lượng đầu cuối bị giới hạn bởi phần có năng lực thấp nhất **theo kiểu tải và quan hệ phụ thuộc thực tế**. Một dịch vụ frontend có thể chạy trên 100 pod nhưng vẫn không phục vụ được nếu mỗi request phải chờ một database writer chỉ đủ xử lý lượng ghi thấp hơn.

```mermaid
flowchart LR
    U["Người dùng / client"] --> LB["Load balancer"]
    LB --> A1["App pod A"]
    LB --> A2["App pod B"]
    LB --> A3["App pod C"]
    A1 --> DB[("Database writer / giới hạn chung")]
    A2 --> DB
    A3 --> DB
    A1 --> EXT["External API / quota"]
    A2 --> EXT
    A3 --> EXT
    X["Thêm nhiều app pod"] -. "Có thể tăng số lời gọi" .-> DB
    X -. "Có thể tăng số lời gọi" .-> EXT
```

### 2.1. Tăng concurrency không đồng nghĩa tăng completion rate

Xét một luồng đã đạt gần giới hạn xử lý của database. Nếu tăng số request đang chờ, hệ thống có thể chỉ tích thêm hàng đợi và giữ nhiều connection, trong khi số giao dịch hoàn tất mỗi giây không tăng. Độ trễ dài hơn còn kích hoạt client timeout và retry, khiến mỗi giao dịch gốc có nhiều lời gọi xuống database hơn.

Với hệ thống tương đối ổn định, **định luật Little** mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình đang ở trong hệ thống, \(\lambda\) là tốc độ hoàn tất trung bình và \(W\) là thời gian trung bình một công việc lưu lại trong hệ thống. Ví dụ giả định, hệ thống hoàn tất 200 yêu cầu/giây với thời gian trung bình 0,2 giây thì trung bình có khoảng 40 yêu cầu đang chờ hoặc xử lý. Nếu thông lượng vẫn 200/giây nhưng thời gian tăng thành 2 giây, số công việc đang tồn có thể tăng lên khoảng 400. **Thêm in-flight không chứng minh năng lực tăng**.

Quan hệ này giả định trạng thái gần ổn định, cùng định nghĩa công việc và cách đo; **không** dùng nó như dự báo chính xác khi queue đang tăng vô hạn hoặc nhiều request bị drop/time out.

### 2.2. Phân biệt bão hòa với nhu cầu chưa được phục vụ

Khi gặp lỗi, cần đọc cùng lúc:

- **Demand:** số request gốc của người dùng, message mới, khối lượng dữ liệu phải xử lý.
- **Attempts:** số lần gọi thực sự, gồm retry và fan-out; có thể lớn hơn demand.
- **Completed work:** số giao dịch có kết quả nghiệp vụ đúng, không phải chỉ HTTP 200.
- **Saturation:** CPU, memory, connection/thread pool, I/O, lock wait, queue age, quota.
- **User impact:** tỉ lệ hoàn thành hành trình chính, độ trễ, lỗi, request bị từ chối và dữ liệu sai.

Ví dụ nếu Checkout nhận 1.000 yêu cầu gốc/giây nhưng Inventory thấy 2.700 attempts/giây, thêm app pods có thể phân phối retry storm rộng hơn chứ không giải quyết được độ trễ. Cần tìm **vì sao một request gốc tạo 2,7 lần gọi**.

## 3. Những trường hợp mở rộng thực sự có ích

Mở rộng thường có lợi khi tài nguyên bị thiếu **nằm ở thành phần được mở rộng**, công việc có thể phân chia, và downstream còn đủ headroom:

| Tình huống | Tín hiệu ủng hộ scaling | Kiểm chứng trước khi mở |
|---|---|---|
| API compute-bound | CPU của app gần mức bão hòa, latency tăng theo hàng đợi xử lý, DB còn khỏe | Requests có thể phân chia, scale-up/out có tác dụng với workload, readiness đạt |
| Worker xử lý file độc lập | Backlog tăng, mỗi job dùng CPU cao, storage/API downstream còn năng lực | Job không tranh khóa, số partition/lease đủ, quota RAM và I/O |
| Node thiếu chỗ chạy pod | Pods pending vì thiếu tài nguyên node, autoscaler app không thể schedule | Cluster/node quota, startup time, volume/placement constraints |
| Một AZ còn bị ảnh hưởng, AZ khác đủ capacity | Có routing đã kiểm thử và headroom thật | Session, dữ liệu, network, dịch vụ dùng chung |
| Cache hit giảm do thiếu memory | Evictions và miss tăng; tăng cache capacity có bằng chứng | Hiệu quả theo working set, chính sách warm-up, áp lực lên DB khi cold cache |

Ngay cả khi CPU đang cao, cần biết **CPU bị tiêu vì công việc hữu ích hay vòng lặp lỗi**. App bận retry vô hạn hoặc serialize đối tượng khổng lồ sai logic có thể chạy CPU 100%, nhưng thêm pod chỉ nhân tải cho phụ thuộc. Trước khi scale lớn, nên xác minh CPU profile, trace và tỷ lệ giao dịch hoàn tất.

## 4. Khi nào mở rộng có thể khuếch đại điểm nghẽn?

### 4.1. Database connection và giới hạn đồng thời

Giả sử một service có 20 pod, mỗi pod cấu hình pool tối đa 20 kết nối: **trần kết nối của riêng service** có thể lên đến 400. Nếu tăng lên 40 pod mà không đổi pool, trần lý thuyết tăng lên 800. Nếu database cho phép 600 connection và các service khác đang sử dụng khoảng 200, tổng nhu cầu tiềm năng là:

\[
C_{\mathrm{potential}}=40\times20+200=1.000
\]

Giá trị 1.000 **không có nghĩa mọi pod luôn mở đủ pool**; một số pool kết nối lười, giới hạn từ proxy hoặc có cơ chế tái sử dụng. Nhưng cấu hình này cho thấy **nguy cơ vượt giới hạn của database** khi tải đột biến. Chỉ scale app mà không giới hạn tổng connection, concurrency hoặc cải thiện database có thể làm tăng connection refused, lock wait và timeout.

Ngược lại, giảm kích thước pool bừa bãi cũng không luôn đúng: có thể làm queue phía app tăng. Cần tính theo **tải dự kiến, thời gian giữ connection, connection của các service khác và năng lực thực của database**.

### 4.2. Fan-out và retry amplification

Một request người dùng có thể sinh nhiều lời gọi xuống hạ nguồn. Nếu mỗi checkout gọi Inventory hai lần, 1.000 checkout/giây có thể gây 2.000 lời gọi Inventory/giây trước retry. Nếu lỗi dẫn đến trung bình 1,8 attempts cho mỗi lời gọi, nhu cầu downstream là:

\[
R_{\mathrm{downstream}}\approx1.000\times2\times1{,}8=3.600\ \text{attempts/s}.
\]

Nếu Inventory chỉ hoàn tất an toàn khoảng 2.500 attempts/giây với workload đó, mở rộng Checkout có thể khiến nhiều requests đi tới điểm nghẽn nhanh hơn. Phương án cần cân nhắc là **giới hạn fan-out, retry budget, bỏ nhánh tùy chọn hoặc giới hạn admission** trước khi tăng số app pod.

### 4.3. Cold cache và thundering herd

Pod mới thường chưa có cache nóng, connection pool đã ổn định hoặc JIT/profile được làm ấm. Scale từ vài pod lên nhiều pod cùng lúc có thể khiến tất cả gọi database để tải cấu hình, metadata hoặc dữ liệu hot key. Tải ban đầu có thể cao hơn tải xử lý ổn định.

Đường giảm rủi ro gồm **staggered startup**, readiness thực tế, cache warm-up có giới hạn, jitter, giới hạn số pod gia nhập đồng thời và bảo vệ downstream. **Không** giả định một pod có trạng thái `Running` là đã đủ sẵn sàng để nhận lưu lượng production.

### 4.4. Quota và phụ thuộc dùng chung

Thêm pod có thể tăng tổng kết nối/số lời gọi tới:

- Dịch vụ xác thực hoặc quản lý khóa, nơi có quota theo tài khoản.
- Payment/search/email provider giới hạn theo organization hoặc API key.
- Cơ sở dữ liệu, cache, message broker, object storage hoặc NAT gateway.
- Registry, control plane hoặc hệ thống cấu hình khi khởi động pod hàng loạt.
- Volume, IOPS, băng thông cross-zone hoặc giới hạn địa chỉ IP.

Khi quota chung đã sát giới hạn, scale frontend không tạo thêm capacity downstream. Phải kiểm tra giới hạn thật cùng telemetry của nhà cung cấp/đường request và xem việc scale có tạo **cạnh tranh với thành phần quan trọng hơn** hay không.

### 4.5. Shard nóng, khóa, leader và trạng thái

Một partition xử lý tuần tự, một hot key, row lock hoặc leader duy nhất không thể song song hóa chỉ bằng nhiều consumer/app. Thêm worker có thể làm tăng lock contention, retry và số message được nhận nhưng chưa ACK. Tình huống ghi dữ liệu cần đánh giá **idempotency, thứ tự và quyền ghi**; tăng concurrency bừa bãi dễ tạo ghi trùng, deadlock hoặc sai trạng thái.

### 4.6. Cùng một failure domain

Thêm replica cùng node/AZ, cùng shared database hoặc cùng network quota **không làm hệ thống độc lập hơn**. Nếu các replica đều gặp một dịch vụ cấu hình lỗi, số instance tăng có thể làm số lần truy cập lỗi tăng. Khi đó cô lập phụ thuộc, chuyển vùng đúng quy trình hoặc bảo vệ luồng chính có thể hiệu quả hơn scale.

## 5. Bản đồ nguy cơ: mở rộng ở một tầng tác động đến tầng khác

| Tầng muốn scale | Lợi ích mong đợi | Nguồn khuếch đại cần kiểm tra | Dấu hiệu cảnh báo |
|---|---|---|---|
| **Ingress/gateway** | Tăng số kết nối và request được nhận | Downstream quota, CPU TLS, auth service, rate limit phân tán | Requests đến tăng nhưng completion không tăng |
| **App replicas** | Tăng CPU/concurrency ứng dụng | DB connection, cache miss, external API và retry | DB pool cạn, downstream latency tăng |
| **Queue consumers** | Tăng dequeue rate | Partition count, lock, API bên ngoài, ACK/retry | Consumer lag không giảm, DLQ/duplicate tăng |
| **Database read replicas** | Chia tải đọc | Replication lag, request cần read-after-write, hot writer | Truy vấn đọc cũ, số ghi không cải thiện |
| **Database writer/instance** | Tăng CPU/RAM/IOPS của DB | Lock, transaction contention, index/query, failover time | I/O vẫn nghẽn, restart làm tăng gián đoạn |
| **Cache nodes** | Tăng bộ nhớ/throughput cache | Reshard/rebalance, cold misses, hot keys, thundering herd | Cache miss và DB QPS bùng lên |
| **Region/cluster** | Tăng capacity/khả năng dự phòng | Data replication, DNS, writer ownership, external quotas | Split-brain, dữ liệu cũ, vùng đích quá tải |

Mỗi thay đổi nên có **giả thuyết nguyên nhân cụ thể**. Ví dụ: “CPU app là điểm nghẽn chính, Inventory DB còn 45% headroom; tăng từ 12 lên 16 replica dự kiến giảm in-flight ở app mà DB QPS tăng trong giới hạn đã đo.” Giả thuyết này có thể kiểm tra. “Tăng thêm vài pod xem sao” không chỉ ra được tác dụng và rủi ro.

## 6. Định lượng sơ bộ trước khi bấm scale

Các phép tính nhanh giúp phát hiện phương án rõ ràng không an toàn. Chúng **không thay thế** load test, quota thực tế, phân phối độ trễ và quan sát production.

### 6.1. Capacity ứng dụng không phải capacity đầu cuối

Giả sử:

- 24 app pods, mỗi pod hoàn tất ổn định khoảng 80 request/giây cho workload đại diện.
- Tổng nhu cầu đang đến khoảng 2.400 request gốc/giây.
- Mỗi request dùng trung bình 2 truy vấn DB.
- Database chỉ có thể xử lý khoảng 4.000 truy vấn/giây an toàn trong điều kiện hiện tại, trước khi tính retry.

Capacity tính toán app hiện tại xấp xỉ \(24\times80=1.920\) request/giây. Muốn phục vụ 2.400 request/giây, phép chia ngây thơ gợi ý cần \(2.400/80=30\) pods, cộng headroom có thể dẫn tới quyết định tăng lên 36.

Nhưng nếu 2.400 request đều hoàn tất và mỗi request sinh hai truy vấn, nhu cầu database là:

\[
2.400\times2=4.800\ \text{truy vấn/giây}>4.000.
\]

Do đó, **giới hạn đầu cuối xấp xỉ** trước retry và các overhead là:

\[
R_{\mathrm{end-to-end}}\lesssim
\min(24\times80,\ 4.000/2)=1.920\ \text{request/giây}
\]

ở trạng thái hiện tại, và **không vượt khoảng 2.000 request/giây** chỉ nhờ tăng app pods nếu database vẫn giữ giới hạn như giả định. Tăng lên 36 pods nâng năng lực tính toán lý thuyết lên 2.880, nhưng không biến DB thành 4.800 truy vấn/giây.

Đây là bài toán đơn giản hóa: giới hạn DB có thể thay đổi theo loại query, cache, lock, batch và phân bố truy cập; một request có thể sinh nhiều hoặc ít query khác nhau. Mục đích là **buộc đội trực tính toàn đường đi**, không coi “nhiều pod” đồng nghĩa “nhiều giao dịch hoàn tất”.

### 6.2. Xác định headroom và mức tải chuyển

Với mỗi phụ thuộc trọng yếu, cần biết:

1. **Công suất ổn định đã được đo** dưới workload thực, không chỉ công suất lý thuyết của máy.
2. **Tải hiện tại** và lưu lượng dự kiến sau scaling, gồm retry/fan-out/cold starts.
3. **Ngân sách dự phòng** để hấp thụ biến động, lỗi một phần và spike hợp lệ.
4. **Thời gian đạt năng lực mới**: provision node, image pull, warm-up, autoscaler, connection pool, cache.
5. **Giới hạn bên ngoài**: IPs, storage, managed service quota và API vendor.

Một phép ước lượng làm rõ rủi ro:

\[
H = C_{\mathrm{safe}}-D_{\mathrm{predicted}}
\]

trong đó \(H\) là headroom, \(C_{\mathrm{safe}}\) là năng lực an toàn đã kiểm chứng và \(D_{\mathrm{predicted}}\) là nhu cầu dự kiến sau thay đổi trong cùng đơn vị/loại tải. **Headroom dương không bảo đảm thành công** nếu traffic có hot key, burst lớn, phân phối không đều hoặc một AZ còn bị lỗi.

### 6.3. Chi phí và quota không phải tiêu chí duy nhất

Trong sự cố, chi phí cloud tăng khi thêm tài nguyên có thể chấp nhận được để giảm thiệt hại lớn hơn, nhưng vẫn phải tuân thủ giới hạn ngân sách và quyền phê duyệt. Điều nguy hiểm hơn là tăng replica **vượt quota IP/node/database** rồi tạo pods pending, crash loop hoặc làm mất năng lực ở dịch vụ khác. Ghi rõ phần phụ thuộc và rủi ro trước khi mở rộng.

## 7. Dựa vào telemetry nào để chọn phương án?

### Nhóm số liệu tối thiểu

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| **Người dùng** | Tỉ lệ giao dịch hoàn tất, lỗi, p95/p99 và số request bị từ chối | Luồng chính đang tệ tới mức nào? |
| **Nhu cầu** | Original RPS, attempts/RPS, retry ratio, fan-out | Bao nhiêu tải là hợp lệ, bao nhiêu do khuếch đại? |
| **App** | CPU saturation, memory pressure, GC, request queue, in-flight, pod readiness | App có thật là bottleneck? |
| **Downstream** | DB/Redis/API QPS, connection pool, lock waits, I/O, quota và latency | Đích nhận thêm lời gọi còn sức không? |
| **Queue** | Enqueue/dequeue, consumer lag, oldest message age, DLQ | Thêm consumers giúp tiêu backlog hay chỉ đẩy lỗi xuống sâu hơn? |
| **Scaling** | Desired/ready replicas, pending pods, startup/warm-up time, HPA decisions | Lệnh scale có thực sự tạo năng lực sử dụng được chưa? |
| **Dữ liệu** | Idempotency, kết quả giao dịch chưa rõ, replication lag, số bản ghi sai/trùng | Tăng song song có phá tính đúng đắn không? |

### CPU thấp không loại trừ tình trạng quá tải

Một app chờ DB có thể dùng rất ít CPU dù request vẫn timeout. Autoscaler dựa **chỉ trên CPU** sẽ không tăng, hoặc nếu tăng theo số request mà không có admission control, nó có thể khiến DB chịu tải còn lớn hơn. Ngược lại, CPU cao do vòng lặp vô hạn hoặc retry có thể dẫn đến scale-out sai hướng.

### Queue dài không chứng minh nên thêm consumers

Consumer lag tăng vì consumer CPU-bound có thể hưởng lợi từ thêm worker. Nhưng nếu worker đang block chờ một API có quota, thêm worker làm số request tới API tăng và quota bị chạm nhanh hơn. Với queue partitioned, tăng số consumer **vượt số partition có thể xử lý song song** thường không tăng số partition được phân công. Với job có thứ tự nghiêm ngặt, cũng có giới hạn song song không thể phá.

### Autoscaling metrics có độ trễ

HPA, cluster autoscaler và các scaler khác thường quan sát chỉ số qua cửa sổ, reconcile định kỳ rồi chờ pod/node sẵn sàng. Có thể xuất hiện:

- **Scaling lag:** lưu lượng tăng nhanh hơn khả năng tạo pod mới.
- **Metric lag/missing data:** HPA quyết định trên dữ liệu cũ hoặc thiếu.
- **Thrashing:** vừa scale up vừa scale down theo tín hiệu nhiễu.
- **Warm-up pressure:** pod mới đồng thời khởi tạo cache, kết nối DB và kéo image.
- **Desired ≠ Ready ≠ Serving:** số replica mong muốn lớn hơn số thực tế đang phục vụ.

Trong sự cố, cần quan sát cả **thời gian từ quyết định đến khi thêm được throughput hữu ích**, không chỉ dòng sự kiện “scaled to N replicas”.

## 8. Cây quyết định: mở rộng hay giảm tải trước?

```mermaid
flowchart TD
    A["Luồng nghiệp vụ chính chậm/lỗi"] --> B["Đo demand, attempts, saturation, latency theo hop"]
    B --> C{"Tài nguyên thiếu nằm ở tầng định scale?"}
    C -->|Không rõ| D["Thu trace/metrics, giữ thay đổi nhỏ và cô lập rủi ro"]
    D --> B
    C -->|Không| E["Giảm retry, rate limit, tắt nhánh phụ, sửa nghẽn hạ nguồn"]
    C -->|Có| F{"Downstream/quota/dữ liệu chịu được tải tăng?"}
    F -->|Không| E
    F -->|Có| G["IC chọn mức scale và điều kiện dừng"]
    G --> H["Scale theo bước; kiểm tra Ready + Serving + downstream"]
    H --> I{"Completion tăng và hệ thống vẫn an toàn?"}
    I -->|Không| J["Dừng/giảm scale, chuyển phương án có kiểm chứng"]
    J --> B
    I -->|Có| K["Theo dõi ổn định, xử lý backlog, truyền thông"]
    K --> L["Sửa nguyên nhân, hiệu chỉnh capacity/runbook"]
```

Một số câu trả lời thực tế:

- **App CPU bão hòa, DB và quota còn headroom:** có thể tăng app replica hoặc CPU theo phạm vi kiểm soát.
- **App CPU thấp, DB lock wait và connection cao:** không ưu tiên thêm app; giảm concurrency, báo cáo nền hoặc retry, đồng thời điều tra DB.
- **Worker backlog dài, CPU worker cao, downstream khỏe:** có thể tăng worker tới mức tối đa hữu ích theo partition/job isolation.
- **Tăng worker khiến downstream 429/503:** thu hẹp concurrency, backpressure hoặc rate limit; không tiếp tục nhân worker.
- **Sự cố dữ liệu đang ghi sai:** ngăn nguồn gây hại và bảo vệ tính đúng đắn trước; scale không phải mục tiêu ưu tiên.

**Cây quyết định là khung suy luận, không tự động hóa thay vai trò IC.** Trong tình huống nghiêm trọng cần hành động nhanh, có thể scale phạm vi nhỏ với điều kiện giám sát rõ; không nhất thiết phải chờ biết mọi root cause. Nhưng phải ghi giả thuyết, rủi ro và quyền dừng nếu kết quả khác kỳ vọng.

## 9. Kết hợp scaling với những biện pháp giảm thiểu khác

Scaling hiếm khi là hành động duy nhất. Các biện pháp hỗ trợ thường có độ rủi ro thấp hơn trong lúc đánh giá capacity:

| Biện pháp | Khi kết hợp với scaling | Vì sao hữu ích |
|---|---|---|
| **Rate limiting / admission control** | Giới hạn yêu cầu được nhận khi tăng pod | Không để tổng số kết nối/hạ nguồn vượt ngân sách |
| **Load shedding** | Ưu tiên luồng chính khi vẫn thiếu headroom | Tránh mọi request cùng timeout; công bố phần bị từ chối |
| **Backpressure và bounded queue** | Khi thêm consumers hoặc tăng xử lý nền | Giữ tốc độ producer phù hợp downstream, tránh queue vô hạn |
| **Retry budget + timeout** | Khi retry đang khuếch đại tải | Giảm attempts không cần thiết, bảo vệ connection và deadline |
| **Circuit breaker** | Khi phụ thuộc đang thất bại | Ngăn lời gọi vô ích và tránh scale chỉ để xử lý các lỗi lặp lại |
| **Feature flag / degraded mode** | Khi chức năng phụ tranh tài nguyên | Bỏ fan-out không thiết yếu, giải phóng ngân sách cho luồng chính |
| **Drain/traffic shift** | Khi một nhóm replica/AZ bị lỗi cục bộ | Chuyển tải sang nơi còn capacity sau khi xác minh dữ liệu và phụ thuộc |
| **Tạm dừng batch/background jobs** | Khi job nền tranh DB, I/O, quota | Giảm tải tại điểm nghẽn; phải giám sát backlog và deadline |

Đừng chỉnh đồng thời quá nhiều tham số nếu không cần thiết; sẽ khó biết biện pháp nào tạo tác động. Nhưng nếu nguy cơ lỗi lan rộng hoặc sai dữ liệu đang tăng nhanh, IC có thể quyết định nhiều hành động phối hợp theo một kế hoạch có thứ tự và nhật ký rõ.

## 10. Quy trình Incident Command khi cân nhắc mở rộng tài nguyên

### Bước 1 — Xác nhận người dùng chịu tác động và mức nghiêm trọng

Incident Commander (IC) đánh giá theo thang SEV của tổ chức: tỷ lệ lỗi, chức năng chính, số người dùng/tenant/vùng, nguy cơ sai dữ liệu, độ kéo dài và tốc độ lan rộng. Technical lead trình bày nhu cầu gốc, attempts, saturation theo hop và phụ thuộc dùng chung. Không chỉ dựa vào một số “CPU 90%”.

### Bước 2 — Lập giả thuyết bottleneck và tác động scaling

Viết theo mẫu: **“Nếu tăng X từ A lên B, năng lực nào sẽ tăng, downstream nào nhận thêm tải, dấu hiệu thành công và thất bại là gì?”**

Ví dụ:

> “App worker CPU bão hòa và queue age tăng; service lưu trữ còn headroom. Tăng từ 8 lên 10 worker có thể tăng dequeue rate. Nếu storage 429 hoặc checkout p95 xấu đi, dừng tăng và giảm concurrency về mức trước.”

Ngược lại, “thêm worker vì queue dài” chưa phải một giả thuyết đủ an toàn.

### Bước 3 — Kiểm tra điều kiện trước thao tác

- **Năng lực đích:** downstream CPU/IOPS, DB connections, quota, API rate, phần tải của các dịch vụ khác, headroom và thời gian scale.
- **Khả năng chia việc:** partition, shard, distributed lock, idempotency, dữ liệu stateful và thứ tự xử lý.
- **Readiness:** phiên bản app, configuration, certificate, networking, service discovery, warm-up và khả năng nhận request thật.
- **Rủi ro thay đổi:** pending pods, autoscaler conflict, chi phí, quota và khả năng làm bão hòa chung node/AZ.
- **Đường dừng/hoàn tác:** giá trị replica/quota cũ, cách drain an toàn, tác động của giảm pod tới job đang chạy và giao dịch chưa ACK.

Nếu chưa có bằng chứng downstream đủ capacity, cân nhắc **giảm tải/quota tại nguồn trước**. Thao tác “scale” với một phụ thuộc stateful cần tham vấn owner dữ liệu khi có nguy cơ chuyển writer, replication lag hoặc split-brain.

### Bước 4 — Chốt vai trò, phạm vi và điều kiện dừng

**IC** quyết định mục tiêu, phạm vi, thứ tự thay đổi, thời điểm xem xét, kênh truyền thông và ai cho phép tiếp tục. **Technical lead/on-call** tính capacity, kiểm tra công cụ điều khiển và đo trước/sau. **Communications lead** cập nhật người dùng/bên liên quan về mức suy giảm và tiến trình. Chuyên gia dữ liệu/bảo mật/nghiệp vụ hỗ trợ các thao tác có tác dụng phụ đáng kể.

Ghi trong incident log **số replica/CPU/memory/concurrency/quota cũ và mới, policy autoscaling hiện có, phiên bản, người thao tác, timestamp, giả thuyết và tiêu chí dừng**. Nếu hệ thống có autoscaler, quyết định scale thủ công phải tính tới khả năng controller tự ghi đè giá trị mong muốn; không cạnh tranh liên tục với controller.

### Bước 5 — Scale theo bậc khi rủi ro cho phép

Ví dụ minh họa: tăng một nhóm app từ 12 lên 15 replica, theo dõi xem 15 pod **Ready và thực sự phục vụ** chưa; đo năng lực/latency, DB connection và tỷ lệ giao dịch hoàn tất. Sau khi có bằng chứng, mới cân nhắc tăng thêm. Các con số này **không phải mức tăng chuẩn** cho mọi sự cố.

Nếu có nguy cơ ghi sai dữ liệu hoặc hạ nguồn đang sập, bước ưu tiên có thể là **chặn hoặc giảm yêu cầu nguy hiểm**, không phải thử thêm một nhóm pod với traffic thật.

### Bước 6 — Đo đầu cuối và chọn giữ, dừng hoặc điều chỉnh

Ở mỗi bước:

1. **Scale có hiệu lực?** Replica desired/ready/serving, CPU, memory, startup latency, lỗi readiness.
2. **Thông lượng hữu ích có tăng?** Request/transaction gốc được hoàn tất đúng, p95/p99 và lỗi người dùng có cải thiện?
3. **Tải được đẩy đi đâu?** QPS, connection, lock wait, API 429/503, queue và retry của downstream thay đổi thế nào?
4. **Độ đúng có bị ảnh hưởng?** Job duplicate, mất/thứ tự message, giao dịch chưa rõ, cache dữ liệu cũ.
5. **Có chạm ngưỡng dừng?** Nếu downstream tăng lỗi hoặc completion không cải thiện, dừng mở rộng và đánh giá giảm lại/đổi phương án.

Không vội scale down bằng cách kill tất cả pod mới nếu chúng đang giữ giao dịch dài hoặc message chưa ACK; **drain và xử lý lease/transaction** theo runbook. Đôi khi giữ số replica mới trong thời gian ngắn nhưng siết concurrency an toàn hơn một lần scale down đột ngột.

### Bước 7 — Truyền thông và khôi phục lâu dài

Thông báo mức khôi phục bằng **tác động khách hàng**: “checkout đã ổn định trong cửa sổ quan sát nhưng chức năng xuất báo cáo vẫn bị giới hạn”, thay vì “đã tăng lên 30 pods”. Sau khi nguyên nhân được xử lý, quyết định số replica thường trực, autoscaler threshold, quota, load test và tài liệu runbook. Ghi hậu quả còn tồn (queue, phiên giao dịch dở, chi phí hoặc dữ liệu chưa đối soát) và bàn giao cho ca trực tiếp theo.

## 11. Tình huống A: mở rộng checkout làm database tệ hơn

**Bối cảnh giả định:** Checkout API chạy 16 pod. Giờ cao điểm, tỉ lệ HTTP 5xx tăng; dashboard cho thấy số request chờ trong app tăng, vì vậy một người đề nghị scale ngay lên 40 pod. Database writer đang có connection cao, transaction lock wait tăng và retry sau timeout.

| Mốc giả định | Dữ kiện | Quyết định và kết quả cần kiểm chứng |
|---|---|---|
| 11:02 | Checkout p95 từ 450 ms tăng lên 4 giây; tỷ lệ đơn hợp lệ hoàn tất giảm | Mở sự cố, xác định tác động nghiệp vụ |
| 11:05 | CPU app chỉ 35%; DB pool gần giới hạn, lock wait tăng | App CPU không phải điểm nghẽn chính |
| 11:07 | Attempts/đơn tăng từ gần 1 lên 2,4 do retry trên timeout | Có tải khuếch đại từ chính cơ chế phục hồi |
| 11:10 | IC tạm hoãn mở thêm pod, giới hạn retry và concurrency theo policy đã thử nghiệm | Ngăn làm DB chịu thêm tải |
| 11:12 | Giảm report job tranh DB; theo dõi DB connection và transaction lock | Cô lập nguồn tải thứ yếu |
| 11:18 | Retry ratio và lock wait giảm, tỷ lệ đơn hợp lệ hoàn tất cải thiện | Có bằng chứng phương án giảm tải tác động |
| Sau ổn định | Điều tra query/lock, giới hạn connection toàn cụm, kiểm thử với nhiều pod | Sửa nguyên nhân và ngăn scale amplification |

**Phân tích:** nếu scale từ 16 lên 40 mà mỗi pod có 30 connection tối đa, trần pool của riêng checkout tăng từ 480 lên 1.200. Điều đó **có thể** đẩy thêm kết nối tới DB vốn đang sát giới hạn, trong khi CPU app còn nhàn. Trong tình huống này, đánh giá bottleneck trước khi mở rộng là quan trọng hơn tăng số replica.

Không nên kết luận “scale luôn xấu”: sau khi DB được bảo vệ và app trở thành điểm nghẽn mới, tăng pod có thể lại hữu ích. Quyết định thay đổi khi bằng chứng thay đổi.

## 12. Tình huống B: scale app CPU-bound thật sự giúp giảm tác động

**Bối cảnh giả định:** Dịch vụ render PDF hóa đơn chạy các tác vụ độc lập, mỗi job CPU-heavy. Hàng đợi bền vững có nhiều job chờ; worker CPU gần trần, mỗi worker ổn định 10 job/phút. Dịch vụ lấy dữ liệu và lưu tệp không bị bão hòa, không có khóa toàn cục; mỗi job có định danh và chống ghi trùng.

Các số liệu dưới đây là ví dụ để phân tích:

| Bước | Quan sát | Hành động |
|---|---|---|
| Trước | 8 worker, khoảng 80 job/phút; enqueue 120 job/phút | Backlog tăng 40 job/phút, cần thêm công suất hoặc giảm nguồn phát |
| Kiểm tra | Storage API còn headroom, queue/partition có thể chia việc, quota CPU còn | Scale-out có cơ sở |
| Thử | Tăng lên 10 worker; đo completion, CPU, storage errors và backlog | Kỳ vọng khoảng 100 job/phút nếu hiệu năng gần tuyến tính |
| Tiếp | Nếu không có tác dụng phụ, tăng theo bậc đến mức xử lý vượt enqueue | Cần \(\mu>\lambda\) mới dọn được backlog |
| Sau | Theo dõi oldest message age, DLQ và tính đúng đắn tệp xuất | Xác minh nghĩa vụ hoàn thành chứ không chỉ dequeue |

**Phân tích:** scale có ích vì bottleneck là CPU của worker và công việc có thể xử lý song song. Nhưng nếu tăng lên 12 worker chỉ cân bằng với enqueue 120 job/phút, backlog cũ **không giảm** khi tải tiếp tục không đổi. Muốn tiêu backlog cần công suất xử lý ròng vượt tốc độ nhận; vẫn phải giữ giới hạn quota storage.

## 13. Tình huống C: thêm consumer không tăng throughput

Một stream có 8 partition; hiện có 8 consumers thuộc cùng consumer group và thứ tự trong mỗi partition phải được giữ. Backlog tăng, on-call đề nghị 32 consumers.

Khi partition assignment cho phép tối đa một consumer trong group xử lý một partition tại một thời điểm, thêm consumers từ 8 lên 32 thường để nhiều consumer **không có partition được phân công**; thông lượng không tự tăng bốn lần. Nếu downstream cũng đang rate limit, tăng concurrency bên ngoài partition không giải quyết được điểm nghẽn.

Nên kiểm tra:

1. Consumer lag **theo partition**: có một hot partition hay mọi partition đều chậm?
2. Thời gian xử lý từng message, CPU và request tới downstream.
3. Có thể tối ưu handler, giảm tải không thiết yếu hoặc điều chỉnh partitioning trong kế hoạch kiến trúc lâu dài không?
4. Nếu đổi partition count, có hậu quả về phân bố key, ordering và semantics của hệ thống không?
5. Backlog age và retention có còn đủ thời gian để xử lý an toàn không?

Không tự thay đổi partition hoặc chia một key thành nhiều đường xử lý trong sự cố nếu điều đó phá thứ tự giao dịch.

## 14. Tình huống D: chuyển region và thêm replica nhưng writer vẫn là điểm nghẽn

Giả sử Region A gặp lỗi network ở tầng ứng dụng. Region B có app replica dự phòng, nhưng tất cả request ghi từ A và B vẫn đi tới **một database writer** hoặc cùng một quota API bên ngoài. Chuyển traffic sang B có thể hợp lý nếu A thật sự hỏng và B còn năng lực, nhưng thêm nhiều app replica ở B **không** tăng năng lực writer.

Nếu region B còn cold cache và tất cả app mới đồng thời tải thông tin từ database, sẽ có nguy cơ thundering herd. Nếu database writer cũng gặp lỗi ở A, chỉ đổi traffic HTTP tới B có thể làm request được nhận nhưng không hoàn thành. Trước khi failover, kiểm tra routing, data replication, writer ownership, khả năng tránh split-brain và giới hạn vùng đích theo runbook chuyên biệt.

**Điểm học:** mức độ cô lập phải dựa trên failure domain thực, không chỉ topology của lớp ứng dụng. Trong một số trường hợp, tạm từ chối ghi và phục vụ đọc đã kiểm chứng an toàn hơn việc mở thêm capacity HTTP nhưng trả kết quả sai.

## 15. Mã giả đánh giá ngân sách downstream

Đây là công cụ **minh họa cho tư duy trước thay đổi**, không phải bộ tự động quyết định scaling trong production. Số liệu đầu vào phải được xác minh bằng telemetry thực:

```python
def evaluate_scale_plan(
    current_replicas,
    proposed_replicas,
    pool_size_per_replica,
    other_db_connections,
    safe_db_connection_budget,
    observed_user_rps,
    downstream_calls_per_request,
    attempts_per_call,
    downstream_safe_qps,
):
    # Trần cấu hình, không phải số connection thực tế tại mọi thời điểm.
    potential_db_connections = (
        proposed_replicas * pool_size_per_replica
        + other_db_connections
    )

    # Lượng lời gọi dự kiến khi các request đều được phục vụ.
    predicted_downstream_qps = (
        observed_user_rps
        * downstream_calls_per_request
        * attempts_per_call
    )

    return {
        "replica_increase": proposed_replicas - current_replicas,
        "potential_connections": potential_db_connections,
        "connection_budget_at_risk": (
            potential_db_connections > safe_db_connection_budget
        ),
        "predicted_downstream_qps": predicted_downstream_qps,
        "downstream_capacity_at_risk": (
            predicted_downstream_qps > downstream_safe_qps
        ),
    }
```

Hàm chỉ đánh dấu **nguy cơ theo phép tính đơn giản**. Một kế hoạch an toàn còn cần phân phối tải, pool lazy, connection reuse, warm-up, burst, tail latency, lock, hot partition, retry ở nhiều tầng, readiness, SLO và tính đúng đắn giao dịch. Không được dùng một cờ Boolean làm căn cứ phê duyệt failover database hoặc scaling một hệ thống stateful.

## 16. Mẫu runbook đánh giá scaling trong sự cố

Mẫu YAML dưới đây là **khung ghi quyết định**, không phải cấu hình tự thực thi của Kubernetes, cloud provider hay autoscaler cụ thể. Các ngưỡng phải lấy từ load test và năng lực thực tế.

```yaml
incident_id: "INC-EXAMPLE-810"
service: "checkout"
phase: "impact_mitigation"
chapter: "Giảm thiểu tác động"
decision:
  incident_commander: "IC ca trực"
  technical_owner: "On-call Checkout"
  database_owner: "On-call Data Platform"
  communications_owner: "Communications lead"
impact:
  user_journey: "Checkout và xác nhận đơn hợp lệ"
  observed: "p95/5xx tăng, completed transactions giảm"
  data_integrity_risk: "Đối soát trạng thái giao dịch chưa rõ"
scaling_proposal:
  target: "Checkout application replicas"
  before: "Ghi desired/ready/serving và phiên bản hiện tại"
  after: "Mức tăng đã kiểm chứng qua capacity"
  scope: "Một vùng / một nhóm replica được đánh giá"
  reason: "Giả thuyết CPU app thiếu, kiểm chứng bằng trace/metrics"
preflight:
  demand: "Original RPS, attempts per request, peak và phân lớp giao dịch"
  app: "CPU/memory, in-flight, queue wait, startup/readiness"
  downstream: "DB connection, QPS, lock wait, Redis/API quota, headroom"
  workload: "Fan-out, concurrency, cache miss, idempotency"
  infrastructure: "Node/quota/IPs, autoscaler state và thời gian warm-up"
  data: "Không gây mất/trùng giao dịch, không phá writer ownership"
expected_effect:
  - "Serving replicas tăng theo phạm vi đã chốt"
  - "Completed valid transactions và độ trễ đầu cuối cải thiện"
  - "DB/quota/queue downstream vẫn trong giới hạn"
stop_conditions:
  - "Downstream saturation, 429/503 hoặc lock wait tăng nguy hiểm"
  - "User success rate không cải thiện dù replica đã Ready"
  - "Xuất hiện dữ liệu sai, duplicate hoặc job thất bại"
  - "Cold start gây tăng đột biến đến database"
failure_response:
  - "Ngừng tăng, đánh giá lại bottleneck"
  - "Giảm concurrency/rate, drain replica khi an toàn"
  - "Chọn giảm chức năng phụ hoặc cô lập nguồn tải"
validation:
  - "Desired/ready/serving replicas và thời gian có hiệu lực"
  - "Original requests vs attempts, tỉ lệ hoàn tất nghiệp vụ"
  - "p95/p99, errors, từ chối có chủ đích"
  - "DB/queue/third-party quotas và load theo vùng"
  - "Đối soát giao dịch chưa rõ, duplicate/missing"
remaining_impact: "Ghi rõ chức năng, vùng, tenant còn suy giảm"
review_at: "Mốc do IC ấn định và khi bàn giao ca"
restoration:
  - "Sửa nguyên nhân điểm nghẽn và retry amplification"
  - "Điều chỉnh autoscaling/capacity theo kết quả load test"
  - "Scale down có drain/checkpoint và giám sát khi an toàn"
follow_up:
  - "Thêm dashboard downstream capacity và retry"
  - "Diễn tập scale under failure, kiểm tra quota/cold cache"
  - "Cập nhật runbook và postmortem không đổ lỗi"
```

Trong runbook production cần liên kết tới dashboard, cách thay đổi replica/resource/quota, quyền vận hành, policy autoscaling, hình thức rollback, thời gian khởi động và từng điều kiện dừng. **Không lưu secret, token hoặc thông tin khách hàng** trực tiếp trong nhật ký.

## 17. Xác nhận scaling có giảm tác động thật không?

Sau khi tăng tài nguyên, phải xác minh bằng **ba lớp bằng chứng**, trong một cửa sổ đủ đại diện cho cơ chế lỗi:

| Lớp | Bằng chứng phù hợp | Dấu hiệu thất bại |
|---|---|---|
| **Thay đổi đã có hiệu lực** | Replica Ready và thực sự phục vụ, requests phân phối hợp lý, capacity được tăng | HPA tăng desired nhưng pods Pending/CrashLoop, hoặc vừa Ready đã bị loại khỏi tuyến |
| **Điểm nghẽn đã được cải thiện** | Queue wait/in-flight tại lớp đang thiếu giảm; downstream còn headroom | Chỉ số app đẹp hơn nhưng DB/Redis/third-party quota xấu đi |
| **Luồng nghiệp vụ đã phục hồi** | Completed valid transactions, lỗi, p95/p99 và dữ liệu đúng được xác minh | 5xx giảm do request bị từ chối, timeout bị bỏ khỏi mẫu, hay giao dịch bị xác nhận giả |

Các lớp số liệu có thể khác nhau: lượng traffic đến một pod giảm nhờ phân phối sang nhiều pod, nhưng **tổng QPS vào DB tăng**. Vì vậy, chỉ nhìn CPU trung bình trên app sau scaling là không đủ. Cũng cần kiểm tra người dùng ở tenant/zone khác có bị ảnh hưởng bởi cạnh tranh tài nguyên chung hay không.

### Ngưỡng dừng và cách hoàn tác

Nếu replica đã phục vụ mà completed transactions không tăng, hoặc downstream bắt đầu 429/503, connection chạm giới hạn, lock wait tăng mạnh, IC nên **dừng tăng** và xem xét phương án bảo vệ upstream/downstream. Quay về giá trị cũ không được thực hiện mù quáng:

- Pod đang xử lý request dài hoặc job có lease cần được drain/checkpoint đúng.
- Giảm replica quá nhanh có thể làm mọi request quay vào ít pod còn lại và gây nghẽn mới.
- Quota/concurrency bị đổi cùng scaling cần được khôi phục có thứ tự.
- Một số lỗi dữ liệu đã phát sinh không tự biến mất khi số pod giảm.

Giữ khả năng hoàn tác nhưng chỉ thực hiện khi **an toàn ở trạng thái hiện tại**. Nếu điểm nghẽn gốc còn đó, hạ tầng mới được duy trì tạm thời có thể cần đi kèm rate limit trong lúc sửa lỗi lâu dài.

## 18. Truyền thông và bàn giao

Thông báo cho người dùng/bên liên quan nên mô tả **kết quả**, không chỉ hành động kỹ thuật. Ví dụ nội bộ trong giai đoạn thay đổi:

> “Checkout đang chịu độ trễ cao và tỷ lệ giao dịch thất bại tăng. Đội ứng trực đang đánh giá mở rộng tầng ứng dụng, đồng thời xác minh năng lực database và giới hạn kết nối để tránh khuếch đại quá tải. Chưa xác nhận khôi phục. Bản cập nhật tiếp theo theo mốc Incident Commander.”

Sau khi đã xác minh:

> “Tỷ lệ giao dịch checkout hoàn tất đã cải thiện và độ trễ đang ở mức chấp nhận trong cửa sổ quan sát hiện tại. Một số công việc báo cáo nền vẫn đang được giới hạn để bảo vệ tài nguyên dữ liệu. Chúng tôi tiếp tục giám sát database, hàng đợi và tính đúng đắn giao dịch trước khi khôi phục đầy đủ.”

**Không hứa thời hạn khôi phục thiếu cơ sở.** Khi đổi ca, bàn giao rõ replica/nguồn lực trước–sau, policy autoscaler, giả thuyết, biểu đồ trước/sau, downstream headroom, trạng thái backlog, ngưỡng dừng, owner và thời gian đánh giá lại.

## 19. Phục hồi và phòng tránh lặp lại

Khi sự cố ổn định:

1. **Sửa nguồn gây nghẽn**, chẳng hạn query/lock, retry, cache miss, burst startup hoặc quota/phân vùng không đều.
2. **Đánh giá lại capacity model** với workload đại diện; tách demand gốc khỏi attempts và kiểm thử khi phụ thuộc lỗi một phần.
3. **Hiệu chỉnh autoscaling**: metric thích hợp, vùng an toàn, giới hạn min/max, thời gian ổn định và cơ chế readiness/warm-up.
4. **Thiết kế bulkhead và connection budgets** để app không thể đẩy tổng connection/concurrency vượt hạ nguồn.
5. **Kiểm thử khôi phục** với queue backlog, cache lạnh, node pending, AZ mất một phần và traffic failover.
6. **Scale down có kiểm soát** sau khi xác nhận tải giảm, tác vụ còn chạy được drain và luồng chính giữ ổn định.
7. **Ghi postmortem không đổ lỗi** về lý do cảnh báo chưa phát hiện điểm nghẽn, vì sao autoscaler có thể phản ứng sai, thiếu runbook/capacity evidence và những thay đổi cần người chịu trách nhiệm.

Một action item tốt không chỉ là “tăng max replica”: chẳng hạn “thử tải với 2x request gốc và dependency DB bị giới hạn 50% capacity; xác minh retry attempts, pool connection toàn cụm và load shedding giữ checkout hoàn tất đúng trong giới hạn chấp nhận”. Mức thử phải được lựa chọn từ SLO, khả năng thực và mục tiêu phục hồi của dịch vụ.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Hệ quả | Cách làm đúng |
|---|---|---|
| “CPU app cao thì cứ thêm pod.” | CPU có thể cao do retry/bug; DB có thể nghẽn trước | Kiểm tra profile, success rate và downstream headroom |
| “App CPU thấp thì không thể quá tải.” | App có thể đợi DB/network trong khi thread/connection đã cạn | Đo latency theo hop, queue và pool saturation |
| “Thêm worker chắc chắn giảm queue.” | Bị giới hạn partition, lock hoặc downstream quota | So sánh enqueue/dequeue, partition lag và công suất ròng |
| “Tăng connection pool đồng nghĩa DB xử lý nhanh hơn.” | Thêm contention và lỗi vượt connection limit | Cân đối pool/concurrency toàn cụm với DB capacity |
| “Replicas Ready nghĩa là năng lực đã tăng tương ứng.” | Cache lạnh, chưa có traffic, còn lỗi dependency | Đo serving replicas và thông lượng hoàn tất |
| “Autoscaler tăng replica nên tác động đang giảm.” | Desired replica có thể Pending, tải đã khuếch đại | Đo end-to-end outcome và saturation trước/sau |
| “Có quota node thì downstream cũng dư sức.” | DB, storage, bên thứ ba có quota độc lập | Lập ngân sách theo chuỗi phụ thuộc |
| “Scale out sửa được hot shard.” | Các request vẫn dồn vào một partition hoặc khóa | Giải quyết phân bố dữ liệu, rate limit và contention |
| “Scale xong là sự cố hoàn tất.” | Lỗi gốc, backlog và tác động dữ liệu còn tồn | Kiểm chứng người dùng, đối soát và làm postmortem |
| “Scale down ngay để tiết kiệm chi phí.” | Rớt request/job và tái tạo quá tải | Drain, theo dõi tải và điều chỉnh có giới hạn |

## 21. Bài tập tình huống

**Tình huống A — Tăng replica có giúp không?** API có 12 pod, CPU trung bình chỉ 30% nhưng timeout tăng. DB writer có 95% connection đang dùng, lock wait tăng. On-call đề xuất 30 pod vì lượng request chờ cao.

*Gợi ý:* Năng lực thiếu có vẻ nằm ở DB hoặc đường gọi DB, không phải CPU app. Thêm pod có thể làm connection và retry tăng. Cần xem traces, phân loại lock/query, giới hạn concurrency và nguồn tải; chỉ scale app khi downstream có headroom hoặc bottleneck đã thay đổi.

**Tình huống B — CPU-bound nhưng storage quota.** Tám worker xử lý ảnh có CPU 100% và backlog lớn; storage API đang ở 85% quota. Đội muốn tăng ngay lên 24 worker.

*Gợi ý:* Scaling worker có khả năng giúp CPU, nhưng storage quota có thể bị vượt. Tính dự kiến số lời gọi/storage IOPS sau tăng, cân nhắc từng bước kèm rate limit/concurrency, cache và cảnh báo 429. Giữ khả năng pause và kiểm tra thời hạn xử lý ảnh.

**Tình huống C — Ứng dụng scale nhưng database connection tăng vọt.** Mỗi pod có pool tối đa 25 connection; từ 20 tăng lên 36 pod, còn 150 connection từ service khác. DB có ngưỡng an toàn 800 connection.

*Gợi ý:* Trần tiềm năng là \(36\times25+150=1.050\) connection, vượt ngưỡng 800. Điều đó chưa chứng minh kết nối thực sẽ đạt 1.050, nhưng kế hoạch cần giới hạn tổng pool, kiểm tra connection reuse, số đang mở và DB headroom trước khi mở rộng.

**Tình huống D — Consumer scale vượt partition.** Một queue phân vùng có 6 partition, hiện 6 consumers trong group; backlog tăng vì một partition chứa hot key. Đội muốn nâng lên 20 consumers.

*Gợi ý:* Thêm consumer vượt số partition thường không giúp xử lý song song trong cùng group; hot partition vẫn còn. Kiểm tra lag theo partition, key distribution, handler, downstream bottleneck và phương án rate limit/tách key theo hợp đồng thứ tự.

**Tình huống E — HPA “thành công” trên dashboard.** HPA tăng desired replicas từ 10 lên 30. 15 pod đang Pending vì thiếu IP, 5 pod đang warm-up; DB 429 tăng và tỷ lệ checkout thành công không đổi.

*Gợi ý:* Desired replicas không phải năng lực đã sẵn sàng. Giải quyết quota/scheduling và bảo vệ downstream trước khi tăng thêm. Đo ready/serving, attempts và outcome; cân nhắc giảm tải phụ hoặc hạn chế ingress để bảo vệ checkout.

**Tình huống F — Scale có hiệu quả nhưng có nên đóng sự cố?** Tăng CPU cho API giúp p95 giảm, giao dịch chính phục hồi. Tuy nhiên 40.000 job báo cáo còn chờ và một số kết quả thanh toán chưa được đối soát.

*Gợi ý:* Có thể báo **luồng chính đã giảm tác động/khôi phục trong cửa sổ hiện tại**, chưa tuyên bố mọi dịch vụ được khôi phục đầy đủ. Cần xử lý backlog theo deadline, đối soát trạng thái thanh toán, duy trì owner và theo dõi sau scale.

## 22. Checklist thực hành trong ca trực

**Trước khi scale**

- [ ] Xác định luồng người dùng bị ảnh hưởng, mức nghiêm trọng và nguy cơ sai dữ liệu.
- [ ] Đo demand gốc, attempts/retry, latency theo hop, queue/in-flight, CPU/RAM và điểm bão hòa.
- [ ] Xác nhận bottleneck nằm ở tầng định tăng CPU/replica/worker.
- [ ] Kiểm tra headroom của DB, cache, queue, API bên thứ ba, quota và failure domain.
- [ ] Tính fan-out, pool connection tối đa, tải dự kiến và cold-start amplification.
- [ ] Kiểm tra dữ liệu/stateful, thứ tự, idempotency, partition và năng lực chia việc.
- [ ] Ghi số liệu cấu hình trước, owner, ngưỡng dừng, quy trình drain/rollback và mốc IC kiểm tra lại.

**Sau khi scale**

- [ ] Xác minh desired/ready/serving replicas và workload thật đã được phân phối.
- [ ] Đo tỉ lệ hoàn tất giao dịch hợp lệ, p95/p99, lỗi và các request bị từ chối.
- [ ] Theo dõi downstream QPS, connection, lock wait, API quota, retry và queue age.
- [ ] Dừng tăng khi có dấu hiệu khuếch đại hoặc không cải thiện outcome; chuyển phương án khi cần.
- [ ] Đối soát giao dịch và tác vụ tồn, theo dõi tính đúng đắn và phần suy giảm còn lại.
- [ ] Truyền thông, bàn giao trạng thái và mốc đánh giá lại; không tuyên bố đã sửa tận gốc khi mới tăng capacity.
- [ ] Khi ổn định, scale down an toàn, cải tiến autoscaler, capacity model, runbook và postmortem.

## Ghi nhớ

**Mở rộng tài nguyên chỉ hữu ích nếu nó tăng năng lực của điểm nghẽn thực và các phụ thuộc còn đủ sức nhận tải.** Nhiều replica có thể tăng CPU xử lý, nhưng cũng có thể tăng kết nối database, fan-out, retry, cache miss hoặc tải tới quota dùng chung. Vì vậy, câu hỏi cần đặt không phải “có tăng được số pod không?” mà là **“số giao dịch hợp lệ hoàn tất có tăng mà không làm hại downstream và dữ liệu không?”**

Trong Incident Command, hãy đo demand gốc và tác dụng khuếch đại, chọn biện pháp theo bottleneck, kiểm tra headroom toàn tuyến, scale theo bước khi an toàn và xác nhận kết quả người dùng. Sau sự cố, xử lý nguyên nhân, backlog và nợ vận hành, cập nhật runbook, diễn tập cùng postmortem không đổ lỗi để lần mở rộng tiếp theo là quyết định có bằng chứng thay vì phản xạ.
