# Tạo commit hoặc pull request cập nhật phiên bản triển khai

Một job CI hoàn tất build chưa có nghĩa môi trường đã chọn artifact mới. Bước tiếp theo trong GitOps là tạo thay đổi có thể truy vết vào nguồn cấu hình: commit trực tiếp theo chính sách cho phép, hoặc branch và pull request để review trước merge. Argo CD sau đó đọc nguồn chính thức và đối soát cluster.

Bài này tập trung vào cách xây bước cập nhật cấu hình đáng tin cậy: nhận đầu vào đã kiểm tra, sửa đúng trường, nhận diện không có thay đổi, tạo commit/PR và xử lý các lần chạy lại hoặc thay đổi đồng thời. Phần triển khai được kiểm chứng riêng, không suy từ việc push thành công.

## 1. Chọn đầu ra của job theo chính sách môi trường

| Cách ghi cấu hình | Khi có thể phù hợp | Điều kiện quan trọng |
| --- | --- | --- |
| Commit trực tiếp vào branch được theo dõi | Môi trường đã cho phép automation cập nhật trong phạm vi rõ | Quyền/validation và lịch sử đủ để đánh giá tác động ngay khi branch đổi |
| Branch + PR | Cần review, required checks hoặc tách đề xuất khỏi chấp nhận | Job phải tạo/cập nhật được PR, không chỉ push branch rồi coi là xong |
| Chỉ tạo artifact đề xuất để hệ thống khác nhận | Có bộ điều phối phát hành riêng | Giao kèo chuyển giao và trạng thái hoàn tất phải rõ |

Commit và PR đều cần nội dung cấu hình đúng. PR không tự an toàn nếu bot được bypass merge hoặc validation bị tác giả thay đổi. Ngược lại, một luồng commit trực tiếp được cho phép vẫn cần giới hạn quyền, kiểm tra và khả năng phục hồi.

