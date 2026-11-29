# ConfigMap bất biến và cách quản lý phiên bản cấu hình

Một ứng dụng Kubernetes thường nhận cấu hình từ `ConfigMap` thay vì đóng cứng tất cả giá trị vào container image. Cách này thuận tiện, nhưng có một vấn đề vận hành: **nếu ConfigMap thay đổi trong lúc nhiều Pod đang chạy thì chúng có thực sự sử dụng cùng một phiên bản cấu hình hay không?** Biến môi trường không tự cập nhật, nội dung volume được đồng bộ theo cơ chế riêng và một số ứng dụng chỉ đọc file khi khởi động. Việc chỉnh trực tiếp ConfigMap cùng tên có thể khiến các replica chạy với trạng thái không đồng nhất.

Kubernetes hỗ trợ **ConfigMap bất biến** (*immutable ConfigMap*) bằng trường `immutable: true`. Khi đã bật tính bất biến, dữ liệu của đối tượng không thể được sửa trực tiếp. Kết hợp với **đặt tên ConfigMap theo phiên bản hoặc hash nội dung**, ta có thể phát hành cấu hình mới bằng cách **tạo một đối tượng mới**, đổi tham chiếu trong Pod template rồi rollout Deployment theo cách có thể truy vết và rollback.

Trong chương **ConfigMap** thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, kiến thức này gắn với Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling, giám sát và xử lý sự cố workload theo nguyên tắc **trạng thái mong muốn, triển khai lặp lại được và vận hành an toàn**.

Sau bài học, bạn có thể:

- Hiểu rõ `immutable: true` bảo vệ **những trường nào**, điều gì vẫn có thể thay đổi và giới hạn của bất biến.
- Phân biệt ConfigMap **mutable** với ConfigMap **immutable**, cũng như sự khác nhau giữa cấu hình qua `env`, `envFrom` và volume.
- Xây dựng quy trình **tạo phiên bản mới → đổi tham chiếu Pod template → rollout → xác minh → rollback → dọn phiên bản cũ**.
- Sử dụng tên theo phiên bản hoặc hash, hiểu vai trò của Kustomize/GitOps và annotation checksum.
- Thực hành hai ConfigMap bất biến cùng một Deployment, quan sát lỗi khi sửa dữ liệu cũ và cập nhật cấu hình có kiểm soát.
- Xử lý các trường hợp Pod vẫn dùng cấu hình cũ, mount lỗi, rollback không thành công, hoặc bị xóa mất ConfigMap lịch sử.

## 1. Nhắc lại: ConfigMap lưu cấu hình ứng dụng như thế nào?

`ConfigMap` là đối tượng API Kubernetes **có namespace**, lưu các cặp khóa–giá trị cấu hình **không bí mật**. Hai trường dữ liệu thường gặp:

- `data`: ánh xạ từ tên key sang giá trị **chuỗi UTF-8**, thích hợp cho thông số nhỏ hoặc nội dung file văn bản.
- `binaryData`: ánh xạ từ tên key sang dữ liệu nhị phân biểu diễn ở dạng base64 trong API/manifest.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-settings
  namespace: payments-dev
data:
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
  application.yaml: |
    client:
      timeoutMillis: 2000
    features:
      receiptEmail: true
```

Các key thường được đưa vào container bằng:

| Hình thức sử dụng | Cấu hình của Pod | Dữ liệu hiện ra ở đâu? |
| --- | --- | --- |
| Đọc một key làm biến môi trường | `env[].valueFrom.configMapKeyRef` | Environment của process |
| Đọc nhiều key làm biến môi trường | `envFrom[].configMapRef` | Environment, có thể thêm `prefix` |
| Mount các key thành file | `volumes[].configMap` + `volumeMounts[]` | File trong một thư mục bên trong container |
| Dùng ConfigMap làm tham số cấu hình công cụ | Tham chiếu theo API tương ứng | Tùy công cụ/controller |

ConfigMap và Pod tham chiếu nó qua các cơ chế môi trường hoặc volume thông thường phải ở **cùng namespace**. ConfigMap không mã hóa hoặc bảo vệ nội dung bằng tính bí mật: **không dùng để lưu password, token hoặc private key**. Với dữ liệu nhạy cảm cần dùng Secret hoặc giải pháp quản lý bí mật được tổ chức phê duyệt, cùng RBAC, mã hóa khi lưu và chính sách audit phù hợp.

Một ConfigMap có giới hạn tổng dữ liệu khoảng **1 MiB**; không nên dùng nó như kho lưu file lớn, artifact build hoặc cơ sở dữ liệu. Nếu cấu hình lớn hoặc phải truy xuất độc lập với Kubernetes API, cân nhắc object storage, volume hoặc hệ thống cấu hình chuyên dụng.

## 2. `immutable: true` có ý nghĩa chính xác gì?

Kubernetes cho phép đặt trường **`immutable` ở cấp gốc của ConfigMap**, cùng cấp với `metadata` và `data`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-settings-v1
data:
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
immutable: true
```

Nếu bỏ trường này hoặc đặt `false`, ConfigMap là **mutable** theo mặc định. Khi đặt `immutable: true`:

1. **`data` và `binaryData` không được thay đổi** sau khi đối tượng đã lưu với trạng thái bất biến.
2. **Không thể đổi ngược `immutable` từ `true` về `false`** trên cùng đối tượng.
3. Thay đổi metadata như một số label hoặc annotation có thể được API chấp nhận; **bất biến không có nghĩa khóa mọi field của object**.
4. Nếu muốn nội dung khác, cần **tạo ConfigMap mới**; thường chọn **tên phiên bản khác**, thay vì xóa rồi tái tạo cùng tên.

