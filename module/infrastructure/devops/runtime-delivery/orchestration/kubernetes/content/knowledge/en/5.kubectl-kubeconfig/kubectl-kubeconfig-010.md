# Restricting Permissions and Protecting Kubeconfig Across Multiple Environments

## 1. Objectives and Real-World Scenarios

When operating Kubernetes, an engineer may simultaneously have access to **development**, **staging**, and **production** clusters. A single `kubectl apply` or `kubectl delete` run against the wrong context can impact workloads unexpectedly. An exposed kubeconfig file can also hand someone else the ability to authenticate to the cluster with all permissions of the identity inside that file.

This lesson belongs to the **kubectl and kubeconfig** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Throughout deploying, updating, monitoring, and troubleshooting Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, the goal is to act only on **the right cluster, the right namespace, under the right identity, and with the right level of privilege**.

After studying this lesson, you will be able to:

- Explain kubeconfig components (`clusters`, `users`, `contexts`, and `current-context`), and distinguish target selection from granted permissions.
- Use `--kubeconfig`, `--context`, and `--namespace` to select environments explicitly; recognize risks of merging multiple config files or changing the default context.
- Check effective permissions with `kubectl auth can-i`, and design Roles/RoleBindings for ServiceAccounts following **least privilege**.
- Protect credentials in kubeconfig, spot risks from `exec` credential plugins, and avoid unverified TLS connections.
- Prepare pre-change checks, diagnose `Unauthorized` / `Forbidden` / wrong-context errors, and revoke permissions when needed.

**Practice boundary:** Context, cluster, API endpoint, user, and namespace names below are **examples only**. Never run write or delete commands against production without confirming identity, target, and your organization's change process. No cluster-admin privilege is needed for the read-only checks.

## 2. Kubeconfig determines "where to go" and "which identity to use"

Kubeconfig is the configuration file clients such as `kubectl` use to locate the API server, verify the connection, and obtain authentication credentials. By default, `kubectl` looks at `~/.kube/config` on Linux/macOS or inside the user's `.kube` home directory on Windows unless instructed otherwise.

A kubeconfig typically has four main parts:

| Component | Function | Example information |
| --- | --- | --- |
| `clusters[]` | Describes API endpoint and TLS verification details | `server`, `certificate-authority` / `certificate-authority-data` |
| `users[]` (AuthInfo) | Specifies authentication method for the client | Client certificate/key, token, or `exec` plugin |
| `contexts[]` | Binds **cluster + user + default namespace** into a selectable profile | `dev-team-a` → dev cluster, dev identity, `team-a` namespace |
| `current-context` | Context used when a command omits `--context` | `dev-team-a` |

**Illustrative structural** example, not a live config:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: dev-cluster
    cluster:
      server: https://api.dev.example.invalid
      certificate-authority: /secure/path/dev-ca.pem
users:
  - name: dev-identity
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: dev-team-a
    context:
      cluster: dev-cluster
      user: dev-identity
      namespace: team-a
current-context: dev-team-a
```

`approved-sso-helper` is solely a fictitious name illustrating `exec` structure; **do not install or run** a binary by that name. In practice, SSO tools must be distributed and trusted by your organization.

Relationship diagram:

```mermaid
flowchart LR
    cmd["kubectl + flags"] --> cfg["Kubeconfig"]
    cfg --> ctx["Selected context"]
    ctx --> clu["Cluster: API server + CA"]
    ctx --> usr["User/AuthInfo: cert, token, SSO"]
    ctx --> ns["Default namespace"]
    usr --> authn["API server authenticates: Who are you?"]
    clu --> authn
    authn --> authz["Authorization/RBAC: What are you allowed to do?"]
    ns --> req["Resource operation request"]
    authz --> req
