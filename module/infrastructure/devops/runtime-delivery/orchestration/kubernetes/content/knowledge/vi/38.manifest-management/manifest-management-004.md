# Quản lý cấu hình sinh tự động và thay đổi định danh tài nguyên

Trong Kubernetes, manifest không chỉ mô tả **Pod, Deployment, Service** hay cách chúng được scheduling. Manifest còn mô tả **cấu hình** mà ứng dụng tiêu thụ: ConfigMap, Secret, các biến môi trường, tệp được mount và tham chiếu tới những đối tượng khác. Khi cấu hình đổi, một hệ thống triển khai tốt phải trả lời được ba câu hỏi:

1. **Nội dung cấu hình mới đã được sinh đúng và có thể truy xuất lại không?**
2. **Workload nào thực sự nhận cấu hình mới, vào thời điểm nào?**
3. **Định danh của tài nguyên có thay đổi không, và nếu có thì ai chịu trách nhiệm cập nhật tham chiếu, chuyển đổi và dọn dẹp tài nguyên cũ?**

Ví dụ, Kustomize có thể sinh ConfigMap tên `api-settings-<hash>`. Khi đầu vào cấu hình thay đổi, nó tạo một **tên mới**, đồng thời cập nhật các tham chiếu Kubernetes mà nó nhận biết trong cùng bản build. Việc đó giúp Deployment thay đổi Pod template và rollout theo trạng thái mong muốn. Nhưng nếu một CRD hoặc hệ thống bên ngoài giữ chuỗi tên ConfigMap cũ, nếu Secret bị lộ trong pipeline, hoặc nếu tài nguyên cũ bị dọn quá sớm, ứng dụng vẫn có thể gián đoạn.

Bài thuộc chương **Quản lý manifest** của module Kubernetes, kết nối các khái niệm Deployment, Service, RBAC, scheduling và vận hành an toàn. Trọng tâm là **Kustomize generators, định danh đối tượng, cập nhật tham chiếu, triển khai có kiểm soát và vòng đời tài nguyên đã sinh**. Ta cũng đối chiếu cơ chế tương tự trong Helm/GitOps để tránh nhầm một thay đổi nội dung với một thay đổi danh tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tệp nguồn cấu hình**, **manifest đã render**, **đối tượng Kubernetes đã lưu** và **dữ liệu thực mà tiến trình đang dùng**.
2. Tạo ConfigMap/Secret bằng Kustomize `configMapGenerator` và `secretGenerator`, hiểu hậu tố hash theo nội dung.
3. Giải thích khi nào Kustomize cập nhật được `configMapRef`, `configMapKeyRef`, `secretKeyRef` và `volumes[].configMap` trong cùng bản build; khi nào tham chiếu tùy biến cần cấu hình thêm.
4. Phân biệt định danh theo **group/kind/namespace/name**, UID, `resourceVersion` và `generation`; nhận diện thay đổi tên tạo ra tài nguyên mới.
5. Quyết định khi nào để tên ConfigMap/Secret đổi theo hash, khi nào cần tên ổn định và rollout bằng checksum/Pod-template annotation.
6. Phân tích tác động của cấu hình lên **env vars**, projected/mounted volume, `subPath`, rollout, rollback và tính sẵn sàng ứng dụng.
7. Áp dụng overlay, `behavior: merge/replace`, labels, namespace, GitOps pruning và quyền truy cập Secret an toàn.
8. Thực hiện preflight, diff, apply, verify, cleanup và khôi phục khi cấu hình hoặc định danh tài nguyên thay đổi ngoài ý muốn.

## 2. Phân biệt bốn trạng thái của cấu hình

Một tệp `app.env` trong Git không tự động trở thành giá trị trong tiến trình ứng dụng. Nó có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    Source["Nguồn khai báo<br/>Git / app.env / values / Secret source"] --> Render["Kustomize / Helm<br/>render manifests"]
    Render --> Objects["Kubernetes API<br/>ConfigMap / Secret / Deployment"]
    Objects --> Pod["Pod template và tham chiếu<br/>envFrom / volume / env"]
    Pod --> Runtime["Tiến trình chạy thực tế<br/>env / file / cache trong app"]
    Objects --> Reconciler["Controller/GitOps<br/>so sánh desired và actual"]
    Reconciler --> Pod
```

| Lớp | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
 **Nguồn** | `app.env`, Git commit, Helm values, encrypted Secret source | Ai thay đổi? Có review, version và quyền truy cập không? |
 **Render** | `kubectl kustomize ./overlays/prod`, `helm template` | Đã sinh tên và tham chiếu đúng chưa? Đầu ra có tái lập được không? |
 **API object** | `ConfigMap/api-settings-<hash>` và `Deployment/api-demo` | Đối tượng nào đang tồn tại; metadata, namespace, UID ra sao? |
 **Runtime** | Pod mới có `APP_MODE=production`, Pod cũ vẫn có giá trị trước đó | Pod có được tạo lại? App có đọc lại tệp khi nội dung thay đổi không? |

Nếu pipeline chỉ kiểm tra rằng `kubectl apply` trả exit code 0, điều đó mới xác nhận một phần. Phải kiểm tra **đối tượng được render**, **Pod template đã được đổi** và **tác động đến ứng dụng/Service**.

## 3. “Định danh tài nguyên” trong Kubernetes nghĩa là gì?

Một đối tượng Kubernetes được nhận diện qua API resource, scope và tên. Với những tài nguyên namespaced thông thường, cần xét **API group/resource**, **namespace**, **metadata.name**. Với resource cluster-scoped, namespace không áp dụng. Khi thảo luận bằng manifest, người ta thường viết gọn **group/version/kind + namespace/name**; nhưng version API được dùng để truy cập không nhất thiết là một danh tính mới cho cùng object logic khi API hỗ trợ conversion.

| Trường/khái niệm | Ý nghĩa | Khi thay đổi |
|---|---|---|
 `apiVersion`, `kind` | Định vị loại API của object | Đổi loại tài nguyên có thể tạo object khác; đổi served version của CRD cần xem semantics conversion |
 `metadata.namespace` | Phạm vi tên của resource namespaced | Chuyển sang namespace mới thường là **tạo đối tượng khác**, không “move” trực tiếp object |
 `metadata.name` | Tên để truy cập resource trong scope | Đổi tên thường là **tạo mới rồi xử lý object cũ**, không phải patch rename |
 `metadata.uid` | Danh tính duy nhất của **lần tồn tại** của object, do API Server cấp | Xóa và tạo lại cùng tên có UID mới; ownerReference phụ thuộc UID |
 `metadata.resourceVersion` | Phiên bản trạng thái phục vụ concurrency/watch | Thay đổi khi object được cập nhật; không phải số phiên bản của ứng dụng |
 `metadata.generation` | Theo dõi thế hệ desired state của object khi các trường liên quan thay đổi | Controller dùng với `status.observedGeneration` để biết đã reconcile đến đâu |
 `metadata.labels` và `annotations` | Metadata dùng chọn lọc, theo dõi, rollout hoặc công cụ | Thường đổi được tại chỗ, nhưng một số controller dựa vào label/selector có thể thay đổi traffic |

**Kustomize hash suffix không phải UID.** Nó là một phần **tên được render** từ dữ liệu đầu vào của generator, để lần sinh mới có thể tạo đối tượng tên khác. UID của mỗi ConfigMap/Secret vẫn do Kubernetes API Server cấp khi đối tượng đó được tạo.

Ví dụ một lần build tạo `ConfigMap/api-settings-k9h2g6m7t8` và Deployment tham chiếu tới tên này. Sau khi sửa `app.env`, lần build sau có thể tạo `ConfigMap/api-settings-m5bt7c9k4g`. Đây là **hai tên object khác nhau**; object cũ không biến thành object mới qua phép patch chỉ vì cùng tên gốc `api-settings`. Các chuỗi hash trong ví dụ **chỉ minh họa**, không phải kết quả tính thực từ file ở bài học.

### Tên đổi không giống dữ liệu đổi

- `ConfigMap` cùng tên được update: **định danh object giữ nguyên**, nội dung đổi.
- `ConfigMap` có hash suffix đổi: **tên resource đổi**, Kubernetes có thể tạo một object mới song song object cũ.
- `Deployment` giữ tên nhưng `spec.template` đổi: **Deployment vẫn cùng object**, controller tạo ReplicaSet/Pod mới.
- `Deployment` đổi tên hoặc `namespace`: **tạo một Deployment khác**, có thể đồng thời tồn tại và nhận traffic nếu selector phù hợp.
- Xóa rồi tạo lại `Service` cùng tên: UID đổi và có thể ảnh hưởng ClusterIP/địa chỉ hoặc routing tùy cấu hình; không coi đây là cập nhật vô hại.

## 4. Kustomize generator: từ cấu hình nguồn đến ConfigMap

Kustomize cho phép quản lý các thay đổi manifest mà không cần copy toàn bộ YAML cho từng môi trường. `configMapGenerator` và `secretGenerator` lấy dữ liệu từ **literal, env file hoặc file** để tạo đối tượng tương ứng. Kustomize tích hợp trong `kubectl` thông qua `kubectl kustomize` và `kubectl apply -k`; cũng có CLI độc lập với khả năng/phiên bản có thể khác nhau.

### 4.1. Cấu trúc lab tối thiểu

```text
demo-config/
├── kustomization.yaml
├── deployment.yaml
└── app.env
```

Nội dung `app.env` (chỉ chứa cấu hình không nhạy cảm):

```dotenv
APP_MODE=normal
REQUEST_TIMEOUT_SECONDS=5
```

Tệp `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: demo
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    envs:
      - app.env
