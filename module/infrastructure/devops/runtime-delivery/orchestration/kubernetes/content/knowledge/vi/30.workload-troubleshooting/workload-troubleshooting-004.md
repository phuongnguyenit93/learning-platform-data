# CreateContainerConfigError do thiếu ConfigMap, Secret hoặc cấu hình sai

> **Chương:** Chẩn đoán workload
>
> **Bối cảnh:** Vận hành ứng dụng trên Kubernetes theo trạng thái mong muốn. Khi Deployment không tạo được container do tham chiếu ConfigMap/Secret sai, người vận hành cần đọc đúng trạng thái của Pod, xác định tài nguyên hoặc khóa bị thiếu, sửa cấu hình tại nguồn và kiểm chứng rollout an toàn.

## 1. Hiểu đúng lỗi CreateContainerConfigError

`CreateContainerConfigError` là một **lý do chờ (waiting reason)** trong trạng thái của container trên Kubernetes. Lý do này thường xuất hiện khi **kubelet không thể tạo cấu hình cần thiết để khởi tạo container**, chẳng hạn vì biến môi trường tham chiếu đến một ConfigMap, Secret hoặc một khóa không tồn tại.

Ví dụ, Deployment khai báo:

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-credentials
        key: token
~~~

Khi Pod được đưa lên node nhưng ConfigMap `checkout-settings` hoặc Secret `checkout-credentials` chưa tồn tại trong **cùng namespace của Pod**, kubelet không lấy được giá trị bắt buộc. Container vẫn chưa được tạo thành công; vì thế thường chưa có log từ ứng dụng.

Một Pod có thể hiện `STATUS=CreateContainerConfigError` trong `kubectl get pods`, nhưng lưu ý cột `STATUS` là cách `kubectl` trình bày tình trạng nổi bật, không phải tên của `Pod.phase`. Trong nhiều trường hợp, `Pod.phase` vẫn là `Pending`, còn chi tiết có ở `status.containerStatuses[].state.waiting.reason` hoặc `status.initContainerStatuses[].state.waiting.reason`.

### 1.1. Vị trí lỗi trong vòng đời workload

~~~mermaid
flowchart TD
    A["Deployment tạo ReplicaSet và Pod"] --> B["Scheduler chọn node"]
    B --> C["Kubelet chuẩn bị container"]
    C --> D{"Tham chiếu cấu hình<br/>có lấy được không?"}
    D -- "Không" --> E["Waiting:<br/>CreateContainerConfigError"]
    E --> F["Events báo thiếu tên/khóa<br/>ConfigMap hoặc Secret"]
    F --> G["Sửa tài nguyên hoặc<br/>Pod template tại nguồn"]
    G --> C
    D -- "Có" --> H["Tạo và chạy container"]
    H --> I{"Ứng dụng khởi động ổn?"}
    I -- "Không" --> J["Có thể CrashLoopBackOff<br/>hoặc trạng thái khác"]
    I -- "Có" --> K["Kiểm tra readiness<br/>và rollout"]
~~~

**Điểm mấu chốt:** Kubernetes vẫn đang cố gắng đưa workload về trạng thái mong muốn. Thông báo này không có nghĩa phải xóa Pod ngay. Khi cấu hình phụ thuộc xuất hiện hoặc được sửa, kubelet thường sẽ thử khởi tạo container lại.

### 1.2. Phân biệt với các trạng thái dễ nhầm

| Dấu hiệu | Giai đoạn có vấn đề | Nơi kiểm tra trước |
|---|---|---|
| `CreateContainerConfigError` | Kubelet chưa tạo được cấu hình khởi chạy container; thường liên quan `env`, `envFrom` và tham chiếu ConfigMap/Secret bắt buộc | `kubectl describe pod`, `Events`, `waiting.message`, manifest |
| `ContainerCreating` kèm `FailedMount` | Chưa gắn được volume từ ConfigMap/Secret/PVC hoặc nguồn khác | Pod Events, phần `Volumes`, tài nguyên được mount |
| `ErrImagePull` / `ImagePullBackOff` | Không kéo được image | Image name/tag, registry, imagePullSecrets, network |
| `CrashLoopBackOff` | Container đã từng chạy rồi thoát và bị restart liên tục | `kubectl logs --previous`, exit code, probes, cấu hình ứng dụng |
| `RunContainerError` / `CreateContainerError` | Runtime gặp lỗi khi tạo/chạy container, có thể liên quan cấu hình runtime hoặc môi trường node | Pod Events và kubelet/container runtime |
| `Pending` do `FailedScheduling` | Scheduler chưa đặt được Pod lên node phù hợp | CPU/RAM, taint/toleration, affinity, volume binding |
| `Running` nhưng không `Ready` | Container đã chạy nhưng readiness chưa đạt | Readiness probe, logs và dependency |

Đặc biệt, **ConfigMap/Secret gắn qua volume** khi bị thiếu thường tạo sự kiện `FailedMount` và container vẫn hiện `ContainerCreating`, thay vì chắc chắn hiện `CreateContainerConfigError`. Hãy ưu tiên **Events và thông báo thực tế** hơn việc đoán lỗi từ một nhãn trạng thái.

