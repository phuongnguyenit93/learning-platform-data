# Downward API để cung cấp metadata cùng thông tin tài nguyên cho container

## Mục tiêu bài học

Trong Kubernetes, ứng dụng chạy trong container đôi khi cần biết chính **Pod đang chứa mình**: tên Pod để gắn vào log, namespace để phân biệt môi trường, nhãn phiên bản để mô tả release, hoặc CPU/memory request và limit để tự điều chỉnh một số tham số vận hành. Nếu phải viết cứng tất cả giá trị này vào image, mỗi lần tạo Pod mới hoặc đổi môi trường lại cần chỉnh cấu hình.

**Downward API** cung cấp một cơ chế đưa **một tập thông tin của Pod và tài nguyên container** vào bên trong container bằng **biến môi trường** hoặc **tệp được mount từ volume**, mà ứng dụng không phải tự gọi Kubernetes API server để đọc các thông tin ấy.

Sau bài này, bạn có thể:

- Giải thích Downward API là gì, ai cung cấp dữ liệu và vì sao nó phù hợp với tư duy trạng thái mong muốn của Kubernetes.
- Dùng `env.valueFrom.fieldRef` để truyền tên, namespace, UID, địa chỉ IP, Node và một label/annotation cụ thể.
- Dùng `env.valueFrom.resourceFieldRef` để đưa CPU/memory requests và limits vào container theo đơn vị thích hợp.
- Khai báo volume `downwardAPI` để cung cấp metadata dưới dạng tệp; biết khi nào cần `containerName` trong `resourceFieldRef`.
- Phân biệt biến môi trường được xác định khi container khởi chạy và tệp metadata có thể được kubelet cập nhật theo thời gian.
- Chỉ ra giới hạn về các trường được hỗ trợ, quyền truy cập, bí mật, độ trễ cập nhật và tình huống Pod có nhiều container.
- Thực hành triển khai Pod, quan sát giá trị, sửa label/annotation và chẩn đoán tình huống sai lệch.
- Áp dụng Downward API an toàn khi triển khai, cập nhật, giám sát và xử lý sự cố workload trên cluster.

**Phạm vi:** Bài nằm trong chương *Pod và container* của module Kubernetes. Downward API là kiến thức nền gắn với Pod, Deployment, Service, networking, scheduling, tài nguyên, RBAC và autoscaling; nó không thay thế API đầy đủ, hệ thống cấu hình ứng dụng hoặc cơ chế giám sát.

## 1. Bài toán: ứng dụng muốn biết môi trường chạy của chính mình

Giả sử Deployment `orders-api` có ba Pod:

```text
orders-api-7f6c8dfc76-bq4m2
orders-api-7f6c8dfc76-j9r7x
orders-api-7f6c8dfc76-pn82v
```

Ba Pod cùng chạy image ứng dụng nhưng có **tên Pod, UID, IP và có thể Node khác nhau**. Khi thu thập log, nhóm vận hành muốn biết bản ghi đến từ Pod nào. Đồng thời, ứng dụng có thể dùng `app.kubernetes.io/version` để ghi phiên bản release vào thông tin chẩn đoán, hoặc đọc memory limit để chọn cấu hình cache.

Cách dễ nghĩ đến là đặt các giá trị ở file cấu hình hoặc trong image, nhưng có vấn đề:

1. Tên/UID/IP Pod chỉ được xác định khi Pod được tạo hoặc được cấp phát tài nguyên.
2. Node chạy Pod do scheduler lựa chọn, không thể chắc chắn từ lúc build image.
3. Dùng cùng một image cho dev, staging và production là cách phát hành dễ tái tạo hơn so với build lại image cho mỗi môi trường.
4. Mỗi container của một Pod có thể có **requests/limits khác nhau**, nên không nên giả định một giá trị chung cho toàn Pod.

Downward API giải quyết **việc chuyển các trường hỗ trợ từ thông tin mà Kubernetes đã biết vào container**. Nó không tự khám phá database, không cấp bí mật và không biến một container thành Kubernetes API client.

## 2. Downward API nằm ở đâu trong kiến trúc cluster?

Downward API là khả năng của Kubernetes để **phơi bày một số trường của đối tượng Pod hoặc thông tin tài nguyên của container cho chính container đó**. Trước khi chạy container, kubelet trên Node tiếp nhận PodSpec đã được API server chấp nhận, cùng các dữ liệu liên quan. Kubelet phối hợp runtime tạo môi trường container, đưa giá trị Downward API vào biến môi trường hoặc duy trì tệp trong volume.

```mermaid
flowchart LR
    U["Manifest Pod / Deployment<br/>fieldRef, resourceFieldRef,<br/>downwardAPI volume"] --> A["kube-apiserver<br/>Lưu PodSpec và metadata"]
    A --> S["Scheduler chọn Node<br/>nếu Pod chưa được gán"]
    S --> K["kubelet trên Node<br/>Đồng bộ PodSpec"]
    K --> E["Biến môi trường<br/>được thiết lập khi tạo container"]
    K --> V["Downward API volume<br/>các tệp metadata/tài nguyên"]
    E --> C["Ứng dụng trong container"]
    V --> C
    K --> R["Container runtime qua CRI"]
    R --> C
```

Sơ đồ minh họa luồng logic; thực tế API server, scheduler, kubelet và runtime hoạt động bất đồng bộ. Điều quan trọng:

- **API server** lưu Pod object và metadata; không trực tiếp điền biến môi trường vào tiến trình trong container.
- **Scheduler** gán Node cho Pod khi cần; ví dụ `spec.nodeName` trở nên có ý nghĩa sau bước scheduling.
- **Kubelet** trên Node là thành phần đưa các giá trị Downward API vào môi trường/container volume và quản lý cập nhật volume tương ứng.
- **Ứng dụng** đọc biến môi trường hoặc tệp bình thường, không cần credential gọi Kubernetes API để lấy tập dữ liệu Downward API này.

### 2.1. Vì sao gọi là “downward”?

Theo cách nhìn của Pod:

```text
Kubernetes API / Pod metadata và PodSpec
                 |
                 | Downward API
                 v
      Container của chính Pod đó
                 |
                 v
     Biến môi trường hoặc tệp
```

Dữ liệu đi từ lớp điều phối **xuống** tiến trình ứng dụng. Nó khác hướng ứng dụng gọi **lên** Kubernetes API bằng client library, HTTP hoặc `kubectl` để xem các đối tượng trong cluster.

### 2.2. Downward API không phải một Service API mới

Không cần tạo một Service tên “downward-api”, không cần cài một Deployment bổ sung và không cần mở cổng HTTP để dùng các trường hỗ trợ. Bạn khai báo trực tiếp trong **PodSpec**.

Người dùng thường tiếp cận Downward API qua hai dạng:

| Dạng | Chỗ khai báo | Ứng dụng đọc bằng gì? | Tính chất chính |
|---|---|---|---|
| **Environment variables** | `containers[].env[].valueFrom.fieldRef` hoặc `resourceFieldRef` | Biến môi trường của process | Giá trị được xác định khi container khởi chạy; không cập nhật động trong tiến trình đang chạy |
| **Downward API volume** | `spec.volumes[].downwardAPI.items` và `containers[].volumeMounts` | Tệp trong filesystem container | Một số tệp phản ánh thay đổi metadata theo vòng đồng bộ kubelet; không phải cập nhật tức thời |

Chọn dạng nào dựa trên cách ứng dụng tiêu thụ dữ liệu và yêu cầu cập nhật của dữ liệu đó, không dựa vào việc cách nào “hiện đại” hơn.

## 3. Hai kiểu tham chiếu dữ liệu: fieldRef và resourceFieldRef

### 3.1. fieldRef: đọc trường thuộc Pod

