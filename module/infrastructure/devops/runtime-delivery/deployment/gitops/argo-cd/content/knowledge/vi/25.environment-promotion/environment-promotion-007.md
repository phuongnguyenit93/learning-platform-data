# Quay lui lâu dài bằng Git revert và kiểm tra cấu hình hiệu lực

Quay lui lâu dài trong GitOps nghĩa là đưa trạng thái mong muốn đang được quản lý về cấu hình đã chọn, rồi chứng minh Argo CD thực sự render và áp dụng cấu hình đó. Một lần sửa live hoặc sync revision cũ có thể giúp xử lý tức thời, nhưng chưa tự thay nguồn mà các vòng đối soát sau sẽ tiếp tục sử dụng.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn desired state và Argo CD đối soát với Kubernetes. `git revert` tạo commit mới đảo tác động của thay đổi trước, giữ lịch sử có thể review. Tuy nhiên, revert đúng file chưa đủ nếu Application đang pin SHA khác, Helm có override ưu tiên cao hơn hoặc một controller khác tiếp tục ghi lại nguồn lỗi.

Bài học thiết kế quy trình kiểm tra từ Git đến Application hiệu lực, manifest render, operation và resource live. Lab chỉ dùng Helm chart tạo ConfigMap trong namespace riêng; marker mô phỏng cấu hình tốt/xấu, không phải phép thử phục hồi database hay chất lượng phục vụ của một ứng dụng production.

## 1. Phân biệt quay lui tức thời với sửa desired state lâu dài

| Hành động | Nó thay đổi gì? | Điều cần làm tiếp |
|---|---|---|
| Patch resource live | Trạng thái Kubernetes hiện tại | Đưa quyết định vào nguồn mong muốn hoặc giải thích ngoại lệ |
| Sync một revision cũ qua Argo CD | Một lần operation theo revision được yêu cầu | Kiểm tra desired revision, nguồn cha và quyền override |
| Rollback theo history Argo CD | Triển khai cấu hình lịch sử theo cơ chế rollback | Không tự sửa Git, phải xét auto-sync và nguồn sở hữu |
| Revert commit cấu hình trong Git | Tạo desired change mới có lịch sử review | Làm Application nhận đúng revision rồi kiểm chứng render/live |
| Sửa tiến trong Git | Một cấu hình mới xử lý nguyên nhân | Kiểm thử và review như thay đổi phát hành tương ứng |

Mục tiêu không phải ép mọi sự cố phải chờ một quy trình dài. Có thể cần hành động tức thời theo quyền được giao; nhưng trạng thái cuối phải nhất quán với nguồn đang quản lý để sự cố không quay lại ở lần reconcile tiếp theo.

Tài liệu Argo CD nêu rollback không thực hiện được khi Application bật automated sync. Cần đọc policy hiệu lực và điều chỉnh theo quy trình phù hợp, thay vì lặp lại lệnh rollback. Với App of Apps/ApplicationSet, sửa live child còn có thể bị nguồn cha ghi lại. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Một cấu hình dùng Helm qua Argo CD cũng không mặc nhiên là một Helm release được vận hành bằng `helm rollback`: Argo CD dùng Helm để render manifest và điều khiển sync. Phải xử lý đúng hệ thống đang sở hữu vòng đời triển khai.

## 2. Git revert tạo commit mới, không đưa lịch sử quay ngược

Giả sử lịch sử có dạng:

```text
A: cấu hình tốt
  └─ B: thay đổi gây sự cố
      └─ C: thay đổi độc lập cần giữ
          └─ R: revert tác động của B
```

R là commit mới. Nó có thể khôi phục field bị B đổi trong khi vẫn giữ những thay đổi của C. Vì vậy không nói toàn bộ repo “đã trở lại SHA A” khi HEAD thực tế là R hoặc merge commit chứa R.

