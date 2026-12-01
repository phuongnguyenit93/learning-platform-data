# Ghim chart, image và nguồn phụ thuộc để tái lập phiên bản triển khai

Ghim Git commit là một bước quan trọng của GitOps, nhưng chưa đủ nếu commit đó vẫn tham chiếu chart, image hoặc remote base có thể thay đổi. Cùng một Application và cùng một Git revision vẫn có thể render hoặc chạy khác trước khi một đầu vào bên ngoài đổi.

Để tái lập một phiên bản triển khai, cần biết đầy đủ bộ đầu vào: source revision, chart và dependency, values/overrides, image artifact, công cụ render và các thông tin target có ảnh hưởng tới render. Sau đó phải bảo đảm những đầu vào đó còn truy cập được khi cần phục hồi.

Trong Argo CD, mục tiêu là tái lập trạng thái mong muốn và artifact đã được chấp thuận. Điều này không đồng nghĩa mọi hành vi runtime hoặc dữ liệu ứng dụng đều có thể quay lại chỉ bằng cách chọn một Git commit cũ.

## 1. Bốn mức tái lập cần phân biệt

| Mức | Câu hỏi |
|---|---|
| Định danh source | Có lấy lại đúng nội dung nguồn đã chọn không? |
| Render | Với cùng đầu vào và công cụ, có sinh cùng manifest có ý nghĩa không? |
| Artifact runtime | Các image và artifact tải về có đúng nội dung đã chấp thuận không? |
| Hành vi hệ thống | Workload, dữ liệu, hạ tầng và dịch vụ phụ thuộc có hành vi tương ứng không? |

Ví dụ:

~~~text
Git commit cố định
    → chart version cố định nhưng package bị thay
    → manifest khác

Manifest giống nhau
    → image tag bị chuyển sang digest khác
    → container mới chạy code khác

Image digest giống nhau
    → Secret hoặc database schema đã đổi
    → hành vi ứng dụng vẫn có thể khác
~~~

Do đó, “đã pin version” phải chỉ rõ pin cái gì, bằng định danh nào và còn đầu vào nào có thể thay đổi.

## 2. Chuỗi đầu vào của một lần triển khai

~~~mermaid
flowchart TD
    G["Git revision và source path"] --> R["Renderer"]
    C["Chart và chart dependencies"] --> R
    V["Values / parameters / patches"] --> R
    B["Remote bases / plugin input"] --> R
    T["Tool version và render options"] --> R
    K["KubeVersion / API capabilities khi được dùng"] --> R
    R --> M["Manifest mong muốn"]
    M --> I["Image references và runtime artifacts"]
    I --> W["Workload trên target"]
    E["Secrets / data / admission / dịch vụ ngoài"] --> W
~~~

Một hồ sơ release có thể ghi:

~~~yaml
releaseId: payments-2026-12-lab
sources:
  applicationConfigCommit: "<FULL_GIT_COMMIT>"
  valuesCommit: "<FULL_VALUES_COMMIT>"
chart:
  name: payments
  version: "2.8.1"
  packageChecksum: "sha256:<TRUSTED_PACKAGE_CHECKSUM>"
images:
  application: "registry.example.com/payments@sha256:<IMAGE_MANIFEST_OR_INDEX_DIGEST>"
dependencies:
  sharedBaseCommit: "<FULL_BASE_COMMIT>"
render:
  argocdVersion: "<TESTED_ARGOCD_VERSION>"
  helmVersion: "<TESTED_HELM_VERSION>"
  kustomizeVersion: "<TESTED_KUSTOMIZE_VERSION>"
~~~

Đây là hồ sơ tùy thiết kế của đội, không phải schema Application Argo CD có sẵn. Không đặt những field này tùy ý vào CR rồi cho rằng controller sẽ sử dụng chúng.

Placeholder phải được thay bằng định danh thực. Không dùng digest giả làm bằng chứng artifact đã được xác minh.

## 3. Git branch, tag và commit không có cùng tính chất

| Tham chiếu | Điều cần hiểu |
|---|---|
| `main`, `release` | Branch có thể tiến tới commit mới |
| Git tag | Có thể bị thay nếu quy trình/quyền cho phép |
| Commit ID đầy đủ | Định danh nội dung Git cụ thể; vẫn cần giữ object truy cập được |
| Remote base theo branch | Có thể đổi dù root repo commit không đổi |
| Submodule | Cần biết commit được ghi và cách hệ thống fetch được nội dung đó |

