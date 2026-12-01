# Cấu hình source với repoURL, path, chart và targetRevision

Phần `spec.source` cho Argo CD biết cần lấy cấu hình ở đâu, chọn phiên bản nào và đọc phần nội dung nào để tạo desired manifests. Bốn trường `repoURL`, `path`, `chart` và `targetRevision` cần được hiểu cùng loại nguồn. Một giá trị đúng trong nguồn Git có thể sai khi dùng cho Helm repository.

Bài học hướng dẫn đọc và viết source cho manifest, Kustomize, chart trong Git và chart từ repository Helm. Phần cuối giới thiệu khác biệt với OCI và thực hành chọn nguồn bằng ConfigMap trước khi sync.

Các URL nội bộ là dữ liệu minh họa. Thay bằng repository, registry và revision thực tế mà môi trường Argo CD có quyền truy cập.

## 1. Source là địa chỉ đầu vào của desired state

Có thể tách việc chọn nguồn thành bốn câu hỏi:

~~~mermaid
flowchart LR
    A["repoURL: lấy nội dung ở đâu?"] --> B["targetRevision: chọn phiên bản nào?"]
    B --> C["path hoặc chart: chọn phần nào?"]
    C --> D["Công cụ đọc/render: directory, Helm, Kustomize"]
    D --> E["Desired Kubernetes manifests"]
    E --> F["So sánh với live cluster"]
~~~

Source không chỉ đến code ứng dụng một cách mặc định. Nó cần cung cấp manifests hoặc đầu vào tạo manifests. Repository chứa mã nguồn nhưng không có cấu hình triển khai phù hợp sẽ không tự được Argo CD build thành container image.

Ví dụ repository code `orders-api.git` và repository triển khai `runtime-config.git` có thể tách nhau. CI tạo image từ code; Application đọc cấu hình mô tả image cùng các tài nguyên cần chạy.

`source` cũng không quyết định nơi tài nguyên được triển khai. Thông tin đích nằm ở `spec.destination`. Quyền và chính sách project là những lớp riêng.

## 2. Vai trò của bốn trường

| Trường | Câu hỏi | Điểm cần lưu ý |
| --- | --- | --- |
| `repoURL` | Nguồn nào cung cấp nội dung? | URL và loại nguồn cần đúng với cơ chế tải |
| `targetRevision` | Chọn phiên bản nào của nguồn đó? | Có thể là Git ref, chart version hoặc tag/digest OCI |
| `path` | Chọn thư mục nào trong nội dung? | Thường dùng với Git; OCI trực tiếp có ngữ nghĩa sau giải nén |
| `chart` | Chọn chart nào từ Helm repository? | Không dùng để chỉ chart nằm trong Git |

Các trường và cách dùng cơ bản nằm trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ cùng chuỗi `1.4.2`:

- Trong nguồn Git, đó có thể là tên tag hoặc ref Git.
- Trong nguồn Helm repository, đó là phiên bản chart.
- Trong nguồn OCI trực tiếp, đó có thể là tag artifact.

Không giải thích `targetRevision` bằng cách nhìn một mình giá trị. Phải đọc `repoURL`, `chart` và cơ chế nguồn đi kèm.

## 3. Nguồn Git chứa manifest thông thường

Giả sử repository:

~~~text
runtime-config/
├── apps/
│   └── orders/
│       ├── dev/
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── prod/
│           ├── deployment.yaml
│           └── service.yaml
└── applications/
    └── orders-dev.yaml
~~~

Application mẫu:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/dev
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Source chọn nội dung của branch `main` tại thư mục `apps/orders/dev`. `path` tính từ gốc repository đã được lấy tại revision đó, không tính từ nơi đặt file Application trên máy cá nhân.

Không đặt `path: apps/orders/dev/deployment.yaml` để chọn một file đơn. Source Git dùng path đến thư mục đầu vào. Nếu cần giới hạn file cho directory source, dùng cấu hình include/exclude phù hợp hoặc tổ chức lại thư mục.

