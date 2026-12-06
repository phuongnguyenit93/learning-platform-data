# Managing Kubeconfig, Administrative Credentials, and Access Revocation

> **Chapter: Identity and Authentication.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understand Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and **safe operations**. Focus: managing `kubeconfig`, administrative credentials, and the access-granting/revocation lifecycle. **Deleting a local kubeconfig file ≠ invalidating credentials on the server ≠ revoking all Kubernetes permissions for an identity.**

## Learning Objectives

After this lesson, you will be able to:

1. Explain `clusters`, `users`, `contexts`, and `current-context` in kubeconfig, along with the risks of operating against the wrong cluster/namespace.
2. Distinguish **kubeconfig as a client-side config** from **server-authenticated identities** and **permissions granted by authorizers/RBAC**.
3. Read a kubeconfig using an `exec` credential plugin, OIDC token, or client certificate without accidentally exposing tokens/private keys.
4. Apply principles of **short-lived credentials, SSO/MFA, least privilege, separating human vs. automation identities**, and governed admin/break-glass access.
5. Understand multi-file `KUBECONFIG`, `--kubeconfig` and `--context` flags, and precautions around `kubectl config view`, `use-context`, and `delete-context`.
6. State exact steps needed for **user offboarding**, role changes, or **exposed credentials/kubeconfigs**.
7. Distinguish **removing a RoleBinding**, **disabling an IdP account**, **revoking sessions/tokens**, **handling client certificates**, and **rotating keys/CAs**; explain cases where revocation is not instantaneous.
8. Use read-only commands like `kubectl auth whoami`, `kubectl auth can-i`, `kubectl config get-contexts`, and `kubectl get rolebindings/clusterrolebindings` within permitted scope.
9. Practice a lab creating and removing a RoleBinding in a dedicated namespace to prove **RBAC revocation does not equal credential revocation**, without printing or exposing credentials.
10. Build runbooks for `401`, `403`, TLS/exec plugin failures, wrong contexts, and access persisting after "deleting kubeconfig."

## 1. Separating Four Layers: Config, Credential, Identity, and Permissions

A request from `kubectl get pods -n payments` passes through multiple layers:

1. **Client configuration:** kubeconfig specifies which API server, which CA, which credential source, and which namespace/context.
2. **Credential:** token, client certificate/private key, or credential fetched by an exec plugin proving the requester to the authenticator.
3. **Authentication:** the API server validates the credential, deriving **username**, **groups**, and UserInfo attributes per configuration.
4. **Authorization/Admission:** RBAC and authorizers decide whether the action is allowed; admission can still reject write requests even after authn/authz pass.

```mermaid
flowchart TD
    K["kubeconfig on user machine<br/>cluster + context + auth method"] --> C["kubectl / client library"]
    IDP["IdP/SSO, CA, token issuer<br/>credential source"] --> C
    C -->|"HTTPS + credentials"| API["Kubernetes API server"]
    API --> AUTHN{"Authentication valid?"}
    AUTHN -->|"No"| ERR401["401 or matching authn error"]
    AUTHN -->|"Yes"| INFO["UserInfo: username/groups"]
    INFO --> RBAC{"Authorization for verb/resource/namespace?"}
    RBAC -->|"No"| ERR403["403 Forbidden"]
    RBAC -->|"Yes"| ADM["Admission if applicable"]
    ADM --> APIRES["API resource / controller"]
    RB["RoleBindings and ClusterRoleBindings"] -.-> RBAC
```

**Three concepts never to equate:**

- **Kubeconfig** is a **client-side** config file; it is not a Kubernetes server account and grants no permissions by itself.
- **Credential** is proof of identity (token, private key, cert, or login session yielding tokens). If still valid and copied, another kubeconfig file can keep using it even after you delete the original file.
- **Authorization** is the set of actions the API server currently permits. A valid credential lacking matching RoleBindings still receives `403 Forbidden`.

**Example:** an admin deletes `~/.kube/config` after leaving the company. If the token/cert had previously been copied to another laptop or a CI secret, that copy may keep working. Deleting a file **sends no revocation request to the IdP or Kubernetes API**.

### 1.1 Five Verification Questions Before Any Administrative Action

| Question | Signal / Command | Purpose |
|---|---|---|
| Which cluster am I connecting to? | `kubectl config current-context` and `kubectl config view --minify`. | Avoid applying/deleting on the wrong cluster. |
| Which API server is selected? | Inspect cluster name, server URL/CA in **redacted** kubeconfig. | Confirm TLS target and avoid spoofed endpoints. |
| Who is the request authenticated as? | `kubectl auth whoami` if version supports it, or audit/IdP mapping per permissions. | Avoid confusing kubeconfig alias with actual username. |
| Do I have permission for the specific operation? | `kubectl auth can-i <verb> <resource> -n <namespace>`. | Check authorization in the exact scope. |
| Are those permissions still appropriate? | List RoleBindings/ClusterRoleBindings and owners/approvals. | Trim excess privileges and verify access reviews. |

Never rely on prompt colors, terminal tab titles, or cluster nicknames like `prod` when different machines can define contexts differently.

## 2. Kubeconfig Structure and What Counts as Secret

A kubeconfig file has this structure:

```yaml
apiVersion: v1
kind: Config
preferences: {}
clusters:
  - name: training-cluster
    cluster:
      server: https://api.training.example.test:6443
      certificate-authority: /path/to/trusted-ca.pem
users:
  - name: staff-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: staff-training
    context:
      cluster: training-cluster
      user: staff-sso
      namespace: training
current-context: staff-training
```

This is an **illustrative manifest**, not a ready-to-run kubeconfig: the `example.test` endpoint, CA path, and helper are placeholders. Never install/run `approved-sso-helper` unless approved by your platform.

| Section | Role | Common Misconception |
|---|---|---|
| `clusters[].name` | Client-side cluster alias. | Need not match the cloud provider's cluster name. |
| `clusters[].cluster.server` | Kubernetes API server URL. | Not an application Service/Ingress URL. |
| `certificate-authority` / `certificate-authority-data` | Trust anchor for the client to verify the **TLS server**. | Not a user credential; yet may expose internal infra info needing protection. |
| `users[].name` | Alias for a credential source in kubeconfig. | Need not match the username the API server resolves. |
| `users[].user.exec` | Command invoked to obtain credentials at API call time. | Can **execute a program on the user's machine**, requiring trust. |
| `users[].user.token` | Static bearer token value. | Highly sensitive; easily copied/reused. |
| `client-certificate(-data)` + `client-key(-data)` | Certificate **and private key** for client TLS auth. | Leaking the private key leaks the credential, not just metadata. |
| `contexts[].context.cluster/user` | Binds a cluster alias and credential alias for requests. | Not a RoleBinding or RBAC grant. |
| `contexts[].context.namespace` | Default namespace for kubectl. | Does not grant permissions inside that namespace. |
| `current-context` | Default active context. | Can change between commands if users or scripts switch contexts. |

### 2.1 "User" in Kubeconfig Does Not Create a Cluster User Object

Kubernetes has no core `User` resource created by adding an entry under `users:`. Entries strictly describe **how the client obtains credentials**.

Example:

```text
kubeconfig users[].name = "staff-sso"

IdP token authenticated by API server as:
username = "employee-1234@example.org"
groups   = ["team-observability", "system:authenticated"]
```

Names and groups above are hypothetical. Actual values depend on the cluster's OIDC/authenticator mappings. RoleBindings referencing `kind: User`/`kind: Group` must match the **identity received by the API server**, not the `staff-sso` alias in kubeconfig.

### 2.2 A Context Is Not a Permission Boundary

A context with `namespace: dev` merely defaults `kubectl get pods` to querying `dev`. If the same identity holds a cluster-wide ClusterRoleBinding, the user can still act on other namespaces via `-n production`.