`fieldRef` chỉ đến một trường được hỗ trợ từ Pod object. Ví dụ:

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
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
```

Khi container được tạo, Kubernetes điền giá trị tương ứng vào `POD_NAME`, `POD_NAMESPACE` và `NODE_NAME`. Các giá trị này là **chuỗi** trong môi trường process.

Một số trường phổ biến có thể lấy bằng `fieldRef` trong **biến môi trường**:

| fieldPath | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `metadata.name` | Tên Pod | Log, correlation, hiển thị instance |
| `metadata.namespace` | Namespace của Pod | Phân nhóm môi trường/quy trình |
| `metadata.uid` | UID của Pod | Nhận diện một vòng đời Pod cụ thể |
| `metadata.labels['app.kubernetes.io/name']` | Giá trị một label cụ thể | Nhận diện ứng dụng |
| `metadata.annotations['example.com/revision']` | Giá trị một annotation cụ thể | Tham chiếu revision, thông tin không bí mật |
| `spec.nodeName` | Node được gán cho Pod | Chẩn đoán phân bố workload |
| `spec.serviceAccountName` | Tên ServiceAccount của Pod | Quan sát cấu hình danh tính Pod |
| `status.hostIP` | Địa chỉ IP của Node theo trạng thái Pod | Trường hợp cần quan sát host IP |
| `status.podIP` | Địa chỉ IP Pod được cấp | Log/chẩn đoán kết nối nội bộ |
| `status.podIPs` | Danh sách địa chỉ IP Pod, khi được hỗ trợ | Môi trường có nhiều địa chỉ IP |

Danh sách này mô tả các trường thông dụng, không có nghĩa mọi trường từ `status` hay `spec` đều truy cập được. Các trường IP phụ thuộc quá trình gán mạng và phiên bản/cấu hình cluster. Nếu không có giá trị hợp lệ tại thời điểm xử lý, không được giả định kết quả luôn là một IP sẵn sàng.

**Lưu ý cú pháp:** khi chọn một label hoặc annotation đơn lẻ, sử dụng dạng `metadata.labels['<key>']` hoặc `metadata.annotations['<key>']` trong `fieldPath`. Dấu ngoặc vuông và dấu nháy đơn là một phần của đường dẫn trường.

Ví dụ:

```yaml
env:
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: RELEASE_REVISION
    valueFrom:
      fieldRef:
        fieldPath: metadata.annotations['example.com/revision']
```

Muốn đọc **toàn bộ** label và annotation dưới dạng tệp, bạn có thể sử dụng Downward API volume; không nên suy ra `fieldPath: metadata.labels` hợp lệ ở mọi ngữ cảnh.

### 3.2. resourceFieldRef: đọc tài nguyên của container

`resourceFieldRef` tham chiếu các giá trị **requests/limits** được khai báo cho container, chẳng hạn CPU và memory:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 256Mi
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

Với cấu hình trên, `CPU_REQUEST_MILLICORES` thường có chuỗi `"100"`, còn `MEMORY_LIMIT_MIB` có chuỗi `"256"`. Không nên hiểu các giá trị này là metric **CPU/RAM đang được sử dụng**.

Các loại resource thường dùng trong ví dụ:

| Resource field | Mô tả | Ví dụ giá trị manifest |
|---|---|---|
| `requests.cpu` | CPU được container yêu cầu phục vụ scheduling/quản trị tài nguyên | `100m` |
| `limits.cpu` | Giới hạn CPU của container | `500m` |
| `requests.memory` | Memory request | `64Mi` |
| `limits.memory` | Memory limit | `256Mi` |
| `requests.ephemeral-storage` | Yêu cầu ephemeral storage, khi được cấu hình/hỗ trợ | `128Mi` |
| `limits.ephemeral-storage` | Giới hạn ephemeral storage, khi được cấu hình/hỗ trợ | `1Gi` |

Kubernetes có thể hỗ trợ những resource khác như huge pages tùy ngữ cảnh và phiên bản; khi dùng trường ít phổ biến, cần kiểm tra schema/API hỗ trợ tại cluster đích. Trong bài lab, ta dùng các trường CPU/memory rõ ràng để dễ kiểm chứng.

### 3.3. divisor là gì?

`divisor` xác định **đơn vị biểu diễn** giá trị tài nguyên đưa vào biến/tệp:

| Cấu hình | Giá trị gốc | divisor | Giá trị chuỗi dự kiến |
|---|---:|---:|---:|
| `requests.cpu` | `100m` | `1m` | `"100"` |
| `limits.cpu` | `500m` | `1m` | `"500"` |
| `requests.memory` | `64Mi` | `1Mi` | `"64"` |
| `limits.memory` | `256Mi` | `1Mi` | `"256"` |

CPU có thể được diễn đạt theo core hoặc millicore; memory thường dùng byte, Ki, Mi, Gi. Hãy **đặt tên biến chứa đơn vị** (ví dụ `CPU_LIMIT_MILLICORES`, `MEMORY_LIMIT_MIB`) để tránh ứng dụng hiểu sai.

Kết quả thực tế có quy tắc chuyển đổi và làm tròn theo Kubernetes; nếu dùng divisor không chia hết hay tài nguyên quá nhỏ, tránh viết logic phụ thuộc vào số thập phân mà bạn tự giả định. Khi cần điều khiển độ song song hoặc cache, ứng dụng nên parse chuỗi và có giá trị fallback hợp lý.

### 3.4. Vì sao không nên dựa vào request/limit mặc định?

Namespace có thể áp dụng `LimitRange` để mặc định request/limit; PodSpec có thể được admission biến đổi trước khi Pod chạy. Một số trường hợp không khai báo limit nhưng truy xuất bằng Downward API có thể đưa ra giá trị mặc định từ tài nguyên khả dụng của Node thay vì “không giới hạn”.

Vì thế, nếu logic ứng dụng cần một con số tài nguyên, hãy **khai báo requests/limits chủ đích**, kiểm tra Pod thực sau admission và không dùng Downward API làm cách duy nhất đánh giá khả năng sử dụng CPU/RAM. Việc một con số có thể đọc được không bảo đảm Node không gặp áp lực hoặc ứng dụng có quyền sử dụng tương đương ở mọi thời điểm.

## 4. Cách 1 — Truyền Downward API qua biến môi trường

Giả sử một worker cần đưa các trường sau vào log:

```text
pod=orders-api-... namespace=orders-staging
node=worker-a version=2.4.1 cpu_request_m=100
```

Ta có thể định nghĩa trong phần `spec.containers[].env`:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
  - name: APP_VERSION
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels['app.kubernetes.io/version']
  - name: CPU_REQUEST_MILLICORES
    valueFrom:
      resourceFieldRef:
        resource: requests.cpu
        divisor: 1m
```

### 4.1. Ứng dụng dùng thế nào?

Tại container Linux, biến môi trường có thể được đọc trong shell:

```sh
printf 'pod=%s namespace=%s uid=%s\n' \
  "$POD_NAME" "$POD_NAMESPACE" "$POD_UID"
printf 'node=%s ip=%s appVersion=%s\n' \
  "$NODE_NAME" "$POD_IP" "$APP_VERSION"
printf 'cpuRequestMillicores=%s\n' "$CPU_REQUEST_MILLICORES"
```

Trong Java:

```java
String podName = System.getenv("POD_NAME");
String namespace = System.getenv("POD_NAMESPACE");
String appVersion = System.getenv("APP_VERSION");
String cpuRequest = System.getenv("CPU_REQUEST_MILLICORES");

// Không giả định giá trị luôn tồn tại hoặc hợp lệ.
int cpuRequestMillicores = 100; // Fallback có chủ đích
if (cpuRequest != null && !cpuRequest.isBlank()) {
    try {
        cpuRequestMillicores = Integer.parseInt(cpuRequest);
    } catch (NumberFormatException ignored) {
        // Ghi log cảnh báo phù hợp và tiếp tục với fallback.
    }
}
```

Mã chỉ minh họa cách truy xuất cấu hình; trong ứng dụng thực nên đưa các biến vào đối tượng cấu hình có validation, không in thông tin nhạy cảm ra log.

### 4.2. Dễ tích hợp nhưng không thay đổi khi process đang chạy

Khi label `app.kubernetes.io/version` của Pod thay đổi từ `1.0.0` sang `1.0.1`, biến `APP_VERSION` **trong container đang chạy không được Kubernetes cập nhật tức thời**. Process giữ snapshot môi trường lúc khởi động.

Nếu container được tạo lại/restart, kubelet có thể xây dựng lại môi trường dựa trên thông tin hiện hành; nhưng **không nên thiết kế hệ thống mong chờ phải restart chỉ để đọc một label thay đổi liên tục**. Khi cần phản ánh metadata mới trong ứng dụng đang chạy, xem Downward API volume và chiến lược đọc lại tệp.

