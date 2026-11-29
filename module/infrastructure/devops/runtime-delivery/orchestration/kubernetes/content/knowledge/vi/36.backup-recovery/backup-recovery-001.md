# Phân biệt sao lưu đối tượng API, trạng thái etcd và dữ liệu ứng dụng

> **Chương:** Sao lưu và phục hồi
>
> **Bối cảnh:** Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và các controller theo trạng thái mong muốn. Kế hoạch phục hồi an toàn phải phân biệt rõ **cấu hình khai báo**, **trạng thái control plane** và **dữ liệu nghiệp vụ**: ba lớp có thể liên quan với nhau nhưng không được bảo vệ bởi cùng một bản sao lưu.

## 1. Vì sao một bản sao lưu Kubernetes chưa chắc đủ?

Giả sử hệ thống bán hàng chạy trên Kubernetes gồm:

- Deployment `checkout-api`, Service, Ingress, ConfigMap và Secret.
- StatefulSet `orders-db` cùng PersistentVolumeClaim (PVC) trỏ đến volume chứa cơ sở dữ liệu.
- Operator quản lý database, một số CustomResourceDefinition (CRD) và custom resource.
- Control plane lưu tài nguyên Kubernetes trong **etcd**.
- Pipeline GitOps giữ manifest, Helm chart và các tham số cấu hình triển khai.

Ngày hôm sau, xảy ra một trong ba sự cố:

1. Nhân viên xóa nhầm Deployment `checkout-api`. Cần khôi phục manifest và các phụ thuộc.
2. Quorum etcd bị mất, API server không còn truy cập được trạng thái cluster. Cần phục hồi control plane.
3. Một câu lệnh SQL xóa nhầm bảng đơn hàng. Kubernetes vẫn báo Pod/Service bình thường, nhưng dữ liệu nghiệp vụ đã mất.

**Ba sự cố đòi hỏi ba cách phục hồi khác nhau.** Tạo lại Deployment không phục hồi bảng dữ liệu đã xóa. Khôi phục etcd không tự phục hồi byte trên volume database. Có source manifest trong Git cũng không bảo đảm trạng thái động của các resource hoặc Secret được quản lý ngoài Git còn đầy đủ.

Mục tiêu của bài là xây dựng mô hình đúng trước khi viết runbook backup/recovery.

### Sau bài học, bạn có thể

1. Giải thích chính xác phạm vi của **sao lưu đối tượng API**, **snapshot etcd** và **backup dữ liệu ứng dụng**.
2. Phân biệt **khôi phục trạng thái mong muốn** với **phục hồi trạng thái đã tồn tại tại một thời điểm**.
3. Chọn phương án dựa trên RPO, RTO, loại workload, topology và đường phụ thuộc.
4. Nhận diện điểm thiếu trong bản sao lưu: Secret, CRD/CR, PVC, volume, database log, key mã hóa.
5. Thiết kế trình tự phục hồi, kiểm tra integrity và thử restore trên môi trường cô lập.
6. Tránh các thao tác nguy hiểm như ghi đè etcd production hoặc khôi phục database lên volume đang có writer hoạt động.

## 2. Ba lớp dữ liệu cần bảo vệ

~~~mermaid
flowchart TB
    G["Git / Helm / Kustomize / IaC<br/>Ý định triển khai"] --> A["Kubernetes API objects<br/>Deployment, Service, ConfigMap, PVC, CRD..."]
    A --> E["etcd<br/>Trạng thái API đã lưu"]
    A --> C["Controllers / Scheduler / Kubelet"]
    C --> P["Pod chạy ứng dụng"]
    P --> D["Dữ liệu ứng dụng<br/>DB, object store, PVC, files"]
    S["Snapshots / Backup systems"] --> E
    S --> D
    S --> A
~~~

Đây là sơ đồ khái niệm: đường mũi tên giữa công cụ backup và mỗi lớp không ngụ ý một công cụ duy nhất thực hiện đầy đủ cả ba. Git là nguồn cấu hình; etcd là nơi lưu trạng thái API (trong kiến trúc Kubernetes điển hình); dữ liệu ứng dụng thường nằm trên hệ thống lưu trữ bên ngoài etcd.

| Lớp | Nội dung chính | Công cụ/nguồn thường gặp | Có phục hồi dữ liệu database không? |
|---|---|---|---|
| **Đối tượng API / desired state** | Manifest Deployment, Service, RBAC, Namespace, ConfigMap, CRD/CR, StorageClass, PVC metadata | GitOps, Helm, Kustomize, export API chọn lọc, công cụ backup tài nguyên | **Không**, trừ khi có quy trình riêng cho dữ liệu |
| **etcd / trạng thái control plane** | Các resource Kubernetes và trạng thái đã được ghi vào etcd tại thời điểm snapshot | `etcdctl snapshot save`, backup do distribution/cloud provider quản lý | **Không** đối với bytes nằm trên PV/database |
| **Dữ liệu ứng dụng / persistent storage** | File, database pages, WAL/binlog, object store, dữ liệu trên PV | Backup DB native, CSI VolumeSnapshot, snapshot storage, object backup | **Có**, nếu backup phù hợp và được kiểm thử |

Một bản sao lưu đủ cho dịch vụ thường cần **tập hợp nhiều thành phần**, với mốc khôi phục có thể đối chiếu được. Không hỏi “đã backup Kubernetes chưa?”; hãy hỏi “khôi phục được phần nào, về thời điểm nào và có kiểm chứng bằng cách nào?”.

## 3. Sao lưu đối tượng API: giữ lại cấu hình Kubernetes

### 3.1. API object bao gồm những gì?

Đối tượng Kubernetes được truy cập qua API server gồm nhiều phạm vi:

- **Namespaced:** Deployment, StatefulSet, DaemonSet, Service, ConfigMap, Secret, PVC, Role, RoleBinding, Job, custom resource có namespace...
- **Cluster-scoped:** Namespace, Node, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding, CRD, APIService, một số policy và thành phần API khác.
- **Các tài nguyên do operator tạo:** CRD định nghĩa kiểu mới và custom resource đại diện cho database cluster, certificate, workload policy...

Manifest mô tả cách controller nên chạy hệ thống: replica, image, labels, selector, config, Service port, storage request và quyền truy cập. Đây là phần quan trọng để tái tạo desired state.

Ví dụ Deployment và PVC có thể khai báo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: orders
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 20Gi
~~~

Manifest PVC mô tả **yêu cầu cấp hoặc gắn storage**. Nó **không chứa 20 GiB dữ liệu** đang tồn tại trong volume. Nếu apply lên cluster mới với dynamic provisioning, Kubernetes có thể cấp volume trắng mới.

### 3.2. GitOps là nguồn desired state, không phải ảnh chụp đầy đủ cluster

Nếu Git lưu toàn bộ manifest, có thể triển khai lại phần cấu hình quản lý bằng Git. Tuy nhiên:

- Tài nguyên tạo thủ công ngoài Git có thể không được khôi phục.
- Helm release và chart values phải còn phù hợp với phiên bản Kubernetes/API.
- Dữ liệu Secret có thể được lấy từ External Secrets Operator, Vault, cloud secret manager hoặc quá trình mã hóa riêng; Git chỉ chứa tham chiếu.
- Service có thể nhận ClusterIP mới; LoadBalancer IP, DNS, chứng chỉ và external integration cần xem lại.
- Trạng thái runtime, Event, Pod UID, Lease, controller status không nhất thiết được tái tạo nguyên như trước.
- Dynamic resources do operator/controller tạo cần cả CRD, custom resource và operator hoạt động.

