# Khôi phục mặt phẳng điều khiển và xác minh workload sau sự cố

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, mặt phẳng điều khiển (control plane) quản lý trạng thái mong muốn của cluster, cung cấp Kubernetes API và điều phối việc lập lịch, tạo hoặc thay thế workload. Khi API server, etcd hoặc các controller gặp sự cố, người vận hành có thể mất khả năng thay đổi trạng thái cluster dù một số container đang chạy vẫn tiếp tục phục vụ.

Khôi phục control plane là khôi phục khả năng quản lý và điều phối cluster. Việc đó chưa chứng minh dữ liệu ứng dụng còn nguyên vẹn, mọi Pod đã Ready hoặc request nghiệp vụ đã thành công. Sau khi control plane hoạt động trở lại, cần xác minh node, network, storage, controller, workload và dữ liệu theo từng lớp.

## 1. Control plane gồm những thành phần nào?

Các thành phần chính của Kubernetes control plane:

| Thành phần | Vai trò | Khi gặp sự cố |
|---|---|---|
| kube-apiserver | Cổng API, xác thực, authorization, admission và đọc/ghi trạng thái cluster | kubectl và controller không thể truy cập API; thay đổi trạng thái bị gián đoạn |
| etcd | Kho key-value lưu trạng thái cluster | Mất quorum khiến cluster không thể thực hiện các thao tác ghi cần thiết |
| kube-scheduler | Chọn node cho Pod chưa được gán node | Pod mới có thể ở Pending vì chưa được schedule |
| kube-controller-manager | Chạy các controller đối chiếu trạng thái thực tế với desired state | Deployment, Node, Job và nhiều controller khác không tiếp tục reconcile |
| cloud-controller-manager | Tích hợp với cloud provider cho node, route, load balancer và volume tùy provider | Một số thao tác cloud và cập nhật trạng thái hạ tầng bị ảnh hưởng |

Trong cluster tự quản lý, control plane components thường chạy dưới dạng static Pod do kubelet quản lý từ manifest trên node control plane. Managed Kubernetes có thể ẩn phần lớn hoạt động này và nhà cung cấp chịu trách nhiệm một phần hoặc toàn bộ control plane.

## 2. Hiểu đúng ảnh hưởng khi control plane mất khả năng phục vụ

Control plane outage không đồng nghĩa mọi container đang chạy lập tức dừng. Kubelet và container runtime trên worker node có thể tiếp tục duy trì container theo trạng thái đã nhận. Network dataplane hiện tại cũng có thể tiếp tục chuyển traffic.

Tuy nhiên, khi API server hoặc control plane không hoạt động:

- Người vận hành có thể không đọc hoặc cập nhật được object qua Kubernetes API.
- Scheduler không thể gán node cho Pod mới.
- Controller không thể tạo Pod thay thế hoặc điều chỉnh replica theo desired state.
- Node heartbeat và status update có thể bị gián đoạn.
- EndpointSlice, autoscaling, rollout và các operator phụ thuộc API có thể ngừng cập nhật.
- Secret, ConfigMap hoặc thay đổi cấu hình mới không thể được phân phối theo cách bình thường.
- Workload có thể tiếp tục phục vụ một thời gian nhưng khả năng tự phục hồi và thay đổi bị suy giảm.

Mức độ ảnh hưởng phụ thuộc thành phần nào hỏng, thời gian outage, trạng thái cache/local của node và cách network/storage được triển khai. Vì vậy cần kiểm tra từng lớp thay vì kết luận toàn bộ ứng dụng đã chết hoặc vẫn khỏe.

## 3. Phân biệt lỗi API server, etcd và controller

Không phải mọi lỗi kubectl đều cần restore etcd. Cần khoanh vùng trước khi chọn hành động:

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý ban đầu |
|---|---|---|
| API endpoint timeout hoặc TLS error | Load balancer, DNS, certificate, network, kube-apiserver | Kiểm tra đường tới API và log API server |
| API server chạy nhưng trả lỗi đọc/ghi storage | etcd endpoint, quorum, certificate, disk latency | Kiểm tra health và member của etcd |
| API đọc được object nhưng Pod mới không được gán node | kube-scheduler, scheduling constraints | Kiểm tra scheduler health, leader và event |
| Replica không được tạo lại dù API hoạt động | kube-controller-manager, controller state | Kiểm tra controller-manager và logs |
| Node Ready/status cũ hoặc không cập nhật | kubelet, API connectivity, controller-manager | Kiểm tra node lease, kubelet và network |
| LoadBalancer/route/volume cloud không cập nhật | cloud-controller-manager hoặc provider integration | Kiểm tra controller và quyền cloud |

