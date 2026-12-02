# Tích hợp apply hoặc công cụ triển khai vào pipeline với quyền tối thiểu

## 1. Vì sao pipeline triển khai phải được xem là một chủ thể có quyền?

Trong Kubernetes, pipeline CI/CD không chỉ sao chép file YAML. Khi chạy `kubectl apply`, `helm upgrade` hoặc để một GitOps controller đồng bộ manifests, hệ thống đang gửi yêu cầu thay đổi **trạng thái mong muốn** đến API server. Các controller sau đó tạo Pod, cập nhật Deployment, nối Service, cấp volume và duy trì workload theo khai báo. Vì vậy, credential của pipeline có thể trở thành một đường truy cập rất mạnh vào cluster.

Một lỗi thường gặp là cấp kubeconfig của quản trị viên `cluster-admin` cho runner vì “dễ triển khai”. Khi runner, repository, dependency hoặc token bị chiếm quyền, bên tấn công có thể sửa tài nguyên ngoài phạm vi ứng dụng, đọc Secret hoặc thay chính sách bảo mật. Ngay cả quyền `patch deployments` trong một namespace cũng cần đánh giá: người nắm quyền đó có thể sửa Pod template để chạy image khác hoặc dùng ServiceAccount khác trong cùng namespace nếu không có policy bổ sung.

**Mục tiêu bài học:** thiết kế một luồng từ Git/CI tới Kubernetes trong đó danh tính, namespace, loại tài nguyên và thao tác được giới hạn theo nhu cầu; kiểm tra manifests trước khi áp dụng; quan sát rollout và phục hồi lỗi; đồng thời lưu bằng chứng ai đã triển khai thay đổi nào.

Ví dụ xuyên suốt: nhóm sở hữu ứng dụng `shop-web` cần cập nhật một Deployment trong namespace `shop-prod`. Pipeline không được phép sửa RBAC, Secret, CRD hoặc tài nguyên toàn cluster. Một runner trong cluster dùng ServiceAccount `deploy-bot` thuộc namespace `ci-agents`; một pipeline ở ngoài cluster có thể dùng mô hình danh tính ngắn hạn tương đương qua cơ chế xác thực mà tổ chức đã cấu hình.

## 2. Tách rõ các thành phần trong đường triển khai

~~~mermaid
flowchart LR
    A["Git: mã nguồn và manifest"] -->|"Pull request / review"| B["CI: build, test, scan"]
    B --> C["Artifact registry: image digest"]
    B --> D["Deploy job: xác thực ngắn hạn"]
    D -->|"API request theo RBAC"| E["Kubernetes API server"]
    E -->|"Admission / policy"| F["Trạng thái mong muốn"]
    F --> G["Deployment controller / scheduler / kubelet"]
    G --> H["Pod mới Ready và nhận traffic"]
    E --> I["Audit, event, rollout status"]
~~~

Một số trách nhiệm cần được tách:

| Chủ thể | Công việc hợp lý | Những quyền không nên cấp mặc định |
| --- | --- | --- |
| **Build job** | Test, build, ký và đẩy image/artifact. | Credential truy cập production Kubernetes API. |
| **Manifest validation job** | Render Helm/Kustomize, kiểm tra schema/policy và thay đổi dự kiến. | Quyền thay đổi cluster; một số phép server dry-run chỉ cần danh tính quyền thấp. |
| **Deploy job** | Áp manifests của ứng dụng đã được duyệt vào namespace đích. | `cluster-admin`, sửa CRD, Namespace, RoleBinding hoặc Secret không liên quan. |
| **Kubernetes workload** | Xử lý nghiệp vụ sau khi được triển khai. | Dùng chính ServiceAccount của pipeline; token API khi ứng dụng không cần. |
| **Platform bootstrap job** | Cài CRD, controller, namespace, RBAC, admission, CSI/CNI. | Chạy cùng credential/cùng tần suất với deploy ứng dụng thông thường. |
| **GitOps controller** | Đồng bộ đối tượng từ repo/revision được chỉ định. | Tự động có quyền toàn cluster chỉ vì nó là GitOps. |

Trong pipeline có nhiều môi trường, nên tách **staging** và **production** bằng danh tính, namespace hoặc cluster, secrets/credential, gate duyệt và chính sách truy cập riêng. Không dùng cùng một credential mạnh cho tất cả.

## 3. Thiết kế quyền từ “những lệnh cần chạy”

Trước khi viết Role, hãy lập danh sách **API groups, resources, verbs, namespace** mà mỗi bước cần dùng. Ví dụ pipeline chỉ cập nhật Deployment `shop-web`:

| Thao tác pipeline | API resource | Quyền thường cần |
| --- | --- | --- |
| Đọc Deployment trước khi so sánh | `apps/deployments` | `get` |
| Dựng Deployment lần đầu | `apps/deployments` | `create` |
| `kubectl apply --server-side` trên Deployment đã có | `apps/deployments` | `patch` |
| `kubectl rollout status deployment/shop-web` | `apps/deployments` | `get`, `watch` (có thể `list` tùy công cụ). |
| Quan sát Pod khi cần chẩn đoán | `core/pods` | `get`, `list`, `watch` (tùy mức cho phép). |
| Cập nhật ConfigMap hoặc Service nếu manifest chứa chúng | `core/configmaps`, `core/services` | `get`, `create`, `patch` và quyền đọc cần thiết. |
| `helm upgrade` chart có CRD, RBAC, Secret | Nhiều resource khác nhau | **Không thể coi là deployment-only**; cần rà từng manifest được chart render. |

Các công cụ triển khai có thể sử dụng thêm `update`, `delete`, `watch` hoặc resource phụ tùy lệnh, phiên bản và chart. Hãy kiểm chứng quyền bằng chính job thật trong môi trường thử nghiệm, không đoán rồi cấp wildcard `*`.

**RBAC không có deny rule.** Quyền cuối cùng là hợp của mọi RoleBinding/ClusterRoleBinding khớp danh tính, bao gồm cả nhóm mà danh tính thuộc về. Một Role trông có vẻ chặt chẽ vẫn không giới hạn được tài khoản nếu tài khoản còn binding rộng ở nơi khác.

### 3.1. Không hiểu nhầm `resourceNames`

Có thể dùng `resourceNames: ["shop-web"]` để giới hạn một số thao tác trên tài nguyên có tên như `get` hoặc `patch`. Nhưng **không thể giới hạn `create` bằng `resourceNames`** theo tên đối tượng do request create chưa có URL chỉ định tên đã tồn tại. Với `list`/`watch`, còn có yêu cầu về field selector phù hợp.

Nếu pipeline cần **tạo** Deployment mới, không được dựa vào `resourceNames` để khẳng định nó chỉ tạo được `shop-web`. Giới hạn rủi ro bằng namespace riêng, chính sách admission cho tên/image/ServiceAccount/Pod security và giới hạn người được sửa pipeline. Khi có yêu cầu rất chặt, có thể bootstrap tài nguyên qua platform job, sau đó cấp quyền patch theo tên cho deploy job và thử các lệnh cụ thể.

## 4. Ví dụ RBAC theo namespace cho deploy job

Giả sử platform team đã tạo hai namespace `ci-agents` và `shop-prod`. Runner trong cluster dùng ServiceAccount `deploy-bot` ở `ci-agents`, còn Deployment ứng dụng thuộc `shop-prod`.

Manifest dưới đây là **bootstrap do nhóm platform áp một lần**. Nó chỉ cấp quyền quản lý Deployment và đọc trạng thái Pod trong namespace đích; không cấp quyền đọc Secret, sửa RBAC hoặc thay đổi resource ở namespace khác.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deploy-bot
  namespace: ci-agents
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: shop-web-deployer
  namespace: shop-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shop-web-deployer
  namespace: shop-prod
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: ci-agents
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: shop-web-deployer
~~~

Điểm cần nhớ:

- RoleBinding nằm trong **`shop-prod`**, nên quyền Role áp dụng cho tài nguyên namespaced tại đó dù subject ServiceAccount ở `ci-agents`.
- `create` cho phép tạo **Deployment khác tên** trong `shop-prod`. Nếu có yêu cầu chỉ `shop-web`, cần admission policy hoặc phương án bootstrap rồi chỉ patch theo resourceName.
- `get/list/watch pods` chỉ hữu ích nếu job cần quan sát Pod; có thể bỏ nhóm quyền này nếu job chỉ gọi `rollout status` và không cần chẩn đoán Pod.
- **Không có quyền `update deployments/status`**: status do các controller ghi, pipeline chỉ khai báo `spec`.
- **Không có quyền `secrets`, `roles`, `rolebindings`, `serviceaccounts`, `namespaces`**. Pipeline không được tự cài bộ quyền cho chính mình.
- Đây chỉ là kiểm soát API. Sửa Pod template có thể dẫn đến chạy code trong namespace và truy cập dữ liệu được mount cho Pod. Cần thêm policy chặn Pod đặc quyền, image không được phép và ServiceAccount quá mạnh.

Nếu runner nằm ngoài cluster, ServiceAccount này không tự tạo ra “login OIDC” cho runner. Cần chọn cơ chế xác thực bên ngoài mà cluster hỗ trợ, hoặc dùng một broker có quyền thích hợp cấp credential **ngắn hạn và ràng buộc danh tính** cho job; không chia sẻ token lâu dài trong biến môi trường của mọi pipeline.

## 5. Tách danh tính triển khai và danh tính chạy ứng dụng

Một Deployment có **hai khái niệm danh tính**:

1. **Danh tính deployer** gửi `apply` tới API server và được kiểm tra RBAC theo yêu cầu API đó.
2. **ServiceAccount của Pod** do `spec.template.spec.serviceAccountName` chỉ định và mang quyền mà container có thể sử dụng khi chạy.

Ví dụ Deployment khai báo quyền của Pod riêng biệt:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: shop-prod
  labels:
    app: shop-web
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-web
  template:
    metadata:
      labels:
        app: shop-web
    spec:
      serviceAccountName: shop-runtime
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/shop-web@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - containerPort: 8080
              name: http
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

