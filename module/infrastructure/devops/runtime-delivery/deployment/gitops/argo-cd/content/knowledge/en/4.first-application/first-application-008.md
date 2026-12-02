# Xuất Application thành YAML để quản lý theo khai báo

## Mục tiêu bài học

Sau bài này, bạn có thể xuất một Application đang tồn tại, chuyển bản xuất thành manifest khai báo có thể review, giữ đúng các lựa chọn triển khai và đưa manifest vào Git mà không cần xóa rồi tạo lại Application.

Bài thuộc chương **Ứng dụng đầu tiên** của module `DEVOPS_ARGO_CD`. Việc chuyển từ cấu hình qua UI/CLI sang YAML giúp lưu lịch sử, tái tạo và chuẩn hóa quản lý. Điểm quan trọng là biến một ảnh chụp trạng thái live thành khai báo ý định rõ ràng, thay vì commit nguyên mọi field do hệ thống trả về.

## 1. Xuất ra YAML chưa phải đã quản lý bằng Git

Một Application đang tồn tại là đối tượng Kubernetes có cấu hình và trạng thái vận hành. Khi xuất nó, bạn nhận cả những thông tin có thể hữu ích để chẩn đoán nhưng không nên trở thành cấu hình nguồn.

Có thể phân biệt ba kết quả:

| Kết quả | Ý nghĩa |
| --- | --- |
| Bản export | Ảnh chụp đối tượng hiện tại để đọc và đối chiếu |
| Manifest khai báo | Những field bạn chủ động muốn quản lý |
| Nguồn Git có cơ chế áp dụng | Manifest được review, lưu và thực sự dùng để quản lý đối tượng |

Argo CD cho phép khai báo Application, project và các thiết lập bằng Kubernetes manifests, sau đó cập nhật qua `kubectl apply` hoặc cơ chế quản lý phù hợp. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

```mermaid
flowchart LR
    A[Application live] --> E[Export YAML]
    E --> C[Chọn field khai báo và giữ đúng ý định]
    C --> V[Dry-run và diff]
    V --> G[Review và lưu Git]
    G --> P[Apply hoặc controller quản lý]
    P --> A
```

Chỉ đưa một file vào repository không tự làm Argo CD đọc file đó. Phải xác định ai sẽ apply hoặc đối soát khai báo Application này.

## 2. Xác định đối tượng và bên đang sở hữu cấu hình

Ví dụ bài học:

```text
Application: demo-gitops
Namespace của Application: argocd
Cluster chứa Argo CD/context: kind-argocd-lab
Namespace workload: demo-app
```

Trước khi export, đọc:

```bash
kubectl --context kind-argocd-lab -n argocd get application demo-gitops -o yaml
argocd app get demo-gitops
```

Application cần được tìm ở cluster quản lý, không mặc định ở cluster chạy workload nếu hai nơi tách biệt.

Kiểm tra thêm:

- Có `ownerReferences` trỏ tới ApplicationSet không?
- Application có đang được một Application cha hoặc một nguồn Git khác quản lý không?
- Có automation cập nhật source parameters hay policy không?
- Có sync operation đang chạy hoặc đối tượng đang trong quá trình xóa không?

