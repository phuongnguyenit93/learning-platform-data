# Khôi phục vào cụm thử và kiểm tra danh tính, endpoint cùng phụ thuộc

Một bản sao lưu Kubernetes chỉ thực sự có giá trị khi **khôi phục được trong điều kiện cần thiết**. Việc công cụ báo `Backup Completed` hoặc tạo được Deployment trong một cluster mới chưa chứng minh hệ thống đã phục hồi: Service có thể không có endpoint Ready, Pod không lấy được khóa bí mật, ứng dụng kết nối nhầm cơ sở dữ liệu production, hoặc ServiceAccount bị từ chối vì danh tính và quyền đã đổi. Diễn tập khôi phục vào **cụm thử cách ly** là cách phát hiện những sai lệch này trước khi xảy ra thảm họa thật.

Bài thuộc chương **Sao lưu và phục hồi** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module trang bị cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, đồng thời nhấn mạnh trạng thái mong muốn và vận hành an toàn. Ở đây, mục tiêu là **đi từ backup đến dịch vụ hoạt động**, xác thực danh tính và endpoint trong môi trường mới, kiểm tra các phụ thuộc dữ liệu/mạng/bảo mật, đo khả năng đáp ứng RPO/RTO và ghi lại bằng chứng nghiệm thu có thể lặp lại.

## 1. Phân biệt “đã restore tài nguyên” và “đã phục hồi dịch vụ”

Kubernetes lưu nhiều lớp trạng thái. Một bản YAML Deployment không chứa dữ liệu database; một snapshot etcd không chứa mặc nhiên dữ liệu trên PersistentVolume; và một Secret khôi phục từ backup có thể mang credential chỉ hợp lệ với môi trường nguồn.

| Lớp cần khôi phục | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| **Trạng thái Kubernetes API** | Namespace, Deployment, StatefulSet, Service, RBAC, CRD, ConfigMap, Secret, PDB | Object đúng version/schema, controller hoạt động, selector và owner phù hợp |
| **Dữ liệu ứng dụng** | Database, object storage, queue, file trên PV, external DB | Có snapshot/backup riêng, đúng thời điểm, khôi phục nhất quán, truy vấn/ghi thử thành công |
| **Danh tính và tin cậy** | ServiceAccount, RoleBinding, kubeconfig, token, TLS cert, CA, cloud workload identity | Credential dùng được **ở cụm thử**, không dùng quyền production ngoài chủ đích |
| **Endpoint và định tuyến** | Service/EndpointSlice, DNS, Ingress, Gateway, LoadBalancer | FQDN, địa chỉ, TLS SAN, port và backend trỏ đúng hệ thống thử |
| **Phụ thuộc vận hành** | CNI, CSI, CoreDNS, admission webhook, operator, registry, KMS, secret store | Phiên bản tương thích, kết nối được, có quyền, không gọi ngược production |

**Kết luận cốt lõi:** `kubectl get pods` thấy `Running` chỉ chứng minh container đã chạy; `Ready=True` vẫn chưa đủ để chứng minh dữ liệu đúng và toàn bộ giao dịch nghiệp vụ hoạt động. Một cuộc diễn tập đạt phải kiểm tra **tính toàn vẹn dữ liệu, định tuyến, quyền và chức năng**.

### Hai hình thức restore khác nhau

1. **Khôi phục tài nguyên ứng dụng vào cluster thử đã được dựng sạch:** thường lấy manifest/GitOps hoặc công cụ backup ở mức Kubernetes object, kết hợp snapshot/backup volume và database. Đây là cách diễn tập thường phù hợp khi muốn kiểm tra một ứng dụng/namespace.
2. **Phục hồi trạng thái control plane từ snapshot etcd:** phục vụ kịch bản mất state của cluster tự quản lý, cần quy trình riêng cho etcd membership, revision, static Pods, CA, chứng chỉ, kubelet và endpoint API. **Không** coi việc copy snapshot etcd sang cluster thử rồi khởi động là tương đương với restore application resources. Với managed Kubernetes, quyền backup/restore etcd thô thường không thuộc người sử dụng.

Phạm vi khôi phục do mục tiêu DR quyết định. Nếu kịch bản là mất một namespace, thử restore namespace kèm dữ liệu. Nếu kịch bản là mất toàn region hoặc control plane, cần thử luồng hạ tầng/cluster bootstrap, DNS failover và phục hồi data plane tương ứng. Đừng trộn hai hình thức mà không hiểu giới hạn của từng loại backup.

## 2. Nguyên tắc bắt buộc: cụm thử phải cách ly production

Cụm thử phục hồi có thể chứa dữ liệu cá nhân, API token, cấu hình kết nối và resource tự tạo traffic khi Pod start. Một controller được khôi phục sai chỗ có thể gửi email thật, tiêu thụ queue production, xóa object trong bucket thật hoặc đăng ký endpoint/DNS public. Cách ly phải được thiết kế **trước khi áp dụng backup**, không phải chỉ sửa `replicas: 0` sau khi Pod đã khởi động.

```mermaid
flowchart LR
    subgraph PROD[Production]
      A[Workload và dữ liệu thật] --> B[Backup đã mã hóa]
    end
    subgraph DR[Cluster thử cách ly]
      C[Restore object và dữ liệu được phê duyệt] --> D[Kiểm tra danh tính]
      D --> E[Kiểm tra Service và endpoint]
      E --> F[Kiểm thử phụ thuộc thay thế]
      F --> G[Đánh giá RPO, RTO và bằng chứng]
    end
    B -->|quyền read-only, qua kênh an toàn| C
    H[Firewall, IAM, DNS tách biệt] -.ngăn gọi ngoài chủ ý.-> DR
    F -.không gọi production.-> A
```

