# Thiết lập command, args, biến môi trường và working directory

Một container image chứa chương trình và các thiết lập khởi chạy mặc định. Nhưng cùng một image có thể cần tham số, cấu hình và thư mục làm việc khác nhau giữa môi trường development, staging và production. Kubernetes cho phép định nghĩa **`command`**, **`args`**, **`env`/`envFrom`** và **`workingDir`** trong Pod spec, từ đó chạy workload theo **trạng thái mong muốn** mà không cần build lại image chỉ để đổi tham số.

Bài thuộc chương **Pod và container** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, trong lộ trình học điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Hiểu chính xác các field này là điều kiện để triển khai, cập nhật, giám sát và xử lý sự cố workload an toàn.

**Mục tiêu học tập:**

- Phân biệt `command`/`args` với `ENTRYPOINT`/`CMD` của Docker image.
- Chọn cách chạy trực tiếp executable hay thông qua shell; truyền đúng tham số và mở rộng biến.
- Cấu hình biến môi trường từ giá trị trực tiếp, ConfigMap, Secret và Downward API.
- Điều chỉnh `workingDir` và giải thích tác động đối với đường dẫn tương đối.
- Thực hành manifest hoàn chỉnh, quan sát kết quả và sửa lỗi thường gặp.
- Hiểu cách thay đổi Pod template của Deployment để cập nhật cấu hình có kiểm soát.

## 1. Các field nằm ở đâu trong Pod spec?

Một Pod có thể chứa nhiều container. Mỗi container có `command`, `args`, `env` và `workingDir` riêng; chúng không tự được chia sẻ với container khác trong Pod.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-example
spec:
  containers:
    - name: worker
      image: registry.example.com/training/worker:1.0.0
      command: ["/app/worker"]
      args: ["--queue", "reports"]
      workingDir: /app
      env:
        - name: WORKER_CONCURRENCY
          value: "4"
```

Image/đường dẫn ở ví dụ trên là **giả định**, chỉ để giải thích schema.

| Field | Chức năng | Đường dẫn trong Pod |
| --- | --- | --- |
| `image` | Chỉ định image chứa filesystem và chương trình | `spec.containers[].image` |
| `command` | Chỉ định lệnh/entrypoint khởi chạy | `spec.containers[].command` |
| `args` | Truyền đối số cho lệnh | `spec.containers[].args` |
| `env` | Cung cấp biến riêng lẻ | `spec.containers[].env` |
| `envFrom` | Nạp nhiều biến từ ConfigMap/Secret | `spec.containers[].envFrom` |
| `workingDir` | Thư mục làm việc ban đầu | `spec.containers[].workingDir` |

Đối với Deployment, các field tương ứng nằm trong **`Deployment.spec.template.spec.containers[]`**, vì controller tạo Pod từ **Pod template**. Đặt chúng trực tiếp dưới `Deployment.spec` hoặc `Pod.metadata` là sai schema.

```mermaid
flowchart TD
    D["Deployment.spec.template"] --> P["Pod.spec"]
    P --> C["containers[0]: image, command, args, workingDir, env, envFrom"]
    P --> I["initContainers[]: cấu hình riêng nếu có"]
    C --> K["Kubelet + container runtime"]
    K --> R["Tiến trình chạy trong container"]
```

## 2. `command`/`args` và Docker `ENTRYPOINT`/`CMD`

Giả sử image được tạo từ Dockerfile:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY worker /app/worker
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "default"]
```

Khi **không** khai báo `command`/`args` trong Kubernetes, container runtime dùng cấu hình khởi chạy mặc định từ image. Khi muốn điều chỉnh từ Pod spec:

| Kubernetes | Tương ứng trong image | Mục đích |
| --- | --- | --- |
| `command` | `ENTRYPOINT` | Ghi đè lệnh khởi chạy |
| `args` | `CMD` | Ghi đè đối số |
| Không khai báo cả hai | Mặc định của image | Giữ cách khởi chạy do tác giả image xác định |