generatorOptions:
  labels:
    app.kubernetes.io/part-of: api-demo
```

Tệp `deployment.yaml` tham chiếu **tên gốc** `api-settings`, chưa có hash:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-demo
  template:
    metadata:
      labels:
        app: api-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
          envFrom:
            - configMapRef:
                name: api-settings
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
```

Ở đây `APP_MODE` và `REQUEST_TIMEOUT_SECONDS` chỉ là ví dụ về biến môi trường; image `nginx:1.27` không tự thay đổi hành vi theo hai biến này. Lab dùng Nginx để kiểm tra cơ chế **sinh manifest và rollout**; muốn kiểm thử ứng dụng đọc giá trị, cần một image/app có logic sử dụng biến tương ứng.

### 4.2. Render trước khi apply

```bash
# Chạy từ thư mục cha chứa demo-config/; chưa cần cluster để render.
kubectl kustomize ./demo-config

# Khi đã review và namespace demo tồn tại trong cluster lab:
kubectl apply -k ./demo-config
```

Đầu ra render về mặt ý tưởng:

```yaml
# TRÍCH ĐOẠN MINH HỌA: hash thực do bản Kustomize tính.
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-settings-<generated-hash>
  namespace: demo
data:
  APP_MODE: normal
  REQUEST_TIMEOUT_SECONDS: "5"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
  namespace: demo
spec:
  template:
    spec:
      containers:
        - name: web
          envFrom:
            - configMapRef:
                name: api-settings-<generated-hash>
```

Trích đoạn trên **không phải manifest đầy đủ để apply**, vì đã lược bớt phần Deployment như `spec.selector`. Điều quan trọng là **hai nơi tham chiếu cùng một tên đã sinh**: ConfigMap metadata và `Deployment.spec.template.spec.containers[].envFrom[].configMapRef.name`.

### 4.3. Chuyện gì xảy ra khi sửa app.env?

Đổi `REQUEST_TIMEOUT_SECONDS=5` thành `REQUEST_TIMEOUT_SECONDS=8` rồi render lại:

1. Dữ liệu ConfigMap đầu ra thay đổi.
2. Generator tính tên với hậu tố hash tương ứng và **có thể sinh một tên mới**.
3. Kustomize cập nhật `configMapRef.name` bên trong Deployment đã được build.
4. `spec.template` của Deployment thay đổi vì tên ConfigMap tham chiếu khác.
5. Deployment controller tạo ReplicaSet/Pod theo Pod template mới và rollout theo strategy, readiness, resource/scheduling thực tế.
6. Pod mới nhận biến môi trường từ ConfigMap mới; Pod cũ có thể tiếp tục giữ biến cũ cho đến khi bị thay thế.

```mermaid
flowchart LR
    Before["app.env v1<br/>timeout=5"] --> CM1["ConfigMap<br/>api-settings-H1"]
    CM1 --> Pod1["ReplicaSet v1<br/>Pod: env timeout=5"]
    After["app.env v2<br/>timeout=8"] --> CM2["ConfigMap<br/>api-settings-H2"]
    CM2 --> Pod2["ReplicaSet v2<br/>Pod: env timeout=8"]
    CM1 -.->|"Có thể còn tồn tại<br/>để rollback"| CM2
```

**Lưu ý:** Suffix được tính từ đầu vào generator theo hành vi Kustomize, không phải một khóa bảo mật, không phải `metadata.resourceVersion` và không phải đảm bảo định danh luôn giống nhau giữa mọi công cụ/phiên bản khi đầu vào hoặc cách build thay đổi. Để tái lập bản triển khai, cần pin phiên bản công cụ, nguồn manifest và artifact thích hợp.

## 5. Kustomize tự sửa tham chiếu đến đâu?

Kustomize có cơ chế **name reference transformation** cho những trường tham chiếu tài nguyên Kubernetes mà nó nhận biết. Các trường phổ biến gồm:

| Chỗ tham chiếu | Ví dụ | Khi ConfigMap/Secret được sinh trong cùng build |
|---|---|---|
 `envFrom[].configMapRef.name` | Tải nhiều key từ ConfigMap | Thường được cập nhật thành tên có hash |
 `env[].valueFrom.configMapKeyRef.name` | Đọc một key ConfigMap | Thường được cập nhật thành tên có hash |
 `volumes[].configMap.name` | Mount ConfigMap thành volume | Thường được cập nhật thành tên có hash |
 `envFrom[].secretRef.name` | Tải các key từ Secret | Thường được cập nhật theo tên Secret sinh ra |
 `env[].valueFrom.secretKeyRef.name` | Đọc key từ Secret | Thường được cập nhật theo tên Secret sinh ra |
 `volumes[].secret.secretName` | Mount Secret dưới dạng volume | Thường được cập nhật theo tên Secret sinh ra |
 Một field của **custom resource** | Ví dụ `Widget.spec.templateConfigRef` | **Không mặc định bảo đảm** được sửa; cần cấu hình/transform phù hợp |
 Chuỗi ở tệp bên trong ConfigMap | Ví dụ URL hoặc tên resource ghi trong `app.properties` | Không tự suy đoán ngữ nghĩa để thay chuỗi tùy ý |
 Tham chiếu nằm ở hệ thống ngoài cluster | Job CI, dashboard, database config | Không tự được cập nhật qua Kustomize |

Từ “thường” quan trọng: điều kiện thực tế phụ thuộc field path, loại tài nguyên, cách compose bases/overlays và phiên bản Kustomize. **Đừng coi name reference transformation là công cụ thay thế chuỗi trên mọi tệp YAML**. Hãy đọc output `kubectl kustomize` để kiểm chứng từng đường tham chiếu.

### Nếu custom resource cũng tham chiếu ConfigMap thì sao?

Giả sử operator dùng:

```yaml
apiVersion: widgets.training.example.com/v1
kind: Widget
metadata:
  name: inventory
spec:
  configMapName: api-settings
```

Trường `spec.configMapName` là **đường dẫn tùy biến**, không nhất thiết được Kustomize biết. Có thể dùng **Kustomize replacements** hoặc cấu hình NameReference transformer phù hợp với phiên bản công cụ để lấy tên ConfigMap sau khi sinh và điền vào field đó. Cần kiểm thử build thật thay vì tự viết một chuỗi `<hash>` vào manifest.

