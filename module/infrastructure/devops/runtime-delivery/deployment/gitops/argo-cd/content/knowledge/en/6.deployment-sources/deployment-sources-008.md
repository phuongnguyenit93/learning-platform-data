# Phân biệt OCI artifact chứa manifest và Helm chart lưu trong OCI

Một registry OCI có thể chứa image chạy ứng dụng, gói manifest Kubernetes và Helm chart. Cùng sử dụng một registry không có nghĩa các nội dung đó có cùng cấu trúc hoặc dùng cùng cấu hình nguồn trong Argo CD. Khi chọn sai cách đọc nguồn, lỗi có thể xuất hiện trước cả bước so sánh hay đồng bộ với cluster.

Bài này tập trung vào hai câu hỏi: **artifact chứa gì** và **Argo CD lấy, giải nén, render nội dung đó bằng cách nào**. Sau khi học, bạn cần đọc được một cấu hình Application, xác định đường truy cập OCI đang dùng, kiểm tra cấu trúc gói và giải thích được digest nào cần ghi nhận khi phát hành.

Các domain `registry.example.com`, tên project `orders` và phiên bản trong ví dụ là dữ liệu minh họa. Bạn cần thay bằng tài nguyên của môi trường thực hành. Các lệnh push và sync chỉ thực hiện trong registry, cluster mà bạn có quyền sử dụng.

## 1. Tách nơi lưu trữ khỏi nội dung và cách triển khai

OCI là tập hợp tiêu chuẩn cho việc mô tả, lưu trữ và phân phối nội dung. Một OCI manifest mô tả các blob liên quan, gồm cấu hình và các layer; registry lưu các đối tượng này theo địa chỉ nội dung. Tiêu chuẩn cũng cho phép đóng gói nội dung ngoài container image. Vì vậy, thấy một artifact trên trang quản lý registry chưa đủ để kết luận nó chạy được như container hay đọc được như Helm chart. Xem [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md).

Cần phân biệt ba loại thường gặp:

| Nội dung trong registry | Bên tiêu thụ chính | Ý nghĩa khi triển khai |
| --- | --- | --- |
| Container image của ứng dụng | Container runtime trên node Kubernetes | Chứa chương trình và môi trường để chạy container |
| Gói manifest hoặc cây cấu hình Kubernetes | Argo CD repo-server qua nguồn OCI phù hợp | Cung cấp đầu vào để tạo desired manifests |
| Helm chart đóng gói theo định dạng Helm OCI | Helm hoặc Argo CD với khả năng Helm | Cung cấp chart, template và giá trị mặc định để render manifests |

Một Deployment có thể được tạo từ Helm chart trong OCI, nhưng trường `spec.template.spec.containers[].image` của Deployment lại tham chiếu một container image khác. Hai artifact có thể cùng registry nhưng khác repository, phiên bản, quyền truy cập và vòng đời.

Ví dụ tổ chức tên:

~~~text
registry.example.com/
├── images/orders-api:2.8.0
├── bundles/orders-runtime:2026.11.30
└── charts/orders:1.4.2
~~~

Trong ví dụ này, `2.8.0` là tag image ứng dụng, `2026.11.30` là tag gói cấu hình và `1.4.2` là phiên bản chart. Không có quy tắc buộc ba giá trị phải bằng nhau.

## 2. Hai trục phân loại cần dùng cùng lúc

Trục thứ nhất là **nội dung**: gói YAML đã render, cây Kustomize hay chart Helm. Trục thứ hai là **cơ chế nguồn**: nguồn OCI trực tiếp của Argo CD hoặc nguồn Helm được bật OCI.

