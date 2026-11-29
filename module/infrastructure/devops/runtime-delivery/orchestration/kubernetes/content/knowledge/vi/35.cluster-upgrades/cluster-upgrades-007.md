# Nâng cấp control plane rồi từng nhóm node theo công cụ hoặc nhà cung cấp

Nâng cấp Kubernetes là thay đổi **hệ thống điều phối đang duy trì trạng thái mong muốn** của toàn cụm. Không chỉ có số phiên bản `kube-apiserver` hoặc `kubelet` thay đổi: API được sử dụng bởi manifest và controller có thể đã bị loại bỏ, CNI/CSI/CoreDNS có thể cần phiên bản tương thích, node có thể bị drain, còn Pod phải được tạo lại hoặc chuyển chỗ trong điều kiện ngân sách gián đoạn có hạn. Vì vậy, một quy trình nâng cấp an toàn thường **nâng control plane trước, sau đó cập nhật từng node hoặc nhóm node theo đúng công cụ và nhà cung cấp**, với các cổng kiểm tra sức khỏe sau mỗi chặng.

Bài thuộc chương **Nâng cấp cụm** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Trên nền kiến thức về Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, người học sẽ thiết kế và thực hành quy trình nâng cấp **giữ tính khả dụng, kiểm soát thay đổi, theo dõi trạng thái thực tế và có đường phục hồi**. Bài giải thích nguyên tắc chung, minh họa với kubeadm tự quản lý và phân biệt cách làm trên dịch vụ Kubernetes được quản lý (managed Kubernetes).

## 1. Vì sao control plane thường được nâng trước node?

Control plane gồm API server, controller manager, scheduler và kho trạng thái etcd (hoặc backend được nhà cung cấp quản lý). Node chạy kubelet, container runtime và các agent phục vụ mạng, lưu trữ, giám sát. Kubernetes có **quy tắc lệch phiên bản (version skew policy)** giữa các thành phần; trong cách nâng cấp thông thường, kubelet ở node **không được mới hơn kube-apiserver**. Do đó, đưa node lên phiên bản mới trước khi control plane hỗ trợ phiên bản đó có thể tạo trạng thái không tương thích.

```mermaid
flowchart TD
    A[Kiểm kê phiên bản, API và add-on] --> B[Kiểm thử trên staging và chuẩn bị backup]
    B --> C[Nâng control plane theo công cụ hoặc provider]
    C --> D{API, etcd và controller khỏe?}
    D -->|Không| E[Dừng nâng node, xử lý hoặc phục hồi control plane]
    D -->|Có| F[Nâng add-on theo ma trận tương thích]
    F --> G[Nâng từng node hoặc từng node pool]
    G --> H{Node Ready, Pod Available, SLO đạt?}
    H -->|Không| I[Dừng nhóm tiếp theo, chẩn đoán và khôi phục]
    H -->|Có| J{Còn nhóm node cần nâng?}
    J -->|Có| G
    J -->|Không| K[Nghiệm thu toàn cụm và cập nhật runbook]
```

Đây là **thứ tự nguyên tắc**, không phải chỉ thị rằng tất cả add-on luôn phải nâng đúng một thời điểm. Một số nhà cung cấp yêu cầu nâng CNI trước, một số cập nhật CoreDNS/kube-proxy sau control plane, còn CSI hoặc admission webhook có thể cần tương thích trước khi nâng API. Quyết định cuối cùng phải theo **ma trận hỗ trợ của phiên bản đích, công cụ cài cụm và nhà cung cấp**.

### Nâng cấp phiên bản và thay đổi cấu hình là hai việc liên quan

| Nhóm thành phần | Có thể thay đổi gì khi nâng? | Dấu hiệu cần xác minh |
| --- | --- | --- |
| `kube-apiserver` | API được hỗ trợ, admission, authentication, phiên bản TLS/cấu hình | `/readyz`, lỗi request, API deprecated/removed |
| Controller manager và scheduler | Cách reconcile, scheduling và xử lý resource | Deployment, Job, HPA, StatefulSet, scheduler events |
| etcd | Định dạng/lưu trữ trạng thái, tương thích phiên bản và quorum | Sức khỏe endpoint, snapshot, quorum, disk latency |
| kubelet và container runtime | Khởi tạo Pod, CRI, cgroup và tương tác với API | Node Ready, Pod sandbox, kubelet/runtime logs |
| CNI, kube-proxy hoặc Service dataplane thay thế | Pod IP, routing, NetworkPolicy, Service NAT/eBPF | Pod-to-Pod, Service, DNS, network agent |
| CoreDNS và CSI | Phân giải tên, gắn/mount volume | DNS lookup, PVC bound, StatefulSet readiness |
| Webhook, CRD, operator, metrics | API compatibility, conversion, reconciliation | Admission errors, CRD conditions, operator logs |

**Mục tiêu nâng cấp thành công** không dừng ở `kubectl get nodes` cho thấy phiên bản mới. Cluster phải tạo được Pod, phục vụ traffic, xử lý lưu trữ, duy trì network policy và tiếp tục reconcile workload mà không làm vi phạm mục tiêu khả dụng đã thống nhất.

## 2. Chọn đường nâng cấp phù hợp với phiên bản đang chạy

Trước khi thao tác, xác định **phiên bản hiện tại, phiên bản đích, công cụ xây cụm và đường nâng cấp được hỗ trợ**. Kubeadm thường yêu cầu nâng tuần tự qua các phiên bản minor khi chuyển nhiều minor; managed provider có thể giới hạn các bước được phép và thêm điều kiện riêng. Một bản vá (*patch*) và một bước minor có phạm vi rủi ro khác nhau. Không nhảy qua nhiều minor chỉ vì package manager có thể cài một binary rất mới.

