# Installing a Compatible CLI and Verifying Component Health

Getting the `argocd` command running locally only proves the client binary executes. To conclude an Argo CD environment is ready for hands-on labs, you must also verify API connectivity, accounts, cluster components, and a clearly scoped source-read and sync flow.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. You will install the CLI matching your chosen version, distinguish Kubernetes contexts from Argo CD contexts, and validate the environment before learning Application, ApplicationSet, Helm/Kustomize, and drift handling.

## 1. Gathering Details Before Downloading the CLI

Record:

| Item | Lesson Example |
|---|---|
| Target/running server version | `v3.6.3` |
| OS and CPU architecture of CLI machine | Windows AMD64, Linux AMD64, macOS ARM64... |
| Argo CD installation namespace | `argocd` |
| Management cluster Kubernetes context | Verified lab context |
| API access method | Lab TLS endpoint or port-forward |
| Authentication method | Assigned account, SSO, or bootstrap admin for a fresh lab |
| Expected components | Per actual install: multi-tenant/Core, internal/external Redis, SSO... |

`v3.6.3` is a concrete tag used to make the examples reproducible. Substitute the version verified for your environment. To reduce discrepancies in a lab, you can pick the CLI matching the server tag; this is an operational choice for the lesson, not a claim that mismatched tags never work.

If using a vendor-packaged Argo CD distribution, read that distribution's CLI compatibility rules. Do not blindly apply one vendor's compatibility guarantee to all upstream releases.

## 2. Selecting the Right Binary and Release Source

