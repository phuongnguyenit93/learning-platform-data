# Đánh giá phạm vi pruning trước một lần đồng bộ

Pruning là phần của một lần đồng bộ cho phép xóa các tài nguyên live được Application quản lý nhưng không còn thuộc trạng thái mong muốn. Trước khi bật lựa chọn này, người vận hành phải giải thích được từng đối tượng sắp bị xóa, nguyên nhân nó biến mất khỏi desired và những thành phần có thể bị ảnh hưởng tiếp theo.

Bài học thuộc chương **Đồng bộ thủ công** của module **DEVOPS_ARGO_CD**. Trọng tâm là đánh giá phạm vi xóa trước manual sync trong quy trình GitOps: dùng Git xác định ý định, dùng manifest đã render xác định tập desired và dùng dữ liệu cluster kiểm tra tác động thực tế.

## 1. Bắt đầu từ tài nguyên, không bắt đầu từ số file bị xóa

Một commit xóa một file chưa chắc xóa đúng một Kubernetes object. File có thể chứa nhiều tài liệu YAML, là values của Helm hoặc là cấu hình generator của Kustomize. Ngược lại, không xóa file nào vẫn có thể khiến nhiều resource biến mất khỏi kết quả render.

Những thay đổi thường làm tập desired thay đổi:

| Thay đổi nguồn | Khả năng xảy ra ở manifest cuối |
|---|---|
| Xóa một YAML resource | Object đó không còn được khai báo |
| Đổi `metadata.name` | Object tên mới được tạo, tên cũ có thể cần prune |
| Đổi namespace của resource | Danh tính ở namespace cũ và mới khác nhau |
| Tắt một Helm feature qua values | Những template có điều kiện có thể không còn xuất hiện |
| Đổi Kustomize overlay hoặc bỏ một base | Một nhóm object biến mất khỏi desired |
| Đổi nội dung ConfigMap generator có hash | Tên ConfigMap mới xuất hiện, tên trước trở thành dư thừa |
| Đổi Application sang path khác | Tập resource có thể thay đổi rộng hơn commit ứng dụng thông thường |

Vì thế, review Git diff cần đi cùng review manifest. Câu “chỉ sửa values” không mô tả đủ phạm vi xóa.

### Ví dụ đổi tên

```diff
 kind: Service
 metadata:
-  name: inventory-api
+  name: inventory-public
```

Đây không phải đổi nhãn hiển thị của cùng một object. Nếu tên Service cũ được client sử dụng, việc tạo Service mới và xóa Service cũ đòi hỏi xem xét đường truy cập cùng thời điểm chuyển đổi.

## 2. Hiểu tập ứng viên prune và tập thực sự được xóa

Có thể dùng mô hình khái niệm sau:

```text
L = các tài nguyên live được Argo CD theo dõi cho Application
D = các tài nguyên desired ở đúng nguồn/revision đang đánh giá
C = tài nguyên có trong L nhưng không có danh tính tương ứng trong D
```

`C` là điểm bắt đầu để xem xét pruning. Đây chưa phải cam kết rằng mọi phần tử sẽ được xóa trong operation. Phạm vi lựa chọn resource, quyền, sync options, yêu cầu xác nhận, phase/wave và trạng thái chạy đều có thể ảnh hưởng kết quả.

Định danh cần ghi đủ:

```text
cluster + API group + kind + namespace + name
```

Resource cấp cluster không có namespace. API version có thể được chuyển đổi giữa các phiên bản của cùng API; không nên chỉ so sánh chuỗi YAML bằng mắt để kết luận một object đã đổi danh tính.

```mermaid
flowchart TD
    A[Đúng Application và revision] --> B[Render tập desired]
    B --> C[Đối chiếu tài nguyên live được quản lý]
    C --> D[Liệt kê ứng viên prune]
    D --> E[Kiểm tra dependency và dữ liệu]
    E --> F[Kiểm tra phạm vi operation và options]
    F --> G[Preview và quyết định triển khai]
    G --> H[Theo dõi kết quả xóa thực tế]
```

Một đánh giá tốt giải thích cả lý do object nằm trong tập ứng viên và lý do có thể xóa nó trong lần này.

## 3. Xác nhận Application thực sự quản lý đối tượng nào