Ví dụ:

```yaml
containers:
  - name: worker
    image: registry.example.com/training/worker:1.0.0
    command: ["/app/worker"]
    args: ["--mode", "batch", "--log-level", "info"]
```

Ý nghĩa tương đương:

```text
/app/worker --mode batch --log-level info
```

Nếu chỉ đặt `args`, entrypoint mặc định của image thường được giữ lại; khi chỉ đặt `command`, cần xét các đối số mặc định còn lại của image/runtime. Trong workload quan trọng, hãy **khai báo cả hai khi muốn kiểm soát chắc chắn** để tránh phụ thuộc vào mặc định có thể thay đổi sau khi cập nhật image.

### 2.1. Kubernetes không tự chạy một shell

`command` và `args` là **mảng chuỗi**, mỗi phần tử có ý nghĩa riêng. Cách viết đúng:

```yaml
command: ["/bin/echo"]
args: ["Hello", "Kubernetes"]
```

Cách viết dễ lỗi:

```yaml
command: ["/bin/echo Hello Kubernetes"]
```

Ở ví dụ lỗi, runtime có thể cố tìm executable có tên nguyên chuỗi `/bin/echo Hello Kubernetes`; Kubernetes **không tự tách câu lệnh theo khoảng trắng**. Toán tử `&&`, `|`, redirect `>` và cú pháp `$VAR` cũng không tự được diễn giải nếu không có shell.

### 2.2. Khi cần shell, hãy gọi rõ ràng

```yaml
containers:
  - name: worker
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args:
      - |
        echo "Preparing..."
        pwd
        exec sleep 3600
```

`/bin/sh -c` nhận **một chuỗi script** để shell xử lý. `exec sleep 3600` thay shell bằng tiến trình `sleep`, giúp tiến trình chính nhận tín hiệu dừng trực tiếp. Ví dụ này chỉ dùng để quan sát; sau khoảng một giờ `sleep` kết thúc, container có thể restart theo chính sách Pod.

Không phải image nào cũng có `/bin/sh`. Image distroless hoặc tối giản thường không có shell; khi đó chạy executable trực tiếp. Shell cũng làm tăng rủi ro quoting sai, exit code không được xử lý và tín hiệu không được chuyển tiếp nếu script giữ nhiều tiến trình con.

## 3. `env`: cung cấp các biến môi trường

Các cặp `name`/`value` giúp ứng dụng nhận cấu hình:

```yaml
env:
  - name: APP_MODE
    value: "staging"
  - name: LOG_LEVEL
    value: "info"
  - name: MAX_WORKERS
    value: "4"
  - name: FEATURE_ENABLED
    value: "false"
```

`env.value` là **chuỗi** trong schema Kubernetes. Giá trị trông như số hoặc boolean nên đặt trong dấu nháy: `"4"`, `"false"`. Viết `value: 4` có thể làm YAML diễn giải thành số và server từ chối vì kiểu không phù hợp.

Kubernetes chỉ **cung cấp** biến cho tiến trình; ứng dụng phải có mã đọc chúng thì cấu hình mới phát huy tác dụng.

### 3.1. Thay thế biến theo cú pháp Kubernetes

Trong `env.value`, `command` và `args`, Kubernetes hỗ trợ tham chiếu biến bằng cú pháp **`$(VAR_NAME)`**:

```yaml
env:
  - name: APP_NAME
    value: "report-worker"
  - name: APP_MODE
    value: "staging"
  - name: APP_LABEL
    value: "$(APP_NAME)-$(APP_MODE)"
command: ["/app/worker"]
args: ["--label=$(APP_LABEL)"]
```

Khi các biến được giải quyết thành công, ứng dụng có thể nhận `--label=report-worker-staging`. **Thứ tự khai báo biến nguồn rất quan trọng** nếu một biến phụ thuộc vào biến được khai báo trước đó. Tham chiếu không giải quyết được có thể được giữ nguyên dạng `$(MISSING)` thay vì tự biến thành chuỗi rỗng.

