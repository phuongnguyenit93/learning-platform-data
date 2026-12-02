# Thiết lập automated sync cho Application theo khai báo

Automated sync cho phép Argo CD chủ động triển khai trạng thái mong muốn khi phát hiện Application cần đồng bộ và các điều kiện cho phép được đáp ứng. Người vận hành khai báo chính sách trong Application, lưu thay đổi ở nguồn quản lý cấu hình và kiểm chứng bằng revision cùng kết quả trên cluster.

Bài học thuộc chương **Đồng bộ tự động** của module **DEVOPS_ARGO_CD**. Bạn sẽ thiết lập chính sách tự động bằng YAML, đọc đúng các cờ điều khiển, xác định nơi phải sửa khai báo và thực hành một luồng thay đổi Git được triển khai mà không cần gửi lệnh sync cho từng commit.

## 1. Xác định phần nào được tự động hóa

Trong luồng thủ công, sau khi desired và live khác nhau, người vận hành chủ động yêu cầu sync. Với automated sync, chính sách đã lưu trên Application cho phép controller quyết định bắt đầu operation phù hợp.

```mermaid
flowchart LR
    A[Thay đổi nguồn được theo dõi] --> B[Argo CD render desired]
    B --> C[Đối chiếu với live]
    C --> D{Cần sync và được phép?}
    D -- Có --> E[Controller bắt đầu operation]
    E --> F[Apply, hook, health theo cấu hình]
    D -- Chưa --> G[Giữ trạng thái và lý do quan sát]
```

Điểm thay đổi là bên khởi phát operation sau đối chiếu. Những yêu cầu về nguồn hợp lệ, quyền truy cập, tài nguyên Kubernetes và kết quả phục vụ vẫn cần được đáp ứng.

Ví dụ một nhóm chọn branch `main` của repository cấu hình cho staging. Sau khi PR đổi image được merge, Argo CD đọc bản cấu hình mới và triển khai theo chính sách Application. Quyết định cho phép nội dung vào branch trở thành một phần quan trọng của quy trình phát hành.

### Đầu vào vẫn phải tạo ra thay đổi desired

Một pipeline build image mới nhưng giữ nguyên manifest với cùng tag không tự cung cấp một revision cấu hình mới có nội dung khác. Nhóm cần định nghĩa cách cập nhật image tag/digest, values hoặc cấu hình triển khai ở nguồn được theo dõi.

Đối với GitOps, nên giữ đường đi rõ ràng từ artifact tới commit cấu hình và từ commit tới cluster. Tự động sync giúp thực hiện bước phân phối đã được khai báo.

## 2. Chính sách nằm trong spec của Application

Vị trí chính:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
```

Đây là một phần của Application custom resource. Nó không phải annotation trên Deployment hoặc tham số đặt trong values của workload nếu chart đó không dùng values để sinh Application.

Argo CD hỗ trợ quản lý Application qua Kubernetes manifest; có thể áp dụng khai báo bằng `kubectl apply` hoặc để một lớp GitOps quản lý object này. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Cần phân biệt hai lớp:

| Lớp | Ví dụ cấu hình | Vai trò |
|---|---|---|
| Application | Repository, path, destination, sync policy | Nói Argo CD triển khai ở đâu và theo cách nào |
| Resource ứng dụng | Deployment, Service, ConfigMap | Nói Kubernetes chạy workload gì |

Nếu Application được sinh từ Helm/Kustomize, hãy sửa đầu vào tạo Application ở đúng lớp. Việc chèn `syncPolicy` vào một Deployment không thiết lập automated sync cho Application.

## 3. Đọc đúng enabled, object rỗng và field bị bỏ qua

Những dạng khai báo dễ gây nhầm:

| Khai báo | Cách hiểu |
|---|---|
| Không có `spec.syncPolicy.automated` | Chưa cấu hình automated sync |
| `automated: {}` | Có bật automated sync theo cách khai báo tối thiểu |
| `automated.enabled: true` | Bật rõ ràng |
| `automated.enabled: false` | Tắt rõ ràng |
| Có object `automated`, nhưng `enabled` bỏ trống hoặc null | Được xử lý như bật |

Khi `enabled: false`, những cờ `prune`, `selfHeal`, `allowEmpty` có thể vẫn được lưu nhưng không làm automated sync hoạt động. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### Ví dụ bật và tắt có chủ đích

Bật:

```yaml
syncPolicy:
  automated:
    enabled: true
    prune: false
    selfHeal: false
    allowEmpty: false