| Thao tác | Với ConfigMap `immutable: true` | Ghi chú |
| --- | --- | --- |
| Đọc bằng `kubectl get` | Được nếu có quyền | Không thay đổi |
| Mount vào Pod hoặc dùng làm biến môi trường | Được nếu resource/key tồn tại | Namespace và ref phải đúng |
| Thay `data.LOG_LEVEL` từ `info` sang `debug` | **Bị từ chối** | Không thể sửa payload của đối tượng |
| Thêm/xóa key trong `data`/`binaryData` | **Bị từ chối** | Cũng là thay đổi payload |
| Đặt lại `immutable: false` | **Bị từ chối** | Không thể hủy trạng thái bất biến |
| Thêm annotation metadata không can thiệp dữ liệu | Có thể được phép | Phụ thuộc RBAC/admission policy |
| Xóa ConfigMap | Có thể, nếu quyền và policy cho phép | Bất biến **không** chống xóa |
| Tạo ConfigMap mới tên `payment-settings-v2` | Được, nếu có quyền | Cách phát hành cấu hình mới nên dùng |

### 2.1. Mục đích và lợi ích

- **Ngăn sửa dữ liệu ngoài ý muốn:** việc chạy `kubectl edit`/`patch` sai vào payload cấu hình sản xuất sẽ bị API từ chối.
- **Tăng tính xác định:** tên phiên bản có thể biểu thị một bộ dữ liệu cố định; dễ đối chiếu manifest và trạng thái đã triển khai.
- **Hỗ trợ rollback:** giữ lại ConfigMap lịch sử giúp Pod template cũ có thể tham chiếu đúng dữ liệu khi cần quay về.
- **Giảm tải theo dõi ở kubelet:** đối với ConfigMap được đánh dấu bất biến, kubelet không cần duy trì cơ chế watch cập nhật dữ liệu theo cách dành cho ConfigMap mutable; điều này có thể hữu ích khi rất nhiều Pod tham chiếu cùng nguồn.

Lợi ích vận hành phụ thuộc quy mô và cách sử dụng. Không khẳng định bất biến luôn làm ứng dụng nhanh hơn; nó chủ yếu mang lại **hợp đồng dữ liệu không đổi** và có thể giảm chi phí theo dõi tại node.

### 2.2. Những điều bất biến KHÔNG bảo đảm

`immutable: true` **không**:

- Tự làm Pod/Deployment được cập nhật khi bạn tạo một ConfigMap khác.
- Chứng minh nội dung cấu hình **đúng nghiệp vụ**, an toàn hay tương thích với image.
- Ngăn người có quyền xóa ConfigMap hoặc tạo object mới với nội dung bất kỳ.
- Ngăn ứng dụng ghi trạng thái của nó vào một database hoặc volume khác.
- Mã hóa dữ liệu hay thay thế RBAC/GitOps review.
- Buộc mọi replica đang tồn tại cùng nhận giá trị mới nếu chúng vẫn tham chiếu ConfigMap cũ.

**Bất biến là đặc tính của object dữ liệu, không phải hệ thống release hoàn chỉnh.** Cần phối hợp với quản lý tên/phiên bản, Pod template, controller và quy trình xác minh rollout.

## 3. Vì sao không nên xóa rồi tạo lại ConfigMap bất biến cùng tên?

Về mặt API, người có quyền phù hợp có thể **xóa** một ConfigMap bất biến và tạo **một object khác cùng tên**. Nhưng đó không phải cách cập nhật an toàn đối với các Pod hiện hữu.

Một ConfigMap được mount làm volume không giống một file trên hệ thống lưu trữ chia sẻ được tất cả container tự mở lại sau khi object được tạo lại:

- Kubelet đã nhận biết ConfigMap bất biến có thể **không tiếp tục watch** các thay đổi của nó.
- Pod đang chạy có thể giữ mount liên quan đến object cũ đã bị xóa, thay vì lập tức thấy dữ liệu của object mới cùng tên.
- Pod mới được tạo trong khoảng object chưa tồn tại có thể gặp lỗi tham chiếu.
- Các container sử dụng `env` đã nhận giá trị lúc khởi chạy, không tự cập nhật dù ConfigMap được tái tạo.

Vì vậy, ngay cả khi xóa/tạo lại cùng tên thành công, **không có bảo đảm mọi Pod đồng bộ cấu hình đúng như mong đợi**. Nên phát hành **tên mới** và tạo lại Pod qua controller, giữ nguồn cũ cho tới khi quá trình chuyển đổi hoàn tất.

```text
KHÔNG NÊN: xóa app-config-v1 → tạo app-config-v1 với dữ liệu mới

NÊN:
  app-config-v1 (immutable, giữ nguyên)
       │
       └── Deployment template v1 ──> Pod v1

  tạo app-config-v2 (immutable)
       │
       └── Deployment template v2 ──> Pod v2

  xác minh Pod v2 Ready → sau cửa sổ rollback mới cân nhắc dọn v1
```

## 4. Cách Pod nhận cấu hình: environment và volume khác nhau thế nào?

Tính bất biến của ConfigMap cần được đặt cạnh **hành vi cập nhật cấu hình bên trong container**.

| Hình thức | Khi ConfigMap mutable đổi payload | Với ConfigMap immutable | Khi chuyển sang tên phiên bản mới |
| --- | --- | --- | --- |
| `env` từ `configMapKeyRef` | Environment của container **đang chạy không đổi** | Payload không sửa được | Phải sửa Pod template/ref và tạo container mới |
| `envFrom` từ `configMapRef` | Các biến đã nạp **không tự đổi** | Payload không sửa được | Phải sửa ref trong Pod template và tạo Pod mới |
| Volume ConfigMap mount cả thư mục | Nội dung file **có thể được kubelet cập nhật sau một độ trễ**, ứng dụng phải đọc lại file để thấy | Dữ liệu không có thay đổi để đồng bộ | Đổi ref sang ConfigMap mới, rollout Pod |
| Volume dùng `subPath` tới một key | **Không nhận cập nhật tự động** từ ConfigMap mutable như mount cả thư mục | Không có thay đổi | Cần tạo Pod mới với ref/mount phù hợp |

### 4.1. Biến môi trường được chốt tại thời điểm khởi chạy

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: app-config-v1
        key: LOG_LEVEL
