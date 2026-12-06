# Rotating Credentials and Handling Disconnected Clusters

When Argo CD manages multiple clusters, connectivity to a target can break because a token expires, cloud trust changes, certificates rotate, the API endpoint changes, or the network is interrupted. Workloads on the target may still be serving while Argo CD can no longer observe or control them. Management incidents must be separated from runtime incidents so the right action is taken.

Credential rotation also does not end at writing a new value into a Secret. You must prove the new credential works with the right permissions, all required consumers use it, and the old credential is invalidated according to goal. If the procedure fails mid-way, state on the management cluster and target may have diverged.

This lesson presents a rotation runbook, disconnection triage, controlled recovery, and a lab using two short-lived tokens. Examples are hands-on guidance; always verify against your active Argo CD, Kubernetes, and cloud versions.

## 1. Three states that must not be conflated

| State | What needs to be known | Example |
|---|---|---|
| Management connectivity | Can Argo CD call the target API with the current credential? | Controller gets `Unauthorized` |
| Observed deployment state | Does Argo CD hold fresh data or cached data from earlier? | UI still displays `Healthy` from an earlier observation |
| Actual service state | Is the application serving and is data intact? | Pods remain running, HTTP still succeeds |

A disconnection notice is insufficient to decide traffic failover. Conversely, application HTTP still succeeding is insufficient to conclude credential rotation succeeded.

Failure model:

~~~mermaid
flowchart LR
    A["Credential / trust / network changes"] --> B["Argo CD cannot call target API"]
    B --> C["Observation and reconciliation are affected"]
    C --> D["Drift or Git changes remain unapplied"]
    W["Workloads running on target"] --> R["May still be serving"]
    B -. "does not imply immediate outage" .-> W
~~~

In GitOps, desired state can still change in Git while the target is offline. Once connectivity returns, evaluate desired state, pending operations, and drift before re-enabling broad automation.

## 2. Building a credential inventory per cluster

Before rotation, maintain a non-secret record:

~~~text
Cluster ID / registration:
API endpoint:
Argo CD namespace:
Secret or secret management source:
Authentication mode:
Target principal:
Namespace / resource scope:
Issuer or identity provider:
Expiration / refresh path:
Consumers / replicas using it:
Owner:
Emergency bootstrap path:
Revocation method:
Last verified timestamp:
~~~

Do not merely write "Kubernetes token". Distinguish:

| Type | Issuance / renewal | Termination to verify |
|---|---|---|
| Long-lived ServiceAccount token Secret | Issued via token Secret mechanism; may have no automatic expiry | Revoke Secret/SA or permissions per target mechanism |
| Short-lived TokenRequest | Issued with lifetime and audience; requires re-fetch path | Expiration or invalidation of bound object/SA where applicable |
| Cloud token via exec/federation | Runtime fetches token per Pod trust and identity | Trust, permissions, sessions, and tokens have separate lifetimes |
| Client certificate | PKI issues cert/key | Expiration, cert replacement, and API server revocation/trust mechanism |
| Server CA trust | Configures which API endpoints the client trusts | Remove old CA after appropriate transition |

Git repository credentials, Argo CD login tokens, and target Kubernetes API credentials are not interchangeable.

## 3. Rotation principles that do not lock out recovery

A general workflow:

~~~text
Inventory and prepare
    → issue B
    → verify B independently
    → switch consumers to B
    → verify fresh requests and permissions
    → invalidate A
    → verify A is no longer usable
    → finalize workload checks and records
~~~

Here `A` is the old credential and `B` is the new credential.

### 3.1. Overlap window when supported by the mechanism

During transition, A and B can both remain valid. An overlap window allows updating configurations without immediately cutting off every consumer. However, it must have a time limit and an explicit revocation step rather than leaving two credentials active indefinitely.

If a credential type does not support overlap as desired, design a maintenance window and separate recovery capability. Do not assume every IAM policy, client certificate, or token invalidates in the same way.

### 3.2. Keeping an independent bootstrap path

The path to issue B or restore connectivity should not depend solely on soon-to-expire A. For instance, an automation attempting to renew a token using only that token to call the API, without independent re-issuance authority, can halt completely if scheduled late.

The bootstrap identity should be protected and audited, yet remain usable if Argo CD's registration breaks. It does not need to be granted to runtime components.

### 3.3. Changing credentials must not alter scope unintentionally

When updating cluster registration, preserve and verify:

- Server endpoint and CA/server name.
- Name, project, and namespace scope.
- `clusterResources` and proxy if configured.
- Labels feeding the Cluster generator.
- Target principal and permission set.
- Secret configuration owner.

Do not delete and recreate a registration just to swap a token without an evaluated reason. Doing so can affect ApplicationSet selectors, inventory, and dependent workflows.

## 4. Choosing a rotation method by authentication mechanism

### 4.1. Short-lived token copied into `bearerToken`

TokenRequest has an expiration, yet once the token value is copied into `config.bearerToken`, Argo CD uses that stored value. That copy does not automatically change when kubelet rotates a projected token for another Pod.

Long-term operation requires a genuine refresh path, such as:

- An exec credential plugin fetching fresh tokens per appropriate identity.
- Runtime-supported federation.
- A secret controller or rotation pipeline with clear lifecycle and verification.

Requested duration via `--duration` may be adjusted by the server. Audience must match the API receiving the token. Monitor actual expiration and refresh failures, not only pipeline cron schedules. [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 4.2. Long-lived tokens and `argocd cluster rotate-auth`

The CLI provides:

~~~bash
argocd cluster rotate-auth https://api.target.example.com:6443
~~~

Use only after confirming the exact registration and that the credential type is supported. This is not a universal rotation command for every cloud token, JWT, client certificate, or CA.

In the referenced Argo CD `v3.6.0` server flow:

1. Checks permission to access/update the cluster registration.
2. Reads the current bearer token and extracts service account claims used by the helper.
3. Uses the current connection to create a new service account token Secret on the target.
4. Tests the new credential.
5. Updates the registration in Argo CD.
6. Updates related references and deletes the old token Secret.

This flow is tied to a service account token Secret/claim format recognized by the implementation. TokenRequest tokens with different claims or exec/cloud authentication must not be treated as equivalent just because all use token strings. [rotate-auth reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rotate-auth/), [v3.6.0 server handler](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/cluster/cluster.go), [clusterauth helper](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go).

Operational consequences:

- The old credential must still work to perform the required requests.
- The target principal must hold the Secret/ServiceAccount permissions the rotation flow needs.
- An SA granted only single-namespace app permissions may intentionally lack these bootstrap permissions.
- Do not open runtime wildcards solely so rotation commands work; a separate bootstrap workflow can be used instead.
- An error returned at the final step does not prove the registration still holds A.
- B written while A remains unrevoked is an intermediate state requiring follow-up, not "nothing changed".

After an error, inspect current state on both sides before retrying. Do not blindly restore A when token Secret A was already deleted or A was revoked. Do not bulk-delete every token Secret sharing a prefix.

### 4.3. Cloud identity and exec provider

With cloud authentication, rotation usually lives in dynamic credential issuance and trust:

~~~text
Argo CD Pod Kubernetes ServiceAccount
    → workload identity / federation
    → cloud role or service account
    → token used against target API
~~~

Verify:

- Trust matches exact namespace/SA/subject and audience.
- Permission to assume role or acquire access token.
- Access mapping/policy/RBAC on the target.
- Exec binary present in the image and runs non-interactively.
- Token files, environment variables, and read permissions exist on every required Pod.
- Token/session lifetime and how the client re-invokes the plugin.
- Connectivity to STS/metadata/identity endpoints.

Changing a trust policy can block issuing new sessions, yet existing sessions/tokens have their own lifetimes. Check platform behavior rather than promising every old credential copy stops working instantly.

One Pod working with a cached credential while a new Pod fails initialization indicates the refresh path is unproven. Rehearse Pod restarts/scaling in controlled scope and verify each involved consumer. [Cluster authentication in Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

### 4.4. Client certificate and server CA

Separate the two changes:

| Change | Which trust party changes |
|---|---|
| New client cert/key | API server authenticates the client using the new credential |
| New server cert/CA | Argo CD verifies the target API endpoint using the new trust |

If the platform supports CA transition with overlap, distribute the combined trust bundle first, swap the server certificate as planned, verify, and then drop the old CA. Exact steps depend on the PKI and managed cluster service.

Do not use `insecure: true` as a standard rotation step. It disables server verification instead of updating trust. Do not swap endpoint, CA, principal, and scope simultaneously unless necessary; changing too many variables at once makes troubleshooting difficult.

For client certificates, record expiration and the platform-confirmed revocation mechanism. Removing a RoleBinding may strip operational permissions, yet does not mean the certificate can no longer authenticate. [Kubernetes certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/).

## 5. Preparing before a rotation

Minimum checklist:

| Task | Evidence |
|---|---|
| Identify target | Endpoint, registration, and namespace verified |
| Pick canary | One low-impact target and one suitable Application |
| Identify governing config | Who manages live Secret; which source to update |
| Prepare rollback/recovery | How long A remains valid; if A is lost, which bootstrap to use |
| Hold revision steady | Current desired Git revision and operations recorded |
| Verify credential B | Authentication and positive/negative permissions right |
| Observe | Logs, metrics, audit, and verification window |
| Revoke | Which old credential, where, after which gate |
| Close out | Connectivity, reconciliation, workload, and cleanup criteria |

If the Secret is managed by External Secrets, GitOps, or another controller, update upstream appropriately. Live patches can be overwritten on the next cycle. A test succeeding once and reverting to the old token 10 minutes later usually points to configuration ownership or a refresh mechanism.

Avoid writing tokens into Git, command lines saved in history, trace logs, public diffs, or tickets. Base64 in Kubernetes Secrets is not security encryption.

## 6. Runbook when a cluster disconnects

### Step 1 — Confirm scope and impact

Record:

~~~text
Time detected:
Cluster / endpoint:
Argo CD component reporting errors:
Last successful observation:
Recently changed credential or network:
Affected Applications/operations:
Actual runtime and traffic:
Current desired Git revision:
~~~

Illustrative Bash commands:

~~~bash
argocd cluster list
argocd cluster get https://api.target.example.com:6443

kubectl --context=argocd-management -n argocd \
  get application affected-app -o json |
  jq '{
    source: .spec.source,
    sources: .spec.sources,
    destination: .spec.destination,
    sync: .status.sync,
    health: .status.health,
    conditions: .status.conditions,
    operation: .operation,
    operationState: .status.operationState
  }'
~~~

Use the exact server URL to avoid confusing registrations with similar names. Argo CD API output is designed to redact credentials per implementation; still inspect before pasting into tickets and never dump `Secret.data.config` directly.

Do not treat `cluster get` as a resource write test or a forced cache refresh request. Check timestamps and evidence from fresh requests/reconciliations. Verify flags for your release rather than blindly adding `--refresh` to every subcommand. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/).

