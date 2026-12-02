# Kiểm thử cập nhật, thất bại một phần và quay lại phiên bản

## Vì sao phải kiểm thử cả quá trình cập nhật và phương án quay lại?

Nâng cấp Kubernetes hoặc các thành phần của cluster là một chuỗi thay đổi có phụ thuộc. Control plane, kubelet, container runtime, node image, CNI, CSI, CoreDNS, admission webhook, operator và workload có thể được cập nhật ở các thời điểm khác nhau. Trong thời gian chuyển tiếp, cluster thường chạy trạng thái hỗn hợp: control plane đã ở phiên bản mới nhưng một số node vẫn ở phiên bản cũ; một phần CNI agent đã cập nhật; CRD đã đổi schema nhưng controller chưa đổi; hoặc migration dữ liệu đã hoàn tất nhưng ứng dụng mới chưa rollout thành công.

Một bài kiểm thử chỉ xác nhận “nâng cấp thành công” trong trường hợp lý tưởng sẽ bỏ sót các trạng thái này. Sự cố thực tế thường xuất hiện khi một bước thành công, bước tiếp theo thất bại, hoặc lệnh điều phối bị timeout trong khi thao tác phía dưới vẫn tiếp tục. Khi đó, người vận hành cần biết cluster đang ở trạng thái nào, phần nào đã thay đổi, phần nào còn cũ và có thể quay lại đến đâu.

**Kiểm thử cập nhật, thất bại một phần và quay lại phiên bản** xác minh ba khả năng:

1. Quy trình nâng cấp đạt trạng thái mong muốn khi các điều kiện bình thường.
2. Khi một thành phần hoặc một batch thất bại, hệ thống giữ được trạng thái an toàn và người vận hành nhận biết đúng phạm vi ảnh hưởng.
3. Có thể phục hồi bằng rollback, restore hoặc forward-fix theo kế hoạch đã xác minh, đồng thời dữ liệu và dịch vụ trở lại mức chấp nhận được.

Phạm vi bài này bao gồm kiểm thử platform upgrade và workload rollout trong cluster Kubernetes. Một phép thử thành công phải kiểm tra cả trạng thái Kubernetes, chức năng ứng dụng, dữ liệu, network, storage và chỉ số dịch vụ.

## Phân biệt kiểm thử upgrade, rollback và recovery

Các khái niệm liên quan nhưng không đồng nghĩa:

| Hoạt động | Mục tiêu | Câu hỏi cần trả lời |
|---|---|---|
| Upgrade test | Xác minh đường nâng cấp từ trạng thái hiện tại đến đích | Các thành phần có tương thích và workload có hoạt động sau mỗi bước không? |
| Partial-failure test | Xác minh hành vi khi chỉ một phần thay đổi thành công | Cluster có phát hiện trạng thái lệch và dừng ở điểm an toàn không? |
| Rollback test | Xác minh khả năng quay về phiên bản/cấu hình trước | Có thể khôi phục phiên bản trước mà không làm hỏng dữ liệu hoặc phụ thuộc không? |
| Recovery test | Xác minh khả năng phục hồi sau sự cố | Dịch vụ và dữ liệu có trở lại trong RTO/RPO yêu cầu không? |
| Forward-fix test | Xác minh cách sửa tiến lên khi downgrade không được hỗ trợ | Có thể đưa cluster từ trạng thái dở dang đến một trạng thái được hỗ trợ không? |

Rollback thường là một hành động trong kế hoạch recovery, nhưng không phải mọi recovery đều là rollback. Ví dụ, Kubernetes control plane hoặc CRD storage version có thể không hỗ trợ downgrade; phương án hợp lệ có thể là sửa add-on, hoàn tất upgrade hoặc restore theo quy trình được nhà cung cấp hỗ trợ.

## Xác định phạm vi và tiêu chí thành công

Trước khi viết test case, cần xác định chính xác thay đổi được kiểm thử:

- Phiên bản Kubernetes hiện tại và phiên bản đích, cùng các minor version trung gian nếu có.
- Loại cluster: managed hay self-managed, topology control plane, số node và failure domain.
- OS/node image, kernel, kubelet và container runtime hiện tại/đích.
- CNI, CSI, CoreDNS, kube-proxy/dataplane, metrics server, ingress/gateway và các add-on.
- CRD, operator, admission webhook, policy engine và service mesh.
- Workload đại diện: Deployment, StatefulSet, DaemonSet, Job, CronJob và workload có GPU/local storage nếu có.
- Dependency ngoài cluster: database, queue, object storage, identity provider, DNS và load balancer.
- Nguồn desired state: Helm, Kustomize, GitOps controller hay pipeline trực tiếp.
- RTO, RPO, SLO/SLI, maintenance window và giới hạn gián đoạn chấp nhận được.

