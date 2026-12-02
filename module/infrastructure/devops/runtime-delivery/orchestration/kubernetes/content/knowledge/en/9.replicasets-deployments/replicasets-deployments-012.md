# Phân biệt rollback cấu hình Pod với khôi phục dữ liệu hoặc phụ thuộc ngoài

> **Chương: ReplicaSet và Deployment.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: hiểu cách Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và xử lý sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm là nhận diện ranh giới của **Deployment rollback**: đưa mẫu Pod trở về bản trước **không tương đương** khôi phục cơ sở dữ liệu, trạng thái ứng dụng, cấu hình ở đối tượng khác hay phụ thuộc bên ngoài.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `kubectl rollout undo` tác động đến **Pod template** của Deployment và vì sao không nên coi đó là thao tác khôi phục toàn hệ thống.
2. Đọc `rollout history`, revision, ReplicaSet và nhận diện giới hạn của lịch sử rollback.
3. Phân biệt những trường có thể quay về khi rollback Deployment với những tài nguyên **không được hoàn tác** như nội dung ConfigMap/Secret, Service, PVC/PV, database và API ngoài.
4. Phân tích rủi ro rollback phiên bản ứng dụng sau **database schema migration**, thay đổi dữ liệu hoặc thao tác bên ngoài.
5. Xây dựng runbook chọn giữa **roll back ứng dụng**, **forward-fix**, **restore dữ liệu**, **failover** và **bù trừ nghiệp vụ**, dựa trên tính tương thích, RPO/RTO và mức ảnh hưởng.
6. Thực hành trong lab: tạo revision mới, kiểm tra lịch sử, rollback Deployment, so sánh trạng thái Pod với cấu hình ConfigMap còn nguyên.

## 1. Rollback trong Kubernetes có “phạm vi” cụ thể

Khi một bản triển khai gây lỗi, phản xạ phổ biến là “rollback về bản ổn định”. Nhưng hệ thống đang hoạt động chứa **nhiều lớp trạng thái**:

| Lớp trạng thái | Ví dụ | Được `kubectl rollout undo deployment/...` tự khôi phục? |
|---|---|---|
| **Pod template** do Deployment quản lý | Image, `command/args`, giá trị env trực tiếp, tham chiếu ConfigMap/Secret, probe, resources, volumes định nghĩa trong template. | **Có thể** trở về template của revision đã lưu, nếu revision còn khả dụng. |
| **Quy mô và cấu hình khác của Deployment** | `spec.replicas`, chiến lược rollout, nhiều metadata nằm ngoài `spec.template`. | **Không nên kỳ vọng** được khôi phục chỉ bằng rollback revision Pod template. |
| **Tài nguyên Kubernetes riêng** | ConfigMap, Secret, Service, Ingress/Gateway, RBAC, HPA, NetworkPolicy, PVC. | **Không** tự quay về nội dung/phiên bản cũ. |
| **Dữ liệu lâu bền** | Bảng dữ liệu trong PostgreSQL, file trong volume PVC, object trong storage. | **Không**. Cần cơ chế backup, phục hồi hoặc di chuyển dữ liệu riêng. |
| **Hệ thống ngoài cluster** | API thanh toán, message broker, cloud queue, email, DNS/CDN, IAM, cache dùng chung. | **Không**. Cần khôi phục/cấu hình/bù trừ độc lập. |
| **Tác động đã xảy ra** | Đơn hàng đã ghi, giao dịch đã thanh toán, email đã gửi, message đã được consume. | **Không thể tự “đảo ngược thời gian”** chỉ bằng dựng lại Pod cũ. |

**Nguyên tắc:** Rollback workload là **thao tác thay đổi cấu hình mong muốn của controller**, không phải khôi phục đồng bộ mọi trạng thái tại thời điểm phát hành. Trước khi gọi rollback, phải xác định *chính xác lớp nào cần phục hồi và điều kiện nào khiến phiên bản cũ vẫn chạy được*.

```mermaid
flowchart LR
    G["Git / CI / CD"] --> D["Deployment<br/>Pod template revisions"]
    D --> RS["ReplicaSet revision cũ/mới"]
    RS --> P["Pod / tiến trình ứng dụng"]
    P --> DB[("Database / schema / records")]
    P --> PV[("PersistentVolume / files")]
    P --> EXT["API / queue / cache bên ngoài"]
    CM["ConfigMap / Secret"] --> P
    SV["Service / Ingress / policy"] --> P
    U["kubectl rollout undo"] -->|"Đổi Pod template về revision đã lưu"| D
```

Trong sơ đồ, **chỉ mũi tên rollback đến Deployment** là tác động trực tiếp của `kubectl rollout undo`. Các ô database, volume, cấu hình riêng và hệ thống ngoài vẫn có trạng thái riêng. Pod tạo mới sau rollback còn có thể **đọc trạng thái mới nhất** từ những phụ thuộc đó.

## 2. Deployment lưu revision và rollback hoạt động thế nào?

Deployment quản lý các ReplicaSet để triển khai phiên bản Pod template. Khi nội dung `Deployment.spec.template` thay đổi, Deployment thường tạo một ReplicaSet/revision mới hoặc dùng lại một ReplicaSet khớp template đã có; sau đó phân phối Pod giữa các ReplicaSet theo chiến lược rollout.

Ví dụ tiến trình:

1. **Revision 7:** image `registry.example.com/shop/api@sha256:<digest-A>`, env `FEATURE_MODE=safe`, readiness path `/health/ready`.
2. **Revision 8:** image khác, env `FEATURE_MODE=fast` và probe path mới.
3. Sau triển khai revision 8, request lỗi tăng. Người vận hành xác nhận revision 7 còn tồn tại và tương thích dữ liệu hiện tại.
4. Gọi `kubectl rollout undo deployment/shop-api --to-revision=7` để Deployment quay về **Pod template** của revision 7.
5. Deployment controller đối soát ReplicaSet/Pod, tạo hoặc tăng bản sao của template cũ, giảm số replica của template lỗi; tiến trình **không tức thời**.

