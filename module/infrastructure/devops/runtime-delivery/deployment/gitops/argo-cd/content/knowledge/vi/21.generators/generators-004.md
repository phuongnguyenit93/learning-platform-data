# Sử dụng Git file generator theo tệp dữ liệu cấu hình

Git file generator tạo tham số cho ApplicationSet từ nội dung các file JSON hoặc YAML trong Git. Nhờ đó, template triển khai dùng chung có thể giữ ổn định, còn từng đăng ký ứng dụng hoặc môi trường được quản lý bằng dữ liệu có lịch sử review riêng.

Điểm cần phân biệt là **file dữ liệu đầu vào của generator** và **nguồn manifest workload của Application**. Generator đọc file để biết cần sinh Application nào; Argo CD sau đó mới dùng source của Application để render và đối soát ứng dụng với cluster.

Bài thuộc chương **Generators** của module **DEVOPS_ARGO_CD**, hướng dẫn thiết kế file dữ liệu, chọn file, tham chiếu tham số, kiểm tra thay đổi và thực hành vận hành Git file generator.

## 1. Luồng xử lý từ file dữ liệu tới workload

Ví dụ một repository chứa hai nhóm nội dung:

```text
registrations/
  dev/
    catalog.json
  stage/
    catalog.json
workloads/
  catalog/
    dev/
      configmap.yaml
    stage/
      configmap.yaml
```

`registrations` mô tả ứng dụng cần đăng ký. `workloads` chứa tài nguyên Kubernetes được app tương ứng triển khai.

```mermaid
flowchart LR
    A[File JSON hoặc YAML trong Git] --> B[Git file generator chọn và đọc file]
    B --> C[Bộ tham số dữ liệu và path]
    C --> D[ApplicationSet template]
    D --> E[Application cụ thể]
    E --> F[Đọc source workload]
    F --> G[Render và sync vào cluster]
```

### File dữ liệu không bắt buộc là manifest Kubernetes

Một file có key application, environment và target có thể dùng làm đầu vào mà không có apiVersion hoặc kind. Nó không được áp dụng vào cluster như một ConfigMap chỉ vì có đuôi JSON/YAML.

Ngược lại, một manifest Kubernetes bị glob chọn nhầm có thể bị generator đọc như dữ liệu không phù hợp với template. Vì vậy cần phân tách rõ thư mục và pattern.

### Trong bài, một file object tương ứng một đăng ký

Thiết kế lab dùng mỗi file là một object chứa đủ dữ liệu để sinh một Application. Đây là hợp đồng của ví dụ để dễ kiểm tra số lượng và ownership.

Không chia các field bắt buộc của cùng đăng ký thành nhiều file rồi mong generator tự hợp nhất chúng. Những file độc lập được chọn không tự trở thành các lớp override của cùng một object.

## 2. Thiết kế hợp đồng dữ liệu trước khi viết template

File `registrations/dev/catalog.json`:

```json
{
  "application": {
    "name": "catalog",
    "path": "workloads/catalog/dev",
    "revision": "main"
  },
  "environment": "dev",
  "target": {
    "namespace": "file-lab-dev"
  },
  "owner": "platform-lab"
}
```

File `registrations/stage/catalog.json`:

```json
{
  "application": {
    "name": "catalog",
    "path": "workloads/catalog/stage",
    "revision": "main"
  },
  "environment": "stage",
  "target": {
    "namespace": "file-lab-stage"
  },
  "owner": "platform-lab"
}
```

Hợp đồng mẫu:

| Field | Ý nghĩa | Kiểm tra cần có |
|---|---|---|
| application.name | Tên logic của ứng dụng | Đúng định dạng và thuộc đăng ký được cấp |
| application.path | Path workload trong source repo | Tồn tại và phù hợp app/môi trường |
| application.revision | Revision workload | Tồn tại và đủ điều kiện sử dụng |
| environment | Môi trường được khai báo | Giá trị được phép, khớp path/đích |
| target.namespace | Namespace workload | Đã cấp và thuộc phạm vi project |
| owner | Owner để theo dõi | Được quản lý theo quy tắc của tổ chức |