**Git giúp khôi phục ý định triển khai**. Nó không nhất thiết là backup point-in-time của mọi object hoặc nguồn dữ liệu.

### 3.3. Export qua kubectl: có ích nhưng cần xử lý

Ví dụ đọc một ConfigMap trong namespace lab:

~~~bash
kubectl -n lab-backup get configmap app-settings -o yaml
kubectl -n lab-backup get deployment sample-app -o yaml
~~~

Đầu ra từ API thường chứa metadata do server sinh ra như `uid`, `resourceVersion`, `creationTimestamp`, `managedFields` và có thể `status`. Các trường này dùng để điều khiển/concurrency hoặc phản ánh trạng thái hiện tại; **không nên dùng nguyên xi như một manifest phục hồi có thể áp dụng ở cluster mới**.

Khi xây dựng bản backup tài nguyên, cần:

1. Chọn đúng tập resource, namespace và các tài nguyên cluster-scoped phụ thuộc.
2. Phân biệt trường mô tả desired state và trường runtime/status.
3. Giữ API version, CRD schema và tương thích khi restore.
4. Lưu các đối tượng theo thứ tự phục hồi phù hợp.
5. Bảo vệ các file backup có chứa Secret hoặc cấu hình nội bộ.

Không coi `kubectl get all -A -o yaml` là bản sao lưu toàn cluster: `all` không bao gồm mọi loại resource; nhiều loại như Secret, ConfigMap, PVC hoặc CRD không được bảo đảm có trong kết quả theo kỳ vọng.

### 3.4. Thứ tự và phụ thuộc khi khôi phục API object

Một thứ tự tham khảo:

~~~mermaid
flowchart TD
    A["Cluster/API hoạt động,<br/>network và storage drivers sẵn sàng"]
    --> B["Namespace, CRD, API extension,<br/>RBAC và admission dependencies"]
    B --> C["Operator/controller<br/>cần cho custom resources"]
    C --> D["Secret/ConfigMap và<br/>cấu hình workload"]
    D --> E["PV/PVC + dữ liệu khôi phục<br/>theo storage plan"]
    E --> F["Stateful workload và<br/>Deployment/Service/Ingress"]
    F --> G["Readiness, endpoint, SLI<br/>và kiểm tra dữ liệu"]
~~~

Thứ tự thực tế phụ thuộc kiến trúc. Ví dụ, một operator yêu cầu CRD trước khi khởi chạy nhưng custom resource lại cần controller xử lý; một CSI driver phải sẵn sàng trước khi PVC mới có thể provision; một admission webhook lỗi có thể chặn tạo object. Vì vậy thứ tự khôi phục cần được thử trên môi trường tương tự.

### 3.5. Lưu ý về Secret

Kubernetes Secret là API object và có thể nằm trong etcd. Khi `kubectl get secret -o yaml`, phần `data` thường biểu diễn base64: **base64 không phải mã hóa bảo mật**.

Rủi ro:

- File export hoặc snapshot etcd có thể chứa thông tin đủ để truy xuất credential.
- Không đưa Secret thật vào log CI, ticket, tài liệu hoặc repository không được bảo vệ.
- Nếu Secret mã hóa at-rest trong etcd, khả năng giải mã sau restore còn phụ thuộc vào cấu hình và khóa mã hóa.
- Secret từ hệ thống ngoài Kubernetes cần cả backup hoặc khả năng phục hồi của **hệ thống secret nguồn**.

Bảo vệ backup bằng encryption, phân quyền tối thiểu, kiểm soát truy cập, audit, retention và quy trình rotation/restore key.

## 4. Sao lưu etcd: ảnh chụp trạng thái control plane

### 4.1. etcd lưu điều gì?

etcd là kho dữ liệu key-value nhất quán được Kubernetes thường dùng để lưu trạng thái API cluster. Ví dụ dữ liệu thuộc etcd gồm:

- Deployment, ReplicaSet, Pod object và trạng thái đã ghi vào API.
- Namespace, Service, ConfigMap, Secret, RBAC, CRD và custom resources.
- Metadata của PVC/PV, binding, một số trạng thái control plane.
- Thông tin cấu hình mà các controller dựa vào để quyết định hành động.

**etcd không lưu bản thân dữ liệu filesystem nằm trong PVC/PV**. Nó không chứa bảng hàng triệu dòng của PostgreSQL chỉ vì PostgreSQL chạy trong một StatefulSet. Trạng thái kết nối mạng và cache trong process cũng không được khôi phục bằng snapshot.

### 4.2. Snapshot khác replica quorum

Một cluster etcd nhiều member dùng quorum để duy trì nhất quán và khả năng chịu lỗi member. Tuy nhiên **replication không thay cho backup**:

- Xóa nhầm resource qua API vẫn được nhân bản tới các member còn lại.
- Bug, thao tác admin sai hoặc credential bị lạm dụng có thể ghi trạng thái xấu một cách hợp lệ.
- Toàn bộ quorum có thể bị lỗi cùng lúc hoặc bị ảnh hưởng bởi sự cố chung.
- Snapshot tạo một điểm có thể dùng để **quay về trạng thái cũ**, nếu đã được lưu ngoài failure domain và có runbook phù hợp.

Quorum giúp duy trì hoạt động khi một phần member lỗi; backup bảo vệ khỏi mất hoặc hỏng trạng thái cần quay lại.

### 4.3. Thực hiện snapshot etcd có gì khác export API?

Trong cluster tự quản, nếu có quyền và cấu hình TLS đúng, một ví dụ **minh họa ở node control plane**:

~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  snapshot save /secure-backups/etcd-snapshot.db
~~~

Đường dẫn chứng chỉ và endpoint trên là ví dụ trong một số cluster kubeadm; managed Kubernetes có thể không cho truy cập etcd hoặc cung cấp backup/restore qua control plane của nhà cung cấp. Chỉ thực hiện khi bạn đã có quyền vận hành và xác nhận endpoint, certificate, topology và đích lưu an toàn. Không xuất private key ra ngoài hoặc sao chép certificate/key vào tài liệu.

Xem thông tin snapshot bằng công cụ phù hợp phiên bản, ví dụ:

~~~bash
etcdutl snapshot status /secure-backups/etcd-snapshot.db -w table
~~~

**Snapshot status không tương đương thử phục hồi thành công.** Nó hỗ trợ kiểm tra metadata/hash theo tính năng của công cụ; bạn vẫn cần chạy bài diễn tập restore cô lập và xác nhận API/workloads hoạt động sau restore.

### 4.4. Restore etcd là thao tác khôi phục control plane nhạy cảm

Tư duy quy trình tổng quát:

1. Xác nhận sự cố và quyết định restore point theo RPO đã chấp nhận.
2. Bảo toàn bằng chứng/tập dữ liệu hiện tại; cô lập traffic ghi và tránh split-brain.
3. Kiểm tra snapshot, version compatibility, certificate/key, kiến trúc member/quorum và backup của dữ liệu ứng dụng tại thời điểm tương ứng.
4. Khôi phục vào data directory **riêng** bằng công cụ etcd phù hợp phiên bản; thiết lập member/cluster identifiers theo topology dự kiến.
5. Cấu hình thành phần etcd/control-plane sử dụng dữ liệu mới theo runbook của distribution.
6. Đưa API server và controllers trở lại, kiểm tra health/quorum và resource state.
7. Đối chiếu các volume, PV/PVC, operator và trạng thái workload thực tế; xử lý sai lệch trước khi mở traffic bình thường.
8. Xác nhận các nghiệp vụ quan trọng, ghi nhận khoảng mất dữ liệu hoặc đối tượng theo RPO.

Với etcd hiện đại, `etcdutl snapshot restore` là công cụ phù hợp cho thao tác restore snapshot trong nhiều bản etcd; cú pháp thật còn phụ thuộc member name, initial cluster, advertise peer URL, token và data directory. **Không chạy lệnh restore vào data directory production đang hoạt động**; đây không phải thao tác “apply lại YAML”.

### 4.5. Điều gì có thể sai khi restore về quá khứ?

Giả sử snapshot etcd được tạo lúc 10:00. Đến 10:20:

- Deployment mới đã rollout từ v1 sang v2.
- PVC được thay thế hoặc bind lại theo metadata mới.
- Operator đã tạo thêm tài nguyên.
- Database nhận dữ liệu giao dịch từ 10:00 đến 10:20.

Nếu restore etcd về 10:00 nhưng volume database vẫn ở trạng thái 10:20, cluster sẽ có **sai lệch thời gian giữa control plane và dữ liệu ứng dụng**. Mục tiêu không phải luôn “đưa mọi thứ về 10:00” nếu không có backup phù hợp; cần quyết định chính xác các bước reconcile và bảo toàn giao dịch.

Các rủi ro:

- Object tạo sau 10:00 có thể biến mất khỏi API nhưng tài nguyên cloud tương ứng vẫn còn.
- Object xóa sau 10:00 có thể xuất hiện trở lại.
- PV/PVC binding, VolumeAttachment hoặc external load balancer metadata có thể không còn khớp hệ thống bên ngoài.
- Secret/certificate đã xoay vòng cần kiểm tra khả năng giải mã và tương thích client.
- Controller có thể thực hiện thao tác reconcile trên trạng thái khôi phục, tạo thêm thay đổi.

Vì vậy restore etcd là hoạt động **disaster recovery của control plane**, không phải giải pháp đơn giản cho lỗi dữ liệu nghiệp vụ.

### 4.6. Khóa mã hóa at-rest và dữ liệu không nằm trong etcd

Nếu tài nguyên như Secret được mã hóa khi lưu trong etcd, snapshot có thể chứa ciphertext. Cấu hình `EncryptionConfiguration` và các key provider/key material thường cần được bảo toàn **ngoài etcd**.

Sau restore, nếu cấu hình hoặc khóa cũ không còn, API server có thể không giải mã được dữ liệu đã lưu. Ngoài ra còn có certificate, kubeconfig, thông tin external KMS và các cấu hình control plane nằm trên filesystem/secret manager khác.

Không coi một file `etcd-snapshot.db` là toàn bộ backup cho mọi node control plane. Runbook phải liệt kê các dependency ngoài etcd.

## 5. Sao lưu dữ liệu ứng dụng: bảo vệ bytes và giao dịch

### 5.1. Dữ liệu có thể nằm ở đâu?

Workload Kubernetes có thể ghi dữ liệu vào:

| Nơi lưu | Ví dụ | Vòng đời và nguy cơ |
|---|---|---|
| Container writable layer | File ghi trực tiếp bên trong filesystem container | Dễ mất khi container được tạo lại; không phải storage bền vững |
| `emptyDir` | Cache, file xử lý tạm, workspace | Gắn với vòng đời Pod, mất khi Pod bị xóa/thay thế |
| PVC/PV | Database files, uploads, application state | Persistent theo storage, nhưng cần backup và recovery riêng |
| Object storage bên ngoài | Ảnh, log archive, artifact | Có policy versioning/retention riêng; Kubernetes backup không bao phủ |
| Database quản lý bên ngoài | Managed PostgreSQL, MySQL, Redis với durability tùy cấu hình | Dùng snapshot/PITR/backup của dịch vụ đó |
| Queue hoặc streaming platform | Event log, offset, stream state | Cần cơ chế backup/replication và retention đặc thù |
| Hệ thống secret bên ngoài | Token, credential, khóa | Phải có phương án khôi phục hệ thống secret nguồn |

**PersistentVolume không đồng nghĩa “đã backup”.** PV giúp dữ liệu tồn tại độc lập hơn với vòng đời Pod. Nếu người dùng hoặc ứng dụng xóa dữ liệu trong volume, thao tác xóa đó có thể tồn tại vĩnh viễn nếu không có bản backup hoặc phiên bản lịch sử.

### 5.2. Snapshot storage và backup database khác nhau

**CSI VolumeSnapshot** có thể tạo snapshot volume khi CSI driver và snapshot controller hỗ trợ. Trong Kubernetes, VolumeSnapshot là một API object; snapshot bytes thực tế do storage provider/CSI xử lý.

Ví dụ minh họa:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-db-volume-snap
  namespace: orders
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: orders-db-data
~~~

Điều kiện để sử dụng được:

- Cluster có VolumeSnapshot CRD và snapshot controller.
- CSI driver hỗ trợ snapshot với `VolumeSnapshotClass` phù hợp.
- PVC và CSI volume đáp ứng các ràng buộc của storage provider.
- Backup storage và retention được thiết kế để chịu lỗi của failure domain cần bảo vệ.

**VolumeSnapshot không mặc nhiên là backup ngoài cluster.** Snapshot có thể sống trong cùng account, region hoặc storage array với volume nguồn, và có thể chịu cùng sự cố hoặc bị xóa theo chính sách retention. Cần kiểm tra khả năng sao chép, export, cross-region/cluster restore và kiểm thử thực tế.

### 5.3. Crash-consistent và application-consistent

Một storage snapshot được lấy khi database đang ghi thường chỉ đảm bảo trạng thái gần giống **máy bị ngắt nguồn tại thời điểm snapshot** (*crash-consistent*), tùy storage. Database có thể cần replay WAL/journal khi khôi phục; còn giao dịch phân tán nhiều volume có thể bị lệch nhau.

**Application-consistent backup** phối hợp ứng dụng/database để đảm bảo ảnh chụp có thể khôi phục nhất quán:

- Quiesce hoặc freeze workload theo cơ chế phù hợp.
- Flush file system/database buffer khi cần.
- Dùng backup API của database, ví dụ logical dump hoặc physical backup kết hợp WAL/binlog.
- Nếu dữ liệu nằm trên nhiều volume, dùng consistency group hoặc điểm checkpoint phối hợp.
- Sau backup, mở lại ghi và xác minh file/artifact bằng restore test.

Đối với PostgreSQL/MySQL, một snapshot raw volume không tự thay thế kế hoạch phục hồi database. Phải xem cơ chế phục hồi transaction log, cấu hình replication, tham số backup và khả năng PITR của engine đang dùng.