`git revert` phù hợp lịch sử được chia sẻ vì ghi một thay đổi đảo ngược có thể review. Nó không tự chọn commit đúng và không tự kiểm tra tương thích ứng dụng. Tài liệu Git mô tả revert là ghi các commit mới đảo tác động của commit được chọn và yêu cầu trạng thái làm việc phù hợp. Xem [git-revert](https://git-scm.com/docs/git-revert).

Không dùng reset/force push như thao tác mặc định để rollback branch môi trường dùng chung. Mục đích ở đây là tạo một desired change mới, giữ bằng chứng commit gây lỗi, commit phục hồi và người quyết định.

Với merge commit, Git cần xác định mainline parent khi revert. Không mặc định parent 1 đúng cho mọi trường hợp; đọc graph, nội dung merge và ảnh hưởng tới các merge sau. Revert một merge còn có ý nghĩa đối với những thay đổi mà Git xem là đã bị loại khỏi lịch sử tích hợp. Đây là bước cần được đánh giá, không phải thêm `-m 1` chỉ để lệnh chạy.

## 3. Chọn đúng nơi cần revert

Một release có thể liên quan nhiều nguồn:

| Nguồn | Ví dụ | Revert nguồn khác có thể không giải quyết |
|---|---|---|
| Repo mã nguồn | Thay logic hoặc build recipe | Production vẫn trỏ image digest đã build trước đó |
| Repo cấu hình môi trường | Image digest, values, overlay production | Application còn pin SHA không chứa revert |
| Nguồn Application | `targetRevision`, Helm parameters, destination | File values bị override bởi spec Application |
| ApplicationSet/root app | Template hoặc giá trị sinh Application | Child bị ghi lại về cấu hình lỗi |
| Chart/dependency bên ngoài | Chart version, remote base, image | Nội dung bên ngoài vẫn thay đổi ngoài commit đã revert |
| Secret/config provider | Credential hoặc dữ liệu cấu hình runtime | Git chỉ giữ reference, không giữ phiên bản dữ liệu thật |

Trước khi viết PR revert, xác định field gây tác động và luồng nào quyết định field đó. Nếu PR phát hành chỉ đổi image digest trong repo môi trường, quay lui lâu dài thường là sửa lại desired digest tại repo đó; revert mã nguồn ứng dụng chưa chắc thay digest production đang dùng.

Nếu Application pin `targetRevision: BAD_SHA`, revert branch `main` tạo commit mới nhưng Application vẫn dùng BAD_SHA. Cần cập nhật nguồn quản lý Application sang revision phục hồi đã review. Nếu theo branch, cần kiểm tra branch thực, các commit mới và revision Argo CD đã resolve.

Với nhiều source, ghi lại revision của từng source có liên quan. Một repo values đã revert không tự quay lại chart version hoặc một nguồn overlay khác. Danh sách source/revision là một phần của cấu hình hiệu lực cần được kiểm chứng.

## 4. Cấu hình hiệu lực là kết quả của toàn bộ chuỗi đầu vào

```mermaid
flowchart LR
    G[Repo và revision thực] --> A[Application source và override hiệu lực]
    A --> T[Helm Kustomize hoặc plugin render]
    T --> M[Manifest mong muốn cuối cùng]
    M --> O[Sync operation]
    O --> L[Resource live và workload đang chạy]
```

Cấu hình hiệu lực không chỉ là một file được mở trong IDE. Nó gồm source/path/revision, các lớp values/patch/parameter, công cụ render và resource cuối cùng mà Argo CD quyết định áp dụng.

| Lớp kiểm tra | Câu hỏi |
|---|---|
| Git | Commit phục hồi có trên đúng nguồn môi trường chưa? |
| Application | Live spec thực dùng source/revision/override nào? |
| Nguồn cha | Root/ApplicationSet có đang giữ một desired spec khác không? |
| Render | Field cần quay lui trong manifest cuối có đúng giá trị không? |
| Operation | Lần sync nào đã áp dụng revision/config nào, thành công hay chỉ một phần? |
| Live | Resource và workload thật có đạt trạng thái cần khôi phục không? |

Một lệnh render local chỉ có giá trị đối chiếu nếu dùng cùng input và công cụ phù hợp với repo-server. Chạy Helm với một values file nhưng bỏ qua valuesObject/parameters của Application có thể cho kết quả đúng local và sai khi Argo CD render.

Không ghi toàn bộ Secret hoặc manifest chứa dữ liệu nhạy cảm vào ticket chỉ để chứng minh đã kiểm tra. Chọn field không nhạy cảm, hash hoặc bằng chứng kiểm chứng phù hợp với loại dữ liệu.

## 5. Kiểm tra thứ tự ưu tiên của Helm và override

Theo tài liệu Argo CD, thứ tự từ thấp đến cao là:

```text
chart values.yaml
  < valueFiles theo thứ tự, file sau ghi đè file trước
  < values
  < valuesObject
  < parameters
```

Ví dụ chart mặc định và `values-prod.yaml` đều có `releaseMarker: good-v1`, nhưng Application có:

```yaml
spec:
  source:
    helm:
      valuesObject:
        releaseMarker: bad-override
```

Manifest cuối vẫn nhận `bad-override`. Revert `values-prod.yaml` sang giá trị tốt không thắng valuesObject. Nếu còn `parameters` cho cùng key, parameters lại có thể là nơi quyết định cuối. Xem [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Tìm cả `valueFiles`, inline `values`, `valuesObject`, `parameters` và override do CLI/công cụ khác cập nhật trong Application live. Không coi bảng parameters trên UI là một bản đầy đủ của mọi đầu vào render trong mọi phiên bản.

Argo CD còn hỗ trợ `.argocd-source.yaml` và file override theo Application trong repo. Những file đó có thể thay các field source dùng khi render; công cụ image updater hoặc luồng write-back có thể cập nhật chúng. Cần kiểm tra nếu môi trường đang dùng, thay vì kết luận không có override vì một values file đã đúng. Xem [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

Nếu nguồn override được người vận hành tạm thay trong sự cố, phải quyết định đưa nó vào Git, bỏ nó ở nguồn sở hữu hoặc giữ ngoại lệ có thời hạn. Revert một file thấp hơn rồi để override lỗi tồn tại sẽ tạo trạng thái “Git đúng nhưng hệ thống vẫn sai”.

## 6. Kustomize, multiple sources và phụ thuộc ngoài Git

Với Kustomize, kiểm tra base, overlay, patches, images, replicas, components và các field `spec.source.kustomize` của Application. Revert một base chưa chắc thắng patch ở overlay production. Đổi image trong source app hoặc override có thể tiếp tục render image không mong muốn. Xem [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Với multiple sources, mỗi source được render rồi kết hợp. Nếu nhiều source tạo cùng group/kind/name/namespace, nguồn xuất hiện sau có thể thắng và Argo CD phát cảnh báo RepeatedResourceWarning. Cần kiểm tra manifest kết hợp, không chỉ output của source vừa revert. Xem [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Commit Git không tự làm mọi phụ thuộc bên ngoài bất biến. Một tag image bị ghi lại, chart dependency chưa khóa hoặc remote base theo branch thay đổi có thể khiến cùng commit render ra nội dung khác về sau. Với kế hoạch quay lui, giữ định danh artifact/dependency đủ ổn định và biết công cụ render được dùng.

Secret provider cũng có thể trả dữ liệu mới cho cùng một reference. Nếu sự cố do secret/config runtime, cần xử lý phiên bản dữ liệu và cơ chế cấp lại theo provider, không chỉ revert một dòng reference trong Git rồi xem như đã khôi phục giá trị cũ.

## 7. Chuẩn bị thay đổi revert có thể review

Trước thao tác, ghi lại Application, Argo CD instance, destination, revision đang gây lỗi, resource bị ảnh hưởng và baseline dự định. Kiểm tra operation đang chạy, sync window và quyền cần thiết. Nếu automation có thể tiếp tục promotion lại bản lỗi, kiểm soát nguồn đó theo phạm vi được giao.

Ví dụ luồng Git trong một checkout sạch; thay `BAD_CONFIG_SHA` bằng commit cấu hình đã xác định:

```bash
git status --short
git fetch origin
git switch -c rollback/checkout-release origin/main
git show --stat BAD_CONFIG_SHA
git revert --no-edit BAD_CONFIG_SHA
git show --stat --oneline HEAD
git diff HEAD~1 HEAD -- chart/values-prod.yaml
git push -u origin rollback/checkout-release
```

Không tiếp tục revert trên một working tree chứa thay đổi chưa rõ nguồn. Dùng checkout/branch phù hợp thay vì xóa hoặc ghi đè công việc khác. Nếu có conflict, đọc và giải quyết theo desired state cần đạt; sau đó `git add` các file đã xử lý và `git revert --continue`. Nếu quyết định bỏ quá trình revert, dùng `git revert --abort` cho operation đó.

Với nhiều commit, xác định phụ thuộc và kết quả cần đạt trước khi chọn thứ tự revert. Không dùng một range rộng chỉ vì muốn “về bản hôm qua”; có thể đảo cả thay đổi độc lập cần giữ hoặc tạo xung đột về cấu hình/dữ liệu.

PR revert cần nêu nguyên nhân, field/artifact cần khôi phục, thay đổi khác được giữ, bằng chứng render, kế hoạch dữ liệu và cách xác nhận sau sync. Merge theo đường bảo vệ của môi trường; sau merge, ghi lại commit thực trên branch, có thể khác SHA của commit revert trên branch làm việc.

## 8. Lab: Helm chart chỉ tạo một ConfigMap

Dùng repo lab riêng và namespace `rollback-lab` trên cluster dùng thử. Context `management` trong ví dụ trỏ tới cluster có Argo CD và cũng là cluster đích local. Chuẩn bị repo credential và quyền đọc/ghi ConfigMap theo phạm vi lab.

Cấu trúc repo:

```text
rollback-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   ├── values-prod.yaml
│   └── templates/configmap.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: rollback-probe
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
releaseMarker: chart-default
```

`chart/values-prod.yaml` ở baseline tốt A:

```yaml
releaseMarker: good-v1
```

`chart/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-rollback-settings
data:
  releaseMarker: {{ .Values.releaseMarker | quote }}
```

Project `argocd/project.yaml`, sau khi thay repo URL:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rollback-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/commerce/rollback-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rollback-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Application `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-rollback-lab
  namespace: argocd
spec:
  project: rollback-lab
  source:
    repoURL: https://git.example.com/commerce/rollback-lab.git
    targetRevision: main
    path: chart
    helm:
      valueFiles:
        - values-prod.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: rollback-lab
```

Application theo branch `main` để nhìn rõ commit revert mới được nhận. Baseline không có parameters, valuesObject, `.argocd-source` hoặc nguồn cha khác; sync thủ công. Hai file quản lý trong `argocd/` được người vận hành apply có chủ đích, không thuộc một root/ApplicationSet đang ghi lại spec.

Commit các file baseline và bảo đảm `main` chứa cấu hình tốt. Tạo namespace nếu chưa có, rồi apply project/Application:

```bash
kubectl --context management create namespace rollback-lab
kubectl --context management apply -f argocd/project.yaml
kubectl --context management apply -f argocd/application.yaml
argocd app get checkout-rollback-lab --refresh
argocd app diff checkout-rollback-lab
argocd app sync checkout-rollback-lab
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Kỳ vọng `good-v1`. Nếu namespace đã có, xác nhận dành cho lab rồi bỏ qua bước tạo. Ghi lại resolved revision của Application và UID ConfigMap; không đưa resource dữ liệu thật vào phép thử.

## 9. Lab: phát hành cấu hình xấu có chủ đích

Tạo thay đổi B chỉ sửa `chart/values-prod.yaml`:

```yaml
releaseMarker: bad-v2
```

Commit/merge theo luồng repo lab và ghi SHA B. Marker này chỉ mô phỏng một giá trị không mong muốn, không làm hỏng một dịch vụ thật. Khi Application nhận revision mới, kiểm tra desired manifest và diff:

```bash
argocd app get checkout-rollback-lab --refresh
argocd app manifests checkout-rollback-lab --source git
argocd app diff checkout-rollback-lab
argocd app sync checkout-rollback-lab
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Kỳ vọng live có `bad-v2`. Argo CD có thể Synced dù marker bị người vận hành coi là xấu, vì live đúng với desired state hiện tại. Đây là lý do không dùng một trạng thái Synced làm đánh giá cấu hình có đáp ứng mục tiêu vận hành hay không.

Ghi lại commit B, resolved revision, field sai và baseline `good-v1`. Không chọn một commit ngẫu nhiên trong history chỉ vì nó có thời điểm gần trước lỗi; cần xác định commit nào thật sự thay field đang xét.

## 10. Lab: revert B, merge rồi kiểm tra render trước sync

Từ checkout sạch của repo lab, tạo branch revert từ branch môi trường mới nhất. Áp dụng luồng phần 7 với SHA B thật, tạo PR và merge commit phục hồi. Nếu repo lab không có PR platform, vẫn giữ một commit revert mới và kiểm tra diff trước khi đưa vào branch Application theo dõi.

Kiểm tra file và render local bằng đúng values file:

```bash
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml
```

Output mong đợi của ConfigMap có `releaseMarker: good-v1`. Đây mới là kiểm tra input local; tiếp tục kiểm tra output do Argo CD render từ revision thực tế:

```bash
argocd app get checkout-rollback-lab --refresh
argocd app manifests checkout-rollback-lab --source git
argocd app diff checkout-rollback-lab
```

Nếu Argo CD vẫn render `bad-v2`, chưa vội sync. Kiểm tra branch/revision đã resolve, nguồn Git có chứa revert và mọi override. Nếu có căn cứ cache manifest chưa được làm mới, có thể dùng:

```bash
argocd app get checkout-rollback-lab --hard-refresh
```

Hard refresh làm mới dữ liệu/cache target manifest; nó không thay branch, SHA pin hoặc xóa override. Không lặp hard refresh để thay cho việc đọc cấu hình hiệu lực. Xem [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/) và [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Khi desired manifest đúng, sync và đọc live:

```bash
argocd app sync checkout-rollback-lab
argocd app wait checkout-rollback-lab --sync --timeout 120
kubectl --context management -n rollback-lab get configmap checkout-rollback-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Kỳ vọng `good-v1`. Resolved revision phải là commit phục hồi/merge mới chứa revert, không nhất thiết SHA A. UID ConfigMap nên giữ nguyên trong phép cập nhật cùng tên/namespace này; nếu khác, tìm xem resource đã bị xóa/tạo lại bởi thao tác nào.

## 11. Lab: file đã revert nhưng valuesObject vẫn thắng

Sau baseline quay lui thành công, tạo một tình huống thứ hai trong nguồn Application lab. Thêm override có chủ đích rồi commit/apply file Application theo ownership của lab:

```yaml
spec:
  source:
    helm:
      valueFiles:
        - values-prod.yaml
      valuesObject:
        releaseMarker: bad-override
```

Đây là fragment hợp nhất vào Application đầy đủ, không phải manifest độc lập. Sau khi đọc diff và sync, live sẽ có `bad-override` dù `values-prod.yaml` vẫn là `good-v1`.

Để diễn tập một lần revert file không có hiệu quả, tạo commit D riêng chỉ đổi values file sang `temporary-file-value`, rồi revert D để file trở lại `good-v1`. Trong suốt hai thay đổi file này, valuesObject vẫn quyết định field cuối là `bad-override`.

So sánh hai lệnh local cho đúng key scalar của lab:

```bash
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml
helm template checkout-rollback-lab ./chart -f ./chart/values-prod.yaml \
  --set-string releaseMarker=bad-override
```

Lệnh đầu ra `good-v1`, lệnh sau minh họa kết quả của một override cao hơn cho key đó. Với cấu trúc values phức tạp, phải tái hiện đúng toàn bộ valuesObject/parameters và quy tắc merge, không dùng ví dụ một scalar làm phép chuyển đổi tổng quát.

Đọc Application live và manifest Argo CD:

```bash
kubectl --context management -n argocd get application checkout-rollback-lab -o yaml
argocd app manifests checkout-rollback-lab --source git
```

Kỳ vọng thấy valuesObject ở spec và `bad-override` trong manifest cuối. Nếu chỉ đọc file Git đã revert rồi kết luận quay lui thành công, phép thử này sẽ phát hiện thiếu sót đó.

Để sửa lâu dài, bỏ hoặc thay override tại **nguồn sở hữu Application** theo quyết định desired state. Trong lab độc lập, cập nhật `argocd/application.yaml` trong Git và apply lại chính file đầy đủ. Nếu môi trường thật dùng root/ApplicationSet, sửa nguồn cha/template tương ứng, không chỉ patch child.

Sau khi nguồn được triển khai, xác nhận live spec không còn override lỗi, render nhận `good-v1`, rồi sync và kiểm tra ConfigMap. Revert file values, sửa nguồn override và triển khai nguồn Application là những bước khác nhau; không coi commit đã merge là bằng chứng mọi lớp đã nhận thay đổi.

## 12. Kiểm tra revision, operation và resource live

Có thể đọc một số field của Application single-source lab:

```bash
kubectl --context management -n argocd get application checkout-rollback-lab \
  -o jsonpath='{.spec.source.targetRevision}{"\n"}{.status.sync.revision}{"\n"}{.status.operationState.syncResult.revision}{"\n"}{.status.operationState.phase}'
```

Ý nghĩa cần tách:

| Field/bằng chứng | Nó cho biết gì? |
|---|---|
| `spec.source.targetRevision` | Ref/SHA desired được khai báo; `main` chưa phải SHA đã resolve |
| `status.sync.revision` | Revision mà kết quả đối soát hiện tại gắn tới trong trường hợp phù hợp |
| `status.operationState.syncResult.revision` | Revision của operation được ghi nhận gần nhất |
| Operation phase/message/time | Operation thành công, thất bại hay đang chạy và tại thời điểm nào |
| Desired manifest cuối | Field được render ra với toàn bộ input hiệu lực |
| Resource live | Giá trị API đích thực đang lưu sau operation |

Một operation Succeeded cũ không chứng minh commit revert mới đã được triển khai. Đọc thời điểm và revision đi kèm. Nếu có multiple sources, dùng các trường revisions/source tương ứng và đối chiếu từng source; không ép cả release về một SHA single-source không tồn tại.

Với ConfigMap lab, đọc trực tiếp marker live là phép xác nhận cấu hình. Với Deployment thật, kiểm tra thêm Pod template, rollout status, replica cập nhật/khả dụng, generation đã được controller quan sát và Pod đang chạy. Spec image đã đổi không có nghĩa mọi Pod đã chuyển sang image đó.

Nếu dùng digest, đối chiếu desired image và image/imageID của container theo cách biểu diễn của runtime/registry, đặc biệt với manifest đa kiến trúc. Không so sánh hai chuỗi có định dạng khác nhau rồi tự kết luận sai artifact.

Ứng dụng có thể đọc ConfigMap qua volume, biến môi trường hoặc cơ chế riêng. Cập nhật ConfigMap không bảo đảm tiến trình hiện tại tự nạp lại giá trị theo mọi cách sử dụng. Runbook dịch vụ phải chỉ rõ cách cấu hình được tiêu thụ và khi nào cần rollout/reload.

## 13. Kiểm tra vòng đối soát tiếp theo và nguồn tự cập nhật

Sau khi marker/config tốt đã xuống live, kiểm tra tính bền vững của nguồn. Nếu image updater hoặc bot promotion vẫn giữ rule chọn bản lỗi, nó có thể tạo commit/override mới và làm trạng thái quay lại.

| Nguồn có thể thay đổi tiếp | Điều cần xác nhận |
|---|---|
| Root Application | Child revision/override trong source cha đã đúng |
| ApplicationSet | Template/generator không sinh lại spec lỗi |
| Image updater/write-back | Rule/đầu vào không lập tức chọn lại artifact bị loại |
| CI promotion bot | Candidate lỗi không tiếp tục được promote |
| Secret/config controller | Phiên bản dữ liệu runtime phù hợp quyết định khôi phục |
| Người/operator sửa live | Ngoại lệ đã được đưa về nguồn hoặc có thời hạn rõ |

Không nhất thiết phải tắt mọi automation toàn hệ thống. Xác định đúng nguồn đang điều khiển field và phối hợp tạm giữ/sửa rule theo phạm vi được giao. Sau sự cố, khôi phục automation đã được hiệu chỉnh và ghi rõ owner.

Quan sát thêm một vòng reconcile hoặc một thay đổi/refresh có kiểm soát đủ để chứng minh desired state mới tiếp tục được giữ. Thời gian và cách xác nhận phụ thuộc poll/webhook/cấu hình của bản cài; ngủ một khoảng cố định rồi không thấy thay đổi chưa phải bằng chứng đầy đủ nếu nguồn cha chưa hoạt động.

Với Application auto-sync, kiểm tra policy thật và nguồn đang sở hữu policy đó. Chỉ patch child tắt auto-sync trong khi ApplicationSet ghi lại giá trị cũ sẽ không tạo một khoảng kiểm soát đáng tin cậy.

Kết thúc ngoại lệ live bằng một quyết định rõ: giữ trong Git, xóa override tạm, hay ghi một ngoại lệ có người chịu trách nhiệm và mốc xử lý. Không để một lần khôi phục thành công nhờ tham số ngoài Git trở thành cấu hình sản xuất không ai biết.

## 14. Giới hạn của revert đối với dữ liệu và vòng đời resource

Git revert đảo một thay đổi cấu hình, không đảo mọi hành động đã xảy ra khi cấu hình đó chạy. Migration database, tác vụ gửi dữ liệu ra ngoài, xóa storage hoặc thay đổi tài nguyên cloud có thể cần quy trình riêng.

Các câu hỏi trước quay lui production:

- Phiên bản ứng dụng cũ có đọc được schema/dữ liệu hiện tại không?
- Resource nào đã bị prune hoặc cascade delete; có backup và credential để phục hồi không?
- Revert có tái tạo resource cùng tên nhưng UID mới, ảnh hưởng reference hoặc dữ liệu không?
- Secret/certificate cũ còn hợp lệ và còn nên dùng không?
- Phụ thuộc bên ngoài có chấp nhận cấu hình cũ không?
- Có nên sửa tiến thay vì quay lui toàn bộ thay đổi không?

Nếu B xóa một resource, revert có thể đưa manifest về lại và tạo object mới; điều đó không chứng minh dữ liệu trong object hoặc storage cũ được phục hồi. Nếu B tạo migration Job, revert file Job không làm database tự chạy migration ngược.

Revert cũng có thể đưa lại resource cấp quyền hoặc cấu hình bảo mật đã bị thu hồi có chủ đích. Review diff phục hồi theo trạng thái hiện tại, không xem “đã từng chạy tốt” là lý do đủ cho mọi field quay về quá khứ.

Nếu cần xử lý khẩn cấp, ghi rõ thao tác tạm thời, nguồn desired state cuối cùng và tiêu chí kiểm chứng. Có thể cần một commit sửa tiến kết hợp giữ những thay đổi dữ liệu đã thực hiện, thay vì máy móc revert cả commit phát hành.

## 15. Chẩn đoán và tiêu chí hoàn tất quay lui lâu dài

| Triệu chứng | Kiểm tra ưu tiên | Điều không nên kết luận vội |
|---|---|---|
| Revert đã merge nhưng desired chưa đổi | Branch/SHA pin, nguồn Application, refresh/reconcile | Argo CD chắc chắn bị cache lỗi |
| Values file đúng nhưng render sai | valueFiles sau, valuesObject, parameters, source override | Revert Git không có tác dụng nói chung |
| Local render đúng, Argo CD render khác | Input, Application live, công cụ render và dependency | Hai bên đang render cùng cấu hình |
| Render đúng nhưng live sai | Operation, quyền, window, partial apply và tác nhân ghi khác | Chỉ cần nhìn Git là đã khôi phục |
| Resource đúng nhưng dịch vụ vẫn lỗi | Rollout/reload, dữ liệu và phụ thuộc runtime | Synced/Healthy đồng nghĩa nghiệp vụ đã tốt |
| Giá trị tốt bị đổi lại | Nguồn cha, bot/write-back, automation và override | Lặp patch live sẽ tạo trạng thái bền vững |
| Application Terminating hoặc resource mất | Prune/finalizer/vòng đời nguồn cha | Revert có thể tự phục hồi mọi dữ liệu |

Một hồ sơ kết quả nên nối được: commit gây lỗi, commit revert/merge, source revision hiệu lực, output render đã kiểm tra, operation áp dụng, giá trị resource live và kết quả quan sát dịch vụ. Chỉ lưu những bằng chứng không nhạy cảm hoặc đặt dữ liệu nhạy cảm trong nơi được bảo vệ.

Lab hoàn tất khi `good-v1` được khôi phục bằng commit revert mới, đúng revision đã được Argo CD dùng, tình huống valuesObject che file revert được giải thích và sửa ở đúng nguồn, ConfigMap live đúng, và vòng đối soát tiếp theo không đưa marker lỗi trở lại.

Trong môi trường thật, bổ sung điều kiện dữ liệu, health và tín hiệu phục vụ của dịch vụ. Quay lui lâu dài đạt được khi Git cùng mọi lớp cấu hình hiệu lực đều mô tả trạng thái đã chọn và hệ thống tiếp tục đối soát về trạng thái đó, thay vì chỉ có một lần thao tác live trông như đã trở lại bản cũ.