# Thu hồi tài nguyên thực hành và tổng hợp bằng chứng vận hành

Một bài thực hành Kubernetes chưa thật sự hoàn tất khi ứng dụng trả về HTTP 200 hoặc Deployment đã rollout thành công. Sau khi thử Pod, Service, Ingress/Gateway, PVC, RBAC và autoscaling, cluster có thể còn **resource đang tính phí, quyền truy cập không còn cần thiết, địa chỉ IP/LB, dữ liệu lưu trữ, Secret hoặc custom resource**. Xóa nhầm các thành phần dùng chung còn nguy hiểm hơn việc để lại tài nguyên lab: cả cluster có thể mất chức năng định tuyến, lưu trữ hoặc điều phối.

Vì vậy, bước cuối của một lab không phải chỉ là `kubectl delete namespace ...`. Người vận hành cần **kiểm kê, xác định quyền sở hữu, ghi bằng chứng trước khi xóa, thu hồi theo quan hệ phụ thuộc, kiểm tra kết quả thực tế và lưu báo cáo có thể đối chiếu**. Cách làm này áp dụng trực tiếp cho công việc production: decommission một ứng dụng, kết thúc môi trường review, thu hồi tài nguyên thử nghiệm sau release hoặc kết thúc một diễn tập sự cố.

Bài thuộc chương **Thực hành tổng hợp** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó kết nối Pod, Deployment, Service, networking, storage, scheduling, RBAC, autoscaling và quan sát hệ thống theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn**.

> **Phạm vi của bài:** Đây là hướng dẫn thực hành, không phải kết quả đã chạy trên một cluster thật. Tên namespace, ứng dụng, controller và địa chỉ ở dưới đều là ví dụ. Không thực hiện lệnh xóa khi chưa xác nhận đúng context, quyền sở hữu và chính sách dữ liệu của môi trường.

## 1. Mục tiêu và tiêu chí nghiệm thu

Sau bài học, bạn có thể:

- Xác định phạm vi tài nguyên của một bài lab bằng namespace, manifest/GitOps, label, UID, ownerReferences và chứng cứ tạo lập.
- Phân biệt tài nguyên **namespaced**, **cluster-scoped**, tài nguyên do controller sinh ra và tài nguyên **bên ngoài Kubernetes**.
- Thu thập bằng chứng về tình trạng ứng dụng trước khi dọn: Deployment, Pod, Service/EndpointSlice, Ingress hoặc Gateway/HTTPRoute, autoscaling, storage, Events và request thật.
- Lập thứ tự thu hồi an toàn cho route, workload, phụ thuộc, volume, namespace và tài nguyên hạ tầng.
- Đánh giá trường hợp **không được xóa**: dữ liệu PVC/PV chưa backup, CRD dùng chung, controller còn quản lý tài nguyên, node đang bảo trì, finalizer chưa xử lý, hoặc namespace không độc quyền.
- Xác nhận không còn tài nguyên lab, không còn endpoint công bố hoặc chi phí ngoài ý muốn, đồng thời không làm ảnh hưởng tài nguyên dùng chung.
- Viết biên bản có timeline, lệnh kiểm chứng, kết quả mong đợi/thực tế, thay đổi, blocker và bằng chứng hậu kiểm.

**Điều kiện PASS** của lab:

1. Có danh sách tài nguyên **trước thu hồi**, kèm nguồn xác định sở hữu và ảnh hưởng nếu xóa.
2. Có bằng chứng ứng dụng đã được kiểm thử trước khi dọn (hoặc ghi rõ vì sao không thể kiểm thử).
3. Các tài nguyên được phép xóa biến mất đúng phạm vi; các tài nguyên cần giữ còn nguyên.
4. Với PVC, snapshot, LoadBalancer hoặc dịch vụ cloud, đã xác nhận **trạng thái dữ liệu và hạ tầng**, không chỉ output của `kubectl delete`.
5. Có báo cáo hậu kiểm với thời điểm, context, bằng chứng và các khoản tồn đọng được giao người chịu trách nhiệm.

Không thể gọi là PASS chỉ vì namespace báo `NotFound` trong khi một PersistentVolume `Retain`, load balancer/cloud IP hoặc database vẫn chưa được đối soát.

## 2. Mô hình thực hành và giới hạn sở hữu

Giả sử trước đó bạn đã triển khai ứng dụng web trong namespace riêng `k8s-publish-lab`, gồm:

- Deployment `web-echo` với hai Pod chạy nginx;
- Service `web` kiểu `ClusterIP`;
- **Một trong hai**: Ingress `web` hoặc Gateway `web-gateway` cùng HTTPRoute `web-route`;
- Secret `web-tls` nếu có thử HTTPS;
- Có thể có ConfigMap, ServiceAccount, NetworkPolicy, HPA, PDB và các tài nguyên thử nghiệm khác;
- Không mặc định ứng dụng này có PVC. Nếu bạn mở rộng lab có PVC, phải xử lý riêng phần lưu trữ.

**Đây là mô hình giả định**, không phải lời khẳng định các tài nguyên đã tồn tại trên cluster của bạn. Trước khi dọn, cần kiểm tra danh sách thực tế. Nếu bài học trước dùng namespace khác, thay **toàn bộ** tên trong lệnh bằng namespace đó và kiểm tra người sở hữu.

### 2.1. Sơ đồ quan hệ tài nguyên

```mermaid
flowchart TD
    USER["Client / DNS"] --> EDGE["Ingress / Gateway data plane"]
    EDGE --> ROUTE["Ingress hoặc HTTPRoute"]
    ROUTE --> SVC["Service web"]
    SVC --> EPS["EndpointSlice"]
    EPS --> POD["Pod của Deployment web-echo"]
    DEP["Deployment"] --> RS["ReplicaSet"] --> POD
    HPA["HPA (nếu có)"] -. "điều chỉnh replicas" .-> DEP
    PDB["PDB (nếu có)"] -. "giới hạn eviction tự nguyện" .-> POD
    POD --> PVC["PVC / PV (nếu có)"]
    ROUTE -. "do class/controller xử lý" .-> SHARED["IngressClass / GatewayClass / controller dùng chung"]
    EDGE --> CLOUD["LoadBalancer / DNS / IP / firewall ngoài cluster"]
```

Điểm cần hiểu: **xóa route của lab** không có nghĩa bạn được xóa controller/class dùng chung. **Xóa Deployment** thường làm các ReplicaSet/Pod do nó sở hữu bị garbage collector dọn theo cơ chế Kubernetes, nhưng Service, HPA, PDB, ConfigMap, Secret, PVC hoặc tài nguyên ngoài Kubernetes có thể còn. Không coi mọi đường nối trong sơ đồ là ownerReference hoặc automatic garbage collection.

### 2.2. Bốn nhóm quyền sở hữu

| Nhóm | Ví dụ | Quyết định mặc định |
| --- | --- | --- |
| **Lab-owned, namespaced** | Deployment `web-echo`, Service `web`, Ingress `web`, HTTPRoute `web-route`, Secret `web-tls` do bạn tạo riêng. | Có thể thu hồi theo manifest/đối tượng chính xác sau khi xác nhận owner và retention. |
| **Lab-owned nhưng có dữ liệu/trạng thái bền vững** | PVC riêng, VolumeSnapshot, Secret chứa khóa, database test. | **Dừng** cho đến khi biết giữ/xóa dữ liệu, đã có backup nếu cần và xác nhận hậu quả. |
| **Dùng chung hoặc cluster-scoped** | IngressClass, GatewayClass, CRD, StorageClass, CSI driver, Ingress/Gateway controller, ClusterRole, node. | **Không xóa** trong cleanup namespace lab nếu không có ủy quyền rõ ràng và kế hoạch toàn cluster. |
| **Bên ngoài Kubernetes** | Cloud LoadBalancer, public IP, DNS record, firewall rule, bucket, database managed. | Đối chiếu owner, billing và API của provider; xóa Kubernetes object không luôn đủ. |

