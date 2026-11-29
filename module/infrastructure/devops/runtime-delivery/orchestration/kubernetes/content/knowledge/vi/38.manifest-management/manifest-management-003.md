# Sử dụng Kustomize với base, overlay và các phép biến đổi

> **Chương:** Quản lý manifest
>
> **Phạm vi module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Vì sao cần Kustomize?

Giả sử một ứng dụng có Deployment và Service được triển khai ở ba môi trường `dev`, `staging` và `prod`. Phần lớn cấu hình giống nhau: container port, readiness probe, selector, Service port và cách lấy ConfigMap. Nhưng môi trường khác nhau về namespace, số replica, image, tài nguyên và biến môi trường. Nếu sao chép toàn bộ YAML thành ba bản riêng rồi sửa tay, một bản vá bảo mật hay thay đổi readiness dễ bị bỏ sót ở một môi trường.

**Kustomize** cho phép giữ một cấu hình dùng chung (**base**) và mô tả phần khác biệt bằng các **overlay**. Kustomize đọc cây manifest, áp dụng các phép biến đổi và sinh manifest Kubernetes cuối cùng. Công cụ không tự chạy Pod, không duy trì reconciliation loop và không tự tạo tài nguyên chỉ vì bạn chạy lệnh `build`.

Sau bài này, người học có thể:

1. Tổ chức base và overlay thành một cây thư mục rõ nguồn sự thật, không lặp toàn bộ Deployment/Service.
2. Dùng `kustomization.yaml`, `resources`, `namePrefix`, `namespace`, `labels`, `images` và `replicas`.
3. Phân biệt patch kiểu Strategic Merge với JSON Patch (RFC 6902), chọn đúng cách cho từng thay đổi.
4. Tạo ConfigMap bằng `configMapGenerator`, hiểu hash tên và cách tham chiếu được Kustomize cập nhật.
5. Render, kiểm tra diff, dry-run và apply bằng `kubectl kustomize`, `kubectl diff -k` và `kubectl apply -k`.
6. Nhận ra lỗi phổ biến về selector, namespace, patch target, tên đối tượng và sự khác nhau giữa công cụ build và trạng thái live cluster.

**Lưu ý phạm vi:** Các manifest dưới đây là lab tự chứa cho Kubernetes; chỉ áp dụng lên cluster sandbox có quyền thao tác. Người học dùng Bash/WSL cho lệnh minh họa. Các phiên bản `kubectl` có thể nhúng bản Kustomize khác với binary `kustomize` độc lập; khi áp dụng vào pipeline thật, cần cố định và kiểm thử phiên bản công cụ.

## 2. Mô hình tư duy: base → overlay → kết quả

```mermaid
flowchart LR
    B["base: Deployment, Service, ConfigMap generator"] --> D["overlay dev"]
    B --> P["overlay prod"]
    D --> TD["Kustomize build: YAML dev"]
    P --> TP["Kustomize build: YAML prod"]
    TD --> KD["kubectl apply -k: cluster"]
    TP --> KP["kubectl apply -k: cluster"]
```

| Khái niệm | Vai trò | Câu hỏi để tự kiểm tra |
|---|---|---|
| `base` | Bộ manifest dùng chung có thể tái sử dụng | Có chứa phần thật sự giống nhau giữa các môi trường? |
| `overlay` | Một `kustomization.yaml` tham chiếu base và thêm phép biến đổi/patch | Phần khác biệt có tối thiểu và minh bạch không? |
| `resources` | Liệt kê file hoặc thư mục chứa tài nguyên/Kustomization con | Đường dẫn có tương đối đúng vị trí kustomization hiện tại? |
| Transformer | Thay đổi tên, nhãn, namespace, image, replica và những trường phù hợp | Có gây thay đổi selector/tên tham chiếu ngoài ý muốn? |
| Patch | Sửa trường được lựa chọn của resource | Target đã chọn đúng Kind/name và patch có khớp cấu trúc? |
| Generator | Sinh ConfigMap/Secret từ literal hoặc file | Tên có hash thay đổi khi nội dung thay đổi? |
| Render/build | Kết quả YAML đã qua biến đổi nhưng chưa gửi đến cluster | Có kiểm tra được độc lập với cluster live? |
| Apply | Gửi desired state tới API server để các controller reconcile | Có cần namespace, quyền, admission và capacity trước không? |

**Ví dụ:** Base định nghĩa Deployment `web`, 2 replicas và một Service `web`. Overlay `dev` đặt tên `dev-web`, chạy 1 replica; `prod` đặt tên `prod-web`, chạy 3 replicas và tăng requests. Một lần sửa readiness probe ở base sẽ đi vào cả hai output khi render lại, nhưng overlay vẫn có quyền ghi đè các trường riêng.

Không nhất thiết base phải được apply trực tiếp. Trong thực tế, base thường chỉ là phần để tái sử dụng và overlay mới là đơn vị deploy.

## 3. Dựng lab với một base và hai overlay

### 3.1. Cây thư mục

Tạo cây thư mục sau trong workspace thực hành riêng:

```text
kustomize-lab/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        ├── kustomization.yaml
        └── patch-resources.yaml
```

Tất cả lệnh render bên dưới giả định terminal đứng ở thư mục `kustomize-lab`. Đường dẫn `../../base` trong overlay được tính **từ thư mục overlay**, không phải từ terminal hiện tại.

### 3.2. Base: Deployment

File `base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app.kubernetes.io/name: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
          envFrom:
            - configMapRef:
                name: app-settings
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

Giải thích:

- `selector.matchLabels.app: web` phải khớp nhãn `app: web` trong Pod template. Đây là selector xác định Pod thuộc Deployment; khi Deployment đã tạo, selector là trường bất biến trong phần lớn thao tác cập nhật.
- Container dùng `nginx:alpine` để base không quyết định tag của mọi môi trường. **Overlay phải chọn tag cố định**, và production nên pin image bằng digest sau khi được kiểm thử; tag trôi như `alpine` không đủ mạnh cho triển khai có thể tái lập.
- `envFrom.configMapRef.name: app-settings` tham chiếu ConfigMap sẽ do generator tạo; tên thực tế có thể mang prefix và hash sau khi render. Kustomize nhận biết các tham chiếu Kubernetes chuẩn như `configMapRef` và cập nhật phù hợp.
- Base có requests/limits nhỏ để lab chạy được trên cluster thử nghiệm. Quy mô sản xuất cần lấy từ số đo CPU/RAM và SLO.

### 3.3. Base: Service

File `base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Service chọn Pod có `app: web` và chuyển tiếp tới port container mang tên `http`. Cả Deployment và Service đều có tên `web` vì chúng khác `kind`; khi render, `namePrefix` đổi cả hai tên resource, nhưng selector `app: web` vẫn hoạt động.

