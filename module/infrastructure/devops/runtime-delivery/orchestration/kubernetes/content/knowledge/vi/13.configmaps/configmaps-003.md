# Cung cấp cấu hình bằng biến môi trường, envFrom hoặc volume

> **Chương:** ConfigMap  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Đưa cấu hình không nhạy cảm vào Pod bằng `env.valueFrom.configMapKeyRef`, `envFrom.configMapRef` hoặc volume; hiểu tác động đến cập nhật ứng dụng, vòng đời Pod, rollout và xử lý sự cố.

Trong Kubernetes, một container image thường được tái sử dụng ở nhiều môi trường: development, staging và production. Thay vì build một image riêng chỉ vì thay thời gian timeout, mức log hoặc cờ tính năng, ta có thể lưu **cấu hình không bí mật** trong **ConfigMap**, sau đó chỉ rõ cách các container đọc cấu hình ấy. Kubernetes cung cấp ba cách rất phổ biến: chọn **từng key thành biến môi trường**, đưa **nhiều key thành biến môi trường** hoặc **mount thành file trên filesystem của container**.

Ba cách này trông gần giống nhau trong manifest, nhưng **khác biệt quan trọng nhất là lúc nào giá trị được nạp và điều gì xảy ra khi ConfigMap thay đổi**. Hiểu đúng giúp bạn triển khai, cập nhật, quan sát và khắc phục sự cố workload theo **trạng thái mong muốn**, tránh tình huống "đã sửa ConfigMap mà ứng dụng vẫn dùng cấu hình cũ".

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ConfigMap là gì, khác Secret ra sao và vì sao nó thuộc **namespace**.
2. Tạo ConfigMap từ YAML, các cặp `--from-literal`, `--from-file` hoặc `--from-env-file` trong phạm vi lab được phép.
3. Viết `env.valueFrom.configMapKeyRef` để ánh xạ **một key** vào **tên biến môi trường tùy chọn** trong container.
4. Viết `envFrom.configMapRef` để nạp **nhiều key**, biết cách dùng `prefix` và giải quyết trùng tên.
5. Mount ConfigMap thành volume, giới hạn file bằng `items`, đổi tên/đường dẫn file, đặt quyền `defaultMode` và nhận diện tác động của `subPath`.
6. Phân biệt **biến môi trường là snapshot lúc khởi tạo container** với **file ConfigMap có thể được kubelet cập nhật về sau**; hiểu ứng dụng vẫn cần đọc lại/reload.
7. Xử lý các trường hợp ConfigMap hoặc key không tồn tại, sai namespace, selector sai, file permissions, API/RBAC và thay đổi không kích hoạt rollout.
8. Thực hiện một lab an toàn gồm hai ConfigMap và một Deployment, quan sát cấu hình qua cả ba cách, thử cập nhật rồi phục hồi và dọn đúng tài nguyên.

## 1. ConfigMap trong mô hình Kubernetes

**ConfigMap** là đối tượng API thuộc core group `v1`, dùng để lưu các cặp key–value cấu hình **không bí mật**. Dữ liệu có thể xuất hiện dưới dạng chuỗi ở trường `data` hoặc bytes mã hóa base64 ở `binaryData`. Cách Pod dùng dữ liệu được mô tả trong `spec` của chính Pod hoặc Pod template của Deployment/StatefulSet/DaemonSet/Job.

~~~mermaid
flowchart LR
    G["GitOps/IaC/manifest ConfigMap"] --> A["Kubernetes API: ConfigMap"]
    A --> K["Kubelet chuẩn bị môi trường Pod"]
    K --> E1["env.valueFrom: một key"]
    K --> E2["envFrom: nhiều key"]
    K --> V["configMap volume: file"]
    E1 --> C["Container process"]
    E2 --> C
    V --> F["Filesystem /etc/app"]
    F --> C
~~~

**Điểm cần nhớ:** ConfigMap **không tự cấu hình một tiến trình**. Kubernetes chỉ cung cấp giá trị dưới hình thức đã khai báo; ứng dụng phải có code/entrypoint đọc biến môi trường hoặc file đúng vị trí.

### 1.1. Phân biệt data, binaryData, metadata

Ví dụ ConfigMap hoàn chỉnh:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: demo
  labels:
    app: catalog
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
  app.properties: |
    http.connectTimeoutMs=1500
    feature.recommendations.enabled=true
~~~

Giải thích:

| Thành phần | Ý nghĩa |
| --- | --- |
| `metadata.name` | Tên ConfigMap được container tham chiếu |
| `metadata.namespace` | ConfigMap thuộc **một namespace cụ thể** |
| `metadata.labels` | Nhãn giúp tổ chức/truy vấn ConfigMap, không phải biến môi trường |
| `data.APP_MODE` | Giá trị **chuỗi** có thể ánh xạ vào env hoặc file |
| `data.LOG_LEVEL` | Chuỗi `info`, không có ý nghĩa runtime cho tới khi ứng dụng đọc |
| `data.RETRY_COUNT` | YAML nên lưu thành chuỗi `"3"`, vì `ConfigMap.data` yêu cầu string |
| `data.app.properties` | Chuỗi nhiều dòng có thể tạo file `app.properties` trong volume |

**Không đặt password, API token, khóa riêng, credential hoặc dữ liệu nhạy cảm vào ConfigMap.** Nó không cung cấp cơ chế che giấu bí mật chỉ vì nằm trong Kubernetes API. Với bí mật, cần Secret và cơ chế bảo vệ bổ sung như RBAC, encryption at rest, external secret management và quy trình xoay vòng.

### 1.2. Giới hạn và phạm vi

- ConfigMap là **namespaced**. Pod trong namespace `demo` tham chiếu ConfigMap cùng namespace; không khai báo `namespace` tùy ý trong `configMapKeyRef` để kéo ConfigMap từ namespace khác.
- ConfigMap phù hợp cho **cấu hình nhỏ**, giới hạn dữ liệu thường khoảng **1 MiB** mỗi ConfigMap. Không dùng nó để chứa file lớn, artifact ứng dụng, bộ dữ liệu hay hệ thống lưu trữ.
- ConfigMap có thể được dùng bởi **nhiều Pod**, nhưng Pod nào dùng nó cũng phải khai báo tham chiếu riêng trong Pod spec.
- Thay ConfigMap không đồng nghĩa Pod template của Deployment đã đổi hoặc ứng dụng tự khởi động lại.
- `data` lưu chuỗi UTF-8; với bytes không phù hợp dạng text, cân nhắc `binaryData` và cách tiêu thụ phù hợp. Base64 **không phải mã hóa bảo mật**.

### 1.3. Quy trình quyết định trước khi chọn cách inject

| Nhu cầu ứng dụng | Cách ưu tiên | Tại sao? |
| --- | --- | --- |
| Chỉ cần `DATABASE_HOST` hoặc `APP_MODE` | `env` + `configMapKeyRef` | Chọn đúng key, kiểm soát tên env |
| Nhiều tham số dạng `LOG_LEVEL`, `HTTP_TIMEOUT`, `FEATURE_X` | `envFrom` | Không phải khai báo từng key |
| Ứng dụng mong file `application.properties`/`config.yaml` | ConfigMap **volume** | Giữ định dạng file, đúng path ứng dụng |
| Muốn thay file mà không tạo Pod mới | Volume + ứng dụng **reload** | Kubelet có thể cập nhật nội dung mount; env không đổi tự động |
| Muốn rollout rõ revision và kiểm chứng | ConfigMap versioning + Deployment template update | Dễ rollback/đồng bộ với GitOps |
| Password, token, private key | **Secret**, không phải ConfigMap | Cần cơ chế bảo vệ thông tin nhạy cảm |

## 2. Cách tạo và quan sát ConfigMap

### 2.1. Khai báo declarative bằng YAML

Với ConfigMap `catalog-settings` ở trên, lưu YAML vào file `catalog-settings.yaml` rồi chỉ trên cluster lab được phép:

~~~bash
kubectl config current-context
kubectl get namespace demo

# Ghi dữ liệu cấu hình vào API server: chỉ làm trên namespace lab.
kubectl apply -f catalog-settings.yaml

# Đọc lại đối tượng, không lấy từ bộ nhớ shell.
kubectl -n demo get configmap catalog-settings
kubectl -n demo describe configmap catalog-settings
kubectl -n demo get configmap catalog-settings -o yaml
~~~

`kubectl describe configmap` tiện xem các key và dung lượng, nhưng **đừng in toàn bộ nội dung cấu hình ra ticket công khai** nếu nó chứa URL nội bộ, danh tính hoặc thông tin hạn chế chia sẻ.

