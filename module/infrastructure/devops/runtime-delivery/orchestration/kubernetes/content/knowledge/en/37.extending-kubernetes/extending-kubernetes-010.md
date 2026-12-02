# Quản lý vòng đời CRD cùng rủi ro dữ liệu khi gỡ phần mở rộng

Kubernetes cho phép mở rộng API bằng **CustomResourceDefinition (CRD)**. Một đội nền tảng có thể cài operator cơ sở dữ liệu để người dùng khai báo một đối tượng như `DatabaseCluster`; operator quan sát đối tượng đó và tự tạo StatefulSet, Service, PVC, Secret hoặc cả tài nguyên ngoài Kubernetes. Nhờ vậy, nguyên tắc **trạng thái mong muốn** được mở rộng từ các tài nguyên có sẵn sang loại tài nguyên riêng của tổ chức.

Nhưng sự thuận tiện này mang đến một rủi ro lớn: **gỡ một extension không đơn thuần là xóa Deployment chạy operator**. Nếu xóa CRD, Kubernetes còn xóa **mọi custom resource (CR) thuộc CRD ấy**. Nếu xóa CR trong khi controller vẫn chạy, finalizer hoặc logic reconcile có thể xóa cả dữ liệu vật lý, PVC, database hoặc dịch vụ cloud. Ngược lại, xóa controller trước khi xử lý các CR có finalizer có thể làm tài nguyên bị kẹt `Terminating`, và xóa conversion webhook quá sớm có thể khiến API không đọc/chuyển đổi được CR còn lưu.

Bài học thuộc chương **Mở rộng Kubernetes** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là hiểu đầy đủ vòng đời **CRD → CR → controller/operator → workload/data**, tác động của versioning/RBAC, và xây dựng quy trình cài, nâng cấp, sao lưu, gỡ bỏ và khôi phục phần mở rộng an toàn trên cluster.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt CRD, custom resource, controller/operator, admission webhook và conversion webhook.
- Giải thích nguồn trạng thái mong muốn và nơi dữ liệu thực sự tồn tại khi một operator quản lý workload.
- Lập kế hoạch vòng đời CRD từ cài đặt, áp dụng schema, nâng phiên bản, chuyển đổi dữ liệu lưu trữ đến gỡ bỏ.
- Phân tích tác động khác nhau giữa **gỡ operator**, **xóa CR**, **xóa CRD**, **xóa namespace** và **xóa tài nguyên phụ thuộc**.
- Nhận biết rủi ro của finalizer, owner reference, garbage collection, PVC/PV reclaim policy, tài nguyên cloud và webhook không còn phục vụ.
- Thiết kế preflight, backup, kiểm chứng retention, dry-run và khôi phục từ bản sao đã kiểm thử trước thao tác phá hủy.
- Chẩn đoán CRD bị kẹt `Terminating`, CR không reconcile, lỗi conversion và mất custom resource sau cài lại CRD.

## 2. CRD mở rộng API như thế nào?

Trong Kubernetes, một CRD khai báo một **kiểu tài nguyên API mới**. Ví dụ CRD `cacheclusters.platform.example.com` có thể thêm resource `CacheCluster` với API version `platform.example.com/v1alpha1`. Sau khi API Server chấp nhận CRD, người dùng có thể tạo CR cụ thể như `CacheCluster/shop-cache`.

Điều quan trọng: **CRD và CR chỉ cung cấp API + nơi lưu trạng thái**, không tự tạo Pod hay điều khiển database. Muốn hiện thực hóa ý định trong `spec`, phải có controller/operator hoặc một hệ thống khác đọc CR rồi thực hiện công việc.

```mermaid
flowchart TD
    CRD["CRD: định nghĩa loại API, schema, versions"] --> API["Kubernetes API Server / etcd"]
    USER["GitOps / kubectl: tạo Custom Resource"] --> API
    API --> CR["CR: spec trạng thái mong muốn"]
    CR --> CTRL["Controller / Operator: watch + reconcile"]
    CTRL --> STS["StatefulSet / Deployment / Service"]
    CTRL --> PV["PVC / PV / volume và dữ liệu"]
    CTRL --> EXT["API ngoài cluster: database, bucket, DNS..."]
    CTRL -. "status, finalizer, Events" .-> CR
    WH["Admission / Conversion webhook"] -. "xác thực, chuyển đổi API" .-> API
```

### 2.1. Phân biệt các thành phần

| Thành phần | Bản chất | Điều cần nhớ khi nâng cấp/gỡ |
| --- | --- | --- |
| **CRD** | Tài nguyên `apiextensions.k8s.io/v1` có phạm vi cluster, khai báo `group`, `names`, `scope`, `versions` và schema. | Xóa CRD sẽ xóa tất cả CR thuộc loại đó; ảnh hưởng toàn cluster, kể cả CR ở namespace khác. |
| **CR (custom resource)** | Đối tượng cụ thể như `CacheCluster/shop-cache`, có `spec` và đôi khi `status`. | Xóa CR có thể kích hoạt cleanup của operator hoặc garbage collection; rủi ro dữ liệu phụ thuộc logic controller. |
| **Controller/operator** | Chương trình watch CR, so sánh trạng thái mong muốn với thực tế và reconcile. | Gỡ controller có thể để lại CR và tài nguyên phụ, nhưng cũng làm finalizer và hoạt động khôi phục mất người xử lý. |
| **Admission webhook** | Kiểm tra, sửa đổi hoặc từ chối thao tác API khi được gọi. | Xóa Service/webhook sai thứ tự có thể làm lệnh tạo/cập nhật/xóa bị chặn, phụ thuộc `failurePolicy` và rule. |
| **Conversion webhook** | Chuyển đổi object giữa các phiên bản API của cùng CRD. | Nếu webhook ngừng hoạt động khi còn dữ liệu/phiên bản cần conversion, request `get/list/watch` hoặc cập nhật có thể thất bại. |
| **Finalizer** | Khóa trong `metadata.finalizers` trì hoãn xóa cho tới khi controller hoàn tất cleanup. | Nếu controller mất, CR có thể kẹt xóa; bỏ finalizer bằng tay có thể để lại tài nguyên ngoài cluster hoặc bỏ qua bảo vệ dữ liệu. |
| **Owner reference / Garbage collector** | Liên kết sở hữu giữa các đối tượng Kubernetes để hỗ trợ xóa phụ thuộc. | Xóa owner có thể khiến dependent resource bị xóa; cần xét policy và quy tắc namespace/scope. |

### 2.2. Dữ liệu của extension nằm ở đâu?

Một phần mở rộng có thể sở hữu nhiều loại trạng thái khác nhau:

| Lớp dữ liệu | Ví dụ | Xóa CRD có tự khôi phục được không? |
| --- | --- | --- |
| **CR lưu trong etcd** | `DatabaseCluster`, `BackupPolicy`, các trường `spec/status`. | **Không**: xóa CRD sẽ làm các CR tương ứng bị xóa; tạo lại CRD không mang chúng trở lại. |
| **Workload Kubernetes** | StatefulSet, Pod, Service, ConfigMap, Secret do operator tạo. | Không có bảo đảm chung; ownerReferences, finalizer và logic operator quyết định tác động. |
| **Volume chứa dữ liệu** | PVC/PV, database files, log và snapshot. | Có thể bị xóa bởi cleanup của operator hoặc theo reclaim policy; giữ CRD không đồng nghĩa bảo vệ bytes. |
| **Tài nguyên ngoài Kubernetes** | Cloud database, DNS zone, bucket, load balancer, tài khoản SaaS. | Không do Kubernetes GC trực tiếp kiểm soát; operator có thể gọi API xóa, hoặc để lại tài nguyên mồ côi. |
| **Cấu hình triển khai** | Helm values, manifest CRD, GitOps revision, image/tag operator. | Phải lưu qua Git/IaC/registry hoặc backup riêng. |
| **Điểm phục hồi và khóa** | Backup DB, CSI VolumeSnapshot, KMS key, certificate. | Cần kế hoạch backup/khôi phục độc lập, phù hợp phiên bản và bảo mật. |