### 4.3. Không phải mọi trường thuộc Pod đều được hỗ trợ

Đây không phải bộ máy truy vấn JSONPath tự do. Ví dụ, bạn không thể mặc định đặt:

```yaml
# KHÔNG dùng các fieldPath tùy ý như ví dụ này:
fieldPath: status.phase
# Hoặc:
fieldPath: spec.containers[0].image
```

Các đường dẫn trên không phải tập trường Downward API thông dụng được bảo đảm hỗ trợ. Nếu muốn quan sát trạng thái Pod, hình ảnh container đang chạy hoặc tài nguyên của **Pod khác**, hãy sử dụng Kubernetes API, giám sát hoặc cơ chế cấu hình phù hợp, với quyền hạn tương ứng.

## 5. Cách 2 — Truyền Downward API qua tệp trong volume

Ứng dụng có thể đọc một hoặc nhiều tệp tại đường dẫn mount, ví dụ `/etc/podinfo/name`, `/etc/podinfo/labels` hoặc `/etc/podinfo/memory-limit-mib`.

Một cấu hình đơn giản:

```yaml
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: podinfo
          mountPath: /etc/podinfo
          readOnly: true
  volumes:
    - name: podinfo
      downwardAPI:
        items:
          - path: pod-name
            fieldRef:
              fieldPath: metadata.name
          - path: labels
            fieldRef:
              fieldPath: metadata.labels
          - path: annotations
            fieldRef:
              fieldPath: metadata.annotations
```

Đoạn trên chỉ là phần `spec` của Pod minh họa, không phải manifest hoàn chỉnh. Các mục `path` xác định tên tệp **bên trong volume**, không phải đường dẫn tùy ý tới filesystem Node.

### 5.1. Dữ liệu label và annotation được biểu diễn ra sao?

Tệp `labels` thường trình bày các cặp label theo kiểu từng dòng, chẳng hạn:

```text
app.kubernetes.io/name="metadata-reader"
app.kubernetes.io/version="1.0.0"
example.com/environment="lab"
```

Đây là **ví dụ dạng nội dung**, không phải YAML hoặc JSON. Thứ tự dòng/label không nên được coi là hợp đồng API ổn định. Nếu ứng dụng đọc, cần parse theo định dạng thực tế và tránh dựa vào dòng số 1, dòng số 2.

Tệp `annotations` tương tự chứa thông tin annotation. Tránh đưa bí mật vào annotation và giả định chúng được che giấu: ứng dụng có quyền đọc mount sẽ thấy nội dung.

### 5.2. Tệp metadata có thể được cập nhật

Khác với biến môi trường, nội dung tệp của Downward API volume cho những trường như **labels/annotations** có thể được kubelet làm mới sau khi metadata Pod thay đổi. Việc cập nhật **không đồng bộ, không tức thời**; ứng dụng cần đọc lại tệp hoặc theo dõi thay đổi theo cách phù hợp.

Ví dụ:

```text
T0: label app.kubernetes.io/version = 1.0.0
    -> /etc/podinfo/labels phản ánh 1.0.0

T1: API server nhận thay đổi label thành 1.0.1

T2: kubelet quan sát và đồng bộ lại volume
    -> /etc/podinfo/labels phản ánh 1.0.1

Trong container còn đang chạy:
    Biến môi trường APP_VERSION có thể vẫn là 1.0.0
```

Không có SLA “phải cập nhật đúng sau một giây” mặc định; độ trễ phụ thuộc vòng đồng bộ/cơ chế theo dõi của kubelet và điều kiện Node.

### 5.3. Bẫy subPath: không nhận cập nhật Downward API volume

Nếu mount **một tệp** từ Downward API volume bằng `subPath`, container thường **không nhận các cập nhật tệp** mà kubelet công bố sau này. Vì vậy, với dữ liệu bạn muốn đọc lại khi label/annotation đổi, nên mount **thư mục volume** như `/etc/podinfo` thay vì dùng `subPath` tới một file.

Thêm một lưu ý triển khai: Kubernetes có thể làm mới nội dung volume bằng cách thay đổi liên kết/tệp được quản lý. Nếu ứng dụng mở file descriptor một lần rồi giữ mãi, nó có thể tiếp tục đọc dữ liệu cũ; cách đơn giản là **mở lại đường dẫn tệp mỗi lần đọc**.

### 5.4. resourceFieldRef trong volume cần xác định container nào

Pod có thể có nhiều container với requests/limits khác nhau. Khi khai báo `resourceFieldRef` trong item của downwardAPI volume, bạn phải xác định **containerName** để kubelet biết cần lấy tài nguyên của container nào:

```yaml
volumes:
  - name: podinfo
    downwardAPI:
      items:
        - path: cpu-limit-millicores
          resourceFieldRef:
            containerName: app
            resource: limits.cpu
            divisor: 1m
        - path: memory-request-mib
          resourceFieldRef:
            containerName: app
            resource: requests.memory
            divisor: 1Mi
```

Ngược lại, khi đặt `resourceFieldRef` trong `env` của **một container**, kubelet có thể suy ra chính container chứa biến đó nếu không chỉ định `containerName`. Luôn kiểm tra tên thực tế trong `spec.containers[].name`; tên sai có thể khiến Pod bị từ chối hoặc không thiết lập môi trường đúng.

Về bản chất, Downward API đưa **resource specification** vào ứng dụng. Nếu cluster hỗ trợ in-place Pod resize, hành vi cập nhật giá trị tài nguyên sau resize cần được kiểm tra theo tính năng/phiên bản và cơ chế env/volume; đừng coi mọi giá trị đã tiêm vào process đều tự thay đổi.

## 6. So sánh hai phương thức trong những tình huống thực tế

| Câu hỏi | Environment variables | Downward API volume |
|---|---|---|
| Có cần sửa code để gọi API server? | Không | Không |
| Cần khai báo ở đâu? | `containers[].env[]` | `volumes[].downwardAPI.items[]` và `volumeMounts[]` |
| Đọc trong shell/Java | `$POD_NAME`, `System.getenv` | Đọc tệp tại mount path |
| Truy cập một label cụ thể | `fieldRef` với `metadata.labels['key']` | Thường xuất toàn bộ `metadata.labels` vào tệp |
| Truy cập resource của container | `resourceFieldRef` trong container | `resourceFieldRef` kèm `containerName` |
| Phản ánh label/annotation được sửa khi container còn chạy | **Không**, env là snapshot tại lúc khởi chạy | **Có thể**, kubelet cập nhật tệp theo chu kỳ/cơ chế đồng bộ |
| Rủi ro ứng dụng giữ giá trị cũ | Tiến trình không tự thay đổi env | Có nếu dùng `subPath` hoặc không mở lại tệp |
| Có phải cơ chế lưu bí mật? | Không | Không |
| Có tự nhận quyền Kubernetes API? | Không | Không |

**Gợi ý lựa chọn:** Pod name, namespace hoặc Node name thường phù hợp với biến môi trường vì ít thay đổi trong vòng đời Pod. Label/annotation cần quan sát thay đổi khi container còn chạy phù hợp hơn với volume. Với logic sử dụng CPU/memory, cần phân biệt thông số request/limit với mức sử dụng thực tế.

## 7. Bài thực hành hoàn chỉnh: Pod tự đọc metadata và tài nguyên

Ta sẽ tạo một Pod độc lập tên `metadata-reader` trong Namespace `downward-demo`. Container BusyBox duy trì tiến trình để dễ `kubectl exec`. Các trường sẽ được truyền bằng **cả hai cách** để so sánh sau khi sửa metadata.

### 7.1. Điều kiện và an toàn trước khi chạy

Chỉ dùng một **cluster lab** bạn sở hữu, ví dụ kind; cần:

- `kubectl`, `kind` và một container engine phù hợp nếu muốn tạo cluster local.
- Quyền tạo Namespace và Pod trong cluster lab.
- Node có đủ CPU/RAM cho Pod nhỏ và registry có image `busybox:1.36`.
- Xác nhận Kubernetes context trước khi tạo/xóa đối tượng.