### 2.2. Tạo nhanh từ literal

~~~bash
# Chỉ trên namespace lab, khi tên này chưa được một nguồn khác quản lý.
kubectl -n demo create configmap catalog-flags \
  --from-literal=APP_MODE=lab \
  --from-literal=LOG_LEVEL=debug
~~~

`--from-literal` phù hợp với vài giá trị nhỏ khi thử nghiệm. Tuy nhiên, cấu hình quan trọng nên tồn tại ở **manifest/GitOps** để có lịch sử thay đổi, review và môi trường tái lập được.

### 2.3. Tạo từ file

Nếu trên máy local đã có file `app.properties`:

~~~bash
kubectl -n demo create configmap catalog-file \
  --from-file=app.properties
~~~

Kubernetes sẽ dùng tên file làm key theo cách gọi này, ví dụ `data["app.properties"]`. Bạn cũng có thể đặt tên key chủ động:

~~~bash
kubectl -n demo create configmap catalog-file \
  --from-file=custom.properties=app.properties
~~~

Các lệnh `create` trên là **những ví dụ thay thế nhau**, không phải một chuỗi chạy liên tiếp với cùng tên object. Nếu ConfigMap đã tồn tại, lệnh `create` thông thường trả lỗi `AlreadyExists`; không xóa cấu hình đang dùng chỉ để chạy lại ví dụ.

### 2.4. Tạo từ file env

Nếu có `settings.env` dạng:

~~~dotenv
APP_MODE=lab
LOG_LEVEL=info
RETRY_COUNT=3
~~~

thì có thể dùng:

~~~bash
kubectl -n demo create configmap catalog-env \
  --from-env-file=settings.env
~~~

Lệnh đọc các cặp key–value từ file local và tạo `data` dạng chuỗi. Đây **không phải** cơ chế tự cập nhật ConfigMap mỗi khi file local thay đổi; muốn đồng bộ phải áp dụng lại cấu hình theo quy trình phù hợp.

### 2.5. Kiểm tra API schema và RBAC

~~~bash
kubectl explain configmap
kubectl explain pod.spec.containers.env
kubectl explain pod.spec.containers.envFrom
kubectl explain pod.spec.volumes.configMap

# Xem quyền hiện tại trước khi tạo/sửa object.
kubectl auth can-i get configmaps --namespace demo
kubectl auth can-i create configmaps --namespace demo
kubectl auth can-i update configmaps --namespace demo
~~~

**Có quyền xem ConfigMap không đồng nghĩa có quyền đọc Secret.** Ngược lại, cấu hình không bí mật vẫn có thể nhạy về kiến trúc và được giới hạn truy cập qua RBAC. Kubelet và các thành phần hệ thống có cơ chế đọc dữ liệu cần thiết cho Pod, khác với quyền người dùng chạy `kubectl`.

## 3. Cách thứ nhất — `env.valueFrom.configMapKeyRef` lấy một key

**Mục tiêu:** lấy đúng **một giá trị** từ ConfigMap và gắn nó vào một **tên biến môi trường** của container.

Giả sử ConfigMap `catalog-settings` có:

~~~yaml
data:
  APP_MODE: "staging"
  LOG_LEVEL: "info"
  RETRY_COUNT: "3"
~~~

Trong `spec.containers[]` của Pod hoặc Pod template:

~~~yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: APP_MODE
  - name: RETRY_LIMIT
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: RETRY_COUNT
~~~

Khi container được khởi tạo, nó có thể nhận:

~~~text
APP_MODE=staging
RETRY_LIMIT=3
~~~

**Đọc đúng cấu trúc:**

- `env[].name` là tên biến môi trường **trong container**.
- `configMapKeyRef.name` là tên **ConfigMap**.
- `configMapKeyRef.key` là key **bên trong ConfigMap**.
- Tên biến có thể khác tên key, ví dụ `RETRY_LIMIT` lấy từ `RETRY_COUNT`.
- Đây là cấu hình ở **mỗi container**, không tự xuất hiện trong container sidecar khác cùng Pod.

### 3.1. Khi nào dùng?

Phù hợp khi:

1. Ứng dụng chỉ đọc vài biến cụ thể.
2. Muốn công khai rõ các dependencies cấu hình của container trong code review.
3. Muốn **đổi tên key** sang biến env theo hợp đồng ứng dụng.
4. Muốn cho phép một key tùy chọn và có logic default được thiết kế trước.

Một file YAML có nhiều key không có nghĩa bạn phải nạp toàn bộ; cách `configMapKeyRef` giúp giới hạn bề mặt cấu hình truyền vào tiến trình.

### 3.2. Key không tồn tại: `optional`

Ví dụ tham chiếu bắt buộc:

~~~yaml
env:
  - name: FEATURE_COLOR
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: FEATURE_COLOR
        optional: false
~~~

Nếu `catalog-settings` không có key `FEATURE_COLOR`, container có thể không bắt đầu và báo lỗi cấu hình, thường thể hiện qua `CreateContainerConfigError` hoặc Events.

Có thể dùng:

~~~yaml
env:
  - name: FEATURE_COLOR
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: FEATURE_COLOR
        optional: true
~~~

Khi tham chiếu tùy chọn thiếu ConfigMap hoặc key theo semantics của trường này, biến tương ứng **có thể không được khai báo trong environment**. Không nhầm **biến không tồn tại** với **biến tồn tại nhưng chứa chuỗi rỗng**. Ứng dụng phải có default rõ ràng nếu hỗ trợ cấu hình tùy chọn.

### 3.3. Không trộn `value` và `valueFrom` cho cùng một entry

Hai kiểu khai báo riêng:

~~~yaml
# Hằng số trực tiếp trong Pod spec:
- name: APP_MODE
  value: "lab"

# Hoặc tham chiếu ConfigMap:
- name: APP_MODE
  valueFrom:
    configMapKeyRef:
      name: catalog-settings
      key: APP_MODE
~~~

Trong một mục `env[]`, không đặt đồng thời `value` và `valueFrom` như hai nguồn cạnh tranh. Nếu muốn fallback khi ConfigMap thiếu, hãy dùng logic ứng dụng hoặc thiết kế manifest có điều kiện rõ ràng; `optional: true` không có nghĩa tự lấy giá trị của `value` ở cùng entry.

## 4. Cách thứ hai — `envFrom.configMapRef` nạp nhiều key

**Mục tiêu:** ánh xạ nhiều cặp key–value trong `data` của ConfigMap thành **biến môi trường** một cách gọn hơn.

~~~yaml
envFrom:
  - configMapRef:
      name: catalog-settings
~~~

Giả sử ConfigMap có `APP_MODE`, `LOG_LEVEL` và `RETRY_COUNT`, ứng dụng nhận những biến tương ứng khi container được tạo.

### 4.1. `envFrom` khác `env` như thế nào?

| Khía cạnh | `env.valueFrom.configMapKeyRef` | `envFrom.configMapRef` |
| --- | --- | --- |
| Phạm vi | **Một key** cho mỗi entry | **Nhiều key** từ một ConfigMap |
| Tên biến | Do `env[].name` đặt, có thể khác tên key | Thường lấy tên từ key, có thể thêm `prefix` |
| Kiểm soát key | Chọn chính xác key cần lấy | Mặc định đưa các key hợp lệ trong `data` vào environment |
| Cấu hình tùy chọn | `configMapKeyRef.optional` | `configMapRef.optional` |
| Rủi ro khi người khác thêm key | Không ảnh hưởng danh sách env đã chọn | Container mới có thể nhận thêm biến mới |
| Tình huống phù hợp | Hợp đồng env hẹp, tên riêng | Nhóm tham số có naming convention rõ |

### 4.2. Dùng `prefix` để tránh trùng tên

~~~yaml
envFrom:
  - prefix: CATALOG_
    configMapRef:
      name: catalog-settings
~~~

Khi các key hợp lệ là `APP_MODE`, `LOG_LEVEL` và `RETRY_COUNT`, container có thể nhận:

~~~text
CATALOG_APP_MODE=staging
CATALOG_LOG_LEVEL=info
CATALOG_RETRY_COUNT=3
~~~

**`prefix` chỉ đổi tên biến môi trường được inject**, không sửa key thực trong ConfigMap. Khi debug, đừng chạy `printenv LOG_LEVEL` rồi cho rằng `envFrom` thất bại nếu template thực dùng `CATALOG_LOG_LEVEL`.

### 4.3. Trùng tên và thứ tự ưu tiên

Giả sử:

~~~yaml
data:
  LOG_LEVEL: "info"
  HTTP_TIMEOUT: "5000"
