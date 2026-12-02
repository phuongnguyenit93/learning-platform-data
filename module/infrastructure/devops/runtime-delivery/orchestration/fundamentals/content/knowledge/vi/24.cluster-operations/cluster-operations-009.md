# Đánh giá tác động khi dịch vụ điều khiển không truy cập được

Kubernetes tách phần điều khiển cluster (control plane) khỏi phần chạy workload trên các node (data plane). Control plane lưu trạng thái mong muốn, tiếp nhận thao tác quản trị, lập lịch Pod và điều phối các controller. Data plane gồm kubelet, container runtime, mạng và volume trên node để chạy container và chuyển traffic.

Khi không truy cập được dịch vụ điều khiển, cluster thường mất khả năng quản trị và tự điều chỉnh trước khi các container đang chạy bị dừng. Pod hiện có có thể tiếp tục phục vụ nhờ trạng thái và cấu hình đã được node nạp; tuy nhiên, việc tạo Pod mới, thay thế Pod lỗi, cập nhật endpoint, scale workload hoặc phát hiện node hỏng có thể bị trì hoãn. Mức độ ảnh hưởng phụ thuộc thành phần nào mất kết nối, thời gian gián đoạn và cách CNI, CSI, DNS, load balancer cùng ứng dụng được triển khai.

Vì vậy, cần phân biệt API server không truy cập được, etcd mất quorum, scheduler dừng, controller manager dừng và đường mạng từ node tới control plane bị lỗi. Các tình huống này có triệu chứng khác nhau và cần cách phục hồi khác nhau.

## 1. Control plane và data plane làm những việc gì?

Control plane điều khiển trạng thái cluster. Data plane thực thi trạng thái đã được phân phối tới node.

| Thành phần | Vai trò chính | Nếu thành phần không hoạt động |
| --- | --- | --- |
| kube-apiserver | Cổng API trung tâm; xác thực, phân quyền, admission và cung cấp API resources | Client và các thành phần cluster không thể thực hiện thao tác API mới hoặc watch trạng thái |
| etcd | Kho key-value lưu trạng thái cluster mà API server quản lý | API server không thể đọc/ghi trạng thái bền vững khi mất quorum; thao tác quản trị bị gián đoạn nghiêm trọng |
| kube-scheduler | Chọn node cho Pod chưa được gán node | Pod mới hoặc Pod thay thế ở trạng thái Pending vì chưa được lập lịch |
| kube-controller-manager | Chạy các controller như Deployment/ReplicaSet, Node, Job, CronJob, EndpointSlice, HPA và nhiều controller khác | Trạng thái mong muốn không được hội tụ; workload lỗi hoặc thiếu replica có thể không được phục hồi |
| cloud-controller-manager | Tích hợp cluster với dịch vụ cloud như node lifecycle, route hoặc load balancer tùy provider | Một số thao tác cloud-backed có thể không được cập nhật hoặc hoàn tất |
| kubelet | Agent trên từng node; quản lý Pod được giao, container, probe và báo trạng thái | Pod trên node đó có thể không được quản lý hoặc báo cáo đúng; node có thể bị xem là mất liên lạc |
| Container runtime | Tạo và chạy container trên node | Container mới không thể khởi chạy trên node; container hiện có có thể tiếp tục tùy lỗi runtime |
| CNI và dataplane mạng | Cấp mạng Pod và chuyển traffic theo implementation | Pod networking hoặc traffic có thể lỗi; phạm vi phụ thuộc CNI và trạng thái đã lập trình |
| kube-proxy hoặc service dataplane tương đương | Lập trình đường chuyển tiếp Service trên node | Luồng Service có thể tiếp tục theo cấu hình cuối cùng, nhưng thay đổi endpoint có thể không được cập nhật |
| CSI node plugin/controller | Mount volume và thực hiện thao tác storage | Volume đang mount có thể tiếp tục hoạt động; attach/detach hoặc mount mới có thể bị ảnh hưởng |

Không phải mọi cluster đều chạy kube-proxy. Một số CNI hoặc eBPF dataplane thực hiện chức năng Service routing thay thế. Tương tự, control plane của Kubernetes managed service có thể do nhà cung cấp vận hành và không hiển thị trực tiếp như các Pod trên node.

### Luồng điều khiển tổng quát

~~~mermaid
flowchart TB
    U[Operator / GitOps / API client] --> A[kube-apiserver]
    A <--> E[(etcd)]
    A --> S[kube-scheduler]
    A --> C[kube-controller-manager]
    S --> A
    C --> A
    A <--> K[kubelet trên node]
    K --> R[Container runtime]
    R --> P[Pod và ứng dụng]
    P --> N[Node networking / Service dataplane]
    N --> T[Client traffic]
~~~

API server là điểm giao tiếp trung tâm. Scheduler và controller đọc trạng thái qua API rồi ghi kết quả trở lại API. Kubelet nhận Pod assignment và cấu hình từ API, sau đó quản lý container tại node. Khi API không truy cập được, các node thường vẫn có thể tiếp tục thực thi Pod đã nhận, nhưng các vòng điều khiển cần trao đổi với API không thể cập nhật trạng thái.