### 3.4. Base: Kustomization và ConfigMap generator

File `base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - deployment.yaml
  - service.yaml

configMapGenerator:
  - name: app-settings
    literals:
      - APP_MODE=base
      - LOG_LEVEL=info
```

`kustomization.yaml` là file cấu hình **của Kustomize**, không phải một tài nguyên cần đưa thẳng vào Kubernetes API. `resources` cho biết Kustomize phải đọc các tài nguyên nào; `configMapGenerator` sinh thêm một ConfigMap có dữ liệu `APP_MODE` và `LOG_LEVEL`. Mặc định tên ConfigMap được thêm hậu tố hash nội dung, giúp rollout khi cấu hình thay đổi và tham chiếu được cập nhật.

Render thử base (không cần truy cập cluster):

```bash
kubectl kustomize ./base
```

Trong output, tìm Deployment, Service và ConfigMap được sinh. Tên ConfigMap có dạng `app-settings-<hash>`; Deployment sẽ tham chiếu đúng tên đã biến đổi. Hash cụ thể **không cố định** giữa mọi nội dung và phiên bản công cụ, nên không viết tay vào `envFrom`.

**Chú ý:** Với NGINX mẫu, `APP_MODE` và `LOG_LEVEL` là biến môi trường để minh họa cấu hình, chưa thay đổi trực tiếp nội dung trang HTML. Có thể kiểm tra giá trị qua `printenv` sau khi deploy; ứng dụng thực cần mã đọc và sử dụng biến tương ứng.

## 4. Overlay dev: biến đổi tên, namespace, image và cấu hình

File `overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - ../../base

namePrefix: dev-
namespace: demo-dev

labels:
  - pairs:
      app.kubernetes.io/part-of: kustomize-lab
      environment: dev
    includeSelectors: false
    includeTemplates: true

replicas:
  - name: web
    count: 1

images:
  - name: nginx
    newTag: 1.28-alpine

configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=dev
      - LOG_LEVEL=debug

patches:
  - target:
      group: apps
      version: v1
      kind: Deployment
      name: web
    patch: |-
      - op: replace
        path: /spec/template/spec/containers/0/resources/requests/cpu
        value: 50m
```

Các phép biến đổi và kết quả dự kiến:

| Cấu hình | Base | Sau overlay dev |
|---|---|---|
| `resources` | Deployment + Service + ConfigMap generator | Kế thừa toàn bộ cấu hình base |
| `namePrefix` | `web`, `app-settings-<hash>` | `dev-web`, `dev-app-settings-<hash>` |
| `namespace` | Không đặt namespace cố định | Các resource namespaced thuộc `demo-dev` |
| `labels` | Có nhãn `app: web` để chọn Pod | Thêm `environment: dev` và `app.kubernetes.io/part-of` |
| `replicas` | 2 | 1 |
| `images` | `nginx:alpine` | `nginx:1.28-alpine` |
| `configMapGenerator` | `APP_MODE=base`, `LOG_LEVEL=info` | `APP_MODE=dev`, `LOG_LEVEL=debug` |
| `patches` | CPU request 25m | CPU request 50m |

Đặc biệt:

- `behavior: merge` bảo Kustomize hợp nhất mục `app-settings` của overlay với generator có cùng tên từ base. Nếu bỏ `behavior` mà khai báo hai generator cùng ID, build có thể lỗi trùng tài nguyên. `behavior: replace` thay toàn bộ nội dung nguồn; với `merge`, các key không được sửa vẫn giữ nguyên.
- `labels.includeSelectors: false` tránh thêm nhãn môi trường vào selector của Service/Deployment. `includeTemplates: true` thêm nhãn môi trường vào Pod template để có thể truy vấn Pod theo môi trường. Đây là lựa chọn có chủ đích vì selector Deployment đang tồn tại thường không thể đổi tùy tiện.
- `replicas.name: web` và patch target `name: web` dùng **tên nguồn** trong base. Kustomize xử lý danh tính tài nguyên qua các phép đổi tên để áp dụng patch; kiểm tra kết quả render là bước xác thực bắt buộc.
- JSON Patch `op: replace` chỉ hoạt động nếu đường dẫn JSON đã tồn tại. Ở base, `resources.requests.cpu` của container đầu tiên đã tồn tại nên patch hợp lệ. Với danh sách container có thể thay đổi thứ tự, cách chọn phần tử theo index `0` cần được xem xét kỹ.

Render:

```bash
kubectl kustomize ./overlays/dev
```

Tự kiểm tra output: Deployment tên `dev-web` thuộc namespace `demo-dev`, có `replicas: 1`, image `nginx:1.28-alpine`, CPU request `50m`, Service tên `dev-web`, ConfigMap sinh ra có `APP_MODE=dev`. `envFrom.configMapRef.name` của Deployment phải trỏ đến **tên ConfigMap đã qua prefix và hash**, không còn là chuỗi gốc `app-settings`.

## 5. Overlay prod: Strategic Merge và cấu hình tài nguyên

Production có nhiều replica và cần ngân sách CPU/RAM lớn hơn. Phần tử khác biệt được giữ trong overlay; không sao chép toàn bộ manifest của base.

File `overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - ../../base

namePrefix: prod-
namespace: demo-prod

labels:
  - pairs:
      app.kubernetes.io/part-of: kustomize-lab
      environment: prod
    includeSelectors: false
    includeTemplates: true

replicas:
  - name: web
    count: 3

images:
  - name: nginx
    newTag: 1.28-alpine

configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=prod
      - LOG_LEVEL=warn

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: web
```