## 2. Quy trình chẩn đoán nhanh, ít gây tác động

Giả sử Deployment `checkout-api` chạy trong namespace `orders` và một Pod đang báo lỗi. Thay namespace, tên Deployment và tên Pod bằng giá trị thật trước khi thực hiện.

### Bước 1 — Xem Pod nào bị ảnh hưởng

~~~bash
kubectl -n orders get deployments
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pods -l app=checkout-api --show-labels
~~~

Ví dụ đầu ra rút gọn:

~~~text
NAME                            READY   STATUS                       RESTARTS   AGE
checkout-api-785b8d6f8b-x2p9m  0/1     CreateContainerConfigError   0          3m
checkout-api-785b8d6f8b-v8q6j  0/1     CreateContainerConfigError   0          3m
~~~

`RESTARTS=0` cùng `CreateContainerConfigError` gợi ý container chưa từng chạy. Tuy nhiên, restart count không tự chứng minh nguyên nhân; dùng trạng thái container và Events để xác nhận. Nếu chỉ một Pod lỗi, so sánh Pod template, namespace, node và mốc tạo; nếu toàn bộ replica lỗi ngay sau rollout, tìm thay đổi chung trong cấu hình release.

### Bước 2 — Đọc thông báo từ kubelet

~~~bash
kubectl -n orders describe pod <TEN_POD>
~~~

Tập trung vào các phần:

- `Containers` và `State: Waiting`, nhất là `Reason`.
- `Environment`: những biến lấy từ `ConfigMapKeyRef` hoặc `SecretKeyRef`, và trường `Optional`.
- `Environment Variables from`: các nguồn `envFrom`.
- `Volumes` và `Mounts` nếu ứng dụng lấy cấu hình từ tệp.
- `Events` gần cuối: kubelet thường nêu tên ConfigMap, Secret hoặc khóa gây lỗi.

Ví dụ một sự kiện minh họa:

~~~text
Warning  Failed  ...  kubelet  Error: configmap "checkout-settings" not found
~~~

Hoặc:

~~~text
Warning  Failed  ...  kubelet  Error: couldn't find key payment_endpoint in ConfigMap orders/checkout-settings
~~~

Các chuỗi lỗi cụ thể thay đổi theo phiên bản Kubernetes, loại tham chiếu và đường xử lý của kubelet. Không nên phụ thuộc vào việc thông báo phải khớp từng ký tự.

### Bước 3 — Đọc đúng container hoặc init container

~~~bash
kubectl -n orders get pod <TEN_POD> -o jsonpath='{range .status.containerStatuses[*]}{.name}{": "}{.state.waiting.reason}{" / "}{.state.waiting.message}{"\n"}{end}'
~~~

Nếu Pod có init container, kiểm tra thêm:

~~~bash
kubectl -n orders get pod <TEN_POD> -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{": "}{.state.waiting.reason}{" / "}{.state.waiting.message}{"\n"}{end}'
~~~

Một Pod có thể bị kẹt ở `Init:CreateContainerConfigError` do **init container** tham chiếu sai, dù phần `containers` chính hoàn toàn đúng.

### Bước 4 — Kiểm tra Events theo thời gian

~~~bash
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

Nếu số lượng Events lớn, lọc theo tên Pod bằng tham số `--field-selector` phù hợp với Kubernetes Events đang sử dụng, hoặc xem ngay phần `Events` của `kubectl describe pod`. Events có thời hạn lưu và có thể không còn; khi thiếu Events, `waiting.message` và manifest vẫn là dữ liệu quan trọng.

**Không bắt đầu bằng `kubectl logs`:** container chưa chạy thì sẽ không có log ứng dụng để đọc. Dòng kiểu `container ... is waiting to start: CreateContainerConfigError` cho biết cần quay lại `describe pod` và manifest. `kubectl exec` cũng không dùng được khi container chưa được tạo.

## 3. Ba nhóm lỗi gốc phổ biến

### 3.1. Thiếu hẳn ConfigMap hoặc Secret

Ví dụ Pod ở namespace `orders` yêu cầu:

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-settings
  - secretRef:
      name: checkout-credentials
~~~

Các tài nguyên này phải tồn tại trong **namespace `orders`**. Một ConfigMap trùng tên ở namespace `default` hoặc `staging` không đáp ứng được tham chiếu trong Pod `orders`; `configMapRef` và `secretRef` ở Pod không cho phép tham chiếu xuyên namespace.

Kiểm tra đối tượng tồn tại:

~~~bash
kubectl -n orders get configmap checkout-settings
kubectl -n orders get secret checkout-credentials
kubectl -n orders get configmaps
kubectl -n orders get secrets
~~~

Nếu `NotFound`, hãy tìm nguồn định nghĩa đúng trong manifest/Helm/Kustomize/GitOps hoặc hệ thống quản lý secret đang được vận hành, sau đó triển khai đúng dependency vào đúng namespace. Tránh tạo một đối tượng trống chỉ để Pod hết trạng thái lỗi: ứng dụng có thể cần các khóa cụ thể để chạy an toàn.

