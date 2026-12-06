# Waiting for Argo CD Results via CLI or API When Workflows Require Confirmation

A pipeline that has merged configuration needs to know when the environment has actually adopted the change. Waiting solely for an Application to be `Healthy` can read status from the previous version and report success prematurely. Waiting solely for an operation to be `Succeeded` can mistakenly confirm an earlier sync or an operation unrelated to the current release.

This lesson builds wait conditions bound to the Application, configuration source, and approved revision. We use the CLI for simple checks and JSON/API for stricter inspection, while keeping reconciliation outcomes separate from application runtime evidence.

## 1. What Does the Workflow Actually Need to Confirm?

Two goals are frequently conflated:

| Goal | Question to Answer | Primary Evidence |
|---|---|---|
| Confirm convergence | Does the app now match the approved source/revision and meet required health? | Right source/destination, right compared revision, Synced, health, and current operation status |
| Confirm specific operation | Did the sync command from this CI run finish successfully? | Operation correlated via run ID, right revision, phase, and completion result |

Convergence can occur without a new operation. For instance, if a commit updates docs outside the source path or leaves rendered manifests unchanged, the Application can compare against the new config commit and remain Synced while the last operation belongs to an older commit. If the contract only requires convergence, do not force a fresh sync just to produce a `Succeeded` operation record.

Conversely, if the contract requires proving an operation executed specific hooks or deployment steps, generic convergence is insufficient. You must correlate the operation to the run and inspect that specific operation's outcome.

## 2. Status Fields with Distinct Meanings

| JSON Field | Meaning to Understand |
|---|---|
| `metadata.name`, `metadata.namespace`, `metadata.uid` | Application identity; UID detects deletion and recreation under the same name |
| `spec.project`, `spec.source`, `spec.destination` | Managed App configuration |
| `status.sync.comparedTo` | Source/destination used in the recorded comparison |
| `status.sync.revision` | Compared revision for a single source |
| `status.sync.revisions` | Corresponding revisions for multiple sources |
| `status.sync.status` | Sync status such as Synced/OutOfSync/Unknown |
| `status.health.status` | Aggregated health per active resources/health checks |
| `operation` | Pending or active operation request if present |
| `status.operationState` | Recorded operation info, which may belong to a prior operation |
| `status.operationState.syncResult.revision` | Revision executed by that operation |
| `status.reconciledAt` | Timestamp of recorded reconciliation, not a release ID |

Fields and operation structures are defined in [Application API types](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go). When building real clients, check the schema/version of your running server, as development branch docs may include fields newer than your installation.

Avoid three false inferences:

- `Healthy` does not automatically mean health reflects the config commit CI is waiting on.
- `status.sync.revision=C2` does not automatically mean an operation synced C2; inspect both sync status and operation if your contract requires an operation.
- `operationState.phase=Succeeded` does not automatically mean it was the operation CI just triggered.

## 3. Success Criteria Should Follow an Explicit Contract

For a single-Git-source Application, a conservative convergence condition is:

```text
Exact Application and tracked UID
AND approved project/repository/path/destination
AND Application spec was not unexpectedly altered while waiting
AND comparison state reflects current source/destination
AND compared revision = expected config commit
AND sync = Synced
AND health = Healthy per application contract
AND no pending or running operation remains
AND no error conditions require handling
```

If a specific operation is required, add:

```text
Operation carries the exact run ID of the request
AND phase = Succeeded with completion timestamp
AND syncResult revision = expected config commit
AND operation is an allowed full sync, not an out-of-contract dry-run/local/partial sync
```

These are criteria for this lab, not a universal formula for every workload. Intentionally paused rollouts may require a `Suspended` gate followed by a promotion step. App of Apps requires checking child apps under their own criteria. Apps containing resources without suitable health checks need proper health definitions before using Healthy as a release gate.

Never rewrite this as "anything not Degraded counts as success." Unknown, Missing, Progressing, and Suspended must each be interpreted per your contract.

## 4. Preparing Permissions and Connectivity

Observer-only jobs typically need `applications,get` for the target app/project; they do not need an administrative cluster kubeconfig. Jobs triggering sync also need `sync` rights and matching revision-selection policies. Use a CI identity with clear scope, expiration, and revocation via platform mechanisms.

Example read-only role merged into a managed AppProject:

```yaml
roles:
  - name: ci-observer
    policies:
      - p, proj:ci-confirm:ci-observer, applications, get, ci-confirm/ci-confirm-staging, allow
```