Trong một số hệ thống, hợp lý hơn là giữ một **tên tham chiếu ổn định** cho custom resource rồi tạo cơ chế rollout/checksum riêng. Chọn hướng dựa trên semantics của operator: nó có watch ConfigMap không, có restart Pod khi dữ liệu đổi không, có chịu được config name thay đổi không?

## 6. Cấu hình sinh tự động và vòng đời Pod

Một thay đổi ConfigMap không luôn làm ứng dụng nhận giá trị mới ngay. Kết quả phụ thuộc cách cấu hình được tiêu thụ:

| Cách Pod dùng cấu hình | Khi ConfigMap/Secret **cùng tên** được cập nhật | Khi generator tạo **tên mới** và Pod template được cập nhật |
|---|---|---|
 **Biến môi trường** qua `env` hoặc `envFrom` | Giá trị của tiến trình đang chạy **không tự đổi** | Pod mới nhận giá trị mới; rollout do Pod template đổi |
 **ConfigMap/Secret volume** dạng mount thông thường | Kubelet có thể cập nhật nội dung volume **sau một độ trễ**, ứng dụng còn phải đọc lại | Pod mới mount object mới; Pod cũ giữ tham chiếu cũ |
 Mount một key qua **`subPath`** | Không nhận tự động cập nhật nội dung ConfigMap/Secret theo cơ chế volume thông thường | Pod được tạo lại có thể nhận nội dung mới |
 Ứng dụng đọc một lần rồi cache | File có thể đổi nhưng ứng dụng chưa chắc đọc lại | Phải xét logic reload hoặc restart ứng dụng |
 Cấu hình ngoài Pod, qua API/client riêng | Phụ thuộc hệ thống đó | Không được Kustomize bảo đảm nếu không có liên kết trong Pod template |

Vì vậy, chỉ nhìn thấy ConfigMap mới **không đủ** để chứng minh tất cả Pod đã nhận cấu hình. Kiểm tra `spec.template` của Deployment, generation/rollout, ReplicaSet, Pod cũ và mới, trạng thái readiness cùng phép thử ứng dụng.

### Cách nhìn thay đổi và rollout

```mermaid
sequenceDiagram
    participant Dev as Git / Người vận hành
    participant Build as Kustomize
    participant API as kube-apiserver
    participant Dep as Deployment controller
    participant Pods as Pod mới
    Dev->>Build: Sửa input cấu hình
    Build-->>Dev: ConfigMap-H2 + Deployment ref H2
    Dev->>API: Apply manifest đã render
    API-->>Dep: Pod template thay đổi
    Dep->>Pods: Tạo ReplicaSet / Pod mới
    Pods->>API: Resolve configMapRef H2
    Pods-->>Dev: Ready khi probe và workload đạt yêu cầu
```

Khi rollout, nếu ConfigMap H2 chưa tồn tại hoặc bị admission/RBAC/policy ngăn tạo, Pod mới có thể báo lỗi như `CreateContainerConfigError` và Event nói không tìm thấy ConfigMap/Secret. **Thứ tự apply và tình trạng tồn tại thực tế** cần được kiểm tra; không chỉ dựa vào tên đã render.

## 7. `secretGenerator`: cùng quy tắc tham chiếu, khác rủi ro bảo mật

Kustomize hỗ trợ sinh Secret qua `secretGenerator`:

```yaml
# Trích đoạn kustomization.yaml: chỉ minh họa cấu trúc, không chứa secret thật.
secretGenerator:
  - name: api-credentials
    files:
      - credentials.txt
```

Kustomize mặc định có thể thêm suffix vào tên Secret đã sinh và cập nhật những tham chiếu được hỗ trợ như `envFrom.secretRef.name`, `env.valueFrom.secretKeyRef.name` hoặc `volumes[].secret.secretName`.

**Nhưng `secretGenerator` không tự mã hóa bí mật đầu vào.** Nếu `credentials.txt` được commit vào Git dưới dạng plaintext, giá trị đã bị lưu trong kho nguồn. Manifest Secret render bằng Kubernetes YAML cũng có thể chứa `data` ở dạng **base64**, không phải mã hóa an toàn. Ngoài Git, bí mật còn có nguy cơ lộ qua terminal, CI artifact/log, cache build hoặc ticket.

Các thực hành cần có:

1. Giữ secret thật ở kho có kiểm soát (secret manager, KMS, quy trình encrypted Git như SOPS hoặc cơ chế tương ứng đã được tổ chức phê duyệt).
2. Giới hạn quyền có thể đọc/decrypt/render Secret; build agent cần thiết mới được truy cập.
3. Không dùng `kubectl kustomize` có Secret thật rồi đưa toàn bộ output vào log hoặc gửi qua chat.
4. Pin nguồn và phiên bản/định danh của bí mật được deploy; theo dõi quá trình rotate.
5. Tách **thay đổi quyền truy cập** khỏi **đổi giá trị bí mật** và kiểm tra ứng dụng có cơ chế reload/restart tương ứng.
6. Không giả định ứng dụng đã nhận credential mới chỉ vì Secret object đã thay đổi; xem env var, volume mount, controller và session/token hiện hữu.

Nếu Secret được tạo bởi **External Secrets Operator** hoặc controller tương tự, Kustomize có thể không trực tiếp sinh object Secret cuối cùng. Khi đó, cách đổi tên/hash/rollout phụ thuộc nguồn secret và controller; cần thiết kế cơ chế đồng bộ riêng thay vì kỳ vọng suffix của Kustomize được áp dụng tự động.

## 8. `generatorOptions`, hash suffix và sự đánh đổi

Thông thường generator thêm hậu tố hash để thay đổi tên khi dữ liệu đầu vào đổi. Có thể vô hiệu hóa trong Kustomize:

```yaml
generatorOptions:
  disableNameSuffixHash: true
```

Đây là tùy chọn cấp `kustomization.yaml` ảnh hưởng tên của các generated ConfigMap/Secret theo phạm vi build đó; cần kiểm tra ảnh hưởng thực tế nếu có nhiều generator. Khi tắt hash, `api-settings` là tên ổn định và việc đổi `data` sẽ update object **cùng tên** thay vì tạo một tên mới.

| Tiêu chí | **Có suffix hash (mặc định)** | **Tắt suffix hash** |
|---|---|---|
 Tên ConfigMap/Secret | Thường đổi khi đầu vào generator thay đổi | Giữ ổn định |
 Tham chiếu trong Pod template | Có thể đổi theo tên mới nếu transformer nhận biết | Tên tham chiếu không đổi khi chỉ data đổi |
 Trigger Deployment rollout | Thường có khi Pod template chứa tham chiếu được cập nhật | Không tự có nếu chỉ ConfigMap/Secret data đổi |
 Rollback về bản cấu hình cũ | Có thể dùng object cũ nếu còn giữ và tham chiếu đúng | Cần khôi phục data hoặc dùng cơ chế phiên bản/checksum riêng |
 Vòng đời object | Có thể tích lũy nhiều phiên bản và cần cleanup | Ít phiên bản song song hơn |
 Tham chiếu ngoài bản build | Cần cơ chế propagate tên mới hoặc lớp tham chiếu riêng | Dễ giữ tên ổn định |
 Trường hợp phù hợp | Cấu hình muốn **rollout theo thay đổi nội dung** | Cấu hình cần tên cố định, app hỗ trợ reload hoặc rollout bằng cách khác |

**Không bật/tắt suffix một cách tùy tiện trong cùng change:** việc chuyển từ `api-settings-<hash>` về `api-settings` là **đổi tên tài nguyên**. Phải kiểm tra mọi tham chiếu, object cũ, quyền và cleanup. Đây có thể là migration, không phải một tùy chọn định dạng vô hại.

### Mục đích “immutable by name” khác `immutable: true`