Cần phân biệt:

- `$(APP_NAME)` là cú pháp mở rộng được Kubernetes hỗ trợ trong các field liên quan, không cần shell.
- `$APP_NAME` là cú pháp quen thuộc của shell, chỉ được shell hoặc chương trình tự xử lý khi có shell.
- `$$(APP_NAME)` cho phép thoát cú pháp mở rộng để giữ nguyên chuỗi `$(APP_NAME)` khi cần.

Đừng trộn lẫn cú pháp mở rộng của Kubernetes với các bước render manifest bằng Helm, CI/CD hoặc script shell. Hãy kiểm tra **manifest cuối cùng** thực sự gửi lên API server.

## 4. `valueFrom` và `envFrom` với ConfigMap/Secret

Không nên nhúng mọi cấu hình vào Pod template. **ConfigMap** dành cho dữ liệu cấu hình không nhạy cảm; **Secret** dành cho dữ liệu cần kiểm soát truy cập như token, password và key.

| Nhu cầu | Field sử dụng | Ví dụ |
| --- | --- | --- |
| Khai báo giá trị cố định | `env[].value` | `LOG_LEVEL=info` |
| Đọc một key từ ConfigMap | `env[].valueFrom.configMapKeyRef` | `LOG_LEVEL` |
| Đọc một key từ Secret | `env[].valueFrom.secretKeyRef` | `API_TOKEN` |
| Đọc nhiều key từ ConfigMap | `envFrom[].configMapRef` | `APP_MODE`, `LOG_LEVEL` |
| Đọc nhiều key từ Secret | `envFrom[].secretRef` | Nhiều credential cùng nguồn |

### 4.1. Lấy từng key qua `valueFrom`

Ví dụ ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
data:
  LOG_LEVEL: "info"
  APP_MODE: "training"
```

Trong container:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: LOG_LEVEL
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: app-credentials
        key: API_TOKEN
```

`app-credentials` phải là một Secret thực sự tồn tại và chứa key `API_TOKEN`; ví dụ trên chỉ diễn tả cách tham chiếu, **không tạo Secret**. ConfigMap/Secret dùng để tạo biến môi trường phải thuộc **cùng namespace với Pod**. Nếu nguồn/key bắt buộc bị thiếu, container có thể dừng ở `CreateContainerConfigError`; xem Pod Events để biết nguyên nhân.

### 4.2. Nạp nhiều key bằng `envFrom`

```yaml
envFrom:
  - configMapRef:
      name: app-settings
  - secretRef:
      name: app-credentials
```

Muốn tránh trùng tên, có thể đặt tiền tố:

```yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-settings
```

Khi đó `LOG_LEVEL` trở thành `CFG_LOG_LEVEL`. Các key không đáp ứng quy tắc tên biến môi trường được cluster hỗ trợ có thể bị bỏ qua và tạo Events để cảnh báo.

**Quy tắc ưu tiên:** Nếu nhiều `envFrom` cung cấp cùng tên, nguồn xuất hiện sau thường được ưu tiên; biến khai báo tường minh trong `env` ghi đè biến cùng tên đến từ `envFrom`. Nên tránh trùng tên không chủ đích, đặc biệt đối với credential.

### 4.3. Secret không tự an toàn chỉ vì nằm trong API

`Secret` dùng biểu diễn base64 khi truyền dưới field `data`, nhưng **base64 không phải mã hóa bảo mật**. Bảo vệ Secret cần chính sách RBAC, mã hóa dữ liệu khi lưu trong etcd (nếu được cấu hình), quản lý khóa và kiểm soát hệ thống log/backup. Không in biến chứa credential vào log, không commit token thật vào Git và không chia sẻ toàn bộ kết quả `printenv` của container.

### 4.4. Đổi ConfigMap/Secret có cập nhật env tức thì?

**Không.** Các biến từ `env`/`envFrom` được thiết lập khi container được khởi chạy. Sửa ConfigMap hoặc Secret sau đó **không tự đổi** environment của tiến trình đang chạy. Cần tạo Pod mới hoặc rollout workload để container mới nhận giá trị cập nhật.