```

Giả sử container đã nhận `LOG_LEVEL=info`. Nếu nó đang chạy, việc tạo `app-config-v2` với `LOG_LEVEL=debug` **không tự làm env trong process đổi thành debug**. Phải sửa tên trong template và thực hiện rollout hoặc tạo Pod mới.

### 4.2. Volume có cơ chế làm mới, nhưng ứng dụng cũng phải hợp tác

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-config-v1
containers:
  - name: app
    image: registry.example.com/team/app:1.0.0
    volumeMounts:
      - name: config-files
        mountPath: /etc/myapp
        readOnly: true
```

Mảnh YAML trên mô tả **một phần Pod spec**; địa chỉ image là ví dụ. Với ConfigMap mutable gắn bằng volume thông thường, kubelet có thể đồng bộ cập nhật theo cơ chế watch/cache/poll và chu kỳ sync, nên có độ trễ. **Ứng dụng không tự reload** chỉ vì file thay đổi: nếu nó chỉ đọc cấu hình một lần lúc startup, các giá trị trong bộ nhớ vẫn cũ.

Đối với ConfigMap bất biến, thay payload không được phép; do đó không có thay đổi tại chỗ để kubelet cập nhật. Cần đổi sang đối tượng mới và Pod mới khi phát hành phiên bản.

## 5. Hai chiến lược đặt tên phiên bản cấu hình

### 5.1. Tên có phiên bản con người quản lý

Ví dụ:

```text
checkout-config-v001
checkout-config-v002
checkout-config-v003
```

Hoặc đặt theo mã release rõ ràng:

```text
checkout-config-release-20261129
```

Ưu điểm: dễ đọc log, câu lệnh và runbook. Nhược điểm: tên **không tự chứng minh** payload đã thay đổi, người vận hành có thể quên tăng số hoặc vô tình tạo `v002` mang dữ liệu sai. Với ConfigMap bất biến, lỗi phát hành phải được sửa bằng object mới như `v003`, không sửa lại payload `v002`.

Nên gắn metadata hỗ trợ truy vết mà không tiết lộ bí mật:

```yaml
metadata:
  name: checkout-config-v002
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    config.example.com/version: "v002"
  annotations:
    config.example.com/source-commit: "examplecommit123"
```

`examplecommit123` là giá trị minh họa; pipeline thực tế điền commit hoặc release ID hợp lệ. Metadata như `source-commit` chỉ để truy vết, **không thay thế** kiểm tra nội dung cấu hình.

### 5.2. Tên gắn hash nội dung

Một hệ thống build có thể đặt tên theo hash xác định của nội dung cấu hình:

```text
checkout-config-6f58cbd5
checkout-config-8c29d7ea
```

Ưu điểm là khi nội dung đã chuẩn hóa thay đổi, tên được sinh tự động khác và có thể giúp tránh quên tăng version. Cần đảm bảo:

1. **Thuật toán và cách chuẩn hóa dữ liệu ổn định**: cùng đầu vào phải ra cùng tên.
2. Hash đủ phù hợp với rủi ro va chạm và quy tắc tên resource.
3. Nếu cấu hình gồm nhiều nguồn, hash phản ánh **đúng toàn bộ các file/key có ảnh hưởng**.
4. Pod template tham chiếu đúng **tên cuối cùng** của ConfigMap được sinh, để controller biết template đã thay đổi.
5. Quy trình cleanup không xóa những tên hash mà workload đang dùng hoặc còn cần cho rollback.

**Tên có hash chưa đồng nghĩa object được Kubernetes đánh dấu bất biến.** Muốn API chặn sửa payload vẫn phải thiết lập `immutable: true` bằng manifest/template/pipeline thích hợp.

### 5.3. Kustomize `configMapGenerator`

Kustomize có thể sinh ConfigMap từ file/literal và thêm suffix dựa trên nội dung. Một ví dụ Kustomization:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
configMapGenerator:
  - name: checkout-config
    literals:
      - APP_MODE=staging
    files:
      - settings.yaml
```

Với các file `deployment.yaml`, `settings.yaml` đã có trong thư mục làm việc của người thực hành, có thể xem bản manifest tạo ra:

```bash
kubectl kustomize .

# Khi đã review và có quyền ghi vào namespace đích:
kubectl apply -k .
```

Kustomize thường tạo tên ConfigMap có suffix hash và **cập nhật tham chiếu đến ConfigMap trong những resource native được nhận diện**, chẳng hạn Pod template của Deployment. Khi giá trị đầu vào thay đổi, tên sinh ra có thể đổi; Pod template cũng đổi và dẫn tới Deployment rollout.

**Giới hạn:** cấu hình trỏ đến ConfigMap từ CRD/chuỗi tùy biến có thể cần transformer hoặc cấu hình Kustomize bổ sung. `configMapGenerator` **không có nghĩa ConfigMap được gắn `immutable: true` theo mặc định**; nếu mục tiêu là bất biến ở API server, phải bổ sung thao tác/patch/templating tương thích với công cụ và phiên bản đang sử dụng. Kiểm tra **YAML render cuối** bằng `kubectl kustomize .` trước khi apply.

## 6. Mô hình phát hành cấu hình cùng Deployment

Một chiến lược release an toàn có thể xem ConfigMap immutable như một **artifact chỉ đọc** có vòng đời riêng:

```mermaid
flowchart TD
    G["Git/CI: cấu hình v2 đã review"] --> V["Validate nội dung, schema, policy"]
    V --> C["Tạo ConfigMap v2 immutable"]
    C --> R["Cập nhật Pod template tham chiếu v2"]
    R --> D["Deployment rolling update"]
    D --> P["Pod mới đọc env/file từ v2"]
    P --> Q{"Ready + kiểm thử chất lượng đạt?"}
    Q -- "Có" --> K["Promote: giữ v1 trong cửa sổ rollback"]
    Q -- "Không" --> B["Rollback Pod template tham chiếu v1"]
    K --> GC["Dọn phiên bản cũ khi không còn tham chiếu/nhu cầu rollback"]