Một label như `app.kubernetes.io/part-of=k8s-learning-lab` rất hữu ích cho inventory, nhưng **label không tự chứng minh quyền sở hữu**. Người khác có thể dùng chung namespace hoặc gắn nhãn giống nhau; cần kết hợp Git/IaC, manifest, thời điểm tạo, ticket lab, annotation và xác nhận từ đội nền tảng.

## 3. Quy tắc an toàn trước mọi lệnh thay đổi

### 3.1. Kiểm tra đúng context và môi trường

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i get namespaces
kubectl auth can-i delete deployments -n k8s-publish-lab
kubectl auth can-i delete services -n k8s-publish-lab
```

Lệnh `can-i` trả lời về **quyền API**, không chứng minh bạn **được tổ chức cho phép** xóa đối tượng đó. Hãy xác nhận cluster là lab/staging hay production, maintenance window, người phê duyệt và namespace có thật sự chỉ thuộc bài thực hành không.

Nếu dùng nhiều kubeconfig/context, có thể thêm `--context CONTEXT_DA_XAC_MINH` vào mỗi lệnh. Không đặt `--all-namespaces` vào lệnh xóa; `-A` trong bài chỉ dùng để **đọc/kiểm kê**, khi RBAC cho phép.

### 3.2. Xác minh namespace và nhãn

```bash
kubectl get namespace k8s-publish-lab --show-labels
kubectl get namespace k8s-publish-lab -o yaml
kubectl get resourcequota,limitrange -n k8s-publish-lab
```

Đọc `metadata.name`, `uid`, thời điểm tạo, labels/annotations, `status.phase` và chính sách quota. **UID hữu ích** để phát hiện namespace cùng tên bị xóa rồi tạo lại: cùng tên không có nghĩa cùng đối tượng.

Nếu namespace không tồn tại, không chạy lại `kubectl delete namespace` rồi gọi là xong. Cần kiểm tra nó đã bị dọn trước đó, còn tài nguyên cluster-scoped/cloud hay không và có bằng chứng lịch sử phù hợp không.

### 3.3. Các thao tác bị cấm theo mặc định trong lab

- Không dùng `kubectl delete all --all -A`, không xóa mọi namespace hoặc “xóa hết resource cho sạch”.
- Không xóa `IngressClass`, `GatewayClass`, `CustomResourceDefinition`, `StorageClass`, namespace hệ thống, controller, CSI/CNI hoặc RBAC cluster-wide chỉ vì đã thử chúng.
- Không chạy `kubectl delete node`, `drain`, `uncordon` hoặc tháo taint trên node nếu đây không phải tài nguyên/hành động được giao và chưa có xác nhận trạng thái bảo trì.
- Không xóa PVC/PV/VolumeSnapshot khi chưa biết mức giữ dữ liệu, reclaim policy và chủ sở hữu.
- Không ép xóa Pod/namespace bằng `--force --grace-period=0` hay gỡ finalizer thủ công để vượt một lệnh đang kẹt.
- Không gỡ controller/operator trước khi xử lý CR có finalizer, conversion webhook và dữ liệu cần bảo tồn.
- Không xóa một tài nguyên được GitOps/Helm quản lý bằng tay mà bỏ qua **source of truth**: bộ điều khiển có thể tạo lại hoặc prune tiếp tài nguyên.

Nếu bất kỳ điều kiện nào chưa rõ, trạng thái đúng là **BLOCKED / NEEDS_REVIEW**, không phải cố xóa để hoàn tất checklist.

## 4. Thu thập bằng chứng **trước** khi dọn

Thứ tự quan trọng: nhiều bằng chứng biến mất khi Deployment/Pod/Ingress bị xóa. Nên thu thập trạng thái vận hành và request thật **trước**, sau đó mới chuyển sang lệnh xóa.

### 4.1. Tạo mốc thời gian và định danh phiên kiểm chứng

```bash
# Lệnh ví dụ trên shell có date -u
date -u +"%Y-%m-%dT%H:%M:%SZ"
kubectl config current-context
kubectl get namespace k8s-publish-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.metadata.creationTimestamp}{"\n"}'
```

Ghi thêm tên người thực hiện hoặc ID automation (theo chính sách bảo mật), mã change/ticket, mục đích lab và cluster identifier được phép lưu. Timestamp nên thống nhất **UTC** và kèm timezone nếu báo cáo dùng giờ địa phương.

### 4.2. Chụp inventory workload và đối tượng Namespaced

```bash
kubectl get deployment,replicaset,pod -n k8s-publish-lab -o wide
kubectl get service,endpointslice,ingress -n k8s-publish-lab -o wide
kubectl get configmap,secret,serviceaccount -n k8s-publish-lab
kubectl get networkpolicy,hpa,pdb -n k8s-publish-lab
kubectl get job,cronjob -n k8s-publish-lab
kubectl get pvc -n k8s-publish-lab -o wide
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

Một số resource sẽ trả `No resources found`, hoặc `Forbidden` nếu tài khoản không có quyền. Lỗi `Forbidden` **không chứng minh** tài nguyên vắng mặt; ghi rõ giới hạn quyền trong biên bản. Không export nội dung Secret hoặc biến môi trường chứa credential ra báo cáo công khai.

Nếu cluster hỗ trợ Gateway API:

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gateway,httproute -n k8s-publish-lab -o wide
```

Nếu có extension khác, xác định CRD rồi **đọc đúng kind**; không nghĩ `kubectl get all` liệt kê hết CR. Nếu `Gateway`/`HTTPRoute` không tồn tại ở API Server, lệnh cuối có thể lỗi: ghi rõ nhánh Gateway không được cài/không sử dụng, thay vì tự thêm CRD để cho lệnh chạy.

### 4.3. Kiểm tra trạng thái Deployment, Pod và Service

```bash
kubectl get deployment web-echo -n k8s-publish-lab
kubectl describe deployment web-echo -n k8s-publish-lab
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get service web -n k8s-publish-lab -o yaml
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
```

Với ứng dụng mẫu 2 replica, kỳ vọng `READY 2/2`, Pod `Ready`, Service `web` có selector khớp và EndpointSlice có backend phù hợp. Trong báo cáo, ghi **giá trị quan sát thực tế**, không ghi “PASS” chỉ vì `kubectl get` trả exit code 0.

Nếu cần chứng minh Service hoạt động và cluster cho phép port-forward, ở terminal A:

```bash
kubectl port-forward -n k8s-publish-lab service/web 18080:80
```

Ở terminal B:

```bash
curl -i --max-time 10 http://127.0.0.1:18080/
```

Đây là phép thử đường **Service/backend** qua kết nối debug. Nó không chứng minh Ingress/Gateway hoặc Internet/public DNS hoạt động.

### 4.4. Thu thập bằng chứng Ingress hoặc Gateway

Nếu lab dùng Ingress:

```bash
kubectl get ingress web -n k8s-publish-lab -o yaml
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingressclass
```

Nếu lab dùng Gateway API:

```bash
kubectl get gateway web-gateway -n k8s-publish-lab -o yaml
kubectl get httproute web-route -n k8s-publish-lab -o yaml
kubectl get gatewayclass
```

Đối với HTTPRoute, quan sát `status.parents[].conditions` (như `Accepted`, `ResolvedRefs`). Đối với Gateway, xem `Accepted`, `Programmed`, listener conditions và `status.addresses` khi implementation cung cấp. **Conditions được chấp nhận không thay thế bài kiểm tra request thực tế**.

Khi đã biết `ENTRY_HOST_OR_IP` thực sự là địa chỉ Ingress/Gateway dataplane và endpoint lab đang phục vụ HTTP:

```bash
curl -i --max-time 10 \
  -H 'Host: demo.example.test' \
  http://ENTRY_HOST_OR_IP/