Ví dụ dùng cluster kind tên `downward-lab`, tương ứng context thường là `kind-downward-lab`. Nếu đã có lab riêng, đổi **toàn bộ** tên context trong lệnh cho phù hợp; không chạy vào cluster production.

```bash
kubectl version --client
kind version
kind get clusters

# Chỉ tạo nếu chưa có cluster tên downward-lab do người khác sử dụng
kind create cluster --name downward-lab

kubectl --context kind-downward-lab cluster-info
kubectl --context kind-downward-lab get nodes -o wide
```

Kiểm tra namespace dự kiến:

```bash
kubectl --context kind-downward-lab get namespace downward-demo
```

Nếu báo NotFound và cluster thực sự là lab của bạn, tạo:

```bash
kubectl --context kind-downward-lab create namespace downward-demo
```

Nếu namespace đã tồn tại và có tài nguyên không thuộc bạn, hãy chọn một tên riêng khác và thay lại manifest/lệnh; không ghi đè để “chạy được bài”.

### 7.2. Manifest `pod-downward.yaml`

Lưu toàn bộ nội dung sau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: metadata-reader
  namespace: downward-demo
  labels:
    app.kubernetes.io/name: metadata-reader
    app.kubernetes.io/version: "1.0.0"
    example.com/environment: lab
    example.com/owner-team: platform-learning
  annotations:
    example.com/revision: release-001
spec:
  # Pod không cần gọi Kubernetes API để dùng Downward API.
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "metadata-reader started"
          printf 'pod=%s ns=%s uid=%s node=%s podIP=%s\n' \
            "$POD_NAME" "$POD_NAMESPACE" "$POD_UID" "$NODE_NAME" "$POD_IP"
          printf 'version=%s revision=%s\n' \
            "$APP_VERSION" "$RELEASE_REVISION"
          printf 'cpu_request_m=%s memory_limit_mib=%s\n' \
            "$CPU_REQUEST_MILLICORES" "$MEMORY_LIMIT_MIB"
          while true; do sleep 30; done
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: POD_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
        - name: POD_UID
          valueFrom:
            fieldRef:
              fieldPath: metadata.uid
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        - name: POD_IP
          valueFrom:
            fieldRef:
              fieldPath: status.podIP
        - name: SERVICE_ACCOUNT_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.serviceAccountName
        - name: APP_VERSION
          valueFrom:
            fieldRef:
              fieldPath: metadata.labels['app.kubernetes.io/version']
        - name: RELEASE_REVISION
          valueFrom:
            fieldRef:
              fieldPath: metadata.annotations['example.com/revision']
        - name: CPU_REQUEST_MILLICORES
          valueFrom:
            resourceFieldRef:
              resource: requests.cpu
              divisor: 1m
        - name: CPU_LIMIT_MILLICORES
          valueFrom:
            resourceFieldRef:
              resource: limits.cpu
              divisor: 1m
        - name: MEMORY_REQUEST_MIB
          valueFrom:
            resourceFieldRef:
              resource: requests.memory
              divisor: 1Mi
        - name: MEMORY_LIMIT_MIB
          valueFrom:
            resourceFieldRef:
              resource: limits.memory
              divisor: 1Mi
      resources:
        requests:
          cpu: 100m
          memory: 32Mi
        limits:
          cpu: 500m
          memory: 128Mi
      volumeMounts:
        - name: podinfo
          mountPath: /etc/podinfo
          readOnly: true
  volumes:
    - name: podinfo
      downwardAPI:
        items:
          - path: pod-name
            fieldRef:
              fieldPath: metadata.name
          - path: namespace
            fieldRef:
              fieldPath: metadata.namespace
          - path: labels
            fieldRef:
              fieldPath: metadata.labels
          - path: annotations
            fieldRef:
              fieldPath: metadata.annotations
          - path: cpu-limit-millicores
            resourceFieldRef:
              containerName: app
              resource: limits.cpu
              divisor: 1m
          - path: memory-request-mib
            resourceFieldRef:
              containerName: app
              resource: requests.memory
              divisor: 1Mi
```

### 7.3. Giải thích các lựa chọn trong manifest

| Đoạn khai báo | Ý nghĩa |
|---|---|
| `metadata.labels` | Đặt thông tin ứng dụng, phiên bản, môi trường và nhóm sở hữu |
| `metadata.annotations` | Ghi revision không bí mật |
| `automountServiceAccountToken: false` | Không tự mount token ServiceAccount vào Pod; chứng minh việc đọc Downward API không đòi token truy cập API |
| `fieldRef.metadata.*` | Tiêm metadata của Pod vào biến môi trường |
| `fieldRef.spec.nodeName/status.podIP` | Tiêm thông tin gán Node/địa chỉ Pod theo những trường được hỗ trợ |
| `resourceFieldRef` trong `env` | Đọc requests/limits của **container app** |
| `downwardAPI.items[].fieldRef` | Ghi các trường Pod hỗ trợ thành tệp |
| `downwardAPI.items[].resourceFieldRef.containerName: app` | Chỉ rõ container có resource cần đưa ra tệp |
| `volumeMounts.readOnly: true` | Ứng dụng chỉ đọc tệp Downward API được kubelet quản lý |

Hai chi tiết cần nhớ:

1. `SERVICE_ACCOUNT_NAME` có thể cho biết tên ServiceAccount, **không cấp token hay quyền API**. Trên Pod này ta còn tắt automount token để minh họa ranh giới.
2. `example.com` chỉ là prefix của ví dụ. Khi triển khai trong doanh nghiệp, dùng prefix/nhãn theo chuẩn metadata của nhóm. Không đặt dữ liệu nhạy cảm vào labels/annotations.

### 7.4. Kiểm tra server-side trước khi áp dụng

Namespace đã tồn tại; hãy xem trước:

```bash
# Kiểm tra và xem object do server xử lý, chưa lưu Pod
kubectl --context kind-downward-lab -n downward-demo \
  apply --dry-run=server -f pod-downward.yaml -o yaml

# Xem sự khác biệt với đối tượng hiện hành
kubectl --context kind-downward-lab -n downward-demo \
  diff -f pod-downward.yaml
```

`kubectl diff` thường trả exit code 1 khi có thay đổi và lớn hơn 1 khi gặp lỗi. Nếu dry-run báo `Invalid`, `Forbidden`, sai fieldPath hoặc resource không hỗ trợ, **dừng lại** và sửa trước khi apply. Không dùng `--validate=false` để lách lỗi học thuật.

Áp dụng:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  apply -f pod-downward.yaml

kubectl --context kind-downward-lab -n downward-demo \
  wait --for=condition=Ready pod/metadata-reader --timeout=120s

kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader -o wide

kubectl --context kind-downward-lab -n downward-demo \
  describe pod metadata-reader
```

Nếu Pod `Pending` hoặc `ImagePullBackOff`, kiểm tra Events, scheduling và registry; đó là lỗi chạy workload, không đủ căn cứ nói Downward API hỏng.

### 7.5. Đọc biến môi trường

```bash
kubectl --context kind-downward-lab -n downward-demo \
  logs pod/metadata-reader --tail=30

kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'printf "pod=%s namespace=%s uid=%s\n" "$POD_NAME" "$POD_NAMESPACE" "$POD_UID"; \
   printf "node=%s podIP=%s serviceAccount=%s\n" "$NODE_NAME" "$POD_IP" "$SERVICE_ACCOUNT_NAME"; \
   printf "version=%s revision=%s\n" "$APP_VERSION" "$RELEASE_REVISION"; \
   printf "cpuReqM=%s cpuLimitM=%s memReqMiB=%s memLimitMiB=%s\n" \
   "$CPU_REQUEST_MILLICORES" "$CPU_LIMIT_MILLICORES" "$MEMORY_REQUEST_MIB" "$MEMORY_LIMIT_MIB"'
```

Kết quả dự kiến khi cluster chạy bình thường:

```text
pod=metadata-reader namespace=downward-demo uid=<UID-duoc-cap>
node=<ten-Node> podIP=<dia-chi-IP> serviceAccount=default
version=1.0.0 revision=release-001
cpuReqM=100 cpuLimitM=500 memReqMiB=32 memLimitMiB=128
```

