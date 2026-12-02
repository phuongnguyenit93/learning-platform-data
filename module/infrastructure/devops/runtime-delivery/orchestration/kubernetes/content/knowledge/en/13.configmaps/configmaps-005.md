# Cập nhật ConfigMap và khác biệt giữa biến môi trường với volume được chiếu

> **Chương:** ConfigMap  
> **Bối cảnh:** Trong Kubernetes, ConfigMap tách **cấu hình không nhạy cảm** khỏi image container và cho phép nhiều Pod tham chiếu cùng một bộ tham số. Tuy nhiên, **thay đổi ConfigMap trên API server không đồng nghĩa tất cả container ngay lập tức sử dụng cấu hình mới**. Biến môi trường được thiết lập khi container khởi tạo; nội dung ConfigMap được gắn dưới dạng volume có thể được kubelet làm mới dần; ứng dụng đọc cấu hình như thế nào lại là một vấn đề độc lập. Bài này phân tích chính xác các lớp đó, kèm thực hành và chiến lược cập nhật an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả dữ liệu `data`, `binaryData`, cách một ConfigMap được tham chiếu từ Pod và giới hạn sử dụng cho thông tin không nhạy cảm.
2. Phân biệt `env.valueFrom.configMapKeyRef`, `envFrom.configMapRef`, volume `configMap` và volume `projected` có source `configMap`.
3. Giải thích lý do **biến môi trường không cập nhật trực tiếp trong container đang chạy** khi ConfigMap thay đổi.
4. Mô tả việc **kubelet đồng bộ file từ ConfigMap volume theo cơ chế eventual consistency**, vì sao thay đổi không tức thời, và ứng dụng cần đọc lại/reload để sử dụng nội dung mới.
5. Giải thích ngoại lệ **`subPath` không nhận các cập nhật ConfigMap tự động** trong Pod hiện tại.
6. Tự xây một Deployment đọc cùng ConfigMap bằng cả biến môi trường, volume trực tiếp, projected volume và `subPath`; thay cấu hình rồi kiểm chứng từng kết quả.
7. Vận dụng `kubectl apply`, `get`, `describe`, `exec`, `logs`, `rollout restart` và kiểm tra file để xử lý cấu hình lỗi.
8. Đánh giá chiến lược **live reload**, **rolling restart**, **versioned/immutable ConfigMap**, Kustomize/Helm và GitOps.
9. Thiết kế quy trình thay đổi cấu hình có rollback, hạn chế drift, tránh rò rỉ Secret, kiểm tra readiness và giám sát ảnh hưởng đến ứng dụng.

---

## 1. ConfigMap giải quyết vấn đề gì?

Giả sử một ứng dụng web có các tham số thay đổi theo môi trường:

```text
LOG_LEVEL=info
THEME=blue
CACHE_TTL_SECONDS=30
PUBLIC_API_BASE_URL=https://api.example.invalid
```

Nếu ghi cứng các giá trị này vào image, cùng một phiên bản ứng dụng có thể phải build lại cho từng môi trường. ConfigMap cho phép ứng dụng nhận các giá trị tại thời điểm triển khai hoặc khởi tạo container, trong khi image và mã nguồn có thể giữ nguyên.

Một ConfigMap đơn giản:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: cm-live-lab
data:
  THEME: "blue"
  LOG_LEVEL: "info"
  CACHE_TTL_SECONDS: "30"
  app.properties: |
    theme=blue
    log.level=info
    cache.ttl.seconds=30
```

Đây là một **đối tượng API** thuộc namespace `cm-live-lab`, với các cặp khóa/giá trị do người quản trị hoặc quy trình CI/CD quản lý.

| Thành phần | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| `apiVersion: v1` | ConfigMap thuộc core API group | Không nhầm với `apps/v1` của Deployment |
| `kind: ConfigMap` | Loại tài nguyên | Không tự chạy code hoặc tạo Pod |
| `metadata.name` | Tên mà workload dùng để tham chiếu | Tham chiếu thường trong cùng namespace |
| `metadata.namespace` | Phạm vi tên của ConfigMap | Pod thường không thể trực tiếp tham chiếu ConfigMap ở namespace khác qua trường tiêu chuẩn |
| `data` | Các cặp giá trị **chuỗi UTF-8** | `"30"` là string, không phải số YAML thuần |
| `binaryData` | Dữ liệu nhị phân được biểu diễn dưới dạng Base64 trong API | **Base64 không phải mã hóa bảo mật** |
| `immutable` | Tùy chọn ngăn chỉnh sửa nội dung của ConfigMap sau khi đặt immutable | Cần tạo version/name mới nếu muốn thay nội dung |

**ConfigMap không phải Secret.** Mọi giá trị đặt trong ConfigMap có thể được đọc bởi principal có quyền `get configmaps` thích hợp; không được dùng để lưu mật khẩu, khóa API, private key hoặc token. Chuyển giá trị sang `binaryData` hay Base64 **không** biến nó thành bí mật được bảo vệ.

### 1.1. Những loại cấu hình phù hợp

ConfigMap thường chứa:

- Feature flag **không nhạy cảm**, ngưỡng timeout, mức logging.
- URL public hoặc tên Service nội bộ.
- Template cấu hình NGINX, application `.properties`, TOML, JSON, XML.
- Danh sách tên môi trường hoặc tham số nghiệp vụ đã được phê duyệt.
- Cấu hình khởi tạo mà các Pod sử dụng chung.

Không nên dùng ConfigMap làm kho lưu dữ liệu lớn, log, artifact, model hoặc nội dung thay đổi liên tục như database. Một ConfigMap có **giới hạn kích thước khoảng 1 MiB** theo Kubernetes; dữ liệu lớn nên nằm ở volume, object storage, database hoặc cơ chế phân phối thích hợp.

### 1.2. Cùng một ConfigMap, nhiều cách tiêu thụ

```mermaid
flowchart TD
    G["Git / manifest ConfigMap"] --> APPLY["kubectl apply / GitOps sync"]
    APPLY --> API["kube-apiserver lưu ConfigMap"]
    API --> ENV["Pod spec: env / envFrom"]
    API --> VOL["Kubelet theo dõi dữ liệu volume"]
    ENV --> CE["Môi trường container tại lúc khởi tạo"]
    VOL --> F1["File từ volume configMap"]
    VOL --> F2["File từ volume projected"]
    VOL -. "Không cập nhật live qua subPath" .-> SP["File mount bằng subPath"]
    CE --> APP1["Ứng dụng đọc biến môi trường"]
    F1 --> APP2["Ứng dụng đọc / reload file"]
    F2 --> APP2
```

Có **ba mốc thời gian khác nhau** cần phân biệt:

1. API server đã nhận và lưu ConfigMap mới.
2. Kubelet ở node có Pod đã quan sát và cập nhật các volume được quản lý.
3. Ứng dụng đã thực sự đọc lại file hoặc khởi tạo lại cấu hình trong memory.

**Chỉ mốc 1 chưa đủ để tuyên bố ứng dụng đang dùng cấu hình mới.**

---

## 2. Ba cách tham chiếu ConfigMap quan trọng nhất

### 2.1. Lấy một key qua `env.valueFrom.configMapKeyRef`

Ví dụ một container:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
```

Khi container được tạo, kubelet giải quyết tham chiếu ConfigMap và thiết lập biến môi trường `APP_THEME`. Trong ứng dụng Java có thể đọc qua `System.getenv("APP_THEME")`, trong shell đọc qua `$APP_THEME`.

Điểm mạnh:

- Dễ chuyển một giá trị đơn sang config của process.
- Biến môi trường có tên riêng, không phụ thuộc tên key gốc.
- Phù hợp ứng dụng chỉ đọc configuration khi startup.

Giới hạn quan trọng:

- Container **đang chạy không được Kubernetes cập nhật lại environment** khi ConfigMap thay đổi.
- Muốn ứng dụng được bảo đảm nhận giá trị mới, cần tạo lại Pod/container theo quy trình triển khai, thông thường **rolling restart Deployment**.
- Dùng `kubectl exec` tạo process mới trong **container đang chạy** không đồng nghĩa kubelet đã tái tạo môi trường của container từ ConfigMap.
- Biến môi trường không lý tưởng cho file cấu hình dài, nhiều key có quan hệ hoặc thay đổi thường xuyên.

### 2.2. Nhập nhiều key bằng `envFrom.configMapRef`

Nếu ConfigMap có:

```yaml
data:
  THEME: "blue"
  LOG_LEVEL: "info"
```

có thể dùng:

```yaml
envFrom:
  - prefix: CFG_
    configMapRef:
      name: app-settings
```

Container sẽ có các biến như:

```text
CFG_THEME=blue
CFG_LOG_LEVEL=info
```

`prefix` là tùy chọn, giúp phân biệt namespace biến môi trường của từng nguồn. Các key cần tạo ra **tên biến môi trường hợp lệ** theo yêu cầu và phiên bản Kubernetes. Ví dụ `app.properties` là key ConfigMap hợp lệ cho file nhưng **không nên mặc định coi là tên biến môi trường shell hợp lệ**. Nếu có key không thể chuyển thành environment variable, kubelet có thể bỏ qua và phát Event tương ứng.

`envFrom` hữu ích với nhiều key, nhưng có thể làm lộ quá nhiều cấu hình vào môi trường process hoặc gây xung đột tên khi nhập nhiều nguồn. Với các biến quan trọng, `env.valueFrom` giúp mapping rõ ràng hơn.

**`envFrom` và `env.valueFrom` đều có tính chất snapshot của environment khi container khởi tạo.** Chúng không “watch ConfigMap” để thay đổi biến đang tồn tại.

### 2.3. Gắn dữ liệu dưới dạng file qua volume

Cùng dữ liệu có thể trở thành file:

```yaml
volumes:
  - name: settings
    configMap:
      name: app-settings
      items:
        - key: THEME
          path: theme.txt
        - key: LOG_LEVEL
          path: log-level.txt

containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: settings
        mountPath: /etc/app-settings
        readOnly: true
```

Ứng dụng đọc:

```text
/etc/app-settings/theme.txt
/etc/app-settings/log-level.txt
```

Khi ConfigMap được cập nhật, nội dung **thường sẽ được kubelet làm mới sau một độ trễ** cho Pod đang dùng volume ConfigMap thông thường, miễn mount không dùng ngoại lệ như `subPath`.

Nhưng:

- File cập nhật **không tự làm application cache đổi**.
- Nếu process đọc file **một lần khi khởi động**, nội dung file mới vẫn chưa được dùng.
- Nếu process mở file descriptor cũ và không mở lại, nó có thể tiếp tục đọc phiên bản cũ.
- Mount nguyên một volume lên thư mục có sẵn có thể **che khuất** các file khác trong thư mục của image; chọn mount path riêng.

---

## 3. `configMap` volume và `projected` volume khác nhau thế nào?

