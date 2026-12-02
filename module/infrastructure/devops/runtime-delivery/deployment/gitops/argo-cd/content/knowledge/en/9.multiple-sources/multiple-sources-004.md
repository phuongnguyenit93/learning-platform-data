# Sử dụng ref và đường dẫn $values đúng phạm vi

Trong một Application nhiều nguồn, `ref` đặt tên tham chiếu cho một nguồn để nguồn Helm có thể đọc values từ Git. Quy tắc quan trọng nhất là phần đường dẫn sau `$values/` được tính từ **gốc Git repository được tham chiếu**, tại revision của chính nguồn đó. Nó không được tính từ thư mục chứa Application hay từ `path` của nguồn values.

Bài học thuộc chương **Nhiều nguồn** của module **DEVOPS_ARGO_CD**, tập trung vào việc truy một đường dẫn values về đúng repository, revision và file. Bạn sẽ cấu hình một ví dụ đầy đủ, phân biệt nguồn chỉ cung cấp values với nguồn còn tạo tài nguyên và chẩn đoán các lỗi phạm vi thường gặp.

## 1. ref là tên tham chiếu nguồn

Ví dụ một entry Git trong `spec.sources`:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
```

Entry này tạo quan hệ:

```text
$values
    → repository environment-values
    → revision refs/tags/config-2026.11.0
    → gốc cây mã nguồn tại revision đó
```

Tên `values` do người khai báo lựa chọn. Nó không phải tên bắt buộc của một repository hay một thư mục. Nếu khai báo `ref: configs`, tiền tố tương ứng là `$configs`.

| Thành phần | Trách nhiệm |
|---|---|
| `repoURL` | Chọn repository |
| `targetRevision` | Chọn branch, tag hoặc commit của nguồn Git |
| `ref` | Đặt tên tham chiếu nguồn trong Application |
| `$values/...` | Dùng nguồn có `ref: values` và chọn file từ gốc của nguồn đó |
| `path` | Chọn thư mục để tạo manifest khi nguồn đó còn tham gia tạo tài nguyên |

`ref` không chọn Git branch. Một `ref: values` không có nghĩa Argo CD tìm branch tên `values`; Git revision vẫn do `targetRevision` quyết định. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Xác định đúng ba gốc đường dẫn

Trong một hệ thống có thể đồng thời có:

1. Gốc repository lưu manifest `Application`.
2. Thư mục chart hoặc nguồn Helm đang render.
3. Gốc Git repository được entry `ref` tham chiếu.

Ba vị trí này có thể hoàn toàn khác nhau. `$values` ở đây chỉ tới vị trí thứ ba.

Giả sử repository values có cây mã nguồn:

```text
environment-values/
├── common/
│   └── payments.yaml
├── environments/
│   ├── staging/
│   │   └── payments.yaml
│   └── production/
│       └── payments.yaml
└── kubernetes/
    └── staging/
        └── extra-config.yaml
```

Các ánh xạ đúng:

| Đường dẫn trong `helm.valueFiles` | File trong repository values |
|---|---|
| `$values/common/payments.yaml` | `common/payments.yaml` |
| `$values/environments/staging/payments.yaml` | `environments/staging/payments.yaml` |
| `$values/environments/production/payments.yaml` | `environments/production/payments.yaml` |

Đường dẫn chỉ có `$values/payments.yaml` sẽ tìm `payments.yaml` ở root. Nó không tự suy ra staging từ tên Application hay namespace đích. [Helm values từ repository Git ngoài](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

```mermaid
flowchart LR
    A[helm.valueFiles] --> B[Tiền tố $values]
    B --> C[Entry ref: values]
    C --> D[repoURL và targetRevision]
    D --> E[Gốc repository tại revision đó]
    E --> F[environments/staging/payments.yaml]
    F --> G[Dữ liệu cho Helm render]
```

## 3. Ví dụ Application đầy đủ

Giả sử chart `payments-api` được phát hành trong Helm repository. Đội ứng dụng giữ values trong Git theo cấu trúc ở phần trước.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/common/payments.yaml
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

URL, chart và phiên bản là dữ liệu minh họa. Khi thực hành, dùng nguồn thật, phiên bản Argo CD cùng CRD hỗ trợ nhiều nguồn, credential hợp lệ và project cho phép các repository liên quan.

Nội dung `common/payments.yaml`:

```yaml
replicaCount: 2
image:
  repository: registry.example.com/team/payments-api