## 2. Phân biệt các kiểu control plane outage

Không nên gọi mọi lỗi quản trị cluster là “Kubernetes chết”. Hãy xác định lớp bị lỗi trước khi quyết định phục hồi.

| Tình huống | Dấu hiệu điển hình | Tác động chính |
| --- | --- | --- |
| API endpoint không truy cập được | kubectl timeout, TLS/DNS/LB error hoặc connection refused | Operator, kubelet, scheduler và controller không giao tiếp được với API qua endpoint đó |
| kube-apiserver dừng | API readiness fail hoặc không có backend API server khỏe | Các API request và watch bị gián đoạn |
| etcd mất quorum | API server trả lỗi khi đọc/ghi trạng thái, log có lỗi etcd quorum/timeout | Không thể thực hiện các thao tác cần lưu trạng thái cluster |
| kube-scheduler dừng | API vẫn đọc/ghi được; Pod mới không có nodeName | Pod chưa được gán node nằm Pending |
| kube-controller-manager dừng | API vẫn hoạt động; replica, endpoint, Job hoặc node state không được reconcile | Cluster không tự hội tụ về trạng thái mong muốn |
| Node mất đường tới API | Node lease/status không cập nhật; node có thể bị đánh dấu Unknown/NotReady | Control plane không biết chính xác node còn khỏe hay không; node có thể vẫn chạy workload |
| Cloud controller hoặc API cloud lỗi | LoadBalancer/route/node metadata không cập nhật | Tài nguyên cloud mới hoặc thay đổi cloud-backed bị trì hoãn |

API server có thể không truy cập được vì bản thân process bị lỗi, load balancer hết backend khỏe, DNS sai, chứng chỉ hết hạn, firewall chặn, routing lỗi hoặc network partition. Cần phân biệt lỗi dịch vụ với lỗi đường truy cập từ một vị trí cụ thể.

## 3. Điều gì tiếp tục hoạt động khi API server không truy cập được?

Khi API server tạm thời mất kết nối nhưng node và container runtime vẫn khỏe, các tiến trình container đang chạy thường tiếp tục hoạt động. Kubelet quản lý container tại chỗ dựa trên Pod state đã nhận và tiếp tục chạy vòng giám sát cục bộ.

Các hoạt động có thể tiếp tục:

- Container đang chạy tiếp tục xử lý request hoặc background task.
- Kubelet tiếp tục kiểm tra startup, liveness và readiness probe tại node.
- Kubelet có thể restart container trong Pod hiện có theo restart policy khi process thoát hoặc liveness thất bại.
- Volume đã mount có thể tiếp tục phục vụ I/O nếu storage backend và node plugin còn hoạt động.
- Service dataplane trên node có thể tiếp tục chuyển traffic theo endpoint/rule đã lập trình trước đó.
- Các kết nối mạng hiện có có thể tiếp tục nếu đường truyền và endpoint đích vẫn khỏe.
- Static Pod do kubelet quản lý trực tiếp có thể tiếp tục chạy, bao gồm một số thành phần control plane trên self-managed cluster.

Đây là lý do một ứng dụng có thể vẫn phục vụ người dùng trong khi lệnh kubectl get pods bị timeout. Mất API không đồng nghĩa tất cả container bị dừng ngay lập tức.

### Các giới hạn quan trọng

Những hoạt động cần API hoặc controller có thể bị dừng hoặc dùng trạng thái cũ:

- Không tạo, sửa, xóa hoặc đọc object mới qua API khi endpoint không sẵn sàng.
- Scheduler không thể gán node cho Pod mới.
- Deployment/ReplicaSet controller không thể tạo Pod thay thế khi replica thiếu.
- Node controller không thể cập nhật trạng thái node và xử lý eviction theo cách bình thường.
- EndpointSlice controller không thể cập nhật danh sách endpoint mới.
- HPA không thể cập nhật số replica qua scale subresource.
- Job/CronJob controller không thể tạo Pod hoặc Job tiếp theo.
- Secret/ConfigMap thay đổi trên API không được phân phối tới Pod đang chạy trong thời gian mất kết nối.
- Các thao tác attach/detach volume cần controller/API có thể bị trì hoãn.

Kubelet vẫn chạy probe tại chỗ, nhưng kết quả readiness mới có thể không được ghi lên API. Do đó, endpoint đã lưu ở Service dataplane có thể không phản ánh tình trạng mới nhất của Pod.

## 4. Tác động tới từng workload