Vì vậy, câu hỏi “đã backup CRD chưa?” và “đã backup database chưa?” là **hai câu hỏi khác nhau**. Một bản export YAML CRD/CR có thể tái dựng cấu hình nhưng không chứa dữ liệu ứng dụng trên PVC hoặc trong cloud database. Ngược lại, snapshot PVC không tái tạo CR, finalizer, RBAC, Secret và cấu hình controller.

## 3. Ví dụ CRD và CR: chỉ định nghĩa API, chưa có operator

Giả sử chúng ta muốn cung cấp API `CacheCluster` cho các nhóm ứng dụng. Đây là ví dụ **phục vụ học tập**, không phải operator hoàn chỉnh và không nên áp dụng trong production nếu chưa có controller, kế hoạch sở hữu dữ liệu và RBAC tương ứng.

### 3.1. Định nghĩa CRD ở phạm vi cluster

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: cacheclusters.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    plural: cacheclusters
    singular: cachecluster
    kind: CacheCluster
    shortNames:
      - cc
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - replicas
              properties:
                replicas:
                  type: integer
                  minimum: 1
                  maximum: 9
                storageSize:
                  type: string
                  description: "Dung lượng do controller diễn giải, ví dụ 10Gi"
            status:
              type: object
              properties:
                readyReplicas:
                  type: integer
                  minimum: 0
      subresources:
        status: {}
```

Các điểm cần phân biệt:

- `metadata.name` của CRD phải có dạng `<plural>.<group>`; CRD có phạm vi **cluster**, dù `scope: Namespaced` khiến các CR cụ thể nằm trong namespace.
- `versions[].served` cho biết API Server có phục vụ version ấy không; `storage` chỉ định **một version đích dùng để lưu trữ**. Có thể phục vụ nhiều version nhưng chỉ một version được chọn làm storage ở cấu hình hiện thời.
- `openAPIV3Schema` cung cấp validation/defaulting/pruning theo semantics của Kubernetes. Schema mô tả hình dạng dữ liệu, **không thực thi nghiệp vụ**.
- `subresources.status` cho phép controller cập nhật `status` riêng qua status subresource; người dùng sửa `spec` không đồng nghĩa được thay status.
- `storageSize` ở ví dụ là chuỗi minh họa; không có controller thì không tạo PVC và không có cơ chế kiểm tra dung lượng hoặc backup.

### 3.2. Custom resource cụ thể

```yaml
apiVersion: platform.example.com/v1alpha1
kind: CacheCluster
metadata:
  name: shop-cache
  namespace: shop
spec:
  replicas: 3
  storageSize: 10Gi
```

Sau khi CRD đã `Established`, API Server có thể lưu đối tượng trên. Nhưng **nếu không có controller hỗ trợ `CacheCluster`**, Kubernetes sẽ không tự tạo ba Pod, StatefulSet hay PVC. `spec.replicas: 3` chỉ là mong muốn được lưu trong CR.

Một operator thực sự có thể đọc CR rồi tạo StatefulSet/PVC, ghi status, gắn finalizer để dọn tài nguyên cloud hoặc tạo backup. Các hành động này hoàn toàn phụ thuộc chương trình operator và chính sách cài đặt, không phải hành vi mặc định của CRD.

### 3.3. Lệnh đọc trạng thái CRD và các CR

```bash
# Tài nguyên giả định đã được cài trong cluster/lab
kubectl get crd cacheclusters.platform.example.com
kubectl describe crd cacheclusters.platform.example.com
kubectl get crd cacheclusters.platform.example.com -o yaml

# Dùng tên đầy đủ để tránh nhập nhằng với tài nguyên khác
kubectl get cacheclusters.platform.example.com -A
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl api-resources --api-group=platform.example.com
```

Nếu CRD chưa tồn tại, các lệnh đọc CR sẽ thất bại vì API Server không nhận diện kind ấy. Điều này không chứng minh controller đã hoặc chưa xóa dữ liệu ở storage bên ngoài. Nếu người dùng không có quyền RBAC đọc CRD hoặc CR, lệnh có thể báo `Forbidden`; cần phân biệt với `NotFound`.

## 4. Vòng đời một phần mở rộng: sáu giai đoạn

Một extension đáng tin cậy cần thiết kế vòng đời từ **trước khi tạo CR đầu tiên** tới **sau khi gỡ hoàn toàn**:

```mermaid
flowchart LR
    A["Thiết kế API + ownership"] --> B["Cài CRD + controller/webhook"]
    B --> C["Tạo CR, reconcile workload"]
    C --> D["Nâng cấp schema / storage version"]
    D --> E["Sao lưu, chuyển quyền sở hữu, ngừng ghi"]
    E --> F["Gỡ controller/CR/CRD theo retention policy"]
    F --> G["Kiểm chứng dữ liệu còn hoặc đã xóa đúng"]