```

Nếu dùng HTTPS, phải kiểm tra hostname dùng cho **SNI**, chứng chỉ, CA và DNS; chỉ thay HTTP Host header không sửa được lỗi certificate. Ghi response code, thời gian, hostname, route/backend và **tóm tắt** response sau khi loại bỏ cookie/token/PII. `ENTRY_HOST_OR_IP` là placeholder; không chạy nguyên văn.

### 4.5. Ghi bằng chứng rollout, sự kiện và tài nguyên

```bash
kubectl rollout status deployment/web-echo \
  -n k8s-publish-lab --timeout=120s
kubectl rollout history deployment/web-echo -n k8s-publish-lab
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

Nếu Metrics Server có sẵn:

```bash
kubectl top pod -n k8s-publish-lab --containers
```

`kubectl top` chỉ là một lát cắt thời điểm, không chứng minh ứng dụng ổn định suốt vòng đời lab. Nếu có dashboard, lấy thêm xu hướng CPU/RAM, restarts, lỗi HTTP, latency, GC hoặc HPA events theo mục tiêu bài. Event của Kubernetes có retention hữu hạn và không phải nhật ký kiểm toán dài hạn; thu thập trước khi đối tượng bị xóa.

## 5. Kiểm kê những thứ `kubectl get all` không cho bạn thấy

Lệnh `kubectl get all -n NAMESPACE` có phạm vi tài nguyên được liệt kê khá hạn chế và **không phải một phép liệt kê toàn bộ resource**. Một namespace có thể trông “trống” theo lệnh này nhưng vẫn còn Secret, ConfigMap, PVC, NetworkPolicy, RoleBinding, custom resource hoặc finalizer.

### 5.1. Danh sách cần kiểm tra riêng

| Nhóm | Ví dụ | Vì sao cần đọc trước khi xóa? |
| --- | --- | --- |
| Workload | Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod lẻ | Có thể tiếp tục tạo Pod/ghi dữ liệu; Job/CR có tác động ngoài cluster. |
| Network | Service, Ingress, Gateway, HTTPRoute, NetworkPolicy | Có thể còn công bố LB/DNS hoặc network rule; controller dùng chung không được xóa. |
| Config/identity | ConfigMap, Secret, ServiceAccount, Role, RoleBinding | Có thể chứa credential/giấy phép hoặc cấp quyền không còn cần thiết. |
| Availability/scaling | HPA, PDB | Có thể tiếp tục thay replica hoặc chặn eviction nếu workload còn. |
| Storage | PVC, PV, VolumeSnapshot, VolumeSnapshotContent | Có data, reclaim/deletion policy và chi phí lưu trữ không nhất thiết mất khi xóa namespace. |
| API extensions | CRD, CR, operator, admission/conversion webhook | Xóa CRD lan tới tất cả CR của kind trên toàn cluster; finalizer có thể giữ việc xóa. |
| Node/platform | Node cordon/taint, IngressClass, GatewayClass, StorageClass, ClusterRole | Thường dùng chung nhiều team; không thuộc phạm vi cleanup ứng dụng lab. |
| External/cloud | Load balancer, public IP, DNS, object storage, database, firewall | Không thể kết luận đã được dọn chỉ từ kết quả Kubernetes API. |

### 5.2. Phát hiện resource không nằm trong danh sách thường dùng

Khi cần hiểu các loại tài nguyên namespaced mà cluster đang cung cấp:

```bash
kubectl api-resources --namespaced=true --verbs=list -o name
kubectl api-resources --namespaced=false --verbs=list -o name
```

Danh sách này là **API discovery**, không tự xác nhận các instance đang tồn tại hoặc bạn có quyền list tất cả. Không viết script tự động xóa mọi kind do discovery trả về; nhiều API do operator/nhà cung cấp sở hữu và có semantics đặc biệt. Dùng discovery để **bổ sung inventory có chọn lọc**, phối hợp với manifest/Helm/GitOps và controller owner.

### 5.3. Bằng chứng sở hữu cho từng đối tượng

Với một resource nghi ngờ thuộc lab:

```bash
kubectl get deployment web-echo -n k8s-publish-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\n"}'
kubectl get deployment web-echo -n k8s-publish-lab \
  --show-labels
kubectl describe deployment web-echo -n k8s-publish-lab
```

Kiểm tra `metadata.ownerReferences`, labels/annotations, nguồn Git/Helm và người chịu trách nhiệm. Đối với child Pod/ReplicaSet do Deployment tạo, **UID của owner** giúp phân biệt với một Deployment trùng tên đã được tạo lại.

Nếu resource chưa xác định owner, đánh dấu **REVIEW**, không đưa vào danh sách delete chỉ vì tên chứa `lab` hoặc `demo`.

## 6. Phân loại dữ liệu trước khi thu hồi storage

**Đây là cổng quyết định bắt buộc** nếu lab có PVC, snapshot hoặc database. Ngay cả dữ liệu thử nghiệm cũng có thể chứa dữ liệu cần chứng minh trong báo cáo, hoặc đã trở thành đầu vào cho một bài lab khác.

### 6.1. Đọc reclaim/retention policy

```bash
kubectl get pvc -n k8s-publish-lab -o wide
kubectl get pv -o wide
kubectl get storageclass

# Thay PVC_NAME và PV_NAME bằng đối tượng đã xác nhận thuộc lab
kubectl get pvc PVC_NAME -n k8s-publish-lab -o yaml
kubectl get pv PV_NAME -o yaml
```

Những điểm cần ghi:

- PVC thuộc namespace nào? Có do StatefulSet/volumeClaimTemplates hoặc operator quản lý không?
- PV nào đang `Bound` với claim đó? `persistentVolumeReclaimPolicy` là `Delete` hay `Retain`?
- Có `VolumeSnapshot`, bản backup database hoặc WAL/PITR nào cần giữ?
- Storage là CSI volume nào, có phụ thuộc zone/account/KMS hoặc controller khác không?
- Tài liệu lab và owner yêu cầu **xóa hẳn dữ liệu**, **giữ dữ liệu**, hay **chưa quyết định**?

Với `Delete`, xóa PVC và giải phóng PV **có thể dẫn đến xóa volume thực trên backend** theo provisioner; việc dọn có thể bất đồng bộ. Với `Retain`, PV có thể chuyển sang `Released` và dữ liệu backend còn, cần owner quản lý/tái sử dụng theo quy trình. **Không suy ra “đã xóa dữ liệu” từ việc PVC không còn.**

StatefulSet còn có chính sách giữ/xóa PVC liên quan tới việc scale hoặc xóa StatefulSet ở các phiên bản hỗ trợ; không mặc định xóa StatefulSet luôn xóa PVC, hay luôn giữ PVC.

### 6.2. Quyết định theo ba trạng thái