### Parse được JSON chưa có nghĩa dữ liệu đúng nghiệp vụ

Template có thể tìm được application.path nhưng path ấy trỏ tới một ứng dụng khác. Một namespace có định dạng hợp lệ vẫn có thể chưa được cấp.

Schema/CI cần kiểm tra field bắt buộc, kiểu, field lạ và các quan hệ như dev phải đi cùng namespace/path dev. Git file generator không tự hiểu toàn bộ hợp đồng nghiệp vụ này.

### YAML có thể biểu diễn cùng dữ liệu

Nếu chọn YAML thay JSON, cấu trúc tương ứng là:

```yaml
application:
  name: catalog
  path: workloads/catalog/dev
  revision: main
environment: dev
target:
  namespace: file-lab-dev
owner: platform-lab
```

Pattern cần chọn đúng phần mở rộng đang dùng. Nếu cùng giữ cả JSON và YAML cho một đăng ký và chọn cả hai, phải kiểm tra chúng có tạo kết quả trùng hay không.

Không đặt Secret, bearer token hoặc kubeconfig vào những file cấu hình này. Credential đọc nguồn/triển khai được quản trị bằng cơ chế riêng của bản cài.

## 3. ApplicationSet đầy đủ dùng Git file generator

Ví dụ dùng một repository cho cả dữ liệu đăng ký và workload để lab gọn:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: file-generator-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/training/file-generator-labs.git
        revision: main
        requeueAfterSeconds: 180
        files:
          - path: registrations/*/*.json
  template:
    metadata:
      name: 'file-{{.application.name}}-{{.environment}}'
      labels:
        lesson: git-file-generator
        environment: '{{.environment}}'
        owner-team: '{{.owner}}'
      annotations:
        example.com/registration-file: '{{.path.path}}/{{.path.filename}}'
    spec:
      project: file-generator-lab
      source:
        repoURL: https://git.example.com/training/file-generator-labs.git
        targetRevision: '{{.application.revision}}'
        path: '{{.application.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.target.namespace}}'
```

Thay URL bằng repository thật; chuẩn bị project/namespace và credential phù hợp. Lab không bật automated sync để tách bước sinh Application khỏi bước triển khai workload.

Git file generator hỗ trợ đọc nội dung JSON/YAML từ các file được chọn trong repository. [Git Generator — Files](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-generator-files).

### Hai revision dù cùng một repository

| Field | Nguồn mà nó điều khiển |
|---|---|
| generators.git.revision: main | Revision để tìm và đọc file registrations |
| template.spec.source.targetRevision | Revision để Application đọc workload |

Hai giá trị không tự đồng bộ với nhau. File đăng ký ở main có thể yêu cầu workload tại một commit cụ thể khác.

Nếu cần truy vết hoặc tái tạo kết quả, ghi cả revision dữ liệu generator và revision workload. Chỉ ghi “đã deploy main” là chưa phân biệt được hai tầng.

### Project/repo/server được cố định có chủ đích

Ví dụ cho dữ liệu chọn path, revision và namespace trong một phạm vi lab. Nó không nhận project hoặc repo tùy ý từ từng file.

Nếu cần project động, cần đánh giá thêm quyền quản trị nguồn generator, credential và giới hạn API theo phiên bản. Không biến field project thành dữ liệu tự phục vụ chỉ bằng thêm một biểu thức template.

## 4. Đọc tham số lồng nhau với Go template

Trong ví dụ, application là object. Với Go template, đọc bằng:

```gotemplate
{{.application.name}}
{{.application.path}}
{{.target.namespace}}
```

Không mặc định phải tạo một key JSON literal tên `application.name`. Object lồng nhau và key có dấu chấm là hai cấu trúc dữ liệu khác nhau.

Mã kiểm chứng upstream thể hiện nhánh Go template giữ object lồng nhau cùng metadata path; nhánh fasttemplate có cách biểu diễn key phẳng khác. [Git generator parameter tests](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/git_test.go).

### Bật kiểm tra key thiếu

```yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
```

Nếu một đăng ký thiếu target.namespace mà template tra field đó, hãy sửa dữ liệu theo hợp đồng. Không tắt kiểm tra để tiếp tục với một đích rỗng ngoài ý định.

Với field thực sự tùy chọn, dùng cách lookup có fallback phù hợp, ví dụ `dig`, và định nghĩa rõ ý nghĩa của giá trị mặc định. Các giới hạn và cách sử dụng được mô tả trong [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Kiểu dữ liệu còn phải khớp field Application

Một giá trị number/boolean trong JSON không tự phù hợp mọi chỗ dùng. Label/annotation cần giá trị chuỗi; field boolean của Application không nhận một biểu thức chuỗi chỉ vì dữ liệu input là boolean.

Khi cần tạo danh sách hoặc object có điều kiện, dùng cơ chế templating phù hợp như templatePatch và kiểm tra Application cuối. Không cần thêm cơ chế đó cho dữ liệu lab đang chỉ ánh xạ các field chuỗi.

### Tránh tên key trùng metadata của generator

Trong hợp đồng, không dùng `path` làm dữ liệu nghiệp vụ riêng vì generator cung cấp metadata path. Dùng tên rõ như `application.path` như trong ví dụ.

Tương tự, nếu dùng `git.values` hoặc pathParamPrefix, thống nhất tên để dữ liệu file không tranh cùng vùng tham số với metadata/giá trị bổ sung.

## 5. Metadata path giúp biết file nào sinh app

Với file:

```text
registrations/dev/catalog.json
```

những biểu thức Go template thường dùng:

| Biểu thức | Giá trị theo ví dụ |
|---|---|
| .path.path | registrations/dev |
| .path.basename | dev |
| .path.filename | catalog.json |
| index .path.segments 0 | registrations |
| index .path.segments 1 | dev |
| .path.basenameNormalized | dev |
| .path.filenameNormalized | catalog.json theo quy tắc chuẩn hóa được hỗ trợ |

`basename` là tên thư mục cuối chứa file; `filename` mới là tên file. Không dùng basename để lấy catalog khi file nằm trong thư mục dev.

### Path dữ liệu không tự là source path workload

Nếu đặt:

```yaml
source:
  path: '{{.path.path}}'
```

Application sẽ trỏ vào `registrations/dev` theo ví dụ, nơi chứa dữ liệu đăng ký. Nó không tự tìm tới `workloads/catalog/dev`.

Bài dùng `.application.path` để chỉ workload và dùng `.path.path/.path.filename` cho annotation truy vết. Hai nhiệm vụ được biểu đạt riêng.

### pathParamPrefix thay vùng metadata path

Nếu Git generator có:

```yaml
pathParamPrefix: registration
```

thì với Go template, metadata path được đọc qua dạng:

```gotemplate
{{.registration.path.path}}
{{.registration.path.basename}}
{{.registration.path.filename}}
```

Các field application/environment trong nội dung file vẫn được dùng theo hợp đồng của chúng. Prefix hữu ích khi kết hợp nhiều Git generator để tránh đụng metadata path; không cần thêm nếu chỉ có một nguồn và chưa có xung đột.

### git.values là dữ liệu bổ sung có prefix values

Ví dụ bổ sung tên thư mục môi trường:

```yaml
git:
  repoURL: https://git.example.com/training/file-generator-labs.git
  revision: main
  files:
    - path: registrations/*/*.json
  values:
    directoryEnvironment: '{{.path.basename}}'
