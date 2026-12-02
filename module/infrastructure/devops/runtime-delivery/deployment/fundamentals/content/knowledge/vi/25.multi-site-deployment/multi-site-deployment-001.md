# Nhiều địa điểm

## Vai trò của máy chạy, miền lỗi, vùng sẵn sàng và khu vực địa lý

Một ứng dụng có nhiều replica chưa chắc chịu được sự cố hạ tầng. Nếu tất cả replica cùng chạy trên một máy vật lý, một rack hoặc một vùng trung tâm dữ liệu, một sự cố tại vị trí đó vẫn có thể làm toàn bộ dịch vụ ngừng hoạt động. Triển khai nhiều địa điểm phân bố các thành phần ứng dụng qua những miền lỗi độc lập hơn để giảm khả năng một sự cố đơn lẻ làm gián đoạn toàn hệ thống.

Các khái niệm cần phân biệt là **máy chạy (host)**, **miền lỗi (failure domain)**, **vùng sẵn sàng (availability zone)** và **khu vực địa lý (region)**. Host cung cấp tài nguyên tính toán cho workload. Failure domain mô tả phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một sự cố. Availability zone thường là một tập hợp hạ tầng độc lập trong một khu vực địa lý. Region là phạm vi địa lý lớn hơn, thường có hạ tầng, mạng và dịch vụ điều khiển riêng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hiểu đúng các lớp này giúp chọn nơi đặt replica, thiết kế dự phòng, điều phối traffic và lập kế hoạch phục hồi. Việc có nhiều địa điểm chỉ tạo ra khả năng chịu lỗi khi ứng dụng, dữ liệu, mạng, danh tính và quy trình vận hành đều được thiết kế để hoạt động khi một địa điểm không còn sẵn sàng.

### 1. Host là nơi workload thực sự chạy

Host là máy tính cung cấp CPU, bộ nhớ, lưu trữ và giao diện mạng cho một hoặc nhiều workload. Tùy nền tảng, host có thể là:

- Máy chủ vật lý trong data center.
- Máy ảo (VM) được hypervisor cấp phát.
- Worker node trong Kubernetes hoặc một cluster orchestrator.
- Instance hoặc compute node của cloud provider.
- Máy chạy container hoặc tiến trình ứng dụng trong môi trường tự quản lý.

Một host có thể chạy nhiều container, Pod hoặc tiến trình. Các workload đó dùng chung một phần tài nguyên và phụ thuộc vào kernel, hypervisor, nguồn điện, NIC, ổ đĩa và kết nối mạng của host. Nếu host gặp sự cố, mọi workload phụ thuộc vào host có thể cùng bị ảnh hưởng.

Ví dụ, một service có ba Pod nhưng cả ba Pod được scheduler đặt trên cùng một worker node. Khi node đó mất kết nối hoặc kernel panic, cả ba Pod có thể đồng thời không phục vụ được. Số replica là ba nhưng khả năng chịu lỗi ở cấp host vẫn chỉ tương đương một host.

Vì vậy, khi đánh giá redundancy, không chỉ đếm số replica. Cần biết chúng đang chạy ở host nào, dùng storage nào, kết nối qua network path nào và chia sẻ những thành phần hạ tầng nào.

### 2. Failure domain là phạm vi có thể cùng bị ảnh hưởng

Failure domain là một ranh giới dùng để nhóm các thành phần có thể cùng thất bại do một nguyên nhân chung. Mục tiêu của thiết kế nhiều địa điểm là đặt các bản sao quan trọng ở những failure domain đủ độc lập.

Các lớp thường gặp:

| Lớp | Ví dụ sự cố | Phạm vi có thể bị ảnh hưởng |
|---|---|---|
| Process/container | Crash, deadlock, lỗi runtime | Một tiến trình hoặc container |
| Host/VM | Kernel panic, VM failure, disk/NIC failure | Các workload trên host/VM |
| Rack/power domain | PDU, switch ToR hoặc làm mát lỗi | Nhiều host trong rack hoặc cụm |
| Cluster | Control plane, storage hoặc network của cluster lỗi | Workload trong cluster |
| Availability zone | Mất điện, mạng hoặc hạ tầng của một zone | Nhiều cluster/host trong zone |
| Region | Sự cố diện rộng, lỗi dịch vụ khu vực hoặc network backbone | Nhiều zone trong region |
| Provider/control plane | Identity, registry, DNS hoặc dịch vụ quản trị chung lỗi | Có thể ảnh hưởng nhiều region |

Các lớp này có thể lồng nhau nhưng không phải lúc nào cũng độc lập tuyệt đối. Hai AZ có thể dùng chung một số dịch vụ quản trị hoặc network backbone. Hai region có thể phụ thuộc cùng một identity provider, DNS domain, CI/CD system hoặc secret manager. Thiết kế cần nhận diện cả failure domain trực tiếp lẫn dependency dùng chung.

