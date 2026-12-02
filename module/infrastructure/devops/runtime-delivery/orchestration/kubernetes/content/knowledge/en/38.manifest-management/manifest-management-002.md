# Kiểm tra YAML, schema và chính sách trước khi áp dụng

## 1. Vì sao một manifest "đúng YAML" vẫn có thể làm hỏng workload?

Trong Kubernetes, manifest khai báo **trạng thái mong muốn (desired state)** của các đối tượng như Pod, Deployment, Service, PersistentVolumeClaim (PVC), Role và HorizontalPodAutoscaler (HPA). Sau khi API Server chấp nhận manifest, các controller cố gắng điều hòa cluster để đạt trạng thái đó. Nếu manifest sai, hậu quả có thể là Pod không được schedule, ứng dụng không Ready, Service mất endpoint, container chạy quá quyền hoặc dữ liệu được gắn nhầm volume.

Xét một tệp YAML viết đúng thụt lề và không có lỗi cú pháp:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: payment
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout:1.2.3
```

YAML này có thể được parser đọc, nhưng **`spec.selector.matchLabels.app` khác `spec.template.metadata.labels.app`**. Kubernetes yêu cầu selector của Deployment phải khớp Pod template labels; API Server sẽ từ chối cấu hình như vậy. Đây là lỗi **ràng buộc ngữ nghĩa của resource**, không phải lỗi YAML thuần túy.

Một ví dụ khác là Deployment được API Server chấp nhận nhưng Pod có `readinessProbe` sai đường dẫn. Khi đó việc `apply` có thể thành công, song Pod sẽ không được đưa vào các endpoint sẵn sàng của Service. Vì vậy, kiểm tra manifest cần đi qua nhiều tầng, không chỉ một lệnh linter.

Trong chương **Quản lý manifest** thuộc mô-đun điều phối Kubernetes, mục tiêu bài này là thiết kế **cổng kiểm tra trước khi áp dụng**: cú pháp YAML, cấu trúc/schema Kubernetes, tính tương thích với cluster đích, chính sách bảo mật/vận hành, diff và chấp thuận thay đổi. Đây là bước thiết yếu để triển khai Pod, Deployment, Service, storage, RBAC và autoscaling an toàn.

**Sau bài học, bạn có thể:**

1. Phân biệt lint YAML, xác thực Kubernetes schema, admission policy và kiểm chứng hoạt động.
2. Kiểm tra manifest được render từ Helm/Kustomize trước khi đưa tới API Server.
3. Sử dụng `kubectl explain`, `--validate=strict`, `--dry-run=client`, `--dry-run=server` và `kubectl diff` đúng giới hạn.
4. Thiết kế policy-as-code cho quyền tối thiểu, bảo mật Pod, image, tài nguyên, networking và thay đổi nhạy cảm.
5. Thiết lập luồng CI/GitOps có chặn lỗi, review diff, tách quyền và kiểm chứng sau triển khai.

## 2. Bốn cấp độ kiểm tra manifest

```mermaid
flowchart TD
    SRC["Git / Helm / Kustomize<br/>Nguồn cấu hình"] --> RENDER["Render manifest cuối cùng"]
    RENDER --> YAML["1. YAML syntax + lint"]
    YAML --> SCHEMA["2. Kubernetes schema / API version"]
    SCHEMA --> POLICY["3. Policy / security / vận hành"]
    POLICY --> SERVER["4. Server-side dry-run<br/>vào cluster đích"]
    SERVER --> DIFF["Review diff + phê duyệt"]
    DIFF --> APPLY["Áp dụng theo quy trình"]
    APPLY --> VERIFY["Đọc status, Event, rollout<br/>và SLI ứng dụng"]
```

| Tầng | Câu hỏi chính | Điều chưa được bảo đảm |
| --- | --- | --- |
| **1. YAML syntax/lint** | Tệp có parse được không? Có lỗi thụt lề, trùng khóa, cách viết gây hiểu lầm không? | `kind` hoặc field có thuộc Kubernetes API không |
| **2. Schema/API** | `apiVersion`, `kind`, field và kiểu dữ liệu có hợp lệ với version đích không? | Hành vi của controller, quyền, policy và sức khỏe hạ tầng |
| **3. Policy** | Có đáp ứng yêu cầu bảo mật/vận hành của tổ chức không? | Pod thật sự chạy và ứng dụng phục vụ đúng |
| **4. Server-side dry-run** | API Server của cluster đích có thể nhận request mà không lưu object không? | Scheduler, kubelet, CSI, CNI và ứng dụng thực hiện thành công |

Sau bốn tầng vẫn cần **`kubectl diff` + phê duyệt** và **xác minh sau apply**. Không có công cụ đơn lẻ nào chứng minh toàn bộ chuỗi từ manifest tới tác động người dùng.

### 2.1. Phân biệt "hợp lệ" và "an toàn"

Một Pod dùng image tag `latest` có thể vượt schema. Một Deployment không có `resources.requests` đôi khi vẫn được admission cho phép. Một Service kiểu `LoadBalancer` hợp lệ về API có thể tạo endpoint mạng công khai không mong muốn, tùy nền tảng. **Policy nội bộ** cần bổ sung quy định an toàn mà schema chung không thể quyết định.

Ngược lại, policy không thay thế validation: quy tắc cấm chạy root không sửa được field sai tên hoặc `apiVersion` đã bị loại bỏ.

## 3. Kiểm tra YAML ở cấp cú pháp và cách biểu diễn dữ liệu

### 3.1. Thụt lề, dấu cách và cấu trúc

YAML biểu diễn cấu trúc bằng khoảng trắng; thụt lề sai có thể làm field rơi sang cấp khác hoặc khiến parser thất bại:

```yaml
# Sai ý định: ports nằm ngang cấp với spec thay vì trong container.
apiVersion: v1
kind: Pod
metadata:
  name: api-example
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
  ports:
    - containerPort: 8080
```

Phần `spec.ports` không phải field hợp lệ của Pod spec. YAML parser có thể vẫn đọc được cấu trúc, nhưng Kubernetes schema sẽ phát hiện field lạ khi strict validation được thực thi.

Cấu trúc đúng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
      ports:
        - containerPort: 8080
```