```bash
# Thu thập thông tin, không thay đổi cluster.
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion
kubectl get --raw=/version
```

`kubectl version` thể hiện phiên bản client/server khi API truy cập được; output thay đổi đôi chút theo phiên bản kubectl. Phiên bản trong `status.nodeInfo.kubeletVersion` có thể khác nhau giữa node trong quá trình nâng. Không suy phiên bản control plane từ một node hoặc từ riêng phiên bản `kubectl` trên máy cá nhân.

### Version skew: những điều cần đối chiếu

- Kubelet **không được mới hơn** phiên bản kube-apiserver mà nó kết nối tới theo chính sách được hỗ trợ. Mức kubelet được phép **cũ hơn** có giới hạn theo phiên bản; đừng tự gán một khoảng cố định cho mọi minor.
- Trong cụm HA, kube-apiserver có thể tạm thời chạy các minor khác nhau trong giới hạn được hỗ trợ, nhưng không nên duy trì lệch phiên bản lâu hoặc nâng các node tùy ý vượt ma trận.
- `kube-controller-manager`, `kube-scheduler`, `kubectl`, `kube-proxy`, kubeadm và add-on có **giới hạn skew khác nhau**. Kiểm tra tài liệu [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) **đúng phiên bản nguồn và đích**.
- Khi một API bị loại bỏ, manifest, chart Helm, CRD/webhook hoặc controller dùng API cũ có thể hỏng **dù các binary vẫn hợp lệ về skew**. Xử lý API trước khi nâng server.

Ví dụ giả định: cụm hiện ở minor `N`, muốn tới `N+2`. Với kubeadm, lập thành hai đợt riêng `N → N+1` và `N+1 → N+2`, mỗi đợt nâng control plane, kiểm tra, rồi node theo quy tắc. Không giả định một lệnh `kubeadm upgrade apply v1.(N+2).x` sẽ được hỗ trợ từ `N`.

## 3. Preflight: kiểm kê workload, API và rủi ro gián đoạn

