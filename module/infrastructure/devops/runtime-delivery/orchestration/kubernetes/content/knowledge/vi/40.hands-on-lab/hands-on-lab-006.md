# Triển khai workload có PVC và kiểm chứng dữ liệu qua lần thay Pod

## 1. Mục tiêu và kết quả cần chứng minh

Trong Kubernetes, **Pod là thực thể có vòng đời hữu hạn**: controller có thể tạo Pod mới khi Pod cũ bị xóa, lỗi hoặc thay đổi cấu hình. Dữ liệu ghi vào lớp filesystem có thể ghi của container (*container writable layer*) thường không tồn tại sau khi container được tạo lại. Vì vậy, workload cần dữ liệu bền vững phải ghi vào một nguồn lưu trữ có vòng đời phù hợp, chẳng hạn **PersistentVolume (PV) được sử dụng qua PersistentVolumeClaim (PVC)**.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun Kubernetes, kết nối kiến thức về Pod, StatefulSet, scheduling, storage, bảo mật, giám sát và desired state. Ta triển khai **một StatefulSet chỉ có một replica**, yêu cầu một PVC, ghi tệp dữ liệu thử nghiệm, xóa **chính Pod** rồi kiểm tra controller tạo Pod mới, tiếp tục dùng cùng PVC và đọc được dữ liệu ban đầu.

Điểm cần chứng minh không phải chỉ là `Pod Running` hay `PVC Bound`, mà là ba sự kiện riêng:

1. **Pod được thay thế:** tên Pod có thể giữ nguyên nhưng `metadata.uid` thay đổi.
2. **PVC không bị thay thế:** tên PVC, UID của PVC và PV liên kết vẫn như trước.
3. **Dữ liệu còn nguyên:** nội dung tệp và checksum đọc từ Pod mới khớp giá trị đã lưu trước khi xóa Pod cũ.

### Sau bài thực hành, bạn có thể

- Phân biệt vòng đời Pod/container với PVC/PV và lớp lưu trữ bên dưới.
- Tạo StatefulSet với `volumeClaimTemplates` và dự đoán tên PVC của Pod thứ 0.
- Kiểm tra StorageClass, AccessMode, `volumeBindingMode`, tình trạng `Bound`, Pod Events và CSI attach/mount.
- Ghi dữ liệu giả vào volume, lấy bằng chứng checksum, thay Pod có kiểm soát và kiểm chứng dữ liệu.
- Giải thích khác biệt giữa `ReadWriteOnce` và giới hạn thực tế của một replica.
- Chẩn đoán PVC `Pending`, `FailedMount`, `Multi-Attach`, lỗi quyền tệp và dữ liệu biến mất vì ghi nhầm vị trí.
- Dọn môi trường lab mà không vô tình xóa volume hoặc dữ liệu cần giữ.

> **Phạm vi:** Đây là thí nghiệm về **persistence qua Pod replacement**, không phải bài kiểm tra backup/restore, mất toàn bộ node, hỏng PV, bảo đảm dữ liệu khi storage backend gặp lỗi hoặc tính nhất quán giao dịch của database.

## 2. Bản đồ kiến trúc thí nghiệm

```mermaid
flowchart TB
  USER["Người học: kubectl<br/>context lab đã xác minh"] --> API["Kubernetes API Server"]
  API --> STS["StatefulSet pvc-probe<br/>replicas=1"]
  STS --> POD1["Pod pvc-probe-0<br/>UID=A"]
  STS --> CLAIM["PVC data-pvc-probe-0"]
  CLAIM --> PV["PersistentVolume<br/>provisioner / CSI backend"]
  POD1 -->|"mount /data"| CLAIM
  POD1 -->|"ghi proof.txt"| PV
  DELETE["Xóa riêng Pod cũ"] -.-> POD1
  DELETE --> STS
  STS --> POD2["Pod pvc-probe-0<br/>UID=B, khác A"]
  POD2 -->|"mount lại cùng PVC"| CLAIM
  POD2 -->|"đọc proof.txt<br/>và so checksum"| PV
```

StatefulSet là controller duy trì số replica mong muốn và danh tính ổn định của từng replica. Với tên `pvc-probe` và ordinal `0`, tên Pod dự kiến là `pvc-probe-0`. Khi `volumeClaimTemplates.metadata.name` là `data`, PVC tương ứng thường được đặt tên:

```text
<volume-claim-template-name>-<statefulset-name>-<ordinal>
data-pvc-probe-0
```

Điều quan trọng: **Pod mới và Pod cũ có thể cùng tên nhưng không cùng UID**; PVC được quản lý như đối tượng độc lập và thông thường được giữ lại để sử dụng qua những lần thay Pod. Không suy rằng tên Pod giữ nguyên là cùng một tiến trình/container.

### 2.1. Vì sao dùng StatefulSet thay vì tạo Pod trần?

| Lựa chọn | Có controller thay Pod? | Tính ổn định danh tính lưu trữ | Phù hợp bài học? |
| --- | --- | --- | --- |
| Pod không có controller | Không tự tái tạo sau khi `kubectl delete pod` | Phải tự khai báo PVC khi tạo lại | Chưa thuận tiện cho kiểm chứng desired state |
| Deployment + PVC có sẵn | Có | PVC giữ nguyên nếu tham chiếu đúng | Phù hợp với điều kiện tránh chạy đồng thời nhiều replica không tương thích |
| **StatefulSet + volumeClaimTemplates** | **Có** | **Tên Pod ordinal và PVC ổn định** | **Chọn làm bài thực hành chính** |
| Deployment + `emptyDir` | Có | Dữ liệu gắn với Pod, không bền qua Pod replacement | Dùng làm ví dụ đối chứng, không làm bài chính |

Workload trong lab chỉ chạy một replica để tránh tranh chấp khi dùng `ReadWriteOnce`. Trong production, StatefulSet một replica **không tự đáp ứng HA**: khi Pod bị thay, có thể có khoảng dừng phục vụ. Bài này chủ yếu kiểm tra **dữ liệu tồn tại**, không kiểm tra zero downtime.

