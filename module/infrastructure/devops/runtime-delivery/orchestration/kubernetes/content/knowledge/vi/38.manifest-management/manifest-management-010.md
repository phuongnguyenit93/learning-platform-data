# Dọn tài nguyên không còn được khai báo với phạm vi được kiểm chứng

## 1. Bài toán: xóa đúng phần không còn được quản lý

Trong Kubernetes, một manifest thể hiện **trạng thái mong muốn** của một hoặc nhiều tài nguyên. Khi đổi cấu hình Deployment, Service, ConfigMap, RBAC hoặc custom resource, nhóm vận hành thường cập nhật manifest rồi áp dụng lại. Tuy nhiên, **bỏ một đối tượng khỏi file YAML không đồng nghĩa Kubernetes sẽ tự xóa đối tượng đang tồn tại**. Chẳng hạn, ta xóa `old-settings` khỏi thư mục manifest nhưng ConfigMap đó vẫn còn trong cluster sau một lần `kubectl apply -f` thông thường.

Việc dọn những tài nguyên đã biến mất khỏi tập khai báo thường được gọi là **prune**. Làm đúng giúp tránh tài nguyên rác, dịch vụ cũ tiếp tục phục vụ traffic, quyền RBAC không cần thiết hoặc chi phí tài nguyên tồn đọng. Làm sai có thể xóa nhầm dữ liệu, xóa resource được hệ thống khác quản lý hoặc gây gián đoạn production.

Bài học thuộc module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module tìm hiểu việc điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **nguyên tắc trạng thái mong muốn và vận hành an toàn**. Trong chương **Quản lý manifest**, bài này tập trung vào cách kiểm chứng **phạm vi sở hữu** trước khi xóa đối tượng không còn nằm trong desired state.

Sau bài học, bạn có thể:

- Phân biệt **không còn khai báo**, **không thuộc quyền quản lý**, **được tạo gián tiếp** và **được giữ lại có chủ đích**.
- Xác định tập dọn bằng **cluster/context, namespace, loại tài nguyên, identity và owner**, tránh chọn quá rộng.
- Lập chênh lệch giữa tập đối tượng đã render từ manifest và tập đối tượng đang chạy; lập kế hoạch xóa có thể review.
- Phân tích tác động của `ownerReferences`, finalizer, xóa dây chuyền, PVC/PV, CRD và tài nguyên dùng chung.
- Lựa chọn xử lý thích hợp với `kubectl`, Kustomize, Helm, Argo CD hoặc Flux mà không cho nhiều hệ thống cùng tranh quyền xóa.
- Thực hiện một vòng dọn thử có kiểm soát, xác minh sau xóa và có phương án khôi phục.

## 2. Hiểu đúng khái niệm “không còn được khai báo”

Giả sử triển khai một ứng dụng từ Git. Lần trước bộ manifest có ba ConfigMap và một Deployment; lần này chỉ còn hai ConfigMap và Deployment. Kubernetes không thể tự biết ConfigMap bị bỏ là “rác” nếu không có **sổ quản lý** hoặc quy tắc rõ ràng xác định tài nguyên nào thuộc đúng bộ manifest đó.

Dữ liệu cần phân biệt:

| Khái niệm | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **Desired set** | Tập đối tượng được khai báo trong đầu ra render của phiên bản Git/chart/kustomization đang áp dụng | Xem là những đối tượng cần tồn tại |
| **Managed set / inventory** | Tập đối tượng mà đúng công cụ/ứng dụng này có trách nhiệm quản lý | Dùng làm ranh giới xét prune |
| **Live set** | Đối tượng thực tế đang tồn tại trong cluster, theo phạm vi truy vấn | Cần so sánh với desired và owner |
| **Stale candidate** | Đối tượng thuộc managed set nhưng đã vắng khỏi desired set | Điều tra và đưa vào kế hoạch dọn |
| **Unmanaged object** | Đối tượng không thuộc inventory/owner của đợt triển khai này | Không được xóa chỉ vì không thấy trong Git |
| **Protected/retained object** | Đối tượng được yêu cầu giữ lại do dữ liệu, chính sách, chuyển giao quyền sở hữu | Không prune đến khi giải quyết điều kiện giữ |

Về lý thuyết, tập ứng viên có thể biểu diễn:

\[
\text{Candidates} = (\text{Live} \cap \text{Managed}) \setminus \text{Desired}
\]

Nhưng **Candidates không phải danh sách được phép xóa ngay**. Sau phép trừ tập hợp cần thêm bước kiểm chứng phụ thuộc, chính sách giữ lại, ranh giới môi trường, chuyển giao quản lý, backup và quyền phê duyệt.

### Identity chính xác của một tài nguyên

Không dùng tên thuần túy để đối chiếu. Identity tối thiểu gồm:

- **Cluster/context**: cùng tên `frontend` có thể xuất hiện ở staging và production.
- **API group, kind/resource**: `Deployment/frontend` khác `Service/frontend`.
- **Namespace** nếu resource là namespaced.
- **Tên đối tượng** `metadata.name`.
- **Owner/nguồn quản lý**: release Helm, ứng dụng GitOps, inventory áp dụng hoặc label/annotation đã thiết kế.

Trong thực tế thường chuẩn hóa ID như:

`(cluster, group, kind, namespace, name)`

Khi kiểm tra đối tượng có thể đã bị xóa rồi tạo lại cùng tên, `metadata.uid` giúp phát hiện **identity của instance đã đổi**. Không lấy thông tin từ một thời điểm cũ rồi xóa đối tượng mới tái tạo mà không xác nhận lại UID, owner và `resourceVersion` gần lúc thao tác.