Tên Node, UID và IP phụ thuộc cluster; không cần chúng giống ví dụ. CPU/memory dùng các số đã khai báo cùng divisor; đây **không phải số đo CPU/RAM ứng dụng đang tiêu thụ**.

### 7.6. Đọc các tệp Downward API volume

```bash
kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'ls -l /etc/podinfo; \
   echo "----- pod-name -----"; cat /etc/podinfo/pod-name; \
   echo; echo "----- namespace -----"; cat /etc/podinfo/namespace; \
   echo; echo "----- labels -----"; cat /etc/podinfo/labels; \
   echo; echo "----- annotations -----"; cat /etc/podinfo/annotations; \
   echo; echo "----- resources -----"; \
   cat /etc/podinfo/cpu-limit-millicores; echo; \
   cat /etc/podinfo/memory-request-mib; echo'
```

Bạn sẽ thấy tên Pod/namespace, danh sách label và annotation dưới dạng tệp, cùng giá trị tài nguyên. Đừng kỳ vọng tệp `labels` chỉ chứa bốn nhãn bạn gắn: các hệ thống/công cụ điều khiển có thể bổ sung metadata được phép khác theo cấu hình cluster.

### 7.7. Thay đổi label/annotation và so sánh hai cách đọc

**Đây là bước thay đổi metadata trên chính Pod lab độc lập**, không tác động Pod production. Chỉ chạy khi bạn sở hữu Pod `metadata-reader`:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  label pod metadata-reader app.kubernetes.io/version=1.0.1 --overwrite

kubectl --context kind-downward-lab -n downward-demo \
  annotate pod metadata-reader example.com/revision=release-002 --overwrite

kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader --show-labels
```

Đối chiếu:

```bash
kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'echo "ENV version=$APP_VERSION revision=$RELEASE_REVISION"; \
   echo "--- labels file ---"; cat /etc/podinfo/labels; \
   echo "--- annotations file ---"; cat /etc/podinfo/annotations'
```

**Dự kiến:** biến môi trường trong tiến trình vẫn có giá trị ban đầu (`1.0.0` và `release-001`). Các tệp `labels` và `annotations` **sẽ phản ánh** giá trị mới sau khi kubelet đồng bộ; không bảo đảm chúng đổi ngay lập tức sau câu lệnh `label`/`annotate`.

Nếu vừa sửa xong mà tệp còn giá trị cũ, hãy đọc lại sau một khoảng thời gian hoặc kiểm tra tình trạng kubelet/Node; đừng kết luận hỏng ngay sau một lần đọc. Với lab này, chúng ta mount cả thư mục `/etc/podinfo`, **không dùng subPath**, để tránh chặn cập nhật.

### 7.8. Dọn dẹp an toàn

Chỉ xóa Namespace và cluster kind khi chắc chắn chúng được tạo riêng cho bài học:

```bash
kubectl --context kind-downward-lab cluster-info
kubectl --context kind-downward-lab -n downward-demo get pods

# Xóa đúng Pod thí nghiệm
kubectl --context kind-downward-lab -n downward-demo \
  delete pod metadata-reader

# Chỉ xóa namespace nếu nó chứa tài nguyên thí nghiệm của bạn
kubectl --context kind-downward-lab delete namespace downward-demo

# Chỉ xóa cluster khi không còn workload/dữ liệu cần giữ
kind delete cluster --name downward-lab
```

`kind delete cluster` xóa **toàn bộ** cluster local tương ứng, không chỉ Pod trong lab. Không áp dụng lệnh này vào cluster dùng chung và không xóa Namespace có tài nguyên của nhóm khác.

## 8. Dùng Downward API trong Deployment và nhiều container

Lab sử dụng một Pod độc lập để dễ quan sát. Trong hệ thống thật, workload thường được quản lý bởi Deployment, StatefulSet, DaemonSet hoặc Job. Khi đó, Downward API phải được khai báo ở **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-worker
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-worker
  template:
    metadata:
      labels:
        app: order-worker
        app.kubernetes.io/version: "2.4.1"
    spec:
      containers:
        - name: worker
          image: example.invalid/order-worker:2.4.1
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: MEM_LIMIT_MIB
              valueFrom:
                resourceFieldRef:
                  resource: limits.memory
                  divisor: 1Mi
          resources:
            requests:
              memory: 64Mi
              cpu: 100m
            limits:
              memory: 256Mi
```

Image `example.invalid` chỉ là placeholder, không chạy được. Trong Deployment, hai Pod cùng template có **version label giống nhau** nhưng tên/UID khác nhau; Downward API cho phép mỗi container nhận metadata của đúng Pod chứa nó.

### 8.1. Khi scale Deployment

Nếu tăng `replicas` từ 2 lên 4, controller tạo Pod mới, scheduler gán Node, kubelet tại Node của từng Pod thực hiện injection. Không cần build lại image cho mỗi Pod. Ngược lại, **các Pod đang chạy không tự đổi tên hoặc UID** khi số replica tăng.

### 8.2. Khi rollout phiên bản mới

Nếu cập nhật `template.metadata.labels.app.kubernetes.io/version` từ `2.4.1` lên `2.4.2` cùng image mới, Deployment có thể tạo ReplicaSet/Pod mới. Pod mới nhận VERSION mới lúc khởi chạy; Pod cũ vẫn giữ môi trường cũ cho đến khi được thay thế theo chiến lược rollout.

Không thay version label của một Pod cũ chỉ để làm dashboard trông giống bản mới; version label không chứng minh binary/image thật đã đổi. Kiểm tra image digest, Pod template, rollout status và metric ứng dụng.

### 8.3. Pod có hai container

Pod có thể có container ứng dụng và sidecar:

```text
Pod orders-api-xxxx
  ├── container api
  │     requests.cpu = 250m
  │     limits.memory = 512Mi
  └── container sidecar
        requests.cpu = 50m
        limits.memory = 128Mi
```

Nếu trong phần `env` của `api` đặt:

```yaml
valueFrom:
  resourceFieldRef:
    resource: requests.cpu
    divisor: 1m
```

thì mặc định tham chiếu container **api**, không phải tổng requests CPU của cả Pod. Khi cần resource của `sidecar` trong downwardAPI volume, dùng `containerName: sidecar`. Không nên dùng các giá trị của một container để suy ra quota/tài nguyên của cả Pod.

## 9. Downward API khác ConfigMap, Secret và Kubernetes API ra sao?

Ba cơ chế thường bị nhầm vì đều có thể tạo biến môi trường hoặc tệp trong container.

| Cơ chế | Dữ liệu đến từ đâu? | Ví dụ | Cần chú ý |
|---|---|---|---|
| **Downward API** | Trường Pod metadata, một số trạng thái Pod và requests/limits container được hỗ trợ | Tên Pod, namespace, label phiên bản, CPU limit | Không truy vấn tùy ý cả cluster, không dành cho secret |
| **ConfigMap** | Đối tượng chứa cấu hình **không bí mật** do người vận hành tạo | URL dịch vụ, feature flag không nhạy cảm, tham số app | Biến môi trường không tự đổi; volume cũng có đặc điểm đồng bộ/subPath |
| **Secret** | Đối tượng chứa dữ liệu nhạy cảm hoặc vật liệu xác thực | Token ứng dụng, chứng chỉ, password | Cần RBAC, encryption-at-rest/secret manager và nguyên tắc ít quyền; base64 không phải mã hóa |
| **Kubernetes API client** | Đối tượng mà API/RBAC cho phép truy cập | Đọc trạng thái một Deployment khác, watch Pod trong namespace | Cần xác thực/phân quyền và thiết kế tránh lộ credential |
| **Metrics API/observability** | Metric vận hành và dữ liệu đo lường | CPU/RAM đang dùng, request latency, error rate | Khác với requests/limits được khai báo |

Ví dụ cùng `env.valueFrom` nhưng **nguồn dữ liệu khác**:

```yaml
env:
  # Downward API: metadata của Pod hiện tại
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name

  # ConfigMap: key của đối tượng configmap
  - name: FEATURE_MODE
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: feature-mode

  # Secret: key của đối tượng secret
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: app-secret
        key: api-token
```