### 5.4. Point-in-Time Recovery (PITR)

PITR giúp khôi phục database về một thời điểm cụ thể nhờ backup nền và chuỗi transaction log liên tục (chẳng hạn WAL hoặc binlog).

Giả sử:

~~~text
10:00  Base backup đã hoàn tất.
10:01–10:29  WAL/binlog được lưu liên tục.
10:30  Một thao tác xóa nhầm dữ liệu.
10:31  Nhóm vận hành phát hiện.
~~~

Nếu chuỗi log đầy đủ và backup hợp lệ, có thể khôi phục về trước thao tác xóa tại khoảng thời gian được xác định. RPO của PITR phụ thuộc độ trễ lưu log, backup integrity và điểm cắt restore.

**Không áp dụng vội vào database đang chạy production.** Nên restore sang instance cô lập, xác nhận dữ liệu và chọn cách đưa dữ liệu đúng trở lại (cutover, logical restore hoặc thủ tục riêng) để tránh mất giao dịch hợp lệ đã phát sinh sau sự cố.

## 6. RPO và RTO quyết định phương án backup

### 6.1. RPO: chấp nhận mất bao nhiêu dữ liệu?

**Recovery Point Objective (RPO)** là mức dữ liệu tối đa có thể mất tính theo thời gian trong kịch bản phục hồi.

Ví dụ giả định:

- Backup database 1 lần/ngày: khi sự cố xảy ra gần cuối ngày, có thể mất gần 24 giờ dữ liệu nếu không có log hoặc replica khôi phục được.
- Snapshot mỗi giờ: mất tối đa gần 1 giờ trong giả định snapshot hoàn tất, không lỗi và không có nguồn phục hồi tốt hơn.
- Base backup + WAL archiving liên tục: có thể giảm RPO đáng kể, nhưng phụ thuộc độ trễ lưu log và kiểm chứng restore.

RPO phải được chọn cho **dữ liệu nghiệp vụ**, không suy chỉ từ tần suất export Deployment YAML. Lưu ý các phép tính nêu trên là minh họa; lỗi chuỗi backup/log hoặc độ trễ upload có thể làm khoảng mất thực lớn hơn.

### 6.2. RTO: bao lâu để dịch vụ trở lại?

**Recovery Time Objective (RTO)** là thời gian phục hồi mục tiêu.

RTO phụ thuộc:

- Mất bao lâu để dựng lại API/control plane, CNI, CSI, DNS và registry access.
- Restore một database bao nhiêu TB, tốc độ mạng và storage throughput.
- Có thể khôi phục song song các dịch vụ hay phải theo dependency order.
- Thời gian replay transaction log, database consistency check và warm cache.
- Thời gian cập nhật LoadBalancer, DNS, certificate, IAM, secrets, thông tin kết nối.
- Quy trình kiểm chứng người dùng trước khi mở traffic trở lại.

Một backup hoàn hảo nhưng chưa từng thử restore có thể **không đáp ứng RTO** trong thảm họa.

### 6.3. Ma trận lựa chọn theo dữ liệu

| Thành phần | Nguồn backup chính | RPO cần xem | RTO cần xem |
|---|---|---|---|
| Deployment, Service, RBAC | Git/manifest, công cụ backup API | Mốc thay đổi cấu hình đã commit/đồng bộ | Thời gian dựng cluster và apply resource |
| CRD/CR/operator | Backup API + chart/version operator | Thời gian cập nhật custom resource | Cài CRD/operator và reconcile |
| Trạng thái control plane | Snapshot etcd/provider backup | Khoảng từ snapshot cuối | Khôi phục member/quorum/API |
| Database | DB backup + WAL/binlog/PITR hoặc giải pháp managed | Mức mất giao dịch cho phép | Restore/replay và xác minh dữ liệu |
| Persistent file volume | CSI/backup volume và copy an toàn ngoài failure domain | Tần suất snapshot/backup | Transfer/attach và kiểm tra filesystem |
| Object storage | Versioning, replication, object backup | Độ trễ replication và retention | Khả năng restore object/bucket và cấu hình quyền |
| Secrets/keys | Secret manager, key backup quy định | Rotation và khả năng tái cấp | Cấp quyền, giải mã và đưa workload chạy |
| DNS/LoadBalancer bên ngoài | IaC/cloud configuration và provider DR | Mức cập nhật cấu hình | Propagation, cutover, kiểm chứng endpoint |

Không đặt cùng một RPO cho tất cả tài nguyên nếu chi phí và độ quan trọng khác nhau. Có thể phục hồi frontend từ Git nhanh, trong khi đơn hàng cần PITR đến gần thời điểm sự cố nhất.

## 7. Ba kịch bản: chọn lớp khôi phục nào?

### 7.1. Kịch bản A: Xóa nhầm Deployment, dữ liệu vẫn còn

Dấu hiệu:

- API server và etcd vẫn hoạt động.
- Deployment bị xóa, Service hoặc ConfigMap có thể còn.
- PVC và database không bị mất.

Chiến lược:

1. Xác nhận tài nguyên đã mất, ai chỉnh sửa và có dependent resource nào bị ảnh hưởng.
2. Khôi phục manifest từ Git, chart version đã kiểm chứng hoặc backup API phù hợp.
3. Chờ controller tạo Pod, kiểm tra image/Secret/ConfigMap/PVC.
4. Xác nhận readiness, EndpointSlice, traffic và hành vi ứng dụng.

**Không cần restore cả etcd** chỉ để lấy lại một Deployment; đó là hành động quá rộng, có thể hoàn tác hàng loạt thay đổi hợp lệ khác trên cluster.

### 7.2. Kịch bản B: Mất quorum etcd, PVC còn nguyên

Dấu hiệu:

- API server không thể phục vụ request bình thường vì không đọc/ghi được storage.
- Quorum etcd không thể khôi phục theo quy trình sửa member thông thường.
- Volume ứng dụng vẫn nằm trên storage backend.

Chiến lược:

1. Đánh giá có thể khôi phục quorum mà không cần quay về snapshot hay không.
2. Nếu buộc restore, chọn snapshot etcd đúng mốc, kiểm tra tương thích và các key/certificate cần thiết.
3. Khôi phục control plane theo runbook của distribution/cloud provider.
4. Đối chiếu trạng thái PV/PVC với volume thật và external resources.
5. Tái đồng bộ controller/operator, kiểm tra workload và dữ liệu ứng dụng.

Đặc biệt với StatefulSet, cần tránh tạo Pod mới sử dụng volume đã bị một Pod trên node mất liên lạc giữ writer. Phải xem fencing, access mode và topology storage.

### 7.3. Kịch bản C: Xóa nhầm dữ liệu trong PostgreSQL, Kubernetes khỏe

Dấu hiệu:

- Deployment/StatefulSet/Pod/Service Ready.
- API server và etcd bình thường.
- Bảng hoặc bản ghi trong database biến mất.

Chiến lược:

1. Dừng hoặc giới hạn tác động ghi thêm nếu cần và phù hợp với quy trình incident.
2. Lựa chọn bản backup + WAL/PITR trước thời điểm xóa.
3. Restore sang môi trường database cô lập, kiểm tra schema/row count, constraints và dữ liệu thực.
4. Quyết định merge, cutover hoặc khôi phục có kiểm soát theo nhu cầu giao dịch.
5. Kiểm tra end-to-end và đối soát nghiệp vụ.

