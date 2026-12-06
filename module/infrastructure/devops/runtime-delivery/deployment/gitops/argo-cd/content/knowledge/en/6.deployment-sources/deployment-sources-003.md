# Managing Repository Secrets and Credential Templates

Argo CD needs to read deployment sources using a system identity, independent of Git accounts on developer machines. For private repositories, connection details are managed through Kubernetes Secrets and Argo CD's corresponding configuration mechanisms.

The two common Secret types are `repository` for a specific source and `repo-creds` for a credential template applied by URL prefix. Understanding the difference clearly avoids duplicating credentials, using the wrong token, or rotating a credential without knowing which applications are affected.

This lesson belongs to the **Deployment Sources** chapter. After this lesson, you can:

- Declare repository Secrets and credential templates.
- Explain how the effective credential is selected.
- Distinguish Git authentication, TLS/SSH trust, and AppProject permissions.
- Store and provision secrets through an appropriate authoritative source.
- Test connections without printing credential contents.
- Rotate, revoke, and diagnose errors at the right layer.

## 1. Four Pieces of Information That Must Be Separated

| Component | Answers the question |
|---|---|
| Repository URL and source type | Where does Argo CD need to connect and with which tool? |
| Credential | With which identity does Argo CD authenticate to the source? |
| Server trust | How does Argo CD verify the right Git/registry server? |
| Project policy and RBAC | Is the source allowed to be used and who can manage connections? |

A valid token cannot fix an untrusted CA. A repository that connects successfully may still be disallowed by an AppProject. A personal machine able to clone does not prove the repository server has the same credentials or network path.

### Conceptual Path

~~~mermaid
flowchart LR
    App["Application: repoURL"]
    Config["Repository configuration"]
    Own{"Has own credential?"}
    Template["Select matching repo-creds"]
    Auth["Effective credential"]
    Trust["TLS CA or SSH known hosts"]
    Source["Git or deployment source"]
    App --> Config
    Config --> Own
    Own -->|"yes"| Auth
    Own -->|"no"| Template
    Template --> Auth
    Auth --> Source
    Trust --> Source
~~~

A simplified diagram of how connection inputs are resolved. Dependencies, multi-part sources, and external identity mechanisms must be evaluated based on actual configuration.

## 2. How Do Repository Secrets and repo-creds Differ?

| Attribute | Repository Secret | Credential template |
|---|---|---|
| Secret type label | `repository` | `repo-creds` |
| Purpose | Declare a specific repository | Reuse credentials for URLs with a matching prefix |
| URL field | Repository URL | URL prefix |
| Own credential | May contain one or omit it | Holds shared credentials for the selected scope |
| Impact when changing credential | Usually one specific source configuration | Potentially multiple inheriting repositories |
| Project scope | Has a project-scoped repository mechanism | Should not infer scope solely from Secret name or prefix |

Kubernetes Secret names can be chosen by the team. Labels and data fields must follow Argo CD's mechanism, rather than merely putting “repo” in the name.

Repository configuration Secrets are placed in the Argo CD administration namespace used by the instance, usually `argocd`. Do not place them in a workload namespace and assume the instance will find them automatically.

## 3. Declaring a Repository with Its Own Credential

HTTPS example:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  username: orders-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

Address, username, and token are all illustrative. Placeholders cannot be used to connect; real credentials must be provisioned via an appropriate secret management mechanism without committing plaintext versions filled with real tokens.

### Meaning of Each Part

- `metadata.namespace` is where Argo CD reads administrative configuration.
- Label `argocd.argoproj.io/secret-type: repository` identifies the configuration type.
- `type: Opaque` is the Kubernetes Secret type.
- `stringData.type: git` is the repository type used by Argo CD.
- `url` is the clone URL, not a page viewing a single file in the Git UI.
- `username/password` are the HTTPS credential fields according to the source mechanism.

The two fields named `type` belong to two different layers; do not omit one thinking they mean the same thing.

The declarative setup documentation describes repositories represented as Secrets, identifying labels, and fields per authentication mechanism. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

### Token in the Password Field

With many Git providers, an HTTPS token is used in the `password` field. The username value and token scope should follow provider guidance; do not assume an arbitrary string is always accepted by every service.

The permission typically required for reconciliation is source read access. Commit bots or image-updating tools have separate write needs and should have corresponding credential scopes.

## 4. A Repository Without Credentials to Inherit a Template

A repository can declare only:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-runtime-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
~~~

The shared credential resides in another Secret:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-git-credentials
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/
  username: orders-reader
  password: REPLACE_WITH_TEAM_READ_TOKEN
~~~