```

### 6.1. Thứ tự quan trọng

1. **Review config v2:** kiểm tra YAML/JSON ứng dụng, thông số theo môi trường, tính tương thích với image và policy.
2. **Tạo ConfigMap v2 trước:** đảm bảo resource tồn tại trong namespace mà Pod sẽ sử dụng.
3. **Đổi tham chiếu trong `Deployment.spec.template`:** bao gồm **tất cả** `env`, `envFrom`, `volumes` hoặc nguồn khác đang dùng config cũ; tránh đổi chỉ một phần.
4. **Triển khai và quan sát:** Deployment controller tạo ReplicaSet/Pod mới, kubelet mount/đưa biến môi trường vào container và readiness quyết định endpoint phục vụ.
5. **Xác minh nghiệp vụ:** kiểm tra giá trị version thực tế, logs, metric, kết nối tới dependency và hành vi sau reload.
6. **Giữ bản v1:** ít nhất tới hết cửa sổ rollback và khi không còn workload tham chiếu.
7. **Dọn có kiểm soát:** xác nhận không còn tham chiếu trước khi xóa object lịch sử.

### 6.2. Tại sao đổi tên ConfigMap trong Pod template tạo rollout?

Giả sử:

```yaml
# Template v1
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: checkout-config-v1
        key: APP_MODE
```

Đổi thành:

```yaml
# Template v2
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: checkout-config-v2
        key: APP_MODE
```

Khi `Deployment.spec.template` thay đổi thật sự, Deployment controller tạo hoặc dùng ReplicaSet có template tương ứng và triển khai Pod mới theo chiến lược của Deployment. **Chỉ tạo ConfigMap v2 mà không đổi tham chiếu sẽ không gây rollout**.

### 6.3. Checksum annotation và cấu hình mutable

Nếu tổ chức buộc giữ ConfigMap cùng tên vì một lý do tương thích, có thể **cập nhật một checksum annotation trong Pod template** cùng lúc cập nhật dữ liệu ConfigMap để chủ động restart Pod:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.com/checksum: "sha256-example-placeholder"
```

Khi checksum thay đổi, Pod template thay đổi và Deployment rollout. Cách này hữu ích trong Helm/GitOps, nhưng **không bảo đảm các Pod được khởi tạo đồng thời đọc cùng snapshot nếu ConfigMap mutable đang bị sửa tại chỗ**. Với yêu cầu tái lập phiên bản nghiêm ngặt, **immutable + tên phiên bản mới** thường rõ ràng hơn.

Checksum phải được pipeline tính từ **nội dung render cuối cùng**; chuỗi placeholder ở trên không phải hash hợp lệ. Không đặt giá trị Secret/credential trực tiếp vào annotation vì metadata thường có phạm vi hiển thị rộng hơn nội dung Secret.

## 7. Thực hành: hai ConfigMap bất biến và một Deployment

Lab sẽ tạo:

- `app-config-v1` với `MODE=v1` và file `settings.yaml` phiên bản một.
- `Deployment/config-reader` chạy một container đọc **cả environment lẫn file volume** từ v1.
- `app-config-v2` với dữ liệu khác nhưng cũng `immutable: true`.
- Một lần đổi tham chiếu Pod template từ v1 sang v2 để quan sát rollout, sau đó rollback về v1.

**Điều kiện:** cluster học tập có `kubectl`, quyền tạo namespace/ConfigMap/Deployment và đọc Pods/logs; worker node kéo được image `busybox:1.36`. Các câu lệnh làm thay đổi namespace lab; không chạy trên namespace dùng chung khi chưa có quyền.

### 7.1. Tạo namespace riêng

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace cm-version-lab
kubectl auth can-i create configmaps -n cm-version-lab
kubectl auth can-i create deployments.apps -n cm-version-lab
kubectl auth can-i get pods/log -n cm-version-lab
```

Nếu `cm-version-lab` đã tồn tại và có người sở hữu, chọn một namespace thử nghiệm khác và thay nhất quán trong các lệnh. Không xóa hoặc ghi đè resource có tên trùng với công việc của đội khác.

### 7.2. Lưu manifest `cm-v1-and-deployment.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v1
  labels:
    app: config-reader
    config-version: v1
immutable: true
data:
  MODE: "v1"
  settings.yaml: |
    logLevel: info
    featureBanner: "blue"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-reader
  labels:
    app: config-reader
spec:
  replicas: 1
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: config-reader
  template:
    metadata:
      labels:
        app: config-reader
      annotations:
        lab.example.com/config-version: "v1"
    spec:
      automountServiceAccountToken: false
      containers:
        - name: reader
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "ENV_MODE=$APP_MODE"
                echo "Mounted configuration:"
                cat /etc/app/settings.yaml
                sleep 20
              done
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: app-config-v1
                  key: MODE
          volumeMounts:
            - name: app-config
              mountPath: /etc/app
              readOnly: true
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-config
          configMap:
            name: app-config-v1
```

Những lựa chọn cần hiểu:

1. `immutable: true` khóa payload v1; `metadata.labels.config-version` chỉ phục vụ quan sát.
2. Container nhận `APP_MODE` qua `env.valueFrom.configMapKeyRef` và đọc file `/etc/app/settings.yaml` từ volume cùng ConfigMap v1.
3. `lab.example.com/config-version` nằm trong **Pod template annotation**, giúp truy vết phiên bản; không phải trường `immutable`.
4. Không cần Kubernetes API token trong container vì chương trình chỉ đọc env và volume.
5. `readOnlyRootFilesystem: true` không chặn đọc ConfigMap volume read-only; script chỉ in log và sleep.
6. Deployment `replicas: 1` vẫn có thể tạo thêm Pod trong rollout theo `maxSurge: 1`; cần đủ capacity để Pod mới sẵn sàng trước khi Pod cũ bị thay.

### 7.3. Kiểm tra và tạo bản v1

```bash
kubectl -n cm-version-lab apply --dry-run=server -f cm-v1-and-deployment.yaml
kubectl -n cm-version-lab apply -f cm-v1-and-deployment.yaml

kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s
kubectl -n cm-version-lab get configmaps,deployments,pods
kubectl -n cm-version-lab get configmap app-config-v1 \
  -o jsonpath='{.immutable}{"\n"}'

kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

Đầu ra kỳ vọng sau khi container chạy thành công:

```text
ENV_MODE=v1
Mounted configuration:
logLevel: info
featureBanner: "blue"
```

Đây là **kết quả minh họa**, chưa phải log đã chạy trên cluster của bạn. Nếu Pod `Pending` hoặc container chưa chạy, đọc `describe` và Events trước.

### 7.4. Kiểm chứng tính bất biến

Thử cập nhật đúng **dữ liệu** của `app-config-v1` trong namespace lab:

```bash
kubectl -n cm-version-lab patch configmap app-config-v1 \
  --type=merge -p '{"data":{"MODE":"changed-in-place"}}'
```

Kỳ vọng: API server **từ chối thay `data`** do ConfigMap đang bất biến. Lệnh có thể trả thông báo validation liên quan immutable; câu chữ chính xác tùy phiên bản Kubernetes.

Đọc lại để xác minh payload không bị đổi:

```bash
kubectl -n cm-version-lab get configmap app-config-v1 \
  -o jsonpath='{.data.MODE}{" immutable="}{.immutable}{"\n"}'
```

Giá trị vẫn phải là `v1` và `immutable=true` nếu object không bị chính sách hoặc thao tác khác thay thế. Đây là **lỗi được tạo cố ý** trong lab; không dùng cùng phép thử trên ConfigMap production.

### 7.5. Tạo ConfigMap phiên bản v2

Lưu thành `cm-v2.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v2
  labels:
    app: config-reader
    config-version: v2
immutable: true
data:
  MODE: "v2"
  settings.yaml: |
    logLevel: debug
    featureBanner: "green"
```

Tạo ConfigMap v2 **trước khi thay Pod template**:

```bash
kubectl -n cm-version-lab apply --dry-run=server -f cm-v2.yaml
kubectl -n cm-version-lab apply -f cm-v2.yaml

kubectl -n cm-version-lab get configmap \
  -l app=config-reader
```

Tại thời điểm này, Deployment vẫn tham chiếu `app-config-v1`, vì vậy **Pod hiện tại chưa có lý do tự chuyển sang v2**. Đây chính là điểm cần xác nhận: sự tồn tại của một ConfigMap mới không kích hoạt Deployment rollout.

### 7.6. Đổi tham chiếu từ v1 sang v2 và rollout

Trong hệ thống GitOps/CI, cách tốt nhất là sửa **manifest Deployment được quản lý trong Git** để thay **cả** `env` và `volume` sang `app-config-v2`, đồng thời cập nhật annotation phiên bản; sau đó dùng pipeline để apply.

Riêng trong bài lab, có thể thực hiện JSON Patch lên Deployment hiện có để quan sát ngay. Patch này giả định thứ tự container/volume/env **đúng như manifest mẫu**, không dùng nguyên trạng cho Deployment khác:

```bash
kubectl -n cm-version-lab patch deployment config-reader --type=json -p='[
  {
    "op": "replace",
    "path": "/spec/template/spec/containers/0/env/0/valueFrom/configMapKeyRef/name",
    "value": "app-config-v2"
  },
  {
    "op": "replace",
    "path": "/spec/template/spec/volumes/0/configMap/name",
    "value": "app-config-v2"
  },
  {
    "op": "replace",
    "path": "/spec/template/metadata/annotations/lab.example.com~1config-version",
    "value": "v2"
  }
]'
```

Đường JSON Patch sử dụng `~1` để biểu diễn ký tự `/` trong **tên annotation** `lab.example.com/config-version`. Patch đổi **ba tham chiếu** quan trọng một cách nhất quán. Trên shell khác nhau, quy tắc quoting có thể cần điều chỉnh; các ví dụ lệnh ở đây dùng cú pháp shell kiểu Bash.

Theo dõi:

```bash
kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab get replicasets -l app=config-reader -o wide
kubectl -n cm-version-lab get pods -l app=config-reader -o wide
kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

Kỳ vọng Pod mới đọc:

```text
ENV_MODE=v2
Mounted configuration:
logLevel: debug
featureBanner: "green"
```

Nếu rollout chưa hoàn tất, có thể vẫn tồn tại Pod v1 hoặc logs trộn trong quá trình chuyển đổi. Để xác minh chính xác phiên bản của từng Pod, xem Pod template hoặc lấy tên Pod mới từ ReplicaSet:

```bash
kubectl -n cm-version-lab get deployment config-reader \
  -o jsonpath='{.spec.template.spec.containers[0].env[0].valueFrom.configMapKeyRef.name}{"\n"}{.spec.template.spec.volumes[0].configMap.name}{"\n"}'

kubectl -n cm-version-lab describe deployment config-reader
```

Hai tên phải đều là `app-config-v2`. Nếu một nguồn còn v1, Pod có thể chứa **environment của v2 nhưng file của v1** hoặc ngược lại, gây lỗi rất khó phát hiện.

### 7.7. Rollback về cấu hình v1

Khi v2 gây lỗi và ConfigMap v1 vẫn còn:

```bash
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab rollout undo deployment/config-reader
kubectl -n cm-version-lab rollout status deployment/config-reader --timeout=180s

kubectl -n cm-version-lab get deployment config-reader \
  -o jsonpath='{.spec.template.spec.containers[0].env[0].valueFrom.configMapKeyRef.name}{"\n"}'
