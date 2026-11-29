# Sao lưu, phục hồi thử và đối chiếu dữ liệu cùng cấu hình

Trong Kubernetes, một Deployment có thể được tạo lại từ manifest và một Pod mới có thể nhận cùng tên Service, nhưng **dữ liệu mà ứng dụng từng ghi** không nhất thiết tồn tại trong những bản khai báo đó. Ngược lại, một bản snapshot PVC có thể chứa đầy đủ dữ liệu nhị phân nhưng không mang theo Secret, ConfigMap, RBAC, StorageClass, cấu hình CSI, phiên bản image hoặc thông tin cần thiết để ứng dụng đọc được dữ liệu. Vì vậy, kiểm chứng backup không dừng ở câu hỏi “đã có file backup chưa?”, mà phải trả lời: **có thể phục hồi một dịch vụ hoạt động và đối chiếu được dữ liệu lẫn cấu hình hay không?**

Bài **thực hành tổng hợp** này xây dựng một kịch bản sao lưu và phục hồi thử trên Kubernetes, kết nối kiến thức về Namespace, Deployment, Service, PVC/PV, scheduling, RBAC, mạng, storage và các controller đối chiếu trạng thái mong muốn. Người học sẽ tạo workload lab có ConfigMap và PVC, ghi dữ liệu mẫu, lưu bản sao cấu hình và dữ liệu, khôi phục vào **namespace độc lập**, rồi kiểm tra checksum, cấu hình, availability và đường truy cập. Những phần mở rộng sẽ giải thích cách đưa phương pháp đó lên mức production với database, CSI VolumeSnapshot, công cụ backup Kubernetes và kế hoạch khôi phục khi cả cluster bị mất.

**Nguyên tắc xuyên suốt:** chỉ gọi một bản sao lưu là *đáng tin* khi đã diễn tập phục hồi trong môi trường phù hợp, xác minh dữ liệu đúng và đo thời gian thực tế. Backup có thể tạo thành công nhưng restore thất bại vì khóa mã hóa bị mất, volume không tương thích vùng, CRD chưa sẵn sàng hoặc credential của ứng dụng không còn hợp lệ.

> **An toàn:** toàn bộ thao tác thay đổi trong bài chỉ dành cho cluster/namespace lab được cấp phép. Không thử bằng cách xóa PVC, PV, Namespace, Secret, StorageClass, VolumeAttachment hoặc database production. File `orders.csv` trong lab chứa dữ liệu giả, tuyệt đối không dùng file thật có thông tin khách hàng. Các lệnh Linux shell mẫu giả định Bash, `kubectl` và tiện ích `sha256sum`/`mkdir` có sẵn trên máy thực hành; điều chỉnh tương ứng cho hệ điều hành khác.

## 1. Kết quả học tập và tiêu chí hoàn thành

Sau bài lab, người học cần làm được các việc sau:

1. Phân loại tài nguyên cần khôi phục: **cấu hình khai báo**, **dữ liệu ứng dụng**, **Secret/khóa**, **trạng thái API** và **phụ thuộc ngoài cluster**.
2. Xác định RPO, RTO, phạm vi backup, consistency và khả năng restore vào một failure domain độc lập.
3. Sao lưu manifest/ConfigMap dưới dạng **source of truth có phiên bản** và dữ liệu PVC bằng một cơ chế phù hợp với tính chất lab.
4. Tạo namespace đích riêng, chuẩn bị tài nguyên qua manifest rồi **đưa dữ liệu vào PVC mới** mà không đụng vào namespace nguồn.
5. So sánh **nội dung dữ liệu**, **file cấu hình**, **phiên bản image**, **PVC/StorageClass** và **khả năng phục vụ request**.
6. Phân biệt các trạng thái `Running`, `Ready`, PVC `Bound`, Deployment `Available` và **business check**.
7. Tạo một sai khác có kiểm soát trong **bản restore**, phát hiện bằng checksum/diff và sửa mà không phá bản nguồn.
8. Lưu bằng chứng, chỉ rõ phạm vi bài đã kiểm tra và những vấn đề cần giải quyết trước khi áp dụng production.

### 1.1. Điều kiện đạt của bài lab

| Hạng mục | Điều kiện đạt | Bằng chứng |
| --- | --- | --- |
| Cô lập | Nguồn và bản restore ở hai namespace khác nhau, PVC khác nhau | `kubectl get pvc -A`, Pod/PVC UID |
| Backup dữ liệu | File backup tồn tại, hash khớp dữ liệu nguồn tại checkpoint | `sha256sum` tại nguồn và trên bản backup |
| Backup cấu hình | Có manifest gốc đã review và bản ghi cấu hình live | File manifest, lệnh `kubectl get ... -o json` |
| Restore dữ liệu | File trong volume đích có hash đúng bằng checkpoint | `sha256sum` bên trong Pod đích |
| Restore cấu hình | ConfigMap, image, mount, Service, tài nguyên khai báo có giá trị dự kiến | So sánh `kubectl get`/`exec`/manifest |
| Khả dụng | Deployment Ready và Service phục vụ file đã phục hồi | `rollout status`, HTTP GET có kiểm soát |
| Kiểm thử sai khác | Thay đổi dữ liệu ở **đích** làm checksum sai; restore lại khôi phục đúng | Hash trước/sau, log bước sửa |
| Giới hạn | Báo cáo không tuyên bố đã thử DR production, database hoặc multi-zone nếu chưa làm | Danh mục “chưa kiểm chứng” |

Một lần `kubectl apply` thành công chỉ xác nhận desired state đã được gửi vào API. **Không** đủ để đánh dấu khôi phục xong nếu Pod chưa Ready, volume chưa mount hoặc dữ liệu không được đối chiếu.

## 2. Bản đồ những thứ cần sao lưu trong Kubernetes

### 2.1. Năm lớp trạng thái khác nhau

```mermaid
flowchart TD
    G["Git / Helm / Kustomize / IaC: cấu hình mong muốn"] --> API["Kubernetes API objects"]
    API --> D["Deployment / Service / ConfigMap / RBAC"]
    API --> C["CRD / CR / Operators"]
    API --> P["PVC -> PV -> CSI backend volume"]
    P --> DATA[("File / Database / Queue data")]
    EXT["IAM, Registry, DNS, LB, KMS / CA ngoài cluster"] --> D
    EXT --> P
    BK["Kế hoạch backup nhiều lớp"] -.-> G
    BK -.-> API
    BK -.-> DATA
    BK -.-> EXT
    RS["Restore vào môi trường cô lập"] --> CHECK["Đối chiếu cấu hình + dữ liệu + chức năng"]
```

| Lớp | Ví dụ | Lưu ở đâu và nên phục hồi thế nào? |
| --- | --- | --- |
| **Cấu hình nguồn** | Deployment, Service, ConfigMap, NetworkPolicy, HPA, RBAC, Helm values | Git/OCI artifact/IaC có revision; áp lại theo thứ tự dependency |
| **Object/API state** | CRD, custom resources, status điều khiển, Helm release metadata | Backup resource phù hợp; lưu CRD/CR và cân nhắc hệ thống sở hữu |
| **Dữ liệu ứng dụng** | PostgreSQL, file upload, hàng đợi, dữ liệu trên PVC | Backup ứng dụng nhất quán, snapshot/replication hoặc file-level backup đã được kiểm chứng |
| **Secret/khóa** | DB credential, Redis password, TLS private key, encryption key | Secret store/KMS và backup mã hóa, RBAC, rotation, kiểm soát truy cập |
| **Phụ thuộc bên ngoài** | IAM, cloud load balancer, DNS, object storage, registry, volume backend | IaC/provider recovery runbook, cấu hình và quyền phù hợp |

**Không nên “backup nguyên Pod” rồi mong Pod cũ chạy tiếp.** Pod là process có thể bị thay; phần quan trọng nằm ở desired manifest, dữ liệu bền vững và hệ thống ngoài. Những field như `status`, `resourceVersion`, `uid` và `managedFields` thường do API server/controllers quản lý; export `kubectl get ... -o yaml` là bằng chứng hữu ích nhưng **không mặc nhiên là file restore có thể apply nguyên vẹn**.

### 2.2. Những gì không được tự động bảo vệ

- `emptyDir` bị mất khi Pod biến mất; writable layer container không phải storage bền vững.
- Backup `Deployment` không chứa nội dung file trong PVC.
- Backup PV/PVC **object** không đồng nghĩa backup bytes của backend volume.
- Snapshot etcd chủ yếu bảo vệ trạng thái Kubernetes API của cluster tự quản lý; **không tự chứa PV data, database ngoài, cloud IAM hay LoadBalancer**.
- Snapshot volume có thể là crash-consistent, không tự đảm bảo transaction nhất quán của database.
- Một file `pg_dump` có thể lưu schema và dữ liệu của một DB nhưng không bao trọn quyền hệ thống/role, kết nối ứng dụng hay dữ liệu ở database khác.
- Sao lưu Secret dạng rõ chữ mà không bảo vệ quyền/khóa có thể trở thành **sự cố an ninh**.