```

Nội dung `environments/staging/payments.yaml`:

```yaml
replicaCount: 3
image:
  tag: "2026.11.0"
```

Giả sử chart hỗ trợ các key này và không có override ưu tiên cao hơn, `replicaCount` cuối cùng là `3`. Cấu hình image có repository từ file common và tag từ file staging.

Hai loại revision không được nhầm lẫn:

- `"1.4.2"` là phiên bản chart của nguồn Helm repository.
- `refs/tags/config-2026.11.0` là Git revision của repository values.

File values phải tồn tại tại Git revision đã khai báo, không chỉ tồn tại ở branch mặc định của repository.

## 4. path không thay đổi gốc của $values

Đây là lỗi hiểu phạm vi phổ biến nhất. Xét nguồn Git:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
  path: kubernetes/staging
```

Khi có `path`, Argo CD còn thử tạo manifest từ thư mục `kubernetes/staging`. Tuy nhiên, `$values` vẫn chỉ gốc repository, không chuyển thành `kubernetes/staging`.

| Cấu hình nguồn `ref: values` | `$values/environments/staging/payments.yaml` trỏ tới đâu? |
|---|---|
| Không có `path` | Root + `environments/staging/payments.yaml` |
| `path: kubernetes/staging` | Vẫn root + `environments/staging/payments.yaml` |
| `path: environments/staging` | Vẫn root + `environments/staging/payments.yaml` |

Trường hợp cuối có thể tạo thêm vấn đề: nếu thư mục chỉ chứa values YAML, Argo CD lại đang được yêu cầu coi thư mục đó là nguồn manifest. Một values file như `replicaCount: 3` không phải tài nguyên Kubernetes chỉ vì nó có đuôi `.yaml`.