| Ranh giới | Quy tắc an toàn cho diễn tập |
| --- | --- |
| **API context** | Dùng kubeconfig/role riêng cho cluster thử; in context hiện tại trước mọi lệnh có tác động |
| **Network egress** | Mặc định chặn đường tới production DB, queue, webhook, email, payment và các API có tác động; mở danh sách hẹp cho dịch vụ giả lập |
| **Cloud IAM và secret store** | Dùng project/account/role/key riêng của DR; không cấp lại quyền ghi production khi chỉ đang test restore |
| **DNS/Ingress/LB** | Dùng hostname thuộc vùng thử, địa chỉ LB riêng; không cập nhật public DNS production hoặc tạo bản ghi trùng |
| **Dữ liệu nhạy cảm** | Chỉ phục hồi bản sao được phê duyệt; ưu tiên masking/pseudonymization nếu mục tiêu test cho phép; mã hóa khi lưu và truyền |
| **Automation và GitOps** | Ngăn reconciliation ngoài ý muốn, webhook, CronJob, operator hoặc autoscaler tạo hành động production khi khởi động |
| **Xóa môi trường** | Có kế hoạch cleanup, TTL và xác minh không còn snapshot/Secret/PV/endpoint dư sau cuộc diễn tập |

**NetworkPolicy alone không phải hàng rào đủ mạnh.** Policy chỉ có tác dụng nếu plugin mạng thực thi và có thể không bao quát traffic từ node/hostNetwork hoặc một số đường khác tùy CNI. Cần kết hợp firewall/VPC/security group, route, outbound proxy, IAM, DNS và hạn chế truy cập bên ngoài. Đừng dùng credential production để tạo “thử cho giống thật” nếu chưa có phê duyệt và rào chắn cụ thể.

## 3. Định nghĩa RPO, RTO và mục tiêu của buổi diễn tập

- **Recovery Point Objective (RPO):** mức độ mất dữ liệu cho phép khi so thời điểm sự cố với điểm dữ liệu có thể khôi phục. Ví dụ RPO 15 phút yêu cầu điểm phục hồi không cũ hơn 15 phút theo điều kiện đã định.
- **Recovery Time Objective (RTO):** thời gian tối đa cho phép để dịch vụ đạt mức chức năng xác định sau khi kích hoạt phục hồi. RTO cần có mốc bắt đầu/kết thúc rõ: từ lúc tuyên bố sự cố tới khi luồng nghiệp vụ được xác nhận, không chỉ tới khi `kubectl apply` kết thúc.

Một buổi diễn tập cần xác định trước *phạm vi, dữ liệu, mốc thời gian và tiêu chí thành công*:

| Trường trong kế hoạch | Ví dụ cần điền trước khi test |
| --- | --- |
| Kịch bản | Mất namespace ứng dụng, mất cluster, mất một zone hoặc hỏng PV |
| Mức dịch vụ tối thiểu | Đọc thông tin sản phẩm, đặt đơn hàng giả lập, truy vấn giao dịch từ điểm backup |
| Backup được sử dụng | Backup ID, UTC timestamp, phạm vi resource, storage snapshot ID, checksum, nơi chứa |
| RPO mục tiêu và đạt thực tế | Chênh lệch giữa điểm dữ liệu nghiệp vụ cần có và điểm khôi phục có thể kiểm chứng |
| RTO mục tiêu và đạt thực tế | Thời gian từ mốc kích hoạt tới phép thử nghiệp vụ thành công |
| Dữ liệu/credential được phép sao chép | Danh sách Secret, dữ liệu cần mask, nơi giải mã, owner và approver |
| Chứng cứ nghiệm thu | Log restore, readiness, checksum/row count, kiểm tra RBAC, TLS, HTTP, dependency và phê duyệt |

Một snapshot Kubernetes API và bản backup database lấy ở **hai thời điểm khác nhau** có thể không nhất quán về mặt ứng dụng. Cần xem backup hỗ trợ crash consistency hay application consistency, có dùng transaction log/WAL, point-in-time recovery (PITR), flush/quiesce hay không. Không kết luận RPO đạt chỉ vì tên file backup chứa ngày gần nhất.

## 4. Preflight: kiểm kê đầy đủ những gì phải phục hồi

Trước khi khôi phục, lập danh sách nguồn cấu hình và phụ thuộc của workload. Một cách quan sát từ cluster **nguồn** khi được cấp quyền (chỉ đọc):

```bash
# Đổi context và namespace theo tên thật; KHÔNG xuất dữ liệu Secret ra stdout.
kubectl config get-contexts
kubectl config current-context
kubectl --context <source-context> -n shop get deploy,sts,ds,job,cronjob
kubectl --context <source-context> -n shop get svc,ingress,endpointslice
kubectl --context <source-context> -n shop get pvc,configmap,serviceaccount
kubectl --context <source-context> -n shop get role,rolebinding,networkpolicy,pdb
kubectl --context <source-context> get storageclass
kubectl --context <source-context> get crds
kubectl --context <source-context> get apiservices
```

`<source-context>` là placeholder; thay trước khi chạy. Không dùng `kubectl get secrets -o yaml` hoặc `kubectl config view --raw` để chụp trạng thái vào artifact/ticket thiếu bảo vệ: Secret/kubeconfig có thể chứa credential nhạy cảm. Nếu cần inventory Secret, chỉ thu thập tên, loại, owner và mốc hiệu lực qua kênh hạn chế, không xuất nội dung.

### Ma trận phụ thuộc của một ứng dụng

Ví dụ một dịch vụ `checkout` trong namespace `shop` có thể phụ thuộc:

| Thành phần | Nguồn backup/khôi phục | Rủi ro trong cụm thử |
| --- | --- | --- |
| Deployment + ConfigMap + Service | GitOps/Helm hoặc backup object | ConfigMap còn URL production, image tag không còn trong registry |
| Secret/TLS | Secret store hoặc nguồn mã hóa được phê duyệt | Token production hoạt động ngoài ý muốn; cert SAN không khớp endpoint DR |
| PostgreSQL/MySQL | Backup database/PITR và PV snapshot nếu phù hợp | Dữ liệu lạc thời điểm, DB restore chưa hoàn tất, credential/sơ đồ schema sai |
| Kafka/RabbitMQ/queue | Backup/retention hoặc cluster giả lập | Consumer nhận message production, side effect lặp lại hoặc thứ tự message sai |
| Object storage | Snapshot/replication bucket riêng | Endpoint/bucket name trỏ production, IAM cấp quyền sai, thiếu object |
| DNS, Ingress, Gateway | Manifest + DNS riêng của DR | Trùng hostname production, gateway controller cấp public LB |
| Webhook/CRD/operator | Manifest và chart tương thích | API server không thể tạo custom resources do webhook chưa sẵn sàng |
| HPA/PDB/CronJob | Manifest và chính sách có điều chỉnh cho DR | Autoscale quá capacity, job chạy side effect hoặc Pod bị chặn di chuyển |

Trước khi chạy restore, xác định người chịu trách nhiệm của từng phụ thuộc: nhóm ứng dụng, dữ liệu, platform, cloud/network và bảo mật. Nếu thiếu bản backup dữ liệu hoặc khóa giải mã, ghi nhận **BLOCKER** cho diễn tập đó; không tự suy diễn rằng một Kubernetes manifest đủ để dựng lại ứng dụng.

## 5. Chuẩn bị cụm thử và chọn cách khôi phục

Cụm thử cần phiên bản Kubernetes, API/CRD, container runtime, CNI, CSI, kiến trúc CPU, storage class và chính sách truy cập **tương thích** với dữ liệu/manifest sẽ restore. “Tương thích” không bắt buộc cùng UUID, IP hoặc cloud account với cụm nguồn; ngược lại, danh tính và endpoint thường **phải khác** để bảo đảm cách ly.

### Trước tiên xác nhận đúng context đích

```bash
TEST_CONTEXT=dr-lab

kubectl config get-contexts
kubectl --context "$TEST_CONTEXT" cluster-info
kubectl --context "$TEST_CONTEXT" get nodes -o wide
kubectl --context "$TEST_CONTEXT" get namespaces
kubectl --context "$TEST_CONTEXT" get storageclass
kubectl --context "$TEST_CONTEXT" get --raw='/readyz?verbose'
```

**Chỉ tiếp tục nếu đã xác nhận context thuộc cluster thử** bằng nhận dạng cluster từ nền tảng/nhóm vận hành, không chỉ tin tên context do người dùng đặt. Với các lệnh gây thay đổi ở phần sau, luôn chỉ định `--context` hoặc cơ chế target cluster tương đương; một thao tác nhầm vào production có thể làm thay đổi tài nguyên thật.

### Cách A: khôi phục resource ở mức ứng dụng

Với backup Kubernetes object (ví dụ qua Velero hoặc pipeline GitOps/backup được phê duyệt), có thể phục hồi namespace, manifest, một phần cluster-scoped resources và dữ liệu persistent volume. Công cụ cần hỗ trợ **namespace mapping, resource filtering, storage plugin/snapshot** phù hợp môi trường.

Thứ tự tổng quát:

1. Cài đặt các thành phần nền tảng tương thích ở **cluster thử**: CNI, CSI, CoreDNS, Ingress/Gateway controller dành cho DR và cơ chế Secret cần thiết.
2. Khôi phục **CRD và controller/operator** cần thiết trước các custom resources phụ thuộc vào chúng; chuẩn bị admission/conversion webhook sẵn sàng trước khi apply CR nếu hệ thống yêu cầu.
3. Tạo namespace DR, labels, quota, Pod Security/NetworkPolicy; thiết lập chặn egress và DNS riêng **trước khi khởi động** workload được khôi phục.
4. Ánh xạ Secret, ServiceAccount, storage class, PVC/PV, ConfigMap và các địa chỉ ngoài cluster sang nguồn **thử**; sao chép dữ liệu với quy trình an toàn và mã hóa.
5. Áp dụng resource ứng dụng và cho controller tạo Pod có kiểm soát; giữ CronJob, worker có side effect, email/queue consumer hoặc integration nguy hiểm ở trạng thái tắt cho tới khi kiểm tra được phụ thuộc.
6. Khôi phục database/volume và chạy kiểm tra dữ liệu; chỉ sau đó bật các luồng nghiệp vụ thử được cho phép.
7. Kiểm chứng endpoint, identity, chức năng, RPO/RTO và lưu kết quả.

Một ví dụ **namespace cách ly** trong cụm thử:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: dr-shop
  labels:
    purpose: disaster-recovery-drill
    environment: dr