**Restore etcd trong kịch bản này không giúp lấy lại bảng SQL**; nó chỉ thay đổi trạng thái đối tượng Kubernetes.

### 7.4. Kịch bản D: Mất toàn bộ cluster hoặc một region

Cần phối hợp cả ba lớp:

- Tạo control plane/cluster mới theo IaC hoặc quy trình provider.
- Cài CNI, CSI, DNS, ingress, policy, registry access và operator/CRD.
- Khôi phục manifests hoặc snapshot control plane theo phương án được hỗ trợ.
- Khôi phục Secret, certificates, external dependencies và dữ liệu ứng dụng.
- Khôi phục Service endpoint, external DNS/LB và client access theo kế hoạch cutover.
- Kiểm tra dữ liệu và SLO/RPO/RTO, rồi mới mở rộng traffic.

Nếu đang dựng cluster mới và áp dụng manifests từ Git, bạn không bắt buộc phải restore etcd cũ; nhưng phải biết **dữ liệu và trạng thái động nào** chỉ có trong etcd snapshot mà Git không quản lý.

## 8. Các cặp backup không tương đương nhau

| So sánh | Điểm phân biệt quan trọng |
|---|---|
| GitOps repository và export API | Git giữ manifest mong muốn; export có thể thấy đối tượng thực tế và metadata runtime, nhưng cần lọc để restore |
| Export API và snapshot etcd | Export ở mức resource chọn lọc qua API; snapshot etcd là mức storage state của control plane tại một thời điểm |
| Snapshot etcd và CSI VolumeSnapshot | Một bên chứa trạng thái Kubernetes; bên kia chứa dữ liệu volume do storage driver xử lý |
| PVC và backup PVC | PVC là yêu cầu/gắn storage, không phải bản backup dữ liệu |
| StatefulSet và backup database | StatefulSet duy trì Pod identity và PVC templates; không tự tạo bản backup transaction |
| Replica database và backup database | Replication giúp chịu lỗi node; xóa nhầm hoặc corruption có thể nhân bản sang replica |
| VolumeSnapshot và PITR | Snapshot chụp một thời điểm của volume; PITR dùng backup + transaction log để chọn mốc phục hồi chính xác hơn |
| Backup cùng cluster và backup ngoài failure domain | Backup cùng môi trường dễ cùng mất bởi lỗi region/account/cluster; cần thiết kế vị trí độc lập theo rủi ro |
| Có file backup và restore thành công | File tồn tại chưa chứng minh integrity, khóa giải mã, version compatibility hay đáp ứng RTO |

Một chiến lược an toàn cần tính đến **blast radius**: việc khôi phục một resource nhỏ không được vô tình rollback toàn bộ cluster; việc restore một database không được phá vỡ dữ liệu hợp lệ khác.

## 9. Phụ thuộc ngoài cluster thường bị quên

Kubernetes chỉ là một phần của hệ thống. Các thành phần cần liệt kê khi lập danh mục backup:

### 9.1. External identity và secrets

- Cloud IAM Role/Workload Identity binding.
- Service account credentials và key rotation policy.
- Certificate issuer/CA, certificate private keys, trust stores và KMS/secret-manager.
- Credentials cho registry, database, message broker hoặc backup storage.

Không lưu bí mật dưới dạng plaintext trong runbook. Mô tả vị trí quản lý, chủ sở hữu và cách kiểm chứng quyền truy cập lúc restore.

### 9.2. Hệ thống mạng và cổng vào

- DNS zone/record do nhà cung cấp quản lý, TTL và kế hoạch cập nhật endpoint.
- Public/private LoadBalancer, static IP, firewall, WAF.
- Ingress/Gateway configuration, TLS certificate, route, OAuth callback và webhook endpoint.
- NetworkPolicy, CNI, service mesh và API extension.

Một Service được restore có thể lấy ClusterIP hoặc LoadBalancer address khác. Không giữ giả định rằng dữ liệu của external load balancer được khôi phục cùng etcd.

### 9.3. Storage và database

- StorageClass và CSI driver tương thích.
- Backup location, VolumeSnapshotClass và chính sách retention.
- AccessMode, PV reclaim policy, volume topology, encryption keys.
- Phương án đồng bộ trạng thái database với transaction logs và object store.

Ví dụ, PV có `persistentVolumeReclaimPolicy: Delete` có thể khiến volume bị xóa khi PVC/PV theo quy trình nhất định bị giải phóng; còn `Retain` để lại dữ liệu cần xử lý thủ công. **Đừng dùng thay đổi reclaim policy làm “backup”.** Nó chỉ quy định vòng đời volume khi resource bị release.

### 9.4. Operator và custom resources

Đối với workload do operator quản lý:

1. Phải khôi phục đúng CRD version/schema.
2. Controller/operator cần tương thích với CR đã lưu.
3. Các Secret/ConfigMap hoặc external system mà operator dùng phải có sẵn.
4. Tránh để operator mới reconcile trên trạng thái cũ và xóa nhầm tài nguyên còn hợp lệ.
5. Xác nhận conversion webhook/admission webhook hoạt động nếu cần.

Một YAML custom resource không thể apply nếu CRD chưa có hoặc API version không còn được hỗ trợ.

## 10. Thiết kế chính sách backup: tần suất, retention, vị trí, kiểm chứng

### 10.1. Danh mục tài sản và chủ sở hữu

Duy trì bảng cho từng service:

| Trường | Ví dụ minh họa |
|---|---|
| Workload | `orders-api`, `orders-db` |
| Owner | Nhóm vận hành đơn hàng |
| Namespace | `orders` |
| Desired state | GitOps repository và chart release |
| Control plane backup | Snapshot etcd/provider-managed |
| Application data | PostgreSQL trên PVC + object storage |
| Backup method | Native DB backup + WAL archival; volume snapshot nếu phù hợp |
| RPO | 15 phút |
| RTO | 2 giờ |
| Backup location | Tài khoản/lưu trữ tách biệt, có retention |
| Restore test | Môi trường cô lập, kiểm tra giao dịch định kỳ |
| Secrets/keys | Secret manager và encryption key lifecycle |

Giá trị RPO/RTO chỉ là minh họa; phải được thống nhất với nhu cầu kinh doanh và khả năng kỹ thuật thực tế.

### 10.2. Một backup hữu ích cần gì?

- **Tự động:** chạy theo lịch và có xử lý lỗi.
- **Quan sát được:** phát hiện backup quá hạn, bản bị thiếu, thất bại checksum/upload, tăng dung lượng bất thường.
- **Cô lập:** tách khỏi failure domain, account/quyền xóa của workload chính khi rủi ro yêu cầu.
- **An toàn:** mã hóa đường truyền và tại nơi lưu, phân quyền tối thiểu, audit, secret rotation.
- **Phục hồi được:** chạy thử restore với version, storage driver, network và dependency tương ứng.
- **Có thời điểm tham chiếu:** biết snapshot đối tượng API, etcd và dữ liệu ứng dụng chụp lúc nào.
- **Có retention/immutability phù hợp:** ngăn một lỗi hoặc tài khoản bị chiếm quyền xóa toàn bộ backup.
- **Đã định nghĩa RPO/RTO:** và có số liệu thực từ diễn tập.