Một ConfigMap có suffix hash được **dùng như một phiên bản cấu hình** vì tên gắn với dữ liệu được render. Nhưng nếu ai đó sửa trực tiếp object đã tồn tại trên cluster, suffix không phải cơ chế bảo vệ mật mã hay cưỡng chế bất biến.

Kubernetes còn hỗ trợ `immutable: true` trên ConfigMap/Secret theo điều kiện API tương ứng. Khi dùng, không thể sửa data tại chỗ; thường cần tạo object mới và đổi tham chiếu. Hai cơ chế có thể bổ sung nhưng **không đồng nhất**. Với cấu hình bất biến, phải tính kỹ việc dọn tài nguyên và không đặt tình huống chỉ còn Pod cũ tham chiếu tới object đã bị xóa.

## 9. Overlay và `behavior: merge/replace`

Một ứng dụng có thể dùng chung base, nhưng có giá trị khác giữa `dev`, `staging`, `prod`. Không nên copy toàn bộ Deployment vào từng thư mục chỉ để đổi một biến cấu hình.

Ví dụ cấu trúc:

```text
app/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── app.env
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
```

Nếu base dùng `configMapGenerator` tên `api-settings` như mục 4, overlay prod có thể bổ sung hoặc ghi đè một số key:

```yaml
# app/overlays/prod/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
configMapGenerator:
  - name: api-settings
    behavior: merge
    literals:
      - APP_MODE=production
```

Khi base đã có generator cùng định danh và `behavior: merge` được sử dụng hợp lệ, giá trị `APP_MODE` được ghi đè trong cấu hình cuối, còn những key khác của base được giữ. `behavior: replace` thay định nghĩa generated ConfigMap tương ứng bằng dữ liệu mới, nên có thể làm **mất các key cũ** mà ứng dụng cần. Không để nhiều generator cùng định danh mà thiếu `behavior` phù hợp rồi cho rằng Kustomize sẽ tự đoán thứ tự ưu tiên; có thể phát sinh lỗi build trùng ID.

Kiểm tra hai bản build:

```bash
kubectl kustomize ./app/base
kubectl kustomize ./app/overlays/prod
```

So sánh:

- Dữ liệu cuối của ConfigMap, đặc biệt key bị ghi đè hoặc bị loại khỏi output.
- Tên có hash và tham chiếu bên trong Deployment.
- Namespace, `namePrefix`, `nameSuffix`, labels, selectors và annotations được transformer áp dụng.
- Thứ tự nguồn config, tệp/env được nạp; không phụ thuộc vào timestamp/randomness trong quá trình render.

**Có thể một overlay đổi namespace hoặc prefix**, khiến các resource không còn cùng định danh như base. Đó là chủ ý nếu mỗi môi trường tách biệt; nhưng nếu lỡ áp dụng overlay lên namespace production hiện tại, pipeline có thể tạo **một bộ object mới** thay vì cập nhật bộ đã có.

## 10. Thay đổi `namePrefix`, `nameSuffix` hoặc namespace

Kustomize có các transformer như `namePrefix`, `nameSuffix` và `namespace` để phân biệt môi trường hoặc sản phẩm. Ví dụ:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namePrefix: team-a-
namespace: team-a-demo
resources:
  - deployment.yaml
configMapGenerator:
  - name: api-settings
    literals:
      - APP_MODE=normal
```

Từ `Deployment/api-demo` có thể sinh thành `Deployment/team-a-api-demo`, trong namespace `team-a-demo`. ConfigMap cũng nhận prefix/suffix theo cơ chế build và tham chiếu có thể được rewrite. Đây không chỉ là trang trí tên: **Deployment cũ và mới là hai object khác nhau** nếu apply vào cùng cluster.

### Những chỗ dễ bị bỏ sót khi rename

| Tài nguyên/phụ thuộc | Rủi ro khi đổi tên hoặc namespace |
|---|---|
 **Deployment / ReplicaSet** | Tạo bộ Pod mới; selector của Service có thể match cả hai hoặc không match bộ nào |
 **Service** | DNS `<name>.<namespace>.svc` thay đổi, Ingress và client có thể còn gọi tên cũ |
 **Ingress / Gateway** | Backend Service reference cần đổi; không phải mọi CRD field đều được Kustomize xử lý |
 **HPA** | `scaleTargetRef` tới Deployment cũ, autoscaling có thể không còn tác dụng |
 **PDB** | Selector dựa trên label; nếu đổi label cùng lúc, phạm vi bảo vệ disruption thay đổi |
 **RoleBinding / ServiceAccount** | Namespace hoặc name khác làm principal/binding không còn đúng |
 **NetworkPolicy** | Namespace/pod selector khác có thể mở hoặc chặn luồng không chủ đích |
 **PVC / StatefulSet** | Tên StatefulSet gắn với Pod ordinal và PVC; rename có thể tạo bộ volume mới hoặc làm workload không tìm được dữ liệu |
 **OwnerReference** | Liên kết theo UID; object mới cùng tên không tự trở thành owner của object cũ |
 **GitOps inventory/pruning** | Tài nguyên cũ có thể được xóa khi không còn trong desired manifests, dù còn được tham chiếu |

Một số trường như `Deployment.spec.selector` là **immutable** sau khi tạo. Nếu ý định đổi selectors hoặc định danh, không nên cố patch sai trường để “giữ nguyên Deployment”. Cần thiết kế migration riêng: tạo tài nguyên mới, thử luồng traffic, điều chỉnh phụ thuộc, sau đó retire tài nguyên cũ theo tiêu chí đã định.

### Đừng đổi tên StatefulSet/PVC để giải quyết lỗi cấu hình

StatefulSet thường tạo Pod và PersistentVolumeClaim với tên gắn cùng tên StatefulSet và ordinal. Nếu chỉ thay `namePrefix` làm StatefulSet có tên mới, không có cam kết dữ liệu PVC cũ tự chuyển. Phải kiểm tra volume binding, storage topology, reclaim policy, quyền truy cập và phương án backup/restore. **Không xóa PVC/PV để dọn tên cũ** khi dữ liệu chưa được bảo vệ.

## 11. Helm: tên ConfigMap ổn định nhưng Pod vẫn cần biết cấu hình đổi

Kustomize không phải công cụ render duy nhất. Helm template thường dùng tên ConfigMap ổn định theo release, trong khi nội dung thay đổi theo `values.yaml`. Nếu Deployment chỉ tham chiếu tên ổn định mà không đổi Pod template, Pod dùng environment variables có thể **không rollout**.

Một kỹ thuật phổ biến là thêm checksum của template cấu hình vào **annotation trong Pod template**:

```yaml
# Trích đoạn trong templates/deployment.yaml của Helm chart.
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
    spec:
      containers:
        - name: api
          image: example.invalid/api:1.0
