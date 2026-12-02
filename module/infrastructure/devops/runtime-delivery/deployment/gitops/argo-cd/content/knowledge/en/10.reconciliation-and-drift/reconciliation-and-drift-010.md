# Xử lý sai lệch bằng thay đổi khai báo có thể truy vết

Xử lý drift theo GitOps cần đưa hệ thống về một trạng thái mong muốn đã được giải thích, review và truy vết. Một lần sửa live làm ứng dụng chạy lại có thể cần thiết trong sự cố, nhưng công việc chưa hoàn tất nếu Git vẫn khai báo điều ngược lại hoặc lần sync sau có thể xóa mất cách sửa đó.

Bài học thuộc chương **Đối chiếu và sai lệch** của module **DEVOPS_ARGO_CD**, tập trung vào quy trình từ phát hiện diff đến thay đổi khai báo và xác minh hội tụ. Bạn sẽ phân biệt khôi phục live theo Git, tiếp nhận một thay đổi live hợp lệ vào nguồn cấu hình và điều chỉnh quyền sở hữu field khi một controller khác cần quản lý nó.

## 1. Mục tiêu là quyết định trạng thái đúng, không chỉ làm hết OutOfSync

Ví dụ Git muốn Deployment `payments` có hai replica, còn live đang có bốn. Có ít nhất ba cách giải thích:

- Một thao tác scale ngoài quy trình đã tăng replica mà không có nhu cầu được chấp nhận.
- Người trực sự cố tăng replica để giảm quá tải và thay đổi này cần được giữ lâu dài.
- HPA hợp lệ đang điều chỉnh replica; Git đang khai báo quyền quản lý không phù hợp.

Cùng một diff cần ba hướng xử lý khác nhau. Sync ngay có thể phù hợp trường hợp đầu nhưng gây tác động ngược ở hai trường hợp sau. Sao chép live vào Git cũng không tự đúng, vì nó có thể ghi nhận một thay đổi chưa được xét duyệt hoặc một giá trị động không nên ghim.

Một quyết định xử lý drift nên ghi được:

```text
Quan sát nào dẫn tới quyết định?
Trạng thái nào được chấp nhận là mong muốn?
Field thuộc bên quản lý nào?
Nguồn khai báo cần sửa ở đâu?
Revision và kết quả triển khai nào chứng minh quyết định đã có hiệu lực?
```

Đây là quy trình đề xuất cho vận hành, cần áp dụng cùng quy định thay đổi và sự cố của tổ chức.

## 2. Đầu tiên phải biết Argo CD đang so sánh cái gì

Trạng thái mong muốn không luôn là file YAML dễ thấy nhất trong repository. Nó có thể đi qua Helm values, Kustomize overlay, tham số Application hoặc nhiều nguồn.