Tiêu chí thành công phải đo được. Ví dụ:

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Control plane | API server healthy; controller/scheduler hoạt động; API discovery và admission không lỗi |
| Node | Tất cả node trong phạm vi nâng cấp đạt `Ready`, version đúng mục tiêu và không có condition bất thường kéo dài |
| Workload | Replica Ready/Available đạt mức mong muốn; không có Pod Pending/CrashLoopBackOff ngoài baseline |
| Network | DNS, Pod-to-Pod, Pod-to-Service, egress, NetworkPolicy và ingress route hoạt động |
| Storage | PVC mount, read/write, detach/attach, snapshot/restore và resize theo chức năng được dùng |
| Dữ liệu | Schema/version đúng; invariant nghiệp vụ giữ nguyên; không mất hoặc nhân đôi giao dịch ngoài chính sách |
| Dịch vụ | Error rate, latency, queue lag và saturation nằm trong ngưỡng đã thống nhất |
| Recovery | Rollback/forward-fix đạt trạng thái khỏe trong RTO; dữ liệu nằm trong RPO |
| Security | RBAC, admission, TLS, Secret access và network policy vẫn đúng sau cập nhật |

Không đặt ngưỡng tùy ý sau khi thấy kết quả. Xác định baseline và ngưỡng chấp nhận trước khi chạy thử để tránh hợp thức hóa một lần nâng cấp gây suy giảm.

## Thiết lập baseline trước khi cập nhật

Baseline là ảnh chụp trạng thái và hiệu năng trước thay đổi. Nếu không có baseline, khó phân biệt lỗi mới với lỗi tồn tại từ trước.

Ghi nhận tối thiểu:

- Kubernetes/control plane version, node version, OS/kernel, runtime và node image.
- Phiên bản image digest của workload và cấu hình rollout.
- Số replica mong muốn, Ready, Available, restart count và Pod distribution theo node/zone.
- PDB, topology spread, affinity/anti-affinity, taint/toleration và resource requests/limits.
- Trạng thái CNI/CSI/CoreDNS, APIService, CRD và admission webhook.
- DNS resolution, service connectivity, ingress/TLS và NetworkPolicy.
- PVC/PV, VolumeAttachment, storage latency, error rate và snapshot status.
- Database replication lag, connection count, transaction latency, queue depth/lag và consumer throughput.
- Request rate, error rate, p95/p99 latency, saturation, HPA behavior và node capacity.
- Events, logs, traces và cảnh báo đang tồn tại.

Các lệnh thu thập trạng thái cơ bản:

```bash
# Cluster và node
kubectl config current-context
kubectl version
kubectl get nodes -o wide

# Workload và PDB
kubectl get deployments,statefulsets,daemonsets,jobs -A
kubectl get pods -A -o wide
kubectl get pdb -A

# Add-ons, API và CRD
kubectl get pods -n kube-system -o wide
kubectl get apiservices
kubectl get crd

# Storage
kubectl get storageclasses,pv,pvc -A
kubectl get volumeattachments

# Events gần đây
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Lưu kết quả vào hệ thống test/evidence của tổ chức, kèm timestamp, cluster identity và release ID. Không đưa Secret hoặc dữ liệu nhạy cảm vào log kiểm thử.

## Xây dựng môi trường kiểm thử đại diện

Staging cần phản ánh những đặc tính có ảnh hưởng đến upgrade, không nhất thiết phải có cùng quy mô production. Nếu staging chỉ có một node và production có nhiều zone, nó không thể kiểm chứng đầy đủ node drain, quorum, topology hoặc node replacement.

Môi trường kiểm thử nên đại diện cho:

- Số lượng control plane và cơ chế HA tương tự production khi cần kiểm thử control plane.
- Ít nhất hai node trong node pool cần thử drain/rolling update; nhiều failure domain nếu production sử dụng multi-zone.
- CNI/CSI, node image, runtime, kernel và add-on cùng loại với production.
- Workload stateless và stateful, PDB, PVC, topology spread và autoscaler thực tế.
- Admission policy, CRD, operator, service mesh và observability agent.
- Traffic hoặc workload replay có tính chất gần với production, đã loại bỏ dữ liệu nhạy cảm.
- Dependency database/queue giả lập hoặc bản sao dữ liệu được phép dùng trong test.

Không kết nối test workload với database production hoặc queue production nếu chưa có phê duyệt và cách ly rõ ràng. Test rollback, migration và fault injection có thể thay đổi hoặc xóa dữ liệu.

## Các cấp độ kiểm thử

Một kế hoạch tốt kết hợp nhiều loại kiểm thử:

| Cấp độ | Nội dung | Kết quả cần quan sát |
|---|---|---|
| Static/preflight | Kiểm tra manifest, API version, image, CRD và compatibility matrix | Không có API bị loại bỏ, schema không hợp lệ hoặc version ngoài support range |
| Component | Test riêng CNI, CSI, runtime, CoreDNS, webhook và operator | Component healthy và chức năng cơ bản đúng |
| Integration | Kết nối workload qua Service, DNS, storage, queue và identity | Luồng giữa các thành phần hoạt động |
| Upgrade rehearsal | Chạy đầy đủ thứ tự nâng cấp trên staging | Không có bước ngoài kế hoạch; thời gian và trạng thái chuyển tiếp đo được |
| Resilience/fault injection | Tạo lỗi có kiểm soát tại một thành phần hoặc một node | Failure được phát hiện, blast radius giới hạn, recovery đúng |
| Rollback/recovery | Quay lại revision/image/node pool hoặc thực hiện forward-fix | Dịch vụ và dữ liệu đạt tiêu chí phục hồi |
| Performance | Đo latency, throughput, resource và queue sau thay đổi | Không vượt regression budget |
| Security | Kiểm tra RBAC, admission, TLS, Secret và policy | Không phát sinh quyền hoặc đường truy cập ngoài dự kiến |

Không nên chỉ chạy smoke test ở cuối. Các test component và integration phải được đặt giữa những bước nâng cấp để xác định chính xác điểm phát sinh lỗi.

## Kiểm thử compatibility và upgrade path

Trước khi thực hiện thay đổi, kiểm tra tổ hợp phiên bản hiện tại, đích và các trạng thái hỗn hợp trong quá trình nâng cấp.

Các tình huống cần kiểm tra:

1. Control plane mới hoạt động với node/kubelet cũ trong khoảng version skew được hỗ trợ.
2. Kubelet/runtime mới hoạt động với control plane đích theo compatibility matrix.
3. CNI mới tương thích kernel, CRD và dataplane trong giai đoạn rollout agent theo node.
4. CSI controller, node plugin và sidecar tương thích khi một số Pod/volume operation đang diễn ra.
5. Operator mới đọc/ghi custom resource cũ; conversion webhook và CRD storage version hoạt động.
6. Admission webhook, policy engine và APIService hoạt động khi control plane được nâng.
7. Workload manifest không gọi API đã bị loại bỏ.
8. Node autoscaler, scheduler và cloud provider integration vẫn cấp node đúng loại.

Ma trận test nên có cột phiên bản nguồn, phiên bản đích, trạng thái trung gian, kết quả và evidence. Nếu vendor không hỗ trợ một trạng thái mixed-version, không dùng staging để “thử xem có chạy không” trên production; cần theo upgrade guide chính thức.

## Kiểm thử workload sau mỗi bước

### Deployment và ứng dụng stateless

Kiểm tra:

- Pod mới dùng đúng image digest và cấu hình mong muốn.
- Readiness/liveness/startup probe hoạt động đúng.
- Rolling update không làm replica Available giảm dưới ngưỡng.
- Service/EndpointSlice có endpoint mới và không giữ endpoint cũ ngoài dự kiến.
- Request success, latency, error rate và các nghiệp vụ quan trọng đúng.
- Rollback image về revision trước hoạt động khi schema tương thích.

Lệnh tham khảo:

```bash
kubectl rollout status deployment/orders-api -n staging --timeout=5m
kubectl get deployment orders-api -n staging -o wide
kubectl get rs -n staging -l app=orders-api
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api
```

### StatefulSet và ứng dụng có dữ liệu

Kiểm tra:

- Pod ordinal, stable identity và PVC giữ đúng quan hệ.
- Pod reschedule không làm mất hoặc gắn nhầm volume.
- Database replication, quorum, leader election và failover đúng.
- Dữ liệu sau restart/rollout còn đọc được; checksum/invariant nghiệp vụ đúng.
- Snapshot/restore thực sự phục hồi được dữ liệu trong thời gian mục tiêu.
- Migration schema tương thích với phiên bản ứng dụng trước và sau.

Không dùng `kubectl rollout undo` như phép thử duy nhất cho stateful workload. Rollback Pod template không đảo ngược dữ liệu đã ghi hoặc schema migration đã commit.

### DaemonSet và node agent

Kiểm tra agent có chạy trên đúng node, version đúng và không làm mất network/storage/security telemetry. Với CNI/CSI/security agent, rollout một node trước, xác minh chức năng rồi mới mở rộng.

## Kiểm thử thất bại một phần

Partial failure xảy ra khi một số bước đã hoàn tất, một số bước chưa bắt đầu hoặc thất bại. Test cần cố ý tạo những trạng thái này để xác minh quy trình điều phối không coi toàn bộ release là thành công hoặc rollback sai lớp.

| Tình huống | Cách tạo trong môi trường test | Kết quả mong đợi |
|---|---|---|
| Control plane đã nâng, node chưa nâng | Dừng workflow sau bước control plane | API và workload còn hoạt động trong version skew được hỗ trợ; trạng thái node được nhận diện rõ |
| Một phần node pool đã thay | Dừng sau canary hoặc batch đầu | Node pool cũ/mới cùng tồn tại theo ma trận; scheduler vẫn đặt Pod đúng |
| Node mới không tạo được | Giới hạn quota hoặc dùng cấu hình node pool test không hợp lệ | Workflow dừng; không drain thêm node cũ; capacity và lý do được báo cáo |
| CNI agent rollout chỉ hoàn tất một phần | Dùng canary/test deployment có khả năng rollback | Node chưa nâng vẫn có network; agent mới không phá dataplane; batch sau bị giữ lại |
| CSI controller nâng nhưng node plugin lỗi | Dùng staging driver/version có lỗi được mô phỏng | PVC hiện có không bị xóa; attach/mount lỗi được phát hiện; thao tác mới được kiểm soát |
| CRD đã cập nhật, operator mới lỗi | Dừng sau CRD migration hoặc dùng image lỗi trong staging | Custom resource vẫn đọc được; có kế hoạch sửa controller hoặc restore theo hướng dẫn |
| Job migration hoàn tất, app rollout thất bại | Cho migration thành công rồi cố ý làm readiness fail | Pipeline không báo release thành công; app có thể rollback nếu schema tương thích |
| App rollout thành công một phần | Làm một replica mới crash hoặc readiness fail | Replica cũ tiếp tục phục vụ theo chiến lược; rollout stalled được phát hiện |
| GitOps reconcile lại trạng thái cũ | Revert desired state hoặc tạo drift có kiểm soát | Hệ thống hội tụ theo nguồn được xác định; không có hai nguồn ghi xung đột kéo dài |
| Collector/monitoring tạm mất | Chặn telemetry trong staging | Thiếu telemetry được cảnh báo; không nhầm việc không có alert với hệ thống khỏe |

Khi tạo partial failure, chỉ thay đổi một điều kiện chính mỗi lần. Nếu đồng thời làm hỏng CNI, CSI và API server, rất khó biết test nào đã chứng minh được hành vi nào.

## Kiểm thử lỗi node và quá trình drain

Bảo trì node là tình huống thường gặp khi nâng OS, kernel, runtime và kubelet. Cần thử cả drain có kế hoạch và node mất đột ngột vì chúng đi qua cơ chế khác nhau.

### Voluntary disruption

Trong staging, chọn node có workload đại diện, kiểm tra PDB và capacity rồi thực hiện:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl cordon <node-name>
kubectl drain <node-name> --ignore-daemonsets
```

