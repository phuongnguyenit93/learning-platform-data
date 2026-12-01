# Chờ kết quả Argo CD qua CLI hoặc API khi quy trình cần xác nhận

Một pipeline đã merge cấu hình cần biết khi nào môi trường thực sự tiếp nhận thay đổi. Nếu chỉ chờ Application có `Healthy`, job có thể đọc trạng thái của phiên bản cũ và báo thành công quá sớm. Nếu chỉ chờ một operation `Succeeded`, job có thể xác nhận nhầm lần sync trước đó hoặc một thao tác không thuộc lần phát hành hiện tại.

Bài này xây dựng điều kiện chờ gắn với Application, nguồn cấu hình và revision được chấp nhận. Ta dùng CLI cho thao tác đơn giản, JSON/API khi cần kiểm tra chính xác hơn, đồng thời tách kết quả đối soát khỏi bằng chứng runtime của ứng dụng.

## 1. Quy trình đang cần xác nhận điều gì?

Có hai mục tiêu thường bị trộn lẫn:

| Mục tiêu | Câu hỏi cần trả lời | Bằng chứng chính |
| --- | --- | --- |
| Xác nhận hội tụ | App hiện có khớp nguồn/revision được chấp nhận và đạt health yêu cầu không? | Source/destination đúng, compared revision đúng, Synced, health và trạng thái operation hiện tại |
| Xác nhận operation cụ thể | Lệnh sync của lần chạy CI này đã hoàn tất thành công chưa? | Operation được tương quan với run ID, đúng revision, phase và kết quả hoàn tất |

Hội tụ có thể xảy ra mà không cần operation mới. Ví dụ commit chỉ sửa tài liệu ngoài source path hoặc manifest render không đổi: Application có thể so sánh với config commit mới và vẫn Synced, trong khi last operation thuộc commit cũ. Nếu giao kèo chỉ yêu cầu hội tụ, không nên ép phải có sync mới để tạo một bản ghi Succeeded.

Ngược lại, nếu giao kèo yêu cầu chứng minh một operation đã thực thi hooks hoặc bước triển khai cụ thể, trạng thái hội tụ chung chưa đủ. Cần liên kết operation với lần chạy và kiểm tra kết quả của chính nó.

## 2. Những trường trạng thái có ý nghĩa khác nhau

| Trường JSON | Ý nghĩa cần hiểu |
| --- | --- |
| `metadata.name`, `metadata.namespace`, `metadata.uid` | Danh tính Application; UID giúp phát hiện app bị xóa rồi tạo lại cùng tên |
| `spec.project`, `spec.source`, `spec.destination` | Cấu hình App đang được quản lý |
| `status.sync.comparedTo` | Nguồn/đích dùng trong lần so sánh được ghi nhận |
| `status.sync.revision` | Revision của phép so sánh với một nguồn |
| `status.sync.revisions` | Các revision tương ứng nhiều nguồn |
| `status.sync.status` | Trạng thái đồng bộ như Synced/OutOfSync/Unknown |
| `status.health.status` | Health tổng hợp theo tài nguyên/health check có hiệu lực |
| `operation` | Yêu cầu operation đang chờ/được xử lý nếu có |
| `status.operationState` | Thông tin operation được ghi nhận, có thể là operation trước |
| `status.operationState.syncResult.revision` | Revision mà operation đó thực hiện |
| `status.reconciledAt` | Thời điểm reconcile được ghi nhận, không phải ID của một lần phát hành |

Các trường và cấu trúc operation được định nghĩa trong [Application API types](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go). Khi triển khai client thật, kiểm tra schema/phiên bản của server đang dùng, vì tài liệu nhánh phát triển có thể có trường mới hơn cài đặt của bạn.

Cần tránh ba suy luận sai:

- `Healthy` không tự nói health thuộc config commit mà CI đang chờ.
- `status.sync.revision=C2` không tự nói operation đã sync C2; phải đọc sync status và operation nếu giao kèo cần operation.
- `operationState.phase=Succeeded` không tự nói đó là operation vừa được CI khởi tạo.

## 3. Điều kiện thành công nên gắn với một giao kèo

Với Application một nguồn Git, một điều kiện hội tụ bảo thủ có thể là:

```text
Đúng Application và UID đã theo dõi
AND đúng project/repository/path/destination đã duyệt
AND cấu hình Application không bị thay ngoài kế hoạch trong lúc chờ
AND trạng thái so sánh phản ánh đúng nguồn/đích hiện tại
AND compared revision = expected config commit
AND sync = Synced
AND health = Healthy theo giao kèo của ứng dụng
AND không còn operation đang chờ/chạy
AND không có condition lỗi đang cần xử lý
```

Nếu cần operation cụ thể, bổ sung:

```text
Operation có đúng run ID của lần yêu cầu
AND phase = Succeeded, có thời điểm hoàn tất
AND syncResult revision = expected config commit
AND operation là sync đầy đủ được phép, không phải dry-run/local/partial ngoài giao kèo
```

Đây là điều kiện cho bài thực hành, không phải công thức duy nhất cho mọi workload. Rollout có pause chủ ý có thể cần một gate `Suspended` rồi mới có bước promote. App of Apps cần kiểm tra các app con theo tiêu chí riêng. Một app chứa tài nguyên chưa có health check phù hợp cần thiết kế health trước khi dùng Healthy làm điều kiện phát hành.