Ví dụ nguồn Git:

~~~yaml
source:
  repoURL: https://github.com/example/payments-config.git
  targetRevision: "<FULL_GIT_COMMIT>"
  path: environments/prod/payments
~~~

`targetRevision` ở đây chọn revision của Git repository. Nó không tự pin image mà manifest tham chiếu hoặc package được một plugin tải từ nơi khác.

Nếu một root Application quản lý child Application hoặc ApplicationSet, cần kiểm tra cả revision ở các lớp con. Pin source root không làm các child đang dùng `main` trở thành pinned.

Full commit ID nên được ghi từ repository thực, chẳng hạn:

~~~bash
git rev-parse HEAD
~~~

Không mặc định một tag có chữ `immutable` hoặc một branch được đặt tên theo release là bất biến. Đó là chính sách cần được thực thi, không phải tính chất của tên.

Argo CD khuyến nghị bảo đảm manifest tại Git revision thực sự bất biến, bao gồm các nguồn phụ thuộc. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

## 4. Chart version, appVersion và image version

Ba giá trị thường bị nhầm:

~~~yaml
apiVersion: v2
name: payments
version: 2.8.1
appVersion: "5.4.0"
~~~

| Giá trị | Vai trò |
|---|---|
| `Chart.yaml.version` | Phiên bản package chart |
| `Chart.yaml.appVersion` | Metadata về phiên bản ứng dụng theo tác giả chart |
| Image tag/digest trong output | Artifact container thực sự được manifest yêu cầu |

Đổi `appVersion` không tự bảo đảm image đổi. Nó chỉ ảnh hưởng output tại những nơi template dùng giá trị đó hoặc logic liên quan. Một chart có thể dùng `.Values.image.tag` hoàn toàn độc lập.

Tương tự, pin chart `2.8.1` không bảo đảm image của chart được pin digest. Default values của chart đó vẫn có thể chứa một mutable tag.

Với Helm repository:

~~~yaml
source:
  repoURL: https://charts.example.com
  chart: payments
  targetRevision: "2.8.1"
  helm:
    valueFiles:
      - values-production.yaml
~~~

Ở đây `targetRevision` chọn chart version, không phải Git SHA. Dùng version cụ thể thay cho một range là cách giảm việc resolve sang phiên bản khác.

Nhưng một version cụ thể chỉ đủ mạnh khi repository giữ nguyên package dưới version đó và cơ chế cung cấp được kiểm soát. Nếu publisher thay file `payments-2.8.1.tgz` hoặc index trỏ sang nội dung khác, tên version không tự ngăn việc thay đổi.

Đối với chart nằm trong Git:

~~~yaml
source:
  repoURL: https://github.com/example/payments-deploy.git
  targetRevision: "<FULL_GIT_COMMIT>"
  path: charts/payments
~~~