Bài lab sẽ mô phỏng hai lớp căn bản: **manifest/config** và **nội dung file trong PVC**. Phần production mở rộng sẽ thêm các lớp còn lại.

## 3. Lập kế hoạch: RPO, RTO, consistency và failure domain

### 3.1. Hai mục tiêu đo được

- **RPO — Recovery Point Objective:** mức dữ liệu mới nhất được phép mất tính theo thời gian. Ví dụ backup mỗi giờ và RPO một giờ *không* chứng minh mọi dữ liệu trong một giờ đó luôn có thể khôi phục; cần xét đồng bộ ghi, backup job và lag replication.
- **RTO — Recovery Time Objective:** thời gian cho phép để **dịch vụ nghiệp vụ phục hồi đúng mức**, không phải thời gian một CLI báo “restore completed”.

Một kế hoạch còn cần xác định:

| Câu hỏi | Tại sao cần trả lời? |
| --- | --- |
| Backup lấy tại thời điểm nào? | Để gắn dữ liệu với revision cấu hình, không phục hồi schema mới bằng code quá cũ |
| Mức consistency là gì? | File tĩnh có thể copy an toàn khi không có writer; database cần snapshot/backup nhất quán |
| Có mã hóa không? | Đảm bảo backup/Secret không trở thành điểm rò dữ liệu |
| Backup nằm cùng cluster/zone không? | Nếu cluster/zone mất, backup cùng failure domain có thể cũng mất |
| Ai có quyền đọc/restore? | Restore có thể truy cập dữ liệu nhạy cảm và tạo external resource |
| Chiến lược khôi phục nào? | Cùng namespace, namespace mới, cluster mới hay môi trường khác vùng |
| Phụ thuộc có tồn tại ở đích? | StorageClass, CSI, CRD/operator, image registry, NetworkPolicy, DNS, IAM |
| Cách đo hoàn tất là gì? | Hash/row counts/transaction, HTTP smoke test, health, logs và SLO |

### 3.2. Định nghĩa điểm phục hồi

Một **recovery point** phải có mô tả đủ để lặp lại, ví dụ:

```text
recovery-point: rp-lab-001
captured-at-utc: <ISO-8601 timestamp ghi khi chạy lab>
source-namespace: backup-lab-src
config-revision: <Git commit hoặc checksum manifest>
data-artifact: dr-evidence/orders.csv
data-sha256: <hash ghi từ nguồn tại checkpoint>
image-reference: busybox:1.36
storage-class: <tên StorageClass thực tế>
source-pvc: lab-data
source-pvc-uid: <UID>
restore-target: backup-lab-dr
consistency: file tĩnh, đã ngừng ghi trước khi copy
operator: <người thực hiện>
```

Các phần trong dấu `<...>` phải được điền bằng **kết quả quan sát thực tế**. Recovery point không nên chỉ là tên tệp backup không gắn với trạng thái cấu hình và timestamp.

### 3.3. Cửa sổ nhất quán và thứ tự hợp lệ

Đối với lab, ta chỉ ghi file một lần rồi **không tiếp tục ghi** trong lúc sao lưu. Vì file không có writer trong cửa sổ copy, checksum trước/sau có thể dùng làm bằng chứng tốt.

Trong ứng dụng thực, có thể cần:

- Backup logic/physical do database hỗ trợ (WAL/binlog/checkpoint, transaction-consistent dump).
- Quiesce/flush hoặc cơ chế snapshot phù hợp với storage driver và ứng dụng.
- Phối hợp dữ liệu từ nhiều volume/DB; snapshot từng volume riêng không tự tạo một transaction chung.
- Transactional outbox/checkpoint để đảm bảo message/side effect không mất hoặc không bị xử lý lặp sau restore.
- Xác định rõ **thời điểm phục hồi dữ liệu** và cách ứng dụng mới hòa giải những giao dịch đã xảy ra sau đó.

Không dùng `kubectl cp` trên volume đang được database ghi liên tục rồi tuyên bố đã tạo backup application-consistent.

## 4. Kiến trúc bài lab: hai namespace, hai PVC, một nguồn dữ liệu

### 4.1. Thành phần

```mermaid
flowchart LR
    subgraph SRC["backup-lab-src: nguồn"]
      SC["ConfigMap lab-config"]
      SP["Deployment/Pod lab-store"]
      SV["Service lab-store"]
      SD[("PVC lab-data: orders.csv")]
      SC --> SP
      SP --> SD
      SV --> SP
    end
    subgraph LOCAL["Bản backup kiểm soát"]
      MAN["app.yaml + revision"]
      FILE["dr-evidence/orders.csv"]
      EVID["Hash và snapshot JSON chỉ để đối chiếu"]
    end
    subgraph DST["backup-lab-dr: restore"]
      DC["ConfigMap lab-config"]
      DP["Deployment/Pod lab-store"]
      DV["Service lab-store"]
      DD[("PVC lab-data mới")]
      DC --> DP
      DP --> DD
      DV --> DP
    end
    SC -.-> MAN
    SD --> FILE
    SP -.-> EVID
    MAN --> DC
    MAN --> DP
    FILE --> DD
```

Hai PVC có **cùng tên** `lab-data` nhưng ở **hai namespace** khác nhau, do đó là hai object độc lập. Với StorageClass dynamic provisioning thông thường, mỗi PVC nhận volume riêng. Tuy vậy, cần **xác minh `spec.volumeName`/PV UID/CSI volume handle thực tế** trước khi cho phép ghi đích để tránh một cấu hình PV tĩnh hoặc storage đặc biệt vô tình trỏ cùng backend.

### 4.2. Điều kiện tiền đề

- Có cluster **lab** với `kubectl` hoạt động; kiểm tra đúng context trước mọi lệnh thay đổi.
- Tài khoản có quyền tạo Namespace, ConfigMap, PVC, Deployment, Service và đọc Pod/Event trong phạm vi cho phép.
- Cluster có StorageClass mặc định hoặc bạn được cung cấp StorageClass hỗ trợ provision PVC cho lab; backend có thể dùng `ReadWriteOnce`.
- Node có thể kéo một image BusyBox được tổ chức cho phép và image có các công cụ `sh`, `cat`, `sha256sum`, `tar`, `httpd`.
- Máy chạy lệnh có đủ dung lượng để lưu bản sao tệp, có công cụ `sha256sum` và có nơi lưu artifact được bảo vệ.
- Không có dữ liệu thật, Secret thật hoặc Pod nào khác cùng sử dụng PVC lab.

Image `busybox:1.36` trong bài chỉ là ví dụ; với môi trường không có Internet hoặc yêu cầu supply-chain, thay bằng image đã được mirror/kiểm duyệt, ghim digest và kiểm tra applet `httpd`. **Không** thay image rồi mặc định kết quả vẫn như nhau; ghi version vào recovery point.