A narrow prefix expresses the intent to use the credential for a specific source scope. Check the real URLs alongside the matching rules of the version in use.

A template is not a manifest copied into each repository Secret. When resolving credentials, Argo CD can use a matching template under this mechanism's conditions.

### Do Not Add a Username Just to Look Complete

If a repository is intended to inherit a template, do not leave unintended per-repository credential fields behind. Even a wrong credential or leftover credential field can prevent the system from using the template as the administrator expects.

Verify the presence of fields using authorized administrative tools; there is no need to print token values to confirm the issue.

## 5. Template Selection Rules

According to the documentation:

1. Only a repository without its own credential, or without corresponding repository-specific configuration, is eligible to use a template.
2. The template URL must match as a prefix of the repository URL.
3. When multiple prefixes match, the longest prefix takes precedence.
4. Declaration order is not used to decide which template wins. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/)

### Scope Example

Suppose you have these templates:

~~~text
A: https://git.example.com/
B: https://git.example.com/teams/orders/
C: https://git.example.com/teams/orders/runtime-config
~~~

For the repository:

~~~text
https://git.example.com/teams/orders/runtime-config.git
~~~

If eligible to inherit and the prefixes are recognized accordingly by the system, template C is the most specific. If the repository has its own credential, you cannot conclude template C will replace that credential just because the prefix matches.

### Scenario Table

| Scenario | What to expect |
|---|---|
| No own credential, one matching prefix | That template can be used |
| No own credential, multiple matching prefixes | Longest matching prefix wins |
| Valid own credential | Uses the repository-specific credential path |
| Invalid own credential, valid template | Do not expect automatic fallback to the template |
| URL does not match prefix | Does not inherit the template under that assumption |
| HTTPS repository but only an unmatched SSH template | Must configure the matching mechanism/URL |
| Multiple overlapping templates with the same intent | Standardize to avoid operational ambiguity |

### A Prefix Is Not a Complete Git Policy

It does not replace repository permissions at the Git provider or the AppProject allowlist. Choosing a prefix also does not grant permissions that the actual token does not hold.

Examine lookalike URLs, scheme, host, path, and the normalization behavior of the actual version. Do not use “looks like the same organization” as proof that only the intended set of repositories will receive the credential.

## 6. Choosing an Appropriate Authentication Mechanism

### HTTPS Token or Service Account

Appropriate when the Git provider supports tokens scoped to read the needed sources. Document owner, expiration, allowed repository set, and replacement procedure.

Avoid using long-lived personal credentials as an unowned dependency.

### SSH Key

Structural example:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-ssh-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: ssh://git@git.example.com/teams/orders/runtime-config.git
  sshPrivateKey: |
    REPLACE_WITH_VALID_SSH_PRIVATE_KEY
~~~

This is structural only. A real key must be properly formatted and granted corresponding permissions by the Git provider.

The SSH private key authenticates the client. The SSH host key authenticates the server and is a separate part that must be configured for trust.

For non-default SSH ports, use a URL expressing the port with the appropriate syntax instead of mistaking the part after a colon in SCP format for a port.

### TLS Client Certificate

Some HTTPS sources require mTLS. In that case, credentials can use the client certificate and private key in the supported fields.

Do not confuse a client certificate with the CA used to verify the server certificate. They serve two different duties.

### GitHub App or Workload Identity

Some environments can use a GitHub App, service principal, or workload identity depending on provider and version capabilities. These choices have their own lifecycle, scope, and runtime dependencies.

You cannot convert a token configuration to workload identity simply by changing a Secret label. You must prepare trust, provider permissions, and the identity of the Argo CD component.

## 7. Separating TLS/SSH Trust from Credentials

| Issue | Component to inspect |
|---|---|
| Git rejects username/token | Credential and scope |
| Server certificate is untrusted | Appropriate CA/trust store |
| SSH host key unknown or changed | known_hosts and host verification |
| Endpoint unreachable | DNS, network, proxy, firewall |
| Wrong client certificate | Client cert/key pair and server-side permissions |

Argo CD has configurations such as `argocd-tls-certs-cm` for repository TLS trust and `argocd-ssh-known-hosts-cm` for SSH host keys in the corresponding management model.

When a CA or host key changes, verify the new data through an authoritative source before updating. Do not use a new token to fix a certificate error, and do not disable server verification to mask bad credentials.

### URL Normalization

Keep a consistent URL representation across Application, repository configuration, templates, and AppProject.

Some providers require the `.git` suffix and may return a redirect if it is missing. Argo CD has URL handling rules that should be checked against the provider, rather than inferred from a browser following a redirect successfully.

## 8. Project-Scoped Repositories

A repository Secret can use the `project` field to express scope:

~~~yaml
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  project: orders
~~~

This is a snippet for an already managed repository, not a complete Secret.

Distinguish these roles:

| Configuration | Role |
|---|---|
| `repository Secret.project` | Project scope of the connection config per the supported mechanism |
| `AppProject.sourceRepos` | Policy on which sources applications are allowed to use |
| Argo CD RBAC repositories | Who can create/edit/delete repository configurations |
| Git provider permissions | Which repositories the credential can actually read |

Project-scoped repositories support controlled self-service models. ApplicationSet cases with templated projects have specific conditions; read the feature documentation before applying the scoped mechanism. [Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters)

Do not assume `repo-creds` carries the same scope merely because the Secret name includes a project name. Object names do not automatically create permission boundaries.

## 9. Managing Secrets via the Right Authoritative Source

### Both stringData and data Are Sensitive Data

`stringData` is convenient for representing unencoded values in input manifests. `data` represents base64-encoded values. Base64 is not secure encryption.

Kubernetes Secrets must be protected via appropriate access controls and storage configuration. Putting a base64 token into Git does not solve credential exposure. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

### Viable Models

- A secret management system provisions values into the target Secret.
- Manifests are encrypted with an organization-chosen mechanism, along with key management.
- An administrative bootstrap procedure provisions the Secret and hands off a clear lifecycle.
- Workload or provider identities replace certain types of static secrets where appropriate.

If a controller creates the Secret, ensure the output object has the namespace, labels, and keys required by Argo CD.

### Do Not Put Arbitrary secretKeyRef Objects into stringData

Keys such as `password` in a repository Secret must contain values in the format Argo CD reads. You cannot replace it with a `secretKeyRef` object inside `stringData.password`.

To reference a secret store, use a controller/tool tasked with fetching the value and generating a Secret in the right schema. Similarly, a string like `${TOKEN}` in YAML is not automatically substituted with an environment variable by Argo CD just because it looks like a placeholder.

### Avoid Two Tools Writing to the Same Secret

If the Secret is managed by an external secrets controller, Helm, or GitOps, directly editing the live value may be reverted to the old source.

Before rotating, identify:

1. Where the authoritative value is stored.
2. The mechanism syncing it into Kubernetes.
3. Expected update timing.
4. Who can edit and who can read.
5. How to recover if provisioning the new value fails.

## 10. Bootstrap and Circular Dependencies

A private repository cannot supply the first credential to Argo CD if reading that very repository already requires that credential.

A designed bootstrap path is required, for example:

~~~mermaid
flowchart TD
    Initial["Install Argo CD and secret mechanism"]
    Provider["Provision Git read identity"]
    Secret["Create repository Secret or repo-creds"]
    Read["Argo CD reads management repository"]
    Manage["Reconcile long-term configuration"]
    Initial --> Provider
    Provider --> Secret
    Secret --> Read
    Read --> Manage
~~~

Document what remains outside the GitOps loop initially and what will be managed long-term afterward.

Also keep a recovery path if the Git credential expires: who has permission to update the secret source when Argo CD cannot read the repository.

You do not need to put decryption private keys or tokens in the same repository just to break the circular dependency. The identity and secrets systems must have a proper provisioning path.

## 11. Inspecting Without Printing Credentials

### CLI Inventory

~~~powershell
argocd repo list
argocd repocreds list
~~~

These commands let you view configured sources and declared prefixes according to granted permissions. Do not treat the output as sufficient proof for every path, revision, or dependency.

### Metadata-Only Kubernetes Inventory

~~~powershell
kubectl --namespace argocd get secret -l argocd.argoproj.io/secret-type=repository

kubectl --namespace argocd get secret -l argocd.argoproj.io/secret-type=repo-creds
~~~

There is no need to export `-o yaml` of every Secret into terminals, tickets, or logs just to check labels and existence.

### Intentional Connection Refresh

~~~powershell
argocd repo get https://git.example.com/teams/orders/runtime-config.git --refresh hard
~~~

For a scoped repository, add the corresponding project when needed:

~~~powershell
argocd repo get https://git.example.com/teams/orders/runtime-config.git --project orders --refresh hard
~~~

The command supports refreshing connection status to avoid looking only at stale cached results. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

### Checking Related Applications

~~~powershell
argocd app get orders-dev --show-operation
~~~

Read the source and conditions. When needing to refresh/render, follow your environment's procedure and remember that auto-sync can still act per policy if inputs produce a diff.

A successful connection is not enough to conclude that chart dependencies, submodules, or a specific revision are all valid. Check the exact path the Application uses.

## 12. Rotating Credentials Within a Controlled Scope

### Step 1: Inventory Impact