Xác minh Pod controller-managed được tạo lại ở node khác, PDB được tôn trọng, volume attach đúng và request không vượt ngưỡng lỗi. Nếu drain bị chặn vì `disruptionsAllowed: 0`, test phải ghi nhận đúng lý do thay vì dùng `--force` để làm cho lệnh kết thúc.

### Abrupt node loss

Mô phỏng node mất bằng cách tắt node test hoặc dùng công cụ fault injection được kiểm soát. Quan sát thời gian phát hiện node NotReady, eviction/taint behavior, thời gian Pod được thay thế và tác động đến StatefulSet/database. Không dùng một phép tắt node production để thay cho test.

PDB chủ yếu kiểm soát voluntary eviction; nó không ngăn node crash. Với stateful workload, phải kiểm tra fencing, quorum và cơ chế failover riêng.

## Kiểm thử CNI, DNS và đường truyền

Sau nâng cấp CNI hoặc dataplane, một Pod `Running` chưa đủ để chứng minh mạng hoạt động. Dùng test Pod trong namespace được phép để kiểm tra:

- Pod-to-Pod trong cùng node và khác node.
- Pod-to-Service qua ClusterIP và endpoint selection.
- DNS truy vấn tên Service FQDN và external name.
- Egress đến dependency được allowlist.
- NetworkPolicy cho phép và chặn đúng luồng.
- Ingress/Gateway, TLS termination và health check.
- MTU, packet loss, connection reset và latency khi có thay đổi dataplane.