```

**Key takeaway:** A context is how the client picks an endpoint, identity, and default namespace; a context name **is not a security control**. You can name a context `prod-readonly`, yet if the actual identity holds write permissions via RBAC, that name stops nothing. Conversely, pointing to the right endpoint does not guarantee you have access to resources.

### 2.1. Authentication and authorization are two separate steps

1. **Authentication:** The API server identifies the request via client certificates, bearer tokens, OIDC/exec credential plugins, or another cluster-configured mechanism. The identity may represent a user, group, or ServiceAccount.
2. **Authorization:** The API server checks whether that identity is permitted to perform a specific *verb* on a *resource* and *namespace*. RBAC is a common authorization mode; clusters may combine other authorizers.
3. **Admission:** After authentication/authorization, policies and admission controllers can further validate or mutate write requests, such as Pod Security rules and validation webhooks.

Kubeconfig is client input, whereas **RBAC is enforced on the API server**. You cannot elevate real permissions simply by renaming a context, changing a default namespace, or creating a kubeconfig alias.

## 3. Avoiding cluster, context, and namespace mix-ups

### 3.1. Check before every operation

Basic read-only commands:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

- `get-contexts` lists contexts with `*` marking the active default context.
- `current-context` returns the active context name.
- `view --minify` displays configuration relevant to the selected context, confirming cluster, user, and default namespace; **do not blindly share the full output**, as configs may contain internal details.

To view the **API server address** the active context points to:

```bash
kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
```

If no current context is set or the config is incomplete, the JSONPath command may not return expected output. In safe workflows, also verify the cluster name and endpoint confirmed by your organization; relying solely on context names can mislead you if an alias is misnamed.

### 3.2. Prefer explicit target selection per command

Suppose your organization has contexts `dev-team-a`, `staging-team-a`, and `prod-team-a`. To read Deployments in dev:

```bash
kubectl --context=dev-team-a --namespace=team-a get deployments
kubectl --context=dev-team-a --namespace=team-a get pods -o wide
kubectl --context=dev-team-a cluster-info
```

When inspecting production, state all three parameters explicitly:

```bash
kubectl --context=prod-team-a --namespace=payments get deployments
```

`--context` and `--namespace` are global `kubectl` flags; placing them before the subcommand makes the target easy to spot. In automation scripts, always passing context and namespace explicitly avoids depending on the host's default settings.

**Distinguish three scopes:**

- **Cluster:** API server and all resources managed by that cluster.
- **Context:** client selection of endpoint + identity + default namespace.
- **Namespace:** naming scope and policy boundary for *namespaced* resources. A namespace **does not** by itself create network, node, or strict security isolation; you need RBAC, NetworkPolicy, admission, and related controls.

### 3.3. Avoid unintended default changes

These commands **modify saved configuration** and affect subsequent commands:

```bash
kubectl config use-context staging-team-a
kubectl config set-context --current --namespace=team-b
```

Run them only when you genuinely intend to change the default selection. For impactful commands or CI scripts, passing `--context=...` and `--namespace=...` directly is far more transparent. Whenever you do switch contexts, verify `kubectl config current-context` before the next write command.

A shell alias only renames a command; it is not an access control. `kubectl config rename-context` likewise only renames the context without changing real permissions.

## 4. Separating kubeconfig across development, staging, and production

### 4.1. One shared file or separate files?

You can keep each environment in its own standalone file (such as `config-dev.yaml`, `config-staging.yaml`, `config-prod.yaml`) and load only the file needed for a given session. This reduces accidental cross-environment access, though it does not replace RBAC or credential management.

To use **strictly one file** without merging other config sources, pass:

```bash
kubectl --kubeconfig=./config-dev.yaml config get-contexts
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get pods
```

`--kubeconfig` instructs `kubectl` to use that exact file. The file must contain complete declarations for the cluster, user, and context; clear filenames help prevent typing the wrong path.

### 4.2. Understanding `KUBECONFIG` and multi-file merging

The `KUBECONFIG` environment variable can hold a list of file paths joined by the OS path separator:

**Linux/macOS (Bash):**

```bash
export KUBECONFIG="$HOME/.kube/config-dev:$HOME/.kube/config-staging"
kubectl config get-contexts
```

**Windows (PowerShell):**

```powershell
$env:KUBECONFIG = "$HOME\.kube\config-dev;$HOME\.kube\config-staging"
kubectl config get-contexts
```

Linux/macOS uses `:`; Windows uses `;`. Files are **merged** by kubeconfig precedence rules: when map keys or already-set values collide, entries from earlier files typically take precedence. Thus two files sharing `clusters`, `users`, or `contexts` names can merge differently than expected when inspecting a single file alone.

To inspect the merged result:

```bash
kubectl config get-contexts
kubectl config view --minify
```

**Do not** infer actual identity from filename or context name alone. Where strict isolation between environments is needed, prefer `--kubeconfig` pointing to **a single controlled config**, paired with explicit `--context` and namespace.

### 4.3. Difference between kubeconfig and authentication credentials

The `users` section in kubeconfig may embed tokens, certificates/keys directly, or point to `exec`/external tools that fetch credentials. Not all kubeconfigs hold the same sensitivity—some embed private keys while others only reference plugin paths—yet **both must be controlled**, as they specify authentication paths and local executables.

When sharing files for incident debugging, produce a reviewed, sanitized snippet stripped of sensitive material per internal policy. Never assume renaming a file, renaming a context, or base64 encoding makes credentials safe.

## 5. Restricting permissions with RBAC

Kubernetes RBAC pairs a **principal** (user, group, or ServiceAccount), **verbs** (`get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, etc.), and **resources** within a specific scope.