### 4.3. Kiểm tra context và quyền

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n backup-lab-src
kubectl auth can-i create persistentvolumeclaims -n backup-lab-src
kubectl auth can-i get pods -n backup-lab-src
```

Kiểm tra quyền namespace chưa tồn tại chỉ có ý nghĩa khi RBAC/scope cho phép đánh giá; câu trả lời có thể phụ thuộc danh tính và quy tắc tổ chức. Nếu thiếu quyền tạo Namespace, nhờ người quản trị cấp **hai namespace lab** theo chính sách, không dùng cluster-admin một cách tùy tiện.

## 5. Bước 1 — Tạo manifest có thể tái tạo và source-of-truth

### 5.1. Manifest `app.yaml` dùng được trong cả hai namespace

Tạo file `app.yaml` ở thư mục lab với **các resource namespace-scoped không ghi `metadata.namespace`**. Khi apply, truyền namespace đích bằng `-n`. Không áp manifest trong namespace mặc định nếu chưa chủ đích.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-config
data:
  app.properties: |
    application.name=orders-lab
    data.format=csv-v1
    expected.rows=2
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lab-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-store
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: lab-store
  template:
    metadata:
      labels:
        app: lab-store
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: store
          image: busybox:1.36
          command:
            - sh
            - -c
            - exec httpd -f -p 8080 -h /data
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /orders.csv
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            tcpSocket:
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: data
              mountPath: /data
            - name: config
              mountPath: /etc/demo
              readOnly: true
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: lab-data
        - name: config
          configMap:
            name: lab-config
---
apiVersion: v1
kind: Service
metadata:
  name: lab-store
spec:
  selector:
    app: lab-store
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Giải thích thiết kế:**

- ConfigMap là nguồn cấu hình ứng dụng demo, có thể tái tạo từ manifest.
- PVC chứa `orders.csv`, không nằm trong Git và cần sao lưu bytes riêng.
- `Recreate` và một replica làm giảm nguy cơ hai Pod lab cùng ghi file trên một PVC RWO trong rollout. `ReadWriteOnce` không nên được hiểu là cơ chế khóa giao dịch toàn ứng dụng.
- Readiness kiểm tra HTTP GET `/orders.csv`; trước khi ghi/restore dữ liệu, Pod có thể `Running` nhưng chưa `Ready`. Đây là tình huống **có chủ đích** để minh họa sự khác nhau giữa process và dữ liệu sẵn sàng.
- Liveness chỉ kiểm tra TCP, không cố restart Pod mỗi khi file dữ liệu chưa tồn tại. Tín hiệu liveness/ready này đơn giản cho lab, không thay thế probe production.
- BusyBox `httpd` phục vụ nội dung dưới `/data` qua Service nội bộ; không tạo Ingress công khai.
- Không đưa Secret vào manifest lab để tránh dạy cách commit credential trong Git. Production phải có phương án Secret/ExternalSecret và khóa riêng.

### 5.2. Điều kiện về StorageClass

Manifest bỏ trống `storageClassName` để dùng default StorageClass nếu cluster có. Nếu PVC Pending, kiểm tra:

```bash
kubectl get storageclasses
kubectl -n backup-lab-src get pvc lab-data
kubectl -n backup-lab-src describe pvc lab-data
```

Với `volumeBindingMode: WaitForFirstConsumer`, PVC Pending trước khi Deployment tạo Pod **có thể đúng thiết kế**; scheduler cần consumer Pod để quyết định topology. Không tạo gate “PVC phải Bound trước khi tạo Deployment” trong trường hợp đó.

Nếu cluster không có default StorageClass, cần chọn một StorageClass test có thật theo hướng dẫn của platform rồi cập nhật file manifest **trước khi tạo PVC**, không sửa ngẫu nhiên PVC đã Bound. Không dùng `hostPath` trên production hoặc xóa PV/CSI object để “ép” test chạy.

## 6. Bước 2 — Triển khai nguồn và tạo dữ liệu kiểm chứng

### 6.1. Tạo namespace, apply manifest

**Các lệnh dưới đây thay đổi cluster; chỉ chạy trong lab đã được cấp phép.**

```bash
kubectl create namespace backup-lab-src
kubectl create namespace backup-lab-dr

kubectl apply -n backup-lab-src -f app.yaml
kubectl -n backup-lab-src get configmap,pvc,deployment,service
kubectl -n backup-lab-src get pods -l app=lab-store -o wide
kubectl -n backup-lab-src get events \
  --sort-by=.metadata.creationTimestamp
```

Namespace đích được tạo nhưng **chưa apply app** ở bước này. Nếu Pod nguồn chưa Running, chẩn đoán `Pending`, `ImagePullBackOff`, `FailedCreatePodSandBox`, `FailedMount` và Event tương ứng. Vì file chưa có, `kubectl rollout status` **có thể chưa thành công** do readiness thất bại; không xóa Deployment để sửa một điều kiện đã được thiết kế.

### 6.2. Ghi dữ liệu mẫu một lần

Đợi Pod đủ điều kiện thực thi lệnh `exec`: container phải đang chạy và PVC đã mount. Sau đó ghi hai dòng giao dịch giả **không chứa dữ liệu nhạy cảm**:

```bash
# Dữ liệu sinh trong lab; không ghi vào PVC production.
printf 'order_id,amount\nORD-001,100\nORD-002,200\n' |
  kubectl -n backup-lab-src exec -i deployment/lab-store \
    -- sh -c 'cat > /data/orders.csv'
```

Đầu vào stdin được pipe qua `kubectl exec -i`, không cần TTY `-t`. Khi lệnh kết thúc, **ngừng mọi thao tác ghi lên file** để thiết lập một điểm backup ổn định. Nếu app lab hoặc Pod của bạn khác ví dụ, không ghi vào một volume đang được ứng dụng khác sử dụng.

Đọc và tính checksum:

```bash
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /data/orders.csv

kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Kỳ vọng file có header và **hai bản ghi** đúng như dữ liệu vừa tạo. `sha256sum` cho hash theo bytes; nó không tự chứng minh nghiệp vụ database nhất quán trong hệ thống phức tạp, nhưng đủ để so sánh file tĩnh ở lab.

### 6.3. Xác nhận workload nguồn phục vụ

```bash
kubectl -n backup-lab-src rollout status \
  deployment/lab-store --timeout=180s

kubectl -n backup-lab-src get pods -l app=lab-store -o wide
kubectl -n backup-lab-src get pvc lab-data -o wide
kubectl -n backup-lab-src get endpointslices \
  -l kubernetes.io/service-name=lab-store -o yaml
```

Từ container BusyBox đang chạy, thử đường đi Service:

```bash
kubectl -n backup-lab-src exec deployment/lab-store -- \
  wget -qO- http://lab-store.backup-lab-src.svc.cluster.local/orders.csv
```

Lệnh giả định cluster DNS domain là `cluster.local`; một số cụm dùng domain khác. Nếu `wget` applet không tồn tại hoặc NetworkPolicy chặn, dùng công cụ/Pod debug **đã được phép** và kiểm tra cùng đường HTTP. Thử từ cùng Pod giúp xác nhận ít nhất đường request tới ClusterIP Service ở namespace đó, nhưng không chứng minh cross-node hoặc ingress.

## 7. Bước 3 — Tạo backup và ghi dấu cấu hình

### 7.1. Thiết lập thư mục bằng chứng trên máy thực hành

Từ thư mục chứa `app.yaml` trên máy chạy `kubectl`:

```bash
OUT=./dr-evidence
mkdir -p "$OUT"

# Lưu checksum manifest đã dùng; trong thực tế nên gắn Git revision.
sha256sum app.yaml > "$OUT/manifest.sha256"

# Lưu bản chụp live state chỉ để đối chiếu / điều tra.
kubectl -n backup-lab-src get configmap lab-config -o json \
  > "$OUT/configmap-source.json"

kubectl -n backup-lab-src get deployment lab-store -o json \
  > "$OUT/deployment-source.json"

kubectl -n backup-lab-src get pvc lab-data -o json \
  > "$OUT/pvc-source.json"

kubectl -n backup-lab-src get service lab-store -o json \
  > "$OUT/service-source.json"
```

**Quan trọng:** các tệp JSON lấy từ `kubectl get` bao gồm metadata/status do server sinh, phù hợp để đối chiếu nhưng **không nên apply nguyên xi để restore**. Bản cấu hình có khả năng tái tạo ở lab là `app.yaml` đã review và lưu revision. Trong production, Helm/Kustomize/GitOps/IaC có thể là nguồn cấu hình chính thức; phải dùng đúng công cụ sở hữu để khôi phục thay vì áp manifest trích xuất từ live state gây drift.

Tài nguyên `Secret` không được export vào thư mục lab này. Với dữ liệu thật, backup và log phải lưu ở vị trí mã hóa, phân quyền và có retention; một thư mục trên máy cá nhân không phải chiến lược DR production.

### 7.2. Sao lưu bytes từ PVC bằng `kubectl cp`

Lấy Pod đang chạy, copy file ra máy thực hành:

```bash
SRC_POD=$(kubectl -n backup-lab-src get pod \
  -l app=lab-store \
  -o jsonpath='{.items[0].metadata.name}')

echo "Source Pod: $SRC_POD"

kubectl cp \
  "backup-lab-src/$SRC_POD:/data/orders.csv" \
  "$OUT/orders.csv"

sha256sum "$OUT/orders.csv" > "$OUT/orders.sha256"
```

`kubectl cp` thường cần `tar` bên trong container, vì vậy image phải có công cụ phù hợp. Nó không phải giải pháp backup production cho database đang ghi, cũng không tự bảo vệ permission/extended attributes/symlink của toàn bộ filesystem theo mọi cách bạn cần. Ở lab, ta sao chép **một file tĩnh** có checkpoint rõ.

Nếu việc copy lỗi, **không tiếp tục bước restore** rồi đánh dấu thành công. Kiểm tra Pod name, quyền `pods/exec`, đường dẫn, `tar`, mạng tới API server và dung lượng local.

### 7.3. Đối chiếu backup tại thời điểm nguồn không đổi