```

Template đọc `.values.directoryEnvironment`. Đây không tự là Helm values; chỉ là dữ liệu generator được ánh xạ vào nơi cần dùng.

Nếu dữ liệu file cũng có environment, kiểm tra hai nguồn có khớp nhau. Không tự ưu tiên tên thư mục rồi che việc nội dung file ghi sai môi trường.

## 6. Chọn file bằng pattern và exclude

Trong lab:

```yaml
files:
  - path: registrations/*/*.json
```

ý định là chọn các file đăng ký dưới thư mục môi trường. Tuy nhiên, phải đối chiếu hành vi glob thực tế của phiên bản/cấu hình đang chạy.

### Globbing cũ có thể khớp sâu hơn dự kiến

Tài liệu nêu cách glob cũ có tính tham lam: một pattern có `*` có thể lấy file ở những cấp sâu hơn cách người viết hiểu. Cơ chế glob mới dùng doublestar và được điều khiển bằng tham số của ApplicationSet controller. Không giả định mặc định giống nhau ở mọi bản cài. [Git File Generator Globbing](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git-File-Globbing/).

Vì vậy, thêm một file archive hoặc nested config có thể làm số app thay đổi nếu nó bị chọn. Kiểm tra tập file/đầu ra, nhất là khi đổi pattern hoặc nâng cấp cấu hình globbing.

### Bắt đầu bằng path cụ thể nếu cần giảm phạm vi

Trong lab chỉ có hai đăng ký, có thể khai báo tường minh:

```yaml
files:
  - path: registrations/dev/catalog.json
  - path: registrations/stage/catalog.json
```

Cách này làm tập chọn ban đầu dễ đánh giá. Khi mở rộng sang pattern, preview sự khác biệt trước khi dùng cho tập app đang chạy.

### Exclude phải được đọc như thay đổi tập đầu vào

Ví dụ loại đăng ký stage:

```yaml
files:
  - path: registrations/*/*.json
  - path: registrations/stage/catalog.json
    exclude: true
