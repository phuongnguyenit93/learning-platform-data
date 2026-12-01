# Bố trí tài nguyên theo miền lỗi phù hợp yêu cầu dịch vụ

Một dịch vụ có nhiều máy chủ hoặc nhiều bản sao chưa chắc có khả năng chịu lỗi. Nếu các bản sao cùng nằm trên một node, cùng dùng một nguồn điện, một tuyến mạng hoặc một vùng triển khai, một sự cố chung vẫn có thể làm tất cả ngừng hoạt động. Bố trí tài nguyên theo miền lỗi (failure domain) giúp giới hạn phạm vi ảnh hưởng và duy trì dịch vụ khi một phần hạ tầng gặp sự cố.

Quyết định placement cần bắt đầu từ yêu cầu chất lượng và phục hồi của dịch vụ: SLO availability, latency, throughput, RTO, RPO, mức độ quan trọng của dữ liệu và chi phí gián đoạn. Từ đó, nhóm xác định loại lỗi cần chịu được, chọn miền lỗi phù hợp, phân bố compute, storage và network, sau đó kiểm chứng bằng thử nghiệm. Không có một topology duy nhất phù hợp cho mọi dịch vụ; mức dự phòng cần tương xứng với tác động của sự cố và khả năng vận hành thực tế.

## 1. Miền lỗi là gì?

**Miền lỗi (failure domain)** là một nhóm tài nguyên có thể cùng bị ảnh hưởng bởi một nguyên nhân hoặc sự kiện lỗi. Nếu một sự cố làm mất toàn bộ tài nguyên trong nhóm đó, mọi workload phụ thuộc vào nhóm có thể đồng thời bị gián đoạn.

Các miền lỗi thường gặp gồm:

- **Process/container:** tiến trình, container hoặc pod có thể dừng do lỗi ứng dụng, OOM hoặc restart.
- **Node/host:** máy vật lý hoặc máy ảo, hypervisor, kernel, local disk hay nguồn điện của host.
- **Rack hoặc cụm thiết bị:** switch top-of-rack, nguồn điện, hệ thống làm mát hoặc thiết bị mạng dùng chung.
- **Availability Zone (AZ):** một khu vực hạ tầng độc lập tương đối trong một region; sự cố điện, mạng hoặc vận hành có thể ảnh hưởng nhiều tài nguyên trong zone.
- **Region:** khu vực địa lý có hạ tầng và control plane riêng; sự cố diện rộng, lỗi cấu hình hoặc mất kết nối liên vùng có thể ảnh hưởng toàn region.
- **Cloud account/project/subscription:** ranh giới quản trị và quota; lỗi quyền, chính sách, khóa tài khoản hoặc thao tác quản trị có thể ảnh hưởng nhiều workload.
- **Network path và dịch vụ nền tảng:** DNS, NAT gateway, load balancer, identity provider, KMS, secret manager hoặc control plane có thể là điểm lỗi chung dù compute được phân bố ở nhiều nơi.

Miền lỗi có thể lồng nhau. Một pod nằm trên node, node thuộc một rack, rack nằm trong một zone và zone thuộc một region. Một dịch vụ chỉ phân tán pod qua nhiều node nhưng các node cùng nằm trong một zone mới giảm rủi ro node-level; nó chưa giảm được rủi ro zone-level.

### Miền lỗi vật lý và miền lỗi logic

Miền lỗi vật lý liên quan đến phần cứng, điện, mạng, cơ sở hạ tầng và vị trí địa lý. Miền lỗi logic liên quan đến tài khoản, cluster, namespace, quota, control plane, cấu hình, quyền và dịch vụ nền tảng.

Hai workload có thể nằm ở hai AZ nhưng vẫn chia sẻ một tài khoản quản trị, một DNS zone, một KMS key hoặc một pipeline triển khai. Khi một thay đổi sai được áp dụng ở cấp dùng chung, cả hai AZ có thể cùng bị ảnh hưởng. Vì vậy, đánh giá placement cần xét cả vị trí vật lý và các phụ thuộc logic có phạm vi tác động lớn.

## 2. Bắt đầu từ yêu cầu dịch vụ và kịch bản lỗi

