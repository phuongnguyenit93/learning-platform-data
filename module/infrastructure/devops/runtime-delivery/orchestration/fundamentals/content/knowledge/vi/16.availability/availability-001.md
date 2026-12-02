# Phân biệt độ sẵn sàng của ứng dụng và của mặt phẳng điều khiển

## 1. Hai câu hỏi khác nhau khi đánh giá một cluster

Một cluster Kubernetes có thể gặp tình huống API server không truy cập được nhưng các ứng dụng đang chạy vẫn tiếp tục nhận request. Ngược lại, Kubernetes control plane có thể hoạt động bình thường, `kubectl get nodes` trả về đầy đủ node, nhưng một ứng dụng vẫn ngừng phục vụ vì tất cả Pod backend không Ready hoặc cơ sở dữ liệu bị lỗi.

Điều này xảy ra vì **độ sẵn sàng của ứng dụng** và **độ sẵn sàng của mặt phẳng điều khiển (control plane)** là hai thuộc tính liên quan nhưng khác nhau:

- **Application availability:** người dùng hoặc hệ thống phụ thuộc có thể thực hiện chức năng nghiệp vụ với tỷ lệ thành công và độ trễ đạt mục tiêu hay không.
- **Control plane availability:** các thành phần quản trị Kubernetes có thể tiếp nhận yêu cầu API, lưu trạng thái cluster và điều phối workload hay không.

Control plane tạo và duy trì điều kiện để ứng dụng chạy. Ứng dụng lại phục vụ traffic qua Pod, node, mạng, storage và các dependency. Hai lớp có thể ảnh hưởng lẫn nhau, nhưng không thể dùng trạng thái của lớp này làm bằng chứng đầy đủ cho lớp kia.

## 2. Mô hình control plane và data plane

Kubernetes thường được mô tả qua hai nhóm thành phần logic:

- **Control plane:** lưu trạng thái mong muốn, cung cấp Kubernetes API, lập lịch Pod và chạy các controller để đối soát trạng thái thực tế.
- **Data plane:** các node và thành phần mạng/runtime thực thi Pod, chuyển traffic và cung cấp tài nguyên để workload hoạt động.

Trong phạm vi bài này, application plane là lớp ứng dụng và dependency thực hiện chức năng nghiệp vụ trên data plane. Một số tài liệu dùng thuật ngữ data plane theo phạm vi hẹp hơn hoặc rộng hơn; điều quan trọng là xác định rõ thành phần đang được đo.

```mermaid
flowchart TB
    subgraph CP[Control plane - quản trị và điều phối]
        API[Kubernetes API Server]
        ETCD[(etcd - trạng thái cluster)]
        SCH[Scheduler]
        CTRL[Controller Manager]
        API <--> ETCD
        SCH --> API
        CTRL --> API
    end
    subgraph DP[Data plane - thực thi workload]
        N1[Worker node 1\nkubelet / runtime / network]
        N2[Worker node 2\nkubelet / runtime / network]
        N3[Worker node 3\nkubelet / runtime / network]
        APP1[Application Pods]
        APP2[Application Pods]
        APP3[Application Pods]
        N1 --> APP1
        N2 --> APP2
        N3 --> APP3
    end
    API <--> N1
    API <--> N2
    API <--> N3
    APP1 <--> APP2
    APP2 <--> APP3
```

Sơ đồ thể hiện quan hệ logic. Trong nhiều cluster, các thành phần control plane chạy dưới dạng static Pod trên node control plane; etcd có thể chạy cùng node (stacked) hoặc trên các node riêng. Với Kubernetes managed, nhà cung cấp có thể vận hành control plane thay cho người dùng, nhưng workload vẫn chạy trên node/data plane do cluster cung cấp.

## 3. Những thành phần ảnh hưởng tới control plane availability

### 3.1. Kubernetes API Server

API server là điểm vào chính của Kubernetes API. `kubectl`, controller, scheduler, kubelet và các integration khác gửi request tới API server để đọc hoặc thay đổi tài nguyên.

Nếu API server không sẵn sàng:

- Người vận hành có thể không chạy được `kubectl get`, `apply`, `delete` hoặc các thao tác quản trị khác.
- Controller không thể đọc hoặc ghi trạng thái qua API để tiếp tục reconciliation.
- Scheduler không thể nhận Pod chưa được gán node hoặc ghi kết quả binding.
- Kubelet không nhận được thay đổi Pod spec và không thể báo cáo trạng thái mới lên API server.
- Các hệ thống triển khai, autoscaling hoặc operator phụ thuộc Kubernetes API có thể bị đình trệ.

API server có thể được triển khai nhiều instance phía sau load balancer. Nhiều instance giúp giảm phụ thuộc vào một tiến trình hoặc một máy đơn lẻ, nhưng vẫn cần endpoint, chứng chỉ, DNS, load balancer và kết nối tới etcd hoạt động.

### 3.2. etcd

etcd là kho key-value phân tán lưu trạng thái của Kubernetes, gồm thông tin tài nguyên, cấu hình và metadata. API server cần etcd để đọc/ghi trạng thái cluster.

etcd sử dụng consensus dựa trên quorum. Với cụm có (N) thành viên, quorum là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Số thành viên etcd | Quorum cần có | Số thành viên có thể mất mà vẫn còn quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Với ba thành viên, cluster vẫn có thể chấp nhận thay đổi khi một thành viên lỗi nếu hai thành viên còn lại liên lạc được và hoạt động tốt. Nếu mất quorum, etcd không thể tiếp tục commit thay đổi mới một cách an toàn; API server có thể không phục vụ được các thao tác cần đọc/ghi dữ liệu.

Thêm thành viên etcd không đồng nghĩa availability luôn tăng. Thành viên cần được đặt trên các failure domain độc lập, có network latency phù hợp, dung lượng đĩa và I/O ổn định. Năm thành viên đặt cùng một vùng nguồn điện hoặc cùng một rack vẫn có thể cùng mất khi failure domain đó gặp sự cố.

### 3.3. Scheduler và Controller Manager

Scheduler theo dõi Pod chưa được gán node, đánh giá requests, affinity, taints/tolerations, topology và các ràng buộc khác rồi chọn node phù hợp. Nếu scheduler ngừng hoạt động, Pod mới hoặc Pod thay thế có thể ở trạng thái Pending vì chưa được gán node; các Pod đã chạy không tự dừng chỉ vì scheduler không hoạt động.

Controller Manager chạy các controller như Deployment/ReplicaSet, Node, Job và EndpointSlice controller (tùy thành phần controller được triển khai). Nếu controller ngừng hoạt động, trạng thái hiện có có thể tiếp tục tồn tại nhưng các hành động đối soát mới bị trì hoãn. Ví dụ, Pod bị xóa có thể chưa được tạo lại, hoặc thay đổi replica chưa được thực thi.

Scheduler và controller manager thường có nhiều replica với cơ chế leader election để chỉ một instance hoạt động ở vai trò leader tại một thời điểm cho mỗi nhóm chức năng. Các instance dự phòng giúp tiếp quản khi leader lỗi, nhưng quá trình bầu chọn và kết nối API vẫn cần thời gian.

### 3.4. Các thành phần control plane khác

Cloud Controller Manager tích hợp Kubernetes với nền tảng hạ tầng, ví dụ quản lý node, route hoặc load balancer cloud. Nếu thành phần này lỗi, một số thao tác phụ thuộc cloud provider có thể bị chậm hoặc không hoàn tất dù API server vẫn hoạt động.

Admission webhook, API extension, CRD controller và operator cũng có thể ảnh hưởng tới khả năng xử lý một số request API. Ví dụ, một webhook cấu hình sai hoặc không truy cập được có thể làm request tạo tài nguyên bị timeout nếu failure policy và timeout được đặt không phù hợp. Vì vậy, control plane availability cần xét cả dependency mở rộng, không chỉ API server và etcd.

## 4. Application availability được đo ở nơi người dùng cảm nhận

