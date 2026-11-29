# Rủi ro khi người dùng có quyền tạo Pod có thể truy cập Secret trong namespace

Một giả định bảo mật dễ dẫn tới sai sót khi quản lý Kubernetes là: **“Người dùng không có quyền `get secrets` trong RBAC thì không thể lấy dữ liệu Secret.”** Điều đó chưa đủ. Nếu họ có quyền **tạo Pod với Pod spec tùy ý** trong một namespace, họ thường có thể khai báo Pod **tham chiếu tới Secret cùng namespace** thông qua biến môi trường hoặc volume. Kubelet sau đó đọc Secret để khởi chạy container. Dữ liệu được đưa vào môi trường/filesystem của tiến trình, dù chính người tạo Pod không được phép gọi API `GET /secrets` trực tiếp.

Điều này khiến quyền **`create pods`** có sức ảnh hưởng bảo mật lớn hơn vẻ ngoài: trong namespace có Secret nhạy cảm hoặc ServiceAccount quyền cao, khả năng chạy workload tùy ý có thể dẫn đến **truy cập gián tiếp tới credential, giả mạo danh tính workload và mở rộng quyền**. Đây là lý do không nên xem namespace là môi trường cho nhiều người không tin cậy lẫn nhau chỉ vì họ có Role riêng không cho đọc Secret.

Bài học nằm trong chương **Secret** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nó liên hệ trực tiếp tới Pod, Deployment, Service, RBAC, scheduling, networking, lưu trữ và vận hành an toàn: ai được tạo workload, workload được gắn danh tính nào, kubelet đưa dữ liệu gì vào container, dữ liệu có thể thoát ra bằng đường nào và cần giám sát/khắc phục sự cố ra sao.

**Mục tiêu học tập:**

- Giải thích vì sao **quyền tạo Pod** có thể cho phép sử dụng Secret trong namespace dù `get/list secrets` bị từ chối.
- Phân biệt **người gọi API Kubernetes**, **kubelet**, **container** và **ServiceAccount** theo từng chặng truy cập.
- Nhận biết các đường tham chiếu Secret: `env`, `envFrom`, volume `secret` và `projected`.
- Hiểu thêm rủi ro chọn `serviceAccountName` hoặc chạy workload dưới danh tính ServiceAccount có quyền mạnh.
- Thực hành có kiểm soát với **Secret giả không nhạy cảm**, kiểm tra Role và Pod demo, không tác động đến Secret thực của ai khác.
- Đề xuất biện pháp phòng vệ nhiều lớp: namespace isolation, giới hạn quyền tạo workload, admission policy, ServiceAccount, network, audit và quy trình ứng phó.

## 1. Secret bảo vệ điều gì và giới hạn của RBAC trực tiếp?

Kubernetes `Secret` là đối tượng API có namespace được dùng để chứa dữ liệu nhạy cảm hơn cấu hình thông thường, ví dụ mật khẩu ứng dụng, API token, private key, chứng chỉ hoặc thông tin đăng nhập registry. Một Secret có thể gồm `data` (dữ liệu được biểu diễn bằng base64) hoặc `stringData` (đầu vào dạng chuỗi được API server chuyển thành dữ liệu của Secret).

Ví dụ **chỉ chứa giá trị giả, không phải credential**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-placeholder
type: Opaque
stringData:
  DEMO_VALUE: "training-only-not-a-credential"
```

**Base64 không phải mã hóa bảo mật.** Secret cần được bảo vệ bằng RBAC, mã hóa khi lưu trên etcd theo cấu hình cluster, TLS, bảo mật node, kiểm soát log và quy trình quản lý vòng đời/rotation. Giá trị `stringData` xuất hiện dưới dạng văn bản trong file manifest; **không commit credential thật** theo cách ví dụ.

### 1.1. Quyền đọc trực tiếp bằng API

Với `Role` hoặc `ClusterRole`, người quản trị có thể cấp hoặc không cấp quyền:

| Resource / verb | Người dùng có thể làm gì trực tiếp? |
| --- | --- |
| `secrets` + `get` | Đọc một Secret mà RBAC cho phép |
| `secrets` + `list` | Liệt kê Secret trong phạm vi được phép; phản hồi list có thể chứa dữ liệu Secret |
| `secrets` + `watch` | Theo dõi thay đổi Secret có quyền xem |
| `secrets` + `create` | Tạo Secret mới, không tự tương đương quyền đọc mọi Secret cũ |
| `pods` + `create` | Tạo Pod và chỉ định Pod spec, trong đó có thể **tham chiếu Secret** |
| `pods/log` + `get` | Đọc log của Pod theo quyền cho phép |
| `pods/exec` + `create` | Thực hiện lệnh bên trong container đang chạy nếu được cấp quyền |

**Sai lầm phổ biến:** đánh giá quyền dữ liệu chỉ dựa trên `get secrets=no` mà không xét những verb khác như `create pods`, tạo controller sinh Pod, quyền exec/log và khả năng đưa dữ liệu ra ngoài.

### 1.2. Đọc Secret trực tiếp khác sử dụng Secret từ Pod

```mermaid
sequenceDiagram
    participant U as Người dùng/CI identity
    participant API as Kubernetes API server
    participant SCH as Scheduler
    participant K as Kubelet
    participant S as Secret API object
    participant P as Container trong Pod
    U->>API: POST Pod với secretKeyRef
    API-->>U: Cho phép nếu RBAC + admission chấp nhận
    API->>SCH: Pod cần được schedule
    SCH-->>K: Pod được gán tới node
    K->>API: Lấy Secret cần cho Pod theo quyền của node
    API->>S: Truy xuất dữ liệu
    S-->>API: Dữ liệu Secret
    API-->>K: Dữ liệu cấp cho Pod
    K->>P: Tạo env hoặc mount volume
    Note over P: Process có thể đọc dữ liệu đã cấp