So sánh hash ở hai nơi:

```bash
# Hash tính bên trong PVC nguồn:
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

# Hash file backup ở máy thực hành:
sha256sum "$OUT/orders.csv"

# Hash ConfigMap đã mount:
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Hai hash của `orders.csv` phải **trùng nhau**. Nếu khác, xem file có bị ghi lại trong lúc copy, lệnh copy có đủ bytes, hoặc có nhầm Pod/namespace không. Hãy tạo recovery point mới sau khi đảm bảo dữ liệu nhất quán; đừng “sửa” backup bằng tay để hash khớp.

Cần lưu:

- Thời điểm lấy backup và thời điểm so sánh.
- Hash manifest `app.yaml`.
- Hash file dữ liệu nguồn và backup.
- Hash file ConfigMap trong Pod, tên image/StorageClass/PV.
- UID PVC/Pod và Node để phân biệt tài nguyên khi Pod được thay.
- Điều kiện nhất quán: **không có writer** trong khoảng đo.

### 7.4. Kiểm tra không sao chép nhầm dữ liệu hoặc cấu hình nhạy cảm

Trước khi lưu ra kho backup thật, phải loại/mã hóa credential, access token, private key, session cookie và dữ liệu người dùng. Ngay cả file `kubectl get deployment -o json` có thể chứa environment variable rõ chữ hoặc cấu hình nhạy cảm nếu ứng dụng triển khai sai. Không tải toàn bộ `Secret` lên ticket hoặc repo công khai để “đủ backup”.

Nếu dữ liệu production có yêu cầu tuân thủ, cần bảo mật ở cả **in transit**, **at rest**, khóa KMS, phân quyền backup/restore, retention và audit trail.

## 8. Bước 4 — Phục hồi vào namespace khác, không làm hỏng nguồn

### 8.1. Vì sao chọn namespace mới?

Bản restore độc lập giúp kiểm chứng:

- Manifest có thể tạo object từ đầu.
- PVC mới nhận volume hợp lệ mà không ghi đè volume nguồn.
- ConfigMap, Service, Deployment và image được tái tạo.
- File backup có thể đưa trở lại một filesystem mới.
- Lỗi ở môi trường restore có thể điều tra mà không ảnh hưởng dịch vụ nguồn.

Namespace khác **không phải failure domain đầy đủ**: cả hai vẫn chia sẻ control plane, Node, CSI backend và có thể cùng zone. Đây là bước đầu của diễn tập; DR thực tế thường cần cluster/region hoặc tài khoản backup độc lập theo mục tiêu.

### 8.2. Tạo tài nguyên đích từ cấu hình gốc

```bash
# Chỉ áp manifest đã review và xác minh không chứa metadata.namespace cố định.
kubectl apply -n backup-lab-dr -f app.yaml

kubectl -n backup-lab-dr get configmap,pvc,deployment,service
kubectl -n backup-lab-dr get pods -l app=lab-store -o wide
kubectl -n backup-lab-dr get events \
  --sort-by=.metadata.creationTimestamp
```

Bản đích có thể hiện `Running` nhưng `Ready=False` vì `orders.csv` chưa tồn tại. Đây là tín hiệu đúng với thiết kế readiness. Đừng đặt gate “Deployment Available trước khi restore dữ liệu” vì sẽ tạo **vòng phụ thuộc**: readiness đợi file; file chỉ được copy sau khi Deployment Ready.

Đợi **container Running/mount hoạt động** để copy, còn gate Ready đặt **sau khi** dữ liệu được phục hồi.

### 8.3. Đối chiếu hai volume không dùng chung backend

Trước khi ghi dữ liệu vào đích:

```bash
kubectl -n backup-lab-src get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl -n backup-lab-dr get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl get pv
```

Thông thường UID PVC và tên PV của hai nguồn là **khác nhau**. Nếu chưa Bound vì `WaitForFirstConsumer`, xem Pod/scheduler/CSI trước. Với storage đặc biệt hoặc PV tĩnh, cần xác minh backend volume handle không trùng; không dựa duy nhất vào hai tên PVC khác namespace.

**Nếu cả hai PVC trỏ tới cùng backend dữ liệu ngoài ý muốn, dừng thử ngay.** Không copy file hoặc thay quyền trên đích cho tới khi xác định được tính độc lập.

### 8.4. Phục hồi file vào PVC đích

Tìm Pod của Deployment đích:

```bash
DST_POD=$(kubectl -n backup-lab-dr get pod \
  -l app=lab-store \
  -o jsonpath='{.items[0].metadata.name}')

echo "Restore Pod: $DST_POD"
kubectl -n backup-lab-dr get pod "$DST_POD" -o wide
```

Chỉ thực hiện khi container đã chạy và volume đã mount:

```bash
# Thao tác GHI DUY NHẤT trên PVC lab ở namespace restore.
kubectl cp \
  "$OUT/orders.csv" \
  "backup-lab-dr/$DST_POD:/data/orders.csv"

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /data/orders.csv
```

**Lưu ý consistency:** mục tiêu ở đây là khôi phục file đơn giản vào PVC không có writer khác, không phải restore database đang chạy. Trong production, có thể phải dừng ứng dụng ghi, restore vào volume/database mới rồi mới mở traffic; thứ tự và khóa cần theo công cụ backup/app.

### 8.5. Chờ trạng thái đúng sau restore

```bash
kubectl -n backup-lab-dr rollout status \
  deployment/lab-store --timeout=180s

kubectl -n backup-lab-dr get pods -l app=lab-store -o wide
kubectl -n backup-lab-dr get pvc lab-data
kubectl -n backup-lab-dr get endpointslices \
  -l kubernetes.io/service-name=lab-store -o yaml

kubectl -n backup-lab-dr exec deployment/lab-store -- \
  wget -qO- http://lab-store.backup-lab-dr.svc.cluster.local/orders.csv
```

Sau restore, readiness HTTP `/orders.csv` kỳ vọng thành công, Deployment có một replica Available và Service route tới endpoint Ready. Bản restore vẫn ở phạm vi lab; không tự tạo Ingress công khai hoặc trỏ DNS khách hàng sang namespace này.

Nếu `rollout status` lỗi, đọc Event và kiểm tra readiness, permissions, file content, CNI/Service hoặc HTTP server trước khi thay đổi manifest.

## 9. Bước 5 — Đối chiếu dữ liệu, cấu hình và hành vi

### 9.1. Đối chiếu dữ liệu bằng checksum và số bản ghi

```bash
echo "SOURCE"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

echo "BACKUP"
sha256sum "$OUT/orders.csv"

echo "RESTORE"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv
```

Kết quả đạt khi **ba hash SHA-256 giống nhau** và file chứa hai dòng dữ liệu như kỳ vọng. Đừng chỉ dựa vào kích thước file: hai file cùng bytes count nhưng nội dung khác vẫn có thể làm ứng dụng sai.

Đọc cả dữ liệu theo ngữ nghĩa:

```bash
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /data/orders.csv

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /data/orders.csv
```

Ở môi trường có database, cần thêm **row count theo bảng, constraint, sequence, schema version, sample query và giao dịch thử trong môi trường cô lập**. Hash file dump đúng chưa chứng minh DB đã restore được hoặc chức năng ứng dụng đúng.

### 9.2. Đối chiếu ConfigMap đã mount

```bash
echo "SOURCE CONFIG"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /etc/demo/app.properties

echo "RESTORE CONFIG"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /etc/demo/app.properties

echo "SOURCE CONFIG HASH"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties

echo "RESTORE CONFIG HASH"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Hash phải khớp. Tên namespace khác nhau là **khác biệt có chủ đích**; không ép mọi field metadata của hai object phải giống nhau. Với ConfigMap mounted dạng volume, cập nhật có thể lan truyền bất đồng bộ; nếu cấu hình được nạp qua environment variable, app thường cần restart để nhận giá trị mới.

### 9.3. Đối chiếu hình dạng workload

```bash
kubectl -n backup-lab-src get deployment lab-store \
  -o jsonpath='{.spec.replicas}{" "}{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n backup-lab-dr get deployment lab-store \
  -o jsonpath='{.spec.replicas}{" "}{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n backup-lab-src get service lab-store \
  -o jsonpath='{.spec.ports[0].port}{" "}{.spec.ports[0].targetPort}{"\n"}'

kubectl -n backup-lab-dr get service lab-store \
  -o jsonpath='{.spec.ports[0].port}{" "}{.spec.ports[0].targetPort}{"\n"}'
```

Kiểm tra thêm:

- Namespace, owner, labels, selectors, resource requests/limits, image, port và volume mount.
- PVC `accessModes`, `resources.requests.storage`, `storageClassName` (có thể được defaulting), tình trạng PV.
- Pod `Ready`, Deployment observedGeneration/availableReplicas, Service EndpointSlice.
- RBAC, NetworkPolicy, ServiceAccount và ConfigMap/Secret cần thiết của một ứng dụng thực.
- Backend và cấu hình bên ngoài: URL database, issuer, IAM role, CA trust, DNS và LoadBalancer.

Không dùng UID, `resourceVersion`, IP Pod, ClusterIP hoặc PV name **bắt buộc bằng nhau** như tiêu chí cấu hình: các định danh này có thể hợp lệ khi khác giữa hai môi trường.

### 9.4. Kiểm tra desired state và live state

Một hướng an toàn là so sánh live resources với **manifest đã review**:

```bash
# Không thay đổi cluster; exit code có thể khác 0 khi phát hiện diff.
kubectl diff -n backup-lab-dr -f app.yaml
```

`kubectl diff` có thể chịu ảnh hưởng bởi defaulting, server-side apply, mutating webhook và field ownership; không thay thế việc đối chiếu những field nghiệp vụ cụ thể. Một kết quả diff khác nhau cần **phân loại**, không mặc định lỗi. Nếu manifest được Helm/GitOps sở hữu, dùng công cụ diff/sync status của hệ thống đó; không apply tay chỉ để làm diff bằng 0.

### 9.5. Ma trận chấp nhận phục hồi

| Loại bằng chứng | Giá trị nguồn | Giá trị phục hồi | Tiêu chí |
| --- | --- | --- | --- |
| File dữ liệu hash | SHA-256 nguồn | SHA-256 đích | **Bằng nhau** tại recovery point |
| Dữ liệu nghiệp vụ | Hai đơn giả và giá trị amount | Hai đơn giả giống nguồn | Không thiếu/trùng/sai |
| ConfigMap hash | SHA-256 cấu hình | SHA-256 cấu hình đích | Bằng nhau, trừ khác biệt môi trường có chủ đích |
| Image/replicas | Manifest/generation | Deployment thực tế | Đúng cấu hình |
| PVC | Volume của namespace nguồn | Volume riêng ở namespace đích | Không dùng chung backend ngoài ý muốn |
| Application readiness | HTTP health và Pod Ready | HTTP health và Pod Ready | Đạt condition mới |
| Service | HTTP GET ở nguồn | HTTP GET ở đích | Trả nội dung đúng |
| Security | Quyền source | Quyền restore theo nguyên tắc tối thiểu | Không mở rộng quyền vô cớ |
| RTO thực đo | Thời điểm bắt đầu restore | Thời điểm smoke test cuối đạt | Trong ngưỡng kế hoạch |
| RPO | Thời điểm recovery point | Dữ liệu được phục hồi | Đáp ứng yêu cầu đã xác định |

## 10. Bước 6 — Cố tình tạo sai khác chỉ trong bản restore

Một backup tốt không chỉ phục hồi “trông có vẻ đúng”, mà còn phải **phát hiện được nội dung sai**. Thực hành với dữ liệu đích giả và có thể phục hồi lại ngay.

### 10.1. Thay đổi file ở namespace đích

```bash
# CHỈ trong namespace backup-lab-dr; không sửa bản nguồn.
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sh -c 'printf "ORD-999,999\n" >> /data/orders.csv'

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

sha256sum "$OUT/orders.csv"
```

Kết quả kỳ vọng: hash của file đích đã thay đổi, **không còn trùng** với backup. Readiness có thể vẫn `True` vì `/orders.csv` tồn tại và HTTP 200; điều này nhấn mạnh rằng **health probe không phải kiểm chứng tính nguyên vẹn dữ liệu**.

### 10.2. Phục hồi lại từ recovery point

```bash
# Chỉ ghi lại file của bản restore trong lab.
kubectl cp \
  "$OUT/orders.csv" \
  "backup-lab-dr/$DST_POD:/data/orders.csv"

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

sha256sum "$OUT/orders.csv"
```

Hash phải trùng trở lại. Ở lab file tĩnh, thao tác replace đơn giản là đủ. Với database production, **không ghi đè file dữ liệu bên dưới một DB đang chạy**; phải restore bằng công cụ/database protocol phù hợp vào hệ thống cô lập và chạy consistency validation.

### 10.3. Diễn tập drift cấu hình bằng quan sát

Có thể so sánh ConfigMap live với `app.yaml` hoặc dùng `kubectl diff` như mục 9.4, rồi mô tả hậu quả nếu người khác đổi `data.format` từ `csv-v1` sang phiên bản không được ứng dụng hỗ trợ. Không cần phá ConfigMap thật để đạt mục tiêu học: chỉ cần hiểu rằng **dữ liệu phục hồi có thể đúng bytes nhưng ứng dụng mới không đọc được vì schema/config thay đổi**.

Bài nâng cao trong sandbox có thể cố tình sửa ConfigMap **ở namespace đích** qua một thay đổi được review, chạy smoke test và khôi phục từ source-of-truth. Với hệ thống GitOps, sửa ở Git/Helm values thay vì giữ live edit có thể bị controller đảo ngược.

## 11. Nâng cấp lab thành chiến lược backup production

### 11.1. Dữ liệu database cần backup theo đúng engine

Nếu ứng dụng dùng PostgreSQL, một bản backup logic thường có thể dùng `pg_dump` với quyền và version hỗ trợ:

```bash
# CHỈ LÀ HÌNH DẠNG LỆNH: chạy từ host/Job được cấp quyền,
# không ghi mật khẩu hoặc URL nhạy cảm vào CLI/ticket.
pg_dump \
  --format=custom \
  --file=orders.dump \
  --dbname=<source-database-connection>

# Kiểm tra cấu trúc archive:
pg_restore --list orders.dump

# Phục hồi vào DATABASE RIÊNG, không ghi đè DB nguồn:
pg_restore \
  --dbname=<isolated-restore-database> \
  --no-owner \
  --no-acl \
  orders.dump
```

Các placeholder không phải tham số kết nối thật; xác thực qua môi trường/secret manager được phê duyệt. Tùy phiên bản PostgreSQL, extension, ownership, tablespace và objects ngoài database cần backup riêng. `pg_dump` thường tạo snapshot nhất quán cho dữ liệu trong phạm vi database được dump, nhưng không bảo vệ **mọi database trên instance, global roles, WAL/PITR configuration hay trạng thái ngoài DB**. Với yêu cầu point-in-time recovery, dùng base backup + WAL/archive/replication đúng chuẩn thay vì chỉ dump định kỳ.

**Bài kiểm chứng cho DB:** restore thành công chưa đủ. Phải chạy SQL đọc các bảng đại diện, row counts, unique constraints, indexes, sequences, schema migration version, quyền và kết nối ứng dụng. Trên DB lớn, đối chiếu checksum/row counts chọn lọc, tính nhất quán giao dịch và dữ liệu nhạy cảm phải theo chính sách. Không chạy query kiểm chứng gây khóa hoặc tải nặng trên production.

### 11.2. Khi nào dùng CSI VolumeSnapshot?

Kubernetes có API `VolumeSnapshot`, `VolumeSnapshotClass` và `VolumeSnapshotContent` nếu snapshot controller, CRD và CSI driver hỗ trợ được cài. Ví dụ tạo snapshot **từ PVC lab**:

```yaml
# Chỉ dùng nếu cluster có VolumeSnapshot CRD/controller và class thật.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: lab-data-snapshot
  namespace: backup-lab-src
spec:
  volumeSnapshotClassName: replace-with-supported-class
  source:
    persistentVolumeClaimName: lab-data
```

Trước khi tạo, đọc:

```bash
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get crd volumesnapshots.snapshot.storage.k8s.io
kubectl -n backup-lab-src get pvc lab-data -o yaml
```

Sau khi tạo trong lab được phép, có thể quan sát `VolumeSnapshot.status.readyToUse` và tình trạng controller. **`readyToUse=true` không phải bằng chứng restore dữ liệu chính xác.** Cần tạo PVC thử từ snapshot qua `dataSource` phù hợp, mount vào Pod khác, so sánh checksum và kiểm tra ứng dụng.

Những giới hạn quan trọng:

- Snapshot thường phụ thuộc driver/backend/zone; không tự là bản backup độc lập ngoài failure domain.
- Không phải mọi driver hỗ trợ snapshot hoặc clone giữa cluster/namespace. VolumeSnapshot namespaced không thể được PVC ở namespace khác tham chiếu trực tiếp một cách mặc định; di chuyển backup cần quy trình phù hợp.
- Snapshot tại block level có thể crash-consistent nhưng chưa transaction-consistent của database.
- Snapshot retention/delete policy và `VolumeSnapshotContent` là tài nguyên quan trọng; xóa nhầm có thể làm mất điểm phục hồi.
- Khả năng restore trên Node/zone mới phụ thuộc StorageClass, driver và backend.