Argo CD mô tả luồng CI công bố image, cập nhật manifest rồi đẩy thay đổi vào Git; việc gọi sync từ CI là tùy chọn theo kiến trúc. Xem [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 2. Giao kèo đầu vào và đầu ra

### 2.1. Đầu vào phải đủ để chọn đúng mục tiêu

| Trường | Ví dụ ý nghĩa | Kiểm tra cần có |
| --- | --- | --- |
| Ứng dụng | `demo-web` | Thuộc tập ứng dụng job được phép cập nhật |
| Môi trường | `staging` | Ánh xạ tới path/branch đã quy định, không nhận path tùy ý |
| Artifact | Image repository + digest hoặc version hợp lệ | Có trên registry, đúng nguồn build và platform |
| Source commit | Mã đã build/test | Lấy từ job/bằng chứng tin cậy |
| Build identifier | Mã job phát hành | Hợp lệ để dùng trong metadata, không phải chuỗi shell tùy ý |
| Config repository/base branch | Nguồn desired state | Được allow-list và đúng policy môi trường |
| Chế độ | Commit hoặc PR | Được cấu hình bởi chính sách, không tự chọn để vượt review |

Không lấy một image reference tùy ý trong bình luận PR không tin cậy rồi đưa thẳng vào cấu hình production. Xác minh nguồn phát hành của payload và giới hạn giá trị job được sử dụng.

### 2.2. Phân biệt trạng thái hoàn tất

Một bộ trạng thái tham khảo:

```text
NO_CHANGE            artifact đã là giá trị mong muốn trên base được kiểm tra
COMMITTED            đã tạo commit local, chưa chứng minh push thành công
PUSHED               commit/branch đã có trên remote
PROPOSAL_OPEN        PR mở cho thay đổi cụ thể, chưa merge
ALREADY_PROPOSED     đã xác minh có đề xuất tương ứng
MERGED               thay đổi đã vào nguồn chính thức
DEPLOYED_VERIFIED    đã kiểm chứng revision/resource/runtime theo tiêu chí riêng
FAILED_OR_BLOCKED    lỗi thao tác hoặc không đủ điều kiện quyết định
```

Đừng dùng một nhãn “success” cho cả push branch, mở PR và triển khai. Hệ thống theo dõi cần biết pipeline đã hoàn thành trách nhiệm của nó ở bước nào.

`NO_CHANGE` cũng không có nghĩa workload live đã đúng. Nó chỉ nói artifact trong nguồn cấu hình được kiểm tra đã trùng giá trị đầu vào; Argo CD vẫn có thể chưa sync hoặc runtime đang lỗi.

## 3. Chỉ có một nơi sở hữu phiên bản hiệu lực

| Dạng nguồn | Nơi thường cập nhật | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Plain manifest | Image của đúng kind/name/container | Đổi nhầm sidecar/init container hoặc môi trường khác |
| Kustomize | `images` tại overlay được chọn | Override khác ở Application/base làm file sửa không có hiệu lực |
| Helm | Values/parameter theo giao diện chart | Khóa không được chart dùng hoặc lớp override khác ghi đè |
| Helm repository chart | Chart version trong Application/source được quản trị | Thay chart có thể đổi nhiều thứ ngoài image |
| ApplicationSet/App of Apps | Nguồn sinh Application hoặc catalog/pin | Sửa live Application con có thể bị đối soát lại |

Kiểm tra manifest sau render, không chỉ so giá trị trong một file. Nếu app đang ghim config SHA cũ, commit mới lên branch chưa làm nó đổi revision. Nếu app theo branch, một commit mới được phát hiện có thể làm desired state thay đổi. Xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

## 4. Lab và các điều kiện thực hành

Lab minh họa một job cập nhật image của Deployment staging trong config repository. Manifest Deployment dùng JSON để PowerShell có thể xử lý cấu trúc bằng công cụ sẵn có, không cần thay chuỗi trên toàn file. Argo CD directory source có thể đọc manifest JSON.

Cần chuẩn bị:

- Config repository lab có branch `main`, credential Git được cấp ngoài source và policy commit/PR đã xác định.
- PowerShell 7, Git; thêm GitHub CLI nếu thực hành phần PR trên GitHub.
- Hai image đã công bố của ứng dụng HTTP lab, gọi digest là D1 và D2.
- Nếu chạy phần deploy: Argo CD và cluster lab hoạt động, node pull được image, ứng dụng phục vụ `GET /` ở cổng 8080, đúng platform và tài nguyên lab.
- CI chỉ nhận quyền cần thiết cho Git/PR; phần seed/quan sát cluster dùng danh tính quản trị riêng.

Bài không build ứng dụng hoặc tạo registry credential. Không nhập digest giả đủ 64 ký tự để thử rollout; dùng giá trị thực từ kết quả publish đã kiểm chứng. Với bài chỉ thực hành Git/PR, có thể dừng trước phần triển khai, nhưng chưa được gọi đó là deploy thành công.

Giá trị minh họa:

| Thành phần | Giá trị |
| --- | --- |
| Config repository | `https://git.example.com/team/deployment-version-demo.git` |
| Image repository | `registry.example.com/team/demo-web` |
| Target path | `apps/demo/staging/deployment.json` |
| Kubernetes context | `gitops-lab` |
| Namespace workload | `ci-version-staging` |
| Argo CD CLI context | `lab-control` |
| Application/project | `ci-version-staging` |

Cấu trúc:

```text
deployment-version-demo/
├── apps/demo/staging/
│   ├── deployment.json
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

Phần control thuộc quyền quản trị và cần policy riêng. Bot không cần quyền sửa project/destination chỉ để thay image.

## 5. Manifest ban đầu và nguồn Argo CD

### 5.1. Deployment dùng D1

`apps/demo/staging/deployment.json`:

```json
{
  "apiVersion": "apps/v1",
  "kind": "Deployment",
  "metadata": {
    "name": "version-update-demo",
    "labels": {
      "learning.example.com/lab": "ci-version-update"
    }
  },
  "spec": {
    "replicas": 2,
    "selector": {
      "matchLabels": {
        "app": "version-update-demo"
      }
    },
    "template": {
      "metadata": {
        "labels": {
          "app": "version-update-demo"
        }
      },
      "spec": {
        "automountServiceAccountToken": false,
        "containers": [
          {
            "name": "web",
            "image": "registry.example.com/team/demo-web@sha256:REPLACE_WITH_OLD_DIGEST_HEX",
            "ports": [
              {
                "name": "http",
                "containerPort": 8080
              }
            ],
            "readinessProbe": {
              "httpGet": {
                "path": "/",
                "port": "http"
              },
              "periodSeconds": 5
            },
            "resources": {
              "requests": {
                "cpu": "50m",
                "memory": "64Mi"
              },
              "limits": {
                "cpu": "250m",
                "memory": "128Mi"
              }
            }
          }
        ]
      }
    }
  }
}
```

Thay toàn bộ image bằng repository và digest D1 thật. Điều chỉnh yêu cầu tài nguyên/probe cho ứng dụng lab trước khi tạo đường cơ sở nếu cần. Registry private phải có cơ chế pull credential đã chuẩn bị theo nền tảng; không gộp việc cấp credential vào lần nâng image sau đó.

`apps/demo/staging/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: version-update-demo
spec:
  selector:
    app: version-update-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 5.2. Control seed cho lab

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ci-version-staging
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/team/deployment-version-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: ci-version-staging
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
  name: ci-version-staging
  namespace: argocd
spec:
  project: ci-version-staging
  source:
    repoURL: https://git.example.com/team/deployment-version-demo.git
    targetRevision: main
    path: apps/demo/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: ci-version-staging
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL thật. Lab dùng manual sync để quan sát sau khi thay đổi vào `main`. `https://kubernetes.default.svc` chọn cluster cài Argo CD. Nếu app đã do một nguồn cha/set quản lý, đưa manifest vào luồng đó thay vì tạo hai chủ sở hữu.

Review/merge nguồn ban đầu. Nếu thực hành deploy, quản trị viên xác nhận context/ownership rồi tạo namespace và seed:

```powershell
kubectl --context gitops-lab create namespace ci-version-staging
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get ci-version-staging --refresh --argocd-context lab-control
argocd app manifests ci-version-staging --argocd-context lab-control
argocd app diff ci-version-staging --argocd-context lab-control
```

Nếu namespace đã có, kiểm tra thay vì xóa để chạy lại lệnh. Output phải đúng Deployment/Service, image D1 và destination lab. Sync cấu hình đã duyệt và xác nhận đường cơ sở hoạt động trước khi nâng D2.

## 6. Chuẩn bị workspace của job một cách rõ ràng

### 6.1. Kiểm tra exit code của chương trình native

Trong PowerShell, đừng chỉ đặt `$ErrorActionPreference = 'Stop'` rồi mặc định mọi lỗi `git` sẽ làm job dừng ở mọi cấu hình runtime. Kiểm tra exit code trực tiếp cho các lệnh native cần thành công.

Hàm nhỏ dùng cho các thao tác Git thông thường trong các bước tiếp theo:

```powershell
$ErrorActionPreference = 'Stop'

function Invoke-GitChecked {
  param([string[]]$GitArguments)
  $result = & git @GitArguments
  $gitExit = $LASTEXITCODE
  if ($gitExit -ne 0) {
    throw "Git operation failed with exit code $gitExit"
  }
  return $result
}
```

Lệnh có exit code đặc biệt như `git diff --quiet` được xử lý riêng ở phần sau. Không gộp mọi mã khác 0 thành cùng một ý nghĩa.

### 6.2. Checkout sạch từ base đã biết

Ví dụ CI đã checkout config repository vào thư mục `deployment-version-demo`:

```powershell
$repoDir = (Resolve-Path 'deployment-version-demo').Path
$targetRel = 'apps/demo/staging/deployment.json'
$imageRepository = 'registry.example.com/team/demo-web'
$newDigest = 'sha256:REPLACE_WITH_NEW_DIGEST_HEX'
$buildId = 'build-1042'

if ($newDigest -cnotmatch '^sha256:[0-9a-f]{64}$') {
  throw 'Invalid published image digest'
}
if ($buildId -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') {
  throw 'Invalid build identifier'
}
$newImage = $imageRepository + '@' + $newDigest
$dirty = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'status', '--porcelain'))
if ($dirty.Count -ne 0) { throw 'Workspace must be clean' }

Invoke-GitChecked -GitArguments @('-C', $repoDir, 'fetch', 'origin')
$baseCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'origin/main')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'switch', '--detach', $baseCommit)
```

Thay giá trị thật trước khi chạy. Repository/image/môi trường/path trong ví dụ là cấu hình được allow-list của job, không phải chuỗi tùy ý truyền từ PR không tin cậy.

Không reset/xóa thay đổi của người dùng để làm checkout sạch. Workspace job dùng riêng và trạng thái đã biết giúp tránh commit nhầm file tồn dư. Detached base chưa phải lỗi; job sẽ tạo branch đề xuất sau khi biết có thay đổi.

## 7. Cập nhật đúng trường và phát hiện NO_CHANGE

### 7.1. Kiểm tra mục tiêu trước khi viết

```powershell
$targetPath = Join-Path $repoDir $targetRel
$beforeText = [IO.File]::ReadAllText($targetPath)
$manifest = $beforeText | ConvertFrom-Json

if ($manifest.apiVersion -cne 'apps/v1' -or
    $manifest.kind -cne 'Deployment' -or
    $manifest.metadata.name -cne 'version-update-demo') {
  throw 'Unexpected manifest identity'
}
$web = @($manifest.spec.template.spec.containers | Where-Object name -CEQ 'web')
if ($web.Count -ne 1) { throw 'Expected exactly one web container' }
$oldImage = $web[0].image
if ($oldImage -ceq $newImage) {
  Write-Output 'RESULT=NO_CHANGE'
  exit 0
}
```

Khối này dành cho một script job độc lập; `exit 0` kết thúc job cập nhật vì không có diff cần tạo. Nếu ghép vào hàm/library, trả trạng thái tương ứng theo giao kèo của hệ thống thay vì đóng cả host ngoài ý muốn.

Không tạo commit rỗng để kích hoạt deployment. Nếu image trong Git đã là D2 nhưng runtime sai, xử lý ở vòng đối soát/rollout; tạo thêm commit cùng nội dung không thay thế điều tra nguyên nhân.

### 7.2. Xác nhận chỉ image thay đổi về mặt cấu trúc

```powershell
$beforeCanonical = ($beforeText | ConvertFrom-Json) | ConvertTo-Json -Depth 100
$web[0].image = $newImage
$afterText = $manifest | ConvertTo-Json -Depth 100

$verify = $afterText | ConvertFrom-Json
$verifyWeb = @($verify.spec.template.spec.containers | Where-Object name -CEQ 'web')
if ($verifyWeb.Count -ne 1 -or $verifyWeb[0].image -cne $newImage) {
  throw 'Image update verification failed'
}
$verifyWeb[0].image = $oldImage
$restoredCanonical = $verify | ConvertTo-Json -Depth 100
if ($restoredCanonical -cne $beforeCanonical) {
  throw 'Unexpected semantic change outside the selected image'
}

[IO.File]::WriteAllText(
  $targetPath,
  $afterText + [Environment]::NewLine,
  [Text.UTF8Encoding]::new($false)
)
```

Đây là kiểm tra phạm vi cho manifest JSON có schema lab đã biết. Nó không thay thế validation Kubernetes, kiểm tra duplicate keys/schema tổng quát hoặc runtime. Serializer có thể đổi định dạng; nên dùng cùng phiên bản/cách format từ đường cơ sở và đọc diff văn bản để giữ PR dễ review.

`ConvertTo-Json` cần depth đủ cho cấu trúc manifest để tránh mất nội dung do giới hạn depth; xem [ConvertTo-Json](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertto-json).

## 8. Kiểm tra diff rồi tạo commit

### 8.1. Chỉ cho phép file mục tiêu

Tiếp tục trong workspace của job:

```powershell
$changedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--name-only'))
$untrackedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'ls-files', '--others', '--exclude-standard'))
if ($changedFiles.Count -ne 1 -or $changedFiles[0] -cne $targetRel) {
  throw 'Unexpected changed file set'
}
if ($untrackedFiles.Count -ne 0) { throw 'Unexpected untracked files' }
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--check')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--', $targetRel)
```

Không dùng `git add .` chỉ vì job có workspace riêng. Stage đúng file giúp tránh đưa log, output render, credential hoặc file phát sinh ngoài ý định vào commit.

Nếu chạy validation/render tạo file, để output ở vùng tạm không thuộc nguồn Application, rồi kiểm tra lại tập file sẽ stage. Với JSON lab, có thể dùng validation của nền tảng; nếu gọi Kubernetes server-side dry-run cần credential, hãy thiết kế một job kiểm tra riêng có quyền phù hợp thay vì đưa kubeconfig quản trị vào job đề xuất.

### 8.2. Phân biệt diff với lỗi công cụ

`git diff --quiet` dùng exit code 0 khi không có khác biệt, 1 khi có khác biệt. Các mã lỗi khác cần được xử lý như lỗi. Xem [git diff](https://git-scm.com/docs/git-diff).

Ví dụ nếu dùng nó làm một guard bổ sung:

```powershell
& git -C $repoDir diff --quiet -- $targetRel
$diffExit = $LASTEXITCODE
if ($diffExit -eq 0) {
  Write-Output 'RESULT=NO_CHANGE'
  exit 0
}
if ($diffExit -ne 1) { throw 'git diff failed' }
```

Khối này không gọi `Invoke-GitChecked`, vì mã 1 có ý nghĩa hợp lệ. Nếu runner cấu hình tự biến native exit code khác 0 thành exception, cần cho phép/xử lý mã dự kiến trong wrapper của CI. Không dùng `|| true` chung cho mọi lỗi rồi tiếp tục commit.

### 8.3. Tạo branch đề xuất có khóa nhận diện

Một branch xác định theo môi trường/ứng dụng/digest giúp phát hiện chạy lại cùng đề xuất:

```powershell
$proposalBranch = 'promote/staging-demo-' + $newDigest.Substring(7)
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'switch', '-c', $proposalBranch)
```

Ví dụ này dành cho một đề xuất mới trong workspace sạch. Nếu local/remote branch hoặc PR tương ứng đã tồn tại, không tự ghi đè/xóa nó; đi theo luồng kiểm tra đề xuất có sẵn ở phần sau. Digest đầy đủ trong khóa tránh xem hai digest cùng prefix ngắn là cùng một release.

Git hỗ trợ tạo branch khi switch; xem [git switch](https://git-scm.com/docs/git-switch). Không dùng cờ reset branch chỉ để làm mẫu chạy lại thành công.

### 8.4. Stage và commit đúng phạm vi

Cấu hình tác giả commit cho bot theo tổ chức trong workspace job, không sửa Git global của máy dùng chung:

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'config', '--local', 'user.name', 'Config Promotion Bot')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'config', '--local', 'user.email', 'config-promotion@example.test')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'add', '--', $targetRel)
$stagedFiles = @(Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--cached', '--name-only'))
if ($stagedFiles.Count -ne 1 -or $stagedFiles[0] -cne $targetRel) {
  throw 'Unexpected staged file set'
}
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'diff', '--cached', '--check')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'commit', '-m', "Promote demo staging to $buildId")
$configProposalCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'HEAD')
```

Thay email/tên theo danh tính bot của bạn. Tác giả commit không thay thế xác thực: Git server audit và credential actor mới cho biết ai có quyền push.

Tới đây mới đạt `COMMITTED`. Chưa có bằng chứng commit đã lên remote, PR đã mở hoặc môi trường đã đổi.

## 9. Đường PR: push branch rồi mở đề xuất

### 9.1. Push ref cụ thể

```powershell
$proposalRefspec = 'HEAD:refs/heads/' + $proposalBranch
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'push', '--set-upstream', 'origin', $proposalRefspec)
```

Refspec tường minh giúp tránh đẩy nhầm ref theo cấu hình push mặc định của runner. Push thành công nghĩa branch/commit có trên remote, không phải đã vào `main`.

Không nhúng token trong URL hoặc in credential ra log để debug. CI cung cấp credential Git qua cơ chế đã chọn; API token tạo PR và credential Git có thể có phạm vi/xác thực khác nhau.

### 9.2. Ví dụ mở PR bằng GitHub CLI

Nếu dùng GitHub/GitHub Enterprise hỗ trợ công cụ này, chuẩn bị `gh` và xác thực automation ngoài source. Thay repository/host bằng giá trị thật. Với GitLab/Bitbucket, dùng API/công cụ tương đương theo cùng giao kèo.

Nội dung PR nên được tạo từ các giá trị đã kiểm tra và lưu vào file tạm ngoài Git checkout:

```powershell
$githubRepo = 'example/deployment-version-demo'
$sourceCommit = 'REPLACE_WITH_VERIFIED_SOURCE_COMMIT'
$buildUrl = 'https://ci.example.test/builds/build-1042'
$bodyPath = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
$body = @"
Nâng image container web của demo staging từ artifact hiện tại sang artifact đã kiểm tra.