```

### Giai đoạn 1: Thiết kế hợp đồng dữ liệu và quyền sở hữu

Trước khi triển khai CRD, xác định:

1. **Scope:** CR là namespace-scoped hay cluster-scoped? Ai được tạo/sửa/xóa?
2. **API contract:** `spec` chứa gì, `status` phản ánh gì, schema validation và versioning ra sao?
3. **Reconciliation contract:** operator tạo những tài nguyên nào, đặt ownerReference/finalizer nào?
4. **Data contract:** dữ liệu có trên PVC, PV, object storage, DB cloud hay log ngoài cluster không?
5. **Deletion contract:** xóa CR có giữ volume và backup không? Có xóa cloud resources không? Có hỗ trợ orphan/adopt không?
6. **Recovery contract:** cần lưu gì để tái tạo CR và phục hồi dịch vụ; người dùng có được cài lại operator phiên bản cũ không?

Không viết một CRD “định nghĩa API cho xong” rồi để cleanup policy phụ thuộc ngẫu nhiên vào cách operator xử lý `delete`.

### Giai đoạn 2: Cài CRD, controller, webhook theo phụ thuộc

Khi cài lần đầu:

- Cài/đăng ký CRD và xác minh `Established` trước khi tạo CR.
- Cài controller/operator, ServiceAccount, RBAC và các dependency theo hướng dẫn release.
- Nếu dùng validating/mutating/conversion webhook, bảo đảm Service, endpoint, TLS certificate/CA bundle và các rule phù hợp được thiết lập trước khi webhook cần xử lý traffic thật.
- Tạo CR bằng version được phục vụ và xác minh reconcile tiến triển đến trạng thái thực tế mong muốn.
- Thiết lập monitoring và backup ngay từ lúc có CR/data production.

Thứ tự thực tế của chart/installer có thể khác: một số operator cần khởi động webhook trước khi cập nhật CRD, trong khi CRD phải có trước CR. **Theo dependency graph và runbook của sản phẩm**, không cố bắt mọi extension theo một chuỗi cứng nhắc.

### Giai đoạn 3: Vận hành và quan sát

Một controller tốt liên tục đối chiếu `spec` và trạng thái thực tế, ghi `status.conditions`/`observedGeneration`, Event và log. Nhưng không phải mọi operator đều xuất các trường giống nhau.

Đo cả hai phía:

- **Control plane của extension:** CRD `Established`, CR được API nhận, controller/leader khỏe, webhook/APIService hoạt động, RBAC cho phép reconcile.
- **Data plane của workload:** Pod Ready, Service có endpoint, PVC Bound/volume attach, database replication/quorum, tài nguyên cloud, request nghiệp vụ và backup hiện hành.

Một CR có `Ready=True` nhưng phụ thuộc cloud hỏng vẫn cần xác minh thực tế. Ngược lại, tạm thời mất controller có thể khiến workload cũ vẫn chạy nhưng không còn tự sửa lệch trạng thái.

### Giai đoạn 4: Nâng cấp CRD/controller

Nâng cấp có thể thay:

- Schema và quy tắc validation/defaulting.
- CRD `spec.versions[]` (version `served` và `storage`).
- Conversion strategy (None/Webhook), webhook Service, CA, compatibility.
- Dữ liệu `spec/status` đã lưu, semantics của controller và finalizer.
- Phiên bản Kubernetes, CRD API, operator image và dependency Helm/OLM/GitOps.

Phải kiểm tra tương thích **đối với CR đang lưu**, không chỉ với CR mới. Một schema mới có field bắt buộc hoặc enum mới có thể làm những lần cập nhật object cũ thất bại; một controller mới có thể hiểu `spec` khác trước và đụng tới dữ liệu.

### Giai đoạn 5: Chuẩn bị gỡ hoặc thay operator

Phải trả lời rõ đang muốn:

- **Dừng quản lý nhưng giữ CR/data** để chuyển sang operator khác;
- **Xóa custom workload nhưng giữ dữ liệu** để có thể phục hồi sau này; hay
- **Xóa hoàn toàn cả CR, tài nguyên phụ và dữ liệu**, sau khi hết hạn retention/phê duyệt.

Ba mục tiêu này khác nhau về thứ tự và quyền cần dùng. Không lấy lệnh `helm uninstall` làm câu trả lời duy nhất nếu chưa biết chart cài những thành phần nào.

### Giai đoạn 6: Gỡ bỏ, kiểm chứng và duy trì backup

Ngay cả khi API không còn CRD, cần kiểm tra orphaned PV/PVC, external database/bucket, credential, backup, DNS và tài nguyên tính phí. Việc “không còn đối tượng trong `kubectl get`” **không phải bằng chứng dữ liệu đã được lưu an toàn hoặc xóa sạch theo chính sách**.

## 5. Rủi ro nghiêm trọng nhất: xóa CRD sẽ xóa custom resources

Theo semantics Kubernetes, khi xóa một CRD, các custom object thuộc CRD đó bị xóa. Sau này cài lại CRD **không tự khôi phục các object đã mất**. Đây là hành vi có phạm vi ảnh hưởng rất lớn vì CRD là tài nguyên cluster-scoped; nó có thể phục vụ CR từ nhiều namespace.

Ví dụ một CRD `databaseclusters.db.example.com` đang được 20 namespace sử dụng. Nếu xóa CRD ấy, không chỉ CR của namespace đang bảo trì mất mà **tất cả `DatabaseCluster` tương ứng** đều có nguy cơ bị xóa khỏi Kubernetes API.

```text
Trước khi xóa CRD:
  CRD databaseclusters.db.example.com
    |- team-a / DatabaseCluster orders
    |- team-b / DatabaseCluster billing
    |- team-c / DatabaseCluster reports

Xóa CRD:
  API Server dọn các CR của CRD trên toàn cluster
  (dữ liệu thực ngoài Kubernetes có thể bị controller/GC xử lý riêng)

Cài lại CRD cùng tên:
  Định nghĩa API trở lại, nhưng các CR cũ không tự xuất hiện
```

Không có một kết quả cố định đối với dữ liệu ở PV/cloud khi xóa CRD. Nó tùy vào thứ tự dọn CR, finalizer, controller còn chạy không, owner reference và policy của từng operator. **Chính sự không chắc chắn này** là lý do phải inventory và định nghĩa retention trước khi xóa.

### 5.1. Khác nhau giữa bốn thao tác

| Thao tác | CRD còn? | CR còn? | Workload/data có thể ra sao? |
| --- | --- | --- | --- |
| Gỡ Deployment/operator nhưng không đụng CRD | Thường còn. | Thường còn. | Pod/volume/cloud resource có thể vẫn chạy, nhưng không còn reconcile/finalizer xử lý. |
| Xóa một CR cụ thể | Còn. | CR ấy chuyển sang xóa rồi biến mất nếu cleanup hoàn tất. | Operator có thể xóa workload, PVC, backup hoặc cloud resource tùy chính sách. |
| Xóa CRD | **Mất.** | **Tất cả CR thuộc kiểu đó bị xóa.** | Phụ thuộc GC/operator/finalizer; có thể mất dữ liệu hoặc để lại tài nguyên mồ côi. |
| Xóa namespace chứa CR namespaced | CRD cluster-scoped vẫn còn. | CR thuộc namespace đó sẽ bị dọn theo cơ chế xóa namespace. | Finalizer/webhook/dependent resource có thể chặn xóa; PVC và Secret trong namespace cũng chịu rủi ro. |

Một số installer/Helm chart giữ CRD khi uninstall, trong khi chart khác quản lý CRD như resource thông thường và có thể xóa chúng. **Không suy đoán từ tên công cụ**: xem chart manifests, chính sách ownership và hướng dẫn tháo gỡ của phiên bản cụ thể.

### 5.2. Helm và GitOps có thể tạo hành vi bất ngờ

- Với **Helm 3**, các CRD đặt trong thư mục `crds/` của chart thường được cài khi install, nhưng **không tự động upgrade hay delete** như resource thông thường khi upgrade/uninstall. CRD được đặt trong `templates/` hoặc được quản lý bởi chart/ứng dụng khác có thể có vòng đời khác.
- Khi dùng **GitOps prune**, việc xóa một manifest khỏi Git có thể khiến controller GitOps đề nghị xóa tài nguyên đang quản lý. Nếu resource ấy là CRD, hậu quả có thể lan tới mọi CR.
- Với **OLM/operator lifecycle manager** hoặc công cụ quản lý khác, việc gỡ Subscription/CSV/controller không đồng nghĩa CRD/CR/data cũng bị xóa theo cùng chính sách. Kiểm tra tài liệu installer.

Nên phân tách **ownership CRD**, **ownership controller** và **ownership CR/data**. Quyền cập nhật controller không mặc nhiên bao gồm quyền xóa CRD.

## 6. Finalizer và garbage collection: an toàn nhưng dễ bị kẹt

Finalizer thường có dạng khóa tên miền, chẳng hạn:

```yaml
metadata:
  finalizers:
    - cache.platform.example.com/finalizer