Ở trường hợp này commit pin source chart trong Git. Các dependencies mà chart tải thêm vẫn cần kiểm soát riêng. [Helm với Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/), [Helm Charts](https://helm.sh/docs/topics/charts/).

## 5. Chọn định danh chart artifact phù hợp

Các lựa chọn có thể gồm:

| Cách cung cấp | Điều cần giữ |
|---|---|
| Chart trong Git | Commit source, dependency đã chọn và toolchain |
| Helm repository quản trị | Version, package checksum/provenance và chính sách không ghi đè |
| Vendored package | Đúng file package được lưu/giữ theo chính sách artifact |
| Native OCI source được hỗ trợ | OCI artifact digest và định dạng layer/path đúng |
| Manifest đã render | Git/artifact chứa output và hồ sơ đầu vào/công cụ để tái tạo |

### Native OCI digest không giống chart version

Với phiên bản Argo CD hỗ trợ native OCI source, tài liệu cho phép `targetRevision` là tag hoặc digest:

~~~yaml
source:
  repoURL: oci://registry.example.com/gitops/payments
  targetRevision: "sha256:<OCI_ARTIFACT_MANIFEST_DIGEST>"
  path: .
~~~

Digest cần là định danh OCI artifact mà registry và source handler dùng, không phải checksum tùy ý của file tar hoặc digest một layer bên trong.

Đối với OCI Helm chart trong native OCI mode, kiểm tra quy tắc path và media type của phiên bản; tài liệu hướng dẫn `path: .` cho chart artifact theo cơ chế đó. [OCI source](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/).

Không trộn hai kiểu cấu hình:

- Native OCI source dùng `oci://` và semantics OCI source.
- Helm OCI repository có cấu hình credential và cú pháp Helm riêng, thường dùng `chart` và chart version.

Không tự thêm field `helm.digest` hoặc đưa chuỗi digest vào vị trí chỉ hỗ trợ version rồi gọi đó là đã pin. Nếu cần pin chart digest, chọn một cơ chế source thực sự hỗ trợ và kiểm thử đúng release.

### Checksum, digest và chữ ký trả lời các câu hỏi khác nhau

- Digest/checksum định danh nội dung.
- Chữ ký/provenance hỗ trợ xác minh nguồn gốc và tính toàn vẹn theo trust policy.
- Chính sách registry quyết định nội dung có bị ghi đè hoặc xóa không.
- Retention quyết định sau này có lấy lại artifact không.

Pin nhầm artifact độc hại vẫn tái lập đúng artifact độc hại đó. Pinning không thay thế review, xác minh nguồn và cập nhật lỗ hổng.

## 6. Helm dependencies: lock lựa chọn, giữ cả nội dung

Ví dụ `Chart.yaml`:

~~~yaml
apiVersion: v2
name: payments-stack
version: 1.0.0
dependencies:
  - name: shared-service
    version: "1.4.2"
    repository: https://charts.example.com
~~~

Một range như `~1.4` cho phép resolver chọn nhiều patch version phù hợp trong các lần cập nhật khác nhau. Có thể dùng range tại bước chủ động chọn phiên bản, nhưng release phải ghi lại lựa chọn đã được resolve.

### dependency update và dependency build

Với luồng Helm tương ứng:

~~~bash
helm dependency update ./charts/payments-stack
~~~

Lệnh update resolve dependencies và ghi lock theo kết quả. Đây là thao tác thay đầu vào release, cần review.

Khi tái dựng từ lock:

~~~bash
helm dependency build ./charts/payments-stack
~~~

Build dùng lock đã có để tái dựng dependencies. Nếu không có lock, Helm có thể rơi về hành vi update; không được coi một lệnh build luôn đồng nghĩa đã khóa. Pipeline có thể bắt buộc lock tồn tại khi chart có dependencies. [dependency update](https://helm.sh/docs/helm/helm_dependency_update/), [dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

### Chart.lock.digest không phải checksum mọi file tgz

Trong Helm `v3.19.0` được đối chiếu, digest của lock được tính từ metadata requirement và danh sách dependency đã resolve. Nó không phải bằng chứng checksum nội dung của từng package tải về.

Vì vậy:

~~~text
Chart.lock vẫn chọn shared-service 1.4.2
    +
package 1.4.2 ở repository bị thay
    ≠
đã chứng minh nhận đúng bytes package cũ
~~~

Đối chiếu implementation theo tool đang dùng. [Helm dependency manager v3.19.0](https://github.com/helm/helm/blob/v3.19.0/pkg/downloader/manager.go), [HashReq](https://github.com/helm/helm/blob/v3.19.0/internal/resolver/resolver.go).

Các cách củng cố:

- Registry/repository nội bộ không cho thay artifact đã phát hành.
- Giữ package đã được kiểm chứng và checksum theo chính sách.
- Vendor dependencies có kiểm soát nếu phù hợp kích thước/quy trình.
- Đóng gói release artifact hoàn chỉnh và giữ digest/provenance.
- Xác minh checksum từ nguồn tin cậy, không chỉ tính checksum sau khi tải rồi chấp nhận mọi nội dung.

Không chạy update dependencies ngầm ở mọi lần render nếu mục tiêu là tái lập release đã duyệt. Dùng tool/version phù hợp với Argo CD runtime; ví dụ/implementation Helm 3 không nên bị mặc định là mô tả mọi thay đổi của Helm 4.

## 7. Pin image bằng digest và kiểm tra output thật

Image tag là một tên tham chiếu. Registry có thể đổi tag sang nội dung khác nếu chính sách cho phép.

~~~yaml
image: registry.example.com/payments:stable
~~~

Ngay cả tag có dạng `5.4.0` cũng không tự bất biến. Muốn định danh artifact theo nội dung:

~~~yaml
image: registry.example.com/payments@sha256:<REAL_MANIFEST_OR_INDEX_DIGEST>
~~~

Dùng digest registry trả cho manifest/index phù hợp. Không dùng Docker local image ID hoặc checksum của một layer thay thế tùy ý.

### imagePullPolicy không làm tag bất biến

- `Always` khiến kubelet thực hiện quy trình resolve/pull theo chính sách; không khóa tag vào artifact cũ.
- `IfNotPresent` có thể dùng cache trên Node theo semantics của nó; không làm mutable tag có một nội dung chung trên mọi Node.
- Đổi nội dung phía sau tag không tự sửa Pod template của Deployment để tạo rollout mới.
- Các Pod được khởi động ở thời điểm khác nhau có thể dùng nội dung khác nếu đầu vào vẫn mutable.

Pin digest giúp yêu cầu artifact rõ ràng. Vẫn cần registry truy cập được và image tồn tại. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/).

### Kiểm tra mọi container, không chỉ container chính

Trong output, xem:

- Container chính và sidecar.
- Init container.
- Job/hook/migration.
- Operator hoặc custom resource có field image riêng.
- Image được admission inject.
- Script lúc startup tải thêm binary/artifact từ URL khác.

Nếu chỉ pin image chính nhưng migration Job dùng `latest`, release chưa được định danh đầy đủ.

### Multi-architecture

Một digest có thể định danh image index chứa các manifest cho nhiều platform. Các Node amd64 và arm64 có thể nhận manifest platform khác nhau dưới cùng index đã pin; đó không tự là sai lệch.

Nếu cần chứng minh artifact platform cụ thể, ghi platform và digest liên quan, đồng thời kiểm tra tập architecture mà release hỗ trợ. Không hứa cùng index digest nghĩa là mọi Node chạy cùng một chuỗi bytes executable bất kể kiến trúc.

## 8. Values và overrides phải cùng được khóa

Chart bất biến nhưng values thay thì manifest vẫn thay. Cần kiểm soát:

- Values mặc định trong chart.
- Value files và thứ tự của chúng.
- Inline values/valuesObject.
- Parameters và fileParameters.
- Image override hoặc patch Kustomize.
- Cấu hình live được phép ghi đè.
- Release name, namespace và input môi trường được dùng khi render.

Tài liệu Argo CD mô tả precedence Helm theo các nhóm cấu hình. Không chỉ pin file values trong Git rồi bỏ qua parameter có precedence cao hơn đang nằm trên Application. [Helm values](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Ví dụ nhiều nguồn:

~~~yaml
sources:
  - repoURL: https://charts.example.com
    chart: payments
    targetRevision: "2.8.1"
    helm:
      valueFiles:
        - $values/environments/prod/payments.yaml
  - repoURL: https://github.com/example/payments-values.git
    targetRevision: "<FULL_VALUES_COMMIT>"
    ref: values
~~~

Đây là hai định danh nguồn, không thể mô tả đầy đủ bằng một Git SHA chung. Chart version vẫn cần cơ chế giữ package không đổi như đã phân tích.

Nguồn values có `ref: values` cung cấp gốc tham chiếu `$values` theo semantics multiple sources. Nếu thêm `path`, nguồn đó còn có thể sinh manifest; không thêm path chỉ vì muốn chỉ folder values nếu điều đó làm thay đổi output ngoài ý muốn. Khi dùng `sources`, cấu hình phải theo mô hình plural đúng, không trông đợi singular `source` được dùng đồng thời. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Với ApplicationSet, kiểm tra revision của inventory và template Application được sinh. Pin chart của child không đóng băng tập cluster/PR được generator chọn.

## 9. Remote bases và các nguồn tải thêm

Ví dụ Kustomize remote resource:

~~~yaml
resources:
  - https://github.com/example/platform-base.git//payments?ref=<FULL_BASE_COMMIT>
~~~

Ref branch như `main` có thể đổi dù root config repo đang pin commit. Dùng commit cụ thể hoặc giữ dependency tại một nguồn nội bộ bất biến phù hợp.

Cần kiểm kê cả:

- Kustomize remote bases/components.
- Git submodules theo cơ chế được bật.
- Helm subcharts/library charts.
- Plugin tải file từ HTTP, Git hoặc object storage.
- Jsonnet libraries/imports theo cấu hình.
- Tool/plugin được init container tải lúc khởi động.
- Script build manifest tải dữ liệu động.

Không đánh giá tính tái lập chỉ từ những field nhìn thấy ngay trên Application. Nếu renderer gọi mạng để lấy đầu vào ngoài danh sách được kiểm soát, phải đưa nguồn đó vào hồ sơ release hoặc thay cách cung cấp.

Vendoring giúp nội dung đi cùng commit/artifact nhưng có chi phí cập nhật và review. Nó không tự thay việc kiểm chứng nguồn hoặc quản lý bản vá.

## 10. Toolchain và render options cũng là đầu vào

Cùng chart và values chưa chắc cho output giống nhau nếu khác:

- Helm/Kustomize version hoặc plugin.
- Argo CD repo-server image và cấu hình.
- Kustomize build options.
- Helm release name, namespace, kubeVersion/apiVersions.
- Cấu hình plugin/env mà template sử dụng.
- Capabilities của target khi được dùng trong render.
- Random/time-dependent template function.

Ví dụ chart dùng `randAlphaNum` có thể sinh giá trị mới mỗi lần render nếu không cung cấp một giá trị ổn định. Pin package không loại bỏ randomness bên trong template. Argo CD có tài liệu riêng về trường hợp này. [Random data trong Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

Không xử lý randomness bằng cách bỏ qua mọi diff nhạy cảm để dashboard xanh. Cần xác định field, chọn cách cấp giá trị ổn định phù hợp và bảo vệ secret nếu đó là secret.

Ghi toolchain của release và thử render sau khi nâng Argo CD/plugin. Một nâng cấp control plane có thể làm đổi output ngay cả khi ứng dụng chưa đổi source.

## 11. Lab: một chart yêu cầu image digest và render hai lần

Lab kiểm tra tính ổn định của output, chưa cần deploy hoặc build image. Trước khi triển khai thật, phải thay repository/digest bằng artifact được phê duyệt và còn truy cập được.

Cấu trúc:

~~~text
pinning-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       └── deployment.yaml
└── values-release-a.yaml
~~~

### 11.1. Chart metadata

`chart/Chart.yaml`:

~~~yaml
apiVersion: v2
name: pinning-lab
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`chart/values.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/learning/pinning-demo
  digest: ""
~~~

Digest mặc định để rỗng nhằm yêu cầu người dùng chọn artifact rõ ràng.

### 11.2. Template kiểm tra định dạng digest

`chart/templates/deployment.yaml`:

~~~yaml
{{- $digest := required "image.digest is required" .Values.image.digest -}}
{{- if not (regexMatch "^sha256:[a-f0-9]{64}$" $digest) -}}
{{- fail "image.digest must be sha256 followed by 64 lowercase hex characters" -}}
{{- end -}}
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  annotations:
    release.example.com/chart-version: {{ .Chart.Version | quote }}
    release.example.com/app-version: {{ .Chart.AppVersion | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: {{ .Release.Name }}
    spec:
      containers:
        - name: application
          image: "{{ .Values.image.repository }}@{{ $digest }}"
          imagePullPolicy: IfNotPresent
~~~

Regex chỉ kiểm tra hình dạng, không xác minh digest tồn tại, artifact an toàn hoặc đúng nguồn. Bằng chứng đó phải đến từ registry/trust workflow.

`values-release-a.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/learning/pinning-demo
  digest: "sha256:<64_HEX_CHARACTERS_OF_REAL_DIGEST>"
~~~

Thay placeholder bằng digest thật trước render. Không điền một chuỗi giả chỉ để vượt gate rồi gọi đó là release đã xác minh.

### 11.3. Thử thiếu digest

~~~bash
helm template pinning-lab ./chart --namespace pinning-lab
~~~

Kỳ vọng thất bại vì thiếu digest. Đây là policy do chart lab định nghĩa, không phải mặc định mọi chart Argo CD đều có.

Với chart bên thứ ba, kiểm tra keys thực sự hỗ trợ và output. Field `image.digest` có thể bị bỏ qua nếu chart không dùng nó.

### 11.4. Render hai lần với cùng input

Sau khi điền artifact thật:

~~~bash
helm version --short

helm template pinning-lab ./chart \
  --namespace pinning-lab \
  --values values-release-a.yaml > rendered-a-1.yaml

helm template pinning-lab ./chart \
  --namespace pinning-lab \
  --values values-release-a.yaml > rendered-a-2.yaml

diff -u rendered-a-1.yaml rendered-a-2.yaml
~~~

Đảm bảo từng lệnh render thành công trước khi so sánh. Hai file rỗng do hai lần render lỗi không phải bằng chứng tái lập.

Với chart lab và môi trường render không đổi, kỳ vọng output không có diff. Trong hệ thống thật, nếu thứ tự hoặc serialization khác, có thể cần chuẩn hóa có quy tắc; không xóa các field có ý nghĩa chỉ để làm hash giống nhau.

Kiểm tra dòng image:

~~~bash
rg 'image:' rendered-a-1.yaml
~~~

Kỳ vọng output chứa reference `repository@sha256:...` đúng artifact đã chọn. Đây mới là bằng chứng value đã được template sử dụng.

### 11.5. Chứng minh appVersion không tự đổi image

Chỉ đổi `Chart.yaml.appVersion` sang `1.0.1` rồi render lại bằng cùng values.

Trong template lab:

- Annotation app-version thay đổi.
- Image digest vẫn giữ nguyên.
- `Chart.yaml.version` vẫn là `0.1.0` nếu chưa đổi.

Điều này chứng minh appVersion và image độc lập trong thiết kế chart này. Khi publish package mới, cần tuân thủ versioning và không phát hành nội dung khác dưới một version đã được coi là bất biến.

Không dùng thử nghiệm này để republish đè chart package production.

### 11.6. Tạo release B có chủ đích

Tạo `values-release-b.yaml` với digest thật khác đã được kiểm chứng. Render và diff A/B.

Kiểm tra:

~~~text
Image thay sang đúng digest B.
Replica/namespace/name không đổi ngoài ý muốn.
Không có resource bị mất.
Không có sidecar/hook dùng tag trôi ngoài kiểm soát.
Hồ sơ release B ghi đủ source/toolchain/artifact.
~~~

Promotion nên đưa cùng artifact đã kiểm tra qua các môi trường, cùng những khác biệt cấu hình môi trường được duyệt. Không build lại ngầm rồi gọi artifact mới là “cùng release A”.

## 12. Dùng chart lab qua Argo CD

Đưa chart và values vào Git theo cấu trúc:

~~~text
charts/pinning-lab/
├── Chart.yaml
├── values.yaml
├── values-release-a.yaml
└── templates/deployment.yaml
~~~

Application minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: pinning-lab
  namespace: argocd
spec:
  project: pinning-lab
  source:
    repoURL: https://github.com/example/pinning-lab-config.git
    targetRevision: "<FULL_CONFIG_COMMIT>"
    path: charts/pinning-lab
    helm:
      releaseName: pinning-lab
      valueFiles:
        - values-release-a.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: pinning-lab
~~~

Thay placeholder, chuẩn bị repo credential, project, namespace, target rights và registry access trước triển khai. Ví dụ chưa bật autosync để kiểm chứng chủ động.

Xem output thực do Argo CD render:

~~~bash
argocd app manifests pinning-lab
argocd app diff pinning-lab
~~~

So sánh với local bằng đúng inputs/toolchain/options cần thiết. Nếu khác, điều tra source commit, values precedence, release name, namespace, capabilities và version công cụ.

Sau khi sync lab có kiểm soát, kiểm tra cả spec image và runtime report:

~~~bash
kubectl --context=target-lab -n pinning-lab get pods \
  -o json |
  jq '.items[] | {
    pod: .metadata.name,
    requestedImages: [.spec.containers[].image],
    imageIDs: [.status.containerStatuses[]? | {
      name: .name,
      image: .image,
      imageID: .imageID
    }]
  }'
~~~

`imageID` là thông tin runtime có định dạng phụ thuộc runtime/platform. Không so sánh mù bằng chuỗi với index digest rồi kết luận sai; đối chiếu manifest platform và cách runtime báo cáo.

Lab đạt khi desired reference đúng, runtime lấy đúng artifact tương ứng và các kiểm tra vận hành phù hợp hoàn tất. Một Deployment chỉ Running chưa chứng minh nghiệp vụ đúng.

## 13. Hồ sơ release cần ghi đủ nguồn và giữ artifact

Một bản ghi có ích:

| Nhóm | Dữ liệu |
|---|---|
| Cấu hình điều khiển | Application/AppSet manifest revision và params cần thiết |
| Git sources | Repo, full commit, path |
| Chart | Source, version và artifact identity/checksum theo cơ chế |
| Dependency | Lock và nội dung package/base được chọn |
| Values | Revision, file order, inline/parameter overrides |
| Image | Repo, digest, platform liên quan |
| Renderer | Argo CD/Helm/Kustomize/plugin và options |
| Target context | API/capabilities có ảnh hưởng; destination |
| Kết quả | Manifest được chấp thuận, diff, sync/runtime evidence |
| Khả dụng | Retention, mirror và quyền fetch khi rollback |

Không đưa secret values vào hồ sơ phổ thông. Nếu Secret từ hệ thống ngoài thay đổi theo vòng đời riêng, ghi reference/version hoặc chính sách theo cách được phép và chỉ rõ phần không được đóng băng.

### Giữ artifact quan trọng ngang việc pin

Digest là địa chỉ theo nội dung, không phải bản sao lưu. Artifact có thể bị garbage-collect hoặc mất quyền truy cập. Một Git commit cũ có thể còn nhưng chart/image cũ đã bị xóa.

Retention/mirror cần phù hợp cửa sổ rollback và khôi phục. Kiểm chứng khả năng tải lại từ môi trường cần dùng, không chỉ từ laptop có cache.

Không dựa vào Node cache như kho lưu artifact lâu dài. Khi cluster thay Node hoặc disaster recovery, cache đó có thể không còn.

## 14. Rollback theo bộ đầu vào, không chỉ một nhãn phiên bản

Giả sử release B đổi:

~~~text
chart 2.8.1 → 2.9.0
values commit V1 → V2
image digest I1 → I2
remote base B1 → B2
~~~

Đưa riêng chart về `2.8.1` nhưng giữ V2/I2/B2 chưa phải trở lại release A.

Kế hoạch phục hồi cần xác định bộ đầu vào tốt trước đó và nguồn điều khiển tương ứng. Với GitOps, thường cập nhật/revert cấu hình desired về bộ đã chọn rồi sync có kiểm soát. Nếu ApplicationSet/root đang quản lý child, sửa ở nguồn đúng để automation không áp lại release lỗi.

Cần kiểm tra thêm:

- Artifact cũ còn và fetch được.
- Schema/database migration có thể tương thích ngược không.
- Secret/config ngoài Git đã thay chưa.
- Admission/operator/CRD có thay đổi không.
- Toolchain hiện tại có render release cũ khác trước không.
- Operation/hook nào đang dở.

Pinning hỗ trợ tái dựng cấu hình và artifact. Nó không tự hoàn tác dữ liệu đã bị migration hoặc side effect ngoài cluster.

## 15. Tình huống drift dù đã pin một phần

| Hiện tượng | Nguyên nhân cần xét |
|---|---|
| Git SHA không đổi, manifest đổi | Remote base, dependencies, randomness, plugin input, toolchain/capabilities |
| Manifest image tag không đổi, Pod mới chạy code khác | Mutable tag hoặc artifact fetch ngoài image |
| Chart version không đổi, output khác | Package bị thay, values/overrides khác, render environment |
| Values file pin SHA nhưng image không như dự kiến | Chart không dùng key hoặc parameter precedence cao hơn |
| Dev/prod cùng chart nhưng behavior khác | Values, image artifact, data, secrets hoặc target khác |
| Rollback Git nhưng ImagePullBackOff | Artifact cũ mất hoặc credential/route registry hỏng |
| Hai lần render không diff nhưng đều lỗi | Output rỗng, lỗi pipeline không được kiểm tra |
| Chart.lock giống nhau nhưng package khác | Lock metadata không chứng minh bytes package |
| Cùng index digest nhưng imageID khác | Khác platform hoặc cách runtime báo cáo |
| Argo CD nâng cấp rồi diff mới | Toolchain/options hoặc API capability ảnh hưởng render |

Đừng dùng ignoreDifferences rộng để che mọi thay đổi khi chưa biết nguồn. Trước hết xác định đầu vào nào chưa được kiểm soát và thay đổi có hợp lệ không.

## 16. Quy trình cập nhật pin có kiểm soát

Pinning không có nghĩa dừng cập nhật vô thời hạn. Một quy trình tốt có thể là:

1. Phát hiện phiên bản/artifact mới theo nguồn tin cậy.
2. Resolve thành định danh cụ thể và kiểm chứng artifact.
3. Cập nhật pins/lock/values trong pull request.
4. Render và so sánh toàn bộ leaf bị ảnh hưởng.
5. Đánh giá quyền, resource deletion và dữ liệu.
6. Thử nghiệm môi trường/canary phù hợp.
7. Promotion cùng artifact đã kiểm chứng.
8. Ghi kết quả và giữ bộ trước để rollback.

Bot cập nhật image/chart nên tạo thay đổi có thể review hoặc dùng policy đã được cho phép, không làm tag trôi trở thành một deployment bí mật ngoài Git.

Ghi rõ ngoại lệ nào còn floating, chủ sở hữu, mục đích và thời hạn. Không mô tả release là hoàn toàn tái lập khi biết vẫn phụ thuộc một URL động không được ghi nhận.

## 17. Tiêu chí hoàn tất bài thực hành

Người học cần chứng minh:

- Phân biệt chart version, appVersion, Git commit và image digest.
- Chart lab từ chối thiếu digest theo policy của chart.
- Hai lần render thành công với cùng input cho output ổn định.
- Values thực sự được dùng trong output image.
- appVersion không tự đổi image trong template lab.
- Release B đổi đúng artifact được chọn và có diff rõ.
- Các dependency ngoài root commit được kiểm kê.
- Lockfile không bị hiểu nhầm thành checksum mọi package.
- Artifact còn có thể tải lại.
- Rollback mô tả đủ bộ đầu vào và giới hạn về dữ liệu/runtime.

Nếu triển khai lab, dọn resource/Application theo chính sách vòng đời đã chọn trong đúng namespace, giữ credential cho tới khi cleanup hoàn tất. Hồ sơ có secret phải được xử lý qua kênh bảo vệ phù hợp.

## 18. Câu hỏi tự kiểm tra

1. Vì sao full Git commit chưa đủ nếu Kustomize base vẫn theo main?
2. Chart version và appVersion khác nhau thế nào?
3. Tại sao imagePullPolicy Always không làm tag bất biến?
4. Chart.lock.digest chứng minh điều gì trong implementation đã đối chiếu?
5. Một OCI artifact digest khác checksum file tgz hoặc digest layer ở đâu?
6. Làm sao biết image.digest trong values đã được chart sử dụng?
7. Vì sao cùng chart/values có thể khác output sau khi nâng renderer?
8. Với multiple sources cần ghi bao nhiêu revision?
9. Vì sao pin digest không thay retention và quyền registry?
10. Khi rollback cần kiểm tra gì ngoài Git và manifest?

## Tài liệu tham khảo

- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): tính bất biến của manifest và nguồn phụ thuộc.
- [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/): chart sources, values precedence và randomness.
- [Argo CD OCI](https://argo-cd.readthedocs.io/en/stable/user-guide/oci/): native OCI tag/digest và định dạng source.
- [Argo CD Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/): revision độc lập của chart/values và các nguồn.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, pull policy và multi-platform images.
- [Helm Charts](https://helm.sh/docs/topics/charts/), [dependency build](https://helm.sh/docs/helm/helm_dependency_build/), [dependency update](https://helm.sh/docs/helm/helm_dependency_update/): metadata và quy trình dependencies.
- [Helm v3.19.0 dependency manager](https://github.com/helm/helm/blob/v3.19.0/pkg/downloader/manager.go), [resolver HashReq](https://github.com/helm/helm/blob/v3.19.0/internal/resolver/resolver.go): đối chiếu ý nghĩa lock digest ở release cụ thể.