**Đây là mẫu cần hoàn thiện**: thay digest bằng giá trị SHA-256 hợp lệ của image đã xây dựng; ứng dụng thật phải có endpoint `/ready`. ServiceAccount `shop-runtime` cần được platform bootstrap trước khi tạo Pod. Nếu ứng dụng không gọi Kubernetes API thì `automountServiceAccountToken: false` giúp tránh mount token API không cần thiết. Nếu dùng workload identity/CSI secrets hoặc cơ chế đòi hỏi token, cần thiết kế token projected theo nhu cầu thực tế, không tắt vô điều kiện.

**Quyền `patch deployments` không ngăn deployer sửa `serviceAccountName` trong Pod template.** Nếu trong namespace có ServiceAccount giàu đặc quyền, deployer có thể thử dùng nó. Do đó phải giới hạn quyền của mọi ServiceAccount trong namespace và dùng policy xác thực Pod/namespace để kiểm soát serviceAccountName, privilege escalation, hostPath/hostNetwork, securityContext, image source và secret volumes khi cần.

## 6. Credential ngắn hạn và cách runner kết nối cluster

Một job không thể áp manifest nếu không được API server **xác thực**. Thiết kế xác thực quan trọng không kém Role.

| Mô hình | Cách hoạt động | Điều cần xác minh |
| --- | --- | --- |
| **Runner là Pod trong cluster** | Pod dùng ServiceAccount chuyên dụng; token projected được gắn vào Pod theo cấu hình workload. | Job chạy đúng SA, token có audience/TTL phù hợp, node/runner cô lập, RBAC đúng namespace. |
| **Runner ngoài cluster có identity federation** | CI nhận danh tính ngắn hạn từ IdP/OIDC; cơ chế xác thực cluster hoặc broker ánh xạ claim tới user/group/SA được phép. | Issuer, audience, subject, repo/branch/environment claim, lifetime, TLS; Kubernetes API phải được cấu hình tin cậy luồng này. |
| **Managed cluster IAM integration** | CI nhận quyền cloud ngắn hạn rồi kết nối API theo cơ chế IAM/identity của nhà cung cấp. | Vai trò cloud, mapping đến Kubernetes principal, network endpoint, không cấp quyền cloud vượt nhu cầu. |
| **Broker cấp TokenRequest** | Thành phần tin cậy tạo token ServiceAccount có thời hạn, dùng cho một job cụ thể. | Chỉ broker được quyền tạo token, TTL/audience/bound object nếu cần, phân quyền và thu hồi khả thi. |
| **Client certificate/kubeconfig cố định** | Credential được lưu và luân chuyển vào CI. | Rủi ro sao chép, rotation và thu hồi; chỉ chọn nếu không có cơ chế ngắn hạn phù hợp. |

Không phải mọi cluster tự động tin cậy JWT OIDC của mọi nhà cung cấp CI. Cần có **authentication configuration** tương thích hoặc broker/identity integration cụ thể; không thể chỉ đưa một JWT bất kỳ vào `KUBECONFIG` rồi mong Kubernetes chấp nhận.

Các nguyên tắc vận hành:

- Lưu credential trong kho bí mật của pipeline theo quyền truy cập tối thiểu, ưu tiên token được cấp **cho từng job** rồi hết hạn sau job.
- Không ghi kubeconfig thô, Bearer token, private key hay `kubectl config view --raw` vào log/artifact.
- Tránh sử dụng `--insecure-skip-tls-verify`; quản lý CA và SAN của API endpoint chính xác.
- Hạn chế runner tiếp cận production network; tách trusted runner khỏi pipeline có thể chạy code từ pull request chưa được kiểm duyệt.
- Bảo vệ workflow definition, môi trường production, approval, branch và artifact; token ngắn hạn không có ích nếu ai cũng có thể kích hoạt job production.
- Audit danh tính thực được API server nhìn thấy, không chỉ tên CI job ở log. Một token ServiceAccount dùng chung cho mọi release làm việc truy vết cá nhân kém chính xác; bổ sung metadata được kiểm chứng qua hệ CI/audit.

## 7. Pipeline an toàn gồm những bước nào?

Một pipeline tham khảo:

~~~mermaid
flowchart TD
    A["Commit / pull request"] --> B["Test, SAST, build image"]
    B --> C["Ký/pin digest, xuất manifest artifact"]
    C --> D["Schema + policy + render validation"]
    D --> E["Approval/release gate cho production"]
    E --> F["Nhận identity ngắn hạn và xác minh target"]
    F --> G["Server dry-run và diff"]
    G --> H["Apply hoặc Helm/GitOps sync"]
    H --> I["Chờ rollout, smoke test, đo SLO"]
    I --> J{"Đạt tiêu chí?"}
    J -->|"Có"| K["Ghi audit, release metadata"]
    J -->|"Không"| L["Dừng rollout, điều tra hoặc khôi phục"]
~~~

### 7.1. Validate sớm ở CI, nhưng không xem lint là xác nhận cluster

Các bước kiểm tra trước khi truy cập production:

1. **Build và test** ứng dụng; đưa image vào registry có quyền ghi tách biệt với quyền Kubernetes.
2. **Pin image digest** hoặc cơ chế artifact immutability; ghi commit SHA, version, SBOM/signature nếu tổ chức yêu cầu.
3. **Render manifests** bằng `kubectl kustomize`, `helm template` hoặc công cụ tương đương với values đúng môi trường. Kiểm tra **kết quả cuối cùng**, vì chart/overlay có thể sinh thêm resource ngoài dự tính.
4. **Validate schema và policy** bằng công cụ tương thích API Kubernetes đích; kiểm tra Pod Security, resource requests, liveness/readiness, image policy, namespace, RBAC thay đổi, Secret plaintext và các trường bị deprecated.
5. **Xem diff** và duyệt thay đổi có tác động lớn: tăng quyền, xóa resource, thay Service selector, PVC, HPA, Ingress, PDB và số replicas.

Lệnh **client-side dry-run** hoặc render offline chỉ chứng minh mức cú pháp/khai báo mà client biết; nó không chạy đầy đủ admission của API server đích. **Server-side dry-run** gửi request đến API server và cần quyền phù hợp, nhưng vẫn không đảm bảo image pull thành công, Pod scheduling, PVC binding hoặc rollout đạt SLO.

### 7.2. Cố định mục tiêu triển khai

Trong deploy job, xác minh đầy đủ:

- **Cluster endpoint / context**: đúng production hay staging, CA hợp lệ.
- **Namespace**: đúng giá trị cho release; không để script “rơi” về `default`.
- **Artifact**: image digest/manifest revision đến từ build được duyệt, không lấy tag mutable từ nguồn không kiểm soát.
- **Danh tính**: kết quả RBAC thực đúng mức cần, kiểm tra các thao tác không nên được phép.
- **Giới hạn đồng thời**: tránh hai job đồng thời áp hai phiên bản lên cùng Deployment; thiết lập khóa môi trường/concurrency control của CI.

Nếu pipeline dùng `kubectl` với context đã chuẩn bị sẵn, luôn dùng `--context` và `--namespace` tường minh. Với runner trong cluster dùng in-cluster credentials, có thể không có named context trong kubeconfig; khi đó phải xác minh API server/namespace bằng cơ chế phù hợp, không ép dùng `current-context` khi không tồn tại.

## 8. Ví dụ Bash cho deploy job với server-side apply

Ví dụ dưới giả định job đã có **kubeconfig ngắn hạn hợp lệ**, `kubectl` tương thích cluster, manifest `manifests/shop-web-deployment.yaml` được build job xuất ra, và context `shop-prod-deployer` tồn tại. Runner ở ngoài cluster đã được cấu hình đường TLS/API; script **không cấp credential**.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

EXPECTED_CONTEXT="shop-prod-deployer"
TARGET_NAMESPACE="shop-prod"
MANIFEST="manifests/shop-web-deployment.yaml"
FIELD_MANAGER="ci-shop-web"

# Xác nhận context và namespace, luôn chỉ rõ đích ở mọi lệnh.
current_context="$(kubectl config current-context)"
test "$current_context" = "$EXPECTED_CONTEXT"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i get deployments.apps)" = "yes"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i create deployments.apps)" = "yes"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i patch deployments.apps)" = "yes"

# Server-side dry-run: kiểm tra API/admission, không lưu object.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  apply --server-side --dry-run=server --field-manager="$FIELD_MANAGER" \
  -f "$MANIFEST"

# kubectl diff: exit 1 có nghĩa có sự khác biệt, không phải lỗi hạ tầng.
set +e
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  diff --server-side --field-manager="$FIELD_MANAGER" -f "$MANIFEST"
diff_rc=$?
set -e
if [ "$diff_rc" -gt 1 ]; then
  echo "Diff failed with code $diff_rc" >&2
  exit "$diff_rc"
fi

# Áp đúng manifest đã xác minh; không tự force ghi đè manager khác.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  apply --server-side --field-manager="$FIELD_MANAGER" -f "$MANIFEST"

# Chờ Deployment controller đưa replica mới tới trạng thái available.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  rollout status deployment/shop-web --timeout=5m
~~~

**Lưu ý về script:**

- Đây là ví dụ **Bash**, không phải PowerShell. Dòng `set -euo pipefail` và xử lý `diff_rc=1` quan trọng để pipeline không dừng chỉ vì có khác biệt hợp lệ.
- `kubectl auth can-i` trả lời “yes/no”; vì vậy script dùng `test` để **dừng ngay nếu kết quả khác `yes`**. Không coi việc lệnh chỉ in `no` ra màn hình là kiểm tra đã đạt.
- Một số phiên bản client hỗ trợ tập cờ `kubectl diff/apply` khác nhau; kiểm tra `kubectl diff --help` và `kubectl apply --help` theo phiên bản được dùng, đặc biệt các cờ server-side/field-manager.
- `kubectl apply --server-side` dùng **Server-Side Apply (SSA)** và field ownership. Khi có xung đột field với manager khác, lệnh có thể trả `409 Conflict`; cần xem ai đang quản lý field, sửa nguồn khai báo hoặc quy trình bàn giao. **Không tự thêm `--force-conflicts`** trong job.
- `rollout status` cho biết Deployment đã đạt điều kiện controller mong đợi, không thay thế smoke test qua Service/Ingress, kiểm tra dữ liệu hoặc metric lỗi/latency.
- Trong ví dụ, manifest đã có `metadata.namespace: shop-prod`. Với nhiều resource, phải kiểm tra namespace trong tất cả manifests: cờ `-n` không ngăn được một file có `metadata.namespace` khác chỉ vì job muốn triển khai tới `shop-prod`. RBAC scope sẽ chặn ghi trái namespace, nhưng CI cũng nên validate manifest ngay từ đầu.