Nên dùng **spaces**, không dùng tab để thụt lề; nhất quán thường là hai spaces mỗi cấp. Với danh sách, dấu `-` là phần của cấu trúc, không thể tự động căn theo cảm quan mà bỏ qua cấp cha.

### 3.2. Những bẫy YAML phổ biến

| Bẫy | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Trùng khóa mapping** | Hai `image:` hoặc hai `spec:` cùng cấp | Bật rule phát hiện duplicate keys; không tin parser sẽ báo |
| **Kiểu scalar không như mong đợi** | `replicas: "3"` là string thay vì số | Dùng kiểu theo schema, ví dụ `replicas: 3` |
| **Boolean và số mơ hồ** | `on`/`yes`/`012` được các parser YAML version diễn giải khác nhau | Chủ động quote khi cần string, tránh các dạng số nhập nhằng |
| **Dấu hai chấm hoặc `#`** | Một chuỗi không quote bị hiểu thành mapping/comment | Quote chuỗi có ký tự đặc biệt khi cần |
| **Sai block scalar** | Dùng `|` cho script nhưng thụt lề không đúng | Lint và kiểm tra nội dung sau render |
| **Multi-document** | Quên `---` khi ghép hai resource | Tách document chính xác và validate từng object |
| **Template chưa render** | `{{ .Values.image }}` còn trong file | Render Helm/Kustomize trước khi gửi tới API |

YAML 1.1 và YAML 1.2 có cách hiểu một số scalar khác nhau. Vì các thư viện parser và Kubernetes có lịch sử tương thích riêng, lựa chọn an toàn là **viết giá trị rõ kiểu** và xác minh kết quả cuối. Không dựa vào việc `on`/`yes` chắc chắn được đọc là string hoặc boolean ở mọi công cụ.

### 3.3. Linter không biết đầy đủ semantics Kubernetes

Có thể dùng `yamllint` trong CI, với rule về indentation, trailing spaces, document start và duplicate keys:

```bash
# yamllint là công cụ ngoài Kubernetes, cần cài và cấu hình trước.
yamllint manifests/
```

Kết quả lint thành công chỉ cho thấy tài liệu phù hợp **các rule đã bật**, không đảm bảo resource tồn tại trong Kubernetes API hoặc an toàn theo policy. Một số Helm template chứa cú pháp chưa phải YAML trước khi render; cần lint template bằng công cụ riêng và lint **output YAML cuối cùng**.

## 4. Kiểm tra `apiVersion`, `kind` và Kubernetes schema

### 4.1. GVK và schema của resource

Kubernetes định danh loại resource bằng **Group, Version, Kind (GVK)**. Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
```

Deployment dùng API group `apps` và version `v1`. Còn Service core API có `apiVersion: v1`. Một Kind có thể có nhiều phiên bản từng được phục vụ trong quá khứ; version bị loại bỏ ở cluster đích sẽ làm apply thất bại dù YAML syntactically hợp lệ.

**Không tự đoán API version từ tên resource hoặc từ bản YAML cũ.** Truy vấn discovery của cluster đích:

```bash
kubectl --context staging api-versions
kubectl --context staging api-resources
kubectl --context staging explain deployment
kubectl --context staging explain deployment.spec.template.spec \
  --api-version=apps/v1
```

`kubectl explain` sử dụng schema được API Server công bố; tùy cluster, tài liệu/schema của CRD có thể khác builtin resource. Với resource kiểu mới hoặc policy extension, cần bảo đảm CRD/operator đã được cài và hỗ trợ đúng version ở đích.

### 4.2. Schema kiểm tra được những gì?

Schema có thể mô tả:

- Tên field, loại dữ liệu, tính bắt buộc và cấu trúc object/list.
- Một số giá trị enum, kiểu số, kiểu chuỗi, pattern hoặc ràng buộc định nghĩa bởi OpenAPI/CEL khi được hỗ trợ.
- Cấu trúc của built-in resource hoặc CRD với `openAPIV3Schema`.

Một số quy tắc ngữ nghĩa khác được kiểm tra ở logic validation/admission của API Server hoặc controller, không chỉ trong JSON Schema đơn giản. Ví dụ Deployment selector/template label mismatch sẽ bị validation của resource kiểm tra. Một số manifest đã qua schema nhưng vẫn không thể schedule do thiếu CPU hay PVC.

**Cẩn trọng với strict validation:** Khi phía client và server hỗ trợ field validation, `--validate=strict` có thể từ chối field lạ/duplicate fields thay vì im lặng bỏ qua. Khả năng phát hiện và cách hoạt động phụ thuộc phiên bản `kubectl`/API Server và CRD schema. Lệnh linter thứ ba cũng có thể dùng schema khác phiên bản cluster đích.

### 4.3. Thử validate bằng `kubectl`

```bash
# Không ghi object; kiểm tra manifest bằng kubectl và schema.
kubectl --context staging -n shop-test \
  apply --dry-run=client --validate=strict -f rendered.yaml

# Đưa request tới API Server; không persist object.
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

Yêu cầu thực tế: `rendered.yaml` đã tồn tại; namespace `shop-test` và những dependency đã cần cho test phải được chuẩn bị theo quy trình. Quyền RBAC của người dùng CI cần đủ để thực hiện loại request được kiểm tra; `Forbidden` từ RBAC của tài khoản kiểm thử không đồng nghĩa manifest sai syntax.

**Giới hạn:** `--dry-run=client` chủ yếu xử lý manifest phía client và có thể phụ thuộc schema/discovery từ server; không mô phỏng mọi admission/controller. `--dry-run=server` chạy nhiều bước API validation/admission gần với apply thật hơn, nhưng **không lưu thay đổi** và không kích hoạt đầy đủ vòng đời Controller → Scheduler → Kubelet → CSI/CNI → Application.

## 5. Server-side dry-run và giới hạn quan trọng

### 5.1. Điều gì diễn ra?

`--dry-run=server` gửi một request thử tới API Server, với cơ chế dry-run cho thao tác ghi. Kubernetes có thể thực hiện defaulting, validation, admission và trả về đối tượng kết quả **mà không lưu object vào etcd**.

