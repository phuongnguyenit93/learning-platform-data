# Xóa cụm thực hành và kiểm tra tài nguyên hạ tầng còn sót

> **Chương:** Thiết lập cụm — **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`.
>
> Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling theo nguyên tắc **trạng thái mong muốn**. Tuy nhiên, khi không còn cần cluster thực hành, xóa các Pod hoặc xóa đối tượng cluster **không đồng nghĩa** toàn bộ hạ tầng liên quan đã biến mất. Bài học này hướng dẫn kết thúc vòng đời cluster một cách có kiểm soát, bảo vệ dữ liệu cần giữ và kiểm tra tài nguyên có thể tiếp tục phát sinh chi phí.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **xóa ứng dụng**, **xóa namespace**, **xóa cluster** và **thu hồi tài nguyên hạ tầng**.
- Lập danh sách tài nguyên mà một cluster thực hành có thể tạo ra: node/VM, disk, load balancer, IP công cộng, NAT, DNS, snapshot, log, secret, registry và tài nguyên mạng.
- Xác định đúng cluster, context, tài khoản, project, subscription, region và công cụ đã cấp phát cluster trước khi thao tác.
- Giải thích vì sao nên để **controller còn hoạt động** khi thu hồi các Service/PVC có tài nguyên bên ngoài và vì sao cần chú ý `finalizers` cùng `reclaimPolicy`.
- Thực hiện quy trình teardown phù hợp cho **kind, minikube, k3d, kubeadm, EKS, GKE, AKS** hoặc cluster do **IaC** quản lý.
- Kiểm chứng bằng **danh sách tài nguyên trước/sau**, bằng chứng nhà cung cấp và hóa đơn; phân biệt resource thực sự được xóa với resource chỉ không còn nhìn thấy qua `kubectl`.
- Nhận diện dấu hiệu dọn chưa sạch, khắc phục an toàn và tránh xóa nhầm hạ tầng đang dùng chung.

## 1. Tại sao dọn cluster là một phần của vận hành Kubernetes?

Trong một buổi thực hành, bạn có thể tạo một cluster, triển khai Deployment ba replica, Service kiểu LoadBalancer, database có PVC, Ingress và dashboard quan sát. Khi kết thúc, nếu chỉ xóa Deployment:

- **Service** có thể vẫn yêu cầu load balancer hoặc địa chỉ IP công cộng.
- **PVC/PV và volume vật lý** có thể vẫn còn dữ liệu và phát sinh phí.
- **Node VM, node group và control plane** có thể tiếp tục hoạt động.
- **NAT Gateway, network interface, static IP, DNS, log storage, snapshot** có thể vẫn tồn tại ngoài Kubernetes.
- Một **controller bên ngoài** hoặc hệ thống IaC/GitOps có thể tạo lại resource vừa bị xóa vì trạng thái mong muốn chưa được cập nhật.

Một số cluster local chạy trong container/VM không bị tính phí cloud nhưng vẫn chiếm CPU, RAM, disk, Docker network, image cache hoặc VM disk của máy phát triển. Trong cloud, chi phí có thể đến từ **từng tài nguyên liên quan**, không chỉ từ đối tượng "cluster" trong giao diện quản lý.

**Mục tiêu của teardown an toàn:** chỉ xóa **những gì thực sự thuộc buổi thực hành**, hoàn tất vòng đời resource, kiểm chứng kết quả và giữ lại các bằng chứng/backup đã được chỉ định.

### 1.1. Bốn mức "xóa" khác nhau

| Hành động | Phạm vi | Ví dụ | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| Xóa một workload | Một hoặc vài đối tượng trong cluster | `kubectl delete deployment demo-api` | Service, PVC, node, cluster vẫn có thể còn |
| Xóa namespace | Các đối tượng namespaced bên trong namespace | `kubectl delete namespace lab-demo` | Cluster-scoped resources, node, cloud disks/IP và resource bên ngoài có thể còn |
| Xóa cluster | Control plane/node theo cơ chế công cụ cấp phát | `kind delete cluster ...` hoặc thao tác từ cloud/IaC | Network, disk, load balancer, snapshot, DNS, log hoặc resource tạo riêng có thể còn |
| Thu hồi hạ tầng liên quan | Tài nguyên được cấp phát ngoài API Kubernetes | Cloud LB, volume, NAT, external IP, VM, VPC/VNet, DNS | Phải xác minh **quyền sở hữu**; không được xóa hạ tầng dùng chung |

**Không dùng `kubectl delete all --all -A` như cách "xóa sạch cluster".** `all` không bao gồm mọi resource type (PVC, Secret, CRD...), và `-A` có thể tác động đến workload hệ thống hoặc namespace của người khác. Đây cũng không phải cơ chế thu hồi tất cả tài nguyên cloud.

### 1.2. Sơ đồ trách nhiệm

~~~mermaid
flowchart TB
    A["Người học tạo cluster thực hành"] --> K["Kubernetes API: Deployment, Service, PVC, Ingress"]
    A --> I["Công cụ cấp phát: kind / minikube / cloud / IaC"]
    K --> C["Controllers & CSI & cloud integration"]
    C --> R["LB, volume, IP, DNS, network resources"]
    I --> N["Control plane, node VM/containers, VPC/VNet"]
    D["Teardown có kiểm soát"] --> K
    D --> I
    D --> V["Kiểm tra R và N không còn tài nguyên mồ côi"]
~~~

Một tài nguyên cloud có thể được quản lý bởi Kubernetes controller, do Terraform cấp phát, do người dùng tạo thủ công hoặc là resource dùng chung. **Quyền sở hữu** quyết định phương án xóa, không phải việc tên tài nguyên trông giống tên cluster.

## 2. Nguyên tắc: nhận diện phạm vi trước khi xóa

Xóa cluster là thay đổi có thể **khó hoặc không thể đảo ngược**. Đừng chạy lệnh xóa chỉ dựa trên terminal đang mở hoặc context mặc định.

### 2.1. Sáu thông tin cần xác định

1. **Tên và ID cluster:** tên hiển thị có thể trùng giữa môi trường hoặc region; với cloud cần thêm định danh chính xác.
2. **Kubernetes context và API endpoint:** `kubectl` hiện trỏ tới đâu? Có thể context cũ vẫn tồn tại sau khi cluster trước đã bị xóa.
3. **Phạm vi cloud:** account/project/subscription, resource group, region/zone và quyền truy cập thực tế.
4. **Công cụ tạo cluster:** kind, minikube, k3d, kubeadm, cloud console/CLI, eksctl, Terraform, Pulumi, Helm hoặc công cụ tự động nội bộ.
5. **Tài nguyên sở hữu riêng hay dùng chung:** VPC/VNet, subnet, DNS zone, registry, object storage, IAM identity và logging có thể phục vụ nhiều hệ thống.
6. **Dữ liệu cần giữ:** volume database, backup, snapshot, báo cáo, log, manifest, trạng thái IaC và thông tin cần cho đối soát.

**Ví dụ tình huống:** Bạn đặt tên `demo` cho cluster kind trên laptop và cũng có cluster `demo` trên cloud. Lệnh `kubectl delete namespace demo` sẽ tác động lên **context đang chọn**, không phải "cluster demo" mà bạn đang tưởng tượng. Các công cụ cloud lại yêu cầu **account + region/project**, có phạm vi độc lập với kubeconfig.

### 2.2. Kiểm tra chỉ đọc trước khi thao tác

~~~bash
# Xem context và cluster của kubectl đang được chọn.
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

# Ví dụ: dùng CONTEXT đã kiểm chứng thay vì phụ thuộc context mặc định.
CTX="kind-lab-k8s"  # THAY bằng context đúng của cluster thực hành
kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" get namespaces

# Tài nguyên cấp cluster và namespaced.
kubectl --context "$CTX" get deploy,statefulset,daemonset,job,cronjob,pod -A
kubectl --context "$CTX" get svc,ingress -A -o wide
kubectl --context "$CTX" get pvc -A
kubectl --context "$CTX" get pv
kubectl --context "$CTX" get storageclass
~~~

Đây là lệnh **quan sát**. Không nhất thiết mọi loại API đều được cài trên mọi cluster; nếu một loại resource không có hoặc CLI báo `the server doesn't have a resource type`, hãy kiểm tra API hiện có. Khi xem output, cần lưu ý namespace hệ thống như `kube-system` cũng thuộc cluster và không mặc nhiên là tài nguyên của bài lab.