Nếu etcd vẫn khỏe và có quorum, không restore snapshot chỉ vì API server không hoạt động. Restore không cần thiết có thể làm mất các thay đổi hợp lệ phát sinh sau thời điểm snapshot.

## 4. etcd quorum và vì sao nó quan trọng

etcd dùng Raft để duy trì bản sao nhất quán. Cluster etcd cần quorum để chấp nhận thay đổi. Với N member, quorum là số nguyên lớn hơn một nửa:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Số member | Quorum cần có | Số member có thể mất mà vẫn giữ quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Cluster ba member chịu được một member hỏng nếu hai member còn lại vẫn liên lạc và đồng bộ được. Nếu mất hai member, cluster mất quorum và không thể tiếp tục ghi an toàn.

Không tăng số member tùy tiện để xử lý sự cố. Mỗi member bổ sung làm tăng số bản sao cần duy trì và thay đổi quorum. Với HA, ba hoặc năm member thường được chọn để cân bằng khả năng chịu lỗi và chi phí; đặt member ở failure domain độc lập để giảm nguy cơ cùng mất.

## 5. Control plane HA và các failure domain

Một control plane HA thường có:

- Nhiều kube-apiserver instance sau một endpoint ổn định như load balancer.
- Nhiều scheduler và controller-manager instance, dùng leader election để tránh nhiều leader xử lý cùng vai trò.
- etcd cluster có số member lẻ và được phân bố qua các failure domain phù hợp.
- Certificate, configuration và backup được quản lý an toàn.
- Monitoring riêng cho API latency, etcd quorum, disk latency và controller health.

HA giảm nguy cơ một máy lỗi làm cluster mất quản lý, nhưng không thay thế backup. Nếu các member etcd cùng bị hỏng, dữ liệu bị xóa hoặc cluster mất quorum lâu dài, vẫn cần disaster recovery.

Không đặt toàn bộ etcd member trong cùng một zone hoặc cùng một storage failure domain nếu mục tiêu là chịu lỗi zone. Tuy nhiên, phân tán địa lý quá xa làm tăng latency replication; lựa chọn vị trí cần đáp ứng yêu cầu quorum và độ trễ của Raft.

## 6. Xác định phạm vi và mức độ sự cố

Khi phát hiện control plane bất thường:

1. Ghi nhận thời điểm bắt đầu, triệu chứng và thay đổi gần nhất.
2. Xác định API endpoint có truy cập được hay không.
3. Kiểm tra health của từng API server và etcd member.
4. Xác định scheduler/controller-manager có hoạt động và có leader hay không.
5. Kiểm tra node hiện tại có tiếp tục chạy container và cập nhật heartbeat không.
6. Xác định traffic ứng dụng, DNS, Service và storage còn hoạt động không.
7. Phân loại sự cố là lỗi một instance, mất quorum, hỏng dữ liệu hay mất toàn bộ control plane.
8. Kích hoạt runbook và incident roles theo mức độ ảnh hưởng.

Trong lúc điều tra, hạn chế thay đổi cluster không cần thiết. Tạm dừng pipeline deploy, autoscaling thủ công hoặc thao tác bảo trì có thể làm tăng số thay đổi chưa được reconcile. Bảo toàn log, snapshot, audit event và thông tin hạ tầng trước các hành động phá hủy.

## 7. Thứ tự khôi phục theo lớp

Thứ tự tổng quát cho cluster tự quản lý:

1. Khôi phục network, DNS, load balancer và máy control plane.
2. Khôi phục etcd quorum hoặc dựng etcd cluster mới từ snapshot nếu quorum đã mất.
3. Khởi động và xác minh kube-apiserver.
4. Khôi phục scheduler và controller-manager.
5. Khôi phục cloud-controller-manager và integration cần thiết.
6. Xác minh node heartbeat, node condition và system DaemonSet.
7. Xác minh CNI, CSI, DNS, Service và EndpointSlice.
8. Xác minh Deployment, StatefulSet, Job, HPA, PDB và workload khác.
9. Kiểm tra dữ liệu, dependency và nghiệp vụ.
10. Mở lại traffic và pipeline theo từng giai đoạn.