| Workload / chức năng | Khi control plane mất truy cập | Điều cần theo dõi |
| --- | --- | --- |
| Deployment đang đủ replica | Pod hiện có thường tiếp tục chạy | Lỗi ứng dụng, node health, readiness và traffic |
| Pod/container bị crash | Kubelet có thể restart container trong Pod hiện tại; Pod replacement do controller có thể không xảy ra | Restart count, exit code, Pod UID và replica thiếu |
| Pod bị xóa hoặc node hỏng | Không có scheduler/controller để tạo và đặt Pod thay thế | Số replica Ready và Pod Pending sau khi API phục hồi |
| Rolling update | Rollout có thể dừng giữa chừng; Pod cũ và mới cùng tồn tại theo trạng thái cuối cùng | Revision, available replicas, rollout progress |
| HPA | Số replica có thể giữ nguyên ở giá trị gần nhất | Metric hiện tại, desired replicas và thời điểm cập nhật cuối |
| Job | Pod Job đang chạy có thể tiếp tục; Job controller không tạo Pod retry mới hoặc cập nhật trạng thái completion qua API | Active/Succeeded/Failed và công việc chưa hoàn tất |
| CronJob | Lịch mới có thể bị lỡ vì controller không tạo Job | Missed schedules và nguy cơ dồn công việc sau phục hồi |
| StatefulSet | Pod hiện có có thể tiếp tục; thay thế, scale hoặc cập nhật thứ tự bị đình trệ | Quorum ứng dụng, PVC, node affinity và trạng thái replica |
| DaemonSet | Pod agent hiện có vẫn chạy; Pod trên node mới hoặc Pod bị mất không được tạo lại | Mức phủ node và agent health |
| Service/EndpointSlice | Rule hiện tại có thể tiếp tục; thay đổi endpoint không được cập nhật | Endpoint stale, Pod NotReady nhưng vẫn nhận traffic |
| ConfigMap/Secret | Giá trị đã được nạp vẫn có thể dùng; thay đổi mới không được phân phối | Credential rotation, projected volume và token expiry |
| Autoscaler | HPA hoặc Cluster Autoscaler có thể không reconcile | Pending Pods, desired replicas và node pool capacity |

Một workload có thể chịu được outage ngắn nếu đã có đủ replica khỏe, phân bố qua nhiều node/zone và dependency bên ngoài vẫn hoạt động. Nếu một Pod chết trong lúc outage, số bản sao phục vụ sẽ giảm cho tới khi control plane khôi phục và controller tạo Pod thay thế.

## 5. Service routing, EndpointSlice và DNS khi control plane gián đoạn

Service dataplane thường sử dụng cấu hình được đồng bộ trước đó. Khi API server mất kết nối, kube-proxy hoặc dataplane tương đương có thể tiếp tục dùng các rule và endpoint cuối cùng đã nạp.

Điều này có hai mặt:

- Nếu các Pod hiện tại vẫn khỏe, traffic có thể tiếp tục đi tới chúng mà không cần API server xử lý từng request.
- Nếu một Pod vừa chết hoặc readiness vừa chuyển NotReady, dataplane có thể chưa nhận được EndpointSlice mới và tiếp tục gửi traffic tới endpoint cũ.

EndpointSlice controller cần API để cập nhật endpoint object. Khi controller hoặc API không hoạt động, danh sách endpoint có thể stale. Ứng dụng cần timeout, retry an toàn và load balancer cần health check ở lớp phù hợp để giảm tác động của endpoint không còn phục vụ.

### DNS có thể còn trả lời nhưng dữ liệu có thể cũ

CoreDNS với Kubernetes plugin thường watch API và giữ dữ liệu/cache để trả lời truy vấn. Trong thời gian API gián đoạn, kết quả phụ thuộc trạng thái watch, cache, TTL và cấu hình plugin. Tên Service đã tồn tại có thể vẫn phân giải được; Service hoặc endpoint mới có thể chưa xuất hiện; headless Service có thể trả địa chỉ cũ.

Không nên coi DNS thành công là bằng chứng backend đang khỏe. Client cần xử lý connect timeout, connection reset và refresh discovery theo TTL phù hợp. Khi API phục hồi, cần xác nhận CoreDNS watch lại được và dữ liệu DNS phản ánh trạng thái mới.

## 6. Node mất kết nối tới API server

Node liên lạc với API server để gia hạn Lease, báo Node status và nhận thay đổi Pod. Nếu đường kết nối bị gián đoạn, node có thể tiếp tục chạy container hiện tại nhưng control plane không nhận heartbeat mới.

Control plane có thể đánh dấu node Unknown hoặc NotReady sau khoảng grace period cấu hình. Node controller có thể thêm taint như node.kubernetes.io/unreachable hoặc node.kubernetes.io/not-ready; việc eviction Pod phụ thuộc toleration, chính sách controller và thời gian chờ.

Các giá trị timeout/toleration có thể thay đổi theo phiên bản, cấu hình cluster và workload. Không dựa vào một con số mặc định để kết luận Pod sẽ bị di chuyển đúng thời điểm.

### Network partition tạo ra trạng thái không chắc chắn

Giả sử node A mất đường tới API nhưng vẫn truy cập được database và client traffic. Control plane có thể xem A là unreachable trong khi process trên A vẫn chạy. Nếu controller tạo Pod thay thế trên node B, hai bản sao ứng dụng có thể cùng hoạt động.

Với ứng dụng stateless, nhiều replica thường có thể chịu được tình huống này nếu xử lý request độc lập. Với database hoặc workload stateful, việc hai node cùng nghĩ mình là leader hoặc cùng ghi một volume có thể gây split-brain hoặc hỏng dữ liệu. Cần cơ chế quorum, fencing và storage attach semantics của ứng dụng/backend; không được giả định Kubernetes node status tự bảo đảm fencing hoàn chỉnh.