## 3. Vì sao phạm vi prune cần được kiểm chứng?

Một lệnh chọn tài nguyên quá rộng có thể coi mọi đối tượng không có trong manifest hiện tại là phần cần xóa. Kubernetes không tự nhận biết “đây là dữ liệu của nhóm khác” nếu cơ chế prune được cấp quyền và chọn chúng vào phạm vi.

Phạm vi nên được làm rõ theo **năm chiều**:

| Chiều | Câu hỏi trước khi dọn | Ví dụ về ranh giới |
| --- | --- | --- |
| **Cluster và môi trường** | `kubectl` đang trỏ tới cluster nào? Có namespace production nào dùng context này không? | `context=staging-west` |
| **Namespace** | Chỉ một namespace hay nhiều namespace? Resource nào là cluster-scoped? | `namespace=prune-lab` |
| **GVK/loại resource** | Có xóa Service/ConfigMap/RBAC/PVC hay chỉ resource vô trạng thái? | Chỉ `core/v1/ConfigMap` |
| **Nguồn sở hữu/inventory** | Đối tượng thuộc release/app/kustomization/owner nào? | Một tập manifest gắn label cùng inventory |
| **Phiên bản mong muốn** | Render từ commit, values, overlay và CRD version chính xác nào? | Commit Git được pin, overlay staging |

Một điều kiện như `-l app=web` thường **chưa đủ**: label có thể được nhiều ứng dụng hoặc công cụ gán, có thể bị thay đổi, hoặc resource mới không còn label. Nên kết hợp **inventory của công cụ** với namespace, GVK, nhãn sở hữu cụ thể, thông tin nguồn Git/Helm và danh sách đối tượng thực tế.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Đối tượng tồn tại nhưng vắng manifest hiện tại"] --> B{"Đúng cluster, namespace, GVK?"}
    B -->|Không| X["Loại khỏi phạm vi"]
    B -->|Có| C{"Có bằng chứng thuộc cùng owner/inventory?"}
    C -->|Không hoặc chưa rõ| Y["Điều tra / chuyển giao ownership"]
    C -->|Có| D{"Đang được tham chiếu, bảo vệ hoặc giữ lại?"}
    D -->|Có| Z["Dừng và xử lý phụ thuộc/chính sách"]
    D -->|Không| E{"Có bản preview, approval và recovery?"}
    E -->|Không| P["Hoàn thiện kế hoạch"]
    E -->|Có| F["Xóa trong phạm vi hẹp"]
    F --> G["Kiểm tra trạng thái ứng dụng, sự kiện, drift"]
~~~

Điểm cần nhớ: “không thấy trong manifest” chỉ kích hoạt **điều tra**, chưa đủ để xác định quyền sở hữu hoặc an toàn xóa.

## 4. Phân biệt các cơ chế quản lý manifest

Không có một lệnh prune phù hợp mọi môi trường. Công cụ quản lý và cách ghi nhận inventory quyết định hành vi.

| Cơ chế | Khi bỏ đối tượng khỏi nguồn khai báo | Nguyên tắc an toàn |
| --- | --- | --- |
| `kubectl apply -f/-k` thông thường | Chủ yếu tạo/cập nhật đối tượng còn được khai báo; **không mặc nhiên xóa** đối tượng đã bỏ | Có bước prune riêng khi cần |
| `kubectl apply --prune` | Có thể xóa đối tượng phù hợp tiêu chí prune nhưng không còn ở tập input; tùy phiên bản/cơ chế inventory | Thu hẹp selector, namespace, GVK; kiểm tra tính năng/flag trên client–server cụ thể |
| Inventory/ApplySet của `kubectl` | Có thể ghi nhận nhóm đối tượng thuộc một apply set để prune theo set | Xác nhận tính sẵn có, trạng thái tính năng và format theo phiên bản `kubectl` |
| **Kustomize** | Render một tập manifest, không tự quyết định vòng đời đối tượng đã bị bỏ | Phụ thuộc cách apply/GitOps gọi Kustomize và prune |
| **Helm** | Quản lý object theo release qua install/upgrade/uninstall và metadata release | Sửa chart/release theo lifecycle Helm; không áp prune không phối hợp |
| **Argo CD / Flux** | So sánh trạng thái Git với live state và có cơ chế prune do cấu hình controller quyết định | Rà soát cấu hình prune, resource exclusions, ownership, policy, approval |

Cần phân biệt hai câu:

- **“Đối tượng không có trong đầu ra render”**: nhận định từ Git, chart, Kustomize, generator.
- **“Đối tượng phải bị xóa”**: quyết định vòng đời của hệ thống quản lý có trách nhiệm đối với đối tượng đó.

Không dùng `kubectl delete` hoặc `kubectl apply --prune` để “giúp” một release Helm/ứng dụng GitOps đang quản lý đối tượng, trừ khi có kế hoạch chuyển giao ownership rõ ràng. Hai cơ chế cùng quản lý có thể tạo vòng lặp: một bên xóa, bên kia reconcile tạo lại.

### Sự khác nhau giữa label và inventory

