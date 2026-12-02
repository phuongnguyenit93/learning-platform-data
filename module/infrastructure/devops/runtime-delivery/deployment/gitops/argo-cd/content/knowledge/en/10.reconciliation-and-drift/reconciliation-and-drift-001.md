# Hiểu vòng lặp reconciliation và điều kiện phát hiện OutOfSync

Argo CD liên tục đối chiếu trạng thái mong muốn của ứng dụng với trạng thái quan sát được trong Kubernetes. Kết quả `OutOfSync` cho biết có khác biệt cấu hình cần được hiểu và xử lý theo chính sách; nó không tự khẳng định ứng dụng đã hỏng, cũng không có nghĩa Argo CD sẽ lập tức sửa cluster.

Bài học thuộc chương **Đối chiếu và sai lệch** của module **DEVOPS_ARGO_CD**, giúp bạn đọc đúng vòng lặp reconciliation, xác định khi nào khác biệt trở thành `OutOfSync` và phân biệt việc quan sát với việc triển khai. Đây là nền tảng để thực hành phát hiện drift, tự sửa sai lệch và xử lý sự cố GitOps.

## 1. Hai trạng thái mà Argo CD đối chiếu

**Trạng thái mong muốn — desired state** là tập manifest được tạo từ nguồn Application đang chọn: Git revision, chart version, Helm values, Kustomize overlay và các override liên quan.

**Trạng thái live** là tài nguyên Kubernetes mà Argo CD quan sát và xác định thuộc phạm vi ứng dụng trong cluster đích.

Ví dụ desired Deployment:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:2026.11.0
```

Nếu live Deployment có `replicas: 5` trong khi field này vẫn thuộc phạm vi so sánh, đây là một khác biệt. Khác biệt có thể do người vận hành scale trực tiếp, HPA điều chỉnh hoặc desired state vừa đổi từ `5` xuống `3`.

Argo CD gọi trạng thái ứng dụng không khớp cấu hình đích là `OutOfSync`. Bản thân nhãn trạng thái chưa giải thích phía nào đã đổi hoặc vì sao. [Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

### Git là nguồn khai báo, manifest render là đối tượng so sánh

Với Helm và Kustomize, Argo CD không so trực tiếp một values file với Deployment live. Nó render hoặc build cấu hình thành manifest rồi đối chiếu tài nguyên tương ứng.

Do đó:

- Một commit chỉ thay comment có thể không làm manifest thay đổi.
- Một values key không được chart sử dụng có thể không tạo diff tài nguyên.
- Thay công cụ render hoặc dependency có thể làm manifest đổi dù file ứng dụng trong Git giữ nguyên.
- Một template sinh random có thể tạo desired state khác sau mỗi lần render.

Muốn giải thích `OutOfSync`, phải xem desired manifest thực tế của Application.

## 2. Các thành phần tham gia vòng reconciliation

| Thành phần | Vai trò trong mô hình đối chiếu |
|---|---|
| Application controller | Điều phối đối chiếu, đánh giá trạng thái và thực hiện sync theo yêu cầu/chính sách |
| Repo-server | Lấy và xử lý nguồn để tạo manifest ứng dụng |
| Kubernetes API và cache quan sát | Cung cấp trạng thái live cùng các cập nhật tài nguyên |
| API server của Argo CD | Cung cấp UI/API/CLI để người dùng quan sát và yêu cầu thao tác |

Repo-server không tự quyết định rằng Deployment phải được sửa ngay khi render ra manifest. Application controller kết hợp trạng thái quan sát với cấu hình Application để thực hiện vòng điều khiển. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Các thành phần sử dụng cache và hàng đợi. Mô hình dưới đây mô tả luồng logic, không có nghĩa mỗi sự kiện đều clone lại toàn bộ repository và gọi mọi API theo một chuỗi đồng bộ đơn giản.

## 3. Vòng lặp diễn ra như thế nào?

```mermaid
flowchart TD
    A[Sự kiện hoặc lịch đối chiếu] --> B[Đưa Application vào xử lý]
    B --> C[Xác định nguồn và revision]
    C --> D[Tạo desired manifest]
    B --> E[Đọc trạng thái live liên quan]
    D --> F[Ghép tài nguyên và so sánh]
    E --> F
    F --> G{Có đủ dữ liệu để kết luận?}
    G -->|Không| H[Báo lỗi hoặc Unknown]
    G -->|Có| I{Có khác biệt thuộc phạm vi?}
    I -->|Không| J[Synced]
    I -->|Có| K[OutOfSync]
    K --> L{Có yêu cầu hoặc chính sách sync phù hợp?}
    L -->|Có| M[Áp dụng thay đổi và quan sát tiếp]
    L -->|Chưa| N[Giữ trạng thái và chờ quyết định]
    M --> A