### 10.3. Tính nhất quán giữa các lớp

Giả sử:

~~~text
09:55  Snapshot etcd
10:00  Snapshot volume database
10:03  GitOps deploy image v2
10:05  Database schema migration v2
10:10  Sự cố
~~~

Nếu restore etcd về 09:55, DB về 10:00 và deploy v2 từ Git, có thể xuất hiện **mismatch giữa phiên bản ứng dụng và schema**. Do đó runbook cần xác định:

- Mốc chung mong muốn cho API/configuration và database.
- Có migration tương thích backward/forward không.
- Nếu sử dụng database snapshot khác mốc etcd, những thông tin liên kết nào sẽ sai.
- Restore trước hay sau khi triển khai workload, có cần tắt writers cho tới lúc dữ liệu sẵn sàng không.
- Có phương án rollback ứng dụng hoặc schema an toàn không.

Một hệ thống có thể phải ưu tiên giữ dữ liệu giao dịch mới nhất thay vì rollback mọi object Kubernetes về đúng cùng thời điểm; quyết định này thuộc mục tiêu recovery và tính nhất quán nghiệp vụ.

## 11. Runbook phục hồi: lựa chọn đường đi trước khi thao tác

~~~mermaid
flowchart TD
    I["Phát hiện sự cố"] --> A{"API server/etcd<br/>còn hoạt động?"}
    A -- "Có" --> B{"Lỗi chỉ ở<br/>API object?"}
    B -- "Có" --> C["Restore manifest/API object<br/>ở phạm vi cần thiết"]
    B -- "Không" --> D{"Dữ liệu ứng dụng<br/>bị mất/sai?"}
    D -- "Có" --> E["Khôi phục DB/PV/object data<br/>theo RPO, PITR và integrity"]
    D -- "Không" --> F["Điều tra app/network/storage<br/>trước khi restore"]
    A -- "Không" --> G["Xác định lỗi control plane,<br/>quorum và phương án provider"]
    G --> H{"Cần restore etcd?"}
    H -- "Có" --> J["Chọn snapshot và restore<br/>theo runbook được hỗ trợ"]
    H -- "Không" --> K["Sửa quorum/member/API<br/>không rollback state"]
    J --> L["Đối chiếu resource với<br/>storage/external dependencies"]
    K --> L
    C --> M["Kiểm tra desired state,<br/>Pods/Endpoints/SLI"]
    E --> M
    L --> M
~~~

### 11.1. Bước 1: xác định phạm vi thực

Đặt các câu hỏi:

- Người dùng gặp lỗi gì? Dữ liệu bị mất hay chỉ workload không phục vụ?
- Kubernetes API còn phản hồi không, hay control plane đang lỗi?
- PVC/volume còn đó không? Database engine còn chạy không?
- Manifest Git/Helm và backup API/etcd/data còn những mốc nào?
- Có dấu hiệu xóa nhầm, ransomware, corruption hoặc tài khoản bị xâm nhập không?
- Thời điểm phát hiện có muộn hơn thời điểm sự cố không?

**Ghi lại thời gian** theo UTC hoặc timezone rõ ràng; khi chọn điểm PITR, lệch thời gian có thể gây mất dữ liệu lớn hơn mong muốn.

### 11.2. Bước 2: bảo vệ hiện trạng và chọn restore point

Trước khi ghi đè:

1. Cô lập luồng ghi nếu cần để tránh thay đổi thêm.
2. Thu thập bằng chứng read-only, log và các ID bản backup liên quan.
3. Kiểm tra checksum, retention, khả năng truy cập và key giải mã.
4. Chọn điểm khôi phục theo RPO và mức mất dữ liệu chấp nhận.
5. Xác nhận hệ thống đích, storage capacity và topology sẵn sàng.
6. Lập phương án quay lại nếu restore thất bại.

Trong hệ thống có nghi ngờ bị xâm nhập, cần kiểm chứng backup sạch và credential không bị lộ trước khi mở lại hệ thống.

### 11.3. Bước 3: phục hồi theo lớp

- **API object:** ưu tiên tái tạo desired state từ nguồn quản lý; xử lý namespace, CRD/operator, Secret, PVC trước ứng dụng phụ thuộc.
- **Control plane:** khôi phục quorum hoặc snapshot etcd theo topology/distribution; giữ keys/certificates phù hợp và kiểm tra external state.
- **Application data:** restore DB/volume/object ở môi trường cô lập hoặc theo kế hoạch cutover; không để hai writer dùng cùng state ngoài cơ chế cho phép.
- **Integration:** DNS/LB, IAM, certificate, connection strings, queue, webhooks và external dependencies.

Nếu khôi phục một phần, không dùng lệnh apply/delete hàng loạt mà chưa biết sự khác biệt giữa trạng thái mới và trạng thái đã chụp. Hành động restore có thể kích hoạt controller tự động tạo/xóa tài nguyên.

### 11.4. Bước 4: kiểm chứng phục hồi

Đối chiếu nhiều lớp:

~~~bash
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n orders get deployments,statefulsets,services,pvc
kubectl -n orders get pods -o wide
kubectl -n orders get endpointslices
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

Các tên namespace/resource là ví dụ. Nếu control plane chưa khỏe, các lệnh `kubectl` có thể không thực hiện được; cần dùng công cụ của distribution/provider để đánh giá etcd/API trước.

Kiểm tra sâu hơn:

- Replica đã Ready, PVC đúng volume/data, storage không ReadOnly hoặc FailedMount.
- Schema database, số lượng record quan trọng, transaction integrity và dữ liệu mới nhất đáp ứng RPO.
- Truy vấn API/Ingress/DNS và giao dịch end-to-end thành công.
- Tỷ lệ lỗi, latency, message lag, data reconciliation và các hệ thống phụ thuộc ổn định.
- Không có job/controller cũ tiếp tục chạy ngầm gây cập nhật dữ liệu sai.

**Restore test phải chứng minh cả dữ liệu và chức năng.** Việc database process chạy không đủ; file đã copy thành công cũng không đủ.

## 12. Thực hành an toàn: desired state so với dữ liệu thực

Bài lab chỉ tạo một **ConfigMap không chứa Secret thật** trong namespace riêng. Nó chứng minh rằng manifest có thể dựng lại đối tượng API. Phần etcd/volume được thảo luận bằng tình huống để không cần can thiệp control plane hoặc xóa dữ liệu production.

### 12.1. Chuẩn bị namespace và manifest

~~~bash
kubectl create namespace lab-backup
kubectl -n lab-backup create configmap app-settings \
  --from-literal=GREETING=hello \
  --dry-run=client -o yaml > app-settings.yaml
~~~

File `app-settings.yaml` là manifest do client tạo, chứa namespace hoặc không tùy cách gọi/phiên bản `kubectl`. Vì mục tiêu là khôi phục có thể kiểm soát, kiểm tra file và bảo đảm `metadata.namespace: lab-backup` trước khi apply. Ví dụ kỳ vọng:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-backup
data:
  GREETING: hello
~~~