File `overlays/prod/patch-resources.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: web
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

Đây là patch **Strategic Merge**: Kustomize có thể ghép trường từ patch vào Deployment, không thay cả manifest. Với kiểu Kubernetes đã biết, danh sách container được merge theo `name`, vì thế chỉ container `web` nhận phần thay đổi. Không mặc định mọi danh sách đều được merge theo `name`: quy tắc merge phụ thuộc vào schema của từng trường; riêng custom resource có thể không có cùng merge semantics.

Sau khi render:

```bash
kubectl kustomize ./overlays/prod
```

Kỳ vọng Deployment `prod-web` ở `demo-prod` có `3` replicas, `maxUnavailable: 0`, container `web` dùng `nginx:1.28-alpine`, request `100m CPU/64Mi RAM` và limit `500m CPU/256Mi RAM`. ConfigMap mới có `APP_MODE=prod`, `LOG_LEVEL=warn`; Service `prod-web` vẫn chọn đúng Pod.

**Phân biệt hai cách patch:**

| Tiêu chí | Strategic Merge (prod) | JSON Patch RFC 6902 (dev) |
|---|---|---|
| Cú pháp | YAML fragment giống cấu trúc tài nguyên Kubernetes | Danh sách thao tác `op` với `path` và `value` |
| Ví dụ | Sửa `spec.template.spec.containers` theo `name` | `replace` tại `/spec/template/spec/containers/0/resources/requests/cpu` |
| Ưu điểm | Dễ đọc cho thay đổi nhiều trường trong Pod template | Chính xác với `add`/`replace`/`remove` hoặc trường nested cụ thể |
| Rủi ro | Merge list khác nhau tùy schema; patch CRD có thể khó đoán | Path/index sai sẽ lỗi hoặc sửa nhầm phần tử |
| Khi dùng | Patch tài nguyên Kubernetes phổ biến theo cấu trúc | Thao tác nhỏ, cần xóa/truy cập vị trí JSON cụ thể |

Kustomize hiện dùng trường hợp nhất `patches`; các khóa cũ như `patchesStrategicMerge` và `patchesJson6902` đã bị khuyến nghị chuyển sang `patches` ở các bản mới. Với môi trường CI, cần kiểm chứng cú pháp được hỗ trợ trong bản Kustomize đã cố định.

### 5.1. Tại sao overlay không nên sửa selector?

Selector `spec.selector.matchLabels` của Deployment là thành phần quyết định Pod nào thuộc controller. Nếu thêm `environment: prod` vào selector mà không thay đồng bộ Pod template, controller không thể chọn Pod đúng; nếu Deployment đã tồn tại, việc sửa selector có thể bị API server từ chối vì bất biến.

Lab dùng:

```yaml
labels:
  - pairs:
      environment: prod
    includeSelectors: false
    includeTemplates: true
```

Kết quả mong muốn:

```text
Deployment selector: app=web
Pod template labels: app=web, environment=prod
Service selector:    app=web
```

Vì overlay dev và prod nằm ở namespace khác nhau, mỗi Service chỉ nhìn thấy Pod trong cùng namespace. Trong hệ thống lớn, nếu namespace chứa nhiều workload cùng dùng `app: web` thì Service có thể chọn quá rộng; cần thiết kế label/selector duy nhất và bền vững ngay từ base. Khi cần thay selector của Deployment đang tồn tại, phải có kế hoạch chuyển đổi tài nguyên thay vì sửa nóng.

## 6. Hiểu rõ thứ tự biến đổi, generator và tham chiếu

### 6.1. Kustomize không chỉ nối các file YAML

Các file YAML trong `resources` được nạp thành tập tài nguyên. Kustomize nhận diện tài nguyên theo thông tin như `apiVersion`, `kind`, `metadata.name` và namespace; sau đó chạy các generator và transformer phù hợp rồi xuất YAML cuối. Overlay có thể chồng lên base nhiều tầng, nhưng càng nhiều tầng càng khó tìm nguồn của một trường bị thay đổi.

Hãy coi **manifest sau khi render** là kết quả dùng để review/deploy, không phải bất kỳ file nguồn đơn lẻ nào. Đừng dựa vào suy đoán về thứ tự nội bộ của nhiều transformer khác nhau nếu kết quả phụ thuộc thứ tự đó: xây dựng overlay rõ ràng, tránh cho nhiều patch sửa cùng một trường và kiểm tra đầu ra trong CI.

Ví dụ luồng trong lab:

```text
base/deployment.yaml                 image: nginx:alpine
base/kustomization.yaml              app-settings (APP_MODE=base)
        |
        v
overlays/prod/kustomization.yaml     namePrefix, namespace, images, replicas,
                                     labels, configMapGenerator merge
overlays/prod/patch-resources.yaml   resources, rollout strategy
        |
        v
kubectl kustomize overlays/prod
  - Deployment: prod-web, namespace demo-prod, replicas 3
  - Service: prod-web, selector app=web
  - ConfigMap: prod-app-settings-<hash>, APP_MODE=prod
  - envFrom.configMapRef.name: prod-app-settings-<hash>