```

Có thể đọc vòng lặp theo sáu câu hỏi:

1. **Đang theo dõi nguồn nào?** Repository, chart, path và revision nào đang có hiệu lực?
2. **Desired manifest là gì?** Có render thành công và có đủ nguồn không?
3. **Live resources là gì?** Cluster nào, namespace nào và tài nguyên nào thuộc ứng dụng?
4. **Khác ở đâu?** Field thay đổi, tài nguyên thiếu hay tài nguyên cần prune?
5. **Tình trạng vận hành ra sao?** Workload đang Healthy, Progressing hay Degraded?
6. **Có được sửa không?** Sync thủ công, auto-sync, self-heal, prune và các ràng buộc liên quan cho phép gì?

Vòng lặp tiếp tục sau sync vì Kubernetes và các controller khác vẫn hoạt động. `Synced` là kết quả quan sát tại một thời điểm theo đầu vào và quy tắc hiện hành, không phải cam kết cluster sẽ không bao giờ thay đổi nữa.

## 4. Khi nào một ứng dụng được đánh dấu OutOfSync?

Trong một lần so sánh có đủ dữ liệu, những trường hợp cơ bản gồm:

| Trường hợp | Desired | Live | Ý nghĩa |
|---|---|---|---|
| Cấu hình khác nhau | Có tài nguyên với giá trị A | Cùng tài nguyên nhưng giá trị B | Có field thuộc phạm vi so sánh khác nhau |
| Tài nguyên thiếu | Có tài nguyên | Không tìm thấy tài nguyên tương ứng | Cần tạo hoặc khôi phục tài nguyên |
| Tài nguyên dư của ứng dụng | Không còn tài nguyên trong desired | Tài nguyên được theo dõi vẫn tồn tại | Có thể cần prune theo chính sách |

Khi một tài nguyên có khác biệt có ý nghĩa đối với sync và không bị loại khỏi phép đánh giá bằng cấu hình phù hợp, trạng thái Application có thể trở thành `OutOfSync`.

### Khác biệt field

Ví dụ:

```diff
 spec:
-  replicas: 3
+  replicas: 5
```

Cần xác định chiều diff từ công cụ đang dùng; dấu `+` không tự cho biết Git hay live là phía nào nếu chưa đọc phần tiêu đề. Sau đó xác định bên sở hữu field và nguyên nhân thay đổi.

### Tài nguyên bị xóa khỏi cluster

Nếu ConfigMap vẫn có trong desired manifest nhưng bị xóa live, tài nguyên đó thiếu so với trạng thái mong muốn. Việc ứng dụng tạm thời vẫn chạy nhờ dữ liệu đã nạp vào bộ nhớ không làm ConfigMap trở lại `Synced`.

### Tài nguyên bị bỏ khỏi desired state

Nếu một ConfigMap từng được Application quản lý nhưng không còn trong manifest được render, Argo CD có thể thấy nó là tài nguyên cần prune. Tắt prune không làm khác biệt biến mất; nó điều khiển hành động xóa. Một sync thành công nhưng không prune vẫn có thể để ứng dụng `OutOfSync`. [Các nguyên nhân khác biệt sau sync](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 5. OutOfSync không đồng nghĩa với có một người sửa sai cluster

Có hai hướng thay đổi thường gặp:

### Desired state đổi trước

Đội ứng dụng merge một bản phát hành mới. Argo CD render ra image mới, trong khi cluster vẫn chạy image cũ. `OutOfSync` lúc này là trạng thái chờ triển khai bình thường.

### Live state đổi trước

Người vận hành sửa ConfigMap trực tiếp hoặc một controller thay đổi field đang được Argo CD quản lý. Git giữ nguyên nhưng live khác đi. Đây là dạng drift thường được quan tâm trong vận hành GitOps.

Ngoài ra, còn có thay đổi đầu ra render hoặc khác biệt do API server/controller chuẩn hóa tài nguyên. Vì vậy, nên mô tả bằng bằng chứng: “field nào khác, desired là gì, live là gì, thay đổi xuất hiện khi nào”. Không chỉ ghi “ứng dụng drift” rồi sync lại theo thói quen.

## 6. Phạm vi quản lý quyết định tài nguyên nào được so sánh

Argo CD cần nhận diện tài nguyên thuộc Application bằng cơ chế resource tracking đang cấu hình, chẳng hạn annotation hoặc label. Nó không coi mọi tài nguyên trong cluster là thành viên của mọi Application. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Phân biệt:

| Tài nguyên live | Có tự trở thành tài nguyên dư của Application không? |
|---|---|
| ConfigMap từng được Application quản lý, nay bỏ khỏi desired | Có thể thuộc nhóm cần prune |
| ConfigMap không liên quan được tạo trong cùng namespace | Không tự động chỉ vì cùng namespace |
| Pod do Deployment controller tạo | Là tài nguyên phụ thuộc; không cần một manifest Pod riêng trong Git để Deployment được Synced |
| Tài nguyên bị thay metadata tracking | Cần kiểm tra việc nhận diện sở hữu trước khi kết luận |

Orphaned resource monitoring giúp phát hiện tài nguyên namespaced không thuộc Application nào trong phạm vi project được giám sát. Cảnh báo orphaned khác với kết luận rằng desired manifest của một Application đang khác live. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

Sự phân biệt này tránh một lỗi vận hành phổ biến: thấy một đối tượng lạ trong namespace rồi cho rằng sync có prune sẽ tự dọn đúng đối tượng đó.

## 7. So sánh không phải kiểm tra hai file YAML giống từng byte

Tài nguyên live có những dữ liệu do Kubernetes tạo hoặc điều chỉnh: UID, resourceVersion, status, field mặc định và metadata quản lý. Argo CD dùng cơ chế diff và các quy tắc chuẩn hóa/tùy chỉnh, thay vì yêu cầu văn bản YAML Git giống nguyên xi đầu ra `kubectl get -o yaml`.

Những nguồn khác biệt cần hiểu gồm:

- API server bỏ field không hợp lệ hoặc không thuộc schema được lưu.
- Mutating webhook thêm hoặc thay đổi cấu hình.
- Controller khác cập nhật field có chủ sở hữu riêng.
- Thứ tự hoặc cách biểu diễn dữ liệu khác sau khi API xử lý.
- Chart tạo dữ liệu mới bằng hàm ngẫu nhiên mỗi lần render.

Một số khác biệt có thể được chuẩn hóa hoặc cấu hình bỏ qua; một số vẫn tạo diff cần xử lý. Không mặc định rằng mọi khác biệt biểu diễn đều được Argo CD hiểu là tương đương. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### ignoreDifferences thay đổi điều kiện phát hiện

Nếu một field được loại khỏi phép so sánh, thay đổi chỉ ở field đó có thể không làm Application trở thành `OutOfSync`. Ví dụ có chủ đích khi một controller khác sở hữu replica:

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

Đây là ví dụ riêng, không áp dụng mặc định cho bài lab bên dưới. Cần có lý do về chủ sở hữu field trước khi thêm ngoại lệ.

Bỏ qua diff cũng không tự quyết định field có bị ghi khi sync hay không; hành vi sync cần được xem xét riêng. Một màn hình `Synced` chỉ có ý nghĩa trong phạm vi các field đang được đánh giá.

## 8. Sync status, health và operation là ba chiều khác nhau

| Thông tin | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| `status.sync.status` | Desired và live có khớp theo quy tắc so sánh không? | `Synced`, `OutOfSync`, `Unknown` |
| `status.health.status` | Tài nguyên đang vận hành như thế nào theo health check? | `Healthy`, `Progressing`, `Degraded` |
| `status.operationState.phase` | Operation triển khai được ghi nhận có kết quả gì? | `Running`, `Succeeded`, `Failed` |

Health của Argo CD được đánh giá theo loại tài nguyên và có thể có tùy chỉnh. Nó không chỉ là một cách viết khác của trạng thái sync. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Các tổ hợp hợp lệ về mặt khái niệm:

| Sync | Health | Cách hiểu |
|---|---|---|
| `Synced` | `Healthy` | Cấu hình khớp và tài nguyên đạt tiêu chí sức khỏe hiện hành |
| `Synced` | `Progressing` | Manifest đã khớp nhưng workload đang hội tụ |
| `Synced` | `Degraded` | Cấu hình đã đúng với Git nhưng workload vẫn có sự cố |
| `OutOfSync` | `Healthy` | Workload hiện tại khỏe nhưng chưa khớp cấu hình đích |
| `OutOfSync` | `Degraded` | Vừa khác cấu hình vừa có vấn đề vận hành cần phân tích |

Một operation `Succeeded` cũng không đảm bảo Application mãi `Synced`: sau đó có thể có chỉnh sửa live, desired mới hoặc tài nguyên chưa prune. Đọc trạng thái hiện tại cùng thời điểm và revision, không chỉ kết quả lần sync trước.

## 9. Khi chưa so sánh được, không nên đoán OutOfSync

Vòng đối chiếu cần biết cả desired lẫn live. Những lỗi như không đọc được repository, Helm render lỗi, Kustomize build lỗi hoặc không truy cập cluster có thể làm trạng thái so sánh không xác định và xuất hiện điều kiện lỗi.

`Unknown` hoặc một điều kiện như `ComparisonError` cần được đọc theo nguyên nhân cụ thể. Không gộp mọi lỗi thành `OutOfSync`, cũng không xem việc chưa có diff là bằng chứng cluster đang khớp.

Ví dụ:

```text
Không tải được repository values
    → chưa tạo được desired manifest đầy đủ
    → chưa có cơ sở để kết luận mọi tài nguyên đã khớp