Đối với cloud, hãy xác nhận riêng **người dùng/account đăng nhập**, project/subscription, region/zone và cluster ID qua công cụ nhà cung cấp. **Tên context không phải bằng chứng duy nhất** để kết luận đang ở đúng môi trường.

### 2.3. Rào chắn trước lệnh xóa

Một mẫu kiểm tra đơn giản khi viết script Bash:

~~~bash
# Các giá trị mẫu, phải được thay bằng giá trị đã xác minh thực tế.
EXPECTED_CONTEXT="kind-lab-k8s"
CTX="$(kubectl config current-context)"

if [ "$CTX" != "$EXPECTED_CONTEXT" ]; then
  echo "STOP: Sai Kubernetes context. Hien tai: $CTX" >&2
  exit 1
fi

kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" get nodes -o wide

# Các lệnh destructive chỉ được đưa vào runbook sau khi
# xác minh thêm định danh cluster, môi trường và quyền sở hữu.
~~~

Đoạn kiểm tra này **chỉ là một lớp bảo vệ**. Nó không kiểm tra cloud account, tên cluster thật, thời gian tồn tại của context hoặc việc hạ tầng đang được người khác sử dụng.

## 3. Lập danh sách tài nguyên trước teardown

Trước khi xóa, hãy ghi lại **baseline**. Không cần xuất mọi Secret hoặc toàn bộ dữ liệu nhạy cảm ra file log. Tập trung vào ID, loại, namespace, nhãn, chủ sở hữu và trạng thái của resource.

### 3.1. Bảng kiểm kê tối thiểu

| Nhóm | Tài nguyên thường gặp | Vì sao phải kiểm tra? |
| --- | --- | --- |
| **Workloads** | Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod | Xác định những đối tượng người học đã tạo; tránh xóa ứng dụng người khác |
| **Networking trong cluster** | Service, Ingress, Gateway, EndpointSlice, NetworkPolicy | Service/Ingress/Gateway controller có thể tạo LB, IP, rule, target group bên ngoài |
| **Storage trong cluster** | PVC, PV, StorageClass, VolumeSnapshot nếu API có cài | Dữ liệu cần backup; chính sách reclaim quyết định vòng đời disk |
| **Cluster-level** | CRD, ClusterRole, ClusterRoleBinding, admission webhooks | Có thể do add-on tạo; nhiều tài nguyên không thuộc namespace |
| **Compute** | Node VM, node pool/group, autoscaling group | Có thể tiếp tục tính phí sau khi xóa Pod |
| **Networking ngoài cluster** | VPC/VNet, subnet, NAT gateway, route table, firewall, public/static IP, network interface | Một số resource tồn tại độc lập hoặc được dùng chung |
| **Load balancing** | L4 LB, L7 LB, forwarding rule, listener, target/backend group | Có thể được controller quản lý, có chi phí và dependency |
| **Persistent storage** | Block disk, file share, snapshot, backup | Disk rời vẫn tính phí; snapshot có thể là dữ liệu cần giữ |
| **Dịch vụ kèm theo** | Log workspace, metrics, registry, DNS zone/record, object storage | Xóa cluster có thể không xóa các dịch vụ này |
| **Tài nguyên quản trị** | Kubeconfig context, CI secrets/credentials, IaC state, GitOps app | Tránh cấu hình trỏ tới cluster không còn tồn tại hoặc tái tạo cluster ngoài ý muốn |

### 3.2. Xác định tài nguyên do Kubernetes tạo

Ví dụ, Service `type: LoadBalancer` có thể làm cloud controller tạo load balancer. Ingress controller có thể tạo HTTP(S) load balancer, certificate binding hoặc DNS record thông qua tích hợp. PVC có thể khiến CSI provisioner tạo block disk.

~~~bash
kubectl --context "$CTX" get svc -A -o wide
kubectl --context "$CTX" get ingress -A
kubectl --context "$CTX" get pv -o wide
kubectl --context "$CTX" get pvc -A

# Xem chính sách thu hồi volume.
kubectl --context "$CTX" get pv -o custom-columns=NAME:.metadata.name,RECLAIM:.spec.persistentVolumeReclaimPolicy,CLAIM:.spec.claimRef.name,STATUS:.status.phase

# Nếu API VolumeSnapshot đã cài, có thể kiểm tra:
kubectl --context "$CTX" get volumesnapshots.snapshot.storage.k8s.io -A
~~~

Lệnh cuối **có thể báo resource không tồn tại** nếu cluster không cài VolumeSnapshot CRD; đó không phải lỗi teardown. **Không tự sửa reclaim policy hoặc xóa PVC trong quá trình kiểm kê**. Việc xóa một PVC có thể kéo theo xóa volume thật nếu PV có chính sách `Delete` và driver/controller còn hoạt động.

### 3.3. Ghi nhận ID để so sánh sau xóa

Trong cloud, chỉ nhìn tên "lab" có thể bỏ sót resource do controller đặt tên tự động. Nên ghi nhận **resource ID/ARN**, tag/label sở hữu, UID cluster, thời gian tạo, region/zone và mối liên kết:

~~~text
Buổi thực hành: k8s-lab-2026-11
  Cluster: <cluster-id> / <region> / <account-or-project>
  Node pool: <node-pool-id>
  Load balancer: <lb-id>
  Public IP: <ip-id>
  Persistent disk: <volume-id>
  Snapshot cần giữ: <snapshot-id>
  VPC/subnet: <network-id> (riêng hay shared?)
  DNS record: <record-id> (được tạo bởi ai?)
  IaC state: <workspace>/<stack> (nếu có)
~~~

Đây là **mẫu ghi chép**, không phải một file cấu hình Kubernetes. Khi hoàn tất, so sánh từng ID ở cùng account/project và region; không xóa resource chỉ vì tên gần giống nếu không chứng minh được quyền sở hữu.

## 4. Quy trình teardown an toàn theo trạng thái mong muốn

Không có một lệnh xóa áp dụng an toàn cho mọi loại cluster. Tuy nhiên trình tự logic có thể thống nhất:

~~~mermaid
flowchart TD
    A["Xác minh môi trường, chủ sở hữu, phạm vi"] --> B["Kiểm kê + xác nhận backup/dữ liệu cần giữ"]
    B --> C["Tắt nguồn tái tạo: GitOps, CI, scheduler, autoscaler nếu phù hợp"]
    C --> D["Thu hồi workload và resource bên ngoài khi controllers còn hoạt động"]
    D --> E{"Finalizer/CSI/LB đã hoàn tất cleanup?"}
    E -->|Chưa| F["Chẩn đoán controller, quyền, cloud API và dependency"]
    F --> E
    E -->|Rồi| G["Xóa cluster bằng công cụ đã cấp phát/IaC"]
    G --> H["Kiểm tra cloud resources, local VM/container và IaC state"]
    H --> I{"Còn tài nguyên do lab sở hữu?"}
    I -->|Có| J["Đối chiếu ID, thu hồi đúng công cụ và xác minh lại"]
    J --> H
    I -->|Không| K["Ghi bằng chứng, đóng lab và theo dõi billing"]