> Hai image digest ở trên là **ký hiệu minh họa**, không phải địa chỉ có thể triển khai nguyên xi. Trong production nên dùng image bất biến theo digest và lưu artifact tương ứng để rollback có khả năng tái lập.

### 2.1 Revision được tạo từ thay đổi nào?

Trong Deployment, lịch sử rollout tập trung vào **Pod template**:

- Đổi `spec.template.spec.containers[].image`, env, args, probe, resource requests/limits hoặc nhãn/annotation **trong Pod template** có thể dẫn tới revision mới.
- Thay `spec.replicas` đơn thuần **không tạo revision mới** của Pod template.
- Thay nội dung một **ConfigMap/Secret riêng** mà template vẫn tham chiếu cùng tên cũng **không tạo Deployment revision**.
- Sửa nội dung Service, NetworkPolicy hoặc đối tượng RBAC cũng **không tạo Deployment revision**.
- Lệnh `kubectl rollout restart deployment/...` thường thêm/chỉnh annotation trong `spec.template.metadata`, khiến Pod được thay mới và có revision mới; điều này **không** tự tạo phiên bản cũ của ConfigMap/Secret.

Đừng hiểu “Revision 8” là snapshot của toàn namespace hoặc toàn cluster. Nó nói về **template được Deployment dùng để tạo Pod** tại một thời điểm.

### 2.2 Lịch sử có giới hạn

Deployment có trường `spec.revisionHistoryLimit`, mặc định thường là `10` nếu không đặt riêng. Controller có thể xóa bớt các ReplicaSet cũ đã đủ điều kiện dọn sau khi rollout hoàn thành. Vì vậy:

- Không đảm bảo revision rất cũ còn tồn tại để `rollout undo`.
- `kubectl rollout history` không phải hệ thống backup, không thay Git, registry có retention rõ ràng hoặc hệ thống lưu cấu hình phát hành.
- Xóa ReplicaSet cũ, thay đổi controller/cleanup hay sửa tài nguyên trực tiếp có thể làm lịch sử rollback khác kỳ vọng.
- Nếu dùng `revisionHistoryLimit: 0`, có thể không còn ReplicaSet cũ để rollback sau khi dọn dẹp.

Chưa kể, **image tag có thể bị ghi đè** trong registry. Quay về `image: team/api:stable` không đảm bảo kéo được đúng byte của image cũ nếu tag đã bị thay. Với yêu cầu tái lập, pin digest và kiểm tra retention của registry/artifact.

### 2.3 Những lệnh quan sát phù hợp

```bash
# Chỉ đọc, thay namespace/Deployment bằng tên thật.
kubectl config current-context
kubectl get deployment shop-api -n shop-prod -o yaml
kubectl rollout history deployment/shop-api -n shop-prod
kubectl get replicasets -n shop-prod -o wide
kubectl describe deployment shop-api -n shop-prod
kubectl get pods -n shop-prod -l app=shop-api -o wide
```

Có thể xem một revision cụ thể, **nếu revision đó còn tồn tại**:

```bash
kubectl rollout history deployment/shop-api -n shop-prod --revision=7
```

Một số trường hợp lịch sử chỉ hiển thị ít thông tin nếu không lưu annotation change-cause hoặc revision thiếu; không nên dựa duy nhất vào tên revision. So sánh `spec.template` thực tế, manifest trong Git/release và image digest để biết chính xác thứ sẽ được triển khai.

## 3. Bảng phân biệt: cái gì quay về và cái gì không?

| Thay đổi trong bản phát hành | Rollback riêng Deployment có làm quay về không? | Giải thích và hành động cần thêm |
|---|---|---|
| Image container đổi từ A sang B trong Pod template | **Có**, nếu template cũ còn khả dụng. | Còn phụ thuộc việc image cũ có kéo được, tương thích với dữ liệu và config hiện tại. |
| Probe, `command`, `args`, env literal thay trong template | **Có** ở cấp Pod template. | Pod mới phải thực thi và đạt Ready; không đảm bảo hiệu quả nghiệp vụ. |
| Thay tham chiếu `configMapKeyRef.name: config-v1` thành `config-v2` trong template | **Có thể** quay về tên `config-v1`. | Nhưng ConfigMap `config-v1` phải **vẫn tồn tại và đúng nội dung**. |
| Sửa `data` của ConfigMap/Secret đang được cùng tên tham chiếu | **Không**. | Quản lý phiên bản dữ liệu cấu hình và quy trình restore/rotate riêng. |
| Đổi trực tiếp `Deployment.spec.replicas` hoặc HPA target | **Không** như rollback Pod template. | Xem HPA và nguồn kiểm soát replicas; đặt lại bằng công cụ quản lý thích hợp. |
| Thay `Service.spec.selector/ports`, Ingress routing, Gateway | **Không**. | Phải rollback manifest/tài nguyên mạng riêng nếu chính chúng gây lỗi. |
| Thay `RoleBinding`, `NetworkPolicy`, `ServiceAccount` | **Không**. | Phải khôi phục chính sách đúng theo quyền/kiểm thử riêng. |
| Chạy Job cập nhật DB schema, thêm/xóa cột | **Không**. | Cần chiến lược migration tương thích, hoặc khôi phục schema/dữ liệu có kiểm soát. |
| Ứng dụng ghi/sửa/xóa record vào DB | **Không**. | Cần backup, PITR, kiểm toán hoặc biện pháp bù trừ nghiệp vụ. |
| Ứng dụng ghi file vào PVC | **Không**. | Dữ liệu tồn tại độc lập với Pod template; restore theo storage và tính nhất quán. |
| Gửi thanh toán/email, đẩy message tới queue | **Không**. | Tác động đã xảy ra; cần idempotency, đối soát và quy trình nghiệp vụ riêng. |
| Đổi endpoint API của dịch vụ ngoài bằng env trực tiếp trong template | **Giá trị env trực tiếp có thể quay về**. | Nhưng API, dữ liệu và quyền ở dịch vụ ngoài **không** tự quay về. |

