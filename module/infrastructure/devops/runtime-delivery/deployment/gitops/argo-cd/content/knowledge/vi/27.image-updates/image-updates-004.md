# Giới hạn phiên bản bằng chiến lược cập nhật và bộ lọc tag

Một registry có thể đồng thời chứa bản stable, release candidate, image debug, tag theo nhánh và tag trỏ lại cùng một nội dung. “Chọn image mới nhất” vì thế chưa phải một chính sách đủ rõ. Cần xác định tập phiên bản được phép, cách xếp thứ tự trong tập đó và cách thay đổi được đưa vào desired state của Argo CD.

Bài này dùng Argo CD Image Updater để giới hạn ứng viên bằng chiến lược và tag filter. Ta phân biệt SemVer, thời điểm build, thứ tự tên và digest, rồi thử một chính sách chỉ cho cập nhật patch stable trong nhánh 1.26. Phần chọn ứng viên được kiểm tra trước khi bật write-back.

## 1. Phạm vi phiên bản và cú pháp sử dụng

Argo CD và Argo CD Image Updater là hai thành phần riêng. Argo CD đối soát manifest; Image Updater tìm image phù hợp và cập nhật cấu hình theo write-back method được chọn. Cài Argo CD không tự có toàn bộ controller/CRD của Image Updater.

Ví dụ trong bài dùng cấu hình `ImageUpdater` CRD của dòng v1.x theo tài liệu stable hiện hành. Kiểm tra phiên bản controller **và CRD đang cài** trước khi dùng:

```powershell
argocd-image-updater version
kubectl --context gitops-lab get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context gitops-lab explain imageupdaters.spec.applicationRefs.images.commonUpdateSettings --api-version=argocd-image-updater.argoproj.io/v1alpha1
```

Lệnh version ở máy bạn cho biết binary local, chưa chứng minh controller dùng cùng phiên bản. Đối chiếu image/version của controller theo thông tin cài đặt nền tảng.

