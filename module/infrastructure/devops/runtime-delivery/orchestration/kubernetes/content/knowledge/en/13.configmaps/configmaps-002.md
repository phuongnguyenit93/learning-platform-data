# Tạo cấu hình từ literal, tệp và manifest khai báo

## 1. Tình huống và mục tiêu học tập

Một ứng dụng web dùng cùng container image cho môi trường development, staging và production nhưng có cấu hình khác nhau: mức log, chế độ hiển thị, thời gian retry, hoặc nội dung file cấu hình của web server. Nếu nhúng mọi giá trị vào image rồi build lại mỗi khi thay đổi, khó bảo đảm “một image được kiểm thử” chạy nhất quán ở nhiều môi trường. Nếu viết cấu hình trực tiếp vào Pod rồi sửa thủ công, nguồn sự thật dễ bị phân tán và khó truy vết.

**ConfigMap** là Kubernetes API object chứa dữ liệu cấu hình **không bí mật**, ở dạng các cặp khóa–giá trị. Workload có thể sử dụng dữ liệu đó qua biến môi trường, đối số lệnh hoặc file được mount. Cách tạo ConfigMap phù hợp ảnh hưởng đến tính lặp lại, khả năng review và kiểm soát thay đổi.

Bài thuộc chương **ConfigMap** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, gắn với việc triển khai và cập nhật Pod/Deployment, giám sát thay đổi cấu hình, phân quyền truy cập và vận hành workload trên cluster theo nguyên tắc **trạng thái mong muốn**.

Sau bài học, bạn có thể:

1. Giải thích cấu trúc `data` và `binaryData` của ConfigMap, phân biệt nó với Secret và các trường `metadata`.
2. Tạo ConfigMap bằng `kubectl create configmap --from-literal`, `--from-file`, `--from-env-file` và manifest YAML khai báo.
3. Dự đoán chính xác **tên key và giá trị** được tạo khi import nhiều file hoặc gán tên key tùy chỉnh.
4. Kiểm tra ConfigMap bằng các lệnh `kubectl get/describe`, dùng `--dry-run=client -o yaml` để xem trước mà chưa ghi lên API server.
5. Tiêu thụ ConfigMap qua `configMapKeyRef`, `envFrom` hoặc volume; giải thích khác biệt khi cập nhật dữ liệu.
6. Chọn cách quản lý cho lab, CI/CD hoặc GitOps và khắc phục lỗi thiếu key, namespace sai, dữ liệu không cập nhật.
7. Thực hành toàn bộ chuỗi tạo → kiểm tra → mount → thay đổi → quan sát → dọn dẹp trong namespace lab.

**Ranh giới bảo mật:** ConfigMap **không phải** nơi chứa password, bearer token, private key hoặc thông tin nhạy cảm. Trường `data` của ConfigMap có thể được đọc bởi bất kỳ danh tính nào được cấp quyền xem ConfigMap tương ứng. Với credential, dùng Secret và cơ chế quản lý bí mật chuyên dụng theo chính sách tổ chức.

## 2. Cấu trúc ConfigMap và các quy tắc dữ liệu

Một ConfigMap trong Kubernetes thường có dạng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-settings
  namespace: app-lab
  labels:
    app.kubernetes.io/name: web
data:
  APP_MODE: "demo"
  LOG_LEVEL: "info"
  RETRY_SECONDS: "5"
  application.properties: |
    feature.login=true
    web.theme=blue
```

Giải thích:

| Thành phần | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `apiVersion: v1` và `kind: ConfigMap` | Loại API object | Không phải Pod hay Deployment |
| `metadata.name` | Tên ConfigMap trong namespace | Pod cần tham chiếu đúng tên |
| `metadata.namespace` | Phạm vi namespace | Một Pod thường chỉ tham chiếu ConfigMap trong **cùng namespace** |
| `metadata.labels` | Nhãn quản trị để lọc/truy vết | Không phải dữ liệu cấu hình ứng dụng |
| `data` | Map từ key tới **chuỗi UTF-8** | Các giá trị YAML trong `data` phải được biểu diễn thành chuỗi |
| `binaryData` | Map từ key tới dữ liệu nhị phân đã **base64-encode** | Không phải cơ chế bảo mật hay mã hóa bí mật |
| `immutable` | Khi `true`, ngăn sửa dữ liệu trong vòng đời object | Muốn đổi nội dung phải dùng object mới hoặc quy trình xóa/tạo lại có kiểm soát |

### 2.1. Tên key và giá trị phải được hiểu đúng

Một key trong `data` hoặc `binaryData` chỉ chứa chữ, số, dấu `-`, `_` và `.`; không được trùng giữa hai map. Key thường được chọn theo tên biến môi trường hoặc tên file cấu hình cần mount, ví dụ `APP_MODE`, `server.conf`.

Giá trị trong `data` là **chuỗi**. Trong YAML, để tránh bị parser diễn giải như số hoặc boolean, hãy đặt trong dấu nháy:

```yaml
data:
  RETRIES: "3"          # Chuỗi "3"
  FEATURE_ENABLED: "true" # Chuỗi "true"
  MODE: "production"
```

Không viết `RETRIES: 3` rồi giả định API sẽ chấp nhận như chuỗi. Với file nhiều dòng, dùng khối `|` khi cần giữ các ký tự xuống dòng:

```yaml
data:
  application.yaml: |
    server:
      port: 8080
    logging:
      level: info
```

Dấu `|` mặc định bảo toàn newline cuối. Với công cụ đọc cấu hình nhạy cảm khoảng trắng hoặc newline, cần kiểm tra chính xác dữ liệu được mount sau khi tạo.

### 2.2. `binaryData` và giới hạn kích thước

Ví dụ giá trị chuỗi `hello` có một newline cuối được biểu diễn base64 là `aGVsbG8K`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: binary-demo
  namespace: app-lab
binaryData:
  example.bin: aGVsbG8K
```