**Có thể bổ sung kiểm tra các quyền nguy hiểm phải bị từ chối**, đồng thời xác minh endpoint API đã allowlist và artifact bất biến. Ví dụ:

~~~bash
set -euo pipefail
TARGET_CONTEXT="shop-prod-deployer"
TARGET_NS="shop-prod"

for action in get create patch; do
  allowed="$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
    auth can-i "$action" deployments.apps)"
  test "$allowed" = "yes" || {
    echo "Missing $action deployments.apps in $TARGET_NS" >&2
    exit 1
  }
done

# Những quyền nguy hiểm không được có ở chính danh tính đang deploy:
test "$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
  auth can-i get secrets)" = "no"
test "$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
  auth can-i create rolebindings.rbac.authorization.k8s.io)" = "no"
~~~

Các truy vấn trên kiểm tra quyền **của chính credential đang chạy job**. Dùng `--as` để giả danh ServiceAccount khác cần quyền `impersonate` và không nên cấp cho pipeline chỉ để kiểm thử.

## 9. Server-Side Apply, Helm và GitOps khác nhau ở đâu?

Có ba cách phổ biến để chuyển manifest thành trạng thái mong muốn. Chọn một cách quản lý cho cùng đối tượng nhằm tránh ghi đè chéo.

| Cách | Cơ chế | Lưu ý quyền và vận hành |
| --- | --- | --- |
| **`kubectl apply --server-side`** | API server hợp nhất trường dựa trên field manager và `managedFields`. | Cần các verb cho tài nguyên áp dụng; quản lý conflict giữa field manager và không tùy tiện `force-conflicts`. |
| **Helm** | Chart + values tạo nhiều manifest; `helm upgrade --install` quản lý revision release. | Quyền cần cho **mọi resource chart sinh ra**, bao gồm Secret/ServiceAccount/Role/CRD nếu có; review `helm template` trước. |
| **GitOps** (Argo CD/Flux) | Controller trong cluster theo dõi revision Git/OCI rồi đồng bộ và báo drift. | Người kích hoạt sync có thể chỉ cần quyền trên GitOps API, nhưng **ServiceAccount của controller** vẫn cần RBAC đúng tài nguyên/namespace. |

### 9.1. Helm cần kiểm kê toàn bộ output

Ví dụ render một chart ứng dụng:

~~~bash
helm template shop-web ./charts/shop-web   --namespace shop-prod   -f values/production.yaml
~~~

Chạy render không thay cluster nhưng có thể sinh Secret, RBAC hoặc resource cluster-scoped. Không cấp quyền cho deploy job dựa trên mỗi lệnh `helm upgrade` mà chưa xem output. Với chart có CRD cần cài trước hoặc nâng cấp theo quy trình riêng, nên tách platform job được kiểm soát khỏi app deploy job.

Một lệnh dạng `helm upgrade --install shop-web ... --wait --timeout 5m` có thể chờ các tài nguyên theo cơ chế Helm. `--atomic` (khi phiên bản Helm hỗ trợ) yêu cầu rollback khi upgrade lỗi và dọn cài đặt thất bại tương ứng, nhưng **không đảo ngược mọi tác động ngoài cluster, database migration hoặc dữ liệu đã ghi**. Chuẩn bị khôi phục phải độc lập với option đó.

### 9.2. GitOps cũng cần RBAC tối thiểu

GitOps không mặc nhiên an toàn chỉ vì cluster tự pull Git. Một controller có `cluster-admin` vẫn bị ảnh hưởng nếu repository/revision nguồn hoặc cấu hình controller bị thay đổi trái phép.

Các biện pháp cần có:

- Giới hạn repository, branch/tag/digest và môi trường/namespace đích mà một Application/Kustomization được phép quản lý.
- Cấp ServiceAccount của reconciler chỉ đúng groups/resources/verbs cần thiết, tách platform và ứng dụng.
- Bảo vệ các thay đổi `Application`, `AppProject`, `Kustomization`, Git source và policy đồng bộ; kiểm tra việc ai được phép đổi destination/repo.
- Bật cảnh báo drift/failed reconciliation, ghi revision đã đồng bộ, theo dõi sức khỏe Deployment và SLO ngoài trạng thái controller.
- Không để `kubectl apply` thủ công và GitOps đồng thời quản lý cùng field mà không có quy ước ownership; nếu hotfix, phải đưa về Git và theo dõi field-manager conflict.