Trước khi sửa, thu thập bằng chứng đọc:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
argocd app history payments-staging
kubectl get application payments-staging -n argocd -o yaml
kubectl get deployment payments -n payments-staging -o yaml --show-managed-fields
```

Tên Application, namespace và workload cần thay bằng đối tượng thực tế. Các lệnh giúp đối chiếu nguồn, manifest được tạo, live object và lịch sử triển khai; lịch sử Argo CD là một phần bằng chứng, không thay thế hồ sơ review trong Git. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

Cần xác định:

1. Đúng cluster, namespace và định danh resource chưa?
2. Application đang theo branch, tag, commit hay chart version nào?
3. Có những lớp override nào tác động tới field?
4. Có conditions lỗi khiến desired hoặc live chưa được quan sát đầy đủ không?
5. Diff có phải dữ liệu thật khác hay một biến đổi hợp lệ do API/controller?
6. Auto-sync, self-heal và prune đang cho phép những hành động nào?

`Unknown` hoặc lỗi render không phải chỉ là một trường hợp OutOfSync cần bấm sync. Hãy khôi phục khả năng tạo và quan sát trạng thái trước khi kết luận cấu hình đúng.

## 3. Phân loại sai lệch để chọn cách xử lý

| Kết luận từ bằng chứng | Trạng thái mong muốn nên là gì? | Hành động khai báo hoặc triển khai |
|---|---|---|
| Live thay đổi không được chấp nhận, Git vẫn đúng | Giữ cấu hình Git | Review diff rồi sync khôi phục; ghi lại nguyên nhân drift |
| Sửa live hợp lệ cần giữ lâu dài | Cấu hình mới đã được xét duyệt | Sửa đúng nguồn trong Git, review và triển khai |
| Controller khác sở hữu field động hợp lệ | Quyền sở hữu được thống nhất | Sửa khai báo/ownership, thêm ngoại lệ hẹp khi có lý do |
| API loại field sai schema | Khai báo hợp lệ với API đang dùng | Sửa template, field, API hoặc nâng cấp CRD theo kế hoạch |
| Render sinh dữ liệu không ổn định | Đầu vào và đầu ra có thể tái tạo | Sửa chart/generator hoặc cách cấp dữ liệu |
| Không đọc được nguồn hoặc cluster | Chưa đủ bằng chứng | Sửa kết nối, credential hoặc lỗi render trước |

Argo CD mô tả nhiều nguyên nhân OutOfSync ngay sau sync, gồm controller/webhook sửa object, field không được lưu và template ngẫu nhiên. Vì thế, trạng thái diff cần được giải thích theo nguồn gốc của nó. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

```mermaid
flowchart TD
    A[Phát hiện sai lệch] --> B[Thu thập desired, live và revision]
    B --> C[Xác định nguyên nhân và chủ sở hữu]
    C --> D{Git hiện tại còn đúng?}
    D -->|Có| E[Review diff và khôi phục theo Git]
    D -->|Không| F[Sửa nguồn khai báo có thẩm quyền]
    F --> G[Review, render và merge]
    G --> H[Argo CD nhận đúng revision]
    E --> I[Sync theo chính sách]
    H --> I
    I --> J[Kiểm tra cấu hình và vận hành]
    J --> K[Liên kết bằng chứng và đóng xử lý]
```

## 4. Trường hợp Git đúng: khôi phục live có truy vết

Nếu một thay đổi live không có lý do được chấp nhận, không cần tạo một commit giả chỉ để đánh dấu đã bấm sync. Giữ desired state hiện hành, xem toàn bộ diff liên quan rồi thực hiện sync theo quy trình vận hành.

Ví dụ Git có image đã phê duyệt A, còn live bị đổi sang B ngoài quy trình. Hồ sơ xử lý có thể ghi:

```text
Application: payments-staging
Resource: apps/Deployment payments-staging/payments
Field: spec.template.spec.containers[name=api].image
Desired: image A theo revision đã xét duyệt
Live: image B
Quyết định: khôi phục image A
Bằng chứng: diff trước sync, operation và trạng thái sau sync
Nguyên nhân: request thay image ngoài quy trình, liên kết audit nếu có
```

Sync khôi phục nên được liên kết với sự cố hoặc thay đổi có trách nhiệm rõ ràng. Tính truy vết đến từ chuỗi quyết định, desired revision và bằng chứng thực thi, không phải mọi thao tác bắt buộc phải sinh một commit không có thay đổi cấu hình.

Sau khôi phục, điều tra vì sao drift phát sinh. Nếu một hệ thống tự động khác vẫn liên tục ghi image B, sync lặp lại chỉ tạo cạnh tranh giữa hai vòng điều khiển.

## 5. Trường hợp live hợp lệ: cập nhật đúng nguồn trong Git

Giả sử đội ứng dụng xác nhận bốn replica là cấu hình cố định cần dùng lâu dài. Thay đổi đúng vị trí có thể là:

### Với manifest trực tiếp

```diff
 spec:
-  replicas: 2
+  replicas: 4
```

### Với Kustomize overlay

```diff
 replicas:
   - name: payments