`binaryData` thích hợp khi file cấu hình không phải UTF-8. Đây là **mã hóa biểu diễn** dữ liệu nhị phân, **không** bảo vệ dữ liệu khỏi người có quyền đọc ConfigMap.

Một ConfigMap có giới hạn kích thước dữ liệu khoảng **1 MiB** theo tài liệu Kubernetes. ConfigMap không phù hợp cho dữ liệu lớn, bộ dữ liệu làm việc, log, chứng thư khóa riêng hay nội dung thường xuyên thay đổi theo từng request. Những trường hợp đó nên dùng volume, object storage, Secret hoặc hệ thống cấu hình chuyên dụng tùy yêu cầu.

### 2.3. ConfigMap là đối tượng có vòng đời riêng với Pod

Cập nhật `ConfigMap.data` không đồng nghĩa API sẽ viết lại `Pod.spec` hoặc tạo Pod mới. Chỉ có cơ chế sử dụng cấu hình ở Pod (environment hay volume), kubelet, ứng dụng và các controller liên quan mới quyết định **khi nào** giá trị mới có hiệu lực.

Đây là nguyên tắc quan trọng cho bài thực hành cập nhật an toàn ở các phần sau.

## 3. Cách 1 — Tạo ConfigMap từ literal

`--from-literal=KEY=VALUE` phù hợp với vài giá trị ngắn, không bí mật, dùng nhanh trong lab hoặc sinh cấu hình thử nghiệm.

Giả sử đã có namespace `app-lab`:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5
```

Kết quả tương đương về mặt nội dung dữ liệu:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-literal
  namespace: app-lab
data:
  APP_MODE: demo
  LOG_LEVEL: debug
  RETRY_SECONDS: "5"
```

Lệnh `create` sẽ lỗi `AlreadyExists` nếu ConfigMap cùng tên đã tồn tại; nó không tự cập nhật nội dung object đã có.

### 3.1. Xem trước mà không tạo object

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5 \
  --dry-run=client -o yaml
```

- `--dry-run=client` xây dựng object cục bộ để xem trước; **không tạo ConfigMap trên cluster**.
- `-o yaml` in kết quả dự kiến để kiểm tra key, giá trị, tên và namespace.
- Nếu muốn tạo qua quy trình declarative, có thể lưu output đã review thành manifest rồi dùng `kubectl apply -f`; không trộn create và apply trên cùng tên mà không có kế hoạch ownership.

### 3.2. Những điểm dễ nhầm với literal

- Mỗi `--from-literal` khai báo một cặp key/value riêng; giá trị có dấu `=` vẫn được hiểu là phần giá trị sau dấu phân cách đầu tiên khi parser phù hợp.
- Dấu cách, `$`, dấu nháy và ký tự đặc biệt có thể bị shell diễn giải trước khi đến `kubectl`; cần quote phù hợp với Bash, PowerShell hoặc môi trường CI.
- Giá trị literal xuất hiện trong **lệnh shell** và có thể được lưu trong lịch sử/CI logs. Điều này củng cố lý do **không** truyền password/token qua ConfigMap/literal.
- Một literal có nhiều dòng hoặc cấu hình phức tạp rất khó review; nên chuyển sang file hoặc YAML khai báo.

**Khi nên dùng:** Một cấu hình lab có hai hoặc ba giá trị ngắn. **Khi không nên dùng:** Bộ cấu hình production quan trọng, cần code review, audit và triển khai nhất quán nhiều môi trường — chọn manifest có phiên bản và pipeline thích hợp.

## 4. Cách 2 — Tạo ConfigMap từ một hoặc nhiều file

`--from-file` đọc **nội dung file trên máy đang chạy kubectl** vào ConfigMap. Điều này khác với việc chỉ lưu đường dẫn tới file: sau khi tạo, dữ liệu được lưu trên API server dưới key của ConfigMap.

Giả sử có thư mục local:

```text
lab-config/
  application.properties
  nginx.conf
```

Nội dung `lab-config/application.properties`:

```properties
feature.checkout=true
retry.seconds=5
log.level=info
```

Nội dung `lab-config/nginx.conf` (đơn giản hóa, chỉ để minh họa cách import file, **không** đại diện cấu hình Nginx hoàn chỉnh):

```text
worker_processes 1;
events { worker_connections 128; }
```

### 4.1. Import file với key mặc định bằng tên file

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-files \
  --from-file=./lab-config/application.properties \
  --from-file=./lab-config/nginx.conf
```

Kết quả có **hai key** `application.properties` và `nginx.conf`. Giá trị là **nội dung** từng file (không phải đường dẫn):

```yaml
data:
  application.properties: |
    feature.checkout=true
    retry.seconds=5
    log.level=info
  nginx.conf: |
    worker_processes 1;
    events { worker_connections 128; }
```

Các key như `application.properties` hợp lệ cho ConfigMap, nhưng không phải lựa chọn tốt để dùng trực tiếp làm **tên biến môi trường**. Đối với file mount, tên có dấu chấm là hoàn toàn tự nhiên.

### 4.2. Gán key tùy chỉnh khi import

Dùng cú pháp `--from-file=KEY=PATH`:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-renamed-file \
  --from-file=server-config=./lab-config/nginx.conf
```

Lúc này ConfigMap có key `server-config` thay vì `nginx.conf`. Điều này hữu ích khi muốn giữ giao diện key nhất quán bất kể tên file ở máy người phát triển.

Nếu chọn key trùng cho nhiều nguồn dữ liệu trong cùng lệnh, hành vi kiểm tra sẽ từ chối trùng key; hãy chủ động xác định key duy nhất thay vì dựa vào ghi đè.

### 4.3. Import cả thư mục

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-directory \
  --from-file=./lab-config
```