Đây là thứ tự logic, không phải lệnh chung cho mọi nền tảng. Với managed Kubernetes, thực hiện quy trình của nhà cung cấp và không tự sửa control plane mà nhà cung cấp quản lý.

## 8. Khôi phục khi chỉ kube-apiserver gặp sự cố

Nếu etcd còn quorum và dữ liệu vẫn nhất quán, ưu tiên khôi phục API server:

- Kiểm tra API server process/static Pod, log và container state.
- Kiểm tra endpoint load balancer, target health và port.
- Kiểm tra certificate, SAN, CA chain và thời hạn chứng chỉ.
- Kiểm tra encryption provider configuration và KMS connectivity nếu API server dùng encryption at rest.
- Kiểm tra kết nối tới etcd, certificate client và network ACL.
- Kiểm tra admission webhook có timeout hoặc làm API request bị treo.
- Kiểm tra API server flags, manifest và resource pressure.

Khi API server hoạt động trở lại, kiểm tra /livez và /readyz. Readiness chỉ xác nhận API server đủ điều kiện nhận request theo health checks của nó; vẫn cần kiểm tra các thành phần khác.

Không restore etcd khi vấn đề chỉ nằm ở load balancer, certificate hoặc API server. Snapshot restore có thể đưa trạng thái cluster lùi về thời điểm cũ và làm mất object được tạo sau snapshot.

## 9. Khôi phục scheduler và controller-manager

Nếu API server hoạt động nhưng Pod mới không được schedule, kiểm tra:

- kube-scheduler process và log.
- Leader election lease trong namespace kube-system.
- Scheduler profile, plugin và configuration.
- Node Ready, allocatable, taint, affinity và quota.
- Pod Events có FailedScheduling hay không.

Nếu Deployment không tạo replica, Job không chạy hoặc Node condition không được reconcile, kiểm tra kube-controller-manager:

- Process/static Pod và log.
- Leader election.
- Kết nối API server.
- Controller flags và configuration.
- Admission hoặc API errors khiến controller không cập nhật object.

Scheduler và controller-manager không lưu desired state chính trong bộ nhớ của chúng; chúng đọc object từ API và liên tục reconcile. Khi khởi động lại, chúng tiếp tục từ trạng thái được lưu trong etcd thông qua API server. Không cần dựng lại từng Deployment nếu object trong etcd còn nguyên.

## 10. Khi etcd mất một member nhưng vẫn còn quorum

Nếu cluster ba member mất một member, hai member còn lại vẫn có thể giữ quorum. Trong trường hợp này, mục tiêu là khôi phục hoặc thay đúng member lỗi theo quy trình etcd, không restore toàn bộ cluster từ snapshot.

Quy trình khái quát:

1. Kiểm tra endpoint health, member list, alarm và log.
2. Xác định member hỏng, dữ liệu và disk có thể phục hồi hay không.
3. Kiểm tra hai member còn lại có quorum và replication ổn định.
4. Theo hướng dẫn phiên bản etcd, remove member hỏng và add member thay thế; ưu tiên cơ chế learner nếu phiên bản/hệ thống hỗ trợ.
5. Khởi tạo member mới với cấu hình peer URL và data directory mới.
6. Chờ member bắt kịp log và trạng thái healthy.
7. Kiểm tra lại quorum, endpoint health và alarm.

Không xóa data directory hoặc thêm lại member bằng một cấu hình đoán. Membership change sai có thể làm mất quorum của cluster vốn còn hoạt động.

## 11. Khi etcd mất quorum

Khi mất quorum, etcd không thể chấp nhận ghi mới. Nếu không thể phục hồi các member cũ để đạt quorum, quy trình disaster recovery thường phải dựng một etcd cluster mới từ snapshot đã xác minh.

Nguyên tắc quan trọng:

- Chọn snapshot hợp lệ gần nhất trước sự cố.
- Xác minh phiên bản etcd và compatibility với Kubernetes control plane.
- Khôi phục tất cả member của cluster mới từ cùng snapshot theo một cluster identity mới.
- Cô lập các member cũ để tránh cluster cũ và mới cùng hoạt động, gây split-brain.
- Dùng đúng peer URL, member name, data directory và cấu hình TLS.
- Sau restore, khởi động API server với endpoint etcd mới.
- Xác minh object, revision, encryption và controller trước khi mở traffic.

Không khởi động một member đã restore snapshot rồi ghép nó vào các member cũ chưa được khôi phục cùng cách. Một cluster mới phải có membership và cluster identity nhất quán.

## 12. Backup etcd định kỳ

Snapshot etcd là một phần quan trọng của backup Kubernetes control plane. Với etcd v3, ví dụ tạo snapshot có xác thực TLS:

~~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  snapshot save /secure-backup/etcd-snapshot.db
~~~~

Đường dẫn và certificate ở trên chỉ là ví dụ cho một kiểu kubeadm/self-managed deployment. Dùng endpoint và credential đúng với cluster thực tế; không chép private key vào script hoặc log.

Kiểm tra snapshot bằng công cụ tương thích với phiên bản etcd:

~~~~bash
etcdutl snapshot status /secure-backup/etcd-snapshot.db --write-out=table
~~~~

Snapshot phải được lưu ngoài node/volume đang chạy etcd, mã hóa khi lưu trữ, giới hạn quyền truy cập và kiểm tra định kỳ. Backup nằm cùng failure domain với cluster có thể mất cùng cluster.

## 13. Khôi phục snapshot etcd

Với etcd release sử dụng etcdutl, lệnh restore có dạng tổng quát:

~~~~bash
etcdutl snapshot restore /secure-backup/etcd-snapshot.db \
  --name <member-name> \
  --data-dir <new-data-directory> \
  --initial-cluster <member-map> \
  --initial-cluster-token <new-cluster-token> \
  --initial-advertise-peer-urls <peer-url>
~~~~

Đây là mẫu minh họa; tham số và công cụ restore phụ thuộc phiên bản etcd. Làm theo tài liệu chính thức tương ứng với binary đang dùng. Với cluster nhiều member, mỗi member phải được restore từ cùng snapshot với cấu hình membership mới nhất quán và data directory riêng.

Một số phiên bản etcd hỗ trợ bump revision và mark compacted khi restore snapshot. Các tùy chọn này giúp xử lý tình huống revision của cluster được khôi phục thấp hơn revision mà Kubernetes informer/client đã quan sát trước sự cố. Chỉ sử dụng theo hướng dẫn của phiên bản etcd và quy trình Kubernetes tương ứng; không tự thêm cờ không được binary hỗ trợ.

Không chạy restore lên data directory đang được etcd sử dụng. Dừng tiến trình cũ, giữ bản sao dữ liệu phục vụ điều tra nếu cần, restore vào thư mục mới và kiểm tra ownership/permission trước khi khởi động.

## 14. Những gì snapshot etcd không bao gồm

etcd snapshot chứa trạng thái object Kubernetes được lưu trong etcd, nhưng không phải bản backup toàn bộ dữ liệu ứng dụng hoặc mọi cấu hình ngoài cluster.

Các phần cần backup riêng:

| Thành phần | Ví dụ | Vì sao cần backup riêng |
|---|---|---|
| PersistentVolume data | Database files, uploads, state trên PVC | etcd chỉ lưu object PVC/PV, không chứa block/file data |
| External database | Managed SQL/NoSQL | Nằm ngoài etcd |
| Object storage | Bucket, blob, archive | Không được snapshot cùng etcd |
| Encryption keys/KMS | Key mã hóa Secret | Snapshot có thể chứa dữ liệu đã mã hóa; thiếu key sẽ không giải mã được |
| PKI và certificates | CA, API server, etcd, kubelet cert | Cần để các thành phần xác thực lẫn nhau |
| Static Pod manifests/config | API server, scheduler, controller-manager, etcd | Có thể nằm trên filesystem node, không phải object etcd |
| CNI/CSI configuration | Plugin config, driver credentials | Cần để network/storage hoạt động |
| DNS/LB/cloud infrastructure | API endpoint, load balancer, firewall, IAM | Hạ tầng ngoài object database có thể cần dựng lại |
| Registry artifacts | Container images và chart | Workload cần image để khởi động lại |