### Khi node kết nối lại

Kubelet đồng bộ trạng thái với API. Pod có thể được đánh giá lại theo trạng thái mong muốn hiện tại; một số Pod đã bị xóa khỏi API sẽ bị kết thúc khi node nhận được thay đổi. Trước khi cho node trở lại phục vụ, cần kiểm tra container, volume mount, CNI, kubelet, runtime và trạng thái ứng dụng.

## 7. Mất scheduler và mất controller manager khác nhau thế nào?

Hai thành phần đều quan trọng nhưng xử lý hai phần khác nhau của vòng điều khiển.

### Scheduler dừng

API server vẫn có thể nhận object. Deployment có thể tạo Pod object, nhưng Pod chưa có trường nodeName và không được gán node. Pod thường ở trạng thái Pending với event liên quan scheduling hoặc không có event mới nếu scheduler không hoạt động.

Tác động:

- Pod mới từ Deployment/Job/StatefulSet không được schedule.
- Pod đang chạy không bị scheduler di chuyển chỉ vì scheduler dừng.
- Kubelet trên node vẫn quản lý Pod đã được gán node.
- Việc scale up có thể làm tăng số Pod Pending thay vì tăng capacity thực tế.

### Controller manager dừng

API server và scheduler có thể vẫn hoạt động, nhưng các controller không thực hiện reconciliation. Ví dụ:

- Deployment/ReplicaSet không tạo hoặc xóa replica để khớp desired state.
- Node controller không cập nhật trạng thái node và không xử lý node failure theo cách bình thường.
- EndpointSlice controller không cập nhật endpoint.
- Job/CronJob controller không tạo retry hoặc Job theo lịch.
- HPA controller không cập nhật scale target.
- Một số controller volume, service account hoặc cloud integration có thể bị ảnh hưởng tùy thành phần.

Object có thể được tạo và lưu trong API nhưng không có controller thực hiện bước tiếp theo. Đây là biểu hiện điển hình của cluster có API nhưng mất khả năng tự điều phối.

## 8. etcd mất quorum và ý nghĩa của quorum

etcd lưu trạng thái bền vững của Kubernetes. Trong cluster etcd dùng Raft, các thành viên cần quorum để cam kết thay đổi. Quorum là đa số thành viên:

| Số thành viên etcd | Quorum cần có | Số thành viên có thể mất mà vẫn giữ quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Ví dụ cluster ba thành viên có thể tiếp tục hoạt động khi một thành viên hỏng, nếu hai thành viên còn lại giao tiếp và khỏe. Nếu chỉ còn một thành viên, cluster mất quorum và không thể commit thay đổi mới.

Mất quorum thường làm API server không thể thực hiện các thao tác cần đọc/ghi trạng thái bền vững. Container hiện tại có thể vẫn chạy trên node, nhưng quản trị, scheduling và reconciliation bị đình trệ.

### Không khởi động lại nhiều etcd member cùng lúc

Trong cluster ba thành viên, nếu dừng hai thành viên để bảo trì cùng lúc, cluster sẽ mất quorum. Thay đổi etcd cần được thực hiện tuần tự, xác minh health và membership sau mỗi bước. Không xóa data directory hoặc tạo member mới tùy tiện khi chưa có kế hoạch phục hồi.

### Snapshot backup và phục hồi

Backup etcd cần được kiểm tra khả năng restore, không chỉ xác nhận file snapshot đã được tạo. Quy trình backup/restore phải phù hợp phiên bản etcd/Kubernetes và mô hình self-managed hay managed control plane.

Khi bảo vệ backup, cần lưu cùng:

- etcd snapshot nhất quán và metadata thời điểm tạo.
- Encryption configuration và key cần để giải mã Secret đã mã hóa at rest.
- Chứng chỉ, trust chain và thông tin cần để dựng lại control plane theo quy trình bảo mật.
- Manifest cấu hình control plane, network, storage và admission cần thiết.
- Tài liệu về phiên bản Kubernetes, etcd và topology cluster.

Không restore snapshot vào cluster vẫn còn quorum khỏe chỉ vì API đang chậm. Restore là thao tác disaster recovery có thể thay thế trạng thái hiện tại và làm mất thay đổi sau thời điểm snapshot. Chỉ thực hiện theo runbook đã kiểm thử và có quyết định của người chịu trách nhiệm cluster.

## 9. Tác động tới ConfigMap, Secret, ServiceAccount và volume

### ConfigMap và Secret

Pod đang chạy có thể tiếp tục dùng environment variable đã nhận lúc container khởi động. File volume từ ConfigMap/Secret có thể giữ nội dung đã được kubelet nạp; cập nhật mới không được phân phối khi kubelet không liên lạc được API.

Nếu Secret đang rotation trong lúc API outage, một số Pod có thể tiếp tục dùng credential cũ. Khi credential cũ bị thu hồi ở hệ thống bên ngoài, ứng dụng có thể mất kết nối dù container vẫn Running. Cần phối hợp thời gian rotation với khả năng phục hồi control plane và thiết kế credential overlap nếu phù hợp.