Một ConfigMap/Secret được mount qua volume có cơ chế cập nhật nội dung riêng trong một số tình huống; không đánh đồng hành vi mount với **environment variables**. Nếu ứng dụng yêu cầu reload trực tiếp, cần thiết kế cơ chế đọc cấu hình và reload phù hợp.

## 5. Downward API và thông tin tài nguyên của container

Đôi khi ứng dụng cần biết tên Pod, namespace, node hoặc IP để gắn nhãn log và metric. **Downward API** cho phép đưa một số trường vào biến môi trường mà không cần chương trình gọi Kubernetes API:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
```

Không phải mọi field của Pod đều hỗ trợ `fieldRef`; tra schema/tài liệu Downward API nếu cần trường khác. Đối với Service discovery, nên dùng Service/DNS thay vì gắn cứng Pod IP.

`resourceFieldRef` giúp đọc **requests/limits khai báo** của container:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
  limits:
    cpu: "1"
    memory: "256Mi"
env:
  - name: CPU_REQUEST_MILLICORES
    valueFrom:
      resourceFieldRef:
        resource: requests.cpu
        divisor: 1m
  - name: MEMORY_LIMIT_MIB
    valueFrom:
      resourceFieldRef:
        resource: limits.memory
        divisor: 1Mi
```

Với cấu hình trên, kỳ vọng `CPU_REQUEST_MILLICORES=250` và `MEMORY_LIMIT_MIB=256`. Đây là con số từ spec, **không phản ánh mức CPU/RAM thực tế đang sử dụng**. Muốn đo mức dùng, cần metric lịch sử hoặc `kubectl top` khi cluster có nguồn metric phù hợp.

## 6. `workingDir` và đường dẫn tương đối

`workingDir` là **thư mục làm việc ban đầu** của tiến trình. Nó có thể ghi đè `WORKDIR` trong Docker image:

```yaml
containers:
  - name: worker
    image: busybox:1.36
    workingDir: /tmp
    command: ["/bin/sh", "-c"]
    args: ["pwd; exec sleep 3600"]
```

Trong môi trường ví dụ, `pwd` sẽ in `/tmp`. Nếu ứng dụng thực hiện `open("./config.json")`, file được tìm tương đối với thư mục hiện hành, ví dụ `/app/config.json` khi `workingDir: /app`. Đường dẫn **tuyệt đối** như `/etc/app/config.yaml` không chịu ảnh hưởng của working directory.

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| `workingDir` khác `WORKDIR` trong image | File có đường dẫn tương đối không được tìm thấy | Căn chỉnh image/manifest hoặc dùng đường dẫn tuyệt đối |
| Thư mục không tồn tại/không truy cập được theo runtime và user | Lỗi tạo hoặc khởi chạy container | Đảm bảo đường dẫn và quyền phù hợp trong image/volume |
| Chương trình ghi dữ liệu vào working directory | Dữ liệu nằm trong writable layer tạm của container | Dùng volume/PVC nếu cần lưu trữ bền vững |
| Volume được mount ở đường dẫn khác | Chương trình đọc nhầm cấu hình | Kiểm tra `volumeMounts`, `pwd` và đường dẫn app |

**`workingDir` không phải một PersistentVolume.** Đường dẫn này chỉ đặt vị trí làm việc, không bảo đảm dữ liệu sống sót khi container/Pod được thay thế.

## 7. Thực hành một Pod có đủ command, args, env và workingDir

Ví dụ dưới đây dùng `busybox:1.36` để dễ quan sát, ConfigMap chứa cấu hình không nhạy cảm và Secret với **giá trị giả hoàn toàn** cho mục đích học tập. Bạn cần cluster thực hành có `kubectl`, quyền tạo namespace/Pod/ConfigMap/Secret và worker node có khả năng tải image.