## 10. Điều gì làm “quyền tối thiểu” thực sự có hiệu lực?

### 10.1. RBAC là cần thiết nhưng chưa đủ

Kubernetes RBAC giới hạn **API verb/resource**. Nó không đủ để đảm bảo mọi Pod do deployer tạo là an toàn. Ví dụ một danh tính có quyền `create deployments` có thể cố tạo Pod dùng image không tin cậy, mount ServiceAccount hay Secret đã tồn tại, sử dụng cấu hình host access nếu không bị admission chặn.

Vì vậy cần các lớp:

- **Namespace riêng** cho workload và tách dữ liệu theo mức tin cậy.
- **Pod Security Admission** và chính sách admission phù hợp để hạn chế privileged, host namespaces/volumes, Linux capabilities, allowPrivilegeEscalation và cấu hình nguy hiểm.
- **Quy tắc cho image và ServiceAccount** theo namespace/team: registry được phép, digest/signature nếu cần, tài khoản runtime ít quyền.
- **NetworkPolicy** và kiểm soát egress theo CNI thực tế để hạn chế kết nối đến endpoint nhạy cảm; không giả định NetworkPolicy chặn mọi đường hostNetwork hoặc cloud metadata trong mọi cluster.
- **Secret manager/workload identity** với phân quyền riêng; không để workload tự động đọc mọi Secret trong namespace.
- **ResourceQuota, LimitRange và policy tài nguyên** để tránh pipeline tạo workload chiếm toàn bộ node.
- **Admission webhook/ValidatingAdmissionPolicy** được thiết kế đủ khả dụng, không tự chặn bootstrap khi controller bị lỗi.

Một nguyên tắc thực tế: quyền triển khai trong namespace nên được xem là quyền **có thể chạy workload trong namespace đó**. Hãy thiết kế mức độ tin cậy, Secret và ServiceAccount của namespace tương ứng.

### 10.2. Không trao quyền đặc biệt cho pipeline ứng dụng

Những verb và resource cần bảo vệ chặt:

| Quyền | Vì sao nhạy cảm |
| --- | --- |
| `cluster-admin`, `*` trên mọi resource | Cho phép thay đổi và đọc rộng toàn cluster. |
| `create/patch rolebindings`, `clusterrolebindings` | Có thể mở rộng quyền thông qua ràng buộc vai trò nếu điều kiện hệ thống cho phép. |
| `escalate`, `bind`, `impersonate` | Liên quan trực tiếp đến tăng hoặc mượn danh tính/quyền khác. |
| `get/list/watch secrets` | Có thể lấy credential của ứng dụng/dịch vụ khác. |
| `create serviceaccounts/token` | Có thể yêu cầu token đại diện cho ServiceAccount. |
| `pods/exec`, `pods/attach` | Có thể truy cập tiến trình/dữ liệu trong Pod. |
| `pods/portforward` | Có thể mở đường kết nối đến dịch vụ nội bộ. |
| `delete` hoặc `patch` trên Storage/PVC, CRD, admission webhook | Có thể gây mất dữ liệu hoặc thay đổi chính sách cho nhiều ứng dụng. |

RBAC built-in có kiểm soát tăng quyền cho một số thao tác Role/Binding, nhưng không biến quyền cập nhật workload thành vô hại. Khi pipeline chỉ cần apply một Deployment, không vì lý do tiện lợi mà trao quyền sửa Secret, ServiceAccount, RoleBinding hoặc CRD.

## 11. Kiểm thử quyền bằng kịch bản cho phép và bị từ chối

Một bài kiểm tra tốt phải có cả **trường hợp được phép** lẫn **trường hợp phải bị từ chối**. Chạy bằng đúng identity mà deploy job sẽ dùng; việc kiểm tra bằng tài khoản admin sẽ cho kết luận sai.

~~~bash
# Quyền cần có trong shop-prod
kubectl -n shop-prod auth can-i get deployments.apps
kubectl -n shop-prod auth can-i create deployments.apps
kubectl -n shop-prod auth can-i patch deployments.apps
kubectl -n shop-prod auth can-i watch deployments.apps

# Quyền không nên có
kubectl -n shop-prod auth can-i get secrets
kubectl -n shop-prod auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl -n shop-prod auth can-i delete deployments.apps
kubectl -n team-payments auth can-i patch deployments.apps
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
~~~

Kết quả kỳ vọng theo Role mẫu: nhóm đầu `yes`; nhóm sau `no`, **giả sử không có binding khác trao thêm quyền**. Lệnh `auth can-i` tự nó chỉ kiểm tra quyền, không thực hiện hành động ghi. Nếu dùng `kubectl auth can-i --list`, kết quả giúp quan sát tổng quan nhưng không thay thế từng phép thử verb/resource/namespace cụ thể.

Kiểm thử thêm qua API admission:

1. Apply Deployment hợp lệ trong namespace được phép: **thành công**.
2. Apply Deployment chứa cấu hình bị policy chặn (ví dụ privileged container): **bị từ chối** kèm lý do.
3. Apply Deployment ở namespace khác: **Forbidden** do RBAC.
4. Apply RoleBinding hoặc Secret: **Forbidden** do RBAC.
5. Apply manifest có cấu hình ServiceAccount/image không được phép: **bị chặn** theo admission policy.
6. Chạy rollout và smoke test với ứng dụng được phép: **Pod Ready, Service phục vụ và metric ổn định**.

Đừng dùng tài nguyên thật chứa dữ liệu production để “thử quyền từ chối”. Dùng manifests vô hại trên môi trường thử nghiệm hoặc cơ chế server-side dry-run tương ứng.

## 12. Rollout, theo dõi và phục hồi khi pipeline thất bại

### 12.1. Phân biệt lỗi deploy và lỗi workload

| Triệu chứng | Lớp cần kiểm tra | Bước xử lý ưu tiên |
| --- | --- | --- |
| `Unauthorized` (401) | Authentication | Token hết hạn, OIDC/issuer/audience, kubeconfig sai. |
| `Forbidden` (403) | RBAC/admission authorization | Danh tính, verbs, namespace, RoleBinding; không tự cấp cluster-admin. |
| `no matches for kind` | API discovery/CRD | Resource API chưa được cài hoặc GVK/version không còn phục vụ. |
| `admission webhook ... failed` | Admission/webhook | Service endpoint, TLS, CA, timeout, policy và log webhook. |
| `field manager conflict` | SSA ownership | Manager đang sở hữu field, bản Git thực tế, cách bàn giao ownership. |
| `ImagePullBackOff` | Registry/credentials/network | Digest/image tồn tại, imagePullSecret/identity, node egress. |
| Pod `Pending` | Scheduler/quota/storage | Requests, node capacity, taint/affinity, PVC, quota. |
| Deployment không `Available` | Readiness/startup/runtime | Probe, app logs, minReadySeconds, maxSurge/Unavailable và node resources. |
| Rollout báo thành công nhưng HTTP 5xx tăng | Ứng dụng/traffic | Smoke test, canary, SLO, dependency, gateway/Service routing. |

Quan sát:

~~~bash
kubectl -n shop-prod get deployment shop-web
kubectl -n shop-prod rollout status deployment/shop-web --timeout=5m
kubectl -n shop-prod get pods -l app=shop-web -o wide
kubectl -n shop-prod get events --sort-by=.lastTimestamp
~~~

Những lệnh cuối cần quyền đọc `events` hoặc tài nguyên liên quan nếu được chạy bằng deploy-bot; Role tối giản ở trên không cấp quyền `events`. Có thể giao bước chẩn đoán sâu cho danh tính trực ca riêng, thay vì tăng quyền cho job áp manifests.

### 12.2. Khôi phục theo nguồn khai báo

Với workflow Git-centric, phương án dễ kiểm toán là **revert commit hoặc chọn lại revision artifact đã biết tốt**, sau đó chạy cùng pipeline đã kiểm soát. Lệnh `kubectl rollout undo deployment/shop-web` có thể hữu ích khi Deployment còn revision history và có quyền `patch`, nhưng thay đổi tại cluster có thể bị pipeline/GitOps của revision mới ghi đè ở lần đồng bộ tiếp theo. Sau khôi phục phải đồng bộ lại Git/source of truth.

Không có rollback tự động nào đảm bảo đảo ngược database migration, message đã xử lý hoặc các tác động ngoài cluster. Với ứng dụng stateful cần kế hoạch backward compatibility, backup và kiểm tra dữ liệu riêng.

**Tiêu chí hoàn thành:** API tiếp nhận manifest hợp lệ, Deployment available, smoke test qua Service/Ingress và SLO đạt, không có drift ngoài ý muốn, audit ghi đúng identity và revision.

## 13. Phát hành có bằng chứng và khả năng truy vết

Một release record tối thiểu nên có:

| Trường | Ví dụ |
| --- | --- |
| Repository/commit | `shop-web`, commit SHA được duyệt |
| Image | Digest bất biến của artifact đã build/test |
| Manifest source | Đường dẫn overlay/chart và version/values checksum |
| Cluster/namespace | Context/cluster identifier được xác minh, `shop-prod` |
| Identity | Principal/ServiceAccount thật mà API server thấy |
| CI run | ID job, người/phê duyệt theo hệ CI, thời điểm |
| Hành động | `apply --server-side` hoặc Helm/GitOps sync và revision |
| Kết quả | Diff đã review, rollout, smoke test, metric SLO |
| Phục hồi | Last known-good revision và runbook rollback |

Audit event của Kubernetes có thể ghi request user/verb/resource/namespace/response theo policy. Dữ liệu từ CI, image registry, Git history và audit cần liên kết bằng revision/identity; không để token hoặc nội dung Secret lọt vào release record. Nếu runner chia sẻ chung ServiceAccount, xác định thêm cách ràng buộc CI run với audit mà không chỉ dựa vào nhãn tự khai báo có thể bị giả mạo.