Tên bài nói đến **volume được chiếu** (*projected volume*). Cần phân biệt hai khái niệm gần nhau:

1. **Volume source `configMap`:** một volume lấy dữ liệu từ một ConfigMap.
2. **Volume source `projected`:** một volume tổng hợp các nguồn được hỗ trợ, ví dụ ConfigMap, Secret, Downward API và ServiceAccount token, rồi đặt dữ liệu dưới các đường dẫn bên trong một thư mục.

### 3.1. ConfigMap volume trực tiếp

```yaml
volumes:
  - name: cm-direct
    configMap:
      name: app-settings
      items:
        - key: THEME
          path: theme.txt
```

Khi container mount volume này ở `/tmp/direct`, file `/tmp/direct/theme.txt` chứa chuỗi giá trị của key `THEME`.

### 3.2. Projected volume lấy dữ liệu từ ConfigMap

```yaml
volumes:
  - name: cm-projected
    projected:
      sources:
        - configMap:
            name: app-settings
            items:
              - key: THEME
                path: theme.txt
              - key: LOG_LEVEL
                path: log-level.txt
```

Khi mount ở `/tmp/projected`, kết quả:

```text
/tmp/projected/theme.txt
/tmp/projected/log-level.txt
```

Về đặc tính cập nhật đối với source ConfigMap, cả volume trực tiếp và projected volume đều dựa vào cơ chế kubelet cập nhật dữ liệu được mount. **Không có quy tắc “projected luôn live, configMap trực tiếp luôn tĩnh”.** Hai cách khác về **khả năng tổ hợp nguồn và cấu trúc file**, không phải một cách tự bật reload ứng dụng còn cách kia không.

### 3.3. Một projected volume có thể chứa nhiều nguồn

Ví dụ mang tính cấu trúc:

```yaml
volumes:
  - name: app-projection
    projected:
      sources:
        - configMap:
            name: app-settings
            items:
              - key: THEME
                path: app/theme.txt
        - downwardAPI:
            items:
              - path: pod/name
                fieldRef:
                  fieldPath: metadata.name
```

Pod sẽ nhận cả cấu hình và metadata từ Downward API trong một cây file chung. Các source có quy tắc cập nhật và hạn chế riêng; **không suy ra mọi field đều có thể thay đổi** hoặc mọi source đồng bộ cùng một thời điểm.

Một projected volume cũng có thể chứa Secret và service account token. **Không dùng điều đó làm lý do trộn dữ liệu bí mật vào ConfigMap**. Các đường dẫn phải tránh xung đột; ứng dụng và admission policy có thể cần quyền/định dạng cụ thể.

### 3.4. Bảng so sánh

| Tiêu chí | `env` / `envFrom` | Volume `configMap` | Volume `projected` chứa `configMap` |
| --- | --- | --- | --- |
| Dạng ứng dụng nhận | Biến môi trường | File | File |
| Tập source | Key ConfigMap hoặc toàn bộ key một nguồn | Một ConfigMap mỗi volume source | Có thể tổng hợp nhiều loại source |
| Giá trị khi tạo container | Được thiết lập | File được mount | File được mount |
| Sau khi ConfigMap đổi | **Không cập nhật biến trong container đang chạy** | File có thể được kubelet cập nhật sau độ trễ | File của source ConfigMap cũng có thể được cập nhật sau độ trễ |
| Cần app reload? | Thường cần Pod/container mới | Có, nếu app cache cấu hình | Có, nếu app cache cấu hình |
| `subPath` | Không áp dụng | Mount subPath **không nhận update** tự động | Mount subPath **không nhận update** tự động |
| Đọc nhiều key | `envFrom` dễ nhưng có vấn đề tên và collision | `items` có thể chọn key/path | `sources/items` có thể phối nhiều nguồn |
| Phù hợp | Startup-only settings, cấu hình process | File cấu hình, app có reload | File cấu hình kết hợp nhiều nguồn |
| Bảo mật | Có thể lộ qua môi trường/log/process inspection | Quyền file/volume và ServiceAccount cần quản lý | Càng cần chú ý khi trộn Secret/token |

---

## 4. Chính xác chuyện gì xảy ra khi `kubectl apply` cập nhật ConfigMap?

Giả sử có ConfigMap:

```yaml
data:
  THEME: "blue"
```

Vào thời điểm `T1`, bạn sửa file nguồn:

```yaml
data:
  THEME: "green"
```

và chạy:

```bash
kubectl apply -f configmap.yaml
```

Nếu API server chấp nhận, đối tượng ConfigMap live có giá trị mới. Nhưng các Pod đang chạy có thể ở các trạng thái khác nhau:

```mermaid
sequenceDiagram
    participant OP as Người vận hành / GitOps
    participant API as kube-apiserver
    participant NODE as kubelet trên node
    participant FS as ConfigMap/projected volume
    participant APP as Process ứng dụng
    OP->>API: Apply THEME=green
    API-->>OP: ConfigMap configured
    Note over API,APP: Giá trị môi trường trong process vẫn là blue
    API-->>NODE: Watch/cache phản ánh dữ liệu mới
    NODE->>FS: Cập nhật file có kiểm soát
    Note over FS,APP: File trên filesystem đã là green
    APP->>FS: Đọc lại / reopen / reload
    FS-->>APP: Nhận green
    Note over APP: Nếu app chỉ đọc lúc startup, vẫn dùng blue trong memory
```

**Dòng `configmap/app-settings configured` là xác nhận cập nhật API, không phải xác nhận ứng dụng đã sử dụng cấu hình mới.**

### 4.1. Mốc 1: ConfigMap trên API đã thay

Kiểm tra trực tiếp:

```bash
kubectl -n cm-live-lab get configmap app-settings -o yaml
kubectl -n cm-live-lab get configmap app-settings \
  -o jsonpath='{.data.THEME}{"\n"}'
```

Nếu trả `green`, Kubernetes API đang giữ giá trị mới. **Không thể từ đây suy ra** biến môi trường của container đã đổi hoặc file đã được cập nhật trên mọi node.

### 4.2. Mốc 2: kubelet cập nhật volume

Kubelet duy trì các volume dạng ConfigMap/Secret/projected theo chu kỳ đồng bộ và cơ chế watch/cache của cluster.

Với Pod còn chạy và mount thông thường, thay đổi thường xuất hiện trên filesystem **sau một khoảng trễ**. Độ trễ có thể bao gồm:

- Lúc API server ghi và phát sự kiện dữ liệu mới.
- Thời gian kubelet nhận thay đổi qua watch/cache.
- Chu kỳ sync Pod/volume.
- Tải hệ thống hoặc lỗi node/network/control plane.
- Các đặc điểm của volume plugin và phiên bản Kubernetes.

Tài liệu Kubernetes mô tả độ trễ tối đa theo mô hình **chu kỳ đồng bộ kubelet + độ trễ truyền bản cập nhật qua cache**. Đây không phải cam kết cập nhật ngay lập tức hay một SLA cố định. Đặc biệt không nên viết ứng dụng phụ thuộc vào việc mọi Pod nhìn thấy giá trị mới cùng một mili-giây.

### 4.3. Mốc 3: ứng dụng có thực sự dùng file mới?

Có nhiều kiểu ứng dụng:

| Cách ứng dụng đọc | Khi file volume thay đổi |
| --- | --- |
| Đọc và parse một lần lúc startup | **Không** tự sử dụng giá trị mới |
| Đọc file mới cho mỗi request/tác vụ | Có thể thấy dữ liệu mới ở lần đọc sau |
| Chủ động poll theo chu kỳ và reload | Dùng giá trị mới sau chu kỳ và khi validation thành công |
| Watch thay đổi thư mục/file rồi reload | Có thể dùng mới, nhưng cần xử lý đúng symlink/inode và sự kiện |
| Nhận signal/API để reload | Cần một thành phần gửi signal hoặc gọi reload đúng lúc |
| Giữ file descriptor cũ mở lâu dài | Có thể tiếp tục đọc inode cũ dù đường dẫn đã chỉ tới phiên bản mới |

**Cập nhật dữ liệu trên filesystem và reload cấu hình trong process là hai điều kiện độc lập.** Kubernetes không gọi một phương thức Java `reloadConfig()` hay tự khởi động lại NGINX chỉ vì ConfigMap volume thay đổi.

### 4.4. Nếu dùng nhiều Pod, liệu cùng nhìn thấy phiên bản mới không?

Không nhất thiết ngay lúc đó. Kubelet trên từng node có chu kỳ và cache riêng; Pod A có thể đã thấy file `green` trong khi Pod B vẫn đọc `blue`.

Nếu một thay đổi cấu hình **không tương thích giữa hai version** hoặc đòi toàn bộ Pod chuyển đồng thời, hãy thiết kế quy trình release có **version pinning, rolling rollout, kiểm tra tương thích ngược** hoặc ứng dụng có cơ chế chuyển phiên bản/cấu hình đồng bộ rõ ràng. ConfigMap volume không cung cấp transaction cập nhật đồng thời trên toàn cluster.

---

## 5. Ngoại lệ quan trọng: mount bằng `subPath` không cập nhật live

Một số ứng dụng yêu cầu mount đúng **một file** vào một thư mục đã có nhiều file trong image. Kubernetes hỗ trợ `volumeMounts[].subPath`.

Ví dụ:

```yaml
volumeMounts:
  - name: cm-direct
    mountPath: /etc/myapp/settings.yaml
    subPath: settings.yaml
    readOnly: true
```

Điều này có lợi vì chỉ thay một file đích. Nhưng với ConfigMap volume, mount qua `subPath` có một hạn chế nổi tiếng:

> **Container sử dụng ConfigMap làm volume qua `subPath` sẽ không nhận các lần cập nhật ConfigMap tự động trong Pod hiện tại.**

Vì sao? Trong các triển khai thông thường, subPath mount gắn tới đường dẫn/inode đã được xác định khi mount, không theo cơ chế chuyển symlink để đổi file như khi mount toàn bộ ConfigMap volume.

### 5.1. Tình huống thực tế

Lúc tạo Pod:

```text
ConfigMap THEME = blue
/opt/settings/theme.txt (subPath) = blue
```

Sau khi apply:

```text
ConfigMap THEME = green
ConfigMap volume thông thường = green (sau độ trễ)
SubPath file trong Pod cũ   = blue
```

Ngay cả khi ứng dụng **mỗi giây mở lại** `/opt/settings/theme.txt` qua subPath, nó vẫn có thể tiếp tục nhận giá trị cũ. Cách đảm bảo nội dung mới cho subPath là **thay Pod** để mount lại dữ liệu theo cấu hình mới.

### 5.2. Khi nào tránh subPath?

Tránh nếu yêu cầu “thay ConfigMap rồi app đang chạy nhận cấu hình mới từ file”. Các hướng khác:

1. Mount **cả thư mục ConfigMap** vào một đường dẫn riêng như `/etc/app-config` và trỏ ứng dụng tới đó.
2. Nếu ứng dụng bắt buộc file ở vị trí cụ thể, dùng cơ chế copy vào volume ghi được và reload theo quy trình **có kiểm soát**; lưu ý bản copy không tự đổi chỉ vì nguồn cập nhật.
3. Tạo ConfigMap theo phiên bản rồi triển khai Pod template mới cùng mount path đích.
4. Dùng `subPath` nếu cấu hình thuộc loại **startup-only** và tổ chức đã chọn rolling restart khi thay đổi.

**Không cố sửa giới hạn subPath bằng cách đợi lâu hơn vài phút.** Đây là đặc tính mount, không phải sự chậm trễ sync thông thường.

---

## 6. Bài thực hành: một Deployment đọc ConfigMap bằng bốn cách

Bài lab cố ý đặt **bốn đường đọc cùng dữ liệu** trong một container để nhìn thấy khác biệt:

1. `envFrom` tạo biến `CFG_THEME`.
2. `env.valueFrom.configMapKeyRef` tạo biến `ENV_REVISION`.
3. Volume `configMap` tạo file `/tmp/cm-direct/theme.txt`.
4. Volume `projected` tạo file `/tmp/cm-projected/theme.txt`.
5. `subPath` của volume `configMap` tạo file `/tmp/subpath-theme.txt`.

Khi cập nhật `THEME` và `REVISION`, biến môi trường và subPath trong Pod cũ **không tự đổi**; hai đường file từ volume thông thường có thể được cập nhật sau độ trễ.

> **An toàn:** Chỉ chạy trong cluster thử nghiệm có quyền tạo Namespace, ConfigMap và Deployment. Không đặt Secret thật trong ví dụ. Đảm bảo không có người khác dùng namespace `cm-live-lab` trước khi tạo hay dọn dẹp.

### 6.1. Kiểm tra kubeconfig, cluster và quyền

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create configmaps -n cm-live-lab
kubectl auth can-i create deployments.apps -n cm-live-lab
kubectl auth can-i get pods -n cm-live-lab
```

`kubectl auth can-i` là kiểm tra phân quyền RBAC, **không** đảm bảo admission, quota, image pull và container runtime sẽ hoạt động.

Tạo Namespace riêng:

```bash
kubectl create namespace cm-live-lab
kubectl get namespace cm-live-lab
```

Nếu namespace đã tồn tại và không rõ quyền sở hữu, **không ghi đè và không xóa**. Sử dụng namespace lab khác được cấp và thay tên nhất quán trong mọi manifest/lệnh.

### 6.2. Tạo manifest `cm-live-demo.yaml`

Lưu file sau, gồm ConfigMap và Deployment:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: cm-live-lab
  labels:
    purpose: configmap-update-training
data:
  THEME: "blue"
  LOG_LEVEL: "info"
  REVISION: "v1"
  app.properties: |
    theme=blue
    log.level=info
    revision=v1
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cm-observer
  namespace: cm-live-lab
  labels:
    app: cm-observer
spec:
  replicas: 1
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: cm-observer
  template:
    metadata:
      labels:
        app: cm-observer
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: reader
          image: busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              echo "ConfigMap observer started"
              while true; do
                printf '\ntime=%s\n' "$(date -u +%H:%M:%S)"
                printf 'env_from_CFG_THEME=%s\n' "${CFG_THEME:-missing}"
                printf 'env_keyref_ENV_REVISION=%s\n' "${ENV_REVISION:-missing}"

                printf 'direct_volume_theme='
                cat /tmp/cm-direct/theme.txt || true

                printf 'projected_volume_theme='
                cat /tmp/cm-projected/theme.txt || true

                printf 'subpath_mount_theme='
                cat /tmp/subpath-theme.txt || true

                sleep 10
              done
          envFrom:
            - prefix: CFG_
              configMapRef:
                name: app-settings
          env:
            - name: ENV_REVISION
              valueFrom:
                configMapKeyRef:
                  name: app-settings
                  key: REVISION
          volumeMounts:
            - name: cm-direct
              mountPath: /tmp/cm-direct
              readOnly: true
            - name: cm-projected
              mountPath: /tmp/cm-projected
              readOnly: true
            - name: cm-direct
              mountPath: /tmp/subpath-theme.txt
              subPath: theme.txt
              readOnly: true
          resources:
            requests:
              cpu: 20m
              memory: 24Mi
            limits:
              cpu: 100m
              memory: 64Mi
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -s /tmp/cm-projected/theme.txt"]
            periodSeconds: 5
            timeoutSeconds: 2
      volumes:
        - name: cm-direct
          configMap:
            name: app-settings
            items:
              - key: THEME
                path: theme.txt
              - key: LOG_LEVEL
                path: log-level.txt
        - name: cm-projected
          projected:
            sources:
              - configMap:
                  name: app-settings
                  items:
                    - key: THEME
                      path: theme.txt
                    - key: LOG_LEVEL
                      path: log-level.txt
```

### 6.3. Tại sao manifest này phù hợp với phép thử?

| Thành phần | Dữ liệu | Đường đọc |
| --- | --- | --- |
| `envFrom`, prefix `CFG_` | `THEME` | `${CFG_THEME}` |
| `env.valueFrom` | `REVISION` | `${ENV_REVISION}` |
| `volumes.cm-direct` | `THEME` | `/tmp/cm-direct/theme.txt` |
| `volumes.cm-projected` | `THEME` | `/tmp/cm-projected/theme.txt` |
| `cm-direct` với `subPath` | `THEME` | `/tmp/subpath-theme.txt` |

- Cùng một Pod và cùng một process loại bỏ yếu tố nhầm lẫn giữa các replica.
- Shell loop **đọc lại file mỗi 10 giây**, nên sau khi kubelet update volume, log sẽ phản ánh dữ liệu mới mà không cần ứng dụng có logic framework phức tạp.
- Biến môi trường được in lại mỗi vòng, giúp thấy giá trị **không đổi** khi ConfigMap live đổi.
- `subPath` được in mỗi vòng nhưng nội dung vẫn cố định trong Pod hiện tại.
- Readiness chỉ kiểm tra sự hiện diện của file projected, phù hợp cho lab. Nó **không chứng minh ứng dụng luôn sử dụng cấu hình mới**; trong production cần readiness có ngữ nghĩa nghiệp vụ phù hợp.

**Chú ý BusyBox và shell:** Image `busybox:1.36` thường có `sh`, `cat`, `date`, `sleep`, phù hợp để minh họa. Nếu cluster có policy cấm chạy root, registry khác hoặc filesystem đặc biệt, cần thay bằng image lab đã được tổ chức phê duyệt. Không tắt Pod Security/RBAC chỉ để chạy ví dụ.

### 6.4. Kiểm tra trước khi áp dụng

```bash
kubectl apply --dry-run=client -f cm-live-demo.yaml
kubectl apply --dry-run=server -f cm-live-demo.yaml
```

Namespace đã được tạo trước nên server-side dry-run có thể kiểm tra tài nguyên namespaced trên API server. Nếu sử dụng webhook/admission, server dry-run có thể từ chối các object không hợp lệ theo policy. Dry-run **không** chạy Pod thật.

Áp dụng:

```bash
kubectl apply -f cm-live-demo.yaml

kubectl -n cm-live-lab rollout status \
  deployment/cm-observer --timeout=180s

kubectl -n cm-live-lab get configmaps,deployments,pods -o wide
```

Output có thể tương tự:

```text
configmap/app-settings created
deployment.apps/cm-observer created
```

Nếu `rollout status` không thành công, xem Pod Events và logs; các thông báo `created/configured` chỉ phản ánh cập nhật API.

### 6.5. Kiểm tra giá trị lúc ban đầu

Xem log:

```bash
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=40 --timestamps
```

Dự kiến:

```text
time=10:20:00
env_from_CFG_THEME=blue
env_keyref_ENV_REVISION=v1
direct_volume_theme=blue
projected_volume_theme=blue
subpath_mount_theme=blue
```

Các mốc thời gian chỉ minh họa. Cả bốn đường biểu diễn `THEME` ban đầu đều là `blue` vì Pod được tạo khi ConfigMap live chưa đổi.

Đọc trực tiếp:

```bash
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  sh -c 'printf "env=%s\n" "$CFG_THEME"; cat /tmp/cm-direct/theme.txt; cat /tmp/cm-projected/theme.txt; cat /tmp/subpath-theme.txt'
```

Lệnh này kiểm tra dữ liệu trong container. Nếu file không tồn tại, xem `items`, tên key, `volumeMounts` và Pod Events trước khi thay cấu hình hàng loạt.

---

## 7. Thay ConfigMap rồi kiểm chứng từng cơ chế cập nhật

### 7.1. Sửa đúng file nguồn

Trong **phần ConfigMap** của `cm-live-demo.yaml`, đổi:

```diff
 data:
-  THEME: "blue"
-  LOG_LEVEL: "info"
-  REVISION: "v1"
+  THEME: "green"
+  LOG_LEVEL: "debug"
+  REVISION: "v2"
   app.properties: |
-    theme=blue
-    log.level=info
-    revision=v1
+    theme=green
+    log.level=debug
+    revision=v2
```

Đoạn trên chỉ minh họa diff; để apply cần sửa nội dung YAML hoàn chỉnh. **Không sửa Pod template hoặc Deployment spec** tại bước này, để bảo đảm ta chỉ kiểm tra hiệu ứng cập nhật ConfigMap.

### 7.2. Apply và xem phản hồi API

```bash
kubectl diff -f cm-live-demo.yaml
kubectl apply -f cm-live-demo.yaml
```

Kết quả thường gặp:

```text
configmap/app-settings configured
deployment.apps/cm-observer unchanged
```

Chính dòng `deployment.apps/cm-observer unchanged` giúp thấy **Deployment Pod template không đổi** chỉ vì đối tượng ConfigMap mà nó tham chiếu có dữ liệu mới.

Kiểm tra API:

```bash
kubectl -n cm-live-lab get configmap app-settings \
  -o jsonpath='{.data.THEME}{" "}{.data.REVISION}{"\n"}'
```

Dự kiến:

```text
green v2
```

### 7.3. Theo dõi log trong Pod chưa bị thay thế

```bash
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=40 --follow
```

Sau khi kubelet làm mới các volume, dự kiến:

```text
env_from_CFG_THEME=blue
env_keyref_ENV_REVISION=v1
direct_volume_theme=green
projected_volume_theme=green
subpath_mount_theme=blue
```

**Không cam kết xuất hiện ngay sau một vòng `sleep 10`.** Có thể cần chờ qua vài chu kỳ sync. Nếu giá trị chưa đổi, kiểm tra lại API, tên ConfigMap, mount, file, trạng thái kubelet và thời gian quan sát trước khi kết luận lỗi.