Trước khi chọn số node, số zone hoặc region, hãy xác định dịch vụ cần tiếp tục làm gì khi một miền lỗi. Một số câu hỏi định hướng:

- Mức availability và latency nào cần được duy trì khi mất một node hoặc một AZ?
- Dịch vụ có cần tiếp tục xử lý giao dịch khi một region không khả dụng không?
- Dữ liệu đã xác nhận được phép mất tối đa bao nhiêu? RPO được đặt theo nghiệp vụ nào?
- Dịch vụ cần khôi phục trong bao lâu? RTO có tính thời gian phát hiện, quyết định, chuyển đổi và xác minh không?
- Có thể chấp nhận suy giảm chức năng, giảm throughput hoặc từ chối một số request trong lúc phục hồi không?
- Tải cực đại trong tình huống mất miền lỗi là bao nhiêu? Các zone còn lại có đủ capacity không?
- Có phụ thuộc dùng chung nào khiến phương án dự phòng cùng thất bại không?
- Mức chi phí và độ phức tạp vận hành nào được chấp nhận?

Nên chuyển các câu trả lời thành kịch bản cụ thể, chẳng hạn:

| Kịch bản | Kết quả mong muốn | Chỉ số cần kiểm tra |
|---|---|---|
| Một process hoặc pod lỗi | Traffic chuyển sang instance khỏe; request lỗi nằm trong ngưỡng | Thời gian phát hiện, số request lỗi, readiness và restart |
| Một node mất hoàn toàn | Workload được chạy trên node khác; capacity còn đủ | Thời gian reschedule, quota, CPU/RAM và latency |
| Một AZ mất kết nối | Các AZ còn lại duy trì chức năng quan trọng | Availability, p95/p99, failover time, capacity sau sự cố |
| Một region mất | Chuyển sang region dự phòng theo DR plan hoặc chấp nhận gián đoạn trong RTO | RTO/RPO, consistency, DNS/traffic switch và dữ liệu phát sinh |
| Một dịch vụ nền tảng chung lỗi | Dịch vụ tiếp tục ở chế độ đã thiết kế hoặc phục hồi có kiểm soát | Blast radius, alert, fallback, quyền khẩn cấp và runbook |

Không nên thiết kế theo một giả định mơ hồ như “hạ tầng phải có HA”. Cần chỉ rõ HA ở cấp nào, với loại lỗi nào, trong phạm vi dịch vụ nào và mức chất lượng nào phải được duy trì.

## 3. Chọn cấp độ phân bố tài nguyên

### Dự phòng trong một node hoặc một host

Nhiều process hoặc container trên cùng node có thể giúp tách biệt lỗi tiến trình, nhưng không bảo vệ trước lỗi node, kernel, host hoặc nguồn điện. Đây có thể là mức phù hợp cho workload ít quan trọng hoặc thành phần stateless có thể khởi động lại nhanh, nhưng không nên được xem là dự phòng độc lập cho dịch vụ cần chịu lỗi hạ tầng.

### Phân bố qua nhiều node

Chạy nhiều instance trên các node khác nhau giúp chịu lỗi một host. Cần kiểm tra scheduler có thực sự phân bố replica, node pool có failure mode chung hay không và các instance có chia sẻ local storage hoặc network path đơn lẻ không.

Trong Kubernetes, có thể dùng pod anti-affinity, topology spread constraints, node labels và taints/tolerations để kiểm soát placement. Cấu hình phải phù hợp với số node, nhãn topology, điều kiện scheduling và khả năng cung cấp tài nguyên. Một policy quá chặt có thể khiến pod không được schedule khi cluster thiếu node phù hợp.

### Phân bố qua nhiều Availability Zone

Multi-AZ giúp giảm ảnh hưởng của sự cố giới hạn trong một zone. Workload, load balancer và storage cần được cấu hình để không tập trung vào cùng một AZ. Nhóm phải kiểm tra kết nối liên vùng, độ trễ replication, chi phí network, quota và khả năng chịu tải khi một zone mất.

Multi-AZ thường phù hợp với dịch vụ cần duy trì availability trong region. Tuy nhiên, nó không bảo vệ trước sự cố toàn region, lỗi control plane hoặc thay đổi cấu hình lan rộng qua tất cả zone.

### Phân bố qua nhiều region