### Step 2 — Classify the failure before fixing

| Error | Troubleshooting branch |
|---|---|
| DNS fails to resolve | DNS from Argo CD runtime, changed endpoint, search/proxy |
| TCP timeout/refused | Route, firewall, private endpoint, API server, proxy |
| TLS unknown authority | CA chain, server CA rotation, right endpoint |
| TLS hostname mismatch | SAN/server name, wrong endpoint |
| TLS/client cert expired | Certificate type, expiration, and clock |
| Unauthorized | Expired token, issuer/audience, deleted SA/anchor, plugin or mapping |
| Forbidden | Principal recognized but lacks permission; check message and authorizer |
| API 429 or load timeout | Rate limits, burst, concurrent reconciles, API health |
| Only UI logs fail | Component/identity or `pods/log` permission |
| Only new Pods fail | Cached credential masking refresh failure, mounts, or different image |
| Only specific kinds fail | Target RBAC, discovery/cache, or API version |

An HTTP error can come from a proxy/gateway rather than the target Kubernetes API. Inspect hostname, request path, certificate, and relevant logs to confirm.

Do not grant `cluster-admin` for a TLS error. Do not swap a CA to fix a RoleBinding. Do not revoke additional credentials when the real fault is a broken route.

### Step 3 — Collect logs from the right consumer

~~~bash
kubectl --context=argocd-management -n argocd \
  logs statefulset/argocd-application-controller \
  --since=20m --all-containers=true

kubectl --context=argocd-management -n argocd \
  logs deployment/argocd-server \
  --since=20m --all-containers=true
~~~

The workload names and kinds above are common examples and must match your installation. With multiple replicas/shards, fetch logs of the Pod handling the target and relevant consumers via centralized logging. Do not inspect one replica and conclude the entire system picked up the new credential.

From the right runtime environment, test DNS/TCP/TLS using diagnostic tools approved by your organization. A personal workstation with VPN access does not prove an Argo CD Pod has a matching route.

Do not print Authorization headers or enable traces that expose credentials. If using a debug Pod/ephemeral container, ensure appropriate permissions and scope; do not assume every Argo CD image includes `curl`, `openssl`, or a shell.

### Step 4 — Keep automation in a known state

During investigation:

- Avoid continuing promotions to other clusters when the root cause may affect multiple targets.
- Record desired revisions and consider holding/pinning per plan.
- Inspect retries, running operations, hooks, and pending changes.
- If pausing is needed, use a rehearsed mechanism with the right scope.

On supported releases, Cluster Secrets support skipping reconciliation:

~~~bash
kubectl --context=argocd-management -n argocd \
  annotate secret target-registration \
  argocd.argoproj.io/skip-reconcile=true --overwrite
~~~

Use only after verifying version and actual semantics. Documentation notes the cluster stays registered while Applications targeting it are skipped from reconciliation. This is not a way to stop workloads or undo already-sent requests, nor does it replace inspecting in-flight operations. When finished, remove the annotation as planned. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

If modifying sync policies to hold rollouts, edit the governing source of the Application/ApplicationSet. Patching child Applications can be overwritten by the parent. Turning off autosync does not roll back applied changes or cancel active operations.

`argocd app terminate-op <APP>` requests terminating an operation, yet must not be treated as a rollback transaction; Jobs or external side effects already started have their own lifecycles. [terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

### Step 5 — Fix the right layer

Recovery directions:

- Token expired: issue a new credential via the bootstrap path or fix refresh.
- Bound object/SA deleted: assess root cause, issue a new token for a valid object; recreating with the same name does not restore the old UID.
- Cloud trust wrong: restore right trust/permissions; test fresh sessions.
- Target permissions altered: restore needed narrow rules, do not open wildcards.
- CA changed: update trust per plan.
- Endpoint changed: update registration and endpoint-dependent policies; verify right target.
- Network interrupted: fix routes/firewalls/proxies; do not rotate credentials without evidence they are wrong.

If the target is truly unreachable, re-registering via CLI will not create a route. If the credential expired, rotation commands relying on that credential may not work. An independent bootstrap path is needed then.

### Step 6 — Verify new connectivity and permissions

Require at least three pieces of evidence:

1. New requests authenticate as the right principal.
2. Required read/list/watch and application operations succeed.
3. Out-of-scope permissions remain denied.

A successful read on `/version` does not prove permission to patch a Deployment or delete a ConfigMap. A cached connection status also does not prove new clients are using B.

Verify `application-controller` flows and required server features. With exec providers, test post-expiry refresh and fresh Pod startup in canary rather than only testing a cached token.

### Step 7 — Assess backlog before resuming reconciliation

While disconnected:

- Git may have advanced from SHA1 to SHA5.
- Live resources may have been emergency-edited by operators.
- Prior operations may be partially applied or pending.
- Hooks/migrations may have caused side effects outside Kubernetes.
- An Application may be deleting and waiting on finalizers.

Upon return, do not assume Argo CD will "replay every missed commit one by one". Desired revision, specific operations, and sync mechanisms govern behavior. Review the diff of the revision to be applied and check actual operations.

Resume by canary or small batch, monitor quotas/API load, and then expand. If reconcile skipping was set, remove the annotation at the prepared time:

~~~bash
kubectl --context=argocd-management -n argocd \
  annotate secret target-registration \
  argocd.argoproj.io/skip-reconcile-
~~~

Remove only once rollout goals are confirmed; removal can let automation resume immediately.

## 7. Lab: transitioning from token A to B and revoking A separately

This lab uses time-bound TokenRequests with Secrets as bound objects. It does not use `cluster rotate-auth` and does not demonstrate legacy token Secrets. The goal is rehearsing the order: "issue new → switch consumer → revoke old → verify".

### 7.1. Preparing an isolated environment

Requirements:

- Lab Argo CD and a target lab cluster.
- Kubernetes/`kubectl` supporting tokens bound to Secrets.
- A dedicated `rotation-target-lab` registration solely for the lab.
- Target SA `argocd-rotation-lab` in namespace `argocd-access-lab`.
- Pre-existing application namespace `rotation-demo`.
- SA granted get/list/watch/create/update/patch/delete on ConfigMaps in `rotation-demo` plus needed discovery/self-review; no RBAC write, Namespace creation, or unnecessary Secret read permissions.
- Lab controller configured to observe appropriately under restricted permissions, such as `resource.respectRBAC` per version.
- A lab AppProject allowing only the right repo, endpoint, namespace, and ConfigMap kind.
- A manually synced Application `credential-rotation-lab`, not overwritten by an ApplicationSet or other tool.
- Bootstrap context permitted to create anchor Secrets and TokenRequests; runtime SA does not need those permissions.

A Role and RoleBinding for the application resource look like:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-rotation-lab
  namespace: rotation-demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-rotation-lab
  namespace: rotation-demo
subjects:
  - kind: ServiceAccount
    name: argocd-rotation-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-rotation-lab
~~~

Bootstrap creates namespaces/SA and required discovery permissions beforehand. This Role does not create the SA and is not the full environment bootstrap permission set.

The lab repo has a valid manifest folder containing:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rotation-proof
data:
  desired: "git-version-one"
~~~

The Application points to the selected commit, target `rotation-target-lab`, and namespace `rotation-demo`. Record the SHA; do not alter desired revision while testing credentials so two variables are not mixed.

### 7.2. Two distinct anchors on the target

Use Bash in a private terminal without shell tracing enabled:

~~~bash
management_context=argocd-lab
target_context=target-lab
cluster_secret=rotation-target-lab

umask 077
lab_dir="$(mktemp -d)"
~~~

Bootstrap creates two Opaque Secrets as binding anchors:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  create secret generic rotation-anchor-a \
  --from-literal=purpose=credential-rotation-lab

kubectl --context="$target_context" -n argocd-access-lab \
  create secret generic rotation-anchor-b \
  --from-literal=purpose=credential-rotation-lab
~~~

These two Secrets are not `kubernetes.io/service-account-token` token Secrets and do not need to store JWTs. TokenRequest references the name/UID of its anchor. Deleting anchor A invalidates tokens bound to A per target verification mechanics, while B keeps its own anchor.

Do not use anchors shared with other consumers. If the names already exist from a previous run, inspect and clean up per lab inventory rather than overwriting.

Issue two tokens:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  create token argocd-rotation-lab \
  --bound-object-kind Secret \
  --bound-object-name rotation-anchor-a \
  --duration=1h > "$lab_dir/token-a"

kubectl --context="$target_context" -n argocd-access-lab \
  create token argocd-rotation-lab \
  --bound-object-kind Secret \
  --bound-object-name rotation-anchor-b \
  --duration=1h > "$lab_dir/token-b"
~~~

Stop if a command fails or a file is empty. Never print tokens. Server-issued lifetimes may differ from requested durations. Both tokens still use the same SA and permissions; what differs is the credential and bound object.

Kubernetes documents that tokens bound to a Secret can be revoked by deleting that Secret. If the object is pending deletion, verification timing rules apply; once the object is gone or its UID mismatches, the token will not authenticate. Recreating a Secret with the same name yields a new UID and does not revive the old token. [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/), [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

### 7.3. Preparing A/B configs and independent probes

Extract only endpoint and CA from the target context:

~~~bash
kubectl --context="$target_context" config view \
  --minify --flatten --raw -o json |
  jq '{
    server: .clusters[0].cluster.server,
    caData: .clusters[0].cluster["certificate-authority-data"]
  }' > "$lab_dir/target-metadata.json"
~~~

Verify CA is non-empty and the endpoint is reachable from Argo CD Pods. Do not store the full admin kubeconfig in lab artifacts.

Build kubeconfigs using only the selected token:

~~~bash
make_lab_kubeconfig() {
  local task_token_file="$1"
  local task_output_file="$2"

  jq -n \
    --slurpfile metadata "$lab_dir/target-metadata.json" \
    --rawfile token "$task_token_file" '
    {
      apiVersion: "v1",
      kind: "Config",
      clusters: [{
        name: "target",
        cluster: {
          server: $metadata[0].server,
          "certificate-authority-data": $metadata[0].caData
        }
      }],
      users: [{
        name: "lab",
        user: {token: ($token | rtrimstr("\n") | rtrimstr("\r"))}
      }],
      contexts: [{
        name: "target",
        context: {
          cluster: "target",
          user: "lab",
          namespace: "rotation-demo"
        }
      }],
      "current-context": "target"
    }' > "$task_output_file"
}

make_lab_kubeconfig "$lab_dir/token-a" "$lab_dir/kubeconfig-a"
make_lab_kubeconfig "$lab_dir/token-b" "$lab_dir/kubeconfig-b"
~~~

Verify both A and B with fresh requests:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmaps

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmaps

kubectl --kubeconfig="$lab_dir/kubeconfig-b" auth can-i \
  patch configmaps -n rotation-demo

kubectl --kubeconfig="$lab_dir/kubeconfig-b" auth can-i \
  create clusterrolebindings.rbac.authorization.k8s.io
~~~

Expect both tokens to read ConfigMaps, B to permit patching ConfigMaps, and B to deny creating ClusterRoleBindings. Distinguish `no` from network/credential errors in the negative check.

Build configs containing only bearer token and TLS:

~~~bash
make_lab_cluster_config() {
  local task_token_file="$1"
  local task_output_file="$2"

  jq -n \
    --slurpfile metadata "$lab_dir/target-metadata.json" \
    --rawfile token "$task_token_file" '
    {
      bearerToken: ($token | rtrimstr("\n") | rtrimstr("\r")),
      tlsClientConfig: {
        insecure: false,
        caData: $metadata[0].caData
      }
    }' > "$task_output_file"
}

make_lab_cluster_config "$lab_dir/token-a" "$lab_dir/config-a.json"
make_lab_cluster_config "$lab_dir/token-b" "$lab_dir/config-b.json"
~~~

In this lab, do not mix exec provider, AWS config, or client certs into the same config; if another auth path stays active, testing a broken token may not test what you intend.

### 7.4. Registering or confirming state A

If the dedicated lab registration does not exist yet, create it with config A:

~~~bash
target_server="$(jq -r '.server' "$lab_dir/target-metadata.json")"

kubectl --context="$management_context" -n argocd \
  create secret generic "$cluster_secret" \
  --from-literal=name=rotation-target-lab \
  --from-literal=server="$target_server" \
  --from-literal=namespaces=rotation-demo \
  --from-literal=clusterResources=false \
  --from-file=config="$lab_dir/config-a.json" \
  --dry-run=client -o json |
  jq '.metadata.labels = {"argocd.argoproj.io/secret-type":"cluster"}' |
  kubectl --context="$management_context" -n argocd \
    apply --server-side --field-manager=rotation-lab -f -
~~~

If the registration already exists, confirm its owner and contents match lab scope; do not run this command to overwrite an unknown registration. Verify every pipeline step succeeds.

Create the prepared lab Application/AppProject and sync the ConfigMap:

~~~bash
argocd app diff credential-rotation-lab
argocd app sync credential-rotation-lab
argocd app wait credential-rotation-lab --sync --timeout 120

kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmap rotation-proof
~~~

Record Application UID, ConfigMap UID, desired SHA, and timestamp. There is no reason to recreate the Application or workload merely because you are rotating a token.

### 7.5. Updating only `config` with a Secret version check

The helper below replaces `data.config` and checks `resourceVersion` to avoid overwriting concurrent edits:

~~~bash
patch_lab_cluster_config() {
  local task_config_file="$1"
  local task_rv

  task_rv="$(kubectl --context="$management_context" -n argocd \
    get secret "$cluster_secret" -o jsonpath='{.metadata.resourceVersion}')"

  jq -n \
    --arg rv "$task_rv" \
    --slurpfile config "$task_config_file" '
    [
      {
        op: "test",
        path: "/metadata/resourceVersion",
        value: $rv
      },
      {
        op: "replace",
        path: "/data/config",
        value: ($config[0] | tojson | @base64)
      }
    ]' > "$lab_dir/config-patch.json"

  kubectl --context="$management_context" -n argocd \
    patch secret "$cluster_secret" \
    --type=json --patch-file="$lab_dir/config-patch.json"
}
~~~

The patch file also holds the base64-encoded credential; keep it private like the token files.

Switch to B:

~~~bash
patch_lab_cluster_config "$lab_dir/config-b.json"
~~~

If the `resourceVersion` test fails, stop and re-read state/owner rather than dropping the test or force-overwriting. In the lab, no other controller manages `config`; in production, update the upstream secret manager instead of live-patching if that is the governing source.

Verify:

~~~bash
argocd cluster list
argocd app get credential-rotation-lab --refresh

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

Wait for fresh reconciliation/request evidence, inspect logs after patching, and confirm the registration preserved its endpoint/scope. A single status read does not prove all consumers already switched to B.

### 7.6. Revoking A after B is confirmed

Delete **anchor A on the target**, not the Argo CD registration, SA, or anchor B:

~~~bash
kubectl --context="$target_context" -n argocd-access-lab \
  delete secret rotation-anchor-a
~~~

Wait for deletion to finish and test with fresh requests:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-a" \
  -n rotation-demo get configmap rotation-proof

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

Expect A to fail authentication while B continues succeeding. Record the exact error and timestamp. If A still works, investigate token type, anchor UID, deletion state, cache, and version semantics; do not conclude revocation succeeded merely because the delete command was accepted.

Refresh/reconcile the Application again and inspect fresh logs to prove Argo CD continues operating after A expires. This is stronger evidence than patching a Secret and reading a stale status.

## 8. Lab: simulating a bad credential and recovering registration

Run this only on the lab registration just created. B is active and `config-b.json` is available for recovery; A was revoked so do not use A as rollback.

### 8.1. Injecting a fault into an auth field

Create a broken config from B while preserving TLS:

~~~bash
jq '.bearerToken = "invalid-token-for-isolated-lab"' \
  "$lab_dir/config-b.json" > "$lab_dir/config-invalid.json"

patch_lab_cluster_config "$lab_dir/config-invalid.json"
~~~

Request a refresh and observe across an appropriate reconciliation interval:

~~~bash
argocd app get credential-rotation-lab --refresh
argocd cluster list
~~~

Expect requests using the bad credential to be rejected by the target and the controller to log corresponding auth/connection errors. Status may lag; inspect logs and fresh request timestamps.

At the same time, check the target via the independent path B:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

The ConfigMap remains with its original UID, proving an Argo CD credential error does not delete that resource. Because the lab uses only a ConfigMap, it does not measure service availability; for real workloads, check HTTP, readiness, and data through independent operational channels.

Do not spam repeated syncs to "force" a bad credential to work. Do not disable TLS, change the server, or recreate the cluster registration.

### 8.2. Recovering with valid B

~~~bash
patch_lab_cluster_config "$lab_dir/config-b.json"

argocd app get credential-rotation-lab --refresh
argocd cluster list
~~~

Inspect post-recovery logs, resource permissions, and a controlled lab operation. For example, change `desired` in Git to `git-version-two`, select the new commit, review diff, and sync:

~~~bash
argocd app diff credential-rotation-lab
argocd app sync credential-rotation-lab
argocd app wait credential-rotation-lab --sync --timeout 120

kubectl --kubeconfig="$lab_dir/kubeconfig-b" \
  -n rotation-demo get configmap rotation-proof
~~~

If the Application pins a SHA, update the pin to the new commit through the manifest's managing source before syncing. Do not confuse "Git has a new commit" with "Application picked up the new revision".

Expect the ConfigMap to hold the new value without recreating the Application. Check UIDs and desired/runtime revisions. Then confirm negative permissions remain denied and no broad permissions were added during investigation.

### 8.3. Results table to record

| Phase | A | B | Argo CD config | Evidence |
|---|---|---|---|---|
| Initial | Valid | Valid | A | Initial sync and UID |
| After switch | Valid | Valid | B | Fresh requests/reconciliation |
| After revoking A | Invalid | Valid | B | A rejected, B succeeds |
| Fault injection | Invalid | Valid | Bad token | Fresh Argo CD errors, resource intact |
| Recovery | Invalid | Valid | B | Small change synced successfully |
| Closeout | Terminated | Terminated per cleanup | Registration kept/removed intentionally | No unintended lab credentials remain |

### 8.4. Lab cleanup

Clean up resources/Applications while B and target permissions remain active. Wait for operations/finalizers to complete before removing credentials.

Then remove the dedicated registration once no consumers remain, delete anchor B to terminate token B, remove dedicated SA/Role/Binding if unused, and delete temporary files containing tokens/configs/kubeconfigs/patches.

Do not delete the Argo CD namespace. Do not delete token anchors belonging to other consumers. Do not reuse an old Secret name and assume a token bound to the old UID will work.

## 9. Handling mid-flight rotation failures

Rotation incidents rarely have only two states—success or failure.

| Observed state | What may have happened | Next action |
|---|---|---|
| B created, registration still A | Testing B or updating config failed | Inspect B, owner/config, and retry plan |
| Registration is B, A still valid | Revoking A incomplete | Keep B active, finish revoking A |
| Registration is B, yet one consumer fails | Cache/mounts/replicas or refresh inconsistent | Inspect exact Pod and fresh requests |
| A revoked, B broken | Active credential path lost | Bootstrap/fix a valid credential |
| Live Secret keeps reverting to A | Another governing source overwrote it | Update upstream and resolve ownership |
| Read connection works, sync gets Forbidden | New credential has different permissions | Compare principal, bindings, namespace/kind/verb |
| Success reported, yet A still works | Revocation unproven | Inspect copies, session/token lifecycle, fresh requests |

Preserve non-secret evidence: relevant Secret names/UIDs, `resourceVersion`, suitable fingerprints, timestamps, principals, and request results. Never paste raw credentials into reports to prove two values differ.

If the endpoint or target was rebuilt, verify it is the right cluster before restoring permissions. A reused API endpoint does not automatically prove it manages the same resources and data as before.

## 10. Monitoring and alerting

Track three signal groups:

| Group | Examples |
|---|---|
| Credential/identity | Known cert/token expiration, refresh/exec errors, trust changes, failed rotation jobs |
| Connectivity/reconciliation | Connection status, HTTP 401/403/429, timeouts, reconcile errors, pending operations |
| Runtime | Availability, service errors, rollouts, data, and user impact |

Argo CD metrics documentation lists metrics such as:

- `argocd_cluster_connection_status`.
- `argocd_kubectl_requests_total`.
- `argocd_kubectl_exec_plugin_call_total`.
- `argocd_cluster_cache_age_seconds`.

Verify exact names, labels, and semantics on your running version's metrics endpoint before writing alerts. In particular, cache age should not be assumed to mean "seconds since data was last accurate"; understand the implementation and cross-check connection/request/reconcile signals. A quiet cluster may also emit no new resource events for long periods.

Alerts should distinguish a single failing target from a shared dependency failure, such as STS, a proxy, or a CA bundle used by many clusters. Do not alert solely on drops in Healthy Application counts; stale health data can mask management outages. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/).