~~~

### Bước 1 — Xác nhận có thể xóa

Kiểm tra cluster đúng là **thực hành**, không còn người dùng/workload phụ thuộc, dữ liệu cần giữ đã có backup phù hợp, và việc xóa không vi phạm lịch sử dụng. Nếu có hệ thống khác dùng chung VPC, DNS zone, container registry hoặc image, hãy đánh dấu chúng là **shared — giữ nguyên**.

### Bước 2 — Xác định nguồn cấu hình đang tái tạo tài nguyên

GitOps (Argo CD/Flux), CI/CD pipeline, Terraform/Pulumi, Helm controller, Cluster API hoặc công cụ nội bộ có thể **reconcile** tài nguyên đã xóa. Cần điều chỉnh/loại bỏ khai báo mong muốn hoặc tắt lịch tạo lại **đúng phạm vi lab** trước khi thu hồi, theo quy trình của công cụ sở hữu.

Ví dụ, nếu Terraform tạo cluster và một GitOps controller liên tục cài lại Ingress, việc tự tay xóa Ingress nhiều lần sẽ không giải quyết nguồn tái tạo. Tuy nhiên, **không xóa GitOps controller đang quản lý cả production** để dọn một cluster lab.

### Bước 3 — Bảo vệ dữ liệu và đường truy cập

Đối với database/PVC, xác định dữ liệu nào thật sự cần giữ và thử khả năng restore nếu yêu cầu bài lab. Có thể cần:

- Backup ứng dụng nhất quán (ví dụ database dump hoặc snapshot được phối hợp với ứng dụng).
- Snapshot/backup volume theo chính sách lưu trữ; ghi nhận chính xác volume ID.
- Xuất artifact cần giữ sang object storage và xác nhận có thể đọc.
- Lưu các manifest **không chứa Secret ở dạng rõ**, ID cấu hình và logs/sự kiện đủ phục vụ hậu kiểm.
- Gỡ DNS record/điểm vào công khai **thuộc lab** khi không còn phục vụ traffic; tránh làm gián đoạn tên miền dùng chung.

**Snapshot đĩa tại thời điểm bất kỳ không luôn tương đương backup ứng dụng nhất quán.** Với database, cần hiểu transaction log, flush/quiesce hoặc cơ chế backup của phần mềm.

### Bước 4 — Thu hồi tài nguyên Kubernetes khi controller còn khả dụng

Nếu Service `LoadBalancer`, Ingress controller hoặc CSI provisioner đã tạo tài nguyên ngoài cluster, thường nên để chúng có cơ hội **xử lý yêu cầu xóa** trước khi phá control plane. Tùy công cụ cấp phát, việc `destroy` toàn bộ bằng IaC đã có trình tự phụ thuộc riêng; ưu tiên quy trình chính thức của công cụ đó.

Với resource thuộc namespace lab (đã kiểm chứng):

~~~bash
LAB_NS="lab-demo" # THAY bằng namespace riêng của bài thực hành

# Chỉ quan sát những gì sẽ bị ảnh hưởng:
kubectl --context "$CTX" get all -n "$LAB_NS"
kubectl --context "$CTX" get svc,ingress,pvc,secret,configmap -n "$LAB_NS"

# Chỉ khi namespace này thuộc lab và dữ liệu đã được xử lý:
# kubectl --context "$CTX" delete namespace "$LAB_NS"

# Theo dõi đến khi namespace không còn; không nên cắt ngang controller
# ngay khi lệnh delete vừa trả về.
# kubectl --context "$CTX" get namespace "$LAB_NS" -w
~~~

Lưu ý:

- `kubectl get all` **không liệt kê tất cả resource**; vì thế cần kiểm tra thêm loại resource và CRD liên quan.
- Xóa namespace có thể làm xóa các PVC trong namespace, tác động tới volume theo `reclaimPolicy`.
- Resource cluster-scoped như PV/CRD/ClusterRole không bị xóa chỉ vì namespace biến mất.
- Một số bộ điều khiển triển khai cloud resources bằng đối tượng có finalizer. Nếu xóa cluster **trước** khi chúng xử lý được cleanup, resource bên ngoài có thể còn sót.
- Không cần xóa thủ công mọi resource hệ thống của cluster nếu **công cụ hủy cluster** có quy trình thu hồi riêng; đừng tháo từng thành phần control plane trước khi hoàn tất cleanup cần controller.

### Bước 5 — Xóa cluster bằng **cùng hệ thống đã tạo**

Đối với cluster **local**, dùng công cụ local tương ứng. Đối với **cluster cloud**, dùng đúng provider/CLI và xác minh account/region. Đối với **IaC**, để IaC quản lý quá trình hủy và cập nhật state. Phần 5, 6 và 7 đưa ra ví dụ.

### Bước 6 — Kiểm tra resource và chi phí còn sót

Sau khi cluster biến mất, `kubectl` thường không còn kết nối được nên **không thể dùng `kubectl get all` làm bằng chứng tất cả cloud resources đã bị xóa**. Kiểm tra bằng API/console của nhà cung cấp, resource inventory, state IaC và hóa đơn. Đối chiếu với baseline ở Bước 3.

### Bước 7 — Đóng vòng đời

Ghi: ai thực hiện, thời điểm, cluster/account/region, những resource đã thu hồi, những resource **cố ý giữ lại**, kết quả xác minh cuối cùng và bất kỳ khoản chi phí chờ đối soát. Nếu có cơ chế quản lý chi phí, tiếp tục kiểm tra chi phí sau kỳ cập nhật dữ liệu billing.

## 5. Xóa cluster thực hành trên máy local

Ba công cụ phổ biến để học Kubernetes có cơ chế riêng. Các lệnh bên dưới **chỉ là ví dụ vận hành có điều kiện**; không chạy trước khi xác nhận tên/profile và dữ liệu cần giữ.

### 5.1. kind (Kubernetes IN Docker)

**kind** chạy các node Kubernetes như container Docker. Kiểm tra:

~~~bash
kind get clusters
docker ps -a
docker network ls
docker volume ls
~~~

Sau khi xác nhận cluster cần xóa thực sự có tên `lab-k8s`:

~~~bash
CLUSTER="lab-k8s"  # tên trả về bởi kind get clusters
kind delete cluster --name "$CLUSTER"

# Xác minh tên không còn trong danh sách:
kind get clusters
~~~

Các node container và mạng do kind quản lý thường được dọn theo cơ chế của kind. Tuy nhiên **bind mount ngoài cluster, image Docker đã tải, volume được tạo bên ngoài kind, registry container riêng** hoặc artifact host vẫn có thể còn. Hãy kiểm tra ID/label của các đối tượng đó trước khi dọn; **không chạy `docker system prune --all --volumes`** nếu máy có dữ liệu/container khác.

### 5.2. minikube

minikube có **profile** và driver (Docker, VM, v.v.). Kiểm tra:

~~~bash
minikube profile list
minikube status --profile lab-k8s
~~~

Nếu profile `lab-k8s` là của bạn và có thể hủy:

~~~bash
minikube delete --profile lab-k8s
minikube profile list
~~~

Không dùng `minikube delete --all` nếu bạn chỉ muốn dọn **một profile**. Sau khi xóa, tùy driver có thể vẫn còn cache image, VM disks, local storage, dữ liệu mount từ host hoặc cấu hình riêng; kiểm tra qua công cụ driver và danh sách file/volume của host. Không xóa directory có dữ liệu nếu chưa xác định đó là của lab.

### 5.3. k3d (k3s trong Docker)