### 7.4. Bảng kết quả quan trọng nhất của bài

| Nơi đọc | Trước apply | Sau ConfigMap update, Pod cũ vẫn chạy | Sau tạo lại Pod |
| --- | --- | --- | --- |
| ConfigMap API `THEME` | `blue` | `green` | `green` |
| `CFG_THEME` từ `envFrom` | `blue` | **`blue`** | `green` |
| `ENV_REVISION` từ `configMapKeyRef` | `v1` | **`v1`** | `v2` |
| `/tmp/cm-direct/theme.txt` | `blue` | `green` **sau độ trễ** | `green` |
| `/tmp/cm-projected/theme.txt` | `blue` | `green` **sau độ trễ** | `green` |
| `/tmp/subpath-theme.txt` | `blue` | **`blue`** | `green` |
| Process sử dụng cấu hình trong memory | Tùy app | Tùy app reload; **không tự đổi** | Đọc lại khi app khởi động |

Bảng giả sử ConfigMap còn tồn tại, kubelet hoạt động bình thường, mounts như manifest và Pod mới được tạo từ template tham chiếu cùng tên ConfigMap.

**Điểm cần nhớ:** “Volume được chiếu đã đổi file” không đồng nghĩa “application đang dùng setting mới”. Đối với ứng dụng chỉ load `.properties` một lần ở startup, kết quả nghiệp vụ có thể vẫn là `blue`.

### 7.5. Xem symlink của volume nếu muốn hiểu cơ chế

Trên nhiều cluster Linux, kubelet dùng cơ chế ghi dữ liệu theo phiên bản và cập nhật symlink để đưa bộ file mới vào mount ConfigMap/projected.

Có thể quan sát:

```bash
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  ls -la /tmp/cm-direct

kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  ls -la /tmp/cm-projected
```

Đầu ra có thể có:

```text
..data -> ..2026_...
theme.txt -> ..data/theme.txt
log-level.txt -> ..data/log-level.txt
```

Đây là **minh họa cơ chế triển khai thường gặp**, không phải giao diện API mà ứng dụng nên phụ thuộc vào tên symlink nội bộ. Kiểm tra nội dung file theo đường dẫn cấu hình là cách sử dụng đúng.

---

## 8. Khởi động lại Deployment để mọi cơ chế nhận cấu hình mới

Để buộc tạo **Pod mới** có environment được giải quyết lại, dùng:

```bash
kubectl -n cm-live-lab rollout restart deployment/cm-observer
kubectl -n cm-live-lab rollout status \
  deployment/cm-observer --timeout=180s
```

Sau đó:

```bash
kubectl -n cm-live-lab get pods -l app=cm-observer -o wide

kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=30 --timestamps
```

Dự kiến:

```text
env_from_CFG_THEME=green
env_keyref_ENV_REVISION=v2
direct_volume_theme=green
projected_volume_theme=green
subpath_mount_theme=green
```

### 8.1. Tại sao restart có tác dụng?

`kubectl rollout restart` cập nhật annotation trong **Pod template** của Deployment, khiến controller tạo ReplicaSet/revision mới và thay Pod theo chiến lược rollout. Pod mới được khởi tạo trong khi ConfigMap API đã có dữ liệu mới:

- Kubelet tạo container mới và giải quyết env references.
- ConfigMap/projected volumes được mount vào Pod mới với dữ liệu tương ứng.
- `subPath` được mount lại ở thời điểm tạo Pod.
- Process ứng dụng chạy lại bước load cấu hình.

`rollout restart` **không sửa ConfigMap**; nó thay Pod template để yêu cầu tạo lại Pod.

### 8.2. Không chỉ xóa container hoặc process bên trong Pod

Nếu một process tự restart nhưng container/Pod không được tạo mới, không nên mặc định kết luận môi trường mới đã được giải quyết. Khi cần bảo đảm nhất quán với ConfigMap version mới, **rolling replacement Pod** là quy trình dễ kiểm chứng hơn một container restart ngẫu nhiên.

### 8.3. Restart trực tiếp có thể tạo drift

Trong hệ thống GitOps, `kubectl rollout restart` là thao tác imperative cập nhật Pod template live. Công cụ đồng bộ có thể nhìn thấy annotation khác nguồn và xử lý theo policy riêng.

Cách chuẩn cho release production có thể là:

- Commit thay đổi ConfigMap vào Git.
- Commit thêm version/hash vào Pod template để kích hoạt rollout.
- Hoặc dùng Kustomize/Helm/GitOps workflow sinh manifest theo version.
- Theo dõi diff, rollout status và smoke test ứng dụng.
- Ghi nhận version cấu hình đã chạy tại từng Pod.

**Không dựa vào một lệnh thủ công không được lưu trong nguồn** nếu tổ chức yêu cầu triển khai tái lập và audit.

### 8.4. Trường hợp nhiều replicas

Nếu Deployment có ba Pod, một đợt rolling restart có thể khiến các Pod chuyển từ cấu hình cũ sang mới **theo từng đợt**. Trong thời gian đó, hai version cấu hình có thể đồng thời phục vụ request.

Điều này thường chấp nhận được nếu setting backward-compatible, nhưng có rủi ro với:

- Feature flag thay đổi schema hoặc protocol.
- Tham số xác thực/tên endpoint không còn tương thích.
- Cấu hình ghi vào database/queue thay đổi ngữ nghĩa.
- Cấu hình thay đổi khả năng đọc dữ liệu giữa Pod cũ và mới.

Cần thiết kế **giai đoạn chuyển tiếp** thay vì giả định mọi Pod đổi cùng lúc.

---

## 9. Tại sao ứng dụng có thể không nhận file mới dù volume đã cập nhật?

### 9.1. Ứng dụng chỉ đọc cấu hình khi startup

Mô hình rất phổ biến:

```text
Process startup
   ↓
read /etc/app-config/app.properties
   ↓
parse vào object Configuration trong memory
   ↓
phục vụ request dựa trên object đó
```

Sau đó file đổi, nhưng `Configuration` trong memory vẫn giữ giá trị cũ. Đây là **hành vi ứng dụng**, không phải lỗi của ConfigMap projection.

Cách xử lý:

1. **Rolling restart Pod** khi thay đổi cấu hình.
2. Dùng cơ chế reload do framework hỗ trợ.
3. Viết watcher/poller nhẹ kiểm tra version/mtime/nội dung rồi parse lại.
4. Nếu cần atomically switch, parse cấu hình mới vào object mới, validate và chỉ thay tham chiếu runtime sau khi thành công.

### 9.2. Watch inode cũ có thể bỏ lỡ cập nhật

Trong các triển khai volume ConfigMap thường gặp, kubelet ghi file ở thư mục phiên bản và **đổi symlink** trỏ tới bộ file mới. Nếu ứng dụng đăng ký `inotify`/filesystem watcher trực tiếp lên **inode file cũ**, event nhận được có thể không giống một thao tác “ghi thêm vào cùng file”.

Vì thế:

- Nên watch **thư mục chứa mount** hoặc theo dõi thay đổi đường dẫn/version, không chỉ inode của file.
- Mở lại file từ đường dẫn khi phát hiện cập nhật.
- Xử lý các event như delete/move/recreate theo đặc tính filesystem.
- Có fallback polling theo chu kỳ nếu watcher bỏ lỡ event.
- Debounce và validate cấu hình trước khi reload để tránh nhiều lần reload không cần thiết.

Không viết logic ứng dụng phụ thuộc vào tên thư mục `..2026_...` do kubelet tạo; đó là chi tiết triển khai.

### 9.3. File descriptor cũ có thể vẫn đọc dữ liệu cũ

Một process mở `/etc/app-config/settings.yaml` và giữ file descriptor, sau đó kubelet chuyển symlink sang file mới:

```text
FD đã mở → file inode cũ
Đường dẫn /etc/app-config/settings.yaml → file inode mới
```

Nếu ứng dụng không reopen đường dẫn, lần đọc tiếp theo từ FD cũ có thể tiếp tục thấy nội dung cũ. Trong Java, cần đóng/reopen stream hoặc dùng API reload đúng vòng đời.

Điều đó giải thích vì sao “`cat` từ shell đã thấy mới nhưng ứng dụng vẫn dùng cũ”.

### 9.4. Reload cần xử lý lỗi parser

Nếu ConfigMap bị cập nhật thành nội dung không hợp lệ, ví dụ:

```properties
cache.ttl.seconds=not-a-number
```

một ứng dụng reload đúng có thể:

- Đọc nội dung mới.
- Validate schema/range.
- Từ chối áp dụng nếu không hợp lệ.
- Giữ cấu hình cũ đang chạy, ghi lỗi và cảnh báo.
- Gắn metric/config version để đội vận hành biết trạng thái không còn đồng nhất với nguồn.

Không tự động đặt process vào trạng thái hỏng chỉ vì một key tùy chọn sai, trừ khi đây là yêu cầu bảo mật/consistency có chủ đích.

**Phải phân biệt:** Kubernetes đã cập nhật file thành công, nhưng ứng dụng **cố tình không chấp nhận** config mới vì validation fail. Trong trường hợp đó, khôi phục ConfigMap nguồn hoặc sửa file là thao tác đúng.

---

## 10. Khi thay nhiều key, tính nhất quán là vấn đề quan trọng

Một ConfigMap có thể chứa nhiều key liên quan:

```yaml
data:
  API_HOST: "api-v2"
  API_PORT: "8080"
  API_PROTOCOL: "https"
```

Giả sử `API_HOST`, `API_PORT`, `API_PROTOCOL` phải tạo thành một nhóm hợp lệ. Nếu ứng dụng đọc ba file độc lập đúng lúc kubelet chuyển version, cần cân nhắc tính nhất quán trong một lần đọc, nhất là khi ứng dụng mở từng đường dẫn ở những thời điểm khác nhau.

### 10.1. Atomic writer không có nghĩa “transaction toàn cluster”

Cơ chế cập nhật volume thường được thiết kế để chuyển một cây dữ liệu qua symlink, giảm nguy cơ thấy file bị ghi dở. Nhưng:

- Không bảo đảm các Pod trên nhiều node cập nhật cùng lúc.
- Không đồng bộ với DB migrations hay Service endpoints.
- Không bảo đảm ứng dụng đọc nhiều file qua những lần mở khác nhau luôn dùng cùng một version nếu cập nhật xảy ra giữa các lần đọc.
- Không bảo đảm nhiều ConfigMap source hoặc nhiều volume trên cùng Pod được cập nhật như một transaction liên nguồn.

### 10.2. Mẫu một file cấu hình có version

Thay vì tách 10 key liên quan thành 10 file, có thể dùng một file chứa toàn bộ config:

```yaml
data:
  settings.yaml: |
    version: "2026-11-config-v2"
    api:
      host: api-v2
      port: 8080
      protocol: https
    cache:
      ttlSeconds: 30
```