| Trạng thái dữ liệu | Quyết định thao tác | Tiêu chí kiểm chứng |
| --- | --- | --- |
| **Giữ** để phục hồi hoặc dùng cho lab khác | Không xóa PVC/PV/snapshot nếu runbook retention chưa phê duyệt. Nếu phải di chuyển, dùng backup/migration có kiểm chứng. | Dữ liệu/backup còn truy cập được, owner và kỳ hạn lưu được ghi. |
| **Xóa** theo chính sách, đã được phê duyệt | Xóa đúng các đối tượng lab theo thứ tự của controller/CSI; đối chiếu resource backend sau khi hoàn tất. | PVC/PV, snapshot và volume cloud được xử lý đúng; không còn billing ngoài kế hoạch. |
| **Chưa rõ** hoặc không có quyền kiểm chứng | **BLOCKED: DATA_RETENTION_UNCONFIRMED**. | Người chịu trách nhiệm chấp thuận retention/backup trước khi tiếp tục. |

Không dùng `kubectl delete pvc --all` hoặc `kubectl delete pv --all` trong lab. Cả hai đều có nguy cơ phá dữ liệu không thuộc phạm vi.

### 6.3. Snapshot không thay thế backup hoàn chỉnh

VolumeSnapshot chỉ bảo vệ phần dữ liệu trên volume theo khả năng CSI/backend; không tự bảo đảm ứng dụng nhất quán, không lưu toàn bộ Secret, Kubernetes manifests, dữ liệu object storage hay queue. Nếu cần chứng minh khả năng phục hồi, phải có **restore test** dữ liệu và chức năng nghiệp vụ phù hợp.

Nếu có custom resource do operator quản lý database, **xóa CR** có thể khiến operator xóa cả PVC hoặc cloud database. Xóa **CRD** có thể xóa toàn bộ CR thuộc kind ấy trên cluster. Không dọn CRD hoặc operator dùng chung trong một lab chỉ vì không còn sử dụng một CR.

## 7. Lập kế hoạch thu hồi theo thứ tự phụ thuộc

Một kế hoạch nên có người phê duyệt, mục tiêu dữ liệu, thứ tự, lệnh xóa chính xác và điều kiện dừng. Không cần xóa cả namespace nếu nhiều nhóm đang dùng chung nó.

```mermaid
flowchart TD
    A["Preflight: context + ownership"] --> B["Capture evidence: workload + route + request"]
    B --> C{"Có dữ liệu / resource chia sẻ?"}
    C -->|"Chưa xác minh"| STOP["BLOCKED: review retention / owner"]
    C -->|"Đã xác minh"| D["Tạm dừng GitOps/automation theo runbook"]
    D --> E["Ngắt công bố: Ingress/HTTPRoute thuộc lab"]
    E --> F["Xóa Gateway riêng nếu owned; workload / Service"]
    F --> G["Dọn config, HPA, PDB, RBAC namespaced chính xác"]
    G --> H{"PVC / snapshot / cloud resource có thể xóa?"}
    H -->|"Không"| KEEP["Ghi retention + owner, không phá dữ liệu"]
    H -->|"Có"| I["Dọn đúng storage resource, kiểm tra backend"]
    I --> J["Kiểm tra còn tài nguyên/finalizer/cloud bill"]
    KEEP --> J
    J --> K{"Namespace là lab-owned độc quyền?"}
    K -->|"Có, không còn dữ liệu cần giữ"| L["Xóa namespace sau xác nhận"]
    K -->|"Không"| M["Giữ namespace; kiểm tra chỉ tài nguyên lab"]
    L --> N["Báo cáo hậu kiểm"]
    M --> N
```

**Về thứ tự thực tế:** nếu workload còn xử lý giao dịch/ghi vào database, phải dừng nhận request và hoàn tất thao tác flush/backup bằng quy trình ứng dụng trước khi xóa Pod hoặc PVC. Việc xóa route trước thường giúp ngừng traffic mới, nhưng không tự bảo đảm các kết nối đang xử lý, background job hay queue consumer đã dừng. Cần graceful shutdown và kiểm chứng theo loại workload.

### 7.1. Matrix quyết định thu hồi

| Đối tượng giả định | Owner | Xử lý dự kiến | Điều kiện trước | Cách chứng minh |
| --- | --- | --- | --- | --- |
| Ingress `web` **hoặc** HTTPRoute `web-route` | Lab | Xóa trước để ngừng nhận route lab. | Đã ghi request/status, không có tenant khác dùng chung route. | Object không còn; request Host không đi vào ứng dụng lab sau khi controller đồng bộ. |
| Gateway `web-gateway` | Lab, nếu lab được phép tạo riêng | Xóa sau HTTPRoute. | Không có HTTPRoute khác tham chiếu Gateway. | Gateway object hết; địa chỉ dataplane nếu riêng được giải phóng theo controller. |
| IngressClass/GatewayClass/controller | Nền tảng | **Giữ.** | Không thuộc lab. | Class/controller vẫn hoạt động cho ứng dụng khác. |
| Deployment `web-echo` | Lab | Xóa khi đã kết thúc quan sát. | Không còn request/job cần phục vụ; đã lưu logs/Events cần thiết. | Deployment/ReplicaSet/Pod của lab đã biến mất. |
| Service `web` | Lab | Xóa sau khi ngừng công bố. | Không còn consumer được phép phụ thuộc. | Không còn Service/EndpointSlice do nó quản lý. |
| Secret `web-tls` | Lab, nếu do lab tự tạo | Xóa khi không còn sử dụng và đã xác minh nguồn cấp lại. | Không chứa credential của nhóm khác; không còn Gateway/Ingress tham chiếu. | Secret lab không còn; không lộ key trong báo cáo. |
| HPA/PDB/NetworkPolicy/ServiceAccount/RoleBinding | Lab nếu đã tạo riêng | Thu hồi theo danh sách chính xác. | Không shared giữa ứng dụng; đã ghi evidence. | Không còn các object thuộc lab. |
| PVC/PV/snapshot | Cần xác minh | **Giữ hoặc xóa riêng theo retention.** | Backup, reclaim/deletion policy, quyền và approval. | Tài nguyên và bytes storage đúng quyết định. |
| Namespace `k8s-publish-lab` | Lab nếu tạo riêng, độc quyền | Xóa **cuối cùng** khi an toàn. | Không còn resource/data cần giữ và không có owner khác. | Namespace `NotFound`, không còn external residual được giao. |

## 8. Thực hành thu hồi **có chọn lọc** một ứng dụng web

Các lệnh phần này chỉ là **kịch bản mẫu**. Hãy áp dụng thủ công theo inventory đã xác nhận. Không chạy cả hai nhánh Ingress và Gateway nếu chỉ dùng một. Không xóa nếu manifest đang được GitOps/Helm quản lý mà bạn chưa cập nhật nguồn quản lý.

### Bước 1: Khóa phạm vi và thông báo dừng dịch vụ thử

Ghi lại context, namespace, các object đúng tên/UID và danh sách người sử dụng. Thông báo kết thúc lab, bảo đảm không có request/Job quan trọng đang xử lý. Nếu dùng GitOps, cập nhật cấu hình nguồn hoặc áp dụng cơ chế tạm dừng sync/prune được tổ chức hỗ trợ để tài nguyên không bị tái tạo.

Lưu **bằng chứng trước**: Pod Ready, route status, Service EndpointSlice, kết quả `curl`. Nếu một bước không đạt, vẫn ghi “FAIL trước cleanup” thay vì xóa để che mất dấu vết.