## 3. Điều kiện tiên quyết và quy tắc an toàn

### 3.1. Chuẩn bị

- Có một **cluster lab/staging** được phép tạo namespace, Service, StatefulSet, PVC và xóa Pod thử nghiệm. Không dùng cluster production.
- Có `kubectl` và kubeconfig hợp lệ; biết chính xác context dành cho lab.
- Cluster có ít nhất một Node `Ready` với container runtime và CNI hoạt động.
- Có StorageClass hỗ trợ tạo PV động, thường qua CSI driver. Ví dụ sử dụng **default StorageClass**; nếu không có default phải chỉ định lớp lưu trữ hợp lệ.
- Tài khoản có RBAC thích hợp. Có thể bị giới hạn bởi ResourceQuota, LimitRange, Pod Security Admission hoặc chính sách riêng của cluster.
- Có khả năng pull image `busybox:1.36.1` hoặc đã có image tương đương trong registry lab.
- Có vùng lưu trữ kiểm thử ít nhất 1 GiB khả dụng theo chính sách; dung lượng thực được cấp và chi phí phụ thuộc backend.

### 3.2. Đặt context trước mọi thao tác thay đổi

Các ví dụ dùng **Bash/POSIX shell**. Hãy thay chuỗi `YOUR_LAB_CONTEXT` bằng tên context lab thực tế đã được phê duyệt; **không dùng context production**.

```bash
# Chỉ đọc: liệt kê các context.
kubectl config get-contexts

# Thay bằng tên context của cluster lab.
KUBE_CONTEXT="YOUR_LAB_CONTEXT"

# Chỉ đọc: xác minh chính xác endpoint và danh tính cluster.
kubectl --context "$KUBE_CONTEXT" cluster-info
kubectl --context "$KUBE_CONTEXT" get nodes -o wide
kubectl --context "$KUBE_CONTEXT" get storageclass
kubectl --context "$KUBE_CONTEXT" get namespace pvc-lab-006
```

Lệnh `get namespace` cuối có thể trả `NotFound` khi namespace chưa tồn tại; đây là trạng thái dự kiến cho lab mới. Nếu namespace **đã tồn tại**, kiểm tra quyền sở hữu và dữ liệu trước khi dùng; tốt nhất chọn tên namespace lab khác và đổi thống nhất mọi chỗ trong hướng dẫn, **không ghi đè tài nguyên của người khác**.

### 3.3. Quy tắc dữ liệu

1. Chỉ ghi marker văn bản giả, không ghi mật khẩu, token, thông tin khách hàng hoặc dữ liệu production.
2. Không chạy lệnh xóa PVC/PV khi chưa quyết định số phận dữ liệu và **reclaim policy**.
3. Không cần SSH vào node hoặc dùng privileged debug container; ưu tiên lệnh `kubectl` và metadata.
4. Không làm thử nghiệm bằng cách tắt node hoặc xóa volume từ cloud console.
5. Không dùng `hostPath` làm vật thay thế PVC nếu muốn chứng minh khả năng lưu trữ qua Pod thay thế ở backend.
6. Ghi bằng chứng Pod UID, PVC UID, PV name, checksum và timestamp UTC để phân biệt các lần chạy lab.

## 4. Kiểm tra StorageClass và các lựa chọn lưu trữ

Trước khi tạo PVC, xem StorageClass:

```bash
kubectl --context "$KUBE_CONTEXT" get storageclasses -o wide
kubectl --context "$KUBE_CONTEXT" describe storageclass <storage-class-name>
```

Trong đó `<storage-class-name>` là tên thực có từ lệnh trước, không phải chuỗi để gõ nguyên xi.

### 4.1. Những thuộc tính cần hiểu

| Thuộc tính | Ý nghĩa với bài lab |
| --- | --- |
| `provisioner` | Driver/cơ chế tạo volume từ StorageClass, ví dụ CSI provisioner |
| `volumeBindingMode: Immediate` | PVC có thể được provision/bind ngay, trước khi scheduler chọn node |
| `volumeBindingMode: WaitForFirstConsumer` | Provision/bind có thể đợi Pod đầu tiên để xem ràng buộc topology và scheduling |
| `reclaimPolicy: Delete` | Xóa PVC có thể kéo theo xóa PV và dữ liệu backend theo policy/provisioner |
| `reclaimPolicy: Retain` | PV được giữ lại sau khi giải phóng claim; cần quy trình xử lý lại thủ công |
| `allowVolumeExpansion` | Có cho phép mở rộng PVC hay không; không cần thao tác trong lab này |
| `parameters` | Giá trị đặc thù driver/provider, ví dụ tier hoặc zone |

**Đừng vội kết luận PVC `Pending` là lỗi** nếu StorageClass dùng `WaitForFirstConsumer` khi chưa có Pod sử dụng claim hoặc Pod chưa schedule được. Đối chiếu cả Pod Events, StorageClass, node topology và tình trạng provisioner.

### 4.2. Access mode: điều `ReadWriteOnce` có và không bảo đảm

- **`ReadWriteOnce` (RWO):** volume có thể được mount read-write bởi **một node tại một thời điểm** theo semantics của storage; không phải cam kết "toàn cluster chỉ một Pod được ghi". Nhiều Pod trên cùng node vẫn có thể có trường hợp truy cập được volume này.
- **`ReadWriteMany` (RWX):** nhiều node có thể mount read-write nếu backend hỗ trợ; không mặc nhiên bảo đảm giao dịch ứng dụng nhất quán.
- **`ReadOnlyMany` (ROX):** nhiều node có thể mount read-only.
- **`ReadWriteOncePod` (RWOP):** giới hạn mount read-write cho **một Pod** trên volume khi hỗ trợ với CSI và phiên bản hệ thống phù hợp.

Lab dùng **RWO + StatefulSet một replica** để đơn giản. Không xem RWO như cơ chế khóa phân tán hay giải pháp chống hai tiến trình ghi đè file; ứng dụng dữ liệu thực cần concurrency control của chính nó.