~~~

Pod template:

~~~yaml
envFrom:
  - configMapRef:
      name: catalog-settings
env:
  - name: LOG_LEVEL
    value: "warn"
~~~

Trong container, `LOG_LEVEL` được lấy từ **entry `env` khai báo cụ thể**, thường là `warn`, dù `envFrom` có key `LOG_LEVEL=info`. `HTTP_TIMEOUT` vẫn được lấy qua `envFrom`.

Với **nhiều nguồn `envFrom`** có các biến trùng tên, nguồn **xuất hiện sau** được ưu tiên đối với biến trùng theo semantics Kubernetes. Các entry `env` khai báo trực tiếp có độ ưu tiên cao hơn `envFrom`. Hãy tránh phụ thuộc quá mức vào việc override ẩn: dùng naming convention/prefix và kiểm tra output thực.

### 4.4. Key ConfigMap không hợp lệ làm tên env

ConfigMap cho phép các key dạng tên file, ví dụ `app.properties`. Nhưng biến môi trường mà kubelet có thể tạo còn chịu **quy tắc đặt tên/giới hạn theo phiên bản Kubernetes và môi trường container**. Với những key không được chấp nhận làm tên env, hành vi có thể là bỏ qua key và ghi Event cảnh báo thay vì tạo biến như bạn mong đợi.

**Cách phòng tránh:** đặt keys dành cho `envFrom` theo chuẩn dễ di chuyển như `APP_MODE`, `LOG_LEVEL`, `HTTP_TIMEOUT_MS`; đặt tên kiểu `application.yaml` hoặc `app.properties` ở ConfigMap **dùng làm volume**.

Trong môi trường thực, nếu env thiếu:

~~~bash
kubectl -n demo describe pod TEN_POD
kubectl -n demo get configmap catalog-settings -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

Hãy xác minh namespace, thứ tự override, prefix và Events, không chỉ nhìn tên key.

### 4.5. Một ConfigMap dùng cho nhiều container có tự động đồng bộ env không?

Không. Nếu Pod có container `app` và `sidecar`, mỗi container phải khai báo `env` hoặc `envFrom` nếu muốn nhận biến từ ConfigMap. Hai container có thể dùng **cùng ConfigMap**, nhưng environment thực tế của chúng là **hai môi trường tiến trình riêng**.

## 5. Cách thứ ba — mount ConfigMap làm volume

Khi ứng dụng mong một file `application.yaml` hoặc `app.properties`, ta có thể khai báo **volume thuộc Pod** rồi mount vào từng container cần sử dụng.

Giả sử ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-files
  namespace: demo
data:
  application.properties: |
    service.name=catalog
    http.timeout.ms=2500
    feature.search.enabled=true
  logging.yaml: |
    level: info
    output: stdout
~~~

Trích đoạn trong Pod spec:

~~~yaml
containers:
  - name: app
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args: ["cat /etc/catalog/application.properties; sleep 3600"]
    volumeMounts:
      - name: app-settings
        mountPath: /etc/catalog
        readOnly: true
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
~~~

Container nhìn thấy:

~~~text
/etc/catalog/
├── application.properties
└── logging.yaml
~~~

Giá trị file chính là nội dung chuỗi `data` tương ứng. Việc mount **không chuyển chuỗi trong ConfigMap thành biến môi trường**; ứng dụng phải đọc file ở đúng đường dẫn.

### 5.1. Phân biệt `volumes` và `volumeMounts`

- `spec.volumes[]` là khai báo **nguồn volume ở cấp Pod**.
- `spec.containers[].volumeMounts[]` chỉ rõ **container nào mount volume**, mount vào đâu và read-only hay không.
- Hai container cùng Pod có thể mount cùng ConfigMap volume ở hai path khác nhau.
- Nếu container không mount, nó **không tự nhìn thấy** các file ConfigMap chỉ vì Pod có khai báo `volumes`.

Tách biệt này tương tự các loại volume Kubernetes khác như `emptyDir` hoặc PVC, nhưng **ConfigMap volume là nguồn cấu hình được quản lý qua API**, không phải nơi ứng dụng nên ghi dữ liệu runtime.

### 5.2. `items`: chọn key và đổi tên file

Không nhất thiết mount mọi key. Ví dụ:

~~~yaml
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
      items:
        - key: application.properties
          path: app.properties
        - key: logging.yaml
          path: nested/logging.yaml
~~~

Khi mount ở `/etc/catalog`:

~~~text
/etc/catalog/app.properties
/etc/catalog/nested/logging.yaml
~~~

Từ đó:

- `key` là tên dữ liệu **trong ConfigMap**.
- `path` là đường dẫn **tương đối bên trong mount root**.
- `items` cho phép chỉ xuất các key được liệt kê.
- Nếu một key liệt kê **không tồn tại** và nguồn không được đánh dấu optional phù hợp, volume setup có thể thất bại, khiến Pod chưa chạy được.

**Không dùng đường dẫn chứa `..`/absolute path tùy tiện** để vượt khỏi mount root; Kubernetes kiểm soát đường dẫn hợp lệ. Đọc Events khi khai báo path không được chấp nhận.

### 5.3. Quyền file `defaultMode` và `mode`

~~~yaml
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
      defaultMode: 0444
      items:
        - key: application.properties
          path: app.properties
          mode: 0444
~~~

`defaultMode` là quyền file mặc định, còn `items[].mode` có thể override cho từng file. `0444` là cách viết octal phổ biến trong YAML Kubernetes (chế độ đọc cho owner/group/others); khi chuyển qua JSON, quyền cần biểu diễn bằng số thập phân tương ứng, không copy một chuỗi octal rồi kỳ vọng JSON hiểu giống YAML.

Kubernetes không áp dụng file permission để biến ConfigMap thành kho bí mật: **thông tin không nhạy cảm mới nên nằm ở đây**. Nếu có ràng buộc UID/GID/`fsGroup`, phải xác minh cách volume được mount và quyền đọc thực tế của container.

### 5.4. Mount nguyên thư mục có thể che file trong image

Nếu image đã chứa:

~~~text
/etc/catalog/default.properties
/etc/catalog/schema.json
~~~

và bạn mount ConfigMap volume tại chính `/etc/catalog`, nội dung có sẵn tại mount path từ image thường **bị che** khi volume được mount. Đừng nghĩ Kubernetes tự merge file của image và file của ConfigMap.

Nếu muốn giữ file image và bổ sung một file, có thể:

1. Chọn **một thư mục mount riêng** như `/etc/catalog/runtime-config` rồi chỉnh app đọc ở đó.
2. Dùng init container và `emptyDir` để xây dựng một tập file cuối cùng (nếu cần, có kiểm soát quyền).
3. Dùng `subPath` để mount một file vào vị trí riêng, **nhưng phải chấp nhận hạn chế cập nhật** được nêu ngay sau đây.

### 5.5. `subPath`: tránh che thư mục, nhưng mất cập nhật động

Trích đoạn:

~~~yaml
volumeMounts:
  - name: app-settings
    mountPath: /etc/catalog/application.properties
    subPath: application.properties
    readOnly: true
volumes:
  - name: app-settings
    configMap:
      name: catalog-files
~~~

Ở đây bạn mount **một file** từ ConfigMap vào đường dẫn cụ thể, có thể tránh che cả thư mục `/etc/catalog`. **Đổi lại, container dùng ConfigMap volume qua `subPath` không nhận được những cập nhật ConfigMap tự động như khi mount nguyên thư mục**.

Nếu bạn cần cập nhật file mà không restart Pod, **tránh `subPath`** cho file ConfigMap đang trông đợi hot reload. Hãy dùng mount thư mục riêng và cơ chế re-read/reload của ứng dụng.

### 5.6. `projected` volume

Trong Pod phức tạp, `projected` volume có thể kết hợp nhiều nguồn (ConfigMap, Secret, Downward API, token được phát hành tương ứng). Ví dụ chỉ gộp hai ConfigMap:

~~~yaml
volumes:
  - name: combined-config
    projected:
      sources:
        - configMap:
            name: catalog-files
        - configMap:
            name: additional-files
~~~

Đây là **cơ chế nâng cao**, chỉ dùng khi nguồn thật sự tồn tại và các đường dẫn/file không xung đột theo quy tắc projection. Nó không biến Secret thành dữ liệu không nhạy cảm hoặc làm dữ liệu ConfigMap tự an toàn hơn.

## 6. Thời điểm cập nhật: khác biệt quyết định giữa env và volume

Đây là phần quan trọng nhất khi vận hành.