Conversely, setting `namespace: production` does not make an unprivileged account a production admin. Kubeconfig contexts **choose where requests go, not what RBAC protects**.

### 2.3 Credential Mechanisms Commonly Referenced by Kubeconfig

```yaml
# Disjoint structural examples; DO NOT combine into one user entry.
# A: Static token - avoid in production whenever possible.
user:
  token: REDACTED_TOKEN_DO_NOT_PASTE_REAL_VALUES

# B: Client cert + private key - sensitive credential.
user:
  client-certificate: /protected/path/user.crt
  client-key: /protected/path/user.key

# C: Credential plugin fetching short-lived SSO session.
user:
  exec:
    apiVersion: client.authentication.k8s.io/v1
    command: approved-sso-helper
    interactiveMode: IfAvailable
```

Prefer trusted plugins/SSO, short-lived credentials, and clear revocation/rotation processes. Managed Kubernetes environments may use cloud CLIs or custom plugins. Never assume every kubeconfig contains plaintext tokens: files may contain only paths, aliases, or `exec` commands.

### 2.4 A Kubeconfig File Can Trigger Local Code Execution

`users[].user.exec.command` is a program the client invokes to fetch credentials. A kubeconfig from an untrusted source can specify an arbitrary local command, creating a **code execution risk** when the user activates that context.

Therefore:

1. Never blindly open kubeconfigs attached to tickets/emails from untrusted sources using `kubectl`.
2. Inspect contents safely as **plain text**, checking `exec.command`, `args`, `env`, API endpoints, and credential paths.
3. Run only organization-approved helpers installed from trusted sources at verified versions.
4. Never let a kubeconfig reference scripts modifiable by other local users.
5. Keep lab/test configs separate from production configs instead of merging everything into one primary file.

**Never equate a tokenless YAML file with a harmless file.** Credential helpers, spoofed TLS endpoints, file paths, and plugins can all serve as attack vectors.

## 3. How `kubectl` Selects Kubeconfigs and Contexts

Without explicit overrides, kubectl selects configuration using client precedence rules:

- `--kubeconfig <path>`: uses the **specified file** for that invocation.
- `KUBECONFIG` environment variable: list of **multiple files** separated by the OS path separator, merged per kubeconfig merge rules.
- If neither flag nor env var is set: default file `~/.kube/config` on common systems.

**Beware of merging:** when multiple files define identical cluster/user/context aliases, precedence rules can point an alias to an unexpected endpoint or credential. Under kubectl's kubeconfig merge semantics, the **first value encountered for a key wins**; colliding names from subsequent files do not deep-merge field by field. Never assume "the last file overrides everything."

### 3.1 Safe Operating Rules

```bash
# Read current context of active configuration:
kubectl config current-context

# List contexts and see which one is marked active:
kubectl config get-contexts

# Read active context config with sensitive fields redacted:
kubectl config view --minify

# Read-only query with explicit namespace:
kubectl get pods -n training
```

Specify files and clusters explicitly during administration:

```bash
# Run only when <approved-kubeconfig> points to a verified file.
kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  get namespace training

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  auth can-i list pods -n training
```

`<approved-kubeconfig>` and `<approved-context>` are **placeholders**. Explicit flags are far safer than relying on `current-context` that another terminal or script may have switched.

### 3.2 Precedence of Flags, Environment, and Default File

| Invocation Setup | Kubeconfig Used | Notes |
|---|---|---|
| `kubectl ...`, no `KUBECONFIG` var | Default file (usually `~/.kube/config`). | May mix prod/dev contexts. |
| `KUBECONFIG=fileA:fileB kubectl ...` on POSIX | Merges files by precedence rules. | Duplicate aliases cause surprises; separator differs on Windows. |
| `kubectl --kubeconfig=fileA ...` | File A directly. | Does not merge environment files. |
| `kubectl --context=cluster-x ...` | Selects context for this call only. | Does not persist changes to `current-context`. |
| `kubectl config use-context cluster-x` | Edits **`current-context` in kubeconfig** as written by kubectl. | Affects subsequent commands; grants/revokes no server permissions. |

**Windows:** `KUBECONFIG` uses the Windows path separator (usually `;`) instead of `:` on Unix. Never blindly paste Bash `export` examples into PowerShell.

### 3.3 Context Switching and "Local-Only" Commands

```bash
# WRITE operation on local config; does NOT alter server RBAC.
kubectl config use-context <approved-context>

# Deletes a context ALIAS in local config (does NOT revoke tokens):
kubectl config delete-context <obsolete-context>

# Deletes a local user ENTRY (does NOT invalidate credentials at issuer):
kubectl config unset users.<obsolete-user-alias>
```

**Never run delete examples without verifying the exact file being modified, protecting backups, and confirming owner intent.** They can break local scripts while **never making the API server forget an identity**. Others can still use copied kubeconfigs.

### 3.4 Multi-File `KUBECONFIG` and Credential Sprawl

When merging multiple kubeconfigs, risks include:

- A `prod` context from file A inadvertently pointing to different credentials.
- Reusing an `admin` alias across multiple clusters.
- A test file introducing an unfamiliar `exec` plugin.
- `kubectl config set-credentials` writing into an unexpected file.
- Running `kubectl config view --flatten --raw` creating a **portable file with embedded credentials** sent to CI.
- Reusing one user certificate/key across many clusters unnecessarily.

Use **systematic aliases** like `team-a-prod-viewer`, include namespace/cluster markers, and verify actual targets before write commands. Separate production kubeconfigs from lab configs whenever possible to shrink blast radius if one file leaks.

## 4. Securing Kubeconfig Locally and in CI

### 4.1 Even Without Inline Tokens, Kubeconfig Needs Protection

Even when holding only private key paths or credential-helper commands, a kubeconfig reveals endpoints, environment layout, and access paths. When holding `token` or `client-key-data`, it embeds or references credentials directly.

**Assets to protect:**

- The kubeconfig file and every referenced file (private keys, token files, client certs).
- Credential caches from cloud CLIs or SSO helpers.
- Environment variables, CI secrets, and logs.
- Shell history, terminal recordings, and screenshots.
- Cloud-synced backups and shared folders.
- Artifacts generated via `kubectl config view`/`flatten`.

### 4.2 File Permissions and Storage

On Unix/Linux/macOS environments:

```bash
# Run ONLY on personal kubeconfig files you own.
# Never alter permissions on files managed by system/other agents.
chmod 600 "$HOME/.kube/config"

# Check file permissions at metadata level:
ls -l "$HOME/.kube/config"
```

Mode `0600` restricts other local accounts from reading the file, yet does not protect against malware running **under your own user account** or unencrypted backups. On Windows, enforce strict ACLs and OS credential protection rather than assuming `chmod 600` applies everywhere.

**Practical recommendations:**

1. Prefer SSO/MFA and short-lived tokens.
2. Enforce device management, full-disk encryption, and strong OS login protection.
3. Keep kubeconfigs outside source code directories and never commit to Git.
4. Scrub credentials from logs/telemetry and CI artifacts.
5. Use secrets managers or identity federation instead of pasting static-token kubeconfigs into long-lived CI variables.
6. Tie every credential to an owner, environment, lifetime, and revocation workflow.
7. Periodically run access reviews and track remaining **credential copies**.

### 4.3 Commands That Easily Expose Secrets