Câu hỏi vận hành quan trọng nhất không phải “Rollback command có chạy thành công không?” mà là **“Sau rollback, phiên bản cũ có an toàn khi nhìn thấy trạng thái hệ thống hiện tại không?”**

## 4. Ví dụ thực hành: rollback image không rollback ConfigMap

Bài lab sau cho thấy hiệu ứng rất dễ bị bỏ qua: Deployment quay lại image cũ, nhưng Pod mới vẫn nhận **nội dung ConfigMap đã được sửa**.

### 4.1 Chuẩn bị manifest

Giả sử có namespace lab `rollback-lab`. Lưu tệp `rollback-demo.yaml` với ba đối tượng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-flags
  namespace: rollback-lab
data:
  FEATURE_MESSAGE: "before"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollback-lab
  labels:
    app: rollback-web
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: rollback-web
  template:
    metadata:
      labels:
        app: rollback-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          env:
            - name: FEATURE_MESSAGE
              valueFrom:
                configMapKeyRef:
                  name: web-flags
                  key: FEATURE_MESSAGE
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollback-lab
spec:
  type: ClusterIP
  selector:
    app: rollback-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

**Giới hạn của ví dụ:** Nginx mặc định **không sử dụng `FEATURE_MESSAGE` để đổi nội dung HTTP**. Biến này được dùng như **dấu vết** để xem cấu hình được đọc tại thời điểm container khởi động, không phải feature flag thực tế của Nginx. Với ứng dụng thật, phải biết nó có đọc env/config và dùng giá trị đó khi xử lý request hay không.

### 4.2 Kiểm tra trước khi ghi

```bash
kubectl config current-context
kubectl get namespace rollback-lab
```

Nếu namespace chưa tồn tại, **chỉ trong lab được phép thay đổi**:

```bash
kubectl create namespace rollback-lab
```

Sau khi namespace đã tồn tại:

```bash
kubectl apply --dry-run=server -f rollback-demo.yaml
kubectl diff -f rollback-demo.yaml

# Chỉ áp dụng khi context, quyền và cluster lab đã được xác nhận.
kubectl apply -f rollback-demo.yaml
kubectl rollout status deployment/web -n rollback-lab --timeout=180s
kubectl rollout history deployment/web -n rollback-lab
kubectl get replicasets -n rollback-lab
```

`kubectl diff` có thể trả mã thoát `1` khi có khác biệt dự kiến; `--dry-run=server` cũng đòi hỏi quyền RBAC, admission tương thích và namespace tồn tại. Lệnh `apply` mới là bước thay đổi trạng thái thật.

### 4.3 Tạo revision image mới và quan sát

Trên cluster **lab**, giả sử image `nginx:1.28` có thể kéo được:

```bash
# Ghi: tạo thay đổi Pod template; không dùng trên production để thử.
kubectl set image deployment/web nginx=nginx:1.28 -n rollback-lab

# Chỉ đọc:
kubectl rollout status deployment/web -n rollback-lab --timeout=180s
kubectl rollout history deployment/web -n rollback-lab
kubectl get replicasets -n rollback-lab -o wide
kubectl get deployment web -n rollback-lab -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Nếu image không kéo được hoặc Pod chưa Ready, **điều này cũng là tín hiệu để phân tích**, không nên mặc nhiên cho rằng rollout thành công. Không cần cố triển khai image không được phép chỉ để tạo revision: có thể thay đổi một giá trị env literal không ảnh hưởng chức năng trong Pod template lab thay thế.

### 4.4 Sửa ConfigMap mà không đổi Pod template

Trong tệp `rollback-demo.yaml`, đổi duy nhất giá trị:

```diff
 data:
-  FEATURE_MESSAGE: "before"
+  FEATURE_MESSAGE: "after"
```

Chỉ apply riêng phần ConfigMap, hoặc dùng tệp riêng chứa đúng ConfigMap để **tránh vô tình áp lại image cũ từ manifest Deployment ban đầu**:

```yaml
# Lưu riêng thành web-flags-after.yaml để chủ động phạm vi thay đổi.
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-flags
  namespace: rollback-lab
data:
  FEATURE_MESSAGE: "after"
```

```bash
# Ghi: chỉ cập nhật ConfigMap, không đụng Deployment template.
kubectl apply -f web-flags-after.yaml

# Chỉ đọc:
kubectl get configmap web-flags -n rollback-lab -o yaml
kubectl rollout history deployment/web -n rollback-lab
```

**Điểm then chốt:** thao tác này thay **object ConfigMap**, không đổi `Deployment.spec.template`, nên **không tự tạo revision Deployment mới**. Những Pod đang chạy có biến môi trường lấy từ ConfigMap thường **giữ giá trị env đã nạp lúc khởi động**; giá trị `after` chỉ được đọc khi tạo container mới. Với ConfigMap được mount thành volume, nội dung có thể được kubelet cập nhật bất đồng bộ, còn mount theo `subPath` không nhận cập nhật tự động theo cách đó. Vì vậy không nên suy luận tất cả cách dùng ConfigMap có cùng hành vi.

### 4.5 Rollback Deployment và quan sát sự khác biệt

Kiểm tra lịch sử và rollback **trong lab**:

```bash
kubectl rollout history deployment/web -n rollback-lab