Điều này giúp phát hiện:

- API version/Kind không được server hỗ trợ.
- Field và kiểu dữ liệu không hợp lệ.
- Ràng buộc ở lớp API resource validation.
- Từ chối do RBAC hoặc admission policy phù hợp.
- Một số thay đổi do mutating admission trước khi object được trả về.

Nhưng không đảm bảo:

- Image tồn tại, pull được hoặc container khởi động.
- Node có đủ `allocatable` để Pod được schedule.
- PVC sẽ `Bound`, CSI attach/mount thành công và dữ liệu không hỏng.
- Service/Ingress hoạt động, DNS và NetworkPolicy có kết quả như mong đợi.
- Probe, HPA, CronJob, operator hoặc ứng dụng hội tụ sau khi apply thật.

### 5.2. Admission webhook và side effects

Một validating/mutating webhook được gọi trong dry-run phải khai báo thuộc tính side effects tương thích với dry-run, ví dụ `None` hoặc `NoneOnDryRun` theo API admissionregistration. Nếu webhook có side effects không thể bảo đảm an toàn, API Server có thể từ chối dry-run cho request đó.

**Không "sửa" lỗi dry-run bằng cách đổi bừa `sideEffects` của webhook.** Field đó phải phản ánh đúng hành vi thực của webhook; khai báo sai có thể gây side effects ngoài ý muốn trong các request thử.

Ngoài ra, dry-run có thể vẫn tạo tải cho API Server và gọi admission webhook; vì vậy chỉ chạy với scope phù hợp, không bắn hàng nghìn request lớn trong cluster production để thử một ý tưởng chưa được phê duyệt.

### 5.3. Khác biệt giữa staging và production

`--dry-run=server` trên staging chứng minh **cluster staging với admission/CRD/schema tại thời điểm đó** chấp nhận manifest. Nó không thể chứng minh production có cùng version, policy, quota, webhook hoặc cấu hình feature gate.

Để giảm sai lệch:

1. Đồng bộ version và những admission/CRD/policy quan trọng giữa môi trường.
2. Ghi thông tin context/namespace/API version trong pipeline.
3. Với production, cân nhắc cổng kiểm tra riêng trên endpoint production bằng danh tính CI giới hạn **theo quy trình được phép**, chỉ khi không lộ dữ liệu và không gây tải/side effects ngoài dự kiến.
4. Đánh dấu `NOT_VERIFIED` nếu một kiểm tra không thể chạy vì khác biệt môi trường; không tự chuyển sang `PASS`.

## 6. Render Helm và Kustomize trước khi kiểm tra

### 6.1. Vì sao phải kiểm tra bản cuối?

Một repo có thể chứa `values.yaml`, chart templates, base/overlay Kustomize và patches. Tệp nguồn chưa phải manifest mà API Server nhìn thấy. **Đối tượng sau render** mới là thứ phải được lint, kiểm tra schema và policy.

Ví dụ quy trình với Helm:

```bash
# Các lệnh sau chỉ kiểm tra/chart render, không install release.
helm lint charts/checkout \
  --values environments/staging/values.yaml

helm template checkout charts/checkout \
  --namespace shop-test \
  --values environments/staging/values.yaml \
  > rendered.yaml

yamllint rendered.yaml
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

**Chú ý:** `helm template` chỉ render cục bộ các template và giá trị; một số chart dùng `lookup` hoặc phụ thuộc khả năng API của cluster nên hành vi khi render offline có thể khác khi install/upgrade thật. Ngoài ra, Helm hooks và lifecycle không nhất thiết được tái hiện bằng `kubectl apply` từng tài liệu render. Hãy bổ sung bài test Helm release trong staging nếu quy trình deploy dùng Helm.

Ví dụ Kustomize:

```bash
kubectl kustomize environments/staging > rendered.yaml
yamllint rendered.yaml
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

`kubectl kustomize` dựng kết quả từ overlay; nếu namespace được chỉ định trong YAML hoặc overlay, option `-n shop-test` ở lệnh apply không ghi đè namespace đã có sẵn trong object. Kiểm tra namespace thực tế trên từng tài nguyên.

### 6.2. Kiểm tra đa môi trường

Một chart có thể hợp lệ ở staging nhưng ở production sinh ra:

- `replicas: 0` do values sai.
- Image tag bị thay bằng giá trị không tồn tại.
- Service `type: LoadBalancer` thay cho `ClusterIP` ngoài ý muốn.
- PVC `storageClassName` hoặc `volumeMounts` khác với môi trường kiểm chứng.
- Ingress host/TLS Secret nhầm namespace.
- Namespace hoặc RoleBinding trỏ nhầm service account.

Nên render và validate **mỗi overlay/value set được triển khai**, lưu checksum hoặc artifact của bản render để review chính xác thứ sẽ apply.

## 7. Policy-as-code: kiểm tra yêu cầu vượt ngoài schema

### 7.1. Những chính sách nên có

| Nhóm policy | Quy tắc ví dụ | Tác động nếu bỏ qua |
| --- | --- | --- |
| **Image provenance** | Chỉ registry được duyệt; sử dụng digest/immutable tag và chữ ký khi tổ chức yêu cầu | Supply-chain risk, image thay đổi không kiểm soát |
| **Pod privilege** | Không privileged, hạn chế root/hostNetwork/hostPath, drop capabilities | Pod có thể tác động host/cluster |
| **ServiceAccount/RBAC** | Quyền tối thiểu, tránh `cluster-admin` và wildcard permissions | Bề mặt tấn công rộng |
| **Resource governance** | Requests/limits phù hợp, quota, PDB với workload cần HA | Pending Pod, eviction, tranh chấp tài nguyên |
| **Network exposure** | Không public LoadBalancer/Ingress khi chưa được duyệt; NetworkPolicy | Dịch vụ bị phơi ngoài ý muốn |
| **Storage** | PVC có storage class, access mode và backup policy phù hợp | Mất dữ liệu hoặc dùng sai backend |
| **Metadata/ownership** | Labels owner/team/environment, version và đường liên hệ | Khó truy vết/khắc phục sự cố |
| **Immutable deployment** | Manifest/image commit có thể truy nguyên; thay đổi qua PR | Drift, thay đổi không có lịch sử |
| **Secret hygiene** | Không hardcode credential vào YAML/ConfigMap, dùng Secret/external manager | Lộ thông tin bí mật vào Git/CI logs |