## 5. Tạo namespace dành riêng cho lab

**Thao tác thay đổi cluster:** chỉ chạy sau khi xác minh `$KUBE_CONTEXT` là cluster lab và tên namespace chưa thuộc người khác.

```bash
kubectl --context "$KUBE_CONTEXT" create namespace pvc-lab-006

kubectl --context "$KUBE_CONTEXT" get namespace pvc-lab-006
```

Khi namespace dùng Pod Security Admission hoặc ResourceQuota đặc thù, hỏi quản trị lab về policy và điều chỉnh **workload demo** theo chính sách; không nới lỏng RBAC hoặc tắt security policy của cluster để chạy bằng mọi giá.

## 6. Manifest hoàn chỉnh: headless Service và StatefulSet có PVC

Lưu nội dung sau thành file **`pvc-lab.yaml` trên máy thao tác của bạn**. File này chứa Service và StatefulSet, được triển khai **chỉ vào namespace `pvc-lab-006`**.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: pvc-probe-headless
  namespace: pvc-lab-006
  labels:
    app: pvc-probe
spec:
  clusterIP: None
  selector:
    app: pvc-probe
  ports:
    - name: placeholder
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: pvc-probe
  namespace: pvc-lab-006
  labels:
    app: pvc-probe
spec:
  serviceName: pvc-probe-headless
  replicas: 1
  selector:
    matchLabels:
      app: pvc-probe
  template:
    metadata:
      labels:
        app: pvc-probe
    spec:
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: writer
          image: busybox:1.36.1
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args: ["sleep 3600000"]
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

### 6.1. Vì sao manifest này được thiết kế như vậy?

| Trường | Vai trò |
| --- | --- |
| `Service.clusterIP: None` | Tạo headless Service cho danh tính mạng của StatefulSet |
| `serviceName` | Liên hệ StatefulSet với Service quản lý network identity |
| `replicas: 1` | Một Pod ghi dữ liệu; không thử concurrency của nhiều writer |
| `selector.matchLabels` | Khớp template labels để StatefulSet sở hữu Pod |
| `volumeClaimTemplates[].metadata.name: data` | Mỗi ordinal có PVC riêng, ví dụ `data-pvc-probe-0` |
| `requests.storage: 1Gi` | Yêu cầu 1 GiB từ StorageClass/provisioner theo khả năng backend |
| `accessModes: [ReadWriteOnce]` | Yêu cầu volume sử dụng theo RWO |
| `volumeMounts.mountPath: /data` | Tiến trình ghi vào volume thay vì lớp ghi container |
| `runAsUser`/`fsGroup` | Chạy non-root và xin quyền filesystem cho nhóm 10001 khi được hỗ trợ |
| `readOnlyRootFilesystem: true` | Hạn chế ghi ngoài những volume đã mount |
| `args: ["sleep 3600000"]` | Giữ container kiểm chứng tồn tại để thao tác `kubectl exec` |

**Headless Service trong ví dụ không phục vụ HTTP.** Cổng 8080 chỉ là giá trị placeholder để khai báo Service; container BusyBox không mở HTTP listener. Bài này **không** chứng minh lưu lượng Service hoặc readiness nghiệp vụ. Với ứng dụng thật, cần endpoint, Service port và readiness probe đúng chức năng.

**Image và tính tương thích:** `busybox:1.36.1` là image demo công khai; trong cluster chặn registry ngoài có thể cần thay bằng image nội bộ đã kiểm tra, cung cấp `sh`, `sleep`, `cat` và `sha256sum`. Với production nên ghim image digest theo chính sách supply chain. Một số storage backend không hỗ trợ xử lý `fsGroup` như mong muốn; nếu Pod bị từ chối quyền ghi, xem mục xử lý sự cố thay vì chạy root hoặc `chmod 777` ngay.

### 6.2. Nếu không có default StorageClass

Manifest trên **không ghi `storageClassName`**, vì vậy dựa vào việc cluster có default StorageClass phù hợp. Nếu không có default, chọn một StorageClass hiện hữu hỗ trợ RWO và thêm trường sau vào **`volumeClaimTemplates[].spec`**:

```yaml
# Chèn bên trong volumeClaimTemplates[].spec, không phải top-level:
storageClassName: "<TEN_STORAGECLASS_THUC_TE>"
```

Thay placeholder bằng tên StorageClass thực tế. Không tạo StorageClass mới hoặc chỉnh cluster-scoped resource chỉ để chạy lab khi chưa được quản trị hạ tầng cho phép. Nếu default StorageClass vừa được cài sau khi PVC tạo, có thể có hành vi gán default cho PVC chưa chỉ định class tùy cluster; hãy đọc đối tượng PVC thực tế, không suy đoán.

## 7. Validate và triển khai StatefulSet

### 7.1. Kiểm tra manifest trước khi ghi

```bash
# Đọc thông tin cluster đích:
kubectl --context "$KUBE_CONTEXT" get --raw='/version'

# Kiểm tra manifest với API Server; không persist đối tượng.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  apply --dry-run=server --validate=strict -f pvc-lab.yaml
```

Server-side dry-run xác nhận manifest được API/admission của cluster lab chấp nhận vào thời điểm kiểm tra; nó **không** provision PVC thật hay xác nhận container chạy được. Nếu namespace chưa tạo, các object namespaced có thể bị từ chối; vì vậy ở bước 5 đã tạo namespace trước.

