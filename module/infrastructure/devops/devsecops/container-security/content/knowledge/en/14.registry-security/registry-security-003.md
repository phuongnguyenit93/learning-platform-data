# Least-Privilege Repository Authorization

> **Context:** This lesson belongs to the **Protecting the Registry** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across image design, building, vulnerability scanning, SBOMs, registry distribution, Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on **authorizing access per registry repository to the exact person, workload, action, and duration required**.

**Key message:** A principal may log into a registry successfully, yet **should not hold read or write permissions for every image**. A registry distributes artifacts that run in production; overly broad `push` permissions can introduce unapproved images into deployment paths, while overly broad `delete` or administrative permissions can destroy artifacts and disrupt rollbacks. Least privilege must cover **identity + repository scope + action + environment + lifetime + verification evidence**.

> **Lab scope:** All hostnames such as `registry.example.invalid`, tokens, repositories, image digests, and accounts in the examples are simulated. Only test denied access in an authorized sandbox. Never create/modify permissions, push, delete, or overwrite tags on production images for testing.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain how **authentication** differs from **authorization** and why a successful login does not imply access to every repository.
2. Read the Docker Registry HTTP API v2/Bearer token flow, including `realm`, `service`, and `scope=repository:<name>:pull,push`.
3. Build a permission matrix for **read/pull, write/push, retag/promote, delete, and policy/admin** across developers, CI, signers, scanners, deployers, and administrators.
4. Design boundaries across **dev/staging/prod, team/project, and registry/repository** without wildcards or overly broad shared credentials.
5. Use robot/service identities, short-lived credentials, and workload/OIDC identity federation where appropriate, separating CI builds from promotion.
6. Distinguish Kubernetes RBAC, ServiceAccounts, `imagePullSecrets`, and registry permissions; test pulls on uncached nodes.
7. Explain the impact of `push` permissions on tag overwrites, image signature/SBOM OCI artifacts, cross-repository blob mounts, and supply-chain trust.
8. Evaluate permissions against policy, audit logs, rotation/revocation, token exposure response, and test **both allowed actions and actions that must be denied**.
9. Design runbooks for permission provisioning, periodic reviews, time-bound exceptions, and CI/promotion verification.

## 2. Real-World Scenario: One CI Token Can Write to Production

The `orders-api` development team maintains two repositories:

~~~text
registry.example.invalid/dev/orders-api
registry.example.invalid/prod/orders-api
~~~

The CI workflow for every pull request uses a single shared robot token named `ci-global` with `pull,push,delete` permissions on both repositories. When an untrusted branch runs a malicious build script, the script can use that token to push a new manifest onto the `prod/orders-api:stable` tag (if the registry allows overwrites).

**What went wrong?**

- Permission to create dev artifacts was **combined with permission to release to production**.
- Shared credentials obscure which workflow/commit performed an operation.
- Long-lived tokens with `delete` rights expand impact when leaked.
- Using the mutable tag `stable` without tag immutability or admission verification amplifies the risk.
- Untrusted CI branches gained access to a principal capable of altering production-level content.

**Desired design:**

