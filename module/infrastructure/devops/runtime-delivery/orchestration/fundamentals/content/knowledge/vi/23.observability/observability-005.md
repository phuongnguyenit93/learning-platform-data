# Theo dõi sức khỏe API, bộ điều khiển, nút, mạng và lưu trữ

Một workload Kubernetes có thể hiển thị trạng thái Ready nhưng người dùng vẫn gặp lỗi. API server có thể phản hồi chậm dù các Pod ứng dụng đang chạy; scheduler có thể không đặt được Pod lên node; node có thể chịu áp lực memory; DNS hoặc CNI có thể làm request không đến được Service; volume có thể bị lỗi attach hoặc I/O tăng cao. Muốn vận hành ổn định, cần theo dõi cả ứng dụng lẫn những thành phần nền tảng mà ứng dụng phụ thuộc.

Observability kết hợp metrics, logs, traces, Kubernetes Events và trạng thái resource để giải thích điều gì đang xảy ra. Metrics cho thấy xu hướng và mức độ ảnh hưởng; logs cung cấp chi tiết của sự kiện; traces liên kết một request qua nhiều thành phần; Events và resource conditions cho biết controller đã quan sát hoặc thực hiện điều gì. Không một tín hiệu riêng lẻ nào mô tả đầy đủ sức khỏe của cluster.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời Pod. Bài học này tập trung vào cách theo dõi sức khỏe API, bộ điều khiển, nút, mạng và lưu trữ để phát hiện sớm sự cố, khoanh vùng nguyên nhân và đánh giá ảnh hưởng đến dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt health check, trạng thái resource và observability.
- Chọn metrics, logs, traces, Events và conditions phù hợp cho từng lớp Kubernetes.
- Theo dõi API server, etcd, scheduler và controller manager.
- Đánh giá node health qua capacity, pressure, kubelet và container runtime.
- Phát hiện sự cố DNS, CNI, Service, EndpointSlice và đường truyền.
- Theo dõi PVC, PV, CSI, volume attach và hiệu năng storage.
- Xây dựng SLI/SLO, dashboard và alert có thể hành động.
- Dùng một quy trình thống nhất để khoanh vùng và chẩn đoán sự cố xuyên các lớp.

## 1. Sức khỏe hệ thống và observability

Health check trả lời một câu hỏi hẹp: thành phần có đang đáp ứng điều kiện hoạt động đã định nghĩa hay không? Observability rộng hơn: từ dữ liệu bên ngoài của hệ thống, người vận hành có thể suy luận trạng thái nội bộ và giải thích nguyên nhân của hành vi bất thường.

Ví dụ:

- Readiness probe của Pod cho biết container có đủ điều kiện nhận traffic hay không.
- API server /readyz cho biết API server đã sẵn sàng phục vụ request theo các kiểm tra nội bộ hay chưa.
- Node condition Ready cho biết node đang được Kubernetes xem là sẵn sàng.
- Metric request duration cho thấy độ trễ API tăng theo thời gian.
- Trace cho thấy request chậm ở bước gọi database.
- Event FailedMount cho biết Pod không mount được volume.

Một trạng thái Ready không chứng minh mọi giao dịch nghiệp vụ đều thành công. Ngược lại, một cảnh báo metric đơn lẻ chưa chắc đồng nghĩa dịch vụ đã mất khả năng phục vụ. Cần kết hợp tín hiệu kỹ thuật với SLI/SLO và ảnh hưởng thực tế.

### Bốn nhóm telemetry chính

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Điều gì đang tăng, giảm hoặc vượt ngưỡng? | Request rate, error rate, latency, CPU, memory, queue depth |
| Logs | Thành phần đã ghi nhận sự kiện hoặc lỗi nào? | API error, controller reconcile failure, application exception |
| Traces | Một request đi qua những thành phần nào và chậm ở đâu? | Gateway → API → service → database |
| Events và resource status | Kubernetes đã quan sát hoặc thực hiện điều gì? | FailedScheduling, BackOff, FailedMount, NodeNotReady |

Metrics thường phù hợp với cảnh báo và xu hướng dài hạn. Logs và traces hữu ích khi điều tra chi tiết. Events giúp nối tín hiệu telemetry với hành động của Kubernetes, nhưng Events có thời gian lưu hữu hạn và có thể bị gộp hoặc hết hạn; không nên dùng chúng làm audit log duy nhất.

## 2. Kiến trúc thu thập và liên kết dữ liệu

Một kiến trúc observability cho cluster thường có các thành phần:

- **Metric source:** API server, kubelet, cAdvisor, node exporter, kube-state-metrics, CoreDNS, CNI, CSI và ứng dụng.
- **Collector/agent:** Prometheus scrape, OpenTelemetry Collector, Fluent Bit hoặc agent tương đương.
- **Storage và query:** Prometheus-compatible TSDB, log store, trace backend và hệ thống lưu Events.
- **Visualization:** dashboard theo service, namespace, node và control plane.
- **Alerting:** rule theo SLI/SLO, routing theo owner và quy trình on-call.