| Command / Action | Risk | Safe Alternative |
|---|---|---|
| `kubectl config view --raw` | Prints embedded tokens/keys/certs normally redacted. | `kubectl config view --minify` without `--raw`, limiting details. |
| `kubectl config view --flatten --raw > all.yaml` | Bundles CAs/keys/tokens into **one portable file**. | Avoid `--raw`; if approved export is needed, encrypt/protect artifacts. |
| Pasting `cat ~/.kube/config` in chat/tickets | Exposes endpoints and credentials. | Share redacted metadata only; never paste raw files. |
| `kubectl create token ...` then copying output | Prints sensitive ServiceAccount bearer tokens. | Use platform-managed projected tokens/TokenRequest; keep tokens out of logs. |
| `echo "$TOKEN"` or `curl -v` with Authorization header | Logs bearer tokens to stdout/logs. | Print HTTP status codes only, redact headers, use safe API auditing. |
| Committing `client-key-data` to a repo | Private key persists in Git history. | Revoke/rotate keys, scrub history, adopt secrets management. |
| Sending an admin kubeconfig to a vendor | May grant `cluster-admin` across one or more clusters. | Provision dedicated identities with least privilege, expiry, and auditing. |

**Never add `--insecure-skip-tls-verify` in kubeconfig as an official "fix" for TLS errors.** Skipping server certificate checks exposes clients to spoofed endpoints and credential theft.

## 5. Types of Admin Credentials and Revocation Capabilities

There is no universal `kubectl revoke-user` command covering all authentication methods. Revocation depends on **the credential issuer and authorization layer**.

### 5.1 OIDC/SSO and Credential Plugins

In an SSO model:

1. The user logs into the IdP via a company-managed flow.
2. The credential plugin/cloud CLI obtains a short-lived token or credential.
3. The API server or cloud authenticator validates the token and maps username/groups.
4. RBAC and authorizers decide allowed actions.

When revoking access, address **both layers**:

- **Identity:** disable account, revoke refresh sessions, update groups, disable federated trusts per IdP/provider workflow.
- **Kubernetes authorization:** remove RoleBindings/ClusterRoleBindings or role/group mappings, stripping remaining admin rights.

**Key limitation:** an already-issued token can remain valid until expiry if the API server verifies signatures/expiry offline without querying IdP revocation state per request. Disabling an account **does not always instantly invalidate** minted JWTs. Know token TTLs, session revocation behavior, authenticator/provider caches, and break-glass procedures when immediate lockout is required.

### 5.2 Client Certificates and Private Keys

A kubeconfig holding a client certificate and private key can be accepted by the API server if:

- the cert is unexpired;
- its signature chains to a trusted cluster client CA;
- name/groups are extracted from the certificate per auth rules;
- the request is allowed by RBAC/authorizers.

**Revocation risk:** traditional Kubernetes client certificate authentication **offers no built-in per-certificate revocation list via the RBAC API**. If a private key leaks, deleting the CSR object or local kubeconfig is **not enough**. To cut permissions quickly, remove all bindings for that username/groups **if authorization applies**, or restrict network access paths where feasible. For high-privilege certs, rotating the client CA/issuer and re-issuing credentials may be mandatory—yet **highly disruptive** across cluster components.

**Especially dangerous:** client certificates carrying group `system:masters` normally possess superuser privileges bypassing standard RBAC checks per Kubernetes design. **Never rely on deleting the `cluster-admin` ClusterRoleBinding as a reliable revocation of a leaked `system:masters` cert.** Maintain platform runbooks for emergency CA/client cert/control-plane handling.

### 5.3 Static Bearer Tokens

A bearer token in kubeconfig could be:

- a legacy long-lived SA token;
- an OIDC token minted by an IdP;
- a token from a webhook/other provider;
- a plugin-fetched token cached locally.

**Never infer revocation mechanics purely from seeing `token: ...`.** Determine the issuer, audience, expiry, token type, authentication configuration, and where the credential is used.

Deleting a local token does not invalidate copies on other machines. Revocation/rotation must happen at the **issuer/auth source**, paired with server-side permission removal when needed.

### 5.4 Projected ServiceAccount Tokens and TokenRequest

Workloads inside Pods typically use **short-lived projected tokens** tied to a ServiceAccount, audience, and often a Pod/bound object; kubelet refreshes them automatically.

Scenarios:

- Removing a RoleBinding: the SA token **can still authenticate**, yet requests for the removed permission fail with `403`.
- Deleting the Pod/bound object: object-bound tokens become invalid per TokenRequest semantics and binding checks (subject to token type/latency).
- Token expiry: invalid past TTL unless provider-specific behavior overrides.
- Legacy SA Secret tokens: different lifecycle and revocation; inventory separately.

**Never wipe out all cluster ServiceAccount tokens** to remediate one leaked user kubeconfig unrelated to workload tokens. Scope the affected credential first.

### 5.5 Revocation Comparison Table

| Access Type | Credential Source | Primary Revocation Action | What to Verify |
|---|---|---|---|
| User via OIDC/SSO | IdP + token/credential plugin. | Disable user/revoke sessions/refresh tokens; remove groups/RBAC/role mappings. | Are unexpired access tokens still valid until TTL? Any audit hits? |
| User via client cert | X.509 cert + private key trusted by client CA. | Remove RBAC if effective; rotate/change CA trust if leaked cert must be blocked. | Cert expiry, `system:masters` group, copies, components sharing CA. |
| CI using static bearer token | Issuer/Secret/credential store. | Revoke/rotate token at issuer/source, update CI secrets; remove role grants. | Other pipelines using old token? Tokens left in logs/artifacts? |
| Pod using projected SA token | Kubernetes TokenRequest/Pod/SA. | Remove RBAC, replace SA/Pod, check token binding/TTL. | Does token still authenticate while losing action permissions? |
| Pod using legacy SA Secret token | Secret/token signer per version. | Follow platform procedure to retire Secret/SA credential by token type. | Are copies still valid? Which workloads depend on rotation/cleanup? |
| Employee only had local kubeconfig deleted | No server-side revocation. | **Not actually revoked**; act at issuer/RBAC. | Are copied credentials still usable by that managed identity? |
| Human user via cloud authenticator/IAM | Cloud identity/mapping + RBAC. | Disable cloud principal/session, remove cluster access/role mappings and RBAC. | Cloud token TTL and provider caches; kubeconfig is not source of truth. |

## 6. RBAC: Removing Permissions Does Not Revoke Identity

An authenticated identity can be:

- a username from OIDC/cert/cloud authenticator;
- a group mapped by IdP/cloud;
- a ServiceAccount requester `system:serviceaccount:<namespace>:<name>`.

RBAC consists of:

- **Role**: permission rules within a namespace.
- **RoleBinding**: binds a Role/ClusterRole to subjects, limiting namespaced effects within the **RoleBinding's namespace**.
- **ClusterRole**: cluster-scoped permission rules, also usable inside a namespace depending on binding type.
- **ClusterRoleBinding**: grants a ClusterRole across cluster scope.

### 6.1 Least-Privilege Example, Not Admin

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-inspector
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-team-observer
  namespace: training
subjects:
  - kind: Group
    name: example-team-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-inspector
  apiGroup: rbac.authorization.k8s.io
```

Group `example-team-observers` is a **placeholder**; it works only if the authenticator actually returns that group. Never apply to production namespaces without owner approval.

If you delete RoleBinding `allow-team-observer`, the user can **still authenticate** with a valid credential. Only the `get/list pods` permissions granted by that binding vanish—**assuming no other binding/authorizer grants the same permissions**.

### 6.2 Permission Revocation Must Check **Every Grant Source**

A user can receive permissions simultaneously through multiple paths:

- RoleBindings targeting the username directly;
- RoleBindings targeting one or more groups;
- ClusterRoleBindings targeting username/groups;
- Cloud provider role mappings/additional authorizers;
- Another credential (e.g., an independent admin client cert);
- Special groups like `system:masters` when using client certs.

Deleting **one** RoleBinding does not prove the person holds zero permissions. Access reviews must evaluate **total effective permissions**, group memberships, and non-RBAC authz layers.

### 6.3 Example: "Permissions Deleted, Yet User Can Still List Pods"

```text
Before:
  User A belongs to groups developers and platform-admins.
  RoleBinding(dev-readers) -> developers: get/list pods.
  ClusterRoleBinding(admins) -> platform-admins: cluster-admin.