```

Khi API Server nhận yêu cầu xóa CR có finalizer, nó ghi `metadata.deletionTimestamp` và giữ object ở trạng thái đang xóa cho đến khi **controller phụ trách** thực hiện cleanup rồi bỏ khóa. Cleanup có thể gồm ngừng ghi, tạo backup cuối, đóng kết nối, xóa hoặc giữ dịch vụ cloud theo policy.

### 6.1. Nếu xóa controller trước thì sao?

Nếu operator bị gỡ khi vẫn còn CR mang finalizer:

1. Người dùng yêu cầu xóa CR.
2. API Server đánh dấu CR đang xóa.
3. Không còn controller xử lý finalizer.
4. CR có thể bị kẹt `Terminating`; một số thao tác xóa namespace/CRD liên quan cũng có thể bị đình trệ.

Điều này **không đồng nghĩa** nên xóa finalizer ngay. Finalizer có thể là chốt bảo vệ cuối cùng để tránh mất dữ liệu hoặc rò rỉ tài nguyên cloud. Trước khi gỡ thủ công, cần xác định tác vụ cleanup nào đã chạy, dữ liệu có cần giữ không, external resource nào còn và phương án backup/rollback.

### 6.2. Xóa CR có thể kích hoạt xóa dữ liệu

Một operator database có thể coi việc xóa `DatabaseCluster` là lệnh xóa cả StatefulSet và PVC; operator khác giữ PVC hoặc tạo snapshot trước khi xóa. Với database managed ngoài cluster, operator có thể gọi API xóa instance. Không có một semantics retention chung do Kubernetes áp dụng cho mọi CRD.

Nếu operator tạo StatefulSet, cần kiểm tra thêm `persistentVolumeClaimRetentionPolicy` (nếu workload hỗ trợ và có cấu hình), PVC có bị xóa trực tiếp bởi controller không, và `PersistentVolume.spec.persistentVolumeReclaimPolicy` của PV đang dùng. Với `Delete`, thao tác xóa PVC/PV có thể dẫn tới xóa volume thực trên backend theo provisioner; với `Retain`, PV/data có thể còn nhưng phải được quản lý, tái gắn và bảo vệ đúng cách.

### 6.3. OwnerReferences và phạm vi garbage collection

Kubernetes garbage collector có thể xóa các dependent object dựa trên `metadata.ownerReferences`. Nhưng ownerReference có quy tắc scope; không thể giả định CR namespaced có quyền “sở hữu” hợp lệ một tài nguyên cluster-scoped theo mọi cách. Ngoài ra, xóa với propagation `Foreground`, `Background` hoặc `Orphan` có tác động khác nhau; finalizer và controller vẫn có thể ảnh hưởng.

**Quan trọng:** lựa chọn `--cascade=orphan` hoặc thao tác orphan một object không phải công thức chung bảo vệ dữ liệu. Nó có thể chỉ thay đổi garbage collection trong Kubernetes, trong khi operator vẫn có logic cleanup cloud resource riêng. Cần kiểm tra hành vi thật của implementation.

### 6.4. Quan sát finalizer và chủ sở hữu

```bash
# Điều chỉnh kind/name/namespace đúng cluster
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl describe cachecluster shop-cache -n shop

# Các đối tượng phía dưới mà operator có thể quản lý
kubectl get statefulset,deployments,services,pvc -n shop
kubectl get pv
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Đọc `metadata.finalizers`, `deletionTimestamp`, `ownerReferences`, label selector và Event. Từ PVC tìm PV rồi kiểm tra reclaim policy/storageClass; từ controller log xác định cleanup đã làm tới đâu. Không gỡ finalizer hoặc xóa PVC trên production khi chưa có bằng chứng.

## 7. Nâng cấp version CRD: served, storage và dữ liệu đang lưu

Một CRD có thể khai báo nhiều phiên bản API, chẳng hạn `v1alpha1` và `v1beta1`. Đây là hai cách trình bày của **cùng loại custom resource**, không phải hai tập dữ liệu độc lập.

### 7.1. `served` khác `storage`

| Trường | Ý nghĩa |
| --- | --- |
| `spec.versions[].served: true` | API Server nhận request đọc/ghi bằng version đó. |
| `spec.versions[].storage: true` | Version mà API Server sử dụng làm dạng lưu trữ mục tiêu cho object mới/cập nhật; đúng một version phải được đánh dấu storage trong spec. |
| `status.storedVersions[]` | Các version có thể vẫn đang tồn tại trong dữ liệu lưu trữ. |
| `spec.conversion.strategy` | Cách chuyển đổi CR giữa các version; `None` hoặc `Webhook`. |

Ví dụ hai version được phục vụ, version mới được chọn làm storage:

```yaml
spec:
  versions:
    - name: v1alpha1
      served: true
      storage: false
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                replicas:
                  type: integer
    - name: v1beta1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                replicas:
                  type: integer
```

Đây là **đoạn minh họa**, không phải CRD hoàn chỉnh để `kubectl apply`. Khi đổi `storage` sang version mới, Kubernetes **không tự viết lại toàn bộ object cũ ngay lập tức**. Có thể vẫn còn object ở representation cũ cho đến khi chúng được cập nhật/migrate. Vì vậy, không thể chỉ nhìn `storage: true` rồi xóa ngay version cũ khỏi CRD.

### 7.2. Conversion webhook và bẫy phụ thuộc ngược

Khi schema phiên bản mới khác phiên bản cũ, operator có thể dùng conversion webhook để chuyển đổi chính xác. API Server có thể cần gọi webhook khi client yêu cầu một served version khác dạng object đang lưu.

Nếu xóa Deployment/Service/Secret phục vụ webhook **trước** khi migrate object và cập nhật CRD, những request cần conversion có thể lỗi. Điều này làm tình huống tháo gỡ phức tạp: operator có thể vừa là chủ nhân của dữ liệu, vừa là dịch vụ cần thiết để **đọc dữ liệu cũ**.

Nếu chọn `conversion.strategy: None`, API Server không tự hiểu phép biến đổi ngữ nghĩa giữa hai schema; không dùng `None` khi cần chuyển tên, cấu trúc hoặc ý nghĩa field mà không có kế hoạch migration.

### 7.3. Migrate storage version theo trình tự

Một lộ trình khái niệm khi nâng `v1alpha1 → v1beta1`:

1. **Inventory:** xác nhận CRD, số lượng CR ở mọi namespace, những version đang served/stored và dữ liệu liên quan.
2. **Backup:** lưu CRD/CR manifests, config/controller version, dữ liệu phụ thuộc và bản khôi phục thử được.
3. **Chuẩn bị version mới:** schema, conversion webhook, RBAC, controller image và chiến lược tương thích cả object cũ/mới.
4. **Phục vụ song song:** trong giai đoạn chuyển tiếp, giữ version cũ được phục vụ khi client còn dùng; chỉ chuyển storage sau khi controller/webhook đủ khả năng.
5. **Migration thực sự:** dùng quy trình lưu trữ/migration được Kubernetes và operator hỗ trợ để **ghi lại các object cũ vào storage version mới**, có kiểm chứng; không giả định `kubectl get -o yaml` đã migrate vì chỉ là bản hiển thị từ API.
6. **Xác minh stored versions:** kiểm tra đối tượng cũ đã được migrate, client/webhook không cần version cũ và `status.storedVersions` được cập nhật bằng quy trình phù hợp.
7. **Ngừng served version cũ:** chỉ sau khi đủ bằng chứng và các workload dùng API cũ đã nâng cấp; kiểm tra requests, logs và khả năng rollback.

Tránh chỉnh trực tiếp `status.storedVersions` chỉ để “làm trạng thái đẹp” trước khi rewrite object. Nếu xóa version cũ khỏi schema/served khi dữ liệu chưa được migrate, có nguy cơ không đọc hoặc chuyển đổi được dữ liệu còn lưu.

### 7.4. Những thay đổi schema có thể phá compatibility