Backup strategy cần liên kết snapshot etcd với backup dữ liệu PV và external systems theo cùng mốc ứng dụng hoặc quy trình nhất quán. Nếu chỉ khôi phục etcd, Kubernetes có thể hiển thị PVC Bound trong khi dữ liệu thực tế đã mất hoặc không đồng bộ.

## 15. Bảo vệ snapshot, encryption configuration và Secret

Snapshot etcd có thể chứa Secret và dữ liệu nhạy cảm. Dù encryption at rest được bật, snapshot vẫn cần được coi là tài sản nhạy cảm:

- Mã hóa backup bằng cơ chế được quản lý.
- Giới hạn người và workload có quyền đọc snapshot.
- Lưu encryption configuration và key recovery ở nơi độc lập, bảo vệ chặt.
- Nếu dùng KMS, kiểm tra khả năng truy cập KMS và phiên bản plugin khi phục hồi.
- Không ghi credential, private key hoặc snapshot content vào log.
- Dùng immutable/offline backup khi mô hình đe dọa yêu cầu.
- Audit thao tác tạo, tải xuống, restore và xóa backup.

Nếu restore snapshot có Secret được mã hóa bằng provider key cũ nhưng API server chạy với key/config khác, API có thể không giải mã được dữ liệu. Phải giữ đúng encryption provider configuration và key material tương ứng.

## 16. Phục hồi API endpoint và chứng chỉ

Sau khi etcd sẵn sàng, kube-apiserver cần kết nối đúng endpoint và xác thực được với etcd. Các lỗi thường gặp:

- API server certificate hết hạn.
- SAN không chứa DNS/IP của endpoint hiện tại.
- CA hoặc client certificate không khớp.
- Load balancer trỏ tới instance cũ hoặc port sai.
- Firewall/security group chặn kết nối.
- API server dùng encryption configuration không tương thích.
- Static Pod manifest trỏ tới data directory hoặc endpoint cũ.

Với kubeadm, có thể kiểm tra trạng thái component qua static Pod, kubelet và manifest trong thư mục cấu hình control plane. Không thay certificate hoặc sửa manifest đồng loạt khi chưa xác định nguyên nhân và cách rollback.

## 17. Xác minh API server đã sẵn sàng

Khi API endpoint phản hồi:

~~~~bash
# Kiểm tra health chi tiết
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'

# Xác minh API discovery và object cơ bản
kubectl version
kubectl get --raw='/api'
kubectl get namespaces
~~~~

/livez cho biết process API server còn sống; /readyz cho biết API server sẵn sàng nhận request theo các health checks đang cấu hình.

Tiếp tục kiểm tra log API server, API request latency, error rate, admission webhook và audit log. Một API server trả HTTP 200 cho health endpoint chưa chứng minh etcd, scheduler và controller-manager đều khỏe.

## 18. Xác minh etcd sau phục hồi

Với etcdctl tương thích, kiểm tra:

~~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  endpoint health --cluster

ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  endpoint status --cluster --write-out=table

ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  member list --write-out=table
~~~~

Xác minh:

- Tất cả endpoint dự kiến đều healthy.
- Member list đúng với cấu hình cluster.
- Leader được bầu và các member bắt kịp.
- Không còn alarm như NOSPACE.
- Disk latency, fsync và network replication ổn định.
- Snapshot revision và dữ liệu được phục hồi theo runbook.

Không xóa alarm hoặc compact dữ liệu chỉ để làm trạng thái hiển thị xanh. Tìm nguyên nhân, giải phóng dung lượng hoặc xử lý theo quy trình etcd trước.

## 19. Xác minh scheduler và controller-manager

Sau khi API server và etcd khỏe:

- Xem Pod control plane trong namespace kube-system nếu cluster tự quản lý.
- Kiểm tra log scheduler/controller-manager.
- Xác nhận leader election lease và chỉ có leader hoạt động theo thiết kế.
- Kiểm tra Pod Pending có được scheduler xử lý.
- Kiểm tra Deployment thiếu replica có được controller tạo Pod mới.
- Kiểm tra Job/CronJob có tiếp tục tạo và hoàn thành tác vụ.
- Kiểm tra Node condition và lease/heartbeat được cập nhật.

Ví dụ:

~~~~bash
kubectl get pods -n kube-system -o wide
kubectl get leases -n kube-system
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~~

Tên lease và label Pod phụ thuộc cách cài đặt. Không kết luận controller hỏng chỉ từ tên Pod; xem log, lease, metrics và khả năng reconcile thực tế.

## 20. Xác minh node và system DaemonSet

Kiểm tra từng node:

~~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
~~~~

Xem condition Ready, MemoryPressure, DiskPressure, PIDPressure, taint, allocatable và heartbeat. Node có thể vẫn NotReady sau khi control plane phục hồi vì kubelet chưa kết nối, certificate lỗi, runtime hỏng hoặc CNI chưa hoạt động.

Kiểm tra DaemonSet quan trọng:

~~~~bash
kubectl get daemonsets -A
kubectl get pods -n kube-system -o wide
~~~~

Đặc biệt xác minh CNI, CSI node plugin, DNS, proxy/dataplane, log agent và metrics agent. Không chỉ nhìn số Pod Running; kiểm tra desired/current/ready count và log của agent.

## 21. Xác minh network, DNS và Service

Sau control plane outage, Pod có thể còn chạy nhưng EndpointSlice hoặc các controller network cần reconcile có thể đã cũ.

Kiểm tra:

- CoreDNS Pod và Service có Ready không.
- Pod có phân giải được service DNS nội bộ không.
- EndpointSlice có endpoint Ready cho Service quan trọng không.
- NetworkPolicy và CNI agent có hoạt động không.
- Ingress/Gateway/LoadBalancer target có trỏ tới endpoint hợp lệ không.
- Pod giữa các node và zone có thể giao tiếp không.

Lệnh:

~~~~bash
kubectl get services -A
kubectl get endpointslices -A
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl get networkpolicies -A
~~~~

Label CoreDNS có thể khác theo bản phân phối; điều chỉnh selector theo cluster. Kiểm tra từ một Pod ứng dụng bằng DNS lookup và request thử tới Service, không chỉ kiểm tra object API.

## 22. Xác minh storage và volume attachment

Control plane có thể phục hồi trong khi storage chưa sẵn sàng. CSI controller hoặc node plugin có thể cần thời gian để reconcile volume attachment.

Kiểm tra:

~~~~bash
kubectl get storageclasses
kubectl get pvc -A
kubectl get pv
kubectl get volumeattachments
~~~~

Xác minh PVC Bound, Pod mount thành công, filesystem có quyền phù hợp và dữ liệu đọc/ghi đúng. Với database, kiểm tra replication, quorum, recovery log và consistency theo công cụ của database.

Không xóa VolumeAttachment hoặc force detach volume chỉ để Pod chuyển sang Running. Nếu node cũ còn ghi, thao tác đó có thể tạo hai writer và làm hỏng dữ liệu.

## 23. Xác minh workload sau sự cố

Với mỗi ứng dụng quan trọng, kiểm tra:

| Lớp | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Desired state | Replica count, image và config đúng | Deployment/StatefulSet spec |
| Pod health | Pod Ready, không restart bất thường | Pod conditions, restart count, logs |
| Rollout | Revision và rollout hoàn tất | rollout status, ReplicaSet |
| Service | Endpoint Ready và traffic tới được | EndpointSlice, synthetic request |
| Dependency | Database, cache, broker kết nối được | Health check và application metrics |
| Storage | PVC mount và dữ liệu đúng | Volume status, checksum, application validation |
| Autoscaling | HPA metrics và desired replicas hợp lý | HPA conditions, metrics API |
| Disruption policy | PDB selector và allowed disruptions đúng | PDB status |
| Batch work | Job/CronJob không bị bỏ lỡ hoặc chạy trùng | Job status, execution ledger |
| Business outcome | Giao dịch và dữ liệu nghiệp vụ đúng | Đối soát và business SLI |

Lệnh cơ bản:

~~~~bash
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide
kubectl get jobs,cronjobs -A
kubectl get hpa,pdb -A
kubectl rollout status deployment/<deployment-name> -n <namespace>
~~~~

Pod Running không đồng nghĩa Ready. Pod Ready không chứng minh business transaction thành công. Cần kết hợp Kubernetes status với metrics, logs, traces và kiểm tra nghiệp vụ.

