# Hiểu quan hệ giữa revision, tham số ứng dụng và lần sync trước

Khi automated sync đã bật nhưng Application vẫn OutOfSync, câu hỏi cần trả lời không chỉ là “Git có commit mới chưa?”. Argo CD còn xét nguồn được theo dõi, cấu hình tạo manifest, kết quả đối chiếu và lần thực thi gần nhất để quyết định có bắt đầu operation khác hay không.

Bài học thuộc chương **Đồng bộ tự động** của module **DEVOPS_ARGO_CD**. Bạn sẽ phân biệt revision với đầu vào render và kết quả triển khai, đọc đúng ảnh hưởng của lần sync trước, đồng thời giải thích những tình huống cùng SHA nhưng có thể triển khai khác hoặc SHA mới nhưng chưa cần sync.

## 1. Tách bốn đối tượng trước khi suy luận

| Đối tượng | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Revision nguồn | Git commit SHA, chart version | Đã chọn phiên bản nguồn nào? |
| Cấu hình nguồn/tham số | Helm values/parameters, Kustomize images | Nguồn được render như thế nào? |
| Desired manifest | Deployment, Service, ConfigMap sau render | Kubernetes được yêu cầu giữ trạng thái gì? |
| Operation và kết quả | Succeeded, Failed, resource results | Lần thực thi tương ứng đã diễn ra ra sao? |

Revision là một phần của bằng chứng triển khai. Nó chưa tự mô tả đầy đủ values, overrides hoặc những nguồn khác tham gia cùng lần render.

Ví dụ chart tại cùng Git SHA có thể sinh ConfigMap khác nhau nếu Application truyền hai giá trị `message` khác nhau. Ngược lại, hai SHA khác nhau có thể sinh manifest giống hệt nếu thay đổi chỉ ở tài liệu hoặc một giá trị bị override.

### Trạng thái đối chiếu là một điều kiện riêng

Thay revision hoặc tham số không tự chứng minh có công việc triển khai mới. Nếu kết quả desired vẫn khớp live, Application có thể tiếp tục Synced mà không cần operation mới.

Đây là lý do cần đi từ đầu vào đến manifest rồi đến trạng thái, thay vì coi mỗi commit là một lần phát hành bắt buộc.

## 2. Phân biệt targetRevision với revision đã giải quyết

Trong Git source:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-config.git
  targetRevision: main
  path: environments/staging
```

`main` thể hiện ý định theo dõi. Sau khi Argo CD đọc nguồn, SHA cụ thể mới cho biết nội dung commit được dùng cho lần đối chiếu hoặc thực thi.

Những dạng theo dõi thường gặp gồm branch, tag và commit; Helm repository có cách chọn version chart tương ứng. Lựa chọn theo dõi ảnh hưởng cách nội dung nguồn thay đổi theo thời gian. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

| Quan sát | Điều chưa thể suy ra chỉ từ đó |
|---|---|
| Application vẫn ghi `main` | Chưa biết SHA hiện tại đã được đọc |
| UI báo một SHA mới | Chưa biết operation đã triển khai SHA đó chưa |
| Chart vẫn cùng version | Chưa biết values hoặc nguồn bổ sung có đổi không |
| Workload dùng cùng image tag | Chưa biết artifact dưới tag đó có bị thay đổi không |

Để kết luận một bản đã triển khai, đối chiếu revision của operation và nội dung live. Một dòng revision ở kết quả so sánh hiện tại có vai trò khác với revision trong sync result của operation trước.

## 3. “Tham số ứng dụng” rộng hơn một cờ CLI

Trong ngữ cảnh tạo desired, tham số có thể nằm trong Application spec:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-chart.git
  targetRevision: REPLACE_WITH_COMMIT_SHA
  path: charts/catalog
  helm:
    parameters:
      - name: message
        value: from-application
        forceString: true
```