Không đổi thành “bất kỳ trạng thái nào không phải Degraded thì thành công”. Unknown, Missing, Progressing và Suspended đều cần được hiểu theo giao kèo.

## 4. Chuẩn bị quyền và kết nối

Job chỉ quan sát thường cần `applications,get` cho đúng app/project; không cần kubeconfig quản trị cluster. Job gọi sync còn cần quyền sync và chính sách chọn revision tương ứng. Dùng danh tính CI có phạm vi rõ, thời hạn/thu hồi theo cơ chế nền tảng.

Ví dụ role chỉ đọc được ghép vào AppProject đã được quản trị:

```yaml
roles:
  - name: ci-observer
    policies:
      - p, proj:ci-confirm:ci-observer, applications, get, ci-confirm/ci-confirm-staging, allow
```

Đây là đoạn cấu hình role, không phải AppProject đầy đủ để ghi đè nguồn/destination hiện có. Xét cả global/default role và group mapping để đánh giá quyền hiệu lực. Xem [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

Với headless CI, dùng phương án project token/OIDC hoặc cơ chế được cài đặt hỗ trợ. Không đưa mật khẩu admin vào job chỉ để GET trạng thái. Xem [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication).

Kết nối cần xác minh TLS bằng CA phù hợp. Không dùng `--insecure`, bỏ kiểm tra certificate hoặc chuyển plaintext làm mặc định cho ví dụ chờ kết quả. Với proxy không hỗ trợ gRPC/HTTP2, kiểm tra cấu hình `--grpc-web`/root path tương ứng, thay vì kết luận trạng thái ứng dụng lỗi chỉ vì CLI không kết nối được.

## 5. Lab tạo một thay đổi có thể quan sát

### 5.1. Phạm vi và điều kiện

Lab dùng một Deployment HTTP nhỏ và một Service trong namespace thử nghiệm. Cần hai image đã công bố, kiểm thử và pull được ở cluster, gọi là D1/D2. Chúng phải cùng giao kèo: lắng nghe cổng 8080 và `GET /` trả thành công. Image repository/platform/credential pull được nền tảng chuẩn bị trước.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Config repository | `https://git.example.com/team/ci-confirm-config.git` |
| Namespace Argo CD/Application | `argocd` |
| AppProject | `ci-confirm` |
| Application | `ci-confirm-staging` |
| Destination namespace | `ci-confirm-staging` |
| Kubernetes context quản trị lab | `gitops-lab` |
| Argo CD CLI context | `lab-control` |

Thay URL/context/digest bằng giá trị thật. Tên tài nguyên/namespace phải chưa thuộc ứng dụng khác. Bài không build image, không tạo cluster và không cấp credential production.

Cây nguồn:

```text
ci-confirm-config/
├── apps/demo/staging/
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

### 5.2. Workload đường cơ sở

`apps/demo/staging/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ci-confirm-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: ci-confirm-demo
  template:
    metadata:
      labels:
        app: ci-confirm-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/team/demo-web@sha256:REPLACE_WITH_DIGEST_D1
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

`apps/demo/staging/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ci-confirm-demo
spec:
  selector:
    app: ci-confirm-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Thay image bằng reference D1 thật trước khi commit/deploy. Điều chỉnh resource/probe và image pull configuration cho ứng dụng lab từ đường cơ sở. Không dùng một digest giả chỉ đúng độ dài.

### 5.3. Control do quản trị sở hữu

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ci-confirm
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/team/ci-confirm-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: ci-confirm-staging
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
  name: ci-confirm-staging
  namespace: argocd
spec:
  project: ci-confirm
  source:
    repoURL: https://git.example.com/team/ci-confirm-config.git
    targetRevision: main
    path: apps/demo/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: ci-confirm-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

Thay repository URL. Mẫu auto-sync dùng trường `enabled` cần phiên bản/CRD hỗ trợ; kiểm tra cài đặt đang dùng. App chỉ đọc workload path, không đọc control. Server `https://kubernetes.default.svc` chọn cluster chứa Argo CD của lab.

Review/merge/push cấu hình D1. Quản trị viên kiểm tra ownership, tạo namespace riêng rồi seed project/app:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace ci-confirm-staging
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
```

Nếu namespace có sẵn, kiểm tra trước khi dùng, không xóa để chạy lại mẫu. Nếu control đã do App of Apps/ApplicationSet sở hữu, dùng đúng nguồn của nó. Khi app D1 đã sync và workload sẵn sàng, mới bắt đầu thử thay đổi D2.

### 5.4. Commit mong đợi là config commit sau merge

Tạo PR chỉ đổi image D1 sang D2, review/merge theo quy trình. Ghi lại **config commit chính thức** chứa thay đổi, gọi là C2. Nó có thể khác SHA PR head khi dùng merge/squash/rebase.

Không dùng source SHA của repository build hoặc image digest làm `expectedRevision` cho phép so sánh Git của app. Trong lúc lab chờ C2, giữ nguồn cấu hình ổn định để quan sát; với hệ thống có concurrency, cần chính sách khi revision khác thay thế C2.

Các biến chung cho phần chờ:

```powershell
$appName = 'ci-confirm-staging'
$appNamespace = 'argocd'
$argoContext = 'lab-control'
$expectedRevision = 'REPLACE_WITH_FULL_CONFIG_COMMIT_C2'
$expectedRepo = 'https://git.example.com/team/ci-confirm-config.git'
$expectedPath = 'apps/demo/staging'
$expectedProject = 'ci-confirm'
$expectedServer = 'https://kubernetes.default.svc'
$expectedDestinationNamespace = 'ci-confirm-staging'
```

Thay SHA/URL/context bằng dữ liệu đã kiểm tra. Không lấy đầu branch bất kỳ sau nhiều phút rồi mặc định đó là C2 đã được phê duyệt.

## 6. Dùng app wait khi chỉ cần chờ trạng thái cơ bản

```powershell
argocd app wait $appName --app-namespace $appNamespace --sync --health --operation --timeout 300 --argocd-context $argoContext
if ($LASTEXITCODE -ne 0) {
  throw 'Argo CD wait did not satisfy the requested conditions'
}
```

`--sync`, `--health`, `--operation` thể hiện các loại điều kiện được chờ; `--timeout` giới hạn thời gian. `--operation` không phải một ID tương quan operation của pipeline. Tài liệu lệnh hiện không có cờ expected revision cho `app wait`. Xem [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Vì thế, khi quy trình cần xác nhận C2, lệnh trên cần kiểm tra JSON trước/sau hoặc một vòng chờ có predicate revision. Nếu app còn đang Healthy/Synced ở C1 và chưa nhìn thấy Git C2, wait trạng thái đơn thuần có thể kết thúc trước khi thay đổi mới được xử lý.

Không mặc định một exit code thành công có nghĩa là toàn bộ sản phẩm nhiều Application đã được deploy. Khi dùng selector hoặc danh sách app, xác minh tập tên được chờ, số lượng mong đợi và điều kiện của từng app.

## 7. Xây bộ kiểm tra snapshot JSON dùng chung

### 7.1. Lưu danh tính và cấu hình đã được kiểm tra

Các ví dụ sau dùng PowerShell 7 và Application **một nguồn Git**. Chúng không tự sửa app, retry deploy hoặc rollback. Trước khi dùng, kiểm tra spec/overrides/ignore rules của app phù hợp cấu hình đã được duyệt.

Lấy một snapshot mới và kiểm tra native exit code:

```powershell
$initialJson = & argocd app get $appName --app-namespace $appNamespace --refresh --timeout 15 --argocd-context $argoContext -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot read initial Application snapshot' }
$initial = $initialJson | ConvertFrom-Json
if ($null -eq $initial.spec.source -or
    @($initial.spec.sources | Where-Object { $null -ne $_ }).Count -gt 0) {
  throw 'This sample requires exactly one Git source'
}
if ($initial.metadata.name -cne $appName -or
    $initial.metadata.namespace -cne $appNamespace -or
    $initial.spec.project -cne $expectedProject -or
    $initial.spec.source.repoURL -cne $expectedRepo -or
    $initial.spec.source.path -cne $expectedPath -or
    $initial.spec.source.targetRevision -cne 'main' -or
    $initial.spec.destination.server -cne $expectedServer -or
    $initial.spec.destination.namespace -cne $expectedDestinationNamespace) {
  throw 'Application does not match the approved target'
}
$contract = @{
  UID = $initial.metadata.uid
  Name = $appName
  Namespace = $appNamespace
  Revision = $expectedRevision
  SpecJson = ($initial.spec | ConvertTo-Json -Depth 100 -Compress)
  SourceJson = ($initial.spec.source | ConvertTo-Json -Depth 100 -Compress)
  DestinationJson = ($initial.spec.destination | ConvertTo-Json -Depth 100 -Compress)
  RunId = ''
}
if ([string]::IsNullOrWhiteSpace($contract.UID) -or
    $contract.Revision -notmatch '^[0-9a-fA-F]{40,64}$') {
  throw 'Missing Application UID or full expected Git commit'
}
```

Kiểm tra độ dài/hex không chứng minh commit có trên remote hoặc được phê duyệt; các điều đó thuộc bước tạo expected input. Snapshot đầu chỉ ghi nhớ spec đã được đối chiếu, không tự biến một spec sai thành cấu hình đáng tin.

Lưu toàn bộ spec signature giúp dừng nếu project/source/destination/policy bị sửa trong lúc chờ. Cách so JSON này dành cho cùng API/schema của ví dụ; client production có thể dùng so sánh cấu trúc chuẩn hóa theo schema của phiên bản được hỗ trợ.

`--refresh` yêu cầu làm mới dữ liệu app; `--hard-refresh` còn làm mới target manifest cache. Không hard-refresh liên tục chỉ để polling. Xem [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### 7.2. Predicate chống nhận nhầm trạng thái cũ

```powershell
function Test-ArgoSnapshot {
  param($App, [hashtable]$Contract)

  if ($null -eq $App -or $null -eq $App.metadata -or $null -eq $App.spec) {
    throw 'INVALID_RESPONSE: expected an Application object'
  }
  if ($App.metadata.uid -cne $Contract.UID -or
      $App.metadata.name -cne $Contract.Name -or
      $App.metadata.namespace -cne $Contract.Namespace) {
    throw 'IDENTITY_CHANGED: application missing or recreated'
  }
  if ($null -ne $App.metadata.deletionTimestamp) {
    throw 'APPLICATION_DELETING'
  }
  $specJson = $App.spec | ConvertTo-Json -Depth 100 -Compress
  if ($specJson -cne $Contract.SpecJson) {
    throw 'TARGET_CHANGED: re-evaluate the approved configuration'
  }
  $badConditions = @($App.status.conditions | Where-Object {
    $null -ne $_ -and
    ($_.type -match 'Error$' -or $_.type -in @('RepeatedResourceWarning', 'SharedResourceWarning'))
  })
  if ($badConditions.Count -gt 0) {
    $types = ($badConditions | ForEach-Object type) -join ','
    throw "APPLICATION_CONDITION: $types"
  }

  $state = $App.status.operationState
  $phase = [string]$state.phase
  $running = $null -ne $App.operation -or $phase -in @('Running', 'Terminating')
  $operationConfirmed = [string]::IsNullOrEmpty($Contract.RunId)
  if (-not $operationConfirmed) {
    $markers = @($state.operation.info | Where-Object {
      $null -ne $_ -and $_.name -ceq 'ci-run' -and $_.value -ceq $Contract.RunId
    })
    if ($markers.Count -eq 1) {
      if ($phase -in @('Failed', 'Error')) { throw "OPERATION_FAILED: $phase" }
      if ($state.operation.sync.dryRun -eq $true -or
          @($state.operation.sync.resources | Where-Object { $null -ne $_ }).Count -gt 0 -or
          @($state.operation.sync.manifests | Where-Object { $null -ne $_ }).Count -gt 0) {
        throw 'UNEXPECTED_OPERATION_MODE'
      }
      $operationConfirmed = $phase -ceq 'Succeeded' -and
        -not [string]::IsNullOrWhiteSpace([string]$state.finishedAt) -and
        $state.syncResult.revision -ceq $Contract.Revision
    }
  }

  $sourceJson = $App.status.sync.comparedTo.source | ConvertTo-Json -Depth 100 -Compress
  $destinationJson = $App.status.sync.comparedTo.destination | ConvertTo-Json -Depth 100 -Compress
  $ready = $App.status.sync.revision -ceq $Contract.Revision -and
    $sourceJson -ceq $Contract.SourceJson -and
    $destinationJson -ceq $Contract.DestinationJson -and
    $App.status.sync.status -ceq 'Synced' -and
    $App.status.health.status -ceq 'Healthy' -and
    -not $running -and $operationConfirmed

  [pscustomobject]@{
    Ready = $ready
    Revision = [string]$App.status.sync.revision
    Sync = [string]$App.status.sync.status
    Health = [string]$App.status.health.status
    Operation = $phase
  }
}
```

Ở chế độ hội tụ `RunId` rỗng, last operation cũ Failed không tự làm thất bại nếu trạng thái hiện tại đã hội tụ theo giao kèo. Ở chế độ xác nhận operation, Failed/Error của đúng run ID là lỗi. Việc retry operation tự động chưa hoàn tất cần một chính sách riêng; mẫu này dừng bảo thủ ở lỗi được xác nhận.

Missing/Progressing/Suspended/Degraded không được xem là thành công trong predicate này. Mẫu chờ tới deadline nếu chưa hội tụ; các condition lỗi đã liệt kê làm dừng sớm. Điều chỉnh policy lỗi có tài liệu khi cần, thay vì nuốt mọi lỗi hoặc retry vô hạn.

## 8. Vòng chờ có deadline và bằng chứng cuối

### 8.1. Bộ điều khiển polling dùng chung cho CLI/API

Reader trong ví dụ trả một trong hai kiểu kết quả:

```text
Kind=Snapshot, App=<Application JSON đã parse>
Kind=Transient, Status=<HTTP status>, RetryAfterSeconds=<nếu có>
```

Bộ chờ không khởi tạo sync, không tự terminate operation và không sửa Git:

```powershell
function Wait-ArgoResult {
  param(
    [scriptblock]$ReadApplication,
    [hashtable]$Contract,
    [int]$TimeoutSeconds = 300
  )
  if ($TimeoutSeconds -le 0) { throw 'Invalid timeout' }
  $clock = [Diagnostics.Stopwatch]::StartNew()
  $consecutiveErrors = 0
  $goodSnapshots = 0
  $lastDecision = $null

  while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
    $remaining = $TimeoutSeconds - $clock.Elapsed.TotalSeconds
    $requestBudget = [Math]::Max(1, [Math]::Min(15, [int][Math]::Ceiling($remaining)))
    $reply = & $ReadApplication $requestBudget
    if ($clock.Elapsed.TotalSeconds -ge $TimeoutSeconds) { break }
    if ($null -eq $reply) { throw 'INVALID_READER_RESULT' }

    if ($reply.Kind -ceq 'Transient') {
      $consecutiveErrors++
      $goodSnapshots = 0
      if ($consecutiveErrors -ge 3) { throw 'API_UNAVAILABLE: retry budget exhausted' }
      $delay = [Math]::Pow(2, $consecutiveErrors) + (Get-Random -Minimum 0 -Maximum 3)
      if ($reply.RetryAfterSeconds -gt $delay) { $delay = $reply.RetryAfterSeconds }
    }
    elseif ($reply.Kind -ceq 'Snapshot') {
      $consecutiveErrors = 0
      $lastDecision = Test-ArgoSnapshot -App $reply.App -Contract $Contract
      Write-Host ("revision={0}; sync={1}; health={2}; operation={3}" -f
        $lastDecision.Revision, $lastDecision.Sync, $lastDecision.Health, $lastDecision.Operation)
      if ($lastDecision.Ready) { $goodSnapshots++ } else { $goodSnapshots = 0 }
      if ($goodSnapshots -ge 2) {
        return [pscustomobject]@{
          Result = 'ARGOCD_CONFIRMED'
          Application = $Contract.Name
          UID = $Contract.UID
          Revision = $Contract.Revision
          RunId = $Contract.RunId
          ObservedAt = [DateTimeOffset]::UtcNow.ToString('o')
        }
      }
      $delay = 5 + (Get-Random -Minimum 0 -Maximum 3)
    }
    else { throw 'INVALID_READER_KIND' }

    $remaining = $TimeoutSeconds - $clock.Elapsed.TotalSeconds
    if ($remaining -le 0) { break }
    $sleepMs = [int][Math]::Floor(1000 * [Math]::Min($delay, $remaining))
    if ($sleepMs -gt 0) { Start-Sleep -Milliseconds $sleepMs }
  }
  $summary = if ($null -ne $lastDecision) {
    $lastDecision | ConvertTo-Json -Compress
  } else { 'No valid Application snapshot observed' }
  throw "WAIT_TIMEOUT: $summary"
}
```

Hai snapshot đạt liên tiếp giúp tránh kết thúc chỉ từ một quan sát thoáng qua; chúng không phải một giao dịch khóa môi trường. Trạng thái có thể tiếp tục thay đổi sau lần đọc cuối. Hệ thống phát hành vẫn cần điều phối concurrency và ghi rõ thời điểm/điều kiện đã xác nhận.

Mỗi request có timeout, toàn vòng có deadline, retry tạm thời có giới hạn và khoảng nghỉ có jitter. Cấu hình thêm hard timeout của job CI để bao phủ cả tiến trình CLI/native bị treo hoặc độ trễ ngoài khả năng chặn của script.

### 8.2. Reader CLI

```powershell
$cliReader = {
  param([int]$RequestTimeout)
  $json = & argocd app get $appName --app-namespace $appNamespace --timeout $RequestTimeout --argocd-context $argoContext -o json
  $cliExit = $LASTEXITCODE
  if ($cliExit -ne 0) { throw "CLI_READ_FAILED: exit=$cliExit" }
  $snapshot = $json | ConvertFrom-Json
  [pscustomobject]@{ Kind = 'Snapshot'; App = $snapshot }
}