```

Khi lỗi nguồn được sửa, refresh để Argo CD tạo lại desired state rồi mới đọc diff và quyết định sync. Nếu vẫn nhìn thấy kết quả cũ, xem cả thời điểm đối chiếu và trạng thái cache thay vì chỉ nhìn nhãn trạng thái còn lưu trong UI.

## 10. Điều gì kích hoạt reconciliation?

Các nguồn kích hoạt thường gặp gồm:

- Lịch kiểm tra nguồn định kỳ.
- Webhook thông báo thay đổi repository.
- Thay đổi của Application hoặc cấu hình liên quan.
- Sự kiện tài nguyên Kubernetes mà controller đang quan sát.
- Yêu cầu refresh từ UI, CLI hoặc API.

Webhook giúp rút ngắn thời gian chờ phát hiện thay đổi nguồn; nó không tự thay thế chính sách sync của Application. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

Tài liệu stable mô tả cấu hình thăm dò mặc định là `timeout.reconciliation: 120s` cộng jitter tới `60s`. Cần kiểm tra cấu hình đang chạy thay vì dùng giá trị mặc định làm cam kết thời gian phát hiện; hàng đợi, tải hệ thống, mạng, cache và webhook đều ảnh hưởng quan sát thực tế. [Tần suất kiểm tra nguồn](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository).

Không phải mọi cập nhật của mọi resource đều cần tạo một lần đối chiếu đầy đủ. Argo CD có cơ chế tối ưu và có thể bỏ qua những cập nhật không cần thiết theo cấu hình. Cấu hình bỏ qua sự kiện cập nhật và cấu hình bỏ qua khác biệt trong diff phục vụ các mục đích liên quan nhưng khác nhau; không dùng chúng thay thế lẫn nhau khi chẩn đoán. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

## 11. Refresh, sync và self-heal khác nhau như thế nào?

| Cơ chế | Mục tiêu chính | Có đồng nghĩa áp dụng manifest không? |
|---|---|---|
| Refresh | Yêu cầu cập nhật việc quan sát và so sánh | Không |
| Hard refresh | Làm mới cả thông tin nguồn/manifest cache liên quan để đối chiếu lại | Không |
| Sync thủ công | Yêu cầu đưa cluster về desired state theo các tùy chọn đã chọn | Có thao tác triển khai |
| Auto-sync | Tự yêu cầu sync khi đủ điều kiện chính sách | Có, khi điều kiện được đáp ứng |
| Self-heal | Cho phép tự đồng bộ để xử lý sai lệch live theo chính sách automated | Có, khi được bật và đủ điều kiện |
| Prune | Xử lý xóa tài nguyên quản lý không còn trong desired | Tác động xóa theo cấu hình |

Nếu auto-sync đang bật, một refresh có thể dẫn tới việc phát hiện khác biệt rồi controller quyết định sync. Đây là hệ quả của chính sách, không phải ý nghĩa của thao tác refresh tự nó là deploy.

Theo mặc định, chỉ bật automated sync không đồng nghĩa mọi chỉnh sửa live sẽ lập tức được sửa lại. `selfHeal` là lựa chọn riêng để xử lý sai lệch live theo cơ chế automated; `prune` là lựa chọn riêng cho tài nguyên cần xóa. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Ví dụ chính sách cho một môi trường đã được thiết kế để tự hội tụ:

```yaml
spec:
  syncPolicy:
    automated:
      selfHeal: true
      prune: true