Application: ci-version-staging
Path: apps/demo/staging/deployment.json
Base config commit: $baseCommit
Proposal config commit: $configProposalCommit
Old image: $oldImage
New image: $newImage
Source commit: $sourceCommit
Build evidence: $buildUrl

Phạm vi: chỉ image của container web; không đổi identity, Service hoặc destination.
Validation: kiểm tra cấu trúc và phạm vi diff; bổ sung kết quả kiểm thử thực tế tại đây.
Deploy: Application theo main, manual sync trong lab sau merge.
Recovery: đề xuất commit/PR mới trở lại artifact đã được chấp nhận khi đủ điều kiện.

Promotion-Key: staging/demo/$newDigest
"@
[IO.File]::WriteAllText($bodyPath, $body, [Text.UTF8Encoding]::new($false))
$prTitle = "Promote demo staging to $buildId"
& gh pr create --repo $githubRepo --base main --head $proposalBranch --title $prTitle --body-file $bodyPath
if ($LASTEXITCODE -ne 0) { throw 'PR creation failed; inspect remote state before retry' }
```

Thay source commit/build URL bằng bằng chứng thật trước khi tạo PR. File tạm và nội dung ví dụ là artifact của job, không phải file cần commit vào manifest path. Đọc lại body để bảo đảm không vô tình gắn nhãn validation chưa được chạy.

`--body-file` giữ nội dung nhiều dòng rõ ràng, không cần ghép newline/escaping thành một lệnh dài. GitHub CLI mô tả các tham số tại [gh pr create](https://cli.github.com/manual/gh_pr_create).

Sau khi tạo, job nên ghi nhận PR number/URL, head SHA và promotion key theo output API của nền tảng. Không chỉ ghi một dòng “pushed” khi trách nhiệm của job là mở PR.

### 9.3. Xử lý PR đã có

Có thể tìm PR mở theo base/head bằng truy vấn đọc:

```powershell
$openPrJson = & gh pr list --repo $githubRepo --base main --head $proposalBranch --state open --json number,url,headRefName
if ($LASTEXITCODE -ne 0) { throw 'Cannot query existing proposals' }
$openPrs = @($openPrJson | ConvertFrom-Json)
$openPrs | Select-Object number, url, headRefName
```

Xem [gh pr list](https://cli.github.com/manual/gh_pr_list). Trước khi trả `ALREADY_PROPOSED`, cần xác nhận PR thực sự đề xuất cùng app/môi trường/digest và không có sửa thêm ngoài phạm vi. Tên branch hoặc marker trong body là khóa tìm kiếm, không phải bằng chứng nội dung đã được kiểm tra.

Các trường hợp cần phân biệt:

| Trạng thái remote | Cách xử lý |
| --- | --- |
| Không có branch/PR | Tạo đề xuất mới từ base đã kiểm tra |
| Có branch và PR đúng nội dung | Tái sử dụng, ghi nhận PR thay vì mở thêm |
| Có branch đúng commit nhưng chưa có PR | Sau khi kiểm chứng, có thể hoàn tất bước mở PR còn thiếu |
| Có branch/PR cùng tên nhưng nội dung khác | Dừng để điều phối/review, không ghi đè mù |
| PR đã merge và main đã có artifact | Kết quả có thể là NO_CHANGE sau khi đọc lại main |
| PR đã đóng không merge | Áp dụng chính sách mở lại/tạo đề xuất mới, không tự coi như đã được chấp nhận |

Nếu lệnh tạo PR timeout, PR có thể đã tồn tại trên server. Truy vấn trạng thái trước khi retry; lỗi mạng không tự chứng minh thao tác phía server chưa diễn ra.

## 10. Đường commit trực tiếp khi chính sách cho phép

Nếu môi trường cho phép bot ghi thẳng branch được theo dõi, bỏ bước tạo PR nhưng vẫn thực hiện validation, stage đúng file, commit và ghi nhận artifact/base/config SHA.

Sau khi commit được tạo từ base phù hợp:

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'push', 'origin', 'HEAD:refs/heads/main')
```