| Khi ConfigMap `data` thay đổi | `env/configMapKeyRef` | `envFrom/configMapRef` | ConfigMap volume mount nguyên thư mục | ConfigMap volume qua `subPath` |
| --- | --- | --- | --- | --- |
| Container **đang chạy** có giá trị mới ngay? | **Không** | **Không** | **Không tức thì**; kubelet cập nhật sau một khoảng trễ | **Không tự cập nhật** |
| Cần tạo container mới để nhận giá trị mới? | Thường **có** | Thường **có** | Không nhất thiết, nếu file được cập nhật và app đọc lại | Thường cần tạo lại Pod/container phù hợp |
| App cần hỗ trợ reload? | Không có kênh env tự reload; app phải dùng cách khác hoặc restart | Tương tự | **Có**, nếu muốn ứng dụng thay đổi hành vi không cần restart | Không trông chờ hot reload |
| Dễ dùng cho script/12-factor env? | Có | Có | Chỉ nếu app đọc file |
| Dễ dùng cho YAML/properties lớn nhiều dòng? | Không tối ưu | Không tối ưu | **Có** | Có nhưng có hạn chế update |

### 6.1. Environment được hình thành khi container được khởi tạo

Giả sử:

~~~text
10:00 ConfigMap LOG_LEVEL=info
10:01 Container A bắt đầu → môi trường LOG_LEVEL=info
10:10 ConfigMap đổi LOG_LEVEL=debug
10:11 Container A vẫn đang chạy → LOG_LEVEL=info
10:20 Deployment tạo Pod mới → Container B có thể nhận LOG_LEVEL=debug
~~~

Kubernetes **không sửa trực tiếp environment của tiến trình đã tồn tại** khi ConfigMap được cập nhật. Nếu container trong cùng Pod được khởi tạo lại, instance mới có thể đọc dữ liệu hiện tại; nhưng với triển khai theo controller, cách chủ động và kiểm soát được là **rollout Pod template**, đồng thời xác nhận mỗi Pod mới lấy đúng cấu hình.

### 6.2. File ConfigMap có thể cập nhật sau một khoảng trễ

Với volume mount thông thường, kubelet theo dõi/lấy dữ liệu ConfigMap qua cơ chế cache/watch và đồng bộ volume vào Pod. Khi ConfigMap được sửa, nội dung file có thể xuất hiện bản mới **sau độ trễ của cache và chu kỳ đồng bộ kubelet**, không phải ngay trong cùng mili-giây.

Ứng dụng vẫn cần:

- **Đọc lại file** khi xử lý request hoặc theo chu kỳ, hoặc
- **Theo dõi thay đổi một cách phù hợp** với cơ chế cập nhật file của Kubernetes, hoặc
- **Nhận tín hiệu reload** và mở lại file.

Một số ứng dụng chỉ đọc config **một lần lúc startup**. Với chúng, dù file trên disk đã cập nhật, hành vi ứng dụng **vẫn giữ cấu hình cũ** cho tới khi reload/restart. Một số ứng dụng giữ file descriptor cũ; cơ chế cập nhật volume bằng thay đổi liên kết file khiến việc **mở lại file path** quan trọng.

### 6.3. Kubelet không tự restart Pod vì ConfigMap thay đổi

Sửa ConfigMap `orders-env`:

~~~bash
# Lệnh quan sát, không phải thao tác rollout:
kubectl -n demo get configmap orders-env -o yaml
kubectl -n demo get deployment orders-config-demo -o yaml
~~~

không làm cho `Deployment.spec.template` tự đổi. Deployment controller thường **không tạo ReplicaSet mới** chỉ vì ConfigMap được tham chiếu đã đổi `data`.

Muốn ứng dụng nhận env mới theo quy trình quản lý Deployment, sau khi sửa ConfigMap có thể thực hiện:

~~~bash
# CHỈ trên Deployment lab hoặc workload đã được phép rollout:
kubectl -n demo rollout restart deployment/orders-config-demo
kubectl -n demo rollout status deployment/orders-config-demo
~~~

`rollout restart` thay annotation trong Pod template để controller tạo Pod mới. Nó không sửa ConfigMap và không tự hiểu phiên bản cấu hình đã được kiểm thử; vì vậy cần giữ nguồn cấu hình/version rõ ràng. Với StatefulSet, DaemonSet hoặc Job, cơ chế cập nhật có đặc thù riêng; không sao chép lệnh Deployment sang mọi loại workload.

### 6.4. Tại sao một số nhóm dùng ConfigMap versioning?

Một mẫu triển khai an toàn là tạo ConfigMap **theo phiên bản hoặc content hash**:

~~~text
catalog-config-v1 → Pod template v1 tham chiếu v1
catalog-config-v2 → Pod template v2 tham chiếu v2
~~~

Khi tham chiếu đổi từ v1 sang v2, **Pod template thay đổi** và Deployment rollout rõ ràng. Những công cụ như **Kustomize `configMapGenerator`** có thể tạo tên chứa hash nội dung, hoặc Helm chart có thể đặt **checksum annotation** lên Pod template để phát hiện thay đổi nội dung ConfigMap.

**Không có cơ chế "tự đổi image/rollout" mặc định** chỉ vì bạn đặt ConfigMap tên đẹp. Nếu dùng GitOps/Helm/Kustomize, cần hiểu công cụ tạo tên/annotation và tránh sửa tay ConfigMap rồi bị hệ thống reconcile trả về giá trị cũ.

### 6.5. ConfigMap `immutable`

Kubernetes hỗ trợ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: demo
immutable: true
data:
  APP_MODE: "staging"
~~~

Sau khi đánh dấu immutable, bạn không thể sửa `data`/`binaryData` của **cùng đối tượng** theo cách thông thường. Điều này hữu ích khi cấu hình đã được version/pin, giảm vô tình sửa dữ liệu đang được Pod dùng. Nếu cần thay đổi, tạo **ConfigMap mới với tên/version mới** và cập nhật Pod template.

**Không xóa rồi tạo lại ConfigMap đang được mount trong Pod production chỉ để vượt immutable**. Kubelet và tham chiếu volume có cache/lifecycle riêng; cách an toàn hơn là tên mới và rollout được kiểm soát.

## 7. Ba kiểu inject trong một Pod: mối quan hệ và ưu tiên

Đọc sơ đồ:

~~~text
ConfigMap app-env
  data.APP_MODE="lab"
  data.LOG_LEVEL="info"
  data.WELCOME_MESSAGE="hello"
      |
      +── configMapKeyRef(APP_MODE) → env APP_MODE=lab
      |
      +── envFrom(prefix=CFG_)      → CFG_APP_MODE=lab
      |                               CFG_LOG_LEVEL=info
      |                               CFG_WELCOME_MESSAGE=hello
      |
ConfigMap app-files
  data.app.properties="..."        → volume /etc/app/app.properties
  data.logging.yaml="..."         → volume /etc/app/logging.yaml
~~~

Cả ba có thể cùng tồn tại trong **một container**, nhưng mỗi kênh có hợp đồng riêng:

- **Single key:** biết đúng tên env, chỉ nhận giá trị cần thiết.
- **envFrom:** nhận nhiều biến, cần kiểm soát naming và precedence.
- **Volume:** đọc file, có khả năng cập nhật động nếu không dùng `subPath` và ứng dụng reload.

### 7.1. Tính nhất quán giữa các kênh

Giả sử ConfigMap `app-env` và `app-files` được cập nhật gần nhau. Environment của Pod A có thể giữ phiên bản cũ, trong khi file volume được kubelet cập nhật bản mới. **Kubernetes không cung cấp giao dịch nguyên tử xuyên qua nhiều ConfigMap, environment và file volume**.

Đối với ứng dụng yêu cầu **cùng một revision cấu hình**, nên:

1. Đóng gói những thông số cần đồng bộ theo một bản version cấu hình có kiểm soát.
2. Dùng tên hash/version và Pod template rollout, hoặc cơ chế reload có validation.
3. Chỉ báo Ready sau khi ứng dụng đã nạp **bộ cấu hình nhất quán**.
4. Theo dõi config version trong metrics/logs **không chứa dữ liệu bí mật**.

### 7.2. Không nên lạm dụng envFrom cho config file

Đưa một file YAML nhiều dòng qua env var bằng `envFrom` có thể:

- Làm tên key không hợp lệ cho environment ở một số phiên bản/loại runtime.
- Làm ứng dụng khó debug vì giá trị nhiều dòng được truyền qua env.
- Gây lỗi khi shell/script cố parse JSON/YAML bằng chuỗi không được escape đúng.
- Đưa thông tin cấu hình dư thừa vào environment của mọi tiến trình trong container.