**Lỗi thứ tự triển khai:** Deployment được apply trước, trong khi ConfigMap/Secret được tạo sau, có thể tạo trạng thái này tạm thời. Sau khi dependency hợp lệ xuất hiện, kubelet thường tự thử lại. Nếu lỗi kéo dài, kiểm tra kỹ tên, khóa, namespace và Events mới nhất.

### 3.2. Đối tượng tồn tại nhưng thiếu khóa bắt buộc

Ví dụ Pod yêu cầu:

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
  - name: PAYMENT_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-credentials
        key: token
~~~

Nhưng ConfigMap chỉ có khóa `payment_url`, hoặc Secret chỉ có khóa `api_token`. Kubelet không thể tìm được khóa đã khai báo; với `optional` mặc định là `false`, container có thể mắc `CreateContainerConfigError`.

Xem danh sách khóa trong ConfigMap:

~~~bash
kubectl -n orders describe configmap checkout-settings
kubectl -n orders get configmap checkout-settings -o yaml
~~~

Với Secret, ưu tiên xem **tên khóa và kích thước** qua:

~~~bash
kubectl -n orders describe secret checkout-credentials
~~~

Không cần giải mã hoặc in giá trị Secret để chứng minh khóa `token` tồn tại. Dữ liệu trong `Secret.data` được mã hóa base64 khi hiển thị trong manifest, **base64 không phải mã hóa bảo mật**; không dán nội dung này vào ticket, log, chat hoặc ảnh chụp màn hình.

Kiểm tra các điểm dễ sai:

- Khác chữ hoa/thường: `TOKEN` và `token` là hai khóa khác nhau.
- Nhầm `metadata.name` của đối tượng với khóa `data` bên trong.
- Đổi tên khóa trong ConfigMap/Secret nhưng chưa cập nhật Pod template.
- Tên được gắn hậu tố hash bởi Kustomize/Helm, trong khi bản manifest tiêu thụ tham chiếu tên cũ.
- Manifest chỉ định sai namespace khi apply dependency.

### 3.3. Cấu hình tham chiếu không nhất quán

Có sự khác nhau giữa các trường:

| Khai báo | Cần kiểm tra | Khi sai thường thấy |
|---|---|---|
| `env[].valueFrom.configMapKeyRef` | `name` và `key` có trong ConfigMap cùng namespace; `optional` đúng ý định | `CreateContainerConfigError` khi thiếu đối tượng/khóa bắt buộc |
| `env[].valueFrom.secretKeyRef` | `name` và `key` có trong Secret cùng namespace; không nhầm secret name với key | `CreateContainerConfigError` khi thiếu đối tượng/khóa bắt buộc |
| `envFrom[].configMapRef` | ConfigMap tồn tại; tên nguồn đúng | `CreateContainerConfigError` khi thiếu nguồn bắt buộc |
| `envFrom[].secretRef` | Secret tồn tại; tên nguồn đúng | `CreateContainerConfigError` khi thiếu nguồn bắt buộc |
| `volumes[].configMap` / `volumes[].secret` | Đối tượng, `items[].key`, `optional`, đường mount | Thường `FailedMount` / `ContainerCreating`, cần đọc Events |
| `env[].valueFrom.fieldRef` | Đường dẫn field được Kubernetes hỗ trợ; manifest hợp lệ | Có thể bị API từ chối hoặc lỗi cấu hình, tùy tình huống |
| `envFrom[].prefix` | Tên biến sau khi thêm prefix có hợp lệ không | Có thể có Event về khóa bị bỏ qua, container vẫn chạy |

**Ranh giới quan trọng:** sai **giá trị nội dung** như URL kết nối database không hợp lệ, password sai, cổng sai hoặc định dạng ứng dụng không chấp nhận thường **không** được kubelet phát hiện khi tạo container. Container có thể khởi động rồi crash, không Ready hoặc báo lỗi ứng dụng. `CreateContainerConfigError` hướng đến lỗi kubelet **không lấy/chuẩn bị được cấu hình container**, không phải mọi lỗi cấu hình nghiệp vụ.

## 4. Đọc manifest để truy ra tham chiếu thực sự

Một Pod có thể được tạo bởi Deployment, CronJob, Job, StatefulSet hoặc DaemonSet. Nếu được controller quản lý, nguồn cấu hình bền vững thường là **Pod template trong workload controller** hoặc file manifest/Helm chart/GitOps tương ứng.

Xem cấu hình workload hiện tại:

~~~bash
kubectl -n orders get deployment checkout-api -o yaml
kubectl -n orders describe deployment checkout-api
kubectl -n orders get pod <TEN_POD> -o yaml
~~~

Lưu ý đầu ra YAML của Pod/Deployment có thể chứa các biến môi trường đặt trực tiếp bằng `value`, kể cả dữ liệu nhạy cảm nếu tổ chức cấu hình sai; chỉ chia sẻ phần tham chiếu cần thiết.