~~~bash
k3d cluster list
docker ps -a
docker network ls
docker volume ls
~~~

Sau khi xác nhận cluster `lab-k8s`:

~~~bash
k3d cluster delete lab-k8s
k3d cluster list
~~~

Các tài nguyên liên quan tới **registry k3d tạo riêng, volume bên ngoài hoặc mount bind từ host** có thể có vòng đời độc lập, tùy cách tạo cluster. Đừng suy luận mọi Docker volume có chữ "lab" đều có thể xóa an toàn.

### 5.4. kubeadm hoặc k3s cài trực tiếp trên VM

Cluster tạo bằng **kubeadm** có trách nhiệm lifecycle khác kind/minikube. `kubeadm reset` hỗ trợ đảo ngược một phần thiết lập kubeadm trên **node**, nhưng **không tự dọn toàn bộ**:

- Hạ tầng VM, network, security group/firewall, LB, DNS hoặc volume cloud bên ngoài.
- Mọi cấu hình CNI, iptables/IPVS/nftables, host firewall và mount theo cách mọi môi trường đều giống nhau.
- Dữ liệu, backup hoặc container runtime configuration do quản trị viên tạo riêng.

Ví dụ **chỉ để minh họa** trên **node thực sự thuộc cluster lab**, sau khi đã thực hiện quy trình loại bỏ node/workload và bảo vệ dữ liệu:

~~~bash
# Chỉ chạy trên host/node lab đã được xác minh, với tài khoản có quyền:
# sudo kubeadm reset --force
~~~

Không chạy lệnh này trên VM dùng chung hoặc trên node production. Với **k3s cài trực tiếp**, có uninstall script đi kèm bản cài đặt, nhưng vị trí và tác động khác nhau theo môi trường; nó có thể xóa dữ liệu cluster local. Cần xem hướng dẫn đúng bản cài và kiểm tra dữ liệu trước khi chạy. Sau cùng, **VM/đĩa/network** vẫn phải thu hồi bằng công cụ hạ tầng đã cấp phát.

## 6. Xóa cluster managed Kubernetes trên cloud

Với cloud, việc xóa một cluster thường phải phối hợp **Kubernetes resources**, **node pools/VM**, **control plane** và **tài nguyên cloud do add-on tạo**. Thứ tự và mức độ tự động xóa khác nhau theo provider và công cụ cấp phát.

**Nguyên tắc xuyên suốt:** dùng **công cụ/stack đã cấp phát** và kiểm tra account/project/subscription + vùng. Các ví dụ ở đây không thực thi; chỉ nên dùng sau khi đã kiểm tra CLI và tài liệu phiên bản đang sử dụng.

### 6.1. Amazon EKS

Một EKS lab có thể gắn với:

- EKS control plane và node groups/EC2/Auto Scaling Group.
- Load Balancer/target group do Service, Ingress hoặc controller tạo.
- EBS volume, EFS filesystem/mount targets, EBS snapshots.
- VPC, subnet, route table, NAT gateway, internet gateway, ENI, Elastic IP.
- CloudWatch log group/metrics, IAM role/policy, security group, Route 53 records.

Tài nguyên nào được xóa tự động phụ thuộc **ai tạo nó** và cách sở hữu. Một cluster EKS do `eksctl` tạo nên ưu tiên quy trình của `eksctl`; cluster do Terraform tạo nên thu hồi bằng Terraform phù hợp.

~~~bash
# Xác minh đúng AWS identity, region và cluster trước khi hủy.
aws sts get-caller-identity
aws eks list-clusters --region "$REGION"
aws eks describe-cluster --name "$CLUSTER" --region "$REGION"

# Ví dụ chỉ khi cluster do eksctl quản lý và đã hoàn tất preflight:
# eksctl delete cluster --name "$CLUSTER" --region "$REGION"
~~~

Với EKS, một LoadBalancer/Ingress tạo bởi controller có thể để lại resource nếu control plane hoặc controller bị xóa trước khi nó xử lý finalizer. Kiểm tra service và ingress còn trước khi hủy; đối chiếu **ARN, tag và cloud resource ID** sau khi xóa. Không tùy tiện xóa VPC, IAM role, security group hay Route 53 zone dùng chung.

### 6.2. Google Kubernetes Engine (GKE)

Một GKE lab có thể có:

- Cluster, node pools hoặc phần compute do Autopilot/Standard quản lý.
- Persistent Disk, snapshot, Filestore và object storage.
- External/internal forwarding rule, load balancer, backend service, network endpoint group (NEG).
- Static external IP, VPC/subnet, Cloud NAT, Cloud Router, firewall rules.
- Cloud Logging/Monitoring, Cloud DNS, service account và IAM bindings.

~~~bash
# Chỉ đọc: xác minh account, project và cluster.
gcloud auth list
gcloud config get-value project
gcloud container clusters list --project "$PROJECT"
gcloud container clusters describe "$CLUSTER" --region "$REGION" --project "$PROJECT"

# Ví dụ nếu cluster thực sự là regional:
# gcloud container clusters delete "$CLUSTER" --region "$REGION" --project "$PROJECT"

# Nếu cluster là zonal, dùng --zone ZONE thay cho --region REGION.
~~~

GKE khác nhau giữa **zonal/regional** và giữa phương thức cấu hình LB/networking. Sau khi cluster biến mất, vẫn cần đối chiếu disk/snapshot, IP, forwarding rule/NEG, log, DNS và tài nguyên được cấp phát bởi Terraform hoặc tích hợp riêng.

### 6.3. Azure Kubernetes Service (AKS)

Một AKS lab có thể gắn với:

- Managed cluster, node pools/VM Scale Sets và managed disks.
- Load balancer, public IP, Network Security Group, NIC, route table.
- VNet/subnet, NAT, private DNS zone và các tài nguyên identity/RBAC.
- Log Analytics/Container Insights, registry và snapshot/backup.

AKS có thể sử dụng **node resource group** do nền tảng quản lý, khác với resource group chứa tài nguyên cluster chính. Nhưng việc một resource nằm trong node resource group **không đủ** để quyết định có được xóa hay không.

~~~bash
# Chỉ đọc: xác minh subscription, resource group và tên cluster.
az account show
az aks list --output table
az aks show --resource-group "$RESOURCE_GROUP" --name "$CLUSTER"

# Ví dụ chỉ khi chắc chắn cluster thuộc lab và đã có kế hoạch cleanup:
# az aks delete --resource-group "$RESOURCE_GROUP" --name "$CLUSTER" --yes
~~~

Không dùng `az group delete` để "dọn AKS" nếu resource group có **bất kỳ** tài nguyên dùng chung hoặc không thuộc lab. Cần kiểm tra cả node resource group, disks, public IP, load balancer, VNet/subnet và workspace log còn lại.

### 6.4. Những tài nguyên cloud thường bị bỏ quên

| Tài nguyên | Dấu hiệu còn sót | Điều cần xác nhận trước khi xóa |
| --- | --- | --- |
| **Block disk / managed disk** | Disk còn tồn tại, unattached nhưng bị tính phí | PVC/PV nào sở hữu; `reclaimPolicy`; dữ liệu có cần khôi phục? |
| **Snapshot/backup** | Chi phí storage hoặc retention tiếp tục tăng | Snapshot thuộc lab hay là bản backup bắt buộc giữ? |
| **Load balancer / public IP** | Chi phí theo giờ hoặc IP chưa gắn | Resource ID, Service/Ingress owner, DNS có dùng không |
| **NAT Gateway / router** | Phí theo giờ, lưu lượng hoặc IP | Là tài nguyên lab riêng hay VPC/VNet dùng chung? |
| **Log/metric workspace** | Dữ liệu lưu trữ/ingestion còn tính phí | Retention và ràng buộc audit; có cùng workspace với hệ khác không |
| **DNS zone/record** | Record cũ vẫn trỏ tới IP không còn tồn tại | Chỉ xóa record lab, không xóa zone chung |
| **Registry / image** | Kho image còn, có storage phí | Registry thường dùng chung; chỉ xóa image/tag riêng khi có quyền |
| **IAM role/service account** | Danh tính/ủy quyền vẫn còn sau cluster | Có ứng dụng khác dùng chung không; quyền tối thiểu |
| **VPC/VNet/subnet** | Network tồn tại sau cluster | Có cluster/service khác đang gắn vào không |
| **Resource do IaC tạo riêng** | Vẫn xuất hiện trong Terraform/Pulumi state | Phải giải quyết qua stack/owner tương ứng |