Không phải mọi object trong namespace đích đều thuộc Application. Namespace có thể chứa tài nguyên do đội khác, operator, người vận hành hoặc Application khác quản lý.

Argo CD có các phương pháp tracking dùng annotation hoặc label. Cách cấu hình thực tế quyết định metadata nào có ý nghĩa nhận diện ownership; chỉ thấy một label giống tên app chưa đủ để tự kết luận. Khi nhiều Argo CD instance cùng quản lý cluster, thông tin installation cũng cần được xét. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Thao tác đọc ví dụ:

```bash
argocd app get inventory-staging --refresh
argocd app get inventory-staging -o tree
kubectl get service inventory-api -n inventory-staging -o yaml
```

Đọc metadata tracking trên object thật và đối chiếu cấu hình instance. Không đổi hoặc xóa tracking metadata để làm danh sách prune trông ngắn lại; việc đó có thể che giấu chuyển giao ownership chưa hoàn tất.

### Phân biệt resource trực tiếp và resource con

Deployment có thể do Application khai báo trực tiếp, còn ReplicaSet và Pod do Kubernetes controller tạo. Xóa Deployment có thể dẫn tới xóa những resource con dù chúng không xuất hiện thành từng ứng viên prune độc lập.

Ngược lại, một object được công cụ khác sao chép hoặc sinh ra không đương nhiên là đối tượng Argo CD được phép prune. Cây resource hỗ trợ nhìn quan hệ; vẫn cần xác minh nguồn quản lý thay vì lấy toàn bộ cây làm danh sách xóa.

## 4. Cố định đúng phiên bản sẽ được đồng bộ

Phạm vi pruning phải gắn với bộ đầu vào cụ thể. Ghi tối thiểu:

- Argo CD instance, tên/namespace Application và project.
- Cluster cùng namespace đích.
- Repository, path hoặc chart.
- Revision đã giải quyết, values và những override có ảnh hưởng.
- Với nhiều nguồn: revision của từng nguồn theo đúng vị trí hoặc tên nguồn.
- Phạm vi sync đầy đủ hay chỉ một tập resource.

Ví dụ một Application một nguồn Git:

```bash
argocd app manifests inventory-staging --revision REPLACE_WITH_COMMIT_SHA
argocd app diff inventory-staging --revision REPLACE_WITH_COMMIT_SHA
```

Thay placeholder bằng commit thật. `app manifests` cho phép xem manifest tại revision cụ thể; với nhiều nguồn cần chọn bộ revision tương ứng, không suy rằng một SHA đại diện mọi nguồn. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

`app diff` so sánh live với revision được yêu cầu. Khi đưa vào script, xử lý mã thoát theo ý nghĩa của lệnh; có khác biệt và lỗi thực thi không nên bị gom thành cùng một kết luận. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

### Khoảng cách giữa review và sync

Nếu review `main` rồi nhiều commit mới được merge trước khi sync, tập desired có thể đã thay đổi. Nếu cluster có biến đổi live, dữ liệu tác động cũng có thể thay đổi dù Git SHA giữ nguyên.

Ghi thời điểm review và kiểm tra lại gần lúc thực thi. Khi nguồn/revision, phạm vi hoặc tùy chọn thay đổi đáng kể, kết quả review trước cần được cập nhật theo đầu vào mới.

## 5. Lập danh sách ứng viên có thể giải thích được

Đừng chỉ ghi “sẽ prune 4 resources”. Một bảng ngắn giúp người thực hiện và người bàn giao hiểu chính xác ý định:

| Group/kind | Namespace/name | Vì sao không còn desired? | Ai còn dùng? | Quyết định |
|---|---|---|---|---|
| core/ConfigMap | inventory-staging/old-flags | Feature đã bỏ | Không còn tham chiếu đã xác minh | Có thể xóa |
| core/Service | inventory-staging/inventory-api | Đổi tên endpoint | Client cũ chưa di chuyển | Hoãn |
| networking.k8s.io/Ingress | inventory-staging/legacy | Route đã kết thúc | DNS và client cần xác nhận | Chờ kiểm tra |
| core/PersistentVolumeClaim | inventory-staging/cache-data | Bỏ nhầm khỏi overlay | Workload vẫn có nhu cầu dữ liệu | Sửa desired |