Kiểm tra đầy đủ **mọi container**: `spec.containers`, `spec.initContainers` và, nếu có, ephemeral containers trong bối cảnh điều tra. Với mỗi container, đối chiếu các vị trí `env`, `envFrom` và `volumeMounts`; với Pod, xem `volumes`. Không kết luận “Secret đã tồn tại” khi Pod thực chất đang trỏ đến **một tên Secret khác**.

Có thể hình dung chuỗi phụ thuộc:

~~~mermaid
flowchart LR
    D["Deployment / Pod template"] --> R["env / envFrom"]
    D --> V["volumes / volumeMounts"]
    R --> C["ConfigMap: name + key"]
    R --> S["Secret: name + key"]
    V --> C
    V --> S
    C --> N["Cùng namespace với Pod"]
    S --> N
    N --> O["Kubelet chuẩn bị container"]
~~~

Một thay đổi tại bản release có thể đồng thời sửa `name`, `key`, namespace, version của Helm release và cấu hình phụ thuộc. Vì vậy, cần đối chiếu **manifest thực tế trên cluster** với **manifest dự kiến từ nguồn triển khai**, thay vì chỉ xem một file mẫu trong repository.

## 5. Ví dụ sửa lỗi với env và envFrom

### 5.1. Tham chiếu trực tiếp bằng configMapKeyRef và secretKeyRef

Giả sử release khai báo:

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
        - name: checkout-api
          image: registry.example.invalid/checkout-api:1.8.3
          env:
            - name: PAYMENT_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: checkout-settings
                  key: payment_endpoint
            - name: PAYMENT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-credentials
                  key: token
~~~

Kubernetes sẽ tra cứu:

- `ConfigMap/orders/checkout-settings` có `data.payment_endpoint`;
- `Secret/orders/checkout-credentials` có `data.token`.

Nếu ConfigMap được tạo với `data.payment_url`, hãy quyết định sửa **tên khóa trong nguồn cấu hình** hoặc sửa **`configMapKeyRef.key` trong Deployment**, dựa trên contract giữa ứng dụng và cấu hình. Không tự đoán khóa nào đúng nếu chưa kiểm tra yêu cầu của ứng dụng.

Ví dụ ConfigMap hợp lệ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: orders
data:
  payment_endpoint: "https://payments.example.invalid"
~~~

Với Secret production, tham chiếu phải trỏ đến đối tượng do quy trình secret management của tổ chức quản lý. Tránh ghi secret thật vào repository hoặc ví dụ tài liệu.

### 5.2. envFrom nhập tất cả khóa từ đối tượng

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-settings
  - secretRef:
      name: checkout-credentials
~~~

Khác với `configMapKeyRef`/`secretKeyRef`, `envFrom` nhập nhiều khóa làm biến môi trường. Thiếu cả đối tượng bắt buộc có thể ngăn container được cấu hình. Nhưng một **khóa cụ thể không có** trong đối tượng sẽ chỉ đồng nghĩa với biến đó không được nhập; kubelet không biết ứng dụng có mong đợi biến ấy hay không. Ứng dụng có thể khởi động nhưng lỗi sau đó.

Nếu tên khóa ConfigMap không hợp lệ theo quy tắc tên biến môi trường được runtime/Kubernetes sử dụng, Kubernetes có thể **bỏ qua các khóa không hợp lệ và phát Event cảnh báo**, trong khi vẫn tạo container. Vì thế Event cảnh báo về biến môi trường không nhất thiết là `CreateContainerConfigError`.

Nếu dùng `prefix` để tránh trùng tên, cần bảo đảm mã ứng dụng đọc đúng biến sau khi ghép prefix.

### 5.3. optional không phải bản sửa mặc định

~~~yaml
env:
  - name: PAYMENT_ENDPOINT
    valueFrom:
      configMapKeyRef:
        name: checkout-settings
        key: payment_endpoint
        optional: true
~~~

`optional: true` cho phép bỏ qua đối tượng/khóa không tồn tại ở tham chiếu tương ứng. Tương tự, `envFrom[].configMapRef`, `envFrom[].secretRef` và nguồn volume hỗ trợ optional theo cú pháp riêng.

Chỉ chọn `optional: true` khi **ứng dụng có phương án mặc định rõ ràng, đã kiểm chứng** và biến đó thực sự không bắt buộc. Nếu thiếu endpoint thanh toán, credential hoặc khóa mã hóa mà ứng dụng vẫn khởi động với cấu hình không an toàn, việc dùng `optional: true` có thể che lỗi triển khai. Với dependency bắt buộc, nên giữ `optional: false` (mặc định) và cung cấp đúng tài nguyên.

## 6. Khi ConfigMap hoặc Secret được gắn dưới dạng volume

Ví dụ:

~~~yaml
spec:
  containers:
    - name: checkout-api
      image: registry.example.invalid/checkout-api:1.8.3
      volumeMounts:
        - name: runtime-config
          mountPath: /etc/checkout
          readOnly: true
  volumes:
    - name: runtime-config
      configMap:
        name: checkout-settings
        items:
          - key: application.yaml
            path: application.yaml
~~~

Nếu `checkout-settings` không tồn tại hoặc thiếu `data.application.yaml` mà không đặt optional thích hợp, việc chuẩn bị volume có thể thất bại. Dấu hiệu thường gặp:

~~~text
Warning  FailedMount  ...  MountVolume.SetUp failed for volume "runtime-config": ...
~~~

Container có thể vẫn hiển thị `ContainerCreating`. Đây là lý do phải đọc `Volumes`, `Mounts` và `Events` thay vì chỉ tìm `CreateContainerConfigError`.

Khi sửa ConfigMap/Secret sử dụng dưới dạng volume, cần phân biệt:

- Với **volume thông thường**, Kubernetes có thể cập nhật nội dung được mount sau một độ trễ; ứng dụng có thể vẫn cần reload hoặc restart để đọc lại.
- Với **mount dùng `subPath`**, cập nhật ConfigMap/Secret không được tự động phản ánh vào tệp đã mount theo cơ chế cập nhật volume thông thường.
- Với **biến môi trường**, giá trị được đặt khi container được tạo. Một container đang chạy sẽ không tự nhận giá trị mới của ConfigMap/Secret. Để thay đổi có hiệu lực, cần tạo container/Pod mới theo quy trình rollout phù hợp.
- Khi thiếu đối tượng khiến Pod chưa khởi chạy, việc bổ sung đối tượng có thể đủ để kubelet tự thử lại; không nên lập tức xóa Pod hoặc restart cả Deployment.

## 7. Bài thực hành có kiểm soát: tạo lỗi rồi sửa

Bài lab dưới đây sử dụng một Deployment NGINX chỉ để kiểm tra **khâu kubelet chuẩn bị biến môi trường**. Ứng dụng NGINX không đọc hai biến minh họa; như vậy có thể cô lập hành vi tạo container khỏi logic nghiệp vụ.

**Điều kiện:** có quyền tạo namespace, Deployment, ConfigMap và Secret trên cluster thực hành. Không chạy trên namespace production. Các manifest và giá trị dưới đây chỉ dành cho lab.

### Bước 1 — Tạo namespace riêng

~~~bash
kubectl create namespace lab-config-error
~~~

### Bước 2 — Lưu manifest Deployment lỗi vào file demo-deployment.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-check
  namespace: lab-config-error
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-check
  template:
    metadata:
      labels:
        app: config-check
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          env:
            - name: API_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: runtime-config
                  key: api_endpoint
            - name: ACCESS_TOKEN
              valueFrom:
                secretKeyRef:
                  name: runtime-secrets
                  key: access_token
~~~

Apply và quan sát:

~~~bash
kubectl apply -f demo-deployment.yaml
kubectl -n lab-config-error get pods -w
~~~

Nhấn Ctrl+C để thoát lệnh watch. Khi cả ConfigMap và Secret đều chưa tồn tại, Pod có thể chuyển sang `CreateContainerConfigError`. Nếu thấy trạng thái trung gian như `Pending`/`ContainerCreating`, chờ kubelet xử lý rồi xem chi tiết:

~~~bash
kubectl -n lab-config-error describe deployment config-check
kubectl -n lab-config-error get pods -l app=config-check
kubectl -n lab-config-error describe pod <TEN_POD>
~~~

Ghi lại tên đối tượng kubelet báo thiếu trong phần `Events`. Các thông báo có thể xuất hiện nhiều lần do kubelet retry.

### Bước 3 — Tạo đúng ConfigMap và Secret