```

Đây không phải cấu hình cần bật để Argo CD **phát hiện** `OutOfSync`. Với sync thủ công, Application vẫn được đối chiếu và hiển thị khác biệt. Ngoài chính sách, việc tự sync còn chịu các điều kiện như trạng thái ứng dụng, ràng buộc vận hành và kết quả các lần thử trước.

Với nhiều nguồn, tắt self-heal cũng không phải đảm bảo một sửa đổi live sẽ tồn tại mãi: thay đổi nguồn khác có thể kích hoạt auto-sync của tập tài nguyên chung. Cần đánh giá toàn bộ chính sách Application khi điều tra vì sao một chỉnh sửa bị ghi lại.

## 12. Bài lab: quan sát drift mà chưa bật tự sửa

Bài lab dùng một ConfigMap để tập trung vào đối chiếu, không cần image ứng dụng. Chỉ thực hiện trên repository và namespace thử nghiệm bạn quản lý.

### Nguồn Git

Đặt manifest sau tại thư mục `labs/reconciliation` của repository lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reconciliation-demo
  namespace: gitops-drift-lab
data:
  message: hello-gitops
```

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: drift-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/reconciliation
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-drift-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Thay URL bằng repository thật, bảo đảm quyền và project phù hợp. Ví dụ không khai báo automated sync để người học quan sát được trạng thái trước và sau hành động sửa.

### Lượt 1: tạo trạng thái nền

Sau khi tạo Application từ manifest theo quy trình lab:

```bash
argocd app get drift-lab --refresh
argocd app diff drift-lab
argocd app sync drift-lab
argocd app get drift-lab --refresh
```

Khi ConfigMap đã được áp dụng và không có khác biệt khác, sync status mong đợi là `Synced`.

### Lượt 2: chỉ thay live

Lệnh sau minh họa thay đổi có chủ đích trong namespace lab:

```bash
kubectl patch configmap reconciliation-demo -n gitops-drift-lab --type merge -p '{"data":{"message":"changed-in-cluster"}}'
argocd app get drift-lab --refresh
argocd app diff drift-lab
```

Giả sử không có ngoại lệ diff hay controller khác sửa lại field, desired vẫn là `hello-gitops`, live là `changed-in-cluster`; trạng thái mong đợi là `OutOfSync`.

Điểm cần quan sát: refresh đã phát hiện khác biệt nhưng không tự khôi phục giá trị vì ví dụ chưa bật automated sync.

### Lượt 3: sửa bằng sync

Sau khi đọc diff và xác nhận muốn khôi phục cấu hình Git trong lab:

```bash
argocd app sync drift-lab
argocd app get drift-lab --refresh
kubectl get configmap reconciliation-demo -n gitops-drift-lab -o jsonpath='{.data.message}'
```

Giá trị mong đợi trở lại `hello-gitops`. Vòng quan sát sau sync xác nhận live đã khớp, thay vì chỉ dựa vào việc lệnh sync đã được gửi.

### Lượt 4: thay desired có chủ đích

Sửa `message` trong Git thành một giá trị mới qua commit của lab. Sau khi Argo CD nhận revision mới, quan sát `OutOfSync` trước khi sync thủ công.