| Thay đổi | Rủi ro | Kiểm tra |
| --- | --- | --- |
| Thêm field `required` | Object cũ thiếu field có thể gặp lỗi khi update. | Inventory CR hiện có, defaulting/migration, thử server-side validation. |
| Giảm miền giá trị (enum/min/max) | Dữ liệu tồn tại không còn phù hợp schema mới. | Chạy thử trên bản sao, chuẩn bị dữ liệu chuyển đổi. |
| Đổi tên field/ý nghĩa field | Không chỉ là lỗi cú pháp; controller có thể hiểu sai trạng thái mong muốn. | Conversion logic có test với object cũ và mới. |
| Đổi `storage` version | Object cũ có thể vẫn được lưu dưới version cũ. | Migration và `status.storedVersions`. |
| Tắt `served` version cũ | Client/GitOps/operator cũ gọi API version đó có thể lỗi. | Thống kê API usage, nâng client trước. |
| Xóa webhook/CA/Service quá sớm | Request conversion/admission thất bại. | Health endpoint, cert, logs, kiểm tra dependency trước xóa. |
| Đổi scope hoặc tên resource | Không tương đương “rename” an toàn; có thể cần API/data migration lớn. | Thiết kế migration cấp ứng dụng, backup và phương án cutover. |

## 8. RBAC và bảo mật khi mở rộng Kubernetes

CRD là **đăng ký API ở phạm vi cluster**. Quyền tạo CRD thường có phạm vi rất rộng. CR cụ thể có thể chứa endpoint nội bộ, policy hoặc thông tin nhạy cảm trong `spec/status`; một số operator còn quản lý Secret, IAM role và tài nguyên cloud.

Các nguyên tắc:

- Cấp quyền **create/update/delete CRD** cho ít danh tính quản trị; tách khỏi quyền chỉnh CR của đội ứng dụng.
- Với CR namespaced, giới hạn quyền bằng Role/RoleBinding khi có thể; với CR cluster-scoped, dùng ClusterRole có kiểm soát.
- Controller chỉ được cấp những quyền cần để watch CR và reconcile đúng resource, namespace, Secret, PVC hoặc API ngoài.
- Audit thao tác xóa CRD/CR và cập nhật schema; ghi actor, timestamp, revision, plan/approval.
- Dùng admission/policy để ngăn xóa CRD production mà chưa có phê duyệt, nhưng bảo đảm webhook vẫn có thể phục vụ ngay cả khi thành phần phụ đang được nâng cấp.
- Bảo vệ backup/export CR vì chúng có thể chứa tên hệ thống, token/endpoint hoặc dữ liệu nhạy cảm; không đẩy tùy tiện vào log hoặc repository công khai.

Ví dụ một tài khoản có quyền `delete customresourcedefinitions` có thể xóa API của **mọi namespace**. Quyền ấy không nên tự động cấp cho pipeline deploy ứng dụng chỉ cần cập nhật một CR `CacheCluster`.

## 9. Preflight bắt buộc trước khi gỡ extension

Trước khi làm thay đổi phá hủy, kiểm tra theo thứ tự **phạm vi → tài nguyên → dữ liệu → phụ thuộc → khả năng khôi phục**.

### 9.1. Liệt kê toàn bộ CRD và CR đang dùng

```bash
# Ví dụ cho API platform.example.com
kubectl get crd cacheclusters.platform.example.com -o yaml
kubectl get cacheclusters.platform.example.com -A -o wide
kubectl api-resources --api-group=platform.example.com

# Kiểm tra các tài nguyên mà operator có thể tạo
kubectl get deployments,statefulsets,daemonsets,services,pvc -A
kubectl get pv

# Kiểm tra webhook/API extension có liên quan
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
```

Không dựa duy nhất vào `kubectl get all`: lệnh này **không bao phủ** tất cả kind, đặc biệt CRD/CR, PVC, Secret, RBAC, webhook và nhiều extension. Nếu operator hỗ trợ nhiều CRD, cần inventory **từng CRD** và mọi namespace.

Khi CRD `scope: Cluster`, các CR không nằm trong namespace; `-A` không tạo thêm phạm vi áp dụng. Đọc `spec.scope` để dùng lệnh/backup đúng.

### 9.2. Đọc metadata và policy tại dữ liệu thật

Với mỗi CR:

- `metadata.finalizers`, `deletionTimestamp` và `ownerReferences`;
- `spec` và `status.conditions`, gồm `observedGeneration` nếu operator hỗ trợ;
- child Deployment/StatefulSet/Service/Secret/PVC, label và ownerReferences;
- `PersistentVolume.spec.persistentVolumeReclaimPolicy`, StorageClass, snapshot và backup status;
- tài nguyên external do operator quản lý, cùng chính sách retain/delete và billing;
- dữ liệu nhạy cảm/credential để restore hoặc adopt vào controller mới.

Ví dụ:

```bash
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl get statefulset,pvc,services -n shop -o wide
kubectl get pv -o wide
kubectl get volumesnapshot -A
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`VolumeSnapshot` chỉ dùng khi cluster có CRD và CSI snapshot controller tương ứng. Nếu API không có resource này, lệnh báo lỗi; kiểm tra backup system thực tế thay vì suy ra không có backup.

### 9.3. Phân tích phụ thuộc gỡ bỏ

```mermaid
flowchart TD
    CR["CR còn được lưu"] --> FIN["Có finalizer?"]
    FIN --> CTRL["Controller phải còn đủ khả năng cleanup"]
    CR --> CONV["Cần conversion webhook để đọc/migrate?"]
    CONV --> WH["Webhook + Service + TLS phải còn"]
    CR --> OBJ["Có PVC/PV/cloud database/bucket?"]
    OBJ --> BACK["Backup, retention, phương án restore/adopt"]
    BACK --> DEC{"Giữ dữ liệu hay xóa dữ liệu?"}
    DEC -->|"Giữ"| RET["Orphan/Retain/migration theo runbook"]
    DEC -->|"Xóa có phê duyệt"| CLEAN["Cleanup + audit + verify"]