# Ghi: quay Pod template về revision trước, nếu còn revision.
kubectl rollout undo deployment/web -n rollback-lab
kubectl rollout status deployment/web -n rollback-lab --timeout=180s

# Đọc cấu hình image và ConfigMap sau rollback.
kubectl get deployment web -n rollback-lab -o jsonpath='{.spec.template.spec.containers[0].image}'
kubectl get configmap web-flags -n rollback-lab -o jsonpath='{.data.FEATURE_MESSAGE}'
kubectl get pods -n rollback-lab -l app=rollback-web
```

Khi `rollout undo` thành công và template của revision ban đầu được áp dụng lại, Deployment trở về image `nginx:1.27`, **nhưng ConfigMap vẫn chứa `FEATURE_MESSAGE: "after"`**. Các container mới được tạo từ template cũ thường đọc `after` từ ConfigMap **tại thời điểm chúng bắt đầu**.

Nếu muốn kiểm chứng biến môi trường từ Pod mới trong lab:

```bash
# Chọn một Pod đã Running từ Deployment, thay <ten-pod> bằng tên thật.
kubectl exec -n rollback-lab <ten-pod> -c nginx -- printenv FEATURE_MESSAGE
```

Không giả định mọi container đều có lệnh `printenv`; nếu image tối giản, dùng công cụ/quan sát đã được cho phép. Nếu `rollout undo` không thay Pod do lịch sử không còn hoặc revision thiếu, kết quả sẽ khác; cần đọc thông báo và đối chiếu lịch sử trước.

**Bài học rút ra:** “Ứng dụng đã chạy lại image cũ” và “ứng dụng đã quay về đúng trạng thái trước phát hành” là **hai khẳng định khác nhau**. Tương tự, rollback một template tham chiếu tới Secret cũ nhưng Secret ấy đã bị thay/xóa có thể khiến Pod mới không khởi động được hoặc dùng credential hiện tại.

## 5. Dữ liệu, schema và giao dịch: ranh giới mà Deployment không quản lý

### 5.1 Tình huống migration không tương thích

Giả sử hệ thống `shop-api` có hai phiên bản:

- **Ứng dụng V1** đọc/ghi cột `orders.customer_name`.
- **Ứng dụng V2** thay cột cũ bằng cấu trúc `customers.display_name`, và một migration đã **xóa cột `orders.customer_name`**.
- V2 được rollout; migration chạy và đã ghi dữ liệu mới.
- V2 có lỗi nghiêm trọng. Người vận hành muốn `kubectl rollout undo` về V1.

Nếu chỉ rollback image, V1 có thể chạy lại nhưng gặp lỗi SQL vì **cột nó cần không còn tồn tại**. Readiness probe đơn giản vẫn có thể trả 200, trong khi endpoint nghiệp vụ lỗi 500 khi truy cập dữ liệu. Kubernetes **không tự phục hồi schema DB**.

```mermaid
sequenceDiagram
    participant O as Operator
    participant K as Kubernetes Deployment
    participant A as Ứng dụng V2/V1
    participant DB as Database
    O->>K: Rollout V2
    K->>A: Chạy các Pod V2
    A->>DB: Migration thay schema và ghi dữ liệu
    O->>K: rollout undo về V1
    K->>A: Tạo Pod V1
    A->>DB: Truy vấn theo schema V1
    DB-->>A: Lỗi vì schema đã đổi
```

Trong tình huống này, “rollback” có thể **làm sự cố nặng hơn** nếu không có khả năng tương thích ngược.

### 5.2 Thiết kế migration kiểu expand → migrate → contract

Một cách giảm rủi ro là thực hiện thay đổi schema qua **nhiều bản phát hành tương thích**:

1. **Expand:** thêm cột/bảng mới mà chưa xóa cấu trúc cũ; cả V1 và V2 vẫn có thể hoạt động.
2. **Migrate:** chuyển dữ liệu hoặc dual-read/dual-write theo kế hoạch; kiểm thử dữ liệu, backfill, tính nhất quán và tải.
3. **Switch:** chuyển ứng dụng sang trường mới, theo dõi lỗi/metric và xác nhận dữ liệu đủ.
4. **Contract:** chỉ xóa cột/đường tương thích cũ sau khi đã **hết cửa sổ rollback** về những phiên bản cần nó.

Những bước trên có ràng buộc riêng về khóa, transaction, tải DB, concurrency và nhất quán; không phải cứ thêm một cột là đủ. **Không mặc định migration đảo ngược được**: xóa hoặc chuyển đổi dữ liệu mất mát có thể không có `down migration` đáng tin cậy.

### 5.3 Migration có thể chạy ở đâu?

Migration có thể được triển khai qua Job riêng, hook trong CI/CD/Helm, init container hoặc ngay lúc ứng dụng khởi động. Vị trí triển khai ảnh hưởng rủi ro:

| Vị trí | Nguy cơ khi rollback |
|---|---|
| Job chạy trước rollout | Job đã thay schema/dữ liệu; `rollout undo` không undo Job. |
| Init container trong Pod template | Khi Pod V1 được tạo lại, init container từ template cũ có thể chạy lại và đụng trạng thái DB mới. |
| Ứng dụng tự migrate lúc start | Replica cũ/mới có thể chạy migration cạnh tranh hoặc đi ngược nhau. |
| Helm hook | `helm rollback` có thể áp lại một số resource được quản lý, nhưng không tự đảo ngược các side effect của hook hoặc dữ liệu DB. |

Với database production, nên có **owner của migration**, khóa/đồng bộ phù hợp, kiểm thử tính tương thích giữa phiên bản ứng dụng và schema, cùng quy trình khôi phục đã được diễn tập.

## 6. PVC, PV, storage snapshot và backup không phải rollback Pod

Một Deployment/Pod template có thể tham chiếu PVC:

```yaml
# Trích đoạn PodSpec minh họa.
volumes:
  - name: uploads
    persistentVolumeClaim:
      claimName: uploads-data