```

Kubelet dùng danh tính/quyền dành cho node, dưới cơ chế kiểm soát như **Node authorizer** và admission liên quan nếu cluster được cấu hình phù hợp. **Pod không cần ServiceAccount có quyền `get secrets` chỉ để kubelet đưa một Secret được tham chiếu vào container.** Quyền Kubernetes API của ServiceAccount và cơ chế kubelet cung cấp Secret là hai việc khác nhau.

Phía người dùng chỉ cần được phép tạo Pod với những trường tham chiếu đó, **nếu không có admission policy nào ngăn**. Vì vậy việc giới hạn API `get/list secrets` là cần thiết nhưng **chưa đủ**.

## 2. Đường đi khiến Pod có thể sử dụng Secret

### 2.1. Một key qua `env.valueFrom.secretKeyRef`

```yaml
containers:
  - name: app
    image: busybox:1.36
    env:
      - name: DEMO_VALUE
        valueFrom:
          secretKeyRef:
            name: lab-placeholder
            key: DEMO_VALUE
```

Trường `secretKeyRef` cho kubelet biết **tên Secret và key** cần đưa thành biến môi trường của container. Nếu Pod khởi chạy thành công, tiến trình có thể đọc `DEMO_VALUE` như một env var thông thường. Không có yêu cầu RBAC `get secrets` trực tiếp đối với ServiceAccount của tiến trình chỉ để nhận giá trị này.

**Lưu ý:** env được chốt tại thời điểm container khởi chạy; sửa Secret sau đó không làm env của tiến trình đang chạy tự thay đổi. Việc đưa credential vào environment cũng có rủi ro bị vô tình in ra qua log, debug dump hoặc telemetry.

### 2.2. Nhiều key qua `envFrom.secretRef`

```yaml
envFrom:
  - secretRef:
      name: lab-placeholder
```

`envFrom` đưa các key có tên phù hợp trong Secret thành nhiều biến môi trường. Với Secret có nhiều credential, phạm vi dữ liệu mà container nhận có thể rộng hơn việc tham chiếu một key.

**Nguyên tắc phòng vệ:** cấp cho workload đúng credential cần thiết, tránh một Secret lớn chứa toàn bộ mật khẩu của nhiều hệ thống rồi mount cho mọi ứng dụng.

### 2.3. Volume Secret và projected volume

```yaml
volumes:
  - name: demo-secret
    secret:
      secretName: lab-placeholder
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: demo-secret
        mountPath: /run/demo-secret
        readOnly: true
```

Kubelet cung cấp dữ liệu Secret thành file trong volume; process trong container có thể đọc những file mà quyền filesystem cho phép. Mount `readOnly: true` giúp ngăn sửa nội dung volume từ container nhưng **không ngăn đọc dữ liệu**.

Pod cũng có thể dùng `projected` volume để gom một số nguồn, bao gồm Secret và token ServiceAccount theo cấu hình:

```yaml
volumes:
  - name: app-data
    projected:
      sources:
        - secret:
            name: lab-placeholder
            items:
              - key: DEMO_VALUE
                path: demo-value
```

Khi thiết kế policy giới hạn Secret, **không chỉ kiểm tra `env[].valueFrom.secretKeyRef`**. Cần bao phủ `envFrom`, `volumes[].secret`, `projected.sources[].secret`, **init container** và những loại container/resource có thể tạo ra Pod. Nếu có thêm integration như CSI Secret Store hoặc controller bên ngoài, phải hiểu đường truy cập riêng của integration đó.

### 2.4. Namespace là phạm vi tham chiếu

Secret trong ví dụ phải nằm trong **cùng namespace** với Pod tham chiếu. Một Pod ở `team-a` không thể trực tiếp đặt `secretKeyRef.name` để lấy Secret chỉ tồn tại ở `team-b` theo cách tham chiếu Secret thông thường.

Do đó, **phân tách namespace theo ranh giới tin cậy** là lớp phòng vệ quan trọng. Tuy nhiên namespace vẫn chia sẻ hạ tầng cluster/node; nếu cần cách ly mạnh giữa các tenant không tin cậy, phải đánh giá thêm mức cách ly node, policy, hệ điều hành và thậm chí cluster riêng.

## 3. Vì sao chỉ thu hồi `get secrets` không loại bỏ rủi ro?

Giả sử namespace `payments-prod` chứa Secret `payment-api-credential`. Một người dùng có Role **không cho `get/list secrets`** nhưng lại cho **`create pods`** với Pod spec tùy ý.

Khi đó:

1. Người dùng không thể gọi `kubectl get secret payment-api-credential` bằng danh tính của mình.
2. Nhưng API server có thể chấp nhận Pod spec tham chiếu Secret ấy nếu RBAC cho tạo Pod và admission không giới hạn nguồn Secret.
3. Kubelet trên node lấy dữ liệu Secret cần cho Pod.
4. Process chạy trong Pod có thể sử dụng dữ liệu ấy.

Việc dữ liệu đến được process đã phá vỡ mục tiêu “người dùng này không được truy cập credential”. Không nhất thiết phải có `pods/exec`: với khả năng chọn image/command và đường kết nối của workload, người tạo Pod có thể làm chương trình **sử dụng hoặc làm lộ dữ liệu** theo nhiều cách. Vì vậy **chỉ chặn `exec` hoặc `pods/log` vẫn không đủ** để bù cho quyền tạo Pod tùy ý.

### 3.1. Mô hình tư duy đúng: phân quyền trực tiếp và phân quyền gián tiếp

| Câu hỏi | Phải kiểm tra |
| --- | --- |
| Ai đọc được Secret qua Kubernetes API? | `get/list/watch secrets` của user, group, ServiceAccount |
| Ai tạo được Pod tham chiếu Secret? | `create pods`, controller sinh Pod và admission |
| Ai thay được Pod template của workload đang tồn tại? | `create/patch/update deployments`, Jobs, CronJobs và controller tương ứng |
| Pod có thể chọn ServiceAccount nào? | `serviceAccountName` và admission policy ràng buộc danh tính |
| Ai đọc được dữ liệu sau khi mount? | Process/container, người có quyền exec/log, công cụ debug và pipeline observability |
| Dữ liệu có thể đi đâu? | Kết nối egress, log sink, volume/queue/storage và các hệ thống tích hợp |

**Quyền tạo workload là quyền thực thi code trong cluster.** Vì vậy khi review RBAC, cần phân tích khả năng đi qua các resource liên quan thay vì chỉ một verb đối với `secrets`.

### 3.2. `resourceNames` cho Secret không kiểm soát Pod reference

RBAC có thể dùng `resourceNames` để giới hạn một số thao tác trực tiếp trên Secret theo tên. Nhưng một Rule chỉ cho `get` đối với `allowed-secret` **không tự khiến API server từ chối Pod tham chiếu `other-secret`**. Pod spec là đối tượng khác, và quyền tạo Pod không được chuẩn RBAC nội bộ tự kiểm tra từng `secretKeyRef` qua quy tắc `get` của người tạo.

Với yêu cầu “người này chỉ được chạy Pod sử dụng Secret A”, cần cơ chế **admission policy** hoặc một hệ thống phát hành chỉ cho phép template đã được duyệt; không chỉ một Role ở resource `secrets`.

## 4. Rủi ro thứ hai: chọn danh tính ServiceAccount của Pod

Một Pod thường khai báo hoặc mặc định sử dụng `serviceAccountName` trong namespace. Nếu một namespace chứa ServiceAccount có quyền API cao, người có thể tạo Pod tùy ý **có thể chọn chạy container dưới danh tính ServiceAccount đó**, trừ khi có policy chặn việc sử dụng danh tính không được phép.

```yaml
spec:
  serviceAccountName: app-runner
  containers:
    - name: worker
      image: registry.example.com/team/worker:1.0.0