### 3. Vì sao nhiều replica trên cùng host không tạo ra HA ở cấp hạ tầng?

Replica giúp xử lý nhiều request và có thể thay thế tiến trình bị lỗi. Tuy nhiên, replica chỉ tạo dự phòng trước các lỗi mà chúng không cùng chia sẻ.

Ví dụ:

- Hai tiến trình trên cùng host có thể cùng mất khi host reboot.
- Hai VM trên cùng hypervisor có thể cùng bị ảnh hưởng khi hypervisor lỗi.
- Nhiều Pod trên cùng node có thể cùng mất khi node hoặc network interface lỗi.
- Nhiều node trong cùng rack có thể cùng mất khi nguồn điện hoặc switch rack lỗi.
- Nhiều AZ có thể vẫn mất kết nối nếu ứng dụng phụ thuộc một DNS hoặc control plane duy nhất.

Một thiết kế tốt phân bố replica theo failure domain mà hệ thống cần chịu được. Nếu yêu cầu là chịu được mất một host, các replica phải nằm trên nhiều host. Nếu yêu cầu là chịu được mất một AZ, replica và dependency cần được phân bố qua nhiều AZ. Nếu cần chịu được mất cả region, cần có năng lực và dữ liệu ở region khác.

### 4. Availability zone và region

**Availability zone (AZ)** thường là một hoặc nhiều data center có nguồn điện, mạng và hạ tầng vật lý được thiết kế để giảm tương quan sự cố với AZ khác trong cùng region. AZ thường có độ trễ mạng thấp đủ để triển khai các workload cần trao đổi thường xuyên.

**Region** là một khu vực địa lý riêng biệt gồm một hoặc nhiều AZ. Region thường cách xa nhau hơn, có thể nằm ở các thành phố hoặc quốc gia khác nhau. Khoảng cách giúp giảm khả năng cùng chịu một sự cố vật lý hoặc khu vực, nhưng làm tăng độ trễ và độ phức tạp đồng bộ dữ liệu.

| Đặc điểm | Availability zone | Region |
|---|---|---|
| Phạm vi | Một miền hạ tầng trong region | Khu vực địa lý lớn hơn |
| Khoảng cách | Thường gần nhau | Có thể cách xa đáng kể |
| Độ trễ liên kết | Thường thấp hơn | Thường cao và biến động hơn |
| Mục tiêu | Chịu lỗi data center/zone | Chịu lỗi diện rộng hoặc khu vực |
| Replication | Có thể đồng bộ gần thời gian thực tùy hệ thống | Thường cần thiết kế riêng cho độ trễ WAN |
| Chi phí và vận hành | Thường thấp hơn multi-region | Cao hơn do dữ liệu, network và vận hành phân tán |

Tên gọi và mức độ độc lập của AZ khác nhau giữa các nhà cung cấp. Không nên giả định một AZ tương đương chính xác một tòa nhà hoặc hai AZ hoàn toàn không chia sẻ hạ tầng. Hãy dùng mô tả failure domain và cam kết của nền tảng đang vận hành.

### 5. Phân biệt multi-host, multi-zone và multi-region

Các cấp độ triển khai giải quyết những loại sự cố khác nhau:

| Mô hình | Cách phân bố | Sự cố có thể chịu được | Điều chưa tự động được bảo đảm |
|---|---|---|---|
| Multi-process | Nhiều tiến trình trên một host | Lỗi một tiến trình | Host failure |
| Multi-host | Replica trên nhiều host | Một host/VM lỗi | Rack, zone hoặc region failure |
| Multi-rack | Host ở nhiều rack/power domain | Một rack hoặc một miền điện | Zone/region failure |
| Multi-zone | Replica ở nhiều AZ | Một AZ gặp sự cố | Region-wide hoặc shared dependency failure |
| Multi-region | Workload ở nhiều region | Một region mất khả năng phục vụ | Data consistency, global dependency và failover correctness |

Không nhất thiết mọi ứng dụng đều cần multi-region. Với nhiều hệ thống, multi-zone kết hợp backup độc lập và kế hoạch disaster recovery có thể đạt mục tiêu với chi phí hợp lý hơn. Chọn cấp độ dự phòng dựa trên yêu cầu availability, RTO, RPO, latency, dữ liệu và chi phí.

### 6. Vai trò của host trong kiến trúc nhiều địa điểm

Host cung cấp năng lực tính toán tại từng vị trí. Khi thiết kế multi-site, cần quản lý:

- **Capacity:** CPU, memory, disk, network bandwidth và giới hạn instance.
- **Placement:** workload nào được phép chạy trên host, rack, zone hoặc region nào.
- **Isolation:** workload quan trọng có cần tách khỏi workload khác để giảm noisy neighbor không.
- **Health:** host có đủ tài nguyên và trạng thái tốt để nhận workload không.
- **Lifecycle:** drain, patch, reboot, thay thế và loại bỏ host như thế nào.
- **Identity:** host/workload nhận danh tính và credential phù hợp với vị trí.
- **Storage:** dữ liệu local, persistent volume và khả năng attach/replicate khi host mất.
- **Network:** đường đi đến gateway, database, service và các site khác.