```

Tắt trong khi vẫn giữ lựa chọn để đọc được:

```yaml
syncPolicy:
  automated:
    enabled: false
    prune: false
    selfHeal: false
    allowEmpty: false
```

Không thay `enabled: false` bằng `automated: {}` với ý định tắt. Hai dạng có ý nghĩa khác nhau.

Dùng boolean YAML `true` và `false`, không dùng chuỗi `"false"`. Sau khi áp dụng, đọc object live để chắc rằng API đã nhận cấu trúc như mong muốn.

### Kiểm tra phiên bản và CRD đang cài

Ví dụ trong bài dùng field `enabled` theo schema hiện hành. Kiểm tra môi trường thực tế:

```bash
argocd version
kubectl explain application.spec.syncPolicy.automated
```

Nếu CRD/phiên bản đang dùng chưa hỗ trợ field cần thiết, không coi YAML được lưu trong Git là bằng chứng tính năng đã có hiệu lực. Đối chiếu tài liệu cùng phiên bản, xử lý tương thích theo quy trình hệ thống; với mô hình cũ, việc loại bỏ object `automated` ở nguồn sở hữu là cách biểu đạt chính sách thủ công cần được xác minh trên live.

## 4. Tách các lựa chọn phụ thành quyết định riêng

Các field trong `automated` giải quyết những hành vi khác nhau:

| Field | Ý nghĩa | Mặc định khi không khai báo |
|---|---|---|
| `enabled` | Cho phép chính sách tự động hoạt động | Bật nếu object automated hiện diện |
| `prune` | Cho phép tự động xóa resource không còn trong nguồn | `false` |
| `selfHeal` | Cho phép tự động sửa sai lệch chỉ phát sinh ở cluster | `false` |
| `allowEmpty` | Cho phép trường hợp desired rỗng trong chính sách prune tự động | `false` |

Cấu trúc và giá trị mặc định của những field này được định nghĩa trong API Application. [SyncPolicyAutomated](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/types.go).

Một chính sách khởi đầu dễ quan sát cho lab là bật `enabled` và khai báo ba lựa chọn còn lại là `false`. Đây là lựa chọn phục vụ bài thực hành, không phải một cấu hình tối ưu chung cho mọi môi trường.

### Chọn theo mục tiêu vận hành

- Nếu mục tiêu trước mắt là tự triển khai commit cấu hình mới, bắt đầu bằng việc xác minh đúng nguồn và operation của commit đó.
- Nếu muốn tự sửa thao tác ngoài Git, đánh giá thêm ai đang ghi vào những field tương ứng và cách phối hợp với controller khác.
- Nếu muốn tự dọn tài nguyên đã bỏ khỏi desired, đánh giá ownership, dependency và dữ liệu trước khi bật quyền xóa.
- Nếu vòng đời ứng dụng có trạng thái không còn resource nào, mô tả rõ khi nào trạng thái rỗng là hợp lệ.

Không cần bật mọi cờ chỉ vì đã quyết định dùng automated sync. Mỗi thay đổi về hành vi nên có lý do và bằng chứng phù hợp.

## 5. Một Application hoàn chỉnh với chính sách tường minh

Ví dụ sử dụng Git chứa manifest thuần hoặc một thư mục Kustomize hợp lệ:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-config.git
    targetRevision: main
    path: environments/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
```

Thay repository và path bằng nguồn thật. Ví dụ giả định namespace đích đã tồn tại, project cho phép nguồn/destination và Argo CD đã có kết nối phù hợp.

Ý nghĩa những phần liên quan:

| Vị trí | Cần xác nhận |
|---|---|
| `metadata.namespace` | Nơi chứa object Application, ở đây là namespace Argo CD |
| `spec.project` | Phạm vi chính sách cho Application |
| `source.repoURL/path` | Nguồn tạo desired của workload |
| `source.targetRevision` | Nhánh, tag hoặc revision cần theo dõi |
| `destination` | Cluster và namespace triển khai |
| `syncPolicy.automated` | Hành vi bắt đầu sync tự động |

Namespace chứa Application và namespace workload có thể khác nhau. Đừng đổi `metadata.namespace` sang namespace workload chỉ vì hai phần đều có từ namespace.

Với Helm hoặc Application nhiều nguồn, cách khai báo source khác nhưng vị trí `spec.syncPolicy` vẫn thuộc Application. Xem cấu trúc source/destination và sync policy trong tài liệu tham chiếu khi mở rộng ví dụ. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Chọn revision phù hợp với cách phát hành

Theo dõi branch tạo luồng tự động nhận những thay đổi được merge vào branch đó. Ghim commit cụ thể tạo một mốc desired cố định; để phát hành bản tiếp theo cần cập nhật revision được khai báo.

Vì vậy, bật automated sync cho một Application ghim SHA không có nghĩa nó tự chọn commit mới nhất trên repository. Chính sách thực thi không thay quyết định chọn nguồn.

## 6. Sửa ở đúng nơi sở hữu Application

Trước khi thay YAML, xác định ai duy trì Application live:

| Nguồn sở hữu | Nơi sửa bền vững |
|---|---|
| File Application độc lập được đội quản lý trực tiếp | File đó và quy trình áp dụng tương ứng |
| Application cha quản lý manifest Application con | Repository/path của Application cha |
| ApplicationSet sinh Application | Template hoặc đầu vào của ApplicationSet |
| Chart/overlay sinh cấu hình Application | Values, template hoặc patch tạo kết quả cuối |

Ví dụ ApplicationSet dùng vị trí:

```yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: false
          allowEmpty: false
```

Đây chỉ là đoạn liên quan trong ApplicationSet, chưa phải manifest đầy đủ. `ApplicationSet.spec.syncPolicy` ở cấp ngoài có mục đích riêng; không thay cho sync policy của Application được sinh.

Nếu sửa Application con trực tiếp trong khi ApplicationSet vẫn sinh giá trị cũ, thay đổi có thể bị controller khôi phục. Cơ chế cho phép ngoại lệ tạm thời phải được thiết kế ở lớp quản lý phù hợp. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Tránh hai nguồn cùng tranh quyền ghi

Một thay đổi qua UI/CLI có thể có hiệu lực tức thời nhưng không trở thành nội dung nguồn của lớp đang quản lý Application. Nếu Git vẫn khai báo giá trị khác, lần reconcile kế tiếp có thể đưa cấu hình về lại.

Trong cấu hình theo khai báo, review cần nhìn cả kết quả render và object live. Có file đúng nhưng lớp cha chưa áp dụng file đó vẫn là một thay đổi chưa đi hết đường phân phối.

## 7. Bật chính sách là một thay đổi có tác dụng ngay khi đủ điều kiện

Khi Application đang OutOfSync, việc bật chính sách có thể khiến controller bắt đầu operation mà không cần người vận hành bấm Sync lần nữa. Trước thay đổi này, nên đọc diff hiện hành và source revision.

Một trình tự triển khai rõ ràng:

1. Xác nhận chủ sở hữu Application, nguồn và destination.
2. Render/review nội dung sẽ có tác dụng sau khi bật.
3. Sửa chính sách trong nguồn sở hữu và đưa qua quy trình thay đổi.
4. Áp dụng nguồn đó theo cơ chế của môi trường.
5. Đọc Application live, revision, operation và kết quả tài nguyên.

Với một Application độc lập trong lab, thao tác áp dụng có thể là:

```bash
kubectl apply -f application.yaml
kubectl get application catalog-staging -n argocd -o yaml
argocd app get catalog-staging --refresh --show-operation
```

Nếu Application được một lớp GitOps quản lý, dùng đường phân phối của lớp đó thay vì tự tạo một nguồn cạnh tranh.

### Commit chính sách và commit workload có thể khác nhau