Một kế hoạch nâng cấp phải có **baseline có thể kiểm chứng** và tiêu chí dừng rõ ràng. Nên thu thập tối thiểu:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get namespaces
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get hpa -A
kubectl get pvc -A
kubectl get storageclass
kubectl get apiservices
kubectl get crds
kubectl get events -A --sort-by=.lastTimestamp
```

Không phải mọi người vận hành có quyền truy cập toàn cluster; nếu trả `Forbidden`, cần kiểm tra RBAC và giao nhiệm vụ cho vai trò phù hợp, không hiểu nhầm “không có resource”. Nên lưu bản chụp trạng thái từ công cụ giám sát/incident system theo quy định, đồng thời ghi lại số Pod `Ready`, replica `Available`, lỗi ứng dụng và dung lượng node.

| Hạng mục | Câu hỏi trước khi nâng cấp | Hành động chuẩn bị |
| --- | --- | --- |
| API bị deprecated/removed | API group/version nào sẽ bị loại ở bản đích? Helm chart/operator có còn gọi API cũ? | Kiểm tra [API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/), API request metrics/audit và cập nhật manifest/controller |
| Admission/webhook | Webhook có hỗ trợ phiên bản mới, timeout hoặc failurePolicy làm chặn Pod create không? | Thử tạo workload trong staging, kiểm tra CA bundle/serving cert và conversion webhook |
| etcd và control plane | etcd có quorum/backup, certificate còn hạn, backend HA đủ số node? | Kiểm tra health từng thành viên, snapshot và khả năng restore qua runbook |
| Add-on | CNI, CSI, CoreDNS, kube-proxy/Service dataplane, metrics-server, ingress, policy engine có tương thích? | Ghi lại phiên bản hiện tại, ma trận tương thích và thứ tự nâng do vendor yêu cầu |
| Node capacity | Khi tạm mất một node, còn CPU/memory requests, địa chỉ IP Pod và tài nguyên storage không? | Dự phòng capacity, kiểm tra autoscaler/quota và scheduling constraints |
| PDB/replica | `disruptionsAllowed` đủ để drain từng node? Có một replica hoặc quorum đặc biệt không? | Điều chỉnh số replica hợp lý và chờ Ready; phối hợp StatefulSet/quorum |
| Dữ liệu và network | Pod stateful có thể di chuyển volume không? NetworkPolicy/route/DNS hoạt động qua node mới không? | Kiểm thử CSI/PVC, topology/zone, dịch vụ mẫu và traffic thực |
| Công cụ GitOps/CI | Có controller tự ghi đè thay đổi hoặc hook sau nâng không? | Khóa phiên bản/chart đúng, tạm dừng quy trình xung đột nếu cần, lên lịch phối hợp |

### PDB không phải giấy bảo đảm không có downtime

`kubectl drain` thông thường dùng Eviction API và bị PDB giới hạn. Tuy nhiên, PDB **không thể ngăn** node chết, kubelet pressure eviction, Pod bị DELETE trực tiếp, sự cố CNI hoặc lỗi readiness. PDB cũng không tự tăng capacity để Pod thay thế được lịch. Trước mỗi đợt node, phải kiểm tra cả `disruptionsAllowed`, quy mô replica, phân bố Pod qua zone/node và khả năng scheduler đặt lại Pod.

Một workload có ba replica nhưng cả ba đang trên cùng một node không chịu được việc tắt node đó. Để giữ service, cần phối hợp replica, topology spread/anti-affinity, readiness, PDB và tài nguyên dự phòng. Workload dữ liệu cần thêm quorum/leader, replication và ràng buộc volume.

### Kiểm thử trước trên staging hoặc canary cluster

Tái hiện phiên bản, API và add-on gần giống production để thử: triển khai/rút Pod, DNS tới Service, lưu lượng xuyên node, mount/unmount PVC, Ingress, NetworkPolicy, HPA, webhook và đường CI/CD. Đo thời gian mỗi bước, số retry khi drain và khả năng khôi phục. Khi có điều kiện, thử **một node canary** hoặc node pool mới trước khi đưa toàn bộ nhóm worker sang phiên bản đích.

## 4. Phân biệt kubeadm, managed Kubernetes và công cụ hạ tầng

| Kiểu cụm | Ai chịu trách nhiệm nâng control plane? | Ai nâng worker node? | Phương án thường dùng |
| --- | --- | --- | --- |
| **Tự quản lý bằng kubeadm** | Đội vận hành cập nhật kubeadm và dùng `kubeadm upgrade apply`/`upgrade node` trên các control plane | Đội vận hành nâng kubeadm/kubelet/runtime theo node | Nâng lần lượt control plane, xác minh, drain từng worker rồi upgrade/un-cordon |
| **Managed control plane** (ví dụ EKS/GKE/AKS) | Nhà cung cấp vận hành thành phần control plane; người dùng thường chọn/ủy quyền phiên bản nâng | Managed node group/node pool hoặc đội vận hành nếu tự quản node | Dùng console/API/CLI provider, cập nhật add-on theo matrix, canary hoặc rolling node pool |
| **Cụm tạo bằng công cụ khác** (ví dụ Kubespray, distribution/operator chuyên biệt) | Công cụ có playbook/controller và quy trình backup/reconcile riêng | Theo pipeline của công cụ hoặc provider node | Làm theo runbook của đúng công cụ; tránh xen lệnh kubeadm thủ công nếu công cụ không quản lý theo cách đó |

**Không dùng cùng một tập lệnh cho mọi cụm.** Nếu control plane do nhà cung cấp quản lý, người vận hành thường không thể đăng nhập host để sửa `/etc/kubernetes/manifests` hay chạy kubeadm. Tự chỉnh kubelet/etcd bên dưới node pool managed cũng có thể khiến provider ghi đè hoặc mất trạng thái hỗ trợ.

Tương tự, việc nâng bằng `kubeadm` không tự nâng **image của workload, CNI operator, CSI driver, Ingress controller hoặc dịch vụ phụ trợ** bên ngoài phạm vi kubeadm. Hãy tách ownership từng hạng mục, đồng thời duy trì một lịch trình chung để kiểm chứng.

## 5. Quy trình tham khảo: kubeadm nâng control plane trước

Phần này áp dụng cho cụm **được tạo và vận hành bằng kubeadm**. Lệnh là **khung runbook**, không phải script copy-paste áp dụng trực tiếp cho production. Tên phiên bản mục tiêu, package manager, cách cài runtime và kiến trúc local/external etcd phải được xác nhận theo hệ điều hành/phiên bản cluster cụ thể.

### Giai đoạn A — Bảo vệ khả năng khôi phục

1. Xác minh phiên bản nguồn/đích, skew policy, công cụ kubeadm trên từng control plane node và yêu cầu package repository.
2. Kiểm tra API `/readyz`, controller/scheduler, logs và **etcd quorum**. Với external etcd, dùng runbook của cụm etcd riêng.
3. Sao lưu **snapshot etcd có thể phục hồi**, manifest static Pod, kubeadm configuration và dữ liệu PKI cần thiết vào kho kiểm soát truy cập. Thử restore theo quy trình, không xem việc tạo file snapshot là đủ.
4. Xác nhận certificate/CA chưa sắp hết hạn, disk còn đủ, NTP chính xác, đường quản trị node hoạt động cả khi API không truy cập được.
5. Đánh dấu tiêu chí dừng nếu API, etcd, add-on hoặc baseline ứng dụng đã lỗi trước khi nâng.

```bash
# Quan sát. Chạy lệnh kubeadm trên một control-plane node được quản lý bằng kubeadm.
sudo kubeadm version
sudo kubeadm upgrade plan

# Quan sát qua API nếu còn hoạt động.
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl -n kube-system get pods -o wide
```

`kubeadm upgrade plan` cho biết khả năng nâng cấp và phiên bản đích được hỗ trợ theo trạng thái/phiên bản kubeadm tại thời điểm chạy. Trước khi nâng, **nâng binary kubeadm theo hướng dẫn package manager** đến phiên bản được dùng cho chặng nâng cấp. Không chỉ chạy `kubeadm upgrade apply` với binary cũ rồi mong nó tự tải/cài phiên bản kubelet hoặc container runtime.

### Giai đoạn B — Node control plane đầu tiên

Với một minor mục tiêu đã xác minh (ký hiệu `v1.X.Y`), quy trình khái quát:

```bash
# PSEUDOCODE: v1.X.Y là phiên bản mục tiêu đã được phê duyệt.
# Bước trước đó: cài đúng phiên bản kubeadm trên control-plane node này.
sudo kubeadm upgrade plan
sudo kubeadm upgrade apply v1.X.Y

# Sau khi kubeadm hoàn tất và đã xử lý phần package kubelet theo runbook,
# reload cấu hình service rồi restart kubelet nếu được quy trình yêu cầu.
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