## 11. Actions to avoid during an incident

| Action | Why it fails to solve the real problem |
|---|---|
| Delete registration and re-add immediately | Can shrink ApplicationSet inventory and lose diagnostic configuration |
| Strip finalizers to finish deletion | Can leave resources unmanaged without fixing connectivity |
| Grant `cluster-admin` on Forbidden | Skips identifying needed verbs/resources/principals |
| Disable TLS verification on CA change | Weakens trust instead of transitioning to the right CA |
| Retry `rotate-auth` repeatedly | Can spawn extra tokens/Secrets and obscure partial state |
| Restore token A after A was revoked | Writes back a dead credential |
| Use personal admin token to verify runtime | Identity and permissions differ from Argo CD |
| Close incident when UI turns green once | May just be cache or a token still briefly valid before next refresh |
| Re-enable all autosync immediately when API returns | Can apply unreviewed backlog |
| Delete new token file and call it revoked | Other copies remain usable until target invalidates them |

## 12. Completion criteria

A rotation or connection recovery is complete only when:

1. Target, registration, and principal are confirmed right.
2. The new credential authenticates via fresh requests.
3. Required permissions work and out-of-scope permissions remain denied.
4. All required consumers/replicas use the right configuration.
5. Refresh mechanism is tested if using time-bound credentials.
6. The old credential is terminated per revocation goal with evidence.
7. Desired revisions, pending operations, and drift have been assessed.
8. Workloads/resources pass appropriate checks with no unintended recreations.
9. Temporary skips/pauses/pins are time-bounded or removed with verification.
10. Secret manager/GitOps sources, records, and alerts reflect the final state.