```

### 6.2. Hash tên ConfigMap và tác động tới rollout

Mặc định `configMapGenerator` thêm suffix từ nội dung. Giả sử tên ban đầu là `app-settings`:

| Thời điểm | Ví dụ tên output | Kết quả |
|---|---|---|
| Overlay prod có `LOG_LEVEL=warn` | `prod-app-settings-abc123...` | Pod template tham chiếu ConfigMap hash A |
| Đổi `LOG_LEVEL=error` và build lại | `prod-app-settings-def456...` | Pod template tham chiếu ConfigMap hash B |
| Apply bản mới | Deployment Pod template thay đổi | Deployment controller thực hiện rollout theo chiến lược của Deployment |

Các suffix trong bảng chỉ **minh họa**, không phải giá trị hash có thể dự đoán. Do configMapRef nằm trong `spec.template`, thay đổi tên tham chiếu làm đổi Pod template và có thể khởi chạy Pod mới. Nếu application chỉ đọc biến môi trường khi khởi động, cách này rất hữu ích.

Tuy nhiên:

- `kubectl apply -k` **không tự thu gom** mọi ConfigMap hash cũ. Sau nhiều lần apply có thể còn các ConfigMap không được Pod nào tham chiếu. Chỉ xóa khi đã kiểm tra không có workload cũ, rollback hoặc job nào cần chúng.
- Nếu đặt `generatorOptions.disableNameSuffixHash: true`, tên ConfigMap trở thành cố định. Khi nội dung thay đổi, Deployment Pod template có thể **không thay đổi**; các Pod hiện hữu dùng biến môi trường không tự nhận giá trị mới. Chỉ dùng khi có cơ chế restart/reload riêng và hiểu rõ hậu quả.
- Với mount qua file, hành vi cập nhật nội dung phụ thuộc cách mount. File ConfigMap mount bằng `subPath` **không** nhận cập nhật nội dung theo cách cập nhật volume thông thường; ứng dụng cần restart hoặc chiến lược khác.
- Kubernetes Secret có thể được tạo bằng `secretGenerator`, nhưng “Secret” trong Kubernetes không đồng nghĩa với việc giá trị đã được mã hóa khi lưu vào Git. Không đưa mật khẩu/token thật vào `literals` trong kho mã nguồn; sử dụng secret manager, encrypted secret workflow hoặc external secret controller phù hợp.

Ví dụ minh họa cú pháp generator từ file (không thuộc lab, vì cần file `app.env`):

```yaml
configMapGenerator:
  - name: app-settings
    envs:
      - app.env
```

File `app.env` có thể chứa `APP_MODE=dev` và `LOG_LEVEL=debug`. Kustomize đọc file **khi build**; nếu đường dẫn sai hoặc file không có trong workspace CI, build lỗi. Khi muốn thay đổi một số key của generator từ base trong overlay, dùng `behavior: merge` như lab; với nguồn từ file, kiểm tra chính xác key và sự trùng lặp sau merge.

### 6.3. Name transformations và tham chiếu tài nguyên

`namePrefix`, `nameSuffix` và `namespace` có thể ảnh hưởng nhiều resource, không chỉ Deployment. Kustomize thường xử lý các tham chiếu chuẩn của Kubernetes như:

- `Deployment.spec.template.spec.containers[*].envFrom.configMapRef.name` và `secretKeyRef.name`.
- Volume mount tham chiếu ConfigMap/Secret chuẩn trong Pod spec.
- Tham chiếu Service từ những trường chuẩn mà transformer nhận diện.

**Không giả định Kustomize tự đổi mọi chuỗi văn bản chứa tên resource.** Ví dụ một địa chỉ `http://web:80` nằm trong `ConfigMap.data` hoặc một trường custom CRD có thể không được sửa theo `namePrefix`. Khi đó cần cấu hình transformer/replacement có hiểu biết về trường đích, hoặc tự giữ cấu hình theo namespace/env. Cần review output và kiểm thử ứng dụng.

### 6.4. Khi nào dùng `replacements`?

`replacements` hỗ trợ lấy một trường từ resource nguồn để chèn vào một hoặc nhiều trường đích. Nó hữu ích khi cần sao chép **tên Service sau khi thêm prefix** vào một field cấu hình, thay vì hardcode `prod-web`. Ví dụ về ý tưởng:

```text
Nguồn:  Service web -> metadata.name
Đích:   Deployment web -> một field chứa tên Service
Output: source.name sau biến đổi được chép sang field đích
```

Để dùng `replacements` thực tế, trường đích phải tồn tại hoặc được tạo bằng tùy chọn phù hợp, và selector phải trỏ đúng resource. Kiểm tra path cụ thể với schema của tài nguyên. Với trường chuẩn đã có transformer tham chiếu tích hợp như `configMapRef` của lab, **không cần** viết replacement thủ công.

### 6.5. Các transformer thường gặp khác

| Cơ chế | Dùng cho | Cẩn trọng |
|---|---|---|
| `nameSuffix` | Đánh dấu release/biến thể ở tên resource | Tên tham chiếu và DNS có thể đổi |
| `commonAnnotations` / `annotations` | Gắn metadata như owner/team/commit | Không đặt dữ liệu nhạy cảm vào annotation |
| `labels` | Gắn nhãn thống nhất | `includeSelectors` có thể ảnh hưởng selector bất biến |
| `images` | Đổi tên/tag/digest image mà không sửa Deployment | Cần tính tái lập và kiểm soát provenance image |
| `replicas` | Thay số replica theo tên controller | HPA có thể tiếp tục điều chỉnh số replica sau apply |
| `patches` | Thay đổi trường theo Kind/name/label selector | Target và patch order có thể gây xung đột |
| `components` | Gom một tính năng dùng lại bởi nhiều overlay | Cần bản Kustomize hỗ trợ và quản lý phụ thuộc |

Không đưa một cấu hình Kubernetes có quá nhiều phép biến đổi vào một overlay nếu mục đích của thay đổi không thể xác định từ review. Khi thấy nhiều patch đè cùng một trường, cân nhắc đơn giản hóa cấu trúc base/overlay.

## 7. Quy trình render, kiểm tra và apply an toàn

Kustomize được tích hợp vào `kubectl` qua các lệnh có tham số `-k` và `kubectl kustomize`. Có thể dùng binary `kustomize build` độc lập nếu đã cài. Hai cách có thể cho kết quả khác nhau khi phiên bản engine khác nhau; nên dùng **một phiên bản được chuẩn hóa** cho local, CI và GitOps.

### 7.1. Bước đầu luôn là render, không cần cluster

Chạy từ thư mục `kustomize-lab`:

```bash
kubectl version --client
kubectl kustomize ./base
kubectl kustomize ./overlays/dev
kubectl kustomize ./overlays/prod
```

Có thể lưu kết quả build vào file tạm **trong thư mục thử nghiệm** để review:

```bash
kubectl kustomize ./overlays/dev > dev-rendered.yaml
kubectl kustomize ./overlays/prod > prod-rendered.yaml
```