Ứng dụng:

1. Đọc một file đầy đủ.
2. Parse toàn bộ thành cấu hình tạm.
3. Validate tương quan giữa các field.
4. Chỉ thay config runtime khi hợp lệ.
5. Log/metric version đã áp dụng.

Kể cả với một file, vẫn cần định nghĩa xử lý khi reload fail và cách rollback.

### 10.3. Không đồng bộ các Pod bằng cách “đợi 30 giây”

Với một hệ thống có yêu cầu nhất quán giữa replicas, dùng:

- Versioned ConfigMap và rolling rollout/Pod recreation.
- Endpoint readiness theo config version hoặc điều kiện kết nối thích hợp.
- Giai đoạn hỗ trợ đồng thời v1/v2 trong giao thức.
- Feature flag service có cơ chế phân phối/cấp version phù hợp khi thay đổi thật sự cần điều khiển thời gian thực.
- Theo dõi actual version ở từng Pod trước khi chuyển giai đoạn.

Không coi việc ngủ một khoảng cố định sau `apply` là cơ chế đồng bộ đáng tin.

---

## 11. `immutable: true` và ConfigMap theo phiên bản

Một ConfigMap có thể đặt:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-v1
  namespace: cm-live-lab
immutable: true
data:
  THEME: "blue"
```

Khi một ConfigMap đã được đánh dấu immutable, không thể cập nhật nội dung `data` hoặc `binaryData` của object đó. Tùy chính sách API và thao tác, muốn thay giá trị phải tạo **ConfigMap mới** (thường với tên version khác), rồi cập nhật tham chiếu trong Pod template.

### 11.1. Vì sao dùng immutable?

- Ngăn thay đổi nội dung ConfigMap được dùng bởi một release đã kiểm thử.
- Giúp xác định chính xác Pod template đang tham chiếu config nào.
- Có thể giảm tải watch tới API server trong các trường hợp quy mô lớn theo cơ chế Kubernetes.
- Hỗ trợ rollback theo artifact/version rõ ràng nếu giữ lại ConfigMap cũ.

### 11.2. Quy trình versioned ConfigMap

```text
ConfigMap app-settings-v1 (THEME=blue)
   ↓
Deployment template tham chiếu app-settings-v1
   ↓
Pod chạy version v1

Tạo ConfigMap app-settings-v2 (THEME=green)
   ↓
Đổi Deployment template tham chiếu app-settings-v2
   ↓
Rolling update tạo Pod mới
   ↓
Xác minh version v2 trên Pod mới
```

**Lưu ý:** Không tự xóa `app-settings-v1` ngay khi Pod đầu tiên lên v2; các Pod cũ trong rolling update hoặc rollback vẫn có thể cần nó.

### 11.3. Vì sao không nên xóa rồi tạo lại cùng tên trên production?

Với immutable ConfigMap, một số người muốn xóa object cũ rồi tạo object mới **cùng tên**. Cách đó nguy hiểm vì:

- Pod hiện tại có thể giữ mount cũ, không tự lấy nội dung mới.
- Pod mới xuất hiện trong khoảng ConfigMap chưa tồn tại có thể lỗi.
- Có race condition giữa deletion, controller reconciliation và pod scheduling.
- Khó audit version nào thuộc lần triển khai nào.
- Nếu GitOps đồng bộ lại object cũ, bạn có thể tạo vòng thao tác mâu thuẫn.

Thường an toàn hơn khi dùng **tên theo version/digest**, đổi Pod template theo PR và cleanup có kiểm soát khi không còn consumer.

---

## 12. Kustomize, Helm và cách kích hoạt rollout bằng cấu hình nguồn

### 12.1. Vấn đề: sửa ConfigMap không tự đổi Pod template

Nếu Deployment vẫn tham chiếu `app-settings`, và bạn chỉ cập nhật `data.THEME`, controller Deployment không thấy thay đổi `spec.template`. Do vậy nó **không tự tạo revision mới** chỉ vì ConfigMap live đổi.

Để có rollout theo thay đổi cấu hình, quy trình triển khai có thể đưa version/hash config vào Pod template.

### 12.2. Kustomize `configMapGenerator`

Kustomize có thể sinh ConfigMap từ literals/files, thường với **hash suffix** trong tên và cập nhật tham chiếu đã được khai báo phù hợp trong kết quả build.

Ví dụ cấu trúc minh họa:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
    app.properties
```

`kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
configMapGenerator:
  - name: app-settings
    files:
      - app.properties
```

Chạy:

```bash
kubectl kustomize ./k8s/base
kubectl apply -k ./k8s/base
```

Khi file `app.properties` thay đổi, tên ConfigMap sinh ra **có thể đổi theo hash nội dung**. Nếu Deployment tham chiếu ConfigMap đúng cách để Kustomize nhận diện và rewrite, Pod template cũng đổi tên ConfigMap tham chiếu → tạo rollout. Cần **kiểm tra manifest đã render** để xác minh thực tế.

**Không đánh đồng `kubectl apply -f` với Kustomize generator:** `apply -f` trên một ConfigMap tên cố định không tự sinh hash suffix hoặc tự sửa Pod template.

### 12.3. Helm checksum annotation

Một chart Helm có thể đặt checksum của ConfigMap vào Pod template annotation, ví dụ theo template được chart định nghĩa:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<hash-generated-from-config-template>"
```

Đây là **ý tưởng khái niệm**, không phải Helm template chạy độc lập. Khi cấu hình thay đổi, checksum đổi → Pod template đổi → Deployment rolling update. Với các chart thực, checksum phải được tính từ nội dung sau render bằng cơ chế template Helm phù hợp.

Nếu tổ chức sử dụng Helm hoặc GitOps, cần follow release workflow chính thức, không chỉnh live ConfigMap và hy vọng chart sẽ tự phát hiện ý định nâng cấp.

### 12.4. Version label/annotation có phải một giải pháp?

Ví dụ:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.invalid/revision: "2026-11-29-v2"
```

Khi annotation trong Pod template đổi, Deployment tạo revision mới. Tuy nhiên cách này **chỉ hữu ích nếu team cập nhật version đúng mỗi khi config đổi**. Một version thủ công dễ quên có thể khiến Pod không được thay như dự kiến.

Khi dùng ConfigMap generator, digest/checksum nên dựa trên nguồn **được review**, tránh phụ thuộc vào một giá trị live có thể bị sửa ngoài pipeline.

### 12.5. Dọn ConfigMap cũ

`kubectl apply` thông thường **không tự xóa mọi ConfigMap cũ** khi một generator sinh ra tên mới. Nếu không có cơ chế prune/garbage collection do công cụ quản lý, ConfigMap cũ có thể tồn tại lâu dài.

Trước khi xóa một ConfigMap cũ:

1. Tìm workload/Pod đang tham chiếu nó.
2. Kiểm tra rollout và rollback policy.
3. Xác nhận không còn Pod nào cần nó trong quá trình tạo lại.
4. Đảm bảo lịch sử release và khả năng phục hồi.
5. Xóa bằng quy trình được duyệt, không chạy xóa hàng loạt theo tên đoán.

---

## 13. Những tình huống ứng dụng cụ thể

### 13.1. Java/Spring Boot đọc environment

Ví dụ ứng dụng Java:

```java
String theme = System.getenv("CFG_THEME");
System.out.println("Selected theme: " + theme);
```

Giá trị này được lấy từ môi trường process. Khi ConfigMap cập nhật `THEME`, environment bên trong JVM **không thay**. Việc gọi `System.getenv` nhiều lần không biến nó thành một client watch ConfigMap.

Các property binding của framework có thể được khởi tạo/cached riêng; muốn cập nhật động phải dùng cơ chế refresh có chủ đích hoặc tạo Pod mới. Không giả định mọi phiên bản Spring Boot tự reload env hoặc file ConfigMap.

### 13.2. Java đọc file cấu hình mỗi lần

Ví dụ khái niệm:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("/etc/app-config/theme.txt");
String theme = Files.readString(path).trim();
```

Khi gọi lại `Files.readString` sau khi kubelet đã cập nhật mount thông thường, chương trình **có thể** thấy giá trị mới. Đây không phải cam kết thời điểm xuất hiện; cần xử lý `IOException`, file tạm không sẵn sàng hoặc dữ liệu không hợp lệ theo hợp đồng ứng dụng.

Không đọc file lại cho từng request nếu cấu hình lớn hoặc performance nhạy cảm; có thể dùng background refresh với snapshot và validation.

### 13.3. NGINX dùng config file

Nếu NGINX lấy file cấu hình từ ConfigMap volume, sửa file trên mount **không mặc nhiên yêu cầu NGINX đọc lại cấu hình và reload worker**.

Có thể cần:

- Signal reload hợp lệ hoặc command reload do NGINX hỗ trợ.
- Một controller/reloader được phê duyệt theo dõi thay đổi.
- Rolling restart khi dùng phiên bản config mới.

Đừng tự tạo sidecar có quyền cao chỉ để gửi signal nếu image/Pod Security không cho phép; đánh giá kiến trúc và rủi ro thay vì áp dụng mẫu máy móc.

### 13.4. JVM giữ file descriptor cấu hình cũ

Một thư viện Java đọc `.properties` khi ứng dụng start có thể giữ object trong memory. Khi ConfigMap file đổi, thư viện đó không hề biết. Nếu sử dụng `WatchService`, cần hiểu cơ chế symlink/mount, xử lý sự kiện có thể bị bỏ lỡ và reload an toàn.

Tốt nhất đặt một **component quản lý cấu hình** chịu trách nhiệm đọc, validate, version và atomically publish snapshot vào ứng dụng.

### 13.5. Config thay đổi không có backward compatibility

Giả sử ConfigMap v1 có:

```text
PAYMENT_PROTOCOL=v1
```

và v2 có:

```text
PAYMENT_PROTOCOL=v2
```

Nếu Pod A dùng env v1 còn Pod B đã reload file v2, client có thể nhận kết quả khác nhau tùy backend. Giải pháp không nằm ở đợi kubelet sync nhanh hơn mà là **đảm bảo giao thức hỗ trợ chuyển tiếp, rollout có chặng và đo SLO**.

---

## 14. `optional`, key bị thiếu và vấn đề mount

### 14.1. Tham chiếu key bắt buộc

Ví dụ:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
```

Nếu ConfigMap/key bắt buộc không tồn tại ở thời điểm kubelet khởi tạo container, Pod có thể rơi vào trạng thái lỗi cấu hình container, chẳng hạn `CreateContainerConfigError`, cho đến khi tham chiếu được thỏa mãn.

Tương tự với volume ConfigMap, thiếu ConfigMap hoặc key được chọn qua `items` có thể khiến setup volume thất bại và container chưa khởi chạy. Đọc **Pod Events** để biết chính xác key, name và namespace.