```

Xác minh stage không còn trong kết quả chọn theo bản cài. Không dùng exclude để “ẩn” app khỏi UI mà quên nó có thể rời tập Application mong muốn.

Tách cấu hình nháp/archive ra ngoài vùng được generator quét thường dễ hiểu hơn một mạng pattern bao gồm/loại trừ chồng nhau.

## 7. Một file dữ liệu không phải lớp merge tự động

Giả sử repository có:

```text
registrations/dev/catalog.json
registrations/dev/catalog-overrides.json
```

Nếu cả hai được chọn, không suy file thứ hai sẽ bổ sung field cho file thứ nhất. Trong mô hình bài, mỗi object đăng ký cần đủ dữ liệu theo hợp đồng; một file chỉ chứa vài field override có thể làm template lỗi hoặc tạo danh tính không mong muốn.

### Nếu cần defaults dùng một cơ chế rõ ràng

Có thể đặt giá trị ổn định trong template, dùng fallback cho field tùy chọn hoặc thiết kế nguồn dữ liệu/kết hợp generator phù hợp. Chọn một cơ chế rồi kiểm tra kết quả; đừng dựa vào thứ tự tên file như thứ tự áp dụng override.

Không coi `catalog-01.json` và `catalog-02.json` là workflow triển khai hai bước.

### Kiểm tra tên Application trên toàn bộ tập

Hai file khác tên có thể cùng chứa:

```json
{
  "application": {
    "name": "catalog"
  },
  "environment": "dev"
}
```

Nếu công thức tên dùng app/environment, chúng muốn sinh cùng một Application. Generator không tự làm tên duy nhất bằng cách thêm filename.

Ngược lại, nếu tên app phụ thuộc filename hoặc thư mục, rename file có thể đổi danh tính Application. Chốt công thức tên ổn định và đánh giá tác động trước khi sắp xếp repository.

### Kiểm tra cả danh tính workload

Hai Application có tên khác nhau vẫn có thể trỏ cùng source và namespace, cùng render một ConfigMap/Deployment. Kiểm tra resource identity sau render để tránh nhiều nguồn cùng muốn quản lý một object.

Metadata file và label owner giúp điều tra nhưng không tự là khóa ngăn xung đột.

## 8. Phát hiện thay đổi: revision, polling, cache và webhook

Generator đọc file tại `git.revision` đã cấu hình. Nếu revision là một commit cố định, commit mới trên main không tự trở thành dữ liệu của bộ sinh cho tới khi cấu hình revision đổi.

Nếu theo dõi nhánh, thay đổi cần được push/merge vào đúng nhánh ấy. Một file mới ở working tree local hoặc ở nhánh PR khác chưa phải input của ApplicationSet đang chạy.

### Polling không phải cam kết thời gian triển khai

Git generator có khoảng requeue và dùng repo-server để lấy danh sách/file. Tài liệu mô tả mặc định thường là ba phút, có thể được cấu hình toàn cục hoặc qua requeueAfterSeconds; cache giải quyết revision còn ảnh hưởng việc nhìn thấy thay đổi.

Giá trị `180` trong ví dụ chỉ đặt khoảng kiểm tra theo thiết kế, không bảo đảm workload sẽ cập nhật trong đúng 180 giây. Còn bước sinh app, đọc nguồn workload, điều kiện sync và tải hệ thống.

Mã cấu hình requeue của Git generator ở [Git generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/git.go).

### Refresh ApplicationSet khác refresh một Application

Khi cần refresh có chủ đích trong lab:

```bash
kubectl annotate applicationset file-generator-lab -n argocd argocd.argoproj.io/application-set-refresh=true --overwrite
```

Annotation refresh của ApplicationSet kích hoạt làm mới bộ sinh theo cơ chế tài liệu; controller gỡ annotation sau reconcile. Nó không phải lệnh sync workload.

Refresh/hard refresh Application con phục vụ vòng xử lý app đó, không thay việc kiểm tra phạm vi file mà ApplicationSet đang đọc.

### Webhook của ApplicationSet có cấu hình riêng

Có thể cấu hình webhook cho bộ sinh để giảm chờ polling. Endpoint/service webhook ApplicationSet cần được đánh giá riêng với webhook API server dùng cho Application.

Không chỉ thấy Git provider báo gửi event thành công rồi kết luận đúng controller đã nhận, đúng revision đã được đọc và workload đã được sync. Nối bằng chứng theo từng bước của luồng.

## 9. Chuẩn bị quyền và project cho lab

Dùng instance Argo CD thực hành riêng có ApplicationSet controller, CLI/CRD tương thích. Chuẩn bị namespace `file-lab-dev` và `file-lab-stage` trước; không đặt nguồn thật đang phục vụ người dùng vào lab.

Project mẫu:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: file-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/file-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: file-lab-dev
    - server: https://kubernetes.default.svc
      namespace: file-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL thống nhất với generator và Application source. Project cho phép loại resource mà lab dùng, không dành cho mọi manifest tùy ý.

### Credential đọc repository là điều kiện riêng

Nếu dùng private repository, cấu hình quyền đọc qua cơ chế quản trị credential của Argo CD. Trong mô hình có repository generator và workload khác nhau, xác minh cả hai đường đọc.

Một template hợp lệ không tạo credential. Một repo đọc được cũng không tự chứng minh Application được project cho phép dùng source/destination ấy.

### Quyền sửa file có thể tác động triển khai

Người sửa registrations có thể đổi path, revision hoặc namespace tùy hợp đồng/template. Quản trị quyền Git và review theo mức ảnh hưởng của các field được mở.

Giữ project/repo/cluster cố định khi không có nhu cầu cho biến thiên. Tài liệu nhấn mạnh kiểm soát nguồn mà ApplicationSet generator tiêu thụ. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 10. Lab: từ hai file đăng ký tới hai ConfigMap

### 10.1. Chuẩn bị workload

File `workloads/catalog/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: file-lab-dev
data:
  environment: dev
  release: v1