### 7.1. Chuẩn bị namespace riêng

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace pod-config-lab
kubectl auth can-i create pods -n pod-config-lab
kubectl auth can-i create configmaps -n pod-config-lab
kubectl auth can-i create secrets -n pod-config-lab
```

Nếu namespace đã tồn tại, xác minh chủ sở hữu và sử dụng một tên thực hành khác khi cần. Không triển khai mẫu vào môi trường production hay namespace dùng chung khi chưa có quyền.

### 7.2. Manifest `pod-config-lab.yaml`

Tạo file dưới đây. `demo-not-a-real-token` **không phải credential thật**; không thay bằng token thực rồi đưa YAML vào repository.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
---
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials
type: Opaque
stringData:
  API_TOKEN: "demo-not-a-real-token"
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-options-demo
  labels:
    app: pod-options-demo
spec:
  containers:
    - name: worker
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      workingDir: /tmp
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'Application: %s\n' "$APP_NAME"
          printf 'Label: %s\n' "$APP_LABEL"
          printf 'Mode: %s\n' "$APP_MODE"
          printf 'Log level: %s\n' "$LOG_LEVEL"
          printf 'Pod: %s\n' "$POD_NAME"
          printf 'Working directory: '
          pwd
          exec sleep 3600
      envFrom:
        - configMapRef:
            name: demo-settings
      env:
        - name: APP_NAME
          value: "demo-worker"
        - name: APP_LABEL
          value: "$(APP_NAME)-$(APP_MODE)"
        - name: LOG_LEVEL
          valueFrom:
            configMapKeyRef:
              name: demo-settings
              key: LOG_LEVEL
        - name: API_TOKEN
          valueFrom:
            secretKeyRef:
              name: demo-credentials
              key: API_TOKEN
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      resources:
        requests:
          cpu: "100m"
          memory: "32Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
```

Manifest kết hợp những khái niệm:

1. `command: ["/bin/sh", "-c"]` chọn shell, `args` chứa script in biến không nhạy cảm.
2. `workingDir: /tmp` làm cho `pwd` hiển thị thư mục làm việc đã cấu hình.
3. `envFrom` nạp `APP_MODE`/`LOG_LEVEL` từ ConfigMap; `env` đặt thêm `APP_NAME` và một số biến từ `valueFrom`.
4. `APP_LABEL` tham chiếu các biến đã định nghĩa bằng `$(APP_NAME)-$(APP_MODE)`.
5. `API_TOKEN` được đọc từ Secret nhưng **không in ra log**; `POD_NAME` dùng Downward API.
6. `exec sleep 3600` giữ container hoạt động để kiểm tra. Sau thời gian này container có thể khởi động lại theo restart policy mặc định `Always`.

Trong môi trường thật, nên cấp Secret qua giải pháp quản lý credential được phê duyệt; `stringData` chỉ giúp truyền chuỗi, **không làm file manifest chứa dữ liệu nhạy cảm trở nên an toàn**.

### 7.3. Áp dụng, quan sát và kiểm chứng

```bash
# Kiểm tra schema/admission trên API server, không lưu tài nguyên
kubectl -n pod-config-lab apply --dry-run=server -f pod-config-lab.yaml

# Tạo ConfigMap, Secret và Pod theo manifest
kubectl -n pod-config-lab apply -f pod-config-lab.yaml

# Xem Pod và Events nếu đang khởi tạo
kubectl -n pod-config-lab get pod pod-options-demo -o wide
kubectl -n pod-config-lab describe pod pod-options-demo
kubectl -n pod-config-lab get events \
  --sort-by=.metadata.creationTimestamp

# Đọc log chứa thông tin không nhạy cảm
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker
```

Kỳ vọng khi Pod khởi chạy thành công:

```text
Application: demo-worker
Label: demo-worker-training
Mode: training
Log level: info
Pod: pod-options-demo
Working directory: /tmp
```

Đây là **đầu ra kỳ vọng**, không phải kết quả đã thực thi trên cluster. Một Pod ở `Pending` do thiếu node hoặc `ImagePullBackOff` do registry sẽ chưa có log ứng dụng; hãy xem Events trước.