**Quan trọng:** Không phải mọi resource còn lại đều là lỗi. Snapshot được giữ để khôi phục, VPC dùng chung hoặc log theo retention có thể là **ngoại lệ có chủ đích**. Cần ghi rõ chúng là `RETAINED` và lý do.

## 7. Với Terraform, Pulumi, Helm và GitOps: ai là nguồn sự thật?

### 7.1. Cluster do Terraform quản lý

Terraform giữ **state** mô tả các đối tượng hạ tầng được quản lý. Nếu cluster đã tạo bằng Terraform, việc xóa thủ công bằng console/CLI có thể khiến state **lệch với thực tế**, phá dependency hoặc làm việc tái triển khai khó khăn.

Quy trình tổng quát:

1. Xác minh **workspace**, backend state, credentials, variables và cloud project/account; tránh thao tác nhầm workspace production.
2. Xác minh các tài nguyên Kubernetes do provider Kubernetes/Helm quản lý cần thu hồi và **các controller cloud/CSI** còn hoạt động đủ lâu để xử lý finalizer.
3. Tạo **destroy plan** có thể xem lại; đối chiếu mọi resource trong plan với danh sách thuộc lab.
4. Khi được phê duyệt trong quy trình hạ tầng tương ứng, áp dụng chính xác plan đã kiểm tra.
5. Kiểm tra state Terraform và **inventory thực tế ở cloud** sau khi hủy.

Ví dụ lệnh để minh họa cách **xem kế hoạch**:

~~~bash
# Chỉ ở thư mục Terraform stack của lab, với workspace/credentials đúng.
terraform workspace show
terraform state list

# Xem kế hoạch hủy. Lệnh này chưa xóa tài nguyên,
# nhưng có thể yêu cầu quyền đọc dữ liệu từ provider.
terraform plan -destroy -out=lab-destroy.tfplan

# Chỉ sau khi kế hoạch đã được kiểm chứng và phê duyệt:
# terraform apply lab-destroy.tfplan
~~~

Đừng chạy `terraform destroy -auto-approve` trên stack không xác định. Cũng không tự ý xóa state file để "xóa cluster": **xóa state chỉ làm mất thông tin quản lý**, còn resource cloud vẫn có thể chạy và tính phí.

Nếu Terraform quản lý cả cluster và các đối tượng Kubernetes, hủy trực tiếp cluster trước có thể khiến Kubernetes provider không còn truy cập API để xóa các resource phụ thuộc. Thứ tự teardown cần được thiết kế trong **graph/phân tách stack** sao cho bộ điều khiển và API tồn tại tới khi cleanup hoàn tất.

### 7.2. Helm là package manager, không phải toàn bộ hạ tầng

`helm uninstall` gỡ các resource mà release quản lý, nhưng:

- Không tự xóa cluster hoặc node.
- Có thể **giữ lại** tài nguyên được đánh dấu giữ, như PVC, tùy chart/annotation và chính sách.
- Tài nguyên cloud được controller xử lý bất đồng bộ, cần xác minh kết quả.
- Secret hoặc CRD không phải lúc nào cũng được gỡ theo trực giác (ví dụ CRD cài từ thư mục `crds/` không được xóa tự động khi uninstall).

~~~bash
# Quan sát:
helm list -A

# Ví dụ chỉ khi release thuộc đúng namespace lab và đã xác minh:
# helm uninstall demo-release -n lab-demo
~~~

Không chỉ dựa vào thông báo Helm uninstall thành công để kết luận disk, LB và cluster đều đã biến mất.

### 7.3. GitOps và trạng thái mong muốn

Nếu Argo CD/Flux đang đồng bộ một Git repository, việc xóa bằng `kubectl` có thể khiến resource **xuất hiện lại**. Hãy thay đổi cấu hình mong muốn **ở đúng nhánh, Application/Kustomization hoặc scope của lab**, để công cụ dừng tạo tài nguyên. Sau đó mới thực hiện các bước thu hồi. Không tắt bộ điều khiển GitOps dùng chung cho nhiều cluster khi chỉ cần dọn một ứng dụng thực hành.

### 7.4. Resource tạo thủ công bên ngoài IaC

Một cloud load balancer hoặc disk tạo thủ công có thể không có trong Terraform state. Không nên tự ý thêm/xóa resource khỏi state để hợp thức hóa cleanup. Trước tiên xác định **ai sở hữu**, vì sao nó được tạo và được dùng ở đâu; sau đó đưa quyết định thu hồi vào cùng hồ sơ teardown.

## 8. Vì sao còn tài nguyên dù cluster đã được xóa?

### 8.1. PV reclaim policy: Delete và Retain

Một **PVC** yêu cầu lưu trữ. Khi được bind, nó gắn với một **PV** và backend thực như cloud disk. PV có trường `persistentVolumeReclaimPolicy`, trong đó hai giá trị thường gặp là:

| Giá trị | Ý nghĩa khi release PV/PVC | Hệ quả teardown |
| --- | --- | --- |
| `Delete` | Hệ thống provisioner/controller cố xóa PV và storage backend theo semantics driver | Cần đảm bảo controller còn sống, có quyền và đã hoàn thành xóa |
| `Retain` | Giữ lại PV/backend để quản trị viên xử lý thủ công theo quy trình | Dữ liệu/disk có thể còn và tiếp tục phát sinh chi phí |

Với volume cấp phát động, StorageClass thường quyết định reclaim policy tại thời điểm provision. Tuy nhiên policy thực tế phải **đọc trên PV đang có**, vì có thể đã được sửa hoặc có cơ chế driver riêng.

**`Delete` là ý định thu hồi, không phải bằng chứng đã xóa xong trên cloud.** Nếu CSI provisioner bị dừng, thiếu quyền hoặc cloud API lỗi, storage có thể vẫn còn. Ngược lại, xóa PVC thuộc hệ thống thật có thể dẫn tới xóa dữ liệu; không dùng lệnh xóa PVC để "thử" mà chưa kiểm tra backup.

### 8.2. Finalizer: bảo đảm cleanup trước khi đối tượng biến mất

Một số đối tượng có `metadata.finalizers`. Khi yêu cầu xóa, API đánh dấu `deletionTimestamp` và giữ đối tượng trong trạng thái đang xóa cho đến khi controller phụ trách **hoàn thành công việc** rồi gỡ finalizer.

Ví dụ:

- Service `LoadBalancer` chờ bộ điều khiển xử lý thu hồi hạ tầng liên quan.
- PVC/PV có finalizer bảo vệ dữ liệu hoặc chờ xóa backend.
- Namespace `Terminating` vì còn loại đối tượng/finalizer chưa được xử lý.

~~~bash
# Quan sát finalizer và trạng thái; không sửa trực tiếp trong lab vội.
kubectl --context "$CTX" get namespace lab-demo -o yaml
kubectl --context "$CTX" describe namespace lab-demo
kubectl --context "$CTX" get svc -n lab-demo -o yaml
kubectl --context "$CTX" get pvc -n lab-demo -o yaml
kubectl --context "$CTX" get pv -o yaml
~~~

