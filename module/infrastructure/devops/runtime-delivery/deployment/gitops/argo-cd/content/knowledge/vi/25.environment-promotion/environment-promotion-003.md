# Cập nhật image digest hoặc phiên bản bằng pull request

Một image mới được đẩy lên registry chưa tự trở thành phiên bản được phép chạy trong một môi trường. Trong luồng GitOps, CI công bố artifact, một pull request đề xuất thay đổi cấu hình triển khai, rồi Argo CD đối soát trạng thái đã được chấp nhận trong Git. Pull request nối bằng chứng build với quyết định triển khai.

Bài này hướng dẫn lấy đúng định danh image, tạo một PR có phạm vi hẹp, kiểm tra manifest sau render, rồi xác minh từ merge commit tới Deployment và Pod thực tế. Lab dùng staging riêng và sync thủ công để quan sát từng bước.

## 1. Phân biệt bốn định danh

| Định danh | Nhận diện điều gì? | Ví dụ dạng biểu diễn |
| --- | --- | --- |
| Source commit | Mã nguồn dùng cho build | SHA của repository ứng dụng |
| Image tag | Tên tham chiếu do registry quản lý | `demo-web:build-1042` |
| Image digest | Nội dung image manifest/index cụ thể | `demo-web@sha256:...` |
| Config commit | Cấu hình GitOps chọn image và tham số triển khai | SHA của repository cấu hình sau merge |

Source commit và image digest không thay thế cho nhau. Build lại cùng source có thể cho artifact khác nếu đầu vào build không được cố định. Config commit cũng không phải image digest: một commit có thể sửa timeout mà vẫn dùng cùng image.