- **Label** là dấu hiệu dễ truy vấn, hữu ích để thu hẹp phạm vi. Nhưng label không tự chứng minh nguồn khai báo ban đầu; người có quyền sửa metadata có thể thay đổi nó.
- **Inventory** (ví dụ release metadata, danh sách resource GitOps hoặc ApplySet) gắn đối tượng với một đơn vị quản lý. Inventory vẫn có thể sai khi thay tên ứng dụng, thay cluster, restore dữ liệu hoặc chuyển công cụ.
- **OwnerReference** là quan hệ sở hữu Kubernetes phục vụ garbage collection; nó không đồng nhất với “được quản lý bởi GitOps app X”. Một Service do chart quản lý thường không có ownerReference trỏ đến đối tượng Helm release theo nghĩa Kubernetes GC.

Để đánh giá đúng, kết hợp nhiều nguồn thay vì dùng một nhãn hoặc một tên file làm chân lý duy nhất.

## 5. Kiểm kê và dựng kế hoạch dọn trước khi thực hiện

Trước tiên chốt **đúng cluster và namespace** rồi thu thập tài nguyên hiện có. Ví dụ sau chỉ dùng namespace bài tập `prune-lab`; các tên tài nguyên và label đều giả định.

~~~bash
# Chỉ đọc hiện trạng; xác nhận context trước mọi thay đổi.
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl -n prune-lab get deployments,services,configmaps -o wide

# Kiểm tra label thuộc phạm vi bài thực hành.
kubectl -n prune-lab get configmaps \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  -o wide

# Xem metadata, ownerReference, finalizer và UID của ứng viên.
kubectl -n prune-lab get configmap app-settings-v0 -o yaml

# Xác định một loại resource thuộc namespace hay cluster scope.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Nếu namespace hoặc ConfigMap ví dụ không tồn tại thì đó là dữ liệu bài tập chưa được tạo; **không tạo/xóa tài nguyên production để làm cho ví dụ chạy được**. Khi xuất YAML hoặc JSON, tránh đưa Secret, dữ liệu cấu hình nhạy cảm hay token vào ticket công khai.

### Render desired set đúng cách

Nguồn Git có thể gồm Kustomize overlay, Helm template, plugin và hệ thống parameterization. Cùng một code nhưng khác environment/value có thể tạo resource khác. Ví dụ Kustomize:

~~~bash
# Chạy ở thư mục repo chứa overlay hợp lệ:
kubectl kustomize ./overlays/prune-lab

# Xem các thay đổi tạo/cập nhật so với trạng thái hiện tại.
kubectl -n prune-lab diff -k ./overlays/prune-lab
~~~

`kubectl diff` thường trả exit code **1 khi có khác biệt**, 0 khi không khác và một mã lỗi khác khi xử lý thất bại; pipeline cần phân biệt điều này. **Diff của apply không tự là kế hoạch xóa đầy đủ các đối tượng bị bỏ**, vì tập nào được prune còn phụ thuộc inventory, scope và cơ chế triển khai. Cần có **danh sách dự kiến DELETE riêng**.

Nếu dùng Helm, render manifest dựa trên chart/version và values đang deploy hoặc chuẩn bị deploy, rồi đối chiếu release ownership/upgrade plan. Nếu dùng GitOps, lấy desired set và live resource inventory từ chính GitOps controller, không thay việc render của GitOps bằng một thư mục YAML chưa được xác minh cùng tham số.

### Mẫu bảng ứng viên để review

| Identity | Trạng thái desired | Nguồn sở hữu | Phụ thuộc | Rủi ro | Quyết định |
| --- | --- | --- | --- | --- | --- |
| `prune-lab/ConfigMap/app-settings-v0` | Không còn khai báo | Manifest inventory `sample-api` | Kiểm tra mount/env reference | Thấp nếu không còn Pod tham chiếu | Chờ xác minh |
| `prune-lab/Service/old-web` | Không còn khai báo | Ứng dụng GitOps A | Traffic/DNS bên ngoài | Có thể gián đoạn | Chờ xác nhận chủ dịch vụ |
| `prune-lab/PVC/orders-data` | Không còn khai báo | Chưa rõ | Dữ liệu lâu dài | Rất cao | **Không tự prune** |
| `cluster/CRD/widgets.example.com` | Không thấy trong overlay | Thành phần cài đặt toàn cluster | Nhiều custom resources | Rất cao | **Ngoài phạm vi** |

Bảng này chỉ có giá trị khi kèm commit, thời điểm kiểm kê, context và bằng chứng thực tế. Tên `old-web` hoặc hậu tố `-v0` tự nó **không chứng minh đối tượng đã hết dùng**.

## 6. Những phụ thuộc phải xem trước khi xóa

Các tác động thường không thể nhìn ra từ chính YAML của đối tượng sắp xóa.

### Service và networking

Xóa Service có thể làm mất endpoint ổn định, ảnh hưởng DNS, Ingress/Gateway, NetworkPolicy liên quan hoặc client bên ngoài. Một Service không được tham chiếu trực tiếp trong manifest khác vẫn có thể được gọi qua tên DNS từ ứng dụng khác. Kiểm tra hệ thống quan sát, owner và kế hoạch chuyển traffic.

### ConfigMap và Secret

Một ConfigMap/Secret cũ có thể còn được tham chiếu qua `envFrom`, `valueFrom`, volume projection hoặc một controller/operator. Kiểm tra Deployment, StatefulSet, DaemonSet, CronJob, Pod đang chạy và job theo lịch. Với biến môi trường, dữ liệu đã inject vào container đang chạy có thể còn tạm thời, nhưng Pod mới có thể không khởi động được khi nguồn bị xóa.

### PVC, PV và storage backend