### 7.4. Xem spec và kiểm tra trong container

```bash
kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].command}{"\n"}{.spec.containers[0].args}{"\n"}'

kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].workingDir}{"\n"}'

# Chỉ in các biến KHÔNG nhạy cảm
kubectl -n pod-config-lab exec pod-options-demo -c worker -- \
  sh -c 'pwd; printf "APP_MODE=%s\n" "$APP_MODE"; printf "POD_NAME=%s\n" "$POD_NAME"'
```

`kubectl exec` yêu cầu container đang chạy và người dùng có quyền `pods/exec`. Không chạy `printenv` không lọc, `env` không lọc hoặc `echo "$API_TOKEN"` trong môi trường chia sẻ vì chúng có thể tiết lộ credential.

### 7.5. Kiểm tra hành vi khi ConfigMap thay đổi

Chỉ trong namespace bài tập, cập nhật một giá trị không nhạy cảm:

```bash
kubectl -n pod-config-lab patch configmap demo-settings \
  --type=merge -p '{"data":{"LOG_LEVEL":"debug"}}'

# Container hiện tại vẫn thường đọc giá trị đã nhận khi khởi chạy
kubectl -n pod-config-lab exec pod-options-demo -c worker -- \
  sh -c 'printf "LOG_LEVEL=%s\n" "$LOG_LEVEL"'
```

Giá trị `LOG_LEVEL` trong container **vẫn là `info`** đến khi có container mới được tạo. Đây là hành vi mong đợi đối với biến môi trường, không phải lỗi cập nhật ConfigMap. Hãy tạo lại Pod trong lab hoặc rollout Pod template nếu workload được Deployment quản lý.

### 7.6. Dọn dẹp

```bash
kubectl -n pod-config-lab delete -f pod-config-lab.yaml
```

Chỉ xóa namespace nếu **bạn tạo riêng namespace đó** và đã xác minh không có tài nguyên/dữ liệu của người khác:

```bash
kubectl delete namespace pod-config-lab
```

## 8. Thay đổi command/env trên Deployment

Phần lớn field như `command`, `args`, `env` và `workingDir` **không thể cập nhật trực tiếp trên một Pod đã tồn tại**. Với Deployment, bạn sửa **`spec.template`**, để Deployment controller tạo Pod mới qua rolling update.