Lệnh trên nhập các **file phù hợp trực tiếp trong thư mục** làm các key. Nó **không** tự chuyển cây thư mục lồng nhau thành cấu trúc nhiều cấp. Đừng chỉ định một thư mục chứa cả file tạm, bản sao lưu, token hoặc dữ liệu riêng tư.

Khi dùng `--from-file` với thư mục, nên có bước kiểm tra danh sách file cần import và review output `--dry-run=client -o yaml` để tránh vô tình đẩy các file không mong muốn lên API server.

### 4.4. Chọn giữa import file và khai báo inline YAML

Ưu điểm của `--from-file`:

- Giữ nguyên format config đã quen thuộc của ứng dụng (ví dụ `.properties`, `.ini`, `.json` hoặc YAML con).
- Có thể gắn key theo tên file đích.
- Thuận tiện khi import cấu hình do build step tạo ra.

Nhược điểm:

- Kết quả phụ thuộc **nội dung local tại thời điểm chạy**; nếu không version hóa file và cách sinh manifest, khó tái lập.
- Nếu file được sửa trên máy khác nhưng không commit, hai lần deploy cùng command có thể sinh nội dung khác nhau.
- Import binary hoặc file lớn không làm ConfigMap trở thành hệ thống lưu trữ thích hợp; vẫn có giới hạn kích thước và kiểm soát truy cập.

## 5. Cách 3 — Tạo ConfigMap từ env-file

Khi có nhiều cặp `KEY=VALUE`, dùng `--from-env-file`. Nó đọc **dữ liệu từ file**, không phải thực thi file như một shell script.

Ví dụ nội dung `lab-config/settings.env`:

```dotenv
APP_MODE=demo
LOG_LEVEL=info
RETRY_SECONDS=5
FEATURE_CHECKOUT=enabled
```

Tạo ConfigMap:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-envfile \
  --from-env-file=./lab-config/settings.env
```

Dữ liệu thu được:

```yaml
data:
  APP_MODE: demo
  LOG_LEVEL: info
  RETRY_SECONDS: "5"
  FEATURE_CHECKOUT: enabled
```

Các điểm cần kiểm soát:

1. Một dòng gán một cặp key/value; file có thể dùng dòng comment theo định dạng `--from-env-file` mà kubectl hỗ trợ.
2. File này **không được chạy như Bash**: không kỳ vọng `export`, command substitution, biến `$VAR` hoặc cú pháp shell phức tạp sẽ hoạt động như khi `source`.
3. Giá trị được đưa vào ConfigMap là chuỗi, không tự trở thành biến môi trường trong Pod cho tới khi Pod **tham chiếu** ConfigMap đó.
4. Không dùng `--from-env-file` để nhập file `.env` có mật khẩu/tokens. Tên file `.env` không làm nội dung an toàn hơn.
5. Khi các key lặp hoặc cú pháp file không hợp lệ, hãy sửa file đầu vào và xem output client dry-run thay vì đoán giá trị cuối cùng.

So sánh:

| Nguồn | Ví dụ | Key được sinh | Giá trị |
| --- | --- | --- | --- |
| Literal | `--from-literal=APP_MODE=demo` | `APP_MODE` | `demo` |
| File | `--from-file=./lab-config/nginx.conf` | `nginx.conf` | Toàn bộ nội dung file |
| File gán tên key | `--from-file=server-config=./lab-config/nginx.conf` | `server-config` | Toàn bộ nội dung file |
| Directory | `--from-file=./lab-config` | Tên các file phù hợp | Nội dung từng file |
| Env-file | `--from-env-file=./lab-config/settings.env` | Các key trong các dòng `KEY=VALUE` | Giá trị của từng dòng |

**Không nhầm** `--from-env-file` ở bước **tạo** ConfigMap với `envFrom.configMapRef` ở bước **Pod tiêu thụ** ConfigMap. Một bên đọc file local; bên kia biến các key trong ConfigMap đã tồn tại thành environment variables khi container được tạo.

## 6. Cách 4 — Manifest khai báo và trạng thái mong muốn

Trong pipeline, GitOps và production, cách thường dễ review nhất là lưu ConfigMap trong repository dưới dạng manifest. Khai báo API object và sử dụng `kubectl apply` để đối chiếu trạng thái đã mong muốn với cluster.

Lưu `app-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: app-lab
  labels:
    app.kubernetes.io/name: config-consumer
    app.kubernetes.io/part-of: config-lab
data:
  APP_MODE: "demo"
  LOG_LEVEL: "info"
  RETRY_SECONDS: "5"
  message.txt: |
    release=alpha
    environment=lab
```

### 6.1. Kiểm tra và áp dụng

**Namespace phải tồn tại trước** khi server-side dry-run một ConfigMap namespaced:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=client -f app-config.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server -f app-config.yaml
kubectl --context=kind-lab-k8s apply -f app-config.yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

- `--dry-run=client` giúp kiểm tra manifest ở phía client mà không lưu dữ liệu lên API server.
- `--dry-run=server` gửi yêu cầu kiểm tra tới API server/admission mà **không persist** object. Nó có thể thất bại do thiếu RBAC hoặc policy cluster.
- `apply` thực sự tạo hoặc cập nhật ConfigMap ở namespace khai báo; chỉ chạy khi đã xác nhận đúng cluster và quyền thay đổi.
- Lệnh `get ... -o yaml` giúp kiểm tra kết quả lưu trên cluster; có thể chứa dữ liệu cấu hình mà tổ chức không muốn công khai.

Lệnh `kubectl create configmap` được sử dụng để **tạo** ConfigMap từ đầu vào tiện lợi, trong khi `kubectl apply -f` được dùng để quản lý **trạng thái mong muốn** lặp lại theo manifest. Tránh để cùng một object bị cả script imperative lẫn GitOps tự động ghi những giá trị khác nhau.

### 6.2. Tạo manifest từ input local mà chưa ghi cluster

Có thể sinh YAML từ literal:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap generated-demo \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=info \
  --dry-run=client -o yaml
```

