# Đánh giá OCI generator theo hỗ trợ của phiên bản

## Mục tiêu và tình huống mở đầu

Một nhóm đã dùng Helm chart lưu trong OCI registry và muốn chuyển inventory ApplicationSet sang một OCI artifact. Họ thêm `oci:` vào generator nhưng cluster báo field không hợp lệ, hoặc file được nhận mà controller không tạo Application như dự kiến.

Nguyên nhân có thể là nhóm đang suy từ một khả năng OCI sang một khả năng OCI khác. Argo CD đọc được Helm OCI hoặc dùng OCI artifact làm source của một Application không tự chứng minh ApplicationSet controller có OCI generator.

**OCI generator được bổ sung trong release upstream Argo CD v3.6.0.** Release note ghi rõ tính năng này. Vì vậy, cần bắt đầu bằng bằng chứng theo phiên bản, không chỉ nhìn tài liệu stable hoặc một ví dụ trên mạng. [Release Argo CD v3.6.0](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0).

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git làm nguồn trạng thái mong muốn, Argo CD sinh và đối soát Application để phân phối Kubernetes. OCI artifact có thể là đầu vào đã được đóng gói từ Git; Git vẫn có thể lưu manifest ApplicationSet và tham chiếu tới artifact được chấp thuận.

Sau bài học, người học có thể:

- Phân biệt OCI generator với Helm OCI và OCI source của Application.
- Kiểm tra CRD, controller, repo-server và CLI theo release thực tế.
- Đánh giá artifact, layer, media type, revision và credential.
- Preview một OCI directory generator trên môi trường có hỗ trợ.
- Nhận diện giới hạn xác minh chữ ký ở mốc phiên bản được đối chiếu.
- Phân loại kết quả thành dùng được trong phạm vi đã kiểm chứng, chưa hỗ trợ hoặc chưa đủ bằng chứng.
- Lập phương án nâng cấp, fallback và kiểm tra vòng đời.

Các lệnh và manifest trong bài phục vụ đánh giá/lab. Bài không khẳng định đã kiểm tra một cài đặt Argo CD cụ thể của người học. Mốc kỹ thuật chính được đối chiếu là upstream v3.6.0; với bản khác, cần lặp lại quá trình xác minh.

## 1. Ba khả năng OCI cần phân biệt

| Khả năng | Đối tượng cấu hình | Câu hỏi được giải quyết |
|---|---|---|
| Helm chart từ OCI registry | Source Helm và credential tương ứng | Một Application lấy chart ở đâu? |
| OCI artifact làm source Application | `Application.spec.source.repoURL`, revision, path | Một Application đọc manifest từ artifact nào? |
| OCI generator của ApplicationSet | `ApplicationSet.spec.generators[].oci` | Những Application nào được sinh từ thư mục/file trong artifact? |

Một hệ thống có thể hỗ trợ hàng đầu nhưng chưa hỗ trợ hàng cuối. Cú pháp URL và credential cũng có khác biệt giữa các đường sử dụng; không sao chép toàn bộ cấu hình Helm OCI sang native OCI chỉ vì cùng registry.

### 1.1. OCI generator sinh Application

Mô hình:

~~~mermaid
flowchart LR
    A[Git và quy trình build được duyệt] --> B[OCI artifact chứa manifest hoặc inventory]
    B --> C[OCI generator]
    C --> D[Tham số theo directory hoặc file]
    D --> E[Template ApplicationSet]
    E --> F[Application]
    F --> G[Argo CD đọc source và sync workload]
~~~

Source của Application con có thể là cùng OCI artifact hoặc một Git repository khác. Đây là hai tầng tham chiếu riêng:

~~~text
Generator revision:
  Quyết định tập tham số và thành viên ApplicationSet.

Application targetRevision:
  Quyết định nội dung workload mà Application đọc.
~~~

Đổi generator revision không tự bảo đảm mọi child targetRevision đổi theo đúng ý định nếu template vẫn ghi một giá trị cố định cũ.

### 1.2. OCI artifact không chỉ là container chạy được

Artifact có thể đóng gói YAML, JSON, chart hoặc nội dung khác. OCI generator cần đọc được nội dung theo định dạng mà Argo CD hỗ trợ; một image ứng dụng nhiều layer không tự trở thành bundle manifest phù hợp.

Không dùng kết quả `docker pull` thành công làm bằng chứng generator đọc được thư mục bên trong. Pull được artifact, giải nén đúng layer và sinh đúng Application là những bước khác nhau.

## 2. Bằng chứng theo phiên bản

### 2.1. Mốc upstream được đối chiếu