-    count: 2
+    count: 4
```

### Với Helm values

```diff
-replicaCount: 2
+replicaCount: 4
```

Ba ví dụ là các lựa chọn thay thế tùy cấu trúc nguồn, không phải yêu cầu sửa cả ba. Chọn field mà chart/overlay thực tế sử dụng.

Cần loại trừ override ưu tiên cao hơn. Chẳng hạn, sửa `replicaCount` trong file nhưng Application còn parameter đặt `replicaCount=2` có thể không đổi manifest. Thay một tài nguyên render ra bằng tay trong Git cũng không sửa được nguồn template đang tiếp tục tạo cấu hình cũ.

Argo CD hỗ trợ parameter overrides nhưng chúng có thể khiến trạng thái mong muốn bị phân tán giữa nguồn Git và cấu hình override. Khi cần truy vết lâu dài, xác định rõ nơi chứa khai báo có hiệu lực. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

### Không xuất toàn bộ live object rồi commit nguyên trạng

Lệnh đọc live có thể chứa:

- `status`, UID, resourceVersion và dữ liệu do cluster cấp.
- Managed fields và annotation của công cụ quản lý.
- Secret hoặc cấu hình nhạy cảm.
- Field được webhook/controller khác sở hữu.
- Giá trị mặc định không phản ánh ý định mới cần xét duyệt.

Dùng live làm bằng chứng để tạo một thay đổi khai báo có chủ đích. Review từng field cần chấp nhận, thay vì biến toàn bộ snapshot thành nguồn cấu hình mới.

## 6. Sửa đúng lớp sở hữu cấu hình

| Quan sát | Nơi cần kiểm tra/sửa |
|---|---|
| Helm values đúng nhưng Deployment render sai | Template, schema và lớp override của đúng chart version |
| Overlay staging bị bỏ qua | `Application.spec.source.path` và kustomization đang build |
| Application bị trả về revision cũ | Manifest nguồn của Application hoặc template ApplicationSet |
| Nguồn values mới chưa có hiệu lực | Revision của entry nguồn ref, đường dẫn và thứ tự file |
| Image bị đặt lại ngoài Git | Parameter, automation khác hoặc controller sở hữu image |
| Diff được che nhưng sync vẫn tác động field | Cấu hình compare và RespectIgnoreDifferences cần xem riêng |

Với ApplicationSet, controller duy trì Application theo template và chính sách chỉnh sửa đã cấu hình. Một chỉnh sửa trực tiếp trên Application con có thể không phải điểm thay đổi lâu dài; cần xử lý tại nguồn sở hữu tương ứng. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Nếu Argo CD tự quản lý cấu hình của chính nó, thay đổi chính sách Application có thể cũng nằm trong một vòng GitOps khác. Xác định chuỗi sở hữu trước khi tạm dừng hoặc bật lại tự đồng bộ để tránh cấu hình bị hoàn tác ngoài ý định.

## 7. Một pull request xử lý drift cần cung cấp gì?

Một PR tốt giúp người không tham gia sự cố hiểu vì sao trạng thái mới là đúng. Đề xuất ghi ngắn gọn:

```text
Vấn đề:
Replica live được tăng trong sự cố INC-204; Git vẫn khai báo 2 nên lần sync sau có thể đưa hệ thống về mức thiếu công suất.

Thay đổi:
Đặt replicas staging thành 4 tại overlay đang được Application sử dụng.

Lý do giữ thay đổi:
Kết quả kiểm tra tải và giới hạn tài nguyên cho phép mức này; đội ứng dụng xác nhận cấu hình cố định mới.

Xác minh:
Render overlay cho ra replicas 4, image và selector giữ theo cấu hình phát hành hiện hành. Kiểm tra diff chỉ có phạm vi được chấp nhận.

Triển khai và phục hồi:
Theo chính sách sync của staging. Nếu không đạt tiêu chí, tạo thay đổi đưa replica về mức đã thống nhất sau khi đánh giá tải.
```

Đây là ví dụ nội dung hồ sơ, không phải một biểu mẫu bắt buộc của Argo CD.

Không chỉ viết “fix drift” hoặc “make Synced”. Nêu resource, field, lý do và tác động dự kiến. Liên kết sự cố, bằng chứng kiểm tra và người/đội sở hữu theo quy trình của tổ chức; tránh đưa token hoặc payload Secret vào PR.

Một commit cũng nên có phạm vi dễ giải thích. Không gộp sửa drift replica với nâng chart, đổi namespace và refactor toàn bộ overlay nếu chúng không cùng mục tiêu cần thiết.

## 8. Merge chưa chắc Application đã nhận thay đổi

Sau khi merge, cần nối được:

```text
PR đã được chấp nhận
    → commit hoặc bộ artifact cụ thể
    → tham chiếu nguồn của Application
    → desired manifest mới
    → operation triển khai
    → live và hành vi ứng dụng