Xóa PVC có thể kích hoạt xóa PV/backend volume tùy `persistentVolumeReclaimPolicy` và storage controller. Đừng giả định `Retain` hoặc backup tồn tại nếu chưa kiểm tra; xóa PVC đang sử dụng còn chịu cơ chế bảo vệ tài nguyên và trạng thái phụ thuộc. Đối với dữ liệu dài hạn, nên có chính sách backup, xác thực restore và yêu cầu owner phê duyệt riêng.

### CRD, Namespace và tài nguyên cluster-scoped

Xóa **CRD** có thể làm toàn bộ custom resource thuộc CRD đó bị xóa; xóa **Namespace** kéo theo xóa tài nguyên namespaced bên trong. Các hành động này không nằm trong phạm vi prune ứng dụng thông thường. RBAC ClusterRole/ClusterRoleBinding, webhook, APIService, StorageClass và CRD có thể đang phục vụ nhiều nhóm khác nhau.

### Owner references, finalizers và garbage collection

Kubernetes garbage collector có thể xóa dependent objects khi xóa owner theo chính sách propagation/ownerReferences; foreground/background/orphan cho kết quả khác nhau. **Finalizer** có thể giữ tài nguyên ở trạng thái `Terminating` để controller làm cleanup. Không tự gỡ finalizer để “xóa cho xong” vì có thể bỏ qua cleanup, để lại tài nguyên đám mây hoặc dữ liệu sai lệch.

### Stateful workload, PDB và autoscaling

Dọn một Deployment/StatefulSet không có trong Git có thể làm mất workload chủ chốt. PDB bảo vệ một số voluntary disruptions thông qua Eviction API; **không phải bảo vệ chung khỏi mọi lệnh xóa controller, Pod hay resource khác**. Kiểm tra trạng thái HPA, Service selector, rollout và replicas trước khi dọn.

## 7. Một bài thực hành an toàn với hai ConfigMap

Giả sử namespace `prune-lab` có hai ConfigMap trước đây do cùng một bộ manifest quản lý:

- `app-settings-current` vẫn nằm trong desired set mới.
- `app-settings-v0` là ứng viên không còn trong desired set.

Cả hai có label `app.kubernetes.io/part-of=sample-api` và `training.example.com/owner=manifest`, nhưng chỉ ConfigMap `app-settings-v0` được xác nhận không còn Pod, controller hay job tham chiếu. **Đây là tình huống giả lập trong môi trường lab**, không phải lời khuyên xóa tài nguyên chỉ vì tên có hậu tố `v0`.

### 7.1. Manifest desired hiện tại

Tạo thư mục `overlays/prune-lab` theo cấu trúc Kustomize có `kustomization.yaml` và manifest ConfigMap. Ví dụ đầu ra manifest gồm:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-current
  namespace: prune-lab
  labels:
    app.kubernetes.io/part-of: sample-api
    training.example.com/owner: manifest
data:
  LOG_LEVEL: "info"
  FEATURE_ENABLED: "true"
~~~

File `kustomization.yaml` tham khảo:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - app-settings-current.yaml
~~~

Khi render, expected set trong phạm vi ConfigMap của bài tập chỉ có:

~~~text
(prune-lab, core/v1, ConfigMap, app-settings-current)
~~~

Giả định live managed set gồm:

~~~text
(prune-lab, core/v1, ConfigMap, app-settings-current)
(prune-lab, core/v1, ConfigMap, app-settings-v0)
~~~

Tập ứng viên là `app-settings-v0`, nhưng nhóm vận hành phải kiểm tra lại các điều kiện của mục 6 trước khi phê duyệt.

### 7.2. Xác minh trạng thái thực tế

~~~bash
kubectl config current-context

kubectl -n prune-lab get cm \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  -o name

kubectl -n prune-lab get configmap app-settings-v0 -o yaml

# Kiểm kê workload có thể đang tham chiếu ConfigMap.
kubectl -n prune-lab get deployments,statefulsets,daemonsets,cronjobs -o yaml
kubectl -n prune-lab get pods -o yaml
~~~

Bản kiểm kê workload cần được kiểm tra trường `volumes[].configMap`, `envFrom[].configMapRef`, `env[].valueFrom.configMapKeyRef` và tham chiếu được tạo qua controller/operator. Có thể dùng parser hoặc công cụ quản trị để tìm chính xác; không dựa duy nhất vào `grep` chuỗi tên, vì có các liên kết bên ngoài API Kubernetes hoặc qua config động.

Ghi lại UID và thời điểm của `app-settings-v0` trong kế hoạch. Xác minh với chủ ứng dụng rằng ConfigMap cũ không dùng trong thời gian rollback, cronjob hay quy trình bảo trì.

### 7.3. Preview hành động xóa chính xác

Sau khi có bằng chứng đúng owner, đúng identity và không có phụ thuộc, sử dụng dry-run của thao tác **cụ thể**:

~~~bash
kubectl -n prune-lab delete configmap app-settings-v0 \
  --dry-run=server -o name
~~~

`--dry-run=server` yêu cầu API server xử lý request ở chế độ thử khi được hỗ trợ; nó không xóa bền vững object. Kết quả dry-run **không chứng minh** phụ thuộc nghiệp vụ đã an toàn, không giữ khóa tài nguyên và không loại trừ race giữa preview với lúc xóa. Nếu dry-run bị từ chối do quyền hoặc admission webhook, điều tra nguyên nhân; không bỏ qua kiểm soát để thử xóa thật.