Một host được đánh dấu healthy không bảo đảm ứng dụng trên host đó healthy. Ngược lại, một ứng dụng có thể tạm thời phục vụ được dù một chỉ số host suy giảm. Cần theo dõi cả hạ tầng và hành vi ứng dụng.

### 7. Placement, anti-affinity và topology spread

Orchestrator cần biết các workload phải được phân bố như thế nào. Có thể dùng:

- **Node selector/affinity:** chọn host có nhãn hoặc thuộc tính phù hợp.
- **Pod anti-affinity:** tránh đặt các replica cùng service trên cùng node hoặc cùng miền được chỉ định.
- **Topology spread constraints:** phân bố replica tương đối đồng đều theo node, zone hoặc topology key.
- **Taints/tolerations:** giới hạn workload được phép chạy trên một nhóm node.
- **Dedicated node pool:** dành tài nguyên cho workload quan trọng hoặc có yêu cầu đặc biệt.

Ví dụ khái niệm với Kubernetes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: app
          image: registry.example.internal/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Đây là ví dụ minh họa, không phải manifest hoàn chỉnh cho production. Nhãn topology, chính sách scheduler, số AZ và capacity thực tế cần được kiểm tra trên cluster. Nếu một zone thiếu tài nguyên, chính sách `DoNotSchedule` có thể khiến Pod Pending thay vì tập trung thêm replica vào zone khác. Đó là trade-off giữa phân bố failure domain và khả năng schedule.

Anti-affinity cứng có thể ngăn scheduler đặt workload khi số node/zone không đủ. Soft preference giúp tăng khả năng schedule nhưng không bảo đảm phân bố. Hãy chọn dựa trên mức độ quan trọng và khả năng dự phòng của service.

### 8. Capacity planning khi mất một miền lỗi

Triển khai nhiều AZ chỉ có ý nghĩa nếu các AZ còn lại có đủ capacity khi một AZ mất. Nếu mỗi AZ chỉ đủ xử lý đúng một phần tải bình thường, mất một zone có thể khiến các zone còn lại quá tải.

Ví dụ, service cần 12 đơn vị capacity ở tải đỉnh. Nếu chia đều ba AZ, mỗi AZ cung cấp 4 đơn vị. Khi mất một AZ, hai AZ còn lại chỉ có 8 đơn vị, không đủ tải đỉnh. Muốn chịu được mất một AZ mà vẫn giữ toàn bộ tải, hai AZ còn lại phải có capacity tổng ít nhất 12 đơn vị, cộng headroom phù hợp.

Capacity planning cần xét:

- Tải bình thường và tải đỉnh.
- Capacity sau khi mất một host, rack, AZ hoặc region.
- Thời gian autoscaler cần để thêm capacity.
- Quota và giới hạn tài nguyên của từng zone.
- Capacity của database, cache, broker và network.
- Hành vi khi traffic dồn sang site còn lại.
- Headroom cho rollout, drain và khởi động lại.

Không chỉ tính CPU/memory của application. Nếu tất cả traffic chuyển sang một region nhưng database connection limit, NAT gateway hoặc message broker không đủ, dịch vụ vẫn có thể thất bại.

### 9. Redundancy của ứng dụng phải đi cùng redundancy của dependency

Một ứng dụng nhiều zone có thể vẫn phụ thuộc một database duy nhất ở một zone, một cache không có replica hoặc một gateway chỉ tồn tại tại một region. Thành phần đơn lẻ đó trở thành single point of failure.

Lập sơ đồ dependency theo từng luồng:

- Client đến DNS/global traffic manager.
- Traffic manager đến edge, CDN, WAF hoặc load balancer.
- Load balancer đến ingress/gateway và application replica.
- Application đến database, cache, broker, object storage và external API.
- Workload đến identity provider, secret manager, registry và telemetry backend.
- Control plane và CI/CD đến cluster/site.

Với mỗi dependency, xác định vị trí, failure domain, cơ chế dự phòng và hành vi khi mất kết nối. Có thể chấp nhận một số dependency không active-active nếu ứng dụng có fallback hoặc RTO phù hợp, nhưng cần ghi rõ giới hạn.

### 10. Replication dữ liệu giữa các địa điểm

Dữ liệu là phần phức tạp nhất của multi-site deployment. Replica ứng dụng có thể được tạo nhanh, nhưng dữ liệu cần được đồng bộ và giữ nhất quán theo semantics của hệ thống.

Hai kiểu replication thường gặp:

**Synchronous replication:** thao tác ghi chỉ được xác nhận sau khi dữ liệu đã được ghi bền vững tại nhiều node/site theo điều kiện cấu hình. Nó có thể giảm RPO nhưng tăng latency và phụ thuộc kết nối giữa các site. Nếu mất kết nối, hệ thống có thể phải từ chối ghi để giữ consistency.

**Asynchronous replication:** site chính xác nhận ghi trước, rồi truyền thay đổi sang site khác. Nó thường giảm latency ghi và cho phép site tiếp tục hoạt động khi liên kết bị gián đoạn, nhưng replica có thể bị trễ và một số ghi mới có thể mất nếu site chính hỏng trước khi đồng bộ.

| Tiêu chí | Synchronous | Asynchronous |
|---|---|---|
| Xác nhận ghi | Chờ điều kiện replication | Không cần chờ replica từ xa |
| Latency | Thường cao hơn | Thường thấp hơn |
| RPO | Có thể gần 0 trong phạm vi quorum/commit được bảo đảm | Có thể mất các ghi chưa replicate |
| Partition mạng | Có thể làm ghi bị chặn hoặc giảm availability | Có thể tiếp tục ghi nhưng tăng nguy cơ divergence |
| Phù hợp | Dữ liệu cần consistency mạnh và topology hỗ trợ | Workload chấp nhận replication lag hoặc có reconciliation |

Hành vi cụ thể phụ thuộc database, topology và commit policy. Không suy ra RPO bằng 0 chỉ từ việc bật synchronous replication; cần hiểu số replica được xác nhận, quorum, failure mode và vị trí địa lý.

### 11. RPO, RTO và mục tiêu phục hồi

Hai chỉ số thường dùng để thiết kế DR:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

Ví dụ, RPO 5 phút nghĩa là tổ chức chấp nhận có thể mất tối đa khoảng 5 phút dữ liệu theo định nghĩa của hệ thống; RTO 30 phút nghĩa là mục tiêu khôi phục dịch vụ trong 30 phút. Đây là mục tiêu cần được kiểm chứng bằng replication, backup, failover và runbook.

RPO/RTO có thể khác nhau theo loại dữ liệu hoặc service. Một hệ thống analytics có thể chấp nhận RPO dài hơn hệ thống thanh toán. Một API đọc có thể khôi phục nhanh hơn database ghi chính.

Để đạt mục tiêu, cần tính cả thời gian phát hiện, quyết định, chuyển traffic, promote replica, replay log, warm cache, xác minh dữ liệu và kiểm tra nghiệp vụ. Không chỉ đo thời gian từ lúc bấm nút failover đến lúc load balancer đổi route.

### 12. Active-active và active-passive

**Active-active**: nhiều site cùng phục vụ traffic bình thường. Traffic được phân phối theo latency, địa lý, capacity hoặc policy. Cần xử lý dữ liệu ghi đồng thời, session, cache, conflict và consistency giữa các site.

**Active-passive**: một site chính phục vụ traffic, site dự phòng giữ dữ liệu và năng lực để tiếp quản khi site chính lỗi. Site passive có thể chạy standby, warm standby hoặc chỉ được dựng khi có sự cố. Failover cần promote dữ liệu, xác minh và chuyển traffic.

| Tiêu chí | Active-active | Active-passive |
|---|---|---|
| Traffic bình thường | Nhiều site cùng phục vụ | Một site chính, site khác chờ |
| Sử dụng capacity | Có thể tận dụng nhiều site | Capacity dự phòng có thể nhàn rỗi |
| Độ phức tạp dữ liệu | Cao hơn nếu nhiều site cùng ghi | Thường đơn giản hơn nhưng vẫn cần replication |
| Failover | Chuyển traffic khỏi site lỗi, xử lý phần dữ liệu liên quan | Promote site standby rồi chuyển traffic |
| Chi phí | Thường cao hơn về đồng bộ và vận hành | Tùy mức warm/cold standby |
| Rủi ro | Conflict, split brain, routing và consistency | Standby drift, thiếu capacity hoặc quy trình promote chưa được thử |

Active-active không tự động có availability cao hơn nếu hai site cùng phụ thuộc một thành phần chung. Active-passive cũng không bảo đảm failover nhanh nếu standby chưa được cập nhật, thiếu capacity hoặc cần nhiều bước thủ công.

### 13. Quorum, split brain và fencing

Trong hệ thống phân tán, khi các site mất liên lạc, mỗi bên có thể không biết bên kia còn hoạt động hay không. Nếu cả hai cùng tự nhận là primary và cho phép ghi, hệ thống có thể tạo **split brain**: hai nhánh dữ liệu cùng nhận thay đổi và diverge.

Một số hệ thống dùng quorum để yêu cầu đủ số phiếu từ các node/replica trước khi bầu leader hoặc xác nhận ghi. Quorum giúp tránh hai phía cùng được xem là hợp lệ, nhưng cần thiết kế topology và số voter đúng. Đặt hai voter ở hai site và không có witness có thể khiến cả hai không đạt quorum khi liên kết bị partition.