```

Nếu Application theo `main`, commit mới trên branch đó có thể trở thành desired revision khi được nhận. Nếu Application ghim một tag hoặc SHA cũ, sửa `main` chưa làm nó chuyển revision. Cần cập nhật tham chiếu phát hành theo quy trình môi trường. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Với Helm repository và values Git riêng, ghi lại cả chart version lẫn Git revision chứa values. Một PR đã merge vào repository values vẫn chưa được ứng dụng ghim tag cũ nhìn thấy.

Không di chuyển tag phát hành hoặc thay nội dung artifact đã phát hành chỉ để tránh cập nhật tham chiếu. Một tên tham chiếu cố định có ích cho truy vết khi nội dung nó đại diện cũng được giữ ổn định.

Argo CD có thể sync tự động sau khi nhận desired mới nếu automated policy được bật và đủ điều kiện. Vì vậy, merge có thể đồng thời là điểm cho phép triển khai theo quy trình của đội; bước review cần biết chính sách đó. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 9. Xử lý thay đổi khẩn cấp ngoài Git

Trong một sự cố, thao tác trực tiếp có thể được runbook cho phép để khôi phục dịch vụ. Để thay đổi đó có thể truy vết và không trở thành drift kéo dài, cần một kế hoạch từ lúc thực hiện.

Đề xuất ghi nhận:

1. Mục tiêu phục hồi và phạm vi resource/field cần đổi.
2. Giá trị trước/sau và thời điểm thực hiện.
3. Người hoặc hệ thống thực hiện, liên kết sự cố.
4. Tương tác dự kiến với auto-sync, self-heal và controller khác.
5. Hạn xử lý để đưa hệ thống về một trạng thái khai báo được chấp nhận.

### Không giả định tắt self-heal là giữ được mọi sửa live

Self-heal liên quan tự sửa sai lệch live, nhưng một lần sync do thay đổi desired khác vẫn có thể tác động tới resource. Tài liệu Argo CD lưu ý với Application nhiều nguồn, tắt self-heal không đảm bảo sửa live tồn tại nếu nguồn khác kích hoạt auto-sync. [Automatic Self-Healing](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automatic-self-healing).

Nếu runbook cần tạm điều chỉnh tự đồng bộ, thực hiện đúng nơi sở hữu policy, ghi lại cấu hình ban đầu và điều kiện khôi phục. Thao tác tắt policy là một thay đổi vận hành cần truy vết, không phải giải pháp lâu dài để bỏ quên trạng thái lệch.

### Kết thúc sửa khẩn cấp bằng một trong các quyết định rõ ràng

| Quyết định | Cách hoàn tất |
|---|---|
| Sửa live chỉ là tạm thời | Khôi phục theo desired đã được xác nhận, kiểm tra kết quả |
| Sửa live trở thành cấu hình chuẩn | PR cập nhật đúng nguồn và triển khai revision đó |
| Sửa live thuộc field động của controller | Thiết kế quyền sở hữu và ngoại lệ phù hợp, có tiêu chí quan sát |

Khôi phục policy tự đồng bộ sau khi đã xác nhận trạng thái đích và quá trình hội tụ phù hợp. Nếu bật lại quá sớm khi Git còn cấu hình cũ, hệ thống có thể lặp lại điều kiện gây sự cố.

## 10. Khi drift là hợp đồng giữa các controller

Một số khác biệt không nên giải quyết bằng việc chép giá trị hiện tại vào Git. Ví dụ HPA đang đặt replica theo tải, hoặc operator sinh Secret từ Custom Resource.

Hướng xử lý khai báo cần xác định:

- Git khai báo đầu vào nào của controller.
- Controller được phép sở hữu field hoặc tài nguyên đầu ra nào.
- Argo CD còn quản lý phần nào.
- Diff nào cần loại trừ để phản ánh đúng thỏa thuận.
- Khi sync, phần ignored có cần được tôn trọng hay không.

`ignoreDifferences` mặc định thuộc giai đoạn compare; `RespectIgnoreDifferences=true` liên quan xử lý ignore khi sync resource đã tồn tại. Chỉ che diff chưa chứng minh field live sẽ được giữ trong lần triển khai khác. [Respect ignore differences configs](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

Ngoại lệ cũng là một thay đổi khai báo có tác động: nó thu hẹp những điều GitOps quan sát hoặc áp dụng. Review phạm vi tài nguyên/field, lý do và chủ sở hữu như một phần của PR, thay vì thêm wildcard để ứng dụng tạm thời thành Synced.

## 11. Kiểm chứng trước sync và sau sync

### Trước triển khai

Render/build bằng công cụ và cấu hình phù hợp với Argo CD. Với Kustomize lab:

```bash
kustomize build apps/payments/overlays/staging
```

Với Helm, dùng chart revision và values thực tế. Sau đó kiểm tra manifest do Argo CD tạo, vì có thể còn Application override hoặc nguồn phụ không có trong lần chạy local:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Review cả tài nguyên tạo mới, đổi tên, đổi namespace và cần prune. Một thay đổi tưởng chỉ sửa field có thể kéo theo nhiều khác biệt nếu revision hoặc dependency cùng thay đổi.

### Sau triển khai

Xác minh theo hai lớp:

| Lớp | Bằng chứng |
|---|---|
| Cấu hình | Revision đúng, operation phù hợp, desired/live khớp trong phạm vi quản lý |
| Vận hành | Health, rollout, lỗi, khả năng phục vụ và tiêu chí nghiệp vụ liên quan |

Một Application Synced nhưng workload Degraded chưa hoàn thành mục tiêu phục hồi. Một workload vẫn phục vụ được nhưng desired/live còn lệch ngoài ý định cũng chưa kết thúc phần xử lý cấu hình.

Quan sát thêm qua những lần reconciliation phù hợp để phát hiện một controller khác ghi lại field. Không dùng một snapshot ngay sau sync làm bằng chứng duy nhất cho khả năng hội tụ lâu dài.

## 12. Phục hồi bằng thay đổi khai báo

Nếu một sửa đổi mới không đạt tiêu chí, tạo thay đổi đưa cấu hình về trạng thái đã biết và phù hợp hiện tại. Có thể dùng Git revert cho commit độc lập, nhưng nếu commit chứa nhiều phần hoặc đã có thay đổi tiếp theo, cần review phần hoàn tác để không loại bỏ công việc hợp lệ khác.

Ví dụ:

```diff
 images:
   - name: payments-api