kubectl -n cm-version-lab logs deployment/config-reader --tail=12
```

Nếu revision lịch sử còn được Deployment lưu, rollback khôi phục Pod template tham chiếu `app-config-v1`; Pod mới lại nhận giá trị v1. **Đây là lợi ích chính của việc giữ ConfigMap bất biến theo tên phiên bản**.

Rollback bằng `rollout undo` **không** tự khôi phục một ConfigMap cũ đã bị xóa, không hoàn tác dữ liệu database và không thay đổi các resource khác ngoài Pod template được lưu. Nếu `revisionHistoryLimit` đã dọn lịch sử hoặc workload dùng quy trình release khác, phải khôi phục manifest phù hợp từ hệ thống nguồn sự thật.

### 7.8. Dọn dẹp lab

```bash
# Xóa workload trước, rồi mới xóa các nguồn cấu hình của riêng lab
kubectl -n cm-version-lab delete deployment config-reader
kubectl -n cm-version-lab delete configmap app-config-v1 app-config-v2
```

Chỉ xóa namespace khi **chính bạn đã tạo riêng namespace đó** và xác nhận không có tài nguyên/dữ liệu của người khác:

```bash
kubectl delete namespace cm-version-lab
```

Không thực hành xóa ConfigMap đang được Pod production tham chiếu; xóa resource có thể khiến Pod mới không thể khởi động, còn Pod đang chạy sử dụng mount/env không tự đồng bộ theo cách bạn kỳ vọng.

## 8. Quản lý vòng đời ConfigMap phiên bản bằng GitOps hoặc CI/CD

### 8.1. Cấu hình là một phần của release

Một release ứng dụng nên truy vết được:

| Thành phần | Cần ghi lại |
| --- | --- |
| Mã nguồn ứng dụng | Commit/tag được build |
| Image | Tên image **và digest** đã kiểm tra |
| ConfigMap | Tên phiên bản, hash hoặc nội dung từ manifest đã review |
| Secret | **Tham chiếu/phiên bản**, không ghi plaintext vào metadata hoặc changelog |
| Deployment | Pod template tham chiếu chính xác tới image và config |
| Rollout | Thời gian, người/hệ thống phê duyệt, readiness, metric kết quả |
| Rollback | Revision/template cũ, các object config/secret còn tồn tại và kế hoạch dữ liệu |

Để tránh “Git nói v1 nhưng cluster chạy v2”, chỉ sử dụng **một nguồn sự thật** cho manifest production, chuẩn hóa quyền thay đổi và kiểm tra drift thường xuyên. Với GitOps, nếu cố patch Deployment trực tiếp mà không sửa Git, controller GitOps có thể **đưa template về trạng thái trong repository** ở lần reconcile tiếp theo.

### 8.2. Cập nhật có tính thứ tự và tính bất đồng bộ

Kubernetes API chấp nhận nhiều đối tượng độc lập nhưng **không biến toàn bộ chuỗi tạo ConfigMap + Deployment + xác minh ứng dụng thành một giao dịch atomic duy nhất**. Một pipeline nên có các cổng:

```text
Validate v2
    ↓
Create ConfigMap v2 (immutable) ──> kiểm tra object tồn tại
    ↓
Apply Deployment template tham chiếu v2
    ↓
Wait rollout + readiness + log/metric/functional checks
    ├── PASS: xác nhận release, giữ v1 để rollback
    └── FAIL: rollback template về v1, kiểm tra khả năng phục vụ
    ↓
Sau thời gian giữ lại: dọn v1 nếu chắc chắn không còn cần
```

Nếu dùng Helm, Kustomize, Flux, Argo CD hoặc hệ thống tương tự, cần hiểu **thứ tự apply, cơ chế prune, hook, health check và ownership** của chính công cụ. Không mặc định controller sẽ đợi ConfigMap được tạo thành công trước khi tạo Pod trừ khi quy trình hoặc dependency đã được thiết kế/kiểm chứng.

### 8.3. Tránh dọn phiên bản cũ quá sớm

Xóa `app-config-v1` ngay khi Pod v2 vừa Ready có thể làm mất đường rollback nếu v1 còn được:

- ReplicaSet lịch sử tham chiếu để khôi phục Pod.
- Một Deployment khác, CronJob, Job hoặc Pod thủ công sử dụng.
- Pod đang được graceful shutdown hoặc chờ restart trên node không khỏe.
- Hệ thống DR/restore hoặc quy trình kiểm tra cần tái tạo trạng thái cũ.

Chính sách dọn dẹp nên dựa trên **tham chiếu thực tế + thời gian giữ lại + ràng buộc audit/DR**, không chỉ theo số lượng object hoặc tuổi. Việc dọn ConfigMap cũ không làm giảm mọi rủi ro bảo mật nếu cấu hình chứa dữ liệu nhạy cảm; cách khắc phục là không đặt dữ liệu nhạy cảm vào ConfigMap ngay từ đầu.

## 9. Bảo mật và quản trị cấu hình bất biến

**ConfigMap là dữ liệu không bí mật**, nhưng vẫn có thể mang thông tin nội bộ như địa chỉ service, feature flags, hostname và topology. Cần giới hạn người được xem/chỉnh/xóa phù hợp.

### 9.1. RBAC và quyền tác động

| Quyền/động tác | Rủi ro | Biện pháp |
| --- | --- | --- |
| `get/list/watch configmaps` | Lộ cấu hình, hostname hoặc cấu trúc hệ thống | Cấp đúng namespace/role |
| `create configmaps` | Tạo cấu hình không được kiểm duyệt | Review GitOps/admission policy |
| `update/patch configmaps` | Sửa cấu hình mutable, metadata hoặc thao tác nhầm | Phân quyền ít nhất cần thiết |
| `delete configmaps` | Xóa nguồn cấu hình còn đang dùng | Giới hạn quyền, quy trình prune/retention |
| `patch deployments` | Đổi sang cấu hình/image sai dù ConfigMap bất biến | Review Pod template, deployment guardrails |

`immutable: true` không biến ConfigMap thành object “không thể bị hủy” và không thay thế quyền `delete` hoặc các chính sách admission. Nếu cần bảo đảm chỉ CI/CD được tạo bản mới, hãy dùng RBAC cùng policy phù hợp và audit các thao tác.

### 9.2. Không trộn Secret vào ConfigMap để “đơn giản hóa version”

Ví dụ **không nên làm**:

```yaml
data:
  DATABASE_PASSWORD: "real-password-here"