### Bước 2: Gỡ route ở **một** nhánh

Nếu đã dùng Ingress và xác minh Ingress `web` là của lab:

```bash
kubectl delete ingress web -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get ingress web -n k8s-publish-lab --ignore-not-found
```

Nếu đã dùng Gateway API và cả HTTPRoute/Gateway do lab sở hữu:

```bash
kubectl delete httproute web-route -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get httproute web-route -n k8s-publish-lab --ignore-not-found

# Chỉ xóa Gateway nếu do lab tạo riêng, không có route khác dùng chung
kubectl delete gateway web-gateway -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get gateway web-gateway -n k8s-publish-lab --ignore-not-found
```

**Chú ý:** việc object bị xóa khỏi API không chứng minh controller đã thu hồi xong listener, cloud LB, public IP hoặc DNS. Kiểm tra controller/Gateway status trong giới hạn có thể, địa chỉ provider và thời gian đồng bộ. Nếu Gateway dùng chung do đội nền tảng quản lý, **chỉ xóa HTTPRoute của lab**, không xóa Gateway.

### Bước 3: Xóa workload và Service của lab

Sau khi chắc chắn không còn người dùng hoặc giao dịch cần xử lý:

```bash
kubectl delete deployment web-echo -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl delete service web -n k8s-publish-lab \
  --wait=true --timeout=120s

kubectl get deployment web-echo -n k8s-publish-lab --ignore-not-found
kubectl get service web -n k8s-publish-lab --ignore-not-found
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web
```

Lệnh `--wait=true` yêu cầu chờ deletion của object được chọn, **không bảo đảm** mọi child/controller/cloud resource đã hoàn tất cleanup. Nếu Pod còn `Terminating`, kiểm tra `finalizers`, grace period, kubelet/node health và controller thay vì ép `--force`. Với Deployment, garbage collection có thể mất thời gian; xác minh ReplicaSet/Pod do UID Deployment ấy tạo đã được xử lý.

Lệnh `kubectl get ... --ignore-not-found` không in gì khi resource không tồn tại. Nên ghi rõ **NotFound/absent** vào báo cáo, không coi output trống là bằng chứng duy nhất; đối chiếu object UID, Events và các hệ thống bên ngoài liên quan.

### Bước 4: Dọn những object phụ chỉ khi xác nhận đã tạo

Ví dụ nếu lab có Secret `web-tls` và bạn đã kiểm tra nó không dùng chung:

```bash
kubectl get secret web-tls -n k8s-publish-lab --ignore-not-found
kubectl delete secret web-tls -n k8s-publish-lab \
  --ignore-not-found
```

Tương tự, nếu chính lab tạo ConfigMap, HPA, PDB, ServiceAccount, Role hoặc NetworkPolicy, xóa bằng **kind/name chính xác** hay manifest nguồn được kiểm soát. Không dùng `delete --all` theo namespace chia sẻ. Không xóa default ServiceAccount, controller RBAC hoặc Secret do nền tảng cấp nếu không thuộc quyền sở hữu.

Nếu có HPA còn lại, nó có thể cố điều chỉnh `scale` cho target đã mất; cleanup cần đưa HPA/target vào cùng danh sách. Nếu có PDB còn lại, nó có thể phản ánh trạng thái gián đoạn cũ; cleanup có thể xóa khi xác nhận không có workload khác dùng selector ấy.

### Bước 5: Xử lý storage và external resource **theo quyết định dữ liệu**

Nếu inventory cho thấy không có PVC/snapshot/database của lab, ghi **N/A — not created** và không chạy lệnh xóa storage. Nếu có:

1. Đọc PVC/PV/VolumeSnapshot và policy trước; ghi UID, volume handle ở nơi bảo mật và owner.
2. Xác định mức nhất quán backup, snapshot retention, mã hóa/KMS, yêu cầu RPO/RTO và thời gian lưu trữ.
3. Khi retention phê duyệt **giữ**, ghi owner và cơ chế quản lý tiếp; **không xóa namespace** nếu chưa có kế hoạch chuyển quyền sở hữu/khôi phục các resource namespaced cần giữ.
4. Khi retention phê duyệt **xóa**, thực hiện lệnh do runbook storage/DB hỗ trợ với tên cụ thể, rồi kiểm tra backend volume/snapshot/cloud ID không còn hoặc còn đúng hạn lưu.
5. Nếu CSI/controller thất bại hoặc PV `Released`, tiếp tục đối soát với provider; không tự sửa finalizer/reclaimPolicy để che vấn đề.

**Đây là điểm dừng an toàn:** Không đưa ví dụ `kubectl delete pvc ...` mặc định vì việc xóa có thể phá dữ liệu không phục hồi được. Chỉ chạy thao tác phá hủy storage sau khi đã xác định loại dữ liệu và chính sách được phê duyệt.

### Bước 6: Cân nhắc namespace cuối cùng

Nếu `k8s-publish-lab` được tạo độc quyền cho bài, không còn dữ liệu/resource cần giữ và đã kiểm tra resource khác trong namespace, có thể thu hồi namespace:

```bash
# Kiểm kê bổ sung trước khi xóa namespace
kubectl get all -n k8s-publish-lab
kubectl get configmap,secret,serviceaccount,role,rolebinding \
  -n k8s-publish-lab
kubectl get pvc,networkpolicy,hpa,pdb -n k8s-publish-lab

# CHỈ sau khi đã xác nhận namespace thuộc lab và mọi owner/retention
kubectl delete namespace k8s-publish-lab \
  --wait=true --timeout=180s
kubectl get namespace k8s-publish-lab --ignore-not-found
```

Việc liệt kê ở đây chưa bao phủ hết các CR: nếu có operator/Gateway API hoặc custom resource, phải kiểm tra theo API discovery và manifest tương ứng **trước lệnh xóa namespace**. Xóa namespace sẽ tác động tới mọi tài nguyên namespaced, kể cả resource còn bị ẩn do thiếu quyền list.

Nếu namespace thuộc nhóm khác hoặc được chia sẻ, **giữ namespace** và chỉ xóa những object cụ thể đã xác nhận của lab. Không “chuyển tên” hoặc recreate namespace để vượt quyền sở hữu.

## 9. Hậu kiểm: chứng minh cleanup đã đạt mục tiêu

### 9.1. Đối chiếu Kubernetes API

Nếu namespace được giữ lại:

```bash
kubectl get deployment web-echo -n k8s-publish-lab --ignore-not-found
kubectl get service web -n k8s-publish-lab --ignore-not-found
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web
```

Đọc riêng Ingress **hoặc** Gateway/HTTPRoute tương ứng với nhánh đã dùng, kiểm tra Secret/config/HPA/PDB/RBAC lab. Nếu namespace đã bị xóa, có thể kiểm tra:

```bash
kubectl get namespace k8s-publish-lab --ignore-not-found
```

**Không nên tiếp tục gọi lệnh liệt kê tài nguyên trong namespace đã mất rồi diễn giải `namespace not found` như từng resource đã được kiểm chứng độc lập.** Chứng minh tài nguyên đã dọn bằng inventory, sự kiện xóa, trạng thái hạ tầng và báo cáo xuyên suốt.

### 9.2. Kiểm tra endpoint và DNS/LB

Sau khi route bị xóa và controller đồng bộ:

- Request `Host: demo.example.test` đến điểm vào cũ không được trả về **ứng dụng lab** nữa.
- Nếu điểm vào dùng chung, proxy/Gateway có thể trả `404`, `421` hoặc response từ default route; mã HTTP cụ thể không cố định.
- Nếu điểm vào thuộc riêng Gateway/Ingress lab, controller/cloud provider có thể cần thời gian giải phóng listener/LB/IP; kiểm tra cả API provider hoặc bảng tài nguyên quản lý.
- DNS record có thể còn do quản lý ngoài Kubernetes, hoặc client còn DNS cache; cần owner hạ tầng xác nhận xử lý.
- Không xóa hoặc ngừng controller dùng chung để làm request lab thất bại: điều đó ảnh hưởng dịch vụ khác.

Nếu đã dùng TLS Secret lab, xác nhận certificate/key được xử lý theo chính sách, không còn phụ thuộc nào tham chiếu Secret. Không lưu private key trong bằng chứng.

### 9.3. Kiểm tra storage và chi phí

Với các PVC/PV/snapshot/DB/cloud resource đã ghi trong inventory:

| Câu hỏi hậu kiểm | Bằng chứng cần có |
| --- | --- |
| PVC đã biến mất theo kế hoạch? | Object Kubernetes và UID/claim cụ thể không còn, hoặc đã chuyển quyền lưu giữ. |
| PV dùng `Delete` hay `Retain`? | Reclaim policy trước xóa, tình trạng PV sau xóa và trạng thái volume thực ở backend. |
| VolumeSnapshot đã được xử lý đúng? | Snapshot/VolumeSnapshotContent và snapshot backend theo `deletionPolicy`/retention. |
| LoadBalancer/IP có còn tính phí? | Provider resource ID/status, owner/cost tags, billing hoặc báo cáo kiểm kê sau khoảng chờ. |
| Dữ liệu cần giữ còn khôi phục được? | Backup/restore test, owner, location, KMS key và kỳ hạn retention. |
| Operator/cloud resource có bị mồ côi? | External ID, audit/control-plane logs, inventory backend và owner quyết định. |

Hậu kiểm cloud có thể trễ do API/billing cập nhật bất đồng bộ. Ghi **PENDING_VERIFICATION** với owner và hạn kiểm tra, không tuyên bố “không còn chi phí” khi chưa có bằng chứng.

### 9.4. Kiểm tra tài nguyên dùng chung còn khỏe

Một cleanup tốt không chỉ xóa đúng; nó còn **không phá hỏng hệ thống còn lại**. Đối chiếu trạng thái Ingress/Gateway controller, CSI/StorageClass, node, namespace hệ thống và những dịch vụ liên quan **trong phạm vi quyền và tác động đã được phê duyệt**. Không khởi chạy kiểm thử gây tải cao hoặc quét toàn cluster chỉ để “chắc chắn” nếu môi trường không cho phép.

Nếu lab từng cordon node, thêm taint hoặc thay NetworkPolicy/ClusterRole, phải có **bản ghi cấu hình trước thay đổi** để hoàn tác đúng. Không uncordon node theo suy đoán: node có thể đã được người khác cách ly để bảo trì. Việc sửa lại node là một change riêng nếu trạng thái ownership không còn rõ.

## 10. Khi cleanup thất bại: điều tra thay vì ép xóa

### 10.1. Namespace kẹt `Terminating`

**Dấu hiệu:** `kubectl delete namespace` báo chờ lâu hoặc timeout.

**Nguyên nhân có thể:** CR mang finalizer chưa được controller xử lý, API discovery lỗi vì extension/webhook, PVC/VolumeAttachment chưa được dọn, controller không còn hoạt động hoặc còn resource bị chặn xóa.

**Điều tra:**

```bash
kubectl describe namespace k8s-publish-lab
kubectl get namespace k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

Đọc `status.conditions` của namespace, đặc biệt các lý do liên quan discovery, remaining resources và finalizers. Tiếp tục tìm loại resource đang tồn tại bằng API discovery và controller logs phù hợp.

**Không** sửa thẳng `spec.finalizers` của Namespace bằng thao tác finalize chỉ để làm Namespace biến mất. Việc ép finalization có thể để lại resource mồ côi, đặc biệt khi CRD/controller đã hỏng.

### 10.2. Pod không chịu biến mất

**Dấu hiệu:** Deployment đã xóa nhưng Pod ở `Terminating`.

**Điều tra:** Pod có `deletionTimestamp`, finalizer hay không; kubelet/node có `Ready`; runtime/storage detach có hoạt động; Pod có `terminationGracePeriodSeconds` dài hoặc process không kết thúc; ownerReferences có đúng không.

Nếu node mất kết nối, force delete Pod ở API có thể làm mất dấu trong khi process/volume ở node cũ chưa thực sự dừng. Với workload stateful, còn có nguy cơ **hai writer** nếu khởi tạo thay thế quá sớm. Hành động cưỡng bức cần runbook phù hợp, không nằm trong cleanup mặc định.

### 10.3. Resource bị GitOps hoặc Helm tạo lại

**Dấu hiệu:** Xóa Service/Ingress xong một lúc sau lại xuất hiện.

**Nguyên nhân:** Source of truth vẫn khai báo object; GitOps reconciler, Helm controller hoặc operator tự đưa cluster về trạng thái mong muốn.

**Hướng xử lý:** Xác định đúng ứng dụng/release và nguồn manifest; thay đổi hoặc suspend/prune theo quy trình tổ chức, kiểm tra UID mới để phân biệt object tái tạo. Không lặp `kubectl delete` vô hạn hoặc xóa bộ điều khiển nền tảng.

### 10.4. Xóa CR nhưng bị finalizer chặn

**Dấu hiệu:** CR có `deletionTimestamp`, `finalizers` và mãi không hoàn tất.

**Nguyên nhân:** Operator cần dọn cloud resource, snapshot hoặc external database nhưng bị thiếu quyền, backend lỗi hoặc operator đã bị uninstall.

**Hướng xử lý:** Kiểm tra cleanup contract, controller logs, backup và retention; khi phù hợp khôi phục controller tương thích để xử lý finalizer. Không gỡ finalizer mù quáng vì có thể để dữ liệu/credential mồ côi.

### 10.5. PVC xóa rồi nhưng volume cloud vẫn còn

**Dấu hiệu:** PVC `NotFound`, nhưng PV `Released` hoặc provider vẫn có disk.

**Nguyên nhân:** PV `Retain`, CSI provisioner chậm/lỗi, finalizer của PV, resource đã bị orphan, hoặc policy cloud giữ volume.

**Hướng xử lý:** Đối chiếu PV UID, storage handle, reclaimPolicy, CSI logs và owner cloud. Chỉ xóa disk/volume ở backend sau khi xác định đúng resource và dữ liệu được phép phá hủy.

### 10.6. Ingress hoặc Gateway biến mất nhưng LB/IP còn

**Dấu hiệu:** Resource Kubernetes bị xóa, song cloud console còn load balancer/public IP hoặc DNS record.

**Nguyên nhân:** Controller/provisioner bất đồng bộ, cấu hình retention, finalizer, mapping owner sai hoặc LB được tạo độc lập ngoài Kubernetes.

**Hướng xử lý:** Tìm owner bằng tags/annotations và resource ID, kiểm tra controller/provisioner health, xác nhận hạ tầng dùng chung hay thuộc lab. Không xóa LB chỉ vì hostname giống tên lab; có thể nhiều route/tenant cùng sử dụng.

### 10.7. Thiếu quyền kiểm tra phần còn lại

**Dấu hiệu:** `kubectl get pv` hoặc đọc ClusterRole/CRD báo `Forbidden`.

**Hướng xử lý:** Ghi nhận phạm vi RBAC, gửi yêu cầu kiểm chứng đến nhóm quản trị; không tự xin `cluster-admin` hoặc suy đoán resource đã được dọn. Một biên bản đúng phải phản ánh **bằng chứng hiện có và phần chưa kiểm chứng**, thay vì tuyên bố thành công tuyệt đối.

## 11. Mẫu báo cáo bằng chứng vận hành

Một báo cáo thực hành tốt phải trả lời: **đã làm gì, ở đâu, lúc nào, vì sao, trạng thái trước/sau ra sao, ai chịu trách nhiệm với phần chưa xong?**

### 11.1. Mẫu biên bản ngắn

```markdown
# Báo cáo thu hồi Kubernetes lab