Hoặc sinh từ file:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap generated-file-demo \
  --from-file=./lab-config/application.properties \
  --dry-run=client -o yaml
```

Output này nên được review trước khi commit, giữ tên key và nội dung theo chuẩn tổ chức. Đây là cách nối workflow imperative để **tạo mẫu** với workflow khai báo để **kiểm soát lâu dài**.

### 6.3. GitOps và thay đổi an toàn

Một quy trình ổn định thường là:

1. Đổi file nguồn/manifest trong repository; tách giá trị dev, staging và production theo công cụ quản lý cấu hình phù hợp.
2. Review diff để nhận diện key thêm/xóa/sửa, tác động lên consumer và lý do thay đổi.
3. Validate YAML, các key bắt buộc và chính sách admission trên môi trường được phép.
4. Áp dụng thông qua source of truth được tổ chức chọn (GitOps/CI pipeline) thay vì sửa thủ công ngoài quy trình.
5. Kiểm tra ứng dụng đã **thực sự nhận** giá trị mới theo cơ chế environment hoặc volume, không chỉ thấy ConfigMap đã đổi.
6. Theo dõi logs/metrics/rollout và có đường rollback tương thích.

**Cảnh báo khi xóa key:** Nếu Pod tham chiếu một key cụ thể qua `configMapKeyRef` không optional, Pod mới có thể không khởi động được khi key ấy bị xóa. Hãy kiểm tra consumer trước khi chỉnh hoặc xóa dữ liệu cấu hình.

## 7. Pod tiêu thụ ConfigMap như thế nào?

Một ConfigMap có thể tồn tại mà chưa được Pod nào tham chiếu. Sau khi tạo, cần chỉ định cơ chế tiêu thụ ở `Pod.spec.containers` hoặc `Pod.spec.volumes`.

### 7.1. Chỉ lấy một key bằng `configMapKeyRef`

```yaml
env:
  - name: APP_MODE
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: APP_MODE
```

Khi container được tạo, giá trị `data.APP_MODE` trở thành biến môi trường `APP_MODE`. Dùng cách này khi ứng dụng chỉ cần vài key, muốn tên biến môi trường rõ ràng và cần kiểm soát dependency vào key cụ thể.

### 7.2. Nhập nhiều key qua `envFrom`

```yaml
envFrom:
  - configMapRef:
      name: app-config
```

Các key đủ điều kiện đặt tên biến môi trường của container sẽ trở thành environment variables. Với nhiều phiên bản Kubernetes, một key ConfigMap hợp lệ như `message.txt` có thể **không phù hợp làm tên biến môi trường** theo quy tắc áp dụng trong cluster hoặc ứng dụng; kiểm tra Events, đừng mặc định mọi key của ConfigMap đều trở thành env var.

Để tránh lỗi tương thích, đặt key dùng cho environment theo quy ước `UPPER_SNAKE_CASE`. Khi cần prefix:

```yaml
envFrom:
  - prefix: WEB_
    configMapRef:
      name: web-envfile
```

Ví dụ `APP_MODE` từ `web-envfile` có thể thành biến `WEB_APP_MODE` trong container. Prefix không thay đổi dữ liệu đã lưu bên trong ConfigMap.

### 7.3. Mount dữ liệu thành các file

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-config
      items:
        - key: message.txt
          path: message.txt
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: config-files
        mountPath: /etc/app-config
        readOnly: true
```

Ví dụ trên là **đoạn trích Pod spec**, không phải một Pod đầy đủ. Trong container, file `/etc/app-config/message.txt` chứa giá trị key `message.txt` từ ConfigMap. Trường `items` giúp chỉ mount key cần thiết; nếu bỏ `items`, mỗi key hợp lệ được chiếu thành một file trong thư mục mount.

**Chú ý:** Mount ConfigMap lên cả một thư mục sẽ khiến nội dung thư mục tại điểm mount bị che bởi volume trong container. Đừng mount trực tiếp lên thư mục chứa dữ liệu ứng dụng quan trọng mà không hiểu cấu trúc image. Nếu cần chỉ thay một file, `subPath` có thể hữu ích, **nhưng file mount qua subPath không nhận cập nhật ConfigMap tự động**.

### 7.4. Một Pod có thể dùng cả env và volume

Có thể sử dụng cùng ConfigMap cho environment và file mount. Hai phương thức **không có cùng hành vi cập nhật**:

| Cách sử dụng | Thời điểm lấy giá trị | Khi ConfigMap thay đổi |
| --- | --- | --- |
| `env.valueFrom.configMapKeyRef` | Khi container được tạo | Biến môi trường của container **đang chạy không tự đổi** |
| `envFrom.configMapRef` | Khi container được tạo | Không tự đổi environment của container đang chạy |
| ConfigMap volume (không dùng subPath) | Kubelet chiếu key thành file | File có thể được cập nhật **sau một độ trễ**, phụ thuộc sync và cache |
| ConfigMap volume gắn bằng `subPath` | Nội dung tại lúc mount | **Không nhận cập nhật tự động** cho file subPath |
| `immutable: true` | ConfigMap chỉ đọc về nội dung ở API | Không thể sửa `data`/`binaryData` trực tiếp để tạo thay đổi |