Không tự sửa `VolumeSnapshotContent`, PV hoặc VolumeAttachment để “ép” việc restore; yêu cầu đội storage làm theo runbook.

### 11.3. Công cụ backup Kubernetes như Velero

Với cluster có Velero hoặc giải pháp tương đương, có thể backup object và dữ liệu PV theo các plugin/cơ chế được cấu hình: CSI snapshots, filesystem backup hoặc backend snapshot. **Không được mặc định Velero đã backup bytes PVC** chỉ vì backup CR và Deployment báo hoàn tất.

Ví dụ lệnh **chỉ khi Velero đã được cài và cấu hình đúng**:

```bash
# Tạo backup namespace lab theo policy và location đã phê duyệt.
velero backup create lab-backup-001 \
  --include-namespaces backup-lab-src \
  --wait

# Đọc trạng thái, lỗi và warning của backup.
velero backup describe lab-backup-001 --details
velero backup logs lab-backup-001
```

Trước khi restore thử, kiểm tra phiên bản Velero, BackupStorageLocation, VolumeSnapshotLocation/cơ chế CSI/FSB đang dùng, backup object/plugin, quyền đích, chính sách volume và xử lý resource cluster-scoped. Khi có nguồn và đích cùng cluster, cần kế hoạch namespace mapping, PVC/PV identity và collision thật cụ thể; không restore đè lên namespace production chỉ để kiểm tra.

**Phục hồi độc lập là bài kiểm chứng cần thiết**: tạo môi trường lab khác, restore theo tài liệu công cụ và đối chiếu dữ liệu, cấu hình, application health. Bộ đếm “backup completed” và “restore completed” phải được bổ sung bằng kiểm tra checksum/DB và smoke test.

### 11.4. GitOps/IaC, Helm và cấu hình có thể tái tạo

Nguồn sự thật nên bao gồm:

- Helm chart/app version, `values.yaml` và release commit/revision.
- Kustomize base/overlay, resource transforms, Namespace và NetworkPolicy.
- CRD/CR và phiên bản operator; conversion webhook/certificate cần hoạt động trước restore CR.
- StorageClass/CSI driver, namespace-scoped resource, ServiceAccount/RBAC và image provenance.
- Secret references, external secret store và KMS key backup/rotation.
- Cloud IAM, DNS, load balancer, object storage, subnet/IP và registry connectivity.

Một bản export raw của resource Kubernetes có thể bị kẹt vì UID, `resourceVersion` hoặc field owner. **Thực hành restore chuẩn là dựng lại desired state qua nguồn khai báo đã được review**, để các controller reconcile, rồi đưa dữ liệu bền vững vào nơi đúng.

### 11.5. etcd snapshot có vai trò nào?

Trên cụm **tự quản lý**, snapshot etcd có thể là thành phần của kế hoạch phục hồi control plane và trạng thái API. Nhưng restore etcd ảnh hưởng toàn cluster, certificate, API object UIDs và các controller; phải dùng runbook tương ứng topology/quorum/version. Không dùng `etcdctl snapshot restore` để “khôi phục một ConfigMap” trong lab nhỏ.

Trong cluster **managed**, người dùng thường không được truy cập trực tiếp etcd. Cần dùng API/backup capability của nhà cung cấp, GitOps/IaC, resource backup và storage backup. Dù có snapshot etcd, **PV data và cloud backend nằm ngoài snapshot**.

## 12. Khôi phục ứng dụng có phụ thuộc theo đúng trình tự

Một lỗi restore thường gặp: Deployment app được tạo trước khi Secret, CRD/operator, database hoặc volume đã sẵn sàng. Kubernetes không tự dựng một transaction nguyên tử cho tất cả các manifest. Lập **đồ thị phụ thuộc** và chờ điều kiện đúng.

```mermaid
flowchart TD
    START["Chuẩn bị cluster/namespace đích"] --> INFRA["CSI/CNI/DNS/IAM/Secret store có thể hoạt động"]
    INFRA --> API["Apply Namespace, CRD, RBAC, ConfigMap, Secret references"]
    API --> CTRL["Đợi operator/webhook/API discovery"]
    CTRL --> DATA["Provision PVC / restore dữ liệu nhất quán"]
    DATA --> CHECKSUM["So sánh hash / DB consistency"]
    CHECKSUM --> APP["Triển khai ứng dụng và Service"]
    APP --> READY["Đợi Ready/Available và EndpointSlice"]
    READY --> TEST["Smoke test HTTP, auth, DB/queue, nghiệp vụ"]
    TEST --> DEC{"Dữ liệu + cấu hình + SLO đạt?"}
    DEC -->|Không| STOP["Giữ môi trường cô lập, điều tra, không cắt traffic"]
    DEC -->|Có| DONE["Ghi recovery evidence, RTO/RPO"]
```

### 12.1. Không tạo gate gây deadlock

Với StorageClass `WaitForFirstConsumer`, PVC có thể không Bound cho tới khi có Pod tiêu thụ để scheduler quyết định topology. Đừng chờ `PVC Bound` **trước khi tạo Pod** nếu điều đó khiến cả hai không thể tiến. Có thể deploy một Pod restore chuyên dụng được phép mount PVC, chờ scheduling, sau đó restore dữ liệu và đưa app trở lại.

Tương tự, nếu readiness ứng dụng chỉ đạt khi dữ liệu đã có, **không** chờ Deployment Available trước bước restore. Bài lab đã chủ động để Pod Running nhưng NotReady cho tới khi file `orders.csv` được copy.

### 12.2. Điều kiện chờ phải cụ thể

| Tài nguyên | Điều kiện nên kiểm chứng |
| --- | --- |
| CRD | `Established=True` và API discovery hợp lệ |
| Operator | Deployment Ready, cache sync/CR reconcile, webhook nếu có |
| PVC | Bound vào PV/StorageClass đúng **khi giai đoạn thích hợp** |
| Job restore/migration | `Complete=True` và kết quả dữ liệu hợp lệ |
| Deployment | `observedGeneration` phù hợp, Ready/available replicas |
| StatefulSet | Readiness/quorum/leader, PVC và bản dữ liệu chính xác |
| Service | Selector/port/EndpointSlice Ready và request thật qua đường mạng |
| Ingress/Gateway | Route/certificate/LB/DNS, kiểm thử từ client thích hợp |
| Backup tool | Job/snapshot status, artifacts tồn tại và restore test đạt |
| Ứng dụng | Health/latency, transaction và kiểm chứng dữ liệu nghiệp vụ |

Không dùng một `kubectl wait --for=condition=Ready` chung cho mọi resource; không phải kind nào cũng có condition Ready. Và **không dùng việc resource đã Ready để thay cho dữ liệu đúng**.

## 13. Chẩn đoán lỗi thường gặp trong diễn tập

### Tình huống A: PVC đích Pending mãi

**Quan sát:** Đã apply manifest sang namespace mới, PVC Pending, Pod chưa Running.

**Nguyên nhân có thể:** thiếu default StorageClass; quota/CSI provisioner lỗi; `WaitForFirstConsumer` đang chờ consumer; PV topology/zone không thỏa; thiếu capacity/IP ở Node.

**Bằng chứng:** `kubectl describe pvc`, Pod Events, StorageClass `volumeBindingMode`, CSI/controller logs theo quyền.

**Xử lý:** sửa điều kiện môi trường, không xóa PV/PVC production hoặc ép snapshot. Với delayed binding, cần consumer Pod đúng cách trước khi kết luận backup thất bại.

### Tình huống B: Restore chạy nhưng file hash không trùng

**Quan sát:** File nguồn/backup và file đích đều tồn tại, khác SHA-256.

**Nguyên nhân:** nguồn thay đổi lúc copy; backup bị thiếu bytes; sai file/recovery point; encoding/line ending bị sửa trong quá trình thao tác; restore nhầm Pod/PVC.

**Bằng chứng:** timestamp, source hash trước/sau copy, backup hash, Pod/PVC UID, file size và dữ liệu mẫu.

**Xử lý:** dừng mở traffic, lập checkpoint mới an toàn, copy lại vào môi trường cô lập rồi đối chiếu. Không chỉnh tay dữ liệu để “đạt checksum”.

### Tình huống C: File đúng nhưng ứng dụng không Ready

**Quan sát:** `sha256sum` trùng, Pod Running nhưng readiness fail, Service không có endpoint Ready.