~~~mermaid
flowchart TD
    A[API server / etcd / scheduler / controllers] --> M[Metrics]
    B[Nodes / kubelet / runtime / CNI / CSI] --> M
    C[Application instrumentation] --> M
    C --> T[Distributed traces]
    A --> L[Logs]
    B --> L
    C --> L
    A --> E[Kubernetes Events / conditions]
    B --> E
    M --> O[Observability backend]
    T --> O
    L --> O
    E --> O
    O --> D[Dashboards and alerts]
    D --> R[On-call diagnosis and response]
~~~

Nên gắn các nhãn nhất quán như cluster, environment, namespace, workload, service, team và region. Trace nên mang trace ID xuyên qua các service; log của ứng dụng nên ghi trace ID hoặc request ID để chuyển từ dashboard sang log và trace nhanh chóng.

Tránh tạo metric label có cardinality không giới hạn như user ID, request ID, email hoặc URL đầy đủ. Những giá trị này làm tăng chi phí lưu trữ và truy vấn; nên đưa vào log hoặc trace khi cần và phải xử lý dữ liệu nhạy cảm phù hợp.

## 3. Theo dõi sức khỏe API server

API server là cửa vào của Kubernetes API. Kubectl, controller, scheduler, kubelet và các hệ thống tự động hóa đều phụ thuộc vào nó. Khi API server chậm hoặc không sẵn sàng, thao tác quản trị và vòng điều khiển có thể bị trì hoãn; workload đang chạy có thể tiếp tục phục vụ trong một thời gian nhưng cluster sẽ khó phản ứng với thay đổi.

### Các tín hiệu quan trọng

| Nhóm | Điều cần quan sát | Ý nghĩa khi bất thường |
|---|---|---|
| Availability | /livez, /readyz, request success | API server có thể không nhận hoặc không xử lý request |
| Latency | Request duration theo verb/resource/code | Controller và client chờ lâu, reconcile bị chậm |
| Errors | HTTP 4xx/5xx, timeout, throttling | Lỗi xác thực, phân quyền, admission hoặc backend |
| Saturation | In-flight requests, CPU, memory, connection | API server có thể quá tải |
| Storage | etcd request latency, database size, leader/quorum health | Đọc/ghi trạng thái cluster chậm hoặc không ổn định |
| Admission | Webhook latency, timeout và rejection | Tạo/cập nhật resource bị chặn hoặc kéo dài |

API server thường cung cấp các endpoint health như /livez và /readyz. /livez tập trung vào việc tiến trình có còn sống hay không; /readyz cho biết API server đã sẵn sàng phục vụ request theo các kiểm tra liên quan. Trên cluster managed, endpoint hoặc quyền truy cập có thể bị giới hạn bởi nhà cung cấp.

Lệnh kiểm tra khi có quyền truy cập:

~~~bash
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/metrics' > apiserver-metrics.txt
kubectl get --raw='/version'
~~~

Không nên coi việc /livez trả thành công là bằng chứng toàn bộ control plane hoạt động bình thường. Một tiến trình còn sống có thể chưa sẵn sàng phục vụ; hãy kết hợp /readyz, API request latency, error rate và tình trạng etcd.

### Metrics API server thường gặp

Trong Prometheus exposition của Kubernetes, các metric thường được dùng gồm:

- apiserver_request_total: tổng request theo verb, resource, code và các nhãn được cung cấp.
- apiserver_request_duration_seconds: phân bố thời gian xử lý request.
- apiserver_current_inflight_requests: số request đang xử lý, nếu phiên bản còn cung cấp metric này.
- apiserver_storage_objects: số object được lưu theo resource.
- apiserver_admission_webhook_admission_duration_seconds: độ trễ của admission webhook trên các phiên bản có metric này.

Tên metric, label và trạng thái deprecated có thể thay đổi theo phiên bản Kubernetes và bản phân phối. Hãy kiểm tra /metrics của cluster đang vận hành trước khi viết alert phụ thuộc vào metric cụ thể.

Một ví dụ truy vấn tỷ lệ lỗi 5xx từ API server:

~~~promql
sum(rate(apiserver_request_total{code=~"5.."}[5m]))
/
clamp_min(sum(rate(apiserver_request_total[5m])), 1)
~~~

Tỷ lệ này cần được đọc cùng theo verb/resource và loại request. Một số request 4xx là lỗi từ client hoặc quyền truy cập, không nhất thiết biểu thị API server lỗi. Alert chỉ dựa trên số lượng 5xx có thể gây nhiễu nếu lưu lượng thấp; nên kết hợp latency, availability và ảnh hưởng đến controller.

### Admission webhook có thể làm chậm API

Khi API server gửi request đến validating hoặc mutating webhook, webhook chậm hoặc không sẵn sàng có thể làm thao tác tạo/cập nhật resource bị trì hoãn hoặc từ chối. Theo dõi:

- Latency và error rate của webhook service.
- Endpoint/Pod readiness và certificate/TLS expiry.
- FailurePolicy và timeoutSeconds trong cấu hình webhook.
- API request latency trước và sau khi webhook được gọi.