```

Đây là **mẫu Helm template**, không phải YAML có thể `kubectl apply` trực tiếp. Khi render nội dung `configmap.yaml` khác đi, checksum có thể đổi, làm `spec.template.metadata.annotations` khác và Deployment rollout. Nếu chart là **library chart**, cách include helper/template có thể cần khác mẫu đường dẫn `$.Template.BasePath`.

Lưu ý:

- Annotation phải nằm dưới **`spec.template.metadata.annotations`**, không chỉ `Deployment.metadata.annotations`. Đổi metadata ở cấp Deployment không tự làm Pod template đổi.
- Checksum phải thật sự bao phủ nguồn cấu hình app cần restart, không chỉ một phần tệp.
- Nếu ConfigMap được tạo/đổi bởi controller bên ngoài Helm, checksum render của chart có thể **không phản ánh** giá trị runtime thực tế.
- Helm upgrade và Kubernetes rollout là hai vòng đời liên quan nhưng khác nhau; kiểm tra manifest render, `helm diff` nếu tổ chức có plugin, và Deployment rollout/status.
- Không đưa giá trị Secret rõ vào metadata annotation. Hash không phải cách che giấu secret; nó có thể làm lộ tương quan thay đổi, và tài liệu render/CI log vẫn cần bảo mật.

Đừng gộp **Kustomize hash suffix** và **Helm checksum annotation** thành một cơ chế duy nhất. Cả hai có thể khiến Pod template đổi khi cấu hình đổi, nhưng cách đặt tên object, cleanup và rollback khác nhau.

## 12. Vì sao chỉ `kubectl rollout restart` chưa phải chiến lược cấu hình?

`kubectl rollout restart deployment/api-demo -n demo` có thể buộc tạo Pod mới bằng cách sửa annotation trong Pod template. Nó hữu ích khi ConfigMap/Secret giữ tên cố định, nhưng có ba giới hạn:

1. Nó **không** khôi phục được source-of-truth: nếu config bị sửa tay không có Git record, khó biết Pod mới nhận phiên bản nào.
2. Nó **không** giải quyết tham chiếu sai: nếu Pod đang trỏ tới tên ConfigMap đã bị xóa hoặc sai namespace, restart vẫn thất bại.
3. Nếu GitOps hoặc Helm quản lý Deployment, annotation do thao tác tay thêm có thể bị đồng bộ lại/ghi đè tùy cấu hình ownership, tạo drift.

Một quy trình vận hành tốt nên khiến manifest render **tự thể hiện cấu hình mà Pod phải sử dụng**, để CI/GitOps có thể dự đoán và khôi phục rollout. Khi phải restart thủ công trong incident, ghi thời điểm, lý do, phiên bản config thực tế và kế hoạch đưa thay đổi trở lại Git.

## 13. Áp dụng an toàn: build → diff → apply → verify

### Bước 1 — kiểm tra context và đầu vào

```bash
kubectl config current-context
kubectl version --client

# Build trên máy trước khi nói chuyện với API Server.
kubectl kustomize ./demo-config
```

Trên cluster đang dùng, phiên bản Kustomize tích hợp vào `kubectl` có thể khác CLI Kustomize độc lập. Pin công cụ trong pipeline nếu cần build xác định; tránh trường hợp local render khác CI render.

### Bước 2 — xem thay đổi trước khi áp dụng

```bash
# Namespace demo phải tồn tại, và tài khoản phải có quyền phù hợp.
kubectl diff -k ./demo-config
```

`kubectl diff` thường trả **exit code 0 nếu không có khác biệt, 1 nếu có khác biệt**, và lỗi khi không diff được; script CI không nên coi mọi exit code khác 0 là lỗi deploy mà không phân biệt. Lệnh diff có thể gửi yêu cầu tới API Server và chạy admission phù hợp, do đó không coi nó hoàn toàn “offline”. Bất kỳ output nào chứa Secret cũng cần được che và kiểm soát.

Đọc diff để trả lời:

- ConfigMap mới có hash gì, và Deployment ref đã đổi theo không?
- Deployment **metadata.name** có còn ổn định hay lỡ đổi do prefix/namespace?
- Selector, labels, Service và HPA có còn trỏ đến workload mong đợi?
- Có bất kỳ PVC, CRD, ServiceAccount hoặc Secret nào bị tạo/xóa không mong muốn?
- Chính sách rollout, PDB, capacity/scheduling và readiness có cho phép rollout an toàn không?

### Bước 3 — áp dụng trong môi trường lab được phép

```bash
kubectl apply -k ./demo-config

kubectl -n demo get configmaps
kubectl -n demo get deployment api-demo -o yaml
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
```

Trong bài lab, namespace `demo` phải được chuẩn bị trước; `namespace: demo` trong Kustomization **không tự tạo namespace**. Lệnh `rollout status` chỉ xác minh tiêu chí rollout của controller, không thay thế phép thử ứng dụng thật, dữ liệu và Service routing.

### Bước 4 — xác minh Pod đang dùng ref nào

```bash
kubectl -n demo get deployment api-demo \
  -o jsonpath='{.spec.template.spec.containers[0].envFrom[0].configMapRef.name}{"\n"}'