Kubernetes chấp nhận image bằng tag hoặc digest. Tag có thể bị gán lại; digest cố định nội dung được tham chiếu. Nếu image reference có cả tag và digest, digest được dùng để pull. Xem [Container images](https://kubernetes.io/docs/concepts/containers/images/#image-names).

Nên dùng tag dễ đọc để tra cứu build và digest để chỉ định artifact triển khai khi cần định danh nội dung chính xác. Nếu chỉ dùng version tag, phải có chính sách registry bảo vệ tính bất biến của tag và bằng chứng nó trỏ tới artifact nào tại thời điểm review.

Một digest đúng cú pháp không chứng minh artifact đáng tin hoặc đã được kiểm thử. PR vẫn cần liên kết source/build, kiểm tra chất lượng và phê duyệt phù hợp với môi trường.

## 2. Luồng thay đổi qua pull request

```mermaid
flowchart LR
    C[Source commit đã kiểm thử] --> B[CI build và push]
    B --> R[Registry có image digest]
    R --> P[PR cập nhật cấu hình môi trường]
    B --> P
    P --> V[Render kiểm tra và review]
    V --> M[Merge vào nguồn Argo CD theo dõi]
    M --> A[Argo CD diff và sync]
    A --> K[Deployment rollout]
    K --> E[Kiểm tra runtime]
```

CI không cần quyền quản trị cluster chỉ để đề xuất một image mới. Với auto-sync, sau khi cấu hình được merge và Argo CD phát hiện thay đổi, quá trình sync có thể diễn ra mà CI không gọi API deploy. Với manual sync, còn một bước triển khai riêng. Xem [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

Tách rõ các trạng thái:

| Trạng thái | Điều đã biết | Điều chưa thể kết luận |
| --- | --- | --- |
| Image pushed | Artifact có thể tồn tại trên registry | Cluster có quyền pull, đúng platform, đã được phép phát hành |
| PR opened | Có đề xuất thay desired state | Đã review/merge/deploy |
| PR merged | Nguồn đích chứa thay đổi | Application đang theo đúng nguồn/commit hoặc đã sync |
| Argo CD Synced | Tài nguyên khớp desired state được so sánh | Toàn bộ rollout và nghiệp vụ đã đạt yêu cầu |
| Rollout hoàn tất | Deployment đạt điều kiện rollout tương ứng | Mọi luồng nghiệp vụ, dữ liệu và consumer đều đúng |

## 3. Lấy digest từ artifact đã công bố

### 3.1. Dùng kết quả build có cấu trúc

Nếu pipeline dùng Docker Buildx và đã có Dockerfile, registry login cùng cấu hình build phù hợp, có thể ghi metadata của lần build/push:

```powershell
$imageTag = 'registry.example.com/team/demo-web:build-1042'
docker buildx build --push --tag $imageTag --metadata-file build-metadata.json .
$buildMetadata = Get-Content -LiteralPath build-metadata.json -Raw | ConvertFrom-Json
$imageDigest = $buildMetadata.'containerimage.digest'
if ($imageDigest -notmatch '^sha256:[0-9a-f]{64}$') {
  throw 'Không có image digest hợp lệ từ lần build/push'
}
$imageDigest
```

Đây là ví dụ chạy trong workspace build đã chuẩn bị, không phải yêu cầu build lại artifact khi promotion. Metadata cần thuộc đúng job/source/image đang đề xuất. Buildx mô tả trường `containerimage.digest` trong [Write build result metadata](https://docs.docker.com/reference/cli/docker/buildx/build/#write-build-result-metadata-to-a-file---metadata-file).

Không dùng nhầm `containerimage.config.digest`, digest của một layer hoặc local image ID làm registry image digest. Chọn giá trị của artifact đã xuất bản, rồi kiểm chứng qua registry.

### 3.2. Đối chiếu registry và platform

Sau khi có reference, kiểm tra nguồn registry:

```powershell
$imageRepository = 'registry.example.com/team/demo-web'
$newDigest = 'sha256:REPLACE_WITH_NEW_DIGEST_HEX'
$newImage = $imageRepository + '@' + $newDigest
docker buildx imagetools inspect $newImage
```

Thay digest thật trước khi chạy. Đầu ra phải nhận diện được artifact, media type và các platform phù hợp với node đích. Công cụ này đọc manifest trên registry; xem [docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/).

Với image đa kiến trúc, digest có thể nhận diện một image index gồm nhiều manifest theo platform. Node chọn manifest phù hợp từ index. Vì vậy khi kiểm tra runtime, cần phân biệt digest index được pin trong Pod spec với digest image/platform mà runtime báo cáo.

Kiểm tra registry từ máy CI không chứng minh node cluster có credential, CA hoặc kết nối tương ứng. Những điều kiện pull của cluster cần được chuẩn bị và quan sát riêng.

## 4. Chọn một nơi sở hữu image reference

| Dạng cấu hình | Chỗ đề xuất cập nhật | Cần kiểm tra thêm |
| --- | --- | --- |
| Plain Deployment | `spec.template.spec.containers[].image` của đúng container | Init container/sidecar có image khác không? |
| Kustomize | Image transformer ở overlay môi trường hoặc nguồn đã quy định | Application có image override khác không? |
| Helm | Values mà chart thực sự dùng để tạo image | Chart có hỗ trợ digest và thứ tự override thế nào? |
| Helm chart version | `source.targetRevision` của nguồn chart | Chart version không đồng nghĩa image version |

Không đồng thời giữ image version ở ba chỗ rồi trông chờ reviewer đoán giá trị thắng. Nếu có nhiều lớp do kiến trúc yêu cầu, render manifest cuối tại cấu hình Application thực tế và nêu rõ nguồn giá trị hiệu lực.

Một PR promotion nên thay đúng môi trường đích. Nếu image nằm ở base dùng chung mà tất cả môi trường theo cùng branch, PR sửa base có thể đổi desired state ở nhiều nơi. Chọn overlay/values hoặc revision riêng theo thiết kế phát hành.

## 5. Lab: cập nhật image của staging bằng PR

### 5.1. Điều kiện đầu vào

Lab dùng một Deployment và Service trong namespace thử nghiệm. Bạn cần **hai image đã công bố và đã kiểm thử** của ứng dụng HTTP nhỏ:

- Cùng repository image, có hai digest khác nhau gọi là `D1` và `D2`.
- Cả hai chạy trên platform node lab, lắng nghe HTTP ở cổng `8080` và trả thành công cho `GET /`.
- Ứng dụng phù hợp tài nguyên lab; điều chỉnh yêu cầu tài nguyên từ đầu nếu cần.
- Node có quyền/network/CA để pull; với registry private, cấu hình image pull credential theo cơ chế nền tảng trước khi tạo đường cơ sở.
- Có bằng chứng source commit/build/test cho `D2`.

Bài tập trung vào PR và triển khai artifact có sẵn, không định nghĩa một ứng dụng web hoặc pipeline build hoàn chỉnh. Nếu chưa có image đáp ứng điều kiện, chuẩn bị chúng bằng quy trình build của bạn trước khi chạy phần rollout.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Config repository | `https://git.example.com/team/demo-web-config.git` |
| Image repository | `registry.example.com/team/demo-web` |
| Kubernetes context | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Argo CD CLI context | `lab-control` |
| Namespace workload | `image-pr-staging` |
| Application/project | `image-pr-staging` |

Thay URL/context/digest bằng giá trị thật và dùng cluster lab, không dùng production. Các tên phải chưa thuộc tài nguyên khác. Không nhập một chuỗi ngẫu nhiên đủ 64 ký tự rồi coi đó là digest có thể pull.

Cấu trúc repository:

```text
demo-web-config/
├── apps/demo-web/staging/
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

### 5.2. Tạo manifest đường cơ sở dùng D1

`apps/demo-web/staging/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pr-image-demo
  labels:
    learning.example.com/lab: image-pr
spec:
  replicas: 2
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: pr-image-demo
  template:
    metadata:
      labels:
        app: pr-image-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/team/demo-web@sha256:REPLACE_WITH_OLD_DIGEST_HEX
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

Thay toàn bộ image reference bằng repository thật và digest `D1`. Nếu private registry yêu cầu `imagePullSecrets`, thêm tham chiếu tới credential đã được cấp cho namespace theo quy trình lab trước lần triển khai ban đầu. Không gộp việc tạo credential hoặc đổi ServiceAccount vào PR chỉ nâng image sau này.

`IfNotPresent` với digest không làm nội dung của digest biến đổi; nó cho phép dùng bản đã có nếu phù hợp. `Always` cũng không biến tag thành định danh bất biến. Đổi tag trên registry mà không đổi Pod template không phải một cách đảm bảo mọi Pod được thay image.

`apps/demo-web/staging/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: pr-image-demo
spec:
  selector:
    app: pr-image-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Service mặc định là ClusterIP; lab không tạo ingress/public endpoint. Với mỗi digest, ứng dụng phải đáp ứng giao kèo HTTP nêu trên.

### 5.3. Project và Application theo dõi branch cấu hình

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: image-pr-staging
  namespace: argocd
spec:
  description: Lab nang image staging qua pull request
  sourceRepos:
    - https://git.example.com/team/demo-web-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: image-pr-staging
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
  name: image-pr-staging
  namespace: argocd
spec:
  project: image-pr-staging
  source:
    repoURL: https://git.example.com/team/demo-web-config.git
    targetRevision: main
    path: apps/demo-web/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: image-pr-staging
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL bằng nguồn thật. Project chỉ cho Deployment/Service trong namespace lab; nó không cấp quyền quản lý Namespace hoặc credential. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

`main` ở đây là branch cấu hình mà PR sẽ merge vào. Application không theo PR branch. Bài chưa bật automated sync, để sau merge có thể xem diff trước sync. Nếu hệ thống thật bật auto-sync, một merge được phát hiện có thể bắt đầu triển khai theo chính sách của app; xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 5.4. Triển khai D1 để có trạng thái so sánh

Review/merge/push các file ban đầu, xác nhận context/tên chưa thuộc hệ thống khác, rồi tạo namespace lab:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace image-pr-staging
```

Nếu namespace đã tồn tại, kiểm tra ownership và credential/nguồn đang quản lý trước khi dùng. Với luồng seed độc lập, từ repository config:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get image-pr-staging --refresh --argocd-context lab-control
argocd app manifests image-pr-staging --argocd-context lab-control
argocd app diff image-pr-staging --argocd-context lab-control
```

Nếu Application đã do App of Apps/ApplicationSet quản lý, dùng đúng nguồn của nó thay cho apply cạnh tranh. Output phải đúng Deployment/Service ở namespace lab với image `D1` và không có placeholder.

Lấy config commit đã merge từ `origin/main`, giữ branch ổn định trong lúc xác minh, rồi sync revision đó:

```powershell
git fetch origin
$baselineConfigCommit = git rev-parse origin/main
argocd app sync image-pr-staging --revision $baselineConfigCommit --argocd-context lab-control
argocd app wait image-pr-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-staging rollout status deployment/pr-image-demo --timeout=240s
```

Dừng nếu có lỗi pull, probe, resource hoặc revision đã thay đổi ngoài kế hoạch. Chỉ bắt đầu PR nâng D2 sau khi Deployment D1 đã có đường cơ sở hoạt động.

## 6. Tạo PR chỉ đổi image của staging

### 6.1. Branch từ trạng thái mới và sạch

Trong checkout config repository không có thay đổi chưa lưu, cập nhật branch rồi tạo branch promotion:

```powershell
git status --short
git switch main
git pull --ff-only
git switch -c promote/staging-build-1042
```

Tên branch là ví dụ; dùng tên riêng cho đề xuất thực tế. Nếu checkout có thay đổi của người khác, không reset/xóa chúng để tiếp tục bài.

Sửa duy nhất trường image của container `web` trong `apps/demo-web/staging/deployment.yaml`:

```yaml
image: registry.example.com/team/demo-web@sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

Thay bằng reference thật của `D2`, giữ nguyên Deployment/Service identity, selectors, replicas, ports, probe, resource và destination. Không dùng thay chuỗi toàn repository vì có thể đổi cả sidecar, môi trường khác hoặc nội dung tài liệu.

Một bot nên dùng trình xử lý YAML có hiểu cấu trúc, chọn đúng kind/name/container và kiểm tra diff cuối. Nếu không tìm thấy đúng một mục tiêu được phép, bot cần dừng thay vì đoán.

### 6.2. Xem diff và kiểm tra phạm vi

```powershell
git diff --stat
git diff -- apps/demo-web/staging/deployment.yaml
git diff --name-only
```

Với lab, chỉ mong đợi một file và một trường image thay đổi từ D1 sang D2. Nếu formatter tạo nhiều thay đổi, xác định rõ phần nào là định dạng và phần nào là semantics; không làm PR promotion khó review bằng việc sửa cấu trúc không liên quan.

Có thể kiểm tra cú pháp cục bộ bằng công cụ nền tảng. Cú pháp hợp lệ vẫn chưa xác nhận registry truy cập được, image đúng platform, container chạy được hoặc destination đúng.

Commit và push branch:

```powershell
git add -- apps/demo-web/staging/deployment.yaml
git commit -m "Promote staging web image to build 1042"
git push -u origin promote/staging-build-1042
```

Mở pull request từ branch này vào `main` qua giao diện hoặc công cụ của nhà cung cấp Git. Bài không yêu cầu bot có quyền merge trực tiếp; quyền tạo đề xuất và quyền chấp nhận thay đổi được thiết kế riêng theo môi trường.

## 7. PR cần giúp reviewer kiểm tra điều gì?

### 7.1. Mô tả cụ thể artifact và môi trường

Ví dụ nội dung PR, thay các ký hiệu bằng giá trị thật:

```text
Mục tiêu: nâng container web của staging từ D1 sang D2.

Ứng dụng: image-pr-staging
Destination: cluster lab / namespace image-pr-staging
File thay đổi: apps/demo-web/staging/deployment.yaml
Container: web
Image cũ: repository@digest D1 đầy đủ
Image mới: repository@digest D2 đầy đủ

Nguồn artifact:
- Source repository và commit đã build
- Liên kết job build/push tương ứng
- Kết quả kiểm thử và bằng chứng kiểm tra artifact theo chính sách
- Platform được hỗ trợ

Phạm vi:
- Chỉ đổi image của container web
- Không đổi selector, Service, replicas, credential hoặc destination

Triển khai:
- Application theo main, manual sync trong lab
- Sau merge kiểm tra manifest/diff và rollout

Phục hồi:
- PR mới trả image về D1 sau khi đánh giá tương thích dữ liệu
- D1 cần tiếp tục tồn tại và cluster pull được
```

Với production, bổ sung bằng chứng cùng digest đã được chấp nhận tại môi trường trước đó và điều kiện quan sát sau deploy. Promotion không cần build lại D2 chỉ vì môi trường đích khác.

### 7.2. Kiểm tra cấu hình hiệu lực

Reviewer cần đối chiếu image thật sau render và Application live. Nếu dùng Argo CD CLI phù hợp, có thể xem diff ở PR commit mà không đổi app source:

```powershell
$prHead = git rev-parse HEAD
argocd app diff image-pr-staging --revision $prHead --argocd-context lab-control
```

Chạy từ branch PR sau commit và bảo đảm Argo CD fetch được commit đã push. Lệnh so desired manifest tại PR revision với live state; nó không tự sync và không thay thế diff Git giữa base/head của PR. Nếu live đang drift, diff có thể chứa cả drift đó. Xem [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Với lab đang ở D1, thay đổi workload mong đợi chỉ là image D2. Nếu có thay đổi khác, xác định nguyên nhân trước khi merge. Không bỏ qua việc Application có parameter/image override khiến file được sửa không phải giá trị hiệu lực.

### 7.3. Review phải gắn với nội dung sẽ merge

Nếu tác giả/bot đẩy commit mới sau review, cần chạy lại kiểm tra và đáp ứng chính sách review cho nội dung mới. Việc một digest đã được chấp nhận trong một bình luận không tự phê duyệt mọi thay đổi sau đó trên PR.

Nhà cung cấp Git có thể thực thi required checks/reviews, kiểm soát push và bypass. Ví dụ GitHub có branch protection cho các yêu cầu trước merge; xem [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Với Git server khác, dùng cơ chế tương đương đã kiểm tra.

Không cho job chạy mã PR không tin cậy sử dụng credential ghi/merge production hoặc credential registry có quyền công bố artifact chính thức. Bot tạo PR chỉ cần đúng phạm vi quyền phục vụ đề xuất.

## 8. Sau merge: xác định đúng config commit

SHA đầu PR, merge commit và squash commit có thể khác nhau. Sau khi PR đã được chấp nhận và merge, lấy commit thực tế của branch mà Application đang theo dõi:

```powershell
git fetch origin
$mergedConfigCommit = git rev-parse origin/main
git show --stat $mergedConfigCommit
git show "${mergedConfigCommit}:apps/demo-web/staging/deployment.yaml"
```

Kiểm tra commit được chọn chứa D2 được phê duyệt và không có thay đổi khác ngoài kế hoạch triển khai. Trong repository có nhiều thay đổi đồng thời, không mặc định đầu `origin/main` chính là commit merge của PR bạn đang xử lý; đối chiếu với thông tin merge và lịch sử Git.

Làm mới Application rồi đọc revision/đích:

```powershell
$app = argocd app get image-pr-staging --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Tracking = $app.spec.source.targetRevision
  ComparedRevision = $app.status.sync.revision
  Path = $app.spec.source.path
  Server = $app.spec.destination.server
  Namespace = $app.spec.destination.namespace
  Sync = $app.status.sync.status
}
```

App vẫn theo `main` và path staging. Revision được so sánh phải là revision bạn đã đối chiếu. Một Application ghim SHA cũ sẽ không tự chuyển sang commit mới chỉ vì PR được merge; khi đó cần cập nhật pin qua nguồn đang sở hữu Application. Xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Không cần thay Application sang PR branch để triển khai bản đã merge. Điều cần cập nhật là nội dung nguồn chính thức hoặc pin được quản trị của môi trường.

## 9. Xem diff rồi sync đúng nội dung đã chấp nhận

```powershell
argocd app manifests image-pr-staging --argocd-context lab-control
argocd app diff image-pr-staging --argocd-context lab-control
```

Mong đợi Deployment đổi image từ D1 sang D2; Service và identity workload giữ nguyên. Nếu desired manifest vẫn D1, kiểm tra override, revision và đường dẫn trước khi bấm sync.

Nếu branch đã tiến thêm sau lần kiểm tra, cần đánh giá revision mới hoặc chọn/pin rõ snapshot theo quy trình. Đừng mặc định một lệnh sync không chỉ định revision sẽ luôn triển khai đúng commit bạn vừa review trước đó.

Trong cửa sổ lab đã giữ nguồn ổn định và đối chiếu desired revision, sync tường minh config commit đã kiểm tra:

```powershell
argocd app sync image-pr-staging --revision $mergedConfigCommit --argocd-context lab-control
argocd app wait image-pr-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-staging rollout status deployment/pr-image-demo --timeout=240s
```

`--revision` xác định snapshot của operation, nhưng không tự đổi việc Application đang theo `main`. Nếu `main` tiếp tục tiến lên commit khác, sync một snapshot cũ không bảo đảm app sẽ Synced với đầu branch mới. Đọc lại trạng thái và xử lý theo chính sách thay vì báo thành công dựa vào operation cũ.

Với hệ thống auto-sync, merge có thể đã dẫn tới operation trước khi người vận hành chạy các lệnh quan sát. Khi đó kiểm tra operation/revision đang chạy hoặc đã hoàn tất; không gửi thêm operation chỉ để lặp lại thao tác pipeline.

## 10. Xác minh từ Deployment tới Pod và hành vi

### 10.1. Desired image của Deployment

```powershell
$deployment = kubectl --context gitops-lab -n image-pr-staging get deployment pr-image-demo -o json | ConvertFrom-Json
[pscustomobject]@{
  Image = ($deployment.spec.template.spec.containers | Where-Object name -eq 'web').image
  Generation = $deployment.metadata.generation
  ObservedGeneration = $deployment.status.observedGeneration
  DesiredReplicas = $deployment.spec.replicas
  UpdatedReplicas = $deployment.status.updatedReplicas
  AvailableReplicas = $deployment.status.availableReplicas
}
```

Image phải là reference D2. Đối chiếu observed generation và trạng thái rollout hiện tại, không đọc một condition cũ rồi coi đó là kết quả cho Pod template mới.

Thay trường image trong Pod template làm Deployment tạo rollout khi template đổi. Chỉ đổi tag trên registry mà chuỗi image trong template không thay không tự tạo rollout. Xem [Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

### 10.2. Image của các Pod đang phục vụ

Sau khi rollout hoàn tất, kiểm tra Pod:

```powershell
$pods = kubectl --context gitops-lab -n image-pr-staging get pods -l app=pr-image-demo -o json | ConvertFrom-Json
foreach ($pod in $pods.items) {
  if ($null -ne $pod.metadata.deletionTimestamp) { continue }
  $container = $pod.spec.containers | Where-Object name -eq 'web'
  $containerState = $pod.status.containerStatuses | Where-Object name -eq 'web'
  [pscustomobject]@{
    Pod = $pod.metadata.name
    Node = $pod.spec.nodeName
    SpecImage = $container.image
    ImageID = $containerState.imageID
    Ready = $containerState.ready
    Restarts = $containerState.restartCount
  }
}
```

Các Pod active thuộc rollout mới phải có spec image D2 và container ready theo tiêu chí lab. Trong lúc rollout, cùng selector có thể còn Pod cũ/đang terminate, nên cần đọc owner ReplicaSet và trạng thái thay thế khi kết quả chưa ổn định.

`imageID` phụ thuộc runtime và có thể thể hiện digest của manifest theo platform, không trùng nguyên chuỗi digest index đa kiến trúc được pin trong spec. Đối chiếu với manifest/index registry và architecture của node; không kết luận sai artifact chỉ vì hai loại digest khác nhau.

Không lấy dòng `Running` thay cho readiness. Pod có thể chạy nhưng chưa qua probe hoặc container đang restart. Một rollout thành công còn cần được nối với kiểm tra chức năng.

### 10.3. Kiểm tra HTTP trong lab

Mở port-forward ở một terminal riêng:

```powershell
kubectl --context gitops-lab -n image-pr-staging port-forward service/pr-image-demo 18080:80
```

Ở terminal khác:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:18080/'
```

Endpoint phải trả thành công theo giao kèo của hai image. Nếu ứng dụng có version/build endpoint đã xác thực, dùng thêm nó để kiểm tra phiên bản. Không giả định mọi image đều trả version tại `/`.

Port-forward tới Service không phải kiểm tra toàn bộ ingress/load balancer hay mọi replica. Với dịch vụ thật, bổ sung kiểm tra những đường truy cập và hành vi quan trọng của môi trường, theo bằng chứng phát hành đã quy định. Dừng port-forward sau khi quan sát xong.

## 11. Khi dùng Kustomize, Helm hoặc version tag

### 11.1. Kustomize: đổi image ở overlay môi trường

Nếu base chứa image có tên `registry.example.com/team/demo-web`, overlay staging có thể quy định:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/team/demo-web
    digest: sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

Thay digest thật. PR đổi trường `digest` ở overlay staging, rồi render để kiểm tra container cuối cùng. Tránh để đồng thời một `newTag` hoặc override ở nơi khác làm ý nghĩa khó đọc. Kiểu dữ liệu image của Kustomize có trường digest; xem [Kustomize image type](https://github.com/kubernetes-sigs/kustomize/blob/master/api/types/image.go).

Argo CD còn hỗ trợ image override trong `source.kustomize.images`; nếu ứng dụng đang dùng nó, cần kiểm tra giá trị hiệu lực thay vì chỉ sửa file overlay. Xem [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Lệnh local như `kustomize edit set image` chỉ nên chạy tại đúng overlay và cần đọc diff vì công cụ có thể định dạng hoặc sửa thêm trường. Không chạy ở base dùng chung nếu mục tiêu chỉ nâng staging.

### 11.2. Helm: chart phải thực sự hỗ trợ digest

Một values file có thể trông như sau **nếu chart định nghĩa và sử dụng các khóa tương ứng**:

```yaml
image:
  repository: registry.example.com/team/demo-web
  digest: sha256:REPLACE_WITH_NEW_DIGEST_HEX
```

Đây không phải giao diện chung bắt buộc của mọi chart. Có chart dùng tên khóa khác hoặc chỉ dùng `image.tag`; thêm một khóa `digest` không được template đọc sẽ không đổi image.

Render bằng đúng chart/version/values của Application. Argo CD áp dụng thứ tự override `parameters > valuesObject > values > valueFiles > values.yaml` của chart, nên một parameter cũ có thể ghi đè values mới. Xem [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Nếu PR nâng `source.targetRevision` của nguồn Helm chart, bạn đang đổi chart version. Chart mới có thể đổi nhiều resource ngoài image. Review đầy đủ manifest diff và changelog theo phạm vi cần thiết, thay vì gọi đó là PR chỉ đổi image.

### 11.3. Dùng version tag khi chính sách cho phép

PR có thể đổi `demo-web:1.4.2` sang `demo-web:1.4.3`, với registry bảo vệ tag và bằng chứng digest tương ứng. Cần ghi nhận artifact thật mà version này đại diện.

Nếu reference có cả tag và digest:

```text
repository:1.4.3@sha256:D1
```

Việc chỉ đổi tag mà giữ digest D1 vẫn chọn nội dung D1 để pull. Trong YAML thật phải dùng digest đầy đủ hợp lệ; dòng trên chỉ diễn giải quan hệ. Reviewer cần kiểm tra cả hai thành phần và tránh giữ thông tin version dễ đọc nhưng gây hiểu nhầm.

## 12. Bot tạo PR cần xử lý race và tính lặp lại

Một bot promotion đáng tin cậy nên có giao kèo rõ:

- Đọc artifact từ job/build đã được phép, không từ một chuỗi tùy ý của PR không tin cậy.
- Xác nhận registry/repository, định dạng digest, platform và bằng chứng kiểm thử theo chính sách.
- Chọn đúng file/kind/name/container/môi trường, giới hạn diff ở mục tiêu được cấp quyền.
- Nếu digest mới bằng digest hiện tại, kết thúc mà không tạo commit/PR rỗng.
- Nếu đã có PR cho cùng ứng dụng/môi trường/digest, tái sử dụng hoặc cập nhật theo quy ước, tránh spam đề xuất.
- Nếu branch đích đổi, cập nhật theo cách bảo toàn thay đổi khác rồi kiểm tra lại, không force-push đè branch chính.
- Nếu build cũ hoàn tất sau build mới, dùng chính sách chọn phiên bản để tránh đề xuất hạ phiên bản ngoài ý muốn.
- Sau khi PR đổi head, chạy lại kiểm tra và tuân thủ yêu cầu review của nội dung mới.

Pseudocode cho ý định, không phải workflow của một nhà cung cấp CI cụ thể:

```text
artifact = lấy kết quả build đã chấp nhận
kiểm chứng artifact và phạm vi môi trường
checkout config branch mới nhất
current = đọc image của đúng container
nếu current == artifact.reference: kết thúc không thay đổi
cập nhật đúng trường cấu hình
render và kiểm tra diff/identity/destination
commit vào branch đề xuất
mở hoặc cập nhật PR với bằng chứng source/build/artifact
chờ cơ chế review/merge của môi trường
```

Tách trigger build source khỏi trigger kiểm tra config để việc bot ghi image không tạo vòng build–commit vô hạn. Nếu dùng nguồn cấu hình riêng, quyền đọc của Argo CD và quyền ghi PR của bot có thể được cấp độc lập.

## 13. Rollback bằng một PR mới

Nếu D2 có lỗi, đánh giá khả năng quay về D1, nhất là khi đã có migration hoặc thay đổi dữ liệu không tương thích. Nếu được phép, tạo PR mới trả đúng image của môi trường về D1, giữ nguyên các cấu hình khác đang cần giữ.

Sau review/merge, thực hiện lại chuỗi: xác định config commit, đọc manifest/diff, sync theo chính sách, kiểm tra rollout và hành vi. Giữ artifact D1 còn tồn tại trong registry và cluster tiếp tục có quyền pull nó.

Không chỉ chạy `kubectl rollout undo` rồi xem đó là desired state mới. Nếu Git vẫn chọn D2, vòng đối soát sau có thể đưa workload về D2. Tương tự, thao tác rollback trong UI Argo CD không tự tạo PR sửa nguồn Git của bạn.

Không rebuild “phiên bản D1” chỉ để rollback rồi gắn tag cũ. Nếu cần đưa đúng nội dung đã biết hoạt động trở lại, dùng artifact có digest đã ghi nhận. Rollback image không tự khôi phục database, dữ liệu volume hay hiệu ứng ngoài hệ thống.

## 14. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| PR merged nhưng Argo CD không có diff | Repository/path/branch/pin của Application | Đối chiếu đúng nguồn được theo dõi, cập nhật pin qua nguồn sở hữu nếu cần |
| Diff vẫn dùng D1 | Kustomize/Helm override, container được sửa, revision render | Sửa nơi sở hữu giá trị hiệu lực, không ép live image để che lỗi nguồn |
| D2 digest sai hoặc không tồn tại | Build metadata, repository registry và manifest inspect | Chọn đúng artifact đã publish, không dùng local/config/layer digest |
| `ImagePullBackOff` | Pod events, registry quyền/CA/network, digest/platform | Sửa điều kiện pull hoặc artifact; việc CI đọc registry được chưa đủ |
| `CrashLoopBackOff` sau khi pull | Log container và giao kèo entrypoint/config/probe | Điều tra ứng dụng, dừng chuyển môi trường tiếp theo khi chưa đạt điều kiện |
| Rollout chờ mãi | Readiness, resource/scheduling, quota và progress condition | Xử lý nguyên nhân cụ thể, không thay probe tùy tiện chỉ để xanh |
| Pod spec là D2 nhưng imageID có digest khác | Index đa kiến trúc và manifest cho node platform | Đối chiếu đúng loại digest/runtime trước khi kết luận |
| Merge một PR nhưng sync thêm thay đổi khác | Branch đã tiến sau review hoặc operation không pin revision | Đánh giá snapshot thực tế và phạm vi được phép triển khai |
| Đổi tag trên registry nhưng không có rollout | Pod template không đổi | Cập nhật image reference qua PR theo quy trình |
| PR chỉ đổi tag nhưng vẫn chạy nội dung cũ | Reference còn digest D1 hoặc tag cache/policy | Kiểm tra chuỗi image hoàn chỉnh và artifact đã được chọn |
| Bot liên tục đề xuất cùng digest | Thiếu no-op/idempotency hoặc trigger lặp | So sánh trạng thái hiện tại và tái sử dụng đề xuất phù hợp |

Khi thu thập bằng chứng, không dump image pull Secret/token. Pod events, selected image reference, config commit và condition thường đủ để xác định bước bị lỗi mà không lộ credential.

## 15. Tiêu chí hoàn thành và dọn lab

Bạn hoàn thành bài khi có chuỗi bằng chứng nhất quán:

1. D2 thuộc đúng repository, tồn tại trên registry và có bằng chứng build/test/platform.
2. PR chỉ thay image của đúng container/môi trường và đã qua cơ chế review yêu cầu.
3. Merge/config commit thực tế chứa artifact được duyệt; Application đọc đúng nguồn đó.
4. Manifest Argo CD render ra image D2, diff có phạm vi đúng và operation xử lý đúng revision.
5. Deployment/Pod rollout tới D2, container ready và kiểm tra HTTP lab đạt yêu cầu.
6. Có thể tạo PR rollback về D1 mà không thay cấu hình không liên quan.

Khi dọn, dừng port-forward, xác định nguồn nào đang sở hữu Application và ngăn việc tạo lại qua nguồn đó. Chọn rõ giữ hay xóa Deployment/Service, đọc finalizer live và kiểm tra hành vi cascade của thao tác xóa. Chỉ dọn namespace lab khi không có tài nguyên cần giữ; credential registry/Git dùng chung và artifact cần cho rollback tiếp tục theo chính sách nền tảng.