Nếu ứng dụng có cơ chế đọc file `application.yaml`, mount ConfigMap volume thường tự nhiên hơn.

## 8. Lab hoàn chỉnh: một Deployment đọc ConfigMap theo cả ba cách

Lab này chủ ý dùng một container **BusyBox quan sát cấu hình**, không phải ứng dụng production. Nó cho bạn thấy đồng thời:

1. `APP_MODE` được lấy từ **một key** của ConfigMap.
2. `CFG_APP_MODE`, `CFG_LOG_LEVEL` và `CFG_WELCOME_MESSAGE` được inject bằng **envFrom có prefix**.
3. `app.properties` và `logging.yaml` xuất hiện dưới `/etc/orders` từ **ConfigMap volume**.
4. Khi sửa ConfigMap, biến env **không đổi trong container cũ**, nhưng file được ứng dụng đọc lại **có thể phản ánh bản mới** sau một khoảng trễ.
5. `kubectl rollout restart` tạo Pod mới để nhận env mới.

### 8.1. Điều kiện tiên quyết và phạm vi

- Một cluster thực hành và namespace `demo` được cấp quyền; không chạy trên namespace production/shared nếu chưa phê duyệt.
- Quyền đọc/tạo/cập nhật ConfigMap và Deployment trong namespace đó.
- Node có thể kéo image `busybox:1.36` hoặc image tương đương được tổ chức cho phép.
- Đảm bảo không có tài nguyên trùng tên `orders-env`, `orders-files` và `orders-config-demo` do người khác sở hữu.
- Không đưa password/token thật vào lab; các giá trị chỉ là minh họa.

Lưu toàn bộ YAML dưới đây thành file `orders-config-demo.yaml` trong máy lab:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-env
  namespace: demo
  labels:
    app: orders-config-demo
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
  WELCOME_MESSAGE: "Hello from ConfigMap"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-files
  namespace: demo
  labels:
    app: orders-config-demo
data:
  app.properties: |
    http.timeout.ms=3000
    feature.search.enabled=true
    report.format=plain
  logging.yaml: |
    level: info
    output: stdout
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-config-demo
  namespace: demo
  labels:
    app: orders-config-demo
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: orders-config-demo
  template:
    metadata:
      labels:
        app: orders-config-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Container started with env:"
              printf 'APP_MODE=%s\n' "$APP_MODE"
              printf 'CFG_APP_MODE=%s\n' "$CFG_APP_MODE"
              printf 'CFG_LOG_LEVEL=%s\n' "$CFG_LOG_LEVEL"
              printf 'CFG_WELCOME_MESSAGE=%s\n' "$CFG_WELCOME_MESSAGE"
              while true; do
                echo "Config file at $(date -u):"
                cat /etc/orders/app.properties
                sleep 15
              done
          envFrom:
            - prefix: CFG_
              configMapRef:
                name: orders-env
          env:
            - name: APP_MODE
              valueFrom:
                configMapKeyRef:
                  name: orders-env
                  key: APP_MODE
            - name: CONFIG_DIR
              value: "/etc/orders"
          volumeMounts:
            - name: file-config
              mountPath: /etc/orders
              readOnly: true
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -r /etc/orders/app.properties
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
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
        - name: file-config
          configMap:
            name: orders-files
            defaultMode: 0444
            items:
              - key: app.properties
                path: app.properties
              - key: logging.yaml
                path: logging.yaml
~~~

**Giải thích các lựa chọn của manifest:**

| Thành phần | Ý nghĩa trong lab |
| --- | --- |
| `orders-env` | Dữ liệu cấu hình ngắn dùng qua env |
| `orders-files` | Dữ liệu file nhiều dòng dùng qua volume |
| `replicas: 1` | Chỉ một Pod để dễ so sánh trước/sau rollout |
| `envFrom.prefix: CFG_` | Tạo các biến `CFG_*` từ tất cả key hợp lệ |
| `env.APP_MODE.configMapKeyRef` | Lấy đúng key `APP_MODE`, tên env do Pod định nghĩa |
| `CONFIG_DIR.value` | Chỉ ra hằng số trực tiếp, **không phải** ConfigMap |
| `volumeMounts: /etc/orders` | Nạp hai file từ ConfigMap volume vào container |
| `items` | Chỉ xuất hai key file cần thiết |
| `readinessProbe` | Kiểm tra file đọc được, không kiểm tra ứng dụng business |
| `automountServiceAccountToken: false` | Container quan sát không cần token Kubernetes API |
| `runAsNonRoot`, capabilities drop | Hạn chế đặc quyền cho lab |

**Giới hạn:** BusyBox chỉ in env lúc startup và đọc file mỗi 15 giây; nó không phải đại diện cho tất cả ứng dụng. Ứng dụng thực có thể đọc config một lần, cache dữ liệu hoặc yêu cầu cơ chế reload riêng. Các image public/tag chỉ là ví dụ; production cần image đã kiểm thử và pin digest theo quy trình.

### 8.2. Tạo và kiểm tra tài nguyên

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace demo

# Chỉ nếu bạn được phép và namespace demo chưa tồn tại:
# kubectl create namespace demo

# Áp dụng CHỈ trong namespace lab đã xác minh.
kubectl apply -f orders-config-demo.yaml

kubectl -n demo rollout status deployment/orders-config-demo --timeout=180s
kubectl -n demo get configmaps -l app=orders-config-demo
kubectl -n demo get deployment orders-config-demo
kubectl -n demo get pods -l app=orders-config-demo -o wide
~~~

Khi Pod Ready, kiểm tra:

~~~bash
# Đọc environment đã được inject của container trong Pod lab.
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_WELCOME_MESSAGE

# Đọc file do volume mount.
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/app.properties
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/logging.yaml
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=20
~~~

Kết quả kỳ vọng (giả sử Pod đọc cấu hình lần đầu và chưa có thay đổi):

~~~text
APP_MODE                 → training
CFG_APP_MODE             → training
CFG_LOG_LEVEL            → info
CFG_WELCOME_MESSAGE      → Hello from ConfigMap

/etc/orders/app.properties:
  http.timeout.ms=3000
  feature.search.enabled=true
  report.format=plain
~~~

Nếu env thiếu hoặc Pod chưa Ready, **đừng restart nhiều lần trước khi đọc Events**. Xem ConfigMap đúng namespace, tên key, `describe pod`, `CreateContainerConfigError`, `FailedMount` hoặc `ImagePullBackOff`.

### 8.3. Thử cập nhật ConfigMap dùng làm file

Mở chỉnh sửa **ConfigMap lab**:

~~~bash
kubectl -n demo edit configmap orders-files
~~~

Trong `data.app.properties`, đổi:

~~~properties
http.timeout.ms=3000
feature.search.enabled=true
report.format=plain
~~~

thành:

~~~properties
http.timeout.ms=5000
feature.search.enabled=false
report.format=plain
~~~

Giữ cú pháp YAML hợp lệ rồi lưu. Xác minh object mới:

~~~bash
kubectl -n demo get configmap orders-files -o yaml
kubectl -n demo get pod -l app=orders-config-demo -o wide

# Quan sát file trong container, thử lại sau khi kubelet đồng bộ.
kubectl -n demo exec deployment/orders-config-demo -c observer -- cat /etc/orders/app.properties
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=30
~~~

**Kỳ vọng:** sau một khoảng trễ đồng bộ, file mount trực tiếp có thể phản ánh `5000` và `false`, đồng thời command BusyBox trong vòng lặp bắt đầu in nội dung mới. Không có `subPath` trong manifest, và ứng dụng mẫu **chủ động đọc lại file mỗi vòng**.

Nếu ConfigMap API đã đổi mà file chưa đổi ngay, đừng kết luận controller hỏng trong vài giây đầu. Xem kubelet sync/caching, Pod đã mount đúng volume chưa và app có mở lại file path không. **Không có SLA cập nhật tức thì** cho volume projection.

### 8.4. Thử cập nhật ConfigMap dùng làm environment

Tiếp theo, chỉ sửa ConfigMap `orders-env` của lab:

~~~bash
kubectl -n demo edit configmap orders-env
~~~

Đổi:

~~~yaml
data:
  APP_MODE: "training"
  LOG_LEVEL: "info"
  WELCOME_MESSAGE: "Hello from ConfigMap"
~~~

thành:

~~~yaml
data:
  APP_MODE: "updated"
  LOG_LEVEL: "debug"
  WELCOME_MESSAGE: "Hello after update"
~~~

Kiểm tra ConfigMap trên API server:

~~~bash
kubectl -n demo get configmap orders-env -o yaml
~~~