Multi-region có thể hỗ trợ phục hồi trước sự cố diện rộng hoặc yêu cầu phục vụ người dùng ở nhiều địa lý. Các mô hình thường gặp là backup/restore, pilot light, warm standby, hot standby/active-passive và active-active.

Mức dự phòng càng cao thường đi kèm chi phí, độ phức tạp về dữ liệu, vận hành, bảo mật và kiểm thử càng lớn. Cần xem xét latency liên vùng, consistency, split-brain, routing, DNS TTL, KMS, identity, secret, quota và khả năng duy trì dịch vụ khi region dự phòng phải tiếp nhận toàn bộ traffic.

### Ma trận lựa chọn tham khảo

| Phạm vi lỗi cần chịu được | Placement tham khảo | Điều kiện cần kiểm chứng |
|---|---|---|
| Process/container | Nhiều process hoặc replica | Restart, health check, graceful shutdown và xử lý request đang chạy |
| Node/host | Replica trên nhiều node độc lập | Anti-affinity, node failure, rescheduling và capacity |
| Rack/nhóm thiết bị | Node phân bố qua các rack hoặc fault group | Topology thực tế, nguồn điện và switch độc lập |
| AZ | Replica và dữ liệu qua nhiều AZ | Zone failure, cross-zone routing, storage replication và quota còn lại |
| Region | Region chính và region dự phòng hoặc active-active | DR exercise, RTO/RPO, consistency, traffic management và quyền truy cập |
| Tài khoản/quản trị | Tách ranh giới quản trị và bảo vệ backup | Quyền độc lập, break-glass, audit, quota và chống thay đổi lan rộng |

Đây là ma trận định hướng. Khả năng thực tế phụ thuộc nền tảng, nhà cung cấp, loại storage và kiến trúc ứng dụng.

## 4. Bố trí compute và workload

Compute placement quyết định workload nào cùng chia sẻ node, zone hoặc cluster. Mục tiêu là tránh tập trung replica quan trọng vào cùng miền lỗi, đồng thời giữ đủ tài nguyên để vận hành bình thường và khi có sự cố.

### Replica và anti-affinity

Với dịch vụ có nhiều replica, cần xác định số replica tối thiểu, cách phân bố và số replica còn lại sau khi mất một miền lỗi. Các cơ chế thường dùng:

- **Pod anti-affinity:** tránh đặt các pod có nhãn tương ứng trên cùng node hoặc cùng topology domain.
- **Topology spread constraints:** phân bố pod cân bằng qua các topology domain như zone hoặc hostname theo skew cho phép.
- **Node affinity:** ưu tiên hoặc bắt buộc workload chạy trên nhóm node có đặc tính phù hợp, ví dụ GPU, storage local hoặc vùng dữ liệu.
- **Taints và tolerations:** kiểm soát workload nào được phép chạy trên node chuyên dụng.
- **PodDisruptionBudget (PDB):** giới hạn số pod sẵn sàng có thể bị gián đoạn trong các thao tác eviction được PDB hỗ trợ; PDB không tự bảo vệ trước node hoặc zone failure bất ngờ.

Anti-affinity và topology spread có thể tạo hành vi khác nhau khi cluster thiếu tài nguyên. Nếu đặt `DoNotSchedule` quá nghiêm ngặt, pod mới có thể bị Pending sau khi mất một zone. Nếu dùng `ScheduleAnyway`, scheduler có thể đặt lệch topology để giữ workload chạy. Nhóm cần chọn hành vi theo mức độ ưu tiên availability và kiểm thử trường hợp thiếu capacity.

### Tách workload theo mức độ quan trọng

Không nên để batch job, tác vụ thử nghiệm hoặc workload có burst tiêu thụ hết tài nguyên của dịch vụ quan trọng. Có thể sử dụng:

- Node pool hoặc cluster riêng cho workload có yêu cầu cô lập cao.
- Resource requests/limits và quota theo namespace hoặc tenant.
- PriorityClass và preemption có kiểm soát cho workload quan trọng.
- Giới hạn concurrency, queue và admission control cho batch processing.
- Autoscaling có giới hạn và cảnh báo khi chạm quota.