Để thực hành đầy đủ, cần đối chiếu lại UID, nhãn, owner và tình trạng ứng dụng ngay trước khi thao tác. Trên hệ thống có công cụ chuyên dụng, có thể dùng precondition theo UID/resourceVersion để chống xóa nhầm resource vừa được tái tạo cùng tên.

### 7.4. Thực hiện sau review và kiểm chứng

Chỉ trong **namespace lab** và sau khi danh sách xóa được phê duyệt:

~~~bash
kubectl -n prune-lab delete configmap app-settings-v0
kubectl -n prune-lab get configmap app-settings-current
kubectl -n prune-lab get configmap app-settings-v0
kubectl -n prune-lab get pods
kubectl -n prune-lab get events --sort-by=.lastTimestamp
~~~

Kỳ vọng: ConfigMap cũ báo `NotFound`, ConfigMap hiện hành còn nguyên, workload không có Pod mới lỗi vì thiếu ConfigMap, và trạng thái ứng dụng không thoái hóa. Với hệ thống thật, có thể cần smoke test, metrics và log trong một khoảng quan sát.

**Không tiếp tục các bước xóa** nếu thông tin inventory bị mâu thuẫn, application owner chưa xác nhận hoặc ứng viên có Secret/PVC/CRD/Namespace hay resource được nhiều hệ thống sử dụng.

## 8. Prune tự động bằng kubectl: hiểu tham số trước khi bật

`kubectl apply --prune` là cơ chế dọn đối tượng bị coi là không còn trong input apply theo điều kiện chọn và hỗ trợ của phiên bản kubectl. Tùy phiên bản, tính năng và cách xác định inventory/ApplySet có thể khác nhau. Vì cơ chế này **có thể xóa nhiều đối tượng trong một lần**, phải đọc help/tài liệu đúng với client–server đang dùng và thử trên staging trước.

Ví dụ minh họa cấu trúc lệnh có selector và allowlist GVK (chỉ tham khảo khi các flag được phiên bản của bạn hỗ trợ):

~~~bash
kubectl apply --help

# Minh họa ONLY trong môi trường lab sau khi đã chốt danh sách DELETE.
kubectl -n prune-lab apply -k ./overlays/prune-lab \
  --prune \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  --prune-allowlist=core/v1/ConfigMap
~~~

Các thành phần phải được xác nhận trước khi dùng:

1. `-n prune-lab` giới hạn hành động namespaced vào namespace cụ thể trong ví dụ; resource cluster-scoped phải kiểm soát riêng.
2. `-l ...` xác định tập tài nguyên phù hợp selector. Phải kiểm tra live objects được chọn và tránh label chia sẻ với ứng dụng khác.
3. `--prune-allowlist=core/v1/ConfigMap` giới hạn loại tài nguyên mà phiên bản CLI xem xét prune. Một số phiên bản thay đổi giao diện/tính năng; **không sao chép flag trước khi kiểm tra phiên bản**.
4. `-k ./overlays/prune-lab` cung cấp desired set đã render. Overlay rỗng do lỗi path, build hoặc cấu hình nhầm có thể dẫn đến tác động nghiêm trọng khi prune.
5. Tài nguyên phải có **identity và ownership đúng**; selector/allowlist không phải hàng rào an toàn tuyệt đối nếu inventory bị sai.

Nếu hệ thống hỗ trợ **ApplySet-based pruning**, nên tìm hiểu rõ cách khai báo apply set, đối tượng chứa inventory và cơ chế chuyển đổi từ prune kiểu selector trước khi triển khai. Không bật đồng thời hai cơ chế quản lý cho cùng một tập đối tượng nếu chưa kiểm tra hành vi. Đặc biệt, **không suy rằng `kubectl diff` hoặc `kubectl apply --dry-run=server` luôn cung cấp danh sách đầy đủ những đối tượng sẽ bị prune**: cần một bước review deletion plan từ inventory/prune controller và xác minh riêng các mục dự kiến xóa.

### Rủi ro “đầu vào trống”

Một CI/CD job có thể render ra **zero resources** do lỗi template, sai thư mục, thiếu giá trị hoặc mất quyền đọc repo. Nếu lập tức prune theo inventory trước đó, công cụ có thể coi toàn bộ tập cũ là obsolete. Vì vậy nên có guardrail:

- Chặn job khi render thất bại, số resource bằng 0 hoặc thấp bất thường mà không có thay đổi được phê duyệt.
- So sánh số lượng resource và các loại quan trọng giữa commit trước và sau.
- Yêu cầu approval riêng khi kế hoạch có nhiều `DELETE`, xóa Service, RBAC quan trọng, đối tượng cluster-scoped hoặc dữ liệu lâu dài.
- Không cho pipeline prune khi không xác định được đúng cluster/context, quyền owner, inventory ID hoặc environment.

## 9. Prune trong GitOps: Argo CD, Flux và quyền sở hữu

Với GitOps, nguồn khai báo được controller theo dõi liên tục. Khi cấu hình cho phép prune, resource vắng khỏi Git/inventory có thể tự động bị xóa sau một lần đồng bộ. Do đó, **đưa một file ra khỏi Git có thể trở thành hành động xóa ở cluster** nếu policy đang bật.

### Argo CD

Argo CD có thể chạy đồng bộ thủ công hoặc tự động; việc tự prune phụ thuộc cấu hình sync policy và guardrails. Ví dụ một phần `spec.syncPolicy` có thể có dạng:

~~~yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
    allowEmpty: false
~~~