immutable: true
```

Việc bất biến **không làm plaintext này trở nên bí mật**. Thay bằng Secret và công cụ quản lý credential phù hợp; cần thiết kế phiên bản/rotation Secret riêng vì quyền xem, cơ chế mã hóa, thời gian sống và log khác ConfigMap. Không tính/checksum theo cách vô tình đưa Secret hoặc dữ liệu gốc vào annotation/log.

### 9.3. Cấu hình hợp lệ không đồng nghĩa ứng dụng hoạt động

API server xác nhận `data` là các chuỗi hợp lệ nhưng **không hiểu toàn bộ schema riêng của ứng dụng**, ví dụ file `application.yaml` có field bị viết sai. Để phòng ngừa:

1. Lint/validate cấu hình bằng schema/kiểm thử của ứng dụng trong CI.
2. Kiểm tra tính tương thích config với image trong môi trường thử nghiệm.
3. Dùng startup/readiness probe phù hợp, không dùng liveness để giết liên tục một ứng dụng chờ dependency.
4. Quan sát thay đổi lỗi, latency và metric nghiệp vụ sau rollout.
5. Giữ đường rollback hoặc roll-forward được kiểm chứng.

## 10. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách xử lý |
| --- | --- | --- |
| `kubectl patch configmap` báo không sửa được payload | ConfigMap có `immutable: true` | Xem `.immutable`; tạo ConfigMap tên phiên bản mới |
| Không thể đặt lại `immutable: false` | Bất biến đã bật | Không thể revert trên cùng object; dùng object khác |
| Deployment apply thành công nhưng app vẫn dùng config cũ | Pod template chưa đổi hoặc env chỉ nạp lúc khởi chạy | So tên ref trong template, revision, Pod logs |
| File từ ConfigMap mutable thay đổi nhưng app chưa nhận | Kubelet đồng bộ trễ hoặc app không reload file | Kiểm tra mount, kubelet sync và cơ chế reload |
| File dùng `subPath` không đổi | Mount qua subPath không nhận cập nhật ConfigMap tự động | Tạo Pod mới hoặc thiết kế mount lại |
| Pod `CreateContainerConfigError` | Thiếu ConfigMap/key cho `env`, namespace sai | `kubectl describe pod` và xác minh nguồn/key |
| Pod bị kẹt mount/`FailedMount` | ConfigMap volume không tồn tại hoặc kubelet không lấy được | Đọc Events, tên/namespace, node và API |
| Rollout v2 không Ready | Config schema sai, image/volume/path/probe/resource lỗi | Xem Deployment conditions, Pod Events và logs |
| `rollout undo` xong vẫn không chạy | ConfigMap v1 bị xóa, revision không còn hoặc DB đã đổi | Khôi phục nguồn config/manifest đúng và kiểm tra dữ liệu |
| Kustomize sinh hash khác mỗi lần ngoài dự kiến | Đầu vào hoặc generator options thay đổi | So output `kubectl kustomize` và dữ liệu render |
| ConfigMap mới bị GitOps xóa | Prune/ownership không phù hợp với vòng đời release | Kiểm tra ownership, sync policy, giữ bản rollback |
| Có Pod v1 và v2 cùng lúc | RollingUpdate đang trong giai đoạn chuyển đổi | Xem ReplicaSet, readiness và thời gian hội tụ |
| Người dùng đã xóa/tạo lại cùng tên nhưng Pod không nhận dữ liệu mới | Kubelet cache/watch immutable và volume mount cũ | Tạo version mới, đổi Pod template, recreate Pods an toàn |
| `Forbidden` khi get/patch/delete ConfigMap | RBAC/admission policy | Kiểm tra quyền, namespace, yêu cầu chủ sở hữu cấp quyền phù hợp |

### 10.1. Quy trình điều tra theo tầng

```bash
# 1. Đúng cluster và namespace?
kubectl config current-context
kubectl -n cm-version-lab get configmaps

# 2. ConfigMap thực sự immutable và mang dữ liệu nào?
kubectl -n cm-version-lab get configmap app-config-v2 \
  -o jsonpath='{.metadata.name}{" immutable="}{.immutable}{"\n"}'

# 3. Deployment tham chiếu config nào?
kubectl -n cm-version-lab get deployment config-reader -o yaml
kubectl -n cm-version-lab rollout history deployment/config-reader
kubectl -n cm-version-lab get replicasets -l app=config-reader

# 4. Pod mới có được tạo và sẵn sàng không?
kubectl -n cm-version-lab get pods -l app=config-reader -o wide
kubectl -n cm-version-lab describe deployment config-reader
kubectl -n cm-version-lab get events \
  --sort-by=.metadata.creationTimestamp