This is a role snippet, not a complete AppProject overwriting existing sources/destinations. Account for global/default roles and group mappings when evaluating effective permissions. See [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

For headless CI, use project tokens, OIDC, or whatever mechanism your installation supports. Never place admin passwords into a job just to GET status. See [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication).

Connections must verify TLS using an appropriate CA. Never default to `--insecure`, skip certificate verification, or downgrade to plaintext for wait scripts. With proxies that do not support gRPC/HTTP2, inspect `--grpc-web` and root-path settings rather than blaming application health when the CLI cannot connect.

## 5. Lab: Creating an Observable Change

### 5.1. Scope and Prerequisites

The lab uses a small HTTP Deployment and Service in a test namespace. You need two published, tested images pullable by the cluster, called D1 and D2. They must share the same contract: listen on port 8080 and return success on `GET /`. Image repository, platform support, and pull credentials are prepared by the platform beforehand.

| Component | Illustrative Value |
| --- | --- |
| Config repository | `https://git.example.com/team/ci-confirm-config.git` |
| Argo CD / Application namespace | `argocd` |
| AppProject | `ci-confirm` |
| Application | `ci-confirm-staging` |
| Destination namespace | `ci-confirm-staging` |
| Lab admin Kubernetes context | `gitops-lab` |
| Argo CD CLI context | `lab-control` |

Substitute real URLs, contexts, and digests. Resource/namespace names must not belong to another app. This lesson does not build images, create clusters, or issue production credentials.

Source tree:

```text
ci-confirm-config/
├── apps/demo/staging/
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

### 5.2. Baseline Workload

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

Substitute the real D1 reference before committing/deploying. Adjust resource/probe settings and image pull config for your lab app from baseline. Never invent a fake digest matching only the character length.

### 5.3. Admin-Owned Control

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

Substitute your repository URL. The auto-sync snippet uses `enabled`, which requires a supporting version/CRD; verify your running installation. The app reads only the workload path, not `control`. Server `https://kubernetes.default.svc` targets the cluster hosting Argo CD for this lab.

Review, merge, and push the D1 config. The admin verifies ownership, creates the dedicated namespace, and seeds the project and app:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace ci-confirm-staging
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
```

If the namespace already exists, verify ownership before using it; never delete it just to re-run commands. If `control` is already owned by App of Apps or ApplicationSet, integrate into that source. Wait until D1 syncs and the workload is ready before testing the D2 bump.

### 5.4. Expected Commit Is the Post-Merge Config Commit

Open a PR changing only image D1 to D2, then review and merge per process. Record the **official config commit** containing the change, called C2. This can differ from the PR head SHA when using merge, squash, or rebase.

Do not use the build repository's source SHA or image digest as `expectedRevision` for the app's Git comparison. While the lab waits on C2, keep the config source stable to observe cleanly; systems with concurrency need explicit policies when a newer revision supersedes C2.

Shared variables for waiting:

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

Substitute verified SHA, URL, and context values. Do not grab an arbitrary branch head several minutes later and assume it is the approved C2.

## 6. Using `app wait` for Basic Status Waiting

```powershell
argocd app wait $appName --app-namespace $appNamespace --sync --health --operation --timeout 300 --argocd-context $argoContext
if ($LASTEXITCODE -ne 0) {
  throw 'Argo CD wait did not satisfy the requested conditions'
}
```

`--sync`, `--health`, and `--operation` specify condition types to wait for; `--timeout` bounds duration. `--operation` is not a pipeline operation correlation ID. Current CLI docs do not provide an expected-revision flag for `app wait`. See [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Therefore, when a workflow needs to confirm C2, that command must be paired with pre/post JSON checks or a wait loop with a revision predicate. If the app is still Healthy/Synced on C1 and has not yet seen Git C2, a plain status wait can return before the new change is processed.

Never assume a zero exit code means an entire multi-Application product deployed. When using selectors or app lists, verify the exact set of waited app names, expected count, and per-app criteria.

## 7. Building a Shared JSON Snapshot Checker

### 7.1. Recording Verified Identity and Configuration

The following examples use PowerShell 7 and a **single-Git-source** Application. They do not mutate the app, retry deploys, or roll back. Before running, verify that the app's spec, overrides, and ignore rules match approved configuration.

Fetch an initial snapshot and check the native exit code:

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

Checking hex length does not prove the commit exists on the remote or was approved; those checks belong to producing the expected input. The initial snapshot merely locks down a verified spec; it does not make a wrong spec trustworthy.

Saving the full spec signature halts execution if project, source, destination, or policy changes mid-wait. This JSON string comparison applies to matching API/schema versions in the example; production clients can use normalized structural comparison matching supported schemas.

`--refresh` requests an app data refresh; `--hard-refresh` also invalidates the target manifest cache. Avoid continuous hard-refreshes just for polling. See [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### 7.2. Predicate Preventing False Confirmation from Stale State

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

In convergence mode (empty `RunId`), an older Failed last operation does not fail the check if current state has converged per contract. In operation-confirmation mode, Failed/Error on the exact run ID fails immediately. Automatic retrying of unfinished operations requires a separate policy; this sample stops conservatively on confirmed failures.

Missing, Progressing, Suspended, and Degraded are not treated as success in this predicate. The loop waits until deadline if not yet converged, while listed error conditions fail fast. Adjust error handling with documented policy as needed rather than swallowing all errors or retrying forever.

## 8. Bounded Wait Loop and Final Evidence

### 8.1. Shared Polling Driver for CLI and API

Readers in the example return one of two result kinds:

```text
Kind=Snapshot, App=<parsed Application JSON>
Kind=Transient, Status=<HTTP status>, RetryAfterSeconds=<if present>
```

The waiter never triggers syncs, terminates operations, or modifies Git:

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

Requiring two consecutive passing snapshots avoids returning on a fleeting observation; it is not an environment-locking transaction. State can still change after the last read. Release systems still need concurrency coordination and timestamps/conditions on confirmed evidence.

Each request has a timeout, the overall loop has a deadline, transient retries are bounded, and sleep intervals include jitter. Also set a hard CI job timeout covering hung CLI/native processes or delays outside script control.

### 8.2. CLI Reader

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

This reader halts on CLI failures rather than guessing every exit code is a retryable network blip. If CLI transport retries are needed, classify errors strictly per tool/version rather than swallowing auth or TLS failures.

The initial snapshot requested a refresh; subsequent iterations read current state. If periodic refreshes are desired, pace them sensibly for controller capacity and system scale. Never send `--hard-refresh` every loop iteration just to speed up a rollout waiting on Pod readiness.

If wrapping the scriptblock in a module or function, capture or pass connection variables in the right scope. Do not rely on personal login contexts left on shared runners to target environments.

## 9. Using the HTTP API Instead of CLI for Reading

### 9.1. Endpoint and Identifiers

The Application GET API has the form:

```text
GET /api/v1/applications/{name}?project={project}&appNamespace={application-namespace}
Authorization: Bearer <scoped token>
```

`appNamespace` is the namespace holding the Application CR, not the workload destination namespace. API docs mention the `project` query parameter to distinguish missing apps from apps in other projects; interpret 403 and 404 accurately rather than treating both as "still deploying." See [API Docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/).

Check your installation's Swagger/OpenAPI spec when building clients. Endpoints and queries are declared in [Application service API](https://github.com/argoproj/argo-cd/blob/master/server/application/application.proto). If a proxy adds a path prefix, include that prefix in the base URL.

### 9.2. API Reader with Timeouts and Error Classification

PowerShell 7 example where CI injects the token via a secret environment variable without logging it:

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

Use your real base URL and runtime CA trust configuration. Do not skip certificate validation or follow UI login redirects in place of API auth. Even an HTTP 200 HTML/non-Application response will be rejected by the predicate because it is not an Application object.

Errors lacking an HTTP response stop for investigation in this sample; production clients may retry classified transport timeouts with an explicit budget. Never retry invalid TLS, expired tokens, or permission denials indefinitely.

### 9.3. Reusing the Same Contract and Predicate

If `$contract` was initialized via CLI in the lab, you can continue waiting via the API with the exact same criteria:

```powershell
$result = Wait-ArgoResult -ReadApplication $apiReader -Contract $contract -TimeoutSeconds 300
$result | ConvertTo-Json -Compress
```

For an API-only job, replace the `$initial` read with an API call and perform the same identity/source/destination checks and contract setup from section 7:

```powershell
$first = & $apiReader 15
if ($first.Kind -cne 'Snapshot') {
  throw 'Cannot initialize contract from a transient API response'
}
$initial = $first.App
```

Then run the input validation, build `$contract`, and invoke the predicate and waiter as above; no CLI or Kubernetes calls are needed to observe. Never re-read a fresh UID on every loop iteration, or a deleted-and-recreated app could be mistaken for the original tracked app.

The API reader fetches a single app rather than listing all Applications on every poll. At large app counts, consider watch/streaming or event systems, while preserving final snapshots, reconnect handling, and equivalent revision/identity checks.

## 10. When CI Must Confirm Its Own Operation

### 10.1. Assigning a Unique Run ID to the Sync Request

This is a separate workflow branch from the auto-sync lab. Use it only when the job is permitted to sync, the Application is in an appropriate manual mode, and no competing actors are deploying during that window. Change policy through managed control sources first, then re-read spec and initialize the contract before starting.

Ensure no pending/running operation exists. Generate a fresh run ID per **actual request attempt**:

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

`--info` stores key/value sync metadata; never put tokens or secrets there. Operation schemas record the info list alongside phase and sync results. This is correlation metadata, not an authentication check or concurrency lock between parallel jobs. See [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

The run ID must be preserved if a job is interrupted and resumes waiting on the same request, rather than minting a new ID and waiting on an operation never submitted. If `operationState` was overwritten by a later operation, rely on previously captured evidence, audits, or history—or return unconfirmed rather than claiming the newer operation's `Succeeded` as yours.

### 10.2. Checking Phase, Revision, and Execution Mode

The predicate in section 7 enforces exact `ci-run`, `Succeeded`, `finishedAt`, and sync result revision. It rejects dry-runs, partial resource syncs, and local manifests outside the sample contract.

If operators permit other modes, define separate evidence rules for them. A succeeded dry-run does not prove resources were applied. A succeeded selective sync does not prove the whole Application deployed; hooks and history can also behave differently from a full sync.

If you must prove specific hooks or analyses finished, inspect the corresponding sync result/resource entries for that revision and contract. Never infer that hooks automatically executed simply because desired state reached Synced without a new operation.

### 10.3. Revision Selection and Override Privileges Must Be Designed

Passing `--revision` selects a snapshot for that operation without changing the fact that the Application tracks `main`. Another commit to `main` can make the app OutOfSync immediately after the C2 operation completes. When exact C2 verification is needed, use pinning, serialization, or an evaluation rule for superseding revisions.

Argo CD supports `application.sync.requireOverridePrivilegeForRevisionSync` to require `override` privileges for revision-targeted syncs on supported versions/configurations. Never grant broad override rights merely to bypass job permission errors. See [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

A watcher needing only `get` should never be escalated to update projects/clusters or run `--core` with an admin kubeconfig to bypass API limits. Separate sync and observer identities whenever their scopes differ.

## 11. Handling Timeouts and Uncertain Outcomes

| Outcome | Interpretation | Appropriate Action |
|---|---|---|
| API 401/403 | Credentials or permissions insufficient | Halt; fix identity or policy in proper source |
| API 404 for exact app/project query | App not found as requested | Check name/namespace/project; retry creation only if workflow allows |
| Transient API 429/5xx | No reliable snapshot in this read | Bounded retries with backoff and respect `Retry-After` |
| HTTP/CLI timeout | Unconfirmed within time budget | Capture final observed state and report unconfirmed |
| Operation matching run ID Failed/Error | Requested operation failed | Halt or follow approved retry policy; never force blindly |
| Application changed spec/UID | Tracked object or intent changed | Re-evaluate; never silently accept a new target |
| Observed revision differs from C2 | C2 not yet picked up or already superseded | Never report C2 success from a different revision's state |
| Health Suspended | Possible Rollouts gate or intentional pause | Execute separate gate flow; never fake health to proceed |

A wait-step timeout does not cancel server-side operations, roll back changes, or prove deployment failed. The controller can keep running or finish after the CI job times out. This pattern only stops observing; terminating or aborting an operation requires a separate privileged decision with its own impact.

A sync command or API POST may have been accepted by the server right before the connection dropped. Before resubmitting, inspect pending operations and `operationState`/run IDs. Blindly repeating POSTs can queue duplicate operations, cause conflicts, or re-trigger hooks.

Even a final status read can fail if the API becomes unreachable. Report "insufficient evidence" along with timestamps, target revision, and app rather than turning a connectivity error into a claim that the workload rolled back or deployed.

## 12. Multiple Sources, Multiple Apps, and Superseded Revisions

### 12.1. Multi-Source Applications

Single-source code cannot simply grab the first item of `status.sync.revisions`. With multiple sources, map stable source identities, positions, or names to expected revisions.

Example contract:

```text
chart source: demo chart, version 2.4.1
values source: values repo, config SHA V7
destination: approved staging cluster and namespace
```

Compare all sources, revisions, paths/refs/values, and meaningful ordering. For Helm sources, revision is the chart version; for Git sources, it is typically the resolved commit. Do not enforce Git SHA regexes across every revision type.

Adding or reordering sources mid-wait breaks the contract and must not be silently ignored. When using source hydration, determine which revision is the input versus which revision the deployment source actually consumes per your architecture; never apply single-source Git predicates universally.

### 12.2. App of Apps and ApplicationSet

A root Application reaching Synced confirms child app manifests match the root source per its comparison rules; it does not prove all child workloads are Healthy at the expected revision. Lock down the expected child app list and check each identity, destination, revision, and result individually.

With ApplicationSets, the app set can change dynamically via generators. Do not list by label, wait on a potentially empty set, and declare success. Define expected counts/names or an approved inventory snapshot, and handle apps added or deleted while waiting.

### 12.3. C3 Arrives Before C2 Is Confirmed

There are two distinct policies:

- **Exact snapshot:** accept only C2. If C3 replaces it before evidence is gathered, C2's outcome is unconfirmed or superseded per orchestration rules.
- **Accept newer revision:** prove C3 satisfies policy, shares valid content/lineage, and its artifact/config is approved.

Never assume any SHA different from C2 is newer or contains C2. Never compare SHA strings to infer order. If policy demands C2, an app Healthy at C3 does not satisfy that demand.

## 13. Runtime Evidence and Reporting CI Results

Once the Argo CD gate passes, the lab also inspects the workload using an authorized observation identity:

```powershell
kubectl --context gitops-lab -n ci-confirm-staging rollout status deployment/ci-confirm-demo --timeout=180s
kubectl --context gitops-lab -n ci-confirm-staging get deployment ci-confirm-demo -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n ci-confirm-staging get pods -l app=ci-confirm-demo
```

The image must be D2, and active Pods must belong to the new rollout and be ready. You can verify HTTP responses via the Service/lab access path. This belongs to an appropriately authorized runtime/observer step; an Argo CD-read-only job does not inherently need a kubeconfig.

Useful structured CI output:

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

Include app UID, destination, and timestamps if needed for auditability. Never dump tokens, full Application values, or sensitive manifests into logs just for "complete evidence." Record reviewed condition/resource errors and link to appropriate observability tools.

Kubernetes/Argo CD health is only part of confirmation. Business-logic tests, live traffic, data integrity, and consumer checks may need separate steps. Name results clearly so readers know exactly what was proven.

## 14. Scenarios to Rehearse

| Scenario | Expected Waiter Behavior |
|---|---|
| C1 is Healthy; C2 not yet compared by controller | Not yet successful |
| C2 compared but OutOfSync | Not yet successful |
| C2 operation Succeeded yet health still Progressing | Does not pass sync+health gate |
| C2 renders identical to live, no new operation | Convergence mode can pass; operation mode needs its own evidence |
| Last operation C1 Succeeded while waiting for C2 op with new run ID | Rejects C1's result |
| Application deleted/recreated with same name | Halts because UID changed |
| Source/destination spec altered mid-wait | Halts because contract changed |
| Expired token or wrong project | Fails immediately on auth/permission rather than waiting like a rollout |
| Manual rollout pause | Satisfies only a dedicated custom gate, not default Healthy |
| Transient API outage followed by recovery | Continues only within retry/deadline budgets |
| Job times out while server operation continues | Reports unconfirmed; never auto-terminates |

Do not induce outages in production to rehearse these. Use test namespaces/apps and mocked snapshots/APIs per your testing workflow. Before deploying a wait client to production, test schemas and statuses across all supported Argo CD versions rather than testing only the happy path.

## 15. Lab Completion and Cleanup

You complete this lesson when you can explain why plain `app wait` does not bind to C2, distinguish convergence from a specific operation, and produce bounded wait results tied to exact identity/source/destination/revision. CLI and API paths must enforce identical criteria rather than letting one path be looser than the other.

For the rollout lab, confirm D2 using both Argo CD status and appropriate workload evidence while understanding that timeouts do not auto-rollback. During cleanup, check which source owns the Application, prevent recreation loops from that source, inspect finalizers/cascade settings, and remove only lab resources with confirmed ownership. Revoke unused lab observer/sync credentials in the proper issuing system while leaving shared credentials and controllers untouched.