Đây chỉ là đoạn cấu hình minh họa, **không phải Application hoàn chỉnh**. Ý nghĩa vận hành:

- `prune: true` cho phép tự động xóa những resource mà app quản lý khi chúng không còn trong desired manifests, theo các quy tắc của Argo CD.
- `allowEmpty: false` giúp tránh một số trường hợp tự sync về tập trống; **không thay thế kiểm tra số lượng và quyền sở hữu** khi generator sinh kết quả sai.
- Các lựa chọn như `Prune=false` hoặc `Prune=confirm` ở mức resource và thứ tự prune cần được kiểm tra theo phiên bản/cấu hình Argo CD của tổ chức.

Trước khi bật auto-prune: xem diff/sync preview của **đúng Application**, danh sách resource được theo dõi, tracking method, resource shared với ứng dụng khác, quyền project/destination, nhãn/annotation bảo vệ, finalizer Application và phương án rollback. Đối tượng đang được một Application khác sở hữu là tín hiệu cần giải quyết ownership, không phải lý do cưỡng ép xóa.

### Flux

Flux `Kustomization` có cấu hình `spec.prune` quyết định việc garbage collect các resource không còn trong inventory của Kustomization đó. Ví dụ một phần spec:

~~~yaml
spec:
  interval: 10m
  path: ./clusters/staging/sample-api
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
~~~

Đây là ví dụ một phần của `Kustomization`, chưa có `apiVersion`/`kind`/`metadata`. Khi thay đường dẫn, tên Kustomization, cấu trúc source hoặc phân tách các module, cần lập kế hoạch **chuyển giao ownership** để không để bản cũ prune resource ngay lúc bản mới còn đang dùng. Có thể cần tạm kiểm soát prune, phân chia inventory và xác minh trạng thái reconcile trước khi bật lại theo hướng dẫn Flux cho phiên bản triển khai.

Cả Argo CD và Flux đều có cơ chế giữ lại/bảo vệ tài nguyên theo cấu hình, annotation hoặc policy tương ứng; dùng đúng tài liệu phiên bản đang cài thay vì mặc định mọi trường hợp đều giống nhau.

### Helm

Helm quản lý resources trong một **release**. Đừng dùng nhãn của chart để thu gom rồi prune thủ công các đối tượng Helm quản lý. Khi loại resource khỏi chart, việc xóa hoặc giữ lại phụ thuộc vào lifecycle upgrade, tính chất resource và hook/annotation, như `helm.sh/resource-policy: keep`. Việc gỡ CRD, hook Job hoặc tài nguyên đã tách ra ngoài chart cần quy trình riêng theo tài liệu Helm.

Trước khi đổi chart, cần đối chiếu `helm get manifest`/release metadata, chart version, values và các resource đang được chủ release khác sử dụng. Với Helm, triển khai thay đổi qua quy trình release của Helm và kiểm tra tác động; không dùng `kubectl delete` để “khớp Git” theo cách khiến release metadata mất đồng bộ.

## 10. Chuyển giao ownership khi thay công cụ hoặc cấu trúc Git

Một nguyên nhân phổ biến của prune nhầm là **chuyển resource giữa các bộ khai báo**:

- Chuyển một ConfigMap từ Argo CD Application A sang Application B.
- Tách một Flux Kustomization lớn thành nhiều Kustomization nhỏ.
- Chuyển từ `kubectl apply` thủ công sang Helm.
- Đổi tên namespace, tên release hoặc label nhận diện inventory.
- Di chuyển manifest tới thư mục khác mà pipeline cũ vẫn auto-prune.

Không thể chỉ sửa file ở nơi mới rồi xóa nơi cũ. Nếu controller A vẫn có quyền xóa resource và nhìn thấy nó vắng khỏi desired set của A, resource có thể bị xóa dù controller B đang cần nó.

### Quy trình chuyển giao đề xuất

1. **Ghi owner hiện tại và owner đích**, liệt kê chính xác identity của toàn bộ resource được chuyển.
2. **Kiểm tra cách công cụ đích nhận ownership**: tracking labels/annotations, release metadata, adoption/import semantics, policy chống shared resource và thứ tự reconcile.
3. **Đặt rào chắn với quyền prune của owner cũ** trong thời gian chuyển giao bằng cơ chế được công cụ hỗ trợ; đừng mặc định “tắt app” sẽ bảo vệ inventory.
4. **Chuyển quản lý từng nhóm nhỏ**, kiểm tra owner mới reconcile đúng mà không xóa/tạo lại resource có state hoặc phá traffic.
5. **Xác nhận owner cũ đã ngừng theo dõi hoặc ngừng có quyền xóa** resource chuyển giao, rồi mới khôi phục prune cho phần còn lại.
6. **Thử lại drift, rollout và recovery** để bảo đảm một đối tượng có đúng một nguồn quản lý chủ đạo.

Quy trình cụ thể phụ thuộc Helm/Argo/Flux, loại tài nguyên và chính sách của cluster. Nếu resource có PVC hoặc dữ liệu không thể tái tạo, cần plan bảo toàn dữ liệu và kiểm thử trước khi chuyển.

## 11. Phân quyền, phê duyệt và lưu dấu vết dọn dẹp

Quyền `delete` trong RBAC là quyền thay đổi trực tiếp; đừng cấp `cluster-admin` cho pipeline chỉ để có thể prune. Một quy trình dọn an toàn cần quyền tương ứng đúng scope, resource và API group. Quyền `list/watch` có thể cần để xây inventory; quyền `get` và `delete` dùng theo đối tượng hoặc phạm vi đã chốt. Với công cụ GitOps, phân biệt quyền của người sửa Git, người phê duyệt thay đổi và ServiceAccount của controller trong cluster.