Lần này khác biệt bắt đầu từ desired state, khác với lượt sửa live. Hai lượt có thể cùng hiển thị `OutOfSync`, nhưng giải thích vận hành khác nhau.

## 13. Bộ lệnh đọc trạng thái khi điều tra

```bash
argocd app get drift-lab --refresh
argocd app manifests drift-lab
argocd app diff drift-lab
kubectl get application drift-lab -n argocd -o yaml
kubectl get configmap reconciliation-demo -n gitops-drift-lab -o yaml
```

Mỗi lệnh trả lời một câu hỏi:

- `app get`: trạng thái và nguồn đang được quan sát.
- `app manifests`: desired manifest mà nguồn tạo ra.
- `app diff`: khác biệt tài nguyên cần xem xét.
- Application YAML: chính sách, conditions, revision và operation được ghi nhận.
- Resource YAML: trạng thái live của đối tượng cụ thể.

`--hard-refresh` dùng khi cần làm mới thông tin nguồn/manifest cache liên quan, không phải một cách cưỡng ép cluster phải giống Git. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Trong script kiểm tra, lưu ý lệnh diff có thể trả mã khác `0` khi có khác biệt. Phân biệt kết quả “có diff” với lỗi lấy nguồn, kết nối hoặc xử lý manifest. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Nếu manifest có Secret hoặc dữ liệu nhạy cảm, giữ đầu ra trong phạm vi được phép. Bằng chứng điều tra có thể mô tả đường dẫn field và trạng thái khác nhau mà không công khai nội dung bí mật.

## 14. Những kết luận sai thường gặp

| Kết luận sai | Cách hiểu đúng hơn |
|---|---|
| Có commit mới thì phải OutOfSync | Chỉ khác biệt desired manifest có ý nghĩa mới tạo trạng thái khác cấu hình |
| OutOfSync nghĩa là ứng dụng đã ngừng phục vụ | Đây là sync status; xem thêm health và hành vi ứng dụng |
| Synced nghĩa là cấu hình nghiệp vụ chắc chắn đúng | Git có thể khai báo một cấu hình gây lỗi runtime |
| Refresh sẽ triển khai bản mới | Refresh cập nhật đối chiếu; sync phụ thuộc yêu cầu và chính sách |
| Tắt auto-sync là tắt phát hiện drift | Đối chiếu vẫn hoạt động, chỉ không tự triển khai theo policy đó |
| Tắt prune làm tài nguyên dư được coi là khớp | Khác biệt có thể vẫn tồn tại; chỉ hành động xóa chưa được thực hiện |
| Sync Succeeded thì không thể còn OutOfSync | Có thể còn tài nguyên cần prune hoặc xuất hiện khác biệt mới |
| Mọi Pod trong cây ứng dụng phải có YAML riêng trong Git | Các controller tạo tài nguyên con theo manifest cấp cao hơn |
| Không đọc được Git thì cứ bấm sync | Cần sửa khả năng tạo desired state trước |
| Mọi diff đều nên ignore | Cần xác định nguyên nhân và chủ sở hữu field trước khi tạo ngoại lệ |

## 15. Cách kết luận một lần đối chiếu bằng bằng chứng

Khi báo một trường hợp `OutOfSync`, nên ghi được:

1. Application, cluster, namespace và thời điểm quan sát.
2. Source revision hoặc bộ revision đang được dùng.
3. Tài nguyên và field khác biệt, hoặc tài nguyên thiếu/dư.
4. Desired value và live value trong phạm vi có thể chia sẻ.
5. Chính sách diff, sync, self-heal và prune liên quan.
6. Quyết định xử lý: cập nhật Git, sync khôi phục, điều chỉnh quyền sở hữu field hay sửa lỗi nguồn/quan sát.

Bạn nắm được vòng reconciliation khi có thể giải thích vì sao một thay đổi được phát hiện, vì sao nó dẫn tới trạng thái sync cụ thể và vì sao Argo CD có hoặc chưa có hành động sửa. Từ đó, `OutOfSync` trở thành thông tin vận hành có thể kiểm chứng thay vì một cảnh báo chỉ được xử lý bằng việc sync lại.