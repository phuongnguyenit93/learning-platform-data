# Bàn giao tài nguyên sang Application hoặc hệ thống quản lý khác

Bàn giao tài nguyên là chuyển trách nhiệm đối soát cấu hình mà vẫn kiểm soát vòng đời đối tượng đang chạy. Mục tiêu thường là giữ tên, namespace, UID và dữ liệu trong khi thay đổi Application hoặc công cụ quản lý. Chỉ sao chép manifest sang repository mới chưa hoàn tất việc bàn giao; chỉ đổi tracking annotation cũng chưa chuyển nguồn cấu hình, quyền ghi hay trách nhiệm xử lý sự cố.

Một quy trình tốt có ba phần rõ ràng: chuẩn bị bên nhận, ngừng nguồn ghi cũ theo đúng phạm vi, rồi xác nhận bên nhận đã quản lý được tài nguyên hiện có. Trong cửa sổ chuyển tiếp có thể có khoảng thời gian không được GitOps đối soát, nhưng không nên có hai nguồn cấu hình cạnh tranh trên cùng phần trạng thái.

## 1. Xác định bàn giao cái gì

Danh tính Kubernetes cần giữ được mô tả bằng cluster, API group, kind, namespace và name. UID giúp phân biệt đối tượng còn nguyên với một đối tượng cùng tên đã bị xóa rồi tạo lại. [Kubernetes: Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Ví dụ:

```text
Cluster: training-cluster
Group: core, tức group rỗng
Kind: ConfigMap
Namespace: handover-lab
Name: handover-demo
UID trước bàn giao: ghi từ API, không tự đặt
```

Hai manifest có cùng tên ConfigMap nhưng destination namespace khác nhau là hai đối tượng khác nhau. Đổi Application name có thể giữ danh tính tài nguyên; đổi `metadata.name`, namespace hoặc cluster đích thường là một thay đổi khác cần kế hoạch riêng.

Có nhiều lớp trách nhiệm cần tách biệt:

| Lớp | Câu hỏi cần trả lời |
|---|---|
| Nguồn trạng thái mong muốn | Repository, chart, values, overlay hoặc state/config nào là nguồn được công nhận? |
| Application/controller | Ai render, diff và gửi thao tác áp dụng? |
| Tracking tài nguyên | Argo CD đang liên hệ đối tượng với Application/bản cài nào? |
| Field ownership | Những manager nào đang quản lý các field qua API? |
| Vòng đời phụ thuộc | Owner references, finalizers hoặc operator nào có thể tạo/xóa đối tượng? |
| Quyền vận hành | Ai còn được sync, prune, delete hoặc chạy pipeline liên quan? |
| Dữ liệu và dịch vụ | Giữ đối tượng có đủ giữ dữ liệu, endpoint và khả năng phục vụ không? |

Không cần thay tất cả các lớp cùng lúc. Ví dụ chuyển giữa hai Application trong một Argo CD có thể đổi tracking mà vẫn dùng cùng field manager của controller. Chuyển sang Terraform hoặc Helm lại có thêm mô hình state/release và quy tắc nhận quản lý của công cụ đích.

## 2. Các điều kiện cần giữ trong suốt chuyển tiếp

Bài này sử dụng các điều kiện thực hành sau:

1. **Giữ đúng danh tính đối tượng.** Không để đổi tên, namespace hoặc prefix/suffix ngoài ý định.
2. **Giữ cấu hình chức năng ở lần nhận đầu.** Tách bàn giao khỏi nâng image, đổi selector, chỉnh storage hoặc refactor chart nếu có thể.
3. **Chỉ có một nguồn đối soát chính cho phạm vi đang chuyển.** Các controller như HPA vẫn có thể quản lý field đã thỏa thuận; điều cần tránh là hai nguồn mong muốn trái nhau cùng ghi một phần cấu hình.
4. **Không có con đường xóa từ bên cũ còn hoạt động ngoài kế hoạch.** Kiểm tra prune, Application deletion, ApplicationSet và Application cha.
5. **Có bằng chứng bên nhận quản lý được tài nguyên.** Tracking đúng, diff có thể giải thích, UID giữ nguyên và một thay đổi thử có kiểm soát được áp dụng.
6. **Có điểm dừng và phương án quay lại.** Biết phải làm gì nếu chưa nhận được quản lý hoặc có thay đổi ngoài dự kiến.

Những điều kiện này quan trọng hơn việc cố làm mọi bước trong một commit. Có thể dùng nhiều commit và một cửa sổ vận hành ngắn để mỗi trạng thái trung gian đều dễ kiểm tra.

```mermaid
flowchart LR
    A[A đang quản lý] --> B[Chuẩn bị B, chưa sync]
    B --> C[Ngừng nguồn ghi A và giữ tài nguyên]
    C --> D[B nhận quản lý có kiểm tra]
    D --> E[Xác nhận B, kết thúc nguồn cũ]
```

## 3. Kiểm kê trước bàn giao

Lập danh sách không chỉ tài nguyên hiển thị ở tầng đầu của cây Application:

| Nhóm thông tin | Ví dụ cần ghi |
|---|---|
| Application cũ | Namespace/name, UID, project, source, revision, destination |
| Nguồn sinh Application | Standalone, ApplicationSet, Application cha, bootstrap hoặc pipeline |
| Chính sách | Automated sync, self-heal, prune, sync options, finalizers |
| Tài nguyên trực tiếp | Group/kind/namespace/name, UID, nội dung cần giữ |
| Tài nguyên phụ thuộc | ReplicaSet/Pod, PVC, operator-generated objects hoặc tài nguyên ngoài cluster |
| Tracking | Method, instance label key, installation ID nếu có |
| Bên nhận | Source path, chart version, values, destination và quyền API cần thiết |
| Tiêu chí phục vụ | Kiểm tra endpoint, replica, dữ liệu hoặc thao tác đọc phù hợp dịch vụ |

Không xuất Secret hoặc dữ liệu nhạy cảm vào báo cáo chung chỉ để có một inventory. Ghi danh tính và bằng chứng kiểm tra theo quy trình của hệ thống; dữ liệu cần sao lưu có nơi lưu trữ và quyền truy cập phù hợp.

### Đọc manifest được render, không chỉ file đầu vào

Bên A và B có thể dùng các công cụ khác nhau nhưng render ra cùng đối tượng. Ngược lại, hai thư mục trông giống nhau có thể khác output vì Helm release name, Kustomize name prefix, namespace transformer, build option hoặc tham số Application.

Khi so sánh, tập trung vào:

- Danh sách danh tính tài nguyên.
- Fields có ý nghĩa đối với workload và dữ liệu.
- Labels và selector phải khớp nhau.
- Fields immutable có nguy cơ khiến công cụ đích đòi tái tạo đối tượng.
- Chính sách giữ/xóa tài nguyên và các hook có tác dụng phụ.

Không dùng bản dump live nguyên vẹn làm manifest mong muốn mà chưa xử lý các field do API/controller quản lý như `status`, UID hoặc managed fields. Chúng là bằng chứng quan sát, không mặc nhiên là đầu vào nên được áp dụng lại.

## 4. Tracking và field ownership không phải cùng một quyền sở hữu

Argo CD có thể tracking bằng annotation, label hoặc kết hợp. Với annotation tracking, `argocd.argoproj.io/tracking-id` chứa liên hệ Application và danh tính tài nguyên. Với label tracking, key cấu hình và tên Application cũng cần được xem xét. [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Bàn giao A sang B có thể khiến tracking metadata được controller cập nhật ở lần sync đầu của B. Không cần biến việc sửa chuỗi annotation bằng tay thành thủ tục nhận quản lý. Việc sửa metadata trước khi tắt A còn có thể khiến hai bên hiểu khác nhau về cùng đối tượng.

Trong khi đó, `metadata.managedFields` phục vụ theo dõi manager của từng field. Server-Side Apply có cơ chế xử lý xung đột và chuyển quyền quản lý field. Cần đọc cấu hình apply thực tế của bên nhận; không coi một lần sync không báo conflict là bằng chứng không có thay đổi ownership. [Kubernetes: Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Không xóa toàn bộ `managedFields`, ép `--force-conflicts` hoặc bật replace/force chỉ để vượt qua bước đầu. Những thao tác đó có thể thay đổi field ownership hoặc tái tạo đối tượng. Nếu bên nhận muốn ghi đè một field đang do HPA, operator hoặc công cụ khác quản lý, hãy quyết định trách nhiệm của field đó trước.

### Khi tên Application đổi nhưng Helm release cần giữ

Argo CD dùng Helm để render chart; vòng đời được Argo CD quản lý, không đồng nghĩa có một Helm release đang tồn tại. Khi đổi Application, phải kiểm tra `releaseName` và output của chart. Nếu để release name mặc định đi theo Application mới, tên tài nguyên hoặc labels có thể đổi ngoài mục tiêu bàn giao.

Tài liệu Argo CD cũng cảnh báo instance label do tracking có thể tương tác với selector của chart khi tên release khác tên Application. Vì vậy, giữ nguyên `releaseName` chưa đủ: cần so sánh manifest render và metadata live theo tracking method của bản cài. [Argo CD: Helm và Helm Release Name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 5. Ngừng bên cũ theo đúng phạm vi

### Bàn giao toàn bộ một Application

Nếu toàn bộ tài nguyên của A được bàn giao và A là standalone, một cách kết thúc A nhưng giữ tài nguyên là non-cascade delete:

```bash
argocd app delete source-app --cascade=false
```

Application bị xóa, tài nguyên triển khai được giữ theo lựa chọn non-cascade. Không dùng cascade delete cho mục tiêu bàn giao nguyên trạng. [Argo CD: App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Trước đó phải xử lý nguồn sinh A. Nếu ApplicationSet hoặc Application cha vẫn sinh A, xóa A bằng tay có thể khiến nó được tạo lại. Tắt automated sync trên A cũng không ngăn người khác manual sync và có thể bị controller phía trên ghi đè; việc tạm dừng phải được thực hiện ở nguồn cấu hình phù hợp. [Argo CD: Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Chỉ bàn giao một phần tài nguyên

Không xóa toàn bộ A khi A còn quản lý phần khác. Một kế hoạch có thể gồm:

1. Thêm chính sách giữ cần thiết cho đúng tập tài nguyên chuyển, áp dụng và xác minh live trước khi bỏ chúng khỏi desired state của A.
2. Tạm dừng các nguồn ghi liên quan trong cửa sổ chuyển.
3. Loại đúng tập tài nguyên khỏi nguồn của A, giữ phần còn lại hợp lệ.
4. Xác minh A không prune hoặc dọn nhầm tập chuyển tiếp.
5. Cho B nhận quản lý theo kế hoạch đã xem xét.
6. Xác minh B quản lý đúng, A không còn khai báo tập đó, rồi khôi phục đối soát cho phần A còn giữ.

`Prune=false` và `Delete=false` giải quyết hai đường xóa khác nhau. Có thể cần cả hai trong một trạng thái chuyển tiếp, tùy kế hoạch. Chúng không ngăn xóa gián tiếp nếu Namespace hoặc owner bên ngoài bị xóa, và không thay cho việc dừng nguồn ghi. [Argo CD: Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Cần đưa annotation bảo vệ vào live trước. Thêm annotation rồi xóa luôn file trong cùng commit không bảo đảm tài nguyên live đã nhận được nó. Sau bàn giao, bên B quyết định chính sách lâu dài; đừng để các tùy chọn giữ tạm thời trở thành mặc định không ai nhớ lý do.

## 6. `FailOnSharedResource` trong một lần nhận quản lý có chủ đích

`FailOnSharedResource=true` giúp dừng sync khi phát hiện tài nguyên đã được Application khác áp dụng. Mặc định Argo CD có thể áp dụng manifest của Application hiện tại dù tài nguyên đã được Application khác áp dụng. [Argo CD: Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Trong bàn giao, có một tình huống cần hiểu: A đã được non-cascade delete nhưng tài nguyên vẫn mang tracking metadata của A. B có thể thấy `SharedResourceWarning` từ metadata đó. Mã nguồn đối chiếu tracking Application trên live object với Application đang xét; cảnh báo này không tự chứng minh một Application A còn hoạt động. [Mã nguồn đối soát Argo CD](https://github.com/argoproj/argo-cd/blob/stable/controller/state.go).

Tuy nhiên, không được thấy cảnh báo rồi tắt guard theo thói quen. Cần xác minh:

- Tài nguyên đúng danh tính trong inventory bàn giao.
- Application cũ và nguồn sinh nó thực sự đã ngừng theo kế hoạch.
- Không có nguồn ghi khác hoặc một Application khác cũng yêu cầu tài nguyên.
- Manifest B render đúng đối tượng với thay đổi chức năng đã được xem xét.
- Phạm vi sync B không chứa tài nguyên ngoài danh sách đã chấp nhận nhận quản lý.

Trong lab chỉ có một ConfigMap, ta sẽ cho phép một lượt nhận quản lý với guard tắt tường minh, rồi bật lại sau khi tracking chuyển sang B. Đây là ngoại lệ có phạm vi xác định trong bài tập. Trên Application có nhiều tài nguyên, tùy chọn ở cấp Application có thể mở phạm vi rộng hơn dự kiến; phải rà soát toàn bộ tập sync, không xem nó là một ngoại lệ riêng cho một hàng cảnh báo.

## 7. Thực hành: ConfigMap chuyển từ A sang B

Lab này chuyển toàn bộ một Application standalone trong **cùng một bản cài Argo CD**, giữ ConfigMap và UID của nó. Không có workload dùng ConfigMap, không chứa Secret, không có Namespace/PVC/CRD hoặc tài nguyên chia sẻ để dọn.

### 7.1. Chuẩn bị Git và hai Application

Namespace đích `handover-lab` đã tồn tại và không thuộc tài nguyên do A hoặc B quản lý. Project `training` và cluster đăng ký `training-cluster` đã được chuẩn bị. Thay URL và các tên môi trường bằng giá trị thực tế.

Cấu trúc gợi ý:

```text
bootstrap/
  source-application.yaml
  target-application.yaml
lab/
  handover-source/
    configmap.yaml
  handover-target/
    configmap.yaml
```

Hai file `configmap.yaml` ban đầu chứa cùng cấu hình chức năng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: handover-demo
  namespace: handover-lab
  labels:
    training.example.com/lab: handover
data:
  message: "Keep this object and its data during handover"
```

Không ghi tracking annotation hoặc instance label vào hai manifest này. B sẽ nhận quản lý cùng một đối tượng, không tạo một ConfigMap tên khác.

Application A trong `bootstrap/source-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: handover-source-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/handover-source
  destination:
    name: training-cluster
    namespace: handover-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Application B trong `bootstrap/target-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: handover-target-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/handover-target
  destination:
    name: training-cluster
    namespace: handover-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Cả hai không có automated sync. Manifest bootstrap nằm ngoài path tài nguyên của Application và được tạo qua quy trình bootstrap lab; không có Application cha hoặc ApplicationSet tự sync chúng.

Có thể tạo B để xem render/diff nhưng **chưa sync B** khi A còn là nguồn quản lý. Tạo một Application không có automated sync chưa phải lệnh cho phép nó áp dụng workload.

### 7.2. Khai báo context và kiểm tra baseline A

Các lệnh dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
TARGET_NAMESPACE=handover-lab
SOURCE_APP=handover-source-lab
TARGET_APP=handover-target-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$SOURCE_APP" -o yaml
```

Xác minh destination, revision, path, sync policy, owner references và finalizers. Ghi tracking method, instance label key và installation ID của bản cài nếu có. `CONTROL_CONTEXT` là cluster lưu Application; `TARGET_CONTEXT` là cluster triển khai ConfigMap, hai context không nhất thiết trỏ cùng cluster.

Sau khi baseline Git đã được đưa vào repository, sync A:

```bash
argocd app diff "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$SOURCE_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$SOURCE_APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Diff cần chỉ ra đúng ConfigMap lab. Nếu có lỗi quyền, render hoặc tài nguyên khác, dừng để sửa phạm vi; không bật force/replace để vượt qua.

Ghi UID và dữ liệu ban đầu:

```bash
UID_BEFORE=$(kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o jsonpath='{.metadata.uid}')

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Chỉ có dữ liệu không nhạy cảm nên có thể đọc YAML trong bài. Trong môi trường thật, không áp dụng thói quen in toàn bộ nội dung cho Secret hoặc ConfigMap có dữ liệu nhạy cảm.

### 7.3. Chuẩn bị B nhưng chưa cho ghi

Đọc output của B và diff:

```bash
argocd app manifests "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app get "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

`app manifests` cho phép xem manifest của Application; kiểm tra đúng revision và nguồn. [Argo CD CLI: app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Kỳ vọng danh tính ConfigMap và `data.message` trùng baseline. Cảnh báo tài nguyên chung có thể xuất hiện vì A đang quản lý ConfigMap. Đây là lý do B vẫn chưa sync và guard còn bật. `app diff` có thể trả exit code thể hiện có khác biệt; cần đọc nội dung, không gộp mọi exit code khác 0 thành lỗi render.

Không cần tạo ra một lần sync thất bại để chứng minh guard có tác dụng. Bằng chứng quan trọng là biết nguồn quản lý hiện tại và không cho hai bên cùng áp dụng.

### 7.4. Kết thúc A nhưng giữ ConfigMap

Xác nhận A chỉ quản lý ConfigMap của bài, không có thao tác sync đang chạy hoặc pipeline khác sẽ gọi sync trong cửa sổ chuyển. Nguồn bootstrap A được đánh dấu nghỉ hoặc loại khỏi quy trình áp dụng tiếp theo; không để người khác tự tạo lại A.

Thực hiện non-cascade:

```bash
argocd app delete "$SOURCE_APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc tên trong lời nhắc trước khi xác nhận. Sau đó:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$SOURCE_APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Kỳ vọng A trả `NotFound`; ConfigMap vẫn có UID `UID_BEFORE`, dữ liệu không đổi và không có `deletionTimestamp`. Nếu ConfigMap đang xóa hoặc đã mất, dừng quy trình nhận quản lý để điều tra; không tiếp tục rồi gọi đối tượng được tạo lại là bàn giao nguyên trạng.

Trong khoảng này không còn A đối soát ConfigMap. Giữ cửa sổ chuyển rõ ràng và tránh chỉnh cấu hình bằng tay ngoài kế hoạch.

### 7.5. Cho phép đúng lượt nhận quản lý của B

Refresh B để đọc trạng thái mới:

```bash
argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Nếu còn cảnh báo tracking thuộc A, xác minh tên A đúng với inventory và A thực sự đã mất. Nếu cảnh báo chỉ ra Application khác hoặc tài nguyên khác, dừng và điều tra. Không được coi mọi ownership warning là metadata cũ của bài này.

Trong manifest bootstrap B, thay đúng tùy chọn:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=false
```

Ghi thay đổi qua quy trình Git của lab rồi áp dụng lại **manifest Application B đã xem xét** vào cluster quản lý. Với cấu trúc ví dụ:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  apply -f bootstrap/target-application.yaml
```

Đây chỉ là cập nhật Application B, không phải áp dụng ConfigMap trực tiếp từ máy. Kiểm tra B vẫn manual sync, đúng path và chỉ một ConfigMap trong phạm vi nhận quản lý.

Sync B, không prune và không force/replace:

```bash
argocd app sync "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$TARGET_APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

B áp dụng manifest mong muốn và ghi tracking theo cấu hình bản cài. Không xóa labels/annotations tracking trước sync; không sửa `managedFields` để làm mất dấu nguồn cũ.

### 7.6. Xác minh B đã nhận cùng đối tượng

```bash
UID_AFTER=$(kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o jsonpath='{.metadata.uid}')

if [ "$UID_BEFORE" != "$UID_AFTER" ]; then
  printf '%s\n' 'STOP: ConfigMap UID changed; investigate recreation before continuing'
  exit 1
fi

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml

argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app resources "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng:

- UID giữ nguyên; `resourceVersion` có thể đổi vì metadata được cập nhật.
- ConfigMap còn đúng namespace/name và dữ liệu baseline.
- Tracking biểu diễn B theo method hiệu lực; installation ID vẫn phù hợp bản cài.
- B có ConfigMap trong danh sách tài nguyên, trạng thái đối soát có thể giải thích và không còn cảnh báo ownership ngoài dự kiến.
- A không được tạo lại bởi nguồn khác.

Sau khi có bằng chứng, đưa `FailOnSharedResource=true` trở lại manifest bootstrap B, áp dụng đúng manifest đó và refresh/sync B lần nữa. Nếu guard vẫn báo tài nguyên chung, đọc cảnh báo hiện tại; đừng giữ guard tắt để che một bàn giao chưa hoàn tất.

### 7.7. Một thay đổi nhỏ để chứng minh nguồn mới hoạt động

Chỉ sửa `data.message` trong **path của B**:

```yaml
data:
  message: "Managed by the target Application after verified handover"
```

Commit/push, xem diff B rồi manual sync. Đọc lại ConfigMap và UID:

```bash
argocd app get "$TARGET_APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$TARGET_APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap handover-demo -o yaml
```

Bây giờ `message` đổi theo nguồn B, UID vẫn giữ nguyên. Không sửa file ở A để tạo một thay đổi đối nghịch. Việc nguồn cũ còn lưu lịch sử Git không phải vấn đề; điều cần bảo đảm là nó không còn được dùng làm nguồn ghi cho ConfigMap này.

### 7.8. Kết thúc lab

Ghi lại revision baseline và revision nhận quản lý, UID trước/sau, kết quả tracking, ngoại lệ guard trong cửa sổ chuyển và bằng chứng guard đã được bật lại. Quyết định giữ B để học tiếp hoặc dọn tài nguyên lab có chủ đích.

Nếu muốn dọn, xác minh B vẫn chỉ quản lý ConfigMap của bài rồi chọn xóa có cascade để dọn đúng phạm vi. Không tạo lại A để dọn ConfigMap mà B đang quản lý. Cập nhật nguồn bootstrap và file lab theo quy trình repository, tránh tái tạo một nguồn ghi đã nghỉ.

## 8. Bàn giao sang một bản cài Argo CD khác

Không áp dụng nguyên xi lab cùng-instance cho hai bản cài. Bổ sung các kiểm tra:

- Credentials và quyền cluster đích của bản nhận đã được cấp đúng phạm vi.
- Tracking method, instance label key và installation ID của cả hai bản cài đã được hiểu.
- Bản cũ và các nguồn sinh Application của nó không tiếp tục sync hoặc cascade delete tài nguyên.
- Repository, credential references, config management tools và các phiên bản render tương đương.
- Namespace của Application và cách định danh Application theo cấu hình bản cài được kiểm tra.

Installation ID hỗ trợ phân biệt các bản cài dùng chung cluster, nhưng không phải khóa ngăn mọi writer. Khi ID khác nhau, việc bản nhận không báo tài nguyên chung chưa đủ chứng minh không còn nguồn cũ đang ghi. Cần bằng chứng ngừng nguồn cũ và inventory độc lập, không chỉ dựa vào một loại cảnh báo. [Argo CD: Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

Không đổi `installationID` toàn instance hoặc tracking method toàn instance chỉ để chuyển một Application nếu chưa đánh giá các Application khác. Đó là thay đổi vận hành có phạm vi rộng hơn bàn giao một tập tài nguyên.

## 9. Bàn giao sang Helm, Terraform hoặc controller khác

### Helm trực tiếp

Một Application dùng Helm source không mặc nhiên tương đương một Helm release đã có state. Argo CD render chart và quản lý vòng đời; trước khi dùng Helm CLI tiếp quản, cần thiết kế release name/namespace, chart version, values, output và metadata sở hữu theo phiên bản Helm.

Một số phiên bản Helm có lựa chọn `--take-ownership`; tài liệu mô tả nó bỏ qua kiểm tra Helm annotations để nhận tài nguyên hiện có. Đây không phải bằng chứng chart tương thích hoặc thao tác không gây thay đổi. Phải xem diff/render, quy tắc nâng cấp và kế hoạch phục hồi, không chép lựa chọn đó như một bước mặc định cho mọi lần bàn giao. [Helm: upgrade](https://helm.sh/docs/helm/helm_upgrade/).

### Terraform

Terraform cần liên kết tài nguyên thực với resource address trong state và cấu hình phù hợp. Hỗ trợ import, ID import và hành vi cập nhật phụ thuộc provider/resource type. Import không thay thế việc xem plan; tránh nhận cùng một đối tượng vào nhiều địa chỉ hoặc nhiều state ngoài thiết kế. [Terraform: import command](https://developer.hashicorp.com/terraform/cli/commands/import).

Quy trình cần xác nhận state được bảo vệ và khóa phù hợp, provider trỏ đúng cluster/namespace, cấu hình không yêu cầu replace, rồi mới cho phép nguồn mới áp dụng. Không xóa đối tượng đang chạy để “giải quyết” việc import hoặc plan chưa khớp.

### Operator hoặc controller dùng Server-Side Apply

Đọc cơ chế adoption, field manager và phạm vi field mà controller sẽ quản lý. Một Custom Resource mới có thể khiến operator tạo lại đối tượng tên khác, ghi đè một phần cấu hình hoặc đặt owner references/finalizers mới. Đó là thay đổi vòng đời cần được đánh giá, không chỉ là thay công cụ apply.

Nếu có xung đột field, quyết định field nào thuộc controller mới và field nào còn thuộc HPA/operator hiện tại. Force conflict là thao tác thay quyền quản lý field có tác dụng thực, không phải một phép bỏ qua kiểm tra vô hại. [Kubernetes: Conflict resolution và transferring ownership](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 10. Quay lại theo trạng thái thực tế

| Trạng thái khi gặp sự cố | Hướng xử lý trước khi tiếp tục |
|---|---|
| B mới được chuẩn bị, A còn quản lý và chưa ngừng | Giữ B không sync, sửa manifest/quyền hoặc hủy kế hoạch B |
| A đã nghỉ, B chưa áp dụng | Giữ tài nguyên nguyên trạng; có thể phục hồi A từ nguồn đã ghi nhận sau khi xác nhận B chưa ghi |
| B đã nhận quản lý, UID và dữ liệu vẫn giữ | Nếu cần quay lại, thực hiện bàn giao ngược có kiểm soát: ngừng B rồi mới cho A nhận lại |
| B đã thay cấu hình ngoài ý định | Dừng nguồn ghi tiếp theo, xác định field và revision thực tế, chuẩn bị thay đổi khôi phục có diff |
| Đối tượng đã bị xóa/tái tạo hoặc dữ liệu thay đổi | Chuyển sang quy trình phục hồi phù hợp; đổi tracking metadata không khôi phục đối tượng hay dữ liệu cũ |

Không bật A trở lại ngay trong khi B vẫn có thể sync hoặc prune. Một lần rollback nguồn Git chưa tự thu hồi quyền ghi, state hoặc finalizer của hệ thống mới. Khi quay lại, cũng phải xem nguồn sinh Application và các chính sách dọn như lần chuyển đi.

## 11. Dấu hiệu cần dừng và điều tra

| Dấu hiệu | Nguyên nhân có thể cần kiểm tra |
|---|---|
| UID đổi trong lần nhận quản lý | Đã có xóa/tạo lại, replace hoặc công cụ khác can thiệp |
| B muốn tạo namespace/name mới | Destination, render prefix/suffix, Helm release name hoặc namespace transformer khác |
| `SharedResourceWarning` chỉ Application không nằm trong kế hoạch | Inventory chưa đủ hoặc có quản lý chồng chéo thực sự |
| ConfigMap/Deployment đổi qua lại giữa hai giá trị | Nguồn cũ hoặc pipeline chưa ngừng |
| Source Application xuất hiện lại | ApplicationSet, Application cha hoặc bootstrap vẫn sinh nó |
| Source đang `Terminating` với cascade finalizer | Đã đi vào con đường xóa tài nguyên, cần đánh giá trạng thái trước nhận quản lý |
| B báo Synced nhưng field ngoài dự kiến đã đổi | Kiểm tra apply strategy, field ownership, ignore differences và admission mutation |
| Sau đổi Application, Service không còn endpoint | Kiểm tra instance label, selector và output của chart |

## 12. Tự kiểm tra hiểu biết

**1. Hai manifest có cùng `metadata.name` nhưng namespace khác nhau có bàn giao cùng đối tượng không?**

Không. Danh tính đích khác nhau; bên nhận có thể đang tạo đối tượng mới. Cần đối chiếu cluster, group/kind, namespace và name.

**2. A đã non-cascade delete nhưng B còn thấy ownership warning, có phải chắc chắn A vẫn ghi không?**

Không. Metadata cũ có thể còn trên tài nguyên. Phải xác minh nguồn A đã ngừng và phạm vi tài nguyên chính xác trước khi cho phép nhận quản lý.

**3. UID giữ nguyên có đủ chứng minh dịch vụ không bị gián đoạn không?**

Không. Nó chứng minh đối tượng Kubernetes đó không bị tái tạo. Còn cần kiểm tra Pod, endpoint, dữ liệu và hành vi dịch vụ theo phạm vi bàn giao.

**4. Tắt self-heal có đủ ngừng mọi ghi từ A không?**

Không. Manual sync, automated sync do thay đổi nguồn, retry hoặc controller phía trên vẫn cần được xem xét. Dừng đúng nguồn ghi và kết thúc A theo thiết kế.

**5. Có nên bật B nhận quản lý cùng lúc với nâng chart hoặc đổi storage không?**

Nên tách khi có thể. Một baseline tương đương giúp nhận ra lỗi bàn giao và có điểm quay lại rõ hơn. Các thay đổi chức năng được thực hiện sau khi bên nhận đã được xác minh.

Bàn giao hoàn tất khi nguồn cũ không còn tác động ngoài kế hoạch, bên nhận quản lý đúng tài nguyên hiện có và có bằng chứng về cấu hình, UID, dữ liệu cùng trách nhiệm vận hành. Tracking mới là một phần của bằng chứng đó, không phải toàn bộ việc chuyển giao.