**Policy phải theo ngữ cảnh.** Ví dụ không phải mọi workload đều cần PDB, không phải mọi Pod đều có thể chạy `readOnlyRootFilesystem: true` nếu không cấp volume ghi phù hợp; ép một giá trị duy nhất lên mọi hệ thống có thể gây lỗi không cần thiết.

### 7.2. Các nơi thực thi policy

1. **CI trước khi gửi API:** công cụ policy-as-code như Conftest/OPA, Kyverno CLI hoặc công cụ tương đương có thể kiểm tra các tệp manifest đã render.
2. **Admission tại cluster:** Pod Security Admission, validating/mutating webhook, Kyverno, Gatekeeper hoặc ValidatingAdmissionPolicy khi được hỗ trợ.
3. **Audit/giám sát sau triển khai:** tìm drift, tài nguyên không phù hợp, đối tượng được tạo ngoài pipeline.

Kiểm tra ở CI giúp phát hiện lỗi sớm, nhưng không thay thế admission vì người dùng/automation khác có thể ghi trực tiếp vào API. Admission giúp cưỡng chế với request mới/cập nhật, nhưng không tự sửa mọi tài nguyên đã tồn tại hoặc ngăn mọi tác động runtime.

## 8. Ví dụ chính sách Pod Security Admission

Kubernetes có cơ chế **Pod Security Admission (PSA)** để áp mức bảo mật Pod theo nhãn của namespace. Ví dụ namespace kiểm chứng áp profile Restricted:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-test
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

**Lưu ý:** Đây là cấu hình chính sách có tác dụng khi được áp dụng lên namespace; không chạy trên namespace đang dùng bởi workload cũ khi chưa đánh giá compatibility. PSA thường chỉ kiểm tra những trường trong Pod/Pod template theo Pod Security Standards; nó không xác minh image provenance, NetworkPolicy hoặc RBAC.

Ba chế độ có ý nghĩa khác nhau:

- **`enforce`:** từ chối Pod vi phạm theo chính sách tương ứng.
- **`warn`:** cảnh báo client khi thao tác tạo/cập nhật vi phạm.
- **`audit`:** ghi annotation/metadata kiểm toán cho sự kiện liên quan theo cơ chế hệ thống.

Có thể dùng nhãn `pod-security.kubernetes.io/enforce-version` (và version cho warn/audit) để ghim phiên bản policy tương thích với cluster. Không tự giả định profile Restricted của mọi phiên bản Kubernetes là giống nhau; xem Pod Security Standards của version đích.

### 8.1. Một Pod template hướng đến profile Restricted

Ví dụ Deployment trong namespace `shop-test`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.test/checkout:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
```

**Đây là manifest minh họa**, không tự chạy được nếu image thử nghiệm không tồn tại hoặc không hỗ trợ chạy UID 10001, cổng 8080, endpoint `/healthz` và `/readyz`. Cần dùng image đã kiểm thử và có thể ghim bằng digest. Pod chỉ được xem là sẵn sàng sau kiểm chứng thật về startup, readiness, logs và Service traffic.

Những điều ví dụ này thể hiện:

- `runAsNonRoot`, `seccompProfile`, drop capabilities và `allowPrivilegeEscalation: false` giảm quyền container.
- `readOnlyRootFilesystem` bảo vệ root filesystem; `emptyDir` ở `/tmp` cho phép ghi file tạm **trong vòng đời Pod**.
- `automountServiceAccountToken: false` thích hợp nếu ứng dụng không cần gọi Kubernetes API; ứng dụng cần API token phải sử dụng cơ chế cấp quyền phù hợp.
- Requests/limits và probes giúp scheduler/kubelet vận hành, nhưng không là chứng cứ bảo mật duy nhất.
- Các volume `emptyDir` và image vẫn phải tuân theo chính sách của tổ chức; PSA Restricted không đồng nghĩa không còn rủi ro truy cập network hoặc data.

### 8.2. Phân biệt profile và policy bổ sung

Pod Security Standards có các mức `Privileged`, `Baseline` và `Restricted`. `Restricted` có nhiều ràng buộc hơn `Baseline`. Có những workload hạ tầng như CNI, CSI hoặc node agents cần quyền đặc biệt; không ép chúng vào namespace Restricted nếu chưa có thiết kế ngoại lệ rõ ràng.

Việc áp dụng PSA cần kế hoạch migration và thử `warn`/`audit` trước khi chuyển `enforce` ở namespace hiện hữu, để không làm gián đoạn Deployment khi Pod mới bị từ chối.

## 9. Kyverno, Gatekeeper, OPA và ValidatingAdmissionPolicy

PSA kiểm tra nhóm quy tắc Pod Security Standards. Các chính sách nội bộ như "không dùng image `latest`", "phải có label owner" hoặc "cấm Service public nếu không có annotation được duyệt" thường cần cơ chế mở rộng.

| Cơ chế | Môi trường thực thi | Điểm cần lưu ý |
| --- | --- | --- |
| **OPA/Conftest** | CLI/CI kiểm tra input YAML/JSON | Chỉ kiểm tra những rule đã định nghĩa và dữ liệu đầu vào được cấp |
| **Kyverno CLI + Kyverno admission** | CI và cluster theo phiên bản hỗ trợ | Policy format và behavior phụ thuộc version; dùng test chính sách |
| **OPA Gatekeeper** | Admission/audit với ConstraintTemplate/Constraint | Cần CRD/controller và policy được quản trị |
| **ValidatingAdmissionPolicy** | Kubernetes API với biểu thức CEL khi cluster hỗ trợ | Chỉ đáp ứng khả năng validation được API hỗ trợ; cần binding/params phù hợp |
| **Custom admission webhook** | Dịch vụ được API Server gọi | Phải vận hành TLS, timeout, availability, `failurePolicy` |

**Không có mặc định rằng cluster đã cài Kyverno/Gatekeeper.** Kiểm tra addon/operator thực tế trước khi áp chính sách kiểu đó. Với webhook, `failurePolicy: Fail` giúp chặn request khi webhook không thể kiểm tra nhưng có thể ảnh hưởng availability; `Ignore` tăng khả năng qua lỗi nhưng có nguy cơ bỏ kiểm soát. Quyết định này cần được đánh giá theo mức độ rủi ro và SLO.

### 9.1. Ví dụ một quy tắc kiểm tra ở mức khái niệm

Chính sách "Deployment phải có requests/limits" có thể được mô tả:

```text
INPUT: resource (Deployment, StatefulSet, DaemonSet, Job ...)
FOR EACH app container:
  REQUIRE resources.requests.cpu, resources.requests.memory
  REQUIRE resources.limits.cpu, resources.limits.memory
  CHECK requests <= limits khi cùng tài nguyên có thể so sánh
  REPORT path tới container vi phạm