Tài liệu hiện phân biệt v1.x dùng CRD với v0.x chủ yếu dùng annotation. `spec.namespace` đã được loại khỏi API hiện hành; namespace tìm Application lấy từ `ImageUpdater.metadata.namespace`. Không chép field cũ hoặc trộn hai mô hình tùy tiện. Xem [Image Updater Overview](https://argocd-image-updater.readthedocs.io/en/stable/).

Nếu hệ thống vẫn ở v0.x hoặc CRD v1.x cũ, dùng tài liệu tương ứng và kế hoạch migration riêng. Bài không yêu cầu nâng controller/CRD của hệ thống chỉ để chạy một ví dụ.

## 2. Từ registry tới một image được chọn

Có thể hình dung logic chính sách như sau:

```mermaid
flowchart LR
    R[Repository image đã chọn] --> T[Các tag hoặc tag cố định]
    T --> F[Constraint và allow/ignore filter]
    F --> P[Điều kiện platform và truy cập]
    P --> S[Chiến lược chọn ứng viên]
    S --> W[Write-back cấu hình]
    W --> A[Argo CD render và sync theo policy]
    A --> K[Workload rollout và kiểm tra runtime]
```

Đây là mô hình để suy luận, không phải cam kết thứ tự gọi API nội bộ của mọi phiên bản. Một số chiến lược cần đọc thêm manifest metadata/digest, còn `digest` theo dõi một tag đã chỉ định.

Có ba câu hỏi độc lập:

1. **Được xét:** tag/reference nào thuộc chính sách?
2. **Được chọn:** ứng viên nào thắng theo chiến lược?
3. **Được triển khai/chấp nhận:** write-back, review, sync và kiểm tra runtime có đạt yêu cầu không?

Tag khớp regex chưa chứng minh đã qua kiểm thử. Image được chọn chưa chứng minh Git đã được ghi hoặc cluster đã pull thành công. Giữ các trạng thái này riêng khi quan sát và báo kết quả.

## 3. Chọn đúng chiến lược

| Chiến lược | Dữ liệu dùng để chọn | Phù hợp với | Điều không nên giả định |
| --- | --- | --- | --- |
| `semver` | Thứ tự phiên bản semantic trong constraint | Tag dạng 1.26.2, giới hạn major/minor/patch | Thời điểm push quyết định phiên bản cao hơn |
| `newest-build` | Metadata thời điểm build của image | Tag commit/build không mang SemVer | Tag vừa được gắn/push luôn là image build mới nhất |
| `alphabetical` | Thứ tự chuỗi tag | Tên có quy tắc cố định và thứ tự chữ tương ứng thứ tự phát hành | `build-10` tự được hiểu là số lớn hơn `build-9` |
| `digest` | Digest của một tag đã chỉ định | Tag mutable như một kênh development được quản trị | Nó tự tìm SemVer cao nhất trong nhiều tag |
| `calver` | Các thành phần lịch/số theo layout | Tag theo ngày/lịch với định dạng đã quy định | Layout là tag hiện tại hoặc SemVer constraint |

Tài liệu stable hiện có các tên trên. `latest` là alias cũ của `newest-build`, còn `name` là alias cũ của `alphabetical`; nên dùng tên mới và kiểm tra tính năng theo phiên bản. Xem [Update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/).

`latest` cũng có thể là **tên tag**. Đừng nhầm `updateStrategy: newest-build` với việc theo tag `latest` bằng `digest`: hai chính sách này chọn dữ liệu khác nhau.

## 4. SemVer constraint giới hạn nhánh phát hành

### 4.1. Chọn constraint theo ý định

| Ý định | Constraint ví dụ | Phạm vi chính |
| --- | --- | --- |
| Chỉ patch của 1.26 | `1.26.x` | Các bản trong minor 1.26 |
| Các minor của major 1 | `1.x` | Không tự nhận major 2 |
| Khoảng rõ cận dưới/cận trên | `>=1.26.0 <1.27.0` | Giới hạn biểu đạt tường minh |
| Một phiên bản cụ thể | `1.26.2` | Chọn đúng version theo chính sách parser |

Trong CRD, constraint được đặt ở phần tag của `imageName` khi dùng `semver`:

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:1.26.x
    commonUpdateSettings:
      updateStrategy: semver
```

`1.26.x` ở đây là cấu hình chọn phiên bản cho updater, không phải image tag để Kubernetes pull trực tiếp. Updater chọn một tag thực tế rồi ghi giá trị đó vào cấu hình triển khai.

Các toán tử/version constraint dựa trên thư viện SemVer được công cụ sử dụng; khi cần các khoảng phức tạp, kiểm tra bằng binary cùng phiên bản thay vì tự viết phép so sánh chuỗi. Xem [Masterminds SemVer constraints](https://github.com/Masterminds/semver#checking-version-constraints).

### 4.2. Stable và prerelease là hai quyết định

Tag `1.26.9-rc.1` không tự được phép chỉ vì có phần số 1.26.9. Muốn theo prerelease cần constraint cho phép theo chính sách parser, chẳng hạn mẫu `1.26.x-0` được tài liệu hỗ trợ. Sau đó bộ lọc tag vẫn có thể loại nó.

Một cấu hình chỉ mở prerelease ở constraint nhưng `allowTags` chỉ chấp nhận `X.Y.Z` sẽ vẫn không xét tag RC. Ngược lại, regex chấp nhận `-rc` không tự làm SemVer constraint stable cho phép prerelease.

Prefix `v` có thể được SemVer xử lý như version tương ứng, nhưng regex thấy nguyên tên tag. Constraint có thể chấp nhận `v1.26.2` trong khi regex chỉ dành cho `1.26.2` loại nó. Chính sách nên thống nhất quy ước đặt tag để tránh hai cách viết gây khó truy vết.

## 5. allowTags và ignoreTags là hai loại pattern khác nhau

### 5.1. Allow filter là match function

Cấu hình ở cấp image:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  allowTags: 'regexp:^1[.]26[.][0-9]+$'
```

`regexp:` chỉ rõ hàm so khớp. Dùng `^` và `$` để giới hạn toàn bộ tên tag theo ý định; nếu chỉ viết một đoạn `1.26`, regex có thể khớp một phần tên ngoài dự kiến. Ký tự `[.]` trong ví dụ là dấu chấm thật, tránh nhầm `.` với ký tự bất kỳ hoặc escaping qua YAML/shell.

`allowTags: any` không lọc tên. Khi không cấu hình filter, không nên suy rằng công cụ tự chỉ chọn tag được tổ chức coi là stable. Match function/regex sai không phải cách mở mọi tag; tài liệu nêu tag sẽ không khớp để tránh chọn nhầm. Xem [Filtering tags](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#filtering-tags).

### 5.2. Ignore filter là danh sách glob

```yaml
commonUpdateSettings:
  ignoreTags:
    - '1.26.3'
    - '*-debug'
    - '*-rc.*'
```

Trong CRD, `ignoreTags` là danh sách chuỗi. Các phần tử là glob, không phải regex. `*-debug` có nghĩa khác một biểu thức chính quy; không chép `regexp:...` vào đây rồi kỳ vọng nó được hiểu như allow filter.

Glob theo cú pháp được công cụ dẫn chiếu từ Go `path.Match`; xem [path.Match](https://pkg.go.dev/path#Match). Cùng ký tự `*` có ý nghĩa khác giữa glob và regex, nên nên ghi rõ loại pattern khi review.

Nếu tag vừa khớp allow vừa nằm trong ignore, nó không thuộc tập được chọn. `ignoreTags: ['*']` có thể dùng để ngăn xem xét tất cả tag cho image trong phạm vi cấu hình đó. Nó không hoàn tác một image đã được ghi/deploy trước đó. Xem [Ignoring certain tags](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#ignoring-certain-tags).

### 5.3. Constraint không có cùng ý nghĩa ở mọi chiến lược

| Chiến lược | Phần sau dấu `:` trong `imageName` |
| --- | --- |
| `semver` | Version constraint |
| `digest` | Tag cụ thể cần theo dõi |
| `calver` | Layout theo lịch của chiến lược |
| `newest-build`, `alphabetical` | Không dùng nó như SemVer constraint để giới hạn tập tag |

Vì vậy, đổi `updateStrategy` từ semver sang newest-build mà giữ `imageName: repo:1.26.x` không giữ nguyên giới hạn patch 1.26. Cần thiết kế allow filter phù hợp hoặc giữ semver nếu ý định là chọn version lớn nhất trong nhánh.

Filter quyết định tập ứng viên theo tên; strategy quyết định cách chọn trong tập ấy. Đừng dùng regex để tự giả lập toàn bộ phép so sánh SemVer khi công cụ đã có strategy phù hợp.

## 6. Các chiến lược khác và lỗi suy luận thường gặp

### 6.1. newest-build theo ngày build

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web
    commonUpdateSettings:
      updateStrategy: newest-build
      allowTags: 'regexp:^main-[0-9a-f]{12}$'
```

Mẫu chỉ xét tag có prefix `main-` và đúng 12 ký tự hex. Nó không chứng minh 12 ký tự đó thuộc một source commit đã được phép hoặc build đã qua kiểm thử; CI/registry policy phải cung cấp điều đó.

Chiến lược đọc thời điểm build, không phải thứ tự job hoàn tất hoặc thời điểm retag/push. Reproducible build có thể giữ timestamp giống nhau, làm timestamp không còn đại diện cho thứ tự phát hành. Nhiều tag cùng một image cũng có thể cùng thời điểm build; đừng dựa vào trường hợp hòa để suy ra tag mình muốn.

Việc đọc manifest metadata có thể phát sinh request/pull tính vào giới hạn registry. Filter hẹp giúp giảm tập xét, nhưng không phải cam kết không gặp rate limit hoặc giảm số request theo đúng một tỷ lệ cố định.

### 6.2. alphabetical cần tên có thứ tự chuỗi phù hợp

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web
    commonUpdateSettings:
      updateStrategy: alphabetical
      allowTags: 'regexp:^build-[0-9]{6}$'
```

Dùng chiều rộng số cố định như `build-000009`, `build-000010` để thứ tự chữ phù hợp thứ tự số. `build-9` và `build-10` không có tính chất đó. Không dùng alphabetical để đoán SemVer hoặc ngày thiếu zero padding.

### 6.3. digest theo một kênh mutable

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:development
    commonUpdateSettings:
      updateStrategy: digest
```

Updater theo nội dung mà tag `development` trỏ tới và ghi image có digest khi có thay đổi phù hợp. Nó không tìm `1.26.2` hay tự giới hạn major theo tên digest.

Quyền di chuyển tag kênh vì thế là quyền ảnh hưởng tới ứng viên cập nhật. Digest chỉ định nội dung, không chứng minh kênh đã được phê duyệt. Với production cần review, vẫn phải đưa thay đổi qua cơ chế chấp nhận phù hợp.

### 6.4. calver dùng layout được hỗ trợ

Nếu binary/CRD đang dùng hỗ trợ calver như tài liệu hiện hành:

```yaml
images:
  - alias: web
    imageName: registry.example.com/team/web:vYYYY-0M-0D
    commonUpdateSettings:
      updateStrategy: calver
```

Ở đây `vYYYY-0M-0D` là layout, không phải version hiện tại như `v2026-12-01`. Layout xác định cách phân tích và so các trường ngày/số; không thay bằng SemVer constraint. Khi hệ thống chưa hỗ trợ calver, đừng chép field/strategy mới rồi để controller tự bỏ qua lỗi. Tham khảo phần [calver](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/#calver-update-to-the-newest-calendar-version) của đúng phiên bản.

## 7. Chính sách lab: chỉ patch stable 1.26, bỏ một bản bị chặn

Dùng repository image lab riêng mà bạn kiểm soát, với tập tag cố định sau:

| Tag | SemVer 1.26.x? | Allow regex `^1[.]26[.][0-9]+$`? | Ignore exact 1.26.3? | Được xét? |
| --- | --- | --- | --- | --- |
| `1.26.1` | Có | Có | Không | Có |
| `1.26.2` | Có | Có | Không | Có |
| `1.26.3` | Có | Có | Có | Không |
| `1.26.9-rc.1` | Prerelease không mở | Không | Không | Không |
| `1.27.0` | Không | Không | Không | Không |
| `2.0.0` | Không | Không | Không | Không |
| `v1.26.4` | Có thể chuẩn hóa version | Không | Không | Không |
| `1.26.4-debug` | Không thuộc stable được phép | Không | Không | Không |
| `latest` | Không | Không | Không | Không |

Kết quả mong đợi của chính sách lab là `1.26.2`. Để kết luận này đúng, repository test không được có thêm tag khác cũng vượt qua toàn bộ điều kiện. Nếu registry đã có `1.26.8` hợp lệ, chính sách không tự giữ ở 1.26.2 chỉ vì bảng bài học chưa liệt kê nó.

Bản 1.26.3 bị chặn là tình huống giả lập về chính sách, không phải nhận định bảo mật về một sản phẩm nào. Tất cả tag dùng để chạy lab cần trỏ tới image HTTP lab phù hợp platform; không tự đặt tag phiên bản cho một image bất kỳ rồi triển khai vào môi trường thật.

## 8. Thử lựa chọn bằng lệnh test trước write-back

Cần binary Image Updater tương ứng controller, registry lab đọc được và credential/CA theo nền tảng. Registry credential của updater khác credential pull của node. Đừng đưa mật khẩu vào command line hoặc log để thử pattern.

Ví dụ PowerShell, mỗi lệnh dưới đây viết trên một dòng:

```powershell
$imageRepository = 'registry.example.com/lab/tag-policy-demo'
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --ignore-tags '1.26.3' --platforms 'linux/amd64'
if ($LASTEXITCODE -ne 0) { throw 'Image policy test command failed' }
```

Thay repository/platform bằng giá trị lab thật. Đối chiếu output: chỉ ứng viên stable đúng nhánh và không bị ignore được chọn; với fixture ở trên phải là 1.26.2. Không coi exit code 0 một mình là bằng chứng tag được chọn đúng.

Thử từng thay đổi riêng để hiểu tác động:

```powershell
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --platforms 'linux/amd64'
argocd-image-updater test $imageRepository --update-strategy semver --semver-constraint '1.26.x' --allow-tags 'regexp:^1[.]26[.][0-9]+$' --ignore-tags '*' --platforms 'linux/amd64'
```

Lệnh đầu bỏ ignore nên fixture cho phép chọn 1.26.3. Lệnh sau loại mọi tag nên không có ứng viên; nó không yêu cầu quay workload về phiên bản nào. Chạy lại chính sách gốc sau mỗi thử nghiệm nếu chuẩn bị bật cấu hình thật.

`test` mô phỏng phần chọn ứng viên từ registry theo tham số, không tạo commit, không chứng minh CRD schema hợp lệ, Application được chọn đúng, write-back hoạt động hoặc cluster pull/deploy được. Xem [Command test](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/test/).

Không thay lệnh này bằng `run` trên cấu hình chưa review; vòng controller/write-back có thể tạo thay đổi thực. Lệnh help của đúng binary là nơi xác nhận flag, registry config và cách cấp credential đang được hỗ trợ.

## 9. Chuẩn bị Application lab để áp dụng chính sách

### 9.1. Phạm vi và điều kiện

Phần này thực hiện cập nhật có kiểm soát trên một Application Kustomize thử nghiệm. Cần Argo CD, Image Updater controller/CRD tương ứng và quyền/kết nối registry đã được nền tảng chuẩn bị. Bài không cài lại hoặc nâng cấp thành phần dùng chung.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Config repository | `https://git.example.com/lab/tag-policy-config.git` |
| Repository image có fixture | `registry.example.com/lab/tag-policy-demo` |
| Application/project | `tag-policy-lab` |
| Namespace lưu Application/ImageUpdater CR | `argocd` |
| Namespace workload | `tag-policy-workload` |
| Kubernetes context | `gitops-lab` |
| Argo CD CLI context | `lab-control` |

Các tag fixture phải trỏ tới image lab chạy HTTP cổng 8080, `GET /` trả thành công và đúng platform node. Điều chỉnh resource/probe hoặc pull credential của workload từ đường cơ sở nếu cần. Chưa có fixture phù hợp thì chỉ hoàn thành phần phân tích/test registry, không chạy rollout với placeholder.

Cây nguồn config:

```text
tag-policy-config/
├── apps/web/lab/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    ├── application.yaml
    └── image-updater.yaml
```

Application chỉ đọc `apps/web/lab`. File control được quản trị riêng; workload project không có quyền tạo ImageUpdater/AppProject/Application.

### 9.2. Kustomize đường cơ sở dùng 1.26.1

`apps/web/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
images:
  - name: registry.example.com/lab/tag-policy-demo
    newTag: 1.26.1
```

`apps/web/lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tag-policy-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tag-policy-demo
  template:
    metadata:
      labels:
        app: tag-policy-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/lab/tag-policy-demo:1.26.1
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/web/lab/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: tag-policy-demo
spec:
  selector:
    app: tag-policy-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Thay mọi registry/repository bằng giá trị lab thật. `imagePullPolicy: Always` không làm tag mutable trở nên bất biến; trong lab tag stable được yêu cầu không bị gán lại. Với triển khai cần định danh nội dung chặt chẽ, quản lý digest/bằng chứng artifact theo quy trình.

Render đường cơ sở:

```powershell
kubectl kustomize apps/web/lab
```

Output phải chỉ có Deployment/Service đúng tên, image 1.26.1 và không có placeholder. Argo CD nhận diện Kustomize từ kustomization tại path; source override của Kustomize là một đầu vào render riêng. Xem [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

### 9.3. Project/Application manual sync

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: tag-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/tag-policy-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: tag-policy-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: tag-policy-lab
  namespace: argocd
  labels:
    learning.example.com/image-policy: patch-lab
spec:
  project: tag-policy-lab
  source:
    repoURL: https://git.example.com/lab/tag-policy-config.git
    targetRevision: main
    path: apps/web/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: tag-policy-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL. `https://kubernetes.default.svc` chọn cluster chứa Argo CD của lab. Project giới hạn nguồn/đích/kind cho workload; quyền của Image Updater cập nhật Application là lớp quyền riêng. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Lab dùng `argocd` write-back để quan sát trực tiếp source image override và **không bật automated sync**. Application lab không được một cha/ApplicationSet khác đối soát ngược phần source override này. Với hệ thống đã có chủ sở hữu Git cho Application, chọn luồng write-back phù hợp thay vì tạo hai bên tranh nhau ghi.

### 9.4. Seed và xác nhận workload ban đầu

Review/commit/push workload và control project/app trước khi tạo ImageUpdater CR. Quản trị viên xác nhận context/tên chưa thuộc app khác, rồi tạo namespace riêng:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace tag-policy-workload
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
```

Nếu namespace đã tồn tại, kiểm tra ownership/nội dung trước khi dùng, không xóa để chạy lại lệnh. Xem spec/manifest/diff:

```powershell
argocd app get tag-policy-lab --refresh --argocd-context lab-control
argocd app manifests tag-policy-lab --argocd-context lab-control
argocd app diff tag-policy-lab --argocd-context lab-control
```

Khi nguồn và inventory đúng, sync đường cơ sở:

```powershell
argocd app sync tag-policy-lab --argocd-context lab-control
argocd app wait tag-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n tag-policy-workload rollout status deployment/tag-policy-demo --timeout=240s
```

Đảm bảo workload ở 1.26.1 và hoạt động trước khi bật updater. Đọc image mà Argo CD đã nhận diện:

```powershell
$app = argocd app get tag-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.summary.images
$app.spec.source
```

Theo mặc định, updater chỉ cập nhật image được ứng dụng nhận diện trong status theo cơ chế của nó. Đừng bật `forceUpdate` chỉ để che việc sai image name, source mapping hoặc app chưa render được.

## 10. Khai báo ImageUpdater CR có phạm vi một app/một image

Sau khi test chính sách gốc chọn đúng 1.26.2, tạo `control/image-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: patch-policy-lab
  namespace: argocd
spec:
  writeBackConfig:
    method: argocd
  applicationRefs:
    - namePattern: tag-policy-lab
      labelSelectors:
        matchLabels:
          learning.example.com/image-policy: patch-lab
      useAnnotations: false
      images:
        - alias: web
          imageName: registry.example.com/lab/tag-policy-demo:1.26.x
          commonUpdateSettings:
            updateStrategy: semver
            forceUpdate: false
            allowTags: 'regexp:^1[.]26[.][0-9]+$'
            ignoreTags:
              - '1.26.3'
          manifestTargets:
            kustomize:
              name: registry.example.com/lab/tag-policy-demo
```

Thay image repository thật. Namespace CR khớp namespace của Application, không phải namespace workload. Không thêm `spec.namespace`. `namePattern` chính xác kết hợp label giúp thu hẹp ứng dụng được chọn; cấu hình này không nhằm quản lý toàn bộ app trong namespace.

`alias: web` là định danh image trong cấu hình updater, không tự có nghĩa là container có tên web. `manifestTargets.kustomize.name` chỉ đúng tên image gốc ở Kustomize. Nếu dùng Helm, phải ánh xạ đúng các parameter mà chart thực sự dùng, không mặc định chart nào cũng có cùng khóa.

`useAnnotations: false` giữ cấu hình CRD cho lab. Nếu bật true, controller dùng cấu hình annotation theo chế độ tương thích; không nên kỳ vọng các trường CR images/common settings vẫn có hiệu lực như trước. Xem [Reading configuration from Application annotations](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#reading-configuration-from-application-annotations).

Review và triển khai CR theo nguồn quản trị sở hữu nó. Với seed lab độc lập:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/image-updater.yaml
kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io patch-policy-lab
```

Chỉ một ImageUpdater CR được phép quản lý app lab này. Nhiều CR cùng match một Application có thể ghi đè lẫn nhau; đừng xem thứ tự apply CR là cơ chế điều phối chính sách.

## 11. Kiểm chứng đủ ba tầng: chọn, ghi và triển khai

### 11.1. Controller đã chọn đúng ứng viên chưa?

Đọc selected status của CR thay vì in credential/Secret:

```powershell
$updater = kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io patch-policy-lab -o json | ConvertFrom-Json
[pscustomobject]@{
  Generation = $updater.metadata.generation
  ObservedGeneration = $updater.status.observedGeneration
  Apps = $updater.status.applicationsMatched
  Images = $updater.status.imagesManaged
  LastChecked = $updater.status.lastCheckedAt
  LastUpdated = $updater.status.lastUpdatedAt
}
$updater.status.conditions
$updater.status.recentUpdates
```

Với schema/phiên bản hỗ trợ các trường trên, kỳ vọng controller đã quan sát generation cấu hình hiện tại và match đúng một app/image. Kiểm tra điều kiện lỗi và thông tin cập nhật theo thời điểm, vì recent updates có thể chỉ phản ánh chu kỳ gần nhất.

`Ready=True` một mình chưa đủ nếu có partial errors; kiểm tra cả conditions/messages và kết quả từng đối tượng. Cấu trúc status được mô tả tại [Monitoring status](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#monitoring-status).

Nếu status chưa đủ chi tiết trên phiên bản cũ, dùng log controller trong cửa sổ thời gian hẹp với tên CR/app/alias. Không bật trace rồi công bố toàn bộ output chưa rà soát, nhất là khi registry/auth script có dữ liệu nhạy cảm.

### 11.2. Write-back đã thay nguồn render chưa?

```powershell
$app = argocd app get tag-policy-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.spec.source.kustomize.images
argocd app manifests tag-policy-lab --argocd-context lab-control
argocd app diff tag-policy-lab --argocd-context lab-control
```

Mong đợi source override chọn 1.26.2 và manifest Deployment render ra image đó. Workload vẫn 1.26.1 trước manual sync. Git file `newTag` trong lab có thể vẫn 1.26.1 vì write-back `argocd` sửa Application source parameters, không tạo Git commit.

Đây cũng là lý do không chỉ nhìn config Git SHA để kết luận image chưa đổi: cùng SHA có thể render khác khi parameter override thay đổi. Phải ghi nhận giá trị hiệu lực sau render.

`argocd` write-back mang tính lưu trên đối tượng Application; cấu hình có thể mất khi app bị tạo lại hoặc nguồn Git của Application áp lại. Với mô hình cần Git là nơi ghi đầy đủ thay đổi/promotion, dùng git write-back/PR theo thiết kế đã được kiểm tra. Xem [Update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

### 11.3. Chỉ sync sau khi diff đúng

Diff của lab phải chỉ thay image từ 1.26.1 sang 1.26.2; không được chọn 1.26.3, RC, 1.27 hay resource/destination khác. Sau khi xác nhận:

```powershell
argocd app sync tag-policy-lab --argocd-context lab-control
argocd app wait tag-policy-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n tag-policy-workload rollout status deployment/tag-policy-demo --timeout=240s
kubectl --context gitops-lab -n tag-policy-workload get deployment tag-policy-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n tag-policy-workload get pods -l app=tag-policy-demo
```

Image desired phải là 1.26.2 và Pod mới đáp ứng readiness. Có thể thêm kiểm tra HTTP theo giao kèo lab. Updater cập nhật được tham số không chứng minh image tồn tại ở node, pull credential đúng hoặc ứng dụng hoạt động.

Trong thời gian quan sát, giữ fixture/policy ổn định. Nếu có tag mới cùng được phép xuất hiện, desired image có thể tiếp tục thay đổi trong chu kỳ khác; kết quả phải được gắn với candidate/policy/đầu ra tại thời điểm kiểm tra.

## 12. Đóng băng và đổi chính sách có kiểm soát

### 12.1. Tạm ngăn ứng viên mới

Để tạm ngăn xét tag cho image lab, thay trong nguồn CR đang sở hữu cấu hình:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  forceUpdate: false
  allowTags: 'regexp:^1[.]26[.][0-9]+$'
  ignoreTags:
    - '*'
```

Review/apply thay đổi, rồi xác minh controller đã quan sát generation mới. Config 1.26.2 đã ghi trước đó vẫn có thể tồn tại. Việc đóng băng không tự thu hồi commit/PR/source override hoặc hủy operation đang chạy.

Một regex sai có thể dẫn tới không tag nào được xét, nhưng không phải cách freeze tốt: nó khó phân biệt chủ ý với lỗi. Dùng cấu hình pause/filter rõ ràng theo cơ chế phiên bản và ghi lý do/thời hạn trong hệ thống quản trị.

### 12.2. Bỏ chặn một tag không phải tự động phê duyệt phát hành

Bỏ `1.26.3` khỏi ignore có thể làm nó trở thành ứng viên thắng trong fixture. Trước khi làm, cần bằng chứng nguyên nhân chặn đã được xử lý và tag đó vẫn là artifact được phép. Nếu tag immutable không đổi nội dung, việc “sửa image dưới cùng tag” lại vi phạm giả định của semver; nên xuất bản version mới theo policy.

Thay constraint từ `1.26.x` sang `1.x` mở cả các minor tiếp theo. Đó là thay đổi phạm vi quyền tự chọn version, nên review khác với một PR chỉ nâng một patch cụ thể.

Khi thay strategy, kiểm tra lại ý nghĩa `imageName`, allow/ignore filter và dữ liệu dùng để sắp thứ tự. Không giữ nguyên chuỗi constraint rồi mặc định nó còn áp dụng cho strategy mới.

### 12.3. Rollback khi updater vẫn hoạt động

Nếu chỉ sửa source/override về 1.26.1 trong khi policy vẫn chọn 1.26.2, controller có thể chọn lại 1.26.2 ở chu kỳ sau. Trước khi rollback, xác định cách đóng băng hoặc điều chỉnh policy của đúng image, chờ cấu hình đó có hiệu lực, rồi thực hiện thay đổi rollback qua nguồn sở hữu cấu hình.

Với lab `argocd` write-back, cần quản lý cả override đang có trong Application, không chỉ sửa `newTag` trong Git. Với git write-back, sửa đúng file/branch được công cụ ghi và giữ desired state được chấp nhận trong Git. Không bật nhiều bot/CR cùng sửa một image để chúng tự cạnh tranh.

Không suy từ constraint rằng updater là một bộ rollback có ý thức dữ liệu. Việc quay image về version thấp hơn cần đánh giá compatibility/migration, artifact còn pull được và kiểm tra runtime riêng.

## 13. Kế thừa cấu hình và migration

Các common settings có thể nằm ở cấp `spec`, application reference hoặc image; cấu hình cụ thể hơn có thể ghi đè cấp trên. Một policy toàn cục trông có vẻ chặt vẫn có thể bị một image-level setting thay đổi. Review cấu hình hiệu lực, không chỉ một block ở đầu file.

Lab đặt strategy/force/filter cùng cấp image để dễ đọc. Khi dùng hierarchy, xác định trường nào kế thừa, trường nào được ghi đè và kiểm tra live CR sau defaulting/migration.

Tài liệu hiện lưu ý các CR tạo bằng CRD v1.0–v1.3 có thể đã lưu default values ở các cấp, gây khác biệt kế thừa sau nâng CRD v1.4. Việc chỉ nâng CRD không tự sửa mọi giá trị đã lưu. Đây là lý do phải kiểm tra live spec và migration guide thay vì xóa/recreate tài nguyên một cách mù quáng. Xem [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) và ghi chú phiên bản trên trang Overview.

`useAnnotations: true` là một chế độ đọc cấu hình khác, không phải bật thêm một vài annotation vào policy CRD hiện có. Khi chuyển mô hình, kiểm tra chiến lược, filters, write-back và app selection thực sự lấy từ đâu, đồng thời loại xung đột theo kế hoạch.

## 14. Platform, quyền registry và chất lượng artifact

### 14.1. Bộ lọc tag không kiểm chứng platform cho mọi strategy

Đừng xem `--platforms` trong lệnh test semver hoặc `platforms` trong CR như một bảo đảm universal. Theo tài liệu, platform filtering có hiệu lực với các strategy đọc metadata như newest-build/digest; semver/alphabetical không dựa vào trường ấy để kiểm tra manifest platform theo cùng cách. Xem [Image platforms](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#image-platforms).

Với semver lab, platform là điều kiện fixture phải kiểm chứng riêng. Cluster vẫn cần chọn/pull được image tương thích node. Updater chạy trên amd64 không chứng minh mọi workload arm64 được hỗ trợ.

### 14.2. Quyền publish và sửa policy ảnh hưởng ứng viên

Một người được publish tag khớp policy có thể làm ứng viên mới xuất hiện, dù họ không có quyền bấm sync. Một người sửa ImageUpdater CR có thể mở phạm vi version hoặc đổi write-back. Kết hợp quyền registry, quyền sửa policy, quyền Git/PR và policy Argo CD trong đánh giá quyền phát hành.

Tách credential đọc registry của updater, credential pull của workload/node và credential ghi Git nếu dùng write-back. Không cấp write registry hoặc quản trị cluster chỉ để updater đọc danh sách tag.

### 14.3. Filter không phải bằng chứng kiểm thử hay chữ ký

Tag `1.26.2` có thể đúng SemVer nhưng chưa được test hoặc bị công bố sai nội dung. Regex chỉ nhìn tên. Nếu tổ chức cần image signature/attestation, dùng cơ chế verification/admission và bằng chứng build được hỗ trợ theo phiên bản, tách rõ khỏi tag filter.

Đối với production cần phê duyệt từng artifact, policy `1.26.x` có thể là guard phạm vi, còn bước lựa chọn/merge vẫn qua PR. Không biến “nằm trong minor được phép” thành kết luận “mọi patch đều tương thích và an toàn cho dịch vụ”.

## 15. Chẩn đoán theo thứ tự lựa chọn

| Hiện tượng | Kiểm tra trước | Cách hiểu/hướng xử lý |
| --- | --- | --- |
| Không có app nào được match | Namespace CR, exact name/labels và selection rule | Sửa đúng scope; không đổi namePattern thành `*` để thử trên mọi app |
| App match nhưng không quản lý image | Source type, image trong status, alias/mapping | Sửa identity/source, không forceUpdate theo phản xạ |
| Không có tag được chọn | Constraint, regexp function, glob ignore và registry auth | Phân biệt không có ứng viên với không đọc được registry |
| RC xuất hiện ngoài dự định | Constraint prerelease và allow filter ở cấp hiệu lực | Thu hẹp đúng cả version policy và quy ước tag |
| `v1.26.2` bị loại | Regex chỉ cho tag không có prefix v | Thống nhất quy ước hoặc sửa allow có chủ ý |
| Minor mới được chọn dù imageName ghi 1.26.x | Strategy không dùng SemVer constraint hoặc settings bị override | Đọc strategy hiệu lực, thiết kế lại filter/constraint |
| Tag mới push không được newest-build chọn | Metadata build date, các tag cùng image hoặc timestamp cố định | Đừng lấy push time làm thứ tự build |
| Alphabetical chọn sai thứ tự số | Tên không fixed width hoặc lẫn nhiều scheme | Chuẩn hóa tag hoặc chọn strategy phù hợp |
| Test chọn đúng nhưng app không đổi | CR schema/selector, mapping, write-back permission | Kiểm tra các tầng sau lựa chọn |
| App override đổi nhưng Git không có commit | Write-back method đang là argocd | Đây có thể đúng phương thức lab; chọn git method nếu cần lịch sử Git |
| Git đã ghi nhưng app vẫn image cũ | Branch/pin/path/override/render | Kiểm tra nguồn hiệu lực của Application |
| Image đúng nhưng Pod không Ready | Pull credential/platform/probe/resource/runtime | Xử lý workload, không mở filter để “thử bản mới hơn” |
| Freeze rồi image không quay lại | Freeze chỉ chặn ứng viên mới | Thực hiện rollback cấu hình riêng theo ownership |
| Image thay qua lại | Nhiều CR/bot/cha cùng sửa app hoặc tag convention hòa | Xác định một chủ sở hữu và policy có thứ tự rõ |

## 16. Tiêu chí hoàn thành và dọn lab

Bài đạt mục tiêu khi bạn giải thích được strategy nào phù hợp scheme tag của mình, chứng minh ứng viên 1.26.2 thắng đúng policy fixture và chỉ ra vì sao các tag bị loại. Phải phân biệt SemVer constraint, regexp allow và glob ignore, cùng tác động của setting ở cấp cụ thể hơn.

Với phần controller, cần có bằng chứng CR match đúng một Application/image, source override/render chọn đúng version, diff có phạm vi dự kiến và rollout sau sync đạt tiêu chí lab. Lệnh test thành công một mình chưa hoàn tất các bước đó.

Nếu dọn, ngăn updater tiếp tục ghi qua đúng nguồn sở hữu CR trước khi sửa/xóa Application. Xác minh cấu hình freeze/gỡ CR có hiệu lực, xử lý source override hoặc Git write-back còn lại, rồi chọn rõ giữ hay xóa workload theo finalizer/cascade thực tế. Chỉ dọn tài nguyên/namespace lab đã xác nhận ownership; không xóa CRD, controller, credential dùng chung hoặc artifact vẫn cần cho các môi trường khác.