$result = Wait-ArgoResult -ReadApplication $cliReader -Contract $contract -TimeoutSeconds 300
$result | ConvertTo-Json -Compress
```

Reader này dừng khi CLI lỗi; nó không đoán mọi exit code đều là lỗi mạng có thể retry. Nếu cần retry transport của CLI, dùng cách phân loại có kiểm tra theo phiên bản/công cụ, không nuốt tất cả lỗi quyền/TLS.

Snapshot đầu đã yêu cầu refresh, các lượt sau đọc trạng thái. Nếu cần yêu cầu refresh định kỳ, đặt tần suất hợp lý theo controller và quy mô hệ thống. Không gửi hard-refresh ở mỗi vòng chỉ để tăng tốc một rollout đang chờ readiness.

Nếu dùng scriptblock trong một module/hàm khác, bảo đảm các biến kết nối được truyền hoặc capture đúng scope. Không dựa vào context đăng nhập cá nhân đang có trên runner dùng chung để xác định môi trường.

## 9. Dùng HTTP API thay CLI cho bước đọc

### 9.1. Endpoint và định danh

API GET Application có dạng:

```text
GET /api/v1/applications/{name}?project={project}&appNamespace={application-namespace}
Authorization: Bearer <token được cấp riêng>
```

`appNamespace` là namespace lưu Application, không phải destination namespace của workload. Tài liệu API nêu `project` query để phân biệt truy cập app thiếu hoặc app thuộc project khác; đọc đúng mã 403/404 theo ngữ cảnh thay vì coi cả hai là “đang deploy”. Xem [API Docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/).

Kiểm tra Swagger/OpenAPI của bản cài đặt khi xây client. Endpoint/query được khai báo trong [Application service API](https://github.com/argoproj/argo-cd/blob/master/server/application/application.proto). Nếu proxy có path prefix, base URL phải bao gồm prefix đúng.

### 9.2. Reader API có timeout và phân loại lỗi

Ví dụ PowerShell 7, token đã được CI inject qua secret environment mà không in ra log:

```powershell
$apiBaseUri = 'https://argocd.lab.example.test'
$apiToken = $env:ARGOCD_AUTH_TOKEN
if ([string]::IsNullOrWhiteSpace($apiToken)) { throw 'Missing API credential' }
$baseUri = [Uri]$apiBaseUri
if (-not $baseUri.IsAbsoluteUri -or $baseUri.Scheme -cne 'https' -or
    -not [string]::IsNullOrWhiteSpace($baseUri.UserInfo)) {
  throw 'Expected an HTTPS Argo CD base URL without embedded credentials'
}
$encodedName = [Uri]::EscapeDataString($appName)
$encodedProject = [Uri]::EscapeDataString($expectedProject)
$encodedNamespace = [Uri]::EscapeDataString($appNamespace)
$appUri = $apiBaseUri.TrimEnd('/') + '/api/v1/applications/' + $encodedName +
  '?project=' + $encodedProject + '&appNamespace=' + $encodedNamespace
