# Kết hợp chart bên ngoài với Helm values trong Git riêng

Một đội vận hành có thể muốn dùng nguyên Helm chart do bên khác phát hành, đồng thời review cấu hình môi trường trong Git của mình. Argo CD hỗ trợ cách tổ chức này bằng một Application có nhiều source: source Helm cung cấp chart, source Git cung cấp file values.

Bài học hướng dẫn khai báo `sources`, liên kết `ref` với `$values`, chuẩn bị quyền cho từng nguồn và kiểm tra bộ revision tạo ra manifests. Bạn cũng sẽ phân biệt nguồn chỉ cung cấp values với nguồn tạo thêm tài nguyên Kubernetes.

Ví dụ dùng chart `hello-world` từ Helm examples và một repository Git values riêng. Repository Git là dữ liệu minh họa; bạn cần thay bằng nguồn thực hành. Chart dùng để quan sát cơ chế; trước khi sync, chọn image tag được môi trường của bạn chấp nhận.

## 1. Tách quyền sở hữu chart và cấu hình môi trường

Mô hình có hai đầu vào:

~~~mermaid
flowchart LR
    A["Helm repository: chart và version"] --> C["Helm render"]
    B["Git riêng: common + values dev"] --> C
    C --> D["Desired Kubernetes manifests"]
    D --> E["Argo CD compare và sync"]
~~~

Đội phát hành chart quản lý template, mặc định và package version. Đội sử dụng quản lý values, lựa chọn version chart và đích triển khai.

Một số lợi ích thực tế:

- Không cần sao chép chart chỉ để sửa replica hoặc Service type.
- Có thể review values cùng chính sách môi trường trong Git.
- Cập nhật chart và cập nhật cấu hình có thể được kiểm tra riêng.
- Có thể sử dụng cơ chế xác thực khác nhau cho repository chart và Git values.

Đổi lại, triển khai phụ thuộc nhiều nguồn hơn. Cần ghi nhận cả chart version và Git revision, cùng quyền, trust và khả năng kết nối của môi trường render.

Đây vẫn là một Application triển khai một tập tài nguyên liên quan. Multi-source không tự tạo vòng đời độc lập cho mỗi source và không phải cơ chế gom tùy ý các ứng dụng không liên quan.

## 2. Kiểm tra khả năng của Argo CD và CRD