Ví dụ minh họa một Deployment riêng (image và executable giả định):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.com/team/report-worker:1.0.0
          workingDir: /app
          command: ["/app/report-worker"]
          args: ["--queue", "daily"]
          env:
            - name: LOG_LEVEL
              value: "info"
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
```

Sau khi cập nhật Pod template và apply, controller tạo rollout. Với một Deployment thực sự đã tồn tại, có thể theo dõi:

```bash
# Thay giá trị NAMESPACE_THUC bằng namespace đang sở hữu workload
kubectl -n NAMESPACE_THUC rollout status deployment/report-worker
kubectl -n NAMESPACE_THUC rollout history deployment/report-worker
kubectl -n NAMESPACE_THUC get pods -l app=report-worker
```

Sửa ConfigMap/Secret **đơn lẻ không tự kích hoạt rollout** của Deployment khi nó chỉ được dùng để cấp biến môi trường. Nếu cần container mới nhận giá trị, có thể áp dụng một thay đổi Pod template có kiểm soát hoặc `kubectl rollout restart deployment/report-worker` theo quy trình, sau khi xem readiness, số replica và tình trạng xử lý request/job.

Rollback revision của Deployment không tự hoàn tác dữ liệu ngoài container. Trong production, cân nhắc khả năng graceful shutdown, retry/idempotency và chiến lược rolling update.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và xử lý |
| --- | --- | --- |
| `exec: ... executable file not found` | `command` sai tên/đường dẫn hoặc nhét cả câu lệnh vào một chuỗi | `kubectl describe pod`, xem command/args và image thực tế |
| `/bin/sh: not found` | Image tối giản không có shell | Chạy executable trực tiếp hoặc chọn image phù hợp |
| `CrashLoopBackOff` | Process thoát liên tục vì args, config, lỗi chương trình hoặc probe | `kubectl logs --previous`, exit code, Events |
| `CreateContainerConfigError` | Thiếu Secret/ConfigMap/key bắt buộc | Kiểm tra `kubectl describe pod`, tên key và namespace |
| Kubernetes từ chối `env.value` | YAML number/boolean thay vì string | Đặt `value: "4"`, `value: "true"` |
| `$(MISSING)` còn nguyên | Biến không tồn tại hoặc chưa được giải quyết | Kiểm tra tên, thứ tự và cách khai báo `env` |
| Đổi ConfigMap nhưng env trong Pod không thay | Biến được chốt khi container tạo | Tạo lại Pod/rollout Deployment |
| File cấu hình không tìm thấy | `workingDir` và đường dẫn tương đối lệch, mount sai | Xem `pwd`, volumeMounts, quyền và đường dẫn thực |
| `Pending` kèm `FailedScheduling` | Không đủ tài nguyên, taint/affinity, quota | Xem Events, requests và node |
| `ImagePullBackOff` | Image/registry/auth/TLS/network lỗi | Xem Events, image reference, imagePullSecrets |
| Pod `Running` nhưng Service không có backend Ready | App sai port, readiness probe lỗi hoặc selector không khớp | Xem Pod condition, probe, labels, EndpointSlice |

### 9.1. Lệnh gỡ lỗi theo từng chặng

```bash
kubectl -n pod-config-lab get pod pod-options-demo -o wide
kubectl -n pod-config-lab describe pod pod-options-demo
kubectl -n pod-config-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker

# Có ích nếu container đã từng chạy và restart
kubectl -n pod-config-lab logs pod/pod-options-demo -c worker --previous

# Xem command, args và workingDir đã khai báo
kubectl -n pod-config-lab get pod pod-options-demo \
  -o jsonpath='{.spec.containers[0].command}{"\n"}{.spec.containers[0].args}{"\n"}{.spec.containers[0].workingDir}{"\n"}'