Nếu Application đã được ApplicationSet sinh, export có ích để đọc kết quả, nhưng chỉnh một bản YAML riêng không tự thay thế template gốc. Controller có thể đưa cấu hình về template theo policy. Hãy cập nhật ở nguồn sở hữu hoặc thiết kế chuyển giao rõ ràng. [Kiểm soát Application do ApplicationSet quản lý](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Luồng tiếp theo giả định một Application standalone mà bạn được phép chuyển sang nguồn khai báo trong lab. Với đối tượng đang xóa hoặc đang chịu quản lý từ nguồn khác, phải giải quyết tình trạng vòng đời/quyền sở hữu trước khi coi nó là nguồn để chuyển đổi.

## 3. Xuất một bản để đối chiếu

Với shell có redirect văn bản UTF-8 phù hợp, có thể dùng:

```bash
kubectl --context kind-argocd-lab -n argocd get application demo-gitops -o yaml > demo-gitops.export.yaml
```

`kubectl get` hỗ trợ xuất YAML để xem đối tượng. [Tham chiếu kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/).

Nếu dùng PowerShell, có thể chủ động chọn encoding:

```powershell
$appYaml = kubectl --context kind-argocd-lab -n argocd get application demo-gitops -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không xuất được Application' }
$appYaml | Set-Content -LiteralPath '.\demo-gitops.export.yaml' -Encoding utf8
```

Đọc lại file sau khi xuất để xác nhận không rỗng và đúng đối tượng. Không dùng một file rỗng từ lệnh thất bại làm dữ liệu đầu vào để tạo lại cấu hình.

Một cách đọc qua Argo CD CLI là:

```bash
argocd app get demo-gitops -o yaml
```

Lệnh dùng kết nối tới instance Argo CD hiện được chọn trong CLI. Cần kiểm tra đúng instance như khi dùng `kubectl`. [Lệnh app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Bản export là tài liệu tham chiếu trong lúc chuyển đổi. Trước khi commit, kiểm tra xem spec hoặc annotation có chứa thông tin nhạy cảm, values inline hoặc dữ liệu không nên công khai không.

## 4. Field nào nên giữ, field nào nên loại khỏi manifest nguồn?

| Field/nhóm | Cách xử lý cho manifest khai báo |
| --- | --- |
| `apiVersion`, `kind` | Giữ đúng loại Application và API được hỗ trợ |
| `metadata.name`, `metadata.namespace` | Giữ danh tính đối tượng cần quản lý |
| Labels/annotations có ý nghĩa vận hành | Giữ theo quyết định quản lý, không xóa hàng loạt |
| `spec` | Giữ đầy đủ các lựa chọn có ý nghĩa cần bảo toàn |
| `status` | Không dùng làm nguồn khai báo; controller cập nhật |
| `metadata.uid`, `resourceVersion`, `generation` | Loại khỏi bản khai báo nguồn |
| `metadata.creationTimestamp`, `managedFields` | Loại khỏi bản khai báo nguồn |
| Annotation thao tác một lần | Đánh giá và loại nếu không phải ý định cần lặp lại |
| `operation` ở top level nếu có | Không đưa yêu cầu vận hành nhất thời vào manifest nguồn thông thường |
| `ownerReferences` | Không sao chép máy móc; xác định quan hệ sở hữu thật |
| `finalizers` | Quyết định về vòng đời xóa, không phải metadata rác |

Các trường quản lý của Kubernetes phản ánh đối tượng live và bên sở hữu field. Chúng khác với khai báo những gì bạn muốn hệ thống duy trì. [Server-Side Apply và field management](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Ví dụ về những dữ liệu thường xuất hiện trong bản export:

```yaml
metadata:
  name: demo-gitops
  namespace: argocd
  creationTimestamp: "..."
  generation: 7
  resourceVersion: "..."
  uid: "..."
status:
  health:
    status: Healthy
  sync:
    status: Synced
```

Không copy những giá trị thời điểm, UID hoặc trạng thái sức khỏe vào manifest chuẩn. `Synced` là kết quả được controller tính, không phải trạng thái người dùng có thể bảo đảm bằng một dòng YAML trong Git.

## 5. Giữ đúng spec trước khi tối giản

Mục tiêu chuyển đổi đầu tiên là bảo toàn ý định. Không rút một Application phức tạp về mẫu ngắn rồi mặc định nó tương đương.

Cần rà soát các nhóm sau trong spec hiện có:

- Project và source repository.
- `targetRevision`, path hoặc chart.
- `source` hay `sources` nếu có nhiều nguồn.
- Helm values/parameters, Kustomize options hoặc plugin configuration.
- Destination cluster và namespace.
- Automated sync, prune, self-heal và các sync options.
- Ignore rules, retry, revision history hoặc cấu hình khác đang có vai trò.

Cấu trúc field và lựa chọn được mô tả trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ, bỏ một Helm parameter có thể làm image được render khác. Bỏ một ignore rule có thể tạo diff mới. Đổi `automated` có thể làm thay đổi nhịp triển khai. Đây đều là thay đổi hành vi, không đơn thuần làm YAML gọn hơn.

Nếu spec hiện có những giá trị đã được một công cụ override, cần quyết định có đưa chúng về nguồn khai báo hay chuyển trách nhiệm sang nguồn khác. Một bản khai báo bỏ qua override đang có hiệu lực có thể không tái tạo được manifest bạn đang quan sát.

Đừng đổi name hoặc namespace chỉ để tên file đẹp hơn. Hai field đó thuộc danh tính Application. Tên file có thể chọn lại mà vẫn giữ danh tính của đối tượng.

## 6. Finalizer và owner reference cần quyết định riêng

### Finalizer của Application

Ví dụ finalizer có thể xuất hiện:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Khi xóa Application có finalizer này, application controller thực hiện luồng xóa tài nguyên được quản lý. Vì vậy không thêm hoặc loại finalizer chỉ vì đang “làm sạch export”. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Trong lần chuyển đổi, ghi nhận lựa chọn vòng đời hiện tại và giữ hoặc điều chỉnh theo một quyết định đã review. Nếu muốn thay đổi cách xóa, xem đó là một thay đổi riêng có ảnh hưởng tới workload.

### Owner reference

Application do ApplicationSet tạo thường có quan hệ sở hữu tới ApplicationSet. Sao chép owner reference có UID vào một bản khai báo mới ở môi trường khác không tạo ra một nguồn quản lý đúng; UID đó gắn với đối tượng cụ thể trong cluster cũ.

Việc bỏ field khỏi file cũng không đồng nghĩa quan hệ live tự bị xóa hoặc quyền sở hữu controller đã được chuyển giao. Cần đọc cơ chế apply và vòng đối soát đang hoạt động. Với bài lab standalone, không nên có một controller cha tiếp tục ghi cấu hình ngược với file mới.

## 7. Ví dụ manifest khai báo sau khi biên tập

Giả sử Application lab ban đầu có đúng các lựa chọn trong ví dụ dưới đây và chưa có quyết định cascade deletion cần giữ. Bản khai báo tối thiểu có thể là:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo-gitops
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: gitops-lab
spec:
  project: default
  source:
    repoURL: https://git.example.com/learning/demo-deploy.git
    targetRevision: main
    path: manifests/demo
  destination:
    server: https://kubernetes.default.svc
    namespace: demo-app
  syncPolicy: {}
```

URL là địa chỉ mẫu, cần giữ URL thật của Application khi thực hành. `default` chỉ dùng nếu project lab đó thực sự phù hợp. Không lấy spec mẫu để ghi đè một Application khác có source hoặc policy riêng.

Mẫu cố ý không có `status`, UID, resource version hoặc yêu cầu operation nhất thời. `metadata.namespace` là nơi chứa Application, không phải namespace workload.

Có thể lưu manifest chuẩn trong repository cấu hình:

```text
platform-config/
└── applications/
    └── lab/
        └── demo-gitops.yaml
```

Bản export thô phục vụ đối chiếu; file `applications/lab/demo-gitops.yaml` mới là tài liệu muốn review và quản lý lâu dài.

## 8. Hai kiểu diff trả lời hai câu hỏi khác nhau

| Lệnh | Đối tượng đang được so sánh |
| --- | --- |
| `kubectl diff -f applications/lab/demo-gitops.yaml` | Khai báo Application với Application CR trong cluster quản lý |
| `argocd app diff demo-gitops` | Manifest workload mong muốn với tài nguyên live của Application |

Một Application có thể khớp file khai báo của nó nhưng workload vẫn OutOfSync. Ngược lại, workload đang Synced nhưng file Application trong Git chưa được áp dụng hoặc khác live Application.

Có hai tầng nguồn:

```text
Git quản lý Application
  → Application chọn source/revision/path của workload
      → Git hoặc nguồn workload
          → Deployment, Service và tài nguyên đích
```

Hai tầng có thể ở cùng repository hoặc tách riêng. Điều quan trọng là nguồn nào quản lý Application và nguồn nào cung cấp manifest workload phải được biết rõ.

## 9. Dry-run và diff trước khi áp dụng

Giả sử file chuẩn nằm tại `applications/lab/demo-gitops.yaml`. Có thể kiểm tra phía server bằng:

```bash
kubectl --context kind-argocd-lab apply --server-side --dry-run=server --field-manager=lab-application-config -f applications/lab/demo-gitops.yaml
kubectl --context kind-argocd-lab diff --server-side --field-manager=lab-application-config -f applications/lab/demo-gitops.yaml
```

Dry-run kiểm tra yêu cầu mà không lưu thay đổi đối tượng. Diff giúp xem nội dung apply dự kiến khác live thế nào. Các lệnh vẫn cần kết nối, quyền và CRD Application trên cluster. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/), [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/).

Với lần chuyển đổi giữ nguyên hành vi, những điều cần xác nhận là:

- Không đổi source, revision, path, tham số hoặc destination ngoài dự định.
- Không vô tình bật automated sync/prune.
- Không có yêu cầu operation cũ được đưa trở lại.
- Không đổi finalizer hoặc quan hệ sở hữu mà chưa được giải thích.
- Danh tính name/namespace vẫn là đối tượng hiện có.

Server-side apply theo dõi field manager và có thể báo xung đột với bên đang sở hữu field. Đừng tự thêm `--force-conflicts` chỉ để lệnh chạy qua; trước hết cần xác định ai nên quản lý field và cách chuyển giao phù hợp. [Field ownership trong Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Lệnh diff có thể dùng exit code khác 0 để báo có khác biệt; đọc kết quả và phân biệt với lỗi thực thi khi dùng trong CI.

## 10. Lưu Git rồi áp dụng theo cơ chế đã chọn

Review đúng file chuẩn:

```bash
git diff -- applications/lab/demo-gitops.yaml
git diff --check
```

Với file mới chưa được Git theo dõi, đọc nội dung trực tiếp hoặc xem staged diff sau khi add; `git diff` thông thường không tự hiển thị toàn bộ file untracked.

Commit có thể theo dạng:

```bash
git add applications/lab/demo-gitops.yaml
git diff --cached -- applications/lab/demo-gitops.yaml
git commit -m "Manage demo-gitops Application declaratively"
```

Đưa thay đổi qua quy trình review/push/merge của repository. Không commit bản export thô nếu nó chứa dữ liệu vận hành hoặc thông tin không được chọn làm cấu hình.

Nếu bước lab dùng `kubectl` làm bên áp dụng khai báo và dry-run/diff đã phù hợp:

```bash
kubectl --context kind-argocd-lab apply --server-side --field-manager=lab-application-config -f applications/lab/demo-gitops.yaml
```

Lệnh áp dụng vào Application cùng name/namespace; không cần xóa đối tượng trước. Sau đó Kubernetes vẫn thêm và cập nhật metadata/status của live object như bình thường.

Nếu quy trình chính thức sẽ dùng một Application cha hoặc cơ chế khác để quản lý file này, hãy thiết kế chuyển giao sang bên đó, thay vì để cả hai nguồn tiếp tục quyết định cùng field mà không có quy tắc.

## 11. Kiểm chứng sau chuyển đổi

Đọc lại Application và workload:

```bash
kubectl --context kind-argocd-lab -n argocd get application demo-gitops -o yaml
argocd app get demo-gitops --refresh
argocd app diff demo-gitops
```

So sánh name, namespace, project, source, destination và policy với ý định đã được review. Có thể ghi nhận UID trước/sau để xác nhận vẫn là đối tượng cũ nếu không có tác nhân nào xóa/tạo lại trong khoảng thực hiện.

Nếu mục tiêu chỉ chuyển cách quản lý, không cần có một lần rollout workload mới để chứng minh thành công. Cần chứng minh cấu hình Application đã được quản lý đúng và không tạo thay đổi triển khai ngoài dự định.

Đừng kỳ vọng YAML live giống nguyên văn file trong Git: server vẫn có UID, generation, resourceVersion, status và managedFields. Điều cần khớp là những field khai báo theo cơ chế quản lý, không phải mọi dòng của ảnh chụp live.

Để kiểm tra khả năng tái tạo, dùng một sandbox phù hợp có đủ prerequisite như project, repository access và destination. Không cần xóa Application đang quản lý workload chỉ để thử recreate: thao tác xóa còn chịu finalizer và chính sách vòng đời.

## 12. Git trở thành nguồn quản lý khi nào?

Có ba cách triển khai quy trình thường gặp:

| Cơ chế | Cách thay đổi đi vào cluster |
| --- | --- |
| Người vận hành apply từ commit đã duyệt | Quy trình thủ công có kiểm soát phiên bản |
| Pipeline apply manifest Application | Pipeline được cấp quyền và chạy theo thay đổi đã duyệt |
| Application cha quản lý các Application con | Argo CD đối soát lớp khai báo Application theo Git |

Trong cả ba, cần nêu rõ bên sở hữu cấu hình. Việc export không tự đăng ký file vào một Application cha và không tự bật vòng GitOps cho Application CR.

Sau chuyển đổi, các chỉnh sửa có chủ đích nên đi vào nguồn quản lý đã chọn. Chỉnh trực tiếp trên UI có thể chỉ là thay đổi live và bị nguồn khai báo ghi đè sau đó. Nếu cần can thiệp tạm thời, ghi nhận và đưa quyết định cuối về nguồn thích hợp.

## 13. Lỗi thường gặp khi biến export thành nguồn

| Lỗi | Hệ quả hoặc hướng sửa |
| --- | --- |
| Commit cả `status` | Lưu kết quả quan sát cũ thay vì ý định |
| Giữ UID/resourceVersion | Mang danh tính/thông tin phiên bản live vào cấu hình nguồn |
| Bỏ toàn bộ annotations | Có thể làm mất cấu hình vận hành cần thiết |
| Xóa finalizer như metadata rác | Có thể thay đổi hành vi xóa workload |
| Copy owner reference sang môi trường khác | Giữ quan hệ tới UID không còn đúng |
| Bỏ values/parameters hoặc nguồn thứ hai | Thay đổi manifest workload mà không nhận ra |
| Đổi tên Application để “quản lý bằng Git” | Có thể tạo Application thứ hai cùng nhắm một tập workload |
| Xóa rồi tạo lại trước apply | Tạo tác động vòng đời không cần thiết và có thể cascade |
| Lưu YAML nhưng không có bên đọc/apply | Git chưa thực sự điều khiển đối tượng |
| Cùng để ApplicationSet và YAML riêng sửa spec | Controller có thể liên tục đưa cấu hình về nguồn khác |

## 14. Bài tập tự kiểm tra

Một bản export chứa `status`, `metadata.uid`, `managedFields`, một finalizer Argo CD, Helm parameter image tag và `ownerReferences` tới ApplicationSet.

1. Những field nào là dữ liệu quan sát hoặc metadata do server quản lý?
2. Vì sao finalizer không được xử lý giống UID?
3. Bỏ Helm parameter có thể làm thay đổi gì?
4. Vì sao một file Application riêng chưa chắc là nơi nên sửa khi có ApplicationSet owner?
5. `kubectl diff -f app.yaml` và `argocd app diff` đang so sánh hai tầng nào?

Gợi ý: metadata/runtime không phải nguồn ý định; finalizer điều khiển vòng đời xóa; parameter tham gia render; controller cha có thể sở hữu cấu hình; một lệnh so sánh Application CR, lệnh kia so sánh workload.

Hoàn thành bài khi bạn có một manifest Application **đúng danh tính, đủ spec, không chứa trạng thái runtime**, đã được review và được áp dụng qua một cơ chế sở hữu rõ ràng. Khi đó Git lưu được quyết định triển khai thay vì chỉ giữ một ảnh chụp tạm thời của cluster.