Argo CD hỗ trợ lấy Helm values từ Git repository riêng thông qua multiple sources từ phiên bản `v2.6`. Hệ thống cần có server, CRD và công cụ tương thích; không chỉ dựa vào phiên bản CLI trên laptop. Xem [Argo CD Helm — Values Files](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

Kiểm tra tham khảo:

~~~powershell
argocd version
kubectl explain application.spec.sources --api-version=argoproj.io/v1alpha1
~~~

`kubectl explain` đọc schema CRD đã cài. Nếu hệ thống không hiểu `sources` hoặc các trường liên quan, cần xử lý tương thích cài đặt trước khi chẩn đoán đường dẫn values.

Trong Application, dùng `spec.sources` là mảng các source. Khi khai báo `sources`, cấu hình `source` đơn không được dùng để cộng thêm một nguồn. Tránh giữ một chart ở `source` rồi chỉ đặt Git values ở `sources` và kỳ vọng chúng tự kết hợp.

## 3. Chọn chart ngoài và đọc hợp đồng values

Bài sử dụng:

~~~text
Repository: https://helm.github.io/examples
Chart: hello-world
Chart version: 0.1.0
~~~

Repository chính thức hướng dẫn sử dụng endpoint trên, và index đã công bố phiên bản `hello-world 0.1.0`. Xem [Helm examples](https://github.com/helm/examples) và [chart index](https://github.com/helm/examples/blob/gh-pages/index.yaml).

Chart có các khóa như `replicaCount`, `image`, `fullnameOverride`, `service` và `serviceAccount`. Đọc values cùng template của package bạn chọn; không mặc định mọi chart có cùng cấu trúc. Tham khảo [values của hello-world](https://github.com/helm/examples/blob/main/charts/hello-world/values.yaml).

Có thể kiểm tra package bằng Helm:

~~~powershell
helm show chart hello-world --repo https://helm.github.io/examples --version 0.1.0
helm show values hello-world --repo https://helm.github.io/examples --version 0.1.0
~~~

Những lệnh này truy cập nguồn chart bằng môi trường máy đang chạy. Repo-server cần có đường truy cập tương ứng khi Argo CD render.

Không dùng giá trị `appVersion` để chọn chart version trong Application. Hai trường có ý nghĩa khác nhau. Image của workload cũng là một đầu vào riêng; một chart version cố định không tự bảo đảm image phù hợp yêu cầu vận hành hiện tại.

## 4. Tổ chức repository Git values

Cấu trúc đề xuất cho bài thực hành:

~~~text
runtime-values/
├── helm/
│   └── hello-world/
│       └── common.yaml
├── environments/
│   ├── dev/
│   │   └── hello-world.yaml
│   └── prod/
│       └── hello-world.yaml
└── applications/
    └── hello-multi-dev.yaml
~~~

`helm/hello-world/common.yaml`:

~~~yaml
replicaCount: 1

fullnameOverride: multi-source-demo

image:
  repository: nginx
  tag: REPLACE_WITH_APPROVED_NGINX_TAG
  pullPolicy: IfNotPresent

serviceAccount:
  create: false

service:
  type: ClusterIP
  port: 80
~~~

`environments/dev/hello-world.yaml`:

~~~yaml
replicaCount: 2

service:
  port: 8080
~~~

`environments/prod/hello-world.yaml` có thể dành cho đích khác và không được Application dev đọc trong bài. Tên thư mục không làm Argo CD tự chọn môi trường; chỉ những file được tham chiếu mới là đầu vào.

Thay placeholder image tag bằng giá trị đã được xác minh trước khi sync. Đầu ra có thể render hợp lệ dù chuỗi image chưa kéo được, vì Helm không kiểm tra registry image thay cho Kubernetes runtime.

`serviceAccount.create: false` giữ bài thực hành dùng ServiceAccount mặc định của namespace thay vì tạo thêm ServiceAccount từ chart. Nếu yêu cầu workload cần danh tính riêng, cấu hình và quyền phải được thiết kế theo yêu cầu đó.

Các file values chỉ là dữ liệu cho chart. Chúng không cần có `apiVersion`, `kind` và `metadata` của tài nguyên Kubernetes.

## 5. Khai báo Application với hai source

`applications/hello-multi-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: hello-multi-dev
  namespace: argocd
spec:
  project: multi-source-lab

  sources:
    - repoURL: https://helm.github.io/examples
      chart: hello-world
      targetRevision: "0.1.0"
      helm:
        releaseName: hello-multi-dev
        skipTests: true
        valueFiles:
          - $values/helm/hello-world/common.yaml
          - $values/environments/dev/hello-world.yaml

    - repoURL: https://git.example.com/labs/runtime-values.git
      targetRevision: main
      ref: values

  destination:
    server: https://kubernetes.default.svc
    namespace: hello-multi-dev
~~~

Thay Git URL bằng repository chứa các file đã tạo. Namespace đích cần có sẵn hoặc được quản lý bằng một cơ chế riêng. Manifest này chưa bật auto-sync.

Hai source có vai trò khác nhau:

| Source | Vai trò | Ý nghĩa targetRevision |
| --- | --- | --- |
| Helm repository | Lấy package hello-world để render | Chart version `0.1.0` |
| Git repository với `ref: values` | Cung cấp nội dung file values | Git branch `main` trong ví dụ |

`skipTests: true` loại các manifest Helm test khỏi đầu ra theo tùy chọn hỗ trợ của phiên bản đang dùng. Nó không biến kết quả render thành bằng chứng ứng dụng đã được kiểm thử đầy đủ.

Helm được sử dụng để tạo manifests; Argo CD quản lý vòng đời Application và tài nguyên. Việc cấu hình `releaseName` không tạo một Helm release history độc lập để quản lý bằng `helm upgrade`.

## 6. Hiểu chính xác ref và $values

`ref: values` đặt một tên tham chiếu cho source Git. Tên đó tạo biến đường dẫn `$values` để source Helm chọn file.

Ví dụ:

~~~text
$values/helm/hello-world/common.yaml
    │
    └── gốc của repository có ref: values
~~~

Đường dẫn được tính từ **gốc repository Git được ref chỉ đến**. Nó không tính từ:

- Thư mục chứa Application YAML.
- Gốc chart sau giải nén.
- Tên thư mục môi trường của người dùng.
- Một trường `path` tưởng tượng trên source Helm.

Biến ref chỉ được đặt ở đầu đường dẫn file values. Ví dụ `helm/$values/common.yaml` không phải cách viết tương đương.

Tên `values` là lựa chọn trong ví dụ, không phải tên bắt buộc. Nếu đổi source Git thành `ref: config`, các đường dẫn phải đổi thành `$config/...` tương ứng.

Các quy tắc ref, đường dẫn gốc và khả năng dùng Git làm nguồn values được mô tả tại [Helm value files from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

`$values` trong Application là cú pháp của Argo CD. Không cần tạo biến môi trường VALUES trên repo-server. Nếu dùng shell hoặc hệ thống template để sinh manifest, phải bảo đảm chuỗi `$values` được giữ nguyên cho Argo CD xử lý.

## 7. Không đặt path khi source chỉ cung cấp values

Source Git trong ví dụ không có `path`:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: main
  ref: values
~~~

Mục đích là chỉ cung cấp file values. Nếu thêm `path` vào source này, Argo CD còn cố tạo Kubernetes manifests từ thư mục được chọn.

Ví dụ:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: main
  ref: values
  path: environments/dev
~~~

Đây không phải cách thay đổi gốc của `$values`. Nó yêu cầu thêm một lần sinh resource ở `environments/dev`. Các file values bình thường trong thư mục đó có thể không phải Kubernetes resource hợp lệ hoặc gây hành vi ngoài ý định.

Nếu một nguồn Git thực sự cần vừa cung cấp values vừa cung cấp resource như ConfigMap riêng, phải chỉ rõ thư mục manifests và kiểm tra đầu ra của vai trò bổ sung đó.

Nguồn có `ref` không được đồng thời khai báo `chart` để dùng một Helm chart khác làm kho values. Trường hợp của bài là lấy values từ Git.

## 8. Kiểm tra thứ tự file values và override khác

Trong Application mẫu:

~~~yaml
valueFiles:
  - $values/helm/hello-world/common.yaml
  - $values/environments/dev/hello-world.yaml
~~~

File dev nằm sau nên thắng đối với các khóa trùng. Dự đoán:

| Khóa | Giá trị cho render | Nguồn quyết định |
| --- | --- | --- |
| `replicaCount` | `2` | File dev |
| `fullnameOverride` | `multi-source-demo` | File common |
| `service.type` | `ClusterIP` | File common |
| `service.port` | `8080` | File dev |
| `image.tag` | Giá trị đã thay placeholder | File common |
| `serviceAccount.create` | `false` | File common |

Map `service` giữ type từ common và nhận port từ dev. Không coi file dev là toàn bộ values thay thế cho common.

Thứ tự ưu tiên tổng quát còn có các lớp inline và parameters:

~~~text
chart values.yaml
    < valueFiles
    < values
    < valuesObject
    < parameters
~~~

Khi có `valuesObject`, phần `values` dạng chuỗi bị bỏ qua. Parameters cao hơn vẫn có thể che thay đổi trong file Git. Xem [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Thứ tự source trong `sources` không thay cho thứ tự `valueFiles`. Việc Git values nằm ở phần tử sau source Helm không có nghĩa nó là một Kubernetes manifest được merge từng trường vào Deployment.

Khi một giá trị không thay đổi như dự kiến, đọc cả `helm.parameters`, `helm.valuesObject` và các nguồn override đang quản lý Application trước khi sửa tiếp file môi trường.

## 9. Cho phép đúng nguồn và đích trong AppProject

Ví dụ project cho bài thực hành:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: multi-source-lab
  namespace: argocd
spec:
  description: Thuc han chart ben ngoai va values trong Git rieng
  sourceRepos:
    - https://helm.github.io/examples
    - https://git.example.com/labs/runtime-values.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: hello-multi-dev
~~~

Project cần cho phép các source mà Application khai báo, gồm cả source chỉ cung cấp values. Nếu Git URL được thay, cập nhật danh sách tương ứng.

Manifest trên tập trung vào nguồn và đích; cần bổ sung chính sách loại tài nguyên, role và các giới hạn của môi trường theo yêu cầu quản trị. Đừng dùng nó như một chính sách hoàn chỉnh cho mọi workload.

AppProject cho phép dùng một URL không tự cấp credential đọc URL đó. Tương tự, credential hợp lệ không mở rộng danh sách destination hoặc quyền Kubernetes của Argo CD. Các vai trò của project được mô tả trong [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Nguồn chart private và Git values private có thể cần identity khác nhau. Đây là các source Application khai báo rõ, có thể được cấu hình credential theo từng repository; khác với giả định một công cụ bên trong build tự tải dependency bất kỳ bằng Secret riêng.

## 10. Cấu hình repository Git values private

Với HTTPS username/token, Secret có thể có cấu trúc:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: runtime-values-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/labs/runtime-values.git
  username: values-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Secret nằm trong namespace Argo CD control plane, giả định là `argocd`. Credential thật cần được quản lý bằng cơ chế bí mật phù hợp; không commit token dạng rõ vào Git.

Trong ví dụ chart public, không cần tự thêm username/password cho source chart. Nếu chart chuyển sang repository private, cấu hình repository Helm cùng credential phù hợp cho URL đó; đừng đưa Git token vào `valueFiles` hoặc URL.

Các định nghĩa repository và thông tin xác thực được mô tả tại [Declarative Setup — Repositories](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories).

Ngoài auth, kiểm tra:

- CA hoặc SSH known hosts cho Git provider.
- Kết nối từ repo-server đến cả Git host, Helm repository và nơi tải package.
- Thời hạn token và scope read.
- URL thực tế có khớp cấu hình repository hoặc credential template không.

Một Helm index có thể dẫn đến package ở host khác. Repo-server cần tải được package, không chỉ mở được trang index. Không bật gửi credential đến mọi domain như cách xử lý chung khi chưa hiểu nguồn tải.

## 11. Ghi lại hai revision để tái tạo triển khai

Trong ví dụ, chart được chọn theo version `0.1.0` nhưng Git values theo `main`. Một commit mới trên Git values có thể đổi desired manifests mà chart version không đổi.

Để khóa bộ đầu vào cho một môi trường, có thể thay source values:

~~~yaml
- repoURL: https://git.example.com/labs/runtime-values.git
  targetRevision: REPLACE_WITH_VERIFIED_FULL_COMMIT_SHA
  ref: values
~~~

Đây là mẫu có placeholder, cần thay bằng commit thật. Source chart vẫn ghi chart version riêng.

Một hồ sơ triển khai nên ghi:

~~~text
Chart repository:
Chart name/version:
Chart package identity, if tracked:
Values Git repository:
Resolved values commit:
Ordered valueFiles:
Inline values/parameters:
Release name:
Target cluster/namespace:
~~~

Hai source không được commit nguyên tử như một Git commit chung. Nếu phát hành mới cần cả chart mới và values mới, cập nhật hai reference thành một cấu hình Application được review, rồi kiểm tra tổ hợp đó.

Khóa chart version và commit values giúp tái tạo đầu vào nhưng không khóa mọi yếu tố ngoài. Image dùng tag thay đổi được, chart dependency tải từ xa hoặc nguồn package bị thay thế vẫn cần chính sách quản lý riêng.

Khi rollback, xác định lại cả chart reference lẫn commit values và những override liên quan. Chỉ đưa chart về version cũ trong khi giữ values không tương thích có thể làm render lỗi.

## 12. Đối chiếu bằng Helm cục bộ

Sau khi lấy repository values ở revision cần kiểm tra, có thể render:

~~~powershell
helm template hello-multi-dev hello-world --repo https://helm.github.io/examples --version 0.1.0 --namespace hello-multi-dev --skip-tests -f ./runtime-values/helm/hello-world/common.yaml -f ./runtime-values/environments/dev/hello-world.yaml
~~~

Hai đường dẫn `-f` trên là file local sau khi bạn chuẩn bị checkout. Không truyền nguyên chuỗi `$values/...` vào Helm CLI rồi kỳ vọng Helm tra repository Argo CD; đó là cú pháp được Argo CD giải quyết trước khi gọi Helm.

Để đối chiếu có ý nghĩa, dùng cùng:

- Chart package/version và dependencies.
- Git values revision, nội dung file và thứ tự file.
- Release name, namespace cùng các tham số render.
- Phiên bản Helm và ngữ cảnh API phù hợp nếu chart có nhánh theo capabilities.

Đầu ra cục bộ có thể giúp kiểm tra Deployment dùng hai replica và Service có port `8080` trong bài. Xem [template Deployment của chart](https://github.com/helm/examples/blob/main/charts/hello-world/templates/deployment.yaml) để hiểu các values được sử dụng.

Render không cài release và chưa xác nhận image kéo được hoặc Pod phục vụ thành công. Argo CD vẫn cần kiểm tra quyền, apply và theo dõi workload ở những bước sau.

Không dùng `helm upgrade` để kiểm chứng trên cùng tài nguyên mà Application Argo CD đang quản lý. Đọc desired manifests và diff là bước phù hợp trước khi sync.

## 13. Tạo Application từ manifest đầy đủ

Sau khi file Application và hai nguồn đã chuẩn bị:

~~~powershell
argocd app create hello-multi-dev --file ./applications/hello-multi-dev.yaml
~~~

Lệnh tạo Application là một thao tác thay đổi cấu hình Argo CD; chỉ thực hiện trong phạm vi lab đã chuẩn bị. Với Application do Git, ApplicationSet hoặc Application cha quản lý, cập nhật ở đúng nguồn thay vì tạo một đối tượng cạnh tranh.

Multi-source nên được biểu diễn bằng manifest đầy đủ. Những flag đơn nguồn như `--repo` và `--path` không mô tả đầy đủ hai source của bài. Xem [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/) và hướng dẫn multiple sources.

Tiếp tục quan sát:

~~~powershell
argocd app get hello-multi-dev
argocd app manifests hello-multi-dev
argocd app diff hello-multi-dev
~~~

Kiểm tra manifest thật trước khi sync:

- Deployment mong muốn có replicas `2`.
- Tên được tạo phù hợp `fullnameOverride`.
- Image đã thay placeholder và đúng ý định.
- Service dùng port `8080`, targetPort phù hợp container.
- Không có resource lạ do source values bị thêm `path`.
- Không có warning về nhiều source tạo cùng identity ngoài ý định.

`argocd app manifests` cho biết manifests đã render, không phải bảng values hợp nhất hay bản sao của live state. Xem [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

## 14. Hiểu đúng source chỉ cung cấp values và resource trùng

Hai trường hợp cần phân biệt:

**Git chỉ cung cấp values.** Source có `ref`, không có `path` và các file được tham chiếu bằng `$values/...`. Nó không tạo một ConfigMap tương ứng với file values.

**Git đồng thời tạo resource.** Source có `path` trỏ thư mục manifests. Argo CD sinh tài nguyên của nguồn này và kết hợp với tài nguyên từ chart.

Nếu hai source tạo cùng group, kind, namespace và name, tài nguyên từ source đứng sau được chọn và Argo CD báo `RepeatedResourceWarning`. Đây là chọn resource khi kết hợp nguồn, khác với merge values cho Helm. Không kỳ vọng Argo CD tự strategic merge hai Deployment trùng tên.

Ví dụ một source Git bổ sung Deployment cùng tên chart để override toàn bộ resource cần được thiết kế và review rõ. Với nhu cầu chỉ đổi replica hoặc image đã được chart hỗ trợ, values thường diễn đạt ý định dễ theo dõi hơn.

Một lần sync của Application xét bộ tài nguyên kết hợp. Source chỉ cung cấp values không phải một bước sync riêng cần chạy trước source Helm.

## 15. Điều tra lỗi theo nguồn và giai đoạn

| Quan sát | Khả năng cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Không nhận `sources` hoặc `ref` | CRD/server không phù hợp | Kiểm tra phiên bản và schema đã cài |
| File values không tìm thấy | Ref sai, path sai hoặc file không có ở revision | Tính từ gốc Git source, xem đúng commit |
| Sửa `path` Git nhưng file vẫn không tìm thấy | Nhầm path sinh resource với gốc biến ref | Sửa đường dẫn `$values/...` từ gốc repository |
| Không phân giải `$values` | Chưa có `ref: values` hoặc tên không khớp | Đối chiếu alias và vị trí biến ở đầu đường dẫn |
| Chart tải được, Git values báo auth | Credential Git chưa đúng | Kiểm tra source Git riêng và quyền read |
| Git values đọc được, chart không tải được | Repo/package URL, version hoặc auth chart | Kiểm tra index và package của source Helm |
| Project từ chối một source | Thiếu URL trong sourceRepos | Cập nhật đúng chính sách nguồn được phép |
| Values file đổi nhưng desired không đổi | Override cao hơn hoặc chart không dùng khóa | Xem parameters, valuesObject và template |
| Desired đúng nhưng live vẫn cũ | Chưa sync hoặc operation lỗi | Xem diff, operation và quyền apply |
| File values bị coi là resource | Source values có path ngoài ý định | Bỏ path nếu nguồn chỉ cung cấp values |
| Có RepeatedResourceWarning | Nhiều nguồn sinh cùng resource identity | Xác minh thứ tự và ý định, không coi là merge values |
| Pod ImagePullBackOff | Image reference hoặc quyền kéo image | Điều tra workload, không sửa Git credential một cách máy móc |

Một file values thiếu có thể được bỏ qua nếu bật `ignoreMissingValueFiles`. Với file dev bắt buộc của bài, để thiếu file làm render thất bại giúp phát hiện lỗi. Chỉ bật bỏ qua khi đó là override tùy chọn đã được thiết kế.

Nếu cần hard refresh để đọc lại nguồn, kiểm tra chính sách auto-sync trước. Application đang tự động triển khai có thể sync khi kết quả so sánh mới phát hiện diff. Bài sử dụng manifest chưa bật auto-sync để xem trước.

Không dán credential hoặc values chứa bí mật vào báo cáo lỗi. Các output manifests, thông báo và file values cần được xử lý theo phạm vi chia sẻ phù hợp.

## 16. Bài thực hành và kiểm tra hoàn thành

Thực hiện trên repository và namespace lab:

1. Đọc metadata cùng values của chart đã chọn, xác nhận version.
2. Tạo file common và dev trong Git values, thay image placeholder.
3. Cấu hình project, credential Git nếu cần và namespace đích.
4. Tạo Application có hai source như mẫu, chưa bật auto-sync.
5. Kiểm tra desired manifests theo bảng dự đoán.
6. Đổi riêng replica trong file dev, commit rồi quan sát thay đổi khi Git source theo branch.
7. Pin source values vào một commit đã kiểm chứng và ghi lại bộ chart/version/commit.
8. Chỉ sync sau khi diff đúng phạm vi và image phù hợp.

Thử nghiệm một lỗi có kiểm soát: viết sai tên ref hoặc một đoạn đường dẫn values ở nhánh lab, đọc thông báo rồi khôi phục. Không cần thay quyền của repository thật để chứng minh cơ chế.

Bạn cần giải thích được:

- Vì sao chart ngoài và values riêng cần hai source?
- `targetRevision` có ý nghĩa gì ở từng source?
- `$values` trỏ vào đâu và vì sao không phải biến môi trường?
- Khi nào cần bỏ `path` ở source Git?
- Vì sao hai source có thể dùng credential khác nhau?
- Thứ tự valueFiles khác thứ tự sources như thế nào?
- Cần giữ những reference nào để rollback có kiểm chứng?

Mẫu kết quả bàn giao:

~~~text
Application:
Argo CD server/CRD compatibility:
Chart repository/name/version:
Values repository/ref alias:
Resolved values commit:
Ordered valueFiles:
Effective overrides:
Project and destination:
Credential owners:
Expected rendered resources:
Validation result:
~~~

Bài thực hành đạt yêu cầu khi bạn tái tạo được manifests từ chart đã chọn và đúng commit values, giải thích được mọi file đầu vào và xác định chính xác nguồn cần sửa khi có thay đổi môi trường.