`kubeadm upgrade apply` trên control plane đầu tiên cập nhật cấu hình/các thành phần được kubeadm quản lý và các static Pod cần thiết. Nó có thể gây gián đoạn API tạm thời; trên cluster một control plane, cần **cửa sổ bảo trì**. Việc cập nhật package `kubelet`/`kubectl` dùng công cụ quản lý gói của hệ điều hành, pin phiên bản được hỗ trợ và áp dụng đúng thời điểm theo tài liệu kubeadm; ví dụ không tự động thực hiện phần cài package trong các lệnh trên.

**Lưu ý cụm HA:** phải kiểm tra sức khỏe backend API và quorum etcd sau node đầu tiên, tránh nâng tất cả control plane cùng lúc. Nếu chỉ một API server sau load balancer trả Ready thì chưa chứng minh từng backend đã đạt; kiểm tra riêng node bị tác động theo kênh health và network thực tế. Với stacked etcd, điều này đặc biệt quan trọng vì mất quá nhiều member cùng lúc sẽ mất quorum.

### Giai đoạn C — Các control plane node còn lại trong cụm HA

Trên mỗi control plane node tiếp theo, cập nhật **kubeadm binary** tương ứng rồi thực hiện nhánh nâng dành cho node tham gia (thông thường `kubeadm upgrade node`), tiếp tục nâng kubelet/kubectl theo runbook và khởi động lại kubelet có kiểm soát.

```bash
# Chỉ trên control-plane node bổ sung, sau khi node trước đã khỏe.
# Phiên bản kubeadm phải được cài đúng theo chặng nâng.
sudo kubeadm upgrade node

# Sau khi cập nhật kubelet bằng package manager:
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

`kubeadm upgrade node` dùng để cập nhật cấu hình node tương ứng; không thay cho `kubeadm upgrade apply` của node control plane đầu tiên. Thứ tự API server, controller/scheduler và etcd được điều phối bằng cơ chế kubeadm/tài liệu phiên bản hiện tại. Nếu quản lý workload ứng dụng trên control plane node, cần xử lý drain/PDB riêng để giảm gián đoạn của chúng; static Pod control plane **không** di chuyển theo drain như workload Deployment thông thường.

### Giai đoạn D — Kiểm chứng control plane trước khi chạm vào worker

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl -n kube-system get pods -o wide
kubectl get apiservices
kubectl get events -A --sort-by=.lastTimestamp
```

Đối chiếu logs `kube-apiserver`, controller manager, scheduler và etcd từ kênh quản trị; kiểm tra các thành viên etcd/leader và thời gian phản hồi. Thử một thao tác read/write **an toàn trong namespace test** nếu được phép để xác nhận API và vòng reconcile. Chỉ tiến tới worker sau khi chứng minh control plane đã hoạt động trên phiên bản đích và các phụ thuộc quan trọng còn tương thích.

## 6. Nâng từng worker node hoặc nhóm node

Khi control plane đã khỏe, cập nhật worker theo **từng node hoặc một nhóm nhỏ**. Mức song song phụ thuộc PDB, capacity dự phòng, sự phân bố replica và điều kiện SLO; không có một giá trị mặc định an toàn cho mọi workload.

### Quy trình một node worker tự quản lý

Giả sử node tên `worker-2`:

```bash
NODE=worker-2

# Preflight tại máy vận hành có kubectl.
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A

# Chỉ thực hiện sau khi duyệt ảnh hưởng và còn capacity thay thế.
kubectl drain "$NODE" --ignore-daemonsets --timeout=15m

# Các bước tiếp theo chạy TRÊN worker node sau khi đã cập nhật package kubeadm.
# kubeadm upgrade node
# Cập nhật kubelet và kubectl bằng package manager, không vượt version skew.
# systemctl daemon-reload && systemctl restart kubelet

# Sau nâng node: kiểm tra kubelet/Pod và trả node vào scheduling khi đã khỏe.
kubectl get node "$NODE" -o wide
kubectl uncordon "$NODE"
kubectl get node "$NODE" -o wide
```

Những dòng bắt đầu bằng `#` là bước mô tả, **không tự chạy** khi copy code block. Trên worker node sau khi cập nhật kubeadm bằng package manager theo hướng dẫn đích, lệnh điều chỉnh cấu hình thường là:

```bash
sudo kubeadm upgrade node

# Sau khi cài kubelet đúng phiên bản:
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

Không `uncordon` theo giờ cố định: phải xác nhận node có điều kiện `Ready`, kubelet/runtime/CNI hoạt động bình thường, không có Pod lỗi do container runtime hoặc network, và dữ liệu ứng dụng đã phục hồi. Sau đó mới xét node tiếp theo. Trạng thái `Ready` của node **không bảo đảm** request tới Service thành công; hãy đo cả Pod readiness, EndpointSlice và SLO của workload.

### Vì sao drain có thể kẹt?

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `Cannot evict pod as it would violate the pod's disruption budget` | PDB `disruptionsAllowed=0`, Pod khác đang NotReady hoặc eviction khác chưa xong | Đọc PDB, Pod Ready, chờ controller phục hồi; không mặc định bỏ PDB |
| Pod mới `Pending` | Không đủ CPU/memory requests, giới hạn taint/affinity/topology, PVC không gắn được | Bổ sung capacity hoặc sửa constraints có căn cứ, chờ scheduler |
| Pod dùng `emptyDir` | `drain` tránh xóa dữ liệu cục bộ nếu chưa được cho phép | Phân loại dữ liệu, chỉ cân nhắc `--delete-emptydir-data` khi có thể mất |
| Pod không có controller | Evict có thể khiến Pod mất vĩnh viễn | Xác định owner/runbook, không lạm dụng `--force` |
| DaemonSet còn ở node | DaemonSet không được drain xóa như Pod thông thường | Hiểu đặc thù DaemonSet, dùng `--ignore-daemonsets` khi phù hợp |
| Pod `Terminating` rất lâu | PreStop/grace period, node/kubelet, volume detach, finalizer | Điều tra vòng đời shutdown và storage trước khi force-delete |