Ứng dụng sẵn sàng khi chức năng cần thiết thực sự phục vụ được người dùng hoặc hệ thống phụ thuộc. Trạng thái `Running` của Pod chỉ cho biết container đã được khởi chạy; nó không chứng minh request nghiệp vụ thành công.

Một ứng dụng có thể không sẵn sàng dù control plane tốt trong các trường hợp:

- Tất cả replica đều NotReady hoặc crash loop.
- Service selector sai hoặc không có endpoint Ready.
- Ingress/API gateway không thể kết nối tới backend.
- Database, cache, message broker hoặc dịch vụ xác thực bị lỗi.
- Ứng dụng bị deadlock, cạn connection pool hoặc xử lý quá chậm.
- Storage bị lỗi khiến ứng dụng không đọc/ghi được dữ liệu.
- NetworkPolicy, service mesh hoặc DNS làm kết nối giữa các thành phần thất bại.

Ngược lại, nếu một Pod bị lỗi nhưng các replica khác tiếp tục phục vụ, application availability có thể vẫn đạt mục tiêu dù một thành phần trong cluster đang degraded.

### 4.1. Định nghĩa SLI và SLO

Để đo application availability, cần xác định một Service Level Indicator (SLI) phù hợp. Với API, một SLI phổ biến là tỷ lệ request hợp lệ được xử lý thành công trong giới hạn độ trễ:

\[
Availability = \frac{\text{Số request thành công}}{\text{Tổng số request hợp lệ}} \times 100\%
\]

Định nghĩa request thành công cần rõ ràng. Ví dụ, có thể tính HTTP 2xx và một số 3xx là thành công, còn 5xx hoặc timeout là thất bại; 4xx do dữ liệu client sai có thể được loại khỏi mẫu số nếu đó là quy ước SLI. Không có một quy tắc HTTP status dùng chung cho mọi sản phẩm.

SLO là mục tiêu cho SLI trong một cửa sổ thời gian. Ví dụ, dịch vụ đặt SLO availability 99,9% theo tháng và latency p95 dưới 300 ms. Nếu chỉ đo Pod Ready hoặc node Ready, đội vận hành có thể bỏ lỡ việc người dùng thực tế đang gặp lỗi.

### 4.2. Availability theo thời gian

Với mô hình tính theo thời gian:

\[
Availability = \frac{T_{total} - T_{downtime}}{T_{total}} \times 100\%
\]

Trong cửa sổ 365 ngày, mức availability lý thuyết tương ứng với thời gian downtime tối đa gần đúng:

| Mục tiêu availability | Downtime tối đa trong 365 ngày |
| ---: | ---: |
| 99% | 3 ngày 15 giờ 36 phút |
| 99,9% | 8 giờ 45 phút 36 giây |
| 99,95% | 4 giờ 22 phút 48 giây |
| 99,99% | 52 phút 34 giây |

Đây là phép quy đổi tham khảo theo một năm 365 ngày; SLO thực tế có thể tính theo tháng, theo request hoặc loại trừ một số sự kiện theo hợp đồng dịch vụ.

## 5. Điều gì xảy ra khi control plane gián đoạn nhưng ứng dụng vẫn chạy?

Đây là tình huống quan trọng để phân biệt hai loại availability. Giả sử API server và etcd tạm thời không thể phục vụ request, nhưng worker node vẫn hoạt động, container vẫn chạy và mạng data plane không bị ảnh hưởng.

Trong khoảng thời gian đó, có thể xảy ra các hiện tượng:

- Container đang chạy tiếp tục xử lý request.
- Kubelet trên node tiếp tục quản lý container đã được giao, theo dõi tiến trình và thực hiện restart theo Pod spec đã nhận.
- Luồng mạng hiện hữu và cấu hình Service đã được cài trên node thường tiếp tục hoạt động.
- Ứng dụng tiếp tục gọi dependency nếu network, DNS, storage và dependency vẫn hoạt động.
- Các thao tác mới cần Kubernetes API có thể thất bại hoặc timeout.
- Scheduler không thể lập lịch Pod mới nếu không truy cập được API.
- Controller không thể thực hiện đầy đủ reconciliation, ví dụ tạo Pod thay thế hoặc cập nhật endpoint qua API.
- Kubelet không thể gửi trạng thái mới hoặc nhận thay đổi Pod spec từ API server trong thời gian mất kết nối.