EXEMPTIONS:
  chỉ workload được phê duyệt, có lý do và thời hạn
```

Đây là **pseudocode policy**, không phải Rego/CEL/YAML có thể áp trực tiếp. Khi triển khai thật, phải xét init containers, pod overhead, sidecar, LimitRange defaults, ephemeral storage, extended resources và policy đặc thù theo workload.

**Mục tiêu:** rule phải có **test cases** ít nhất: đối tượng hợp lệ, thiếu request, sai kiểu, ngoại lệ hợp lệ và resource không thuộc scope. Một policy viết sai có thể từ chối toàn bộ deployment hoặc cho qua mọi vi phạm.

## 10. Kiểm tra bảo mật Secret và RBAC trước khi apply

### 10.1. Secret trong manifest

Không đưa literal password, access token, private key hoặc credential vào repository như text thuần. **Kubernetes Secret không tự mã hóa chỉ vì field `data` dùng Base64**; dữ liệu được mã hóa ở nơi lưu trữ hay không còn phụ thuộc cấu hình cluster và hạ tầng.

Trong CI cần kiểm tra:

- Các trường dễ lộ: `env.value`, command arguments, ConfigMap, annotation, Helm values, manifest render, log pipeline.
- Secret chỉ được tham chiếu bằng tên/key khi phù hợp, hoặc dùng cơ chế external secret manager/sealed/encrypted secrets do tổ chức phê duyệt.
- Quyền ServiceAccount đọc Secret có bị cấp quá rộng không?
- Namespace và tên Secret có đúng môi trường không?
- Không lưu artifact `rendered.yaml` chứa dữ liệu nhạy cảm ở kho lưu trữ không được phân quyền.

Ví dụ tham chiếu Secret theo tên/key, **không có giá trị**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: password
```

Đoạn này là một phần của `containers[].env`, không phải manifest hoàn chỉnh. `dry-run=server` không đảm bảo Secret được cấp đúng key hoặc credential sẽ hợp lệ khi ứng dụng thực chạy; cần kiểm chứng trong staging có Secret test.

### 10.2. Kiểm tra Role/RoleBinding trước khi cấp quyền

Ví dụ một Role đọc Pod trong namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: shop-test
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-binding
  namespace: shop-test
subjects:
  - kind: ServiceAccount
    name: checkout-reader
    namespace: shop-test
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Đây là ví dụ quyền tương đối hẹp nhưng yêu cầu ServiceAccount `checkout-reader` tồn tại. Nếu ứng dụng chỉ cần `get` một Pod cụ thể, có thể cần rule hẹp hơn và cân nhắc `resourceNames` trong ngữ cảnh thích hợp. `list/watch` có thể cho phép đọc thông tin nhiều Pod trong namespace; không cấp vì tiện khi ứng dụng không cần.

Kiểm tra authorization bằng quyền impersonation phù hợp:

```bash
kubectl --context staging auth can-i list pods \
  --as=system:serviceaccount:shop-test:checkout-reader \
  -n shop-test

kubectl --context staging auth can-i delete secrets \
  --as=system:serviceaccount:shop-test:checkout-reader \
  -n shop-test
```

Lệnh `auth can-i` với `--as` yêu cầu danh tính người chạy được phép impersonate; lỗi thiếu quyền impersonate **khác** câu trả lời `no` của ServiceAccount đích. Nó chỉ kiểm tra quyết định authorization, không chứng minh container thực tế đã sử dụng đúng ServiceAccount.

## 11. Kiểm tra phụ thuộc giữa các manifest

Nhiều tài nguyên hợp lệ riêng lẻ nhưng kết hợp với nhau vẫn lỗi:

| Mối quan hệ | Kiểm tra cần làm | Dấu hiệu hậu apply nếu sai |
| --- | --- | --- |
| Service selector ↔ Pod labels | `spec.selector` khớp labels của Pod template | Service không có endpoint Ready |
| Deployment selector ↔ template labels | Selector là tập nhãn có thể chọn Pod template | API từ chối Deployment hoặc controller không quản lý đúng |
| HPA ↔ scale target | `scaleTargetRef` đúng tên, kind, namespace | HPA không lấy được scale target |
| Ingress/Gateway ↔ Service | Backend service/port tồn tại, TLS host/secret đúng | 404/503, TLS error |
| Pod ↔ ConfigMap/Secret | Namespace, key, required/optional đúng | `CreateContainerConfigError` hoặc startup lỗi |
| Pod ↔ PVC/StorageClass | claimName, accessMode, topology, storageClass phù hợp | `Pending`, `FailedMount` |
| ServiceAccount ↔ RoleBinding | Subject và roleRef đúng namespace/loại | `Forbidden` khi gọi API |
| NetworkPolicy ↔ labels | PodSelector/namespaceSelector đúng đích, ingress/egress | Timeout hoặc kết nối ngoài ý muốn |
| CR ↔ CRD/operator | CRD version được served, controller đã cài | Resource không tạo/reconcile |
| PDB ↔ workload selector | Chọn đúng Pod, đủ replica để evict | Drain bị chặn hoặc bảo vệ sai đối tượng |

Schema thường chỉ nhìn **một resource** trong bối cảnh request; nó không luôn kiểm tra đầy đủ các quan hệ chéo. Server dry-run cũng không thực hiện toàn bộ controller reconciliation, nên cần test kết hợp trên staging.