Projected ServiceAccount token có vòng đời và cơ chế làm mới. Nếu kubelet không lấy được token mới từ API khi token cũ gần hết hạn, workload có thể mất khả năng gọi Kubernetes API hoặc dịch vụ phụ thuộc vào token đó. Không giả định token đã mount sẽ hợp lệ vô thời hạn.

### Volume và storage

Volume đang mount có thể tiếp tục phục vụ I/O nếu node, filesystem và storage backend khỏe. Tuy nhiên, thao tác mới như attach/detach, mount volume cho Pod thay thế hoặc xử lý node bị mất có thể cần API và CSI controller.

Với volume gắn một node, control plane outage làm việc xác định node cũ còn ghi dữ liệu hay không trở nên khó khăn hơn. Không cưỡng bức attach cùng volume lên node khác khi chưa có bằng chứng node cũ đã được fencing hoặc storage backend bảo đảm single-writer. Điều này đặc biệt quan trọng với database và filesystem không hỗ trợ multi-writer.

## 10. Autoscaling, Job và lịch chạy bị ảnh hưởng ra sao?

HPA controller cần metric và API để cập nhật số replica. Nếu controller manager hoặc API mất kết nối, HPA thường giữ scale target ở giá trị gần nhất. Metric có thể tiếp tục được thu thập nhưng không có quyết định scale mới được áp dụng.

Cluster Autoscaler cần đọc Pod Pending, node group và trạng thái cluster qua API. Nếu API không sẵn sàng, nó có thể không phát hiện hoặc không thực hiện scale node như bình thường. Hạ tầng cloud vẫn có thể hoạt động nhưng việc tích hợp với cluster bị đình trệ.

Job đang chạy có thể tiếp tục xử lý. Nếu Pod Job lỗi và cần Job controller tạo lần thử mới, retry có thể bị chậm. CronJob có thể bỏ lỡ lịch vì controller không tạo Job mới trong thời gian outage. Khi phục hồi, không nên giả định mọi lịch bị lỡ sẽ được chạy bù; hành vi còn phụ thuộc trường startingDeadlineSeconds, số lịch bị lỡ và trạng thái controller.

Nếu nhiều lịch hoặc workload cùng được xử lý sau khi API phục hồi, cluster có thể xuất hiện burst Pod, image pull, volume attach và request tới dependency. Cần giới hạn concurrency và quan sát backlog trước khi cho phép mọi batch chạy đồng thời.

## 11. Mức độ ảnh hưởng theo thời gian outage

Không có ngưỡng thời gian duy nhất phù hợp mọi cluster. Có thể đánh giá theo giai đoạn:

| Thời gian / giai đoạn | Tác động thường gặp | Câu hỏi vận hành |
| --- | --- | --- |
| Vài giây đầu | API request/watch lỗi thoáng qua; workload hiện tại thường chưa bị ảnh hưởng | Endpoint có tự failover sang API server khác không? |
| Outage kéo dài | Không có thay đổi API; controller và scheduler không cập nhật; metric và endpoint có thể stale | Replica hiện tại có đủ chịu tải? Có Pod nào crash hoặc node nào lỗi? |
| Node hoặc Pod phát sinh lỗi | Không tạo được Pod thay thế hoặc không cập nhật endpoint | Dịch vụ còn đủ replica và có rủi ro split-brain không? |
| Outage kéo dài qua lịch batch/rotation | CronJob bị lỡ, token/credential có thể hết hạn, backlog tăng | Có tác vụ nào cần chạy bù hoặc rotation cần xử lý? |
| Control plane phục hồi | Controller reconcile các thay đổi và backlog; có thể tạo nhiều thao tác đồng thời | Có cần giới hạn rollout, batch, autoscaling hoặc node provisioning không? |

Đánh giá availability nên dựa trên số replica Ready, traffic thành công, latency, error rate và khả năng chịu mất node/zone. Việc không truy cập được kubectl là tín hiệu control plane, không phải phép đo trực tiếp availability của ứng dụng.

## 12. Thiết kế để chịu được control plane outage

### Duy trì đủ replica và phân bố qua failure domain

Ứng dụng quan trọng nên có nhiều replica, readiness đúng và topology spread/anti-affinity phù hợp. Replica phải nằm trên nhiều node và zone để một sự cố node không làm mất toàn bộ capacity.

PDB giúp giới hạn voluntary eviction khi control plane hoạt động, nhưng không ngăn node/zone failure và không tự tạo capacity. Cần tính tài nguyên dự phòng để Pod thay thế có thể được schedule sau khi control plane phục hồi.

### Control plane HA

Với self-managed cluster, triển khai nhiều API server sau load balancer, đặt control plane trên failure domain độc lập và dùng etcd HA với quorum phù hợp. Scheduler và controller manager thường chạy nhiều instance với leader election để có thể tiếp quản khi leader lỗi.

Với managed Kubernetes, kiểm tra SLA/control plane architecture, endpoint private/public, cách provider thông báo sự cố, cơ chế backup và quy trình support. Không giả định managed control plane loại bỏ mọi lỗi API endpoint hoặc dependency mạng.

### Bảo vệ đường truy cập API