**Trước khi restart Deployment**, đọc environment trong container vẫn đang chạy:

~~~bash
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=25
~~~

Thông thường bạn vẫn thấy:

~~~text
APP_MODE=training
CFG_LOG_LEVEL=info
~~~

vì env là snapshot của container **đã khởi tạo trước khi ConfigMap thay đổi**. Đây là hành vi dự kiến, không phải Kubernetes "không nhận" ConfigMap.

### 8.5. Rollout để container mới nạp environment mới

~~~bash
# Chỉ Deployment lab được phép cập nhật.
kubectl -n demo rollout restart deployment/orders-config-demo
kubectl -n demo rollout status deployment/orders-config-demo --timeout=180s

# Pod mới có thể có tên/UID khác.
kubectl -n demo get pods -l app=orders-config-demo -o wide

# Container mới sẽ được tạo với env từ ConfigMap hiện hành.
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv APP_MODE
kubectl -n demo exec deployment/orders-config-demo -c observer -- printenv CFG_LOG_LEVEL
kubectl -n demo logs deployment/orders-config-demo -c observer --tail=20
~~~

Kết quả kỳ vọng:

~~~text
APP_MODE=updated
CFG_LOG_LEVEL=debug
~~~

Trong thời gian RollingUpdate, có thể có Pod cũ và Pod mới cùng tồn tại. Lệnh `kubectl exec deployment/...` chọn một Pod phù hợp, nên nếu kết quả khó hiểu khi rollout chưa hoàn tất, hãy lấy **tên Pod và UID thật** rồi `exec pod/TEN_POD` cụ thể. Khi triển khai nhiều replica, điều quan trọng là xác minh **tất cả Pod mới** sử dụng cấu hình cùng revision.

### 8.6. Phục hồi và dọn lab

Khi hoàn tất, chỉ xóa ba tài nguyên trong `orders-config-demo.yaml`:

~~~bash
kubectl -n demo delete -f orders-config-demo.yaml
kubectl -n demo get deployments,configmaps -l app=orders-config-demo
~~~

**Không xóa namespace `demo`** nếu nó còn tài nguyên của người khác; không dùng lệnh xóa tất cả ConfigMap/Pod trong mọi namespace. Nếu lab được quản lý bằng GitOps, cần dọn **nguồn manifest** theo quy trình của nhóm để automation không tự tạo lại.

## 9. Các lỗi thường gặp và cách xác định nguyên nhân

### 9.1. Pod báo `CreateContainerConfigError`

**Triệu chứng:** Pod đã được tạo nhưng container không bắt đầu; `kubectl get pods` có thể hiện `CreateContainerConfigError`.

Nguyên nhân thường gặp:

- `env.valueFrom.configMapKeyRef.name` sai.
- `key` yêu cầu không tồn tại trong `data` của ConfigMap.
- ConfigMap ở namespace khác với Pod.
- Pod template tham chiếu ConfigMap đã bị xóa/đổi tên.

Hướng điều tra:

~~~bash
kubectl -n demo describe pod TEN_POD
kubectl -n demo get pod TEN_POD -o yaml
kubectl -n demo get configmap orders-env -o yaml
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Không cần tìm log ứng dụng nếu container **chưa từng start**. Trước tiên xem Events mô tả thiếu ConfigMap/key nào.

### 9.2. Volume báo `FailedMount`

**Triệu chứng:** Pod Pending hoặc ContainerCreating kéo dài; Events có lỗi mount ConfigMap volume.

Kiểm tra:

- `spec.volumes[].configMap.name` đúng không?
- ConfigMap đã tồn tại ở **đúng namespace** chưa?
- Nếu dùng `items`, các `key` được liệt kê có tồn tại không?
- `path` có hợp lệ không, `mountPath` có trùng/che dữ liệu quan trọng không?
- Kubelet có truy cập được dữ liệu và hoàn tất volume setup không?

~~~bash
kubectl -n demo describe pod TEN_POD
kubectl -n demo get configmap orders-files -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

Không vội đổ lỗi cho CSI/PVC: ConfigMap volume được Kubernetes cung cấp từ dữ liệu API, **không phải PVC cần StorageClass**, dù kubelet/node còn có thể gặp lỗi hệ thống khác.

### 9.3. `envFrom` không tạo một số biến

Lý do có thể:

- Có `prefix` nhưng kiểm tra tên biến **không có prefix**.
- Key không được runtime/kubelet chấp nhận làm tên env.
- Biến bị entry `env` riêng ghi đè.
- Nguồn `envFrom` khác xuất hiện sau và ghi đè.
- Pod chưa được tạo lại sau khi ConfigMap thay đổi.
- Tham chiếu ConfigMap tùy chọn bị thiếu.

Đối chiếu **tên env thực**, Pod template và Events. Nếu image không có shell/`printenv`, có thể dùng log startup an toàn hoặc công cụ debug có quyền phù hợp, nhưng **không dump toàn bộ environment chứa Secret**.

### 9.4. File đổi rồi nhưng ứng dụng vẫn dùng cấu hình cũ

Có thể:

- Ứng dụng chỉ đọc file một lần lúc startup.
- Ứng dụng cache giá trị trong memory.
- Ứng dụng giữ file descriptor cũ thay vì mở lại path.
- Bạn đang mount bằng `subPath` nên không có projection update động.
- Kubelet chưa đồng bộ bản mới.
- Pod đã tham chiếu **một ConfigMap version khác**.
- Một sidecar/init container đã copy config sang `emptyDir` lúc startup mà chưa copy lại.

Cần kiểm tra **hai lớp riêng**:

1. **File trong container hiện có chứa giá trị mới chưa?** Dùng `kubectl exec ... -- cat PATH` nếu image/permission cho phép.
2. **Ứng dụng có đọc/reload giá trị đó chưa?** Xem log/metric/config revision endpoint của app.

Đừng chỉ dựa vào `kubectl get configmap -o yaml` rồi khẳng định app đã áp dụng cấu hình.

### 9.5. Pod Running nhưng không Ready sau khi đổi cấu hình

Một ứng dụng có thể khởi chạy bình thường nhưng readiness thất bại vì file cấu hình sai schema, thiếu endpoint, không kết nối được dependency hoặc đọc sai port/path.

~~~bash
kubectl -n demo get pods -o wide
kubectl -n demo describe pod TEN_POD
kubectl -n demo logs TEN_POD -c TEN_CONTAINER --tail=100
kubectl -n demo logs TEN_POD -c TEN_CONTAINER --previous --tail=100
~~~

`--previous` chỉ có dữ liệu khi có lần chạy container trước và log chưa bị dọn. Readiness failure **không trực tiếp restart** container; nếu restartCount tăng, cần kiểm tra thêm liveness/startup/OOM hoặc tiến trình tự exit.

### 9.6. ConfigMap bị GitOps/Helm đưa về giá trị cũ

Nếu một nhóm quản lý ConfigMap qua GitOps/IaC/Helm, `kubectl edit` trực tiếp có thể bị reconcile về manifest đã khai báo. Hãy:

1. Tìm **nguồn sự thật** và người sở hữu cấu hình.
2. Chỉnh sửa ở repository/values/template phù hợp.
3. Đảm bảo thay đổi đã được review/test.
4. Quan sát ConfigMap và Pod template cùng revision sau deploy.
5. Kiểm tra ứng dụng thực sự nhận cấu hình đúng.

Không tiếp tục `kubectl edit` lặp đi lặp lại khi automation đang sở hữu field.

### 9.7. Bảng tổng hợp sự cố

| Triệu chứng | Lớp cần kiểm tra trước | Lệnh/điểm quan sát |
| --- | --- | --- |
| `ConfigMap NotFound` | Tên, namespace, thứ tự tạo resource | `get configmap`, `describe pod` |
| Missing key trong `configMapKeyRef` | `data`, tên key, `optional` | `get cm -o yaml`, Events |
| `envFrom` thiếu biến | `prefix`, tên key, override, container startup time | `get pod -o yaml`, logs/`printenv` |
| `FailedMount` | `volumes.configMap`, `items`, mount path | `describe pod` |
| File có bản mới nhưng app cũ | App reload/file descriptor/cache | `exec cat`, app logs/metrics |
| File không đổi sau ConfigMap edit | Kubelet sync, `subPath`, tham chiếu version | `get pod -o yaml`, `get cm -o yaml` |
| Env không đổi | Env snapshot của container đang chạy | `rollout restart` có kiểm soát |
| ConfigMap thay đổi nhưng Deployment không rollout | Pod template không đổi | `rollout history`, `get deploy -o yaml` |
| Pod crash sau đổi config | Parse/config validation, missing dependency | `logs --previous`, Events, exit code |
| ConfigMap lại về bản cũ | GitOps/IaC/Helm reconcile | Owner/source of truth, revision |
| File permission denied | User/group, `defaultMode`, mount, policy | `describe pod`, container user/volume mode |
| Không được đọc ConfigMap bằng kubectl | RBAC | `kubectl auth can-i get configmaps -n demo` |