Đây là ví dụ phân tích, không phải danh sách xóa cho một hệ thống thật. Những cột cần làm rõ gồm lý do biến mất, bên chịu tác động và điều kiện khôi phục.

### Hai câu hỏi khác nhau

“Git không còn object này” trả lời trạng thái khai báo. “Không còn ai cần object này” trả lời tác động vận hành. Một đối tượng có thể đáp ứng câu đầu và chưa đáp ứng câu sau.

Nếu không giải thích được vì sao một Namespace, PVC hoặc CRD xuất hiện trong danh sách, dừng đánh giá ở đối tượng đó và sửa nguyên nhân trước khi chọn prune cả Application.

## 6. Kiểm tra tác động bên ngoài danh sách trực tiếp

Phạm vi tác động thường lớn hơn số dòng prune. Có thể đánh giá theo ba lớp:

1. Object bị Argo CD yêu cầu xóa.
2. Resource con hoặc resource được controller quản lý liên quan.
3. Người dùng, dữ liệu hoặc tài nguyên ngoài cluster bị ảnh hưởng.

| Nhóm resource | Câu hỏi thực tế trước khi xóa |
|---|---|
| Deployment, StatefulSet, DaemonSet | Workload nào dừng, còn đường phục vụ thay thế không? |
| Service, Ingress, Gateway hoặc route | Client, DNS và đường truy cập nào phụ thuộc? |
| ConfigMap, Secret | Workload hiện tại và lần restart kế tiếp còn tham chiếu không? |
| Role, RoleBinding, ServiceAccount | Controller hoặc Job nào có thể mất quyền? |
| Namespace | Những đội hoặc Application nào còn dùng tài nguyên bên trong? |
| CRD hoặc custom resource | Controller xử lý xóa và tài nguyên được quản lý là gì? |
| PVC, PV hoặc custom resource lưu trữ | Dữ liệu được giữ, xóa hay bàn giao theo cơ chế nào? |
| Resource do operator provision | Có database, DNS, cloud resource hay tài sản ngoài cluster liên quan không? |

Một ConfigMap đang được mount có thể chưa gây lỗi rõ ngay khi bị xóa, trong khi lần tạo Pod mới lại thất bại. Vì vậy, không chỉ nhìn request đang thành công tại thời điểm đánh giá.

### Riêng dữ liệu lưu trữ