| RBAC object | Meaning |
| --- | --- |
| `Role` | Defines permissions within **a single namespace** for namespaced resources |
| `RoleBinding` | Grants a Role or ClusterRole to principals inside a single namespace |
| `ClusterRole` | Defines permissions usable cluster-wide or referenced by a RoleBinding |
| `ClusterRoleBinding` | Grants a ClusterRole across the entire cluster |
| `ServiceAccount` | Identity for workloads or automation; exists within a namespace |

RBAC is strictly **additive**: multiple bindings add permissions, and there are no "deny" rules in RBAC to subtract permissions granted by another binding. If a user already holds broad access via a `ClusterRoleBinding`, adding a restrictive `Role` in a namespace **does not revoke** their existing permissions.

**Permission design principles:**

1. Grant only the exact *verbs* and *resource* types needed for the job; read-only roles do not need `create/update/patch/delete`.
2. Prefer namespace-scoped `RoleBindings`; grant cluster scope only when tasks genuinely require it.
3. Separate read/monitoring identities from deploy identities; separate dev and prod identities.
4. Never grant default access to `secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `roles`, or `rolebindings` without an explicit need.
5. Account for **indirect privileges**: someone who can create Pods/Deployments in a namespace might run workloads under a higher-privileged ServiceAccount or mount volumes/credentials accessible to Pods. Combine RBAC, ServiceAccount design, admission policies, and Pod security controls together.

In particular, `list secrets` can expose numerous credentials. Base64-encoded Secret data **is not encrypted protection** when returned to a client.

### 5.1. Verifying actual identity and effective permissions

For an account connected to dev:

```bash
kubectl --context=dev-team-a auth whoami
kubectl --context=dev-team-a --namespace=team-a auth can-i get deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i get secrets
kubectl --context=dev-team-a --namespace=team-a auth can-i create rolebindings
```

- `kubectl auth whoami` returns the identity recognized by the API server; requires a supporting `kubectl` and cluster version.
- `auth can-i` answers `yes` or `no` for the requested action; context name does not determine the answer.
- Include `--namespace` when checking namespaced resources. For cluster-scoped resources, check at cluster scope.
- These commands only **check permissions**; they do not read Secret contents or create RoleBindings.

`kubectl ... auth can-i --list` can be referenced to view permissions in a namespace, though list output may not capture all constraints of every authorizer; always test critical operations explicitly.

When investigating permissions of another ServiceAccount, an administrator with impersonation privileges can run:

```bash
kubectl --context=dev-team-a --namespace=team-a auth can-i update deployments --as=system:serviceaccount:team-a:release-bot
```

`--as` does not bypass RBAC: impersonation itself must be authorized by the API server. If denied impersonation, the command returns `Forbidden`.

### 5.2. Example: granting Deployment deploy permissions in one namespace only

Suppose an admin created namespace `team-a` and the organization wants ServiceAccount `release-bot` in that namespace to deploy Deployments and read Pods/ReplicaSets/Events to track rollouts, **without reading Secrets or managing RBAC**.

File `rbac-release-bot.yaml` strictly for learning/dev environments:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: release-bot
  namespace: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-writer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: release-bot-deployment-writer
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: release-bot
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: deployment-writer
```