### 7.2. Áp dụng manifest trong lab

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 apply -f pvc-lab.yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get statefulset,service,pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  rollout status statefulset/pvc-probe --timeout=300s
```

Chờ StatefulSet sẵn sàng; thời gian provision có thể phụ thuộc StorageClass, zone và CSI. Nếu hết timeout, **đừng liên tục apply lại để chữa lỗi**. Thu bằng chứng theo mục 13.

### 7.3. Kết quả mong đợi

```text
statefulset.apps/pvc-probe     1/1   (Ready)
pod/pvc-probe-0               1/1   Running
persistentvolumeclaim/data-pvc-probe-0  Bound
service/pvc-probe-headless    ClusterIP None
```

Đây là ví dụ diễn giải, không phải output nguyên văn cố định của một phiên bản `kubectl`. Pod `Running/Ready` trong lab chủ yếu cho biết tiến trình `sleep` đang chạy; **chưa chứng minh** có thể ghi dữ liệu nếu chưa thử `/data`.

## 8. Ghi nhận bằng chứng trước khi thay Pod

### 8.1. Kiểm tra Pod, PVC và PV

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0
```

Từ `describe pvc`, xác nhận trạng thái `Bound`, `StorageClass`, `Access Modes`, `Volume`, dung lượng được báo cáo, và Events. Ghi lại tên **PV** trong trường `spec.volumeName` của PVC; PV thường là resource cấp cluster, còn PVC nằm trong namespace.

### 8.2. Ghi UID cũ của Pod và UID của PVC

```bash
# UID của Pod lần đầu:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\n"}'

# UID của PVC và tên PV được bind:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.volumeName}{"\n"}'

# Node đang chạy Pod; Pod mới có thể lên cùng node hoặc node khác:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

**Ghi ba giá trị này vào biên bản** trước khi xóa Pod. Nếu người học chỉ ghi tên `pvc-probe-0`, sau khi thay Pod tên vẫn giống và khó chứng minh controller thực sự tạo một đối tượng Pod mới.

### 8.3. Giải thích "Bound" và "Mounted"

- **PVC `Bound`:** claim đã liên kết với một PV theo cơ chế binder/provisioner.
- **Pod `Running`:** container đã được runtime khởi chạy.
- **Volume mount thực tế:** kubelet/CSI mount vào container đúng đường `/data`.
- **Ứng dụng ghi đọc được:** phải kiểm tra bằng thao tác dữ liệu thật.

Không dùng một trong bốn tín hiệu để thay thế ba tín hiệu còn lại. Một PVC `Bound` vẫn có thể `FailedMount`; một Pod `Running` có thể ghi vào nhầm `/tmp` thay vì PVC; và một volume mount thành công vẫn có thể không có quyền ghi.

## 9. Ghi dữ liệu giả và lưu checksum

Ở bước này ta tạo một tệp xác nhận **trên đường mount `/data`**. Chỉ ghi vào thư mục của bài lab.

### 9.1. Xác minh tiến trình và filesystem

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- id

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- df -h /data

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- ls -ld /data
```

`df` và `ls` kiểm tra mount và metadata, nhưng vẫn chưa chứng minh một lần ghi thành công. Nếu image không có `df` hoặc `sha256sum`, dùng image lab phù hợp hoặc công cụ debug được phép; không thay image production chỉ để thêm tiện ích.

### 9.2. Ghi marker, flush và lấy checksum

```bash
# Chỉ tác động vào volume thử nghiệm /data của Pod lab.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- sh -c \
  'set -eu; umask 077; printf "pvc-lab-006:sample-001\n" > /data/proof.txt; sync; cat /data/proof.txt; sha256sum /data/proof.txt'
```

Kết quả nội dung mong đợi:

```text
pvc-lab-006:sample-001
<SHA256_64_KY_TU_HEX>  /data/proof.txt
```

`sync` cố gắng đẩy các thao tác ghi chờ xuống filesystem; **nó không chứng minh storage backend sẽ không bao giờ mất dữ liệu** khi gặp lỗi vật lý. Trong bài lab này, mục tiêu là bảo đảm tệp đã được ghi xong trước khi xóa Pod.

Ghi lại checksum đầy đủ vào biên bản, cùng Pod UID, PVC UID, PV name và timestamp. Không cần đưa checksum vào ConfigMap/Secret vì dữ liệu hoàn toàn giả và không nhạy cảm; mục đích là so sánh.

### 9.3. Kiểm tra lại trước thay Pod

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  sha256sum /data/proof.txt

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  cat /data/proof.txt
```

Nếu file không tồn tại hoặc không ghi được, **dừng trước bước xóa Pod** và điều tra mount/quyền/storage. Không thể kết luận dữ liệu được bảo toàn nếu chưa từng ghi vào PVC thành công.

## 10. Thay thế đúng một Pod để quan sát desired state

Đây là bước **thay đổi cluster** và có thể làm Pod ngừng chạy. Chỉ thực hiện trong lab độc lập, không áp dụng cho database hoặc StatefulSet production chưa có phương án phục hồi.

### 10.1. Xóa Pod hiện tại, không xóa PVC hoặc StatefulSet

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete pod pvc-probe-0 --wait=true
```

**Chỉ xóa Pod**; không chạy `kubectl delete statefulset`, `kubectl delete pvc` hoặc xóa namespace ở đây. StatefulSet vẫn có `spec.replicas: 1`, nên controller sẽ cố tạo lại Pod ordinal 0 để hội tụ về desired state.

### 10.2. Theo dõi Pod mới và trạng thái volume

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  rollout status statefulset/pvc-probe --timeout=300s

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o wide
```

Nếu `get pod pvc-probe-0` trả `NotFound` ngay sau khi xóa, controller có thể chưa tạo xong Pod mới. Kiểm tra lại sau khi thấy StatefulSet tạo Pod, không tạo Pod thủ công với cùng tên để "chữa". Nếu rollout không hoàn tất, xem Events và PVC/CSI.

### 10.3. Tại sao có thể chờ một lúc?

Pod mới có thể cần:

1. Được scheduler chọn Node phù hợp theo requests, node affinity và volume topology.
2. Đợi CSI attach/detach khi volume được chuyển giữa các Node.
3. Mount PV qua PVC và áp dụng quyền filesystem nếu driver/kubelet hỗ trợ.
4. Pull image nếu chưa có trên Node, khởi động container và đạt điều kiện Ready.

Thời gian chờ phụ thuộc StorageClass, provider và phân bố Node. Trường hợp `ReadWriteOnce` có thể xuất hiện `Multi-Attach` nếu Pod cũ/Node cũ chưa giải phóng volume; **đừng cưỡng ép detach trong backend** khi chưa có quy trình quản trị storage.

## 11. Kiểm chứng Pod đã đổi nhưng PVC và dữ liệu vẫn giữ

### 11.1. So UID của Pod và PVC

```bash
# Pod UID MỚI (phải khác UID đã ghi ở bước 8).
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\n"}'