Đoạn này chỉ là trích `env`; các object `app-config` và `app-secret` phải tồn tại để dùng được. **Không đưa token vào label/annotation rồi lấy bằng Downward API.**

### 9.1. Downward API có cần ServiceAccount token không?

**Không** đối với cơ chế fieldRef/resourceFieldRef/volume trong bài. Kubelet nhận PodSpec và cung cấp dữ liệu cho container qua môi trường chạy. Một ứng dụng có thể dùng:

```yaml
spec:
  automountServiceAccountToken: false
```

mà vẫn đọc Downward API. Việc tắt automount token giúp tránh cấp không cần thiết một loại credential có thể được dùng gọi Kubernetes API. Tuy vậy, quyền và cách inject credential còn phụ thuộc chính sách/khối lượng công việc cụ thể; không coi một trường đó là biện pháp bảo mật duy nhất.

### 9.2. Dùng Downward API có phá nguyên tắc image bất biến?

Không. Container image vẫn được build độc lập, còn metadata/tài nguyên được đưa vào ở **thời điểm chạy Pod**. Cách tiếp cận này hỗ trợ dùng cùng image cho nhiều Pod/môi trường, miễn là ứng dụng xử lý cấu hình đầu vào đúng và kiểm soát những thông tin không tin cậy.

## 10. Ứng dụng thực tế: logging, metrics và cấu hình theo tài nguyên

### 10.1. Gắn thông tin Pod vào log

Ví dụ một hệ thống log structured cần các trường:

```json
{
  "message": "Order processed",
  "pod_name": "orders-api-7f6c8dfc76-bq4m2",
  "namespace": "orders-staging",
  "app_version": "2.4.1",
  "duration_ms": 42
}
```

Ứng dụng có thể đọc `POD_NAME`, `POD_NAMESPACE` và `APP_VERSION` một lần khi khởi động. Khi truy tìm lỗi, kỹ sư đối chiếu Pod với `kubectl get pods -o wide` và rollout history.

**Lưu ý:** nhiều agent log/metrics đã tự gắn Kubernetes metadata bằng cơ chế discovery của chúng. Không nhất thiết thêm tất cả biến Downward API vào ứng dụng nếu hạ tầng quan sát đã cung cấp trường tương ứng.

### 10.2. Giới hạn worker concurrency theo tài nguyên

Một JVM service có thể dùng `CPU_LIMIT_MILLICORES` để xác định mức mặc định cho số worker:

```text
CPU_LIMIT_MILLICORES="500"
=> CPU quota đã khai báo tương đương 0,5 core
=> Ứng dụng chọn số luồng/concurrency phù hợp
```

Không nên dùng công thức ngây thơ “0,5 core nghĩa là chỉ được 0,5 thread”. Thread count cần xét I/O, blocking, runtime JVM, CPU throttling, CPU request/limit và đặc tính tải. Downward API chỉ là **một đầu vào cấu hình**, không thay profiling và thử tải.

### 10.3. Phân biệt requests, limits và usage

```text
requests.memory = 32Mi     --> scheduler/quản trị tài nguyên
limits.memory   = 128Mi    --> ngưỡng giới hạn đã khai báo
memory usage    = 70Mi     --> số đo runtime tại một thời điểm
```

Downward API đưa được **requests/limits**, không tự cung cấp **memory usage=70Mi**. Nếu cần mức sử dụng thực tế, dùng metric/agent thích hợp, ví dụ `kubectl top pods` khi Metrics Server được cài và hoạt động. Nếu cần hiểu memory thực tế của process, ứng dụng/JVM cần công cụ đo và observability riêng.

### 10.4. Dùng metadata để kiểm soát tính đúng đắn

Một ứng dụng có thể in phiên bản label vào endpoint `/info` để vận hành nhận biết bản đang chạy. Tuy nhiên:

- Label là dữ liệu được gắn bởi manifest/automation, **không phải chữ ký của binary**.
- Một label `environment=prod` không phải bằng chứng Pod đang ở cluster production.
- Pod name/IP là thông tin vị trí thực thi, không nên dùng làm định danh người dùng hay khóa phân quyền.
- Không tin các giá trị metadata chưa được kiểm soát để quyết định quyền truy cập hoặc lọc dữ liệu nhạy cảm.

Nếu muốn xác thực software supply chain, cần dùng kiểm tra image digest/signature, build provenance và chính sách admission tương ứng.

## 11. Hạn chế, các góc cạnh và sai lầm thường gặp

### 11.1. Danh sách trường được hỗ trợ có giới hạn

Không phải mọi trường có trong `kubectl get pod -o yaml` đều hợp lệ với `fieldRef` hoặc `downwardAPI volume`. Đặc biệt, volume và environment variables **không có cùng tập trường**. Ví dụ, toàn bộ `metadata.labels` thường được đưa ra qua volume, còn muốn đọc một label bằng env cần dùng `metadata.labels['key']`.

Nếu `kubectl apply --dry-run=server` báo fieldPath không hợp lệ, hãy xem schema/tài liệu của Kubernetes cho **phiên bản cluster**. Không tự đoán thêm JSONPath tùy ý.

### 11.2. Biến môi trường không tự đồng bộ sau khi Pod metadata đổi

Việc `kubectl label pod ... --overwrite` có thể sửa metadata ngay trên API, nhưng container đang chạy vẫn giữ giá trị env cũ. Dùng volume nếu cần đọc thay đổi metadata, và tổ chức ứng dụng đọc lại file.

### 11.3. Downward API volume không bảo đảm cập nhật tức thời

Kubelet cần nhận biết thay đổi và cập nhật tệp. Node tạm mất kết nối, ứng dụng giữ file descriptor cũ hoặc mount qua `subPath` có thể làm dữ liệu trong process không giống thông tin mới nhất ở API server.

**Không dùng dữ liệu này làm cơ chế nhất quán mạnh** giữa các Pod hoặc làm khóa điều khiển giao dịch.

### 11.4. Chỉ đọc metadata của Pod hiện tại

Downward API không liệt kê Pod khác, không chọn Service endpoint, không cho biết Deployment có đủ replica hay cluster có Node nào mới. Với yêu cầu đó, cần cơ chế Kubernetes API/metrics có quyền phù hợp.

### 11.5. fieldRef không có nghĩa Secret hoặc ConfigMap

`fieldRef` đọc Pod fields hỗ trợ. Muốn lấy cấu hình một key trong ConfigMap dùng `configMapKeyRef`; Secret dùng `secretKeyRef`; resource của container dùng `resourceFieldRef`. Nhầm các đối tượng này dẫn đến lỗi validation hoặc cấu hình không đúng.

### 11.6. Chú ý Pod nhiều container

Mỗi container có thể có `env` riêng và requests/limits riêng. `resourceFieldRef` trong volume cần `containerName`; nếu bỏ hoặc trỏ sai tên, giá trị có thể không được xử lý. Một volume chung có thể được mount ở nhiều container, nên chỉ chia sẻ những thông tin không nhạy cảm và đúng nhu cầu.

### 11.7. Không nhầm giá trị chuỗi với số

Biến môi trường luôn được ứng dụng đọc ở dạng chuỗi. `"500"` millicore khác `"500"` CPU core. Tương tự `"128"` MiB khác `"128"` byte. Đặt tên biến kèm đơn vị, parse có validation và đừng cho rằng mọi resource đều được khai báo.

### 11.8. Không phụ thuộc vào Pod IP như một địa chỉ dịch vụ ổn định

`status.podIP` có thể hữu ích cho log/chẩn đoán, nhưng Pod bị xóa/tạo mới có thể nhận IP khác. Để các dịch vụ gọi nhau, ưu tiên **Service DNS** thay vì truyền Pod IP qua Downward API để làm địa chỉ cố định.

## 12. Chẩn đoán lỗi Downward API theo tầng

Khi một biến môi trường không có giá trị như kỳ vọng, đừng sửa ứng dụng trước khi biết Pod thực tế đã nhận spec gì.

### 12.1. Quy trình kiểm tra nhanh

