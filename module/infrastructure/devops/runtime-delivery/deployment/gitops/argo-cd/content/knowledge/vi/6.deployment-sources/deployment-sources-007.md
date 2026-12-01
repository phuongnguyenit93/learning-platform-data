# Sử dụng Helm repository hoặc registry OCI làm nguồn

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện ba cách lấy gói triển khai: Helm repository qua HTTP(S), Helm chart trong OCI registry và OCI artifact được dùng trực tiếp làm source. Bạn sẽ đọc đúng `repoURL`, `chart`, `path`, `targetRevision`, chọn cơ chế credential tương ứng và kiểm tra manifest trước khi đồng bộ.

Bài thuộc chương **Nguồn triển khai** của module `DEVOPS_ARGO_CD`. Các domain `charts.example.com`, `registry.example.com` và chart `catalog` bên dưới là ví dụ thiết kế, không phải dịch vụ có sẵn để chạy. Cần thay bằng nguồn, chart và version thực sự tồn tại trong môi trường thực hành.

## 1. Gói triển khai vẫn cần một nguồn khai báo mong muốn

Git có thể lưu Application, values và quyết định chọn phiên bản, trong khi chart hoặc manifest đóng gói được phân phối qua repository/registry. Đây là một mô hình phù hợp khi đội nền tảng phát hành gói có version và đội ứng dụng chọn gói đó cho từng môi trường.

```mermaid
flowchart LR
    G[Git: Application và lựa chọn phiên bản] --> A[Argo CD]
    R[Repository hoặc registry: gói triển khai] --> A
    A --> M[Render manifest mong muốn]
    M --> C[So sánh và đồng bộ tới cluster]
```

Ví dụ, Git ghi rằng production dùng chart `catalog` phiên bản `1.4.2` cùng một tập values. Registry cung cấp gói tương ứng. Review thay đổi trong Git có thể chuyển lựa chọn sang `1.4.3`; đó là quyết định triển khai có thể truy vết.

Registry không thay thế mọi phần của quy trình GitOps. Vẫn cần biết ai được đổi Application, ai được phát hành gói và làm sao chứng minh gói được triển khai là gói đã được chấp thuận.

## 2. Phân biệt ba dạng source trước khi điền YAML

| Dạng nguồn | repoURL minh họa | Field chọn gói | targetRevision | path |
| --- | --- | --- | --- | --- |
| Helm repository HTTP(S) | `https://charts.example.com/platform` | `chart: catalog` | Version chart | Không dùng để chọn chart |
| Helm source lấy chart qua OCI | `registry.example.com/platform` | `chart: catalog` | Version chart | Không dùng thay chart |
| OCI artifact trực tiếp | `oci://registry.example.com/platform/catalog-bundle` | Artifact đã nằm trong repoURL | Tag hoặc digest artifact | Đường dẫn trong artifact đã giải nén |