```

Khi rollback template, tên PVC có thể đổi hoặc trở về tên cũ, nhưng **nội dung file trên volume không quay ngược theo revision của Deployment**. Nếu phiên bản mới xóa file, mã hóa sai hoặc ghi dữ liệu lỗi, việc khởi chạy container image cũ không tái tạo nội dung trước đó.

Cần phân biệt:

| Cơ chế | Khôi phục được điều gì? | Giới hạn |
|---|---|---|
| Deployment rollout undo | Pod template. | Không khôi phục data bytes trên PVC. |
| VolumeSnapshot qua CSI, nếu driver hỗ trợ | Bản chụp dữ liệu volume theo khả năng của storage/CSI. | Không mặc định là snapshot **nhất quán ở mức ứng dụng/transaction**. |
| Backup database/PITR | Dữ liệu DB tới một thời điểm/transaction thích hợp theo hệ quản trị DB. | Phải xác minh log/WAL/binlog, backup, khóa bảo mật, thời gian restore và tính toàn vẹn. |
| Backup manifest/GitOps state | Cấu hình đã phiên bản hóa. | Không chứa trạng thái runtime và dữ liệu database theo mặc định. |
| Snapshot/backup etcd | Dữ liệu đối tượng Kubernetes lưu trong etcd, nếu thực hiện theo kiến trúc hỗ trợ. | Không thay thế backup nội dung PV, hệ thống ngoài cluster hoặc tính nhất quán ứng dụng. |

**Một bản snapshot storage không tự bảo đảm dữ liệu sạch**: nếu ứng dụng đang ghi nhiều file hoặc DB đang cập nhật, snapshot có thể cần quiesce/freeze, cơ chế snapshot nhất quán hoặc công cụ backup chuyên dụng. Trước restore phải xác định tác động đến ứng dụng, phạm vi dữ liệu, quyền và khả năng mất các ghi mới hơn.

Với PVC/PV, cần kiểm tra `StorageClass`, `persistentVolumeReclaimPolicy`, access modes, topology, reclaim/binding và công cụ snapshot/backup hỗ trợ. Không xóa PVC hoặc sửa PV reclaim policy trong một sự cố chỉ vì Deployment rollback không giải quyết được lỗi dữ liệu.

### 6.1 RPO và RTO là tiêu chí chọn phương án

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận được, ví dụ tối đa 5 phút giao dịch.
- **RTO (Recovery Time Objective):** thời gian khôi phục dịch vụ tối đa chấp nhận được, ví dụ 30 phút.

Ví dụ có backup toàn bộ lúc 00:00 nhưng phát hiện lỗi lúc 14:00. Restore toàn bộ backup có thể làm mất nhiều giờ ghi hợp lệ, không phù hợp RPO dù cách làm đơn giản. Khi đó cần xem PITR, khôi phục có chọn lọc, đối soát log nghiệp vụ hoặc forward-fix. Ngược lại, mất toàn bộ cluster control plane có thể cần quy trình disaster recovery riêng, không giải quyết bằng `rollout undo`.

**Không đánh đồng “có backup” với “khôi phục được trong RTO/RPO”** nếu chưa diễn tập trên dữ liệu, phiên bản DB, kích thước và đường truy cập phù hợp.

## 7. Phụ thuộc ngoài và side effect nghiệp vụ

Ứng dụng thường kết nối tới thành phần mà Deployment không sở hữu:

- **Database managed bên ngoài cluster:** migration/schema/data vẫn còn sau rollback image.
- **Message broker và hàng đợi:** message V2 đã phát có thể chứa schema mà consumer V1 không hiểu; offset/ack đã thay đổi.
- **Payment/email/notification:** lệnh đã gửi ra ngoài không thể “rút lại” bằng rollout undo.
- **Cache và session:** V2 có thể ghi entry cấu trúc mới, V1 đọc sai; cần version key hoặc invalidation phù hợp.
- **Identity/credential:** Secret trong cluster có thể bị rotate; quyền IAM, service account federation hoặc token ngoài vẫn ở trạng thái mới.
- **Gateway, DNS, feature service:** routing/flag/config được quản lý ở hệ thống ngoài Git manifest Deployment.

### 7.1 Ví dụ: thanh toán lặp khi rollback

V2 tiếp nhận yêu cầu thanh toán, gửi lệnh tới payment provider và ghi trạng thái nội bộ không đầy đủ vì một lỗi. Sau rollback về V1, client retry và V1 xử lý lại. Nếu không có **idempotency key** hoặc cơ chế đối soát transaction, có thể xuất hiện thanh toán hai lần. Điều cần làm là kiểm tra log/receipt tại provider, trạng thái DB, message offset và quy tắc retry; trong tình huống phù hợp, thực hiện **compensating action** theo quy trình có quyền và kiểm toán.

Rollout undo không phải công cụ hoàn tiền hay hủy email. Những tác động ngoại vi cần được xử lý bằng **thiết kế nghiệp vụ** và luồng khắc phục riêng.

### 7.2 Điều kiện tối thiểu để phiên bản cũ chạy an toàn

Trước rollback, trả lời:

1. Phiên bản cũ có đọc được **schema và dữ liệu hiện tại** không?
2. Secret/ConfigMap, feature flag, endpoint bên ngoài và RBAC hiện tại có tương thích không?
3. Message/queue/cache/session đã tạo bởi phiên bản mới có còn hiểu được bởi phiên bản cũ?
4. Pod template cũ có kéo được image, mount được PVC và có đủ quyền để chạy không?
5. Rollback có thể khiến **migration, init Job, event hoặc request** được thực thi lại không?
6. Có đo được hành vi tốt/xấu sau rollback và có phương án khác nếu rollback thất bại không?

Nếu chưa có đáp án, **không dùng rollback như phản xạ tự động** đối với thay đổi có dữ liệu bền vững hoặc side effect quan trọng.

## 8. Chọn đúng chiến lược khắc phục

| Tình huống | Phương án nên đánh giá trước | Vì sao |
|---|---|---|
| Bản mới lỗi trong code, dữ liệu/schema vẫn tương thích V1 | **Rollback Deployment** về template cũ còn khả dụng. | Nhanh và đúng phạm vi thay đổi. |
| ConfigMap/Secret được sửa sai mà image không đổi | **Khôi phục nội dung cấu hình** theo nguồn quản lý, sau đó restart/rollout Pod nếu cần. | Rollout undo không khôi phục ConfigMap/Secret. |
| Service selector, Ingress hoặc NetworkPolicy sai | **Rollback tài nguyên cấu hình mạng** bằng manifest/release đã duyệt. | Đổi image không sửa đường mạng. |
| Migration phá schema và V1 không tương thích | **Forward-fix**, phục hồi tương thích schema, hoặc **restore dữ liệu có kế hoạch**. | Quay về Pod cũ có thể không chạy được. |
| File trên PVC bị ghi hỏng | **Khôi phục dữ liệu từ backup/snapshot** sau kiểm tra consistency và phạm vi ảnh hưởng. | Template Pod không chứa byte dữ liệu cũ. |
| Provider ngoài gặp sự cố | **Failover/circuit breaker/degrade**, hoặc sửa tích hợp. | Lỗi không nằm trong revision Deployment. |
| Đã gửi thanh toán/email sai | **Đối soát, bù trừ, thông báo/kiểm toán** tùy nghiệp vụ. | Tác động ngoài đã hoàn tất; không thể đảo ngược bằng Pod rollback. |
| GitOps liên tục áp lại bản lỗi | **Sửa nguồn khai báo Git/release** và đồng bộ theo quy trình. | Sửa trực tiếp cluster có thể bị controller ghi đè. |

### 8.1 “Helm rollback” có khác “kubectl rollout undo” không?

Có. `kubectl rollout undo deployment/...` chủ yếu điều chỉnh **Pod template revision của Deployment**. `helm rollback <release> <revision>` có phạm vi **release Helm**, có thể áp lại manifests của nhiều tài nguyên Helm quản lý như Deployment, Service, ConfigMap; nhưng **không** bảo đảm xóa những tác động bên ngoài của hooks, migration Job, thay đổi database, dữ liệu PV hoặc thao tác API ngoài. Các controller khác (Argo CD, Flux, Operator, progressive-delivery controller) lại có cơ chế đồng bộ và revision riêng.

Không kết luận “đã rollback toàn bộ hệ thống” chỉ vì công cụ trả mã thoát thành công. Phải đọc **phạm vi từng công cụ thực sự quản lý** và kiểm tra trạng thái cuối.

## 9. Runbook xử lý sự cố sau rollout

Sử dụng quy trình theo thứ tự để giảm thay đổi vội vàng khi sự cố đang diễn ra.

### Bước 1 — Xác định phạm vi và mức độ sự cố

Ghi rõ namespace, context, phiên bản phát hành, thời điểm bắt đầu lỗi, tỉ lệ 5xx, latency, số Pod Ready, trạng thái database/queue và hệ thống phụ thuộc. Nếu có nhiều cluster/environment, xác nhận nơi có lỗi trước khi chạy lệnh ghi.

```bash
# Quan sát: thay các tên ví dụ theo môi trường thật.
kubectl config current-context
kubectl get deployment shop-api -n shop-prod -o wide
kubectl rollout history deployment/shop-api -n shop-prod
kubectl get replicasets -n shop-prod
kubectl get pods -n shop-prod -l app=shop-api -o wide
kubectl get events -n shop-prod --sort-by=.metadata.creationTimestamp
```

### Bước 2 — Khoanh vùng lớp nguyên nhân

Dựa trên lịch sử thay đổi để phân biệt:

- Pod/image/probe/resources/command/env literal trong `spec.template`?
- ConfigMap/Secret/Service/Ingress/HPA/RBAC/NetworkPolicy **độc lập**?
- Database schema/data/PVC hoặc hệ thống ngoài?
- Lỗi cluster (node, CNI/CSI, DNS, quota, admission) không gắn với revision?

Nếu nguyên nhân nằm ở CNI hoặc database đang quá tải, rollback image có thể **không giúp** và còn tăng tải khi tạo lại Pod.

### Bước 3 — Đánh giá tính tương thích rollback

So sánh release cũ/mới, phiên bản schema, data migration, event schema, config/secret, quyền, volume và trạng thái đối tác. Xác nhận artifact image cũ còn truy cập được và thời gian rollback phù hợp RTO.

**Điểm chặn an toàn:** nếu có migration phá hủy dữ liệu hoặc side effect tài chính, phải có kế hoạch của đội sở hữu dữ liệu/nghiệp vụ trước khi chạy rollback.

### Bước 4 — Chọn một phạm vi thay đổi nhỏ nhất có hiệu quả

- Lỗi chỉ ở Pod template, tương thích dữ liệu: rollback Deployment.
- Lỗi ConfigMap/Service: phục hồi đúng resource đó.
- Dữ liệu bị sai: thiết kế restore có kiểm soát, cân nhắc PITR/khôi phục chọn lọc.
- Hệ thống ngoài lỗi: failover, giảm tải, circuit breaker hoặc bù trừ.
- Có thể sửa lỗi nhỏ nhanh và rollback không an toàn: cân nhắc **forward-fix**.

### Bước 5 — Kiểm tra revision đích trước khi ghi

```bash
# Chỉ đọc:
kubectl rollout history deployment/shop-api -n shop-prod
kubectl rollout history deployment/shop-api -n shop-prod --revision=7
```

Số `7` chỉ minh họa; phải lấy **revision thật** từ lịch sử đang tồn tại. Nếu dùng GitOps/Helm, cần sửa nguồn phát hành phù hợp, không chỉ thao tác thủ công gây drift.

### Bước 6 — Rollback khi được phê duyệt và tương thích

Lệnh sau **thay đổi workload thật**. Chỉ sử dụng khi đã xác nhận đúng môi trường, revision và quyền, theo quy trình vận hành tổ chức:

```bash
kubectl rollout undo deployment/shop-api -n shop-prod --to-revision=7
kubectl rollout status deployment/shop-api -n shop-prod --timeout=180s
```

Nếu chỉ muốn quay về revision ngay trước, có thể bỏ `--to-revision`. Không chạy lệnh trên để “thử cho biết” tại production. Lệnh `rollout status` báo kết quả rollout theo Deployment controller; nó **không** chứng minh database, external dependency hay mọi đường truy cập đã hoạt động bình thường.

### Bước 7 — Kiểm tra trước/sau với nhiều tầng tín hiệu

- **Controller:** `kubectl get deployment/replicasets/pods`, `readyReplicas`, `availableReplicas`, `conditions`, tỷ lệ rollout.
- **Service:** Service selector, EndpointSlice, Ingress/Gateway và traffic thực từ client.
- **Ứng dụng:** latency, error rate, business transactions, log, tracing.
- **Dữ liệu:** migration state, schema version, kiểm tra tính nhất quán/đối soát dữ liệu.
- **Phụ thuộc ngoài:** queue backlog, payment status, credential, DNS, cache.
- **Nguồn khai báo:** Git/Helm/GitOps đã được đồng bộ để không tái áp dụng release lỗi.

Nếu dữ liệu đã bị hỏng, đừng gộp thao tác khôi phục dữ liệu vào lệnh rollback ứng dụng; phải chạy **runbook DB/storage riêng**, lựa chọn thời điểm phục hồi và kiểm toán những ghi hợp lệ có nguy cơ mất.

### Bước 8 — Ghi nhận và phòng tái diễn

Lưu lại revision/image digest trước/sau, ai phê duyệt, timeline, triệu chứng, lệnh đã chạy, trạng thái backup, phạm vi mất dữ liệu (nếu có), thay đổi cấu hình và các phép kiểm tra sau khôi phục. Bổ sung kiểm thử tương thích V(n) ↔ schema hiện tại, tài liệu rollback và metric cảnh báo để release tiếp theo an toàn hơn.

## 10. Các sai lầm thường gặp

| Phát biểu/triệu chứng | Sự thật cần nhớ |
|---|---|
| “Rollout undo là snapshot toàn cluster.” | Chỉ điều chỉnh Pod template của Deployment theo lịch sử còn tồn tại. |
| “ReplicaSet cũ còn thì data cũ cũng còn.” | ReplicaSet lưu template, không lưu database hoặc nội dung PVC. |
| “Sửa ConfigMap xong rollback Deployment sẽ khôi phục ConfigMap.” | ConfigMap là object độc lập; nội dung của nó không thuộc lịch sử revision Deployment. |
| “Đổi `image` về tag cũ là có đúng code cũ.” | Tag có thể mutable hoặc bị xóa; cần digest/artifact retention. |
| “Ready=True và rollout status thành công nghĩa là DB an toàn.” | Readiness có thể không kiểm tra schema/business data; cần kiểm chứng độc lập. |
| “Mọi migration đều có thể undo.” | Dữ liệu đã xóa/chuyển đổi có thể không còn thông tin để đảo ngược. |
| “Có VolumeSnapshot thì restore DB không mất dữ liệu.” | Cần kiểm tra consistency, thời điểm snapshot, log và mức RPO. |
| “Rollback về V1 sau khi V2 ghi message là luôn an toàn.” | V1 có thể không đọc được event format mới; cần versioning/idempotency và kiểm thử tương thích. |
| “Helm rollback thì thanh toán hoặc email đã gửi cũng quay lại.” | Hook và API side effect bên ngoài không được hoàn tác tự động. |
| “Rollback thủ công trên cluster GitOps là xong.” | Nguồn khai báo có thể kéo cluster quay lại release lỗi; phải đồng bộ trạng thái quản lý. |
| “Xóa PVC để thử khôi phục dữ liệu.” | Có nguy cơ mất dữ liệu phụ thuộc PV reclaim policy; phải xem backup và runbook storage. |

## 11. Tình huống tự luyện

### Tình huống A — Sai image nhưng DB tương thích

Deployment `api` dùng image V2 bị crash khi đọc config. Không có migration, ConfigMap/Secret vẫn tương thích với V1, revision V1 còn tồn tại. Bạn sẽ chọn phương án nào, xác minh những gì trước và sau?

**Gợi ý:** có thể rollback Pod template về V1; xác minh image/digest, revision, quyền, readiness/Service và metric nghiệp vụ. Đồng bộ lại release GitOps để tránh drift.

### Tình huống B — ConfigMap đổi, Deployment không đổi

DevOps sửa `ConfigMap.data.FEATURE_MODE`, Pod vẫn đang Running và kết quả nghiệp vụ sai. Người vận hành gọi `kubectl rollout undo deployment/api` nhưng không có revision mới tương ứng.

**Gợi ý:** rollback hoặc sửa **ConfigMap** theo nguồn khai báo; tìm cách nạp lại config phù hợp cách ứng dụng đọc (env cần Pod restart, mounted volume có độ trễ/giới hạn). Không kỳ vọng `rollout undo` sửa object khác.

### Tình huống C — Xóa cột DB trong migration

V2 đã xóa cột mà V1 cần. Rollback ngay về V1 có an toàn không? Có các lựa chọn nào?

**Gợi ý:** không an toàn nếu V1 không tương thích schema mới. Cân nhắc forward-fix V2, phục hồi schema tương thích, restore DB/PITR đã đánh giá RPO/RTO, hoặc dùng bản trung gian tương thích. Không đánh đồng rollback image với rollback DB.

### Tình huống D — Thông báo đã gửi tới khách hàng

Một bug V2 gửi hai email tới khách, sau đó được rollback image về V1. Vấn đề có tự hết hoàn toàn không?

**Gợi ý:** rollback có thể ngăn lỗi mới nhưng email đã gửi không được rút lại; cần đối soát, xử lý nghiệp vụ, idempotency và biện pháp phòng lặp.

### Tình huống E — Restore volume cần nhiều giờ

Ứng dụng ghi hỏng một số file vào PVC. Backup tuần trước còn tốt nhưng RPO cho phép tối đa 15 phút mất dữ liệu.

**Gợi ý:** không restore mù quáng backup tuần trước; tìm snapshot/backup mới nhất, WAL/PITR hoặc khôi phục chọn lọc; kiểm tra consistency và phê duyệt phạm vi mất dữ liệu theo RPO/RTO.

## 12. Câu hỏi kiểm tra kiến thức

1. `kubectl rollout undo deployment/shop-api` lấy thông tin nào làm cơ sở và không lấy thông tin nào?
2. Thay `spec.replicas` từ 3 lên 5 có tạo Deployment revision của Pod template không?
3. Đổi value `ConfigMap.data` mà không đổi `Deployment.spec.template` có tạo revision không?
4. Vì sao Pod mới sau rollback có thể đọc **Secret/ConfigMap mới** dù image quay về bản cũ?
5. `revisionHistoryLimit` và retention của container registry ảnh hưởng khả năng rollback ra sao?
6. Rollback image V1 sau migration xóa cột mà V1 cần sẽ gặp nguy cơ gì?
7. Vì sao `PVC` và `PV` không tự khôi phục nội dung sau `rollout undo`?
8. Khác nhau giữa backup/snapshot, restore dữ liệu, forward-fix và compensation là gì?
9. `helm rollback` có mặc nhiên undo DB migration do Helm hook đã chạy không?
10. Vì sao HPA, GitOps và controller có thể làm kết quả `kubectl rollout undo` khác dự tính?
11. RPO và RTO ảnh hưởng lựa chọn phục hồi dữ liệu như thế nào?
12. Khi `kubectl rollout status` thành công, còn những phép kiểm chứng nào cần chạy?

**Đáp án ngắn:** (1) Lịch sử Pod template của Deployment, không phải snapshot hệ thống. (2) Không. (3) Không. (4) Pod đọc tham chiếu ngoài template từ trạng thái hiện có, đặc biệt khi container khởi động mới. (5) Revision cũ hoặc image bytes có thể không còn để phục hồi. (6) V1 có thể lỗi SQL và gây gián đoạn/thất thoát dữ liệu. (7) Dữ liệu volume lưu ngoài template. (8) Backup/snapshot lưu điểm dữ liệu; restore tái tạo dữ liệu có kế hoạch; forward-fix sửa hệ thống hiện tại; compensation bù tác động nghiệp vụ. (9) Không. (10) Các nguồn điều khiển khác có thể tái áp dụng cấu hình hoặc scale. (11) Đặt giới hạn thời gian khôi phục và mất dữ liệu chấp nhận được. (12) Readiness, Service/EndpointSlice, request thật, DB/schema, dependencies, metric nghiệp vụ và nguồn cấu hình.

## Tài liệu tham khảo chính thức

- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — revision, ReplicaSet, rollback, chiến lược RollingUpdate.
- [Kubernetes: Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment) — khi nào Pod template đổi và rollout được kích hoạt.
- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — tham chiếu cấu hình, cách cập nhật và giới hạn.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — quản lý dữ liệu nhạy cảm tách khỏi Pod template.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — vòng đời PV/PVC và reclaim policy.
- [Kubernetes: Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — điều kiện và cơ chế snapshot với CSI.
- [Helm: Helm Rollback](https://helm.sh/docs/helm/helm_rollback/) — rollback một release Helm (khác với Deployment rollout undo).

## Kết luận

**Rollback Deployment là rollback một phiên bản Pod template, không phải khôi phục toàn bộ trạng thái ứng dụng.** Nó có thể đưa image, probe và cấu hình khai báo **trong template** về bản trước, nhưng không tự hoàn tác nội dung ConfigMap/Secret, thay đổi Service, RBAC, cơ sở dữ liệu, PVC hay side effect với dịch vụ ngoài. Khi gặp sự cố, hãy xác định phạm vi nguyên nhân, kiểm tra **tương thích ngược của ứng dụng với dữ liệu hiện tại**, rồi lựa chọn rollback, forward-fix, restore hoặc bù trừ một cách có kiểm soát. Đánh giá thành công bằng **readiness, lưu lượng thật, tính nhất quán dữ liệu và sức khỏe phụ thuộc**, không chỉ bằng kết quả một lệnh `kubectl rollout status`.