$apiHeaders = @{ Authorization = 'Bearer ' + $apiToken; Accept = 'application/json' }
$apiReaderState = @{ FirstRead = $true }

$apiReader = {
  param([int]$RequestTimeout)
  $requestUri = $appUri
  if ($apiReaderState.FirstRead) { $requestUri += '&refresh=normal' }
  try {
    $snapshot = Invoke-RestMethod -Method Get -Uri $requestUri -Headers $apiHeaders -TimeoutSec $RequestTimeout -ErrorAction Stop
    $apiReaderState.FirstRead = $false
    [pscustomobject]@{ Kind = 'Snapshot'; App = $snapshot }
  }
  catch {
    $response = $_.Exception.Response
    if ($null -eq $response) { throw 'API_TRANSPORT_FAILED: inspect TLS/network with safe diagnostics' }
    $statusCode = [int]$response.StatusCode
    if ($statusCode -in @(429, 500, 502, 503, 504)) {
      $retryAfter = 0
      $header = $response.Headers.RetryAfter
      if ($null -ne $header -and $null -ne $header.Delta) {
        $retryAfter = [Math]::Max(0, $header.Delta.TotalSeconds)
      }
      elseif ($null -ne $header -and $null -ne $header.Date) {
        $retryAfter = [Math]::Max(0, ($header.Date - [DateTimeOffset]::UtcNow).TotalSeconds)
      }
      [pscustomobject]@{
        Kind = 'Transient'; Status = $statusCode; RetryAfterSeconds = $retryAfter
      }
    }
    else { throw "API_READ_FAILED: HTTP $statusCode" }
  }
}
```

Thay base URL thật và cấu hình trust CA của runtime. Ví dụ không bỏ kiểm tra certificate và không dùng redirect đăng nhập UI thay cho API. Response HTML/không đúng schema dù HTTP 200 sẽ bị predicate loại vì không phải Application.

Các lỗi không có HTTP response trong reader mẫu dừng để điều tra; client production có thể retry một số transport timeout đã phân loại với ngân sách rõ ràng. Đừng retry vô hạn TLS sai, token hết hạn hoặc quyền bị từ chối.

### 9.3. Dùng cùng contract và predicate

Nếu đã tạo `$contract` bằng CLI trong lab, có thể xác nhận tiếp bằng API mà không đổi điều kiện:

```powershell
$result = Wait-ArgoResult -ReadApplication $apiReader -Contract $contract -TimeoutSeconds 300
$result | ConvertTo-Json -Compress
```

Với job thuần API, thay bước đọc `$initial` bằng API rồi thực hiện cùng kiểm tra identity/source/destination và khởi tạo contract ở phần 7:

```powershell
$first = & $apiReader 15
if ($first.Kind -cne 'Snapshot') {
  throw 'Cannot initialize contract from a transient API response'
}
$initial = $first.App
```

Sau đó chạy các kiểm tra đầu vào/khởi tạo `$contract` và định nghĩa predicate/bộ chờ như trên; không cần gọi CLI hoặc Kubernetes để quan sát. Không khởi tạo UID mới mỗi vòng, vì như vậy app bị xóa/tạo lại có thể được nhận nhầm như app đang theo dõi ban đầu.

API reader chỉ đọc một app thay vì list toàn bộ Applications ở mỗi lượt. Với quy mô nhiều app, cân nhắc watch/stream hoặc hệ thống sự kiện, nhưng vẫn cần snapshot cuối, xử lý reconnect và điều kiện revision/identity tương đương.

## 10. Khi CI phải xác nhận chính operation của mình

### 10.1. Đặt run ID duy nhất cho yêu cầu sync

Đây là nhánh quy trình khác với auto-sync lab. Chỉ dùng khi job được phép sync, Application đang ở chế độ manual phù hợp và không có actor khác triển khai cạnh tranh trong cửa sổ đó. Tắt/đổi chính sách qua nguồn control được quản trị, rồi đọc lại spec/khởi tạo contract theo cấu hình mới trước khi bắt đầu.

Kiểm tra không có pending/running operation. Tạo run ID mới cho mỗi **lần yêu cầu thực tế**:

```powershell
$runId = [Guid]::NewGuid().ToString('N')
& argocd app sync $appName --app-namespace $appNamespace --revision $expectedRevision --info "ci-run=$runId" --async --argocd-context $argoContext
$syncExit = $LASTEXITCODE
if ($syncExit -ne 0) {
  throw 'SYNC_REQUEST_UNCERTAIN: inspect Application state before sending another request'
}
$contract.RunId = $runId
$result = Wait-ArgoResult -ReadApplication $cliReader -Contract $contract -TimeoutSeconds 300
$result | ConvertTo-Json -Compress
```

`--info` lưu metadata key/value của sync; không đặt token hoặc bí mật vào đó. Schema operation lưu danh sách info cùng phase/sync result. Đây là thông tin tương quan, không phải cơ chế xác thực hoặc khóa chống hai job chạy đồng thời. Xem [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Run ID cần được giữ khi job bị ngắt rồi tiếp tục quan sát cùng yêu cầu, thay vì tạo ID mới rồi chờ một operation chưa từng được gửi. Nếu operationState đã bị operation khác thay thế, phải dùng bằng chứng được lưu từ trước/audit/history phù hợp hoặc trả kết quả chưa xác nhận; không nhận Succeeded của operation mới như của mình.

### 10.2. Kiểm tra phase, revision và chế độ thực thi

Predicate ở phần 7 yêu cầu đúng `ci-run`, `Succeeded`, `finishedAt` và sync result revision. Nó loại dry-run, partial resource sync và local manifests không thuộc giao kèo mẫu.

Nếu người vận hành cho phép các chế độ khác, phải định nghĩa riêng bằng chứng của chúng. Một dry-run Succeeded không chứng minh tài nguyên đã được apply. Một selective sync thành công không chứng minh toàn bộ Application đã triển khai; còn hooks/history có thể khác với sync đầy đủ.

Nếu cần chứng minh hook/analysis cụ thể hoàn tất, kiểm tra các mục sync result/resource liên quan theo revision và contract. Đừng suy ra một chuỗi hooks tự động được thực thi chỉ từ việc desired state đã Synced mà không có operation mới.

### 10.3. Revision và quyền override cần được thiết kế

Truyền `--revision` chọn snapshot cho operation, không tự đổi Application đang theo branch `main`. Một commit khác vào main có thể làm app OutOfSync ngay sau khi operation C2 hoàn tất. Khi cần xác nhận chính xác C2, dùng pin/serialization hoặc quy trình đánh giá revision thay thế.

Argo CD có cấu hình `application.sync.requireOverridePrivilegeForRevisionSync` để yêu cầu quyền override cho sync có revision theo phiên bản/cấu hình được hỗ trợ. Không cấp override rộng chỉ để vượt lỗi permission của job. Xem [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

Một watcher chỉ cần get không nên được nâng quyền update project/cluster hoặc dùng `--core` với kubeconfig quản trị để né giới hạn API. Tách danh tính sync và observer khi hai trách nhiệm có phạm vi khác nhau.

## 11. Xử lý timeout và kết quả không chắc chắn

| Kết quả | Diễn giải | Hành động phù hợp |
| --- | --- | --- |
| API 401/403 | Credential/permission không đáp ứng | Dừng, sửa danh tính hoặc policy đúng nguồn |
| API 404 đúng app/project query | App không tìm thấy theo yêu cầu | Kiểm tra tên/namespace/project; chỉ retry tạo mới nếu quy trình cho phép |
| API 429/5xx tạm thời | Chưa có snapshot đáng tin trong lần đọc | Retry có giới hạn, backoff và tôn trọng Retry-After |
| HTTP/CLI timeout | Chưa xác nhận trong ngân sách | Thu thập trạng thái cuối và trả chưa xác nhận |
| Operation đúng run ID Failed/Error | Thao tác yêu cầu không đạt | Dừng hoặc theo chính sách retry được phê duyệt, không tự force |
| Application thay spec/UID | Đối tượng/ý định theo dõi đã đổi | Đánh giá lại, không tự chấp nhận mục tiêu mới |
| Revision đang quan sát khác C2 | Có thể chưa nhận C2 hoặc đã bị thay thế | Không báo thành công cho C2 từ trạng thái khác |
| Health Suspended | Có thể gate Rollouts/pause có chủ ý | Thực hiện quy trình gate riêng, không sửa health để đi qua |

Timeout của bước chờ không tự hủy operation phía server, không rollback và không nói chắc deploy thất bại. Controller có thể tiếp tục hoặc hoàn tất sau khi job CI đã hết thời gian. Mẫu chỉ dừng quan sát; nếu cần terminate/abort, đó là một quyết định có quyền và ảnh hưởng riêng.

Lệnh sync/API POST có thể đã được server chấp nhận trước khi kết nối mất. Trước khi gửi lại, đọc pending operation và operationState/run ID. Lặp POST mù có thể tạo thêm thao tác, xung đột hoặc thực thi lại hooks.

Một lần đọc cuối cũng có thể thất bại do API không truy cập được. Khi đó báo “không đủ bằng chứng” với thời gian/revision/app đang chờ, thay vì chuyển lỗi kết nối thành kết luận workload đã rollback hay đã deploy.

## 12. Nhiều nguồn, nhiều app và revision bị thay thế

### 12.1. Application nhiều nguồn

Mẫu code một nguồn không áp dụng bằng cách chỉ lấy phần tử đầu tiên của `status.sync.revisions`. Với nhiều nguồn, cần ánh xạ source identity/position hoặc name ổn định tới revision mong đợi.

Ví dụ hợp đồng:

```text
source chart: chart demo, version 2.4.1
source values: repository values, config SHA V7
destination: cluster và namespace staging đã duyệt
```

So sánh đủ nguồn, revision, path/ref/values và thứ tự có ý nghĩa. Với Helm source, revision là chart version; với Git source, thường là resolved commit. Không yêu cầu mọi revision đều khớp regex Git SHA.

Thêm hoặc đổi thứ tự source trong khi chờ là thay đổi hợp đồng, không phải điều kiện có thể âm thầm bỏ qua. Nếu dùng source hydration, cần xác định revision nào là đầu vào và revision nào thực sự được source triển khai sử dụng theo kiến trúc; không áp predicate Git đơn nguồn cho mọi chế độ.

### 12.2. App of Apps và ApplicationSet

Root Application Synced xác nhận manifest app con khớp nguồn root theo cách so sánh của nó; chưa đủ chứng minh mọi workload con Healthy ở revision cần chờ. Chốt danh sách app con mong đợi, kiểm tra từng identity/destination/revision và kết quả riêng.

Với ApplicationSet, tập app có thể đổi theo generator. Không list theo label rồi chờ một tập có thể rỗng mà vẫn gọi thành công. Định nghĩa số lượng/tập tên mong đợi hoặc snapshot inventory đã được duyệt, đồng thời xử lý trường hợp app được thêm/xóa trong lúc chờ.

### 12.3. C3 xuất hiện trước khi C2 được xác nhận

Có hai chính sách khác nhau:

- **Đúng snapshot:** chỉ chấp nhận C2. Nếu C3 thay thế trước khi có bằng chứng, kết quả C2 là chưa xác nhận hoặc superseded theo hệ thống điều phối.
- **Chấp nhận phiên bản kế tiếp:** cần chứng minh C3 đáp ứng chính sách, có quan hệ nội dung/lineage phù hợp và artifact/cấu hình đã được phê duyệt.

Không tự coi mọi SHA khác C2 là mới hơn hoặc chứa C2. Không so sánh chuỗi SHA để xác định thứ tự. Nếu chính sách yêu cầu C2, một app Healthy tại C3 không tự đáp ứng yêu cầu đó.

## 13. Bằng chứng runtime và báo kết quả CI

Sau khi gate Argo CD đạt, lab còn kiểm tra workload bằng quyền quan sát phù hợp:

```powershell
kubectl --context gitops-lab -n ci-confirm-staging rollout status deployment/ci-confirm-demo --timeout=180s
kubectl --context gitops-lab -n ci-confirm-staging get deployment ci-confirm-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n ci-confirm-staging get pods -l app=ci-confirm-demo
```

Image phải là D2, Pod active thuộc rollout mới và ready. Có thể kiểm tra HTTP qua Service/đường truy cập lab. Đây là việc của bước runtime/observer được cấp quyền thích hợp; không nhất thiết cấp kubeconfig cho job chỉ đọc Argo CD.

Một đầu ra CI hữu ích gồm:

```json
{
  "application": "ci-confirm-staging",
  "applicationNamespace": "argocd",
  "project": "ci-confirm",
  "expectedConfigRevision": "FULL_EXPECTED_COMMIT",
  "confirmedConfigRevision": "FULL_CONFIRMED_COMMIT",
  "sync": "Synced",
  "health": "Healthy",
  "operationRunId": "ONLY_IF_REQUIRED",
  "result": "ARGOCD_CONFIRMED",
  "runtimeVerification": "SEPARATE_RESULT"
}
```

Ghi app UID, destination và thời điểm nếu cần truy vết. Không đưa token, toàn bộ Application values hoặc manifest có dữ liệu nhạy cảm vào log để “có đủ bằng chứng”. Lưu selected condition/resource error đã rà soát và liên kết tới hệ thống quan sát phù hợp.

Health của Kubernetes/Argo CD là một phần của xác nhận. Kiểm thử nghiệp vụ, traffic thực tế, dữ liệu và consumer có thể cần bước riêng. Đặt tên kết quả sao cho người đọc biết chính xác điều đã được chứng minh.

## 14. Tình huống cần diễn tập

| Tình huống | Kết quả mong đợi của bộ chờ |
| --- | --- |
| C1 đang Healthy, C2 chưa được controller so sánh | Chưa thành công |
| C2 đã so sánh nhưng OutOfSync | Chưa thành công |
| Operation C2 Succeeded nhưng health còn Progressing | Chưa đạt gate sync+health |
| C2 render giống live, không có operation mới | Chế độ hội tụ có thể đạt; chế độ operation cần bằng chứng riêng |
| Last operation C1 Succeeded, đang chờ operation C2 có run ID mới | Không nhận kết quả C1 |
| Application bị xóa/tạo lại cùng tên | Dừng vì UID đổi |
| Spec source/destination bị thay trong lúc chờ | Dừng vì hợp đồng đổi |
| Token hết hạn hoặc project không đúng | Dừng lỗi auth/permission, không chờ như rollout |
| Rollout pause thủ công | Chỉ đạt gate riêng đã thiết kế, không đạt Healthy mặc định |
| API mất tạm thời rồi trở lại | Chỉ tiếp tục trong retry/deadline cho phép |
| Job hết timeout nhưng server còn operation | Báo chưa xác nhận, không tự terminate |

Không cần tạo sự cố trên production để diễn tập. Dùng namespace/app thử nghiệm và snapshot/API giả lập theo quy trình kiểm thử của hệ thống. Khi đưa client chờ vào dùng thật, kiểm tra schema/status với các phiên bản Argo CD được hỗ trợ thay vì chỉ thử trường hợp thành công.

## 15. Hoàn thành và dọn lab

Bạn hoàn thành bài khi giải thích được vì sao `app wait` đơn thuần chưa gắn với C2, phân biệt hội tụ với operation cụ thể và có kết quả chờ hữu hạn theo đúng identity/source/destination/revision. CLI và API phải dùng cùng tiêu chí, không để một đường kiểm tra lỏng hơn đường còn lại.

Với lab rollout, cần xác nhận D2 bằng cả trạng thái Argo CD và bằng chứng workload phù hợp, đồng thời biết rằng timeout không tự rollback. Khi dọn, kiểm tra nguồn sở hữu Application, ngăn việc tạo lại qua nguồn đó, đọc finalizer/cascade và chỉ dọn tài nguyên lab đã xác nhận ownership. Thu hồi observer/sync credential lab không còn dùng theo đúng hệ thống cấp credential, giữ nguyên credential/controller dùng chung.