```

Đặt câu hỏi “có thể gỡ controller chưa?” **sau** khi xác minh finalizer, conversion và retention. Nếu điều kiện retention chưa được chứng minh, mặc định **dừng thao tác phá hủy**.

## 10. Runbook gỡ phần mở rộng theo hai mục tiêu

Không có một lệnh `kubectl delete` chung bảo đảm an toàn cho mọi operator. Dưới đây là **khung ra quyết định**; thao tác cụ thể phải theo tài liệu của extension và chính sách tổ chức.

### Phương án A: Gỡ controller nhưng giữ CR và dữ liệu để chuyển giao

Mục tiêu: thay operator cũ bằng bản mới/nhà cung cấp khác mà **không xóa dữ liệu**.

1. **Đóng băng thay đổi:** thông báo maintenance, tạm ngừng GitOps prune ngoài ý muốn, dừng automation có thể xóa hoặc tạo lại CRD.
2. **Inventory và backup:** lưu schema CRD, tất cả CR, controller configuration, Secret/PKI cần thiết; backup PVC/DB/external resource bằng công cụ phù hợp và kiểm tra restore.
3. **Xác định mô hình sở hữu:** operator mới có thể adopt child resources không? Có tương thích CRD schema, finalizer, ownerReferences và API version không?
4. **Giải quyết version migration:** nếu cần conversion webhook của operator cũ để đọc CR, giữ nó còn hoạt động cho tới khi object đã migrate và được xác nhận.
5. **Chuyển giao reconciliation có kiểm soát:** không để **hai controller đồng thời** quản lý cùng resource khi chưa có cơ chế leader/ownership rõ; tránh trường hợp một bên sửa tài nguyên và bên kia sửa lại liên tục.
6. **Chỉ gỡ controller cũ sau khi** operator mới hoặc quy trình thay thế đã nhận quyền sở hữu một cách được hỗ trợ. Không xóa CRD/CR nếu cần giữ trạng thái API.
7. **Kiểm tra end-to-end:** CR còn đủ, controller mới hội tụ, Pod/Service/EndpointSlice và dữ liệu hoạt động, backup tiếp tục chạy, external resources không bị nhân bản.

Nếu không tồn tại cơ chế chuyển giao được vendor hỗ trợ, cần kế hoạch migration có downtime/restore test riêng; không cố “adopt” StatefulSet/PVC bằng cách tự sửa ownerReferences/finalizers mà chưa kiểm chứng tác động.

### Phương án B: Gỡ hoàn toàn, chấp nhận xóa dữ liệu theo chính sách

Mục tiêu: kết thúc dịch vụ, xóa CR/workload/external resource và có bằng chứng dữ liệu đã được xử lý đúng retention.

1. **Phê duyệt phạm vi xóa:** namespace, mọi CR của CRD, owner dữ liệu và thời hạn retention/tuân thủ. Với CRD cluster-scoped, việc gỡ có thể ảnh hưởng toàn tổ chức.
2. **Tạo và kiểm tra backup cuối:** snapshot PVC **không đủ** nếu cần transaction-consistent DB; bảo đảm external backup, metadata và secret/KMS theo runbook.
3. **Ngừng nhận ghi/traffic:** drain ứng dụng theo phương án có kiểm soát, tránh update CR trong lúc cleanup.
4. **Đảm bảo controller, webhook và finalizer handler còn chạy:** quan sát log/health; quyết định xóa CR cụ thể trong phạm vi đã phê duyệt.
5. **Đợi cleanup hoàn tất:** xác minh CR biến mất, finalizer được xử lý, StatefulSet/PVC/PV/external resource đúng policy; không chỉ nhìn Pod `Terminating`.
6. **Kiểm tra CRD không còn CR cần bảo tồn:** chỉ sau đó mới cân nhắc xóa CRD và component controller/webhook theo hướng dẫn installer.
7. **Kiểm chứng hậu gỡ:** không còn reconcile tạo lại resource, không có backup/tài nguyên cloud bị xóa nhầm hoặc mồ côi ngoài kế hoạch, audit và billing đã đối soát.

Thứ tự gỡ có thể được operator cụ thể hướng dẫn khác đi, chẳng hạn chuyển retention mode hoặc bỏ binding trước khi delete CR. **Luôn ưu tiên deletion contract của chính operator**; khung này không cấp quyền để xóa dữ liệu không được phê duyệt.

### 10.1. Vì sao không được xóa CRD đầu tiên?

Xóa CRD trước khi inventory/backup làm mất những object CR cần dùng để:

- Biết tổng số database/cluster/backup đang tồn tại.
- Đọc `spec`, retention policy và danh tính external resource.
- Cho operator xử lý finalizer và hoàn tất cleanup theo một trình tự quan sát được.
- Migration sang API version/operator mới.
- Khôi phục các object từ backup đã kiểm thử.

Thêm nữa, việc xóa CRD khi conversion webhook hỏng hoặc CR đang terminating có thể gây khó khăn trong xử lý, không phải lối tắt đáng tin cậy.

## 11. Backup và phục hồi CRD: phải lưu những gì?

### 11.1. Định nghĩa và object chỉ là phần đầu

Một bộ backup extension cần ít nhất:

| Nhóm | Nội dung | Mục đích phục hồi |
| --- | --- | --- |
| CRD schema | `group/names/scope/versions/schema/subresources/conversion` và manifest nguồn. | Tạo lại API cùng kiểu dữ liệu tương thích. |
| CR objects | `metadata` cần thiết, `spec`, trường liên quan đến versioning và quan hệ dữ liệu; status theo nhu cầu forensic. | Tái dựng trạng thái mong muốn. |
| Operator/controller | Image digest, Helm chart/version/values, config, RBAC, leader election settings. | Reconcile đúng phiên bản/semantics. |
| Webhook + CA/TLS | Service, cert, CA bundle, conversion/admission config và endpoint. | Đọc object cũ, conversion và validation khi restore. |
| Workload/Kubernetes metadata | StatefulSet, PVC/PV, Secret/ConfigMap, Service, RBAC, NetworkPolicy. | Khôi phục ứng dụng và quan hệ phụ thuộc. |
| Application data | Database backup, WAL/PITR, PVC backup/snapshot, object store và queue. | Phục hồi dữ liệu thật, không chỉ YAML. |
| External resource | Cloud IDs, KMS keys, DNS, IAM, credential, backup location. | Khôi phục/adopt tài nguyên bên ngoài cluster. |
| Runbook/audit | Version compatibility, thứ tự khôi phục, checksum và kết quả diễn tập. | Đưa dịch vụ về trạng thái chạy được, theo đúng RPO/RTO. |

**Không** sao chép một file YAML chưa kiểm chứng rồi tuyên bố backup hoàn chỉnh. Export CR qua `kubectl get -o yaml` có thể chứa metadata do server sinh ra như `resourceVersion`, `uid`, `managedFields`, `status`; các trường này **không nên được áp dụng lại một cách máy móc** sang cluster mới. Cần dùng công cụ backup/migration hiểu Kubernetes metadata và có cơ chế bảo vệ dữ liệu nhạy cảm.

### 11.2. Lệnh export để kiểm kê, không phải backup production đầy đủ

```bash
# Ví dụ: chạy trong môi trường được cấp quyền và lưu đầu ra vào nơi bảo mật
kubectl get crd cacheclusters.platform.example.com -o yaml
kubectl get cacheclusters.platform.example.com -A -o yaml