```

Và một policy deny-egress sơ bộ để ngăn Pod phát traffic khi chưa mở đúng phụ thuộc:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: dr-deny-egress
  namespace: dr-shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Policy trên **không đủ để bảo đảm cách ly** và có thể chặn DNS/healthcheck cho tới khi bổ sung rule; nó chỉ có hiệu lực khi CNI thực thi NetworkPolicy. Trong DR, firewall/VPC/IAM vẫn phải chặn đích production. Chỉ mở egress tới DNS/resolver và dịch vụ giả lập đã được xác định, theo địa chỉ/selector/protocol thực của CNI. Đừng dùng rule `to: - {}` để tiện thử rồi quên đóng.

**Lưu ý về YAML restore:** không `kubectl apply` nguyên trạng object được xuất từ cluster nguồn nếu còn `metadata.uid`, `resourceVersion`, `managedFields`, `status`, `ownerReferences` trỏ UID cũ, `nodeName` ràng buộc node nguồn, `finalizers` của controller thiếu ở đích hoặc `spec.clusterIP`/`nodePort` xung đột. Công cụ restore chuẩn thường có cơ chế lọc/biến đổi những trường này; phải kiểm tra hành vi phiên bản công cụ được dùng. Không xóa mọi `finalizers` vô điều kiện vì có thể bỏ qua bảo vệ dữ liệu.

### Cách B: phục hồi cluster state từ snapshot etcd

Snapshot etcd chứa **Kubernetes API state**, bao gồm nhiều Secret và custom resources, nhưng **không tự bao gồm** dữ liệu trên volume, bucket hay database ngoài etcd. Khi xây **cluster thử độc lập** từ snapshot etcd của một cụm kubeadm, cần runbook cấp cluster để thiết lập etcd membership/cluster identity, control plane endpoint, PKI, encryption configuration, API server, kubelet và đường kết nối mới.

Không sao chép thư mục dữ liệu etcd đang chạy của production sang cluster thử hoặc restore đè lên thành viên production. Nếu muốn kiểm tra khả năng khôi phục etcd từ snapshot, phải chuẩn bị cluster/node cách ly, đối chiếu phiên bản công cụ `etcdutl`, cơ chế snapshot integrity và kế hoạch restore tương ứng kiến trúc *stacked etcd* hay *external etcd*. Với việc phục hồi vào cluster đang có controller/client theo dõi, revision và watch cache/informer cũng cần được xử lý theo tài liệu etcd/Kubernetes; không đổi revision tùy tiện.

**Các khác biệt cần phân biệt rõ:** khôi phục snapshot etcd cũ có thể mang theo certificate, ServiceAccount và endpoint/UID cũ ở mức object. Cụm thử cần **thay danh tính và endpoint** để không đồng thời cùng danh tính với production. Managed Kubernetes thường không cho truy cập etcd snapshot thô; hãy dùng cơ chế backup tài nguyên/volume và quy trình khôi phục do provider hỗ trợ.

## 6. Kiểm tra danh tính: ai đang gọi API và các hệ thống ngoài cluster?

Đây là cổng nghiệm thu quan trọng nhất khi restore sang môi trường mới. **Sao chép được Secret hoặc ServiceAccount không có nghĩa credential còn hợp lệ hoặc an toàn.** Phân tích theo các lớp:

| Danh tính hoặc credential | Rủi ro khi clone | Phép kiểm tra |
| --- | --- | --- |
| **Kubeconfig admin/client** | Server URL/CA cũ, chứng chỉ client bị ký bởi CA nguồn, nhầm context production | `kubectl --context dr-lab ...`, xác minh server, CA và quyền trong DR; không tái sử dụng admin key production |
| **ServiceAccount (SA)** | Tên SA tồn tại nhưng RBAC/automount hoặc projected token khác | Xem SA, RoleBinding/ClusterRoleBinding và thử đúng API với identity của SA trong DR |
| **Projected SA token** | Token bound với Pod, audience, issuer, thời hạn của cluster nguồn | Để kubelet/API server DR phát token mới, kiểm tra audience/issuer/expiry đúng hệ thống |
| **Cloud workload identity** | Annotation SA còn trỏ IAM role/project/account nguồn | Map sang IAM DR và trust relationship mới; kiểm tra chỉ quyền trên resource DR |
| **TLS certificate/CA** | Certificate không khớp SAN/issuer/trust của FQDN DR | Xem chứng chỉ thực tại endpoint và xác thực CA/hostname với client |
| **App Secret và external secret** | Password/API token nguồn gọi vào DB hoặc dịch vụ production | Thay bằng credential dành riêng DR; xác minh secret-store IAM và phiên bản khóa mã hóa |
| **KMS/envelope encryption** | Backup mã hóa nhưng DR không có quyền giải mã hoặc key đã bị xoay/xóa | Thử giải mã bằng quy trình được duyệt, không copy key trực tiếp lên Pod/log |

### RBAC và ServiceAccount

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get serviceaccount
kubectl --context "$CTX" -n "$NS" get role,rolebinding
kubectl --context "$CTX" get clusterrole,clusterrolebinding
kubectl --context "$CTX" -n "$NS" get pods -o wide

# Chỉ khi bạn được phép impersonate ServiceAccount để kiểm tra quyền.
kubectl --context "$CTX" auth can-i get configmaps \
  --namespace "$NS" \
  --as="system:serviceaccount:dr-shop:checkout"
kubectl --context "$CTX" auth can-i get secrets \
  --namespace "$NS" \
  --as="system:serviceaccount:dr-shop:checkout"
```

Phép `auth can-i` cho biết kết quả authorization cho thao tác đã chọn, **không chứng minh** token hiện hành của Pod đã hợp lệ hoặc workload chạy đúng. Khi kiểm thử impersonation, người gọi cần quyền `impersonate`; nếu bị `Forbidden` thì chưa thể kết luận SA có quyền hay không. RoleBinding tham chiếu namespace hoặc tên ServiceAccount cũ cần được ánh xạ lại sau khi đổi namespace. Đồng thời rà soát quyền `secrets`, `pods/exec`, `cluster-admin` và khả năng ghi hệ thống ngoài cluster; một restore dùng cluster-scoped RBAC của production có thể vô tình cấp quyền quá rộng.

### Chứng chỉ, issuer và token không thể mang nguyên sang DR