# PVC UID / PV name (phải trùng các giá trị trước khi thay Pod).
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.volumeName}{"\n"}'
```

Đối chiếu:

| Đại lượng | Trước xóa Pod | Sau thay Pod | Kết luận mong đợi |
| --- | --- | --- | --- |
| Pod name | `pvc-probe-0` | `pvc-probe-0` | **Giống**: danh tính ordinal của StatefulSet |
| Pod UID | `<uid-cu>` | `<uid-moi>` | **Khác**: Pod là đối tượng mới |
| PVC name | `data-pvc-probe-0` | `data-pvc-probe-0` | **Giống** |
| PVC UID | `<pvc-uid>` | `<pvc-uid>` | **Giống**: không tạo PVC mới |
| PV name | `<pv-name>` | `<pv-name>` | **Giống** trong bài lab |
| StorageClass | `<storageclass>` | `<storageclass>` | **Giống** |

Một Pod cùng tên có thể được tái tạo nhiều lần; chính UID và thời gian tạo mới là bằng chứng phân biệt các đời Pod. Không dùng container restart count đơn lẻ để thay thế phép so sánh Pod UID.

### 11.2. Đọc lại dữ liệu và checksum từ Pod mới

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  cat /data/proof.txt

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  sha256sum /data/proof.txt
```

**Điều kiện PASS của bài:** Nội dung vẫn là `pvc-lab-006:sample-001` và checksum SHA-256 **khớp tuyệt đối** với kết quả trước khi xóa Pod. Nếu Pod đã Ready nhưng file không tồn tại hoặc checksum khác, bài test **FAIL** cho tới khi xác định được nguyên nhân.

### 11.3. Xem trạng thái PV và Events sau thay Pod

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0
```

Từ Events có thể thấy scheduling, pull image, mount, start container hoặc warning. Event có thời hạn lưu trữ và có thể được gộp; không thấy một Event cũ không chứng minh sự kiện đó chưa từng xảy ra.

## 12. Diễn giải chính xác kết quả và giới hạn kiểm chứng

### 12.1. Chúng ta đã chứng minh được gì?

Khi cả ba bằng chứng ở mục 11 đạt:

- StatefulSet **reconcile được** Pod mong muốn sau khi Pod cũ bị xóa.
- Pod mới sử dụng lại **cùng PVC** đã cấp phát trước đó.
- Tệp nhỏ thử nghiệm đã ghi trên filesystem của PVC được **đọc lại nguyên vẹn** sau khi Pod được thay.

Đó là bằng chứng có giá trị về **persistence qua vòng đời Pod** trong cấu hình và thời điểm thử nghiệm.

### 12.2. Chúng ta chưa chứng minh được gì?

- **Không chứng minh mất Node:** Pod mới có thể được schedule trên cùng Node với Pod cũ.
- **Không chứng minh mất AZ/region:** storage backend có thể cùng failure domain.
- **Không chứng minh backup/restore:** nếu PVC/PV/backend bị xóa hoặc hỏng, dữ liệu có thể mất.
- **Không chứng minh chống ghi đồng thời:** RWO và một replica không thay thế transaction lock/consistency.
- **Không chứng minh throughput/latency:** một tệp nhỏ với SHA-256 không đo IOPS, p95 hay fsync latency thực tế.
- **Không chứng minh ứng dụng Java/DB hoạt động:** container BusyBox chỉ chạy `sleep`, không có service nghiệp vụ.
- **Không chứng minh automatic failover không downtime:** một replica sẽ ngừng phục vụ trong lúc Pod được thay nếu đây là ứng dụng thật.

**Mấu chốt:** đúng claim về kết quả test giúp tránh hiểu lầm rằng "PVC Bound + một lần đọc file" đủ bảo vệ dữ liệu production.

## 13. Xử lý sự cố: Pod `Pending` hoặc PVC không `Bound`

Thu bằng chứng trước khi thay đổi cấu hình:

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pods,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" get storageclasses -o wide
kubectl --context "$KUBE_CONTEXT" get nodes -o wide
```

| Triệu chứng | Khả năng nguyên nhân | Bước xác minh |
| --- | --- | --- |
| PVC `Pending`, không có default StorageClass | Không có provisioner/class được chọn | `get storageclasses`, PVC spec và Events |
| PVC `Pending` với `WaitForFirstConsumer` | Chờ Pod được schedule để quyết định topology | Pod Events, Node labels, volumeBindingMode |
| Event `ProvisioningFailed` | CSI provisioner, quota, backend hoặc zone gặp lỗi | PVC Events, CSI controller logs/metrics được cấp quyền |
| `FailedScheduling: Insufficient cpu/memory` | Pod request vượt allocatable còn lại | `describe pod/node` và Allocated resources |
| `FailedScheduling` do taint/affinity | Node không thỏa constraint | Pod spec, tolerations, node labels/taints |
| `ImagePullBackOff` | Image hoặc registry credential/network | Pod Events, image name/registry access |
| `CreateContainerConfigError` | Config/Secret missing hoặc spec container lỗi | Pod Events và reference |
| `FailedMount` | Volume attach/mount chưa xong hoặc backend lỗi | Pod Events, CSI daemon/controller, PVC/PV |
| `Multi-Attach` | RWO volume còn attached nơi khác hoặc tranh chấp | Pod placement, VolumeAttachment/CSI logs nếu có quyền |
| Pod `Running` nhưng ghi `/data` bị `Permission denied` | UID/GID/ACL/`fsGroup` hoặc mount read-only | `id`, `stat`, securityContext, volume mode |
| `No space left on device` | PVC full, inode hoặc quota backend | `df -h`, `df -i`, metrics/quota chính xác |