kubectl -n demo get pods -l app=api-demo -o wide
kubectl -n demo describe deployment api-demo
```

Nếu có nhiều container, envFrom entries hoặc các nguồn cấu hình khác, đường JSONPath bên trên chỉ kiểm tra **phần tử đầu tiên**. Đọc YAML đầy đủ khi cần. Với Secret, đừng in giá trị ra logs chỉ để xác nhận Pod đã nhận dữ liệu: ưu tiên kiểm tra ref, rollout và health.

### Bước 5 — xác minh tác động lên ứng dụng

Quan sát Pod Ready, ReplicaSet mới/cũ, logs không chứa secret, Service endpoints và HTTP error/latency hoặc giao dịch thử nghiệm. Với nhiều replica, kiểm tra Pod mới thực sự đã thay Pod cũ theo strategy; tránh dừng rollout chỉ vì một ReplicaSet mới đã tạo nhưng chưa Ready.

## 14. Dọn ConfigMap/Secret sinh theo hash: vấn đề bị bỏ sót

Sau vài lần thay đổi, cluster có thể chứa nhiều ConfigMap:

```text
api-settings-H1     # Pod của ReplicaSet cũ đang dùng
api-settings-H2     # Bản từng chạy ổn, có thể cần rollback
api-settings-H3     # Bản mới đang rollout
```

**`kubectl apply -k` không mặc định dọn mọi generated ConfigMap/Secret cũ chỉ vì tên của chúng biến mất khỏi output mới.** Kết quả thực tế phụ thuộc công cụ và quy trình triển khai: `kubectl apply` thuần, client-side/server-side apply, cơ chế apply set, Argo CD, Flux hay controller GitOps có chính sách inventory/prune riêng.

Nếu xóa H1/H2 quá sớm:

- Pod cũ đang chạy với env var có thể chưa lỗi ngay, nhưng khi restart/recreate có thể không lấy được ConfigMap cũ.
- Pod vẫn tham chiếu volume chứa ConfigMap/Secret có thể gặp vấn đề khi kubelet cần thiết lập lại mount; không được giả định tài nguyên không còn ai sử dụng chỉ vì ReplicaSet mới đã tồn tại.
- `kubectl rollout undo` hoặc Helm/GitOps rollback có thể đưa Pod template về tên H1/H2 **không còn tồn tại**.
- Một controller, CRD hoặc process ngoài Kubernetes có thể vẫn tham chiếu object cũ.

### Quy trình cleanup có kiểm soát

1. Xác định **chủ sở hữu** generated object và hệ thống quản lý vòng đời (GitOps inventory, release, CI job). Không dùng tên giống nhau làm bằng chứng duy nhất.
2. Xem ReplicaSet/Pod hiện còn và các tham chiếu thực tế tới ConfigMap/Secret cũ.
3. Xác nhận rollout mới ổn định, ứng dụng đạt SLO và **cửa sổ rollback** đã hết hoặc bản rollback có thể tái tạo object cũ.
4. Chỉ chọn những đối tượng có nhãn/quy ước quản lý đáng tin, không được dùng chung, không còn Pod/controller phụ thuộc.
5. Xem lại danh sách candidate và duyệt trước khi xóa; giữ retention hợp lý theo môi trường.
6. Sau cleanup, theo dõi Pod restart, lỗi `CreateContainerConfigError`, Event `not found`, backup và khả năng khôi phục.

**Không chạy đại trà** `kubectl delete configmaps --all`, xóa theo prefix tự đoán, hoặc bật prune toàn namespace khi chưa chứng minh inventory/ownership. Với Secret, một lần xóa sai còn có thể làm mất credential cần thiết để workload khởi động lại.

### GitOps pruning là một quyết định vận hành

Một số controller GitOps có thể tự xóa object không còn trong desired manifests khi `prune` được bật; một số luồng khác giữ lại. Khi tên hash thay đổi, old object trở thành ứng viên prune và phải được cân nhắc cùng rollout/rollback retention.

Thiết kế có thể gồm:

- Đồng bộ ConfigMap mới và Deployment ref mới **trước** khi xóa version cũ.
- Cấu hình phụ thuộc/sync wave/health gate tùy công cụ để tránh prune trước khi workload đã ổn định.
- Giữ phiên bản cấu hình cũ theo retention hoặc có khả năng tái dựng chính xác nó từ artifact/Git.
- Không để nhiều controller khác nhau cùng quản lý/delete cùng một generated object.

Không thể dùng một cấu hình prune chung cho mọi tổ chức; phải kiểm tra phiên bản và semantics của GitOps controller đang dùng.

## 15. Quản lý bản build có thể tái lập

Trong một quy trình GitOps, **nguồn khai báo** là nơi điều phối desired state. Kustomize render output phải đủ ổn định để phát hiện thay đổi có chủ đích thay vì tạo rollout giả.

Các nguyên nhân làm build đổi ngoài dự tính:

| Nguồn không ổn định | Hậu quả | Cách quản lý |
|---|---|---|
 File/env sinh từ thời gian hiện tại, random token | Hash đổi mỗi lần render, rollout liên tục | Không đưa dữ liệu không xác định vào generator, trừ khi chủ ý rotate |
 Dữ liệu cấu hình có đường dẫn/format khác ở CI so với local | Manifest khác, khó reproduce | Pin scripts, chuẩn hóa đầu vào và encoding/line endings |
 Version Kustomize/Helm khác nhau | Hành vi transformer/schema/helm template có thể đổi | Pin tool versions và test output |
 Secret được decrypt ở nhiều môi trường với giá trị khác nhau | Manifest cùng commit nhưng Secret khác nhau | Theo dõi version nguồn secret và khóa liên quan, tránh log plaintext |
 Overlay có `namePrefix`, namespace, patch mâu thuẫn | Rename hoặc tham chiếu lệch | Build/diff tất cả overlay trước merge |
 Dữ liệu cấu hình đổi bằng `kubectl edit` ngoài Git | Drift và khó rollback | Đưa thay đổi có chủ đích trở về source-of-truth |
 Một object do nhiều pipeline cùng apply | Ownership conflict, oscillation hoặc prune nhầm | Xác định owner duy nhất, policy cho khẩn cấp và field management |

Đừng chỉ “pin image tag” khi yêu cầu khôi phục chính xác: tag có thể được đẩy lại trong một số registry. Image digest, chart version, Git commit, source config version và thông tin khóa/secret cần được ghi nhận theo mức độ yêu cầu của tổ chức.

## 16. Server-Side Apply, field managers và drift

Kubernetes Server-Side Apply (SSA) theo dõi **field ownership** thông qua `managedFields`. Nếu GitOps quản lý một field của Deployment trong khi người vận hành sửa trực tiếp cùng field, lần apply sau có thể ghi đè hoặc gặp conflict theo cơ chế apply/manager.

Ví dụ:

- Pipeline A quản lý `spec.template.spec.containers[0].envFrom` qua Kustomize.
- Người vận hành sửa tay ref sang ConfigMap khác.
- Lần apply tiếp theo có thể đưa ref về giá trị đã render hoặc báo conflict tùy phương thức/field manager.

Quyền chỉnh object trên cluster không đồng nghĩa quyền **thay đổi source-of-truth**. Trong incident, cần ghi rõ tác động của thao tác tay và cách reconcile lại Git, tránh hai controller liên tục “đánh nhau” về cùng một field.

**Phân biệt:**

- `metadata.resourceVersion` là phiên bản concurrency API, không chỉ ra Git commit nào đã render ConfigMap.
- `metadata.generation` giúp theo dõi desired state mà controller đã quan sát, không chứng minh app thực sự dùng biến nào.
- `managedFields` là thông tin ownership của field trong object, không phải kho lưu trữ version cấu hình lịch sử để rollback.
- Hash suffix phản ánh input của generator, không thay thế audit/change log và backup.

## 17. Khi nào nên dùng ConfigMap/Secret tên cố định?

Hash suffix đặc biệt hữu ích khi Pod cần **được tạo lại** để nhận cấu hình. Tuy nhiên, có trường hợp tên cố định tốt hơn:

1. Một operator hoặc hệ thống ngoài chỉ hỗ trợ **tham chiếu cố định**, không có cơ chế name transformer.
2. Ứng dụng chủ động **watch file/config** và cập nhật động mà không cần restart, với kiểm thử rõ ràng.
3. Một hệ thống quản lý Secret tạo object theo tên ổn định, và controller/operator có cơ chế rollout tương ứng.
4. Cần hạn chế tích lũy generated objects, với trade-off rằng phải tự quản lý lịch sử phiên bản/rollback.
5. Các tài nguyên có danh tính cần ổn định vì client DNS hoặc contract tích hợp, ví dụ Service name hoặc tài nguyên stateful.

Trong những trường hợp đó, dùng một **cơ chế phát hiện thay đổi khác**: checksum annotation ở Pod template, reloader controller được phê duyệt, hoặc controller chủ động giám sát và rollout. Cần đo được thời điểm Pod/app nhận config mới, không chỉ kiểm tra API object.

Không đưa ra quyết định chỉ theo số lượng ConfigMap sinh ra. **Cấu hình nào cần bất biến theo phiên bản, cấu hình nào cần reload tại chỗ và ranh giới downtime cho phép** mới là cơ sở thiết kế.

## 18. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
 ConfigMap mới có hash, Pod vẫn dùng giá trị cũ | Pod template/ref không đổi, rollout chưa xong hoặc ứng dụng cache | Render output, Deployment template, ReplicaSet, Pod Ready, app reload |
 Deployment rollout nhưng Pod `CreateContainerConfigError` | Tên ConfigMap/Secret ref không tồn tại, sai namespace hoặc key thiếu | `kubectl describe pod`, Events, render output, object thực |
 Build Kustomize báo duplicate resource ID | Generator cùng tên không có `behavior: merge/replace` phù hợp, hoặc resource trùng | Kiểm tra bases/overlays, tên, scope, generator |
 Hash đổi ở mỗi lần CI dù Git không đổi | Đầu vào render không xác định, secret rotate, tool version khác | So sánh input bytes, tool version và artifact build |
 ConfigMap ref trong Pod đã được sửa nhưng CRD ref không đổi | Field custom không có name reference/replacement | Kiểm tra output, thêm transformer/replacements đúng version |
 Tắt `disableNameSuffixHash` nhưng app không nhận giá trị mới | Tên cố định và Pod template không đổi; env vars bất biến trong Pod đang chạy | Checksum template, rollout/restart có kiểm soát |
 Cấu hình volume đã đổi trên API nhưng file trong Pod chưa đổi | Kubelet update trễ, app cache, `subPath` không auto-update | Kiểm tra kiểu mount, config generation, cơ chế reload |
 HPA hoặc Ingress trỏ resource cũ sau rename | Không cập nhật tham chiếu hoặc custom field | Kiểm tra `scaleTargetRef`, backend refs, rendered manifest |
 Sau prune, rollback thất bại vì ConfigMap không tồn tại | Phiên bản config cũ đã bị dọn | Kiểm tra retention, tạo lại artifact đã pin trước rollback |
 ConfigMap tồn tại nhưng Pod ở namespace khác không dùng được | ConfigMap/Secret ref trong Pod có phạm vi namespace | Xem namespace của Pod và ConfigMap, không suy luận từ cùng tên |
 Secret bị lộ trong log pipeline | Render plaintext/base64 vào stdout/artifact | Giới hạn quyền, mã hóa source, masking và xử lý sự cố lộ bí mật |
 Apply thành công nhưng Service mất endpoint | Selector/label/prefix thay đổi làm lệch giữa Service và Pod | Kiểm tra Service selector, Pod labels, EndpointSlice, readiness |
 Resource bị xóa ngoài dự kiến sau GitOps sync | Prune ownership/inventory hoặc thay ID trong overlay | Review diff/prune plan, GitOps logs, namespace và owner |

### Cần phân biệt nguyên nhân Kubernetes với nguyên nhân app

Khi Pod có đủ biến môi trường nhưng ứng dụng vẫn dùng cấu hình cũ, vấn đề có thể nằm trong **ứng dụng cache**. Khi ConfigMap hash mới đã render đúng nhưng `kubectl apply` thất bại, nguyên nhân có thể là **RBAC/admission/validation**. Khi Pod mới Pending, cần kiểm tra **scheduling/requests/affinity/PVC** chứ không mặc định sửa generator.

## 19. Bài lab: chứng minh cấu hình đổi kéo theo rollout

Lab chỉ thực hiện trong namespace/cluster **dành riêng cho học tập**, không thay workload production. Để bắt đầu, người học tạo ba tệp `demo-config/kustomization.yaml`, `deployment.yaml`, `app.env` như mục 4, rồi kiểm tra quyền đọc/ghi tại namespace demo.

### Pha A — build ban đầu

```bash
kubectl config current-context
kubectl kustomize ./demo-config