This Role intentionally omits `delete deployments`, viewing Secrets, editing RoleBindings, node operations, and cluster-scoped resources. It also omits `pods/log` because application logs can contain sensitive data; grant log access separately only if needed.

An administrator **authorized to create ServiceAccounts, Roles, and RoleBindings** can validate the manifest with dry-run before applying in dev:

```bash
kubectl --context=dev-team-a --namespace=team-a apply --dry-run=server -f rbac-release-bot.yaml
kubectl --context=dev-team-a --namespace=team-a apply -f rbac-release-bot.yaml
kubectl --context=dev-team-a --namespace=team-a get role,rolebinding,serviceaccount
```

`--dry-run=server` validates against the API server without saving objects; admission policies, cluster state, and permissions can still cause it to fail. Actual `apply` is a write operation restricted to authorized namespace admins after reviewing the manifest.

**Example limit:** The RoleBinding grants permissions to **ServiceAccount** `release-bot`, **not to the active kubeconfig user** merely for creating the binding. For clients or workloads to use that identity, configure valid authentication; for Pods, use projected/scoped ServiceAccount tokens inside Pods rather than exporting long-lived tokens to personal laptops.

Even creating Deployments carries risk because Deployments create Pods; thus this pattern is a starting point for learning, not a secure sandbox for untrusted tenants. In multi-team clusters, pair it with Pod Security Admission, ServiceAccount controls, volume restrictions, and NetworkPolicies.

### 5.3. RoleBinding to a ClusterRole vs. ClusterRoleBinding

For example, binding the built-in `view` ClusterRole via a **namespace RoleBinding** grants those view permissions only inside that single namespace. Using a **ClusterRoleBinding** grants the ClusterRole's permissions across the entire cluster as defined. Always inspect the binding kind before approving an RBAC PR.

A `Role` cannot grant permissions on non-namespaced resources such as `nodes` or `persistentvolumes`. For cluster-scoped resources, evaluate cluster-level authorization policies carefully.

## 6. Protecting kubeconfig and credentials

### 6.1. Treat kubeconfig as a sensitive document

A kubeconfig file can hold or point to:

- `token`: bearer token; anyone holding a valid token can authenticate with that identity's permissions.
- `client-key-data` or `client-key`: private key paired with a client certificate; must be strictly protected.
- `exec.command`, `exec.args`, and `exec.env`: instructs the client to execute a local program to fetch credentials; forged configs can run unintended commands.
- `server` and CA: identify the trusted API endpoint; altering them can redirect requests elsewhere.

On Linux/macOS, for personal config files you manage, set restrictive file permissions:

```bash
chmod 600 ~/.kube/config
```

This applies only to that file, not every file listed in `KUBECONFIG` or referenced client key files. On Windows, use NTFS/ACL file permissions to grant access solely to required accounts; do not treat `chmod` as universal across operating systems.

Apply additional operational rules:

- Never commit kubeconfigs holding credentials to Git, attach them to public tickets/chats, or bake them into container images.
- Avoid passing tokens in environment variables or CLI args printed to persistent logs when better credential providers exist.
- Use identity providers, short-lived token issuance, or organization-supported workload identity; prefer clear revocation and rotation workflows.
- Separate production identities from dev and staging. CI accounts must not reuse human admin kubeconfigs.
- Protect backups and temporary workspaces; delete scratch files per organizational retention policy.

### 6.2. Options that can accidentally leak sensitive data

`kubectl config view` normally redacts certain sensitive fields in output. However:

| Command/option | Risk to know |
| --- | --- |
| `kubectl config view --raw` | Prints raw tokens, client keys, and credential data; **never put output in logs/tickets** |
| `kubectl config view --flatten` | Embeds referenced certificate/key file contents into the merged config; resulting file can be more sensitive |
| `kubectl config view --minify` | Only filters by context; **does not redact all secrets** |
| `kubectl config set-credentials ...` | Writes credentials into config files; protect both files and shell history |
| `kubectl get secret -o yaml` | Exposes Secrets if authorized; base64 offers no security protection |

When troubleshooting, share **context name, namespace, error type, non-sensitive API endpoint, and permissions checked** first; share credentials only via controlled security channels if genuinely required.

### 6.3. Untrusted kubeconfig files can execute local commands

Configuring authentication via `users[].user.exec` lets `kubectl` invoke a local program specified in kubeconfig. While standard for SSO login, this is why **you must never blindly open and use a kubeconfig from an untrusted source**. Inspect the command, arguments, executable path, plugin origin, and environment variables before running `kubectl` with it.

Beyond `exec` risks, an unfamiliar kubeconfig may point to an attacker's API server. Verify endpoint and CA via trusted channels before interacting. Never silence certificate errors by setting `insecure-skip-tls-verify: true` or `--insecure-skip-tls-verify`: doing so disables TLS verification and invites interception/spoofing.

### 6.4. If a kubeconfig or token is exposed

Incident response depends on the authentication method:

1. Notify security operations and identify **the identity, cluster, time window, and privilege scope** potentially affected.
2. Revoke/rotate tokens, certificates, or login sessions through the identity provider; deleting the local file **does not invalidate** copied credentials.
3. Inspect audit logs, RBAC changes, workloads, and sensitive resources during the exposure window.
4. Replace configs, tighten permissions, and audit pipelines/repositories to prevent recurrence.

For ServiceAccounts, prefer short-lived TokenRequest/projected Pod tokens over static long-lived Secret tokens. Token issuance, lifetimes, and TokenRequest permissions depend on cluster settings and organizational policy.

## 7. Controlled multi-environment operational workflow

A change can be valid YAML yet target the wrong environment. Place **target and permission verification** directly before every write.

### 7.1. Before reading/monitoring

Suppose you are working in dev namespace `team-a`:

```bash
kubectl --kubeconfig=./config-dev.yaml config get-contexts
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a auth whoami
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get deployments
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a get pods -o wide
```

Using `config-dev.yaml` is optional if your organization manages a standard config, but always know which config source is loaded. Cross-check the API endpoint and environment labels against your organization's cluster inventory before proceeding.

### 7.2. Before deploying

For a reviewed `deployment.yaml` manifest, typical checks in **dev**:

```bash
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a apply --dry-run=server -f deployment.yaml
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a diff -f deployment.yaml
```

`diff` compares desired state against the cluster and may require read/write permissions to run server-side checks; output depends on apply mode. `--dry-run=server` does not guarantee post-deploy workload health and can be rejected if admission webhooks do not support dry-run.

Only once **manifest, context, namespace, identity, permissions, and change target** are confirmed and you are authorized to deploy, run the write command in the permitted environment:

```bash
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a apply -f deployment.yaml
kubectl --kubeconfig=./config-dev.yaml --context=dev-team-a --namespace=team-a rollout status deployment/WEB_NAME --timeout=180s
```