Ví dụ:

```bash
kubectl run netcheck --rm -it -n staging \
  --image=busybox:1.36 --restart=Never -- sh

# Chạy bên trong test Pod
nslookup orders-api.staging.svc.cluster.local
wget -S -O- http://orders-api.staging.svc.cluster.local/health/ready
```

Image và công cụ test cần được phê duyệt trong registry của tổ chức. Không dùng test Pod có quyền privileged hoặc hostNetwork nếu bài test không yêu cầu.

## Kiểm thử CSI và dữ liệu persistent

Test storage phải kiểm tra vòng đời đầy đủ, không chỉ tạo được PVC:

1. Provision PVC bằng StorageClass mục tiêu.
2. Mount volume vào Pod và ghi dữ liệu có checksum.
3. Restart hoặc reschedule Pod; đọc lại và xác minh checksum.
4. Drain node hoặc chuyển Pod sang node khác nếu topology cho phép.
5. Thử snapshot/restore nếu driver hỗ trợ.
6. Thử resize hoặc attach/detach theo tính năng đang sử dụng.
7. Xác minh không có volume bị attach đồng thời sai cách hoặc filesystem corruption.

Với dữ liệu nghiệp vụ, dùng bộ dữ liệu test có thể tái tạo. Không chạy thao tác format, delete PVC hoặc force detach trên volume thật để mô phỏng failure. Test phải ghi rõ tính chất consistency của snapshot và điều kiện quiesce ứng dụng nếu cần.

## Kiểm thử migration và tương thích dữ liệu

Migration là một trong những nguồn rủi ro lớn nhất khi rollback. Cần thử tối thiểu các tình huống:

- Migration chạy thành công trước rollout ứng dụng.
- Migration lỗi trước khi commit.
- Migration lỗi sau khi một phần thao tác đã commit.
- Job bị xóa hoặc Pod bị restart khi đang chạy.
- Hai release cố chạy migration đồng thời.
- Migration hoàn tất nhưng ứng dụng mới không khởi động.
- Ứng dụng mới chạy nhưng backfill chưa hoàn tất.
- Rollback ứng dụng cũ trên schema đã expand.

Ưu tiên chiến lược expand-and-contract: thêm cấu trúc mới tương thích, triển khai code có thể chạy với cả schema cũ/mới, backfill theo batch, chuyển đọc/ghi rồi mới xóa cấu trúc cũ ở release sau. Test rollback cần chứng minh phiên bản cũ vẫn chạy được trên schema sau expand.

Nếu migration không transactional, kiểm tra checkpoint và khả năng chạy lại an toàn. Nếu migration có side effect không thể đảo ngược, định nghĩa forward-fix hoặc data repair thay cho giả định rằng undo Deployment sẽ phục hồi dữ liệu.

## Kiểm thử rollback theo từng lớp

Không có một lệnh rollback chung cho toàn bộ cluster. Mỗi lớp có phương án và giới hạn khác nhau.

| Lớp | Cách quay lại có thể dùng | Điều cần kiểm chứng |
|---|---|---|
| Application Deployment | `kubectl rollout undo`, revert Git hoặc deploy image digest trước | Readiness, SLI, schema compatibility và image thực tế |
| Helm/GitOps | Revert commit/values hoặc chọn revision được hỗ trợ | Reconciler hội tụ về desired state đúng; không bị tự ghi đè lại |
| Node image | Giữ node pool cũ hoặc thay node từ image trước nếu nền tảng hỗ trợ | Scheduling, capacity, local data và compatibility với control plane hiện tại |
| Container runtime/kubelet | Dùng node image hoặc quy trình downgrade được vendor hỗ trợ | Runtime cũ còn tương thích với kubelet/control plane không |
| CNI/CSI | Rollback theo hướng dẫn của vendor hoặc forward-fix | CRD/dataplane state và mixed-version có được hỗ trợ không |
| CRD/operator | Khôi phục controller/CRD theo upgrade guide, conversion và stored version | Custom resource còn đọc/ghi được; không mất object |
| Control plane | Thường dùng forward-fix; restore chỉ theo quy trình provider/distribution | Downgrade có được hỗ trợ không; tác động đến etcd state và workload |
| Database/schema | Forward migration, data repair hoặc restore theo kế hoạch | RPO, consistency, giao dịch phát sinh sau backup và compatibility |