# Chỉ thực thi sau khi cluster/namespace lab và quyền phù hợp đã sẵn sàng.
kubectl apply -k ./demo-config
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get configmaps
```

Ghi lại:

- Tên ConfigMap có suffix được sinh, dữ liệu `REQUEST_TIMEOUT_SECONDS` của nó.
- Tên Deployment sau render: có còn `api-demo` hay bị prefix không?
- Tham chiếu `envFrom.configMapRef.name` bên trong `spec.template`.
- Số Pod Ready và ReplicaSet của Deployment.

### Pha B — thay một giá trị

Sửa file `app.env` từ `REQUEST_TIMEOUT_SECONDS=5` thành `REQUEST_TIMEOUT_SECONDS=8`. Sau đó:

```bash
kubectl kustomize ./demo-config
kubectl diff -k ./demo-config

# Sau khi đọc và chấp nhận diff trong lab:
kubectl apply -k ./demo-config
kubectl -n demo rollout status deployment/api-demo --timeout=180s
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
```

Quan sát tên ConfigMap mới và tham chiếu mới trong Deployment, ReplicaSet thay đổi, Pod mới Ready. Việc này chứng minh cơ chế **ref → Pod template → rollout**. Không sử dụng giá trị biến môi trường để tuyên bố Nginx đã thay đổi hành vi; nó không xử lý hai biến lab theo cách nghiệp vụ.

### Pha C — kiểm tra câu hỏi cleanup

Liệt kê ConfigMap có liên quan, đọc ReplicaSet/Pod cũ và đánh giá có còn tham chiếu tới phiên bản ConfigMap cũ không. **Không cần xóa object cũ** để hoàn thành lab; hãy viết một đề xuất giữ bao nhiêu phiên bản cho rollback và điều kiện dọn.

### Pha D — thử tắt suffix trên môi trường cô lập

Sao lưu trạng thái của lab và thêm `generatorOptions.disableNameSuffixHash: true` vào `kustomization.yaml` trong một bản lab riêng. Build để so sánh:

- ConfigMap chuyển sang tên cố định `api-settings` hay không.
- `envFrom.configMapRef.name` trong Deployment có đổi tên một lần do thay cơ chế không.
- Những lần sửa **data** tiếp theo có còn làm Pod template đổi không.

Nếu không có checksum/template annotation khác, lần sửa data tiếp theo thường **không** tự rollout. Đây là điểm cần nhận diện trước khi chọn tên ổn định cho production.

### Pha E — dọn lab

Chỉ xóa những tài nguyên được tạo cho **lab riêng** khi đã xác nhận không ai khác dùng namespace đó. Nếu namespace được tạo riêng và không có nội dung khác, có thể xóa theo quy trình lab; nếu dùng chung namespace, xóa đúng object/manifest thuộc sở hữu của bạn. Với ConfigMap hash cũ, cần xem danh sách object cụ thể trước khi dọn; không dùng `--all` theo thói quen.

## 20. Runbook khi một thay đổi manifest gây gián đoạn

Giả sử sau khi merge overlay prod, toàn bộ Pod `api-demo` bắt đầu restart hoặc xuất hiện `CreateContainerConfigError`. Quy trình gợi ý:

### Bước 1 — đánh giá tác động

Kiểm tra error rate/latency người dùng, Service/EndpointSlice, replicas Available và Pod Events. Xác định lúc bắt đầu sự cố, Git commit/Helm release và bản cấu hình mới. Nếu ứng dụng còn đang phục vụ từ Pod cũ, tránh xóa Pod hoặc ConfigMap cũ khi chưa cần.

```bash
kubectl -n demo get deployment api-demo
kubectl -n demo get replicasets,pods -l app=api-demo -o wide
kubectl -n demo describe deployment api-demo
kubectl -n demo get events --sort-by=.lastTimestamp
```

### Bước 2 — so sánh desired với actual

- Render **đúng commit và overlay** đã áp dụng. Đối chiếu ConfigMap/Secret name và các ref trong Pod template.
- Kiểm tra object hash mới có tồn tại trong **cùng namespace** không.
- Nếu thiếu key, xem generator input, `behavior: merge/replace`, `envFrom`, `configMapKeyRef` và validation.
- Nếu tên Deployment/Service đổi, kiểm tra `namePrefix`, `nameSuffix`, `namespace`, selector, Ingress/HPA và prune history.
- Nếu app chạy nhưng cấu hình không hiệu lực, kiểm tra env var vs volume, `subPath`, cách reload và readiness.

### Bước 3 — chọn thay đổi nhỏ nhất

- Nếu render có lỗi, **sửa generator/overlay** và triển khai lại cùng cơ chế GitOps; đừng vá hàng loạt object đã sinh bằng tay.
- Nếu ConfigMap cũ đã bị dọn nhưng rollback cần nó, có thể tái render lại **bản nguồn đã pin** trong môi trường được phép để tạo ConfigMap tương ứng trước khi rollback workload.
- Nếu rollout chậm vì capacity/scheduling, xử lý Node/requests/PDB/topology đúng nguyên nhân; đừng xóa ConfigMap chỉ vì Pod Pending.
- Nếu Secret bị lộ, cần quy trình incident security/rotation; không chỉ xóa log hoặc đổi hậu tố hash.
- Nếu một external controller dùng tên ổn định, thiết kế transformer/replacements hoặc cơ chế mapping thay vì giả định tên hash được propagate.

### Bước 4 — xác minh

1. `kubectl kustomize` và diff đúng mong muốn, không còn rename phụ.
2. ConfigMap/Secret theo ref tồn tại và có key hợp lệ.
3. Deployment rollout ổn; Pod mới Ready, không còn `CreateContainerConfigError`.
4. Service có endpoint lành mạnh và request nghiệp vụ/SLO phục hồi.
5. Không có tài nguyên cũ bị prune ngoài ý muốn; rollback vẫn còn đường đi.
6. Git commit/source-of-truth, trạng thái actual và tài liệu incident thống nhất.

## 21. Checklist trước khi merge PR quản lý manifest

- [ ] **Context và scope:** biết rõ cluster/namespace/overlay nào sẽ được áp dụng.
- [ ] **Nguồn cấu hình:** dữ liệu đầu vào có version, review, không chứa secret plaintext trong Git/log.
- [ ] **Deterministic build:** tool version được kiểm soát; hai lần render cùng input cho cùng output.
- [ ] **Object identity:** liệt kê tài nguyên giữ nguyên name và tài nguyên bị rename/namespace move.
- [ ] **Reference integrity:** các `configMapRef`, `secretRef`, volume, HPA, Ingress, CRD và tham chiếu ngoài đều được đối chiếu.
- [ ] **Rollout semantics:** env var hay file? Pod template có đổi? App có reload được không?
- [ ] **Availability:** Deployment strategy, PDB, capacity và readiness cho phép thay Pod đúng SLO.
- [ ] **Storage:** thay đổi không vô tình rename StatefulSet/PVC hoặc phá storage topology.
- [ ] **Security:** RBAC, Secret encryption/rotation, generated output và CI artifact được kiểm soát.
- [ ] **Pruning và rollback:** old generated resources có retention, không bị xóa trước khi Pod cũ hết phụ thuộc.
- [ ] **GitOps ownership:** biết controller nào apply/prune, không tạo vòng drift với thay đổi thủ công.
- [ ] **Validation:** đã chạy build, diff, dry-run nếu phù hợp, test trên staging và có phép đo sau rollout.
- [ ] **Phục hồi:** có commit/artifact trước đó, hiểu bản rollback cần ConfigMap/Secret nào và tiêu chí dừng.

Checklist này không thay thế các rào chắn admission/CI kiểm chứng tự động, nhưng giúp biến một thay đổi `app.env` tưởng như nhỏ thành một rollout có thể dự đoán và khôi phục.

## 22. Những hiểu lầm phổ biến

| Nhận định sai | Giải thích đúng |
|---|---|
 “ConfigMap đổi là Pod tự có env var mới.” | Environment variables không tự cập nhật trong tiến trình đang chạy; thường cần Pod mới. |
 “Tên hash là UID/resourceVersion của ConfigMap.” | Hash suffix là một phần tên do generator sinh; UID/resourceVersion là metadata riêng của Kubernetes. |
 “Kustomize tự thay mọi chuỗi tên resource trong tất cả manifest.” | Transformer chỉ biết những trường/đường tham chiếu được hỗ trợ; custom fields cần xử lý thêm. |
 “Đổi `metadata.name` chỉ là đổi nhãn hiển thị.” | Thường là tạo object mới và xử lý object cũ. |
 “Tắt hash không ảnh hưởng rollout.” | Khi tên ref không đổi, sửa data ConfigMap đơn thuần không làm Pod template đổi. |
 “`immutable: true` đồng nghĩa đã dùng suffix hash.” | Một cái là bất biến theo API; cái kia là quy ước tên được render. |
 “`kubectl apply -k` luôn dọn bản hash cũ.” | Cleanup phụ thuộc inventory/prune/tooling; apply thường không tự xóa phiên bản cũ. |
 “Prune ngay khi ConfigMap mới được tạo là an toàn.” | Pod/ReplicaSet cũ hoặc đường rollback có thể còn phụ thuộc bản cũ. |
 “`helm upgrade` luôn restart Pod khi values đổi.” | Pod template phải thực sự đổi; tên ConfigMap cố định với data đổi có thể không tạo rollout. |
 “`kubectl rollout restart` là nguồn sự thật của cấu hình.” | Restart thủ công không thay thế Git/manifest và lịch sử cấu hình. |
 “Base64 trong Secret đã được mã hóa.” | Base64 là encoding, không phải encryption bảo mật. |
 “Overlay chỉ đổi một biến nên không thể đổi resource identity.” | Prefix, suffix, namespace hoặc patch có thể làm cả identity/selector đổi. |
 “Pod Ready nghĩa là ứng dụng đã dùng đúng config.” | Readiness chỉ phản ánh probe; cần kiểm thử config và nghiệp vụ thật. |

## 23. Câu hỏi tự kiểm tra

**1.** Kustomize sinh `ConfigMap/api-settings-H1`. Sau khi sửa `app.env`, output có `ConfigMap/api-settings-H2` và Deployment tham chiếu H2. Đối tượng nào giữ nguyên định danh?  
**Đáp án:** Deployment vẫn là cùng object nếu tên/namespace/kind không đổi. ConfigMap H2 là object mới; Pod template đổi khiến Deployment tạo ReplicaSet/Pod mới.

**2.** Người vận hành cập nhật `ConfigMap/api-settings` cùng tên, nhưng Pod dùng `envFrom` vẫn có biến cũ. Đây là lỗi Kustomize chắc chắn không?  
**Đáp án:** Không. Biến môi trường trong Pod đang chạy không tự refresh; cần cơ chế restart/rollout hoặc ứng dụng được thiết kế lấy cấu hình theo cách khác.

**3.** Khi nào `disableNameSuffixHash: true` phù hợp?  
**Đáp án:** Khi cần tên ổn định và đã có cơ chế reload/rollout khác, hoặc tham chiếu ngoài không hỗ trợ đổi tên. Phải hiểu trade-off về rollout, rollback và lịch sử.

**4.** CRD `Widget` có trường `spec.configMapName: api-settings`. Vì sao Kustomize không chắc tự sửa thành tên hash?  
**Đáp án:** Đây là field tùy biến chưa chắc được name reference transformer biết. Cần render kiểm chứng, dùng replacements/NameReference configuration hoặc thiết kế ref ổn định.

**5.** Một ứng dụng mount ConfigMap bằng `subPath`. Giá trị trong ConfigMap cùng tên đổi, có thể kỳ vọng file trong Pod tự cập nhật không?  
**Đáp án:** Không. Mount qua `subPath` không nhận tự động cập nhật theo cơ chế volume ConfigMap thông thường; cần chiến lược tạo Pod mới/reload phù hợp.

**6.** Tại sao xóa mọi ConfigMap có suffix cũ ngay sau apply là rủi ro?  
**Đáp án:** Pod cũ và khả năng rollback có thể còn cần các object đó; controller khác cũng có thể tham chiếu. Phải kiểm tra ownership, phụ thuộc và retention.

**7.** Helm chart dùng ConfigMap tên cố định. Thêm `checksum/config` vào `Deployment.metadata.annotations` có chắc Pod rollout không?  
**Đáp án:** Không. Phải đặt annotation dưới `spec.template.metadata.annotations` để đổi Pod template và kích hoạt Deployment rollout.

**8.** Sau khi đổi `namePrefix`, Ingress mất backend và HPA không scale. Hướng điều tra?  
**Đáp án:** So sánh manifest render và actual identities, Service/Ingress backend, HPA `scaleTargetRef`, Deployment/Pod labels, selectors; xác định tham chiếu nào chưa được cập nhật.

**9.** Vì sao `managedFields` không thể thay thế Git history khi cần khôi phục cấu hình trước đó?  
**Đáp án:** Nó theo dõi field ownership/manager trong object Kubernetes, không giữ đầy đủ nội dung lịch sử từng bản render hoặc phiên bản nguồn.

**10.** Trong quá trình rotate Secret, pipeline đã log toàn bộ YAML render. Tạo tên Secret mới có đủ xử lý sự cố không?  
**Đáp án:** Không. Cần điều tra lộ bí mật, giới hạn truy cập, revoke/rotate credential theo chính sách, bảo vệ log/artifact và sửa quy trình build.

## 24. Ghi nhớ khi vận hành

- **Nguồn → render → object → Pod → ứng dụng** là chuỗi phải xác minh. Thành công ở một bước không chứng minh các bước sau đã nhận đúng cấu hình.
- **Kustomize generators** giúp tạo ConfigMap/Secret từ nguồn khai báo; suffix hash có thể đổi tên object và được propagate tới những trường tham chiếu mà Kustomize biết trong cùng build.
- **Tên object là một phần danh tính.** Đổi tên/namespace thường tạo một object khác; UID, `resourceVersion` và `generation` phục vụ mục đích riêng, không thay thế lịch sử Git.
- **Rollout phải có nguyên nhân rõ:** hash ref đổi, Pod-template checksum đổi hoặc cơ chế reload được thiết kế. Sửa nội dung ConfigMap cùng tên không tự cập nhật env vars.
- **Pruning là phần của thiết kế**, không phải dọn rác vô điều kiện. Giữ phiên bản cũ đủ lâu để Pod hiện hữu và đường rollback an toàn.
- **Secret cần bảo vệ ở mọi lớp:** source, render, API, log, artifact, quyền đọc, rotation và cách ứng dụng tiêu thụ.
- **Cấu hình bền vững phải reproducible và quan sát được:** build/diff trước apply, kiểm tra identity/ref, readiness, Service và SLO, rồi mới kết thúc change.

### Tài liệu tham khảo chính thức

- [Kubernetes — Declarative Management of Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Organizing Cluster Access Using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Helm — Chart Development Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/)