FailurePolicy Ignore có thể cho phép request tiếp tục khi webhook lỗi, nhưng đồng thời bỏ qua kiểm tra mà policy dự định thực hiện. FailurePolicy Fail giữ chặt policy nhưng có thể làm gián đoạn thao tác API khi webhook gặp sự cố. Cần chọn theo mức độ quan trọng của kiểm soát và thiết kế HA cho webhook.

## 4. Theo dõi etcd và trạng thái lưu trữ control plane

etcd là datastore phân tán lưu trạng thái của Kubernetes trong nhiều kiến trúc cluster tự quản lý. Khi etcd chậm, mất quorum hoặc đầy dung lượng, API server có thể gặp lỗi đọc/ghi, làm các controller khó hội tụ trạng thái mong muốn.

Các chỉ số nên theo dõi:

- Member health và quorum.
- Leader changes và thời gian bầu leader.
- Proposal commit/apply latency.
- Database size và quota usage.
- Disk I/O latency, fsync latency và dung lượng filesystem.
- Network latency giữa các member.
- Snapshot/backup success và thời gian restore đã kiểm chứng.

Các metric etcd thường gặp trong môi trường tự quản lý có thể gồm etcd_server_has_leader, etcd_server_proposals_committed_total, etcd_server_proposals_applied_total, etcd_disk_wal_fsync_duration_seconds, etcd_disk_backend_commit_duration_seconds và etcd_mvcc_db_total_size_in_bytes. Tên metric có thể thay đổi theo phiên bản etcd và cách đóng gói của nhà cung cấp.

Không nên chỉ theo dõi CPU của etcd. Disk latency, network và quorum thường quan trọng hơn đối với thời gian commit. Với managed Kubernetes, nhà cung cấp có thể không expose metric etcd; khi đó dùng API server latency/error, control plane health signal và thông tin hỗ trợ của nhà cung cấp.

Backup cần được kiểm tra bằng restore drill. Một snapshot thành công chưa chứng minh có thể khôi phục cluster trong RTO/RPO yêu cầu; cần ghi nhận phiên bản, encryption key, quy trình restore và dependency.

## 5. Theo dõi scheduler và controller manager

Kubernetes dựa trên các controller để so sánh trạng thái thực tế với trạng thái mong muốn. Scheduler chọn node cho Pod chưa được gán node; Deployment, ReplicaSet, StatefulSet, Job và các controller khác tiếp tục tạo hoặc điều chỉnh resource.

### Scheduler

Scheduler có thể gặp vấn đề khi:

- Pod không có node phù hợp do thiếu CPU/memory hoặc Pod slots.
- Node affinity, taints/tolerations hoặc topology spread không thỏa.
- Volume topology hoặc attach constraint không phù hợp.
- Scheduler plugin hoặc extender chậm.
- API server quá tải làm quá trình bind Pod bị trì hoãn.

Tín hiệu quan sát:

- Số Pod Pending và thời gian chờ scheduling.
- FailedScheduling Events theo reason.
- Scheduling attempts và scheduling latency.
- Scheduler queue depth hoặc pending queue nếu metric có trong phiên bản.
- CPU, memory và restart của scheduler.

Một số phiên bản scheduler expose metric như scheduler_pending_pods, scheduler_schedule_attempts_total và histogram thời gian scheduling. Tên metric, label và trạng thái ổn định phụ thuộc phiên bản; hãy kiểm tra /metrics của scheduler trước khi viết PromQL.

Lệnh kiểm tra:

~~~bash
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Event FailedScheduling thường cung cấp reason như Insufficient cpu, Insufficient memory, node(s) had untolerated taint hoặc volume node affinity conflict. Đây là đầu mối để phân biệt thiếu capacity với ràng buộc placement.

### Controller manager và vòng reconcile

Controller thường hoạt động theo vòng lặp: watch resource, so sánh desired state với actual state, sau đó tạo/update/delete resource để đưa hệ thống về trạng thái mong muốn. Nếu API server chậm, controller lỗi quyền hoặc reconcile liên tục thất bại, trạng thái workload có thể không hội tụ.

Theo dõi:

- Workqueue depth và thời gian item nằm trong queue.
- Workqueue retries và số lần reconcile lỗi.
- Controller-specific metrics như số lần sync hoặc operation latency nếu được expose.
- Deployment/StatefulSet conditions và số replica desired/current/ready/available.
- Job active/failed/succeeded và CronJob missed schedule.

Metric workqueue phổ biến trong nhiều controller có thể gồm workqueue_depth, workqueue_queue_duration_seconds, workqueue_work_duration_seconds và workqueue_retries_total. Không phải mọi controller hoặc bản Kubernetes đều expose cùng tập metric; cần xác minh endpoint thực tế.

Nếu queue depth tăng liên tục, thời gian xử lý dài hoặc retries tăng, hãy kiểm tra controller log, API server latency, RBAC, webhook và dependency của controller. Không nên chỉ tăng số worker mà không tìm nguyên nhân gây reconcile chậm hoặc lỗi lặp.

### Phân biệt controller lỗi với ứng dụng lỗi

Ví dụ Deployment mong muốn năm replica nhưng chỉ có ba Pod Ready:

- Nếu Deployment controller không tạo ReplicaSet mới, kiểm tra controller/API server.
- Nếu ReplicaSet đã tạo nhưng Pod Pending, kiểm tra scheduler, quota và node capacity.
- Nếu Pod đã chạy nhưng readiness fail, kiểm tra ứng dụng, config, dependency và probe.
- Nếu Pod Ready nhưng không có traffic, kiểm tra Service selector, EndpointSlice, network và gateway.

Việc phân loại theo bước trong vòng đời Pod giúp tránh xử lý sai lớp.

## 6. Theo dõi sức khỏe node

Node cung cấp CPU, memory, storage, network và runtime cho Pod. Một node có thể ở trạng thái Ready nhưng đang chịu áp lực tài nguyên; kubelet có thể evict Pod hoặc container bị throttling trước khi node chuyển sang NotReady.

### Node conditions

Các condition quan trọng:

- Ready: node có sẵn sàng nhận workload hay không.
- MemoryPressure: node thiếu memory có thể dùng.
- DiskPressure: node thiếu dung lượng hoặc inode.
- PIDPressure: node gần chạm giới hạn process.
- NetworkUnavailable: network của node chưa được cấu hình hoặc không khả dụng theo trạng thái báo cáo.

Lệnh xem condition và tài nguyên:

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
~~~

kubectl top dùng Metrics API, thường được cung cấp bởi Metrics Server. Dữ liệu này hữu ích để quan sát nhanh CPU/memory nhưng không thay thế time series dài hạn, node exporter hoặc metric của cAdvisor.

### Capacity, allocatable và requests

- Capacity là tổng tài nguyên node báo cáo.
- Allocatable là phần tài nguyên có thể cấp cho Pod sau khi dành một phần cho hệ thống và kubelet.
- Requests là lượng tài nguyên scheduler dùng để đặt Pod.
- Usage là lượng tài nguyên đang được tiêu thụ thực tế.

Node có CPU usage thấp nhưng không còn allocatable theo requests vẫn có thể không nhận thêm Pod. Ngược lại, overcommit memory quá mức có thể khiến node OOM hoặc evict Pod khi tải tăng.

Theo dõi cả:

- CPU usage, throttling và load.
- Memory working set, available memory, OOM kill và eviction.
- Filesystem usage, inode, ephemeral storage và container image filesystem.
- PID usage và process count.
- Network throughput, packet drop, error và retransmission.
- Node Ready condition, kubelet heartbeat và runtime health.

### Kubelet và container runtime

Kubelet quản lý Pod trên node, gọi container runtime qua CRI và báo trạng thái về API server. Khi kubelet mất heartbeat hoặc runtime không tạo container được, Pod có thể không khởi động dù scheduler đã chọn node.

Tín hiệu cần quan sát:

- Kubelet process/service health và log.
- Node lease và Ready condition.
- Pod startup latency, container creation error và image pull duration.
- Container restart, waiting reason, OOMKilled và CrashLoopBackOff.
- Runtime disk usage, image garbage collection và sandbox creation failure.

Lệnh:

~~~bash
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
~~~

Với node tự quản lý, kiểm tra kubelet và runtime log qua hệ thống quản trị host. Trên managed Kubernetes, truy cập host có thể bị giới hạn; dùng node diagnostic, provider logs và support channel theo quyền được cấp.

## 7. Theo dõi sức khỏe mạng

Mạng Kubernetes bao gồm nhiều lớp: Pod network, CNI, node routing, Service dataplane, DNS, ingress/gateway và đường ra ngoài cluster. Một lỗi kết nối có thể xuất phát từ bất kỳ lớp nào.

### DNS và CoreDNS

DNS hỗ trợ Pod tìm Service và tên miền bên ngoài. Khi CoreDNS chậm hoặc lỗi, ứng dụng có thể timeout dù Pod và Service vẫn Ready.

Theo dõi:

- DNS query rate, error rate và latency.
- SERVFAIL, NXDOMAIN và timeout theo loại truy vấn.
- CoreDNS Pod readiness, restart, CPU/memory và replica distribution.
- Upstream resolver latency và lỗi forwarding.
- NetworkPolicy egress đến DNS và UDP/TCP port 53.

Kiểm tra nhanh từ một Pod phù hợp:

~~~bash
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl get svc -n kube-system kube-dns
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl exec -n <namespace> <pod-name> -- nslookup kubernetes.default
~~~

Label selector của CoreDNS có thể khác theo bản phân phối. Nếu lệnh không tìm thấy Pod, hãy xem label thực tế trong namespace hệ thống.

Khi CoreDNS bật Prometheus plugin, các metric thường gặp gồm coredns_dns_requests_total, coredns_dns_responses_total và coredns_dns_request_duration_seconds. Có thể xem tỷ lệ response không phải NOERROR bằng truy vấn:

~~~promql
sum(rate(coredns_dns_responses_total{rcode!="NOERROR"}[5m]))
/
clamp_min(sum(rate(coredns_dns_responses_total[5m])), 1)
~~~

Metric này cần được phân tích theo rcode, zone và loại truy vấn. NXDOMAIN có thể là kết quả hợp lệ khi tên không tồn tại; không phải mọi response khác NOERROR đều là sự cố hạ tầng.