| Mốc | Bằng chứng | Kết luận phù hợp |
|---|---|---|
| Upstream v3.5.0 | Kiểu ApplicationSet được đối chiếu không có generator oci | Không dùng ví dụ native OCI generator v3.6 làm tính năng mặc định của bản này |
| Upstream v3.6.0 | Release note, kiểu OciGenerator, schema và mã generator có mặt | Có cơ sở đánh giá OCI generator của release này |
| Bản vá hoặc release mới hơn | Cần xem release note, schema và thử nghiệm tương ứng | Không mặc định mọi giới hạn/hành vi giống v3.6.0 |
| Bản phân phối có backport | Cần bằng chứng từ bản build và vendor | Không suy chỉ từ số minor hiển thị |
| Nhánh master/latest | Có thể chứa thay đổi đang phát triển | Không dùng làm bằng chứng runtime của bản đang cài |

Đối chiếu kiểu dữ liệu ở tag giúp tránh kết luận từ một trang tài liệu bị chuyển hướng. [ApplicationSet types v3.5.0](https://github.com/argoproj/argo-cd/blob/v3.5.0/pkg/apis/application/v1alpha1/applicationset_types.go), [ApplicationSet types v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/pkg/apis/application/v1alpha1/applicationset_types.go).

Bảng không phải khuyến nghị cài một bản .0 cũ. Khi chọn bản để vận hành, cần bản vá được tổ chức chấp thuận cùng đánh giá nâng cấp và bảo mật.

### 2.2. Không tự gán nhãn maturity

Feature có tài liệu không tự chứng minh mọi yêu cầu production đã được đáp ứng. Ngược lại, việc không thấy tên nó trong một bảng Alpha/Beta cũng không đủ để suy ra mọi đường sử dụng đã được chứng nhận ổn định.

Đọc release note, feature maturity và known limitations của đúng release. Nếu tổ chức yêu cầu một mức hỗ trợ hoặc cam kết vendor cụ thể, ghi đó là tiêu chí riêng. [Feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/).

### 2.3. Đừng coi nâng CLI là nâng server

CLI mới có thể hiểu file mới nhưng server hoặc controller cũ chưa biết field/RPC cần thiết. CRD mới cũng không tự thêm mã xử lý vào binary cũ.

Cần kiểm tra cả tập thành phần, đặc biệt khi cài đặt đang rollout hoặc có nhiều replica dùng image khác nhau.

## 3. Kiểm kê cài đặt thực tế

### 3.1. Ghi nhận version và image

~~~bash
argocd version --argocd-context lab

kubectl --context platform-lab -n argocd get deployments,statefulsets -o wide
~~~

Tên workload khác nhau theo Helm chart/operator/cách cài. Sau khi xác định đúng ApplicationSet controller, repo-server, API server và application controller, đọc image của các workload đó.

Ví dụ với tên mặc định đã được xác nhận:

~~~bash
kubectl --context platform-lab -n argocd get deployment argocd-applicationset-controller -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl --context platform-lab -n argocd get deployment argocd-repo-server -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Image tag chỉ là một dấu vết; nếu cần độ chính xác cao hơn, đối chiếu image ID/digest của Pod đang chạy và trạng thái rollout. Không kết luận từ manifest Deployment mới trong khi Pod cũ vẫn xử lý request.

Không yêu cầu thành viên xuất token hoặc kubeconfig để ghi version. Các thông tin bí mật không cần thiết cho bước này.

### 3.2. Kiểm tra schema live

~~~bash
kubectl --context platform-lab explain applicationset.spec.generators.oci --api-version=argoproj.io/v1alpha1
~~~

Nếu kubectl hoặc OpenAPI không hỗ trợ cách truy vấn thuận tiện này, đọc CRD live bằng quyền kiểm toán phù hợp:

~~~bash
kubectl --context platform-lab get crd applicationsets.argoproj.io -o json
~~~

Cần xác định field oci tồn tại trong schema của version được phục vụ, không chỉ thấy chuỗi OCI ở phần mô tả không liên quan.

Field có trong CRD là điều kiện cần, chưa chứng minh controller hoặc repo-server thực thi được. Field không có là dấu hiệu rõ để dừng áp dụng manifest mới, điều tra phiên bản và quy trình nâng cấp.

### 3.3. Kiểm tra đường preview

~~~bash
argocd appset generate --help
~~~

Đối chiếu CLI/server hỗ trợ đường generate cần dùng. Sau đó thực hiện một ca tối thiểu theo các bước lab phía dưới.

Phân biệt:

- CLI không nhận lệnh hoặc flag.
- API không biết request tương ứng.
- CRD không nhận field.
- Controller không có generator.
- Repo-server không xử lý được nội dung OCI.
- Registry hoặc artifact không hợp lệ.

Các lỗi này không được giải quyết giống nhau. Không bỏ strict validation hoặc đổi tên field sang một phỏng đoán để làm file được nhận.

### 3.4. Dùng server dry-run đúng ý nghĩa

~~~bash
kubectl --context platform-lab apply --dry-run=server --validate=strict -f oci-directory-lab.yaml -o yaml
~~~

Đây là kiểm tra API/schema/admission của parent tại thời điểm đó. Nó không chạy đầy đủ quá trình generator và không chứng minh workload hoạt động.

Đọc output để bảo đảm field oci được giữ và hiểu đúng. Không dùng `--validate=false` làm bằng chứng hỗ trợ tính năng. Nếu field bị bỏ hoặc cảnh báo unknown field, đó là dữ kiện cần xử lý, không phải warning có thể bỏ qua.

### 3.5. Không cập nhật riêng CRD một cách mù quáng

Nếu phát hiện thiếu hỗ trợ, quay về quy trình nâng cấp của hệ thống. Cần phối hợp CRD, binary, chart/operator và cấu hình liên quan.

Không áp dụng CRD từ master lên production chỉ để chấp nhận một file mới. Việc schema nhận được object nhưng controller cũ không xử lý có thể làm vận hành khó hiểu hơn.

Kế hoạch nâng cấp cần có snapshot/backup phù hợp, lab, kiểm tra tương thích, release note và phương án rollback được đánh giá. [Hướng dẫn nâng v3.5 lên v3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/upgrading/3.5-3.6/).

## 4. Đánh giá artifact trước generator

### 4.1. Directory và file là hai chế độ

| Chế độ | Dữ liệu dùng để sinh tham số | Nhu cầu minh họa |
|---|---|---|
| Directories | Cấu trúc thư mục trong artifact | Mỗi thư mục component thành một Application |
| Files | Nội dung YAML/JSON phù hợp trong artifact | Mỗi record cấu hình tạo tham số Application |

Trong ví dụ directory:

~~~text
bundle/
└── components/
    ├── alpha/
    │   └── configmap.yaml
    └── beta/
        └── configmap.yaml
~~~

Pattern components/* nhắm hai thư mục alpha và beta trong nội dung đã giải nén, không phải đường dẫn repository registry hay thư mục trên máy repo-server.

Với file mode, phải kiểm tra kiểu record, key bắt buộc, null, mảng/object và cấu trúc path theo release. Không xem việc parse YAML thành công là đã validate destination hoặc quyền.

### 4.2. Layer và media type

Tài liệu OCI source của release được đối chiếu yêu cầu artifact phù hợp với cơ chế repo-server, gồm điều kiện layer và media type được chấp nhận. Các mặc định gồm dạng tar+gzip cho OCI layer và dạng nội dung Helm chart tương ứng.

Một artifact nhiều layer hoặc layer có media type khác có thể bị từ chối. Nếu thêm media type tùy chỉnh, đó là thay đổi cấu hình repo-server cần review, không phải chỉnh một field ApplicationSet đơn lẻ. [OCI source trong release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/user-guide/oci/).

Không chỉ nhìn media type của manifest ngoài cùng; cần kiểm tra descriptor của layer chứa nội dung mà Argo CD sẽ đọc.

### 4.3. Tag không đồng nghĩa bất biến

Tag 1.0.0 nhìn giống phiên bản nhưng registry có thể cho phép ghi đè. Digest xác định nội dung theo cơ chế OCI; chính sách tag immutability là điều kiện riêng của registry.

Khi đánh giá, ghi:

~~~text
Registry/repository:
Reference được khai báo:
Digest resolve tại thời điểm kiểm tra:
Số layer và layer media type:
Cấu trúc thư mục/file sau giải nén:
Ai có quyền push, đổi tag hoặc xóa artifact:
Chính sách retention và immutability:
~~~

Nếu generator và child cùng ghi tag nhưng tag bị chuyển giữa hai lần đọc, chúng có thể nhìn nội dung khác nhau. “Cùng chuỗi revision” chưa bảo đảm cùng content khi reference mutable.

### 4.4. Revision generator và child phải được quản lý cùng ý định

Ví dụ sai ý định:

~~~yaml
generators:
  - oci:
      revision: 1.1.0
      # ...
template:
  spec:
    source:
      targetRevision: 1.0.0
~~~

Generator có thể phát hiện thư mục mới của 1.1.0 nhưng child vẫn đọc source 1.0.0, nơi chưa có thư mục đó.

Không phải lúc nào hai revision cũng phải giống: file generator có thể dùng OCI làm inventory và Git làm workload. Nhưng nếu thiết kế yêu cầu cùng một bundle thì phải cập nhật cả hai tham chiếu hoặc có cơ chế bảo đảm chúng thống nhất.

## 5. Credential, TLS và môi trường mạng

### 5.1. Pull được trên laptop chưa chứng minh Argo CD pull được

Máy người dùng có thể có registry login, CA hoặc proxy khác với repo-server. OCI generator sử dụng dịch vụ repository của Argo CD, nên cần kiểm tra đường truy cập và credential thực tế của cài đặt.

Mã generator v3.6.0 gọi các phương thức đọc directory/file OCI thông qua dịch vụ repository. Đây là lý do repo-server và API tương ứng phải hỗ trợ cùng chức năng. [Mã OCI generator v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go).

### 5.2. Không trộn hai loại cấu hình OCI

Native OCI source có đường cấu hình repository type oci. Helm OCI có đường cấu hình Helm/enableOCI và quy tắc URL riêng.

Đối chiếu chính xác tài liệu của release cho loại source đang dùng. Không giả định chỉ thêm enableOCI vào mọi Secret Git hoặc Helm là đủ cho OCI generator.

Bài lab có thể dùng artifact public trong registry lab để tách lỗi nội dung khỏi lỗi private credential. Đánh giá production vẫn phải có ca registry private và quyền pull tối thiểu nếu đó là yêu cầu thật.

Không commit username/password/token vào manifest bài học. Repository Secret hoặc credential template phải được cấp qua cơ chế quản lý bí mật của tổ chức.

### 5.3. Không chữa lỗi TLS bằng cách hạ bảo vệ chung

Phân biệt CA chưa được tin cậy, DNS, proxy, authentication và quyền repository. Cài CA hoặc sửa endpoint phù hợp với thiết kế lab.

Plain HTTP registry và các flag insecure có thể có hành vi khác theo release. Không dùng một ví dụ Helm OCI cũ để suy ra repo-server native OCI sẽ xử lý giống nhau.

## 6. Lab có điều kiện: directory generator trên bản có hỗ trợ

### 6.1. Cổng trước lab

Chỉ tiếp tục khi có bằng chứng:

~~~text
CRD nhận field oci.
ApplicationSet controller có OCI generator.
Repo-server hỗ trợ đọc directory/file OCI tương ứng.
CLI/server preview tương thích.
Registry/credential/CA hoạt động.
Artifact có định dạng được chấp nhận.
~~~

Nếu không đạt, ghi NOT_SUPPORTED hoặc INSUFFICIENT_EVIDENCE cho môi trường hiện tại và chuyển sang phần phương án thay thế. Không cần nâng cấp cluster chỉ để hoàn thành mục tiêu học đánh giá.

### 6.2. Chuẩn bị hai component vô hại

Trong thư mục bundle/components/alpha/configmap.yaml:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: alpha-settings
data:
  component: alpha
  release: "1.0.0"
~~~

Trong bundle/components/beta/configmap.yaml:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: beta-settings
data:
  component: beta
  release: "1.0.0"
~~~

Không ghi namespace để lab dùng namespace đích của Application. Không đóng gói secret hoặc credential vào artifact.

Thư mục ngoài bundle không nên bị đưa vào archive ngoài ý định. Kiểm tra danh sách file trước khi push.

### 6.3. Đóng gói và push vào registry lab

Ví dụ Bash, từ thư mục cha chứa bundle:

~~~bash
tar -czf bundle-1.0.0.tar.gz -C bundle .

tar -tzf bundle-1.0.0.tar.gz

oras push ghcr.io/example/argo-oci-lab:1.0.0 bundle-1.0.0.tar.gz:application/vnd.oci.image.layer.v1.tar+gzip
~~~

Thay registry/repository bằng nơi được phép ghi của lab. Đăng nhập registry bằng cơ chế an toàn đã chuẩn bị; không đưa mật khẩu vào history theo ví dụ minh họa.

Lệnh push tạo hoặc cập nhật artifact ở registry thật khi người học chạy. Chọn tag mới hoặc registry có immutability theo mục tiêu, tránh ghi đè bản đang được hệ thống khác sử dụng.

Dùng một tarball một layer cùng media type rõ ràng giúp kiểm tra định dạng, thay vì giả định mọi cách push thư mục của mọi phiên bản ORAS đều giống nhau. [ORAS push](https://oras.land/docs/commands/oras_push/).

### 6.4. Ghi digest và xem layer

~~~bash
oras resolve ghcr.io/example/argo-oci-lab:1.0.0

oras manifest fetch ghcr.io/example/argo-oci-lab:1.0.0
~~~

Đọc output và ghi digest, số layer, media type. Đừng nhầm digest của manifest với digest của layer.

Các lệnh ORAS là kiểm tra registry từ máy người học. Chúng chưa chứng minh repo-server dùng đúng credential hoặc thấy cùng nội dung. [ORAS resolve](https://oras.land/docs/commands/oras_resolve/), [manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/).

### 6.5. Project và namespace lab

Chuẩn bị namespace oci-gen-lab bằng nền tảng. Project oci-gen-lab cần cho phép:

~~~text
Source OCI repository đã chọn.
Cluster lab.
Namespace oci-gen-lab.
Loại ConfigMap.
Không có đích namespace quản trị hay tài nguyên cluster-scoped.
~~~

Cú pháp sourceRepos phải theo URL và hành vi của release. Xác minh bằng ca thực tế; không mở wildcard toàn bộ nguồn chỉ để bypass lỗi cấu hình.

Hai child trong lab dùng cùng namespace nhưng tên ConfigMap khác nhau, nên không cùng quản lý một tài nguyên. Nếu source đóng gói có cùng tên tài nguyên, phải tách namespace hoặc định danh trước khi sync.

### 6.6. ApplicationSet directory mẫu

Lưu oci-directory-lab.yaml:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: oci-directory-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - oci:
        repoURL: oci://ghcr.io/example/argo-oci-lab
        revision: "1.0.0"
        directories:
          - path: components/*
        requeueAfterSeconds: 180
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'oci-lab-{{.path.basenameNormalized}}'
      labels:
        app.kubernetes.io/part-of: oci-directory-lab
    spec:
      project: oci-gen-lab
      source:
        repoURL: oci://ghcr.io/example/argo-oci-lab
        targetRevision: "1.0.0"
        path: '{{.path.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: oci-gen-lab
~~~

Mẫu dựa trên cấu trúc OCI generator của mốc v3.6.0 và dùng tag cố định cho lab. Giữ tag không bị ghi đè trong phép đo, đồng thời ghi digest thực tế.

Mẫu chưa bật child auto-sync. Preserve true phục vụ lựa chọn giữ workload của lab theo cơ chế vòng đời tương ứng, không phải bảo vệ mọi thao tác xóa.

Những field path tương tự Git directory generator ở chế độ Go Template, nhưng cần kiểm tra trên release đang dùng. [OCI generator release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/applicationset/Generators-OCI/).

### 6.7. Preview và kiểm tra output

~~~bash
argocd appset generate oci-directory-lab.yaml --argocd-context lab -o yaml
~~~

Kỳ vọng:

| Application | Source path | Revision | Destination namespace |
|---|---|---|---|
| oci-lab-alpha | components/alpha | 1.0.0 | oci-gen-lab |
| oci-lab-beta | components/beta | 1.0.0 | oci-gen-lab |

Đọc cả repoURL, project và server. Không chỉ đếm hai tên.

Nếu preview lỗi, phân loại trước: version/schema/RPC, auth/TLS, media type/layer, artifact path hay template. Không đổi thành List rồi báo OCI generator đã pass; đó là một phương án khác, không phải cùng phép đo.

### 6.8. Áp dụng có kiểm soát

Sau khi preview và điều kiện project/source đạt:

~~~bash
kubectl --context platform-lab apply -f oci-directory-lab.yaml

kubectl --context platform-lab -n argocd get applicationset oci-directory-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=oci-directory-lab
~~~

Đọc child spec, owner reference và finalizer. Sau đó diff/sync đúng Application lab nếu mục tiêu bao gồm workload:

~~~bash
argocd app diff oci-lab-alpha --argocd-context lab

argocd app sync oci-lab-alpha --argocd-context lab

argocd app sync oci-lab-beta --argocd-context lab

kubectl --context platform-lab -n oci-gen-lab get configmaps
~~~

ApplicationSet sinh child thành công và Application đọc OCI source thành công là hai bằng chứng riêng. Ghi kết quả từng bước.

## 7. Đánh giá OCI file generator

Ví dụ artifact inventory chứa:

~~~text
inventory/
├── alpha.yaml
└── beta.yaml
~~~

Một record:

~~~yaml
appName: alpha
workloadPath: apps/alpha
namespace: workload-alpha
~~~

Generator có thể được khai báo:

~~~yaml
generators:
  - oci:
      repoURL: oci://ghcr.io/example/fleet-inventory
      revision: "1.0.0"
      files:
        - path: inventory/*.yaml
~~~

Template có thể đọc appName/workloadPath/namespace và trỏ tới Git source riêng. Không cần ép child cũng dùng OCI nếu artifact chỉ là inventory.

Cần kiểm chứng:

- File đơn object và dạng mảng được release hỗ trợ ra sao.
- Path metadata và pathParamPrefix.
- Kiểu số/boolean/null khi dùng Go Template.
- Missing key và field tùy chọn.
- Tên trùng giữa các record.
- Giá trị project/destination ngoài phạm vi.
- Artifact inventory và Git workload được gắn revision thế nào.

Không lấy namespace từ inventory chưa tin cậy rồi coi đây chỉ là dữ liệu. Người phát hành inventory có ảnh hưởng trực tiếp tới tập triển khai.

## 8. Digest, tag và semver trong quyết định vận hành

### 8.1. Ba cách chọn reference có mục tiêu khác nhau

| Lựa chọn | Lợi ích | Điều cần kiểm tra |
|---|---|---|
| Tag phiên bản được registry cưỡng chế bất biến | Dễ đọc, phù hợp promote có kiểm soát | Chính sách tag và retention thực tế |
| Digest được đường sử dụng hỗ trợ | Gắn nội dung cụ thể | Cú pháp/hành vi generator và child theo release, khả năng giữ artifact |
| Ràng buộc semver hoặc tag mutable | Tự theo các bản phù hợp | Tập chọn, cache, rollout, rollback và kiểm soát nguồn phát hành |

OCI source của Application có tài liệu hỗ trợ tag hoặc digest; với generator và các thao tác phụ như webhook, vẫn phải kiểm chứng đúng đường sử dụng của release. Không suy rằng mọi lựa chọn revision có hành vi refresh giống nhau.

### 8.2. Chọn mới nhất không phải phê duyệt nội dung

Semver constraint có thể làm generator chọn một artifact mới mà không đổi chuỗi revision trong Git. Khi đó Git lưu quy tắc lựa chọn, không lưu duy nhất digest đang được dùng.

Nếu tổ chức yêu cầu approval cho từng bundle, pin tham chiếu được chấp thuận và cập nhật qua review phù hợp. Nếu chủ động dùng tự cập nhật, ghi rõ ai có quyền publish version phù hợp và phạm vi rollout.

### 8.3. Rollback phải giữ được nội dung cũ

Một kế hoạch quay lại tag cũ chỉ có ích nếu artifact vẫn còn, credential còn đọc được và dữ liệu workload cho phép quay lại.

Registry garbage collection, retention hoặc xóa tag có thể làm bản rollback mất sẵn sàng. Lưu bằng chứng digest và kiểm tra retention; không gọi registry là backup duy nhất của Git, dữ liệu hoặc manifest.

## 9. Giới hạn xác minh nguồn ở mốc v3.6.0

Đây là một điều kiện quyết định quan trọng: tài liệu và mã OCI generator v3.6.0 nêu rằng generator chưa xác minh chữ ký artifact bằng cosign/sigstore, và chưa áp dụng source integrity enforcement qua AppProject.spec.sourceIntegrity cho đầu vào OCI generator.

Trong mã được đối chiếu, hàm xử lý source integrity của OCI generator trả về không có cấu hình xác minh. Vì vậy, **artifact có signature không đồng nghĩa generator đã kiểm tra signature đó**. [Known limitations và mã v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go).

Cần phân biệt:

~~~text
Digest:
  Giúp nhận diện nội dung.

Chữ ký:
  Gắn nội dung với danh tính/chính sách tin cậy theo cơ chế ký.

Registry authentication:
  Giới hạn ai đọc hoặc ghi.

Verification enforcement:
  Chặn nội dung không đáp ứng chính sách tại đường thực thi.
~~~

Một pipeline đã verify trước khi promote có thể là lớp kiểm soát bù đắp, nhưng phải mô tả chính xác điểm thực thi, quyền push và khả năng bypass. Nó không biến OCI generator thành tính năng verify mà release chưa có.

Nếu yêu cầu bắt buộc là controller phải chặn artifact không ký ngay tại lúc sinh tham số, kết luận phù hợp cho đường này ở mốc đối chiếu có thể là **chưa đáp ứng yêu cầu**, dù lab directory đã sinh Application thành công.

Với release mới hơn, kiểm tra lại tài liệu và thử âm bằng artifact không hợp lệ trong lab; không kéo giới hạn v3.6.0 sang mọi tương lai hoặc tự giả định giới hạn đã được sửa.

## 10. Polling, cache và webhook theo release

OCI generator có cơ chế requeue theo cấu hình và mặc định của release. Một khoảng polling không bảo đảm toàn bộ workload cập nhật trong đúng khoảng đó; còn cache, registry, render và sync.

Tài liệu release 3.6 mô tả webhook OCI generator cho GHCR với điều kiện event, repository và revision phù hợp. Không suy ra mọi registry phát cùng payload hoặc mọi media type đều tạo event được GHCR gửi.

Có hai đối tượng cần refresh khi cùng dùng artifact:

- ApplicationSet cần sinh lại tập Application.
- Application con cần cập nhật việc đọc source của nó.

Webhook của ApplicationSet và webhook API server cho source Application là hai đường khác nhau theo tài liệu. Một delivery tới một endpoint chưa chứng minh cả hai tầng đã cập nhật.

Bài lab ưu tiên polling với tag giữ bất biến để giảm biến số. Chỉ thêm webhook sau khi kiểm chứng cơ bản, rồi thử đúng registry, signature secret, event và revision matching của release đang dùng.

Không tắt xác minh webhook để làm một delivery pass mà chưa đánh giá ranh giới tin cậy.

## 11. Tập Application thay đổi khi bundle thay đổi

Bundle 1.0.0 có alpha và beta. Bundle 1.1.0 có alpha và gamma.

Nếu generator chuyển sang 1.1.0:

~~~text
Giữ định danh: oci-lab-alpha
Không còn được sinh: oci-lab-beta
Tạo mới về mặt khai báo: oci-lab-gamma
~~~

Nếu template child vẫn 1.0.0, gamma có thể trỏ tới path không có trong source cũ. Nếu đổi cả hai nhưng policy chặn delete, beta có thể còn live.

Review trước/sau cần gồm:

- Số lượng và định danh namespace/name.
- Source revision/path của từng child.
- Destination và project.
- Create/update/delete policy hiệu lực.
- Ignore/preserved fields.
- Owner reference và finalizer.
- Tác động lên namespace, PVC và dữ liệu.
- Digest được dùng thực tế ở từng tầng.

Không chỉ nói “đã nâng bundle từ 1.0 lên 1.1”. Đó chưa phải mô tả đầy đủ tác động vận hành.

## 12. Ma trận kiểm chứng khả năng hỗ trợ

| Ca kiểm tra | Bằng chứng mong muốn |
|---|---|
| Schema có oci | Field được nhận và giữ theo đúng CRD version |
| Controller/repo-server cùng hỗ trợ | Sinh directory/file thành công, không lỗi RPC hoặc generator |
| Artifact public hợp lệ | Preview đúng tập |
| Artifact private | Credential Argo CD pull được, không chỉ laptop |
| Sai credential hoặc CA | Lỗi rõ, không tự biến thành tập rỗng hợp lệ |
| Layer/media type không hỗ trợ | Bị từ chối đúng lớp |
| Pattern không khớp | Tập rỗng được phân biệt với lỗi registry |
| Missing key ở file record | Template báo lỗi theo hợp đồng |
| Tag bị đổi trong lab riêng | Quan sát digest/cache/refresh, đánh giá policy bất biến |
| Generator/child khác revision | Report phát hiện lệch ý định |
| Thêm/bỏ component | Preview phân loại tạo và không còn được sinh |
| Signature không hợp lệ | Xác định thực sự có enforcement ở đường đang dùng không |
| Registry tạm lỗi | Child live và quá trình reconcile được quan sát theo release |
| Downgrade hoặc rollback kế hoạch | Không để manifest oci ở runtime không hỗ trợ mà không có phương án |

Không cần chạy mọi ca gây lỗi trên production. Chọn registry/cluster lab dùng một lần và giữ quyền pull/push riêng.

Nếu chưa có môi trường cho một ca bắt buộc, ghi INSUFFICIENT_EVIDENCE thay vì suy từ câu trả lời của một lệnh khác.

## 13. Chọn dùng, hoãn hoặc fallback

### 13.1. Dùng trong phạm vi đã kiểm chứng

Phù hợp khi:

~~~text
Tất cả thành phần runtime/CRD hỗ trợ.
Artifact và registry đáp ứng hợp đồng.
Nguồn phát hành, credential và ranh giới quyền rõ.
Preview và workload lab đạt.
Giới hạn ký/xác minh phù hợp yêu cầu hoặc có kiểm soát bù đắp được chấp thuận.
Có retention, rollback và owner vận hành.
~~~

Kết luận phải gắn release/digest/cấu hình, không chỉ “OCI generator supported”.

### 13.2. Hoãn triển khai

Phù hợp khi runtime chưa hỗ trợ, cài đặt đang lệch phiên bản hoặc một yêu cầu bắt buộc như source verification chưa đáp ứng.

Không coi đây là lỗi bài học. Đánh giá đúng giới hạn và dừng ở kết luận có bằng chứng là một kết quả hoàn chỉnh của nhiệm vụ.

### 13.3. Phương án thay thế

| Nhu cầu | Lựa chọn cần đánh giá |
|---|---|
| Chưa có OCI generator nhưng cần tập Application | Giữ List/Git generator theo khả năng bản đang dùng |
| Muốn workload ở OCI nhưng inventory ở Git | Git/List generator sinh child OCI source nếu đường source được hỗ trợ |
| Cần bundle inventory được verify trước | Pipeline promotion/verification và nguồn Git được kiểm soát |
| Cần native OCI generator đầy đủ | Lập kế hoạch nâng cấp toàn bộ cài đặt phù hợp |
| Không muốn thêm nguồn động | Sinh inventory tĩnh được review và lưu trong Git |

Không gọi fallback là “OCI generator đã hoạt động”. Nó giải quyết một nhu cầu tương tự bằng một đường khác và cần bằng chứng tương ứng.

## 14. Chẩn đoán lỗi

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Unknown field oci | CRD/version served/strict validation |
| File được nhận nhưng không sinh | Binary controller, field có bị bỏ, conditions |
| Unimplemented hoặc lỗi RPC OCI | Repo-server/API/server lệch khả năng |
| Laptop pull được, Argo CD lỗi | Credential/CA/proxy/network của runtime |
| Unsupported media type/layers | Manifest/layer descriptor và cấu hình repo-server |
| Tập rỗng ngoài ý định | Pattern, archive root, artifact revision, dữ liệu thực |
| Name/path không đúng | Cấu trúc path Go Template, prefix, normalization |
| Child source không có path | Generator và child đang đọc khác bundle hoặc cấu trúc archive sai |
| Push tag mới không đổi output | Reference vẫn pin tag cũ, constraint/cache/refresh |
| Signature tồn tại nhưng nội dung vẫn được dùng | Điểm enforcement thực sự; giới hạn generator theo release |
| Bỏ component mà child còn | Delete policy, ignore/ownership, reconcile |
| Child bị xóa làm mất workload | Finalizer và vòng đời chưa được đánh giá |

Không tăng quyền cluster để sửa lỗi đọc OCI artifact. Không mở sourceRepos hoặc tắt TLS toàn cục để chữa một lỗi URL/credential chưa được xác định.

## 15. Mẫu kết luận đánh giá

~~~text
Môi trường và ngày đánh giá:
Phiên bản CLI:
Phiên bản API server:
Image/digest ApplicationSet controller:
Image/digest repo-server:
CRD version/schema:

Capability:
  Helm OCI:
  Application OCI source:
  ApplicationSet OCI generator:

Artifact:
  Registry/repository:
  Tag/digest:
  Layer/media type:
  Cấu trúc directory/file:
  Credential và CA:

Kết quả:
  Schema dry-run:
  Generate directory:
  Generate file nếu cần:
  Child source/manifest:
  Sync workload lab:
  Ca lỗi và vòng đời:
  Verification enforcement:

Kết luận:
  SUPPORTED_IN_TESTED_SCOPE / NOT_SUPPORTED / INSUFFICIENT_EVIDENCE
  Giới hạn còn lại:
  Quyết định dùng/hoãn/fallback:
  Owner và bước tiếp theo:
~~~

Chỉ dùng SUPPORTED_IN_TESTED_SCOPE khi các tiêu chí của phạm vi đã xác định có bằng chứng. Không tự điền PASS cho môi trường thật từ việc đọc release note.

## 16. Câu hỏi tự kiểm tra

1. Một Application dùng Helm OCI có chứng minh OCI generator được hỗ trợ không?
2. Mốc upstream nào được đối chiếu là bổ sung OCI generator?
3. Vì sao cần kiểm tra CRD và binary riêng?
4. Nâng CLI có giải quyết controller/repo-server cũ không?
5. Directory generator và file generator đọc hai loại đầu vào nào?
6. Tag giống số phiên bản có chắc bất biến không?
7. Vì sao generator revision và child targetRevision cần được review cùng nhau?
8. Pull trên laptop có chứng minh Argo CD pull được không?
9. Tại mốc v3.6.0, artifact có chữ ký có đồng nghĩa generator verify nó không?
10. Một webhook tới ApplicationSet có tự làm mọi Application con cập nhật source không?
11. Pattern không khớp khác lỗi registry như thế nào?
12. Khi chưa có đủ bằng chứng runtime, kết luận nào phù hợp hơn việc nói supported?
13. Nếu chưa nâng cấp, có thể tách inventory Git và workload OCI theo cách nào?
14. Vì sao rollback cần retention artifact và đánh giá dữ liệu workload?

Bài thực hành đạt mục tiêu khi người học đưa ra được kết luận theo bằng chứng phiên bản và thử nghiệm, đồng thời chỉ rõ giới hạn về artifact, quyền, xác minh nguồn và vòng đời.

## Tài liệu đối chiếu

- [Release Argo CD v3.6.0](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0)
- [OCI generator release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/applicationset/Generators-OCI/)
- [OCI source release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/user-guide/oci/)
- [OCI generator code v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go) và [ApplicationSet types v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/pkg/apis/application/v1alpha1/applicationset_types.go)
- [Feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/) và [upgrading v3.5–v3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/upgrading/3.5-3.6/)
- [ORAS push](https://oras.land/docs/commands/oras_push/), [resolve](https://oras.land/docs/commands/oras_resolve/) và [manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/)