## 24. Xác minh dữ liệu và tính đúng đắn nghiệp vụ

Khôi phục etcd có thể khôi phục object Kubernetes về một thời điểm trước sự cố. Nếu hệ thống ứng dụng tiếp tục ghi dữ liệu trong thời gian control plane không hoạt động, dữ liệu ứng dụng có thể mới hơn snapshot etcd. Hai hệ thống cần được đối soát.

Ví dụ:

- Một giao dịch đã commit ở database nhưng Pod không thể cập nhật trạng thái Job do API server lỗi.
- Consumer đã xử lý message nhưng execution record trong Kubernetes custom resource chưa được cập nhật.
- PVC đã được ghi dữ liệu sau thời điểm snapshot; etcd snapshot chỉ lưu metadata volume.
- Một operator restore object về trạng thái cũ và có thể lặp side effect khi reconcile lại.

Cần kiểm tra idempotency key, transaction log, message offset, checkpoint, database replication và audit record. Không tự động chạy lại mọi Job hoặc operator action trước khi xác định công việc nào đã hoàn thành.

## 25. Backup và disaster recovery plan

Một kế hoạch DR cho control plane nên bao gồm:

- etcd snapshot định kỳ và bản sao ngoài cluster.
- Kiểm tra snapshot status/hash và restore drill định kỳ.
- Certificate authority, certificate, private key và bootstrap credentials.
- Encryption provider configuration và KMS recovery path.
- Static Pod manifests, control plane flags và cluster configuration.
- API endpoint DNS/load balancer và firewall rules.
- CNI/CSI, admission webhook, CRD và operator manifests.
- PV backup/snapshot và backup external database/object store.
- Container images, Helm charts và GitOps repository.
- Danh sách owner, escalation, runbook và recovery contacts.
- RPO/RTO cho control plane và từng ứng dụng quan trọng.

RPO xác định lượng dữ liệu có thể mất theo thời gian; RTO xác định thời gian mục tiêu để khôi phục dịch vụ. RPO của etcd snapshot không tự động bằng RPO của database hoặc PV. Mỗi hệ thống dữ liệu cần mục tiêu và quy trình riêng.

## 26. Kiểm thử phục hồi định kỳ

Backup chưa được restore thử chưa phải bằng chứng phục hồi được. Thực hiện diễn tập trong môi trường cô lập:

1. Chọn snapshot và ghi nhận timestamp, etcd version, cluster version.
2. Tạo môi trường phục hồi không kết nối traffic production.
3. Restore etcd theo runbook và cấu hình membership đúng.
4. Khởi động API server và control plane components.
5. Xác minh API, node, CRD, Secret decryption và controller.
6. Khôi phục PV/external database vào môi trường test.
7. Chạy kiểm tra workload và business validation.
8. Đo thời gian thực tế và lượng dữ liệu mất.
9. Ghi lại bước lỗi, cập nhật runbook và đào tạo người trực.

Không diễn tập restore trực tiếp trên cluster production đang phục vụ. Dùng môi trường riêng, credential riêng và snapshot được bảo vệ.

## 27. Quy trình mở lại traffic

Sau khi control plane và workload đã được xác minh, mở traffic từng bước:

1. Xác nhận API server/etcd/controller ổn định trong khoảng quan sát.
2. Xác nhận node và system DaemonSet Ready.
3. Xác nhận Service, EndpointSlice, DNS, Ingress/Gateway và NetworkPolicy.
4. Xác nhận storage, database, cache và message broker.
5. Chạy smoke test với traffic nội bộ hoặc tỷ lệ nhỏ.
6. Theo dõi error rate, latency, saturation và business SLI.
7. Tăng traffic dần khi không có dấu hiệu lỗi.
8. Mở lại pipeline deploy, autoscaler và automation sau khi kiểm tra trạng thái.
9. Theo dõi backlog Job/queue và xử lý lịch bị bỏ lỡ theo idempotency.

Nếu metric xấu đi, dừng tăng traffic và quay lại trạng thái ổn định gần nhất. Không mở toàn bộ traffic chỉ vì mọi Pod hiển thị Running.