Event:
  RoleBinding(dev-readers) deleted.

After:
  User A still belongs to platform-admins.
  User A can still list Pods via ClusterRoleBinding(admins).
```

The issue is not "stale RBAC cache" when another valid grant remains. Inspect access across **all subjects/groups and bindings**.

### 6.4 RBAC Can Block Actions Without Ending Login Sessions

While an IdP account remains enabled and its token unexpired, the user still authenticates. Without permissions on the resource, requests fail with `403` from the authorizer.

This serves as a useful **rapid impact-reduction measure** during revocation, yet must be paired with:

1. Disabling the account/sessions at the identity source.
2. Removing other static credentials/certificates.
3. Checking audit logs to confirm zero remaining authorized calls.
4. Auditing non-RBAC permission paths.
5. Reassigning ownership for any apps/automation sharing credentials.

Never claim "all access is revoked" after merely deleting one binding.

## 7. Administrative Credentials and Break-Glass Accounts

### 7.1 Never Use a `cluster-admin` Kubeconfig for Daily Operations

A high-privilege admin kubeconfig can permit:

- modifying Deployments/Namespaces/NetworkPolicies cluster-wide;
- reading large numbers of Secrets;
- editing RoleBindings/ClusterRoleBindings;
- launching privileged Pods or altering sensitive resources depending on admission;
- modifying access controls/users and disrupting applications;
- altering controller/infrastructure configurations.

Any leaked token or private key from such a credential creates a vastly wider blast radius than a Role granting `get/list pods` in one namespace.

**Preferred model:**

- Regular users log in via SSO/MFA with read-only or strictly namespace-scoped rights;
- Privilege elevation approved per task and duration;
- Separate admin accounts or short-lived, audited sessions;
- Break-glass credentials locked in a secure vault/escrow, used solely when normal SSO/role mapping breaks;
- Humans and automation never share admin certs/tokens.

### 7.2 Break-Glass Accounts Must Be Governed as High-Risk Assets

A break-glass kubeconfig/certificate helps restore API access if SSO or role mappings go down. Yet keeping one uncontrolled creates a severe vulnerability.

Platform checklist:

1. Assign explicit owner, approver, and allowed activation conditions.
2. Protect via vault, encryption, MFA/physical controls, and dual-control where appropriate.
3. Keep zero copies on laptops, Git repos, CI artifacts, wikis, or chat.
4. Monitor credential checkouts, enable API auditing, and alert on any usage.
5. Prefer short lifetimes or rotatable issuance; if long-lived certs exist, maintain replacement/CA rotation plans.
6. Rehearse access recovery **without impacting production**.
7. Immediately revoke/rotate credentials per type after use and verify normal access is restored.
8. Audit `system:masters` membership and accounts bypassing normal RBAC.

**Never include real admin cert creation commands in lab lessons**: impacts on CAs, privileged groups, and secret stores require cluster-owner runbooks.

### 7.3 The `system:masters` Group Is a Critical Exception

Under standard client certificate authentication, identities in `system:masters` hold special privileges bypassing standard RBAC checks. If a private key for such a cert leaks:

- do not treat deleting RoleBindings/ClusterRoleBindings as complete revocation;
- do not treat `kubectl config delete-context` as revocation;
- consider isolating the API endpoint from suspected sources as emergency containment, if safely feasible without breaking management;
- plan client CA/trust rotation and cert re-issuance per cluster architecture, evaluating impacts on `kube-controller-manager`, kubelets/bootstrap, and other clients sharing the CA;
- monitor audit logs and verify identity behavior post-change.

**Rotating the client CA can disrupt critical components** if executed without coordination. Never experiment with this on production during a lab.

## 8. Kubernetes User Offboarding Workflow

Effective offboarding is more than an HR ticket to delete an employee account. It is a **time-ordered sequence of technical controls**.

### 8.1 Pre-Revocation Inventory

| Category | Example Questions |
|---|---|
| IdP/SSO | Which principal, groups, sessions, and devices does the user hold? |
| Kubernetes clusters | Which dev/staging/prod clusters can they access, via which cloud roles or OIDC issuers? |
| RBAC | Which RoleBindings/ClusterRoleBindings reference that username or their groups? |
| Client certs | Does the user hold personal certs? Who issued them, under which CA, and when do they expire? |
| Automation | Are any CI/CD pipelines, GitOps syncs, or jobs sharing the user's token/certificate? |
| Static tokens | Are bearer tokens stored in repos, CI secrets, password managers, or tickets? |
| Break-glass | Did the user have permission to retrieve admin kubeconfigs/vault secrets? |
| Auditing | Do recent requests show unusual sources, timestamps, or verbs? |

Never dump private keys or raw tokens into investigation files. Investigation records should use **metadata**, safely handled fingerprints (if policy permits), owners, expirations, and relevant audit records.

### 8.2 Recommended Offboarding Runbook

1. **Identify real subjects:** post-mapping IdP principal/username/groups, cloud roles, service accounts, or cert identities. Never use the local `users[].name` alias instead.
2. **Assess urgency:** standard offboarding or suspected credential leak?
3. **Disable IdP/cloud accounts or sessions** per policy; strip admin groups and revoke refresh tokens/sessions where supported.
4. **Narrow/remove direct and indirect RBAC bindings** via group/cloud mappings across both namespace and cluster scopes.
5. **Revoke/rotate related static credentials** (CI secrets, external webhook tokens, private keys); for certs, follow CA/cert rotation runbooks.
6. **Address break-glass/vault access** and rotate retrieval rights.
7. **Check dependent workloads/automation** to avoid breaking pipelines relying on shared credentials; migrate them to dedicated identities.
8. **Verify effectiveness** via authorized authz checks, IdP logs, API audits, remaining token/cert lifetimes, and alternate access paths.
9. **Record evidence and owner**, revocation timestamp, blast radius, remaining TTLs, and any exceptions.
10. **Wipe local copies** (kubeconfigs/caches/SSH vaults) and lock devices per policy as hygiene **after** server-side revocation.

**If immediate blocking is required:** strip RBAC permissions and disable principals in parallel, yet never claim "completely blocked" until unexpired tokens, certs, and alternate grants are evaluated.

### 8.3 Role Changes, Not Just Departures

When an engineer moves from the platform team to an application team:

- replace admin groups with appropriate namespace-level groups;
- restrict access to required clusters/namespaces;
- clean up admin kubeconfigs and break-glass access per policy;
- check whether CI/CD pipelines accidentally rely on their personal credentials;
- compare before/after audits to spot calls using old bindings.

A brand-new account is unnecessary if IdP and RBAC manage transitions cleanly—yet **old privileges must actually be removed**, not just supplemented with new groups.

## 9. Incident Response When Kubeconfig or Admin Credentials Leak

### 9.1 Signs of Potential Exposure

- Kubeconfig/token/client private key committed to Git, even in private repos.
- Kubeconfig accidentally emailed, pasted into a ticket, chat group, or build artifact.
- CI logs printing `kubectl config view --raw`.
- Stolen laptop or malware infection.
- Unauthorized person receiving `admin.conf`, a `system:masters` cert, or vault secret.
- Audit logs showing requests from unknown sources using a familiar username/group.

Never simply delete the line in a new commit and consider it solved: Git history, forks, mirrors, caches, and downloads can retain the secret.

### 9.2 Severity-Driven Incident Response Runbook

```mermaid
flowchart TD
    DETECT["Detect possible kubeconfig/credential leak"] --> CLASS["Identify credential type, cluster, privileges, copies"]
    CLASS --> PRESERVE["Preserve evidence safely without spreading token"]
    PRESERVE --> CONTAIN["Containment: IdP disable, RBAC revoke,<br/>credential rotation / network controls if appropriate"]
    CONTAIN --> VERIFY["Verify real API access is blocked,<br/>accounting for token TTL/cert/other bindings"]
    VERIFY --> RESTORE["Issue least-privilege replacement credentials,<br/>restore CI/automation under control"]
    RESTORE --> REVIEW["Audit timeline, root cause, secret scanning,<br/>preventive controls, and postmortem"]