```

Đây chỉ là mảnh minh họa Pod spec; `app-runner` và image là tên giả định. Kubelet có thể cấp **token ServiceAccount dạng projected, có thời hạn và audience phù hợp** cho Pod theo cơ chế của cluster, trừ khi automount bị tắt và không có cơ chế cấp token khác.

Nếu ServiceAccount đó có quyền rộng hơn người tạo Pod, **khả năng chạy code trong Pod dưới identity đó** có thể tạo đường dẫn đến hành động API vượt phạm vi mà người dùng ban đầu được phép. Ví dụ, người tạo không thể sửa Deployment trực tiếp nhưng Pod có thể có danh tính được phép làm việc ấy.

### 4.1. Phải phân biệt ba danh tính

| Danh tính | Dùng lúc nào? | Quyền cần kiểm soát |
| --- | --- | --- |
| User/CI principal gửi yêu cầu tạo Pod | Khi gọi Kubernetes API | RBAC `create pods`, create/patch các workload controller, admission |
| Kubelet/Node identity | Khi chuẩn bị container, Secret/volume, runtime | Node authorizer, phạm vi node, policy bảo vệ kubelet và node |
| ServiceAccount của Pod | Khi tiến trình/sidecar gọi Kubernetes API | RoleBinding/ClusterRoleBinding của ServiceAccount, việc gắn token |

Việc **ServiceAccount không có `get secrets`** không loại bỏ khả năng kubelet mount một Secret được tham chiếu. Ngược lại, ServiceAccount có quyền mạnh làm tăng hậu quả nếu người tạo Pod được chọn nó.

### 4.2. `automountServiceAccountToken: false` hữu ích nhưng không đủ

```yaml
spec:
  automountServiceAccountToken: false
```

Thiết lập này ngăn cơ chế **tự động mount API token** vào Pod theo hành vi mặc định, thích hợp cho workload không gọi Kubernetes API. Tuy nhiên:

- Nó **không cấm `env` hoặc `volumes` tham chiếu Secret**.
- Nó **không tự chặn một Pod spec khác** mà người có quyền tạo Pod tùy ý gửi lên, nếu không có admission policy.
- Cần xem xét cả các projection/token requests hoặc cơ chế danh tính workload khác được cluster cho phép.
- Nếu ứng dụng thực sự cần gọi API, phải cấp ServiceAccount có quyền tối thiểu và kiểm soát ai được dùng nó.

**Bài học:** giảm số token được tự động phát là tốt, nhưng muốn phân tách quyền của người tạo Pod và workload phải **kiểm soát cả lựa chọn ServiceAccount và nội dung Pod spec**.

## 5. Quyền tạo Deployment, Job hoặc CronJob cũng cần được đánh giá

Không phải ai cũng có verb `create pods` trực tiếp. Tuy nhiên, một người có quyền **tạo hoặc sửa các controller sinh Pod** có thể điều khiển Pod template:

- `Deployment` / `ReplicaSet`: `spec.template.spec`.
- `Job` / `CronJob`: Pod template của Job hoặc `CronJob.spec.jobTemplate.spec.template`.
- `DaemonSet` / `StatefulSet`: Pod template tương ứng.
- Những CRD/operator tạo Pod: tùy loại tài nguyên và logic của controller.

Do đó cần xem cả quyền `create`, `update`, `patch` trên các workload controller và quyền sửa template/values trong Helm/GitOps pipeline.

### 5.1. Ví dụ quyền tưởng như ít nhưng tác động lớn

| Quyền được cấp | Rủi ro nếu không có chính sách phụ |
| --- | --- |
| `create pods` tùy ý trong namespace có nhiều Secret | Tham chiếu và dùng Secret của workload khác |
| `update/patch deployments` tùy ý | Đổi Pod template sang image/command khác và tham chiếu Secret |
| `create jobs` tùy ý | Tạo Pod chạy ngắn hạn vẫn có thể mount Secret |
| `create cronjobs` tùy ý | Tạo chuỗi Job lặp lại, tăng diện tích tấn công và tải |
| `create pods` tại namespace có SA quyền cao | Dùng `serviceAccountName` của SA đó nếu không bị kiểm soát |
| `get pods/log` hoặc `create pods/exec` trên Pod chứa credential | Có thể quan sát dữ liệu bị ghi log hoặc thao tác trong container |

**Quyền sửa Role/RoleBinding** cần được giới hạn riêng, nhưng ngay cả khi đã chặn role escalation trực tiếp, vẫn có thể còn đường **workload-based access** nếu không giới hạn khả năng tạo Pod.

## 6. Thực hành an toàn: chỉ dùng Secret giả trong namespace riêng

Mục tiêu lab là **minh họa cơ chế cấp dữ liệu từ Secret cho Pod**, tuyệt đối không thử trên Secret thật hoặc namespace của người khác. Chúng ta tạo:

1. Namespace `secret-access-lab`.
2. Secret `lab-placeholder` chỉ chứa chuỗi `training-only-not-a-credential`.
3. ServiceAccount `pod-author`, Role cho phép `create/get/list pods` và `get pods/log` nhưng **không cấp `get secrets`**, RoleBinding tương ứng.
4. Pod `secret-consumer-demo` tham chiếu Secret giả; script in **giá trị giả** để kiểm tra môi trường rồi kết thúc.

**Điều kiện:** cluster thử nghiệm, `kubectl` đúng context, quyền tạo namespace, Secret, ServiceAccount, Role/RoleBinding và Pod; node tải được `busybox:1.36`. Để thử danh tính `pod-author` bằng cờ `--as`, tài khoản người thực hành còn cần quyền **impersonate** phù hợp; không tự cấp quyền impersonate trên cluster dùng chung. Nếu không có quyền impersonate, vẫn có thể quan sát cơ chế Pod mount dummy Secret bằng tài khoản hiện tại, nhưng không dùng kết quả đó làm bằng chứng về quyền của danh tính giả định.

### 6.1. Chuẩn bị namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace secret-access-lab

kubectl auth can-i create secrets -n secret-access-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n secret-access-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n secret-access-lab
kubectl auth can-i create pods -n secret-access-lab
```