Điều này có nghĩa một ứng dụng có thể vẫn đạt SLO trong một khoảng thời gian khi control plane không sẵn sàng. Tuy nhiên, khả năng tự phục hồi ở cấp cluster bị suy giảm: nếu Pod tiếp tục lỗi, node hỏng hoặc cần scale out trong lúc control plane gián đoạn, hệ thống có thể không tạo được thay thế kịp thời.

Không nên hiểu rằng mọi chức năng data plane luôn tiếp tục trong mọi sự cố control plane. Một số plugin mạng, gateway, storage provisioner hoặc policy controller có thể phụ thuộc API server hoặc control plane riêng. Hành vi thực tế phụ thuộc CNI, kube-proxy/eBPF implementation, CSI driver, service mesh và cách từng thành phần cache cấu hình.

## 6. Điều gì xảy ra khi control plane tốt nhưng ứng dụng không sẵn sàng?

Giả sử API server, etcd, scheduler và controller manager hoạt động bình thường. Người vận hành có thể tạo Deployment, xem Pod và cập nhật cấu hình. Tuy nhiên, nếu ứng dụng có lỗi logic hoặc dependency không sẵn sàng, request vẫn thất bại.

Ví dụ:

1. Deployment có ba replica và cả ba Pod đều `Running`.
2. Readiness endpoint trả lỗi vì connection pool tới database đã cạn.
3. Pod chuyển sang NotReady và không được chọn làm endpoint Ready của Service.
4. EndpointSlice có thể không còn endpoint Ready.
5. Service không có backend phù hợp để chuyển request; client nhận lỗi hoặc timeout.
6. Control plane vẫn khỏe vì API và controller vẫn hoạt động bình thường.

Trong tình huống này, tăng số replica có thể không giúp nếu database là điểm nghẽn chung. Cần đo SLI ứng dụng, kiểm tra dependency và tìm nguyên nhân ở đúng lớp.

## 7. Ma trận sự cố: lớp nào lỗi và ảnh hưởng gì?

| Sự cố | Control plane availability | Application availability | Hành động cần ưu tiên |
| --- | --- | --- | --- |
| Một API server instance lỗi, instance khác vẫn phục vụ | Có thể vẫn đạt | Thường không đổi | Kiểm tra load balancer và thay thế instance lỗi |
| etcd mất quorum | Suy giảm nghiêm trọng hoặc không khả dụng cho thao tác ghi | Workload hiện hữu có thể tiếp tục trong ngắn hạn | Khôi phục quorum/etcd, bảo vệ dữ liệu và tránh thao tác phá hủy |
| Scheduler dừng | API có thể vẫn truy cập được nhưng Pod mới khó được gán node | Workload đang chạy có thể tiếp tục; capacity thay thế giảm | Khôi phục scheduler và theo dõi Pod Pending |
| Controller Manager dừng | API vẫn có thể phục vụ request | Workload hiện hữu có thể chạy; reconciliation suy giảm | Khôi phục controller và kiểm tra sai lệch desired/actual state |
| Toàn bộ control plane mất kết nối | Không thể quản trị cluster bình thường | Traffic hiện hữu có thể vẫn chạy nếu data plane còn khỏe | Khôi phục control plane; theo dõi node và ứng dụng độc lập |
| Một worker node lỗi | Control plane có thể vẫn khỏe | Có thể giảm replica hoặc mất một phần capacity | Đánh giá Pod, node, storage và tạo thay thế khi an toàn |
| Tất cả Pod backend NotReady | Control plane có thể vẫn khỏe | Không sẵn sàng | Khôi phục ứng dụng/dependency và kiểm tra EndpointSlice |
| Database dùng chung lỗi | Control plane thường không bị ảnh hưởng | Nhiều ứng dụng phụ thuộc có thể lỗi | Khôi phục database, failover và kiểm tra tính nhất quán dữ liệu |
| CNI hoặc dataplane node lỗi | Control plane có thể vẫn khỏe | Kết nối Pod có thể gián đoạn | Kiểm tra plugin mạng, route, policy và node cụ thể |