### CNI và Pod network

CNI cấp địa chỉ IP và cấu hình network cho Pod. Theo dõi:

- CNI agent readiness và restart trên từng node.
- IPAM pool exhaustion và lỗi cấp IP.
- Pod sandbox/network setup failures.
- Packet drop, retransmission, latency và throughput.
- Route, MTU, encapsulation và conntrack pressure.
- NetworkPolicy enforcement và lỗi policy programming.

Nếu Pod trên cùng node giao tiếp được nhưng Pod khác node không giao tiếp được, cần xem node routing, overlay/underlay, firewall và MTU. Nếu chỉ một namespace hoặc một cặp Pod bị lỗi, kiểm tra NetworkPolicy, label selector và endpoint trước khi kết luận CNI hỏng.

### Service và EndpointSlice

Service cung cấp địa chỉ ổn định cho một nhóm endpoint. EndpointSlice thể hiện các endpoint được chọn và điều kiện readiness/serving/terminating tùy phiên bản.

Lệnh:

~~~bash
kubectl get svc -n <namespace>
kubectl describe svc <service-name> -n <namespace>
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get pods -n <namespace> --show-labels
~~~

Nếu Service không có endpoint, kiểm tra selector có khớp Pod hay không, Pod có Ready không và EndpointSlice đã được cập nhật chưa. Nếu endpoint tồn tại nhưng request vẫn thất bại, kiểm tra dataplane (kube-proxy hoặc implementation tương đương), CNI, NetworkPolicy, port/targetPort và ứng dụng.

### Ingress, Gateway và egress

Theo dõi:

- Request rate, status code và latency ở ingress/gateway.
- Upstream connection error, timeout và TLS handshake failure.
- Gateway controller reconcile errors và route programming latency.
- Certificate expiry và DNS record.
- Egress policy, NAT/SNAT port exhaustion, firewall và external dependency latency.

Gateway có thể trả 502/503 dù Pod Ready nếu upstream endpoint, TLS, route hoặc connection pool lỗi. Nên liên kết request ID từ edge đến trace của ứng dụng để xác định lỗi ở gateway hay backend.

## 8. Theo dõi sức khỏe lưu trữ

Storage trong Kubernetes đi qua nhiều thành phần: PVC, PV, StorageClass, CSI controller, CSI node plugin, storage backend và hệ thống file bên trong container. Pod có thể Pending vì volume chưa bind hoặc chưa attach; Pod có thể Running nhưng ứng dụng chậm do I/O latency hoặc filesystem đầy.

### PVC, PV và StorageClass

Trạng thái cần quan sát:

- PVC Pending, Bound hoặc Lost.
- PV Available, Bound, Released hoặc Failed.
- Provisioning và binding latency.
- Volume attach/detach errors.
- Topology/zone constraint và access mode.
- Capacity yêu cầu so với capacity còn lại.

Lệnh:

~~~bash
kubectl get pvc -A
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

PVC Pending có thể do StorageClass không tồn tại, provisioner lỗi, quota storage, topology không phù hợp hoặc yêu cầu access mode không được hỗ trợ. Event thường là đầu mối đầu tiên.

### CSI controller và node plugin

CSI controller xử lý provisioning, attach và các thao tác control-plane của volume; CSI node plugin thực hiện mount/stage/publish trên node. Một CSI controller lỗi có thể ảnh hưởng nhiều PVC mới; node plugin lỗi có thể chỉ ảnh hưởng volume trên một số node.

Theo dõi:

- CSI controller/node Pod readiness, restart và logs.
- CreateVolume, DeleteVolume, ControllerPublish/Unpublish latency/error.
- NodeStageVolume/NodePublishVolume errors.
- Attach/detach queue và volume attachment limits.
- Storage backend API rate limit và timeout.

Metric cụ thể phụ thuộc CSI driver; nhiều driver expose Prometheus metrics hoặc log gRPC operation. Hãy dùng dashboard/metric của driver và backend thay vì giả định mọi CSI đều có cùng tên metric.

### Capacity và I/O performance

Với volume đã mount, theo dõi:

- Available bytes và inode.
- Read/write throughput và IOPS.
- Read/write latency, queue depth và throttling.
- Filesystem errors, read-only remount và device timeout.
- Volume expansion status và thời gian hoàn tất.

Một số metric kubelet phổ biến:

- kubelet_volume_stats_available_bytes
- kubelet_volume_stats_capacity_bytes
- kubelet_volume_stats_used_bytes
- kubelet_volume_stats_inodes_free
- kubelet_volume_stats_inodes

Việc expose các metric này tùy phiên bản, driver và cấu hình. Dữ liệu từ kubelet cho biết dung lượng filesystem; cần metric backend để đánh giá latency, IOPS, throttling và lỗi thiết bị.

### Metric trạng thái resource từ kube-state-metrics

kube-state-metrics đọc Kubernetes API và chuyển trạng thái resource thành metric. Một số metric thường dùng:

| Metric | Dữ liệu quan sát |
|---|---|
| kube_node_status_condition | Condition Ready, MemoryPressure, DiskPressure và trạng thái node |
| kube_pod_status_phase | Số Pod theo Pending, Running, Succeeded, Failed hoặc Unknown |
| kube_pod_container_status_waiting_reason | Lý do container đang chờ như ImagePullBackOff |
| kube_pod_container_status_restarts_total | Tổng số lần restart container |
| kube_deployment_spec_replicas | Số replica mong muốn của Deployment |
| kube_deployment_status_replicas_available | Số replica Available |
| kube_persistentvolumeclaim_status_phase | Trạng thái PVC như Pending hoặc Bound |

kube-state-metrics là thành phần bổ sung, không phải API metric tích hợp sẵn của Kubernetes. Metric và label có thể thay đổi theo phiên bản kube-state-metrics; hãy kiểm tra endpoint exporter trước khi dùng trong rule production.

## 9. Sức khỏe ứng dụng vẫn là tín hiệu đầu cuối

Observability của hạ tầng cần được liên kết với kết quả mà người dùng nhận được. Một cluster có node Ready, API server khỏe và PVC Bound vẫn có thể chạy ứng dụng lỗi do code, cấu hình hoặc dependency.

Với API service, theo dõi bốn tín hiệu vàng:

- **Latency:** thời gian xử lý request, phân vị p50/p95/p99.
- **Traffic:** request rate, throughput và số kết nối.
- **Errors:** tỷ lệ request lỗi theo status/exception.
- **Saturation:** mức sử dụng tài nguyên và giới hạn của pool/queue/connection.

Với worker hoặc tác vụ nền, theo dõi:

- Queue depth và tuổi của message lâu nhất.
- Processing rate, success rate và retry rate.
- Job duration, missed schedule và failed completion.
- Dead-letter queue và duplicate/idempotency conflict.
- Dependency latency và số connection đang sử dụng.

Readiness, liveness và startup probe có mục tiêu khác nhau:

- Startup probe cho ứng dụng thời gian khởi động dài.
- Readiness quyết định Pod có được đưa vào endpoint phục vụ hay không.
- Liveness phát hiện tiến trình không thể tự phục hồi và có thể kích hoạt restart.

Không nên dùng liveness để kiểm tra dependency bên ngoài một cách quá nhạy. Database tạm thời lỗi có thể khiến mọi Pod restart liên tục và làm sự cố nặng hơn. Readiness có thể phản ánh khả năng nhận traffic, còn liveness nên tập trung vào tình trạng tiến trình không thể tự hồi phục.

## 10. Xây dựng SLI, SLO và alert

SLI là chỉ số đo chất lượng dịch vụ; SLO là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Alert tốt nên báo khi có nguy cơ vi phạm SLO hoặc khi một lỗi nền tảng đang ảnh hưởng nhiều workload.

Ví dụ SLI/SLO:

| Phạm vi | SLI | Ví dụ SLO |
|---|---|---|
| API application | Tỷ lệ request thành công | 99.9% request không thuộc nhóm lỗi được loại trừ trong 30 ngày |
| API latency | Tỷ lệ request dưới ngưỡng | 95% request hoàn tất dưới 300 ms |
| Control plane | API request availability/latency | 99.9% request API quan trọng hoàn tất trong ngưỡng |
| Scheduling | Thời gian từ Pod creation đến binding | 99% Pod thông thường được schedule trong 30 giây khi đủ capacity |
| Storage | Tỷ lệ volume operation thành công | 99.9% thao tác provision/attach hoàn tất trong ngưỡng đã xác định |
| DNS | Tỷ lệ truy vấn nội bộ thành công | 99.9% truy vấn service discovery thành công |

Các con số là ví dụ để minh họa cách đặt mục tiêu, không phải mặc định phù hợp cho mọi cluster. SLO cần dựa trên yêu cầu sản phẩm, tải, dependency và khả năng của nhà cung cấp.

### Alert theo triệu chứng và theo nguyên nhân

Ưu tiên alert cho triệu chứng ảnh hưởng người dùng hoặc workload:

- API error rate hoặc latency vượt ngưỡng.
- Pod không schedule được kéo dài.
- Node NotReady hoặc nhiều node có pressure.
- DNS error rate tăng và ảnh hưởng service discovery.
- PVC attach/mount lỗi làm workload không khởi động.
- Storage latency hoặc filesystem usage có nguy cơ vượt ngưỡng.

Alert nguyên nhân giúp khoanh vùng:

- API server 5xx hoặc request duration tăng.
- etcd quorum/disk latency bất thường.
- Controller workqueue backlog tăng.
- Kubelet/runtime error hoặc image pull failure.
- CNI IPAM exhaustion hoặc packet drop.
- CSI operation timeout.

Không nên alert chỉ vì CPU vượt một ngưỡng ngắn. Hãy kết hợp thời gian kéo dài, mức saturation, request latency và error budget. Dùng multi-window, multi-burn-rate alert cho SLO khi phù hợp để phát hiện cả vi phạm nhanh lẫn suy giảm từ từ.

### Ví dụ PromQL cho phần memory không còn available

Metric node exporter có thể dùng để tính tỷ lệ memory còn trống:

~~~promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