Những file render này chỉ để quan sát hoặc chuyển cho bước validation; tránh commit chúng như nguồn sự thật thứ hai nếu pipeline đã lấy overlay làm nguồn deploy. Đừng chỉnh tay file render rồi cho rằng Kustomize sẽ giữ thay đổi đó trong lần build kế tiếp.

Kiểm tra bằng mắt hoặc công cụ YAML/schema:

- Tổng resource có đúng ba đối tượng mỗi môi trường: Deployment, Service và ConfigMap được sinh?
- Mỗi đối tượng namespaced đều có `metadata.namespace` phù hợp chưa?
- Service `metadata.name` và `spec.selector` có khớp Pod `metadata.labels` không?
- `Deployment.spec.selector.matchLabels` có nằm trong `Pod template labels` không?
- `envFrom.configMapRef.name` đã trỏ đúng ConfigMap có prefix/hash chưa?
- `replicas`, image tag, resources, readiness/liveness và rollout strategy có đúng overlay không?
- Không có Secret plaintext, image tag trôi hoặc annotation chứa thông tin nhạy cảm trong output?

Sơ đồ kiểm tra:

```mermaid
flowchart TD
    A["Thay đổi base/overlay"] --> B["kubectl kustomize"]
    B --> C{"Render có lỗi?"}
    C -->|Có| D["Sửa path, patch, target, generator"]
    D --> B
    C -->|Không| E["Review YAML + schema/policy validation"]
    E --> F{"Đạt?"}
    F -->|Không| D
    F -->|Có| G["Kiểm tra context, namespace, RBAC, capacity"]
    G --> H["Server-side dry-run và diff"]
    H --> I["Apply -k ở sandbox"]
    I --> J["Rollout + EndpointSlice + HTTP test"]
```

### 7.2. Chuẩn bị namespace riêng cho lab

Các overlay `namespace: demo-dev` và `namespace: demo-prod` **chỉ gán namespace lên resource**, không tự tạo `Namespace`. Khi thực hành trên cluster sandbox đã xác nhận context:

```bash
kubectl config current-context
kubectl get nodes -o wide

# Chỉ chạy nếu được phép tạo hai namespace lab này.
kubectl create namespace demo-dev --dry-run=client -o yaml | kubectl apply -f -
kubectl create namespace demo-prod --dry-run=client -o yaml | kubectl apply -f -
```

Lệnh tạo namespace ở trên có thể chạy lại: `--dry-run=client -o yaml` sinh Namespace manifest và `apply -f -` gửi desired state đến API. Tuy nhiên, nếu tên `demo-dev` hoặc `demo-prod` **đã được người khác sử dụng**, không dùng lab này để ghi vào namespace đó. Hãy chọn namespace được cấp riêng rồi cập nhật `namespace` trong overlay tương ứng trước khi apply.

### 7.3. Validation với API, diff và apply

Sau khi namespace tồn tại, kiểm tra server-side dry-run:

```bash
kubectl apply -k ./overlays/dev --dry-run=server
kubectl apply -k ./overlays/prod --dry-run=server
```

`--dry-run=server` cho API server kiểm tra yêu cầu tạo/sửa ở mức có thể, bao gồm nhiều điều kiện schema/admission/RBAC; nó không bảo đảm Pod sẽ schedule thành công, kéo được image hay đáp ứng được SLO. Nếu chưa có quyền hoặc namespace chưa tồn tại, dry-run có thể từ chối dù render hợp lệ.

Xem diff với trạng thái cluster:

```bash
kubectl diff -k ./overlays/dev
kubectl diff -k ./overlays/prod
```

`kubectl diff` thường trả exit code `0` khi không có khác biệt, `1` khi có khác biệt và lớn hơn `1` khi gặp lỗi. Đừng diễn giải exit code `1` là lỗi kiểm thử nếu chỉ là diff hợp lệ; trong CI cần xử lý rõ các trường hợp này.

Khi review xong và cluster đúng phạm vi sandbox:

```bash
kubectl apply -k ./overlays/dev
kubectl apply -k ./overlays/prod

kubectl -n demo-dev rollout status deployment/dev-web --timeout=180s
kubectl -n demo-prod rollout status deployment/prod-web --timeout=180s
```

Kustomize chỉ tạo manifest; việc Pod trở thành Ready vẫn phụ thuộc controller, scheduler, node capacity, image registry, admission policy và network của cluster.

### 7.4. Kiểm chứng trạng thái thực tế

Kiểm tra đối tượng ở hai namespace:

```bash
kubectl -n demo-dev get deployments,pods,services,configmaps -o wide
kubectl -n demo-prod get deployments,pods,services,configmaps -o wide

kubectl -n demo-dev get pods -l app=web,environment=dev
kubectl -n demo-prod get pods -l app=web,environment=prod

kubectl -n demo-dev get endpointslices -l kubernetes.io/service-name=dev-web
kubectl -n demo-prod get endpointslices -l kubernetes.io/service-name=prod-web
```

Dự kiến dev có **1** Pod Ready và prod có **3** Pod Ready, nếu cluster đủ tài nguyên và không có controller khác thay `replicas`. Đối chiếu tên ConfigMap và biến môi trường:

```bash
kubectl -n demo-dev exec deployment/dev-web -- printenv APP_MODE
kubectl -n demo-dev exec deployment/dev-web -- printenv LOG_LEVEL

kubectl -n demo-prod exec deployment/prod-web -- printenv APP_MODE
kubectl -n demo-prod exec deployment/prod-web -- printenv LOG_LEVEL
```

Giá trị cần thấy là `dev`/`debug` và `prod`/`warn`. Nếu `kubectl exec` chọn một Pod đang khởi động hoặc không có quyền, xem lại Pod Ready và RBAC, không kết luận ngay generator lỗi.

Để kiểm chứng qua Service, mở một terminal:

```bash
kubectl -n demo-dev port-forward service/dev-web 8080:80
```

Trong terminal khác:

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

Khi nhận được trang mặc định của NGINX, đường HTTP qua Service đang hoạt động. Dừng `port-forward` bằng `Ctrl+C`. Nếu muốn thử prod, dùng một cổng local khác như `8081` và chuyển đến `service/prod-web`. Một request `200` chỉ chứng minh đường HTTP mẫu, không thay thế monitoring, load test hoặc kiểm thử nghiệp vụ của ứng dụng thật.