Tách riêng có thể giảm noisy neighbor nhưng làm tăng chi phí và số lượng nền tảng phải quản lý. Nhóm cần cân nhắc mức cô lập theo blast radius và năng lực vận hành.

### Kiểm tra năng lực sau khi mất miền lỗi

Replica còn lại phải có đủ CPU, memory, connection, worker và network để xử lý tải được chuyển đến. Không thể suy ra điều này từ trạng thái pod Running. Cần thử tải ở trạng thái bình thường và trạng thái suy giảm, đo latency, error rate, saturation và thời gian autoscaling.

## 5. Bố trí storage và dữ liệu

Storage placement cần phù hợp với durability, consistency, RPO và RTO. Nơi đặt bản sao dữ liệu có thể quyết định liệu một sự cố node, zone hoặc region có làm mất khả năng đọc/ghi hay không.

### Local, zonal và regional storage

- **Local storage:** gắn với node hoặc host. Có thể cho hiệu năng tốt nhưng dữ liệu có thể mất hoặc không truy cập được khi node lỗi; cần cơ chế rebuild hoặc replication ở tầng ứng dụng nếu dùng cho dữ liệu quan trọng.
- **Zonal storage:** dữ liệu được lưu trong phạm vi một zone. Cần hiểu cách nhà cung cấp xử lý lỗi thiết bị và giới hạn khi zone gặp sự cố.
- **Multi-zone storage:** dữ liệu được sao chép hoặc cung cấp qua nhiều zone. Cần kiểm tra consistency, thời điểm xác nhận ghi, hành vi khi mất zone và điều kiện chuyển đổi.
- **Cross-region replication:** hỗ trợ DR nhưng có thể bất đồng bộ, có độ trễ và tạo RPO khác 0. Cần đo replication lag và xử lý dữ liệu phát sinh trong lúc chuyển đổi.
- **Backup tách biệt:** cần có retention, quyền truy cập, mã hóa và vị trí bảo vệ độc lập để phục hồi sau xóa nhầm hoặc lỗi logic được sao chép.

Replication không thay thế backup. Nếu dữ liệu bị xóa hoặc ghi sai, thay đổi có thể lan sang mọi replica. Backup nên được bảo vệ khỏi cùng quyền xóa hoặc cùng failure domain quản trị nếu kịch bản rủi ro yêu cầu.

### Quorum và replication

Một số hệ thống phân tán cần quorum để quyết định một thao tác ghi hoặc bầu leader. Với mô hình majority quorum, cụm có N thành viên thường cần ít nhất \(\lfloor N/2 \rfloor + 1\) thành viên có thể tham gia để duy trì quorum. Ví dụ, cụm ba thành viên cần hai thành viên; nếu một thành viên ở mỗi AZ và một AZ mất, hai thành viên còn lại có thể duy trì majority, với điều kiện kết nối và cấu hình quorum đúng.

Quorum không tự đảm bảo mọi thao tác đều có thể tiếp tục. Hệ thống có thể từ chối ghi nếu mất quorum để tránh split-brain; một số cấu hình cần witness hoặc voting member ở miền lỗi thứ ba. Đặt hai trong ba thành viên cùng một AZ có thể khiến mất AZ đó làm mất quorum dù còn nhiều máy ở các AZ khác. Cần đặt voting member và data replica theo topology mà hệ thống hỗ trợ.

Replication đồng bộ có thể giảm mất dữ liệu đã xác nhận nhưng tăng latency và có thể làm ghi thất bại khi không đủ replica. Replication bất đồng bộ thường giảm độ trễ nhưng có thể mất các ghi chưa kịp sao chép khi nguồn chính hỏng. Lựa chọn cần căn cứ vào RPO, latency và ngữ nghĩa dữ liệu.

### Kiểm tra đường đi dữ liệu

Với database, queue và object storage, ghi nhận vị trí primary, replica, backup, key mã hóa và quyền restore. Kiểm tra thao tác restore có phụ thuộc vào một control plane hoặc identity provider nằm trong miền lỗi đang được giả định hay không. Thử khôi phục trong môi trường cô lập và xác minh consistency trước khi đưa dữ liệu trở lại phục vụ.

## 6. Bố trí network và các dịch vụ nền tảng