## 10. Bảo mật và khả năng vận hành

### 10.1. ConfigMap không phải Secret

| Dữ liệu | ConfigMap? | Vì sao? |
| --- | --- | --- |
| Log level, feature flags không nhạy cảm | **Phù hợp** | Cấu hình không bí mật |
| Thời gian timeout và tên dịch vụ | Thường phù hợp | Phụ thuộc quy định nội bộ về thông tin hệ thống |
| Database password | **Không** | Credential cần Secret/secret manager |
| OAuth refresh token / API token | **Không** | Thông tin xác thực có thể bị lạm dụng |
| TLS private key | **Không** | Khóa riêng phải được bảo vệ |
| Public certificate / CA bundle | Có thể phù hợp | Không phải private key, cần xem quy trình trust |
| URL nội bộ có embedded credentials | **Không** | Dù key tên `URL` vẫn chứa bí mật |

**Secret cũng cần RBAC, encryption at rest và quản trị vòng đời**, không nên coi việc đổi `kind: ConfigMap` sang `kind: Secret` là đủ để đạt an toàn.

### 10.2. Nguyên tắc ít quyền

- Container chỉ nhận **những key cần dùng**; hạn chế `envFrom` quá rộng khi ConfigMap chứa nhiều cấu hình dành cho các thành phần khác.
- Hạn chế mount Secret/ConfigMap thừa vào sidecar; chia sẻ Pod không đồng nghĩa chia sẻ mọi quyền/dữ liệu.
- Dùng `readOnly: true` khi mount file cấu hình; ConfigMap volume vốn không phải nguồn ghi dữ liệu runtime.
- Không cấp quyền `list/watch configmaps` rộng cho ServiceAccount ứng dụng nếu ứng dụng không trực tiếp gọi Kubernetes API.
- Tắt mount ServiceAccount token khi Pod không cần Kubernetes API bằng `automountServiceAccountToken: false`, nếu phù hợp với workload.
- Giới hạn quyền sửa ConfigMap production bằng RBAC và review; cấu hình sai có thể gây outage dù không bí mật.

### 10.3. Quản lý phiên bản, rollback và thay đổi rủi ro

Một đổi cấu hình có thể nguy hiểm ngang đổi image:

- `LOG_LEVEL=debug` làm tăng lượng logs và chi phí lưu trữ.
- `HTTP_TIMEOUT_MS` quá thấp có thể tạo retry storm.
- Feature flag không tương thích schema có thể gây lỗi nghiệp vụ.
- Cấu hình địa chỉ backend sai làm Pod NotReady hoặc mất kết nối.

Hãy quản lý cấu hình như code: có review, kiểm tra schema, phạm vi môi trường, rollout/canary khi cần, điều kiện rollback và giám sát error rate/latency/restarts. **Rollback Pod template không tự khôi phục ConfigMap mutable đã bị sửa riêng**; phải khôi phục đúng ConfigMap revision hoặc versioned reference.

### 10.4. Chú ý với autoscaling và restart

Khi HPA tăng số Pod, **Pod mới** nhận env từ ConfigMap hiện tại, trong khi **Pod cũ** còn env từ lúc được tạo. Nếu mutable ConfigMap đã thay đổi mà không rollout, một Deployment có thể có **hai nhóm Pod dùng giá trị env khác nhau** dù cùng image/tag.

Điều này có thể gây lỗi khó tái hiện, vì request đến Pod mới cho kết quả khác Pod cũ. Với cấu hình quan trọng, dùng versioned ConfigMap và rollout rõ ràng; quan sát config revision cùng Pod UID/image trên dashboard.

## 11. Case study: cập nhật timeout cho một API có bốn replica

Giả sử Deployment `payments-api` có bốn Pod. Cấu hình hiện tại:

~~~text
ConfigMap payments-env:
  PAYMENT_TIMEOUT_MS=1000
  RETRY_LIMIT=2

Pod template:
  envFrom: payments-env

ConfigMap payments-files:
  routing.yaml:
    preferred-region: ap-southeast-1

Pod template:
  volume: payments-files → /etc/payments/routing.yaml
~~~

Nhóm vận hành muốn tăng timeout từ `1000` lên `3000` vì upstream đang chậm.

### 11.1. Cách thay đổi dễ gây nhầm lẫn

Một người sửa ConfigMap `payments-env` trực tiếp, rồi chạy:

~~~bash
kubectl -n demo get configmap payments-env -o yaml
~~~

và thấy `PAYMENT_TIMEOUT_MS=3000`. Họ kết luận tất cả Pod đã dùng timeout mới.

**Kết luận này sai** nếu Pod cũ được khởi tạo trước khi sửa ConfigMap: environment của tiến trình đang chạy vẫn chứa `1000`. Nếu HPA hoặc controller tạo thêm Pod, Pod mới có thể nhận `3000`, dẫn tới cấu hình không đồng nhất trong cùng Deployment.

### 11.2. Quy trình đúng

1. Xác minh owner GitOps/IaC, cấu hình đúng namespace và tác động timeout/retry.
2. Tạo ConfigMap version mới hoặc cập nhật theo quy trình declarative đã phê duyệt.
3. Đảm bảo **Pod template thay đổi** (tham chiếu version mới hoặc checksum annotation) để rollout có revision rõ ràng.
4. Theo dõi `rollout status`, số Pod Ready/Available, image, config revision và log khởi động.
5. Kiểm tra mọi Pod mới nạp cùng `PAYMENT_TIMEOUT_MS=3000`, không chỉ ConfigMap API.
6. Giám sát p95/p99 latency, tỷ lệ lỗi, số retry, áp lực backend và khả năng timeout mới phù hợp.
7. Có kế hoạch rollback **cả Pod template và ConfigMap version**, không chỉ undo Deployment.

### 11.3. Nếu sửa file `routing.yaml` thì sao?

Nếu mounted nguyên thư mục ConfigMap và ứng dụng hỗ trợ reload, kubelet có thể cập nhật file sau độ trễ, sau đó ứng dụng nạp lại. Nhưng nếu ứng dụng đọc file lúc startup hoặc mount bằng `subPath`, việc cập nhật ConfigMap **không làm ứng dụng đổi routing ngay**.

**Bài học:** phải kiểm tra **đường đi của cấu hình** từ API → container env/file → code ứng dụng → hành vi thực tế. Không lấy trạng thái ConfigMap API làm bằng chứng duy nhất.

## 12. Bài tập và tự kiểm tra

### Bài tập 1 — Chọn cách inject

Một ứng dụng Java nhận ba biến `SPRING_PROFILES_ACTIVE`, `LOG_LEVEL`, `REQUEST_TIMEOUT_MS` qua environment. Bạn muốn chỉ dùng `LOG_LEVEL`, giữ tên env khác tên key trong ConfigMap. Dùng cách nào?

**Gợi ý đáp án:** `env[].name` kết hợp `valueFrom.configMapKeyRef`. Cách này chọn key cụ thể và cho phép đổi tên biến.

### Bài tập 2 — `envFrom` có prefix

ConfigMap có `APP_MODE=dev` và `LOG_LEVEL=info`. Container khai báo:

~~~yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-env
~~~

Tên biến nhận được là gì?

**Gợi ý đáp án:** `CFG_APP_MODE` và `CFG_LOG_LEVEL` (giả sử keys hợp lệ và ConfigMap có ở cùng namespace).

### Bài tập 3 — Trùng tên giữa `env` và `envFrom`

ConfigMap có `LOG_LEVEL=info`. Pod dùng `envFrom` nhập ConfigMap rồi khai báo `env: [{name: LOG_LEVEL, value: "warn"}]`. Giá trị cuối thường là gì?

**Gợi ý đáp án:** `warn` từ `env` khai báo cụ thể, ưu tiên hơn `envFrom`. Nên tránh cấu hình ghi đè ẩn trong manifest phức tạp.

### Bài tập 4 — Đổi key mà giữ tên env

ConfigMap có key `timeout.ms` với giá trị `"3000"`. Bạn muốn môi trường có biến `HTTP_TIMEOUT_MS`. Nên dùng gì để không phụ thuộc `timeout.ms` có hợp lệ làm env name không?