Nếu file vừa tạo chưa có `namespace`, bổ sung đúng trường trong **file lab** rồi mới apply. Không apply vào namespace mặc định ngoài ý muốn.

~~~bash
kubectl apply -f app-settings.yaml
kubectl -n lab-backup get configmap app-settings -o yaml
~~~

### 12.2. Quan sát manifest nguồn và object trên API

Đối chiếu file và output API:

- File manifest chứa `apiVersion`, `kind`, `metadata.name/namespace` và `data`.
- Output API có thể chứa `uid`, `resourceVersion`, `creationTimestamp`, `managedFields`.
- Những metadata server không phải phần cần giữ nguyên khi tạo lại cùng đối tượng ở một cluster mới.

Không chạy export Secret thật để phục vụ bài lab.

### 12.3. Xóa rồi dựng lại đối tượng chỉ trong lab

~~~bash
kubectl -n lab-backup delete configmap app-settings
kubectl -n lab-backup get configmap app-settings
kubectl apply -f app-settings.yaml
kubectl -n lab-backup get configmap app-settings -o jsonpath='{.data.GREETING}{"\n"}'
~~~

Kỳ vọng:

- Sau xóa, API báo `NotFound`.
- Sau apply lại, giá trị `GREETING` là `hello`.
- Object mới có thể có UID/resourceVersion khác.
- Đây là **khôi phục API object từ manifest**, không phải restore etcd hoặc dữ liệu ứng dụng.

### 12.4. Thảo luận tình huống PVC

Giả sử trong namespace lab còn một PVC tên `data-pvc` chứa tệp `orders.csv`. Bạn chỉ lưu manifest:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-pvc
  namespace: lab-backup
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
~~~

Câu hỏi: nếu PVC và volume nguồn bị xóa hẳn, sau đó apply lại YAML này, tệp `orders.csv` có tự trở lại không?

**Không.** Trong cluster có dynamic provisioning, bạn có thể nhận một volume mới trống. Để phục hồi tệp, cần backup volume/file hoặc dữ liệu ở nơi bền vững khác. Nếu PV cũ vẫn tồn tại với `Retain` và có quy trình rebind phù hợp, kết quả có thể khác, nhưng không nên phụ thuộc vào điều này thay backup.

### 12.5. Dọn dẹp

Chỉ xóa namespace do bài lab tạo, khi chắc chắn không chứa tài nguyên khác:

~~~bash
kubectl delete namespace lab-backup
~~~

File manifest ở máy thực hành có thể được giữ lại để so sánh; nó không chứa dữ liệu bí mật. Nếu bạn đã tạo PVC thực, cần kiểm tra reclaim policy và dữ liệu trước khi xóa namespace vì deletion có thể kéo theo giải phóng hoặc xóa volume theo chính sách.

### 12.6. Tiêu chí hoàn thành lab

- Giải thích được vì sao ConfigMap có thể tạo lại từ manifest nhưng UID không giữ nguyên.
- Phân biệt được API export và snapshot etcd.
- Khẳng định được manifest PVC không chứa bytes của volume.
- Chọn được phương án cho ba sự cố: mất Deployment, mất etcd, mất dữ liệu SQL.
- Nêu được bằng chứng cần kiểm tra trước khi tuyên bố recovery thành công.

## 13. Tình huống mở rộng: thiết kế phục hồi cho một dịch vụ stateful

Giả sử `orders` gồm:

~~~text
orders-api Deployment (3 replicas)
    |
    v
orders-db StatefulSet (3 replicas)
    |
    v
PVC / CSI volumes

External object storage: hóa đơn PDF
GitOps: Deployment, Service, StatefulSet, Ingress, RBAC
Secret manager: DB credentials và TLS keys
Control plane: etcd
~~~

Đề xuất một bản đồ khôi phục:

| Thành phần | Backup/khôi phục dự kiến | Kiểm tra sau restore |
|---|---|---|
| GitOps manifests | Repository/registry lưu version chart và image | Apply đúng version, readiness, endpoint |
| Secret và certificate | Secret manager + key escrow theo policy | Credential hoạt động, TLS hợp lệ |
| CRD/operator database | Version tương thích và backup custom resource | Operator reconcile đúng |
| etcd | Snapshot định kỳ theo phương án self-managed/provider | API/etcd health, tài nguyên và controller |
| Database | Native backup + WAL/PITR + restore test | Schema, row count, transaction consistency |
| PVC/CSI snapshot | Phương án storage snapshot bổ trợ nếu phù hợp | Attach/read được, kiểm tra dữ liệu |
| Hóa đơn PDF | Object versioning và backup/replication độc lập | Số object, checksum, đường truy cập |
| DNS/Ingress/LB | IaC/provider configuration | Domain, TLS, routing và smoke test |
| Kết quả nghiệp vụ | Runbook kiểm tra giao dịch đơn hàng | Request success, consistency, RPO/RTO |

Nếu sự cố chỉ ở Deployment, phục hồi từ Git. Nếu database bị xóa nhầm dữ liệu, dùng PITR. Nếu etcd mất, khôi phục control plane rồi **đối chiếu storage/app data**. Nếu cả region mất, có thể cần tất cả nguồn trên ở vùng/cluster mới.

### 13.1. Đối chiếu phiên bản và migration

Một bản backup DB cũ có thể chứa schema v1 trong khi image hiện tại yêu cầu schema v2. Runbook cần lưu:

- Version image/Helm release tương thích với restore point database.
- Trình tự chạy migration, tính idempotent, backward compatibility.
- Phiên bản driver và cách operator quản lý database.
- Mốc thay đổi credential và certificate.

Không đưa toàn bộ traffic trở lại ngay khi Pod chuyển sang Ready nếu chưa qua smoke test nghiệp vụ và dữ liệu.

## 14. Sai lầm thường gặp

| Nhận định sai | Vì sao sai | Hướng khắc phục |
|---|---|---|
| “Đã backup tất cả YAML nên database an toàn.” | YAML không chứa dữ liệu DB/PV | Có backup dữ liệu, transaction log và restore test riêng |
| “Snapshot etcd là backup toàn cluster.” | etcd không chứa bytes của PV, external DB/object store | Phối hợp cả control plane và app data |
| “PVC là persistent nên không cần backup.” | Persistent chống mất dữ liệu khi Pod thay thế, không chống xóa nhầm/corruption | Backup/storage snapshot và chính sách lưu ngoài failure domain |
| “Có ba etcd member là có ba bản backup.” | Replication đồng bộ cả thay đổi sai | Snapshot định kỳ, giữ bản độc lập và thử restore |
| “Snapshot VolumeSnapshot nghĩa là có bản sao ngoài region.” | Snapshot có thể cùng backend/failure domain | Kiểm tra replication/export và location thật |
| “Backup database chạy thành công là đủ.” | Có thể thiếu WAL, corrupt hoặc restore không được | Kiểm tra restore, checksum, transaction consistency |
| “Cứ restore etcd về hôm qua để lấy lại một ConfigMap.” | Có thể rollback mọi tài nguyên khác | Phục hồi đúng object từ Git/export có phạm vi nhỏ hơn |
| “Xuất `kubectl get all` là đủ.” | `all` không bao phủ mọi resource | Lập inventory toàn bộ kinds cần sao lưu |
| “Secret base64 trong YAML đã an toàn.” | Base64 có thể giải mã trực tiếp | Mã hóa, phân quyền, không ghi vào repo không phù hợp |
| “Backup etcd tự chứa khóa giải mã at-rest.” | Key/config có thể nằm ngoài etcd | Sao lưu và quản lý key theo policy, kiểm thử |
| “Restore etcd và DB bất kỳ mốc nào cũng nhất quán.” | Mốc khác nhau có thể làm lệch PV/API/ứng dụng | Thiết kế recovery points phối hợp |
| “Database replica thay cho PITR.” | Lệnh xóa nhầm có thể được replica áp dụng ngay | Backup độc lập, WAL/binlog và retention |
| “Pod Running nghĩa là recovery hoàn thành.” | App có thể sai schema/data hoặc endpoint chưa Ready | Smoke test, SLI và đối soát dữ liệu |
| “Có file backup trên cùng node là an toàn.” | Node/volume bị mất có thể mất luôn backup | Lưu ngoài failure domain với quyền độc lập |