Kube-apiserver của cluster thử thường có endpoint, CA hoặc cấu hình `--service-account-issuer` riêng. Một token ServiceAccount có thời hạn và audience chỉ được chấp nhận khi issuer, chữ ký, audience và binding hợp lệ; sao chép token của Pod nguồn là không đúng quy trình. Nếu Secret mang token tĩnh cũ, cần nhận diện và thay thế bằng credential được phát hành đúng mục đích, không hiển thị giá trị token trong bài kiểm tra.

Tương tự, TLS cert cũ có thể có SAN `api.prod.example.com` nhưng endpoint thử là `api.dr.example.com`: kết nối TLS sẽ thất bại khi kiểm tra hostname, kể cả certificate chưa hết hạn. Không khắc phục bằng cách tắt TLS verification; thay certificate/CA trust hoặc dùng endpoint thử hợp lệ theo chính sách PKI.

## 7. Kiểm tra endpoint: Service, EndpointSlice, DNS, Ingress và TLS

Kubernetes Service có ba phần cần đối chiếu: **selector**, **port/targetPort** và **endpoint thực**. `clusterIP` của Service trong môi trường DR có thể khác production; client nội bộ nên dùng tên Service trong DNS thay vì hard-code IP. Nếu Service không có selector, EndpointSlice cần được tạo/quản lý theo cơ chế riêng, không tự xuất hiện chỉ vì object Service đã restore.

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get service -o wide
kubectl --context "$CTX" -n "$NS" describe service checkout
kubectl --context "$CTX" -n "$NS" get endpointslice \
  -l kubernetes.io/service-name=checkout -o wide
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" get ingress
```

Kiểm tra cụ thể: Service có chọn đúng nhãn Pod đã restore không, EndpointSlice có địa chỉ đúng Pod của **cluster DR** và điều kiện `ready` phù hợp không, target port có listener thực tế không, có session affinity hay policy định tuyến khác trước đây không. `kubectl get endpoints` có thể không thể hiện đầy đủ các trường hợp EndpointSlice mới hoặc nhiều endpoint; nên dựa vào EndpointSlice.

### Phân biệt hai con đường thử

1. **Pod → Pod IP/Service ClusterIP:** xác minh network CNI, NetworkPolicy, DNS và Service dataplane. Nếu Pod IP thông nhưng Service IP lỗi, xem EndpointSlice, kube-proxy hoặc CNI Service replacement.
2. **Client → Ingress/Gateway/LB:** xác minh listener, hostname, TLS SAN, secret TLS, load balancer và route tới đúng Service DR. Không trỏ record production về DR để thử; dùng subdomain thử hoặc kỹ thuật port-forward/đường private đã được phê duyệt.

Ví dụ chạy thử từ máy đã được cấp quyền vào cluster DR, tránh tạo public endpoint chỉ để kiểm tra:

```bash
# Terminal 1: kết nối tới Service của cụm thử.
kubectl --context dr-lab -n dr-shop port-forward svc/checkout 18080:8080