Với PVC/PV, cần đọc binding, reclaim policy, cơ chế protection và bản sao lưu thực tế. Reclaim policy của PV quyết định cách xử lý volume sau khi claim được giải phóng; không thể kết luận mọi lần xóa PVC đều giữ dữ liệu hoặc đều mất dữ liệu. [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Khả năng tạo lại YAML không đồng nghĩa khôi phục được dữ liệu. Hồ sơ review nên phân biệt khôi phục object API với phục hồi nội dung ứng dụng.

## 7. Preview một manual sync có pruning

Với Application một nguồn, sau khi xem manifest/diff tại revision đã chọn:

```bash
argocd app sync inventory-staging --revision REPLACE_WITH_COMMIT_SHA --prune --dry-run
```

`--prune` cho phép xóa resource dư thừa trong operation; `--dry-run` dùng để xem trước. CLI còn có `--preview-changes` để xem khác biệt và chờ xác nhận trước sync. Xem đúng hỗ trợ của phiên bản đang cài. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Phân biệt rõ:

```text
diff                  → xem khác biệt desired/live
sync --dry-run        → xem trước xử lý của operation
sync --prune          → yêu cầu đồng bộ có cho phép pruning thật
```

Dry-run không thực hiện việc xóa thật trong đường xử lý prune, nên kết quả preview không thể chứng minh controller đã dọn dependency hoặc dữ liệu ngoài cluster thành công. [Cơ chế prune trong sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Đọc preview bằng câu hỏi cụ thể

- Có đối tượng nào nằm ngoài bảng đã đánh giá không?
- Tên và namespace có đúng không?
- Có thay đổi tạo mới đi kèm xóa cũ do đổi danh tính không?
- Resource nào được bỏ qua hoặc đang yêu cầu xác nhận?
- Những lỗi render, discovery hoặc kiểm tra có làm preview chưa đáng tin cậy không?

Nếu lệnh không đọc/render được desired hợp lệ, không diễn giải đầu ra thiếu resource là một kế hoạch xóa đã được xác nhận.

### Theo dõi trên UI

Mở Application đúng instance, đọc revision, diff và danh sách tài nguyên trong màn hình sync. Kiểm tra trạng thái lựa chọn prune cùng tập resource được chọn trước khi thực thi. Vị trí hoặc tên panel có thể đổi theo phiên bản; thông tin cần xác nhận vẫn là nguồn, danh tính, phạm vi và tác động.

## 8. Các tùy chọn làm thay đổi cách pruning diễn ra

Những cấu hình thường cần đọc trong review:

| Cấu hình | Tác dụng ngắn |
|---|---|
| `Prune=false` | Bỏ qua pruning |
| `Prune=confirm` | Cần xác nhận trước pruning |
| `PruneLast=true` | Đưa pruning vào wave ngầm cuối, sau các bước trước thành công và khỏe |
| `PrunePropagationPolicy` | Chọn foreground, background hoặc orphan |
| `Delete=false` | Giữ resource khi xóa Application; khác tình huống prune khi sync |

Ví dụ resource cần giữ trong trường hợp pruning:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Ví dụ cấu hình thứ tự trên Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
      - PrunePropagationPolicy=foreground
```

Bỏ qua prune có thể khiến Application vẫn OutOfSync. Xác nhận pruning có thể qua UI/CLI hoặc annotation thời điểm chấp thuận trên Application. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### Đặt bảo vệ trước khi đối tượng biến mất khỏi desired

Đối với cấu hình bảo vệ theo từng object, phải kiểm tra annotation thực sự đang có trên live. Viết thêm annotation vào file rồi xóa ngay file đó trong cùng commit không bảo đảm object live từng nhận cấu hình mới.

Một quy trình rõ ràng là cập nhật khai báo bảo vệ, sync và xác minh live, rồi mới làm thay đổi loại object khỏi desired trong một bước có thể truy vết. Cách chia bước giúp người review thấy bảo vệ được áp dụng lúc nào.

### Không dùng cấu hình bảo vệ để bỏ qua quyết định ownership

Nếu muốn giữ một resource lâu dài nhưng chuyển sang công cụ khác quản lý, cần có kế hoạch chuyển giao. Chỉ giữ lại một object dư thừa không cho biết ai sẽ cập nhật, giám sát hoặc chịu trách nhiệm cho nó sau đó.

## 9. Phân biệt thứ tự xóa, tác động dây chuyền và finalizer

Propagation policy và thứ tự sync giải quyết những khía cạnh khác nhau. Có thể hình dung:

```text
Thứ tự sync: khi nào Argo CD bắt đầu bước prune?
Propagation: Kubernetes xử lý quan hệ owner/dependent theo cách nào?
Finalizer: điều kiện cleanup nào còn giữ object trước khi hoàn tất xóa?
```

Trong foreground deletion, owner có thể còn hiển thị khi đang chờ xử lý dependent; background deletion xử lý dependent ở nền; orphan giữ dependent thay vì xóa theo owner. Đây là cơ chế Kubernetes, không phải cam kết rằng workload hoặc dữ liệu được phục hồi tự động. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Với object có finalizer, API có thể đã nhận yêu cầu xóa và đặt `deletionTimestamp` nhưng object vẫn tồn tại tới khi điều kiện cleanup được xử lý. Không mặc định mọi trạng thái Terminating đều do Argo CD chưa gửi lệnh. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Thao tác đọc minh họa:

```bash
kubectl get configmap old-flags -n inventory-staging -o yaml
kubectl get events -n inventory-staging --sort-by=.metadata.creationTimestamp
```

Với object đang chờ xóa, tìm finalizer, owner reference và controller liên quan. Đổi sang orphan hoặc xóa finalizer chỉ để operation hết chờ có thể để lại tài nguyên ngoài ý định; cần xử lý nguyên nhân cleanup theo quyền sở hữu.

## 10. Những cơ chế dễ bị hiểu nhầm là bảo vệ pruning

### IgnoreExtraneous và ignoreDifferences

`IgnoreExtraneous` ảnh hưởng cách tính sync status đối với resource dư thừa; nó không tự là quy tắc giữ object khỏi pruning. Tài liệu compare options cũng phân biệt hành vi so sánh với lựa chọn prune. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

Tương tự, bỏ qua một field khi đối chiếu không có nghĩa giữ object nếu object đó không còn desired. Review pruning phải ở cấp danh tính/tập resource, bên cạnh review khác biệt field.

### Chính sách automated sync

`automated.prune` và `allowEmpty` thuộc chính sách tự động. Tài liệu Argo CD nêu manual sync có thể yêu cầu pruning riêng. Không dùng việc automated prune đang tắt hoặc bảo vệ tập rỗng của automation để suy rằng một thao tác thủ công không thể xóa nhiều resource. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Desired đột nhiên rỗng là dấu hiệu cần xác minh path, values, filter và nguồn. Phân biệt lỗi render với một tập rỗng hợp lệ nhưng không đúng ý định.

### Xóa Application và prune trong sync

Xóa Application có cơ chế cascade/finalizer riêng. Không suy rằng các lựa chọn cho vòng đời Application tương đương lựa chọn pruning của một lần sync. Khi đối tượng sắp prune chính là Application con, đánh giá thêm cơ chế xóa của Application con và tài nguyên mà nó quản lý. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

### Không chọn prune vẫn phải đọc các hành động khác

Một operation có thể chứa hook, replace hoặc force tùy cấu hình. Đánh giá không chỉ đếm dòng prune mà còn xem toàn bộ hành động có thể thay thế hay xóa/tạo lại resource trong lần triển khai đó.

## 11. Ra quyết định bằng kết quả đánh giá cụ thể

Có thể phân loại kết quả review thành những hướng xử lý sau:

| Tình huống | Hướng xử lý |
|---|---|
| Mỗi ứng viên có lý do rõ, dependency đã di chuyển | Tiếp tục theo quy trình triển khai của môi trường |
| Resource biến mất do cấu hình render sai | Sửa nguồn/values/path trước khi sync |
| Object cần giữ còn người dùng | Chia bước migration hoặc trì hoãn phần xóa |
| Ownership giữa nhiều Application chưa rõ | Làm rõ chuyển giao trước |
| Tác động dữ liệu chưa đánh giá | Kiểm tra lifecycle lưu trữ và khả năng phục hồi |
| Danh sách thay đổi từ lần review | Render/đối chiếu lại và cập nhật quyết định |

Bản ghi tối thiểu:

```text
Application và môi trường:
Revision/bộ revision đã đánh giá:
Thời điểm đọc live:
Tập tài nguyên cho phép prune:
Nguyên nhân mỗi resource bị loại khỏi desired:
Dependency và dữ liệu liên quan:
Tùy chọn sync/prune có hiệu lực:
Điều kiện theo dõi và khôi phục:
Hồ sơ thay đổi cùng người chịu trách nhiệm:
```

Danh sách này nên đủ cụ thể để người khác nhận ra nếu một resource bất ngờ xuất hiện trong preview cuối.

## 12. Lab: bỏ một ConfigMap rồi so sánh có và không có pruning

Lab dùng Application riêng, một nguồn Git và namespace `gitops-prune-lab` đã tồn tại. Không dùng tài nguyên dữ liệu hoặc tài nguyên dùng chung cho bài thực hành này.

### 12.1. Tạo trạng thái ban đầu

Trong repository lab, tạo thư mục `labs/prune-review` với hai ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-keep
  namespace: gitops-prune-lab
data:
  release: lab-v1
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-retire
  namespace: gitops-prune-lab
data:
  purpose: retired-feature
```

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: prune-review-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/prune-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-prune-lab
```

Thay repository bằng Git thật, kiểm tra project/quyền và tạo Application theo cách lab cho phép. Không bật automated sync trong bài thực hành này.

Commit trạng thái ban đầu, ghi SHA và sync nó:

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_BASE_SHA
kubectl get configmaps -n gitops-prune-lab
```

Xác nhận cả `prune-keep` và `prune-retire` đã tồn tại, cùng metadata tracking phù hợp.

### 12.2. Tạo commit loại một object khỏi desired

Trong Git, xóa riêng tài liệu YAML của `prune-retire`, giữ `prune-keep` và đổi giá trị `release` của nó thành `lab-v2`. Commit, rồi ghi lại SHA mới.

Dự kiến cần thấy hai loại hành động:

```text
prune-keep    → cập nhật dữ liệu
prune-retire  → đối tượng live không còn desired
```

Kiểm tra ở đúng SHA mới:

```bash
argocd app manifests prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app diff prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA --prune --dry-run
```

Ghi lại danh tính ứng viên và lý do có thể xóa. Trong lab này, `prune-retire` không được workload nào sử dụng; đây là giả định phải tự xác minh ở hệ thống thật.

### 12.3. Đồng bộ trước khi cho phép prune

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA
argocd app get prune-review-lab --show-operation
kubectl get configmaps -n gitops-prune-lab
```

Quan sát giá trị của `prune-keep`, sự tồn tại của `prune-retire`, message và sync status. Nếu resource cũ chưa được xóa, giải thích kết quả bằng phạm vi/options của operation thay vì cho rằng Git commit không được đọc.

Không yêu cầu Application nhất thiết phải xanh trước khi hiểu phần dư thừa còn lại. Mục đích lượt này là nhìn thấy apply thay đổi và việc xóa dư thừa là hai phần cần đọc riêng.

### 12.4. Thực thi phạm vi prune đã review

Kiểm tra lại diff, revision và chỉ có ứng viên dự kiến, rồi thực hiện:

```bash
argocd app sync prune-review-lab --revision REPLACE_WITH_NEW_SHA --prune
argocd app get prune-review-lab --show-operation
kubectl get configmap prune-keep -n gitops-prune-lab -o yaml
kubectl get configmap prune-retire -n gitops-prune-lab
```

Đối với ConfigMap đã xóa hoàn tất, lệnh đọc tên cũ dự kiến trả NotFound. Xác nhận đúng context/namespace và quyền đọc trước khi coi lỗi đọc là bằng chứng object đã biến mất.

Báo cáo kết quả bằng revision, resource được cập nhật, resource bị xóa và trạng thái operation cuối. Cờ `--revision` chọn bản cho thao tác; vẫn phải kiểm tra nguồn mà Application sẽ tiếp tục theo dõi sau lab.

### 12.5. Thử tình huống đổi tên có chủ đích

Trong một lượt thực hành riêng, đổi tên `prune-keep` thành `prune-next` trong Git. Trước sync, dự đoán số object tạo mới và ứng viên prune. Đối chiếu dự đoán với manifest/diff.

Bài tập này giúp thấy một thay đổi tên trong code review có thể dẫn tới hai hành động trên cluster. Nếu thay ConfigMap bằng một endpoint hay resource dữ liệu, kế hoạch di chuyển cần thêm điều kiện tương ứng.

## 13. Theo dõi sau khi pruning bắt đầu

Một kế hoạch đúng vẫn cần được kiểm chứng bằng kết quả thực thi:

- Operation có kết thúc không, resource nào Pruned, PruneSkipped hoặc lỗi?
- Object đã biến mất hay đang có `deletionTimestamp`?
- Resource con và tài sản liên quan có được xử lý như dự kiến không?
- Workload còn lại có sẵn sàng, đường phục vụ có hoạt động không?
- Có tài nguyên dư thừa cần được bàn giao hoặc xử lý ở lần thay đổi khác không?

Nếu phát hiện ứng viên sai trước khi xóa, sửa kế hoạch/nguồn và phạm vi thực thi theo quy trình. Nếu yêu cầu xóa đã được gửi, dừng operation không phải một phép hoàn tác dữ liệu; cần xác định phần nào đã xảy ra rồi thực hiện phương án khôi phục phù hợp.

Với sự cố sau prune, thu message, event, log controller liên quan và revision đang triển khai trước khi thực hiện thêm nhiều operation. Revert Git có thể đưa manifest trở lại, nhưng object mới không đương nhiên có UID, địa chỉ, trạng thái hay dữ liệu như object cũ.

## 14. Kết quả cần đạt trước một lần đồng bộ có pruning

Người vận hành nên trả lời được ba câu: tập tài nguyên nào sẽ không còn được giữ trong Application, vì sao việc loại bỏ đó đúng ý định và tác động nào vượt ra ngoài danh sách trực tiếp.

Khi câu trả lời gắn với đúng revision, danh tính resource, dependency và tùy chọn có hiệu lực, lựa chọn prune trở thành một hành động triển khai có thể giải thích. Sau đó, kết quả operation cùng kiểm tra cluster xác nhận kế hoạch đã diễn ra tới đâu, thay vì chỉ dựa vào việc nút Sync đã được bấm.