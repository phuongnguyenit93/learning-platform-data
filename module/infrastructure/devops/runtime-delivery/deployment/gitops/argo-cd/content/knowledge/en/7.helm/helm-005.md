# Truyền values qua valueFiles, valuesObject hoặc parameters

Một Helm chart chỉ tạo ra cấu hình triển khai cụ thể sau khi nhận các giá trị đầu vào. Trong Argo CD, ba cách thường dùng là chọn file bằng `valueFiles`, khai báo object YAML bằng `valuesObject` và ghi đè từng giá trị bằng `parameters`. Hiểu cách các nguồn này kết hợp giúp bạn giải thích được vì sao manifest đã render khác với file vừa sửa trong Git.

Bài học thuộc chương **Helm** của module **DEVOPS_ARGO_CD**, tập trung vào đường đi của values từ khai báo GitOps tới tài nguyên Kubernetes. Mục tiêu là chọn đúng cơ chế, dự đoán giá trị cuối cùng, giữ đúng kiểu dữ liệu và kiểm chứng thay đổi trước khi đồng bộ.

## 1. Values là đầu vào của chart

Chart có thể đọc cấu hình từ `.Values`, chẳng hạn:

```yaml
# Một đoạn trong template Deployment của chart minh họa
spec:
  replicas: {{ .Values.replicaCount }}
```

Nếu `.Values.replicaCount` cuối cùng là `3`, manifest được tạo sẽ có `spec.replicas: 3`. Values không sửa trực tiếp tài nguyên đang chạy; chúng tác động vào quá trình render, sau đó Argo CD mới so sánh và sync manifest.