**Không xóa cưỡng bức finalizer như bước xử lý mặc định.** Việc làm đối tượng biến mất khỏi API mà không chạy cleanup có thể để lại LB/volume mồ côi, mất dấu quyền sở hữu hoặc làm dữ liệu khó khôi phục. Nếu stuck:

1. Tìm đúng đối tượng và finalizer/controller liên quan.
2. Xem Events/logs của controller hoặc CSI và lỗi quyền/cloud API.
3. Khắc phục dependency, kích hoạt lại controller nếu có thể để nó tự hoàn tất.
4. Chỉ sử dụng cơ chế can thiệp thủ công do nhà cung cấp/đội vận hành chấp thuận sau khi đã kiểm kê resource bên ngoài và có kế hoạch xử lý hậu quả.

### 8.3. Controller bị xóa trước khi cleanup

Nếu phá control plane hoặc gỡ controller Ingress/CSI quá sớm, bộ điều khiển không còn cơ hội xử lý deletion event. Resource cloud vẫn có thể tồn tại dù Kubernetes API không còn truy vấn được.

Giải pháp là **đúng thứ tự**: chủ động thu hồi các resource tạo LB/disk với controller còn khỏe, xác minh tiến trình thu hồi hoàn tất, rồi mới teardown toàn bộ cluster. Với cluster cấp phát bằng một công cụ có logic dependency riêng, hãy tuân thủ quy trình của công cụ đó và xác minh kết quả ở provider.

### 8.4. Khác biệt giữa "đã xóa" và "không còn thấy"

Đây là ba trạng thái riêng:

1. **Đối tượng Kubernetes không còn** trong `kubectl get`.
2. **Resource cloud không còn** theo inventory của provider tại đúng account/region.
3. **Chi phí không tiếp tục tăng** sau khi dữ liệu billing đủ thời gian cập nhật.

Chỉ đạt (1) **không suy ra** (2) hoặc (3). Cần xác minh cả ba theo khả năng quan sát của môi trường.

## 9. Kiểm tra tài nguyên còn sót sau khi xóa cluster

Sau teardown, không trông đợi `kubectl` truy cập được cluster đã bị xóa. Hãy dùng công cụ của chính nền tảng để tìm những ID đã ghi trong baseline.

### 9.1. Kiểm tra local Docker và VM driver

~~~bash
# Chỉ đọc - áp dụng với kind/k3d hoặc minikube dùng Docker driver.
docker ps -a
docker network ls
docker volume ls
docker images

# Các công cụ cluster local:
kind get clusters
k3d cluster list
minikube profile list
~~~

Đối chiếu container/network/volume nào **thuộc cluster vừa xóa**, bằng nhãn hoặc ID đã ghi trước đó. Một Docker volume không gắn container nhưng vẫn có dữ liệu của dự án khác; chỉ xóa khi đã xác nhận thuộc lab và không cần giữ.

Nếu minikube dùng VM driver, kiểm tra qua công cụ ảo hóa tương ứng; không chỉ xem Docker.

### 9.2. AWS: inventory chỉ đọc

~~~bash
aws sts get-caller-identity
aws eks list-clusters --region "$REGION"

# Liệt kê các nhóm có thể để lại chi phí trong region.
aws ec2 describe-volumes --region "$REGION"
aws ec2 describe-snapshots --owner-ids self --region "$REGION"
aws ec2 describe-addresses --region "$REGION"
aws ec2 describe-nat-gateways --region "$REGION"
aws elbv2 describe-load-balancers --region "$REGION"
aws ec2 describe-instances --region "$REGION"
~~~

Các lệnh này có thể trả về **rất nhiều resource không thuộc lab**. Không xóa theo danh sách thô. Hãy lọc/đối chiếu bằng cluster ID, tag của stack, ARN, VPC/subnet và thời điểm tạo. Đối với EKS, resource còn có thể nằm ở vùng khác nếu bài lab từng tạo ngoài vùng dự kiến.

### 9.3. GCP: inventory chỉ đọc

~~~bash
gcloud auth list
gcloud container clusters list --project "$PROJECT"
gcloud compute disks list --project "$PROJECT"
gcloud compute snapshots list --project "$PROJECT"
gcloud compute addresses list --project "$PROJECT"
gcloud compute forwarding-rules list --project "$PROJECT"
gcloud compute instances list --project "$PROJECT"
~~~

Các resource có thể ở **zone, region hoặc global scope** khác nhau; cần xem đủ loại và scope. Load balancer có thể gồm nhiều resource liên quan như forwarding rule, backend service, NEG, health check, địa chỉ tĩnh. Không xóa backend/health check chỉ vì không còn thấy cluster nếu chúng được nhiều hệ thống chia sẻ.

### 9.4. Azure: inventory chỉ đọc

~~~bash
az account show
az aks list --output table
az resource list --resource-group "$RESOURCE_GROUP" --output table
az disk list --output table
az network public-ip list --output table
az network lb list --output table
~~~

Sau khi xóa AKS, có thể cần kiểm tra thêm **node resource group** liên quan, nếu trước đó đã ghi nhận tên của nó. Những lệnh liệt kê ở mức subscription có thể hiện resource của hệ thống khác; phải đối chiếu tag/ID/resource group và quyền sở hữu trước mọi thao tác xóa.

### 9.5. DNS, registry, logs, secret và cấu hình client

Đừng quên các tài nguyên ít thấy:

- **DNS:** record A/CNAME/TXT trỏ tới IP/LB cũ; cả DNS quản lý thủ công và external-dns.
- **Log/metrics:** log group, workspace và retention policy; chi phí có thể tiếp tục khi dữ liệu được giữ.
- **Registry:** image cache trong Docker, registry server hoặc image lưu trên cloud; đa phần không được xóa cùng cluster.
- **Credential/IAM:** kubeconfig context, token, service-account cloud identity và secret cho CI tạo cluster.
- **Kênh tự động hóa:** job định kỳ hoặc stack có khả năng cấp phát lại cluster.

Sau khi xác minh cluster đã được xóa, bạn **có thể** dọn context kubeconfig của chính cluster đó:

~~~bash
kubectl config get-contexts

# Ví dụ - chỉ khi chắc chắn context cũ không còn cần:
# kubectl config delete-context kind-lab-k8s
~~~

Việc xóa context chỉ dọn cấu hình của máy người dùng; **không xóa cluster ngoài cloud**. Đừng xóa context hoặc credential của cluster khác.

## 10. Đánh giá kết quả bằng bằng chứng trước/sau

Một bản kiểm chứng rõ ràng nên có cột resource ID, trạng thái trước, trạng thái sau và bằng chứng:

| Tài nguyên | Trước teardown | Sau teardown mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| Cluster `lab-k8s` | `ACTIVE/RUNNING` | Không còn trong danh sách cluster | CLI/console đúng account, region |
| Worker VM / node group | Có 2 node lab | Không còn instance/node group lab | Provider compute inventory |
| Service LB `lb-...` | Đang gắn Service | Đã xóa, không còn listener/target group lab | Provider LB inventory |
| Disk `vol-...` | Gắn PVC | Xóa nếu chỉ phục vụ lab **hoặc RETAINED đã ghi rõ** | Provider disk inventory |
| Snapshot `snap-...` | Có bản sao | RETAINED nếu cần khôi phục, có thời hạn giữ | Snapshot inventory + quyết định |
| Public IP `ip-...` | Được cấp phát | Đã release nếu thuộc lab và không dùng chung | Provider IP inventory |
| NAT/VPC/subnet | Đang dùng | Xóa nếu riêng lab; giữ nếu shared | Network inventory + chủ sở hữu |
| Terraform stack | Có resource được quản lý | State phản ánh trạng thái sau destroy | Plan/state + provider |
| Billing | Phát sinh chi phí lab | Không còn usage mới sau độ trễ dữ liệu | Cost explorer/billing theo resource/tag |