### 13.1. Trường hợp `WaitForFirstConsumer`

Nếu StorageClass trì hoãn bind đến khi scheduler có Pod, việc thấy PVC `Pending` **ngay sau apply** có thể bình thường. Hãy xem Pod có được scheduler tìm Node hợp lệ không. Đừng tạo PV thủ công hoặc ép bind PVC chỉ vì chưa thấy `Bound` khi chưa có đủ bằng chứng.

### 13.2. Trường hợp `FailedMount` hoặc `Multi-Attach`

Lưu các mốc thời gian khi Pod cũ terminate, Pod mới schedule và volume được mount. Với backend có thời gian detach/attach đáng kể, lặp lại `delete pod` liên tục có thể làm phức tạp trạng thái. Không dùng `kubectl delete pvc`, xóa `VolumeAttachment`, tắt node hay detach cưỡng bức từ cloud console như thao tác xử lý mặc định; cần runbook CSI/provider khi thực sự bị kẹt.

### 13.3. Trường hợp lỗi quyền

Lab chạy UID/GID 10001 và `fsGroup: 10001`. Một số driver hỗ trợ thay ownership/group khi mount; một số backend như NFS với `root_squash` hoặc chính sách ACL có thể không thực hiện như mong đợi.

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- id

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- ls -ld /data

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- df -h /data
```

So sánh quyền thư mục, mount options, UID/GID, CSI driver, và chỉ sửa theo phương án provisioning/permission được hỗ trợ. **Không chạy `chmod -R 777` hoặc `chown -R` trên volume đang chứa dữ liệu thật** để vượt qua lỗi lab.

## 14. Nếu file biến mất sau thay Pod, điều tra thế nào?

Giả sử Pod mới `Ready`, PVC `Bound`, nhưng `cat /data/proof.txt` báo `No such file or directory`. Đừng vội kết luận Kubernetes làm mất dữ liệu.

### Quy trình điều tra theo bằng chứng

1. Xác nhận lệnh ghi trước đó trả exit code 0, file đọc được **trước** khi xóa Pod và checksum đã được lưu.
2. Xác nhận ứng dụng đã ghi **`/data/proof.txt`** chứ không phải `/tmp/proof.txt` hoặc `/home/...` trên container writable layer.
3. So sánh Pod UID trước/sau: có thật Pod được thay hay chỉ container restart?
4. So sánh PVC UID và PV name trước/sau: có vô tình xóa/tạo lại claim, sửa name hoặc đổi template không?
5. Kiểm tra `volumeMounts` trong Pod mới và claim trong `volumes`/`volumeClaimTemplates`: đường mount còn đúng không?
6. Xem liệu có tác vụ trong init container, application startup hoặc script nào ghi đè file bằng nội dung mặc định mỗi lần Pod chạy không.
7. Kiểm tra filesystem/backend, CSI Events và consistency của dữ liệu; có bị lỗi read-only, I/O hoặc quota không?
8. Nếu có backend lỗi hoặc dữ liệu thật quan trọng, dừng thao tác thử nghiệm và theo quy trình điều tra/backup phục hồi; không tiếp tục tạo Pod mới cho đến khi hiểu nguyên nhân.

**Một lỗi thiết kế thường gặp:** script startup luôn chạy `echo "default" > /data/proof.txt`. File tồn tại sau thay Pod nhưng checksum thay đổi vì **ứng dụng ghi đè**, không phải PVC không giữ dữ liệu.

### 14.1. Phân biệt container restart với Pod replacement

| Sự kiện | Pod UID | PVC | Dữ liệu trên writable layer | Dữ liệu trên PVC |
| --- | --- | --- | --- | --- |
| Container trong cùng Pod restart | Giữ nguyên | Thường giữ nguyên | Không nên phụ thuộc tính bền vững | Theo semantics volume và ứng dụng |
| Pod bị controller tạo lại | **Thay đổi** | Giữ nguyên nếu reference/claim đúng | Thường mất theo container/Pod cũ | Có thể đọc lại nếu backend còn dữ liệu |
| PVC bị xóa và cấp lại PV mới | Có thể bất kỳ | **UID thay đổi** | Không liên quan | Không được bảo đảm; có thể trống |
| PV/backend bị mất | Có thể bất kỳ | Có thể vẫn `Bound` hoặc bị lỗi | Không liên quan | Có nguy cơ mất dữ liệu, cần backup/DR |

Bảng chỉ mô tả trường hợp điển hình. Tính bền của từng volume type, storage provider và cơ chế ghi dữ liệu cụ thể phải được xác minh.

## 15. Mở rộng tư duy: Deployment có PVC khác StatefulSet thế nào?

Đôi khi một workload chỉ cần **một PVC được tạo sẵn** và không đòi network identity ổn định. Khi đó Deployment cũng có thể mount PVC:

```yaml
# Trích đoạn Deployment Pod template, không phải manifest hoàn chỉnh.
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.test/app:verified-tag
          volumeMounts:
            - name: durable-data
              mountPath: /data
      volumes:
        - name: durable-data
          persistentVolumeClaim:
            claimName: existing-claim