For an individual repository Secret, find Applications using that source. For a template, identify every repository that could inherit it as well as any overlapping more-specific templates.

Record both the owners and affected environments. Do not stop after finding the first Application and conclude there are no other dependencies.

### Step 2: Issue a Replacement Credential

The new credential needs an appropriate scope, expiration date, and owner. If the provider allows an overlap period, you can keep the old credential long enough to verify the new path as planned.

If the provider does not support overlap, prepare the cutover sequence and corresponding impact window.

### Step 3: Update the Secret Source

Update the secret manager, encrypted manifest, or authoritative mechanism. Wait for the output Secret to get the new version per the sync mechanism.

Do not create a new repository Secret with a duplicate URL or a template with the same prefix just to test without knowing the system's selection rules.

### Step 4: Verify the New Connection

Refresh the check from Argo CD, then verify representative Applications and required dependent sources.

Stale manifest caches can make an application still appear normal even though the new credential is wrong. You need evidence that the new access path actually works.

### Step 5: Revoke the Old Credential at the Provider

Deleting an old Secret from Kubernetes does not automatically revoke a token or SSH key issued at the Git provider. You must also terminate validity at the source side.

### Step 6: Clean Up and Document

Remove unnecessary temporary copies, update expiration/owner, and verify the next read still succeeds. Do not store the new token in the rotation record.

## 13. Diagnosing by Symptom

| Symptom | What to check first |
|---|---|
| Authentication required/401/403 | Credential validity, scope, expiration, and provider requirements |
| Template token updated but still failing | Does the repository have its own credential blocking inheritance? |
| Two lookalike repositories use different credentials | More specific prefix or different URL form |
| Repository does not appear | Namespace, label, authoritative source, or viewer permissions |
| Certificate signed by unknown authority | Repository CA trust |
| SSH host key verification failed | known_hosts and host verification |
| Permission denied publickey | SSH URL, key, deploy key permissions, and format |
| Timeout/DNS/proxy error | Network path from Argo CD, not just a laptop |
| Repo connection good but Application render fails | Path, revision, chart/base/submodule, or tool |
| Live Secret changed then reverted | Another controller/Helm/GitOps is writing to it |
| Project rejects source | Relevant AppProject/scoped repository/RBAC |
| Workload ImagePullBackOff | Node's image pull credential, not automatically the Git credential |

Provider messages may intentionally not distinguish between a nonexistent repository and a repository without permissions. Use appropriate admin access to confirm instead of trying credentials in bulk.

### Short Investigation Sequence

1. Record the real URL the Application uses.
2. Determine whether the repository has its own credential configuration.
3. If not, list matching prefixes and the most specific template.
4. Check the value source and expiration at the provider.
5. Separate authentication errors from TLS/SSH trust.
6. Check networking from the relevant Argo CD component.
7. Refresh the connection check.
8. Confirm the revision/path/dependencies used by the Application.

There is no need to print tokens to logs to walk through these steps.

## 14. Boundary with Workload Secrets

A repository Secret helps Argo CD read deployment sources. It is different from:

- `imagePullSecret` for Kubernetes to pull images.
- Database Secrets used by the application.
- Argo CD API credentials for users or automation.
- Credentials for managing target clusters.

Some environments supply secrets on the target cluster to be consumed by workloads or specialized controllers. Argo CD documentation distinguishes that from injecting secrets during manifest generation, as they carry different data scopes and caching risks. [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/)

Do not copy a Git token into an application Pod merely because both use Secret objects. Grant credentials only to the component that needs that exact permission.

## 15. Practice: Managing a Private Source

Use a dev repository and a revocable read credential within your assigned permissions.

1. Record URL, source type, project, and related Applications.
2. Choose an own credential or template and explain why.
3. Choose a sufficiently narrow prefix if using a template.
4. Prepare TLS/SSH trust.
5. Provision the Secret through a managed mechanism.
6. Verify labels, namespace, and that the configuration is recognized.
7. Refresh the connection from Argo CD.
8. Verify reading the required revision/path.
9. Rehearse a rotation using a test credential.
10. Revoke the old credential and record secret-free evidence.

Handover template:

~~~text
Repository URL:
Source type:
Project if scoped:
Related Application/environment:

Own credential or template:
Output Secret name:
URL prefix if any:
Secret provisioning source:
Owner:
Scope at provider:
Expiration and rotation schedule:

TLS/SSH trust:
Connection check result:
Checked revision/path:
Revoked credential identifier:
Recovery path:
~~~

The exercise is complete when the team can explain which credential is selected for each URL, who manages the value, and how to replace/revoke it without leaving delivery sources dependent on a secret with no clear owner.