### 7.5. Dọn dẹp sau diễn tập

Chỉ dọn khi namespace được tạo dành riêng cho lab và đã xác minh không chứa tài nguyên của người khác. Trước hết xem resource, sau đó xóa:

```bash
kubectl -n demo-dev get all,configmaps
kubectl -n demo-prod get all,configmaps

kubectl delete -k ./overlays/dev
kubectl delete -k ./overlays/prod
```

`kubectl delete -k` xóa các resource được render bởi overlay **ở trạng thái hiện tại**. Nó có thể không xóa mọi ConfigMap mang hash cũ từ các lần apply trước. Với **hai namespace chỉ dành cho lab**, sau khi xác nhận an toàn có thể xóa namespace để thu dọn các đối tượng còn lại:

```bash
kubectl delete namespace demo-dev demo-prod
```

Không dùng `delete namespace` như bước dọn thông thường trong môi trường dùng chung. Trong production, quản lý resource cũ bằng quy trình GitOps/prune, inventory, retention và rollback rõ ràng.

## 8. Một số thay đổi thực tế và cách kiểm chứng

### 8.1. Cập nhật image mà không sửa base

Giả sử cần nâng image đã kiểm thử ở dev. Thay `images.newTag` trong overlay của môi trường cần triển khai, rồi render và review diff. Ví dụ:

```yaml
images:
  - name: nginx
    newName: nginx
    newTag: 1.28-alpine
```

Trong bài, tag chỉ dùng để minh họa. Khi xây pipeline production, nên phát hành image theo **digest bất biến**, ghi nhận provenance và scan bảo mật. Dùng một tag được push lại có thể khiến hai lần deploy cùng cấu hình `newTag` lấy nội dung image khác nhau.

Không sửa `base/deployment.yaml` chỉ để thay image riêng cho prod, vì như thế mọi overlay kế thừa base có thể thay đổi ngoài ý muốn. Nếu thay đổi là chuẩn dùng chung cho mọi môi trường, sửa base rồi review output của **tất cả overlay**.

### 8.2. Thay requests/limits và đánh giá tác động

Overlay prod dùng patch để tăng `requests` lên 100m CPU/64Mi RAM, `limits` lên 500m CPU/256Mi RAM. Đây là thay đổi cấu hình Pod template nên sẽ dẫn đến một lần rollout khi apply. Trước khi áp dụng trên cluster lớn:

- Kiểm tra tổng requests với `Node.allocatable`, quota namespace, `LimitRange` và scheduler.
- Kiểm tra `maxSurge`/`maxUnavailable`, PDB và headroom để tạo Pod mới trong rolling update.
- Theo dõi `Pending`, `OOMKilled`, CPU throttling, độ trễ khởi động và độ sẵn sàng từ client.
- Tránh cùng lúc đổi image, probe, resources và số replicas nếu cần xác định chính xác nguyên nhân khi rollout gặp lỗi.

Nếu một patch chỉ sửa `spec.replicas` nhưng overlay cũng có `replicas` transformer, bạn đã tạo hai nguồn cấu hình cho cùng trường. Hãy chọn một cơ chế cho mỗi loại thay đổi để giảm khả năng ghi đè khó kiểm soát.

### 8.3. Thay ConfigMap và xác minh rollout

Trong sandbox, đổi `LOG_LEVEL=debug` thành `LOG_LEVEL=trace` ở overlay dev, sau đó chạy:

```bash
kubectl kustomize ./overlays/dev
kubectl diff -k ./overlays/dev
```

Kiểm tra ba sự khác biệt dự kiến: `data.LOG_LEVEL` của ConfigMap, tên ConfigMap có hash mới và `Deployment.spec.template.spec.containers[0].envFrom` tham chiếu hash mới. Sau khi review, có thể apply lại:

```bash
kubectl apply -k ./overlays/dev
kubectl -n demo-dev rollout status deployment/dev-web --timeout=180s
kubectl -n demo-dev exec deployment/dev-web -- printenv LOG_LEVEL
```

Kết quả `trace` chứng tỏ Pod mới đã đọc cấu hình mới. Để quay lại, sửa giá trị trong overlay về `debug` rồi render/diff/apply lại. Đừng mặc định có thể chỉ `kubectl rollout undo` để khôi phục mọi thay đổi generator: ConfigMap hash cũ có thể đã bị xóa bằng cơ chế dọn dẹp; bản cấu hình nguồn và dữ liệu được giữ phải cho phép rollback.

### 8.4. Tổ chức thêm môi trường staging

Có thể thêm `overlays/staging/kustomization.yaml` tham chiếu `../../base`, đặt namespace, prefix, image tag, replicas và patch phù hợp. Tránh sao chép nguyên thư mục prod rồi giữ lại những cài đặt trái ý định. Trong cấu trúc lớn, có thể dùng overlay nhiều tầng hoặc Kustomize components cho phần dùng lại, nhưng hãy giữ đồ thị phụ thuộc dễ đọc, vì cuối cùng mọi thay đổi vẫn cần được kiểm tra trong YAML render.

Ví dụ một overlay staging tối giản:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namePrefix: staging-
namespace: demo-staging
replicas:
  - name: web
    count: 2
images:
  - name: nginx
    newTag: 1.28-alpine
configMapGenerator:
  - name: app-settings
    behavior: merge
    literals:
      - APP_MODE=staging
      - LOG_LEVEL=info