```

**Step 1 — Classify.** Which cluster, environment, identity, privilege level, and credential type? Static token, short-lived OIDC, client cert, or a secret-free kubeconfig?

**Step 2 — Preserve minimal evidence.** Record hashes/fingerprints/non-sensitive metadata and leak paths; never paste full tokens, private keys, or kubeconfigs into tickets. Follow your org's IR procedures for storing secret evidence.

**Step 3 — Lock down access paths.** Disable IdP/cloud principals, revoke sessions/refresh tokens, remove RBAC, rotate tokens/secrets at issuers. For admin certs, evaluate CA rotation, API endpoint networking, and privileged groups—requiring incident/platform leadership approval due to broad impact.

**Step 4 — Catch every copy.** Replace credentials across CI secrets, GitOps automation, user machines, backups, and secrets managers; fix everything sharing a compromised credential.

**Step 5 — Verify.** Use authorized checks and audit monitoring to verify old credentials fail, checking remaining token lifetimes and other group grants. Avoid running leaked credentials from untrusted machines "just to test."

**Step 6 — Recover & prevent recurrence.** Issue least-privilege short-lived identities, scrub repo histories, enable secret scanning, and enforce policies blocking raw kubeconfig exports.

### 9.3 What If Only a Secret-Free Kubeconfig Leaked?

A file containing only API endpoint/CA and an organization's exec plugin may **not suffice alone** to impersonate users if attackers lack IdP login access, credential caches, or helper execution. Even so, assess:

- exposed cluster topology/endpoints;
- exec commands/scripts that might be abused;
- risk that attackers already hold access to the host/credential cache;
- file paths pointing to private keys/tokens outside kubeconfig;
- whether credentials were copied elsewhere.

Therefore **assess real conditions before declaring "no inline secrets so harmless."** Full CA rotation is rarely needed for leaking an SSO-only config without credentials, though obtain platform/security confirmation.

### 9.4 High-Privilege Client Certificate Leak

This is a high-severity incident, especially with `system:masters` certificates:

- Narrowing RBAC **may fail to block** this identity class.
- Deleting CSR objects via API does not invalidate already-issued, unexpired certs signed by a trusted CA.
- Moving endpoints behind private networks/firewalls shrinks access paths, **without replacing credential revocation**.
- Rotating the client CA/cert chain must be engineered by the control-plane owner with recovery paths to avoid locking out cluster management.
- Monitor audit logs and replace any shared credentials.

There is no safe one-liner across all Kubernetes distributions to revoke this group's certs. That is why you must **minimize issuing and storing long-lived admin client certs from the start**.

## 10. Hands-On Lab: Checking Context, Verifying Permissions, and Revoking a RoleBinding

> **Scope:** perform writes strictly inside an assigned lab cluster/namespace where authentication/RBAC are properly configured. This lab **does not** require passwords, reading raw tokens/keys, creating admin certs, or altering production CAs/IdPs. If impersonation is denied, skip the subject-simulation check; **never request special permissions just to pass the lab**.

### 10.1 Step 1 — Identify Current Context and Authentication Path

Read commands:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify

# Supported on compatible kubectl/API versions:
kubectl auth whoami

# Caller's own permissions in authorized namespace:
kubectl auth can-i get pods -n access-lab
kubectl auth can-i list pods -n access-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n access-lab
```

If `kubectl auth whoami` is unsupported or caller self-review is blocked by cluster config, check IdP/credential provider and platform-permitted audit info; never infer username from the `users[].name` alias.

**Security note:** `kubectl config view --minify` redacts raw secret bytes by default; still review output before sharing since endpoints, aliases, and plugin args can be sensitive. Never add `--raw` just to "look closer."

### 10.2 Step 2 — Inspect Carefully Before Using Another Cluster's Kubeconfig

Suppose you hold a **platform-approved file** at a separate path. Use explicit flags:

```bash
kubectl --kubeconfig="<approved-kubeconfig>" config get-contexts

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  get namespaces

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  auth can-i list pods -n access-lab
```

If results diverge from expectations, **do not apply or delete anything yet**. Verify API server, credential alias, identity mapping, and namespace. Never use `--insecure-skip-tls-verify` if cert validation fails.

### 10.3 Step 3 — Lab Namespace and Required Permissions

```bash
kubectl get namespace access-lab
kubectl auth can-i create serviceaccounts -n access-lab
kubectl auth can-i create roles -n access-lab
kubectl auth can-i create rolebindings -n access-lab
kubectl auth can-i delete rolebindings -n access-lab
```

If the namespace does not exist and you are authorized on a **lab cluster**:

```bash
# WRITE COMMAND: only when approved by cluster/owner.
kubectl create namespace access-lab
```

If you lack permission to create namespaces, use a platform-provided lab namespace. Never choose a production application namespace or `kube-system` for this lesson.

### 10.4 Step 4 — Create a ServiceAccount and Minimal Role

We create a ServiceAccount solely as a clear subject, **needing none of its tokens**; this exercise shows RBAC grant/revocation operates independently of credential issuance.

Save `access-lab-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: access-lab-reader
  namespace: access-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: access-lab-pod-reader
  namespace: access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: access-lab-reader-binding
  namespace: access-lab
subjects:
  - kind: ServiceAccount
    name: access-lab-reader
    namespace: access-lab
roleRef:
  kind: Role
  name: access-lab-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**Meaning:** only SA `access-lab/access-lab-reader` is bound to this Role for `get/list pods` in `access-lab`. The manifest creates **no** static tokens, Pods, ClusterRoleBindings, or admin privileges.

Verify before applying:

```bash
kubectl apply --dry-run=server -f access-lab-rbac.yaml
kubectl diff -f access-lab-rbac.yaml

# WRITE COMMAND, strictly in lab namespace:
kubectl apply -f access-lab-rbac.yaml
```

`kubectl diff` may exit with code 1 when expected differences are found. Server dry-run validates API/admission, without proving future runtime execution or proving access actually ceases upon binding removal.

### 10.5 Step 5 — Check Permissions Before Revocation (No Token Used)

If the caller has **policy-permitted impersonation rights** for the subject:

```bash
kubectl auth can-i list pods -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl auth can-i list secrets -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl auth can-i list pods -n default \
  --as=system:serviceaccount:access-lab:access-lab-reader
```

**Expected when no extra bindings exist:** `yes` for `list pods` in `access-lab`, `no` for `list secrets`, and `no` for listing Pods in `default`.

However, if the caller lacks `impersonate` permission, the API returns `Forbidden` because of the **caller's own permissions**, not because the target subject lacks rights. In that case:

- do not mint tokens or switch to another admin account;
- inspect Role/RoleBinding YAML and note the permission limitation to the owner;
- do not claim to have verified the SA's live permissions.

Another ClusterRoleBinding could grant broader SA permissions; run on a clean lab environment so the test stays meaningful.

### 10.6 Step 6 — Revoke the Targeted RoleBinding

This is the core point of the lab. After verifying the RoleBinding is strictly your lab resource:

```bash
# WRITE COMMAND, affects lab permissions only:
kubectl delete rolebinding access-lab-reader-binding \
  -n access-lab
