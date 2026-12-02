# Phân biệt bỏ qua khi đối chiếu với RespectIgnoreDifferences lúc đồng bộ

Trong Argo CD, một field bị bỏ qua khi tính diff chưa chắc được giữ nguyên lúc sync. `ignoreDifferences` xác định phần khác biệt không tham gia kết luận trạng thái `Synced` hay `OutOfSync`; `RespectIgnoreDifferences=true` yêu cầu giai đoạn sync tôn trọng cấu hình bỏ qua đó đối với tài nguyên đã tồn tại.

Bài học thuộc chương **Đối chiếu và sai lệch** của module **DEVOPS_ARGO_CD**, tập trung vào ranh giới giữa quan sát drift và áp dụng trạng thái mong muốn. Sau bài học, bạn có thể cấu hình hai cơ chế đúng vị trí, giải thích giới hạn khi tạo mới và kiểm chứng một lần sync có giữ được field được ủy quyền cho bên khác hay không.

## 1. Một ví dụ cho thấy hai câu hỏi khác nhau

Giả sử Git khai báo Deployment `payments` có ba replica:

```yaml
spec:
  replicas: 3
```

Một HPA đang quản lý workload và đã đưa số replica live lên `7`. Đội vận hành muốn:

1. Chênh lệch replica hợp lệ do autoscaler tạo ra không gây tín hiệu drift ngoài ý định.
2. Khi phát hành image mới, Argo CD không vô tình đưa replica về `3` trong lúc cập nhật Deployment.

Mục tiêu thứ nhất thuộc phép đối chiếu. Mục tiêu thứ hai thuộc hành vi đồng bộ. Chỉ cấu hình để UI không hiển thị diff replica mới đáp ứng câu hỏi đầu tiên.