**Ứng dụng phải tự đọc lại file** hoặc có cơ chế reload cấu hình khi dữ liệu volume thay đổi. File đã được cập nhật không bảo đảm tiến trình tự động nhận giá trị mới; nhiều chương trình chỉ đọc file lúc startup.

## 8. Lab hoàn chỉnh: tạo và kiểm tra ConfigMap bằng bốn cách

Lab này có hai mục tiêu: so sánh cách **tạo** ConfigMap và chứng minh hành vi **tiêu thụ/cập nhật**. Các lệnh giả định môi trường Bash trên Linux/macOS hoặc Bash trong môi trường tương đương. Với PowerShell, tạo file bằng trình soạn thảo hoặc lệnh PowerShell tương ứng; **không sao chép nguyên Bash heredoc vào PowerShell**.

### 8.1. Xác nhận cluster và tạo namespace lab

Giả định context thử nghiệm là `kind-lab-k8s`; thay bằng **tên context thực tế được phép sử dụng**. Không chạy lab trên production.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace app-lab
```

Nếu namespace `app-lab` đã tồn tại, dừng ở bước tạo và xác minh chủ sở hữu, nội dung và chính sách trước khi dùng lại. Đừng tự xóa hoặc ghi đè một namespace dùng chung.

### 8.2. Chuẩn bị file local cho phần import

Tạo thư mục và hai tệp cấu hình **không chứa bí mật**:

```bash
mkdir -p ./lab-config

cat > ./lab-config/application.properties <<'EOF'
feature.checkout=true
retry.seconds=5
log.level=info
EOF

cat > ./lab-config/nginx.conf <<'EOF'
worker_processes 1;
events { worker_connections 128; }
EOF

cat > ./lab-config/settings.env <<'EOF'
APP_MODE=demo
LOG_LEVEL=info
RETRY_SECONDS=5
FEATURE_CHECKOUT=enabled
EOF
```

Đây là những file trên **máy chạy kubectl**, không phải file được tạo bên trong cluster. Với mỗi lệnh `--from-file` hoặc `--from-env-file`, đường dẫn tương đối tính từ **thư mục làm việc local hiện tại**.

### 8.3. Tạo ba ConfigMap bằng lệnh imperative

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap web-literal \
  --from-literal=APP_MODE=demo \
  --from-literal=LOG_LEVEL=debug \
  --from-literal=RETRY_SECONDS=5

kubectl --context=kind-lab-k8s -n app-lab create configmap web-files \
  --from-file=./lab-config/application.properties \
  --from-file=./lab-config/nginx.conf

kubectl --context=kind-lab-k8s -n app-lab create configmap web-envfile \
  --from-env-file=./lab-config/settings.env
```

Kiểm tra:

```bash
kubectl --context=kind-lab-k8s -n app-lab get configmaps
kubectl --context=kind-lab-k8s -n app-lab get configmap web-literal -o yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap web-files -o yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap web-envfile -o yaml
```

Đối chiếu số lượng key và giá trị; không chạy lại `create` với cùng tên mà kỳ vọng ghi đè. Để xem trước cách khác như import cả thư mục, dùng:

```bash
kubectl --context=kind-lab-k8s -n app-lab create configmap preview-directory \
  --from-file=./lab-config --dry-run=client -o yaml
```

Tệp `settings.env` sẽ được đưa vào dưới dạng **nội dung một file** khi dùng `--from-file=directory`, khác với cách đọc thành bốn cặp key/value của `--from-env-file`. Đây là khác biệt dễ nhầm và nên kiểm tra bằng output dry-run.

### 8.4. Tạo ConfigMap thứ tư bằng manifest

Lưu `app-config.yaml` theo mẫu ở mục 6, sau đó:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f app-config.yaml
kubectl --context=kind-lab-k8s apply -f app-config.yaml
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

Bạn đã có bốn object tách biệt: `web-literal`, `web-files`, `web-envfile` và `app-config`. Chúng được tạo bằng những phương thức khác nhau nhưng đều là Kubernetes ConfigMap.

### 8.5. Tạo một Pod tiêu thụ ConfigMap khai báo

Lưu `consumer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-reader
  namespace: app-lab
  labels:
    app.kubernetes.io/name: config-reader
spec:
  restartPolicy: Always
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "APP_MODE at startup: $APP_MODE"
          while true; do sleep 30; done
      env:
        - name: APP_MODE
          valueFrom:
            configMapKeyRef:
              name: app-config
              key: APP_MODE
      volumeMounts:
        - name: config-files
          mountPath: /etc/app-config
          readOnly: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  volumes:
    - name: config-files
      configMap:
        name: app-config
        items:
          - key: message.txt
            path: message.txt
```

Pod này **không** chạy web server hoặc truy cập API ngoài; chỉ chờ để bạn đọc biến môi trường và file. Áp dụng khi ConfigMap `app-config` đã tồn tại:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f consumer-pod.yaml
kubectl --context=kind-lab-k8s apply -f consumer-pod.yaml
kubectl --context=kind-lab-k8s -n app-lab \
  wait --for=condition=Ready pod/config-reader --timeout=180s
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- printenv APP_MODE
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- cat /etc/app-config/message.txt
```

Kỳ vọng ban đầu:

```text
APP_MODE: demo
message.txt:
release=alpha
environment=lab
```

`printenv` chỉ in giá trị `demo`, còn phần tóm tắt trên ghi cả tên key để diễn giải.

### 8.6. Cập nhật ConfigMap và quan sát hai kiểu tiêu thụ

Trong lab, thực hiện thay đổi bằng `kubectl patch` chỉ lên ConfigMap `app-config`:

```bash
kubectl --context=kind-lab-k8s -n app-lab patch configmap app-config \
  --type=merge \
  -p '{"data":{"APP_MODE":"updated","message.txt":"release=beta"}}'