```

Deployment **không tự tạo PVC riêng cho mỗi replica** bằng `volumeClaimTemplates` như StatefulSet. Với một PVC `ReadWriteOnce` dùng chung, chiến lược rolling update của Deployment có thể tạo Pod cũ và mới cùng lúc; nếu chúng rơi trên các Node khác nhau, CSI có thể báo lỗi attach/multi-attach. Nếu cần một Pod duy nhất dùng RWO, có thể cần `strategy.type: Recreate`, nhưng thao tác này vẫn có downtime và phải kiểm tra vòng đời attach/detach.

Với StatefulSet trong lab, claim `data-pvc-probe-0` được gắn với ordinal 0, giúp kiểm chứng danh tính storage rõ hơn. Với ứng dụng Java thực, chọn controller và chiến lược deployment dựa trên nhu cầu dữ liệu, concurrency, backup và khả năng chịu lỗi, **không chọn StatefulSet chỉ vì có PVC trong mọi trường hợp**.

## 16. Dữ liệu bền vững không thay thế backup hoặc kiểm tra tính nhất quán

PVC giúp tách vòng đời dữ liệu khỏi một Pod, nhưng **không phải bản sao lưu**:

- Xóa PVC có thể kích hoạt `reclaimPolicy: Delete` và xóa volume backend.
- Xóa dữ liệu nhầm trong ứng dụng vẫn xảy ra trên PVC và được nhìn thấy sau Pod restart.
- Backend có thể hỏng, mất zone/region, hết dung lượng, sai quyền hoặc chậm I/O.
- Filesystem snapshot khi database đang ghi không mặc nhiên là application-consistent.
- Volume có thể `Bound` nhưng dữ liệu không đọc được nếu CSI hoặc backend lỗi.

Với workload thực như PostgreSQL, Kafka, Redis có persistence hoặc một dịch vụ Java ghi tệp nghiệp vụ, cần thêm:

1. Chính sách backup/snapshot được kiểm chứng bằng **thử restore**.
2. Kiểm soát transaction, fsync/checkpoint, đồng thời ghi và thứ tự khởi động phù hợp.
3. Monitoring capacity/inode, latency read/write, error rate, attach/mount Events.
4. RPO/RTO và kịch bản mất node, mất volume, mất region theo yêu cầu.
5. Kiểm thử dữ liệu sau rollout, drain và cập nhật CSI/StorageClass/cluster.

**Tổng kết về phạm vi:** Lab này có thể PASS dù chưa có backup nào. Đó là kết quả đúng đối với mục tiêu Pod replacement, nhưng hoàn toàn không đủ để kết luận hệ thống bảo vệ dữ liệu production.

## 17. Quan sát và ghi lại timeline thay Pod

Một báo cáo vận hành tốt nên có timestamp UTC, Node, Pod UID và bằng chứng dữ liệu:

| Mốc | Việc cần ghi |
| --- | --- |
| T0 — trước ghi | Cluster/context, namespace, StorageClass, PVC/PV identifiers |
| T1 — ghi dữ liệu | Pod UID A, nội dung `proof.txt`, SHA-256 |
| T2 — trước delete | PVC UID, PV name, Pod Ready, không có cảnh báo mount |
| T3 — delete Pod | Lệnh và thời gian, chỉ đích `pvc-probe-0` |
| T4 — Pod mới xuất hiện | Pod UID B, Node mới/cũ, mount/attach Events |
| T5 — sau đọc | Nội dung và SHA-256 khớp T1; PVC UID/PV name giữ nguyên |

Lệnh quan sát (chỉ đọc):

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 -o yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get events --sort-by=.metadata.creationTimestamp
```

Đối với một cuộc diễn tập dài, nên có hệ thống lưu log/Event/metric tập trung vì Events có thời gian lưu và Pod cũ có thể đã bị garbage-collect. Đừng kỳ vọng `kubectl logs --previous` trên Pod mới sẽ cho biết log của Pod UID cũ: tùy runtime và vòng đời Pod, log container trước đó có thể không còn.

## 18. Bài tập mở rộng có kiểm soát

Các bài mở rộng **chỉ dành cho cluster lab và tài nguyên được cấp riêng**, không bắt buộc để hoàn thành kết quả chính.

### Bài A — Chứng minh ghi nhầm sang `emptyDir` sẽ mất dữ liệu

Tạo **workload thử nghiệm khác**, dùng `emptyDir` để ghi marker vào một đường dẫn riêng. Sau khi xóa **Pod** và controller tạo Pod mới, kiểm tra marker có còn không. Với `emptyDir`, dữ liệu gắn với vòng đời Pod; xóa Pod khiến dữ liệu cũ không được giữ lại cho Pod mới.

So sánh với `/data` trên PVC của bài chính. Không thay volume trên StatefulSet đang chứa dữ liệu để thực hiện đối chứng; dùng namespace hoặc workload lab riêng.

### Bài B — Quan sát `WaitForFirstConsumer`

Nếu cluster có StorageClass sử dụng chế độ này, tạo một bài test độc lập với PVC/Pod mới và xem Event từ `Pending` đến `Bound` theo quyết định scheduling. Phân biệt **chờ topology hợp lệ** với **lỗi provisioner**. Không sửa StorageClass mặc định của cluster dùng chung.

### Bài C — Quan sát chuyển node

Chỉ khi có **ít nhất hai Node lab**, CSI hỗ trợ detach/attach và được phép bảo trì, có thể thử chuyển Pod sang Node khác bằng phương án scheduling/cordon phù hợp được runbook phê duyệt. Cần đủ capacity, xem taints, topology, PDB và thời gian attach.

Không tự tắt Node, cưỡng ép tháo volume hoặc xóa VolumeAttachment để tạo tình huống lỗi. Nếu Pod thay thế vẫn lên cùng Node, chỉ kết luận **persistence qua thay Pod**, không tự ghi PASS cho bài "di chuyển qua Node".

### Bài D — Ghi nhiều mẫu và checksum

Thử ghi nhiều file test với số thứ tự rồi tính checksum trên từng file; sau thay Pod xác nhận đủ số lượng và checksum. Với database sandbox, có thể dùng transaction marker và truy vấn kiểm tra, nhưng phải dùng cơ chế database-consistent riêng. Không đánh giá độ bền của hệ thống giao dịch lớn chỉ qua một lệnh `sha256sum`.

## 19. Dọn dẹp lab và bảo toàn dữ liệu

**Cảnh báo quan trọng nhất:** xóa namespace có thể xóa PVC; khi StorageClass/PV dùng `reclaimPolicy: Delete`, thao tác đó có thể làm mất dữ liệu trên backend. Không chạy cleanup khi cần giữ dữ liệu để điều tra, đối chiếu hoặc làm bài sau.