`--force` của `kubectl drain` **không** có nghĩa bỏ qua PDB; `--disable-eviction` mới khiến drain dùng DELETE Pod và **không kiểm tra PDB**. Các cờ có thể làm node “trống” nhanh nhưng gây downtime hoặc mất dữ liệu, vì vậy không dùng để vượt rào cản bảo vệ mà chưa phân tích nguyên nhân.

### Nâng theo nhóm node và canary

Nếu có nhiều nhóm node: chọn nhóm nhỏ có workload ít rủi ro làm **canary**, nâng từng node hoặc với độ song song đã đánh giá, kiểm tra SLO, rồi mới tăng phạm vi. Với StatefulSet có quorum, cơ sở dữ liệu hoặc PVC gắn cố định zone, chọn thứ tự node dựa trên phân bố replica, vai trò leader và trạng thái replication, không chỉ theo node name.

Có thể áp dụng **nhóm node mới (blue/green)** thay cho in-place upgrade: tạo pool chạy phiên bản đích đã được hỗ trợ, kiểm tra CNI/CSI và capacity, cordon/drain nhóm cũ từ từ, rồi loại nhóm cũ sau khi mọi Pod và dữ liệu an toàn. Blue/green giúp quay lại **cấu hình node cũ** nếu pool mới hỏng, nhưng không đảo ngược phiên bản control plane đã nâng.

## 7. Managed Kubernetes: tuân thủ công cụ và thứ tự của nhà cung cấp

Ở managed Kubernetes, nhà cung cấp sở hữu ít nhất một phần control plane. Họ có thể tự động triển khai các thành phần API, áp đặt cửa sổ nâng, phiên bản mục tiêu, lịch bảo trì và chính sách skew, đồng thời cung cấp giao diện nâng node pool. Vì vậy **không chạy `kubeadm upgrade apply` trên managed control plane**.

| Nền tảng | Điều cần quản lý khi nâng | Điểm cần lưu ý |
| --- | --- | --- |
| **Amazon EKS** | Nâng phiên bản cluster/control plane bằng API/console/CLI EKS; sau đó kiểm tra Amazon EKS add-ons và nâng managed node group hoặc self-managed node | Add-on VPC CNI, CoreDNS, kube-proxy và driver CSI có vòng đời/compatibility riêng; managed node group có quy trình rollout cấu hình và giới hạn update |
| **Google Kubernetes Engine (GKE)** | Chọn release channel/phiên bản, theo dõi control plane và node pool theo mô hình Standard/Autopilot; chọn chiến lược nâng node pool được hỗ trợ | Auto-upgrade, surge hoặc blue/green, maintenance windows/exclusions và tính tương thích của add-on có thể do GKE điều phối |
| **Azure Kubernetes Service (AKS)** | Nâng Kubernetes control plane/cluster theo CLI/API/portal AKS; nâng từng node pool và thành phần liên quan theo lộ trình hỗ trợ | Node image upgrade, maintenance configuration, max surge, Azure CNI/CSI và khả năng nâng pool độc lập cần kiểm tra theo SKU/cấu hình |

Đây là **sơ đồ trách nhiệm**, không khẳng định provider luôn nâng control plane/worker ngay khi một nút bấm được chọn. Có nơi control plane tự động nâng trước theo lịch, có nơi người dùng chủ động chạy lệnh cluster upgrade, có nơi node pool được nâng bằng luồng riêng. Các lệnh và tính năng có thể thay đổi theo bản dịch vụ. Hãy đọc tài liệu của **đúng provider, kiểu cụm, release channel và phiên bản đích** trong ngày thao tác.

### Quy trình tổng quát cho managed node group/node pool

1. Xác minh control plane đã được provider nâng thành công và không còn lỗi health, skew hoặc API removed.
2. Kiểm tra phiên bản add-on/driver **được provider chứng nhận**, nâng trước hoặc sau theo thứ tự vendor yêu cầu, xác minh DNS/Service/CSI.
3. Chuẩn bị node pool canary hoặc surge capacity; xác định quota, IP address capacity, zone, image OS/runtime và policy Pod disruption.
4. Nâng node pool với mức song song phù hợp PDB/SLO hoặc tạo pool mới và di chuyển dần; theo dõi progress của operation ở API/console provider.
5. Đọc trạng thái `kubectl get nodes`, Pod, PDB và các phép thử ứng dụng; chỉ bắt đầu pool tiếp theo khi pool hiện tại đạt điều kiện nghiệm thu.
6. Sau cùng, rà soát tự động nâng cấp, lịch maintenance và thời điểm phiên bản cũ hết hỗ trợ để tránh một thay đổi bất ngờ ngoài cửa sổ kiểm soát.

Không sửa trực tiếp agent hoặc package kubelet trên node được quản lý nếu nhà cung cấp yêu cầu thay node image/pool; việc sửa in-place có thể bị tự động thay thế và làm lệch trạng thái quản lý mong muốn.

## 8. Quy tắc về add-on, CRD và API compatibility

Nhiều sự cố nâng cấp xuất hiện **không phải** ở API server mà ở add-on hoặc ứng dụng phụ thuộc API cũ:

| Loại tương thích | Ví dụ vấn đề | Cách xác minh |
| --- | --- | --- |
| API deprecated/removed | Manifest còn `policy/v1beta1` PDB hoặc API khác đã bị loại trong phiên bản đích | Inventory GVK, cập nhật manifest/Helm/operator, kiểm tra deprecation guide và API request metrics |
| CRD conversion webhook | API server không thể chuyển version object hoặc webhook service lỗi | Đọc `kubectl get crd -o yaml`, APIService/webhook health và thử truy cập custom resources |
| Admission webhook | Pod create bị từ chối hoặc timeout trong lúc nâng | Xem Mutating/ValidatingWebhookConfiguration, service endpoint, TLS CA bundle và log webhook |
| CNI/network policy | Pod mới tạo nhưng không có mạng, cross-node traffic timeout | Kiểm tra agent CNI Ready, Pod-to-Pod, ClusterIP, DNS và policy thực tế |
| CoreDNS | Pod Ready nhưng tên Service không phân giải được | Truy vấn DNS từ Pod kiểm thử, kiểm tra CoreDNS deployment và log |
| CSI/storage | PVC vẫn Bound nhưng Pod mới không mount được volume | Kiểm tra CSI DaemonSet/controller, volume attachment, topology và event |
| Metrics/HPA/monitoring | HPA báo không có metric, alert/telemetry mất dữ liệu | Kiểm tra `kubectl get hpa -A`, APIService metrics và dashboard |

Đừng đổi một YAML sang API version mới bằng tìm-thay văn bản khi **schema hoặc semantic** đã đổi. Ví dụ, một số field từng hợp lệ ở bản cũ có thể bị bỏ hoặc thay hành vi. Dùng server-side dry-run **trên cluster có API tương thích với đích** và test ở staging để xác minh:

```bash
# Chỉ thực hiện với manifest thuộc repo/kế hoạch triển khai được kiểm soát.
kubectl apply --dry-run=server -f app-manifests/
kubectl diff -f app-manifests/
```

`--dry-run=server` trên cluster **hiện tại** không bảo đảm manifest sẽ được phiên bản **đích** chấp nhận. `kubectl diff` có thể trả exit code `1` khi có khác biệt; đây không nhất thiết là lỗi. Với hệ thống có GitOps, cập nhật nguồn cấu hình chuẩn và tránh thao tác tay bị controller đảo ngược.

## 9. Khi nào dừng nâng cấp và xử lý sự cố?

Không nên tiếp tục đưa thêm node sang phiên bản mới khi một điểm kiểm tra đã thất bại. Việc dừng sớm giúp giới hạn phạm vi ảnh hưởng và giữ nhiều node/phiên bản còn khỏe để phục hồi.

| Triệu chứng sau chặng nâng | Tầng cần khoanh vùng | Điều tra ban đầu |
| --- | --- | --- |
| API `/readyz` lỗi, không truy cập kubectl | API server, etcd, certificate, LB hoặc network control plane | Dùng kênh quản trị node/provider, đọc log control plane và etcd health; kiểm tra quorum trước thay đổi khác |
| Một control plane HA node lỗi còn node khác khỏe | Thành phần static Pod tại node, etcd member, cert hoặc load balancer health | Dừng nâng node tiếp, kiểm tra riêng backend hỏng và skew giữa các control plane |
| Node mới `NotReady` | Kubelet, container runtime, CNI, certificate, config | `kubectl describe node`, Pod agent, log kubelet/runtime qua kênh quản trị |
| Pod mới `Pending` | Capacity, taint/affinity, topology, PVC, quota | `kubectl describe pod`, events, allocatable/requests và CSI |
| Pod `Running` nhưng Service lỗi | CoreDNS, CNI, kube-proxy/eBPF, EndpointSlice, readiness hoặc app | Truy vấn DNS/Service/PodIP và đọc log theo đúng đường đi |
| `kubectl drain` chờ PDB | Budget, Pod khác NotReady, replica/quorum | `kubectl get pdb -A`, `describe pdb`, readiness, scheduler và capacity |
| API thao tác với CRD/webhook thất bại | API bị removed, conversion/admission webhook chưa tương thích | Xem APIService, webhook configuration, CRD và version hỗ trợ |
| StatefulSet không phục hồi | CSI, PV topology, attach/detach, startup/quorum | Đọc PVC/PV/VolumeAttachment, event Pod, trạng thái database |
| HPA/metrics ngừng cập nhật | Metrics API hoặc collector phụ thuộc phiên bản | Kiểm tra metrics-server/APIService và pipeline giám sát |

Một bộ lệnh read-only nên chạy lại tại từng cổng kiểm tra:

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get deployments,statefulsets -A
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu một nhóm node nâng lỗi, chỉ chuyển sang nhóm khác khi có bằng chứng sửa được nguyên nhân và các chỉ số SLO đã phục hồi. Không sử dụng `kubectl delete pod --force --grace-period=0` hoặc `drain --disable-eviction` như biện pháp mặc định để tăng tốc: chúng có thể bỏ qua thời gian shutdown và ngân sách PDB, gây tác động tới dữ liệu hoặc tính khả dụng.

## 10. Rollback, recovery và giới hạn của việc hạ phiên bản

**Nâng cấp Kubernetes không có nghĩa luôn có đường downgrade trực tiếp an toàn.** Đặc biệt, sau khi control plane hoặc etcd đã thay đổi phiên bản, việc cài lại binary cũ lên cùng cluster có thể không được hỗ trợ do thay đổi schema, dữ liệu, feature gate và version skew. Phương án phục hồi cần được thiết kế **trước khi nâng**, không đợi tới khi lỗi mới tìm cách hạ phiên bản.