Tài liệu Argo CD quy định rõ: nguồn có `ref` nhưng không có `path` chỉ cung cấp values; thêm `path` làm nguồn tham gia tạo tài nguyên, còn đường dẫn `$values` vẫn tính từ root. [Quy tắc ref và path](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

### Chọn vai trò nguồn một cách chủ đích

Nguồn chỉ cung cấp file:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
```

Nguồn vừa cung cấp file vừa tạo tài nguyên bổ sung:

```yaml
- repoURL: https://git.example.com/team/environment-values.git
  targetRevision: refs/tags/config-2026.11.0
  ref: values
  path: kubernetes/staging
```

Trong phương án thứ hai, thư mục `kubernetes/staging` phải là nguồn manifest hợp lệ và tài nguyên tạo ra phải thuộc phạm vi vận hành của Application. Không thêm `path` chỉ để rút ngắn đường dẫn values.

## 5. Tiền tố phải khớp đúng ref và đứng ở đầu đường dẫn

Các cách viết sau có ý nghĩa khác nhau:

```yaml
# Đúng khi nguồn Git khai báo ref: values
valueFiles:
  - $values/environments/staging/payments.yaml
```

```yaml
# Đúng nếu đổi tên alias thành configs ở entry nguồn Git
valueFiles:
  - $configs/environments/staging/payments.yaml
```

```yaml
# Sai phạm vi: alias không nằm ở đầu
valueFiles:
  - environments/$values/staging/payments.yaml
```

```yaml
# Không diễn đạt alias của ví dụ
valueFiles:
  - ${values}/environments/staging/payments.yaml
```

Cú pháp tham chiếu nguồn là `$` cộng tên `ref` ở đầu đường dẫn. Không xem nó như một biểu thức template tổng quát có thể chèn giữa đường dẫn. [Phạm vi biến tham chiếu values](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Nếu bỏ tiền tố:

```yaml
valueFiles:
  - environments/staging/payments.yaml
```

Argo CD không tự tìm file đó trong repository values riêng. Đường dẫn trở về ngữ cảnh nguồn Helm đang sử dụng; có thể lỗi không tìm thấy hoặc đọc một file khác nếu chart có file trùng đường dẫn. Vì vậy, “không báo lỗi” chưa đủ chứng minh file đúng đã được dùng.

Nên dùng `/` cho đường dẫn trong khai báo repository và giữ đúng chữ hoa/chữ thường của tên file. Repository được xử lý trong môi trường repo-server; cách hệ thống file trên laptop đối xử với tên khác case không bảo đảm hành vi giống nhau.

## 6. Nhiều ref trong cùng một Application

Có thể dùng những alias khác nhau để thể hiện rõ chủ sở hữu dữ liệu. Ví dụ một repository cho cấu hình nền, một repository cho môi trường:

```yaml
spec:
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $common/payments/base.yaml
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/platform/shared-values.git
      targetRevision: refs/tags/common-2026.11.0
      ref: common
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
```

Đây là đoạn `sources`, chưa phải toàn bộ Application. Đọc mỗi đường dẫn theo hai bước:

1. `$common` hay `$values` chọn nguồn.
2. Phần phía sau chọn file từ gốc nguồn đó.

Không tính đường dẫn `$values/...` tương đối từ file vừa đọc qua `$common/...`. Hai file đến từ hai cây repository độc lập.

### Alias phải duy nhất

Không khai báo hai nguồn có cùng `ref: values` trong một Application. Argo CD kiểm tra tính duy nhất để tránh một tiền tố trỏ tới nhiều nguồn không xác định. Trong mã nguồn stable hiện hành, tên ref chấp nhận chữ, số, `_` và `-`; dùng tên ngắn, dễ đọc và nhất quán giúp giảm lỗi khi thao tác. [Kiểm tra ref trong Argo CD](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go).

`values` và `Values` không nên được dùng như hai cách viết thay thế nhau. Giữ chính xác tên alias giữa entry nguồn và mọi đường dẫn sử dụng nó.

## 7. Thứ tự values file và thứ tự sources là hai chuyện khác nhau

Giả sử:

```yaml
helm:
  valueFiles:
    - $common/payments/base.yaml
    - $values/environments/staging/payments.yaml
```

Trong quá trình kết hợp Helm values, file đứng sau có ưu tiên cao hơn với những key cùng xuất hiện. Việc nguồn `ref: values` đứng trước hay sau nguồn `ref: common` trong mảng `sources` không thay thế cho thứ tự file trong `valueFiles`. [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Ví dụ:

| File | `replicaCount` |
|---|---|
| `$common/payments/base.yaml` | `2` |
| `$values/environments/staging/payments.yaml` | `3` |

Với thứ tự khai báo trên, giá trị từ file staging là `3`. Nếu còn một parameter `replicaCount=5`, parameter có thể quyết định kết quả cuối cùng dù hai đường dẫn file đều đúng.

Khi chẩn đoán “đọc được file nhưng giá trị không như ý”, tách hai câu hỏi:

- File nào đã được chọn từ nguồn nào?
- Sau khi file được đọc, còn lớp override ưu tiên cao hơn hay không?

Sửa alias không giải quyết một giá trị bị `valuesObject` hoặc `parameters` ghi đè.

## 8. Phạm vi alias chỉ nằm trong khai báo nguồn phù hợp

`ref` không tạo một tên repository toàn cục cho mọi Application. Một Application khác muốn dùng `$values` cần có cấu hình nguồn tương ứng của chính nó.

Các khái niệm cũng không được thay thế lẫn nhau:

| Khái niệm | Có phải `$values` trong bài này không? |
|---|---|
| `.Values` bên trong Helm template | Không; đây là object giá trị mà Helm sử dụng sau khi nạp cấu hình |
| Biến môi trường `values` của shell | Không |
| Alias tạo bởi `helm repo add` trên laptop | Không |
| Tên repository hiển thị trong Settings của Argo CD | Không tự tạo tiền tố này |
| `ref: values` trong một entry `spec.sources` | Có; đây là khai báo alias cần thiết |

Nguồn có `ref` để cung cấp values không được khai báo thêm `chart` như một nguồn chart đóng gói khác. Mô hình được hỗ trợ ở đây là tham chiếu file từ nguồn Git. [Giới hạn nguồn ref](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Không dùng `../` hoặc đường dẫn filesystem của repo-server để tìm cách chuyển sang nguồn khác. Muốn đọc repository khác, khai báo một nguồn và một alias rõ ràng; quyền đọc nguồn cũng phải được cấu hình hợp lệ.

## 9. Giữ nguyên $values qua pipeline sinh Application

Đường dẫn cần được chuyển tới API Argo CD với ký tự `$` còn nguyên:

```yaml
valueFiles:
  - '$values/environments/staging/payments.yaml'
```

Dấu nháy đơn ở đây là cú pháp YAML hợp lệ để biểu diễn chuỗi. Nó không tạo một cơ chế escape đặc biệt của Argo CD; cùng nội dung không có dấu nháy cũng có thể là scalar YAML hợp lệ.

Vấn đề thường phát sinh trước khi YAML tới Argo CD. Chẳng hạn, pipeline chạy một công cụ thay biến trên toàn bộ template có thể nhìn thấy `$values` và thay nó bằng biến môi trường rỗng hoặc giá trị khác. Khi đó, file đã render của pipeline không còn chứa alias nguồn đúng.

Đề xuất quy trình:

1. Chỉ thay những biến pipeline thực sự sở hữu, bằng allowlist nếu công cụ hỗ trợ.
2. Kiểm tra manifest cuối cùng gửi tới Kubernetes hoặc Argo CD, không chỉ template gốc.
3. Xác nhận chuỗi `$values/...` vẫn giữ nguyên ở `helm.valueFiles`.
4. Không sửa thành `\$values/...` trong YAML để chữa một lỗi tiền xử lý khi chưa hiểu công cụ; ký tự `\` có thể trở thành một phần đường dẫn không mong muốn.

YAML quotes không nhất thiết bảo vệ nội dung khỏi một chương trình tiền xử lý đọc file như văn bản. Cần kiểm soát đúng lớp đang thực hiện phép thay thế.

## 10. File thiếu, nguồn không đọc được và nguồn không được phép

Ba tình huống cần phân biệt:

### Alias hợp lệ nhưng file không tồn tại

Repository và revision đúng, nhưng phần đường dẫn còn lại sai hoặc file chưa có tại revision đó. Mặc định, file values không tồn tại làm render thất bại.

`ignoreMissingValueFiles: true` có thể bỏ qua file thiếu khi đó là mô hình override tùy chọn đã được thiết kế. Nó không phải cách sửa một file production bắt buộc bị viết sai đường dẫn. [Values Files trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

### Repository hoặc Git revision không truy xuất được

`ref` không cung cấp credential và không tạo Git tag. Cần cấu hình quyền truy cập repository trong Argo CD; việc laptop cá nhân clone được chưa chứng minh repo-server đọc được cùng nguồn. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

### Project không cho phép nguồn

Application cần được project cho phép dùng những repository liên quan, kể cả nguồn chỉ cung cấp values. Đăng ký credential hợp lệ không tự mở chính sách project. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Không gom cả ba lỗi thành “sai `$values`”. Chỉ sửa đường dẫn sau khi xác định nguồn đã được chọn và có thể truy xuất.

## 11. Cách kiểm chứng từ alias tới manifest

### Bước 1: đọc Application hiện hành

Kiểm tra trực tiếp Application đang được Argo CD quản lý:

```bash
kubectl get application payments-staging -n argocd -o yaml
```

Tìm `spec.sources`, entry có `ref: values`, Git revision của entry đó và danh sách `valueFiles` của nguồn Helm. Nếu Application được ApplicationSet sinh ra, template nguồn có thể là nơi cần sửa lâu dài; vẫn cần kiểm tra đối tượng con thực tế khi chẩn đoán.

### Bước 2: lập bảng phân giải đường dẫn

Với mỗi file, ghi lại:

| Đường dẫn khai báo | Alias | Git revision | File tính từ root |
|---|---|---|---|
| `$values/common/payments.yaml` | `values` | `config-2026.11.0` | `common/payments.yaml` |
| `$values/environments/staging/payments.yaml` | `values` | `config-2026.11.0` | `environments/staging/payments.yaml` |

Bảng này phải đủ để một người khác tìm cùng file mà không cần đoán thư mục làm việc của repo-server.

### Bước 3: kiểm tra file tại đúng revision

Từ checkout repository values, có thể xem danh sách file của tag:

```bash
git ls-tree -r --name-only refs/tags/config-2026.11.0
```

Không chỉ mở file đang có ở working tree của `main` rồi kết luận nó tồn tại ở tag cũ. Khi lỗi liên quan tên file, so cả phần mở rộng và chữ hoa/chữ thường.

### Bước 4: kiểm tra kết quả từ Argo CD

```bash
argocd app get payments-staging --hard-refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Đối chiếu một giá trị có thể quan sát rõ, ví dụ replica và image của Deployment. `argocd app manifests` giúp kiểm tra đầu ra đã render; chỉ thấy đường dẫn đúng trong Application chưa chứng minh giá trị đã qua hết các lớp override như mong đợi. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Khi lưu bằng chứng, lưu trong nơi phù hợp với độ nhạy cảm của manifest. Values có thể làm chart tạo ra Secret, nên đầu ra render không mặc nhiên là dữ liệu công khai.

## 12. Bảng chẩn đoán lỗi phạm vi

| Triệu chứng | Nguyên nhân có thể | Kiểm tra hoặc sửa ở đâu? |
|---|---|---|
| Không tìm được nguồn `$values` | Thiếu `ref`, sai tên alias hoặc template đã thay mất `$` | `spec.sources` và manifest cuối sau pipeline |
| File không tồn tại dù thấy ở Git | Đang kiểm tra branch khác revision đã khai báo | Cây file tại `targetRevision` của nguồn ref |
| Thêm `path` nhưng đường dẫn vẫn sai | Đang nhầm `path` là gốc `$values` | Tính lại từ repository root |
| Values YAML bị báo thiếu kiểu tài nguyên | Nguồn chỉ chứa values nhưng đã có `path` để tạo manifest | Bỏ `path` nếu nguồn chỉ cung cấp dữ liệu |
| Đường dẫn staging đọc nhầm cấu hình | Đường dẫn không có alias hoặc trỏ sai thư mục | Tìm chính xác file từ root và so giá trị quan sát |
| Đổi `ref: configs` xong render lỗi | Các `valueFiles` vẫn dùng `$values` | Cập nhật mọi tham chiếu cùng một thay đổi |
| Hai nguồn dùng cùng `ref` | Alias không duy nhất | Đặt alias riêng cho mỗi nguồn |
| Đã sửa file nhưng manifest không đổi | File đúng nhưng bị lớp ưu tiên cao hơn ghi đè | `valuesObject`, `parameters` và thứ tự `valueFiles` |
| Bật bỏ qua file thiếu làm ứng dụng build được | File bắt buộc đã bị bỏ qua | Khôi phục đường dẫn hoặc thiết kế lại tính tùy chọn |
| Repo đọc được từ laptop nhưng Argo CD lỗi | Credential, TLS, mạng hoặc quyền project khác | Cấu hình và log từ phía Argo CD |

Thông báo lỗi cụ thể có thể khác theo phiên bản. Chẩn đoán theo quan hệ nguồn–revision–file–render giúp cách xử lý không phụ thuộc vào một chuỗi lỗi duy nhất.

## 13. Quy ước giúp tránh nhầm đường dẫn

Đề xuất giữ các quy ước sau cho một đội vận hành:

- Dùng alias đơn giản như `values`, `common`, `configs` và ghi rõ vai trò của từng alias.
- Viết đường dẫn từ root một cách đầy đủ, không dựa vào việc người đọc biết `path` hiện tại.
- Với nguồn chỉ chứa values, không khai báo `path`.
- Review thay đổi alias cùng toàn bộ nơi sử dụng nó.
- Khi đổi cấu trúc thư mục, cập nhật đường dẫn và revision chứa cấu trúc mới trong cùng kế hoạch triển khai.
- Với đợt phát hành, ghi lại cả chart version lẫn revision của từng nguồn values.

Ví dụ, chuyển `environments/staging/payments.yaml` sang `apps/payments/staging.yaml` cần đồng thời xác định file đã tồn tại ở Git revision nào. Chỉ đổi đường dẫn trong Application trong khi vẫn ghim một tag cũ sẽ không nhìn thấy cây thư mục mới.

## 14. Bài thực hành

Dùng chart lab và repository values công khai hoặc nội bộ phù hợp:

1. Tạo hai file common và staging ở các thư mục khác nhau trong repository values.
2. Khai báo `ref: values` và đọc cả hai file qua đường dẫn từ root.
3. Dự đoán replica cuối cùng rồi kiểm tra manifest Argo CD render.
4. Đổi alias thành `configs`, quan sát những tham chiếu cần cập nhật và sửa đồng bộ.
5. Giữ `$configs/environments/staging/payments.yaml`, thêm `path` tới một thư mục manifest lab hợp lệ. Xác minh gốc tham chiếu values không thay đổi và có thêm tài nguyên từ `path` như thiết kế.
6. Bỏ lại `path` để nguồn chỉ cung cấp values, sau đó xem diff trước khi xử lý tài nguyên bổ sung theo chính sách prune.
7. Thử một tag cũ chưa có file để phân biệt sai revision với sai đường dẫn.

Bạn nắm được phạm vi khi có thể giải thích một tham chiếu bằng bốn thông tin cụ thể: **alias nào, repository nào, revision nào và file nào từ root**. Từ đó, kiểm chứng tiếp giá trị cuối trong manifest và trạng thái cluster thay vì chỉ dựa vào việc YAML khai báo trông hợp lệ.