- Dùng endpoint ổn định qua load balancer hoặc endpoint do provider quản lý.
- Theo dõi DNS, TLS certificate expiry, firewall, route và private connectivity.
- Bảo đảm node subnet có thể truy cập API endpoint qua các đường dự phòng được thiết kế.
- Theo dõi API server latency, error rate, request saturation và etcd latency.
- Giới hạn client retry để không tạo request storm khi API phục hồi.

### Backup và kiểm thử phục hồi

- Tạo etcd snapshot theo RPO đã định.
- Lưu encryption key và cấu hình cần thiết ở nơi bảo vệ độc lập.
- Kiểm thử restore trong môi trường cô lập theo phiên bản tương ứng.
- Ghi rõ ai được phép phục hồi control plane và điều kiện kích hoạt.
- Đo RTO thực tế từ lúc phát hiện tới khi API và controller hoạt động ổn định.
- Kiểm thử mất một API server, mất một etcd member và mất kết nối từ một node.

### Giảm phụ thuộc runtime vào control plane

Ứng dụng không nên gọi Kubernetes API cho mọi request nghiệp vụ nếu không cần. Hãy cache cấu hình an toàn, dùng Service DNS/endpoint discovery chuẩn, xử lý credential rotation và retry có giới hạn. Không lưu trạng thái nghiệp vụ quan trọng chỉ trong Kubernetes object nếu ứng dụng cần tiếp tục xử lý trong lúc control plane outage.

## 13. Runbook khi không truy cập được dịch vụ điều khiển

### Bước 1: Xác định phạm vi

- Chỉ một người hoặc một mạng không truy cập được API, hay toàn bộ node và operator đều mất kết nối?
- API endpoint DNS có phân giải được không?
- TLS handshake có thành công không?
- Load balancer có backend API server khỏe không?
- Ứng dụng người dùng có tiếp tục phục vụ không?
- Node nào vẫn báo heartbeat và node nào có dấu hiệu network partition?

Không xóa Pod hoặc restart toàn bộ node chỉ vì kubectl timeout. Trước hết cần xác định lỗi ở API endpoint, network path, API server, etcd hay một controller riêng.

### Bước 2: Kiểm tra API readiness và đường truy cập

Khi endpoint có thể truy cập:

~~~bash
# Kiểm tra API server readiness và các dependency health check
kubectl get --raw='/readyz?verbose'

# Xem node và trạng thái control plane workloads
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide

# Kiểm tra Node Lease
kubectl get leases -n kube-node-lease
~~~

Nếu lệnh API không chạy được, kiểm tra DNS, route, firewall, load balancer và TLS từ nhiều vị trí mạng. Với managed cluster, kiểm tra trạng thái control plane và sự cố provider qua kênh quản trị độc lập.

### Bước 3: Nếu self-managed, kiểm tra control plane node

Trên control plane node, dùng quyền quản trị phù hợp để kiểm tra:

~~~bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since '30 minutes ago'
sudo crictl ps -a
~~~

Nếu control plane chạy bằng static Pod, kubelet và container runtime trên node quản lý các container API server, scheduler, controller manager và etcd. Xem log container tương ứng và cấu hình manifest trước khi thay đổi.

Với etcd, sử dụng client có đúng endpoint và TLS material của cluster:

~~~bash
etcdctl endpoint health --cluster
etcdctl endpoint status --cluster -w table
~~~

Các lệnh etcd cần chứng chỉ, CA và endpoint đúng; không sao chép lệnh với đường dẫn giả định vào production. Nếu mất quorum, dừng thao tác thay đổi membership và thực hiện runbook disaster recovery đã kiểm thử.

### Bước 4: Phục hồi đúng thứ tự

1. Khôi phục network path, DNS, load balancer hoặc endpoint API nếu đây là nguyên nhân.
2. Nếu etcd còn quorum, phục hồi member lỗi theo quy trình etcd; không restore snapshot thay thế trạng thái còn khỏe.
3. Khôi phục API server và xác nhận /readyz thành công.
4. Khôi phục scheduler và controller manager; kiểm tra leader election và log.
5. Khôi phục cloud controller, CSI/CNI control components và các integration liên quan nếu bị ảnh hưởng.
6. Xác minh node leases, Node conditions và Pod status được cập nhật trở lại.
7. Theo dõi controller reconcile; không kích hoạt hàng loạt rollout hoặc batch ngay lập tức.

Với managed Kubernetes, các bước khôi phục control plane thuộc nhà cung cấp. Người vận hành cluster tập trung kiểm tra endpoint, kết nối từ node/client, trạng thái workload và thông tin incident; không truy cập hoặc sửa etcd provider-managed.

### Bước 5: Kiểm tra trạng thái sau phục hồi

~~~bash
# Tìm Pod chưa được lập lịch và Pod chưa sẵn sàng
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get pods -A -o wide

# Kiểm tra rollout, HPA và workload hữu hạn
kubectl get deployments,statefulsets,daemonsets -A
kubectl get hpa,jobs,cronjobs -A

# Kiểm tra Service endpoints và sự kiện mới
kubectl get endpointslices -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
~~~