Hai dòng OCI không có cùng quy ước cấu hình. Với Helm source dùng OCI, ví dụ chính thức bỏ `oci://` và dùng `chart`. Với OCI source trực tiếp, `oci://` là dấu hiệu của nguồn và `path` chọn nội dung bên trong. [Ví dụ Helm của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), [nguồn OCI trực tiếp](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Đừng ghép một nửa cấu hình từ mỗi cách. Trước tiên trả lời: “Tôi đang yêu cầu Argo CD lấy một Helm chart theo cơ chế Helm, hay lấy một OCI artifact rồi xử lý nội dung của artifact đó?”

## 3. Helm repository HTTP(S) có index và các chart được đóng gói

Một Helm repository truyền thống cung cấp `index.yaml` mô tả chart và phiên bản, cùng các vị trí tải gói. Nó không phải repository Git chỉ vì URL có chữ repository. [Helm Chart Repository Guide](https://helm.sh/docs/topics/chart_repository/).

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-helm-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Đọc cấu hình theo thứ tự:

1. Tìm repository tại URL được khai báo.
2. Chọn chart có tên `catalog` trong repository đó.
3. Chọn version chart `1.4.2`.
4. Render thành Kubernetes manifest.
5. So sánh manifest với đích được chỉ định.

Ví dụ giả định AppProject `platform-lab` đã tồn tại và cho phép nguồn/đích, namespace đích đã được chuẩn bị, Argo CD đã có quyền cần thiết. Không có automated sync trong ví dụ; người học kiểm tra trạng thái và diff trước khi yêu cầu sync.

Một URL trỏ thẳng tới trang web giới thiệu chart hoặc tới `index.yaml` không tự có cùng ý nghĩa với URL gốc repository mà cấu hình đang cần. Khi gặp lỗi tải index, hãy đối chiếu hướng dẫn của nhà cung cấp nguồn.

## 4. Chart trong Git và chart trong repository dùng cách định vị khác

Chart nằm trong Git thường được định vị bằng Git revision và đường dẫn:

```yaml
source:
  repoURL: https://git.example.com/platform/charts.git
  targetRevision: main
  path: charts/catalog
```

Chart đã được phát hành vào Helm repository được định vị bằng tên chart và version:

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Vì vậy, không chuyển một Application từ Git sang Helm repository bằng cách chỉ đổi URL và giữ nguyên suy nghĩ rằng `path: charts/catalog` vẫn chọn chart. Field có ý nghĩa theo dạng source. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Đây cũng là lý do một Git SHA không phải version phù hợp cho mọi `targetRevision`. Cùng tên field nhưng đối tượng được chọn có thể là commit, chart version hoặc OCI artifact reference.

## 5. Dùng Helm chart từ OCI registry theo cơ chế Helm

OCI registry có thể phân phối Helm chart đóng gói. Helm sử dụng khả năng lưu trữ artifact của registry; đây không đòi hỏi chart phải được phục vụ qua một `index.yaml` HTTP truyền thống. [Helm và OCI registries](https://helm.sh/docs/topics/registries/).

Với dạng Helm source phổ biến của Argo CD:

```yaml
source:
  repoURL: registry.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Ở đây:

- Repository URL không có tiền tố `oci://`.
- `chart` mang tên chart cần lấy.
- `targetRevision` chọn version chart.
- Credential của repository Helm OCI cần bật khả năng OCI tương ứng.

Chỉ xóa hoặc thêm scheme vào một URL mà không đổi đúng dạng source và credential thường dẫn tới lỗi khó hiểu. Ví dụ, HTTP Helm repository cố đọc index từ một địa chỉ chỉ phục vụ OCI API sẽ không trở thành OCI source vì cùng sử dụng HTTPS ở tầng truyền tải.

Khi dùng CLI Helm để thử tải, cú pháp URL có thể khác field Application. Lệnh Helm CLI dùng `oci://.../catalog` không có nghĩa phải sao chép nguyên chuỗi đó vào `repoURL` của dạng Helm source có `chart` ở trên.

## 6. OCI artifact trực tiếp: định vị toàn bộ artifact trong repoURL

Argo CD còn hỗ trợ OCI source trực tiếp. Ví dụ một bundle chứa manifest:

```yaml
source:
  repoURL: oci://registry.example.com/platform/catalog-bundle
  targetRevision: 1.4.2
  path: .
```

`path: .` chọn gốc nội dung sau khi giải nén. Nếu bundle có thư mục con phù hợp, path có thể chọn thư mục đó. Với artifact là OCI Helm chart theo media type Helm, hướng dẫn Argo CD yêu cầu `path: .`.

Có thể dùng tag hoặc digest thật đã xác minh làm `targetRevision` của OCI source trực tiếp. Digest phải là danh tính artifact mà registry thực sự cung cấp; không dùng một chuỗi ngẫu nhiên để làm cấu hình chạy thật.

Không phải mọi container image đều là gói manifest phù hợp. Theo hướng dẫn hiện hành, OCI source có yêu cầu về một layer và media type được repo-server chấp nhận. Các dạng mặc định gồm layer tar+gzip của OCI và nội dung chart Helm. Nếu gặp artifact không tương thích, cần kiểm tra cách đóng gói thay vì chỉ thay tên file. [Quy tắc OCI source](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Khả năng OCI source trực tiếp phụ thuộc phiên bản Argo CD đang vận hành. Kiểm tra tài liệu đúng phiên bản trước khi áp dụng vào hệ thống cũ; đừng suy rằng mọi bản từng hỗ trợ Helm OCI đều đã hỗ trợ mọi dạng OCI artifact trực tiếp.

## 7. Argo CD dùng Helm để render, rồi quản lý vòng đời tài nguyên

Khi dùng Helm source, Argo CD sử dụng Helm để tạo manifest. Vòng đời ứng dụng do Argo CD quản lý. Vì vậy, một Application Helm được sync không có nghĩa bạn đã thực hiện một lệnh `helm install` độc lập và có thể điều hành song song bằng một Helm release khác. [Cách tích hợp Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Hệ quả thực hành: khi muốn biết desired state hoặc lịch sử đồng bộ, hãy đọc Application, manifest, diff và operation của Argo CD. Không dùng việc `helm list` trên máy cá nhân không hiển thị release làm bằng chứng rằng workload chưa được triển khai.

Tránh để hai cơ chế cùng thay đổi một tập tài nguyên. Nếu một deployment đang được quản lý bằng quy trình Helm riêng và bạn muốn chuyển sang Argo CD, cần kế hoạch chuyển quyền quản lý, kiểm tra định danh tài nguyên và chính sách xóa phù hợp.

## 8. Chọn version gói khác với chọn version ứng dụng

Một chart có thể có:

```text
Chart version:       1.4.2
appVersion khai báo:  3.8.0
Image trong manifest: registry.example.com/apps/catalog:3.8.1
```

Ba thông tin có thể khác nhau theo thiết kế. `targetRevision: 1.4.2` trong Helm source chọn chart version, không tự ép mọi image thành `1.4.2` và cũng không chứng minh image đúng bằng appVersion.

Hãy kiểm tra manifest sau render để biết image thực tế và những giá trị môi trường đã ghi đè. Một bản chart mới có thể chỉ sửa template hoặc giá trị mặc định; một thay đổi values cũng có thể đổi workload mà chart version giữ nguyên.

Để lần triển khai dễ truy vết, nên ghi nhận một bộ thông tin:

```text
Nguồn gói + version/digest gói
+ revision của cấu hình Application/values
+ đầu vào render liên quan
+ danh tính image/artifact ứng dụng
+ kết quả operation và kiểm chứng workload
```

Đây là cách thiết kế hồ sơ phát hành, không phải một field duy nhất có sẵn bảo đảm mọi điều trên. Khi registry cho phép ghi đè một tag, tên tag tự nó chưa đủ để chứng minh nội dung bất biến.

## 9. Values cần được đặt đúng nơi và đúng schema của chart

Bạn có thể cung cấp cấu hình qua `source.helm`, chẳng hạn `valuesObject`. Các key phải được chart thực tế hỗ trợ. Không có quy tắc chung rằng mọi chart đều nhận `replicaCount`, `image.tag` hay `service.type` theo cùng một cấu trúc.

Một thiết kế dễ review là lưu giá trị môi trường cùng Application hoặc ở một repository cấu hình được chọn rõ revision. Nếu có nhiều cơ chế override, cần biết giá trị nào thắng và đọc manifest cuối cùng; chỉ nhìn file mặc định của chart có thể bỏ sót thay đổi.

Với chart lấy từ Helm repository, một `valueFiles` thông thường không tự đọc file bất kỳ trên laptop hoặc repository Git khác. Để kết hợp chart bên ngoài với values trong Git, Argo CD cung cấp multiple sources và reference cho value files. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Ví dụ cấu trúc riêng của `spec`:

```yaml
project: platform-lab
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/lab/catalog.yaml
  - repoURL: https://git.example.com/platform/env-values.git
    targetRevision: main
    ref: values
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-lab
```

`$values` bắt nguồn từ `ref: values`; đường dẫn theo sau được tính từ root repository Git đó. Source Git ở ví dụ chỉ cung cấp values vì không khai báo path để sinh manifest. Với multiple sources, dùng `sources`; không dựa vào một `source` cũ song song. Trong môi trường cần cố định đầu vào, chọn revision Git phù hợp thay vì giữ nhánh di động theo thói quen.

## 10. Credential phải khớp loại nguồn đang dùng

Ba dạng nguồn có cách đăng ký tương ứng:

| Nguồn | Loại đăng ký credential | Điểm cần khớp |
| --- | --- | --- |
| HTTP(S) Helm repository | `helm` | URL repository và cơ chế xác thực HTTP |
| Helm OCI | `helm`, bật OCI | URL theo quy ước Helm OCI, không có scheme OCI |
| OCI source trực tiếp | `oci` | URL OCI tương ứng artifact/source |

Với repository Helm OCI riêng tư, cấu trúc Secret minh họa:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: platform-helm-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: helm
  name: platform-oci
  url: registry.example.com/platform
  enableOCI: "true"
  username: REPLACE_WITH_READ_ONLY_IDENTITY
  password: REPLACE_WITH_REGISTRY_TOKEN
```

Đây là khuôn cấu hình, không phải Secret sẵn sàng để apply. Cung cấp token thật qua cơ chế quản lý bí mật của tổ chức. Chỉ cấp quyền đọc/pull cần thiết cho nguồn triển khai và không commit credential rõ vào Git.

Tài liệu repository riêng tư hướng dẫn Helm OCI với `enableOCI`; tài liệu OCI có kiểu repository `oci` cho source trực tiếp. Không dùng việc “đã thêm một registry có cùng hostname” làm bằng chứng rằng mọi dạng source và mọi repository con đều đã được xác thực đúng. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/), [OCI credentials](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Mạng, CA/TLS, quyền token và quyền đọc repository là những lớp kiểm tra khác nhau. Đừng đổi sang bỏ xác minh TLS để xử lý một token thiếu quyền. Với CA nội bộ, cấu hình trust phù hợp cho Argo CD theo chính sách hệ thống.

## 11. Credential tải chart và credential kéo image phục vụ hai bên khác nhau

Giả sử repo-server tải chart từ `registry.example.com/platform/catalog`. Sau render, Deployment yêu cầu image `registry.example.com/apps/catalog`.

```text
repo-server → đọc chart/artifact nguồn
kubelet trên node → kéo container image để chạy Pod
```

Đăng ký repository trong Argo CD không tự cung cấp image pull credential cho Pod. Nếu Application render thành công nhưng Pod có `ImagePullBackOff`, hãy kiểm tra image reference, quyền registry của workload/node và cấu hình pull secret/identity tương ứng.

Ngược lại, Pod hiện tại vẫn chạy được không chứng minh repo-server có quyền tải chart phiên bản tiếp theo. Tách hai luồng này khi điều tra giúp tránh xoay nhầm token hoặc sửa nhầm service account.

## 12. AppProject vẫn kiểm soát nguồn và đích được phép

Credential trả lời “Argo CD có thể truy cập nguồn này không?”. AppProject còn kiểm soát những nguồn, đích và loại tài nguyên mà Application được phép sử dụng. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Một repository có trạng thái kết nối thành công vẫn có thể bị từ chối ở Application vì project không cho phép source URL hoặc destination tương ứng. Với multiple sources, xem xét cả nguồn chart và nguồn values.

Quy trình chuẩn bị hợp lý:

1. Xác định nguồn cụ thể và quyền đọc cần cấp.
2. Đăng ký credential đúng loại và đúng URL khi nguồn yêu cầu.
3. Khai báo phạm vi source/destination cần thiết trong project.
4. Xác nhận quyền loại tài nguyên mà chart sinh ra, đặc biệt tài nguyên cấp cluster.
5. Kiểm tra render và diff trong Application trước sync.

Không mở toàn bộ nguồn/đích chỉ để làm mất thông báo lỗi. Hãy sửa điều kiện đang từ chối theo phạm vi ứng dụng thực sự cần.

## 13. Thực hành theo các cổng kiểm tra có thể quan sát

### Chuẩn bị

Cần có Argo CD hoạt động, quyền xem/quản lý Application lab, AppProject và namespace đích phù hợp. Chọn một chart có sẵn trong môi trường được phép sử dụng; ghi lại URL, tên, version thật, schema values và danh sách tài nguyên dự kiến.

Nếu muốn thử cả HTTP và OCI, dùng các tên Application/namespace hoặc lượt thực hành tách biệt để tránh hai Application cùng quản lý một tài nguyên. Bài không yêu cầu tự phát hành một gói vào registry.

### Tạo cấu hình được review

Chọn đúng một dạng source, thay các địa chỉ ví dụ, khai báo version rõ ràng và lưu Application ở nguồn quản lý của bạn. Chuẩn bị credential bằng kênh bí mật thích hợp nếu cần. Đưa cấu hình vào Argo CD theo quy trình lab đang có.

### Quan sát trước sync

```bash
argocd repo list
argocd app get catalog-helm-lab --refresh
argocd app manifests catalog-helm-lab
argocd app diff catalog-helm-lab
```

Tên Application cần khớp bản thực hành. Kiểm tra source đã resolve, không có lỗi render, namespace/tài nguyên và image đúng dự kiến. Đặc biệt xem chart có tạo CRD, ClusterRole hoặc tài nguyên ngoài phạm vi lab không.

### Đồng bộ và kiểm chứng

Khi diff đã được chấp thuận, sync theo quy trình lab rồi quan sát operation và workload. Kết nối repository thành công chỉ xác nhận một phần; cần kết quả render, sync, health và kiểm tra chức năng phù hợp để đánh giá lần triển khai.

### Thử thay một đầu vào

Chọn một version chart khác đã được chuẩn bị hoặc sửa một values hợp lệ. Review thay đổi ở nguồn sở hữu Application/values rồi xem diff mới. Ghi rõ thay đổi đến từ gói hay cấu hình, không đánh đồng cả hai.

## 14. Điều tra lỗi theo bước đang thất bại

| Dấu hiệu | Kiểm tra ưu tiên |
| --- | --- |
| Tải index thất bại | Nguồn có phải HTTP Helm repository; URL gốc, mạng và TLS |
| Không tìm thấy chart/version | Tên chart, version đã phát hành và quyền đọc đúng repository |
| OCI bị đọc như Helm HTTP | Dạng source, loại credential và cấu hình enable OCI |
| Unauthorized/denied | Identity, quyền pull, token hết hạn và đường dẫn repository |
| Artifact không giải nén/đọc được | Đóng gói, layer, media type và path |
| Không tìm thấy values file | Source chứa file, reference và đường dẫn từ root tương ứng |
| Manifest render lỗi | Schema values, dependency và công cụ render thực tế |
| Project từ chối nguồn/đích | Điều kiện AppProject thay vì chỉ kiểm tra credential |
| Sync bị từ chối tài nguyên | Quyền Kubernetes, project và loại tài nguyên chart sinh ra |
| Render được nhưng Pod không kéo image | Luồng pull image của workload/node |

Đọc thông báo lỗi và operation cụ thể trước khi thay cấu hình. Hard refresh có thể hữu ích khi cần bỏ cache manifest, nhưng không tạo ra version chưa được phát hành, không cấp quyền còn thiếu và không biến artifact sai định dạng thành hợp lệ.

## 15. Nâng cấp và khôi phục cần kiểm soát cả gói lẫn values

Trước khi đổi chart version, xem thay đổi template, giá trị mặc định, API Kubernetes, dependency và hướng dẫn migration của gói. Một bước tăng version nhỏ về tên chưa chứng minh diff tài nguyên nhỏ.

Nếu cần khôi phục, nguồn quản lý phải thể hiện lại tổ hợp gói/values đã chọn. Quay chart về version cũ nhưng giữ values theo schema mới có thể vẫn render sai hoặc tạo desired state khác bản trước.

Cũng cần xem trạng thái dữ liệu. Helm chart cũ hoặc manifest cũ không tự hoàn tác migration database, dữ liệu đã ghi hay thay đổi tài nguyên lưu trữ. Lựa chọn revision là một phần của kế hoạch khôi phục; kết quả vận hành cần được kiểm chứng riêng.

Với môi trường cần truy vết cao, ghi lại nội dung artifact được resolve, nguồn phát hành và bộ values. Áp dụng chính sách phát hành bất biến và xác minh nguồn gốc phù hợp với hệ thống, đồng thời kiểm tra tính năng thực sự được Argo CD/registry của bạn hỗ trợ.

## 16. Tự kiểm tra

Một đội khai báo `repoURL: oci://registry.example.com/platform/catalog`, đồng thời giữ `chart: catalog` từ một ví dụ Helm source cũ. Repository đã được đăng ký loại Helm nhưng chưa bật OCI. Pod của bản hiện tại vẫn chạy.

Hãy giải thích:

1. Hai kiểu cấu hình nào đang bị trộn?
2. Nếu dùng Helm OCI source, repoURL và field chọn chart sẽ ra sao?
3. Nếu dùng OCI source trực tiếp, artifact URL, path và loại credential cần xem xét gì?
4. Vì sao Pod đang chạy không chứng minh repo-server có thể tải gói mới?
5. Khi đổi chart version, bạn cần ghi nhận values và image như thế nào?

Hoàn thành bài khi bạn xác định được **gói nào được lấy từ đâu, Argo CD dùng cơ chế nào để lấy nó và manifest cuối cùng được tạo từ những đầu vào nào**. Sau đó việc review, nâng cấp và điều tra lỗi có thể dựa trên dữ kiện cụ thể.