**Fencing** ngăn một primary cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển sang primary mới. Cơ chế có thể dùng lease/generation token, epoch tăng dần hoặc khóa ở storage/database. Chỉ đổi DNS hoặc traffic route không đủ để ngăn site cũ tiếp tục ghi vào dữ liệu.

Khi failover, cần xác định ai có quyền ghi, site nào đã được fencing, và cách ngăn primary cũ quay lại mà ghi đè dữ liệu mới.

### 14. Traffic steering giữa các site

Traffic steering quyết định request đi đến site nào. Các cơ chế phổ biến:

- **Latency-based routing:** chọn site có độ trễ đo được thấp hơn.
- **Geographic routing:** chọn site theo vị trí hoặc khu vực của client.
- **Weighted routing:** phân phối theo tỷ lệ cấu hình.
- **Failover routing:** chuyển sang site dự phòng khi site chính không đạt health policy.
- **Anycast/edge routing:** đưa client đến điểm mạng gần hoặc phù hợp theo routing policy.

Traffic manager có thể nằm ở DNS, global load balancer, CDN, edge network hoặc service mesh. Mỗi lớp có cache, propagation delay và cách đánh giá health riêng.

Không nên chỉ dựa vào ping hoặc TCP port mở để kết luận site có thể phục vụ. Health check nên phản ánh khả năng của luồng cần bảo vệ, nhưng cũng không nên phụ thuộc mọi dịch vụ tùy chọn khiến một lỗi phụ làm site bị loại khỏi traffic.

### 15. DNS failover có độ trễ và giới hạn

DNS-based failover thường cập nhật bản ghi hoặc câu trả lời để client kết nối đến site khác. Tuy nhiên, thay đổi không lan truyền tức thời đến mọi client:

- Resolver và client có thể cache theo TTL.
- Một số ứng dụng giữ connection pool lâu hơn TTL.
- Mobile client hoặc proxy có thể cache khác kỳ vọng.
- DNS health check có thể phát hiện chậm hoặc đánh giá sai.
- Client có thể tiếp tục dùng địa chỉ IP cũ cho đến khi kết nối hết hạn.

Vì vậy, DNS failover không phải lúc nào cũng đáp ứng RTO ngắn. Với yêu cầu chuyển nhanh, có thể cần global load balancer hoặc edge routing có cơ chế cập nhật traffic trực tiếp. Dù dùng công cụ nào, cần kiểm tra connection draining, keep-alive và session affinity.

### 16. Session và trạng thái người dùng

Nếu session chỉ được lưu trong memory của một host hoặc một site, chuyển traffic sang site khác có thể làm người dùng bị đăng xuất hoặc mất tiến trình đang thực hiện.

Các cách xử lý:

- Lưu session ở một store được chia sẻ và có khả năng chịu lỗi.
- Dùng token stateless có thời hạn và kiểm soát revoke phù hợp.
- Replicate session state giữa site theo semantics đã xác định.
- Chấp nhận re-authentication hoặc mất session nếu mục tiêu dịch vụ cho phép.
- Dùng sticky session chỉ khi có lý do và hiểu tác động khi site/host mất.

Sticky session có thể giảm việc di chuyển trạng thái giữa các request, nhưng làm giảm khả năng phân phối tải linh hoạt và không bảo vệ session khi site chứa nó bị mất. Với trạng thái nghiệp vụ quan trọng, không nên chỉ dựa vào session memory.

### 17. Data residency và vị trí lưu trữ dữ liệu

Multi-region có thể giúp giảm latency và tăng khả năng phục hồi, nhưng dữ liệu không phải lúc nào cũng được phép sao chép tự do qua biên giới.

Trước khi replicate hoặc failover, cần xác định:

- Dữ liệu nào được phép lưu ở region/quốc gia nào.
- Dữ liệu cá nhân hoặc dữ liệu nhạy cảm có yêu cầu xử lý riêng không.
- Backup, log, trace và telemetry có chứa dữ liệu phải tuân thủ residency không.
- Secret, encryption key và key management có phải ở cùng khu vực không.
- Site dự phòng có được phép nhận dữ liệu và phục vụ người dùng của site chính không.
- Quy trình failover có cần phê duyệt hoặc điều kiện pháp lý không.

Data residency không chỉ áp dụng cho database chính. Log, backup, object storage, search index, analytics pipeline và bản sao hỗ trợ cũng có thể chứa dữ liệu thuộc phạm vi kiểm soát.

### 18. Triển khai và promote theo từng region

Khi có nhiều region, rollout toàn bộ cùng lúc làm tăng blast radius. Một chiến lược an toàn thường promote theo từng nhóm:

1. Build một artifact bất biến và kiểm thử trên chính digest đó.
2. Triển khai vào môi trường kiểm thử hoặc region ít rủi ro.
3. Xác minh config, schema, dependency và health tại region đầu tiên.
4. Chuyển một phần traffic và quan sát metric theo region.
5. Promote sang region tiếp theo sau khi gate đạt.
6. Duy trì khả năng dừng rollout mà không buộc các region khác phải tiếp tục.
7. Sau khi hoàn tất, xác minh version distribution và cấu hình trên tất cả region.

Không build artifact khác nhau cho từng region nếu mục tiêu là cùng một release. Dùng cùng digest và cấu hình theo môi trường được version hóa. Nếu một region cần khác biệt có chủ đích, ghi rõ và kiểm thử khác biệt đó.

Migration dữ liệu và schema cần có kế hoạch riêng. Nếu region A đã chạy code mới trong khi region B vẫn chạy code cũ, schema và API phải tương thích trong giai đoạn chuyển tiếp.

### 19. Failover và failback

**Failover** là chuyển vai trò phục vụ từ site gặp sự cố sang site còn khả năng hoạt động. **Failback** là đưa hệ thống trở lại site hoặc topology ban đầu sau khi nguyên nhân sự cố được xử lý.

Failover thường gồm:

1. Phát hiện và xác nhận site không còn đáp ứng health policy.
2. Ngăn hai site cùng nhận ghi nếu kiến trúc không hỗ trợ multi-writer.
3. Fencing hoặc cô lập primary cũ khi cần.
4. Xác định replica dữ liệu mới nhất và mức replication lag.
5. Promote database/cluster standby theo quy trình.
6. Xác minh schema, dữ liệu và dependency.
7. Chuyển traffic và theo dõi.

Failback không đơn giản là bật lại site cũ. Site cũ có thể đã lỗi thời so với site đang phục vụ. Cần đồng bộ dữ liệu, xác minh consistency, xác định vai trò primary mới và chuyển traffic theo kế hoạch. Không để site cũ tự động trở thành primary chỉ vì nó đã khởi động lại.

### 20. Disaster recovery khác với high availability

High Availability (HA) tập trung duy trì dịch vụ khi một thành phần hoặc miền lỗi thông thường gặp sự cố. Disaster Recovery (DR) chuẩn bị cho sự cố lớn khiến site hoặc region chính không thể tiếp tục sử dụng.

| Tiêu chí | High Availability | Disaster Recovery |
|---|---|---|
| Sự cố mục tiêu | Host, node, rack, AZ hoặc thành phần đơn lẻ | Mất site/region, hỏng dữ liệu diện rộng hoặc sự cố kéo dài |
| Cách phục hồi | Tự động reschedule, failover hoặc chuyển traffic | Có thể cần promote replica, restore backup và quy trình điều phối |
| RPO/RTO | Thường thấp hơn tùy kiến trúc | Theo mục tiêu DR được thống nhất |
| Kiểm thử | Health/failover và resilience test | DR exercise, restore test và failover rehearsal |
| Thành phần | Replica, quorum, routing, dependency redundancy | Backup độc lập, runbook, quyền khẩn cấp và năng lực dự phòng |

HA không thay thế backup. Replication có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu bị mã hóa bởi ransomware. Backup cần có bản sao được bảo vệ và khả năng khôi phục đã thử nghiệm.

### 21. Backup độc lập với replication

Replication giúp site dự phòng có dữ liệu gần hiện tại, nhưng không phải bản backup độc lập. Nếu một thao tác xóa dữ liệu hoặc corruption được replicate, cả primary và replica có thể cùng bị ảnh hưởng.

Một chiến lược bảo vệ dữ liệu nên xem xét:

- Backup định kỳ và point-in-time recovery.
- Bản sao backup ở failure domain hoặc account riêng.
- Immutability/object lock hoặc cơ chế chống sửa/xóa trái phép.
- Mã hóa và quản lý key độc lập.
- Kiểm tra tính toàn vẹn backup.
- Diễn tập restore trên môi trường tách biệt.
- RPO/RTO cho từng loại dữ liệu.
- Quyền khôi phục khẩn cấp và audit.

Không tuyên bố DR sẵn sàng chỉ vì dashboard báo backup job thành công. Cần có bằng chứng restore được dữ liệu và ứng dụng có thể sử dụng dữ liệu sau restore.

### 22. Observability theo từng site

Metric tổng hợp toàn hệ thống có thể che giấu một site đang lỗi. Nên gắn telemetry với region, AZ, cluster, host, release và workload version khi phù hợp.

Các tín hiệu cần theo dõi:

- Request success/error rate và latency theo site/route.
- Traffic share và số endpoint healthy ở từng site.
- Replica readiness, restart, capacity và scheduling failure.
- Database replication lag, quorum, leader/primary state.
- Queue lag, consumer health và message age.
- Network latency, packet loss và kết nối liên site.
- DNS/global routing health và propagation.
- Secret/identity provider availability.
- Backup freshness và restore readiness.
- Business success và dữ liệu sai lệch theo region.