Compute và storage được phân bố nhưng vẫn có thể cùng mất khả năng phục vụ nếu network hoặc dịch vụ nền tảng là điểm lỗi chung.

Kiểm tra các thành phần:

- **DNS:** resolver, authoritative DNS, TTL, health-based routing và khả năng cập nhật record khi control plane gặp lỗi.
- **Load balancer/ingress:** phạm vi triển khai, backend health, quota, certificate và khả năng định tuyến khi một AZ hoặc region mất.
- **NAT gateway và egress:** số lượng gateway, port exhaustion, route và khả năng truy cập dịch vụ ngoài.
- **Firewall, routing và peering:** tuyến dự phòng, giới hạn băng thông, network policy và thay đổi cấu hình lan rộng.
- **Service mesh:** control plane, certificate rotation, sidecar resource và hành vi data plane khi control plane tạm thời không khả dụng.
- **Identity, KMS và secret manager:** vị trí, khả năng truy cập khẩn cấp, cache, rotation và audit trong kịch bản DR.
- **Observability và alerting:** ingest endpoint, message routing và kênh thông báo có phụ thuộc cùng vùng hoặc cùng tài khoản không.

Đặc biệt lưu ý các dịch vụ dùng chung theo vùng. Một NAT gateway duy nhất, DNS forwarder duy nhất hoặc một cụm logging tập trung có thể tạo blast radius lớn. Dự phòng network cần được kiểm chứng bằng cách ngắt từng đường đi hoặc chuyển traffic có kiểm soát, không chỉ dựa vào sơ đồ.

## 7. Capacity headroom và N+1 khi mất miền lỗi

Một topology chỉ chịu được lỗi nếu phần còn lại đủ năng lực. **Capacity headroom** là phần năng lực dự phòng chưa sử dụng để hấp thụ tải tăng hoặc tải chuyển từ miền bị lỗi. **N+1** thường mô tả khả năng vẫn đáp ứng nhu cầu khi mất một đơn vị năng lực dự phòng, nhưng cần định nghĩa rõ đơn vị là node, AZ, replica hay thành phần khác.

Ví dụ, dịch vụ chạy qua ba AZ và dự kiến đạt peak load 900 request/giây. Nếu mỗi AZ được cấp năng lực xử lý 540 request/giây, tổng capacity là 1.620 request/giây. Khi một AZ mất, hai AZ còn lại có 1.080 request/giây capacity, lớn hơn peak load 900 request/giây. Nếu traffic phân bố đều, mỗi AZ còn lại nhận khoảng 450 request/giây, tương đương 83,3% capacity của từng AZ. Phần dư tổng thể là 180 request/giây, tức 20% peak load.

Tính toán minh họa:

\[
Capacity_{remaining} = 2 \times 540 = 1.080\; req/s
\]

\[
Utilization_{remaining} = \frac{900}{1.080} \approx 83{,}3\%
\]

Đây là phép tính capacity lý thuyết. Trong thực tế, cần trừ overhead, giới hạn quota, traffic không cân bằng, connection pool, autoscaling delay và capacity của downstream. Nếu database chỉ chịu 700 request/giây hoặc một AZ còn lại không thể nhận đủ traffic, phép tính compute không chứng minh dịch vụ có thể duy trì SLO.

Capacity planning nên kiểm tra:

- Tải bình thường, peak, burst và tăng trưởng dự kiến.
- Tải sau khi mất một node, AZ hoặc region.
- Năng lực của database, broker, network, NAT, load balancer và các phụ thuộc.
- Thời gian scale, quota tối đa và khả năng provision trong sự cố.
- Tài nguyên dành cho recovery, backup, replay và tác vụ vận hành.
- Tác động khi nhiều dịch vụ cùng chuyển tải vào một miền dự phòng.

## 8. Tránh lỗi tương quan và blast radius lớn

Nhiều bản sao không tạo ra độ độc lập nếu chúng cùng phụ thuộc vào một yếu tố. Một số ví dụ về lỗi tương quan:

- Nhiều pod nằm ở các node khác nhau nhưng cùng zone.
- Nhiều database replica cùng dùng một storage backend hoặc control plane.
- Hai region cùng sử dụng một tài khoản, một identity provider hoặc một KMS key có quyền quản trị chung.
- Các dịch vụ có node pool riêng nhưng dùng chung NAT gateway, DNS resolver hoặc cluster ingress.
- Backup được lưu ở tài khoản khác nhưng cùng một quyền quản trị có thể xóa cả hai.
- Hai hệ thống dự phòng được triển khai bằng cùng một pipeline và một cấu hình sai có thể lan tới cả hai.

Để giảm blast radius:

- Phân bố replica qua failure domain độc lập theo mức lỗi cần chịu được.
- Tách quota, pool, node group hoặc account cho workload quan trọng khi cần.
- Giới hạn quyền thay đổi trên nhiều zone/region; dùng rollout theo đợt và cơ chế xác nhận.
- Bảo vệ backup bằng quyền, retention và account boundary phù hợp.
- Kiểm tra độc lập đường network, identity, key management và observability.
- Định nghĩa chế độ suy giảm để giữ chức năng cốt lõi khi một phụ thuộc không khả dụng.

Không phải lúc nào cũng nên tách mọi thứ. Cô lập quá mức làm tăng chi phí, độ phức tạp, số lượng control plane và gánh nặng trực. Hãy tập trung vào các failure domain có thể làm vi phạm SLO, RTO/RPO hoặc gây tác động lớn đến người dùng.

## 9. Sơ đồ tham chiếu: phân bố workload qua ba AZ

Sơ đồ dưới đây minh họa một dịch vụ stateless có replica ở ba AZ, cùng sử dụng một tầng dữ liệu được cấu hình replication phù hợp và có backup tách biệt. Đây là mô hình khái niệm; topology dữ liệu thực tế phải theo khả năng của hệ quản trị và yêu cầu consistency.

```mermaid
flowchart TB
    U[Users] --> GLB[Global / Regional Load Balancer]
    GLB --> AZA[AZ A]
    GLB --> AZB[AZ B]
    GLB --> AZC[AZ C]
    subgraph A[Failure domain A]
        AZA --> A1[Service replica A]
        A1 --> DA[(Data replica A)]
    end
    subgraph B[Failure domain B]
        AZB --> B1[Service replica B]
        B1 --> DB[(Data replica B)]
    end
    subgraph C[Failure domain C]
        AZC --> C1[Service replica C]
        C1 --> DC[(Data replica C)]
    end
    DA <--> DB
    DB <--> DC
    DA --> BK[Isolated backup]
    DB --> BK
    DC --> BK
```

Khi review, cần xác minh load balancer có thực sự loại AZ lỗi, hai AZ còn lại đủ capacity, dữ liệu còn quorum hoặc có thể failover, và backup không phụ thuộc cùng miền lỗi. Nếu load balancer, DNS hoặc identity là dịch vụ vùng đơn, sơ đồ ba AZ của ứng dụng vẫn có thể không đạt mục tiêu.

## 10. Quy trình thiết kế placement theo yêu cầu

Có thể sử dụng trình tự sau cho một dịch vụ mới hoặc khi thay đổi topology:

1. **Xác định criticality:** phân loại dịch vụ, giao dịch quan trọng, dữ liệu, tác động người dùng và cam kết SLA/SLO.
2. **Chọn kịch bản lỗi:** node, rack, AZ, region, account, network hoặc nền tảng; xác định kịch bản cần chịu được và kịch bản cần khôi phục.
3. **Đặt RTO/RPO và mức dịch vụ khi suy giảm:** thống nhất với owner nghiệp vụ và data owner.
4. **Vẽ dependency và failure-domain map:** bao gồm compute, storage, network, control plane, identity, KMS, secret và observability.
5. **Chọn topology:** số replica, placement, quorum, replication mode, backup location, routing và cơ chế failover.
6. **Tính capacity sau lỗi:** tính tải còn lại, headroom, quota, thời gian scale và giới hạn downstream.
7. **Xác định kiểm soát vận hành:** dashboard, alert, runbook, owner, quyền truy cập và escalation.
8. **Kiểm thử:** mô phỏng lỗi trong môi trường phù hợp, đo ảnh hưởng SLI và thời gian khôi phục.
9. **Ghi nhận trade-off:** chi phí, độ phức tạp, giới hạn còn lại, owner và người có thẩm quyền chấp nhận rủi ro.
10. **Cập nhật khi thay đổi:** xem lại placement khi tăng tải, thay đổi region, đổi nhà cung cấp, thay đổi SLO hoặc có sự cố mới.