## 15. Kiểm tra kiến thức

**Tình huống A:** Bạn có file Helm values và manifest StatefulSet nhưng không có bản backup dữ liệu MySQL. Node lưu volume bị hỏng không thể cứu dữ liệu.

**Phân tích:** có thể tái tạo workload, nhưng **không thể suy ra dữ liệu MySQL được phục hồi**. Cần backup ở tầng database/volume hoặc replica có trạng thái có thể dùng được, sau đó mới kiểm chứng.

**Tình huống B:** Ba member etcd đều còn hoạt động, nhưng một tài khoản xóa nhầm hàng trăm Namespace và API objects.

**Phân tích:** replication không cứu khỏi thao tác xóa hợp lệ. Phục hồi chọn lọc từ Git/backup API nếu đủ; restore toàn etcd chỉ là phương án lớn hơn cần đánh giá tác động.

**Tình huống C:** etcd snapshot lúc 12:00, volume database được snapshot lúc 12:30, và ứng dụng cập nhật schema lúc 12:15.

**Phân tích:** restore thẳng cả hai có thể tạo tình trạng lệch API/object và schema. Cần xem version compatibility, migration và kế hoạch phối hợp restore point.

**Tình huống D:** Secret được mã hóa at-rest trong etcd, snapshot còn nhưng file cấu hình khóa mã hóa cũ đã bị mất.

**Phân tích:** có nguy cơ không giải mã được dữ liệu. Phải bảo toàn key/config/provider dependency ngoài etcd và thử restore.

**Tình huống E:** VolumeSnapshot tạo thành công nhưng storage account chứa cả volume và snapshot bị xóa.

**Phân tích:** snapshot không tách failure domain nên không bảo vệ được tình huống này. Cần kế hoạch backup hoặc replication độc lập.

**Tình huống F:** Restore PostgreSQL sang instance mới thành công, nhưng API vẫn báo Ready và tạo hóa đơn sai tiền.

**Phân tích:** cần đối soát dữ liệu và smoke test nghiệp vụ, không đánh dấu recovery chỉ vì container chạy.

**Tình huống G:** GitOps apply Deployment, PVC và Service lên cluster mới. Pod chạy nhưng dữ liệu cũ không còn.

**Phân tích:** cluster đã tái tạo desired state, trong khi PVC có thể được dynamic provision thành volume trống. Phải restore bytes từ nguồn app data backup.

**Tình huống H:** Backup mỗi 6 giờ, ứng dụng có yêu cầu RPO 15 phút.

**Phân tích:** phương án backup hiện tại không đáp ứng yêu cầu trừ khi có additional log/PITR hoặc nguồn đồng bộ dữ liệu đáp ứng mục tiêu. Điều chỉnh kế hoạch, thử restore và đo RPO thực tế.

## 16. Checklist thực tế trước khi tuyên bố “đã backup và phục hồi được”

### A. Phạm vi

- [ ] Đã liệt kê namespaced và cluster-scoped API objects quan trọng.
- [ ] Có nguồn manifest/chart/image versions và CRD/operator tương thích.
- [ ] Có snapshot etcd/provider backup cùng dependency control plane cần thiết.
- [ ] Có backup DB/PV/object data, bao gồm transaction logs nếu cần PITR.
- [ ] Có phương án Secret/KMS/certificate/identity.
- [ ] Có mapping PVC ↔ volume/snapshot/backend thực tế và external resources.

### B. Khả năng bảo vệ

- [ ] Backup có lịch, retention và cảnh báo khi thất bại/quá hạn.
- [ ] Backup được lưu độc lập với failure domain cần chống.
- [ ] Có encryption, RBAC, audit, secret rotation và protection khỏi xóa trái phép.
- [ ] Có checksum/integrity hoặc kiểm chứng tương đương.
- [ ] Có khả năng phục hồi với phiên bản Kubernetes, CSI, DB và operator hiện tại.

### C. Khả năng phục hồi

- [ ] Đã chọn và thử restore point theo RPO.
- [ ] Đã đo thời gian dựng cluster/control plane và phục hồi dữ liệu theo RTO.
- [ ] Có trình tự Namespace/CRD/RBAC/Secret/Storage/Workload rõ ràng.
- [ ] Đã kiểm tra PV/PVC và bytes dữ liệu sau restore.
- [ ] Đã kiểm tra API availability, EndpointSlice, DNS/Ingress và user SLI.
- [ ] Đã đối soát dữ liệu và kiểm tra giao dịch quan trọng.
- [ ] Có quyết định cutover/rollback và người chịu trách nhiệm.

## 17. Ghi nhớ

1. **Sao lưu đối tượng API** giữ cấu hình và desired state. Manifest PVC chỉ là yêu cầu storage, không chứa dữ liệu của volume.
2. **Snapshot etcd** lưu trạng thái control plane tại một thời điểm, bao gồm nhiều resource API, nhưng không chứa database files trên PV.
3. **Backup ứng dụng** bảo vệ bytes và giao dịch; có thể cần CSI snapshot, database native backup, WAL/binlog/PITR hoặc backup object store.
4. **Replica không phải backup.** Dữ liệu sai/xóa nhầm có thể lan tới replica; cần restore point độc lập.
5. **RPO và RTO phải được thiết kế theo dịch vụ**, không suy từ việc có file backup hoặc job backup thành công.
6. **Nhất quán giữa các lớp quan trọng.** Restore etcd, PVC và database ở các mốc khác nhau có thể gây sai lệch.
7. **Secrets và encryption keys là một phần kế hoạch DR.** Backup chứa Secret phải được bảo vệ; mất key có thể khiến snapshot không dùng được.
8. **Diễn tập restore an toàn trên môi trường cô lập** và kiểm chứng dữ liệu, dependency, readiness và giao dịch là tiêu chuẩn để kết luận backup thực sự có giá trị.

Khi sự cố xảy ra, hãy bắt đầu bằng câu hỏi **“mất đối tượng API, mất trạng thái control plane hay mất dữ liệu ứng dụng?”**. Chọn đúng lớp backup, xác định restore point và đối chiếu trạng thái mong muốn với dữ liệu thực tế sẽ giúp Kubernetes phục hồi an toàn, có thể kiểm chứng và đáp ứng mục tiêu vận hành.