### 11.1. Ví dụ Service selector sai vẫn hợp lệ API

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: shop-test
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Service này có thể vượt schema/admission dù Deployment thực mang label `app: checkout` hoặc `app.kubernetes.io/name: checkout`. Sau apply, Service có thể không chọn endpoint mong muốn. Cần kiểm tra:

```bash
kubectl --context staging -n shop-test get service checkout -o yaml
kubectl --context staging -n shop-test get pods --show-labels
kubectl --context staging -n shop-test get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
```

Đây là ví dụ cho thấy cần bài test tích hợp **sau apply**. Không nên sửa Service selector trực tiếp ở production khi chưa xác nhận traffic và kế hoạch rollout.

## 12. `kubectl diff`: nhìn trước thay đổi đối với live state

### 12.1. Vì sao cần diff?

Manifest mới hợp lệ nhưng có thể tạo thay đổi nguy hiểm như:

- Giảm replicas từ 4 xuống 0 hoặc bỏ readiness probe.
- Thay Service type từ `ClusterIP` sang `LoadBalancer`.
- Đổi ServiceAccount hoặc cấp thêm quyền qua RoleBinding.
- Thay image digest, PVC reference hoặc storage class.
- Bỏ NetworkPolicy làm mở rộng khả năng kết nối.
- Thay labels khiến Service selector không còn chọn Pod.

Lệnh:

```bash
kubectl --context staging -n shop-test \
  diff -f rendered.yaml
```

`kubectl diff` so sánh trạng thái hiện tại với kết quả mà apply dự kiến tạo ra bằng cơ chế dry-run/server-side logic tùy phiên bản. Output có thể bao gồm defaulted/mutated fields; cần phân biệt biến động thực với nhiễu do format/defaulting.

### 12.2. Mã thoát và ý nghĩa với CI

Thông thường:

| Exit code | Ý nghĩa |
| --- | --- |
| `0` | Không có khác biệt |
| `1` | Có khác biệt |
| `>1` | Lỗi khi tính diff |

**Có khác biệt không phải lệnh lỗi theo nghĩa pipeline phải từ chối**, vì mục đích của pull request chính là thay đổi cấu hình. CI nên lưu diff, yêu cầu review và chỉ chặn khi diff không thể tính hoặc chứa thay đổi bị policy từ chối.

Ví dụ shell minh họa:

```bash
set +e
kubectl --context staging -n shop-test diff -f rendered.yaml
rc=$?
set -e

if [ "$rc" -eq 0 ]; then
  echo "No live change"
elif [ "$rc" -eq 1 ]; then
  echo "Diff found; review is required"
else
  echo "kubectl diff failed with exit code $rc" >&2
  exit "$rc"
fi
```

Đây là phần của script Bash, không phải cú pháp PowerShell. Output diff có thể chứa ConfigMap, Secret reference hoặc dữ liệu có tính nhạy cảm; kiểm soát nơi lưu CI artifacts và người xem. Không in trực tiếp Secret value để review.

### 12.3. Drift và field ownership

Live state có thể khác Git do:

- Controller thêm labels/annotations/status hoặc defaulting.
- HPA chỉnh `spec.replicas` của Deployment.
- Operator/MutatingWebhook thay field do hệ thống sở hữu.
- Người vận hành chỉnh trực tiếp bằng `kubectl edit`, `patch` hoặc công cụ khác.

Với **client-side apply**, annotation `kubectl.kubernetes.io/last-applied-configuration` thường được dùng để tính bản vá ba chiều. Với **server-side apply (SSA)**, API Server theo dõi field ownership qua `metadata.managedFields`; hai manager cùng ghi một field có thể phát sinh conflict.

Một lệnh tham khảo:

```bash
kubectl --context staging -n shop-test \
  apply --server-side \
  --field-manager=gitops-checkout \
  --dry-run=server \
  -f rendered.yaml
```

**Không tự thêm `--force-conflicts`** để ép quyền quản lý field khi chưa xem nguyên nhân và tác động. Có thể làm mất ý định của HPA hoặc controller khác. Trước thay đổi, xác định **ai là chủ sở hữu của từng trường** và cơ chế áp dụng chính thức của tổ chức.

## 13. Kiểm tra theo vòng đời môi trường và GitOps

### 13.1. Luồng chuẩn cho một thay đổi

```mermaid
flowchart TD
  PR["Pull request / change request"] --> SRC["Review nguồn + threat model"]
  SRC --> RENDER["Render mỗi environment"]
  RENDER --> LINT["YAML lint + schema + policy"]
  LINT --> DRY["Dry-run server tại cluster kiểm chứng"]
  DRY --> DIFF["Diff live state + review"]
  DIFF --> TEST["Tích hợp trong staging<br/>rollout, Service, PVC, HPA"]
  TEST --> APPROVE{"Quality & security gates đạt?"}
  APPROVE -->|Không| FIX["Sửa manifest và chạy lại"]
  FIX --> RENDER
  APPROVE -->|Có| PROD["Phê duyệt và triển khai có kiểm soát"]
  PROD --> OBS["Verify trạng thái, Event, metrics, SLI"]
```

Với GitOps, controller có thể tự apply khi commit được merge. Bởi vậy **pre-merge gate** phải đủ mạnh để tránh đưa manifest sai vào nhánh mà GitOps đang theo dõi. Một số tổ chức dùng promotion theo branch/tag, môi trường staging trước production, manual approval hoặc progressive delivery; lựa chọn phụ thuộc rủi ro.

### 13.2. Tách quyền CI và triển khai

Nên có vai trò khác nhau:

| Vai trò | Quyền lý tưởng |
| --- | --- |
| Lint/Schema CI | Chỉ đọc repo, schema hoặc discovery cần thiết |
| Server dry-run CI | Quyền request/admission đủ để kiểm chứng trên môi trường kiểm thử, không sở hữu secret production |
| Diff/Reviewer | Quyền đọc những resource trong phạm vi review, không có quyền sửa bừa |
| Deployment controller | Quyền thay đúng resources/namespace được quản lý |
| Security approver | Quyền phê duyệt policy exception, không nhất thiết là người deploy |