Lệnh chỉ thành công khi Git server/policy cho phép và cập nhật đáp ứng quy tắc của ref. Nếu branch đã tiến lên, push có thể bị non-fast-forward. Git mặc định từ chối cập nhật branch làm mất lịch sử; xem [git push](https://git-scm.com/docs/git-push).

Không thêm `--force` hoặc đổi sang credential có bypass chỉ để làm job xanh. Một direct push được chấp nhận có thể trở thành desired state ngay khi Argo CD làm mới; quyền ghi branch chính là một phần của quyền phát hành gián tiếp.

Đừng để job tự đổi từ PR sang direct push sau khi PR creation bị lỗi. Chế độ ghi là quyết định chính sách, không phải phương án fallback cho lỗi quyền/API.

## 11. Branch tiến lên và các lần chạy đồng thời

### 11.1. Cập nhật từ base mới, không giữ checkout cũ bằng mọi giá

Hai job có thể cùng đọc base A. Job thứ nhất tạo thay đổi B, người khác tạo C trên main. Job thứ hai không được xóa C để đẩy một nhánh dựa trên A vào main.

Trình tự xử lý phù hợp là:

1. Fetch trạng thái mới và xác định artifact hiện được chọn.
2. Áp dụng chính sách release: còn cần đề xuất artifact đầu vào không?
3. Nếu vẫn cần, tạo lại thay đổi cấu trúc từ base mới hoặc tích hợp conflict có kiểm soát.
4. Chạy lại validation/diff vì ngữ cảnh đã đổi.
5. Push/mở/cập nhật PR theo chính sách, với giới hạn retry hữu hạn.

Mẫu code trong bài cố ý không reset/force-push branch đã có và không tự giải quyết conflict. Nó là lõi tạo đề xuất mới; hệ thống production cần bao quanh bằng bước điều phối trạng thái remote, chọn release và kiểm tra lại. Khi không đủ dữ kiện, dừng với thông tin cụ thể tốt hơn ghi đè thay đổi khác.

### 11.2. Hoàn tất build ngược thứ tự

Build 1041 có thể chậm hơn build 1042. Nếu chỉ lấy “job vừa xong” làm phiên bản mới nhất, bot có thể đề xuất quay lại artifact cũ ngoài ý muốn.

Cần một chính sách thứ tự rõ: source lineage, release identifier do hệ thống phát hành quản lý hoặc một lựa chọn được phê duyệt. Không so sánh ngẫu nhiên chuỗi digest để biết phiên bản nào mới hơn; digest nhận diện nội dung, không mã hóa thứ tự phát hành.

### 11.3. Khóa và concurrency theo đúng miền

Có thể serialize các job đề xuất cho cùng app/môi trường, nhưng không mặc định cần khóa toàn bộ repository cho mọi ứng dụng. PR khác app có thể cùng tồn tại nếu thay đổi độc lập, trong khi sửa base dùng chung cần xét ảnh hưởng rộng hơn.

Một khóa CI chỉ bảo vệ các job tuân thủ nó, không chặn người hoặc hệ thống khác push/merge. Vẫn phải xử lý branch đã đổi và kiểm tra trạng thái remote ở thời điểm thao tác.

## 12. Kiểm tra PR và tránh vòng lặp pipeline

Một quy trình CI có thể tách:

```mermaid
flowchart LR
    S[Source được chấp nhận] --> B[Build và publish artifact]
    B --> U[Job cập nhật cấu hình]
    U --> P[Commit hoặc PR]
    P --> V[Validation cấu hình]
    V --> M[Thay đổi vào nguồn chính thức]
    M --> A[Argo CD]
```

Validation cấu hình không nên mặc định build lại source rồi lại ghi một commit cấu hình mới. Chỉ cần một vòng phản hồi sai là bot có thể tạo liên tục commit/build/PR không có giá trị.

Các điểm cần kiểm tra:

- Trigger build và trigger config khác nhau theo trách nhiệm.
- Job cập nhật trả NO_CHANGE khi artifact đã đúng.
- PR cùng promotion key được kiểm tra/tái sử dụng.
- Workflow/credential tạo PR có thật sự kích hoạt required checks theo hành vi nền tảng không?
- Việc bỏ qua CI có làm required checks không bao giờ hoàn tất không?
- Job có được phép chạy workflow/script do nội dung không tin cậy sửa không?

Không dùng `[skip ci]` như cách sửa chung cho mọi vòng lặp. Cần thiết kế trigger và job graph đúng, đồng thời hiểu chính sách checks của nhà cung cấp. GitHub mô tả workflow/trigger như các thành phần cấu hình riêng; xem [Workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows).

## 13. Sau merge/push: Argo CD có thực sự nhận phiên bản mới?

### 13.1. Đọc đúng config commit chính thức

Sau PR merge, head SHA của PR có thể khác merge/squash SHA. Sau direct push, remote main có thể tiếp tục tiến lên. Đối chiếu commit thực tế đã được chấp nhận và nội dung file tại commit đó.

```powershell
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'fetch', 'origin')
$officialConfigCommit = Invoke-GitChecked -GitArguments @('-C', $repoDir, 'rev-parse', 'origin/main')
Invoke-GitChecked -GitArguments @('-C', $repoDir, 'show', "${officialConfigCommit}:apps/demo/staging/deployment.json")
```

Đừng gắn mọi kết quả của đầu `main` hiện tại với riêng PR của bạn nếu có commit khác đồng thời. Nêu rõ revision được phép deploy và kiểm tra nội dung của snapshot ấy.

### 13.2. Quan sát bằng danh tính phù hợp

Trong phiên quản trị/quan sát cluster riêng của lab:

```powershell
argocd app get ci-version-staging --refresh --argocd-context lab-control
argocd app manifests ci-version-staging --argocd-context lab-control
argocd app diff ci-version-staging --argocd-context lab-control
```

Desired manifest phải dùng image D2 và chỉ đổi phạm vi đã kiểm tra. Nếu app ghim SHA cũ hoặc có override khác, commit mới chưa đủ để nó chọn D2. Sửa đúng nguồn đang sở hữu Application/parameter, không ép live Deployment để che lỗi source.

Lab đang manual sync. Sau khi xác nhận đúng snapshot và giữ nguồn ổn định, sync revision đã chấp nhận:

```powershell
argocd app sync ci-version-staging --revision $officialConfigCommit --argocd-context lab-control
argocd app wait ci-version-staging --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n ci-version-staging rollout status deployment/version-update-demo --timeout=240s
```

`--revision` chọn snapshot cho operation, không tự đổi việc Application theo main. Nếu main đã có thay đổi mới, đọc lại desired revision và phạm vi trước khi kết luận Synced. Với auto-sync được thiết kế ở hệ thống khác, không cần thêm một lệnh sync từ job đề xuất; xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 13.3. Xác minh workload thay vì chỉ nhìn PR

```powershell
kubectl --context gitops-lab -n ci-version-staging get deployment version-update-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n ci-version-staging get pods -l app=version-update-demo
```

Image desired phải là D2; các Pod active cần thuộc rollout mới và đáp ứng readiness. Khi kiểm tra imageID đa kiến trúc, đối chiếu index/manifest/platform thay vì buộc mọi runtime báo cùng chuỗi digest index.

Có thể port-forward Service và kiểm tra `GET /` theo giao kèo lab. Với hệ thống thật, bổ sung tiêu chí nghiệp vụ/quan sát của dịch vụ. Push/merge/Synced đều không tự chứng minh mọi tiêu chí runtime đã đạt.

## 14. Phục hồi bằng thay đổi mới có thể truy vết

Nếu artifact mới không đạt, đánh giá khả năng quay về artifact trước đó. Tạo commit/PR mới trả đúng image về digest đã biết hoạt động, giữ các cấu hình khác cần giữ, rồi đi lại chuỗi validation/merge/sync/quan sát.

Không reset branch chính hoặc gắn lại tag cũ để lịch sử trông như chưa có lần phát hành. Giữ artifact cũ còn pull được theo thời gian phục hồi yêu cầu. Build lại cùng source để “tái tạo bản cũ” không bảo đảm tạo cùng nội dung.

Nếu push/PR lỗi nửa chừng, trước hết xác định đã có gì ở local/remote: commit, branch, PR hoặc merge. Sau đó tiếp tục từ bước thiếu với kiểm tra trạng thái, không chạy lại mọi mutation một cách mù quáng.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xét | Cách xử lý |
| --- | --- | --- |
| Commit báo nothing to commit | Artifact đã đúng hoặc bộ sửa không tác động đúng chỗ | Trả NO_CHANGE nếu đã xác minh, nếu không thì sửa logic mục tiêu |
| PR có nhiều file ngoài dự kiến | Workspace bẩn, add toàn bộ, output render lẫn source | Dừng, stage đúng file và quản lý output tạm riêng |
| File đổi nhưng rendered image không đổi | Override khác hoặc sai key/container/path | Kiểm tra giá trị hiệu lực và schema nguồn |
| Git lỗi nhưng job vẫn xanh | Không kiểm tra native exit code hoặc nuốt mọi mã lỗi | Phân biệt mã hợp lệ và lỗi, dừng đúng bước |
| Push non-fast-forward | Branch đích đã có thay đổi mới | Fetch, đánh giá release/base và tạo lại/integrate có kiểm tra |
| Push xong nhưng không có PR | Bước API thiếu quyền hoặc timeout | Query trạng thái rồi hoàn tất bước mở PR nếu cần |
| Rerun tạo nhiều PR giống nhau | Không có khóa đề xuất và kiểm tra remote | Dùng app/môi trường/artifact làm khóa, xác minh trước tái sử dụng |
| Build cũ làm hạ phiên bản | Dùng thứ tự job hoàn tất làm thứ tự release | Áp dụng chính sách release/source rõ ràng |
| PR merged nhưng app vẫn cũ | App theo nguồn/pin/path khác hoặc chưa sync | Đối chiếu Application live và revision nguồn |
| Workflow chạy vô hạn | Config update lại kích hoạt build/update cùng chuỗi | Tách trigger/trách nhiệm và xử lý no-op |
| Job đề xuất cần cluster-admin | Luồng đề xuất và deploy bị trộn quyền | Tách credential/job, chỉ cấp API deploy khi có nhu cầu riêng |

## 16. Tiêu chí hoàn thành và dọn lab

Bài đạt mục tiêu khi bạn có thể chứng minh job chọn đúng mục tiêu, cập nhật duy nhất image về mặt cấu trúc, trả NO_CHANGE đúng lúc và chỉ stage file được phép. Với đường PR, cần có đề xuất remote thực tế và trạng thái rõ; với direct commit, cần biết chính sách nào cho phép push và config SHA nào đã vào nguồn chính thức.

Cần giải thích được cách xử lý branch tiến lên, PR đã có, lỗi mạng không rõ kết quả và build hoàn tất ngược thứ tự. Kết quả Git/PR được báo riêng với kết quả Argo CD/runtime.

Nếu thực hành deploy và dọn lab, dừng port-forward, kiểm tra nguồn sở hữu Application để tránh tự tạo lại, chọn rõ giữ hay xóa Deployment/Service và đọc finalizer/cascade thực tế. Chỉ dọn namespace/tài nguyên lab đã xác nhận ownership; không xóa credential dùng chung hoặc artifact vẫn cần cho rollback. Nhánh/PR lab chỉ đóng/dọn theo trạng thái đã xác minh, không xóa branch của đề xuất còn đang được người khác review.