Ma trận này mô tả xu hướng phổ biến. Một sự cố có thể lan qua nhiều lớp, ví dụ control plane mất quorum đồng thời gateway hoặc node cũng bị lỗi. Khi điều tra, cần ghi nhận phạm vi ảnh hưởng thực tế thay vì gán mọi triệu chứng cho một thành phần.

## 8. Thiết kế control plane có tính sẵn sàng cao

Control plane HA cần loại bỏ điểm lỗi đơn lẻ và đặt các thành phần trên failure domain phù hợp.

### 8.1. Nhiều API server phía sau load balancer

Triển khai nhiều API server instance giúp request vẫn được xử lý khi một instance lỗi. Load balancer cần health check endpoint phù hợp, cấu hình TLS và DNS ổn định. API server instances cần truy cập cùng etcd cluster và có cấu hình tương thích.

Nhiều API server không giải quyết được lỗi etcd mất quorum, DNS chung bị lỗi hoặc load balancer là single point of failure. Những dependency này cũng cần HA và kiểm thử.

### 8.2. etcd có quorum và phân bố failure domain

Với etcd, số thành viên lẻ thường được chọn để đạt cân bằng giữa khả năng chịu lỗi và chi phí. Ba thành viên có thể chịu được một thành viên lỗi; năm thành viên có thể chịu được hai thành viên lỗi nếu các node còn lại vẫn liên lạc và đạt điều kiện quorum.

Đặt các thành viên trên các node và vùng lỗi độc lập, dùng storage có latency ổn định, theo dõi disk fsync latency, database size, leader changes và network RTT. Backup snapshot etcd định kỳ và kiểm thử quy trình restore trong môi trường an toàn.

Snapshot backup không thay thế quorum đang hoạt động. Khi etcd mất quorum, không nên tùy tiện khởi tạo một cluster mới từ dữ liệu rời rạc; cần làm theo quy trình disaster recovery để bảo toàn revision và tính nhất quán.

### 8.3. Scheduler và Controller Manager có dự phòng

Nhiều instance scheduler/controller manager có thể chạy với leader election. Cần theo dõi trạng thái leader, lease renewals, lỗi API và log của các thành phần. Leader election chỉ giúp chuyển vai trò; nó không khắc phục được API server hoặc etcd đang lỗi.

### 8.4. Phân bố control plane qua vùng lỗi

Nếu hạ tầng hỗ trợ nhiều availability zone, đặt control plane và etcd trên các vùng độc lập để giảm nguy cơ một sự cố vùng làm mất toàn bộ quorum. Cần tính đến network latency giữa các vùng và đặc tính storage. Không nên đặt các thành viên etcd quá xa nhau nếu latency làm chậm commit.

### 8.5. Kubernetes managed

Với dịch vụ Kubernetes managed, nhà cung cấp thường vận hành một phần hoặc toàn bộ control plane, gồm API server, etcd và các thành phần điều phối. Người dùng vẫn cần hiểu SLA và phạm vi trách nhiệm: nhà cung cấp có thể bảo đảm control plane endpoint, nhưng không mặc nhiên bảo đảm ứng dụng, worker node, CNI, storage, database hay ingress của khách hàng.

## 9. Thiết kế application availability độc lập với control plane

Ứng dụng cần có khả năng chịu lỗi ở lớp workload và dependency:

- Chạy nhiều replica trên các node và failure domain khác nhau.
- Dùng topology spread constraints hoặc anti-affinity để tránh tập trung mọi replica trên một node/vùng.
- Cấu hình readiness probe phản ánh khả năng phục vụ thực tế; không dùng liveness để restart hàng loạt khi dependency tạm thời chậm.
- Dùng Service và EndpointSlice thay vì ghi cứng Pod IP.
- Đặt resource requests hợp lý và dự phòng capacity để thay Pod khi có node lỗi.
- Thiết kế timeout, retry có giới hạn, circuit breaker và graceful degradation cho dependency.
- Bảo vệ dữ liệu bằng replication, backup, restore và kiểm tra consistency.
- Dùng PodDisruptionBudget để kiểm soát một số voluntary disruptions; hiểu rằng PDB không ngăn node crash hoặc mọi lỗi ngoài ý muốn.
- Có ingress/gateway, DNS, storage và database HA tương ứng với SLO của ứng dụng.