### 19.1. Kiểm tra trước khi xóa

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get statefulset,service,pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.spec.volumeName}{"\n"}'

# Đọc PV mà claim đang liên kết, thay bằng tên thực tế:
kubectl --context "$KUBE_CONTEXT" get pv <pv-name> \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

Nếu dữ liệu cần giữ, **dừng ở bước chỉ đọc**. Có thể giữ namespace/PVC, hoặc tạo backup/snapshot theo cơ chế được hỗ trợ; verify backup trước khi cleanup. Không giả định rằng StatefulSet/PVC retention policy của mọi cluster đều giống nhau.

### 19.2. Chỉ xóa khi đã chấp nhận mất toàn bộ dữ liệu giả

Với lab riêng và dữ liệu không cần nữa, quy trình minh họa:

```bash
# Thao tác thay đổi cluster: bảo đảm chỉ nhắm vào lab.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete statefulset pvc-probe

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete service pvc-probe-headless

# CHỈ sau khi đã quyết định xóa volume/dữ liệu test:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete pvc data-pvc-probe-0
```

**Không dùng `kubectl delete namespace pvc-lab-006` làm lệnh dọn dẹp mặc định trước khi đánh giá PV/PVC**, vì nó cũng yêu cầu xóa các resource namespaced còn lại. Với StatefulSet, chính sách `persistentVolumeClaimRetentionPolicy` nếu được cấu hình khác mặc định có thể ảnh hưởng việc xóa PVC khi scale/delete; luôn xem spec thực tế trước khi xóa controller. Lệnh `delete pvc` có thể dẫn tới xóa PV và dữ liệu backend hoặc chuyển PV sang `Released` tùy reclaim policy và driver.

Sau khi chắc chắn đã dọn tài nguyên namespaced và storage, mới xem xét xóa namespace lab theo quy trình của môi trường. Không chạy lệnh cleanup trên production để thử rằng "nó chỉ xóa Pod".

## 20. Biên bản kiểm chứng mẫu

```text
LAB_ID: K8S-PVC-POD-REPLACE-006
Owner: <nguoi-thuc-hien>
Cluster context: <context-lab-da-xac-minh>
Namespace: pvc-lab-006
Controller: StatefulSet pvc-probe, replicas=1
Pod name: pvc-probe-0
StorageClass: <ten-class>
AccessMode: ReadWriteOnce
PVC name: data-pvc-probe-0
PVC UID before/after: <uid> / <uid>
PV name before/after: <pv> / <pv>
Pod UID before: <uid-A>
Pod UID after:  <uid-B>
Pod node before/after: <node> / <node>
Data path: /data/proof.txt
Marker: pvc-lab-006:sample-001
SHA-256 before: <hash-A>
SHA-256 after:  <hash-B>
File readable before/after: YES / YES
Observed warning events: <none-or-details>
Start/end UTC: <timestamps>

ACCEPTANCE:
  Pod UID A != Pod UID B: PASS | FAIL
  PVC UID unchanged:     PASS | FAIL
  PV name unchanged:     PASS | FAIL
  Marker unchanged:      PASS | FAIL
  SHA-256 A == B:        PASS | FAIL
  Pod after replacement Ready: PASS | FAIL

RESULT: PASS | FAIL | BLOCKED
LIMITATIONS: <storage-class-specific-or-test-gaps>
NEXT_ACTION: <cleanup-or-further-investigation>
```

**Lưu ý:** Biên bản không cần chứa credential hoặc đường dẫn secret. Có thể ghi image digest và phiên bản CSI/cluster nếu bài tập đòi truy vết kỹ hơn.

## 21. Checklist tự đánh giá

| Câu hỏi | Bằng chứng PASS |
| --- | --- |
| Đang ở đúng cluster lab? | `KUBE_CONTEXT` và endpoint đã kiểm tra |
| Namespace chỉ dành cho bài học? | `pvc-lab-006` không chứa workload của người khác |
| StorageClass/provisioner phù hợp? | Default hoặc class được chỉ định có hỗ trợ RWO |
| Pod và PVC đã được tạo? | StatefulSet `1/1`, Pod chạy, PVC `Bound` |
| Đường `/data` thực sự mount PVC? | `volumeMounts`, `df` và PVC/PV references |
| Ghi file trước khi xóa Pod thành công? | `cat` và `sha256sum` trước delete |
| Chỉ xóa Pod, không xóa claim? | Lệnh delete nhắm `pod/pvc-probe-0` |
| Pod mới thực sự được tạo? | Pod UID mới khác UID cũ |
| Cùng PVC được tái sử dụng? | PVC UID và PV name trước/sau trùng |
| Nội dung và checksum còn nguyên? | `proof.txt` và SHA-256 khớp |
| Có kiểm tra warnings/Events? | `describe pod/pvc` và Events |
| Hiểu kết quả không chứng minh DR/backup? | Ghi giới hạn của bài trong báo cáo |
| Cleanup có đánh giá reclaim policy? | Không xóa PVC/PV/namespace vô ý |

## 22. Tổng kết

Trong Kubernetes, controller duy trì **trạng thái mong muốn của workload**, còn PVC/PV cung cấp một vòng đời lưu trữ **có thể độc lập với vòng đời Pod**. Với StatefulSet một replica, khi xóa riêng Pod `pvc-probe-0`, controller tạo lại Pod có **UID mới** nhưng vẫn sử dụng PVC `data-pvc-probe-0`. Bài thực hành chỉ đạt khi **PVC/PV identity không đổi và nội dung cùng checksum dữ liệu trên `/data` vẫn đọc được**.

Kết quả minh họa cách triển khai và khắc phục sự cố workload có dữ liệu trên cluster: xác minh StorageClass, CSI, quyền truy cập, scheduling, Events và tính bền qua lần thay Pod. Trong môi trường thật, cần bổ sung replica/availability phù hợp, giám sát storage và chiến lược backup/restore, vì **PVC persistence không đồng nghĩa bảo vệ khỏi mất volume hoặc hỏng dữ liệu**.