## 11. Bằng chứng cần có cho Operational Readiness Review

Trong ORR, nhóm cần cung cấp bằng chứng cho thấy placement phản ánh đúng topology và hoạt động theo kịch bản lỗi đã thống nhất.

| Nhóm bằng chứng | Nội dung cần xem | Điều cần xác nhận |
|---|---|---|
| Sơ đồ topology | Node, rack, AZ, region, account, network và dịch vụ nền tảng | Các replica nằm ở failure domain nào? Có điểm lỗi chung không? |
| Cấu hình placement | Anti-affinity, topology spread, node affinity, taints, PDB và replica count | Scheduler có đặt workload đúng như thiết kế khi cluster thiếu tài nguyên không? |
| Storage/data | Replication mode, quorum, backup, retention, key và restore | Dữ liệu có thể đọc/ghi và phục hồi theo RPO không? |
| Network | DNS, load balancer, NAT, route, firewall, service mesh | Đường đi dự phòng hoạt động khi một thành phần hoặc zone lỗi không? |
| Capacity | Load test, quota, headroom, autoscaling và downstream limit | Phần còn lại có chịu được tải sau lỗi không? |
| Failover/DR | Kết quả node/AZ/region failure, thời gian chuyển đổi và rollback | Availability, RTO/RPO và consistency có đạt mục tiêu không? |
| Vận hành | Alert, runbook, lịch trực, quyền khẩn cấp và escalation | Người trực có thể phát hiện, quyết định và phục hồi không? |

Mỗi bằng chứng nên ghi môi trường, thời điểm, phiên bản cấu hình, kịch bản thử, kết quả và người xác nhận. Ảnh chụp một lần của dashboard hoặc YAML cấu hình không đủ chứng minh hành vi khi lỗi. Kết quả cần thể hiện cả điều kiện thử và giới hạn chưa được kiểm tra.

### Các câu hỏi review

- Dịch vụ cần chịu được lỗi ở cấp nào: node, AZ hay region?
- Replica có thực sự được phân bố qua các miền độc lập không?
- Có phụ thuộc dùng chung nào làm các bản sao cùng lỗi không?
- Khi một miền lỗi, phần còn lại có đủ CPU, memory, connection, storage, network và quota không?
- Quorum và replication có duy trì đúng ngữ nghĩa dữ liệu khi mất một miền không?
- Backup có nằm ngoài miền lỗi và quyền quản trị có được bảo vệ không?
- Load balancer, DNS, identity, KMS và observability có phương án dự phòng phù hợp không?
- Failover đã được diễn tập; thời gian phát hiện, chuyển đổi và phục hồi có đáp ứng RTO/SLO không?
- Người trực có runbook, quyền truy cập và kênh escalation để xử lý không?
- Rủi ro còn lại đã có owner và người có thẩm quyền chấp nhận chưa?

## 12. Ví dụ: dịch vụ API quan trọng chạy qua ba AZ

Một API đặt hàng có SLO availability 99,9%, RTO 30 phút cho sự cố region và RPO 5 phút cho dữ liệu đơn hàng đã xác nhận. Nhóm chọn ba AZ trong một region để chịu lỗi một AZ, cùng một region dự phòng cho kịch bản DR.

Các service replica được phân bố qua ba AZ bằng topology spread. Mỗi AZ có capacity xử lý 540 request/giây, trong khi peak load toàn dịch vụ là 900 request/giây. Khi một AZ mất, hai AZ còn lại có tổng capacity lý thuyết 1.080 request/giây. Nhóm kiểm tra thêm giới hạn database, connection pool, NAT và broker để xác nhận không có downstream bottleneck.

Database dùng replication qua các AZ và cơ chế quorum được cấu hình để chịu được một thành viên lỗi. Nhóm xác minh vị trí voting member, điều kiện mất quorum và hành vi khi mạng phân vùng. Backup được lưu ở tài khoản riêng với quyền xóa tách biệt; bản backup được restore định kỳ để xác minh dữ liệu.