Lưu ý Kubernetes RBAC không có một quyền "dry-run-only" phổ quát cho mọi resource/verb như một bảo đảm tự động. Request dry-run có thể cần quyền `create`/`patch`/`update` tương ứng; vì vậy không cấp quyền write vào production chỉ để chạy dry-run nếu không có lớp kiểm soát bổ sung. Ưu tiên staging/cluster kiểm chứng và cơ chế môi trường riêng.

### 13.3. Tránh thay đổi ngoài quy trình

Không đặt lệnh `kubectl apply` thật trong job chỉ có nhiệm vụ lint/dry-run. Không cho pipeline nhận cluster context từ biến tùy ý chưa kiểm soát; kiểm tra explicit context, namespace, commit và artifact. Giới hạn quyền GitHub/GitLab runner, CI secrets và log retention theo chính sách an ninh.

Nếu có thao tác khẩn cấp ngoài GitOps, cần ghi nhận quyết định, đưa thay đổi trở lại Git và xử lý drift để controller không tự đảo ngược thao tác vào thời điểm không mong muốn.

## 14. Ví dụ bộ lệnh preflight có kiểm soát

Ví dụ giả định:

- Source là Kustomize overlay `environments/staging`.
- Namespace `shop-test` đã tồn tại trong cluster staging.
- Máy chạy có `kubectl`, `yamllint` và kubeconfig đúng quyền.
- File đầu ra `rendered.yaml` chỉ chứa manifest kiểm thử, không chứa Secret value.

```bash
#!/usr/bin/env bash
set -euo pipefail

CONTEXT="staging"
NAMESPACE="shop-test"
OUTPUT="rendered.yaml"

# 1. Render đúng overlay.
kubectl kustomize environments/staging > "$OUTPUT"

# 2. YAML lint; công cụ cần được cài từ trước.
yamllint "$OUTPUT"

# 3. Chỉ ra server đang được dùng.
kubectl --context "$CONTEXT" get --raw='/version'

# 4. Kiểm tra với API Server, không lưu object.
kubectl --context "$CONTEXT" -n "$NAMESPACE" \
  apply --dry-run=server --validate=strict -f "$OUTPUT"

# 5. Đọc thay đổi dự kiến. Diff có thể trả 1 nếu có thay đổi.
set +e
kubectl --context "$CONTEXT" -n "$NAMESPACE" diff -f "$OUTPUT"
DIFF_RC=$?
set -e
if [ "$DIFF_RC" -gt 1 ]; then
  echo "Preflight failed: cannot compute kubectl diff" >&2
  exit "$DIFF_RC"
fi

# 6. Không thực hiện apply trong job preflight.
echo "Preflight checks completed; manual/policy review still required."
```

**Điểm quan trọng khi dùng mẫu:**

- `yamllint` và các công cụ ngoài Kubernetes cần có version/config được ghim, tránh kết quả khác nhau giữa runner.
- `kubectl kustomize` trên đúng overlay nhưng nếu nguồn có Secret thuần, file `rendered.yaml` cũng chứa nó; artifact này phải được quản lý an toàn hoặc dùng công cụ không lộ giá trị.
- `--dry-run=server` **không** chứng minh policy offline đã chạy; nếu tổ chức có OPA/Kyverno policy CLI, phải chèn bước kiểm tra policy tương ứng trước server request.
- Sự thay đổi của namespace trong YAML có thể vượt namespace mặc định trên lệnh CLI; nên quét tất cả object đã render và từ chối tài nguyên nằm ngoài allowlist.
- Lệnh `diff` exit 1 khi có thay đổi là điều bình thường; kết quả phải được review thay vì tự động coi luôn đạt.
- CI có thể tạo nhiều tài liệu CRD+CR cùng lúc; API Server dry-run một CR sẽ thất bại nếu CRD của nó chưa được cài ở cluster kiểm chứng. Cần chuẩn bị dependency/đổi thứ tự test ở môi trường test.

### 14.1. Thêm schema kiểm tra offline nếu cần

Công cụ ngoài Kubernetes như `kubeconform` có thể kiểm tra YAML theo JSON Schema trong CI mà không cần quyền truy cập cluster:

```bash
# Công cụ tùy chọn, cần cài và ghim version/schema nguồn đúng đích.
kubeconform -strict -summary rendered.yaml
```

**Giới hạn:** Kubeconform cần schema phù hợp Kubernetes version. CRD tùy biến có thể cần schema bổ sung; resource chưa có schema không nên tự động coi là đạt. Offline schema validation không thay thế API Server admission, webhook, RBAC hoặc trạng thái các resource phụ thuộc.

## 15. Phân tích các lỗi thường gặp qua từng tầng

### 15.1. Tình huống A — YAML có duplicate key

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-config
data:
  MODE: safe
  MODE: debug
```

Hai `MODE` cùng cấp là mơ hồ; một số parser có thể giữ một giá trị, parser khác báo lỗi. **Cần rule duplicate keys** và tránh đưa tệp này tới API dù có parser đọc được. Đây là lỗi cấp YAML/lint trước khi xét Kubernetes.

### 15.2. Tình huống B — Field không có trong schema

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: invalid-pod
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
      port: 8080
```

Field `containers[].port` không đúng API schema; phải dùng `ports: [{containerPort: 8080}]` nếu cần khai báo container port. Lint YAML có thể PASS; strict schema/server validation nên báo field không hợp lệ.

**Lưu ý:** Kubernetes Service có thể nhắm tới numeric `targetPort` dù container không khai báo `containerPort`; khai báo port không tự mở socket. App phải thật sự listen đúng port.

### 15.3. Tình huống C — Schema hợp lệ nhưng policy từ chối

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-debug
  namespace: shop-test
spec:
  containers:
    - name: debug
      image: registry.example.test/debug:1.0
      securityContext:
        privileged: true