Ví dụ, Deployment ba replica trải trên ba node khác nhau có thể tiếp tục phục vụ khi một node lỗi. Nhưng nếu cả ba replica cùng gọi một database đơn lẻ và database đó hỏng, application availability vẫn có thể về 0. Thiết kế HA phải bao gồm toàn bộ đường đi request và các dependency thiết yếu.

## 10. Availability của control plane và application cần SLI riêng

Không nên gộp mọi metric vào một chỉ số “cluster healthy”. Mỗi lớp cần SLI phù hợp:

| Lớp | SLI/metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Kubernetes API | Tỷ lệ request thành công, API latency p95/p99, 5xx, timeout | Người vận hành và controller có truy cập API được không? |
| etcd | Quorum, leader changes, proposal failures, fsync/commit latency, disk space | Trạng thái cluster có được lưu an toàn và kịp thời không? |
| Scheduler | Pending Pods theo thời gian, scheduling latency, scheduling errors | Pod mới có được đặt lên node phù hợp không? |
| Controller Manager | Reconciliation delay, workqueue depth, leader status, controller errors | Desired state có được đối soát kịp thời không? |
| Node/data plane | Node Ready, kubelet errors, runtime health, CNI errors, disk/memory pressure | Pod có thể tiếp tục chạy và giao tiếp không? |
| Service networking | Endpoint Ready, DNS success, connection errors, packet drops | Request có tới được backend không? |
| Application | Request success ratio, latency, saturation, error rate, SLO burn rate | Người dùng có thực hiện được chức năng không? |
| Dependency | Database availability, replication lag, queue age, storage latency | Thành phần phụ thuộc có đáp ứng yêu cầu không? |

### 10.1. Đo control plane

Theo dõi tỷ lệ request Kubernetes API thành công và độ trễ, không chỉ ping endpoint. Một API server có thể trả lời health check nhưng request tạo tài nguyên vẫn lỗi do etcd hoặc admission webhook. Với etcd, theo dõi quorum và khả năng commit; với scheduler/controller manager, theo dõi leader election và độ trễ xử lý.

Các endpoint health của Kubernetes như `/livez` và `/readyz` có thể hỗ trợ kiểm tra trạng thái API server. Cần dùng đúng endpoint và quyền truy cập; một lần health check thành công không thay thế việc theo dõi request thực tế và các dependency phía sau.

### 10.2. Đo application availability

Đặt synthetic probe hoặc kiểm tra từ góc nhìn client để xác minh một hành trình nghiệp vụ đại diện, ví dụ đăng nhập, tạo đơn hàng hoặc đọc dữ liệu. Kết hợp metric ứng dụng, log và distributed tracing để xác định lớp gây lỗi.

Nếu chỉ dùng Pod Ready làm SLI, ứng dụng có thể được xem là khỏe dù trả lỗi nghiệp vụ. Nếu chỉ dùng synthetic probe đơn lẻ, có thể bỏ lỡ lỗi chỉ ảnh hưởng một phần tenant hoặc một số vùng. Nên kết hợp request metrics thực tế với kiểm tra tổng hợp và phân tích theo khu vực/tenant phù hợp.

## 11. Chẩn đoán theo câu hỏi: ai đang không sẵn sàng?

Khi có cảnh báo, trước hết xác định người dùng đang gặp lỗi gì và phạm vi ảnh hưởng ra sao. Sau đó phân tách control plane, node/data plane, ứng dụng và dependency.

### 11.1. Khi Kubernetes API không truy cập được

Kiểm tra:

1. DNS và load balancer endpoint của API server.
2. Health/readiness của các API server instance.
3. Kết nối API server tới etcd và trạng thái quorum.
4. Admission webhook hoặc API extension có đang chặn request không.
5. Chứng chỉ, thời gian hệ thống, network policy và firewall giữa control plane.
6. Log control plane và metric lỗi/latency.

Nếu API server không sẵn sàng, các lệnh `kubectl` có thể thất bại. Không nên kết luận ứng dụng cũng đã dừng; hãy kiểm tra từ client/application monitoring độc lập.

### 11.2. Khi Pod thay thế không được tạo

Kiểm tra Deployment/ReplicaSet desired replicas, Pod Pending, scheduler events, node allocatable, quota, PVC và taints/tolerations. Nếu API server hoặc scheduler lỗi, Pod object có thể tồn tại nhưng chưa được gán node. Nếu controller lỗi, desired state có thể chưa được chuyển thành Pod object.

### 11.3. Khi Pod Ready nhưng người dùng vẫn gặp lỗi

Kiểm tra Service selector, EndpointSlice, ingress/gateway, DNS, network policy, mesh policy và dependency. Xem latency, error rate, trace và log ứng dụng. Readiness chỉ có ý nghĩa khi endpoint phản ánh đúng hợp đồng phục vụ mà ứng dụng định nghĩa.

### 11.4. Một số lệnh quan sát

```bash
# Kiểm tra khả năng truy cập Kubernetes API
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'

# Xem node và Pod
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Xem số replica và trạng thái Deployment
kubectl get deployments -A
kubectl describe deployment <deployment-name> -n <namespace>

# Xem endpoint của Service
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name>

# Xem sự kiện gần đây
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Kiểm tra API server discovery/version
kubectl version
```

Các lệnh API health yêu cầu kubeconfig và quyền truy cập phù hợp. Với cluster managed, không phải lúc nào người dùng cũng có quyền xem log hoặc metric etcd, scheduler và controller manager; khi đó cần dùng dashboard/telemetry do nhà cung cấp cung cấp.

## 12. Ví dụ tình huống: control plane gián đoạn trong khi API vẫn phục vụ

Giả sử một cluster có ba worker node, Deployment `orders-api` chạy ba replica và Service trỏ tới các Pod Ready. API server tạm thời không truy cập được do sự cố etcd.

Trong vài phút đầu:

- Các Pod hiện hữu trên worker node có thể tiếp tục xử lý request.
- Service routing đã được cài trên node có thể tiếp tục chuyển traffic tới endpoint đã biết.
- Kubelet vẫn giám sát tiến trình cục bộ và có thể restart container theo cấu hình đã nhận.
- Người vận hành không thể dựa vào `kubectl` để thay đổi hoặc kiểm tra trạng thái mới.
- Nếu một Pod bị xóa hoặc một node mất, controller/scheduler không thể hoàn tất quá trình thay thế trong lúc API không khả dụng.

Khi control plane phục hồi, các thành phần tiếp tục đọc trạng thái, xử lý watch/event và reconciliation. Có thể xuất hiện một đợt xử lý backlog hoặc cập nhật endpoint. Đội vận hành cần kiểm tra Pod, node, EndpointSlice và SLO ứng dụng sau khi API server trở lại.

Tình huống này cho thấy ứng dụng có thể có availability cao hơn control plane trong một cửa sổ ngắn, nhưng khả năng tự phục hồi và thay đổi cấu hình của cluster đã suy giảm. Nếu control plane gián đoạn lâu, một lỗi ứng dụng hoặc node tiếp theo có thể biến thành downtime thực sự.

## 13. Kiểm thử khả năng chịu lỗi ở cả hai lớp

HA không nên chỉ được đánh giá bằng sơ đồ kiến trúc. Cần diễn tập có kiểm soát và quan sát kết quả:

- **Control plane:** kiểm thử failover API server instance, leader election scheduler/controller manager và tình huống mất một thành viên etcd trong môi trường thử nghiệm.
- **Data plane:** drain một node theo quy trình, kiểm tra Pod replacement, scheduling, PDB, volume attach và thời gian phục hồi.
- **Application:** dừng một Pod, làm chậm dependency trong môi trường thử nghiệm, kiểm tra readiness, retry, circuit breaker và SLO.
- **Networking:** kiểm tra DNS, CNI, gateway và service mesh khi một endpoint hoặc node bị mất.
- **Disaster recovery:** diễn tập restore etcd snapshot và backup dữ liệu ứng dụng; đo RTO/RPO thực tế.

Không thử tắt đồng thời nhiều thành viên etcd hoặc làm mất quorum trên production để “xác nhận HA”. Các thử nghiệm cần có kế hoạch, failure domain rõ ràng, điều kiện dừng và quy trình rollback.

RTO (*Recovery Time Objective*) là thời gian mục tiêu để khôi phục dịch vụ sau sự cố. RPO (*Recovery Point Objective*) là mức mất dữ liệu tối đa có thể chấp nhận, biểu diễn bằng thời gian hoặc điểm dữ liệu. RTO/RPO của control plane và của ứng dụng có thể khác nhau; cần định nghĩa riêng cho etcd state và dữ liệu nghiệp vụ.

## 14. Những nhầm lẫn thường gặp

1. **API server khỏe nghĩa là ứng dụng khỏe:** API server chỉ chứng minh một phần control plane hoạt động; cần đo request nghiệp vụ.
2. **API server lỗi thì mọi Pod dừng:** Pod hiện hữu có thể tiếp tục chạy trên node nếu runtime và data plane còn khỏe.
3. **Control plane lỗi không ảnh hưởng ứng dụng:** traffic hiện hữu có thể tiếp tục, nhưng khả năng tạo Pod mới, scale, cập nhật và tự phục hồi bị suy giảm.
4. **Pod Running nghĩa là service available:** Pod có thể NotReady, không có endpoint hoặc dependency lỗi.
5. **Ba API server đồng nghĩa control plane HA:** etcd, load balancer, DNS, network và admission dependencies cũng cần HA.
6. **Có ba etcd member là đủ:** cần quorum, failure domain độc lập, latency và storage ổn định.
7. **Managed Kubernetes bảo đảm toàn bộ ứng dụng:** SLA control plane của provider không tự bao gồm mọi worker, storage, network và dependency của ứng dụng.
8. **PDB bảo vệ trước node crash:** PDB chủ yếu kiểm soát voluntary disruption qua Eviction API, không ngăn mọi lỗi ngoài ý muốn.
9. **Khôi phục control plane đồng nghĩa khôi phục dữ liệu ứng dụng:** etcd snapshot không thay thế backup database hoặc file nghiệp vụ.

## 15. Câu hỏi tự kiểm tra

1. Application availability khác control plane availability ở mục tiêu đo như thế nào?
2. Khi API server không truy cập được, vì sao một số Pod và Service vẫn có thể tiếp tục phục vụ request?
3. Thành phần nào lưu trạng thái cluster và vì sao etcd cần quorum?
4. Scheduler dừng ảnh hưởng tới Pod đang chạy và Pod mới ra sao?
5. Vì sao control plane khỏe không bảo đảm ứng dụng sẵn sàng?
6. Một API có ba replica nhưng database đơn lẻ bị lỗi sẽ ảnh hưởng availability như thế nào?
7. Những dependency nào cần được tính khi thiết kế control plane HA?
8. Nên dùng những SLI/metric nào để đo riêng API server, etcd, scheduler và ứng dụng?
9. RTO và RPO của control plane khác gì với RTO/RPO dữ liệu nghiệp vụ?

Độ sẵn sàng của Kubernetes cluster và độ sẵn sàng của ứng dụng cần được thiết kế, đo lường và diễn tập riêng. Control plane bảo đảm khả năng quản trị và điều phối; data plane cùng các dependency thực thi workload và phục vụ traffic. Khi cả hai lớp có cơ chế dự phòng phù hợp, được quan sát bằng SLI riêng và có quy trình phục hồi đã kiểm thử, hệ thống mới có thể duy trì dịch vụ trước nhiều loại sự cố khác nhau.