Argo CD releases CLI binaries for multiple OS/architectures. Official installation guides show downloading a specific tag rather than only a moving reference. [Argo CD CLI Installation](https://argo-cd.readthedocs.io/en/stable/cli_installation/)

| CLI Host Machine | Release Asset to Look For |
|---|---|
| Windows x86-64 | `argocd-windows-amd64.exe` |
| Linux/WSL x86-64 | `argocd-linux-amd64` |
| Linux ARM64 | `argocd-linux-arm64` if provided by the chosen release |
| macOS Intel | `argocd-darwin-amd64` |
| macOS Apple Silicon | `argocd-darwin-arm64` |

The architecture here is that of the machine running the CLI, not the Kubernetes node architecture. When running inside WSL, choose the Linux binary for the WSL environment; do not assume you must use the Windows binary just because the physical machine runs Windows.

Download from the project's release/tag page or an organization-controlled distribution channel. Record the URL, tag, and asset to investigate if the observed version differs from expectations.

## 3. Installing the CLI on Windows with PowerShell

The example below uses a versioned folder under the user profile. It does not require writing to system directories.

### Step 1 — Download Binary and Checksums From the Same Release

```powershell
$argoVersion = 'v3.6.3'
$argoAsset = 'argocd-windows-amd64.exe'
$argoBinDir = Join-Path $env:LOCALAPPDATA "Programs\ArgoCD\$argoVersion"
New-Item -ItemType Directory -Path $argoBinDir -Force | Out-Null
$argoDownload = Join-Path $argoBinDir $argoAsset
$argoChecksumFile = Join-Path $argoBinDir 'cli_checksums.txt'
$argoReleaseBase = "https://github.com/argoproj/argo-cd/releases/download/$argoVersion"
Invoke-WebRequest -Uri "$argoReleaseBase/$argoAsset" -OutFile $argoDownload
Invoke-WebRequest -Uri "$argoReleaseBase/cli_checksums.txt" -OutFile $argoChecksumFile
```

### Step 2 — Verify Checksum Before Executing

```powershell
Get-FileHash -LiteralPath $argoDownload -Algorithm SHA256
Select-String -LiteralPath $argoChecksumFile -SimpleMatch $argoAsset
```

Compare the computed hash with the line for the exact asset. If they do not match, stop using the file and re-check the source/tag/download; do not treat download completion or a `.exe` extension as sufficient verification.

Release assets include checksums and CLI attestations. Checksums verify file contents; when build provenance verification is required, follow the project's provenance/SLSA guide for the exact tag. [Verification of Argo CD Artifacts](https://argo-cd.readthedocs.io/en/stable/operator-manual/signed-release-assets/)

### Step 3 — Create Command Name and Run Local Check

After verification passes:

```powershell
$argoExecutable = Join-Path $argoBinDir 'argocd.exe'
Copy-Item -LiteralPath $argoDownload -Destination $argoExecutable
& $argoExecutable version --client
$env:Path = "$argoBinDir;$env:Path"
Get-Command argocd -All
argocd version --client
```

Modifying `Path` above applies only to the current PowerShell session. To make it available in new terminals, add `$argoBinDir` to **User Path** in Windows Environment Variables, open a new terminal, and verify again.

`Get-Command argocd -All` detects multiple CLI copies on `PATH`. If you just downloaded a new version yet `argocd version --client` still prints an old one, check which path is resolved before re-downloading or blaming the server.

## 4. Installing the CLI on Linux/WSL or macOS

### Step 1 — Choose Tag and Asset

Bash example for Linux AMD64:

```bash
argo_version=v3.6.3
argo_asset=argocd-linux-amd64
curl --fail --location --output "$argo_asset" "https://github.com/argoproj/argo-cd/releases/download/$argo_version/$argo_asset"
curl --fail --location --output cli_checksums.txt "https://github.com/argoproj/argo-cd/releases/download/$argo_version/cli_checksums.txt"
sha256sum "$argo_asset"
```

Compare the hash against the matching asset line in `cli_checksums.txt`. On macOS, select the appropriate Darwin asset and run `shasum -a 256 "$argo_asset"` to compute the hash. If provenance verification is needed, use the release's CLI attestation.

### Step 2 — Install Verified Binary into PATH

Once required hash/provenance checks pass:

```bash
sudo install -m 755 "$argo_asset" /usr/local/bin/argocd
command -v argocd
argocd version --client
```

The `install` command updates `/usr/local/bin/argocd` if it already exists. In environments needing multiple versions side-by-side, place them in separate directories and set `PATH` explicitly as in the Windows example.

Package managers can be convenient, though the version they provide may differ from your chosen server. Regardless of installation method, always inspect `argocd version --client` and the actual binary path invoked.

## 5. Checking the Cluster Before Logging Into Argo CD

### 5.1. Confirm the Right Kubernetes Context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl version -o yaml
kubectl -n argocd get deployments,statefulsets
kubectl -n argocd get pods -o wide
kubectl -n argocd get services
```

Namespace and resource names may vary by Helm release or distribution. If resources are missing, verify context/namespace and installation bundle before concluding the install failed.

### 5.2. Check Expected CRDs

For installations including Application, ApplicationSet, and AppProject:

```bash
kubectl get crd applications.argoproj.io applicationsets.argoproj.io appprojects.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/applications.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/applicationsets.argoproj.io
kubectl wait --for=condition=Established --timeout=60s crd/appprojects.argoproj.io
```

CRDs are cluster-scoped resources. If your account cannot read them, have someone with appropriate permissions verify them; do not infer from a `Forbidden` error that the CRDs are missing.

### 5.3. Wait for Component Readiness

First verify Pods exist and check their actual labels. With standard labels:

```bash
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-server --timeout=180s
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-repo-server --timeout=180s
kubectl -n argocd wait --for=condition=Ready pod -l app.kubernetes.io/name=argocd-application-controller --timeout=180s
```

Repeat for remaining components matching your topology. If a selector matches no Pods, fix the selector/component name; "no matching resources" is not a passing check.

`kubectl wait` waits for the specified condition and returns based on timeout; it does not repair resources. A Pod in `Running` phase alone also does not guarantee containers are Ready or the full processing path works. [kubectl wait](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_wait/)

## 6. Logging In via Endpoint or Port-Forward

### 6.1. Accessing a Configured TLS Endpoint

With your environment's real hostname:

```bash
argocd login argocd.lab.example --username learner --name lab
```

Enter the password at the prompt. `argocd.lab.example` and `learner` are examples; replace them with your assigned endpoint/account. When using SSO:

```bash
argocd login argocd.lab.example --sso --name lab
```

The CLI must reach the API server; username/password login and SSO are distinct supported flows. [argocd login](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

### 6.2. Port-Forward for Labs Without an External Endpoint

In a terminal keeping the connection open:

```bash
kubectl -n argocd port-forward svc/argocd-server 8080:443
```

In another terminal, log in to `localhost:8080`. For a lab using a fresh install's self-signed certificate over a controlled loopback path:

```bash
argocd login localhost:8080 --username admin --name lab-local --insecure
```

`--insecure` skips certificate/hostname verification on the CLI connection. Use it only for the lab scenario above; for operational endpoints, configure trusted certificates and CAs to verify the server. It differs from `--plaintext`, which disables TLS entirely.

Port-forward provides a path from your machine to the API; it does not prove repo-server can reach Git or the controller can reach destination clusters. Stopping the port-forward terminal terminates this access path.

### 6.3. Bootstrap Admin for a Fresh Lab Install

If the installation still uses the initial admin password mechanism and you have permission to read its Secret:

```bash
argocd admin initial-password -n argocd
```

This prints sensitive information: run it in a private terminal and do not record the output in repos or reports. After logging in, change the password with `argocd account update-password`, then handle the initial admin Secret per your environment's bootstrap guide. With organization-provided accounts/SSO, follow your assigned login flow rather than looking for a bootstrap password. [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/)

## 7. Checking Identity, Context, and Client/Server Versions

```bash
argocd context
argocd account get-user-info
argocd version
argocd app list
```

`argocd context` lists/switches Argo CD CLI contexts; it is not the list of contexts in kubeconfig. [argocd context](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/)

`argocd account get-user-info` shows the active logged-in identity. An empty application list can be completely normal on a fresh system or reflect user permissions; do not automatically assume a controller error. [argocd account get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/)

Distinguish the two version outputs:

| Command | Evidence Provided |
|---|---|
| `argocd version --client` | Local binary executes and prints client version |
| `argocd version` | Retrieves client/server info via the active connection |

The client-only command does not contact the server. When auditing an environment, clearly note which lines belong to the client and which belong to the server. [argocd version](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/)

If server/CLI versions differ from expectations, check contexts, `PATH`, installed packages, and overrides. Do not apply `kubectl`'s version-skew rule to infer Argo CD CLI compatibility.

## 8. What Evidence Is Needed for Each Component?

| Component | Baseline Checks | Additional Functional Evidence |
|---|---|---|
| `argocd-server` | Pod/Service/endpoint, readiness, logs | CLI logs in and reads permitted data |
| `argocd-repo-server` | Pod Ready, no render/connect errors in logs | Application fetches source and renders desired manifests accurately |
| Application controller | Pod Ready, no persistent watch/cluster errors | Performs fresh reconciliation and executes a lab sync |
| Redis or external Redis HA | Topology/endpoint, readiness per deployment | Clients read/write cache without errors, app data returned reliably |
| ApplicationSet controller | If used by install/feature: Pod Ready, logs | A lab ApplicationSet processes and generates Applications correctly |
| Dex or SSO provider | If configured: endpoint and healthy logs | SSO flow completes with expected identity/permissions |
| Notifications controller | If used: Pod/config/logs | A test notification fires as permitted by config |

API server, repo-server, and application controller have distinct responsibilities: logging into the API does not validate manifest rendering or cluster reconciliation. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

A Core install lacks the full API/UI of multi-tenant installs. External Redis does not create a Redis Pod inside the Argo CD namespace. Therefore, your "required components" checklist must reflect your chosen topology, not a screenshot from another guide.

If repos/clusters are already registered and your account can read them:

```bash
argocd repo list
argocd cluster list
```

Empty lists are not failures if no sources/clusters have been configured yet. Displayed connection status must also be read in context of the observation time; `repo list --refresh hard` can force refreshing repository connectivity checks. [argocd repo list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_list/)

## 9. Minimal Functional Test: Reading Git and Syncing a ConfigMap

This test is for labs authorized to create resources. It verifies one specific execution path; it does not prove every application, plugin, or destination cluster works.

### 9.1. Prerequisites

- Destination namespace `argocd-lab` exists in the lab cluster.
- A lab repository readable by Argo CD exists, and the project permits the required source/destination/resources.
- Application name `cli-check` is unused.
- Your account can create/sync Applications; Argo CD has permission to create ConfigMaps in the destination namespace.

In the lab repository, create `apps/cli-check/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cli-check
data:
  MESSAGE: "CLI and reconciliation check"
```

Commit/push and record the commit SHA containing the file. Create an Application pointing to the exact source. In the command below, replace `REPO_URL` and `COMMIT_SHA` with real values; ensure the project name matches your environment:

```bash
argocd app create cli-check --repo REPO_URL --revision COMMIT_SHA --path apps/cli-check --dest-server https://kubernetes.default.svc --dest-namespace argocd-lab --project default
```

This creates the Application; do not reuse a name belonging to another application or pass overwrite flags just to force success. The CLI supports specifying repo, revision, path, and destination at creation. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

### 9.2. Observing Before and After Sync

```bash
argocd app get cli-check --refresh --show-operation
argocd app diff cli-check
argocd app sync cli-check
argocd app get cli-check --refresh --show-operation
kubectl -n argocd-lab get configmap cli-check -o yaml
```

In the last step, `kubectl` must point to the Application's destination cluster. Confirm the observed revision, matching desired/live states, and correct `MESSAGE` data.

From this test, you gain evidence that the CLI/API accepts operations, sources are read, manifests are diffed, and the controller applies resources into the lab cluster. A ConfigMap has no container rollout, so this test does not validate readiness, image pulls, Services, or application business logic.

Keep the fixture as a lab resource or clean it up per course policy. Before deleting Applications/resources, understand cascade/finalizer settings and stay strictly within fixture scope.

## 10. Investigating When a Step Fails

| Symptom | Check First | Avoid Doing |
|---|---|---|
| `argocd` command not found | `PATH`, filename, and new terminal | Reinstalling the server |
| Binary won't run / exec format error | OS, architecture, checksum | Changing cluster configuration |
| Client still prints old version | Which binary `PATH` resolves | Guessing you need a server upgrade |
| CLI connection timeout/refused | Endpoint, port-forward, Service, and network | Resetting password immediately |
| Untrusted certificate | Hostname, CA, and TLS chain | Adding `--insecure` to every endpoint |
| UI works but CLI fails via proxy | HTTP/2/gRPC and proxy configuration | Concluding the account is locked |
| Login succeeds but actions denied | Identity, Argo CD RBAC, and AppProject | Granting cluster-admin to everyone |
| Pod Pending/ImagePullBackOff/CrashLoopBackOff | Events, describe, images, resources, and logs | Repeatedly syncing applications |
| Application render error | Repo, revision, path, Helm/Kustomize, and repo-server | Restarting all components |
| Sync rejected by Kubernetes | Cluster permissions, schema, admission, quota | Calling CLI incompatible without evidence |

For proxies that do not support HTTP/2 as needed by the CLI, `--grpc-web` is a supported connection option. Add it only after confirming a protocol/proxy path issue; it does not bypass RBAC or fix templates. [CLI Options](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

When a Pod is not Ready, select the specific Pod from `kubectl get pods`, then inspect:

```bash
kubectl -n argocd describe pod POD_NAME
kubectl -n argocd logs POD_NAME --all-containers=true --tail=100
kubectl -n argocd get events --sort-by=.metadata.creationTimestamp
```

`POD_NAME` is a placeholder. If a container restarted, check previous container logs when needed. Before sharing logs, strip tokens, passwords, and Secret data.

## 11. Recording Results to Continue Hands-On Labs

A short record should contain:

| Item | Details to Record |
|---|---|
| Client | Tag, OS/architecture, binary path, and artifact verification result |
| Connection | Argo CD context name, endpoint, TLS/SSO method; never store tokens |
| Server | Observed version, namespace, and management Kubernetes context |
| Components | Expected list, Ready/restart state, and any remaining errors |
| Functionality | Fixture repo/revision, diff/sync results, and live ConfigMap |
| Limitations | Which clusters/integrations/features remain untested |

You complete this lesson when you can distinguish three levels: **client runs**, **API is reachable**, and **reconciliation/sync flow is verified**. Level-by-level evidence ensures subsequent Application and troubleshooting labs begin from a well-understood environment.