## 28. Các lỗi phục hồi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Restore etcd khi quorum vẫn khỏe | Mất thay đổi mới hơn snapshot | Chẩn đoán API/controller trước; chỉ restore khi cần |
| Restore một member vào cluster cũ | Membership không nhất quán, nguy cơ split-brain | Dùng quy trình member replacement hoặc restore toàn cluster mới |
| Không giữ encryption key/config | API không giải mã được Secret | Khôi phục đúng key và encryption provider configuration |
| Chỉ backup etcd | Mất dữ liệu PV/external database | Backup từng hệ thống dữ liệu riêng |
| Mở traffic ngay khi API ready | Workload hoặc dependency chưa khỏe | Xác minh node, network, storage và business health |
| Bỏ qua PDB và quorum | Nhiều replica/member bị gián đoạn cùng lúc | Thực hiện từng bước và chờ health ổn định |
| Chạy lại mọi Job sau outage | Side effect trùng | Đối soát execution ledger và idempotency |
| Không kiểm tra certificate/clock | TLS hoặc authentication thất bại | Kiểm tra CA, SAN, expiry và đồng bộ thời gian |
| Không giữ snapshot ngoài cluster | Backup mất cùng failure domain | Lưu bản sao độc lập, immutable/offline nếu cần |

## 29. Checklist khôi phục control plane

**Khoanh vùng**

- Xác định lỗi nằm ở load balancer, API server, etcd, scheduler hay controller.
- Kiểm tra network, DNS, certificate và node control plane.
- Xác định etcd còn quorum hay đã mất quorum.
- Bảo toàn log, audit và snapshot hiện có.
- Tạm dừng thay đổi không cần thiết trong thời gian điều tra.

**Khôi phục control plane**

- Nếu etcd còn quorum, phục hồi member lỗi hoặc API server theo nguyên nhân.
- Nếu mất quorum và không thể phục hồi member, restore cluster mới từ snapshot đã xác minh.
- Khôi phục encryption key/config, certificate và API endpoint.
- Xác minh etcd health/member/leader.
- Xác minh API /livez và /readyz.
- Xác minh scheduler/controller-manager leader và reconcile.

**Xác minh workload**

- Node Ready và heartbeat cập nhật.
- CNI, CSI, DNS, proxy/dataplane và DaemonSet hoạt động.
- Deployment/StatefulSet/Job đạt desired state.
- Service EndpointSlice và synthetic request đúng.
- PVC/PV attach, dữ liệu và database quorum đúng.
- HPA, PDB, operator và admission webhook hoạt động.
- Business data, transaction và side effect được đối soát.

**Mở lại dịch vụ**

- Chạy smoke test và traffic nhỏ.
- Theo dõi SLO, error rate, latency và backlog.
- Tăng traffic theo từng bước.
- Mở lại automation và pipeline có kiểm soát.
- Ghi lại timeline, RPO/RTO thực tế và bài học sau sự cố.

## 30. Những điểm cần nắm vững

- Control plane gồm API server, etcd, scheduler, controller-manager và cloud-controller-manager.
- Khi control plane lỗi, container đang chạy có thể tiếp tục phục vụ nhưng scheduling và reconciliation bị suy giảm.
- etcd cần quorum để ghi; ba member cần hai member khỏe, năm member cần ba.
- API server hỏng trong khi etcd còn khỏe cần sửa API path; không restore etcd theo phản xạ.
- Mất quorum không thể giải quyết bằng cách tùy tiện ghép một member đã restore vào cluster cũ; cần phục hồi membership nhất quán.
- Snapshot etcd không chứa dữ liệu PV, external database, object storage hoặc toàn bộ cấu hình hạ tầng.
- Secret được mã hóa cần đúng encryption provider configuration và key material để giải mã sau restore.
- /livez và /readyz xác minh health API server; vẫn cần xác minh scheduler, controller, node và workload.
- Node Ready, Pod Running và Job Complete không tự chứng minh dữ liệu nghiệp vụ chính xác.
- Phục hồi đáng tin cậy cần backup độc lập, restore drill, RPO/RTO và đối soát dữ liệu sau sự cố.

Khôi phục control plane chỉ là bước đưa khả năng quản lý cluster trở lại. Chỉ khi node, network, storage, workload và dữ liệu nghiệp vụ đều được xác minh, hệ thống mới có đủ bằng chứng để mở lại traffic và tiếp tục vận hành bình thường.