# 5. Nếu container chạy, kiểm tra log ứng dụng không nhạy cảm
kubectl -n cm-version-lab logs deployment/config-reader --tail=30
```

Lệnh `get deployment -o yaml` có thể chứa các tham chiếu config và metadata nội bộ; kiểm tra trước khi chia sẻ ra ngoài tổ chức. Nếu thiếu quyền xem ConfigMap, cần phân biệt `Forbidden` với `NotFound` và nhờ người có trách nhiệm kiểm chứng, không suy đoán nguồn đã biến mất.

### 10.2. Ba tình huống cần phân tích

**Tình huống A — Nhóm A sửa `LOG_LEVEL` trong ConfigMap immutable và API từ chối.** Đây là hành vi đúng: payload v1 đã bị khóa. Tạo v2, cập nhật mọi tham chiếu, rollout Deployment và giữ v1 để rollback.

**Tình huống B — ConfigMap mutable mount ở `/etc/app/config.yaml` đã thay nhưng ứng dụng vẫn log mức cũ.** Có thể kubelet chưa đồng bộ hoặc ứng dụng chỉ đọc file lúc startup; nếu dùng `subPath` thì mount không nhận bản cập nhật. Xác minh loại mount và cơ chế reload trước khi quyết định restart.

**Tình huống C — Rollback Deployment về v1 nhưng Pod báo ConfigMap not found.** Pipeline đã prune/xóa `app-config-v1`. Bản Pod template cũ không tự chứa payload ConfigMap nên rollback chỉ sửa tham chiếu, không phục hồi nguồn dữ liệu. Khôi phục đúng object v1 từ release artifact đáng tin cậy hoặc xử lý roll-forward, sau đó sửa retention policy.

## 11. Checklist thiết kế ConfigMap bất biến cho production

1. **Tách rõ config không nhạy cảm khỏi Secret:** không đưa credential vào ConfigMap hoặc annotation.
2. **Quyết định chiến lược tên:** version có quản lý hoặc content hash có thể tái lập; tránh ghi đè tên cũ.
3. **Tạo ConfigMap bất biến ngay từ đầu:** `immutable: true` ở cấp gốc; kiểm tra bằng API sau apply.
4. **Đồng bộ mọi reference:** env, envFrom, volume, init container và các workload khác phải cùng tham chiếu version dự kiến.
5. **Dùng manifest/Git là nguồn sự thật:** review, lint, policy và validation trước khi deploy; tránh patch tay production.
6. **Tạo nguồn trước workload:** đảm bảo resource v2 tồn tại, rồi cập nhật Pod template và theo dõi rollout.
7. **Kiểm chứng thực chất:** Pod Ready, giá trị version thực tế, log, metric và hành vi nghiệp vụ.
8. **Lên kế hoạch khi nhiều replica cùng tồn tại:** RollingUpdate có thể cho v1 và v2 cùng chạy tạm thời; hai cấu hình cần tương thích trong giai đoạn chuyển đổi.
9. **Giữ lịch sử để rollback:** không prune ConfigMap v1 khi ReplicaSet/release cũ còn cần; xác định retention rõ.
10. **Tách rollback app khỏi rollback dữ liệu:** thay Pod template không hoàn tác DB migration hoặc side effect bên ngoài.
11. **Giới hạn RBAC và kiểm soát delete:** bất biến bảo vệ payload, không bảo vệ việc xóa/tạo lại.
12. **Theo dõi drift và chi phí vận hành:** số ConfigMap phiên bản, tham chiếu còn hoạt động, API storage, process cleanup và chất lượng rollout.

## 12. Câu hỏi tự kiểm tra

1. `immutable: true` được đặt ở đâu trong cấu trúc ConfigMap? Nếu không khai báo thì object có bất biến mặc định không?
2. Khi ConfigMap đã immutable, người dùng có thể sửa `data`, đổi `immutable` về false hoặc thay metadata annotation không?
3. Vì sao xóa rồi tạo lại ConfigMap immutable cùng tên không phải chiến lược cập nhật an toàn cho Pod hiện hữu?
4. Biến môi trường lấy từ ConfigMap mutable có tự thay khi `data` đổi không? Volume ConfigMap mount cả thư mục có cơ chế khác gì?
5. Với ConfigMap được mount qua `subPath`, dữ liệu mutable thay đổi có được cập nhật tự động không?
6. Tạo `app-config-v2` có tự làm Deployment đang tham chiếu `app-config-v1` rollout không? Cần thay điều gì?
7. Tại sao một Pod có thể đọc env của v2 nhưng file từ v1 sau một thay đổi thiếu nhất quán?
8. Kustomize `configMapGenerator` giúp quản lý tên theo nội dung như thế nào? Nó có mặc định biến ConfigMap thành immutable theo API không?
9. Checksum annotation trong Pod template có ích gì với ConfigMap mutable? Nó có thay thế hoàn toàn việc version hóa không?
10. Rollback Deployment về revision cũ có khôi phục payload của ConfigMap đã bị xóa hay không?
11. Nếu `rollout status` thành công nhưng ứng dụng xử lý sai vì schema `application.yaml` không tương thích, Kubernetes đã kiểm tra những gì và còn thiếu gì?
12. Khi nào có thể xóa phiên bản ConfigMap cũ, và cần xem những tham chiếu/điều kiện nào trước?

**Gợi ý trả lời:** (1) Ở cấp gốc, mặc định mutable. (2) Không sửa data/binaryData hoặc hủy immutable; metadata phù hợp có thể đổi theo quyền/policy. (3) Pod cũ có thể giữ dữ liệu/mount và kubelet không theo dõi thay đổi của object immutable như mutable; nên tạo tên khác và Pod mới. (4) Env không đổi trong container đang chạy; volume mutable có thể đồng bộ file với độ trễ và app phải đọc lại. (5) Không. (6) Không; phải đổi ref trong `spec.template` rồi rollout. (7) Chỉ một trong các ref env/volume được cập nhật. (8) Sinh tên suffix hash và chỉnh các ref được nhận diện; không mặc định đánh dấu `immutable: true`. (9) Kích hoạt rollout khi checksum đổi; vẫn có rủi ro snapshot mutable. (10) Không. (11) Chỉ schema/admission/Pod health theo cấu hình, không tự hiểu toàn bộ schema nghiệp vụ. (12) Khi không còn Pod/workload tham chiếu, hết cửa sổ rollback/DR và đã kiểm tra retention/ownership.

**Ghi nhớ:** **ConfigMap bất biến khóa payload của một phiên bản, còn Deployment rollout quyết định Pod sẽ dùng phiên bản nào.** Quy trình an toàn là **tạo ConfigMap mới có tên version/hash → cập nhật đầy đủ tham chiếu trong Pod template → rollout và xác minh → giữ bản cũ cho rollback → dọn có kiểm soát**. Tính bất biến chỉ phát huy hết tác dụng khi đi cùng quản lý phiên bản, kiểm soát quyền và quy trình phát hành có thể tái lập.