```bash
# Thay context, namespace và tên Pod bằng đích đã xác minh
kubectl --context kind-downward-lab -n downward-demo \
  get pod metadata-reader -o yaml

kubectl --context kind-downward-lab -n downward-demo \
  describe pod metadata-reader

kubectl --context kind-downward-lab -n downward-demo \
  logs pod/metadata-reader --tail=100

kubectl --context kind-downward-lab -n downward-demo \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-downward-lab -n downward-demo \
  exec metadata-reader -- sh -c \
  'echo "$POD_NAME"; echo "$APP_VERSION"; ls -l /etc/podinfo; cat /etc/podinfo/labels'
```

Xác minh thứ tự:

1. **Đúng cluster/namespace/Pod?** `kubectl config current-context` chưa đủ nếu lệnh có `--context` khác; đọc đúng đích.
2. **PodSpec có khai báo env/volume như mong muốn không?** Xem `spec.containers[].env`, `volumeMounts` và `volumes`.
3. **Metadata hiện tại có trường/label/annotation cần đọc không?** Xem `metadata.labels`, `metadata.annotations`.
4. **Đúng tên container và requests/limits?** Với resourceFieldRef, kiểm tra `containerName` trong volume và `resources` trong container.
5. **Container đã khởi chạy chưa?** Nếu image pull/runtime lỗi, không thể exec để xem env.
6. **Ứng dụng đọc snapshot hay tệp cập nhật?** Phân biệt env cũ với file mới, `subPath` và cách mở lại tệp.

### 12.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
|---|---|---|
| `kubectl apply` báo fieldPath không hợp lệ | Đường dẫn không hỗ trợ trong env hoặc volume | Đối chiếu tập trường; dùng đúng `metadata.labels['key']` |
| Env version rỗng/khác ý định | Label chưa tồn tại khi container tạo, sai key hoặc sai template | Kiểm tra `metadata.labels`, Pod template, có cần tạo container mới không |
| Env version cũ dù label Pod đã đổi | Env là snapshot tại lúc container khởi chạy | Dùng volume nếu cần cập nhật động; không giả định env tự thay đổi |
| Tệp `labels` chưa đổi ngay | Kubelet chưa đồng bộ, Node tạm lỗi hoặc app giữ descriptor cũ | Đọc lại sau, kiểm tra Node/kubelet và cách app đọc tệp |
| Mount qua `subPath` mãi giữ giá trị cũ | Bản mount đơn lẻ không nhận cập nhật mới | Mount thư mục downwardAPI và đọc lại file bằng path |
| `cpu limit` có giá trị bất ngờ | Divisor sai, LimitRange/defaulting, nhầm request với limit | Kiểm tra `resources` trên Pod thực và đơn vị `m` |
| Tệp resource không tạo được | `containerName` thiếu/sai, resourcePath không phù hợp | Chỉ đúng container và `resource`/`divisor` |
| `kubectl exec` thất bại | Container chưa chạy, Pod sai tên hoặc thiếu quyền `pods/exec` | `describe pod`, Events, RBAC; không coi là Downward API lỗi |
| Ứng dụng dùng Pod IP cũ sau Pod thay thế | Giá trị được tiêm cho Pod trước, Pod mới có IP mới | Tra Service DNS/Pod hiện hành, tránh lưu Pod IP làm địa chỉ bền |
| Java không đọc được tệp | Sai mountPath, quyền file, image không có file reader | Kiểm tra `volumeMounts`, mode và đường dẫn trong container |

### 12.3. Phân biệt ba tình huống quan trọng

**Tình huống A — Pod metadata bị thay đổi nhưng env không đổi.** Đây là hành vi bình thường: process không được Kubernetes đổi environment “nóng”. Nếu app cần biết label mới, đọc lại downwardAPI volume; nếu không, xem đây là metadata bất biến về mặt cấu hình ứng dụng.

**Tình huống B — CPU request được đưa vào nhưng Node hết CPU.** Downward API cho biết request đã khai báo, không đưa ra snapshot khả năng CPU còn lại. Scheduling, CPU throttling và giám sát CPU thực tế là những cơ chế khác.

**Tình huống C — File label không xuất hiện.** Kiểm tra khai báo `volumes[].downwardAPI.items`, `volumeMounts.mountPath`, tên volume và tình trạng tạo container. Lỗi `FailedMount` hoặc `CreateContainerConfigError` thường cần xem Events và PodSpec, không cần cài thêm Service tên “Downward API”.

## 13. Vận hành an toàn, bảo mật và kiểm soát thay đổi

Downward API giúp giảm nhu cầu cấp quyền truy cập API cho ứng dụng, nhưng không bảo đảm tính bảo mật khi metadata chứa dữ liệu sai phạm vi.

Một số nguyên tắc:

1. **Không đặt secret trong label hoặc annotation.** Downward API có thể làm các metadata đó hiển thị ngay trong container, log hoặc hệ thống quan sát. Dùng Secret/secret manager theo chính sách.
2. **Chỉ tiêm trường thực sự cần.** Pod IP, Node name, UID và owner label có thể là thông tin chẩn đoán hữu ích nhưng không phải lúc nào ứng dụng cũng cần biết hoặc log ra ngoài.
3. **Không dùng metadata làm cơ chế ủy quyền.** Label `example.com/environment=prod` hay tên ServiceAccount chỉ là thông tin; quyền thật phụ thuộc RBAC và hạ tầng nhận dạng.
4. **Quản lý nguồn khai báo.** Trường dùng bởi Downward API nên được cấu hình trong manifest/Helm/Kustomize/GitOps có review, không vá thủ công ở production rồi quên cập nhật source of truth.
5. **Đánh giá thay đổi Pod template.** Bổ sung/sửa `env`, `volumes` hoặc `volumeMounts` trong Deployment có thể tạo rollout Pod mới; cần kiểm tra readiness, tài nguyên, PodDisruptionBudget và rollback.
6. **Kiểm tra field support theo cluster.** Không suy rằng cùng một trường hoạt động trên mọi phiên bản Kubernetes. Server-side dry-run và kiểm thử lab giúp phát hiện khác biệt sớm.
7. **Đừng dùng env/volume làm hệ thống metric hoặc watch API.** Với dữ liệu trạng thái thay đổi liên tục, dùng observability hoặc client Kubernetes đã được phân quyền chính xác khi thực sự cần.
8. **Đọc lại sau khi áp dụng.** Chỉ khi Pod Ready, file có nội dung phù hợp, resource số liệu được hiểu đúng và ứng dụng vận hành ổn định mới coi use case hoàn tất.

### Downward API và RBAC

Việc truy cập metadata của Pod qua Downward API **không đòi ứng dụng được cấp quyền `get pods`**. Đây là lợi ích lớn khi muốn bổ sung Pod name, namespace vào log mà không cần mount token API. Tuy nhiên, người/vận hành muốn đọc trực tiếp Pod manifest bằng `kubectl` vẫn cần quyền RBAC phù hợp; hai quyền truy cập không tương đương.

### Downward API và việc phát hành ứng dụng

Trong CI/CD, một bộ kiểm tra hợp lý:

```text
1. Review Pod template, fieldPath, resourcePath, divisor
2. Kiểm tra namespace/cluster và quyền triển khai
3. Server-side dry-run ở cluster đích
4. Diff manifest và xem tác động đến Pod template
5. Apply theo quy trình đã duyệt
6. Kiểm tra rollout, Pod Ready, env/file ở môi trường thử nghiệm
7. Kiểm tra log/metric nghiệp vụ và cách xử lý restart/rollback
```

Trong quá trình rollout, Pod cũ và Pod mới có thể có metadata/version khác nhau. Đây là điều bình thường; nếu ứng dụng gắn nhãn log theo version, bạn cần giải thích được vì sao một thời điểm có nhiều version trong cluster.

## 14. Tình huống tổng hợp: API tự báo thông tin Pod và điều chỉnh cấu hình

Một nhóm triển khai `payments-api` với:

- Ba replica qua Deployment.
- Mỗi container có CPU request `250m`, CPU limit `1000m`, memory limit `512Mi`.
- Label phiên bản `app.kubernetes.io/version: "3.2.0"`.
- Annotation revision của build đã qua kiểm tra.
- Ứng dụng ghi Pod name, namespace và version vào log, dùng memory limit làm đầu vào để chọn cấu hình cache.

**Thiết kế nên chọn:**