Nguồn OCI trực tiếp được bổ sung dưới dạng beta trong Argo CD 3.1. Việc một bản Argo CD cũ đã đọc được Helm chart từ OCI không chứng minh bản đó hỗ trợ mọi artifact manifest OCI. Khi vận hành, đối chiếu tài liệu đúng phiên bản Argo CD, CRD và công cụ đi kèm. Xem [ghi chú phát hành Argo CD 3.1.0](https://github.com/argoproj/argo-cd/releases/tag/v3.1.0).

~~~mermaid
flowchart TD
    A["Nội dung trong OCI registry"] --> B{"Bên trong là gì?"}
    B --> C["Manifest hoặc cây cấu hình"]
    B --> D["Helm chart"]
    C --> E["Nguồn OCI trực tiếp"]
    D --> F["Nguồn Helm với OCI"]
    D --> G["Nguồn OCI trực tiếp đọc chart, nếu phiên bản và gói phù hợp"]
    E --> H["Tạo desired manifests"]
    F --> H
    G --> H
    H --> I["Argo CD so sánh và đồng bộ Kubernetes"]
~~~

Do chart Helm cũng là một OCI artifact, hai cách diễn đạt “OCI artifact” và “Helm chart trong OCI” có thể giao nhau. Trong bài này, “gói manifest OCI” chỉ nhóm chứa cấu hình Kubernetes để phân phối; “Helm OCI” chỉ chart có cấu trúc và metadata của Helm.

Cách ghi rõ trong tài liệu vận hành là: “gói YAML qua native OCI”, “chart qua Helm OCI” hoặc “chart qua native OCI”. Chỉ viết “ứng dụng dùng OCI” sẽ bỏ sót thông tin cần thiết để tái tạo nguồn.

## 3. Cấu trúc gói quyết định việc đọc nội dung

Một gói manifest đơn giản có thể chứa:

~~~text
archive.tar.gz
├── deployment.yaml
├── service.yaml
└── configmap.yaml
~~~

Một gói Kustomize có thể chứa:

~~~text
archive.tar.gz
├── base/
│   ├── deployment.yaml
│   ├── service.yaml
│   └── kustomization.yaml
└── overlays/
    └── dev/
        └── kustomization.yaml
~~~

Trong hai trường hợp này, đường dẫn được chọn sau khi giải nén phải trỏ đúng nơi cần render. Đặt cả thư mục cha vào archive có thể tạo thêm một cấp đường dẫn ngoài dự kiến. `path: .` không tự tìm tất cả ứng dụng nằm sâu trong gói.

Một chart Helm lại có cấu trúc riêng:

~~~text
orders/
├── Chart.yaml
├── values.yaml
├── templates/
│   ├── deployment.yaml
│   └── service.yaml
└── charts/
~~~

`Chart.yaml` mô tả chart; `values.yaml` chứa giá trị mặc định; `templates/` cần được Helm render. Một file Deployment YAML đã render và một file template chứa biểu thức Helm có thể cùng đuôi `.yaml` nhưng có yêu cầu xử lý khác nhau.

Argo CD có thể phát hiện công cụ từ nội dung thư mục hoặc dùng cấu hình công cụ rõ ràng trong Application. Vì vậy, khi đóng gói, cần chủ động kiểm soát thư mục đầu vào và lựa chọn renderer. Đọc [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/) để hiểu việc chọn Helm, Kustomize và directory.

## 4. Cấu hình gói manifest qua nguồn OCI trực tiếp

Ví dụ gói YAML có các tài nguyên nằm ngay gốc archive:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-bundle-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: oci://registry.example.com/bundles/orders-runtime
    targetRevision: "2026.11.30"
    path: .
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Ở đây, `repoURL` bao gồm tên repository chứa artifact, không gắn tag vào cuối URL. `targetRevision` chọn tag hoặc digest của artifact; `path` chọn thư mục bên trong nội dung sau khi giải nén. `directory` thể hiện chủ ý đọc các manifest theo kiểu directory, phù hợp với gói YAML trong ví dụ.

Không dùng cùng cấu hình `directory` cho gói thực sự cần Kustomize hay Helm. Với cây Kustomize, có thể chọn `path: overlays/dev` và cấu hình `kustomize` phù hợp thay cho `directory`. Các tham chiếu như `../../base` phải tồn tại trong gói; tham chiếu bên ngoài làm phát sinh phụ thuộc và yêu cầu kết nối khác.

Nguồn OCI trực tiếp hiện yêu cầu một layer và chấp nhận các layer media type mặc định nhất định, gồm `application/vnd.oci.image.layer.v1.tar+gzip` và media type nội dung chart Helm. Một image Docker thông thường có nhiều layer không trở thành nguồn manifest chỉ vì chứa một thư mục YAML. Các quy tắc URL, revision, path và giới hạn đóng gói được mô tả tại [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Ví dụ không bật auto-sync. Namespace đích, AppProject, quyền truy cập registry và quyền Kubernetes cần được chuẩn bị riêng trước khi sync.

## 5. Cấu hình chart qua nguồn Helm có bật OCI

Với chart `orders` được lưu tại `registry.example.com/charts/orders:1.4.2`, dạng nguồn Helm phổ biến là:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-chart-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: registry.example.com/charts
    chart: orders
    targetRevision: "1.4.2"
    helm:
      releaseName: orders
      valuesObject:
        replicaCount: 2
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Các dấu hiệu nhận biết:

- Có `chart: orders` để chọn chart.
- `repoURL` trong cấu hình nguồn Helm này bỏ tiền tố `oci://`.
- `targetRevision` chọn phiên bản chart, không phải Git branch và không phải `appVersion`.
- `helm` chứa tham số render; ví dụ `replicaCount` chỉ có tác dụng nếu chart thật sự sử dụng khóa đó.

Argo CD dùng Helm để render chart và quản lý vòng đời tài nguyên bằng cơ chế của Argo CD. Không suy ra rằng một Application như trên tương đương với việc đội vận hành chạy `helm install` rồi quản lý release bằng Helm độc lập. Xem [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Dạng URL trong Application này cũng khác một số lệnh Helm CLI: `helm pull` sử dụng tham chiếu đầy đủ có `oci://`. Mỗi trường thuộc một giao diện khác nhau; cần đọc cú pháp của đúng giao diện.

## 6. Một chart còn có thể được đọc qua nguồn OCI trực tiếp

Trên phiên bản Argo CD có hỗ trợ phù hợp, cùng chart có thể được khai báo theo nguồn OCI trực tiếp:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-chart-native-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: oci://registry.example.com/charts/orders
    targetRevision: "1.4.2"
    path: .
    helm:
      releaseName: orders
      valuesObject:
        replicaCount: 2
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Trong dạng này, bỏ trường `chart`, URL đã chứa tên artifact chart và `path` đặt `.` đối với artifact có layer media type của Helm chart. Đây là một cách truy cập khác đến chart, không phải bằng chứng rằng chart đã trở thành YAML render sẵn. Tài liệu [OCI của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/) có ví dụ cho trường hợp này.

Không tạo đồng thời hai Application ví dụ để cùng quản lý một tập tài nguyên trong `orders-dev`. Các ví dụ dùng để so sánh cấu hình; khi thực hành chỉ chọn một cách quản lý.

Bảng đối chiếu:

| Điểm kiểm tra | Manifest qua native OCI | Chart qua Helm OCI | Chart qua native OCI |
| --- | --- | --- | --- |
| URL minh họa | `oci://registry.example.com/bundles/orders-runtime` | `registry.example.com/charts` | `oci://registry.example.com/charts/orders` |
| Trường chọn chart | Không có | `chart: orders` | Không có |
| `path` | Đường dẫn bên trong archive | Không dùng để chọn chart trong mẫu này | `.` |
| Đầu vào cho render | YAML/cây cấu hình đã đóng gói | Chart Helm | Chart Helm |
| Credential trong các mẫu của bài | `type: oci` | `type: helm`, `enableOCI: "true"` | `type: oci` |

Bảng mô tả các dạng được lựa chọn trong bài. Tránh ghép tùy ý từng ô từ các cột thành một cấu hình mới.

## 7. Đóng gói manifest và chart bằng đúng công cụ

Với một thư mục `manifests` chỉ chứa ConfigMap để kiểm tra đường đi:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-oci-demo
data:
  channel: dev
  release: "2026.11.30"
~~~

Có thể tạo archive và đẩy thành một layer:

~~~powershell
tar -czf orders-runtime.tar.gz -C manifests .
tar -tzf orders-runtime.tar.gz
oras push registry.example.com/bundles/orders-runtime:2026.11.30 orders-runtime.tar.gz:application/vnd.oci.image.layer.v1.tar+gzip
~~~

Lệnh liệt kê giúp kiểm tra tên file trong archive trước khi push. `-C manifests .` có mục đích đóng gói nội dung thư mục, để file YAML nằm ở gốc khi giải nén. Xác thực với registry theo cơ chế đã chuẩn bị; không chèn token thật vào ví dụ hoặc lịch sử shell.

Khi truyền một file archive cho ORAS, chỉ rõ media type của layer để không phụ thuộc vào lựa chọn mặc định. Đẩy từng YAML như nhiều file độc lập có thể tạo cấu trúc nhiều layer, khác với hợp đồng một layer của nguồn đang sử dụng. Cú pháp gán media type cho file được mô tả trong [oras push](https://oras.land/docs/commands/oras_push/).

Đối với chart, dùng quy trình Helm:

~~~powershell
helm lint ./orders
helm package ./orders --destination ./dist
helm push ./dist/orders-1.4.2.tgz oci://registry.example.com/charts
~~~

Tên và phiên bản gói được lấy từ metadata chart. Đối số đích của `helm push` là nơi chứa chart; Helm thêm tên chart và tag phù hợp. Không thay gói chart bằng một tar tùy ý rồi kỳ vọng mọi công cụ Helm nhận diện được.

Helm dùng media type cấu hình và nội dung chart riêng. Chart có thể kèm provenance tạo thêm layer; do đó phải kiểm tra artifact thực tế trước khi đưa qua một đường đọc giới hạn một layer. Việc registry lưu chart thành công chưa xác nhận rằng mọi đường nguồn Argo CD đều đọc được nó. Tham khảo [Helm OCI registries](https://helm.sh/docs/topics/registries/).

## 8. Đọc metadata để xác định artifact thực tế

Không dùng tên repository hoặc đuôi file làm bằng chứng duy nhất. Hãy truy vấn OCI manifest:

~~~powershell
$artifact = oras manifest fetch registry.example.com/bundles/orders-runtime:2026.11.30 | ConvertFrom-Json
$artifact.mediaType
$artifact.config.mediaType
$artifact.layers.Count
$artifact.layers | Select-Object mediaType, digest, size
~~~

Lệnh này đọc OCI manifest từ registry. Nó chưa hiển thị Deployment, Service hoặc ConfigMap bên trong archive. `ConvertFrom-Json` là bước PowerShell dùng để xem các trường cần kiểm tra.

Đặc biệt, có hai nghĩa khác nhau của từ “manifest”:

| Thuật ngữ | Nội dung | Câu hỏi được trả lời |
| --- | --- | --- |
| OCI manifest | JSON mô tả config, layer, digest và metadata của artifact | Registry đang trả về gói nào, định dạng nào? |
| Kubernetes manifest | YAML/JSON mô tả các đối tượng Kubernetes | Argo CD định tạo hoặc cập nhật tài nguyên nào? |

`mediaType` ở cấp OCI manifest và `layers[].mediaType` không phải cùng một trường. Khi chẩn đoán lỗi layer của repo-server, cần xem trường của layer. Cũng không nhầm `artifactType` hay annotation mô tả gói với bằng chứng rằng payload thật sự có cấu trúc đúng.

Dùng [oras manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/) để đọc metadata và xem định dạng phản hồi của phiên bản ORAS đang dùng. Nếu có `manifests` thay vì `layers`, bạn có thể đang xem một index; cần xác định đúng đối tượng mà Argo CD sẽ đọc thay vì giả định index là archive cấu hình.

Với chart đi qua giao diện Helm, có thể kiểm tra nội dung được khai báo:

~~~powershell
helm show chart oci://registry.example.com/charts/orders --version 1.4.2
helm show values oci://registry.example.com/charts/orders --version 1.4.2
~~~

Kết quả cho biết metadata hoặc giá trị mặc định. Việc render thành công còn phụ thuộc các giá trị bạn truyền và phiên bản API Kubernetes được sử dụng.

## 9. Cấu hình credential theo đường nguồn đã chọn

Với nguồn OCI trực tiếp, repository Secret có thể khai báo như sau:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-native-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  name: orders-runtime
  type: oci
  url: oci://registry.example.com/bundles/orders-runtime
  username: orders-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Với nguồn Helm OCI trong ví dụ có `chart: orders`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-helm-oci
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  name: orders-charts
  type: helm
  url: registry.example.com/charts
  enableOCI: "true"
  username: orders-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Hai Secret chỉ minh họa cấu trúc, chứa placeholder cần thay bằng cơ chế quản lý bí mật của môi trường. Không commit file đã điền token dạng rõ vào Git. `type: Opaque` là loại Kubernetes Secret; `stringData.type` là loại repository mà Argo CD sử dụng.

Cấu hình Helm OCI và yêu cầu `enableOCI` được mô tả tại [Declarative Setup — Helm](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#helm). Loại credential OCI trực tiếp được mô tả tại [OCI repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/#oci-repositories-special-cases). Đặt Secret trong namespace của Argo CD control plane; ví dụ giả định namespace đó là `argocd`.

Quyền tải artifact của repo-server khác quyền push của CI và quyền kéo container image của node. Một `imagePullSecret` trong `orders-dev` không tự cấp cho repo-server quyền đọc chart private. Đăng nhập Helm hoặc ORAS trên máy cá nhân cũng không tự thiết lập credential cho Argo CD.

Ngoài credential, cần kiểm tra trust TLS, kết nối mạng và chính sách AppProject. URL được project cho phép không đồng nghĩa registry chấp nhận token, và token hợp lệ không mở rộng quyền triển khai của project. Với registry dùng CA riêng, cấu hình CA đúng trong Argo CD thay vì xem việc bỏ kiểm tra TLS là bước triển khai bình thường. Các cơ chế private repository và TLS được trình bày trong [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 10. Ghi đúng revision và đúng digest

Một OCI artifact có nhiều digest cần phân biệt:

| Giá trị | Nhận diện đối tượng nào? | Cách dùng trong hồ sơ triển khai |
| --- | --- | --- |
| OCI manifest digest | OCI manifest của gói | Ghi nhận định danh nội dung artifact phát hành |
| Layer digest | Một blob hoặc archive được manifest tham chiếu | Điều tra đóng gói và kiểm tra layer |
| Container image digest | Artifact image chạy ứng dụng | Khóa nội dung image mà workload cần chạy |
| Git commit | Phiên bản cấu hình nguồn hoặc Application trong Git | Liên kết thay đổi đã review với artifact đã chọn |

Không lấy `layers[0].digest` rồi điền như thể đó là OCI manifest digest. Một registry có thể chứa cả image ứng dụng và gói cấu hình tên gần giống nhau, nên phải ghi đủ registry, repository và digest.

Có thể tra digest của tham chiếu artifact:

~~~powershell
oras resolve registry.example.com/bundles/orders-runtime:2026.11.30
~~~

Lệnh trên trả về digest của đích được resolve; cú pháp được mô tả trong [oras resolve](https://oras.land/docs/commands/oras_resolve/). Ghi lại giá trị từ registry thực tế, không tự xây chuỗi hash từ tên phiên bản.

Đối với nguồn OCI trực tiếp, một cấu hình khóa theo digest có dạng:

~~~yaml
source:
  repoURL: oci://registry.example.com/bundles/orders-runtime
  targetRevision: "sha256:REPLACE_WITH_VERIFIED_MANIFEST_DIGEST"
  path: .
~~~

Đây là đoạn minh họa có placeholder. Khi dùng thật, thay toàn bộ phần sau `sha256:` bằng digest manifest hợp lệ. Không thêm tên repository hay ký tự `@` vào trường `targetRevision` trong mẫu này.

Đối với cấu hình nguồn Helm, dùng phiên bản chart đã xác minh trong `targetRevision` và áp dụng chính sách bất biến tag phù hợp. Không suy ra mọi cú pháp digest của Helm CLI đều được chấp nhận nguyên dạng trong mọi phiên bản trường nguồn Helm của Argo CD; nếu muốn khóa digest chart bằng native OCI, hãy kiểm tra đường nguồn tương ứng trên bản đang chạy.

Digest giúp xác định nội dung; nó không tự chứng minh ai phát hành hoặc gói đã được phê duyệt. Việc ký, kiểm tra nguồn gốc và kiểm soát người có quyền push phải có quy trình thực thi riêng. Tương tự, digest của gói cấu hình không khóa những dependency tải từ xa hoặc image vẫn được tham chiếu bằng tag thay đổi được.

## 11. Giữ quy trình GitOps rõ ràng khi artifact nằm ngoài Git

Có thể đặt Application và cấu hình môi trường trong Git, còn artifact đã phát hành trong OCI registry. Khi đó Git ghi lại **artifact nào được môi trường chấp nhận**, registry phân phối **nội dung của artifact đó**.

Ví dụ luồng phát hành:

1. CI lấy commit nguồn đã xác định, chạy kiểm tra và tạo gói cấu hình hoặc chart.
2. CI push gói vào repository được phân quyền, lưu manifest digest và thông tin nguồn.
3. Một pull request đổi reference trong cấu hình Application của môi trường dev.
4. Người review kiểm tra reference, nội dung render, quyền và phạm vi thay đổi.
5. Argo CD đọc cấu hình đã được chấp nhận, lấy artifact và so sánh với cluster.
6. Sau khi dev đạt yêu cầu, môi trường tiếp theo được cập nhật đến cùng artifact đã kiểm chứng.

Đây là quy trình đề xuất cho ví dụ, không phải chuỗi bước Argo CD tự thực hiện thay đội phát hành. Argo CD không tự xây artifact mới chỉ vì có commit code và cũng không tự sửa Application trong Git khi registry xuất hiện tag mới.

Hai chiến lược nội dung có hệ quả khác nhau:

- Gói YAML đã render cho dev giữ nguyên kết quả cấu hình dev. Muốn dùng cho prod, cần chứng minh cấu hình đó phù hợp hoặc tạo artifact prod riêng có truy vết.
- Chart hoặc cây cấu hình giữ một phần khả năng render theo môi trường. Phải ghi nhận cả artifact lẫn values, overlays và tham số render mới tái tạo được desired manifests.

Đổi chart version giữ nguyên values vẫn có thể thay đổi tài nguyên đáng kể. Đổi values giữ nguyên chart version cũng là thay đổi triển khai. Hồ sơ phê duyệt cần thể hiện toàn bộ đầu vào có ảnh hưởng.

Khi rollback, cập nhật nguồn cấu hình về reference đã biết và kiểm tra lại diff. Việc registry còn giữ artifact cũ là điều kiện quan trọng; chính sách dọn dẹp artifact cần phù hợp thời gian giữ bản phát hành. Không coi quay lại manifest cũ là cách hoàn tác mọi thay đổi dữ liệu hay migration.

## 12. Kiểm tra từ gói đến desired manifests trước khi sync

Tách việc kiểm tra thành các câu hỏi có bằng chứng:

1. Artifact có tồn tại tại repository và revision được khai báo không?
2. Credential của repo-server có đọc được đúng artifact không?
3. Layer, media type và cấu trúc archive có phù hợp không?
4. Renderer được chọn có tạo được tài nguyên mong muốn không?
5. Diff có đúng namespace, tên và phạm vi thay đổi đã được chấp nhận không?

Các lệnh tham khảo cho Application đã tồn tại:

~~~powershell
argocd version
argocd repo list
argocd app get orders-bundle-dev --hard-refresh
argocd app manifests orders-bundle-dev
argocd app diff orders-bundle-dev
~~~

`argocd app manifests` hiển thị Kubernetes manifests do Argo CD tạo; nội dung có thể chứa dữ liệu nhạy cảm, cần xem và lưu theo quyền phù hợp. Tham khảo [lệnh app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Refresh giúp cập nhật việc đọc nguồn, không phải lệnh yêu cầu sync thủ công. Tuy vậy, trên Application đang bật auto-sync, kết quả so sánh mới có thể dẫn đến hoạt động tự động theo chính sách sẵn có. Với bài thực hành, dùng Application chưa bật auto-sync và kiểm tra chính sách trước khi refresh.

Kết quả `repo list` thành công chỉ là một phần bằng chứng. Một repository đọc được vẫn có thể thiếu revision, hỏng archive hoặc lỗi render do values. Ngược lại, lỗi sinh manifest thường xảy ra trước khi apply tài nguyên; tăng quyền Kubernetes không sửa được media type sai.

Nếu cần điều tra sâu, ghi lại Application, phiên bản Argo CD, URL, revision yêu cầu, digest resolve, thời điểm và thông báo lỗi đã loại bỏ thông tin nhạy cảm. Không đính kèm token hoặc toàn bộ repository Secret vào báo cáo.

## 13. Phân loại lỗi theo lớp

| Biểu hiện | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy `index.yaml` khi đọc registry OCI | Nguồn đang bị coi là Helm repository HTTP thông thường | Kiểm tra đường nguồn, loại repository và `enableOCI` nếu dùng Helm OCI |
| Unauthorized hoặc denied | Sai token, thiếu quyền repository hoặc credential không khớp nguồn | Kiểm tra identity của repo-server và quyền đọc đúng repository |
| URL có vẻ đúng nhưng không tìm thấy chart | Ghép tên chart vào URL sai hoặc thiếu `chart` ở dạng Helm | Đối chiếu URL đầy đủ của artifact với từng trường Application |
| Artifact không tồn tại | Sai tag, phiên bản hoặc artifact đã bị dọn | Xác minh reference tại registry; kiểm tra chính sách lưu giữ |
| Bị từ chối layer hoặc media type | Đóng gói khác hợp đồng của nguồn OCI trực tiếp | Đọc OCI manifest; tạo đúng gói, không chỉ đổi nhãn media type |
| Không thấy manifest trong gói | Sai `path` hoặc archive có thêm thư mục cha | Liệt kê archive và xác minh đường dẫn sau giải nén |
| YAML chứa biểu thức Helm không parse được | Đọc chart/template bằng chế độ directory | Chọn đúng renderer và cấu trúc chart |
| Chart render lỗi | Values không phù hợp, dependency hoặc API không tương thích | Kiểm tra chart, đầu vào render và lỗi cụ thể |
| Chart đọc được nhưng Pod `ImagePullBackOff` | Node không kéo được image ứng dụng | Kiểm tra image reference và credential kéo image của workload |
| Local ORAS/Helm thành công nhưng Argo CD thất bại | Mạng, trust, công cụ hoặc credential khác nhau | Kiểm tra môi trường repo-server và phiên bản, không chỉ máy cá nhân |

Với media type riêng, repo-server có cơ chế cấu hình danh sách layer media type được chấp nhận qua `ARGOCD_REPO_SERVER_OCI_LAYER_MEDIA_TYPES`. Chỉ thay đổi khi đội vận hành đã hiểu định dạng thực tế và phạm vi ảnh hưởng của cấu hình chung. Cho phép một media type không biến payload bất kỳ thành chart hay archive hợp lệ. Tham khảo giới hạn tại [OCI usage guidelines](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/#usage-guidelines).

Một lỗi nguồn cần được sửa tại nguồn hoặc cấu hình đọc nguồn. Không dùng `Force=true`, `Replace=true` hay tăng retry như cách xử lý chung cho lỗi registry hoặc giải nén.

## 14. Bài thực hành và tiêu chí hoàn thành

Chuẩn bị một registry thử nghiệm, project cho phép đúng nguồn, namespace đích có sẵn và Argo CD hỗ trợ cách đọc bạn chọn. Dùng ConfigMap minh họa thay cho workload có phụ thuộc ngoài để tập trung vào đường nguồn.

Thực hiện lần lượt:

1. Đóng gói file ConfigMap ở gốc archive, kiểm tra tên file bằng `tar -tzf` và push thành artifact một layer.
2. Dùng ORAS đọc manifest; ghi số layer, layer media type và manifest digest.
3. Tạo Application native OCI bằng tag đã push, chưa bật auto-sync.
4. Kiểm tra desired manifests: chỉ có ConfigMap mong muốn, đúng dữ liệu và namespace khi triển khai.
5. Chuyển reference sang digest đã xác minh, xem diff và giải thích vì sao nội dung có thể giữ nguyên.
6. Nếu có chart thử nghiệm, tạo một Application khác trong namespace khác bằng nguồn Helm OCI; kiểm tra cấu hình `repoURL`, `chart`, `targetRevision` và values.
7. Đối chiếu manifest cuối, sau đó chỉ sync các tài nguyên đã xác nhận thuộc phạm vi bài thực hành.

Có thể thử một lỗi có kiểm soát như đặt sai `path` trong Application native OCI, quan sát thông báo rồi khôi phục cấu hình qua nguồn quản lý. Không đổi tag phát hành dùng chung để tạo lỗi.

Bài thực hành hoàn thành khi bạn giải thích được:

- Artifact đang chứa YAML đã render, cây cấu hình hay chart.
- Argo CD đang dùng native OCI hay Helm OCI để lấy nguồn.
- Repository URL và revision kết hợp thành reference nào.
- Digest đã ghi là digest artifact hay digest layer.
- Ai có quyền push, ai có quyền đọc gói và ai kéo container image.
- Toàn bộ đầu vào cần giữ để tái tạo lần triển khai.

Mẫu ghi nhận không chứa bí mật:

~~~text
Application:
Argo CD version:
Content kind:
Source mode:
Registry/repository:
Requested tag or version:
Resolved manifest digest:
Path or chart:
Values/overlay reference:
Rendered resource summary:
Registry credential owner:
Validation result:
~~~

Điểm cốt lõi là nhận diện đúng nội dung và đường nguồn trước khi sửa cấu hình. Khi hai yếu tố này rõ ràng, việc đóng gói, chọn credential, khóa revision và kiểm tra desired manifests trở thành các bước có thể đối chiếu bằng bằng chứng.