Lưu hai tài nguyên dưới đây vào file `demo-deps.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-config
  namespace: lab-config-error
data:
  api_endpoint: "https://api.example.invalid"
---
apiVersion: v1
kind: Secret
metadata:
  name: runtime-secrets
  namespace: lab-config-error
type: Opaque
stringData:
  access_token: "DEMO_ONLY_DO_NOT_USE"
~~~

`stringData` chỉ dùng cho ví dụ trong lab: giá trị được ghi ở dạng văn bản thuần trong file, vì vậy tuyệt đối không dùng credential thật. Trong triển khai thực tế, đưa Secret qua quy trình quản lý bí mật phù hợp.

~~~bash
kubectl apply -f demo-deps.yaml
kubectl -n lab-config-error get configmap runtime-config
kubectl -n lab-config-error describe secret runtime-secrets
kubectl -n lab-config-error rollout status deployment/config-check --timeout=120s
kubectl -n lab-config-error get pods -l app=config-check
~~~

Kỳ vọng: khi hai đối tượng và khóa đều đúng, kubelet tự retry, tạo container, và Deployment có thể đạt `READY 1/1`. Thời điểm retry không nhất thiết tức thì. Nếu vẫn lỗi, đọc Events **mới nhất** để tìm dependency khác hoặc key sai; không tự kết luận chỉ vì đã apply file.

### Bước 4 — Thử tình huống sai khóa

Trong bản lab, đổi khóa `api_endpoint` của ConfigMap thành `api_url`, **đồng thời tạo lại Pod** để kubelet đánh giá lại tham chiếu env. Lý do cần Pod mới: container đang chạy giữ nguyên các biến đã được thiết lập lúc khởi tạo.

Một cách làm trong **namespace lab** là sửa file `demo-deps.yaml`, apply ConfigMap rồi thực hiện:

~~~bash
kubectl apply -f demo-deps.yaml
kubectl -n lab-config-error rollout restart deployment/config-check
kubectl -n lab-config-error get pods -w
~~~

Lúc đó Pod mới yêu cầu `api_endpoint` nhưng ConfigMap chỉ có `api_url`, nên chờ lỗi cấu hình. Khôi phục đúng khóa `api_endpoint` trong file và apply lại. Kubelet sẽ thử tạo container đang lỗi; không cần buộc restart lần nữa nếu sự cố chỉ do dependency bị thiếu.

### Bước 5 — Dọn dẹp lab

Sau khi xác nhận không có tài nguyên quan trọng khác trong namespace lab đã tạo riêng:

~~~bash
kubectl delete namespace lab-config-error
~~~

Lệnh xóa namespace là thao tác phá hủy các tài nguyên bên trong; chỉ dùng với namespace lab thuộc quyền quản lý của bạn.

### Checklist kết quả

- Khi thiếu dependency, bạn chỉ ra được `waiting.reason` và thông báo tên ConfigMap/Secret trong `Events`.
- Có thể phân biệt “thiếu đối tượng” với “đối tượng tồn tại nhưng thiếu khóa”.
- Sau khi bổ sung dependency, Pod mới hoặc Pod đang chờ có thể được kubelet đưa về trạng thái chạy.
- Khi sửa giá trị cho **container đang chạy**, bạn hiểu vì sao biến môi trường không tự thay đổi.
- Bạn không cần đọc giá trị Secret thật để chẩn đoán tên khóa.

## 8. Xử lý đúng trong Deployment và hệ thống GitOps/Helm

### 8.1. Sửa nguồn chân lý, không sửa mỗi Pod đang lỗi

Pod do Deployment quản lý là tài nguyên có thể bị thay thế. Nếu trực tiếp `kubectl edit pod` hoặc tạo thủ công một ConfigMap để “vá tạm”, lần reconcile/rollout sau có thể tái xuất hiện lỗi.

Quy trình vận hành nên là:

1. Xác định owner của Pod và tên release đang triển khai, ví dụ Deployment/ReplicaSet hoặc Helm release.
2. So sánh manifest trên cluster với cấu hình được quản lý trong Git, Helm values hoặc Kustomize overlay.
3. Sửa đúng tên tài nguyên, khóa, namespace và trình tự cung cấp Secret/ConfigMap ở **nguồn triển khai**.
4. Đồng bộ lại qua pipeline/GitOps theo quy trình tổ chức, rồi theo dõi Pod Events và rollout.
5. Kiểm tra readiness, logs/metrics sau khi container chạy để bảo đảm đã giải quyết sự cố nghiệp vụ chứ không chỉ hết trạng thái chờ.

Nếu dùng Kustomize `configMapGenerator` hoặc `secretGenerator`, tên tài nguyên có thể mang hậu tố hash; Kustomize thường có cơ chế cập nhật tham chiếu trong các trường được nhận diện, nhưng overlay hoặc cấu hình tùy biến có thể khiến một tham chiếu không được rewrite. Xem **manifest đã render** và **tên tài nguyên thực trong namespace** để xác nhận. Với Helm, đối chiếu tên thực tế do chart sinh ra, bao gồm tiền tố release và namespace.

### 8.2. Khi nào cần rollout restart?

| Tình huống | Hành động thường phù hợp |
|---|---|
| Pod đang chờ `CreateContainerConfigError` do ConfigMap/Secret chưa tồn tại | Tạo hoặc sửa đúng dependency; quan sát kubelet retry trước |
| Pod đang chờ do tham chiếu tên/khóa sai trong Pod template | Sửa template ở nguồn rồi rollout tạo Pod mới |
| Pod đã chạy, cần cập nhật **giá trị biến môi trường** từ ConfigMap/Secret | Cần Pod/container mới để lấy giá trị; thực hiện rollout có kiểm soát |
| Pod đã chạy, ConfigMap/Secret mount dạng volume thông thường được cập nhật | Xác minh cơ chế update và cách ứng dụng reload; restart nếu ứng dụng cần |
| Pod mount ConfigMap/Secret qua `subPath` | Cần tạo Pod mới nếu muốn dùng nội dung tệp mới |
| Chỉ có một sự kiện lỗi cũ, Pod đã `Running`/`Ready` | Kiểm tra sự kiện mới và health; không restart chỉ vì Event lịch sử |

`kubectl rollout restart` trên Deployment làm thay đổi Pod template và kích hoạt rollout, có thể gây tác động khi replica không đủ, readiness sai hoặc disruption budget không phù hợp. Không dùng như câu lệnh chữa mọi sự cố.

### 8.3. Trình tự triển khai an toàn

Trong pipeline, bảo đảm các dependency **đã tồn tại và được xác nhận** trước hoặc cùng đợt với workload cần dùng chúng. Với Secret do controller ngoài cung cấp, phải xét tính bất đồng bộ: đối tượng custom resource đã được tạo chưa chắc Secret đích đã được reconcile xong.

Có thể đặt bước kiểm tra trong pipeline:

~~~bash
kubectl -n orders get configmap checkout-settings
kubectl -n orders get secret checkout-credentials
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
~~~

Các lệnh `get` mới xác nhận tồn tại, **chưa xác nhận đủ khóa**. Với dependency bắt buộc, cần validation của schema, key names hoặc admission/CI kiểm tra manifest đã render. Tránh biến điều kiện “có Secret bất kỳ” thành tín hiệu release thành công.

## 9. Những lỗi chẩn đoán và cách tránh

| Kết luận vội vàng | Vì sao có thể sai | Cách xác minh |
|---|---|---|
| “Pod Pending nên thiếu CPU.” | `Pending` còn bao gồm container đang chờ cấu hình sau scheduling | Xem `PodScheduled`, `waiting.reason` và Events |
| “Lỗi Secret nên phải cấp RBAC cho ServiceAccount của ứng dụng.” | Kubelet thường lấy Secret phục vụ env/volume thay Pod qua quyền và cơ chế node, không đòi ứng dụng gọi API bằng ServiceAccount của nó | Đọc thông báo kubelet và kiểm tra tên/key/namespace trước; nếu Events nói `Forbidden` mới điều tra authorization tương ứng |
| “Secret có trong cluster rồi.” | Secret có thể ở namespace khác hoặc sai tên | `kubectl -n <namespace> get secret <name>` |
| “Tên đối tượng đúng thì đủ.” | `secretKeyRef`/`configMapKeyRef` còn đòi khóa bên trong | So sánh `key` với danh sách khóa thực tế |
| “Đổi ConfigMap là process chạy sẽ nhận env mới.” | Env được giải quyết khi tạo container | Tạo Pod mới qua rollout phù hợp |
| “Cứ xóa Pod là sửa được.” | Deployment sẽ tạo Pod với template lỗi tương tự | Sửa dependency hoặc Pod template tại nguồn |
| “Không có log thì không điều tra được.” | Container chưa khởi chạy nên Events và status mới là nguồn chính | `describe pod`, `waiting.message` |
| “Mọi lỗi ConfigMap/Secret đều là CreateContainerConfigError.” | Mount volume thường báo `FailedMount`; giá trị sai có thể gây lỗi runtime | Đọc trạng thái và Events thực tế |
| “Đặt `optional: true` là an toàn.” | Có thể che mất cấu hình bắt buộc | Đối chiếu hợp đồng cấu hình và fallback của ứng dụng |
| “Vừa hết CreateContainerConfigError là deployment khỏe.” | Container còn có thể crash hoặc không Ready | Theo dõi readiness, logs, metrics và rollout status |

## 10. Quy trình phản ứng sự cố production

Khi một release Kubernetes phát sinh `CreateContainerConfigError`, ưu tiên xác nhận **phạm vi ảnh hưởng** và **nguyên nhân cụ thể** trước khi can thiệp.

**Giai đoạn 1 — Khoanh vùng.** Ghi lại namespace, Deployment, Pod/ReplicaSet bị ảnh hưởng, image/version, thời điểm rollout, số Pod Ready và số Pod chờ. Kiểm tra liệu replica phiên bản cũ còn phục vụ traffic hay không. Điều này ảnh hưởng đến mức khẩn cấp và lựa chọn rollback.

**Giai đoạn 2 — Trích bằng chứng.** Chụp lại phần `State/Reason/Message` của container liên quan và Events mới nhất. Ghi chính xác tên ConfigMap/Secret/khóa kubelet nêu ra. Kiểm tra tham chiếu trong Pod template và danh sách khóa tương ứng; không trích nội dung Secret.

**Giai đoạn 3 — Đối chiếu nguồn triển khai.** Nếu Secret chưa xuất hiện do hệ thống quản lý secret đang lỗi, điều tra controller hoặc pipeline phụ thuộc. Nếu template sai tên/khóa, sửa ở source control/Helm/Kustomize. Nếu lỗi chỉ xảy ra ở release mới và ảnh hưởng production, rollback có thể là biện pháp khôi phục dịch vụ theo quy trình tổ chức, nhưng chỉ hiệu quả khi revision cũ và các dependency của nó vẫn hợp lệ.

**Giai đoạn 4 — Sửa và xác nhận.** Sau khi apply hoặc đồng bộ cấu hình, theo dõi kubelet retry, Pod Ready, rollout progress và các lỗi tiếp theo. Nếu trạng thái chuyển từ `CreateContainerConfigError` sang `CrashLoopBackOff`, đó là một vấn đề **khác ở giai đoạn khởi động ứng dụng** cần kiểm tra logs và probes; không đánh dấu sự cố đã hoàn tất chỉ dựa vào status cũ biến mất.

**Giai đoạn 5 — Ngăn tái phát.** Bổ sung kiểm tra tên/key dependency trong CI, đồng bộ thứ tự triển khai, xác nhận Secret đích đã reconcile, kiểm soát quyền cập nhật tài nguyên và ghi nhận các thay đổi tên/khóa trong contract cấu hình. Dùng giám sát theo `kube_pod_container_status_waiting_reason` hoặc tín hiệu Kubernetes tương đương nếu hệ thống metrics đã thu thập, kết hợp cảnh báo theo thời gian và số replica ảnh hưởng để tránh cảnh báo quá nhạy trên lỗi thoáng qua.

### Bộ lệnh kiểm tra cuối cùng

~~~bash
kubectl -n orders get deployment checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders describe pod <TEN_POD>
kubectl -n orders get events --sort-by=.lastTimestamp
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
~~~

Nếu Pod đã Running nhưng không Ready, kiểm tra tiếp readiness probes và log đúng container. Với container chưa từng khởi động, đừng coi `kubectl logs` là nguồn chẩn đoán duy nhất.

## 11. Tự kiểm tra kiến thức

**Tình huống A:** Deployment trong namespace `orders` yêu cầu `secretKeyRef.name=payment-secret`, nhưng Secret cùng tên chỉ tồn tại ở namespace `payments`.

**Giải thích:** tham chiếu Pod không truy cập Secret xuyên namespace; cần Secret hợp lệ trong `orders` hoặc điều chỉnh kiến trúc phân phối secret. Việc đổi namespace trong biến môi trường không tự thay đổi cơ chế tham chiếu.

**Tình huống B:** ConfigMap tồn tại, nhưng Pod yêu cầu `key: APP_PORT` trong khi `data` chỉ có `app_port`.

**Giải thích:** khác tên và chữ hoa/thường; với `configMapKeyRef` bắt buộc, kubelet có thể báo thiếu khóa và chờ `CreateContainerConfigError`. Sửa contract key ở nguồn.

**Tình huống C:** ConfigMap mount tại `/etc/app/config.yaml` bị thiếu, Pod hiện `ContainerCreating` và Event `FailedMount`.

**Giải thích:** lỗi nằm ở khâu chuẩn bị volume. Không nên ép chẩn đoán thành `CreateContainerConfigError`; kiểm tra đối tượng, `items[].key`, đường mount, và quyền hệ thống liên quan.

**Tình huống D:** Tăng `optional: true` giúp Pod chạy nhưng ứng dụng crash vì thiếu credential.

**Giải thích:** đã bỏ qua lớp kiểm tra dependency của kubelet, nhưng ứng dụng vẫn cần credential. Khôi phục tham chiếu bắt buộc và đảm bảo Secret hợp lệ là cách phù hợp hơn.

**Tình huống E:** Secret đã được sửa khi Pod đang chạy nhưng ứng dụng vẫn dùng credential cũ từ env.

**Giải thích:** biến môi trường không tự cập nhật trong process đang chạy. Cần rollout tạo Pod mới, có kiểm soát sẵn sàng dịch vụ và kế hoạch xoay vòng credential.

## 12. Những nguyên tắc cần ghi nhớ

1. `CreateContainerConfigError` là **lý do container đang chờ**, thường do kubelet không thể giải quyết một tham chiếu cấu hình bắt buộc.
2. Ưu tiên `kubectl describe pod`, `waiting.message` và **Events**: chúng chỉ ra tài nguyên hoặc khóa bị thiếu rõ hơn `kubectl get pods`.
3. Kiểm tra đủ **namespace, tên đối tượng, tên khóa, loại tham chiếu và container liên quan**; namespace của Secret/ConfigMap phải trùng namespace Pod đối với tham chiếu env/volume thông thường.
4. Phân biệt lỗi **env/envFrom** với lỗi **mount volume** và lỗi **ứng dụng đã chạy rồi crash**. Mỗi loại cần nguồn bằng chứng và cách khắc phục khác nhau.
5. Sửa tại **nguồn cấu hình được quản lý** rồi để controller/kubelet reconcile. Tạo lại Pod chỉ khi cần áp dụng Pod template mới hoặc cập nhật env trong process đang chạy.
6. Không xuất nội dung Secret để debug, không dùng `optional: true` để che dependency bắt buộc, và luôn kiểm chứng **Ready + rollout + hành vi ứng dụng** sau khi sửa.

Khi nắm rõ ranh giới giữa kubelet, tham chiếu ConfigMap/Secret và vòng đời container, bạn có thể xử lý `CreateContainerConfigError` theo một chuỗi kiểm chứng được: **xác định Pod và container lỗi → đọc Events → đối chiếu đối tượng/khóa/namespace → sửa nguồn cấu hình → xác nhận workload trở lại trạng thái mong muốn**.