Một kế hoạch dọn có thể lưu trong pull request/change ticket với:

| Trường | Nội dung cần review |
| --- | --- |
| Tập khai báo | Repo, commit hash, overlay/chart/release/values và version generator |
| Phạm vi | Context/cluster, namespace, GVK/allowlist, selector và inventory owner |
| Kế hoạch xóa | Danh sách **từng đối tượng** với namespace, kind, name, UID/owner nếu cần |
| Bằng chứng vắng desired state | Render output và diff so với phiên bản trước |
| Phụ thuộc | Ingress/DNS, Pod reference, ownerReferences, finalizers, PVC/backup, consumers |
| Quyền và người phê duyệt | ServiceAccount/controller, quyền `delete`, owner nghiệp vụ |
| Dữ liệu/khôi phục | Backup, retention, quy trình recreate/restore và giới hạn mất dữ liệu |
| Thực thi và quan sát | Maintenance window, canary hoặc chia nhỏ batch, smoke test, metrics, alert |
| Kết quả | Thời gian, người thực hiện, object đã xóa, trạng thái sau xóa và link bằng chứng |

**Nguyên tắc phê duyệt:** thay đổi gây xóa resource phải được review dựa trên **danh sách dự kiến DELETE**, không chỉ trên diff source YAML. Một PR chỉ thể hiện việc xóa vài dòng manifest có thể có tác động lớn hơn dự tính.

### Kiểm tra kết quả sau prune

Sau khi công cụ quản lý đã hoàn tất sync/apply/delete:

~~~bash
# Ví dụ trong namespace staging/lab.
kubectl -n prune-lab get deployments,services,configmaps
kubectl -n prune-lab get pods -o wide
kubectl -n prune-lab get events --sort-by=.lastTimestamp

# Kiểm tra lại danh sách resource còn được quản lý.
kubectl -n prune-lab get configmaps \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest'
~~~

Chỉ những đối tượng được duyệt mới biến mất; những đối tượng còn trong desired state phải tồn tại và ở trạng thái tốt. Ngoài `kubectl get`, phải kiểm tra endpoint ứng dụng, DNS, lỗi 5xx, tác vụ theo lịch, tỷ lệ lỗi của controller và dữ liệu dự kiến được giữ. Cần kiểm tra lại GitOps sync health để phát hiện vòng lặp **xóa rồi tái tạo**.

Nếu thấy tác động ngoài dự kiến, dừng batch tiếp theo, giữ log/audit, kích hoạt kế hoạch khôi phục và tìm nguyên nhân chọn nhầm scope. **Khôi phục file YAML chưa chắc đủ**: Secret, PVC/PV, data volume, ID tài nguyên, external IP hoặc tài nguyên cloud có thể cần quy trình phục hồi riêng.

## 12. Những tình huống dễ dẫn đến xóa nhầm

| Tình huống | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Đổi `kubectl context` nhưng quên kiểm tra | Cùng selector chạy trên cluster khác | Xác nhận cluster/context và quyền trước mỗi lần dọn |
| Selector chỉ là `app=web` | Có thể chọn tài nguyên nhiều nhóm cùng gắn label | Thu hẹp bằng inventory, namespace, GVK và owner |
| Render đầu vào rỗng do lỗi template | Prune có thể coi nhiều đối tượng là stale | Chặn nguồn rỗng/bất thường, dừng sync và review |
| Mất label quản lý trong bản manifest mới | Resource có thể thoát selector hoặc inventory sai lệch | Xác minh identity, nhãn, owner; xử lý chuyển ownership |
| Quét tất cả namespace hoặc cluster-scoped | Đụng RBAC, CRD, Namespace, Service dùng chung | Chỉ xét phạm vi được phê duyệt, allowlist hẹp |
| Xóa PVC vì file YAML bị bỏ | Có thể mất volume/backend data | Kiểm tra retention, backup, chủ dữ liệu và restore |
| Bỏ manifest CRD | Có thể làm mất toàn bộ CRs của CRD | Tách lifecycle CRD và yêu cầu phê duyệt riêng |
| Xóa controller cha | Garbage collection có thể xóa các object phụ thuộc | Phân tích ownerReferences, propagation và finalizers |
| Hai GitOps apps quản lý cùng object | Một app prune, app khác lập tức tạo lại | Thống nhất owner và chuyển giao có kiểm soát |
| Chỉ dùng `kubectl diff` làm deletion plan | Không chắc hiển thị đủ tài nguyên prune dự kiến | Xuất inventory live–desired và danh sách DELETE |
| Xóa Service cũ khi chuyển traffic | Client/DNS/Ingress chưa chuyển hết có thể lỗi | Xác minh consumer, traffic, thời gian deprecation |
| Xóa hàng loạt không có recovery | Không phục hồi được resource/dữ liệu như trước | Backup, review, chia batch và kiểm thử restore |

## 13. Bài thực hành: lập kế hoạch dọn trước khi bật prune

Dùng namespace bài tập `prune-lab` hoặc staging riêng; **không chạy các lệnh xóa minh họa trên production**. Bài tập có thể thực hiện ở chế độ phân tích, không nhất thiết phải bật prune tự động.

### Đề bài

Trạng thái mong muốn ở commit mới gồm:

- `ConfigMap/app-settings-current`.
- `Deployment/sample-api`.
- `Service/sample-api`.