Ví dụ chưa bật auto-sync. Namespace đích, project và quyền truy cập repository cần được chuẩn bị riêng trước khi sync.

## 4. repoURL cần là URL tải nguồn phù hợp

Với Git, dùng URL clone của repository, chẳng hạn:

~~~text
https://git.example.com/teams/orders/runtime-config.git
ssh://git@git.example.com/teams/orders/runtime-config.git
~~~

Không dùng URL xem một thư mục trong trình duyệt:

~~~text
https://git.example.com/teams/orders/runtime-config/-/tree/main/apps/orders/dev
~~~

URL trình duyệt đã trộn repository, ref và thư mục vào một địa chỉ giao diện web. Trong Application, tách chúng thành `repoURL`, `targetRevision` và `path`.

`repoURL` không phải thư mục local của người dùng, tên Secret credential hoặc địa chỉ Kubernetes API. Repo-server cần truy cập được URL bằng mạng và identity của môi trường Argo CD.

Một số Git host yêu cầu hậu tố `.git` và không chấp nhận cách dựa vào redirect như người dùng mở trang web. Kiểm tra URL canonical của provider. Cấu hình credential và trust được mô tả tại [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Không đặt token hoặc mật khẩu trực tiếp trong URL. URL có thể xuất hiện trong Git, UI và thông báo lỗi. Sử dụng repository Secret hoặc cơ chế credential được quản lý.

## 5. path chọn đúng phạm vi cấu hình

Một path quá rộng có thể đưa nhiều tài nguyên ngoài ý định vào Application. Một path quá hẹp hoặc không đúng revision có thể không có đầu vào cần thiết.

Các lựa chọn:

| Path | Ý nghĩa trong ví dụ | Cần đánh giá |
| --- | --- | --- |
| `apps/orders/dev` | Bộ manifest dev | Phạm vi mong muốn của Application dev |
| `apps/orders` | Thư mục cha có dev và prod | Không tự hiểu phải chọn dev |
| `.` | Gốc repository | Có thể chứa dữ liệu không phải manifests hoặc nhiều ứng dụng |
| `applications` | Các đối tượng Application | Có thể tạo mô hình quản lý Application khác, không phải workload orders trực tiếp |

Directory source mặc định đọc file ở thư mục đã chọn, không tự đệ quy xuống mọi thư mục con. Có thể bật `directory.recurse`, nhưng chỉ dùng khi tất cả file được đưa vào đúng phạm vi mong muốn. Xem [Directory source](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Ví dụ nếu bật recurse tại `apps/orders`, cả dev và prod có thể bị đọc. Đó không phải cách triển khai riêng một môi trường, và có thể tạo resource trùng identity.

Git path có phân biệt chữ hoa/thường theo nội dung repository và môi trường render. Đường dẫn có vẻ chạy được trên filesystem Windows không bảo đảm cùng cách viết sẽ tồn tại trong checkout của repo-server.

Đổi `path` sau khi Application đã quản lý tài nguyên là thay đổi nguồn desired. Những resource cũ không còn trong kết quả mới có thể trở thành đối tượng cần prune. Đọc diff trước khi sync thay vì xem đổi path như thao tác điều hướng UI.

## 6. targetRevision của Git: branch, tag và commit

Với nguồn Git:

~~~yaml
targetRevision: main
~~~

Argo CD theo đầu branch tương ứng. Commit mới trên branch có thể làm desired manifests thay đổi.

Có thể chọn tag:

~~~yaml
targetRevision: v1.4.2
~~~

Hoặc khóa commit cụ thể:

~~~yaml
targetRevision: REPLACE_WITH_VERIFIED_FULL_COMMIT_SHA
~~~

Mẫu commit chứa placeholder cần thay bằng SHA thực tế. Full commit cho biết nội dung rõ hơn branch; khả năng fetch và lưu giữ nguồn vẫn cần được bảo đảm.

| Lựa chọn | Khi nguồn thay đổi | Điều cần ghi nhận |
| --- | --- | --- |
| Branch | Đầu branch tiến đến commit mới | Commit đã resolve và triển khai |
| Tag | Có thể thay đổi nếu provider cho di chuyển tag | Commit thật cùng chính sách giữ tag |
| Commit SHA | Ref chọn nội dung cụ thể | Repository, SHA và những đầu vào ngoài commit |
| Khoảng phiên bản Git được hỗ trợ | Có thể chọn tag phù hợp mới hơn | Tag/commit thực tế đã chọn |

Cách theo dõi và pin revision được trình bày trong [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Không dùng `latest` với kỳ vọng nó luôn có ngữ nghĩa đặc biệt trên Git. Nếu repository không có ref phù hợp, resolve sẽ lỗi. Khi branch và tag trùng tên, tránh cấu hình mơ hồ bằng reference rõ ràng phù hợp chính sách.

Pin Git commit không khóa mọi thứ. Parameter override, remote base, image tag thay đổi được hoặc tooling render khác có thể ảnh hưởng kết quả. Hồ sơ triển khai nên ghi cả đầu vào ngoài Git khi có.

## 7. Chart nằm trong Git: vẫn dùng path và Git revision

Repository chứa chart:

~~~text
runtime-config/
└── charts/
    └── orders/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-dev.yaml
        └── templates/
            └── deployment.yaml
~~~

Source:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: charts/orders
  helm:
    releaseName: orders
    valueFiles:
      - values-dev.yaml
~~~

Đây là chart được lấy từ Git:

- `repoURL` trỏ Git repository.
- `path` trỏ thư mục có `Chart.yaml`.
- `targetRevision` chọn Git ref.
- Không đặt `chart: orders`.

Trường `version` trong `Chart.yaml` là metadata chart, không tự thay thế Git revision mà Application đang theo. Nếu sửa template nhưng giữ version chart, commit Git vẫn có thể tạo desired mới.

`helm` cấu hình tham số render. Ví dụ file values trong source trên được chọn từ thư mục chart. Không coi `valueFiles` là danh sách Kubernetes manifests sẽ apply riêng.

Argo CD dùng Helm để render chart rồi quản lý tài nguyên bằng vòng đời của Application. Nó không biến cấu hình này thành một pipeline `helm install` độc lập.

## 8. Chart từ Helm repository: dùng chart và chart version

Với chart đã được đóng gói trong Helm repository, cấu hình nguồn khác:

~~~yaml
source:
  repoURL: https://charts.example.com/platform
  chart: orders
  targetRevision: "1.4.2"
  helm:
    releaseName: orders
    valuesObject:
      replicaCount: 2
~~~

`https://charts.example.com/platform` là endpoint minh họa; cần thay bằng Helm repository thật chứa chart và version đó.

Ở đây:

- `repoURL` chọn repository phân phối chart.
- `chart` chọn tên chart.
- `targetRevision` chọn phiên bản package.
- Không dùng `path` để tìm thư mục chart như nguồn Git.

Không thay `repoURL` bằng URL trang GitHub của mã nguồn chart nếu Application đang dùng dạng Helm repository. Cũng không đặt URL file `values.yaml` vào `repoURL` rồi kỳ vọng Argo CD suy ra chart.

Đối chiếu metadata và values của version đã chọn trước khi thêm override. Các khóa như `replicaCount` chỉ có ý nghĩa nếu chart thật sử dụng chúng. Xem [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Chart version, `appVersion` và image version là ba giá trị khác nhau. `targetRevision: "1.4.2"` không tự yêu cầu container image tag `1.4.2`.

Nếu dùng version range, việc xuất hiện version mới phù hợp có thể làm desired thay đổi. Chọn chính sách phát hành rõ ràng, đặc biệt trước khi bật auto-sync.

## 9. Kustomize: path phải trỏ điểm build

Ví dụ:

~~~text
apps/orders/
├── base/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
~~~

Source dev:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: apps/orders/overlays/dev
~~~

`path` chọn Kustomization của overlay dev. Nó không cần liệt kê từng file base. Kustomize đọc những resources, patches và components được điểm build này tham chiếu.

Nếu Application trỏ vào `base`, nó build base. Không có cơ chế tự nhìn tên Application `orders-dev` rồi tìm overlay dev thay bạn.

Tool có thể được phát hiện từ nội dung thư mục. Nếu có cấu hình Kustomize override trong Application, cần tính thêm các giá trị đó khi so sánh local build với desired manifests.

Đổi path từ dev sang prod trong cùng Application có thể đổi namespace khai báo, image và danh tính resource. Việc đó cần được review như thay đổi triển khai, kể cả khi destination trong Application vẫn chưa đổi.

## 10. Hiểu tool detection và cấu hình rõ công cụ

Khi công cụ được cấu hình rõ trong source, Argo CD sử dụng công cụ đó theo cơ chế hỗ trợ. Nếu không, nó có thể phát hiện Helm từ `Chart.yaml`, Kustomize từ file Kustomization tương ứng, hoặc dùng directory khi không có dấu hiệu công cụ khác. Xem [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

Ví dụ directory thuần:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: manifests/dev
  directory:
    recurse: false
~~~

Không ép `directory` cho một thư mục thực sự chứa template Helm cần render. Những chuỗi template chưa render không trở thành Kubernetes YAML hợp lệ chỉ vì phần mở rộng file là `.yaml`.

Tương tự, không bật nhiều lựa chọn công cụ khác nhau trong source rồi mong Argo CD chạy chúng nối tiếp theo thứ tự viết YAML. Nếu cần một chuỗi render tùy biến, đó là thiết kế cần được khai báo và kiểm tra riêng.

Giữ điểm nguồn có một mục đích rõ ràng: directory manifests, Kustomize build target hoặc chart root. Trộn `Chart.yaml`, `kustomization.yaml` và YAML dữ liệu không phải resource trong cùng thư mục khiến việc phát hiện và review khó hiểu.

## 11. Đối chiếu nhanh các dạng source

| Dạng nguồn | repoURL | path | chart | targetRevision |
| --- | --- | --- | --- | --- |
| Git, manifest thuần | URL clone Git | Thư mục manifests | Bỏ | Git ref/commit |
| Git, Kustomize | URL clone Git | Thư mục Kustomization | Bỏ | Git ref/commit |
| Git, Helm chart | URL clone Git | Thư mục Chart.yaml | Bỏ | Git ref/commit |
| Helm repository | Endpoint repository | Bỏ trong mẫu này | Tên chart | Chart version/range |
| Helm chart qua OCI theo nguồn Helm | Registry và đường dẫn repository theo cấu hình Helm | Bỏ trong mẫu chart | Tên chart | Chart version |
| OCI trực tiếp | URL bắt đầu bằng oci:// đến artifact | Thư mục sau giải nén | Bỏ | Tag/digest artifact |

Bảng mô tả từng dạng cấu hình; không ghép ngẫu nhiên một ô từ cột nguồn này sang dạng khác.

Với Helm OCI theo giao diện Helm, URL Application thường bỏ tiền tố `oci://`, còn repository credential dùng `type: helm` và bật OCI khi cấu hình tương ứng. Ví dụ:

~~~yaml
source:
  repoURL: registry.example.com/charts
  chart: orders
  targetRevision: "1.4.2"
~~~

Với nguồn OCI trực tiếp trên phiên bản Argo CD hỗ trợ:

~~~yaml
source:
  repoURL: oci://registry.example.com/bundles/orders-runtime
  targetRevision: "2026.11.30"
  path: .
~~~

`path` ở dạng này chọn nội dung sau giải nén, không phải thư mục Git. Artifact phải đáp ứng định dạng và giới hạn của nguồn OCI. Không dùng một container image chạy ứng dụng bất kỳ như thể nó là gói manifests. Xem [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Hỗ trợ Helm OCI và hỗ trợ nguồn OCI trực tiếp là hai khả năng cần đối chiếu phiên bản riêng. Khi viết runbook, ghi rõ đang dùng đường nguồn nào.

## 12. Quyền truy cập, project và destination không nằm trong URL

Một source đúng về cú pháp còn cần các điều kiện:

1. Repo-server truy cập mạng đến nguồn.
2. Trust TLS hoặc SSH host key phù hợp.
3. Credential có quyền đọc nội dung cần thiết.
4. Project cho phép nguồn và đích tương ứng.
5. Nguồn tại revision đã chọn có nội dung render hợp lệ.

Repository kết nối thành công chưa chứng minh path và revision đúng. Project cho phép URL cũng không tự tạo credential Git.

Nguồn private nên có identity chỉ đọc đúng phạm vi cần thiết. CI có thể dùng identity push khác với repo-server. Không đưa quyền ghi lên repository chỉ vì Application cần đọc manifests.

Nếu source có dependency như Git submodule, remote base hoặc chart dependency, cần kiểm tra quyền và mạng của cả chuỗi tải. Một URL chính hợp lệ không mở quyền cho mọi dependency.

Destination quy định cluster và namespace đích. Không sửa repoURL để giải quyết một lỗi Kubernetes permission khi manifests đã được tạo đúng. Hãy phân loại lỗi theo bước tải, resolve, render hoặc apply.

## 13. Nhiều nguồn là cấu trúc khác với source đơn

Nếu cần chart từ bên ngoài và values ở Git riêng, dùng `spec.sources` với ref liên quan. Không thêm source thứ hai vào trong một object `spec.source`.

Dạng khái quát:

~~~yaml
spec:
  sources:
    - repoURL: https://charts.example.com/platform
      chart: orders
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/environments/dev/orders.yaml

    - repoURL: https://git.example.com/platform/runtime-values.git
      targetRevision: main
      ref: values
~~~

Ví dụ endpoint và tên chart là minh họa. `$values` trỏ gốc repository có `ref: values`, không phải biến môi trường shell.

Khi khai báo `sources`, Argo CD bỏ qua `source` đơn. Source Git chỉ cung cấp values không cần `path` để sinh thêm manifests. Các quy tắc được mô tả trong [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Bài tập chính tiếp tục dùng một source để dễ quan sát bốn trường. Khi chuyển sang nhiều source, mỗi source có revision riêng và cần ghi lại đầy đủ bộ đầu vào.

## 14. Bài thực hành: chọn đúng path và revision

Chuẩn bị repository lab:

~~~text
source-lab/
├── manifests/
│   ├── dev/
│   │   └── configmap.yaml
│   └── prod/
│       └── configmap.yaml
└── applications/
    └── source-lab-dev.yaml
~~~

`manifests/dev/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: source-selection
data:
  ENVIRONMENT: dev
  RELEASE_MARKER: version-1
~~~

`manifests/prod/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: source-selection
data:
  ENVIRONMENT: prod
  RELEASE_MARKER: version-1
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-lab-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/source-lab.git
    targetRevision: main
    path: manifests/dev
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: source-lab-dev
~~~

Thay URL, chuẩn bị namespace, project và quyền đọc nguồn. Application chưa bật auto-sync. Hai file môi trường ở hai thư mục nên chỉ `manifests/dev` được chọn trong source này.

Sau khi tạo Application trong lab:

~~~powershell
argocd app get source-lab-dev --refresh
argocd app manifests source-lab-dev
argocd app diff source-lab-dev
~~~

Kiểm tra desired ConfigMap có `ENVIRONMENT: dev`. Chưa cần sync để biết source đã chọn đúng nội dung.

Ở một nhánh thử nghiệm, đổi path sang `manifests/prod` rồi quan sát desired trước khi apply. Khôi phục source dev sau khi đã hiểu tác động; không sync nhầm cấu hình prod vào namespace dev.

## 15. Thử branch tracking và commit pin

Tại commit đầu A, dev có `RELEASE_MARKER: version-1`. Tạo commit B đổi dev thành `version-2`.

Với `targetRevision: main` và branch đã trỏ B, refresh rồi kiểm tra desired. Ghi commit đã resolve, không chỉ ghi chữ main.

Sau đó cập nhật Application trong nguồn quản lý về commit A thật:

~~~yaml
targetRevision: REPLACE_WITH_VERIFIED_COMMIT_A
~~~

Refresh và xem desired marker trở lại version-1. Điều này minh họa source đang chọn nội dung nào; nó chưa chứng minh live ConfigMap đã đổi lại nếu chưa sync.

Các câu hỏi cần trả lời:

- Vì sao đổi file trên main không ảnh hưởng Application đã pin A?
- Vì sao hard refresh không tự thay A thành B trong spec?
- Vì sao marker của desired và marker live có thể khác nhau?
- Khi nào một lần sync có thể xóa resource không còn ở path mới?

Không thêm một parameter override hoặc dependency từ xa vào bài thử này, để kết quả tập trung vào path và revision.

Nếu Application do ApplicationSet hoặc Application cha quản lý, sửa targetRevision tại nguồn sinh nó. Thay đổi trực tiếp có thể bị ghi lại và làm kết quả quan sát khó hiểu.

## 16. Điều tra lỗi source theo từng giai đoạn

| Quan sát | Lớp cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Repository không kết nối được | URL, mạng, auth, trust | Kiểm tra URL clone và identity repo-server |
| Repository đọc được nhưng revision lỗi | Ref/version không tồn tại | Xem đúng source và ý nghĩa targetRevision |
| App path không tồn tại | Path sai hoặc revision có cấu trúc khác | Xem thư mục tại đúng commit |
| Chart không tìm thấy | Sai chart hoặc repository Helm | Đối chiếu index/package và chart version |
| Helm chart trong Git không render đúng | Nhầm chart với path hoặc công cụ bị ép | Bỏ chart ở source Git, kiểm tra chart root |
| File values bị đọc như resource | Directory source trỏ quá rộng | Chọn đúng công cụ và phạm vi file |
| Desired thiếu tài nguyên trong thư mục con | Directory chưa recurse hoặc chọn sai path | Đánh giá cấu trúc trước khi bật recurse |
| Desired đúng nhưng sync bị từ chối | Project/Kubernetes quyền hoặc validation | Đọc lỗi apply thay vì tiếp tục sửa source |
| Desired không đổi dù main có commit mới | Pin revision, khác repo/path hoặc cache cần kiểm tra | Xác nhận source thật và commit resolved |
| Live không đổi sau refresh | Chưa sync hoặc policy không yêu cầu sync | Xem operation và diff |
| Pod lỗi kéo image | Runtime/image credential | Điều tra workload, không nhầm với Git auth |

Một lần source lỗi có thể làm comparison không có dữ liệu mới đáng tin. Không diễn giải việc UI còn hiển thị revision cũ thành bằng chứng nguồn hiện tại đã đọc thành công.

Không sửa nhiều trường cùng lúc khi chưa hiểu lỗi. Giữ repoURL đúng, kiểm tra revision, sau đó path/chart và renderer giúp xác định bước sai.

## 17. Checklist bàn giao một cấu hình source

Trước khi đồng bộ, xác nhận:

- URL trỏ đúng loại nguồn và không chứa bí mật.
- Path hoặc chart được chọn theo cơ chế nguồn.
- Revision có ý nghĩa đúng và đã xác minh tồn tại.
- Công cụ render cùng tham số phù hợp nội dung.
- Desired manifests chứa đúng resource và namespace.
- Quyền truy cập nguồn, project và quyền triển khai đã sẵn sàng.
- Policy tự động và tác động prune được hiểu khi đổi nguồn.
- Có reference đủ rõ để tái tạo hoặc quay lại cấu hình đã biết.

Mẫu ghi nhận:

~~~text
Application:
Source kind:
Repository/registry URL:
Requested revision:
Resolved commit/version/digest:
Path or chart:
Render tool and relevant options:
Dependency references:
Destination:
Credential owner:
Expected resource summary:
Validation result:
~~~

Bạn hoàn thành bài khi đọc một source có thể giải thích được nội dung sẽ được lấy, phiên bản được chọn, thư mục hoặc chart cần render và cách chứng minh desired manifests đúng trước khi triển khai.