| Hạng mục bị lỗi | Phương án phục hồi cần chuẩn bị | Giới hạn cần nhớ |
| --- | --- | --- |
| Workload/manifest | Rollback bản ứng dụng/Helm/GitOps đã thử tương thích | API cũ đã bị loại trên phiên bản mới có thể ngăn apply manifest rollback cũ |
| Node pool managed hoặc blue/green | Giữ pool cũ đủ thời gian để chuyển Pod trở lại nếu còn hợp lệ về skew, xử lý pool mới riêng | Node cũ không thể giữ mãi nếu provider không còn hỗ trợ; không hạ control plane |
| Worker in-place | Dừng rollout, sửa kubelet/CRI/CNI theo runbook vendor hoặc thay node bằng image đã biết hoạt động | Downgrade trực tiếp kubelet/node image cần kiểm tra chính sách hỗ trợ của provider |
| kubeadm control plane | Phục hồi từ backup và quy trình cluster recovery của phiên bản liên quan | Không giả định `kubeadm upgrade` có lệnh undo; restore etcd/PKI có thể ảnh hưởng dữ liệu cập nhật sau snapshot |
| etcd/quorum | Snapshot/backup, runbook khôi phục thành viên/quorum đã diễn tập | Restore có thể mất các thay đổi sau snapshot; thao tác sai có thể làm hỏng quorum |

**Backup chưa đủ nếu chưa thử restore.** Cần có RPO/RTO, người chịu trách nhiệm, quyền truy cập node/cluster/provider, nơi lưu bản snapshot và cách khôi phục certificate/secret/trust. Nếu là managed control plane, phương án recovery của nhà cung cấp có thể không cho rollback minor; phải xem giới hạn rõ ràng trước khi nâng.

Trong incident, giữ bằng chứng về phiên bản mỗi thành phần và thời điểm thay đổi. Dừng pipeline tự động nâng hoặc GitOps thay đổi tiếp khi cần, nhưng thực hiện theo quyền và quy trình vận hành được cho phép, tránh tạo hai nguồn quản lý cấu hình mâu thuẫn.

## 11. Tình huống thực hành theo hai loại cụm

### Tình huống A — kubeadm với ba control plane và sáu worker

**Bối cảnh:** Cụm HA có ba node control plane sử dụng stacked etcd, sáu worker chạy ứng dụng web và database. Mục tiêu nâng từ minor `N` lên `N+1`. Workload web có nhiều replica và PDB; database có quorum, PVC theo zone.

**Kế hoạch:**

1. Inventory API deprecated, version skew, add-on compatibility; backup etcd và kiểm tra restore. Kiểm tra từng member etcd/quorum, certificate và baseline ứng dụng.
2. Cập nhật kubeadm của **control plane đầu tiên**, `upgrade apply` phiên bản đích, cập nhật kubelet theo runbook; theo dõi API, etcd và controller.
3. Nâng hai control plane còn lại **từng node** bằng `kubeadm upgrade node` và package kubelet; sau mỗi node xác nhận quorum cùng health endpoint.
4. Nâng CoreDNS/CNI/CSI và thành phần khác theo ma trận tương thích đã kiểm chứng; thử DNS, Service và PVC.
5. Chọn worker canary, `drain`, nâng kubeadm/kubelet/CRI theo hướng dẫn, kiểm tra Node Ready và workload, `uncordon`. Lặp với các worker khác theo nhóm nhỏ.
6. Trước khi drain node chứa database, kiểm tra leader/quorum và PVC/CSI, bảo đảm Pod đã di chuyển sẵn sàng và dữ liệu đồng bộ trước node kế tiếp.

**Nếu PDB chặn:** Đọc `disruptionsAllowed` và tìm Pod không Ready hoặc replica chưa đủ; tăng capacity/khôi phục readiness thay vì dùng DELETE bỏ qua PDB. **Nếu etcd mất quorum:** dừng nâng tất cả node và thực hiện phương án recovery của etcd trước; không restart đồng loạt các thành viên.

### Tình huống B — Managed cluster với ba node pool

**Bối cảnh:** Một cluster managed có node pool `web`, `batch` và `stateful`, mỗi pool có image/runtime và policy Pod riêng. Nhà cung cấp đã cho phép nâng control plane đến minor đích nhưng node pool vẫn ở phiên bản cũ được hỗ trợ tạm thời.

**Kế hoạch:** Kiểm tra operation control plane thành công, nâng add-on theo danh sách vendor, tạo canary pool phiên bản đích. Di chuyển workload web có nhiều replica trước, đo error rate/latency. Tiếp đến nâng pool batch theo job checkpoint và quãng thời gian xử lý; cuối cùng nâng pool stateful theo replication/PVC/quorum và cửa sổ bảo trì thích hợp. Chỉ loại node pool cũ khi ứng dụng, lưu trữ, policy mạng và autoscaling đã được kiểm chứng.

**Nếu CNI phiên bản mới lỗi trên canary:** Dừng cập nhật các pool còn lại, kiểm tra tài liệu hỗ trợ provider/CNI và khôi phục hoặc thay canary pool; chưa có căn cứ để nâng toàn cluster. Việc quay lại node pool cũ không đồng nghĩa control plane có thể hạ về phiên bản trước.

### Tình huống C — Server lên phiên bản mới nhưng ứng dụng không tạo Pod

**Bối cảnh:** Control plane sau nâng vẫn Ready, nhưng pipeline apply manifest lỗi `no matches for kind ... in version ...`, một webhook cũng trả `Failed calling webhook`.

**Phân tích:** API có thể đã bị loại, controller/Helm chart chưa tương thích hoặc webhook conversion/admission không hoạt động. Những lỗi này có thể ngăn tạo Pod mà `kubectl get nodes` vẫn hoàn toàn xanh.