```

If you hold impersonation permission, verify again:

```bash
kubectl auth can-i list pods -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl get serviceaccount access-lab-reader -n access-lab
kubectl get role access-lab-pod-reader -n access-lab
kubectl get rolebinding access-lab-reader-binding -n access-lab
```

**Expected in a minimal lab:**

- After deleting the binding, `list pods` granted by it is **gone**.
- ServiceAccount `access-lab-reader` **still exists**.
- Role `access-lab-pod-reader` **still exists**.
- Zero JWT issuance/revocation actions took place in the lab.

This illustrates **authorization revocation**, not proof that "the SA's token is invalidated." If the SA still receives permissions via another binding, requests will still succeed; inspect all permission sources.

### 10.7 Step 7 — Restore or Clean Up Lab Resources

If you want to restore the binding before concluding:

```bash
# WRITE COMMAND, strictly in lab namespace:
kubectl apply -f access-lab-rbac.yaml
```

When finished with the lab, **delete only resources you created**:

```bash
kubectl delete rolebinding access-lab-reader-binding \
  -n access-lab --ignore-not-found
kubectl delete role access-lab-pod-reader \
  -n access-lab --ignore-not-found
kubectl delete serviceaccount access-lab-reader \
  -n access-lab --ignore-not-found
```

Never delete a namespace holding others' resources. Never touch platform kubeconfigs/real credentials or delete cluster bindings not owned by the lab. With GitOps, apply changes through controlled manifest sources.

### 10.8 Lab Outcomes and Limitations

| Observation | Accurate Conclusion | Avoid Concluding |
|---|---|---|
| `kubectl config view --minify` shows current context | Client knows selected server/user alias. | Config is definitely least privilege or secret-free. |
| `kubectl auth whoami` returns username/groups | API authenticates current identity. | All permissions are approved. |
| `can-i list pods --as SA` = yes before deleting binding | Authz allows that simulated subject at check time. | A real token is minted or a workload runs that SA. |
| After deleting RoleBinding, `can-i` = no | Just-removed permission is gone with no other grants for that action. | All credentials of that SA are revoked. |
| After deleting binding, SA still exists | Identity object was not deleted. | SA still retains `list pods` from lab binding. |
| Local kubeconfig file deleted | That client can no longer read that file at that path. | API server invalidated all copied tokens/certs. |

## 11. Symptom-Based Troubleshooting

### 11.1 Common Failure Table

| Symptom | Layer to Inspect | Remediation Hint |
|---|---|---|
| `error: current-context is not set` | Client config. | `kubectl config get-contexts`; select an approved context. |
| `context was not found` | Missing context alias or wrong KUBECONFIG merge. | Check files/flags/env vars, aliases, and merge order. |
| `exec plugin: executable not found` | Missing credential helper or wrong PATH. | Verify approved plugin, version, and path. |
| Exec plugin runs yet login fails | IdP/SSO/MFA/session or cloud permissions. | Verify account/session at issuer; never paste tokens manually. |
| `401 Unauthorized` after SSO | Expired/wrong-audience/wrong-issuer token, authenticator config, wrong credential. | Token lifecycle/refresh, auth config, audits. |
| `403 Forbidden` | RBAC/other authorizer, or caller lacks impersonate right. | Username/groups, exact verb/resource/ns, bindings. |
| `x509: certificate signed by unknown authority` | Wrong API server CA or endpoint. | Verify server URL and CA trust; never use insecure flags. |
| `x509: certificate is valid for ..., not ...` | Server certificate SAN mismatches endpoint. | Fix endpoint/certificate via platform team. |
| Client certificate expired | Client credential lifetime. | Reissue cert via CA/IdP; verify role mappings. |
| Departed user still calls API successfully | Unexpired token, alternate binding/group, independent cert or cloud role. | Inventory credentials and authz across all sources; audit. |
| Kubeconfig deleted yet access persists | Copies and credential issuer remain valid. | Revoke/rotate at source, strip server permissions, scrub copies. |
| RoleBinding deleted yet `can-i` still returns yes | ClusterRoleBinding/other group/authorizer, or cache/propagation lag. | Audit all effective permissions; inspect UserInfo. |
| `kubectl config view --raw` exposed key | Secret exposure incident. | Stop sharing output; classify/rotate credentials per runbook. |
| User SSO works yet CI Pod fails | Different identities/credentials; SA/automation lacks permissions. | Check dedicated workload identity; never share user tokens with CI. |
| `system:masters` cert leaked | Ultra-privileged identity outside normal RBAC. | Control-plane/client CA incident response, network containment, audit. |
| Request timeout, no HTTP status | DNS/network/firewall/API endpoint or proxy. | Check network path; do not jump to RBAC blame. |
| Authz permits create, yet admission denies | Validation policy/PodSecurity/quota. | Read admission message; fix spec/policy with owner. |
| Edited kubeconfig yet still hits old cluster | Command ran with different `--kubeconfig`/`KUBECONFIG`, merge, or script override. | Check exact flags/env/current context of the running process. |

### 11.2 Read-Only Runbook Before Making Changes

```bash
# 1) Client context:
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify

# 2) Server identity, if supported:
kubectl auth whoami

# 3) Exact permissions:
kubectl auth can-i get pods -n access-lab
kubectl auth can-i list pods -n access-lab
kubectl auth can-i create deployments.apps -n access-lab

# 4) Bindings you are permitted to observe:
kubectl get rolebindings -n access-lab
kubectl get rolebindings -n access-lab -o yaml
kubectl get clusterrolebindings

# 5) Specific role binding metadata (substitute verified name):
kubectl describe rolebinding <approved-binding> -n access-lab
```

Not every user has permission to `get clusterrolebindings`; if lacking RBAC, ask platform for an access review. **Never elevate your own permissions just to investigate**.

### 11.3 Interpreting `kubectl auth can-i` Accurately

`kubectl auth can-i` evaluates authorization for a verb/resource/namespace combination, typically using SelfSubjectAccessReview or SubjectAccessReview when impersonating, depending on invocation and version.

- **`yes`** for `get pods` does not guarantee `list pods`.
- **`yes`** for `get pods` in `dev` does not guarantee it in `prod`.
- **`yes`** today is not permanent; bindings/IdP groups can change.
- **`no`** does not mean the token is bad; authentication may succeed while authz denies.
- With `--as`, the caller needs impersonate rights and may receive Forbidden before the target subject is evaluated.
- In environments with webhook authorizers or cloud auth mappings, results can depend on extra components; consult cluster docs.

**Do not treat `can-i --list` as proof of all effective permissions in complex setups** if an authorizer does not support full rule resolution. Verify high-risk operations explicitly and use audit reviews.

## 12. Multi-Cluster Access Design and GitOps

### 12.1 Context Names Should Be Distinct and Secret-Free

Suggested alias pattern:

```text
<team>-<environment>-<cluster>-<role>