Dashboard cần giúp trả lời: site nào đang nhận traffic, site nào là primary, dữ liệu đã đồng bộ đến đâu, capacity còn lại bao nhiêu và thao tác failover gần nhất diễn ra khi nào.

Tránh dùng nhãn cardinality quá cao như mọi request ID làm label metric. Dùng trace/log cho chi tiết request và metric cho tổng hợp theo các chiều cần vận hành.

### 23. Kiểm thử failure domain và diễn tập failover

Một kiến trúc nhiều site chỉ đáng tin khi đã thử phản ứng trước sự cố. Các bài diễn tập có thể gồm:

- Drain hoặc tắt một worker node.
- Làm một rack/zone không còn nhận traffic trong môi trường thử nghiệm.
- Mô phỏng mất kết nối giữa các AZ hoặc region.
- Kiểm tra database leader failover và fencing.
- Làm secret provider hoặc registry tạm thời không truy cập được.
- Kiểm tra global traffic manager khi một site fail health check.
- Restore backup và xác minh dữ liệu.
- Thử failback sau khi site cũ phục hồi.

Thực hiện trong phạm vi được kiểm soát, có owner, giới hạn tác động, điều kiện dừng và quan sát. Không bắt đầu bằng việc gây sự cố trực tiếp trên production nếu chưa có quy trình và phạm vi được cho phép.

Sau mỗi lần diễn tập, đo RTO/RPO thực tế, thời gian phát hiện, thời gian quyết định, thời gian chuyển traffic và các bước thủ công. Cập nhật runbook theo những gì đã quan sát, không chỉ theo thiết kế trên giấy.

### 24. Các lỗi thiết kế multi-site thường gặp

**Nhiều replica nhưng cùng một host.** Host failure có thể làm mất toàn bộ replica. Dùng anti-affinity hoặc topology spread theo failure domain cần bảo vệ.

**Nhiều host nhưng cùng một rack/power domain.** Sự cố rack có thể làm tất cả host ngừng hoạt động. Phân bố qua các miền điện và mạng độc lập hơn.

**Multi-zone nhưng database chỉ có một primary không dự phòng.** Ứng dụng còn sống nhưng không thể phục vụ thao tác cần database. Thiết kế HA/replication cho dependency quan trọng.

**Multi-region nhưng không có quy tắc dữ liệu ghi.** Hai site có thể cùng ghi và tạo conflict hoặc split brain. Xác định primary, quorum, ownership và fencing.

**DNS failover được kỳ vọng tức thời.** Resolver và client cache có thể giữ IP cũ. Đo propagation và xử lý long-lived connection.

**Failover mà không kiểm tra capacity.** Site dự phòng có thể quá tải khi nhận toàn bộ traffic. Tính capacity cho failure scenario và headroom.

**Chỉ replicate mà không backup.** Corruption hoặc thao tác xóa có thể lan sang replica. Duy trì backup độc lập và thử restore.

**Không tính data residency.** Replica hoặc backup có thể được đưa đến nơi không được phép. Kiểm tra policy trước khi replicate và failover.

**Rollout mọi region cùng lúc.** Một lỗi release có thể ảnh hưởng toàn bộ địa lý. Promote theo từng nhóm và có gate theo region.

**Không diễn tập failback.** Site cũ có thể không còn dữ liệu mới hoặc cấu hình đã drift. Chuẩn bị đồng bộ và chuyển vai trò có kiểm soát.

### 25. Ví dụ: triển khai orders-api trên ba AZ

Giả sử một region có ba AZ và service `orders-api` cần duy trì phục vụ khi một AZ mất.

**Placement:** chạy ít nhất ba replica, đặt topology spread theo zone và anti-affinity theo node. Mỗi AZ có đủ node capacity để chạy workload của mình.

**Capacity:** tính toán để hai AZ còn lại có thể tiếp nhận tải yêu cầu khi AZ thứ ba mất. Database, cache, broker, ingress và NAT/network capacity cũng phải đáp ứng tải đó.

**Data:** database dùng cơ chế replication/quorum phù hợp với RPO/RTO. Ứng dụng không giả định mọi replica database đều có thể nhận ghi. Session và cache được chia sẻ hoặc có cơ chế fallback rõ ràng.

**Routing:** load balancer chỉ đưa traffic đến endpoint Ready. Khi một AZ mất, traffic chuyển sang hai AZ còn lại; connection cũ được drain hoặc reconnect.

**Verification:** sau sự cố mô phỏng, kiểm tra replica distribution, error rate, p95 latency, database pool, queue lag và order success. Đo thời gian từ lúc phát hiện đến khi service ổn định.

Thiết kế này bảo vệ trước sự cố một AZ trong phạm vi đã giả định. Nó không tự bảo vệ trước mất toàn region, lỗi global DNS, lỗi identity provider hoặc corruption dữ liệu.

### 26. Ví dụ: active-passive multi-region cho billing