Repository chứa Application có thể khác repository chứa workload. Cần theo dõi hai việc: chính sách đã được áp dụng lên Application chưa, và Application đã đọc revision workload nào.

Một PR bật policy đã merge không chứng minh workload revision mới đã được triển khai nếu lớp quản lý Application chưa xử lý thay đổi đó.

## 8. Khi nào controller thực sự bắt đầu operation?

Auto-sync đi qua những điều kiện của controller. Ví dụ, controller bỏ qua khi chính sách chưa bật, đã có operation khác, Application đang bị xóa hoặc sync status chưa phải OutOfSync. [Đường xử lý autoSync](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Những tình huống cần phân biệt khi quan sát:

| Quan sát | Hướng giải thích cần kiểm tra |
|---|---|
| Policy đã bật, app đang Synced | Có thể chưa có nội dung cần triển khai |
| Policy đã bật, sync status Unknown | Tìm lỗi đọc/render/đối chiếu trước |
| App OutOfSync, operation đang Running | Theo dõi operation đang có |
| App OutOfSync, không có operation mới | Kiểm tra policy, window, lịch sử và điều kiện lỗi |
| Operation có apply thành công nhưng health đang chờ | Điều tra rollout hoặc hook tương ứng |

Sync windows của project có thể cho phép hoặc chặn thao tác theo lịch. Tự động hóa ở cấp Application vẫn chịu điều kiện này. [Sync Windows](https://raw.githubusercontent.com/argoproj/argo-cd/stable/docs/user-guide/sync_windows.md).

### Phát hiện thay đổi có độ trễ

Argo CD có cơ chế đọc/đối chiếu định kỳ; webhook có thể giúp thông báo thay đổi nguồn sớm hơn. Cấu hình interval, queue, render và cluster đều ảnh hưởng thời gian quan sát. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

Không dùng một con số chờ cố định như bằng chứng policy sai. Xác định controller đã thấy revision mới chưa rồi mới điều tra bước khởi phát operation.

### Refresh giúp quan sát, không thay chính sách

Một lần `app get --refresh` yêu cầu làm mới thông tin. Nếu auto-sync đang bật và lần đối chiếu phát hiện đủ điều kiện, controller có thể triển khai theo policy. Vì vậy, thao tác đọc làm mới không nên được dùng để ngầm giả định hệ thống vẫn đang đóng băng triển khai.

## 9. Hiểu giới hạn của tự động thử lại

Auto-sync có quy tắc tránh lặp lại vô hạn cho cùng tổ hợp revision và tham số; self-heal cùng cấu hình retry liên quan tới những trường hợp khác nhau. Một thất bại ở cùng đầu vào không nên được hiểu là controller sẽ mãi khởi tạo operation mới. Rollback qua Argo CD cũng có ràng buộc khi automated sync đang bật. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Trong bài thiết lập ban đầu, điểm cần thực hiện là đọc message và operation state khi có lỗi. Quyết định cấu hình retry nên dựa trên loại lỗi và giới hạn mong muốn.

Ví dụ `Forbidden`, tên image sai và Job kiểm tra thất bại không có cùng cách khắc phục. Lặp lại thao tác không tự tạo quyền còn thiếu hoặc sửa nội dung desired sai.

Khi cần quay về nội dung trước, một thay đổi Git có thể truy vết là đường xử lý cần đánh giá cùng trạng thái ứng dụng. Khả năng đưa manifest về bản cũ vẫn phải xét dữ liệu và các hiệu ứng đã xảy ra.

## 10. Kiểm chứng bằng cả spec và status

Bằng chứng thiết lập nên gồm hai nhóm:

```text
Spec live: chính sách thực sự đang có hiệu lực trên Application
Status/operation/live resource: controller đã làm gì với nguồn đó
```

Lệnh đọc:

```bash
kubectl get application catalog-staging -n argocd -o yaml
argocd app get catalog-staging --show-operation
argocd app history catalog-staging
```

Ví dụ trích policy bằng PowerShell:

```powershell
$appState = argocd app get catalog-staging -o json | ConvertFrom-Json
$appState.spec.syncPolicy.automated
$appState.status.sync
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message
```

Xác nhận lệnh đọc thành công trước khi diễn giải null hoặc dữ liệu trống. Với nhiều nguồn, đối chiếu cả bộ revision được ghi nhận.

Có thể chờ trạng thái sync và health với giới hạn thời gian:

```bash
argocd app wait catalog-staging --sync --health --timeout 300
```

Lệnh wait hỗ trợ chờ những điều kiện đã chọn. Hết timeout cần quay lại đọc trạng thái thực tế; nó không tự hủy công việc trong cluster. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Synced và Healthy là bằng chứng theo mô hình đối chiếu/health của Argo CD. Với một dịch vụ, bổ sung phép kiểm tra phục vụ phù hợp với mục tiêu phát hành.

## 11. Lab: bật chính sách rồi triển khai một commit mới

Lab dùng namespace `gitops-auto-lab` đã tồn tại, repository riêng và Application độc lập do bạn sở hữu. Mục đích là quan sát tự động phân phối cấu hình, nên dùng ConfigMap để giảm phụ thuộc image, network và rollout.

### 11.1. Chuẩn bị nguồn workload

Trong repository lab, tạo thư mục `labs/auto-policy` chứa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: auto-policy-demo
  namespace: gitops-auto-lab
data:
  release: lab-v1
  message: initial-configuration
```

Commit và push vào branch dùng cho lab. Ghi lại SHA ban đầu.

### 11.2. Tạo Application với policy đang tắt

Lưu manifest Application ngoài thư mục workload để tránh đưa nó vào tập resource của chính lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: auto-policy-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/auto-policy
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-auto-lab
  syncPolicy:
    automated:
      enabled: false
      prune: false
      selfHeal: false
      allowEmpty: false
```

Thay repository bằng nguồn thật. Kiểm tra project, quyền và CRD hỗ trợ field trong ví dụ, rồi áp dụng theo quy trình lab:

```bash
kubectl apply -f application.yaml
argocd app get auto-policy-lab --refresh --show-operation
argocd app diff auto-policy-lab
```

Nếu không có một tác nhân khác triển khai, desired ConfigMap chưa tồn tại ở live và Application cần sync. Ghi spec policy và trạng thái quan sát được trước khi tiếp tục.

### 11.3. Bật bằng khai báo

Sửa đúng file sở hữu Application:

```diff
   syncPolicy:
     automated:
-      enabled: false
+      enabled: true
```

Đưa thay đổi vào nguồn quản lý và áp dụng file theo mô hình lab. Theo dõi bằng lệnh đọc/chờ, không gửi lệnh `app sync` để chứng minh lượt tự động này:

```bash
kubectl apply -f application.yaml
argocd app get auto-policy-lab --refresh --show-operation
argocd app wait auto-policy-lab --sync --health --timeout 180
kubectl get configmap auto-policy-demo -n gitops-auto-lab -o yaml
```

Ghi operation, revision được dùng và dữ liệu `lab-v1` trên ConfigMap. Nếu không thấy operation, dùng bảng điều tra ở phần sau thay vì thay đổi đồng thời nhiều cờ.

### 11.4. Commit một cấu hình workload mới

Sửa nguồn workload:

```diff
 data:
-  release: lab-v1
-  message: initial-configuration
+  release: lab-v2
+  message: delivered-from-git
```

Commit, push và ghi SHA mới. Chờ Argo CD đọc revision hoặc làm mới quan sát:

```bash
argocd app get auto-policy-lab --refresh --show-operation
argocd app wait auto-policy-lab --sync --health --timeout 180
kubectl get configmap auto-policy-demo -n gitops-auto-lab -o yaml
```

Một lệnh wait có thể gặp trạng thái Synced của revision trước nếu controller chưa thấy commit mới. Vì vậy, luôn đối chiếu revision được báo với SHA vừa push và dữ liệu `lab-v2` trên cluster trước khi kết luận.

Đây là điểm kiểm chứng quan trọng: thành công cần gắn với đúng nội dung, không chỉ với một trạng thái xanh bất kỳ.

### 11.5. Tắt rồi kiểm tra một commit kế tiếp

Đổi `enabled` về `false` trong nguồn sở hữu Application, áp dụng và đọc lại spec live. Chờ operation cũ kết thúc nếu đang có.

Sau đó tạo commit workload mới đổi `release` thành `lab-v3`. Quan sát Application đọc nguồn mới nhưng chưa tự triển khai commit này theo policy đã tắt. Bật lại qua khai báo và xác minh commit mới được triển khai.

Lab dùng commit mới để có đầu vào rõ ràng cho mỗi lượt quan sát. Không suy rộng kết quả sang mọi tình huống drift cùng revision hoặc retry sau lỗi mà chưa kiểm tra quy tắc liên quan.

## 12. Tắt automated sync không phải hủy toàn bộ hoạt động

Một thay đổi policy có phạm vi rõ: điều khiển việc khởi phát sync tự động. Operation đã bắt đầu cần được theo dõi riêng, và controller Kubernetes vẫn tiếp tục xử lý workload đang tồn tại.

Trong bảo trì, nên ghi lại:

- Policy ở nguồn sở hữu và policy live sau thay đổi.
- Operation đang chạy nếu có.
- Revision cùng nội dung đang triển khai.
- Những tác nhân khác còn có thể yêu cầu thay đổi.
- Điều kiện và người chịu trách nhiệm bật lại.

Đừng dùng việc tắt một cờ làm bằng chứng mọi thay đổi trong cluster đã dừng. Đồng thời, nếu Application được lớp cha quản lý, phải bảo đảm lớp cha không tiếp tục đưa policy về giá trị bật ngoài ý định bảo trì.

## 13. Điều tra khi đã khai báo nhưng chưa có kết quả mong muốn

| Triệu chứng | Kiểm tra trước | Cách xử lý theo bằng chứng |
|---|---|---|
| File nói bật nhưng live nói tắt | Nguồn sở hữu và lớp áp dụng Application | Đưa thay đổi đi hết đường phân phối |
| Bật rồi tự quay về cấu hình cũ | ApplicationSet hoặc Application cha | Sửa nguồn sinh cấu hình |
| Field không có trên live | CRD, kiểu dữ liệu, kết quả apply | Xử lý schema/phiên bản trước |
| Argo CD chưa thấy SHA mới | repoURL, branch/path, kết nối, thời điểm đọc | Xác minh nguồn và refresh |
| Revision đúng nhưng manifest không đổi | Values, điều kiện template, đường dẫn | Xem manifest render cuối |
| OutOfSync nhưng không khởi phát | Window, operation hiện tại, quy tắc revision và lỗi | Đọc conditions/message và history |
| Operation thất bại khi apply | Quyền, policy, API, nội dung resource | Sửa nguyên nhân thay vì chỉ bật thêm cờ |
| Operation chờ lâu | Hook, health, rollout, cluster | Kiểm tra resource đang chờ |
| Wait thành công nhưng workload vẫn bản cũ | Revision tại lúc wait, dữ liệu live | Đối chiếu đúng commit và nội dung |
| Xóa YAML nhưng resource còn lại | Chính sách prune và bảo vệ resource | Đánh giá vòng đời xóa riêng |

Một nguyên tắc điều tra hiệu quả là tìm điểm đầu tiên đường đi bị đứt: khai báo nguồn, object Application live, revision được đọc, manifest được render, operation hay kết quả tài nguyên.

## 14. Hoàn tất thiết lập bằng bằng chứng có thể truy lại

Automated sync được thiết lập có ý nghĩa khi bạn chỉ ra được nguồn quản lý policy, giá trị thực tế trên Application và một revision cấu hình cụ thể đã đi tới cluster theo đường tự động.

Giữ bản ghi ngắn gồm Application/môi trường, commit chính sách, revision workload, kết quả operation và kiểm tra sau triển khai. Khi Git tiếp tục là nơi thể hiện ý định, những thay đổi chính sách cũng có lịch sử và chủ sở hữu rõ ràng, giúp cơ chế phân phối tự động dễ vận hành và giải thích hơn.