```

Lưu ý đây là thao tác **ghi**: trong hệ thống GitOps, cần đổi manifest/source of truth thay vì patch live. Trong lab này, chúng ta dùng patch để dễ quan sát tác động mà không cần một controller khác.

Đọc lại API server:

```bash
kubectl --context=kind-lab-k8s -n app-lab get configmap app-config -o yaml
```

Đọc lại container:

```bash
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- printenv APP_MODE
kubectl --context=kind-lab-k8s -n app-lab \
  exec pod/config-reader -c reader -- cat /etc/app-config/message.txt
```

Kết quả mong đợi sau khi kubelet đồng bộ thay đổi volume:

- `APP_MODE` trong container đang chạy **vẫn là `demo`** vì environment được thiết lập lúc container được tạo.
- File `/etc/app-config/message.txt` cuối cùng phản ánh `release=beta`. Việc cập nhật có thể mất thời gian do chu kỳ đồng bộ và cache kubelet; **không cam kết xảy ra tức thì**.
- File mới chỉ có `release=beta` vì patch đã thay toàn bộ giá trị của key `message.txt`, không tự giữ lại dòng `environment=lab`.
- App thử nghiệm chỉ đang ngủ nên không cần reload; ứng dụng thực sẽ cần tự đọc lại file hoặc khởi động lại theo chiến lược được thiết kế.

Nếu muốn Pod lấy `APP_MODE=updated` qua environment, phải **tạo lại container/Pod** bằng quy trình phù hợp. Với Deployment quản lý workload, thông thường cập nhật nguồn manifest và trigger rollout của Pod template qua controller/GitOps; ConfigMap thay đổi **không tự động** làm Deployment tạo replica mới.

**Lưu ý về Pod trần trong lab:** Xóa Pod `config-reader` không có Deployment/ReplicaSet nào tự tái tạo nó. Trong production, dùng Deployment hoặc controller thích hợp nếu cần tự phục hồi và rolling update.

### 8.7. Dọn dẹp có kiểm soát

Trước khi dọn:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n app-lab get pod,configmap
```

Nếu namespace `app-lab` chỉ được tạo cho bài thực hành, không chứa tài nguyên người khác và không cần giữ:

```bash
kubectl --context=kind-lab-k8s delete namespace app-lab
```

Xóa namespace sẽ yêu cầu xóa **mọi tài nguyên namespaced** bên trong. Nếu namespace dùng chung, chỉ xóa những object thử nghiệm được xác minh thay vì xóa namespace.

Các tệp `./lab-config/*` là dữ liệu local trên máy người học, **không** bị xóa khi xóa namespace. Có thể lưu lại cho lần thực hành sau hoặc dọn theo chính sách workspace; tuyệt đối không dọn thư mục rộng hơn đường dẫn đã xác nhận.

## 9. Cập nhật, version và tính bất biến của cấu hình

### 9.1. ConfigMap mutable và cơ chế đồng bộ

Mặc định ConfigMap có thể được sửa khi principal có quyền. Khi dữ liệu cập nhật:

1. API server ghi giá trị mới.
2. Kubelet của node đang chạy Pod nhận thông tin ConfigMap mới theo cơ chế watch/cache/sync.
3. Nếu Pod dùng ConfigMap volume thông thường, kubelet cập nhật nội dung được chiếu vào volume.
4. Ứng dụng phải đọc lại dữ liệu nếu muốn thay đổi hành vi, hoặc được rollout/restart.

Các giá trị env của **container đã tạo** không được cập nhật tự động. Hành vi volume cũng không áp dụng cho mount `subPath`. Điều này là **khác biệt về cơ chế**, không phải một lỗi thường trực của ConfigMap.

### 9.2. `immutable: true` khi muốn cấu hình không thay đổi tại chỗ

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config-v1
  namespace: app-lab
immutable: true
data:
  APP_MODE: "demo"
  message.txt: |
    release=alpha