# Terminal 2: ví dụ chỉ đúng nếu ứng dụng hỗ trợ HTTP /health tại cổng 8080.
curl -fsS --max-time 10 http://127.0.0.1:18080/health
```

`kubectl port-forward` cần quyền RBAC và không kiểm thử toàn bộ Ingress/LB hoặc mọi quy tắc NetworkPolicy giống client thật. Đây chỉ là phép thử tầng ứng dụng **trong phạm vi an toàn**. Sau đó cần thử luồng DNS và route thực theo một endpoint thử đã cách ly. Ứng dụng có thể thiếu `curl`/`nslookup` trong image; lỗi thiếu công cụ không đồng nghĩa network hỏng.

### Phát hiện endpoint còn dính production

Tìm và review các **giá trị cấu hình không bí mật** có thể chứa hostname, URL, webhook, tên queue/bucket và địa chỉ DB. Không xuất toàn bộ Secrets ra terminal hoặc ticket. Các trường dễ bị bỏ sót gồm `env`, ConfigMap, Helm values, ExternalSecret, annotation của Ingress, webhook clientConfig, DNS operator, object storage endpoints và cấu hình operator. Với mỗi endpoint, ghi `trước khôi phục → endpoint DR → bằng chứng thực sự đang kết nối tới DR`.

Ví dụ kết quả mong đợi:

| Kết nối | Trạng thái DR đúng | Điều không được xảy ra |
| --- | --- | --- |
| `checkout` → `postgres` | DNS/service tới DB DR, role chỉ có quyền DB thử | Tên miền/cấu hình kết nối DB production còn hiệu lực |
| `checkout` → object storage | Bucket DR riêng, key có quyền hẹp | Upload hoặc xóa object vào bucket production |
| Ingress `checkout` | Hostname DR, certificate có SAN đúng DR, backend có endpoint Ready | Public DNS production chuyển sang DR hoặc dùng certificate sai SAN |
| Worker → queue | Queue thử và message giả lập | Consumer ghi nhận/ack message thật của production |
| Webhook callback | Mock receiver/HTTP sink dành cho DR | Gửi email, thanh toán hoặc callback tới đối tác thật |

## 8. Dữ liệu và các phụ thuộc dễ khiến restore “xanh giả”

### Database, transaction log và PersistentVolume

Pod StatefulSet có thể lên `Ready` nhưng database mới tạo là dữ liệu **rỗng** nếu PV không được phục hồi. Cũng có thể PVC ở DR vẫn mang `volumeHandle`, `claimRef`, topology/zone hoặc storage class từ cụm nguồn, khiến CSI gắn nhầm volume, không mount được, hoặc không khả thi trên account/region mới. Bản snapshot volume phải được restore hoặc copy theo cơ chế hỗ trợ của CSI/provider, với volume ID DR **mới** và quyền riêng.

Kiểm tra tài nguyên (chỉ metadata):

```bash
kubectl --context dr-lab -n dr-shop get pvc -o wide
kubectl --context dr-lab get pv
kubectl --context dr-lab get storageclass
kubectl --context dr-lab -n dr-shop get pods -o wide
kubectl --context dr-lab -n dr-shop get events --sort-by=.lastTimestamp
```

Sau đó kiểm thử dữ liệu qua giao diện ứng dụng hoặc database client **dành cho DR**: schema version, mốc bản ghi cuối cùng, số lượng/tổng kiểm soát (control totals), checksum, tính nhất quán khóa ngoại, transaction log/PITR, đọc và ghi dữ liệu giả lập. Không chạy kiểm thử ghi trên bản sao duy nhất chưa được bảo vệ nếu cần giữ trạng thái làm chứng cứ; tạo snapshot/clone phụ trước.

### Dependency ngoài Kubernetes

Các hệ thống nằm ngoài cluster thường **không** được sao lưu bởi backup tài nguyên Kubernetes: managed database, Redis, object storage, Kafka, DNS zone, IAM role, KMS key, container registry, external secret manager, monitoring backend và API đối tác. Kết nối “thành công” tới DB production là **lỗi cách ly**, không phải thành tích phục hồi.

Kiểm tra theo thứ tự:

1. **Đích:** Hostname, service discovery, bucket/topic/database và environment label có trỏ đúng DR không?
2. **Mạng:** CNI, Service, NetworkPolicy, routing/VPC/peering và firewall có cho phép đúng các luồng thử? Không dùng `0.0.0.0/0` hoặc tắt policy chỉ để test nhanh.
3. **Danh tính:** Secret, IAM role, ServiceAccount, OIDC audience, CA và TLS có phù hợp account/cluster DR?
4. **Phiên bản và schema:** Database driver, operator, CRD, schema migration, queue client có tương thích với dữ liệu backup?
5. **Ngữ nghĩa nghiệp vụ:** Read/write, idempotency, retry, scheduler/CronJob và side effect đã được mô phỏng đủ để kết luận chưa?

### Admission webhook, CRD và controller nền tảng

Một bản restore có thể bị chặn ngay ở API server do `ValidatingWebhookConfiguration` hoặc conversion webhook trỏ về Service **không tồn tại** trong cụm DR. Các operator còn có thể reconcile custom resources bằng cách tạo cloud asset thật nếu giữ IAM production. Cần dựng webhook/controller tương thích và kiểm tra endpoint nội bộ **trước khi phục hồi custom resources**. Không xóa webhook `failurePolicy` hoặc gỡ admission policy hàng loạt để “restore cho qua”; làm vậy khiến phép thử không còn đại diện cho môi trường mục tiêu và giảm bảo vệ.

## 9. Quy trình diễn tập có thể tái sử dụng

Sử dụng một **runbook với các cổng kiểm tra**. Các bước dưới đây có thể chuyển thành checklist CI/CD hoặc quy trình thao tác có phê duyệt, nhưng không nên tự động triển khai credential/secret production sang một namespace ngẫu nhiên.

```mermaid
flowchart TD
    A[Chọn scenario, RPO/RTO và backup] --> B[Kiểm tra checksum, dữ liệu và quyền truy cập]
    B --> C[Dựng cluster DR cách ly và network deny]
    C --> D[Cài CRD, operator, CNI/CSI và secret integration]
    D --> E[Ánh xạ danh tính, endpoint và storage]
    E --> F[Restore resource và dữ liệu ứng dụng]
    F --> G{Pod, PVC và controller khỏe?}
    G -->|Không| H[Sửa nguyên nhân và ghi lỗi]
    H --> G
    G -->|Có| I[Kiểm tra RBAC, TLS, DNS, Service và dependency]
    I --> J{Không còn kết nối production?}
    J -->|Không| K[Dừng traffic và sửa cách ly]
    K --> I
    J -->|Có| L[Thử nghiệp vụ, đối soát dữ liệu, đo RPO/RTO]
    L --> M[Chốt báo cáo, cleanup và cải thiện runbook]
```

### Giai đoạn 1 — Khởi tạo và khóa an toàn

Ghi rõ người chịu trách nhiệm, backup ID, thời điểm snapshot UTC, phiên bản công cụ backup/restore, cluster đích, cloud account và namespace mapping. Đảm bảo **không có tài nguyên DR đang trỏ production**. Bảo vệ secret/snapshot bằng IAM read-only hoặc quyền tối thiểu, mã hóa và retention. Xác minh các chính sách network/egress ở tầng cloud và namespace **trước** khi đưa Pod vào chạy.

### Giai đoạn 2 — Khôi phục theo thứ tự phụ thuộc

Xác minh CRD/operator/webhook và StorageClass trước; tiếp theo namespace/RBAC/SA/ConfigMap/Secrets đã được xử lý an toàn; sau đó PVC/DB và manifest workload; cuối cùng bật Service, Ingress, CronJob, consumer và tích hợp ngoại vi theo thứ tự đã phê duyệt. Với công cụ như Velero, xem **restore phase, warnings/errors, item actions và logs**; trạng thái lệnh hoàn tất không chứng minh volume hoặc database đã đủ dữ liệu.

### Giai đoạn 3 — Xác minh runtime, danh tính và endpoint

```bash
CTX=dr-lab
NS=dr-shop