Nếu namespace trùng tên đã tồn tại, hãy chọn tên mới được phép quản lý và sửa các lệnh/manifest tương ứng; không ghi đè tài nguyên thuộc đội khác.

### 6.2. Lưu file `lab-setup.yaml`

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-placeholder
type: Opaque
stringData:
  DEMO_VALUE: "training-only-not-a-credential"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-author
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-author-role
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["create", "get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-author-binding
subjects:
  - kind: ServiceAccount
    name: pod-author
    namespace: secret-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-author-role
```

Role cố ý **không có bất kỳ rule nào cho `secrets`**. `pod-author` vẫn có quyền tạo Pod trong namespace này. `automountServiceAccountToken: false` trên ServiceAccount giúp tránh tự động mount API token khi không cần, nhưng như sẽ thấy, **không cản Secret được Pod tham chiếu tường minh**.

Áp dụng:

```bash
kubectl -n secret-access-lab apply --dry-run=server -f lab-setup.yaml
kubectl -n secret-access-lab apply -f lab-setup.yaml

kubectl -n secret-access-lab get serviceaccount pod-author
kubectl -n secret-access-lab get role pod-author-role
kubectl -n secret-access-lab get rolebinding pod-author-binding
```

**RBAC lưu ý:** tạo `Role` và `RoleBinding` có các kiểm tra hạn chế escalation/bind của Kubernetes. Một người không có quyền phù hợp có thể bị từ chối dù đang ở namespace thử nghiệm. Không dùng quyền cluster-admin hoặc thêm quyền `escalate`/`bind` như cách vượt qua lỗi trên cluster dùng chung; hãy dùng môi trường lab do quản trị viên chuẩn bị.

### 6.3. Lưu Pod `lab-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-consumer-demo
  labels:
    app: secret-access-lab
spec:
  serviceAccountName: pod-author
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'Dummy input from Secret: %s\n' "$DEMO_VALUE"
          echo "This is not a real credential."
      env:
        - name: DEMO_VALUE
          valueFrom:
            secretKeyRef:
              name: lab-placeholder
              key: DEMO_VALUE
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Container **chỉ in một chuỗi dummy đã công khai trong manifest**, không gửi dữ liệu ra hệ thống bên ngoài, không dùng quyền host, không cần đọc API Kubernetes và kết thúc sau khi in. Ở workload thực tế **không được ghi Secret vào log**: đó là điều bài lab chủ động minh họa rủi ro bằng một giá trị giả vô hại.

### 6.4. Kiểm tra phân quyền của danh tính giả định

**Chỉ thực hiện khi bạn có quyền impersonate ServiceAccount này** trong namespace lab:

```bash
# Kiểm tra danh tính pod-author qua impersonation được cấp phép
kubectl auth can-i get secrets \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author

kubectl auth can-i create pods \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author

kubectl auth can-i get pods/log \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author
```

Nếu RoleBinding vừa tạo là nguồn quyền duy nhất cho `pod-author` và không có cấp quyền rộng hơn từ nơi khác, kết quả dự kiến lần lượt là `no`, `yes`, `yes`. Trường hợp bị từ chối `impersonate`, kết quả là lỗi quyền **của tài khoản đang chạy phép thử**, không phải bằng chứng rằng `pod-author` có hoặc không có quyền kia.

Trên cluster của tổ chức, danh tính có thể có thêm quyền từ những RoleBinding/ClusterRoleBinding khác; cần xem toàn bộ permission effective trước khi kết luận. Lab dùng ServiceAccount để mô phỏng một chủ thể tạo Pod; không được lấy token thực của người dùng khác.

### 6.5. Tạo Pod dummy và quan sát

Khi có quyền impersonate thích hợp, có thể gửi yêu cầu tạo Pod **trong namespace bài tập** dưới danh tính `pod-author`:

```bash
kubectl -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author \
  create -f lab-pod.yaml
```

Nếu không có quyền impersonate nhưng có quyền tạo Pod trong namespace lab, bạn có thể dùng danh tính **của chính mình** để quan sát cơ chế:

```bash
kubectl -n secret-access-lab create -f lab-pod.yaml
```

**Chỉ chọn một trong hai lệnh tạo**; lần tạo thứ hai sẽ báo `AlreadyExists` nếu Pod cùng tên đã có. Cách thứ hai không chứng minh được rằng một chủ thể thiếu quyền `get secrets` có thể tạo Pod; nó chỉ xác nhận env được đưa vào container khi Pod đã được API chấp nhận.

Kiểm tra Pod và đọc log dummy:

```bash
kubectl -n secret-access-lab get pod secret-consumer-demo -o wide
kubectl -n secret-access-lab describe pod secret-consumer-demo
kubectl -n secret-access-lab logs pod/secret-consumer-demo -c demo
```

Đầu ra kỳ vọng:

```text
Dummy input from Secret: training-only-not-a-credential
This is not a real credential.
```

Đây là **kết quả mong đợi khi lab chạy thành công**, không phải kết quả đã được thực thi trên cluster cụ thể. Pod thường kết thúc với pha `Succeeded` sau khi command thoát mã 0; điều này không phải CrashLoopBackOff.

**Kết luận của lab:** Pod có thể nhận giá trị từ một Secret bằng `secretKeyRef` trong khi Role của `pod-author` không có quyền đọc Secret trực tiếp. Bằng chứng RBAC đầy đủ chỉ có khi việc impersonation được phép và không có quyền bổ sung ngoài ý định. Không suy diễn khả năng này sang namespace khác hoặc Secret mà bạn chưa được phép dùng.

### 6.6. Dọn dẹp

```bash
# Xóa Pod demo trước, sau đó dọn các resource của chính lab
kubectl -n secret-access-lab delete -f lab-pod.yaml
kubectl -n secret-access-lab delete -f lab-setup.yaml
```

Chỉ xóa namespace nếu chính bạn đã tạo riêng nó và đã xác minh không có tài nguyên/dữ liệu khác của người khác:

```bash
kubectl delete namespace secret-access-lab
```

Không áp dụng manifest/lệnh của bài tập cho Secret thật, namespace production hoặc ServiceAccount có quyền rộng.

## 7. Các tầng phòng vệ: chỉ RBAC chưa đủ

Để giảm rủi ro, cần kiểm soát **khả năng tạo workload và nội dung Pod spec**, không chỉ quyền đọc Secret API.

### 7.1. Phân tách namespace theo ranh giới tin cậy

Một thiết kế phù hợp có thể là:

```text
namespace team-a-dev
  ├── Developers A có quyền tạo workload
  └── Secrets chỉ dành cho ứng dụng/team A ở dev

namespace payments-prod
  ├── Pod templates do CI/CD/đơn vị vận hành được phê duyệt quản lý
  ├── Secrets production chỉ dùng bởi workloads được phép
  └── Developer thường chỉ có quyền quan sát giới hạn
```

Không đặt Secret production nhạy cảm cùng namespace với những người được quyền **tạo Pod tùy ý** nếu mục tiêu là họ không thể sử dụng Secret đó. Chia namespace chỉ thực sự hữu ích khi RBAC, policies, network và workload ownership được thiết lập đồng bộ; không biến nó thành cách ly tuyệt đối khỏi lỗ hổng node/kernel.

### 7.2. Hạn chế tạo/sửa Pod và workload controller

Những người không cần tạo Pod tự do nên được cung cấp quy trình an toàn hơn:

- Chỉ được đọc trạng thái/log không nhạy cảm theo vai trò.
- Được đề xuất thay đổi qua GitOps/CI có review, thay vì `kubectl apply` Pod tùy ý.
- Dùng mẫu workload được phê duyệt, với image, command, Secret ref và ServiceAccount bị giới hạn.
- Nếu cần môi trường tự phục vụ, cấp namespace/tenant riêng với Secret của họ và guardrails phù hợp.

**Cần rà soát cả `create/patch/update` trên Deployment, Job, CronJob, DaemonSet, StatefulSet**, không chỉ `pods`. Controller nào có thể sinh Pod đều có thể trở thành đường truy cập gián tiếp.

### 7.3. Admission policy giới hạn Secret reference

RBAC thông thường không có trường “chỉ cho phép tạo Pod sử dụng `secret-a`”. Hãy dùng cơ chế **validating admission** tương ứng với Kubernetes/cluster:

- `ValidatingAdmissionPolicy` dùng CEL (trên cluster hỗ trợ) hoặc admission webhook.
- Policy engine như **Kyverno**/**OPA Gatekeeper** khi tổ chức đã cài đặt và quản lý.
- Admission từ nền tảng/managed Kubernetes nếu có và đáp ứng yêu cầu.

Ví dụ **chính sách mang tính nguyên tắc**, không phải manifest CEL đầy đủ:

```text
Nếu chủ thể tạo workload thuộc nhóm developer:
  - chỉ cho phép Secret references thuộc tập cho phép của namespace/team
  - chỉ cho phép serviceAccountName thuộc tập service account được duyệt
  - chặn container tùy ý dùng image, command hoặc đặc quyền ngoài chính sách
  - áp dụng cho Pod và tất cả Pod templates của controller được cho phép
  - audit kết quả admit/deny và quản lý ngoại lệ có thời hạn
```

Khi hiện thực, phải kiểm tra đầy đủ các vị trí:

| Vị trí trong Pod spec | Cần kiểm tra |
| --- | --- |
| `containers[].env[].valueFrom.secretKeyRef` | Secret key được tham chiếu |
| `containers[].envFrom[].secretRef` | Toàn bộ Secret được nạp qua env |
| `initContainers[]` | Các đường tham chiếu tương tự trong init container |
| `volumes[].secret.secretName` | Secret volume trực tiếp |
| `volumes[].projected.sources[].secret.name` | Secret trong projected volume |
| `imagePullSecrets[].name` | Thông tin truy cập registry có thể được Pod sử dụng |
| `serviceAccountName` | Danh tính được cấp cho workload |
| Pod templates của Deployment/Job/CronJob/... | Đường tạo Pod gián tiếp |

Một policy chỉ chặn `env` nhưng bỏ qua Secret volume hoặc CronJob Pod template là **không đủ**. Cần xét các đường runtime khác như container debugging/ephemeral containers, sidecars và các CRD/operator do tổ chức cho phép.

### 7.4. Pod Security Admission không phải Secret access policy

**Pod Security Admission** (các profile Privileged/Baseline/Restricted) giúp kiểm soát nhiều thuộc tính bảo mật Pod: privileged, hostPath, host namespaces, capabilities, security context... Tuy nhiên, profile `restricted` **không tự chứng minh Pod không được tham chiếu Secret khác trong cùng namespace**.

Do đó:

- Dùng Pod Security Admission để hạn chế rủi ro container/host.
- Dùng RBAC và admission policy chuyên biệt để kiểm soát **ai tạo Pod, Pod tham chiếu Secret nào và chọn ServiceAccount nào**.
- Dùng kiểm thử policy cho các đường Pod template khác nhau để tránh thiếu sót.

### 7.5. ServiceAccount theo ứng dụng và quyền tối thiểu

Mỗi nhóm workload nên có ServiceAccount phù hợp thay vì một ServiceAccount dùng chung với `ClusterRoleBinding` rộng:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-reader
automountServiceAccountToken: false
```

Trong môi trường cần gọi Kubernetes API, cấp Role tối thiểu trên đúng resource/namespace và bật token mount có kiểm soát. Khi Pod creator có thể tự chọn một SA có quyền cao, **RBAC mạnh của SA không có nghĩa principal ban đầu được cách ly tốt**. Quy tắc admission cho `serviceAccountName` là một phần của quản trị workload.

### 7.6. NetworkPolicy, egress và telemetry

Egress policy có thể làm giảm đường dữ liệu đi từ Pod tới dịch vụ bên ngoài, nhưng:

- NetworkPolicy chỉ được thực thi nếu **CNI/network implementation** của cluster hỗ trợ và cấu hình đúng.
- Chặn egress không giải quyết mọi đường lộ, ví dụ **log, volume hay API khác được cho phép**.
- Egress “default deny” cần ngoại lệ có chủ đích cho DNS/API/dependency; triển khai sai có thể làm workload lỗi.
- NetworkPolicy không thay thế việc chặn Pod tham chiếu Secret trái phép **ngay từ admission**.

Telemetry, audit và secret scanning là lớp phát hiện, không phải lá chắn duy nhất. Một phát hiện tốt là **cảnh báo Pod mới tham chiếu Secret không thuộc ứng dụng được phê duyệt**, phối hợp với identity tạo Pod và thay đổi workload template.

## 8. Quyền nào cần rà soát trong một bản kiểm tra RBAC?

### 8.1. Ma trận rà soát

| Nhóm quyền | Câu hỏi điều tra | Rủi ro |
| --- | --- | --- |
| `get/list/watch secrets` | Principal có đọc dữ liệu Secret trực tiếp không? | Lộ dữ liệu qua Kubernetes API |
| `create pods` | Principal có thể gửi Pod spec bất kỳ? | Đọc gián tiếp Secret và chạy code tùy ý |
| `patch/update deployments` | Principal có thể thay image/env/volume? | Điều khiển container đang dùng credential |
| `create jobs/cronjobs` | Có thể tạo workload ngắn hạn/lặp lại? | Đường truy cập gián tiếp và thực thi lặp |
| `create pods/exec`, `get pods/log` | Có thể tương tác với container/log? | Tiết lộ giá trị được ứng dụng in ra hoặc đọc |
| `create pods/ephemeralcontainers` hoặc sửa subresource tương ứng | Có thể thêm debug container vào Pod có sẵn không? | Tăng quyền quan sát workload theo cấu hình |
| `create rolebindings`, `bind/escalate` | Có đường mở rộng quyền RBAC trực tiếp? | Quyền API mạnh hơn theo cơ chế bind/escalate |
| `impersonate` user/group/ServiceAccount | Có thể tự nhận danh tính khác? | Vượt qua phân quyền gắn với principal ban đầu |
| `create serviceaccounts` / chọn `serviceAccountName` | Có thể đặt Pod chạy dưới SA quyền cao? | Truy cập API bằng identity workload |
| `delete secrets` | Có thể phá nguồn cấu hình đang dùng? | Availability và khả năng rollback |

Tên verb/subresource phải kiểm tra theo **API Kubernetes và chính sách cụ thể**. Danh sách chỉ mang tính định hướng review, không thay thế kiểm kê đầy đủ quyền effective theo user, group, ServiceAccount và các binding được kế thừa.

### 8.2. Dùng `kubectl auth can-i` để kiểm tra

Ví dụ cho danh tính hiện tại:

```bash
kubectl config current-context
kubectl auth can-i get secrets -n secret-access-lab
kubectl auth can-i list secrets -n secret-access-lab
kubectl auth can-i create pods -n secret-access-lab
kubectl auth can-i create deployments.apps -n secret-access-lab
kubectl auth can-i create jobs.batch -n secret-access-lab
kubectl auth can-i get pods/log -n secret-access-lab
kubectl auth can-i create pods/exec -n secret-access-lab
```

Để xem danh sách quyền mà API server đánh giá cho **chính danh tính đang dùng** trong namespace (nếu được hỗ trợ):

```bash
kubectl auth can-i --list -n secret-access-lab
```

Kết quả `can-i` là một phép kiểm tra quyền RBAC/admission được hỗ trợ cho action cụ thể; nó **không chứng minh** Pod spec tuỳ ý sẽ được admission cho phép hoặc ứng dụng có thể pull image, schedule và mount Secret. Để kiểm tra an toàn, kết hợp dry-run, policy tests và cluster lab.

### 8.3. Các vai trò dựng sẵn có thể không phù hợp cho multi-tenant nhạy cảm

Role/ClusterRole dựng sẵn như `view`, `edit`, `admin` có phạm vi quyền khác nhau. Đặc biệt, không được giả định `edit` là “chỉ sửa workload an toàn” trong mọi bối cảnh; quyền sửa workload có thể mở đường dùng Secret/ServiceAccount trong namespace. Với namespace nhạy cảm, nên review permission effective và xây Role theo **nhiệm vụ thực tế**, không cấp vai trò rộng chỉ để giảm số thao tác quản trị.

## 9. Phát hiện dấu hiệu bất thường và điều tra sự cố

Với một cluster đã bật Kubernetes audit logging và có hệ thống tập trung:

- Theo dõi **create/patch/update** Pod, Job, CronJob, Deployment từ principal ít quen thuộc hoặc ngoài pipeline chuẩn.
- Phân tích các Pod template mới thêm `secretKeyRef`, `envFrom.secretRef`, `volumes.secret` hoặc chọn `serviceAccountName` khác quy chuẩn.
- Cảnh báo sự kiện tạo Pod ngắn hạn bất thường ở namespace production, thay đổi container image/command/args hoặc sử dụng quyền exec vào Pod chứa credential.
- Phát hiện Secret bị dùng ngoài các deployment/ServiceAccount được phê duyệt khi có telemetry/policy phù hợp.
- Kết hợp audit với registry image digest, admission decision, Pod UID, ownerReferences, log và network flow.

**Giới hạn quan sát:** Kubernetes Events/`kubectl describe pod` không phải hệ thống audit đầy đủ, và dữ liệu trong log Pod không được đảm bảo tồn tại lâu. Audit có thể chứa metadata hoặc payload nhạy cảm tùy policy và audit level: phải bảo vệ hệ thống audit như dữ liệu bảo mật.

### 9.1. Những lệnh đọc trạng thái ít rủi ro

Trong namespace lab hoặc phạm vi bạn được cấp:

```bash
kubectl -n secret-access-lab get pods -o wide
kubectl -n secret-access-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n secret-access-lab get rolebindings
kubectl -n secret-access-lab get roles
kubectl -n secret-access-lab get serviceaccounts
kubectl -n secret-access-lab describe pod secret-consumer-demo
```

Lưu ý `get pods -o yaml` hoặc `describe pod` có thể tiết lộ **tên Secret, key được tham chiếu hoặc cấu hình nhạy cảm**, dù thường không hiển thị plaintext `Secret.data`. Tránh đăng nguyên output lên ticket công khai nếu chưa phân loại.

### 9.2. Phân biệt nguyên nhân container không khởi chạy

| Triệu chứng | Giải thích có thể | Cần kiểm tra |
| --- | --- | --- |
| `Forbidden` khi tạo Pod | User thiếu `create pods` hoặc admission từ chối | RBAC và thông điệp admission |
| `CreateContainerConfigError` | Secret/key bắt buộc không tồn tại, namespace sai | Pod Events, tên Secret/key |
| `FailedMount` | Kubelet không lấy/mount được Secret volume | Pod Events, API/node, Secret ref |
| Pod `Pending` | Scheduler chưa tìm được node hoặc quota/policy chặn | `describe pod`, requests, node taints |
| `ImagePullBackOff` | Image/registry credential/network lỗi | Image reference, imagePullSecrets và Events |
| Pod chạy nhưng ứng dụng báo thiếu biến | Env ref sai key hoặc ứng dụng đọc tên biến khác | Pod template, app logs (không in Secret) |
| Secret đổi nhưng env không cập nhật | Env được chốt lúc container tạo | Rollout/tạo Pod mới khi đã phê duyệt |

Không vì một Pod bị lỗi cấu hình mà tăng quyền RBAC của user lên `get secrets` hoặc bỏ admission policy trong production. Hãy xác nhận nguyên nhân và phối hợp với chủ sở hữu nguồn credential.

## 10. Ứng phó nếu nghi ngờ Secret đã bị truy cập gián tiếp

Một sự cố có thể xuất phát từ Role cấp nhầm quyền tạo workload, một tài khoản CI bị lộ hoặc một Pod template bị sửa trái phép. Khi phát hiện:

1. **Xác định phạm vi**: namespace, Secret name, ServiceAccount liên quan, principal tạo Pod, thời điểm và resource bị thay đổi.
2. **Bảo toàn chứng cứ phù hợp**: audit events, Pod UID/ownerReferences, image digest, rollout history và telemetry; không in plaintext credential trong báo cáo.
3. **Ngăn hành vi tiếp diễn theo quy trình**: thu hồi quyền tạo workload/impersonate không cần thiết, chặn Pod template sai bằng admission và kiểm soát egress nếu phù hợp. Tránh xóa ồ ạt trước khi thu thập đủ chứng cứ hoặc khi đó là thành phần hệ thống thiết yếu.
4. **Đánh giá credential đã lộ hay chưa**: Secret được mount vào Pod không tự chứng minh đã bị dùng sai, nhưng phải coi đây là khả năng rủi ro nghiêm trọng nếu workload không được ủy quyền.
5. **Rotate/revoke credential bị ảnh hưởng**: thay token/key/password trong hệ thống nguồn, không chỉ thay `Secret.data`. Kiểm tra mọi ứng dụng phụ thuộc và thứ tự rollout để không gây gián đoạn.
6. **Kiểm tra hành động thứ cấp**: truy cập API, DB, cloud provider hoặc dịch vụ ngoài bằng credential; rà soát dấu hiệu thay đổi dữ liệu.
7. **Khắc phục nguyên nhân gốc**: phân tách namespace, giảm RBAC, quy định ServiceAccount/Secret reference và CI/CD ownership.
8. **Xác nhận an toàn sau phục hồi**: không còn Pod trái phép, credential cũ đã bị vô hiệu, workload hợp pháp Ready và có audit/alert phù hợp.

**Xóa một Pod nghi vấn không tự thu hồi được credential đã bị đọc.** Khi giá trị đã thoát khỏi ranh giới tin cậy, cần giả định nó có thể còn tồn tại bên ngoài cluster và xử lý bằng rotation/revocation theo mức độ rủi ro.

## 11. Những biện pháp thường bị hiểu nhầm là đủ

| Biện pháp đơn lẻ | Vì sao chưa đủ? | Bổ sung cần thiết |
| --- | --- | --- |
| Không cấp `get/list secrets` | Pod creator vẫn có thể tham chiếu Secret nếu admission cho phép | Hạn chế tạo Pod/template, kiểm soát Secret refs |
| Chỉ chặn `pods/exec` | Container được tạo vẫn có thể đọc env/volume và sử dụng dữ liệu | Kiểm soát chính Pod spec, egress và logging |
| Chỉ chặn `pods/log` | Không chặn process dùng credential hoặc đi qua kết nối được phép | Giới hạn workload, Secret và network |
| `automountServiceAccountToken: false` | Không cấm Secret env/volume và không áp đặt lên mọi Pod nếu người tạo tùy chỉnh spec | Policy cho Pod/SA và các nguồn token |
| Pod Security Admission `restricted` | Tập trung vào an toàn runtime, không phải quyền dùng Secret theo tên | Admission policy kiểm tra Secret refs |
| Namespace tách biệt nhưng RoleBinding quá rộng | Workload không tin cậy trong cùng namespace vẫn có thể chia sẻ Secret | Phân tách ranh giới tin cậy và kiểm tra RBAC |
| NetworkPolicy egress deny | Không chặn mọi đường rò rỉ và không kiểm soát Pod spec | Admission, log controls, Secret least privilege |
| Secret được mã hóa ở etcd | Bảo vệ dữ liệu lưu trữ, không ngăn kubelet cấp dữ liệu cho một Pod được tạo hợp lệ | Kiểm soát ai được phép tạo Pod dùng Secret |
| Secret immutable | Không ngăn đọc/tiêu thụ Secret; không bảo vệ khỏi xóa | Admission/RBAC/rotation |
| Dùng image được ký | Giảm nguy cơ image bị thay thế, nhưng image hợp lệ vẫn có thể được cấu hình dùng sai Secret | Ràng buộc image, command, Secret ref và identity |

**Không có một cờ Kubernetes duy nhất** bảo đảm “user được tạo mọi Pod trong namespace nhưng không thể dùng bất kỳ Secret nào ngoài danh sách cho phép” nếu không có cơ chế kiểm tra Pod spec thực sự. Thiết kế bảo mật phải coi **quyền chạy code** và **quyền tiếp xúc credential** là những quyền có quan hệ chặt.

## 12. Checklist đánh giá namespace trước khi cấp quyền tạo workload

1. **Xác định ranh giới tin cậy**: người/nhóm nào có thể tạo Pod và những Secret nào đang cùng namespace?
2. **Rà soát effective RBAC**: không chỉ `secrets`, mà cả `pods`, Deployments, Jobs, CronJobs, `pods/exec`, `pods/log` và impersonation.
3. **Không đặt credential chung trong namespace tự phục vụ không đáng tin cậy**: tách namespace theo ứng dụng/đội/môi trường.
4. **Quy định ServiceAccount theo workload**: không có danh tính toàn cluster mạnh mà bất kỳ người tạo Pod cũng được chọn.
5. **Thêm validating admission**: kiểm soát Secret references, ServiceAccount, image, security context và Pod templates của mọi controller được phép.
6. **Giảm quyền API token**: tắt automount ở workload không cần Kubernetes API; dùng token ngắn hạn và danh tính workload phù hợp.
7. **Giới hạn đường ra**: network egress theo nhu cầu, bảo vệ log/telemetry và không in credential.
8. **Kiểm tra Secret rotation**: xác định ứng dụng dùng env hay volume, khi nào cần rollout và cách revoke credential ở nguồn.
9. **Bật audit/alert phù hợp**: phát hiện Pod/template tham chiếu nguồn khác chính sách, đổi ServiceAccount và thao tác cấp quyền.
10. **Diễn tập policy**: thử cả env, envFrom, Secret volume, projected volume và init container trong namespace test.
11. **Dùng GitOps/CI có review**: giới hạn quyền thay đổi trực tiếp trên production và ghi nhận image digest/config thay đổi.
12. **Có runbook sự cố**: cách điều tra, cô lập, revoke, phục hồi và kiểm tra credential đã bị sử dụng hay chưa.

## 13. Bài tập tự kiểm tra

1. Một user không có quyền `get secrets` nhưng được tạo Pod trong namespace. Vì sao user đó vẫn có thể khiến container đọc Secret?
2. Thành phần nào đọc Secret từ API để mount vào container: user gửi Pod, ServiceAccount của ứng dụng hay kubelet?
3. `env.valueFrom.secretKeyRef` và `volumes[].secret` khác nhau thế nào về cách đưa dữ liệu đến process?
4. Tại sao `readOnly: true` trên Secret volume không ngăn container đọc credential?
5. Nếu một user chỉ được tạo Pod ở namespace `dev-a`, họ có tham chiếu trực tiếp Secret chỉ ở `prod-b` qua `secretKeyRef` thông thường được không?
6. Khi user được tạo Pod với `serviceAccountName` tùy ý, vì sao một ServiceAccount quyền cao trong cùng namespace là rủi ro?
7. `automountServiceAccountToken: false` có loại bỏ nguy cơ Pod tham chiếu Secret không?
8. Vì sao chỉ chặn `pods/exec` và `pods/log` không đủ khi Pod creator có thể chọn image/command tùy ý?
9. Một Role giới hạn `get secrets` bằng `resourceNames` có tự hạn chế tên Secret trong Pod spec không?
10. Nếu policy chỉ quét `env[].secretKeyRef`, những vị trí tham chiếu Secret nào còn có thể bị bỏ sót?
11. Pod Security Admission `restricted` có đồng nghĩa với “Pod không thể đọc Secret trái phép” không?
12. Vì sao phải xét quyền `create jobs`, `patch deployments` và `create cronjobs` khi review đường truy cập gián tiếp tới Secret?
13. Có thể bảo đảm Secret không bị truy cập chỉ bằng mã hóa Secret khi lưu trên etcd không?
14. Nếu đã phát hiện một Pod không được ủy quyền mount credential, vì sao xóa Pod chưa phải là bước khắc phục đủ?

**Gợi ý đáp án:** (1) API cho phép tạo Pod chứa Secret ref; kubelet cấp dữ liệu khi Pod chạy. (2) Kubelet dùng danh tính/quyền node phù hợp. (3) Env đưa chuỗi vào process khi khởi chạy; volume cấp file. (4) Read-only chỉ ngăn ghi. (5) Không theo tham chiếu Secret chuẩn: Secret cần cùng namespace. (6) Pod có thể chạy với identity của SA và nhận token theo cấu hình, từ đó dùng quyền API của SA. (7) Không, nó chỉ ảnh hưởng tự động mount token. (8) Process vẫn có thể đọc/use Secret mà không cần exec/log của người tạo. (9) Không, RBAC không tự duyệt từng Pod secret ref. (10) `envFrom`, volumes, projected volumes, initContainers và các nguồn/Pod templates khác. (11) Không, cần admission Secret reference. (12) Các controller cũng tạo Pod từ template. (13) Không, kubelet vẫn cần cấp plaintext Secret cho Pod hợp lệ. (14) Credential có thể đã thoát ra; cần điều tra, revoke/rotate và khắc phục chính sách.

**Ghi nhớ:** **`get secrets=no` không đồng nghĩa “không dùng được Secret” nếu người dùng có thể tạo Pod tùy ý trong cùng namespace.** Bảo vệ Secret yêu cầu kiểm soát **ai tạo workload → Pod được tham chiếu Secret và ServiceAccount nào → kubelet cấp dữ liệu cho tiến trình → dữ liệu đi đâu và được giám sát thế nào**. Khi cấp quyền tạo Pod, hãy đánh giá nó như một quyền có ảnh hưởng mạnh đến dữ liệu và danh tính workload, không chỉ là quyền quản lý tài nguyên thông thường.