Đây là ước lượng phần memory không còn available theo cách kernel báo cáo MemAvailable; không phải phép đo trực tiếp node condition MemoryPressure. Hãy đối chiếu với node condition, kubelet eviction signals, container working set và OOM events.

### Ví dụ PromQL cho Pod restart

~~~promql
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

Metric kube_pod_container_status_restarts_total thường đến từ kube-state-metrics. Restart tăng có thể do lỗi ứng dụng, liveness probe, OOM hoặc node disruption; cần xem waiting/last termination reason và log để xác định nguyên nhân.

## 11. Dashboard theo lớp và theo hành trình request

Một dashboard hữu ích nên có các góc nhìn:

1. **Cluster overview:** số node Ready, Pod Pending, namespace quota, API availability, control plane latency và tổng resource pressure.
2. **Control plane:** API request rate/error/latency, etcd health, scheduler queue, controller workqueue và admission webhook.
3. **Node:** CPU, memory, disk, inode, network, kubelet/runtime, node condition và Pod distribution.
4. **Network:** CoreDNS, CNI, Service endpoints, ingress/gateway, packet loss và egress.
5. **Storage:** PVC/PV phase, provisioning/attach latency, CSI errors, capacity, IOPS và volume latency.
6. **Service:** request rate, error rate, latency, saturation, dependency và SLO burn.
7. **Workload:** desired/current/ready replicas, rollout status, restarts, pending pods và HPA decisions.

Dashboard nên cho phép chuyển từ cluster → namespace → workload → Pod/node và liên kết sang logs/traces. Gắn nhãn owner giúp định tuyến alert đúng nhóm; phân biệt cluster-wide symptom với lỗi cục bộ giúp giảm thời gian điều tra.

## 12. Quy trình chẩn đoán từ triệu chứng đến nguyên nhân

Khi có cảnh báo, đi theo trình tự:

1. **Xác định ảnh hưởng:** dịch vụ nào, nhóm người dùng nào, bắt đầu từ lúc nào, có vi phạm SLO không?
2. **Khoanh vùng phạm vi:** một Pod, một node, một namespace, một zone hay toàn cluster?
3. **Kiểm tra vòng đời workload:** Pod Pending, ContainerCreating, Running, Ready hay CrashLoopBackOff?
4. **Kiểm tra control plane:** API request, scheduler, controller và admission có chậm hoặc lỗi không?
5. **Kiểm tra node:** Ready condition, pressure, kubelet, runtime và capacity.
6. **Kiểm tra network:** DNS, CNI, Service selector, EndpointSlice, ingress và egress.
7. **Kiểm tra storage:** PVC/PV, CSI, mount, filesystem và I/O.
8. **Liên kết logs/traces:** tìm request ID, trace ID, event timestamp và dependency lỗi.
9. **Khôi phục và xác minh:** áp dụng mitigation, xác nhận SLI trở lại bình thường và ghi nhận nguyên nhân gốc.

~~~mermaid
flowchart TD
    A[Alert hoac phan anh nguoi dung] --> B[Xac dinh SLI va pham vi anh huong]
    B --> C{Mot workload hay nhieu workload?}
    C -->|Mot workload| D[Pod / app / config / dependency]
    C -->|Nhieu workload| E[API / controller / node / network / storage]
    D --> F[Logs + traces + Events]
    E --> G[Control plane + infrastructure metrics]
    F --> H[Mitigation va xac minh SLO]
    G --> H
    H --> I[Root cause va follow-up]
~~~

### Ma trận triệu chứng

| Triệu chứng | Lớp nghi vấn đầu tiên | Kiểm tra tiếp theo |
|---|---|---|
| Nhiều Pod Pending | Scheduler/capacity | FailedScheduling, quota, allocatable, taint, PVC topology |
| Pod Ready nhưng request timeout | Network/app/dependency | EndpointSlice, DNS, CNI, trace, gateway, database |
| Nhiều Deployment không hội tụ | API/controller | API latency, controller logs, workqueue, admission webhook |
| Nhiều Pod trên một node restart | Node/runtime | MemoryPressure, disk, kubelet, runtime, OOM |
| DNS chậm trên nhiều namespace | CoreDNS/network | CoreDNS metrics/logs, upstream resolver, egress policy |
| PVC Pending hoặc mount lỗi | Storage/CSI | PVC events, StorageClass, CSI controller/node, topology |
| API server chậm trên toàn cluster | Control plane/etcd | API duration/errors, etcd health, admission latency |
| Ingress trả 502/503 | Gateway/upstream | Route, endpoint, TLS, upstream connect timeout |

Không nên thay đổi đồng thời nhiều lớp khi chưa có giả thuyết. Ghi lại thời điểm và hành động mitigation để có thể liên hệ thay đổi với kết quả quan sát.

## 13. Lệnh kiểm tra thường dùng

~~~bash
# Cluster, node và resource
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide
kubectl get pods -A --field-selector=status.phase=Pending

# Events và workload
kubectl get events -A --sort-by=.lastTimestamp
kubectl get deployment,statefulset,daemonset -A
kubectl get hpa -A
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --all-containers --since=30m

# Network và discovery
kubectl get svc -A
kubectl get endpointslice -A
kubectl get networkpolicy -A