Replace `WEB_NAME` with the actual Deployment name. Check readiness, events, logs, and service monitoring; `apply` success only means the API accepted the request, not that the application is operating normally.

### 7.3. For production

Follow the same principles through your organization's change process: confirm approvers, deployment window, rollback plan, monitoring, and active GitOps/CI workflow. Avoid direct manual edits when GitOps manages desired state, as controllers may reconcile back or conflict.

In practice, separate:

- **Production read identity:** inspects required state without modifying workloads.
- **Production deploy identity:** restricted to approved pipelines/workflows, scoped to specific namespaces and resources.
- **Cluster admin identity:** reserved for authorized maintenance tasks, logged and audited.

This limits blast radius if a context is misused or credentials leak. Under Kubernetes' desired-state model, RBAC restricts **who can modify `spec`**, while controllers work to converge the system toward that state.

## 8. Distinguishing authentication, authorization, and wrong-target errors

Begin troubleshooting with non-mutating commands:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl auth whoami
kubectl --namespace=team-a auth can-i get deployments
```

If using multiple files, pass the exact `--kubeconfig` and `--context` explicitly to avoid guessing.

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| `error: current-context is not set` | No context selected or incomplete kubeconfig | `kubectl config get-contexts`; select organization-provided context |
| `context ... does not exist` | Typo, kubeconfig file not loaded, or unexpected merge result | Check `get-contexts` and file sources; pass explicit `--kubeconfig` |
| `Unauthorized` (HTTP 401) | Expired/invalid token; login failure or credential provider error | Check expiry and login method; re-authenticate via trusted channel |
| `Forbidden` (HTTP 403) | Authenticated, yet denied by authorizer/RBAC | `auth can-i` with exact verb/resource/namespace; review RoleBinding, ClusterRoleBinding, principal |
| `x509: certificate signed by unknown authority` | Wrong CA or mismatched API endpoint | Verify endpoint and CA with admins; never disable TLS verification |
| `exec: executable ... not found` | Credential plugin missing, wrong path, or not in PATH | Check `exec.command` in trusted config; install approved official binary |
| `connection refused` or timeout | API unreachable, wrong network/VPN/endpoint, or cluster down | Check VPN, DNS, firewall, server URL, cluster status; distinguish from RBAC errors |
| `No resources found` | Possibly viewing wrong namespace or empty namespace | Check context namespace and `--namespace`; do not confuse with connection error |
| Command succeeds yet workloads look "wrong" | Pointing at wrong context, cluster, or namespace | Halt all writes; immediately compare `current-context`, endpoint, and namespace |
| User sees too many resources | Overbroad binding or identity permissions | Audit all RoleBindings/ClusterRoleBindings and RBAC source of truth |
| CI works yet laptop gets 403 | CI ServiceAccount differs from local user | Compare both identities; never copy CI credentials to personal laptops |

Note that `403` can come from an authorization webhook or external policy engine beyond RBAC; do not blindly edit RoleBindings before knowing which authorizers the cluster uses. Conversely, `401` means invalid authentication, so adding RBAC permissions will never fix an expired token.

## 9. Read-only practice lab: verifying environment boundaries

Perform against an authorized **lab/dev cluster**, an existing namespace, and context info confirmed by an administrator. If you have only one context, substitute that authorized context for the example names; do not fabricate fake aliases just to simulate multiple environments.

### Step 1 — Build an access scope table

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

Record in your study notes **context name, approved API endpoint, default namespace, and identity type**. Never record tokens, client keys, or secrets.

### Step 2 — Check key permissions

Replace `dev-team-a` and `team-a` with your real context/namespace:

```bash
kubectl --context=dev-team-a --namespace=team-a auth can-i get pods
kubectl --context=dev-team-a --namespace=team-a auth can-i patch deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i delete deployments
kubectl --context=dev-team-a --namespace=team-a auth can-i get secrets
kubectl --context=dev-team-a --namespace=team-a auth can-i create rolebindings
```

Build a `yes/no` table and explain **why** each permission is or is not needed for your role. Never treat a `yes` result as justification to run test writes.

### Step 3 — Compare two ways to specify context

If you have one valid context, compare:

```bash
kubectl --context=dev-team-a --namespace=team-a get pods
kubectl config current-context
```

Notice that running `get pods` with `--context` **does not require changing `current-context`** saved in the file. In multi-environment practice, repeat read checks against another context **only when authorized**; never run delete or deploy commands to test boundaries.

### Step 4 — Analyze an RBAC manifest

Read the Role/RoleBinding manifest in section 5.2 and answer: Can the ServiceAccount `get secrets`? Can it `delete deployments`? Can it read Pods in another namespace? Can it create a Deployment whose Pods use a different ServiceAccount in the same namespace? Why does the last answer also depend on admission and organizational policies?

**Completion criteria:** You identify cluster, identity, namespace, and specific permissions before acting. You can explain both direct permissions and indirect privilege risks when allowed to create workloads.

## 10. Operational scenarios and self-check questions

**Scenario A — Pasting kubeconfig in chat:** A colleague asks you to send your whole kubeconfig to help debug an error. Which non-sensitive details can you share first? When is credential rotation required, and why is `config view --raw` dangerous?

**Scenario B — Context named "staging" pointing elsewhere:** `kubectl config get-contexts` shows `staging-team-a`, yet its endpoint matches production. Which channels should you verify through, and what should you do before running `apply`?

**Scenario C — Two bindings active together:** A user has a `view` RoleBinding in namespace `team-a` and a `cluster-admin` ClusterRoleBinding. Is the user restricted by the `view` RoleBinding? Explain RBAC's additive nature and its implications for production account design.

**Scenario D — CI fails with 403:** A pipeline authenticates successfully yet cannot `patch deployments` in namespace `team-a`. Which ServiceAccount/principal, verb/resource, namespace, and bindings must be checked before requesting permissions? Why should you avoid fixing this with `cluster-admin`?

**Scenario E — Kubeconfig with unfamiliar `exec.command`:** A file downloaded from the Internet configures an unknown credential helper. What risk arises before the API server even evaluates RBAC?

### Pre-impact checklist

| Question | Required evidence |
| --- | --- |
| Targeting the right cluster? | Context and API endpoint match confirmed environment |
| Right namespace? | Explicit `--namespace` or verified namespace from context |
| Right identity? | `kubectl auth whoami` or admin-confirmed principal info |
| Sufficient yet minimal permissions? | `kubectl auth can-i` for exact verb/resource/scope; bindings audited |
| Safe credentials and connection? | File protected, trusted helper, TLS CA verified, credentials valid |
| Controlled change? | Manifest reviewed, dry-run/diff checked as appropriate, rollback and monitoring ready |
| Can evaluate post-change state? | Rollout, readiness, events, and operational metrics defined upfront |

## 11. Key takeaways

- **Kubeconfig chooses endpoint, identity, and context; RBAC enforces permissions.** Switching contexts or default namespaces neither grants nor revokes real privileges.
- **Every impactful command should specify its target explicitly.** Separate kubeconfig files per environment and pass `--kubeconfig`, `--context`, and `--namespace` for determinism.
- **RBAC permissions are additive.** Use namespace-scoped RoleBindings, minimize ClusterRoleBindings, and guard permissions over workload creation, Secrets, and RBAC.
- **Kubeconfig is a sensitive asset.** Protect private keys/tokens, never publish `--raw` output, audit `exec` plugins, and never skip TLS verification.
- **Verify before changing, monitor after changing.** API acceptance of a manifest does not mean Deployments, Services, or Pods are operating safely.

### References

- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
- [Kubernetes: Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/)
- [Kubernetes: Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes: Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [kubectl config reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/)
- [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)