### 14.2. `optional: true` cần được dùng có chủ đích

Có thể đặt optional:

```yaml
env:
  - name: APP_THEME
    valueFrom:
      configMapKeyRef:
        name: app-settings
        key: THEME
        optional: true
```

hoặc:

```yaml
volumes:
  - name: optional-settings
    configMap:
      name: app-settings
      optional: true
```

`optional` giúp một số thiếu vắng không chặn khởi tạo theo ngữ nghĩa từng source. Tuy nhiên:

- Ứng dụng phải có default hợp lý khi biến/file không tồn tại.
- Không dùng optional cho cấu hình **bắt buộc để bảo mật**.
- Không hứa rằng optional sẽ khiến dữ liệu luôn được tạo với giá trị trống; cần xử lý trường hợp không có biến/file đúng cách.
- Với Pod đang chạy và mount thông thường, ConfigMap được tạo về sau có thể xuất hiện sau sync; với env trong container đang chạy, **không** tự thêm biến mới.

### 14.3. Một file bị bỏ khỏi ConfigMap thì sao?

Nếu loại bỏ key `THEME` từ `data`:

- Các container đang chạy vẫn giữ environment đã được tạo trước đó.
- Volume mount thông thường có thể phản ánh việc file không còn sau kubelet sync.
- Ứng dụng mở `/tmp/cm-direct/theme.txt` có thể gặp `No such file or directory`.
- Pod mới có tham chiếu bắt buộc đến key cũ có thể không khởi tạo được.
- Với mount `subPath`, Pod đang chạy không tự cập nhật theo việc xóa key.

Do đó, **xóa key** là thay đổi có thể phá hợp đồng API cấu hình; cần kiểm kê consumer trước khi deploy.

### 14.4. Tên key và đường dẫn file

Một ConfigMap có thể chứa key `app.properties`, nhưng khi dùng `items` bạn có thể đặt file dưới tên khác:

```yaml
items:
  - key: app.properties
    path: config/app.properties
```

Khi mount volume ở `/etc/myapp`, đường dẫn trong container thành `/etc/myapp/config/app.properties`, theo các quy tắc path mà API server cho phép.

Không tùy tiện dùng `../` hoặc absolute path trong `path`: Kubernetes validation có ràng buộc nhằm tránh thoát khỏi volume root.

---

## 15. Giám sát và kiểm chứng version cấu hình trên mọi Pod

### 15.1. Không chỉ kiểm tra ConfigMap API

Để công bố thành công của một thay đổi config, có thể cần bằng chứng:

| Tầng | Chỉ tiêu kiểm tra |
| --- | --- |
| Git / manifest | Commit chứa cấu hình đã review |
| API server | `data`, `resourceVersion`, `immutable` đúng |
| Pod template | Đã đổi tên/version/hash tham chiếu nếu cần rollout |
| Kubelet volume | File mount thường đã được cập nhật hoặc Pod mới đã mount version mới |
| Environment | Pod mới nhận biến từ ConfigMap mới |
| Application runtime | Endpoint/log/metric cho biết **version thực sự đang dùng** |
| Readiness/SLO | Ứng dụng có thể phục vụ request và lỗi không tăng |
| Rollback | Có thể quay lại config cũ và xác minh dữ liệu/behavior |

`resourceVersion` của ConfigMap là metadata phục vụ concurrency/watch, **không phải một version nghiệp vụ có thể so sánh giữa các resource tùy ý**. Nếu cần đo version cấu hình ứng dụng, nên thêm **revision/digest do pipeline sinh**.

### 15.2. Pod annotations có thể ghi dấu config revision

Ví dụ:

```yaml
spec:
  template:
    metadata:
      annotations:
        config.example.invalid/revision: "v2"
```

Khi Pod mới được tạo từ template v2, bạn có thể xem annotation. Nhưng annotation chỉ là bằng chứng về **ý định triển khai**, không chứng minh application đã parse và sử dụng đúng nội dung. Kết hợp thêm endpoint hoặc metric `loaded_config_revision`.

### 15.3. Mẫu ứng dụng báo cấu hình đã nạp

Ví dụ endpoint nội bộ:

```json
{
  "loadedConfigRevision": "v2",
  "loadedAt": "2026-11-29T09:00:00Z",
  "reloadStatus": "success"
}
```

Dữ liệu này chỉ là **mẫu response tự thiết kế**, không phải một API mặc định của Kubernetes. Với production, không để endpoint tiết lộ Secret, token, mật khẩu hay toàn bộ cấu hình nhạy cảm.

Nếu rollout có nhiều Pod, cần kiểm tra **từng replica** hoặc tổng hợp metric có nhãn Pod/version, không chỉ gọi một lần vào Service.

---

## 16. Troubleshooting theo triệu chứng

### 16.1. Bộ lệnh kiểm tra nhanh

```bash
# Đích, ConfigMap và Deployment
kubectl config current-context

kubectl -n cm-live-lab get configmap app-settings -o yaml
kubectl -n cm-live-lab describe deployment cm-observer

# Pod và sự kiện
kubectl -n cm-live-lab get pods -l app=cm-observer -o wide
kubectl -n cm-live-lab get events --sort-by=.lastTimestamp

# Log quá trình đọc cấu hình
kubectl -n cm-live-lab logs \
  deployment/cm-observer -c reader --tail=100

# Đường file volume trong container
kubectl -n cm-live-lab exec deployment/cm-observer -c reader -- \
  sh -c 'ls -la /tmp/cm-direct; cat /tmp/cm-direct/theme.txt; cat /tmp/cm-projected/theme.txt; cat /tmp/subpath-theme.txt'
```

`kubectl exec` cần quyền trên `pods/exec`, có thể khác quyền `get pods`. Nếu image không có shell, dùng command tool chuyên dụng hoặc tín hiệu ứng dụng thay vì cố `exec sh`.

### 16.2. Bảng triệu chứng và nguyên nhân gợi ý

| Triệu chứng | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| ConfigMap đã `green`, env vẫn `blue` | **Hành vi expected của environment trong container cũ** | Rolling restart/Pod replacement nếu muốn đổi env |
| ConfigMap `green`, volume vẫn `blue` ngay lập tức | Kubelet sync/cache propagation chưa xong | Theo dõi sau độ trễ, đọc logs/Pod Events |
| Volume vẫn `blue` kéo dài | Sai ConfigMap name/namespace, mount, node/kubelet problem | Kiểm tra API, Pod spec, node và sự kiện |
| Direct volume đổi, projected volume không đổi | `projected.sources` hoặc `items` sai, sync, path sai | So cấu hình hai volume và đường file |
| `subPath` luôn giữ `blue` | **Đặc tính không nhận update live** | Thay Pod hoặc bỏ subPath |
| File mới đã có nhưng app vẫn dùng cũ | App cache config, giữ file descriptor cũ, không reload | Reopen/reload, validate hoặc rolling restart |
| `CreateContainerConfigError` | ConfigMap/key bắt buộc thiếu, env mapping sai | Pod Events, name/key/optional |
| Pod `ContainerCreating` và `FailedMount` | ConfigMap/key hoặc mount setup có lỗi | `describe pod`, kiểm tra `items`, `subPath`, volume |
| Biến từ `envFrom` không có | Key không hợp lệ, prefix/collision, image env, thiếu source | `describe pod`, Events và in env có kiểm soát |
| Mount cả thư mục khiến file ứng dụng biến mất | Volume che nội dung image ở mount path | Chọn thư mục config riêng, dùng đường dẫn mới |
| ConfigMap update báo forbidden | RBAC hoặc admission policy | `kubectl auth can-i`, policy cluster |
| `immutable ConfigMap` không chỉnh sửa được | `immutable: true` | Tạo tên/version mới, sửa Pod template |
| Restart xong Pod không Ready | Image/probe/config mới sai, quota/capacity | Rollout status, logs, Events, rollback |
| Một Pod đã v2, Pod khác v1 | Rolling rollout hoặc kubelet sync lệch nhịp | Xem revision từng Pod và cơ chế update |
| Thay file nhưng NGINX không reload | Ứng dụng không tự đọc lại file | Reload signal/API hoặc rolling restart |
| Pod mới lỗi do thiếu key đã xóa | Contract config không backward-compatible | Khôi phục key hoặc phát hành code hỗ trợ chuyển tiếp |
| GitOps hoàn tác sửa live | Source of truth khác cluster | Sửa Git/manifests, theo policy sync |
| `kubectl apply` thành công nhưng không thấy config mới | Kiểm tra nhầm context/namespace/Pod | Context, Pod spec, name, data, app loaded version |

### 16.3. Phân biệt `ConfigMap updated` với `Pod rolled out`

Nếu chỉ đổi ConfigMap:

```text
kubectl apply → configmap/app-settings configured
Deployment     → unchanged
Pod UID        → giữ nguyên
```

Đây là hành vi bình thường. Nếu yêu cầu cập nhật environment, **cần đổi Pod template hoặc thay Pod**.

Nếu bạn chạy rollout restart:

```text
Deployment Pod template annotation thay đổi
ReplicaSet revision mới
Pod UID mới
env/config được nạp lại khi Pod mới khởi tạo
```

Lúc này phải giám sát rollout và kiểm thử ứng dụng, không chỉ xem `kubectl get configmap`.

### 16.4. Volume mount đúng nhưng application lỗi parse

Ví dụ file `.properties` mới có key bắt buộc bị viết sai. Kubelet vẫn có thể mount file vì dữ liệu hợp lệ ở mức ConfigMap. Nhưng framework Java/NGINX có thể từ chối parse hoặc chạy với default sai.

Quy trình:

1. Đọc đúng file trong container.
2. So bản render với manifest nguồn.
3. Dùng validator/syntax check phù hợp ứng dụng trong CI.
4. Xem log parser/reload.
5. Khôi phục revision hoặc sửa giá trị theo PR.
6. Xác minh Pod Ready và request nghiệp vụ.

Không chỉnh `readinessProbe` thành luôn 200 chỉ để che lỗi cấu hình.

---

## 17. Ranh giới bảo mật, RBAC và dữ liệu nhạy cảm

### 17.1. ConfigMap không dành cho credential

Các ví dụ **không nên** lưu trong ConfigMap:

```text
DB_PASSWORD
AWS_SECRET_ACCESS_KEY
OAUTH_CLIENT_SECRET
PRIVATE_KEY_PEM
SESSION_SIGNING_KEY
```

Dùng Secret hoặc hệ thống quản lý bí mật được tổ chức phê duyệt, cùng RBAC, encryption-at-rest/secret-store policies khi cần. Kubernetes Secret cũng không tự bảo đảm an toàn tuyệt đối nếu quyền đọc rộng hoặc ghi vào log; phải thiết kế bảo mật end-to-end.

### 17.2. Biến môi trường có những rủi ro quan sát