```

File `workloads/catalog/stage/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: file-lab-stage
data:
  environment: stage
  release: v1
```

Commit/push workload cùng hai JSON đăng ký ở phần 2 tới revision mà generator theo dõi. Các thư mục workload của lab là YAML thường, không cần Kustomize file.

### 10.2. Preview ApplicationSet

Lưu manifest phần 3 vào file lab, ví dụ `file-generator-lab.yaml`. Với phiên bản, kết nối và quyền hỗ trợ:

```bash
argocd appset generate file-generator-lab.yaml -o yaml
```

Lệnh tạo đầu ra Application từ template; không mặc định đây là bộ render offline không cần API/credential. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Kết quả cần đối chiếu:

| Application | Source path | Destination | Annotation file |
|---|---|---|---|
| file-catalog-dev | workloads/catalog/dev | file-lab-dev | registrations/dev/catalog.json |
| file-catalog-stage | workloads/catalog/stage | file-lab-stage | registrations/stage/catalog.json |

Cả hai dùng project file-generator-lab và repo workload đã thay đúng URL. Không có app từ file nháp hoặc thư mục ngoài ý định.

### 10.3. Tạo và đọc Application thực tế

Đưa ApplicationSet vào cluster bằng nguồn quản trị lab đã được cấp. Sau reconcile, đọc:

```bash
kubectl get applicationset file-generator-lab -n argocd -o yaml
kubectl get application file-catalog-dev -n argocd -o yaml
kubectl get application file-catalog-stage -n argocd -o yaml
```

Kiểm tra condition, spec cuối, annotation nguồn file và ownerReferences. Không tạo Application con thủ công để che việc generator chưa sinh đúng.

### 10.4. Sync baseline có chủ đích

Với danh tính có quyền đúng phạm vi, xem source/diff trước khi đồng bộ:

```bash
argocd app get file-catalog-dev --refresh
argocd app sync file-catalog-dev
argocd app wait file-catalog-dev --sync --health --timeout 180
argocd app get file-catalog-stage --refresh
argocd app sync file-catalog-stage
argocd app wait file-catalog-stage --sync --health --timeout 180
```

Đọc ConfigMap bằng quyền Kubernetes phù hợp:

```bash
kubectl get configmap catalog-settings -n file-lab-dev -o yaml
kubectl get configmap catalog-settings -n file-lab-stage -o yaml
```

Đối chiếu environment, release và metadata tracking. Hai object cùng tên nhưng khác namespace vẫn là hai danh tính resource riêng.

Nếu wait hết thời gian, đọc lỗi thực tế thay vì coi timeout tự chứng minh generator đã hoặc chưa hoạt động.

## 11. Lab thay đổi dữ liệu và kiểm chứng tập file

### 11.1. Đổi revision workload trong một file

Tạo commit workload mới và ghi lại SHA thật. Sửa `application.revision` của riêng đăng ký dev sang SHA ấy, merge vào nhánh dữ liệu đang được theo dõi.

Sau khi generator nhận thay đổi, tên Application và destination cần giữ nguyên, source revision dev đổi đúng ý định. Stage không tự nhận cùng SHA chỉ vì cùng dùng template.

Vì lab manual sync, việc Application đã cập nhật revision chưa có nghĩa ConfigMap live đã đổi. Đồng bộ có chủ đích để hoàn tất vòng kiểm chứng.

### 11.2. Thêm một đăng ký billing/dev

Chuẩn bị `workloads/billing/dev` với ConfigMap `billing-settings` trong `file-lab-dev`, rồi thêm `registrations/dev/billing.json` theo cùng hợp đồng:

```json
{
  "application": {
    "name": "billing",
    "path": "workloads/billing/dev",
    "revision": "main"
  },
  "environment": "dev",
  "target": {
    "namespace": "file-lab-dev"
  },
  "owner": "platform-lab"
}
```

Nếu đang dùng pattern registrations/*/*.json, tập dự kiến tăng thành ba app với `file-billing-dev`. Nếu đang dùng hai path tường minh, file mới chưa thuộc tập chọn; cần sửa phạm vi có chủ đích.

Đối chiếu cả hai tình huống trong preview để thấy dữ liệu và cơ chế chọn file đều quyết định đầu vào.

### 11.3. Thử lỗi ngoài baseline

Dùng branch/file thử chưa áp dụng để kiểm tra JSON lỗi cú pháp, thiếu field bắt buộc và trùng tên Application. Lưu kết quả từng lớp: parse, render hay kiểm tra tập danh tính.

Thử một file nested ở vị trí ngoài ý định trong môi trường preview để đối chiếu hành vi glob. Không thêm dữ liệu thử vào nhánh đang được controller dùng nếu nó có thể tạo app thật ngoài phạm vi lab.

### 11.4. Rename và xóa file cần được xem riêng

Công thức tên hiện tại dùng nội dung application.name/environment, không trực tiếp dùng filename. Rename trong phạm vi vẫn được chọn và giữ nguyên nội dung có thể giữ tên app; nhưng annotation nguồn file đổi.

Nếu rename làm file rời pattern, hoặc công thức tên dùng path/filename, tác động có thể khác. So sánh tập trước/sau thay vì cho rằng một thao tác tổ chức thư mục không ảnh hưởng triển khai.

## 12. Xóa file, exclude và lifecycle của Application

File biến mất khỏi revision/phạm vi generator có thể làm Application rời tập mong muốn. Controller có xóa/cập nhật Application hay không còn phụ thuộc chính sách của ApplicationSet.

Workload được giữ hoặc bị dọn khi Application/ApplicationSet bị xóa còn liên quan ownerReferences, finalizer và cách xóa. Manual sync hoặc prune false không tự là cam kết bảo vệ mọi tài nguyên trong các đường xóa ấy. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Không dùng xóa registration để tạm dừng app

Nếu muốn ngừng đồng bộ, dùng cơ chế sync phù hợp với nguồn quản lý. Xóa file là thay đổi tập đăng ký, không phải một thao tác pause tương đương.

Cũng không dùng exclude để giấu lỗi app khỏi danh sách mà chưa xét tác động lifecycle.

### Thu hồi theo danh tính đã kiểm kê

Trước khi bỏ một đăng ký, ghi Application, workload/data, consumer và owner tương ứng. Chọn cách dọn/giữ tài nguyên theo yêu cầu rồi xác nhận nguồn không sinh lại app ngoài ý định.

Khôi phục file không tự khôi phục dữ liệu đã bị xóa hoặc undo side effect của workload. Dữ liệu ứng dụng cần có phương án phục hồi riêng khi phù hợp.

## 13. Điều tra lỗi theo từng bước của luồng

| Quan sát | Điều nên kiểm tra |
|---|---|
| File mới không được phát hiện | Đã push đúng revision, pattern/exclude, globbing, polling/cache |
| Repo không đọc được | URL, quyền credential, kết nối và project scope phù hợp |
| JSON/YAML parse lỗi | Nội dung file thực ở revision controller đọc và schema mong muốn |
| Thiếu key khi render | Cấu trúc lồng nhau, tên field, Go template và dữ liệu từng đăng ký |
| App trỏ vào thư mục đăng ký | Có dùng path metadata thay workload path không? |
| Hai file thành cùng tên app | Công thức metadata.name và toàn bộ bộ tham số |
| Lấy nhiều file ngoài ý định | Glob cũ/mới, thư mục nested và phạm vi include/exclude |
| Annotation file đúng nhưng namespace sai | target trong dữ liệu và namespace thật của workload |
| Application có nhưng workload chưa đổi | Revision/source cuối, manual/auto-sync, policy và operation |
| Webhook thành công nhưng app không đổi | Event tới đúng webhook ApplicationSet, ref, pattern và reconcile |
| Xóa/rename file làm app biến mất | Tập kết quả và chính sách lifecycle |

### Không kết luận từ một lỗi không cùng lớp

Credential lỗi không chứng minh pattern đã loại file đúng. AppProject chặn sync không chứng minh dữ liệu generator sai. Application chưa sync không chứng minh file chưa được đọc.

Chọn một đăng ký rồi lần theo Git revision → file được chọn → dữ liệu → Application spec → workload render → resource live. Giữ bằng chứng ở đúng lớp để sửa đúng nguyên nhân.

### Không in dữ liệu nhạy cảm vào bản debug

Dù file đăng ký không chứa Secret theo thiết kế, log/manifest liên quan có thể chứa thông tin nội bộ hoặc nội dung nguồn. Chỉ thu thập phần cần thiết và dùng quyền truy cập phù hợp cho artifact điều tra.

Không khắc phục bằng cách nới wildcard project/repo/destination hàng loạt trước khi hiểu lỗi.

## 14. Kết quả cần đạt

Bạn cần chỉ ra được file nào được generator chọn, key nào đến từ nội dung file, key nào là metadata path và field nào trong Application sử dụng chúng. Đồng thời phải phân biệt revision dữ liệu với revision workload và kiểm tra cả số lượng lẫn danh tính app được sinh.

Git file generator hiệu quả khi dữ liệu cấu hình có hợp đồng rõ, pattern có phạm vi được kiểm chứng, template dễ đọc và thay đổi đi qua review theo mức quyền. Khi thêm, sửa, rename hoặc xóa file, hãy đánh giá tập Application cuối cùng và vòng đời workload mà tập ấy quản lý.