Tên key do chart định nghĩa. `replicaCount`, `image.tag` hoặc `service.port` là những quy ước phổ biến nhưng không phải API chung bắt buộc của mọi chart. Truyền một key mà template không đọc có thể không tạo ra thay đổi nào. Trước khi cấu hình, đọc values mặc định, schema và tài liệu của đúng phiên bản chart. [Helm Values Files](https://helm.sh/docs/chart_template_guide/values_files/).

Trong các ví dụ sau, giả sử chart `payments-api` hỗ trợ:

```yaml
replicaCount: 1
image:
  repository: registry.example.com/team/payments-api
  tag: "stable"
service:
  type: ClusterIP
  port: 80
```

URL, repository, image và phiên bản thuộc `example.com` là dữ liệu minh họa. Khi thực hành, thay bằng nguồn có thật và dùng đúng các key của chart bạn chọn.

## 2. Chọn cơ chế phù hợp

| Cơ chế | Dữ liệu đặt ở đâu? | Thích hợp khi | Điểm cần kiểm soát |
|---|---|---|---|
| `valueFiles` | File YAML mà Argo CD truy cập được từ nguồn đã khai báo | Cấu hình môi trường có nhiều trường, được review thành file riêng | Đường dẫn, thứ tự file và revision chứa file |
| `valuesObject` | Object YAML trong `Application` | Override nhỏ, cần nhìn ngay trong manifest ứng dụng | Kiểu dữ liệu và tránh lặp cùng key ở nhiều nơi |
| `parameters` | Danh sách tên key và giá trị trong `Application` | Override một số key cụ thể, đầu vào tự động hóa rõ ràng | Ưu tiên cao nhất và cách Helm diễn giải kiểu |

Trong cả ba trường hợp, nên lưu cấu hình lâu dài vào Git. Việc nhập giá trị qua UI hoặc CLI cần được hiểu là đang thay đổi khai báo ứng dụng hiện hành; lịch sử Git chỉ phản ánh thay đổi nếu bạn đưa nó trở lại cấu hình được quản lý.

## 3. Dùng valueFiles cho cấu hình theo môi trường

Giả sử chart được lưu trong Git:

```text
delivery-config/
└── charts/
    └── payments-api/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-common.yaml
        ├── values-staging.yaml
        └── templates/
            ├── deployment.yaml
            └── service.yaml
```

File `values-common.yaml` chứa cấu hình dùng chung:

```yaml
replicaCount: 2
service:
  port: 8080
```

File `values-staging.yaml` chứa khác biệt của staging:

```yaml
replicaCount: 3
image:
  tag: "2026.11.0"
```

Phần cấu hình Helm trong `Application`:

```yaml
spec:
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: charts/payments-api
    helm:
      valueFiles:
        - values-common.yaml
        - values-staging.yaml
```

Đây là một đoạn cấu hình nguồn, chưa phải toàn bộ `Application`. Với nguồn Git này, đường dẫn file được tính tương đối với thư mục chart `charts/payments-api`. Do đó, `values-staging.yaml` trỏ tới `charts/payments-api/values-staging.yaml` trong repository. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Thứ tự hai file thể hiện ý định cấu hình: lấy nền dùng chung trước, sau đó áp dụng khác biệt staging. Với key `replicaCount` cùng xuất hiện ở cả hai, file cuối quyết định giá trị `3`. Chart vẫn cung cấp các giá trị mặc định không bị override, ví dụ `image.repository`.

### Khi file không tồn tại

Mặc định, một file được liệt kê nhưng không tồn tại làm quá trình render thất bại. Nếu mô hình cấu hình chủ động cho phép file tùy chọn, có thể khai báo:

```yaml
helm:
  valueFiles:
    - values-common.yaml
    - values-optional.yaml
  ignoreMissingValueFiles: true
```

Trong ví dụ này, nếu `values-optional.yaml` không có, Argo CD bỏ qua file đó. Chỉ dùng tùy chọn khi việc thiếu file là trạng thái đã được thiết kế. Chẳng hạn, nếu file production bắt buộc đặt giới hạn tài nguyên nhưng bị viết sai tên, bỏ qua nó có thể khiến ứng dụng dùng cấu hình mặc định ngoài dự kiến. [Values Files trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

## 4. Dùng valuesObject cho cấu hình nằm ngay trong Application

`valuesObject` nhận một object YAML thay vì một chuỗi chứa YAML:

```yaml
spec:
  source:
    helm:
      valuesObject:
        replicaCount: 4
        image:
          tag: "2026.11.1"
        service:
          type: ClusterIP
```

Ưu điểm thực tế là người review thấy cấu hình ứng dụng và một số override quan trọng ở cùng nơi. Với object lớn gồm hàng trăm dòng, tách thành values file thường giúp việc đọc và tái sử dụng thuận tiện hơn.

Chú ý cấu trúc sau là hai kiểu dữ liệu khác nhau:

```yaml
# Đúng: object YAML
valuesObject:
  replicaCount: 4
```

```yaml
# Sai kiểu cho valuesObject: một chuỗi nhiều dòng
valuesObject: |
  replicaCount: 4
```

Dấu `|` tạo một chuỗi YAML. Cơ chế inline dạng chuỗi của Argo CD có tên `values`, không phải `valuesObject`. Khi chọn object, dùng cấu trúc object đúng với schema của CRD. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Nếu API server không nhận field `valuesObject`, kiểm tra phiên bản Argo CD và CRD `Application` đã cài. Cài binary mới nhưng giữ CRD cũ là một khả năng cần xem xét trong quy trình nâng cấp; không đổi tùy tiện kiểu dữ liệu để vượt qua lỗi schema.

## 5. Dùng parameters để ghi đè từng key

`parameters` là danh sách các entry có tên đường dẫn và giá trị:

```yaml
spec:
  source:
    helm:
      parameters:
        - name: replicaCount
          value: "5"
        - name: image.tag
          value: "0012"
          forceString: true
```

Hai entry trên yêu cầu kết quả:

- `replicaCount` được đặt thành số `5` theo cách Helm phân tích tham số thông thường.
- `image.tag` được giữ dưới dạng chuỗi `0012` nhờ `forceString: true`.

`value` của một parameter được biểu diễn bằng chuỗi trong khai báo `Application`. Dấu ngoặc kép quanh `"5"` giúp khai báo field đó đúng kiểu, nhưng không đồng nghĩa với việc Helm phải giữ giá trị cuối cùng là chuỗi. Khi cần giữ chuỗi ở phía Helm, khai báo `forceString`. [Helm Parameters của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-parameters).

Dấu chấm trong `image.tag` phân tách các mức object. Với một key thật sự chứa dấu chấm, cần escape dấu chấm đó. Ví dụ, giả sử chart chuyển `service.annotations` vào metadata của Service:

```yaml
parameters:
  - name: 'service.annotations.prometheus\.io/scrape'
    value: "true"
    forceString: true
```

Ở đây, annotation đích là `prometheus.io/scrape`, không phải một cấu trúc object `prometheus -> io/scrape`. Dùng dấu nháy đơn cho tên parameter giúp giữ nguyên ký tự `\` trong YAML. Với các map key phức tạp, `valuesObject` thường dễ đọc hơn:

```yaml
valuesObject:
  service:
    annotations:
      prometheus.io/scrape: "true"
```

### Liên hệ với CLI

Các lệnh sau minh họa thay đổi tham số của một ứng dụng thử nghiệm:

```bash
argocd app set payments-staging -p replicaCount=5
argocd app set payments-staging --helm-set-string image.tag=0012
```

`--helm-set-string` biểu đạt yêu cầu giữ chuỗi. Với ứng dụng được sinh từ `ApplicationSet` hoặc được một ứng dụng cha quản lý, thay đổi trực tiếp có thể bị bộ điều khiển quản lý đưa trở lại cấu hình gốc. Khi đó, sửa template hoặc manifest nguồn phù hợp trong Git. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

## 6. Thứ tự ưu tiên và cách tính kết quả

Thứ tự ưu tiên từ thấp đến cao là:

```text
values.yaml mặc định của chart
    < valueFiles
    < values
    < valuesObject
    < parameters
```

Trong danh sách `valueFiles`, file đứng sau có ưu tiên cao hơn file đứng trước. `parameters` có thể làm một chỉnh sửa trong values file không tác động tới kết quả cuối cùng. [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

```mermaid
flowchart LR
    A[Chart defaults: replicaCount 1] --> B[Common file: 2]
    B --> C[Staging file: 3]
    C --> D[valuesObject: 4]
    D --> E[parameters: 5]
    E --> F[Manifest Deployment: replicas 5]
```

Ví dụ đầy đủ kết hợp các cơ chế để quan sát ưu tiên:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: charts/payments-api
    helm:
      valueFiles:
        - values-common.yaml
        - values-staging.yaml
      valuesObject:
        replicaCount: 4
      parameters:
        - name: replicaCount
          value: "5"
        - name: image.tag
          value: "0012"
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Kết hợp với values mặc định và hai file ở các phần trước, kết quả cần kiểm chứng là:

| Key | Giá trị cuối | Nơi quyết định |
|---|---|---|
| `replicaCount` | `5` | `parameters` |
| `image.repository` | `registry.example.com/team/payments-api` | Values mặc định của chart |
| `image.tag` | Chuỗi `0012` | Parameter có `forceString` |
| `service.type` | `ClusterIP` | Values mặc định của chart |
| `service.port` | `8080` | `values-common.yaml` |

Đây là ví dụ phục vụ học quy tắc. Trong cấu hình vận hành, nên giảm việc khai báo cùng một key ở cả file, object và parameter để người review không phải tính lại toàn bộ chuỗi override.

### Khi cùng có values và valuesObject

`values` là cách truyền inline bằng một chuỗi YAML:

```yaml
helm:
  values: |
    replicaCount: 6
  valuesObject:
    image:
      tag: "2026.11.1"
```

Khi cả `values` và `valuesObject` được đặt, Argo CD ưu tiên `valuesObject` và bỏ qua khối `values`. Không diễn giải rằng `replicaCount: 6` chắc chắn được giữ lại chỉ vì object không nhắc tới key này. Nên chọn một trong hai cách inline; với ví dụ trên, chuyển `replicaCount` vào `valuesObject` nếu muốn nó có hiệu lực. [Quy tắc ưu tiên values](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

## 7. Kiểu dữ liệu là một phần của cấu hình

Trong values file hoặc `valuesObject`:

```yaml
replicaCount: 3
featureEnabled: false
image:
  tag: "0012"
```

Ba giá trị lần lượt là số, boolean và chuỗi. Viết `featureEnabled: "false"` sẽ tạo chuỗi, không phải boolean. Tùy template, dùng chuỗi ở nơi cần boolean có thể tạo ra hành vi khác dự kiến; dùng chuỗi ở nơi Kubernetes đòi số có thể làm manifest bị từ chối. [Helm YAML Techniques](https://helm.sh/docs/chart_template_guide/yaml_techniques/).

Một số quy tắc thực hành:

- Đặt dấu nháy cho image tag, mã định danh và dữ liệu cần giữ nguyên biểu diễn chuỗi.
- Giữ số nguyên cho những key chart yêu cầu số, chẳng hạn `replicaCount` hoặc cổng.
- Với `parameters`, dùng `forceString` cho chuỗi có thể bị Helm diễn giải thành kiểu khác.
- Kiểm tra schema của chart thay vì đoán kiểu từ tên key.

`forceString` không sửa được template không phù hợp. Chẳng hạn, chart vẫn phải render một image reference hợp lệ và đặt đúng kiểu ở các field Kubernetes. [Helm Values Best Practices](https://helm.sh/docs/chart_best_practices/values/).

### Map và list không có cùng cách kết hợp

Với map, các key có thể được kết hợp theo mức lồng nhau. Ví dụ defaults:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
```

File môi trường chỉ ghi:

```yaml
resources:
  requests:
    cpu: 200m
```

Kết quả thông thường vẫn giữ `memory: 128Mi` và thay CPU bằng `200m`.

Với list như `tolerations`, danh sách override thường thay thế danh sách cũ; không nên giả định hai danh sách được nối thêm theo từng phần tử. Nếu môi trường cần giữ nhiều toleration, viết đầy đủ danh sách mong muốn và kiểm tra manifest. Quy tắc nền tảng của Helm là scalar và array bị thay thế, còn map được kết hợp. [Mã nguồn xử lý values của Helm](https://github.com/helm/helm/blob/main/pkg/chart/common/util/coalesce.go).

## 8. Chart từ Helm repository, values từ Git khác

Nếu chart lấy từ Helm repository nhưng file môi trường nằm trong Git, khai báo cả hai nguồn bằng `spec.sources`. Không đặt một tên file cục bộ rồi kỳ vọng Argo CD tự tìm repository chứa nó.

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
          - $values/environments/common/payments.yaml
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

Đây là phương án thay thế cho `Application` nguồn Git ở phần trước, không phải một ứng dụng thứ hai để triển khai cùng lúc vào cùng đích.

Các điểm quyết định của khai báo:

- `ref: values` định nghĩa tiền tố `$values` cho repository Git tương ứng.
- Phần sau `$values/` luôn tính từ gốc Git repository được tham chiếu.
- `$values` xuất hiện ở đầu đường dẫn; đây là tham chiếu nguồn của Argo CD, không phải biến môi trường cần tự thay bằng shell.
- Nguồn Git không có `path`, nên chỉ cung cấp file values; nếu thêm `path`, Argo CD còn có thể cố tạo manifest từ nguồn đó.
- Dùng `sources` thay cho cấu hình nguồn đơn `source`; quản lý độc lập chart version và Git revision chứa values.

Cả hai repository cần được phép sử dụng và truy cập được từ Argo CD. Mô hình nhiều nguồn cho Helm values từ Git có từ Argo CD 2.6; với môi trường cũ, cần kiểm tra khả năng hỗ trợ trước khi áp dụng. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 9. Kiểm chứng cấu hình bằng manifest

Đừng chỉ nhìn một values file để kết luận Deployment phải có bao nhiêu replica. Đường kiểm chứng đầy đủ là:

```text
Application hiện hành
    → chart/revision hiện hành
    → values files và thứ tự
    → inline values và parameters
    → manifest đã render
    → trạng thái tài nguyên trong cluster
```

Sau khi chuẩn bị chart, URL và quyền truy cập thật, có thể kiểm tra ứng dụng lab:

```bash
kubectl apply -f payments-staging.yaml
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Từ manifest, đối chiếu ít nhất hai kết quả trong ví dụ: Deployment có `replicas: 5` và image có tag `0012`. Nếu chart dựng tên tài nguyên theo release name, tìm Deployment do chính chart tạo thay vì đoán tên.

`argocd app manifests` cung cấp manifest từ nguồn ứng dụng; `argocd app diff` so sánh với trạng thái cluster. Trong script, phân biệt trạng thái có diff với lỗi render hoặc lỗi kết nối. Hai lệnh này giải quyết hai câu hỏi khác nhau: “sẽ tạo gì?” và “khác cluster ở đâu?”. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Chỉ sau khi chấp nhận diff mới sync theo chính sách môi trường. Nếu ứng dụng đã bật auto-sync, một thay đổi values có thể được áp dụng sau khi Argo CD nhận trạng thái mong muốn mới; quy trình review cần tính đến chính sách đó.

Khi lưu đầu ra manifest để review hoặc làm bằng chứng, dùng nơi được phép lưu cấu hình nhạy cảm. Chart có thể render `Secret`, nên đầu ra không mặc nhiên chỉ chứa cấu hình công khai.

## 10. Các tình huống lỗi và cách lần theo nguyên nhân

| Tình huống | Điều cần kiểm tra | Cách sửa có cơ sở |
|---|---|---|
| Sửa `values-staging.yaml` nhưng replica vẫn là `5` | Có parameter `replicaCount` ưu tiên cao hơn không? | Sửa hoặc bỏ override ở nguồn cấu hình quản lý parameter |
| `valuesObject` không được API server chấp nhận | Field đang là object hay chuỗi? CRD có hỗ trợ không? | Sửa kiểu hoặc nâng cấp đồng bộ CRD theo phiên bản Argo CD |
| Image tag mất biểu diễn mong muốn | Values là chuỗi chưa? Parameter có `forceString` không? | Giữ chuỗi ở đúng cơ chế rồi xem manifest render lại |
| File được liệt kê nhưng không tìm thấy | Đường dẫn đang tính từ thư mục chart hay từ `$ref` root? | Tính lại đường dẫn theo loại nguồn |
| Production dùng cấu hình nền ngoài ý định | File override bị thiếu và đang được phép bỏ qua? | Khôi phục file bắt buộc, xem lại việc dùng `ignoreMissingValueFiles` |
| Thêm một toleration làm mất toleration cũ | List override có thay thế toàn bộ danh sách không? | Khai báo danh sách hoàn chỉnh mong muốn |
| Tham số annotation tạo object sai hình dạng | Dấu chấm trong key có bị coi là dấu phân cấp không? | Escape đúng key hoặc chuyển map đó sang `valuesObject` |
| Đổi tham số qua UI/CLI rồi bị trả lại | Application đang được controller hoặc nguồn Git khác quản lý? | Sửa manifest/template tại nơi sở hữu cấu hình |
| Không có diff sau khi đổi một key | Template chart có sử dụng key đó không? | Đọc chart đúng phiên bản và chọn đúng đường dẫn values |
| Render thành công nhưng workload lỗi | Giá trị có hợp lệ về nghiệp vụ, tài nguyên hoặc kết nối không? | Xem manifest, sự kiện và log workload theo lỗi thực tế |

Phân biệt ba lỗi thường bị gộp chung: **không đọc được values**, **đọc được nhưng override không như dự kiến**, và **render đúng nhưng ứng dụng chạy lỗi**. Mỗi loại cần bằng chứng ở một giai đoạn khác nhau.

## 11. Tổ chức values để dễ vận hành

Một cách tổ chức phù hợp cho nhiều đội là giữ defaults trong chart, cấu hình dùng chung trong một file và khác biệt môi trường trong file sau cùng. Dùng `valuesObject` cho một số override nhỏ có chủ đích; dành `parameters` cho những key mà quy trình tự động hóa thật sự cần điều khiển.

Đề xuất quy ước review:

1. Mỗi key quan trọng có một nơi sở hữu rõ ràng.
2. Danh sách file thể hiện thứ tự từ nền chung tới môi trường cụ thể.
3. Pull request chỉ rõ manifest nào thay đổi sau khi render.
4. Một đợt phát hành ghi nhận cả phiên bản chart lẫn revision chứa values.
5. Credential và dữ liệu bí mật được cấp qua cơ chế quản lý bí mật của hệ thống; values chỉ tham chiếu chúng khi chart hỗ trợ.

Khi cần quay về cấu hình cũ, khôi phục đủ các lớp đã thay đổi. Chỉ hoàn tác file staging nhưng để parameter ưu tiên cao ở giá trị mới có thể không đưa manifest về trạng thái trước đó.

## 12. Bài thực hành dự đoán trước khi render

Với ví dụ `payments-staging`, thực hiện theo thứ tự sau trong môi trường lab:

1. Dự đoán kết quả `replicaCount` khi giữ đủ file, object và parameter. Kết quả mong đợi: `5`.
2. Xóa parameter `replicaCount` trong manifest quản lý và render lại. Kết quả mong đợi: `4`.
3. Xóa tiếp `valuesObject.replicaCount`. Kết quả mong đợi: `3`.
4. Đảo thứ tự `values-common.yaml` và `values-staging.yaml`. Kết quả mong đợi cho replica: `2`.
5. Khôi phục thứ tự file và đổi image tag thành một chuỗi cần giữ nguyên. Kiểm tra kiểu và biểu diễn trong manifest.
6. Thử một đường dẫn file sai để quan sát lỗi render, rồi sửa lại bằng cách xác định chính xác gốc đường dẫn.

Trước mỗi lần xem kết quả, ghi giá trị dự đoán và nguồn đang quyết định nó. Bạn hoàn thành bài thực hành khi có thể giải thích từng giá trị cuối cùng bằng cấu hình `Application`, thay vì chỉ thử sửa file cho tới khi thấy cluster thay đổi.