Trong cluster hiện tại có thêm:

- `ConfigMap/app-settings-v0`, còn label của cùng bộ manifest.
- `Service/shared-metrics` do đội observability tạo, có một label chung `app=sample-api`.
- `PVC/sample-api-data`, owner chưa được xác minh.

### Các bước

1. Ghi context, namespace, thời điểm UTC, Git commit, overlay/values, công cụ quản lý và owner.
2. Render desired set; liệt kê chính xác identity của từng object được khai báo.
3. Lấy live set theo scope **cố định**; ghi inventory owner và UID, sau đó lập tập ứng viên.
4. Đối chiếu thông tin ứng viên với nhãn, GitOps/Helm ownership, ownerReferences và consumer.
5. Đưa `app-settings-v0` vào **chờ xác minh**; loại `shared-metrics` vì khác owner; đánh dấu `sample-api-data` **chặn dọn** do là PVC có dữ liệu và chưa rõ owner.
6. Kiểm tra Pod/Deployment/CronJob có tham chiếu `app-settings-v0` hay không; lấy xác nhận chủ ứng dụng.
7. Lập lệnh dry-run cho đối tượng chính xác và ghi expected output; review danh sách DELETE với một người khác.
8. Khi đã đủ bằng chứng, thực hiện xóa ConfigMap cũ trong lab; quan sát Pod mới, log ứng dụng và số object còn lại.
9. Đề xuất guardrail cho pipeline nếu muốn chuyển sang prune tự động: selector/inventory, allowlist, chặn render rỗng, phê duyệt các DELETE rủi ro, cảnh báo.
10. Nộp biên bản nêu rõ “đã xóa”, “giữ lại” và “chưa được phép xóa”, với lý do và bằng chứng.

### Tiêu chí đạt

| Nội dung | Yêu cầu |
| --- | --- |
| Phạm vi được kiểm chứng | Context, namespace, GVK, owner và version desired set xác định rõ |
| Danh sách DELETE | Chỉ gồm tài nguyên có đủ bằng chứng và đã xét phụ thuộc |
| Không vượt scope | Không xóa `shared-metrics` hay PVC chưa xác minh |
| Preview | Có lệnh dry-run cụ thể, không chỉ `kubectl diff` |
| Kiểm tra sau xóa | Desired resources vẫn tồn tại, ứng dụng hoạt động, không reconcile lại object cũ |
| Recovery | Biết cách tái tạo ConfigMap và giới hạn khôi phục của các loại resource khác |
| Audit | Có biên bản/phê duyệt cho từng hành động có khả năng xóa |

## 14. Câu hỏi tự đánh giá

1. Vì sao xóa `ConfigMap` khỏi file manifest rồi chạy `kubectl apply` thông thường có thể vẫn thấy ConfigMap trong cluster?
2. Sự khác nhau giữa **live set**, **desired set**, **managed inventory** và **stale candidate** là gì?
3. Tại sao label selector một mình chưa đủ để chứng minh đối tượng do pipeline hiện tại sở hữu?
4. Trước khi prune, cần kiểm chứng những chiều phạm vi nào? Vì sao tên object không đủ để đối chiếu?
5. Điều gì có thể xảy ra nếu Kustomize hoặc Helm render ra tập rỗng do cấu hình nhầm và GitOps đang bật auto-prune?
6. Vì sao xóa một PVC có thể nguy hiểm hơn xóa một ConfigMap không dùng nữa? Reclaim policy và backup liên quan thế nào?
7. Một resource đang được Argo CD Application A quản lý cần chuyển sang B. Vì sao không nên xóa manifest ở A ngay lập tức?
8. `kubectl diff` có luôn là bản kế hoạch đầy đủ những đối tượng sẽ bị prune không? Cần thêm bằng chứng nào?
9. Khi controller có finalizer hoặc ownerReferences, thao tác xóa có thể ảnh hưởng những đối tượng nào?
10. Nếu sau prune thấy GitOps tạo lại resource vừa xóa, cần điều tra ownership/desired state như thế nào?

## 15. Tài liệu tham khảo và nguyên tắc áp dụng

- [Kubernetes: Declarative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — declarative apply và lưu ý liên quan đến prune.
- [Kubernetes: kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) — các flag, cơ chế apply và tùy chọn prune của phiên bản tài liệu.
- [Kubernetes: Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — render/áp dụng manifest từ overlays.
- [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — ownerReferences và garbage collection.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — lifecycle PVC/PV và reclaim policy.
- [Argo CD: Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) — auto sync, prune và các giới hạn.
- [Flux: Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/) — inventory và garbage collection.
- [Helm: Chart Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/) — các quy tắc tài nguyên, lifecycle và policy giữ lại.

Hành vi chính xác của `kubectl --prune`, ApplySet, Argo CD, Flux và Helm có thể thay đổi theo phiên bản. Khi thiết kế pipeline thật, hãy kiểm tra tài liệu đúng **phiên bản client/controller được triển khai**, xác nhận quyền RBAC và chạy kiểm thử trên staging.

**Điểm cần ghi nhớ:** Một resource chỉ nên được dọn khi đã chứng minh **nó thuộc đúng đơn vị quản lý, không còn trong desired state đã render, không cần giữ vì dữ liệu/phụ thuộc, và nằm trong danh sách DELETE được kiểm chứng**. Prune an toàn là một quyết định vòng đời dựa trên inventory và bằng chứng, không phải phép xóa hàng loạt tất cả những gì “không tìm thấy trong YAML”.