Những đầu vào khác có thể gồm values files, `valuesObject`, cấu hình Kustomize, Jsonnet hoặc plugin theo công cụ được dùng. Để điều tra chính xác, đọc cấu hình nguồn thực tế, không chỉ một trường có tên parameters.

Argo CD cho phép overrides trên source và qua các thao tác cấu hình Application. Nếu override chỉ được lưu trên live ngoài Git, nội dung tạo desired sẽ là sự kết hợp giữa repository và override đó. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

### Cùng revision, khác kết quả render

```text
Revision A + message=first   → ConfigMap có message: first
Revision A + message=second  → ConfigMap có message: second
```

Trong ví dụ, thay đổi nằm ở Application source configuration dù repository workload giữ cùng commit. Nếu kết quả mới khác live và các điều kiện khác cho phép, có cơ sở để xem xét một lần triển khai mới.

### Thứ tự ưu tiên có thể làm thay đổi nguồn không có tác dụng

Với Helm, parameters có mức ưu tiên cao hơn những values thông thường liên quan. Một thay đổi trong `values.yaml` có thể bị giá trị Application che đi, nên cần đọc manifest cuối thay vì chỉ đọc file vừa sửa. [Helm values precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Trong quy trình GitOps, nên lưu cả cấu hình Application ở nguồn sở hữu rõ ràng để người khác tái dựng được những đầu vào đã dùng.

## 4. Mô hình quyết định auto-sync cần nhiều điều kiện

Có thể dùng mô hình khái niệm sau để đặt câu hỏi:

```text
Đầu vào I = revision hoặc bộ revision + cấu hình nguồn tạo desired

D = render(I)

Auto-sync chỉ được xem xét khi:
- policy và những điều kiện vận hành cho phép;
- đối chiếu cho thấy cần đồng bộ;
- lần thực thi gần nhất không làm controller bỏ qua đầu vào này;
- những kiểm tra như phạm vi prune/tập rỗng được đáp ứng.
```

Đây là mô hình học tập, không phải tên một khóa duy nhất được lưu cố định trong API hay mô tả mọi nhánh triển khai của mọi phiên bản.

Tài liệu automated sync mô tả việc tránh đồng bộ lặp cùng tổ hợp revision và tham số, có ngoại lệ/liên hệ với self-heal và retry. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

```mermaid
flowchart TD
    A[Revision và cấu hình nguồn hiện tại] --> B[Render và đối chiếu]
    B --> C{OutOfSync?}
    C -- Không --> D[Chưa cần operation mới]
    C -- Có --> E[Đọc policy và điều kiện vận hành]
    E --> F[Đối chiếu lần thực thi gần nhất]
    F --> G{Đã thử cùng đầu vào?}
    G -- Chưa --> H[Xem xét tạo operation]
    G -- Rồi --> I[Đọc kết quả lần trước và self-heal/retry]
    I --> J[Tiếp tục, chờ hoặc bỏ qua theo điều kiện]
```

Nếu chỉ kiểm tra SHA mà bỏ qua manifest hoặc phase của operation trước, bạn có thể chẩn đoán nhầm một quyết định chủ đích của controller thành sự cố đồng bộ.

## 5. Lần sync trước thành công và thất bại có ý nghĩa khác nhau

Giả định Application đang OutOfSync, chính sách bật và không bị điều kiện khác chặn:

| Đầu vào so với lần gần nhất | Kết quả lần trước | Hướng đọc |
|---|---|---|
| Khác revision hoặc cấu hình nguồn có liên quan | Bất kỳ, với dữ liệu trạng thái hợp lệ | Có đầu vào khác để xem xét triển khai |
| Cùng đầu vào | Thành công, self-heal tắt | Không mặc định sẽ có operation mới chỉ vì live lệch |
| Cùng đầu vào | Thành công, self-heal bật | Có cơ chế tự sửa drift theo điều kiện/thời gian tương ứng |
| Cùng đầu vào | Đã thất bại sau xử lý retry | Không mặc định controller khởi tạo mãi những operation mới |
| Đang có operation | Chưa kết thúc | Đọc operation hiện hành trước |
| Trạng thái operation/result thiếu dữ liệu | Chưa xác định | Điều tra message và trạng thái thực tế |

Đọc bảng theo ngữ cảnh, không biến nó thành lời hứa rằng chỉ cần đổi SHA là bỏ qua được mọi lỗi nguồn hoặc điều kiện vận hành.

### Cơ chế hiện hành nhìn vào nguồn và kết quả đã ghi nhận

Trong controller hiện hành, hàm kiểm tra đã thử đối chiếu revision và source/source list với thông tin trong operation sync result. Mã còn có nhánh tối ưu khi revision mới không được xem là có thay đổi trực tiếp liên quan tới Application. Đây là lý do cần đối chiếu phiên bản, cấu hình tối ưu và trạng thái thật khi phân tích sâu. [alreadyAttemptedSync](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Không nên tự xây một script kết luận quyết định auto-sync chỉ từ phép so sánh hai chuỗi SHA, rồi dùng nó thay message của controller.

## 6. Phân biệt tự đồng bộ đầu vào mới, self-heal và retry

Ba quá trình có thể xuất hiện gần nhau nhưng trả lời ba nhu cầu:

| Cơ chế | Tình huống điển hình |
|---|---|
| Auto-sync đầu vào mới | Desired thay đổi theo nguồn/cấu hình được theo dõi |
| Self-heal | Live lệch sau một lần triển khai thành công cùng đầu vào |
| Retry | Thử lại những bước thất bại theo chính sách operation |

Ví dụ:

```text
10:00  A + P1 triển khai thành công
10:05  Có người sửa live thành L2
10:06  Desired vẫn là A + P1
```

Nếu self-heal tắt, không nên chờ một operation tự sửa chỉ vì thấy OutOfSync trong tình huống này. Nếu có đầu vào mới tạo một lần sync khác, những resource được xử lý vẫn có thể được đưa lại về desired.

### selfHeal false không phải lời hứa giữ mọi live edit

```text
10:10  Nguồn thay đổi thành B + P1, tạo desired mới
10:11  Auto-sync B + P1 thực hiện theo phạm vi đã chọn
```

Thay đổi live trước đó có thể bị ghi lại trong lần triển khai mới. Điều này đặc biệt cần nhớ khi Application có nhiều nguồn: thay đổi ở một nguồn có thể tạo lần sync ảnh hưởng resource từ nguồn khác.

### Retry cần được đọc trong operation

Khi operation đang chờ lần thử tiếp theo, việc chưa có một operation hoàn toàn mới không tự là bất thường. Đọc retry count, message và thời điểm trước khi kết luận controller không thử lại.

Chính sách `retry.refresh` còn cho phép lấy revision mới trong quá trình retry theo hỗ trợ của Argo CD. Vì vậy, khi điều tra retry, ghi revision thực tế được dùng ở trạng thái hiện hành thay vì giả định mọi lần thử luôn ở revision ban đầu.

## 7. Cơ chế tránh lặp không phải lịch sử “đã từng deploy thì không bao giờ deploy lại”

Một cách suy luận sai là tìm thấy SHA A trong history rồi kết luận mọi lần quay về A đều bị chặn.

Ví dụ:

```text
Lượt 1: A + P1 → thành công
Lượt 2: B + P1 → thành công
Ý định mới: quay về nội dung A + P1
```

Lần gần nhất đang phản ánh B + P1. Một thay đổi có ý định đưa desired về nội dung cũ cần được đánh giá so với trạng thái hiện hành và lần gần nhất, không chỉ với việc A từng xuất hiện trước đây.

Tương tự, một Git revert thường tạo commit mới chứa thay đổi đảo ngược. “Nội dung giống trước” và “cùng commit SHA” không phải một thông tin.

### Manual sync có phạm vi điều khiển riêng

Người vận hành có thể gửi một yêu cầu sync thủ công phù hợp để xử lý một tình huống đã được điều tra. CLI có những lựa chọn revision, phạm vi, retry và sync strategy cần review theo thao tác cụ thể. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Không tạo commit vô nghĩa, thêm tham số ngẫu nhiên hoặc dùng force chỉ để làm thay đổi dấu hiệu nhận diện lần thử. Cần sửa nguyên nhân hoặc yêu cầu thao tác có chủ đích và có thể giải thích.

## 8. Khi nào revision mới chưa tạo một lần sync mới?

Những tình huống thường gặp:

| Thay đổi | Vì sao có thể chưa có operation mới? |
|---|---|
| Commit chỉ sửa tài liệu | Desired không đổi |
| Values sửa một field bị parameters override | Kết quả render không đổi |
| Commit ở branch khác | Application chưa theo dõi nội dung đó |
| Application ghim SHA cũ | Ý định nguồn chưa cập nhật |
| Argo CD chưa đọc revision mới | Quan sát/cache/thời điểm đọc nguồn cần kiểm tra |
| Render thất bại | Chưa có desired hợp lệ để đối chiếu |
| Đang có operation khác | Chưa thể xem như hệ thống rảnh |
| Chính sách hoặc window không cho phép | Điều kiện thực thi chưa đáp ứng |

Những ví dụ này cho thấy “có commit mới” là thông tin ở repository. Muốn hiểu hành vi triển khai, phải nối nó với revision Argo CD đang đọc và manifest Application thực sự tạo ra.

### Health suy giảm nhưng cấu hình vẫn khớp

Một Pod lỗi do dependency hoặc một dịch vụ ngoài cluster có vấn đề không nhất thiết tạo khác biệt desired/live. Trạng thái health cần được điều tra theo nguyên nhân; auto-sync không phải một bộ máy khởi động lại mọi workload khi thấy màu đỏ.

## 9. Với nhiều nguồn, ghi cả bộ revision và cấu hình tương ứng

Application nhiều nguồn cần được mô tả bằng các cặp nguồn/revision:

```text
Source chart:  chart version 3.2.1 + cấu hình Helm
Source values: Git SHA V1
Source extra:  Git SHA M1
```

Khi values đổi từ V1 sang V2, chart version có thể vẫn giữ nguyên nhưng desired đã khác. Nếu chỉ nhìn chart version, người vận hành có thể bỏ sót chính đầu vào làm triển khai thay đổi.

Argo CD hỗ trợ kết hợp nhiều nguồn trong một Application; cấu hình nguồn và revision cần được đọc theo đúng danh sách tương ứng. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Bảng ghi nhận minh họa:

| Lượt | Chart | Values | Manifest bổ sung | Điều thay đổi |
|---|---|---|---|---|
| 1 | 3.2.1 | V1 | M1 | Trạng thái đầu |
| 2 | 3.2.1 | V2 | M1 | Cấu hình môi trường |
| 3 | 3.2.2 | V2 | M1 | Nguồn chart |
| 4 | 3.2.2 | V2 | M2 | Resource bổ sung |

Mỗi dòng còn cần những parameters/overrides liên quan. Không sắp xếp lại bộ revision rồi làm mất quan hệ giữa giá trị và nguồn mà nó thuộc về.

## 10. Đọc bằng chứng ở đúng vị trí

Những vùng dữ liệu cần đối chiếu:

| Vị trí | Vai trò khi điều tra |
|---|---|
| `spec.source` hoặc `spec.sources` | Ý định và cấu hình nguồn hiện tại |
| `status.sync.revision` hoặc `status.sync.revisions` | Revision của kết quả đối chiếu hiện tại |
| `status.sync.status` | Desired/live đang khớp hay lệch |
| `status.conditions` | Lỗi/cảnh báo hiện hành |
| `status.operationState.phase/message` | Kết quả hoặc tiến trình operation được giữ lại |
| `status.operationState.syncResult` | Revision, nguồn và kết quả của lần thực thi |
| `status.history` | Những bản triển khai còn được giữ trong lịch sử |

Các lệnh đọc:

```bash
argocd app get catalog-staging --refresh --show-operation
argocd app get catalog-staging -o yaml
argocd app history catalog-staging
```

`app get` hỗ trợ thông tin operation và đầu ra cấu trúc; dùng chúng để đối chiếu thay vì chỉ parse một cột terminal. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Ví dụ PowerShell:

```powershell
$appState = argocd app get catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application' }
$appState.spec.source
$appState.status.sync
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message
$appState.status.operationState.syncResult
```

Với nhiều nguồn, đọc `sources/revisions` tương ứng. Field thiếu không tự là bằng chứng chưa từng deploy; xác định dữ liệu và thao tác đang được giữ lại.

History giúp truy bản triển khai nhưng không nên được coi là nhật ký đầy đủ của mọi lần thử thất bại hoặc mọi thao tác. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

## 11. Lab Helm: cùng SHA đổi tham số, rồi đổi revision

Lab sử dụng một ConfigMap, chart trong Git và Application độc lập. Namespace `gitops-input-lab` đã tồn tại. File Application được quản lý ngoài thư mục chart để có thể thay đầu vào Application mà vẫn giữ SHA workload cố định.

### 11.1. Tạo chart tại revision A

Cấu trúc:

```text
labs/revision-input/
  Chart.yaml
  values.yaml
  templates/configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: revision-input
version: 0.1.0
type: application
```

`values.yaml`:

```yaml
message: default-from-git
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: revision-input-demo
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  schema: lab-v1
```

Commit, push và ghi SHA A thật.

### 11.2. Triển khai A với tham số first

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: revision-input-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: REPLACE_WITH_SHA_A
    path: labs/revision-input
    helm:
      parameters:
        - name: message
          value: first
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-input-lab
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
```

Thay repository/SHA bằng nguồn thật, kiểm tra project/quyền/phiên bản rồi áp dụng theo quy trình lab. Quan sát auto-sync:

```bash
argocd app get revision-input-lab --refresh --show-operation
kubectl get configmap revision-input-demo -n gitops-input-lab -o yaml
```

Chỉ tiếp tục khi operation thành công, ConfigMap có `message: first`, và revision thực thi khớp A.

### 11.3. Giữ A, đổi tham số thành second

Sửa đúng nguồn sở hữu Application:

```diff
         - name: message
-          value: first
+          value: second
```

Giữ `targetRevision` là A. Áp dụng thay đổi theo mô hình lab rồi đọc operation, sync result và ConfigMap.

Kết quả cần giải thích: desired đã thay đổi dù source commit giữ nguyên. Ghi thời điểm operation mới, revision A và tham số second được dùng. Không gửi lệnh manual sync trong lượt quan sát auto-sync này.

### 11.4. Tạo drift ở cùng A và tham số second

Trong lab riêng, dùng lệnh chỉnh ConfigMap:

```bash
kubectl edit configmap revision-input-demo -n gitops-input-lab
```

Đổi riêng `data.message` thành `live-edit`, không sửa nguồn hoặc metadata tracking. Làm mới quan sát:

```bash
argocd app get revision-input-lab --refresh --show-operation
```

Desired vẫn A với tham số second. Khi lần trước đã thành công và self-heal đang tắt, ghi trạng thái OutOfSync cùng việc chưa có operation tự sửa mới theo tình huống này. Nếu có tác nhân khác can thiệp, xác định nó trước khi diễn giải kết quả.

### 11.5. Revision B có thay đổi manifest thật

Trong chart, đổi dòng `schema: lab-v1` thành `schema: lab-v2`, commit và ghi SHA B. Cập nhật Application sang B, giữ parameter second rồi áp dụng nguồn sở hữu Application.

Theo dõi auto-sync và dữ liệu live:

```bash
argocd app get revision-input-lab --refresh --show-operation
kubectl get configmap revision-input-demo -n gitops-input-lab -o yaml
```

Kết quả dự kiến cần kiểm chứng là `schema: lab-v2` và `message: second`. Live edit trước đó có thể bị đưa về desired trong lần đồng bộ B dù self-heal vẫn tắt.

### 11.6. Revision C nhưng kết quả render không đổi

Sau khi B đã thành công, sửa default trong `values.yaml` thành một giá trị khác, ví dụ:

```yaml
message: another-default
```

Commit thành C, cập nhật Application sang C nhưng giữ parameter `message: second`. Đọc manifest/diff rồi quan sát trạng thái.

Vì parameter vẫn quyết định giá trị cuối trong ví dụ, desired có thể giữ nguyên. Nếu Application vẫn Synced mà không có operation mới, giải thích bằng kết quả render thay vì cho rằng Argo CD bỏ sót C.

Đối chiếu revision của lần so sánh C với revision B trong operation gần nhất. Hai giá trị khác nhau có thể hợp lý khi nội dung không cần được áp dụng lại.

## 12. Bảng thực hành suy luận từ bằng chứng

| Dữ kiện | Kết luận cần tránh | Cách đọc phù hợp |
|---|---|---|
| Cùng SHA, valuesObject khác | “Không thể có deploy mới” | Render có thể khác do cấu hình nguồn |
| SHA mới, app vẫn Synced | “Auto-sync hỏng” | Kiểm tra desired có khác live không |
| Cùng đầu vào, lần trước lỗi | “Bật selfHeal là retry mãi” | Đọc retry và kết quả lỗi cụ thể |
| Live edit tồn tại khi selfHeal tắt | “Nó sẽ tồn tại qua mọi lần deploy” | Lần sync đầu vào mới có thể ghi lại |
| SHA từng nằm trong history | “Không thể quay về SHA đó” | Xét lần gần nhất, current desired và thao tác |
| Refresh nhiều lần không có operation | “Cache chắc chắn bị kẹt” | Kiểm tra điều kiện tránh lặp và message |
| Chart version không đổi | “Ứng dụng không có đầu vào mới” | Đọc values/source bổ sung |
| History có bản thành công | “Lần thử gần nhất cũng thành công” | Đọc operation state hiện hành |

Những kết luận này cần gắn với đúng Application, namespace, instance và thời điểm. Hai môi trường cùng tên chart hoặc cùng commit vẫn có thể có parameters và kết quả khác nhau.

## 13. Xử lý khi đầu vào hiện tại đã thất bại trước đó

Một quy trình điều tra hữu ích:

1. Đọc revision và nguồn hiện tại.
2. Đọc đầu vào cùng message của operation gần nhất.
3. Xác định operation đang retry, đã kết thúc lỗi hay chưa thực sự bắt đầu.
4. Tìm resource/hook và nguyên nhân thất bại cụ thể.
5. Sửa nguồn, quyền hoặc dependency theo nguyên nhân.
6. Chọn cơ chế thử lại phù hợp và theo dõi như một lần thực thi có trách nhiệm.

Nếu chỉ thay retry options hoặc bật/tắt policy, không mặc định chúng trở thành một phiên bản nguồn mới và ép controller phát lại cùng lỗi. Đối chiếu quy tắc của phiên bản đang chạy cùng operation message.

Không sửa trực tiếp status hoặc xóa dấu vết operation để làm controller trông như chưa từng thử. Trạng thái đó là bằng chứng phục vụ điều tra và bàn giao.

## 14. Hoàn tất phân tích bằng một chuỗi có thể giải thích

Một báo cáo tốt nối được bốn mốc: Application đang chọn nguồn nào, cấu hình nào tạo desired, desired khác live ra sao và lần thực thi trước ảnh hưởng quyết định hiện tại thế nào.

Khi giữ revision cùng parameters và kết quả operation trong cùng ngữ cảnh, bạn có thể giải thích cả việc có sync lẫn việc chưa sync. Điều đó giúp tự động hóa GitOps hoạt động có thể dự đoán và có thể truy vết, thay vì dựa vào giả định mỗi commit phải tạo một lượt triển khai mới.