# Storage
kubectl get pvc -A
kubectl get pv
kubectl get storageclass

# API health (nếu quyền truy cập cho phép)
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'
~~~

Các lệnh cung cấp trạng thái tức thời hoặc dữ liệu gần thời điểm hiện tại. Để điều tra sự cố đã xảy ra, cần metric time series, log tập trung, trace và Event archive có timestamp đồng bộ.

## 14. Đồng bộ thời gian, retention và bảo vệ telemetry

Để liên kết dữ liệu giữa API server, node, Pod và dịch vụ ngoài, thời gian trên các hệ thống cần đồng bộ. Sai lệch clock có thể làm thứ tự log/traces khó hiểu, gây lỗi certificate hoặc làm sai phép đo latency.

Các nguyên tắc:

- Đồng bộ clock trên node và hệ thống quản trị bằng NTP hoặc cơ chế tương đương.
- Dùng timestamp chuẩn và giữ timezone nhất quán trong pipeline.
- Đặt retention theo nhu cầu điều tra, compliance và chi phí.
- Lưu log/audit cần thiết ngoài vòng đời Pod để không mất khi Pod bị xóa.
- Giới hạn quyền đọc dashboard, log và trace có dữ liệu nhạy cảm.
- Redact token, password, session cookie, PII và payload nhạy cảm trước khi lưu.
- Bảo vệ collector credential và endpoint ingest khỏi workload không tin cậy.
- Theo dõi chính pipeline observability: scrape failure, dropped logs, collector queue và backend ingestion latency.

Observability pipeline cũng là một dependency. Nếu collector bị quá tải hoặc backend ngừng nhận dữ liệu, dashboard có thể hiển thị số liệu cũ khiến người vận hành hiểu nhầm hệ thống đang khỏe. Cần alert riêng cho telemetry freshness và ingestion failures.

## 15. Những hiểu lầm thường gặp

**Pod Ready nghĩa là dịch vụ khỏe.** Readiness chỉ kiểm tra điều kiện đã cấu hình; cần theo dõi error rate, latency và kết quả nghiệp vụ.

**Node Ready nghĩa là node còn đủ capacity.** Node có thể Ready nhưng không còn allocatable theo requests hoặc đang chịu memory/disk pressure.

**API server /livez thành công nghĩa là control plane hoàn toàn khỏe.** Cần kiểm tra /readyz, API request latency, etcd và controller progress.

**kubectl top là hệ thống monitoring đầy đủ.** Đây là dữ liệu Metrics API để quan sát nhanh, không thay thế time series, logs, traces và retention dài hạn.

**Events là audit log.** Events có retention hữu hạn và có thể được gộp; dùng audit log riêng cho lịch sử thao tác cần lưu lâu.

**PVC Bound nghĩa là storage hoạt động tốt.** Volume có thể Bound nhưng attach/mount lỗi, filesystem đầy hoặc backend I/O chậm.

**Service có ClusterIP nghĩa là network hoạt động.** Cần kiểm tra EndpointSlice, CNI, dataplane, DNS, policy và ứng dụng.

**Một dashboard lớn giải quyết mọi vấn đề.** Dashboard cần phân theo lớp và liên kết được triệu chứng với owner, log, trace và SLO.

## 16. Nguyên tắc vận hành

- **Theo dõi cả triệu chứng và nguyên nhân:** SLI/SLO phản ánh người dùng; metric hạ tầng giúp khoanh vùng.
- **Dùng nhiều tín hiệu:** kết hợp metrics, logs, traces, Events và resource conditions.
- **Quan sát từng lớp:** API/control plane, scheduler/controller, node/runtime, network và storage.
- **Theo dõi xu hướng và saturation:** capacity, queue depth, latency, error và resource pressure.
- **Liên kết telemetry:** thống nhất cluster/namespace/workload labels, trace ID và timestamp.
- **Đặt alert có thể hành động:** gắn owner, mức độ ảnh hưởng, runbook và ngưỡng theo SLO.
- **Giữ dữ liệu đủ lâu:** lưu logs, audit, metrics và Events theo yêu cầu điều tra.
- **Bảo vệ telemetry:** hạn chế quyền truy cập và loại bỏ credential hoặc dữ liệu nhạy cảm.
- **Kiểm tra pipeline observability:** phát hiện dữ liệu cũ, mất scrape, dropped logs và lỗi ingest.
- **Diễn tập chẩn đoán:** kiểm thử sự cố API, node, DNS, network và storage để xác minh dashboard cùng runbook.

Theo dõi sức khỏe API, bộ điều khiển, nút, mạng và lưu trữ giúp người vận hành nhìn thấy trạng thái của toàn bộ đường đi từ yêu cầu API đến Pod và dependency. Metrics cho biết xu hướng, logs và traces giải thích chi tiết, còn Events và resource conditions thể hiện tiến trình điều phối. Khi các tín hiệu được gắn kết với SLI/SLO, dashboard theo lớp và quy trình chẩn đoán nhất quán, đội vận hành có thể phát hiện sớm suy giảm, xác định đúng miền lỗi và khôi phục dịch vụ với ít phỏng đoán hơn.