-    newTag: "2026.11.1"
+    newTag: "2026.11.0"
```

Việc quay về image cũ cần xét tương thích với ConfigMap, schema dữ liệu và migration đã thực hiện. Git revert không tự đảo ngược database hoặc tác động tới hệ thống bên ngoài.

Argo CD có cơ chế lịch sử/rollback nhưng rollback bị giới hạn khi automated sync đang bật theo semantics của hệ thống. Một thay đổi Git bền vững giúp cấu hình đích tiếp tục giải thích được phiên bản cần chạy sau lần reconciliation tiếp theo. [Automated Sync Semantics](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

Tránh để cluster ở một trạng thái phục hồi trong khi nguồn mà Argo CD vẫn theo dõi đang yêu cầu quay lại cấu hình gây lỗi.

## 13. Bài lab: chấp nhận hoặc loại bỏ drift bằng bằng chứng

Lab dùng ConfigMap với dữ liệu công khai, namespace riêng và sync thủ công. URL dưới đây là ví dụ, cần thay bằng repository bạn quản lý.

### Desired resource trong repository

Đặt file tại `labs/traceable-drift/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: drift-decision
  namespace: gitops-trace-lab
data:
  mode: standard
```

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: traceable-drift-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/traceable-drift
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-trace-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Kiểm tra quyền và project phù hợp rồi tạo Application theo quy trình lab, sync nền:

```bash
argocd app sync traceable-drift-lab
argocd app get traceable-drift-lab --refresh
```

### Tình huống A: drift không được chấp nhận

Thay live có chủ đích:

```bash
kubectl patch configmap drift-decision -n gitops-trace-lab --type merge -p '{"data":{"mode":"temporary"}}'
argocd app get traceable-drift-lab --refresh
argocd app diff traceable-drift-lab
```

Giả sử quyết định của lab là `standard` vẫn đúng. Ghi diff, revision và lý do khôi phục, rồi sync:

```bash
argocd app sync traceable-drift-lab
kubectl get configmap drift-decision -n gitops-trace-lab -o jsonpath='{.data.mode}'
```

Giá trị mong đợi là `standard`. Không cần tạo một commit thay `standard` thành chính `standard`; lưu hồ sơ operation và quyết định xử lý.

### Tình huống B: thay đổi live cần được chấp nhận

Đặt live thành một giá trị lab mới:

```bash
kubectl patch configmap drift-decision -n gitops-trace-lab --type merge -p '{"data":{"mode":"enhanced"}}'
```

Giả sử đội ứng dụng xác nhận `enhanced` là cấu hình chuẩn mới. Tạo PR sửa đúng source file:

```diff
 data:
-  mode: standard
+  mode: enhanced
```

Trong PR, nêu đây là quyết định chấp nhận cấu hình mới, lý do và phạm vi. Sau review/merge, xác nhận Application đã nhận commit chứa thay đổi:

```bash
argocd app get traceable-drift-lab --refresh
argocd app manifests traceable-drift-lab
argocd app diff traceable-drift-lab
```

Có thể diff đã hết vì live vốn là `enhanced`; đây là kết quả hợp lệ khi desired mới được chấp nhận đã khớp live. Tuy vậy, cần ghi nhận đúng revision và bảo đảm giá trị đến từ nguồn khai báo thật, không phải một override bị bỏ quên.

Bài lab không yêu cầu thao tác trên production, commit Secret hoặc bật/tắt tự động hóa của hệ thống chung.

## 14. Bộ bằng chứng hoàn tất xử lý

Đề xuất một bản ghi gọn cho mỗi trường hợp:

| Thông tin | Nội dung cần có |
|---|---|
| Phạm vi | Application, cluster, namespace, resource và field |
| Quan sát | Desired/live trước xử lý, revision và thời điểm |
| Nguyên nhân | Tác nhân hoặc lớp cấu hình đã xác minh; phần chưa chắc chắn nếu còn |
| Quyết định | Giữ Git, chấp nhận thay đổi mới hoặc chuyển quyền field |
| Khai báo | PR/commit, revision hoặc bộ artifact được chọn |
| Thực thi | Operation/sync và policy liên quan |
| Kết quả | Cấu hình hội tụ và tiêu chí vận hành đạt |
| Việc còn lại | Khôi phục policy tạm thời, điều tra nguồn drift hoặc hạng mục phòng ngừa |

Không ghi “đã xử lý” chỉ vì refresh hiển thị Synced. Nếu trạng thái đạt nhờ một ngoại lệ mới, bằng chứng cần giải thích ngoại lệ đó và tác động tới sync. Nếu đạt nhờ sửa trực tiếp, cần chứng minh desired state đã được cập nhật hoặc cấu hình cũ đã được khôi phục theo quyết định.

## 15. Thói quen giúp giảm drift lặp lại

Argo CD khuyến nghị tổ chức cấu hình triển khai để có thể xét duyệt và truy vết thay đổi, đồng thời lưu ý công cụ render và nguồn cấu hình cần được quản lý phù hợp. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

Từ góc độ vận hành, nên duy trì những thói quen sau:

- Đặt nơi sở hữu rõ ràng cho image, replica, values và template Application.
- Giữ thay đổi nhỏ đủ để giải thích bằng một mục tiêu.
- Review manifest render và hành vi triển khai, không chỉ diff file nguồn.
- Gắn sửa khẩn cấp với thời hạn đưa về cấu hình được chấp nhận.
- Giữ tham chiếu artifact ổn định và đủ thông tin để tái tạo.
- Điều tra bên liên tục ghi live thay vì sync lặp hoặc mở rộng ignore thiếu lý do.

Một lần xử lý drift hoàn tất khi người khác có thể lần theo bằng chứng từ sai lệch ban đầu tới quyết định, nguồn khai báo, revision và trạng thái vận hành sau cùng. Chuỗi đó giúp Git tiếp tục giải thích cluster đang hướng tới cấu hình nào và vì sao.