## Thông tin
- Mã lab/change: <ID>
- Cluster/context: <CONTEXT_DA_XAC_MINH>
- Namespace/UID: <NAMESPACE> / <UID>
- Người thực hiện: <OWNER_OR_AUTOMATION>
- Thời gian UTC bắt đầu/kết thúc: <UTC_START> / <UTC_END>
- Mục tiêu: Thu hồi tài nguyên lab, giữ/xóa dữ liệu theo chính sách

## Phạm vi và quyết định dữ liệu
| Resource kind/name | Namespace | Owner | Giữ/xóa | Lý do | Bằng chứng |
|---|---|---|---|---|---|
| Deployment/web-echo | k8s-publish-lab | Lab | Xóa | Kết thúc lab | <ref> |
| Service/web | k8s-publish-lab | Lab | Xóa | Không còn backend | <ref> |
| Ingress/web HOẶC HTTPRoute/web-route | k8s-publish-lab | Lab | Xóa | Ngừng công bố | <ref> |
| IngressClass/GatewayClass | cluster | Platform | Giữ | Dùng chung | <ref> |
| PVC/volume (nếu có) | <scope> | <owner> | <decision> | <retention> | <ref> |

## Bằng chứng trước thu hồi
- Deployment Ready / desired: <ACTUAL>
- Service/EndpointSlice: <BACKEND_COUNT_AND_STATUS>
- Ingress/Gateway conditions: <STATUS_OR_NA>
- HTTP/TLS smoke test: <TIME, HOST, STATUS, EXPECTED_BACKEND>
- HPA/PDB/Events/metrics: <SUMMARY_OR_NA>

## Timeline thao tác
| Thời gian UTC | Hành động | Đối tượng chính xác | Kết quả | Log/evidence ref |
|---|---|---|---|---|
| <T1> | Xóa route lab | <KIND/NAME> | <RESULT> | <REF> |
| <T2> | Xóa workload/service | <KIND/NAME> | <RESULT> | <REF> |
| <T3> | Xác minh storage/cloud | <RESOURCE_IDS> | <RESULT> | <REF> |

## Bằng chứng sau thu hồi
- Lab resources trong API: <ABSENT/RETAINED/BLOCKED>
- Namespace: <DELETED/RETAINED/TERMINATING>
- Endpoint của lab: <NOT_ROUTED/UNVERIFIED>
- PV/PVC/snapshot/cloud cost: <CLEAN/RETAINED/PENDING>
- Shared controller/nodes: <UNAFFECTED/UNVERIFIED>