Trong môi trường regulated hoặc rủi ro cao, có thể áp dụng approval cho production, verified commit/signature, artifact attestation, image policy, giới hạn giờ phát hành, change window và quyền break-glass được giám sát. Chọn mức kiểm soát theo mức độ rủi ro; điều cơ bản vẫn là **deployer chỉ có quyền phù hợp với manifests được phép triển khai**.

## 14. Bài thực hành: thu nhỏ quyền của một pipeline đang dùng cluster-admin

**Bối cảnh:** pipeline hiện tại dùng một kubeconfig chung có quyền `cluster-admin`. Trên thực tế, mỗi lần phát hành chỉ cần cập nhật `Deployment/shop-web` trong `shop-prod`, xem trạng thái rollout và gửi smoke test từ bên ngoài. Thỉnh thoảng team muốn cập nhật cả `ConfigMap/shop-settings`; không cần sửa Secret hay RBAC.

**Nhiệm vụ:**

1. **Kiểm kê manifest** thực sự áp dụng: render chart/Kustomize và phân loại tài nguyên theo API group, namespace và verbs.
2. **Tạo danh tính riêng** cho deploy job; chọn credential ngắn hạn hoặc in-cluster projected ServiceAccount theo cách cluster hỗ trợ.
3. **Viết Role/RoleBinding** chỉ cho `deployments` và (nếu quy trình cần) `configmaps` trong `shop-prod`; tách quyền bootstrap namespace/SA/RoleBinding cho platform.
4. **Thử các request**: apply Deployment/ConfigMap được phép; get Secret, tạo RoleBinding và patch Deployment ở namespace khác phải bị từ chối. Thử policy Pod không cho tạo container đặc quyền.
5. **Cập nhật deploy script**: validate đúng context/namespace, kiểm tra `can-i`, server dry-run/diff, apply, rollout status, smoke test; dùng image digest và field manager ổn định.
6. **Xử lý một lần triển khai lỗi**: giả lập image không kéo được hoặc readiness fail, thu thập events/log bằng danh tính trực ca phù hợp, revert revision qua pipeline, đối chiếu Git và trạng thái thực.

**Tiêu chí đánh giá:** người học chứng minh được request hợp lệ thành công, request vượt quyền bị API từ chối, credential không xuất hiện trong CI logs, trạng thái sau rollout được đo và có thể quay về revision đã biết tốt.

**Tình huống mở rộng:** team muốn thêm `ServiceAccount`, `Secret`, `ClusterRole` và `CRD` vào cùng Helm chart. Đừng lập tức thêm `*` vào Role; hãy tách chart/platform release, xác định owner và phạm vi thao tác, kiểm tra nhu cầu quyền thật, thiết kế policy và quy trình phê duyệt riêng cho quyền cao.

## 15. Checklist triển khai cho nhóm vận hành

- [ ] Manifest/chart/render output đã được kiểm tra đúng API version, namespace và loại tài nguyên.
- [ ] Image/artifact được kiểm thử, pin digest hoặc áp chính sách immutability phù hợp.
- [ ] Build job không dùng Kubernetes production credential.
- [ ] Deploy job có danh tính riêng, credential ngắn hạn, đường API/TLS đáng tin cậy.
- [ ] RBAC có phạm vi namespace và verbs/resources tối thiểu; không có binding khác mở rộng quyền ngoài dự tính.
- [ ] Đã kiểm tra cả thao tác `can-i` phải **yes** và thao tác phải **no** bằng danh tính thật.
- [ ] Chính sách admission/Pod Security bảo vệ Pod template, ServiceAccount, image và Secret/volume.
- [ ] Nhóm platform quản lý namespace, RBAC, CRD, admission và tài nguyên cluster-scoped riêng khỏi app deploy.
- [ ] Pipeline cố định target/context/namespace và kiểm tra drift giữa manifest với release được duyệt.
- [ ] Có server-side dry-run, diff, field manager ổn định và xử lý conflict có kiểm soát.
- [ ] Pipeline kiểm tra rollout, smoke test, SLO và có điều kiện dừng phát hành.
- [ ] Có source of truth, audit liên kết commit/digest/identity/CI run và kế hoạch khôi phục.
- [ ] Runner, workflow, Git branch, approval và kho bí mật được bảo vệ theo mức rủi ro production.
- [ ] Không dùng `--force-conflicts`, `kubectl apply --prune` hoặc quyền xóa rộng như đường tắt khi chưa đánh giá tác động.

**Ghi nhớ:** tích hợp công cụ triển khai vào pipeline là một **luồng thay đổi trạng thái mong muốn có quyền**. Thiết kế an toàn bắt đầu từ manifests thật, suy ra verb/resource/namespace cần thiết, gán danh tính có vòng đời ngắn, kiểm thử cả quyền được phép và quyền bị từ chối, rồi xác minh rollout bằng tín hiệu ứng dụng. Kubernetes RBAC là điểm xuất phát; admission policy, phân tách danh tính, bảo vệ nguồn Git và khả năng phục hồi làm cho nguyên tắc **quyền tối thiểu** có hiệu lực trong vận hành.