Argo CD mặc định dùng `ignoreDifferences` để tính diff, còn khi sync thì áp dụng desired state. `RespectIgnoreDifferences` thay đổi cách chuẩn bị desired state cho bước sync. [Tài liệu Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

## 2. Ba lớp cần nhìn riêng

```mermaid
flowchart TD
    G[Git và công cụ render] --> D[Desired manifest]
    L[Live resource] --> C[Compare]
    D --> C
    I[ignoreDifferences] --> C
    C --> R[Sync status]
    R --> Q{Có yêu cầu hoặc chính sách sync?}
    Q -->|Có| P[Chuẩn bị target để áp dụng]
    D --> P
    L --> P
    X[RespectIgnoreDifferences] --> P
    P --> A[Áp dụng và quan sát lại]
```

Có thể đặt ba câu hỏi theo thứ tự:

- **Render:** nguồn hiện hành tạo ra manifest nào?
- **Compare:** những phần nào của manifest và live được dùng để đánh giá khác biệt?
- **Sync:** nếu triển khai, target được xử lý thế nào trước khi đưa tới Kubernetes?

Field không xuất hiện trong diff chưa chứng minh nó không có trong manifest gốc. Tương tự, manifest gốc chứa một giá trị chưa chứng minh lần sync có bật respect sẽ ghi nguyên giá trị ấy lên tài nguyên đã tồn tại.

## 3. ignoreDifferences thay đổi phép so sánh

Một rule hẹp cho Deployment ví dụ:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
```

Khi chỉ có replica khác nhau và rule có hiệu lực, chênh lệch này không được dùng như một diff thông thường để đánh dấu Application `OutOfSync`. Những field khác như image, env hoặc resource limits vẫn được đánh giá.

`group` là API group, vì vậy dùng `apps`, không phải `apps/v1`. `name` và `namespace` giúp giới hạn ngoại lệ đúng đối tượng. Nếu bỏ chúng, phạm vi có thể mở rộng tới nhiều Deployment của Application. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Rule phải khớp đầu ra render

Tên gốc trong một file nguồn có thể khác tên cuối sau Kustomize prefix/suffix hoặc Helm templating. Namespace cũng có thể được thêm trong quá trình build. Vì thế, kiểm tra group, kind, name, namespace và field path trên manifest đã render cùng resource live.

Một rule viết đúng cú pháp nhưng nhắm sai namespace không đạt mục tiêu. Không mở rộng ngoại lệ thành toàn bộ `spec` để tránh tìm nguyên nhân không khớp.

### Bỏ qua khác biệt không thay đổi Git

Nếu Git vẫn chứa `replicas: 3`, rule không tự sửa Git thành `7` và cũng không ghi nhận `7` như một giá trị phát hành mới. Nó chỉ thay đổi ý nghĩa của phép so sánh theo cấu hình đã chọn.

Trạng thái `Synced` lúc đó có nghĩa các phần đang được đánh giá đã khớp. Nó không có nghĩa mọi field trong Git giống mọi field live.

## 4. RespectIgnoreDifferences thay đổi bước chuẩn bị sync

Để tôn trọng rule khi đồng bộ tài nguyên đã tồn tại:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

Hai phần có trách nhiệm riêng:

| Cấu hình | Câu hỏi nó trả lời |
|---|---|
| `spec.ignoreDifferences` | Khác biệt nào bị loại khỏi phép đối chiếu? |
| `spec.syncPolicy.syncOptions` chứa `RespectIgnoreDifferences=true` | Có dùng cấu hình bỏ qua trong giai đoạn sync không? |

Argo CD tính toán và pre-patch desired state trước khi áp dụng để tôn trọng phần được ignore của live resource đã có. Nó không chỉnh sửa nguồn manifest trong Git. [Cơ chế RespectIgnoreDifferences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Không nên mô tả tùy chọn như một cam kết rằng mọi request đều xóa hẳn field ignored hoặc Kubernetes đã khóa field đó trước Argo CD. Cần hiểu nó là xử lý target cho lần sync, dựa trên cấu hình ignore và trạng thái live hiện hành.

### Điều xảy ra khi image thay đổi

Giả sử tài nguyên đã tồn tại:

| Field | Git | Live trước sync | Mục tiêu khi đã cấu hình ignore và respect |
|---|---|---|---|
| `spec.replicas` | `3` | `7` | Tôn trọng phần live được ủy quyền |
| Image | B | A | Cập nhật theo Git thành B |

Một Deployment vẫn được sync vì image khác, dù replica không xuất hiện trong diff. Chính tình huống này cần kiểm thử để xác nhận hành vi respect, thay vì chỉ quan sát `Synced` khi replica live đổi.

## 5. Chỉ ignore và ignore kèm respect khác nhau ra sao?

| Tình huống | Chỉ có ignoreDifferences | Có thêm RespectIgnoreDifferences |
|---|---|---|
| Chỉ field ignored khác | Khác biệt đó có thể không tạo OutOfSync | Phép compare vẫn bỏ qua như cũ |
| Resource được sync vì field khác | Không được xem compare rule là đảm bảo giữ field live | Sync xử lý phần ignored theo cấu hình respect |
| Không có rule khớp | Không có ngoại lệ cho field đó | Tùy chọn respect không tự tạo phạm vi bỏ qua |
| Resource chưa tồn tại | Tạo mới từ desired | Vẫn tạo mới từ desired |
| Field ignored trong Git được sửa | Có thể không tạo diff | Không kỳ vọng thay đổi đó ghi đè live đã có qua sync thông thường |

Cột cuối cho thấy một hệ quả quan trọng: khi đã chủ động ủy quyền field, một commit chỉ sửa field ấy có thể không còn là cách cập nhật nó. Nếu cần Git sở hữu lại, phải điều chỉnh thỏa thuận quản lý và cấu hình ignore tương ứng.

## 6. Tạo mới là giới hạn quan trọng

Tùy chọn respect chỉ có hiệu lực khi resource đã tồn tại trong cluster. Nếu chưa có live state, Argo CD áp dụng desired như khai báo để tạo tài nguyên. [Giới hạn tài nguyên chưa tồn tại](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Ví dụ desired ConfigMap:

```yaml
data:
  managed: git-v1
  delegated: bootstrap-value
```

Nếu object chưa có, `delegated` được tạo với `bootstrap-value` dù `/data/delegated` đã được ignore và respect đã bật. Không có giá trị live nào để giữ trong lần tạo đó.

Các tình huống phải xét như tạo mới gồm:

- Cài Application lần đầu khi resource chưa tồn tại.
- Resource đã bị xóa và cần khôi phục.
- Thay name hoặc namespace làm định danh resource thay đổi.
- Một quy trình triển khai xóa rồi tạo lại object.

Respect không lưu một bản sao bền của field live để phục hồi sau khi object mất. Thiết kế cần nêu rõ giá trị bootstrap và bên tiếp quản field sau khi tạo.

## 7. Phân biệt với quyền sở hữu field và controller

Kubernetes Server-Side Apply có field manager, ownership và conflict. RespectIgnoreDifferences không thay thế toàn bộ cơ chế này và không tự chuyển quyền sở hữu Kubernetes theo một kế hoạch hoàn chỉnh. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Nó cũng không khóa controller khác trong khoảng từ lúc đọc live đến lúc API server xử lý request. Nếu một field đang thay đổi liên tục, cần quan sát khả năng hội tụ thực tế, thay vì coi pre-patch như một giao dịch khóa field.

Với HPA, trước tiên xác định thiết kế scale. Kubernetes khuyến nghị không đặt `.spec.replicas` trong manifest Deployment khi HPA quản lý field đó. Việc chuyển một Deployment đang chạy sang cách quản lý mới cần xét phương thức apply và ownership hiện có. [Deployment replicas](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#replicas).

Một thỏa thuận quản lý field nên ghi được:

1. Bên sở hữu field động là ai.
2. Giá trị nào có hiệu lực khi khởi tạo resource.
3. Những field nào Argo CD tiếp tục quản lý.
4. Ai theo dõi giới hạn hợp lệ của field đã ủy quyền.
5. Làm thế nào chuyển lại quyền quản lý khi cần.

Không dùng ignore cùng respect chỉ để làm màn hình xanh mà chưa giải quyết hai controller có ý định mâu thuẫn.

## 8. Những tùy chọn liên quan không thay thế cho respect

### ApplyOutOfSyncOnly chọn resource, không chọn field

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ApplyOutOfSyncOnly=true
```

Tùy chọn này chỉ áp dụng những resource đang OutOfSync. Nếu image làm Deployment OutOfSync, resource đó vẫn được chọn; tùy chọn không tự giới hạn request chỉ còn field image. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

Đừng dùng việc một resource Synced bị bỏ qua ở lần thử đầu làm bằng chứng field của nó sẽ được giữ trong mọi lần sync về sau.

### Auto-sync và self-heal không quyết định phạm vi ignore

Auto-sync điều khiển việc tự yêu cầu triển khai khi đủ điều kiện. Self-heal cho phép tự đồng bộ để xử lý sai lệch live theo policy. Chúng không thay thế rule so sánh hay tùy chọn respect.

Riêng một khác biệt đã ignore có thể không làm Application OutOfSync để tự sync. Tuy nhiên, một image mới hoặc thay đổi nguồn khác vẫn có thể dẫn tới sync tài nguyên chứa field ignored. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### Prune và delete là vòng đời resource

Ignore một field không bảo vệ toàn bộ resource khỏi prune hoặc delete. Nếu Git bỏ một Secret hoặc PVC khỏi desired state, cần xem chính sách vòng đời của resource; rule trên một field không phải cơ chế giữ object tồn tại.

`IgnoreExtraneous` cũng là compare option cho trường hợp tài nguyên dư, không phải cách diễn đạt quyền sở hữu một field trong Deployment. [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

### Apply, replace và recreate cần được đánh giá riêng

Bài học minh họa luồng sync thông thường. Nếu có `Replace`, `Force`, Server-Side Apply hoặc lựa chọn operation riêng, đưa chúng vào bộ đầu vào kiểm chứng. Không bật một chế độ ghi khác để vượt qua xung đột rồi mặc định các giả định giữ live vẫn nguyên vẹn.

Đặc biệt, nếu object không còn tồn tại, giới hạn tạo mới vẫn là điều kiện cần xét.

## 9. Viết ngoại lệ hẹp và đọc được

### JSON Pointer cho một key cụ thể

Nếu label `platform.example.com/owner` do một thành phần khác quản lý hợp lệ:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /metadata/labels/platform.example.com~1owner
```

Trong JSON Pointer, `/` thuộc nội dung key được escape thành `~1`. Không viết đường dẫn khiến `platform.example.com` và `owner` bị hiểu là hai tầng object. [JSON Pointer và cấu hình diff](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Chọn list theo nội dung khi cần

Index container có thể thay đổi khi template thêm sidecar. JQ path expression có thể chọn phần tử theo tên thay vì mặc định container đầu luôn là `api`.

Nhưng bỏ qua một phần tử container cũng có thể che image, command và resources của nó. Hãy chọn đúng phần mà thỏa thuận quản lý cho phép, rồi xác minh tác động lúc sync.

### Manager có thể sở hữu phạm vi rộng

`managedFieldsManagers` giúp bỏ qua field thuộc một manager. Một manager thường có thể sở hữu nhiều field hơn field đang điều tra. Đọc managedFields live trước khi dùng và tránh wildcard rộng cho toàn ứng dụng khi nhu cầu chỉ là một field của một object.

Bài học dùng `spec.ignoreDifferences` để có phạm vi rõ ràng. Nếu hệ thống còn có rule ở cấp nền tảng hoặc cơ chế khác tùy phiên bản, cần kiểm kê chúng khi đánh giá kết quả; không kết luận chỉ từ manifest Application trích đoạn.

## 10. Bài lab: kiểm chứng bằng ConfigMap

Lab dùng dữ liệu công khai để mô phỏng một field được bên khác sở hữu. Nó giúp quan sát trực tiếp compare và sync mà không phải dựng autoscaler.

Thực hành trên repository và namespace riêng do bạn quản lý. Các URL dưới đây là minh họa, cần thay bằng nguồn thật.

### 10.1. Desired resource trong Git

Đặt manifest tại thư mục `labs/ignore-differences`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delegated-settings
  namespace: gitops-ignore-lab
data:
  managed: git-v1
  delegated: bootstrap-value
```

Quy ước:

- `data.managed` do Git quyết định.
- `data.delegated` được sửa ngoài Git để mô phỏng một chủ sở hữu khác.

Đây là mô hình thử cơ chế, không phải khuyến nghị sửa thủ công mọi ConfigMap production.

### 10.2. Application chỉ có ignore

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ignore-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/ignore-differences
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-ignore-lab
  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: delegated-settings
      namespace: gitops-ignore-lab
      jsonPointers:
        - /data/delegated
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

`group: ""` chỉ core API group của ConfigMap. Kiểm tra Argo CD/CRD hỗ trợ cấu hình và quyền project, repository, namespace phù hợp. Không bật automated sync trong lab để có thể đọc diff trước khi tự quyết định sync.

Sau khi tạo Application từ manifest:

```bash
argocd app get ignore-lab --refresh
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

ConfigMap mới cần có hai giá trị trong Git. Lần tạo này cũng minh họa rằng ignore không ngăn khai báo bootstrap được áp dụng.

### 10.3. Lượt A: chỉ thử compare

Thay field delegated live có chủ đích:

```bash
kubectl patch configmap delegated-settings -n gitops-ignore-lab --type merge -p '{"data":{"delegated":"external-v1"}}'
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
```

Nếu rule khớp và không có diff khác, riêng field delegated không tạo tín hiệu OutOfSync theo cấu hình lab. Ghi nhận đây mới là bằng chứng của compare.

### 10.4. Lượt B: sync vì field khác đổi

Sửa `data.managed` trong Git từ `git-v1` thành `git-v2`, giữ `delegated: bootstrap-value`. Sau khi Argo CD nhận revision mới:

```bash
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

`managed` cần đổi theo Git. Khi chưa bật respect, đừng coi ignore rule là đảm bảo giữ `external-v1`; desired vẫn có thể đưa field delegated về giá trị trong Git trong cách apply thông thường.

Ghi lại giá trị trước/sau và phương thức sync. Nếu kết quả khác dự đoán, kiểm tra options, cấu hình chung và tác nhân khác thay vì bỏ qua bằng chứng.

### 10.5. Lượt C: thêm respect rồi thử lại

Thêm option vào Application được quản lý:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
      - RespectIgnoreDifferences=true
```

Giữ rule ignore và xác nhận Application hiện hành đã nhận option. Đặt lại giá trị live:

```bash
kubectl patch configmap delegated-settings -n gitops-ignore-lab --type merge -p '{"data":{"delegated":"external-v2"}}'
```

Đổi `data.managed` trong Git thành `git-v3`, rồi refresh, xem diff và sync:

```bash
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
argocd app sync ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml
```

Với resource đã tồn tại và không có tác nhân cạnh tranh khác, kết quả cần kiểm chứng là:

```yaml
data:
  managed: git-v3
  delegated: external-v2
```

Lượt này chứng minh phần Git sở hữu vẫn cập nhật, trong khi phần live được ignore được tôn trọng ở bước sync.

## 11. Ma trận kiểm chứng cần đủ các điều kiện

| Ca thử | Cấu hình | Tín hiệu cần quan sát |
|---|---|---|
| Chỉ delegated khác | Ignore | Không có diff do riêng delegated |
| Managed đổi | Chỉ ignore | Không được suy ra delegated được bảo toàn |
| Managed đổi, resource đã tồn tại | Ignore + respect | Managed cập nhật và delegated live được tôn trọng |
| Resource chưa tồn tại | Ignore + respect | Resource tạo từ desired, gồm giá trị bootstrap |
| Rule sai namespace | Respect bật | Rule không khớp, mục tiêu bỏ qua không đạt |
| Git đổi chính field delegated | Ignore + respect | Không kỳ vọng commit đó ghi đè field đã ủy quyền của object hiện hữu |

Không nhất thiết tạo mọi ca bằng cách xóa object lab. Có thể chuẩn bị tài nguyên lab mới để kiểm tra bootstrap. Điều cần giữ là bằng chứng rõ ràng về resource đã hay chưa tồn tại trước operation.

## 12. Đọc cấu hình có hiệu lực và giải thích kết quả

Các lệnh đọc hữu ích:

```bash
kubectl get application ignore-lab -n argocd -o yaml
argocd app get ignore-lab --refresh
argocd app manifests ignore-lab
kubectl get configmap delegated-settings -n gitops-ignore-lab -o yaml --show-managed-fields
```

Kiểm tra theo thứ tự:

1. Application hiện hành có đúng rule và sync option chưa?
2. Rule có khớp group/kind/name/namespace và pointer không?
3. Resource có tồn tại trước lần sync không?
4. Có một thay đổi khác làm resource được sync trong lần thử không?
5. Có controller hoặc người khác ghi field sau sync không?
6. Có lựa chọn apply/replace/recreate hoặc operation override nào khác không?

Manifest gốc từ `app manifests` vẫn có thể chứa `bootstrap-value` ở field delegated. Điều này không tự chứng minh respect lỗi: nguồn render không bị sửa chỉ vì target của một lần sync được pre-patch. Bằng chứng cần đối chiếu là cấu hình thực tế, operation và live sau thao tác.

ManagedFields giúp xem workflow đang quản lý field nhưng không phải nhật ký đầy đủ của mọi lần ghi. Nếu field tiếp tục thay đổi, cần log/audit phù hợp để phân biệt Argo CD với thành phần khác.

Với Application do ApplicationSet hoặc ứng dụng cha quản lý, sửa template/manifest sở hữu cấu hình lâu dài. Thay đối tượng con có thể bị trả lại và làm lần kiểm chứng không dùng policy bạn tưởng đang có.

## 13. Nhận lại quyền quản lý bằng Git

Khi muốn Git quản lý lại một field từng được ignore:

1. Xác nhận ai đang sở hữu field và thay đổi vòng điều khiển đó theo thiết kế mới.
2. Khai báo giá trị Git mong muốn, xem xét tác động vận hành.
3. Thu hẹp hoặc bỏ rule ignore tương ứng trong kế hoạch chuyển quyền.
4. Xem diff xuất hiện, kiểm tra apply ownership và sync options.
5. Sync có kiểm soát, quan sát khả năng hội tụ và ghi nhận chủ sở hữu mới.

Chỉ bỏ respect trong khi vẫn giữ compare rule có thể tạo tình trạng khó quan sát: field tiếp tục bị che khỏi diff nhưng lại có thể chịu tác động khi resource sync vì lý do khác.

Nếu bỏ rule ignore, option respect cũng không tự giữ một ngoại lệ cho field đó. Hai cấu hình cần được review cùng ý định quản lý, không tách thành những cờ bật/tắt vô nghĩa về vận hành.

## 14. Các lỗi hiểu cần tránh

| Hiểu nhầm | Cách kiểm tra đúng |
|---|---|
| “Synced nghĩa là ignored field được bảo vệ lúc sync” | Thử sync vì một field khác thay đổi |
| “Bật respect là đủ, không cần ignore rule” | Xác minh có rule khớp đúng tài nguyên và field |
| “Respect sẽ giữ giá trị cũ sau khi resource bị xóa” | Xem giới hạn không có live state khi tạo mới |
| “ApplyOutOfSyncOnly chỉ gửi field có diff” | Nó chọn resource, không chọn field |
| “Rule ignore là chuyển quyền sở hữu SSA” | Xem riêng field manager và quy trình chuyển quyền |
| “Ignore replica là xử lý xong autoscaling” | Kiểm tra manifest, HPA, bootstrap và hành vi apply |
| “Bỏ qua cả spec giúp vận hành dễ hơn” | Nó cũng che nhiều thay đổi cấu hình quan trọng |
| “Desired manifest còn giá trị Git nên respect lỗi” | Xem target sync và live sau thao tác phù hợp |

Một ngoại lệ có thể vận hành lâu dài cần ghi rõ resource, field, chủ sở hữu, lý do bỏ qua, giá trị bootstrap và cách kiểm chứng. Compare trả lời phần nào khác biệt cần được báo; RespectIgnoreDifferences giúp đồng bộ tôn trọng phần đã ủy quyền khi resource đang tồn tại. Chỉ khi kiểm chứng cả hai giai đoạn, bạn mới biết cấu hình giảm nhiễu mà vẫn giữ được thỏa thuận quản lý trạng thái của ứng dụng.