**Hướng xử lý:** Dừng mở rộng nâng node, đối chiếu API deprecation guide của phiên bản đích, cập nhật manifest/controller/webhook trong nguồn quản lý, kiểm tra CA/endpoint webhook và dry-run trên staging/cluster đích. Chỉ tiếp tục khi luồng deploy và reconcile được xác nhận.

## 12. Checklist nghiệm thu sau khi nâng toàn cụm

Một đợt nâng được coi là hoàn tất khi **cả control plane, node, add-on và ứng dụng** đạt các điều kiện đã định:

1. Phiên bản control plane và tất cả node pool/node nằm trong version skew được hỗ trợ; không còn node `NotReady` hoặc `SchedulingDisabled` ngoài chủ ý.
2. API `/readyz`, HA API server backends, scheduler/controller manager và etcd đều khỏe; không có lỗi certificate, API removed hoặc quorum.
3. CNI/Service dataplane, CoreDNS, CSI, metrics, ingress, admission webhook, operator và CRD đều theo ma trận tương thích đã chọn và hoạt động trong phép thử thực tế.
4. Deployment/StatefulSet đạt số Pod Ready/Available, PDB phục hồi, HPA/scaling và scheduler tiếp tục điều phối bình thường.
5. Lưu lượng Pod-to-Pod, cross-node, Service DNS, NetworkPolicy, ingress/egress và PVC mount/read/write hoạt động phù hợp.
6. Error rate, latency, throughput, business transactions và metrics giám sát tương đương hoặc tốt hơn baseline trước nâng trong khoảng quan sát đủ ý nghĩa.
7. Đã kiểm thử lại luồng CI/CD, Helm/GitOps, backup, log/audit, quyền RBAC và các tác vụ vận hành thường gặp.
8. Ghi nhận phiên bản cuối cùng, thời gian từng chặng, rollback/recovery plan đã cập nhật, kết quả kiểm thử và các thay đổi còn tồn đọng trong runbook.

### Những lỗi tư duy thường gặp

- **“Node mới nâng trước cũng được vì kubelet sẽ tương thích.”** Quy tắc skew không cho kubelet mới hơn API server theo đường nâng thông thường; kiểm tra trước khi đổi bất kỳ node nào.
- **“`kubeadm upgrade apply` sẽ nâng mọi thứ.”** Nó không cài package kubelet trên worker, không thay thế quản lý CNI/CSI/Ingress hay provider-specific add-on.
- **“Control plane khỏe nghĩa là nâng xong.”** Workload có thể lỗi DNS, webhook, storage hoặc API removed dù server `/readyz` trả thành công.
- **“Có PDB thì drain mọi node song song vẫn an toàn.”** PDB là ngân sách giới hạn; draining đồng loạt có thể bị chặn hoặc giảm availability nếu Pod khác hỏng.
- **“Mỗi đợt nâng phải nâng hết node cùng lúc.”** Nâng theo canary/từng pool giúp giới hạn sự cố và bảo toàn node còn khỏe.
- **“Nếu lỗi chỉ cần downgrade kube-apiserver.”** Downgrade control plane/etcd có thể không được hỗ trợ; cần phương án phục hồi, snapshot và backup đã diễn tập.
- **“Managed cluster phải dùng lệnh kubeadm.”** Nhà cung cấp kiểm soát control plane; dùng quy trình API/CLI/console và tài liệu của dịch vụ.

### Câu hỏi tự kiểm tra

1. Vì sao trình tự nâng thông thường là control plane trước rồi worker node, và version skew ảnh hưởng ra sao?
2. Ngoài phiên bản Kubernetes, cần kiểm kê những add-on hoặc API nào trước khi bắt đầu?
3. Trong kubeadm HA, vai trò khác nhau của `kubeadm upgrade apply` và `kubeadm upgrade node` là gì?
4. Khi `kubectl drain` bị PDB chặn trong lúc nâng worker, cần tìm bằng chứng gì và hành động nào nên tránh?
5. Managed node pool và worker tự quản lý khác nhau thế nào về công cụ nâng và phương án rollback?
6. Tại sao một node pool mới chạy phiên bản đích có thể `Ready` nhưng ứng dụng vẫn lỗi sau nâng?
7. Vì sao không thể giả định hạ phiên bản control plane hoặc etcd là phương án rollback mặc định?
8. Những tiêu chí nghiệm thu nào chứng minh cluster đã được nâng thành công từ góc nhìn người dùng?

### Tài liệu tham khảo chính thức

- [Kubernetes — Upgrading kubeadm clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/): thứ tự và thao tác nâng control plane/worker do kubeadm quản lý.
- [Kubernetes — Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/): giới hạn tương thích giữa các thành phần theo từng phiên bản.
- [Kubernetes — Upgrade a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/): nguyên tắc nâng cluster và công cụ khác nhau.
- [Kubernetes — API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/): API đã bị thay hoặc loại qua các minor.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, Eviction API, PDB và lưu ý di chuyển Pod.
- [Amazon EKS — Update a cluster](https://docs.aws.amazon.com/eks/latest/userguide/update-cluster.html): quy trình control plane và yêu cầu nâng thành phần EKS.
- [Google Kubernetes Engine — Upgrading a cluster](https://cloud.google.com/kubernetes-engine/docs/how-to/upgrading-a-cluster): release channel, control plane và node pools.
- [Azure Kubernetes Service — Upgrade an AKS cluster](https://learn.microsoft.com/en-us/azure/aks/upgrade-aks-cluster): control plane và node pool upgrade theo AKS.