```

Trong namespace bật PSA Restricted, request Pod này không đạt chính sách. Điều đó không phải lỗi syntax; nó là **vi phạm policy**, và việc tắt enforce để chạy Pod cần quy trình đánh giá ngoại lệ cụ thể.

### 15.4. Tình huống D — Server dry-run PASS nhưng Service không có endpoint

Deployment/Pod template dùng label `app: checkout`, Service selector lại là `app: orders`. Cả hai resource đều có thể được API chấp nhận nhưng Service không chọn Pod. Sau apply trong staging cần kiểm tra EndpointSlice và thử HTTP request.

### 15.5. Tình huống E — Diff hiển thị HPA-owned replicas

Git muốn set `replicas: 3`, trong khi HPA đã scale live lên 7. Nếu GitOps apply liên tục và cùng quản lý field `replicas`, có thể xảy ra fight hoặc drift. Cần thống nhất ai quản lý `spec.replicas`, xem SSA `managedFields` và chiến lược áp dụng tương thích HPA, không ép `--force-conflicts` để vượt qua conflict không rõ nguyên nhân.

### 15.6. Tình huống F — HPA hợp lệ nhưng metric không sẵn sàng

HPA v2 có `scaleTargetRef` đúng và vượt schema, nhưng metrics adapter không cung cấp dữ liệu. Sau apply HPA có thể không đạt điều kiện scaling. Cần kiểm tra `kubectl describe hpa`, Metrics API, RBAC và metric target thay vì kết luận validator đã bảo đảm autoscaling.

## 16. Checklist review trước khi áp dụng production

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Đã render đúng overlay/chart và commit? | Artifact render có thể truy nguyên, không còn placeholder |
| YAML lint và duplicate keys đã kiểm tra? | Không có lỗi cấu trúc/kiểu mơ hồ |
| `apiVersion`/`kind` có được cluster đích hỗ trợ? | Discovery/schema/version check |
| Schema strict và server-side dry-run đã qua? | Kết quả thực tế theo cluster test, lỗi được giải quyết |
| Dependency CRD/webhook đã sẵn sàng? | Operator và policy versions tương thích |
| Admission/PSA/policy-as-code đã xét? | Không vi phạm hoặc có ngoại lệ được phê duyệt |
| Image có nguồn tin cậy và version truy nguyên? | Registry/digest/scan/signature theo chính sách |
| Pod có quyền tối thiểu? | SecurityContext, RBAC, ServiceAccount được review |
| Secret có bị đưa vào Git hoặc CI artifacts? | Không lộ credential; tham chiếu/secret manager phù hợp |
| Requests/limits, probes và PDB hợp lý? | Phù hợp profile workload và SLO |
| Service/Ingress/NetworkPolicy đúng scope? | Không mở public ngoài ý muốn; selector/port hợp lệ |
| Storage/PVC/backup được kiểm soát? | Không thay volume, quyền hoặc storage class gây mất dữ liệu |
| HPA, operator và field ownership tương thích? | Không tranh chấp với controller đang điều hòa |
| Diff live state đã được review? | Thay đổi về image/replicas/RBAC/Service/volume được hiểu rõ |
| Người review và controller có quyền phù hợp? | Không mặc định `cluster-admin`; approval recorded |
| Có staging integration test và kế hoạch rollback? | Workload Ready, request và dữ liệu kiểm chứng được |
| Có kế hoạch giám sát sau apply? | SLI, Events, rollout, logs, metrics và alert |

## 17. Thực hành trong môi trường kiểm chứng

**Mục tiêu:** Nhận ra từng cấp lỗi mà không làm thay đổi production. Dùng namespace lab có PSA phù hợp, công cụ đã cài và quyền chỉ đọc/kiểm chứng; chỉ `apply` thật với resource giả trong staging sau khi được phép.

**Bài 1 — YAML:** Tạo file thử với duplicate key như `MODE` hoặc sai indentation. Chạy linter, ghi lỗi và sửa. Không dùng file chứa credential thật.

**Bài 2 — Schema:** Đổi `containerPort` thành `port` trong Pod test, chạy `--dry-run=server --validate=strict` và so sánh với lint YAML. Sửa field đúng rồi chạy lại.

**Bài 3 — Policy:** Trong namespace staging bật PSA Restricted, dùng Pod test có `privileged: true`. Quan sát sự khác biệt giữa lỗi schema và admission policy. Sửa Pod theo Restricted (hoặc xử lý ngoại lệ chính thức) thay vì tắt policy tùy tiện.

**Bài 4 — Diff:** Thay image tag test hoặc replicas trong Deployment mẫu và chạy `kubectl diff`. Đọc chính xác trường bị thay, phân biệt thay đổi mong muốn và defaulting/managed fields.

**Bài 5 — Chạy thật trong staging:** Với manifest đã PASS, áp dụng ở namespace lab được cấp phép, theo dõi rollout, Events, readiness, Service EndpointSlice và HTTP test. Sau đó cleanup theo runbook; không xóa PVC hoặc dữ liệu dùng chung.

**Tiêu chí đạt:** Phân loại đúng một lỗi cú pháp, một lỗi schema, một lỗi policy và một lỗi tích hợp chỉ xuất hiện sau apply. Ghi được evidence, cách sửa, giới hạn từng phương pháp kiểm tra và lý do không thể chỉ dựa vào `kubectl apply` trả mã 0.

## 18. Tổng kết

Quản lý manifest Kubernetes an toàn đòi hỏi kiểm tra **từ nguồn khai báo đến trạng thái chạy thực tế**. YAML lint ngăn lỗi cấu trúc; schema và API discovery kiểm tra cấu trúc đối tượng theo version; policy bảo đảm các yêu cầu bảo mật/vận hành; server-side dry-run kiểm tra với API Server và admission của môi trường đích; diff, review và kiểm chứng sau apply bảo vệ khỏi thay đổi ngoài dự kiến và lỗi vận hành không thể phát hiện ở bước tĩnh.

Quy trình lý tưởng là **render → lint → schema → policy → server dry-run → diff/review → apply có kiểm soát → verify**. Mỗi bước có phạm vi và giới hạn riêng. Khi hiểu rõ những ranh giới đó, đội DevOps có thể triển khai và cập nhật Pod, Deployment, Service, PVC, RBAC và HPA theo desired state với khả năng truy vết, hạn chế rủi ro và xử lý sự cố nhanh hơn.