```

Overlay mới trên đây chỉ để minh họa; để triển khai phải tạo namespace `demo-staging` riêng, xác minh điều kiện và bổ sung policy/nhãn theo tiêu chuẩn dự án.

## 9. Đưa Kustomize vào CI/CD và GitOps

Kustomize là công cụ kết xuất manifest; CI/CD hoặc GitOps chịu trách nhiệm tự động hóa kiểm tra và triển khai. Một quy trình review nên:

1. Sửa base khi thay đổi hành vi chung; sửa overlay khi thay đổi thuộc môi trường.
2. Build **tất cả overlay bị ảnh hưởng** bằng cùng phiên bản công cụ đã pin trong CI.
3. Kiểm tra YAML/schema, deprecation của Kubernetes API, namespace, selector, image provenance, chính sách bảo mật và quota.
4. So sánh output với phiên bản trước, đặc biệt ở `spec.selector`, `Service`, `RBAC`, `NetworkPolicy`, `PVC` và webhook.
5. Chạy dry-run/diff trên cluster staging nếu có quyền; apply bằng quy trình triển khai được phê duyệt.
6. Theo dõi rollout, synthetic request, metrics và cảnh báo; ghi nhận commit/config version phục vụ rollback.

Ví dụ pipeline Bash đơn giản ở bước **chỉ render và kiểm tra file**:

```bash
set -eu
kubectl kustomize ./overlays/dev > dev-rendered.yaml
kubectl kustomize ./overlays/prod > prod-rendered.yaml