| Dữ liệu | Cách đưa vào | Lý do |
|---|---|---|
| Tên Pod và Namespace | `fieldRef` env | Ít thay đổi trong vòng đời Pod |
| Version của Pod mới | `metadata.labels['app.kubernetes.io/version']` env | Snapshot theo lần khởi chạy, phù hợp gắn release |
| Build revision | `metadata.annotations['example.com/revision']` env hoặc volume | Phục vụ thông tin chẩn đoán không nhạy cảm |
| Memory limit của container | `resourceFieldRef limits.memory` với `divisor: 1Mi` | Biết giá trị limit đã khai báo, tránh nhầm đơn vị |
| Mức sử dụng memory thực tế | Metrics/observability riêng | Downward API không trả metric usage |
| Tập backend Service hiện hành | Service DNS/API hoặc hệ thống discovery phù hợp | Downward API chỉ phản ánh Pod hiện tại |

Trong lần rollout lên `3.2.1`:

1. Deployment controller tạo Pod theo template mới.
2. Scheduler lựa chọn Node; kubelet chuẩn bị env và volume từ Pod mới.
3. Mỗi Pod mới có `POD_NAME`/`POD_UID` riêng; `APP_VERSION` là `3.2.1` theo label template.
4. Các Pod cũ tiếp tục có thông tin bản `3.2.0` cho đến khi bị thay thế.
5. Readiness và Service endpoint quyết định Pod nào nhận lưu lượng. Downward API **không tự điều khiển rollout hoặc đổi endpoint**.
6. Nhóm vận hành đọc log theo version/Pod để tìm lỗi; nếu phát hành thất bại, xử lý ứng dụng, image hoặc rollback theo quy trình, không gắn lại label giả để che lỗi.

Tình huống này kết nối Downward API với logging, Deployment, scheduling, resource management và quan sát hệ thống mà không mở thêm quyền API không cần thiết cho ứng dụng.

## 15. Bài tập thực hành và tự kiểm tra

### Bài 1 — Chọn fieldRef đúng

Hãy viết các biến môi trường sau cho container:

| Biến | Nguồn cần lấy |
|---|---|
| `POD_NAME` | `metadata.name` |
| `POD_NAMESPACE` | `metadata.namespace` |
| `POD_UID` | `metadata.uid` |
| `NODE_NAME` | `spec.nodeName` |
| `APP_NAME` | `metadata.labels['app.kubernetes.io/name']` |
| `REVISION` | `metadata.annotations['example.com/revision']` |

Giải thích tại sao không cần tạo ConfigMap riêng chứa Pod UID, và vì sao không nên lưu Pod IP làm endpoint cố định cho Service.

### Bài 2 — Quy đổi tài nguyên

Container có:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 128Mi
  limits:
    cpu: "2"
    memory: 1Gi
```

Dự đoán giá trị nếu khai báo Downward API:

| resource | divisor | Giá trị chuỗi dự kiến |
|---|---|---|
| `requests.cpu` | `1m` | `"250"` |
| `limits.cpu` | `1m` | `"2000"` |
| `requests.memory` | `1Mi` | `"128"` |
| `limits.memory` | `1Mi` | `"1024"` |

Giải thích vì sao `"2000"` ở dòng limits CPU **không có nghĩa là 2000 core**. Nếu ứng dụng muốn tính số luồng, còn phải cân nhắc những yếu tố nào?

### Bài 3 — Env hay volume?

Bạn có một Pod đang chạy, label `example.com/owner-team` thay đổi từ `team-a` sang `team-b`. Ứng dụng cần cập nhật thông tin người chịu trách nhiệm để hiển thị trên trang nội bộ mà **không restart**.

Hãy chọn cách truyền thông tin phù hợp; phân tích độ trễ cập nhật, subPath và cách ứng dụng mở lại tệp. Nếu chỉ có biến môi trường, điều gì sẽ xảy ra?

### Bài 4 — Hai container

Trong cùng một Pod:

```text
api:     limits.memory = 512Mi
sidecar: limits.memory = 128Mi
```

Hãy viết downwardAPI volume items tạo hai tệp `api-memory-mib` và `sidecar-memory-mib`, mỗi tệp chứa giá trị limit tính theo MiB. Trong trường `resourceFieldRef`, bạn phải chỉ rõ thành phần nào để không nhầm hai container?

**Gợi ý:** dùng `containerName: api` và `containerName: sidecar` cùng `resource: limits.memory`, `divisor: 1Mi`.

### Bài 5 — Tìm lỗi cấu hình

Bạn được giao một PodSpec có:

```yaml
env:
  - name: ALL_LABELS
    valueFrom:
      fieldRef:
        fieldPath: metadata.labels
```

Hãy giải thích vì sao không nên giả định đây là fieldRef env hợp lệ, và đưa ra hai phương án đúng:

1. Nếu cần **một label**, sử dụng `metadata.labels['<key>']`.
2. Nếu cần **toàn bộ labels**, dùng Downward API volume với `fieldPath: metadata.labels`.

### Bài 6 — Đánh giá một incident

Khi rollout, ứng dụng báo `MEMORY_LIMIT_MIB=128` nhưng biểu đồ cho thấy mức dùng memory đạt 110 MiB, còn Pod bị `OOMKilled` sau một đợt tải. Bạn sẽ kiểm tra gì?

**Gợi ý:** Downward API báo limit đã khai báo, không có nghĩa ứng dụng có sẵn 128 MiB bộ nhớ trống. Kiểm tra memory usage, OOM events, limits/requests, memory spike và cách runtime/kernel áp giới hạn.

### Câu hỏi ghi nhớ

1. Downward API giải quyết bài toán gì, và thành phần nào trên Node cung cấp các giá trị cho container?
2. Khác biệt giữa `fieldRef` và `resourceFieldRef` là gì?
3. Vì sao `metadata.labels['app.kubernetes.io/version']` phù hợp với env, còn `metadata.labels` nguyên tập thường được đưa ra qua volume?
4. `spec.nodeName`, `status.podIP` có phải những giá trị ổn định xuyên nhiều Pod của một Deployment không?
5. Khi Pod label đổi, biến môi trường trong container đang chạy có tự đổi không?
6. Vì sao Downward API volume mount qua `subPath` có thể không nhận cập nhật?
7. Tại sao volume resourceFieldRef cần `containerName`?
8. CPU request khác CPU usage và CPU limit ở những điểm nào?
9. Downward API có thay thế Secret hoặc quyền truy cập Kubernetes API không?
10. Dùng Downward API có bắt buộc tự mount ServiceAccount token không?
11. Tại sao nên khai báo `divisor` và đặt tên biến kèm đơn vị?
12. Khi `kubectl apply` manifest thành công nhưng container chưa khởi chạy, nên kiểm tra những tầng nào trước khi kết luận Downward API lỗi?

## 16. Tổng kết

**Downward API** là cách Kubernetes cung cấp một tập metadata của **Pod hiện tại** và thông tin **requests/limits của container** cho tiến trình ứng dụng mà không cần ứng dụng tự gọi API server. Bạn có thể dùng:

- **Biến môi trường:** `env.valueFrom.fieldRef` cho Pod name, namespace, UID, label/annotation đơn lẻ, một số trường spec/status; `resourceFieldRef` cho requests/limits. Giá trị env là snapshot khi container được khởi chạy.
- **Downward API volume:** `volumes[].downwardAPI.items` để cung cấp trường được hỗ trợ thành tệp. Với metadata như labels/annotations, kubelet có thể cập nhật tệp sau khi Pod thay đổi; ứng dụng cần đọc lại và tránh `subPath` nếu muốn cập nhật.

Downward API **không phải** hệ thống Secret, API truy vấn toàn cluster hay nguồn CPU/RAM usage. Hãy dùng nó cho log, định danh workload, thông tin release và một số cấu hình thích ứng với tài nguyên **đã khai báo**, đồng thời áp dụng RBAC, probe, observability và kiểm soát rollout phù hợp.

Khi hiểu rõ nguồn dữ liệu, thời điểm cập nhật và giới hạn của Downward API, bạn có thể phát hành cùng một image trên nhiều Pod/môi trường, quan sát workload chính xác hơn và vận hành Kubernetes an toàn theo nguyên tắc trạng thái mong muốn.