Environment có thể bị lộ qua log debug, dump process, crash report, diagnostic endpoint hoặc công cụ có quyền truy cập container. Vì vậy dù dùng Secret làm env, cần hạn chế logging giá trị và quyền `exec/debug`.

Trong lab, ta chỉ in các giá trị công khai như THEME và REVISION. **Không** sao chép lệnh in toàn bộ environment của ứng dụng production chứa credential vào output chia sẻ.

### 17.3. ConfigMap volume thường được mount read-only

Mount như:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app-config
    readOnly: true
```

Container không nên cố ghi trực tiếp vào file do kubelet quản lý. Nếu ứng dụng cần tạo file runtime, hãy dùng volume ghi được khác (ví dụ `emptyDir` cho dữ liệu tạm) và quản lý đường đọc/ghi tách biệt.

Nếu buộc phải copy cấu hình sang nơi ghi được, cần nhớ file copy không tự được kubelet cập nhật; phải thiết kế sync/reload riêng.

### 17.4. RBAC tối thiểu

Quyền `get/list/watch configmaps` có thể lộ cấu hình của workload khác trong namespace. Không cấp quyền quá rộng chỉ để ứng dụng nhận ConfigMap volume — **kubelet thực hiện mount dữ liệu**, ứng dụng không nhất thiết cần gọi Kubernetes API.

Một ứng dụng Java chỉ đọc `/etc/app-config/theme.txt` không cần token ServiceAccount với quyền `get configmaps` nếu không tự dùng API watch ConfigMap.

---

## 18. Bài tập mở rộng và các tình huống

### Bài A — Thay `LOG_LEVEL`, giữ Pod nguyên

Thay `LOG_LEVEL: "info"` thành `"debug"` trong ConfigMap, nhưng không đổi Pod template.

**Câu hỏi:** `CFG_LOG_LEVEL` sẽ là giá trị gì trong container đang chạy? File `/tmp/cm-direct/log-level.txt` sẽ ra sao?

**Định hướng:** Biến môi trường giữ `info`; file volume thông thường có thể thành `debug` sau độ trễ kubelet. App có dùng giá trị mới hay không còn tùy nó reload file.

### Bài B — `subPath` trong NGINX

Một NGINX Pod mount một ConfigMap key vào `/etc/nginx/nginx.conf` qua `subPath`. Bạn apply bản ConfigMap mới và chờ vài phút.

**Câu hỏi:** Vì sao NGINX vẫn dùng nội dung cũ?

**Định hướng:** SubPath không nhận update tự động; ngay cả với mount thông thường NGINX còn cần reload cấu hình. Xem giải pháp mount thư mục hoặc rolling restart.

### Bài C — Key bị thiếu khi scale Deployment

Một Deployment có `env.valueFrom.configMapKeyRef.key: API_URL`. ConfigMap mới xóa `API_URL`. Các Pod cũ vẫn chạy, Pod mới không khởi tạo được.

**Câu hỏi:** Điều gì xảy ra ở mỗi lớp?

**Định hướng:** Pod cũ giữ environment snapshot; Pod mới cần giải quyết key khi tạo container và có thể `CreateContainerConfigError`. Đây là breaking change của config contract.

### Bài D — Không có Pod rollout dù ConfigMap mới đã apply

Pipeline chỉ chạy `kubectl apply -f configmap.yaml` rồi báo release thành công.

**Câu hỏi:** Những điều gì chưa được chứng minh?

**Định hướng:** Pod env chưa đổi, app chưa reload, volume có thể còn chưa sync, readiness/SLO chưa kiểm thử. Cần release strategy và version observation.

### Bài E — Projected volume tổng hợp hai nguồn

Một projected volume có ConfigMap và Downward API. ConfigMap cập nhật, metadata Pod name thì không đổi.

**Câu hỏi:** Có thể coi mọi file trong projected volume có cùng cơ chế thay đổi không?

**Định hướng:** Không. Các source có semantics riêng; ConfigMap file có thể refresh, Pod name thường bất biến trong vòng đời Pod.

### Bài F — Một ứng dụng Java chỉ đọc file khi startup

Bạn thấy `cat /tmp/cm-projected/theme.txt` trả `green` nhưng API vẫn hiển thị giao diện `blue`.

**Câu hỏi:** Lỗi Kubernetes hay lỗi thiết kế reload?

**Định hướng:** Kubelet đã cập nhật file; ứng dụng có thể đã cache config. Cần reload đúng cách hoặc rolling restart.

### Bài G — Rollout nhiều Pod

Deployment có ba replicas. ConfigMap cập nhật rồi rolling restart.

**Câu hỏi:** Vì sao client có thể nhận kết quả khác nhau trong thời gian chuyển tiếp?

**Định hướng:** Một số Pod cũ còn dùng env v1, Pod mới đã dùng env v2. Cần tương thích ngược, readiness và rollout strategy.

### Bài H — Immutable ConfigMap

ConfigMap `app-settings-v1` có `immutable: true`. Pipeline cố sửa `data.THEME` bằng apply.

**Câu hỏi:** Cách sửa nào phù hợp?

**Định hướng:** Tạo `app-settings-v2`, chỉnh references trong Pod template, triển khai/kiểm tra và giữ version cũ cho rollback theo chính sách.

### Bài I — Config thay đổi liên tục

Một feature flag cần đổi theo mili-giây trên toàn cluster. Đội dự định dùng ConfigMap volume và polling mỗi 1 giây.

**Câu hỏi:** Điểm hạn chế?

**Định hướng:** Kubelet sync bất đồng bộ, không có broadcast đồng thời, không có transaction toàn cluster. Có thể cần feature-flag/config service chuyên dụng.

### Bài J — Chia sẻ ConfigMap giữa namespace

Pod ở namespace `prod` cố tham chiếu trực tiếp `dev/app-settings` qua `configMapKeyRef.name`.

**Câu hỏi:** Có hỗ trợ namespace trong field đó không?

**Định hướng:** Tham chiếu tiêu chuẩn ở cùng namespace, không có trường namespace chéo để giải quyết ConfigMap như vậy. Dùng quản lý cấu hình theo từng namespace hoặc controller phân phối phù hợp.

---

## 19. Checklist thay đổi ConfigMap trong hệ thống thật

### 19.1. Trước cập nhật

| Nội dung | Xác nhận |
| --- | --- |
| Nguồn | ConfigMap được quản lý bởi GitOps/Helm/Kustomize hay thủ công? |
| Bảo mật | Không có Secret/credential trong ConfigMap |
| Consumer | Những Pod/Deployment/StatefulSet/Job nào tham chiếu ConfigMap? |
| Cách đọc | `envFrom`, `env.valueFrom`, direct volume, projected volume hay `subPath`? |
| App behavior | Đọc một lần, poll, watch, API reload hay cần restart? |
| Contract | Key/format/path có backward-compatible với Pod cũ không? |
| Rollout | Có cần Pod template hash/version hoặc rolling restart? |
| Capacity | Nếu rollout mới, requests/quota/node đủ cho surge không? |
| Validation | Parse YAML, JSON, `.properties`, NGINX config, schema/range |
| Observability | App có báo loaded config revision, error rate, logs? |
| Rollback | Có giữ version cũ, revert PR và biết cách phục hồi không? |

### 19.2. Trong cập nhật

1. Kiểm tra `kubectl config current-context` và namespace.
2. Review ConfigMap diff và thay đổi app tương ứng.
3. Kiểm tra quyền, dry-run/admission nếu thích hợp.
4. Apply bằng pipeline hoặc công cụ quản lý chính thức.
5. Xem dữ liệu API `get configmap`.
6. Nếu dùng live file reload, chờ volume sync và kiểm tra **version thật trong application**.
7. Nếu dùng env/subPath/startup-only, trigger rolling rollout theo nguồn khai báo.
8. Quan sát Pod Ready, rollout, EndpointSlice nếu có Service, logs/metrics/SLO.
9. Giữ config cũ sẵn để rollback khi có bất thường.

### 19.3. Sau cập nhật

- Mọi Pod cần thiết đều chạy config revision mong muốn.
- Ứng dụng đã **áp dụng** version mới, không chỉ kubelet có file mới.
- Probe và request nghiệp vụ đạt yêu cầu.
- Không có biến môi trường/ConfigMap key cũ bị dùng vô tình.
- Không có cấu hình không hợp lệ hoặc Secret lộ qua logs.
- Git/manifests phản ánh phiên bản live theo quy trình.
- Có bản ghi change và tiêu chí rollback rõ ràng.

### 19.4. Khi rollback

- **Live volume:** revert ConfigMap có thể làm file quay về giá trị cũ sau độ trễ; ứng dụng vẫn cần reload.
- **Env/subPath:** revert ConfigMap đơn thuần không cập nhật container đang chạy; cần thay Pod.
- **Versioned ConfigMap:** đổi Pod template tham chiếu lại version cũ, rollout có kiểm soát.
- **Ứng dụng:** một thay đổi config có thể đã tạo side effect/data migration; không suy ra revert config là undo mọi tác động.

Rollback phải kiểm tra cả trạng thái config và nghiệp vụ.

---

## 20. Dọn dẹp bài thực hành

Trước khi xóa:

```bash
kubectl config current-context
kubectl -n cm-live-lab get deployment,pods,configmaps
kubectl -n cm-live-lab get persistentvolumeclaims
```

Nếu muốn giữ namespace:

```bash
kubectl -n cm-live-lab delete deployment cm-observer
kubectl -n cm-live-lab delete configmap app-settings
```

Nếu namespace **chỉ dành cho bài này** và chắc chắn không có workload hoặc dữ liệu khác:

```bash
kubectl delete namespace cm-live-lab
```

**Cảnh báo:** Xóa Namespace sẽ xóa các tài nguyên namespaced bên trong, kể cả loại không hiển thị qua `kubectl get all`. Không làm trên namespace dùng chung, staging hoặc production. ConfigMap/Pod bị xóa cũng không tự hoàn tác thay đổi đã được ứng dụng gửi đến hệ thống ngoài cluster.

---

## 21. Những nhầm lẫn thường gặp

**“ConfigMap cập nhật thì biến môi trường trong Pod đang chạy cũng cập nhật.”**  
Sai. Environment được thiết lập khi container khởi tạo; cần Pod/container mới theo quy trình thích hợp để dùng giá trị mới.

**“Projected volume luôn cập nhật tức thời.”**  
Sai. Kubelet phải nhận thay đổi và đồng bộ, có độ trễ; application còn phải đọc lại file.

**“Direct ConfigMap volume không live nhưng projected volume live.”**  
Sai. Cả hai có thể nhận refresh dữ liệu từ ConfigMap source theo cơ chế volume, trừ các ngoại lệ như subPath.

**“File có giá trị mới nghĩa là ứng dụng dùng giá trị mới.”**  
Sai. App có thể cache, giữ file descriptor hoặc không có reload.

**“Nếu dùng subPath thì cứ đợi vài phút là file sẽ đổi.”**  
Sai. SubPath mount không nhận ConfigMap update tự động trong Pod đang chạy.

**“`kubectl rollout restart` là thay ConfigMap.”**  
Sai. Nó thay Pod template để tạo Pod mới; ConfigMap phải được cập nhật trước đó bởi nguồn/công cụ tương ứng.

**“Một ConfigMap có `immutable: true` vẫn có thể chỉnh `data` bằng `kubectl edit`.”**  
Sai. Nội dung immutable không được cập nhật; phải tạo object mới và đổi tham chiếu.

**“Base64 trong `binaryData` là bảo mật.”**  
Sai. Đó là biểu diễn dữ liệu, không phải mã hóa bí mật.

**“ConfigMap mount hỗ trợ cập nhật đồng thời mọi Pod trong cluster.”**  
Sai. Kubelet ở các node đồng bộ bất đồng bộ; cần chiến lược nhất quán ở tầng release/ứng dụng.

**“Chỉ cần đổi ConfigMap trong Git, Deployment chắc chắn rollout.”**  
Sai nếu Pod template không đổi và công cụ triển khai không sinh hash/version annotation hoặc thay tên tham chiếu.

**“Dùng ConfigMap cho mật khẩu là ổn vì Pod đọc file thay vì env.”**  
Sai. Dạng file không thay đổi bản chất dữ liệu; hãy dùng Secret/secret management phù hợp.

**“Đổi ConfigMap sẽ restart container có liveness probe.”**  
Sai. Liveness kiểm tra health theo endpoint, không tự quan sát ConfigMap update. Nếu app reload bị lỗi, probe có thể phản ứng theo thiết kế, nhưng đó không phải cơ chế rollout config đáng tin.

---

## 22. Câu hỏi tự đánh giá

**1.** Khi thay `ConfigMap.data.THEME` từ `blue` sang `green`, một container đã khởi tạo `APP_THEME` bằng `configMapKeyRef` có thay biến đó không?

**Gợi ý:** Không tự động. Environment của container đang chạy là snapshot ở thời điểm khởi tạo; cần Pod replacement nếu muốn nhận giá trị mới có đảm bảo.

**2.** `envFrom` khác `env.valueFrom` thế nào?

**Gợi ý:** `envFrom` nhập nhiều key có thể kèm prefix, còn `env.valueFrom` ánh xạ một key vào một tên biến cụ thể. Cả hai đều không live-update biến môi trường.

**3.** Vì sao file trong ConfigMap volume có thể đổi nhưng Java service vẫn phục vụ cấu hình cũ?

**Gợi ý:** Java có thể đọc file một lần và cache object trong memory; cần reload hoặc restart.

**4.** Direct `configMap` volume và `projected` volume có source ConfigMap khác nhau ở điểm nào?

**Gợi ý:** Direct volume lấy dữ liệu từ một ConfigMap source; projected có thể tổ hợp nhiều nguồn và đường dẫn. Cả hai đều có thể nhận refresh từ kubelet đối với ConfigMap data.

**5.** `subPath` có tự nhận file mới sau ConfigMap update không?

**Gợi ý:** Không. SubPath mount thường giữ phiên bản tại thời điểm mount của Pod hiện tại.

**6.** Tại sao `kubectl get configmap` trả `green` chưa chứng minh ứng dụng dùng `green`?

**Gợi ý:** Chưa biết kubelet sync volume chưa, app đã reread chưa, env cũ hay subPath còn không.

**7.** Vì sao `kubectl apply -f configmap.yaml` không tạo Deployment revision mới?

**Gợi ý:** Deployment controller theo dõi Pod template; đổi dữ liệu object khác không tự làm template đổi.

**8.** Dùng Kustomize `configMapGenerator` có lợi gì?

**Gợi ý:** Có thể sinh tên ConfigMap theo hash và cập nhật tham chiếu trong manifest render phù hợp, khiến Pod template đổi và rollout.

**9.** Một Pod mount ConfigMap volume qua `subPath`, muốn nhận giá trị mới nên làm gì?

**Gợi ý:** Chọn rolling restart/Pod replacement, hoặc thay thiết kế mount để dùng full volume và reload file.

**10.** Vì sao không được dùng ConfigMap để lưu DB password?

**Gợi ý:** ConfigMap dành cho dữ liệu không nhạy cảm; quyền đọc object có thể làm lộ giá trị. Base64 không mã hóa bảo mật.

**11.** Nếu ConfigMap key bắt buộc bị xóa, Pod mới có thể lỗi gì?

**Gợi ý:** Có thể `CreateContainerConfigError` hoặc lỗi setup volume; Pod cũ với env snapshot vẫn có thể tiếp tục chạy.

**12.** Nếu một projected volume chứa ConfigMap và Downward API, mọi file có luôn cập nhật cùng nhịp không?

**Gợi ý:** Không. Từng source có semantics và vòng đời riêng; không có transaction đồng bộ liên nguồn toàn cluster.

**13.** `immutable: true` tác động thế nào tới kế hoạch update?

**Gợi ý:** Không cập nhật `data`/`binaryData` của object đó; tạo ConfigMap version mới và đổi Pod references.

**14.** Cách nào kiểm chứng một ứng dụng thực sự đã dùng config revision mới?

**Gợi ý:** Endpoint/metric loaded revision, log reload success, request behavior và readiness; không chỉ Pod annotation hay API data.

**15.** Nếu app watch inode của file cũ và không nhận sự kiện sau kubelet sync, cần xem điều gì?

**Gợi ý:** Atomic writer/symlink swap; watch thư mục, reopen path, xử lý move/delete và bổ sung polling fallback.

**16.** Tại sao việc update từng Pod theo rolling restart có thể tạo mixed config versions?

**Gợi ý:** Pod cũ còn chạy với environment/config v1, Pod mới đã nạp v2. Cần backward compatibility khi chuyển giai đoạn.

**17.** Khi file mount trực tiếp đổi sau một phút, có được gọi là lỗi Kubernetes vì không đổi ngay sau apply không?

**Gợi ý:** Không. Cơ chế cập nhật volume là eventual; độ trễ phụ thuộc kubelet sync và cache propagation.

**18.** Nếu ConfigMap chứa một file JSON bị lỗi cú pháp, API server có nhất thiết từ chối không?

**Gợi ý:** ConfigMap data có thể hợp lệ như chuỗi trong khi nội dung JSON bên trong không hợp lệ. Cần validation ở CI/application và xử lý reload failure.

**19.** Vì sao không nên dùng `chmod 777` hoặc thêm quyền API rộng để chữa lỗi cập nhật file config?

**Gợi ý:** File volume do kubelet quản lý, thường read-only; quyền quá rộng không giải quyết semantics reload/subPath và tăng rủi ro.

**20.** Nếu cần feature flag cập nhật đồng bộ gần thời gian thực trên hàng nghìn Pod, ConfigMap volume có phải luôn lựa chọn phù hợp?

**Gợi ý:** Không. ConfigMap sync bất đồng bộ; cân nhắc hệ thống config/feature-flag chuyên dụng có consistency và delivery contract rõ ràng.

---

## 23. Bảng ghi nhớ và quy trình đề xuất

| Nhu cầu | Cách tiêu thụ | Khi ConfigMap đổi | Cách đưa giá trị mới vào ứng dụng |
| --- | --- | --- | --- |
| Biến môi trường startup | `env.valueFrom` | Container cũ giữ giá trị cũ | Tạo Pod mới / rolling restart |
| Nhiều biến môi trường | `envFrom` | Container cũ giữ các biến cũ | Tạo Pod mới / rolling restart |
| File cấu hình đơn giản | `configMap` volume | Kubelet có thể cập nhật sau độ trễ | App reopen/reload hoặc rolling restart |
| File tổng hợp nhiều nguồn | `projected` volume | Source ConfigMap có thể cập nhật sau độ trễ | App reopen/reload hoặc rolling restart |
| Mount một file bằng `subPath` | Volume + `subPath` | **Không cập nhật tự động trong Pod cũ** | Tạo Pod mới |
| ConfigMap bất biến | `immutable: true` | Không cho đổi dữ liệu object | Tạo ConfigMap mới, đổi references |
| Release theo nội dung config | Kustomize generator hoặc checksum | Pod template/version được đổi có chủ đích | Rolling rollout, kiểm chứng Pod |
| Tương thích ứng dụng phức tạp | Versioned config + rollout có chặng | Có thể tồn tại v1/v2 song song | Validate, readiness, SLO và rollback |
| Điều khiển theo thời gian thực | Config service chuyên dụng nếu cần | Có delivery semantics riêng | Thiết kế watch/version/consistency |
| Cấu hình nhạy cảm | Secret/secret store | Theo cơ chế được phép và chọn cách mount | RBAC/rotation/reload có kiểm soát |

**Quy trình vận hành nên nhớ:**

```text
1. Xác định đúng cluster/namespace và nguồn ConfigMap
2. Xác định ứng dụng đọc qua env, volume, projected hay subPath
3. Review thay đổi, kiểm tra backward compatibility và schema
4. Apply ConfigMap theo GitOps/CI-CD và xác minh API
5. Nếu live file: chờ kubelet sync và xác minh app reload
6. Nếu env/subPath/startup-only: đổi Pod template và rolling restart
7. Kiểm tra config version trên từng Pod, rollout, readiness và SLO
8. Ghi nhận kết quả, giữ khả năng rollback và dọn phiên bản cũ có kiểm soát
```

**Kết luận:** ConfigMap tách cấu hình khỏi image, nhưng **Kubernetes API, kubelet volume và bộ nhớ ứng dụng** là ba lớp khác nhau. Biến môi trường từ ConfigMap được thiết lập lúc container khởi tạo và không thay trực tiếp trong process đang chạy. Volume `configMap` và `projected` có source ConfigMap có thể làm mới file theo cơ chế **eventual consistency**, nhưng ứng dụng phải đọc lại hoặc reload. Mount qua `subPath` là ngoại lệ **không nhận update tự động**. Vì thế, lựa chọn đúng giữa **live reload** và **rolling Pod replacement**, cộng với versioning, monitoring, RBAC và rollback, mới tạo ra một quy trình cập nhật cấu hình đáng tin cậy cho workload Kubernetes.

### Tài liệu tham khảo

- [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — Đối tượng ConfigMap, immutable và cập nhật volume.
- [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — Dùng ConfigMap qua env và volume.
- [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — Tổng hợp ConfigMap, Secret, Downward API và token vào một volume.
- [Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Volume, mount và `subPath`.
- [Define Environment Variables for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/) — Cấu hình environment cho Pod.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod template, rolling update và restart.
- [Managing Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Phân biệt dữ liệu bí mật với ConfigMap.
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — Generator, hash suffix và references.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Giới hạn quyền đọc/sửa cấu hình.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Restart và quan sát rollout.