```

`--previous` chỉ trả log nếu còn dữ liệu của lần chạy trước. `kubectl exec` không thể truy cập một container chưa chạy hoặc đã dừng hẳn; Events và logs là điểm bắt đầu tốt hơn.

### 9.2. Ba tình huống phân tích

**Ca A — Cả chuỗi lệnh nằm trong `command`.** `command: ["python app.py --port 8080"]` có thể khiến runtime tìm executable có tên chứa dấu cách. Sửa thành `command: ["python"]`, `args: ["app.py", "--port", "8080"]` và bảo đảm image có Python cùng file `app.py` ở đúng đường dẫn.

**Ca B — Biến ConfigMap không cập nhật.** `LOG_LEVEL` vẫn là `info` dù ConfigMap đã có `debug`. Với env, thay đổi chỉ có hiệu lực cho container mới; cần rollout/tạo lại Pod, rồi kiểm tra ứng dụng thực sự đọc `LOG_LEVEL`.

**Ca C — Lệnh chạy đúng nhưng file biến mất.** Image được build để chạy ở `/app` và mở `./config.json`, nhưng Pod đặt `workingDir: /tmp`. File tương đối nay được tìm ở `/tmp/config.json`. Cần dùng đường dẫn tuyệt đối, thay workingDir hoặc chỉnh mount/permission phù hợp.

## 10. Nguyên tắc vận hành an toàn

1. **Tách image và cấu hình:** build một image có thể kiểm chứng, dùng manifest được review để thay tham số theo môi trường.
2. **Lệnh khởi chạy rõ ràng:** ưu tiên executable trực tiếp; nếu dùng shell phải hiểu quoting, exit code, PID 1 và chuyển tiếp tín hiệu.
3. **Bảo vệ Secret:** không lưu token thật trong Git, command/args hoặc log. Giới hạn RBAC đọc Secret, quyền `pods/exec`, và thiết lập cơ chế mã hóa khi lưu theo chính sách cụm.
4. **Đảm bảo namespace đúng:** ConfigMap/Secret được tham chiếu từ env cần tồn tại trong namespace Pod; kiểm tra quyền và cách cấp phát credential.
5. **Ghim image phù hợp:** chú ý thay đổi ENTRYPOINT/CMD, shell và WORKDIR giữa các phiên bản; cân nhắc pin digest.
6. **Dry-run trước khi apply:** `kubectl apply --dry-run=server` giúp xác minh schema/admission nhưng không chứng minh chương trình thực sự khởi chạy.
7. **Đọc status và logs:** phân biệt lỗi admission, scheduling, image pull, container config, runtime và readiness; đừng chỉ nhìn thông báo `apply` thành công.
8. **Rollout qua controller:** dùng Deployment hoặc Job/CronJob phù hợp; đánh giá ảnh hưởng đến request, queue và dữ liệu khi thay tiến trình đang chạy.

## 11. Câu hỏi tự kiểm tra

1. `command` và `args` tương ứng với hai lệnh Dockerfile nào? Nếu không khai báo chúng trong Pod spec, ai quyết định cách khởi chạy?
2. Vì sao `command: ["/bin/sh -c echo hello"]` thường sai? Viết lại đúng theo dạng mảng.
3. So sánh `$(APP_MODE)` trong manifest và `$APP_MODE` trong shell script. Cần làm gì để giữ nguyên chuỗi `$(APP_MODE)` khi Kubernetes hỗ trợ expansion?
4. Vì sao `env.value: 10` có thể bị API từ chối? Hãy viết một giá trị string an toàn.
5. So sánh `envFrom.configMapRef` với `env.valueFrom.configMapKeyRef`; trường hợp nào phù hợp khi chỉ cần một khóa?
6. Pod ở `team-a` có lấy `API_TOKEN` bằng `secretKeyRef` từ Secret chỉ tồn tại ở `team-b` được không?
7. Vì sao sửa ConfigMap không khiến `LOG_LEVEL` của một container đang chạy thay đổi tức thì?
8. `workingDir` có bảo đảm dữ liệu ghi vào đó bền vững không?
9. Pod hiển thị `CreateContainerConfigError`: những lệnh quan sát nào nên chạy trước? Nếu container restart, xem log lần trước bằng gì?
10. Khi sửa `Deployment.spec.template.spec.containers[0].args`, điều gì xảy ra? Sửa riêng ConfigMap có tự rollout không?

**Gợi ý:** (1) `ENTRYPOINT`/`CMD`; runtime dùng mặc định từ image khi không override. (2) Kubernetes không tách câu lệnh; dùng `command: ["/bin/sh", "-c"]` và `args: ["echo hello"]`. (3) `$(...)` do Kubernetes mở rộng; `$VAR` do shell xử lý; `$$(...)` để escape. (4) `env.value` là chuỗi, dùng `value: "10"`. (5) `configMapKeyRef` khi chỉ lấy một key; `envFrom` cho nhiều key. (6) Không bằng tham chiếu env Secret thông thường; Secret cần cùng namespace với Pod. (7) Environment được chốt lúc container tạo, cần tạo mới/rollout. (8) Không; cần volume/PVC và chiến lược lưu trữ phù hợp. (9) `kubectl describe pod`, Events; dùng `kubectl logs --previous` nếu có lần chạy trước. (10) Pod template mới kích hoạt rollout, còn sửa ConfigMap riêng không tự rollout.

**Ghi nhớ:** **`command` chọn tiến trình, `args` truyền tham số, `env`/`envFrom` cung cấp cấu hình và `workingDir` xác định thư mục làm việc ban đầu**. Những field này được khai báo trên từng container. Khi sự cố xảy ra, lần lượt kiểm tra **manifest → API/admission → scheduling/image pull → container runtime → process/env → readiness và logs** để tìm đúng nguyên nhân.