**Nguyên nhân:** image không khớp, config format khác, HTTP port/health path sai, file permission, thiếu Secret, CNI/network policy hoặc dependency chưa sẵn sàng.

**Bằng chứng:** `describe pod`, readiness probe Events, logs, ConfigMap hash, file mode, Service/EndpointSlice.

**Xử lý:** sửa cấu hình/dependency theo source-of-truth, không tắt readiness chỉ để công bố “restore thành công”.

### Tình huống D: Đã restore DB nhưng schema/role không tương thích

**Quan sát:** Dữ liệu có nhưng ứng dụng báo lỗi SQL table/extension/permission.

**Nguyên nhân:** app version khác schema backup; global roles/grants/extension không có; DB restore chạy thiếu bước; migration chưa được áp hoặc áp sai thứ tự.

**Bằng chứng:** schema migration history, DB roles/extensions, restored tables, app startup logs, query mẫu trong sandbox.

**Xử lý:** dựng bản app tương thích recovery point hoặc chạy migration an toàn có kế hoạch; bổ sung backup globals/IaC/roles. Không tự sửa DB production trong khi còn chưa biết điểm khôi phục.

### Tình huống E: Restore ConfigMap đúng nhưng Secret cũ không sử dụng được

**Quan sát:** Pod không connect DB/Redis sau restore vào cluster/region khác, dù Deployment và ConfigMap đúng.

**Nguyên nhân:** Secret không được backup theo chính sách, KMS key không mở được, workload identity/IAM khác, certificate/CA trust đổi hoặc credential đã rotate.

**Bằng chứng:** Pod Events như `CreateContainerConfigError`, secret reference, credential lifecycle, audit log, IAM/KMS errors đã che thông tin nhạy cảm.

**Xử lý:** khôi phục/rotate credential qua secret manager hợp lệ, cập nhật tham chiếu và quyền, thử kết nối. Không xuất private key rõ chữ vào repo hay trao quyền admin rộng để bypass.

### Tình huống F: Backup tool báo thành công nhưng không có bytes PV

**Quan sát:** Velero hoặc công cụ tương đương báo backup Completed, restore được Deployment/PVC object nhưng Pod đọc file bị rỗng hoặc volume mới khác dữ liệu.

**Nguyên nhân:** backup loại resource nhưng không cấu hình CSI snapshot/FSB, storage provider không hỗ trợ, skip volumes hoặc snapshot data không được chuyển sang môi trường đích.

**Bằng chứng:** Backup details/logs, volume backup objects/artifacts, backup location, PV/CSI mapping, restore log.

**Xử lý:** xác định cơ chế bảo vệ volume phù hợp, thực hiện restore test lại trong sandbox. Không đánh đồng “resource metadata backed up” với “application data backed up”.

### Tình huống G: Hai PVC trỏ cùng volume hoặc writer cũ chưa dừng

**Quan sát:** Khi khôi phục StatefulSet, Node cũ `Unknown`, volume chưa detach, Pod mới báo `Multi-Attach` hoặc có dấu hiệu hai nơi cùng ghi.

**Nguyên nhân:** process cũ vẫn hoạt động, storage topology/attach state chưa giải quyết, thao tác force deletion đã bỏ qua xác nhận thực tế.

**Bằng chứng:** Node/PVC/PV/VolumeAttachment, backend storage, Pod deletion timestamp, fencing/quorum và nhật ký ứng dụng.

**Xử lý:** **dừng thao tác ghi**, bảo vệ dữ liệu và thực hiện fencing/restore theo runbook stateful. Không force detach, xóa VolumeAttachment hay format filesystem để vượt lỗi.

### Tình huống H: GitOps liên tục đảo thay đổi khôi phục

**Quan sát:** Đã sửa ConfigMap trực tiếp cho app đọc được dữ liệu nhưng Argo CD/Flux ghi đè lại, hoặc Helm nâng cấp lần sau đưa version cũ về.

**Nguyên nhân:** live edit không khớp source-of-truth; pipeline/chính sách prune/reconcile đang quản lý tài nguyên.

**Bằng chứng:** Application/Kustomization/HelmRelease status, Git revision, drift/diff và ownership annotation/label.

**Xử lý:** chỉnh cấu hình ở nguồn có thẩm quyền, phê duyệt apply/roll-forward theo quy trình. Không tắt GitOps tùy tiện hoặc liên tục `kubectl edit` để giành quyền với controller.

### Tình huống I: Snapshot có ReadyToUse nhưng restore DB thất bại

**Quan sát:** VolumeSnapshot `readyToUse=true`; Pod đích mount được nhưng DB cần WAL recovery, table inconsistent hoặc checksum không hợp lệ.

**Nguyên nhân:** block snapshot crash-consistent nhưng workload đang ghi nhiều volume hoặc thiếu log cần phục hồi transaction.

**Bằng chứng:** snapshot time, DB WAL/redo logs, DB consistency check, bản backup đa-volume, dữ liệu mẫu sau restore.

**Xử lý:** dùng database-aware backup, checkpoint, snapshot coordination hoặc PITR phù hợp; test trên môi trường độc lập. Không tuyên bố RPO/RTO đạt chỉ nhờ status snapshot.

## 14. RTO/RPO, bảo mật, tự động hóa và ghi nhận bằng chứng

### 14.1. Đo RTO thật qua mốc có thể đối chiếu

```text
T0 = bắt đầu thủ tục restore/được quyết định khôi phục
T1 = nền tảng/namespace/CSI/Secret sẵn sàng
T2 = dữ liệu được restore và checksum/DB consistency đạt
T3 = ứng dụng Ready và Service có endpoint
T4 = smoke test nghiệp vụ từ client đại diện thành công
RTO measured = T4 - T0
```

**Không** lấy `T2 - T0` làm RTO của toàn dịch vụ nếu dữ liệu đã restore nhưng ứng dụng chưa thể phục vụ. RTO có thể phải cộng thời gian phê duyệt/chuyển tuyến, DNS TTL, warm cache, replication catch-up hoặc dữ liệu từ các hệ thống khác theo SLO thực tế.

### 14.2. RPO phải tính cả những gì mất sau checkpoint

Nếu recovery point được chụp lúc `09:00` và sự cố xảy ra lúc `09:45`, việc khôi phục đúng dữ liệu `09:00` cho thấy có thể mất các thay đổi trong 45 phút, **nếu không có WAL/replication/log hoặc nguồn đồng bộ bổ sung**. Với hệ thống thanh toán hoặc queue, cần kiểm tra:

- Transaction nào đã commit trước/sau checkpoint.
- Sự kiện/message đã được publish/ack nhưng dữ liệu phục hồi chưa có.
- Idempotency key và outbox có được restore đồng bộ với business state không.
- Cần reconciliation với hệ thống ngoài để tránh gửi lại thanh toán/email hoặc mất tác vụ.
- Có thể dùng PITR đến mốc cụ thể hoặc cần giải pháp RPO thấp hơn không.

RPO không chỉ là chu kỳ CronJob backup; phải đo **điểm dữ liệu cuối thực sự có thể phục hồi** và sai khác nghiệp vụ sau khôi phục.

### 14.3. Bảo vệ kho backup

- Mã hóa dữ liệu backup, key và credential; tách quyền người tạo backup và người có thể restore vào production.
- Dùng kho backup có retention/immutability khi chính sách yêu cầu để giảm rủi ro bị xóa/mã hóa bởi ransomware.
- Không dựa vào duy nhất PVC cùng cluster hoặc snapshot cùng zone nếu mục tiêu là chịu mất cả vùng.
- Định kỳ kiểm tra backup artifact, thời hạn lưu, khả năng giải mã và trạng thái KMS/secret store.
- Ghi audit ai đã đọc/restore, vào môi trường nào và data classification của bản sao.
- Với restore vào sandbox, giới hạn egress, email/webhook/payment để ứng dụng không phát **side effect thật** từ dữ liệu được khôi phục.

Một bản restore database thật ở staging có thể chứa thông tin cá nhân/production secrets; phải có chính sách masking, phân quyền và mạng cô lập. Bài lab sử dụng dữ liệu giả để tránh nguy cơ đó.

### 14.4. Automation nên tách backup success và restore verification

Một pipeline vận hành trưởng thành cần hai loại tín hiệu:

1. **Backup job succeeded:** lịch, artifact, dung lượng, lỗi/warning, encryption và retention.
2. **Restore test passed:** có thể dựng môi trường mới, dữ liệu/config đúng, app Ready, smoke test đạt, thời gian trong ngưỡng.

Nếu không có bài restore test gần đây, không nên đánh dấu hệ thống “DR validated” dù mọi backup job đều xanh. Lịch thử nghiệm cần phù hợp mức độ quan trọng của dịch vụ và thay đổi schema/provider/CSI/CRD.