Trong diễn tập, nhóm mô phỏng mất một AZ. Load balancer loại backend lỗi, traffic chuyển sang hai AZ còn lại, nhưng latency p99 tăng do connection pool của database bị giới hạn. Nhóm điều chỉnh pool và giới hạn tải, thử lại, rồi xác nhận SLI vẫn trong ngưỡng đã thống nhất. Sau đó, nhóm diễn tập DR sang region dự phòng và đo thời gian khôi phục, dữ liệu mất, các bước thủ công và quyền truy cập.

ORR ghi nhận sơ đồ topology, cấu hình placement, capacity sau lỗi, kết quả failover, restore, RTO/RPO, alert và runbook. Nếu region dự phòng chưa được chứng minh có đủ capacity hoặc RPO vượt mục tiêu, đây là khoảng trống cần xử lý hoặc trình người có thẩm quyền chấp nhận theo chính sách trước go-live.

## 13. Những sai lầm thường gặp

- **Có nhiều replica là đã có HA:** các replica có thể cùng node, zone hoặc phụ thuộc chung.
- **Multi-AZ tự động bảo vệ mọi thành phần:** database, load balancer, NAT, DNS, identity và control plane có thể có phạm vi lỗi khác nhau.
- **PDB ngăn mọi gián đoạn:** PDB không ngăn node hoặc AZ chết bất ngờ và không thay thế capacity dự phòng.
- **Anti-affinity luôn tốt:** policy bắt buộc quá chặt có thể làm pod Pending khi thiếu node; cần cân bằng giữa phân tán và khả năng schedule.
- **Replica dữ liệu là backup:** thao tác xóa nhầm hoặc lỗi logic có thể lan sang replica.
- **Có quorum nghĩa là luôn ghi được:** hệ thống có thể chủ động từ chối ghi khi mất majority để bảo vệ consistency.
- **Region dự phòng luôn sẵn sàng nhận toàn bộ tải:** quota, capacity, secret, network và quyền truy cập có thể chưa được chuẩn bị.
- **Tính capacity theo CPU là đủ:** database, connection, IOPS, NAT port, network và downstream có thể là bottleneck.
- **Sơ đồ topology là bằng chứng failover:** chỉ diễn tập mới xác nhận thời gian và hành vi thực tế.
- **Tách càng nhiều càng an toàn:** quá nhiều cluster, account hoặc vùng làm tăng chi phí và độ phức tạp; cần chọn theo rủi ro thực tế.

## 14. Checklist bố trí tài nguyên trước go-live

1. Mức độ quan trọng, SLO, RTO, RPO và kịch bản lỗi cần chịu được đã được thống nhất chưa?
2. Failure domain vật lý và logic của compute, storage, network và control plane đã được xác định chưa?
3. Replica có được phân bố qua node/AZ/region theo yêu cầu không?
4. Anti-affinity, topology spread, PDB và scheduler behavior đã được kiểm tra khi thiếu capacity chưa?
5. Storage, quorum, replication, backup và restore đáp ứng durability/consistency/RPO chưa?
6. DNS, load balancer, NAT, identity, KMS, secret và observability có điểm lỗi chung nào không?
7. Capacity sau khi mất node/AZ/region có đủ cho tải dự kiến và downstream không?
8. Có quota, headroom và kế hoạch autoscaling/provision trong tình huống sự cố không?
9. Failover, restore và DR đã được diễn tập; kết quả có đo SLI, RTO và RPO không?
10. Runbook, owner, lịch trực, quyền khẩn cấp và escalation đã được xác nhận chưa?
11. Các trade-off, giới hạn và rủi ro còn lại có owner, thời hạn và người chấp nhận phù hợp không?
12. Bằng chứng còn hiệu lực với topology và cấu hình production dự kiến không?

Bố trí tài nguyên theo miền lỗi là quyết định gắn với mục tiêu dịch vụ và khả năng vận hành. Khi nhóm xác định rõ lỗi cần chịu được, phân bố các thành phần qua miền độc lập, tính capacity sau lỗi và diễn tập phục hồi, hồ sơ ORR có thể chứng minh mức dự phòng bằng kết quả thực tế thay vì chỉ dựa vào số lượng replica hoặc tên gọi kiến trúc.