```

Một ConfigMap immutable không cho sửa `data`/`binaryData` và không thể bật lại về mutable trên chính object đó. Với mô hình immutable, **tạo tên ConfigMap mới** khi nội dung đổi (ví dụ `app-config-v2`), rồi cập nhật Pod template tham chiếu tên mới để controller rollout.

Lợi ích:

- Tránh sửa nhầm dữ liệu đang được Pod tham chiếu.
- Cho phép xác định Pod đang dùng phiên bản cấu hình nào qua tên ConfigMap.
- Có thể giảm tải theo dõi cấu hình cho một số kịch bản ở kubelet/API server.

Nhược điểm:

- Tăng số object theo phiên bản; cần quy tắc dọn dẹp config cũ **sau khi không còn consumer**.
- Phải cập nhật reference trong Pod template; ConfigMap mới không tự được workload sử dụng.
- Không thể dùng lại đường đi cập nhật in-place của ConfigMap mutable trong lab 8.6.

### 9.3. Kustomize/Helm và tên theo hash

Các công cụ như Kustomize có thể sinh ConfigMap từ literal/file và dùng tên có hậu tố hash nội dung trong các cấu hình mặc định phù hợp. Khi nội dung đổi, tên mới và reference được cập nhật, tạo Pod template thay đổi để hỗ trợ rollout.

Đây là một **workflow triển khai**, không phải tính năng tự động của mọi ConfigMap. Với Helm, cách đặt tên, checksum annotation và trigger rollout phụ thuộc thiết kế chart cụ thể. Không giả định rằng thêm một key vào ConfigMap sẽ tự kích hoạt Deployment rollout nếu không có cơ chế liên kết đến Pod template.

## 10. Bảo mật, RBAC và các giới hạn vận hành

### 10.1. ConfigMap không phù hợp chứa bí mật

Dữ liệu ConfigMap không được bảo vệ như Secret chỉ vì object ở trong cluster. Các hệ thống backup, support dump, `kubectl get -o yaml` và inventory có thể xuất dữ liệu cấu hình. Không lưu:

- Password database, token truy cập API hay khóa bí mật.
- Client private key, service account token hoặc credential cloud.
- Thông tin cá nhân không được phép đưa vào manifest/repository.
- URL chứa credential trong query string hoặc header chứa token.

Nếu cần bí mật, dùng **Secret** và biện pháp mã hóa tại rest, RBAC tối thiểu, external secret manager/rotation theo chính sách. Ngay cả Secret cũng cần bảo vệ phù hợp; `base64` không phải mã hóa bảo mật.

### 10.2. Quyền đọc và sửa ConfigMap là hai loại quyền khác nhau

Có thể kiểm tra quyền trong namespace lab:

```bash
kubectl --context=kind-lab-k8s -n app-lab auth can-i get configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i list configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i create configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i update configmaps
kubectl --context=kind-lab-k8s -n app-lab auth can-i patch configmaps
```

Một tài khoản chỉ cần xem cấu hình để chẩn đoán không nhất thiết cần `create/update/patch`. Người có quyền cập nhật ConfigMap đang được Pod sử dụng có thể thay đổi hành vi ứng dụng khi app đọc lại config hoặc khi Pod khởi động lại, vì vậy không xem đây là quyền “chỉ sửa metadata”.

Đội phát triển cũng phải cân nhắc **ai có quyền tạo Pod hoặc Deployment** trong namespace: nếu có thể chạy workload tùy ý dưới ServiceAccount mạnh hoặc mount resource có dữ liệu nhạy cảm, rủi ro vượt quá quyền xem ConfigMap. Thiết kế RBAC đi cùng admission, ServiceAccount, NetworkPolicy và cơ chế triển khai an toàn.

### 10.3. Dữ liệu thay đổi thường xuyên và quy mô

ConfigMap thích hợp cho **cấu hình tương đối nhỏ và thay đổi không quá thường xuyên**. Không sử dụng ConfigMap làm:

- Cơ sở dữ liệu giao dịch hoặc bộ đếm realtime.
- Hàng đợi công việc/hồ sơ người dùng.
- Kho artifact vài chục MB hoặc streaming log.
- Kênh truyền tin per-request giữa các Pod.

Sửa ConfigMap liên tục làm tăng write/watch/reconcile và có thể ảnh hưởng độ trễ cập nhật. Với cấu hình lớn hoặc dynamic configuration, cân nhắc service cấu hình, cache/database, object storage hoặc API chuyên dụng theo yêu cầu.

## 11. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| `configmaps "app-config" not found` | ConfigMap chưa tạo, sai tên hoặc sai namespace | `kubectl get cm -n ...`, kiểm tra manifest và tham chiếu |
| Pod `CreateContainerConfigError` | ConfigMap/key bắt buộc không tồn tại | `kubectl describe pod`, Events, `configMapKeyRef.key` |
| Environment có giá trị cũ | Env được lấy khi container tạo, không live-update | Kiểm tra thời điểm Pod tạo; rollout/recreate theo quy trình |
| File mount không đổi ngay sau patch | Kubelet cache/sync có độ trễ hoặc app đang đọc dữ liệu cũ | Kiểm tra ConfigMap API, chờ đồng bộ, kiểm tra mount |
| File mount qua `subPath` không nhận update | Giới hạn cơ chế subPath | Thay cách mount hoặc thực hiện rollout khi đổi config |
| `envFrom` thiếu vài key | Tên key không phù hợp quy tắc env var của cluster hoặc ứng dụng | `describe pod`/Events, đặt tên key theo `UPPER_SNAKE_CASE` |
| Mount lên `/etc/app` làm mất file có sẵn | Volume mount che nội dung image ở mount point | Chọn thư mục mount riêng, rà lại đường dẫn |
| Apply báo kiểu dữ liệu không đúng | `data` chứa số/bool không phải string hoặc key sai | Quote giá trị, kiểm tra YAML/API validation |
| `AlreadyExists` khi create | ConfigMap tên đó đã tồn tại | Kiểm tra object trước, chọn name mới hoặc dùng apply theo source of truth |
| `Forbidden` | Thiếu quyền RBAC cho get/create/patch/update | `kubectl auth can-i` với đúng namespace |
| `immutable ConfigMap cannot be updated` | `immutable: true` | Sinh ConfigMap tên mới, đổi reference và rollout |
| Manifest apply thành công nhưng app vẫn lỗi | Nội dung config không hợp lệ hoặc app chưa reload | Kiểm tra parser/health/logs, readiness, rollout và config version |
| GitOps đưa nội dung về giá trị cũ | Có một nguồn manifest/controller khác đang reconcile | Sửa repository/source of truth, tránh patch live kéo dài |
| ConfigMap quá lớn | Vượt giới hạn kích thước object | Tách hoặc chuyển dữ liệu sang cơ chế lưu trữ phù hợp |
| Bản import file thiếu dữ liệu | Đường dẫn local/working directory sai, file không được đọc như kỳ vọng | Kiểm tra file local và output `--dry-run=client -o yaml` |

### 11.1. Trình tự chẩn đoán có hệ thống

1. **Xác nhận đích:** `kubectl config current-context`, namespace, tên ConfigMap và consumer.
2. **Xem dữ liệu lưu trên API server:** `kubectl get configmap <name> -n <namespace> -o yaml`, tránh chia sẻ output rộng rãi khi chưa review.
3. **Xem cách Pod tiêu thụ:** `env`, `envFrom`, `volumes`, `volumeMounts`, `items`, `subPath`.
4. **Xem Pod status và Events:** `describe pod` để tìm lỗi reference/permission và startup.
5. **So sánh container đang chạy với trạng thái mới:** env không tự đổi, volume có thể cập nhật trễ, application có thể chỉ đọc config lúc startup.
6. **Xem nguồn thay đổi:** GitOps/Helm/apply/patch, ownership và lịch sử thay đổi.
7. **Sửa tại nguồn khai báo:** kiểm tra diff, dry-run, deploy và giám sát ứng dụng sau cập nhật.

Không xóa Pod hoặc ConfigMap ngay khi thấy giá trị cũ; trước hết xác định cơ chế tiêu thụ để tránh gián đoạn không cần thiết.

## 12. Bài tập thực hành và câu hỏi tự đánh giá

### Bài 1 — Dự đoán key/value

Cho ba lệnh:

```bash
kubectl create configmap cm-a --from-literal=PORT=8080
kubectl create configmap cm-b --from-file=./lab-config/application.properties
kubectl create configmap cm-c --from-file=main.conf=./lab-config/nginx.conf
```

Hãy viết `data` tương ứng của mỗi ConfigMap. Vì sao `cm-b` không tự có các key `feature.checkout` và `log.level` dù file `application.properties` chứa các dòng đó?

### Bài 2 — Phân biệt env-file với file

Một file local `settings.env` có:

```dotenv
APP_MODE=demo
LOG_LEVEL=info
```

So sánh `--from-file=./settings.env` và `--from-env-file=./settings.env`: số key được tạo, tên key và các giá trị khác nhau ra sao? Cách nào thích hợp cho ứng dụng cần biến môi trường `APP_MODE`?

### Bài 3 — Giá trị YAML

Vì sao nên khai báo `MAX_RETRIES: "3"` thay vì `MAX_RETRIES: 3` trong `data`? Với `message.txt: |`, dấu xuống dòng cuối được xử lý thế nào và tại sao ứng dụng đọc config cần hiểu điều đó?

### Bài 4 — Cập nhật cấu hình khi container đang chạy

Một Pod lấy `LOG_LEVEL` qua `configMapKeyRef` và file `runtime.yaml` qua ConfigMap volume. Bạn đổi cả hai key bằng `kubectl apply` nhưng Pod không restart. Hãy dự đoán hai kết quả quan sát và nêu hai phương án để ứng dụng nhận thay đổi một cách có kiểm soát.

### Bài 5 — Lựa chọn workflow

Đội phát triển tạo ConfigMap bằng `--from-literal` trên production, nhưng pipeline GitOps lại quản lý cùng tên từ YAML. Sau mỗi lần pipeline đồng bộ, giá trị quay về mặc định. Phân tích nguồn xung đột và đề xuất quy trình chuyển về **một nguồn sự thật**.

### Bài 6 — Bảo vệ dữ liệu

Một đồng nghiệp định đặt DB password vào `binaryData` vì nghĩ base64 đã mã hóa an toàn. Hãy giải thích vì sao không đúng và kiến trúc quản lý credential thích hợp hơn là gì.

### Bài 7 — Thiết kế deployment theo phiên bản

Bạn muốn mọi lần đổi ConfigMap phải kéo theo rolling update để ứng dụng nhận environment mới. Hãy so sánh hai chiến lược: cập nhật checksum annotation trong Pod template và tạo ConfigMap mới theo tên/hash. Nêu rủi ro nếu dọn ConfigMap cũ quá sớm.

### Bài 8 — Lập runbook khắc phục lỗi

Pod mới có `CreateContainerConfigError` sau một PR đổi tên key `APP_MODE` thành `APPLICATION_MODE`. Hãy viết thứ tự các lệnh `kubectl get/describe/auth can-i` cần đọc và chiến lược rollback đảm bảo không mất khả năng phục vụ.

## 13. Ghi nhớ và tài liệu tham khảo

- **ConfigMap lưu cấu hình không bí mật**; `data` chứa chuỗi, `binaryData` chứa dữ liệu biểu diễn base64, không phải bí mật được mã hóa.
- **`--from-literal`** tạo key/value ngắn, **`--from-file`** nhập nội dung file (mặc định key là tên file), **`--from-env-file`** tách các dòng `KEY=VALUE` và **manifest YAML** diễn đạt trạng thái mong muốn.
- **`create` khác `apply`:** create dùng để tạo object; apply hỗ trợ duy trì cấu hình khai báo. Không để nhiều công cụ ghi đè cùng ConfigMap khi chưa thống nhất nguồn sự thật.
- **ConfigMap không tự chui vào Pod.** Pod cần tham chiếu bằng `configMapKeyRef`, `envFrom` hoặc volume trong cùng namespace.
- **Environment không live-update; file volume thường có thể được cập nhật trễ, trừ subPath.** Ứng dụng có thể cần reload hoặc Pod rollout.
- **Immutable ConfigMap** phù hợp chiến lược versioned configuration: tạo object mới, đổi reference, rollout có kiểm soát.
- **Bảo vệ vận hành:** kiểm tra context/namespace, RBAC, dry-run, dữ liệu không chứa credential, diff trước thay đổi và readiness sau khi cấu hình được áp dụng.

### Tài liệu tham khảo

- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)
- [Kubernetes — Update Configuration via a ConfigMap](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/)
- [Kubernetes — Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#configmap-immutable)
- [kubectl create configmap](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_configmap/)
- [Kubernetes — Declarative Management Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