**Gợi ý đáp án:** `env.name: HTTP_TIMEOUT_MS` và `configMapKeyRef.key: timeout.ms`. `envFrom` không cho đổi tên riêng từng key như cách này.

### Bài tập 5 — Cấu hình thiếu

Pod có `configMapKeyRef.optional: false`, key được yêu cầu không tồn tại. Triệu chứng thường thấy và cách điều tra?

**Gợi ý đáp án:** Container có thể không start, có `CreateContainerConfigError` hoặc Events báo thiếu key. Dùng `kubectl describe pod` và `get configmap -o yaml` đúng namespace.

### Bài tập 6 — Cùng ConfigMap, hai namespace

Pod ở namespace `production` tham chiếu `configMapKeyRef.name: app-config`, nhưng ConfigMap chỉ tồn tại ở namespace `staging`. Có tự đọc được không?

**Gợi ý đáp án:** Không. ConfigMap là namespaced; Pod tham chiếu trong namespace của chính Pod. Phải quản lý ConfigMap phù hợp ở `production` theo quy trình, không cố thêm một trường namespace không được schema hỗ trợ vào `configMapKeyRef`.

### Bài tập 7 — File ConfigMap bị che

Image có sẵn `/etc/app/default.yaml`. Sau khi mount ConfigMap volume vào `/etc/app`, ứng dụng không thấy file cũ. Vì sao?

**Gợi ý đáp án:** Mount volume vào cùng đường dẫn thường **che nội dung có sẵn** ở mount path trong image. Dùng thư mục mount riêng hoặc thiết kế cách kết hợp config. Nếu chọn `subPath` cho một file, cần nhớ **không nhận update động**.

### Bài tập 8 — ConfigMap cập nhật nhưng env cũ

ConfigMap đổi `LOG_LEVEL` từ `info` sang `debug` nhưng Pod đã chạy hai giờ vẫn in `info`. Đây có phải lỗi kubelet?

**Gợi ý đáp án:** Không nhất thiết. Env là snapshot khi container được khởi tạo. Dùng rollout có kiểm soát để tạo Pod mới hoặc cơ chế ứng dụng khác, đồng thời xác nhận đúng ConfigMap.

### Bài tập 9 — File volume đổi nhưng app vẫn cũ

File `/etc/app/config.yaml` trong Pod đã cập nhật, nhưng app vẫn dùng `feature=false` cũ. Có hai lớp nào phải kiểm tra?

**Gợi ý đáp án:** File trên volume đã được cập nhật chưa; ứng dụng có đọc lại/reload giá trị không. Có thể app chỉ đọc một lần lúc startup hoặc giữ file descriptor cũ.

### Bài tập 10 — `subPath` và cập nhật

Container mount một file ConfigMap bằng `subPath`. Sau `kubectl edit configmap`, Pod vẫn thấy giá trị cũ. Hành vi này có phù hợp không?

**Gợi ý đáp án:** Có. ConfigMap volume qua `subPath` **không nhận các cập nhật động như mount nguyên thư mục**. Cần thiết kế mount khác hoặc rollout để Pod mới lấy cấu hình, không trông chờ refresh tức thì.

### Bài tập 11 — Immutable ConfigMap

Một ConfigMap có `immutable: true` đang được Deployment tham chiếu. Muốn đổi `APP_MODE` an toàn phải làm gì?

**Gợi ý đáp án:** Tạo **ConfigMap mới tên/version mới**, cập nhật Pod template tới tên mới, rollout và xác minh. Không sửa trực tiếp `data` của cùng immutable object hoặc xóa/recreate nóng trên production.

### Bài tập 12 — Env có hai phiên bản trong cùng Deployment

Deployment có ba Pod cũ dùng `TIMEOUT=1000`. Sau khi sửa mutable ConfigMap, HPA tạo thêm hai Pod có `TIMEOUT=3000`. Vì sao có sự khác nhau?

**Gợi ý đáp án:** Env được nạp khi container được tạo; Pod cũ vẫn có giá trị cũ, Pod mới nhận dữ liệu ConfigMap mới. Cần rollout/versioning để đồng bộ cấu hình giữa replicas.

### Bài tập 13 — Cấu hình nhạy cảm

Bạn cần truyền token đăng nhập tới một container. Đồng nghiệp đề xuất ConfigMap với key `API_TOKEN` vì YAML rất tiện. Có nên dùng?

**Gợi ý đáp án:** Không. Token là bí mật, cần **Secret/external secret manager** và chính sách RBAC/encryption phù hợp. Đừng đưa token vào ConfigMap, logs hoặc ticket.

### Bài tập 14 — ConfigMap volume không tạo PVC

Pod báo `FailedMount` khi mount ConfigMap; một bạn đề nghị cài StorageClass để giải quyết. Đây có phải hướng điều tra đầu tiên?

**Gợi ý đáp án:** Không. ConfigMap volume không phải PVC. Trước hết kiểm tra ConfigMap đúng namespace, tên, key trong `items`, permissions/path và Events của kubelet.

### Bài tập 15 — Cấu hình do GitOps sở hữu

Một người `kubectl edit` ConfigMap production thành công nhưng ít phút sau giá trị quay về trước. Có thể là gì?

**Gợi ý đáp án:** GitOps/Helm/IaC hoặc automation khác đang reconcile về source of truth. Chỉnh sửa ở repository/values đúng owner, review và rollout theo quy trình thay vì tiếp tục sửa tay.

## 13. Checklist vận hành và kết luận

Trước khi sử dụng ConfigMap:

- [ ] Đã xác minh **cluster/context, namespace** và quyền truy cập.
- [ ] Cấu hình **không chứa bí mật**; Secret/token/private key được xử lý riêng.
- [ ] Đã chọn `env`, `envFrom` hay volume theo **cách ứng dụng đọc cấu hình**.
- [ ] `configMapKeyRef.name/key`, `configMapRef.name` và `volumes.configMap.name` trỏ đúng object/key.
- [ ] Nếu dùng `envFrom`, keys có naming convention phù hợp và `prefix`/override được kiểm soát.
- [ ] Nếu dùng volume, `mountPath`/`items`/`defaultMode` được thiết kế, tránh che file quan trọng trong image.
- [ ] Đã biết **`subPath` không nhận config update động** như mount nguyên thư mục.
- [ ] Có default/validation nếu `optional: true` được sử dụng.
- [ ] Có resource requests/limits, probes và quyền tối thiểu phù hợp để rollout an toàn.

Khi thay đổi cấu hình:

- [ ] Đã kiểm tra ownership GitOps/Helm/IaC và quy trình review.
- [ ] Đã biết container đang chạy có dùng **env snapshot** hay **file reload**.
- [ ] Nếu cần đồng bộ env, tạo rollout/version rõ ràng và kiểm tra tất cả replicas.
- [ ] Nếu dùng file volume, đã tính đến kubelet sync delay và cách ứng dụng reload.
- [ ] Theo dõi **Pod UID, image/config revision**, readiness, Events, error rate, latency và logs không chứa bí mật.
- [ ] Có phương án rollback **cấu hình thực tế** cùng với Pod template, không chỉ undo Deployment.
- [ ] Dọn đúng ConfigMap/Deployment lab được sở hữu, không xóa tài nguyên namespace khác.

### So sánh cuối cùng

| Phương pháp | Phần YAML chính | Thế mạnh | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Một env key** | `env.valueFrom.configMapKeyRef` | Chính xác, đổi tên env, hợp đồng hẹp | Env không tự thay trong container đang chạy |
| **Nhiều env keys** | `envFrom.configMapRef` | Gọn, thuận tiện cho cấu hình 12-factor | Tên key/prefix/override và env snapshot |
| **ConfigMap volume** | `volumes.configMap` + `volumeMounts` | Giữ định dạng file, có thể được cập nhật | App cần reload; kubelet cập nhật không tức thì; `subPath` không hot update |

**Kết luận:** ConfigMap tách **cấu hình không nhạy cảm** khỏi image và đưa cấu hình đến Pod bằng các kênh có semantics khác nhau. **`configMapKeyRef` chọn một key, `envFrom` nạp nhiều key, còn volume tạo file**; lựa chọn đúng phụ thuộc cách ứng dụng tiêu thụ dữ liệu. Khi vận hành Kubernetes theo trạng thái mong muốn, chỉ sửa ConfigMap không đủ để kết luận ứng dụng đã nhận bản mới. Hãy xác minh **đối tượng API → Pod spec → env/file trong container → hành vi ứng dụng**, đồng thời quản lý rollout, quyền truy cập, Secret, logs, Service readiness và autoscaling một cách an toàn.