**Đặt trạng thái `RETAINED` có chủ đích** cho những tài nguyên cần giữ. Teardown thành công không nhất thiết là "mọi thứ bằng 0"; nó nghĩa là không còn **resource ngoài ý muốn** và biết rõ chi phí của phần được giữ.

### 10.1. Chấp nhận độ trễ của provider

- Một số API xóa bất đồng bộ: lệnh delete trả kết quả **request đã được gửi**, nhưng resource có thể còn trạng thái `deleting` trong vài phút.
- Billing thường có độ trễ cập nhật; không thể kết luận hết chi phí chỉ từ dashboard ngay sau khi xóa.
- DNS TTL và cache có thể làm tên miền tiếp tục phân giải tới IP cũ một thời gian.
- Log/metrics có retention độc lập, có thể giữ dữ liệu sau khi cluster biến mất.

Vì vậy nên kiểm tra lại sau khi provider hoàn tất async deletion và ở kỳ billing cập nhật phù hợp, theo quy trình đội vận hành.

### 10.2. Dấu hiệu hoàn tất

Một buổi lab có thể được đánh dấu hoàn tất khi:

1. Đúng cluster đã biến mất khỏi danh sách của công cụ quản lý.
2. Tất cả resource đã kiểm kê được phân loại **DELETED / RETAINED / SHARED**, không còn `UNKNOWN`.
3. Không còn workload/VM/LB/disk/IP/NAT phát sinh chi phí ngoài dự kiến.
4. Tài nguyên đã giữ có owner, thời hạn và mục đích rõ ràng.
5. IaC/GitOps/CI không còn tự động tái tạo cluster lab.
6. Đã lưu bằng chứng xác minh và ghi nhận các khoản chi phí cần đối soát về sau.

## 11. Tình huống thường gặp và cách xử lý

### Tình huống A — Cluster đã xóa nhưng load balancer vẫn còn

**Hiện tượng:** `kind`/cloud dashboard không còn cluster, nhưng cloud console vẫn có LB tên hoặc tag liên quan.

**Phân tích:** Service/Ingress controller có thể chưa nhận/hoàn tất xóa trước khi control plane biến mất. Một số LB cũng có thể do Terraform tạo riêng.

**Cách xử lý:** tra ownership theo ID/tag và cấu hình IaC, đối chiếu với Service/Ingress đã kiểm kê. Nếu LB chắc chắn thuộc lab, gỡ theo **công cụ đang sở hữu** và xác minh đã xóa đủ listener, target/backend group, public IP liên quan. Không xóa LB chỉ theo tiền tố tên nếu nó có thể dùng chung.

### Tình huống B — Xóa PVC rồi nhưng disk vẫn phát sinh phí

**Hiện tượng:** PVC/PV đã không còn trong API, disk cloud ở trạng thái `available`/`unattached`.

**Phân tích:** PV có thể có `Retain`; CSI controller có thể đã lỗi trong quá trình thu hồi; disk cũng có thể là resource gắn ngoài IaC.

**Cách xử lý:** xem baseline PV `reclaimPolicy`, volume handle, backup/snapshot và chủ sở hữu. Nếu dữ liệu phải giữ, đánh dấu `RETAINED`. Nếu chỉ thuộc lab và không cần dữ liệu, thu hồi qua owner sau khi xác nhận ID, tránh xóa nhầm đĩa chứa dữ liệu ứng dụng khác.

### Tình huống C — Namespace kẹt ở `Terminating`

**Hiện tượng:** đã yêu cầu xóa namespace nhưng trạng thái không hoàn tất.

**Phân tích:** còn resource với finalizer, API resource type không phản hồi hoặc controller không thể hoàn thành cleanup.

**Cách xử lý:** `kubectl describe ns`, liệt kê resource trong namespace, đọc finalizers/Events, kiểm tra controller và cloud API. Khôi phục controller/permission nếu có thể. **Không dùng force-finalize namespace ngay** vì có thể bỏ lại tài nguyên cloud và mất dấu resource.

### Tình huống D — Xóa cluster bằng console nhưng Terraform vẫn muốn thay đổi

**Hiện tượng:** Terraform state còn resource, lần plan sau muốn tạo lại hoặc báo lỗi dependency.

**Phân tích:** Thao tác đã làm lệch source of truth. Có thể cloud resource cũng còn sót.

**Cách xử lý:** dừng automation, xác minh owner/state/workspace; đưa hạ tầng về trạng thái quản lý đúng bằng quy trình của IaC. Không sửa/xóa state bừa bãi để làm sạch output. Khi cần xử lý state, làm theo runbook và kiểm chứng ID từ provider.

### Tình huống E — minikube đã xóa nhưng ổ cứng vẫn đầy

**Hiện tượng:** `minikube profile list` không còn profile lab nhưng disk máy phát triển chưa được giải phóng đáng kể.

**Phân tích:** còn Docker image cache, local bind mounts, VM disk, registry riêng hoặc build artifact ngoài profile.

**Cách xử lý:** kiểm tra bộ nhớ/disk theo driver, danh sách image/container/volume cùng nhãn/ID, xác định phần thuộc lab rồi dọn có chọn lọc. Không chạy prune toàn máy trên máy có dự án khác.

### Tình huống F — Xóa cluster rồi nhưng hóa đơn vẫn tăng

**Hiện tượng:** Cluster đã không còn, nhưng báo cáo chi phí vẫn có charge.

**Phân tích:** Có thể billing cập nhật chậm, phí theo lưu lượng đã phát sinh trước đó hoặc tài nguyên độc lập (disk, NAT, LB, IP, snapshots, logs) vẫn hoạt động.

**Cách xử lý:** kiểm tra dòng chi phí theo service, resource ID, tag và khoảng thời gian; đối chiếu inventory ở đúng region/account. Chỉ sau khi xác minh resource không còn và dữ liệu billing đủ thời gian cập nhật mới kết luận cleanup đạt yêu cầu.

## 12. Case study: kết thúc lab EKS có API và PostgreSQL

Một nhóm học viên tạo EKS bằng công cụ hạ tầng, rồi triển khai:

- Deployment `web-api` có ba replica và Service `ClusterIP`.
- Ingress có load balancer công khai.
- PostgreSQL thử nghiệm dùng StatefulSet và PVC backed by EBS.
- NAT Gateway cho private subnet; log được đẩy vào CloudWatch.

**Mục tiêu:** xóa toàn bộ lab nhưng **giữ snapshot của database trong 7 ngày** để có thể xem lại kết quả; VPC của lab là riêng, còn DNS zone là **shared**.

| Bước | Hành động | Kết quả cần xác minh |
| --- | --- | --- |
| 1 | Kiểm tra account/region/cluster ID và owner IaC | Chỉ có tài nguyên thuộc lab trong phạm vi |
| 2 | Dừng GitOps/CI có thể tạo lại cluster và backup PostgreSQL | Không còn vòng reconcile tạo lại; backup có thể đọc/khôi phục |
| 3 | Ghi ID Ingress LB, EBS PV, NAT, VM, VPC, log group | Có baseline đầy đủ |
| 4 | Thu hồi ingress/Service LB và PVC theo quy trình ownership, khi controllers còn hoạt động | LB và disk đã dọn hoặc có ngoại lệ đã ghi |
| 5 | Hủy cluster và node bằng IaC/công cụ cấp phát | EKS và compute không còn |
| 6 | Thu hồi NAT và VPC lab nếu không còn dependency | Không còn network resource của lab |
| 7 | Chỉ giữ snapshot đúng ID, giữ nguyên DNS zone shared | Snapshot = `RETAINED` với thời hạn; DNS zone = `SHARED` |
| 8 | Đối chiếu billing và lưu bằng chứng | Không có chi phí không giải thích được |