Xác nhận endpoint không còn trỏ tới Pod đã chết, Pod thay thế đã Ready, Job/CronJob không tạo backlog quá lớn và volume không bị attach đồng thời sai cách. Kiểm tra metric ứng dụng và dependency trước khi tuyên bố dịch vụ phục hồi hoàn toàn.

## 14. Những điều không nên làm trong lúc control plane outage

- Không xóa Pod hàng loạt để “buộc Kubernetes tạo lại”; controller có thể không hoạt động nên Pod mới không được tạo.
- Không drain nhiều node khi chưa xác nhận API, PDB, scheduler và capacity còn hoạt động.
- Không restart đồng thời các node đang giữ replica duy nhất hoặc quorum member.
- Không restore etcd snapshot khi chưa xác định cluster đã mất quorum và chưa có quyết định disaster recovery.
- Không xóa etcd data directory hoặc thay membership tùy tiện.
- Không cưỡng bức detach/attach volume khi node cũ có thể vẫn ghi.
- Không tăng HPA maxReplicas khi scheduler hoặc cluster autoscaler đang không hoạt động; việc đó chỉ có thể tạo thêm Pod Pending.
- Không chạy bù tất cả CronJob/Job cùng lúc khi API vừa phục hồi; kiểm tra backlog và giới hạn concurrency.
- Không coi Pod Running là bằng chứng endpoint, database hoặc ứng dụng vẫn phục vụ đúng.
- Không coi lệnh kubectl get thất bại là bằng chứng workload đã dừng.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| kubectl timeout nhưng API backend khỏe từ mạng khác | DNS, VPN, firewall, route hoặc private endpoint path | Thử từ nhiều mạng, kiểm tra DNS/TLS/LB |
| API server không Ready | etcd latency/quorum, admission webhook, API server saturation hoặc lỗi cấu hình | /readyz?verbose, API server logs, etcd health và webhook logs |
| API đọc được nhưng Pod mới Pending | Scheduler dừng hoặc không tìm được node phù hợp | Scheduler Pod/logs, Pod events, resource requests và taints |
| Deployment thiếu replica nhưng không tạo Pod mới | Controller manager/ReplicaSet controller dừng | Controller manager leader/logs và ReplicaSet events |
| Pod Ready thay đổi nhưng Service vẫn gửi traffic tới endpoint cũ | EndpointSlice controller hoặc dataplane chưa đồng bộ | EndpointSlice conditions, kube-proxy/CNI logs và health của Pod |
| Node hiển thị Unknown nhưng ứng dụng trên node vẫn trả request | Node mất kết nối API nhưng data plane còn chạy | Node Lease, kubelet logs, network partition và ứng dụng |
| CronJob bỏ lỡ lịch | CronJob controller/API outage hoặc starting deadline | CronJob status/events, startingDeadlineSeconds và lịch đã bỏ lỡ |
| Secret rotation không đến Pod | Kubelet không truy cập API hoặc ứng dụng không reload | Secret version, projected volume, kubelet logs và credential validity |
| etcd endpoint không đủ quorum | Nhiều member lỗi hoặc network partition | Member health, peer connectivity, disk latency và snapshot status |
| API phục hồi nhưng cluster tạo nhiều Pod/Job cùng lúc | Controller reconcile backlog hoặc missed batch workload | Pending/Active Pods, Job history, HPA, rate limit và dependency capacity |

## 16. Ví dụ tình huống: API server mất kết nối 20 phút

Giả sử cluster có ba replica của một API stateless, ba node ở ba zone và một database bên ngoài cluster. API server endpoint mất kết nối trong 20 phút; node và database vẫn khỏe.

**Trong thời gian outage:**

- Ba Pod API hiện có tiếp tục xử lý request nếu process và network còn khỏe.
- Kubelet vẫn restart container nếu process trong Pod thoát theo restart policy.
- Nếu một Pod bị xóa hoặc node hỏng, controller không thể tạo Pod thay thế qua API.
- EndpointSlice có thể không cập nhật khi readiness hoặc Pod membership thay đổi.
- HPA không cập nhật replica mới; CronJob không tạo Job theo lịch.
- Operator không thể dùng kubectl để sửa Deployment hoặc kiểm tra trạng thái cluster qua API.

**Khi API phục hồi:**

- Kubelet và controller gửi lại trạng thái; node lease được cập nhật.
- Deployment/ReplicaSet controller phát hiện replica thiếu và tạo Pod thay thế.
- Scheduler lập lịch Pod mới; CNI/CSI thực hiện network và volume setup.
- EndpointSlice và dataplane cập nhật endpoint.
- CronJob controller xử lý lịch bị lỡ theo deadline và giới hạn missed schedule.

Nếu không có node hoặc Pod nào hỏng trong 20 phút, người dùng có thể không nhận thấy gián đoạn ngoài việc quản trị bị mất. Nếu một node mất cùng lúc, dịch vụ có thể giảm từ ba xuống hai replica hoặc thấp hơn cho tới khi control plane phục hồi. Vì vậy, khả năng chịu outage phụ thuộc dự phòng workload và failure domain, không chỉ số lượng API server.

## 17. Những nhầm lẫn thường gặp