### Kiểm thử rollback Deployment

```bash
# Xem revision và image hiện tại
kubectl rollout history deployment/orders-api -n staging
kubectl get deployment orders-api -n staging -o yaml

# Rollback về revision trước trong môi trường test
kubectl rollout undo deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# Xác minh Pod, image và endpoint
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api
```

Trong GitOps, thao tác `rollout undo` trực tiếp có thể bị reconciler ghi đè. Phép thử rollback phải dùng đúng nguồn desired state đang sở hữu workload, thường là revert commit hoặc cập nhật release reference trong Git.

### Kiểm thử rollback node pool

Nếu dùng blue-green, giữ pool cũ trong thời gian canary, chuyển workload sang pool mới và xác minh. Khi phát hiện lỗi, kiểm tra pool cũ còn tương thích với control plane hiện tại và có đủ capacity trước khi chuyển workload ngược. Không xóa pool cũ ngay sau khi node pool mới vừa `Ready`.

### Kiểm thử control plane và CRD

Không cố downgrade control plane hoặc xóa CRD trong một bài test thông thường nếu nhà cung cấp không hỗ trợ thao tác đó. Thay vào đó, diễn tập quy trình forward-fix hoặc restore trong môi trường cô lập theo hướng dẫn chính thức, bao gồm xác minh etcd snapshot và dữ liệu custom resource.

## Kiểm thử RTO, RPO và phục hồi dữ liệu

RTO là thời gian mục tiêu để khôi phục dịch vụ; RPO là mức mất dữ liệu tối đa được chấp nhận tính theo thời gian hoặc lượng dữ liệu. Hai mục tiêu cần được kiểm chứng bằng bài tập recovery thực tế.

Ví dụ test recovery:

1. Ghi nhận thời điểm bắt đầu sự cố và trạng thái dữ liệu.
2. Kích hoạt failover hoặc restore theo runbook.
3. Đo thời gian database, queue, storage và ứng dụng trở lại hoạt động.
4. Xác minh dữ liệu mới nhất được phục hồi trong giới hạn RPO.
5. Chạy kiểm tra invariant và đối soát giao dịch.
6. Đo thời gian toàn bộ request nghiệp vụ đạt SLI, không chỉ thời điểm Pod Ready.

Một database Pod `Ready` không chứng minh database đã nhận traffic an toàn. Cần kiểm tra leader/primary, replication lag, quorum, connection pool, read/write test và consistency. Với queue, kiểm tra consumer group, offset/acknowledgment và message redelivery.

## Fault injection và chaos testing có kiểm soát

Fault injection giúp xác minh hệ thống phản ứng khi có lỗi, nhưng phải có phạm vi và giới hạn rõ ràng.

Các loại lỗi có thể thử trong môi trường test:

- Xóa một Pod stateless để kiểm tra self-healing và endpoint update.
- Cordon/drain một node để kiểm tra rescheduling và PDB.
- Làm chậm hoặc chặn một dependency test để kiểm tra timeout, retry và circuit breaker.
- Dừng một replica của service hoặc một worker để kiểm tra khả năng tiếp tục xử lý.
- Giới hạn quota/capacity test để kiểm tra hành vi khi node mới không được cấp.
- Làm Collector hoặc telemetry endpoint unavailable để xác minh cảnh báo mất telemetry.
- Làm migration Job exit giữa chừng để kiểm tra tracking và retry safety.

Mỗi thử nghiệm cần có:

- Giả thuyết rõ ràng và tín hiệu chứng minh.
- Namespace/cluster/test data riêng.
- Giới hạn blast radius và thời gian chạy.
- Điều kiện dừng tự động hoặc người giám sát.
- Kế hoạch khôi phục và người chịu trách nhiệm.
- Kết quả đo trước, trong và sau thử nghiệm.

Không thực hiện fault injection trên production nếu chưa có quy trình được phê duyệt, giới hạn blast radius, thông báo các bên liên quan và khả năng dừng/khôi phục. Không mô phỏng mất quorum, xóa dữ liệu hoặc chặn control plane tùy tiện.

## Tự động hóa test trong pipeline nâng cấp

Pipeline có thể tổ chức thành các gate tuần tự:

```mermaid
flowchart TD
    A[Preflight và compatibility check] --> B[Backup / xác minh restore]
    B --> C[Upgrade staging]
    C --> D[Component và integration tests]
    D --> E[Partial failure / recovery rehearsal]
    E --> F[Canary production]
    F --> G{SLI và health đạt?}
    G -->|Không| H[Stop rollout và recovery runbook]
    G -->|Có| I[Tiếp tục batch]
    I --> J[Post-upgrade verification]
    J --> K[Update inventory và close release]
```

Pipeline cần phân biệt:

- Lệnh apply đã thành công với rollout đã hoàn tất.
- Job migration đã tạo với Job migration đã `Complete`.
- Node đã được tạo với node đã `Ready` và có thể nhận workload.
- Pod đã `Running` với Pod đã `Ready` và phục vụ traffic.
- Rollback command đã trả về với dịch vụ đã phục hồi.

Mỗi gate cần timeout, trạng thái thất bại, log/evidence và hành động tiếp theo. Timeout của client không có nghĩa controller đã hủy thao tác. Khi pipeline timeout, cần truy vấn trạng thái cluster trước khi retry để tránh chạy trùng migration hoặc tạo hai release cạnh tranh.

## Test matrix mẫu cho một đợt nâng cấp

| ID | Test case | Tiền điều kiện | Kết quả mong đợi |
|---|---|---|---|
| UPG-01 | Preflight version/API | Inventory và target version đã chọn | Upgrade path được hỗ trợ; API deprecated được xử lý |
| UPG-02 | Control plane upgrade | Backup và staging sẵn sàng | API/control plane healthy sau mỗi chặng |
| UPG-03 | Mixed node versions | Version skew được hỗ trợ | Workload tiếp tục hoạt động trong giai đoạn chuyển tiếp |
| UPG-04 | Node pool rolling | PDB/capacity đạt | Mỗi batch drain và reschedule không vượt disruption budget |
| UPG-05 | CNI upgrade | Test namespace và node đại diện | Pod networking, Service, policy và DNS hoạt động |
| UPG-06 | CSI upgrade | PVC test và dữ liệu checksum | Provision/mount/read/write/restore đạt |
| UPG-07 | CRD/operator upgrade | CRD backup và conversion test | Custom resource đọc/ghi và reconcile thành công |
| UPG-08 | App rollout | Image digest và baseline đã chốt | Replica Available, SLI trong ngưỡng |
| FAIL-01 | Node creation fails | Quota/capacity test được giới hạn | Workflow dừng, node cũ không bị drain tiếp |
| FAIL-02 | Partial CNI rollout | Canary node | Lỗi được phát hiện; không lan sang batch kế tiếp |
| FAIL-03 | Migration succeeds, app fails | Schema expand tương thích | Rollback app cũ hoạt động trên schema mới |
| FAIL-04 | Job interrupted | Test database | Trạng thái migration rõ; retry an toàn hoặc dừng có kiểm soát |
| RB-01 | Deployment rollback | Revision cũ còn lưu | Pod cũ Ready, traffic và SLI phục hồi |
| RB-02 | GitOps revert | Git là nguồn desired state | Reconciler hội tụ đúng revision đã revert |
| RB-03 | Node pool recovery | Pool cũ còn khả dụng | Workload có thể chuyển lại mà không mất dữ liệu |
| REC-01 | Backup restore | Backup được tạo trước test | Dữ liệu được phục hồi trong RTO/RPO và invariant đạt |
| OBS-01 | Telemetry interruption | Collector test có thể dừng | Mất telemetry được phát hiện; không báo hệ thống khỏe giả |

Test matrix cần được điều chỉnh theo cluster thực tế. Không phải mọi cluster đều có service mesh, GPU, multi-zone hoặc database trong cluster; đánh dấu N/A có lý do thay vì bỏ qua mà không ghi nhận.

## Tiêu chí dừng rollout và quyết định phục hồi

Trước khi bắt đầu, định nghĩa ngưỡng dừng rõ ràng. Ví dụ:

- Error rate vượt error budget hoặc ngưỡng release đã thống nhất.
- p95/p99 latency tăng quá regression budget trong thời gian quan sát.
- Số replica Available giảm dưới mức tối thiểu.
- Pod Pending, CrashLoopBackOff hoặc node NotReady vượt ngưỡng/thời gian cho phép.
- CNI/CSI/APIService/admission webhook không healthy.
- Database replication lag, queue lag hoặc storage error vượt ngưỡng.
- Có dấu hiệu mất dữ liệu, sai lệch checksum hoặc vi phạm invariant.

Khi một điều kiện dừng xảy ra:

1. Dừng mở rộng batch hoặc promotion tiếp theo.
2. Ghi lại release ID, phiên bản, thời điểm và các thao tác đã hoàn tất.
3. Xác định phạm vi ảnh hưởng và thành phần đã thay đổi.
4. Chọn pause, rollback, forward-fix hoặc restore theo runbook của lớp bị lỗi.
5. Xác minh dịch vụ và dữ liệu sau hành động phục hồi.
6. Chỉ tiếp tục upgrade khi nguyên nhân đã được hiểu và điều kiện tiếp tục được đáp ứng.

Không tự động rollback chỉ vì một metric dao động ngắn nếu ngưỡng/điều kiện chưa được xác định. Ngược lại, không tiếp tục rollout chỉ vì Kubernetes object vẫn ở trạng thái `Ready` khi SLI hoặc dữ liệu nghiệp vụ đã xấu đi.

## Evidence và báo cáo kết quả kiểm thử

Mỗi test case cần lưu:

- ID, mục tiêu, cluster/environment, release ID và người thực hiện.
- Phiên bản nguồn/đích và compatibility matrix được dùng.
- Tiền điều kiện, bước thực hiện và fault injection (nếu có).
- Timestamp, command/result, event, log, trace và metric liên quan.
- Kết quả thực tế so với tiêu chí pass/fail.
- Tác động dữ liệu, thời gian gián đoạn, RTO/RPO đo được.
- Hành động rollback/forward-fix và kết quả xác minh.
- Defect, owner, mức độ và quyết định tiếp tục/dừng.

Không ghi Secret, token, dữ liệu cá nhân hoặc payload nhạy cảm vào evidence. Dùng ID giả lập và redaction khi cần chia sẻ log.

## Những hiểu lầm thường gặp

- **Nâng cấp thành công ở staging là đủ:** staging có thể không đại diện topology, quota, volume và traffic production.
- **Chỉ cần test trạng thái cuối:** lỗi thường xảy ra ở trạng thái hỗn hợp giữa các bước.
- **Rollback là một nút undo cho cả cluster:** mỗi lớp có rollback path và giới hạn riêng.
- **Rollback Deployment phục hồi database:** Pod template không đảo ngược migration hoặc giao dịch đã commit.
- **Node Ready nghĩa là mọi chức năng đã tốt:** cần kiểm tra CNI, CSI, DNS, admission và workload.
- **PDB bảo vệ trước mọi sự cố node:** PDB giới hạn voluntary eviction, không ngăn node crash.
- **Pipeline timeout nghĩa là thao tác đã dừng:** controller có thể tiếp tục reconcile sau khi client timeout.
- **Retry Job luôn an toàn:** migration phải có idempotency, tracking và lock.
- **Không có alert nghĩa là hệ thống khỏe:** telemetry pipeline có thể đang mất dữ liệu.
- **Có thể downgrade mọi thành phần:** control plane, CRD và storage state có thể không hỗ trợ downgrade.

## Câu hỏi tự kiểm tra

- Upgrade test, partial-failure test, rollback test và recovery test khác nhau thế nào?
- Vì sao cần baseline trước khi bắt đầu nâng cấp?
- Những tiêu chí nào phải được đo trước khi mở rộng từ canary sang batch tiếp theo?
- Khi control plane đã nâng nhưng node chưa nâng, cần kiểm tra điều kiện gì?
- Vì sao CNI/CSI rollout một phần cần được kiểm thử riêng?
- PDB bảo vệ voluntary disruption như thế nào và không bảo vệ điều gì?
- Vì sao rollback ứng dụng cần schema tương thích ngược?
- Khi migration Job bị ngắt giữa chừng, cần biết những gì trước khi retry?
- Khi nào nên rollback và khi nào cần forward-fix?
- Làm thế nào kiểm chứng RTO/RPO thay vì chỉ dựa vào trạng thái Pod Ready?
- Vì sao pipeline timeout không đồng nghĩa thao tác Kubernetes đã dừng?
- Evidence nào cần lưu để có thể tái dựng một lần nâng cấp thất bại?

Kiểm thử cập nhật có giá trị khi bao phủ cả trạng thái bình thường, trạng thái thất bại một phần và quá trình phục hồi. Baseline giúp nhận biết regression; compatibility test xác minh tổ hợp phiên bản; fault injection làm lộ điểm yếu trong điều phối; rollback/recovery test chứng minh khả năng trở lại hoạt động với dữ liệu nhất quán. Khi mỗi bước có tiêu chí dừng, bằng chứng và phương án phục hồi đã diễn tập, đội vận hành có thể kiểm soát rủi ro của những thay đổi nền tảng và ứng dụng trong cluster.