Trong case này, **kết quả thành công không phải là xóa luôn DNS zone hay snapshot**: snapshot là tài sản cần giữ tạm thời và DNS zone thuộc hệ thống khác. Thao tác an toàn phải bảo đảm danh sách tài nguyên được gắn đúng owner.

### 12.1. Điều gì xảy ra nếu thay đổi thứ tự?

Nếu nhóm xóa EKS/control plane **trước** khi Ingress/CSI xử lý xóa, họ có thể không còn cách để controller nhận yêu cầu và gỡ finalizer. Khi đó cleanup phải chuyển sang API cloud và quy trình IaC, phức tạp hơn và dễ bỏ sót. Nếu xóa snapshot trước khi kiểm chứng backup, dữ liệu có thể mất vĩnh viễn.

### 12.2. Vì sao không chỉ chạy một lệnh destroy?

Một lệnh IaC có thể quản lý nhiều resource nhưng chỉ đáng tin khi **state hoàn chỉnh, dependency đúng, provider có quyền và tài nguyên không bị tạo ngoài IaC**. Không có hệ thống nào tự động suy đoán được tất cả resource thủ công hoặc shared. Vì thế bước **inventory và verify** vẫn bắt buộc.

## 13. Bài tập thực hành có kiểm soát

### Bài tập 1 — Phân loại tài nguyên

Một cluster local kind có ba node Docker container, một Docker registry dùng chung cho các dự án và thư mục source code được bind mount vào Pod. Sau `kind delete cluster`, bạn nên kiểm tra gì? Có nên xóa registry và source code không?

**Gợi ý đáp án:** Kiểm tra `kind get clusters`, Docker containers/networks/volumes, dữ liệu host mount và image cache. **Không tự xóa** registry/source code vì được xác định dùng chung hoặc nằm ngoài vòng đời cluster.

### Bài tập 2 — Phân biệt xóa namespace và xóa cluster

Bạn xóa namespace `lab-demo`, sau đó `kubectl get nodes` vẫn thấy ba node và cloud console còn load balancer khác. Đây có phải bug của Kubernetes?

**Gợi ý đáp án:** Không nhất thiết. Xóa namespace **không xóa cluster/node** và không ảnh hưởng tài nguyên ngoài namespace hoặc hạ tầng dùng chung. Cần xác định load balancer đó thuộc namespace lab, resource khác hay một hệ thống ngoài cluster.

### Bài tập 3 — Xử lý PVC có `Retain`

PV `data-01` sử dụng EBS, có `persistentVolumeReclaimPolicy: Retain`. Namespace đã xóa nhưng EBS volume còn. Bạn nên làm gì?

**Gợi ý đáp án:** Đối chiếu volume ID và dữ liệu cần giữ. Nếu phục vụ bài học/backup, đánh dấu `RETAINED`. Nếu xác nhận chỉ thuộc lab và không còn cần, thực hiện thu hồi từ owner/cloud theo quy trình. Không xóa disk khi chưa biết có backup hay chủ sở hữu nào khác.

### Bài tập 4 — Service có finalizer

Namespace `Terminating` trong khi Service `LoadBalancer` còn finalizer. Một bạn đề xuất xóa cưỡng bức finalizer ngay để "sạch". Bạn phản biện thế nào?

**Gợi ý đáp án:** Finalizer có thể đang bảo vệ bước xóa cloud LB. Bỏ finalizer không bảo đảm LB bị xóa và dễ tạo tài nguyên mồ côi. Cần kiểm tra Events, controller logs, quyền cloud/API và xác minh LB ID; chỉ can thiệp thủ công sau khi đã xử lý ownership và có runbook.

### Bài tập 5 — Hóa đơn sau teardown

Cluster managed đã biến mất nhưng cloud vẫn tính phí NAT Gateway, snapshot và public IP. Làm thế nào biết khoản phí nào cần xử lý?

**Gợi ý đáp án:** Đối chiếu ID/tag/account/region với baseline; NAT Gateway và public IP có thể là tài nguyên lab còn sót hoặc shared; snapshot có thể được giữ có chủ đích. Kiểm tra dữ liệu billing cập nhật trễ, thu hồi chỉ resource thuộc lab không cần giữ.

### Bài tập 6 — IaC và thao tác thủ công

Terraform tạo cluster và node group. Học viên xóa cluster bằng cloud console nhưng không chạy Terraform. Hậu quả và cách khắc phục?

**Gợi ý đáp án:** State Terraform có thể lệch với thực tế; dependency/resource còn sót có thể bị bỏ qua hoặc tái tạo. Cần xác minh workspace/state và cloud inventory, xử lý drift theo quy trình Terraform, sau đó kiểm chứng tài nguyên còn.

## 14. Checklist cuối buổi

Sử dụng danh sách này cho cluster **thực hành thuộc quyền sở hữu của bạn**:

- [ ] Đã xác định tên/ID cluster, context, account/project/subscription, region/zone và chủ sở hữu.
- [ ] Đã xác định công cụ cấp phát cluster và trạng thái IaC/GitOps/CI.
- [ ] Đã kiểm kê workloads, Service, Ingress/Gateway, PVC/PV, snapshot và tài nguyên hạ tầng liên quan.
- [ ] Đã kiểm tra dữ liệu cần giữ, backup, bản restore thử nghiệm khi phù hợp và chính sách retention.
- [ ] Đã xác định tài nguyên **SHARED** cần giữ nguyên.
- [ ] Đã thu hồi các đối tượng tạo LB/disk khi controller cần cho cleanup vẫn hoạt động.
- [ ] Đã kiểm tra resource không bị kẹt ở `Terminating` hoặc finalizer chưa xử lý.
- [ ] Đã xóa cluster bằng đúng công cụ/provisioner/IaC được dùng để tạo.
- [ ] Đã kiểm tra node/VM, LB, disk, snapshot, IP, NAT, DNS, VPC/VNet, log và registry trong tài khoản/vùng đúng.
- [ ] Đã phân loại từng resource thành `DELETED`, `RETAINED` hoặc `SHARED` và ghi bằng chứng.
- [ ] Đã xác nhận không còn job tự động có thể tạo lại tài nguyên lab.
- [ ] Đã kiểm tra chi phí theo kỳ cập nhật billing và ghi nhận khoản cần theo dõi.

## 15. Ghi nhớ

Kubernetes quản lý **trạng thái mong muốn của workload**, nhưng tài nguyên hạ tầng có thể do nhiều hệ thống quản lý khác nhau. Vì thế, **xóa Pod**, **xóa namespace**, **xóa cluster** và **thu hồi tài nguyên cloud/local** là bốn công việc khác nhau, dù có thể xuất hiện trong cùng một quy trình.

Một teardown đáng tin cậy luôn đi theo chuỗi: **xác minh đúng đối tượng → kiểm kê và bảo vệ dữ liệu → để controller thu hồi dependency → hủy cluster bằng nguồn quản lý → đối chiếu tài nguyên thật → kiểm tra chi phí và lưu bằng chứng**. Nguyên tắc quan trọng nhất là chỉ tác động đến resource đã xác định được **quyền sở hữu và phạm vi**, bảo vệ dữ liệu cần giữ, tránh phá hạ tầng dùng chung và không coi một lệnh xóa trả về thành công là bằng chứng toàn bộ cluster đã được dọn sạch.