- **Mất API server đồng nghĩa container dừng ngay:** không đúng. Container hiện có thường tiếp tục chạy nhờ kubelet/runtime tại node.
- **Mất control plane thì mọi chức năng cluster vẫn tự phục hồi:** không đúng. Các controller cần API để reconcile, tạo Pod thay thế và cập nhật endpoint.
- **Pod Running nghĩa là Pod vẫn nhận traffic:** không nhất thiết. Readiness mới có thể không được cập nhật tới EndpointSlice/dataplane.
- **Scheduler dừng làm Pod đang chạy bị dừng:** không đúng. Scheduler chỉ lập lịch Pod chưa được gán node; kubelet quản lý Pod đã chạy.
- **Controller manager dừng làm API server cũng dừng:** không đúng. API server có thể vẫn nhận và lưu object nhưng không có controller xử lý trạng thái tiếp theo.
- **etcd có một member là đủ trong cluster ba member:** không đúng. Cần quorum đa số; ba member cần hai member khỏe để tiếp tục commit.
- **Node Unknown nghĩa là node đã tắt:** không đúng. Node có thể vẫn chạy workload nhưng mất kết nối tới control plane.
- **Network partition luôn an toàn cho StatefulSet:** không đúng. Ứng dụng stateful có thể gặp split-brain hoặc volume attach conflict nếu thiếu quorum/fencing.
- **Service DNS luôn phản ánh endpoint mới nhất khi API outage:** không đúng. CoreDNS watch/cache và EndpointSlice có thể stale.
- **HPA vẫn scale chỉ vì metrics-server còn hoạt động:** không đúng. Controller cần đọc metric và ghi scale target qua API.
- **Managed Kubernetes không thể gặp control plane outage:** không đúng. Provider quản lý control plane nhưng endpoint, network path và dịch vụ phụ thuộc vẫn có thể lỗi.
- **Restore etcd là cách nhanh nhất khi API chậm:** không đúng. Restore có thể thay thế trạng thái cluster và gây mất dữ liệu sau snapshot; chỉ dùng khi đã xác định disaster recovery cần thiết.

## Tự kiểm tra

**Tình huống 1:** API server không truy cập được trong 10 phút, nhưng ba Pod API vẫn đang phục vụ. Vì sao điều này có thể xảy ra? Những thao tác nào sẽ không thực hiện được?

**Tình huống 2:** Scheduler dừng, API server vẫn hoạt động. Một Deployment tăng từ 3 lên 5 replica. Trạng thái nào có thể xuất hiện và vì sao?

**Tình huống 3:** Controller manager dừng trong khi một Pod chuyển NotReady. Vì sao Service có thể tiếp tục gửi traffic tới endpoint cũ?

**Tình huống 4:** Một node mất kết nối API nhưng vẫn ghi database qua volume. Control plane tạo Pod thay thế trên node khác. Rủi ro nào cần ngăn trước khi cho hai node cùng hoạt động?

**Tình huống 5:** Cluster etcd có ba member và hai member bị mất. Vì sao restart API server nhiều lần không khôi phục được khả năng ghi trạng thái?

**Tình huống 6:** CronJob bỏ lỡ nhiều lịch trong outage. Khi API phục hồi, có nên chạy bù tất cả cùng lúc không? Cần xem những trường nào?

**Tình huống 7:** API endpoint không truy cập được từ laptop operator nhưng node vẫn gia hạn Lease. Điều đó gợi ý điều gì về phạm vi sự cố?

Gợi ý trả lời:

1. Kubelet và runtime trên node vẫn quản lý container đã được giao; Service dataplane có thể dùng rule đã nạp. Nhưng thao tác API, scheduling, controller reconciliation, endpoint updates và scale mới có thể bị gián đoạn.
2. Deployment controller có thể tạo thêm hai Pod object, nhưng scheduler không gán node; chúng ở Pending và không tạo thêm capacity phục vụ.
3. EndpointSlice controller không cập nhật object khi readiness thay đổi; dataplane tiếp tục dùng endpoint cuối cùng đã nhận.
4. Cần bảo đảm node cũ đã được fencing và volume không thể bị ghi đồng thời sai cách. Quorum, leader election, storage attachment và fencing phải được xác minh.
5. Etcd ba member cần hai member để có quorum. Một member đơn lẻ không thể commit trạng thái mới; restart API server không thay thế được quorum etcd.
6. Không chạy bù hàng loạt theo mặc định. Kiểm tra startingDeadlineSeconds, lịch bị lỡ, concurrencyPolicy, backlog, idempotency, dependency capacity và giới hạn parallelism.
7. Có thể lỗi nằm trên đường mạng từ laptop tới API endpoint, VPN/DNS hoặc firewall, trong khi đường từ node tới API vẫn hoạt động. Cần kiểm tra từ nhiều network vantage point.

Đánh giá control plane outage bằng cách xác định thành phần và đường kết nối bị lỗi, sau đó tách tác động quản trị khỏi khả năng phục vụ hiện tại của data plane. Replica dự phòng, phân bố qua failure domain, etcd quorum, backup đã thử restore và runbook rõ ràng quyết định cluster có thể duy trì dịch vụ và phục hồi an toàn đến mức nào.