Examples:
payments-dev-east-viewer
payments-prod-east-deployer
platform-prod-east-breakglass
```

Names are **internal conventions only**, not a mandatory Kubernetes spec. Never reuse a generic `admin` alias across 12 clusters, as that invites costly mistakes. For production, require explicit confirmation before writes or enforce controls (approvals/OPA/admission/GitOps).

### 12.2 Separating Human and CI/CD Identities

**Human operators:**

- SSO/MFA, group membership, short-lived sessions;
- task-scoped roles, avoiding long-lived admin private keys;
- access reviews on role changes and offboarding.

**Out-of-cluster CI/CD:**

- prefer federation/workload identity with short-lived credentials;
- never store kubeconfigs containing employee admin certs in pipeline secrets;
- bind deploy rights strictly to target namespaces/resources;
- maintain machine ownership and rotation/revocation independent of employee departures.

**In-cluster GitOps controllers:**

- dedicated ServiceAccount with narrowly scoped Roles/ClusterRoles;
- intentional token automounting/projection;
- never depend on an engineer's laptop kubeconfig;
- audit Git and Kubernetes API changes, managing secrets via approved tools.

### 12.3 GitOps and Rights to Alter Desired State

Git/Helm/Argo CD/Flux hold desired state; controller credentials authenticate and RBAC authorizes applying manifests. If an engineer loses `cluster-admin` yet retains merge permissions into the production deployment repo, they can **exert indirect control through the GitOps controller** unless repo/pipeline approvals block them.

Access reviews must therefore cover:

- direct Kubernetes API access;
- permissions to merge/edit manifests/Helm values;
- permissions to edit CI/CD secrets and pipelines;
- permissions to modify cloud IAM/cluster access mappings;
- permissions to retrieve vault/break-glass credentials.

Revoking `kubectl` access **does not automatically remove indirect access** via GitOps.

### 12.4 Periodic Access Reviews

A useful access review record captures:

| Attribute | Meaning |
|---|---|
| Principal/Group | Actual identity name after authentication mapping. |
| Cluster/environment | Dev/staging/prod and specific cluster. |
| Grant source | RoleBinding, ClusterRoleBinding, IdP group, cloud mapping, cert, or token. |
| Privilege | Exact verbs/resources/namespaces/subresources and indirect escalation paths. |
| Business justification | Why needed, approver, ticket/change record. |
| Expiry/next review | Revocation date, credential limits, owner. |
| Emergency privileges | Holds break-glass or CA/cert admin rights? |
| Verification | Audit-backed review/re-verification output, free of secrets. |

**Never wait for an incident before inventorying admin credentials.**

## 13. Common Pitfalls

### 13.1 "Deleting a User from Kubeconfig Revokes the User"

False. `kubectl config unset users.alias` edits a local alias only. While the IdP account/cert/token remains valid, another client can still send valid requests.

### 13.2 "Deleting a RoleBinding Locks Out the Entire Token"

False. A binding is an authorization grant. The token can still **authenticate**, only lacking the removed permission. It may also retain permissions from other bindings.

### 13.3 "Disabling the IdP Invalidates All Issued JWTs Instantly"

Not always true. Pre-signed tokens can be verified offline by the API server or authenticators until expiration; verify TTLs, refresh/session revocation, and provider mechanics.

### 13.4 "Revoking a Client Cert Only Requires Deleting Its CertificateSigningRequest"

False for already-issued certs: deleting the CSR object does not make the API server reject an unexpired certificate signed by a trusted CA. For leaked admin certs, use credential/CA trust runbooks accounting for control-plane impact.

### 13.5 "Removing the `cluster-admin` ClusterRoleBinding Blocks a `system:masters` Cert"

Not guaranteed. The special `system:masters` group has superuser semantics bypassing RBAC. Never tweak RoleBindings and declare the issue resolved.

### 13.6 "Context Namespace Prevents Acting in Other Namespaces"

False. It only sets a client-side default namespace; users with permissions can still pass `-n other`.

### 13.7 "A Tokenless Kubeconfig Is Safe to Run Immediately"

False. It may include `exec.command` running a local binary or point to private keys/credential caches. Use only verified-source kubeconfigs.

### 13.8 "Putting an Admin Kubeconfig in CI Is Convenient and Saves RBAC Setup"

Convenience never justifies putting long-lived admin credentials in CI secrets. If the pipeline leaks, attackers gain broad cluster control; use dedicated identities and least privilege.

### 13.9 "Fixing x509 Errors with `--insecure-skip-tls-verify`"

Never. Disabling TLS verification invites MITM attacks and credential theft; fix CAs/server certificates/endpoints properly.

### 13.10 "No Successful Requests in Logs Means Access Is Revoked"

Audit logging may be off/insufficient, delayed, or the credential simply hasn't been used yet during the observation window. Combine **authz/issuer checks, TTL review, and auditing** per runbook; never treat missing logs as absolute proof.

## 14. Scenario Exercises

### A. Employee Left; IT Deleted Kubeconfig on Laptop

The employee previously copied a kubeconfig with a client cert to a personal machine. The cert expires in six months.

**Question:** Is access revoked?

**Hint:** Likely not. Deleting a local file removes only one copy. Identify the cert identity, CA trust, RBAC/groups, revocation/rotation options, and audit logs—especially if privileged groups apply.

### B. OIDC User Disabled, Yet Old Token Still Works

The IdP disabled the account, yet a client continues using an access token issued earlier with several minutes left.

**Question:** Is this necessarily an RBAC bug?

**Hint:** No. Tokens can still validate offline until expiry. Check TTL/issuer/provider caches and strip RBAC/mappings when immediate lockout is needed.

### C. RoleBinding Deleted, Yet User Can Still List Secrets

The RoleBinding in namespace `app` was deleted, yet the user belongs to group `platform-admins` carrying a powerful ClusterRoleBinding.

**Question:** What must be inventoried?

**Hint:** All groups/subjects, ClusterRoleBindings, cloud role mappings, and any alternate credentials. Authorization is the union of all active grants.

### D. Kubeconfig from Email Runs an Unfamiliar Helper

A file contains only `users[].exec.command: /tmp/install-and-login.sh`, with no inline tokens.

**Question:** Is it safe to run `kubectl get pods` using that context?

**Hint:** No. `kubectl` can execute the configured binary. Verify file origin, executable/args/env, and API server before using.

### E. Switched `current-context` to Production and Ran Delete

An engineer switched contexts and forgot, later running a namespace-deletion script.

**Question:** Beyond RBAC, what measures reduce this risk?

**Hint:** Explicit `--kubeconfig`/`--context`, clear aliases, least-privilege production RBAC, approvals/GitOps/admission, checking current context before destructive commands.

### F. Private Key for `system:masters` Cert Leaked

Someone suggests deleting one ClusterRoleBinding and concluding the cert is neutralized.

**Question:** Why is this dangerous?

**Hint:** That special group bypasses RBAC in standard mechanisms. Trigger control-plane/client CA incident response, containment, and rotation via the platform team—never apply superficial fixes.

### G. CI/CD Relied on an Employee's Personal Token

When offboarding a user, GitOps pipelines stopped deploying because they used credentials tied to their personal account.

**Question:** What architecture is better?

**Hint:** Dedicated CI identity/short-lived federation, scoped RBAC, rotation, and ownership independent of humans; update secret stores and canary-test.

### H. User Sees `Forbidden` After Successful SSO Login

The user concludes "the token is broken." Audit logs show username/groups authenticated cleanly.

**Question:** Distinguish the failure layer.

**Hint:** 403 at authorization; check RoleBindings/ClusterRoleBindings, namespace/resource/verb, and group mappings. Never swap in infinite tokens.

### I. Cloud Account Locked, Yet GitOps Rights Remain

The user can no longer run `kubectl`, yet retains approval/merge rights on the production manifest repo.

**Question:** Is "revoking all production impact" complete?

**Hint:** No. Review repo/CI/CD permissions, secrets stores, and all indirect paths updating the cluster.

### J. Audit Based Solely on `kubectl auth can-i --list`

A cluster also uses a webhook authorizer; a report runs `can-i --list` once and claims full knowledge of effective permissions.

**Question:** What is missing?

**Hint:** Listed rules may not reflect every decision of external authorizers. Test specific sensitive operations and inspect provider/cloud mappings and audits.

### K. Admin Moves Kubeconfig to a New Laptop

The kubeconfig references `client-key: /home/old-user/private.key`, so it fails on the new laptop.

**Question:** Should you export the whole kubeconfig with `--flatten --raw` into Slack to transfer it?

**Hint:** No. That embeds and spreads private keys. Re-provision credentials via SSO/issuer and transfer configs over secure channels.

### L. User Lacks `impersonate` Permission

Running `kubectl auth can-i list pods --as=some-user` returns `Forbidden`.

**Question:** Can you conclude `some-user` lacks permission?

**Hint:** No. The caller was denied impersonation rights before evaluating the target subject; verify via an authorized owner or tool.

## 15. Self-Check Questions

1. Is a kubeconfig a User object residing on the Kubernetes API server?
2. What are the four core sections of a kubeconfig?
3. What does `clusters[].cluster.server` represent?
4. Does `users[].name` always match the username authenticated by the API server?
5. Does `contexts[].context.namespace` grant RBAC permissions?
6. Is `current-context` client-side state or a server-side role?
7. How do `--kubeconfig` and the `KUBECONFIG` environment variable differ?
8. When multiple kubeconfigs share duplicate aliases, why must you check merge order?
9. Why must you never use a kubeconfig containing an unfamiliar `exec.command`?
10. Why is `kubectl config view --raw` dangerous?
11. What can `kubectl config view --flatten --raw` expose?
12. Why are `0600` file permissions insufficient to protect kubeconfig against malware running as the same user?
13. Does logging into SSO successfully automatically grant `cluster-admin`?
14. How do authentication and authorization differ?
15. Which error layers do `401` and `403` typically suggest?
16. On timeouts with no HTTP status, why shouldn't you blame RBAC yet?
17. Why must RoleBinding subjects match API server UserInfo rather than kubeconfig aliases?
18. How does a RoleBinding differ from a ClusterRoleBinding in scope of impact?
19. If a RoleBinding is deleted while the user still holds a ClusterRoleBinding, do permissions remain?
20. Does running `kubectl config unset users.alias` revoke a token?
21. Does deleting a local kubeconfig revoke a CA-issued certificate?
22. Does disabling an IdP account always invalidate existing access tokens instantaneously?
23. Why do issuer, audience, and expiration matter when validating tokens?
24. For client certificates, which sensitive component must remain secret?
25. Does deleting a CSR automatically invalidate an already-signed client certificate?
26. What special risk does group `system:masters` carry?
27. Why should you never change the client CA casually during a lab?
28. When do OIDC group mappings and cloud IAM role mappings affect access?
29. How do projected SA tokens differ from legacy SA tokens?
30. Does removing a ServiceAccount's RoleBinding immediately invalidate its token?
31. Which credential copies beyond a laptop's kubeconfig must be investigated?
32. Why should CI/CD never use an employee's personal user token?
33. Which controls should protect break-glass access?
34. What information do audit events help establish?
35. Why does an absence of logged requests not strictly prove zero access occurred?
36. After revoking API rights, which GitOps/CI channels can still impact the cluster?
37. What does `kubectl auth can-i` check?
38. Does `kubectl auth can-i --as` require special permissions on the caller?
39. Why does a Role granting `get pods` not automatically grant `list pods`?
40. Why must you check dependent pipelines/workloads before rotating credentials?
41. Is a kubeconfig with only an `exec` plugin and no inline tokens completely harmless?
42. When admission rejects a request, does that mean authentication failed?
43. Why can another admin client cert leave offboarding incomplete?
44. Why keep dev/staging/prod kubeconfigs separate?
45. Which fields belong in a periodic access review record?
46. During incident response, how does containment differ from credential revocation?
47. When should you check whether `client-certificate-data` or `client-key-data` appears in output?
48. What risks arise from using `--insecure-skip-tls-verify`?
49. After deleting the lab's RoleBinding, which resources remain?
50. When can access revocation be considered sufficiently verified per procedure?

**Summary Answer Key:**

1. No; kubeconfig is client configuration. 2. `clusters`, `users`, `contexts`, `current-context`. 3. API server endpoint. 4. No, alias can differ from principal. 5. No. 6. Client state. 7. Explicit flag selects one file; env var can merge multiple files. 8. Duplicate aliases follow merge precedence. 9. Can execute arbitrary local programs. 10–11. Prints/embeds credentials, certs/private keys/tokens. 12. Malware under the same user can still read it. 13. No; RBAC/authorizers are separate. 14. Verifying identity vs. deciding action permissions. 15. Usually 401 authn, 403 authz (with proxy/config variations). 16. Network/TLS/API availability have not been ruled out. 17. RBAC matches server-resolved subjects. 18. RoleBinding scopes to a namespace; ClusterRoleBinding can grant cluster-wide scope. 19. Yes. 20–21. No; local edits only, issuer/CA still trusts credentials. 22. Not always; offline tokens remain valid until TTL. 23. Constrain issuer, recipient, and lifetime. 24. Private key proving identity possession, must stay secret. 25. Not automatically. 26. Superuser rights bypassing standard RBAC. 27. Risk of breaking the control plane. 28. Identity mappings can grant permissions via groups/roles outside direct RBAC. 29. Projected are usually short-lived/rotated/audience-scoped/bound; legacy can be long-lived. 30. No; removed permission disappears while token may still authenticate. 31. CI secrets, backups, Git history, caches, other machines, and vaults. 32. Hard to revoke/audit/offboard, large blast radius. 33. Vault, MFA, approvals, logging/auditing, rotation. 34. Requester, verb/resource/ns, timestamp, status per audit policy. 35. Auditing may be incomplete/delayed. 36. Git merges, pipeline admin, secrets managers, automation identities. 37. Authorization for a specific operation. 38. Yes, impersonate. 39. Two distinct verbs. 40. Prevent outages and uncover shared credentials. 41. No; exec plugins/credential paths remain risky. 42. No, authn/authz likely already passed. 43. Multiple credential/permission sources may exist. 44. Reduces wrong-context mistakes and shared credential leaks. 45. Principal, cluster, grant, privilege, owner, expiry, verification. 46. Containment blocks access paths; revocation invalidates credentials/permissions. 47. When assessing secret-leak risk—**never print to console**. 48. MITM/token theft. 49. SA/Role remain; RoleBinding is gone. 50. When issuer/sessions, RBAC/CA/copies, TTLs, and audit/verification are checked per risk with evidence/owner.

## Official References

- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — structure, contexts, and kubeconfig selection.
- [Kubernetes: Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/) — managing multiple clusters/users/contexts and context switching.
- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — OIDC, client certificates, webhooks, ServiceAccounts, and UserInfo.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/ClusterRoles, RoleBindings/ClusterRoleBindings, subjects, and privilege boundaries.
- [Kubernetes: Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/) — issuing/approving certs; distinguishing issuance from revoking issued certs.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity, projected tokens, and limiting long-lived tokens.
- [Kubernetes: Authentication with Bootstrap Tokens](https://kubernetes.io/docs/reference/access-authn-authz/bootstrap-tokens/) — node bootstrap tokens, distinct from normal user/SA tokens.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit config and observing requesters/requests.
- [Kubernetes: kubeconfig (v1) API](https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/) — schema for clusters/users/contexts and credential fields.
- [Kubectl: kubectl config](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/) — commands to view and modify local contexts/credential entries.
- [Kubectl: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — checking authorization and impersonation limits.
- [Kubernetes: Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege, escalation, and managing privileged subjects.

## Conclusion

**Managing kubeconfig is not the same as managing permissions and revoking access in Kubernetes.** Kubeconfig specifies only **the cluster/context and how clients fetch credentials**; the API server authenticates identities into username/groups and authorizers decide allowed actions. Deleting local kubeconfigs, deleting `users[]` aliases, removing RoleBindings, disabling IdP accounts, and rotating client CAs are **operations at completely different layers**. Effective offboarding or leak response requires knowing **issuers, TTLs, copies, RBAC/group/cloud mappings, privileged certs, and indirect GitOps/CI paths**. Prefer **SSO/MFA, short-lived credentials, least privilege, separating admin/break-glass access from daily accounts, TLS verification, auditing, and controlled rotation**. Especially for `system:masters` certs, never mistake removing RoleBindings for revocation; follow control-plane/certificate-trust runbooks and verify live access. Before any admin action, verify **right kubeconfig → right context/API server → right identity → right permissions → right object**, and when revoking, verify at the issuer and authorization layers rather than merely deleting local files.