# Chỉ để minh họa: xác nhận file được tạo và không rỗng.
test -s dev-rendered.yaml
test -s prod-rendered.yaml
```

Các lệnh trên chưa phải validation production đầy đủ: YAML vẫn có thể hợp cú pháp nhưng sai schema, sai policy, sai namespace hoặc không tạo được Pod. Dùng validator có schema Kubernetes phù hợp và policy-as-code của tổ chức để kiểm chứng output trước khi deploy.

Với GitOps (ví dụ Argo CD hoặc Flux), khai báo path của **overlay**, và chú ý phiên bản Kustomize của controller/renderer. Nếu đồng thời chạy `kubectl apply -k` bằng tay trên cùng resource mà GitOps tiếp tục reconcile, lần đồng bộ tiếp theo có thể ghi đè thay đổi thủ công. Cần một nguồn desired state được thống nhất; thay đổi khẩn cấp phải có quy trình đưa về Git và xác nhận drift.

### 9.1. Kustomize so với Helm và YAML thuần

| Cách quản lý | Phù hợp | Hạn chế cần nhớ |
|---|---|---|
| YAML thuần | Ít resource, một môi trường, thay đổi đơn giản | Dễ lặp cấu hình giữa nhiều môi trường |
| Kustomize | Có base chung, overlay khác biệt và muốn review YAML cụ thể | Không phải template engine đa mục đích; patch phức tạp có thể khó duy trì |
| Helm | Đóng gói chart, triển khai nhiều tham số, quản lý release theo chart | Template logic/value có thể khó review nếu không render |
| GitOps + Kustomize/Helm | Cần reconciliation và audit desired state liên tục | Phải quản lý source of truth, quyền, drift và phiên bản render |

Không phải chọn duy nhất một công cụ: Helm có thể cài add-on bên thứ ba, còn Kustomize quản lý manifest nội bộ; một GitOps controller có thể render cả hai theo nguồn đã định nghĩa. Quyết định dựa trên độ phức tạp, khả năng kiểm thử và cơ chế phát hành.

## 10. Khắc phục sự cố Kustomize

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
|---|---|---|
| `kubectl kustomize` báo không tìm thấy path/file | `resources` hoặc `patches.path` tính sai từ thư mục `kustomization.yaml` | Kiểm tra cây thư mục, đường dẫn tương đối và case-sensitive trên runner Linux |
| `may not add resource with an already registered id` | Hai resource có cùng group/version/kind/name/namespace hoặc generator trùng ID | Rà soát `resources`, `configMapGenerator` và `behavior` |
| `no matches for Id` / patch không có target | Sai `kind`, `apiVersion`, `metadata.name` hoặc patch target | So sánh với base, render từng lớp, xem lại tên nguồn |
| JSON Patch báo missing path | `op: replace` hoặc `remove` trỏ trường chưa tồn tại | Kiểm tra path đầy đủ và index; dùng `add` nếu mục đích là tạo trường phù hợp |
| Strategic Merge không cho kết quả mong đợi | Danh sách không merge theo key tưởng tượng; patch đè giá trị khác | Review YAML cuối, schema và thứ tự/độ trùng lặp patch |
| Service không có EndpointSlice Ready | Selector không khớp Pod label; Pod chưa Ready hoặc sai namespace | Kiểm tra `Service.spec.selector`, Pod labels, readiness và namespace |
| Pod báo ConfigMap/Secret không tìm thấy | Generator chưa render, tên tham chiếu hardcode, namespace sai, custom reference chưa transform | Đối chiếu tên output và `envFrom`/volume reference |
| Build thành công nhưng `kubectl apply -k` báo `namespace not found` | `namespace` transformer không tạo Namespace | Tạo namespace được phép trước hoặc đưa Namespace vào danh sách resource phù hợp |
| Apply từ chối selector bất biến | Transformer/patch thay `Deployment.spec.selector` trên resource live | Giữ selector ổn định; lập kế hoạch chuyển đổi nếu buộc thay |
| Không có rollout khi thay ConfigMap | Hash bị tắt, Pod template không đổi hoặc app đọc file theo cơ chế khác | So sánh Pod template; kiểm tra generator options và chiến lược reload |
| HPA thay số replica sau apply | HPA và `replicas`/`spec.replicas` cùng điều khiển số bản sao | Phân định trường do HPA điều khiển; tránh apply lặp gây tranh chấp |
| Output local khác output GitOps | Khác phiên bản Kustomize/plug-in, path hoặc source revision | Pin version, ghi commit và build artifact để đối chiếu |

### 10.1. Trình tự chẩn đoán ngắn

Khi output sai, đi từ **nguồn đến kết quả**:

```bash
kubectl kustomize ./base
kubectl kustomize ./overlays/dev
kubectl kustomize ./overlays/prod
```

Nếu base đã sai, sửa base. Nếu chỉ overlay sai, kiểm tra `resources`, `namePrefix`, `namespace`, `labels`, `replicas`, `images`, `configMapGenerator` và `patches`. Nếu output chính xác nhưng cluster live sai, mới chuyển sang Events, admission, scheduler, controller, HPA, Service EndpointSlice và quyền truy cập. Đây là hai nhóm lỗi khác nhau: **rendering** và **runtime reconciliation**.

Lệnh xem đối tượng live có ích sau apply:

```bash
kubectl -n demo-dev describe deployment dev-web
kubectl -n demo-dev describe service dev-web
kubectl -n demo-dev get events --sort-by=.metadata.creationTimestamp
```

Nếu Pod bị `Pending` hoặc `CrashLoopBackOff`, xem thêm `kubectl describe pod` và logs; Kustomize không tự giải quyết lỗi image pull, CNI, CSI, readiness hay tài nguyên node.

## 11. Bài tập củng cố và tiêu chí đánh giá

### Bài tập A — Phân tích output mà không dùng cluster

Từ cây lab ở phần 3–5, dùng `kubectl kustomize` để điền bảng sau bằng giá trị **thực tế trong YAML render**:

| Trường | Dev | Prod |
|---|---|---|
| Namespace | ... | ... |
| Tên Deployment | ... | ... |
| Số replica | ... | ... |
| Image | ... | ... |
| CPU request | ... | ... |
| Memory limit | ... | ... |
| Giá trị `APP_MODE` trong ConfigMap | ... | ... |
| Tên ConfigMap đã qua hash | ... | ... |
| `envFrom.configMapRef.name` | ... | ... |
| Service selector | ... | ... |

**Tiêu chí đạt:** Cả hai output đều có đủ Deployment, Service, ConfigMap; Deployment tham chiếu đúng ConfigMap của từng môi trường, selector khớp Pod label và không có YAML trùng ID. Hai cột khác nhau ở namespace, prefix, số replica, cấu hình và requests như ý định. Không cần nhớ chuỗi hash cụ thể; chỉ cần chứng minh tham chiếu và tên ConfigMap thực tế khớp nhau.

### Bài tập B — Thay đổi một trường, dự đoán tác động

Thay `LOG_LEVEL=debug` thành `LOG_LEVEL=trace` trong overlay dev, giữ nguyên các file khác rồi render lại. Hãy trả lời:

1. Tên resource nào dự kiến đổi vì nội dung generator thay đổi?
2. Pod template của Deployment có thay đổi không?
3. Service selector có thay đổi không?
4. Có cần sửa trực tiếp `base/deployment.yaml` để cập nhật tên ConfigMap không?
5. Sau khi apply lại, có cần kiểm tra Pod rollout và giá trị `printenv LOG_LEVEL` không?

**Tiêu chí đạt:** Giải thích đúng cơ chế hash và cập nhật reference, phân biệt thay đổi ở ConfigMap/Pod template với Service selector. Nếu chạy trên cluster thử nghiệm, quan sát được Pod mới sử dụng `trace` và không có lỗi lookup ConfigMap.

### Bài tập C — Cố tình gây lỗi patch (chỉ khi render)

Trong overlay dev, sửa JSON Patch path từ:

```text
/spec/template/spec/containers/0/resources/requests/cpu
```

thành:

```text
/spec/template/spec/containers/0/resources/requests/nonexistent
```

Giữ `op: replace` rồi thử `kubectl kustomize ./overlays/dev`. Ghi lại lỗi. Sau đó khôi phục path gốc và render lại.

**Tiêu chí đạt:** Giải thích tại sao `replace` yêu cầu field đích tồn tại, vì sao đây là lỗi **build-time** và vì sao không được thử “sửa” bằng cách apply manifest chưa render hợp lệ. Không cần chạm vào cluster.

### Bài tập D — Kiểm tra selector và lập kế hoạch rollout

Giả sử bạn định đặt `includeSelectors: true` cho nhãn `environment` ở overlay prod và áp lại Deployment đã tồn tại. Phân tích:

- Selector Deployment, Pod template label và Service selector sẽ thay đổi ra sao?
- Nếu Deployment đang chạy trên cluster, thao tác cập nhật có nguy cơ bị từ chối bởi giới hạn nào?
- Có cách nào giữ selector bền vững từ base và vẫn gắn nhãn môi trường lên Pod?
- Trước thay đổi cấu hình prod, cần kiểm tra số Pod Ready, capacity, maxSurge, maxUnavailable và synthetic requests như thế nào?

**Tiêu chí đạt:** Không đưa thay đổi selector bất biến vào một rollout thông thường; hiểu rằng một bản build hợp cú pháp vẫn có thể bị API từ chối hoặc gây gián đoạn.

### Câu hỏi tự kiểm tra

1. Vì sao nên đặt cấu hình chung trong base và phần khác biệt trong overlay? Một thay đổi nào nên đi vào base, và một thay đổi nào nên ở prod?
2. `kubectl kustomize ./overlays/prod` khác gì `kubectl apply -k ./overlays/prod`?
3. Khi overlay ghi `namespace: demo-prod`, tại sao Kubernetes vẫn có thể báo namespace chưa tồn tại?
4. Tại sao `labels.includeSelectors: false` hữu ích cho Deployment đã tồn tại?
5. Trong lab, `behavior: merge` khác `behavior: replace` ở `configMapGenerator` như thế nào?
6. Khi `LOG_LEVEL` thay đổi, vì sao tên ConfigMap và tham chiếu trong Pod template có thể đổi theo?
7. Khi nào Strategic Merge dễ đọc hơn JSON Patch? Vì sao patch vào mảng container bằng index có thể rủi ro?
8. Nếu `kubectl kustomize` render thành công nhưng Pod vẫn `Pending`, nên kiểm tra lớp nào?
9. Vì sao không nên quản lý đồng thời cùng field `spec.replicas` bằng overlay, manual scale và HPA?
10. Trong GitOps, điều gì có thể xảy ra nếu người vận hành `kubectl apply -k` thủ công với manifest khác Git?

**Kết quả mong đợi:** Người học có thể thiết kế manifest Kubernetes theo **base dùng chung + overlay có chủ đích**, sử dụng các transformer như `namePrefix`, `namespace`, `labels`, `images`, `replicas`, `configMapGenerator` và `patches`, đồng thời tự chứng minh output trước khi deploy. Việc vận hành an toàn đòi hỏi xem **YAML đã render, admission và trạng thái workload thực tế** như ba bước kiểm tra bổ trợ nhau, không xem build thành công là bằng chứng cluster hoặc ứng dụng đã sẵn sàng.