# Tập tài nguyên khác cần được kiểm kê/backup riêng
kubectl get pv -o yaml
kubectl get statefulsets,pvc -A -o yaml
```

Lệnh chỉ đưa nội dung ra stdout; hệ thống backup cần lưu ở nơi mã hóa, phân quyền, có chính sách retention và bằng chứng có thể restore. CRD/CR có thể chứa các trường cấu hình nhạy cảm, nên tránh copy trực tiếp vào ticket công khai. Xóa CRD rồi khôi phục từ export cũng có nguy cơ thiếu dữ liệu runtime, CR UID/ownerReferences và trạng thái ngoài cluster.

### 11.3. Etcd snapshot có cứu được CRD và CR không?

Snapshot trạng thái etcd **có thể** chứa dữ liệu API CRD và CR được lưu trong etcd tại mốc chụp, nhưng phục hồi etcd là thao tác control plane lớn với yêu cầu topology/version/quorum/PKI cụ thể. Nó không tự khôi phục bytes của PVC bình thường hay external cloud resources; không nên dùng restore etcd như cách rollback thường ngày chỉ cho một CRD bị xóa.

Nếu chỉ cần phục hồi CRD/CR, ưu tiên cơ chế backup/restore resource cấp ứng dụng được hỗ trợ với thứ tự CRD → webhook/controller → CR và kiểm chứng external data. Phải cân nhắc nguy cơ **operator tạo resource trùng** khi CR được áp lại nhưng cloud database cũ còn tồn tại.

### 11.4. Thử restore trước khi gỡ

Diễn tập nên chứng minh:

1. Cluster thử có version Kubernetes/CRD/controller phù hợp và network/storage hoạt động.
2. Restore schema cùng các version cần thiết trước khi restore CR.
3. Conversion webhook và admission không chặn việc đọc/áp object cũ.
4. CR được controller mới/đúng phiên bản xử lý; không vô tình tạo external resource trùng hoặc xóa bản đang chạy.
5. Data volume/database được khôi phục từ backup nhất quán, có Secret/credential/KMS.
6. Service, EndpointSlice, Ingress/Gateway và DNS được xác minh theo môi trường; không gửi nhầm traffic hoặc email/payment sang production.
7. Thời gian phục hồi và mức mất dữ liệu đo được đáp ứng RTO/RPO.

## 12. Chẩn đoán các sự cố vòng đời phổ biến

### 12.1. CRD tồn tại nhưng CR không reconcile

**Dấu hiệu:** `kubectl get crd` cho thấy `Established=True`, tạo CR thành công, nhưng không có StatefulSet/PVC.

**Giả thuyết:** Không có controller, controller crash, không watch namespace/CR version, RBAC `Forbidden`, leader election lỗi, schema/field không được controller hiểu hoặc external API không truy cập được.

**Điều tra:** Kiểm tra operator Deployment/Pod logs, ServiceAccount/RBAC, CR conditions/Events, namespace watch config và kết nối API. Nhớ rằng CRD tự nó **không** làm reconcile.

### 12.2. CR kẹt `Terminating` sau uninstall operator

**Dấu hiệu:** CR có `deletionTimestamp` và `finalizers`, controller Pod đã bị gỡ.

**Giả thuyết:** Không còn process có quyền hoàn tất finalizer, webhook đang lỗi hoặc external cleanup bị mắc.

**Điều tra:** Xác định finalizer do ai sở hữu, xem backup, PVC/PV, cloud IDs và log cleanup trước khi operator bị gỡ. Nếu có thể, khôi phục đúng operator phiên bản tương thích để xử lý finalizer. Nếu phải xử lý thủ công, cần phê duyệt và chứng minh đã thực hiện/chấp nhận hậu quả cleanup tương đương. Không xóa finalizer mù quáng.

### 12.3. `get/list` CR báo lỗi conversion webhook

**Dấu hiệu:** API Server báo conversion failed hoặc không gọi được webhook; CRD vẫn còn.

**Giả thuyết:** Service/Pod webhook đã bị xóa, TLS/CA bundle lỗi, NetworkPolicy chặn, conversion code không hiểu old version hoặc API vẫn còn object stored ở version cũ.

**Điều tra:** Kiểm tra `spec.conversion` và `status.storedVersions` của CRD, Service/endpoints/certificate/webhook logs, lộ trình migration. Khôi phục webhook tương thích hoặc thực hiện migration chính thức trước khi ngừng served version. Không giả định đổi `conversion.strategy` sang `None` sẽ giữ nguyên ý nghĩa dữ liệu.

### 12.4. Sau khi cài lại CRD, toàn bộ CR cũ biến mất

**Dấu hiệu:** CRD đã được tạo lại cùng tên; `kubectl get <kind> -A` trả tập rỗng.

**Nguyên nhân:** Việc xóa CRD trước đó đã xóa các CR; cài lại định nghĩa chỉ cung cấp API, không tái tạo instance.

**Hướng xử lý:** Dừng các controller có khả năng tạo lại/xóa tài nguyên bất ngờ; đối chiếu backup CR/metadata và dữ liệu cloud/PV còn lại, kiểm tra version/webhook, rồi phục hồi với quy trình adopt/migration được hỗ trợ. Không tạo CR mới đại trà trước khi biết external resource có còn hay không.

### 12.5. PVC biến mất hoặc PV đang ở trạng thái Released

**Dấu hiệu:** Sau khi delete CR, StatefulSet/PVC cũng bị dọn; PV biến mất hoặc có `Released`.

**Giả thuyết:** Controller cleanup xóa PVC, garbage collection theo owner reference, retentionPolicy của StatefulSet hoặc PV reclaimPolicy quyết định xóa/giữ volume backend.

**Điều tra:** Đọc sự kiện/ownerReferences, reclaimPolicy, CSI provisioner logs và inventory snapshot/backup. Nếu reclaimPolicy là `Delete`, data backend có thể đã bị dọn; không tự tạo PVC mới với cùng tên rồi cho rằng data cũ tồn tại.

### 12.6. GitOps cứ tạo lại CR hoặc xóa tài nguyên sau khi gỡ

**Dấu hiệu:** Người vận hành xóa bằng tay nhưng vài phút sau CRD/CR quay lại, hoặc việc sửa Git khiến nhiều CR bất ngờ bị prune.

**Giả thuyết:** Một hay nhiều bộ điều khiển GitOps/Helm/operator cùng sở hữu các tài nguyên; reconcile vẫn bật.

**Điều tra:** Xác định source of truth, controller ownership/annotations, chính sách prune và thứ tự đồng bộ. Thực hiện thay đổi ở nguồn quản lý, với maintenance/retention guard có phê duyệt; không chỉ thao tác `kubectl delete` rồi hy vọng cluster giữ nguyên.

### 12.7. Namespace kẹt `Terminating`

**Dấu hiệu:** Xóa namespace nhưng không thể hoàn tất, còn CR finalizer hoặc discovery lỗi do API extension/webhook.

**Điều tra:** Kiểm tra CR còn lại, finalizer handler, sức khỏe CRD/APIService/conversion, Events và quyền truy cập. Đừng ép xóa finalizer namespace trước khi nhận diện mọi resource bên trong: điều đó có thể làm resource bị mồ côi, khó quản lý hoặc mất dấu dữ liệu.

## 13. Các kịch bản quyết định

### Kịch bản A: Gỡ operator để đổi nhà cung cấp nhưng phải giữ PVC

Một operator `DatabaseCluster` quản lý ba StatefulSet và các PVC chứa dữ liệu sản xuất. Chart phiên bản mới có mô hình CRD khác. Nhóm dự định chạy `helm uninstall old-db-operator` rồi xóa CRD cũ “cho sạch”.

**Phân tích:** Gỡ operator có thể làm các finalizer không còn người xử lý; xóa CRD sẽ xóa các CR và có thể kích hoạt/làm thay đổi chuỗi cleanup. PVC/PV còn hay mất phụ thuộc chính sách của operator và storage. Cần inventory, backup DB nhất quán, kiểm tra retention, conversion/storage version và khả năng adopt trước.

**Cách làm:** Dùng runbook migration do các vendor hỗ trợ hoặc restore sang cluster/cụm mới; chỉ decommission API cũ khi dữ liệu và workload đích đã được kiểm chứng. Không coi `Retain` ở một cấp là bằng chứng tất cả cấp khác đều giữ dữ liệu.

### Kịch bản B: CR có finalizer nhưng controller đã bị xóa

Một `CacheCluster` kẹt `Terminating` vì finalizer `cache.platform.example.com/finalizer`. Nhóm đề nghị xóa finalizer trực tiếp qua API.

**Phân tích:** Finalizer có thể đang bảo vệ tác vụ snapshot/xóa bucket hoặc giải phóng IP/credential. Xóa khóa không chạy cleanup.

**Cách làm:** Truy vết controller owner, log và external resource; xác minh backup/retention. Khôi phục controller đúng phiên bản để hoàn tất nếu được; chỉ cleanup thủ công sau khi đã làm rõ và phê duyệt hệ quả dữ liệu/bảo mật.

### Kịch bản C: Nâng `v1alpha1 → v1beta1`, conversion webhook ngừng hoạt động

CRD mới phục vụ `v1beta1`; `status.storedVersions` vẫn có `v1alpha1`. Đội vận hành xóa Service webhook của release cũ và một số request `kubectl get` bắt đầu lỗi.

**Phân tích:** Đổi `storage=true` không tự migrate object cũ. Nếu cần conversion từ `v1alpha1`, webhook phải phục vụ đến khi dữ liệu được chuyển đổi và cách truy cập cũ được ngừng một cách tương thích.

**Cách làm:** Khôi phục conversion path, migrate và xác minh object persisted, sau đó cập nhật stored version và dỡ đường cũ theo hướng dẫn. Không sửa `status.storedVersions` để che chênh lệch.

### Kịch bản D: Xóa CRD rồi cài lại, cloud database vẫn tồn tại

CRD `ManagedDatabase` bị xóa; một cloud database vẫn tồn tại và tiếp tục tính phí. Nhóm khôi phục CR từ backup nhưng controller mới muốn tạo thêm database.

**Phân tích:** Tên CR mới/UID có thể không khớp resource identifier mà operator trước đây quản lý. Có nguy cơ **duplicate data source**, lệch DNS/Secret và chi phí cao hoặc ghi vào nhầm database.

**Cách làm:** Đối chiếu external IDs, owner/credential, adoption/import workflow, network và dữ liệu trước khi cho controller reconcile. Nếu không có cơ chế adopt được hỗ trợ, phục hồi bằng đường riêng thay vì tự gán ownerReference.

### Kịch bản E: Extension không còn dùng nhưng CRD có nhiều namespace phụ thuộc

Một nhóm muốn xóa CRD vì namespace của họ không còn CR nào. Inventory `-A` cho thấy các namespace khác vẫn sử dụng cùng kiểu resource.

**Phân tích:** CRD là API cluster-scoped; xóa CRD phá mọi CR tương ứng bất kể namespace. Đây là thao tác vượt quyền sở hữu dữ liệu của một nhóm.

**Cách làm:** Chỉ dọn CR riêng của namespace sau khi kiểm tra deletion contract; giữ CRD cho các tenant còn lại. Thay đổi CRD phải có approval ở phạm vi cluster.

## 14. Bài thực hành tự đánh giá

### Bài A: Dự đoán tác động xóa

Cluster có CRD `databaseclusters.db.example.com` và 10 CR ở bốn namespace. Operator còn chạy, mỗi CR tạo StatefulSet/PVC. Một người muốn xóa CRD để gỡ “phần API không cần thiết”.

**Câu hỏi:** Những CR nào bị ảnh hưởng? Dữ liệu PVC có chắc chắn còn không? Kiểm tra gì trước?

**Đáp án định hướng:** Mọi CR thuộc CRD trên toàn cluster đều bị xóa, không chỉ CR trong namespace của người thao tác. PVC/PV và dữ liệu cloud không có kết quả chung; cần đọc finalizer/ownerReferences, StatefulSet/PVC retention, PV reclaimPolicy, operator cleanup contract và backup. Phải có phê duyệt cấp cluster và dữ liệu trước khi xóa.

### Bài B: Thứ tự tháo gỡ

Một CR có finalizer, controller quản lý đã bị scale về 0, conversion webhook của controller còn đang được CRD dùng. Người vận hành định xóa tiếp Service webhook và xóa CRD.

**Câu hỏi:** Hai rủi ro lớn nhất? Đề xuất trình tự xử lý thay thế.

**Đáp án định hướng:** Finalizer không được hoàn tất vì controller ngừng; conversion requests có thể lỗi khi webhook biến mất. Trước hết xác nhận backup/retention, khôi phục controller/webhook tương thích, di chuyển stored data nếu cần, xử lý CR/finalizer theo hợp đồng xóa và chỉ dọn CRD sau khi đủ điều kiện.

### Bài C: Storage version có thực sự được migrate?

CRD có `v1alpha1: served=true, storage=false` và `v1beta1: served=true, storage=true`. `status.storedVersions` vẫn liệt kê cả hai. Một kỹ sư nói “vì `kubectl get -o yaml` hiển thị `apiVersion: .../v1beta1` nên có thể xóa v1alpha1 ngay”.

**Đáp án định hướng:** Không thể suy ra từ API representation: API Server có thể convert dữ liệu cũ để trả về served version mới. Cần storage version migration có kiểm chứng và xử lý storedVersions đúng quy trình trước khi ngừng hỗ trợ version cũ.

### Bài D: Thiết kế retention cho operator

Một custom resource `AnalyticsCluster` quản lý database chứa dữ liệu 90 ngày; tổ chức yêu cầu khi gỡ operator phải giữ dữ liệu 30 ngày và có thể khôi phục trong một cluster khác.

**Yêu cầu:** Đề xuất những thông tin và kiểm chứng cần có trước khi uninstall.

**Đáp án định hướng:** Có backup database/application-consistent và restore test; snapshot hoặc bản sao lưu độc lập khỏi failure domain; inventory CRD/CR và schema/versions; PVC/PV reclaim policy; dữ liệu ngoài cluster/KMS/Secret; vị trí/khả năng truy cập backup; controller/finalizer cleanup contract; quy trình restore trên cluster mới, kiểm chứng dữ liệu và RTO/RPO. Đừng chỉ dựa vào Helm release history.

### Bài E: Quyền RBAC

Một pipeline của đội `payments` chỉ cần thay `spec.replicas` của một CR ở namespace `payments` nhưng được cấp quyền `delete customresourcedefinitions` toàn cluster.

**Câu hỏi:** Rủi ro và hướng giảm quyền là gì?

**Đáp án định hướng:** Pipeline có thể xóa CRD dùng chung và mất CR của nhiều namespace. Cấp Role/RoleBinding cho tài nguyên CR và namespace cần thiết, không cấp quyền CRD cluster-wide; tách approval và audit cho thay đổi CRD.

## 15. Checklist hiện trường: “gỡ extension” có an toàn chưa?

- [ ] Biết rõ installer/owner: Helm, GitOps, OLM, custom operator hoặc managed platform.
- [ ] Liệt kê toàn bộ CRD và CR theo namespace/scope, không dùng mỗi `kubectl get all`.
- [ ] Phân biệt xóa CR, CRD, controller, webhook và namespace; hiểu phạm vi ảnh hưởng.
- [ ] Xác định tất cả finalizer, ownerReferences, child workloads, PVC/PV và external resources.
- [ ] Đọc retention/delete semantics của operator, StatefulSet/PVC/PV và storage backend.
- [ ] Có backup CRD/CR + config/controller version + Secret/PKI và **dữ liệu thực** độc lập.
- [ ] Có bằng chứng restore data và CR trên môi trường tương thích, đủ quyền và khóa.
- [ ] Kiểm tra `spec.versions[].served/storage`, `status.storedVersions`, conversion webhook và nhu cầu migration.
- [ ] Xác minh webhook admission/conversion vẫn hoạt động khi các CR còn được đọc/xóa.
- [ ] Đặt đúng mục tiêu: chuyển giao giữ dữ liệu hay gỡ hoàn toàn đã được phê duyệt.
- [ ] Đảm bảo GitOps/Helm/operator không tự tạo lại hoặc prune tài nguyên ngoài dự kiến.
- [ ] Không xóa finalizer thủ công khi chưa xác minh cleanup và chấp nhận hệ quả.
- [ ] Sau thay đổi, kiểm chứng Pod Ready, Service/EndpointSlice, PVC/PV, cloud IDs, backup, logs và billing.
- [ ] Ghi lại audit, version, mốc backup, phương án rollback/restore và kết quả kiểm thử nghiệp vụ.

**Ghi nhớ:** CRD định nghĩa **loại API**; CR lưu **trạng thái mong muốn**; controller/operator biến trạng thái đó thành workload và dữ liệu thực. **Xóa CRD sẽ xóa các CR**, còn xóa CR/controller có thể kích hoạt hoặc làm kẹt chuỗi cleanup liên quan tới PVC, PV, finalizer và tài nguyên cloud. Hãy kiểm tra rõ *ai sở hữu tài nguyên nào, dữ liệu nào phải giữ, phiên bản nào còn được lưu và khôi phục bằng cách nào* trước khi gỡ bất kỳ phần mở rộng Kubernetes nào.