Một hệ thống billing cần duy trì dữ liệu giao dịch nhất quán và có RPO thấp. Nhóm chọn region A làm primary và region B làm warm standby.

**Bình thường:** region A nhận ghi và phục vụ traffic chính. Region B chạy workload tối thiểu, nhận replication và theo dõi lag. Global traffic manager định tuyến người dùng đến region A.

**Khi có sự cố:** hệ thống phát hiện region A không còn phục vụ. Người điều phối xác nhận phạm vi, ngăn primary cũ tiếp tục ghi nếu có nguy cơ split brain, kiểm tra replication position và promote database tại region B.

**Trước khi mở traffic:** xác minh schema, dữ liệu, identity, secret, capacity, queue và các dependency. Chạy smoke/synthetic transaction an toàn, sau đó chuyển traffic theo tỷ lệ và theo dõi business metric.

**Sau phục hồi:** region B trở thành primary. Khi A hoạt động lại, không tự động chuyển vai trò. Nhóm đồng bộ dữ liệu từ B về A, xác minh consistency, diễn tập failback và chọn thời điểm chuyển traffic nếu cần.

Mô hình warm standby giảm thời gian dựng hạ tầng nhưng vẫn cần kiểm thử khả năng tăng capacity. Replication lag, thời gian promote, DNS/traffic propagation và kiểm tra nghiệp vụ quyết định RPO/RTO thực tế.

### 27. Checklist thiết kế triển khai nhiều địa điểm

Trước khi chọn multi-host, multi-zone hoặc multi-region, nhóm nên xác nhận:

- [ ] Đã xác định service cần bảo vệ và loại sự cố mục tiêu.
- [ ] Host, rack, cluster, AZ và region được phân biệt trong topology.
- [ ] Replica được phân bố qua failure domain phù hợp.
- [ ] Anti-affinity/topology spread không tạo điểm tập trung ngoài dự kiến.
- [ ] Capacity còn lại đủ khi mất host, AZ hoặc site theo kịch bản yêu cầu.
- [ ] Database, cache, broker, storage, network và identity không còn single point of failure ngoài ý muốn.
- [ ] Quy tắc replication, consistency, quorum và writer ownership được xác định.
- [ ] Có fencing hoặc cơ chế ngăn split brain khi failover.
- [ ] RPO/RTO được xác định và đo bằng diễn tập.
- [ ] Active-active hoặc active-passive được chọn theo semantics dữ liệu và chi phí.
- [ ] Traffic steering, health check, DNS TTL và connection draining được kiểm tra.
- [ ] Session và trạng thái người dùng có chiến lược khi chuyển site.
- [ ] Data residency và vị trí backup/log/telemetry đã được xem xét.
- [ ] Rollout theo region có gate, khả năng pause và cùng artifact digest.
- [ ] Backup độc lập với replication và restore đã được thử.
- [ ] Dashboard/alert phân tách theo region, AZ, cluster và release.
- [ ] Failover, failback và mất kết nối liên site đã được diễn tập.
- [ ] Runbook nêu rõ owner, quyền khẩn cấp, fencing, promote, routing và verification.

### 28. Checklist khi failover hoặc phục hồi site

- [ ] Xác nhận site/zone lỗi và phạm vi ảnh hưởng.
- [ ] Xác định primary/writer hiện tại và ngăn split brain.
- [ ] Kiểm tra replication lag, quorum và điểm dữ liệu có thể phục hồi.
- [ ] Xác nhận site dự phòng có capacity và dependency cần thiết.
- [ ] Promote workload/database theo runbook.
- [ ] Xác minh artifact, config, secret, identity và schema.
- [ ] Kiểm tra endpoint, traffic steering và long-lived connections.
- [ ] Chạy smoke test và synthetic transaction có kiểm soát.
- [ ] Theo dõi metric kỹ thuật và nghiệp vụ theo site.
- [ ] Ghi RPO/RTO thực tế, dữ liệu mất hoặc cần đối soát.
- [ ] Chỉ failback khi dữ liệu và vai trò primary đã được đồng bộ, xác minh.
- [ ] Lưu bằng chứng và cập nhật runbook sau sự cố.

### Kết luận

Triển khai nhiều địa điểm bắt đầu từ việc hiểu host và các failure domain mà workload đang chia sẻ. Multi-host bảo vệ trước lỗi máy; multi-zone tăng khả năng chịu sự cố trong một region; multi-region hỗ trợ phục hồi khi xảy ra sự cố diện rộng nhưng làm tăng độ trễ, chi phí và độ phức tạp dữ liệu. Cần phân bố replica đúng topology, tính capacity cho kịch bản mất site, thiết kế replication/quorum/fencing, kiểm soát traffic và data residency, đồng thời duy trì backup độc lập. Chỉ khi failover, failback và post-failure verification được diễn tập, kiến trúc nhiều site mới có bằng chứng rằng nó đáp ứng mục tiêu availability, RPO và RTO.