~~~text
Developer read-only    --> dev/orders-api:pull
CI build trusted       --> dev/orders-api:pull,push
Security scanner       --> dev/*, prod/*:pull (scoped)
Release promotion bot  --> dev/orders-api:pull + prod/orders-api:push
Production runtime     --> prod/orders-api:pull
Registry admin         --> manages policies via a separate workflow
~~~

This matrix is illustrative only. Different registries enforce permissions by project/repository/path/IAM role differently; verify exact semantics, especially whether `push` implies `pull`, tag overwrite behavior, and administrative rights.

## 3. Threat Model for Repository Permissions

### 3.1. Assets to Protect

| Asset | Risk if Misconfigured |
|---|---|
| Image manifests/index, tags, digests | Introducing counterfeit artifacts, shifting tags to different digests |
| OCI layer blobs and configurations | Leaking internal code, binaries, metadata, or mistakenly packaged sensitive data |
| SBOMs, provenance, signatures, attestations | Modifying/deleting/forging metadata or hiding missing evidence |
| Private repositories | Unauthorized access to distribution sources and unreleased package versions |
| Registry tokens/robot secrets | Lateral movement, pushing/pulling under legitimate identities |
| Registry policies and project memberships | Escalating permissions for attackers or out-of-scope groups |
| Retention/GC/quarantine | Destroying rollback versions and investigative evidence |
| Audit logs | Inability to prove who pushed/pulled/deleted or changed permissions |

### 3.2. Actors and Threats to Consider

- A developer who only needs to pull images for debugging is granted push permission to production.
- A CI runner executing untrusted pull requests is injected with release credentials.
- A release workflow is compromised and its promotion credentials are abused.
- A Kubernetes ServiceAccount or node credential is compromised, allowing pulls of private images beyond operational need.
- A scanner holds pull access across the entire registry, exposing confidential inventory in logs/reports.
- An administrator can modify role bindings, delete repositories, or disable immutable tag policies.
- Registry tokens leak in `~/.docker/config.json`, CI logs, artifacts, or chat.
- Credentials remain active after staff departures, pipeline deprecation, or project retirement.

### 3.3. Key Trust Boundaries

~~~mermaid
flowchart LR
    D["Developer workstation"] --> R["Dev repository"]
    C["Trusted CI build"] --> R
    S["Security scanner read-only"] -. "Pull/read" .-> R
    S -. "Pull/read" .-> P["Prod repository"]
    R --> M["Promotion actor, verified artifact"]
    M --> P
    K["Production kubelet / credential provider"] -. "Pull only" .-> P
    A["Registry policy administrator"] -. "Policy changes only when approved" .-> P
~~~

A principal can be compromised at any boundary. If the same token holds permissions across both dev and prod, that boundary fails when the token leaks.

## 4. Authentication vs. Authorization

**Authentication:** Verifies who the client is—such as a developer SSO principal, robot account, workload identity, or token service.

**Authorization:** Checks which **actions on which resources** that principal may perform. A client that authenticates successfully can receive `403 Forbidden` when attempting to push to an unauthorized repository.

**Audit/accountability:** Records identity, request/action, resource, timestamp, and outcome for investigation rather than merely logging "logged in".

| Question | Control Layer |
|---|---|
| Who is this client? | SSO/OIDC, service principal, robot credential, IAM |
| Which repositories may this client pull? | Repo/project policy or registry token scope |
| May this client write new tags? | Push permission, tag policy, and release workflow |
| May this client delete manifests? | Separate delete/admin policy per product |
| Does the credential live too long? | Token TTL, rotation, revocation, JIT issuance |
| Who changed a policy or pushed a manifest? | Audit logs, event correlation, approvals |
| Is the pulled image safe? | Signature/provenance verification, SBOM/vulnerability gate, admission; **distinct from** repo RBAC |

### 4.1. Registry Login Does Not Prove an Artifact Is Trustworthy

Even when a caller has valid `pull` permission, the image may be vulnerable, pushed outside proper workflow, or unsigned. Registry authentication/authorization only governs **who can read or write**; supply-chain controls such as digest pinning, signature verification, provenance, SBOMs, and admission policies remain necessary.

### 4.2. HTTPS/mTLS Does Not Replace Repository RBAC

TLS encrypts the channel; mTLS can prove client identity in certain deployments. Still, you **must have policies mapping identities to repository/action permissions**. Never allow every client holding a certificate under a shared CA to push across the entire registry automatically.

## 5. Docker Registry API v2 Bearer Token Flow

Registry HTTP API v2 commonly uses **Bearer token authentication** with an authorization service. Typical model:

~~~mermaid
sequenceDiagram
    participant C as Docker/OCI client
    participant R as Registry
    participant T as Token service
    C->>R: GET /v2/team/orders-api/manifests/stable
    R-->>C: 401 + WWW-Authenticate: Bearer realm/service/scope
    C->>T: Request token + identity + requested scope
    T-->>C: Signed token with granted actions and expiry
    C->>R: Retry GET + Authorization: Bearer token
    R->>R: Verify signature/audience/expiry/scope
    R-->>C: 200 manifest OR deny
~~~

**Note:** An initial 401 issuing a challenge can be **normal**, not an incident, when the Docker client subsequently completes the token exchange successfully.

### 5.1. Redacted Challenge Example

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/orders-api:pull"
~~~

The registry specifies the token service `realm`, target audience/service, and the scope required by the operation. The token service verifies identity and policy and may grant **fewer** permissions than requested by the client. The registry must enforce the permissions actually granted.

### 5.2. Reading Repository Scopes

~~~text
repository:team/orders-api:pull
repository:team/orders-api:pull,push
repository:prod/orders-api:pull
~~~

- `repository`: Resource type in the token scope.
- `team/orders-api`: Repository name/path per registry rules.
- `pull`: Permission to read manifests/layers within scope.
- `push`: Permission to upload/write manifests/blobs within scope.

**Do not assume `repository:...:pull,push` is the native IAM role syntax of every cloud provider.** This is the scope expression common in Docker Distribution token auth; backend authorization and action names vary across registries/vendors.

### 5.3. Important Token Claims

A registry token may carry issuer (`iss`), audience (`aud`), expiry (`exp`), subject (`sub`), permissions/access list, and a signature; **exact claims depend on the token service**. The recipient must verify the signature, audience, lifetime, resource/action, and trusted issuer.

Never trust headers/claims simply because they can be Base64-decoded. Never disable signature verification to fix a `401` error.

### 5.4. The Token Service Grants "Maximum Allowed by Policy", Not Client Requests

Suppose a client requests:

~~~text
scope=repository:prod/orders-api:pull,push
~~~

but the principal only holds `pull`. The token service may issue a `pull`-only token, and the push request still gets denied. A client **cannot escalate permissions** by editing the `scope` parameter when the registry/token service enforces authorization properly.

### 5.5. Authentication at Token Service vs. Authorization at Registry

Independent checkpoints:

1. The client holds valid credentials to request a token.
2. The token service maps the principal and policy to granted actions.
3. The registry verifies the token's issuer/audience/scope/expiry.
4. Every repository API request is checked for the required action.
5. Logs/audits link principal, repository, operation, and outcome.

Systems do not always run a separate token service; cloud/private registries may implement equivalents via native IAM/APIs. **Keep the principle consistent and verify vendor-specific enforcement.**

## 6. Least-Privilege Permission Breakdown

### 6.1. Separating Permissions by Action

| Permission | Common Operations | Who Should Have It |
|---|---|---|
| **Pull/read** | Read manifests, indexes, configs, blobs/SBOMs if permitted | Runtime, developers with need, scanners |
| **Push/write** | Upload blobs, write manifests/tags or OCI artifacts | Trusted CI, scoped promotion/signing workflows |
| **Tag overwrite/retag** | Point an existing tag to another digest | Approved release automation, if registry permits |
| **Delete** | Delete manifests/tags/artifacts per registry semantics | Approved retention operators, not all CI |
| **Policy/membership admin** | Grant/revoke roles, change public visibility, retention | Registry administrators under change control |
| **Registry/global admin** | System-wide config, identity/token service, GC | Very restricted platform team using dedicated privileged accounts |

**Important:** `pull` and `push` are standard actions in the token model; `delete`, `retag`, and `admin` are not universal scope strings identically supported by every registry. Some registries allow anyone with `push` to overwrite tags unless immutability is enabled; others provide distinct actions for artifact signing, scanning, replication, or project administration. Build your matrix **on the real capabilities/permissions of the product in use**.

### 6.2. Reference RBAC Matrix

| Principal | Dev/orders-api | Staging/orders-api | Prod/orders-api | Registry Policy |
|---|---|---|---|---|
| Project developer | Pull | Pull if assigned | Pull if needed for support | No |
| Untrusted PR workflow | No prod secrets; output to sandbox | No | No | No |
| Trusted build CI | Pull/Push | No by default | No | No |
| Test/evaluation CI | Pull | Pull approved candidates | No | No |
| Promotion bot | Pull | Pull/Push per workflow | Push per allowlist | No |
| Production runtime | No | No | Pull | No |
| Security scanner | Pull repos in scope | Pull | Pull | No |
| Artifact signer/SBOM publisher | Read/Write attachments per policy | Per scope | Write OCI artifacts when permitted | No |
| Retention operator | Delete only within scope/approval | Similar | Separate special approval | No or narrow scope |
| Registry policy admin | As needed for audited support | As needed | As needed | Yes, separate identity |

This table is an **example policy**, not an automatic grant. If a registry does not separate OCI referrer publishing from tag pushing, mitigate the broad `push` permission via workflow isolation, immutability, signing trust, and auditing.

### 6.3. Apply Need-to-Know to Read Access

Many teams focus exclusively on blocking unauthorized pushes, yet **pull** is sensitive as well:

- Private images may contain compiled source code, proprietary binaries, dependency versions, and metadata.
- If a credential was previously baked into a layer, pulling allows extraction—rotate the secret and rebuild, rather than only patching RBAC.
- Scanners only need to pull repositories within their assigned security scope; not every employee needs pull access to every artifact.
- Runtimes only need images actually deployed, not the entire registry.

## 7. Designing Repository, Project, and Environment Boundaries

### 7.1. Two Common Organization Patterns

~~~text
# Organized by project/environment path.
registry.example.invalid/team-a/dev/orders-api
registry.example.invalid/team-a/prod/orders-api
registry.example.invalid/team-b/prod/billing-api

# Or separated by registry/account/project per trust tier.
dev-registry.example.invalid/team-a/orders-api
prod-registry.example.invalid/team-a/orders-api
~~~

No single naming convention fits all systems: cloud registries may apply IAM at repository/resource level, while Harbor/Artifactory/Distribution use distinct project/namespace models. What matters is that **policies genuinely block cross-team and cross-environment access**, not merely having `prod` in the path name.

### 7.2. Never Treat a Prefix as a Security Boundary Under Broad Wildcards

A role granting `team-a/*` can encompass `team-a/prod/*`. If a "CI builder" role can push across that entire prefix, naming a subdirectory `prod` **provides no protection**. Test denied push operations against prod using the CI principal in a sandbox.

### 7.3. Consider Separate Registries/Accounts for Production

Project/repository separation suffices when backend IAM and operational governance genuinely support least privilege. For teams with strict compliance requirements, multi-tenant environments, or high supply-chain risk, separate accounts/registries for production may be warranted to limit the blast radius of dev admins/tokens.

**However:** Even with separate registries, if the same identity holds admin rights over both, the trust boundary remains weak. Separate credentials, policies, release approvals, and audits.

### 7.4. Establish Clear Ownership

Every repository needs metadata:

~~~yaml
# Example catalog; not a configuration API for a specific registry.
repository: registry.example.invalid/team-a/prod/orders-api
ownerTeam: orders-platform
environment: production
intendedUse: runtime
allowedPushPrincipals:
  - release-promoter-orders
allowedPullPrincipals:
  - runtime-orders-prod
  - scanner-prod-approved
tagImmutabilityRequired: true
deleteRequiresApproval: true
accessReviewCadence: quarterly
~~~

`allowedPushPrincipals` expresses **policy intent**; map it to actual permissions and test it rather than treating catalog YAML as self-enforcing.

## 8. Granting Principles and Lifetimes

### 8.1. Mental Formula

~~~text
Allowed = identity
          AND repository/resource
          AND action
          AND environment/workload context
          AND valid time/credential
          AND approved policy conditions
~~~

Some registries only enforce identity/repository/action without conditions on branch, commit, or environment. In those cases, add CI OIDC trust, job isolation, release approvals, and admission/signature verification; **never document a condition in policy and pretend the registry enforces it**.

### 8.2. Never Reuse One Credential Across Purposes

| Principal | Recommended Scope | Lifetime | What to Test |
|---|---|---|---|
| Personal developer | Pull assigned repos | Session/SSO-bound | Cannot push/delete prod |
| CI build bot | Pull/Push exact dev repo in trusted workflow | Job-scoped/short-lived when possible | Cannot pull/push other teams' repos |
| Untrusted PR | Receives no production credentials | Sandbox job only | Fork PR does not inherit secrets |
| Release bot | Pull source, push allowlisted prod destination | Approval-scoped, short-lived | No admin/delete |
| Runtime credential | Pull exact deployed image repo | Rotating/federated where supported | No push/delete |
| Scanner | Pull in-scope repositories | Short-lived, quota-limited | Cannot write manifests or alter policies |
| Emergency operator | Minimum permissions for recovery | Just-in-time + expiry | Audited, reviewed, revoked post-incident |

**Caution:** Some push/copy commands require read permission on the source and write permission on the destination. Never grant registry-wide `push` just "to make the command work"; determine the exact API operations first.

## 9. Separating CI Builds, Signing, and Production Releases

### 9.1. Why Developers/CI Should Not Push Directly to Production

CI builds execute package installation, code generation, test scripts, and tasks driven by the source repository. On pull requests from untrusted sources, these steps can run contributor-supplied code. If the runner holds `prod-push-token`, that code can steal the token or call the registry API directly.

**Safer design:** CI builds only write images to a **narrowly scoped staging/dev repository**. An independent promotion workflow runs after scans, tests, SBOM/provenance/signatures, and approval policies pass; only the promotion workflow holds permission to **write to the production repository**.

~~~mermaid
flowchart TD
    A["Source PR + checks"] --> B["Isolated build CI: push dev only"]
    B --> C["Digest A + SBOM + scan + provenance"]
    C --> G{"Release policy and approval"}
    G -->|"Reject"| X["No prod push"]
    G -->|"Approve"| P["Trusted promotion principal"]
    P --> Q["Read dev digest A"]
    Q --> R["Copy/promote to prod by digest"]
    R --> V["Verify destination digest, attachments, signature"]
    V --> D["Deployment pipeline: pull-only identity"]
~~~

### 9.2. Permissions per Workflow

| Workflow | Source Repository | Destination Repository | Required Scope |
|---|---|---|---|
| Untrusted PR test | Needs no private release artifacts unless sandboxed | Ephemeral sandbox if any | Receives no prod credentials |
| Trusted main build | `dev/orders-api` | `dev/orders-api` | Read needed bases/sources, push dev artifacts |
| Container vulnerability scan | `dev/orders-api` and in-scope repos | None | Pull/read |
| SBOM/provenance generation | Built artifact | Approved artifact store/OCI attachments | Read + write metadata per registry support |
| Promotion | `dev/orders-api` | `prod/orders-api` | Pull source, push dest; no delete/policy admin |
| Kubernetes production deploy | `prod/orders-api` | None | Pull-only via runtime/node identity |

### 9.3. A Workflow "with Approval" Sharing Credentials Remains Risky

If build and promotion run on the same host/runner workspace with persistent credentials, an approval gate at the end of the pipeline **does not necessarily protect the secret** from scripts in earlier steps. Separate execution identities, runner trust domains, networks, and token issuance timing:

1. The build receives no production token.
2. Expire/revoke build job permissions once the build finishes.
3. Start a new release job targeting the approved immutable artifact digest.
4. Only that release job obtains a short-lived production-scoped credential.
5. Promotion verifies digests/attestations and writes audit logs.

## 10. Robot Accounts, Service Principals, and Short-Lived Tokens

### 10.1. Dedicated Identities per Workload

Avoid using `root-registry` or an employee's account as a CI bot. Name identities by function:

~~~text
robot-orders-build-dev
robot-orders-promote-prod
robot-orders-prod-pull
robot-security-scanner-prod
robot-registry-retention
~~~

**Naming does not create security**: attach real roles/policies, isolate secrets, and verify scopes. A robot account granted organization-wide permissions for convenience remains over-privileged even if named `-dev`.

### 10.2. Prefer Short-Lived Tokens and Workload Federation Where Supported

A preferred flow when supported by the platform:

~~~mermaid
sequenceDiagram
    participant CI as Trusted release job
    participant ID as Identity provider
    participant EX as Registry/cloud token exchange
    participant REG as Production registry
    CI->>ID: Obtain job-bound OIDC identity token
    CI->>EX: Exchange identity token
    EX->>EX: Validate issuer, audience, subject, ref/environment
    EX-->>CI: Short-lived registry credential
    CI->>REG: Push allowlisted repo digest
    REG-->>CI: Authorized result + audit
~~~

**Critical condition:** The token exchange service must validate `issuer`, `audience`, repository/workflow identity, trusted ref/environment, and required claims; never accept "any OIDC token from the CI provider". Registries may not support OIDC natively, requiring an IAM/service broker or cloud integration.

### 10.3. When Long-Lived Robot Tokens Are Unavoidable

- Restrict to exact repositories/actions with the shortest system-supported TTL.
- Store in a secret manager/CI protected secret store, injected only in trusted jobs.
- Never share one token across build, scanner, release, and production pull.
- Maintain an owner, expiry/rotation schedule, last-used audit, and emergency revocation path.
- During rotation, verify all consumers have switched before revoking the old credential.
- Never place credentials in build args, Dockerfile `ENV`, image layers, or artifacts.

### 10.4. Risks of Overly Broad Tokens

A token with `read/write/delete` across all repos can:

- Exfiltrate proprietary images.
- Overwrite mutable tags (if permitted).
- Push malicious artifacts and inject them into deployments if policies are weak.
- Delete manifests, causing outages and breaking rollbacks.
- Obscure accountability because audits only show one shared bot.

Granting an "admin role to make it work" must be treated as a serious risk-posture change, not a minor technical fix.

## 11. Docker CLI Credentials and Runner Protection

### 11.1. Safer Login Input

Example on a sandbox Linux runner where the token is provisioned at runtime in a secret file **by CI**, without echoing to logs:

~~~bash
# Run only in an authorized CI/lab environment.
# Token file is read-only and never committed to the repository.
docker login registry.example.invalid \
  --username robot-orders-build-dev \
  --password-stdin < /run/secrets/registry-write-token
~~~

`--password-stdin` avoids placing passwords in command-line arguments, but **does not guarantee the token won't leak** via the source file, runner, credential store, or CI logs. Runner isolation and credential cleanup are still required.

### 11.2. Docker Client Credential Store

Docker CLI uses a configuration directory (usually `~/.docker` or `DOCKER_CONFIG`). Depending on configuration, `config.json` may store `auth` simply Base64-encoded—**Base64 is not encryption**. Use an OS- and organization-supported credential helper/store; never put `config.json` into artifacts, caches, or repositories.

**Operational recommendations:**

- Isolate `DOCKER_CONFIG` per job/identity rather than sharing a CI home directory.
- Runner/container environments must never share credential files across PR and release jobs.
- Short-lived tokens limit damage if stolen.
- Clear/revoke credentials after jobs; `docker logout` only clears client-side credentials and does not necessarily revoke tokens at the issuer.
- Restrict filesystem permissions and debug/exec access on runners.

### 11.3. Why Is the Docker Socket Dangerous Too?

A CI job able to control the Docker daemon via the host socket can exert broad control over the host/runner; proper registry authorization alone cannot prevent a job from reading secret files on the runner or abusing mounts. Prefer builder isolation, appropriate rootless/sandboxing, and restricting socket access by trust level.

### 11.4. Never Log Headers or Credentials

When debugging auth errors:

- Never print `Authorization: Bearer <token>` or Basic credentials.
- Redact registry auth responses if they include sensitive data.
- Never enable raw HTTP tracing in public CI logs.
- Never paste `docker login` outputs/configs into tickets.
- Log request IDs, principal IDs, repo names, actions, statuses, and timestamps instead.

## 12. Kubernetes: `imagePullSecrets` and Registry Authorization

### 12.1. ServiceAccounts and RBAC Do Not Grant Registry Permissions

Kubernetes RBAC controls **access to the Kubernetes API**. Registry pull authorization is a **separate permission system**. When a Pod needs a private image, kubelet/container runtime uses appropriate credentials from:

- `imagePullSecrets` in the Pod spec.
- `imagePullSecrets` attached to the Pod's ServiceAccount.
- A kubelet credential provider or cloud/workload/node identity integration depending on platform.
- Managed runtime/node configuration (whose scope and trust boundaries must be evaluated).

A Kubernetes ServiceAccount with `get Pods` permission **does not automatically** gain `pull` access to private repositories. Conversely, a Pod holding a pull-only registry credential **does not automatically** gain Kubernetes API permissions.

### 12.2. Reference Pod Manifest (No Real Secrets)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-lab
  namespace: demo
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-prod-registry-pull
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/prod/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        readOnlyRootFilesystem: true
~~~

This manifest **cannot be deployed verbatim**: the digest placeholder is invalid, and image/app settings may be incomplete. Secret `orders-prod-registry-pull` (typically type `kubernetes.io/dockerconfigjson` when using this mechanism) must be provisioned **in the same namespace** under approved permissions. Never commit raw `.dockerconfigjson` credentials to Git.

### 12.3. Pull Secret Namespaces

A Pod can only reference `imagePullSecrets` from its own namespace per Kubernetes semantics. Copying a single global admin pull secret into every namespace widens blast radius and complicates rotation. Provision read-only credentials scoped to **in-scope repositories** per workload/team and enforce proper namespace RBAC.

### 12.4. Pull-Only Identities Should Never Push

A kubelet only needs to fetch production images. In sandbox testing:

| Scenario | Expectation |
|---|---|
| Kubelet/runtime pulls approved `prod/orders-api` | Succeeds |
| Same credential pulls out-of-scope `prod/billing-api` | Denied (unless policy intentionally covers multiple repos) |
| Same credential pushes `prod/orders-api` | Denied |
| Same credential deletes an image | Denied |
| Credential expires or is revoked | Subsequent requests needing auth are denied per runtime/cache behavior |

**Never test real pushes/deletes in production**; use API permission inspectors, token scope inspection, or dedicated sandbox test repositories for negative tests.

### 12.5. Note on Images Already Cached on Nodes

A Pod can start using an image already present on the node depending on `imagePullPolicy` and runtime. Thus, a revoked pull secret **will not necessarily stop running Pods immediately**, nor will testing on a cached node reflect updated pull authorization. When testing pull permissions:

1. Use a unique test image digest/tag and an uncached sandbox node/runner.
2. Distinguish `IfNotPresent`, `Always`, and runtime/kubelet policies.
3. Inspect kubelet events, registry access logs, and the exact identity used.
4. Never wipe image caches on production nodes just to prove an auth failure.

## 13. Image Signatures, SBOMs, and OCI Artifacts Also Need Proper Write Permissions

### 13.1. Security Metadata Is Not Free

A secure release may attach to an image digest:

~~~text
prod/orders-api@sha256:<digest>
  ├── image manifest/index/layers
  ├── SBOM (SPDX/CycloneDX)
  ├── provenance attestation
  ├── signature
  └── vulnerability assessment reference
~~~

When storing signatures, SBOMs, or attestations as OCI artifacts/referrers, the publisher may need permission to **write artifacts** into the corresponding repository or namespace. Some registries do not distinguish "write referrer" from "write image manifest/tag" at the permission level; signers may require broader `push` rights than expected if the architecture does not separate them.

### 13.2. If the Registry Does Not Support Dedicated Referrer Permissions

Risk mitigations:

- Separate the signer from CI builds and run it only after policy approval.
- Use short-lived tokens scoped to a single release repository.
- Use tag immutability/retention or manifest protections where supported by the product.
- Keep audit logs and verify subject digests/attachments.
- Configure image/admission policies to trust only approved signer identities.
- Where feasible, separate artifact/signature storage per supported registry mechanisms.

**Never assume every registry provides a `push-sbom-only` permission.** This capability is vendor-dependent.

### 13.3. Signatures Do Not Replace Repository Permissions

A validly signed image can still contain CVEs or be signed by the wrong identity under an overly broad trust policy. Conversely, someone with push permission is not automatically trusted to cut a release. Combine:

1. Least-privilege registry write identities.
2. Builder provenance and SBOM/scanning.
3. Signer identities trusted by policy with signatures on the exact subject digest.
4. Admission verification at deployment.
5. Post-release runtime inventory and monitoring.

## 14. Cross-Repository Blob Mounts, Image Copying, and Promotion

### 14.1. Why Can Copying an Image Require Two Scopes?

The Registry API supports **cross-repository blob mounting** in some implementations to reuse layer blobs without re-uploading. Such an operation may require **pull on the source repository and push on the destination repository**. If permissions are insufficient or the registry lacks mount support, the client may fall back to re-uploading blobs when authorized with the data.

**Never fix errors using `registry:*:pull,push`.** Identify the exact source/destination and needed actions, then grant scoped permissions to the promotion principal.

### 14.2. Digest-Based Promotion Actor

~~~text
Source:      dev/orders-api@sha256:<digest-A>
Destination: prod/orders-api:<approved-release-tag>
Principal:   robot-orders-promote-prod
Allow:       dev/orders-api:pull
             prod/orders-api:push (and pull if required by tooling)
Deny:        prod/billing-api:push
             prod/orders-api:delete/admin
Evidence:    approval, source digest, target digest, signatures, logs
~~~

Use approved OCI copy/promotion tooling, verify the destination digest, and verify all required attestations/signatures exist or are re-issued for the exact subject. When media type/compression/manifest changes alter the destination digest, **never carry old signature conclusions over to the new digest automatically**.

### 14.3. Push Permission Can Indirectly Permit Tag Overwrites

In many registries, if a principal can write manifests by tag and immutability is off, it can alter what `stable` points to. Separating dev/prod is therefore only one layer; production also requires:

- Immutable/release tags or overwrite protections per product.
- Digest pinning for workloads.
- Signatures/provenance and admission trust policies.
- Auditing every push/tag mutation.
- Independent promotion actors and approvals.

Never treat a tag as immutable proof that an image has not changed.

## 15. Provider-Specific RBAC and IAM: Avoid Copying Policies Across Models

| Platform / Pattern | Typical Permission Units | What to Verify |
|---|---|---|
| Docker Distribution token auth | Resource scopes and actions `repository:name:pull,push` | Token issuer, realm, policy backend, read/write scopes |
| Harbor | Projects/roles, robot account permissions | Private projects, repository scopes, push/pull, tag immutability, and delete privileges |
| Amazon ECR | IAM/resource policies and ECR actions | Repo ARNs, auth token flow, pull/push permissions, cross-account |
| Google Artifact Registry | IAM roles on repositories/projects | Repository-level reader/writer/owner and service identities |
| Azure Container Registry | Registry roles and repo-scope/ABAC per mode | Role assignment scopes, repository conditions, token scope maps if used |
| GitHub Container Registry | Package/repository/org visibility and permissions | Package read/write/delete, inheritance, workflow token scopes |
| Artifactory/Nexus/others | Repository/project permission targets/roles | Pull/deploy/write/delete/overwrite and virtual/remote repositories |

**This is an orientation table, not live vendor configuration documentation.** Permission names, default role inheritance, fine-grained scope support, and APIs can change. Before granting access, check your running version's official documentation and run negative tests against the actual product.

### 15.1. ECR Requires Understanding Two Layers

In Amazon ECR Private, obtaining a registry authorization token (`ecr:GetAuthorizationToken`) has distinct IAM semantics from repository pull/push APIs; you cannot infer from "retrieved auth token" alone that the principal can push to every repository. Image/repository operations remain governed by IAM/resource policies.

When debugging:

1. Verify principal/token issuance.
2. Verify exact actions required for pull/push.
3. Inspect repository ARNs, accounts, regions, and cross-account policies.
4. Never grant `ecr:*` on `*` to fix a single pull error.

### 15.2. Harbor Project Membership and Robot Identities

A project may contain multiple repositories; granting a robot project-wide permissions may exceed a single application's needs. Check whether your deployed Harbor version supports repository-level granularity; if not, separate projects or apply appropriate workflow protections. When tag immutability policies are enabled, test both pushing new tags and overwriting existing tags in a sandbox.

### 15.3. Cloud IAM Admin Is Not a Runtime Identity

A platform operator holding an account/project admin IAM role should never reuse that role as a kubelet image pull or CI build credential. Least privilege demands dedicated identities for machine consumers and keeping administrative rights out of application pipelines.

## 16. Delete Permissions, Retention, Immutability, and Recovery

### 16.1. Delete Is a High-Impact Permission

Deleting tags, manifests, or OCI artifacts can make images unpullable, break rollbacks, and destroy forensic evidence. Deletion semantics vary by registry: some mark artifacts for removal, GC reclaims blobs later, and retention/immutability rules protect objects.

**Principle:** Ordinary developers and CI jobs do not need production delete rights. Put retention operations under a dedicated repository-scoped identity with approvals and dry-run/reporting where supported.

### 16.2. Tag Immutability and Content-Addressing

An OCI digest represents artifact bytes; mutating a tag reference can swap digests without changing the tag name. Tag immutability reduces the risk of overwriting approved references. However, it does not automatically:

- Prevent manifest deletion if delete permissions/policies still allow it.
- Prove an image is vulnerability-free.
- Protect registry read access.
- Guarantee every workload pins digests.

### 16.3. Quarantine Instead of Immediate Deletion

When an image is suspected malicious:

1. Block **new promotions/deployments** via policy.
2. Mark it quarantined and notify the owner.
3. Inventory all running workloads.
4. Preserve manifests, digests, logs, signatures/SBOMs/provenance per incident policy.
5. Decide deletion/retirement only after impact mitigation and evidence capture.

Never use registry delete permissions to automatically "remediate" all CVEs; it does not update running workloads and can break rollbacks/forensics.

## 17. Auditing and Reviewing Repository Permissions

### 17.1. Events to Record

A well-governed registry needs audits of critical operations:

| Event | What to Record | Investigative Question |
|---|---|---|
| Login/token issuance | Principal, audience, timestamp, TTL, result | Which identity received a token? |
| Pull manifests/layers | Repository, tag/digest, principal, source context | Who fetched private images and when? |
| Push manifests/layers | Repository, target tag/digest, actor, workflow/build ID | Which workflow produced the artifact? |
| Tag overwrite | Tag, old/new digest, principal, approval | Who pointed a production tag to different bytes? |
| Delete/retention/GC | Repository, artifact ID, operator, policy, approval | Were rollback/forensic artifacts lost? |
| Role binding/membership | Principal, old/new role, scope, approver | Who expanded permissions and why? |
| Robot create/revoke/rotate | Owner, scope, expiry, rotation event | Are old tokens still usable? |
| Registry visibility change | Private/public before/after | Was a repository exposed publicly without authorization? |
| Signature/SBOM push | Subject digest, signer/publisher identity, artifact | Who published security metadata? |
| Authentication failures | Principal if known, repo, action, status, request ID | Is someone probing permissions or using leaked tokens? |

**Never log** raw bearer tokens, client secrets, registry passwords, or full Docker configs. Logs may store a safely designed token identifier/one-way hash (never hash low-entropy/weak tokens), not the credential value itself.

### 17.2. Link Machine Activity to Workflows/Sources

A single shared `release-prod` robot principal across an enterprise makes it hard to tell who pushed. When auditing:

~~~text
principal       = robot-orders-promote-prod
repository      = prod/orders-api
operation       = manifest-push
target_tag      = 2.4.1
target_digest   = sha256:<target-digest>
ci_workflow     = release-approved
ci_run_id       = <run-id>
source_commit   = <commit-sha>
approval_id     = <change-ticket>
timestamp       = <RFC3339>
request_id      = <registry-request-id>
~~~

This is an **internal audit schema**, not the default output of every registry. If a registry records only the principal, correlate with CI/CD run logs/provenance and authenticated token issuance audits.

### 17.3. Scheduled and Event-Driven Access Reviews

Review permissions when:

1. Someone leaves the team, changes roles, or loses SSO access.
2. A repository transitions from dev to production.
3. Workflows/robot tokens are created or resized in scope.
4. A project is archived/retired.
5. CI/providers alter OIDC subject/environment conditions.
6. Alerts fire for after-hours or out-of-workflow pushes/deletes/tag mutations.
7. Scheduled access reviews occur (e.g., quarterly).

Review outputs should record `principal, resource, actions, owner, business justification, last use, TTL, reviewer, decision`. Revoke unused permissions rather than keeping them "just in case".

### 17.4. Detecting Policy Drift

Actual registry state can diverge from desired catalog/IaC policies due to manual edits. A read-only audit job should compare:

~~~text
Desired: robot-orders-build-dev -> dev/orders-api:push
Actual:  robot-orders-build-dev -> dev/*:push AND prod/*:pull
Drift:   extra write scope on dev/*; unexpected prod read
Action:  alert, owner review, least-privilege correction
~~~

Before auto-revoking, assess impact on live workloads and rollbacks, especially in managed registries with complex role inheritance.

## 18. Policy as Code: Express Intent Clearly, Then Test Enforcement

### 18.1. Example Policy Expressed in YAML

~~~yaml
# Illustrative policy model. NOT a manifest for AWS/Harbor/ACR/Kubernetes.
policies:
  - principal: robot-orders-build-dev
    resources:
      - repository: team-a/dev/orders-api
        actions: [pull, push]
    denied:
      - repository: team-a/prod/orders-api
        actions: [push, delete, admin]
  - principal: robot-orders-promote-prod
    resources:
      - repository: team-a/dev/orders-api
        actions: [pull]
      - repository: team-a/prod/orders-api
        actions: [pull, push]
    conditions:
      workflow: approved-release
      shortLivedCredential: true
  - principal: orders-prod-runtime
    resources:
      - repository: team-a/prod/orders-api
        actions: [pull]
    denied:
      - repository: team-a/prod/orders-api
        actions: [push, delete, admin]
~~~

`denied` and `conditions` here represent **intent**, not self-enforcing rules. Some registries support explicit deny policies while others do not; you may need minimal grants, separated registries/projects, or an identity broker to enforce workflow conditions.

### 18.2. Default Deny and Explicit Grants

A helpful access model:

1. **No grant** → by default cannot read/write private repositories.
2. Grant explicitly by **named principal/group**, never org-wide anonymous write.
3. Use the narrowest scope the registry genuinely supports.
4. Never use wildcards when only one repo is needed.
5. Assign TTL/expiry and owners to machine credentials.
6. Test denials before declaring a configuration valid.

**Do not misunderstand default deny:** Some systems apply implicit inheritance via project membership, registry-wide roles, or org permissions. If a higher-level grant overrides lower-level intent, a strict-looking per-repo rule has no effect.

### 18.3. Write Policies Around Real Capabilities

For example, if a registry lacks separate `push_new_tag_only` and `overwrite_existing_tag` roles, combine:

- Scoping push solely to the required repo.
- Immutable release tags.
- Signer/admission trust policies.
- Promotion approvals and job isolation.
- Auditing and alerting on overwrite attempts.

**Never promise** a deny rule that the backend does not enforce.

### 18.4. Verify Enforcement Before Production Rollout

Run against a test environment:

~~~text
Principal P, Repo R, Action A, Expected Allow/Deny, Observed, Evidence
robot-build-dev, dev/orders-api, pull,  Allow, <result>, <request-id>
robot-build-dev, dev/orders-api, push,  Allow, <result>, <request-id>
robot-build-dev, prod/orders-api, push, Deny,  <result>, <request-id>
runtime-prod,   prod/orders-api, pull, Allow, <result>, <request-id>
runtime-prod,   prod/orders-api, push, Deny,  <result>, <request-id>
scanner-prod,   prod/orders-api, pull, Allow, <result>, <request-id>
scanner-prod,   prod/orders-api, delete,Deny,  <result>, <request-id>
~~~

Do not test only "what is allowed"; at least one denial test against a **different team's or environment's repository** is required to prove there is no over-granting.

## 19. Interpreting 401, 403, 404, and 429 Errors

### 19.1. How to Read Them in Registry Flows

| HTTP Status / Symptom | Likely Cause | Appropriate Check |
|---|---|---|
| Initial `401 Unauthorized` with Bearer challenge | Normal start of auth token flow | Did client fetch token with right realm/service/scope? |
| `401 Unauthorized` after sending token | Invalid/expired credential/token, wrong audience/issuer, or challenge mismatch | Token issuance, clock, key rotation, TLS, client config |
| `403 Forbidden` | Principal authenticated, insufficient rights for action/repository | Effective grants, resource path, inherited roles |
| `404 Not Found` | Repo/tag/digest missing **or** server hides resource metadata | Verify name/digest with an authorized account; avoid guessing |
| `429 Too Many Requests` | Registry/proxy rate limit | Backoff, quotas, client concurrency; not an auth deny |
| `5xx/timeout` | Registry, token service, proxy, storage, or network issue | Service health, request ID, bounded retries |
| `ImagePullBackOff` | Repeated kubelet pull failures; cause may be auth, DNS, registry, tag, rate limit | Pod events, image ref, Secret/credential provider, registry logs |

### 19.2. Logged In Successfully, Push Fails

Debugging steps:

1. Verify exact registry hostname and repository name.
2. Note which principal/robot identity is active, avoiding local personal accounts.
3. Inspect effective grants on the **target** repo.
4. Check token `service/audience/scope` and expiry.
5. Check tag immutability or protected tag policies.
6. If copying images, check pull on source and push on destination.
7. Check request ID/audit events to see which action was denied.
8. Grant only the missing required permission, then re-test that negative operations still fail.

**Anti-pattern:** Seeing `403` and granting registry-wide `admin` "to test quickly". Any break-glass access requires a separate identity, approval, TTL, auditing, and revocation.

### 19.3. Debugging Without Leaking Tokens

A read-only check:

~~~bash
# /v2/ may return 401 with an auth challenge — do not immediately conclude an error.
# Never put manual Authorization headers into shared shell history/logs.
curl -sSI https://registry.example.invalid/v2/
~~~

**Note:** `curl` does not replace `docker login` and does not prove permission to pull a private repo. In labs, read `WWW-Authenticate`, then log in as the test account and perform a targeted pull using a narrowly scoped token.

### 19.4. Tag Immutability Causes Distinct Errors

A principal with push permission may still be rejected when trying to overwrite an existing tag under an immutability policy. That can be **proper protection**, not an RBAC error. Use a new release tag/digest per procedure instead of disabling production policies.

## 20. Relationship to NetworkPolicy, TLS, and Registry Replication

### 20.1. Network Reachability Does Not Equal Authorization

A Kubernetes NetworkPolicy or firewall permitting Pods to reach `registry.example.invalid:443` controls only the **network path**. It does not grant `pull`. Conversely, a valid `pull` token cannot bypass a network deny. Both must work together.

### 20.2. Proper TLS Is Fundamental

- Use HTTPS with trusted certificate/hostname verification.
- Manage CA roots and certificate rotation securely.
- Never leave permanent `insecure-registry`/`--insecure` flags to hide TLS errors.
- Token services and registry endpoints may use different hostnames; check both.
- If a proxy terminates TLS, protect downstream networks and never leak `Authorization` headers.

### 20.3. Replication Credentials Are Often Over-Privileged

Registry-to-registry replication is sometimes configured with a global admin account because it copies many images. Instead:

1. Specify a source/destination repo allowlist.
2. Use source `pull` and destination `push` per policy.
3. Record artifact digest mappings and content/metadata verification.
4. Isolate replication tokens with TTL/region restrictions if supported.
5. Verify tag immutability, retries, and deletion semantics.

Replication privileges should never automatically imply permission to alter registry memberships, delete whole projects, or change public visibility.

### 20.4. Caches/Proxies Can Mask Permission Changes

Previously pulled/cached images can remain on nodes or proxies after a credential is revoked. Revocation does not erase already-copied bytes. Distinguish **cutting off future pulls** from **revoking already-distributed images and running workloads**.

## 21. Runbook for Granting, Modifying, and Revoking Access

### 21.1. Access Requests Must Be Complete

~~~text
Requester/team:       <owner>
Principal type:       human | robot | CI workload | runtime
Identity:             <exact principal>
Registry/resource:    <registry/project/repository>
Actions:              pull | push | delete | policy-admin
Environment:          dev | staging | prod
Business purpose:     <why needed>
Credential TTL:       <expiry>
Trust conditions:     <approved workflow/subject/ref if supported>
Approver:             <owner + security/release as required>
Test plan:            <allowed and denied cases>
Review date:          <date>
~~~

This is a request template; never embed passwords/tokens in the record.

### 21.2. Provisioning Process

1. Identify repository owner and minimum required actions.
2. Check whether a suitable identity already exists; avoid creating redundant bots.
3. Prefer SSO/OIDC short-lived credentials; if static tokens are needed, enforce TTLs and secure storage.
4. Apply the policy in the registry/IAM per approval.
5. Test **allow** on permitted repos and **deny** on other repos/sensitive actions.
6. Record test results, request IDs, principal, approver, and expiry in the catalog.
7. Enable auditing/alerts and schedule access reviews.

### 21.3. Scope Expansion Process

If CI needs to read another base image, grant `pull` on the base repo—**do not upgrade the principal to project-wide push**. When production publishing is needed, add a separate promotion actor rather than expanding build credentials. Any scope change must undergo security review and re-running negative tests.

### 21.4. Revocation/Rotation Process

1. Identify all consumers using the credential.
2. Create a new credential with the same (or narrower) scope for routine rotation.
3. Update consumers via controlled lifecycle rollout.
4. Verify allowed pulls/pushes succeed with the new credential.
5. Revoke the old credential at the issuer/registry, not just `docker logout`.
6. Verify the old token **cannot initiate new sessions** post-revocation per system semantics.
7. Monitor auth errors, pull failures on fresh nodes, and audit logs post-rotation.

**Distinction:** An already-issued Bearer token may stay valid until `exp` if verifiers validate tokens offline without revocation checking. For emergency revocation, evaluate TTLs, rotating signing keys, registry/token service policies, and client impact; never promise instant revocation if the product does not support it.

## 22. Responding to Abused Registry Credentials or Permissions

### 22.1. Hypothetical Scenario

Security discovers `robot-orders-build-dev` was printed into public CI logs while the account held `push` rights to both `dev/orders-api` and `prod/orders-api`. Audits show a manifest push to `prod/orders-api:stable` outside the release window.

**Incident plan:**

1. **Scope assessment:** Token/identity, repositories, actions, TTL, who could view logs, exposure window.
2. **Containment:** Revoke/disable the credential and close the CI log leak path; preserve audit evidence.
3. **Integrity investigation:** Compare manifest/index/tag digests before/after, signatures, provenance, registry push events, and release approvals.
4. **Blast radius:** Find pulled/deployed digests, Pod `imageID`s, clusters, rollback artifacts, and OCI referrers.
5. **Mitigation:** Halt further promotion, quarantine suspect artifacts, and canary/rollback to verified images per approval.
6. **Restoration:** Release trusted digests, verify signatures/SBOMs/scans, roll out, and inspect live workloads.
7. **Rotate/reduce:** Provision a new robot limited to `dev/orders-api:pull,push`, with an independent promotion actor.
8. **Audit & postmortem:** Hunt for remaining token copies, audit log/report access, tighten policies/tags, and run negative permission tests.

### 22.2. Revoking the Token Does Not Fix Altered Images

Even once the credential is unusable, a spoofed manifest/tag can remain in place and workloads may be running its bytes. Reconcile **artifact integrity** via digests/signatures/provenance, handle malicious images, and update deployments. **Do not delete the entire repository** if doing so destroys forensic evidence or causes unplanned outages.

### 22.3. Safe Evidence Collection

Save request IDs, registry audits, token issuance IDs, CI runs/commits, before/after digests, manifests/attestations, Pod `imageID`s, and timelines. Never paste raw tokens, `config.json`, cloud keys, or private signing keys into tickets. If credentials must be retained as evidence, use access-controlled forensic storage under approved playbooks.

## 23. Decision Scenarios: Least-Privilege Trade-Offs

### 23.1. Scanner Needs to Pull Many Repos

A security scanner may need broad read access for vulnerability/SBOM assessments. Instead of granting an `admin` token:

- Split scan identities by environment/tenant if feasible.
- Grant read/pull only—no push/delete/policy edits.
- Bound access via approved repository allowlists or project-level scopes.
- Limit rate/retention of scan outputs and access to sensitive SBOMs.
- Record an owner and audit pull patterns.

**Broad pull carries exfiltration risk**, but scanning still does not require push access to store reports. Write reports to a separate artifact store whose write permissions are independent of the scanned registries.

### 23.2. App Needs Multiple Images from Multiple Repositories

A Pod has an app, init container, and sidecar, each from a different repository identity. One broad `pull` credential simplifies deployment but widens blast radius. Options:

- Publish related images into allowlisted repositories accessible to the same workload identity.
- Use multiple `imagePullSecrets` if needed and govern scope/rotation.
- Use a kubelet credential provider via suitable cloud integration with scoped identities.
- Never grant `push` simply because a Pod runs multiple containers.

**Note:** In a Pod, `imagePullSecrets` operates at Pod scope rather than per-container; evaluate who can modify Pods and leverage pull credentials, and design namespace/workload isolation accordingly.

### 23.3. Two Repos Need to Share Layers

CI copies images from dev to prod. The client reports a cross-repository blob mount failure. Check:

1. Does the token have pull on the source?
2. Does the token have push on the destination?
3. Does the registry support cross-repo mounts, and what are its deny/fallback rules?
4. Is an immutability/protected tag policy blocking writes on the target?
5. Why does the client need this operation? Can it copy via a supported tool with digest verification?

Never resolve this with `delete`, `admin`, or registry-wide wildcards.

### 23.4. System Lacks Per-Repository Granularity

If a registry only supports overly broad project/account roles, **never falsely record the state as per-repository least privilege**. Consider:

- Separating projects/registries/accounts by trust domain.
- Using a token broker issuing backend-enforced scoped tokens.
- Using a promotion gateway enforcing allowlists and signature verification.
- Constraining caller identities, TTLs, networks, and approvals.
- Documenting residual risk and a platform upgrade roadmap.

Application/pipeline controls do not fully substitute for registry authorization; maintain a clear threat model.

## 24. Designing Evidence-Backed Authorization Tests

### 24.1. Combine Positive and Negative Tests

A minimum test suite:

~~~text
Given principal = ci-orders-dev
  When pull dev/orders-api          Then ALLOW
  When push dev/orders-api          Then ALLOW
  When pull prod/orders-api         Then DENY (if unnecessary)
  When push prod/orders-api         Then DENY
  When delete dev/orders-api        Then DENY
  When change repository policy     Then DENY

Given principal = runtime-orders-prod
  When pull prod/orders-api         Then ALLOW
  When push prod/orders-api         Then DENY
  When read team-b/billing-api      Then DENY
  When delete prod/orders-api       Then DENY
~~~

**Run only against sandbox test repositories** with test principals. For `delete`, if no reliable dry-run/policy analyzer exists, use policy inspection or disposable lab-created test artifacts; never delete production artifacts.

### 24.2. Boundaries to Test

| Axis | Allowed Case | Denied Case |
|---|---|---|
| Repo | `team-a/dev/orders-api` | `team-b/prod/billing-api` |
| Environment | CI dev repo push | CI prod repo push |
| Action | Runtime pull | Runtime push/delete |
| Time | Valid credential before expiry | Expired token |
| Workflow | Approved release | Untrusted PR job |
| Tag policy | Push new release tag | Overwrite immutable tag |
| Registry instance | Authorized target registry | Other tenant/account registry |
| Admin | Read metadata when allowed | Modify project roles/visibility |

### 24.3. Testing Pull Permissions in Cached Environments

Never conclude a pull credential is valid simply because a Pod started with `imagePullPolicy: IfNotPresent` and the image was already cached on the node. Use an uncached sandbox node/runner, a fresh test image digest, and registry audits to confirm the pull request actually cleared auth. Never flush caches on production nodes.

### 24.4. Test Evidence Record

~~~yaml
# Illustrative test report schema; not for applying.
testId: registry-rbac-2026-12-lab
principal: ci-orders-dev
resource: registry.example.invalid/team-a/prod/orders-api
action: push
expected: DENY
observed: DENY
httpStatus: 403
requestId: "<sanitized-registry-request-id>"
policyVersion: "<policy-revision>"
testEnvironment: sandbox
evidenceUri: "<access-controlled-evidence>"
~~~

`httpStatus: 403` is illustrative: servers may return `401`, `403`, or `404` depending on implementation; tests must verify **the action failed** and policy was enforced, not merely match a hardcoded status. Record scope, timestamp, and policy version for auditability.

## 25. Guided Hands-On Labs

**General safety rules:** Use dummy names/credentials or sandbox registries with disposable repositories. Never test pushes, retags, deletes, project visibility changes, or role grants in production. Never print bearer tokens, `config.json`, cloud IAM credentials, or Kubernetes `.dockerconfigjson` into terminals/chat/tickets. When no lab is available, complete exercises using decision tables, diagrams, or policy pseudocode.

### Lab A — Building a Least-Privilege Matrix Across Three Environments

A team owns repositories:

~~~text
team-a/dev/orders-api
team-a/staging/orders-api
team-a/prod/orders-api
team-b/prod/billing-api
~~~

Principals: `developer-orders`, `ci-orders-dev`, `release-orders-prod`, `runtime-orders-prod`, `scanner-prod`.

**Tasks:**

1. Specify which pull/push/delete/admin permissions each principal needs on each repo.
2. Write **at least two denial tests** for every machine identity.
3. If `release-orders-prod` must copy from dev to prod, which source/destination permissions are added?
4. Analyze why granting `team-a/*:pull,push` to every team principal is unsafe.

**Guided answers:**

| Principal | Granted Lab Permissions | One Permission That Must Be Denied |
|---|---|---|
| `developer-orders` | Pull dev; pull staging if needed | Push prod |
| `ci-orders-dev` | Pull/Push dev `orders-api` | Push staging/prod |
| `release-orders-prod` | Pull dev and Push prod `orders-api`, pull prod if tool requires | Delete prod, Push `billing-api` |
| `runtime-orders-prod` | Pull prod `orders-api` | Push/delete prod |
| `scanner-prod` | Pull in-scope production repos | Push/delete any repo |

CI build, release, and runtime must not share credentials. Overly broad project-level roles must be narrowed to repo scopes or split into separate projects.

### Lab B — Reading a Bearer Challenge and Separating 401/403

Given the mock response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team-a/prod/orders-api:pull"
~~~

**Questions:**

1. Does this `401` definitely mean invalid credentials?
2. What do `realm`, `service`, and `scope` indicate?
3. If the principal only holds `pull`, does changing the requested scope to `pull,push` enable pushing?
4. Why must tokens verify signature, audience, and expiry?
5. If a push request after token exchange is denied, what information should be investigated?

**Answer:** `401` can be a normal Bearer challenge. `realm` is the token endpoint, `service` identifies audience/registry, and `scope` is the requested repository/action. Clients cannot self-escalate by altering requested scope; the server issues only permitted scopes and the registry enforces them. Inspect effective grants, token/service, tag immutability, and request IDs without logging raw tokens.

### Lab C — Testing Allowed and Denied Operations via Matrix

A QA sandbox has two repos: `lab/orders-api` and `lab/billing-api`. Robot `lab-orders-pull` holds only `pull` on `lab/orders-api`.

**Task:** Design a test plan expecting:

~~~text
pull lab/orders-api     -> ALLOW
pull lab/billing-api    -> DENY
push lab/orders-api     -> DENY
delete lab/orders-api   -> DENY
change lab project role -> DENY
~~~

Not every test should be destructive: inspect policies or use a permission inspector for delete/admin if no disposable sandbox artifact exists. For pulls, use an uncached test image so the request actually hits the registry.

**Guided answer:** Successful login is insufficient. Tests must preserve exact principal/repo/action, record request ID/identity/expected/observed, and investigate any excess privilege.

### Lab D — Separating CI Builds from Production Promotion

Legacy pipeline:

~~~text
PR push -> CI runner with TOKEN_REGISTRY_ADMIN -> build -> test -> push :stable to prod
~~~

**Tasks:**

1. Identify at least four risks.
2. Sketch a new pipeline using a dev-only build robot and approval-scoped promotion.
3. Place SBOM, vulnerability scan, and signing/provenance steps.
4. If build and release share a runner caching prod tokens, what risk remains?

**Hints:** Malicious PR scripts can exfiltrate tokens, mutable tags can be overwritten, admin permissions are excessive, and shared bots obscure audit trails. The redesigned pipeline uses trusted artifact digests, identity isolation, release approvals, short-lived prod push grants, and post-copy verification. **Never inject prod secrets into untrusted PR jobs.**

### Lab E — Kubernetes `imagePullSecrets` and Caching

Pod in namespace `demo`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-lab
  namespace: demo
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-prod-registry-pull
  containers:
    - name: app
      image: registry.example.invalid/prod/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Questions:**

1. Which namespace must `orders-prod-registry-pull` belong to?
2. Who uses the credential to pull the image?
3. Does a Kubernetes RBAC grant for `get Pods` automatically permit pulling from a repository?
4. Why is a Pod starting on a cached node insufficient proof of pull auth?
5. Does a pull secret need push/delete rights?

**Answer:** The Secret belongs to `demo`, kubelet/container runtime consumes the auth; Kubernetes API RBAC and registry auth are independent. Test on an uncached sandbox node or fresh artifact, verify registry audit logs, and grant only pull on the assigned repository.

### Lab F — Tag Immutability and Signatures

Release `prod/orders-api:2.4.0` points to digest A with an approved signature. A CI actor holding `push` on the repo but outside the release group attempts to overwrite the tag with digest B.

**Tasks:**

1. Explain the risk if tag immutability is off.
2. List control layers beyond RBAC that block unapproved artifacts.
3. If a signer needs to push OCI referrers, which permissions might be required?
4. Why does a "signed image" still not prove the image lacks CVEs?

**Hints:** Use protected/immutable tags, digest pinning, signature/provenance verification, admission policies, and release workflow/approvals. An attestation publisher might require repo write/push; do not assume the registry has a metadata-only role. Signatures prove identity/integrity, not vulnerability freedom.

### Lab G — Copying an Image from Dev to Prod

~~~text
Source:      registry.example.invalid/dev/orders-api@sha256:<A>
Destination: registry.example.invalid/prod/orders-api:2.4.1
Principal:   release-orders-prod
Observed:    Copy tool failed with 403 during cross-repository blob mount.
~~~

**Questions:**

1. Do source and destination have the same permissions?
2. What permissions does cross-repo mount usually require on each side?
3. If the registry does not support mounting, what is the safe fallback?
4. Why must destination digests and signatures/attestations be verified?

**Answer:** Requires pull on source and push on destination per registry semantics; safe fallback is downloading and re-uploading via an authorized client without granting admin. Copying can alter manifests/media types or artifact bindings, requiring digest verification and re-attaching attestations to the exact target subject when needed.

### Lab H — Secret in Docker Config

A CI runner uses a shared home directory; after `docker login`, `~/.docker/config.json` gets uploaded with build artifacts. The robot token has a 30-day TTL and production push permissions.

**Tasks:**

1. Why is Base64 `auth` not encryption?
2. Impact of the artifact leak on repos and tags.
3. Propose per-job `DOCKER_CONFIG`, credential helpers/ephemeral credentials, and artifact exclusions.
4. Design revocation/rotation and verify no unauthorized pushes occurred.

**Hints:** Contain artifact/log access, revoke the token at the issuer, audit registry events/digests, replace with narrowly scoped short-lived identities, sanitize runner secrets, and never share credentials between PRs and releases. `docker logout` only clears client-side credentials and does not revoke issued tokens.

### Lab I — Comparing IAM and Repository Roles Across Providers

A team migrates from an on-prem registry with project roles to a cloud registry with IAM policies.

**Requirement:** Do not copy role names verbatim. Build a comparison table for:

| Field | What to Verify |
|---|---|
| Smallest supported scope | Registry, project, repository, or tag? |
| Pull actions | Which manifest/layer APIs? |
| Push actions | Upload blobs, manifests/tags, overwrites? |
| Delete | Delete tags, manifests, or GC? |
| Token issuance | IAM actions, token service, and TTL? |
| Conditions | OIDC subject, region, account, workflow? |
| Inheritance | Do org/project roles override repo rules? |
| Audit | Principal/request ID, tag/digest mutations? |

**Guided answer:** Base decisions on your provider's live documentation/version and negative tests. In ECR, fetching an authorization token and operating on repositories cannot be treated as one single scope. For other registries, verify exact repository/project granularity per product.

### Lab J — Auditing for Excess Permissions

Simulated inventory:

~~~text
robot-orders-build-dev:
  desired: dev/orders-api:pull,push
  actual:  team-a/*:pull,push

robot-orders-prod-pull:
  desired: prod/orders-api:pull
  actual:  prod/*:pull,push
~~~

**Tasks:** List excess permissions, prioritize fixes, check who/which CI still depends on them, and define post-change tests.

**Answer:** The build robot can write outside `dev/orders-api`, including prod if prefix matches; the runtime account has both push and broad read rights. Audit recent activity/owners, narrow to repo-specific grants, test allowed/denied pull/push cases, and monitor post-change errors to avoid breaking valid workloads.

### Lab K — Tabletop Exercise: Leaked Production Push Token

Simulated timeline:

~~~text
09:00 CI logs leak credentials for a robot holding prod push.
09:15 Registry audit records push to tag `stable` outside release window.
09:25 Production cluster sees a new Pod pull `stable`.
09:30 Security confirms image digest differs from approved release.
~~~

**Task:** Propose 10 ordered actions and assign roles across Security, Registry Admin, SRE, Release Manager, and Application Owner.

**Guided answer:**

1. Gather scope/token/owners and timestamps.
2. Stop further credential exposure; revoke/disable the exact identity.
3. Preserve audits, tag/manifest digest history, and run logs.
4. Check all push/delete/role mutations by that token.
5. Identify `imageID`s/Pods running the anomalous digest and assess exposure.
6. Quarantine/block new deploys per approval; preserve forensic evidence.
7. Restore a trusted image digest with valid signature/provenance.
8. Roll out and verify all affected workloads.
9. Rotate scoped tokens, separate build/promotion, enable immutability.
10. Postmortem, audit access reviews, and negative tests.

**Key question:** Why doesn't revoking the credential automatically fix Pods that already pulled the altered image? Because distributed bytes/image digests may still be running.

### Lab L — Time-Bound Emergency Access (Break-Glass)

During a registry replication outage, an operator needs to update a tag and restore a manifest in a production repository; default policy allows only the release bot to push, with no delete.

**Tasks:**

1. Identify the exact actions truly needed; avoid granting delete if unnecessary.
2. Design a separate emergency principal, TTL, approval, and logging.
3. Define preconditions/expected postconditions for restoration.
4. Write a rollback plan if the operation fails.
5. Prove emergency access was revoked on time.

**Hints:** Use JIT grants scoped only to the affected repository, never global admin; verify protected tag policies and artifact signatures, use verified backups/manifests, and log change tickets and request IDs. Afterward, revoke at the issuer and verify no new actions succeed; remember already-issued Bearer tokens may stay valid until expiry if online revocation is unsupported.

## 26. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Logging into a Docker registry lets you pull/push any repository." | Authentication only proves identity; authorization applies per repository/action |
| "Valid username/password means permission to push to prod." | Token may hold only `pull` or lack prod scope |
| "Changing URL `scope` to `pull,push` escalates permissions." | Token service/registry must enforce grants, ignoring client demands |
| "The first 401 is an auth error." | Initial `401` Bearer challenge can be a normal step |
| "404 definitely means the repository doesn't exist." | Registries may hide resources when callers lack permission |
| "429 means the token is locked." | Usually rate limiting; distinguish from authz |
| "Kubernetes RBAC `get Pods` lets Pods pull any image." | Kubernetes API RBAC is not registry authorization |
| "Pod running proves the pull token is still valid." | Image may be cached on the node |
| "`imagePullSecrets` work automatically across all namespaces." | Secrets referenced by a Pod must reside in its namespace |
| "Disabling ServiceAccount token automount stops private image pulls." | API token automount and image pull credentials are distinct mechanisms |
| "Pull-only is completely safe and needs no scoping." | Private images can leak proprietary code and attack surfaces |
| "Push and delete are the same permission in every registry." | Permission models/delete semantics vary by provider |
| "`push` cannot overwrite an existing tag." | Many registries allow overwrites unless tag protection is enabled |
| "Naming a folder `prod` protects production automatically." | Broad wildcard roles override directory naming boundaries |
| "Any robot with `dev` in its name only touches dev." | Actual granted scopes in the registry determine access |
| "One shared CI token across projects makes auditing easier." | Increases blast radius and weakens attribution |
| "An approval step at the end of a job suffices if prod tokens exist from the start." | Untrusted build steps can steal credentials before approval |
| "Docker `--password-stdin` solves all secret problems." | Still requires secure token sourcing, runner isolation, credential stores, and TTLs |
| "Base64 in Docker config is encryption." | Base64 is encoding only |
| "`docker logout` revokes tokens on the server." | Usually clears only client-stored credentials; revoke separately at issuer |
| "OIDC federation is automatically safe because tokens are short-lived." | Must validate issuer/audience/subject/ref/environment properly in trust policies |
| "Cross-repo blob mount requires registry-wide admin." | Typically involves read on source and write on destination, per implementation |
| "Signers need an identical `sign` permission across all registries." | OCI artifact publishers may require repo push; granularity depends on provider |
| "Image signatures replace registry RBAC." | Signatures/trust and read/write access controls are complementary layers |
| "Tag immutability ensures nobody can delete manifests." | Inspect delete/retention/GC policies separately |
| "Having push permission implies policy admin permission." | Not by default; separate the roles |
| "Scanners need admin to scan." | Typically need only scoped pull/read for images and metadata |
| "Two separate registries are safe even with a shared global admin." | A shared identity still breaks the trust boundary |
| "Docker daemon socket access is unrelated to registry secrets." | CI jobs controlling the daemon/host can extract secrets and escalate |
| "Revoking a registry token stops already-pulled workloads." | Cached and running images persist; separate lifecycle/incident handling is required |
| "Removing a malicious tag ends the incident." | Must reconcile pulled/deployed digests, signatures, and runtime `imageID`s |
| "Testing a successful pull is enough." | Must run denial tests on other repos/actions to catch over-grants |

## 27. Repository Authorization Acceptance Checklist

### 27.1. Identity and Scope

- [ ] Every private repository has an owner/service catalog entry and clear intended use.
- [ ] Dev, staging, prod/tenant repos are isolated by enforced policies, not just naming.
- [ ] Human principals use SSO/groups; machine identities are separated by function.
- [ ] No shared root/admin credentials are used for CI builds or runtime pulls.
- [ ] Pull access is restricted to required repos/groups; private images are treated as protected data.
- [ ] Push access is restricted to trusted build/promotion principals on allowlisted destinations.
- [ ] Delete, retention, and policy/membership admin are separated from everyday push rights.
- [ ] No wildcards or inherited roles expand access beyond approved intent.
- [ ] If the registry lacks repo-level granularity, separate projects/accounts/registries exist or residual risk is documented.

### 27.2. CI, Promotion, and Software Supply Chain

- [ ] Untrusted PR jobs never receive production registry credentials.
- [ ] CI builds push artifacts only to scoped dev/staging repos.
- [ ] Release promotion runs in a separate job/identity with approvals and immutable digests.
- [ ] Promotion tokens are short-lived/JIT where supported; audience/workflow/ref conditions are verified.
- [ ] Promotion copies use real source pull/dest push permissions, not admin wildcards.
- [ ] Tag immutability/protected tags in prod are enabled and tested per registry support.
- [ ] Image signatures, provenance, SBOMs, vulnerability scans, and policy gates verify exact digests/platforms.
- [ ] Signer/SBOM publisher rights on OCI referrers are scoped within vendor capabilities.
- [ ] Image copying/mirroring is tested to verify whether digests change or OCI referrers drop.
- [ ] Admission/deployment does not rely solely on whether a caller can pull the image.

### 27.3. Secrets, Kubernetes, and Hosts

- [ ] Registry tokens live in approved secret managers/credential helpers, never committed to Git.
- [ ] `docker login` uses secure secret input without printing passwords on command lines or logs.
- [ ] `DOCKER_CONFIG`/credential caches are isolated per CI job and never exported as artifacts.
- [ ] Runner/socket/host access is restricted by trust level.
- [ ] Tokens have TTLs/rotation/owners and server-side revocation mechanisms.
- [ ] Kubernetes `imagePullSecrets`/credential providers grant pull-only access to workload-specific repos.
- [ ] Pull secrets are not replicated indiscriminately across every namespace.
- [ ] Real pull tests run from uncached sandbox nodes distinguishing `imagePullPolicy`.
- [ ] TLS/certificate verification is active; no long-term insecure registry exceptions.

### 27.4. Audit, Testing, and Incident Response

- [ ] Audit logs cover login/token issuance, pull, push, delete, tag mutation, and policy changes.
- [ ] Logs record principal, repo/action, digest, timestamp, request ID, and CI run/approval where applicable.
- [ ] Logs/tickets/reports never contain raw bearer tokens, Docker configs, private keys, or CI secrets.
- [ ] Periodic and event-driven access reviews verify last-use/owner/justification/expiry.
- [ ] Policy drift detection compares desired grants with effective permissions.
- [ ] Positive tests prove principals can operate on required repos.
- [ ] Negative tests prove push/delete/admin/cross-tenant actions are denied.
- [ ] Tag immutability and cross-team/environment denials are tested.
- [ ] Runbooks for `401/403/404/429` distinguish auth, authz, not-found, and rate limits.
- [ ] Emergency credential rotation/revocation plans account for lingering token TTLs.
- [ ] Playbooks cover containment, auditing, digest integrity, quarantine, and runtime `imageID` checks on leaks.
- [ ] Break-glass JIT procedures enforce approvals, expiry, auditing, and post-incident review.

## 28. Summary

**Least-privilege repository authorization** protects one of the most critical boundaries in the container supply chain: *who can fetch, write, release, or delete artifacts capable of running in your systems*. A sound model does not stop at a successful `docker login`, but enforces exact **identity, repository, action, environment, TTL, and policy**.

In practice:

1. **Separate functions:** Developers/runners need dev pull or push; only trusted promotion pushes to prod; runtimes only pull.
2. **Scope by resource/action:** Avoid wildcards, global admins, and delete rights for principals that don't need them.
3. **Protect credentials:** Short-lived tokens/OIDC federation where available, secret managers, CI isolation, and no leaked Docker configs.
4. **Do not equate Kubernetes RBAC with registry IAM:** ServiceAccounts/`imagePullSecrets`/kubelet credential providers are connection mechanisms, while pull authorization belongs to the registry.
5. **Protect artifact integrity:** Digest pinning, protected/immutable tags, signatures, SBOMs, provenance, and admission verification complement RBAC.
6. **Prove with negative tests:** An authorized principal must complete its intended tasks **and be blocked on unrelated repos/actions**.
7. **Operate continuously:** Audit logs, access reviews, drift detection, token rotation, and incident response traceable to image digests/workloads.

In **DEVSECOPS_CONTAINER_SECURITY**, the question to answer for every token is not merely "Which registry does this token log into?", but: **"Which repositories can it pull/push/delete, why is it needed, who approved it, when does it expire, can it alter production, and have we tested what it is forbidden from doing?"**

## Official References

1. [Docker Distribution — Registry Token Authentication](https://distribution.github.io/distribution/spec/auth/token/): Bearer challenge, `realm`, `service`, and repository access scopes.
2. [Docker Distribution — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifests, blobs, push/pull, and cross-repository blob mounts.
3. [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): `--password-stdin`, credential stores/helpers, and client configuration.
4. [Docker CLI — docker logout](https://docs.docker.com/reference/cli/docker/logout/): client-side logout and credential handling.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): distribution protocols, repository actions, and content-addressable artifacts.
6. [OCI Image Specification](https://github.com/opencontainers/image-spec): indexes, manifests, image configuration, and digests.
7. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets` and namespaces.
8. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digest pinning, pull policies, and credential providers.
9. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities and ServiceAccount mechanics.
10. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Kubernetes API permissions, not a replacement for registry IAM.
11. [Harbor Documentation](https://goharbor.io/docs/): project roles, robot accounts, tag immutability, and version-specific registry administration.
12. [AWS — Amazon ECR IAM](https://docs.aws.amazon.com/AmazonECR/latest/userguide/security_iam_service-with-iam.html): ECR IAM actions and access control.
13. [AWS — ECR Repository Policy Examples](https://docs.aws.amazon.com/AmazonECR/latest/userguide/repository-policy-examples.html): repository permissions and cross-account access.
14. [Google Cloud — Artifact Registry Access Control](https://cloud.google.com/artifact-registry/docs/access-control): repository/project IAM roles.
15. [Microsoft Learn — Azure Container Registry Roles](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-built-in-roles-directory-reference): built-in roles and registry/repository permissions by mode.
16. [GitHub Docs — About Permissions for GitHub Packages](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages): package read/write/admin permissions and inheritance.
17. [Sigstore Documentation](https://docs.sigstore.dev/): artifact signing/verification and identity-based trust.
18. [SLSA](https://slsa.dev/): build provenance and software supply-chain trust.
19. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/registry/runtime security.

> **Applicability Limits:** Registry token services, IAM roles, OIDC federation, tag immutability, OCI referrers, `imagePullSecrets`, and authorization error statuses vary across vendors/versions. Policy YAML examples, HTTP headers, hostnames, and identities in this lesson are **study templates**, not configurations to apply directly. Before using in production, verify against documentation for the running product, test permissions in a sandbox, record owner/TTL/approval, and confirm via effective access evidence and denial tests.