kubectl --context "$CTX" -n "$NS" get deploy,sts,job,cronjob
kubectl --context "$CTX" -n "$NS" get pods -o wide
kubectl --context "$CTX" -n "$NS" get pvc
kubectl --context "$CTX" -n "$NS" get svc,ingress
kubectl --context "$CTX" -n "$NS" get endpointslice
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" get events --sort-by=.lastTimestamp
```

Sau các lệnh tổng quan, đối chiếu selector/endpoint chi tiết, thử TLS qua FQDN DR, thực hiện phép thử authorization được phép, truy vấn dữ liệu đã đối soát và xác minh tất cả outbound requests đi tới mock/backend DR. Nếu Pod `Pending`, xem `kubectl describe pod`; nếu Pod `CrashLoopBackOff`, đọc logs và events, không khắc phục bằng cách bỏ readiness hoặc nới RBAC quá mức.

### Giai đoạn 4 — Nghiệm thu và kết thúc

Ghi RPO/RTO thực đo, những lớp chưa restore được, số phiên bản backup, kết quả đối soát dữ liệu và chức năng. Đảm bảo không có side effect ngoài cụm thử; lưu log/ảnh chụp **đã loại bỏ thông tin nhạy cảm**. Hủy resource DR theo thứ tự phù hợp với CSI/PV reclaim policy và thời hạn giữ bằng chứng; xác minh cloud load balancer, volume, bucket, snapshot, token, IAM role và DNS record phát sinh đã được thu hồi khi cần.

## 10. Các tình huống thực hành

### Tình huống A — Pod chạy nhưng Service không có endpoint

**Bối cảnh:** Restore Deployment `checkout` và Service `checkout` vào namespace `dr-shop`; cả hai object tồn tại, nhưng `kubectl get endpointslice -l kubernetes.io/service-name=checkout` không có endpoint Ready. `curl` qua Service timeout.

**Phân tích:** Service selector có thể còn nhãn version/instance của môi trường nguồn; Pod mới đã đổi nhãn, readiness chưa đạt hoặc `targetPort` sai. Cũng có thể Pod chưa được scheduler đặt vì PVC chưa gắn. Không kết luận do hỏng backup chỉ từ một lỗi kết nối.

**Khắc phục:** So sánh `spec.selector` của Service với `metadata.labels` của Pod DR, Pod `Ready` và `EndpointSlice.conditions.ready`, rồi thử listener đúng target port từ Pod được phép. Sửa manifest ở nguồn quản lý, xác minh endpoint Ready và test request qua Service DR; không thay Service trỏ thẳng IP Pod tạm thời như giải pháp lâu dài.

### Tình huống B — Secret đã restore nhưng ứng dụng bị `401`

**Bối cảnh:** Pod chạy, Secret/ServiceAccount đều tồn tại nhưng ứng dụng gọi API server hoặc external secret store bị `Unauthorized`. Trước restore, cùng manifest chạy bình thường ở production.

**Phân tích:** Token gắn với issuer/audience/cluster hoặc Pod nguồn có thể không hợp lệ ở DR; service account annotation trỏ IAM role production hoặc external secret access chưa được cấp cho DR. Credential hợp lệ không tự động có đúng RBAC ở cluster mới.

**Khắc phục:** Kiểm tra danh tính Pod thực tế, ServiceAccount, RoleBinding, token/issuer (không in token), IAM trust, audience và SecretProvider/external secret configuration. Cấp credential thử mới với quyền tối thiểu rồi kiểm thử cả API được phép và bị từ chối. Không copy private key hoặc đặt `cluster-admin` để che giấu lỗi.

### Tình huống C — Restore thành công nhưng ghi vào database thật

**Bối cảnh:** Deployment DR start và trả `200 OK`, nhưng `DATABASE_URL` trong ConfigMap vẫn là endpoint production. Bài test tạo một bản ghi giả; bản ghi xuất hiện trong DB thật.

**Phân tích:** Đây là **thất bại nghiêm trọng của cách ly**, dù ứng dụng chạy. RPO/RTO không có ý nghĩa nếu kiểm thử xâm nhập hệ thống nguồn. NetworkPolicy ở namespace có thể chưa được plugin thực thi hoặc firewall vẫn cho phép kết nối.

**Khắc phục:** Dừng workload/traffic thử gây side effect, xử lý sự cố theo quy trình, khoanh quyền credentials, xác minh tác động lên dữ liệu thật và thông báo chủ sở hữu. Trước khi chạy lại, áp firewall/IAM deny ở hạ tầng, đổi `DATABASE_URL` tới DB thử, thay credentials và dùng dữ liệu giả lập. Thêm kiểm tra tự động chặn domain/bucket/role production vào preflight.

### Tình huống D — PVC Bound nhưng dữ liệu không khớp RPO

**Bối cảnh:** StatefulSet lên Ready với PVC mới, restore dashboard báo Completed. Tuy nhiên, bảng đơn hàng thiếu nhiều giao dịch hơn ngưỡng RPO 15 phút.

**Phân tích:** Có thể snapshot volume cũ hơn backup Kubernetes resources, database chưa replay WAL/PITR, snapshot không application-consistent, hoặc dữ liệu nằm ở managed DB ngoài cluster mà không được backup cùng kế hoạch. `PVC Bound` không khẳng định đúng thời điểm dữ liệu.

**Khắc phục:** Đối chiếu UTC snapshot, transaction log, điểm checkpoint và control totals theo business timestamp. Phục hồi từ nguồn backup đúng hoặc điều chỉnh chiến lược capture dữ liệu có đồng bộ thời điểm; chỉ nghiệm thu khi dữ liệu ứng dụng đạt tiêu chí RPO đã thỏa thuận.

### Tình huống E — Ingress lên IP mới nhưng TLS không hợp lệ

**Bối cảnh:** Ingress DR có load balancer riêng và Service endpoint Ready nhưng client kiểm thử HTTPS báo `x509: certificate is valid for ... not ...` hoặc `unknown authority`.

**Phân tích:** TLS Secret còn certificate của hostname nguồn; hoặc CA nội bộ mới chưa được client trust, hoặc DNS/route đang tới một LB khác. Đây là vấn đề **danh tính endpoint**, không đơn thuần là Pod readiness.

**Khắc phục:** Xác nhận FQDN và LB IP thuộc DR, đọc SubjectAltName/issuer của certificate đang được endpoint phát, cấp certificate DR với SAN đúng, cập nhật trust bundle và kiểm tra TLS verification **bật**. Không dùng `curl -k` như điều kiện nghiệm thu.

## 11. Checklist nghiệm thu diễn tập

| Trục nghiệm thu | Phép kiểm tra bắt buộc | Kết quả đạt |
| --- | --- | --- |
| **Nguồn backup** | Backup ID, timestamp, tính toàn vẹn, key giải mã và phạm vi | Có nguồn khôi phục được, biết giới hạn, không cần truy cập bí mật ngoài phê duyệt |
| **Cách ly** | VPC/firewall, DNS, IAM, egress, CronJob và cloud side effects | Không còn đường ghi nhầm production; test chỉ tương tác đích DR/mocks |
| **Kubernetes API** | Namespace, CRD/operator, resource versions, controller status | Object hợp lệ, không lỗi webhook/admission, reconcile hoạt động |
| **Pod và capacity** | Pod Ready/Available, scheduling, CNI, CSI, PVC | Workload có tài nguyên và Pod phục hồi đủ số lượng cần thiết |
| **Danh tính** | ServiceAccount, RBAC, token issuer/audience, cloud IAM, Secret/KMS, CA | Credential đúng môi trường, quyền tối thiểu và không dùng key production |
| **Endpoint** | Service/EndpointSlice, DNS, port, Ingress/Gateway/LB, TLS SAN/trust | Client tới đúng service DR, HTTPS hợp lệ, không trỏ production |
| **Phụ thuộc** | DB/PV/bucket/queue, schema, network, secret store, webhook | Đủ dữ liệu và kết nối theo mục tiêu, không phát side effect ngoài ý muốn |
| **Nghiệp vụ** | Read/write test data, checksum/control totals, queue/idempotency | Luồng chính hoạt động, dữ liệu nhất quán và kiểm chứng được |
| **RPO/RTO** | Mốc UTC restore, data recovery point, thời gian nghiệm thu | Đạt mục tiêu đã thống nhất hoặc có gap được ghi rõ |
| **Đóng diễn tập** | Báo cáo, logs đã ẩn bí mật, cleanup tài nguyên và quyền | Có bằng chứng, khuyến nghị cải thiện và không để lại tài nguyên rủi ro |

### Sai lầm phổ biến

- **“Có file backup là đủ.”** Chưa chứng minh file còn đọc được, key còn giải mã được, schema tương thích hoặc dữ liệu phục hồi chính xác.
- **“Snapshot etcd chứa toàn bộ dữ liệu ứng dụng.”** Etcd lưu API state; dữ liệu trên PV và dịch vụ ngoài cluster cần kế hoạch riêng.
- **“Namespace DR không thể tác động production.”** DNS, IAM, token và endpoint cấu hình sai vẫn có thể gây side effect thật.
- **“Secret/SA object đã restore thì authentication chắc chắn thành công.”** Issuer, audience, CA, cloud trust và RBAC thay đổi theo cụm.
- **“Service có ClusterIP nghĩa là đã có backend.”** Phải kiểm tra EndpointSlice, readiness, selector và đường định tuyến.
- **“Bỏ xác thực TLS cho tiện kiểm thử.”** Làm mất khả năng phát hiện lỗi SAN/CA, vốn là phần cốt lõi của bài diễn tập.
- **“Restore tool báo Completed là đáp ứng RTO/RPO.”** Phải đo thời gian tới giao dịch nghiệp vụ thật sự thành công và đối soát điểm dữ liệu.
- **“Chỉ cần thử một lần.”** Backup format, image, API, CSI, credential và dependencies thay đổi; diễn tập cần định kỳ sau những thay đổi quan trọng.

### Câu hỏi tự kiểm tra

1. Vì sao snapshot etcd không đủ để phục hồi ứng dụng có dữ liệu database trên PV hoặc managed database?
2. Bạn cần dựng những ranh giới nào trước khi mở workload phục hồi trong cụm thử?
3. Khi Service object tồn tại nhưng không có EndpointSlice Ready, phải kiểm tra các trường/điều kiện nào?
4. Vì sao projected ServiceAccount token và kubeconfig của cụm nguồn không nên sao chép nguyên sang cụm DR?
5. `PVC Bound` có chứng minh RPO đạt hay không? Cần thêm những bằng chứng nào?
6. Restore `Ingress` với hostname/certificate production có thể dẫn đến lỗi TLS và rủi ro vận hành gì?
7. Vì sao phải kiểm tra CRD/operator và admission webhook trước khi restore custom resources?
8. Nếu ứng dụng DR có thể ghi vào DB production, bạn đánh giá diễn tập thành công hay thất bại, và làm gì tiếp?
9. RTO nên đo tới thời điểm `kubectl apply` thành công hay tới khi giao dịch nghiệp vụ được nghiệm thu? Giải thích.

### Tài liệu tham khảo chính thức

- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/): snapshot/restore etcd, tác động tới Kubernetes API state.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, binding, reclaim policy và đặc điểm volume.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Service, selector, EndpointSlice và định tuyến.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ranh giới egress/ingress và giới hạn thực thi theo CNI.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính workload, token và RBAC.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): loại Secret và các giới hạn bảo mật khi lưu/phục hồi.
- [Velero — Restore Reference](https://velero.io/docs/main/restore-reference/): hành vi khôi phục tài nguyên Kubernetes và lưu ý theo phiên bản công cụ.