The goal is not merely clearing error messages. The goal is restoring a reliable management path, preserving accurate desired state, and knowing clearly which credentials can still act on each cluster.

## 13. Self-check questions

1. Why can workloads keep running when Argo CD loses connection to a target?
2. Why does copying a TokenRequest into `bearerToken` not provide an auto-renewal mechanism?
3. When is `cluster rotate-auth` unsuitable for the credential type in use?
4. What partial state can remain if a rotation command errors after updating the registration?
5. Why do issuing a new credential and revoking the old credential require two separate pieces of evidence?
6. How does deleting a bound token's anchor Secret differ from deleting the Argo CD cluster Secret?
7. Why does a test with an admin kubeconfig not prove the runtime principal has permissions?
8. What backlog must be assessed before resuming reconciliation after an outage?
9. Does changing a cloud identity trust policy always invalidate every issued session immediately?
10. What causes a rotation to fail only after Pod restarts or token cache expiration?

## References

- [argocd cluster rotate-auth](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_rotate-auth/): command interface.
- [Argo CD server cluster v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/server/cluster/cluster.go), [clusterauth v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go): comparing rotation sequence and involved target permissions.
- [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters): registration structure and cloud authentication mechanisms.
- [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/): connectivity and release-specific skip reconcile mechanics.
- [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/), [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): token lifecycle and bound objects.
- [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/): TokenRequest and bound object flags.
- [Kubernetes certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/): trust and certificates.
- [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/): observability signals for connections, requests, and exec providers.