### 14.5. Mẫu báo cáo thực hành

```text
LAB NAME: Sao lưu, phục hồi thử và đối chiếu dữ liệu cùng cấu hình
CLUSTER CONTEXT: <context>
SOURCE NS: backup-lab-src
RESTORE NS: backup-lab-dr
CONFIG SOURCE: app.yaml
CONFIG REVISION / SHA-256: <value>
IMAGE / APP VERSION: <value>
STORAGE CLASS / BACKEND: <value>
RECOVERY POINT TIME (UTC): <time>
SOURCE PVC UID / PV: <uid>/<pv>
RESTORE PVC UID / PV: <uid>/<pv>
DATA SHA-256 SOURCE: <hash>
DATA SHA-256 BACKUP: <hash>
DATA SHA-256 RESTORED: <hash>
CONFIG HASH SOURCE / RESTORED: <hash>/<hash>
DATA ROW COUNT: 2 / 2
POD READY / DEPLOYMENT AVAILABLE: PASS | FAIL
SERVICE HTTP SMOKE TEST: PASS | FAIL
ISOLATION (different PVC/backing volume): PASS | FAIL
CORRUPTION DETECTION AND REPAIR: PASS | FAIL
RTO MEASURED: <duration>
RPO EVALUATION: <result and limitation>
WARNINGS / BLOCKERS: <none or details>
NOT TESTED: <cross-cluster, real DB, CSI snapshot, actual secrets, etc.>
OWNER / APPROVER: <person or team>
FINAL: PASS | FAIL | INCOMPLETE
```

**PASS** chỉ dùng khi tất cả tiêu chí **thuộc phạm vi lab đã công bố** đạt. Không tự biến kết quả lab file-level thành bằng chứng “production multi-region DR đạt RPO bằng 0”.

## 15. Dọn lab mà không vô tình xóa dữ liệu cần giữ

Trước khi cleanup, lưu report và artifact backup theo quy định; nếu cần giữ lab để phân tích, không xóa. Vì manifest dùng PVC có thể có StorageClass reclaim policy `Delete`, **xóa Namespace/PVC có thể xóa cả backend volume**. Chỉ dọn đúng namespace lab sau khi chắc chắn không có workload dùng dữ liệu thật.

### 15.1. Preflight cleanup

```bash
kubectl config current-context
kubectl -n backup-lab-src get deployments,pods,pvc,services,configmaps
kubectl -n backup-lab-dr get deployments,pods,pvc,services,configmaps

kubectl -n backup-lab-src get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl -n backup-lab-dr get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'
```

Nếu có VolumeSnapshot, backup tool, external DNS/IAM hoặc tài nguyên cluster-scoped do lab tạo, phải có danh sách riêng và quy tắc cleanup tương ứng; **đừng** nghĩ xóa Namespace luôn dọn toàn bộ tài nguyên bên ngoài hoặc bản snapshot còn giữ ở backend.

### 15.2. Cleanup có điều kiện

Lệnh sau **xóa toàn bộ tài nguyên namespaced trong hai namespace lab**, bao gồm PVC và có khả năng backend volume. Chỉ chạy sau khi kiểm tra hai namespace này được tạo riêng cho bài lab và không chứa dữ liệu quan trọng:

```bash
# DESTRUCTIVE: chỉ thực hiện sau khi xác minh tên/context
# và đã lưu report/artifact cần giữ.
kubectl delete namespace backup-lab-dr
kubectl delete namespace backup-lab-src
```

Không đưa lệnh cleanup này vào CI tự chạy trên cluster chia sẻ mà không có guardrail và approval. Nếu namespace có finalizer/PVC Terminating, điều tra owner/CSI/backend; không gỡ finalizer hoặc force delete chỉ để “dọn cho sạch”.

## 16. Tổng kết và câu hỏi tự kiểm tra

### 16.1. Những điều không được quên

| Khẳng định | Sự thật cần xác minh |
| --- | --- |
| “Tôi đã backup Deployment.” | Bạn có manifest, nhưng chưa chắc có dữ liệu PVC/DB |
| “PVC đã Bound trong bản restore.” | Volume đã được gắn logic, nhưng chưa chắc chứa đúng bytes |
| “Snapshot readyToUse=true.” | Snapshot được tạo, nhưng cần thử mount/restore và kiểm tra dữ liệu |
| “Helm/GitOps đã Synced.” | Desired state khớp, chưa chứng minh app/business state hoạt động |
| “Pod Ready và Service có ClusterIP.” | Cần test request theo đường sử dụng thực tế |
| “File backup và file nguồn có cùng kích thước.” | Cần checksum/semantic validation |
| “Tôi restore được sang namespace khác.” | Tốt cho lab, nhưng chưa chứng minh chịu mất cluster/zone/region |
| “Backup mỗi giờ nghĩa là RPO 1 giờ luôn đạt.” | Phải tính artifact hoàn tất, transaction/log/replication và điểm có thể restore |
| “etcd backup bảo vệ cả database và cloud LB.” | etcd không thay thế backup backend storage và hạ tầng ngoài |
| “Có file restore là không cần Secret/CA/IAM.” | Ứng dụng có thể không đọc được dữ liệu hoặc không khởi động được |
| “Có checksum đúng là dữ liệu nghiệp vụ đúng.” | Cần schema, transaction, row counts/quorum và smoke test phù hợp |
| “Dọn namespace lab không ảnh hưởng gì.” | PVC reclaim policy có thể xóa volume; phải xác minh đúng scope |

### 16.2. Câu hỏi tự kiểm tra

1. Phân biệt backup **manifest ConfigMap/Deployment** với backup **bytes trên PVC**. Vì sao phải có cả hai?
2. Bản export `kubectl get deployment -o yaml` có những field nào không nên áp nguyên xi khi restore vào cluster khác?
3. Trong lab, vì sao Pod đích có thể `Running` nhưng `Ready=False` trước khi copy `orders.csv`? Đó có phải lỗi không?
4. Tại sao dùng `ReadWriteOnce` và cùng tên PVC ở hai namespace **chưa đủ** để chứng minh backend volume chắc chắn khác nhau?
5. Hash SHA-256 của nguồn, backup và restore giống nhau chứng minh điều gì? Điều gì còn phải kiểm tra với database?
6. Nếu StorageClass sử dụng `WaitForFirstConsumer`, gate “PVC Bound trước khi tạo Pod” có thể gây vòng chờ như thế nào?
7. Khi dùng CSI VolumeSnapshot, `readyToUse=true` có tương đương backup application-consistent hoặc DR multi-region không? Vì sao?
8. Một công cụ backup Kubernetes báo “Completed”, nhưng dữ liệu volume không xuất hiện ở bản restore. Bạn sẽ kiểm tra thành phần nào?
9. Tại sao RTO phải đo tới khi smoke test nghiệp vụ thành công, không chỉ tới lúc restore job hoàn tất?
10. Đối với PostgreSQL, backup logic cần đi kèm những cấu hình/role/extension hoặc WAL/PITR nào tùy mục tiêu?
11. Vì sao restore database production sang staging cần cách ly egress để tránh gửi thanh toán/email thật?
12. Nếu session/token/Secret không tương thích khi restore, những triệu chứng nào có thể xuất hiện dù file dữ liệu đúng?
13. Khi người dùng sửa ConfigMap trực tiếp trong bản restore nhưng GitOps tiếp tục ghi đè, bạn nên sửa ở tầng nào?
14. Lý do không nên xóa VolumeAttachment/finalizer hoặc force delete Pod StatefulSet để “giải quyết nhanh” lỗi restore là gì?
15. Bạn sẽ ghi **chưa kiểm chứng** ở những mục nào nếu chỉ làm lab file-level trên cùng cluster mà chưa thử restore CSI, database hay cross-region?
16. Hãy trình bày một recovery point gồm manifest revision, thời điểm, image, PVC ID, data hash, encryption context và người phụ trách để người khác có thể diễn tập lại.

**Kết quả cần đạt:** người học không đồng nhất việc có bản backup với khả năng phục hồi. Một quy trình đúng phải bảo vệ **cấu hình có phiên bản, dữ liệu nhất quán, Secret/khóa và phụ thuộc ngoài cluster**; khôi phục vào môi trường cô lập; so sánh bằng checksum lẫn kiểm tra nghiệp vụ; chờ đúng điều kiện của controller/CSI và đo RPO/RTO thật. Kubernetes có thể dựng lại Pod từ trạng thái mong muốn, nhưng **chỉ bài phục hồi thử với bằng chứng dữ liệu và cấu hình đúng mới cho phép tin cậy vào kế hoạch khôi phục của dịch vụ**.