## Kết luận
- STATUS: PASS / PARTIAL / BLOCKED
- Các điều kiện chưa xác nhận: <NONE_OR_LIST>
- Rủi ro/tồn đọng: <RISK>
- Owner/hạn xử lý: <WHO/WHEN>
- Liên kết nguồn bằng chứng đã được biên tập bảo mật: <REFS>
```

**Chú ý:** Khối Markdown trên chỉ là *template*, không phải kết quả đã quan sát. Không điền số replica, mã HTTP hoặc trạng thái cloud theo kỳ vọng thay vì bằng chứng. Mọi log/ảnh/command output cần có thời gian, cluster context và cơ chế lưu trữ đáng tin cậy.

### 11.2. Ví dụ bảng trước/sau (giả định)

| Chỉ số | Trước cleanup (giả định) | Sau cleanup (mục tiêu) | Kết luận cần có bằng chứng |
| --- | --- | --- | --- |
| Deployment `web-echo` | 2/2 Ready | Không tồn tại | Đối chiếu API và UID. |
| Service `web` | ClusterIP + EndpointSlice 2 backend | Service và backend của lab không còn | Không nhầm với Service tên khác. |
| Ingress `web` **hoặc** HTTPRoute `web-route` | Accepted/rule phục vụ Host lab | Object không còn; Host không vào app lab | Kiểm tra proxy/controller thực. |
| Namespace lab | Active | Deleted **nếu độc quyền và không còn data** | Không ép finalize, không ảnh hưởng nhóm khác. |
| PVC/PV | Không có hoặc có dữ liệu thử | Theo chính sách retention được phê duyệt | Cần chứng cứ storage backend khi có. |
| Cloud LB/IP | Có thể được tạo hoặc dùng chung | Theo ownership, chi phí không còn ngoài dự kiến | Cần đối soát provider, có thể bất đồng bộ. |

Để đánh giá học viên, không chấm điểm bằng việc “xóa nhiều tài nguyên nhất”. Chấm dựa trên khả năng phân biệt tài nguyên cần giữ/xóa, bằng chứng rõ ràng, quy trình an toàn và phần tồn đọng được giao xử lý.

## 12. Bảo mật và tính tin cậy của bằng chứng

### 12.1. Không xuất thông tin nhạy cảm không cần thiết

Lệnh `kubectl get secret -o yaml` có thể chứa dữ liệu mã hóa base64 **không phải mã hóa bảo mật thực sự**; việc đưa output lên ticket/chat có thể làm lộ credential. Tương tự, output của CR, Deployment hoặc Pod đôi khi chứa token trong env, tên endpoint nội bộ, đường dẫn certificate hoặc dữ liệu khách hàng.

Nguyên tắc thu thập:

- Lưu tên object, namespace, UID, resourceVersion, status, timestamps khi cần; giới hạn phần `spec` nhạy cảm.
- Chụp log/Events ở mức vừa đủ và biên tập access token, cookie, private key, database URL có mật khẩu, PII trước khi chia sẻ.
- Nếu lưu lại output đầy đủ trong hệ thống nội bộ, áp dụng RBAC, encryption, retention và audit phù hợp.
- Không để heap dump, database snapshot, Secret hoặc private key trong thư mục báo cáo công khai.
- Ghi công cụ/phiên bản và phương pháp kiểm tra để người khác có thể tái lập mà không cần dùng credential của bạn.

### 12.2. Bằng chứng phải phân biệt “không tồn tại” và “không có quyền”

`NotFound` từ Kubernetes API, `Forbidden` do RBAC, API discovery lỗi, timeout do control plane, và kết quả rỗng vì label selector sai là **những tình huống khác nhau**. Không quy hết thành “resource đã xóa”. Nếu kết quả không chắc chắn, ghi điều kiện quan sát và hạn chế xác minh.

### 12.3. Lưu timeline và nguyên nhân thay đổi

Một báo cáo đáng tin có thể giúp khôi phục khi cần:

1. Ai và công cụ nào xóa đối tượng?
2. Đã kiểm tra resource UID/namespace trước khi delete chưa?
3. Đã quyết định giữ/xóa data theo policy nào?
4. Controller/GitOps có tạo lại object sau delete không?
5. Có cần restore gì từ backup? Bản backup nào và đã kiểm chứng chưa?
6. Có cảnh báo vận hành hoặc chi phí nào chưa được đóng?

Không chỉnh sửa lịch sử sự kiện để “đạt PASS”. Nếu phát hiện cleanup làm hỏng tài nguyên khác, ghi rõ sự cố, ảnh hưởng và bước khôi phục hoặc chuyển giao.

## 13. Bài thực hành đánh giá

### Bài A: Namespace còn nhiều tài nguyên không hiện ở `get all`

Bạn chạy `kubectl get all -n k8s-publish-lab` và thấy `No resources found`. Tuy nhiên, `kubectl get pvc` vẫn trả một claim, `kubectl get secret` vẫn có TLS Secret và Gateway API còn một HTTPRoute.

**Câu hỏi:** Được phép xóa namespace ngay không? Cần ghi bằng chứng gì?

**Đáp án định hướng:** Chưa. Phải xác minh PVC/data retention, Secret ownership, HTTPRoute và có tenant/namespace owner khác không. `get all` không phải inventory đầy đủ. Chỉ xóa namespace nếu nó thuộc lab độc quyền, đã xử lý toàn bộ resource/CR và retention hợp lệ; báo cáo phải phân loại từng đối tượng.

### Bài B: Route đã biến mất nhưng vẫn truy cập ứng dụng qua IP

Bạn xóa Ingress `web`. Request qua hostname lab không còn match route, nhưng một Service `LoadBalancer` còn xuất hiện trên cloud console.

**Câu hỏi:** Có thể đánh dấu cleanup PASS không?

**Đáp án định hướng:** Chưa. Xác định LoadBalancer thuộc riêng lab hay shared/controller; tra resource ID/owner và policy nhà cung cấp. Chỉ xóa LB riêng thuộc lab nếu có quyền, sau đó xác minh IP/cost. Không xóa LB dùng chung để biến một request thành thất bại.

### Bài C: PVC có reclaim policy `Delete` nhưng cần giữ dữ liệu

StatefulSet thử nghiệm dùng PVC chứa dữ liệu quan trọng cho bài kế tiếp. PV liên quan có `persistentVolumeReclaimPolicy: Delete`. Người vận hành muốn `kubectl delete pvc` cho gọn.

**Câu hỏi:** Hậu quả có thể là gì và quyết định đúng?

**Đáp án định hướng:** Xóa PVC có thể kích hoạt deletion volume backend, làm mất dữ liệu. Dừng và xác nhận retention, backup/restore, ownership và quy trình chuyển giao. Không sửa reclaimPolicy hoặc xóa theo suy đoán; phải có runbook storage phù hợp và bằng chứng dữ liệu còn truy cập được.

### Bài D: Cleanup không kết thúc vì finalizer

Namespace đang `Terminating`, còn custom resource có finalizer của operator đã bị gỡ.

**Câu hỏi:** Vì sao `--force` hoặc gỡ namespace finalizer là phản ứng nguy hiểm? Bước điều tra nào phù hợp?

**Đáp án định hướng:** Nó có thể bỏ qua cleanup cần thiết, tạo orphaned resource và che dấu dữ liệu cloud. Đọc namespace conditions, CR/finalizer/owner và log/controller history, xem external IDs và retention. Khôi phục controller tương thích nếu phù hợp hoặc xử lý thủ công có phê duyệt.

### Bài E: Xác định phạm vi sở hữu giữa các nhóm

Một namespace `team-shared` chứa Deployment `web-echo` của lab và Service `payments` của nhóm khác. Cùng IngressClass và GatewayClass được dùng bởi nhiều namespace. Học viên đề nghị xóa namespace và IngressClass.

**Câu hỏi:** Cần thu hồi tài nguyên thế nào?

**Đáp án định hướng:** Chỉ xóa các object thuộc lab bằng kind/name hoặc manifest nguồn đã xác nhận; giữ namespace và class/controller dùng chung. Sau đó đối chiếu Deployment/Service lab, route, Secret và cloud resource riêng. Không mở rộng scope vì muốn cleanup nhanh.

### Bài F: Viết kết luận có trách nhiệm

Sau khi xóa toàn bộ object lab khỏi Kubernetes, cloud provider vẫn hiển thị một disk `Released` cần xác minh owner. Bạn không có quyền đọc billing.

**Câu hỏi:** Ghi `STATUS=PASS` hay `PARTIAL`?

**Đáp án định hướng:** Ghi **PARTIAL / PENDING_VERIFICATION**, kèm disk ID/UID được phép lưu, rủi ro chi phí/dữ liệu, owner đội storage và hạn xác minh. Không tuyên bố dọn sạch hạ tầng khi chưa có quyền/bằng chứng.

## 14. Checklist cuối cùng

- [ ] Đã xác nhận đúng cluster/context, namespace/UID, người phê duyệt và owner.
- [ ] Đã phân biệt resource lab với resource chia sẻ hoặc cluster-scoped.
- [ ] Đã ghi thời điểm UTC, trạng thái Deployment/Pod, Service/EndpointSlice, route, logs/Events và request thật trước khi xóa.
- [ ] Đã kiểm kê các kind ngoài `kubectl get all`, kể cả Secret, RBAC, NetworkPolicy, PVC và CR khi có.
- [ ] Đã xác nhận GitOps/Helm/operator không tự tạo lại resource ngoài ý muốn.
- [ ] Đã xác định data retention, PV reclaim policy, snapshot/backup và external resource ownership trước thao tác có thể phá dữ liệu.
- [ ] Đã gỡ Ingress hoặc HTTPRoute của lab; không xóa Gateway/controller/Class dùng chung.
- [ ] Đã thu hồi Deployment, Service và phụ thuộc lab bằng kind/name chính xác.
- [ ] Đã kiểm tra Pod/EndpointSlice, finalizers và resource còn lại theo scope thay vì mặc định xóa namespace.
- [ ] Nếu xóa namespace, đã chứng minh namespace độc quyền, không còn dữ liệu cần giữ và resource cleanup hoàn tất.
- [ ] Đã đối chiếu LB/IP/DNS, PVC/PV/snapshot/cloud storage và các khoản billing còn cần xử lý.
- [ ] Đã xác nhận hạ tầng/controller/node được dùng chung vẫn ở trạng thái an toàn.
- [ ] Đã viết báo cáo trước/sau, timeline thao tác, bằng chứng, kết luận và owner cho mọi tồn đọng.
- [ ] Đã biên tập credential/PII/log nhạy cảm và lưu bằng chứng theo chính sách bảo mật.

## 15. Tài liệu tham khảo

- [Kubernetes — Namespace](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): phạm vi đối tượng và giới hạn namespace.
- [Kubernetes — Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/): ownerReferences, dependent objects và propagation policy.
- [Kubernetes — Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/): cơ chế trì hoãn xóa và cleanup.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC, PV, reclaim policy và vòng đời volume.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): Ingress/IngressClass và controller.
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/): Gateway, HTTPRoute và cấu hình định tuyến.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/): CRD/CR và trách nhiệm của controller.

**Ghi nhớ:** Lab Kubernetes chỉ thật sự kết thúc khi **đã kiểm chứng dịch vụ, xác nhận phạm vi sở hữu, thu hồi đúng tài nguyên, bảo vệ dữ liệu cần giữ và lưu bằng chứng vận hành có thể đối chiếu**. Mục tiêu không phải làm cho mọi lệnh `kubectl get` trả trống, mà là giữ cluster **an toàn, kiểm soát được chi phí, không mất dữ liệu ngoài ý muốn và có thể giải thích chính xác mỗi thao tác**.
